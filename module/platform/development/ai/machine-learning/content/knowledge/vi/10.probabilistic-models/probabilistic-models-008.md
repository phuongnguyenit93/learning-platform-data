# Expectation-Maximization và vòng lặp suy luận, cập nhật tham số

Một hệ thống AI thường quan sát được **kết quả** nhưng không biết đầy đủ **cơ chế đã tạo ra kết quả đó**. Ví dụ, ta có dữ liệu những lượt tung đồng xu, nhưng không biết lượt nào dùng đồng xu A hay B; có các đơn hàng với đặc trưng thời gian và quãng đường, nhưng không biết chúng thuộc nhóm hành vi nào. Nếu gán nhóm trước rồi mới ước lượng tham số, ta đang giả định điều cần phải khám phá. Nếu chờ biết chính xác nhóm mới ước lượng được tham số, ta lại mắc vào vòng phụ thuộc.

**Expectation-Maximization (EM)** giải quyết một lớp bài toán như vậy bằng cách **luân phiên giữa suy luận về biến ẩn và cập nhật tham số mô hình**. Trong chương **Mô hình xác suất** của mô-đun **AI_MACHINE_LEARNING**, EM là ví dụ quan trọng cho việc mô hình hóa bất định, suy luận trên dữ liệu chưa quan sát đầy đủ và học tham số. Nó bổ sung cho hướng tìm kiếm và suy luận dựa trên luật; trong thực hành học máy cổ điển, EM thường được dùng với mô hình hỗn hợp và dữ liệu có biến ẩn. Việc chuẩn bị dữ liệu, tạo đặc trưng, so sánh mô hình, phân tích sai số và đánh giá khả năng khái quát hóa vẫn quan trọng như với bất kỳ phương pháp học máy nào.

Bài học dùng **mô hình trộn hai đồng xu** làm ví dụ tính tay và cài đặt Python từ đầu, sau đó liên hệ đến **Gaussian Mixture Model (GMM)**. Các số liệu là **giả định dành cho học tập**, không phải dữ liệu từ hệ thống thực tế.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **dữ liệu quan sát**, **biến ẩn** và **tham số** trong một mô hình xác suất.
2. Viết likelihood của dữ liệu quan sát khi cần **lấy tổng qua các khả năng của biến ẩn**.
3. Giải thích và thực hiện hai bước **E-step** và **M-step** của EM, bao gồm công thức trách nhiệm (*responsibility*) và cập nhật tham số.
4. Tính tay **một vòng EM** cho mô hình trộn hai đồng xu, kiểm tra các xác suất và kết quả số.
5. Cài đặt EM bằng Python với phép tính log-likelihood ổn định về số, tiêu chí dừng và nhiều khởi tạo.
6. Nhận biết **cực trị cục bộ, nhãn nhóm hoán đổi, suy biến, khả năng không định danh**, và những giới hạn khi áp dụng EM cho bài toán thực tế.
7. Đánh giá kết quả bằng dữ liệu chưa dùng để ước lượng tham số và lựa chọn phương pháp phù hợp với mục tiêu nghiệp vụ.

## 1. Vì sao phải suy luận và cập nhật tham số xen kẽ?

### 1.1. Ba loại đại lượng

Giả sử một hệ thống ghi lại kết quả của nhiều **lượt thử**. Trong mỗi lượt, một đồng xu được chọn rồi tung nhiều lần, nhưng người ghi chép **không lưu tên đồng xu**.

| Ký hiệu | Loại đại lượng | Trong ví dụ |
| --- | --- | --- |
| `x_i` | Quan sát thứ \(i\) | Số lần ngửa \(h_i\) trong \(n_i\) lần tung |
| `z_i` | Biến ẩn | Đồng xu được chọn trong lượt \(i\): A hay B |
| `\theta` | Tham số cần học | Xác suất chọn A và xác suất ngửa của A, B |

Ta muốn ước lượng:

\[
\theta=(\pi,p_A,p_B),
\]

với:

- \(\pi=P(z_i=A)\): xác suất chọn đồng xu A trước mỗi lượt.
- \(1-\pi=P(z_i=B)\): xác suất chọn đồng xu B.
- \(p_A=P(\text{ngửa}\mid A)\): xác suất ngửa khi tung A.
- \(p_B=P(\text{ngửa}\mid B)\): xác suất ngửa khi tung B.

Điều kiện là \(0\le\pi,p_A,p_B\le1\). Trong phần tính toán thực hành, ta **khởi tạo bên trong khoảng mở** \((0,1)\) để tránh \(\log 0\).

### 1.2. Biến ẩn không phải dữ liệu bị thiếu tùy ý

**Biến ẩn** là đại lượng có vai trò trong mô hình nhưng không được quan sát trực tiếp; nó có thể là nhóm trộn, trạng thái ẩn, hay nhãn không được ghi. Dữ liệu bị khuyết một cột cũng có thể được đưa vào mô hình như biến chưa quan sát, **nếu** giả định xác suất và cơ chế thiếu dữ liệu được xác định phù hợp.

Không được hiểu EM là “thuật toán tự động điền mọi dữ liệu thiếu”. Nếu dữ liệu thiếu có thiên lệch hoặc cơ chế thu thập không được mô hình hóa, EM vẫn có thể đưa ra tham số sai lệch.

### 1.3. Cách nghĩ về vòng phụ thuộc

Để biết một lượt thử “giống đồng xu A đến mức nào”, cần biết \(p_A,p_B,\pi\). Ngược lại, để ước lượng \(p_A\) từ các lượt thử, ta muốn biết lượt nào do A tạo ra. EM phá vòng phụ thuộc bằng **ước lượng mềm**:

1. **Giữ tham số hiện có** và tính xác suất mỗi lượt thử thuộc A hay B.
2. **Giữ các xác suất thuộc nhóm vừa tính** và cập nhật tham số sao cho dữ liệu được giải thích tốt hơn.
3. Lặp lại cho tới khi đạt tiêu chí dừng.

~~~mermaid
flowchart TD
    A["Chọn mô hình và tham số khởi tạo θ⁽⁰⁾"] --> E["E-step: suy luận P(z | x, θ hiện tại)"]
    E --> M["M-step: cập nhật θ bằng kỳ vọng log-likelihood"]
    M --> C["Đo log-likelihood, thay đổi tham số, kiểm tra lỗi"]
    C --> D{"Đã đạt điều kiện dừng?"}
    D -->|"Chưa"| E
    D -->|"Có"| R["Báo cáo tham số, độ phù hợp và độ bất định"]
~~~

Từ “Expectation” có nghĩa tính **kỳ vọng** theo phân phối của biến ẩn; “Maximization” có nghĩa **tối đa hóa** một hàm mục tiêu theo tham số. Nó không nhất thiết là việc đếm nhóm rồi cập nhật bằng giá trị trung bình đơn giản — điều đó chỉ đúng trong một số mô hình đặc biệt.

## 2. Mô hình xác suất và observed-data likelihood

