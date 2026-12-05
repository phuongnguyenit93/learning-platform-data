# Xác suất đúng, sai số ước lượng và chi phí lấy mẫu

Nhiều thuật toán ngẫu nhiên không hứa rằng mọi lần chạy đều trả về kết quả chính xác tuyệt đối. Thay vào đó, chúng đưa ra một bảo đảm xác suất: kết quả đúng với xác suất ít nhất \(1-\delta\), hoặc một ước lượng nằm cách giá trị thật không quá \(\varepsilon\) với xác suất ít nhất \(1-\delta\).

Hai tham số thường dùng là:

- \(\varepsilon\): mức sai số chấp nhận được.
- \(\delta\): xác suất thất bại tối đa.

Một phát biểu bảo đảm điển hình có dạng:

\[
P\left(|\widehat{\theta}-\theta|\le\varepsilon\right)
\ge 1-\delta,
\]

trong đó \(\theta\) là đại lượng cần biết và \(\widehat{\theta}\) là ước lượng được tính từ mẫu ngẫu nhiên.

Muốn đạt bảo đảm này, ta phải chọn cách lấy mẫu, số mẫu và phương pháp tính phù hợp. Nhiều trường hợp, sai số giảm theo căn bậc hai của số mẫu: muốn giảm sai số còn một nửa cần khoảng bốn lần số mẫu. Muốn xác suất thất bại nhỏ hơn, số mẫu thường tăng theo \(\log(1/\delta)\). Vì vậy, độ chính xác, độ tin cậy và chi phí tính toán luôn có quan hệ đánh đổi.

Bài học này phân biệt xác suất đúng của thuật toán Monte Carlo với bất định thống kê do lấy mẫu; trình bày độ chệch, phương sai, sai số bình phương trung bình, sai số tuyệt đối và tương đối; xây dựng cận Hoeffding, Chebyshev và xấp xỉ chuẩn; tính cỡ mẫu theo \(\varepsilon,\delta\); rồi xem xét khuếch đại độ tin cậy, sự kiện hiếm, lấy mẫu phân tầng, lấy mẫu có trọng số và chi phí thực thi.

Bài học thuộc chương **Sai số và xấp xỉ** của module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**. Module nghiên cứu tính đúng đắn, thời gian và bộ nhớ bằng ký pháp tiệm cận, vòng lặp, hệ thức truy hồi, phân tích khấu hao và xác suất; đồng thời xem xét cận dưới, độ khó tính toán, thuật toán song song, chi phí I/O và đo thực nghiệm. Vì vậy, khi thiết kế một phép ước lượng, cần nêu rõ đại lượng đích, mô hình lấy mẫu, giả định độc lập, mức sai số, xác suất thất bại và tổng chi phí lấy mẫu, tính toán, bộ nhớ và I/O. Không có ghi chú bổ sung cho bài học này.

## 1. Đại lượng đích và ước lượng

Một bài toán ước lượng bắt đầu bằng việc xác định đại lượng cần đo.

Gọi \(\theta\) là đại lượng đích (target parameter). Giá trị này có thể là:

- Tỷ lệ bản ghi lỗi trong một tập dữ liệu.
- Giá trị trung bình của một biến.
- Xác suất một truy vấn bị timeout.
- Số phần tử phân biệt trong luồng dữ liệu.
- Tổng trọng số của các cạnh thỏa một điều kiện.
- Tỷ lệ người dùng hoàn thành một thao tác.
- Giá trị của một tổng hoặc tích phân quá lớn để tính chính xác.

Ta quan sát mẫu ngẫu nhiên \(X_1,\ldots,X_m\), rồi tính ước lượng:

\[
\widehat{\theta}=g(X_1,\ldots,X_m).
\]

\(m\) là cỡ mẫu (sample size). Kết quả \(\widehat{\theta}\) thay đổi theo mẫu được chọn, nên nó là một biến ngẫu nhiên.

### 1.1. Ước lượng không chệch

Ước lượng được gọi là không chệch (unbiased) nếu:

\[
E[\widehat{\theta}]=\theta.
\]

Điều này nói rằng trung bình qua nhiều lần lấy mẫu, ước lượng bằng giá trị thật. Nó không có nghĩa mỗi mẫu riêng lẻ cho kết quả chính xác.

Ví dụ, nếu \(X_i\) là biến Bernoulli nhận 1 khi một bản ghi lỗi và 0 nếu không lỗi, tỷ lệ mẫu:

\[
\widehat p=\frac1m\sum_{i=1}^{m}X_i
\]

là ước lượng không chệch của tỷ lệ lỗi \(p\), khi các mẫu được chọn theo cùng phân phối với tổng thể.

### 1.2. Độ chệch

Độ chệch (bias) là:

\[
Bias(\widehat{\theta})
=
E[\widehat{\theta}]-\theta.
\]

Độ chệch khác 0 có thể xuất hiện do:

- Cách chọn mẫu không đại diện.
- Bỏ sót một nhóm đối tượng.
- Dữ liệu bị cắt ngưỡng.
- Bộ đo làm tròn hoặc bão hòa.
- Ước lượng được thiết kế có chủ đích để giảm phương sai.
- Dùng mô hình không phù hợp với phân phối thật.

Tăng số mẫu không tự loại bỏ độ chệch hệ thống. Nếu mọi mẫu đều lấy từ một nguồn bị lệch, ước lượng có thể hội tụ về giá trị sai.

### 1.3. Phương sai

Phương sai đo mức phân tán của ước lượng quanh kỳ vọng:

\[
Var(\widehat{\theta})
=
E\left[
(\widehat{\theta}-E[\widehat{\theta}])^2
\right].
\]

Phương sai nhỏ nghĩa là các lần lấy mẫu cho kết quả ổn định hơn. Nó không phát hiện được độ chệch nếu mọi lần đều lệch theo cùng hướng.

### 1.4. Sai số bình phương trung bình

Sai số bình phương trung bình (mean squared error, MSE) kết hợp độ chệch và phương sai:

\[
MSE(\widehat{\theta})
=
E[(\widehat{\theta}-\theta)^2]
=
Var(\widehat{\theta})+Bias(\widehat{\theta})^2.
\]

Đẳng thức này cho thấy một ước lượng có phương sai thấp vẫn có thể kém nếu độ chệch lớn. Khi so sánh hai bộ ước lượng, không nên chỉ nhìn độ phân tán.

## 2. Sai số tuyệt đối và sai số tương đối

Một kết quả xấp xỉ cần nói rõ thế nào là đủ gần giá trị thật.

### 2.1. Sai số tuyệt đối

Sai số tuyệt đối là:

\[
e_{\mathrm{abs}}=|\widehat{\theta}-\theta|.
\]

Bảo đảm sai số tuyệt đối \(\varepsilon\) có dạng:

\[
P(|\widehat{\theta}-\theta|\le\varepsilon)
\ge1-\delta.
\]

Ví dụ, nếu tỷ lệ lỗi thật là \(0{,}08\), ước lượng \(0{,}075\) có sai số tuyệt đối \(0{,}005\).

