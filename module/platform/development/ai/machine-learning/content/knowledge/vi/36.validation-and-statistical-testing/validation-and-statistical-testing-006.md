# Bootstrap để ước lượng khoảng tin cậy của metric

## Mục tiêu học tập

Khi đánh giá mô hình trên một tập test hữu hạn, metric quan sát được chỉ là một ước lượng từ mẫu. Nếu lấy một tập test khác từ cùng quần thể, precision, recall, F1, AUC hoặc MAE có thể thay đổi. Bootstrap là phương pháp lấy mẫu lại có hoàn lại từ dữ liệu quan sát để mô phỏng biến động đó và ước lượng sai số chuẩn, độ chệch hoặc khoảng tin cậy của metric.

Sau bài học, bạn có thể:

1. Giải thích vì sao metric trên tập test hữu hạn có độ bất định.
2. Thực hiện bootstrap bằng cách lấy mẫu lại các đơn vị quan sát có hoàn lại.
3. Ước lượng bootstrap standard error, bias và confidence interval.
4. Phân biệt percentile, basic, normal-approximation và BCa interval.
5. Chọn ordinary, stratified, paired, cluster hoặc block bootstrap theo cấu trúc dữ liệu.
6. So sánh hai mô hình bằng paired bootstrap trên cùng các mẫu đánh giá.
7. Phân biệt bất định do tập đánh giá hữu hạn với bất định do quá trình huấn luyện.
8. Nhận biết các giới hạn khi mẫu nhỏ, lớp hiếm, metric rời rạc hoặc dữ liệu phụ thuộc.
9. Viết code Python để tạo khoảng tin cậy cho metric và chênh lệch metric.
10. Báo cáo khoảng tin cậy đúng phạm vi, không diễn giải quá mức kết quả bootstrap.

Bài thuộc chương **Kiểm định và chia tập** trong module **AI_MACHINE_LEARNING**. Chia tập dữ liệu và đánh giá thống kê giúp kiểm tra khả năng khái quát hóa của mô hình. Bootstrap bổ sung thông tin về mức độ bất định của metric, giúp tránh coi một con số đo trên một tập test hữu hạn là chính xác tuyệt đối.

## 1. Vì sao cần khoảng tin cậy cho metric?

Giả sử mô hình phân loại đạt F1 = 0,84 trên tập test gồm 200 mẫu. Nếu lấy một mẫu test khác từ cùng quần thể, kết quả có thể là 0,81 hoặc 0,87 do thành phần mẫu thay đổi.

Metric quan sát được là:

\[
\hat\theta = T(D_{\text{test}}),
\]

trong đó T là hàm tính metric và \(D_{\text{test}}\) là tập đánh giá quan sát được.

Ta muốn biết metric có thể biến động thế nào khi tập đánh giá được lấy lại từ quần thể mục tiêu. Khoảng tin cậy (confidence interval, CI) biểu diễn một khoảng giá trị hợp lý cho metric quần thể theo một phương pháp ước lượng và các giả định nhất định.

Ví dụ cách báo cáo:

- F1 macro = 0,84.
- Khoảng tin cậy bootstrap 95% = [0,79; 0,88].

Khoảng này cho biết ước lượng còn bất định đáng kể do tập test hữu hạn. Nó không có nghĩa 95% mẫu test riêng lẻ sẽ có F1 nằm trong khoảng đó.

### 1.1. Metric là một đại lượng ước lượng

Các metric như accuracy, precision, recall, F1, ROC-AUC, MAE và RMSE đều được tính từ dữ liệu quan sát. Chúng có thể thay đổi khi:

- Mẫu test có thành phần khác nhau.
- Một lớp hiếm có nhiều hoặc ít mẫu hơn.
- Có một số quan sát ngoại lệ.
- Phân phối nhóm, bệnh nhân, thiết bị hoặc thời gian thay đổi.
- Mô hình được huấn luyện lại trên một mẫu train khác.

Bootstrap giúp định lượng một phần hoặc nhiều phần biến động này, tùy đơn vị được lấy mẫu và quy trình được lặp lại.

### 1.2. Hai nguồn bất định cần phân biệt

**Bất định do tập đánh giá:** giữ nguyên mô hình đã huấn luyện, lấy mẫu lại các đơn vị trong tập test và tính lại metric. Khoảng tin cậy phản ánh độ nhạy của metric với thành phần tập đánh giá.

**Bất định do quá trình huấn luyện:** lấy mẫu lại dữ liệu train, huấn luyện lại toàn bộ pipeline rồi đánh giá các mô hình thu được. Cách này phản ánh thêm sự biến động do dữ liệu train và thuật toán huấn luyện.

Hai mục tiêu này khác nhau. Bootstrap các dự đoán test đã cố định không đo được đầy đủ biến động do huấn luyện lại mô hình.

## 2. Nguyên lý Bootstrap

Bootstrap được xây dựng từ ý tưởng xem phân phối thực nghiệm của dữ liệu quan sát như một xấp xỉ cho phân phối quần thể.

Giả sử tập test có n đơn vị độc lập:

\[
D=\{z_1,z_2,\ldots,z_n\}.
\]

Một bootstrap replicate được tạo bằng cách chọn ngẫu nhiên n đơn vị từ D **có hoàn lại**. Một đơn vị có thể xuất hiện nhiều lần, còn một số đơn vị khác có thể không được chọn trong replicate đó.

Gọi tập lấy mẫu lần thứ b là \(D_b^\star\). Tính metric:

\[
\hat\theta_b^\star=T(D_b^\star).
\]

Lặp lại B lần để có:

\[
\hat\theta_1^\star,\hat\theta_2^\star,\ldots,
\hat\theta_B^\star.
\]

