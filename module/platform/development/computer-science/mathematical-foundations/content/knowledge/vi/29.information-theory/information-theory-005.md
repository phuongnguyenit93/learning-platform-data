# Độ phân kỳ KL và điều kiện để giá trị hữu hạn

Trong chương **Lý thuyết thông tin**, bài học này nghiên cứu độ phân kỳ Kullback–Leibler (KL), một đại lượng đo mức khác biệt giữa hai phân phối xác suất theo hướng lấy phân phối thứ nhất làm chuẩn và phân phối thứ hai làm mô hình so sánh. Công thức KL có dạng kỳ vọng của log tỷ số xác suất hoặc mật độ. Tuy nhiên, việc viết được công thức chưa bảo đảm giá trị hữu hạn: nếu mô hình gán xác suất bằng 0 cho một sự kiện mà phân phối thật có thể tạo ra, KL bằng vô hạn; ngay cả khi không có điểm xác suất 0 như vậy, tổng hoặc tích phân trên miền vô hạn vẫn có thể phân kỳ.

Bài học thuộc mô-đun `COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS`. Mô-đun xây nền tảng toán học cho khoa học máy tính qua logic, tập hợp, quan hệ, hàm, chứng minh, quy nạp và toán rời rạc; đồng thời rèn khả năng lập luận về tính đúng đắn, phân tích tăng trưởng thuật toán và mô hình hóa vấn đề bằng ký hiệu, cấu trúc toán học. Độ phân kỳ KL xuất hiện trong nén dữ liệu, suy luận Bayes, đánh giá mô hình xác suất, học máy và phân tích lượng thông tin mất đi khi thay một phân phối bằng một phân phối xấp xỉ.

Sau bài học, người học có thể:

- Định nghĩa độ phân kỳ KL cho phân phối rời rạc và liên tục.
- Giải thích vai trò của hướng `D(P‖Q)` và đơn vị nats hoặc bits.
- Phân biệt điều kiện tuyệt đối liên tục với điều kiện tích phân hữu hạn.
- Xác định trường hợp KL vô hạn do phân phối `Q` bỏ sót một sự kiện có xác suất dương dưới `P`.
- Giải thích vì sao trên miền đếm được vô hạn, điều kiện hỗ trợ vẫn chưa đủ để KL hữu hạn.
- Phát biểu điều kiện tích phân cần thiết và đủ để KL hữu hạn khi `P` tuyệt đối liên tục theo `Q`.
- Chứng minh tính không âm và điều kiện đạt giá trị 0.
- Tính KL trong các ví dụ Bernoulli, phân phối phân loại và phân phối liên tục thông dụng.
- Phân biệt KL với khoảng cách metric và với entropy chéo.
- Nhận diện lỗi số học khi xác suất rất nhỏ hoặc bằng 0 trong tính toán thực tế.

## 1. Độ phân kỳ KL đo điều gì?

Cho hai phân phối xác suất `P` và `Q` trên cùng một không gian kết quả. Ta muốn đánh giá mức độ bất ngờ trung bình khi dữ liệu thực sự được sinh theo `P` nhưng ta mô tả hoặc mã hóa chúng bằng mô hình `Q`.

Độ phân kỳ Kullback–Leibler được ký hiệu:

\[
D_{KL}(P\|Q).
\]

Có thể hiểu `P` là phân phối nguồn hoặc phân phối tham chiếu, còn `Q` là phân phối xấp xỉ. KL đo chi phí trung bình tăng thêm khi dùng `Q` thay cho `P` trong biểu diễn thông tin dựa trên log xác suất.

Thứ tự hai phân phối rất quan trọng:

\[
D_{KL}(P\|Q)\ne D_{KL}(Q\|P)
\]

nói chung. Khi đổi vị trí, ta đang đặt câu hỏi khác: dữ liệu được sinh theo phân phối nào và mô hình nào được dùng để đánh giá chúng.

KL không phải khoảng cách hình học theo nghĩa thông thường. Nó không đối xứng và không thỏa bất đẳng thức tam giác. Tên gọi “độ phân kỳ” giúp tránh hiểu nhầm rằng nó là một metric.

## 2. Định nghĩa cho phân phối rời rạc

Giả sử `P` và `Q` là hai phân phối trên tập giá trị đếm được `\mathcal X`, với:

\[
p(x)=P(X=x),\qquad q(x)=Q(X=x).
\]

