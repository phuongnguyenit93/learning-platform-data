# Entropy, cross-entropy và KL divergence

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Diễn giải **entropy** là mức độ không chắc chắn của một phân phối xác suất rời rạc.
2. Tính và giải thích **cross-entropy** khi so sánh phân phối thực tế với phân phối mô hình dự đoán.
3. Tính **KL divergence**, chứng minh mối liên hệ với entropy và cross-entropy, đồng thời giải thích vì sao KL không phải một khoảng cách đối xứng.
4. Phân biệt ý nghĩa của các đại lượng khi huấn luyện bộ phân loại, đánh giá mô hình, xây dựng cây quyết định và theo dõi thay đổi phân phối dữ liệu.
5. Tránh những nhầm lẫn về cơ số logarit, xác suất bằng 0, nhãn one-hot, độ tin cậy dự đoán và cách tổng hợp kết quả.

Bài thuộc phần **Toán học nền tảng** của module **AI_MACHINE_LEARNING**. Những công cụ xác suất này giúp biến yêu cầu thực tế thành mục tiêu huấn luyện có thể tính toán, so sánh các mô hình học máy cổ điển và phân tích sai số cũng như khả năng khái quát hóa.

## 1. Một bối cảnh, ba câu hỏi

Giả sử ta xây dựng bộ phân loại mức độ khó của bài tập cho nền tảng học tập. Với một nhóm bài tập nhất định, thống kê nhãn thực tế cho ba mức là:

| Nhãn | Dễ | Trung bình | Khó |
|---|---:|---:|---:|
| Phân phối thực tế \(P\) | \(0{,}50\) | \(0{,}25\) | \(0{,}25\) |
| Phân phối mô hình \(Q\) | \(0{,}25\) | \(0{,}50\) | \(0{,}25\) |

Đây là **hai phân phối trên cùng ba biến cố**, không phải dự đoán của ba mô hình khác nhau. Ta quan tâm ba câu hỏi:

- **Entropy \(H(P)\):** Bản thân nhãn thực tế khó đoán đến mức nào?
- **Cross-entropy \(H(P,Q)\):** Nếu dùng xác suất do mô hình \(Q\) cung cấp để dự báo những nhãn xuất hiện theo \(P\), mức độ bất ngờ trung bình là bao nhiêu?
- **KL divergence \(D_{\mathrm{KL}}(P\|Q)\):** Mô hình \(Q\) gây ra bao nhiêu mức bất ngờ **tăng thêm** so với việc biết đúng \(P\)?

Ở ví dụ này, mô hình dự đoán mức *Trung bình* nhiều hơn thực tế và dự đoán mức *Dễ* ít hơn thực tế. Ba đại lượng lượng hóa những khía cạnh khác nhau của tình huống ấy.

## 2. Kiến thức xác suất và quy ước ký hiệu

Xét một biến ngẫu nhiên rời rạc \(X\) nhận một trong \(K\) giá trị \(x_1,\ldots,x_K\).

- \(P\) là **phân phối tham chiếu**, với \(p_i=P(X=x_i)\).
- \(Q\) là **phân phối so sánh hoặc mô hình**, với \(q_i=Q(X=x_i)\).
- Với mọi \(i\), \(p_i\ge 0,\ q_i\ge 0\), đồng thời \(\sum_i p_i=\sum_i q_i=1\).

Ta dùng \(\log_2\) để cho kết quả theo **bit**, và \(\ln\) (logarit tự nhiên) để cho kết quả theo **nat**. Hai cách tính chỉ khác hệ số đổi đơn vị:

\[
\log_2 x=\frac{\ln x}{\ln 2},\qquad
1\ \text{nat}=\frac{1}{\ln 2}\ \text{bit}\approx 1{,}4427\ \text{bit}.
\]

Trong thư viện học máy, log-loss và cross-entropy thường sử dụng **\(\ln\)**. Khi so sánh số liệu, phải thống nhất cơ số logarit.

**Quy ước tại biên:**

