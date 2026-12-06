# Luật số lớn và ý nghĩa của trung bình mẫu

Khi đo thời gian phản hồi của một dịch vụ, chạy mô phỏng ngẫu nhiên hoặc kiểm tra độ tin cậy của hệ thống, mỗi lần quan sát có thể cho một kết quả khác nhau. Một lần chạy mất 80 ms, lần khác mất 110 ms; một phép thử có thể thành công, phép thử tiếp theo có thể thất bại. Dù từng kết quả dao động, trung bình của nhiều quan sát thường ổn định hơn và tiến gần đến giá trị kỳ vọng của mô hình.

**Luật số lớn** (law of large numbers, LLN) mô tả hiện tượng này. Khi số quan sát tăng, trung bình mẫu hội tụ về kỳ vọng của biến ngẫu nhiên dưới những điều kiện thích hợp. Luật số lớn là nền tảng để dùng dữ liệu thực nghiệm ước lượng đại lượng lý thuyết, đánh giá thuật toán ngẫu nhiên và giải thích vì sao mô phỏng cần đủ nhiều lần chạy.

## 1. Từ quan sát riêng lẻ đến trung bình mẫu

Giả sử ta thực hiện một phép đo ngẫu nhiên nhiều lần. Gọi:

\[
X_1,X_2,\ldots,X_n
\]

là các giá trị thu được. **Trung bình mẫu** (sample mean) sau \(n\) quan sát được định nghĩa:

\[
\boxed{
\overline X_n=\frac{X_1+X_2+\cdots+X_n}{n}
}
\]

Ví dụ, thời gian phản hồi (ms) của năm yêu cầu là:

\[
80,\ 100,\ 90,\ 110,\ 120.
\]

Trung bình mẫu:

\[
\overline X_5
=\frac{80+100+90+110+120}{5}
=100\text{ ms}.
\]

Trung bình mẫu tóm tắt vị trí trung tâm của các quan sát. Nó không cho biết toàn bộ độ phân tán: hai tập dữ liệu có thể cùng trung bình 100 ms nhưng một tập tập trung quanh 100 ms, còn tập kia có nhiều giá trị rất nhỏ và rất lớn.

### 1.1. Kỳ vọng của từng quan sát

Giả sử mỗi \(X_i\) có cùng kỳ vọng hữu hạn:

\[
E[X_i]=\mu.
\]

Kỳ vọng \(\mu\) là trung bình theo mô hình xác suất. Nó được tính từ phân phối của biến ngẫu nhiên, không phải từ một mẫu cụ thể.

Do tính tuyến tính của kỳ vọng:

\[
\begin{aligned}
E[\overline X_n]
&=E\left[\frac1n\sum_{i=1}^nX_i\right]\\
&=\frac1n\sum_{i=1}^nE[X_i]\\
&=\frac1n(n\mu)\\
&=\mu.
\end{aligned}
\]

Vì vậy, trung bình mẫu là một ước lượng không chệch của kỳ vọng \(\mu\), miễn là các kỳ vọng tồn tại và bằng nhau. Kết quả này không cần giả thiết độc lập.

### 1.2. Trung bình mẫu không phải một kết quả riêng lẻ

Mỗi quan sát \(X_i\) có thể nằm xa \(\mu\). Trung bình mẫu kết hợp nhiều quan sát nên những dao động có xu hướng bù trừ nhau trong các điều kiện của luật số lớn.

Không nên hiểu rằng:

- Mỗi quan sát sẽ tiến gần đến \(\mu\).
- Trung bình mẫu luôn bằng \(\mu\) sau một số lần cố định.
- Trung bình mẫu phải tiến gần \(\mu\) một cách đơn điệu sau mỗi lần thêm dữ liệu.

Luật số lớn là phát biểu về hành vi giới hạn của trung bình khi số quan sát tăng.

## 2. Giả thiết thường dùng

Một mô hình chuẩn để phát biểu luật số lớn là dãy biến ngẫu nhiên độc lập và cùng phân phối (independent and identically distributed, i.i.d.):

\[
X_1,X_2,\ldots
\]

Các điều kiện gồm:

1. **Độc lập:** kết quả của một quan sát không làm thay đổi phân phối của các quan sát khác.
2. **Cùng phân phối:** mỗi \(X_i\) có cùng phân phối xác suất.
3. **Kỳ vọng hữu hạn:** tồn tại \(\mu=E[X_i]\).

