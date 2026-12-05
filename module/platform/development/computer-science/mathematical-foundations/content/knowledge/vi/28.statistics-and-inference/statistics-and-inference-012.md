# Bootstrap, lấy mẫu lại và đánh giá độ bất định

Bootstrap là phương pháp thống kê dùng chính mẫu dữ liệu đang có để mô phỏng nhiều mẫu mới, bằng cách **lấy mẫu có hoàn lại**. Từ mỗi mẫu mô phỏng, ta tính lại đại lượng quan tâm như trung bình, trung vị, tỷ lệ, hệ số hồi quy hoặc độ chính xác của mô hình. Phân phối của các kết quả đó xấp xỉ phân phối lấy mẫu của ước lượng, qua đó giúp đánh giá sai số chuẩn, độ chệch và khoảng tin cậy.

Ý tưởng quan trọng là xem phân phối thực nghiệm của mẫu như một xấp xỉ cho phân phối của tổng thể. Mỗi mẫu bootstrap có cùng kích thước với mẫu ban đầu, nhưng một quan sát có thể xuất hiện nhiều lần và một quan sát khác có thể không xuất hiện. Sự thay đổi giữa các mẫu tạo ra thông tin về mức độ nhạy của thống kê đối với việc lấy mẫu.

Trong module COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS, bootstrap kết nối xác suất, phân phối lấy mẫu, ước lượng và suy luận thống kê. Bài học trình bày thuật toán bootstrap, cách ước lượng độ bất định, các loại khoảng tin cậy, biến thể phù hợp với thiết kế dữ liệu, ví dụ tính toán và những giới hạn cần cân nhắc khi diễn giải kết quả.

## 1. Vì sao cần lấy mẫu lại?

Giả sử tổng thể có phân phối chưa biết \(F\), và ta quan sát mẫu:

\[
X_1,X_2,\ldots,X_n
\]

Từ mẫu, ta tính một thống kê:

\[
\widehat\theta=T(X_1,\ldots,X_n)
\]

để ước lượng tham số hoặc đặc trưng \(\theta\) của tổng thể. Vì mẫu chỉ chứa một phần dữ liệu, nếu lấy một mẫu khác từ cùng tổng thể, giá trị \(\widehat\theta\) thường thay đổi.

Sự biến thiên đó được gọi là **độ bất định do lấy mẫu** (sampling uncertainty). Trong suy luận thống kê, ta thường muốn biết:

- Ước lượng có thay đổi nhiều giữa các mẫu hay không?
- Sai số chuẩn của ước lượng là bao nhiêu?
- Ước lượng có xu hướng cao hoặc thấp hơn tham số thật không?
- Khoảng giá trị nào có thể chứa tham số tổng thể với mức tin cậy đã chọn?

Nếu biết chính xác phân phối tổng thể và các điều kiện toán học thích hợp, ta có thể suy ra phân phối lấy mẫu bằng công thức. Nhưng với trung vị, phân vị, hệ số hồi quy phức tạp hoặc một chỉ số hiệu năng nhiều bước, việc suy ra công thức có thể khó. Bootstrap cung cấp cách xấp xỉ bằng tính toán.

## 2. Ý tưởng nền tảng: phân phối thực nghiệm

Từ mẫu \(X_1,\ldots,X_n\), ta xây dựng **phân phối thực nghiệm**:

\[
\widehat F_n(x)
=
\frac1n\sum_{i=1}^{n}\mathbf 1_{\{X_i\le x\}}
\]

Mỗi quan sát trong mẫu nhận xác suất khối lượng \(1/n\). Nếu một giá trị xuất hiện nhiều lần, tổng xác suất tại giá trị đó tương ứng với số lần xuất hiện chia cho \(n\).

Bootstrap phi tham số xem \(\widehat F_n\) là xấp xỉ của phân phối tổng thể \(F\). Ta lấy ngẫu nhiên \(n\) quan sát từ \(\widehat F_n\), có hoàn lại, để tạo một mẫu bootstrap:

\[
X_1^*,X_2^*,\ldots,X_n^*
\]

Dấu sao biểu thị dữ liệu lấy mẫu lại. Mỗi \(X_i^*\) được chọn độc lập từ các giá trị quan sát ban đầu, mỗi vị trí có xác suất \(1/n\) cho từng chỉ số quan sát.

Mẫu bootstrap có thể chứa:

- Một quan sát ban đầu được chọn nhiều lần.
- Một số quan sát ban đầu không được chọn.
- Các giá trị trùng nhau, kể cả khi mẫu ban đầu không có giá trị trùng.

Từ mẫu này, ta tính:

\[
\widehat\theta^*
=
T(X_1^*,\ldots,X_n^*)
\]

Lặp lại quá trình nhiều lần tạo ra các giá trị:

\[
\widehat\theta_1^*,
\widehat\theta_2^*,\ldots,
\widehat\theta_B^*
\]

Phân phối thực nghiệm của \(B\) giá trị này được dùng để xấp xỉ phân phối lấy mẫu của \(\widehat\theta\).

## 3. Thuật toán bootstrap phi tham số

### 3.1. Các bước thực hiện

Cho mẫu dữ liệu ban đầu có kích thước \(n\), và thống kê cần đánh giá \(T\).

1. Tính thống kê trên mẫu gốc:
   \[
   \widehat\theta=T(X_1,\ldots,X_n)
   \]
