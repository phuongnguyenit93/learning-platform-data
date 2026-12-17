# Liên hệ giữa log-odds, xác suất và ranh giới quyết định

Một mô hình phân loại tuyến tính có thể trả lời hai câu hỏi khác nhau: **đối tượng có xác suất thuộc lớp dương là bao nhiêu?** và **với quy tắc ra quyết định hiện tại, ta sẽ gán đối tượng vào lớp nào?** Hai câu hỏi liên quan nhưng không đồng nhất. Mô hình logistic tạo xác suất từ một điểm tuyến tính thông qua hàm sigmoid; ngưỡng xác suất sau đó quyết định vị trí ranh giới phân loại. Khi thay đổi ngưỡng, ranh giới có thể dịch chuyển dù trọng số mô hình không đổi.

Bài học thuộc chương **Phân loại tuyến tính** của module **AI_MACHINE_LEARNING**. Nội dung nối ba khái niệm **log-odds, xác suất và ranh giới quyết định**, giúp chuyển bài toán thực tế thành mô hình phân loại, hiểu ý nghĩa hệ số, chọn ngưỡng theo chi phí sai lầm và đánh giá mô hình bằng dữ liệu chưa thấy. Ví dụ và số liệu trong bài là **giả định để học tập**, không phải dữ liệu của một dịch vụ thực.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Tính odds và log-odds từ xác suất, và đổi ngược log-odds thành xác suất.
2. Giải thích vai trò của hàm sigmoid trong logistic regression.
3. Diễn giải hệ số mô hình trên thang log-odds và odds ratio.
4. Dẫn xuất ranh giới quyết định từ một ngưỡng xác suất bất kỳ.
5. Giải thích vì sao ngưỡng 0,5 tạo ranh giới \(w^\mathsf{T}x+b=0\), còn ngưỡng khác làm ranh giới dịch chuyển.
6. Phân biệt khả năng xếp hạng, chất lượng xác suất và quyết định phân lớp.
7. Chọn ngưỡng theo chi phí false positive/false negative và kiểm tra trên validation.
8. Huấn luyện, trực quan hóa và đánh giá logistic regression bằng Python.

## 1. Xác suất, odds và log-odds

### 1.1. Xác suất

Với biến nhãn nhị phân \(Y\in\{0,1\}\), xác suất thuộc lớp dương là:

\[
p=P(Y=1\mid x),\qquad 0\le p\le1.
\]

Ví dụ, nếu mô hình ước lượng \(p=0{,}8\), điều đó có nghĩa mô hình gán xác suất 80% cho lớp 1 trong điều kiện thông tin đầu vào \(x\) và cách hiệu chuẩn của mô hình. Nó **không** có nghĩa chắc chắn đối tượng này thuộc lớp 1.

### 1.2. Odds: tỷ số giữa khả năng xảy ra và không xảy ra

**Odds** của sự kiện \(Y=1\) là:

\[
\operatorname{odds}(p)=\frac{p}{1-p}.
\]

Odds so sánh xác suất xảy ra với xác suất không xảy ra. Ví dụ:

- \(p=0{,}5\): odds \(=0{,}5/0{,}5=1\), tức 1:1.
- \(p=0{,}8\): odds \(=0{,}8/0{,}2=4\), tức 4:1.
- \(p=0{,}2\): odds \(=0{,}2/0{,}8=0{,}25\), tức 1:4.

Odds không phải xác suất. Odds bằng 4 tương ứng xác suất \(4/(1+4)=0{,}8\), chứ không phải xác suất 4.

### 1.3. Log-odds (logit)

Lấy log tự nhiên của odds:

\[
\operatorname{logit}(p)
=\log\frac{p}{1-p}.
\]

Đây là **log-odds**. Vì \(p\) nằm trong khoảng 0 đến 1, log-odds có thể nhận mọi giá trị thực:

- \(p<0{,}5\) thì log-odds âm.
- \(p=0{,}5\) thì log-odds bằng 0.
- \(p>0{,}5\) thì log-odds dương.
- Khi \(p\to0\), log-odds tiến về \(-\infty\); khi \(p\to1\), log-odds tiến về \(+\infty\).

Đổi ngược từ log-odds \(z\) về xác suất:

\[
p=\frac{e^z}{1+e^z}
=\frac{1}{1+e^{-z}}.
\]

Hàm cuối gọi là **sigmoid** (hay logistic function):

\[
\boxed{\sigma(z)=\frac{1}{1+e^{-z}}.}
\]

