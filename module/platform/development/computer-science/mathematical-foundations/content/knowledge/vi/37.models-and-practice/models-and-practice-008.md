# Phân tích dữ liệu với ước lượng và độ bất định

Phân tích dữ liệu thường không cho ta biết chính xác một đại lượng của toàn bộ đối tượng đang nghiên cứu. Ta chỉ quan sát một mẫu, đo lường bằng thiết bị có sai số hoặc xây dựng mô hình dựa trên những giả định chưa hoàn hảo. Vì vậy, một kết quả phân tích cần đi cùng thông tin về **độ bất định** (*uncertainty*): mức độ mà kết quả có thể thay đổi nếu lấy mẫu khác, đo lại hoặc thay đổi giả định.

**Ước lượng** (*estimation*) dùng dữ liệu để suy ra một đại lượng chưa biết của tổng thể hoặc của mô hình. Ước lượng điểm đưa ra một con số; ước lượng khoảng đưa ra một miền giá trị kèm mức độ bao phủ hoặc xác suất theo một khuôn khổ thống kê cụ thể. Bài học thuộc chương **Mô hình và thực hành** của module **COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS**, nơi toán học giúp mô hình hóa dữ liệu, đánh giá sai số và diễn giải kết quả có trách nhiệm. Ta sẽ phân biệt tham số, bộ ước lượng và giá trị ước lượng; tìm hiểu độ chệch, phương sai, sai số chuẩn, khoảng tin cậy, bootstrap, suy luận Bayes và truyền độ bất định qua phép tính.

## 1. Tổng thể, mẫu và đại lượng cần ước lượng

Giả sử ta muốn biết thời gian phản hồi trung bình của một dịch vụ đối với mọi yêu cầu trong một giai đoạn. Gọi tập hợp các yêu cầu cần nghiên cứu là **tổng thể** (*population*). Vì không thể hoặc không cần đo tất cả yêu cầu, ta thu thập một **mẫu** (*sample*) gồm một số quan sát.

Một đại lượng cố định nhưng chưa biết của tổng thể được gọi là **tham số** (*parameter*). Ví dụ:

- \(\mu\): thời gian phản hồi trung bình của tổng thể.
- \(\sigma^2\): phương sai thời gian phản hồi của tổng thể.
- \(p\): tỷ lệ yêu cầu bị lỗi trong tổng thể.
- \(\beta\): hệ số trong một mô hình hồi quy.

Thống kê mẫu là đại lượng được tính từ dữ liệu quan sát, chẳng hạn trung bình mẫu \(\bar{x}\), phương sai mẫu \(s^2\) hoặc tỷ lệ mẫu \(\hat p\). Ta dùng thống kê mẫu để ước lượng tham số chưa biết.

Phải phân biệt ba khái niệm:

1. **Tham số cần ước lượng:** đại lượng của tổng thể, thường ký hiệu bằng chữ Hy Lạp.
2. **Bộ ước lượng** (*estimator*): quy tắc hoặc công thức lấy mẫu làm đầu vào để tạo ra một giá trị ước lượng.
3. **Giá trị ước lượng** (*estimate*): con số cụ thể thu được sau khi áp dụng bộ ước lượng lên mẫu đang có.

Ví dụ, \(\bar X\) là bộ ước lượng của \(\mu\); khi một mẫu cho \(\bar x=72\), số 72 là giá trị ước lượng từ mẫu đó.

## 2. Vì sao ước lượng luôn có độ bất định?

Nếu lấy hai mẫu khác nhau từ cùng một tổng thể, các trung bình mẫu thường không giống nhau. Chẳng hạn, một mẫu có thể cho trung bình 71, mẫu khác cho 73. Sự thay đổi này gọi là **biến thiên lấy mẫu** (*sampling variability*).

Ngoài biến thiên lấy mẫu, dữ liệu có thể chịu ảnh hưởng bởi:

- Sai số thiết bị đo hoặc quy trình ghi nhận.
- Mẫu không đại diện do cách chọn mẫu.
- Dữ liệu thiếu hoặc bị loại bỏ có hệ thống.
- Mô hình toán học không mô tả đầy đủ quá trình sinh dữ liệu.
- Làm tròn và sai số số học trong tính toán.

Do đó, độ bất định của kết quả có thể đến từ nhiều nguồn. Một khoảng tin cậy được tính đúng không thể tự sửa một mẫu bị thiên lệch hoặc một thiết bị đo chưa được hiệu chuẩn.

### Bất định ngẫu nhiên và bất định do thiếu hiểu biết

Hai cách phân loại hữu ích:

- **Bất định ngẫu nhiên** (*aleatory uncertainty*): biến thiên vốn có của hiện tượng, ví dụ thời gian xử lý khác nhau giữa các yêu cầu.
- **Bất định nhận thức** (*epistemic uncertainty*): bất định do ta chưa biết đủ về hệ thống, chẳng hạn chưa biết tham số, chưa chọn đúng mô hình hoặc chưa đo đủ dữ liệu.

Tăng số quan sát thường làm giảm bất định lấy mẫu, nhưng không nhất thiết loại bỏ sai số đo, thiên lệch chọn mẫu hoặc sai mô hình.

## 3. Ước lượng điểm

**Ước lượng điểm** (*point estimate*) là một giá trị đơn dùng để đại diện cho tham số chưa biết.

### Trung bình mẫu

Với dữ liệu \(x_1,\ldots,x_n\), trung bình mẫu là:

\[
\boxed{\bar x=\frac1n\sum_{i=1}^{n}x_i.}
\]

Nếu các quan sát được lấy độc lập từ cùng một phân phối có kỳ vọng \(\mu\) hữu hạn, thì:

\[
E[\bar X]=\mu.
\]

Vì vậy trung bình mẫu là bộ ước lượng không chệch của trung bình tổng thể trong mô hình lấy mẫu này.

### Tỷ lệ mẫu

Nếu mỗi quan sát là thành công hoặc thất bại, đặt \(X_i=1\) khi thành công và \(X_i=0\) khi thất bại. Tỷ lệ thành công mẫu:

\[
\boxed{\hat p=\frac1n\sum_{i=1}^{n}X_i.}
\]

Với mẫu Bernoulli độc lập cùng xác suất thành công \(p\), ta có:

