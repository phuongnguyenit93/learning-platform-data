# Xác suất đúng, sai số ước lượng và chi phí lấy mẫu

Một thuật toán ngẫu nhiên có thể không đưa ra cùng một kết quả ở mọi lần chạy, ngay cả khi đầu vào không đổi. Vì vậy, khi đánh giá thuật toán, ta cần mô tả không chỉ thời gian chạy mà còn xác suất kết quả đúng, mức sai số của kết quả ước lượng và số mẫu cần lấy để đạt một bảo đảm mong muốn.

Với một bộ ước lượng, phát biểu “sai số trung bình nhỏ” không đồng nghĩa “xác suất sai số vượt ngưỡng nhỏ”. Ta cần phân biệt kỳ vọng, phương sai, sai số cộng, sai số tương đối, xác suất thất bại và mức tin cậy. Các bất đẳng thức tập trung như Hoeffding và Chernoff liên hệ số mẫu với độ chính xác `ε` và xác suất thất bại `δ`.

Hai tham số thường xuất hiện trong bảo đảm xác suất là:

- `ε`: dung sai sai số mà ta chấp nhận.
- `δ`: xác suất thất bại tối đa; bảo đảm thành công có xác suất ít nhất `1-δ`.

Với các mẫu độc lập và bị chặn, số mẫu thường tăng theo `1/ε²` và `log(1/δ)`. Nhưng lấy mẫu cũng có chi phí: sinh mẫu, truy cập dữ liệu, tính toán trên mẫu và tổng hợp kết quả. Bài học này xây dựng các khái niệm và công thức đó, phân biệt Monte Carlo với Las Vegas, giải thích khuếch đại xác suất đúng và chỉ ra những giả định cần kiểm tra trước khi dùng một cận.

## 1. Xác suất đúng của thuật toán ngẫu nhiên

Thuật toán ngẫu nhiên (*randomized algorithm*) sử dụng các bit ngẫu nhiên hoặc lấy mẫu từ một phân phối trong quá trình chạy. Với cùng đầu vào `x`, các lần chạy khác nhau có thể có kết quả khác nhau.

Gọi `R` là nguồn ngẫu nhiên của thuật toán và `A(x;R)` là kết quả khi chạy trên đầu vào `x`. Nếu `Correct(x)` là tập các kết quả được xem là đúng, xác suất đúng trên đầu vào đó là:

\[
P_{success}(x)=\Pr_R[A(x;R)\in Correct(x)].
\]

Xác suất thất bại:

\[
P_{fail}(x)=1-P_{success}(x).
\]

Một bảo đảm worst-case theo đầu vào thường yêu cầu:

\[
\forall x,\quad P_{success}(x)\ge 1-\delta.
\]

Điều này khác với phát biểu xác suất đúng trung bình trên một phân phối đầu vào `D`:

\[
\Pr_{x\sim D,\ R}[A(x;R)\text{ đúng} ]\ge1-\delta.
\]

Bảo đảm thứ hai phụ thuộc vào phân phối `D`; nó không nhất thiết đúng cho từng đầu vào riêng lẻ.

### 1.1. Xác suất của thuật toán và xác suất của dữ liệu

Cần xác định ngẫu nhiên đến từ đâu:

- **Ngẫu nhiên nội bộ:** thuật toán chọn pivot, hash seed hoặc bit ngẫu nhiên.
- **Lấy mẫu dữ liệu:** thuật toán quan sát một tập con ngẫu nhiên của quần thể.
- **Đầu vào ngẫu nhiên:** đầu vào được sinh theo một phân phối, còn thuật toán có thể hoàn toàn xác định.

Ba nguồn ngẫu nhiên này dẫn đến những phát biểu khác nhau. Khi nói xác suất đúng, hãy ghi rõ xác suất lấy trên bit ngẫu nhiên của thuật toán, trên mẫu dữ liệu hay trên cả hai.

## 2. Biến ngẫu nhiên và bộ ước lượng

Giả sử ta muốn ước lượng một đại lượng chưa biết `θ`, chẳng hạn tỷ lệ lỗi của thiết bị, xác suất một truy vấn có kết quả nhất định hoặc giá trị trung bình của một đại lượng.

Ta lấy mẫu ngẫu nhiên `X₁, X₂, …, Xₘ` và tính một bộ ước lượng:

\[
\hat\theta=g(X_1,\ldots,X_m).
\]

Kết quả `θ̂` là biến ngẫu nhiên vì nó phụ thuộc vào mẫu. Sau khi mẫu được quan sát, ta nhận được một giá trị cụ thể, nhưng trước khi lấy mẫu ta có thể phân tích phân phối của nó.

Một bộ ước lượng cần được đánh giá theo nhiều tiêu chí:

- Kỳ vọng `E[θ̂]`.
- Độ chệch (*bias*).
- Phương sai `Var(θ̂)`.
- Sai số tuyệt đối hoặc sai số tương đối.
- Xác suất sai số vượt dung sai.
- Chi phí lấy mẫu và tính toán.

Không có một tiêu chí đơn lẻ nào mô tả đầy đủ chất lượng của bộ ước lượng.

## 3. Kỳ vọng, độ chệch và phương sai

Kỳ vọng của bộ ước lượng là:

\[
E[\hat\theta].
\]

Độ chệch:

\[
\boxed{Bias(\hat\theta)=E[\hat\theta]-\theta.}
\]

Nếu `E[θ̂]=θ`, bộ ước lượng được gọi là không chệch (*unbiased*). Nếu không, nó có độ chệch.

Phương sai:

\[
\boxed{Var(\hat\theta)=E[(\hat\theta-E[\hat\theta])^2].}
\]

Phương sai đo mức độ phân tán của bộ ước lượng quanh kỳ vọng của chính nó. Một bộ ước lượng có thể không chệch nhưng phương sai lớn; ngược lại, một bộ ước lượng có độ chệch nhỏ có thể có phương sai thấp.

Sai số bình phương trung bình (*mean squared error*, MSE) phân rã thành:

\[
\boxed{MSE(\hat\theta)=Var(\hat\theta)+Bias(\hat\theta)^2.}
\]

MSE kết hợp cả độ chệch và phương sai. Căn bậc hai của MSE có cùng đơn vị với đại lượng được ước lượng.

### 3.1. Không chệch không có nghĩa là luôn gần giá trị đúng

Một bộ ước lượng không chệch chỉ thỏa điều kiện kỳ vọng. Nó vẫn có thể tạo ra kết quả rất xa `θ` ở một số lần lấy mẫu.

Ví dụ, xét biến ngẫu nhiên `X`:

\[
X=\begin{cases}
0,&\text{với xác suất }0.99,\\
100,&\text{với xác suất }0.01.
\end{cases}
\]

Ta có `E[X]=1`, nhưng trong 99% lần quan sát, kết quả bằng `0`, cách kỳ vọng `1` một đơn vị. Kỳ vọng không mô tả xác suất tập trung quanh giá trị đó.

Vì vậy, nếu yêu cầu là “ước lượng gần `θ` với xác suất ít nhất 95%”, ta cần một cận xác suất chứ không chỉ báo cáo `E[θ̂]`.

## 4. Sai số cộng và sai số tương đối của bộ ước lượng

Sai số cộng của một lần ước lượng là:

\[
E_{abs}=|\hat\theta-\theta|.
\]

Một bảo đảm cộng với dung sai `ε` và xác suất thất bại `δ` có dạng:

\[
\boxed{\Pr(|\hat\theta-\theta|\le\epsilon)\ge1-\delta.}
\]

Nếu `θ≠0`, sai số tương đối là:

\[
E_{rel}=\frac{|\hat\theta-\theta|}{|\theta|}.
\]

Bảo đảm nhân có dạng:

\[
\boxed{\Pr(|\hat\theta-\theta|\le\epsilon|\theta|)\ge1-\delta.}
\]

Sai số tương đối không xác định tại `θ=0` và có thể trở nên rất lớn khi `θ` gần `0`. Khi đại lượng có thể bằng hoặc gần `0`, nên dùng bảo đảm cộng hoặc dung sai hỗn hợp:

\[
|\hat\theta-\theta|\le\epsilon_{abs}+\epsilon_{rel}|\theta|.
\]

Trong các bảo đảm xác suất, toàn bộ bất đẳng thức sai số phải nằm bên trong sự kiện có xác suất ít nhất `1-δ`.

## 5. Xác suất thất bại khác với sai số kỳ vọng

Có hai loại phát biểu thường bị nhầm:

1. **Cận kỳ vọng:** `E[|θ̂-θ|]≤η`.
2. **Cận xác suất:** `Pr(|θ̂-θ|>ε)≤δ`.

Cận kỳ vọng nói về trung bình qua nhiều lần chạy. Cận xác suất giới hạn tần suất hoặc xác suất vượt một ngưỡng cụ thể.

Từ cận kỳ vọng của một biến ngẫu nhiên không âm `Z`, bất đẳng thức Markov cho:

\[
\boxed{\Pr(Z\ge t)\le\frac{E[Z]}t.}
\]

Do đó, nếu `E[|θ̂-θ|]≤η`, ta suy ra:

\[
\Pr(|\hat\theta-\theta|\ge\epsilon)\le\frac\eta\epsilon.
\]

Cận này có thể khá lỏng. Nếu biết phương sai, bất đẳng thức Chebyshev cho:

\[
\boxed{\Pr(|X-E[X]|\ge t)\le\frac{Var(X)}{t^2}.}
\]

Các cận tập trung chuyên biệt thường cho bảo đảm mạnh hơn khi mẫu độc lập và bị chặn hoặc có cấu trúc phân phối phù hợp.

## 6. Ước lượng tỷ lệ bằng mẫu Bernoulli

Giả sử trong một quần thể, mỗi phần tử có thể được phân loại là thành công/thất bại. Gọi `p` là tỷ lệ thành công chưa biết.

Lấy `m` mẫu độc lập, cùng phân phối. Đặt:

\[
X_i=\begin{cases}
1,&\text{nếu mẫu thứ }i\text{ là thành công},\\
0,&\text{nếu mẫu thứ }i\text{ là thất bại}.
\end{cases}
\]

Khi đó `X_i` là biến Bernoulli với:

\[
E[X_i]=p,\qquad Var(X_i)=p(1-p).
\]