### 2.1. Phân phối chung của dữ liệu và nhóm ẩn

Đặt \(x_i=(h_i,n_i)\), trong đó \(n_i>0\), \(h_i\in\{0,\ldots,n_i\}\). Giả sử trong một lượt, tất cả \(n_i\) lần tung dùng **cùng một đồng xu**, các lần tung độc lập có điều kiện theo đồng xu đã chọn. Ta dùng phân phối nhị thức:

\[
\operatorname{Bin}(h\mid n,p)
=\binom{n}{h}p^h(1-p)^{n-h}.
\]

Nếu biết đồng xu là A:

\[
P(x_i,z_i=A\mid\theta)
=\pi\operatorname{Bin}(h_i\mid n_i,p_A).
\]

Nếu biết đồng xu là B:

\[
P(x_i,z_i=B\mid\theta)
=(1-\pi)\operatorname{Bin}(h_i\mid n_i,p_B).
\]

Vì **không quan sát \(z_i\)**, xác suất quan sát một lượt là tổng của hai khả năng:

\[
\boxed{
P(x_i\mid\theta)=
\pi\operatorname{Bin}(h_i\mid n_i,p_A)
+(1-\pi)\operatorname{Bin}(h_i\mid n_i,p_B)
}.
\]

Với \(N\) lượt độc lập có điều kiện theo \(\theta\):

\[
L(\theta;X)=\prod_{i=1}^{N}P(x_i\mid\theta),
\quad
\ell(\theta;X)
=\sum_{i=1}^{N}\log P(x_i\mid\theta).
\]

\(\ell\) là **log-likelihood của dữ liệu quan sát** (*observed-data log-likelihood*). Tối đa hóa \(\ell\) tương đương tối đa hóa \(L\) khi xác suất dương, nhưng cộng log ổn định và tiện hơn nhân nhiều xác suất nhỏ.

### 2.2. Vì sao tối ưu trực tiếp khó hơn khi có biến ẩn?

Nếu ta **biết \(z_i\)**, có thể tính riêng số lần ngửa và tổng số lần tung của từng đồng xu để ước lượng \(p_A,p_B\). Nhưng khi \(z_i\) ẩn, mỗi thành phần likelihood có **tổng hai xác suất**, và phép lấy log đặt bên ngoài tổng:

\[
\ell(\theta;X)=
\sum_i
\log\!\left[
\pi \operatorname{Bin}(h_i\mid n_i,p_A)
+(1-\pi)\operatorname{Bin}(h_i\mid n_i,p_B)
\right].
\]

Tham số \(\pi,p_A,p_B\) vì thế phụ thuộc lẫn nhau qua các tổng trong log. EM dùng phân phối của \(z_i\) để biến bài toán này thành những bước tối ưu có cấu trúc dễ xử lý hơn.

**Quan trọng:** EM không yêu cầu mọi mô hình phải có công thức cập nhật đóng. Nếu không giải M-step được bằng một công thức, có thể dùng bộ tối ưu số hoặc bước cải thiện mục tiêu (*generalized EM*) với điều kiện theo dõi mục tiêu rõ ràng.

## 3. EM dưới dạng suy luận hậu nghiệm và tối đa hóa kỳ vọng

### 3.1. E-step: tính responsibility

Ở vòng lặp \(t\), giả sử tham số hiện tại là:

\[
\theta^{(t)}=(\pi^{(t)},p_A^{(t)},p_B^{(t)}).
\]

Ta tính xác suất hậu nghiệm một lượt \(i\) thuộc đồng xu A:

\[
\gamma_{iA}^{(t)}
=P(z_i=A\mid x_i,\theta^{(t)}).
\]

Theo Bayes:

\[
\boxed{
\gamma_{iA}^{(t)}
=\frac{
\pi^{(t)}\operatorname{Bin}(h_i\mid n_i,p_A^{(t)})
}{
\pi^{(t)}\operatorname{Bin}(h_i\mid n_i,p_A^{(t)})
+(1-\pi^{(t)})\operatorname{Bin}(h_i\mid n_i,p_B^{(t)})
}
}.
\]

Với hai thành phần:

\[
\gamma_{iB}^{(t)}=1-\gamma_{iA}^{(t)}.
\]

Đây là **gán nhóm mềm**: một lượt có thể có 80% xác suất thuộc A và 20% thuộc B. Không được hiểu rằng trong thực tế lượt đó đã dùng “0,8 đồng xu A”; xác suất là cách biểu diễn **độ không chắc chắn về biến ẩn**.

Vì hệ số \(\binom{n_i}{h_i}\) xuất hiện ở cả tử và mẫu, nó **triệt tiêu khi tính trách nhiệm** của hai đồng xu trong cùng lượt. Tuy nhiên, khi tính **giá trị log-likelihood đầy đủ** để báo cáo, vẫn cần tính phân phối xác suất đúng (bao gồm hệ số nhị thức).

### 3.2. M-step: cập nhật tham số bằng các thống kê có trọng số

Giữ các \(\gamma^{(t)}\) vừa tính cố định. M-step tối đa hóa kỳ vọng log-likelihood dữ liệu đầy đủ:

\[
Q(\theta\mid\theta^{(t)})
=\mathbb{E}_{Z\mid X,\theta^{(t)}}
\bigl[\log P(X,Z\mid\theta)\bigr].
\]

Với mô hình hai đồng xu, kết quả:

\[
\boxed{\pi^{(t+1)}
=\frac{1}{N}\sum_{i=1}^{N}\gamma_{iA}^{(t)}}
\]

\[
\boxed{
p_A^{(t+1)}
=\frac{\sum_i\gamma_{iA}^{(t)}h_i}
{\sum_i\gamma_{iA}^{(t)}n_i}
}
\]

\[
\boxed{
p_B^{(t+1)}
=\frac{\sum_i(1-\gamma_{iA}^{(t)})h_i}
{\sum_i(1-\gamma_{iA}^{(t)})n_i}
}.
\]

**Cách đọc:**

- \(\sum_i\gamma_{iA}\) là “**số lượt thử kỳ vọng thuộc A**”; chia cho \(N\) để có xác suất chọn A.
- \(\sum_i\gamma_{iA}h_i\) là “**số lần ngửa kỳ vọng được gán cho A**”.
- \(\sum_i\gamma_{iA}n_i\) là “**tổng số lần tung kỳ vọng được gán cho A**”.
- Lấy số lần ngửa kỳ vọng chia số lần tung kỳ vọng để cập nhật xác suất ngửa.

Không được tính \(p_A\) bằng trung bình **không trọng số** của \(h_i/n_i\) nếu các lượt có số lần tung \(n_i\) khác nhau; công thức đúng cho mô hình này phải tính trọng số theo cả responsibility và **số lần tung**.

### 3.3. Thế nào là một vòng EM?

Một **vòng** gồm:

1. Từ \(\theta^{(t)}\), tính **toàn bộ** responsibilities \(\gamma^{(t)}\).
2. Từ **cùng bộ** \(\gamma^{(t)}\), cập nhật **toàn bộ** \(\theta^{(t+1)}\).
3. Tính log-likelihood quan sát \(\ell(\theta^{(t+1)};X)\), kiểm tra hội tụ và lặp.

Không nên vừa cập nhật tham số A sau một lượt rồi dùng ngay tham số A mới để tính trách nhiệm của lượt tiếp theo nếu đang định cài đặt **batch EM chuẩn**. Cách đó là một thuật toán cập nhật tuần tự khác và cần cơ sở phân tích riêng.

## 4. Ví dụ tính tay: một vòng EM với hai đồng xu

Giả sử ba lượt thử được ghi nhận:

| Lượt \(i\) | Số lần ngửa \(h_i\) | Số lần tung \(n_i\) | Đồng xu nào đã chọn? |
| ---: | ---: | ---: | --- |
| 1 | 2 | 2 | Không biết |
| 2 | 1 | 2 | Không biết |
| 3 | 0 | 2 | Không biết |

Tham số ban đầu:

\[
\pi^{(0)}=0{,}5,\qquad
p_A^{(0)}=0{,}8,\qquad
p_B^{(0)}=0{,}2.
\]

**Giả định:** A có xu hướng ngửa, B có xu hướng sấp, và mỗi lượt chọn ngẫu nhiên một đồng xu theo cùng \(\pi\). Ta chưa biết đồng xu nào thực sự tạo ra từng lượt.

### 4.1. E-step: tính khả năng quan sát và trách nhiệm

Với lượt 1 có \(h=2,n=2\):

\[
\begin{aligned}
\operatorname{Bin}(2\mid2,0{,}8)&=0{,}8^2=0{,}64,\\
\operatorname{Bin}(2\mid2,0{,}2)&=0{,}2^2=0{,}04,\\
\gamma_{1A}^{(0)}
&=\frac{0{,}5\times0{,}64}
{0{,}5\times0{,}64+0{,}5\times0{,}04}\\
&=\frac{16}{17}\approx 0{,}94118.
\end{aligned}
\]

Với lượt 2, \(h=1,n=2\):

\[
\operatorname{Bin}(1\mid2,0{,}8)
=\binom21(0{,}8)(0{,}2)=0{,}32.
\]

Tương tự, \(\operatorname{Bin}(1\mid2,0{,}2)=0{,}32\), nên:

\[
\gamma_{2A}^{(0)}=0{,}5.
\]

Với lượt 3, \(h=0,n=2\), ta có \(\operatorname{Bin}(0\mid2,0{,}8)=0{,}04\) và \(\operatorname{Bin}(0\mid2,0{,}2)=0{,}64\), nên:

\[
\gamma_{3A}^{(0)}
=\frac{0{,}5\times0{,}04}
{0{,}5\times0{,}04+0{,}5\times0{,}64}
=\frac1{17}\approx0{,}05882.
\]

Tổng hợp:

| Lượt | \(P(x_i\mid z_i=A)\) | \(P(x_i\mid z_i=B)\) | \(\gamma_{iA}\) | \(\gamma_{iB}\) |
| ---: | ---: | ---: | ---: | ---: |
| 1 (2/2 ngửa) | 0,64 | 0,04 | \(16/17\approx0{,}94118\) | \(1/17\approx0{,}05882\) |
| 2 (1/2 ngửa) | 0,32 | 0,32 | \(1/2=0{,}5\) | \(1/2=0{,}5\) |
| 3 (0/2 ngửa) | 0,04 | 0,64 | \(1/17\approx0{,}05882\) | \(16/17\approx0{,}94118\) |

Mỗi hàng phải thỏa **\(\gamma_{iA}+\gamma_{iB}=1\)**. Nếu tổng khác 1 đáng kể, nhiều khả năng công thức Bayes hoặc phép chuẩn hóa bị sai.

### 4.2. M-step: cập nhật tham số

Tổng trách nhiệm A:

\[
\sum_i\gamma_{iA}
=\frac{16}{17}+\frac12+\frac1{17}
=\frac32.
\]

Vì có \(N=3\) lượt:

\[
\boxed{\pi^{(1)}=\frac{3/2}{3}=0{,}5.}
\]

Xác suất ngửa mới của A:

\[
\begin{aligned}
p_A^{(1)}
&=\frac{(16/17)\times2+(1/2)\times1+(1/17)\times0}
{(16/17)\times2+(1/2)\times2+(1/17)\times2}\\
&=\frac{81/34}{3}
=\boxed{\frac{27}{34}\approx0{,}79412}.
\end{aligned}
\]

Với B:

\[
\begin{aligned}
p_B^{(1)}
&=\frac{(1/17)\times2+(1/2)\times1+(16/17)\times0}
{(1/17)\times2+(1/2)\times2+(16/17)\times2}\\
&=\frac{21/34}{3}
=\boxed{\frac7{34}\approx0{,}20588}.
\end{aligned}
\]

Kết quả sau **một vòng EM**:

| Tham số | Trước EM | Sau một vòng |
| --- | ---: | ---: |
| \(\pi\) | 0,50000 | **0,50000** |
| \(p_A\) | 0,80000 | **0,79412** |
| \(p_B\) | 0,20000 | **0,20588** |

Tham số **không phải đáp án cuối cùng** chỉ sau một vòng; ta phải dùng giá trị mới cho vòng kế tiếp, và kiểm tra log-likelihood tới khi đáp ứng tiêu chí dừng. Bộ ba lượt ngắn này **chỉ để minh họa phép tính**, không đủ để suy ra đáng tin tham số của hai đồng xu thực tế; xem thêm vấn đề định danh ở mục 8.2.

### 4.3. Kiểm tra log-likelihood ngay từ dữ liệu

Ở tham số ban đầu, xác suất quan sát ba lượt lần lượt bằng:

\[
P(h=2)=0{,}34,\quad
P(h=1)=0{,}32,\quad
P(h=0)=0{,}34.
\]

Do đó:

\[
\ell(\theta^{(0)};X)
=\log(0{,}34)+\log(0{,}32)+\log(0{,}34)
\approx -3{,}297.
\]

Sau cập nhật, ta có thể tính lại các xác suất bằng \(\theta^{(1)}\); log-likelihood **không giảm** theo tính chất EM lý tưởng khi mỗi bước E và M được thực hiện đúng cho **cùng một tập dữ liệu và mô hình**. Trong thực hành tính số, chênh lệch rất nhỏ có thể do sai số làm tròn; nếu giảm rõ rệt thì cần kiểm tra công thức, mã và cách đo likelihood.

> Lưu ý: trong ví dụ **rời rạc** này, log-likelihood là **số âm** vì log của xác suất nhỏ hơn 1 là số âm. “Tăng” nghĩa là đi từ \(-3{,}40\) lên \(-3{,}30\), chứ không phải bắt buộc thành số dương. Với dữ liệu liên tục, log của **mật độ** có thể dương; không áp dụng nhận xét về dấu số một cách máy móc cho GMM.