Tùy phiên bản của luật số lớn, điều kiện moment có thể khác nhau. Phiên bản yếu với chứng minh Chebyshev dưới đây giả sử phương sai hữu hạn. Một dạng chuẩn của luật mạnh yêu cầu \(E[|X_i|]<\infty\).

Trong ứng dụng, cần kiểm tra cơ chế thu thập dữ liệu. Ví dụ, các lần đo thời gian phản hồi liên tiếp có thể phụ thuộc do tải hệ thống, cache, kết nối mạng hoặc trạng thái máy chủ. Khi đó giả thiết i.i.d. có thể không phù hợp.

## 3. Luật số lớn yếu

**Luật số lớn yếu** (weak law of large numbers, WLLN) phát biểu rằng trung bình mẫu hội tụ về kỳ vọng theo xác suất.

Giả sử \(X_1,X_2,\ldots\) độc lập, cùng phân phối, có:

\[
E[X_i]=\mu,\qquad
\operatorname{Var}(X_i)=\sigma^2<\infty.
\]

Khi đó, với mọi \(\varepsilon>0\):

\[
\boxed{
\lim_{n\to\infty}
P\left(|\overline X_n-\mu|\ge\varepsilon\right)=0.
}
\]

Ký hiệu hội tụ theo xác suất:

\[
\boxed{\overline X_n\xrightarrow{P}\mu}.
\]

Ý nghĩa: với một sai lệch \(\varepsilon\) cố định, xác suất trung bình mẫu lệch khỏi kỳ vọng ít nhất \(\varepsilon\) tiến về 0 khi số quan sát tăng.

### 3.1. Diễn giải bằng ngôn ngữ thông thường

Nếu ta thu thập ngày càng nhiều quan sát i.i.d. có kỳ vọng hữu hạn, thì khả năng trung bình mẫu nằm cách kỳ vọng một khoảng đáng kể sẽ ngày càng nhỏ.

Ví dụ, nếu xác suất một yêu cầu thành công là \(p\), tỷ lệ thành công trong \(n\) yêu cầu độc lập sẽ có xu hướng gần \(p\) khi \(n\) lớn.

Luật số lớn không nói trước chính xác trung bình của một mẫu hữu hạn sẽ là bao nhiêu. Nó mô tả xác suất sai lệch lớn giảm như thế nào trong giới hạn.

## 4. Chứng minh luật số lớn yếu bằng bất đẳng thức Chebyshev

Ta có:

\[
\overline X_n=\frac1n\sum_{i=1}^{n}X_i.
\]

Do các \(X_i\) độc lập và cùng phương sai \(\sigma^2\):

\[
\begin{aligned}
\operatorname{Var}(\overline X_n)
&=\operatorname{Var}\left(\frac1n\sum_{i=1}^{n}X_i\right)\\
&=\frac1{n^2}\sum_{i=1}^{n}\operatorname{Var}(X_i)\\
&=\frac1{n^2}\cdot n\sigma^2\\
&=\boxed{\frac{\sigma^2}{n}}.
\end{aligned}
\]

Ở bước thứ hai, các hiệp phương sai bằng 0 vì các biến độc lập.

Bất đẳng thức Chebyshev cho biến ngẫu nhiên có phương sai hữu hạn:

\[
P(|Y-E[Y]|\ge\varepsilon)
\le\frac{\operatorname{Var}(Y)}{\varepsilon^2}.
\]

Áp dụng với \(Y=\overline X_n\), đồng thời \(E[\overline X_n]=\mu\):

\[
\begin{aligned}
P(|\overline X_n-\mu|\ge\varepsilon)
&\le
\frac{\operatorname{Var}(\overline X_n)}{\varepsilon^2}\\
&=\frac{\sigma^2}{n\varepsilon^2}.
\end{aligned}
\]

Với \(\sigma^2\) và \(\varepsilon>0\) cố định:

\[
\lim_{n\to\infty}\frac{\sigma^2}{n\varepsilon^2}=0.
\]

Do xác suất luôn không âm, ta suy ra:

\[
\boxed{
\lim_{n\to\infty}
P(|\overline X_n-\mu|\ge\varepsilon)=0.
}
\]

