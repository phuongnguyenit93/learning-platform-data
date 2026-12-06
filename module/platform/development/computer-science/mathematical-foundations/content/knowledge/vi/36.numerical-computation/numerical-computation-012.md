# Monte Carlo và đánh giá độ bất định của ước lượng

## 1. Ý tưởng của phương pháp Monte Carlo

Phương pháp Monte Carlo dùng lấy mẫu ngẫu nhiên để xấp xỉ một đại lượng khó tính trực tiếp. Thay vì liệt kê mọi trường hợp hoặc tính một tích phân phức tạp, ta tạo nhiều mẫu theo một phân phối đã xác định, tính đại lượng cần quan sát trên từng mẫu rồi lấy trung bình.

Phương pháp này xuất hiện trong nhiều bài toán khoa học máy tính:

- Ước lượng xác suất hệ thống gặp lỗi khi có nhiều điều kiện ngẫu nhiên.
- Xấp xỉ tích phân nhiều chiều trong mô phỏng.
- Đánh giá độ tin cậy của một thuật toán trên các đầu vào ngẫu nhiên.
- Ước lượng giá trị kỳ vọng của chi phí, độ trễ hoặc mức tiêu thụ tài nguyên.
- Mô phỏng hệ thống có nhiều biến đầu vào bất định.

Một kết quả Monte Carlo không chỉ cần một con số ước lượng. Ta còn cần đánh giá mức độ dao động do lấy mẫu và trả lời câu hỏi: nếu lấy một tập mẫu khác, kết quả có thể thay đổi bao nhiêu?

Bài học này trình bày cách xây dựng ước lượng Monte Carlo, tính phương sai và sai số chuẩn, lập khoảng tin cậy, lựa chọn cỡ mẫu và giảm phương sai. Các công cụ này giúp phân biệt độ chính xác của phép tính với độ bất định vốn có của mô hình.

## 2. Ước lượng một kỳ vọng bằng trung bình mẫu

Giả sử \(X\) là biến ngẫu nhiên có phân phối \(P\), và đại lượng cần tính là

\[
\theta=E[g(X)],
\]

trong đó \(g\) là một hàm có kỳ vọng hữu hạn.

Ta sinh \(N\) mẫu độc lập cùng phân phối:

\[
X_1,X_2,\ldots,X_N\sim P.
\]

Với mỗi mẫu, tính \(Y_i=g(X_i)\). Ước lượng Monte Carlo của \(\theta\) là trung bình mẫu:

\[
\boxed{
\hat\theta_N=\frac1N\sum_{i=1}^{N}g(X_i)
=\frac1N\sum_{i=1}^{N}Y_i.
}
\]

Nếu các mẫu được lấy đúng theo \(P\), cùng phân phối và \(E[|g(X)|]\) hữu hạn, thì

\[
E[\hat\theta_N]=\theta.
\]

Vì vậy, ước lượng này không chệch: trung bình của nó qua nhiều lần thí nghiệm lặp lại bằng đại lượng cần ước lượng.

Nếu \(Y=g(X)\) có phương sai hữu hạn \(\sigma^2\) và các mẫu độc lập, ta có

\[
\boxed{
\operatorname{Var}(\hat\theta_N)=\frac{\sigma^2}{N}.
}
\]

Phương sai giảm tỷ lệ nghịch với số mẫu. Độ lệch chuẩn của ước lượng, còn gọi là sai số chuẩn lý thuyết, là

\[
\boxed{
\operatorname{SE}(\hat\theta_N)=\frac{\sigma}{\sqrt N}.
}
\]

Trong thực tế, \(\sigma\) thường chưa biết. Ta dùng phương sai mẫu để ước lượng nó.

## 3. Luật số lớn và định lý giới hạn trung tâm

Hai kết quả xác suất giải thích vì sao Monte Carlo hoạt động và vì sao có thể xây dựng khoảng bất định.

### 3.1. Luật số lớn

Với các biến \(Y_i=g(X_i)\) độc lập cùng phân phối và có kỳ vọng hữu hạn, luật số lớn cho biết

\[
\boxed{
\hat\theta_N\xrightarrow{P}\theta
\quad\text{khi }N\to\infty.
}
\]

Nói cách khác, khi số mẫu tăng, trung bình mẫu tiến gần đến kỳ vọng thật theo xác suất. Đây là cơ sở để dùng trung bình mẫu làm ước lượng.

Luật số lớn không nói rằng mỗi lần tăng số mẫu thì sai số phải giảm đơn điệu. Một mẫu mới có thể làm ước lượng tạm thời xa giá trị thật hơn; điều được bảo đảm là xu hướng hội tụ khi cỡ mẫu tăng.

