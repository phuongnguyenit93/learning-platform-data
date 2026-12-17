# Gaussian Naive Bayes cho đặc trưng liên tục

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích cách định lý Bayes kết hợp xác suất tiên nghiệm và likelihood để phân loại.
2. Mô tả giả định độc lập có điều kiện của Naive Bayes và phân phối Gaussian của từng đặc trưng liên tục.
3. Tính prior, trung bình và phương sai theo lớp từ dữ liệu huấn luyện.
4. Tính log-posterior, so sánh các lớp và diễn giải xác suất dự đoán.
5. Hiểu vai trò của variance smoothing, xử lý giá trị thiếu, outlier và đặc trưng tương quan.
6. Huấn luyện Gaussian Naive Bayes bằng scikit-learn, chọn cấu hình bằng validation và đánh giá trên dữ liệu chưa dùng để fit.
7. Nhận diện giới hạn của mô hình, đặc biệt về giả định phân phối, calibration và class imbalance.

Bài thuộc chương **Phân loại xác suất** trong module **AI_MACHINE_LEARNING**. Module hướng tới chuyển bài toán thực tế thành bài toán tìm kiếm, suy luận hoặc học máy; chuẩn bị dữ liệu, xây dựng đặc trưng, huấn luyện và so sánh mô hình học máy cổ điển, phân tích sai số và khả năng khái quát hóa. Gaussian Naive Bayes (Gaussian NB) là một baseline xác suất gọn nhẹ cho dữ liệu có các đặc trưng liên tục. Mô hình ước lượng phân phối của từng đặc trưng trong mỗi lớp rồi dùng định lý Bayes để tính lớp có posterior lớn nhất.

## 1. Bài toán phân loại xác suất

Giả sử một nền tảng học trực tuyến muốn dự đoán một học viên có ngừng hoạt động trong 7 ngày tiếp theo hay không. Tại thời điểm dự đoán, hệ thống biết:

- `study_minutes_7d`: số phút học trong 7 ngày vừa qua.
- `active_days_7d`: số ngày có hoạt động trong 7 ngày vừa qua.
- `completed_lessons_7d`: số bài học đã hoàn thành.
- `late_submissions_30d`: số lần nộp bài muộn trong 30 ngày vừa qua.

Nhãn mục tiêu:

- \(y=0\): học viên tiếp tục hoạt động.
- \(y=1\): học viên ngừng hoạt động trong cửa sổ 7 ngày tiếp theo.

Đây là bài toán phân loại nhị phân. Thay vì chỉ trả về nhãn, mô hình xác suất ước lượng:

\[
P(y=0\mid x),\qquad P(y=1\mid x),
\]

với \(x\) là vector đặc trưng của học viên tại cutoff.

Nếu xác suất ngừng hoạt động là 0,82, hệ thống có thể ưu tiên một hành động hỗ trợ. Tuy nhiên, quyết định hành động còn phụ thuộc ngưỡng, chi phí sai lầm, năng lực hỗ trợ và độ tin cậy của xác suất.

## 2. Định lý Bayes

Với lớp \(c\) và vector đặc trưng \(x\), định lý Bayes:

\[
P(y=c\mid x)
=\frac{P(x\mid y=c)P(y=c)}{P(x)}.
\]

Trong đó:

- \(P(y=c\mid x)\): **posterior**, xác suất thuộc lớp \(c\) sau khi quan sát \(x\).
- \(P(x\mid y=c)\): **likelihood**, xác suất quan sát đặc trưng \(x\) nếu biết lớp là \(c\).
- \(P(y=c)\): **prior**, xác suất tiên nghiệm của lớp trước khi quan sát đặc trưng.
- \(P(x)\): bằng chứng (evidence), chuẩn hóa posterior để tổng xác suất các lớp bằng 1.

Với một mẫu \(x\) cố định, \(P(x)\) giống nhau giữa các lớp. Vì vậy, khi chỉ cần chọn lớp có posterior lớn nhất:

\[
\hat y=\arg\max_c P(x\mid y=c)P(y=c).
\]

Đây là quy tắc **maximum a posteriori (MAP)**.

### 2.1. Ví dụ về prior

Giả sử trong dữ liệu huấn luyện:

- 900 học viên tiếp tục hoạt động.
- 100 học viên ngừng hoạt động trong cửa sổ mục tiêu.

Ước lượng prior theo tần suất:

\[
P(y=0)=0{,}9,\qquad P(y=1)=0{,}1.
\]

Trước khi xem đặc trưng, mô hình đã xem lớp tiếp tục hoạt động là phổ biến hơn. Nhưng nếu likelihood của một hồ sơ phù hợp với lớp ngừng hoạt động đủ lớn, posterior vẫn có thể nghiêng về lớp 1.

Prior phản ánh tỷ lệ lớp trong tập dùng để ước lượng hoặc prior do người thiết kế cung cấp. Nó không tự giải quyết chi phí false positive/false negative.

## 3. Vì sao gọi là Naive Bayes?

Likelihood \(P(x\mid y=c)\) là phân phối đồng thời của toàn bộ đặc trưng. Nếu có nhiều chiều, việc ước lượng trực tiếp phân phối này cần nhiều dữ liệu.

Naive Bayes dùng giả định **các đặc trưng độc lập có điều kiện theo lớp**:

\[
P(x_1,\ldots,x_p\mid y=c)
=\prod_{j=1}^{p}P(x_j\mid y=c).
\]

