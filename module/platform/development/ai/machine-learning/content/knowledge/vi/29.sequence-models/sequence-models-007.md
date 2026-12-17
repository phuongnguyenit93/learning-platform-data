# Baum-Welch và học tham số HMM

## Mục tiêu học tập

Trong chương **Mô hình chuỗi** của module **AI_MACHINE_LEARNING**, Hidden Markov Model (HMM) mô tả dữ liệu chuỗi bằng một trạng thái ẩn thay đổi theo thời gian và một quan sát được sinh ra từ trạng thái đó. Trong nhiều bài toán, ta quan sát chuỗi nhưng không biết trạng thái ẩn, cũng chưa biết các xác suất chuyển trạng thái và phát xạ. Thuật toán Baum-Welch dùng ý tưởng Expectation-Maximization (EM) để ước lượng các tham số này từ dữ liệu.

Sau bài học, bạn có thể:

1. Mô tả HMM bằng phân phối trạng thái ban đầu, ma trận chuyển trạng thái và mô hình phát xạ.
2. Phân biệt trạng thái ẩn, quan sát, tham số mô hình và đường đi trạng thái.
3. Giải thích vì sao likelihood của một chuỗi phải cộng trên mọi đường đi trạng thái có thể.
4. Tính forward probability và backward probability bằng quy hoạch động.
5. Tính posterior state probability và posterior transition probability bằng forward-backward.
6. Suy ra bước E và bước M của Baum-Welch cho HMM phát xạ rời rạc.
7. Hiểu vai trò của scaling, log-likelihood, điều kiện dừng và khởi tạo.
8. Nhận diện local optimum, label switching, zero probabilities và các giới hạn dữ liệu.
9. Mở rộng cập nhật tham số cho nhiều chuỗi độc lập và phát xạ Gaussian.
10. Huấn luyện, đánh giá HMM bằng NumPy và chọn mô hình bằng log-likelihood trên validation.

**Ý tưởng cốt lõi:** Baum-Welch không cần biết trước trạng thái ẩn của từng thời điểm. Ở bước E, thuật toán dùng forward-backward để tính xác suất hậu nghiệm của trạng thái và chuyển trạng thái. Ở bước M, các xác suất đó trở thành số đếm kỳ vọng để cập nhật phân phối ban đầu, ma trận chuyển và tham số phát xạ. Hai bước lặp lại cho đến khi mô hình hội tụ theo tiêu chí đã chọn.

## 1. Hidden Markov Model là gì?

### 1.1. Trạng thái ẩn và quan sát

Một HMM giả định dữ liệu được tạo bởi hai chuỗi:

- Chuỗi trạng thái ẩn $Z=(z_1,z_2,\ldots,z_T)$.
- Chuỗi quan sát $O=(o_1,o_2,\ldots,o_T)$.

Trạng thái ẩn không được quan sát trực tiếp. Ta chỉ thấy các quan sát và suy luận trạng thái nào có khả năng đã tạo ra chúng.

Ví dụ nhận dạng hoạt động:

- Trạng thái ẩn: đứng yên, đi bộ, chạy.
- Quan sát: gia tốc kế, con quay hồi chuyển hoặc các đặc trưng cảm biến theo từng cửa sổ thời gian.

Ví dụ nhận dạng tiếng nói:

- Trạng thái ẩn: đơn vị âm học hoặc trạng thái phát âm.
- Quan sát: vector đặc trưng âm thanh theo frame.

Ví dụ giám sát máy móc:

- Trạng thái ẩn: hoạt động bình thường, tải cao, lỗi.
- Quan sát: nhiệt độ, rung động và áp suất đo được.

HMM không nói rằng trạng thái ẩn là nguyên nhân vật lý duy nhất. Đây là một mô hình xác suất có cấu trúc, dùng để mô tả phụ thuộc theo thời gian.

### 1.2. Giả định Markov

HMM cổ điển thường dùng giả định Markov bậc một:

\[
P(z_t\mid z_{1:t-1})=P(z_t\mid z_{t-1}).
\]

Trạng thái hiện tại chỉ phụ thuộc trực tiếp vào trạng thái trước đó, theo mô hình.

Giả định này giúp biểu diễn chuỗi dài bằng một ma trận chuyển trạng thái nhỏ. Nó cũng là một đơn giản hóa: nếu dữ liệu có phụ thuộc dài hạn, HMM bậc một có thể không mô tả đầy đủ cấu trúc.

### 1.3. Giả định phát xạ

Quan sát tại thời điểm $t$ chỉ phụ thuộc trạng thái ẩn tại thời điểm đó:

\[
P(o_t\mid z_{1:t},o_{1:t-1})=P(o_t\mid z_t).
\]

Khi biết trạng thái $z_t$, HMM giả định quan sát $o_t$ độc lập có điều kiện với các trạng thái và quan sát khác.

Kết hợp hai giả định, joint probability của một đường đi trạng thái và chuỗi quan sát là:

\[
P(O,Z\mid\theta)
=
\pi_{z_1}b_{z_1}(o_1)
\prod_{t=2}^{T}
a_{z_{t-1},z_t}b_{z_t}(o_t).
\]

Trong đó $\theta$ là tập tham số HMM.

## 2. Ba nhóm tham số của HMM

Một HMM rời rạc với $K$ trạng thái ẩn và $M$ loại quan sát được xác định bởi:

\[
\theta=(\boldsymbol\pi,\mathbf A,\mathbf B).
\]

### 2.1. Phân phối trạng thái ban đầu

\[
\pi_i=P(z_1=i),\qquad i=1,\ldots,K.
\]

Vector $\boldsymbol\pi$ có tổng bằng 1:

\[
\sum_{i=1}^{K}\pi_i=1.
\]

Nó mô tả trạng thái nào có khả năng xuất hiện ở đầu mỗi chuỗi.

### 2.2. Ma trận chuyển trạng thái

\[
a_{ij}=P(z_t=j\mid z_{t-1}=i).
\]

Ma trận:

\[
\mathbf A=
\begin{bmatrix}
a_{11}&\cdots&a_{1K}\\
\vdots&\ddots&\vdots\\
a_{K1}&\cdots&a_{KK}
\end{bmatrix}.
\]

Mỗi hàng là một phân phối xác suất:

\[
\sum_{j=1}^{K}a_{ij}=1.
\]

Ví dụ:

\[
\mathbf A=
\begin{bmatrix}
0.90&0.10\\
0.20&0.80
\end{bmatrix}.
\]

Nếu đang ở trạng thái 1, xác suất tiếp tục ở trạng thái 1 là 0,90 và chuyển sang trạng thái 2 là 0,10.

### 2.3. Mô hình phát xạ rời rạc

Với bảng chữ cái quan sát gồm $M$ ký hiệu:

\[
b_i(k)=P(o_t=k\mid z_t=i).
\]

Ma trận phát xạ:

\[
\mathbf B\in\mathbb R^{K\times M},
\qquad
\sum_{k=1}^{M}b_i(k)=1.
\]

Ví dụ, trạng thái 1 có thể phát ra ký hiệu A thường xuyên, trong khi trạng thái 2 thường phát ra ký hiệu B.

### 2.4. HMM phải thỏa các ràng buộc xác suất

Các tham số phải không âm và chuẩn hóa:

\[
\pi_i\ge0,\quad
a_{ij}\ge0,\quad
b_i(k)\ge0.
\]

