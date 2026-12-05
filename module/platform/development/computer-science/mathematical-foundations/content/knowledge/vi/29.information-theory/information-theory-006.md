# Entropy chéo và quan hệ với sai khác phân phối

## 1. Từ entropy đến entropy chéo

Trong lý thuyết thông tin, **entropy** đo mức độ bất định trung bình của một biến ngẫu nhiên. Với phân phối rời rạc \(P=(p_1,\ldots,p_m)\), entropy Shannon được định nghĩa bởi

\[
\boxed{H(P)=-\sum_{i=1}^{m}p_i\log p_i.}
\]

Quy ước \(0\log0=0\). Nếu dùng log cơ số 2, đơn vị là bit; nếu dùng log tự nhiên \(\ln\), đơn vị là nat.

Trong nhiều bài toán, ta biết dữ liệu được sinh theo một phân phối \(P\), nhưng dùng một phân phối mô hình \(Q=(q_1,\ldots,q_m)\) để dự đoán hoặc mã hóa dữ liệu. Khi đó, đại lượng quan trọng là **entropy chéo** (cross-entropy):

\[
\boxed{H(P,Q)=-\sum_{i=1}^{m}p_i\log q_i.}
\]

Ở đây:

- \(P\) là phân phối thật hoặc phân phối mục tiêu, dùng để lấy trung bình.
- \(Q\) là phân phối mô hình mà ta dùng để dự đoán hoặc mã hóa.
- \(H(P,Q)\) là số thông tin trung bình mà mô hình \(Q\) gán cho một kết quả được sinh theo \(P\).

Entropy \(H(P)\) đánh giá độ bất định khi mô tả dữ liệu bằng chính phân phối \(P\). Entropy chéo \(H(P,Q)\) đánh giá chi phí trung bình khi dữ liệu theo \(P\) nhưng ta dùng \(Q\) để mô tả.

Nếu tồn tại chỉ số \(i\) sao cho \(p_i>0\) nhưng \(q_i=0\), entropy chéo bằng \(+\infty\): mô hình gán xác suất bằng 0 cho một kết quả vẫn có thể xảy ra theo phân phối thật. Các số hạng có \(p_i=0\) được xem là đóng góp bằng 0.

## 2. Phân rã entropy chéo thành entropy và KL divergence

Một cách quan trọng để hiểu entropy chéo là phân rã nó thành entropy của phân phối thật và **độ phân kỳ Kullback–Leibler** (KL divergence):

\[
\boxed{H(P,Q)=H(P)+D_{\mathrm{KL}}(P\|Q).}
\]

Với phân phối rời rạc,

\[
D_{\mathrm{KL}}(P\|Q)
=\sum_{i=1}^{m}p_i\log\frac{p_i}{q_i}.
\]

Ta có thể chứng minh trực tiếp:

\[
\begin{aligned}
H(P)+D_{\mathrm{KL}}(P\|Q)
&=-\sum_i p_i\log p_i
+\sum_i p_i\log\frac{p_i}{q_i}\\
&=-\sum_i p_i\log q_i\\
&=H(P,Q).
\end{aligned}
\]

Đẳng thức này cho thấy entropy chéo gồm hai phần:

- \(H(P)\): mức bất định vốn có của dữ liệu theo phân phối thật.
- \(D_{\mathrm{KL}}(P\|Q)\): phần chi phí tăng thêm vì mô hình dùng \(Q\) thay cho \(P\).

Nếu giữ cố định \(P\), entropy \(H(P)\) không phụ thuộc vào mô hình \(Q\). Vì vậy, tối thiểu hóa entropy chéo theo \(Q\) tương đương với tối thiểu hóa \(D_{\mathrm{KL}}(P\|Q)\).

### 2.1. KL divergence không âm

Với các phân phối có cùng miền giá trị và \(P\) tuyệt đối liên tục so với \(Q\), ta có bất đẳng thức Gibbs:

\[
\boxed{D_{\mathrm{KL}}(P\|Q)\ge0.}
\]

Dấu bằng xảy ra khi và chỉ khi \(P=Q\) trên các kết quả có thể xảy ra (xét các phân phối rời rạc trên cùng không gian).

