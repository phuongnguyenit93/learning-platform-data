# Xác suất có điều kiện và quy tắc Bayes

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Hiểu **xác suất có điều kiện** \(P(A\mid B)\), phân biệt nó với \(P(B\mid A)\) và giải thích ý nghĩa của mẫu số.
2. Tính xác suất giao, xác suất toàn phần và áp dụng **quy tắc Bayes** để cập nhật đánh giá một giả thuyết khi có bằng chứng mới.
3. Đọc bảng nhầm lẫn của một hệ thống cảnh báo: **độ nhạy, độ đặc hiệu, tỷ lệ dương tính giả, độ chính xác của cảnh báo (precision/PPV)** và xác suất sau kết quả âm tính.
4. Giải thích **base-rate effect**: một mô hình phát hiện có độ nhạy cao vẫn có thể đưa ra nhiều cảnh báo không đúng khi sự kiện mục tiêu hiếm.
5. Nhận diện tác động của **cách lấy mẫu, thiên lệch chọn mẫu, nhãn thiếu, thay đổi tỷ lệ nền và phụ thuộc giữa các bằng chứng** tới kết quả Bayes.
6. Tính và kiểm tra các xác suất bằng Python hoặc R, sau đó diễn giải thành khuyến nghị có điều kiện, không đồng nhất xác suất với khẳng định chắc chắn hay quan hệ nhân quả.

Trong module **DATA_ANALYTICS**, người phân tích chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu, sử dụng Python hoặc R để khám phá, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo, rồi đưa ra khuyến nghị có căn cứ. Trong phần **Xác suất và lấy mẫu**, xác suất có điều kiện và Bayes là công cụ để trả lời các câu hỏi như: “Trong các đơn bị cảnh báo, bao nhiêu đơn thực sự có gian lận?”, “Kết quả một phép kiểm tra làm mức tin tưởng thay đổi ra sao?” và “Mẫu đang quan sát có phản ánh tỷ lệ thực tế của quần thể hay không?”.

**Trọng tâm của bài:** Khi có bằng chứng \(B\), ta muốn ước lượng khả năng của giả thuyết \(A\). Phải biết **tỷ lệ nền của \(A\)** và **bằng chứng xuất hiện thường xuyên đến mức nào khi \(A\) đúng hoặc sai**; không thể chỉ nhìn một tỷ lệ rồi đảo chiều kết luận.

## 1. Sự kiện, không gian mẫu và xác suất có điều kiện

Trong ví dụ của bài, ta chọn ngẫu nhiên **một đơn hàng** từ một tập đơn đủ điều kiện. Một **sự kiện** là một điều kiện đúng/sai về đơn đó:

- \(F\): đơn **thực sự gian lận**, theo định nghĩa nhãn đã xác minh.
- \(+\): hệ thống **phát cảnh báo** gian lận.
- \(-\): hệ thống **không phát cảnh báo**.
- \(\bar F\): đơn **không gian lận**; dấu gạch phía trên chỉ **biến cố bổ sung**.

**Không gian mẫu** là tập các đơn được xét. Việc chọn một đơn ngẫu nhiên và điều kiện “gian lận” phải được xác định trên **cùng quần thể và kỳ quan sát**. Nếu đổi từ “mọi đơn” sang “đơn do chuyên viên kiểm tra”, ta đã đổi không gian mẫu, vì vậy tỷ lệ có thể khác.

### 1.1. Xác suất vô điều kiện

Xác suất \(P(F)\) là tỷ lệ/khả năng một đơn bất kỳ thuộc quần thể xác định là gian lận. Nếu trong 10.000 đơn có 200 đơn gian lận, tần suất thực nghiệm của \(F\) là:

\[
P(F)\approx\frac{200}{10.000}=0{,}02=2\%.
\]

Ký hiệu **\(\approx\)** nhấn mạnh rằng tỷ lệ trong một bộ dữ liệu quan sát được có thể được dùng làm **ước lượng** cho xác suất của quần thể lớn hơn. Khi bàn riêng về phép chọn ngẫu nhiên đều trong chính 10.000 đơn đó, tỷ lệ \(200/10.000\) là xác suất **chính xác của phép chọn đã định nghĩa**.

### 1.2. Xác suất có điều kiện

Với \(P(B)>0\), xác suất của \(A\) **khi biết \(B\) đã xảy ra** được định nghĩa:

\[
\boxed{P(A\mid B)=\frac{P(A\cap B)}{P(B)}}.
\]

Trong đó:

- \(A\cap B\): cả hai điều kiện đều đúng.
- \(P(B)\): xác suất của **điều kiện được biết**, chính là **mẫu số**.
- Dấu \(\mid\) đọc là “với điều kiện” hoặc “biết rằng”.

Ví dụ: **\(P(F\mid +)\)** đọc là “xác suất một đơn **thực sự gian lận**, **biết rằng** hệ thống đã cảnh báo”. Mẫu số phải là **tất cả các đơn bị cảnh báo**, không phải tất cả đơn gian lận.

Ngược lại, **\(P(+\mid F)\)** là “xác suất hệ thống cảnh báo **trong số các đơn thực sự gian lận**”. Mẫu số là **tất cả các đơn gian lận**. Hai biểu thức **không thể đảo cho nhau**.

### 1.3. Một ví dụ nhỏ về mẫu số

Giả sử chỉ để minh họa có 100 khách, trong đó 30 người dùng ứng dụng, 20 người mua sản phẩm A, và 12 người **vừa dùng ứng dụng vừa mua A**:

\[
P(\text{mua A}\mid\text{dùng app})=\frac{12}{30}=40\%.
\]

\[
P(\text{dùng app}\mid\text{mua A})=\frac{12}{20}=60\%.
\]

Tử số đều là **12 khách**, nhưng hai câu hỏi có **hai mẫu số khác nhau**. Bộ 100 khách này là một **tình huống độc lập** để làm rõ ký hiệu, không cộng với ví dụ đơn gian lận ở các mục sau.

## 2. Bộ dữ liệu xuyên suốt: hệ thống cảnh báo gian lận

Giả sử một hệ thống chấm điểm đơn hàng vận hành trên **10.000 đơn trong một kỳ**, mỗi đơn có đúng một nhãn đã được xác minh và một quyết định cảnh báo. Đây là **dữ liệu giả định phục vụ học tập**, không phải đặc tính hay hiệu năng của một hệ thống ngoài đời.

Quần thể thực tế trong ví dụ có:

- **200 đơn gian lận**, tức **2%**.
- **9.800 đơn không gian lận**, tức **98%**.
- Trong 200 đơn gian lận, hệ thống cảnh báo **180**, bỏ sót **20**.
- Trong 9.800 đơn không gian lận, hệ thống cảnh báo nhầm **490**, không cảnh báo **9.310**.

### 2.1. Bảng 2 × 2

