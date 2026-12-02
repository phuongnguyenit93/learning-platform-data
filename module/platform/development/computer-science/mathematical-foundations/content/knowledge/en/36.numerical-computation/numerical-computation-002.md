# Sai số tuyệt đối, sai số tương đối và số chữ số có nghĩa

Một kết quả gần đúng chỉ có thể được đánh giá khi biết nó lệch bao nhiêu, lệch so với giá trị nào và độ lệch đó có ý nghĩa gì trong bài toán. Cùng một sai số tuyệt đối có thể nhỏ đối với một đại lượng lớn nhưng rất đáng kể đối với một đại lượng gần không.

Bài học này xây dựng ba công cụ để đọc và báo cáo kết quả số: **sai số tuyệt đối**, **sai số tương đối** và **chữ số có nghĩa**. Ta cũng phân biệt sai số thực với cận sai số, độ chính xác của kết quả với số chữ số hiển thị, và giá trị đúng với một giá trị tham chiếu cũng có thể chỉ là gần đúng.

## 1. Giá trị đúng, giá trị gần đúng và sai số có dấu

Gọi:

- \(x\) là giá trị đúng hoặc giá trị mục tiêu toán học.
- \(\widehat{x}\) là giá trị gần đúng được tính hoặc đo.

Sai số có dấu được định nghĩa ở đây là:

\[
\delta x=\widehat{x}-x.
\]

Theo quy ước này:

- \(\delta x>0\): giá trị gần đúng lớn hơn giá trị đúng.
- \(\delta x<0\): giá trị gần đúng nhỏ hơn giá trị đúng.
- \(\delta x=0\): hai giá trị bằng nhau.

Một tài liệu khác có thể dùng quy ước dấu ngược lại. Vì vậy, khi dấu có vai trò quan trọng, cần ghi công thức thay vì chỉ viết từ “sai số”.

Ví dụ, nếu \(x=100\) và \(\widehat{x}=98,7\), sai số có dấu là \(-1,3\). Nó cho biết hướng lệch, nhưng để đo độ lớn sai lệch ta dùng trị tuyệt đối.

## 2. Sai số tuyệt đối

Sai số tuyệt đối là:

\[
\boxed{E_{\mathrm{abs}}=|\widehat{x}-x|.}
\]

Nó luôn không âm và có cùng đơn vị với đại lượng đang xét.

Ví dụ, một độ dài đúng bằng \(2\) mét được ghi gần đúng là \(1,98\) mét. Khi đó:

\[
E_{\mathrm{abs}}=|1,98-2|=0,02\text{ mét}.
\]

Nếu đổi sang centimet, hai giá trị là \(200\) và \(198\), sai số tuyệt đối là \(2\) centimet. Con số của sai số thay đổi theo đơn vị, còn độ lệch vật lý vẫn giữ nguyên.

Sai số tuyệt đối thích hợp khi yêu cầu gắn với một mức cố định, chẳng hạn vị trí phải sai lệch không quá một độ dài cho phép, hoặc nghiệm của phương trình cần nằm trong một đoạn có độ rộng xác định.

### Sai số tuyệt đối không có dấu

Không viết sai số tuyệt đối bằng \(-0,02\). Nếu cần thể hiện kết quả đang thấp hơn giá trị đúng, dùng sai số có dấu hoặc diễn giải riêng.

## 3. Sai số tương đối và phần trăm sai số

Khi \(x\ne0\), sai số tương đối là:

\[
\boxed{E_{\mathrm{rel}}=
\frac{|\widehat{x}-x|}{|x|}.}
\]

Sai số tương đối không có đơn vị. Nó đo độ lệch so với độ lớn của giá trị đúng.

Phần trăm sai số là:

\[
E_{\%}=100E_{\mathrm{rel}}\%.
\]

Ví dụ, với \(x=100\), \(\widehat{x}=98,7\):

\[
E_{\mathrm{abs}}=1,3,
\qquad
E_{\mathrm{rel}}=\frac{1,3}{100}=0,013,
\]

nên phần trăm sai số là \(1,3\%\).

Không nhầm \(0,013\) với \(0,013\%\). Giá trị thứ nhất là một tỷ số, tương ứng \(1,3\%\).