Phân phối các giá trị bootstrap xấp xỉ phân phối lấy mẫu của estimator trong điều kiện dữ liệu quan sát đã cho.

### 2.1. Vì sao phải lấy mẫu có hoàn lại?

Nếu lấy mẫu không hoàn lại từ đúng tập D có kích thước n, mỗi replicate chỉ là một hoán vị của dữ liệu ban đầu. Metric sẽ không thay đổi nếu thứ tự không ảnh hưởng phép tính.

Lấy mẫu có hoàn lại tạo ra các tập con có thành phần khác nhau, nhờ đó mô phỏng biến động do lấy mẫu.

### 2.2. Quy trình tổng quát

1. Chốt tập đánh giá độc lập và mô hình cần đánh giá.
2. Tính metric ban đầu \(\hat\theta\) trên toàn bộ tập đánh giá.
3. Chọn đơn vị lấy mẫu đúng với thiết kế dữ liệu.
4. Tạo một bootstrap sample bằng lấy mẫu có hoàn lại.
5. Tính lại metric trên bootstrap sample.
6. Lặp lại B lần.
7. Dùng phân phối bootstrap để ước lượng standard error, bias và confidence interval.
8. Báo cáo metric ban đầu, khoảng tin cậy, số replicate, phương pháp bootstrap và giả định.

### 2.3. Minh họa lấy mẫu

Giả sử tập đánh giá có 5 đơn vị:

\[
D=[z_1,z_2,z_3,z_4,z_5].
\]

Một replicate có thể là:

\[
D_1^\star=[z_2,z_2,z_4,z_5,z_1].
\]

Một replicate khác:

\[
D_2^\star=[z_3,z_5,z_5,z_5,z_4].
\]

Mỗi replicate vẫn có 5 phần tử nhưng không nhất thiết chứa đủ 5 đơn vị khác nhau. Metric được tính lại trên mỗi replicate.

## 3. Bootstrap standard error và bias

### 3.1. Bootstrap estimate

Trung bình các metric bootstrap:

\[
\bar\theta^\star=
\frac{1}{B}\sum_{b=1}^{B}\hat\theta_b^\star.
\]

Đây là trung bình của phân phối bootstrap.

### 3.2. Bootstrap standard error

Độ lệch chuẩn mẫu của các replicate:

\[
\widehat{SE}_{boot}=
\sqrt{
\frac{1}{B-1}
\sum_{b=1}^{B}
(\hat\theta_b^\star-\bar\theta^\star)^2
}.
\]

Standard error ước lượng mức biến động của estimator do lấy mẫu. SE nhỏ cho thấy metric ít biến động giữa các bootstrap replicate trong thiết kế đã chọn; SE nhỏ không bảo đảm metric không bị bias hoặc tập test đại diện tốt cho quần thể.

### 3.3. Bootstrap bias estimate

Một ước lượng đơn giản cho bias:

\[
\widehat{\operatorname{Bias}}_{boot}
=\bar\theta^\star-\hat\theta.
\]

Nếu giá trị này dương, trung bình bootstrap lớn hơn metric trên dữ liệu ban đầu; nếu âm, trung bình bootstrap nhỏ hơn. Đây là ước lượng bias dựa trên bootstrap distribution, không phải phép hiệu chỉnh luôn cần áp dụng.

### 3.4. Ví dụ minh họa

Giả sử metric gốc là 0,82. Sau B replicate, trung bình bootstrap là 0,815 và standard error là 0,025.

\[
\widehat{\operatorname{Bias}}_{boot}
=0,815-0,82=-0,005.
\]

Kết quả cho thấy phân phối bootstrap có trung bình thấp hơn metric gốc khoảng 0,005; mức biến động điển hình theo bootstrap SE là khoảng 0,025. Khoảng tin cậy cần được xây dựng từ toàn bộ phân phối bootstrap, không chỉ từ hai con số này.

## 4. Các cách xây dựng khoảng tin cậy

Gọi \(\hat\theta\) là metric trên dữ liệu gốc và \(q_\alpha\) là phân vị \(\alpha\) của các giá trị bootstrap.

### 4.1. Percentile interval

Với mức tin cậy \(1-\alpha\):

\[
\boxed{
CI_{\text{percentile}}=
[q_{\alpha/2},q_{1-\alpha/2}].
}
\]

Ví dụ CI 95% lấy phân vị 2,5% và 97,5% của bootstrap distribution.

Ưu điểm:

- Dễ hiểu và dễ tính.
- Không cần giả định metric có phân phối chuẩn.
- Giữ được giới hạn tự nhiên nếu metric bootstrap luôn nằm trong [0,1], như F1 hoặc accuracy.

Hạn chế:

- Có thể hoạt động kém khi estimator có bias lớn, phân phối lệch mạnh hoặc mẫu nhỏ.
- Chất lượng phụ thuộc vào cách lấy mẫu và tính ổn định của bootstrap distribution.

### 4.2. Basic bootstrap interval

Basic interval phản chiếu các sai lệch bootstrap quanh metric gốc:

\[
\boxed{
CI_{\text{basic}}=
[2\hat\theta-q_{1-\alpha/2},
2\hat\theta-q_{\alpha/2}].
}
\]

Basic interval có thể vượt ra ngoài miền giá trị hợp lệ của metric. Ví dụ khoảng của F1 có thể có cận dưới âm hoặc cận trên lớn hơn 1; đó là dấu hiệu cần cân nhắc phương pháp CI và độ ổn định của mẫu.

### 4.3. Normal-approximation interval

Nếu phân phối lấy mẫu của estimator gần chuẩn:

\[
CI_{\text{normal}}=
[\hat\theta-z_{1-\alpha/2}\widehat{SE}_{boot},
\hat\theta+z_{1-\alpha/2}\widehat{SE}_{boot}].
\]

Với CI 95%, hệ số z thường xấp xỉ 1,96.

Cách này đơn giản nhưng có thể không phù hợp với metric bị chặn trong [0,1], phân phối lệch, mẫu nhỏ hoặc metric có nhiều giá trị rời rạc.

### 4.4. Bias-Corrected and Accelerated (BCa)

BCa điều chỉnh phân vị bootstrap theo:

- Bias correction: điều chỉnh vị trí phân phối bootstrap so với estimator gốc.
- Acceleration: hiệu chỉnh độ lệch và mức bất đối xứng của phân phối lấy mẫu; thường được ước lượng từ các giá trị jackknife/influence của từng đơn vị.

BCa thường hữu ích khi bootstrap distribution lệch hoặc estimator có bias, nhưng việc tính acceleration thường cần jackknife và có thể không ổn định khi mẫu nhỏ, metric rời rạc hoặc replicate không xác định.

### 4.5. Chọn phương pháp nào?

| Phương pháp | Cách xây dựng | Khi cân nhắc |
| --- | --- | --- |
| Percentile | Lấy hai phân vị bootstrap | Baseline dễ diễn giải, metric có phân phối tương đối ổn định |
| Basic | Phản chiếu phân vị quanh metric gốc | Muốn hiệu chỉnh theo estimator gốc; kiểm tra cận ngoài miền |
| Normal | Metric gốc ± z × bootstrap SE | Phân phối estimator gần chuẩn và mẫu đủ lớn |
| BCa | Phân vị đã hiệu chỉnh bias và acceleration | Cần xử lý lệch/bias, đủ dữ liệu và replicate ổn định |

Không có phương pháp nào luôn tốt nhất. Nên chọn trước phương pháp chính, kiểm tra độ nhạy với một phương pháp khác nếu quyết định quan trọng và báo rõ phương pháp được dùng.

## 5. Số lượng bootstrap replicate

Số replicate B quyết định độ chính xác Monte Carlo của việc xấp xỉ bootstrap distribution.

- B = 200 hoặc 500: phù hợp thử code, kiểm tra nhanh.
- B = 1.000 hoặc 2.000: thường là mức khởi đầu thực tế cho phân tích thông thường.
- B = 5.000 hoặc 10.000 trở lên: có thể cần khi quan tâm đuôi phân phối hoặc CI ổn định hơn.

Đây là mức tham khảo, không phải quy tắc cứng. Tăng B làm giảm sai số Monte Carlo của phân vị bootstrap nhưng không sửa được mẫu test nhỏ, dữ liệu không đại diện hoặc thiết kế resampling sai.

### 5.1. Độ ổn định của cận CI

Có thể chạy bootstrap với nhiều seed hoặc tăng dần B, rồi quan sát cận dưới và cận trên thay đổi ra sao. Nếu cận CI thay đổi đáng kể, cần tăng B hoặc xem xét phân phối bootstrap không ổn định.

### 5.2. Tính toán và tái lập

Nên:

- Đặt random seed để tái lập.
- Ghi số replicate và thuật toán sinh mẫu.
- Lưu metric của từng replicate nếu cần phân tích.
- Dùng vector hóa hoặc tính song song khi metric tốn chi phí.
- Không chọn seed chỉ vì tạo ra khoảng tin cậy hẹp hoặc kết quả đẹp.

## 6. Ordinary và stratified bootstrap

### 6.1. Ordinary bootstrap

Ordinary bootstrap lấy n mẫu có hoàn lại từ toàn bộ tập đánh giá:

\[
I_b^\star\sim
\operatorname{SampleWithReplacement}
(\{1,\ldots,n\},n).
\]

Nó mô phỏng việc lấy một mẫu mới từ phân phối thực nghiệm chung. Tỷ lệ lớp có thể thay đổi giữa các replicate.

### 6.2. Stratified bootstrap

Với dữ liệu phân loại mất cân bằng, ordinary bootstrap có thể tạo replicate thiếu một lớp hiếm, khiến recall hoặc AUC không xác định hoặc rất bất ổn.

Stratified bootstrap chia mẫu theo lớp thực tế, sau đó lấy mẫu có hoàn lại trong từng lớp với số lượng giữ nguyên như ban đầu:

1. Tách chỉ số mẫu theo nhãn thực tế.
2. Trong mỗi lớp k, lấy lại \(n_k\) chỉ số có hoàn lại từ chính lớp đó.
3. Ghép các chỉ số lấy được thành một bootstrap replicate.

Ưu điểm:

- Mỗi replicate giữ số mẫu của từng lớp.
- Metric theo lớp ít gặp tình trạng thiếu lớp hoàn toàn.
- Hữu ích khi muốn đánh giá metric có điều kiện trên cơ cấu lớp quan sát được.

Hạn chế:

- Không mô phỏng biến động của tỷ lệ lớp giữa các mẫu mới.
- Khoảng tin cậy phản ánh điều kiện trên số lượng mỗi lớp đã quan sát.
- Không tạo thêm thông tin về lớp có rất ít mẫu.

Nếu mục tiêu là đánh giá hiệu năng theo cơ cấu lớp cố định, stratified bootstrap có thể phù hợp. Nếu prevalence của lớp trong quần thể cũng là một nguồn bất định cần phản ánh, ordinary bootstrap hoặc một thiết kế có mô hình prevalence có thể phù hợp hơn. Cần nêu rõ estimand (đại lượng mục tiêu) khi báo cáo.