2. Chọn số lần lặp bootstrap \(B\).
3. Với mỗi lần lặp \(b=1,\ldots,B\):
   - Lấy ngẫu nhiên \(n\) chỉ số từ \(\{1,\ldots,n\}\), có hoàn lại.
   - Tạo mẫu bootstrap từ các quan sát theo chỉ số đã chọn.
   - Tính \(\widehat\theta_b^*=T(X_{b,1}^*,\ldots,X_{b,n}^*)\).
4. Dùng tập giá trị \(\widehat\theta_1^*,\ldots,\widehat\theta_B^*\) để ước lượng độ chệch, sai số chuẩn và các phân vị.
5. Báo cáo kết quả cùng giả thiết lấy mẫu và cách tạo mẫu bootstrap.

### 3.2. Giả mã

~~~text
bootstrap(data, statistic, B):
    n = length(data)
    theta_hat = statistic(data)
    estimates = []

    for b in 1..B:
        sample_star = sample_with_replacement(data, size=n)
        theta_star = statistic(sample_star)
        estimates.append(theta_star)

    return theta_hat, estimates
~~~

Mỗi lần lặp phải lấy mẫu có hoàn lại. Nếu lấy mẫu không hoàn lại, ta đang mô phỏng một thiết kế lấy mẫu khác và không còn thực hiện bootstrap thông thường.

### 3.3. Số lần lặp \(B\)

\(B\) là số mẫu bootstrap được tạo ra. Tăng \(B\) làm giảm sai số Monte Carlo do mô phỏng hữu hạn, nhưng không bổ sung quan sát mới cho mẫu gốc và không khắc phục được mẫu không đại diện.

- Vài trăm lần lặp có thể đủ để xem nhanh hình dạng phân phối.
- Vài nghìn lần lặp thường là điểm khởi đầu thực tế cho sai số chuẩn và khoảng tin cậy.
- Với khoảng tin cậy đuôi sâu hoặc yêu cầu độ ổn định cao, có thể cần nhiều lần lặp hơn và nên kiểm tra độ ổn định của các phân vị.

Không có một giá trị \(B\) phù hợp cho mọi bài toán. Nên tăng \(B\) cho đến khi kết quả chính cần báo cáo thay đổi rất ít giữa các lần chạy độc lập.

## 4. Dùng bootstrap để ước lượng sai số chuẩn và độ chệch

### 4.1. Sai số chuẩn bootstrap

Từ các ước lượng bootstrap, tính trung bình:

\[
\overline{\theta^*}
=
\frac1B\sum_{b=1}^{B}\widehat\theta_b^*
\]

Sai số chuẩn bootstrap được ước lượng bằng độ lệch chuẩn mẫu của các giá trị bootstrap:

\[
\boxed{
\widehat{SE}_{boot}
=
\sqrt{
\frac1{B-1}
\sum_{b=1}^{B}
(\widehat\theta_b^*-\overline{\theta^*})^2
}
}
\]

Đại lượng này ước lượng độ phân tán của thống kê khi lấy mẫu lặp lại từ tổng thể, thông qua phân phối thực nghiệm.

Sai số chuẩn không phải sai số tuyệt đối của một quan sát cụ thể. Nó đo mức biến thiên điển hình của ước lượng giữa các mẫu có cùng thiết kế và kích thước.

### 4.2. Độ chệch bootstrap

Độ chệch của một ước lượng là:

\[
\operatorname{Bias}(\widehat\theta)
=
\mathbb E[\widehat\theta]-\theta
\]

Vì \(\theta\) chưa biết, ta không thể tính trực tiếp độ chệch thật. Bootstrap ước lượng nó bằng:

\[
\boxed{
\widehat{\operatorname{Bias}}_{boot}
=
\overline{\theta^*}-\widehat\theta
}
\]

Nếu giá trị này dương, phân phối bootstrap có trung bình cao hơn ước lượng trên mẫu gốc; nếu âm, trung bình bootstrap thấp hơn. Đây là ước lượng độ chệch theo phân phối thực nghiệm, không phải bảo đảm rằng độ chệch thật đã được loại bỏ.

Một hiệu chỉnh đơn giản đôi khi được dùng:

\[
\widehat\theta_{corrected}
=
\widehat\theta-
\widehat{\operatorname{Bias}}_{boot}
\]

Hiệu chỉnh này có thể hữu ích khi xấp xỉ bootstrap tốt và độ chệch được ước lượng ổn định. Tuy nhiên, hiệu chỉnh không phải lúc nào cũng làm giảm sai số tổng thể; nên đánh giá bằng lý thuyết, mô phỏng hoặc dữ liệu kiểm chứng.

### 4.3. Ví dụ với trung bình mẫu

Xét mẫu:

\[
(2,3,3,4,8)
\]

Trung bình mẫu:

\[
\widehat\theta
=
\frac{2+3+3+4+8}{5}=4
\]

Một mẫu bootstrap có thể là:

\[
(2,3,3,8,8)
\]

và trung bình bootstrap tương ứng:

\[
\widehat\theta_1^*
=
\frac{2+3+3+8+8}{5}=4.8
\]

Một mẫu khác có thể là:

\[
(2,2,3,4,4)
\]

với trung bình:

\[
\widehat\theta_2^*=3
\]