Có thể thấy tính không âm bằng bất đẳng thức \(\ln u\le u-1\). Với những chỉ số \(p_i>0\) và \(q_i>0\),

\[
\begin{aligned}
D_{\mathrm{KL}}(P\|Q)
&=-\sum_i p_i\ln\frac{q_i}{p_i}\\
&\ge-\sum_i p_i\left(\frac{q_i}{p_i}-1\right)\\
&=1-\sum_{i:p_i>0}q_i\\
&\ge0.
\end{aligned}
\]

Nếu \(q_i=0\) tại nơi \(p_i>0\), KL divergence là vô hạn và vẫn không âm. Điều kiện để đạt dấu bằng yêu cầu hai phân phối trùng nhau.

Từ phân rã entropy chéo và tính không âm của KL divergence:

\[
\boxed{H(P,Q)\ge H(P).}
\]

Mô hình dùng \(Q\) không thể có chi phí thông tin trung bình nhỏ hơn khi dùng chính phân phối \(P\), nếu hai đại lượng được xác định trong cùng điều kiện và có giá trị hữu hạn.

## 3. Ví dụ số: mô hình phân phối đều dự đoán dữ liệu lệch

Giả sử một biến có hai kết quả \(A,B\), phân phối thật là

\[
P(A)=0{,}7,\qquad P(B)=0{,}3.
\]

Một mô hình dự đoán cả hai kết quả với xác suất bằng nhau:

\[
Q(A)=0{,}5,\qquad Q(B)=0{,}5.
\]

Dùng log cơ số 2, entropy của phân phối thật là

\[
\begin{aligned}
H(P)
&=-0{,}7\log_2 0{,}7
-0{,}3\log_2 0{,}3\\
&\approx0{,}8813\text{ bit}.
\end{aligned}
\]

Entropy chéo khi dùng mô hình \(Q\):

\[
\begin{aligned}
H(P,Q)
&=-0{,}7\log_2 0{,}5
-0{,}3\log_2 0{,}5\\
&=1\text{ bit}.
\end{aligned}
\]

Vì thế,

\[
\begin{aligned}
D_{\mathrm{KL}}(P\|Q)
&=H(P,Q)-H(P)\\
&\approx1-0{,}8813\\
&=0{,}1187\text{ bit}.
\end{aligned}
\]

Phần \(0{,}1187\) bit là chi phí tăng thêm do mô hình dùng phân phối đều thay cho phân phối thật. Nếu mô hình dùng đúng \(Q=P\), KL divergence bằng 0 và entropy chéo bằng entropy của \(P\).

## 4. Sai khác phân phối có hướng

KL divergence thường được dùng để đo sai khác giữa hai phân phối, nhưng nó **không phải một khoảng cách metric**. Đặc biệt, nó không đối xứng:

\[
D_{\mathrm{KL}}(P\|Q)
\ne D_{\mathrm{KL}}(Q\|P)
\]

nói chung.

Trong ví dụ trên, nếu đảo vai trò hai phân phối:

\[
\begin{aligned}
D_{\mathrm{KL}}(Q\|P)
&=0{,}5\log_2\frac{0{,}5}{0{,}7}
+0{,}5\log_2\frac{0{,}5}{0{,}3}\\
&\approx0{,}1260\text{ bit}.
\end{aligned}
\]

Giá trị này khác \(D_{\mathrm{KL}}(P\|Q)\approx0{,}1187\) bit. Vì vậy, khi dùng ký hiệu \(D_{\mathrm{KL}}(P\|Q)\), cần nói rõ phân phối nào là phân phối lấy trung bình và phân phối nào là phân phối tham chiếu.

Sự bất đối xứng còn thể hiện ở điều kiện hỗ trợ. Nếu \(P\) gán xác suất dương cho một kết quả mà \(Q\) gán xác suất 0, \(D_{\mathrm{KL}}(P\|Q)\) vô hạn. Đảo chiều có thể cho một giá trị hữu hạn nếu \(Q\) không đặt xác suất ở nơi \(P\) bằng 0.

