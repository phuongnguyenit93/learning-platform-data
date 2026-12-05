# Quan hệ xấp xỉ giữa các phân phối và điều kiện sử dụng

Trong bài toán xác suất, ta thường biết một mô hình chính xác nhưng việc tính xác suất từ mô hình đó có thể tốn thời gian hoặc khó tính với tham số lớn. Khi ấy, một phân phối khác có công thức đơn giản hơn có thể được dùng để **xấp xỉ** phân phối ban đầu. Ví dụ, phân phối Poisson xấp xỉ phân phối nhị thức khi sự kiện hiếm; phân phối chuẩn xấp xỉ phân phối nhị thức khi số phép thử đủ lớn; phân phối nhị thức xấp xỉ phân phối siêu bội khi lấy mẫu chỉ chiếm phần nhỏ của quần thể.

Việc chọn xấp xỉ cần dựa trên cơ chế sinh dữ liệu, các tham số và đại lượng cần tính. Một quy tắc kinh nghiệm như “tham số đủ lớn” không bảo đảm mọi xác suất đều được xấp xỉ tốt, đặc biệt ở phần đuôi phân phối. Bài học này trình bày các quan hệ xấp xỉ thường dùng, điều kiện áp dụng, hiệu chỉnh liên tục và cách kiểm tra kết quả.

## 1. Vì sao cần xấp xỉ phân phối?

Một phân phối xác suất mô tả quy luật của biến ngẫu nhiên. Nếu biết đúng phân phối, ta có thể tính xác suất, kỳ vọng, phương sai hoặc các xác suất đuôi. Tuy nhiên:

- Công thức chính xác có thể chứa hệ số tổ hợp rất lớn.
- Phép tính trực tiếp có thể gây tràn số hoặc mất độ chính xác.
- Cần tính nhiều giá trị xác suất cho các tham số lớn.
- Một mô hình đơn giản hơn có thể cho kết quả gần đúng đủ tốt cho mục tiêu phân tích.

Ví dụ, nếu \(X\sim\operatorname{Binomial}(n,p)\), xác suất đúng \(k\) lần thành công là:

\[
P(X=k)=\binom nkp^k(1-p)^{n-k}.
\]

Khi \(n\) lớn, tính hệ số nhị thức và lũy thừa có thể không thuận tiện. Trong một số điều kiện, ta có thể thay phân phối nhị thức bằng Poisson hoặc chuẩn để tính nhanh hơn.

**Xấp xỉ phân phối** có nghĩa là dùng một phân phối khác để ước lượng xác suất hoặc đặc trưng của phân phối gốc. Nó không làm hai phân phối trở thành giống hệt nhau.

## 2. Các phân phối cần nhớ

### 2.1. Phân phối nhị thức

Biến ngẫu nhiên \(X\) có phân phối nhị thức với \(n\) phép thử độc lập, mỗi phép thử thành công với xác suất \(p\):

\[
X\sim\operatorname{Binomial}(n,p).
\]

Hàm khối xác suất:

\[
P(X=k)=\binom nkp^k(1-p)^{n-k},
\quad k=0,1,\ldots,n.
\]

Kỳ vọng và phương sai:

\[
E[X]=np,\qquad
\operatorname{Var}(X)=np(1-p).
\]

Đặt \(q=1-p\) để viết gọn phương sai thành \(npq\).

### 2.2. Phân phối Poisson

Biến ngẫu nhiên \(Y\) có phân phối Poisson tham số \(\lambda>0\):

\[
Y\sim\operatorname{Poisson}(\lambda).
\]

Hàm khối xác suất:

\[
P(Y=k)=e^{-\lambda}\frac{\lambda^k}{k!},
\quad k=0,1,2,\ldots.
\]

Kỳ vọng và phương sai đều bằng \(\lambda\):

\[
E[Y]=\lambda,\qquad
\operatorname{Var}(Y)=\lambda.
\]

Poisson thường mô hình hóa số lần xuất hiện của sự kiện trong một khoảng thời gian, vùng không gian hoặc đơn vị quan sát khi các sự kiện tương đối hiếm và có cường độ trung bình ổn định.

### 2.3. Phân phối chuẩn

Biến ngẫu nhiên \(Z\) có phân phối chuẩn với trung bình \(\mu\) và phương sai \(\sigma^2\):

\[
Z\sim N(\mu,\sigma^2).
\]