Sai số tuyệt đối phù hợp khi đại lượng có thang đo cố định hoặc khi chênh lệch bằng một lượng cụ thể có ý nghĩa.

### 2.2. Sai số tương đối

Khi \(\theta\ne0\), sai số tương đối là:

\[
e_{\mathrm{rel}}
=
\frac{|\widehat{\theta}-\theta|}{|\theta|}.
\]

Bảo đảm sai số tương đối \(\varepsilon\) có dạng:

\[
P\left(
|\widehat{\theta}-\theta|
\le\varepsilon|\theta|
\right)
\ge1-\delta.
\]

Sai số tương đối phù hợp khi độ lớn của đại lượng thay đổi qua nhiều bậc. Sai lệch 1 đơn vị có thể rất lớn nếu giá trị thật là 2, nhưng không đáng kể nếu giá trị thật là một triệu.

### 2.3. Khi giá trị thật gần 0

Sai số tương đối không ổn định khi \(\theta\) bằng hoặc gần 0. Trong trường hợp đó, nên dùng:

- Sai số tuyệt đối.
- Sai số hỗn hợp \(\varepsilon_{\mathrm{abs}}+\varepsilon_{\mathrm{rel}}|\theta|\).
- Một metric riêng phù hợp với ứng dụng.

Không nên chia cho một giá trị gần 0 rồi diễn giải tỷ lệ rất lớn như một chỉ số chất lượng duy nhất.

### 2.4. Sai số một phía

Một số ứng dụng chỉ quan tâm ước lượng không thấp hơn giá trị thật, hoặc không vượt quá giá trị thật. Ví dụ, bộ ước lượng dung lượng an toàn có thể cần cận trên với xác suất cao.

Một phát biểu một phía có dạng:

\[
P(\widehat{\theta}\ge\theta)\ge1-\delta.
\]

Cần xác định hướng sai số được phép. Một khoảng tin cậy hai phía không tự động thay thế yêu cầu cận một phía.

## 3. Xác suất đúng của thuật toán Monte Carlo

Thuật toán Monte Carlo dùng ngẫu nhiên nhưng có thể trả lời sai với xác suất bị chặn.

Với bài toán quyết định, thuật toán nhận đầu vào \(x\) và trả YES hoặc NO. Một bảo đảm hai phía có thể là:

\[
P(A(x)\ne f(x))\le\delta
\]

cho mọi đầu vào hợp lệ \(x\).

### 3.1. Lỗi một phía

Thuật toán có lỗi một phía nếu một loại câu trả lời luôn chính xác, còn loại kia có thể sai.

Ví dụ:

- Nếu thuật toán trả YES thì đáp án chắc chắn YES.
- Nếu thuật toán trả NO thì có thể là NO thật hoặc false negative.

Loại lỗi này thường thuận tiện khi lặp thuật toán để giảm xác suất bỏ sót.

### 3.2. Lỗi hai phía

Thuật toán có lỗi hai phía nếu cả false positive và false negative đều có thể xảy ra, nhưng tổng xác suất lỗi được chặn.

Ví dụ, một phép kiểm tra ngẫu nhiên có thể trả lời YES sai hoặc NO sai, mỗi loại với xác suất được kiểm soát.

### 3.3. Monte Carlo và Las Vegas

| Loại thuật toán | Tính đúng | Thời gian |
|---|---|---|
| Monte Carlo | Có xác suất lỗi bị chặn | Thường có cận thời gian xác định |
| Las Vegas | Luôn đúng | Thời gian chạy là biến ngẫu nhiên, thường xét kỳ vọng |

Với Monte Carlo, ta kiểm soát xác suất trả sai. Với Las Vegas, ta kiểm soát thời gian kỳ vọng hoặc xác suất chạy lâu, còn kết quả trả về luôn đúng.

### 3.4. Xác suất lỗi khác sai số ước lượng

Hai phát biểu sau không giống nhau:

\[
P(A(x)=f(x))\ge0{,}99
\]

và:

\[
P(|\widehat{\theta}-\theta|\le0{,}01)\ge0{,}99.
\]

Phát biểu thứ nhất nói thuật toán trả đúng đáp án rời rạc. Phát biểu thứ hai nói giá trị số ước lượng gần giá trị thật. Một thuật toán có thể trả đúng quyết định nhưng ước lượng số không chính xác, hoặc ngược lại tùy cách định nghĩa đầu ra.

## 4. Bất định do lấy mẫu

Khi ước lượng từ một tập con, ta không quan sát toàn bộ tổng thể. Sai số phát sinh vì mẫu chỉ đại diện một phần dữ liệu.

Giả sử \(X_1,\ldots,X_m\) độc lập và cùng phân phối với kỳ vọng \(\mu\), phương sai \(\sigma^2\). Trung bình mẫu là:

\[
\overline X=\frac1m\sum_{i=1}^{m}X_i.
\]

Khi đó:

\[
E[\overline X]=\mu,
\qquad
Var(\overline X)=\frac{\sigma^2}{m}.
\]

Độ lệch chuẩn của trung bình mẫu là:

\[
SE(\overline X)=\frac{\sigma}{\sqrt m}.
\]

\(SE\) được gọi là sai số chuẩn (standard error).

### 4.1. Quy luật căn bậc hai

Nếu muốn giảm sai số chuẩn xuống một nửa, cần tăng cỡ mẫu lên bốn lần:

\[
\frac{\sigma}{\sqrt{4m}}
=
\frac12\frac{\sigma}{\sqrt m}.
\]

Nếu muốn giảm sai số chuẩn xuống một phần mười, cần khoảng 100 lần số mẫu.

Đây là lý do tăng độ chính xác thường tốn kém nhanh hơn trực giác tuyến tính.

### 4.2. Độc lập là giả định quan trọng

Công thức phương sai \(\sigma^2/m\) dựa trên các mẫu độc lập. Nếu các mẫu tương quan dương, phương sai của trung bình có thể lớn hơn.

Ví dụ, lấy 10.000 bản ghi liên tiếp trong một khoảng thời gian tải thấp không tương đương với lấy 10.000 bản ghi rải đều qua cả ngày nếu tải có chu kỳ.

### 4.3. Mẫu đại diện

Một mẫu lớn nhưng chọn sai cách vẫn có thể tạo kết luận sai. Các nguồn thiên lệch thường gặp:

- Chỉ lấy dữ liệu từ một máy chủ.
- Chỉ lấy người dùng đang hoạt động.
- Bỏ qua request lỗi hoặc timeout.
- Lấy mẫu trong giờ thấp điểm.
- Chỉ chọn các bản ghi dễ truy cập.
- Không bao gồm tenant hoặc vùng ít phổ biến.

Cỡ mẫu xử lý nhiễu ngẫu nhiên; thiết kế lấy mẫu xử lý khả năng đại diện.

## 5. Cận Hoeffding cho biến bị chặn

Hoeffding cung cấp cận xác suất không cần biết phân phối cụ thể, miễn các mẫu độc lập và bị chặn.

Giả sử \(X_1,\ldots,X_m\) độc lập, với:

\[
a\le X_i\le b.
\]

Đặt:

\[
\overline X=\frac1m\sum_{i=1}^{m}X_i,
\qquad
\mu=E[X_i].
\]

Khi đó:

\[
P(|\overline X-\mu|\ge\varepsilon)
\le
2\exp\left(
-\frac{2m\varepsilon^2}{(b-a)^2}
\right).
\]

Đây là cận hai phía.

### 5.1. Chọn cỡ mẫu

Muốn xác suất sai số vượt \(\varepsilon\) không quá \(\delta\), đặt:

\[
2\exp\left(
-\frac{2m\varepsilon^2}{(b-a)^2}
\right)
\le\delta.
\]

Lấy logarit và giải theo \(m\):

\[
\boxed{
m\ge
\frac{(b-a)^2}{2\varepsilon^2}
\ln\frac2\delta
}
\]

Công thức cho thấy:

- \(m\) tỷ lệ với \(1/\varepsilon^2\).
- \(m\) tăng theo \(\ln(1/\delta)\).
- Khoảng giá trị \(b-a\) càng rộng, cần càng nhiều mẫu.

### 5.2. Ví dụ ước lượng điểm số

Giả sử điểm của mỗi giao dịch nằm trong \([0,100]\). Muốn ước lượng điểm trung bình với sai số tuyệt đối không quá 2 điểm, xác suất thất bại không quá 5%.

Ta có:

\[
a=0,\quad b=100,\quad
\varepsilon=2,\quad\delta=0{,}05.
\]

Do đó:

\[
m\ge
\frac{100^2}{2\cdot2^2}
\ln\frac2{0{,}05}.
\]

\[
m\ge1250\ln40\approx4611{,}1.
\]

Chọn ít nhất 4612 mẫu theo cận Hoeffding.

Đây là cỡ mẫu bảo đảm trong điều kiện độc lập và bị chặn. Nếu điểm số tương quan theo người dùng hoặc thời gian, phải điều chỉnh mô hình.

### 5.3. Cận Hoeffding có thể bảo thủ

Hoeffding chỉ dùng giới hạn \(a,b\), không tận dụng phương sai thực tế. Nếu dữ liệu tập trung trong một vùng hẹp, cận này có thể yêu cầu nhiều mẫu hơn cần thiết.

Có thể dùng cận Bernstein hoặc empirical Bernstein khi có thông tin về phương sai và điều kiện thích hợp.

## 6. Cận Chebyshev khi biết phương sai

Chebyshev cho cận tổng quát dựa trên phương sai hữu hạn.

Với biến ngẫu nhiên \(Y\) có kỳ vọng \(\mu\) và phương sai \(\sigma^2\):

\[
P(|Y-\mu|\ge\varepsilon)
\le
\frac{\sigma^2}{\varepsilon^2}.
\]

Với trung bình của \(m\) mẫu độc lập cùng phương sai \(\sigma^2\):

\[
Var(\overline X)=\frac{\sigma^2}{m}.
\]

Do đó:

\[
P(|\overline X-\mu|\ge\varepsilon)
\le
\frac{\sigma^2}{m\varepsilon^2}.
\]

Muốn xác suất sai số vượt \(\varepsilon\) không quá \(\delta\), đủ để chọn:

\[
\boxed{
m\ge\frac{\sigma^2}{\delta\varepsilon^2}
}
\]

### 6.1. So sánh với Hoeffding

- Chebyshev chỉ cần phương sai hữu hạn.
- Hoeffding cần biến bị chặn nhưng không cần biết phương sai.
- Cận Chebyshev thường giảm theo \(1/\delta\).
- Cận Hoeffding giảm theo \(\ln(1/\delta)\), thường mạnh hơn khi \(\delta\) rất nhỏ nếu giả định bị chặn phù hợp.

### 6.2. Ví dụ

Giả sử độ lệch chuẩn của mẫu là \(\sigma=10\), cần sai số tuyệt đối \(\varepsilon=1\), xác suất thất bại \(\delta=0{,}05\).

Cận Chebyshev yêu cầu:

\[
m\ge\frac{10^2}{0{,}05\cdot1^2}=2000.
\]

Cận này bảo thủ nhưng không cần giả định phân phối chuẩn.

### 6.3. Không dùng phương sai mẫu như thể đã biết chính xác

Trong thực tế, \(\sigma^2\) thường chưa biết và được ước lượng từ dữ liệu. Nếu thay trực tiếp phương sai mẫu vào một cận vốn giả định phương sai thật đã biết, ta có thể mất bảo đảm xác suất.

Cần dùng một phương pháp có tính đến bất định của phương sai hoặc nêu rõ đây là ước lượng thực nghiệm, không phải chứng minh worst-case.

## 7. Xấp xỉ chuẩn và khoảng tin cậy

Khi số mẫu đủ lớn và các điều kiện của định lý giới hạn trung tâm được thỏa, phân phối của trung bình mẫu đã chuẩn hóa thường gần phân phối chuẩn.

Nếu các mẫu độc lập cùng phân phối, có kỳ vọng \(\mu\), phương sai hữu hạn \(\sigma^2\), thì xấp xỉ:

\[
\frac{\overline X-\mu}{\sigma/\sqrt m}
\approx N(0,1).
\]

Với mức tin cậy hai phía gần 95%, hệ số chuẩn thường dùng là khoảng 1,96:

\[
\overline X\pm1{,}96\frac{\sigma}{\sqrt m}.
\]

Nếu \(\sigma\) chưa biết, có thể dùng độ lệch chuẩn mẫu và phân phối t trong điều kiện thích hợp.

### 7.1. Khoảng tin cậy có ý nghĩa gì?

Khoảng tin cậy 95% là một thủ tục tạo khoảng mà nếu lặp lại việc lấy mẫu và xây dựng khoảng theo đúng phương pháp, khoảng 95% trong số các khoảng tạo ra sẽ chứa tham số thật trong mô hình.

Trong cách diễn giải frequentist, sau khi đã quan sát một khoảng cụ thể, tham số cố định không được xem là biến ngẫu nhiên có xác suất 95% nằm trong chính khoảng đó. Cách nói “ta tin cậy 95% vào thủ tục” chính xác hơn.

### 7.2. Khi nào xấp xỉ chuẩn không đáng tin?

- Cỡ mẫu quá nhỏ.
- Phân phối có đuôi rất nặng.
- Mẫu phụ thuộc mạnh.
- Có ngoại lệ cực lớn.
- Dữ liệu bị kiểm duyệt hoặc chọn lọc.
- Tham số nằm gần biên, như tỷ lệ gần 0 hoặc 1.

Trong các trường hợp này, có thể dùng cận phân phối tự do, bootstrap với giả định phù hợp, hoặc mô hình chuyên biệt.

### 7.3. Cỡ mẫu từ sai số chuẩn

Nếu muốn nửa độ rộng khoảng tin cậy xấp xỉ \(z_{\alpha/2}\sigma/\sqrt m\) không vượt \(\varepsilon\), có thể chọn:

\[
m\ge
\left(
\frac{z_{\alpha/2}\sigma}{\varepsilon}
\right)^2.
\]

Công thức cần ước lượng trước \(\sigma\), thường từ thí điểm hoặc dữ liệu lịch sử.

## 8. Ước lượng tỷ lệ bằng biến Bernoulli

Một trong những trường hợp phổ biến nhất là ước lượng tỷ lệ một sự kiện xảy ra.

Mỗi mẫu:

\[
X_i=
\begin{cases}
1,&\text{sự kiện xảy ra},\\
0,&\text{sự kiện không xảy ra}.
\end{cases}
\]

Nếu \(P(X_i=1)=p\), thì \(X_i\) là Bernoulli với:

\[
E[X_i]=p,\qquad Var(X_i)=p(1-p).
\]

Ước lượng tỷ lệ mẫu:

\[
\widehat p=\frac1m\sum_{i=1}^{m}X_i.
\]

### 8.1. Phương sai

Với các mẫu độc lập:

\[
Var(\widehat p)=\frac{p(1-p)}m.
\]

Sai số chuẩn:

\[
SE(\widehat p)=\sqrt{\frac{p(1-p)}m}.
\]

Vì \(p(1-p)\le1/4\), ta có cận:

\[
SE(\widehat p)\le\frac1{2\sqrt m}.
\]

### 8.2. Cận Hoeffding

Vì \(X_i\in[0,1]\):

\[
P(|\widehat p-p|\ge\varepsilon)
\le2e^{-2m\varepsilon^2}.
\]

Do đó đủ để chọn:

\[
\boxed{
m\ge\frac{\ln(2/\delta)}{2\varepsilon^2}
}
\]

Cận này không cần biết trước \(p\).

### 8.3. Ví dụ tỷ lệ lỗi

Muốn ước lượng tỷ lệ lỗi với sai số tuyệt đối không quá 0,02 và xác suất thất bại không quá 0,05:

\[
m\ge
\frac{\ln(40)}{2(0{,}02)^2}
\approx4611{,}1.
\]

Cần ít nhất 4612 mẫu độc lập theo cận Hoeffding.

### 8.4. Mã giả

~~~text
ESTIMATE_RATE(stream, m):
    errors = 0

    repeat m times:
        record = draw_sample(stream)

        if is_error(record):
            errors = errors + 1

    return errors / m
~~~

Mã giả chỉ xác định ước lượng điểm. Để báo cáo bảo đảm, cần ghi rõ cách lấy mẫu, giả định độc lập, \(m\), \(\varepsilon\), \(\delta\) và cận được dùng.

## 9. Sai số tương đối khi tỷ lệ nhỏ

Sai số tuyệt đối cố định có thể không đủ khi tỷ lệ thật rất nhỏ.

Ví dụ, ước lượng tỷ lệ lỗi \(p=0{,}001\) với sai số tuyệt đối \(0{,}01\) cho phép kết quả bằng 0,011, lớn hơn giá trị thật nhiều lần.

### 9.1. Cỡ mẫu theo sai số tương đối

Với biến Bernoulli, phương sai là \(p(1-p)\). Theo xấp xỉ chuẩn, muốn sai số tương đối khoảng \(\varepsilon p\), cỡ mẫu thường có bậc:

\[
m=
O\left(
\frac{\ln(1/\delta)}{p\varepsilon^2}
\right)
\]

với các điều kiện và hằng số thích hợp.

Cỡ mẫu phụ thuộc nghịch đảo \(p\). Sự kiện càng hiếm, càng cần nhiều mẫu để ước lượng tỷ lệ tương đối chính xác.

### 9.2. Không biết trước p

Nếu \(p\) chưa biết, có thể:

- Dùng cận trên bảo thủ dựa trên miền \(p\in[0,1]\).
- Thu thập mẫu thí điểm rồi thiết kế giai đoạn chính với điều chỉnh hợp lệ.
- Dùng khoảng tin cậy tuần tự hoặc phương pháp adaptive có chứng minh.
- Dùng lấy mẫu phân tầng hoặc importance sampling nếu biết cách xác định nhóm hiếm.

Không nên quan sát một mẫu nhỏ, thấy ít sự kiện rồi tự giảm cỡ mẫu mà vẫn giữ nguyên bảo đảm ban đầu.

### 9.3. Không thấy sự kiện nào

Nếu lấy \(m\) mẫu Bernoulli độc lập và không quan sát sự kiện nào, điều đó không chứng minh \(p=0\).

Một quy tắc gần đúng thường dùng là cận trên 95% xấp xỉ:

\[
p\lesssim\frac3m.
\]

Đây là quy tắc gần đúng cho trường hợp không có lần thành công nào, không phải khẳng định chính xác cho mọi thiết kế lấy mẫu.

Ví dụ, không thấy lỗi trong 3000 mẫu chỉ gợi ý tỷ lệ lỗi có thể nhỏ hơn khoảng 0,001 ở mức xấp xỉ 95%; không chứng minh lỗi không tồn tại.

## 10. Khuếch đại độ tin cậy của thuật toán Monte Carlo

Nếu một thuật toán Monte Carlo có xác suất lỗi mỗi lần chạy nhỏ hơn \(1/2\), ta có thể chạy độc lập nhiều lần và kết hợp kết quả.

### 10.1. Bỏ phiếu đa số

Giả sử mỗi lần chạy có xác suất trả sai không quá \(p<1/2\), các lần chạy độc lập và mỗi lần có một câu trả lời. Chạy \(r\) lần, trả lời theo đa số.

Xác suất đa số sai giảm theo hàm mũ của \(r\). Dùng cận Hoeffding:

\[
P(\text{đa số sai})
\le
\exp\left(
-2r(1/2-p)^2
\right).
\]

Muốn xác suất lỗi không quá \(\delta\), đủ để chọn:

\[
r\ge
\frac{\ln(1/\delta)}
{2(1/2-p)^2}.
\]

Nếu mỗi lần lỗi không quá \(1/3\), số lần lặp là \(O(\log(1/\delta))\).

### 10.2. Mã giả bỏ phiếu

~~~text
AMPLIFY_BY_MAJORITY(input, r):
    yes = 0
    no = 0

    repeat r times:
        answer = RUN_MONTE_CARLO(input)

        if answer == YES:
            yes = yes + 1
        else:
            no = no + 1

    if yes > no:
        return YES
    else:
        return NO
~~~

Cách này giả định các lần chạy dùng randomness độc lập và có xác suất đúng đủ lớn trên cùng đầu vào.

### 10.3. Lỗi một phía

Nếu thuật toán không bao giờ trả YES sai, nhưng có thể bỏ sót YES thật với xác suất tối đa \(p\), chạy độc lập \(r\) lần và trả YES nếu bất kỳ lần nào trả YES.

Với đầu vào YES, xác suất tất cả lần đều bỏ sót không vượt:

\[
p^r.
\]

Muốn \(p^r\le\delta\), cần:

\[
r\ge\frac{\ln\delta}{\ln p}.
\]