Bộ ước lượng tỷ lệ mẫu là:

\[
\boxed{\hat p=\bar X=\frac1m\sum_{i=1}^{m}X_i.}
\]

Do các mẫu độc lập:

\[
E[\hat p]=p,
\qquad
Var(\hat p)=\frac{p(1-p)}m.
\]

Vậy `p̂` không chệch và sai số chuẩn là:

\[
SE(\hat p)=\sqrt{\frac{p(1-p)}m}.
\]

Vì `p` chưa biết, ta có thể dùng cận `p(1-p)≤1/4`:

\[
SE(\hat p)\le\frac1{2\sqrt m}.
\]

Sai số chuẩn mô tả độ lệch chuẩn, không tự nó là một bảo đảm xác suất chính xác. Muốn có bảo đảm phân phối tự do, ta có thể dùng bất đẳng thức Hoeffding.

## 7. Bất đẳng thức Hoeffding cho sai số cộng

Cho `X₁,…,Xₘ` là các biến ngẫu nhiên độc lập và `a_i≤X_i≤b_i`. Gọi:

\[
\bar X=\frac1m\sum_{i=1}^{m}X_i,
\qquad
\mu=E[\bar X].
\]

Bất đẳng thức Hoeffding cho:

\[
\boxed{
\Pr(|\bar X-\mu|\ge\epsilon)
\le 2\exp\left(
-\frac{2m^2\epsilon^2}{\sum_{i=1}^{m}(b_i-a_i)^2}
\right).
}
\]

Nếu các biến cùng bị chặn trong `[0,1]`, công thức rút gọn thành:

\[
\boxed{\Pr(|\bar X-\mu|\ge\epsilon)\le2e^{-2m\epsilon^2}.}
\]

Đây là cận cho sai số cộng của trung bình mẫu. Nó không yêu cầu các biến phải có phân phối Bernoulli, nhưng yêu cầu độc lập và bị chặn như đã nêu.

### 7.1. Suy ra số mẫu cần thiết

Ta muốn xác suất sai số vượt `ε` không quá `δ`:

\[
2e^{-2m\epsilon^2}\le\delta.
\]

Lấy logarit:

\[
-2m\epsilon^2\le\ln(\delta/2).
\]

Suy ra:

\[
\boxed{m\ge\frac{\ln(2/\delta)}{2\epsilon^2}.}
\]

Vì vậy, số mẫu đủ để đạt sai số cộng `ε` với xác suất ít nhất `1-δ` tăng theo:

\[
\boxed{m=O\left(\frac1{\epsilon^2}\log\frac1\delta\right).}
\]

Hệ số và logarit chính xác phụ thuộc dạng cận được dùng. Công thức cụ thể phía trên là một lựa chọn bảo thủ từ Hoeffding cho biến trong `[0,1]`.

### 7.2. Khoảng tin cậy phân phối tự do

Từ Hoeffding, với xác suất ít nhất `1-δ`:

\[
|\bar X-\mu|\le\sqrt{\frac{\ln(2/\delta)}{2m}}.
\]

Do đó, một khoảng tin cậy Hoeffding là:

\[
\boxed{\left[
\bar X-\sqrt{\frac{\ln(2/\delta)}{2m}},\;
\bar X+\sqrt{\frac{\ln(2/\delta)}{2m}}
\right].}
\]

Nếu biết `X_i∈[0,1]`, có thể giao khoảng này với `[0,1]`. Bảo đảm là xác suất bao phủ của thủ tục lấy mẫu qua các lần lặp; không nên diễn giải như xác suất hậu nghiệm rằng một tham số cố định nằm trong khoảng sau khi đã quan sát dữ liệu nếu chưa có mô hình Bayes.

## 8. Ví dụ tính số mẫu theo Hoeffding

Một nhóm muốn ước lượng tỷ lệ yêu cầu bị lỗi trong một hệ thống. Mỗi mẫu cho kết quả `0` hoặc `1`, và nhóm muốn sai số tuyệt đối không quá `0.02` với xác suất ít nhất `0.95`.

Ta có:

\[
\epsilon=0.02,\qquad\delta=0.05.
\]

Số mẫu đủ theo Hoeffding:

\[
m\ge\frac{\ln(2/0.05)}{2(0.02)^2}
=\frac{\ln40}{0.0008}
\approx 4611.1.
\]

Vì số mẫu là số nguyên, chọn ít nhất `4612` mẫu.

Kết luận chính xác là: với `4612` mẫu Bernoulli độc lập và cùng phân phối, cận Hoeffding bảo đảm xác suất sai lệch tuyệt đối của tỷ lệ mẫu không quá `0.02` ít nhất `0.95`. Đây là bảo đảm phân phối tự do; nếu có thêm giả định hoặc dùng phương pháp khoảng tin cậy khác, số mẫu thực tế có thể giảm, nhưng phải chứng minh và nêu rõ giả định.

## 9. Bất đẳng thức Chernoff cho sai số nhân

Sai số cộng không phải lúc nào cũng là thước đo phù hợp. Nếu kỳ vọng `μ` lớn và ta muốn sai lệch theo tỷ lệ `εμ`, có thể dùng cận Chernoff cho tổng các biến Bernoulli độc lập.