Chuẩn hóa:

\[
W=\frac{Z-\mu}{\sigma}\sim N(0,1).
\]

Hàm phân phối tích lũy của chuẩn tắc được ký hiệu \(\Phi(z)\). Vì phân phối chuẩn liên tục còn nhị thức và Poisson rời rạc, khi xấp xỉ xác suất tại các số nguyên thường cần hiệu chỉnh liên tục.

### 2.4. Phân phối siêu bội

Xét quần thể có \(N\) phần tử, trong đó \(K\) phần tử thuộc loại cần đếm. Chọn ngẫu nhiên \(n\) phần tử **không hoàn lại**. Số phần tử thuộc loại cần đếm trong mẫu có phân phối siêu bội:

\[
X\sim\operatorname{Hypergeometric}(N,K,n).
\]

Hàm khối xác suất:

\[
P(X=k)=
\frac{\binom Kk\binom{N-K}{n-k}}{\binom Nn}.
\]

Đặt \(p=K/N\). Kỳ vọng và phương sai:

\[
E[X]=np,
\]

\[
\operatorname{Var}(X)
=np(1-p)\frac{N-n}{N-1}.
\]

Thừa số:

\[
\frac{N-n}{N-1}
\]

được gọi là hiệu chỉnh quần thể hữu hạn. Nó phản ánh việc lấy mẫu không hoàn lại làm các lần chọn phụ thuộc nhau.

## 3. Xấp xỉ nhị thức bằng Poisson

### 3.1. Điều kiện và công thức

Nếu:

- Số phép thử \(n\) lớn.
- Xác suất thành công \(p\) trong mỗi phép thử nhỏ.
- Tích \(\lambda=np\) ở mức hữu hạn và có thể tính được.

thì:

\[
\boxed{
\operatorname{Binomial}(n,p)
\approx
\operatorname{Poisson}(\lambda=np).
}
\]

Do đó:

\[
\boxed{
P(X=k)\approx e^{-np}\frac{(np)^k}{k!}.
}
\]

Ý tưởng là mỗi phép thử hiếm khi thành công, nhưng có nhiều phép thử; tổng số thành công có thể được mô tả gần đúng bằng số sự kiện trong một quá trình Poisson.

### 3.2. Vì sao tham số là \(np\)?

Phân phối nhị thức có kỳ vọng \(np\). Phân phối Poisson có kỳ vọng \(\lambda\). Chọn:

\[
\lambda=np
\]

giúp hai phân phối có cùng kỳ vọng. Khi \(p\) nhỏ, phương sai nhị thức:

\[
np(1-p)\approx np=\lambda,
\]

cũng gần bằng phương sai Poisson.

### 3.3. Quy tắc kinh nghiệm

Một hướng dẫn thường dùng là \(n\) khá lớn và \(p\) nhỏ, chẳng hạn \(n\ge100\), \(p\le0.05\), đồng thời \(\lambda=np\) không quá lớn. Đây chỉ là quy tắc kinh nghiệm, không phải điều kiện đủ cho mọi bài toán.

Độ chính xác còn phụ thuộc vào giá trị \(k\), xác suất đuôi cần tính và sai số chấp nhận được. Nếu \(p\) không nhỏ hoặc cần xác suất rất chính xác, nên dùng công thức nhị thức chính xác hoặc công cụ tính số ổn định.

### 3.4. Ví dụ: số gói tin bị mất

Một hệ thống gửi \(n=100\) gói tin độc lập. Mỗi gói có xác suất mất \(p=0.02\). Gọi \(X\) là số gói bị mất:

\[
X\sim\operatorname{Binomial}(100,0.02).
\]

Ta có:

\[
\lambda=np=100\cdot0.02=2.
\]

Xấp xỉ:

\[
X\approx\operatorname{Poisson}(2).
\]

Xác suất không có gói nào bị mất:

\[
P(X=0)\approx e^{-2}\approx0.1353.
\]

Xác suất có nhiều nhất một gói bị mất:

\[
\begin{aligned}
P(X\le1)
&\approx P(Y=0)+P(Y=1)\\
&=e^{-2}+2e^{-2}\\
&=3e^{-2}\\
&\approx0.4060.
\end{aligned}
\]

Đây là giá trị xấp xỉ. Nếu quyết định vận hành phụ thuộc vào sai số nhỏ, cần so sánh với xác suất nhị thức chính xác.

