# Maximum likelihood, maximum a posteriori và suy luận thống kê

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **xác suất**, **mật độ xác suất**, **likelihood**, **log-likelihood**, **prior** và **posterior**.
2. Thiết lập và tính ước lượng **maximum likelihood estimation (MLE)** và **maximum a posteriori (MAP)** cho những mô hình xác suất đơn giản.
3. Giải thích vì sao cross-entropy, binary cross-entropy và mean squared error thường xuất hiện khi huấn luyện mạng nơ-ron, cùng giả định xác suất nằm sau chúng.
4. Chứng minh mối liên hệ giữa MAP và điều chuẩn L2, đồng thời hiểu giới hạn của cách diễn giải này.
5. Phân biệt **ước lượng điểm** với **suy luận về độ bất định**; lựa chọn phương pháp đánh giá đáng tin cậy khi dữ liệu có phụ thuộc, mất cân bằng hoặc dịch chuyển phân phối.
6. Áp dụng tư duy thống kê vào thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị.

Bài học thuộc chương **Toán học nền tảng** của module **AI_DEEP_LEARNING**. Trong module này, người học thiết kế, huấn luyện và đánh giá mạng nơ-ron trên nhiều loại dữ liệu, so sánh kiến trúc, phương pháp học biểu diễn và tối ưu hóa bằng kết quả thực nghiệm. MLE và MAP giúp giải thích *mô hình đang cố học điều gì*; suy luận thống kê giúp giải thích *mức độ tin cậy của những gì đã học và đã đánh giá*.

## 1. Từ mô hình xác suất đến likelihood

### 1.1. Một mô hình thống kê mô tả điều gì?

Giả sử \(D=\{(x_i,y_i)\}_{i=1}^{n}\) là dữ liệu quan sát và \(\theta\) là tập tham số cần học. Đối với một tác vụ dự đoán có giám sát, ta có thể đặt mô hình:

\[
p(y\mid x,\theta).
\]

Ký hiệu này diễn tả phân phối của kết quả \(y\) khi biết đầu vào \(x\) và tham số \(\theta\). Với phân loại, mô hình trả xác suất các lớp; với dự báo liên tục, mô hình có thể trả kỳ vọng và phương sai; với sinh văn bản, mô hình trả phân phối token tiếp theo.

Nếu đang mô hình hóa bản thân dữ liệu, ta có thể sử dụng \(p(x\mid\theta)\), chẳng hạn trong density estimation hoặc mô hình sinh. Vì thế, **MLE/MAP là nguyên lý ước lượng tham số**, không bị giới hạn ở một kiến trúc mạng cụ thể.

Để đơn giản hóa, trước hết giả sử các mẫu độc lập và có cùng phân phối (**i.i.d.**). Khi đó, likelihood của dữ liệu có giám sát, với các \(x_i\) đã cho, là:

\[
\mathcal{L}(\theta;D)
=p(D\mid\theta)
=\prod_{i=1}^{n}p(y_i\mid x_i,\theta).
\]

Trong công thức trên, \(p(D\mid\theta)\) được dùng như cách viết gọn cho likelihood **có điều kiện theo các đầu vào quan sát**. Cần điều chỉnh phép phân tích thành tích nếu các quan sát phụ thuộc theo thời gian, cùng người nói, cùng bệnh nhân hoặc cùng đồ thị.

### 1.2. Xác suất khác likelihood ở điểm nào?

Khi **cố định tham số** \(\theta\), xác suất \(p(D\mid\theta)\) mô tả khả năng quan sát dữ liệu dưới mô hình. Khi **cố định dữ liệu** \(D\), cùng biểu thức đó được xem là **hàm likelihood theo tham số**: \(\mathcal{L}(\theta;D)\).

Ví dụ, tung đồng xu với xác suất ngửa là \(q\). Nếu quan sát 7 lần ngửa trong 10 lần tung có phân biệt từng kết quả:

\[
\mathcal{L}(q;D)=q^7(1-q)^3,\qquad 0\le q\le1.
\]

Hàm này nói mức độ phù hợp tương đối của các giá trị \(q\) với chuỗi kết quả đã quan sát. Nó **không phải phân phối xác suất trên \(q\)** và không nhất thiết tích phân bằng 1 theo \(q\). Nếu chỉ quan tâm sự kiện "có đúng 7 lần ngửa trong 10 lần", likelihood có thêm hệ số tổ hợp \(\binom{10}{7}\), nhưng hệ số không phụ thuộc \(q\), nên không đổi vị trí đạt cực đại.

Đối với biến liên tục, các biểu thức \(p(y\mid\theta)\) thường là **mật độ xác suất**, không phải xác suất của đúng một giá trị; mật độ có thể lớn hơn 1. Cần hiểu đúng điều này trước khi diễn giải "likelihood cao".

### 1.3. Vì sao dùng log-likelihood?

Tích của nhiều xác suất nhỏ dễ bị **underflow** khi tính bằng máy tính. Logarithm biến phép nhân thành phép cộng và là hàm tăng nghiêm ngặt:

\[
\ell(\theta;D)
=\log\mathcal{L}(\theta;D)
=\sum_{i=1}^{n}\log p(y_i\mid x_i,\theta).
\]

Do \(\log\) tăng đơn điệu, tối đa hóa likelihood tương đương tối đa hóa log-likelihood. Trong huấn luyện mạng nơ-ron, người ta thường **tối thiểu hóa negative log-likelihood (NLL)**:

\[
\operatorname{NLL}(\theta)
=-\sum_{i=1}^{n}\log p(y_i\mid x_i,\theta).
\]

Chia cho \(n\) cho ra **mean NLL**, thường thuận tiện khi so sánh batch và viết code. Chia bởi một hằng số dương không thay đổi nghiệm cực trị khi không có thêm các hạng phụ thuộc tham số; khi thêm điều chuẩn, cần giữ đúng tỷ lệ trọng số giữa các hạng.

## 2. Maximum likelihood estimation (MLE)

**MLE** chọn tham số làm dữ liệu quan sát có likelihood lớn nhất:

\[
\boxed{\hat\theta_{\mathrm{MLE}}
=\underset{\theta\in\Theta}{\operatorname{argmax}}\;
p(D\mid\theta)
=\underset{\theta\in\Theta}{\operatorname{argmin}}\;
\operatorname{NLL}(\theta).}
\]

