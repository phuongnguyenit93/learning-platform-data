# Ước lượng hợp lý cực đại và ý tưởng suy luận Bayes

## 1. Từ dữ liệu đến tham số của mô hình

Trong thống kê, ta thường quan sát dữ liệu rồi muốn suy ra những đặc trưng chưa biết của quá trình tạo ra dữ liệu. Chẳng hạn:

- Từ số lần một dịch vụ gặp lỗi, ước lượng xác suất lỗi của một yêu cầu.
- Từ số sự kiện xảy ra trong một khoảng thời gian, ước lượng tốc độ xuất hiện trung bình.
- Từ thời gian phản hồi của hệ thống, ước lượng trung bình và độ phân tán của độ trễ.

Ta mô tả quá trình sinh dữ liệu bằng một mô hình xác suất có tham số chưa biết. Ký hiệu tham số là \(\theta\), không gian tham số là \(\Theta\), và dữ liệu quan sát là \(x\).

Hai hướng suy luận thường gặp là:

- **Ước lượng hợp lý cực đại** (maximum likelihood estimation, MLE): chọn tham số làm cho dữ liệu đã quan sát có hàm hợp lý lớn nhất.
- **Suy luận Bayes**: kết hợp mô hình dữ liệu với phân phối tiên nghiệm của tham số để thu được phân phối hậu nghiệm sau khi quan sát dữ liệu.

Cả hai hướng đều dùng mô hình xác suất, nhưng diễn giải xác suất và cách đưa thông tin ban đầu vào bài toán khác nhau.

## 2. Hàm hợp lý và ước lượng hợp lý cực đại

Giả sử dữ liệu \(x\) được mô tả bởi hàm khối xác suất hoặc mật độ \(p(x\mid\theta)\). Khi giữ cố định dữ liệu và xem biểu thức như một hàm của tham số, ta gọi nó là **hàm hợp lý**:

\[
\boxed{L(\theta\mid x)=p(x\mid\theta).}
\]

Với mẫu độc lập cùng phân phối \(x_1,\ldots,x_n\), hàm hợp lý có dạng

\[
L(\theta\mid x_1,\ldots,x_n)
=\prod_{i=1}^{n}p(x_i\mid\theta).
\]

Ước lượng hợp lý cực đại là giá trị tham số làm hàm hợp lý đạt cực đại trên không gian tham số:

\[
\boxed{
\hat\theta_{\mathrm{MLE}}
=\underset{\theta\in\Theta}{\operatorname{arg\,max}}\,
L(\theta\mid x).
}
\]

Nếu có nhiều tham số, \(\theta\) có thể là một vector. Nếu cực đại không đạt được trong \(\Theta\), MLE có thể không tồn tại; nếu có nhiều điểm cùng đạt cực đại, MLE có thể không duy nhất.

Cần phân biệt hàm hợp lý với xác suất của tham số. Trong mô hình tần suất, \(\theta\) được xem là một giá trị cố định chưa biết; \(L(\theta\mid x)\) đo mức độ phù hợp của từng giá trị \(\theta\) với dữ liệu. Hàm hợp lý không phải là phân phối xác suất của \(\theta\), và nói chung không có tổng hoặc tích phân theo \(\theta\) bằng 1.

### 2.1. Dùng log-likelihood

Vì hàm hợp lý của mẫu độc lập là tích của nhiều số, việc tính trực tiếp có thể gây tràn hoặc hụt số. Ta thường dùng log-likelihood:

\[
\ell(\theta\mid x)=\log L(\theta\mid x)
=\sum_{i=1}^{n}\log p(x_i\mid\theta).
\]

Hàm log là đơn điệu tăng, nên tham số tối đa hóa \(L\) cũng tối đa hóa \(\ell\):

\[
\hat\theta_{\mathrm{MLE}}
=\underset{\theta\in\Theta}{\operatorname{arg\,max}}\,
\ell(\theta\mid x).
\]

Nếu nghiệm nằm bên trong miền tham số và hàm đủ khả vi, ta thường tìm nghiệm của phương trình điểm dừng:

\[
\frac{\partial\ell(\theta\mid x)}{\partial\theta}=0.
\]

