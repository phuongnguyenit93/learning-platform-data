# Entropy, cross-entropy, KL divergence và mutual information

## 1. Vì sao học sâu cần lý thuyết thông tin?

Trong học sâu (*deep learning*), mạng nơ-ron không chỉ dự đoán một nhãn hay một giá trị. Nhiều mô hình tạo ra **phân phối xác suất**: xác suất mỗi lớp của ảnh, token tiếp theo trong văn bản, âm vị trong tiếng nói, trạng thái tương lai của cảm biến hoặc khả năng tồn tại một cạnh trong đồ thị. Để huấn luyện và đánh giá những dự đoán này, cần trả lời các câu hỏi:

- Một biến ngẫu nhiên còn **bao nhiêu bất định**? → *Entropy*.
- Nếu dữ liệu thực theo phân phối \(P\), nhưng ta dự đoán bằng phân phối \(Q\), **chi phí dự đoán trung bình** là bao nhiêu? → *Cross-entropy*.
- Hai phân phối \(P\) và \(Q\) **khác nhau đến mức nào theo một chiều so sánh xác định**? → *Kullback–Leibler divergence* (KL divergence).
- Quan sát biến \(X\) giúp ta **giảm bao nhiêu bất định về biến \(Y\)**? → *Mutual information*.

Đây là nền tảng để **thiết kế, huấn luyện và đánh giá** các mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị trong module **AI_DEEP_LEARNING**. Những đại lượng này cũng giúp giải thích học biểu diễn, mô hình sinh, chưng cất tri thức, lựa chọn đặc trưng và các phương pháp tối ưu. Một thí nghiệm chỉ đáng tin khi công thức, đơn vị đo, dữ liệu đầu vào và cách đánh giá được xác định rõ.

### 1.1. Ký hiệu và quy ước chung

Phần lớn ví dụ đầu tiên xét biến ngẫu nhiên **rời rạc** với các khả năng \(x_1,\ldots,x_K\).

| Ký hiệu | Ý nghĩa |
| --- | --- |
| \(P\), \(p(x)\) | Phân phối xác suất thực, mục tiêu hoặc phân phối tham chiếu |
| \(Q\), \(q(x)\) | Phân phối dự đoán hoặc phân phối dùng để xấp xỉ \(P\) |
| \(X,Y,Z\) | Biến ngẫu nhiên; \(x,y,z\) là giá trị quan sát cụ thể |
| \(p(x,y)\) | Phân phối đồng thời (*joint distribution*) của \(X,Y\) |
| \(p(y\mid x)\) | Phân phối có điều kiện của \(Y\) khi biết \(X=x\) |
| \(\mathbb{E}\) | Kỳ vọng theo một phân phối xác suất được chỉ rõ |
| \(\log_2\) | Logarit cơ số 2, cho kết quả tính bằng **bit** |
| \(\ln\) | Logarit tự nhiên, cho kết quả tính bằng **nat** |

Chúng ta luôn giả định \(p(x)\geq 0\), \(q(x)\geq 0\) và xác suất của mỗi phân phối cộng lại bằng 1. Theo quy ước giới hạn, \(0\log 0=0\). Đối với cross-entropy và KL divergence, nếu có \(p(x)>0\) nhưng \(q(x)=0\), giá trị tương ứng là \(+\infty\).

**Lưu ý đơn vị:** \(1\text{ nat}=1/\ln 2\approx1{,}4427\text{ bit}\); ngược lại, \(1\text{ bit}=\ln 2\approx0{,}6931\text{ nat}\). Phần mềm học sâu thường dùng logarit tự nhiên. Khi so sánh số liệu, không được trộn lẫn hai đơn vị.

## 2. Entropy: mức bất định của một biến

### 2.1. Lượng tin của một kết quả

Nếu một biến cố \(x\) xảy ra với xác suất \(p(x)\), lượng tin (*self-information* hay *surprisal*) của biến cố đó là:

\[
I(x)=-\log_b p(x).
\]

Biến cố **càng hiếm** thì việc quan sát nó **càng bất ngờ**, nên lượng tin càng lớn. Với logarit cơ số 2:

- Biến cố chắc chắn xảy ra, \(p(x)=1\): \(I(x)=0\) bit.
- Biến cố có xác suất \(1/2\): \(I(x)=1\) bit.
- Biến cố có xác suất \(1/8\): \(I(x)=3\) bit.

Tại \(p(x)=0\), \(-\log p(x)\) không hữu hạn, nhưng một biến cố có xác suất bằng 0 không đóng góp vào kỳ vọng của entropy theo quy ước trên.

### 2.2. Entropy Shannon

**Entropy** là lượng tin trung bình của biến ngẫu nhiên:

\[
\boxed{H(X)=-\sum_x p(x)\log_2 p(x)}
\]

đo bằng bit. Viết theo logarit tự nhiên:

\[
H_{\mathrm{nat}}(X)=-\sum_x p(x)\ln p(x).
\]

Ví dụ, xét biến nhị phân \(X\) với \(P(X=1)=0{,}8\) và \(P(X=0)=0{,}2\):

\[
H(X)=-(0{,}8\log_2 0{,}8+0{,}2\log_2 0{,}2)
\approx 0{,}7219\text{ bit}.
\]

Nếu hai khả năng đều có xác suất \(0{,}5\), entropy bằng 1 bit. Nếu một khả năng có xác suất 1 và khả năng còn lại 0, entropy bằng 0. Như vậy, với một biến nhị phân, entropy lớn nhất ở phân phối cân bằng.

Với \(K\) trạng thái rời rạc có thể xảy ra:

\[
0\leq H(X)\leq\log_2 K.
\]

Giá trị cực đại đạt được khi cả \(K\) trạng thái đều có xác suất \(1/K\). Entropy thấp thể hiện phân phối tập trung vào ít kết quả; entropy cao thể hiện các khả năng phân tán hơn. **Entropy không tự nó đo chất lượng mô hình**: một mô hình sai nhưng rất tự tin có thể tạo phân phối dự đoán entropy thấp.

### 2.3. Entropy đồng thời và entropy có điều kiện

Với hai biến \(X,Y\), **entropy đồng thời** là:

\[
H(X,Y)=-\sum_{x,y}p(x,y)\log_2 p(x,y).
\]

**Entropy có điều kiện** của \(Y\) khi biết \(X\) là:

\[
\begin{aligned}
H(Y\mid X)
&=\sum_x p(x)H(Y\mid X=x)\\
&=-\sum_{x,y}p(x,y)\log_2 p(y\mid x).
\end{aligned}
\]

Quy tắc chuỗi (*chain rule*) nối các đại lượng:

\[
\boxed{H(X,Y)=H(X)+H(Y\mid X)=H(Y)+H(X\mid Y).}
\]

Đối với các biến rời rạc:

\[
H(Y\mid X)\leq H(Y).
\]

Biết thêm \(X\) không làm tăng entropy **trung bình** của \(Y\), mặc dù với một giá trị \(X=x\) riêng lẻ, \(H(Y\mid X=x)\) có thể cao hơn \(H(Y)\).

Ví dụ, nếu \(X\) là kết quả một lần tung đồng xu công bằng và \(Y=X\), thì \(H(Y)=1\) bit nhưng \(H(Y\mid X)=0\) vì biết \(X\) xác định hoàn toàn \(Y\). Nếu \(Y\) là một đồng xu độc lập, \(H(Y\mid X)=H(Y)=1\) bit.

## 3. Cross-entropy: chi phí khi dự đoán bằng phân phối khác

### 3.1. Định nghĩa

Giả sử sự kiện thực được tạo theo phân phối \(P\), còn mô hình gán xác suất \(Q\). **Cross-entropy** từ \(P\) đến \(Q\) là:

\[
\boxed{H(P,Q)=-\sum_x p(x)\log_2 q(x).}
\]

Chú ý: kỳ vọng được lấy theo **\(P\)**, nhưng logarit được tính từ **\(Q\)**. Điều này khác entropy \(H(P)\), trong đó cả hai đều sử dụng \(P\).

Khi \(Q=P\), ta có \(H(P,Q)=H(P)\). Khi \(Q\) đặt xác suất thấp lên những kết quả thường xảy ra dưới \(P\), cross-entropy tăng. Vì vậy, nó là một thước đo chi phí phù hợp cho những hệ thống phải **gán xác suất đúng cho kết quả thực**.

### 3.2. Ví dụ tính bằng tay

Giữ \(P=(0{,}8,\,0{,}2)\), xét dự đoán \(Q=(0{,}6,\,0{,}4)\):

\[
\begin{aligned}
H(P)&=-(0{,}8\log_2 0{,}8+0{,}2\log_2 0{,}2)
\approx0{,}7219,\\
H(P,Q)&=-(0{,}8\log_2 0{,}6+0{,}2\log_2 0{,}4)
\approx0{,}8540.
\end{aligned}
\]

Hai kết quả đều tính bằng bit. Dự đoán bằng \(Q\) có chi phí trung bình cao hơn phân phối thực khoảng \(0{,}1320\) bit; phần chênh lệch này chính là KL divergence \(D_{\mathrm{KL}}(P\Vert Q)\), được giải thích ở mục tiếp theo.

### 3.3. Cross-entropy trong phân loại ảnh, âm thanh, văn bản và đồ thị

Trong bài toán phân loại \(C\) lớp, mô hình tạo các **logit** \(z_1,\ldots,z_C\). Hàm softmax chuyển logit thành xác suất:

\[
q_\theta(k\mid x)=\frac{\exp(z_k)}{\sum_{j=1}^{C}\exp(z_j)}.
\]

Nếu nhãn đúng là lớp \(y\), loss cho một ví dụ là **negative log-likelihood**:

\[
\ell(x,y)=-\ln q_\theta(y\mid x).
\]

Với nhãn one-hot \(t_k\), công thức tương đương:

\[
\ell(x,t)=-\sum_{k=1}^{C}t_k\ln q_\theta(k\mid x).
\]

Loss trung bình trên \(N\) mẫu là:

\[
\mathcal{L}_{\mathrm{CE}}(\theta)
=-\frac{1}{N}\sum_{i=1}^{N}\ln q_\theta(y_i\mid x_i).
\]

Đây là cross-entropy giữa phân phối nhãn mục tiêu (one-hot ở từng ví dụ) và phân phối dự đoán. Tối thiểu hóa loss tương đương **tối đa hóa log-likelihood của các nhãn quan sát** trong mô hình phân loại tương ứng.

Ví dụ, với một mẫu có lớp đúng là 1:

- Mô hình dự đoán xác suất lớp đúng \(0{,}9\): loss \(=-\ln0{,}9\approx0{,}1054\) nat.
- Mô hình dự đoán xác suất lớp đúng \(0{,}1\): loss \(=-\ln0{,}1\approx2{,}3026\) nat.

Một dự đoán sai nhưng tự tin bị phạt nhiều hơn. Điều này khiến cross-entropy nhạy với chất lượng xác suất, trong khi accuracy chỉ kiểm tra lớp có điểm cao nhất.