Độ phân kỳ KL theo logarit tự nhiên là:

\[
\boxed{
D_{KL}(P\|Q)=\sum_{x\in\mathcal X}
p(x)\log\frac{p(x)}{q(x)}.
}
\]

Các quy ước quan trọng:

- Nếu `p(x)=0`, số hạng tại `x` được quy ước bằng 0, kể cả khi `q(x)=0`.
- Nếu `p(x)>0` nhưng `q(x)=0`, độ phân kỳ là `+∞`.
- Nếu `p(x)>0` và `q(x)>0`, số hạng là `p(x)log(p(x)/q(x))`.

Logarit tự nhiên tạo đơn vị **nat**. Nếu dùng logarit cơ số 2, kết quả được tính bằng **bit**:

\[
D_{KL}^{(2)}(P\|Q)
=\sum_xp(x)\log_2\frac{p(x)}{q(x)}.
\]

Hai cách đo chỉ khác nhau bởi hệ số đổi cơ số:

\[
D_{KL}^{(2)}(P\|Q)
=\frac{D_{KL}^{(e)}(P\|Q)}{\ln2}.
\]

## 3. Định nghĩa tổng quát bằng độ đo

Định nghĩa bằng tổng hoặc mật độ là các trường hợp cụ thể của một định nghĩa tổng quát hơn. Với hai phân phối xác suất `P` và `Q`, nếu `P` tuyệt đối liên tục theo `Q`, ký hiệu `P≪Q`, tồn tại đạo hàm Radon–Nikodym:

\[
r=\frac{dP}{dQ}.
\]

Khi đó:

\[
\boxed{
D_{KL}(P\|Q)=\int \log\left(\frac{dP}{dQ}\right)dP
=\int r\log r\,dQ.
}
\]

Nếu `P` không tuyệt đối liên tục theo `Q`, ta định nghĩa:

\[
\boxed{D_{KL}(P\|Q)=+\infty.}
\]

Điều kiện `P≪Q` có nghĩa là mọi tập sự kiện có xác suất 0 dưới `Q` cũng phải có xác suất 0 dưới `P`:

\[
Q(A)=0\Longrightarrow P(A)=0.
\]

Nói cách khác, `Q` không được bỏ qua một vùng kết quả mà `P` vẫn gán xác suất dương. Đây là điều kiện hỗ trợ đầu tiên để KL có thể hữu hạn.

## 4. Định nghĩa cho biến liên tục

Giả sử `P` và `Q` có mật độ `p(x)` và `q(x)` theo cùng một độ đo nền, chẳng hạn độ đo Lebesgue trên `\mathbb R`. Khi đó:

\[
\boxed{
D_{KL}(P\|Q)=\int_{\mathbb R}
p(x)\log\frac{p(x)}{q(x)}\,dx.
}
\]

Ta dùng các quy ước tương tự:

- `p(x)=0` đóng góp 0.
- `p(x)>0` và `q(x)=0` trên một tập có xác suất dương theo `P` làm KL bằng vô hạn.
- Chỉ tích phân trên miền mà `p(x)>0` mới có đóng góp trực tiếp.

Nếu `P` và `Q` không có mật độ theo cùng một độ đo nền, không nên cố áp dụng công thức mật độ một cách máy móc. Khi đó cần dùng định nghĩa bằng độ đo hoặc một độ đo chi phối chung thích hợp.

Đối với hai phân phối liên tục, xác suất tại một điểm riêng lẻ thường bằng 0. Vì vậy, việc `q(x)=0` tại một điểm đơn lẻ chưa tự động làm KL vô hạn; điều quan trọng là `Q` có bỏ qua một tập mà `P` gán xác suất dương hay không.

## 5. Điều kiện thứ nhất: hỗ trợ của `P` phải nằm trong hỗ trợ xác suất của `Q`

Với phân phối rời rạc, điều kiện cần để KL hữu hạn là:

\[
\boxed{p(x)>0\Longrightarrow q(x)>0.}
\]

Nếu tồn tại `x₀` sao cho `p(x₀)>0` nhưng `q(x₀)=0`, thì:

\[
p(x_0)\log\frac{p(x_0)}{q(x_0)}=+\infty,
\]

nên:

\[
D_{KL}(P\|Q)=+\infty.
\]