### 3.2. Định lý giới hạn trung tâm

Nếu \(Y_i\) độc lập cùng phân phối và có phương sai hữu hạn \(\sigma^2>0\), định lý giới hạn trung tâm cho biết

\[
\boxed{
\sqrt N\,
\frac{\hat\theta_N-\theta}{\sigma}
\xrightarrow{d}N(0,1).
}
\]

Với \(N\) đủ lớn, phân phối của sai số ước lượng được xấp xỉ bởi phân phối chuẩn:

\[
\hat\theta_N\approx
N\left(\theta,\frac{\sigma^2}{N}\right).
\]

Kết quả này là cơ sở cho sai số chuẩn và khoảng tin cậy xấp xỉ. Chất lượng xấp xỉ phụ thuộc vào phân phối của \(Y\), cỡ mẫu và mức độ đuôi nặng hoặc bất đối xứng của phân phối.

Luật số lớn nói về hội tụ của ước lượng; định lý giới hạn trung tâm mô tả hình dạng gần đúng của sai số khi cỡ mẫu lớn. Hai kết quả có vai trò khác nhau.

## 4. Ước lượng phương sai và sai số chuẩn từ dữ liệu

Sau khi đã có các giá trị \(Y_1,\ldots,Y_N\), tính trung bình:

\[
\bar Y=\frac1N\sum_{i=1}^{N}Y_i.
\]

Phương sai mẫu không chệch là

\[
\boxed{
s^2=
\frac1{N-1}\sum_{i=1}^{N}(Y_i-\bar Y)^2.
}
\]

Độ lệch chuẩn mẫu \(s=\sqrt{s^2}\) ước lượng độ phân tán của một quan sát \(Y_i\). Sai số chuẩn ước lượng của trung bình mẫu là

\[
\boxed{
\widehat{\operatorname{SE}}(\bar Y)
=\frac{s}{\sqrt N}.
}
\]

Cần phân biệt:

- **Độ lệch chuẩn \(s\):** mức dao động của các giá trị \(Y_i\) riêng lẻ.
- **Sai số chuẩn \(s/\sqrt N\):** mức dao động dự kiến của trung bình mẫu qua các lần lấy mẫu lặp lại.

Tăng số mẫu làm sai số chuẩn giảm theo \(1/\sqrt N\), dù độ lệch chuẩn của các quan sát riêng lẻ không nhất thiết giảm.

Nếu \(N=1\), không thể ước lượng phương sai mẫu theo công thức trên vì không có đủ dữ liệu để đo độ phân tán.

## 5. Khoảng tin cậy cho ước lượng Monte Carlo

Một điểm ước lượng không cho biết độ bất định. Ta thường báo cáo thêm khoảng tin cậy (confidence interval, CI).

Với mẫu độc lập, phương sai hữu hạn và cỡ mẫu đủ lớn, khoảng tin cậy xấp xỉ mức \(100(1-\alpha)\%\) cho \(\theta\) là

\[
\boxed{
\bar Y\pm z_{1-\alpha/2}\frac{s}{\sqrt N}.
}
\]

Trong đó \(z_{1-\alpha/2}\) là phân vị của phân phối chuẩn tắc. Với mức tin cậy 95%:

\[
z_{0.975}\approx1{,}96.
\]

Do đó,

\[
\boxed{
CI_{95\%}\approx
\left[
\bar Y-1{,}96\frac{s}{\sqrt N},
\bar Y+1{,}96\frac{s}{\sqrt N}
\right].
}
\]

Đây là khoảng tin cậy xấp xỉ dựa trên định lý giới hạn trung tâm, không phải bảo đảm chính xác cho mọi cỡ mẫu và mọi phân phối.

Nếu các quan sát \(Y_i\) có phân phối chuẩn độc lập và phương sai chưa biết, ta có thể dùng phân phối Student:

\[
\bar Y\pm t_{N-1,1-\alpha/2}\frac{s}{\sqrt N}.
\]

Với mẫu Monte Carlo không chuẩn, khoảng \(t\) thường được dùng như một xấp xỉ khi điều kiện thích hợp được đáp ứng; không nên mặc định nó chính xác cho mọi mẫu nhỏ.

### 5.1. Cách diễn giải đúng khoảng tin cậy

Khoảng tin cậy 95% theo cách hiểu tần suất có nghĩa là: nếu lặp lại toàn bộ quy trình lấy mẫu và dựng khoảng rất nhiều lần dưới cùng điều kiện, khoảng 95% các khoảng tạo ra sẽ chứa tham số thật.