\[
\sum_i\pi_i=1,\quad
\sum_j a_{ij}=1,\quad
\sum_k b_i(k)=1.
\]

Khi cập nhật tham số, cần duy trì các ràng buộc này. Nếu một trạng thái không có expected count trong dữ liệu, công thức MLE có thể có mẫu số bằng 0; cần quy tắc xử lý phù hợp.

## 3. Bài toán học tham số khi trạng thái bị ẩn

### 3.1. Likelihood của chuỗi quan sát

Ta quan sát $O$ nhưng không biết đường đi trạng thái $Z$. Likelihood của chuỗi là tổng xác suất trên mọi đường đi trạng thái:

\[
P(O\mid\theta)
=
\sum_{Z}P(O,Z\mid\theta).
\]

Với $K$ trạng thái và chuỗi dài $T$, có $K^T$ đường đi trạng thái. Liệt kê tất cả đường đi trở nên rất tốn kém khi $T$ tăng.

Forward algorithm tính cùng likelihood bằng quy hoạch động trong thời gian $O(TK^2)$ cho mỗi chuỗi, thay vì duyệt $K^T$ đường đi.

### 3.2. Vì sao không thể cập nhật bằng số đếm trực tiếp?

Nếu trạng thái ẩn đã biết, ta có thể đếm:

- Mỗi trạng thái xuất hiện ở đầu chuỗi bao nhiêu lần.
- Mỗi chuyển tiếp $i\rightarrow j$ xuất hiện bao nhiêu lần.
- Mỗi trạng thái phát ra ký hiệu $k$ bao nhiêu lần.

Nhưng trong bài toán HMM chưa giám sát, ta không biết trạng thái thật tại mỗi thời điểm. Baum-Welch thay số đếm trực tiếp bằng **số đếm kỳ vọng** theo xác suất hậu nghiệm.

### 3.3. Expectation-Maximization

EM lặp hai bước:

- **E-step:** với tham số hiện tại, tính phân phối hậu nghiệm của trạng thái và chuyển trạng thái khi đã quan sát chuỗi.
- **M-step:** tối đa hóa kỳ vọng log-likelihood hoàn chỉnh theo các phân phối hậu nghiệm đó để cập nhật tham số.

Baum-Welch chính là cách triển khai EM chuyên biệt cho HMM.

## 4. Forward algorithm

### 4.1. Định nghĩa forward probability

Đặt:

\[
\alpha_t(i)=P(o_1,\ldots,o_t,z_t=i\mid\theta).
\]

Đây là xác suất quan sát đến thời điểm $t$ và trạng thái hiện tại là $i$.

### 4.2. Khởi tạo

Ở thời điểm đầu:

\[
\alpha_1(i)=\pi_i b_i(o_1).
\]

Ta nhân xác suất bắt đầu ở trạng thái $i$ với xác suất trạng thái đó phát ra quan sát đầu tiên.

### 4.3. Truy hồi

Với $t=2,\ldots,T$:

\[
\alpha_t(j)
=
\left[
\sum_{i=1}^{K}\alpha_{t-1}(i)a_{ij}
\right]b_j(o_t).
\]

Ta cộng xác suất từ mọi trạng thái trước có thể chuyển sang $j$, sau đó nhân xác suất $j$ phát ra quan sát hiện tại.

### 4.4. Kết thúc và likelihood

Sau khi xử lý quan sát cuối:

\[
P(O\mid\theta)=\sum_{i=1}^{K}\alpha_T(i).
\]

Forward algorithm cộng gộp mọi đường đi trạng thái có thể mà không cần liệt kê chúng.

### 4.5. Trực giác qua hai trạng thái

Giả sử HMM có trạng thái Bình thường và Bất thường. Sau mỗi quan sát, forward probability cho biết xác suất tích lũy của chuỗi quan sát nếu kết thúc tại từng trạng thái.

Một quan sát rung động mạnh có thể làm xác suất kết thúc ở trạng thái Bất thường tăng. Nhưng trạng thái trước đó và xác suất chuyển tiếp vẫn ảnh hưởng kết quả; HMM không chỉ phân loại từng quan sát độc lập.

## 5. Backward algorithm

### 5.1. Định nghĩa backward probability

Đặt:

\[
\beta_t(i)=P(o_{t+1},\ldots,o_T\mid z_t=i,\theta).
\]

Backward probability là xác suất tạo ra phần quan sát còn lại sau thời điểm $t$, với điều kiện trạng thái hiện tại là $i$.

### 5.2. Khởi tạo ở cuối chuỗi

\[
\beta_T(i)=1
\]

với mọi trạng thái $i$, vì sau thời điểm cuối không còn quan sát nào cần giải thích.

### 5.3. Truy hồi ngược

Với $t=T-1,\ldots,1$:

\[
\beta_t(i)=
\sum_{j=1}^{K}
a_{ij}b_j(o_{t+1})\beta_{t+1}(j).
\]

Ta xét mọi trạng thái kế tiếp $j$, nhân xác suất chuyển sang $j$, xác suất $j$ phát ra quan sát tiếp theo và xác suất tạo phần chuỗi còn lại.

### 5.4. Kết hợp forward và backward

Forward tóm tắt bằng chứng từ đầu chuỗi đến thời điểm hiện tại; backward tóm tắt bằng chứng từ phần tương lai.

Kết hợp hai phía cho phép suy luận trạng thái tại từng thời điểm dựa trên **toàn bộ chuỗi**, thay vì chỉ dựa trên quá khứ.

## 6. Posterior state probability: gamma

### 6.1. Xác suất trạng thái tại thời điểm t

Định nghĩa:

\[
\gamma_t(i)=P(z_t=i\mid O,\theta).
\]

Dùng forward và backward:

\[
\gamma_t(i)
=
\frac{\alpha_t(i)\beta_t(i)}
{P(O\mid\theta)}.
\]

Đây là xác suất hậu nghiệm rằng trạng thái tại thời điểm $t$ là $i$, sau khi đã biết toàn bộ chuỗi quan sát.

Với mỗi thời điểm:

\[
\sum_{i=1}^{K}\gamma_t(i)=1.
\]

### 6.2. Gamma là số đếm kỳ vọng của trạng thái

Nếu xem chỉ báo $I(z_t=i)$ bằng 1 khi trạng thái là $i$ và bằng 0 trong trường hợp còn lại, thì:

\[
\mathbb E[I(z_t=i)\mid O,\theta]=\gamma_t(i).
\]

Do đó:

\[
\sum_{t=1}^{T}\gamma_t(i)
\]

là số lần kỳ vọng trạng thái $i$ xuất hiện trong chuỗi.

Gamma giúp cập nhật phân phối phát xạ vì ta biết mỗi quan sát đóng góp bao nhiêu trọng số cho từng trạng thái ẩn.

### 6.3. Filtering và smoothing

- Filtering: $P(z_t\mid o_{1:t})$, chỉ dùng quan sát đến hiện tại.
- Smoothing: $P(z_t\mid o_{1:T})$, dùng toàn bộ chuỗi, bao gồm cả quan sát tương lai so với thời điểm $t$.

Gamma trong Baum-Welch là posterior smoothing. Vì vậy, khi huấn luyện offline, một quan sát ở cuối chuỗi có thể giúp suy luận lại trạng thái ở thời điểm trước.

Trong ứng dụng thời gian thực, không thể dùng quan sát tương lai chưa xảy ra; cần filtering hoặc một thuật toán online phù hợp.