Đó là luật số lớn yếu trong trường hợp i.i.d. có phương sai hữu hạn.

## 5. Tốc độ giảm của sai lệch theo cận Chebyshev

Cận vừa chứng minh cho ta:

\[
\boxed{
P(|\overline X_n-\mu|\ge\varepsilon)
\le\frac{\sigma^2}{n\varepsilon^2}.
}
\]

Với sai lệch cho phép \(\varepsilon\) cố định, cận trên giảm theo \(1/n\). Nếu muốn cận xác suất sai lệch không quá \(\delta\), có thể chọn \(n\) thỏa:

\[
\frac{\sigma^2}{n\varepsilon^2}\le\delta.
\]

Suy ra điều kiện đủ:

\[
\boxed{
n\ge\frac{\sigma^2}{\delta\varepsilon^2}.
}
\]

Đây là một cận bảo thủ vì bất đẳng thức Chebyshev không phải lúc nào cũng chặt. Nó cho một bảo đảm tổng quát khi biết phương sai, không nhất thiết cho số mẫu nhỏ nhất cần thiết trong thực tế.

### 5.1. Ví dụ tính số mẫu theo cận

Giả sử độ lệch chuẩn của một phép đo là \(\sigma=10\), muốn:

\[
P(|\overline X_n-\mu|\ge2)\le0.05.
\]

Theo Chebyshev, cần:

\[
n\ge\frac{10^2}{0.05\cdot2^2}
=\frac{100}{0.2}=500.
\]

Vậy \(n=500\) là một lựa chọn đủ để cận Chebyshev không vượt 0.05. Điều này không có nghĩa 500 là số mẫu tối thiểu, cũng không có nghĩa xác suất thực tế đúng bằng 0.05.

## 6. Ví dụ: tỷ lệ thành công là trung bình mẫu Bernoulli

Giả sử một yêu cầu có xác suất thành công \(p\). Đặt:

\[
X_i=
\begin{cases}
1,&\text{yêu cầu }i\text{ thành công},\\
0,&\text{yêu cầu }i\text{ thất bại}.
\end{cases}
\]

Nếu các lần thử độc lập và cùng xác suất thành công \(p\), thì:

\[
X_i\sim\operatorname{Bernoulli}(p).
\]

Trung bình mẫu:

\[
\overline X_n=\frac1n\sum_{i=1}^{n}X_i
\]

chính là tỷ lệ yêu cầu thành công trong \(n\) lần thử.

Ta có:

\[
E[X_i]=p,\qquad
\operatorname{Var}(X_i)=p(1-p).
\]

Do đó:

\[
E[\overline X_n]=p,
\qquad
\operatorname{Var}(\overline X_n)=\frac{p(1-p)}n.
\]

Theo luật số lớn:

\[
\boxed{\overline X_n\xrightarrow{P}p}.
\]

Tỷ lệ thành công thực nghiệm tiến gần xác suất thành công \(p\) khi số lần thử tăng.

### 6.1. Ví dụ số

Giả sử xác suất thành công là \(p=0.6\). Với \(n=1000\) phép thử:

\[
E[\overline X_{1000}]=0.6,
\]

và:

\[
\operatorname{Var}(\overline X_{1000})
=\frac{0.6\cdot0.4}{1000}
=0.00024.
\]

Độ lệch chuẩn của tỷ lệ mẫu:

\[
\sqrt{0.00024}\approx0.0155.
\]

Theo Chebyshev:

\[
\begin{aligned}
P(|\overline X_{1000}-0.6|\ge0.05)
&\le\frac{0.00024}{0.05^2}\\
&=0.096.
\end{aligned}
\]

Cận 0.096 bảo đảm xác suất sai lệch ít nhất 0.05 không vượt quá 9.6%. Đây là cận trên, không phải giá trị xác suất chính xác.

## 7. Luật số lớn mạnh

**Luật số lớn mạnh** (strong law of large numbers, SLLN) đưa ra kết luận mạnh hơn luật yếu. Với dãy \(X_1,X_2,\ldots\) độc lập, cùng phân phối và có kỳ vọng tuyệt đối hữu hạn:

\[
E[|X_1|]<\infty,\qquad E[X_1]=\mu,
\]