### 6.3. Lớp hiếm có rất ít mẫu

Nếu lớp chỉ có 3 mẫu, stratified bootstrap vẫn chỉ lấy lại từ 3 mẫu đó; một mẫu có thể xuất hiện nhiều lần. CI có thể phản ánh bất định lớn và không đại diện tốt cho các biến thể lớp hiếm chưa từng xuất hiện trong test.

Không có kỹ thuật resampling nào thay thế được việc thu thập thêm dữ liệu độc lập cho lớp hiếm. Khi số lượng quá nhỏ, hãy báo support và giới hạn diễn giải.

## 7. Paired bootstrap để so sánh hai mô hình

Giả sử mô hình A và B được đánh giá trên cùng n mẫu. Ta muốn ước lượng chênh lệch metric:

\[
\Delta=\theta_A-\theta_B.
\]

### 7.1. Vì sao phải paired?

Nếu hai mô hình được đánh giá trên cùng đối tượng, kết quả của chúng có tương quan vì cùng chịu độ khó của từng mẫu. Paired bootstrap lấy cùng một tập chỉ số bootstrap cho cả hai mô hình:

1. Lấy mẫu có hoàn lại các chỉ số test.
2. Tính metric A trên các mẫu được chọn.
3. Tính metric B trên đúng các mẫu đó.
4. Lưu hiệu \(\Delta_b^\star=\theta_{A,b}^\star-\theta_{B,b}^\star\).
5. Lặp lại và xây dựng CI từ phân phối các hiệu.

Không nên bootstrap A và B độc lập nếu hai mô hình dùng cùng tập test; làm vậy sẽ bỏ qua cấu trúc ghép cặp và thường làm sai độ bất định của hiệu.

### 7.2. Diễn giải CI của chênh lệch

Ví dụ:

\[
\widehat\Delta=0,025,\qquad
CI_{95\%}=[0,004;0,046].
\]

Khoảng hoàn toàn dương cho thấy dữ liệu bootstrap hỗ trợ A có metric cao hơn B theo thiết kế đánh giá này.

Nếu CI chứa 0, dữ liệu chưa cho thấy chênh lệch rõ ràng theo phương pháp và mức tin cậy đã chọn. Điều đó không chứng minh hai mô hình tương đương; muốn kết luận tương đương cần xác định biên tương đương thực tế và thiết kế kiểm định tương ứng.

### 7.3. So sánh metric nào?

Có thể dùng paired bootstrap cho:

- Accuracy hoặc error rate.
- Macro/micro/weighted F1.
- MAE hoặc RMSE.
- ROC-AUC hoặc PR-AUC.
- Metric theo chi phí nghiệp vụ.

Với metric dựa trên score như ROC-AUC, phải lấy cùng các chỉ số để resample cả nhãn thật và score của hai mô hình. Không chỉ resample nhãn hoặc score riêng rẽ.

## 8. Bootstrap cho dữ liệu phụ thuộc: cluster và block

Ordinary bootstrap giả định các đơn vị được lấy mẫu độc lập và có cùng cơ chế phân phối (hoặc ít nhất phù hợp với thiết kế i.i.d. đã giả định). Nếu dữ liệu có cấu trúc phụ thuộc, resample từng dòng riêng lẻ có thể làm khoảng tin cậy quá hẹp.

### 8.1. Cluster bootstrap

Dữ liệu có thể gồm nhiều quan sát trên cùng một đơn vị:

- Nhiều lần khám của một bệnh nhân.
- Nhiều sản phẩm từ cùng một cửa hàng.
- Nhiều giao dịch của cùng một khách hàng.
- Nhiều phép đo từ cùng một thiết bị.

Các dòng trong cùng cluster thường tương quan. Cluster bootstrap lấy mẫu các cluster có hoàn lại và giữ tất cả quan sát thuộc cluster được chọn.

Ví dụ, nếu có 50 bệnh nhân với nhiều lần khám, đơn vị lấy mẫu nên là bệnh nhân nếu mục tiêu suy luận là quần thể bệnh nhân. Không nên coi mỗi lần khám là độc lập nếu các lần khám của cùng bệnh nhân có tương quan.

Nếu cluster có kích thước khác nhau, cần xác định mục tiêu là trung bình theo cluster hay theo từng quan sát. Cách lấy mẫu và trọng số phải khớp estimand.

### 8.2. Block bootstrap cho chuỗi thời gian

Trong dữ liệu thời gian, các quan sát gần nhau thường phụ thuộc. Lấy mẫu từng timestamp độc lập sẽ phá cấu trúc tự tương quan.

Block bootstrap lấy các đoạn liên tiếp (block) thay vì từng dòng riêng:

1. Chọn độ dài block phù hợp với cấu trúc phụ thuộc.
2. Lấy ngẫu nhiên các block có hoàn lại.
3. Ghép các block để tạo chuỗi bootstrap.
4. Tính metric trên chuỗi được tạo.

Các biến thể gồm moving block bootstrap, circular block bootstrap và stationary bootstrap. Kết quả phụ thuộc vào độ dài block; block quá ngắn không giữ được phụ thuộc, block quá dài làm giảm số block độc lập hữu hiệu.

Với dữ liệu không dừng mạnh hoặc có xu hướng/cấu trúc mùa vụ, cần chọn thiết kế resampling và mục tiêu suy luận cẩn thận. Trong nhiều bài toán dự báo, rolling-origin validation hoặc backtesting vẫn là phương pháp đánh giá chính; bootstrap không thay thế việc giữ thứ tự thời gian.

### 8.3. Chọn đơn vị bootstrap