- \(0\log 0\) được hiểu bằng giới hạn là \(0\), do \(\lim_{p\to 0^+}p\log p=0\).
- Nếu \(p_i>0\) nhưng \(q_i=0\), thì cross-entropy và \(D_{\mathrm{KL}}(P\|Q)\) bằng \(+\infty\): mô hình tuyên bố một biến cố thật sự có thể xảy ra là bất khả thi.
- Nếu \(p_i=0\), hạng tương ứng của cross-entropy/KL bằng \(0\), kể cả khi \(q_i=0\), theo quy ước giới hạn.

Những công thức và diễn giải chính trong bài áp dụng cho **phân phối rời rạc**. Với biến liên tục có khái niệm *differential entropy*, công thức dùng tích phân và có các tính chất khác; chẳng hạn differential entropy có thể âm, nên không được suy diễn nguyên xi cách hiểu “số bit” của entropy rời rạc.

## 3. Entropy: độ bất định của một phân phối

### Định nghĩa

Thông tin (mức độ bất ngờ) khi biến cố \(x_i\) xảy ra là:

\[
I(x_i)=-\log_2 p_i.
\]

Biến cố càng hiếm thì thông tin khi quan sát thấy nó càng lớn. **Entropy Shannon** là kỳ vọng của lượng thông tin:

\[
\boxed{H(P)=-\sum_{i=1}^{K}p_i\log_2 p_i.}
\]

Như vậy, entropy phụ thuộc vào **một phân phối \(P\)**, chưa cần có mô hình học máy.

### Trực giác với nhãn phân loại

Với hai lớp:

- Nếu \(P=(1,0)\), nhãn luôn xác định: \(H(P)=0\) bit.
- Nếu \(P=(0{,}5,0{,}5)\), hai lớp có khả năng như nhau: \(H(P)=1\) bit.
- Nếu \(P=(0{,}9,0{,}1)\), phần lớn quan sát thuộc một lớp: \(H(P)\approx0{,}469\) bit.

Với \(K\) lớp, entropy rời rạc nằm trong khoảng:

\[
0\le H(P)\le\log_2 K.
\]

Giá trị nhỏ nhất đạt được khi một lớp có xác suất \(1\); giá trị lớn nhất đạt được khi **mọi lớp đều có xác suất \(1/K\)**.

Đặc biệt, **entropy cao không tự động có nghĩa mô hình dự đoán sai**. Nó có thể cho thấy phân phối vốn rất khó đoán. Ngược lại, một mô hình luôn tự tin có thể có entropy dự đoán thấp nhưng sai nhiều. Cần đánh giá xác suất dự đoán so với nhãn thực tế.

### Entropy trong cây quyết định

Thuật toán cây quyết định có thể dùng entropy để đo mức pha trộn nhãn ở một nút. Nếu nút cha chứa 2 mẫu lớp A và 2 mẫu lớp B thì \(H(\text{cha})=1\) bit. Giả sử một phép tách tạo ra:

- Nút trái: 2 mẫu A, không có B \(\Rightarrow H(\text{trái})=0\).
- Nút phải: 2 mẫu B, không có A \(\Rightarrow H(\text{phải})=0\).

**Information gain** của phép tách:

\[
IG=H(\text{cha})-\sum_j\frac{n_j}{n_{\text{cha}}}H(\text{con}_j)
=1-\left(\frac{2}{4}\cdot0+\frac{2}{4}\cdot0\right)=1\ \text{bit}.
\]

Phép tách đã phân biệt hoàn toàn hai lớp **trên bốn mẫu đang xét**. Điều đó chưa đảm bảo cây khái quát hóa tốt trên dữ liệu mới: cây quá sâu vẫn có thể overfit. Một số thuật toán cây dùng **Gini impurity** thay entropy; cả hai đều là tiêu chí đo độ pha trộn nhưng không đồng nhất về công thức.

## 4. Cross-entropy: dùng phân phối \(Q\) để dự báo dữ liệu từ \(P\)

### Định nghĩa

**Cross-entropy** giữa phân phối tham chiếu \(P\) và phân phối dự đoán \(Q\):

\[
\boxed{H(P,Q)=-\sum_{i=1}^{K}p_i\log_2 q_i.}
\]

So với entropy, phần khác biệt nằm ở **logarit của \(q_i\)** thay vì \(p_i\). Biểu thức hỏi: nếu dữ liệu thật được sinh theo \(P\), ta sẽ nhận mức bất ngờ trung bình bao nhiêu khi tin vào dự đoán \(Q\)?