Cho:

\[
S=\sum_{i=1}^{m}X_i,
\qquad X_i\sim Bernoulli(p_i)\text{ độc lập},
\]

và `μ=E[S]=Σp_i`. Với `0<ε≤1`, một dạng cận hai phía thường dùng là:

\[
\boxed{\Pr(|S-\mu|\ge\epsilon\mu)
\le2\exp\left(-\frac{\epsilon^2\mu}{3}\right).}
\]

Cận này cho xác suất sai số tương đối của tổng không quá `ε` với xác suất ít nhất `1-δ`, nếu chọn `μ` đủ lớn.

### 9.1. Suy ra số mẫu cho tỷ lệ hiếm

Nếu `X_i` là các mẫu Bernoulli cùng xác suất `p`, thì `S=ΣX_i` và `μ=mp`. Cận Chernoff cho:

\[
\Pr(|\hat p-p|\ge\epsilon p)
=\Pr(|S-mp|\ge\epsilon mp)
\le2e^{-\epsilon^2mp/3}.
\]

Để xác suất thất bại không quá `δ`, chỉ cần:

\[
\boxed{m\ge\frac{3}{p\epsilon^2}\ln\frac2\delta.}
\]

Đây là cận hữu ích khi `p` có một cận dưới đã biết hoặc ta thiết kế số mẫu theo mức tỷ lệ nhỏ nhất cần phát hiện. Nếu `p` hoàn toàn không biết và có thể bằng `0`, không thể thay một giá trị ước đoán tùy tiện vào công thức rồi tuyên bố bảo đảm.

### 9.2. So sánh sai số cộng và sai số nhân

| Mục tiêu | Cận thường dùng | Số mẫu điển hình |
|---|---|---|
| Sai số cộng của trung bình biến trong `[0,1]` | Hoeffding | `O(ε⁻² log(1/δ))` |
| Sai số nhân của tổng Bernoulli | Chernoff | `O((1/(pε²)) log(1/δ))` với xác suất thành công `p` |

Khi `p` nhỏ, ước lượng tương đối chính xác tỷ lệ hiếm có thể cần nhiều mẫu hơn đáng kể so với ước lượng sai số cộng cố định.

## 10. Chi phí lấy mẫu và tổng chi phí thuật toán

Số mẫu không phải toàn bộ thời gian chạy. Gọi:

- `m`: số mẫu.
- `C_sample`: chi phí tạo hoặc lấy một mẫu.
- `C_process`: chi phí xử lý một mẫu.
- `C_setup`: chi phí khởi tạo.
- `C_aggregate(m)`: chi phí tổng hợp các mẫu.

Một mô hình đơn giản:

\[
\boxed{T(m)=C_{setup}+m(C_{sample}+C_{process})+C_{aggregate}(m).}
\]

Nếu lấy và xử lý mỗi mẫu tốn `Θ(1)`, tổng chi phí là `Θ(m)`. Nếu mỗi mẫu yêu cầu truy vấn cơ sở dữ liệu `Θ(log N)`, tổng chi phí có thể là `Θ(m log N)`. Nếu lấy mẫu đòi hỏi quét toàn bộ dữ liệu, giả định chi phí mỗi mẫu hằng số sẽ sai.

### 10.1. Chi phí sinh ngẫu nhiên

Nguồn ngẫu nhiên cũng có chi phí. Một số thuật toán cần:

- Sinh bit ngẫu nhiên hoặc số giả ngẫu nhiên.
- Lấy mẫu đều trong một khoảng lớn.
- Lấy mẫu theo trọng số.
- Lấy mẫu từ một phân phối có điều kiện.
- Truy cập dữ liệu hoặc dịch vụ bên ngoài để lấy quan sát.

Nếu lấy mẫu có thể thực hiện bằng rejection sampling, số lần thử có thể là biến ngẫu nhiên. Cần phân tích số lần thử kỳ vọng hoặc xác suất vượt ngưỡng, thay vì giả định mỗi mẫu luôn có chi phí cố định.

### 10.2. Thời gian kỳ vọng và bảo đảm thời gian

Nếu mỗi mẫu có chi phí ngẫu nhiên `C_i`, tổng thời gian là biến ngẫu nhiên:

\[
T_m=C_{setup}+\sum_{i=1}^{m}C_i+C_{aggregate}.
\]

Phân tích `E[T_m]` cho thời gian kỳ vọng. Nếu ứng dụng có giới hạn thời gian nghiêm ngặt, cần thêm một cận xác suất như:

\[
\Pr(T_m\le t)\ge1-\delta.
\]

Thời gian kỳ vọng thấp không bảo đảm mọi lần chạy đều hoàn tất nhanh.

## 11. Monte Carlo và Las Vegas

Hai họ thuật toán ngẫu nhiên được phân biệt theo cách xử lý tính đúng đắn và thời gian.

### 11.1. Thuật toán Monte Carlo

Thuật toán Monte Carlo có thời gian chạy được chặn theo thiết kế hoặc theo giới hạn đã đặt, nhưng có thể trả lời sai với xác suất nhỏ.

Một bảo đảm điển hình:

\[
\Pr(A(x;R)\text{ đúng})\ge1-\delta.
\]