Do đó:

\[
P(y=c\mid x)
\propto P(y=c)\prod_{j=1}^{p}P(x_j\mid y=c).
\]

Giả định nói rằng khi đã biết lớp, việc quan sát một đặc trưng không cung cấp thêm thông tin về đặc trưng khác theo mô hình xác suất. Đây là giả định mạnh. Trong dữ liệu thực, số phút học và số ngày hoạt động có thể tương quan rõ rệt.

Naive Bayes vẫn có thể phân loại hữu ích dù giả định độc lập không hoàn toàn đúng. Tuy nhiên, các xác suất posterior có thể quá tự tin hoặc kém calibration khi nhiều đặc trưng mang thông tin trùng lặp.

## 4. Giả định Gaussian cho đặc trưng liên tục

Gaussian Naive Bayes giả định mỗi đặc trưng liên tục có phân phối Gaussian riêng trong từng lớp:

\[
X_j\mid (Y=c)\sim
\mathcal N(\mu_{cj},\sigma_{cj}^{2}).
\]

Trong đó:

- \(\mu_{cj}\): trung bình của đặc trưng \(j\) trong lớp \(c\).
- \(\sigma_{cj}^{2}\): phương sai của đặc trưng \(j\) trong lớp \(c\).

Hàm mật độ Gaussian:

\[
P(x_j\mid y=c)
=\frac{1}{\sqrt{2\pi\sigma_{cj}^{2}}}
\exp\left(
-\frac{(x_j-\mu_{cj})^2}{2\sigma_{cj}^{2}}
\right).
\]

Với \(p\) đặc trưng, likelihood được xấp xỉ bằng tích các mật độ một chiều:

\[
P(x\mid y=c)
=\prod_{j=1}^{p}
\frac{1}{\sqrt{2\pi\sigma_{cj}^{2}}}
\exp\left(
-\frac{(x_j-\mu_{cj})^2}{2\sigma_{cj}^{2}}
\right).
\]

Mô hình không ước lượng ma trận hiệp phương sai đầy đủ. Mỗi lớp có một trung bình và phương sai riêng cho từng đặc trưng. Đây là lý do Gaussian NB có thể huấn luyện nhanh và cần ít tham số hơn mô hình Gaussian tổng quát.

### 4.1. Trực giác

Giả sử trong lớp tiếp tục hoạt động, số phút học 7 ngày thường tập trung quanh 180 phút. Trong lớp ngừng hoạt động, số phút học thường tập trung quanh 25 phút.

Một học viên có 210 phút học sẽ có likelihood cao hơn dưới phân phối của lớp tiếp tục hoạt động, nếu các tham số ước lượng phản ánh đúng dữ liệu.

Mỗi đặc trưng đóng góp một mật độ riêng. Mô hình nhân các mật độ với nhau rồi nhân prior để so sánh các lớp.

### 4.2. Phân phối cần xét theo từng lớp

Không cần giả định một đặc trưng có cùng phân phối ở mọi lớp. Ví dụ `study_minutes_7d` có thể:

- Có trung bình cao và phương sai nhỏ trong lớp tiếp tục hoạt động.
- Có trung bình thấp và phương sai lớn trong lớp ngừng hoạt động.

Hai tham số được ước lượng riêng cho từng cặp lớp/đặc trưng.

## 5. Ước lượng tham số từ dữ liệu

Với tập huấn luyện có \(n_c\) mẫu thuộc lớp \(c\), prior theo tần suất:

\[
\hat P(y=c)=\frac{n_c}{n}.
\]

Trung bình của đặc trưng \(j\) trong lớp \(c\):

\[
\hat\mu_{cj}
=\frac{1}{n_c}\sum_{i:y_i=c}x_{ij}.
\]

Phương sai maximum likelihood:

\[
\hat\sigma_{cj}^{2}
=\frac{1}{n_c}
\sum_{i:y_i=c}(x_{ij}-\hat\mu_{cj})^2.
\]

Lưu ý mẫu số là \(n_c\), không phải \(n_c-1\). Gaussian NB thường dùng ước lượng maximum likelihood cho Gaussian, không dùng ước lượng phương sai mẫu không chệch như một số phép thống kê mô tả.

### 5.1. Ví dụ tính tham số

Giả sử dữ liệu huấn luyện rút gọn có hai đặc trưng:

- \(x_1\): số giờ học trong tuần.
- \(x_2\): số ngày hoạt động trong tuần.

Các mẫu thuộc hai lớp:

| Lớp | \(x_1\) | \(x_2\) |
|---|---:|---:|
| Tiếp tục (0) | 2 | 1 |
| Tiếp tục (0) | 4 | 2 |
| Tiếp tục (0) | 6 | 3 |
| Ngừng (1) | 0 | 0 |
| Ngừng (1) | 1 | 0 |
| Ngừng (1) | 2 | 1 |

Mỗi lớp có 3 mẫu nên:

\[
\hat P(y=0)=\hat P(y=1)=\frac36=0{,}5.
\]

Với lớp tiếp tục:

\[
\hat\mu_{0,1}=\frac{2+4+6}{3}=4,
\qquad
\hat\mu_{0,2}=\frac{1+2+3}{3}=2.
\]

\[
\hat\sigma_{0,1}^{2}
=\frac{(2-4)^2+(4-4)^2+(6-4)^2}{3}
=\frac83.
\]

\[
\hat\sigma_{0,2}^{2}
=\frac{(1-2)^2+(2-2)^2+(3-2)^2}{3}
=\frac23.
\]

