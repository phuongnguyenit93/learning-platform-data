# Định lý giới hạn trung tâm và các giả thiết áp dụng

Một đại lượng ngẫu nhiên có thể có phân phối rất lệch, nhiều giá trị ngoại lệ hoặc hình dạng hoàn toàn khác phân phối chuẩn. Tuy vậy, khi ta cộng nhiều biến ngẫu nhiên độc lập hoặc lấy trung bình của nhiều quan sát, phân phối của tổng đã chuẩn hóa thường tiến gần phân phối chuẩn dưới những điều kiện thích hợp. Hiện tượng này được mô tả bởi **định lý giới hạn trung tâm** (Central Limit Theorem, CLT).

CLT là nền tảng của nhiều phương pháp thống kê: xấp xỉ xác suất của tổng, xây dựng khoảng tin cậy cho trung bình, xấp xỉ phân phối nhị thức và đánh giá sai số của các phép tính mô phỏng. Tuy nhiên, định lý không nói rằng dữ liệu gốc phải có phân phối chuẩn, cũng không khẳng định mọi mẫu lớn đều cho xấp xỉ tốt. Ta phải kiểm tra giả thiết về tính độc lập, phương sai, cấu trúc lấy mẫu và mức độ hội tụ.

Bài học phát biểu CLT cổ điển cho các biến độc lập cùng phân phối, giải thích cách chuẩn hóa, phân biệt CLT với luật số lớn, rồi trình bày các điều kiện đủ phổ biến cho biến không cùng phân phối như điều kiện Lindeberg và Lyapunov. Cuối cùng, ta áp dụng định lý vào trung bình mẫu, phân phối nhị thức và các bài toán trong khoa học máy tính.

## 1. Bối cảnh: tổng và trung bình của các biến ngẫu nhiên

Cho \(X_1,X_2,\ldots,X_n\) là các biến ngẫu nhiên. Hai đại lượng thường được nghiên cứu là tổng:

\[
S_n=X_1+X_2+\cdots+X_n
\]

và trung bình mẫu:

\[
\overline X_n=\frac{S_n}{n}
=\frac1n\sum_{i=1}^{n}X_i
\]

Nếu các \(X_i\) độc lập và có cùng kỳ vọng \(\mu\), phương sai \(\sigma^2\), thì:

\[
E[S_n]=n\mu,\qquad
\operatorname{Var}(S_n)=n\sigma^2
\]

và:

\[
E[\overline X_n]=\mu,\qquad
\operatorname{Var}(\overline X_n)=\frac{\sigma^2}{n}
\]

Khi \(n\) tăng, trung bình mẫu có xu hướng tập trung quanh \(\mu\). Luật số lớn mô tả sự tập trung đó. CLT đi xa hơn: nó mô tả hình dạng phân phối của sai lệch đã được chuẩn hóa.

## 2. Chuẩn hóa tổng và trung bình mẫu

Một biến ngẫu nhiên có kỳ vọng \(\mu\), độ lệch chuẩn \(\sigma>0\) được chuẩn hóa bằng cách trừ kỳ vọng rồi chia cho độ lệch chuẩn:

\[
Z=\frac{X-\mu}{\sigma}
\]

Biến chuẩn hóa có kỳ vọng 0 và phương sai 1.

Với tổng \(S_n\) của \(n\) biến độc lập cùng phân phối có kỳ vọng \(\mu\) và phương sai \(\sigma^2\), kỳ vọng của tổng là \(n\mu\), độ lệch chuẩn là \(\sigma\sqrt n\). Vì thế tổng được chuẩn hóa thành:

\[
\boxed{
Z_n=\frac{S_n-n\mu}{\sigma\sqrt n}
}
\]

Với trung bình mẫu, ta có biểu thức tương đương:

\[
\boxed{
\frac{\sqrt n(\overline X_n-\mu)}{\sigma}
}
\]

Hai cách viết mô tả cùng một đại lượng vì \(S_n=n\overline X_n\).

Chuẩn hóa là bước thiết yếu. Nếu chỉ xét \(S_n\), tâm và độ phân tán của nó thay đổi theo \(n\). Sau khi trừ kỳ vọng và chia độ lệch chuẩn, ta thu được đại lượng có thang đo ổn định để so sánh với phân phối chuẩn tắc.

## 3. Định lý giới hạn trung tâm cổ điển