Trong bài toán ước lượng, ta thường yêu cầu:

\[
\Pr(|\hat\theta-\theta|\le\epsilon)\ge1-\delta.
\]

Monte Carlo phù hợp khi chấp nhận xác suất lỗi nhỏ và muốn giới hạn chi phí chạy.

### 11.2. Thuật toán Las Vegas

Thuật toán Las Vegas luôn trả kết quả đúng, nhưng thời gian chạy là biến ngẫu nhiên. Ta thường phân tích thời gian kỳ vọng:

\[
E[T(n)].
\]

Ví dụ, một thuật toán có thể chọn pivot ngẫu nhiên nhưng vẫn phân hoạch và sắp xếp đúng; ngẫu nhiên chỉ ảnh hưởng số bước.

### 11.3. Bảng so sánh

| Đặc điểm | Monte Carlo | Las Vegas |
|---|---|---|
| Kết quả | Có thể sai với xác suất nhỏ | Luôn đúng |
| Thời gian | Thường có giới hạn đã định | Ngẫu nhiên, thường xét kỳ vọng |
| Đại lượng cần nêu | Xác suất thất bại | Phân phối hoặc kỳ vọng thời gian |
| Cách giảm rủi ro | Lặp lại/khuếch đại xác suất đúng | Phân tích và giới hạn thời gian chạy |

Không nên gọi một thuật toán là Monte Carlo chỉ vì nó dùng số ngẫu nhiên; tiêu chí là liệu nó có thể trả lời sai hay không.

## 12. Khuếch đại xác suất đúng bằng lặp lại

Giả sử một thuật toán Monte Carlo độc lập mỗi lần chạy có xác suất sai không quá `q`, với `q<1/2`. Ta chạy thuật toán `r` lần trên cùng đầu vào và lấy đa số phiếu.

Nếu các lần chạy độc lập và mỗi lần có xác suất đúng ít nhất `1-q`, Hoeffding cho xác suất đa số sai giảm theo hàm mũ:

\[
\boxed{\Pr(\text{majority sai})
\le\exp\left(-2r(\tfrac12-q)^2\right).}
\]

Muốn xác suất thất bại không quá `δ`, chọn:

\[
\boxed{r\ge\frac{\ln(1/\delta)}{2(1/2-q)^2}.}
\]

Vì vậy, khi `q` là hằng số nhỏ hơn `1/2`, chỉ cần `O(log(1/δ))` lần chạy để giảm xác suất sai xuống `δ`.

### 12.1. Điều kiện độc lập rất quan trọng

Lặp lại cùng một chương trình với cùng seed, cùng trạng thái hoặc cùng lỗi hệ thống không tạo ra các lần thử độc lập. Nếu các lần chạy tương quan mạnh, đa số phiếu không nhất thiết khuếch đại xác suất đúng theo công thức trên.

Hãy dùng các luồng ngẫu nhiên độc lập hoặc một cơ chế seed được thiết kế đúng. Nếu lỗi đến từ dữ liệu đầu vào sai hoặc một bug xác định, chạy lại nhiều lần thường không sửa được.

### 12.2. Thuật toán có lỗi một phía

Một số thuật toán chỉ có thể mắc một loại lỗi, ví dụ:

- Có thể trả lời YES sai nhưng nếu trả lời NO thì chắc chắn đúng.
- Có thể bỏ sót một chứng cứ, nhưng không thể tạo chứng cứ giả.

Khi đó, quy tắc kết hợp phải phù hợp với phía lỗi. Chẳng hạn, nếu mỗi lần có thể tạo YES giả nhưng NO luôn đúng, lấy OR qua nhiều lần có thể làm xác suất YES giả tăng; lấy AND hoặc một quy tắc xác minh khác có thể phù hợp hơn tùy đặc tả. Không áp dụng majority hoặc OR/AND mà chưa xác định loại lỗi.

## 13. Khuếch đại độ chính xác của bộ ước lượng

Với một bộ ước lượng, ta có thể chạy nhiều bản độc lập rồi kết hợp kết quả. Lấy trung bình có thể giảm phương sai nếu các lần chạy độc lập và có phương sai hữu hạn:

\[
Var\left(\frac1r\sum_{j=1}^{r}\hat\theta_j\right)
=\frac{Var(\hat\theta)}r.
\]

Độ lệch chuẩn giảm theo `1/√r`. Tuy nhiên, lấy trung bình không tự động loại bỏ độ chệch.

Một lựa chọn bền vững hơn với outlier là median-of-means:

1. Chia các mẫu thành `r` nhóm độc lập.
2. Tính trung bình trong từng nhóm.
3. Lấy trung vị của các trung bình nhóm.

Với điều kiện phương sai hữu hạn và kích thước nhóm đủ lớn, phương pháp này có thể tạo cận xác suất mạnh mà không cần giả định dữ liệu bị chặn. Số nhóm thường được chọn theo `O(log(1/δ))`; kích thước mỗi nhóm phụ thuộc phương sai và dung sai mong muốn. Không nên dùng công thức Hoeffding cho dữ liệu không bị chặn nếu chưa có giả định bổ sung.

## 14. Nhiều ước lượng và xác suất thất bại toàn cục