### Cùng sai số tuyệt đối, ý nghĩa tương đối khác nhau

| Giá trị đúng | Giá trị gần đúng | Sai số tuyệt đối | Sai số tương đối |
|---:|---:|---:|---:|
| \(100\) | \(100,1\) | \(0,1\) | \(0,001=0,1\%\) |
| \(1\) | \(1,1\) | \(0,1\) | \(0,1=10\%\) |
| \(0,01\) | \(0,11\) | \(0,1\) | \(10=1000\%\) |

Sai số tương đối có thể lớn hơn \(1\), tức phần trăm sai số lớn hơn \(100\%\). Điều đó không làm định nghĩa mất hiệu lực.

Trong ví dụ đổi mét sang centimet, tỷ số sai số tương đối vẫn là \(0,01=1\%\) ở cả hai đơn vị. Tính chất này có được vì cả tử và mẫu cùng nhân một hệ số đổi đơn vị.

## 4. Trường hợp giá trị đúng bằng hoặc gần không

Nếu \(x=0\), công thức sai số tương đối chia cho \(0\), nên không xác định. Không tự gán sai số tương đối bằng \(0\) hoặc bằng sai số tuyệt đối mà không công bố một quy ước mới.

Ví dụ, nếu mục tiêu đúng là \(0\), kết quả \(10^{-12}\) có sai số tuyệt đối \(10^{-12}\). Nó có thể rất nhỏ theo yêu cầu bài toán, dù không có sai số tương đối theo định nghĩa trên.

Nếu \(x\) gần \(0\), một sai lệch tuyệt đối nhỏ cũng có thể tạo tỷ số tương đối lớn. Vì vậy, nhiều bài toán dùng cả ngưỡng tuyệt đối lẫn tương đối.

### Một tiêu chí hỗn hợp

Khi biết giá trị đúng, có thể đặt yêu cầu:

\[
|\widehat{x}-x|
\le\operatorname{atol}+\operatorname{rtol}|x|.
\]

Trong đó:

- `atol` có cùng đơn vị với đại lượng, xử lý thang sai số gần \(0\).
- `rtol` không có đơn vị, điều chỉnh theo độ lớn giá trị.

Ví dụ, nếu `atol` bằng \(10^{-6}\) và `rtol` bằng \(10^{-3}\), ngưỡng cho \(x=0\) là \(10^{-6}\), còn cho \(x=100\) là \(0,100001\).

Các ngưỡng này phải phù hợp mục tiêu, đơn vị và nguồn sai số. Không có một ngưỡng duy nhất dùng đúng cho mọi đại lượng.

## 5. Sai số thực, cận sai số và ước lượng sai số

Trong nhiều bài toán, không biết chính xác \(x\), nên không tính trực tiếp được \(|\widehat{x}-x|\).

Cần phân biệt:

- **Sai số thực:** giá trị sai lệch đối với mục tiêu đúng.
- **Cận sai số:** một số \(\varepsilon\) được bảo đảm thỏa \(|\widehat{x}-x|\le\varepsilon\) theo các giả thiết đã nêu.
- **Ước lượng sai số:** một giá trị suy ra từ mô hình hoặc phép so sánh, có thể hữu ích nhưng chưa nhất thiết là cận được bảo đảm.

Ví dụ, nếu biết nghiệm nằm trong đoạn \([a,b]\) và lấy trung điểm:

\[
\widehat{x}=\frac{a+b}{2},
\]

thì có cận:

\[
|\widehat{x}-x|\le\frac{b-a}{2}.
\]

Không cần biết nghiệm cụ thể để có bảo đảm này, nhưng phải biết chắc đoạn đang chứa nghiệm.

### Diễn giải ký hiệu cộng trừ

Viết:

\[
x=\widehat{x}\pm\varepsilon
\]

có thể được dùng để diễn đạt:

\[
x\in[\widehat{x}-\varepsilon,\widehat{x}+\varepsilon].
\]