Sau khi đã tính một khoảng cụ thể, không nên diễn giải theo nghĩa tham số cố định có xác suất 95% nằm trong khoảng đó. Phát biểu xác suất trực tiếp về tham số là cách diễn giải của khoảng khả tín Bayes, cần một mô hình prior và posterior.

### 5.2. Khi nào khoảng chuẩn có thể không phù hợp?

Khoảng chuẩn có thể kém tin cậy khi:

- Cỡ mẫu quá nhỏ và phân phối \(Y\) lệch mạnh.
- Phân phối có đuôi rất nặng hoặc phương sai không hữu hạn.
- Dữ liệu có tương quan nhưng ta dùng công thức sai số chuẩn dành cho mẫu độc lập.
- Đại lượng cần ước lượng bị giới hạn, chẳng hạn xác suất thuộc \([0,1]\), nhưng khoảng chuẩn vượt ra ngoài miền này.

Với ước lượng tỷ lệ nhị thức và cỡ mẫu nhỏ hoặc tỷ lệ gần 0 hay 1, khoảng Wald \(\hat p\pm1{,}96\,\widehat{SE}\) có thể có độ bao phủ kém. Có thể dùng khoảng Wilson hoặc khoảng chính xác nhị thức thay thế.

## 6. Ví dụ: ước lượng xác suất một dịch vụ gặp lỗi

Giả sử mỗi yêu cầu độc lập có xác suất lỗi \(p\). Ta gửi \(N=1000\) yêu cầu thử nghiệm và ghi nhận 327 yêu cầu lỗi.

Đặt

\[
X_i=
\begin{cases}
1,&\text{nếu yêu cầu }i\text{ bị lỗi},\\
0,&\text{nếu yêu cầu }i\text{ thành công}.
\end{cases}
\]

Khi đó \(X_i\) có phân phối Bernoulli với kỳ vọng \(p\). Ước lượng xác suất lỗi là

\[
\hat p=\bar X=\frac{327}{1000}=0{,}327.
\]

Sai số chuẩn plug-in được ước lượng bởi

\[
\widehat{SE}(\hat p)
=\sqrt{\frac{\hat p(1-\hat p)}{N}}
=\sqrt{\frac{0{,}327\cdot0{,}673}{1000}}
\approx0{,}01483.
\]

Khoảng tin cậy chuẩn 95% xấp xỉ:

\[
0{,}327\pm1{,}96(0{,}01483).
\]

Suy ra:

\[
\boxed{CI_{95\%}\approx[0{,}298,\ 0{,}356].}
\]

Ta báo cáo tỷ lệ lỗi ước lượng khoảng 32,7%, với khoảng tin cậy xấp xỉ từ 29,8% đến 35,6%.

Kết quả này dựa trên giả thiết các yêu cầu độc lập và có cùng xác suất lỗi. Nếu các yêu cầu đến theo cụm, dùng cùng phiên bản phần mềm hoặc phụ thuộc tải hệ thống, sai số chuẩn trên có thể đánh giá thấp độ bất định.

## 7. Ước lượng tích phân bằng Monte Carlo

Một ứng dụng quan trọng là tính gần đúng tích phân xác định. Giả sử cần tính

\[
I=\int_a^b f(x)\,dx.
\]

Lấy \(U\) phân phối đều trên \([a,b]\). Mật độ của \(U\) bằng \(1/(b-a)\), nên

\[
E[f(U)]
=\frac1{b-a}\int_a^b f(x)\,dx.
\]

Do đó,

\[
\boxed{I=(b-a)E[f(U)].}
\]

Sinh các mẫu độc lập \(U_1,\ldots,U_N\sim\operatorname{Uniform}(a,b)\), ta có ước lượng:

\[
\boxed{
\hat I_N=
\frac{b-a}{N}\sum_{i=1}^{N}f(U_i).
}
\]

Đặt \(Y_i=f(U_i)\), sai số chuẩn ước lượng của tích phân là

\[
\boxed{
\widehat{SE}(\hat I_N)
=(b-a)\frac{s_Y}{\sqrt N}.
}
\]

Vì vậy, có thể lập khoảng tin cậy cho \(I\) bằng cách nhân sai số chuẩn của trung bình mẫu với \(b-a\).

### 7.1. Tích phân nhiều chiều

Với miền hộp \(D=\prod_{j=1}^{d}[a_j,b_j]\), thể tích miền là

\[
V_D=\prod_{j=1}^{d}(b_j-a_j).
\]

Nếu \(U\) phân phối đều trên \(D\), ta có

\[
\int_D f(x)\,dx=V_D E[f(U)].
\]

