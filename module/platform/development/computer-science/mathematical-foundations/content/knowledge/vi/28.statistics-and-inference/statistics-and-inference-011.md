# Ước lượng hợp lý cực đại và ý tưởng suy luận Bayes

Quan sát bảy lần thành công trong mười phép thử gợi ý xác suất thành công khoảng 0,7. Nhưng vì sao dùng con số đó? Một cách lập luận là tìm tham số làm dữ liệu đã thấy có xác suất lớn nhất. Một cách khác là kết hợp mô hình dữ liệu với thông tin tiên nghiệm để tạo phân bố về tham số sau khi quan sát.

Hai cách dẫn tới **ước lượng hợp lý cực đại**, thường viết MLE, và **suy luận Bayes**. Chúng dùng chung mô hình xác suất của dữ liệu nhưng đặt câu hỏi khác nhau. MLE chọn một giá trị tham số; Bayes mô tả sự bất định của tham số bằng phân bố hậu nghiệm và dùng phân bố đó cho các kết luận tiếp theo.

Trong chương **Thống kê và suy luận**, bài học này xây dựng hai cách tiếp cận qua một ví dụ Bernoulli, phân biệt hợp lý với xác suất của tham số và giải thích sự khác nhau giữa MLE, trung bình hậu nghiệm, MAP và dự đoán.

## 1. Mô hình dữ liệu và tham số chưa biết

Giả sử dữ liệu:

\[
\mathbf X=(X_1,\ldots,X_n)
\]

được tạo theo một họ phân bố phụ thuộc tham số \(\theta\in\Theta\). Ký hiệu hàm khối hoặc mật độ chung của dữ liệu là:

\[
f_\theta(\mathbf x).
\]

Có hai cách nhìn cùng biểu thức:

- Giữ \(\theta\) cố định, cho \(\mathbf x\) thay đổi: đây là mô hình phân bố dữ liệu.
- Giữ dữ liệu đã quan sát \(\mathbf x\) cố định, cho \(\theta\) thay đổi: đây là hàm hợp lý theo tham số.

Nếu các quan sát độc lập và cùng phân bố:

\[
f_\theta(\mathbf x)=\prod_{i=1}^{n}f_\theta(x_i).
\]

Giả thiết độc lập xuất hiện ở bước tách tích này. Nếu dữ liệu có phụ thuộc, cần dùng phân bố chung phù hợp hoặc một mô hình có điều kiện; không nhân tùy ý các phân bố riêng lẻ.

### Ví dụ xuyên suốt

Cho \(X_i\) là chỉ báo một phép thử thành công. Giả sử các phép thử độc lập, cùng xác suất \(p\):

\[
P_p(X_i=1)=p,
\qquad
P_p(X_i=0)=1-p.
\]

Tham số là \(p\in[0,1]\). Với dữ liệu cụ thể, gọi:

\[
s=\sum_{i=1}^{n}x_i
\]

là số thành công. Câu hỏi là dữ liệu cung cấp thông tin gì về \(p\).

## 2. Hàm hợp lý không phải phân bố xác suất của tham số

Với dữ liệu cố định \(\mathbf x\), định nghĩa:

\[
\boxed{L(\theta;\mathbf x)=f_\theta(\mathbf x).}
\]

Hợp lý so sánh những tham số theo mức phù hợp mà mô hình gán cho dữ liệu đã quan sát.

Trong ví dụ Bernoulli:

\[
\boxed{L(p;\mathbf x)=p^s(1-p)^{n-s}.}
\]

Các giá trị \(L(p;\mathbf x)\) không bắt buộc cộng hoặc tích phân theo \(p\) bằng 1. Chúng chưa phải một phân bố xác suất trên các giả thuyết tham số.

Nếu dữ liệu liên tục, \(f_\theta(\mathbf x)\) là mật độ tại dữ liệu, không phải xác suất của đúng điểm dữ liệu đó. Mật độ có thể lớn hơn 1 mà không vi phạm quy tắc xác suất.

### 2.1. Giữ dãy đầy đủ hay chỉ giữ số thành công?

Nếu quan sát cả dãy \(\mathbf x\), hợp lý là \(p^s(1-p)^{n-s}\).

Nếu dữ liệu được ghi là số thành công \(S=s\), hàm khối nhị thức cho:

\[
L(p;s)=\binom ns p^s(1-p)^{n-s}.
\]

Hai biểu thức khác hệ số \(\binom ns\), nhưng hệ số đó không phụ thuộc \(p\). Vì vậy chúng cho cùng thứ tự so sánh tham số và cùng cực đại.