Cần nói rõ \(\varepsilon\) là cận chắc chắn, độ không đảm bảo theo một mô hình đo, hay một đại lượng thống kê. Một độ lệch chuẩn hoặc một khoảng có mức tin cậy không tự trở thành cận sai số chắc chắn cho từng kết quả.

## 6. Khi giá trị tham chiếu cũng chỉ là gần đúng

Gọi \(x_{\mathrm{ref}}\) là giá trị tham chiếu và giả sử biết:

\[
|x_{\mathrm{ref}}-x|\le\rho.
\]

Đặt:

\[
d=|\widehat{x}-x_{\mathrm{ref}}|.
\]

Theo bất đẳng thức tam giác:

\[
|\widehat{x}-x|\le d+\rho.
\]

Còn từ bất đẳng thức tam giác ngược:

\[
\max(0,d-\rho)
\le|\widehat{x}-x|.
\]

Vì vậy:

\[
\boxed{\max(0,d-\rho)
\le E_{\mathrm{abs}}\le d+\rho.}
\]

### Ví dụ

Giả sử \(x_{\mathrm{ref}}=2\) với cận sai số \(\rho=0,001\), còn kết quả cần kiểm tra là \(\widehat{x}=2,003\). Ta có \(d=0,003\), nên:

\[
0,002\le E_{\mathrm{abs}}\le0,004.
\]

Không nên báo sai số thật đúng bằng \(0,003\), vì giá trị tham chiếu chưa chính xác tuyệt đối.

Nếu \(|x_{\mathrm{ref}}|>\rho\), có thể chặn mẫu số:

\[
|x|\ge|x_{\mathrm{ref}}|-\rho>0,
\]

nên:

\[
E_{\mathrm{rel}}
\le\frac{d+\rho}{|x_{\mathrm{ref}}|-\rho}.
\]

Nếu điều kiện mẫu số dương không có, cận tương đối này không áp dụng được.

## 7. Chữ số có nghĩa là gì?

Chữ số có nghĩa mô tả các chữ số được giữ để thể hiện độ chính xác của một giá trị gần đúng. Khi đếm theo cách viết thập phân thông thường:

- Các chữ số khác \(0\) là có nghĩa.
- Các số \(0\) nằm giữa các chữ số có nghĩa cũng có nghĩa.
- Các số \(0\) đứng đầu chỉ xác định vị trí dấu phẩy, không được tính là chữ số có nghĩa.
- Các số \(0\) cuối có thể có nghĩa nếu cách ghi đã xác định chúng là phần độ chính xác được báo cáo.

Ví dụ:

| Cách ghi | Số chữ số có nghĩa theo cách ghi |
|---|---:|
| \(0,00450\) | 3: các chữ số \(4,5,0\) |
| \(1002\) | 4 |
| \(2,300\) | 4 |
| \(1,20\times10^3\) | 3 |
| \(1,200\times10^3\) | 4 |

Cách ghi \(1200\) đơn lẻ có thể mơ hồ: các số \(0\) cuối là phần độ chính xác hay chỉ vị trí hàng? Ký hiệu khoa học hoặc một cận sai số đi kèm giúp làm rõ.

### Dữ liệu chính xác khác dữ liệu đo gần đúng

Một số đếm được xác định chính xác, như \(12\) đối tượng trong một tập đã đếm đầy đủ, không bị xem là chỉ có hai chữ số độ chính xác theo cách xử lý dữ liệu đo. Tương tự, một hệ số đổi đơn vị được định nghĩa chính xác có vai trò khác với một phép đo đã làm tròn.

Cần biết số đang mô tả dữ liệu chính xác hay một giá trị gần đúng trước khi áp dụng quy tắc báo chữ số.

## 8. Chữ số sau dấu phẩy khác chữ số có nghĩa

Hai yêu cầu sau khác nhau:

- Giữ \(3\) chữ số sau dấu phẩy.
- Giữ \(3\) chữ số có nghĩa.

Ví dụ với \(123,456\):

- Đến \(3\) chữ số sau dấu phẩy: \(123,456\).
- Đến \(3\) chữ số có nghĩa: \(123\).

Với \(0,00123456\):

- Đến \(3\) chữ số sau dấu phẩy: \(0,001\).
- Đến \(3\) chữ số có nghĩa: \(0,00123\).

