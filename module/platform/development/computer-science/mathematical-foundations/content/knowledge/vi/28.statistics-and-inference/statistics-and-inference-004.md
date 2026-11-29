# Ước lượng điểm, độ chệch và tính nhất quán

Một mẫu dữ liệu cho phép tính ra một con số như trung bình thời gian xử lý hoặc tỷ lệ yêu cầu lỗi. Con số đó được dùng để ước lượng một tham số chưa biết của mô hình. Nhưng điều gì khiến quy tắc tính ấy đáng tin cậy?

Hai tiêu chí nền tảng trả lời hai câu hỏi khác nhau:

- **Độ chệch** xét vị trí trung bình của ước lượng qua các mẫu cùng kích thước.
- **Tính nhất quán** xét khả năng ước lượng tiến gần tham số khi kích thước mẫu tăng.

Một ước lượng không chệch vẫn có thể không nhất quán. Một ước lượng chệch ở mọi cỡ mẫu hữu hạn vẫn có thể nhất quán. Bài học xây dựng các định nghĩa, công thức sai số và ví dụ để phân biệt những tính chất đó.

## 1. Mô hình, tham số và dữ liệu

Giả sử dữ liệu được mô tả bởi một họ phân phối:

\[
\{P_\theta:\theta\in\Theta\},
\]

trong đó \(\theta\) là tham số chưa biết và \(\Theta\) là không gian tham số.

Ví dụ, nếu \(X_1,\ldots,X_n\) độc lập cùng Bernoulli\((p)\), tham số cần ước lượng là:

\[
p\in[0,1].
\]

Nếu \(X_i=1\) khi yêu cầu lỗi, \(p\) là xác suất lỗi theo mô hình lấy mẫu đã xác định.

Ký hiệu \(\mathbb E_\theta\) hoặc \(P_\theta\) nhắc rằng kỳ vọng và xác suất phụ thuộc tham số đang giả định. Trong suy luận tần suất của bài, tham số được xem là cố định, còn mẫu ngẫu nhiên.

Không phải cứ có nhiều bản ghi là mô hình độc lập cùng phân phối đã đúng. Cơ chế thu thập, bản ghi lặp, phụ thuộc theo cụm hoặc thay đổi theo thời gian đều có thể ảnh hưởng các tính chất của ước lượng.

## 2. Ước lượng điểm là một quy tắc, không chỉ một con số

Một **ước lượng điểm** là một thống kê:

\[
\widehat\theta_n=T_n(X_1,\ldots,X_n),
\]

dùng dữ liệu để tạo ra một giá trị đại diện cho tham số.

Quy tắc \(T_n\) phải tính được từ dữ liệu và những thông tin đã biết. Không được định nghĩa một ước lượng của \(\theta\) bằng cách sử dụng chính giá trị chưa biết của \(\theta\).

Sau khi quan sát mẫu \(x_1,\ldots,x_n\), ta nhận con số:

\[
\widehat\theta_n^{\mathrm{obs}}=T_n(x_1,\ldots,x_n).
\]

Cần phân biệt:

| Đối tượng | Trước hay sau quan sát? | Có ngẫu nhiên trong mô hình không? |
|---|---|---|
| Tham số \(\theta\) | Đại lượng mục tiêu | Cố định trong cách tiếp cận đang dùng |
| Ước lượng \(\widehat\theta_n\) | Quy tắc áp dụng cho mẫu ngẫu nhiên | Có |
| Giá trị ước lượng quan sát | Kết quả tính từ mẫu cụ thể | Một con số đã biết sau quan sát |

Ví dụ, \(\widehat p_n=(1/n)\sum_iX_i\) là ước lượng. Nếu thấy 12 lỗi trong 400 yêu cầu, giá trị quan sát là \(12/400=0{,}03\).

Một ước lượng điểm tự nó chưa mô tả đầy đủ độ bất định quanh tham số. Sai số chuẩn, khoảng tin cậy hoặc cận xác suất cần thêm phân tích.

## 3. Phân phối lấy mẫu của ước lượng

Dù một mẫu chỉ tạo một con số, những mẫu khác có thể tạo ra các con số khác. Phân phối của \(T_n(X_1,\ldots,X_n)\) dưới mô hình được gọi là **phân phối lấy mẫu** của ước lượng.

Từ phân phối này có thể xét:

\[
\mathbb E_\theta[\widehat\theta_n],
\qquad
\operatorname{Var}_\theta(\widehat\theta_n).
\]

Độ lệch chuẩn của phân phối lấy mẫu thường được gọi là **sai số chuẩn** của ước lượng:

\[
\operatorname{SE}_\theta(\widehat\theta_n)
=\sqrt{\operatorname{Var}_\theta(\widehat\theta_n)}.
\]

Sai số chuẩn là mức biến động của ước lượng qua các mẫu. Nó không đồng nghĩa với sai số thực tế \(|\widehat\theta_n^{\mathrm{obs}}-\theta|\) của mẫu đang có, vì tham số thật chưa biết.

## 4. Định nghĩa độ chệch

Nếu kỳ vọng của ước lượng tồn tại, độ chệch tại tham số \(\theta\) là:

\[
\boxed{
\operatorname{Bias}_\theta(\widehat\theta_n)
=\mathbb E_\theta[\widehat\theta_n]-\theta.
}
\]

Ước lượng **không chệch** nếu:

\[
\boxed{
\mathbb E_\theta[\widehat\theta_n]=\theta
\qquad\text{với mọi }\theta\in\Theta.
}
\]

Với một dãy ước lượng không chệch, đẳng thức phải đúng ở từng cỡ mẫu trong phạm vi được xét.

### 4.1. Không chệch không có nghĩa một mẫu cho đúng tham số

Nếu một ước lượng nhận \(\theta-10\) hoặc \(\theta+10\) đều, nó có kỳ vọng bằng \(\theta\), nhưng mỗi lần đều cách mục tiêu 10 đơn vị.

Ví dụ này mô tả ý nghĩa phân phối lấy mẫu, không phải một công thức tính ước lượng từ tham số chưa biết. Nó cho thấy việc đặt đúng trung tâm chưa kiểm soát độ phân tán.

### 4.2. Độ chệch khác sai số quan sát

Có thể một ước lượng chệch cho một giá trị quan sát gần tham số hơn một ước lượng không chệch trong cùng mẫu. Độ chệch là thuộc tính của quy tắc qua toàn bộ phân phối mẫu, không được xác định bằng một lần kết quả thuận lợi hoặc không thuận lợi.

Tương tự, không thể chứng minh không chệch chỉ bằng cách chạy vài mô phỏng và thấy trung bình gần đúng mục tiêu. Cần tính kỳ vọng hoặc có một lập luận thiết kế phù hợp.

## 5. Ví dụ trung bình mẫu không chệch

Giả sử \(X_1,\ldots,X_n\) có cùng kỳ vọng hữu hạn \(\mu\). Đặt:

\[
\overline X_n=\frac1n\sum_{i=1}^{n}X_i.
\]

Tuyến tính cho:

\[
\mathbb E[\overline X_n]
=\frac1n\sum_i\mathbb E[X_i]
=\mu.
\]

Trung bình mẫu không chệch cho \(\mu\). Bước kỳ vọng này không cần độc lập.

Nếu thêm giả thiết các cặp không tương quan, cùng phương sai hữu hạn \(\sigma^2\), thì:

\[
\operatorname{Var}(\overline X_n)=\frac{\sigma^2}{n}.
\]

Độc lập cùng phân phối với phương sai hữu hạn là một bộ giả thiết đủ thông dụng cho cả hai kết luận. Nhưng không nên trộn vai trò của chúng: tuyến tính xử lý trung tâm, còn phương sai phụ thuộc quan hệ giữa các quan sát.

### Bernoulli

Nếu \(X_i\) độc lập cùng Bernoulli\((p)\):

\[
\widehat p_n=\overline X_n,
\]

\[
\mathbb E_p[\widehat p_n]=p,
\qquad
\operatorname{Var}_p(\widehat p_n)=\frac{p(1-p)}n.
\]

Với \(p\) chưa biết, biểu thức phương sai vẫn là một thuộc tính lý thuyết phụ thuộc tham số. Thay \(p\) bằng \(\widehat p_n\) tạo ra một ước lượng phương sai, không làm tham số thật trở thành đã biết.

## 6. Ước lượng phương sai: vì sao có mẫu số \(n-1\)?

Giả sử mẫu độc lập cùng phân phối, có kỳ vọng \(\mu\), phương sai hữu hạn \(\sigma^2\), và \(n\ge2\).

Xét:

\[
V_n=\frac1n\sum_{i=1}^{n}(X_i-\overline X_n)^2.
\]