- \(H(P)\) là độ bất định vốn có của dữ liệu.
- \(H(P,Q)\) còn chịu ảnh hưởng của **độ sai lệch giữa \(P\) và \(Q\)**.
- \(H(P,Q)\ge H(P)\) khi hai phân phối được xác định trên cùng không gian biến cố. Dấu bằng khi \(Q=P\) trên những biến cố có xác suất thực tế dương (và vì cả hai chuẩn hóa, tương đương \(P=Q\)).

**Lưu ý về thứ tự đối số:** \(H(P,Q)\) không nhất thiết bằng \(H(Q,P)\). Phân phối đứng trước quy định “dữ liệu đến từ đâu”; phân phối đứng sau quy định “dùng xác suất của ai để dự báo”.

### Khi nhãn là one-hot

Trong phân loại \(K\) lớp, nhãn của một mẫu là vector one-hot \(y=(y_1,\ldots,y_K)\): một vị trí bằng \(1\), các vị trí khác bằng \(0\). Nếu mô hình xuất vector xác suất \(\hat p\), loss của một mẫu là:

\[
\mathcal L_{\mathrm{CE}}(y,\hat p)
=-\sum_{k=1}^{K}y_k\ln\hat p_k
=-\ln\hat p_{\text{lớp đúng}}.
\]

Ví dụ, lớp đúng là B:

- Dự đoán \(Q_1=(0{,}1,0{,}8,0{,}1)\): loss \(=-\ln0{,}8\approx0{,}2231\) nat.
- Dự đoán \(Q_2=(0{,}4,0{,}2,0{,}4)\): loss \(=-\ln0{,}2\approx1{,}6094\) nat.

Tức là mô hình gán xác suất thấp cho nhãn đúng phải chịu phạt lớn, nhất là khi **tự tin mà sai**. Với \(N\) mẫu, thường lấy trung bình:

\[
\mathcal L_{\mathrm{dataset}}=-\frac{1}{N}\sum_{n=1}^{N}
\ln\hat p_{n,y_n}.
\]

Nếu mỗi mẫu có trọng số khác nhau hoặc bài toán có nhiều nhãn cùng đúng, hàm mất mát phải định nghĩa lại phù hợp.

### Phân loại nhị phân

Đặt \(y\in\{0,1\}\) và \(\hat p=P_{\text{model}}(Y=1\mid x)\):

\[
\boxed{\mathcal L_{\mathrm{BCE}}
=-\big[y\ln\hat p+(1-y)\ln(1-\hat p)\big].}
\]

Đó là **binary cross-entropy (BCE)**. Cần phân biệt:

- **Nhị phân:** thường một logit và sigmoid, hoặc hai logit và softmax.
- **Đa lớp loại trừ nhau:** thường \(K\) logit và softmax, với tổng xác suất các lớp bằng \(1\).
- **Đa nhãn:** thường \(K\) xác suất sigmoid độc lập theo nhãn và cộng/trung bình BCE theo từng nhãn, vì nhiều nhãn có thể cùng đúng.

Không nên áp dụng softmax đa lớp cho một mục tiêu có nhiều nhãn đồng thời đúng nếu không thay đổi cách mô hình hóa bài toán.

## 5. KL divergence: phần chênh lệch do dùng phân phối sai

### Định nghĩa

**Kullback–Leibler divergence** của \(P\) so với \(Q\):

\[
\boxed{D_{\mathrm{KL}}(P\|Q)
=\sum_{i=1}^{K}p_i\log_2\frac{p_i}{q_i}.}
\]

Tách logarit tỉ số ta được:

\[
\begin{aligned}
D_{\mathrm{KL}}(P\|Q)
&=\sum_i p_i\log_2 p_i-\sum_i p_i\log_2 q_i\\
&=-H(P)+H(P,Q).
\end{aligned}
\]

Vì vậy:

\[
\boxed{H(P,Q)=H(P)+D_{\mathrm{KL}}(P\|Q).}
\]

Nếu dùng cùng cơ số logarit, ba đại lượng có cùng đơn vị. Đây là quan hệ quan trọng nhất của bài:

> **Cross-entropy = độ bất định vốn có + phần chênh lệch do phân phối dự đoán chưa khớp.**