| Kết quả hệ thống | Thực sự gian lận \(F\) | Không gian lận \(\bar F\) | Tổng |
| --- | ---: | ---: | ---: |
| **Cảnh báo (+)** | **180**: TP | **490**: FP | **670** |
| **Không cảnh báo (−)** | **20**: FN | **9.310**: TN | **9.330** |
| **Tổng** | **200** | **9.800** | **10.000** |

TP (*true positive*), FP (*false positive*), FN (*false negative*) và TN (*true negative*) mô tả bốn loại kết quả:

- **TP:** cảnh báo đúng một đơn gian lận.
- **FP:** cảnh báo nhầm một đơn không gian lận.
- **FN:** không cảnh báo một đơn gian lận.
- **TN:** không cảnh báo đúng một đơn không gian lận.

**Kiểm tra số học:** 180 + 490 = 670 cảnh báo; 20 + 9.310 = 9.330 không cảnh báo; 670 + 9.330 = 10.000. Tổng theo cột cũng phải khớp: 180 + 20 = 200; 490 + 9.310 = 9.800.

### 2.2. Đừng nhầm tỷ lệ phát hiện với độ đúng của cảnh báo

**Độ nhạy (sensitivity/recall/TPR)** cho biết hệ thống bắt được bao nhiêu trong số các đơn **thực sự gian lận**:

\[
P(+\mid F)=\frac{180}{200}=90\%.
\]

**Độ đặc hiệu (specificity/TNR)** cho biết hệ thống bỏ qua đúng bao nhiêu trong số các đơn **không gian lận**:

\[
P(-\mid\bar F)=\frac{9.310}{9.800}=95\%.
\]

**Tỷ lệ dương tính giả (FPR)** là:

\[
P(+\mid\bar F)=\frac{490}{9.800}=5\%.
\]

**Tỷ lệ âm tính giả (FNR)** là:

\[
P(-\mid F)=\frac{20}{200}=10\%.
\]

Trong một bài toán nhị phân với nhãn đầy đủ, FPR = 1 − specificity và FNR = 1 − sensitivity. Các tỷ lệ này **điều kiện trên trạng thái thật**, không phải trên kết quả cảnh báo.

Đội vận hành lại muốn hỏi: **“Trong 670 đơn bị cảnh báo, tỷ lệ thực sự gian lận là bao nhiêu?”** Đây là:

\[
P(F\mid +)=\frac{180}{670}
\approx 26{,}87\%.
\]

Mặc dù **độ nhạy tới 90%**, chỉ **khoảng 26,87% số cảnh báo** là đúng trong bộ dữ liệu này. Nguyên nhân chính là **gian lận hiếm (2%)**, trong khi **5% của 9.800 đơn hợp lệ** vẫn tạo ra **490 cảnh báo nhầm**, nhiều hơn 180 cảnh báo đúng.

## 3. Quy tắc nhân và xác suất toàn phần

### 3.1. Quy tắc nhân

Từ định nghĩa xác suất có điều kiện:

\[
P(A\cap B)=P(B)\,P(A\mid B).
\]

Đồng thời, nếu \(P(A)>0\):

\[
P(A\cap B)=P(A)\,P(B\mid A).
\]

Vì vậy:

\[
\boxed{P(A)\,P(B\mid A)=P(B)\,P(A\mid B)}.
\]

Với ví dụ gian lận:

\[
P(F\cap +)=P(F)\,P(+\mid F)
=0{,}02\times0{,}90=0{,}018.
\]

Nghĩa là **1,8% của toàn bộ đơn** vừa gian lận vừa bị cảnh báo, khớp với **180/10.000**.

### 3.2. Xác suất toàn phần

Để tính xác suất cảnh báo \(P(+)\), tách toàn bộ đơn thành hai nhóm **gian lận** và **không gian lận**. Hai nhóm này loại trừ nhau và bao phủ quần thể:

\[
\begin{aligned}
P(+)
&=P(+\cap F)+P(+\cap\bar F)\\
&=P(+\mid F)P(F)
+P(+\mid\bar F)P(\bar F).
\end{aligned}
\]

Thay số:

\[
P(+)=0{,}90\times0{,}02+
0{,}05\times0{,}98
=0{,}018+0{,}049=0{,}067.
\]

**6,7% của tất cả đơn bị cảnh báo**, tương ứng 670/10.000.

Quy tắc toàn phần tổng quát: nếu \(H_1,\ldots,H_k\) là các trường hợp **loại trừ nhau và bao phủ toàn bộ**, thì:

\[
\boxed{P(B)=\sum_{i=1}^{k}P(B\mid H_i)P(H_i)}.
\]

Điều kiện **phân hoạch** rất quan trọng. Nếu các nhóm chồng lắp, không được cộng xác suất như thể các nhóm tách biệt; nếu bỏ sót một nhóm, tổng không còn mô tả toàn bộ.

## 4. Quy tắc Bayes: cập nhật xác suất khi có bằng chứng

Từ quy tắc nhân và xác suất toàn phần, với \(P(B)>0\):

\[
\boxed{
P(A\mid B)=
\frac{P(B\mid A)P(A)}{P(B)}
}.
\]

Nếu có hai giả thuyết \(F\) và \(\bar F\):

\[
\boxed{
P(F\mid +)=
\frac{P(+\mid F)\,P(F)}
{P(+\mid F)\,P(F)+P(+\mid\bar F)\,P(\bar F)}
}.
\]

Ba yếu tố chính:

| Thành phần | Tên | Trong ví dụ |
| --- | --- | --- |
| \(P(F)\) | **Prior** — xác suất trước khi xem cảnh báo | 2% gian lận trong quần thể. |
| \(P(+\mid F)\) và \(P(+\mid\bar F)\) | **Likelihood** — khả năng xuất hiện cảnh báo trong từng trạng thái | 90% và 5%. |
| \(P(F\mid +)\) | **Posterior** — xác suất sau khi biết có cảnh báo | Khoảng 26,87%. |

### 4.1. Tính từng bước

**Bước 1 — Prior:**

\[
P(F)=0{,}02,\qquad P(\bar F)=0{,}98.
\]

**Bước 2 — Xác suất cùng gian lận và bị cảnh báo:**

\[
P(F\cap +)=0{,}90\times0{,}02=0{,}018.
\]

**Bước 3 — Xác suất bị cảnh báo bất kể gian lận:**

\[
P(+)=0{,}018+(0{,}05\times0{,}98)=0{,}067.
\]

**Bước 4 — Hậu nghiệm:**

\[
P(F\mid +)=\frac{0{,}018}{0{,}067}
=\frac{18}{67}\approx0{,}2686567
\approx26{,}87\%.
\]

Đây chính là **precision** hoặc **positive predictive value (PPV)** của cảnh báo trong quần thể này.

**Diễn giải không quá mức:** “Với tỷ lệ gian lận nền 2%, độ nhạy 90% và FPR 5%, xác suất gian lận trong số các đơn bị cảnh báo khoảng 26,87%.” Không phát biểu “mỗi đơn bị cảnh báo chắc chắn gian lận” hoặc “mô hình chỉ chính xác 26,87% trong mọi nghĩa”.

### 4.2. Bằng chứng âm tính cũng làm thay đổi xác suất