Giữ số chữ số sau dấu phẩy cố định gắn với một thang tuyệt đối. Giữ số chữ số có nghĩa cố định thích ứng theo độ lớn của số.

Việc thêm các số \(0\) khi định dạng không chứng minh dữ liệu có độ chính xác tương ứng. Nó chỉ có ý nghĩa báo cáo khi mức chính xác đó đã được hỗ trợ.

## 9. Liên hệ giữa làm tròn và sai số chữ số

Giả sử \(x\ne0\) có dạng:

\[
|x|=m10^e,
\qquad1\le m<10.
\]

Nếu làm tròn gần nhất giá trị chính xác \(x\) đến \(p\) chữ số có nghĩa, vị trí của chữ số cuối được giữ có thang:

\[
10^{e-p+1}.
\]

Do đó, trong mô hình làm tròn thập phân lý tưởng:

\[
|\widehat{x}-x|
\le\frac12\,10^{e-p+1}.
\]

Đây là cận do thao tác làm tròn một giá trị chính xác. Nó không bao gồm sai số đã có trước khi làm tròn.

Chia cho \(|x|=m10^e\):

\[
E_{\mathrm{rel}}
\le\frac{1}{2m}\,10^{1-p}.
\]

Hệ số \(m\) cho thấy không có một con số sai số tương đối duy nhất bằng đúng mức của \(p\) chữ số trong mọi trường hợp. Số chữ số và sai số có liên hệ về thang, nhưng cần nêu tiêu chí cụ thể khi đánh giá nghiêm ngặt.

### Ví dụ với \(\pi\)

Dùng giá trị tham chiếu đủ chính xác cho:

\[
\pi\approx3,141592653589793.
\]

Nếu lấy \(\widehat{x}=3,14\), sai số tuyệt đối khoảng:

\[
1,59265\times10^{-3}.
\]

Làm tròn \(\pi\) đến \(3\) chữ số có nghĩa cho \(3,14\); cận làm tròn tương ứng là \(0,005\). Nếu yêu cầu đến \(4\) chữ số có nghĩa, thang nửa đơn vị cuối là \(0,0005\), nhỏ hơn sai số của \(3,14\).

### Đếm chữ số giống nhau không phải một phép đo sai số đáng tin cậy

Hai giá trị \(0,9999\) và \(1,0000\) khác ngay chữ số đầu do đổi hàng, nhưng sai số tuyệt đối chỉ là \(0,0001\). Ngược lại, hai số có nhiều chữ số đầu giống nhau vẫn có thể không đáp ứng một ngưỡng tuyệt đối rất nhỏ.

Ngoài ra, một cận “nửa đơn vị ở vị trí cuối” và yêu cầu “hai giá trị làm tròn ra đúng cùng một chuỗi” không hoàn toàn giống nhau gần ranh giới làm tròn. Ví dụ, \(1,2349\) và \(1,2351\) rất gần nhau nhưng khi làm tròn đến \(3\) chữ số có nghĩa, một giá trị cho \(1,23\), giá trị kia cho \(1,24\).

Khi độ chính xác quan trọng, hãy báo sai số hoặc cận sai số thay vì chỉ nói mơ hồ rằng kết quả có một số chữ số đúng.

## 10. Kết quả hiển thị cũng tạo thêm sai số

Giả sử thuật toán tạo kết quả nội bộ \(\widetilde{x}\), sau đó làm tròn để hiển thị thành \(\widehat{x}\). Khi đó:

\[
|\widehat{x}-x|
\le
|\widehat{x}-\widetilde{x}|
+|\widetilde{x}-x|.
\]

Sai số cuối cùng gồm cả sai số tính toán trước đó và sai số do làm tròn đầu ra.

Ví dụ, nếu biết sai số nội bộ không quá \(0,002\), rồi làm tròn đến hai chữ số sau dấu phẩy với cận \(0,005\), một cận đơn giản cho kết quả hiển thị là \(0,007\).

Nếu mục tiêu cuối cùng yêu cầu sai số không quá \(0,005\), chỉ kiểm tra sai số nội bộ dưới \(0,005\) chưa đủ. Cần dành một phần mức sai số cho bước trình bày hoặc xuất dữ liệu.

