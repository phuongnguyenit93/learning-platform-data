# Ứng dụng kỳ vọng vào số lần thử và thời gian chờ

Trong nhiều quá trình ngẫu nhiên, ta không biết chính xác khi nào một sự kiện sẽ xảy ra. Một yêu cầu có thể cần gửi lại vài lần trước khi thành công, một thuật toán có thể thử nhiều lựa chọn trước khi tìm được kết quả phù hợp, hoặc một hệ thống phải chờ đủ dữ liệu mới chuyển sang bước tiếp theo. Thay vì liệt kê mọi thời điểm có thể xảy ra, ta thường quan tâm đến **số lần thử trung bình** hoặc **thời gian chờ kỳ vọng**.

Kỳ vọng biến một quy trình lặp thành đại lượng có thể tính toán. Với các lần thử Bernoulli độc lập có xác suất thành công không đổi, thời gian chờ tuân theo phân phối hình học. Khi cần nhiều lần thành công, ta dùng phân phối nhị thức âm. Với những quy trình có trạng thái như chờ hai thành công liên tiếp hoặc thu thập đủ các loại đối tượng, ta có thể lập phương trình kỳ vọng theo trạng thái.

## 1. Kỳ vọng của số lần thử đến thành công đầu tiên

Giả sử một phép thử được lặp lại cho đến khi thành công. Mỗi lần thử:

- Chỉ có hai kết quả: thành công hoặc thất bại.
- Có xác suất thành công \(p\), với \(0<p\leq1\).
- Độc lập với các lần thử trước.
- Có cùng xác suất thành công \(p\) ở mọi lần thử.

Gọi \(T\) là số lần thử cần thực hiện cho đến khi xuất hiện thành công đầu tiên. Khi đó \(T\) nhận các giá trị \(1,2,3,\ldots\).

Để \(T=k\), cần có \(k-1\) lần thất bại liên tiếp, sau đó là một lần thành công. Đặt \(q=1-p\), ta có:

\[
\boxed{P(T=k)=q^{k-1}p,\qquad k\geq1.}
\]

Đây là **phân phối hình học** theo quy ước đếm cả lần thử thành công. Một số tài liệu định nghĩa biến hình học là số lần thất bại trước thành công đầu tiên; khi đó biến nhận giá trị \(0,1,2,\ldots\) và có kỳ vọng khác đi một đơn vị.

## 2. Tính kỳ vọng thời gian chờ bằng tổng xác suất đuôi

Với biến ngẫu nhiên nguyên không âm \(T\), ta có công thức tổng đuôi:

\[
\mathbb{E}[T]=\sum_{k=0}^{\infty}P(T>k),
\]

miễn là tổng hội tụ. Ý tưởng là mỗi lần thử thứ \(k+1\) chỉ được thực hiện nếu sau \(k\) lần đầu vẫn chưa thành công.

Trong mô hình Bernoulli:

\[
P(T>k)=q^k,
\]

vì cần thất bại trong cả \(k\) lần đầu. Do đó:

\[
\begin{aligned}
\mathbb{E}[T]
&=\sum_{k=0}^{\infty}q^k\\
&=1+q+q^2+\cdots\\
&=\frac{1}{1-q}\\
&=\boxed{\frac{1}{p}}.
\end{aligned}
\]

Vậy số lần thử kỳ vọng đến thành công đầu tiên là:

\[
\boxed{\mathbb{E}[T]=\frac1p}.
\]

Kết quả này trực giác: nếu xác suất thành công mỗi lần là 0,2 thì trung bình cần 5 lần thử để có thành công đầu tiên. Điều đó không có nghĩa lần thử thứ năm chắc chắn thành công; một lần chạy có thể thành công ngay lần đầu hoặc kéo dài lâu hơn nhiều.

### Ví dụ

Một yêu cầu gửi đến dịch vụ có xác suất được xử lý thành công là \(p=0.25\). Giả sử mỗi lần gửi độc lập và xác suất này không đổi. Số lần gửi kỳ vọng đến khi thành công là:

\[
\mathbb{E}[T]=\frac{1}{0.25}=4.
\]

Ta kỳ vọng cần 4 lần gửi, tính cả lần thành công.

## 3. Xác suất chờ không quá một số lần thử

Ngoài kỳ vọng, ta có thể tính xác suất thành công trong một giới hạn số lần thử.

Sự kiện \(T\leq n\) nghĩa là đã có ít nhất một lần thành công trong \(n\) lần đầu. Biến cố đối là cả \(n\) lần đều thất bại:

\[
\boxed{
P(T\leq n)=1-(1-p)^n
}.
\]

Tương tự:

\[
P(T>n)=(1-p)^n.
\]

Nếu muốn xác định số lần thử tối thiểu \(n\) để xác suất thành công đạt ít nhất mức \(1-\alpha\), ta cần:

\[
1-(1-p)^n\geq1-\alpha.
\]

Với \(0<p<1\) và \(0<\alpha<1\), biến đổi được:

\[
n\geq\frac{\ln\alpha}{\ln(1-p)}.
\]

Do số lần thử là số nguyên, số lần thử tối thiểu là:

\[
\boxed{
n_{\min}=
\left\lceil\frac{\ln\alpha}{\ln(1-p)}\right\rceil
}.
\]

### Ví dụ: Đạt xác suất thành công ít nhất 95%

Một lần thử có xác suất thành công \(p=0.2\). Ta muốn xác suất có ít nhất một lần thành công đạt từ 95% trở lên. Đặt \(\alpha=0.05\):

\[
n_{\min}
=\left\lceil\frac{\ln(0.05)}{\ln(0.8)}\right\rceil
=\lceil13.43\ldots\rceil
=14.
\]

Kiểm tra:

\[
P(T\leq14)=1-0.8^{14}\approx0.956.
\]

Với 13 lần thử:

\[
P(T\leq13)=1-0.8^{13}\approx0.945.
\]

Vì vậy cần ít nhất 14 lần thử để đạt mục tiêu đã đặt ra.

## 4. Phương sai của số lần thử đến thành công đầu tiên

Với \(T\) có phân phối hình học và đếm cả lần thành công, phương sai là:

\[
\boxed{
\operatorname{Var}(T)=\frac{1-p}{p^2}
}.
\]

Độ lệch chuẩn:

\[
\sigma_T=\frac{\sqrt{1-p}}{p}.
\]

Phương sai cho biết số lần thử có thể phân tán quanh kỳ vọng đến mức nào. Khi \(p\) nhỏ, không chỉ kỳ vọng \(1/p\) lớn mà độ biến động cũng tăng nhanh.

Ví dụ, với \(p=0.25\):

\[
\mathbb{E}[T]=4,\qquad
\operatorname{Var}(T)=\frac{0.75}{0.25^2}=12.
\]

Độ lệch chuẩn là \(\sqrt{12}\approx3.46\) lần thử. Vì vậy, chỉ biết kỳ vọng bằng 4 chưa mô tả đầy đủ độ không chắc chắn của thời gian chờ.

## 5. Chờ đến khi có đủ \(r\) lần thành công

Một số quy trình cần nhiều hơn một thành công. Ví dụ, hệ thống chỉ hoàn tất khi nhận đủ 3 phản hồi hợp lệ, hoặc thuật toán lặp cho đến khi thu được 5 mẫu thỏa điều kiện.

Giả sử các phép thử Bernoulli độc lập, cùng xác suất thành công \(p\). Gọi \(T_r\) là số lần thử cần thiết để đạt lần thành công thứ \(r\).

Để \(T_r=k\):

- Trong \(k-1\) lần đầu phải có đúng \(r-1\) lần thành công.
- Lần thử thứ \(k\) phải thành công.

Có \(\binom{k-1}{r-1}\) cách bố trí \(r-1\) lần thành công trong \(k-1\) vị trí đầu. Vì thế:

\[
\boxed{
P(T_r=k)
=\binom{k-1}{r-1}p^r(1-p)^{k-r},
\quad k=r,r+1,\ldots
}.
\]

Đây là **phân phối nhị thức âm** theo quy ước đếm tổng số lần thử cho đến thành công thứ \(r\).

### Kỳ vọng và phương sai

Có thể xem \(T_r\) là tổng thời gian chờ giữa các lần thành công liên tiếp:

\[
T_r=G_1+G_2+\cdots+G_r,
\]

trong đó mỗi \(G_i\) là số lần thử từ sau thành công trước đó (hoặc từ lúc bắt đầu) đến thành công tiếp theo. Nhờ tính độc lập của các phép thử Bernoulli, các khoảng chờ này độc lập và cùng có phân phối hình học với tham số \(p\).

Do đó:

\[
\boxed{\mathbb{E}[T_r]=\frac{r}{p}}
\]

và:

\[
\boxed{
\operatorname{Var}(T_r)=\frac{r(1-p)}{p^2}
}.
\]

### Ví dụ: Chờ đủ ba phản hồi thành công

Một dịch vụ có xác suất xử lý thành công mỗi yêu cầu là \(p=0.6\). Các lần thử độc lập và hệ thống cần đủ 3 phản hồi thành công. Số lần thử kỳ vọng là:

\[
\mathbb{E}[T_3]=\frac{3}{0.6}=5.
\]

Phương sai:

\[
\operatorname{Var}(T_3)
=\frac{3\cdot0.4}{0.6^2}
=\frac{10}{3}.
\]

## 6. Chuyển số lần thử thành thời gian chờ

Kỳ vọng số lần thử chưa phải thời gian thực tế nếu mỗi lần thử mất một khoảng thời gian. Giả sử mỗi lần thử mất đúng \(c\) đơn vị thời gian và các lần thử được thực hiện liên tiếp, không có thời gian chờ phụ. Nếu \(T\) là số lần thử đến thành công đầu tiên, tổng thời gian là:

\[
W=cT.
\]

Theo tính tuyến tính của kỳ vọng:

\[
\boxed{\mathbb{E}[W]=c\mathbb{E}[T]=\frac{c}{p}}.
\]

### Ví dụ: Thử kết nối lại

Một ứng dụng gửi yêu cầu kết nối. Mỗi lần thử mất 2 giây, xác suất kết nối thành công là \(0.4\), các lần thử độc lập và thời gian giữa các lần thử không đổi. Khi đó:

\[
\mathbb{E}[T]=\frac1{0.4}=2.5
\]

và:

\[
\mathbb{E}[W]=2\cdot2.5=5\text{ giây}.
\]

Giá trị 5 giây là thời gian chờ trung bình theo mô hình. Nó không phải giới hạn tối đa; nếu liên tục thất bại, thời gian chờ có thể dài hơn.

### Thời lượng mỗi lần thử là biến ngẫu nhiên

Gọi \(C_i\) là thời lượng của lần thử thứ \(i\). Nếu các thời lượng có cùng kỳ vọng \(c\), độc lập với kết quả thành công/thất bại và độc lập với lịch sử trước đó, thì:

\[
W=\sum_{i=1}^{T}C_i.
\]

Ta có thể viết:

\[
W=\sum_{i=1}^{\infty}C_i\mathbf{1}_{\{T\geq i\}}.
\]

Sự kiện \(T\geq i\) có nghĩa là \(i-1\) lần đầu đều thất bại, nên có xác suất \(q^{i-1}\). Theo giả thiết độc lập giữa thời lượng và kết quả:

\[
\begin{aligned}
\mathbb{E}[W]
&=\sum_{i=1}^{\infty}
\mathbb{E}[C_i]P(T\geq i)\\
&=c\sum_{i=1}^{\infty}q^{i-1}\\
&=\boxed{\frac{c}{p}}.
\end{aligned}
\]