## 4. Xấp xỉ nhị thức bằng chuẩn

### 4.1. Điều kiện và công thức

Khi số phép thử đủ lớn và cả số lần thành công kỳ vọng lẫn số lần thất bại kỳ vọng đều đủ lớn:

\[
np\quad\text{và}\quad n(1-p)
\]

thì có thể dùng xấp xỉ chuẩn:

\[
\boxed{
\operatorname{Binomial}(n,p)
\approx N(np,np(1-p)).
}
\]

Trung bình và phương sai của phân phối chuẩn xấp xỉ được lấy bằng trung bình và phương sai của phân phối nhị thức.

Một quy tắc kinh nghiệm phổ biến yêu cầu:

\[
np\ge5,\qquad n(1-p)\ge5.
\]

Trong bài toán cần độ chính xác tốt hơn, thường dùng ngưỡng 10 hoặc lớn hơn. Đây không phải định lý bảo đảm sai số nhỏ cho mọi xác suất; cần xem xét độ lệch và vùng đuôi.

### 4.2. Hiệu chỉnh liên tục

Phân phối nhị thức chỉ nhận giá trị nguyên, còn phân phối chuẩn nhận mọi giá trị thực. Khi chuyển một xác suất rời rạc sang diện tích dưới đường cong chuẩn, dùng **hiệu chỉnh liên tục** \(0.5\).

Nếu \(X\) là biến nguyên và \(Y\) là biến chuẩn xấp xỉ, ta thường dùng:

| Xác suất rời rạc | Xấp xỉ liên tục |
|---|---|
| \(P(X\le k)\) | \(P(Y\le k+0.5)\) |
| \(P(X<k)\) | \(P(Y\le k-0.5)\) |
| \(P(X\ge k)\) | \(P(Y\ge k-0.5)\) |
| \(P(X>k)\) | \(P(Y\ge k+0.5)\) |
| \(P(a\le X\le b)\) | \(P(a-0.5\le Y\le b+0.5)\) |

Hiệu chỉnh này thường cải thiện xấp xỉ, nhất là với xác suất tích lũy hoặc khoảng nguyên.

### 4.3. Ví dụ: số lần thành công

Giả sử:

\[
X\sim\operatorname{Binomial}(100,0.5).
\]

Khi đó:

\[
\mu=np=50,\qquad
\sigma^2=np(1-p)=25,\qquad
\sigma=5.
\]

Ta muốn ước lượng:

\[
P(45\le X\le55).
\]

Dùng hiệu chỉnh liên tục:

\[
P(44.5\le Y\le55.5),
\qquad Y\sim N(50,25).
\]

Chuẩn hóa:

\[
P\left(
\frac{44.5-50}{5}\le W\le
\frac{55.5-50}{5}
\right)
=P(-1.1\le W\le1.1).
\]

Do đó:

\[
\begin{aligned}
P(45\le X\le55)
&\approx\Phi(1.1)-\Phi(-1.1)\\
&\approx0.7287.
\end{aligned}
\]

### 4.4. Khi nào không nên dùng xấp xỉ chuẩn cho nhị thức?

Không nên dựa vào xấp xỉ chuẩn đơn giản nếu:

- \(np\) quá nhỏ hoặc \(n(1-p)\) quá nhỏ.
- \(p\) rất gần 0 hoặc 1 làm phân phối lệch mạnh.
- Cần xác suất tại một giá trị hiếm ở đuôi.
- Sai số nhỏ có ảnh hưởng lớn đến quyết định.

Trong trường hợp \(p\) nhỏ và \(np\) vừa phải, xấp xỉ Poisson có thể phù hợp hơn.

## 5. Xấp xỉ Poisson bằng chuẩn

### 5.1. Điều kiện và công thức

Nếu:

\[
Y\sim\operatorname{Poisson}(\lambda)
\]

và \(\lambda\) đủ lớn, ta có thể dùng:

\[
\boxed{
Y\approx N(\lambda,\lambda).
}
\]

Phân phối Poisson có:

\[
E[Y]=\lambda,\qquad
\operatorname{Var}(Y)=\lambda.
\]

Khi \(\lambda\) tăng, phân phối Poisson bớt lệch phải và có hình dạng gần chuẩn hơn. Độ lệch chuẩn hóa của Poisson là \(1/\sqrt{\lambda}\), nên độ lệch giảm khi \(\lambda\) tăng.