\[
E[\hat p]=p,\qquad
\operatorname{Var}(\hat p)=\frac{p(1-p)}n.
\]

### Trung vị mẫu

Trung vị là giá trị ở giữa sau khi sắp xếp dữ liệu. Với dữ liệu có ngoại lệ lớn hoặc phân phối lệch, trung vị có thể mô tả vị trí trung tâm tốt hơn trung bình.

Không có một ước lượng điểm tốt nhất trong mọi tình huống. Lựa chọn phụ thuộc đại lượng cần mô tả, phân phối dữ liệu, tác động của ngoại lệ và mục tiêu phân tích.

## 4. Phương sai mẫu và độ phân tán

Trung bình không mô tả hết dữ liệu. Hai tập dữ liệu có cùng trung bình nhưng mức phân tán rất khác nhau.

Phương sai mẫu không chệch thường dùng là:

\[
\boxed{s^2=\frac1{n-1}\sum_{i=1}^{n}(x_i-\bar x)^2.}
\]

Độ lệch chuẩn mẫu:

\[
s=\sqrt{s^2}.
\]

Mẫu số \(n-1\) là hiệu chỉnh Bessel. Với các quan sát độc lập cùng phân phối có phương sai hữu hạn, \(s^2\) là ước lượng không chệch của phương sai tổng thể \(\sigma^2\).

Độ lệch chuẩn có cùng đơn vị với dữ liệu, trong khi phương sai có đơn vị bình phương. Ví dụ, nếu thời gian đo bằng mili giây, độ lệch chuẩn cũng tính bằng mili giây.

### Ví dụ

Với dữ liệu:

\[
2,\ 4,\ 4,\ 6,
\]

trung bình mẫu:

\[
\bar x=\frac{2+4+4+6}{4}=4.
\]

Phương sai mẫu:

\[
s^2=\frac{(2-4)^2+(4-4)^2+(4-4)^2+(6-4)^2}{3}
=\frac83.
\]

Độ lệch chuẩn mẫu:

\[
s=\sqrt{\frac83}\approx1.633.
\]

## 5. Độ chệch, phương sai và sai số bình phương trung bình

Một bộ ước lượng \(\hat\theta\) có thể thay đổi giữa các mẫu. Chất lượng của nó thường được mô tả bằng:

### Độ chệch

\[
\boxed{\operatorname{Bias}(\hat\theta)
=E[\hat\theta]-\theta.}
\]

Nếu \(E[\hat\theta]=\theta\), bộ ước lượng không chệch (*unbiased*). Nếu kỳ vọng khác tham số, bộ ước lượng có chệch.

### Phương sai của bộ ước lượng

\[
\operatorname{Var}(\hat\theta)
=E[(\hat\theta-E[\hat\theta])^2].
\]

Phương sai nhỏ nghĩa là các giá trị ước lượng qua nhiều mẫu tập trung hơn quanh kỳ vọng của bộ ước lượng.

### Sai số bình phương trung bình

Sai số bình phương trung bình (*mean squared error*, MSE) là:

\[
\boxed{
\operatorname{MSE}(\hat\theta)
=E[(\hat\theta-\theta)^2]
=\operatorname{Var}(\hat\theta)
+\operatorname{Bias}(\hat\theta)^2.
}
\]

MSE cân bằng hai khía cạnh: độ chệch và độ phân tán. Một bộ ước lượng có chệch nhỏ nhưng phương sai thấp đôi khi có MSE nhỏ hơn một bộ ước lượng không chệch nhưng dao động rất mạnh.

### Đánh đổi độ chệch – phương sai

Trong mô hình hóa và học máy, mô hình quá đơn giản có thể bỏ sót cấu trúc dữ liệu (chệch cao); mô hình quá phức tạp có thể nhạy với từng mẫu huấn luyện (phương sai cao). Chọn mô hình tốt là cân bằng khả năng mô tả và khả năng khái quát hóa.

## 6. Sai số chuẩn

Độ lệch chuẩn \(s\) mô tả độ phân tán của **các quan sát**. Sai số chuẩn (*standard error*, SE) mô tả độ phân tán của **một bộ ước lượng qua các mẫu lặp lại**.

Với \(n\) quan sát độc lập cùng phương sai \(\sigma^2\), phương sai của trung bình mẫu là:

\[
\operatorname{Var}(\bar X)=\frac{\sigma^2}{n}.
\]

Do đó sai số chuẩn thật của trung bình mẫu:

\[
\boxed{\operatorname{SE}(\bar X)=\frac{\sigma}{\sqrt n}.}
\]

Vì \(\sigma\) thường chưa biết, ta ước lượng bằng:

\[
\boxed{\widehat{\operatorname{SE}}(\bar X)=\frac{s}{\sqrt n}.}
\]

Nếu các quan sát độc lập và cùng phân phối, tăng kích thước mẫu lên bốn lần sẽ làm sai số chuẩn của trung bình giảm khoảng một nửa.

Không được nhầm \(s\) với \(s/\sqrt n\): \(s\) nói dữ liệu phân tán đến đâu; \(s/\sqrt n\) nói trung bình mẫu bất định đến đâu do lấy mẫu.

## 7. Phân phối lấy mẫu và định lý giới hạn trung tâm

Một bộ ước lượng là biến ngẫu nhiên vì nó phụ thuộc mẫu ngẫu nhiên. **Phân phối lấy mẫu** (*sampling distribution*) là phân phối của bộ ước lượng khi tưởng tượng lặp lại quy trình lấy mẫu nhiều lần theo cùng một thiết kế.

Nếu \(X_1,\ldots,X_n\) độc lập, cùng phân phối, có kỳ vọng \(\mu\) và phương sai hữu hạn \(\sigma^2\), định lý giới hạn trung tâm cho biết khi \(n\) đủ lớn:

\[
\boxed{
\frac{\bar X-\mu}{\sigma/\sqrt n}
\ \text{xấp xỉ phân phối chuẩn chuẩn hóa}.
}
\]

Điều này giải thích vì sao khoảng tin cậy cho trung bình thường dựa trên phân phối chuẩn hoặc phân phối \(t\).

Không có một kích thước mẫu tối thiểu đúng cho mọi phân phối. Dữ liệu có đuôi rất nặng, phụ thuộc mạnh hoặc ngoại lệ lớn có thể khiến xấp xỉ chuẩn hội tụ chậm. Khi đó cần xem xét thiết kế lấy mẫu, biến đổi, phương pháp robust hoặc bootstrap phù hợp.