MLE xem \(\theta\) là **tham số cố định nhưng chưa biết**. MLE tự nó không gán phân phối xác suất hậu nghiệm cho tham số. Việc chọn nghiệm có thể dựa vào đạo hàm giải tích, thuật toán tối ưu số hoặc gradient descent.

### 2.1. Ví dụ Bernoulli: ước lượng xác suất đồng xu ngửa

Giả sử \(X_i\in\{0,1\}\), \(X_i\sim\operatorname{Bernoulli}(q)\), độc lập, và quan sát \(k\) lần ngửa trong \(n\) lần tung. Khi đó:

\[
\ell(q)=k\log q+(n-k)\log(1-q).
\]

Với \(0<k<n\), lấy đạo hàm:

\[
\frac{d\ell}{dq}
=\frac{k}{q}-\frac{n-k}{1-q}=0
\quad\Longrightarrow\quad
\boxed{\hat q_{\mathrm{MLE}}=\frac{k}{n}}.
\]

Đạo hàm bậc hai âm trong khoảng \(0<q<1\), nên đây là cực đại. Nếu \(k=0\) hoặc \(k=n\), nghiệm nằm ở **biên** \(q=0\) hoặc \(q=1\).

Với \(k=7,n=10\), MLE là \(0{,}7\). Đây là lựa chọn phù hợp nhất với dữ liệu **theo mô hình Bernoulli đã giả định**, chứ không phải bằng chứng rằng xác suất thật chắc chắn bằng \(0{,}7\).

### 2.2. Ví dụ Gaussian: vì sao trung bình và MSE xuất hiện?

Giả sử \(x_1,\ldots,x_n\) độc lập và cùng phân phối \(\mathcal N(\mu,\sigma^2)\), với \(\sigma^2\) đã biết. Log-likelihood theo \(\mu\) là:

\[
\ell(\mu)
=-\frac{n}{2}\log(2\pi\sigma^2)
-\frac{1}{2\sigma^2}\sum_{i=1}^{n}(x_i-\mu)^2.
\]

Các hằng số không phụ thuộc \(\mu\) có thể bỏ khi tối ưu. Do đó:

\[
\hat\mu_{\mathrm{MLE}}
=\underset{\mu}{\operatorname{argmin}}
\sum_{i=1}^{n}(x_i-\mu)^2
=\bar x.
\]

Nếu cả phương sai cũng chưa biết, MLE phương sai theo mô hình chuẩn là
\(\hat\sigma_{\mathrm{MLE}}^2=n^{-1}\sum_i(x_i-\bar x)^2\).
Nó khác ước lượng phương sai mẫu không chệch quen thuộc có mẫu số \(n-1\). **MLE không đồng nghĩa với ước lượng không chệch trong mẫu hữu hạn**.

### 2.3. Những giả định và giới hạn của MLE

- **Phụ thuộc vào mô hình:** Nếu phân phối nhiễu sai, MLE tìm tham số tốt nhất *trong họ mô hình đã chọn*, không tự sửa giả định sai.
- **Có thể quá khớp:** Với mô hình nhiều tham số và ít dữ liệu, likelihood train cao có thể đi kèm lỗi lớn trên dữ liệu chưa thấy.
- **Nghiệm có thể không duy nhất:** Nhiều cách gán trọng số mạng nơ-ron khác nhau có thể tạo cùng hàm dự đoán; cực trị cũng có thể khó tìm bằng tối ưu số.
- **Không cho ngay độ bất định:** Một giá trị \(\hat\theta_{\mathrm{MLE}}\) không mô tả trực tiếp khoảng giá trị hợp lý của tham số hay mức bất định khi dự đoán.
- **Điều kiện độc lập cần kiểm tra:** Các cửa sổ dự báo chồng lấn, nút trên cùng đồ thị và những đoạn thu âm từ cùng phiên thường có tương quan.

## 3. Maximum a posteriori (MAP): thêm thông tin trước khi quan sát dữ liệu

Trong cách tiếp cận Bayes, ta mô tả độ bất định của tham số bằng một phân phối **prior** \(p(\theta)\). Sau khi thấy dữ liệu \(D\), định lý Bayes cho:

\[
\boxed{
p(\theta\mid D)
=\frac{p(D\mid\theta)p(\theta)}{p(D)}
},\qquad
p(D)=\int p(D\mid\theta)p(\theta)\,d\theta.
\]

Các thành phần:

| Thuật ngữ | Biểu thức | Ý nghĩa |
|---|---|---|
| **Likelihood** | \(p(D\mid\theta)\) | Mức độ phù hợp của tham số với dữ liệu quan sát. |
| **Prior** | \(p(\theta)\) | Tri thức/ràng buộc về tham số trước khi dùng tập dữ liệu đang xét. |
| **Evidence** (marginal likelihood) | \(p(D)\) | Hằng số chuẩn hóa posterior, tích phân qua mọi tham số; có vai trò trong so sánh mô hình Bayes. |
| **Posterior** | \(p(\theta\mid D)\) | Phân phối tham số sau khi kết hợp prior và likelihood. |

**MAP** chọn **mode** của posterior, tức vị trí posterior đạt giá trị lớn nhất:

\[
\begin{aligned}
\hat\theta_{\mathrm{MAP}}
&=\underset{\theta}{\operatorname{argmax}}\;
p(\theta\mid D)\\
&=\underset{\theta}{\operatorname{argmax}}\;
\big[\log p(D\mid\theta)+\log p(\theta)\big]\\
&=\underset{\theta}{\operatorname{argmin}}\;
\big[-\log p(D\mid\theta)-\log p(\theta)\big].
\end{aligned}
\]

Evidence không phụ thuộc \(\theta\) nên có thể bỏ **khi tìm MAP với mô hình và prior cố định**. Không được tùy tiện bỏ evidence nếu mục tiêu là tính xác suất posterior chuẩn hóa hoặc so sánh các giả thuyết mô hình bằng Bayes factor.