### 5.2. Quy tắc kinh nghiệm và hiệu chỉnh liên tục

Ngưỡng \(\lambda\ge10\) thường được dùng như kiểm tra sơ bộ; \(\lambda\ge20\) hoặc lớn hơn thường cho xấp xỉ tốt hơn. Không có một ngưỡng duy nhất phù hợp cho mọi xác suất đuôi.

Vì Poisson rời rạc, nên vẫn áp dụng hiệu chỉnh liên tục. Ví dụ:

\[
P(Y\le k)\approx
P(Z\le k+0.5),
\quad Z\sim N(\lambda,\lambda).
\]

### 5.3. Ví dụ

Giả sử số yêu cầu đến trong một khoảng thời gian có phân phối:

\[
Y\sim\operatorname{Poisson}(100).
\]

Ta muốn ước lượng \(P(90\le Y\le110)\). Dùng:

\[
Z\sim N(100,100),\qquad \sigma=10.
\]

Hiệu chỉnh liên tục:

\[
P(89.5\le Z\le110.5).
\]

Chuẩn hóa:

\[
P(-1.05\le W\le1.05)
=\Phi(1.05)-\Phi(-1.05)
\approx0.7063.
\]

## 6. Xấp xỉ siêu bội bằng nhị thức

### 6.1. Cơ chế lấy mẫu

Phân phối siêu bội xuất hiện khi chọn mẫu **không hoàn lại** từ quần thể hữu hạn. Các lần chọn phụ thuộc nhau vì sau mỗi lần lấy, thành phần quần thể còn lại thay đổi.

Nếu quần thể lớn và cỡ mẫu nhỏ so với quần thể, ảnh hưởng của việc không hoàn lại sẽ nhỏ. Khi đó có thể xấp xỉ các lần chọn như độc lập:

\[
\boxed{
\operatorname{Hypergeometric}(N,K,n)
\approx
\operatorname{Binomial}\left(n,p=\frac KN\right).
}
\]

Trong đó \(p=K/N\) là tỷ lệ phần tử thuộc loại cần đếm trong quần thể.

### 6.2. Điều kiện sử dụng

Một quy tắc kinh nghiệm thường dùng là tỷ lệ lấy mẫu:

\[
\frac nN\le0.05
\]

(cỡ mẫu không quá 5% quần thể). Một số ngữ cảnh chấp nhận ngưỡng 10%, nhưng độ chính xác phụ thuộc yêu cầu và thành phần quần thể.

So sánh phương sai:

\[
\operatorname{Var}(X_{\text{hyper}})
=np(1-p)\frac{N-n}{N-1},
\]

trong khi:

\[
\operatorname{Var}(X_{\text{bin}})
=np(1-p).
\]

Khi \(n/N\) nhỏ, thừa số hiệu chỉnh quần thể hữu hạn gần 1, nên phương sai gần nhau. Nếu tỷ lệ lấy mẫu lớn, phân phối nhị thức có thể đánh giá độ phân tán quá cao so với siêu bội.

### 6.3. Ví dụ

Một kho có \(N=1000\) sản phẩm, trong đó \(K=200\) sản phẩm lỗi. Chọn ngẫu nhiên không hoàn lại \(n=20\) sản phẩm và đếm số sản phẩm lỗi \(X\).

Mô hình chính xác:

\[
X\sim\operatorname{Hypergeometric}(1000,200,20).
\]

Tỷ lệ lỗi:

\[
p=\frac{200}{1000}=0.2.
\]

Tỷ lệ lấy mẫu:

\[
\frac{20}{1000}=0.02=2\%.
\]

Vì tỷ lệ lấy mẫu nhỏ, có thể xấp xỉ:

\[
X\approx\operatorname{Binomial}(20,0.2).
\]

Cả hai có kỳ vọng:

\[
E[X]=20\cdot0.2=4.
\]

Phương sai nhị thức là:

\[
20\cdot0.2\cdot0.8=3.2.
\]

Phương sai siêu bội là:

\[
3.2\cdot\frac{980}{999}\approx3.139.
\]

Hai phương sai khá gần nhau, phù hợp với việc dùng nhị thức làm xấp xỉ sơ bộ.

## 7. Xấp xỉ siêu bội bằng chuẩn

Khi các số lượng kỳ vọng đủ lớn, có thể xấp xỉ trực tiếp phân phối siêu bội bằng chuẩn với cùng kỳ vọng và phương sai:

\[
\boxed{
X\approx N\left(
np,\ np(1-p)\frac{N-n}{N-1}
\right).
}
\]

Trong đó \(p=K/N\). Cần kiểm tra phân phối không quá lệch và cả số phần tử thuộc loại cần đếm lẫn không thuộc loại đó trong mẫu đều đủ lớn. Một kiểm tra sơ bộ là:

\[
np\ge5,\qquad n(1-p)\ge5,
\]

đồng thời phải xem xét hiệu chỉnh quần thể hữu hạn và vị trí của xác suất cần tính.

Vì biến siêu bội nhận giá trị nguyên, khi dùng chuẩn nên áp dụng hiệu chỉnh liên tục như với nhị thức.

Nếu tỷ lệ lấy mẫu lớn, không nên bỏ thừa số:

\[
\frac{N-n}{N-1}.
\]

Nếu \(n=N\), toàn bộ quần thể được chọn và số phần tử thuộc loại cần đếm bằng \(K\) một cách chắc chắn; phương sai bằng 0. Xấp xỉ chuẩn khi đó không phù hợp.

## 8. Bảng tổng hợp các quan hệ xấp xỉ

| Phân phối gốc | Phân phối xấp xỉ | Điều kiện điển hình | Tham số xấp xỉ |
|---|---|---|---|
| Nhị thức \(\operatorname{Bin}(n,p)\) | Poisson | \(n\) lớn, \(p\) nhỏ, \(np\) hữu hạn | \(\lambda=np\) |
| Nhị thức \(\operatorname{Bin}(n,p)\) | Chuẩn | \(np\) và \(n(1-p)\) đủ lớn | \(\mu=np,\ \sigma^2=np(1-p)\) |
| Poisson \(\operatorname{Pois}(\lambda)\) | Chuẩn | \(\lambda\) lớn | \(\mu=\lambda,\ \sigma^2=\lambda\) |
| Siêu bội \(\operatorname{Hyper}(N,K,n)\) | Nhị thức | Quần thể lớn, tỷ lệ lấy mẫu nhỏ | \(n,\ p=K/N\) |
| Siêu bội \(\operatorname{Hyper}(N,K,n)\) | Chuẩn | Số kỳ vọng hai loại đủ lớn, phân phối không quá lệch | \(\mu=np,\ \sigma^2=np(1-p)(N-n)/(N-1)\) |

Các ngưỡng trong bảng là hướng dẫn thực hành. Chúng không thay thế việc kiểm tra sai số theo bài toán cụ thể.

## 9. Cách chọn mô hình xấp xỉ

Có thể dùng quy trình sau:

1. **Xác định cơ chế sinh dữ liệu.** Các phép thử có độc lập không? Lấy mẫu có hoàn lại hay không? Biến đang đếm số lần thành công hay số sự kiện trong một khoảng?
2. **Viết phân phối chính xác trước.** Ví dụ nhị thức, siêu bội hoặc Poisson.
3. **Tính các tham số quan trọng.** Với nhị thức, tính \(np\) và \(n(1-p)\); với siêu bội, tính \(n/N\); với Poisson, xem \(\lambda\).
4. **Chọn xấp xỉ phù hợp.** Sự kiện hiếm gợi ý Poisson; số lần thành công và thất bại đều đủ lớn gợi ý chuẩn; tỷ lệ lấy mẫu nhỏ gợi ý nhị thức thay siêu bội.
5. **Dùng hiệu chỉnh liên tục** khi chuyển biến rời rạc sang chuẩn.
6. **Kiểm tra kết quả.** Xác suất phải thuộc \([0,1]\), các xác suất tích lũy phải không giảm và tham số trung bình/phương sai phải hợp lý.
7. **So sánh với mô hình chính xác** nếu có thể, nhất là khi kết quả ảnh hưởng đến quyết định quan trọng.

Không nên chọn phân phối chỉ vì công thức của nó dễ tính. Mô hình xấp xỉ phải phản ánh đúng cơ chế của phép thử.

## 10. Sai số và giới hạn của xấp xỉ

### 10.1. Xấp xỉ tốt ở vùng trung tâm chưa chắc tốt ở đuôi