Hai mẫu này minh họa rằng thống kê thay đổi theo cách các quan sát được chọn lại. Khi tạo hàng nghìn mẫu, độ phân tán của các trung bình bootstrap xấp xỉ sai số chuẩn của trung bình mẫu.

## 5. Khoảng tin cậy bootstrap

Khoảng tin cậy biểu diễn mức bất định về tham số tổng thể. Với mức tin cậy \(1-\alpha\), một thủ tục xây dựng khoảng tin cậy có mục tiêu bao phủ tham số thật trong tỷ lệ \(1-\alpha\) của các mẫu lặp lại, khi các giả thiết của thủ tục được thỏa mãn.

Bootstrap cung cấp một số cách xây dựng khoảng tin cậy. Các phương pháp khác nhau về cách sử dụng phân phối bootstrap và có thể cho kết quả khác nhau trong mẫu nhỏ hoặc phân phối lệch.

### 5.1. Khoảng tin cậy chuẩn (normal interval)

Nếu phân phối lấy mẫu của ước lượng gần chuẩn, ta có thể dùng:

\[
\boxed{
\widehat\theta
\pm
z_{1-\alpha/2}\widehat{SE}_{boot}
}
\]

Trong đó \(z_{1-\alpha/2}\) là phân vị của phân phối chuẩn tắc. Với mức tin cậy 95%, \(z_{0.975}\) xấp xỉ 1.96.

Phương pháp này đơn giản, nhưng có thể không phù hợp nếu phân phối bootstrap lệch, có đuôi nặng hoặc thống kê nằm gần biên miền giá trị.

### 5.2. Khoảng percentile

Gọi \(q_p^*\) là phân vị mức \(p\) của các giá trị bootstrap. Khoảng percentile mức \(1-\alpha\) là:

\[
\boxed{
[q_{\alpha/2}^*,q_{1-\alpha/2}^*]
}
\]

Ví dụ, khoảng percentile 95% dùng phân vị 2.5% và 97.5%.

Ưu điểm là khoảng giữ được hình dạng và độ lệch của phân phối bootstrap, đồng thời không cần giả định phân phối chuẩn. Tuy nhiên, phương pháp này có thể có sai lệch bao phủ trong mẫu nhỏ, đặc biệt khi phân phối của thống kê thay đổi theo tham số hoặc bị lệch mạnh.

### 5.3. Khoảng basic bootstrap

Khoảng basic (còn gọi là reverse percentile) phản chiếu các phân vị bootstrap quanh ước lượng gốc:

\[
\boxed{
[2\widehat\theta-q_{1-\alpha/2}^*,
\ 2\widehat\theta-q_{\alpha/2}^*]
}
\]

Ý tưởng là xem sai lệch bootstrap \(\widehat\theta^*-\widehat\theta\) như xấp xỉ sai lệch lấy mẫu thật, rồi đảo dấu để xây dựng khoảng cho \(\theta\).

Khoảng basic có thể khác đáng kể khoảng percentile khi phân phối bootstrap bất đối xứng.

### 5.4. Khoảng studentized bootstrap

Nếu có thể ước lượng sai số chuẩn cho từng mẫu bootstrap, ta xây dựng thống kê studentized:

\[
T_b^*
=
\frac{\widehat\theta_b^*-\widehat\theta}
{\widehat{SE}_b^*}
\]

Trong đó \(\widehat{SE}_b^*\) là sai số chuẩn ước lượng từ mẫu bootstrap thứ \(b\), thường bằng một phép bootstrap lồng nhau hoặc một công thức sai số chuẩn phù hợp.

Gọi \(t_{\alpha/2}^*,t_{1-\alpha/2}^*\) là các phân vị của \(T_b^*\). Khoảng tin cậy là:

\[
\boxed{
[
\widehat\theta-t_{1-\alpha/2}^*\widehat{SE},
\ \widehat\theta-t_{\alpha/2}^*\widehat{SE}
]
}
\]

với \(\widehat{SE}\) là sai số chuẩn của ước lượng gốc.

Studentization điều chỉnh theo độ biến thiên của thống kê ở từng mẫu, đôi khi cải thiện độ bao phủ. Đổi lại, phương pháp tốn tính toán hơn và có thể không ổn định nếu các sai số chuẩn bootstrap gần 0 hoặc không xác định.

### 5.5. Khoảng BCa

BCa là viết tắt của *bias-corrected and accelerated*, tức khoảng đã hiệu chỉnh độ chệch và gia tốc. Phương pháp điều chỉnh các mức phân vị bootstrap để xử lý độ chệch và sự thay đổi độ phân tán của thống kê theo tham số.

Trước tiên, tính hệ số hiệu chỉnh độ chệch:

\[
z_0=
\Phi^{-1}
\left(
\frac{
\#\{\widehat\theta_b^*<\widehat\theta\}
}{B}
\right)
\]

Trong đó \(\Phi\) là hàm phân phối chuẩn tắc. Khi có nhiều giá trị bằng nhau, cần dùng quy ước xử lý ties nhất quán, chẳng hạn thứ hạng giữa.

Tiếp theo, dùng jackknife để tính gia tốc. Gọi \(\widehat\theta_{(i)}\) là thống kê tính trên mẫu sau khi bỏ quan sát thứ \(i\), và:

\[
\overline{\theta}_{(.)}
=
\frac1n\sum_{i=1}^{n}\widehat\theta_{(i)}
\]

