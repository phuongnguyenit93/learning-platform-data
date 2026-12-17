# Log-sum-exp, tràn số, hụt số và độ ổn định số học

> **Chương:** Toán học nền tảng  
> **Phạm vi:** `AI_DEEP_LEARNING` — các công cụ số học thiết yếu khi thiết kế, huấn luyện và đánh giá mạng nơ-ron trên ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị. Các công thức và thí nghiệm trong bài giúp phân biệt lỗi biểu diễn số với lỗi do kiến trúc hoặc tối ưu mô hình.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích vì sao một biểu thức đúng về mặt toán học vẫn có thể trả về `inf`, `0` hoặc `NaN` trên máy tính.
2. Dẫn xuất và tính **log-sum-exp** (LSE) bằng thủ thuật trừ phần tử lớn nhất.
3. Tính softmax, log-softmax và cross-entropy trên *logits* mà không hình thành các số mũ quá lớn hoặc xác suất quá nhỏ không cần thiết.
4. Nhận diện tràn số, hụt số, sai số làm tròn và mất chữ số có nghĩa trong mã huấn luyện.
5. Chọn cách triển khai, kiểu dữ liệu và kiểm thử phù hợp với độ chính xác số học của bài toán.

## 1. Vì sao tính toán số thực có thể khác toán học?

Trong toán học, hàm mũ \(\exp(x)\) hữu hạn với mọi \(x\) hữu hạn và luôn dương. Trên máy tính, số dấu phẩy động (floating-point) có **miền giá trị** và **độ chính xác biểu diễn** hữu hạn. Mỗi phép toán có thể làm tròn; những giá trị quá lớn hoặc quá nhỏ không biểu diễn được dưới định dạng đang dùng.

Một hệ quả quen thuộc:

\[
\underbrace{\log\!\left(\exp(1000)+\exp(1001)\right)}_{\text{giá trị toán học hữu hạn}}
\]

có thể thất bại ở bước tính \(\exp(1000)\): kết quả trung gian vượt phạm vi biểu diễn, trở thành \(+\infty\). Khi đó lấy log của tổng vô hạn cho ra \(+\infty\), mặc dù kết quả đúng xấp xỉ \(1001{,}3133\).

### 1.1. Tràn số (overflow)

**Overflow** xảy ra khi độ lớn kết quả vượt giá trị hữu hạn lớn nhất có thể biểu diễn. Trong tính toán IEEE 754 thường gặp, \(\exp(x)\) với \(x\) đủ lớn trả về `inf` và có thể phát sinh cảnh báo. Các phép toán sau đó dễ tạo `NaN`, chẳng hạn \(\infty/\infty\) hoặc \(\infty-\infty\).

Ví dụ:

~~~python
import numpy as np

print(np.exp(1000.0))  # inf, kèm cảnh báo overflow
~~~

Trong softmax ngây thơ, \(\exp(1000)\), \(\exp(1001)\), \(\exp(1002)\) đều có thể tràn. Chia từng `inf` cho tổng `inf` tạo `NaN`; mô hình không thể tiếp tục tối ưu bình thường.

### 1.2. Hụt số (underflow)

**Underflow** liên quan đến kết quả quá gần 0 so với miền biểu diễn. Giá trị có thể được biểu diễn dưới dạng *subnormal* với độ chính xác thấp hơn, hoặc bị làm tròn thành 0.

~~~python
print(np.exp(-1000.0))  # 0.0 trong float64
~~~

Về mặt toán học, \(\exp(-1000)>0\). Nếu chỉ cần một xác suất cực nhỏ gần bằng 0, việc làm tròn này đôi khi chấp nhận được. Nhưng nếu tiếp tục tính \(\log(0)=-\infty\), chia cho 0 hoặc tích của nhiều xác suất, hậu quả có thể nghiêm trọng.

**Phân biệt quan trọng:** `0` do underflow không đồng nghĩa với xác suất thật sự bằng 0.

### 1.3. Mất độ chính xác và triệt tiêu chữ số có nghĩa

Không phải mọi lỗi số học đều tạo `NaN` hoặc `inf`. Khi cộng một số rất nhỏ với một số rất lớn, phần nhỏ có thể biến mất do làm tròn.

Ví dụ, trong `float64`, biểu thức `1.0 + 1e-16` thường được làm tròn về `1.0`; sau đó:

~~~python
x = 1e-16
print(np.log(1.0 + x))  # thường là 0.0
print(np.log1p(x))     # xấp xỉ 1e-16, chính xác hơn
~~~

**Catastrophic cancellation** xảy ra khi trừ hai số gần nhau mà mỗi số đã có sai số làm tròn, khiến sai số tương đối của hiệu tăng mạnh. Ví dụ, muốn tính \(\exp(x)-1\) với \(x\) gần 0, `expm1(x)` đáng tin cậy hơn `exp(x) - 1`.

### 1.4. Phạm vi các định dạng thường dùng

| Định dạng | Số hữu hạn dương lớn nhất, xấp xỉ | \(\ln(\text{max})\), xấp xỉ | Đặc điểm |
|---|---:|---:|---|
| `float16` (binary16) | \(6{,}55\times10^4\) | \(11{,}09\) | Miền số mũ hẹp, dễ overflow/underflow khi cộng dồn hoặc tính hàm mũ |
| `bfloat16` | \(3{,}39\times10^{38}\) | \(88{,}72\) | Miền số mũ gần `float32`, nhưng ít bit phần trị hơn |
| `float32` | \(3{,}40\times10^{38}\) | \(88{,}72\) | Phổ biến trong huấn luyện và suy luận |
| `float64` | \(1{,}80\times10^{308}\) | \(709{,}78\) | Miền và độ chính xác rộng hơn, đổi lại thường tốn bộ nhớ/tính toán hơn |

Các giá trị trên là xấp xỉ theo IEEE 754. Ngưỡng làm tròn về 0 của số dương rất nhỏ còn phụ thuộc *subnormal*, chế độ làm tròn và phần cứng có *flush-to-zero* hay không. Vì vậy, không nên coi mọi ngưỡng underflow là một hằng số chính xác giống nhau trên mọi thiết bị.

Tăng độ chính xác có thể giúp, nhưng **không thay thế việc chọn thuật toán ổn định**: `float64` vẫn tràn khi tính \(\exp(1000)\).

## 2. Log-sum-exp: bài toán và công thức ổn định

Với \(n\) giá trị thực \(x_1,\ldots,x_n\), định nghĩa:

\[
\operatorname{LSE}(x_1,\ldots,x_n)
=\log\left(\sum_{i=1}^{n}e^{x_i}\right).
\]

Hàm này xuất hiện khi cần cộng nhiều giá trị đang ở **miền log**, ví dụ:

- Tính hằng số chuẩn hóa của softmax.
- Tính log-likelihood của mô hình hỗn hợp.
- Cộng xác suất rất nhỏ mà không phải chuyển toàn bộ về miền xác suất.
- Tính loss phân loại, phép suy luận động trong mô hình chuỗi và các phân phối có normalization.

Cách trực tiếp:

~~~python
# Cách dễ tràn số; không nên dùng cho logits có độ lớn bất kỳ.
lse = np.log(np.sum(np.exp(x)))
~~~

### 2.1. Dẫn xuất thủ thuật trừ cực đại

Đặt \(m=\max_i x_i\). Ta có:

\[
\begin{aligned}
\operatorname{LSE}(\mathbf{x})
&=\log\left(\sum_i e^{x_i}\right)\\
&=\log\left(e^m\sum_i e^{x_i-m}\right)\\
&=m+\log\left(\sum_i e^{x_i-m}\right).
\end{aligned}
\]

Đây là **cùng một biểu thức về mặt toán học**, nhưng các phép tính trung gian an toàn hơn:

\[
x_i-m\leq 0
\quad\Longrightarrow\quad
0<e^{x_i-m}\leq 1
\]

cho các \(x_i\) hữu hạn. Có ít nhất một hạng tử bằng \(e^0=1\), nên tổng không bị hụt về 0. Cũng vì mỗi hạng tử không vượt 1, rủi ro tràn do số mũ lớn được loại bỏ. Nếu \(n\) cực lớn đến mức phép cộng vẫn tràn trong kiểu tích lũy, hoặc đầu vào chứa \(\pm\infty\)/`NaN`, cần xử lý riêng.

**Công thức nên nhớ:**

\[
\boxed{
\operatorname{LSE}(\mathbf{x})=
m+\log\sum_{i=1}^{n}\exp(x_i-m),\qquad m=\max_i x_i
}
\]

### 2.2. Ví dụ số cụ thể

Xét \(\mathbf{x}=[1000,1001,1002]\). Phương pháp trực tiếp có thể tràn ngay ở \(\exp(1000)\) trong `float64`.