Một phân phối chuẩn có thể mô tả khá tốt vùng quanh trung bình của phân phối nhị thức nhưng vẫn sai đáng kể với xác suất cực hiếm. Điều này quan trọng trong các bài toán độ tin cậy, an toàn và phát hiện sự cố.

### 10.2. Xấp xỉ không bảo toàn mọi đặc điểm

Hai phân phối có cùng kỳ vọng và phương sai vẫn có thể có hình dạng khác nhau, đặc biệt về độ lệch, miền giá trị và xác suất đuôi. Ví dụ:

- Nhị thức chỉ nhận giá trị từ 0 đến \(n\).
- Poisson nhận các số nguyên không âm không bị chặn trên.
- Chuẩn có thể nhận mọi giá trị thực, kể cả giá trị âm.

Vì vậy, xấp xỉ chuẩn cho biến đếm có thể gán một phần xác suất cho giá trị âm hoặc vượt miền hợp lệ. Khi phần xác suất này đáng kể, xấp xỉ không phù hợp.

### 10.3. Hiệu chỉnh liên tục không sửa được mọi sai số

Hiệu chỉnh \(0.5\) điều chỉnh khác biệt giữa miền rời rạc và liên tục, nhưng không khắc phục được độ lệch lớn hoặc tham số quá nhỏ.

### 10.4. Dùng công thức chính xác khi cần

Nếu \(n\) không lớn, có thể tính trực tiếp PMF hoặc CDF. Với tham số lớn, nên dùng hàm log-gamma, thuật toán số ổn định hoặc thư viện thống kê đã được kiểm chứng để tránh tràn số và sai số làm tròn.

## 11. Ví dụ chọn giữa Poisson và chuẩn cho nhị thức

Giả sử có \(n=200\) phép thử độc lập.

**Trường hợp A:** \(p=0.01\).

\[
np=2,\qquad n(1-p)=198.
\]

Số lần thành công kỳ vọng nhỏ, phân phối lệch phải. Xấp xỉ Poisson với \(\lambda=2\) thường phù hợp hơn xấp xỉ chuẩn đơn giản.

**Trường hợp B:** \(p=0.5\).

\[
np=100,\qquad n(1-p)=100.
\]

Cả hai số kỳ vọng đều lớn; xấp xỉ chuẩn:

\[
N(100,50)
\]

là lựa chọn tự nhiên. Khi tính xác suất trên các số nguyên, dùng hiệu chỉnh liên tục.

**Trường hợp C:** \(p=0.98\).

\[
np=196,\qquad n(1-p)=4.
\]

Số lần thất bại kỳ vọng nhỏ. Xấp xỉ chuẩn có thể kém vì phân phối lệch về phía biên trên. Có thể xét số lần thất bại \(Y=n-X\), khi đó \(Y\sim\operatorname{Binomial}(200,0.02)\), rồi dùng xấp xỉ Poisson với tham số \(4\) nếu độ chính xác yêu cầu cho phép.

Ví dụ này cho thấy cần xem cả hai phía \(np\) và \(n(1-p)\), không chỉ nhìn vào \(n\).

## 12. Những lỗi thường gặp

| Lỗi | Vì sao sai | Cách khắc phục |
|---|---|---|
| Dùng Poisson cho nhị thức chỉ vì \(n\) lớn | Cần thêm \(p\) nhỏ và \(\lambda=np\) phù hợp | Kiểm tra cả \(n,p,np\) |
| Dùng chuẩn cho nhị thức chỉ vì \(n\) lớn | Nếu \(p\) gần 0 hoặc 1, phân phối có thể lệch mạnh | Kiểm tra \(np\) và \(n(1-p)\) |
| Quên hiệu chỉnh liên tục | Biến rời rạc bị thay bằng biến liên tục | Điều chỉnh biên thêm hoặc bớt 0.5 |
| Dùng Poisson với tham số sai | Poisson xấp xỉ nhị thức dùng \(\lambda=np\) | Tính đúng tích \(np\) |
| Xấp xỉ siêu bội bằng nhị thức khi lấy mẫu lớn | Phụ thuộc do không hoàn lại đáng kể | Kiểm tra tỷ lệ \(n/N\) và hệ số hiệu chỉnh |
| Bỏ hiệu chỉnh quần thể hữu hạn trong phương sai siêu bội | Đánh giá sai độ phân tán | Giữ \((N-n)/(N-1)\) khi dùng chuẩn |
| Cho rằng cùng kỳ vọng và phương sai nghĩa là cùng phân phối | Hình dạng và đuôi vẫn có thể khác | Xem miền giá trị, độ lệch và sai số mục tiêu |
| Dùng xấp xỉ trung tâm cho xác suất cực hiếm | Sai số tương đối ở đuôi có thể lớn | Dùng công thức chính xác hoặc phương pháp đuôi chuyên biệt |
| Xem các ngưỡng 5, 10 hay 100 là định luật | Đây là quy tắc kinh nghiệm | Đánh giá theo độ chính xác cần thiết |
| Bỏ qua cơ chế lấy mẫu | Có hoàn lại và không hoàn lại tạo phụ thuộc khác nhau | Mô hình hóa cơ chế trước khi chọn phân phối |