Trong mô hình Bernoulli i.i.d., thông tin về \(p\) trong dãy được tóm tắt bởi số thành công. Điều này phụ thuộc mô hình: nếu xác suất thay đổi theo vị trí hoặc có phụ thuộc theo thời gian, thứ tự dữ liệu có thể mang thêm thông tin.

### 2.2. Có thể bỏ những hệ số nào?

Khi chỉ tối ưu theo \(\theta\), có thể bỏ một hệ số dương không phụ thuộc \(\theta\). Không được bỏ những phần tuy trông giống hằng số nhưng thực tế phụ thuộc tham số hoặc quyết định miền hỗ trợ.

Khi tính xác suất chuẩn hóa hoặc so sánh những mô hình dữ liệu khác nhau, những hệ số từng được bỏ trong một bài tối ưu đơn có thể cần được khôi phục. Một biểu thức chỉ tỷ lệ với hợp lý không tự cho đủ mọi đại lượng suy luận.

## 3. Ước lượng hợp lý cực đại

MLE chọn tham số đạt giá trị hợp lý lớn nhất:

\[
\boxed{\widehat\theta_{\mathrm{MLE}}\in\arg\max_{\theta\in\Theta}L(\theta;\mathbf x).}
\]

Trước khi quan sát, \(\widehat\theta_{\mathrm{MLE}}\) là một thống kê ngẫu nhiên vì phụ thuộc mẫu. Sau khi quan sát, nó là một giá trị tính được.

MLE hỏi:

> Trong họ mô hình đã chọn, tham số nào làm dữ liệu quan sát có hợp lý cao nhất?

Nó không tự trả lời xác suất tham số bằng giá trị đó, và không tự cung cấp khoảng bất định.

### 3.1. Log-hợp lý

Vì logarit tăng, tối đa hóa hợp lý dương tương đương tối đa hóa:

\[
\ell(\theta)=\log L(\theta;\mathbf x).
\]

Với dữ liệu độc lập:

\[
\ell(\theta)=\sum_{i=1}^{n}\log f_\theta(x_i).
\]

Chuyển tích thành tổng giúp đạo hàm thuận tiện và tránh việc nhân rất nhiều số nhỏ trong tính toán.

Những tham số gán xác suất hoặc mật độ bằng 0 cho dữ liệu có log-hợp lý bằng \(-\infty\). Không coi đây là một số thực thông thường rồi tiếp tục các phép biến đổi không hợp lệ.

## 4. Tính MLE cho xác suất Bernoulli

Với \(0<s<n\) và \(0<p<1\):

\[
\ell(p)=s\log p+(n-s)\log(1-p).
\]

Đạo hàm:

\[
\ell'(p)=\frac sp-\frac{n-s}{1-p}.
\]

Cho đạo hàm bằng 0:

\[
s(1-p)=(n-s)p
\implies s=np.
\]

Vậy ứng viên là:

\[
\boxed{\widehat p_{\mathrm{MLE}}=\frac sn.}
\]

Đạo hàm bậc hai:

\[
\ell''(p)=-\frac{s}{p^2}-\frac{n-s}{(1-p)^2}<0,
\]

nên log-hợp lý lõm nghiêm ngặt và điểm tìm được là cực đại duy nhất trong trường hợp nội tại.

Với \(n=10,s=7\):

\[
\widehat p_{\mathrm{MLE}}=0{,}7.
\]

### 4.1. Các trường hợp biên

Nếu \(s=0\), hợp lý \((1-p)^n\) lớn nhất tại \(p=0\). Nếu \(s=n\), hợp lý \(p^n\) lớn nhất tại \(p=1\), khi không gian tham số là \([0,1]\).

Nếu không gian tham số được quy định là khoảng mở \((0,1)\), các mẫu toàn thất bại hoặc toàn thành công không có cực đại đạt được trong không gian đó. Hợp lý chỉ tiến tới cận trên khi \(p\) tiến về biên.

Nếu \(n=0\), dữ liệu rỗng không phân biệt các giá trị \(p\). Hợp lý bằng 1 trên toàn bộ không gian tham số, nên không có một MLE duy nhất do dữ liệu xác định.

Không phải bài tối ưu nào cũng có nghiệm nội tại, duy nhất và tìm được chỉ bằng giải phương trình đạo hàm.

### 4.2. Tỷ lệ bằng 0 hoặc 1 chưa chứng minh xác suất thật ở biên

MLE bằng 1 sau một mẫu toàn thành công là một kết quả tối ưu của mẫu đó. Nó không chứng minh thử nghiệm tương lai không thể thất bại.

