# Likelihood, maximum likelihood và maximum a posteriori

## Mục tiêu học tập

Trong học máy, dữ liệu được dùng để suy ra những tham số chưa biết của mô hình. Muốn hiểu vì sao mô hình chọn một giá trị tham số, cần phân biệt **likelihood (hàm hợp lý)**, **maximum likelihood estimation (MLE, ước lượng hợp lý cực đại)** và **maximum a posteriori (MAP, ước lượng hậu nghiệm cực đại)**.

Sau bài này, bạn có thể:

- Phân biệt xác suất của dữ liệu **khi biết tham số** với likelihood của **tham số khi dữ liệu đã quan sát cố định**.
- Viết likelihood, log-likelihood và tìm nghiệm MLE cho mô hình Bernoulli và phân phối chuẩn đơn giản.
- Áp dụng định lý Bayes để xây dựng MAP từ likelihood và prior (phân phối tiên nghiệm).
- Tính và giải thích sự khác nhau giữa MLE, MAP, posterior mean (trung bình hậu nghiệm) và xác suất dự đoán.
- Nhận ra liên hệ giữa MAP và regularization (điều chuẩn), cùng các giới hạn khi đánh giá khả năng khái quát hóa của mô hình học máy.

Chủ đề thuộc phần **Toán học nền tảng** của module AI_MACHINE_LEARNING. Đây là nền tảng cho việc biến dữ liệu thành hàm mục tiêu, huấn luyện và so sánh mô hình học máy cổ điển, phân tích sai số và kiểm tra mô hình trên dữ liệu chưa thấy.

## 1. Đặt bài toán: dữ liệu đã thấy, tham số chưa biết

Giả sử một hệ thống dự đoán đơn giao hàng có bị trễ hay không. Đặt:

- `Y = 1` nếu đơn giao trễ; `Y = 0` nếu không trễ.
- `p` là xác suất giao trễ trong một nhóm đơn *có cùng giả định điều kiện*.
- Trong 10 đơn đã quan sát có 8 đơn trễ và 2 đơn không trễ.

Ta biết **dữ liệu** gồm 8 nhãn bằng 1 và 2 nhãn bằng 0, nhưng chưa biết `p`. Cần dùng dữ liệu để ước lượng `p`, rồi xem ước lượng ấy có đáng tin khi áp dụng cho các đơn mới hay không.

Đây là ví dụ nhỏ nhằm giải thích phương pháp; tỷ lệ 8/10 không phải số liệu về vận hành giao hàng trong thực tế. Giả định các nhãn là những quan sát Bernoulli độc lập, cùng một xác suất `p` là một đơn giản hóa quan trọng; nếu đơn đến từ các tuyến, thời tiết hoặc thời điểm khác nhau, mô hình cần mô tả thêm các đặc trưng đó.

## 2. Xác suất khác likelihood ở chỗ nào?

Giả sử `D = (y_1, y_2, \ldots, y_n)` là dữ liệu đã quan sát và `\theta` là tham số của mô hình.

**Xác suất hoặc mật độ dữ liệu với tham số cho trước** có dạng:

\[
p(D \mid \theta).
\]

Khi **giữ `\theta` cố định** và cho dữ liệu thay đổi, đây là mô hình xác suất của dữ liệu. Với dữ liệu rời rạc, xác suất của tất cả kết quả khả dĩ cộng lại bằng 1; với dữ liệu liên tục, mật độ tích phân bằng 1 trên không gian dữ liệu.

**Likelihood** cũng sử dụng chính biểu thức ấy, nhưng giữ **dữ liệu `D` cố định** và xem nó như hàm của tham số:

\[
L(\theta; D) = p(D \mid \theta).
\]

Trong bài toán này, ta hỏi: “Giá trị `\theta` nào làm cho dữ liệu đã quan sát trở nên phù hợp nhất với mô hình?”

| Góc nhìn | Giữ cố định | Biến được xét | Câu hỏi |
| --- | --- | --- | --- |
| Xác suất `p(D\mid\theta)` | Tham số `\theta` | Dữ liệu `D` | Dữ liệu nào có thể xảy ra nếu mô hình đã biết? |
| Likelihood `L(\theta;D)` | Dữ liệu `D` | Tham số `\theta` | Tham số nào phù hợp hơn với dữ liệu đã thấy? |
| Hậu nghiệm `p(\theta\mid D)` | Dữ liệu `D` | Tham số `\theta` | Sau khi có dữ liệu và prior, phân phối niềm tin về tham số là gì? |