Nếu prior hằng trong miền tham số khả thi, MLE và MAP có thể trùng nhau. Với prior không phẳng, MAP cân bằng giữa **phù hợp dữ liệu** và **thiên hướng do prior quy định**. Prior không thay thế dữ liệu; prior quá mạnh hoặc sai có thể tạo lệch lớn khi dữ liệu ít.

### 3.1. Tính tay: prior Beta và likelihood Bernoulli

Với xác suất ngửa \(q\), chọn prior \(\operatorname{Beta}(\alpha,\beta)\):

\[
p(q)\propto q^{\alpha-1}(1-q)^{\beta-1},\qquad 0<q<1.
\]

Khi thấy \(k\) lần ngửa trong \(n\) phép thử độc lập, nhân prior với likelihood Bernoulli cho:

\[
p(q\mid D)\propto
q^{k+\alpha-1}(1-q)^{n-k+\beta-1}.
\]

Suy ra **posterior**:

\[
\boxed{q\mid D\sim
\operatorname{Beta}(\alpha+k,\;\beta+n-k).}
\]

Nếu \(\alpha+k>1\) và \(\beta+n-k>1\), mode ở bên trong \((0,1)\) và:

\[
\hat q_{\mathrm{MAP}}
=\frac{k+\alpha-1}{n+\alpha+\beta-2}.
\]

Ví dụ: prior \(\operatorname{Beta}(2,2)\) tương đối ưu tiên các giá trị gần \(0{,}5\), rồi quan sát 7 lần ngửa/10 lần tung.

| Đại lượng | Phép tính | Kết quả |
|---|---|---:|
| **MLE** | \(7/10\) | \(0{,}7000\) |
| **Posterior** | \(\operatorname{Beta}(2+7,2+3)\) | \(\operatorname{Beta}(9,5)\) |
| **MAP** | \((9-1)/(9+5-2)=8/12\) | \(0{,}6667\) |
| **Posterior mean** | \(9/(9+5)=9/14\) | \(0{,}6429\) |

**Không nhầm ba đại lượng:** MLE tối đa hóa likelihood, MAP là mode của posterior, còn posterior mean là kỳ vọng của toàn bộ posterior. Ngay trong ví dụ đơn giản, ba con số đã khác nhau. Đối với một posterior lệch hoặc nhiều đỉnh, độ khác biệt có thể lớn.

Khi số phép thử tăng và dữ liệu có đủ thông tin dưới các điều kiện chính quy, ảnh hưởng của prior thường giảm tương đối so với likelihood. Tuy vậy, điều này không được bảo đảm nếu mô hình không nhận dạng được tham số, prior loại trừ giá trị đúng hoặc dữ liệu có phụ thuộc nghiêm trọng.

### 3.2. Ví dụ Gaussian: MAP như phép kéo về prior

Giả sử \(x_i\mid\mu\sim\mathcal N(\mu,\sigma^2)\) độc lập, biết \(\sigma^2\), còn prior \(\mu\sim\mathcal N(\mu_0,\tau^2)\). Posterior cũng là Gaussian:

\[
V_{\mathrm{post}}
=\left(\frac{n}{\sigma^2}+\frac{1}{\tau^2}\right)^{-1},
\]

\[
\mu_{\mathrm{post}}
=V_{\mathrm{post}}\left(
\frac{n\bar x}{\sigma^2}+\frac{\mu_0}{\tau^2}
\right).
\]

Vì posterior là Gaussian, **MAP = posterior mean** và bằng \(\mu_{\mathrm{post}}\). Đây là trung bình có trọng số giữa \(\bar x\) và \(\mu_0\), trong đó trọng số dựa trên **precision** (nghịch đảo phương sai). Prior có \(\tau^2\) nhỏ kéo kết quả mạnh hơn về \(\mu_0\); càng có nhiều quan sát độc lập và đáng tin, dữ liệu càng có ảnh hưởng.

## 4. Mối liên hệ giữa MLE/MAP và hàm mất mát của deep learning

Trong nhiều mạng nơ-ron, kiến trúc tạo ra logits, trung bình hoặc các tham số của một phân phối. Chọn **likelihood** sẽ xác định **negative log-likelihood** cần tối thiểu hóa. Vì vậy, loss không đơn thuần là một công thức tùy ý: nó thường ngầm chứa giả định về cơ chế sinh nhãn và loại sai số.

### 4.1. Phân loại nhị phân: Bernoulli và binary cross-entropy

Cho một logit \(z=f_\theta(x)\) và xác suất nhãn dương
\(p=\sigma(z)=1/(1+e^{-z})\). Likelihood cho \(y\in\{0,1\}\) là:

\[
p(y\mid x,\theta)=p^y(1-p)^{1-y}.
\]

Lấy âm log:

\[
\boxed{
\operatorname{BCE}(y,p)
=-[y\log p+(1-y)\log(1-p)].
}
\]

Tối thiểu hóa BCE tương ứng với MLE của mô hình Bernoulli có điều kiện. Trong tính toán, nên dùng hàm nhận **logit trực tiếp** như `BCEWithLogitsLoss`, vì nó kết hợp sigmoid và phép lấy log ổn định số hơn.

### 4.2. Phân loại một trong \(K\) lớp: categorical và cross-entropy

Mạng xuất các logits \(z_1,\ldots,z_K\). Softmax chuyển chúng thành xác suất:

\[
p_\theta(y=k\mid x)
=\frac{e^{z_k}}{\sum_{j=1}^{K}e^{z_j}}.
\]

Nếu nhãn đúng là lớp \(c\), negative log-likelihood là:

\[
\boxed{
\operatorname{CE}(z,c)
=-\log p_\theta(y=c\mid x)
=-z_c+\log\sum_{j=1}^{K}e^{z_j}.
}
\]

Đây chính là **cross-entropy loss** thông dụng trong phân loại ảnh, văn bản và nhiều loại nút đồ thị. Trong PyTorch, `CrossEntropyLoss` nhận logits và nhãn dạng chỉ số lớp; thường không áp dụng softmax trước khi gọi loss.

### 4.3. Hồi quy: Gaussian, MSE và độ bất định

Giả sử mô hình dự đoán trung bình \(\mu_\theta(x)\) và nhiễu có phân phối Gaussian với **phương sai cố định đã biết** \(\sigma^2\):