Một đánh giá bất định, khoảng tin cậy hoặc mô hình hậu nghiệm có thể cho thông tin khác về những tham số còn phù hợp. Cần phân biệt một ước lượng điểm ở biên với một kết luận chắc chắn về cơ chế.

## 5. Một ví dụ MLE có miền hỗ trợ phụ thuộc tham số

Giả sử \(X_1,\ldots,X_n\) i.i.d. đều liên tục trên \([0,\theta]\), với \(\theta>0\). Với dữ liệu không âm và có giá trị lớn nhất dương, đặt:

\[
m=\max_i x_i.
\]

Hợp lý là:

\[
L(\theta;\mathbf x)
=\theta^{-n}\mathbf1_{\{\theta\ge m\}}.
\]

- Nếu \(\theta<m\), mô hình không thể tạo ra giá trị lớn nhất đã thấy, nên hợp lý bằng 0.
- Nếu \(\theta\ge m\), hợp lý giảm khi \(\theta\) tăng.

Do đó:

\[
\boxed{\widehat\theta_{\mathrm{MLE}}=m.}
\]

Nếu bỏ chỉ báo hỗ trợ rồi chỉ lấy đạo hàm của \(-n\log\theta\), ta sẽ bỏ lỡ vai trò của biên \(m\).

MLE này cũng cho thấy ước lượng hợp lý cực đại không luôn không chệch. Với phân bố đều trên \([0,\theta]\):

\[
P(\max_iX_i\le t)=\left(\frac t\theta\right)^n,
\qquad 0\le t\le\theta,
\]

và:

\[
\mathbb E[\max_iX_i]=\frac{n}{n+1}\theta<\theta.
\]

Một phương pháp tối ưu hợp lý không tự mang mọi tính chất tốt có thể mong muốn của một ước lượng.

## 6. Ý tưởng Bayes: mô hình hóa bất định của tham số

Trong suy luận Bayes, ta mô tả tham số bằng một phân bố **tiên nghiệm**, ký hiệu \(\pi(\theta)\). Phân bố này là một phần của mô hình, phản ánh thông tin hoặc giả thiết trước khi dùng dữ liệu đang phân tích.

Kết hợp tiên nghiệm với hợp lý cho **hậu nghiệm**:

\[
\boxed{
\pi(\theta\mid\mathbf x)
=\frac{f_\theta(\mathbf x)\pi(\theta)}
{\int_\Theta f_u(\mathbf x)\pi(u)\,du}.
}
\]

Công thức trên dành cho tham số có mật độ. Nếu tham số rời rạc, thay tích phân bằng tổng.

Mẫu số:

\[
m(\mathbf x)=\int_\Theta f_\theta(\mathbf x)\pi(\theta)\,d\theta
\]

là mật độ hoặc hàm khối dự đoán trước dữ liệu, tùy loại dữ liệu. Nó chuẩn hóa hậu nghiệm và cần hữu hạn, dương để công thức tạo một phân bố xác suất hợp lệ.

Dạng viết ngắn là:

\[
\boxed{\text{Hậu nghiệm}\ \propto\ \text{Hợp lý}\times\text{Tiên nghiệm}.}
\]

Dấu tỷ lệ không bỏ yêu cầu kiểm tra chuẩn hóa. Nếu tích không tích phân được, một biểu thức hình thức chưa tạo thành hậu nghiệm hợp lệ.

### 6.1. Xác suất của một giá trị tham số liên tục

Nếu hậu nghiệm có mật độ liên tục, một điểm riêng lẻ có xác suất 0, ngay cả khi mật độ đạt cực đại tại đó. Ta tính xác suất của các vùng, chẳng hạn:

\[
P(p>0{,}5\mid\mathbf x)
=\int_{0{,}5}^{1}\pi(p\mid\mathbf x)\,dp.
\]

Không diễn giải chiều cao mật độ tại \(p=0{,}7\) thành xác suất tham số bằng đúng 0,7.

### 6.2. Tiên nghiệm là một giả thiết cần được nêu

Hai phân tích có cùng hợp lý nhưng tiên nghiệm khác nhau có thể tạo hậu nghiệm khác nhau. Khi dữ liệu ít hoặc thông tin yếu, khác biệt có thể đáng kể.

Một tiên nghiệm không tự được biện minh chỉ vì công thức tính thuận tiện. Cần xét ý nghĩa, miền giá trị và mức độ nhạy của kết luận. Phân bố đều theo một tham số cũng không tự là đều sau một phép đổi tham số phi tuyến.

## 7. Ví dụ liên hợp Beta–Bernoulli

Với tham số \(p\in(0,1)\), chọn tiên nghiệm Beta:

\[
p\sim\operatorname{Beta}(a,b),
\qquad a>0,\ b>0,
\]

có mật độ:

\[
\pi(p)=\frac{p^{a-1}(1-p)^{b-1}}{B(a,b)},
\]

với:

\[
B(a,b)=\int_0^1u^{a-1}(1-u)^{b-1}\,du.
\]

Khi quan sát \(s\) thành công trong \(n\) phép thử Bernoulli độc lập cùng \(p\), tích hợp lý và tiên nghiệm là:

\[
\begin{aligned}
L(p;\mathbf x)\pi(p)
&\propto p^s(1-p)^{n-s}p^{a-1}(1-p)^{b-1}\\
&=p^{a+s-1}(1-p)^{b+n-s-1}.
\end{aligned}
\]

Đây là dạng mật độ Beta. Vì vậy:

\[
\boxed{p\mid\mathbf x\sim\operatorname{Beta}(a+s,b+n-s).}
\]

Tiên nghiệm và hậu nghiệm thuộc cùng một họ, nên gọi là cặp **liên hợp**. Tính liên hợp giúp tính toán trực tiếp; nó không phải điều kiện bắt buộc của suy luận Bayes.

### 7.1. Ví dụ bảy thành công trong mười lần

Dùng tiên nghiệm \(\operatorname{Beta}(2,2)\), đối xứng quanh 0,5. Sau dữ liệu \(s=7,n=10\):

\[
\boxed{p\mid\mathbf x\sim\operatorname{Beta}(9,5).}
\]

Trung bình hậu nghiệm:

\[
\boxed{\mathbb E[p\mid\mathbf x]=\frac9{14}\approx0{,}6429.}
\]

Phương sai hậu nghiệm:

\[
\operatorname{Var}(p\mid\mathbf x)
=\frac{9\cdot5}{14^2\cdot15}
=\frac3{196}\approx0{,}01531.
\]

Hậu nghiệm chứa thông tin về cả vị trí và mức bất định. Nó không chỉ là một tỷ lệ được làm trơn.

## 8. Trung bình hậu nghiệm và sự co về tiên nghiệm

Tổng quát:

\[
\mathbb E[p\mid\mathbf x]=\frac{a+s}{a+b+n}.
\]

Với \(n>0\), viết lại:

\[
\boxed{
\frac{a+s}{a+b+n}
=\frac{a+b}{a+b+n}\frac a{a+b}
+\frac n{a+b+n}\frac sn.
}
\]

Trung bình hậu nghiệm là trung bình có trọng số của trung bình tiên nghiệm và tỷ lệ quan sát.

- Dữ liệu ít: tiên nghiệm có trọng số tương đối lớn hơn.
- Dữ liệu nhiều theo cùng cơ chế: tỷ lệ quan sát có trọng số lớn hơn.
- Cùng một trung bình tiên nghiệm nhưng \(a+b\) khác nhau tạo mức tập trung tiên nghiệm khác nhau.

Trong phép phân tích liên hợp này, \(a,b\) thường được diễn giải như những đóng góp dạng số đếm trước dữ liệu. Đây là một cách hiểu theo đại số và mô hình, không có nghĩa mọi lựa chọn \(a,b\) đại diện cho những quan sát thật đã từng xảy ra.

### So sánh các tiên nghiệm trên cùng dữ liệu

Với bảy thành công trong mười lần:

| Tiên nghiệm | Hậu nghiệm | Trung bình hậu nghiệm |
|---|---|---:|
| \(\operatorname{Beta}(1,1)\) | \(\operatorname{Beta}(8,4)\) | \(2/3\approx0{,}6667\) |
| \(\operatorname{Beta}(2,2)\) | \(\operatorname{Beta}(9,5)\) | \(9/14\approx0{,}6429\) |
| \(\operatorname{Beta}(20,20)\) | \(\operatorname{Beta}(27,23)\) | \(0{,}54\) |

MLE vẫn bằng 0,7 trong cả ba phân tích vì nó không sử dụng tiên nghiệm.

Tiên nghiệm cuối tập trung mạnh hơn quanh 0,5, nên kết quả ít dịch chuyển theo mười quan sát. Cần biện minh mức tập trung đó bằng bối cảnh; không chọn một tiên nghiệm mạnh chỉ để nhận kết quả mong muốn.

## 9. MAP là một điểm của hậu nghiệm, không phải toàn bộ Bayes

**Ước lượng hậu nghiệm cực đại**, viết MAP, chọn nơi mật độ hoặc khối hậu nghiệm lớn nhất:

\[
\widehat\theta_{\mathrm{MAP}}\in\arg\max_\theta\pi(\theta\mid\mathbf x).
\]