| Cấu trúc dữ liệu | Đơn vị resampling thường cân nhắc |
| --- | --- |
| Các mẫu độc lập | Từng mẫu |
| Phân loại mất cân bằng, muốn giữ support từng lớp | Từng mẫu trong mỗi lớp |
| Nhiều quan sát trên một bệnh nhân/khách hàng/thiết bị | Cluster |
| Chuỗi thời gian có tự tương quan | Block liên tiếp |
| Nhiều tầng như bệnh viện và bệnh nhân | Cluster theo tầng phù hợp với thiết kế lấy mẫu |

Nguyên tắc: resample ở cấp đơn vị độc lập của quá trình lấy mẫu, không nhất thiết là cấp dòng trong bảng dữ liệu.

## 9. Khoảng tin cậy cho mô hình cố định và cho toàn bộ quy trình học

### 9.1. Mô hình cố định

Quy trình phổ biến:

1. Huấn luyện mô hình trên train.
2. Chốt mô hình và mọi preprocessing.
3. Dự đoán trên test độc lập.
4. Bootstrap các cặp (y_true, prediction) hoặc (y_true, score) trên test.

CI này phản ánh bất định do tập test hữu hạn, có điều kiện trên mô hình đã huấn luyện và quy trình dự đoán đã chốt.

### 9.2. Bao gồm biến động do huấn luyện

Nếu muốn đánh giá sự biến động khi thu thập một tập train mới:

1. Lấy bootstrap sample từ train ở cấp đơn vị độc lập.
2. Huấn luyện lại toàn bộ pipeline, gồm preprocessing, feature selection và tuning nếu chúng là một phần của quy trình triển khai.
3. Đánh giá mô hình mới trên test độc lập đã giữ riêng.
4. Lặp lại cho nhiều bootstrap train sample.
5. Phân tích phân phối metric giữa các mô hình được huấn luyện lại.

Nếu muốn ước lượng cả bất định của tập train và tập test, có thể cần resample độc lập cả hai tập theo thiết kế phù hợp. Khi đó phải tránh để một mẫu test lọt vào quá trình huấn luyện hoặc tuning của replicate tương ứng.

Đây là quy trình tốn tài nguyên hơn. Cần nêu rõ CI đang phản ánh biến động nào: test sampling, training sampling hay cả hai.

### 9.3. Bootstrap không tự sửa leakage

Nếu test đã được dùng để chọn feature, chọn threshold, tuning hyperparameter hoặc quyết định mô hình, bootstrap trên test không khôi phục tính độc lập của test. Cần có tập đánh giá mới hoặc thiết kế nested validation phù hợp.

## 10. Thực hành Python: bootstrap CI cho một metric

Ví dụ dưới đây tạo percentile CI cho một hàm metric bất kỳ. Hàm có thể nhận nhãn dự đoán hoặc score dự đoán, miễn là metric_fn hiểu đúng kiểu dữ liệu truyền vào.

### 10.1. Hàm tạo bootstrap indices

```python
import numpy as np


def draw_bootstrap_indices(y_true, rng, stratified=False):
    n = len(y_true)
    if n == 0:
        raise ValueError("Tập đánh giá không được rỗng.")

    if not stratified:
        return rng.integers(0, n, size=n)
    if np.asarray(y_true).ndim != 1:
        raise ValueError(
            "Stratified bootstrap trong ví dụ này yêu cầu nhãn 1 chiều."
        )

    classes = np.unique(y_true)
    sampled_groups = []
    for label in classes:
        group = np.flatnonzero(y_true == label)
        sampled_groups.append(
            rng.choice(group, size=len(group), replace=True)
        )

    return np.concatenate(sampled_groups)


def bootstrap_metric_ci(
    y_true,
    prediction_input,
    metric_fn,
    n_boot=2000,
    confidence=0.95,
    stratified=False,
    random_state=42,
):
    y_true = np.asarray(y_true)
    prediction_input = np.asarray(prediction_input)

    if len(y_true) != len(prediction_input):
        raise ValueError("y_true và prediction_input phải cùng số mẫu.")
    if len(y_true) == 0:
        raise ValueError("Tập đánh giá không được rỗng.")
    if n_boot < 2:
        raise ValueError("n_boot phải ít nhất bằng 2.")
    if not 0 < confidence < 1:
        raise ValueError("confidence phải nằm trong (0, 1).")

    rng = np.random.default_rng(random_state)
    point_estimate = metric_fn(y_true, prediction_input)
    if not np.isfinite(point_estimate):
        raise ValueError("Metric gốc không xác định.")
    bootstrap_scores = []

    for _ in range(n_boot):
        indices = draw_bootstrap_indices(
            y_true,
            rng,
            stratified=stratified,
        )
        score = metric_fn(
            y_true[indices],
            prediction_input[indices],
        )
        if not np.isfinite(score):
            raise ValueError(
                "Metric không xác định ở bootstrap replicate; "
                "hãy kiểm tra lớp thiếu hoặc chính sách metric."
            )
        bootstrap_scores.append(float(score))

    bootstrap_scores = np.asarray(bootstrap_scores)
    alpha = 1.0 - confidence
    lower, upper = np.quantile(
        bootstrap_scores,
        [alpha / 2, 1 - alpha / 2],
    )

    return {
        "estimate": float(point_estimate),
        "bootstrap_mean": float(bootstrap_scores.mean()),
        "bootstrap_bias": float(bootstrap_scores.mean() - point_estimate),
        "bootstrap_se": float(bootstrap_scores.std(ddof=1)),
        "ci_lower": float(lower),
        "ci_upper": float(upper),
        "confidence": confidence,
        "n_boot": n_boot,
        "method": "percentile",
        "stratified": stratified,
    }
```