Với lớp ngừng:

\[
\hat\mu_{1,1}=\frac{0+1+2}{3}=1,
\qquad
\hat\mu_{1,2}=\frac{0+0+1}{3}=\frac13.
\]

\[
\hat\sigma_{1,1}^{2}=\frac23,
\qquad
\hat\sigma_{1,2}^{2}=\frac29.
\]

Bảng tham số:

| Lớp | Đặc trưng | Mean \(\mu\) | Variance \(\sigma^2\) |
|---|---|---:|---:|
| Tiếp tục (0) | Giờ học | 4 | \(8/3\) |
| Tiếp tục (0) | Ngày hoạt động | 2 | \(2/3\) |
| Ngừng (1) | Giờ học | 1 | \(2/3\) |
| Ngừng (1) | Ngày hoạt động | \(1/3\) | \(2/9\) |

Đây là ví dụ nhỏ để minh họa cách tính. Với vài mẫu, ước lượng mean và variance rất không chắc chắn; mô hình thực tế cần dữ liệu đủ đại diện và kiểm tra độ ổn định.

## 6. Tính posterior bằng log-probability

Với nhiều đặc trưng, nhân trực tiếp các mật độ có thể tạo số rất nhỏ và bị underflow. Ta chuyển tích thành tổng log:

\[
\log P(y=c,x)
=\log P(y=c)+
\sum_{j=1}^{p}\log P(x_j\mid y=c).
\]

Thay mật độ Gaussian:

\[
\boxed{
\log P(y=c,x)
=\log P(y=c)
-\frac12\sum_{j=1}^{p}
\left[
\log(2\pi\sigma_{cj}^{2})
+\frac{(x_j-\mu_{cj})^2}{\sigma_{cj}^{2}}
\right].
}
\]

Đại lượng này là log-joint score chưa chuẩn hóa theo lớp. Vì \(\log P(x)\) giống nhau với mọi lớp, ta có thể chọn lớp có score cao nhất.

Để có posterior đã chuẩn hóa:

\[
P(y=c\mid x)
=\frac{\exp(s_c)}
{\sum_{r}\exp(s_r)},
\]

trong đó \(s_c\) là log-joint score. Trong triển khai số, dùng log-sum-exp để tránh overflow/underflow khi chuẩn hóa.

Với nhiều hơn hai lớp, tính một score \(s_c\) cho từng lớp, sau đó chuẩn hóa trên tất cả lớp bằng cùng công thức. Lớp dự đoán là lớp có posterior lớn nhất; không cần viết công thức riêng cho từng cặp lớp.

### 6.1. Tính tay một dự đoán

Với tham số ở mục 5, xét học viên mới:

\[
x=(3,\ 1{,}5).
\]

Log-joint score của lớp tiếp tục:

\[
\begin{aligned}
s_0
&=\log(0{,}5)-\frac12\left[
\log(2\pi\cdot 8/3)+\frac{(3-4)^2}{8/3}\right.\\
&\qquad\left.+
\log(2\pi\cdot 2/3)+\frac{(1{,}5-2)^2}{2/3}
\right]\\
&\approx -3{,}193.
\end{aligned}
\]

Log-joint score của lớp ngừng:

\[
\begin{aligned}
s_1
&=\log(0{,}5)-\frac12\left[
\log(2\pi\cdot 2/3)+\frac{(3-1)^2}{2/3}\right.\\
&\qquad\left.+
\log(2\pi\cdot 2/9)+
\frac{(1{,}5-1/3)^2}{2/9}
\right]\\
&\approx -7{,}639.
\end{aligned}
\]

Vì \(s_0>s_1\), mô hình dự đoán lớp tiếp tục hoạt động. Chuẩn hóa hai score:

\[
P(y=0\mid x)
=\frac{e^{s_0}}{e^{s_0}+e^{s_1}}
\approx0{,}988,
\]

\[
P(y=1\mid x)\approx0{,}012.
\]

Kết quả cho thấy mô hình nghiêng mạnh về lớp 0 theo các tham số ví dụ. Nó không có nghĩa xác suất 98,8% đã được hiệu chỉnh tốt trên dữ liệu thực.

## 7. Variance smoothing và phương sai bằng 0

Nếu một đặc trưng có cùng giá trị trong tất cả mẫu của một lớp, phương sai ước lượng có thể bằng 0. Công thức Gaussian khi đó không xác định vì có phép chia cho \(\sigma^2\).

Gaussian NB trong scikit-learn dùng **variance smoothing** để cộng một lượng nhỏ vào phương sai, giúp tránh phương sai bằng 0 hoặc quá nhỏ:

\[
\epsilon
=\texttt{var\_smoothing}
\times \max_j\operatorname{Var}(X_j).
\]

Phương sai dùng khi tính likelihood được làm ổn định bằng lượng \(\epsilon\) này.

### 7.1. Ý nghĩa của var_smoothing

- Giá trị nhỏ: ít thay đổi phương sai ước lượng, nhưng có thể chưa đủ ổn định với đặc trưng gần như hằng.
- Giá trị lớn: làm phân phối rộng hơn, giảm độ nhạy với sai khác nhỏ; nếu quá lớn có thể làm mất tín hiệu phân biệt.
- Đây là siêu tham số nên chọn trên validation, không phải một con số đúng cho mọi dữ liệu.