Do \(H(P)\) không phụ thuộc tham số mô hình \(Q_\theta\), việc **tối thiểu hóa cross-entropy theo \(\theta\)** tương đương tối thiểu hóa \(D_{\mathrm{KL}}(P\|Q_\theta)\) khi \(P\) cố định và các đại lượng hữu hạn. Trong huấn luyện thực tế, ta thường có **mẫu dữ liệu từ \(P\)** chứ không biết toàn bộ phân phối \(P\); loss tính từ mẫu là một ước lượng của kỳ vọng tương ứng.

### Tính chất quan trọng

1. **Không âm:** \(D_{\mathrm{KL}}(P\|Q)\ge0\); bằng \(0\) khi hai phân phối trùng nhau.
2. **Không đối xứng:** thường \(D_{\mathrm{KL}}(P\|Q)\ne D_{\mathrm{KL}}(Q\|P)\).
3. **Không thỏa mãn bất đẳng thức tam giác:** không nên gọi KL là một *metric distance*.
4. **Không có cận trên hữu hạn chung:** nếu \(q_i\to0\) tại một vị trí có \(p_i>0\), KL có thể tăng vô hạn.
5. **Phụ thuộc hướng so sánh:** \(P\|Q\) và \(Q\|P\) đặt trọng số lên các vùng của không gian xác suất theo những cách khác nhau.

Ví dụ về tính bất đối xứng (dùng logarit tự nhiên):

\[
P=(0{,}9,0{,}1),\qquad Q=(0{,}5,0{,}5).
\]

Khi đó:

\[
\begin{aligned}
D_{\mathrm{KL}}(P\|Q)
&=0{,}9\ln(0{,}9/0{,}5)+0{,}1\ln(0{,}1/0{,}5)
\approx0{,}3681\ \text{nat},\\
D_{\mathrm{KL}}(Q\|P)
&=0{,}5\ln(0{,}5/0{,}9)+0{,}5\ln(0{,}5/0{,}1)
\approx0{,}5108\ \text{nat}.
\end{aligned}
\]

Cùng hai phân phối nhưng hai hướng cho kết quả khác nhau. Khi trình bày hoặc triển khai, **không được bỏ thứ tự \(P\|Q\)**.

### Nếu có xác suất bằng 0 thì sao?

Ví dụ \(P=(0{,}8,0{,}2)\), \(Q=(1,0)\): dù lớp thứ hai chỉ chiếm 20% thực tế, \(Q\) cho rằng nó không bao giờ xảy ra, nên \(D_{\mathrm{KL}}(P\|Q)=+\infty\).

Đối với dữ liệu đếm hoặc histogram, có thể cân nhắc **làm trơn** khi ước lượng \(P,Q\) nếu mẫu quá ít hoặc có bin chưa quan sát. Nhưng làm trơn thay đổi phân phối cần so sánh; phải nói rõ cách làm và không coi xác suất bằng 0 do thiếu quan sát là bằng chứng biến cố bất khả thi.

## 6. Ví dụ tính tay từ đầu đến cuối

Quay lại bảng ba mức độ khó ở phần mở đầu:

\[
P=(\tfrac12,\tfrac14,\tfrac14),\qquad
Q=(\tfrac14,\tfrac12,\tfrac14).
\]

**Bước 1 — Entropy của phân phối thực tế:**

\[
\begin{aligned}
H(P)
&=-\left(\tfrac12\log_2\tfrac12+
\tfrac14\log_2\tfrac14+\tfrac14\log_2\tfrac14\right)\\
&=-\left(\tfrac12(-1)+\tfrac14(-2)+\tfrac14(-2)\right)
=1{,}50\ \text{bit}.
\end{aligned}
\]

**Bước 2 — Cross-entropy khi dùng dự đoán \(Q\):**

\[
\begin{aligned}
H(P,Q)
&=-\left(\tfrac12\log_2\tfrac14+
\tfrac14\log_2\tfrac12+\tfrac14\log_2\tfrac14\right)\\
&=-\left(\tfrac12(-2)+\tfrac14(-1)+\tfrac14(-2)\right)
=1{,}75\ \text{bit}.
\end{aligned}
\]

**Bước 3 — KL divergence:**

