# Tính ổn định của phương pháp và lan truyền sai số

Máy tính thực hiện một chuỗi phép toán hữu hạn với các số có khả năng biểu diễn hữu hạn. Sai số xuất hiện ở một bước có thể bị giảm đi, giữ nguyên hoặc khuếch đại ở những bước sau. Vì vậy, một công thức đúng trong số học chính xác chưa đủ để bảo đảm một cách tính đáng tin cậy.

**Tính ổn định số** mô tả cách một phương pháp phản ứng với những nhiễu nhỏ phát sinh trong quá trình tính. Để hiểu tính ổn định, cần phân biệt nó với **độ nhạy của bài toán**: có những bài toán mà dữ liệu chỉ thay đổi rất nhỏ cũng làm nghiệm thay đổi lớn, dù thuật toán được thiết kế tốt.

Bài học này xây dựng mô hình lan truyền sai số, giải thích sai số xuôi và sai số ngược, rồi áp dụng vào phép trừ gần nhau, tính tổng và các quá trình lặp.

## 1. Bài toán và thuật toán là hai tầng khác nhau

Giả sử bài toán toán học là tính:

\[
y=f(x).
\]

Dữ liệu đưa vào máy có thể là \(\widetilde{x}=x+\delta x\), và thuật toán trả về \(\widehat{y}\). Khi đó:

\[
\widehat{y}-f(x)
=
\bigl[f(\widetilde{x})-f(x)\bigr]
+
\bigl[\widehat{y}-f(\widetilde{x})\bigr].
\]

Hai phần bên phải có ý nghĩa khác nhau:

- Phần thứ nhất là ảnh hưởng của thay đổi dữ liệu lên bài toán.
- Phần thứ hai là sai lệch do quá trình tính so với giá trị chính xác tại dữ liệu đã nhập.

Một phương pháp ổn định cố gắng không thêm sự khuếch đại sai số không cần thiết. Nó không thể xóa bỏ sự nhạy vốn có của bài toán đối với dữ liệu.

Ví dụ, tính \(1/(1-x)\) khi \(x\) rất gần \(1\) là một bài toán nhạy: một thay đổi nhỏ của mẫu số có thể làm kết quả thay đổi mạnh. Chuyển sang một công thức lập trình khác không làm thông tin thiếu chính xác trong \(x\) trở nên chính xác hơn.

## 2. Mô hình sai số làm tròn cục bộ

Một mô hình thường dùng cho phép toán cơ bản là:

\[
\operatorname{fl}(a\mathbin{\circ}b)
=(a\mathbin{\circ}b)(1+\delta),
\qquad |\delta|\le u,
\]

trong đó:

- \(\operatorname{fl}\) là kết quả được làm tròn trên máy.
- \(\circ\) là phép toán đang xét.
- \(u\) là một cận sai số làm tròn tương đối của mô hình số học.

Mô hình này cần những điều kiện phù hợp, chẳng hạn phép toán có nghĩa, kết quả thuộc miền mà cận tương đối áp dụng và không xảy ra tràn số. Gần các giới hạn biểu diễn, đặc biệt khi kết quả quá nhỏ, có thể cần một mô hình sai số khác hoặc thêm thành phần sai số tuyệt đối.

Không nên dùng công thức trên như một bảo đảm vô điều kiện cho mọi hàm thư viện, mọi giá trị đặc biệt và mọi cách thực thi.

Điểm quan trọng là mỗi bước chỉ tạo một sai số nhỏ chưa có nghĩa tổng sai số cuối cùng nhỏ. Những bước sau còn biến đổi và có thể khuếch đại sai số ấy.

## 3. Lan truyền sai số qua một hàm

Với hàm một biến khả vi và nhiễu \(\delta x\) đủ nhỏ:

\[
f(x+\delta x)-f(x)
\approx f'(x)\delta x.
\]

Đây là xấp xỉ bậc một, không phải một đẳng thức chính xác cho mọi nhiễu.