**Điều rất dễ nhầm:** likelihood **không phải** xác suất của tham số khi đã biết dữ liệu. Nói `L(\theta;D)=0{,}7` không có nghĩa “tham số này đúng với xác suất 70%”. Likelihood cũng không bắt buộc phải có tổng hoặc tích phân bằng 1 khi cộng hoặc tích phân theo tham số.

Với dữ liệu liên tục, `p(D\mid\theta)` thường là **mật độ** chứ không phải xác suất của một điểm; mật độ có thể lớn hơn 1. Điều đó không làm likelihood sai. Likelihood thích hợp để **so sánh tương đối** các giá trị tham số cho **cùng bộ dữ liệu và cùng mô hình quan sát**.

### Ví dụ với đồng xu có thể lệch

Cho `Y_i \in \{0,1\}`, với `P(Y_i=1\mid p)=p` và `P(Y_i=0\mid p)=1-p`.

Nếu ném 10 lần độc lập, kết quả ghi nhận theo thứ tự cụ thể có 8 mặt 1 và 2 mặt 0, likelihood là:

\[
L(p;D)=\prod_{i=1}^{10}p^{y_i}(1-p)^{1-y_i}
=p^8(1-p)^2,\quad 0\le p\le1.
\]

So sánh hai giả thuyết:

\[
\begin{aligned}
L(0{,}5;D)&=0{,}5^{10}\approx0{,}00097656,\\
L(0{,}8;D)&=0{,}8^8\cdot0{,}2^2\approx0{,}00671089.
\end{aligned}
\]

Như vậy, `p=0,8` cho likelihood lớn hơn `p=0,5` khoảng 6,87 lần đối với **chuỗi kết quả cụ thể** này. Đây là **tỷ số likelihood**, không phải tỷ số xác suất hậu nghiệm nếu chưa đưa prior vào.

Nếu chỉ lưu số mặt 1 là `K=8` thay vì lưu cả chuỗi, mô hình nhị thức cho:

\[
P(K=8\mid p)={10\choose8}p^8(1-p)^2.
\]

Hệ số `{10\choose8}=45` không phụ thuộc `p`, nên cách lưu số đếm hay chuỗi tạo ra **cùng điểm tối đa likelihood**, dù giá trị likelihood tuyệt đối khác nhau.

## 3. Maximum likelihood estimation (MLE)

MLE là cách chọn tham số làm likelihood lớn nhất:

\[
\widehat{\theta}_{\mathrm{MLE}}
=\operatorname*{arg\,max}_{\theta\in\Theta}L(\theta;D)
=\operatorname*{arg\,max}_{\theta\in\Theta}\log L(\theta;D).
\]

Hàm log đơn điệu tăng nên hai phép tối ưu cho cùng nghiệm (với likelihood dương). Log-likelihood biến tích của nhiều xác suất thành tổng, dễ tính đạo hàm và hạn chế tràn số xuống 0 khi nhân quá nhiều xác suất nhỏ.

Với dữ liệu độc lập và cùng phân phối có điều kiện theo `\theta` (i.i.d.):

\[
L(\theta;D)=\prod_{i=1}^{n}p(y_i\mid\theta),
\qquad
\ell(\theta)=\log L(\theta;D)
=\sum_{i=1}^{n}\log p(y_i\mid\theta).
\]

Nếu các quan sát không i.i.d., **không được tự ý dùng tích trên**: phải viết đúng phân phối chung hoặc phân tích thành các xác suất có điều kiện phù hợp.

### 3.1. Tự suy ra MLE cho Bernoulli

Giả sử có `k` lần quan sát giá trị 1 trong `n` lần độc lập. Ta có:

\[
L(p;D)=p^k(1-p)^{n-k}.
\]

Lấy log:

\[
\ell(p)=k\log p+(n-k)\log(1-p).
\]

Với `0<k<n` và `0<p<1`, lấy đạo hàm:

\[
\frac{d\ell}{dp}
=\frac{k}{p}-\frac{n-k}{1-p}.
\]

Cho đạo hàm bằng 0:

\[
\frac{k}{p}=\frac{n-k}{1-p}
\quad\Longrightarrow\quad
k(1-p)=(n-k)p
\quad\Longrightarrow\quad
\boxed{\widehat p_{\mathrm{MLE}}=\frac{k}{n}}.
\]

Đạo hàm bậc hai:

\[
\frac{d^2\ell}{dp^2}
=-\frac{k}{p^2}-\frac{n-k}{(1-p)^2}<0,
\]