thì:

\[
\boxed{
P\left(
\lim_{n\to\infty}\overline X_n=\mu
\right)=1.
}
\]

Ký hiệu:

\[
\boxed{\overline X_n\xrightarrow{\text{a.s.}}\mu}.
\]

“Hầu chắc chắn” (almost surely, a.s.) có nghĩa tập các chuỗi kết quả mà trung bình mẫu không hội tụ về \(\mu\) có xác suất bằng 0.

### 7.1. Khác biệt giữa hội tụ theo xác suất và hầu chắc chắn

- **Hội tụ theo xác suất:** với mỗi sai lệch cố định \(\varepsilon>0\), xác suất trung bình mẫu nằm ngoài khoảng \((\mu-\varepsilon,\mu+\varepsilon)\) tiến về 0.
- **Hội tụ hầu chắc chắn:** với xác suất 1, một chuỗi thực hiện vô hạn phép thử có trung bình mẫu thực sự hội tụ về \(\mu\).

Hội tụ hầu chắc chắn kéo theo hội tụ theo xác suất. Chiều ngược lại nói chung không đúng nếu không có điều kiện bổ sung.

Luật mạnh nói về hành vi của gần như mọi chuỗi quan sát vô hạn; luật yếu nói về xác suất sai lệch ở từng cỡ mẫu \(n\).

## 8. Vì sao trung bình mẫu ổn định hơn?

Giả sử các quan sát độc lập, cùng phương sai hữu hạn \(\sigma^2\). Phương sai trung bình mẫu là:

\[
\operatorname{Var}(\overline X_n)=\frac{\sigma^2}{n}.
\]

Khi \(n\) tăng, phương sai giảm. Độ lệch chuẩn của trung bình mẫu là:

\[
\operatorname{SD}(\overline X_n)=\frac{\sigma}{\sqrt n}.
\]

Điều này cho thấy:

- Tăng số mẫu lên 4 lần làm độ lệch chuẩn của trung bình giảm còn một nửa.
- Tăng số mẫu lên 100 lần làm độ lệch chuẩn giảm còn một phần mười.
- Muốn giảm độ lệch chuẩn xuống một nửa, thường cần tăng số mẫu lên 4 lần.

Các quan hệ này giả sử quan sát độc lập và có cùng phương sai hữu hạn. Chúng mô tả độ phân tán của trung bình mẫu, không bảo đảm mỗi mẫu mới sẽ gần kỳ vọng hơn mẫu trước.

## 9. Luật số lớn và định lý giới hạn trung tâm

Luật số lớn thường được học cùng **định lý giới hạn trung tâm** (central limit theorem, CLT), nhưng hai kết quả trả lời hai câu hỏi khác nhau.

| Nội dung | Luật số lớn | Định lý giới hạn trung tâm |
|---|---|---|
| Câu hỏi | Trung bình mẫu tiến về đâu? | Trung bình mẫu dao động quanh kỳ vọng theo hình dạng nào? |
| Kết luận điển hình | \(\overline X_n\to\mu\) | \(\frac{\overline X_n-\mu}{\sigma/\sqrt n}\) gần chuẩn tắc |
| Ý nghĩa | Bảo đảm tính ổn định khi cỡ mẫu tăng | Mô tả phân phối xấp xỉ của sai số đã chuẩn hóa |
| Ứng dụng | Ước lượng trung bình bằng dữ liệu | Xấp xỉ xác suất, sai số chuẩn và khoảng tin cậy |

Với các biến i.i.d. có kỳ vọng \(\mu\) và phương sai hữu hạn \(\sigma^2>0\), CLT cổ điển phát biểu:

\[
\frac{\sum_{i=1}^{n}X_i-n\mu}{\sigma\sqrt n}
\xrightarrow{d}N(0,1).
\]

Tương đương:

\[
\frac{\overline X_n-\mu}{\sigma/\sqrt n}
\xrightarrow{d}N(0,1).
\]

Luật số lớn cho biết sai lệch chưa chuẩn hóa có xu hướng về 0; CLT mô tả quy luật xấp xỉ của sai lệch sau khi chia cho độ lệch chuẩn \(\sigma/\sqrt n\).

## 10. Ứng dụng trong mô phỏng Monte Carlo