Không cần mọi cận đều đạt đồng thời trong thực tế; phép cộng các cận là một cách bảo đảm dựa trên bất đẳng thức tam giác.

## 11. Sai số khi kết hợp các đại lượng

Các quy tắc báo chữ số thường là cách tóm tắt gần đúng của phân tích sai số. Khi cần bảo đảm, nên dùng cận trực tiếp.

### Cộng và trừ

Nếu \(a,b\) được thay bằng \(\widehat{a},\widehat{b}\) với:

\[
|\widehat{a}-a|\le\alpha,
\qquad
|\widehat{b}-b|\le\beta,
\]

thì, chưa tính sai số mới của phép toán trên máy:

\[
|\, (\widehat{a}\pm\widehat{b})-(a\pm b)\,|
\le\alpha+\beta.
\]

Sai số tuyệt đối cộng lại trong cận. Với phép trừ, nếu hiệu thật rất nhỏ, sai số tương đối của hiệu có thể lớn dù mỗi toán hạng riêng lẻ có sai số tương đối nhỏ.

### Nhân

Giả sử \(a,b\ne0\), viết:

\[
\widehat{a}=a(1+\eta_a),
\qquad
\widehat{b}=b(1+\eta_b).
\]

Khi đó:

\[
\frac{\widehat{a}\widehat{b}-ab}{ab}
=\eta_a+\eta_b+\eta_a\eta_b.
\]

Nếu \(|\eta_a|\le\alpha\), \(|\eta_b|\le\beta\), có cận tương đối:

\[
\alpha+\beta+\alpha\beta.
\]

Khi các sai số nhỏ, số hạng tích thường nhỏ hơn hai số hạng bậc một, dẫn đến cách nói gần đúng rằng sai số tương đối cộng lại. Khi cần bảo đảm chính xác, giữ đầy đủ cận và cộng thêm sai số phép toán nếu có.

Không nên thay những cận này bằng quy tắc “luôn giữ số chữ số bằng toán hạng ít chữ số nhất” trong một lập luận đòi bảo đảm định lượng. Quy tắc chữ số là một quy ước báo cáo hữu ích ở một số bối cảnh, không mô tả hết cấu trúc sai số.

## 12. Khi kết quả là vectơ hoặc nhiều đại lượng

Với vectơ, có thể dùng một chuẩn để đo sai số:

\[
E_{\mathrm{abs}}=\|\widehat{\mathbf x}-\mathbf x\|,
\]

và khi \(\mathbf x\ne\mathbf0\):

\[
E_{\mathrm{rel}}=
\frac{\|\widehat{\mathbf x}-\mathbf x\|}{\|\mathbf x\|}.
\]

Cần công bố chuẩn đang dùng. Chuẩn vô cùng là:

\[
\|\mathbf x\|_\infty=\max_i|x_i|.
\]

Một sai số tương đối nhỏ theo chuẩn toàn vectơ có thể che sai số lớn ở một thành phần nhỏ.

Ví dụ:

\[
\mathbf x=\begin{bmatrix}1000\\0,001\end{bmatrix},
\qquad
\widehat{\mathbf x}=\begin{bmatrix}1000\\0,002\end{bmatrix}.
\]

Theo chuẩn vô cùng:

\[
E_{\mathrm{abs}}=0,001,
\qquad E_{\mathrm{rel}}=10^{-6}.
\]

Nhưng thành phần thứ hai có sai số tương đối bằng \(1\), tức \(100\%\). Nếu thành phần đó quan trọng, cần tiêu chí theo từng thành phần hoặc một cách chuẩn hóa phù hợp.

Nếu các thành phần có đơn vị khác nhau, việc gộp trực tiếp vào một chuẩn cần được giải thích. Có thể chuẩn hóa theo những thang đo có ý nghĩa trước khi so sánh.

## 13. So sánh hai kết quả gần đúng

Khi cả \(a\) lẫn \(b\) đều chỉ là kết quả gần đúng, đại lượng:

\[
|a-b|
\]

là độ lệch giữa chúng, chưa phải sai số thật của từng giá trị.