\[
\begin{aligned}
D_{\mathrm{KL}}(P\|Q)
&=\tfrac12\log_2\frac{1/2}{1/4}
+\tfrac14\log_2\frac{1/4}{1/2}
+\tfrac14\log_2\frac{1/4}{1/4}\\
&=\tfrac12(1)+\tfrac14(-1)+\tfrac14(0)
=0{,}25\ \text{bit}.
\end{aligned}
\]

**Đối chiếu:** \(1{,}50+0{,}25=1{,}75\) bit, đúng bằng cross-entropy vừa tính.

| Đại lượng | Bit (log cơ số 2) | Nat (log tự nhiên) | Cách đọc |
|---|---:|---:|---|
| \(H(P)\) | \(1{,}50\) | \(\approx1{,}0397\) | Độ bất định của nhãn thực tế |
| \(H(P,Q)\) | \(1{,}75\) | \(\approx1{,}2130\) | Mức bất ngờ khi dùng dự đoán \(Q\) |
| \(D_{\mathrm{KL}}(P\|Q)\) | \(0{,}25\) | \(\approx0{,}1733\) | Phần tăng thêm do sai khác \(P,Q\) |

Ở đây không thể kết luận “mô hình đúng 75%” hay “sai 0,25 nhãn” từ KL \(0{,}25\) bit. KL đo **sự khác biệt giữa hai phân phối xác suất**, không phải tỉ lệ dự đoán sai từng mẫu.

## 7. Từ công thức đến mục tiêu huấn luyện học máy

### Vì sao huấn luyện bộ phân loại thường tối thiểu hóa cross-entropy?

Một bộ phân loại xác suất học \(Q_\theta(Y\mid X)\), tức xác suất của từng lớp dựa trên đặc trưng \(X\). Với dữ liệu \((x_n,y_n)\), tối thiểu hóa loss

\[
\mathcal L(\theta)
=-\frac1N\sum_{n=1}^N\ln Q_\theta(y_n\mid x_n)
\]

tương đương **tối đa hóa log-likelihood trung bình** của nhãn quan sát dưới mô hình. Dưới những giả định lấy mẫu thích hợp, loss kỳ vọng còn có thể viết:

\[
\mathbb E_{X,Y\sim P}[-\ln Q_\theta(Y\mid X)]
=H_P(Y\mid X)
+\mathbb E_{X\sim P}
\left[D_{\mathrm{KL}}(P(Y\mid X)\|Q_\theta(Y\mid X))\right].
\]

Vì \(H_P(Y\mid X)\) là đặc tính cố định của quá trình sinh nhãn, học mô hình tốt giúp giảm **mức chênh lệch trung bình giữa xác suất thực và xác suất dự đoán**. Tuy vậy, tập dữ liệu hữu hạn có nhiễu nhãn và giới hạn mô hình; loss huấn luyện gần 0 không đảm bảo loss ngoài mẫu cũng nhỏ.

### Cross-entropy không đồng nghĩa accuracy

Xét hai mẫu có nhãn đúng lần lượt là lớp 0 và lớp 1:

| Mẫu | Nhãn thật | Xác suất mô hình gán cho nhãn thật |
|---|---:|---:|
| A | 0 | \(0{,}8\) |
| B | 1 | \(0{,}7\) |

Cross-entropy trung bình theo \(\ln\):

\[
\mathcal L=-\frac{\ln0{,}8+\ln0{,}7}{2}
\approx0{,}2899\ \text{nat/mẫu}.
\]

Với bài toán nhị phân, nếu dự đoán hai lớp theo ngưỡng \(0{,}5\), accuracy trên hai mẫu là \(100\%\). Nhưng cross-entropy vẫn dương: mô hình chưa gán xác suất bằng 1 cho nhãn đúng. Hai mô hình có cùng accuracy có thể có log-loss rất khác nhau do mức tự tin khác nhau.

**Đọc kết quả đúng mục tiêu:**

- Nếu cần **xác suất đáng tin** để ưu tiên hỗ trợ người học, theo dõi log-loss, calibration và các chỉ số ở ngưỡng quyết định.
- Nếu cần **chọn một lớp**, vẫn đánh giá accuracy/precision/recall/F1 theo giá trị và chi phí của từng loại sai lầm.
- Nếu cần **xếp thứ tự** các bài học, một mô hình cross-entropy tốt chưa chắc cho NDCG@k tốt; cần kiểm tra chất lượng thứ tự trong từng ngữ cảnh.