KL divergence cũng không thỏa mãn bất đẳng thức tam giác, nên không nên gọi nó là khoảng cách theo nghĩa toán học chặt chẽ. Cách gọi “độ phân kỳ” phản ánh chính xác hơn tính chất của đại lượng này.

## 5. Hướng của KL divergence ảnh hưởng đến cách so sánh

Hai hướng \(D_{\mathrm{KL}}(P\|Q)\) và \(D_{\mathrm{KL}}(Q\|P)\) có thể nhấn mạnh các dạng sai khác khác nhau.

- \(D_{\mathrm{KL}}(P\|Q)\) lấy trung bình theo \(P\). Mọi vùng có xác suất đáng kể dưới \(P\) nhưng bị \(Q\) bỏ qua sẽ bị phạt mạnh; nếu \(Q=0\) tại vùng đó thì giá trị là vô hạn.
- \(D_{\mathrm{KL}}(Q\|P)\) lấy trung bình theo \(Q\). Những vùng mà mô hình \(Q\) đặt xác suất nhưng \(P\) gần bằng 0 có thể bị phạt mạnh.

Do đó, lựa chọn hướng KL cần phù hợp với câu hỏi. Khi đánh giá mô hình dự đoán dữ liệu được sinh theo \(P\), đại lượng tự nhiên trong phân rã entropy chéo là \(D_{\mathrm{KL}}(P\|Q)\).

Một đại lượng đối xứng thường dùng là **Jensen–Shannon divergence**:

\[
\operatorname{JS}(P,Q)
=\frac12D_{\mathrm{KL}}(P\|M)
+\frac12D_{\mathrm{KL}}(Q\|M),
\qquad
M=\frac12(P+Q).
\]

Jensen–Shannon divergence đối xứng và hữu hạn với hai phân phối rời rạc trên cùng không gian khi dùng log cơ số 2. Căn bậc hai của nó là một metric. Tuy nhiên, trong huấn luyện mô hình phân loại thông thường, hàm mất mát entropy chéo thường được dùng trực tiếp vì có liên hệ rõ ràng với log-likelihood.

## 6. Entropy chéo trong phân loại nhiều lớp

Trong bài toán phân loại có \(m\) lớp, nhãn thật có thể được biểu diễn bằng vector one-hot \(y=(y_1,\ldots,y_m)\), trong đó \(y_i=1\) ở lớp đúng và bằng 0 ở các lớp còn lại. Mô hình trả về phân phối dự đoán \(q=(q_1,\ldots,q_m)\).

Entropy chéo cho một mẫu là

\[
\boxed{
L_{\mathrm{CE}}(y,q)
=-\sum_{i=1}^{m}y_i\log q_i.
}
\]

Với nhãn one-hot, chỉ số hạng của lớp đúng còn lại:

\[
\boxed{L_{\mathrm{CE}}=-\log q_{\text{đúng}}.}
\]

Ví dụ, nếu mô hình dự đoán xác suất lớp đúng là \(0{,}9\), mất mát là \(-\ln0{,}9\approx0{,}1054\) nat. Nếu chỉ dự đoán xác suất lớp đúng là \(0{,}2\), mất mát là \(-\ln0{,}2\approx1{,}6094\) nat. Mô hình bị phạt nhiều hơn khi gán xác suất thấp cho nhãn thực tế.

Nếu nhãn là phân phối mềm \(p=(p_1,\ldots,p_m)\), chẳng hạn nhãn được làm trơn hoặc biểu diễn nhiều mức độ thuộc lớp, mất mát là

\[
L_{\mathrm{CE}}(p,q)
=-\sum_{i=1}^{m}p_i\log q_i.
\]

Đây chính là entropy chéo giữa phân phối mục tiêu và phân phối dự đoán.

### 6.1. Mất mát trên một tập dữ liệu

Với \(n\) mẫu có nhãn one-hot \(y^{(1)},\ldots,y^{(n)}\), mô hình dự đoán \(q^{(j)}\) cho mẫu \(j\). Entropy chéo trung bình là