**Định lý (Lindeberg–Lévy).** Cho \(X_1,X_2,\ldots\) là các biến ngẫu nhiên độc lập và cùng phân phối, thỏa:

\[
E[X_i]=\mu,\qquad
\operatorname{Var}(X_i)=\sigma^2
\]

trong đó \(\mu\) hữu hạn và \(0<\sigma^2<\infty\). Khi \(n\to\infty\):

\[
\boxed{
\frac{S_n-n\mu}{\sigma\sqrt n}
\xrightarrow{d}N(0,1)
}
\]

Tương đương:

\[
\boxed{
\frac{\sqrt n(\overline X_n-\mu)}{\sigma}
\xrightarrow{d}N(0,1)
}
\]

Ký hiệu \(\xrightarrow{d}\) nghĩa là **hội tụ theo phân phối**. Nó nói rằng hàm phân phối của biến đã chuẩn hóa tiến tới hàm phân phối của chuẩn tắc tại mọi điểm liên tục của hàm phân phối giới hạn.

Phân phối chuẩn tắc \(N(0,1)\) có kỳ vọng 0, phương sai 1 và mật độ:

\[
\phi(z)=\frac1{\sqrt{2\pi}}e^{-z^2/2}
\]

Hàm phân phối tích lũy của nó được ký hiệu \(\Phi(z)\).

### CLT khẳng định điều gì?

Khi \(n\) đủ lớn, phân phối của tổng hoặc trung bình mẫu đã chuẩn hóa có thể được xấp xỉ bằng \(N(0,1)\). Do đó:

\[
S_n\ \text{xấp xỉ}\ N(n\mu,n\sigma^2)
\]

và:

\[
\overline X_n\ \text{xấp xỉ}\
N\left(\mu,\frac{\sigma^2}{n}\right)
\]

Đây là cách viết xấp xỉ cho các phân phối ở kích thước mẫu lớn; nó không có nghĩa các phân phối hữu hạn chính xác là chuẩn.

### CLT không khẳng định điều gì?

- Không khẳng định từng \(X_i\) có phân phối chuẩn.
- Không khẳng định tổng hữu hạn \(S_n\) có phân phối chuẩn chính xác.
- Không nói rằng mọi \(n\) cố định, dù lớn, đều cho xấp xỉ tốt như nhau.
- Không tự động áp dụng khi các quan sát phụ thuộc hoặc phương sai vô hạn.
- Không cho biết \(\mu,\sigma\) nếu ta chưa có thông tin hoặc chưa ước lượng chúng.

## 4. Trực giác: vì sao hình dạng chuẩn xuất hiện?

Mỗi \(X_i\) đóng góp một phần vào tổng. Khi các đóng góp độc lập, không có một biến đơn lẻ chi phối toàn bộ tổng và phương sai hữu hạn, ảnh hưởng của nhiều thành phần nhỏ được kết hợp lại. Sau khi căn giữa và chuẩn hóa, hình dạng phân phối của tổng tiến dần tới đường cong chuẩn.

Có thể hình dung:

~~~text
Phân phối của từng quan sát:       Phân phối của trung bình nhiều quan sát:

       ____                                  __
   ___/    \__                           ___/  \___
__/           \___                    __/          \__
   có thể lệch                           gần hình chuông
~~~

Đây là trực giác, không phải chứng minh. Mức độ gần chuẩn phụ thuộc vào phân phối gốc, kích thước mẫu và các điều kiện của định lý.

## 5. Ví dụ 1: tổng các lần tung xúc xắc

Gọi \(X_i\) là số chấm xuất hiện ở lần tung xúc xắc cân đối thứ \(i\). Các lần tung độc lập và cùng phân phối đều trên \(\{1,2,3,4,5,6\}\).

Kỳ vọng:

\[
\mu=E[X_i]=\frac{1+2+3+4+5+6}{6}=3.5
\]

Phương sai:

\[
\begin{aligned}
\sigma^2
&=E[X_i^2]-\mu^2\\
&=\frac{1^2+2^2+3^2+4^2+5^2+6^2}{6}-3.5^2\\
&=\frac{91}{6}-\frac{49}{4}\\
&=\frac{35}{12}
\end{aligned}
\]

Với \(n\) lần tung, tổng \(S_n\) có:

\[
E[S_n]=3.5n,\qquad
\operatorname{Var}(S_n)=\frac{35n}{12}
\]

Theo CLT:

\[
\frac{S_n-3.5n}{\sqrt{35n/12}}
\xrightarrow{d}N(0,1)
\]

Với \(n\) đủ lớn, ta có thể dùng phân phối chuẩn để xấp xỉ xác suất tổng số chấm nằm trong một khoảng.

Điểm đáng chú ý: mỗi lần tung chỉ nhận sáu giá trị rời rạc, nên \(X_i\) không có phân phối chuẩn. Dạng gần chuẩn xuất hiện ở tổng đã chuẩn hóa khi số lần tung tăng.

## 6. Ví dụ 2: trung bình thời gian xử lý

Giả sử thời gian xử lý \(X_i\) của các yêu cầu độc lập, cùng phân phối, có:

\[
E[X_i]=\mu=40\text{ ms}
\]

\[
\sigma=12\text{ ms}
\]

Lấy \(n=64\) yêu cầu. Trung bình mẫu có kỳ vọng 40 ms và sai số chuẩn:

\[
\operatorname{SE}(\overline X)
=\frac{\sigma}{\sqrt n}
=\frac{12}{8}=1.5\text{ ms}
\]

Theo xấp xỉ CLT:

\[
\overline X\approx N(40,1.5^2)
\]

Ta muốn tính xác suất trung bình mẫu nằm trong khoảng 37 đến 43 ms:

\[
\begin{aligned}
P(37\le\overline X\le43)
&\approx P\left(
\frac{37-40}{1.5}\le Z\le
\frac{43-40}{1.5}\right)\\
&=P(-2\le Z\le2)\\
&=\Phi(2)-\Phi(-2)\\
&\approx\boxed{0.9545}
\end{aligned}
\]

Vậy xác suất xấp xỉ 95.45%, theo mô hình và giả thiết đã nêu.

CLT áp dụng cho trung bình của 64 quan sát; nó không khẳng định thời gian xử lý của từng yêu cầu có phân phối chuẩn.

## 7. Các giả thiết của CLT cổ điển

Để áp dụng định lý Lindeberg–Lévy, cần kiểm tra các điều kiện sau.

### Độc lập

Các biến \(X_1,\ldots,X_n\) phải độc lập. Biết kết quả của một quan sát không được làm thay đổi phân phối có điều kiện của các quan sát khác theo giả thiết mô hình.

Độc lập có thể hợp lý khi các lần thử được tạo riêng biệt. Tuy nhiên, dữ liệu theo thời gian, yêu cầu liên tiếp của cùng một người dùng hoặc các phép đo trên cùng một thiết bị thường có phụ thuộc.

### Cùng phân phối

Các biến phải có cùng phân phối, do đó cùng kỳ vọng \(\mu\) và phương sai \(\sigma^2\). Đây là giả thiết của phiên bản cổ điển.

Nếu dữ liệu đến từ các nhóm khác nhau, thời điểm khác nhau hoặc các nguồn có cơ chế sinh khác nhau, điều kiện cùng phân phối có thể không đúng. Khi đó cần một phiên bản CLT tổng quát hơn hoặc một mô hình khác.

### Kỳ vọng hữu hạn

\[
E[|X_i|]<\infty
\]

Điều kiện này bảo đảm kỳ vọng được xác định theo nghĩa thông thường.

### Phương sai hữu hạn và dương

\[
0<\operatorname{Var}(X_i)=\sigma^2<\infty
\]

Phương sai hữu hạn là giả thiết quan trọng. Nếu phân phối có đuôi quá nặng dẫn đến phương sai vô hạn, CLT cổ điển có thể không áp dụng; giới hạn có thể thuộc một họ phân phối ổn định khác.

### Kích thước mẫu đủ lớn

CLT là kết quả giới hạn khi \(n\to\infty\). Với mẫu hữu hạn, chất lượng xấp xỉ phụ thuộc vào phân phối gốc. Không có một ngưỡng \(n\) duy nhất bảo đảm xấp xỉ tốt cho mọi phân phối.

## 8. Biến không cùng phân phối: điều kiện Lindeberg

Trong nhiều ứng dụng, các biến độc lập nhưng không cùng phân phối. Gọi:

\[
E[X_i]=\mu_i,\qquad
\operatorname{Var}(X_i)=\sigma_i^2
\]

và đặt:

\[
s_n^2=\sum_{i=1}^{n}\sigma_i^2
\]

Nếu \(s_n^2>0\), tổng đã chuẩn hóa là:

\[
Z_n=\frac{\sum_{i=1}^{n}(X_i-\mu_i)}{s_n}
\]

Một điều kiện đủ tiêu chuẩn để \(Z_n\) hội tụ theo phân phối về \(N(0,1)\) là **điều kiện Lindeberg**:

\[
\boxed{
\forall\varepsilon>0:\quad
\frac1{s_n^2}
\sum_{i=1}^{n}
E\left[
(X_i-\mu_i)^2
\mathbf 1_{\{|X_i-\mu_i|>\varepsilon s_n\}}
\right]\longrightarrow0
}
\]

Trong đó \(\mathbf 1_A\) là hàm chỉ báo, bằng 1 nếu biến cố \(A\) xảy ra và bằng 0 nếu không.

### Ý nghĩa của điều kiện

Điều kiện Lindeberg kiểm soát đóng góp của các sai lệch quá lớn so với độ lệch chuẩn tổng \(s_n\). Tổng phương sai không được tập trung quá nhiều vào những biến cố hiếm nhưng có độ lớn cực đoan.

Nói trực quan, tổng phải được hình thành từ nhiều đóng góp đủ nhỏ; một số ít quan sát không được phép chi phối toàn bộ dao động của tổng.

Trong khuôn khổ mảng tam giác các biến độc lập với điều kiện không có một thành phần chi phối, điều kiện Lindeberg dẫn đến CLT chuẩn. Đây là một phiên bản tổng quát hơn CLT cổ điển.

## 9. Điều kiện Lyapunov

Điều kiện **Lyapunov** là một điều kiện đủ khác, thường dễ kiểm tra hơn trong các bài toán có moment bậc cao.

Giả sử các \(X_i\) độc lập, có kỳ vọng \(\mu_i\), phương sai \(\sigma_i^2\), và tồn tại \(\delta>0\) sao cho moment bậc \(2+\delta\) hữu hạn. Nếu:

\[
\boxed{
\frac1{s_n^{2+\delta}}
\sum_{i=1}^{n}
E[|X_i-\mu_i|^{2+\delta}]
\longrightarrow0
}
\]

thì:

\[
\frac{\sum_{i=1}^{n}(X_i-\mu_i)}{s_n}
\xrightarrow{d}N(0,1)
\]

Điều kiện Lyapunov mạnh hơn điều kiện Lindeberg theo nghĩa Lyapunov suy ra Lindeberg trong bối cảnh thích hợp. Vì vậy, nếu kiểm tra được Lyapunov thì có thể dùng CLT tương ứng; nếu không thỏa Lyapunov, điều đó không tự động có nghĩa CLT sai.

### Trường hợp cùng phân phối

Nếu các \(X_i\) độc lập cùng phân phối và có moment tuyệt đối bậc \(2+\delta\) hữu hạn, điều kiện Lyapunov được thỏa khi \(n\) tăng. Đây là một cách chứng minh CLT cho một lớp phân phối có moment bậc cao.

Không phải mọi phân phối có phương sai hữu hạn đều có moment bậc \(2+\delta\) hữu hạn. Vì vậy Lyapunov không thay thế hoàn toàn định lý cổ điển.

## 10. Khi nào không thể áp dụng CLT cổ điển?

### Phương sai vô hạn

Một ví dụ nổi tiếng là phân phối Cauchy chuẩn tắc. Phân phối này không có kỳ vọng và phương sai hữu hạn theo nghĩa thông thường. Trung bình của các biến Cauchy độc lập cùng phân phối vẫn có phân phối Cauchy chuẩn tắc, không tiến tới chuẩn tắc khi số mẫu tăng.

Do đó, tăng kích thước mẫu không đủ để bảo đảm CLT cổ điển nếu điều kiện moment không được đáp ứng.

### Quan sát phụ thuộc mạnh

Nếu các quan sát là bản sao lặp lại của cùng một biến ngẫu nhiên, thì:

\[
\overline X_n=X_1
\]

và trung bình không tập trung hơn khi \(n\) tăng. Giả thiết độc lập bị vi phạm nghiêm trọng.

Với dữ liệu phụ thuộc yếu, vẫn có các định lý giới hạn trung tâm dành cho chuỗi thời gian, quá trình trộn (mixing), martingale hoặc cấu trúc phụ thuộc khác. Tuy nhiên, cần kiểm tra điều kiện riêng; không thể dùng nguyên xi phiên bản độc lập.

### Một quan sát chi phối tổng