Phương pháp Monte Carlo ước lượng một đại lượng bằng trung bình của các mẫu ngẫu nhiên.

Giả sử cần tính:

\[
\mu=E[f(U)],
\]

trong đó \(U\) được lấy từ một phân phối đã biết. Sinh các mẫu độc lập:

\[
U_1,U_2,\ldots,U_n
\]

và tính:

\[
\boxed{
\widehat\mu_n=\frac1n\sum_{i=1}^{n}f(U_i).
}
\]

Nếu \(f(U_i)\) có kỳ vọng hữu hạn và các mẫu được sinh độc lập cùng phân phối, luật số lớn cho:

\[
\widehat\mu_n\xrightarrow{P}\mu
\]

(và theo điều kiện của luật mạnh, hội tụ hầu chắc chắn).

Ví dụ, để ước lượng xác suất một điểm ngẫu nhiên rơi vào một vùng \(A\), đặt:

\[
X_i=\mathbf1_{\{U_i\in A\}}.
\]

Khi đó:

\[
\widehat p_n=\frac1n\sum_{i=1}^{n}X_i
\]

là tỷ lệ mẫu rơi vào \(A\), và hội tụ về \(P(U\in A)\).

### 10.1. Mã giả Monte Carlo

~~~text
sum = 0
for i = 1 .. n:
    sample = draw_random_sample()
    sum += evaluate(sample)

estimate = sum / n
return estimate
~~~

Luật số lớn giải thích vì sao ước lượng này có thể tiến gần kỳ vọng khi tăng số mẫu. Nó không tự cho biết cỡ mẫu cần thiết để đạt một sai số cụ thể; muốn có bảo đảm hữu hạn cần thêm thông tin về phương sai, giới hạn của biến hoặc một bất đẳng thức tập trung.

## 11. Ứng dụng trong đo hiệu năng hệ thống

Giả sử ta đo thời gian phản hồi của một dịch vụ qua nhiều yêu cầu. Gọi \(X_i\) là thời gian phản hồi của yêu cầu thứ \(i\). Nếu các quan sát có cùng phân phối và thỏa điều kiện thích hợp, trung bình mẫu:

\[
\overline X_n=\frac1n\sum_{i=1}^{n}X_i
\]

ước lượng thời gian phản hồi trung bình của mô hình.

Tuy nhiên, dữ liệu hiệu năng thực tế có thể phụ thuộc:

- Các yêu cầu đến theo cụm trong một đợt tải.
- Cache làm thay đổi thời gian của các yêu cầu sau.
- Máy chủ nóng lên hoặc thay đổi trạng thái.
- Tải nền thay đổi theo thời gian.
- Các phép đo có xu hướng theo chuỗi thời gian.

Nếu dữ liệu phụ thuộc mạnh, công thức phương sai \(\sigma^2/n\) không còn đúng nói chung. Trung bình vẫn có thể hội tụ dưới một số điều kiện phụ thuộc, nhưng cần dùng định lý phù hợp với cấu trúc dữ liệu thay vì áp dụng máy móc phiên bản i.i.d.

## 12. Điều gì xảy ra nếu giả thiết không được thỏa mãn?

### 12.1. Quan sát phụ thuộc

Nếu các \(X_i\) phụ thuộc, ta có:

\[
\operatorname{Var}(\overline X_n)
=\frac1{n^2}
\left(
\sum_{i=1}^{n}\operatorname{Var}(X_i)
+2\sum_{i<j}\operatorname{Cov}(X_i,X_j)
\right).
\]

Các hiệp phương sai có thể làm phương sai trung bình mẫu giảm chậm hơn \(1/n\), hoặc trong một số cấu trúc còn khiến trung bình không hội tụ như mong đợi.

### 12.2. Phân phối thay đổi theo thời gian

Nếu \(E[X_i]\) thay đổi theo \(i\), trung bình mẫu có thể tiến về trung bình của các kỳ vọng theo một giới hạn phù hợp, chứ không nhất thiết về một giá trị \(\mu\) cố định. Chẳng hạn hệ thống thay đổi cấu hình giữa quá trình đo thì dữ liệu trước và sau thay đổi không còn cùng phân phối.

### 12.3. Kỳ vọng không hữu hạn