Ước lượng Monte Carlo:

\[
\boxed{
\hat I_N=\frac{V_D}{N}\sum_{i=1}^{N}f(U_i).
}
\]

Đây là một lý do Monte Carlo hữu ích trong tích phân nhiều chiều: tốc độ hội tụ theo sai số chuẩn thường có dạng \(O(N^{-1/2})\), không phụ thuộc trực tiếp vào số chiều theo cùng cách mà một số lưới đều bị tăng số điểm rất nhanh khi chiều tăng. Hệ số phương sai vẫn có thể tăng mạnh theo bài toán, nên Monte Carlo không tự động nhanh trong mọi tích phân nhiều chiều.

## 8. Ví dụ: xấp xỉ số \(\pi\)

Xét hình vuông đơn vị \([0,1]\times[0,1]\) và một phần tư hình tròn bán kính 1 nằm trong hình vuông. Diện tích phần tư hình tròn là \(\pi/4\), còn diện tích hình vuông là 1.

Sinh điểm \((X_i,Y_i)\) độc lập và đều trong hình vuông. Đặt biến chỉ báo:

\[
Z_i=
\begin{cases}
1,&X_i^2+Y_i^2\le1,\\
0,&X_i^2+Y_i^2>1.
\end{cases}
\]

Xác suất một điểm nằm trong phần tư hình tròn là

\[
p=P(Z_i=1)=\frac{\pi}{4}.
\]

Do đó,

\[
\boxed{
\hat\pi=4\bar Z
=\frac4N\sum_{i=1}^{N}Z_i.
}
\]

Giả sử lấy \(N=10000\) điểm và có 7854 điểm nằm trong phần tư hình tròn. Khi đó:

\[
\bar Z=0{,}7854,\qquad
\hat\pi=4(0{,}7854)=3{,}1416.
\]

Vì \(Z_i\) là biến Bernoulli, sai số chuẩn ước lượng của \(\hat\pi\) là

\[
\widehat{SE}(\hat\pi)
\approx4\sqrt{\frac{\bar Z(1-\bar Z)}{N}}
\approx0{,}0164.
\]

Khoảng tin cậy chuẩn 95% xấp xỉ:

\[
3{,}1416\pm1{,}96(0{,}0164)
\approx[3{,}1094,\ 3{,}1738].
\]

Giá trị thực của \(\pi\) nằm trong khoảng này. Trong một lần chạy khác, số điểm rơi vào phần tư hình tròn sẽ thay đổi, nên cả ước lượng và khoảng tin cậy cũng thay đổi.

Ví dụ này cho thấy Monte Carlo biến một bài toán diện tích thành bài toán ước lượng xác suất. Sai số chuẩn giúp định lượng mức dao động do số điểm lấy mẫu hữu hạn.

## 9. Cỡ mẫu cần thiết để đạt độ chính xác mong muốn

Với mẫu độc lập có độ lệch chuẩn \(\sigma\), sai số chuẩn của trung bình là

\[
SE=\frac{\sigma}{\sqrt N}.
\]

Nếu muốn giảm sai số chuẩn xuống một nửa, cần tăng số mẫu lên bốn lần:

\[
\frac{\sigma}{\sqrt{4N}}
=\frac12\frac{\sigma}{\sqrt N}.
\]

Tổng quát, muốn giảm sai số chuẩn theo hệ số \(c>1\), cần nhân số mẫu với \(c^2\). Đây là đặc trưng quan trọng của Monte Carlo: độ chính xác cải thiện theo căn bậc hai của số mẫu.

Nếu muốn nửa độ rộng khoảng tin cậy xấp xỉ không vượt quá \(\varepsilon\), ta cần

\[
z_{1-\alpha/2}\frac{\sigma}{\sqrt N}
\le\varepsilon.
\]

Giải theo \(N\):

\[
\boxed{
N\ge
\left(\frac{z_{1-\alpha/2}\sigma}{\varepsilon}\right)^2.
}
\]

Vì \(\sigma\) thường chưa biết, có thể chạy thử một số mẫu ban đầu để ước lượng độ lệch chuẩn, sau đó tính cỡ mẫu dự kiến. Cần cập nhật lại sai số chuẩn khi thu thập thêm dữ liệu.

### 9.1. Cỡ mẫu cho ước lượng tỷ lệ

Với biến Bernoulli, phương sai là \(p(1-p)\le1/4\). Vì vậy, để có nửa độ rộng khoảng chuẩn không quá \(\varepsilon\), một cỡ mẫu bảo thủ là

\[
\boxed{
N\ge\frac{z_{1-\alpha/2}^2}{4\varepsilon^2}.
}
\]