## 8. Khoảng tin cậy cho trung bình khi phương sai chưa biết

Với mẫu độc lập từ phân phối chuẩn có trung bình \(\mu\) và phương sai chưa biết, khoảng tin cậy hai phía mức \(100(1-\alpha)\%\) cho \(\mu\) là:

\[
\boxed{
\bar x\ \pm\
t_{1-\alpha/2,n-1}\frac{s}{\sqrt n}.
}
\]

Trong đó:

- \(\bar x\): trung bình mẫu.
- \(s\): độ lệch chuẩn mẫu.
- \(n\): kích thước mẫu.
- \(t_{1-\alpha/2,n-1}\): phân vị của phân phối Student \(t\) với \(n-1\) bậc tự do.
- \(1-\alpha\): mức tin cậy, ví dụ 0.95 cho khoảng 95%.

Khoảng có dạng:

\[
[L,U]=
\left[
\bar x-t_{1-\alpha/2,n-1}\frac{s}{\sqrt n},
\bar x+t_{1-\alpha/2,n-1}\frac{s}{\sqrt n}
\right].
\]

Khi mẫu lớn, phân phối \(t\) gần phân phối chuẩn chuẩn hóa; khi mẫu nhỏ, đuôi \(t\) dày hơn và phản ánh bất định do phải ước lượng phương sai.

## 9. Diễn giải đúng khoảng tin cậy

Khoảng tin cậy 95% có cách diễn giải theo tần suất:

> Nếu lặp lại quy trình lấy mẫu và xây dựng khoảng theo cùng một phương pháp rất nhiều lần, khoảng 95% các khoảng thu được sẽ chứa tham số thật.

Trong cách diễn giải cổ điển, sau khi đã quan sát mẫu và tính ra một khoảng cụ thể, tham số tổng thể được xem là cố định. Không nên nói rằng “xác suất tham số thật nằm trong khoảng vừa tính là 95%” nếu không chuyển sang khuôn khổ xác suất Bayes.

Khoảng tin cậy cũng không có nghĩa 95% dữ liệu nằm trong khoảng. Nó mô tả bất định của tham số, không phải độ phân tán của các quan sát riêng lẻ.

Mức tin cậy cao hơn thường tạo khoảng rộng hơn. Với cùng mức tin cậy và độ phân tán, kích thước mẫu lớn hơn thường làm khoảng hẹp hơn.

## 10. Ví dụ tính khoảng tin cậy cho trung bình

Một nhóm đo thời gian xử lý của 25 yêu cầu độc lập. Mẫu cho:

\[
n=25,\qquad \bar x=72\text{ ms},\qquad s=10\text{ ms}.
\]

Ta muốn lập khoảng tin cậy 95% cho trung bình tổng thể. Với 24 bậc tự do, phân vị \(t_{0.975,24}\) xấp xỉ 2.064.

Sai số biên:

\[
E=2.064\frac{10}{\sqrt{25}}
=2.064\cdot2.0
=4.128\text{ ms}.
\]

Khoảng tin cậy:

\[
[72-4.128,\ 72+4.128]
=[67.872,\ 76.128]\text{ ms}.
\]

Ta báo cáo xấp xỉ:

\[
\boxed{\mu\in[67.87,\ 76.13]\text{ ms}}
\]

theo thủ tục khoảng tin cậy 95%, với giả định mẫu độc lập và phân phối đủ phù hợp (đặc biệt, mẫu nhỏ cần giả định chuẩn hoặc một lập luận robust thích hợp).

Khoảng này không nói rằng 95% yêu cầu có thời gian xử lý nằm trong đoạn. Nó nói về trung bình của tổng thể.

## 11. Khoảng tin cậy cho tỷ lệ

Với \(k\) thành công trong \(n\) phép thử Bernoulli độc lập, tỷ lệ mẫu:

\[
\hat p=\frac kn.
\]

Một công thức xấp xỉ đơn giản là khoảng Wald:

\[
\hat p\pm z_{1-\alpha/2}
\sqrt{\frac{\hat p(1-\hat p)}n}.
\]

Tuy nhiên, khoảng Wald có thể hoạt động kém khi mẫu nhỏ hoặc \(\hat p\) gần 0 hay 1; nó thậm chí có thể cho cận ngoài đoạn \([0,1]\).

Một lựa chọn thường tốt hơn là **khoảng Wilson**. Đặt \(z=z_{1-\alpha/2}\), tâm và bán kính:

\[
C=
\frac{\hat p+\frac{z^2}{2n}}{1+\frac{z^2}{n}},
\]

\[
H=
\frac{z}{1+\frac{z^2}{n}}
\sqrt{
\frac{\hat p(1-\hat p)}n+\frac{z^2}{4n^2}
}.
\]

Khoảng Wilson:

\[
\boxed{[C-H,\ C+H].}
\]

Khoảng này nằm trong \([0,1]\) và thường có độ bao phủ tốt hơn Wald trong các tình huống tỷ lệ gần biên.

### Ví dụ

Trong 100 yêu cầu, có 8 yêu cầu lỗi:

\[
n=100,\quad k=8,\quad\hat p=0.08.
\]

Với khoảng Wilson 95%, \(z\approx1.96\). Ta tính được khoảng xấp xỉ:

\[
[0.041,\ 0.151].
\]

Kết quả cho thấy tỷ lệ lỗi tổng thể còn bất định đáng kể dù tỷ lệ mẫu là 8%. Nếu cần quyết định vận hành, phải cân nhắc chi phí của lỗi và mức độ chính xác mong muốn, không chỉ nhìn ước lượng điểm.

## 12. Khoảng dự đoán khác khoảng tin cậy

Khoảng tin cậy cho trung bình mô tả bất định về một tham số. **Khoảng dự đoán** (*prediction interval*) mô tả miền giá trị có thể xuất hiện cho một quan sát mới.

Với mẫu chuẩn độc lập, khoảng dự đoán hai phía cho một quan sát mới có dạng:

\[
\boxed{
\bar x\pm t_{1-\alpha/2,n-1}s\sqrt{1+\frac1n}.
}
\]