Trong ngôn ngữ tập hợp, hỗ trợ xác suất của `P` phải nằm trong hỗ trợ xác suất của `Q`:

\[
\operatorname{supp}_{P}\subseteq\operatorname{supp}_{Q}.
\]

Với phân phối tổng quát, điều kiện tương ứng là `P≪Q`.

### Ví dụ: mô hình gán xác suất bằng 0

Giả sử:

\[
P(A)=0.2,\qquad P(B)=0.8,
\]

nhưng mô hình `Q` cho:

\[
Q(A)=0,\qquad Q(B)=1.
\]

Sự kiện `A` có thể xảy ra theo `P`, nhưng mô hình `Q` coi nó là bất khả thi. Vì vậy:

\[
D_{KL}(P\|Q)=+\infty.
\]

Đây không chỉ là sai số xấp xỉ lớn; mô hình `Q` không thể mã hóa sự kiện `A` bằng một độ dài hữu hạn theo mã lý tưởng dựa trên `Q`.

## 6. Điều kiện thứ hai: tổng hoặc tích phân phải hội tụ

Điều kiện `P≪Q` là cần thiết nhưng chưa đủ để KL hữu hạn trên không gian vô hạn.

Với một tập giá trị hữu hạn, nếu `q(x)>0` tại mọi giá trị có `p(x)>0`, thì tổng KL gồm hữu hạn số hạng hữu hạn và do đó hữu hạn.

Nhưng với không gian đếm được vô hạn, có thể có:

\[
p(x)>0\Longrightarrow q(x)>0
\]

cho mọi `x`, trong khi tổng:

\[
\sum_xp(x)\log\frac{p(x)}{q(x)}
\]

vẫn phân kỳ đến `+∞`.

Tương tự, với biến liên tục, việc `q(x)>0` gần như chắc chắn dưới `P` không bảo đảm tích phân log tỷ số có giá trị hữu hạn. Tỷ số `p(x)/q(x)` có thể tăng quá nhanh ở phần đuôi hoặc trên các vùng có xác suất rất nhỏ.

Vì vậy, để KL hữu hạn cần kiểm tra hai tầng:

1. `P` không đặt khối xác suất lên vùng mà `Q` gán xác suất 0.
2. Log tỷ số mật độ có kỳ vọng hữu hạn theo `P`.

## 7. Điều kiện tích phân cần và đủ để KL hữu hạn

Giả sử `P≪Q` và đặt `r=dP/dQ`. Hàm `r log r` có thể âm khi `0<r<1`, nhưng phần âm của nó luôn bị chặn về mặt tích phân.

Thật vậy, với `0≤r≤1`, hàm `-r\log r` đạt giá trị lớn nhất `1/e` tại `r=1/e`. Vì `Q` là phân phối xác suất:

\[
\int_{r<1}-r\log r\,dQ\le\frac1e.
\]

Do đó phần âm không thể làm tích phân KL phân kỳ xuống `−∞`. KL chỉ có thể không hữu hạn vì phần dương của tích phân tăng vô hạn.

Định nghĩa:

\[
\log^+(t)=\max(\log t,0).
\]

Khi `P≪Q`, điều kiện cần và đủ để KL hữu hạn là:

\[
\boxed{
\int \log^+\left(\frac{dP}{dQ}\right)dP<\infty.
}
\]

Viết theo đạo hàm Radon–Nikodym:

\[
\boxed{
D_{KL}(P\|Q)<\infty
\iff
P\ll Q\ \text{và}\ 
\int r\log^+r\,dQ<\infty.
}
\]

Với hai mật độ `p,q` theo Lebesgue, điều kiện này trở thành:

\[
\boxed{
\int_{\{x:p(x)>q(x)\}}
p(x)\log\frac{p(x)}{q(x)}\,dx<\infty,
}
\]

cùng với điều kiện `q(x)>0` gần như khắp nơi theo `P`.

Đây là mô tả chính xác cho trường hợp tổng quát. Trong các mô hình hữu hạn chiều quen thuộc, ta thường kiểm tra điều kiện này thông qua miền hỗ trợ, tốc độ giảm ở phần đuôi và các moment liên quan.

## 8. Ví dụ: hỗ trợ đầy đủ nhưng KL vẫn vô hạn

Xét không gian đếm được `\{1,2,3,\ldots\}`. Đặt:

\[
p_n=c\frac1{n^2},
\]