Với phân loại nhị phân, nếu \(y\in\{0,1\}\) và \(q\) là xác suất lớp 1:

\[
\boxed{\ell_{\mathrm{BCE}}(y,q)
=-\left[y\ln q+(1-y)\ln(1-q)\right].}
\]

Mạng thường xuất **logit nhị phân** \(a\), và \(q=\sigma(a)\) với sigmoid \(\sigma(a)=1/(1+e^{-a})\). Trong thực tế nên dùng hàm **BCE with logits** tính trực tiếp từ \(a\) để tránh bất ổn số khi \(q\) quá sát 0 hoặc 1.

Cross-entropy phù hợp với nhiều ứng dụng:

| Loại dữ liệu | Ví dụ mục tiêu | Dạng loss thường gặp |
| --- | --- | --- |
| Ảnh | Phân loại vật thể | Categorical cross-entropy trên các lớp |
| Âm thanh | Phân loại sự kiện âm thanh | Categorical hoặc binary cross-entropy |
| Văn bản | Dự đoán token tiếp theo | Cross-entropy tại các vị trí token được giám sát |
| Chuỗi thời gian | Phân loại trạng thái thiết bị | Binary/categorical cross-entropy; dự báo số thường cần loss hồi quy hoặc phân phối |
| Đồ thị | Phân loại nút hoặc dự đoán cạnh | Categorical hoặc binary cross-entropy trên nút/cặp nút |

Đây là các lựa chọn phổ biến, không phải quy định bắt buộc. Với bài toán gán nhãn nhiều lớp đồng thời, ta thường dùng nhiều đầu ra sigmoid và BCE; không dùng softmax nếu nhiều lớp có thể đồng thời đúng.

### 3.4. Nhãn mềm, label smoothing và giới hạn đánh giá

Khi mục tiêu là phân phối \(t=(t_1,\ldots,t_C)\), với \(\sum_k t_k=1\), cross-entropy được tính:

\[
\ell=-\sum_k t_k\ln q_\theta(k\mid x).
\]

**Label smoothing** pha trộn nhãn one-hot với một phân phối nền, ví dụ \(t_k=(1-\varepsilon)\mathbf{1}[k=y]+\varepsilon/C\), nhằm giảm xu hướng mô hình dự đoán quá cực đoan trong một số thiết lập. **Knowledge distillation** có thể dùng phân phối xác suất từ mô hình giáo viên làm mục tiêu mềm cho mô hình học sinh.

Giảm cross-entropy trên tập train không bảo đảm mô hình có accuracy, khả năng khái quát hay độ hiệu chuẩn tốt trên dữ liệu mới. Cần tách train/validation/test và theo dõi thêm metric đúng với bài toán, chẳng hạn macro-F1, recall lớp hiếm, log loss và biểu đồ hiệu chuẩn xác suất.

## 4. KL divergence: độ khác biệt có hướng giữa hai phân phối

### 4.1. Định nghĩa và quan hệ với cross-entropy

**Kullback–Leibler divergence** đo chênh lệch giữa phân phối tham chiếu \(P\) và phân phối xấp xỉ \(Q\):

\[
\boxed{D_{\mathrm{KL}}(P\Vert Q)
=\sum_x p(x)\log_2\frac{p(x)}{q(x)}.}
\]

Khai triển biểu thức:

\[
\begin{aligned}
D_{\mathrm{KL}}(P\Vert Q)
&=\sum_x p(x)\log_2 p(x)-\sum_x p(x)\log_2 q(x)\\
&=\boxed{H(P,Q)-H(P)}.
\end{aligned}
\]

Vì \(H(P)\) không thay đổi khi tối ưu \(Q\), nên **giảm cross-entropy cũng là giảm \(D_{\mathrm{KL}}(P\Vert Q)\)** nếu phân phối mục tiêu \(P\) cố định.

Với \(P=(0{,}8,\,0{,}2)\), \(Q=(0{,}6,\,0{,}4)\):

\[
\begin{aligned}
D_{\mathrm{KL}}(P\Vert Q)
&=0{,}8\log_2\frac{0{,}8}{0{,}6}
+0{,}2\log_2\frac{0{,}2}{0{,}4}\\
&\approx0{,}1320\text{ bit}.
\end{aligned}
\]

KL divergence luôn **không âm** và bằng 0 khi hai phân phối trùng nhau (theo nghĩa xác suất tương ứng), với các giả định toán học thông thường. Đây là hệ quả của bất đẳng thức Gibbs.

### 4.2. KL không đối xứng và không phải khoảng cách hình học

Nhìn chung:

\[
D_{\mathrm{KL}}(P\Vert Q)\neq D_{\mathrm{KL}}(Q\Vert P).
\]

Đảo chiều của ví dụ trên:

\[
\begin{aligned}
D_{\mathrm{KL}}(Q\Vert P)
&=0{,}6\log_2\frac{0{,}6}{0{,}8}
+0{,}4\log_2\frac{0{,}4}{0{,}2}\\
&\approx0{,}1510\text{ bit}.
\end{aligned}
\]

Hai con số khác nhau dù chỉ đổi thứ tự phân phối. KL cũng không thỏa mãn bất đẳng thức tam giác nói chung, nên **không phải một metric khoảng cách**. Khi đọc bài báo hoặc dùng thư viện, phải xem rõ chiều \(P\Vert Q\).

Nếu \(p(x)>0\) nhưng \(q(x)=0\), \(D_{\mathrm{KL}}(P\Vert Q)=+\infty\); chiều ngược lại không nhất thiết như vậy. Trong tính toán, các xác suất dự đoán từ softmax về lý thuyết dương nhưng có thể bị làm tròn hoặc tràn số; vì thế nên dùng phép tính ổn định dựa trên **log-probability/logit**.