Sigmoid biến điểm số thực \(z\) thành một giá trị nằm trong \((0,1)\), phù hợp để biểu diễn xác suất dự đoán.

### 1.4. Bảng quy đổi nhanh

| Xác suất \(p\) | Odds \(p/(1-p)\) | Log-odds \(\log(p/(1-p))\) |
| ---: | ---: | ---: |
| 0,10 | 0,111 | -2,197 |
| 0,20 | 0,25 | -1,386 |
| 0,50 | 1 | 0 |
| 0,80 | 4 | 1,386 |
| 0,90 | 9 | 2,197 |

Log-odds đối xứng quanh 0: xác suất 0,2 có log-odds khoảng -1,386, còn xác suất 0,8 có log-odds khoảng +1,386. Đây là một lý do thang log-odds thuận tiện cho mô hình tuyến tính.

## 2. Logistic regression: tuyến tính trên log-odds

### 2.1. Điểm tuyến tính

Với vector đặc trưng \(x=(x_1,\ldots,x_d)\), logistic regression tạo điểm:

\[
z=w^\mathsf{T}x+b
=w_1x_1+\cdots+w_dx_d+b,
\]

trong đó:

- \(w_j\) là hệ số của đặc trưng \(x_j\).
- \(b\) là hệ số chặn (*intercept*).
- \(z\) là điểm tuyến tính, chưa phải xác suất.

Mô hình giả định log-odds là hàm tuyến tính của đặc trưng:

\[
\boxed{
\log\frac{P(Y=1\mid x)}{1-P(Y=1\mid x)}
=w^\mathsf{T}x+b.
}
\]

Áp dụng sigmoid:

\[
\boxed{
P(Y=1\mid x)=\sigma(w^\mathsf{T}x+b).
}
\]

Vì vậy, logistic regression **tuyến tính trên thang log-odds**. Xác suất đầu ra là hàm sigmoid nên không tuyến tính theo \(x\), dù ranh giới ở một ngưỡng cố định vẫn là siêu phẳng trong không gian đặc trưng gốc.

### 2.2. Vì sao không dùng trực tiếp hồi quy tuyến tính cho xác suất?

Hồi quy tuyến tính \(w^\mathsf{T}x+b\) có thể cho giá trị nhỏ hơn 0 hoặc lớn hơn 1, không phù hợp với xác suất. Sigmoid đưa đầu ra vào khoảng \((0,1)\). Đồng thời logit cho phép mô hình biểu diễn xác suất bằng một hàm tuyến tính trên log-odds.

Logistic regression thường học \(w,b\) bằng cách tối thiểu hóa **binary cross-entropy** (tương đương cực đại hóa likelihood Bernoulli):

\[
\mathcal L(w,b)
=-\sum_{i=1}^{n}
\left[
y_i\log p_i+(1-y_i)\log(1-p_i)
\right],
\quad
p_i=\sigma(w^\mathsf{T}x_i+b).
\]

Có thể thêm regularization, chẳng hạn L2:

\[
\mathcal L_{\text{reg}}
=\mathcal L+\lambda\lVert w\rVert_2^2.
\]

Regularization hạn chế hệ số quá lớn và giúp kiểm soát overfitting. Cách chuẩn hóa loss và định nghĩa hệ số phạt có thể khác giữa thư viện; khi so sánh phải ghi lại cấu hình.

**Điểm quan trọng:** quá trình fit logistic regression học \(w,b\) để mô hình hóa xác suất theo loss; ngưỡng phân loại là một quyết định riêng. Mặc định dùng 0,5 không có nghĩa thuật toán đã chứng minh đây là ngưỡng tối ưu cho nghiệp vụ.

## 3. Diễn giải hệ số trên thang log-odds

### 3.1. Một đơn vị tăng của đặc trưng

Giữ các đặc trưng khác không đổi, nếu \(x_j\) tăng một đơn vị thì:

\[
z'=z+w_j.
\]

Vì \(z\) là log-odds:

\[
\log\frac{\operatorname{odds}(x_j+1)}
{\operatorname{odds}(x_j)}
=w_j.
\]

Lấy hàm mũ:

\[
\boxed{
\frac{\operatorname{odds}(x_j+1)}
{\operatorname{odds}(x_j)}
=e^{w_j}.
}
\]

\(e^{w_j}\) gọi là **odds ratio** khi tăng \(x_j\) một đơn vị, giữ các biến khác cố định:

- \(w_j>0\): odds lớp 1 tăng.
- \(w_j<0\): odds lớp 1 giảm.
- \(w_j=0\): odds không đổi theo đặc trưng đó trong mô hình.

Ví dụ \(w_j=0{,}7\) thì \(e^{0{,}7}\approx2{,}01\): odds lớp 1 tăng khoảng gấp đôi khi \(x_j\) tăng một đơn vị, các biến khác không đổi. Đây là thay đổi của **odds**, không phải xác suất tăng 2 lần hoặc tăng 70 điểm phần trăm.

### 3.2. Xác suất không tăng một lượng cố định

Do sigmoid phi tuyến, cùng một thay đổi log-odds tạo mức thay đổi xác suất khác nhau tùy điểm bắt đầu.

Ví dụ \(w_j=0{,}7\):

- Nếu xác suất ban đầu 0,10, odds ban đầu \(=0{,}111\). Nhân odds với \(e^{0{,}7}\approx2{,}01\) cho odds mới khoảng 0,223, xác suất mới khoảng 0,182.
- Nếu xác suất ban đầu 0,50, odds ban đầu \(=1\). Odds mới khoảng 2,01, xác suất mới khoảng \(2{,}01/3{,}01\approx0{,}668\).
- Nếu xác suất ban đầu 0,90, odds ban đầu \(=9\). Odds mới khoảng 18,1, xác suất mới khoảng 0,948.

Hệ số giống nhau nhưng thay đổi xác suất lần lượt khoảng 8,2; 16,8 và 4,8 điểm phần trăm. Vì vậy không diễn giải \(w_j\) là “xác suất tăng \(w_j\)” hoặc “tăng \(100w_j\)%”.

### 3.3. Đơn vị và chuẩn hóa ảnh hưởng cách diễn giải

Nếu `amount` đo bằng đồng, hệ số ứng với một đồng có thể rất nhỏ. Nếu đổi sang nghìn đồng, hệ số thay đổi theo thang đo nhưng dự đoán tương đương nếu biến đổi nhất quán. Khi chuẩn hóa:

\[
x_j'=\frac{x_j-\mu_j}{s_j},
\]

hệ số \(w_j\) mô tả thay đổi log-odds khi đặc trưng tăng **một độ lệch chuẩn** (nếu dùng StandardScaler), giữ các đặc trưng khác cố định. Khi báo cáo cần ghi rõ đơn vị và phép biến đổi.

Intercept \(b\) là log-odds khi mọi đặc trưng bằng 0. Nếu các biến đã được center, điểm 0 có thể tương ứng giá trị trung bình; nếu không, nó có thể không phải một trường hợp nghiệp vụ thực tế.

Hệ số và odds ratio mô tả quan hệ có điều kiện trong mô hình. Chúng không chứng minh đặc trưng gây ra kết quả; tương quan giữa đặc trưng, biến bị bỏ sót và sai lệch dữ liệu có thể làm diễn giải thay đổi.

## 4. Ranh giới quyết định từ ngưỡng xác suất

### 4.1. Quy tắc phân lớp

Sau khi mô hình tạo xác suất \(p(x)\), ta chọn ngưỡng \(\tau\), với \(0<\tau<1\):

\[
\hat y=
\begin{cases}
1,&p(x)\ge\tau,\\
0,&p(x)<\tau.
\end{cases}
\]

Ranh giới quyết định là tập điểm mà mô hình vừa đạt ngưỡng:

\[
p(x)=\tau.
\]

Thay logistic model:

\[
\sigma(w^\mathsf{T}x+b)=\tau.
\]

Do sigmoid đơn điệu tăng, lấy logit hai vế:

\[
w^\mathsf{T}x+b
=\log\frac{\tau}{1-\tau}.
\]

Vì vậy:

\[
\boxed{
w^\mathsf{T}x+b-\operatorname{logit}(\tau)=0.
}
\]

Đây là phương trình ranh giới quyết định ở ngưỡng \(\tau\).

### 4.2. Trường hợp ngưỡng 0,5

Với \(\tau=0{,}5\):

\[
\operatorname{logit}(0{,}5)
=\log\frac{0{,}5}{0{,}5}=0.
\]

Ranh giới trở thành:

\[
\boxed{w^\mathsf{T}x+b=0.}
\]