trong đó `c` là hằng số chuẩn hóa để tổng xác suất bằng 1. Chọn phân phối `Q`:

\[
q_n=Z^{-1}\frac{e^{-n}}{n^2},
\]

với `Z=\sum_{n\ge1}e^{-n}/n²` là hằng số chuẩn hóa hữu hạn và dương.

Ta có `p_n>0` và `q_n>0` với mọi `n`, nên `P≪Q`. Tuy nhiên:

\[
\log\frac{p_n}{q_n}
=n+\log(cZ).
\]

Do đó:

\[
\begin{aligned}
D_{KL}(P\|Q)
&=\sum_{n\ge1}c\frac1{n^2}
\left(n+\log(cZ)\right).
\end{aligned}
\]

Thành phần chính chứa:

\[
c\sum_{n\ge1}\frac1n,
\]

là chuỗi điều hòa phân kỳ. Vì thế:

\[
\boxed{D_{KL}(P\|Q)=+\infty.}
\]

Ví dụ này chứng minh rằng hai phân phối có cùng hỗ trợ đếm được vẫn có thể có độ phân kỳ KL vô hạn. `Q` gán xác suất dương cho mọi kết quả, nhưng gán xác suất quá nhỏ cho các giá trị lớn so với `P`.

## 9. Tính không âm: bất đẳng thức Gibbs

Một tính chất cơ bản của KL là:

\[
\boxed{D_{KL}(P\|Q)\ge0.}
\]

Đẳng thức xảy ra khi và chỉ khi `P=Q` (theo nghĩa hai phân phối bằng nhau).

Với phân phối rời rạc, giả sử trước hết các xác suất cần thiết đều dương. Dùng bất đẳng thức:

\[
\log t\le t-1,\qquad t>0.
\]

Thay `t=q(x)/p(x)`:

\[
-\log\frac{q(x)}{p(x)}
\ge1-\frac{q(x)}{p(x)}.
\]

Nhân với `p(x)` rồi cộng theo `x`:

\[
\begin{aligned}
D_{KL}(P\|Q)
&=\sum_xp(x)\log\frac{p(x)}{q(x)}\\
&\ge\sum_xp(x)\left(1-\frac{q(x)}{p(x)}\right)\\
&=\sum_xp(x)-\sum_xq(x)\\
&=1-1=0.
\end{aligned}
\]

Trường hợp có số hạng `q(x)=0<p(x)` cho KL vô hạn nên bất đẳng thức vẫn đúng. Điều kiện đạt dấu bằng trong `log t≤t−1` yêu cầu `t=1` tại mọi điểm có `p(x)>0`; kết hợp tổng xác suất bằng 1 cho `P=Q`.

Kết quả tổng quát cho không gian đo được cũng theo bất đẳng thức Jensen hoặc bất đẳng thức Gibbs.

## 10. Ví dụ: KL giữa hai phân phối Bernoulli

Cho:

\[
P=Bernoulli(p),\qquad Q=Bernoulli(q),
\]

với `0≤p,q≤1`. Khi `0<p,q<1`:

\[
\boxed{
D_{KL}(P\|Q)
=p\log\frac pq
+(1-p)\log\frac{1-p}{1-q}.
}
\]

### Ví dụ số

Lấy `p=0.5`, `q=0.25`. Theo logarit tự nhiên:

\[
\begin{aligned}
D_{KL}(P\|Q)
&=0.5\log\frac{0.5}{0.25}
+0.5\log\frac{0.5}{0.75}\\
&=0.5\log2+0.5\log\frac23\\
&=0.5\log\frac43\\
&\approx0.14384\text{ nat}.
\end{aligned}
\]

Nếu dùng logarit cơ số 2, kết quả xấp xỉ `0.20752 bit`.

### Các trường hợp biên

- Nếu `p>0` và `q=0`, thì `D_{KL}=+∞`.
- Nếu `p<1` và `q=1`, thì `D_{KL}=+∞` vì `P` gán xác suất dương cho kết quả 0 nhưng `Q` gán xác suất 0 cho kết quả đó.
- Nếu `p=0` và `0≤q<1`, KL bằng `−log(1−q)`; khi `q=1`, KL vô hạn.
- Nếu `p=1` và `q>0`, KL bằng `−log q`; nếu `q=0`, KL vô hạn.
- Nếu `p=q`, KL bằng 0.