KL theo cơ số \(e\) đo bằng nat:

\[
D_{\mathrm{KL}}^{(\mathrm{nat})}(P\Vert Q)
=\sum_x p(x)\ln\frac{p(x)}{q(x)}.
\]

Với cùng ví dụ, \(D_{\mathrm{KL}}(P\Vert Q)\approx0{,}09152\) nat, tương ứng \(0{,}1320\) bit.

### 4.3. KL dưới góc nhìn tối ưu mô hình

Xét bài toán dự đoán \(Y\) từ \(X\). Phân phối thực nhưng thường không biết đầy đủ là \(p(y\mid x)\); mô hình dự đoán \(q_\theta(y\mid x)\). Cross-entropy kỳ vọng có thể tách thành:

\[
\begin{aligned}
\mathbb{E}_{X,Y\sim P}[-\ln q_\theta(Y\mid X)]
&=H_{\mathrm{nat}}(Y\mid X)\\
&\quad+\mathbb{E}_{X\sim P_X}
\big[D_{\mathrm{KL}}(P(Y\mid X)\Vert Q_\theta(Y\mid X))\big].
\end{aligned}
\]

Vì \(H(Y\mid X)\) của dữ liệu là cố định, huấn luyện bằng log loss hướng mô hình đến phân phối nhãn có điều kiện thực, trong giới hạn giả định mô hình, dữ liệu và tối ưu.

**Chưng cất tri thức (*knowledge distillation*):** mô hình giáo viên tạo phân phối \(P_T(y\mid x)\), học sinh tạo \(Q_S(y\mid x)\). Một thành phần mục tiêu thường là \(D_{\mathrm{KL}}(P_T\Vert Q_S)\). Với softmax ở nhiệt độ \(T>0\), có thể dùng hệ số \(T^2\) theo quy ước chưng cất để điều chỉnh độ lớn gradient; hệ số này không biến KL thành một metric mới.

**Variational autoencoder (VAE):** encoder tạo phân phối gần đúng \(q_\phi(z\mid x)\) cho biến ẩn \(z\), decoder mô hình hóa \(p_\theta(x\mid z)\), và prior thường ký hiệu \(p(z)\). Cận dưới bằng chứng (*evidence lower bound*, ELBO) là:

\[
\begin{aligned}
\mathrm{ELBO}(x)
&=\mathbb{E}_{z\sim q_\phi(z\mid x)}[\ln p_\theta(x\mid z)]\\
&\quad-D_{\mathrm{KL}}(q_\phi(z\mid x)\Vert p(z)).
\end{aligned}
\]

Tối đa hóa ELBO tương đương tối thiểu hóa **negative ELBO** gồm thành phần tái tạo âm log-likelihood và thành phần KL với prior. Đây là vai trò khác với KL giữa nhãn mục tiêu và xác suất phân loại.

**Chọn chiều KL theo mục tiêu:** hai chiều có thể nhấn mạnh các sai lệch khác nhau khi họ phân phối xấp xỉ bị giới hạn. Không nên chỉ hoán đổi thứ tự đầu vào trong hàm loss rồi cho rằng mục tiêu vẫn tương đương.

## 5. Mutual information: thông tin chung giữa hai biến

### 5.1. Định nghĩa từ entropy

**Mutual information** (thông tin tương hỗ) giữa \(X\) và \(Y\) là mức giảm entropy trung bình của một biến khi đã quan sát biến còn lại:

\[
\boxed{I(X;Y)=H(Y)-H(Y\mid X).}
\]

Do tính đối xứng của thông tin chung:

\[
\begin{aligned}
I(X;Y)
&=H(X)-H(X\mid Y)\\
&=H(X)+H(Y)-H(X,Y).
\end{aligned}
\]

Nếu \(X\) và \(Y\) độc lập thì \(I(X;Y)=0\). Với các biến rời rạc, \(I(X;Y)\geq0\) và:

\[
0\leq I(X;Y)\leq\min\{H(X),H(Y)\}.
\]

Thông tin tương hỗ lớn có nghĩa là biết một biến giúp dự đoán biến còn lại, nhưng **không tự chứng minh quan hệ nhân quả**. Quan hệ có thể sinh ra từ yếu tố chung thứ ba hoặc từ cách thu thập dữ liệu.

### 5.2. Mutual information là một KL divergence

Từ định nghĩa phân phối đồng thời:

\[
\boxed{I(X;Y)=
\sum_{x,y}p(x,y)\log_2\frac{p(x,y)}{p(x)p(y)}.}
\]

Do đó:

\[
\boxed{I(X;Y)=D_{\mathrm{KL}}(P_{XY}\Vert P_XP_Y).}
\]

Nói cách khác, mutual information đo **mức độ khác biệt giữa phân phối đồng thời thật và phân phối sẽ có nếu hai biến độc lập**. Từ đây suy ra \(I(X;Y)\geq0\). Với biến độc lập \(p(x,y)=p(x)p(y)\), KL bằng 0.

### 5.3. Ví dụ: kênh nhị phân có lỗi

Giả sử \(X\) là bit đầu vào công bằng, \(P(X=0)=P(X=1)=0{,}5\). Bit quan sát \(Y\) giống \(X\) với xác suất \(0{,}9\), và bị đảo với xác suất \(0{,}1\). Phân phối đồng thời:

| | \(Y=0\) | \(Y=1\) | Tổng |
| --- | ---: | ---: | ---: |
| \(X=0\) | 0,45 | 0,05 | 0,50 |
| \(X=1\) | 0,05 | 0,45 | 0,50 |
| Tổng | 0,50 | 0,50 | 1,00 |

Vì \(Y\) cũng là bit công bằng nên \(H(Y)=1\) bit. Sau khi biết \(X\), xác suất của \(Y\) theo cặp \((0{,}9,0{,}1)\), do đó:

\[
\begin{aligned}
H(Y\mid X)
&=-0{,}9\log_2 0{,}9-0{,}1\log_2 0{,}1\\
&\approx0{,}4690\text{ bit},\\
I(X;Y)&=1-0{,}4690\approx0{,}5310\text{ bit}.
\end{aligned}
\]

Điều này có nghĩa rằng biết \(X\) giảm trung bình khoảng \(0{,}531\) bit bất định về \(Y\). Nếu xác suất đảo là \(0{,}5\), hai biến độc lập và mutual information bằng 0. Nếu không bao giờ đảo bit, \(Y=X\) và mutual information bằng 1 bit.

### 5.4. Tính chất hữu ích trong học biểu diễn

Giả sử mạng biến đầu vào \(X\) thành biểu diễn \(Z=f_\theta(X)\), rồi dự đoán nhãn \(Y\) từ \(Z\). Bất đẳng thức xử lý dữ liệu (*data processing inequality*) cho chuỗi Markov \(Y\rightarrow X\rightarrow Z\):

\[
\boxed{I(Y;Z)\leq I(Y;X).}
\]

Một phép xử lý \(X\) thành \(Z\) không thể tự tạo thêm thông tin về \(Y\) mà \(X\) vốn không chứa. Mục tiêu học biểu diễn thường là giữ lại **thông tin liên quan đến nhiệm vụ**, đồng thời loại bỏ thông tin gây nhiễu hoặc không cần thiết.

Khung lý thuyết **information bottleneck** có thể được viết dưới dạng mục tiêu:

\[
\min_{\theta}\ I(X;Z)-\beta I(Z;Y),
\]

với \(\beta>0\) điều chỉnh sự đánh đổi giữa nén thông tin từ \(X\) và giữ thông tin dự đoán \(Y\). Đây là mô tả khái niệm; việc ước lượng hoặc tối ưu mutual information với biểu diễn mạng nơ-ron, đặc biệt trong không gian chiều cao, có nhiều khó khăn. Không thể suy ra chất lượng biểu diễn chỉ từ một con số MI ước lượng.

Trong **contrastive learning**, mô hình có thể học cách kéo gần embedding của hai góc nhìn có liên quan và đẩy xa embedding của các mẫu khác. Một loss điển hình là:

\[
\mathcal L_{\mathrm{NCE}}
=-\frac{1}{N}\sum_{i=1}^N
\ln\frac{\exp(s(u_i,v_i)/\tau)}
{\sum_{j=1}^N\exp(s(u_i,v_j)/\tau)},
\]

với \(s\) là hàm tương đồng và \(\tau>0\) là nhiệt độ. Dưới giả định lấy mẫu cặp dương/âm phù hợp, các dạng InfoNCE nhất định tạo **cận dưới cho mutual information**. Tuy nhiên, loss này không phải phép đo MI chính xác cho mọi thiết lập; cách lấy mẫu âm, kích thước batch và quan hệ trùng lặp giữa các mẫu ảnh hưởng mạnh đến ý nghĩa thực nghiệm.

### 5.5. Dữ liệu liên tục và sai lệch ước lượng

Với biến liên tục, entropy tương ứng là **differential entropy**, dùng tích phân thay cho tổng. Differential entropy có thể âm và một số tính chất trực giác của entropy rời rạc không còn đúng nguyên vẹn. Trong khi đó, mutual information vẫn có thể định nghĩa qua KL divergence giữa mật độ đồng thời và tích các mật độ biên (khi các điều kiện cần thiết thỏa mãn).

Không nên tự ý rời rạc hóa biến liên tục thành các ô rồi khẳng định MI thu được là “giá trị thật”. Ước lượng MI từ dữ liệu hữu hạn có thể bị lệch mạnh, đặc biệt khi số ô lớn, dữ liệu thưa hoặc có nhiều chiều; các ước lượng neural cũng phụ thuộc giả định và cách tối ưu.

Khi dùng MI để **chọn đặc trưng**, chỉ ước lượng và chọn đặc trưng từ tập train trong từng fold. Nếu tính MI giữa đặc trưng và nhãn trên cả test rồi dùng nó để chọn đầu vào, việc đánh giá bị **rò rỉ nhãn kiểm thử**.

## 6. Đặt bốn đại lượng cạnh nhau

| Đại lượng | Công thức rời rạc (cơ số 2) | Câu hỏi trả lời | Đối tượng được so sánh |
| --- | --- | --- | --- |
| Entropy \(H(X)\) | \(-\sum_x p(x)\log_2 p(x)\) | \(X\) bất định đến đâu? | Một phân phối |
| Cross-entropy \(H(P,Q)\) | \(-\sum_x p(x)\log_2 q(x)\) | Dùng \(Q\) để dự đoán dữ liệu theo \(P\) tốn bao nhiêu? | Phân phối thực và dự đoán |
| KL \(D_{\mathrm{KL}}(P\Vert Q)\) | \(\sum_x p(x)\log_2\frac{p(x)}{q(x)}\) | \(Q\) sai khác \(P\) bao nhiêu theo chiều \(P\to Q\)? | Hai phân phối có thứ tự |
| Mutual information \(I(X;Y)\) | \(\sum_{x,y}p(x,y)\log_2\frac{p(x,y)}{p(x)p(y)}\) | Biết \(X\) giúp giảm bao nhiêu bất định về \(Y\)? | Phân phối đồng thời và tích biên |