Với \(0<p<1\), cả tử và mẫu đều âm nên tỷ số dương.

### 10.4. Khi nào khuếch đại không hợp lệ?

- Các lần chạy dùng cùng seed hoặc randomness tương quan.
- Mỗi lần chạy không có cùng cận lỗi.
- Thuật toán thay đổi trạng thái khiến lần chạy sau không độc lập.
- Cách kết hợp kết quả không phù hợp với loại lỗi một phía/hai phía.

Lặp lại một lỗi có tính hệ thống không làm nó biến mất.

## 11. Cỡ mẫu, thời gian và chi phí

Sample complexity là số mẫu cần thiết để đạt một mức bảo đảm. Nó khác với thời gian chạy tổng thể.

Giả sử mỗi mẫu cần chi phí \(C_s(n)\), gồm đọc, tiền xử lý và tính toán. Nếu cần \(m\) mẫu, tổng chi phí có dạng:

\[
T(n,m)=mC_s(n)+C_{\mathrm{setup}}(n)+C_{\mathrm{aggregate}}(m).
\]

Nếu mỗi mẫu cần đọc \(B_s\) byte, chi phí I/O cũng tăng theo số mẫu:

\[
I/O(m)=\Theta(mB_s)
\]

trong trường hợp phải đọc độc lập từng mẫu và không có tái sử dụng.

### 11.1. Đánh đổi epsilon

Với cận Hoeffding:

\[
m=O(1/\varepsilon^2).
\]

Giảm sai số mục tiêu còn một nửa thường làm số mẫu tăng khoảng bốn lần.

### 11.2. Đánh đổi delta

Số mẫu tăng theo:

\[
m=O(\ln(1/\delta)).
\]

Giảm xác suất thất bại từ 0,1 xuống 0,01 không làm số mẫu tăng gấp mười; nó chỉ tăng theo tỷ số logarit, nếu các giả định khác giữ nguyên.

### 11.3. Ví dụ chi phí

Nếu một mẫu cần 2 ms xử lý và cần 5000 mẫu, riêng phần xử lý mẫu tốn khoảng 10 giây CPU tuần tự, chưa tính đọc dữ liệu, khởi tạo và tổng hợp.

Nếu mỗi mẫu phải truy vấn một dịch vụ từ xa với độ trễ 20 ms, chi phí tuần tự có thể lên tới 100 giây. Lấy mẫu song song có thể giảm thời gian tường (wall-clock time), nhưng không nhất thiết giảm tổng work hoặc tải lên dịch vụ.

### 11.4. Lấy mẫu song song

Có thể chia \(m\) mẫu thành \(P\) nhóm. Nếu mỗi mẫu độc lập và chi phí tương đương, thời gian lý tưởng giảm gần \(P\) lần cho tới khi bị giới hạn bởi:

- Băng thông dữ liệu.
- Số kết nối.
- Tài nguyên máy chủ.
- Chi phí khởi tạo worker.
- Giai đoạn tổng hợp.
- Tranh chấp bộ nhớ và I/O.

Không được lấy mẫu trùng hoặc vô tình thay đổi phân phối chỉ vì chia workload cho nhiều worker.

## 12. Lấy mẫu có hoàn lại và không hoàn lại

Cách lấy mẫu ảnh hưởng đến tính độc lập và phương sai.

### 12.1. Có hoàn lại

Sau khi chọn một phần tử, phần tử đó được đưa lại vào tổng thể. Mỗi lần chọn có cùng phân phối nếu quá trình lấy mẫu được thực hiện đúng.

Các lần lấy mẫu có thể độc lập.

### 12.2. Không hoàn lại

Một phần tử đã chọn sẽ không được chọn lại. Các lần lấy mẫu phụ thuộc nhau, nhưng với tổng thể hữu hạn, phương sai của trung bình thường nhỏ hơn so với lấy mẫu có hoàn lại cùng cỡ mẫu.

Với tổng thể hữu hạn kích thước \(N\), lấy ngẫu nhiên đơn không hoàn lại \(m\) phần tử, phương sai trung bình có hệ số hiệu chỉnh tổng thể hữu hạn (finite population correction). Theo quy ước \(S^2\) là phương sai tổng thể với mẫu số \(N-1\):

\[
Var(\overline X)
=
\left(1-\frac mN\right)\frac{S^2}{m}.
\]

Hệ số:

\[
1-\frac mN
\]

làm phương sai giảm khi tỷ lệ lấy mẫu \(m/N\) lớn.

### 12.3. Khi nào cần hiệu chỉnh?

Nếu tổng thể rất lớn và \(m\ll N\), hệ số gần 1 nên có thể bỏ qua trong một số xấp xỉ. Nếu lấy mẫu một tỷ lệ đáng kể của tổng thể, hiệu chỉnh có thể tiết kiệm cỡ mẫu.

## 13. Lấy mẫu phân tầng

Nếu tổng thể gồm các nhóm khác nhau rõ rệt, có thể chia thành các tầng (strata), rồi lấy mẫu trong từng tầng.

Giả sử tầng \(h\) chiếm tỷ lệ \(W_h\), có trung bình \(\mu_h\) và phương sai \(\sigma_h^2\). Trung bình tổng thể là:

\[
\mu=\sum_{h=1}^{H}W_h\mu_h.
\]

Ước lượng phân tầng:

\[
\widehat\mu_{st}
=
\sum_{h=1}^{H}W_h\overline X_h.
\]

Nếu lấy mẫu độc lập trong từng tầng, phương sai có dạng:

\[
Var(\widehat\mu_{st})
=
\sum_{h=1}^{H}
W_h^2\frac{\sigma_h^2}{m_h}
\]

trong mô hình lấy mẫu có hoàn lại hoặc khi bỏ qua hiệu chỉnh hữu hạn.

### 13.1. Lợi ích

Phân tầng giúp:

- Bảo đảm nhóm nhỏ vẫn được quan sát.
- Giảm phương sai nếu các tầng đồng nhất bên trong nhưng khác nhau giữa các tầng.
- So sánh riêng theo vùng, loại người dùng hoặc loại yêu cầu.
- Tránh mẫu ngẫu nhiên bỏ sót nhóm hiếm.

### 13.2. Phân bổ mẫu

Không nhất thiết chia đều số mẫu cho mọi tầng. Nếu chi phí và phương sai khác nhau, có thể phân bổ nhiều mẫu hơn cho tầng có biến động lớn hoặc ảnh hưởng lớn tới kết quả.

Một cách phân bổ Neyman trong trường hợp chi phí mỗi mẫu bằng nhau là:

\[
m_h\propto W_h\sigma_h.
\]

Nếu chi phí mỗi mẫu tầng \(h\) là \(c_h\), phân bổ tối ưu theo một mục tiêu phương sai dưới ngân sách thường có dạng:

\[
m_h\propto\frac{W_h\sigma_h}{\sqrt{c_h}}.
\]

Cần xác định đúng mục tiêu và ràng buộc trước khi dùng công thức.

## 14. Importance sampling

Importance sampling hữu ích khi sự kiện quan tâm rất hiếm dưới phân phối gốc.