Độ nhạy tuyệt đối cục bộ được phản ánh bởi \(|f'(x)|\). Nếu \(x\ne0\) và \(f(x)\ne0\), hệ số điều kiện tương đối cục bộ là:

\[
\kappa_f(x)=\left|\frac{xf'(x)}{f(x)}\right|.
\]

Khi mô hình tuyến tính hóa còn phù hợp:

\[
\frac{|\delta y|}{|y|}
\approx
\kappa_f(x)\frac{|\delta x|}{|x|}.
\]

### Ví dụ: bài toán nhạy gần điểm kỳ dị

Với:

\[
f(x)=\frac1{1-x},\qquad x\ne1,
\]

ta có:

\[
\kappa_f(x)=\left|\frac{x}{1-x}\right|.
\]

Tại \(x=0,999\), hệ số này bằng \(999\). Nếu tăng dữ liệu thêm \(10^{-6}\), kết quả đổi từ:

\[
f(0,999)=1000
\]

thành:

\[
f(0,999001)=\frac1{0,000999}
\approx1001,001001.
\]

Sai số tương đối đầu ra cỡ \(10^{-3}\), lớn hơn nhiều sai số tương đối đầu vào cỡ \(10^{-6}\). Hiện tượng này có nguồn gốc từ bài toán, ngay cả khi phép tính sau khi nhập dữ liệu được thực hiện chính xác.

### Nhiều biến

Với \(\mathbf y=F(\mathbf x)\), tuyến tính hóa sử dụng ma trận Jacobi:

\[
\delta\mathbf y\approx J_F(\mathbf x)\delta\mathbf x.
\]

Suy ra:

\[
\|\delta\mathbf y\|
\lesssim\|J_F(\mathbf x)\|\,\|\delta\mathbf x\|,
\]

với chuẩn ma trận tương ứng và nhiễu đủ nhỏ. Cần chọn chuẩn và cách đo nhiễu phù hợp với ý nghĩa các thành phần dữ liệu.

## 4. Lan truyền qua nhiều tầng tính toán

Xét một chuỗi:

\[
z=g(x),\qquad y=f(z).
\]

Giả sử dữ liệu bị nhiễu \(\delta x\), bước tính \(g\) thêm sai số \(\eta_g\), và bước tính \(f\) thêm sai số \(\eta_f\). Ở mức xấp xỉ bậc một:

\[
\delta y
\approx
f'(g(x))g'(x)\delta x
+f'(g(x))\eta_g
+\eta_f.
\]

Sai số sinh ở tầng đầu phải đi qua đạo hàm của các tầng sau. Vì vậy, cùng một sai số cục bộ có thể ảnh hưởng rất khác tùy vị trí nó xuất hiện.

Trong một đồ thị tính toán lớn, cách phân tích tương tự được thực hiện dọc các nhánh và tại các phép kết hợp. Điều này giúp xác định bước nào cần độ chính xác cao hơn hoặc cần được biến đổi công thức.

Các cận sai số thường dùng trị tuyệt đối để không dựa vào việc sai số tình cờ triệt tiêu. Kết quả thực tế có thể tốt hơn cận, nhưng một bảo đảm không nên trông chờ vào sự may mắn đó.

## 5. Sai số xuôi và sai số ngược

### Sai số xuôi

Sai số xuôi so sánh đầu ra tính được với đầu ra đúng cho dữ liệu mục tiêu:

\[
\|\widehat{y}-f(x)\|.
\]

Đó là câu hỏi: “Kết quả đã sai bao nhiêu?”

### Sai số ngược

Phân tích sai số ngược tìm một nhiễu dữ liệu \(\delta x\) sao cho:

\[
\widehat{y}=f(x+\delta x).
\]

Đó là câu hỏi: “Kết quả này là đáp án chính xác của một bài toán gần bài toán ban đầu đến mức nào?”

Một phương pháp được gọi là ổn định ngược khi sai số ngược được khống chế nhỏ theo một mô hình phù hợp, thường ở mức liên quan tới sai số làm tròn. Phát biểu đầy đủ cần chỉ rõ loại nhiễu, chuẩn hoặc cách đo theo từng thành phần, cũng như sự phụ thuộc vào kích thước bài toán.

Không phải mọi thuật toán đều có thể hoặc cần được mô tả bằng cùng một loại ổn định ngược. Thuật ngữ “ổn định” luôn cần gắn với tiêu chí cụ thể.

### Liên hệ giữa hai loại sai số

Nếu phương pháp ổn định ngược và bài toán có điều kiện tốt, sai số xuôi thường được khống chế tốt. Ở mức bậc một:

\[
\text{sai số xuôi tương đối}
\approx
\text{hệ số điều kiện}
\times
\text{sai số ngược tương đối}.
\]

Nếu hệ số điều kiện lớn, sai số ngược nhỏ vẫn có thể đi kèm sai số xuôi lớn. Vì vậy, “giải chính xác một bài toán gần đúng” chưa đồng nghĩa “nghiệm gần đáp án đúng” trong mọi trường hợp.

## 6. Phép trừ hai số gần nhau

Giả sử cần tính \(d=a-b\), nhưng đầu vào đã có sai số \(\eta_a,\eta_b\). Ngay cả trước sai số của phép trừ cuối cùng:

\[
\widetilde{d}-d=\eta_a-\eta_b.
\]

Do đó:

\[
|\widetilde{d}-d|\le|\eta_a|+|\eta_b|.
\]

Nếu mỗi đầu vào có sai số tương đối không quá \(\varepsilon\), thì với \(a\ne b\):

\[
\frac{|\widetilde{d}-d|}{|d|}
\le
\varepsilon\frac{|a|+|b|}{|a-b|}.
\]

Khi \(a,b\) gần nhau, mẫu số nhỏ nên sai số tương đối của hiệu có thể rất lớn.

Điều này thường được gọi là hiện tượng triệt tiêu. Cần hiểu chính xác: phép trừ có thể làm lộ và khuếch đại sai số đã có trong các toán hạng. Không nhất thiết bản thân phép trừ cuối cùng luôn tạo một sai số tuyệt đối lớn.

### Ví dụ về hai công thức tương đương

Với \(x\ge0\), xét:

\[
f(x)=\sqrt{x+1}-\sqrt{x}.
\]

Nhân với biểu thức liên hợp:

\[
\boxed{f(x)=\frac1{\sqrt{x+1}+\sqrt{x}}.}
\]

Công thức đầu lấy hiệu hai số gần nhau khi \(x\) lớn. Công thức sau tránh phép trừ đó.

Để thấy cơ chế, dùng mô hình minh họa giữ \(3\) chữ số có nghĩa sau mỗi bước. Với \(x=100\):

\[
\sqrt{101}\approx10,0498756\longrightarrow10,0,
\qquad \sqrt{100}=10,0.
\]

Cách tính trực tiếp cho hiệu bằng \(0\). Cách liên hợp tính gần đúng:

\[
\frac1{10,0+10,0}=0,05,
\]

gần giá trị đúng khoảng \(0,0498756\) hơn nhiều.

Đây là ví dụ về bất ổn do cách tổ chức tính, không chỉ do hàm gốc nhạy. Thật vậy, với \(x>0\), hệ số điều kiện tương đối của hàm trên là:

\[
\kappa_f(x)=\frac12\sqrt{\frac{x}{x+1}}<\frac12.
\]

Hàm không nhạy tương đối theo \(x\) trong miền này, nhưng công thức trừ trực tiếp có thể đánh mất độ chính xác.

Công thức liên hợp vẫn cần được xem xét dưới giới hạn biểu diễn của số học đang dùng; việc tránh một nguồn mất chính xác không bảo đảm mọi đầu vào đều không thể tràn hoặc gặp vấn đề khác.

## 7. Sai số trong tính tổng

Cho:

\[
s=\sum_{i=1}^{n}x_i.
\]

Một cách tính là cộng tuần tự:

\[
s_1=x_1,\qquad s_k=\operatorname{fl}(s_{k-1}+x_k).
\]

Nếu các đầu vào được xem là chính xác trong biểu diễn đang dùng, mỗi phép cộng thỏa mô hình làm tròn và không có vấn đề về miền biểu diễn, có cận dạng:

\[
|\widehat{s}-s|
\le\gamma_{n-1}\sum_{i=1}^{n}|x_i|,
\]

với:

\[
\gamma_m=\frac{mu}{1-mu},\qquad mu<1.
\]

Với \(mu\) nhỏ, \(\gamma_m\) xấp xỉ \(mu\). Cận này cho thấy độ dài chuỗi cộng ảnh hưởng mức sai số có thể tích lũy.

Nếu \(s\ne0\), chia hai vế cho \(|s|\):

\[
\frac{|\widehat{s}-s|}{|s|}
\le
\gamma_{n-1}
\frac{\sum_i|x_i|}{|\sum_i x_i|}.
\]

Tỷ số:

\[
\kappa_{\mathrm{sum}}=
\frac{\sum_i|x_i|}{|\sum_i x_i|}
\]

phản ánh độ nhạy của phép tính tổng đối với nhiễu tương đối theo từng thành phần. Nếu các số trái dấu triệt tiêu mạnh, tỷ số có thể lớn.

### Thay đổi cách cộng

Cộng theo cây cân bằng giảm số tầng mà một dữ liệu phải đi qua từ cỡ \(n\) xuống cỡ \(\log n\). Trong cùng mô hình phù hợp, cận có thể được viết với hệ số \(\gamma_{\lceil\log_2n\rceil}\) thay cho hệ số tuyến tính theo số phép cộng tuần tự.

Cộng có bù sử dụng một biến phụ để theo dõi phần sai số bị mất ở mỗi bước. Một dạng giả mã là:

```text
compensatedSum(values):
    sum = 0
    compensation = 0

    for x in values:
        y = x - compensation
        next = sum + y
        compensation = (next - sum) - y
        sum = next

    return sum
```

Việc bảo toàn đúng các bước đánh giá biểu thức là một phần của cài đặt phương pháp này. Nó thường cải thiện độ chính xác so với cộng tuần tự đơn giản, nhưng không thể khôi phục thông tin đã mất trước khi dữ liệu được đưa vào, cũng không bảo đảm đúng mọi bit cho mọi bộ dữ liệu.

Chọn thứ tự hoặc phương pháp cộng tốt là xử lý sai số thuật toán. Nếu tổng thật vốn quá nhạy với dữ liệu, vẫn cần báo sự nhạy đó.

## 8. Lan truyền sai số trong quá trình lặp

Xét một quá trình tuyến tính:

\[
x_{k+1}=a_kx_k+b_k.
\]

Giả sử giá trị tính được thỏa:

\[
\widehat{x}_{k+1}=a_k\widehat{x}_k+b_k+\eta_k,
\]

trong đó \(\eta_k\) gộp nhiễu cục bộ của lần cập nhật. Đặt:

\[
e_k=\widehat{x}_k-x_k.
\]

Trừ hai công thức:

\[
\boxed{e_{k+1}=a_ke_k+\eta_k.}
\]

Sai số cũ được nhân với \(a_k\), rồi cộng thêm sai số mới.

Nếu \(|a_k|\le L\) và \(|\eta_k|\le\varepsilon\), suy ra:

\[
|e_{k+1}|\le L|e_k|+\varepsilon.
\]

Mở truy hồi:

\[
|e_n|
\le L^n|e_0|
+\varepsilon\sum_{j=0}^{n-1}L^j.
\]

### Ba chế độ cơ bản

| Giá trị của \(L\) | Cận đóng góp của nhiễu cục bộ | Diễn giải |
|---|---|---|
| \(0\le L<1\) | Không vượt \(\varepsilon/(1-L)\) | Sai số cũ bị giảm, nhưng vẫn có nền nhiễu do cập nhật mới |
| \(L=1\) | Không vượt \(n\varepsilon\) | Nhiễu có thể tích lũy tuyến tính |
| \(L>1\) | \(\varepsilon(L^n-1)/(L-1)\) | Có khả năng khuếch đại theo hàm mũ |

Đây là các cận trên dựa trên trị tuyệt đối. Chúng mô tả mức xấu có thể xảy ra, không khẳng định mọi lần chạy đều đạt đúng mức đó.

### Ví dụ: giữ một giá trị bằng một truy hồi nhạy

Trong số học chính xác, với \(x_0=1\) và:

\[
x_{k+1}=2x_k-1,
\]

ta có \(x_k=1\) ở mọi bước. Nhưng nếu có sai lệch ban đầu \(e_0\) và tạm bỏ nhiễu mới:

\[
e_k=2^ke_0.
\]

Nếu mục tiêu chỉ là tạo giá trị hằng \(1\), cách dùng truy hồi này đưa vào một cơ chế khuếch đại không cần thiết. Nếu mục tiêu là nghiên cứu chính hệ động lực với dữ liệu đầu bị nhiễu, sự khuếch đại lại là độ nhạy của quá trình cần mô hình hóa. Ý nghĩa của “ổn định” phải được xét theo bài toán đang giải.

## 9. Bước tính có thể quyết định ổn định của phương pháp

Một ví dụ về lựa chọn tham số là phương trình:

\[
y'(t)=-\lambda y(t),\qquad \lambda>0.
\]

Nghiệm chính xác giảm theo:

\[
y(t)=y(0)e^{-\lambda t}.
\]

Phương pháp Euler tiến với bước \(h>0\) cho:

\[
y_{k+1}=y_k-h\lambda y_k
=(1-\lambda h)y_k.
\]

Sai số hoặc nhiễu giữa các trạng thái bị nhân với cùng hệ số \(1-\lambda h\). Để cơ chế này làm nhiễu giảm qua các bước, cần:

\[
|1-\lambda h|<1,
\]

tức:

\[
\boxed{0<h<\frac2\lambda.}
\]

Nếu \(h>2/\lambda\), độ lớn hệ số lớn hơn \(1\), nên phương pháp có thể tạo dao động tăng dần dù nghiệm thật đang suy giảm. Tại \(h=2/\lambda\), hệ số là \(-1\): độ lớn không giảm và dấu luân phiên.

Ví dụ này cho thấy có những bất ổn xuất phát từ cách rời rạc hóa và lựa chọn bước, không chỉ từ kiểu số.

### Ổn định vẫn chưa đủ cho chính xác

Với \(\lambda=1,h=1\), hệ số cập nhật bằng \(0\), nên phương pháp đưa nghiệm về \(0\) sau một bước. Trong khi đó, nghiệm thật sau một đơn vị thời gian là \(y(0)e^{-1}\), không bằng \(0\) nếu \(y(0)\ne0\).

Vì vậy, bước tính có thể nằm trong miền làm nhiễu giảm mà vẫn quá thô để đạt độ chính xác mong muốn. Cần kiểm soát cả sai số xấp xỉ của phương pháp lẫn sự khuếch đại sai số.

## 10. Nhiễu nhiều chiều và giới hạn của việc nhìn từng hệ số

Với quá trình vectơ:

\[
\mathbf e_{k+1}=A_k\mathbf e_k+\boldsymbol\eta_k,
\]

một cận đơn giản dùng chuẩn ma trận:

\[
\|\mathbf e_{k+1}\|
\le\|A_k\|\,\|\mathbf e_k\|+\|\boldsymbol\eta_k\|.
\]

Nếu \(\|A_k\|\le L\), có thể áp dụng lập luận tổng hình học tương tự trường hợp vô hướng.

Trong nhiều chiều, sự tương tác giữa các thành phần có thể tạo khuếch đại tạm thời. Chẳng hạn:

\[
A=\begin{bmatrix}1/2&M\\0&1/2\end{bmatrix}.
\]

Một nhiễu \((0,\varepsilon)^T\) được biến sau một bước thành:

\[
\begin{bmatrix}M\varepsilon\\\varepsilon/2\end{bmatrix}.
\]

Nếu \(|M|\) lớn, nhiễu tăng mạnh ngay ở bước đầu. Dù hai trị riêng đều bằng \(1/2\), không thể chỉ nhìn trị riêng rồi kết luận rằng độ lớn sai số giảm ở mọi bước.

Với ma trận này, các lũy thừa cuối cùng vẫn tiến về ma trận không, nhưng quá trình có thể trải qua giai đoạn khuếch đại trước đó. Khi đánh giá một phép tính hữu hạn, hành vi trong các bước thực sự chạy cũng quan trọng như giới hạn dài hạn.

## 11. Tách các nguồn sai số trong mô hình truy hồi

Trong một phương pháp xấp xỉ, sai số cập nhật có thể gồm:

\[
e_{k+1}=a_ke_k+\tau_k+\rho_k,
\]

trong đó:

- \(\tau_k\) là sai lệch cục bộ do mô hình xấp xỉ hoặc rời rạc hóa, theo quy ước đang dùng.
- \(\rho_k\) là nhiễu do tính toán số học.

Giảm bước hoặc tăng độ phân giải có thể làm \(\tau_k\) giảm, nhưng thường tăng số bước. Khi số bước tăng, sai số làm tròn có thêm cơ hội tích lũy. Vì vậy, kết quả không nhất thiết cải thiện vô hạn khi cứ giảm bước.

Một phân tích phù hợp cần biết:

1. Mỗi sai số cục bộ có độ lớn ra sao?
2. Các sai số đó được truyền tới đầu ra bằng hệ số nào?
3. Số bước thay đổi thế nào khi tăng độ chính xác?
4. Sai số dữ liệu hoặc sai số mô hình có còn chiếm ưu thế không?

Không nên gán mọi sai khác quan sát được cho sai số làm tròn. Một công thức rời rạc hóa sai hoặc một mô hình thiếu điều kiện có thể tạo sai lệch lớn hơn nhiều.

## 12. Cách khảo sát ổn định trong thực hành

### Đổi công thức nhưng giữ bài toán

So sánh hai biểu thức tương đương, như hiệu hai căn và dạng liên hợp. Nếu một cách giữ được độ chính xác tốt hơn ở miền đã phân tích, đó là bằng chứng về ảnh hưởng của cách tổ chức tính.

### Tăng độ chính xác số học

Nếu thay đổi độ chính xác làm kết quả thay đổi đáng kể, sai số số học có thể đang quan trọng. Tuy nhiên, sự ổn định qua vài mức không tự chứng minh mô hình đúng hoặc sai số dữ liệu nhỏ.

### Nhiễu đầu vào có kiểm soát

Thay đổi dữ liệu một lượng đã biết, đo thay đổi đầu ra và so sánh với phân tích điều kiện. Cần giữ nhiễu trong miền mà mô hình tuyến tính hóa còn thích hợp.

### Theo dõi sai số hoặc phần dư qua các bước

Nếu có nghiệm tham chiếu, theo dõi sai số trực tiếp. Nếu không, phần dư và các bất biến có thể hữu ích, nhưng phải xét quan hệ của chúng với sai số nghiệm.

### So sánh phương pháp độc lập

Hai cách giải có cấu trúc khác nhau có thể giúp phát hiện sai lệch. Sự đồng ý là bằng chứng hỗ trợ, không phải một định lý nếu cả hai cùng phụ thuộc vào giả thiết sai.

Các phép thử trên khảo sát hành vi ở miền đã thử. Một kết luận phổ quát về ổn định vẫn cần phân tích hoặc một bảo đảm phù hợp.

## 13. Những cách diễn đạt dễ gây hiểu nhầm

| Phát biểu | Điều cần sửa hoặc bổ sung |
|---|---|
| “Mỗi phép toán chỉ sai rất ít nên kết quả cuối cũng sai rất ít” | Phải xét số bước và các hệ số khuếch đại |
| “Bài toán nhạy chứng tỏ thuật toán kém” | Độ nhạy thuộc bài toán; cần đánh giá riêng sai số do thuật toán |
| “Thuật toán ổn định nên mọi chữ số kết quả đều đúng” | Cần xét điều kiện của bài toán, sai số đầu vào và độ chính xác số học |
| “Trừ hai số gần nhau luôn sai” | Cần phân tích độ chính xác toán hạng và sai số của hiệu; không phải mọi phép trừ như vậy đều tạo sai số lớn |
| “Tăng số vòng luôn cải thiện kết quả” | Nhiễu có thể tích lũy hoặc bị khuếch đại; có thể đạt nền sai số |
| “Giảm bước luôn tốt hơn” | Cần cân bằng sai số xấp xỉ, số bước và sai số làm tròn |
| “Kết quả giống nhau qua nhiều lần chạy nên chính xác” | Tái lập và chính xác là hai thuộc tính khác nhau |

Một báo cáo tốt ghi cả phương pháp, miền đầu vào, mô hình sai số, thang đo và mức bằng chứng của kết luận.

## 14. Bài tập thực hành

### Bài 1 — Phân biệt điều kiện và ổn định

Một dữ liệu đầu vào có sai số tương đối cỡ \(10^{-8}\). Bài toán có hệ số điều kiện tương đối cỡ \(10^6\) trong miền đang xét. Ước lượng bậc một cho sai số tương đối đầu ra là bao nhiêu nếu không xét thêm sai số thuật toán?

**Gợi ý.** Cỡ \(10^{-2}\), khi nhiễu đủ nhỏ và tuyến tính hóa phù hợp. Đây là một ước lượng theo mô hình, không phải một đẳng thức cho mọi dữ liệu.

### Bài 2 — Tìm công thức tránh triệt tiêu

Với \(x\ne0\) và \(x>-1\), biến đổi:

\[
\frac{\sqrt{1+x}-1}{x}
\]

thành một biểu thức tránh lấy hiệu hai số gần nhau khi \(x\) gần \(0\).

**Gợi ý kết quả.** Nhân liên hợp được:

\[
\frac1{\sqrt{1+x}+1}.
\]

Biểu thức mới còn có giá trị tại \(x=0\), bằng \(1/2\), là giới hạn của biểu thức ban đầu. Việc mở rộng miền cần được nói rõ.

### Bài 3 — Nhiễu giảm nhưng không biến mất

Cho \(|e_{k+1}|\le\frac12|e_k|+10^{-6}\) và \(e_0=0\). Tìm cận trên độc lập với số bước.

**Gợi ý kết quả.** \(|e_n|\le10^{-6}\sum_{j=0}^{n-1}(1/2)^j<2\times10^{-6}\). Phép co làm giảm sai số cũ, nhưng nhiễu mới tạo một nền sai số.

### Bài 4 — Nhiễu khuếch đại

Cho \(e_{k+1}=2e_k\), \(e_0=10^{-9}\). Tìm công thức và nêu điều gì xảy ra khi tiếp tục lặp.

**Gợi ý kết quả.** \(e_k=2^k10^{-9}\). Sai lệch ban đầu bị khuếch đại theo hàm mũ; việc tăng số bước không cải thiện nó.

### Bài 5 — Bước Euler

Với \(y'=-4y\), tìm miền bước dương làm hệ số Euler tiến có độ lớn nhỏ hơn \(1\). Bước \(h=0,6\) có đáp ứng không?

**Gợi ý kết quả.** Cần \(0<h<1/2\). Với \(h=0,6\), hệ số \(1-4h=-1,4\), có độ lớn lớn hơn \(1\).

### Bài 6 — Tổng nhạy

Xét tổng \(1000+(-999)+0,001\). Tính tỷ số \(\sum|x_i|/|\sum x_i|\) và giải thích điều nó mô tả.

**Gợi ý.** Tổng bằng \(1,001\), tổng trị tuyệt đối bằng \(1999,001\), nên tỷ số khoảng \(1997\). Tổng tương đối nhạy với nhiễu theo từng thành phần vì các số lớn trái dấu triệt tiêu mạnh.

## 15. Quy trình phân tích một phương pháp

Để đánh giá ổn định và lan truyền sai số, có thể thực hiện theo thứ tự:

1. Viết bài toán toán học độc lập với cách cài đặt.
2. Xác định miền, đơn vị và cách đo sai số tuyệt đối hoặc tương đối.
3. Phân tích độ nhạy của đầu ra đối với dữ liệu.
4. Viết các bước tính và mô hình sai số cục bộ phù hợp.
5. Theo dõi sai số qua đạo hàm, ma trận hoặc truy hồi.
6. Tìm nguồn khuếch đại: triệt tiêu, nhân lặp, tham số bước hoặc biểu diễn không phù hợp.
7. Biến đổi công thức hoặc phương pháp khi có thể, rồi kiểm tra lại cùng bài toán.
8. Báo cáo sai số xuôi, sai số ngược hoặc cận liên quan với đúng giả thiết của chúng.

Tính ổn định giúp giải thích vì sao hai cách tính cùng một công thức toán học có thể cho chất lượng rất khác. Khi kết hợp phân tích điều kiện của bài toán với mô hình lan truyền sai số của phương pháp, ta có thể xác định phần nào cần đổi thuật toán, phần nào cần dữ liệu tốt hơn và phần nào cần được thể hiện trong giới hạn độ chính xác của kết quả.