Ví dụ, với mức tin cậy 95% và sai số tuyệt đối mục tiêu 0,02:

\[
N\ge\frac{1{,}96^2}{4(0{,}02)^2}
=\frac{3{,}8416}{0{,}0016}
=2401.
\]

Đây là cỡ mẫu bảo thủ dựa trên trường hợp phương sai Bernoulli lớn nhất. Nếu có ước lượng ban đầu đáng tin cậy về \(p\), ta có thể dùng \(p(1-p)\) để lập kế hoạch ít bảo thủ hơn.

## 10. Giảm phương sai để tăng độ chính xác

Tăng số mẫu làm sai số chuẩn giảm theo \(1/\sqrt N\), nhưng có thể tốn nhiều thời gian tính toán. **Giảm phương sai** (variance reduction) tìm cách tạo ra ước lượng có cùng kỳ vọng mục tiêu nhưng độ dao động nhỏ hơn.

### 10.1. Lấy mẫu phân tầng

Chia miền lấy mẫu thành các tầng \(D_1,\ldots,D_H\). Gọi \(W_h\) là tỷ trọng xác suất hoặc tỷ trọng thể tích của tầng \(h\), với \(\sum_h W_h=1\).

Trong tầng \(h\), lấy \(n_h\) mẫu và tính trung bình \(\bar Y_h\). Ước lượng tổng hợp:

\[
\boxed{
\hat\theta_{\mathrm{strat}}
=\sum_{h=1}^{H}W_h\bar Y_h.
}
\]

Nếu lấy mẫu độc lập giữa các tầng, phương sai ước lượng là

\[
\operatorname{Var}(\hat\theta_{\mathrm{strat}})
=\sum_{h=1}^{H}W_h^2\frac{\sigma_h^2}{n_h}.
\]

Phân tầng có thể giảm phương sai khi các mẫu trong cùng một tầng tương đối giống nhau và các tầng khác nhau có trung bình khác nhau. Cách chia tầng và phân bổ số mẫu cần dựa trên cấu trúc của bài toán.

### 10.2. Biến đối ngẫu (antithetic variates)

Nếu \(U\sim\operatorname{Uniform}(0,1)\), cặp \(U\) và \(1-U\) có cùng phân phối biên. Ta có thể dùng trung bình cặp:

\[
Y_{\mathrm{pair}}
=\frac{g(U)+g(1-U)}2.
\]

Nếu hai giá trị trong cặp có hiệp phương sai âm, phương sai của trung bình cặp có thể nhỏ hơn phương sai khi dùng hai mẫu độc lập. Phương pháp này thường hữu ích với hàm có quan hệ đơn điệu phù hợp, nhưng không phải mọi hàm đều tạo ra tương quan âm.

### 10.3. Biến kiểm soát (control variates)

Giả sử cần ước lượng \(\theta=E[Y]\), đồng thời có biến \(C\) tương quan với \(Y\) và biết chính xác \(\mu_C=E[C]\).

Với hệ số \(\beta\), ta tạo biến mới:

\[
Y_{\mathrm{cv}}=Y-\beta(C-\mu_C).
\]

Vì \(E[C-\mu_C]=0\),

\[
E[Y_{\mathrm{cv}}]=E[Y]=\theta.
\]

Do đó, trung bình của \(Y_{\mathrm{cv}}\) vẫn là ước lượng không chệch của \(\theta\). Hệ số tối ưu theo phương sai là

\[
\boxed{
\beta^*=\frac{\operatorname{Cov}(Y,C)}
{\operatorname{Var}(C)}
}
\]

khi \(\operatorname{Var}(C)>0\). Nếu \(C\) tương quan mạnh với \(Y\), biến kiểm soát có thể giảm đáng kể phương sai.

### 10.4. Lấy mẫu quan trọng

Đôi khi phân phối mục tiêu \(p(x)\) hiếm khi sinh ra những vùng đóng góp lớn cho kỳ vọng. Ta có thể lấy mẫu từ một phân phối khác \(q(x)\) dễ lấy mẫu hơn và điều chỉnh trọng số:

\[
\theta=E_p[g(X)]
=\int g(x)p(x)\,dx
=E_q\left[g(X)\frac{p(X)}{q(X)}\right].
\]

Với \(X_i\sim q\), ước lượng là

\[
\boxed{
\hat\theta_{\mathrm{IS}}
=\frac1N\sum_{i=1}^{N}
g(X_i)\frac{p(X_i)}{q(X_i)}.
}
\]

