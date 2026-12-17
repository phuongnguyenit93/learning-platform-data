# Tính toán trong không gian log để tránh hụt số

Trong mô hình xác suất, ta thường phải nhân nhiều xác suất nhỏ: xác suất của một chuỗi quan sát, likelihood của một bộ dữ liệu hoặc xác suất một văn bản theo Naive Bayes. Về mặt toán học, tích đó hoàn toàn hợp lệ; nhưng máy tính dùng số dấu phẩy động có độ chính xác và miền biểu diễn hữu hạn. Khi tích quá nhỏ, kết quả có thể bị làm tròn thành 0 (*underflow*), dù xác suất thật không bằng 0. Khi cộng hoặc lấy log không ổn định, ta cũng có thể mất độ chính xác hoặc gặp giá trị vô hạn ngoài dự kiến.

Bài học thuộc chương **Phân loại xác suất** của module **AI_MACHINE_LEARNING**. Ta sẽ học cách chuyển phép nhân xác suất thành phép cộng log-probability, dùng **log-sum-exp** để cộng các đại lượng đang ở dạng log, chuẩn hóa bằng **log-softmax**, và áp dụng các kỹ thuật này trong Naive Bayes, likelihood, phân loại đa lớp và mô hình chuỗi. Nguyên tắc xuyên suốt là giữ phép tính ở không gian log càng lâu càng tốt; chỉ đổi về xác suất khi cần hiển thị hoặc dùng một phép tính thật sự yêu cầu xác suất.

Các số liệu và ví dụ trong bài là **dữ liệu giả lập phục vụ học tập**, không đại diện cho dữ liệu của một hệ thống thực.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích underflow và vì sao nhân nhiều xác suất nhỏ dễ làm mất thông tin số học.
2. Chuyển xác suất, tích xác suất và likelihood sang log-probability/log-likelihood.
3. Dùng log-sum-exp để tính tổng các số ở dạng log một cách ổn định.
4. Tính log-softmax và cross-entropy trực tiếp từ logits.
5. Xử lý xác suất bằng 0, giá trị \(-\infty\), smoothing và các trường hợp biên.
6. Áp dụng phép tính trong không gian log cho Naive Bayes và thuật toán forward của HMM.
7. Viết mã Python ổn định số học bằng NumPy và SciPy.
8. Nhận biết khi nào không nên chuyển ngược về xác suất vì giá trị đã quá nhỏ để biểu diễn.

## 1. Vì sao phép tính xác suất có thể gặp vấn đề số học?

### 1.1. Máy tính không biểu diễn được mọi số thực

Máy tính lưu số dấu phẩy động với số bit hữu hạn. Với kiểu double-precision phổ biến (IEEE 754 binary64), miền số dương rất nhỏ có thể biểu diễn được chỉ đến cỡ \(10^{-324}\) nếu tính cả số subnormal; các số nhỏ hơn có thể bị làm tròn thành 0. Miền biểu diễn và độ chính xác có giới hạn, vì vậy phép tính toán học đúng không nhất thiết cho kết quả số học chính xác tuyệt đối.

**Underflow** xảy ra khi kết quả có độ lớn quá nhỏ so với miền biểu diễn, khiến máy tính làm tròn về 0 hoặc mất độ chính xác đáng kể. Ngược lại, **overflow** xảy ra khi độ lớn quá lớn, khiến kết quả vượt miền biểu diễn và thường trở thành \(+\infty\) hoặc \(-\infty\).

### 1.2. Ví dụ nhân nhiều xác suất nhỏ

Giả sử xác suất quan sát một token ở mỗi bước là \(0{,}001\), và ta cần tính tích của 1.000 xác suất như vậy:

\[
P=(0{,}001)^{1000}=10^{-3000}.
\]

Đây là một số dương về mặt toán học, nhưng nhỏ hơn rất nhiều so với miền số dương có thể biểu diễn bằng float64. Phép nhân trực tiếp có thể cho kết quả 0. Nếu dùng kết quả 0 đó để so sánh hai mô hình hoặc tính posterior, ta đã mất thông tin: xác suất 0 do underflow bị nhầm với sự kiện bất khả thi.

Trong bài toán thực tế, vấn đề xuất hiện khi:

- Tính xác suất của một chuỗi dài bằng tích xác suất từng bước.
- Nhân likelihood của hàng nghìn hoặc hàng triệu quan sát.
- Tính xác suất một văn bản dài theo Naive Bayes.
- Tính xác suất đường đi trong Hidden Markov Model.
- Nhân nhiều xác suất có điều kiện trong mô hình Bayes.

### 1.3. Ví dụ Python về underflow

~~~python
import numpy as np

probabilities = np.full(1000, 0.001, dtype=np.float64)

direct_product = np.prod(probabilities)
print("Direct product:", direct_product)