Ta có đẳng thức:

\[
\sum_i(X_i-\overline X_n)^2
=\sum_i(X_i-\mu)^2-n(\overline X_n-\mu)^2.
\]

Lấy kỳ vọng:

\[
\begin{aligned}
\mathbb E\left[\sum_i(X_i-\overline X_n)^2\right]
&=n\sigma^2-n\frac{\sigma^2}{n}\\
&=(n-1)\sigma^2.
\end{aligned}
\]

Vì vậy:

\[
\mathbb E[V_n]=\frac{n-1}{n}\sigma^2,
\]

nên độ chệch là:

\[
\operatorname{Bias}(V_n)=-\frac{\sigma^2}{n}.
\]

Nếu dùng:

\[
\boxed{
S_n^2=\frac1{n-1}\sum_i(X_i-\overline X_n)^2,
}
\]

thì:

\[
\boxed{\mathbb E[S_n^2]=\sigma^2.}
\]

Hệ số \(n-1\) hiệu chỉnh độ chệch trong bài toán ước lượng phương sai quần thể theo giả thiết nêu trên.

Nếu mục tiêu chỉ là phương sai của mô hình chọn đều một bản ghi trong tập dữ liệu cố định đã có, mẫu số \(n\) lại là định nghĩa đúng cho chính phân phối hữu hạn đó. Mục tiêu suy luận quyết định ý nghĩa của công thức.

Ngoài ra, lấy căn của một ước lượng không chệch không tự tạo ra ước lượng không chệch cho căn tham số. Từ \(\mathbb E[S_n^2]=\sigma^2\) không suy ra \(\mathbb E[S_n]=\sigma\).

## 7. Sai số bình phương trung bình: kết hợp chệch và biến động

Nếu ước lượng có mômen bậc hai hữu hạn, định nghĩa:

\[
\operatorname{MSE}_\theta(\widehat\theta_n)
=\mathbb E_\theta[(\widehat\theta_n-\theta)^2].
\]

Đặt \(m=\mathbb E_\theta[\widehat\theta_n]\). Viết:

\[
\widehat\theta_n-\theta
=(\widehat\theta_n-m)+(m-\theta).
\]

Bình phương rồi lấy kỳ vọng; tích chéo triệt tiêu vì \(\mathbb E[\widehat\theta_n-m]=0\). Do đó:

\[
\boxed{
\operatorname{MSE}_\theta(\widehat\theta_n)
=\operatorname{Var}_\theta(\widehat\theta_n)
+\operatorname{Bias}_\theta(\widehat\theta_n)^2.
}
\]

Một ước lượng không chệch có MSE bằng phương sai. Một ước lượng chệch có thể có MSE nhỏ hơn nếu việc giảm phương sai lớn hơn phần bình phương chệch được thêm vào.

### Ví dụ so sánh tại một tham số cụ thể

Giả sử hai ước lượng có:

| Ước lượng | Độ chệch | Phương sai | MSE |
|---|---:|---:|---:|
| A | 0 | 9 | 9 |
| B | 1 | 4 | 5 |

Theo tiêu chí sai số bình phương trung bình tại tham số đang xét, B tốt hơn A dù B chệch.

Bảng không chứng minh B tốt hơn tại mọi tham số. Khi so sánh các quy tắc, phải xem MSE như một hàm của tham số hoặc chỉ rõ phạm vi mà kết luận đúng.

## 8. Định nghĩa tính nhất quán

Dãy ước lượng \(\widehat\theta_n\) **nhất quán theo xác suất** cho \(\theta\) nếu với mọi \(\varepsilon>0\):

\[
\boxed{
P_\theta(|\widehat\theta_n-\theta|>\varepsilon)
\longrightarrow0
\qquad(n\to\infty).
}
\]

Ký hiệu:

\[
\widehat\theta_n\xrightarrow{P_\theta}\theta.
\]

Muốn gọi một quy tắc nhất quán trên mô hình, tính chất phải đúng với từng \(\theta\) thuộc không gian tham số đang xét.

Diễn giải: với một ngưỡng sai số dương cố định, xác suất sai số vượt ngưỡng tiến về 0 khi cỡ mẫu tăng.

Tính nhất quán không nói:

- Có một cỡ mẫu hữu hạn sau đó mọi mẫu đều cho đúng tham số.
- Sai số giảm ở từng lần thêm một quan sát.
- Ước lượng không chệch tại mỗi \(n\).
- Tốc độ hội tụ luôn đủ nhanh cho cỡ mẫu thực tế.