Điều kiện hỗ trợ rất quan trọng: \(q(x)\) phải dương ở mọi nơi mà \(g(x)p(x)\) có thể đóng góp khác 0. Nếu trọng số \(p(x)/q(x)\) quá lớn hoặc biến thiên mạnh, phương sai có thể rất cao. Chọn \(q\) tốt là phần khó nhất của phương pháp lấy mẫu quan trọng.

## 11. Mẫu tương quan và mô phỏng Markov

Các công thức cơ bản ở trên giả sử mẫu độc lập. Một số phương pháp mô phỏng, đặc biệt Markov chain Monte Carlo (MCMC), tạo ra dãy mẫu phụ thuộc:

\[
X_1,X_2,\ldots,X_N.
\]

Khi các mẫu có tương quan dương, phương sai của trung bình thường lớn hơn công thức \(\sigma^2/N\) dành cho mẫu độc lập. Dùng trực tiếp \(s/\sqrt N\) có thể đánh giá thấp sai số chuẩn.

Với dãy dừng có tự tương quan \(\rho_k\) ở độ trễ \(k\), dưới các điều kiện thích hợp, phương sai tiệm cận của trung bình có dạng

\[
\operatorname{Var}(\bar Y)
\approx\frac{\sigma^2}{N}
\left(1+2\sum_{k=1}^{\infty}\rho_k\right).
\]

Đặt

\[
\tau_{\mathrm{int}}
=1+2\sum_{k=1}^{\infty}\rho_k,
\]

ta có cỡ mẫu hiệu dụng gần đúng

\[
\boxed{
N_{\mathrm{eff}}\approx\frac{N}{\tau_{\mathrm{int}}}.
}
\]

Nếu tự tương quan dương, \(N_{\mathrm{eff}}\) thường nhỏ hơn \(N\): một nghìn mẫu tương quan có thể chứa lượng thông tin tương đương ít hơn một nghìn mẫu độc lập.

Trong thực hành MCMC, có thể ước lượng sai số chuẩn bằng phương pháp batch means, ước lượng phổ hoặc các công cụ chẩn đoán chuỗi. Cần kiểm tra hội tụ và tự tương quan trước khi diễn giải khoảng bất định.

## 12. Phân biệt sai số lấy mẫu với các nguồn bất định khác

Sai số chuẩn Monte Carlo chỉ đo mức dao động do số mẫu hữu hạn, với điều kiện mô hình và quy trình lấy mẫu đã được cố định.

Trong một hệ thống thực tế còn có các nguồn sai số khác:

- **Sai số mô hình:** phân phối giả định không mô tả đúng hệ thống thực.
- **Sai số tham số đầu vào:** tham số của mô hình được ước lượng từ dữ liệu không chắc chắn.
- **Sai số đo lường:** dữ liệu đầu vào có nhiễu hoặc sai lệch.
- **Sai số số học:** làm tròn, tràn số hoặc thuật toán tính toán không chính xác.
- **Sai số rời rạc hóa:** thay một mô hình liên tục bằng lưới hoặc bước thời gian hữu hạn.

Tăng số mẫu Monte Carlo chỉ làm giảm sai số lấy mẫu trong mô hình đã chọn. Nó không tự sửa được mô hình sai hoặc dữ liệu đầu vào thiên lệch.

Ví dụ, nếu mô hình giả định các yêu cầu độc lập nhưng thực tế lỗi xảy ra theo từng đợt do một dịch vụ phụ bị gián đoạn, khoảng tin cậy dựa trên giả định độc lập có thể quá hẹp. Lấy thêm nhiều yêu cầu theo cùng cơ chế sai không giải quyết được vấn đề đó.

Một báo cáo tốt nên nói rõ khoảng bất định đang đo loại sai số nào và những giả thiết nào được dùng.

## 13. Tính tái lập và kiểm tra một mô phỏng Monte Carlo

Mô phỏng thường dùng bộ sinh số giả ngẫu nhiên (pseudorandom number generator). Bộ sinh tạo dãy số xác định từ trạng thái ban đầu, thường gọi là seed. Cùng thuật toán, cùng seed và cùng thứ tự gọi sẽ thường tái tạo cùng dãy số.

Seed giúp tái lập kết quả để gỡ lỗi và so sánh phiên bản chương trình. Tuy nhiên, việc cố định seed không chứng minh rằng mẫu có phân phối đúng hoặc độc lập về mặt thống kê.

Một quy trình mô phỏng đáng tin cậy nên:

1. Xác định rõ phân phối mục tiêu và đại lượng cần ước lượng.
2. Chọn bộ sinh số phù hợp và ghi lại seed cùng cấu hình.
3. Sinh mẫu theo đúng cơ chế xác suất của mô hình.
4. Tính ước lượng, phương sai mẫu và sai số chuẩn.
5. Kiểm tra độ nhạy bằng nhiều seed hoặc nhiều lần chạy độc lập khi phù hợp.
6. Đánh giá xem kết quả có ổn định khi tăng số mẫu hay không.
7. Lưu lại số mẫu, seed, thuật toán lấy mẫu và giả thiết mô hình.

Khi so sánh hai thuật toán mô phỏng, nên dùng cùng điều kiện thử nghiệm và cách lấy mẫu tương đương. Nếu các lần chạy dùng chung số ngẫu nhiên có chủ đích, cần phân tích sai số của hiệu giữa hai kết quả thay vì xem hai trung bình như hai mẫu độc lập.

## 14. Quy trình thực hành đánh giá độ bất định

Một quy trình cơ bản cho bài toán Monte Carlo có thể gồm:

1. **Xác định đại lượng:** viết rõ \(\theta=E[g(X)]\), xác suất cần ước lượng hoặc tích phân cần tính.
2. **Xác định phân phối:** nêu phân phối lấy mẫu và giả thiết độc lập, cùng phân phối hoặc cấu trúc phụ thuộc.
3. **Tạo mẫu:** sinh \(N\) quan sát theo đúng phân phối.
4. **Tính giá trị trên từng mẫu:** tạo \(Y_i=g(X_i)\) hoặc biến chỉ báo cho sự kiện.
5. **Tính ước lượng:** lấy trung bình hoặc áp dụng trọng số phù hợp.
6. **Ước lượng phương sai:** tính \(s^2\) từ các giá trị đã biến đổi.
7. **Tính sai số chuẩn:** dùng \(s/\sqrt N\) nếu mẫu độc lập; dùng phương pháp phù hợp nếu có tương quan.
8. **Lập khoảng bất định:** chọn khoảng chuẩn, Student, Wilson, chính xác hoặc phương pháp khác theo phân phối và cỡ mẫu.
9. **Đánh giá độ chính xác:** so sánh nửa độ rộng khoảng với sai số mục tiêu.
10. **Kiểm tra mô hình:** xem xét nguồn sai lệch, tương quan, đuôi nặng và khả năng tái lập.
11. **Báo cáo:** nêu ước lượng, sai số chuẩn, khoảng tin cậy, số mẫu và các giả thiết chính.

Không nên chỉ báo cáo một số thập phân dài. Số chữ số hiển thị cần tương xứng với sai số chuẩn và khoảng tin cậy.

## 15. Những nhầm lẫn thường gặp

- **Cho rằng kết quả Monte Carlo chính xác tuyệt đối:** kết quả là một ước lượng có sai số lấy mẫu.
- **Nhầm độ lệch chuẩn với sai số chuẩn:** độ lệch chuẩn mô tả biến thiên của quan sát; sai số chuẩn mô tả biến thiên của ước lượng.
- **Cho rằng tăng gấp đôi số mẫu làm sai số giảm một nửa:** sai số chuẩn giảm theo căn bậc hai; cần tăng số mẫu bốn lần để giảm một nửa.
- **Cho rằng ước lượng phải tiến gần đơn điệu:** từng lần lấy mẫu bổ sung có thể làm sai số tăng tạm thời.
- **Diễn giải sai khoảng tin cậy 95%:** mức 95% nói về độ bao phủ của quy trình qua các lần lặp lại.
- **Dùng công thức độc lập cho mẫu tương quan:** tự tương quan làm thay đổi phương sai của trung bình.
- **Cho rằng seed cố định bảo đảm mô phỏng đúng:** seed chỉ hỗ trợ tái lập dãy giả ngẫu nhiên.
- **Dùng khoảng Wald cho tỷ lệ trong mọi trường hợp:** mẫu nhỏ hoặc tỷ lệ gần biên có thể cần Wilson hoặc khoảng chính xác.
- **Cho rằng tăng số mẫu sửa được sai số mô hình:** Monte Carlo chỉ giảm sai số lấy mẫu, không sửa được giả thiết sai.
- **Dùng lấy mẫu quan trọng mà bỏ qua điều kiện hỗ trợ:** phân phối lấy mẫu phải bao phủ mọi vùng có đóng góp vào kỳ vọng mục tiêu.

## 16. Bài tập tự kiểm tra

**Bài 1.** Cho \(Y_i=g(X_i)\) là các biến độc lập cùng phân phối, có kỳ vọng \(\theta\) và phương sai \(\sigma^2\). Viết ước lượng Monte Carlo của \(\theta\), phương sai và sai số chuẩn của ước lượng.