Nếu thời lượng của một lần thử phụ thuộc vào việc lần thử đó thành công hay thất bại, hoặc phụ thuộc vào lịch sử trước đó, không thể tự động nhân \(c/p\). Khi ấy cần tính kỳ vọng theo từng trường hợp hoặc xây dựng mô hình trạng thái phù hợp.

### Thời gian chờ giữa các lần thử thay đổi

Giả sử lần thử thứ \(i\) chỉ được thực hiện nếu \(i-1\) lần trước thất bại, và thời lượng của lần thử thứ \(i\) có kỳ vọng \(c_i\), độc lập với các kết quả thử. Khi đó:

\[
\boxed{
\mathbb{E}[W]
=\sum_{i=1}^{\infty}q^{i-1}c_i
}.
\]

Công thức này hữu ích khi hệ thống dùng thời gian chờ tăng dần giữa các lần thử, chẳng hạn cơ chế *exponential backoff*. Cần xác định rõ \(c_i\) là thời lượng của lần gửi, thời gian chờ trước lần gửi hay tổng thời gian của một chu kỳ; mô hình phải dùng nhất quán cùng một cách đo.

## 7. Chờ một mẫu gồm nhiều thành công liên tiếp

Không phải mọi bài toán chờ đều có phân phối hình học. Nếu điều kiện thành công phụ thuộc vào kết quả của những lần thử trước, các cơ hội thành công không còn được mô hình hóa như những phép thử độc lập đơn giản với cùng một xác suất cho sự kiện mục tiêu.

Ví dụ, tung đồng xu cân đối liên tục cho đến khi xuất hiện hai mặt ngửa liên tiếp. Gọi:

- Trạng thái 0: hiện tại chưa có mặt ngửa nào liên tiếp ở cuối chuỗi.
- Trạng thái 1: lần tung gần nhất là mặt ngửa, nên đã có một mặt ngửa liên tiếp.
- Trạng thái kết thúc: đã xuất hiện HH.

Đặt \(E_0\) là số lần tung kỳ vọng còn cần từ trạng thái 0, và \(E_1\) là số lần tung kỳ vọng còn cần từ trạng thái 1.

Từ trạng thái 0, ta phải tung một lần:

- Với xác suất \(1/2\), ra sấp và quay lại trạng thái 0.
- Với xác suất \(1/2\), ra ngửa và chuyển sang trạng thái 1.

Do đó:

\[
E_0=1+\frac12E_0+\frac12E_1.
\]

Từ trạng thái 1:

- Với xác suất \(1/2\), ra ngửa và hoàn tất, không còn lần tung nào.
- Với xác suất \(1/2\), ra sấp và quay lại trạng thái 0.

Vì vậy:

\[
E_1=1+\frac12E_0.
\]

Thay phương trình thứ hai vào phương trình thứ nhất:

\[
\begin{aligned}
E_0
&=1+\frac12E_0+\frac12\left(1+\frac12E_0\right),\\
\frac14E_0&=\frac32,\\
E_0&=\boxed{6}.
\end{aligned}
\]

Vậy số lần tung kỳ vọng để xuất hiện hai mặt ngửa liên tiếp là 6. Kết quả lớn hơn 4, là số lần tung kỳ vọng để có hai mặt ngửa tổng cộng, vì hai mặt ngửa cần xuất hiện liên tiếp.

Phương pháp lập phương trình theo trạng thái có thể áp dụng cho các mẫu dài hơn, chuỗi ký hiệu, giao thức truyền tin hoặc thuật toán chờ một cấu hình nhất định.

## 8. Ứng dụng: Thu thập đủ các loại đối tượng

Một bài toán chờ kinh điển là **bài toán người sưu tập phiếu** (*coupon collector*). Có \(n\) loại phiếu; mỗi lần nhận được một phiếu, mọi loại đều có xác suất \(1/n\), độc lập qua các lần nhận. Ta muốn biết cần bao nhiêu lần nhận kỳ vọng để thu thập đủ cả \(n\) loại.

Khi đã có \(k\) loại khác nhau, còn \(n-k\) loại chưa có. Xác suất lần tiếp theo nhận được một loại mới là:

\[
p_k=\frac{n-k}{n}.
\]

Số lần nhận kỳ vọng để có thêm một loại mới, kể từ trạng thái đang có \(k\) loại, là:

\[
\frac{1}{p_k}=\frac{n}{n-k}.
\]

Để thu thập đủ mọi loại, ta trải qua các giai đoạn từ \(k=0\) đến \(k=n-1\). Theo tính tuyến tính của kỳ vọng:

\[
\begin{aligned}
\mathbb{E}[T]
&=\sum_{k=0}^{n-1}\frac{n}{n-k}\\
&=n\left(1+\frac12+\frac13+\cdots+\frac1n\right).
\end{aligned}
\]

Đặt \(H_n=\sum_{j=1}^{n}1/j\) là số điều hòa thứ \(n\), ta có:

\[
\boxed{\mathbb{E}[T]=nH_n}.
\]

Với \(n\) lớn:

\[
H_n\approx\ln n+\gamma,
\]

trong đó \(\gamma\) là hằng số Euler–Mascheroni. Vì vậy:

\[
\mathbb{E}[T]\approx n\ln n+\gamma n.
\]

### Ví dụ

Một hệ thống có 4 loại thông điệp, mỗi lần quan sát nhận được một loại với xác suất bằng nhau. Số lần quan sát kỳ vọng để thấy đủ cả bốn loại là:

\[
\begin{aligned}
\mathbb{E}[T]
&=4\left(1+\frac12+\frac13+\frac14\right)\\
&=4\cdot\frac{25}{12}\\
&=\frac{25}{3}\approx8.33.
\end{aligned}
\]

Mặc dù chỉ có 4 loại, số lần quan sát kỳ vọng lớn hơn 8 vì những lần xuất hiện lại loại đã có không giúp hoàn thành bộ sưu tập.

## 9. Kỳ vọng thời gian chờ khi xác suất thành công thay đổi theo trạng thái

Trong một số hệ thống, xác suất thành công ở lần thử tiếp theo phụ thuộc vào trạng thái hiện tại. Ví dụ, một thuật toán có thể thu hẹp miền tìm kiếm sau mỗi lần thử; một giao thức có thể điều chỉnh cách gửi lại; hoặc một quy trình có thể có nhiều trạng thái tiến triển.

Ta có thể đặt \(E_s\) là thời gian kỳ vọng còn lại để đạt mục tiêu khi hệ thống đang ở trạng thái \(s\). Nếu từ trạng thái \(s\), một bước tiêu tốn một đơn vị thời gian và chuyển sang trạng thái \(t\) với xác suất \(P(s,t)\), phương trình kỳ vọng là:

\[
\boxed{
E_s=1+\sum_{t\text{ chưa kết thúc}}P(s,t)E_t
}.
\]

Các trạng thái kết thúc có thời gian chờ còn lại bằng 0 nên không cần thêm vào tổng. Nếu mỗi bước có thời lượng khác nhau, thay số 1 bằng kỳ vọng thời lượng của bước ở trạng thái \(s\).

Đây là hệ phương trình tuyến tính đối với các \(E_s\). Khi số trạng thái hữu hạn và mục tiêu có thể đạt được với xác suất 1 cùng thời gian kỳ vọng hữu hạn, ta có thể giải hệ để tìm thời gian chờ từ từng trạng thái.

Ví dụ tung hai đồng xu liên tiếp chờ HH ở phần trước là một mô hình trạng thái nhỏ. Việc xác định đúng thông tin cần lưu trong trạng thái rất quan trọng: trạng thái phải đủ để dự đoán phân phối của bước tiếp theo mà không cần toàn bộ lịch sử trước đó.

## 10. Tính toán số lần thử và thời gian chờ bằng Python

Các công thức cơ bản có thể được tính trực tiếp:

~~~python
from math import ceil, log


def expected_trials_until_success(p):
    if not 0 < p <= 1:
        raise ValueError("p must be in (0, 1]")
    return 1 / p