### Softmax, logits và độ ổn định số

Mô hình phân loại đa lớp thường sinh **logits** \(z_1,\ldots,z_K\) rồi áp dụng softmax:

\[
\hat p_k=\frac{e^{z_k}}{\sum_j e^{z_j}}.
\]

Trực tiếp tính \(e^{z_k}\) có thể tràn số khi logit lớn. Cách ổn định là trừ \(m=\max_j z_j\) trước khi lấy hàm mũ:

\[
\log \hat p_k=(z_k-m)-\ln\sum_j e^{z_j-m}.
\]

Khi hiện thực mô hình, ưu tiên hàm loss **nhận logits** và thực hiện log-sum-exp ổn định. Không nên tự lấy \(\ln(0)\), làm tròn dự đoán về 0/1 rồi mới tính cross-entropy, hoặc cộng một epsilon tùy tiện mà không hiểu tác động của nó.

## 8. Những ứng dụng khác trong quy trình học máy cổ điển

| Tình huống | Đại lượng phù hợp | Vì sao hữu ích | Điều cần kiểm tra |
|---|---|---|---|
| Chọn phép tách nút trong cây quyết định | Entropy của nhãn trước/sau phép tách; information gain | Tìm phép tách giúp giảm mức pha trộn nhãn | Kích thước nút, overfitting, kết quả trên validation |
| Huấn luyện logistic regression/bộ phân loại xác suất | Binary hoặc multiclass cross-entropy | Phạt dự đoán gán xác suất nhỏ cho nhãn thật | Mất cân bằng lớp, calibration, dữ liệu rò rỉ |
| So sánh phân phối nhãn thực tế và dự đoán | Cross-entropy, KL nếu biết/ước lượng \(P,Q\) cùng không gian | Đo phần chênh lệch giữa phân phối | Cùng đơn vị, cơ số log, support, độ tin cậy của ước lượng |
| Theo dõi thay đổi phân phối đặc trưng theo thời gian | KL giữa hai histogram có cùng bin và cách chuẩn hóa | Nhận diện sự thay đổi của phân phối quan sát | Bin rỗng, hướng KL, làm trơn, sai số do ít mẫu |
| Học từ phân phối mục tiêu mềm hoặc mô hình giáo viên | Cross-entropy/KL giữa phân phối nhãn mềm và dự đoán | Truyền thông tin về mức tương đồng giữa các lớp | Hướng KL, nhiệt độ softmax, định nghĩa mục tiêu |

**Phân tích drift bằng KL cần thận trọng:** KL lớn cho thấy các phân phối quan sát khác nhau, nhưng **không tự chứng minh mô hình đang kém đi**; KL nhỏ cũng không đảm bảo chất lượng dự đoán vẫn tốt. Khi đo qua histogram, việc chọn các khoảng bin, phân phối tham chiếu, thời kỳ quan sát và số mẫu có thể làm kết quả thay đổi đáng kể. Cần đối chiếu với hiệu năng dự báo trên nhãn thực, nếu có.

## 9. Kiểm tra công thức bằng Python/NumPy

Ví dụ sau tính entropy, cross-entropy và KL với logarit tự nhiên. Hàm giả định hai vector đã là phân phối xác suất hợp lệ, có cùng thứ tự nhãn; trong hệ thống thực tế cần **kiểm tra** điều kiện này trước khi tính.

~~~python
import numpy as np

p = np.array([0.50, 0.25, 0.25], dtype=float)
q = np.array([0.25, 0.50, 0.25], dtype=float)

assert np.all(p >= 0) and np.isclose(p.sum(), 1.0)
assert np.all(q >= 0) and np.isclose(q.sum(), 1.0)

def entropy_nats(prob):
    mask = prob > 0
    return -np.sum(prob[mask] * np.log(prob[mask]))

def cross_entropy_nats(target, predicted):
    mask = target > 0
    if np.any(predicted[mask] == 0):
        return float("inf")
    return -np.sum(target[mask] * np.log(predicted[mask]))