log_product = np.log(probabilities).sum()
print("Log product:", log_product)
print("Log10 product:", log_product / np.log(10))
~~~

Phép nhân trực tiếp có thể in ra `0.0`, trong khi tổng log vẫn giữ được một giá trị hữu hạn gần \(-6907{,}76\). Ta vẫn có thể so sánh log-probability của các chuỗi hoặc mô hình mà không cần biểu diễn tích cực kỳ nhỏ dưới dạng xác suất.

**Lưu ý:** nếu cuối cùng chuyển \(-6907{,}76\) về xác suất bằng `exp`, kết quả vẫn có thể underflow về 0. Không gian log giữ thông tin cho các phép so sánh và tính toán tiếp theo; nó không làm cho một số quá nhỏ bỗng trở nên biểu diễn được dưới dạng xác suất float64.

## 2. Log-probability và log-likelihood

### 2.1. Log của một xác suất

Với xác suất \(p\in(0,1]\), log-probability là:

\[
\ell=\log p.
\]

Do \(0<p\le1\), ta có \(\ell\le0\). Xác suất càng nhỏ thì log-probability càng âm:

| Xác suất \(p\) | \(\log p\) (log tự nhiên) |
| ---: | ---: |
| 1 | 0 |
| 0,5 | -0,6931 |
| 0,1 | -2,3026 |
| 0,01 | -4,6052 |
| 0,001 | -6,9078 |

Trong học máy, log thường là log tự nhiên (cơ số \(e\)), trừ khi ghi rõ cơ số khác. Đổi cơ số chỉ nhân các giá trị với một hằng số dương, nên thứ tự so sánh likelihood không đổi.

Nếu \(p=0\), theo giới hạn \(\log p=-\infty\). Đây là cách biểu diễn một sự kiện có xác suất bằng 0 trong không gian log; nó khác với số 0 do underflow trong phép nhân trực tiếp.

### 2.2. Tích xác suất trở thành tổng log

Với các xác suất \(p_1,\ldots,p_n\):

\[
P=\prod_{i=1}^{n}p_i.
\]

Lấy log:

\[
\boxed{
\log P=\sum_{i=1}^{n}\log p_i.
}
\]

Ta thay một phép nhân nhiều số nhỏ bằng phép cộng các số log. Phép cộng thường ổn định hơn trong trường hợp này và tránh việc tích bị underflow.

Nếu các biến độc lập, tích trên có thể là xác suất đồng thời. Nhưng phép biến đổi log không đòi hỏi độc lập: theo quy tắc dây chuyền,

\[
P(x_1,\ldots,x_T)
=P(x_1)\prod_{t=2}^{T}P(x_t\mid x_1,\ldots,x_{t-1}),
\]

nên:

\[
\log P(x_1,\ldots,x_T)
=\log P(x_1)
+\sum_{t=2}^{T}\log P(x_t\mid x_1,\ldots,x_{t-1}).
\]

Điều quan trọng là dùng đúng xác suất có điều kiện của từng bước; không được tự giả định các quan sát độc lập nếu mô hình không có giả định đó.

### 2.3. Likelihood và log-likelihood

Với dữ liệu \(D=(x_1,\ldots,x_n)\) và tham số mô hình \(\theta\), likelihood:

\[
L(\theta;D)=P(D\mid\theta).
\]

Log-likelihood:

\[
\boxed{\ell(\theta;D)=\log L(\theta;D).}
\]

Nếu các quan sát độc lập có điều kiện theo \(\theta\):

\[
\ell(\theta;D)=\sum_{i=1}^{n}\log P(x_i\mid\theta).
\]

Vì log là hàm đơn điệu tăng, cực đại hóa likelihood và cực đại hóa log-likelihood cho cùng nghiệm tối ưu:

\[
\arg\max_\theta L(\theta;D)
=\arg\max_\theta\ell(\theta;D).
\]

Trong thực tế, log-likelihood thường dễ tính và ổn định hơn. Nhiều thuật toán học xác suất tối ưu negative log-likelihood (NLL), tức \(-\ell\), để chuyển bài toán cực đại hóa thành cực tiểu hóa.

### 2.4. Log-likelihood của phân phối Bernoulli

Với nhãn nhị phân \(y_i\in\{0,1\}\) và xác suất dự đoán \(p_i\):

\[
P(y_i\mid x_i)
=p_i^{y_i}(1-p_i)^{1-y_i}.
\]

Log-likelihood của toàn bộ dữ liệu:

\[
\ell
=\sum_{i=1}^{n}
\left[
y_i\log p_i+(1-y_i)\log(1-p_i)
\right].
\]

Negative log-likelihood là binary cross-entropy:

\[
\boxed{
\operatorname{BCE}
=-\frac1n\sum_{i=1}^{n}
\left[
y_i\log p_i+(1-y_i)\log(1-p_i)
\right].
}
\]

Nếu tính \(\log p_i\) và \(\log(1-p_i)\) từ xác suất đã làm tròn thành 0 hoặc 1, ta có thể gặp \(\log0=-\infty\). Phần sau sẽ trình bày cách tính trực tiếp từ logits để tránh vấn đề này.

## 3. Cộng xác suất trong không gian log: log-sum-exp

### 3.1. Vì sao log của tổng không bằng tổng log?

Phép nhân đơn giản:

\[
\log(ab)=\log a+\log b.
\]

Nhưng phép cộng không có quy tắc:

\[
\log(a+b)\ne\log a+\log b.
\]

Nếu ta có các giá trị log-probability \(a_i=\log p_i\) và muốn tính log của tổng xác suất:

\[
\log\left(\sum_{i=1}^{n}p_i\right)
=\log\left(\sum_{i=1}^{n}e^{a_i}\right).
\]

Biểu thức này gọi là **log-sum-exp (LSE)**:

\[
\boxed{
\operatorname{LSE}(a_1,\ldots,a_n)
=\log\left(\sum_{i=1}^{n}e^{a_i}\right).
}
\]

### 3.2. Công thức ổn định bằng cách trừ giá trị lớn nhất

Tính trực tiếp \(e^{a_i}\) có thể overflow nếu \(a_i\) lớn. Đặt:

\[
m=\max_i a_i.
\]

Ta đưa \(m\) ra ngoài:

\[
\begin{aligned}
\operatorname{LSE}(a)
&=\log\left(\sum_i e^{a_i}\right)\\
&=\log\left(e^m\sum_i e^{a_i-m}\right)\\
&=\boxed{m+\log\left(\sum_i e^{a_i-m}\right)}.
\end{aligned}
\]

Vì \(a_i-m\le0\), các số mũ \(e^{a_i-m}\) không lớn hơn 1, giúp tránh overflow. Đây là thủ thuật ổn định số học quan trọng nhất khi cộng các giá trị trong không gian log.

### 3.3. Ví dụ tính tay

Cho ba log-value:

\[
a=(-1000,-1001,-1002).
\]

Nếu tính trực tiếp \(e^{-1000}\), \(e^{-1001}\), \(e^{-1002}\), các giá trị có thể underflow về 0 trong float64. Dùng công thức ổn định:

\[
\begin{aligned}
m&=-1000,\\
\operatorname{LSE}(a)
&=-1000+\log(1+e^{-1}+e^{-2})\\
&\approx -1000+\log(1{,}5032)\\
&\approx -999{,}5924.
\end{aligned}
\]

Ta thu được một log tổng hữu hạn dù từng số mũ riêng lẻ quá nhỏ để biểu diễn.

### 3.4. Cộng hai giá trị log: logaddexp

Với hai số \(a=\log A\) và \(b=\log B\):

\[
\operatorname{logaddexp}(a,b)
=\log(e^a+e^b).
\]

Đây là trường hợp hai phần tử của log-sum-exp. NumPy cung cấp `np.logaddexp(a, b)` và có thể dùng `np.logaddexp.reduce(values)` để cộng nhiều giá trị ở dạng log.

### 3.5. Trường hợp biên

- Nếu một phần tử bằng \(-\infty\), nó tương ứng xác suất 0 và không đóng góp vào tổng.
- Nếu tất cả phần tử đều là \(-\infty\), log tổng bằng \(-\infty\).
- Nếu có phần tử \(+\infty\), log tổng là \(+\infty\).
- Nếu đầu vào có NaN, cần xác định nguyên nhân; không nên âm thầm bỏ qua NaN vì có thể che giấu lỗi dữ liệu hoặc mô hình.
- Mảng rỗng không có tổng xác suất để chuẩn hóa; thư viện có thể báo lỗi khi tìm max. Cần xử lý trường hợp này ở logic gọi hàm.

## 4. Log-softmax và chuẩn hóa xác suất đa lớp

### 4.1. Softmax

Với logits \(z_1,\ldots,z_K\), softmax tạo phân phối xác suất:

\[
p_k=\frac{e^{z_k}}{\sum_{j=1}^{K}e^{z_j}}.
\]

Mẫu số cộng các số mũ. Nếu logits rất lớn, \(e^{z_k}\) có thể overflow; nếu logits rất âm, số mũ có thể underflow.

### 4.2. Log-softmax

Lấy log:

\[
\begin{aligned}
\log p_k
&=z_k-\log\left(\sum_{j=1}^{K}e^{z_j}\right)\\
&=\boxed{z_k-\operatorname{LSE}(z_1,\ldots,z_K)}.
\end{aligned}
\]