Ngoài tính nhất quán theo xác suất, còn có những khái niệm mạnh hơn như hội tụ gần chắc chắn. Trong bài, “nhất quán” mặc định là dạng theo xác suất trên.

## 9. Một điều kiện đủ: độ chệch và phương sai cùng tiến về 0

Theo Markov áp dụng cho bình phương sai số:

\[
P_\theta(|\widehat\theta_n-\theta|>\varepsilon)
\le\frac{\operatorname{MSE}_\theta(\widehat\theta_n)}{\varepsilon^2}.
\]

Vì thế, nếu:

\[
\operatorname{Bias}_\theta(\widehat\theta_n)\to0,
\qquad
\operatorname{Var}_\theta(\widehat\theta_n)\to0,
\]

thì MSE tiến về 0 và ước lượng nhất quán.

\[
\boxed{\operatorname{MSE}_\theta(\widehat\theta_n)\to0
\quad\Longrightarrow\quad
\widehat\theta_n\xrightarrow{P_\theta}\theta.}
\]

MSE tiến về 0 còn được gọi là hội tụ trung bình bình phương về tham số. Đây là một điều kiện đủ mạnh hơn hội tụ theo xác suất, không phải một tương đương vô điều kiện.

### Trung bình mẫu

Dưới giả thiết độc lập cùng kỳ vọng \(\mu\) và cùng phương sai hữu hạn \(\sigma^2\):

\[
\operatorname{MSE}(\overline X_n)=\frac{\sigma^2}{n}\to0.
\]

Do đó trung bình mẫu nhất quán. Đây là một chứng minh trực tiếp bằng kiểm soát phương sai; các phiên bản luật số lớn có thể cho kết luận dưới những điều kiện khác rộng hơn.

## 10. Không chệch nhưng không nhất quán

Giả sử \(X_i\) độc lập cùng Bernoulli\((p)\), và xét quy tắc:

\[
T_n=X_1
\qquad\text{với mọi }n.
\]

Ta có:

\[
\mathbb E_p[T_n]=p.
\]

Quy tắc không chệch, nhưng bỏ qua mọi dữ liệu mới. Với \(p=1/2\):

\[
|T_n-p|=\frac12
\]

trong mọi kết quả. Chọn \(\varepsilon=1/4\):

\[
P_{1/2}(|T_n-1/2|>1/4)=1
\]

với mọi \(n\). Xác suất này không tiến về 0, nên quy tắc không nhất quán trên mô hình.

Không chệch chỉ bảo đảm đúng trung tâm. Nếu độ biến động không giảm, ước lượng vẫn có thể ở xa tham số với xác suất đáng kể dù danh sách dữ liệu ngày càng dài.

## 11. Chệch ở cỡ mẫu hữu hạn nhưng nhất quán

Giả sử trung bình mẫu \(\overline X_n\) được xây từ các biến độc lập cùng kỳ vọng \(\mu\), phương sai hữu hạn \(\sigma^2\). Đặt:

\[
T_n=\frac{n}{n+1}\overline X_n.
\]

Kỳ vọng:

\[
\mathbb E[T_n]=\frac{n}{n+1}\mu,
\]

nên:

\[
\operatorname{Bias}(T_n)=-\frac{\mu}{n+1}.
\]

Với \(\mu\ne0\), nó chệch ở mọi cỡ mẫu hữu hạn. Nhưng độ chệch tiến về 0. Phương sai:

\[
\operatorname{Var}(T_n)
=\left(\frac{n}{n+1}\right)^2\frac{\sigma^2}{n}
=\frac{n\sigma^2}{(n+1)^2}\to0.
\]

Do đó \(T_n\) nhất quán cho \(\mu\).

MSE là:

\[
\operatorname{MSE}(T_n)
=\frac{n\sigma^2+\mu^2}{(n+1)^2}.
\]

Công thức cho phép so sánh với MSE \(\sigma^2/n\) của trung bình mẫu tại các giá trị tham số cụ thể. Không có kết luận tự động rằng thu nhỏ luôn tốt hơn hoặc luôn kém hơn.

Ví dụ này tách rõ hai tính chất: có độ chệch ở \(n\) hữu hạn không ngăn một dãy ước lượng hội tụ đúng mục tiêu.