## 7. Posterior transition probability: xi

### 7.1. Xác suất chuyển tiếp tại thời điểm t

Định nghĩa:

\[
\xi_t(i,j)
=
P(z_t=i,z_{t+1}=j\mid O,\theta).
\]

Dùng forward-backward:

\[
\xi_t(i,j)=
\frac{
\alpha_t(i)a_{ij}b_j(o_{t+1})\beta_{t+1}(j)
}{
P(O\mid\theta)
}.
\]

Xi biểu diễn xác suất hậu nghiệm của một chuyển tiếp cụ thể $i\rightarrow j$ tại thời điểm $t$.

### 7.2. Các quan hệ kiểm tra

Với mỗi thời điểm chuyển tiếp:

\[
\sum_i\sum_j\xi_t(i,j)=1.
\]

Tổng theo trạng thái đích:

\[
\sum_j\xi_t(i,j)=\gamma_t(i).
\]

Tổng theo trạng thái nguồn:

\[
\sum_i\xi_t(i,j)=\gamma_{t+1}(j).
\]

Các đẳng thức này là kiểm tra hữu ích cho code forward-backward. Nếu sai khác lớn, có thể có lỗi chỉ số, chuẩn hóa hoặc công thức truy hồi.

### 7.3. Xi là số đếm kỳ vọng của chuyển tiếp

Tổng:

\[
\sum_{t=1}^{T-1}\xi_t(i,j)
\]

là số lần kỳ vọng mô hình chuyển từ trạng thái $i$ sang $j$ trong chuỗi.

Đây chính là đại lượng dùng để cập nhật ma trận chuyển trạng thái ở M-step.

## 8. Baum-Welch: E-step và M-step

### 8.1. E-step

Với tham số hiện tại $\theta^{old}$:

1. Chạy forward algorithm để tính $\alpha$.
2. Chạy backward algorithm để tính $\beta$.
3. Tính $\gamma_t(i)$ cho mọi thời điểm và trạng thái.
4. Tính $\xi_t(i,j)$ cho mọi thời điểm chuyển tiếp và cặp trạng thái.

E-step không thay đổi tham số. Nó tính kỳ vọng số lần trạng thái và chuyển tiếp xảy ra, có điều kiện trên dữ liệu quan sát và tham số hiện tại.

### 8.2. Cập nhật phân phối ban đầu

Với một chuỗi:

\[
\pi_i^{new}=\gamma_1(i).
\]

Với $S$ chuỗi độc lập cùng dùng một HMM:

\[
\pi_i^{new}
=
\frac{1}{S}\sum_{s=1}^{S}\gamma_1^{(s)}(i).
\]

Ta lấy trung bình xác suất hậu nghiệm trạng thái đầu của mỗi chuỗi.

### 8.3. Cập nhật ma trận chuyển trạng thái

\[
a_{ij}^{new}
=
\frac{
\sum_{t=1}^{T-1}\xi_t(i,j)
}{
\sum_{t=1}^{T-1}\gamma_t(i)
}.
\]

Tử số là số lần kỳ vọng chuyển $i\rightarrow j$. Mẫu số là số lần kỳ vọng rời khỏi trạng thái $i$ ở các thời điểm còn có bước tiếp theo.

Với nhiều chuỗi độc lập, cộng expected counts qua tất cả chuỗi trước khi chia:

\[
a_{ij}^{new}
=
\frac{
\sum_s\sum_{t=1}^{T_s-1}\xi_t^{(s)}(i,j)
}{
\sum_s\sum_{t=1}^{T_s-1}\gamma_t^{(s)}(i)
}.
\]

Không tính chuyển tiếp từ cuối một chuỗi sang đầu chuỗi tiếp theo.

### 8.4. Cập nhật ma trận phát xạ rời rạc

Với ký hiệu quan sát $k$:

\[
b_i^{new}(k)
=
\frac{
\sum_{t:o_t=k}\gamma_t(i)
}{
\sum_{t=1}^{T}\gamma_t(i)
}.
\]

Tử số là số lần kỳ vọng trạng thái $i$ phát ra ký hiệu $k$. Mẫu số là tổng số lần kỳ vọng trạng thái $i$ xuất hiện.

Với nhiều chuỗi, cộng tử số và mẫu số qua các chuỗi. Chỉ cộng những quan sát thực sự thuộc từng chuỗi; không nối các chuỗi độc lập thành một chuỗi giả.

### 8.5. Vì sao các công thức là tỷ lệ số đếm?

Nếu trạng thái ẩn đã biết, MLE của phân phối chuyển là:

\[
a_{ij}=
\frac{\text{số lần chuyển }i\rightarrow j}
{\text{tổng số lần rời trạng thái }i}.
\]

Khi trạng thái ẩn chưa biết, ta thay số đếm thật bằng số đếm kỳ vọng $\xi$ và $\gamma$. M-step có dạng giống MLE khi dữ liệu trạng thái đã quan sát, nhưng dùng fractional counts.

## 9. Quy trình lặp Baum-Welch

~~~text
Khởi tạo pi, A, B
       |
       v
Forward + Backward
       |
       v
Tính gamma và xi
       |
       v
E-step: Expected counts
       |
       v
M-step: Cập nhật pi, A, B
       |
       v
Tính log-likelihood mới
       |
       v
Đã hội tụ hoặc đạt max iterations?
       | Có
       v
Trả về tham số HMM
       |
       Không
       +----------> Lặp E-step
~~~

### 9.1. Điều kiện dừng

Có thể dừng khi:
- Số vòng lặp đạt giới hạn **max_iter**.
- Mức tăng log-likelihood nhỏ hơn tolerance.
- Mức thay đổi tham số nhỏ hơn ngưỡng.
- Validation không còn cải thiện trong một số vòng, nếu có thiết kế early stopping phù hợp.

Một tiêu chí thường dùng:

\[
\ell^{(r)}-\ell^{(r-1)}<\varepsilon,
\]

trong đó $\ell^{(r)}$ là log-likelihood sau vòng lặp $r$ và $\varepsilon$ là tolerance không âm.

Nên theo dõi log-likelihood thay vì chỉ dựa vào số vòng lặp cố định.

### 9.2. Tính chất hội tụ của EM

Với E-step và M-step tối ưu chính xác cho maximum likelihood, EM không làm giảm likelihood của dữ liệu huấn luyện ở mỗi vòng lặp. Nó thường hội tụ đến một điểm dừng cục bộ hoặc điểm yên ngựa, không bảo đảm cực đại toàn cục.

Trong triển khai có smoothing, regularization, ràng buộc hoặc xấp xỉ số, raw likelihood có thể không tăng nghiêm ngặt ở mọi bước. Cần ghi rõ mục tiêu tối ưu và theo dõi cả likelihood lẫn quy tắc regularization.

### 9.3. Local optimum và khởi tạo

Likelihood HMM thường không lồi theo toàn bộ tham số. Khởi tạo khác nhau có thể dẫn đến nghiệm khác nhau.

Cách thực hành:
- Khởi tạo nhiều lần với random seed khác nhau.
- Khởi tạo emission bằng clustering nếu quan sát liên tục.
- Dùng kiến thức miền để đặt transition structure khi có căn cứ.
- So sánh log-likelihood trên validation, không chỉ train.
- Kiểm tra nghiệm có trạng thái bị bỏ trống hoặc emission suy biến không.