Giả sử cần tính:

\[
\theta=E_p[f(X)]
=
\int f(x)p(x)\,dx.
\]

Ta chọn phân phối lấy mẫu \(q(x)\) sao cho những vùng quan trọng được lấy thường xuyên hơn, rồi dùng trọng số:

\[
\widehat\theta
=
\frac1m\sum_{i=1}^{m}
f(X_i)\frac{p(X_i)}{q(X_i)},
\qquad X_i\sim q.
\]

Nếu \(q(x)>0\) ở mọi vùng mà \(f(x)p(x)\) có đóng góp, ước lượng có thể không chệch theo điều kiện tích phân phù hợp.

### 14.1. Vì sao hữu ích?

Nếu sự kiện có xác suất \(10^{-6}\), lấy mẫu trực tiếp có thể cần rất nhiều lần mới quan sát được. Importance sampling tăng xác suất lấy vùng hiếm rồi hiệu chỉnh trọng số để giữ mục tiêu kỳ vọng.

### 14.2. Rủi ro trọng số lớn

Nếu \(q(x)\) quá nhỏ ở một vùng có đóng góp lớn, tỷ số \(p(x)/q(x)\) có thể rất lớn. Khi đó phương sai của ước lượng tăng mạnh.

Importance sampling không bảo đảm tự động giảm phương sai. Cần thiết kế \(q\) và đo độ ổn định của trọng số.

### 14.3. Kiểm tra hỗ trợ

Nếu có vùng \(p(x)>0\) nhưng \(q(x)=0\), bộ lấy mẫu không bao giờ quan sát vùng đó. Ước lượng có thể bỏ sót đóng góp và bị chệch.

## 15. Lấy mẫu thích nghi và dừng sớm

Trong nhiều ứng dụng, ta muốn lấy thêm mẫu cho đến khi sai số đủ nhỏ.

Một chiến lược đơn giản là:

1. Lấy một batch ban đầu.
2. Tính ước lượng và khoảng bất định.
3. Nếu khoảng quá rộng, lấy thêm mẫu.
4. Dừng khi đạt tiêu chí.

Tuy nhiên, việc liên tục xem kết quả rồi dừng khi khoảng tin cậy vừa đạt ngưỡng có thể làm mất bảo đảm của khoảng tin cậy cố định mẫu.

### 15.1. Optional stopping

Một khoảng tin cậy được chứng minh cho cỡ mẫu cố định \(m\) không nhất thiết giữ nguyên mức phủ nếu ta kiểm tra sau mỗi mẫu và dừng tùy dữ liệu.

Nếu cần dừng thích nghi, nên dùng:

- Confidence sequence.
- Alpha spending hoặc điều chỉnh mức kiểm định theo số lần xem.
- Cận martingale phù hợp.
- Thiết kế batch với lịch kiểm tra đã định trước và điều chỉnh thống kê.

### 15.2. Tăng cỡ mẫu theo batch

Có thể lấy các batch kích thước tăng dần, ví dụ \(m,2m,4m\), để tránh gọi dịch vụ quá thường xuyên. Nhưng tiêu chí dừng vẫn cần phương pháp thống kê phù hợp với nhiều lần kiểm tra.

### 15.3. Không dừng chỉ vì kết quả “trông ổn”

Một mẫu có tỷ lệ quan sát gần mục tiêu không có nghĩa bất định đã đủ nhỏ. Cần dùng sai số chuẩn, khoảng tin cậy hoặc cận xác suất được xác định trước.

## 16. Nhiều ước lượng cùng lúc

Nếu một báo cáo tạo ra nhiều ước lượng, xác suất mỗi ước lượng sai không đồng nghĩa xác suất tất cả đều đúng.

Giả sử cần ước lượng \(K\) đại lượng và muốn xác suất có ít nhất một ước lượng sai không quá \(\delta\).

Theo union bound, nếu mỗi đại lượng có xác suất thất bại không quá \(\delta/K\), thì:

\[
P(\text{có ít nhất một lỗi})
\le
\sum_{i=1}^{K}\frac{\delta}{K}
=\delta.
\]

### 16.1. Điều chỉnh cỡ mẫu

Với cận Hoeffding cho từng đại lượng, thay \(\delta\) bằng \(\delta/K\):

\[
m\ge
\frac{(b-a)^2}{2\varepsilon^2}
\ln\frac{2K}{\delta}.
\]

Đây là bảo đảm đồng thời đơn giản, thường bảo thủ nếu các ước lượng tương quan hoặc có cấu trúc chung.

### 16.2. Ví dụ dashboard

Một dashboard theo dõi 100 chỉ số, mỗi chỉ số có khoảng tin cậy 95% riêng. Không thể kết luận xác suất tất cả 100 khoảng cùng chứa giá trị thật là 95%.

Nếu cần bảo đảm đồng thời 95%, phải điều chỉnh mức lỗi hoặc dùng phương pháp đa biến phù hợp.

### 16.3. Lựa chọn chỉ số sau khi xem dữ liệu

Nếu sau khi xem nhiều kết quả ta chỉ báo cáo chỉ số có vẻ bất thường nhất, xác suất dương tính giả tăng. Cần tính đến multiple testing và quy trình lựa chọn sau quan sát.

## 17. Tương quan và cỡ mẫu hiệu dụng

Công thức sai số chuẩn đơn giản giả định mẫu độc lập. Trong dữ liệu chuỗi thời gian, các quan sát gần nhau thường tương quan.

### 17.1. Tương quan dương

Nếu một lỗi thường kéo theo nhiều lỗi tiếp theo, lấy nhiều bản ghi liên tiếp có thể cung cấp ít thông tin độc lập hơn số bản ghi đếm được.

### 17.2. Effective sample size

Với một chuỗi dừng có cấu trúc tương quan phù hợp, một xấp xỉ thường dùng là:

\[
m_{\mathrm{eff}}
\approx
\frac{m}{1+2\sum_{k=1}^{\infty}\rho_k},
\]

trong đó \(\rho_k\) là tự tương quan ở độ trễ \(k\). Công thức cần điều kiện kỹ thuật và cách ước lượng tổng tương quan phù hợp; không phải công thức phổ quát cho mọi chuỗi.

Nếu tương quan dương mạnh, \(m_{\mathrm{eff}}\) có thể nhỏ hơn nhiều so với số quan sát.

### 17.3. Lấy mẫu theo cụm

Khi lấy mẫu các cụm như người dùng, phiên hoặc máy chủ, các phần tử trong cùng cụm thường tương quan. Phân tích cần tính cấu trúc cụm thay vì coi mọi bản ghi là độc lập.

### 17.4. Cải thiện thiết kế

- Lấy mẫu trải đều theo thời gian.
- Phân tầng theo máy chủ hoặc tenant.
- Lấy mẫu cụm nhưng phân tích đúng đơn vị cụm.
- Tránh chỉ lấy các bản ghi liền nhau nếu mục tiêu là toàn bộ chu kỳ.
- Dùng block bootstrap hoặc mô hình chuỗi thời gian khi phù hợp.