Ta tính log-softmax bằng cách dùng log-sum-exp, không cần tính softmax trước rồi mới lấy log. Kết quả \(\log p_k\le0\), và tổng xác suất sau khi đổi về không gian thường bằng 1 (trong sai số số học).

### 4.3. Ví dụ logits lớn

Giả sử:

\[
z=(1000,1001,999).
\]

Tính \(e^{z_k}\) trực tiếp có nguy cơ overflow. Trừ max \(m=1001\), ta có:

\[
\operatorname{softmax}(z)
=\frac{(e^{-1},1,e^{-2})}{e^{-1}+1+e^{-2}}
\]

\[
\approx(0{,}2447,\ 0{,}6652,\ 0{,}0900).
\]

Log-softmax tương ứng xấp xỉ:

\[
(-1{,}4076,\ -0{,}4076,\ -2{,}4076).
\]

Thêm cùng một hằng số vào mọi logit không làm thay đổi softmax:

\[
\operatorname{softmax}(z+c\mathbf1)
=\operatorname{softmax}(z).
\]

Vì vậy, trừ max là phép biến đổi không làm đổi phân phối xác suất.

### 4.4. Cross-entropy từ logits

Với nhãn đúng là lớp \(y\), cross-entropy cho một mẫu:

\[
\mathcal L=-\log p_y.
\]

Dùng log-softmax:

\[
\boxed{
\mathcal L
=\operatorname{LSE}(z_1,\ldots,z_K)-z_y.
}
\]

Ta tính loss trực tiếp từ logits mà không cần tính xác suất cho mọi lớp trước. Đây là lý do các API deep learning thường nhận logits và nhãn cho hàm cross-entropy thay vì yêu cầu người dùng tự áp dụng softmax trước.

## 5. Tính log-sigmoid và binary cross-entropy ổn định

### 5.1. Sigmoid trực tiếp có thể overflow

Với logit \(z\), sigmoid:

\[
\sigma(z)=\frac{1}{1+e^{-z}}.
\]

Nếu \(z\) rất âm, \(e^{-z}\) có thể overflow. Nếu \(z\) rất dương, xác suất có thể bị làm tròn thành đúng 1; khi lấy \(\log(1-p)\), ta gặp \(\log0\).

### 5.2. Công thức log-sigmoid ổn định

Ta có:

\[
\begin{aligned}
\log\sigma(z)
&=-\log(1+e^{-z})\\
&=-\operatorname{logaddexp}(0,-z).
\end{aligned}
\]

Và:

\[
\begin{aligned}
\log(1-\sigma(z))
&=-\log(1+e^z)\\
&=-\operatorname{logaddexp}(0,z).
\end{aligned}
\]

Hai công thức này cho phép tính log xác suất lớp 1 và lớp 0 mà không cần tạo xác suất sigmoid trước.

### 5.3. Binary cross-entropy từ logits

Với \(y\in\{0,1\}\):

\[
\begin{aligned}
\mathcal L(z,y)
&=-y\log\sigma(z)-(1-y)\log(1-\sigma(z))\\
&=\boxed{\operatorname{logaddexp}(0,z)-yz}.
\end{aligned}
\]

Đây là công thức softplus ổn định. Với batch, lấy trung bình các loss theo mẫu. Nó tránh phép tính \(\log(0)\) do xác suất sigmoid đã bị làm tròn.

### 5.4. Khi nào cần clipping?

Một số quy trình nhận xác suất đã tính từ nguồn ngoài và phải tính log loss. Khi đó có thể clip xác suất vào \([\epsilon,1-\epsilon]\) trước khi lấy log để tránh \(\log0\). Nhưng clipping thay đổi xác suất và làm thay đổi loss; nó không thay thế được cách tính trực tiếp từ logits nếu logits còn sẵn.

Không nên chọn \(\epsilon\) tùy tiện để che lỗi mô hình. Nếu xác suất bằng 0 vì mô hình thực sự gán xác suất 0, cần xem đó là quyết định mô hình hay lỗi underflow. Nếu do ước lượng tần suất bằng 0 trong dữ liệu thưa, có thể cần smoothing theo mô hình xác suất.

## 6. Ứng dụng trong Naive Bayes

### 6.1. Posterior theo Bayes

Với lớp \(c\) và vector đặc trưng \(x\):

\[
P(c\mid x)
=\frac{P(x\mid c)P(c)}{P(x)}.
\]

Để phân loại, mẫu số \(P(x)\) giống nhau giữa các lớp, nên có thể so sánh log-score chưa chuẩn hóa:

\[
\boxed{
\log P(c)+\log P(x\mid c).
}
\]

Với giả định độc lập có điều kiện của Naive Bayes:

\[
P(x\mid c)=\prod_{j=1}^{d}P(x_j\mid c),
\]

nên:

\[
\boxed{
s_c=\log P(c)+\sum_{j=1}^{d}\log P(x_j\mid c).
}
\]

Ta chọn lớp có \(s_c\) lớn nhất. Không cần nhân hàng trăm xác suất nhỏ.

### 6.2. Chuẩn hóa posterior

Nếu cần posterior đã chuẩn hóa:

\[
\log P(c\mid x)
=s_c-\operatorname{LSE}(s_1,\ldots,s_K).
\]

Sau đó:

\[
P(c\mid x)=\exp(\log P(c\mid x)).
\]

Ta chỉ cần đổi về xác suất ở bước cuối nếu cần hiển thị hoặc ra quyết định theo xác suất. Khi chỉ cần chọn lớp có score cao nhất, có thể giữ hoàn toàn ở không gian log.

### 6.3. Smoothing và xác suất bằng 0

Trong Naive Bayes dạng multinomial, nếu một từ chưa từng xuất hiện trong lớp \(c\), ước lượng tần suất không smoothing có thể cho:

\[
P(\text{word}\mid c)=0.
\]

Log của xác suất đó bằng \(-\infty\), khiến tổng log-score của cả văn bản trở thành \(-\infty\). Một từ chưa thấy có thể loại bỏ hoàn toàn lớp đó dù các từ khác là bằng chứng mạnh.

Laplace/additive smoothing với tham số \(\alpha>0\):

\[
P(w\mid c)
=\frac{N_{wc}+\alpha}{N_c+\alpha V},
\]

trong đó:

- \(N_{wc}\) là số lần từ \(w\) xuất hiện trong lớp \(c\).
- \(N_c\) là tổng số token của lớp \(c\).
- \(V\) là kích thước vocabulary.
- \(\alpha\) là hệ số smoothing.

Smoothing là một giả định thống kê về phân phối, không chỉ là thủ thuật số học. Nó giúp xác suất chưa quan sát có giá trị dương và tránh log bằng \(-\infty\) cho mọi từ mới trong vocabulary.

## 7. Ứng dụng trong mô hình chuỗi: forward algorithm của HMM

### 7.1. Vì sao xác suất chuỗi dễ underflow?

Trong Hidden Markov Model (HMM), xác suất một chuỗi quan sát là tổng xác suất của mọi chuỗi trạng thái ẩn có thể tạo ra nó. Mỗi đường đi có xác suất bằng tích xác suất khởi tạo, chuyển trạng thái và phát xạ; chuỗi dài khiến tích rất nhỏ.

Forward algorithm dùng quy hoạch động để tính tổng xác suất hiệu quả, nhưng nếu tính các giá trị alpha ở dạng xác suất, chúng vẫn có thể underflow khi chuỗi dài.

### 7.2. Công thức forward ở dạng xác suất

Gọi:

- \(\pi_j=P(z_1=j)\) là xác suất trạng thái đầu.
- \(A_{ij}=P(z_t=j\mid z_{t-1}=i)\) là xác suất chuyển trạng thái.
- \(B_j(x_t)=P(x_t\mid z_t=j)\) là xác suất phát xạ.

Khởi tạo:

\[
\alpha_1(j)=\pi_jB_j(x_1).
\]

Đệ quy:

\[
\alpha_t(j)
=B_j(x_t)\sum_i\alpha_{t-1}(i)A_{ij}.
\]

Cuối chuỗi:

\[
P(x_{1:T})=\sum_j\alpha_T(j).
\]

### 7.3. Chuyển sang không gian log

Định nghĩa \(a_t(j)=\log\alpha_t(j)\). Khi đó:

\[
a_1(j)=\log\pi_j+\log B_j(x_1).
\]

Đệ quy:

\[
\boxed{
a_t(j)=\log B_j(x_t)
+\operatorname{LSE}_i
\left(a_{t-1}(i)+\log A_{ij}\right).
}
\]

Log-likelihood của chuỗi:

\[
\boxed{
\log P(x_{1:T})=\operatorname{LSE}_j(a_T(j)).
}
\]

Ta thay phép nhân bằng phép cộng và phép cộng xác suất bằng log-sum-exp. Nếu xác suất chuyển hoặc phát xạ bằng 0, log của nó là \(-\infty\); đường đi đó không đóng góp vào tổng.

## 8. Thực hành Python: các phép toán ổn định

Ví dụ dùng NumPy và SciPy. Cài đặt:

~~~bash
pip install numpy scipy
~~~

### 8.1. Tính log-sum-exp ổn định

~~~python
import numpy as np
from scipy.special import logsumexp, log_softmax

log_values = np.array([-1000.0, -1001.0, -1002.0])

stable_value = logsumexp(log_values)
print("log-sum-exp:", stable_value)

# Đối chiếu công thức trừ max.
m = np.max(log_values)
manual_value = m + np.log(np.exp(log_values - m).sum())
print("manual stable result:", manual_value)