Hệ số \(\sqrt{1+1/n}\) làm khoảng dự đoán rộng hơn khoảng tin cậy cho trung bình:

\[
\bar x\pm t_{1-\alpha/2,n-1}\frac{s}{\sqrt n}.
\]

Lý do là quan sát mới chịu cả bất định về trung bình tổng thể lẫn biến thiên cá thể. Không nên dùng khoảng tin cậy của trung bình để mô tả nơi 95% quan sát mới sẽ rơi vào.

## 13. Bootstrap: ước lượng độ bất định bằng lấy mẫu lại

Khi công thức lý thuyết cho sai số chuẩn hoặc khoảng tin cậy khó xây dựng, ta có thể dùng **bootstrap**.

Với mẫu quan sát \(x_1,\ldots,x_n\), bootstrap phi tham số thực hiện:

1. Lấy ngẫu nhiên \(n\) quan sát có hoàn lại từ mẫu ban đầu để tạo một mẫu bootstrap.
2. Tính thống kê cần quan tâm trên mẫu đó, chẳng hạn trung vị hoặc hệ số hồi quy.
3. Lặp lại quy trình \(B\) lần, thu được \(\hat\theta_1^*,\ldots,\hat\theta_B^*\).
4. Dùng phân phối các giá trị bootstrap để ước lượng sai số chuẩn, độ chệch hoặc khoảng tin cậy.

Ước lượng sai số chuẩn bootstrap:

\[
\widehat{\operatorname{SE}}_{\mathrm{boot}}
=
\sqrt{
\frac1{B-1}\sum_{b=1}^{B}
(\hat\theta_b^*-\bar\theta^*)^2
},
\]

trong đó:

\[
\bar\theta^*=\frac1B\sum_{b=1}^{B}\hat\theta_b^*.
\]

Khoảng percentile đơn giản dùng các phân vị \(\alpha/2\) và \(1-\alpha/2\) của các giá trị bootstrap:

\[
[Q_{\alpha/2}^*,Q_{1-\alpha/2}^*].
\]

Có nhiều biến thể bootstrap khác như basic, studentized và BCa. Chúng có đặc tính khác nhau; percentile không phải lúc nào cũng là lựa chọn tốt nhất.

Bootstrap không sửa được mẫu ban đầu thiếu đại diện, không tự xử lý đúng cấu trúc phụ thuộc nếu lấy lại mẫu sai cách, và có thể kém tin cậy với mẫu rất nhỏ hoặc thống kê không trơn. Nếu dữ liệu có cấu trúc theo cụm, chuỗi thời gian hoặc từng cá thể được đo lặp, phải chọn cách bootstrap giữ được cấu trúc đó.

## 14. Ví dụ bootstrap cho trung vị

Trung vị ít nhạy với ngoại lệ hơn trung bình, nhưng công thức sai số chuẩn của nó có thể khó dùng khi phân phối chưa biết. Bootstrap cho phép ước lượng độ bất định từ mẫu:

~~~python
import numpy as np

data = np.array([12, 13, 14, 15, 16, 18, 21, 35], dtype=float)
rng = np.random.default_rng(2026)

B = 10_000
bootstrap_medians = np.empty(B)

for b in range(B):
    sample = rng.choice(data, size=len(data), replace=True)
    bootstrap_medians[b] = np.median(sample)

estimate = np.median(data)
standard_error = bootstrap_medians.std(ddof=1)
lower, upper = np.quantile(bootstrap_medians, [0.025, 0.975])

print("median:", estimate)
print("bootstrap SE:", standard_error)
print("percentile interval:", lower, upper)
~~~

Kết quả phụ thuộc mẫu và hạt giống ngẫu nhiên. Với chỉ 8 quan sát, khoảng bootstrap có thể chưa ổn định; cần xem nó như một ước lượng dựa trên dữ liệu hiện có, không phải bảo đảm chính xác.

## 15. Suy luận Bayes và khoảng tin cậy hậu nghiệm

Trong thống kê Bayes, tham số chưa biết được mô hình hóa như một biến ngẫu nhiên. Ta kết hợp:

- **Phân phối tiên nghiệm** (*prior*) \(p(\theta)\), biểu diễn thông tin trước khi quan sát dữ liệu.
- **Hàm hợp lý** (*likelihood*) \(p(D\mid\theta)\), mô tả xác suất dữ liệu \(D\) khi tham số là \(\theta\).
- **Phân phối hậu nghiệm** (*posterior*) \(p(\theta\mid D)\), cập nhật sau khi quan sát dữ liệu.

Định lý Bayes:

\[
\boxed{
p(\theta\mid D)=
\frac{p(D\mid\theta)p(\theta)}{p(D)}.
}
\]

Trong đó \(p(D)\) là hằng số chuẩn hóa để phân phối hậu nghiệm có tổng hoặc tích phân bằng 1.

Một **khoảng tin cậy Bayes** (*credible interval*) 95% là một khoảng \(C\) thỏa:

\[
P(\theta\in C\mid D)=0.95.
\]

Đây là phát biểu xác suất về tham số theo phân phối hậu nghiệm đã chọn. Nó khác cách diễn giải tần suất của khoảng tin cậy cổ điển.

Kết quả Bayes phụ thuộc vào dữ liệu và mô hình, đồng thời có thể phụ thuộc đáng kể vào prior khi dữ liệu ít. Vì vậy cần mô tả prior và kiểm tra độ nhạy của kết luận với các lựa chọn prior hợp lý.

## 16. Ví dụ Bayes cho tỷ lệ lỗi

Giả sử xác suất một yêu cầu bị lỗi là \(p\). Chọn prior:

\[
p\sim\operatorname{Beta}(\alpha,\beta).
\]

Nếu quan sát \(k\) lỗi trong \(n\) yêu cầu độc lập, likelihood là nhị thức và posterior:

\[
\boxed{
p\mid D\sim
\operatorname{Beta}(\alpha+k,\beta+n-k).
}
\]

Với prior đều \(\operatorname{Beta}(1,1)\), quan sát 8 lỗi trong 100 yêu cầu cho:

\[
p\mid D\sim\operatorname{Beta}(9,93).
\]

Trung bình hậu nghiệm:

\[
E[p\mid D]=\frac9{102}\approx0.0882.
\]