Vì Bernoulli có không gian hữu hạn, khi không xảy ra trường hợp hỗ trợ bị bỏ sót, KL luôn hữu hạn.

## 11. Phân phối phân loại trên tập hữu hạn

Cho hai phân phối phân loại trên `K` lớp:

\[
P=(p_1,\ldots,p_K),\qquad
Q=(q_1,\ldots,q_K).
\]

Khi `q_i>0` với mọi `i` có `p_i>0`:

\[
\boxed{
D_{KL}(P\|Q)=\sum_{i:p_i>0}
p_i\log\frac{p_i}{q_i}.
}
\]

Vì số lớp hữu hạn, điều kiện hỗ trợ là đủ để giá trị hữu hạn. Nếu mô hình phân loại gán xác suất 0 cho một lớp có thể xuất hiện theo dữ liệu thật, KL vô hạn.

Trong học máy, điều này giải thích vì sao thường dùng softmax với xác suất dương về mặt toán học (trước khi làm tròn số) hoặc làm trơn phân phối mục tiêu. Tuy nhiên, việc làm trơn cần được xem là lựa chọn mô hình có chủ đích, không phải cách che giấu lỗi nhãn hoặc lỗi dữ liệu.

## 12. KL liên tục và sự khác nhau giữa điểm 0 với vùng có xác suất 0

Với mật độ liên tục, `p(x)` và `q(x)` là giá trị mật độ, không phải xác suất tại điểm. Vì vậy, việc `q(x₀)=0` tại một điểm `x₀` đơn lẻ thường không ảnh hưởng đến tích phân KL nếu điểm đó có xác suất 0 dưới `P`.

Điều đáng quan tâm là một tập `A` có:

\[
P(A)>0,\qquad Q(A)=0.
\]

Khi đó `P` không tuyệt đối liên tục theo `Q` và:

\[
D_{KL}(P\|Q)=+\infty.
\]

Ví dụ, nếu `P` có mật độ dương trên khoảng `(0,1)` nhưng `Q` chỉ hỗ trợ trên `(0,1/2)`, thì vùng `(1/2,1)` có xác suất dương dưới `P` nhưng bằng 0 dưới `Q`; KL vô hạn.

Ngược lại, nếu `q(x)>0` trên toàn miền mà `p(x)>0`, KL vẫn có thể vô hạn do log tỷ số không tích phân được, như trường hợp hai phân phối đuôi khác nhau.

## 13. Ví dụ: KL giữa hai phân phối chuẩn

Nếu `P` và `Q` là hai phân phối chuẩn một chiều với phương sai dương:

\[
P=N(\mu_P,\sigma_P^2),\qquad
Q=N(\mu_Q,\sigma_Q^2),
\]

thì cả hai mật độ đều dương trên toàn trục thực. Vì vậy điều kiện hỗ trợ được thỏa mãn. Độ phân kỳ KL là:

\[
\boxed{
D_{KL}(P\|Q)=\log\frac{\sigma_Q}{\sigma_P}
+\frac{\sigma_P^2+(\mu_P-\mu_Q)^2}
{2\sigma_Q^2}-\frac12.
}
\]

Giá trị hữu hạn với mọi `σ_P>0` và `σ_Q>0`.

Trong không gian `d` chiều, nếu cả hai ma trận hiệp phương sai `Σ_P` và `Σ_Q` đều xác định dương, công thức là:

\[
\boxed{
\begin{aligned}
D_{KL}(P\|Q)=\frac12\bigl(&\operatorname{tr}(\Sigma_Q^{-1}\Sigma_P)
+(\mu_Q-\mu_P)^T\Sigma_Q^{-1}(\mu_Q-\mu_P)\\
&-d+\log\frac{\det\Sigma_Q}{\det\Sigma_P}\bigr).
\end{aligned}
}
\]

Điều kiện xác định dương bảo đảm hai phân phối có mật độ dương trên cùng không gian `\mathbb R^d`. Nếu một phân phối suy biến trên một mặt phẳng hoặc không gian con còn phân phối kia có mật độ đầy đủ trên `\mathbb R^d`, cần xét tuyệt đối liên tục theo độ đo; không thể áp dụng công thức nghịch đảo ma trận ở trên.

## 14. KL, entropy và entropy chéo

Với phân phối rời rạc trên tập hữu hạn, entropy của `P` là:

\[
H(P)=-\sum_xp(x)\log p(x).
\]