Ngay cả khi các biến độc lập, nếu phương sai tổng chủ yếu đến từ một số ít biến có độ biến động rất lớn, xấp xỉ chuẩn có thể không xuất hiện theo cách CLT tổng quát yêu cầu. Các điều kiện như Lindeberg hoặc Lyapunov giúp loại trừ tình huống này.

### Phân phối lệch và mẫu còn nhỏ

Với phân phối gốc lệch mạnh, có đuôi nặng nhưng vẫn có phương sai hữu hạn, tốc độ hội tụ có thể chậm. Mẫu 20 hoặc 30 không phải lúc nào cũng đủ. Cần đánh giá hình dạng phân phối, ngoại lệ và mục tiêu xấp xỉ.

## 11. CLT và luật số lớn khác nhau thế nào?

Hai định lý thường được dùng cùng nhau nhưng mô tả hai điều khác nhau.

| Nội dung | Luật số lớn (LLN) | Định lý giới hạn trung tâm (CLT) |
|---|---|---|
| Câu hỏi | Trung bình mẫu tiến về đâu? | Sai lệch chuẩn hóa có hình dạng giới hạn nào? |
| Kết quả điển hình | \(\overline X_n\to\mu\) theo xác suất hoặc gần chắc chắn | \(\sqrt n(\overline X_n-\mu)/\sigma\xrightarrow{d}N(0,1)\) |
| Ý nghĩa | Trung bình mẫu gần kỳ vọng khi mẫu lớn | Mô tả quy mô và phân phối của sai số trung bình |
| Ứng dụng | Tính ổn định của ước lượng | Xấp xỉ xác suất, sai số chuẩn, khoảng tin cậy |

LLN cho biết trung bình mẫu tiến gần \(\mu\). CLT cho biết khi phóng đại sai lệch bằng \(\sqrt n\) và chia \(\sigma\), phân phối của sai lệch đó tiến gần chuẩn tắc.

## 12. Xấp xỉ phân phối nhị thức bằng phân phối chuẩn

Nếu:

\[
X\sim\operatorname{Binomial}(n,p)
\]

thì \(X\) có thể được viết thành tổng của \(n\) biến Bernoulli độc lập cùng tham số \(p\). Mỗi biến có kỳ vọng \(p\), phương sai \(p(1-p)\). Do đó:

\[
E[X]=np,\qquad
\operatorname{Var}(X)=np(1-p)
\]

Khi \(n\) đủ lớn và \(p\) không quá gần 0 hoặc 1 theo cách khiến số thành công/kết quả còn lại quá ít, CLT cho xấp xỉ:

\[
\boxed{X\approx N(np,np(1-p))}
\]

Một quy tắc thực hành thường dùng là kiểm tra \(np\) và \(n(1-p)\) đều ít nhất 5 hoặc 10. Đây chỉ là quy tắc kinh nghiệm; mức phù hợp thực tế phụ thuộc xác suất đuôi và độ chính xác cần đạt.

### Hiệu chỉnh liên tục

Biến nhị thức nhận giá trị nguyên, trong khi phân phối chuẩn là liên tục. Khi xấp xỉ, **hiệu chỉnh liên tục** dịch ranh giới 0.5 để diện tích dưới đường cong gần với tổng xác suất tại các số nguyên.

Ví dụ:

\[
P(X\le k)\approx
P(Y\le k+0.5)
\]

trong đó \(Y\sim N(np,np(1-p))\).

Tương tự:

\[
P(X\ge k)\approx P(Y\ge k-0.5)
\]

và:

\[
P(a\le X\le b)\approx P(a-0.5\le Y\le b+0.5)
\]

Hiệu chỉnh liên tục thường cải thiện xấp xỉ khi dùng chuẩn để tính xác suất của biến nguyên.

### Ví dụ tính xác suất nhị thức

Một hệ thống xử lý 200 yêu cầu độc lập. Mỗi yêu cầu có xác suất lỗi \(p=0.4\). Gọi \(X\) là số yêu cầu lỗi:

\[
X\sim\operatorname{Binomial}(200,0.4)
\]

Kỳ vọng và phương sai:

\[
E[X]=200(0.4)=80
\]

\[
\operatorname{Var}(X)=200(0.4)(0.6)=48
\]

Độ lệch chuẩn:

\[
\sigma_X=\sqrt{48}\approx6.928
\]