## 18. Cận dưới về số mẫu

Không chỉ có cận trên: trong nhiều bài toán, muốn đạt độ chính xác và độ tin cậy nhất định thì phải dùng ít nhất một số mẫu.

Với ước lượng tỷ lệ Bernoulli trong miền tổng quát, cỡ mẫu cần thiết thường có bậc:

\[
m=
\Omega\left(
\frac1{\varepsilon^2}
\right)
\]

để đạt sai số tuyệt đối \(\varepsilon\) trong các trường hợp khó. Nếu cần xác suất thất bại nhỏ, thành phần \(\log(1/\delta)\) cũng xuất hiện trong nhiều mô hình.

Đối với sai số tương đối khi tỷ lệ \(p\) nhỏ, cỡ mẫu thường có bậc:

\[
m=
\Omega\left(
\frac1{p\varepsilon^2}
\right)
\]

theo các giả định Bernoulli chuẩn và miền tham số thích hợp.

### 18.1. Ý nghĩa

Không thể luôn giảm cỡ mẫu bằng cách viết thuật toán thông minh hơn nếu bản thân thông tin trong mỗi mẫu không đủ để phân biệt các trường hợp gần nhau.

### 18.2. Cận dưới phụ thuộc mô hình

Cận dưới mẫu phụ thuộc:

- Phân phối được phép.
- Đại lượng cần ước lượng.
- Sai số tuyệt đối hay tương đối.
- Xác suất thất bại.
- Có được lấy mẫu thích nghi hay không.
- Mỗi truy vấn cung cấp bao nhiêu thông tin.

Không có một cận mẫu duy nhất đúng cho mọi bài toán.

## 19. Thiết kế thuật toán ước lượng từ đầu

Một quy trình thực hành:

1. Xác định đại lượng đích \(\theta\).
2. Chọn sai số tuyệt đối hoặc tương đối.
3. Chọn xác suất thất bại \(\delta\).
4. Xác định tổng thể và khung lấy mẫu.
5. Kiểm tra nguồn thiên lệch và tính đại diện.
6. Chọn lấy mẫu có hoàn lại, không hoàn lại, phân tầng hoặc có trọng số.
7. Xác định giả định độc lập và giới hạn giá trị.
8. Chọn cận Hoeffding, Chebyshev, CLT hoặc phương pháp chuyên biệt.
9. Tính cỡ mẫu \(m\).
10. Ước lượng chi phí đọc, lấy mẫu, tính toán, bộ nhớ và I/O.
11. Chạy thí điểm nếu cần ước lượng phương sai hoặc chi phí.
12. Thu mẫu và tính \(\widehat\theta\).
13. Tính khoảng tin cậy hoặc cận sai số.
14. Nếu có nhiều metric, điều chỉnh xác suất lỗi đồng thời.
15. Nếu lấy mẫu thích nghi, dùng phương pháp hỗ trợ dừng thích nghi.
16. Ghi lại seed, cách chọn mẫu và phiên bản dữ liệu để tái lập.
17. Báo cáo cả ước lượng, sai số, mức tin cậy và giả định.

### 19.1. Mẫu báo cáo

Một báo cáo có thể trình bày:

| Trường | Giá trị cần ghi |
|---|---|
| Đại lượng đích | Tỷ lệ lỗi \(p\) |
| Ước lượng | \(\widehat p\) |
| Cỡ mẫu | \(m\) |
| Sai số mục tiêu | \(\varepsilon\) |
| Xác suất thất bại | \(\delta\) |
| Phương pháp | Hoeffding, CLT, Chebyshev... |
| Thiết kế | Ngẫu nhiên đơn, phân tầng, không hoàn lại... |
| Giả định | Độc lập, bị chặn, phân phối... |
| Chi phí | CPU, wall time, I/O, bộ nhớ |
| Tái lập | Seed, phiên bản dữ liệu, thời điểm |

## 20. Ví dụ tổng hợp: ước lượng tỷ lệ request lỗi

Một dịch vụ muốn ước lượng tỷ lệ request lỗi \(p\). Ta lấy mẫu request theo thiết kế ngẫu nhiên đơn, mỗi mẫu được gắn nhãn lỗi hoặc không lỗi.

Yêu cầu:

\[
\varepsilon=0{,}01,\qquad\delta=0{,}05.
\]

Vì biến Bernoulli nằm trong \([0,1]\), dùng Hoeffding:

\[
m\ge
\frac{\ln(2/0{,}05)}{2(0{,}01)^2}.
\]

\[
m\ge
\frac{\ln40}{0{,}0002}
\approx18444{,}4.
\]

Chọn ít nhất 18445 mẫu.

### 20.1. Ước lượng sau khi lấy mẫu

Giả sử quan sát được 173 request lỗi:

\[
\widehat p=\frac{173}{18445}\approx0{,}00938.
\]

Ước lượng điểm là khoảng 0,938%.

Theo thiết kế đã chọn và cận Hoeffding, xác suất sai số tuyệt đối vượt 1 điểm phần trăm không quá 5%, nếu giả định độc lập và lấy mẫu đại diện được thỏa.

### 20.2. Chi phí

Nếu mỗi mẫu cần đọc một bản ghi 2 KB, lượng dữ liệu đọc xấp xỉ:

\[
18445\times2\text{ KB}\approx36{,}0\text{ MB}.
\]

Nếu mỗi bản ghi cần 0,1 ms CPU để kiểm tra, tổng CPU tuần tự khoảng 1,845 giây. Thời gian tường có thể khác do I/O, truy vấn nguồn, đồng bộ và xử lý song song.

### 20.3. Giới hạn của kết luận

Nếu các request được lấy liên tiếp trong giờ thấp điểm, mẫu có thể không đại diện cho cả ngày. Nếu lỗi tập trung theo một tenant, lấy mẫu không phân tầng có thể bỏ sót tenant đó.

Cận xác suất chỉ có ý nghĩa khi thiết kế lấy mẫu và giả định của nó phù hợp.

## 21. Những lỗi thường gặp