Điểm có \(w^\mathsf{T}x+b>0\) cho xác suất lớn hơn 0,5 và được gán lớp 1; điểm có giá trị âm được gán lớp 0. Tại đúng ranh giới, xác suất bằng 0,5; quy ước ở đây gán lớp 1 khi \(p\ge0{,}5\).

### 4.3. Ngưỡng khác 0,5 làm ranh giới dịch chuyển

Với \(\tau=0{,}8\):

\[
\operatorname{logit}(0{,}8)
=\log\frac{0{,}8}{0{,}2}
=\log4\approx1{,}386.
\]

Ranh giới mới:

\[
w^\mathsf{T}x+b=1{,}386.
\]

Hướng pháp tuyến \(w\) không đổi; ranh giới song song với ranh giới ngưỡng 0,5 và dịch về phía cần điểm tuyến tính cao hơn. Vì thế ngưỡng cao hơn thường làm ít đối tượng được gán lớp dương hơn, precision có thể tăng và recall có thể giảm. Đây là xu hướng, không phải bảo đảm cho mọi tập dữ liệu.

Ngược lại, nếu \(\tau=0{,}2\), logit bằng \(\log(0{,}25)\approx-1{,}386\), nên mô hình cần điểm tuyến tính thấp hơn để gán lớp dương. Thường nhiều đối tượng được gán dương hơn, recall có thể tăng nhưng false positive cũng có thể tăng.

### 4.4. Hình học trong một và hai chiều

**Một đặc trưng:** \(w x+b=\operatorname{logit}(\tau)\) là một điểm ngưỡng trên trục \(x\) (nếu \(w\ne0\)).

**Hai đặc trưng:** với \(x=(x_1,x_2)\):

\[
w_1x_1+w_2x_2+b=\operatorname{logit}(\tau).
\]

Đây là một đường thẳng nếu \(w_2\ne0\):

\[
x_2=
-\frac{w_1}{w_2}x_1
-\frac{b-\operatorname{logit}(\tau)}{w_2}.
\]

**Nhiều đặc trưng:** phương trình là một siêu phẳng (*hyperplane*) trong không gian đặc trưng. Mô hình không nhất thiết phân chia dữ liệu thật hoàn hảo; nó chọn một mặt phẳng quyết định theo tham số đã học.

Nếu ta tạo đặc trưng phi tuyến như \(x_1^2\), \(x_1x_2\) hoặc spline, ranh giới vẫn tuyến tính trong **không gian biểu diễn mới**, nhưng có thể cong khi nhìn trong không gian biến gốc.

## 5. Ví dụ tính tay: từ điểm tuyến tính đến quyết định

### 5.1. Một đặc trưng

Giả sử mô hình có:

\[
z=-3+0{,}8x,\qquad p(x)=\sigma(z),
\]

trong đó \(x\) là số lần truy cập trong một khoảng quan sát đã xác định.

| \(x\) | \(z=-3+0,8x\) | \(p=\sigma(z)\) xấp xỉ |
| ---: | ---: | ---: |
| 0 | -3,0 | 0,047 |
| 2 | -1,4 | 0,198 |
| 3,75 | 0 | 0,500 |
| 5 | 1,0 | 0,731 |
| 6 | 1,8 | 0,858 |

Với ngưỡng 0,5:

\[
-3+0{,}8x=0
\Rightarrow x=\frac{3}{0{,}8}=3{,}75.
\]

Mô hình dự đoán lớp 1 khi \(x\ge3{,}75\), lớp 0 khi \(x<3{,}75\).

Với ngưỡng 0,8:

\[
-3+0{,}8x=\log4\approx1{,}386
\]

\[
x=\frac{3+1{,}386}{0{,}8}
\approx5{,}483.
\]

Ngưỡng cao hơn đòi hỏi số lượt truy cập lớn hơn trong ví dụ này để được gán lớp 1. Lưu ý đây là mô hình giả định: nếu \(x\) có ý nghĩa rủi ro tăng theo chiều ngược lại, dấu của hệ số và chiều phân lớp sẽ đổi.

### 5.2. Hai đặc trưng

Giả sử:

\[
z=0{,}8x_1-0{,}5x_2-1{,}2.
\]

Ở ngưỡng 0,5, ranh giới:

\[
0{,}8x_1-0{,}5x_2-1{,}2=0
\Rightarrow x_2=1{,}6x_1-2{,}4.
\]

Ở ngưỡng 0,8:

\[
0{,}8x_1-0{,}5x_2-1{,}2=1{,}386
\Rightarrow x_2=1{,}6x_1-5{,}172.
\]