Không chọn mô hình chỉ vì likelihood train lớn nhất nếu nó tổng quát hóa kém.

## 10. Scaling và log-likelihood: tránh underflow

### 10.1. Vấn đề xác suất rất nhỏ

Forward probability là tích lũy nhiều xác suất nhỏ. Với chuỗi dài, giá trị có thể nhỏ hơn độ chính xác số floating-point và bị làm tròn thành 0.

Khi đó:
- Log-likelihood thành âm vô hạn.
- Gamma và xi có thể thành NaN.
- EM không thể cập nhật đúng.

### 10.2. Scaling forward

Một cách phổ biến là chuẩn hóa vector forward tại mỗi thời điểm:

\[
c_t=\sum_i\tilde\alpha_t(i),
\qquad
\alpha_t(i)=\frac{\tilde\alpha_t(i)}{c_t}.
\]

Với quy ước này, log-likelihood của chuỗi:

\[
\log P(O\mid\theta)=\sum_{t=1}^{T}\log c_t.
\]

Mỗi vector alpha đã chuẩn hóa có tổng bằng 1, tránh giá trị quá nhỏ khi chuỗi dài.

### 10.3. Backward scaling nhất quán

Với cùng hệ số $c_t$ của forward, có thể tính:

\[
\beta_T(i)=1,
\]

\[
\beta_t(i)=
\frac{
\sum_j a_{ij}b_j(o_{t+1})\beta_{t+1}(j)
}{
c_{t+1}
}.
\]

Khi dùng scaling, gamma và xi cần dùng alpha/beta đã scale nhất quán. Có thể chuẩn hóa gamma theo hàng và xi theo từng bước chuyển để giảm sai số làm tròn.

### 10.4. Log-space

Một lựa chọn khác là dùng log probabilities và log-sum-exp:

\[
\log\sum_i e^{x_i}
=
m+\log\sum_i e^{x_i-m},
\quad m=\max_i x_i.
\]

Log-space hữu ích khi emission probabilities cực nhỏ hoặc mô hình phức tạp. Scaling thường đơn giản và hiệu quả cho HMM rời rạc cơ bản.

Không trộn công thức alpha/beta đã scale với công thức unscaled mà quên các hệ số chuẩn hóa.

## 11. Nhiều chuỗi quan sát độc lập

### 11.1. Không nối các chuỗi thành một chuỗi dài

Giả sử dữ liệu có 100 phiên hoạt động độc lập. Mỗi phiên có trạng thái đầu riêng. Nếu nối tất cả phiên lại, thuật toán sẽ giả định trạng thái cuối phiên trước chuyển sang trạng thái đầu phiên sau.

Điều này tạo ra chuyển tiếp giả và làm sai ước lượng A.

### 11.2. Cộng expected counts qua chuỗi

Với mỗi chuỗi $s$:
- Chạy forward-backward riêng.
- Cộng $\gamma_1^{(s)}$ vào expected initial-state counts.
- Cộng $\xi_t^{(s)}$ vào transition counts.
- Cộng gamma theo ký hiệu quan sát vào emission counts.

Sau đó cập nhật pi, A, B từ tổng expected counts của toàn bộ tập train.

### 11.3. Chuỗi có độ dài khác nhau

Các chuỗi có thể có độ dài khác nhau. M-step tự nhiên xử lý bằng cách cộng expected counts; chuỗi dài đóng góp nhiều chuyển tiếp và emission hơn.

Nếu mọi chuỗi là các episode độc lập nhưng có ý nghĩa như nhau cho phân phối trạng thái ban đầu, pi được cập nhật bằng trung bình posterior state ở đầu từng chuỗi, không cộng thêm các thời điểm giữa chuỗi.

### 11.4. Ranh giới chuỗi có ý nghĩa

Cần xác định rõ:
- Một chuỗi là phiên, người dùng, thiết bị hay đoạn thời gian?
- Hai đoạn liên tiếp có thật sự độc lập không?
- Trạng thái cuối có reset trước phiên tiếp theo không?
- Có cần mô hình hóa khoảng nghỉ hoặc trạng thái bắt đầu riêng không?

Định nghĩa sai ranh giới chuỗi có thể gây lỗi cấu trúc mà EM không tự sửa được.

## 12. Smoothing và xác suất bằng 0

### 12.1. Vì sao zero probability nguy hiểm?

Nếu một xác suất phát xạ $b_i(k)$ bằng 0, mọi chuỗi có ký hiệu $k$ ở thời điểm mà trạng thái $i$ được xét sẽ có đóng góp xác suất bằng 0 từ nhánh đó.

Nếu một hàng A có xác suất chuyển bằng 0 đến một trạng thái, đường đi đó bị cấm hoàn toàn trong các vòng lặp sau nếu không có cơ chế cho phép phục hồi.

Với dữ liệu ít, một expected count bằng 0 có thể do thiếu quan sát chứ không phải xác suất thật bằng 0.

### 12.2. Additive smoothing

Có thể cộng pseudocount $\eta>0$ vào số đếm kỳ vọng:

\[
a_{ij}^{new}
=
\frac{N_{ij}+\eta}
{\sum_j N_{ij}+K\eta}.
\]

Với emission rời rạc:

\[
b_i^{new}(k)
=
\frac{E_{ik}+\eta}
{\sum_k E_{ik}+M\eta}.
\]

Pseudocount giúp giữ xác suất dương và giảm nghiệm quá cực đoan. Đây là regularization/ước lượng có prior đơn giản; nó không còn là MLE thuần túy khi $\eta>0$.

### 12.3. Cấu trúc chuyển tiếp bị cấm

Một số HMM có cấu trúc left-to-right: trạng thái chỉ được giữ nguyên hoặc chuyển sang trạng thái kế tiếp. Khi đó, các transition bị cấm phải luôn giữ xác suất 0.

Khi dùng smoothing, chỉ cộng pseudocount vào các transition được phép. Nếu cộng vào mọi ô, ta vô tình phá vỡ cấu trúc mô hình.

### 12.4. Trạng thái không có expected occupancy

Nếu:

\[
\sum_t\gamma_t(i)\approx0,
\]

thì dữ liệu gần như không cung cấp thông tin để cập nhật emission của trạng thái $i$.

Có thể:
- Giữ emission cũ.
- Khởi tạo lại trạng thái.
- Dùng prior/pseudocount.
- Giảm số trạng thái nếu mô hình quá phức tạp.
- Kiểm tra dữ liệu và initialization.

Không chia cho số gần 0 rồi chấp nhận NaN.

## 13. Phát xạ liên tục và Gaussian HMM

### 13.1. Quan sát vector liên tục

Nếu $o_t\in\mathbb R^d$, mỗi trạng thái có thể phát ra phân phối Gaussian:

\[
b_i(o_t)=
\mathcal N(o_t\mid\boldsymbol\mu_i,\mathbf\Sigma_i).
\]

HMM vẫn có cùng pi và A. Chỉ phần emission model thay đổi.

### 13.2. Cập nhật Gaussian bằng gamma

Với posterior state weights $\gamma_t(i)$:

\[
\boldsymbol\mu_i^{new}
=
\frac{
\sum_t\gamma_t(i)o_t
}{
\sum_t\gamma_t(i)
}.
\]

Covariance:

\[
\mathbf\Sigma_i^{new}
=
\frac{
\sum_t\gamma_t(i)
(o_t-\boldsymbol\mu_i^{new})
(o_t-\boldsymbol\mu_i^{new})^\top
}{
\sum_t\gamma_t(i)
}.
\]