Hai đẳng thức đặc biệt đáng nhớ:

\[
\boxed{H(P,Q)=H(P)+D_{\mathrm{KL}}(P\Vert Q)}
\]

và

\[
\boxed{I(X;Y)=H(Y)-H(Y\mid X)
=D_{\mathrm{KL}}(P_{XY}\Vert P_XP_Y).}
\]

Có thể nhìn các quan hệ này dưới dạng sơ đồ:

```mermaid
flowchart TD
    P["Phân phối thực P"] --> E["Entropy H(P): bất định nội tại"]
    P --> CE["Cross-entropy H(P,Q): chi phí dự đoán"]
    Q["Phân phối dự đoán Q"] --> CE
    E --> KL["KL(P || Q) = H(P,Q) - H(P)"]
    CE --> KL
    J["Phân phối đồng thời P(X,Y)"] --> MI["MI(X;Y) = KL(P(X,Y) || P(X)P(Y))"]
    M["Tích phân phối biên P(X)P(Y)"] --> MI
```

### 6.1. So sánh qua một ví dụ duy nhất

Với \(P=(0{,}8,0{,}2)\) và \(Q=(0{,}6,0{,}4)\):

| Đại lượng | Giá trị (bit) | Cách hiểu |
| --- | ---: | --- |
| \(H(P)\) | 0,7219 | Bất định vốn có của phân phối \(P\) |
| \(H(P,Q)\) | 0,8540 | Chi phí nếu dự đoán theo \(Q\) |
| \(D_{\mathrm{KL}}(P\Vert Q)\) | 0,1320 | Phần chi phí tăng thêm so với dự đoán tối ưu theo \(P\) |
| \(D_{\mathrm{KL}}(Q\Vert P)\) | 0,1510 | KL chiều ngược lại, giá trị khác |

**Không thể tính mutual information chỉ từ một phân phối \(P\) hoặc một cặp \(P,Q\) bất kỳ.** Muốn tính \(I(X;Y)\), phải có thông tin về phân phối đồng thời \(p(x,y)\), hoặc đủ dữ liệu và giả định để ước lượng nó.

## 7. Hiện thực với PyTorch và kiểm tra số liệu

### 7.1. Tính entropy, cross-entropy, KL và MI

Đoạn mã sau dùng tensor `float64` và `torch.log2` để kết quả có đơn vị **bit**. Các xác suất ví dụ đều dương, nên không cần xử lý trường hợp `0 * log(0)`. Với dữ liệu tổng quát có xác suất bằng 0, cần áp dụng đúng quy ước và kiểm tra điều kiện hỗ trợ của các phân phối.

```python
import torch

p = torch.tensor([0.8, 0.2], dtype=torch.float64)
q = torch.tensor([0.6, 0.4], dtype=torch.float64)

entropy = -(p * torch.log2(p)).sum()
cross_entropy = -(p * torch.log2(q)).sum()
kl_pq = (p * (torch.log2(p) - torch.log2(q))).sum()
kl_qp = (q * (torch.log2(q) - torch.log2(p))).sum()

assert torch.allclose(cross_entropy, entropy + kl_pq)

joint = torch.tensor(
    [[0.45, 0.05],
     [0.05, 0.45]],
    dtype=torch.float64,
)
px = joint.sum(dim=1, keepdim=True)  # [2, 1]
py = joint.sum(dim=0, keepdim=True)  # [1, 2]
independent_joint = px * py          # [2, 2]
mutual_information = (
    joint * torch.log2(joint / independent_joint)
).sum()

print(f"H(P)       = {entropy.item():.4f} bit")       # 0.7219
print(f"H(P,Q)     = {cross_entropy.item():.4f} bit") # 0.8540
print(f"KL(P||Q)   = {kl_pq.item():.4f} bit")         # 0.1320
print(f"KL(Q||P)   = {kl_qp.item():.4f} bit")         # 0.1510
print(f"I(X;Y)     = {mutual_information.item():.4f} bit")  # 0.5310
```

### 7.2. Loss phân loại ổn định từ logits

Trong huấn luyện thực tế, dùng API nhận trực tiếp **logits** để tránh tự tính `softmax` rồi `log` bằng các bước dễ mất ổn định số:

```python
import torch
import torch.nn.functional as F

# Batch có 3 mẫu, 4 lớp; mỗi dòng là logit chưa chuẩn hóa.
logits = torch.tensor(
    [[2.0, 0.0, -1.0, 0.5],
     [0.1, 0.2, 2.5, -0.7],
     [-0.5, 1.2, 0.0, 0.7]],
    requires_grad=True,
)
targets = torch.tensor([0, 2, 1], dtype=torch.long)

loss = F.cross_entropy(logits, targets)  # logarit tự nhiên, đơn vị nat
loss.backward()

print("Loss:", loss.item())
print("Gradient shape:", logits.grad.shape)  # torch.Size([3, 4])
```

Đối với phân loại nhị phân, dùng `torch.nn.BCEWithLogitsLoss` hoặc `F.binary_cross_entropy_with_logits` trên logit. Đối với KL giữa phân phối giáo viên và học sinh, có thể dùng:

```python
import torch
import torch.nn.functional as F

teacher_probs = torch.tensor([[0.8, 0.2]], dtype=torch.float64)
student_logits = torch.tensor([[0.4, 0.1]], dtype=torch.float64)
student_log_probs = F.log_softmax(student_logits, dim=-1)

# PyTorch nhận log xác suất ở input và xác suất tham chiếu ở target.
kl_nats = F.kl_div(
    student_log_probs,
    teacher_probs,
    reduction="batchmean",
)
print("KL(teacher || student), nats:", kl_nats.item())
```

**Chiều KL và đơn vị cần được kiểm tra:** với `F.kl_div(input=log_q, target=p)`, giá trị là \(D_{\mathrm{KL}}(P\Vert Q)\) theo logarit tự nhiên. `reduction="batchmean"` cộng đóng góp của các lớp rồi chia cho số phần tử batch, phù hợp khi mỗi hàng là một phân phối; `reduction="mean"` còn chia theo số lớp, nên không tương đương trực tiếp với KL của một phân phối.

## 8. Áp dụng vào thiết kế và đánh giá mô hình học sâu

### 8.1. Chọn đúng đại lượng cho đúng mục tiêu

| Tình huống thực nghiệm | Đại lượng hữu ích | Điều cần kiểm tra |
| --- | --- | --- |
| Phân loại ảnh nhiều lớp | Cross-entropy để huấn luyện; accuracy/F1 và log loss để đánh giá | Logit hay xác suất? Lệch lớp? Mẫu có cùng nguồn ảnh bị chia qua các tập? |
| Nhận dạng âm thanh hoặc tiếng nói | Cross-entropy trên nhãn/phần tử chuỗi; loss chuyên biệt như CTC nếu phù hợp | Độ dài chuỗi, căn chỉnh, WER/CER và điều kiện ghi âm |
| Mô hình ngôn ngữ dự đoán token | Token-level cross-entropy và perplexity | Chỉ tính trên token hợp lệ; cùng tokenizer và cùng tập đánh giá |
| Dự báo chuỗi thời gian có phân phối dự đoán | Negative log-likelihood hoặc cross-entropy theo giả định phân phối | Tránh nhìn trước tương lai; đánh giá độ hiệu chuẩn và sai số theo thời gian |
| Phân loại nút/cạnh trên đồ thị | Cross-entropy/BCE; KL khi cần khớp phân phối | Rò rỉ cạnh/nhãn; cách chọn mẫu âm và chia theo thời gian |
| VAE hoặc chưng cất | KL divergence với đúng phân phối và đúng chiều | Định nghĩa prior/teacher, hệ số loss, ổn định số |
| Chọn đặc trưng, học biểu diễn | Mutual information hoặc các mục tiêu xấp xỉ | Ước lượng MI có đáng tin? Có dùng nhãn test trong chọn đặc trưng? |

Một metric liên quan đến cross-entropy là **perplexity**. Nếu loss ngôn ngữ là trung bình negative log-likelihood theo token, tính bằng nat, thì:

\[
\mathrm{Perplexity}=\exp(\mathcal L_{\mathrm{token\ CE}}).
\]

Perplexity càng thấp thường càng tốt trên **cùng dữ liệu, cách token hóa và quy tắc tính loss**. Không so sánh trực tiếp perplexity của hai hệ dùng tokenizer hoặc tiền xử lý khác nhau mà không phân tích các khác biệt đó.

### 8.2. Lộ trình một thí nghiệm có thể kiểm chứng

Giả sử cần phân loại ảnh sản phẩm thành ba trạng thái `đạt`, `xước`, `nứt`:

1. **Định nghĩa nhãn và quy tắc lấy mẫu.** Nếu cùng một sản phẩm có nhiều ảnh, đặt tất cả ảnh của nó cùng một tập để kiểm tra khả năng tổng quát thật.
2. **Tạo baseline.** Huấn luyện bộ phân loại đơn giản hoặc tinh chỉnh encoder tiền huấn luyện; lưu cấu hình, seed, cách chuẩn hóa và phiên bản tập dữ liệu.
3. **Dùng cross-entropy từ logits.** Theo dõi loss của train và validation; so sánh cách chọn mô hình bằng metric phù hợp với lớp lỗi hiếm.
4. **Kiểm tra entropy dự đoán.** Entropy cao có thể báo hiệu mô hình chưa chắc chắn giữa các lớp; entropy thấp không bảo đảm dự đoán đúng. Xem thêm histogram confidence và calibration.
5. **Phân tích sai số theo nhóm.** Đánh giá riêng theo lô sản xuất, điều kiện sáng, camera và tỷ lệ lớp. Một cải thiện cross-entropy nhỏ chưa chắc tạo cải thiện hữu ích về tỷ lệ bỏ sót lỗi.
6. **Chỉ dùng KL/MI khi có mục tiêu rõ.** Nếu chưng cất từ mô hình lớn, cân nhắc KL để khớp phân phối; nếu chọn đặc trưng bằng MI, chỉ ước lượng trên train rồi kiểm tra giá trị thêm của đặc trưng trên validation/test.

Trong báo cáo nên ghi **đại lượng, công thức, chiều phân phối, cơ số log, phép gộp trên batch, dữ liệu và ranh giới chia tập**. Hai nhóm đều nói “KL giảm 0,1” nhưng một nhóm dùng nat, nhóm kia dùng bit hoặc chiều KL khác nhau thì chưa thể kết luận phương pháp nào tốt hơn.

## 9. Sai lầm thường gặp