def probability_success_within(n, p):
    if n < 0 or not 0 <= p <= 1:
        raise ValueError("n must be non-negative and p in [0, 1]")
    return 1 - (1 - p) ** n


def trials_for_target_probability(p, target):
    if not 0 < p <= 1 or not 0 < target < 1:
        raise ValueError("p must be in (0, 1] and target in (0, 1)")
    if p == 1:
        return 1
    return ceil(log(1 - target) / log(1 - p))


p = 0.2
print(expected_trials_until_success(p))       # 5.0
print(probability_success_within(14, p))      # about 0.956
print(trials_for_target_probability(p, 0.95)) # 14
~~~

Đoạn mã dùng công thức giải tích, không mô phỏng ngẫu nhiên. Khi \(p\) rất nhỏ hoặc số lần thử rất lớn, phép tính lũy thừa có thể gặp vấn đề về độ chính xác số thực; trong ứng dụng số học cần chọn cách tính ổn định phù hợp.

Ta cũng có thể mô phỏng để quan sát phân phối thời gian chờ:

~~~python
import random


def simulate_waiting_time(p, trials=10000):
    total = 0
    for _ in range(trials):
        count = 0
        while random.random() >= p:
            count += 1
        count += 1  # Include the successful trial.
        total += count
    return total / trials


print(simulate_waiting_time(0.25))
~~~

Giá trị mô phỏng sẽ dao động quanh kỳ vọng lý thuyết \(1/p=4\). Tăng số lần mô phỏng thường làm trung bình thực nghiệm ổn định hơn, nhưng không bảo đảm một kết quả mô phỏng cụ thể phải bằng chính xác kỳ vọng.

## 11. Những giả thiết cần kiểm tra

Các công thức \(1/p\), \(r/p\) và phân phối hình học hoặc nhị thức âm dựa trên mô hình Bernoulli với xác suất thành công cố định. Trước khi áp dụng, cần xem xét:

1. **Xác suất có giữ nguyên không?** Nếu xác suất thay đổi sau mỗi lần thử, công thức hình học cơ bản không còn áp dụng trực tiếp.
2. **Các lần thử có độc lập không?** Nếu một thất bại làm thay đổi trạng thái hoặc xác suất thành công của lần sau, cần mô hình phụ thuộc hoặc mô hình trạng thái.
3. **Thành công được định nghĩa thế nào?** Cần xác định rõ điều kiện dừng: thành công đầu tiên, đủ \(r\) thành công hay một mẫu liên tiếp.
4. **Thời lượng mỗi lần thử là bao nhiêu?** Số lần thử và thời gian thực tế là hai đại lượng khác nhau.
5. **Có thời gian chờ giữa các lần thử không?** Nếu có, phải đưa thời gian chờ vào tổng thời lượng.
6. **Mục tiêu có thể không bao giờ đạt không?** Nếu xác suất đạt mục tiêu nhỏ hơn 1, thời gian chờ có thể vô hạn với xác suất dương và kỳ vọng có thể vô hạn.

Trường hợp \(p=0\), thành công không thể xảy ra trong mô hình Bernoulli cố định, nên thời gian chờ là vô hạn. Trường hợp \(p=1\), thành công xảy ra ngay lần thử đầu và \(T=1\).

## 12. Lỗi thường gặp