Đây là mean và covariance có trọng số. Với nhiều chuỗi, cộng tử số/mẫu số trên mọi chuỗi.

### 13.3. Covariance suy biến

Nếu số quan sát hiệu dụng của trạng thái ít hoặc feature tương quan mạnh, covariance có thể suy biến hoặc gần singular.

Có thể dùng:
- Diagonal covariance.
- Covariance tied/shared giữa các trạng thái.
- Regularization bằng cách cộng $\epsilon I$.
- Giảm số chiều hoặc chọn số trạng thái phù hợp.
- Gaussian mixture emissions nếu một Gaussian không đủ biểu diễn.

### 13.4. Phát xạ không phải Gaussian

HMM có thể dùng emission distributions khác:
- Categorical cho ký hiệu rời rạc.
- Gaussian cho vector liên tục.
- Mixture of Gaussians.
- Poisson cho số đếm trong một số ứng dụng.
- Các phân phối phù hợp miền dữ liệu khác.

Baum-Welch vẫn giữ cấu trúc E-step dựa trên trạng thái; M-step cập nhật tham số emission theo họ phân phối đã chọn.

## 14. Chọn số trạng thái và kiểm tra mô hình

### 14.1. Nhiều trạng thái không luôn tốt hơn

Tăng K làm mô hình linh hoạt hơn nhưng:
- Số tham số tăng.
- Cần nhiều dữ liệu hơn.
- Có thể tạo trạng thái trùng lặp hoặc ít được sử dụng.
- Dễ rơi vào local optimum.
- Diễn giải trạng thái khó hơn.

Chọn K theo kiến thức miền, held-out likelihood và tiêu chí độ phức tạp phù hợp.

### 14.2. Held-out log-likelihood

Sau khi fit trên train, đánh giá xác suất chuỗi validation/test:

\[
\ell_{\mathrm{test}}
=
\sum_s\log P(O^{(s)}\mid\hat\theta).
\]

Có thể chuẩn hóa theo số quan sát:

\[
\bar\ell=
\frac{
\sum_s\log P(O^{(s)}\mid\hat\theta)
}{
\sum_s T_s
}.
\]

Log-likelihood trên mỗi quan sát giúp so sánh tập chuỗi có tổng độ dài khác nhau, miễn là dữ liệu và quy ước likelihood tương thích.

### 14.3. BIC như một tham khảo

Với một số bài toán, có thể dùng:

\[
BIC=-2\ell_{\mathrm{train}}+p\log N,
\]

trong đó $p$ là số tham số tự do và $N$ là quy mô dữ liệu theo quy ước phù hợp.

BIC là tiêu chí xấp xỉ và có các giả định; với dữ liệu chuỗi phụ thuộc, cách xác định N và điều kiện áp dụng cần cẩn thận. Không dùng BIC một cách máy móc thay cho held-out evaluation và kiểm tra cấu trúc trạng thái.

### 14.4. Kiểm tra posterior và transition

Sau huấn luyện, kiểm tra:
- Mỗi trạng thái có được sử dụng không?
- Posterior gamma có quá phân tán hay gần như luôn 0/1?
- Transition matrix có hợp lý với miền?
- Emission distributions có khác nhau đủ để phân biệt trạng thái?
- Có trạng thái gần như trùng lặp?
- Thời lượng lưu lại trong trạng thái có phù hợp không?

HMM bậc một có thời lượng trạng thái phân phối hình học khi xác suất tự chuyển cố định; nếu thời lượng thực tế không phù hợp, có thể cần hidden semi-Markov model hoặc mô hình thời lượng khác.

## 15. Baum-Welch khác Viterbi như thế nào?

Hai thuật toán đều liên quan HMM nhưng giải quyết câu hỏi khác nhau:

| Thuật toán | Mục tiêu | Đầu ra |
| --- | --- | --- |
| Forward | Tính likelihood của chuỗi | $P(O\mid\theta)$ |
| Backward | Tính xác suất phần chuỗi tương lai theo trạng thái hiện tại | $\beta_t(i)$ |
| Forward-backward | Tính posterior trạng thái/chuyển tiếp | $\gamma_t(i)$, $\xi_t(i,j)$ |
| Baum-Welch | Học tham số HMM khi trạng thái ẩn | $\hat\pi,\hat A,\hat B$ |
| Viterbi | Tìm đường đi trạng thái có xác suất lớn nhất | Một chuỗi trạng thái tối ưu |

Baum-Welch không trực tiếp trả về một chuỗi trạng thái duy nhất. Sau khi học tham số, có thể dùng Viterbi để giải mã đường đi trạng thái có xác suất joint lớn nhất, hoặc dùng argmax gamma tại từng thời điểm nếu mục tiêu là chọn trạng thái posterior lớn nhất độc lập theo thời điểm.

Hai cách giải mã có thể cho kết quả khác nhau: Viterbi tối ưu toàn bộ đường đi, còn argmax gamma tối ưu từng thời điểm.

## 16. Ví dụ tính tay: một HMM hai trạng thái

Giả sử có hai trạng thái ẩn:

- $S_1$: trạng thái yên tĩnh.
- $S_2$: trạng thái hoạt động.

Có hai loại quan sát:
- L: mức tín hiệu thấp.
- H: mức tín hiệu cao.

Tham số khởi tạo:

\[
\boldsymbol\pi=[0.6,\;0.4].
\]

\[
\mathbf A=
\begin{bmatrix}
0.8&0.2\\
0.3&0.7
\end{bmatrix}.
\]

\[
\mathbf B=
\begin{bmatrix}
0.9&0.1\\
0.2&0.8
\end{bmatrix}.
\]

Chuỗi quan sát:

\[
O=(L,H,L).
\]

### 16.1. Khởi tạo forward

\[
\alpha_1(S_1)=0.6\times0.9=0.54,
\]

\[
\alpha_1(S_2)=0.4\times0.2=0.08.
\]

Tổng xác suất tiền tố đầu là 0,62.

### 16.2. Tính forward ở thời điểm 2

Với quan sát H:

\[
\alpha_2(S_1)
=
[\alpha_1(S_1)0.8+\alpha_1(S_2)0.3]\times0.1.
\]

\[
\alpha_2(S_2)
=
[\alpha_1(S_1)0.2+\alpha_1(S_2)0.7]\times0.8.
\]

Ta cộng mọi đường chuyển tiếp vào mỗi trạng thái đích rồi nhân xác suất phát ra H.

### 16.3. Tiếp tục đến thời điểm 3

Dùng cùng công thức truy hồi với quan sát L. Tổng hai forward probabilities ở thời điểm cuối là likelihood của chuỗi:

\[
P(L,H,L\mid\theta)
=
\alpha_3(S_1)+\alpha_3(S_2).
\]

### 16.4. Từ forward đến gamma và xi

Sau khi tính backward từ cuối chuỗi về đầu:
- Gamma cho biết xác suất hậu nghiệm mỗi thời điểm thuộc $S_1$ hay $S_2$.
- Xi cho biết xác suất chuyển $S_1\rightarrow S_2$, $S_2\rightarrow S_1$ và các self-transition ở từng bước.

Cộng gamma/xi qua chuỗi rồi chuẩn hóa sẽ tạo các tham số mới. Một lần cập nhật không nhất thiết cho đúng trạng thái thật; nó chỉ làm tăng mức phù hợp của mô hình theo EM.