Khi mẫu jackknife không suy biến, hệ số gia tốc là:

\[
\boxed{
a=
\frac{
\sum_{i=1}^{n}
(\overline{\theta}_{(.)}-\widehat\theta_{(i)})^3
}{
6\left[
\sum_{i=1}^{n}
(\overline{\theta}_{(.)}-\widehat\theta_{(i)})^2
\right]^{3/2}
}
}
\]

Với phân vị chuẩn \(z_\alpha=\Phi^{-1}(\alpha)\), mức phân vị được điều chỉnh thành:

\[
\boxed{
\widetilde\alpha=
\Phi\left(
z_0+
\frac{z_0+z_\alpha}
{1-a(z_0+z_\alpha)}
\right)
}
\]

Khoảng BCa lấy hai phân vị bootstrap tương ứng với các mức đã điều chỉnh \(\widetilde\alpha_{low}\) và \(\widetilde\alpha_{high}\).

BCa thường có độ bao phủ tốt hơn khoảng percentile trong nhiều tình huống trơn, nhưng cần tính jackknife và có thể không ổn định khi thống kê không trơn, mẫu quá nhỏ hoặc mẫu jackknife suy biến.

## 6. So sánh các khoảng tin cậy bootstrap

| Phương pháp | Cách xây dựng | Điểm cần cân nhắc |
|---|---|---|
| Normal | Ước lượng gốc ± phân vị chuẩn × SE bootstrap | Đơn giản, nhạy với giả định gần chuẩn |
| Percentile | Lấy hai phân vị của các thống kê bootstrap | Dễ tính, phản ánh độ lệch, có thể sai lệch bao phủ |
| Basic | Phản chiếu các phân vị bootstrap quanh ước lượng gốc | Có thể cho biên khác percentile khi phân phối lệch |
| Studentized | Dùng phân phối của sai lệch đã chia SE | Linh hoạt, tốn tính toán và cần SE ổn định |
| BCa | Điều chỉnh phân vị bằng độ chệch và gia tốc | Thường chính xác hơn trong trường hợp trơn, tính toán phức tạp |

Không có phương pháp nào luôn tốt nhất. Lựa chọn phụ thuộc vào thống kê cần ước lượng, kích thước mẫu, hình dạng phân phối và giả thiết lấy mẫu.

## 7. Ví dụ: khoảng tin cậy bootstrap cho tỷ lệ

Giả sử một mẫu gồm \(n=10\) quan sát Bernoulli, trong đó có 7 lần thành công và 3 lần thất bại. Tỷ lệ mẫu:

\[
\widehat p=\frac7{10}=0.7
\]

Trong bootstrap phi tham số, mỗi lần lấy lại 10 quan sát từ 10 kết quả ban đầu. Vì mẫu gốc có 7 giá trị 1 và 3 giá trị 0, số lần thành công \(K^*\) trong mẫu bootstrap thỏa:

\[
K^*\sim\operatorname{Binomial}(10,0.7)
\]

Tỷ lệ bootstrap:

\[
\widehat p^*=\frac{K^*}{10}
\]

Kỳ vọng có điều kiện theo mẫu gốc:

\[
\mathbb E_*[\widehat p^*]=0.7
\]

Phương sai bootstrap có điều kiện:

\[
\operatorname{Var}_*(\widehat p^*)
=
\frac{0.7(1-0.7)}{10}
=0.021
\]

Do đó sai số chuẩn bootstrap lý thuyết trong ví dụ này là:

\[
SE_{boot}=\sqrt{0.021}\approx0.145
\]

Trong thực hành, ta có thể mô phỏng \(B\) mẫu bootstrap, tính tỷ lệ từng mẫu rồi lấy phân vị 2.5% và 97.5% để tạo khoảng percentile 95%.

Ví dụ này cũng cho thấy bootstrap có điều kiện trên mẫu gốc: nó mô phỏng lại từ tỷ lệ thực nghiệm 0.7. Nó không biết tỷ lệ tổng thể thật và không tự tạo ra thông tin ngoài 10 quan sát ban đầu.

## 8. Bootstrap theo thiết kế dữ liệu

Bootstrap thông thường giả định các quan sát là mẫu độc lập, cùng phân phối. Nếu dữ liệu có cấu trúc, phải lấy mẫu lại đúng đơn vị và giữ lại cấu trúc quan trọng.

### 8.1. Bootstrap cặp cho dữ liệu ghép đôi

Giả sử mỗi đơn vị có hai phép đo \(X_i,Y_i\), chẳng hạn trước và sau can thiệp. Ta quan tâm đến trung bình chênh lệch:

\[
D_i=Y_i-X_i
\]

Đơn vị lấy mẫu là cặp \((X_i,Y_i)\). Ta phải lấy lại toàn bộ cặp:

\[
(X_1,Y_1),\ldots,(X_n,Y_n)
\]

Nếu lấy riêng cột \(X\) và cột \(Y\), mối liên hệ trong từng cặp bị phá vỡ, khiến sai số chuẩn của chênh lệch có thể bị ước lượng sai.

Một cách tương đương trong bài toán chênh lệch là lấy mẫu có hoàn lại từ các chênh lệch \(D_1,\ldots,D_n\).

### 8.2. Bootstrap hai mẫu độc lập