Nếu hệ thống **không cảnh báo**, xác suất gian lận còn lại là:

\[
\begin{aligned}
P(F\mid -)
&=\frac{P(-\mid F)P(F)}
{P(-\mid F)P(F)+P(-\mid\bar F)P(\bar F)}\\
&=\frac{0{,}10\times0{,}02}
{0{,}10\times0{,}02+0{,}95\times0{,}98}\\
&=\frac{0{,}002}{0{,}933}
\approx0{,}0021436
=0{,}21436\%.
\end{aligned}
\]

Đối chiếu bảng: **20 đơn gian lận bị bỏ sót / 9.330 đơn không cảnh báo = 0,21436%**. Xác suất **không gian lận khi không cảnh báo**, hay **negative predictive value (NPV)**, là:

\[
P(\bar F\mid -)=\frac{9.310}{9.330}
\approx99{,}78564\%.
\]

Một kết quả âm tính làm xác suất gian lận giảm từ **2%** xuống khoảng **0,214%**, nhưng **không giảm về 0%**.

## 5. Vì sao tỷ lệ nền (base rate) thay đổi kết quả Bayes?

Các thông số **sensitivity = 90%** và **specificity = 95%** không đủ để xác định PPV nếu không biết gian lận phổ biến tới đâu trong tập đang áp dụng.

Giữ nguyên đặc tính cảnh báo theo giả định, xét ba quần thể khác nhau:

| Tỷ lệ gian lận trước cảnh báo \(P(F)\) | Công thức Bayes | \(P(F\mid +)\) |
| --- | --- | ---: |
| **0,5%** | \(0{,}90(0{,}005)/[0{,}90(0{,}005)+0{,}05(0{,}995)]\) | **8,29%** |
| **2%** | \(0{,}90(0{,}02)/[0{,}90(0{,}02)+0{,}05(0{,}98)]\) | **26,87%** |
| **10%** | \(0{,}90(0{,}10)/[0{,}90(0{,}10)+0{,}05(0{,}90)]\) | **66,67%** |

Ở mức gian lận **0,5%**, dù giữ **độ nhạy 90%**, chưa đến một phần mười cảnh báo là gian lận trong giả định này. Ở mức nền **10%**, khoảng hai phần ba cảnh báo đúng.

**Đây là phân tích kịch bản**, không chứng minh sensitivity và specificity ngoài đời sẽ giữ nguyên khi quần thể thay đổi. Kênh bán, địa lý, loại đơn, mùa vụ và hành vi gian lận có thể đồng thời làm thay đổi **cả tỷ lệ nền lẫn đặc tính của hệ thống cảnh báo**. Khi áp dụng thật, phải đánh giá lại các tỷ lệ có điều kiện cho nhóm đích.

### 5.1. Vì sao accuracy dễ gây hiểu lầm khi sự kiện hiếm?

Accuracy trên ví dụ 10.000 đơn:

\[
\mathrm{Accuracy}=
\frac{TP+TN}{N}
=\frac{180+9.310}{10.000}
=94{,}9\%.
\]

Một hệ thống **luôn kết luận “không gian lận”** sẽ có accuracy **98%** trên chính tập đơn này (vì 98% đơn thực sự không gian lận), nhưng **không phát hiện được đơn gian lận nào**.

Vì thế, accuracy cao **không tự nói mô hình hữu ích** với bài toán gian lận hiếm. Nên đánh giá thêm:

- **Recall/sensitivity:** tỷ lệ gian lận được phát hiện.
- **Precision/PPV:** tỷ lệ cảnh báo thực sự gian lận.
- **FPR hoặc specificity:** mức tác động lên đơn hợp lệ.
- **Số cảnh báo và năng lực xử lý:** có bao nhiêu hồ sơ phải rà soát.
- **Chi phí bỏ sót, chi phí cảnh báo nhầm và tác động lên khách hợp lệ:** định nghĩa theo quyết định kinh doanh.

### 5.2. Không đánh đồng precision và recall

| Chỉ số | Mẫu số | Giá trị trong ví dụ | Câu hỏi |
| --- | --- | ---: | --- |
| Recall/TPR | Tất cả đơn gian lận | **90%** | Trong gian lận thật, bắt được bao nhiêu? |
| Precision/PPV | Tất cả đơn cảnh báo | **26,87%** | Trong các cảnh báo, có bao nhiêu là thật? |
| Specificity/TNR | Tất cả đơn hợp lệ | **95%** | Trong các đơn hợp lệ, bỏ qua đúng bao nhiêu? |
| FPR | Tất cả đơn hợp lệ | **5%** | Trong các đơn hợp lệ, cảnh báo nhầm bao nhiêu? |
| NPV | Tất cả đơn không cảnh báo | **99,79%** | Trong những đơn không cảnh báo, bao nhiêu là hợp lệ? |

Đặc biệt, **“cảnh báo chính xác 90%”** là phát biểu mơ hồ và **sai** nếu 90% thực chất là **recall**. Phải luôn nói rõ cả **tử số, mẫu số và quần thể**.

## 6. Dạng odds và likelihood ratio của Bayes

Khi cập nhật nhiều bằng chứng hoặc diễn giải tác động của một cảnh báo, đôi khi dạng **odds** rõ hơn dạng xác suất.

Với xác suất \(p\) (nằm giữa 0 và 1):

\[
\mathrm{Odds}(p)=\frac{p}{1-p}.
\]

Ngược lại, nếu odds là \(o\):

\[
p=\frac{o}{1+o}.
\]

**Odds không phải phần trăm xác suất.** Với \(p=20\%\), odds là \(0{,}2/0{,}8=0{,}25\), hay **1:4**, không phải 25% xác suất.

### 6.1. Likelihood ratio của cảnh báo dương tính

Tỷ số khả dĩ của kết quả dương tính:

\[
LR_+=\frac{P(+\mid F)}{P(+\mid\bar F)}
=\frac{0{,}90}{0{,}05}=18.
\]

Bayes ở dạng odds:

\[
\boxed{
\mathrm{Odds}(F\mid +)=
\mathrm{Odds}(F)\times LR_+
}.
\]

Prior odds:

\[
\frac{0{,}02}{0{,}98}\approx0{,}020408.
\]

Posterior odds:

\[
0{,}020408\times18\approx0{,}367347.
\]

Đổi về xác suất:

\[
P(F\mid +)=
\frac{0{,}367347}{1+0{,}367347}
\approx26{,}87\%.
\]

**LR+ = 18** nghĩa là kết quả cảnh báo **có khả năng xuất hiện cao gấp 18 lần ở đơn gian lận so với đơn hợp lệ**, trong phạm vi các giả định đã nêu. Điều đó **không** nghĩa là “cảnh báo có xác suất đúng gấp 18 lần” theo cách cộng xác suất tùy ý hoặc PPV bằng 18 × 2% = 36%.

### 6.2. Likelihood ratio của kết quả âm tính