Hai đường có cùng độ dốc 1,6 và song song. Điểm ở phía có \(z\) lớn hơn ngưỡng được phân vào lớp 1. Khi thay ngưỡng, ta thay vị trí đường phân chia, không cần huấn luyện lại \(w,b\).

### 5.3. Odds ratio trong ví dụ

Với hệ số \(w=0{,}8\), mỗi lần \(x\) tăng 1:

\[
\operatorname{OR}=e^{0{,}8}\approx2{,}226.
\]

Odds lớp 1 tăng khoảng 2,226 lần, giữ các biến khác cố định. Nếu \(x\) tăng 2 đơn vị, odds ratio là:

\[
e^{2(0{,}8)}=e^{1{,}6}\approx4{,}953.
\]

Không diễn giải đây là xác suất tăng 2,226 lần. Xác suất mới còn phụ thuộc xác suất ban đầu.

## 6. Chọn ngưỡng theo chi phí sai lầm

### 6.1. False positive và false negative

Trong bài toán phát hiện gian lận:

- **True positive (TP):** giao dịch gian lận được gắn cờ.
- **False positive (FP):** giao dịch bình thường bị gắn cờ, có thể làm khách bị từ chối nhầm.
- **True negative (TN):** giao dịch bình thường được cho qua.
- **False negative (FN):** giao dịch gian lận không bị phát hiện.

Ngưỡng thấp thường gắn nhiều giao dịch vào lớp dương hơn, giúp tìm được nhiều ca gian lận nhưng có thể tăng cảnh báo nhầm. Ngưỡng cao giảm số cảnh báo nhưng có thể bỏ sót nhiều gian lận.

### 6.2. Suy ra ngưỡng tối ưu theo chi phí đơn giản

Giả sử xác suất \(p=P(Y=1\mid x)\) đã được hiệu chuẩn và có hai hành động:

- Dự đoán dương: nếu thực tế âm, chịu chi phí \(C_{FP}\).
- Dự đoán âm: nếu thực tế dương, chịu chi phí \(C_{FN}\).

Bỏ qua chi phí của dự đoán đúng và giả sử hai chi phí sai lầm cố định, chi phí kỳ vọng có điều kiện:

\[
L(\text{dương}\mid x)=C_{FP}(1-p),
\]

\[
L(\text{âm}\mid x)=C_{FN}p.
\]

Chọn dương khi chi phí dự đoán dương nhỏ hơn chi phí dự đoán âm:

\[
C_{FP}(1-p)<C_{FN}p.
\]

Sắp xếp:

\[
\boxed{
p>\frac{C_{FP}}{C_{FP}+C_{FN}}.
}
\]

Do đó ngưỡng chi phí trong mô hình đơn giản là:

\[
\tau^*=\frac{C_{FP}}{C_{FP}+C_{FN}}.
\]

Nếu bỏ sót gian lận rất đắt (\(C_{FN}\) lớn), ngưỡng giảm để dễ gắn cờ hơn. Nếu cảnh báo nhầm gây thiệt hại lớn (\(C_{FP}\) lớn), ngưỡng tăng.

**Giới hạn của công thức:** giả định xác suất được hiệu chuẩn đúng với quần thể triển khai, chi phí cố định và chỉ có hai hành động. Nếu có giới hạn số cảnh báo, chi phí theo nhóm, hành động nhiều mức hoặc phân phối thay đổi, cần tối ưu chính sách quyết định theo bối cảnh thực tế.

### 6.3. Ví dụ chi phí

Giả sử chi phí bỏ sót gian lận gấp 4 lần chi phí cảnh báo nhầm:

\[
C_{FN}=4,\quad C_{FP}=1
\Rightarrow\tau^*=\frac{1}{1+4}=0{,}2.
\]

Ngưỡng 0,2 thấp hơn 0,5 vì hệ thống ưu tiên tránh bỏ sót. Đây không phải lựa chọn mặc định cho mọi bài toán; phải dùng chi phí đã được thống nhất và kiểm tra khả năng xử lý cảnh báo.

## 7. Xác suất, xếp hạng và quyết định là ba việc khác nhau

### 7.1. Discrimination và calibration