## 12. Một ví dụ dựa trên cực đại mẫu

Cho \(X_1,\ldots,X_n\) độc lập cùng phân phối đều trên \([0,\theta]\), với \(\theta>0\). Cần ước lượng đầu mút trên \(\theta\). Đặt:

\[
M_n=\max(X_1,\ldots,X_n).
\]

Với \(0\le x\le\theta\):

\[
P_\theta(M_n\le x)
=\prod_{i=1}^{n}P_\theta(X_i\le x)
=\left(\frac x\theta\right)^n.
\]

Suy ra mật độ cực đại:

\[
f_{M_n}(x)=\frac{nx^{n-1}}{\theta^n}
\qquad(0<x<\theta).
\]

Kỳ vọng:

\[
\mathbb E_\theta[M_n]
=\int_0^\theta x\frac{nx^{n-1}}{\theta^n}\,dx
=\frac n{n+1}\theta.
\]

Vì vậy cực đại mẫu chệch xuống, với độ chệch \(-\theta/(n+1)\).

### 12.1. Chứng minh nhất quán trực tiếp

Với \(0<\varepsilon<\theta\), vì \(M_n\le\theta\):

\[
\begin{aligned}
P_\theta(|M_n-\theta|>\varepsilon)
&=P_\theta(M_n<\theta-\varepsilon)\\
&=\left(1-\frac\varepsilon\theta\right)^n\\
&\longrightarrow0.
\end{aligned}
\]

Với \(\varepsilon\ge\theta\), xác suất sai số vượt ngưỡng bằng 0. Do đó \(M_n\) nhất quán.

Có thể hiệu chỉnh thành:

\[
\widetilde\theta_n=\frac{n+1}{n}M_n,
\]

để được ước lượng không chệch. Cả hai quy tắc đều nhất quán, nhưng hiệu chỉnh hữu hạn thay đổi các đặc điểm sai số và miền giá trị đầu ra.

Ví dụ cũng cho thấy không phải tham số nào cũng nên ước lượng bằng trung bình mẫu. Cấu trúc mô hình quyết định thống kê mang thông tin trực tiếp về tham số.

## 13. Nhất quán không tự bảo đảm mọi mômen hội tụ

Một sự kiện rất hiếm có thể mang giá trị ước lượng rất lớn. Khi đó ước lượng vẫn tiến gần tham số theo xác suất nhưng kỳ vọng hoặc MSE không nhất thiết tiến tới giá trị mong muốn.

Xét mẫu Bernoulli\((p)\) độc lập với không gian tham số \(0<p<1\). Đặt:

\[
T_n=\overline X_n+2^n\mathbf1_{\{X_1=\cdots=X_n=0\}}.
\]

Quy tắc tính được hoàn toàn từ dữ liệu. Nó giống trung bình mẫu trừ khi toàn bộ mẫu bằng 0; xác suất ngoại lệ là:

\[
(1-p)^n\to0.
\]

Với mọi \(\varepsilon>0\):

\[
P_p(|T_n-p|>\varepsilon)
\le P_p(|\overline X_n-p|>\varepsilon)+(1-p)^n
\to0.
\]

Vì vậy \(T_n\) nhất quán với từng \(p\in(0,1)\).

Nhưng kỳ vọng là:

\[
\mathbb E_p[T_n]
=p+2^n(1-p)^n
=p+[2(1-p)]^n.
\]

Tại \(p=1/2\), độ chệch bằng 1 với mọi \(n\), không tiến về 0.

Đây là một ví dụ được tạo để phân biệt các khái niệm, không phải một đề xuất ước lượng tỷ lệ thực tế: đầu ra có thể vượt xa miền tham số \((0,1)\). Nó chứng minh rằng không được đổi giới hạn theo xác suất với kỳ vọng khi chưa có điều kiện kiểm soát phù hợp.

Nếu một dãy ước lượng bị chặn trong một miền hữu hạn cố định và hội tụ theo xác suất về tham số, sự kiểm soát thêm đó loại trừ kiểu giá trị hiếm bùng nổ trong ví dụ. Điều kiện về tính bị chặn hoặc khả tích đều có vai trò trong việc suy ra hội tụ mômen.

## 14. Tính nhất quán luôn gắn với mô hình và đại lượng mục tiêu