def kl_nats(target, predicted):
    # P = target, Q = predicted; giữ đúng thứ tự P || Q
    return cross_entropy_nats(target, predicted) - entropy_nats(target)

h = entropy_nats(p)
ce = cross_entropy_nats(p, q)
kl = kl_nats(p, q)

print(f"H(P)      = {h:.4f} nats")
print(f"H(P, Q)   = {ce:.4f} nats")
print(f"KL(P||Q)  = {kl:.4f} nats")
print(f"CE = H+KL: {np.isclose(ce, h + kl)}")
print(f"KL in bits = {kl / np.log(2):.4f}")
~~~

Kết quả dự kiến:

~~~text
H(P)      = 1.0397 nats
H(P, Q)   = 1.2130 nats
KL(P||Q)  = 0.1733 nats
CE = H+KL: True
KL in bits = 0.2500
~~~

Nếu tính **log-loss trên tập mẫu phân loại**, cần dùng xác suất của *nhãn đúng cho từng mẫu*, không lấy KL giữa hai vector tần suất lớp tổng hợp rồi xem đó là log-loss cá thể.

Ví dụ minh họa cách tính mean cross-entropy trực tiếp từ logits, tránh tràn số:

~~~python
import numpy as np

# Hai mẫu, mỗi mẫu có logits cho ba lớp.
logits = np.array([[2.0, 0.0, -1.0],
                   [0.0, 1.5, 0.5]])
y_true = np.array([0, 1], dtype=int)

shifted = logits - logits.max(axis=1, keepdims=True)
log_probs = shifted - np.log(
    np.exp(shifted).sum(axis=1, keepdims=True)
)
loss = -log_probs[np.arange(len(y_true)), y_true].mean()

print(f"Mean CE = {loss:.4f} nats/sample")
~~~

Đoạn mã này chỉ minh họa cách tính loss; nó chưa thực hiện huấn luyện, chia train/validation/test hoặc phân tích khả năng khái quát hóa.

## 10. Lỗi phổ biến và cách tự rà soát

| Nhầm lẫn | Giải thích đúng |
|---|---|
| “Entropy là lỗi mô hình.” | Entropy đo độ bất định của **một phân phối**; bản thân nó không nói dự đoán đúng hay sai. |
| “Cross-entropy và KL luôn bằng nhau.” | \(H(P,Q)=H(P)+D_{\mathrm{KL}}(P\|Q)\); chúng chỉ bằng nhau nếu \(H(P)=0\) (với cùng cơ số log, trong trường hợp hữu hạn). |
| “KL càng lớn thì accuracy chắc chắn càng thấp.” | KL so phân phối; accuracy đo nhãn dự đoán sau quy tắc quyết định. Hai thước đo không có quan hệ đơn giản như vậy. |
| “KL là khoảng cách nên đổi thứ tự đối số vẫn như cũ.” | \(D_{\mathrm{KL}}(P\|Q)\) thường khác \(D_{\mathrm{KL}}(Q\|P)\). |
| “Mọi log đều như nhau.” | Kết quả theo bit và nat khác hệ số \(\ln 2\). Không so số trực tiếp khi cơ số khác nhau. |
| “Thay mọi xác suất 0 bằng epsilon thì đáp án không đổi.” | Làm trơn thay đổi giá trị loss/KL, cần lý do và cách tính nhất quán. |
| “Cross-entropy của dự đoán one-hot luôn là 0.” | Khi **nhãn thật** one-hot, entropy của phân phối nhãn đó bằng 0; cross-entropy với mô hình \(Q\) vẫn là \(-\ln q_{\text{lớp đúng}}\), thường dương. |
| “Entropy dự đoán thấp nghĩa là mô hình đáng tin.” | Một mô hình sai nhưng rất tự tin cũng có entropy dự đoán thấp; phải kiểm tra calibration và nhãn thực tế. |
| “Có KL drift lớn chắc chắn phải huấn luyện lại.” | KL trên phân phối đặc trưng chỉ là tín hiệu thay đổi; còn cần kiểm tra độ tin cậy phép đo và hiệu năng nhiệm vụ. |

## 11. Bài tập tự kiểm tra

Hãy làm trước khi xem phần tự đối chiếu.