Hàm stratified giữ nguyên số mẫu mỗi lớp trong từng replicate. Dùng ordinary bootstrap khi muốn mô phỏng lại cả tỷ lệ lớp; dùng stratified khi mục tiêu là điều kiện trên số lượng từng lớp đã quan sát. Cần quyết định theo mục tiêu suy luận, không chọn chỉ vì CI hẹp hơn.

### 10.2. Áp dụng cho macro F1

```python
from sklearn.metrics import f1_score


def macro_f1(y_true, y_pred):
    return f1_score(
        y_true,
        y_pred,
        average="macro",
        zero_division=0,
    )


result = bootstrap_metric_ci(
    y_true=y_test,
    prediction_input=y_pred,
    metric_fn=macro_f1,
    n_boot=3000,
    confidence=0.95,
    stratified=True,
    random_state=42,
)

print(f"Macro F1: {result['estimate']:.3f}")
print(
    f"95% bootstrap CI: "
    f"[{result['ci_lower']:.3f}, {result['ci_upper']:.3f}]"
)
print(f"Bootstrap SE: {result['bootstrap_se']:.3f}")
print(f"Bootstrap bias: {result['bootstrap_bias']:.3f}")
```

Trong ví dụ, y_test và y_pred là nhãn thật và dự đoán của mô hình đã chốt trên tập test. CI là percentile interval có điều kiện trên mô hình cố định và stratified resampling theo nhãn thật. zero_division=0 là quy ước khi metric gặp mẫu số bằng 0; nếu lớp có quá ít mẫu, vẫn cần báo support và giới hạn diễn giải.

Đối với ROC-AUC nhị phân, có thể truyền score xác suất lớp dương làm prediction_input và dùng hàm metric gọi roc_auc_score. Khi đó phải resample cùng chỉ số cho y_true và score. Với AUC đa lớp, score matrix và thứ tự classes phải nhất quán; mỗi bootstrap replicate phải giữ đủ lớp hoặc xử lý replicate không hợp lệ theo thiết kế đã nêu.

## 11. Paired bootstrap CI cho chênh lệch hai mô hình

Hàm sau lấy cùng một tập chỉ số cho hai mô hình trong mỗi replicate:

```python
def paired_bootstrap_difference_ci(
    y_true,
    prediction_a,
    prediction_b,
    metric_fn,
    n_boot=2000,
    confidence=0.95,
    stratified=False,
    random_state=42,
):
    y_true = np.asarray(y_true)
    prediction_a = np.asarray(prediction_a)
    prediction_b = np.asarray(prediction_b)

    if not (
        len(y_true) == len(prediction_a) == len(prediction_b)
    ):
        raise ValueError("Ba đầu vào phải có cùng số mẫu.")
    if len(y_true) == 0:
        raise ValueError("Tập đánh giá không được rỗng.")
    if n_boot < 2:
        raise ValueError("n_boot phải ít nhất bằng 2.")
    if not 0 < confidence < 1:
        raise ValueError("confidence phải nằm trong (0, 1).")

    point_difference = (
        metric_fn(y_true, prediction_a)
        - metric_fn(y_true, prediction_b)
    )
    if not np.isfinite(point_difference):
        raise ValueError("Chênh lệch metric gốc không xác định.")

    rng = np.random.default_rng(random_state)
    differences = []

    for _ in range(n_boot):
        indices = draw_bootstrap_indices(
            y_true,
            rng,
            stratified=stratified,
        )
        score_a = metric_fn(
            y_true[indices],
            prediction_a[indices],
        )
        score_b = metric_fn(
            y_true[indices],
            prediction_b[indices],
        )
        difference = score_a - score_b
        if not np.isfinite(difference):
            raise ValueError(
                "Metric không xác định ở bootstrap replicate; "
                "hãy kiểm tra lớp thiếu hoặc chính sách metric."
            )
        differences.append(float(difference))

    differences = np.asarray(differences)
    alpha = 1.0 - confidence
    lower, upper = np.quantile(
        differences,
        [alpha / 2, 1 - alpha / 2],
    )

    return {
        "difference": float(point_difference),
        "ci_lower": float(lower),
        "ci_upper": float(upper),
        "bootstrap_se": float(differences.std(ddof=1)),
        "confidence": confidence,
        "n_boot": n_boot,
        "method": "paired percentile",
    }


comparison = paired_bootstrap_difference_ci(
    y_true=y_test,
    prediction_a=predictions_model_a,
    prediction_b=predictions_model_b,
    metric_fn=macro_f1,
    n_boot=3000,
    confidence=0.95,
    stratified=True,
    random_state=42,
)

print("F1 difference A - B:", comparison["difference"])
print(
    "95% paired bootstrap CI:",
    comparison["ci_lower"],
    comparison["ci_upper"],
)
```

Nếu CI của hiệu nằm hoàn toàn trên 0, metric của A cao hơn B theo định nghĩa metric và tập đánh giá này. Nếu CI chứa 0, chưa có bằng chứng rõ ràng về khác biệt theo phương pháp này; không thể tự động kết luận hai mô hình tương đương.

Với metric dạng score, truyền score của A và B vào hai đối số prediction tương ứng. Cả hai score phải được resample cùng với y_true bằng cùng indices như trong hàm.

## 12. Diễn giải và báo cáo kết quả

Một báo cáo bootstrap tốt nên nêu:

1. Metric gốc trên toàn bộ tập đánh giá.
2. Khoảng tin cậy và mức tin cậy, ví dụ 95%.
3. Phương pháp CI: percentile, basic, normal hoặc BCa.
4. Số bootstrap replicate B và random seed.
5. Đơn vị resampling: mẫu, lớp, cluster hay block.
6. Ordinary hay stratified; nếu stratified, nêu biến phân tầng.
7. Mô hình được giữ cố định hay được huấn luyện lại trong từng replicate.
8. Cách xử lý metric không xác định và lớp zero-support.
9. Các giả định về độc lập, đại diện và phân phối dữ liệu.
10. Nếu so sánh mô hình, có dùng paired bootstrap trên cùng mẫu hay không.

Ví dụ:

> Macro F1 trên tập test độc lập là 0,842. Khoảng tin cậy percentile bootstrap 95% là [0,801; 0,879], 3.000 replicate, stratified theo nhãn thực tế. Mô hình và ngưỡng dự đoán được giữ cố định; khoảng tin cậy phản ánh biến động do thành phần tập test, không bao gồm biến động do huấn luyện lại.

## 13. Những giới hạn và lỗi thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Lấy mẫu không hoàn lại | Replicate chỉ là hoán vị, metric không thay đổi | Lấy mẫu có hoàn lại |
| Bootstrap từng dòng khi dữ liệu theo bệnh nhân/khách hàng | Phá vỡ phụ thuộc nội cụm, CI có thể quá hẹp | Cluster bootstrap |
| Bootstrap từng timestamp độc lập | Phá cấu trúc tự tương quan | Block bootstrap hoặc thiết kế thời gian phù hợp |
| Không phân tầng khi lớp rất hiếm | Replicate có thể thiếu lớp, metric không xác định | Cân nhắc stratified bootstrap và báo estimand |
| Dùng stratified nhưng diễn giải như prevalence cũng biến động | Bỏ qua bất định về tỷ lệ lớp | Nêu rõ CI có điều kiện trên support quan sát |
| Resample riêng dự đoán của từng mô hình | Mất ghép cặp khi so sánh | Dùng cùng indices cho y và cả hai mô hình |
| Bootstrap dự đoán test cố định nhưng tuyên bố bao gồm training variance | Đánh giá thiếu một nguồn bất định | Huấn luyện lại trong từng replicate nếu mục tiêu yêu cầu |
| Tăng B để xử lý test quá nhỏ | Không tạo thêm thông tin độc lập | Thu thập thêm mẫu và báo giới hạn |
| Chỉ báo CI mà không báo metric gốc | Khó diễn giải hiệu năng quan sát | Báo cả estimate và CI |
| Chọn phương pháp CI sau khi thử nhiều cách để lấy khoảng đẹp | Tăng nguy cơ chọn lọc kết quả | Xác định phương pháp chính trước |
| Xem CI chứa 0 là bằng chứng hai mô hình tương đương | Kết luận quá mức | Thiết kế kiểm định tương đương với biên thực tế |
| Bootstrap test đã dùng để tuning | CI không sửa được leakage/selection bias | Dùng test độc lập mới hoặc nested evaluation |
| Tin CI bootstrap khi metric rời rạc và mẫu nhỏ | Cận có thể không ổn định | Báo support, kiểm tra độ nhạy và thu thập thêm dữ liệu |

### 13.1. Bootstrap không phải phép kiểm định tự động

Khoảng tin cậy là công cụ định lượng bất định. Việc CI của hai mô hình chồng lấn hay không chồng lấn không phải lúc nào cũng tương đương với kiểm định trực tiếp chênh lệch của chúng.

Khi mục tiêu là so sánh hai mô hình, hãy xây dựng CI cho chênh lệch metric bằng paired bootstrap. Nếu mục tiêu là chứng minh không thua kém hoặc tương đương, cần xác định trước biên non-inferiority/equivalence và thiết kế phân tích tương ứng.

### 13.2. Bootstrap không sửa phân phối test sai

Nếu test không đại diện quần thể triển khai, bootstrap chỉ mô phỏng việc lấy mẫu từ phân phối thực nghiệm của test đó. Nó không tự sửa covariate shift, sampling bias hoặc thay đổi theo thời gian.

### 13.3. Metric không trơn hoặc rời rạc

Accuracy và nhiều metric trên tập nhỏ chỉ nhận một số giá trị rời rạc. F1 cũng có thể thay đổi theo bước lớn khi lớp hiếm có ít mẫu. Bootstrap distribution có thể có nhiều điểm trùng, CI không liên tục hoặc không ổn định.

Hãy xem phân phối bootstrap, support theo lớp và độ nhạy theo seed; đừng chỉ nhìn hai cận CI.

## 14. Bài tập thực hành và tự đối chiếu

### Bài 1 — Tạo bootstrap sample

Một tập test có 6 quan sát được đánh số từ 1 đến 6.

1. Tạo một bootstrap replicate có 6 phần tử.
2. Giải thích vì sao một quan sát có thể xuất hiện nhiều lần.
3. Vì sao lấy mẫu không hoàn lại không tạo được biến động bootstrap theo cách thông thường?

### Bài 2 — Tính bootstrap SE và bias

Metric gốc là 0,80. Năm bootstrap replicate cho kết quả:

\[
[0,76;\ 0,82;\ 0,79;\ 0,85;\ 0,78].
\]

1. Tính trung bình bootstrap.
2. Tính bootstrap bias estimate.
3. Tính sample standard deviation (ddof=1) của các replicate.
4. Giải thích ý nghĩa của SE.

### Bài 3 — Percentile interval

Một bootstrap distribution có phân vị 2,5% là 0,73 và phân vị 97,5% là 0,88.

1. Viết percentile CI 95%.
2. Diễn giải khoảng này trong bối cảnh metric trên test.
3. Nêu hai điều CI này không chứng minh.

### Bài 4 — Ordinary hay stratified?