Muốn xấp xỉ \(P(X\le90)\), dùng hiệu chỉnh liên tục:

\[
\begin{aligned}
P(X\le90)
&\approx P(Y\le90.5)\\
&=P\left(Z\le\frac{90.5-80}{\sqrt{48}}\right)\\
&=P(Z\le1.516)\\
&\approx0.935
\end{aligned}
\]

Đây là kết quả xấp xỉ theo chuẩn. Nếu cần độ chính xác cao, có thể tính trực tiếp xác suất nhị thức hoặc dùng phương pháp số thích hợp.

## 13. Xấp xỉ trung bình mẫu và khoảng tin cậy

Với các quan sát độc lập cùng phân phối có phương sai hữu hạn:

\[
\overline X_n\approx
N\left(\mu,\frac{\sigma^2}{n}\right)
\]

Sai số chuẩn của trung bình mẫu là:

\[
\boxed{\operatorname{SE}(\overline X_n)=\frac{\sigma}{\sqrt n}}
\]

Nếu \(\sigma\) chưa biết, trong thực hành ta thường thay bằng độ lệch chuẩn mẫu \(s\). Khi dữ liệu gốc chuẩn và phương sai chưa biết, thống kê Student \(t\) có vai trò chính xác trong suy luận mẫu nhỏ; khi mẫu lớn, CLT giải thích vì sao xấp xỉ chuẩn thường hữu ích trong nhiều tình huống.

Một khoảng tin cậy xấp xỉ mức \(1-\alpha\) cho \(\mu\), dựa trên CLT, có dạng:

\[
\boxed{
\overline X_n\pm z_{1-\alpha/2}
\frac{s}{\sqrt n}
}
\]

trong đó \(z_{1-\alpha/2}\) là phân vị của chuẩn tắc. Công thức này cần các điều kiện lấy mẫu và xấp xỉ thích hợp; không nên dùng máy móc khi dữ liệu phụ thuộc mạnh, ngoại lệ nghiêm trọng hoặc mẫu chưa đủ lớn.

### Ý nghĩa của tốc độ \(1/\sqrt n\)

Sai số chuẩn giảm theo căn bậc hai của kích thước mẫu:

| Thay đổi kích thước mẫu | Sai số chuẩn tương đối |
|---|---:|
| \(n\) | 1 |
| \(4n\) | \(1/2\) |
| \(9n\) | \(1/3\) |
| \(16n\) | \(1/4\) |

Muốn giảm sai số chuẩn còn một nửa, ta cần tăng kích thước mẫu lên bốn lần, nếu các điều kiện khác giữ nguyên.

## 14. Ứng dụng trong khoa học máy tính

### Đo hiệu năng hệ thống

Thời gian phản hồi của từng yêu cầu là một biến ngẫu nhiên. Khi lấy trung bình trên nhiều yêu cầu độc lập hoặc gần độc lập, CLT có thể giúp xấp xỉ phân phối của trung bình và định lượng sai số lấy mẫu.

Tuy nhiên, các yêu cầu liên tiếp thường có phụ thuộc do cache, tải hệ thống, hàng đợi hoặc hiệu ứng theo thời gian. Khi đó cần thiết kế lấy mẫu phù hợp hoặc dùng phương pháp dành cho dữ liệu phụ thuộc.

### Mô phỏng Monte Carlo

Giả sử ta ước lượng một đại lượng \(\theta=E[g(U)]\) bằng trung bình của \(n\) lần mô phỏng độc lập:

\[
\widehat\theta_n=\frac1n\sum_{i=1}^{n}g(U_i)
\]

Nếu \(g(U_i)\) độc lập cùng phân phối và có phương sai hữu hạn, CLT cho:

\[
\frac{\sqrt n(\widehat\theta_n-\theta)}{\sigma_g}
\xrightarrow{d}N(0,1)
\]

với \(\sigma_g^2=\operatorname{Var}(g(U))\). Kết quả giúp ước lượng sai số mô phỏng và xây dựng khoảng bất định cho ước lượng Monte Carlo.

### Kiểm thử tải và tỷ lệ lỗi

Nếu mỗi yêu cầu độc lập có xác suất lỗi \(p\), tổng số lỗi trong \(n\) yêu cầu có phân phối nhị thức. Khi các điều kiện xấp xỉ phù hợp, CLT giúp ước lượng xác suất số lỗi vượt ngưỡng.