Có thể lấy khoảng credible 95% bằng phân vị 2.5% và 97.5% của phân phối Beta hậu nghiệm. Khoảng này trả lời xác suất hậu nghiệm về \(p\), với điều kiện mô hình Bernoulli và prior đã chọn là phù hợp.

## 17. Độ bất định của phép đo

Không phải mọi độ bất định đều đến từ việc lấy mẫu. Một cảm biến có thể có sai số hiệu chuẩn, độ phân giải hữu hạn hoặc nhiễu đo.

Nếu phép đo được biểu diễn:

\[
y=y_{\mathrm{true}}+\varepsilon,
\]

thì \(\varepsilon\) mô tả sai số đo theo một mô hình. Có thể phân biệt:

- Sai số hệ thống (*systematic error*): làm kết quả lệch theo một hướng, chẳng hạn cảm biến luôn đo cao hơn thực tế 0.5 đơn vị.
- Sai số ngẫu nhiên (*random error*): thay đổi giữa các lần đo, có thể giảm khi lấy trung bình nhiều phép đo độc lập.

Lấy trung bình nhiều lần đo không tự loại bỏ sai số hệ thống. Cần hiệu chuẩn, đo đối chứng hoặc mô hình hóa độ lệch.

Nếu thiết bị có độ phân giải \(q\), làm tròn đến bội gần nhất của \(q\) thường tạo sai số lượng tử hóa nằm trong khoảng xấp xỉ \([-q/2,q/2]\), nếu giả định làm tròn gần nhất và không có quy tắc đặc biệt tại điểm giữa.

## 18. Truyền độ bất định qua phép tính

Một đại lượng đầu ra thường được tính từ nhiều đầu vào:

\[
y=f(x_1,\ldots,x_n).
\]

Nếu các đầu vào không chắc chắn, \(y\) cũng không chắc chắn. Ta cần truyền độ bất định từ đầu vào sang đầu ra.

### Cộng và trừ

Nếu \(Y=X_1+X_2\), thì:

\[
\operatorname{Var}(Y)
=\operatorname{Var}(X_1)+\operatorname{Var}(X_2)
+2\operatorname{Cov}(X_1,X_2).
\]

Với hiệu \(Y=X_1-X_2\), dấu của số hạng hiệp phương sai đổi thành dấu trừ:

\[
\operatorname{Var}(Y)
=\operatorname{Var}(X_1)+\operatorname{Var}(X_2)
-2\operatorname{Cov}(X_1,X_2).
\]

Nếu hai đầu vào độc lập, hiệp phương sai bằng 0 và phương sai cộng lại.

### Nhân với hằng số

Nếu \(Y=cX\):

\[
\operatorname{Var}(Y)=c^2\operatorname{Var}(X),
\qquad
\operatorname{SD}(Y)=|c|\operatorname{SD}(X).
\]

### Tổng quát bằng xấp xỉ tuyến tính

Gọi vectơ đầu vào \(X\) có trung bình \(\mu\) và ma trận hiệp phương sai \(\Sigma\). Nếu \(f\) khả vi và độ bất định đầu vào đủ nhỏ quanh \(\mu\), ta tuyến tính hóa:

\[
f(X)\approx f(\mu)+\nabla f(\mu)^T(X-\mu).
\]

Do đó:

\[
\boxed{
\operatorname{Var}(f(X))
\approx
\nabla f(\mu)^T\Sigma\nabla f(\mu).
}
\]

Đây là phương pháp delta bậc nhất. Nó tính đến cả phương sai và tương quan giữa các đầu vào.

## 19. Ví dụ truyền độ bất định cho tổng hai phép đo

Hai phép đo độc lập của hai thành phần khác nhau cho:

\[
X_1=10.0,\quad u_1=0.2,
\qquad
X_2=12.0,\quad u_2=0.3,
\]

trong đó \(u_i\) là độ lệch chuẩn đo.

Nếu ta cộng hai giá trị:

\[
Y=X_1+X_2=22.0.
\]

Nếu hai phép đo độc lập:

\[
u_Y=\sqrt{u_1^2+u_2^2}
=\sqrt{0.2^2+0.3^2}
\approx0.361.
\]

Nếu chúng có tương quan, cần thêm hiệp phương sai:

\[
u_Y^2=u_1^2+u_2^2+2\operatorname{Cov}(X_1,X_2).
\]

Không được tự giả định độc lập chỉ vì hai phép đo được ghi ở hai cột khác nhau; cùng thiết bị hoặc cùng môi trường có thể tạo sai số tương quan.

## 20. Truyền độ bất định cho tích và thương

Với hai đại lượng dương \(X,Y\) có độ bất định tương đối nhỏ, độc lập, xấp xỉ bậc nhất cho:

\[
\left(\frac{u_{XY}}{XY}\right)^2
\approx
\left(\frac{u_X}{X}\right)^2
+
\left(\frac{u_Y}{Y}\right)^2
\]

cho tích \(XY\). Với thương \(X/Y\), công thức tương đối bậc nhất cũng có dạng cộng bình phương:

\[
\left(\frac{u_{X/Y}}{X/Y}\right)^2
\approx
\left(\frac{u_X}{X}\right)^2
+
\left(\frac{u_Y}{Y}\right)^2.
\]

Các công thức trên giả định độc lập và sai số đủ nhỏ để bỏ qua số hạng bậc cao. Nếu đầu vào tương quan, phải thêm số hạng hiệp phương sai theo đạo hàm riêng.

Ví dụ, diện tích hình chữ nhật \(A=LW\). Nếu \(L,W\) độc lập và có độ lệch chuẩn nhỏ \(u_L,u_W\), thì:

\[
\left(\frac{u_A}{A}\right)^2
\approx
\left(\frac{u_L}{L}\right)^2
+
\left(\frac{u_W}{W}\right)^2.
\]

## 21. Truyền độ bất định bằng mô phỏng Monte Carlo

Khi hàm \(f\) phi tuyến mạnh, đầu vào có phân phối không chuẩn hoặc xấp xỉ tuyến tính không đủ chính xác, có thể dùng mô phỏng Monte Carlo:

1. Xác định phân phối xác suất của các đầu vào, bao gồm tương quan nếu có.
2. Sinh nhiều bộ đầu vào \(X^{(1)},\ldots,X^{(B)}\).
3. Tính \(Y^{(b)}=f(X^{(b)})\) cho từng bộ.
4. Dùng phân phối các giá trị \(Y^{(b)}\) để ước lượng trung bình, độ lệch chuẩn và các phân vị.

Ví dụ, nếu đầu ra là:

\[
Y=\frac{X_1X_2}{X_3},
\]

và các đầu vào có độ bất định đáng kể, ta có thể mô phỏng \(X_1,X_2,X_3\) theo các phân phối đã xác định rồi tính phân phối của \(Y\).

Monte Carlo không làm cho giả định đầu vào trở nên đúng. Nếu phân phối đầu vào hoặc cấu trúc tương quan bị mô hình hóa sai, phân phối đầu ra cũng có thể sai. Cần kiểm tra độ nhạy theo các giả định quan trọng.

## 22. Độ bất định trong hồi quy

Trong mô hình hồi quy:

\[
Y_i=\beta_0+\beta_1X_i+\varepsilon_i,
\]

ta dùng dữ liệu để ước lượng hệ số \(\beta_0,\beta_1\). Kết quả không chỉ là đường hồi quy mà còn có độ bất định của hệ số và dự đoán.

Các khái niệm cần phân biệt:

- Khoảng tin cậy cho hệ số \(\beta_1\): bất định về hệ số độ dốc của tổng thể theo mô hình.
- Khoảng tin cậy cho giá trị trung bình có điều kiện \(E[Y\mid X=x_0]\): bất định về đường hồi quy trung bình tại \(x_0\).
- Khoảng dự đoán cho một \(Y_{\mathrm{new}}\) tại \(x_0\): gồm cả bất định của đường hồi quy và nhiễu cá thể, nên thường rộng hơn.

Khoảng tin cậy hẹp cho hệ số không chứng minh mô hình đúng. Cần kiểm tra phần dư, dạng quan hệ, phương sai thay đổi, phụ thuộc giữa quan sát và các điểm ảnh hưởng mạnh.

## 23. Thiếu dữ liệu và bất định của kết luận

Khi dữ liệu thiếu, việc loại bỏ các hàng thiếu có thể tạo thiên lệch nếu xác suất thiếu liên quan đến giá trị chưa quan sát.

Ba cơ chế thiếu dữ liệu thường được phân biệt:

- **MCAR** (*Missing Completely At Random*): khả năng thiếu không phụ thuộc dữ liệu quan sát hay chưa quan sát.
- **MAR** (*Missing At Random*): sau khi điều kiện hóa trên dữ liệu quan sát, khả năng thiếu không còn phụ thuộc giá trị chưa quan sát.
- **MNAR** (*Missing Not At Random*): khả năng thiếu còn phụ thuộc giá trị chưa quan sát.

Phân tích chỉ trên các hàng đầy đủ có thể hợp lý dưới một số giả định như MCAR, nhưng có thể gây thiên lệch dưới MAR hoặc MNAR. Cần nêu giả định, cân nhắc bù dữ liệu nhiều lần (*multiple imputation*) hoặc phân tích độ nhạy khi cơ chế thiếu không chắc chắn.

## 24. Lựa chọn phương pháp ước lượng

Không có một phương pháp duy nhất phù hợp với mọi dữ liệu. Một số gợi ý:

| Tình huống | Phương pháp có thể xem xét | Điểm cần kiểm tra |
|---|---|---|
| Ước lượng trung bình từ mẫu độc lập | Trung bình mẫu và khoảng \(t\) | Ngoại lệ, phân phối, thiết kế lấy mẫu |
| Dữ liệu lệch hoặc có ngoại lệ | Trung vị, trimmed mean, bootstrap phù hợp | Mục tiêu đại lượng và độ ổn định |
| Ước lượng tỷ lệ nhị thức | Khoảng Wilson hoặc phương pháp chính xác | Kích thước mẫu, tỷ lệ gần 0 hoặc 1 |
| Thống kê phức tạp, công thức khó | Bootstrap | Cơ chế lấy mẫu lại và kích thước mẫu |
| Có prior có cơ sở | Suy luận Bayes | Độ nhạy với prior và kiểm tra mô hình |
| Đầu ra là hàm phi tuyến của đầu vào | Delta method hoặc Monte Carlo | Mức độ phi tuyến và tương quan |
| Dữ liệu theo cụm hoặc chuỗi thời gian | Mô hình/ bootstrap giữ cấu trúc phụ thuộc | Không giả định các hàng độc lập |

Phương pháp phải phù hợp với câu hỏi nghiên cứu và thiết kế dữ liệu, không chỉ với công thức dễ tính nhất.

## 25. Quy trình phân tích dữ liệu có xét độ bất định

Một quy trình thực hành có thể gồm:

1. **Xác định đại lượng cần biết:** viết rõ tham số hoặc đại lượng dự đoán, đơn vị và phạm vi tổng thể.
2. **Mô tả thiết kế dữ liệu:** dữ liệu đến từ lấy mẫu ngẫu nhiên, quan sát hệ thống, thử nghiệm hay log vận hành; ghi rõ đơn vị lấy mẫu và thời gian.
3. **Kiểm tra chất lượng:** xem giá trị thiếu, trùng lặp, ngoại lệ, đơn vị, hiệu chuẩn và khả năng thiên lệch chọn mẫu.
4. **Khám phá dữ liệu:** dùng thống kê mô tả, biểu đồ và phân tích phân phối trước khi chọn mô hình.
5. **Chọn bộ ước lượng:** cân nhắc độ chệch, phương sai, độ bền với ngoại lệ và giả định.
6. **Định lượng độ bất định:** tính sai số chuẩn, khoảng tin cậy, khoảng dự đoán, bootstrap hoặc posterior tùy câu hỏi.
7. **Truyền độ bất định:** nếu kết quả được tính từ nhiều đầu vào, xét phương sai và hiệp phương sai hoặc dùng mô phỏng.
8. **Kiểm tra độ nhạy:** thay đổi giả định quan trọng, ngưỡng loại ngoại lệ, prior hoặc cấu trúc mô hình để xem kết luận có đổi không.
9. **Diễn giải theo ngữ cảnh:** phân biệt độ bất định thống kê với sai số hệ thống và hạn chế dữ liệu.
10. **Báo cáo có thể tái lập:** nêu phương pháp, cỡ mẫu, ước lượng, khoảng, giả định, đơn vị và hạt giống ngẫu nhiên nếu dùng mô phỏng.