Lấy \(m=1002\) và trừ khỏi từng phần tử:

\[
\begin{aligned}
\operatorname{LSE}(\mathbf{x})
&=1002+\log\left(e^{-2}+e^{-1}+e^0\right)\\
&=1002+\log(0{,}1353353+0{,}3678794+1)\\
&\approx\boxed{1002{,}407605964}.
\end{aligned}
\]

Thậm chí có thể cộng một hạng tử mới ở miền log mà không quay về miền số rất lớn:

\[
\log(e^a+e^b)
=\max(a,b)+\log\!\left(1+e^{-|a-b|}\right).
\]

Trong thư viện số học, thao tác này thường được gọi là `logaddexp(a, b)`.

### 2.3. Các tính chất có ích

**Bất biến khi tịnh tiến theo một hằng số, ngoại trừ chính hằng số đó:**

\[
\operatorname{LSE}(\mathbf{x}+c\mathbf{1})
=c+\operatorname{LSE}(\mathbf{x}).
\]

**Chặn trên và dưới:**

\[
m\leq \operatorname{LSE}(\mathbf{x})\leq m+\log n.
\]

Chặn dưới đến từ hạng tử lớn nhất \(e^m\); chặn trên vì \(\sum_i e^{x_i-m}\leq n\). Khi một phần tử trội hẳn, LSE gần với max; khi mọi phần tử bằng nhau, LSE bằng \(m+\log n\).

Với \(\tau>0\), biểu thức

\[
\tau\log\sum_i e^{x_i/\tau}
\]

là một xấp xỉ trơn của \(\max_i x_i\), tiến về max khi \(\tau\to 0^+\) trong số học chính xác. Trong máy tính, \(\tau\) quá nhỏ làm chênh lệch các giá trị sau phép chia tăng mạnh; vẫn cần tính LSE ổn định.

## 3. Từ log-sum-exp đến softmax

**Logits** là các điểm số thực chưa được chuẩn hóa của mô hình phân loại. Softmax biến chúng thành phân phối trên \(K\) lớp:

\[
p_i=\operatorname{softmax}(\mathbf{z})_i
=\frac{e^{z_i}}{\sum_{j=1}^{K}e^{z_j}}.
\]

Nếu tính trực tiếp, \(\exp(z_i)\) có thể tràn và mẫu số có thể thành `inf`.

### 3.1. Softmax ổn định

Với \(m=\max_j z_j\):

\[
p_i=\frac{e^{z_i-m}}{\sum_j e^{z_j-m}}.
\]

Ví dụ \(\mathbf{z}=[1000,1001,1002]\) cho:

\[
\mathbf{p}\approx[0{,}09003057;\ 0{,}24472847;\ 0{,}66524096].
\]

Các giá trị đều hữu hạn, không âm và tổng bằng 1 đến sai số làm tròn. Nếu cộng cùng một số hữu hạn \(c\) vào tất cả logits, softmax không đổi về mặt toán học:

\[
\operatorname{softmax}(\mathbf{z}+c\mathbf{1})
=\operatorname{softmax}(\mathbf{z}).
\]

Lưu ý: với các logits quá lớn trong kiểu có độ chính xác thấp, phép cộng \(z_i+c\) có thể **làm mất độ chênh lệch giữa logits trước khi softmax được gọi**. Thủ thuật trừ max không thể khôi phục thông tin đã bị làm tròn mất.

### 3.2. Log-softmax quan trọng hơn việc lấy log sau softmax

Đối với xác suất lớp rất nhỏ, ngay cả softmax tính ổn định vẫn có thể trả về 0 vì underflow. Khi cần \(\log p_i\), **không** nên tính \(\log(\operatorname{softmax}(\mathbf{z})_i)\) bằng hai phép toán riêng.

Thay vào đó:

\[
\boxed{
\log p_i=z_i-\operatorname{LSE}(\mathbf{z})
}
\]

Với logits \([0,-1000]\):

- Xác suất của lớp thứ hai có thể làm tròn thành 0.
- Log-xác suất ổn định của lớp thứ hai vẫn xấp xỉ \(-1000\), hữu hạn.

Đây là lý do các framework cung cấp `log_softmax` như một phép toán chuyên dụng.

### 3.3. Cross-entropy từ logits

Với mục tiêu phân loại nhãn đúng \(y\), loss negative log-likelihood là:

\[
\mathcal{L}=-\log p_y
=\operatorname{LSE}(\mathbf{z})-z_y.
\]

Ví dụ, logits \([1000,1001,1002]\), nhãn đúng là lớp cuối, loss:

\[
\mathcal L \approx 1002{,}407606-1002=0{,}407606.
\]

Nếu nhãn đúng là lớp đầu, loss xấp xỉ \(2{,}407606\). Cả hai hữu hạn và có thể dùng để huấn luyện.

Đối với mục tiêu phân phối mềm \(\mathbf{q}\), với \(q_i\geq0\) và \(\sum_iq_i=1\):

\[
\mathcal L=-\sum_i q_i\log p_i
=\operatorname{LSE}(\mathbf{z})-\sum_iq_i z_i.
\]

Không cần tự nhân xác suất cực nhỏ với log lấy từ số đã underflow.

### 3.4. Đạo hàm giúp tối ưu ổn định

Lấy \(S=\sum_j e^{z_j}\), ta có:

\[
\frac{\partial\operatorname{LSE}}{\partial z_i}
=\frac{e^{z_i}}{S}=p_i.
\]

Do đó, với cross-entropy nhãn cứng:

\[
\boxed{
\frac{\partial\mathcal L}{\partial z_i}=p_i-\mathbf{1}[i=y]
}
\]

và ma trận Hessian của LSE là:

\[
\nabla^2\operatorname{LSE}
=\operatorname{diag}(\mathbf p)-\mathbf p\mathbf p^\top.
\]

Hessian này nửa xác định dương, vì vậy LSE lồi theo logits. Kết quả trên cũng cho thấy vì sao cách triển khai cross-entropy gộp từ logits cho giá trị và gradient ổn định hơn so với tự ghép các bước `exp → softmax → log`.

### 3.5. Ổn định số học không chữa được mọi vấn đề gradient

Khi một logit lớn hơn nhiều so với các logit khác, softmax sẽ gần phân phối one-hot. Đây là đặc điểm của hàm, không nhất thiết là lỗi số học. Gradient loss có thể rất nhỏ ở các mẫu được dự đoán đúng với độ tin cậy cao; với các mẫu sai, gradient \(\mathbf{p}-\mathbf{1}_y\) vẫn mang tín hiệu rõ. Việc mất gradient do kiến trúc, bão hòa hàm kích hoạt hoặc quy trình tối ưu cần được phân tích riêng; dùng LSE ổn định không tự sửa được mọi vấn đề đó.

## 4. Ví dụ triển khai với NumPy và PyTorch

### 4.1. NumPy: nhìn thấy sự khác biệt

~~~python
import numpy as np

logits = np.array([1000.0, 1001.0, 1002.0], dtype=np.float64)

# Cách không ổn định: exp(1000) tràn trong float64.
with np.errstate(over="ignore", invalid="ignore"):
    naive_softmax = np.exp(logits) / np.exp(logits).sum()
    naive_lse = np.log(np.exp(logits).sum())

# Cách ổn định với logits hữu hạn.
m = np.max(logits)
shifted = logits - m
denominator = np.exp(shifted).sum()
stable_softmax = np.exp(shifted) / denominator
stable_lse = m + np.log(denominator)
stable_log_softmax = logits - stable_lse

print("Naive softmax:", naive_softmax)  # [nan, nan, nan]
print("Naive LSE:", naive_lse)          # inf
print("Stable LSE:", stable_lse)        # ~1002.407605964
print("Stable softmax:", stable_softmax)
print("Sum of p:", stable_softmax.sum()) # ~1.0
print("Log p:", stable_log_softmax)

# Phép toán thư viện cho logsumexp từ miền log:
print(np.logaddexp.reduce(logits))
~~~

Trong thực tế, nên dùng phép toán thư viện thay vì tự viết lại nhiều lần. NumPy có `np.logaddexp.reduce`, SciPy có `scipy.special.logsumexp`; các framework học sâu có toán tử `logsumexp` tối ưu theo chiều tensor.

### 4.2. PyTorch: logits đi thẳng vào loss

~~~python
import torch
import torch.nn.functional as F

logits = torch.tensor(
    [[1000.0, 1001.0, 1002.0],
     [0.0, -1000.0, -2000.0]],
    dtype=torch.float32,
)
target = torch.tensor([2, 0], dtype=torch.long)

log_partition = torch.logsumexp(logits, dim=-1)
log_prob = F.log_softmax(logits, dim=-1)
prob = F.softmax(logits, dim=-1)