nên nghiệm nội tại đó là điểm cực đại duy nhất. Trong ví dụ `k=8, n=10`, **MLE bằng `0,8`**.

Nếu `k=0` hoặc `k=n`, nghiệm MLE nằm ở biên `p=0` hoặc `p=1` trên miền tham số đóng `[0,1]`. Nếu `n=0` thì dữ liệu chưa cung cấp thông tin để xác định `p` bằng MLE.

### 3.2. MLE cho phân phối chuẩn

Giả sử dữ liệu số `x_1,\ldots,x_n` được mô hình hóa độc lập theo phân phối chuẩn `\mathcal N(\mu,\sigma^2)`.

Với phương sai `\sigma^2` đã biết, log-likelihood theo trung bình `\mu` là:

\[
\ell(\mu)
=-\frac{n}{2}\log(2\pi\sigma^2)
-\frac{1}{2\sigma^2}\sum_{i=1}^{n}(x_i-\mu)^2.
\]

Hai hằng số đầu không ảnh hưởng tới nghiệm, vì thế cực đại log-likelihood tương đương **tối thiểu tổng bình phương sai số**. Kết quả:

\[
\boxed{\widehat\mu_{\mathrm{MLE}}=\frac1n\sum_{i=1}^n x_i}.
\]

Nếu cả `\mu` và `\sigma^2` đều chưa biết, MLE còn cho:

\[
\boxed{\widehat{\sigma^2}_{\mathrm{MLE}}
=\frac1n\sum_{i=1}^{n}(x_i-\bar x)^2}.
\]

Ví dụ `D=(2,3,4)`: trung bình MLE là `3`, phương sai MLE là `(1+0+1)/3=2/3`. Lưu ý mẫu số **`n`** trong MLE khác mẫu số **`n-1`** của ước lượng phương sai mẫu không chệch thường dùng trong thống kê (với các điều kiện thích hợp). “Không chệch” và “có likelihood lớn nhất” là hai tiêu chí khác nhau.

### 3.3. Liên hệ với huấn luyện học có giám sát

Trong bài toán dự đoán nhãn `y_i` từ đặc trưng `x_i`, ta thường mô hình hóa xác suất có điều kiện:

\[
L(\theta;D)=\prod_{i=1}^n p_\theta(y_i\mid x_i).
\]

Ví dụ hồi quy logistic dự đoán xác suất một nhãn bằng 1:

\[
p_\theta(y=1\mid x)=\sigma(w^\top x+b),
\qquad
\sigma(z)=\frac{1}{1+e^{-z}}.
\]

Đặt `p_i=\sigma(w^\top x_i+b)`, log-likelihood là:

\[
\ell(w,b)=\sum_i\left[y_i\log p_i+(1-y_i)\log(1-p_i)\right].
\]

**Tối đa hóa log-likelihood tương đương tối thiểu hóa binary cross-entropy (log loss)** khi cùng tập dữ liệu và cùng quy ước tổng/trung bình. Đây là một lý do quan trọng vì sao hàm mất mát cross-entropy xuất hiện trong mô hình phân loại.

Đầu ra xác suất phải được đánh giá trên dữ liệu chưa dùng huấn luyện; likelihood cao trên dữ liệu huấn luyện **không bảo đảm** mô hình khái quát hóa tốt.

## 4. Maximum a posteriori (MAP): thêm tri thức tiên nghiệm

MLE chỉ nhìn vào dữ liệu thông qua likelihood. Khi có một phân phối tiên nghiệm hợp lý về tham số, ta có thể dùng định lý Bayes:

\[
p(\theta\mid D)
=\frac{p(D\mid\theta)p(\theta)}{p(D)},
\]

trong đó:

- `p(\theta)` là **prior**: phân phối của tham số trước khi cập nhật bằng bộ dữ liệu hiện có.
- `p(D\mid\theta)` là **likelihood** của dữ liệu.
- `p(\theta\mid D)` là **posterior**: phân phối tham số sau khi quan sát dữ liệu.
- `p(D)=\int p(D\mid\theta)p(\theta)\,d\theta` là **evidence** (với tham số liên tục). Evidence chuẩn hóa posterior và không phụ thuộc giá trị `\theta` đang tối ưu trong cùng một mô hình.

Ước lượng MAP chọn điểm có **mật độ hậu nghiệm lớn nhất**:

\[
\begin{aligned}
\widehat{\theta}_{\mathrm{MAP}}
&=\operatorname*{arg\,max}_{\theta}p(\theta\mid D)\\
&=\operatorname*{arg\,max}_{\theta}
\bigl[\log p(D\mid\theta)+\log p(\theta)\bigr].
\end{aligned}
\]

Khi tối ưu theo `\theta`, ta có thể bỏ `-\log p(D)` vì đó là hằng số. Điều này yêu cầu dùng cùng mô hình xác suất, cùng dữ liệu và prior được xác định hợp lệ.

### 4.1. Ví dụ Bernoulli với prior Beta

Tham số `p` là một xác suất trong `[0,1]`. Một prior tiện lợi là **Beta**:

\[
p\sim\operatorname{Beta}(\alpha,\beta),
\qquad
p(p)\propto p^{\alpha-1}(1-p)^{\beta-1}.
\]

Chọn prior minh họa `p\sim\operatorname{Beta}(2,2)`. Đây là prior đối xứng, có đỉnh tại `p=0,5`, thể hiện khuynh hướng ban đầu ưu tiên các xác suất ở giữa thay vì sát 0 hoặc 1.

Với `k=8` lần nhãn 1 trên `n=10` lần, likelihood tỉ lệ với `p^8(1-p)^2`. Nhân likelihood với prior:

\[
\begin{aligned}
p(p\mid D)
&\propto p^8(1-p)^2\cdot p^{2-1}(1-p)^{2-1}\\
&\propto p^9(1-p)^3.
\end{aligned}
\]

Vậy:

\[
\boxed{p\mid D\sim\operatorname{Beta}(10,4)}.
\]

Với phân phối `\operatorname{Beta}(a,b)` có `a>1,\,b>1`, mode (điểm đạt mật độ cao nhất) là `(a-1)/(a+b-2)`. Từ đó:

\[
\boxed{\widehat p_{\mathrm{MAP}}=\frac{10-1}{10+4-2}=\frac9{12}=0,75}.
\]

Trong khi đó, `\widehat p_{\mathrm{MLE}}=8/10=0,8`. Prior Beta(2,2) kéo ước lượng MAP về gần `0,5` hơn một chút.

Nhìn tổng quát, với prior `\operatorname{Beta}(\alpha,\beta)`:

\[
p\mid D\sim\operatorname{Beta}(k+\alpha,n-k+\beta),
\]

và nếu **cả hai tham số posterior đều lớn hơn 1**:

\[
\boxed{
\widehat p_{\mathrm{MAP}}
=\frac{k+\alpha-1}{n+\alpha+\beta-2}
}.
\]

Khi điều kiện đó không đúng, mode có thể ở biên 0 hoặc 1; trường hợp đặc biệt cần xét riêng, không áp dụng máy móc công thức nội tại.

### 4.2. MAP không phải posterior mean

Trong cùng ví dụ, **trung bình hậu nghiệm** là:

\[
\mathbb E[p\mid D]
=\frac{10}{10+4}
=\frac57
\approx0,7143.
\]

Với một phép thử Bernoulli mới `Y_{\mathrm{new}}` có cùng xác suất `p` và độc lập có điều kiện với dữ liệu đã có:

\[
\begin{aligned}
P(Y_{\mathrm{new}}=1\mid D)
&=\int_0^1 P(Y_{\mathrm{new}}=1\mid p)\,p(p\mid D)\,dp\\
&=\mathbb E[p\mid D]\approx0,7143.
\end{aligned}
\]

Đừng tự động dùng MAP `0,75` làm xác suất dự đoán đã tích hợp bất định của tham số: **posterior predictive** ở ví dụ này là khoảng `0,7143`. Hai giá trị trả lời hai câu hỏi khác nhau.

| Đại lượng | Ý nghĩa | Giá trị với `n=10,k=8` và prior Beta(2,2) |
| --- | --- | --- |
| MLE | Tham số làm likelihood lớn nhất | `0,8` |
| MAP | Tham số làm mật độ posterior lớn nhất | `0,75` |
| Posterior mean | Trung bình của tham số theo posterior | `0,7143` |
| Posterior predictive | Xác suất nhãn 1 cho một lượt mới sau khi tích phân tham số | `0,7143` trong mô hình Bernoulli này |

Sự bằng nhau ở hai hàng cuối là tính chất của mô hình Bernoulli–Beta cho một lượt thử mới. Với mô hình phi tuyến hoặc dự đoán phức tạp, posterior predictive nói chung **không nhất thiết** bằng việc đưa posterior mean vào hàm dự đoán.