\[
y\mid x,\theta\sim\mathcal N(\mu_\theta(x),\sigma^2).
\]

NLL của một quan sát là:

\[
-\log p(y\mid x,\theta)
=\frac{(y-\mu_\theta(x))^2}{2\sigma^2}
+\frac12\log(2\pi\sigma^2).
\]

Khi \(\sigma^2\) cố định và dùng cùng đơn vị nhãn, cực tiểu hóa NLL tương đương cực tiểu hóa **MSE**. Nếu thay Gaussian bằng phân phối Laplace với scale cố định, NLL tương ứng với **MAE** (bỏ các hằng số và hệ số dương không ảnh hưởng nghiệm).

Nếu mạng đồng thời dự đoán cả \(\mu_\theta(x)\) và phương sai \(\sigma_\theta^2(x)\), phải giữ hạng \(\log\sigma_\theta^2(x)\):

\[
\operatorname{NLL}(x,y)
=\frac{(y-\mu_\theta(x))^2}{2\sigma_\theta^2(x)}
+\frac12\log\sigma_\theta^2(x)
+\frac12\log(2\pi).
\]

Nếu bỏ hạng log phương sai, mạng có thể tăng phương sai vô hạn để làm hạng sai số gần bằng 0. Do đó **học độ bất định** đòi hỏi một hàm mất mát xác suất hoàn chỉnh, cùng các biện pháp ổn định số.

### 4.4. Không phải loss nào cũng là NLL theo cùng một giả định

| Bài toán | Mô hình xác suất/giả định thường dùng | NLL hoặc loss liên hệ |
|---|---|---|
| Phân loại hai lớp | Bernoulli cho nhãn. | Binary cross-entropy. |
| Phân loại đúng một trong nhiều lớp | Categorical và softmax. | Multiclass cross-entropy. |
| Hồi quy sai số Gaussian, phương sai cố định | \(y=\mu_\theta(x)+\varepsilon\), \(\varepsilon\sim\mathcal N(0,\sigma^2)\). | MSE tương đương NLL đến hằng số và hệ số. |
| Hồi quy nhiễu Laplace, scale cố định | Sai số có đuôi nặng hơn Gaussian. | MAE tương đương NLL đến hằng số và hệ số. |
| Dự đoán phân phối biến liên tục | Mạng xuất tham số phân phối và độ phân tán. | Gaussian NLL hoặc likelihood thích hợp với biến đích. |
| Mô hình ngôn ngữ tự hồi quy | Xác suất token tiếp theo có điều kiện theo token trước. | Tổng cross-entropy/NLL theo token được tính hợp lệ. |
| Nhận dạng chuỗi chưa biết căn chỉnh | Lấy tổng xác suất trên các căn chỉnh có thể có. | CTC loss trong những bài toán phù hợp. |

Các mục tiêu như focal loss, contrastive loss, triplet loss, margin loss hoặc một số loss phục vụ xếp hạng có thể đóng vai trò **hàm mục tiêu học tập** mà không phải NLL của mô hình xác suất đơn giản đang xét. Khi chọn loss, cần nêu rõ biến đích, mô hình đầu ra, giả định phân phối và metric đánh giá, thay vì mặc định mọi loss đều là MLE.

## 5. Vì sao MAP liên quan đến regularization?

Từ công thức MAP:

\[
\hat\theta_{\mathrm{MAP}}
=\operatorname*{argmin}_\theta
\left[
-\log p(D\mid\theta)-\log p(\theta)
\right].
\]

Giả sử trọng số \(w\in\mathbb R^d\) có prior Gaussian đẳng hướng:

\[
w\sim\mathcal N(0,\tau^2 I).
\]

Khi đó:

\[
-\log p(w)
=\frac{1}{2\tau^2}\|w\|_2^2+C,
\]

với \(C\) không phụ thuộc \(w\). Do đó, **MAP với prior Gaussian trên trọng số** trở thành bài toán tối ưu:

\[
\boxed{
\hat w_{\mathrm{MAP}}
=\operatorname*{argmin}_w
\left[
\sum_{i=1}^{n}-\log p(y_i\mid x_i,w)
+\frac{1}{2\tau^2}\|w\|_2^2
\right],
}
\]

nếu các mẫu độc lập có điều kiện theo \(w\), và các tham số khác đã được cố định hoặc xử lý nhất quán.

Nếu loss dữ liệu được **lấy trung bình theo \(n\)**, cùng bài toán phải viết:

\[
\boxed{
J(w)
=\frac1n\sum_{i=1}^{n}
[-\log p(y_i\mid x_i,w)]
+\frac{1}{2n\tau^2}\|w\|_2^2.
}
\]

Đây là chi tiết quan trọng: **hệ số điều chuẩn thay đổi theo cách lấy tổng hay trung bình loss**. Không nên tùy tiện chuyển từ total NLL sang mean NLL mà giữ nguyên hệ số prior.

### 5.1. Prior Gaussian, Laplace và lựa chọn điều chuẩn

| Giả định prior trên trọng số | Âm log prior (bỏ hằng số) | Kiểu điều chuẩn |
|---|---|---|
| \(w_j\sim\mathcal N(0,\tau^2)\), độc lập. | \(\frac{1}{2\tau^2}\sum_jw_j^2\). | L2, ưu tiên trọng số nhỏ theo dạng bình phương. |
| \(w_j\sim\operatorname{Laplace}(0,b)\), độc lập. | \(\frac{1}{b}\sum_j|w_j|\). | L1, có thể thúc đẩy nghiệm thưa. |
| \(w_j\sim\mathcal N(\mu_j,\tau_j^2)\). | \(\sum_j\frac{(w_j-\mu_j)^2}{2\tau_j^2}\). | Co trọng số về giá trị/thang riêng cho từng thành phần. |

Hệ số điều chuẩn nhỏ tương ứng với prior rộng hơn và cho phép trọng số lệch khỏi tâm prior nhiều hơn. Hệ số lớn thường co trọng số mạnh hơn, có thể giảm variance nhưng tăng bias. Độ mạnh phù hợp cần được chọn bằng validation và cân nhắc kiến thức miền.

**Các giới hạn của phép liên hệ MAP–L2:**