# Không gọi softmax trước khi đưa vào cross_entropy.
loss = F.cross_entropy(logits, target)

print("log Z:", log_partition)
print("log p:", log_prob)
print("prob:", prob)
print("loss:", loss)
print("all finite:", torch.isfinite(loss).item())
~~~

Ở đây `F.cross_entropy` nhận **logits thô** và nhãn lớp, thực hiện phép toán tương đương log-softmax kết hợp negative log-likelihood bằng cách triển khai ổn định. Không truyền xác suất đã qua softmax vào hàm này: thao tác đó làm sai ý nghĩa đầu vào.

Với phân loại nhị phân một đầu ra, lựa chọn tương ứng là `torch.nn.BCEWithLogitsLoss` hoặc `F.binary_cross_entropy_with_logits`, nhận logit nhị phân trực tiếp.

### 4.3. Nhiều chiều và trục tính tổng

Tensor mô hình thường có dạng `(batch_size, num_classes)`. LSE và softmax của phân loại phải tính trên **trục lớp**, thường là `dim=-1`, không tính gộp cả batch.

~~~python
scores = torch.randn(8, 5)  # 8 mẫu, 5 lớp

log_z_each_sample = torch.logsumexp(scores, dim=1)  # shape (8,)
p_each_sample = torch.softmax(scores, dim=1)       # shape (8, 5)

assert torch.allclose(p_each_sample.sum(dim=1), torch.ones(8))
~~~

Với tensor attention có nhiều chiều, trục softmax thường là trục **vị trí khóa** (key), không phải trục batch hay head. Chọn sai trục có thể vẫn tạo tensor hữu hạn nhưng làm sai mô hình.

## 5. Những biến thể ổn định quan trọng

### 5.1. Sigmoid và binary cross-entropy

Sigmoid có công thức:

\[
\sigma(z)=\frac{1}{1+e^{-z}}.
\]

Việc tính \(\exp(-z)\) trực tiếp dễ tràn khi \(z\) âm rất lớn. Một công thức nhánh ổn định là:

\[
\sigma(z)=
\begin{cases}
1/(1+e^{-z})&z\geq0,\\
e^z/(1+e^z)&z<0.
\end{cases}
\]

Thư viện thường đã cài đặt sigmoid ổn định; quan trọng hơn, **tránh tính sigmoid rồi lấy log riêng** để tạo binary cross-entropy.

Với \(y\in\{0,1\}\), binary cross-entropy từ logit \(z\) là:

\[
\mathcal L
=-y\log\sigma(z)-(1-y)\log(1-\sigma(z))
=\operatorname{softplus}(z)-yz.
\]

Biểu thức ổn định, tránh \(\exp(z)\) với \(z\) dương rất lớn:

\[
\boxed{
\mathcal L=\max(z,0)-yz+\log\left(1+e^{-|z|}\right)
}
\]

~~~python
import torch
import torch.nn.functional as F

binary_logits = torch.tensor([1000.0, -1000.0])
binary_labels = torch.tensor([1.0, 0.0])

loss_each = F.binary_cross_entropy_with_logits(
    binary_logits, binary_labels, reduction="none"
)
print(loss_each)  # giá trị hữu hạn, gần 0
~~~

Với các lớp mất cân bằng, trọng số lớp hoặc `pos_weight` thay đổi loss; cần dùng đúng tham số của framework thay vì áp dụng vô điều kiện công thức không trọng số trên.

### 5.2. `log1p` và `expm1`

Hai hàm này giải quyết bài toán phổ biến khi đối số gần 0:

\[
\operatorname{log1p}(x)=\log(1+x),\qquad
\operatorname{expm1}(x)=e^x-1.
\]

Ví dụ công thức cộng hai số ở miền log:

\[
\operatorname{logaddexp}(a,b)
=\max(a,b)+\operatorname{log1p}\left(e^{-|a-b|}\right).
\]

Khi \(|a-b|\) lớn, số mũ nhỏ không tạo overflow; khi hai giá trị gần nhau, `log1p` hạn chế mất độ chính xác khi cộng với 1.

### 5.3. Log-mean-exp và tổng xác suất ở miền log

Khi cần trung bình các số mũ:

\[
\log\left(\frac1n\sum_i e^{x_i}\right)
=\operatorname{LSE}(\mathbf{x})-\log n.
\]

Nếu cần tổng xác suất có \(\log p_i\) và trọng số không âm \(w_i\):