**Bài 2.** Nếu sai số chuẩn hiện tại là 0,04, cần tăng số mẫu lên bao nhiêu lần để sai số chuẩn dự kiến còn 0,01?

**Bài 3.** Một mô phỏng Bernoulli có 2000 lần thử và ghi nhận 120 lần thành công. Tính ước lượng tỷ lệ thành công và sai số chuẩn plug-in.

**Bài 4.** Vì sao khoảng tin cậy Monte Carlo dựa trên xấp xỉ chuẩn có thể kém tin cậy khi mẫu nhỏ và phân phối rất lệch?

**Bài 5.** Viết công thức ước lượng tích phân \(\int_a^b f(x)\,dx\) bằng mẫu đều trên \([a,b]\), cùng sai số chuẩn ước lượng.

**Bài 6.** Một mô phỏng MCMC tạo ra 10.000 mẫu nhưng tự tương quan dương mạnh. Vì sao không nên mặc định sai số chuẩn là \(s/\sqrt{10000}\)?

**Bài 7.** Giải thích sự khác nhau giữa sai số lấy mẫu Monte Carlo và sai số mô hình.

**Bài 8.** Nêu điều kiện hỗ trợ cần có khi dùng lấy mẫu quan trọng từ phân phối \(q\) để ước lượng kỳ vọng theo phân phối \(p\).

**Đáp án kiểm tra:**

- Bài 1:

\[
\hat\theta_N=\frac1N\sum_{i=1}^{N}Y_i,
\qquad
\operatorname{Var}(\hat\theta_N)=\frac{\sigma^2}{N},
\]

\[
s^2=\frac1{N-1}\sum_{i=1}^{N}(Y_i-\bar Y)^2,
\qquad
\widehat{SE}(\hat\theta_N)=\frac{s}{\sqrt N}.
\]

- Bài 2: Sai số chuẩn cần giảm theo hệ số 4. Vì \(SE\propto1/\sqrt N\), số mẫu cần tăng \(4^2=16\) lần.

- Bài 3:

\[
\hat p=\frac{120}{2000}=0{,}06,
\]

\[
\widehat{SE}(\hat p)
=\sqrt{\frac{0{,}06(1-0{,}06)}{2000}}
\approx0{,}00531.
\]

- Bài 4: Định lý giới hạn trung tâm là kết quả tiệm cận. Khi mẫu nhỏ, phân phối của trung bình có thể chưa gần chuẩn; đuôi nặng hoặc độ lệch mạnh làm khoảng chuẩn có độ bao phủ không đúng mức danh định.

- Bài 5: Với \(U_i\) độc lập đều trên \([a,b]\),

\[
\hat I_N=\frac{b-a}{N}\sum_{i=1}^{N}f(U_i).
\]

Nếu \(s_f\) là độ lệch chuẩn mẫu của các giá trị \(f(U_i)\), thì

\[
\widehat{SE}(\hat I_N)
=(b-a)\frac{s_f}{\sqrt N}.
\]

- Bài 6: Các mẫu tương quan không mang lượng thông tin tương đương cùng số mẫu độc lập. Tự tương quan làm phương sai trung bình phụ thuộc vào các hệ số tương quan theo độ trễ; cần ước lượng cỡ mẫu hiệu dụng hoặc dùng phương pháp sai số chuẩn cho chuỗi phụ thuộc.

- Bài 7: Sai số lấy mẫu là dao động do chỉ dùng hữu hạn mẫu thay vì toàn bộ phân phối trong mô hình. Sai số mô hình xuất hiện khi phân phối hoặc quan hệ giả định không mô tả đúng hệ thống thật. Tăng số mẫu giảm sai số lấy mẫu nhưng không tự loại bỏ sai số mô hình.

- Bài 8: Phải có \(q(x)>0\) ở mọi nơi mà \(g(x)p(x)\) có thể khác 0, để tỷ số trọng số \(p(x)/q(x)\) được xác định trên toàn bộ phần đóng góp của kỳ vọng.

Monte Carlo biến kỳ vọng, xác suất và tích phân thành các trung bình mẫu có thể tính bằng mô phỏng. Luật số lớn giải thích sự hội tụ, định lý giới hạn trung tâm hỗ trợ đánh giá sai số chuẩn và khoảng tin cậy, còn các kỹ thuật giảm phương sai giúp sử dụng ngân sách tính toán hiệu quả hơn. Một kết quả đáng tin cậy cần báo cáo cả ước lượng lẫn độ bất định, đồng thời phân biệt sai số lấy mẫu với những sai lệch do mô hình và dữ liệu đầu vào.