Giả sử chỉ các yêu cầu thành công mới có bản ghi đầy đủ. Trung bình trên các bản ghi đó có thể hội tụ rất ổn định về trung bình của nhóm được quan sát, nhưng tham số cần hỏi lại là trung bình của mọi yêu cầu.

Ngay cả khi số bản ghi tăng vô hạn, quy tắc có thể hội tụ về một đại lượng khác mục tiêu. Tính ổn định của con số không tự chứng minh tính nhất quán cho đúng tham số.

Tương tự, nếu hệ thống thay đổi theo thời gian, một dãy mẫu trộn nhiều giai đoạn có thể không thỏa mô hình cùng phân phối. Các định lý cho trung bình mẫu không được áp dụng chỉ từ việc \(n\) tăng.

Trước khi xét độ chệch hoặc nhất quán, cần xác định:

- Phân phối lấy mẫu hoặc thiết kế chọn mẫu.
- Tham số mục tiêu của chính mô hình đó.
- Quy tắc xử lý thiếu dữ liệu, trọng số và các quan sát phụ thuộc.
- Cách cỡ mẫu tăng và nguồn dữ liệu mới được bổ sung.

Một công thức đại số đúng dưới mô hình sai mục tiêu vẫn không trả lời được câu hỏi ban đầu.

## 15. Phân biệt các tiêu chí khi đánh giá một ước lượng

| Tiêu chí | Câu hỏi được trả lời |
|---|---|
| Không chệch | Kỳ vọng của quy tắc ở cỡ mẫu đang xét có bằng tham số không? |
| Phương sai nhỏ | Quy tắc biến động qua các mẫu mạnh hay yếu quanh kỳ vọng của nó? |
| MSE nhỏ | Bình phương sai số trung bình, gồm cả chệch và biến động, lớn hay nhỏ? |
| Nhất quán | Với từng ngưỡng sai số cố định, xác suất sai số vượt ngưỡng có tiến về 0 không? |
| Tốc độ hội tụ | Cỡ mẫu cần tăng như thế nào để sai số giảm? |
| Độ bền với mô hình | Kết luận có thay đổi mạnh khi có ngoại lệ hoặc giả thiết bị lệch không? |

Không một tiêu chí đơn lẻ thay thế tất cả tiêu chí khác. Nhất quán là tính chất tiệm cận, nên hai quy tắc cùng nhất quán vẫn có thể rất khác nhau ở cỡ mẫu thực tế.

Không chệch cũng không bảo đảm tồn tại một ước lượng tốt nhất theo mọi mục tiêu. Muốn so sánh, cần nói rõ hàm mất mát, phạm vi tham số và những điều kiện đang được giữ.

## 16. Quy trình phân tích một ước lượng điểm

1. Viết tham số cần ước lượng và mô hình dữ liệu.
2. Viết quy tắc \(T_n\) chỉ dùng dữ liệu và thông tin đã biết.
3. Tính \(\mathbb E_\theta[T_n]\), kiểm tra điều kiện tồn tại rồi suy ra độ chệch.
4. Tính hoặc chặn phương sai; giữ các hiệp phương sai nếu quan sát phụ thuộc.
5. Kết hợp thành MSE khi mômen bậc hai hữu hạn.
6. Để xét nhất quán, chứng minh trực tiếp xác suất sai số tiến về 0 hoặc dùng một điều kiện đủ phù hợp.
7. Không suy ra tính nhất quán chỉ vì độ chệch tiến về 0, cũng không suy ra không chệch chỉ vì mô phỏng cho kết quả đẹp.
8. Diễn giải giới hạn kết luận: tham số nào, cỡ mẫu nào và giả thiết nào.

Nếu chỉ có một bộ dữ liệu, các tính chất của quy tắc không được kiểm tra đầy đủ bằng việc nhìn một giá trị ước lượng. Cần dựa vào mô hình hoặc thiết kế để phân tích phân phối lấy mẫu.