## 26. Ví dụ Python: ước lượng trung bình và khoảng tin cậy

Đoạn mã sau tính trung bình, độ lệch chuẩn mẫu, sai số chuẩn và khoảng tin cậy \(t\) hai phía:

~~~python
import numpy as np
from scipy import stats

data = np.array([
    68.2, 71.4, 69.8, 73.1, 70.5,
    72.0, 74.2, 69.1, 71.8, 70.9
])

n = len(data)
mean = data.mean()
sample_sd = data.std(ddof=1)
standard_error = sample_sd / np.sqrt(n)

confidence = 0.95
alpha = 1.0 - confidence
t_critical = stats.t.ppf(1.0 - alpha / 2.0, df=n - 1)
margin = t_critical * standard_error

lower = mean - margin
upper = mean + margin

print("n:", n)
print("mean:", mean)
print("sample SD:", sample_sd)
print("standard error:", standard_error)
print("95% confidence interval:", (lower, upper))
~~~

Khoảng này dựa trên giả định các quan sát độc lập từ một tổng thể chuẩn; với mẫu đủ lớn, xấp xỉ có thể dùng dưới điều kiện rộng hơn. Nếu dữ liệu có cụm, chuỗi thời gian hoặc mẫu thiết kế phức tạp, công thức trên không tự động còn phù hợp.

## 27. Ví dụ Python: khoảng Wilson cho tỷ lệ

~~~python
from statsmodels.stats.proportion import proportion_confint

successes = 8
observations = 100

lower, upper = proportion_confint(
    count=successes,
    nobs=observations,
    alpha=0.05,
    method="wilson",
)

print("sample proportion:", successes / observations)
print("95% Wilson interval:", (lower, upper))
~~~

Tên thư viện và phương thức cần được kiểm tra theo phiên bản môi trường sử dụng. Mã minh họa việc chọn Wilson thay cho Wald trong trường hợp tỷ lệ mẫu thấp.

## 28. Ví dụ Python: truyền độ bất định bằng Monte Carlo

Giả sử diện tích hình chữ nhật là \(A=LW\). Ta mô hình hóa hai phép đo chiều dài và chiều rộng bằng phân phối chuẩn độc lập:

~~~python
import numpy as np

rng = np.random.default_rng(2026)

length = rng.normal(loc=10.0, scale=0.2, size=200_000)
width = rng.normal(loc=4.0, scale=0.1, size=200_000)

area = length * width

estimate = area.mean()
uncertainty = area.std(ddof=1)
interval = np.quantile(area, [0.025, 0.975])

print("estimated mean area:", estimate)
print("standard uncertainty:", uncertainty)
print("central 95% simulation interval:", interval)
~~~

Khoảng phân vị từ mô phỏng mô tả phân phối đầu ra theo các giả định đã chọn. Đây không tự động là khoảng tin cậy tần suất cho một tham số; cách diễn giải phụ thuộc mô hình xác suất đầu vào.

## 29. Cách báo cáo kết quả có độ bất định

Một báo cáo hữu ích cần nêu:

- Đại lượng được ước lượng và đơn vị.
- Cỡ mẫu và cách thu thập dữ liệu.
- Ước lượng điểm.
- Thước đo độ bất định, ví dụ sai số chuẩn hoặc khoảng tin cậy.
- Mức tin cậy hoặc xác suất hậu nghiệm, cùng phương pháp đã dùng.
- Giả định quan trọng và các giới hạn của dữ liệu.

Ví dụ cách viết:

> Trong 25 yêu cầu được lấy mẫu độc lập, thời gian xử lý trung bình là 72 ms. Khoảng tin cậy \(t\) hai phía 95% cho trung bình tổng thể là [67.87, 76.13] ms. Khoảng được tính dưới giả định các quan sát độc lập và phân phối đủ phù hợp; nó mô tả bất định về trung bình tổng thể, không phải khoảng chứa 95% thời gian của từng yêu cầu.

Tránh chỉ ghi một con số như “72 ms” nếu người đọc cần biết mức độ chính xác hoặc độ ổn định của kết luận.

## 30. Những lỗi thường gặp

**Nhầm độ lệch chuẩn với sai số chuẩn.** Độ lệch chuẩn mô tả phân tán của quan sát; sai số chuẩn mô tả phân tán của bộ ước lượng qua các mẫu.

**Nhầm khoảng tin cậy với khoảng chứa phần lớn dữ liệu.** Khoảng tin cậy cho trung bình không phải khoảng dự đoán cho quan sát mới.

**Diễn giải khoảng tin cậy 95% như xác suất hậu nghiệm 95%.** Trong cách tiếp cận tần suất, tham số cố định và tỷ lệ bao phủ được xét qua các mẫu lặp lại.

**Cho rằng phần dư hoặc sai số đo tự biến mất khi tăng mẫu.** Tăng mẫu có thể giảm sai số lấy mẫu, nhưng không tự loại bỏ sai số hệ thống hay thiên lệch.

**Dùng khoảng Wald cho tỷ lệ trong mọi trường hợp.** Wald có thể kém khi mẫu nhỏ hoặc tỷ lệ gần biên; Wilson thường là lựa chọn tốt hơn.

**Bootstrap dữ liệu phụ thuộc như thể độc lập.** Với chuỗi thời gian hoặc dữ liệu theo cụm, cách lấy mẫu lại phải giữ cấu trúc phụ thuộc.

**Bỏ qua tương quan khi truyền độ bất định.** Phương sai của tổng hoặc hiệu có số hạng hiệp phương sai; bỏ nó có thể làm độ bất định bị đánh giá sai.

**Coi Monte Carlo là cách sửa mô hình đầu vào.** Mô phỏng chỉ truyền các giả định đã cho; giả định sai vẫn tạo kết quả sai.

**Báo quá nhiều chữ số.** Độ chính xác hiển thị phải phù hợp với độ bất định và chất lượng dữ liệu.

**Bỏ qua cơ chế thiếu dữ liệu.** Loại các hàng thiếu có thể gây thiên lệch nếu dữ liệu không thiếu hoàn toàn ngẫu nhiên.