1. **Gọi entropy là độ chính xác.** Entropy đo độ bất định của một phân phối; mô hình có thể rất tự tin nhưng sai.
2. **Đồng nhất cross-entropy với KL.** Chúng chênh nhau \(H(P)\); chỉ tối ưu tương đương theo \(Q\) khi \(P\) cố định.
3. **Hoán đổi \(P\) và \(Q\) trong KL.** KL có hướng và hai chiều có thể cho kết quả khác nhau.
4. **Quên đơn vị bit/nat.** \(\log_2\) và \(\ln\) cho các giá trị khác nhau bởi hệ số \(\ln2\).
5. **Tự tính \(\ln(\mathrm{softmax}(z))\) khi huấn luyện.** Nên dùng hàm loss ổn định tính từ logits và xử lý đúng reduction, mask.
6. **Coi mutual information là bằng chứng nhân quả.** Biến liên quan mạnh chưa chắc biến này gây ra biến kia.
7. **Ước lượng MI trên dữ liệu quá ít hoặc nhiều chiều rồi xem kết quả là chính xác.** Ước lượng bị ảnh hưởng bởi phương pháp và kích thước mẫu.
8. **Dùng dữ liệu validation/test để học biến đổi hoặc chọn đặc trưng.** Việc này làm sai ý nghĩa phép đánh giá độc lập.
9. **Chỉ nhìn loss trong huấn luyện.** Cần xem tính tổng quát, các lớp hiếm, phân phối thay đổi, hiệu chuẩn xác suất và chi phí sử dụng thực tế.

## 10. Bài tập tự kiểm tra

Hãy tính và lý giải kết quả trước khi mở phần đối chiếu.

**Bài 1 — Entropy và cross-entropy.** Với \(P=(0{,}5,0{,}5)\), \(Q=(0{,}75,0{,}25)\), hãy tính \(H(P)\), \(H(P,Q)\), \(D_{\mathrm{KL}}(P\Vert Q)\) theo bit. Kiểm tra đẳng thức nối ba đại lượng.

**Bài 2 — Chiều của KL.** Từ dữ liệu bài 1, tính \(D_{\mathrm{KL}}(Q\Vert P)\). Có bằng \(D_{\mathrm{KL}}(P\Vert Q)\) không?

**Bài 3 — Thông tin tương hỗ.** Cho hai bit \(X,Y\) độc lập, mỗi bit công bằng. Bốn cặp \((X,Y)\) đều có xác suất \(0{,}25\). Tính \(I(X;Y)\). Nếu đổi thành \(Y=X\) luôn luôn và \(X\) vẫn công bằng thì \(I(X;Y)\) bằng bao nhiêu?

**Bài 4 — Loss và dự đoán tự tin.** Với nhãn đúng \(y=1\), một mô hình nhị phân dự đoán \(q(1)=0{,}8\); mô hình khác dự đoán \(q(1)=0{,}2\). Tính BCE từng mô hình theo nat và giải thích vì sao chỉ số accuracy trên một mẫu chưa mô tả đầy đủ mức độ sai.

**Bài 5 — Kiểm soát rò rỉ.** Một nhóm ước lượng MI giữa 200 đặc trưng cảm biến và nhãn sự cố trên **toàn bộ dữ liệu**, chọn 10 đặc trưng có MI cao nhất rồi chia train/test. Hãy chỉ ra vấn đề và đề xuất thứ tự thao tác đúng.

### Đáp án tự đối chiếu

**Bài 1:**

\[
\begin{aligned}
H(P)&=1\text{ bit},\\
H(P,Q)&=-\tfrac12\log_2(0{,}75)-\tfrac12\log_2(0{,}25)
\approx1{,}2075\text{ bit},\\
D_{\mathrm{KL}}(P\Vert Q)&\approx0{,}2075\text{ bit}.
\end{aligned}
\]

Và \(1+0{,}2075\approx1{,}2075\), đúng bằng \(H(P,Q)\) sau làm tròn.

**Bài 2:**

\[
D_{\mathrm{KL}}(Q\Vert P)
=0{,}75\log_2(1{,}5)+0{,}25\log_2(0{,}5)
\approx0{,}1887\text{ bit}.
\]

Khác \(0{,}2075\) bit ở chiều ngược lại.

**Bài 3:** Nếu độc lập, \(I(X;Y)=0\) bit. Nếu \(Y=X\) và \(X\) công bằng, \(H(Y)=1\), \(H(Y\mid X)=0\), do đó \(I(X;Y)=1\) bit.

**Bài 4:** Với \(q(1)=0{,}8\), BCE là \(-\ln0{,}8\approx0{,}2231\) nat. Với \(q(1)=0{,}2\), BCE là \(-\ln0{,}2\approx1{,}6094\) nat. Mô hình thứ nhất dự đoán đúng khi dùng ngưỡng \(0{,}5\), mô hình thứ hai sai; cross-entropy đồng thời đo cả độ tự tin của xác suất được gán cho kết quả thực.

**Bài 5:** Việc chọn đặc trưng trước khi chia tập đã sử dụng nhãn test để quyết định mô hình, gây **data leakage**. Cần chia dữ liệu theo thời gian/thiết bị thích hợp trước, tính MI và chọn đặc trưng **chỉ trên tập train** (trong mỗi fold khi cross-validation), chọn siêu tham số bằng validation và báo cáo một lần trên test độc lập.

---

Từ bốn đại lượng này, người học có thể giải thích vì sao cross-entropy là loss phổ biến trong phân loại, vì sao KL xuất hiện trong mô hình sinh và chưng cất, và vì sao mutual information hữu ích khi nghiên cứu quan hệ giữa dữ liệu và biểu diễn học được. Khi chuyển sang thực nghiệm, hãy luôn giữ rõ **phân phối nào là tham chiếu, phân phối nào được dự đoán, đơn vị đo là gì và dữ liệu nào được phép dùng để tối ưu**.