Nếu có hai nhóm độc lập với kích thước \(n_1,n_2\), hãy lấy mẫu lại riêng trong từng nhóm, giữ nguyên kích thước nhóm:

- Lấy \(n_1\) quan sát có hoàn lại từ nhóm 1.
- Lấy \(n_2\) quan sát có hoàn lại từ nhóm 2.
- Tính lại chênh lệch thống kê giữa hai nhóm.

Không gộp hai nhóm rồi lấy mẫu lại nếu mục tiêu là giữ nguyên hai phân phối nhóm riêng biệt.

### 8.3. Bootstrap phân tầng

Nếu tổng thể gồm các tầng khác nhau, chẳng hạn vùng địa lý hoặc nhóm người dùng, ta lấy mẫu lại trong từng tầng. Kích thước mẫu của mỗi tầng thường được giữ bằng kích thước quan sát ban đầu, hoặc được điều chỉnh theo đúng thiết kế lấy mẫu.

Phương pháp này bảo toàn cấu trúc phân tầng và tránh làm một tầng biến mất ngẫu nhiên trong mẫu bootstrap.

### 8.4. Bootstrap cụm

Nếu các quan sát nằm trong cụm, chẳng hạn nhiều lượt giao dịch thuộc cùng khách hàng hoặc nhiều bệnh nhân thuộc cùng bệnh viện, các quan sát trong một cụm có thể phụ thuộc.

Khi đó, đơn vị lấy mẫu nên là cụm:

1. Lấy có hoàn lại các cụm.
2. Đưa toàn bộ quan sát của cụm được chọn vào mẫu bootstrap.
3. Tính lại thống kê trên dữ liệu đã lấy mẫu.

Lấy từng dòng độc lập trong khi bỏ qua cấu trúc cụm thường đánh giá thấp độ bất định.

### 8.5. Bootstrap chuỗi thời gian

Dữ liệu chuỗi thời gian thường có tự tương quan. Lấy từng thời điểm độc lập sẽ phá vỡ cấu trúc phụ thuộc theo thời gian.

Một phương pháp là **moving block bootstrap**:

1. Chọn độ dài khối \(L\).
2. Tạo các khối gồm \(L\) quan sát liên tiếp.
3. Lấy có hoàn lại các khối.
4. Ghép các khối để tạo chuỗi bootstrap có độ dài phù hợp.
5. Tính lại thống kê trên chuỗi mới.

Độ dài khối cần đủ lớn để giữ lại phần phụ thuộc quan trọng, nhưng không quá lớn khiến số khối độc lập hiệu dụng quá ít. Có các biến thể như circular block bootstrap và stationary bootstrap.

### 8.6. Bootstrap hồi quy

Trong hồi quy, một cách thường dùng là bootstrap cặp:

- Lấy lại các cặp \((X_i,Y_i)\).
- Khớp lại mô hình.
- Lưu hệ số hoặc chỉ số cần đánh giá.

Nếu thiết kế coi các giá trị \(X_i\) là cố định và sai số độc lập, đồng phương sai, có thể dùng residual bootstrap:

1. Khớp mô hình và tính giá trị dự đoán \(\widehat Y_i\).
2. Tính phần dư \(e_i=Y_i-\widehat Y_i\), thường cần điều chỉnh tâm.
3. Lấy mẫu lại phần dư.
4. Tạo \(Y_i^*=\widehat Y_i+e_i^*\).
5. Khớp lại mô hình với dữ liệu bootstrap.

Residual bootstrap dựa trên giả định về cấu trúc sai số. Nếu phương sai thay đổi theo \(X\), cần phương pháp phù hợp hơn, chẳng hạn wild bootstrap.

## 9. Bootstrap tham số

Bootstrap phi tham số lấy mẫu trực tiếp từ phân phối thực nghiệm. **Bootstrap tham số** giả định dữ liệu đến từ một họ phân phối \(F_\theta\), ước lượng tham số \(\widehat\theta\), rồi mô phỏng dữ liệu mới từ mô hình đã khớp.

Quy trình:

1. Chọn mô hình xác suất \(F_\theta\).
2. Ước lượng tham số \(\widehat\theta\) từ dữ liệu.
3. Sinh mẫu bootstrap kích thước \(n\) từ \(F_{\widehat\theta}\).
4. Tính lại thống kê hoặc khớp lại mô hình trên mẫu bootstrap.
5. Lặp lại \(B\) lần để có phân phối bootstrap tham số.

Ưu điểm là có thể mô phỏng những giá trị chưa xuất hiện trong mẫu và tận dụng cấu trúc mô hình. Nhược điểm là kết quả phụ thuộc vào giả định phân phối. Nếu mô hình sai, phân phối bootstrap có thể phản ánh sai độ bất định.

Ví dụ, nếu thời gian chờ được mô hình hóa bằng phân phối mũ, bootstrap tham số sẽ sinh thời gian chờ mới từ phân phối mũ với rate đã ước lượng. Nếu dữ liệu thực có đuôi nặng hoặc rate thay đổi theo thời gian, mô hình mũ có thể không phù hợp.

## 10. Bootstrap và kiểm định giả thuyết

Bootstrap chủ yếu được dùng để xấp xỉ phân phối lấy mẫu của một thống kê dưới phân phối thực nghiệm. Có thể dùng nó để xây dựng sai số chuẩn, khoảng tin cậy hoặc kiểm tra độ ổn định của kết quả.