Với mật độ tiên nghiệm thích hợp và dữ liệu cố định:

\[
\boxed{
\widehat\theta_{\mathrm{MAP}}
\in\arg\max_\theta\bigl(\ell(\theta)+\log\pi(\theta)\bigr).
}
\]

Mẫu số hậu nghiệm không phụ thuộc tham số nên không ảnh hưởng vị trí cực đại.

Với hậu nghiệm \(\operatorname{Beta}(A,B)\), nếu \(A>1,B>1\), mode nội tại là:

\[
\boxed{\widehat p_{\mathrm{MAP}}=\frac{A-1}{A+B-2}.}
\]

Trong ví dụ \(\operatorname{Beta}(9,5)\):

\[
\widehat p_{\mathrm{MAP}}=\frac8{12}=\frac23.
\]

Ta có ba con số khác nhau:

\[
\widehat p_{\mathrm{MLE}}=0{,}7,
\qquad
\widehat p_{\mathrm{MAP}}\approx0{,}6667,
\qquad
\mathbb E[p\mid\mathbf x]\approx0{,}6429.
\]

Chúng trả lời ba bài toán khác nhau. MAP không phải trung bình hậu nghiệm, và suy luận Bayes không bắt buộc phải được tóm tắt bằng MAP.

### 9.1. Vai trò của hàm mất mát

Nếu muốn một ước lượng điểm theo Bayesian, cần xác định hậu quả của sai số. Dưới mất mát bình phương \((\widehat\theta-\theta)^2\), trung bình hậu nghiệm làm nhỏ nhất mất mát kỳ vọng hậu nghiệm khi moment phù hợp tồn tại.

Dưới mất mát tuyệt đối, trung vị hậu nghiệm là một lựa chọn tối ưu. Các mục tiêu quyết định khác có thể dẫn đến những ước lượng khác.

Không có một điểm tóm tắt duy nhất tối ưu cho mọi cách đánh giá sai số.

### 9.2. Mode mật độ có thể phụ thuộc cách tham số hóa

MLE chuyển đổi nhất quán qua một phép đổi tham số một-một: nếu \(\phi=g(\theta)\), cực đại theo cùng mô hình tương ứng qua \(g\), khi nghiệm tồn tại.

MAP theo mật độ không có tính bất biến tổng quát đó. Khi đổi biến, mật độ phải nhân hệ số Jacobi, và vị trí có mật độ lớn nhất có thể thay đổi.

Do đó, “mật độ cao nhất” cần được hiểu trong hệ tọa độ tham số đã chọn, không phải một xác suất điểm tuyệt đối độc lập với cách biểu diễn.

## 10. Từ hậu nghiệm đến dự đoán

Với quan sát mới \(X_{\mathrm{new}}\), dự đoán Bayesian tích hợp qua bất định tham số:

\[
\boxed{
P(X_{\mathrm{new}}\in A\mid\mathbf x)
=\int P_\theta(X_{\mathrm{new}}\in A\mid\mathbf x)
\pi(\theta\mid\mathbf x)\,d\theta.
}
\]

Trong mô hình i.i.d. khi biết \(\theta\), dữ liệu mới độc lập với dữ liệu cũ có điều kiện theo tham số, nên dùng phân bố mới \(P_\theta(X_{\mathrm{new}}\in A)\) bên trong tích phân.

Với Bernoulli:

\[
\boxed{
P(X_{\mathrm{new}}=1\mid\mathbf x)
=\mathbb E[p\mid\mathbf x].
}
\]

Trong ví dụ hậu nghiệm \(\operatorname{Beta}(9,5)\), xác suất dự đoán một lần thành công là \(9/14\).

### 10.1. Nhiều quan sát mới không chỉ là thế một tham số điểm

Giả sử hai kết quả mới độc lập khi biết \(p\). Xác suất cả hai thành công sau khi dùng dữ liệu là:

\[
P(X_{\mathrm{new},1}=X_{\mathrm{new},2}=1\mid\mathbf x)
=\mathbb E[p^2\mid\mathbf x].
\]

Với hậu nghiệm \(\operatorname{Beta}(9,5)\):

\[
\mathbb E[p^2\mid\mathbf x]
=\frac{9\cdot10}{14\cdot15}=\frac37\approx0{,}4286.
\]

Nếu thay \(p\) bằng trung bình hậu nghiệm rồi nhân hai lần, ta có:

\[
\left(\frac9{14}\right)^2\approx0{,}4133,
\]

khác với kết quả tích hợp.