\[
LR_-=\frac{P(-\mid F)}{P(-\mid\bar F)}
=\frac{0{,}10}{0{,}95}\approx0{,}105263.
\]

Vì \(LR_-<1\), không cảnh báo **làm giảm odds gian lận**:

\[
\mathrm{Odds}(F\mid -)
=\frac{0{,}02}{0{,}98}\times
\frac{0{,}10}{0{,}95}
\approx0{,}002148.
\]

Đổi về xác suất được khoảng **0,214%**, khớp phép tính trực tiếp ở mục 4.

**Giới hạn:** Công thức nhân các LR của **nhiều bằng chứng** chỉ đơn giản thành tích các LR nếu những bằng chứng thỏa các điều kiện **độc lập có điều kiện phù hợp theo từng giả thuyết**. Không được nhân LR của hai cảnh báo gần như trùng nguồn và coi đó là hai bằng chứng độc lập.

## 7. Xác suất có điều kiện không đồng nghĩa độc lập

Hai sự kiện \(A\) và \(B\) **độc lập** nếu:

\[
P(A\cap B)=P(A)P(B),
\]

tương đương \(P(A\mid B)=P(A)\) khi \(P(B)>0\).

Trong bài:

\[
P(F)=2\%,\qquad P(F\mid +)\approx26{,}87\%.
\]

Do hai giá trị khác nhau, **F và dấu cảnh báo không độc lập** trong tập này. Cảnh báo mang thông tin về nguy cơ gian lận; nếu độc lập hoàn toàn thì nó không giúp cập nhật xác suất.

### 7.1. Độc lập không có điều kiện và độc lập có điều kiện

Hai tín hiệu hành vi có thể liên hệ do cùng phản ánh một hành vi nền. Ví dụ:

- Thiết bị mới đăng nhập.
- Địa chỉ IP bất thường.

Hai tín hiệu có thể phát sinh từ cùng một thay đổi môi trường của khách; chúng **không tự độc lập** chỉ vì đến từ hai trường dữ liệu khác nhau.

Ngay cả khi hai biến độc lập trong toàn bộ quần thể, điều đó không tự bảo đảm độc lập **khi đã biết F** hoặc **khi đã biết \(\bar F\)**. Muốn ghép các likelihood riêng rẽ, cần chứng minh hoặc xây dựng mô hình cho **phân phối chung có điều kiện**.

### 7.2. Sai lầm khi nhân hai lần cùng một bằng chứng

Giả sử bộ quy tắc gắn cả cờ **“địa chỉ IP mới”** và cờ **“thiết bị chưa biết”** dựa vào cùng một cơ chế tracking. Nhân LR của hai cờ như thể độc lập có thể **đẩy posterior lên quá cao**.

Cách đúng:

- Ước lượng trực tiếp \(P(B_1,B_2\mid F)\) và \(P(B_1,B_2\mid\bar F)\) trên dữ liệu phù hợp; hoặc
- Dùng một mô hình xác suất được kiểm định và hiệu chỉnh có tính đến tương quan; hoặc
- Chỉ cập nhật theo bằng chứng được xác minh bổ sung, tránh đếm hai lần cùng thông tin.

**Bayes không tạo ra thông tin mới từ những cột mô tả cùng một sự kiện.** Kết quả phụ thuộc chất lượng mô hình likelihood.

## 8. Tác động của cách lấy mẫu đến xác suất có điều kiện

Tên chương **Xác suất và lấy mẫu** nhắc rằng số học chính xác trên một bảng dữ liệu **chưa chắc mô tả đúng quần thể đích**. Khi phân tích hệ thống cảnh báo, cần biết **bảng 10.000 đơn có được lấy như thế nào**.

### 8.1. Lấy mẫu ngẫu nhiên đại diện và tỷ lệ nền

Nếu 10.000 đơn được chọn ngẫu nhiên từ một quần thể giao dịch ổn định, và nhãn gian lận được xác minh đủ tin cậy, tỷ lệ **200/10.000** có thể là một ước lượng tỷ lệ nền của quần thể ấy. Tuy nhiên:

- Có thể có **sai số lấy mẫu**.
- Các đơn cùng khách, cùng gian lận hoặc cùng đợt sự kiện có thể **phụ thuộc**.
- Bộ đơn một tháng chưa chắc đại diện cho tháng khác.
- Nhãn gian lận có thể cần thời gian xác minh và bị cập nhật lại.

Không gọi tần suất quan sát là một “định luật cố định” của mọi quần thể.

### 8.2. Mẫu case-control có tỷ lệ gian lận bị làm giàu

Giả sử để kiểm thử hệ thống, nhóm phân tích **cố ý lấy 200 đơn gian lận và 200 đơn không gian lận**. Đây là **mẫu cân bằng 50/50** phục vụ đánh giá, **không đại diện tỷ lệ gian lận 2%** của luồng đơn thực.

Giữ giả định độ nhạy 90%, FPR 5%:

| Kết quả trên mẫu 400 đơn | Gian lận (200) | Không gian lận (200) | Tổng |
| --- | ---: | ---: | ---: |
| Cảnh báo | 180 | 10 | 190 |
| Không cảnh báo | 20 | 190 | 210 |

Nếu tính PPV ngay trên **mẫu cân bằng**:

\[
\mathrm{PPV}_{\text{mẫu cân bằng}}=
\frac{180}{190}\approx94{,}74\%.
\]

Nhưng khi áp dụng cho luồng có **gian lận 2%**, theo Bayes với sensitivity/FPR tương đương:

\[
\mathrm{PPV}_{\text{quần thể đích}}
=\frac{0{,}90\times0{,}02}
{0{,}90\times0{,}02+0{,}05\times0{,}98}
\approx26{,}87\%.
\]

**Cùng đặc tính phát hiện giả định, hai PPV rất khác nhau** chỉ vì tỷ lệ nền của tập được tính khác nhau. Không công bố **94,74%** như “độ đúng của cảnh báo trong sản xuất” nếu con số đến từ mẫu được cố tình cân bằng.

### 8.3. Khi nào có thể áp dụng lại Bayes sau lấy mẫu?

Việc dùng sensitivity/FPR ước lượng từ một mẫu để tính lại PPV theo tỷ lệ nền của quần thể đích đòi hỏi ít nhất:

1. Cách chọn mẫu **không làm sai lệch** ước lượng sensitivity và FPR trong từng trạng thái thật, hoặc đã có trọng số/hiệu chỉnh hợp lệ.
2. Định nghĩa nhãn **gian lận** và quyết định cảnh báo không đổi giữa mẫu và quần thể đích.
3. Tỷ lệ nền \(P(F)\) trong quần thể đích được ước lượng từ **nguồn phù hợp**, không lấy từ mẫu đã cố tình cân bằng.
4. Những biến làm thay đổi đặc tính mô hình theo kênh, giá trị đơn hay thời gian được xử lý hoặc phân tầng thích hợp.

Nếu các điều kiện đó không đúng, chỉ “thay prior” bằng Bayes là **chưa đủ** để có một dự báo đáng tin.