Vì scikit-learn lấy mức variance tham chiếu lớn nhất trên các đặc trưng, thang đo rất khác nhau có thể ảnh hưởng lượng smoothing. Có thể thử chuẩn hóa biến số trong pipeline và đánh giá lại. Chuẩn hóa không làm dữ liệu Gaussian hơn, nhưng có thể giúp quy mô số học và smoothing hợp lý hơn.

### 7.2. Cột hằng

Nếu một cột hằng trên toàn bộ train, nó thường không cung cấp thông tin phân biệt. Hãy kiểm tra và loại cột đó trước khi fit. Smoothing không biến một cột không có thông tin thành đặc trưng hữu ích.

## 8. Đặc trưng liên tục nào phù hợp với Gaussian NB?

Gaussian NB phù hợp nhất khi:

- Đặc trưng là biến số liên tục.
- Trong từng lớp, phân phối từng chiều có dạng gần Gaussian hoặc xấp xỉ đủ tốt cho nhiệm vụ phân loại.
- Số mẫu đủ để ước lượng mean và variance theo lớp.
- Không gian đặc trưng không có quá nhiều chiều trùng lặp thông tin.

Estimator GaussianNB của scikit-learn nhận dữ liệu dạng dense. Nếu dữ liệu one-hot tạo ma trận sparse rất lớn, không nên ép thành dense chỉ để dùng estimator này; cân nhắc biến thể Naive Bayes hỗ trợ sparse hoặc mô hình khác.

### 8.1. Kiểm tra phân phối theo lớp

Không chỉ xem histogram của toàn bộ dữ liệu. Cần xem phân phối của từng đặc trưng **bên trong từng lớp**:

- Histogram hoặc density plot.
- Mean, median, standard deviation và quantile.
- Outlier và đuôi phân phối.
- Sự khác biệt giữa các fold hoặc giai đoạn thời gian.

Một đặc trưng có phân phối hai đỉnh hoặc đuôi lệch mạnh trong từng lớp có thể không phù hợp với một Gaussian đơn.

### 8.2. Biến lệch phải

Số lần truy cập, thời lượng học hoặc số yêu cầu hỗ trợ thường lệch phải. Có thể thử biến đổi như:

\[
x'=\log(1+x)
\]

cho biến không âm, rồi kiểm tra phân phối theo lớp và hiệu năng trên validation.

Biến đổi phải có lý do và được áp dụng nhất quán trong pipeline. Không tự động log mọi cột; biến có giá trị âm hoặc có ý nghĩa khác cần quy tắc riêng.

### 8.3. Outlier

Gaussian có đuôi giảm nhanh và ước lượng mean/variance nhạy với giá trị cực đoan. Một vài outlier có thể làm variance phình lớn, khiến likelihood kém phân biệt.

Có thể:

- Kiểm tra lỗi đo lường và giá trị không hợp lệ.
- Dùng biến đổi phù hợp.
- Cân nhắc clipping theo ngưỡng được xác định từ train/nghiệp vụ.
- So sánh với mô hình ít nhạy với phân phối Gaussian.

Không xóa outlier chỉ vì nó làm score xấu; có thể đó là nhóm đối tượng thực sự quan trọng.

## 9. Độc lập có điều kiện và tương quan giữa đặc trưng

Giả sử `study_minutes_7d` và `active_days_7d` đều phản ánh mức độ tham gia. Ngay cả khi biết nhãn, hai đặc trưng vẫn có thể tương quan.

Naive Bayes nhân likelihood riêng:

\[
P(x_1,x_2\mid y=c)
\approx P(x_1\mid y=c)P(x_2\mid y=c).
\]

Nếu hai biến chứa gần như cùng một tín hiệu, mô hình có thể đếm tín hiệu đó nhiều lần và tạo posterior quá tự tin.

### 9.1. Dấu hiệu giả định độc lập không phù hợp

- Ma trận tương quan trong từng lớp có nhiều cặp tương quan mạnh.
- Xác suất dự đoán rất gần 0 hoặc 1 nhưng sai thường xuyên.
- Log loss/Brier score kém dù accuracy khá.
- Calibration curve lệch rõ khỏi đường lý tưởng.
- Bỏ một trong hai đặc trưng tương quan làm xác suất thay đổi mạnh.

Tương quan tuyến tính thấp không chứng minh độc lập; có thể tồn tại phụ thuộc phi tuyến.

### 9.2. Cách xử lý

- Loại bớt đặc trưng trùng thông tin nếu có cơ sở.
- Nhóm hoặc biến đổi đặc trưng để giảm dư thừa.
- So sánh Gaussian NB với Logistic Regression, LDA/QDA hoặc mô hình khác.
- Đánh giá calibration riêng nếu xác suất được dùng cho quyết định.

Không cần loại mọi cặp tương quan. Mục tiêu là biết giả định ảnh hưởng thế nào đến dự đoán và xác suất, rồi kiểm chứng bằng dữ liệu.

## 10. Gaussian NB và các biến phân loại

Gaussian NB mô hình hóa mỗi đặc trưng bằng mật độ Gaussian. Vì vậy, không nên đưa trực tiếp mã danh mục tùy ý như `device_type=1,2,3` vào mô hình rồi diễn giải khoảng cách giữa chúng như biến liên tục.

Các biến thể Naive Bayes khác phù hợp với kiểu dữ liệu khác:

| Kiểu dữ liệu | Biến thể thường cân nhắc | Likelihood |
|---|---|---|
Đặc trưng liên tục | GaussianNB | Gaussian theo từng lớp |
Đếm/tần suất không âm | MultinomialNB | Multinomial |
Đặc trưng nhị phân | BernoulliNB | Bernoulli |
Danh mục rời rạc | CategoricalNB | Categorical |

Nếu dữ liệu hỗn hợp gồm số và danh mục, có thể thiết kế likelihood riêng theo kiểu dữ liệu rồi kết hợp trong một mô hình Naive Bayes hỗn hợp. One-hot danh mục rồi dùng GaussianNB có thể chạy, nhưng khi đó mô hình đang giả định các cột 0/1 có mật độ Gaussian; đây thường là xấp xỉ không tự nhiên. Hãy so sánh với biến thể phù hợp hơn hoặc mô hình hỗn hợp có đặc tả rõ.

## 11. Prior, mất cân bằng lớp và quyết định

Prior mặc định thường được ước lượng từ tỷ lệ lớp trong train. Nếu lớp ngừng hoạt động hiếm, prior của lớp này nhỏ hơn.

### 11.1. Ước lượng prior theo dữ liệu

Với 90% lớp 0 và 10% lớp 1:

\[
P(y=0)=0{,}9,\qquad P(y=1)=0{,}1.
\]

Đây là prior phù hợp nếu tập train đại diện cho phân phối triển khai và mục tiêu là posterior theo phân phối đó.

### 11.2. Cung cấp prior theo nghiệp vụ

scikit-learn cho phép truyền `priors` vào GaussianNB. Chỉ nên đặt prior khác tần suất quan sát khi có cơ sở về tỷ lệ lớp triển khai hoặc thiết kế lấy mẫu. Prior tự chọn có thể thay đổi ranh giới quyết định và calibration.

Nếu train đã được oversample/undersample, prior thực nghiệm trên dữ liệu đã lấy mẫu có thể không phản ánh tỷ lệ production. Cần cân nhắc prior triển khai hoặc hiệu chỉnh xác suất theo tỷ lệ lớp thực tế.

### 11.3. Ngưỡng quyết định không nhất thiết là 0,5

Với xác suất lớp dương \(p=P(y=1\mid x)\), ngưỡng 0,5 tương ứng với chi phí sai lầm đối xứng và các giả định quyết định đơn giản.

Nếu:

- \(C_{FP}\): chi phí dự đoán dương khi thực tế âm.
- \(C_{FN}\): chi phí dự đoán âm khi thực tế dương.

Trong trường hợp chỉ có hai hành động và hai loại sai lầm này, chọn lớp dương khi:

\[
p>\frac{C_{FP}}{C_{FP}+C_{FN}}.
\]

Nếu bỏ sót học viên cần hỗ trợ có chi phí cao, \(C_{FN}\) lớn và ngưỡng có thể thấp hơn 0,5. Ngưỡng cần được chọn trên validation theo mục tiêu và capacity, sau đó đánh giá trên test giữ lại.

## 12. Huấn luyện GaussianNB bằng scikit-learn

`GaussianNB` là estimator cho phân loại Gaussian Naive Bayes. Nó ước lượng prior, mean và variance từ dữ liệu train.

### 12.1. Chuẩn bị dữ liệu số

Ví dụ dùng các đặc trưng liên tục:

~~~python
import pandas as pd

numeric_features = [
    "study_minutes_7d",
    "active_days_7d",
    "completed_lessons_7d",
    "late_submissions_30d",
]

# X_train, X_valid, X_test là DataFrame.
# y_train, y_valid, y_test là Series chứa nhãn 0/1.
X_train_numeric = X_train[numeric_features]
X_valid_numeric = X_valid[numeric_features]
X_test_numeric = X_test[numeric_features]
~~~

Chỉ chọn các cột số có ý nghĩa liên tục. ID, mã danh mục và trường được tạo sau cutoff không được đưa vào chỉ vì chúng có thể chuyển thành số.

### 12.2. Pipeline imputation, scaling và GaussianNB

~~~python
from sklearn.impute import SimpleImputer
from sklearn.naive_bayes import GaussianNB
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

gnb_model = Pipeline(steps=[
    ("imputer", SimpleImputer(strategy="median")),
    ("scaler", StandardScaler()),
    ("classifier", GaussianNB(var_smoothing=1e-9)),
])

gnb_model.fit(X_train_numeric, y_train)

y_pred = gnb_model.predict(X_valid_numeric)
y_proba = gnb_model.predict_proba(X_valid_numeric)

print("Classes:", gnb_model.named_steps["classifier"].classes_)
print("First probabilities:", y_proba[:5])
~~~

GaussianNB có thể fit trực tiếp các đặc trưng số chưa scale; scaling không phải điều kiện toán học bắt buộc nếu biến đổi được áp dụng nhất quán. Trong pipeline này, StandardScaler giúp đưa các chiều về thang đo tương đương và làm rõ tác động của `var_smoothing`, nhưng không làm cho phân phối trở nên Gaussian. Scaler chỉ được fit trên train để tránh leakage.

Nếu không có missing, có thể bỏ bước imputer. Nếu missing mang thông tin, cân nhắc thêm chỉ báo missing và đánh giá; chỉ báo nhị phân cũng không tuân theo giả định Gaussian liên tục một cách chính xác.

### 12.3. Xem tham số đã học

~~~python
gnb = gnb_model.named_steps["classifier"]