Một chương trình có thể ước lượng nhiều đại lượng hoặc chạy nhiều phép kiểm tra. Nếu mỗi phép có xác suất thất bại tối đa `δ`, không thể kết luận xác suất tất cả đều đúng vẫn là `1-δ`.

Giả sử có `k` sự kiện thất bại `E₁,…,Eₖ`. Theo bất đẳng thức hợp (*union bound*):

\[
\boxed{\Pr\left(\bigcup_{i=1}^{k}E_i\right)
\le\sum_{i=1}^{k}\Pr(E_i).}
\]

Nếu mỗi phép có xác suất thất bại không quá `δ_i`, xác suất có ít nhất một lỗi không quá `Σδ_i`. Một cách phân bổ đơn giản là chọn:

\[
\delta_i=\frac{\delta}{k}.
\]

Khi đó xác suất tất cả `k` phép đều đạt bảo đảm ít nhất `1-δ`. Đây là cách bảo thủ và không cần giả định các sự kiện độc lập.

Nếu số phép kiểm tra rất lớn, việc chia `δ` có thể làm tăng số mẫu cho mỗi phép. Có thể cần thiết kế phương pháp kiểm soát lỗi đồng thời hiệu quả hơn, nhưng phải nêu rõ bảo đảm đang được kiểm soát là lỗi từng phép hay lỗi toàn cục.

## 15. Lấy mẫu có hoàn lại và không hoàn lại

Trong lấy mẫu có hoàn lại (*with replacement*), mỗi lần lấy mẫu độc lập theo cùng một phân phối nếu bộ sinh mẫu được thiết kế đúng. Đây là giả định thuận tiện cho các cận Hoeffding/Chernoff cơ bản.

Trong lấy mẫu không hoàn lại (*without replacement*), một phần tử đã chọn không được chọn lại. Các lần lấy mẫu phụ thuộc nhau, nên không thể tự động dùng công thức dành cho mẫu độc lập.

Với quần thể hữu hạn và lấy mẫu ngẫu nhiên không hoàn lại, có các bất đẳng thức tập trung riêng; trong nhiều trường hợp, lấy mẫu không hoàn lại còn giảm phương sai so với lấy mẫu có hoàn lại. Nhưng phải dùng cận đúng với thiết kế lấy mẫu và kích thước quần thể.

### 15.1. Ví dụ kiểm tra lô hữu hạn

Một lô có `N` sản phẩm, trong đó cần ước lượng tỷ lệ lỗi. Nếu chọn một sản phẩm rồi không đưa lại vào lô, các lượt lấy mẫu sau có phân phối thay đổi theo những gì đã quan sát. Nếu dùng công thức Bernoulli độc lập mà không xét thiết kế, cận xác suất có thể không còn hợp lệ.

Khi lô nhỏ và tỷ lệ lấy mẫu lớn, việc lấy mẫu không hoàn lại có thể tiết kiệm số mẫu. Khi lô rất lớn so với `m`, mô hình độc lập có thể là xấp xỉ hữu ích, nhưng báo cáo cần nói rõ đó là xấp xỉ hay bảo đảm chính xác.

## 16. Lấy mẫu không đều và sai lệch chọn mẫu

Một bộ ước lượng có thể có công thức đúng nhưng dữ liệu mẫu bị chọn sai. Nếu mẫu không đại diện cho quần thể, kết quả có thể bị lệch.

Ví dụ, muốn ước lượng tỷ lệ lỗi của người dùng trên toàn hệ thống nhưng chỉ lấy mẫu các yêu cầu ở một khu vực có mạng ổn định. Mẫu có thể bỏ qua nhóm người dùng gặp lỗi mạng nhiều hơn.

Các nguyên tắc:

- Xác định rõ quần thể mục tiêu và đơn vị lấy mẫu.
- Chọn cơ chế lấy mẫu phù hợp với câu hỏi.
- Ghi xác suất được chọn của mỗi đơn vị nếu chúng không đồng đều.
- Dùng trọng số thích hợp khi cần ước lượng tổng thể từ xác suất chọn khác nhau.
- Theo dõi nonresponse và dữ liệu bị thiếu.
- Phân tầng khi các nhóm có đặc điểm khác nhau và cần bảo đảm mỗi nhóm được đại diện.

Tăng số mẫu không tự sửa được sai lệch chọn mẫu. Một triệu quan sát từ một nhóm không đại diện vẫn có thể ước lượng sai quần thể mục tiêu.

## 17. Dừng lấy mẫu khi đã đủ chính xác

Một chiến lược phổ biến là lấy mẫu từng đợt và dừng khi khoảng tin cậy đủ hẹp. Tuy nhiên, nếu ta liên tục nhìn kết quả và dừng ngay khi khoảng tin cậy thông thường đạt ngưỡng, bảo đảm xác suất của khoảng tin cậy cố định có thể không còn đúng do việc nhìn lặp lại dữ liệu.

Với cỡ mẫu cố định được xác định trước, khoảng Hoeffding ở trên có bảo đảm trực tiếp. Với quy trình dừng thích nghi, cần dùng phương pháp tuần tự được thiết kế cho việc nhìn dữ liệu nhiều lần, chẳng hạn confidence sequence hoặc cận thời gian-uniform.

