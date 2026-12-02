# Entropy chéo và quan hệ với sai khác phân phối

Giả sử một nguồn phát ra các ký hiệu theo phân bố \(P\), nhưng chương trình mô tả hoặc dự đoán chúng bằng phân bố \(Q\). Một ký hiệu phổ biến theo nguồn có thể bị mô hình gán xác suất quá thấp, khiến kết quả quan sát trở nên “bất ngờ” hơn mức cần thiết.

**Entropy chéo** đo lượng tự thông tin trung bình khi dữ liệu đến từ \(P\) nhưng xác suất dùng để đánh giá lại là \(Q\). Nó tách thành entropy vốn có của nguồn và phần dư do dùng sai phân bố. Phần dư đó chính là độ phân kỳ Kullback–Leibler theo hướng \(P\Vert Q\).

Trong chương **Lý thuyết thông tin**, bài học này xây dựng đẳng thức trên, giải thích điều kiện hữu hạn và liên hệ với độ dài mã lý tưởng, mất mát logarit và ước lượng hợp lý cực đại. Trọng tâm là phân biệt bất định của nguồn với sai khác của mô hình.

## 1. Hai phân bố trên cùng một bảng chữ cái

Xét tập ký hiệu hữu hạn \(\mathcal X\). Hai phân bố có:

\[
p(x)=P(X=x),\qquad q(x)=Q(X=x),
\]

với xác suất không âm và:

\[
\sum_xp(x)=\sum_xq(x)=1.
\]

Cách dùng trong bài:

- \(P\): phân bố tạo dữ liệu hoặc phân bố mục tiêu được dùng làm mốc.
- \(Q\): phân bố mô hình dùng để dự đoán, đánh giá hoặc thiết kế mô tả.

Thứ tự này quan trọng. Kỳ vọng sẽ lấy theo \(P\), còn lượng tự thông tin được tính từ \(Q\).

Ta dùng logarit cơ số 2, nên các đại lượng thông tin có đơn vị bit. Nếu dùng logarit tự nhiên, đơn vị là nat và mọi giá trị được nhân với cùng hệ số chuyển cơ số.

### Điều kiện hỗ trợ

Nếu có một ký hiệu với:

\[
p(x)>0,\qquad q(x)=0,
\]

thì nguồn có thể phát ra ký hiệu mà mô hình xem là bất khả thi. Khi đó lượng \(-\log_2q(x)\) không hữu hạn và entropy chéo bằng \(+\infty\).

Để entropy chéo hữu hạn trong mô hình hữu hạn, cần:

\[
\boxed{p(x)>0\implies q(x)>0.}
\]

Một ký hiệu có \(p(x)=0\) không đóng góp vào kỳ vọng theo \(P\), bất kể \(q(x)\). Các tổng bên dưới có thể được lấy trực tiếp trên tập \(\{x:p(x)>0\}\) để tránh ký hiệu không xác định.

## 2. Định nghĩa entropy chéo

Entropy của nguồn là:

\[
H(P)=-\sum_xp(x)\log_2p(x).
\]

**Entropy chéo của \(P\) theo \(Q\)** là:

\[
\boxed{H(P,Q)=-\sum_xp(x)\log_2q(x)
=\mathbb E_{X\sim P}[-\log_2q(X)].}
\]

Có thể hiểu là:

1. Rút \(X\) theo nguồn \(P\).
2. Tính độ bất ngờ \(-\log_2q(X)\) theo mô hình \(Q\).
3. Lấy trung bình qua những kết quả của nguồn.

Nếu \(Q=P\), ta có:

\[
\boxed{H(P,P)=H(P).}
\]

Nếu \(Q\) gán xác suất nhỏ cho các giá trị thường xuất hiện theo \(P\), những giá trị đó đóng góp nhiều vào entropy chéo.

### Không phải entropy của một phân bố mới tên “chéo”

\(H(P,Q)\) dùng hai phân bố theo hai vai trò. Nó không tự là entropy của phân bố chung của hai biến, cũng không là xác suất hai nguồn tạo ra kết quả khác nhau.