### 4.3. Vai trò của prior và lượng dữ liệu

Nếu dùng prior đều `\operatorname{Beta}(1,1)` trên `[0,1]`, MAP trùng MLE trong ví dụ Bernoulli khi tối ưu trên miền đóng. Một prior có đỉnh rõ hơn có thể làm MAP khác MLE nhiều khi mẫu còn nhỏ. Khi thêm dữ liệu và giả định mô hình phù hợp, ảnh hưởng tương đối của một prior cố định, hợp lý **thường giảm**; điều này không tự động đúng nếu prior loại bỏ giá trị thật hoặc mô hình sai.

Prior cần có lý do: kiến thức miền đã được kiểm chứng, kết quả nghiên cứu trước, yêu cầu ổn định hoặc một giả định điều chuẩn có thể giải thích. Không nên tùy ý chọn prior chỉ để ép mô hình ra kết quả mong muốn. Có thể thử nhiều mức prior hợp lý để đánh giá **độ nhạy** của kết quả.

**Lưu ý về cách tham số hóa:** MAP là mode của mật độ hậu nghiệm, vì vậy có thể thay đổi khi chuyển tham số theo một phép biến đổi phi tuyến (do hệ số Jacobian). MLE của tham số và ảnh tương ứng qua phép biến đổi một-một có tính bất biến theo nghĩa thường dùng. Khi so sánh các kết quả MAP, cần nêu rõ tham số và prior được định nghĩa trên thang đo nào.

## 5. Từ MAP đến regularization trong học máy

Tối ưu MAP có thể viết thành bài toán **tối thiểu** âm log-posterior:

\[
\widehat\theta_{\mathrm{MAP}}
=\operatorname*{arg\,min}_{\theta}
\left[
-\log p(D\mid\theta)
-\log p(\theta)
\right].
\]

Thành phần đầu đo mức độ không phù hợp với dữ liệu. Thành phần sau phạt những tham số ít phù hợp với prior. Đây chính là cầu nối giữa tư duy xác suất và **regularization** trong huấn luyện mô hình.

### 5.1. Gaussian prior dẫn tới phạt L2

Giả sử mô hình hồi quy tuyến tính:

\[
y_i=x_i^\top w+\varepsilon_i,
\quad
\varepsilon_i\overset{\mathrm{i.i.d.}}{\sim}\mathcal N(0,\sigma^2),
\]

và các hệ số có prior:

\[
w\sim\mathcal N(0,\tau^2 I).
\]

Giữ `\sigma^2` và `\tau^2` cố định, bỏ các hằng số không phụ thuộc `w`, âm log-posterior là:

\[
\mathcal J(w)
=\frac{1}{2\sigma^2}\sum_{i=1}^{n}(y_i-x_i^\top w)^2
+\frac{1}{2\tau^2}\lVert w\rVert_2^2.
\]

Nhân với `2\sigma^2` (không đổi điểm tối thiểu) được:

\[
\mathcal J'(w)
=\sum_{i=1}^{n}(y_i-x_i^\top w)^2
+\lambda\lVert w\rVert_2^2,
\qquad
\lambda=\frac{\sigma^2}{\tau^2}.
\]

Đây là dạng của **ridge regression**: phạt L2 làm các hệ số có xu hướng nhỏ lại. Prior có `\tau^2` càng nhỏ thì phạt càng mạnh nếu `\sigma^2` cố định.

Nếu mô hình có intercept `b`, có thể tách `b` và đặt prior riêng; nhiều triển khai ridge không phạt intercept. Công thức trên giả định `w` chỉ gồm các hệ số được đặt Gaussian prior.

Tương tự, prior Laplace độc lập cho các hệ số đưa đến **phạt L1**; khi kết hợp với likelihood Gauss cho hồi quy sẽ liên quan đến lasso. Với hồi quy logistic, likelihood Bernoulli cho cross-entropy; thêm Gaussian prior dẫn đến cross-entropy có phạt L2.

**Cẩn thận về hệ số phạt:** trong thư viện, loss có thể dùng tổng hoặc trung bình theo số mẫu, và tham số regularization có cách đặt khác nhau. Không thể chuyển trực tiếp `\lambda=\sigma^2/\tau^2` sang mọi API mà không kiểm tra quy ước của hàm mục tiêu.

### 5.2. MAP không đồng nghĩa “không overfit”