\[
\log\sum_iw_ip_i
=\operatorname{LSE}\bigl(\log w_i+\log p_i\bigr)
\]

với quy ước \(\log 0=-\infty\). Đây là công thức phổ biến trong mô hình hỗn hợp và tính likelihood từ nhiều nhánh. Tránh chuyển từng \(\log p_i\) về \(p_i\) khi chúng rất âm.

Với tổng có trọng số âm, công thức LSE thông thường không áp dụng trực tiếp, vì log của tổng có thể không xác định; cần xử lý dấu và độ triệt tiêu riêng.

### 5.4. Phép trừ hai số mũ rất gần

Đối với \(a>b\):

\[
\log(e^a-e^b)
=a+\log\left(1-e^{b-a}\right).
\]

Nếu \(b\) gần \(a\), phép trừ \(1-e^{b-a}\) có thể mất nhiều chữ số có nghĩa. Có thể dùng:

\[
a+\operatorname{log}\!\left(-\operatorname{expm1}(b-a)\right).
\]

Kết quả chỉ hợp lệ khi \(a>b\). Nếu \(a=b\), tổng trừ bằng 0 nên log là \(-\infty\); nếu \(a<b\), log thực của hiệu không xác định. Ví dụ này cho thấy không chỉ **tràn/hụt số** mà cả **triệt tiêu chữ số** đều cần thiết kế công thức thích hợp.

## 6. LSE trong attention và tính toán học sâu thực tế

Scaled dot-product attention dùng điểm tương đồng:

\[
S=\frac{QK^\top}{\sqrt{d_k}},\qquad
A=\operatorname{softmax}(S+M),\qquad
O=AV.
\]

Trong đó \(M\) thường mã hóa mask, ví dụ đặt giá trị \(-\infty\) ở những vị trí không được phép chú ý. Với ảnh, văn bản, âm thanh, chuỗi thời gian và biến thể học trên đồ thị, thao tác chuẩn hóa tương tự cũng có thể xuất hiện ở các module attention.

### 6.1. Mask và trường hợp toàn bộ giá trị bị loại

Đối với mỗi hàng có ít nhất một vị trí hợp lệ, các score tại vị trí bị cấm có thể được đặt thành \(-\infty\). Sau đó softmax tập trung trên các vị trí còn lại.

**Cảnh báo:** nếu cả một hàng đều là \(-\infty\), biểu thức trừ max trở thành \(-\infty-(-\infty)=\mathrm{NaN}\). LSE về mặt toán học khi mọi đầu vào là \(-\infty\) bằng \(-\infty\), nhưng phân phối softmax của hàng này **không xác định** vì không có vị trí hợp lệ.

Các lựa chọn tùy quy ước của mô hình:

- Bảo đảm mỗi query có ít nhất một key hợp lệ.
- Bỏ qua query hoàn toàn bị mask trước phép chuẩn hóa.
- Dùng toán tử attention hỗ trợ trường hợp hàng rỗng và định nghĩa rõ đầu ra của nó (chẳng hạn vector 0), rồi kiểm tra gradient và hành vi triển khai.

Không nên tùy tiện thay mọi giá trị \(-\infty\) bằng một số âm lớn nếu điều đó làm điểm bị mask vẫn nhận xác suất dương. Với tính toán mixed precision, giá trị sentinel và hành vi mask cần được kiểm thử ở dtype thực tế.

### 6.2. Precision, mixed precision và tích lũy

Huấn luyện trên GPU thường dùng `float16` hoặc `bfloat16` cho một phần phép toán để giảm bộ nhớ và tăng thông lượng. Tuy nhiên:

- `float16` có giới hạn số mũ hẹp: phép mũ và phép cộng dồn dễ gặp lỗi hơn nếu không chuẩn hóa phù hợp.
- `bfloat16` có miền số mũ rộng hơn `float16`, nhưng phần trị ít bit nên khác biệt nhỏ giữa các logits có thể bị làm tròn mất.
- Phép **tích lũy** (reduction) nên dùng kiểu và kernel được thiết kế phù hợp; một số kernel hỗ trợ tích lũy trong `float32` ngay khi dữ liệu đầu vào có precision thấp.
- `torch.autocast` có thể chọn dtype phù hợp theo toán tử, nhưng không bảo đảm sửa mọi bất ổn của một phép tính tự viết.
- **Gradient scaling** trong mixed precision chủ yếu giúp giảm underflow của gradient nhỏ khi dùng `float16`; nó không thay thế log-sum-exp ổn định và không sửa overflow do logits hoặc dữ liệu không hợp lệ.