### 8.4. Thiên lệch xác minh nhãn (verification bias)

Ngoài đời, gian lận có thể được xác minh kỹ **chỉ ở những đơn bị cảnh báo**, còn đơn không cảnh báo ít được kiểm tra. Nếu chỉ nhìn bảng có nhãn từ quy trình xác minh ấy:

- Số gian lận **bỏ sót (FN)** có thể bị đếm thiếu.
- Tỷ lệ nền gian lận có thể bị ước lượng sai.
- Sensitivity hoặc specificity có thể bị thiên lệch do **cách chọn đơn để xác minh**.

Cần có chiến lược xác minh phù hợp, ví dụ một **mẫu kiểm tra ngẫu nhiên** ở cả nhóm cảnh báo và không cảnh báo, theo quy trình tuân thủ và quyền riêng tư, hoặc một nguồn nhãn độc lập có độ tin cậy. Không mặc định “không có nhãn gian lận” đồng nghĩa với “đơn chắc chắn hợp lệ”.

### 8.5. Chọn mẫu theo kết quả có thể gây hiểu nhầm quan hệ

Nếu chỉ phân tích **đơn được nhân viên rà soát**, mà xác suất được rà soát phụ thuộc **điểm cảnh báo** và các yếu tố khác (giá trị đơn, khách VIP), những mối liên hệ trong tập rà soát có thể khác luồng đơn tổng thể. Đây là một dạng **selection bias**.

Hãy xác định:

- Quần thể muốn áp dụng kết luận là **mọi đơn**, **mọi đơn được cảnh báo** hay **đơn đã có nhãn**?
- Sự kiện “có trong dataset” có phụ thuộc vào biến đang phân tích không?
- Mỗi đơn có xác suất được lấy/xác minh như nhau không; nếu không, có thông tin về cơ chế chọn mẫu không?

Một bảng lớn không bù được việc **chọn mẫu sai đối tượng**.

## 9. Bayes theo nhóm và rủi ro thay đổi quần thể

Tỷ lệ gian lận có thể khác giữa **kênh web/app**, loại đơn, khu vực, thời điểm hoặc nhóm khách. Khi đó:

\[
P(F\mid +, G=g)
=\frac{P(+\mid F,G=g)P(F\mid G=g)}
{P(+\mid F,G=g)P(F\mid G=g)
+P(+\mid\bar F,G=g)P(\bar F\mid G=g)}.
\]

Trong đó \(G\) là biến phân nhóm. Cần ước lượng **cả tỷ lệ nền và likelihood theo nhóm** nếu chúng thay đổi.

### 9.1. Ví dụ hai nhóm có tỷ lệ nền khác nhau

Giả sử **hai nhóm độc lập về định nghĩa báo cáo**, chỉ để so sánh kịch bản:

- Nhóm **giá trị thấp:** tỷ lệ gian lận 0,5%.
- Nhóm **giá trị cao:** tỷ lệ gian lận 10%.

Nếu giả định cùng sensitivity 90% và FPR 5%, posterior sau cảnh báo lần lượt là **8,29%** và **66,67%** như bảng ở mục 5. Không nên áp một posterior 26,87% chung cho mọi nhóm rồi tuyên bố rủi ro từng đơn là như nhau.

**Lưu ý:** các giá trị 0,5% và 10% là **kịch bản giả định độc lập** với tập 10.000 đơn; không cộng hoặc suy ra số đơn của hai nhóm từ chúng.

### 9.2. Không biến Bayes thành kết luận nhân quả

Giả sử \(P(F\mid \text{dùng web})\) cao hơn \(P(F\mid \text{dùng app})\). Điều đó **không chứng minh** web *gây ra* gian lận. Khác biệt có thể đến từ cơ cấu khách, phương thức thanh toán, loại đơn, vùng địa lý hoặc chính sách kiểm tra.

Muốn đánh giá tác động của một thay đổi sản phẩm, cần thiết kế **thử nghiệm hoặc phương pháp suy luận nhân quả** phù hợp. Bayes giúp **cập nhật xác suất dựa trên thông tin**, không tự biến một liên hệ có điều kiện thành tác động nhân quả.

## 10. Thực hành Python: bảng nhầm lẫn và Bayes có thể kiểm tra

Đoạn mã dưới đây **tự chứa**, sử dụng Python và pandas. Nó dùng **số đếm tổng hợp đã cho**, không giả lập thêm bản ghi ngẫu nhiên; mọi kết quả đều tái lập mà không phụ thuộc seed.

### 10.1. Tạo bảng nhầm lẫn

~~~python
import pandas as pd
import math

# Tình huống giả định: 10.000 đơn, prevalence 2%.
cm = pd.DataFrame(
    {
        "fraud": [180, 20],
        "legitimate": [490, 9310],
    },
    index=["alert", "no_alert"]
)
cm.index.name = "decision"

tp = int(cm.loc["alert", "fraud"])
fp = int(cm.loc["alert", "legitimate"])
fn = int(cm.loc["no_alert", "fraud"])
tn = int(cm.loc["no_alert", "legitimate"])

n = tp + fp + fn + tn
assert n == 10000
assert tp + fn == 200
assert fp + tn == 9800
assert tp + fp == 670
assert fn + tn == 9330

prevalence = (tp + fn) / n
sensitivity = tp / (tp + fn)
specificity = tn / (tn + fp)
fpr = fp / (fp + tn)
fnr = fn / (tp + fn)
precision = tp / (tp + fp)
npv = tn / (tn + fn)
accuracy = (tp + tn) / n

print(cm)
print({
    "prevalence": prevalence,
    "sensitivity": sensitivity,
    "specificity": specificity,
    "fpr": fpr,
    "fnr": fnr,
    "precision": precision,
    "npv": npv,
    "accuracy": accuracy,
})

assert math.isclose(prevalence, 0.02)
assert math.isclose(sensitivity, 0.90)
assert math.isclose(specificity, 0.95)
assert math.isclose(fpr, 0.05)
assert math.isclose(fnr, 0.10)
assert math.isclose(precision, 180 / 670)
assert math.isclose(npv, 9310 / 9330)
assert math.isclose(accuracy, 0.949)
~~~

**Phân biệt đơn vị:** mã trên tính các giá trị dưới dạng **tỷ lệ 0–1**. Muốn in thành phần trăm, nhân **100** hoặc dùng định dạng phần trăm; không nhân hai lần.

### 10.2. Hàm Bayes có kiểm tra tham số

~~~python
def posterior_after_alert(prior, sensitivity, false_positive_rate):
    """P(F | alert), nếu các xác suất áp dụng cho cùng quần thể."""
    for name, value in {
        "prior": prior,
        "sensitivity": sensitivity,
        "false_positive_rate": false_positive_rate,
    }.items():
        if not (0 <= value <= 1):
            raise ValueError(f"{name} phải trong [0, 1]")

    p_alert = (
        sensitivity * prior
        + false_positive_rate * (1 - prior)
    )
    if p_alert == 0:
        raise ValueError("Không thể tính P(F | alert) khi P(alert) = 0")

    return sensitivity * prior / p_alert