- **Discrimination (khả năng phân biệt/xếp hạng):** mẫu dương có xu hướng nhận điểm cao hơn mẫu âm hay không? ROC-AUC và average precision đo những khía cạnh của khả năng xếp hạng.
- **Calibration (hiệu chuẩn):** trong nhiều mẫu được dự đoán khoảng 0,8, tỷ lệ dương thực tế có gần 80% không? Có thể xem calibration curve, Brier score hoặc log loss.
- **Decision quality (chất lượng quyết định):** tại ngưỡng/chính sách cụ thể, số FP/FN và chi phí có phù hợp không?

Một mô hình có ROC-AUC tốt nhưng xác suất chưa hiệu chuẩn có thể xếp hạng đúng mà vẫn không phù hợp để dùng công thức ngưỡng chi phí trực tiếp. Ngược lại, mô hình hiệu chuẩn khá không nhất thiết có khả năng xếp hạng tốt.

### 7.2. Ngưỡng 0,5 không phải chân lý

Ngưỡng 0,5 thường được dùng vì đơn giản và đối xứng trong trường hợp chi phí sai lầm bằng nhau, xác suất đã hiệu chuẩn và không có ràng buộc khác. Trong thực tế:

- Lớp dương rất hiếm.
- FP và FN có chi phí khác nhau.
- Nhân viên chỉ có thể xử lý một số lượng cảnh báo mỗi ngày.
- Chính sách có thể yêu cầu mức recall tối thiểu hoặc precision tối thiểu.

Do đó ngưỡng nên được chọn trên **validation**, theo chi phí và giới hạn vận hành đã xác định. Không chọn ngưỡng bằng test.

### 7.3. Thay ngưỡng khác với huấn luyện lại

Nếu giữ \(w,b\) cố định, thay \(\tau\) chỉ thay ranh giới phân lớp. Xác suất dự đoán của mỗi mẫu không đổi. Tuy nhiên, nếu thay class weight, lấy mẫu lại hoặc hiệu chỉnh xác suất, mô hình xác suất có thể thay đổi; khi đó phải đánh giá lại calibration và threshold.

## 8. Thực hành Python: trực quan hóa sigmoid và ranh giới

Ví dụ dùng NumPy, pandas, Matplotlib và scikit-learn. Cài thư viện:

```bash
pip install numpy pandas matplotlib scikit-learn
```

### 8.1. Vẽ sigmoid và các ngưỡng

```python
import numpy as np
import matplotlib.pyplot as plt


def sigmoid(z):
    return 1.0 / (1.0 + np.exp(-z))


z = np.linspace(-7, 7, 400)
p = sigmoid(z)

plt.figure(figsize=(7, 4.5))
plt.plot(z, p, label="sigmoid(z)")
plt.axhline(0.5, linestyle="--", label="threshold = 0.5")
plt.axhline(0.8, linestyle=":", label="threshold = 0.8")
plt.axvline(0.0, linestyle="--", alpha=0.6)
plt.axvline(np.log(0.8 / 0.2), linestyle=":", alpha=0.6)
plt.xlabel("Log-odds / linear score z")
plt.ylabel("Probability")
plt.title("Từ log-odds sang xác suất")
plt.ylim(0, 1)
plt.legend()
plt.tight_layout()
plt.show()
```

Đường sigmoid luôn tăng. Ngưỡng xác suất 0,5 tương ứng \(z=0\); ngưỡng 0,8 tương ứng \(z=\log4\approx1{,}386\).

### 8.2. Huấn luyện logistic regression với hai đặc trưng

```python
import numpy as np
import matplotlib.pyplot as plt

from sklearn.datasets import make_classification
from sklearn.model_selection import train_test_split
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import confusion_matrix, precision_score, recall_score

X, y = make_classification(
    n_samples=1200,
    n_features=2,
    n_redundant=0,
    n_informative=2,
    n_clusters_per_class=1,
    class_sep=1.2,
    weights=[0.75, 0.25],
    random_state=42,
)

X_train, X_test, y_train, y_test = train_test_split(
    X, y, test_size=0.25,
    stratify=y, random_state=42
)

model = make_pipeline(
    StandardScaler(),
    LogisticRegression(C=1.0, max_iter=1000)
)
model.fit(X_train, y_train)

probability = model.predict_proba(X_test)[:, 1]
```

StandardScaler được fit trên train qua pipeline, sau đó áp dụng cùng tham số lên test. Hai đặc trưng giả lập giúp ta có thể vẽ ranh giới trên mặt phẳng.

### 8.3. Vẽ các đường đẳng xác suất và ranh giới