- Một penalty L2 tương đương âm log của prior Gaussian **theo cách tham số hóa và phân phối prior đã chọn**, chứ không bảo đảm posterior Gaussian.
- MAP là **một điểm cực đại của mật độ posterior**, không phải mô tả đầy đủ độ bất định. Với mạng nhiều tham số, posterior có thể đa đỉnh hoặc những hướng gần như không nhận dạng được.
- Vị trí mode của **mật độ** phụ thuộc phép đổi biến; MAP của trọng số không nhất thiết bất biến khi tái tham số hóa phi tuyến.
- Trong thực hành, weight decay với **AdamW** được tách khỏi bước cập nhật gradient của loss. Vì vậy, không nên mặc định mọi thiết lập AdamW với weight decay đều đúng bằng nghiệm MAP của một mục tiêu NLL + L2 xác định. Muốn kiểm tra diễn giải MAP, hãy viết rõ penalty và cách tối ưu của nó.
- Data augmentation, dropout và early stopping đều có thể giúp tổng quát hóa, nhưng không tự động tương đương với một prior Gaussian cố định trên toàn bộ tham số.

## 6. Suy luận thống kê: ngoài một con số ước lượng

MLE và MAP trả về **point estimate**. Suy luận thống kê còn đặt các câu hỏi: *Ước lượng dao động bao nhiêu nếu quan sát lại dữ liệu? Độ bất định dự đoán là bao nhiêu? Kết luận có ổn định trên tập mới không?*

### 6.1. Điểm ước lượng, khoảng tin cậy và khoảng xác suất hậu nghiệm

**Theo thống kê tần suất (frequentist):**

- Tham số \(\theta\) được xem là cố định, dữ liệu là ngẫu nhiên theo một cơ chế lấy mẫu.
- Ước lượng MLE \(\hat\theta\) có phân phối lấy mẫu khi lặp lại thí nghiệm.
- **Khoảng tin cậy 95% (confidence interval)** là khoảng được tạo bởi một thủ tục mà, dưới các giả định của thủ tục, có độ bao phủ 95% khi lặp lại thí nghiệm nhiều lần. Không diễn giải nó thành xác suất hậu nghiệm 95% rằng một \(\theta\) cố định nằm trong khoảng cụ thể đã quan sát.

**Theo Bayes:**

- Mô hình mô tả độ bất định về tham số bằng phân phối \(p(\theta\mid D)\).
- **Khoảng credible 95%** là miền chứa 95% xác suất posterior, có điều kiện theo dữ liệu, likelihood và prior đã chọn.
- Hai khoảng có thể gần nhau trong một số trường hợp và khác nhau đáng kể khi ít dữ liệu, prior mạnh, mô hình phi chính quy hoặc phân phối hậu nghiệm lệch.

Ví dụ, nếu đo độ chính xác phân loại bằng tỷ lệ đúng \(\hat p\) trên \(n\) quan sát **độc lập**, sai số chuẩn xấp xỉ theo mô hình nhị thức là:

\[
\operatorname{SE}(\hat p)\approx
\sqrt{\frac{\hat p(1-\hat p)}{n}}.
\]

Công thức này chỉ là xấp xỉ; với tập nhỏ hoặc tỷ lệ gần 0/1, khoảng Wilson hay phương pháp phù hợp thường tốt hơn khoảng chuẩn đơn giản. Đặc biệt, nếu nhiều ảnh từ một người, nhiều đoạn từ cùng bản ghi hoặc nhiều nút từ cùng đồ thị, **\(n\) không thể luôn xem là số quan sát độc lập**: sai số chuẩn ngây thơ có thể quá nhỏ.

### 6.2. Độ bất định của tham số khác độ bất định trong quan sát

Khi dự đoán \(y_*\) cho một đầu vào mới \(x_*\), suy luận Bayes đầy đủ sử dụng **posterior predictive distribution**:

\[
\boxed{
p(y_*\mid x_*,D)
=\int p(y_*\mid x_*,\theta)
p(\theta\mid D)\,d\theta.
}
\]

Trong khi đó, cách **plug-in** dùng MLE hoặc MAP chỉ đưa một bộ tham số đã ước lượng vào mô hình:

\[
p(y_*\mid x_*,\hat\theta_{\mathrm{MLE/MAP}}).
\]

Hai cách không tương đương vì posterior predictive trung bình hóa dự đoán qua **nhiều giá trị tham số** theo posterior. Đây là điểm mấu chốt khi cần định lượng độ bất định.

Có thể phân biệt tương đối hai nguồn bất định:

1. **Aleatoric uncertainty:** Sự ngẫu nhiên hoặc nhiễu vốn có của kết quả ngay cả khi biết mô hình; ví dụ hai bản ghi cùng đặc trưng có thể cho đầu ra khác nhau vì nhiễu cảm biến.
2. **Epistemic uncertainty:** Độ bất định do thiếu dữ liệu hoặc thiếu hiểu biết về tham số/mô hình; thường có thể giảm khi có thêm dữ liệu phù hợp.

Đối với hồi quy, một mô hình chỉ trả \(\mu_\theta(x)\) không tự cung cấp khoảng dự đoán. Để dự đoán khoảng có căn cứ, cần mô hình hóa nhiễu và/hoặc độ bất định tham số, sau đó kiểm chứng **coverage** của khoảng trên dữ liệu chưa thấy. Deep ensemble, biến phân, Laplace approximation và các phương pháp gần đúng khác có thể hữu ích nhưng **không mặc nhiên cho posterior chính xác**.

### 6.3. Đánh giá độ tin cậy của dự đoán xác suất

Một mô hình cho xác suất 0,9 không nhất thiết đúng trong 90% trường hợp nếu mô hình **chưa được hiệu chuẩn**. **Calibration** hỏi: trong các dự đoán có mức tin cậy gần 0,9, tỷ lệ đúng thực tế có gần 90% không?

Khi dùng MLE/MAP cho phân loại, nên kiểm tra thêm:

- **Log loss/NLL** trên dữ liệu chưa thấy: phạt dự đoán tự tin nhưng sai.
- **Brier score** đối với dự đoán nhị phân: bình phương sai số giữa xác suất và nhãn 0/1.
- **Reliability diagram** hoặc sai số hiệu chuẩn phù hợp: so tỷ lệ đúng với xác suất dự báo.
- **Precision, recall, F1, PR-AUC** khi lớp hiếm quan trọng: log loss thấp chưa bảo đảm mọi chỉ số vận hành tốt.
- **Hiệu chuẩn theo nhóm và theo thời gian** nếu phân phối người dùng, thiết bị hoặc dữ liệu có thể thay đổi.