Một phép so sánh gần thường dùng:

\[
|a-b|\le
\operatorname{atol}
+\operatorname{rtol}\max(|a|,|b|).
\]

Cách này đối xứng theo hai giá trị. Nó khác với định nghĩa sai số tương đối dựa trên một giá trị đúng đã xác định ở mẫu số.

Giả mã minh họa:

```text
closeEnough(a, b, absoluteTolerance, relativeTolerance):
    require the tolerances are finite and nonnegative
    require a and b are finite

    difference = abs(a - b)
    scale = max(abs(a), abs(b))

    return difference <= absoluteTolerance + relativeTolerance * scale
```

Đây là tiêu chí gần theo ngưỡng trong miền đã nêu. Nó không tự chứng minh độ chính xác với một mục tiêu chưa biết, và một cài đặt thực tế vẫn cần xét miền biểu diễn của các phép tính trung gian.

Quan hệ gần theo ngưỡng cũng không có tính bắc cầu nói chung, nên không được dùng như dấu bằng trong mọi suy luận toán học.

## 14. Ví dụ hoàn chỉnh: báo cáo gần đúng của căn bậc hai

Giả sử cần gần đúng \(\sqrt2\), lấy:

\[
\widehat{x}=1,4142.
\]

Dùng tham chiếu đủ chính xác:

\[
x\approx1,4142135623730951.
\]

Khi đó:

\[
E_{\mathrm{abs}}
\approx1,35624\times10^{-5},
\]

và:

\[
E_{\mathrm{rel}}
\approx9,59005\times10^{-6}.
\]

Phần trăm sai số khoảng:

\[
0,000959005\%.
\]

Các kết luận khác nhau theo yêu cầu:

- Nếu cần sai số tuyệt đối không quá \(10^{-4}\), kết quả đáp ứng theo tham chiếu đã dùng.
- Nếu cần sai số tuyệt đối không quá \(10^{-6}\), kết quả chưa đáp ứng.
- Việc ghi thêm thành \(1,4142000000\) không làm giảm sai số.
- Nếu thuật toán nội bộ có kết quả chính xác hơn nhưng chỉ xuất \(1,4142\), người sử dụng dữ liệu xuất vẫn chỉ nhận mức gần đúng này.

Một báo cáo có ý nghĩa có thể viết:

> Giá trị xuất là 1,4142. So với tham chiếu có độ chính xác cao hơn nhiều mức cần đánh giá, sai số tuyệt đối khoảng 1,36 × 10⁻⁵ và sai số tương đối khoảng 9,59 × 10⁻⁶. Kết quả đáp ứng ngưỡng tuyệt đối 10⁻⁴.

Nếu tham chiếu có sai số đáng kể, phải đưa sai số tham chiếu vào cận như phần trước, thay vì coi mọi chữ số tham chiếu là đúng tuyệt đối.

## 15. Những lỗi thường gặp

| Lỗi | Cách sửa |
|---|---|
| Dùng \(\widehat{x}\) ở mẫu nhưng gọi là sai số tương đối theo giá trị đúng | Công bố giá trị làm tham chiếu và công thức cụ thể |
| Bỏ trị tuyệt đối ở mẫu khi giá trị đúng âm | Dùng \(|x|\) để sai số tương đối không âm |
| Chia cho \(0\) khi mục tiêu bằng \(0\) | Dùng sai số tuyệt đối hoặc một thang chuẩn hóa đã định nghĩa |
| Nhầm tỷ số với phần trăm | Nhân tỷ số với \(100\) khi chuyển sang phần trăm |
| Coi số chữ số in ra là độ chính xác | Đánh giá bằng sai số, cận sai số hoặc thông tin nguồn |
| Bỏ qua đơn vị của ngưỡng tuyệt đối | Chuyển đổi ngưỡng cùng đơn vị với dữ liệu |
| Coi tham chiếu gần đúng là đáp án chính xác | Tính đến sai số tham chiếu nếu nó không thể bỏ qua |
| Chỉ xét sai số khối kết quả trong khi một thành phần nhỏ rất quan trọng | Kiểm tra thêm theo thành phần hoặc chuẩn hóa phù hợp |