**Bài 1 — Entropy.** Cho phân phối nhị phân \(P=(0{,}5,0{,}5)\). Tính entropy theo bit. Nếu chuyển thành \(P'=(1,0)\), entropy tăng hay giảm? Giải thích bằng mức độ khó đoán của nhãn.

**Bài 2 — Cross-entropy.** Nhãn thật của một mẫu thuộc lớp 2 trong ba lớp. Mô hình A dự đoán \((0{,}1,0{,}7,0{,}2)\), mô hình B dự đoán \((0{,}2,0{,}4,0{,}4)\). Tính loss cross-entropy theo nat của từng mô hình. Mô hình nào chịu loss nhỏ hơn?

**Bài 3 — KL divergence.** Với \(P=(0{,}5,0{,}25,0{,}25)\) và \(Q=(0{,}25,0{,}5,0{,}25)\), tính \(D_{\mathrm{KL}}(P\|Q)\) theo bit bằng **hai cách**: từ định nghĩa KL và từ hiệu \(H(P,Q)-H(P)\).

**Bài 4 — Xác suất bằng 0.** Cho \(P=(0{,}9,0{,}1)\), \(Q=(1,0)\). Giá trị \(D_{\mathrm{KL}}(P\|Q)\) là bao nhiêu? Vì sao việc Q gán xác suất 0 cho lớp hiếm lại nghiêm trọng?

**Bài 5 — Chọn đại lượng.** Hãy chọn một khái niệm phù hợp nhất cho từng nhu cầu: (a) đo độ pha trộn nhãn tại nút cây quyết định, (b) tối ưu dự đoán xác suất đa lớp từ dữ liệu có nhãn, (c) so sánh hai phân phối tần suất cùng hệ bin trước và sau khi thay đổi chương trình học.

### Gợi ý tự đối chiếu

1. \(H(P)=1\) bit, \(H(P')=0\) bit. Phân phối tập trung vào một nhãn thì không còn bất định về nhãn.
2. A: \(-\ln0{,}7\approx0{,}3567\) nat; B: \(-\ln0{,}4\approx0{,}9163\) nat. A tốt hơn theo loss cho **mẫu này**.
3. Cách trực tiếp: \(0{,}5(1)+0{,}25(-1)+0{,}25(0)=0{,}25\) bit. Cách hiệu: \(1{,}75-1{,}50=0{,}25\) bit.
4. \(+\infty\), vì Q cho rằng lớp có xác suất thực tế \(0{,}1\) là bất khả thi. Trong ước lượng từ mẫu, cần xem xét liệu số 0 do thiếu quan sát hay do giả định cấu trúc.
5. (a) **Entropy** và information gain; (b) **cross-entropy** với nhãn thật; (c) có thể dùng **KL divergence** với hướng so sánh được nêu rõ, nhưng cần kiểm tra bin, lượng mẫu và sự ổn định của ước lượng.

## 12. Ghi nhớ khi chuyển từ toán sang huấn luyện mô hình

Hãy luôn ghi rõ **đối tượng có phân phối**, **phân phối tham chiếu \(P\)**, **phân phối dự đoán \(Q\)**, **chiều \(P\|Q\)**, **cơ số logarit**, **đơn vị bit/nat**, và **cách ước lượng xác suất từ dữ liệu**. Khi dùng loss để so sánh mô hình, các mô hình phải được đánh giá trên cùng dữ liệu, cùng cách tiền xử lý và cùng quy ước tổng hợp.

Ba công thức cần nhớ:

\[
\boxed{
\begin{aligned}
H(P)      &=-\sum_i p_i\log p_i,\\
H(P,Q)    &=-\sum_i p_i\log q_i,\\
D_{\mathrm{KL}}(P\|Q) &=\sum_i p_i\log\frac{p_i}{q_i}
=H(P,Q)-H(P).
\end{aligned}
}
\]

**Entropy** cho biết dữ liệu bất định đến đâu; **cross-entropy** cho biết mô hình dự đoán dữ liệu ấy bằng xác suất tốt đến đâu; **KL divergence** chỉ ra phần chênh lệch so với phân phối tham chiếu. Sự phân biệt này là nền tảng để xây dựng mục tiêu học máy, đối chiếu baseline và giải thích sai số thay vì chỉ nhìn vào một con số loss.