Khi thực hiện kiểm định giả thuyết, cần phân biệt:

- **Bootstrap dưới mô hình ước lượng:** lấy mẫu lại từ phân phối thực nghiệm hoặc mô hình khớp, thường xấp xỉ phân phối lấy mẫu quanh tham số ước lượng.
- **Bootstrap dưới giả thuyết không:** dữ liệu được tạo hoặc biến đổi theo cách thỏa mãn giả thuyết \(H_0\), để xấp xỉ phân phối thống kê kiểm định khi \(H_0\) đúng.
- **Permutation test:** hoán đổi nhãn hoặc phân bổ quan sát theo một cơ chế hoán đổi hợp lệ dưới \(H_0\), tạo phân phối tham chiếu của thống kê kiểm định.

Permutation test không giống bootstrap. Bootstrap lấy mẫu có hoàn lại để xấp xỉ biến thiên lấy mẫu; permutation thường giữ nguyên các quan sát và thay đổi nhãn theo giả thiết trao đổi được. Không nên dùng phân phối bootstrap thông thường làm phân phối không của kiểm định nếu chưa chứng minh cách lấy mẫu lại phù hợp với \(H_0\).

## 11. Bootstrap trong đánh giá mô hình và thuật toán

Bootstrap cũng có thể đánh giá độ biến thiên của chỉ số hiệu năng, chẳng hạn accuracy, precision, recall, AUC hoặc sai số dự báo.

Một quy trình cơ bản:

1. Có tập kiểm tra gồm các cặp dự đoán và nhãn thật.
2. Lấy mẫu lại các cặp này có hoàn lại.
3. Tính lại chỉ số hiệu năng trên mỗi mẫu.
4. Dùng phân phối các chỉ số để ước lượng sai số chuẩn hoặc khoảng tin cậy.

Nếu các quan sát thuộc cùng người dùng, phiên truy cập hoặc thiết bị, nên lấy mẫu lại theo đơn vị độc lập thích hợp (ví dụ theo người dùng) thay vì theo từng dòng.

Nếu dữ liệu được chia thành tập huấn luyện và kiểm tra, cần xác định mục tiêu đánh giá:

- Bootstrap trên tập kiểm tra cố định chủ yếu đo biến thiên do tập kiểm tra hữu hạn.
- Bootstrap toàn bộ quy trình huấn luyện có thể đo thêm biến thiên do chọn dữ liệu huấn luyện, nhưng phải thiết kế lại từng lần lặp.
- Không được để cùng một đơn vị xuất hiện đồng thời ở tập huấn luyện và kiểm tra nếu điều đó tạo rò rỉ dữ liệu.

## 12. Đánh giá chất lượng của kết quả bootstrap

### 12.1. Kiểm tra hình dạng phân phối bootstrap

Vẽ histogram hoặc mật độ của \(\widehat\theta_b^*\) để xem:

- Phân phối có đối xứng không?
- Có nhiều giá trị ngoại lệ không?
- Có bị giới hạn bởi biên tự nhiên không?
- Có nhiều giá trị trùng do thống kê rời rạc không?
- Có một số mẫu bootstrap làm thống kê không xác định không?

Hình dạng này giúp chọn cách xây dựng khoảng tin cậy và phát hiện vấn đề của thống kê.

### 12.2. Kiểm tra độ ổn định theo \(B\)

Chạy bootstrap với các số lần lặp tăng dần, chẳng hạn \(B\), \(2B\), \(5B\). So sánh:

- Sai số chuẩn bootstrap.
- Hai đầu mút khoảng tin cậy.
- Ước lượng độ chệch.
- Các phân vị quan trọng.

Nếu các kết quả thay đổi nhiều khi tăng \(B\), sai số Monte Carlo có thể vẫn đáng kể. Tuy nhiên, nếu kết quả ổn định theo \(B\), điều đó chỉ cho thấy mô phỏng đã đủ ổn định; chưa chứng minh mô hình lấy mẫu lại phù hợp.

### 12.3. Sai số Monte Carlo của phân vị

Bootstrap dùng một số hữu hạn \(B\) lần lặp để ước lượng phân vị. Với phân vị mức \(q\), số lần quan sát bootstrap nằm dưới phân vị đó có thể xem gần đúng như biến nhị thức với tham số \(q\). Sai số chuẩn của tỷ lệ này xấp xỉ:

\[
\sqrt{\frac{q(1-q)}{B}}
\]

Đây là sai số trong việc mô phỏng phân vị, không phải sai số lấy mẫu của ước lượng gốc. Sai số của giá trị phân vị còn phụ thuộc mật độ phân phối tại điểm phân vị: mật độ càng thấp, một thay đổi nhỏ về xác suất có thể tạo ra thay đổi lớn về giá trị phân vị.

## 13. Những giới hạn quan trọng

Bootstrap không phải phép thay thế mọi phương pháp suy luận. Kết quả tốt khi phân phối thực nghiệm mô tả đủ tốt đặc tính của tổng thể và cách lấy mẫu lại phản ánh đúng thiết kế dữ liệu.

Một số tình huống cần thận trọng:

- **Mẫu quá nhỏ:** phân phối thực nghiệm chỉ chứa ít giá trị, nên các mẫu bootstrap không thể thể hiện phần lớn biến thiên chưa quan sát.
- **Mẫu không đại diện:** lấy mẫu lại nhiều lần từ một mẫu lệch vẫn tạo ra các mẫu lệch.
- **Dữ liệu phụ thuộc:** bootstrap từng dòng độc lập có thể phá vỡ cấu trúc cụm, cặp hoặc chuỗi thời gian.
- **Thống kê không trơn:** cực đại, cực tiểu, một số phân vị ở biên và các thống kê chọn mô hình có thể làm bootstrap thông thường không nhất quán hoặc cho xấp xỉ kém.
- **Tham số ở biên:** ví dụ tỷ lệ quan sát bằng 0 hoặc 1 làm phân phối bootstrap Bernoulli suy biến, không phản ánh đúng bất định của tỷ lệ tổng thể.
- **Đuôi nặng hoặc mômen không hữu hạn:** bootstrap có thể đánh giá không ổn định nếu mẫu không đại diện được phần đuôi.
- **Dữ liệu hiếm:** nếu một loại sự kiện không xuất hiện trong mẫu, bootstrap phi tham số không thể tự sinh ra loại sự kiện đó.
- **Mô hình tham số sai:** bootstrap tham số có thể cho khoảng tin cậy hẹp nhưng sai vì mô hình sinh dữ liệu không phù hợp.

Bootstrap đánh giá biến thiên theo mẫu đã quan sát. Nó không tự sửa sai lệch chọn mẫu, nhiễu đo lường, dữ liệu thiếu có hệ thống hoặc sai đặc tả mô hình.

## 14. Bootstrap và các phương pháp gần giống

| Phương pháp | Cách tạo dữ liệu lặp | Mục đích điển hình |
|---|---|---|
| Bootstrap phi tham số | Lấy có hoàn lại từ mẫu quan sát | Xấp xỉ phân phối lấy mẫu |
| Bootstrap tham số | Mô phỏng từ mô hình đã khớp | Đánh giá bất định theo mô hình |
| Jackknife | Bỏ lần lượt một quan sát hoặc một đơn vị | Ước lượng độ chệch, sai số chuẩn, gia tốc BCa |
| Permutation test | Hoán đổi nhãn hoặc đơn vị theo \(H_0\) | Tạo phân phối tham chiếu cho kiểm định |
| Cross-validation | Chia dữ liệu thành các phần huấn luyện/đánh giá | Đánh giá khả năng dự báo ngoài mẫu |

Các phương pháp có thể bổ sung cho nhau. Chúng không thể thay thế nhau nếu mục tiêu và giả thiết khác nhau.

## 15. Quy trình thực hành bootstrap

Khi áp dụng bootstrap vào một bài toán, có thể đi theo trình tự:

1. **Xác định mục tiêu:** cần sai số chuẩn, độ chệch, khoảng tin cậy hay độ ổn định của chỉ số?
2. **Xác định đơn vị lấy mẫu:** từng quan sát, cặp, cụm, tầng hay khối thời gian?
3. **Kiểm tra thiết kế:** quan sát có độc lập và cùng phân phối không? Có cấu trúc phụ thuộc nào cần bảo toàn?
4. **Chọn loại bootstrap:** phi tham số, tham số, paired, stratified, cluster, block hoặc residual.
5. **Tính thống kê gốc:** lưu \(\widehat\theta\) trên dữ liệu ban đầu.
6. **Chọn số lần lặp \(B\):** đủ lớn cho độ chính xác Monte Carlo mong muốn.
7. **Tạo các mẫu lặp:** lấy mẫu lại đúng đơn vị, đúng kích thước và đúng cơ chế.
8. **Tính lại thống kê:** lưu \(\widehat\theta_b^*\) cho mỗi lần lặp.
9. **Đánh giá độ bất định:** tính sai số chuẩn, độ chệch và khoảng tin cậy thích hợp.
10. **Kiểm tra độ ổn định:** tăng \(B\), xem phân vị và sai số chuẩn có ổn định không.
11. **Kiểm tra giả thiết:** đánh giá mẫu nhỏ, ngoại lệ, phụ thuộc và biên tham số.
12. **Báo cáo:** nêu loại bootstrap, đơn vị lấy mẫu, \(B\), phương pháp khoảng tin cậy và giới hạn.

### 15.1. Mẫu báo cáo kết quả

Một báo cáo có thể ghi:

| Thành phần | Nội dung cần nêu |
|---|---|
| Thống kê | Trung bình, trung vị, tỷ lệ, hệ số hoặc chỉ số |
| Ước lượng gốc | Giá trị tính trên mẫu ban đầu |
| Phương pháp | Bootstrap phi tham số, tham số hoặc biến thể theo thiết kế |
| Số lần lặp | \(B\) |
| Sai số chuẩn | Độ lệch chuẩn của các thống kê bootstrap |
| Khoảng tin cậy | Percentile, basic, studentized, BCa hoặc normal |
| Đơn vị lấy mẫu | Dòng dữ liệu, cặp, cụm, tầng hoặc khối |
| Giới hạn | Kích thước mẫu, phụ thuộc, ngoại lệ, giả định mô hình |

## 16. Những lỗi thường gặp