Regularization thường hỗ trợ giảm phương sai và cải thiện khả năng khái quát hóa, nhưng MAP vẫn có thể overfit nếu mô hình quá linh hoạt, dữ liệu không đại diện, prior không phù hợp hoặc chọn mức phạt dựa trực tiếp trên tập kiểm tra. MAP chỉ là **một điểm ước lượng**; nó không thay thế việc xem phân phối posterior khi cần khoảng bất định hoặc xác suất dự đoán đã tích hợp qua tham số.

## 6. Tính toán ổn định bằng log-likelihood

Ví dụ Python sau minh họa nghiệm giải tích cho Bernoulli và một cách tính log-likelihood tránh nhân nhiều số nhỏ. Không cần thư viện học máy.

```python
import math


def bernoulli_log_likelihood(p: float, k: int, n: int) -> float:
    """Log-likelihood của k lần thành công trên n phép thử độc lập."""
    if not (0 <= k <= n and n > 0):
        raise ValueError("Cần 0 <= k <= n và n > 0")
    if not (0.0 <= p <= 1.0):
        return -math.inf
    if p == 0.0:
        return 0.0 if k == 0 else -math.inf
    if p == 1.0:
        return 0.0 if k == n else -math.inf
    return k * math.log(p) + (n - k) * math.log1p(-p)


n, k = 10, 8
alpha, beta = 2.0, 2.0

mle = k / n
posterior_alpha = k + alpha
posterior_beta = n - k + beta
map_estimate = (
    (posterior_alpha - 1)
    / (posterior_alpha + posterior_beta - 2)
)
posterior_mean = posterior_alpha / (posterior_alpha + posterior_beta)

print(f"MLE: {mle:.4f}")                 # 0.8000
print(f"MAP: {map_estimate:.4f}")        # 0.7500
print(f"Posterior mean: {posterior_mean:.4f}")  # 0.7143
print(f"log L(0.5): {bernoulli_log_likelihood(0.5, k, n):.4f}")
print(f"log L(0.8): {bernoulli_log_likelihood(0.8, k, n):.4f}")
```

Trong đoạn mã, hàm log-likelihood mô tả **chuỗi Bernoulli cụ thể** nên không cộng hằng số tổ hợp của phân phối nhị thức. Hàm xử lý riêng `p=0` và `p=1` để tránh `log(0)`. Công thức MAP đang dùng hợp lệ vì hai tham số posterior đều lớn hơn 1.

Trong các mô hình thực tế, ta thường không có nghiệm giải tích nên dùng gradient descent, Newton hoặc các thuật toán tối ưu khác trên negative log-likelihood/negative log-posterior. Cần quan tâm tới:

- **Đúng giả định dữ liệu:** tính độc lập, dạng phân phối, nhãn và đặc trưng có sẵn tại thời điểm dự đoán.
- **Tính ổn định số:** tính trong miền log, sử dụng các phép toán ổn định như `log1p` hay log-sum-exp khi cần; tránh tính xác suất rất nhỏ rồi mới lấy log.
- **Tính nhận dạng tham số:** các bộ tham số khác nhau có thể cho cùng phân phối dữ liệu; khi ấy MLE không nhất thiết duy nhất.
- **Cực trị và tối ưu:** với hàm mục tiêu không lồi (ví dụ nhiều mạng nơ-ron), một trình tối ưu có thể chỉ tìm được cực trị địa phương hoặc điểm dừng, không bảo đảm cực đại toàn cục.
- **Đầu ra xác suất:** xác suất dự đoán cần được kiểm tra calibration và log loss trên tập chưa thấy, không chỉ xem accuracy sau khi đặt ngưỡng.

## 7. MLE, MAP và đánh giá mô hình khi nào dùng?

| Tiêu chí | MLE | MAP |
| --- | --- | --- |
| Mục tiêu | Tối đa hóa `p(D\mid\theta)` | Tối đa hóa `p(D\mid\theta)p(\theta)` |
| Thông tin sử dụng | Dữ liệu và mô hình likelihood | Dữ liệu, likelihood và prior |
| Hàm mất mát tương ứng | Negative log-likelihood | Negative log-likelihood cộng negative log-prior |
| Khi thích hợp | Mô hình xác suất rõ, dữ liệu đủ tốt, không cần prior tường minh | Có prior hợp lý hoặc cần ràng buộc mềm/điều chuẩn từ phân phối tiên nghiệm |
| Nguy cơ | Kết quả cực đoan ở mẫu nhỏ, overfit hoặc nghiệm vô hạn/không tồn tại trong một số mô hình | Nhạy với prior, đặc biệt khi dữ liệu ít; mode không mô tả toàn bộ bất định |
| Đánh giá cuối cùng | Dữ liệu ngoài mẫu, sai số dự đoán và độ ổn định | Các kiểm tra tương tự, cộng phân tích độ nhạy với prior |