## 5. Cài đặt EM từ đầu bằng Python

Đoạn mã dưới đây **tự chứa**, chạy với Python 3 và chỉ dùng thư viện chuẩn `math`. Dữ liệu đầu vào là những cặp `(h, n)`: số lần ngửa và số lần tung trong từng lượt. Không có bước gán cứng lượt 1 cho A hay lượt 3 cho B.

### 5.1. Công cụ tính log xác suất ổn định

Với nhiều lần tung, xác suất nhị thức có thể rất nhỏ, dễ bị làm tròn về 0 nếu nhân trực tiếp. Vì vậy, ta cộng trong **miền log** rồi sử dụng công thức **log-sum-exp**:

\[
\log(e^a+e^b)
=m+\log(e^{a-m}+e^{b-m}),\quad
m=\max(a,b).
\]

~~~python
from math import exp, isfinite, lgamma, log, log1p

observations = [(2, 2), (1, 2), (0, 2)]


def validate_data(data):
    if not data:
        raise ValueError("Cần có ít nhất một lượt thử")
    for h, n in data:
        if not isinstance(h, int) or not isinstance(n, int):
            raise ValueError("h và n phải là số nguyên")
        if n <= 0 or h < 0 or h > n:
            raise ValueError("Cần n > 0 và 0 <= h <= n")


def validate_parameters(theta):
    pi, p_a, p_b = theta
    if not all(isfinite(v) and 0 < v < 1 for v in theta):
        raise ValueError("Các xác suất phải hữu hạn và nằm trong (0,1)")
    return pi, p_a, p_b


def log_binomial(h, n, p):
    # log(C(n,h) * p**h * (1-p)**(n-h))
    log_coefficient = (
        lgamma(n + 1) - lgamma(h + 1) - lgamma(n - h + 1)
    )
    return log_coefficient + h * log(p) + (n - h) * log1p(-p)


def logsumexp2(a, b):
    m = max(a, b)
    return m + log(exp(a - m) + exp(b - m))


def log_components(h, n, theta):
    pi, p_a, p_b = validate_parameters(theta)
    return (
        log(pi) + log_binomial(h, n, p_a),
        log1p(-pi) + log_binomial(h, n, p_b),
    )


def observed_log_likelihood(data, theta):
    return sum(
        logsumexp2(*log_components(h, n, theta))
        for h, n in data
    )
~~~

`lgamma(n+1)-lgamma(h+1)-lgamma(n-h+1)` tương đương \(\log\binom nh\), cho phép tránh việc tính giai thừa rất lớn. `log1p(-p)` giúp tính \(\log(1-p)\) chính xác hơn khi \(p\) rất nhỏ. Các đoạn mã giả định \(0<p<1\); với dữ liệu dẫn đến ước lượng đúng bằng 0 hoặc 1 phải dùng cách xử lý biên/phân phối tiên nghiệm phù hợp, không đơn giản lấy log của 0.

### 5.2. E-step và M-step theo công thức

~~~python
def expectation_step(data, theta):
    gamma_a = []
    for h, n in data:
        log_a, log_b = log_components(h, n, theta)
        normalizer = logsumexp2(log_a, log_b)
        gamma_a.append(exp(log_a - normalizer))
    return gamma_a


def maximization_step(data, gamma_a):
    if len(data) != len(gamma_a):
        raise ValueError("Số trách nhiệm không khớp số lượt")

    count = len(data)
    weight_a = sum(gamma_a)
    weight_b = count - weight_a
    if weight_a <= 0 or weight_b <= 0:
        raise ValueError("Một thành phần có trọng số bằng 0")

    pi_new = weight_a / count
    total_toss_a = sum(
        g * n for (h, n), g in zip(data, gamma_a)
    )
    total_toss_b = sum(
        (1 - g) * n for (h, n), g in zip(data, gamma_a)
    )
    heads_a = sum(
        g * h for (h, n), g in zip(data, gamma_a)
    )
    heads_b = sum(
        (1 - g) * h for (h, n), g in zip(data, gamma_a)
    )

    p_a_new = heads_a / total_toss_a
    p_b_new = heads_b / total_toss_b
    result = (pi_new, p_a_new, p_b_new)
    return validate_parameters(result)


validate_data(observations)
initial = (0.5, 0.8, 0.2)
gamma = expectation_step(observations, initial)
updated = maximization_step(observations, gamma)

print("Responsibility A:", [round(g, 5) for g in gamma])
print("Sau một vòng EM:", tuple(round(v, 5) for v in updated))

assert abs(gamma[0] - 16 / 17) < 1e-12
assert abs(gamma[1] - 0.5) < 1e-12
assert abs(gamma[2] - 1 / 17) < 1e-12
assert abs(updated[0] - 0.5) < 1e-12
assert abs(updated[1] - 27 / 34) < 1e-12
assert abs(updated[2] - 7 / 34) < 1e-12
~~~

Đầu ra dự kiến:

~~~text
Responsibility A: [0.94118, 0.5, 0.05882]
Sau một vòng EM: (0.5, 0.79412, 0.20588)
~~~

Đoạn mã **từ chối** trường hợp M-step đặt tham số ra biên \(0\) hoặc \(1\), vì bộ hàm log hiện tại chỉ hỗ trợ khoảng mở. Đây là lựa chọn để người học nhìn rõ trường hợp suy biến, **không phải giới hạn toán học của EM**. Trong ứng dụng thực tế, có thể dùng công thức xử lý biên, phân phối tiên nghiệm, ràng buộc hay cơ chế làm trơn được thiết kế có chủ đích.

### 5.3. Vòng lặp đến hội tụ

~~~python
def fit_em(data, initial_theta, max_iter=500, tol=1e-10):
    validate_data(data)
    if max_iter <= 0 or tol <= 0:
        raise ValueError("max_iter và tol phải dương")

    theta = validate_parameters(initial_theta)
    history = [observed_log_likelihood(data, theta)]

    for iteration in range(1, max_iter + 1):
        responsibilities = expectation_step(data, theta)
        candidate = maximization_step(data, responsibilities)
        ll_new = observed_log_likelihood(data, candidate)
        ll_old = history[-1]

        # Cho phép chênh lệch nhỏ do làm tròn số học.
        if ll_new < ll_old - 1e-9:
            raise ArithmeticError("Log-likelihood giảm rõ rệt")

        history.append(ll_new)
        theta = candidate

        if abs(ll_new - ll_old) < tol:
            return theta, history, iteration

    return theta, history, max_iter


theta_fit, history, iterations = fit_em(
    observations,
    initial_theta=(0.5, 0.8, 0.2),
)
print("Số vòng:", iterations)
print("Tham số cuối:", tuple(round(x, 6) for x in theta_fit))
print("Log-likelihood đầu:", round(history[0], 6))
print("Log-likelihood cuối:", round(history[-1], 6))
assert history[-1] >= history[0] - 1e-9
~~~