# Cộng hai xác suất đang ở dạng log.
two_log_values = np.array([-1000.0, -1001.0])
print("log of sum of two values:", logsumexp(two_log_values))
~~~

`scipy.special.logsumexp` thực hiện phép tính ổn định và hỗ trợ trục (`axis`) cùng trọng số. Khi triển khai trong dự án, ưu tiên hàm thư viện đã được kiểm thử thay vì tự viết lại nếu không có lý do đặc biệt.

### 8.2. Log-softmax và cross-entropy từ logits

~~~python
logits = np.array([1000.0, 1001.0, 999.0])

log_probabilities = log_softmax(logits)
probabilities = np.exp(log_probabilities)

print("log probabilities:", log_probabilities)
print("probabilities:", probabilities)
print("sum:", probabilities.sum())

true_class = 1
negative_log_likelihood = -log_probabilities[true_class]
print("NLL:", negative_log_likelihood)
~~~

Không tính `np.exp(logits)` trực tiếp. Hàm `log_softmax` trừ log-sum-exp để tránh overflow, còn `exp` chỉ được gọi sau khi đã có log-probability đã chuẩn hóa.

### 8.3. Binary cross-entropy ổn định từ logits

~~~python
def binary_cross_entropy_from_logits(logits, targets):
    logits = np.asarray(logits, dtype=np.float64)
    targets = np.asarray(targets, dtype=np.float64)
    per_sample_loss = np.logaddexp(0.0, logits) - targets * logits
    return per_sample_loss.mean()


large_logits = np.array([-1000.0, 1000.0, -20.0, 20.0])
targets = np.array([0.0, 1.0, 1.0, 0.0])

loss = binary_cross_entropy_from_logits(large_logits, targets)
print("Stable BCE:", loss)
~~~

Hàm trên tính trực tiếp từ logits. Với logit lớn dương và nhãn 1, loss gần 0; với logit lớn dương và nhãn 0, loss lớn, phản ánh dự đoán rất tự tin nhưng sai. Công thức không cần tính sigmoid rồi lấy log.

### 8.4. Naive Bayes bằng log-score

Ví dụ tối giản với hai lớp và ba từ. Các xác suất điều kiện đã được smoothing:

~~~python
import numpy as np
from scipy.special import logsumexp

class_log_prior = np.log(np.array([0.6, 0.4]))

# Mỗi hàng là một lớp; mỗi cột là xác suất của một từ trong lớp đó.
feature_log_prob = np.log(np.array([
    [0.50, 0.30, 0.20],  # class 0
    [0.10, 0.20, 0.70],  # class 1
]))

# Văn bản có số lần xuất hiện của ba từ tương ứng.
word_counts = np.array([2, 1, 3])

class_log_score = class_log_prior + feature_log_prob @ word_counts
log_posterior = class_log_score - logsumexp(class_log_score)
posterior = np.exp(log_posterior)

print("Unnormalized log scores:", class_log_score)
print("Log posterior:", log_posterior)
print("Posterior:", posterior)
print("Predicted class:", int(np.argmax(class_log_score)))
~~~

Phép nhân ma trận `feature_log_prob @ word_counts` là tổng có trọng số của log xác suất theo số lần xuất hiện. Ta cộng log prior rồi chuẩn hóa bằng log-sum-exp. Ví dụ này giả định mô hình multinomial Naive Bayes và các xác suất đã được ước lượng đúng theo vocabulary đã định.

### 8.5. Forward algorithm trong không gian log

~~~python
import numpy as np
from scipy.special import logsumexp

# Hai trạng thái ẩn: 0 và 1.
start_prob = np.array([0.6, 0.4])
transition = np.array([
    [0.7, 0.3],
    [0.4, 0.6],
])

# emission_prob[t, j]: xác suất quan sát tại thời điểm t
# nếu trạng thái ẩn là j. Dùng chuỗi giả lập ba thời điểm.
emission_prob = np.array([
    [0.5, 0.1],
    [0.4, 0.3],
    [0.2, 0.8],
])

log_start = np.log(start_prob)
log_transition = np.log(transition)
log_emission = np.log(emission_prob)

log_alpha = log_start + log_emission[0]

for t in range(1, len(emission_prob)):
    next_log_alpha = np.empty_like(log_alpha)
    for j in range(len(start_prob)):
        next_log_alpha[j] = (
            log_emission[t, j]
            + logsumexp(log_alpha + log_transition[:, j])
        )
    log_alpha = next_log_alpha

log_sequence_probability = logsumexp(log_alpha)
print("Log probability of sequence:", log_sequence_probability)
print("Probability (if representable):",
      np.exp(log_sequence_probability))
~~~