Các dạng luật số lớn chuẩn cần giả thiết moment thích hợp. Nếu kỳ vọng không tồn tại hoặc không hữu hạn, không thể kết luận trung bình mẫu hội tụ về một kỳ vọng hữu hạn như trong phát biểu trên.

### 12.4. Ngoại lệ hiếm và đuôi nặng

Một số phân phối có đuôi rất nặng. Dữ liệu hữu hạn có thể chưa quan sát được các giá trị cực lớn, khiến trung bình mẫu biến động mạnh. Dù luật mạnh vẫn áp dụng khi \(E[|X|]<\infty\), tốc độ hội tụ có thể chậm và các cận dựa trên phương sai không dùng được nếu phương sai vô hạn.

## 13. Các bảo đảm sai số hữu hạn cho dữ liệu bị chặn

Nếu \(X_1,\ldots,X_n\) độc lập, cùng phân phối và luôn nằm trong đoạn \([a,b]\), bất đẳng thức Hoeffding cho:

\[
P(|\overline X_n-\mu|\ge\varepsilon)
\le
2\exp\left(
-\frac{2n\varepsilon^2}{(b-a)^2}
\right).
\]

Cận này giảm theo hàm mũ của \(n\), mạnh hơn cận \(1/n\) của Chebyshev trong trường hợp biến bị chặn. Nó hữu ích khi cần xác định số mẫu đủ để xác suất sai lệch vượt ngưỡng nhỏ hơn một mức cho trước.

Từ:

\[
2\exp\left(
-\frac{2n\varepsilon^2}{(b-a)^2}
\right)\le\delta
\]

ta có thể chọn:

\[
\boxed{
n\ge\frac{(b-a)^2}{2\varepsilon^2}
\ln\frac2\delta.
}
\]

Đây là một điều kiện đủ theo Hoeffding, không phải số mẫu tối thiểu. Nếu biến không bị chặn hoặc dữ liệu không độc lập, không được áp dụng cận này mà không có định lý thay thế.

## 14. Cách đọc một kết quả trung bình mẫu

Khi báo cáo trung bình từ dữ liệu, cần nêu:

1. **Đại lượng đo:** mỗi \(X_i\) biểu diễn gì và dùng đơn vị nào.
2. **Cỡ mẫu:** có bao nhiêu quan sát \(n\).
3. **Cơ chế lấy mẫu:** quan sát có độc lập, cùng phân phối hay không.
4. **Trung bình mẫu:** giá trị \(\overline X_n\) tính được.
5. **Độ biến thiên:** phương sai, độ lệch chuẩn hoặc sai số chuẩn nếu có thể ước lượng hợp lý.
6. **Giới hạn:** các giả thiết, dữ liệu thiếu, ngoại lệ hoặc thay đổi theo thời gian.

Chỉ báo cáo trung bình mà không có cỡ mẫu và độ phân tán có thể khiến người đọc đánh giá sai độ tin cậy của kết quả.

## 15. Những lỗi thường gặp

| Lỗi | Vì sao sai | Cách khắc phục |
|---|---|---|
| Cho rằng trung bình mẫu bằng kỳ vọng với mọi mẫu | \(E[\overline X_n]=\mu\) là đẳng thức về kỳ vọng, không phải từng giá trị quan sát | Phân biệt kỳ vọng của ước lượng với giá trị mẫu |
| Nghĩ mọi quan sát tiến về kỳ vọng | LLN nói về trung bình mẫu | Xét \(\overline X_n\), không xét từng \(X_i\) |
| Cho rằng trung bình mẫu luôn tiến gần đều đặn | Các mẫu liên tiếp vẫn có thể dao động | Hiểu hội tụ là tính chất giới hạn |
| Áp dụng cận \(\sigma^2/n\) khi quan sát phụ thuộc | Công thức bỏ qua các hiệp phương sai | Kiểm tra độc lập hoặc tính hiệp phương sai |
| Dùng luật i.i.d. cho dữ liệu có phân phối thay đổi | Không còn cùng một kỳ vọng cố định | Mô hình hóa sự thay đổi hoặc chia giai đoạn |
| Nhầm luật số lớn với định lý giới hạn trung tâm | Một định lý nói về hội tụ về kỳ vọng, định lý kia nói về phân phối sai số chuẩn hóa | Xác định câu hỏi cần trả lời |
| Coi cận Chebyshev là xác suất chính xác | Chebyshev chỉ cho cận trên | Ghi rõ dấu \(\le\) và mức bảo thủ |
| Cho rằng số mẫu lớn tự động loại bỏ mọi sai lệch | Sai lệch hệ thống hoặc lấy mẫu thiên lệch không biến mất chỉ nhờ tăng \(n\) | Thiết kế phép đo và lấy mẫu đúng |
| Dùng Hoeffding cho dữ liệu không bị chặn | Điều kiện \(X_i\in[a,b]\) không được thỏa | Chọn cận phù hợp với phân phối |
| Kết luận mọi mẫu hữu hạn đều gần kỳ vọng | LLN là phát biểu giới hạn, không phải bảo đảm tuyệt đối cho từng mẫu | Dùng cận xác suất hoặc khoảng tin cậy nếu cần đánh giá mẫu hữu hạn |