\[
\boxed{
\mathcal L_{\mathrm{CE}}
=-\frac1n\sum_{j=1}^{n}
\sum_{i=1}^{m}y_i^{(j)}\log q_i^{(j)}.
}
\]

Với nhãn cứng, công thức rút gọn thành

\[
\mathcal L_{\mathrm{CE}}
=-\frac1n\sum_{j=1}^{n}
\log q_{\text{nhãn đúng của mẫu }j}^{(j)}.
\]

Tối thiểu hóa mất mát này khuyến khích mô hình gán xác suất cao cho lớp đúng. Nó đánh giá cả chất lượng dự đoán xác suất, không chỉ việc lớp có xác suất lớn nhất có trùng nhãn hay không.

### 6.2. Liên hệ với maximum likelihood

Giả sử các nhãn quan sát độc lập có điều kiện theo đầu vào và tham số mô hình \(\theta\). Mô hình dự đoán \(q_\theta(y_j\mid x_j)\). Likelihood của toàn bộ nhãn là

\[
L(\theta)=\prod_{j=1}^{n}q_\theta(y_j\mid x_j).
\]

Log-likelihood âm trung bình:

\[
-\frac1n\log L(\theta)
=-\frac1n\sum_{j=1}^{n}
\log q_\theta(y_j\mid x_j).
\]

Đây chính là entropy chéo trung bình cho nhãn one-hot. Vì vậy, tối thiểu hóa entropy chéo tương đương với tối đa hóa log-likelihood của mô hình phân loại trên tập dữ liệu, khi dùng cùng mô hình và cách lấy mẫu.

## 7. Entropy chéo nhị phân

Với bài toán phân loại nhị phân, nhãn \(y\in\{0,1\}\) và mô hình dự đoán xác suất \(q=P(Y=1\mid x)\). Phân phối mục tiêu là \((y,1-y)\) khi \(y\) là nhãn cứng. Mất mát entropy chéo nhị phân (binary cross-entropy, BCE) là

\[
\boxed{
L_{\mathrm{BCE}}(y,q)
=-y\log q-(1-y)\log(1-q).
}
\]

Hai trường hợp:

- Nếu \(y=1\), mất mát là \(-\log q\).
- Nếu \(y=0\), mất mát là \(-\log(1-q)\).

Ví dụ, với \(y=1\), dự đoán \(q=0{,}8\) cho mất mát \(-\ln0{,}8\approx0{,}2231\) nat. Dự đoán \(q=0{,}1\) cho mất mát \(-\ln0{,}1\approx2{,}3026\) nat, vì mô hình rất tự tin vào lớp sai.

Với \(n\) mẫu, BCE trung bình là

\[
\mathcal L_{\mathrm{BCE}}
=-\frac1n\sum_{j=1}^{n}
\left[
y_j\log q_j+(1-y_j)\log(1-q_j)
\right].
\]

BCE là trường hợp hai lớp của entropy chéo nhiều lớp.

## 8. Tính ổn định số khi tính entropy chéo

Nếu mô hình xuất ra logits \(z_1,\ldots,z_m\), xác suất softmax là

\[
q_i=\frac{e^{z_i}}{\sum_{k=1}^{m}e^{z_k}}.
\]

Với nhãn đúng \(c\), mất mát entropy chéo có thể viết trực tiếp từ logits:

\[
\boxed{
-\log q_c
=\log\left(\sum_{k=1}^{m}e^{z_k}\right)-z_c.
}
\]

Khi tính trên máy tính, không nên luôn tính softmax rồi mới lấy log, vì số mũ có thể tràn hoặc xác suất rất nhỏ có thể bị làm tròn thành 0. Một cách ổn định là dùng hàm log-sum-exp:

\[
\operatorname{LSE}(z)
=a+\log\sum_{k=1}^{m}e^{z_k-a},
\qquad a=\max_k z_k.
\]

Khi đó mất mát bằng \(\operatorname{LSE}(z)-z_c\). Việc trừ giá trị lớn nhất \(a\) không làm thay đổi kết quả toán học, nhưng giúp các số mũ nằm trong khoảng an toàn hơn.