Entropy chéo của `P` đối với `Q` là:

\[
H(P,Q)=-\sum_xp(x)\log q(x).
\]

Khi các đại lượng có nghĩa hữu hạn và hỗ trợ phù hợp:

\[
\boxed{D_{KL}(P\|Q)=H(P,Q)-H(P).}
\]

Entropy `H(P)` là độ bất định trung bình vốn có của nguồn `P`. Entropy chéo `H(P,Q)` là độ dài mã trung bình khi dữ liệu theo `P` được mã hóa bằng mã tối ưu theo `Q`. Hiệu của chúng là phần chi phí tăng thêm do dùng `Q` thay cho `P`.

Nếu `Q` gán xác suất 0 cho sự kiện có xác suất dương theo `P`, entropy chéo và KL là vô hạn. Trên không gian vô hạn, cần cẩn trọng với các tổng không hội tụ; không nên tách hai biểu thức vô hạn rồi trừ theo đại số thông thường.

## 15. KL có hướng và không phải metric

KL có tính bất đối xứng. Ví dụ với hai phân phối Bernoulli ở phần trước:

\[
D_{KL}(Bern(0.5)\|Bern(0.25))
\]

khác với:

\[
D_{KL}(Bern(0.25)\|Bern(0.5)).
\]

Hướng `P‖Q` xem các sự kiện theo phân phối `P` là những sự kiện cần mô tả; mô hình `Q` bị phạt mạnh nếu gán xác suất quá nhỏ cho các sự kiện phổ biến dưới `P`.

Vì KL không đối xứng và không thỏa bất đẳng thức tam giác, không thể dùng trực tiếp như khoảng cách metric trong mọi thuật toán hình học. Một số đại lượng đối xứng được xây dựng từ KL, chẳng hạn phân kỳ Jensen–Shannon:

\[
JS(P,Q)=\frac12D_{KL}(P\|M)
+\frac12D_{KL}(Q\|M),\qquad M=\frac12(P+Q).
\]

Jensen–Shannon có tính đối xứng và luôn hữu hạn khi dùng hỗn hợp `M` này; căn bậc hai của nó là một metric trên không gian phân phối trong thiết lập chuẩn.

## 16. Quy tắc chuỗi và phân rã KL

Với hai phân phối chung trên cặp biến `(X,Y)`, nếu các điều kiện phân rã phù hợp được thỏa mãn:

\[
\boxed{
D_{KL}(P_{XY}\|Q_{XY})
=D_{KL}(P_X\|Q_X)
+\mathbb E_{X\sim P_X}
\left[D_{KL}(P_{Y|X}\|Q_{Y|X})\right].
}
\]

Đẳng thức này gọi là quy tắc chuỗi (*chain rule*) của KL. Nó tách khác biệt giữa hai phân phối chung thành:

- Khác biệt giữa phân phối biên của `X`.
- Khác biệt trung bình giữa các phân phối có điều kiện của `Y` khi biết `X`, lấy kỳ vọng theo `P_X`.

Nếu một trong các phần là vô hạn, đẳng thức được hiểu trong số thực mở rộng với điều kiện không phát sinh biểu thức không xác định. Trong các mô hình hữu hạn và có hỗ trợ phù hợp, công thức được dùng trực tiếp.

## 17. Bất đẳng thức xử lý dữ liệu

Nếu `T` là một phép biến đổi đo được áp dụng cho dữ liệu, thì:

\[
\boxed{
D_{KL}(P_X\|Q_X)
\ge D_{KL}(P_{T(X)}\|Q_{T(X)}).
}
\]

Đây là **bất đẳng thức xử lý dữ liệu** (*data processing inequality*). Một phép biến đổi không thể làm tăng khả năng phân biệt hai phân phối nếu ta chỉ quan sát kết quả đã biến đổi.

Ví dụ, nếu ta gộp nhiều nhãn chi tiết thành một nhãn tổng quát, một phần khác biệt giữa `P` và `Q` có thể bị mất. KL sau khi gộp không lớn hơn KL trước khi gộp.

Điều này có ý nghĩa trong nén dữ liệu, trích xuất đặc trưng và pipeline học máy: bước biến đổi có thể loại bỏ thông tin phân biệt giữa phân phối nguồn và mô hình.

## 18. KL trong học máy và tối ưu hóa