**Bài toán dự đoán mới cần dữ liệu kiểm tra độc lập.** MLE và MAP giải thích *cách ước lượng tham số từ dữ liệu huấn luyện*, không tự chứng minh mô hình tốt trên dữ liệu tương lai.

Ví dụ hệ thống dự báo giao trễ:

1. Định nghĩa nhãn trễ/đúng hạn nhất quán và chọn đặc trưng được biết lúc dự báo.
2. Chọn phân phối đầu ra phù hợp: Bernoulli cho nhãn nhị phân, Gaussian hoặc mô hình khác cho đại lượng liên tục nếu giả định hợp lý.
3. Huấn luyện qua negative log-likelihood (MLE) hoặc cộng một prior/regularization có cơ sở (MAP).
4. Chia dữ liệu theo thời gian khi mục tiêu là dự đoán đơn tương lai; tránh dùng dữ liệu tương lai để xây dựng đặc trưng hoặc chuẩn hóa trước khi chia.
5. So sánh với baseline và đánh giá log loss, Brier score, calibration, precision/recall, cùng hiệu năng theo tuyến, thời điểm và nhóm đơn.
6. Phân tích lỗi và thay đổi phân phối khi triển khai. Xác suất được dự đoán tốt trên lịch sử có thể mất độ hiệu chỉnh khi quy trình giao hàng thay đổi.

**Trường hợp đặc biệt:** với dữ liệu phân loại tuyến tính tách biệt hoàn toàn, hồi quy logistic không điều chuẩn có thể không có nghiệm MLE hữu hạn: hệ số có thể tăng vô hạn trong khi likelihood tiến tới cận trên. Một prior Gaussian thích hợp/điều chuẩn L2 có thể làm nghiệm MAP hữu hạn. Đây là ví dụ vì sao cần quan sát cách tối ưu diễn ra, không chỉ xem độ chính xác huấn luyện.

## 8. Những nhầm lẫn cần tránh

**“Likelihood là xác suất tham số đúng.”** Sai. Với quan điểm Bayes, cần có prior và chuẩn hóa để tạo posterior của tham số. Trong MLE, tham số được xem là giá trị cần ước lượng từ dữ liệu, không gán trực tiếp xác suất posterior cho nó.

**“Giá trị likelihood tuyệt đối lớn hơn luôn chứng minh mô hình tốt hơn.”** Không thể so sánh tùy tiện khi dữ liệu, cách quan sát, đơn vị mật độ hoặc mô hình khác nhau. Khi cần so sánh mô hình, hãy dùng quy trình phù hợp như log loss ngoài mẫu, kiểm tra dự đoán hoặc phương pháp chọn mô hình có xét độ phức tạp.

**“MAP chỉ là MLE cộng một con số tùy ý.”** Prior phải biểu diễn giả định có thể giải thích và là phân phối hợp lệ. Trong nhiều mô hình, negative log-prior trở thành một khoản phạt regularization; hệ số phạt phản ánh giả định và quy ước hàm loss.

**“MAP là trung bình posterior.”** Không. MAP là **mode**; posterior mean là **kỳ vọng**. Chúng thường khác nhau, nhất là posterior không đối xứng hoặc có nhiều đỉnh.

**“Mẫu lớn thì prior không còn liên quan trong mọi trường hợp.”** Không chắc. Điều này phụ thuộc prior, mô hình, khả năng nhận dạng, quá trình sinh dữ liệu và sự phù hợp của giả định.

**“Điểm ước lượng tốt đồng nghĩa dự đoán rủi ro chính xác.”** Không. Khi quyết định dựa vào xác suất, cần xem cả bất định tham số, sai số mô hình và độ hiệu chỉnh trên dữ liệu tương lai.

## 9. Bài tập tự luyện

**Bài 1 — Likelihood và MLE.** Quan sát 5 phép thử Bernoulli độc lập có 4 lần thành công. Viết likelihood (theo chuỗi cụ thể), log-likelihood và tìm `\widehat p_{\mathrm{MLE}}`. Giải thích vì sao ước lượng không đảm bảo xác suất thật là 0,8.