Trong triển khai thực tế, nên dùng hàm mất mát kết hợp logits của thư viện học máy nếu có. Nếu tự tính xác suất, cần xử lý giá trị bằng 0 và giới hạn số học phù hợp; không nên âm thầm thay mọi xác suất bằng một hằng số tùy ý mà không hiểu tác động lên mục tiêu tối ưu.

## 9. Mã hóa và ý nghĩa của chi phí entropy chéo

Trong mã hóa thông tin, nếu nguồn phát sinh ký hiệu theo phân phối \(P\), nhưng bộ mã được thiết kế theo phân phối \(Q\), độ dài mã trung bình lý tưởng là entropy chéo \(H(P,Q)\) khi dùng mã tối ưu theo \(Q\) trong điều kiện mã hóa phù hợp.

Nếu dùng đúng phân phối nguồn, chi phí trung bình lý tưởng là \(H(P)\). Phần chi phí tăng thêm do mô hình sai lệch là

\[
H(P,Q)-H(P)=D_{\mathrm{KL}}(P\|Q).
\]

Ví dụ, nếu dữ liệu thật xuất hiện theo \(P\) nhưng ta thiết kế bộ mã theo \(Q\), mô hình càng khác nguồn thì chi phí trung bình càng tăng. Với mã độ dài nguyên, có thể còn có phần chi phí làm tròn do ràng buộc độ dài mã, nhưng entropy chéo vẫn là đại lượng thông tin trung bình nền tảng.

Trong học máy, cách diễn giải tương tự: mô hình xác suất kém phù hợp với dữ liệu thật sẽ nhận mất mát log trung bình lớn hơn.

## 10. Phân phối liên tục và entropy chéo

Với hai phân phối liên tục có mật độ \(p(x)\) và \(q(x)\), entropy chéo được viết

\[
H(P,Q)=-\int p(x)\log q(x)\,dx.
\]

KL divergence:

\[
D_{\mathrm{KL}}(P\|Q)
=\int p(x)\log\frac{p(x)}{q(x)}\,dx.
\]

Nếu các tích phân được xác định và \(P\) tuyệt đối liên tục so với \(Q\), ta vẫn có phân rã

\[
H(P,Q)=h(P)+D_{\mathrm{KL}}(P\|Q),
\]

trong đó \(h(P)=-\int p(x)\log p(x)\,dx\) là entropy vi phân.

Cần chú ý entropy vi phân khác entropy rời rạc: nó có thể âm và phụ thuộc vào đơn vị đo của biến. Do đó, không nên áp dụng máy móc mọi cách diễn giải của entropy rời rạc cho entropy vi phân. KL divergence vẫn không âm và không phụ thuộc vào việc đổi đơn vị theo cùng cách mà entropy vi phân thay đổi.

## 11. Những nhầm lẫn thường gặp

- **Nhầm entropy với entropy chéo:** entropy dùng phân phối \(P\) ở cả hai vị trí; entropy chéo lấy dữ liệu theo \(P\) nhưng đánh giá bằng xác suất \(Q\).
- **Coi entropy chéo là khoảng cách đối xứng:** \(H(P,Q)\) và \(H(Q,P)\) thường khác nhau.
- **Cho rằng KL divergence là metric:** KL không đối xứng và không thỏa mãn bất đẳng thức tam giác.
- **Bỏ qua hướng của KL:** \(D_{\mathrm{KL}}(P\|Q)\) lấy trung bình theo \(P\), còn \(D_{\mathrm{KL}}(Q\|P)\) lấy trung bình theo \(Q\).
- **Để mô hình gán xác suất 0 cho kết quả có thể xảy ra:** điều này làm entropy chéo và KL theo hướng tương ứng trở thành vô hạn.
- **Đánh giá phân loại chỉ bằng accuracy:** hai mô hình có cùng nhãn dự đoán nhưng xác suất tự tin khác nhau có thể có entropy chéo rất khác.
- **Tính softmax rồi log một cách thiếu ổn định:** nên dùng log-softmax hoặc log-sum-exp để tránh tràn số và hụt số.
- **Nhầm log cơ số 2 với log tự nhiên:** giá trị số thay đổi theo cơ số log; cơ số 2 cho bit, log tự nhiên cho nat.