Một ví dụ hỗ trợ chẩn đoán:

~~~python
import torch

x = torch.tensor([1000.0, 1001.0, 1002.0], dtype=torch.float32)
assert torch.isfinite(torch.logsumexp(x, dim=0))
assert torch.isfinite(torch.log_softmax(x, dim=0)).all()

# Khi tính reduction nhạy cảm, có thể cân nhắc float32:
x_half = x.to(torch.float16)
log_z = torch.logsumexp(x_half.float(), dim=0)

print(log_z)
~~~

Chuyển dữ liệu sang `float32` **sau khi** các giá trị gốc đã bị làm tròn trong `float16` không khôi phục chữ số đã mất. Nếu cần giữ thông tin, phải kiểm soát dtype tại bước tạo logits và phép cộng dồn trước đó.

## 7. Chẩn đoán lỗi khi huấn luyện

| Triệu chứng | Nguyên nhân số học có thể có | Cách kiểm tra hoặc xử lý |
|---|---|---|
| Loss bằng `inf` ngay ở bước đầu | `exp(logit)` tràn, `-log(0)`, dữ liệu có giá trị không hữu hạn | Dùng loss nhận logits trực tiếp; kiểm tra input và logits bằng `isfinite` |
| Loss chuyển `NaN` sau vài bước | Gradient/activation nổ, `inf-inf`, chia 0, toàn bộ hàng attention bị mask | Kiểm tra tensor đầu tiên trở thành không hữu hạn; xem learning rate, mask, norm gradient |
| Softmax trả `NaN` | `inf/inf`, hàng toàn \(-\infty\), đầu vào có `NaN` | Dùng toán tử chuẩn; kiểm tra từng hàng còn key hợp lệ và đầu vào hữu hạn ở vị trí được phép |
| Xác suất của lớp hiếm bằng 0 | Underflow khi chuyển từ logit/log-probability sang probability | Giữ log-probability, dùng `log_softmax` và `logsumexp` |
| Mọi xác suất gần bằng nhau dù logits khác | Rounding của dtype thấp làm mất chênh lệch | So sánh logits trước/sau ép kiểu; giữ độ chính xác phù hợp tại các phép tính quan trọng |
| Kết quả không khớp giữa CPU, GPU và dtype | Thứ tự cộng dồn, kernel, chế độ làm tròn, subnormal khác nhau | Ghi dtype, phần cứng, framework; so sánh trong dung sai hợp lý |

### 7.1. Quy trình kiểm tra ngắn gọn

1. **Khoanh vùng:** kiểm tra giá trị đầu vào, logits, loss và gradient; tìm tensor đầu tiên chứa `NaN` hoặc `inf`.
2. **Xem lại biểu thức:** có đang tự viết `exp → tổng → log`, `softmax → log`, `sigmoid → BCE` hoặc chia cho xác suất bằng 0 không?
3. **Kiểm tra mask và trục reduction:** bảo đảm còn phần tử hợp lệ trên mỗi hàng, dùng đúng `dim`.
4. **Đối chiếu dtype:** so sánh kết quả `float16`/`bfloat16`/`float32` với `float64` trên mẫu nhỏ khi có thể.
5. **Tách lỗi tối ưu khỏi lỗi số học:** giảm learning rate, quan sát norm gradient, kiểm tra dữ liệu bất thường và thử một batch cố định.
6. **Kiểm tra hồi quy:** tạo một số trường hợp cực trị cố định để bảo đảm thay đổi mã không làm lỗi quay lại.

Khi một thuật toán trả kết quả hữu hạn, điều đó **chưa đủ** để khẳng định nó chính xác. Một giá trị finite nhưng sai lớn vẫn có thể âm thầm làm lệch quá trình học.

## 8. Bài thực hành tự kiểm tra

### Bài 1 — Tính LSE mà không tràn số

Cho \(\mathbf{x}=[-1000,-1001,-1002]\). Hãy tính \(\operatorname{LSE}(\mathbf{x})\) theo công thức ổn định và so với giá trị khi dùng trực tiếp \(\log(\sum_i e^{x_i})\) trong `float64`.

**Gợi ý:** \(m=-1000\), các số mũ sau chuẩn hóa là \([1,e^{-1},e^{-2}]\).