Phép dừng ở đây dựa vào **độ thay đổi tuyệt đối** của log-likelihood giữa hai vòng. Với tập dữ liệu lớn, có thể theo dõi thêm **thay đổi tương đối**, mức thay đổi tham số, số vòng tối đa và giới hạn thời gian. **Hội tụ theo likelihood không chứng minh mô hình đúng hay đã tìm được cực đại toàn cục.**

### 5.4. Khởi tạo nhiều lần và đối chiếu

EM có thể dừng ở những nghiệm khác nhau tùy điểm khởi tạo. Một cách thực tế là chạy nhiều khởi tạo rồi chọn kết quả có **log-likelihood huấn luyện** cao hơn, sau đó **đánh giá độc lập trên dữ liệu kiểm tra**:

~~~python
starts = [
    (0.5, 0.8, 0.2),
    (0.5, 0.6, 0.4),
    (0.3, 0.9, 0.1),
]

runs = []
for start in starts:
    theta, log_history, n_steps = fit_em(observations, start)
    runs.append(
        (log_history[-1], theta, n_steps)
    )

best_training_run = max(runs, key=lambda row: row[0])
print("Log-likelihood tốt nhất:", best_training_run[0])
print("Tham số nghiệm đó:", best_training_run[1])
~~~

Đoạn mã này **không tự tạo tập kiểm tra**: ví dụ có đúng ba lượt và quá nhỏ để đánh giá khái quát hóa đáng tin. Trong dự án thực tế, cần thêm dữ liệu, tách tập trước khi fit và lựa chọn cách so sánh phù hợp.

## 6. Vì sao EM có thể làm likelihood không giảm?

EM không chỉ là một mẹo cập nhật lặp. Nó có cơ sở từ **cận dưới của log-likelihood**.

Gọi \(X\) là dữ liệu quan sát, \(Z\) là biến ẩn, \(q(Z)\) là một phân phối bất kỳ trên biến ẩn. Định nghĩa:

\[
\mathcal{F}(q,\theta)=
\mathbb E_{q(Z)}\left[
\log P(X,Z\mid\theta)-\log q(Z)
\right].
\]

Ta có phân rã:

\[
\log P(X\mid\theta)
=\mathcal{F}(q,\theta)
+D_{\mathrm{KL}}\!\left(
q(Z)\;\|\;P(Z\mid X,\theta)
\right).
\]

Do phân kỳ KL không âm:

\[
\mathcal{F}(q,\theta)\le \log P(X\mid\theta).
\]

Ở **E-step**, chọn:

\[
q^{(t)}(Z)=P(Z\mid X,\theta^{(t)}),
\]

làm KL bằng 0 tại \(\theta^{(t)}\), tức cận dưới **chạm** log-likelihood ở tham số hiện tại.

Ở **M-step**, giữ \(q^{(t)}\) cố định và chọn \(\theta^{(t+1)}\) làm tăng/tối đa hóa \(\mathcal{F}\). Hạng entropy \(-\mathbb{E}_q\log q\) không phụ thuộc \(\theta\), nên ta chỉ cần tối đa hóa:

\[
Q(\theta\mid\theta^{(t)})
=\mathbb E_{q^{(t)}}[\log P(X,Z\mid\theta)].
\]

Suy ra:

\[
\ell(\theta^{(t+1)};X)
\ \ge\
\mathcal{F}(q^{(t)},\theta^{(t+1)})
\ \ge\
\mathcal{F}(q^{(t)},\theta^{(t)})
=\ell(\theta^{(t)};X).
\]

Điều kiện cho chuỗi bất đẳng thức là **E-step đúng hậu nghiệm, M-step không làm giảm mục tiêu, mô hình và dữ liệu nhất quán, không có lỗi số học đáng kể**. Bảo đảm này nói rằng **likelihood không giảm theo từng vòng**; nó **không bảo đảm đạt cực đại toàn cục**, cũng không bảo đảm dữ liệu kiểm tra mới sẽ có likelihood cao hơn.

### 6.1. EM chuẩn, generalized EM và hard EM

| Cách tiếp cận | E-step | M-step / cập nhật | Nhận xét |
| --- | --- | --- | --- |
| **EM chuẩn** | Tính hậu nghiệm biến ẩn | Tối đa hóa chính xác kỳ vọng complete-data log-likelihood | Có tính chất không giảm likelihood khi đúng giả định |
| **Generalized EM (GEM)** | Như EM hoặc xấp xỉ có kiểm soát | Chỉ cần **cải thiện** mục tiêu cần tối ưu, không nhất thiết tìm cực đại chính xác | Cần theo dõi điều kiện cải thiện |
| **Hard EM / classification EM** | Gán mỗi mẫu vào một nhóm cụ thể | Cập nhật theo nhóm đã gán | Đơn giản nhưng đánh mất độ không chắc chắn; không có cùng bảo đảm cho observed likelihood |
| **Variational EM** | Ước lượng \(q(Z)\) trong một họ phân phối hạn chế | Tối ưu tham số dựa trên cận dưới | Thường tối ưu **ELBO**, không nhất thiết hậu nghiệm chính xác |

Trong cả bốn trường hợp, cần xác định đang tối ưu **đại lượng nào**; không thể lấy bảo đảm của EM chuẩn áp vào mọi biến thể.

## 7. Liên hệ với Gaussian Mixture Model

Đồng xu là ví dụ rời rạc. Với dữ liệu số liên tục, một mô hình thường gặp là **hỗn hợp \(K\) phân phối Gaussian** (*Gaussian Mixture Model — GMM*).

Giả sử ta có \(N\) điểm dữ liệu \(x_i\in\mathbb R^d\). Mỗi điểm có nhóm ẩn \(z_i\in\{1,\ldots,K\}\) và tham số:

\[
\theta=\{\pi_k,\mu_k,\Sigma_k\}_{k=1}^{K},
\qquad \sum_{k=1}^{K}\pi_k=1.
\]

Trong đó:

- \(\pi_k\): trọng số của nhóm \(k\).
- \(\mu_k\): trung bình của Gaussian \(k\).
- \(\Sigma_k\): ma trận hiệp phương sai của Gaussian \(k\).

Phân phối quan sát là:

\[
P(x_i\mid\theta)=
\sum_{k=1}^{K}\pi_k\,\mathcal{N}(x_i\mid\mu_k,\Sigma_k).
\]

### 7.1. E-step cho GMM

Trách nhiệm của nhóm \(k\) với điểm \(i\):

\[
\boxed{
r_{ik}=
\frac{
\pi_k\,\mathcal N(x_i\mid\mu_k,\Sigma_k)
}{
\sum_{j=1}^{K}
\pi_j\,\mathcal N(x_i\mid\mu_j,\Sigma_j)
}
}.
\]

Mỗi điểm có \(\sum_{k=1}^{K}r_{ik}=1\). Không phải mỗi điểm bắt buộc thuộc về **một** cụm với xác suất 100%.

### 7.2. M-step cho GMM

Đặt \(N_k=\sum_{i=1}^{N}r_{ik}\). Khi không có tiên nghiệm hoặc ràng buộc bổ sung:

\[
\pi_k^{\mathrm{new}}=\frac{N_k}{N},
\]

\[
\mu_k^{\mathrm{new}}
=\frac{1}{N_k}\sum_i r_{ik}x_i,
\]

\[
\Sigma_k^{\mathrm{new}}
=\frac{1}{N_k}
\sum_i r_{ik}(x_i-\mu_k^{\mathrm{new}})
(x_i-\mu_k^{\mathrm{new}})^{\mathsf T}.
\]

**Lưu ý:** với GMM, hiệp phương sai có thể gần suy biến khi một thành phần “ôm” rất ít điểm hoặc khi dữ liệu có chiều lớn so với cỡ mẫu. Thực hành thường dùng khởi tạo thích hợp, regularization cho hiệp phương sai, giới hạn số thành phần và nhiều lần khởi tạo. Nếu một ma trận hiệp phương sai suy biến, mô hình có thể tạo likelihood tăng bất thường hoặc khiến việc tính mật độ không ổn định.

### 7.3. Phân biệt EM và K-means

| Khía cạnh | K-means | GMM học bằng EM |
| --- | --- | --- |
| Biểu diễn nhóm | Tâm cụm | Trọng số, trung bình, hiệp phương sai |
| Gán nhóm | **Cứng**: điểm được gán một cụm | **Mềm**: mỗi điểm có phân phối responsibility |
| Mục tiêu | Giảm tổng bình phương khoảng cách trong cụm | Tăng log-likelihood dưới mô hình hỗn hợp Gaussian |
| Hình dạng cụm | Hợp với cụm gần dạng cầu theo khoảng cách sử dụng | Có thể mô tả độ trải và hướng khác nhau khi cho hiệp phương sai phù hợp |
| Đầu ra | Nhãn cụm/tâm cụm | Phân phối hỗn hợp, hậu nghiệm thành phần và tham số |

K-means có thể được hiểu là gần một giới hạn gán cứng của mô hình Gaussian dưới giả định mạnh, nhưng **không đồng nghĩa** với EM cho GMM tổng quát.

Nếu muốn thử GMM trong một thư viện học máy, thường cần tách dữ liệu, chuẩn hóa đặc trưng thích hợp và chọn số thành phần \(K\). Việc “cụm số 1” có nghĩa nghiệp vụ nào **không được suy ra chỉ từ tên cụm**; cần đối chiếu đặc trưng và dữ liệu ngoài mô hình.

## 8. Hội tụ, khởi tạo và những trường hợp dễ sai

### 8.1. EM hội tụ tới đâu?

Trong các điều kiện phù hợp, chuỗi log-likelihood của EM chuẩn **không giảm**. Tuy nhiên, hàm likelihood của mô hình có biến ẩn thường **không lõm toàn cục**, nên EM có thể hội tụ tới **cực đại cục bộ**, điểm dừng hoặc vùng rất phẳng. Một nghiệm có log-likelihood huấn luyện cao không nhất thiết dự đoán tốt trên dữ liệu mới.

Với hỗn hợp hai đồng xu, việc hoán đổi tên A và B tạo cùng phân phối quan sát:

\[
(\pi,p_A,p_B)
\longleftrightarrow
(1-\pi,p_B,p_A).
\]

Hai bộ tham số này cho **likelihood giống hệt nhau**. Đây gọi là **hoán đổi nhãn (*label switching*)**, không phải nhất thiết có lỗi trong mã. Để so sánh các lần chạy, có thể sắp thứ tự các thành phần theo một tiêu chí rõ ràng như \(p_A\ge p_B\), nhưng không tự coi nhóm “A” ở mỗi lần chạy là cùng một thực thể thực.

### 8.2. Khả năng định danh

Ngay cả khi EM đã hội tụ, tham số có thể **không được xác định duy nhất** từ các quan sát.

Ví dụ, nếu mỗi lượt **chỉ tung đúng một lần** (\(n_i=1\)), dữ liệu chỉ cho biết xác suất ngửa chung:

\[
P(\text{ngửa})
=\pi p_A+(1-\pi)p_B.
\]

Rất nhiều bộ \((\pi,p_A,p_B)\) có thể tạo ra cùng xác suất này. Không thể tách đáng tin ba tham số chỉ từ phân phối ngửa/sấp của một lần tung trong mỗi lượt. Với nhiều lần tung trong cùng một lượt, ta có thêm thông tin về sự phụ thuộc giữa các lần tung do dùng chung đồng xu; nhưng **lượng dữ liệu và giả định mô hình** vẫn quyết định việc ước lượng có ổn định hay không.

**Ngay cả ví dụ chính với \(n_i=2\) ở mọi lượt cũng không định danh duy nhất cả ba tham số.** Lúc đó, quan sát \(h_i\) chỉ có ba giá trị có thể xảy ra: 0, 1 hoặc 2; tổng ba xác suất bằng 1 nên phân phối quan sát chỉ có **hai bậc tự do**, trong khi \(\pi,p_A,p_B\) có **ba tham số tự do**. Vì vậy có thể có nhiều bộ tham số khác nhau tạo cùng phân phối quan sát, **không chỉ do hoán đổi tên A/B**. Việc EM tính được một nghiệm, hay có thêm nhiều lượt với đúng hai lần tung, không tự khắc phục thiếu định danh này. Muốn ước lượng đáng tin hơn, cần thiết kế quan sát giàu thông tin hơn và/hoặc thêm ràng buộc có căn cứ, đồng thời đánh giá giả định mô hình.

Đừng nhầm **chạy thuật toán thành công** với **bài toán có đủ thông tin để nhận dạng tham số**.

### 8.3. Những rủi ro thường gặp

| Hiện tượng | Nguyên nhân khả dĩ | Cách kiểm tra và xử lý |
| --- | --- | --- |
| Kết quả khác nhau giữa các lần chạy | Cực trị cục bộ, khởi tạo khác nhau, hoán đổi nhãn | Chạy nhiều khởi tạo; so likelihood và dự đoán sau khi chuẩn hóa tên cụm |
| Một thành phần gần như không nhận mẫu | Trọng số \(\pi_k\) gần 0; khởi tạo không phù hợp | Theo dõi \(N_k\); xử lý thành phần rỗng, đặt ràng buộc/tiên nghiệm nếu phù hợp |
| Tham số \(p\) bằng 0 hoặc 1 | Dữ liệu hoặc trách nhiệm tập trung cực đoan | Xem thông tin mẫu, xử lý biên, smoothing/tiên nghiệm; không lấy \(\log0\) trực tiếp |
| Likelihood giảm đáng kể sau M-step | Sai công thức, sai thứ tự cập nhật, lỗi số hoặc M-step chưa thực sự tăng mục tiêu | Tái kiểm tra \(Q\), trách nhiệm, mẫu số và phép tính log-likelihood |
| Tham số biến động ít nhưng dự đoán không tốt | Hội tụ cục bộ hoặc mô hình không phù hợp | Kiểm tra log-likelihood ngoài mẫu, baseline và phân bố theo nhóm |
| “Cụm” bị gán ý nghĩa không có bằng chứng | Diễn giải hậu nghiệm quá mức | Đối chiếu dữ liệu nghiệp vụ và đánh giá độc lập |
| Tăng số nhóm làm likelihood train tăng | Mô hình phức tạp hơn, có thể quá khớp | Đánh giá ngoài mẫu, cân nhắc AIC/BIC khi giả định áp dụng |
| Dữ liệu có ngoại lệ hoặc thiếu thiên lệch | Mô hình phân phối sai, cơ chế thu thập không được xét | Kiểm tra dữ liệu, mô hình hóa ngoại lệ/thiếu dữ liệu phù hợp |