posterior = posterior_after_alert(
    prior=0.02,
    sensitivity=0.90,
    false_positive_rate=0.05,
)
print(f"P(gian lận | cảnh báo) = {posterior:.2%}")
# 26.87%

assert math.isclose(posterior, 180 / 670, rel_tol=1e-12)

for p in [0.005, 0.02, 0.10]:
    print(f"Prior {p:.1%} -> posterior {posterior_after_alert(p, .90, .05):.2%}")
# 0.5% -> 8.29%; 2.0% -> 26.87%; 10.0% -> 66.67%.
~~~

Điều kiện \(P(+)>0\) là bắt buộc: nếu một hệ thống **không bao giờ cảnh báo**, xác suất **có điều kiện trên một cảnh báo không thể xảy ra** không xác định. Không được chia cho 0 và trả bừa giá trị 0%.

### 10.3. Đối chiếu hai cách tính từ dữ liệu

~~~python
# Cách 1: trực tiếp từ số đếm.
from_counts = tp / (tp + fp)

# Cách 2: qua prior, sensitivity và FPR.
from_bayes = posterior_after_alert(
    prevalence, sensitivity, fpr
)

assert math.isclose(from_counts, from_bayes, rel_tol=1e-12)

# Xác suất gian lận nếu KHÔNG cảnh báo.
p_fraud_after_no_alert = (
    (1 - sensitivity) * prevalence
    / (
        (1 - sensitivity) * prevalence
        + specificity * (1 - prevalence)
    )
)
assert math.isclose(
    p_fraud_after_no_alert, fn / (fn + tn), rel_tol=1e-12
)
print(f"P(gian lận | không cảnh báo) = {p_fraud_after_no_alert:.3%}")
# 0.214%
~~~

### 10.4. Không tính sai precision từ một mẫu cân bằng

~~~python
# Mẫu đánh giá được cố tình chọn 200 fraud + 200 legitimate:
sample_tp = 180
sample_fp = 10
precision_in_balanced_sample = sample_tp / (sample_tp + sample_fp)

print(f"PPV trong mẫu cân bằng: {precision_in_balanced_sample:.2%}")
# 94.74%

print(f"PPV kỳ vọng tại prior 2%: {from_bayes:.2%}")
# 26.87%, NẾU sensitivity/FPR mang sang quần thể đích.
~~~

Trong thực tế, chỉ dùng hiệu chỉnh này khi đã đánh giá khả năng **dịch chuyển phân phối** và đặc tính mô hình. Mẫu được làm giàu có thể phù hợp để học sensitivity, nhưng precision tính trực tiếp trên mẫu đó **không tự là precision khi triển khai**.

## 11. Thực hành R: cùng bảng dữ liệu, cùng kết quả

Nếu phân tích bằng R, không cần gói ngoài để tính các xác suất trong ví dụ. Các dòng dưới đây có thể chạy độc lập:

~~~r
# Ma trận: hàng là quyết định, cột là nhãn thật.
cm <- matrix(
  c(180, 20, 490, 9310),
  nrow = 2,
  ncol = 2,
  dimnames = list(
    decision = c("alert", "no_alert"),
    truth = c("fraud", "legitimate")
  )
)

tp <- cm["alert", "fraud"]
fn <- cm["no_alert", "fraud"]
fp <- cm["alert", "legitimate"]
tn <- cm["no_alert", "legitimate"]

n <- sum(cm)
stopifnot(n == 10000)
stopifnot(tp + fn == 200)
stopifnot(fp + tn == 9800)

prior <- (tp + fn) / n
sensitivity <- tp / (tp + fn)
specificity <- tn / (tn + fp)
fpr <- fp / (fp + tn)
ppv <- tp / (tp + fp)
npv <- tn / (tn + fn)

bayes_ppv <- (
  sensitivity * prior /
    (sensitivity * prior + fpr * (1 - prior))
)

print(cm)
print(c(
  prior = prior,
  sensitivity = sensitivity,
  specificity = specificity,
  fpr = fpr,
  ppv = ppv,
  npv = npv
))

stopifnot(isTRUE(all.equal(ppv, bayes_ppv)))
stopifnot(isTRUE(all.equal(ppv, 180 / 670)))
~~~

Hàm dựa trên prior:

~~~r
posterior_after_alert <- function(prior, sensitivity, fpr) {
  stopifnot(
    length(prior) == 1,
    length(sensitivity) == 1,
    length(fpr) == 1,
    !anyNA(c(prior, sensitivity, fpr)),
    all(c(prior, sensitivity, fpr) >= 0),
    all(c(prior, sensitivity, fpr) <= 1)
  )
  p_alert <- sensitivity * prior + fpr * (1 - prior)
  if (p_alert == 0) stop("P(alert) = 0, hậu nghiệm không xác định")
  sensitivity * prior / p_alert
}

for (p in c(0.005, 0.02, 0.10)) {
  cat(sprintf(
    "Prior %.1f%% -> posterior %.2f%%\n",
    100 * p, 100 * posterior_after_alert(p, 0.90, 0.05)
  ))
}
~~~

**Điểm mấu chốt khi lập trình:** Python và R phải dùng **cùng định nghĩa tử số, mẫu số, nhãn và quần thể**. Kết quả trùng nhau không bảo đảm nhãn nguồn đã đúng; hãy kiểm tra chất lượng dữ liệu độc lập với phép tính.

## 12. Bayes hỗ trợ quyết định kinh doanh như thế nào?

### 12.1. Xác suất hậu nghiệm không phải hành động tự động

Ngay cả khi \(P(F\mid+)=26{,}87\%\), chưa thể tự kết luận mọi đơn cảnh báo đều phải bị **hủy**. Một hành động cần cân nhắc:

- Thiệt hại kỳ vọng nếu bỏ sót gian lận.
- Chi phí rà soát thủ công.
- Chi phí và ảnh hưởng tới khách hợp lệ nếu từ chối nhầm.
- Năng lực kiểm tra mỗi ngày.
- Chất lượng xác minh nhãn và độ ổn định của xác suất theo kênh/nhóm.
- Chính sách sản phẩm, quyền của người dùng, yêu cầu pháp lý và biện pháp kháng nghị.

Một hành động **rà soát thêm** thường khác rất nhiều một hành động **từ chối không thể đảo ngược**. Cần quyết định ở mức hành động cụ thể, không đồng nhất mọi loại “chặn”.

### 12.2. Ví dụ ngưỡng quyết định với giả định rõ

**Tình huống giả định riêng**, chỉ minh họa cách dùng xác suất để so sánh chi phí:

- Nếu **không rà soát**, một đơn thực sự gian lận gây **100.000 VND tổn thất kỳ vọng có thể tránh được**.
- Nếu **rà soát**, tốn **3.000 VND cho mỗi đơn** và giả sử quá trình rà soát phát hiện, ngăn chặn **hoàn toàn** tổn thất đó.
- Giả sử không có chi phí phụ và hai lựa chọn chỉ khác nhau ở các khoản trên.