```python
x_min, x_max = X[:, 0].min() - 0.5, X[:, 0].max() + 0.5
y_min, y_max = X[:, 1].min() - 0.5, X[:, 1].max() + 0.5
xx, yy = np.meshgrid(
    np.linspace(x_min, x_max, 250),
    np.linspace(y_min, y_max, 250)
)
grid = np.c_[xx.ravel(), yy.ravel()]
grid_probability = model.predict_proba(grid)[:, 1].reshape(xx.shape)

plt.figure(figsize=(7, 5.5))
plt.scatter(
    X_train[:, 0], X_train[:, 1],
    c=y_train, alpha=0.55, label="Train"
)
contours = plt.contour(
    xx, yy, grid_probability,
    levels=[0.5, 0.8],
    linestyles=["solid", "dashed"]
)
plt.clabel(contours, inline=True, fmt={0.5: "p=0.5", 0.8: "p=0.8"})
plt.xlabel("Feature 1")
plt.ylabel("Feature 2")
plt.title("Đường ranh giới tại các ngưỡng xác suất")
plt.legend()
plt.tight_layout()
plt.show()
```

Đường \(p=0{,}5\) là ranh giới phân lớp mặc định; đường \(p=0{,}8\) là đường đẳng xác suất cao hơn, song song với đường 0,5 trong mô hình tuyến tính hai đặc trưng. Vùng phía có xác suất lớn hơn 0,8 nằm về phía điểm tuyến tính cao hơn.

### 8.4. So sánh quyết định ở hai ngưỡng

```python
for threshold in (0.5, 0.8):
    prediction = (probability >= threshold).astype(int)
    print(f"\nThreshold = {threshold:.1f}")
    print("Confusion matrix:")
    print(confusion_matrix(y_test, prediction))
    print("Precision:",
          round(precision_score(y_test, prediction, zero_division=0), 3))
    print("Recall:",
          round(recall_score(y_test, prediction, zero_division=0), 3))
```

Khi tăng ngưỡng, số dự đoán dương thường giảm. Precision có thể tăng và recall có thể giảm; hãy đọc ma trận nhầm lẫn để thấy số TP/FP/FN/TN thực tế. Không suy ra kết quả cụ thể trước khi chạy vì nó phụ thuộc dữ liệu giả lập và phiên bản thư viện.

## 9. Các lỗi thường gặp khi diễn giải logistic regression

| Lỗi | Vì sao sai | Cách diễn giải đúng |
| --- | --- | --- |
| Gọi \(w^\mathsf{T}x+b\) là xác suất | Điểm tuyến tính có thể nhận mọi giá trị thực. | Đây là log-odds; sigmoid mới đổi thành xác suất. |
| Odds bằng xác suất | Hai đại lượng có thang đo khác nhau. | Odds \(=p/(1-p)\); đổi lại \(p=\text{odds}/(1+\text{odds})\). |
| Hệ số 0,7 nghĩa xác suất tăng 70% | Hệ số tác động lên log-odds. | Odds nhân với \(e^{0,7}\), còn thay đổi xác suất phụ thuộc điểm bắt đầu. |
| Ranh giới luôn là \(z=0\) | Chỉ đúng với ngưỡng xác suất 0,5. | Ngưỡng \(\tau\) cho \(z=\operatorname{logit}(\tau)\). |
| Ngưỡng 0,5 luôn tối ưu | Bỏ qua chi phí FP/FN, prevalence và năng lực xử lý. | Chọn ngưỡng trên validation theo mục tiêu. |
| Xác suất 0,9 nghĩa mô hình đúng 90% cho mẫu này | Xác suất là mức bất định dự đoán, không phải cam kết từng trường hợp. | Kiểm tra calibration trên nhiều mẫu và theo nhóm. |
| Hệ số dương chứng minh đặc trưng gây ra nhãn | Hệ số mô tả quan hệ có điều kiện của mô hình. | Không kết luận nhân quả nếu chưa có thiết kế thích hợp. |
| Thay ngưỡng làm thay đổi xác suất | Threshold chỉ thay quyết định từ xác suất đã có. | Xác suất giữ nguyên; nhãn dự đoán có thể đổi. |

## 10. Bài tập tự luyện

### Đề bài

**Bài 1 — Đổi xác suất sang odds và log-odds.** Với \(p=0{,}75\), tính odds và log-odds. Nếu odds bằng 3, xác suất là bao nhiêu?

**Bài 2 — Đổi log-odds sang xác suất.** Mô hình có điểm tuyến tính \(z=1{,}5\). Tính \(p=\sigma(z)\) xấp xỉ. Mẫu được gán lớp nào ở ngưỡng 0,5?