## 16. Bài tập tự kiểm tra

**Câu 1.** Định nghĩa trung bình mẫu của \(X_1,\ldots,X_n\). Nếu các biến có cùng kỳ vọng \(\mu\), hãy tính \(E[\overline X_n]\).

**Câu 2.** Phát biểu luật số lớn yếu bằng ký hiệu hội tụ theo xác suất.

**Câu 3.** Nếu \(X_i\) độc lập, cùng phương sai \(\sigma^2\), hãy chứng minh \(\operatorname{Var}(\overline X_n)=\sigma^2/n\).

**Câu 4.** Theo Chebyshev, cận trên của \(P(|\overline X_n-\mu|\ge\varepsilon)\) là gì?

**Câu 5.** Với biến Bernoulli có tham số \(p\), trung bình mẫu biểu diễn đại lượng nào?

**Câu 6.** Nêu khác biệt giữa luật số lớn yếu và luật số lớn mạnh.

**Câu 7.** Vì sao độc lập từng lần đo quan trọng khi dùng công thức phương sai \(\sigma^2/n\)?

**Câu 8.** Nếu các quan sát độc lập và nằm trong \([a,b]\), viết cận Hoeffding cho sai lệch của trung bình mẫu.

### Gợi ý đáp án

1. \(\overline X_n=(1/n)\sum_{i=1}^nX_i\). Theo tính tuyến tính, \(E[\overline X_n]=(1/n)\sum_i\mu=\mu\).
2. \(\overline X_n\xrightarrow{P}\mu\), tức với mọi \(\varepsilon>0\), \(P(|\overline X_n-\mu|\ge\varepsilon)\to0\).
3. \(\operatorname{Var}(\overline X_n)=\operatorname{Var}((1/n)\sum_iX_i)=(1/n^2)\sum_i\sigma^2=\sigma^2/n\), do hiệp phương sai bằng 0.
4. \(P(|\overline X_n-\mu|\ge\varepsilon)\le\sigma^2/(n\varepsilon^2)\).
5. Tỷ lệ thành công trong \(n\) phép thử Bernoulli.
6. Luật yếu là hội tụ theo xác suất; luật mạnh là hội tụ hầu chắc chắn.
7. Độc lập làm các hiệp phương sai bằng 0, cho phép cộng phương sai trực tiếp.
8. \(P(|\overline X_n-\mu|\ge\varepsilon)\le2\exp(-2n\varepsilon^2/(b-a)^2)\).

## Kết luận

Trung bình mẫu \(\overline X_n\) là trung bình của \(n\) quan sát và có kỳ vọng bằng \(\mu\) khi các quan sát có cùng kỳ vọng hữu hạn. Luật số lớn yếu cho biết trung bình mẫu hội tụ về \(\mu\) theo xác suất; luật mạnh cho biết sự hội tụ xảy ra hầu chắc chắn dưới điều kiện thích hợp. Với các quan sát i.i.d. có phương sai hữu hạn, phương sai trung bình mẫu giảm theo \(\sigma^2/n\), và Chebyshev cung cấp một cận xác suất sai lệch. Những kết quả này giải thích nền tảng của ước lượng bằng mẫu và mô phỏng Monte Carlo, đồng thời nhắc ta phải kiểm tra tính độc lập, tính ổn định của phân phối và độ phân tán trước khi diễn giải một giá trị trung bình.