**Bài 2 — MAP với prior Beta.** Vẫn dùng dữ liệu của Bài 1 nhưng đặt prior `p\sim\operatorname{Beta}(3,3)`. Tính phân phối posterior, MAP, posterior mean và xác suất thành công của một phép thử mới theo posterior predictive.

**Bài 3 — Phân phối chuẩn.** Với ba quan sát độc lập `(2,3,4)` từ phân phối chuẩn có trung bình và phương sai chưa biết, tính MLE của cả hai tham số. Phương sai MLE có bằng ước lượng phương sai mẫu không chệch không?

**Bài 4 — Hiểu giả định.** Một hệ thống ghi nhận tỷ lệ giao muộn của 20 đơn ở ngày mưa và 20 đơn ở ngày nắng. Một người gộp 40 đơn lại, dùng duy nhất một tham số Bernoulli `p` và tuyên bố đã “mô hình hóa ảnh hưởng của mưa”. Tuyên bố này có đúng không? Đề xuất biểu diễn tối thiểu cho xác suất có điều kiện theo thời tiết.

**Bài 5 — MLE và MAP khi đánh giá.** Hai mô hình có cùng kiến trúc, một huấn luyện bằng MLE, một có MAP với Gaussian prior. MAP có accuracy huấn luyện thấp hơn nhưng log loss trên tập kiểm tra theo thời gian tốt hơn. Nên đọc kết quả này thế nào và còn cần kiểm tra gì?

<details>
<summary>Đáp án và gợi ý tự đối chiếu</summary>

**Bài 1.**

\[
L(p;D)=p^4(1-p),\quad
\ell(p)=4\log p+\log(1-p),\quad
\widehat p_{\mathrm{MLE}}=\frac45=0,8.
\]

Đó là ước lượng từ mẫu; 5 quan sát còn quá ít để xác định chính xác tham số thật. Một mẫu khác có thể cho tỷ lệ khác.

**Bài 2.**

\[
p\mid D\sim\operatorname{Beta}(3+4,3+1)
=\operatorname{Beta}(7,4).
\]

\[
\widehat p_{\mathrm{MAP}}
=\frac{7-1}{7+4-2}
=\frac69
=\frac23
\approx0,6667.
\]

Posterior mean và xác suất thành công của phép thử mới theo posterior predictive đều bằng `7/11\approx0,6364`.

**Bài 3.** `\widehat\mu_{\mathrm{MLE}}=3`, `\widehat{\sigma^2}_{\mathrm{MLE}}=2/3`. Phương sai mẫu không chệch dùng mẫu số `n-1=2` nên bằng `1`.

**Bài 4.** Gộp tất cả quan sát vào một tham số `p` không biểu diễn được chênh lệch có điều kiện theo thời tiết. Có thể đặt hai tham số `p_{\mathrm{mưa}}=P(Y=1\mid\mathrm{mưa})` và `p_{\mathrm{nắng}}=P(Y=1\mid\mathrm{nắng})`, hoặc dùng logistic regression với biến thời tiết. Cần lưu ý các yếu tố gây nhiễu khác trước khi diễn giải chênh lệch thành tác động nhân quả.

**Bài 5.** Điều chuẩn của MAP có thể đã giúp cải thiện khả năng khái quát hóa dù làm giảm độ khớp dữ liệu huấn luyện. Nên kiểm tra kết quả ổn định trên các khoảng thời gian khác, log loss/calibration theo nhóm, lựa chọn mức prior/regularization có phụ thuộc tập kiểm tra không và sự thay đổi phân phối dữ liệu.

</details>

## Tổng kết

- **Likelihood:** giữ dữ liệu cố định, đo mức phù hợp của từng giá trị tham số theo một mô hình xác suất.
- **MLE:** chọn tham số cực đại likelihood; thường tương đương tối thiểu hóa negative log-likelihood trong huấn luyện.
- **MAP:** chọn tham số cực đại posterior; kết hợp likelihood với prior và có liên hệ trực tiếp với regularization.
- **Posterior mean và posterior predictive:** trả lời các câu hỏi khác với MAP; tích hợp bất định về tham số thay vì chỉ chọn một điểm có mật độ lớn nhất.

Khi áp dụng vào tìm kiếm, suy luận hay học máy, hãy viết rõ mô hình sinh dữ liệu, giả định về độc lập và phân phối, nguồn gốc prior, hàm mục tiêu tối ưu và cách đánh giá trên dữ liệu độc lập. Đó là cơ sở để giải thích tham số mô hình, phát hiện sai số và kiểm tra khả năng khái quát hóa.