## 17. Cài đặt forward-backward bằng NumPy

Ví dụ dưới đây dùng quan sát rời rạc được mã hóa từ 0 đến M-1. Ma trận B có hàng là trạng thái và cột là ký hiệu quan sát.

### 17.1. Forward-backward với scaling

~~~python
import numpy as np

def forward_backward(observations, pi, A, B):
    observations = np.asarray(observations, dtype=int)

    if observations.ndim != 1 or len(observations) == 0:
        raise ValueError("Each observation sequence must be non-empty.")

    n_states = len(pi)
    n_steps = len(observations)

    if np.any(observations < 0) or np.any(observations >= B.shape[1]):
        raise ValueError("Observation symbol is outside the emission alphabet.")

    alpha = np.zeros((n_steps, n_states), dtype=float)
    scales = np.zeros(n_steps, dtype=float)

    # Forward initialization.
    alpha[0] = pi * B[:, observations[0]]
    scales[0] = alpha[0].sum()

    if scales[0] <= 0:
        raise ValueError("Sequence has zero probability under this HMM.")

    alpha[0] /= scales[0]

    # Forward recursion.
    for t in range(1, n_steps):
        alpha[t] = (
            alpha[t - 1] @ A
        ) * B[:, observations[t]]

        scales[t] = alpha[t].sum()
        if scales[t] <= 0:
            raise ValueError("Sequence has zero probability under this HMM.")

        alpha[t] /= scales[t]

    # Backward recursion using the same forward scaling factors.
    beta = np.ones((n_steps, n_states), dtype=float)

    for t in range(n_steps - 2, -1, -1):
        beta[t] = A @ (
            B[:, observations[t + 1]] * beta[t + 1]
        )
        beta[t] /= scales[t + 1]

    # Posterior probability of each state at each time.
    gamma = alpha * beta
    gamma /= gamma.sum(axis=1, keepdims=True)

    # Expected transition counts summed over all time steps.
    xi_sum = np.zeros((n_states, n_states), dtype=float)

    for t in range(n_steps - 1):
        xi = (
            alpha[t, :, None]
            * A
            * (B[:, observations[t + 1]] * beta[t + 1])[None, :]
        )

        total = xi.sum()
        if total <= 0:
            raise ValueError("Invalid transition posterior.")

        xi_sum += xi / total

    # With this scaling convention, likelihood is the product of scales.
    log_likelihood = np.log(scales).sum()

    return gamma, xi_sum, log_likelihood
~~~

Hàm trả về:
- Gamma có shape (T, K).
- Tổng xi có shape (K, K), đã cộng qua T-1 bước chuyển.
- Log-likelihood của chuỗi.

### 17.2. Kiểm tra posterior

~~~python
pi = np.array([0.6, 0.4])

A = np.array([
    [0.8, 0.2],
    [0.3, 0.7],
])

B = np.array([
    [0.9, 0.1],
    [0.2, 0.8],
])

# 0 represents L, 1 represents H.
observations = np.array([0, 1, 0])

gamma, xi_sum, log_likelihood = forward_backward(
    observations,
    pi,
    A,
    B,
)

print("Gamma:")
print(gamma)

print("Expected transition counts:")
print(xi_sum)

print("Gamma row sums:")
print(gamma.sum(axis=1))

print("Log-likelihood:")
print(log_likelihood)
~~~

Mỗi hàng gamma phải có tổng gần 1. Tổng toàn bộ xi ở mỗi bước riêng lẻ cũng phải bằng 1; hàm trên trả tổng xi qua mọi bước, nên tổng tất cả phần tử của xi_sum phải gần T-1.

## 18. Cài đặt Baum-Welch cho nhiều chuỗi rời rạc

### 18.1. M-step từ expected counts

~~~python
def fit_discrete_hmm(
    sequences,
    n_states,
    n_symbols,
    n_iter=100,
    pseudocount=1e-3,
    random_state=42,
):
    if not sequences:
        raise ValueError("At least one training sequence is required.")
    if pseudocount <= 0:
        raise ValueError("Use a positive pseudocount in this implementation.")

    rng = np.random.default_rng(random_state)

    # Positive random initialization, row-normalized.
    pi = rng.random(n_states)
    pi /= pi.sum()

    A = rng.random((n_states, n_states))
    A /= A.sum(axis=1, keepdims=True)

    B = rng.random((n_states, n_symbols))
    B /= B.sum(axis=1, keepdims=True)

    log_likelihood_history = []

    for _ in range(n_iter):
        initial_counts = np.zeros(n_states)
        transition_counts = np.zeros((n_states, n_states))
        transition_denominators = np.zeros(n_states)

        emission_counts = np.zeros((n_states, n_symbols))
        emission_denominators = np.zeros(n_states)

        total_log_likelihood = 0.0

        # E-step: accumulate expected sufficient statistics.
        for sequence in sequences:
            obs = np.asarray(sequence, dtype=int)

            gamma, xi_sum, sequence_log_likelihood = forward_backward(
                obs, pi, A, B
            )

            initial_counts += gamma[0]
            transition_counts += xi_sum
            transition_denominators += gamma[:-1].sum(axis=0)

            emission_denominators += gamma.sum(axis=0)

            for symbol in range(n_symbols):
                emission_counts[:, symbol] += gamma[
                    obs == symbol
                ].sum(axis=0)

            total_log_likelihood += sequence_log_likelihood

        log_likelihood_history.append(total_log_likelihood)

        # M-step: normalize expected counts.
        pi = (
            initial_counts + pseudocount
        ) / (
            len(sequences) + pseudocount * n_states
        )

        A = (
            transition_counts + pseudocount
        ) / (
            transition_denominators[:, None]
            + pseudocount * n_states
        )

        B = (
            emission_counts + pseudocount
        ) / (
            emission_denominators[:, None]
            + pseudocount * n_symbols
        )

    return pi, A, B, np.asarray(log_likelihood_history)
~~~

Đoạn code cộng expected counts từ nhiều chuỗi độc lập. Không có transition nào được tạo giữa cuối chuỗi này và đầu chuỗi tiếp theo.

Pseudocount dương giúp tránh hàng xác suất bằng 0 trong ví dụ. Khi dùng pseudocount, đây là một dạng regularized update; không áp dụng máy móc tính chất likelihood không giảm nghiêm ngặt của EM MLE thuần túy.

### 18.2. Hàm tính log-likelihood trung bình trên mỗi quan sát

~~~python
def mean_log_likelihood(sequences, pi, A, B):
    total_log_likelihood = 0.0
    total_observations = 0

    for sequence in sequences:
        _, _, sequence_log_likelihood = forward_backward(
            sequence, pi, A, B
        )
        total_log_likelihood += sequence_log_likelihood
        total_observations += len(sequence)

    return total_log_likelihood / total_observations
~~~

Chia cho tổng số quan sát giúp báo cáo mức log-likelihood trung bình trên mỗi time step. Khi so sánh, cần dùng cùng cách mã hóa quan sát và cùng quy tắc chia chuỗi.

## 19. Ví dụ tạo dữ liệu và huấn luyện HMM

### 19.1. Sinh chuỗi từ một HMM giả lập

~~~python
import numpy as np