Các ký hiệu \(H(X,Y)\) và \(H(P,Q)\) trông gần nhau nhưng thường chỉ hai khái niệm khác nhau: entropy chung của hai biến và entropy chéo giữa hai phân bố. Cần nêu rõ đối tượng trong từng công thức.

## 3. Độ phân kỳ KL và đẳng thức cơ bản

Định nghĩa:

\[
\boxed{D_{\mathrm{KL}}(P\Vert Q)
=\sum_{x:p(x)>0}p(x)\log_2\frac{p(x)}{q(x)}.}
\]

Nếu có \(p(x)>0,q(x)=0\), độ phân kỳ cũng bằng \(+\infty\).

Khi hỗ trợ phù hợp, tách logarit:

\[
\begin{aligned}
D_{\mathrm{KL}}(P\Vert Q)
&=\sum_xp(x)\log_2p(x)-\sum_xp(x)\log_2q(x)\\
&=-H(P)+H(P,Q).
\end{aligned}
\]

Do đó:

\[
\boxed{H(P,Q)=H(P)+D_{\mathrm{KL}}(P\Vert Q).}
\]

Ba thành phần có ý nghĩa khác nhau:

| Đại lượng | Ý nghĩa |
|---|---|
| \(H(P)\) | Bất định của nguồn nếu dùng đúng phân bố |
| \(H(P,Q)\) | Độ bất ngờ trung bình của dữ liệu nguồn khi đánh giá bằng mô hình |
| \(D_{\mathrm{KL}}(P\Vert Q)\) | Phần dư trung bình do dùng \(Q\) thay \(P\) |

Với \(P\) giữ cố định, tối thiểu hóa entropy chéo theo \(Q\) tương đương tối thiểu hóa KL theo hướng \(P\Vert Q\), vì \(H(P)\) không đổi.

Nếu đồng thời thay \(P\), không còn được xem entropy nguồn là một hằng số chung để so sánh những giá trị entropy chéo.

## 4. Vì sao KL không âm?

Giả sử hỗ trợ phù hợp. Dùng logarit tự nhiên trước, vì đổi cơ số chỉ nhân với số dương. Bất đẳng thức:

\[
-\ln u\ge1-u,\qquad u>0
\]

cho, với \(u=q(x)/p(x)\):

\[
p(x)\ln\frac{p(x)}{q(x)}\ge p(x)-q(x).
\]

Cộng trên tập \(S=\{x:p(x)>0\}\):

\[
\sum_{x\in S}p(x)\ln\frac{p(x)}{q(x)}
\ge1-\sum_{x\in S}q(x)\ge0.
\]

Vậy:

\[
\boxed{D_{\mathrm{KL}}(P\Vert Q)\ge0.}
\]

Đẳng thức chỉ xảy ra khi \(q(x)=p(x)\) trên hỗ trợ của \(P\), đồng thời không còn khối xác suất của \(Q\) ở ngoài hỗ trợ đó. Tức:

\[
\boxed{D_{\mathrm{KL}}(P\Vert Q)=0\iff P=Q.}
\]

Hệ quả:

\[
\boxed{H(P,Q)\ge H(P),}
\]

và giá trị nhỏ nhất trên mọi phân bố \(Q\) đạt tại \(Q=P\).

### 4.1. Mỗi hạng KL không nhất thiết không âm

Nếu \(q(x)>p(x)\), thì \(\log(p(x)/q(x))<0\). Một số hạng có thể âm, nhưng tổng có trọng số trên toàn bộ phân bố không âm.

Tương tự, trên một ký hiệu cụ thể, dùng \(Q\) có thể cho lượng tự thông tin thấp hơn dùng \(P\). Điều không thể cải thiện là **trung bình theo nguồn \(P\)** khi so với đúng phân bố nguồn.

## 5. Ví dụ số: cùng nguồn, ba mô hình

Cho nguồn:

\[
P=(1/2,1/4,1/4)
\]

trên ba ký hiệu \(A,B,C\). Entropy:

\[
H(P)=\frac12\cdot1+\frac14\cdot2+\frac14\cdot2
=1{,}5\text{ bit}.
\]

Xét ba mô hình:

| Mô hình | Phân bố \(Q\) | \(H(P,Q)\) | \(D_{\mathrm{KL}}(P\Vert Q)\) |
|---|---|---:|---:|
| Đúng nguồn | \((1/2,1/4,1/4)\) | 1,5 | 0 |
| Đều trên ba ký hiệu | \((1/3,1/3,1/3)\) | \(\log_23\approx1{,}5850\) | Khoảng 0,0850 |
| Đánh giá thấp A, cao B | \((1/4,1/2,1/4)\) | 1,75 | 0,25 |

Ví dụ mô hình cuối:

\[
\begin{aligned}
H(P,Q)
&=-\frac12\log_2\frac14
-\frac14\log_2\frac12
-\frac14\log_2\frac14\\
&=1+\frac14+\frac12\\
&=1{,}75.
\end{aligned}
\]

Phần dư do sai mô hình là \(1{,}75-1{,}5=0{,}25\) bit mỗi ký hiệu theo trung bình nguồn.

Mô hình đánh giá thấp ký hiệu phổ biến A phải trả giá nhiều hơn lợi ích từ việc gán xác suất cao cho B ít xuất hiện hơn.

### Mô hình đều có ý nghĩa đặc biệt

Nếu \(Q\) đều trên \(m\) ký hiệu, thì \(-\log_2q(x)=\log_2m\) với mọi \(x\), nên:

\[
H(P,Q)=\log_2m
\]

bất kể nguồn \(P\) phân bố ra sao trên tập đó. Khi \(P\) không đều, phần dư bằng \(\log_2m-H(P)\).

## 6. Entropy chéo và KL không phải khoảng cách đối xứng

Đổi vai trò nguồn và mô hình thường làm giá trị thay đổi:

\[
H(P,Q)\ne H(Q,P),
\]

\[
D_{\mathrm{KL}}(P\Vert Q)\ne D_{\mathrm{KL}}(Q\Vert P).
\]

Lý do: hướng kỳ vọng thay đổi. Một kết quả phổ biến theo \(P\) có thể hiếm theo \(Q\), nên mức phạt trung bình khi đổi hướng khác nhau.

### Ví dụ nhị phân

Cho:

\[
P=(0{,}9,0{,}1),
\qquad Q=(0{,}5,0{,}5).
\]

Vì \(Q\) đều:

\[
H(P,Q)=1\text{ bit}.
\]

Nhưng:

\[
H(Q,P)=-\frac12\log_20{,}9-\frac12\log_20{,}1
\approx1{,}7370\text{ bit}.
\]

Entropy của \(P\) khoảng 0,4690, nên:

\[
D_{\mathrm{KL}}(P\Vert Q)\approx0{,}5310,
\]

còn:

\[
D_{\mathrm{KL}}(Q\Vert P)\approx0{,}7370.
\]

KL không phải một metric: ngoài việc không đối xứng, nó không thỏa mọi tính chất của khoảng cách như bất đẳng thức tam giác. Có thể gọi nó là độ sai khác theo một hướng, nhưng không suy các quy tắc hình học của khoảng cách thông thường từ tên gọi đó.

Entropy chéo còn chứa entropy nguồn, nên không bằng 0 ngay cả khi hai phân bố giống nhau, trừ khi nguồn tập trung tại một ký hiệu.

## 7. Diễn giải qua độ dài mã lý tưởng

Một ký hiệu được mô hình \(Q\) gán xác suất \(q(x)\) có độ dài mô tả lý tưởng:

\[
\ell_Q(x)=-\log_2q(x).
\]

Nếu nguồn thật là \(P\), độ dài lý tưởng trung bình là:

\[
\mathbb E_P[\ell_Q(X)]=H(P,Q).
\]

Dùng đúng nguồn cho mức \(H(P)\). Chênh lệch:

\[
H(P,Q)-H(P)=D_{\mathrm{KL}}(P\Vert Q)
\]

là phần dư mã hóa trung bình ở mức mô tả lý tưởng.

### 7.1. Độ dài lý tưởng không luôn là số bit nguyên của một ký hiệu

Một mã nhị phân cụ thể phải có cấu trúc giải mã hợp lệ, độ dài nguyên và có thể có chi phí mô tả bảng mã hoặc kết thúc khối.