### Bài 2 — Cross-entropy ở logits cực trị

Cho logits \(\mathbf{z}=[0,-1000]\).

1. Xác suất lớp thứ hai có thể trở thành bao nhiêu trong `float32`?
2. Nếu nhãn đúng là lớp thứ hai, cross-entropy từ logits bằng bao nhiêu (xấp xỉ)?
3. Vì sao `-log(softmax(z)[1])` có thể trả về `inf`, còn `F.cross_entropy` vẫn hữu hạn?

### Bài 3 — Chọn biểu thức ổn định

Với \(\mathbf{z}=[1000,999,998]\), cần tính xác suất lớp đầu và log-xác suất lớp cuối. Hãy lựa chọn giữa:

- A: `p = exp(z) / sum(exp(z)); log_p = log(p)`.
- B: `m = max(z); p = exp(z-m) / sum(exp(z-m)); log_p = z - logsumexp(z)`.

Giải thích lựa chọn bằng **giá trị trung gian**, không chỉ vì “B là công thức chuẩn”.

### Bài 4 — Điều tra `NaN` trong attention

Một hàng attention score sau mask là \([-\infty,-\infty,-\infty]\). Hãy xác định lỗi xảy ra ở phép toán nào trong softmax trừ max và đề xuất một hợp đồng đầu ra cho hàng không có key hợp lệ.

### Đáp án tham khảo

**Bài 1.**

\[
\begin{aligned}
\operatorname{LSE}
&=-1000+\log(1+e^{-1}+e^{-2})\\
&\approx -999{,}592394036.
\end{aligned}
\]

Cách trực tiếp có thể tính mọi số mũ thành 0, rồi nhận \(\log(0)=-\infty\), làm mất kết quả hữu hạn.

**Bài 2.** Xác suất lớp thứ hai có thể làm tròn thành `0.0`, nhưng:

\[
\mathcal L
=\operatorname{LSE}(0,-1000)-(-1000)
\approx1000.
\]

Phép `-log(0)` bằng \(+\infty\); phép lấy hiệu logits với LSE không cần biểu diễn xác suất cực nhỏ.

**Bài 3.** Chọn B. Trừ max \(1000\) đưa logits về \([0,-1,-2]\), các số mũ thuộc \((0,1]\). Xác suất lớp đầu xấp xỉ \(0{,}66524096\). Log-xác suất lớp cuối bằng \(998-\operatorname{LSE}(1000,999,998)\approx-2{,}407605964\). Cách A tạo các số mũ \(\exp(1000)\), \(\exp(999)\), \(\exp(998)\) quá lớn cho `float64`.

**Bài 4.** Max của hàng là \(-\infty\); trừ max tạo \(-\infty-(-\infty)\), là `NaN`. Có thể định nghĩa các hàng không có key hợp lệ tạo vector attention toàn 0 và không đóng góp vào đầu ra, nhưng phải triển khai riêng trường hợp này và xác minh gradient; bản thân softmax tiêu chuẩn không định nghĩa một phân phối trên tập rỗng.

## 9. Tổng hợp nguyên tắc áp dụng

- **Giữ phép cộng xác suất nhỏ ở miền log.** Dùng `logsumexp` hoặc `logaddexp` thay cho `log(sum(exp(...)))`.
- **Sử dụng loss nhận logits trực tiếp.** Dùng cross-entropy/log-softmax hoặc BCE-with-logits của framework.
- **Bảo đảm mask hợp lệ.** Hàng attention không có phần tử hợp lệ phải có cách xử lý được định nghĩa rõ.
- **Chọn dtype và kernel có chủ đích.** Mixed precision tối ưu tài nguyên nhưng cần đo sai số và độ ổn định ở các phép tính nhạy cảm.
- **Thử cả dữ liệu cực trị.** Một mô hình có thể hoạt động với logits gần 0 nhưng thất bại khi logits lớn, khi chuỗi dài hoặc khi nhiều giá trị bị mask.

Trong học sâu, ổn định số học là điều kiện để thí nghiệm có thể diễn giải đáng tin cậy: nếu loss, gradient hoặc xác suất bị sai do biểu diễn số, mọi kết luận so sánh kiến trúc và phương pháp tối ưu đều có nguy cơ sai theo. Kỹ thuật log-sum-exp là một ví dụ nền tảng về việc biến đổi một công thức tương đương về mặt toán học thành **thuật toán tính toán đáng tin cậy hơn**.