## 13. Bài tập tự kiểm tra

**Câu 1.** Khi nào có thể xấp xỉ \(\operatorname{Binomial}(n,p)\) bằng \(\operatorname{Poisson}(\lambda)\)? Tham số \(\lambda\) bằng bao nhiêu?

**Câu 2.** Một hệ thống thực hiện 500 phép thử độc lập, mỗi phép có xác suất lỗi 0.004. Chọn phân phối xấp xỉ để mô hình hóa số lỗi và xác định tham số.

**Câu 3.** Nêu điều kiện kinh nghiệm để xấp xỉ nhị thức bằng chuẩn và viết trung bình, phương sai của phân phối chuẩn xấp xỉ.

**Câu 4.** Nếu \(X\) là biến nhị thức, viết xấp xỉ có hiệu chỉnh liên tục cho \(P(X\le k)\).

**Câu 5.** Khi nào có thể xấp xỉ phân phối siêu bội bằng nhị thức? Giải thích vai trò của \(n/N\).

**Câu 6.** Viết phương sai chính xác của phân phối siêu bội và so sánh với phương sai nhị thức xấp xỉ.

**Câu 7.** Một biến Poisson có tham số \(\lambda=64\). Viết phân phối chuẩn xấp xỉ và độ lệch chuẩn.

**Câu 8.** Vì sao xấp xỉ chuẩn có thể không phù hợp khi \(p\) rất gần 0?

### Gợi ý đáp án

1. Khi \(n\) lớn, \(p\) nhỏ và \(np\) hữu hạn; \(\lambda=np\).
2. \(n=500,p=0.004\), nên \(\lambda=np=2\). Có thể dùng \(\operatorname{Poisson}(2)\) làm xấp xỉ.
3. Kiểm tra \(np\ge5\) và \(n(1-p)\ge5\) (ngưỡng 10 thường thận trọng hơn); dùng \(N(np,np(1-p))\).
4. \(P(X\le k)\approx P(Y\le k+0.5)\), với \(Y\sim N(np,np(1-p))\).
5. Khi quần thể lớn và tỷ lệ lấy mẫu \(n/N\) nhỏ; việc không hoàn lại khi đó chỉ gây phụ thuộc yếu.
6. \(\operatorname{Var}(X)=np(1-p)(N-n)/(N-1)\); phương sai nhị thức là \(np(1-p)\), lớn hơn do bỏ qua hiệu chỉnh quần thể hữu hạn.
7. \(Y\approx N(64,64)\), độ lệch chuẩn \(\sigma=8\).
8. Số lần thành công kỳ vọng \(np\) có thể quá nhỏ, phân phối lệch phải và tập trung gần 0; chuẩn đối xứng có thể gán xác suất đáng kể cho giá trị âm.

## Kết luận

Các quan hệ xấp xỉ phổ biến gồm nhị thức sang Poisson khi \(n\) lớn và \(p\) nhỏ, nhị thức sang chuẩn khi cả \(np\) và \(n(1-p)\) đủ lớn, Poisson sang chuẩn khi \(\lambda\) lớn, và siêu bội sang nhị thức khi tỷ lệ lấy mẫu từ quần thể nhỏ. Khi dùng chuẩn cho biến rời rạc, hiệu chỉnh liên tục thường giúp cải thiện kết quả. Các ngưỡng tham số chỉ là hướng dẫn; cần xét cơ chế lấy mẫu, độ lệch, vùng xác suất cần tính và sai số chấp nhận được. Nếu độ chính xác quan trọng hoặc xác suất nằm ở đuôi, hãy đối chiếu với phân phối chính xác hoặc phương pháp số ổn định.