Có thể dùng các độ dài kiểu Shannon \(\lceil-\log_2q(x)\rceil\) cho các ký hiệu có xác suất mô hình dương để xây mã tiền tố phù hợp, với độ dài trung bình nhỏ hơn \(H(P,Q)+1\) trong mô hình hữu hạn đó.

Kỹ thuật mã hóa theo khối hoặc các cơ chế khác có thể giảm phần làm tròn trên mỗi ký hiệu trong những điều kiện thích hợp. Vì vậy, diễn giải entropy chéo là một mốc lý tưởng hoặc tiệm cận cần được phân biệt với kích thước chính xác của một tệp nén cụ thể.

### 7.2. Xác suất bằng 0 là một vấn đề mô hình thật sự

Nếu \(q(x)=0\), độ dài lý tưởng của ký hiệu đó không hữu hạn. Một hệ thống thực tế có thể cần một cơ chế dự phòng hoặc mô hình cho ký hiệu chưa thấy.

Việc làm trơn để cho xác suất dương có thể tránh sự kiện bất khả thi giả tạo, nhưng nó thay \(Q\). Cần phân tích mô hình đã làm trơn thay vì nói entropy chéo của mô hình cũ bỗng trở thành hữu hạn.

## 8. Mất mát logarit trên dữ liệu quan sát

Cho dữ liệu \(x_1,\ldots,x_n\), \(n>0\), và mô hình \(Q\). Mất mát logarit trung bình là:

\[
\widehat L(Q)=-\frac1n\sum_{i=1}^{n}\log_2q(x_i).
\]

Gọi \(\widehat P_n\) là phân bố thực nghiệm, với:

\[
\widehat p_n(x)=\frac{\#\{i:x_i=x\}}n.
\]

Gom các quan sát cùng giá trị:

\[
\boxed{\widehat L(Q)=H(\widehat P_n,Q).}
\]

Đây là một entropy chéo với nguồn thực nghiệm.

Nếu dữ liệu i.i.d. theo \(P\) và mô hình \(Q\) được giữ cố định độc lập với mẫu đang đánh giá, kỳ vọng của mất mát thực nghiệm bằng \(H(P,Q)\), khi các đại lượng hữu hạn.

Nếu chính mẫu đó được dùng để chọn \(Q\), không thể giữ nguyên lập luận “\(Q\) cố định” rồi xem điểm huấn luyện là đánh giá không thiên lệch của dự đoán ngoài mẫu. Quá trình chọn mô hình có thể tận dụng cả nhiễu của mẫu.

### 8.1. Liên hệ với hợp lý cực đại

Với mô hình i.i.d. có tham số \(\theta\):

\[
L(\theta;\mathbf x)=\prod_iq_\theta(x_i).
\]

Tối đa hóa log-hợp lý tương đương tối thiểu hóa:

\[
-\frac1n\sum_i\log q_\theta(x_i).
\]

Do đó:

\[
\boxed{\text{MLE}\quad\Longleftrightarrow\quad
\text{tối thiểu hóa entropy chéo thực nghiệm}}
\]

trong cơ chế hợp lý đó. Cơ số logarit chỉ nhân mục tiêu với một hằng số dương, nên không thay vị trí cực tiểu.

Đẳng thức:

\[
H(\widehat P_n,Q_\theta)
=H(\widehat P_n)+D_{\mathrm{KL}}(\widehat P_n\Vert Q_\theta)
\]

cho một cách nhìn khác: trên dữ liệu cố định, entropy thực nghiệm không đổi, nên tối ưu là tìm mô hình gần phân bố thực nghiệm nhất theo hướng KL này trong họ mô hình cho phép.

Họ mô hình có thể không chứa phân bố thực nghiệm hoặc phân bố thật. Khi đó cực tiểu trong họ không nhất thiết có KL bằng 0.

## 9. Phân loại nhiều lớp và nhãn one-hot

Với một đầu vào \(x\), mô hình dự đoán xác suất các lớp:

\[
q_1(x),\ldots,q_k(x),
\qquad \sum_jq_j(x)=1.
\]

Nhãn quan sát \(y\) có thể mã hóa bằng vector one-hot \(t\), với \(t_y=1\) và các phần tử khác bằng 0. Mất mát entropy chéo của quan sát đó là:

\[
\boxed{\ell(x,y)=-\sum_jt_j\log q_j(x)=-\log q_y(x).}
\]

Chỉ xác suất của lớp thật xuất hiện trực tiếp trong công thức mẫu. Nhưng vì tổng các xác suất dự đoán bằng 1, thay một lớp cũng liên hệ với các lớp còn lại.

Nhãn one-hot của một quan sát không có nghĩa phân bố thật \(P(Y\mid X=x)\) bắt buộc tập trung tại nhãn đó. Một đầu vào có thể có bất định nhãn; one-hot chỉ ghi một kết quả đã quan sát.

### 9.1. Mức phạt cho dự đoán tự tin sai

Dùng logarit tự nhiên trong các con số sau:

| Xác suất mô hình gán cho lớp thật | Mất mát \(-\ln q_y\) |
|---:|---:|
| 0,9 | Khoảng 0,1054 |
| 0,5 | Khoảng 0,6931 |
| 0,1 | Khoảng 2,3026 |
| 0,001 | Khoảng 6,9078 |

Gán xác suất cực thấp cho một kết quả thực sự xuất hiện bị phạt mạnh. Điều này khác một thước đo chỉ đếm dự đoán đúng hay sai theo lớp có xác suất lớn nhất.

### 9.2. Entropy chéo thấp hơn không luôn nghĩa độ chính xác phân loại cao hơn

Xét hai quan sát nhị phân, đều có nhãn thật là 1:

- Mô hình A gán xác suất lớp thật lần lượt 0,6 và 0,6: cả hai được phân loại đúng theo ngưỡng 0,5.
- Mô hình B gán 0,99 và 0,49: chỉ một quan sát được phân loại đúng.

Mất mát trung bình theo nat:

\[
L_A=-\ln0{,}6\approx0{,}5108,
\]

\[
L_B=-\frac12(\ln0{,}99+\ln0{,}49)\approx0{,}3617.
\]

B có entropy chéo thấp hơn nhưng độ chính xác trên hai quan sát thấp hơn. Hai thước đo đánh giá hai mục tiêu khác nhau; không thể thay cái này bằng cái kia trong mọi so sánh.

## 10. Phân bố có điều kiện và phần sai khác dự đoán

Cho phân bố thật \(P(X,Y)\), và mô hình dự đoán \(Q(Y\mid X)\). Mất mát kỳ vọng là:

\[
\mathcal L(Q)=\mathbb E_{(X,Y)\sim P}[-\log_2q(Y\mid X)].
\]

Với mỗi đầu vào có xác suất dương, áp dụng đẳng thức entropy chéo cho phân bố nhãn có điều kiện rồi lấy trung bình:

\[
\boxed{
\mathcal L(Q)
=H_P(Y\mid X)
+\mathbb E_{X\sim P}
\left[D_{\mathrm{KL}}\bigl(P(Y\mid X)\Vert Q(Y\mid X)\bigr)\right].
}
\]

Hạng đầu là bất định nhãn còn lại dù biết đầu vào, theo phân bố thật. Hạng sau là sai khác của mô hình dự đoán, tính trung bình theo phân bố đầu vào.

Nếu được chọn mọi phân bố dự đoán mà không có ràng buộc, mất mát kỳ vọng nhỏ nhất đạt khi:

\[
Q(Y\mid X)=P(Y\mid X)
\]

ở những đầu vào có xác suất dương. Đây là lý do log-loss khuyến khích báo đúng phân bố xác suất, chứ không chỉ chọn một nhãn thắng.

Trong một lớp mô hình hữu hạn khả năng biểu diễn, không chắc có thể đạt bằng phân bố thật. Dữ liệu hữu hạn, quá trình tối ưu và sự thay đổi phân bố đầu vào còn có thể tạo thêm khoảng cách giữa phân tích lý tưởng với mô hình thực tế.

Không diễn giải mất mát huấn luyện thấp như chứng minh đã biết phân bố thật hoặc đã có xác suất dự đoán đáng tin ở mọi nhóm.

## 11. Dạng nhị phân và biểu diễn bằng logits

Với nhãn \(y\in\{0,1\}\) và dự đoán \(q=P_\theta(Y=1\mid x)\), mất mát logarit nhị phân là:

\[
\boxed{\ell(y,q)=-y\ln q-(1-y)\ln(1-q).}
\]

Công thức ở phần này dùng nat. Khi cần bit, chia toàn bộ cho \(\ln2\).

Nếu \(q=\sigma(z)=1/(1+e^{-z})\), trong đó \(z\) là logit, ta có:

\[
\ell(y,z)=\log(1+e^z)-yz.
\]

Một dạng ổn định hơn về số là:

\[
\boxed{\ell(y,z)=\max(z,0)-yz+\ln(1+e^{-|z|}).}
\]

Công thức tránh tính trực tiếp \(e^z\) quá lớn và tránh lấy log của một xác suất đã bị làm tròn về 0 hoặc 1 trong những tình huống số học thông thường.

Đạo hàm theo logit:

\[
\boxed{\frac{\partial\ell}{\partial z}=\sigma(z)-y.}
\]

Đây là một lý do biểu diễn logit thuận tiện cho tối ưu, nhưng không thay đổi định nghĩa xác suất của mất mát.

### Nhiều lớp và log-sum-exp

Với logits \(z_1,\ldots,z_k\), softmax cho:

\[
q_j=\frac{e^{z_j}}{\sum_re^{z_r}}.
\]

Mất mát lớp thật \(y\):

\[
\ell=\log\left(\sum_re^{z_r}\right)-z_y.
\]

Có thể tính log-sum-exp bằng cách trừ giá trị logit lớn nhất trước khi lấy hàm mũ rồi cộng lại sau. Đây là cách tính cùng mục tiêu toán học ổn định hơn, không phải một định nghĩa mất mát mới.

Cắt xác suất dưới một ngưỡng dương rồi lấy log cũng có thể tránh một số lỗi số, nhưng nhìn chung nó sửa mục tiêu được đánh giá. Cần phân biệt tính lại chính xác bằng logits với thay đổi phân bố hoặc mất mát bằng một phép cắt.

## 12. Trọng số và thay đổi phân bố mục tiêu

Nếu gán trọng số \(w_j>0\) cho các lớp, mục tiêu ở một đầu vào cố định có thể thành:

\[
-\sum_jw_jp_j\log q_j.
\]

Đặt:

\[
Z=\sum_jw_jp_j,
\qquad
r_j=\frac{w_jp_j}{Z}.
\]

Khi đó mục tiêu bằng:

\[
Z\,H(R,Q),
\]

nên cực tiểu không ràng buộc đạt tại:

\[
\boxed{q_j=\frac{w_jp_j}{\sum_rw_rp_r}.}
\]

Nó không nói chung bằng \(p_j\). Trọng số đã thay đổi phân bố mục tiêu theo hướng ưu tiên các loại khác nhau.

Điều đó có thể có mục đích rõ ràng, nhưng đầu ra không tự tiếp tục là ước lượng trực tiếp của xác suất gốc. Nếu cần xác suất theo quần thể ban đầu, phải xét cách trọng số và thiết kế lấy mẫu thay đổi mục tiêu.

Tương tự, làm trơn nhãn thay vector one-hot bằng một phân bố có xác suất ở các lớp khác. Đây là một thay đổi mục tiêu hoặc giả thiết huấn luyện, không chỉ là một cách viết số học khác của cùng nhãn.

## 13. So sánh mô hình cần giữ cùng nguồn đánh giá

Nếu cùng \(P\), mô hình có entropy chéo thấp hơn có KL \(P\Vert Q\) thấp hơn. Nhưng nếu nguồn \(P\) đổi, entropy chéo có thể đổi chỉ vì mức bất định vốn có của dữ liệu đổi.

Ví dụ, một tập có nhãn rất dễ đoán có thể cho mất mát thấp hơn một tập có nhiều nhãn bất định, ngay cả khi mô hình ở tập thứ hai gần phân bố thật hơn theo phần dư KL.

Để đọc một so sánh hợp lý, cần giữ rõ:

- Tập đánh giá hoặc quần thể và cách lấy mẫu.
- Bộ nhãn và cách xử lý nhãn chưa thấy.
- Cơ số logarit và quy tắc lấy trung bình.
- Trọng số theo lớp hoặc theo quan sát.
- Mô hình đã được chọn bằng dữ liệu nào.

Trung bình mất mát trên mẫu xác nhận độc lập có thể giúp đánh giá dự đoán ngoài mẫu trong mô hình lấy mẫu phù hợp. Nó vẫn có dao động thống kê; một chênh lệch nhỏ cần được đọc cùng độ không chắc chắn và cách ghép quan sát.

Mất mát trung bình cũng có thể che nhóm nhỏ bị dự đoán rất kém. Khi mục tiêu yêu cầu, nên phân tích các nhóm có ý nghĩa đã được xác định và xem ảnh hưởng của một số dự đoán tự tin sai, thay vì chỉ đọc một tổng số.

## 14. Quy trình tính entropy chéo hữu hạn

Với các vector \(P,Q\), có thể dùng:

```text
function crossEntropy(P, Q):
    kiểm tra cùng tập ký hiệu
    kiểm tra các phần tử không âm và mỗi vector có tổng bằng 1

    total = 0
    for each symbol x:
        if P[x] == 0:
            continue
        if Q[x] == 0:
            return POSITIVE_INFINITY
        total = total - P[x] * log2(Q[x])

    return total
```

Không gọi `log2(0)` rồi nhân với 0, vì nhiều hệ số học máy sẽ tạo giá trị không xác định thay vì thực hiện quy ước giới hạn của toán học.

Các phép đối chiếu hữu ích:

\[
H(P,P)=H(P),
\]

\[
H(P,Q)-H(P)=D_{\mathrm{KL}}(P\Vert Q)\ge0.
\]

Nếu kết quả vi phạm đáng kể, cần kiểm tra chuẩn hóa, thứ tự ký hiệu, cơ số log và cách xử lý xác suất 0. Sai số làm tròn rất nhỏ khác với một vi phạm lớn do hai vector không biểu diễn đúng cùng bảng chữ cái.

Trong bài toán liên tục, có thể định nghĩa entropy chéo bằng mật độ và tích phân với điều kiện thích hợp. Khi đó entropy vi phân có thể âm và phụ thuộc đơn vị đo; không chuyển nguyên mọi trực giác không âm của entropy rời rạc sang trường hợp đó. Bài này giữ phạm vi phân bố hữu hạn để các đẳng thức và đơn vị được rõ ràng.

## 15. Các lỗi thường gặp

| Lỗi | Cách hiểu chính xác |
|---|---|
| Entropy chéo là khoảng cách bằng 0 khi hai phân bố giống nhau | Khi \(P=Q\), nó bằng \(H(P)\); KL mới bằng 0. |
| Đổi thứ tự \(P,Q\) không ảnh hưởng | Hướng kỳ vọng và phần hỗ trợ thay đổi, nên giá trị thường khác. |
| Mọi hạng trong tổng KL đều không âm | Một hạng có thể âm; toàn bộ tổng mới được bảo đảm không âm. |
| Có \(q(x)=0\) ở ký hiệu nguồn có thể phát ra vẫn cho mất mát hữu hạn | Entropy chéo theo mô hình đó bằng \(+\infty\). |
| Đầu vào đều thì mọi đại lượng sau biến đổi đều | Phải xem số hoặc khối tiền ảnh; phân bố mục tiêu có thể khác. |
| Mất mát one-hot nghĩa phân bố thật chắc chắn có một nhãn duy nhất | One-hot ghi một quan sát, không tự xác định phân bố điều kiện của nguồn. |
| Entropy chéo thấp hơn luôn làm accuracy cao hơn | Hai mục tiêu đánh giá thông tin khác nhau. |
| Huấn luyện tốt trên mẫu là đã có mất mát kỳ vọng thấp ngoài mẫu | Quá trình chọn mô hình có thể tận dụng nhiễu; cần thiết kế đánh giá phù hợp. |
| Gán trọng số lớp không thay ý nghĩa xác suất mục tiêu | Trọng số nói chung hướng cực tiểu về phân bố đã được tái trọng số. |
| Giá trị log-loss theo bit và nat so trực tiếp được | Cần đổi cơ số; cùng hiện tượng nhưng thang số khác. |

## 16. Bài tập tự kiểm tra

### Bài 1: Nguồn là một ký hiệu chắc chắn

Cho \(P=(1,0)\), \(Q=(1/4,3/4)\). Tính entropy, entropy chéo và KL theo bit.

**Gợi ý đối chiếu:** \(H(P)=0\), \(H(P,Q)=2\), \(D_{\mathrm{KL}}(P\Vert Q)=2\).

### Bài 2: Mô hình đều

Nguồn bất kỳ trên bốn ký hiệu được đánh giá bằng \(Q=(1/4,1/4,1/4,1/4)\). Entropy chéo bằng bao nhiêu?

**Gợi ý đối chiếu:** Bằng 2 bit vì mọi ký hiệu đều có lượng tự thông tin mô hình bằng 2. KL bằng \(2-H(P)\).

### Bài 3: Hỗ trợ không phù hợp

Cho \(P=(0{,}9,0{,}1)\), \(Q=(1,0)\). Có thể bỏ qua loại thứ hai vì chỉ có xác suất 0,1 không?

**Gợi ý đối chiếu:** Không. Loại đó có xác suất dương theo nguồn nhưng xác suất mô hình bằng 0, nên entropy chéo và KL theo hướng \(P\Vert Q\) đều vô hạn.

### Bài 4: Tính phần dư

Trên cùng nguồn có entropy 1,2 bit, mô hình A có entropy chéo 1,5 bit và B có 1,35 bit. Tính KL của mỗi mô hình theo hướng từ nguồn.

**Gợi ý đối chiếu:** Lần lượt 0,3 và 0,15 bit. Trong so sánh này nguồn được giữ cố định.

### Bài 5: MLE và entropy chéo

Dữ liệu có ba ký hiệu A và một ký hiệu B. Với mô hình Bernoulli cho A, viết mất mát entropy chéo thực nghiệm và tìm cực tiểu trên \([0,1]\).

**Gợi ý đối chiếu:** Mục tiêu là \(-\tfrac34\log p-\tfrac14\log(1-p)\), đạt cực tiểu tại \(p=3/4\), đúng với MLE.

### Bài 6: Trọng số lớp

Phân bố thật là \(P=(1/2,1/2)\), nhưng hai lớp có trọng số \((2,1)\). Phân bố \(Q\) nào tối thiểu hóa entropy chéo có trọng số trong lớp mọi phân bố hai loại?

**Gợi ý đối chiếu:** Chuẩn hóa \((2\cdot1/2,1\cdot1/2)\) cho \(Q=(2/3,1/3)\), không phải \((1/2,1/2)\).

### Bài 7: Dự đoán một quan sát

Một mô hình gán xác suất 0,01 cho nhãn thật. Mất mát theo nat là bao nhiêu? Nếu sửa thành 0,1 thì độ chính xác phân loại có nhất thiết thay đổi không?

**Gợi ý đối chiếu:** Mất mát đầu là \(-\ln0{,}01\approx4{,}6052\). Sửa xác suất có thể giảm mất mát nhưng chưa chắc đổi nhãn có xác suất lớn nhất, nên accuracy không nhất thiết đổi.

## 17. Những điều cần nắm vững

Entropy chéo lấy trung bình lượng tự thông tin của mô hình \(Q\) theo dữ liệu từ nguồn \(P\). Nó bằng entropy của nguồn cộng độ phân kỳ KL theo hướng \(P\Vert Q\). Với cùng nguồn, phần dư không âm và bằng 0 khi mô hình đúng phân bố.

Điều kiện hỗ trợ quyết định tính hữu hạn: không được gán xác suất 0 cho một ký hiệu có thể xuất hiện theo nguồn nếu muốn có mất mát kỳ vọng hữu hạn. Cơ số log, trọng số và quần thể đánh giá cũng phải được giữ rõ khi so sánh.

Trên dữ liệu i.i.d., tối đa hóa hợp lý tương đương tối thiểu hóa entropy chéo thực nghiệm. Trong dự đoán nhãn, log-loss khuyến khích mô tả đúng xác suất, nhưng không đồng nhất với accuracy, mức tin cậy ngoài mẫu hay chất lượng của mọi nhóm. Hiểu đúng phần bất định nguồn và phần sai khác mô hình là nền tảng để diễn giải công cụ này chính xác.