print("Class order:", gnb.classes_)
print("Class priors:", gnb.class_prior_)
print("Means by class:\n", gnb.theta_)
print("Variances by class:\n", gnb.var_)
print("Variance smoothing epsilon:", gnb.epsilon_)
~~~

`theta_` chứa mean theo lớp và đặc trưng; `var_` chứa variance đã được smoothing. Thứ tự hàng tương ứng với `classes_`, không nên tự giả định thứ tự lớp nếu nhãn không phải 0/1.

### 12.4. Cung cấp class prior

~~~python
from sklearn.naive_bayes import GaussianNB

# Chỉ dùng khi đã có cơ sở về prior triển khai.
gnb_with_prior = GaussianNB(
    priors=[0.9, 0.1],
    var_smoothing=1e-9,
)
~~~

Danh sách prior phải khớp thứ tự lớp mà mô hình nhận được. Với ví dụ nhãn 0/1, thứ tự thường là [0, 1]; hãy xác nhận bằng `classes_` sau fit. Không đặt prior tùy ý chỉ để tăng recall mà không kiểm tra posterior và calibration.

## 13. Chọn var_smoothing bằng validation

Thay đổi `var_smoothing` có thể ảnh hưởng mạnh khi một số đặc trưng có phương sai rất nhỏ. Có thể thử dải log-scale:

~~~python
import numpy as np

from sklearn.impute import SimpleImputer
from sklearn.model_selection import GridSearchCV, StratifiedKFold
from sklearn.naive_bayes import GaussianNB
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

gnb_pipeline = Pipeline(steps=[
    ("imputer", SimpleImputer(strategy="median")),
    ("scaler", StandardScaler()),
    ("classifier", GaussianNB()),
])

param_grid = {
    "classifier__var_smoothing": np.logspace(-12, -6, 7),
}

cv = StratifiedKFold(
    n_splits=5,
    shuffle=True,
    random_state=42,
)

search = GridSearchCV(
    estimator=gnb_pipeline,
    param_grid=param_grid,
    scoring="neg_log_loss",
    cv=cv,
    n_jobs=-1,
)

search.fit(X_train_numeric, y_train)

print("Best parameters:", search.best_params_)
print("Best CV log loss:", -search.best_score_)
best_gnb = search.best_estimator_
~~~

Ví dụ dùng log loss vì xác suất có vai trò quan trọng. Nếu mục tiêu là phân loại dưới một ngưỡng cụ thể, có thể chọn metric khác như balanced accuracy hoặc macro-F1, nhưng phải ghi rõ mục tiêu tối ưu. Nếu dữ liệu có nhóm hoặc thời gian, thay `StratifiedKFold` bằng splitter phù hợp.

## 14. Đánh giá mô hình

Không nên kết luận Gaussian NB tốt chỉ vì accuracy cao. Cần xem metric phù hợp với tỷ lệ lớp và mục tiêu.

### 14.1. Confusion matrix và metric phân loại

~~~python
from sklearn.metrics import (
    accuracy_score,
    balanced_accuracy_score,
    classification_report,
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score,
)

y_pred = best_gnb.predict(X_test_numeric)

print("Accuracy:", accuracy_score(y_test, y_pred))
print("Balanced accuracy:", balanced_accuracy_score(y_test, y_pred))
print("Precision:", precision_score(y_test, y_pred, zero_division=0))
print("Recall:", recall_score(y_test, y_pred, zero_division=0))
print("F1:", f1_score(y_test, y_pred, zero_division=0))
print(confusion_matrix(y_test, y_pred))
print(classification_report(y_test, y_pred, zero_division=0))
~~~

Confusion matrix cho biết số true positive, true negative, false positive và false negative. Với lớp hiếm, cần xem recall/precision của lớp dương và macro-F1 thay vì chỉ accuracy.

### 14.2. Đánh giá xác suất

~~~python
from sklearn.metrics import brier_score_loss, log_loss, roc_auc_score

y_proba = best_gnb.predict_proba(X_test_numeric)
class_order = best_gnb.named_steps["classifier"].classes_
positive_index = list(class_order).index(1)
p_positive = y_proba[:, positive_index]

print("Log loss:", log_loss(y_test, y_proba, labels=class_order))
print("Brier score:", brier_score_loss(y_test, p_positive))
print("ROC-AUC:", roc_auc_score(y_test, p_positive))
~~~

- **Log loss** phạt mạnh các dự đoán xác suất sai nhưng quá tự tin.
- **Brier score** đo sai số bình phương của xác suất.
- **ROC-AUC** đo khả năng xếp hạng mẫu dương cao hơn mẫu âm qua nhiều ngưỡng; không đo calibration.
- Khi lớp dương hiếm, nên xem thêm PR-AUC.

Chỉ số xác suất rất quan trọng nếu hệ thống dùng posterior để ưu tiên nguồn lực, ước lượng rủi ro hoặc ra quyết định theo chi phí.

### 14.3. Calibration

Nếu các mẫu được dự đoán khoảng 0,8 xác suất dương, trong nhóm đó tỷ lệ dương thực tế nên xấp xỉ 80% khi calibration tốt.

Có thể kiểm tra bằng calibration curve/reliability diagram, Brier score và log loss. Naive Bayes có thể tạo xác suất quá cực đoan khi giả định độc lập sai hoặc các đặc trưng tương quan. Nếu cần hiệu chỉnh, dùng dữ liệu validation riêng hoặc cross-validation để fit calibrator; không fit calibrator trên test.