def sample_hmm_sequence(length, pi, A, B, rng):
    n_states = len(pi)
    states = np.zeros(length, dtype=int)
    observations = np.zeros(length, dtype=int)

    states[0] = rng.choice(n_states, p=pi)
    observations[0] = rng.choice(B.shape[1], p=B[states[0]])

    for t in range(1, length):
        states[t] = rng.choice(
            n_states,
            p=A[states[t - 1]],
        )
        observations[t] = rng.choice(
            B.shape[1],
            p=B[states[t]],
        )

    return states, observations


rng = np.random.default_rng(10)

true_pi = np.array([0.6, 0.4])
true_A = np.array([
    [0.90, 0.10],
    [0.15, 0.85],
])
true_B = np.array([
    [0.75, 0.20, 0.05],
    [0.10, 0.25, 0.65],
])

generated = [
    sample_hmm_sequence(
        length=60,
        pi=true_pi,
        A=true_A,
        B=true_B,
        rng=rng,
    )
    for _ in range(100)
]

all_states = [pair[0] for pair in generated]
all_observations = [pair[1] for pair in generated]

train_sequences = all_observations[:60]
validation_sequences = all_observations[60:80]
test_sequences = all_observations[80:]
~~~

Trong thực tế, trạng thái thật thường không được biết. Ở ví dụ mô phỏng, ta giữ state chỉ để minh họa quá trình sinh dữ liệu; thuật toán huấn luyện chỉ nhận observations.

### 19.2. Chạy nhiều lần khởi tạo

~~~python
candidates = []

for seed in range(5):
    model = fit_discrete_hmm(
        sequences=train_sequences,
        n_states=2,
        n_symbols=3,
        n_iter=150,
        pseudocount=1e-3,
        random_state=seed,
    )

    pi_hat, A_hat, B_hat, history = model

    validation_ll = mean_log_likelihood(
        validation_sequences,
        pi_hat,
        A_hat,
        B_hat,
    )

    candidates.append({
        "validation_log_likelihood": validation_ll,
        "pi": pi_hat,
        "A": A_hat,
        "B": B_hat,
        "history": history,
    })

best_model = max(
    candidates,
    key=lambda result: result["validation_log_likelihood"],
)

print("Selected validation log-likelihood:",
      best_model["validation_log_likelihood"])
print("Estimated initial distribution:")
print(best_model["pi"])
print("Estimated transition matrix:")
print(best_model["A"])
print("Estimated emission matrix:")
print(best_model["B"])
~~~

Chọn initialization theo validation giúp giảm nguy cơ chọn nghiệm chỉ phù hợp với train. Với bài toán thực tế, số lần khởi tạo và số trạng thái cần được chọn bằng quy trình validation rõ ràng.

### 19.3. Đánh giá cuối trên test

~~~python
test_ll = mean_log_likelihood(
    test_sequences,
    best_model["pi"],
    best_model["A"],
    best_model["B"],
)

print("Held-out test log-likelihood per observation:", test_ll)
~~~

Không tiếp tục chọn seed, số trạng thái hoặc smoothing dựa trên test. Nếu đã dùng test để chọn cấu hình, cần một tập xác nhận mới cho đánh giá cuối.

### 19.4. Lưu ý về thứ tự nhãn trạng thái

HMM không gắn ý nghĩa cố định cho tên trạng thái. Nếu hoán đổi chỉ số 0 và 1 đồng thời hoán đổi pi, hàng/cột A và hàng B tương ứng, likelihood không đổi.

Đây là label switching. Khi so sánh trạng thái giữa nhiều lần khởi tạo, cần căn chỉnh nhãn dựa trên emission hoặc một quy tắc miền; không so sánh trực tiếp state index.

## 20. Diễn giải kết quả học được

### 20.1. Phân phối ban đầu

Pi cho biết xác suất mỗi trạng thái xuất hiện ở đầu một chuỗi. Nếu các chuỗi bắt đầu từ cùng một quy trình, pi có ý nghĩa trực tiếp. Nếu chuỗi được cắt từ giữa một tiến trình dài, phân phối đầu đoạn có thể khác phân phối trạng thái ban đầu tự nhiên.

### 20.2. Ma trận chuyển

A cho biết tính bền vững của trạng thái và khả năng chuyển giữa các trạng thái.

Với HMM đồng nhất theo thời gian, xác suất self-transition cao thường tương ứng thời lượng lưu lại dài hơn. Nếu ở trạng thái i có xác suất tự chuyển $a_{ii}$, thời lượng liên tiếp ở trạng thái đó có phân phối geometric với kỳ vọng:

\[
E[D_i]=\frac{1}{1-a_{ii}},
\]

khi $a_{ii}<1$ và thời gian được tính theo số bước rời rạc.

Đây là một đặc tính của HMM bậc một; nếu thời lượng thực tế không có dạng geometric, cần xem xét hidden semi-Markov model hoặc mô hình thời lượng khác.

### 20.3. Ma trận phát xạ

B cho biết loại quan sát nào đặc trưng cho từng trạng thái. Nếu hai hàng emission gần giống nhau, dữ liệu có thể không đủ để phân biệt hai trạng thái, hoặc số trạng thái đang đặt quá lớn.

Không nên đặt tên trạng thái chỉ dựa vào một quan sát nổi bật; hãy xem toàn bộ emission distribution, transition và ví dụ chuỗi.

### 20.4. Posterior state probabilities

Gamma cho biết mức bất định của trạng thái theo từng thời điểm. Một hàng gamma như [0.51, 0.49] cho thấy mô hình chưa phân biệt rõ; [0.98, 0.02] cho thấy posterior tập trung hơn.

Không nên biến posterior thành kết luận chắc chắn về trạng thái vật lý nếu nhãn trạng thái chưa được xác minh.

## 21. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Coi trạng thái ẩn là nhãn đã biết | Hiểu sai bài toán unsupervised learning | Dùng posterior gamma/xi thay số đếm trực tiếp |
| Duyệt mọi đường đi trạng thái | Chi phí tăng theo $K^T$ | Dùng forward-backward quy hoạch động |
| Nhầm forward với posterior state | Chỉ dùng bằng chứng quá khứ | Kết hợp forward và backward để tính gamma |
| Cập nhật A bằng số lần chuyển dự đoán cứng | Bỏ qua bất định trạng thái | Dùng expected transition counts xi |
| Cập nhật B bằng argmax state | Mất thông tin posterior | Dùng gamma làm trọng số phát xạ |
| Bỏ qua scaling | Underflow và likelihood bằng 0 | Dùng scaling hoặc log-space nhất quán |
| Dùng công thức backward không cùng scaling | Gamma/xi sai | Dùng cùng convention hệ số c_t |
| Nối các chuỗi độc lập | Tạo transition giả giữa chuỗi | Cộng expected counts nhưng reset mỗi chuỗi |
| Chia cho expected count bằng 0 | NaN hoặc xác suất không hợp lệ | Pseudocount, giữ hàng cũ hoặc khởi tạo lại |
| Smoothing cả transition bị cấm | Phá cấu trúc HMM | Chỉ smooth các transition được phép |
| Chỉ khởi tạo một lần | Dễ mắc local optimum | Multiple restarts và validation |
| Nghĩ EM tìm global optimum | Đánh giá quá mức khả năng tối ưu | So sánh nhiều nghiệm và kiểm tra held-out likelihood |
| Chọn số trạng thái bằng train likelihood | Mô hình quá phức tạp | Validation, BIC có cân nhắc giả định và kiểm tra diễn giải |
| Coi state index là nhãn cố định | So sánh sai giữa các lần fit | Căn chỉnh state labels do label switching |
| Dùng smoothing nhưng đòi raw likelihood tăng nghiêm ngặt | Diễn giải sai mục tiêu regularized | Ghi rõ pseudocount và theo dõi objective phù hợp |
| Dùng smoothing posterior cho dự đoán realtime | Rò rỉ quan sát tương lai | Dùng filtering tại thời điểm phục vụ |