Với xác suất gian lận \(p\):

\[
\mathrm{Loss}_{\text{không rà soát}}=100.000p;
\quad
\mathrm{Loss}_{\text{rà soát}}=3.000.
\]

Rà soát có chi phí kỳ vọng thấp hơn khi:

\[
100.000p>3.000
\quad\Longleftrightarrow\quad
p>3\%.
\]

Trong **mô hình chi phí đơn giản này**, posterior sau cảnh báo **26,87%** lớn hơn ngưỡng 3%, nên rà soát có vẻ kinh tế hơn. **Đây không phải khuyến nghị vận hành thực tế**: ngoài đời rà soát không phát hiện hoàn hảo, thời gian chờ và việc từ chối nhầm có chi phí, tổn thất khác nhau theo đơn, và xác suất cần được hiệu chuẩn theo từng nhóm.

**Ý nghĩa:** Bayes cung cấp **ước lượng rủi ro có điều kiện**; quy tắc quyết định cần thêm **hàm tổn thất** và các ràng buộc thực tế.

### 12.3. Theo dõi drift và hiệu chuẩn xác suất

Nếu tỷ lệ gian lận nền giảm hoặc tăng theo mùa vụ, posterior của một cảnh báo cũng thay đổi. Với mô hình trả ra **điểm xác suất** (không chỉ nhị phân +/-), cần đánh giá **calibration**: trong những đơn được gán xác suất khoảng 20%, tỷ lệ gian lận thực sự có gần 20% khi nhãn đã hoàn tất hay không?

Không áp Bayes nhị phân sau cảnh báo để **khẳng định tự động** từng điểm số của mô hình đã hiệu chuẩn. Nên theo dõi theo kỳ, theo phân khúc và chỉ trên các nhãn có thể xác minh phù hợp; cập nhật khi có thay đổi về prevalence, dữ liệu, chính sách hay cách thu thập nhãn.

## 13. Quy trình áp dụng Bayes và xác suất có điều kiện

Khi nhận câu hỏi “Biết có \(B\), khả năng \(A\) là bao nhiêu?”, có thể theo checklist:

1. **Chốt quần thể và grain:** chọn đơn, phiên, người dùng, giao dịch hay ngày? Những đối tượng nào được đưa vào mẫu?
2. **Định nghĩa \(A\) và \(B\):** sự kiện mục tiêu là gì, bằng chứng là gì, nhãn có chắc chắn đã được xác minh chưa?
3. **Ghi rõ hướng điều kiện:** muốn \(P(A\mid B)\) hay \(P(B\mid A)\)? Viết bằng lời trước khi dùng công thức.
4. **Xác định prior:** tỷ lệ nền \(P(A)\) của **quần thể đích**, không nhầm với tỷ lệ trong mẫu cân bằng hay mẫu được chọn để kiểm tra.
5. **Xác định likelihood:** \(P(B\mid A)\) và \(P(B\mid\bar A)\) có được ước lượng trên dữ liệu phù hợp và đủ nhãn không?
6. **Dựng bảng 2 × 2 hoặc sơ đồ nhánh:** tính trực tiếp số trường hợp, bảo đảm tổng hàng và cột khớp.
7. **Áp công thức Bayes:** với \(P(B)>0\), kiểm tra posterior trong [0,1] và đối chiếu với số đếm khi có dữ liệu.
8. **Đánh giá sai lệch:** nhãn thiếu, selection bias, rò rỉ tương lai, lặp đơn, thay đổi quần thể, phụ thuộc của tín hiệu.
9. **Diễn giải theo quyết định:** posterior dùng để ưu tiên rà soát, tính chi phí hay mô tả rủi ro? Cần thước đo độ bất định, tác động khách hàng và chính sách phù hợp.
10. **Ghi giới hạn:** kết quả là mô tả/xác suất có điều kiện dưới những giả định nào; không biến một liên hệ thành quan hệ nhân quả.

### Bảng tổng hợp công thức

| Công thức | Ý nghĩa |
| --- | --- |
| \(P(A\mid B)=P(A\cap B)/P(B)\) | Xác suất có điều kiện, yêu cầu \(P(B)>0\). |
| \(P(A\cap B)=P(A\mid B)P(B)\) | Quy tắc nhân. |
| \(P(B)=\sum_i P(B\mid H_i)P(H_i)\) | Xác suất toàn phần với các \(H_i\) là phân hoạch. |
| \(P(A\mid B)=P(B\mid A)P(A)/P(B)\) | Bayes. |
| \(P(F\mid+)=\mathrm{TP}/(\mathrm{TP}+\mathrm{FP})\) | Precision/PPV. |
| \(P(+\mid F)=\mathrm{TP}/(\mathrm{TP}+\mathrm{FN})\) | Sensitivity/recall. |
| \(P(-\mid\bar F)=\mathrm{TN}/(\mathrm{TN}+\mathrm{FP})\) | Specificity. |
| \(\mathrm{Odds}(F\mid+)=\mathrm{Odds}(F)\times LR_+\) | Bayes ở dạng odds. |

## 14. Bài tập thực hành

Các bài A, B và C dùng đúng **bộ 10.000 đơn giả định** ở mục 2, trừ khi đề nêu một kịch bản độc lập. Không cộng dồn dữ liệu của các bài độc lập vào bộ 10.000 đơn.

### Bài A — Đọc mẫu số đúng chiều

Từ bảng nhầm lẫn:

1. Tính \(P(F)\), \(P(+)\), \(P(F\cap+)\).
2. Tính \(P(+\mid F)\) và \(P(F\mid+)\). Vì sao hai tỷ lệ khác nhau?
3. Tính \(P(-\mid F)\) và \(P(F\mid-)\). Vì sao hai tỷ lệ khác nhau?
4. Tính specificity, FPR, PPV và NPV. Viết bằng lời ý nghĩa của **mẫu số** trong mỗi chỉ số.
5. Nếu người quản lý nói “Mô hình chính xác 90% nên trong 100 cảnh báo có 90 cảnh báo đúng”, bạn sẽ giải thích như thế nào?

### Bài B — Tính Bayes từ prior và likelihood

Một hệ thống cảnh báo khác áp dụng trong quần thể **10.000 đơn độc lập với ví dụ chính**, có:

- Tỷ lệ gian lận **1%**.
- Sensitivity **80%**.
- Specificity **90%**.

Hãy:

1. Viết số đơn gian lận và không gian lận.
2. Dựng bốn ô TP, FP, FN, TN, giả sử các tỷ lệ cho đúng số đếm nguyên.
3. Tính \(P(F\mid+)\) bằng cả **bảng số đếm** lẫn **công thức Bayes**.
4. Giải thích vì sao độ nhạy 80% không đồng nghĩa precision 80%.

### Bài C — Tỷ lệ nền và mẫu cân bằng

Giữ sensitivity 90% và FPR 5%:

1. Tính PPV nếu tỷ lệ gian lận của quần thể đích giảm từ **2% xuống 0,5%**.
2. Tính PPV nếu tỷ lệ nền tăng lên **10%**.
3. Một nhóm kiểm thử tạo mẫu **200 gian lận và 200 hợp lệ**. Từ mẫu có TP = 180, FP = 10, hãy tính PPV **trong mẫu**.
4. Có thể công bố PPV của mẫu cân bằng là PPV của luồng sản xuất có prevalence 2% không? Nêu điều kiện tối thiểu để chuyển số liệu về quần thể đích.

### Bài D — Câu hỏi sản phẩm độc lập

Một chiến dịch gửi email cho một quần thể người dùng, trong đó:

- Xác suất một người mua trong cửa sổ đo được chốt trước là **10%**.
- Trong số người mua, **70%** mở email.
- Trong số người không mua, **20%** mở email.

Giả sử các tỷ lệ áp dụng cùng quần thể, cùng cửa sổ và việc **mở email** được đo nhất quán. Hãy:

1. Tính \(P(\text{mở email})\).
2. Tính \(P(\text{mua}\mid\text{mở email})\).
3. So sánh \(P(\text{mở}\mid\text{mua})\) với \(P(\text{mua}\mid\text{mở})\).
4. Có thể kết luận “mở email gây ra mua hàng” từ các xác suất trên không? Vì sao?

### Bài E — Phản biện dữ liệu thực tế

Một báo cáo nói: “Trong 1.000 đơn được đội chống gian lận **chọn để rà soát**, có 300 đơn gian lận. Vì vậy prevalence của toàn bộ nền tảng là 30%.”

1. Bước suy luận nào chưa có cơ sở?
2. Nếu đa số 1.000 đơn được chọn vì **điểm rủi ro cao**, tỷ lệ 30% đại diện cho quần thể nào?
3. Nêu ít nhất **ba kiểm tra** cần có trước khi dùng tỷ lệ này làm prior cho mọi đơn.
4. Nếu đơn không bị cảnh báo gần như không bao giờ được xác minh nhãn, những chỉ số nào có nguy cơ bị sai lệch?

### Tự đối chiếu

<details>
<summary>Đáp án và hướng dẫn</summary>

**Bài A:** \(P(F)=200/10.000=2\%\); \(P(+)=670/10.000=6,7\%\); \(P(F\cap+)=180/10.000=1,8\%\). \(P(+\mid F)=180/200=90\%\) có mẫu số là **tất cả gian lận**; \(P(F\mid+)=180/670\approx26,87\%\) có mẫu số là **tất cả cảnh báo**. \(P(-\mid F)=20/200=10\%\), còn \(P(F\mid-)=20/9.330\approx0,214\%\). Specificity \(=9.310/9.800=95\%\); FPR \(=490/9.800=5\%\); NPV \(=9.310/9.330\approx99,79\%\). Tỷ lệ **90%** là recall, không phải tỷ lệ đúng trong 100 cảnh báo; 100 cảnh báo trong bối cảnh này chỉ kỳ vọng khoảng **27** là gian lận nếu quần thể và quy tắc giữ nguyên.

**Bài B:** 10.000 đơn có **100 gian lận**, **9.900 hợp lệ**. TP \(=0,8\times100=80\); FN \(=20\); FPR \(=10\%\) nên FP \(=0,1\times9.900=990\); TN \(=8.910\). Tổng cảnh báo **1.070**. Precision \(=80/1.070\approx7,48\%\). Bayes: \(0,8\times0,01/[0,8\times0,01+0,1\times0,99]=0,008/0,107\approx7,48\%\). Sensitivity đếm trong gian lận thật, còn precision đếm trong mọi cảnh báo.

**Bài C:** Prior 0,5% cho PPV \(0,0045/(0,0045+0,04975)\approx8,29\%\). Prior 10% cho PPV \(0,09/(0,09+0,045)=66,67\%\). Mẫu cân bằng có precision \(180/(180+10)\approx94,74\%\). Không công bố 94,74% như PPV sản xuất 2%: cần prior quần thể đích phù hợp và sensitivity/FPR có thể ước lượng không thiên lệch, áp dụng được sang quần thể đó (hoặc đã được hiệu chỉnh).

**Bài D:** Xác suất mở email \(=0,70\times0,10+0,20\times0,90=0,07+0,18=0,25=25\%\). Xác suất mua khi đã mở \(=0,07/0,25=28\%\). Trong khi đó \(P(\text{mở}\mid\text{mua})=70\%\). Khác biệt là do **mẫu số**. Không thể suy ra quan hệ nhân quả: người có ý định mua sẵn có thể vừa hay mở email vừa hay mua; muốn đánh giá tác động cần thiết kế thử nghiệm hoặc suy luận nhân quả phù hợp, cùng thứ tự thời gian hợp lệ.

**Bài E:** Đơn **được chọn để rà soát** thường không đại diện cho mọi đơn. Tỷ lệ 30% chỉ mô tả tập 1.000 đơn rà soát theo quy trình chọn hiện hành, không tự là prevalence nền tảng. Cần kiểm tra cơ chế chọn mẫu, tỷ lệ được rà soát theo nhóm cảnh báo/không cảnh báo, sự đầy đủ và chất lượng nhãn, tỷ lệ nền theo tập ngẫu nhiên đại diện, độ trễ hoàn tất nhãn và drift giữa kỳ. Nếu hầu như chỉ kiểm tra đơn cảnh báo, số FN, sensitivity, specificity và prevalence của mọi đơn đều có thể bị sai lệch nếu coi đơn chưa xác minh là hợp lệ.

</details>

## Ghi nhớ

- **\(P(A\mid B)\) và \(P(B\mid A)\) là hai câu hỏi khác nhau.** Luôn đọc bằng lời và ghi đúng mẫu số.
- **Bayes cập nhật prior bằng likelihood của bằng chứng.** Với hai trạng thái loại trừ nhau: \(P(F\mid+)=P(+\mid F)P(F)/P(+)\).
- **Base rate rất quan trọng.** Sự kiện hiếm có thể làm phần lớn cảnh báo là dương tính giả ngay cả khi sensitivity cao và FPR tương đối thấp.
- **Precision khác recall; specificity khác NPV.** Các chỉ số dùng mẫu số khác nhau và phục vụ quyết định khác nhau.
- **Lấy mẫu có chủ đích và nhãn thiếu có thể làm PPV trong dataset khác hẳn quần thể đích.** Đừng lấy prior từ mẫu cân bằng hoặc mẫu chỉ gồm đơn được chọn để rà soát.
- **Xác suất có điều kiện không chứng minh quan hệ nhân quả.** Muốn ra quyết định cần thêm chi phí, năng lực, rủi ro khách hàng, độ bất định và thiết kế kiểm định phù hợp.

Trước khi công bố một xác suất sau cảnh báo, hãy hỏi: **“Tôi đang điều kiện trên nhóm nào, tỷ lệ nền lấy từ quần thể nào, bằng chứng được kiểm chứng ra sao, và cách lấy mẫu có khiến mẫu số không còn đại diện không?”**