### Đánh giá mô hình xác suất

Nếu dữ liệu thực được mô tả bởi `P` và mô hình dự đoán là `Q_θ`, giảm `D_KL(P‖Q_θ)` tương đương giảm entropy chéo khi entropy của `P` cố định và hữu hạn.

Trong phân loại, nhãn thật có thể được mô tả bằng phân phối mục tiêu `P`, còn đầu ra softmax của mô hình là `Q_θ`. Cross-entropy loss thường tương ứng với entropy chéo giữa hai phân phối.

### Xấp xỉ phân phối

Trong suy luận biến phân, ta thường tìm một phân phối xấp xỉ `Q_θ` để gần một phân phối đích `P` theo một hướng KL đã chọn. Hướng KL ảnh hưởng đến nghiệm tối ưu và cách mô hình xử lý các vùng xác suất nhỏ.

### Vì sao cần điều kiện hữu hạn?

Nếu `Q_θ` gán xác suất 0 cho vùng mà `P` có thể tạo dữ liệu, hàm mục tiêu KL trở thành vô hạn. Nếu mật độ của `Q_θ` quá nhỏ ở một vùng có xác suất đáng kể theo `P`, hàm mục tiêu có thể rất lớn hoặc vô hạn do đuôi.

Trong thực tế, cần dùng tham số hóa và kỹ thuật số học bảo đảm log xác suất ổn định, đồng thời kiểm tra mô hình có bao phủ các trường hợp có thể xảy ra.

## 19. Tính KL ổn định trong thực tế

Tính KL trực tiếp có thể gặp vấn đề số học khi xác suất rất nhỏ hoặc bị làm tròn thành 0.

### Không tính `log(0)` theo cách thông thường

Nếu `p>0` và `q=0`, kết quả toán học là vô hạn. Trong chương trình, cần xử lý trường hợp này rõ ràng thay vì để phép tính tạo `NaN` hoặc một giá trị giả.

Nếu `p=0`, số hạng được bỏ qua theo quy ước `0 log(0/q)=0`.

### Dùng log-probability

Nếu mô hình đã cung cấp `log p` và `log q`, có thể tính số hạng bằng:

\[
p(x)(\log p(x)-\log q(x)),
\]

tránh chia hai xác suất rất nhỏ trước khi lấy log.

### Log-sum-exp

Khi cần tính log của tổng các số mũ, dùng kỹ thuật log-sum-exp để giảm tràn số và hụt số:

\[
\log\sum_i e^{a_i}
=m+\log\sum_i e^{a_i-m},
\qquad m=\max_i a_i.
\]

### Làm trơn xác suất

Trong phân phối rời rạc, làm trơn có thể tránh xác suất bằng 0 do mẫu hữu hạn. Ví dụ, cộng một lượng giả định nhỏ vào số đếm trước khi chuẩn hóa. Nhưng cách làm này thay đổi mô hình `Q`; cần ghi rõ quy tắc và tham số làm trơn.

Không nên âm thầm thay mọi xác suất 0 bằng một epsilon tùy ý rồi báo kết quả như KL chính xác. Cần phân biệt KL của mô hình gốc với KL của mô hình đã làm trơn.

## 20. Quy trình kiểm tra KL có hữu hạn hay không

Khi được yêu cầu tính hoặc chứng minh `D_KL(P‖Q)` hữu hạn, hãy thực hiện theo thứ tự:

1. **Xác định không gian kết quả:** hữu hạn, đếm được vô hạn hay liên tục.
2. **Viết đúng định nghĩa:** tổng, tích phân mật độ hoặc định nghĩa bằng đạo hàm Radon–Nikodym.
3. **Kiểm tra hướng:** xác định `P` là phân phối nguồn và `Q` là phân phối so sánh; không hoán đổi chúng.
4. **Kiểm tra tuyệt đối liên tục:** tìm xem có tập `A` nào mà `P(A)>0` nhưng `Q(A)=0` không. Nếu có, KL vô hạn.
5. **Nếu không gian hữu hạn:** khi `q(x)>0` tại mọi điểm có `p(x)>0`, KL hữu hạn.
6. **Nếu không gian vô hạn:** kiểm tra tổng hoặc tích phân phần dương của log tỷ số.
7. **Xem xét đuôi:** so sánh tốc độ giảm của `P` và `Q`; `Q` có thể quá nhỏ ở các giá trị hiếm nhưng vẫn quan trọng theo `P`.
8. **Tính giá trị:** dùng tổng/tích phân hoặc công thức đóng khi có thể.
9. **Kiểm tra tính chất:** KL phải không âm; bằng 0 khi và chỉ khi hai phân phối bằng nhau.
10. **Kiểm tra đơn vị và số học:** nêu cơ số log, xử lý xác suất 0 và tránh mất ổn định số.