Đánh giá test chỉ phản ánh tốt môi trường triển khai khi tập test đại diện cho dữ liệu tương lai và được giữ độc lập với quá trình chọn mô hình/siêu tham số.

### 6.4. Suy luận phụ thuộc vào cách thu thập mẫu

Trong thống kê, không thể rút kết luận đáng tin từ một likelihood đúng hình thức nếu thiết kế lấy mẫu không phù hợp:

- **Ảnh:** Nhiều ảnh cùng vật thể hoặc cùng người có thể gần như trùng lặp.
- **Âm thanh:** Nhiều đoạn cùng bản ghi hoặc người nói không tạo thành các quan sát hoàn toàn độc lập.
- **Văn bản:** Các phiên bản sao chép của cùng tài liệu và ví dụ cùng nguồn có phụ thuộc.
- **Chuỗi thời gian:** Cửa sổ chồng lấn và tự tương quan vi phạm i.i.d.; chia ngẫu nhiên có thể làm lộ tương lai.
- **Đồ thị:** Nhãn hoặc đặc trưng của nút có liên hệ qua cạnh, có thể phụ thuộc trực tiếp vào các nút khác.

Với các tình huống này, cần lựa chọn **likelihood có cấu trúc phụ thuộc** khi có thể, hoặc thiết kế chia tập và phương pháp ước lượng độ bất định theo **nhóm**, **chuỗi thời gian**, **đơn vị độc lập** hay **đơn vị đồ thị** phù hợp. Bootstrap theo từng quan sát riêng lẻ có thể cho khoảng sai nếu sự phụ thuộc trong dữ liệu bị bỏ qua.

## 7. Áp dụng MLE, MAP và suy luận thống kê cho các dạng deep learning

| Dữ liệu và tác vụ | Likelihood hoặc mục tiêu huấn luyện có thể dùng | Vấn đề thống kê cần xem xét |
|---|---|---|
| **Ảnh: phân loại lỗi sản phẩm** | Categorical likelihood; CE/NLL, có thể kèm prior/penalty trên trọng số. | Chia theo lô/máy khi cần; mất cân bằng nhãn; uncertainty và calibration trên ảnh từ thiết bị mới. |
| **Âm thanh: phát hiện sự kiện** | Bernoulli cho mỗi nhãn sự kiện; BCE cho đa nhãn. | Giữ đoạn cùng phiên đúng nhóm; nhiễu nền và khác biệt thiết bị; độ tin cậy của xác suất. |
| **Văn bản: dự đoán token** | \(p_\theta(w_t\mid w_{<t})\), NLL theo token và theo chuỗi. | Quan hệ phụ thuộc giữa token; không giả định token i.i.d.; chú ý trùng tài liệu và dịch chuyển chủ đề. |
| **Chuỗi thời gian: dự báo giá trị** | Gaussian/Laplace hoặc likelihood có điều kiện theo lịch sử \(p(y_{t+h}\mid y_{\le t},x_{\le t},\theta)\). | Không dùng biến tương lai; đánh giá theo horizon, giai đoạn và coverage của khoảng dự báo. |
| **Đồ thị: dự đoán nhãn nút/cạnh** | Categorical/Bernoulli trên đầu ra GNN hoặc mô hình đồ thị xác suất. | Phụ thuộc qua cạnh; thông tin nào thực sự có sẵn lúc suy luận; chia train/test đúng mục tiêu node/edge/graph. |

**Với mô hình ngôn ngữ tự hồi quy**, không cần giả định các token độc lập. Quy tắc chuỗi cho:

\[
p_\theta(w_1,\ldots,w_T)
=\prod_{t=1}^{T}p_\theta(w_t\mid w_1,\ldots,w_{t-1}),
\]

và log-likelihood là tổng log-xác suất của các token **có điều kiện theo ngữ cảnh trước đó**. Vì vậy, cross-entropy theo token xuất hiện từ một phép phân tích xác suất hợp lệ của cả chuỗi, dù các token phụ thuộc nhau.

**Với chuỗi thời gian**, cũng có thể dùng phân tích có điều kiện theo lịch sử, nhưng phải bảo đảm mọi biến được điều kiện hóa thực sự có sẵn tại thời điểm dự báo. Một mô hình train có NLL thấp nhờ dùng dữ liệu tương lai không phải kết quả thực nghiệm hợp lệ.

**Với GNN**, một vector đầu ra xác suất từ mạng cho mỗi nút không tự động khiến các nút trở thành những quan sát độc lập. Cần phân biệt **loss được cộng qua nút để tối ưu** với **giả định xác suất về sự phụ thuộc giữa các nút**.

## 8. Từ lý thuyết đến quy trình huấn luyện

### 8.1. Bài toán minh họa: phân loại nhị phân bằng mạng nơ-ron

Giả sử có tập train \(D_{\mathrm{train}}\), mỗi mẫu gồm hai đặc trưng đã chuẩn hóa \(x\in\mathbb R^2\) và nhãn \(y\in\{0,1\}\). Ta thử mô hình logistic tuyến tính \(z=w^\top x+b\), một trường hợp đơn giản của mạng nơ-ron. Bài toán có thể mở rộng bằng thay lớp tuyến tính bằng CNN, Transformer hoặc GNN mà vẫn giữ nguyên nguyên tắc MLE/MAP ở phần đầu ra.

- **MLE:** tối thiểu hóa trung bình BCE trên train.
- **MAP (giả định):** chọn prior \(w\sim\mathcal N(0,\tau^2 I)\) và *không điều chuẩn bias* \(b\); tối thiểu hóa mean BCE cộng \(\|w\|^2/(2n\tau^2)\).
- **Đánh giá:** đo NLL, precision, recall và calibration trên validation; chốt lựa chọn trước khi tính kết quả cuối trên test.

Mã PyTorch dưới đây minh họa cách **viết tường minh penalty MAP**, để quan hệ giữa prior và loss luôn kiểm tra được:

~~~python
import torch
from torch import nn
from torch.nn import functional as F

torch.manual_seed(42)

# Tập minh họa nhỏ, hai đặc trưng và nhãn nhị phân.
X_train = torch.tensor(
    [
        [-2.0, -1.0],
        [-1.0,  0.5],
        [ 0.0, -1.0],
        [ 0.3,  0.7],
        [ 0.9,  0.2],
        [ 1.5,  1.3],
    ],
    dtype=torch.float32,
)
y_train = torch.tensor([0, 0, 0, 1, 1, 1], dtype=torch.float32)

model = nn.Linear(in_features=2, out_features=1)
optimizer = torch.optim.Adam(model.parameters(), lr=0.05)

n = X_train.shape[0]
prior_variance = 4.0  # tau^2, prior Gaussian trên weight

for _ in range(300):
    optimizer.zero_grad(set_to_none=True)

    logits = model(X_train).squeeze(-1)
    mean_nll = F.binary_cross_entropy_with_logits(logits, y_train)

    # -log prior / n cho weight; không tính bias vào prior.
    prior_penalty = (
        model.weight.square().sum()
        / (2.0 * n * prior_variance)
    )

    loss_map = mean_nll + prior_penalty
    loss_map.backward()
    optimizer.step()

model.eval()
with torch.no_grad():
    x_new = torch.tensor([[0.4, 0.8]], dtype=torch.float32)
    probability_positive = torch.sigmoid(model(x_new)).item()
    print(f"P(y=1 | x, w_MAP, b_MAP) = {probability_positive:.3f}")
~~~

Đây là ví dụ giảng giải phép tối ưu MAP của **trọng số với prior Gaussian và bias không điều chuẩn**, không phải một hệ thống dự đoán đã được đánh giá. Để so với **MLE**, có thể đặt `prior_penalty = 0` và vẫn huấn luyện với `mean_nll`. Khi chuyển sang dữ liệu thực, cần chuẩn bị split hợp lệ, chuẩn hóa từ train, train nhiều seed, chọn cấu hình bằng validation, lưu checkpoint và đánh giá test độc lập.

Trong mạng sâu, huấn luyện với Adam, SGD hoặc các biến thể thường chỉ tìm được một nghiệm xấp xỉ (có thể là cực tiểu cục bộ hoặc điểm dừng). **MLE/MAP mô tả mục tiêu thống kê; bộ tối ưu mô tả thuật toán tìm nghiệm.** Dùng Adam không biến một loss tùy ý thành MLE; dùng regularization cũng không tự động cho posterior predictive.

### 8.2. Quy trình đặt câu hỏi đúng trước khi tin kết quả

1. **Biến cần dự đoán là gì?** Nhãn rời rạc, giá trị liên tục, chuỗi token, cạnh đồ thị hay phân phối tương lai?
2. **Giả định likelihood nào hợp lý?** Bernoulli, categorical, Gaussian, Laplace, mô hình chuỗi có điều kiện hay một likelihood cấu trúc khác?
3. **Có thông tin prior nào cần thể hiện rõ?** Ví dụ trọng số nhỏ, tham số dương, giới hạn vật lý, hoặc prior có cấu trúc theo nhóm; điều gì xảy ra khi đổi prior?
4. **Cách tính loss có khớp với giả định không?** Tổng hay trung bình? Có lọc padding/mask? Có giữ hạng log phương sai khi dự đoán uncertainty?
5. **Đơn vị quan sát độc lập là gì?** Ảnh, đối tượng, người nói, phiên đo, mốc thời gian hay đồ thị? Split có mô phỏng môi trường triển khai không?
6. **Đang báo cáo point estimate hay phân phối bất định?** Nếu cần khoảng dự đoán, phải nêu phương pháp tạo khoảng và kiểm tra coverage/calibration.
7. **Số liệu test có còn độc lập với quá trình chọn mô hình không?** Ngưỡng, prior strength, kiến trúc và thời điểm dừng phải được chọn trên validation hoặc quy trình đánh giá lồng phù hợp.

## 9. Những ngộ nhận thường gặp

| Ngộ nhận | Diễn giải chính xác |
|---|---|
| "Likelihood là xác suất hậu nghiệm của tham số." | Likelihood giữ dữ liệu cố định, thay tham số; posterior cần kết hợp prior và chuẩn hóa bằng evidence. |
| "MLE chọn giá trị tham số đúng." | MLE chọn tham số tối ưu trong họ mô hình dưới dữ liệu/giả định; mẫu hữu hạn và sai mô hình vẫn gây sai số. |
| "MAP luôn tốt hơn MLE vì có prior." | Prior hữu ích có thể tăng ổn định khi ít dữ liệu; prior sai hoặc quá mạnh có thể làm kết quả tệ hơn. |
| "MAP là toàn bộ suy luận Bayes." | MAP chỉ là mode; Bayesian inference quan tâm phân phối posterior và posterior predictive. |
| "Cross-entropy luôn chỉ là một mẹo tối ưu." | Với nhãn categorical/Bernoulli, nó có nguồn gốc từ negative log-likelihood. |
| "MSE đồng nghĩa với mọi mô hình Gaussian." | MSE tương đương Gaussian NLL khi variance cố định; nếu variance được học, cần giữ hạng log variance. |
| "L2 luôn bằng MAP trong mọi cấu hình optimizer." | Tương đương cần prior, hệ số và mục tiêu/thuật toán tối ưu phù hợp; decoupled weight decay khác penalty L2 trực tiếp trong một số thuật toán. |
| "Khoảng tin cậy 95% nghĩa là tham số nằm trong khoảng với xác suất 95%." | Đó là diễn giải Bayes của một credible interval phù hợp; confidence interval có ý nghĩa bao phủ qua lấy mẫu lặp lại. |
| "Nhiều cửa sổ dữ liệu hơn nghĩa là nhiều quan sát độc lập hơn." | Cửa sổ chồng lấn có tương quan; cần đánh giá theo đơn vị độc lập hoặc thiết kế chuỗi thời gian phù hợp. |

## 10. Bài tập thực hành và tự đối chiếu

### Bài 1 — So sánh MLE, MAP và posterior mean