**Coi một ước lượng điểm là kết luận chắc chắn.** Cần nêu khoảng bất định và các giả định quan trọng để người đọc đánh giá độ tin cậy.

## 31. Tự kiểm tra

1. Phân biệt tổng thể, mẫu và tham số.
2. Phân biệt bộ ước lượng với giá trị ước lượng.
3. Viết công thức trung bình mẫu và phương sai mẫu.
4. Định nghĩa độ chệch của một bộ ước lượng.
5. Viết phân rã MSE thành phương sai và bình phương độ chệch.
6. Phân biệt độ lệch chuẩn và sai số chuẩn của trung bình mẫu.
7. Khi nào sai số chuẩn của trung bình mẫu bằng \(\sigma/\sqrt n\)?
8. Phát biểu ý nghĩa của định lý giới hạn trung tâm trong ước lượng trung bình.
9. Viết khoảng tin cậy \(t\) cho trung bình khi phương sai tổng thể chưa biết.
10. Diễn giải đúng một khoảng tin cậy tần suất 95%.
11. Vì sao khoảng dự đoán cho một quan sát mới rộng hơn khoảng tin cậy cho trung bình?
12. Viết công thức khoảng Wilson cho tỷ lệ.
13. Mô tả các bước chính của bootstrap phi tham số.
14. Phân biệt khoảng credible Bayes và khoảng tin cậy tần suất.
15. Viết công thức truyền phương sai cho tổng hai biến ngẫu nhiên có hiệp phương sai.
16. Khi nào có thể dùng phương pháp delta bậc nhất?
17. Vì sao tăng số lần đo không loại bỏ sai số hệ thống?
18. Phân biệt MCAR, MAR và MNAR.
19. Vì sao phải xem số điều kiện hoặc độ nhạy của mô hình khi diễn giải ước lượng?
20. Một báo cáo ước lượng nên có những thông tin nào ngoài con số trung tâm?

**Gợi ý trả lời:**

1. Tổng thể là toàn bộ đối tượng cần nghiên cứu; mẫu là phần quan sát; tham số là đại lượng cố định nhưng chưa biết của tổng thể.
2. Bộ ước lượng là quy tắc ngẫu nhiên theo mẫu; giá trị ước lượng là kết quả cụ thể trên mẫu đã quan sát.
3. \(\bar x=\sum_i x_i/n\), \(s^2=\sum_i(x_i-\bar x)^2/(n-1)\).
4. \(\operatorname{Bias}(\hat\theta)=E[\hat\theta]-\theta\).
5. \(\operatorname{MSE}=\operatorname{Var}(\hat\theta)+\operatorname{Bias}(\hat\theta)^2\).
6. Độ lệch chuẩn mô tả độ phân tán dữ liệu; sai số chuẩn mô tả độ phân tán của thống kê qua các mẫu.
7. Khi các quan sát độc lập, cùng phương sai \(\sigma^2\); công thức là sai số chuẩn thật khi \(\sigma\) đã biết.
8. Với các điều kiện độc lập, cùng phân phối và phương sai hữu hạn, phân phối chuẩn hóa của trung bình mẫu tiến gần phân phối chuẩn khi cỡ mẫu tăng.
9. \(\bar x\pm t_{1-\alpha/2,n-1}s/\sqrt n\).
10. Qua lặp lại quy trình lấy mẫu, khoảng 95% các khoảng được xây dựng theo phương pháp này chứa tham số thật.
11. Quan sát mới chịu cả bất định của trung bình lẫn biến thiên cá thể.
12. Với \(z=z_{1-\alpha/2}\), tâm \(C=(\hat p+z^2/(2n))/(1+z^2/n)\), bán kính \(H=z\sqrt{\hat p(1-\hat p)/n+z^2/(4n^2)}/(1+z^2/n)\); khoảng \([C-H,C+H]\).
13. Lấy mẫu có hoàn lại từ mẫu gốc, tính lại thống kê, lặp nhiều lần rồi dùng phân phối bootstrap để ước lượng sai số chuẩn hoặc khoảng.
14. Credible interval chứa tham số với xác suất hậu nghiệm đã nêu; confidence interval có tỷ lệ bao phủ dài hạn theo quy trình lấy mẫu.
15. \(\operatorname{Var}(X+Y)=\operatorname{Var}(X)+\operatorname{Var}(Y)+2\operatorname{Cov}(X,Y)\).
16. Khi hàm khả vi và độ bất định đầu vào đủ nhỏ để tuyến tính hóa quanh giá trị trung bình là xấp xỉ hợp lý.
17. Sai số hệ thống có thể giữ nguyên hướng lệch ở mọi lần đo; lấy trung bình chỉ giảm một phần biến thiên ngẫu nhiên.
18. MCAR không phụ thuộc dữ liệu; MAR độc lập với giá trị thiếu sau khi điều kiện hóa trên dữ liệu quan sát; MNAR còn phụ thuộc giá trị chưa quan sát.
19. Vì độ nhạy lớn có thể khuếch đại nhiễu đầu vào hoặc làm kết quả thay đổi đáng kể khi giả định thay đổi.
20. Đại lượng và đơn vị, cỡ mẫu, thiết kế thu thập, ước lượng điểm, khoảng hoặc sai số chuẩn, phương pháp, giả định và giới hạn.

## Kết luận

Ước lượng dùng dữ liệu mẫu để suy ra tham số chưa biết, nhưng mọi ước lượng đều cần được đặt trong bối cảnh độ bất định. Độ chệch, phương sai và MSE mô tả các khía cạnh khác nhau của chất lượng bộ ước lượng; sai số chuẩn mô tả biến thiên của thống kê qua các mẫu. Khoảng tin cậy, khoảng dự đoán, bootstrap và khoảng credible Bayes trả lời những câu hỏi khác nhau và cần được diễn giải theo đúng khuôn khổ của chúng. Khi kết quả được tính từ nhiều phép đo, hiệp phương sai và độ nhạy của hàm biến đổi quyết định cách truyền độ bất định; phương pháp delta hoặc Monte Carlo có thể hỗ trợ việc này. Một phân tích đáng tin cậy phải xem xét thiết kế lấy mẫu, sai số đo, dữ liệu thiếu, giả định mô hình và điều kiện số, rồi báo cáo cả ước lượng lẫn giới hạn của kết luận.