**Bài 3 — Diễn giải hệ số.** Một đặc trưng có hệ số \(w=0{,}4\). Tính odds ratio khi đặc trưng tăng 1 đơn vị. Có thể nói xác suất tăng 40% không? Vì sao?

**Bài 4 — Ranh giới một chiều.** Cho \(z=-2+0{,}5x\). Tìm ngưỡng \(x\) tại \(\tau=0{,}5\) và \(\tau=0{,}8\). Vì sao hai ngưỡng khác nhau?

**Bài 5 — Ranh giới hai chiều.** Cho \(z=2x_1-x_2+1\). Viết phương trình ranh giới tại ngưỡng 0,5 và 0,8.

**Bài 6 — Chọn ngưỡng theo chi phí.** Chi phí FP là 3, chi phí FN là 9. Theo mô hình chi phí đơn giản, ngưỡng tối ưu là bao nhiêu? Giải thích chiều thay đổi so với 0,5.

**Bài 7 — Phân biệt ba chất lượng.** Một mô hình có ROC-AUC cao nhưng xác suất dự đoán không hiệu chuẩn. Mô hình có thể xếp hạng tốt không? Có nên dùng trực tiếp xác suất đó trong công thức ngưỡng chi phí không?

**Bài 8 — Thay ngưỡng.** Giữ nguyên mô hình logistic, tăng threshold từ 0,5 lên 0,85. Đại lượng nào giữ nguyên và đại lượng nào có thể thay đổi?

### Gợi ý đối chiếu

1. Odds \(=0{,}75/0{,}25=3\); log-odds \(=\log3\approx1{,}099\). Odds 3 đổi về xác suất \(3/(1+3)=0{,}75\).
2. \(\sigma(1{,}5)=1/(1+e^{-1{,}5})\approx0{,}818\). Ở ngưỡng 0,5, gán lớp 1.
3. Odds ratio \(=e^{0{,}4}\approx1{,}492\). Odds tăng khoảng 49,2%, không phải xác suất tăng 40%; mức đổi xác suất phụ thuộc xác suất ban đầu.
4. Ngưỡng 0,5: \(-2+0{,}5x=0\Rightarrow x=4\). Ngưỡng 0,8: \(z=\log4\approx1{,}386\), nên \(x=(2+1{,}386)/0{,}5\approx6{,}772\). Ngưỡng cao yêu cầu điểm tuyến tính lớn hơn.
5. Với 0,5: \(2x_1-x_2+1=0\), tức \(x_2=2x_1+1\). Với 0,8: \(2x_1-x_2+1=\log4\), tức \(x_2=2x_1+1-\log4\approx2x_1-0{,}386\).
6. \(\tau^*=C_{FP}/(C_{FP}+C_{FN})=3/(3+9)=0{,}25\). FN đắt hơn nên hạ ngưỡng để phát hiện nhiều ca dương hơn.
7. Có thể xếp hạng tốt vì ROC-AUC đo thứ tự điểm giữa dương/âm. Nhưng xác suất chưa hiệu chuẩn nên không nên dùng trực tiếp trong công thức chi phí mà chưa hiệu chuẩn/kiểm tra trên dữ liệu phù hợp.
8. Xác suất và tham số \(w,b\) giữ nguyên. Nhãn dự đoán, ranh giới, số TP/FP/TN/FN, precision và recall có thể thay đổi.

## Ghi nhớ

- **Odds** là \(p/(1-p)\); **log-odds** là \(\log(p/(1-p))\); sigmoid đổi log-odds thành xác suất.
- Logistic regression tuyến tính trên **log-odds**: \(z=w^\mathsf{T}x+b\), \(p=\sigma(z)\).
- Hệ số \(w_j\) làm odds thay đổi theo hệ số nhân \(e^{w_j}\) cho một đơn vị tăng của đặc trưng, giữ các biến khác cố định; nó không phải mức tăng xác suất cố định.
- Với threshold \(\tau\), ranh giới là \(w^\mathsf{T}x+b=\operatorname{logit}(\tau)\); chỉ ở \(\tau=0{,}5\) mới là \(w^\mathsf{T}x+b=0\).
- **Xác suất, khả năng xếp hạng và quyết định** là ba khía cạnh khác nhau. Chọn ngưỡng theo chi phí và năng lực vận hành trên validation, kiểm tra calibration và giữ test độc lập.