Một quy trình đơn giản và an toàn là:

1. Chọn trước số mẫu `m` từ `ε` và `δ`.
2. Lấy đúng `m` mẫu theo thiết kế.
3. Tính ước lượng và khoảng tin cậy.
4. Báo kết quả cùng các giả định.

Nếu cần dừng sớm để tiết kiệm chi phí, phải dùng một bảo đảm được chứng minh cho quy trình tuần tự, không chỉ lặp lại khoảng tin cậy cố định sau mỗi mẫu.

## 18. Đánh đổi giữa độ chính xác, độ tin cậy và chi phí

Từ cận Hoeffding:

\[
m\ge\frac{\ln(2/\delta)}{2\epsilon^2}.
\]

Ta thấy:

- Giảm `ε` một nửa làm số mẫu tăng khoảng bốn lần.
- Giảm `δ` theo cấp số nhân chỉ làm số mẫu tăng tuyến tính theo `ln(1/δ)`.
- Muốn độ chính xác cao và xác suất thất bại cực nhỏ thường cần nhiều mẫu hơn.

Nếu mỗi mẫu có chi phí `c`, chi phí lấy mẫu xấp xỉ:

\[
C(m)=mc+C_{setup}+C_{aggregate}(m).
\]

Khi `c` không đổi và chi phí tổng hợp là tuyến tính, chi phí lấy mẫu có cùng bậc với `m`. Nếu truy vấn mẫu đắt hoặc bị giới hạn tốc độ, chi phí thực tế có thể chi phối toàn bộ thuật toán.

Không nên tăng số mẫu tùy tiện. Hãy xác định mức `ε` có ý nghĩa với ứng dụng, mức `δ` cần thiết, rồi tính ngân sách mẫu và ngân sách thời gian.

## 19. Ví dụ end-to-end: ước lượng tỷ lệ lỗi của dịch vụ

Một nhóm vận hành muốn ước lượng tỷ lệ yêu cầu bị lỗi `p` trong một cửa sổ thời gian. Họ chọn ngẫu nhiên các yêu cầu, ghi `1` nếu lỗi và `0` nếu thành công.

Quy trình:

1. Xác định quần thể là tất cả yêu cầu trong cửa sổ thời gian đã chọn.
2. Chọn mẫu ngẫu nhiên phù hợp, tránh chỉ lấy mẫu các yêu cầu dễ truy cập.
3. Tính tỷ lệ mẫu `p̂`.
4. Nếu yêu cầu sai số cộng `ε=0.02` và độ tin cậy ít nhất `95%`, dùng cận Hoeffding để chọn `m≥4612` cho mô hình mẫu độc lập trong `[0,1]`.
5. Ghi số mẫu thực tế, số lỗi quan sát, `p̂`, khoảng tin cậy và cách lấy mẫu.
6. Tính tổng chi phí: số truy vấn, thời gian lấy mẫu, thời gian xử lý và thời gian tổng hợp.

Nếu nhóm muốn sai số tương đối `10%` đối với tỷ lệ lỗi rất nhỏ, Hoeffding cộng không trực tiếp bảo đảm yêu cầu đó. Có thể cần cận Chernoff với cận dưới cho `p`, một thiết kế lấy mẫu tuần tự phù hợp hoặc phương pháp ước lượng khác.

Nếu các yêu cầu được lấy theo cụm (chẳng hạn nhiều yêu cầu từ cùng một người dùng), chúng có thể tương quan. Khi đó giả định độc lập cần được kiểm tra hoặc mô hình hóa; chỉ tăng số lượng yêu cầu không nhất thiết tương đương tăng số quan sát độc lập.

## 20. Mã giả cho bộ ước lượng có bảo đảm

Ví dụ sau minh họa cách lập kế hoạch lấy mẫu cho biến trong `[0,1]`:

```text
HOEFFDING-ESTIMATE(sample_source, epsilon, delta):
    require 0 < epsilon
    require 0 < delta < 1

    m = ceil(ln(2 / delta) / (2 * epsilon * epsilon))
    total = 0

    for i = 1 to m:
        x = sample_source.next()
        require 0 <= x <= 1
        total = total + x

    estimate = total / m
    radius = sqrt(ln(2 / delta) / (2 * m))
    interval = [max(0, estimate - radius),
                min(1, estimate + radius)]

    return estimate, interval, m
```

Giả định quan trọng không nằm hết trong mã:

- Mỗi mẫu phải độc lập và có cùng kỳ vọng `μ`.
- Mọi mẫu phải nằm trong `[0,1]`.
- Cơ chế lấy mẫu phải đại diện cho đại lượng cần ước lượng.
- Nếu mẫu lấy từ một luồng có phụ thuộc hoặc phân phối thay đổi theo thời gian, cận Hoeffding dạng này không tự động áp dụng.

## 21. Những lỗi thường gặp