Nếu lỗi xuất hiện theo cụm hoặc do một sự cố chung, giả thiết độc lập bị vi phạm; mô hình nhị thức và xấp xỉ CLT đơn giản có thể đánh giá thấp độ biến động.

### Tổng chi phí của nhiều tác vụ

Nếu chi phí của nhiều tác vụ độc lập có phương sai hữu hạn, tổng chi phí đã chuẩn hóa có thể gần chuẩn khi số tác vụ đủ lớn. Điều này hữu ích trong phân tích tải tổng hợp, ngân sách tài nguyên hoặc sai số cộng dồn.

## 15. Các yếu tố ảnh hưởng đến chất lượng xấp xỉ

### Độ lệch và độ nhọn của phân phối gốc

Phân phối gốc càng lệch hoặc có đuôi càng nặng, xấp xỉ chuẩn thường cần nhiều quan sát hơn. Với moment bậc ba tuyệt đối hữu hạn, bất đẳng thức Berry–Esseen cho một cận định lượng:

\[
\sup_x\left|F_{Z_n}(x)-\Phi(x)\right|
\le
C\frac{E[|X-\mu|^3]}{\sigma^3\sqrt n}
\]

trong đó \(C\) là một hằng số phổ quát. Công thức cho thấy sai số xấp xỉ giảm theo \(1/\sqrt n\) trong điều kiện đã nêu, nhưng hệ số còn phụ thuộc vào độ lệch chuẩn hóa của phân phối.

### Ngoại lệ và đuôi nặng

Một vài quan sát cực đoan có thể ảnh hưởng mạnh đến tổng hoặc trung bình, nhất là khi phân phối có đuôi nặng. Trước khi dùng CLT, cần hiểu nguồn gốc ngoại lệ và kiểm tra liệu phương sai có hữu hạn hay không.

### Kích thước mẫu

Quy tắc “\(n\ge30\) là đủ” chỉ là mẹo kinh nghiệm rất thô. Với dữ liệu gần chuẩn, mẫu nhỏ có thể đã cho xấp xỉ tốt; với phân phối lệch mạnh hoặc phụ thuộc, mẫu lớn hơn nhiều vẫn có thể chưa đủ hoặc định lý cổ điển không áp dụng.

### Mục tiêu xác suất

Xấp xỉ ở vùng trung tâm thường tốt trước vùng đuôi rất xa. Nếu câu hỏi tập trung vào một xác suất cực nhỏ, sai số tương đối có thể đáng kể dù sai số tuyệt đối nhìn có vẻ nhỏ. Cần chọn phương pháp tính phù hợp với mục tiêu.

## 16. Quy trình kiểm tra trước khi áp dụng CLT

1. **Xác định đại lượng:** cần xấp xỉ tổng, trung bình hay số lần thành công?
2. **Xác định cấu trúc dữ liệu:** các biến có độc lập không; có cùng phân phối không?
3. **Kiểm tra moment:** kỳ vọng và phương sai có hữu hạn không?
4. **Chọn phiên bản định lý:** CLT cổ điển cho biến iid; Lindeberg hoặc Lyapunov cho các biến độc lập không cùng phân phối; phiên bản chuyên biệt nếu có phụ thuộc.
5. **Chuẩn hóa đúng:** trừ kỳ vọng tổng và chia độ lệch chuẩn tổng, hoặc dùng sai số chuẩn của trung bình.
6. **Đánh giá mức xấp xỉ:** xem độ lệch, đuôi, ngoại lệ, kích thước mẫu và xác suất đuôi cần tính.
7. **Hiệu chỉnh liên tục:** cân nhắc khi xấp xỉ biến nguyên như nhị thức bằng chuẩn.
8. **Diễn giải kết quả:** nói rõ đây là xấp xỉ và nêu các giả thiết đã dùng.

## 17. Những lỗi thường gặp