Trước khi kết luận, hãy tự hỏi:

- Có sự kiện nào có xác suất dương dưới `P` nhưng bằng 0 dưới `Q` không?
- Không gian kết quả hữu hạn hay vô hạn?
- Nếu hỗ trợ phù hợp, tổng hoặc tích phân log tỷ số có hội tụ không?
- Phần âm của tích phân có bị nhầm là nguyên nhân gây phân kỳ không?
- Đã dùng đúng hướng `P‖Q` chưa?
- Kết quả có không âm và có đơn vị nhất quán không?

## 21. Những lỗi thường gặp

| Lỗi | Vì sao sai hoặc chưa đủ? | Cách khắc phục |
|---|---|---|
| Cho rằng KL luôn hữu hạn vì hai phân phối đều hợp lệ | `Q` có thể gán 0 cho sự kiện có xác suất dương theo `P` | Kiểm tra `P≪Q` trước |
| Cho rằng cùng hỗ trợ là đủ trên không gian vô hạn | Tổng hoặc tích phân log tỷ số vẫn có thể phân kỳ | Kiểm tra tính khả tích của phần dương |
| Nhầm `D(P‖Q)` với `D(Q‖P)` | KL bất đối xứng | Giữ đúng thứ tự nguồn và mô hình |
| Coi KL là khoảng cách metric | Không đối xứng và không thỏa bất đẳng thức tam giác | Dùng đúng thuật ngữ độ phân kỳ |
| Tính `0 log(0/q)` thành lỗi số học | Số hạng được quy ước bằng 0 | Bỏ qua các số hạng có `p=0` |
| Bỏ qua trường hợp `p>0,q=0` | Giá trị đúng là vô hạn | Kiểm tra hỗ trợ trước khi tính |
| Nhìn `q(x₀)=0` tại một điểm rồi kết luận KL vô hạn cho biến liên tục | Điểm đơn lẻ thường có xác suất 0 | Xét tập có xác suất dương, không chỉ giá trị mật độ tại một điểm |
| Tách entropy chéo trừ entropy khi cả hai đều vô hạn | Phép trừ `∞−∞` không xác định | Dùng định nghĩa KL trực tiếp hoặc điều kiện hội tụ |
| Làm trơn xác suất 0 mà không ghi nhận | Đã thay đổi phân phối `Q` | Nêu rõ mô hình và tham số làm trơn |
| Dùng kết quả âm do sai số số học | KL lý thuyết không âm | Dùng tính toán ổn định và kiểm tra sai số làm tròn |

## 22. Ghi nhớ

- `D_KL(P‖Q)` đo mức khác biệt có hướng giữa phân phối nguồn `P` và phân phối so sánh `Q`.
- Với phân phối rời rạc, `D_KL(P‖Q)=Σ_x p(x)log(p(x)/q(x))`; với mật độ liên tục, thay tổng bằng tích phân.
- Nếu tồn tại tập `A` sao cho `P(A)>0` nhưng `Q(A)=0`, thì KL bằng `+∞`.
- Điều kiện `P≪Q` là cần thiết nhưng chưa đủ để KL hữu hạn trên không gian vô hạn.
- Khi `P≪Q`, KL hữu hạn khi và chỉ khi phần dương `∫log⁺(dP/dQ)dP` hữu hạn.
- Trên tập hữu hạn, điều kiện hỗ trợ `p(x)>0⇒q(x)>0` bảo đảm KL hữu hạn.
- Trên không gian đếm được vô hạn hoặc liên tục, cần kiểm tra thêm tính hội tụ của tổng hoặc tích phân.
- `D_KL(P‖Q)≥0`, và bằng 0 khi `P=Q`.
- KL không đối xứng và không phải metric; đơn vị là nat với log tự nhiên hoặc bit với log cơ số 2.
- Khi tính toán, phải xử lý đúng xác suất 0, dùng log-probability và phân biệt mô hình gốc với mô hình đã làm trơn.