Tập test có 900 mẫu lớp A, 90 mẫu lớp B và 10 mẫu lớp C. Mục tiêu là ước lượng macro F1 theo từng lớp, không để lớp C biến mất trong các replicate.

1. Vì sao ordinary bootstrap có thể gây khó khăn?
2. Stratified bootstrap thực hiện lấy mẫu thế nào?
3. Khoảng tin cậy stratified không phản ánh đầy đủ nguồn bất định nào?

### Bài 5 — So sánh hai mô hình

Hai mô hình A và B được dự đoán trên cùng 500 mẫu. Bạn muốn ước lượng chênh lệch macro F1.

1. Vì sao cần paired bootstrap?
2. Trong mỗi replicate, những mảng dữ liệu nào phải dùng cùng chỉ số?
3. Nếu CI của F1(A) - F1(B) là [-0,01; 0,04], có thể kết luận gì?

### Bài 6 — Dữ liệu phụ thuộc

Một bộ dữ liệu gồm 1.000 dòng, thu thập từ 50 bệnh nhân; mỗi bệnh nhân có khoảng 20 lần đo. Nhóm định bootstrap từng dòng để tạo CI cho AUC.

1. Vì sao cách này có thể đánh giá thấp bất định?
2. Cluster bootstrap nên lấy mẫu ở cấp nào?
3. Nếu dữ liệu là chuỗi thời gian của một thiết bị, nên cân nhắc biến thể nào?

<details>
<summary>Đáp án và gợi ý tự đối chiếu</summary>

**Bài 1.** Một replicate hợp lệ có thể là [2, 2, 4, 5, 1, 6]. Lấy mẫu có hoàn lại mô phỏng việc một đơn vị được chọn nhiều lần trong mẫu mới. Lấy mẫu không hoàn lại chỉ hoán vị đúng tập gốc nên metric không đổi nếu thứ tự không ảnh hưởng.

**Bài 2.** Trung bình bootstrap = (0,76+0,82+0,79+0,85+0,78)/5 = 0,80. Bias estimate = 0,80 - 0,80 = 0. Sample variance = [(−0,04)² + 0,02² + (−0,01)² + 0,05² + (−0,02)²]/4 = 0,00125; SE = căn bậc hai ≈ 0,0354. SE mô tả độ biến động ước lượng của metric do lấy mẫu trong bootstrap design.

**Bài 3.** Percentile CI 95% là [0,73; 0,88]. Đây là khoảng lấy từ hai đuôi của bootstrap distribution. Nó không có nghĩa 95% mẫu test có metric trong khoảng và cũng không bảo đảm mô hình có hiệu năng đó trên mọi quần thể hoặc phân phối tương lai.

**Bài 4.** Ordinary bootstrap có thể lấy rất ít hoặc không có mẫu C trong một số replicate, khiến metric lớp C không ổn định hoặc không xác định. Stratified bootstrap lấy lại 900 mẫu từ nhóm A, 90 từ B và 10 từ C, mỗi nhóm có hoàn lại. Nó điều kiện trên số lượng lớp đã quan sát nên không mô phỏng đầy đủ biến động prevalence giữa các mẫu mới.

**Bài 5.** Hai mô hình được đánh giá trên cùng đối tượng nên kết quả ghép cặp. Mỗi replicate phải dùng cùng indices cho y_true, prediction/score của A và prediction/score của B. CI [-0,01; 0,04] chứa 0 nên chưa có bằng chứng rõ ràng về chênh lệch theo phân tích này; không thể kết luận hai mô hình tương đương.

**Bài 6.** Các lần đo cùng bệnh nhân có tương quan; resample từng dòng giả định độc lập và có thể làm CI quá hẹp. Cluster bootstrap lấy mẫu 50 bệnh nhân có hoàn lại và giữ các lần đo thuộc bệnh nhân được chọn. Với chuỗi thời gian, cân nhắc block bootstrap để giữ phụ thuộc theo thời gian.

</details>

## Tổng kết

- Bootstrap lấy mẫu lại có hoàn lại từ dữ liệu quan sát để xấp xỉ phân phối lấy mẫu của metric.
- Bootstrap SE đo mức biến động; bootstrap bias estimate so sánh trung bình replicate với metric gốc.
- Percentile, basic, normal và BCa là các cách xây dựng CI với giả định và giới hạn khác nhau.
- Ordinary bootstrap mô phỏng biến động thành phần lớp; stratified bootstrap giữ số lượng lớp đã quan sát và điều kiện trên cơ cấu đó.
- Khi so sánh hai mô hình trên cùng test, paired bootstrap phải dùng chung indices cho nhãn và dự đoán/score của cả hai.
- Dữ liệu theo bệnh nhân/khách hàng cần cluster bootstrap; chuỗi thời gian phụ thuộc cần block bootstrap hoặc thiết kế đánh giá thời gian phù hợp.
- Bootstrap trên dự đoán test cố định chỉ phản ánh bất định do tập đánh giá, không bao gồm đầy đủ biến động do huấn luyện lại.
- Bootstrap không sửa leakage, sampling bias, distribution shift hoặc thiếu dữ liệu độc lập.
- Báo cáo phải nêu metric gốc, CI, phương pháp, số replicate, đơn vị resampling và phạm vi bất định được phản ánh.

Bootstrap giúp chuyển một con số metric thành một ước lượng có thông tin về độ bất định. Giá trị của khoảng tin cậy phụ thuộc vào việc chọn đúng đơn vị lấy mẫu và giữ đúng cấu trúc dữ liệu; một khoảng hẹp từ thiết kế resampling sai vẫn có thể tạo ra kết luận sai lệch.