Một số biến thể EM còn làm tăng giá trị của **hàm mục tiêu có tiên nghiệm (MAP)** thay vì log-likelihood thuần; phải diễn giải đúng chỉ số đang theo dõi.

## 9. Thiết kế đánh giá để tránh kết luận quá sớm

### 9.1. Tách dữ liệu trước khi fit

Với dữ liệu thực, nhất là dữ liệu theo thời gian, nên định nghĩa **đơn vị độc lập** rồi chia thành tập huấn luyện, tập lựa chọn mô hình và tập kiểm tra. Nếu một lượt thử gồm nhiều lần tung cùng đồng xu, **không chia các lần tung của cùng lượt vào cả train và test**; quan sát trong cùng lượt có chung biến ẩn và có thể khiến kết quả đánh giá lạc quan.

Nếu dữ liệu theo tuần/tháng và sẽ triển khai trong tương lai, tách theo **thời gian** thường phản ánh tình huống thực tế tốt hơn tách ngẫu nhiên. Nếu các lượt do cùng khách hàng hoặc thiết bị tạo ra có phụ thuộc, cân nhắc tách theo **nhóm thực thể**.

### 9.2. So sánh gì ngoài likelihood huấn luyện?

| Mục tiêu | Chỉ số/kiểm tra hữu ích | Lưu ý |
| --- | --- | --- |
| Mô tả dữ liệu xác suất | **Log-likelihood trên dữ liệu mới** | Cao hơn không tự bảo đảm ý nghĩa của từng nhóm |
| Lựa chọn số thành phần | Kết quả ngoài mẫu; AIC/BIC khi giả định thích hợp | Tiêu chí phạt độ phức tạp cũng có giới hạn |
| Kiểm tra hội tụ | Đường log-likelihood theo vòng, thay đổi tham số | Chỉ chứng minh tiến triển của tối ưu, không chứng minh toàn cục |
| Đánh giá gán nhóm | Độ ổn định qua khởi tạo, nhóm dữ liệu, nhãn tham chiếu nếu có | Hoán đổi tên nhóm phải được xử lý trước khi so sánh |
| Khả năng khái quát hóa | Độ phù hợp theo giai đoạn, nguồn dữ liệu và nhóm người dùng | Cần phát hiện lệch phân phối và ngoại lệ |
| Chất lượng quyết định nghiệp vụ | Chi phí sai, lợi ích từ kết quả và baseline | Nhóm ẩn có thể không phù hợp cho quyết định trực tiếp |

**Ví dụ:** nếu mục tiêu là phân khúc khách hàng để điều phối, một mô hình có log-likelihood cao nhưng chia nhóm không ổn định giữa hai tuần có thể ít hữu ích hơn phương án đơn giản, rõ nghĩa, có tiêu chí đánh giá nghiệp vụ.

### 9.3. Dữ liệu được đưa vào mô hình phải tồn tại đúng thời điểm

Khi EM được dùng làm bước tạo đặc trưng cho một mô hình dự báo:

- Chỉ fit phép biến đổi/phân nhóm trên **tập huấn luyện**.
- Không dùng thông tin xuất hiện **sau thời điểm dự đoán** để tạo đặc trưng cho thời điểm trước đó.
- Khi đánh giá, tính hậu nghiệm nhóm của mẫu mới bằng **tham số đã học**, không tự fit lại trên tập test.
- Nếu dùng nhãn nghiệp vụ để diễn giải cụm, không để nhãn test dẫn đến cách chọn, đặt tên và điều chỉnh mô hình trước khi đánh giá cuối.

EM là một thuật toán học tham số từ dữ liệu **chưa gán nhóm đầy đủ**, nhưng vẫn chịu các vấn đề kinh điển của học máy: rò rỉ dữ liệu, quá khớp, lệch phân phối và đánh giá không đúng điều kiện triển khai.

## 10. Khi nào nên và không nên chọn EM?

| Bài toán | EM có thích hợp không? | Lý do |
| --- | --- | --- |
| Phân nhóm các điểm số theo mô hình hỗn hợp Gaussian | **Có thể** | Có biến ẩn là thành phần Gaussian và công thức E/M rõ ràng |
| Học tham số mô hình có trạng thái/quan sát ẩn, ví dụ một số HMM | **Có thể** | Có biến ẩn theo chuỗi; sử dụng biến thể EM như Baum–Welch |
| Ước lượng tham số khi có phần dữ liệu thiếu và giả định mô hình phù hợp | **Có thể** | Cần đưa phần chưa quan sát vào suy luận, đồng thời xem cơ chế thiếu |
| Tính đường đi ngắn nhất trên đồ thị đã biết | **Không phải lựa chọn trực tiếp** | BFS/Dijkstra/A* phù hợp hơn; không cần học biến ẩn |
| Kiểm tra quy tắc nghiệp vụ tường minh, chắc chắn | **Không phải lựa chọn mặc định** | Suy luận logic hoặc hệ luật phù hợp hơn |
| Phân lớp có nhãn đầy đủ và baseline giám sát đơn giản | **Không mặc nhiên** | Bắt đầu từ thuật toán giám sát phù hợp; EM chỉ cần thiết nếu mô hình có biến ẩn hữu ích |
| Dữ liệu quá ít để định danh tham số trộn | **Rủi ro cao** | Thuật toán có thể hội tụ nhưng tham số không đáng tin |

EM là **khung tối ưu cho mô hình có biến ẩn**, không phải một thuật toán duy nhất cho mọi loại dữ liệu, cũng không tự xác định số nhóm hay ý nghĩa các nhóm.

## 11. Bài tập tự luyện

Hãy làm các câu sau trước khi xem lời giải. Mọi dữ liệu đều độc lập với hệ thống ngoài bài học.

### Bài 1 — Nhận diện biến ẩn và tham số

Trong mô hình hai đồng xu, mỗi lượt tung 2 lần và ghi nhận số lần ngửa, nhưng không ghi đồng xu:

a. Biến nào được quan sát, biến nào ẩn?

b. Ba tham số \((\pi,p_A,p_B)\) lần lượt mang ý nghĩa gì?

c. Nếu trong từng lượt hai lần tung lại **chọn đồng xu mới độc lập cho mỗi lần**, mô hình nhị thức có cùng một \(z_i\) cho cả lượt có còn đúng không?