Ở mỗi bước, `logsumexp` cộng các đường đi kết thúc ở trạng thái trước đó rồi chuyển sang trạng thái \(j\). Khi chuỗi dài, có thể giữ `log_sequence_probability` để so sánh hoặc cộng likelihood của nhiều chuỗi mà không cần đổi về xác suất.

## 9. Những lưu ý và lỗi thường gặp

| Lỗi | Vì sao sai | Cách làm đúng |
| --- | --- | --- |
| Nhân hàng nghìn xác suất nhỏ trực tiếp | Tích có thể underflow về 0. | Cộng log-probability. |
| Cộng các log-probability trực tiếp | \(\log(a+b)\) không bằng \(\log a+\log b\). | Dùng log-sum-exp. |
| Tính `exp(logits)` rồi chia tổng | Có thể overflow với logits lớn. | Dùng log-softmax hoặc trừ max trước khi exponentiate. |
| Tính sigmoid rồi lấy `log(p)` | Xác suất có thể bị làm tròn thành 0/1. | Tính log-sigmoid hoặc BCE trực tiếp từ logits. |
| Coi underflow bằng 0 là xác suất thật bằng 0 | Mất phân biệt giữa lỗi số học và sự kiện bất khả thi. | Giữ log-value và kiểm tra nguồn xác suất. |
| Thêm epsilon vào mọi xác suất mà không giải thích | Thay đổi mô hình và có thể che lỗi ước lượng. | Dùng smoothing có ý nghĩa thống kê khi tần suất bằng 0; dùng log-domain cho lỗi số học. |
| Chuyển log-likelihood về likelihood quá sớm | Giá trị có thể underflow lần nữa. | Giữ log-likelihood đến khi thật sự cần xác suất. |
| Quên rằng log(0) = \(-\infty\) | Tổng log có thể trở thành \(-\infty\). | Xác định xác suất 0 có chủ ý hay do dữ liệu thưa; smoothing khi phù hợp. |
| So sánh likelihood trên các tập dữ liệu có kích thước khác nhau | Tổng log-likelihood phụ thuộc số quan sát. | Cân nhắc average log-likelihood hoặc NLL trên mỗi quan sát khi mục tiêu so sánh cần chuẩn hóa. |
| Dùng log cơ số khác nhau trong cùng phép tính | Thang đo không nhất quán. | Dùng một cơ số thống nhất, thường là log tự nhiên. |

### 9.1. Khi nào cần giữ giá trị \(-\infty\)?

Nếu một sự kiện thật sự có xác suất 0 theo mô hình, log-probability bằng \(-\infty\) là biểu diễn đúng. Không nên tự thay bằng một xác suất nhỏ tùy tiện nếu điều đó làm thay đổi giả định mô hình. Trong Naive Bayes, smoothing thường hợp lý vì tần suất mẫu bằng 0 không chứng minh xác suất tổng thể bằng 0.

### 9.2. Log-domain không giải quyết mọi vấn đề số học

Không gian log xử lý tốt tích và tổng xác suất, nhưng vẫn cần:

- Tránh cộng hai số rất lớn trái dấu nếu phép tính gây mất chữ số có nghĩa.
- Kiểm tra NaN, \(+\infty\), \(-\infty\) và dữ liệu đầu vào không hợp lệ.
- Dùng kiểu số đủ độ chính xác và hàm thư viện ổn định.
- Chỉ exponentiate khi kết quả nằm trong miền biểu diễn hoặc khi chấp nhận giá trị làm tròn.
- Xử lý trường hợp mọi trạng thái/đường đi đều bất khả thi, khi log-sum-exp bằng \(-\infty\).

## 10. Bài tập tự luyện

### Đề bài

**Bài 1 — Underflow.** Một mô hình tính xác suất chuỗi bằng tích của 500 xác suất, mỗi xác suất bằng 0,002. Viết log-probability của chuỗi. Vì sao nên giữ kết quả ở dạng log?

**Bài 2 — Log-likelihood.** Ba quan sát độc lập có likelihood lần lượt 0,2; 0,5; 0,1. Tính log-likelihood tổng bằng log tự nhiên.

**Bài 3 — Log-sum-exp.** Với \(a=(-100,-101)\), tính \(\operatorname{LSE}(a)\) bằng cách trừ max. Vì sao tính \(e^{-100}+e^{-101}\) trực tiếp kém ổn định hơn?

**Bài 4 — Log-softmax.** Logits là \((2,1,0)\). Viết công thức log-softmax của lớp thứ hai. Không cần dùng máy tính để viết biểu thức chính xác.

**Bài 5 — Binary cross-entropy.** Với logit \(z=10\) và nhãn \(y=1\), viết BCE ổn định từ logits. Kết quả gần 0 hay lớn? Nếu \(y=0\) thì sao?