## 15. So sánh Gaussian NB với baseline khác

Gaussian NB nên được đặt cạnh các baseline phù hợp trên cùng split:

| Mô hình | Giả định/chính sách | Điểm mạnh | Giới hạn |
|---|---|---|---|
| Majority-class baseline | Luôn dự đoán lớp phổ biến | Mốc đơn giản | Không học đặc trưng |
| Gaussian NB | Gaussian theo từng chiều và độc lập có điều kiện | Nhanh, ít tham số, có posterior | Nhạy với giả định phân phối và tương quan |
| Logistic Regression | Log-odds tuyến tính theo đặc trưng | Baseline xác suất, dễ regularize | Biên quyết định tuyến tính |
| LDA | Gaussian theo lớp với covariance chung | Mô hình hóa covariance giữa chiều | Giả định covariance chung |
| QDA | Gaussian theo lớp với covariance riêng | Biên quyết định linh hoạt hơn | Cần nhiều dữ liệu để ước lượng covariance |
| Decision Tree | Chia không gian bằng các điều kiện | Bắt quan hệ phi tuyến, tương tác | Dễ overfit nếu không kiểm soát |

Gaussian NB thường đáng thử khi cần baseline rất nhanh, dữ liệu có các chiều số và số mẫu chưa đủ lớn để ước lượng covariance đầy đủ. Nếu đặc trưng tương quan mạnh hoặc phân phối lệch phức tạp, Logistic Regression, LDA/QDA hoặc cây có thể phù hợp hơn.

## 16. Khi nào Gaussian NB không phù hợp?

Hãy cân nhắc mô hình khác hoặc thiết kế lại đặc trưng khi:

- Phần lớn đầu vào là biến phân loại, mã ID hoặc vector sparse nhị phân.
- Phân phối theo lớp có nhiều đỉnh hoặc lệch mạnh mà biến đổi hợp lý không khắc phục.
- Có nhiều outlier làm mean/variance thiếu ổn định.
- Các đặc trưng phụ thuộc mạnh và posterior quá tự tin.
- Cần mô hình hóa tương tác hoặc ranh giới quyết định phức tạp.
- Calibration kém trong khi xác suất là đầu ra trọng yếu.
- Số mẫu của một lớp quá ít để ước lượng phân phối ổn định.

Không nên loại Gaussian NB chỉ vì giả định không hoàn hảo. Hãy so sánh metric và độ ổn định trên dữ liệu ngoài train; mô hình đơn giản có thể vẫn là baseline hữu ích.

## 17. Các lỗi thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
Dùng mã danh mục như biến liên tục | Mật độ Gaussian không phản ánh danh mục | Chọn biến thể NB phù hợp hoặc likelihood hỗn hợp |
Giả định các đặc trưng độc lập tuyệt đối | Posterior có thể quá tự tin | Kiểm tra tương quan, calibration và so sánh mô hình |
Không xử lý variance bằng 0 | Likelihood không ổn định | Dùng smoothing và loại cột hằng |
Đặt var_smoothing quá lớn | Các phân phối bị làm rộng, giảm phân biệt | Tune trên validation |
Bỏ qua outlier | Mean/variance bị kéo lệch | Kiểm tra nguồn, biến đổi hoặc xử lý có căn cứ |
Fit imputer/scaler trước khi chia tập | Leakage | Dùng Pipeline trong cross-validation |
Đánh giá chỉ bằng accuracy | Che giấu lỗi ở lớp hiếm | Báo balanced accuracy, precision, recall, F1 và PR-AUC |
Xem predict_proba là xác suất đã chuẩn hóa tốt | Quyết định rủi ro sai | Kiểm tra calibration, log loss, Brier |
Đặt prior tùy ý | Thay đổi quyết định không có căn cứ | Dùng tỷ lệ triển khai hoặc prior có cơ sở |
Chọn threshold trên test | Overfit tập đánh giá cuối | Chọn trên validation |
Đưa đặc trưng sau cutoff vào train | Kết quả lạc quan giả | Point-in-time feature và kiểm tra leakage |

## 18. Bài tập thực hành

### Bài tập 1 — Ước lượng tham số Gaussian NB

Cho dữ liệu huấn luyện một đặc trưng liên tục \(x\):

| Lớp | Các giá trị x |
|---|---|
| A | 2, 4, 6 |
| B | 0, 1, 2 |

1. Tính prior của hai lớp.
2. Tính mean và phương sai maximum likelihood của mỗi lớp.
3. Với \(x=3\), lớp nào có mean gần hơn?
4. Giải thích vì sao chỉ so mean chưa đủ để tính posterior.

### Bài tập 2 — Giải thích giả định độc lập

Một mô hình dùng `study_minutes_7d` và `active_days_7d`. Hai đặc trưng tương quan mạnh trong cả hai lớp.

1. Gaussian NB giả định điều gì về hai đặc trưng khi đã biết lớp?
2. Vì sao posterior có thể quá tự tin?
3. Đề xuất hai cách kiểm tra hoặc xử lý.

### Bài tập 3 — Variance smoothing

Trong lớp A, đặc trưng `device_sessions` có cùng giá trị ở mọi mẫu. Trong lớp B, đặc trưng này biến thiên.

1. Điều gì xảy ra với phương sai ước lượng trong lớp A?
2. Vì sao variance smoothing cần thiết?
3. Nếu cột này hằng trên toàn bộ train, nên làm gì?

### Bài tập 4 — Chọn metric và threshold