### Bài 2 — Tính tay một E-step

Cho tham số \(\pi=0{,}6\), \(p_A=0{,}75\), \(p_B=0{,}25\). Quan sát một lượt tung **hai lần và đều ngửa** (\(h=2,n=2\)).

a. Tính \(P(h=2\mid A)\) và \(P(h=2\mid B)\).

b. Tính \(\gamma_A=P(A\mid h=2,n=2)\).

c. Tính \(\gamma_B\) và kiểm tra tổng.

### Bài 3 — Tính tay M-step

Ba lượt có \((h_i,n_i)\) lần lượt là `(2,2)`, `(1,2)`, `(0,2)`. Giả sử responsibilities của A sau E-step là:

\[
\gamma_A=\left(\frac{16}{17},\frac12,\frac1{17}\right).
\]

Hãy tính \(\pi_{\text{new}},p_{A,\text{new}},p_{B,\text{new}}\) theo các công thức đã học.

### Bài 4 — Nhận biết lỗi cài đặt

Một bạn học lập trình dùng các công thức:

~~~text
gamma_A = P(h | A) / (P(h | A) + P(h | B))
p_A_new = trung_binh(h_i / n_i của tất cả lượt)
~~~

a. Công thức `gamma_A` thiếu thành phần gì khi \(\pi\ne0{,}5\)?

b. Công thức `p_A_new` sai điều gì khi nhóm A/B là biến ẩn và \(n_i\) có thể khác nhau?

c. Vì sao chỉ kiểm tra tham số thay đổi ít không đủ để bảo đảm mô hình tốt?

### Bài 5 — Hội tụ và nhãn hoán đổi

Hai lần chạy EM trả:

~~~text
Lần 1: pi = 0.40, p_A = 0.85, p_B = 0.20
Lần 2: pi = 0.60, p_A = 0.20, p_B = 0.85
~~~

a. Hai kết quả có nhất thiết mô tả hai phân phối quan sát khác nhau không?

b. Nếu log-likelihood train tăng liên tục rồi gần như không đổi, ta có thể khẳng định đã tìm cực đại toàn cục không?

c. Khi so sánh nhiều lần khởi tạo, nên đối chiếu thêm những gì ngoài tên “A”, “B” và likelihood train?

### Bài 6 — Lựa chọn mô hình và cách đánh giá

Một nhóm muốn dùng GMM để chia khách hàng theo đặc trưng lịch sử nhằm hỗ trợ một hệ thống dự báo ở tháng tiếp theo.

a. Những thao tác nào phải được fit trên tập huấn luyện thay vì toàn bộ dữ liệu?

b. Có được dùng kết quả của các tháng tương lai để tạo đặc trưng lịch sử không?

c. Vì sao việc tăng số Gaussian từ 2 lên 10 chỉ vì likelihood train cao hơn chưa đủ để khẳng định mô hình tốt hơn?

### Gợi ý tự đối chiếu

**Bài 1.** a. Quan sát là số lần ngửa \(h_i\) và số lần tung \(n_i\); biến ẩn \(z_i\) là tên đồng xu. b. \(\pi\) là xác suất chọn A mỗi lượt, \(p_A,p_B\) là xác suất ngửa của từng đồng xu. c. **Không**: nếu lựa chọn đồng xu thay đổi giữa hai lần tung, các lần tung trong lượt không chia sẻ một biến ẩn \(z_i\) như mô hình hiện tại; phải định nghĩa lại cơ chế sinh dữ liệu.

**Bài 2.** a. \(P(2\mid A)=0{,}75^2=0{,}5625\), \(P(2\mid B)=0{,}25^2=0{,}0625\). b. \(\gamma_A=(0{,}6\times0{,}5625)/(0{,}6\times0{,}5625+0{,}4\times0{,}0625)=0{,}3375/0{,}3625=\boxed{27/29\approx0{,}93103}\). c. \(\gamma_B=2/29\approx0{,}06897\); tổng bằng 1.

**Bài 3.** \(\pi_{\text{new}}=0{,}5\); \(p_{A,\text{new}}=27/34\approx0{,}79412\); \(p_{B,\text{new}}=7/34\approx0{,}20588\).

**Bài 4.** a. Phải nhân likelihood từng đồng xu với xác suất chọn tương ứng \(\pi\) và \(1-\pi\) trước khi chuẩn hóa. b. Phải dùng **responsibility** để tính số lần ngửa kỳ vọng và số lần tung kỳ vọng cho A, thay vì trung bình tất cả tỷ lệ; khi \(n_i\) khác nhau, mẫu số cũng phải có \(n_i\). c. Tham số có thể dừng ở nghiệm cục bộ hoặc mô hình sai; cần kiểm tra log-likelihood, dữ liệu mới, baseline và mục tiêu nghiệp vụ.

**Bài 5.** a. **Không**: đây là cùng mô hình với tên A/B hoán đổi. b. **Không**: EM chuẩn bảo đảm không giảm likelihood theo vòng trong điều kiện lý tưởng, không bảo đảm cực đại toàn cục. c. So sánh phân phối quan sát, likelihood ngoài mẫu, độ ổn định theo khởi tạo và giai đoạn, cũng như khả năng giải thích nghiệp vụ.

**Bài 6.** a. Các phép học tham số như chuẩn hóa theo thống kê dữ liệu, lựa chọn mô hình và fit GMM phải dựa vào train (và validation theo quy trình); không fit trên test. b. **Không** nếu dự đoán tại thời điểm đó không thể biết thông tin tương lai. c. Mô hình phức tạp có thể khớp dữ liệu train tốt hơn nhưng **quá khớp**, suy biến hoặc kém ổn định; cần đánh giá ngoài mẫu và xem tiêu chí độ phức tạp, độ ổn định, chi phí, mục tiêu nghiệp vụ.

## Tổng kết

**Expectation-Maximization** là vòng lặp **suy luận rồi cập nhật tham số** của một mô hình xác suất có biến ẩn. **E-step** tính phân phối hậu nghiệm của biến ẩn từ tham số hiện tại; **M-step** tối đa hóa kỳ vọng log-likelihood dữ liệu đầy đủ để cập nhật tham số. Với mô hình hai đồng xu, điều đó trở thành cách gán trọng số mềm cho mỗi lượt rồi tính xác suất chọn đồng xu và xác suất ngửa từ **số lần ngửa/số lần tung có trọng số**. EM chuẩn có tính chất **không làm giảm observed-data likelihood** trong những điều kiện thích hợp, nhưng không bảo đảm nghiệm toàn cục, định danh duy nhất hoặc khả năng khái quát hóa. Khi ứng dụng trong **AI_MACHINE_LEARNING**, hãy nêu rõ mô hình sinh dữ liệu, kiểm tra giả định, dùng phép tính số ổn định, chạy nhiều khởi tạo và đánh giá trên dữ liệu mới thay vì chỉ nhìn mức tăng likelihood khi huấn luyện.