1. **Lấy mẫu không hoàn lại:** bootstrap thông thường phải lấy mẫu có hoàn lại từ mẫu gốc.
2. **Không giữ kích thước mẫu:** mỗi mẫu bootstrap thông thường có cùng kích thước \(n\) với mẫu ban đầu.
3. **Nhầm số lần lặp với kích thước mẫu:** \(B\) là số mẫu bootstrap, còn \(n\) là số quan sát trong mỗi mẫu.
4. **Coi bootstrap tạo thêm dữ liệu thật:** các mẫu bootstrap chỉ là mô phỏng từ phân phối thực nghiệm.
5. **Dùng sai đơn vị lấy mẫu:** dữ liệu cặp, cụm và chuỗi thời gian cần biến thể giữ cấu trúc.
6. **Diễn giải sai khoảng tin cậy:** khoảng tin cậy 95% không có nghĩa tham số cố định có xác suất 95% nằm trong khoảng đã tính theo cách diễn giải tần suất cổ điển.
7. **Coi sai số chuẩn bootstrap là sai số của từng quan sát:** nó đo biến thiên của thống kê giữa các mẫu.
8. **Chọn khoảng percentile một cách máy móc:** phân phối lệch, biên tham số hoặc mẫu nhỏ có thể cần phương pháp khác.
9. **Bỏ qua mẫu bootstrap suy biến:** thống kê có thể không xác định ở một số mẫu lặp, và cần quy tắc xử lý được nêu rõ.
10. **Tăng \(B\) để chữa mẫu thiếu đại diện:** tăng số lần lặp chỉ giảm sai số mô phỏng, không sửa sai lệch của dữ liệu gốc.
11. **Dùng bootstrap thông thường cho kiểm định dưới \(H_0\):** phải tạo phân phối lấy mẫu phù hợp với giả thuyết không.
12. **Bỏ qua sự thay đổi mô hình:** khi đánh giá quy trình học máy, cần xác định có phải huấn luyện lại mô hình trong mỗi lần bootstrap hay không.

## 17. Bài tập tự kiểm tra

**Bài 1.** Bootstrap phi tham số tạo mẫu mới bằng cách nào?

**Đáp án:** Lấy ngẫu nhiên \(n\) quan sát có hoàn lại từ \(n\) quan sát của mẫu gốc.

**Bài 2.** Nếu thực hiện \(B=2.000\) lần bootstrap, mỗi mẫu có kích thước bao nhiêu?

**Đáp án:** Mỗi mẫu bootstrap có kích thước \(n\), bằng kích thước mẫu ban đầu. \(B\) là số mẫu bootstrap được tạo ra.

**Bài 3.** Công thức ước lượng sai số chuẩn bootstrap là gì?

**Đáp án:**

\[
\widehat{SE}_{boot}
=
\sqrt{
\frac1{B-1}
\sum_{b=1}^{B}
(\widehat\theta_b^*-\overline{\theta^*})^2
}
\]

**Bài 4.** Khoảng percentile 95% sử dụng hai phân vị nào?

**Đáp án:** Phân vị 2.5% và 97.5% của các thống kê bootstrap.

**Bài 5.** Khi dữ liệu trước và sau thuộc cùng một cá thể, nên lấy mẫu lại từng cột riêng hay lấy lại cả cặp?

**Đáp án:** Lấy lại cả cặp để giữ quan hệ ghép đôi.

**Bài 6.** Vì sao không nên lấy mẫu từng thời điểm độc lập trong chuỗi thời gian có tự tương quan?

**Đáp án:** Cách đó phá vỡ phụ thuộc theo thời gian. Nên dùng block bootstrap hoặc phương pháp phù hợp với cấu trúc chuỗi.

**Bài 7.** Tăng \(B\) có khắc phục được mẫu gốc không đại diện không?

**Đáp án:** Không. Tăng \(B\) chỉ giảm sai số Monte Carlo của mô phỏng bootstrap, không tạo thêm thông tin về tổng thể.

**Bài 8.** Bootstrap và permutation test khác nhau ở điểm cốt lõi nào?

**Đáp án:** Bootstrap lấy mẫu có hoàn lại để xấp xỉ biến thiên lấy mẫu; permutation hoán đổi nhãn hoặc đơn vị theo cơ chế hợp lệ dưới giả thuyết không để tạo phân phối kiểm định.

## Kết luận

Bootstrap là phương pháp lấy mẫu lại có hoàn lại từ dữ liệu quan sát để xấp xỉ phân phối lấy mẫu của một thống kê. Từ các mẫu bootstrap, ta có thể ước lượng sai số chuẩn, độ chệch và khoảng tin cậy bằng các phương pháp normal, percentile, basic, studentized hoặc BCa.

Điểm quan trọng nhất là cơ chế lấy mẫu lại phải phản ánh thiết kế dữ liệu. Dữ liệu ghép đôi cần lấy lại theo cặp; dữ liệu phân tầng, cụm và chuỗi thời gian cần giữ cấu trúc tương ứng. Bootstrap phi tham số dựa trên phân phối thực nghiệm, còn bootstrap tham số dựa trên mô hình xác suất đã khớp.

Bootstrap không tạo thêm quan sát tổng thể và không tự sửa mẫu lệch, mẫu nhỏ hoặc giả định sai. Khi báo cáo kết quả, cần nêu rõ đơn vị lấy mẫu, số lần lặp, phương pháp khoảng tin cậy, giả thiết và giới hạn để người đọc đánh giá đúng mức độ bất định.