Một mô hình phát hiện học viên có nguy cơ ngừng hoạt động. Lớp dương chiếm 4%. Bỏ sót học viên nguy cơ cao gây chi phí lớn; gửi nhắc nhở nhầm gây chi phí nhỏ hơn.

1. Vì sao accuracy không đủ?
2. Nên theo dõi những metric nào?
3. Ngưỡng quyết định nên được chọn ở đâu và dựa trên yếu tố nào?
4. Cần kiểm tra gì trước khi tin predict_proba?

### Bài tập 5 — Chọn mô hình cho dữ liệu hỗn hợp

Một bộ dữ liệu gồm 5 đặc trưng liên tục, 3 biến phân loại và một trường ID.

1. Phần nào phù hợp với Gaussian NB?
2. Vì sao không nên đưa ID và mã danh mục thẳng vào Gaussian NB?
3. Đề xuất biến thể Naive Bayes hoặc mô hình baseline để so sánh.

## 19. Gợi ý tự đối chiếu

### Đáp án Bài tập 1

Mỗi lớp có 3/6 mẫu nên prior đều bằng 0,5.

Với lớp A:

\[
\mu_A=(2+4+6)/3=4,\qquad
\sigma_A^2=((2-4)^2+(4-4)^2+(6-4)^2)/3=8/3.
\]

Với lớp B:

\[
\mu_B=(0+1+2)/3=1,\qquad
\sigma_B^2=((0-1)^2+(1-1)^2+(2-1)^2)/3=2/3.
\]

Với \(x=3\), khoảng cách tới hai mean đều là 1. Tuy nhiên, likelihood còn phụ thuộc phương sai và hệ số chuẩn hóa \(1/\sqrt{2\pi\sigma^2}\); vì vậy không thể chọn lớp chỉ bằng mean gần nhất.

### Đáp án Bài tập 2

Gaussian NB giả định:

\[
P(x_1,x_2\mid y=c)
=P(x_1\mid y=c)P(x_2\mid y=c).
\]

Nếu hai biến tương quan, mô hình có thể tính cùng tín hiệu hai lần và tạo posterior cực đoan. Có thể kiểm tra tương quan trong từng lớp, calibration curve, log loss/Brier; thử bỏ một biến trùng thông tin hoặc so sánh Logistic Regression/LDA.

### Đáp án Bài tập 3

Phương sai lớp A bằng 0, khiến Gaussian density không xác định nếu dùng trực tiếp. Variance smoothing cộng một lượng nhỏ vào phương sai để tính ổn định. Nếu cột hằng trên toàn bộ train, cột đó không mang thông tin phân biệt và nên loại sau khi xác minh.

### Đáp án Bài tập 4

Với lớp dương chỉ 4%, mô hình luôn dự đoán âm vẫn đạt accuracy 96% nhưng không phát hiện được trường hợp cần hỗ trợ. Theo dõi recall, precision, F1/macro-F1, PR-AUC, confusion matrix và metric xác suất như log loss/Brier nếu dùng score. Chọn threshold trên validation theo chi phí false negative/false positive và năng lực xử lý. Kiểm tra calibration trên dữ liệu độc lập, đại diện và theo thời gian.

### Đáp án Bài tập 5

Năm biến liên tục có thể là đầu vào Gaussian NB nếu phân phối theo lớp đủ phù hợp. ID là định danh, không phải đại lượng liên tục; mã danh mục không có khoảng cách số có ý nghĩa. Có thể thử CategoricalNB cho phần danh mục trong một thiết kế riêng, MultinomialNB/BernoulliNB nếu dữ liệu phù hợp, hoặc Logistic Regression với preprocessing đúng kiểu để làm baseline hỗn hợp.

## 20. Checklist trước khi sử dụng Gaussian NB

- [ ] Xác định rõ nhãn, cutoff và cửa sổ dự đoán.
- [ ] Chỉ dùng đặc trưng liên tục có sẵn tại thời điểm dự đoán.
- [ ] Kiểm tra phân phối của từng đặc trưng trong từng lớp.
- [ ] Ước lượng prior, mean và variance chỉ từ train.
- [ ] Kiểm tra cột hằng, phương sai gần 0 và outlier.
- [ ] Chọn var_smoothing bằng validation.
- [ ] Fit imputer/scaler trong pipeline của từng fold.
- [ ] Kiểm tra tương quan và giả định độc lập có điều kiện.
- [ ] Đánh giá confusion matrix, recall/precision, macro-F1 và PR-AUC khi lệch lớp.
- [ ] Nếu dùng xác suất, kiểm tra log loss, Brier score và calibration.
- [ ] Chọn threshold theo chi phí quyết định trên validation.
- [ ] So sánh với ít nhất một baseline phù hợp khác.
- [ ] Đánh giá trên test giữ lại và theo dõi drift sau triển khai.

**Gaussian Naive Bayes ước lượng prior của lớp và phân phối Gaussian riêng cho từng đặc trưng trong từng lớp, rồi kết hợp likelihood bằng giả định độc lập có điều kiện.** Mô hình nhanh, dễ triển khai và hữu ích làm baseline cho đặc trưng liên tục. Tuy nhiên, chất lượng phụ thuộc vào phân phối theo lớp, phương sai, mức độ tương quan và tính đại diện của dữ liệu. Hãy đánh giá cả nhãn dự đoán lẫn chất lượng posterior, đặc biệt khi xác suất được dùng để ra quyết định.