## 16. Bài tập thực hành

### Bài 1 — Tính ba đại lượng sai số

Cho \(x=-20\), \(\widehat{x}=-19,8\). Tính sai số có dấu theo quy ước của bài, sai số tuyệt đối và phần trăm sai số.

**Gợi ý kết quả.** Sai số có dấu là \(0,2\), sai số tuyệt đối \(0,2\), sai số tương đối \(0,01\), tương ứng \(1\%\).

### Bài 2 — Giá trị đúng bằng không

Mục tiêu bằng \(0\), kết quả là \(-10^{-8}\). Có thể dùng công thức sai số tương đối chuẩn không? Sai số tuyệt đối là bao nhiêu?

**Gợi ý kết quả.** Sai số tương đối không xác định; sai số tuyệt đối là \(10^{-8}\).

### Bài 3 — Đổi đơn vị

Một độ dài đúng là \(5\) mét, kết quả gần đúng là \(4,99\) mét. Tính sai số khi dùng mét và khi dùng centimet.

**Gợi ý kết quả.** Sai số tuyệt đối là \(0,01\) mét hoặc \(1\) centimet. Sai số tương đối ở cả hai cách viết bằng \(0,002=0,2\%\).

### Bài 4 — Đếm chữ số có nghĩa

Đếm chữ số có nghĩa trong \(0,02030\), \(2,030\times10^2\) và giải thích vì sao cách ghi \(2030\) có thể cần thêm ngữ cảnh.

**Gợi ý.** Hai cách ghi đầu đều có \(4\) chữ số có nghĩa. Số \(0\) cuối trong \(2030\) có thể chỉ hàng hoặc là thông tin độ chính xác; ký hiệu khoa học làm rõ hơn.

### Bài 5 — Tham chiếu không chính xác tuyệt đối

Kết quả tính được là \(10,02\). Tham chiếu là \(10,00\) với cận sai số \(0,005\). Tìm cận dưới và trên cho sai số tuyệt đối của kết quả.

**Gợi ý kết quả.** \(d=0,02\), nên sai số thật nằm trong \([0,015;0,025]\).

### Bài 6 — Sai số do hiển thị

Kết quả nội bộ có cận sai số \(0,0002\). Sau đó làm tròn gần nhất đến ba chữ số sau dấu phẩy. Tìm một cận đơn giản cho sai số đầu ra cuối cùng.

**Gợi ý kết quả.** Cận do hiển thị là \(0,0005\), nên cận tổng là \(0,0007\), chưa xét thêm nguồn sai số khác.

### Bài 7 — Sai số tương đối toàn cục và thành phần

Vì sao một vectơ có sai số tương đối theo chuẩn nhỏ vẫn có thể có một thành phần sai lệch nghiêm trọng? Hãy tự dựng một ví dụ gồm một thành phần lớn và một thành phần nhỏ.

**Gợi ý.** Mẫu số của chuẩn toàn vectơ có thể bị chi phối bởi thành phần lớn. Cần xem mục tiêu có đòi từng thành phần đáp ứng một mức riêng hay không.

## 17. Quy trình báo cáo một kết quả gần đúng

Một báo cáo ngắn nhưng đủ nghĩa cần nêu:

1. Đại lượng đích và đơn vị.
2. Kết quả gần đúng thực sự được xuất cho người dùng.
3. Giá trị tham chiếu hoặc cách tạo cận sai số.
4. Sai số tuyệt đối, sai số tương đối nếu có nghĩa, và tiêu chí chấp nhận.
5. Mức chính xác của dữ liệu hoặc tham chiếu nếu nó ảnh hưởng kết luận.
6. Quy tắc làm tròn và số chữ số báo cáo phù hợp.

Sai số tuyệt đối trả lời “lệch bao nhiêu theo đơn vị của đại lượng”; sai số tương đối trả lời “độ lệch lớn tới mức nào so với giá trị cần tìm”. Chữ số có nghĩa giúp trình bày kết quả, còn độ tin cậy của những chữ số ấy cần được hỗ trợ bằng dữ liệu, cận sai số và các giả thiết đã nêu.