Sau đó cần kiểm tra nghiệm có thực sự là cực đại toàn cục hay không, đồng thời xét các biên của không gian tham số. Chỉ giải phương trình đạo hàm bằng 0 chưa đủ để chứng minh đã tìm được MLE.

## 3. Ví dụ 1: Ước lượng xác suất thành công của phép thử Bernoulli

Giả sử thực hiện \(n\) phép thử độc lập. Mỗi phép thử có hai kết quả: thành công với xác suất \(p\), thất bại với xác suất \(1-p\). Ta quan sát \(x_i\in\{0,1\}\), trong đó 1 biểu thị thành công.

Đặt \(s=\sum_{i=1}^{n}x_i\) là tổng số lần thành công. Hàm hợp lý là

\[
\begin{aligned}
L(p\mid x_1,\ldots,x_n)
&=\prod_{i=1}^{n}p^{x_i}(1-p)^{1-x_i}\\
&=p^s(1-p)^{n-s},
\end{aligned}
\]

với \(0\le p\le1\).

Log-likelihood:

\[
\ell(p)=s\log p+(n-s)\log(1-p).
\]

Khi \(0<s<n\), đạo hàm là

\[
\ell'(p)=\frac{s}{p}-\frac{n-s}{1-p}.
\]

Giải \(\ell'(p)=0\):

\[
\begin{aligned}
s(1-p)&=(n-s)p,\\
s&=np,\\
\hat p_{\mathrm{MLE}}&=\frac{s}{n}.
\end{aligned}
\]

Đạo hàm bậc hai

\[
\ell''(p)=-\frac{s}{p^2}-\frac{n-s}{(1-p)^2}<0
\]

cho thấy log-likelihood lõm nghiêm ngặt trên \(0<p<1\), nên nghiệm tìm được là cực đại duy nhất khi \(0<s<n\).

Nếu \(s=0\), MLE nằm ở biên \(p=0\). Nếu \(s=n\), MLE nằm ở biên \(p=1\). Vì vậy, công thức \(\hat p=s/n\) vẫn đúng trên toàn bộ trường hợp.

**Ví dụ.** Một dịch vụ nhận 20 yêu cầu độc lập và ghi nhận 3 yêu cầu thất bại. Nếu mô hình hóa mỗi yêu cầu bằng biến Bernoulli với xác suất thất bại \(p\), ta có

\[
\hat p_{\mathrm{MLE}}=\frac3{20}=0{,}15.
\]

Ước lượng hợp lý cực đại của xác suất thất bại là 15%. Đây là ước lượng từ mẫu; nó không khẳng định xác suất thật của hệ thống chắc chắn bằng 0,15.

## 4. Ví dụ 2: Ước lượng tốc độ của phân phối Poisson

Giả sử số sự kiện xảy ra trong mỗi khoảng quan sát độc lập có phân phối Poisson với tham số \(\lambda>0\):

\[
P(X_i=x_i\mid\lambda)
=\frac{e^{-\lambda}\lambda^{x_i}}{x_i!},
\qquad x_i=0,1,2,\ldots
\]

Với mẫu \(x_1,\ldots,x_n\), hàm hợp lý là

\[
L(\lambda\mid x)
=\prod_{i=1}^{n}
\frac{e^{-\lambda}\lambda^{x_i}}{x_i!}.
\]

Bỏ các thừa số không phụ thuộc \(\lambda\), log-likelihood là

\[
\ell(\lambda)
=-n\lambda+
\left(\sum_{i=1}^{n}x_i\right)\log\lambda
-\sum_{i=1}^{n}\log(x_i!).
\]

Đạo hàm:

\[
\ell'(\lambda)
=-n+\frac{\sum_i x_i}{\lambda}.
\]

Nếu tổng số sự kiện dương, nghiệm cực đại là

\[
\boxed{
\hat\lambda_{\mathrm{MLE}}
=\frac1n\sum_{i=1}^{n}x_i
=\bar x.
}
\]

Nếu tất cả quan sát đều bằng 0, log-likelihood tăng đến giá trị cực đại khi \(\lambda\) tiến về 0; nếu không gian tham số yêu cầu \(\lambda>0\), cực đại không đạt được trong miền này. Nếu cho phép \(\lambda=0\), MLE là 0.

Kết quả cho thấy trong mô hình Poisson, ước lượng MLE của tốc độ sự kiện bằng số sự kiện trung bình trên mỗi khoảng quan sát.

## 5. Tính chất và giới hạn của MLE

MLE có nhiều tính chất hữu ích, nhưng không phải lúc nào cũng tốt trong mọi mẫu hoặc mọi mô hình.

### 5.1. Tính nhất quán

Trong các điều kiện chính quy thích hợp, khi cỡ mẫu tăng, MLE thường hội tụ đến tham số thật:

\[
\hat\theta_{\mathrm{MLE}}
\xrightarrow{P}\theta_0.
\]

Tính chất này gọi là **tính nhất quán**. Điều kiện chính quy có thể bao gồm mô hình được xác định đúng, tham số nhận diện được, dữ liệu có cấu trúc lấy mẫu phù hợp và các điều kiện trơn cần thiết. Không thể khẳng định tính nhất quán cho mọi mô hình chỉ từ định nghĩa MLE.

### 5.2. Phân phối tiệm cận

Trong nhiều mô hình chính quy, MLE có phân phối xấp xỉ chuẩn khi cỡ mẫu lớn:

\[
\sqrt n(\hat\theta_{\mathrm{MLE}}-\theta_0)
\xrightarrow{d}
N\left(0,I(\theta_0)^{-1}\right),
\]

trong đó \(I(\theta_0)\) là thông tin Fisher trên mỗi quan sát (với tham số vô hướng, đây là một số dương; với tham số vector, đây là ma trận thông tin Fisher và biểu thức chuẩn giới hạn là phân phối chuẩn đa biến).

Kết quả này là cơ sở để xây dựng sai số chuẩn và khoảng tin cậy tiệm cận. Nó là kết quả giới hạn khi cỡ mẫu tăng, không nhất thiết mô tả chính xác phân phối của MLE trong mẫu nhỏ.

### 5.3. MLE có thể bị chệch hoặc không ổn định

Một ước lượng bị chệch nếu kỳ vọng của nó khác tham số cần ước lượng. MLE không phải lúc nào cũng không chệch trong mẫu hữu hạn. Ngoài ra, với mẫu nhỏ hoặc dữ liệu hiếm, MLE có thể nằm ở biên, có phương sai lớn hoặc không hữu hạn trong một số mô hình.

Ví dụ, trong hồi quy logistic có hiện tượng phân tách hoàn toàn, ước lượng hợp lý cực đại của một số hệ số có thể tiến ra vô cực thay vì đạt một giá trị hữu hạn. Khi đó cần xem xét phương pháp điều chuẩn, mô hình thay thế hoặc suy luận Bayes với prior phù hợp.

## 6. Ý tưởng suy luận Bayes

Trong suy luận Bayes, tham số chưa biết \(\theta\) được mô hình hóa như một biến ngẫu nhiên. Trước khi quan sát dữ liệu, ta biểu diễn thông tin ban đầu bằng **phân phối tiên nghiệm** (prior):

\[
\pi(\theta).
\]

Sau khi quan sát dữ liệu \(x\), ta cập nhật prior bằng hàm hợp lý \(p(x\mid\theta)\). Theo định lý Bayes, phân phối hậu nghiệm (posterior) là

\[
\boxed{
\pi(\theta\mid x)
=\frac{p(x\mid\theta)\pi(\theta)}
{p(x)}
}
\]

trong đó

\[
p(x)=\int_{\Theta}p(x\mid\theta)\pi(\theta)\,d\theta
\]

là **bằng chứng biên** (marginal likelihood) trong trường hợp tham số liên tục. Nếu tham số rời rạc, tích phân được thay bằng tổng.

Ta thường viết dạng tỷ lệ:

\[
\boxed{
\pi(\theta\mid x)\propto
p(x\mid\theta)\pi(\theta).
}
\]

Nghĩa là:

- Prior mô tả thông tin về tham số trước dữ liệu hiện tại.
- Likelihood mô tả mức độ dữ liệu phù hợp với từng giá trị tham số.
- Posterior kết hợp hai nguồn thông tin và được chuẩn hóa thành một phân phối xác suất.

Khác với cách diễn giải MLE, trong suy luận Bayes ta có thể nói xác suất hậu nghiệm của tham số nằm trong một khoảng là bao nhiêu, vì tham số được mô hình hóa bằng phân phối xác suất.

## 7. Ví dụ Bayes: prior Beta và dữ liệu Bernoulli

Xét lại mô hình Bernoulli với xác suất thành công \(p\). Ta quan sát \(n\) phép thử độc lập, trong đó có \(s\) lần thành công.

Chọn prior Beta:

\[
p\sim\operatorname{Beta}(\alpha,\beta),
\qquad \alpha,\beta>0.
\]

Mật độ tiên nghiệm có dạng

\[
\pi(p)
=\frac{1}{B(\alpha,\beta)}
p^{\alpha-1}(1-p)^{\beta-1},
\quad 0<p<1,
\]

trong đó \(B(\alpha,\beta)\) là hàm Beta dùng để chuẩn hóa mật độ.

Likelihood của dữ liệu:

\[
L(p\mid x)\propto p^s(1-p)^{n-s}.
\]

Nhân prior với likelihood:

\[
\begin{aligned}
\pi(p\mid x)
&\propto p^s(1-p)^{n-s}
p^{\alpha-1}(1-p)^{\beta-1}\\
&\propto p^{\alpha+s-1}
(1-p)^{\beta+n-s-1}.
\end{aligned}
\]

Vì vậy, posterior cũng thuộc họ Beta:

\[
\boxed{
p\mid x\sim
\operatorname{Beta}(\alpha+s,\beta+n-s).
}
\]

Prior Beta là prior liên hợp (conjugate prior) của mô hình Bernoulli/Binomial: sau khi cập nhật dữ liệu, posterior vẫn thuộc cùng họ phân phối.

### 7.1. Trung bình hậu nghiệm và dự báo

Nếu \(p\mid x\sim\operatorname{Beta}(a,b)\), trung bình hậu nghiệm là

\[
E[p\mid x]=\frac{a}{a+b}.
\]

Do đó, trong ví dụ trên:

\[
\boxed{
E[p\mid x]
=\frac{\alpha+s}{\alpha+\beta+n}.
}
\]

Xác suất dự đoán một phép thử tiếp theo thành công, sau khi đã quan sát dữ liệu, cũng bằng trung bình hậu nghiệm:

\[
P(X_{\mathrm{new}}=1\mid x)
=E[p\mid x]
=\frac{\alpha+s}{\alpha+\beta+n}.
\]

Kết quả dự báo này lấy trung bình theo toàn bộ bất định còn lại của tham số \(p\), thay vì thay \(p\) bằng một giá trị duy nhất.

### 7.2. Ví dụ số

Giả sử quan sát \(n=10\) yêu cầu, trong đó \(s=7\) yêu cầu thành công. Chọn prior \(\operatorname{Beta}(2,2)\), có mật độ đối xứng quanh 0,5.

MLE là

\[
\hat p_{\mathrm{MLE}}=\frac7{10}=0{,}7.
\]

Posterior:

\[
p\mid x\sim\operatorname{Beta}(2+7,2+3)
=\operatorname{Beta}(9,5).
\]

Trung bình hậu nghiệm:

\[
E[p\mid x]=\frac9{14}\approx0{,}643.
\]

Xác suất dự đoán lần tiếp theo thành công cũng bằng khoảng 0,643.

Với posterior \(\operatorname{Beta}(9,5)\), mode (đỉnh mật độ) là

\[
\frac{9-1}{9+5-2}=\frac8{12}\approx0{,}667.
\]

Ví dụ này cho ba giá trị khác nhau:

- MLE: \(0{,}7\).
- Mode hậu nghiệm (MAP): khoảng \(0{,}667\).
- Trung bình hậu nghiệm: khoảng \(0{,}643\).

Chúng trả lời các câu hỏi khác nhau và phụ thuộc vào cách chọn prior trong suy luận Bayes.

## 8. MAP, MLE và trung bình hậu nghiệm

Một cách tóm tắt posterior thành một giá trị duy nhất là chọn **ước lượng hậu nghiệm cực đại** (maximum a posteriori, MAP):

\[
\boxed{
\hat\theta_{\mathrm{MAP}}
=\underset{\theta\in\Theta}{\operatorname{arg\,max}}\,
\pi(\theta\mid x).
}
\]

Vì bằng chứng biên \(p(x)\) không phụ thuộc \(\theta\), ta có

\[
\hat\theta_{\mathrm{MAP}}
=\underset{\theta\in\Theta}{\operatorname{arg\,max}}\,
L(\theta\mid x)\pi(\theta).
\]

So sánh:

| Phương pháp | Cách chọn giá trị | Dựa vào prior? |
|---|---|---|
| MLE | Tối đa hóa likelihood | Không |
| MAP | Tối đa hóa posterior | Có |
| Trung bình hậu nghiệm | Lấy kỳ vọng theo posterior | Có |

Nếu prior là hằng số trên miền tham số và posterior có mode bên trong miền, MAP trùng với MLE. Tuy nhiên, prior đều phụ thuộc vào cách tham số hóa và có thể không phải phân phối xác suất hợp lệ trên một miền vô hạn. Vì vậy, không nên xem MLE và MAP luôn giống nhau.

Trung bình hậu nghiệm tối ưu hóa sai số bình phương kỳ vọng dưới posterior; MAP chọn điểm có mật độ hậu nghiệm lớn nhất. Hai tiêu chí tối ưu khác nhau nên kết quả có thể khác nhau.

## 9. Khoảng tin cậy và khoảng khả tín

Hai cách suy luận có thể cung cấp khoảng bất định cho tham số, nhưng cách diễn giải khác nhau.

**Khoảng tin cậy tần suất** (confidence interval) là một quy tắc xây dựng khoảng từ dữ liệu sao cho, trong các lần lấy mẫu lặp lại dưới mô hình, tỷ lệ khoảng chứa tham số thật đạt mức danh định. Ví dụ, quy trình khoảng tin cậy 95% có độ bao phủ 95% trong điều kiện mô hình và giả thiết của phương pháp được thỏa mãn.

Sau khi dữ liệu đã quan sát và khoảng cụ thể đã được tính, trong cách diễn giải tần suất cổ điển, tham số là cố định; không diễn giải rằng xác suất tham số thật nằm trong khoảng đã tính bằng 95%.

**Khoảng khả tín Bayes** (credible interval) là một khoảng \(C\) thỏa mãn

\[
P(\theta\in C\mid x)=0{,}95.
\]

Đây là phát biểu trực tiếp về xác suất hậu nghiệm của tham số, phụ thuộc vào likelihood và prior đã chọn.

| Khía cạnh | Khoảng tin cậy | Khoảng khả tín |
|---|---|---|
| Nền tảng | Phân phối lấy mẫu khi tham số cố định | Phân phối hậu nghiệm của tham số |
| Diễn giải mức 95% | Quy trình tạo khoảng bao phủ tham số thật trong 95% lần lặp | Xác suất hậu nghiệm tham số nằm trong khoảng là 95% |
| Prior | Không cần prior Bayes | Cần prior |
| Phụ thuộc mô hình | Có | Có, và còn phụ thuộc prior |

Không nên kết luận một loại khoảng luôn rộng hơn hoặc tốt hơn loại còn lại. So sánh cần xét mô hình, prior, cỡ mẫu và mục tiêu suy luận.

## 10. Bằng chứng biên và so sánh mô hình

Trong suy luận Bayes, mẫu số

\[
p(x)=\int_\Theta p(x\mid\theta)\pi(\theta)\,d\theta
\]

được gọi là bằng chứng biên (marginal likelihood). Nó là khối xác suất hoặc mật độ biên của dữ liệu sau khi lấy trung bình theo prior của tham số, tùy dữ liệu là rời rạc hay liên tục.

Nếu so sánh hai mô hình \(M_1,M_2\), tỷ số

\[
\frac{p(x\mid M_1)}{p(x\mid M_2)}
\]

được gọi là **hệ số Bayes** (Bayes factor). Nó so sánh mức độ hai mô hình dự đoán dữ liệu quan sát trước khi thấy dữ liệu, có tính đến prior của tham số bên trong mỗi mô hình.

Hệ số Bayes khác với việc chỉ so sánh giá trị likelihood cực đại. MLE chỉ xem điểm tham số phù hợp nhất; bằng chứng biên tích phân likelihood trên toàn bộ không gian tham số theo prior. Vì vậy, prior và độ phân tán của các dự đoán có ảnh hưởng đến so sánh mô hình Bayes.

## 11. Chọn và kiểm tra mô hình suy luận

Cả MLE và Bayes đều dựa trên một mô hình dữ liệu. Một kết quả số có thể được tính chính xác theo công thức nhưng vẫn gây hiểu lầm nếu mô hình không phù hợp với dữ liệu.

Khi xây dựng phân tích, cần kiểm tra:

1. **Cơ chế lấy mẫu:** dữ liệu có độc lập, cùng phân phối hay có phụ thuộc theo thời gian, nhóm hoặc người dùng?
2. **Không gian tham số:** tham số có giới hạn nào, có nằm ở biên hay không?
3. **Khả năng nhận diện:** các giá trị tham số khác nhau có tạo ra các phân phối quan sát phân biệt được không?
4. **Độ phù hợp mô hình:** giả thiết về phân phối và cơ chế sinh dữ liệu có hợp lý không?
5. **Độ nhạy prior:** trong suy luận Bayes, posterior thay đổi thế nào khi dùng các prior hợp lý khác nhau?
6. **Bất định của ước lượng:** ngoài một điểm ước lượng, cần báo cáo sai số chuẩn, khoảng tin cậy hoặc khoảng khả tín phù hợp.
7. **Mục tiêu dự báo:** nếu mục tiêu là dự đoán dữ liệu mới, cần đánh giá phân phối dự báo và hiệu năng trên dữ liệu chưa dùng để khớp mô hình.

Trong bài toán phần mềm, chẳng hạn ước lượng tỷ lệ lỗi của dịch vụ, MLE cho một ước lượng điểm đơn giản từ tỷ lệ lỗi quan sát. Phân tích Bayes có thể đưa thông tin lịch sử về tỷ lệ lỗi vào prior và cung cấp phân phối hậu nghiệm để biểu diễn bất định. Dù dùng cách nào, cần xác định dữ liệu có đại diện cho lưu lượng triển khai hay không và liệu các yêu cầu có độc lập hay không.

## 12. Quy trình giải một bài toán MLE hoặc Bayes

Một quy trình thực hành có thể gồm các bước:

1. Xác định đại lượng cần ước lượng và ký hiệu tham số \(\theta\).
2. Chọn mô hình xác suất \(p(x\mid\theta)\) phù hợp với cơ chế tạo dữ liệu.
3. Viết likelihood của toàn bộ dữ liệu; nếu quan sát độc lập, dùng tích các xác suất hoặc mật độ.
4. Với MLE, lấy log-likelihood, tìm cực đại trên đúng miền tham số và kiểm tra các điểm biên.
5. Với Bayes, xác định prior \(\pi(\theta)\), nhân với likelihood và chuẩn hóa để thu posterior.
6. Chọn cách tóm tắt kết quả phù hợp: MLE, MAP, trung bình hậu nghiệm, khoảng tin cậy, khoảng khả tín hoặc phân phối dự báo.
7. Diễn giải kết quả theo đúng cách hiểu của phương pháp và nêu các giả thiết quan trọng.

Không nên chọn prior hoặc mô hình chỉ để tạo ra kết quả mong muốn. Mọi lựa chọn cần có lý do từ kiến thức miền, dữ liệu lịch sử hoặc yêu cầu phân tích.

## 13. Những nhầm lẫn thường gặp

- **Coi likelihood là xác suất của tham số:** likelihood là hàm của tham số khi dữ liệu đã cố định; nó không tự động là phân phối xác suất.
- **Nhầm \(P(x\mid\theta)\) với \(P(\theta\mid x)\):** chiều thứ nhất mô tả dữ liệu khi biết tham số; chiều thứ hai là posterior sau khi cập nhật prior.
- **Cho rằng MLE luôn tồn tại và duy nhất:** cực đại có thể nằm ngoài miền, chỉ đạt ở giới hạn hoặc có nhiều nghiệm.
- **Cho rằng MLE luôn không chệch:** MLE có thể bị chệch trong mẫu hữu hạn.
- **Nhầm MAP với trung bình hậu nghiệm:** mode và kỳ vọng là hai cách tóm tắt posterior khác nhau.
- **Cho rằng prior chỉ là một hệ số tùy ý:** prior ảnh hưởng đến posterior, đặc biệt khi dữ liệu ít hoặc likelihood yếu.
- **Diễn giải khoảng tin cậy như khoảng khả tín:** hai loại khoảng có cách hiểu xác suất khác nhau.
- **Bỏ qua kiểm tra mô hình:** một ước lượng tối ưu trong mô hình sai vẫn có thể không phản ánh đúng quá trình thực tế.

## 14. Bài tập tự kiểm tra

**Bài 1.** Có \(n=12\) phép thử Bernoulli độc lập, quan sát được \(s=9\) lần thành công. Tìm MLE của xác suất thành công \(p\).

**Bài 2.** Cho mẫu Poisson \(x_1,\ldots,x_n\) độc lập cùng phân phối với tham số \(\lambda\). Dùng log-likelihood để chứng minh \(\hat\lambda_{\mathrm{MLE}}=\bar x\) khi tổng quan sát dương.

**Bài 3.** Với mô hình Bernoulli, prior \(p\sim\operatorname{Beta}(2,2)\), quan sát 7 lần thành công trong 10 phép thử. Xác định posterior và trung bình hậu nghiệm.

**Bài 4.** Phân biệt MLE và MAP. Trong điều kiện nào hai ước lượng có thể trùng nhau?

**Bài 5.** Giải thích sự khác nhau giữa phát biểu của khoảng tin cậy 95% và khoảng khả tín Bayes 95%.

**Bài 6.** Một mô hình có hàm hợp lý cực đại tiến tới một giá trị khi tham số tiến ra vô cực, nhưng không đạt cực đại tại bất kỳ tham số hữu hạn nào. MLE có tồn tại trong không gian tham số hữu hạn đó không?

**Đáp án kiểm tra:**

- Bài 1:

\[
\hat p_{\mathrm{MLE}}=\frac{s}{n}=\frac9{12}=0{,}75.
\]

- Bài 2:

\[
\ell(\lambda)
=-n\lambda+\left(\sum_i x_i\right)\log\lambda
-\sum_i\log(x_i!).
\]

\[
\ell'(\lambda)
=-n+\frac{\sum_i x_i}{\lambda}=0
\quad\Longrightarrow\quad
\hat\lambda_{\mathrm{MLE}}=\frac1n\sum_i x_i=\bar x.
\]

- Bài 3:

\[
p\mid x\sim\operatorname{Beta}(2+7,2+3)
=\operatorname{Beta}(9,5),
\]

\[
E[p\mid x]=\frac9{9+5}=\frac9{14}\approx0{,}643.
\]

- Bài 4: MLE tối đa hóa likelihood; MAP tối đa hóa posterior, tức likelihood nhân prior. Chúng trùng nhau nếu prior là hằng số trên miền tham số và cực đại posterior nằm trong miền đó, với các điều kiện để prior là hợp lệ.
- Bài 5: Khoảng tin cậy 95% nói về tỷ lệ bao phủ của quy trình lấy mẫu lặp lại. Khoảng khả tín 95% nói rằng xác suất hậu nghiệm của tham số nằm trong khoảng cụ thể bằng 95%.
- Bài 6: Không. Nếu supremum chỉ đạt ở giới hạn vô cực và không có tham số hữu hạn nào đạt giá trị đó, hàm hợp lý không có điểm cực đại trong không gian tham số đã cho.

MLE chọn tham số làm dữ liệu quan sát có likelihood lớn nhất; suy luận Bayes cập nhật prior bằng likelihood để tạo posterior. Hiểu rõ hai cách tiếp cận, điều kiện mô hình và cách diễn giải bất định giúp lựa chọn phương pháp phù hợp khi phân tích dữ liệu, đánh giá độ tin cậy và dự báo hành vi của hệ thống.