## 22. Bài tập tự kiểm tra

### Bài 1. Nhận diện tham số HMM

Một HMM có 3 trạng thái và 4 loại ký hiệu quan sát.

**Câu hỏi:** Ma trận chuyển và ma trận phát xạ có kích thước bao nhiêu?

**Tự đối chiếu:** A có kích thước 3×3; B có kích thước 3×4; pi có 3 phần tử.

### Bài 2. Kiểm tra chuẩn hóa

Một hàng của A là [0,7; 0,2; 0,1].

**Câu hỏi:** Hàng này có phải phân phối chuyển hợp lệ không?

**Tự đối chiếu:** Có, các phần tử không âm và tổng bằng 1.

### Bài 3. Forward initialization

Có $\pi=[0,6;0,4]$ và xác suất phát xạ ký hiệu đầu tiên lần lượt là [0,9;0,2].

**Câu hỏi:** Alpha đầu tiên là bao nhiêu?

**Tự đối chiếu:** $\alpha_1=[0,6\times0,9;\;0,4\times0,2]=[0,54;\;0,08]$.

### Bài 4. Likelihood từ forward

Ở cuối chuỗi, alpha là [0,12; 0,08].

**Câu hỏi:** Likelihood của chuỗi là bao nhiêu?

**Tự đối chiếu:** Tổng hai phần tử, bằng 0,20.

### Bài 5. Gamma

Tại một thời điểm, alpha là [0,3; 0,2] và beta là [0,4; 0,6]. Chưa xét hệ số scale vì sẽ chuẩn hóa posterior trực tiếp.

**Câu hỏi:** Gamma chuẩn hóa là bao nhiêu?

**Tự đối chiếu:** Tích chưa chuẩn hóa là [0,12; 0,12], nên gamma là [0,5; 0,5].

### Bài 6. Expected transition counts

Một chuỗi có tổng xi cho hai trạng thái là:

\[
\sum_t\xi_t=
\begin{bmatrix}
4&2\\
1&3
\end{bmatrix}.
\]

**Câu hỏi:** Hàng transition mới cho trạng thái 1 là bao nhiêu nếu không smoothing?

**Tự đối chiếu:** Tổng hàng là 6, nên [4/6, 2/6] = [0,667; 0,333].

### Bài 7. Expected emission counts

Một trạng thái có expected counts cho ba ký hiệu là [6, 3, 1].

**Câu hỏi:** Hàng emission MLE là bao nhiêu?

**Tự đối chiếu:** Tổng bằng 10, nên [0,6; 0,3; 0,1].

### Bài 8. Multiple sequences

Có hai chuỗi độc lập. Chuỗi thứ nhất kết thúc ở thời điểm 20 và chuỗi thứ hai bắt đầu ở thời điểm 1 của phiên mới.

**Câu hỏi:** Có tính một transition từ trạng thái cuối chuỗi 1 sang trạng thái đầu chuỗi 2 không?

**Tự đối chiếu:** Không. Mỗi chuỗi có trạng thái ban đầu riêng; chỉ cộng expected counts bên trong từng chuỗi.

### Bài 9. Underflow

Một chuỗi dài làm forward likelihood tính trực tiếp thành 0 dù các xác suất từng bước dương.

**Câu hỏi:** Nên xử lý thế nào?

**Tự đối chiếu:** Dùng scaling với log-likelihood là tổng log scale factors, hoặc dùng log-space và log-sum-exp.

### Bài 10. Local optimum

Hai lần khởi tạo HMM cho log-likelihood train khác nhau.

**Câu hỏi:** Có nên chọn lần có likelihood train cao nhất mà không xem validation?

**Tự đối chiếu:** Không. So sánh held-out likelihood, trạng thái suy biến và độ ổn định; train likelihood cao hơn có thể do overfit.

### Bài 11. Baum-Welch và Viterbi

**Câu hỏi:** Thuật toán nào học pi/A/B và thuật toán nào tìm đường đi trạng thái có xác suất cao nhất?

**Tự đối chiếu:** Baum-Welch học tham số; Viterbi giải mã đường đi trạng thái tối ưu theo xác suất joint.

## 23. Checklist huấn luyện HMM bằng Baum-Welch

- [ ] Xác định đơn vị một chuỗi và ranh giới giữa các chuỗi độc lập.
- [ ] Chọn số trạng thái và họ emission phù hợp loại quan sát.
- [ ] Xác định thứ tự mã hóa ký hiệu nếu emission rời rạc.
- [ ] Khởi tạo pi, A và B hợp lệ, không âm và chuẩn hóa.
- [ ] Xác định các transition bị cấm nếu có cấu trúc miền.
- [ ] Dùng forward-backward với scaling hoặc log-space.
- [ ] Kiểm tra gamma theo thời điểm có tổng gần 1.
- [ ] Kiểm tra xi theo từng transition time có tổng gần 1.
- [ ] Cập nhật pi từ posterior state ở đầu từng chuỗi.
- [ ] Cập nhật A từ expected transition counts.
- [ ] Cập nhật B từ expected emission counts hoặc emission-specific M-step.
- [ ] Xử lý zero counts, state occupancy thấp và covariance suy biến.
- [ ] Theo dõi log-likelihood và điều kiện dừng.
- [ ] Chạy nhiều lần khởi tạo để giảm rủi ro local optimum.
- [ ] Chọn số trạng thái và cấu hình trên validation.
- [ ] Đánh giá held-out log-likelihood trên test độc lập.
- [ ] Kiểm tra label switching và khả năng diễn giải trạng thái.
- [ ] Phân biệt smoothing offline với filtering realtime.
- [ ] So sánh với baseline hoặc mô hình chuỗi phù hợp khác.

## Ghi nhớ

HMM mô tả chuỗi bằng phân phối trạng thái ban đầu pi, ma trận chuyển A và mô hình phát xạ B. Khi trạng thái ẩn chưa biết, likelihood của quan sát là tổng trên mọi đường đi trạng thái. Forward-backward tính posterior state gamma và posterior transition xi hiệu quả bằng quy hoạch động.

Baum-Welch lặp E-step và M-step. E-step tính expected counts từ gamma/xi; M-step cập nhật pi, A và emission parameters bằng cách chuẩn hóa các số đếm kỳ vọng. Scaling hoặc log-space cần thiết để tránh underflow trên chuỗi dài. Với nhiều chuỗi độc lập, cộng expected counts bên trong từng chuỗi và không tạo transition qua ranh giới phiên.

EM thường hội tụ tới nghiệm cục bộ; initialization, số trạng thái, smoothing, dữ liệu và cấu trúc transition đều ảnh hưởng kết quả. Hãy chạy nhiều khởi tạo, theo dõi log-likelihood, kiểm tra posterior và đánh giá trên chuỗi validation/test độc lập. Baum-Welch học tham số; Viterbi giải mã một đường đi trạng thái; smoothing dùng toàn chuỗi, còn filtering chỉ dùng dữ liệu đã có tại thời điểm dự đoán.