Các kết quả tương lai độc lập **khi biết tham số** nhưng có thể phụ thuộc trong phân bố dự đoán sau khi gộp bất định về tham số chung. Chênh lệch ở đây bằng phương sai hậu nghiệm của \(p\).

Thế MLE hoặc trung bình hậu nghiệm vào mô hình là một cách dự đoán điểm, nhưng thường không giữ đầy đủ sự bất định tham số cho các câu hỏi nhiều bước.

## 11. Khoảng hậu nghiệm và khoảng tin cậy khác nhau ở diễn giải

Với một hậu nghiệm hợp lệ, có thể chọn khoảng \([l,u]\) sao cho:

\[
P(l\le\theta\le u\mid\mathbf x)=0{,}95,
\]

khi phân bố cho phép chọn đúng mức này. Đây là một **khoảng xác suất hậu nghiệm** theo mô hình Bayesian đã dùng.

Có nhiều cách chọn khoảng cùng chứa 95% khối hậu nghiệm, chẳng hạn khoảng hai đuôi bằng nhau hoặc khoảng theo vùng mật độ cao trong những trường hợp thích hợp. Cần ghi quy tắc đã chọn.

Khoảng tin cậy tần suất lại được xác định bằng độ bao phủ của một quy trình qua những mẫu lặp lại, với tham số giữ cố định. Một khoảng hậu nghiệm 95% không tự có độ bao phủ tần suất đúng 95% cho mọi tham số và mọi cỡ mẫu; một khoảng tin cậy cũng không tự là khoảng có 95% xác suất hậu nghiệm.

Hai loại có thể trùng về con số dưới một số mô hình và tiên nghiệm, nhưng không vì vậy mà có cùng cách diễn giải trong mọi tình huống.

Một khoảng cho tham số, dù theo cách nào, cũng khác với khoảng dự đoán của một quan sát tương lai. Tương lai còn có biến động dữ liệu ngoài sự bất định tham số.

## 12. Hợp lý, tiên nghiệm và điều chuẩn

Tối đa hóa hậu nghiệm có thể viết thành cực tiểu hóa:

\[
-\ell(\theta)-\log\pi(\theta).
\]

Hạng \(-\log\pi(\theta)\) có thể đóng vai trò một phần phạt trong bài toán tối ưu.

Ví dụ, một hệ số thực \(w\) có tiên nghiệm chuẩn trung bình 0 và phương sai \(\tau^2>0\):

\[
\log\pi(w)=-\frac{w^2}{2\tau^2}+\text{hằng số}.
\]

Tìm MAP tương đương tối đa hóa:

\[
\ell(w)-\frac{w^2}{2\tau^2}.
\]

Đây là liên hệ giữa tiên nghiệm chuẩn và một phần phạt bình phương trong tối ưu. Tuy nhiên, tìm một nghiệm MAP không tự thực hiện việc tích hợp hậu nghiệm hoặc cung cấp phân bố bất định.

Cùng một biểu thức tối ưu có thể được diễn giải theo nhiều góc nhìn. Nếu muốn dùng diễn giải Bayesian, cần xác định đầy đủ mô hình xác suất và tiên nghiệm, không chỉ gắn nhãn cho một phần phạt sau khi đã tối ưu.

## 13. Giới hạn chung của cả hai cách tiếp cận

### 13.1. Đều phụ thuộc mô hình dữ liệu

MLE tối ưu và Bayes cập nhật trong họ mô hình đã chọn. Nếu giả thiết độc lập sai, cơ chế đo thiếu hoặc dữ liệu bị chọn thiên lệch, phép tính chính xác vẫn có thể trả lời sai câu hỏi thực tế.

Tiên nghiệm không tự sửa mọi lỗi hợp lý. MLE cũng không tự kiểm tra được mô hình chỉ vì thuật toán tối ưu đã hội tụ.

### 13.2. Nhận dạng tham số

Nếu hai giá trị tham số tạo cùng phân bố dữ liệu trong mọi tình huống quan sát, dữ liệu không thể phân biệt chúng theo cơ chế đó. MLE có thể không duy nhất; hậu nghiệm có thể tiếp tục chịu ảnh hưởng mạnh của tiên nghiệm theo những hướng thiếu thông tin.

Thu thập nhiều bản ghi cùng kiểu không luôn giải quyết một vấn đề nhận dạng mang tính cấu trúc. Có thể cần thiết kế quan sát khác hoặc đơn giản hóa mô hình.

### 13.3. Tối ưu số không đồng nghĩa cực đại toàn cục

Với log-hợp lý Bernoulli nội tại, tính lõm giúp xác định cực đại duy nhất. Mô hình khác có thể có nhiều cực đại cục bộ, biên tham số hoặc vùng rất phẳng.