## 12. Bài tập tự kiểm tra

**Bài 1.** Cho \(P=(0{,}8,0{,}2)\) và \(Q=(0{,}6,0{,}4)\). Viết công thức entropy \(H(P)\), entropy chéo \(H(P,Q)\) và KL divergence \(D_{\mathrm{KL}}(P\|Q)\). Giải thích quan hệ giữa ba đại lượng.

**Bài 2.** Vì sao \(D_{\mathrm{KL}}(P\|Q)\) có thể vô hạn nếu tồn tại kết quả có \(p_i>0\) nhưng \(q_i=0\)?

**Bài 3.** Một mô hình phân loại có nhãn thật là lớp 2. Hai mô hình lần lượt dự đoán xác suất lớp 2 là 0,9 và 0,3. So sánh mất mát entropy chéo với log tự nhiên.

**Bài 4.** Chứng minh tối thiểu hóa entropy chéo theo \(Q\) tương đương tối thiểu hóa \(D_{\mathrm{KL}}(P\|Q)\) khi \(P\) cố định.

**Bài 5.** Phân biệt \(D_{\mathrm{KL}}(P\|Q)\) và \(D_{\mathrm{KL}}(Q\|P)\). Vì sao không thể tùy ý đảo hai phân phối?

**Bài 6.** Với bài toán nhị phân, viết công thức binary cross-entropy và giải thích hai trường hợp nhãn 0 và nhãn 1.

**Đáp án kiểm tra:**

- Bài 1:

\[
H(P)=-0{,}8\log 0{,}8-0{,}2\log0{,}2,
\]

\[
H(P,Q)=-0{,}8\log0{,}6-0{,}2\log0{,}4,
\]

\[
D_{\mathrm{KL}}(P\|Q)
=0{,}8\log\frac{0{,}8}{0{,}6}
+0{,}2\log\frac{0{,}2}{0{,}4}.
\]

Ba đại lượng thỏa mãn \(H(P,Q)=H(P)+D_{\mathrm{KL}}(P\|Q)\).

- Bài 2: Khi \(p_i>0\) nhưng \(q_i=0\), mô hình gán xác suất 0 cho một kết quả có thể xảy ra. Số hạng \(p_i\log(p_i/q_i)\) được hiểu là \(+\infty\).
- Bài 3: Với log tự nhiên, mô hình đầu có mất mát \(-\ln0{,}9\approx0{,}1054\) nat; mô hình sau có mất mát \(-\ln0{,}3\approx1{,}2040\) nat. Mô hình đầu gán xác suất cao hơn cho lớp đúng nên có mất mát thấp hơn.
- Bài 4: Vì \(H(P,Q)=H(P)+D_{\mathrm{KL}}(P\|Q)\) và \(H(P)\) không phụ thuộc \(Q\), hai bài toán tối ưu có cùng nghiệm theo \(Q\).
- Bài 5: KL theo hướng \(P\|Q\) lấy kỳ vọng log-tỷ số theo \(P\); hướng \(Q\|P\) lấy kỳ vọng theo \(Q\). Hai giá trị nói chung khác nhau, đặc biệt khi hai phân phối có vùng hỗ trợ khác nhau.
- Bài 6:

\[
L_{\mathrm{BCE}}(y,q)
=-y\log q-(1-y)\log(1-q).
\]

Nếu \(y=1\), mất mát là \(-\log q\); nếu \(y=0\), mất mát là \(-\log(1-q)\).

Entropy chéo đánh giá chi phí khi mô tả dữ liệu theo một phân phối mục tiêu bằng phân phối mô hình. Phân rã \(H(P,Q)=H(P)+D_{\mathrm{KL}}(P\|Q)\) cho thấy phần chênh lệch so với entropy tối ưu chính là độ phân kỳ giữa hai phân phối. Mối liên hệ này giải thích vì sao entropy chéo được dùng rộng rãi trong mã hóa thông tin, ước lượng phân phối và huấn luyện mô hình phân loại.