- **Cho rằng dữ liệu gốc phải chuẩn:** CLT nói về tổng hoặc trung bình đã chuẩn hóa, không yêu cầu từng quan sát chuẩn.
- **Quên trừ kỳ vọng:** tử số phải được căn giữa trước khi chuẩn hóa.
- **Chia sai độ lệch chuẩn:** tổng dùng \(\sigma\sqrt n\); trung bình dùng \(\sigma/\sqrt n\).
- **Nhầm phương sai với độ lệch chuẩn:** phương sai của tổng là \(n\sigma^2\), độ lệch chuẩn là \(\sigma\sqrt n\).
- **Áp dụng khi phương sai vô hạn:** CLT cổ điển yêu cầu phương sai hữu hạn và dương.
- **Bỏ qua phụ thuộc:** quan sát có tương quan không tự động thỏa CLT iid.
- **Cho rằng \(n=30\) luôn đủ:** tốc độ hội tụ phụ thuộc phân phối và mục tiêu xác suất.
- **Nhầm hội tụ theo phân phối với hội tụ từng giá trị:** CLT không nói mỗi mẫu riêng lẻ tiến tới một số cố định.
- **Quên hiệu chỉnh liên tục:** khi xấp xỉ biến nguyên bằng biến liên tục, ranh giới \(k\) thường cần dịch 0.5.
- **Xem điều kiện Lyapunov là điều kiện cần:** Lyapunov là điều kiện đủ; không thỏa nó chưa chứng minh CLT thất bại.
- **Dùng xấp xỉ chuẩn cho xác suất đuôi mà không kiểm tra:** vùng đuôi có thể cần xấp xỉ chính xác hơn.

## 18. Tự kiểm tra

**Bài 1.** Phát biểu CLT cổ điển cho các biến ngẫu nhiên độc lập cùng phân phối cần những giả thiết moment nào?

Cần kỳ vọng hữu hạn và phương sai hữu hạn, dương:

\[
E[X_i]=\mu,\qquad0<\operatorname{Var}(X_i)=\sigma^2<\infty
\]

**Bài 2.** Nếu \(E[X_i]=5\), \(\operatorname{Var}(X_i)=9\), và các \(X_i\) độc lập cùng phân phối, phương sai của trung bình mẫu với \(n=36\) là bao nhiêu?

\[
\operatorname{Var}(\overline X)
=\frac9{36}=\boxed{0.25}
\]

Sai số chuẩn bằng \(0.5\).

**Bài 3.** Biểu thức chuẩn hóa nào dùng cho tổng \(S_n\)?

\[
Z_n=\frac{S_n-n\mu}{\sigma\sqrt n}
\]

**Bài 4.** CLT có yêu cầu từng biến \(X_i\) phải có phân phối chuẩn không?

Không. Các biến có thể là Bernoulli, đều, Poisson hoặc phân phối khác, miễn các giả thiết của phiên bản CLT đang dùng được thỏa.

**Bài 5.** Nếu \(X\sim\operatorname{Binomial}(100,0.5)\), kỳ vọng và phương sai là bao nhiêu?

\[
E[X]=100(0.5)=50
\]

\[
\operatorname{Var}(X)=100(0.5)(0.5)=25
\]

Xấp xỉ chuẩn là \(N(50,25)\), với điều kiện xấp xỉ phù hợp.

**Bài 6.** Khi xấp xỉ \(P(X\le20)\) cho biến nhị thức bằng chuẩn, ranh giới liên tục thường dùng là bao nhiêu?

Dùng hiệu chỉnh liên tục:

\[
P(X\le20)\approx P(Y\le20.5)
\]

**Bài 7.** Điều kiện Lyapunov có phải điều kiện cần để CLT đúng không?

Không. Đây là điều kiện đủ tiện dụng. Có thể CLT vẫn đúng dù điều kiện Lyapunov không thỏa; khi đó cần kiểm tra một điều kiện khác hoặc một định lý phù hợp.

**Bài 8.** Vì sao không thể tự động áp dụng CLT cổ điển cho các phép đo thời gian liên tiếp trên cùng một máy chủ?

Các phép đo có thể phụ thuộc do tải, cache, hàng đợi và trạng thái hệ thống. Cần đánh giá cấu trúc phụ thuộc hoặc dùng phương pháp lấy mẫu và định lý dành cho dữ liệu phụ thuộc.

Định lý giới hạn trung tâm giải thích vì sao tổng hoặc trung bình của nhiều đóng góp ngẫu nhiên có thể có phân phối gần chuẩn sau khi căn giữa và chuẩn hóa. Phiên bản cổ điển yêu cầu các biến độc lập cùng phân phối với phương sai hữu hạn, dương; các điều kiện Lindeberg và Lyapunov mở rộng kết quả cho một số dãy biến độc lập không cùng phân phối. Trong ứng dụng, phải kiểm tra tính độc lập, moment, cấu trúc lấy mẫu và chất lượng xấp xỉ trước khi dùng CLT để tính xác suất hoặc định lượng sai số.