- **Nhầm xác suất đúng với sai số ước lượng.** Một phát biểu nói kết quả đúng; phát biểu kia nói giá trị số gần tham số.
- **Chỉ báo cáo ước lượng điểm.** Cần có sai số hoặc khoảng bất định.
- **Tăng số mẫu để sửa thiên lệch.** Mẫu lớn không khắc phục khung lấy mẫu sai.
- **Dùng công thức độc lập cho dữ liệu tương quan.** Sai số chuẩn có thể bị đánh giá thấp.
- **Nhầm độ chệch với phương sai.** Độ chệch là lệch hệ thống; phương sai là độ phân tán.
- **Chỉ tối ưu phương sai mà bỏ MSE.** Ước lượng có bias lớn vẫn có thể kém.
- **Dùng sai số tuyệt đối khi đại lượng rất nhỏ.** Có thể cần sai số tương đối hoặc hỗn hợp.
- **Dùng sai số tương đối khi giá trị thật gần 0.** Tỷ lệ có thể mất ổn định.
- **Dùng Hoeffding khi dữ liệu không bị chặn.** Giả định của cận không còn đúng.
- **Dùng Chebyshev với phương sai ước lượng như thể đã biết.** Cần tính đến bất định của phương sai.
- **Diễn giải khoảng tin cậy frequentist sai.** Mức phủ thuộc thủ tục lặp lại, không phải xác suất tham số cố định nằm trong khoảng đã quan sát.
- **Lặp Monte Carlo nhưng không độc lập.** Khuếch đại độ tin cậy có thể thất bại.
- **Bỏ qua lỗi một phía/hai phía.** Cách kết hợp kết quả phải phù hợp loại lỗi.
- **Ước lượng sự kiện hiếm bằng mẫu quá nhỏ.** Không thấy sự kiện không có nghĩa xác suất bằng 0.
- **Dừng lấy mẫu khi kết quả trông ổn.** Optional stopping có thể làm sai mức tin cậy.
- **Bỏ điều chỉnh nhiều phép thử.** Nhiều khoảng 95% riêng không tạo thành bảo đảm đồng thời 95%.
- **Coi số quan sát là cỡ mẫu hiệu dụng.** Tương quan làm giảm thông tin độc lập.
- **Không tính chi phí I/O.** Lấy mẫu lớn có thể bị giới hạn bởi đọc dữ liệu.
- **Báo cáo seed nhưng không ghi phiên bản dữ liệu.** Tái lập cần cả cách sinh randomness và nguồn dữ liệu.
- **Không ghi giả định.** Bảo đảm toán học chỉ có hiệu lực trong mô hình đã nêu.

## 22. Bài tập tự kiểm tra

1. Phân biệt đại lượng đích \(\theta\) và ước lượng \(\widehat\theta\).
2. Định nghĩa một ước lượng không chệch.
3. Độ chệch và phương sai khác nhau thế nào?
4. Viết phân rã MSE thành phương sai và bình phương độ chệch.
5. Phân biệt sai số tuyệt đối và sai số tương đối.
6. Phát biểu một bảo đảm \((\varepsilon,\delta)\).
7. Thuật toán Monte Carlo khác Las Vegas ở điểm nào?
8. Vì sao xác suất thuật toán trả đúng khác với xác suất ước lượng nằm gần giá trị thật?
9. Viết công thức sai số chuẩn của trung bình mẫu độc lập.
10. Phát biểu cận Hoeffding cho biến nằm trong \([a,b]\).
11. Suy ra cỡ mẫu Hoeffding theo \(\varepsilon,\delta\).
12. Viết cận Chebyshev cho trung bình của \(m\) mẫu độc lập.
13. Với tỷ lệ Bernoulli, vì sao phương sai của ước lượng là \(p(1-p)/m\)?
14. Muốn giảm sai số mục tiêu một nửa, số mẫu thường thay đổi thế nào?
15. Vì sao tỷ lệ sự kiện nhỏ cần nhiều mẫu để ước lượng sai số tương đối?
16. Khuếch đại bằng bỏ phiếu đa số cần giả định gì?
17. Vì sao không thấy sự kiện nào trong mẫu không chứng minh xác suất bằng 0?
18. Lấy mẫu phân tầng có thể giảm phương sai hoặc thiên lệch như thế nào?
19. Vì sao dừng thích nghi có thể làm mất bảo đảm của khoảng tin cậy cố định mẫu?
20. Nêu các thành phần chi phí cần tính khi chọn cỡ mẫu.

**Đáp án gợi ý**

1. \(\theta\) là giá trị thật cần biết; \(\widehat\theta\) là biến ngẫu nhiên được tính từ mẫu.
2. \(E[\widehat\theta]=\theta\).
3. Bias đo lệch của kỳ vọng so với giá trị thật; variance đo độ phân tán quanh kỳ vọng.
4. \(MSE=Var(\widehat\theta)+Bias(\widehat\theta)^2\).
5. Tuyệt đối là \(|\widehat\theta-\theta|\); tương đối là tỷ số sai số tuyệt đối trên \(|\theta|\), khi \(\theta\ne0\).
6. \(P(|\widehat\theta-\theta|\le\varepsilon)\ge1-\delta\).
7. Monte Carlo có xác suất trả sai bị chặn; Las Vegas luôn đúng nhưng thời gian chạy ngẫu nhiên.
8. Một bên đo đúng/sai của đầu ra; bên kia đo độ gần của giá trị số với tham số.
9. \(SE=\sigma/\sqrt m\).
10. \(P(|\overline X-\mu|\ge\varepsilon)\le2\exp(-2m\varepsilon^2/(b-a)^2)\).
11. \(m\ge (b-a)^2\ln(2/\delta)/(2\varepsilon^2)\).
12. \(P(|\overline X-\mu|\ge\varepsilon)\le\sigma^2/(m\varepsilon^2)\).
13. Vì tổng \(m\) biến Bernoulli độc lập có phương sai \(mp(1-p)\), chia cho \(m^2\).
14. Tăng khoảng bốn lần theo quy luật \(1/\varepsilon^2\).
15. Số lần xuất hiện kỳ vọng thấp; độ lệch chuẩn tương đối phụ thuộc nghịch đảo căn của \(mp\).
16. Các lần chạy độc lập và mỗi lần có xác suất đúng lớn hơn một nửa.
17. Mẫu hữu hạn có thể bỏ lỡ một sự kiện hiếm.
18. Nó bảo đảm các nhóm được quan sát và phân bổ mẫu theo độ biến động/ảnh hưởng.
19. Việc kiểm tra lặp và dừng theo dữ liệu thay đổi phân phối của thủ tục chọn khoảng.
20. Chi phí lấy mẫu, đọc dữ liệu, CPU, khởi tạo, tổng hợp, bộ nhớ, I/O và giao tiếp.

## 23. Ghi nhớ

Một ước lượng cần được mô tả bằng đại lượng đích, phương pháp lấy mẫu, cỡ mẫu, sai số và xác suất thất bại. Độ chệch, phương sai và MSE là các khái niệm khác nhau; mẫu lớn giảm nhiễu ngẫu nhiên nhưng không tự sửa thiên lệch hay tương quan.

Với các mẫu độc lập và bị chặn, Hoeffding cho cỡ mẫu có bậc \(O(\varepsilon^{-2}\log(1/\delta))\). Với phương sai hữu hạn, Chebyshev cho một cận tổng quát hơn nhưng thường bảo thủ. Thuật toán Monte Carlo có thể khuếch đại độ tin cậy bằng các lần chạy độc lập, còn ước lượng từ dữ liệu cần tính cả bất định lấy mẫu.

Cuối cùng, chi phí không chỉ là số mẫu. Cần tính thời gian xử lý từng mẫu, đọc dữ liệu, bộ nhớ, giao tiếp và tổng hợp; đồng thời kiểm tra tính đại diện, sự kiện hiếm, nhiều phép thử và cách dừng. Một bảo đảm xác suất chỉ đáng tin khi giả định của nó khớp với cách dữ liệu được tạo và lấy mẫu.