Cần xét miền tham số, điều kiện đạo hàm và tính chất của mục tiêu. Một công cụ thông báo đã dừng không tự chứng minh đã tìm đúng cực đại toàn cục.

### 13.4. Dữ liệu lớn không thay thế thiết kế đúng

Trong những điều kiện chính quy phù hợp, MLE có thể nhất quán và có phân bố tiệm cận thuận tiện; hậu nghiệm với tiên nghiệm phù hợp có thể tập trung khi dữ liệu tăng.

Đó là những kết quả có giả thiết, không phải bảo đảm cho mọi mô hình. Phụ thuộc, nhận dạng kém, chọn mẫu sai và sai đặc tả có thể làm kết luận thay đổi.

### 13.5. Suy luận thống kê không tự chứng minh nhân quả

Một tham số mô tả quan hệ hoặc xác suất trong dữ liệu không tự là hiệu ứng của một can thiệp. Muốn kết luận đổi cấu hình gây cải thiện, cần thiết kế thử nghiệm hoặc mô hình nhân quả tương ứng, dù tham số được ước lượng bằng MLE hay Bayes.

## 14. Một quy trình phân tích có thể giải thích

Có thể thực hiện tuần tự:

1. Định nghĩa tham số mục tiêu, dữ liệu quan sát và cơ chế lấy mẫu.
2. Viết hợp lý, nêu chỗ dùng độc lập, phân bố và miền tham số.
3. Nếu dùng MLE, tối ưu cả nội tại lẫn biên, kiểm tra tồn tại và tính duy nhất cần thiết.
4. Nếu dùng Bayes, nêu tiên nghiệm, nhân với hợp lý và kiểm tra hậu nghiệm chuẩn hóa được.
5. Chọn đại lượng báo cáo theo mục tiêu: ước lượng điểm, khoảng bất định, xác suất một vùng hay dự đoán.
6. Phân biệt phép thế tham số điểm với việc tích hợp bất định tham số.
7. Kiểm tra độ nhạy với mô hình, tiên nghiệm hoặc cách chọn dữ liệu có liên quan trực tiếp.

Với mô hình Beta–Bernoulli, phần tính có thể tóm tắt:

```text
Đầu vào:
    n = số phép thử Bernoulli độc lập
    s = số thành công, 0 <= s <= n
    a, b = tham số tiên nghiệm Beta, đều dương

Nếu n > 0:
    MLE trên [0, 1] = s / n

A = a + s
B = b + n - s
Hậu nghiệm = Beta(A, B)
Trung bình hậu nghiệm = A / (A + B)
Phương sai hậu nghiệm = A * B / ((A + B)^2 * (A + B + 1))

Nếu A > 1 và B > 1:
    MAP nội tại = (A - 1) / (A + B - 2)

Dự đoán một thành công mới:
    A / (A + B)
```

Không dùng công thức MAP nội tại cho mọi giá trị \(A,B>0\). Khi tham số hình dạng ở hoặc dưới 1, mật độ có thể đạt mode ở biên, có nhiều mode hoặc không có cực đại hữu hạn nội tại theo cách biểu diễn đang dùng. Cần xét riêng hình dạng và miền tham số.

## 15. Các lỗi thường gặp

| Lỗi | Cách hiểu chính xác |
|---|---|
| Hợp lý là xác suất tham số sau dữ liệu | Nó là hàm của tham số với dữ liệu giữ cố định; hậu nghiệm cần tiên nghiệm và chuẩn hóa. |
| Mật độ lớn hơn 1 nghĩa mô hình sai | Mật độ không là xác suất điểm; xác suất được tính bằng tích phân. |
| MLE luôn không chệch | Có thể chệch, như giá trị lớn nhất trong mô hình đều \([0,\theta]\). |
| Giải đạo hàm bằng 0 là đủ | Còn cần miền hỗ trợ, biên, tồn tại và kiểm tra cực đại. |
| Không thấy thất bại nghĩa xác suất thất bại chắc chắn bằng 0 | MLE ở biên không biến một mẫu hữu hạn thành chứng minh chắc chắn. |
| MAP, MLE và trung bình hậu nghiệm là cùng một số | Chúng tối ưu hoặc tóm tắt những đối tượng khác nhau. |
| Tiên nghiệm đều luôn là không có giả định | Tính đều phụ thuộc tham số hóa và vẫn là một lựa chọn mô hình. |
| Có một điểm MAP là đã biết toàn bộ bất định | Phải xét hậu nghiệm hoặc các đại lượng suy ra từ nó. |
| Dự đoán nhiều lần bằng cách nhân trung bình hậu nghiệm | Tích hợp theo tham số chung có thể tạo phụ thuộc dự đoán. |
| Khoảng hậu nghiệm 95% tự có bao phủ tần suất đúng 95% | Đó là hai thuộc tính cần phân tích riêng. |
| Thuật toán tối ưu hội tụ nghĩa mô hình đúng | Hội tụ số chỉ liên quan bài tối ưu đã đặt ra. |