- **Đồng nhất kỳ vọng với xác suất đúng:** kỳ vọng nhỏ hoặc không chệch không bảo đảm mỗi lần chạy gần giá trị đúng.
- **Không định nghĩa sự kiện thất bại:** phải nói rõ thất bại là trả lời sai, sai số vượt `ε` hay vi phạm một điều kiện khác.
- **Nhầm `δ` với độ chính xác:** `ε` là dung sai sai số; `δ` là xác suất thất bại tối đa.
- **Dùng Hoeffding mà không kiểm tra độc lập và giới hạn:** công thức cần mẫu độc lập và biến bị chặn trong các khoảng đã nêu.
- **Dùng Chernoff cho biến tùy ý:** cận Chernoff ở đây áp dụng cho tổng biến Bernoulli độc lập.
- **Dùng cận sai số cộng để khẳng định sai số tương đối:** khi `θ` nhỏ, hai bảo đảm khác nhau rất nhiều.
- **Thay `p` chưa biết vào công thức Chernoff như thể đã biết:** cần cận dưới hợp lệ hoặc thiết kế khác.
- **Bỏ qua chi phí mỗi mẫu:** số mẫu `m` không phải thời gian chạy nếu mỗi mẫu có chi phí khác nhau.
- **Tăng số mẫu để sửa bias:** nhiều mẫu giảm biến thiên ngẫu nhiên nhưng không tự sửa sai lệch chọn mẫu hay bộ ước lượng bị chệch.
- **Lặp lại các lần chạy phụ thuộc:** khuếch đại bằng majority cần các lần chạy độc lập theo giả định.
- **Chọn quy tắc kết hợp sai cho lỗi một phía:** OR, AND và majority có tác động khác nhau tùy hướng lỗi.
- **Chạy nhiều kiểm định nhưng quên lỗi toàn cục:** cần phân bổ ngân sách `δ` hoặc dùng phương pháp kiểm soát đồng thời.
- **Dừng sớm rồi vẫn dùng khoảng tin cậy cố định:** việc nhìn dữ liệu lặp lại có thể phá bảo đảm; cần phương pháp tuần tự phù hợp.
- **Báo số mẫu mà không báo cách lấy mẫu:** người đọc không thể đánh giá tính đại diện hoặc giả định độc lập.

## 22. Quy trình phân tích xác suất đúng và chi phí lấy mẫu

Khi đánh giá một thuật toán ngẫu nhiên hoặc bộ ước lượng, hãy làm theo:

1. Xác định đại lượng đúng `θ` hoặc điều kiện đúng/sai của bài toán.
2. Nêu nguồn ngẫu nhiên: bit thuật toán, mẫu dữ liệu hay phân phối đầu vào.
3. Định nghĩa biến ngẫu nhiên và bộ ước lượng.
4. Tính kỳ vọng, độ chệch và phương sai nếu có thể.
5. Chọn thước đo sai số cộng hoặc nhân; kiểm tra trường hợp `θ` gần `0`.
6. Phát biểu sự kiện thành công với `ε` và xác suất thất bại `δ`.
7. Chọn bất đẳng thức phù hợp: Markov, Chebyshev, Hoeffding, Chernoff hoặc cận khác.
8. Kiểm tra giả định độc lập, giới hạn, phân phối và thiết kế lấy mẫu.
9. Giải bất đẳng thức để tìm số mẫu `m`.
10. Tính chi phí lấy mẫu, sinh ngẫu nhiên, xử lý và tổng hợp.
11. Nếu lặp lại để khuếch đại, kiểm tra tính độc lập và quy tắc kết hợp kết quả.
12. Nếu có nhiều ước lượng hoặc dừng thích nghi, kiểm soát xác suất thất bại toàn cục.
13. Báo rõ cận là worst-case theo đầu vào, trung bình theo phân phối hay xác suất trên nguồn ngẫu nhiên.
14. Ghi seed, nguồn dữ liệu, số mẫu, dung sai, mức tin cậy và môi trường thực nghiệm để tái lập.

## 23. Kết luận

Phân tích xác suất đúng cần mô tả rõ sự kiện thành công và nguồn ngẫu nhiên. Với bài toán ước lượng, kỳ vọng, độ chệch và phương sai cung cấp thông tin quan trọng nhưng chưa thay thế bảo đảm xác suất sai số vượt ngưỡng. Sai số cộng kiểm soát độ chênh tuyệt đối; sai số nhân kiểm soát độ chênh theo tỷ lệ và cần xử lý riêng khi giá trị đúng bằng hoặc gần `0`.

Với các mẫu độc lập trong `[0,1]`, Hoeffding cho số mẫu `m≥ln(2/δ)/(2ε²)` để sai số cộng không quá `ε` với xác suất ít nhất `1-δ`. Với tổng Bernoulli, Chernoff cung cấp cận sai số nhân và cho thấy việc ước lượng tỷ lệ hiếm có thể cần nhiều mẫu. Tổng chi phí còn bao gồm sinh mẫu, truy cập dữ liệu, xử lý và tổng hợp.

Monte Carlo đổi một xác suất thất bại nhỏ lấy thời gian được kiểm soát; Las Vegas luôn đúng nhưng có thời gian ngẫu nhiên. Lặp lại độc lập có thể khuếch đại xác suất đúng, còn nhiều phép ước lượng cần kiểm soát lỗi toàn cục. Một phân tích đáng tin cậy luôn nêu rõ giả định về độc lập, phân phối, thiết kế lấy mẫu, dung sai và ngân sách thời gian thay vì chỉ đưa ra một con số mẫu.