Một đồng xu được tung độc lập 10 lần, có 8 lần ngửa. Đặt prior \(q\sim\operatorname{Beta}(3,3)\).

1. Viết likelihood và posterior của \(q\).
2. Tính \(\hat q_{\mathrm{MLE}}\), \(\hat q_{\mathrm{MAP}}\) và posterior mean.
3. Giải thích tại sao ba con số không nhất thiết bằng nhau.

### Bài 2 — Từ NLL đến loss hồi quy

Một mạng dự đoán \(\mu_\theta(x)\) cho giá trị thực \(y\), và giả sử \(y\mid x,\theta\sim\mathcal N(\mu_\theta(x),4)\).

1. Viết NLL cho một mẫu, tách phần phụ thuộc \(\theta\).
2. Loss nào có cùng nghiệm cực tiểu với NLL nếu phương sai luôn bằng 4?
3. Nếu mạng học thêm \(\sigma_\theta^2(x)\), có được giữ nguyên loss ở câu 2 không? Vì sao?

### Bài 3 — Liên hệ MAP và regularization

Giả sử dùng mean NLL của 100 mẫu độc lập và prior Gaussian \(\mathcal N(0,4I)\) cho vector trọng số \(w\).

1. Viết penalty MAP tương ứng vào mean NLL.
2. Penalty có giá trị bao nhiêu nếu \(\|w\|_2^2=4\)?
3. Nếu chuyển từ mean NLL sang total NLL, cần đổi hệ số penalty thế nào để vẫn biểu diễn cùng prior?

### Bài 4 — Kiểm chứng giả định độc lập

Một mô hình nhận dạng tiếng nói được huấn luyện từ 6.000 đoạn âm thanh, nhưng các đoạn lấy từ 60 phiên ghi âm. Người thiết kế chia ngẫu nhiên từng đoạn thành train và test rồi báo accuracy 99%.

Hãy giải thích hai vấn đề có thể xảy ra khi diễn giải 99% đó, và đề xuất một cách chia, đánh giá độ bất định phù hợp hơn nếu mục tiêu là nhận dạng trên phiên ghi âm mới.

### Bài 5 — Chọn point estimate hay posterior predictive

Một mô hình dự báo thời gian giao hàng cần cung cấp cả dự đoán trung tâm và khoảng thời gian có khả năng chứa thời gian thực tế. Giải thích vì sao chỉ tối ưu MSE để lấy một \(\hat\theta\) không đủ để khẳng định khoảng dự đoán 90% là đúng. Nêu ít nhất hai thông tin hoặc bước bổ sung cần thiết.

<details>
<summary>Gợi ý tự đối chiếu</summary>

**Bài 1.** \(L(q)\propto q^8(1-q)^2\), posterior \(\operatorname{Beta}(11,5)\); MLE \(8/10=0{,}8\), MAP \((11-1)/(11+5-2)=10/14\approx0{,}7143\), posterior mean \(11/16=0{,}6875\). Mỗi đại lượng dùng một tiêu chí khác nhau: likelihood, mode và kỳ vọng posterior.

**Bài 2.** NLL \(=(y-\mu_\theta(x))^2/8+\frac12\log(8\pi)\). Vì phương sai là hằng số, MSE có cùng nghiệm. Khi dự đoán phương sai, NLL phải bao gồm \( (y-\mu)^2/(2\sigma_\theta^2)+\frac12\log(2\pi\sigma_\theta^2)\); chỉ dùng MSE không học phương sai bằng likelihood này.

**Bài 3.** Penalty \(=\|w\|_2^2/(2\times100\times4)=\|w\|_2^2/800\), giá trị \(4/800=0{,}005\). Với total NLL, penalty phải là \(\|w\|_2^2/(2\times4)=\|w\|_2^2/8\); cả tổng NLL và penalty cùng lớn hơn 100 lần so với bài toán mean NLL tương ứng.

**Bài 4.** Các đoạn cùng phiên có phụ thuộc (giọng người nói, môi trường, micro, nội dung), nên mẫu test có thể gần giống train và accuracy bị thổi phồng; coi 6.000 đoạn là hoàn toàn độc lập cũng khiến khoảng bất định quá hẹp. Nếu cần tổng quát hóa sang phiên mới, chia **theo phiên ghi âm**, giữ toàn bộ đoạn của một phiên trong một tập; cân nhắc báo metric theo phiên và bootstrap theo phiên/đơn vị độc lập.

**Bài 5.** MSE chỉ học dự đoán điểm theo một giả định, không tự chỉ ra noise variance hay posterior uncertainty. Cần mô hình phân phối/ước lượng sai số và/hoặc bất định tham số, tính khoảng dự đoán từ phương pháp đã nêu rõ và kiểm tra coverage 90% trên dữ liệu chưa thấy, theo nhóm/thời gian nếu cần.

</details>

## 11. Kết nối các ý chính

- **MLE** tối đa hóa likelihood, tương đương tối thiểu hóa negative log-likelihood dưới mô hình xác suất đã chọn.
- **MAP** tối đa hóa posterior, kết hợp likelihood với prior; Gaussian prior trên trọng số dẫn đến một penalty L2 với hệ số phụ thuộc cách chuẩn hóa loss.
- **Cross-entropy** gắn với nhãn Bernoulli/categorical; **MSE** gắn với likelihood Gaussian có phương sai cố định. Các loss khác cần được giải thích theo giả định riêng.
- **MLE và MAP là ước lượng điểm**; suy luận về khoảng tin cậy, credible interval, posterior predictive, calibration và distribution shift là những bước bổ sung.
- Chất lượng kết luận phụ thuộc không chỉ kiến trúc hay optimizer mà còn vào **cách hình thành likelihood, giả định độc lập, thiết kế tập dữ liệu và giao thức đánh giá**.

Khi thiết kế một mạng nơ-ron mới, hãy bắt đầu từ ba câu hỏi: **Dữ liệu và nhãn có cấu trúc xác suất nào? Ta đang tối ưu likelihood hay thêm prior nào? Kết quả dự đoán và mức độ bất định đã được kiểm chứng trên dữ liệu phù hợp chưa?** Những câu hỏi đó nối toán học nền tảng với các thí nghiệm deep learning trên ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị.