## 16. Bài tập tự kiểm tra

### Bài 1: Hợp lý Bernoulli

Quan sát ba thành công và hai thất bại từ năm phép thử độc lập, cùng xác suất \(p\). Viết hợp lý của dãy đã thấy và MLE trên \([0,1]\).

**Gợi ý đối chiếu:** Hợp lý là \(p^3(1-p)^2\); MLE bằng \(3/5\). Nếu chỉ ghi số thành công, thêm hệ số \(\binom53\), không làm đổi cực đại.

### Bài 2: Cực đại tại biên

Quan sát năm thành công, không thất bại. MLE tồn tại trên \([0,1]\) và trên \((0,1)\) khác nhau thế nào?

**Gợi ý đối chiếu:** Trên khoảng đóng, MLE là 1. Trên khoảng mở, hợp lý tăng đến cận trên khi \(p\uparrow1\), nhưng không có giá trị trong miền đạt cực đại đó.

### Bài 3: Cập nhật Beta

Tiên nghiệm \(\operatorname{Beta}(2,3)\), dữ liệu có bốn thành công trong sáu lần. Tìm hậu nghiệm và trung bình hậu nghiệm.

**Gợi ý đối chiếu:** Hậu nghiệm \(\operatorname{Beta}(6,5)\), trung bình \(6/11\). MLE là \(4/6\), không cùng đại lượng.

### Bài 4: Tính MAP

Với hậu nghiệm ở Bài 3, tính mode nội tại.

**Gợi ý đối chiếu:** Cả hai tham số đều lớn hơn 1, nên MAP bằng \((6-1)/(6+5-2)=5/9\), khác trung bình \(6/11\).

### Bài 5: Dự đoán hai lần

Nếu hậu nghiệm của \(p\) có phương sai dương, dưới mô hình các lần mới độc lập khi biết \(p\), xác suất cả hai lần mới thành công là \(\mathbb E[p^2\mid\mathbf x]\) hay \((\mathbb E[p\mid\mathbf x])^2\)?

**Gợi ý đối chiếu:** Là kỳ vọng của bình phương. Nó lớn hơn bình phương trung bình đúng bằng phương sai hậu nghiệm của \(p\).

### Bài 6: MLE không chệch?

Một mẫu i.i.d. đều trên \([0,\theta]\) dùng MLE \(\max_iX_i\). Vì sao không thể nói nó không chệch chỉ từ định nghĩa MLE?

**Gợi ý đối chiếu:** Kỳ vọng của nó bằng \(n\theta/(n+1)\), nhỏ hơn \(\theta\). Tối đa hóa hợp lý không đồng nghĩa kỳ vọng của ước lượng bằng tham số thật.

### Bài 7: Diễn giải khoảng

Một khoảng chứa 95% xác suất hậu nghiệm của tham số trong mô hình đã chọn. Có thể tự động gọi đó là quy trình có độ bao phủ tần suất ít nhất 95% với mọi tham số không?

**Gợi ý đối chiếu:** Không. Cần phân tích riêng độ bao phủ qua các mẫu. Xác suất hậu nghiệm và độ bao phủ tần suất là hai tiêu chí khác nhau.

## 17. Những điều cần nắm vững

MLE tìm tham số làm hợp lý của dữ liệu quan sát lớn nhất. Nó cần một mô hình và miền tham số rõ ràng; nghiệm có thể ở biên, không duy nhất hoặc không đạt được. Log-hợp lý hỗ trợ tính toán nhưng không thay thế kiểm tra điều kiện tối ưu.

Suy luận Bayes kết hợp hợp lý với tiên nghiệm để tạo hậu nghiệm đã chuẩn hóa. Trung bình hậu nghiệm, MAP, khoảng hậu nghiệm và dự đoán là những đại lượng khác nhau, được chọn theo câu hỏi và cách đánh giá sai số.

Cả hai cách tiếp cận đều phụ thuộc cơ chế dữ liệu và thiết kế lấy mẫu. Phân biệt hợp lý với xác suất tham số, ước lượng điểm với bất định, và phép thế tham số với tích hợp dự đoán giúp dùng các kết quả suy luận một cách chính xác, có thể giải thích và có thể kiểm tra.