## 17. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách sửa |
|---|---|
| Không chệch nghĩa là mọi mẫu đều cho đúng tham số | Nó là một đẳng thức kỳ vọng qua mẫu |
| Không chệch tự động nhất quán | Cần kiểm soát xác suất sai số; quy tắc dùng mãi \(X_1\) là phản ví dụ |
| Có chệch ở \(n\) hữu hạn thì không thể nhất quán | Chệch và phương sai có thể cùng tiến về 0 |
| Độ chệch tiến về 0 là đủ | Phương sai hoặc phần đuôi vẫn có thể không giảm |
| Nhất quán nghĩa là sai số giảm đều trên từng dãy | Hội tụ theo xác suất không có ý nghĩa đó |
| Nhất quán cho phép lấy giới hạn bên trong mọi kỳ vọng | Cần điều kiện kiểm soát mômen hoặc khả tích phù hợp |
| Ước lượng không chệch luôn có MSE nhỏ nhất | Một quy tắc chệch có thể giảm phương sai đủ nhiều |
| \(S_n^2\) không chệch nên \(S_n\) cũng không chệch | Kỳ vọng không đi qua căn bậc hai như một phép tuyến tính |
| Tỷ lệ mẫu là xác suất thật đã biết | Nó là một giá trị ước lượng của tham số theo mô hình |
| Con số ổn định khi thêm dữ liệu là đã đúng mục tiêu | Nó có thể hội tụ về tham số của nhóm bị chọn lọc |

## 18. Bài tập tự kiểm tra

### Bài 1: tính độ chệch

Một ước lượng \(T_n\) có \(\mathbb E_\theta[T_n]=\theta+2/n\). Nó có không chệch ở từng cỡ mẫu hữu hạn không? Độ chệch có tiến về 0 không?

**Gợi ý lời giải:** Nó chệch \(2/n\) ở mọi \(n\) hữu hạn, nhưng độ chệch tiến về 0. Chưa đủ thông tin để kết luận nhất quán nếu chưa kiểm soát thêm biến động hoặc xác suất sai số.

### Bài 2: MSE

Một ước lượng có độ chệch \(-0{,}5\) và phương sai 2. Tính MSE.

**Gợi ý lời giải:** \(2+(-0{,}5)^2=2{,}25\).

### Bài 3: điều kiện đủ cho nhất quán

Biết độ chệch của \(T_n\) bằng \(1/n\), phương sai bằng \(4/n\). Chứng minh nhất quán theo xác suất.

**Gợi ý lời giải:** MSE bằng \(4/n+1/n^2\to0\). Markov trên bình phương sai số cho xác suất sai số vượt \(\varepsilon\) không quá \((4/n+1/n^2)/\varepsilon^2\), tiến về 0.

### Bài 4: quy tắc bỏ qua dữ liệu

Mẫu độc lập cùng phân phối có kỳ vọng \(\mu\). Quy tắc \(T_n=X_1\) có không chệch không? Vì sao không thể kết luận nhất quán chỉ từ việc \(n\) tăng?

**Gợi ý lời giải:** Nó không chệch nếu kỳ vọng tồn tại. Phân phối của quy tắc không đổi khi thêm dữ liệu; nếu \(X_1\) không tập trung tại \(\mu\), xác suất sai số đáng kể có thể giữ nguyên.

### Bài 5: hiệu chỉnh phương sai

Mẫu độc lập cùng phân phối có phương sai \(\sigma^2\), \(n=5\). Ước lượng \(V_5=(1/5)\sum_i(X_i-\overline X_5)^2\) có kỳ vọng bằng bao nhiêu? Nhân với hệ số nào để không chệch?

**Gợi ý lời giải:** Kỳ vọng bằng \((4/5)\sigma^2\). Nhân với \(5/4\), tương đương thay mẫu số bằng 4.

### Bài 6: ước lượng đầu mút

Trong mô hình đều trên \([0,\theta]\), cực đại mẫu có kỳ vọng \(n\theta/(n+1)\). Tìm độ chệch của cực đại và một hiệu chỉnh không chệch không sử dụng \(\theta\).

**Gợi ý lời giải:** Độ chệch bằng \(-\theta/(n+1)\). Quy tắc \(((n+1)/n)M_n\) không chệch và chỉ dùng dữ liệu cùng cỡ mẫu.

## 19. Những điều cần nắm vững

Ước lượng điểm là một hàm của mẫu ngẫu nhiên. Độ chệch so sánh kỳ vọng của quy tắc với tham số ở một cỡ mẫu; tính nhất quán xét xác suất sai số khi cỡ mẫu tăng. Hai tiêu chí liên quan nhưng không tương đương.

MSE phân rã thành phương sai cộng bình phương độ chệch và cho một cách chứng minh nhất quán khi tiến về 0. Mọi kết luận phải gắn với mô hình dữ liệu và đúng tham số mục tiêu; nhiều dữ liệu hoặc một con số ổn định không tự thay thế những giả thiết đó.