- **Đếm số lần thất bại thay vì tổng số lần thử:** nếu \(T\) tính cả lần thành công thì \(\mathbb{E}[T]=1/p\); số lần thất bại trước thành công có kỳ vọng \((1-p)/p\).
- **Nhầm kỳ vọng với giới hạn tối đa:** \(1/p\) là trung bình, không phải số lần thử tối đa.
- **Dùng \(1/p\) cho nhiều thành công:** để đạt lần thành công thứ \(r\), kỳ vọng là \(r/p\) trong mô hình Bernoulli độc lập cùng tham số.
- **Dùng công thức hình học cho điều kiện liên tiếp:** chờ hai thành công bất kỳ khác với chờ hai thành công liên tiếp.
- **Giả sử độc lập khi lấy mẫu không hoàn lại:** xác suất thành công thay đổi sau mỗi lần chọn.
- **Nhân kỳ vọng số lần thử với thời lượng mà không nêu giả thiết:** công thức \(\mathbb{E}[W]=c/p\) cần thời lượng cố định hoặc các giả thiết độc lập phù hợp.
- **Coi các giai đoạn chờ có cùng xác suất:** trong bài toán thu thập đủ loại, xác suất nhận được loại mới giảm khi số loại đã thu thập tăng.
- **Bỏ qua thời gian chờ phụ:** thời gian backoff, truyền lại hoặc xử lý sau thất bại có thể làm thời gian thực tế khác thời gian gửi thuần túy.

## 13. Bài tập tự kiểm tra

**Bài 1.** Một phép thử độc lập có xác suất thành công \(p=0.1\). Số lần thử kỳ vọng đến thành công đầu tiên là bao nhiêu?

**Đáp án:**

\[
\mathbb{E}[T]=\frac{1}{0.1}=10.
\]

**Bài 2.** Với xác suất thành công mỗi lần là \(p=0.3\), xác suất có ít nhất một thành công trong 5 lần thử là bao nhiêu?

**Đáp án:**

\[
P(T\leq5)=1-0.7^5=0.83193.
\]

**Bài 3.** Một thao tác mất cố định 0.5 giây mỗi lần và có xác suất thành công 0.2. Các lần thử độc lập, không có thời gian nghỉ giữa chúng. Thời gian chờ kỳ vọng đến thành công là bao nhiêu?

**Đáp án:**

\[
\mathbb{E}[W]=\frac{0.5}{0.2}=2.5\text{ giây}.
\]

**Bài 4.** Một quy trình cần đủ 4 lần thành công. Mỗi lần thử độc lập có xác suất thành công 0.8. Số lần thử kỳ vọng là bao nhiêu?

**Đáp án:**

\[
\mathbb{E}[T_4]=\frac{4}{0.8}=5.
\]

**Bài 5.** Tung đồng xu cân đối liên tục cho đến khi xuất hiện hai mặt ngửa liên tiếp. Số lần tung kỳ vọng là bao nhiêu?

**Đáp án:** Đặt \(E_0\) là kỳ vọng khi chưa có mặt ngửa liên tiếp ở cuối chuỗi, \(E_1\) là kỳ vọng khi đã có một mặt ngửa liên tiếp:

\[
E_0=1+\frac12E_0+\frac12E_1,\qquad
E_1=1+\frac12E_0.
\]

Giải hệ được \(E_0=6\) lần tung.

**Bài 6.** Có 3 loại thẻ, mỗi lần rút độc lập và mỗi loại có xác suất \(1/3\). Số lần rút kỳ vọng để thu thập đủ cả ba loại là bao nhiêu?

**Đáp án:**

\[
\mathbb{E}[T]
=3\left(1+\frac12+\frac13\right)
=\frac{11}{2}=5.5.
\]

**Bài 7.** Một lần thử có xác suất thành công 0.25. Cần ít nhất bao nhiêu lần thử độc lập để xác suất có ít nhất một thành công đạt từ 90%?

**Đáp án:**

\[
n_{\min}
=\left\lceil\frac{\ln(0.1)}{\ln(0.75)}\right\rceil
=9.
\]

Kiểm tra \(1-0.75^9\approx0.9249\), còn \(1-0.75^8\approx0.8999\), nên 9 lần là tối thiểu.

Kỳ vọng giúp ước lượng số lần thử và thời gian chờ của một quy trình ngẫu nhiên. Để dùng đúng công thức, cần xác định rõ điều kiện dừng, xác suất thành công, tính độc lập và thời lượng mỗi lần thử. Với các quy trình có nhiều trạng thái hoặc điều kiện liên tiếp, phương trình kỳ vọng theo trạng thái cho phép mở rộng cách phân tích vượt ra ngoài mô hình hình học đơn giản.