**Bài 6 — Naive Bayes.** Hai lớp có log prior lần lượt là \(-0,5\) và \(-1,0\). Tổng log-likelihood đặc trưng của hai lớp lần lượt là \(-12\) và \(-10\). Lớp nào có log-score lớn hơn? Nếu cần posterior, phải làm gì?

**Bài 7 — Xác suất bằng 0.** Một từ không xuất hiện trong lớp của tập train khiến ước lượng \(P(w\mid c)=0\). Vì sao log-score của văn bản có thể thành \(-\infty\)? Smoothing giải quyết vấn đề theo cách nào?

**Bài 8 — HMM.** Trong forward algorithm, vì sao bước cộng qua các trạng thái trước phải dùng log-sum-exp, còn bước kết hợp xác suất chuyển và phát xạ trở thành phép cộng log?

**Bài 9 — Chuyển ngược.** Một log-probability bằng \(-1000\). Có nên gọi `exp(-1000)` để lưu kết quả làm xác suất không? Khi nào có thể cần đổi ngược?

**Bài 10 — Chọn cách tính.** Một hàm nhận logits của mô hình phân loại đa lớp và nhãn đúng. Nên tính softmax rồi log hay tính cross-entropy trực tiếp từ logits? Giải thích.

### Gợi ý đối chiếu

1. \(\log P=500\log(0{,}002)\approx-3107{,}30\). Tích xác suất rất nhỏ có thể underflow; tổng log vẫn hữu hạn và có thể dùng để so sánh hoặc cộng likelihood.
2. \(\ell=\log0{,}2+\log0{,}5+\log0{,}1=\log0{,}01\approx-4{,}6052\).
3. \(m=-100\), \(\operatorname{LSE}=-100+\log(1+e^{-1})\approx-99{,}6867\). Tính trực tiếp các số mũ rất nhỏ có thể mất độ chính xác hoặc underflow khi trị tuyệt đối của số mũ lớn hơn.
4. \(\log p_2=1-\log(e^2+e^1+e^0)\). Đây là logit của lớp 2 trừ log-sum-exp của mọi logits.
5. \(\mathcal L=\operatorname{logaddexp}(0,10)-10\approx0{,}0000454\), gần 0. Nếu \(y=0\), loss \(=\operatorname{logaddexp}(0,10)\approx10{,}0000454\), lớn vì dự đoán rất tự tin nhưng sai.
6. Score lớp 0 là \(-0{,}5-12=-12{,}5\); lớp 1 là \(-1-10=-11\), nên lớp 1 có score lớn hơn. Posterior chuẩn hóa bằng cách trừ \(\operatorname{LSE}(-12{,}5,-11)\) khỏi từng score rồi exponentiate nếu cần xác suất.
7. Một thừa số 0 làm tích bằng 0 và tổng log có \(-\infty\). Additive/Laplace smoothing cộng pseudo-count và điều chỉnh mẫu số để xác suất từ chưa thấy vẫn dương theo giả định smoothing.
8. Tích chuyển trạng thái và phát xạ thành tổng log; tổng các đường đi thay thế thành log-sum-exp. Hai phép toán này tương ứng đúng với quy tắc xác suất khi chuyển sang log-domain.
9. Không nên nếu mục tiêu là giữ độ chính xác hoặc tiếp tục tính toán; `exp(-1000)` có thể underflow thành 0. Chỉ đổi ngược khi cần hiển thị/xuất xác suất và giá trị nằm trong miền biểu diễn phù hợp.
10. Tính cross-entropy trực tiếp từ logits bằng log-sum-exp/log-softmax ổn định hơn. Softmax rồi log có thể overflow, underflow hoặc tạo log(0).

## Ghi nhớ

- **Underflow** làm tích nhiều xác suất nhỏ bị làm tròn về 0; log-domain giữ được tổng log hữu hạn để tiếp tục tính toán.
- Phép nhân xác suất thành phép cộng log: \(\log\prod_i p_i=\sum_i\log p_i\).
- Phép cộng xác suất phải dùng **log-sum-exp**: \(\log\sum_i e^{a_i}=m+\log\sum_i e^{a_i-m}\), với \(m=\max_i a_i\).
- **Log-softmax** và cross-entropy nên được tính trực tiếp từ logits để tránh overflow/underflow khi tính softmax rồi mới lấy log.
- Naive Bayes và HMM dùng tổng log-score cùng log-sum-exp để tránh nhân nhiều xác suất nhỏ.
- \(-\infty\) biểu diễn xác suất bằng 0 theo mô hình; smoothing xử lý tần suất chưa quan sát theo giả định thống kê, còn log-domain xử lý độ ổn định số học.
- Chỉ đổi từ log về xác suất khi thật sự cần; nếu số quá nhỏ, phép exponentiate cuối vẫn có thể underflow.
