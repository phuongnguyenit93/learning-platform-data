# Đánh giá learning curve theo ngân sách nhãn

> **Học phần:** **AI_DEEP_LEARNING** — chương **Học ít dữ liệu**. Khi nhãn tốn thời gian, chi phí hoặc chuyên môn, câu hỏi quan trọng không chỉ là mô hình đạt metric bao nhiêu mà còn là cần bao nhiêu nhãn để đạt mức chất lượng đó. Learning curve mô tả hiệu suất theo lượng dữ liệu có nhãn được cấp cho quá trình huấn luyện. Đánh giá đúng learning curve giúp so sánh supervised learning, transfer learning, self-supervised pretraining và active learning; xác định lợi ích biên của nhãn mới; ước lượng ngân sách cần thiết; và phát hiện trường hợp thêm dữ liệu không còn cải thiện đáng kể. Bài học trình bày cách thiết kế thí nghiệm theo ngân sách nhãn, lấy mẫu lồng nhau, giữ validation/test độc lập, tính chỉ số tổng hợp và xây dựng pipeline Python có thể tái lập.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Định nghĩa learning curve và label budget trong bài toán học ít dữ liệu.
2. Phân biệt số mẫu, số nhãn, số đơn vị annotation và chi phí gán nhãn.
3. Thiết kế các mức ngân sách từ ít tới nhiều mà vẫn giữ tập validation/test cố định.
4. Tạo các tập train lồng nhau để so sánh tác động của việc bổ sung nhãn.
5. Phân biệt random sampling, stratified sampling, group sampling và active learning.
6. Tính metric theo từng ngân sách và so sánh nhiều seed/subset.
7. Đọc độ dốc, điểm bão hòa, lợi ích biên và ngân sách đạt mục tiêu.
8. Tính area under the learning curve (AULC) trên trục ngân sách phù hợp.
9. Đánh giá công bằng các phương pháp trong cùng điều kiện compute và dữ liệu.
10. Xử lý mất cân bằng lớp, nhóm hiếm, nhãn nhiễu và annotation cost không đồng đều.
11. Mở rộng đánh giá cho regression, classification, detection, segmentation và dữ liệu chuỗi thời gian.
12. Cài đặt ví dụ Python để tạo subset theo ngân sách và huấn luyện/evaluate mô hình.
13. Diễn giải uncertainty và giới hạn của việc ngoại suy learning curve.
14. Đề xuất ngân sách nhãn dựa trên chất lượng mục tiêu và chi phí vận hành.

## 2. Learning curve và ngân sách nhãn

### 2.1. Learning curve là gì?

Learning curve mô tả mối quan hệ giữa lượng dữ liệu huấn luyện và hiệu suất của mô hình:

\[
M(B)=\text{metric trên tập đánh giá khi train với ngân sách }B,
\]

trong đó B là ngân sách nhãn. Với metric càng cao càng tốt, đường cong thường tăng khi B tăng; với loss/error càng thấp càng tốt, đường cong thường giảm.

Ví dụ, một bộ phân loại ảnh được huấn luyện lần lượt với 100, 250, 500, 1.000 và 2.000 ảnh có nhãn. Mỗi lần huấn luyện, mô hình được đánh giá trên cùng một validation set. Các điểm metric theo số ảnh có nhãn tạo thành learning curve.

Learning curve trả lời:
- Thêm nhãn có cải thiện chất lượng không?
- Mức cải thiện lớn nhất xảy ra ở vùng ngân sách nào?
- Khi nào lợi ích biên bắt đầu giảm?
- Phương pháp nào đạt chất lượng mục tiêu với ít nhãn hơn?
- Ngân sách nào cần thiết để đạt SLA hoặc ngưỡng chất lượng?

### 2.2. Label budget có thể được đo bằng gì?

Không phải mọi mẫu đều có chi phí gán nhãn như nhau. Tùy tác vụ, ngân sách có thể là:

| Đơn vị ngân sách | Ví dụ | Khi phù hợp |
| --- | --- | --- |
| Số instance đã gán nhãn | 500 ảnh, 2.000 câu | Mỗi mẫu có chi phí tương tự |
| Số annotation | Số bounding boxes, masks hoặc spans | Một mẫu có thể có nhiều nhãn |
| Số token/frame/pixel được gán | Token tagging, video frame labels | Chi phí phụ thuộc độ dài |
| Thời gian chuyên gia | Giờ bác sĩ, kỹ sư hoặc annotator | Nhãn cần chuyên môn |
| Chi phí tiền tệ | USD/đồng cho annotation | Lập ngân sách dự án |
| Số lượt tương tác | Active learning query rounds | Hệ thống gán nhãn theo batch |

Nếu một ảnh classification chỉ cần một nhãn nhưng một ảnh segmentation cần vẽ hàng nghìn pixel, đếm cả hai là một “sample” không phản ánh chi phí thực. Nên báo cả số instance và chi phí annotation khi có thể.

### 2.3. Phân biệt ngân sách nhãn và kích thước dataset

Dataset có thể chứa 100.000 mẫu nhưng chỉ 2.000 mẫu được gán nhãn. Trong semi-supervised learning hoặc self-supervised learning, các mẫu chưa nhãn vẫn có thể được dùng theo protocol cho phép.

Cần phân biệt:
- \(N_{\mathrm{all}}\): số mẫu dữ liệu có sẵn;
- \(N_{\mathrm{labeled}}\): số mẫu có nhãn dùng cho supervised objective;
- \(N_{\mathrm{unlabeled}}\): số mẫu chưa có nhãn có thể dùng cho pretraining/consistency;
- \(B\): ngân sách nhãn thực tế.

Khi báo learning curve của phương pháp dùng dữ liệu chưa nhãn, phải giữ hoặc ghi rõ lượng dữ liệu chưa nhãn. Nếu phương pháp A được dùng 1 triệu mẫu không nhãn còn phương pháp B không có dữ liệu đó, đường cong so sánh không chỉ phản ánh label efficiency.

### 2.4. Ví dụ ngân sách

Giả sử có 12.000 ảnh train và 3.000 ảnh test. Các mức ngân sách có thể là:

| Ngân sách | Số ảnh có nhãn | Tỷ lệ train |
| ---: | ---: | ---: |
| 1% | 120 | 1% |
| 2,5% | 300 | 2,5% |
| 5% | 600 | 5% |
| 10% | 1.200 | 10% |
| 20% | 2.400 | 20% |
| 50% | 6.000 | 50% |
| 100% | 12.000 | 100% |

Các mức nên trải trên nhiều bậc ngân sách. Khi ngân sách trải từ vài chục đến hàng chục nghìn, trục log thường dễ đọc hơn trục tuyến tính vì khoảng cách giữa 100 và 200 có ý nghĩa khác khoảng cách giữa 10.000 và 10.100.

## 3. Thiết kế protocol đánh giá

### 3.1. Giữ validation và test cố định

Một protocol cơ bản:

~~~text
All labeled data
      |
      +---- Train pool ----------------------+
      |                                      |
      |    Budget 1: small subset            |
      |    Budget 2: nested larger subset    |
      |    Budget 3: nested larger subset    |
      |    ...                               |
      |                                      v
      |                                Train model
      |                                      |
      +---- Validation (fixed) <-------------+
      |                                      |
      +---- Test (fixed, final report only) <-+
~~~

- Train pool được lấy subset theo ngân sách.
- Validation cố định để chọn hyperparameters/checkpoint theo protocol.
- Test cố định và chỉ dùng cho báo cáo cuối cùng.

Không thay test subset theo từng ngân sách. Nếu test thay đổi, metric có thể đổi do độ khó của tập đánh giá thay vì lượng nhãn train.

### 3.2. Chia dữ liệu trước khi tạo learning curve

Phải split dữ liệu trước khi tạo các subset theo budget. Với dữ liệu có quan hệ giữa mẫu:
- ảnh cùng video/cùng bệnh nhân/cùng camera;
- nhiều đoạn từ cùng một recording;
- nhiều giao dịch của cùng khách hàng;
- chuỗi thời gian từ cùng thiết bị;

hãy dùng group split hoặc temporal split phù hợp. Nếu các mẫu gần trùng bị chia giữa train và test, learning curve sẽ đánh giá khả năng nhận diện bản sao thay vì generalization.

### 3.3. Test không tham gia lựa chọn ngân sách

Có thể dùng validation để:
- chọn epoch;
- chọn learning rate;
- chọn regularization;
- xác định ngưỡng dừng;
- chọn cấu hình theo ngân sách.

Không dùng test để chọn mức ngân sách, sampling seed, augmentation hoặc phương pháp. Nếu xem test nhiều lần rồi điều chỉnh pipeline, test đã trở thành một phần của model selection.

### 3.4. Cùng điều kiện giữa các phương pháp

Khi so sánh supervised baseline, transfer learning, SSL pretraining hoặc active learning, cố định hoặc ghi rõ:
- train pool;
- validation/test;
- label budget;
- encoder/model capacity;
- augmentation;
- optimizer và scheduler;
- compute budget;
- số seed;
- lượng unlabeled data;
- annotation policy.

Nếu một phương pháp có pretrained checkpoint, ghi nguồn, dữ liệu và quyền truy cập nhãn của checkpoint. Pretraining có thể làm giảm nhu cầu nhãn downstream, nhưng lợi thế đó phải được diễn giải đúng theo nguồn dữ liệu đã dùng.

### 3.5. Ngân sách theo số nhãn hay theo chi phí?

Nếu mọi mẫu tốn như nhau, số instance có nhãn là proxy tốt cho chi phí. Nếu annotation time khác nhau, hãy xây dựng cumulative cost:

\[
B_k=\sum_{i=1}^{k}c_i,
\]

trong đó \(c_i\) là chi phí gán nhãn mẫu i. Learning curve khi đó dùng tổng chi phí thay vì chỉ đếm số mẫu.

Ví dụ:
- ảnh dễ phân loại: 10 giây;
- ảnh cần vẽ polygon: 4 phút;
- ca y tế cần chuyên gia: 15 phút.

So sánh theo số ảnh có thể ưu ái phương pháp chọn nhiều ảnh rẻ nhưng không phản ánh chi phí thật.

## 4. Chọn các mức ngân sách

### 4.1. Dải ngân sách

Một thiết kế thường dùng là chọn các mức tăng theo cấp số nhân hoặc gần log-spaced:

\[
B\in\{50,100,200,500,1000,2000,5000,\ldots\}.
\]

Không có bộ mức cố định phù hợp mọi dataset. Mức thấp nhất phải đủ để pipeline train được; mức cao nhất thường là toàn bộ train pool hoặc giới hạn ngân sách thực tế.

### 4.2. Budget theo tỷ lệ và theo số lượng

Có thể định nghĩa ngân sách bằng tỷ lệ phần trăm hoặc số mẫu tuyệt đối. Tỷ lệ dễ so giữa dataset có kích thước khác nhau; số lượng tuyệt đối phản ánh chi phí cụ thể hơn.

Nên ghi cả hai:

| Budget fraction | Labeled examples |
| ---: | ---: |
| 5% | 250 |
| 10% | 500 |
| 20% | 1.000 |
| 50% | 2.500 |
| 100% | 5.000 |

Nếu dataset có train pool khác nhau giữa các domain, phần trăm có thể che việc số nhãn tuyệt đối chênh lệch.

### 4.3. Mức ngân sách quá nhỏ

Ở budget rất thấp:
- một số lớp có thể không xuất hiện;
- validation metric có thể biến động lớn;
- model có thể không học được mọi class;
- một seed có thể tình cờ lấy được mẫu đại diện hơn seed khác.

Cần đặt mức tối thiểu có ý nghĩa và ghi rõ nếu một budget không chứa đủ lớp. Đừng âm thầm bỏ những lớp không xuất hiện khỏi evaluation.

### 4.4. Đường cong không nhất thiết đơn điệu

Lý thuyết kỳ vọng thêm dữ liệu hữu ích, nhưng đường cong đo được có thể dao động vì:
- subset composition;
- random initialization;
- optimizer noise;
- số bước cập nhật;
- hyperparameters;
- nhãn nhiễu;
- validation uncertainty.

Nếu metric ở 1.000 mẫu thấp hơn 500 mẫu, không nên lập tức kết luận thêm nhãn gây hại. Hãy xem seed, subset, class coverage, training stability và confidence interval.

## 5. Lấy mẫu theo ngân sách

### 5.1. Random sampling

Với mỗi budget B, chọn ngẫu nhiên B mẫu từ train pool. Đây là baseline đơn giản và mô phỏng tình huống dữ liệu được gán nhãn ngẫu nhiên.

Nếu lấy subset độc lập cho từng budget, tập 500 mẫu không nhất thiết chứa tập 100 mẫu. Điều này làm tăng biến động khi so sánh các điểm.

### 5.2. Nested subsets

Nested subsets đảm bảo:

\[
D_{B_1}\subseteq D_{B_2}
\quad\text{khi}\quad B_1\le B_2.
\]

Ví dụ:
- budget 100 dùng 100 mẫu đầu trong một thứ tự ngẫu nhiên;
- budget 250 dùng 250 mẫu đầu của cùng thứ tự;
- budget 500 dùng 500 mẫu đầu.

Ưu điểm:
- dữ liệu tăng dần theo một thứ tự;
- dễ quan sát lợi ích của việc bổ sung nhãn;
- so sánh các mức budget ít bị nhiễu bởi việc thay toàn bộ subset.

Hạn chế:
- các điểm trên curve phụ thuộc nhau;
- thứ tự mẫu đầu tiên có thể ảnh hưởng mạnh;
- một subset lồng nhau duy nhất không đại diện cho mọi cách chọn nhãn.

Giải pháp là lặp lại với nhiều sampling seeds, mỗi seed tạo một nested order riêng.

### 5.3. Stratified sampling

Với classification, stratified sampling cố gắng giữ tỷ lệ lớp gần với train pool. Điều này giảm khả năng một subset nhỏ thiếu hoàn toàn lớp phổ biến.

Tuy nhiên, stratification có thể không phản ánh phân phối thực tế nếu người gán nhãn không biết class trước khi chọn mẫu. Với rare classes, nên báo rõ policy:
- giữ prevalence tự nhiên;
- bảo đảm tối thiểu số mẫu mỗi lớp;
- oversample lớp hiếm;
- hoặc thiết kế budget riêng cho từng lớp.

Mỗi lựa chọn trả lời một câu hỏi khác nhau.

### 5.4. Group-aware sampling

Nếu dữ liệu có group (bệnh nhân, người dùng, camera, thiết bị, recording), sampling phải tuân thủ đơn vị độc lập. Chọn nhiều segment từ một recording có thể tạo cảm giác budget lớn nhưng thực tế chỉ có ít nguồn độc lập.

Có thể đo budget bằng:
- số group được gán nhãn;
- số instance trong mỗi group;
- số giờ recording;
- tổng chi phí annotation.

### 5.5. Active learning

Active learning chọn mẫu tiếp theo dựa trên model hiện tại hoặc tiêu chí acquisition:
- uncertainty sampling;
- margin sampling;
- entropy;
- query-by-committee;
- diversity/coreset;
- expected model change;
- hybrid uncertainty + diversity.

So sánh active learning với random sampling phải bắt đầu từ cùng seed labeled set, cùng unlabeled pool và cùng số lượt/chi phí query. Không được dùng nhãn của unlabeled pool để tính acquisition score trừ khi protocol cho phép thông tin đó.

### 5.6. Pool-based learning curve

Một vòng active learning:

~~~text
Initial labeled seed
        |
        v
     Train model
        |
        v
Score unlabeled pool
        |
        v
Select query batch
        |
        v
Human annotation
        |
        v
Add labels to labeled set
        |
        +----------> Train next round
~~~

Mỗi điểm learning curve là hiệu suất sau khi tổng ngân sách đã đạt B. Cần lưu lịch sử query, acquisition score, annotation cost và seed để tái lập.

## 6. Sampling seed và số lần lặp

### 6.1. Hai nguồn biến động

Learning curve chịu ít nhất hai nguồn ngẫu nhiên:
1. **Data sampling seed:** subset nào được chọn vào labeled set.
2. **Training seed:** model initialization, data order, dropout và các nguồn randomness khi train.

Nên tách hai nguồn này khi có đủ tài nguyên. Ví dụ dùng 5 sampling seeds và 3 training seeds cho mỗi subset. Khi compute hạn chế, tối thiểu cần nhiều sampling seeds và ghi rõ số lần lặp.

### 6.2. Mean và standard deviation

Với R lần chạy ở budget B:

\[
\bar M(B)=\frac{1}{R}\sum_{r=1}^{R}M_r(B),
\]

\[
s(B)=
\sqrt{\frac{1}{R-1}\sum_{r=1}^{R}
(M_r(B)-\bar M(B))^2}.
\]

Báo mean cùng standard deviation hoặc confidence interval. Một đường cong chỉ có một seed dễ bị diễn giải quá mức.

### 6.3. Paired comparisons

Khi so hai phương pháp, dùng cùng sampling seeds, train/validation/test splits và budget. Với mỗi seed, tính chênh lệch:

\[
\Delta_r(B)=M_A^{(r)}(B)-M_B^{(r)}(B).
\]

Paired comparison loại bớt biến động do subset khác nhau. Nếu phương pháp active learning chọn subset khác random sampling theo thiết kế, vẫn nên paired theo initial seed, split và evaluation seed; acquisition trajectory là một phần của phương pháp cần báo cáo.

### 6.4. Confidence intervals

Có thể dùng:
- bootstrap qua sampling seeds;
- bootstrap qua independent groups;
- bootstrap theo sequence/time blocks nếu dữ liệu có phụ thuộc;
- confidence interval của metric trên fixed test set.

Không bootstrap từng frame/segment như IID khi nhiều mẫu đến từ cùng recording hoặc cùng người dùng. Đơn vị bootstrap cần khớp đơn vị độc lập trong dữ liệu.

## 7. Metric trên learning curve

### 7.1. Chọn metric theo tác vụ

| Tác vụ | Metric có thể dùng | Lưu ý |
| --- | --- | --- |
| Classification | Accuracy, macro-F1, AUROC, log loss | Mất cân bằng lớp cần macro/per-class |
| Regression | MAE, RMSE, R² | Giữ đơn vị target và baseline |
| Detection | mAP, AP theo lớp | Annotation box có chi phí khác nhau |
| Segmentation | mIoU, Dice, pixel accuracy | Pixel không phải instance độc lập |
| Retrieval | Recall@K, mean reciprocal rank | Query/gallery protocol cố định |
| Speech | WER, CER | Text normalization và tokenization cố định |
| Forecasting | MAE/RMSE/MASE theo horizon | Temporal split và forecast origins cố định |

Metric chính phải được xác định trước. Metric phụ giúp hiểu trade-off nhưng không nên thay metric chính sau khi xem test.

### 7.2. Metric cao hơn tốt và metric thấp hơn tốt

Với accuracy hoặc F1, đường cong tăng là tốt. Với MAE, RMSE hoặc WER, đường cong giảm là tốt.

Để so AULC, có thể đổi metric thành utility \(U(B)\) sao cho cao hơn tốt hơn. Ví dụ:
- classification: \(U(B)=F1(B)\);
- regression: \(U(B)=-MAE(B)\);
- error rate: \(U(B)=1-\text{error}(B)\).

Nếu dùng baseline skill score, ghi rõ công thức và baseline.

### 7.3. Macro và micro metrics

Với classification mất cân bằng:
- micro metric bị lớp đông chi phối;
- macro metric cho mỗi lớp trọng số ngang nhau;
- per-class metrics chỉ ra lớp hiếm có cần thêm nhãn không.

Learning curve có thể cho thấy accuracy gần bão hòa trong khi macro-F1 vẫn tăng nhờ lớp hiếm. Báo một metric duy nhất có thể che điều này.

### 7.4. Baseline-relative skill

Có thể so mô hình với baseline:

\[
Skill(B)=1-\frac{E_{\mathrm{model}}(B)}
{E_{\mathrm{baseline}}},
\]

trong đó E là error metric thấp hơn tốt hơn. Skill dương nghĩa model tốt hơn baseline theo định nghĩa này; skill âm nghĩa kém hơn baseline.

Baseline phải được đánh giá trên cùng test và protocol. Không chọn baseline khác nhau cho từng budget mà không nêu rõ.

## 8. Đo lợi ích biên và điểm bão hòa

### 8.1. Marginal gain

Với metric cao hơn tốt hơn, lợi ích biên giữa hai ngân sách:

\[
G(B_1,B_2)=
\frac{M(B_2)-M(B_1)}{B_2-B_1}.
\]

Đơn vị là mức cải thiện metric trên mỗi nhãn bổ sung. Với error thấp hơn tốt hơn, dùng:

\[
G_E(B_1,B_2)=
\frac{E(B_1)-E(B_2)}{B_2-B_1}.
\]

Nếu annotation costs khác nhau, thay mẫu số bằng chi phí bổ sung.

### 8.2. Diminishing returns

Một learning curve thường có lợi ích biên lớn ở vùng ít nhãn, sau đó giảm dần. Đây là diminishing returns. Tuy nhiên, curve có thể tăng trở lại khi budget đủ lớn để xuất hiện một nhóm hiếm hoặc một regime mới.

Không giả định mọi curve có dạng log hay power law. Hãy xem dữ liệu thực nghiệm trước khi fit hàm.

### 8.3. Điểm bão hòa

Có thể định nghĩa saturation operationally: mức ngân sách sau đó cải thiện nhỏ hơn một ngưỡng \(\epsilon\) trong một hoặc nhiều khoảng liên tiếp.

Ví dụ:
- tăng từ 500 lên 1.000 nhãn: F1 tăng 4 điểm;
- 1.000 lên 2.000: tăng 1,2 điểm;
- 2.000 lên 4.000: tăng 0,2 điểm.

Nếu ngưỡng chấp nhận là 0,5 điểm F1 và chi phí nhãn lớn, vùng sau 2.000 có thể là điểm lợi ích biên thấp. Nhưng cần confidence interval và yêu cầu sản phẩm trước khi dừng.

### 8.4. Budget đạt mục tiêu

Với metric cần đạt \(M^*\), ngân sách cần thiết:

\[
B^*=\min\{B:M(B)\ge M^*\}.
\]

Với error metric:

\[
B^*=\min\{B:E(B)\le E^*\}.
\]

Nếu không đạt mục tiêu trong budget đã thử, báo \(B^*>B_{\max}\), không ngoại suy như một kết quả chắc chắn.

### 8.5. Area under the learning curve

AULC tóm tắt hiệu suất qua toàn dải ngân sách. Vì ngân sách thường trải trên nhiều bậc độ lớn, có thể tích phân theo log budget:

\[
AULC_{\log}=
\frac{1}{\log B_{\max}-\log B_{\min}}
\int_{\log B_{\min}}^{\log B_{\max}}
U(e^u)\,du.
\]

Ước lượng bằng trapezoidal rule trên các điểm \((\log B,M(B))\). AULC lớn hơn tốt hơn nếu U là utility cao hơn tốt hơn.

AULC phụ thuộc khoảng ngân sách và cách biến đổi metric. Hai nghiên cứu dùng khoảng B khác nhau không nên so AULC trực tiếp nếu chưa chuẩn hóa protocol.

## 9. So sánh các chiến lược data-efficient learning

### 9.1. Supervised from scratch

Mô hình khởi tạo ngẫu nhiên và chỉ học từ labeled subset. Đây là baseline quan trọng để đo lợi ích của pretraining hoặc transfer learning.

### 9.2. Transfer learning

Dùng encoder pretrained rồi fine-tune với các budget nhãn khác nhau. Có thể so:
- linear probe;
- fine-tune head;
- fine-tune một phần encoder;
- full fine-tuning.

Ghi rõ checkpoint, nguồn pretraining, dữ liệu và overlap có thể có với benchmark. Transfer learning có thể cải thiện vùng ngân sách thấp, nhưng domain shift có thể làm lợi ích giảm.

### 9.3. Self-supervised pretraining

Pretrain encoder trên dữ liệu không nhãn rồi fine-tune với labeled subsets. Khi vẽ learning curve:
- giữ lượng dữ liệu không nhãn cố định;
- ghi pretraining corpus;
- tách dữ liệu pretraining và test theo protocol;
- so với baseline không pretrain.

Nếu tăng cả unlabeled data và labeled data cùng lúc, không thể quy toàn bộ cải thiện cho ngân sách nhãn.

### 9.4. Semi-supervised learning

Dùng cả labeled và unlabeled data qua pseudo-labeling, consistency regularization hoặc entropy minimization. Giữ unlabeled pool và quy tắc pseudo-label cố định giữa các budget nếu muốn cô lập ảnh hưởng label budget.

Cần theo dõi pseudo-label quality. Khi rất ít nhãn, pseudo-label sai có thể bị khuếch đại.

### 9.5. Active learning

Active learning có thể đạt cùng metric với ít annotation hơn random sampling. Tuy nhiên, lợi thế phụ thuộc:
- acquisition function;
- initial seed;
- batch size;
- retraining cadence;
- annotator noise;
- annotation latency;
- class/domain distribution.

Báo learning curve theo cumulative annotation cost, không chỉ số vòng query.

### 9.6. So sánh tổng quát

| Phương pháp | Nguồn lợi ích | Chi phí/giới hạn |
| --- | --- | --- |
| Supervised from scratch | Baseline trực tiếp | Cần nhiều nhãn |
| Transfer learning | Kiến thức từ pretrained encoder | Domain mismatch, nguồn pretraining |
| Self-supervised | Tận dụng dữ liệu không nhãn | Pretraining compute và corpus |
| Semi-supervised | Dùng unlabeled pool cùng nhãn ít | Pseudo-label/consistency failure |
| Active learning | Chọn mẫu có giá trị cao | Acquisition và human-in-the-loop cost |
| Data augmentation | Tăng biến thiên từ mẫu có nhãn | Augmentation có thể phá nhãn |

## 10. Annotation quality và class coverage

### 10.1. Số nhãn không đồng nghĩa số nhãn hữu ích

Một nghìn nhãn nhiễu có thể kém hơn 700 nhãn chất lượng cao. Learning curve cần ghi:
- annotator protocol;
- inter-annotator agreement;
- tỷ lệ nhãn cần adjudication;
- loại lỗi phổ biến;
- thay đổi guideline theo thời gian.

Nếu chất lượng annotation thay đổi giữa các budget, curve phản ánh đồng thời số lượng và chất lượng nhãn.

### 10.2. Class coverage ở budget thấp

Với class imbalance, subset nhỏ có thể thiếu lớp hiếm. Điều này làm model không học được class đó, nhưng cũng có thể phản ánh đúng khó khăn thực tế khi gán nhãn ngẫu nhiên.

Nên báo:
- số mẫu từng lớp theo budget;
- số lớp có ít nhất k mẫu;
- per-class recall/F1;
- confusion matrix;
- budget đầu tiên lớp hiếm được đại diện đủ.

### 10.3. Minimum-per-class policy

Có thể thiết kế một protocol có tối thiểu m mẫu cho mỗi lớp nếu ngân sách đủ. Đây là stratified/curated labeling policy, không còn là random sampling tự nhiên.

Hãy báo riêng:
- random sampling;
- stratified/minimum-per-class;
- active learning.

Không trộn các policy thành một curve rồi gọi chung là random learning curve.

### 10.4. Nhãn không đồng nhất giữa annotators

Nếu nhiều annotators gán nhãn, một số class có thể mơ hồ. Có thể:
- dùng majority vote;
- adjudication bởi chuyên gia;
- soft labels;
- giữ disagreement như uncertainty signal.

Cần thống nhất policy trước khi so ngân sách. Nếu một budget được adjudicate kỹ hơn budget khác, so sánh không công bằng.

## 11. Khác biệt giữa các loại dữ liệu

### 11.1. Classification

Budget thường là số mẫu có class label. Cần giữ test class distribution và báo macro/per-class metrics. Với multilabel, số label per sample có thể khác nhau; có thể tính budget theo số instance và số positive annotations.

### 11.2. Regression

Nhãn là giá trị liên tục. Cần xem coverage theo target range, MAE/RMSE và error theo domain. Stratification có thể dựa trên target bins, nhưng ranh giới bins phải được xác định từ train hoặc domain knowledge.

### 11.3. Object detection

Một ảnh có thể chứa nhiều bounding boxes. Đếm số ảnh không phản ánh số boxes hoặc thời gian annotation. Báo cả:
- số ảnh;
- tổng boxes;
- số instance theo class;
- annotation time;
- mAP/AP theo class.

### 11.4. Segmentation

Mask có chi phí cao và mật độ nhãn lớn. Có thể định nghĩa budget theo:
- số ảnh được mask đầy đủ;
- số pixel/region được annotate;
- số phút chuyên gia;
- số polygon.

Nếu dùng partial labels, loss/evaluation phải mask vùng chưa gán nhãn. Không xem pixel không được annotate là background mặc định.

### 11.5. Speech và text

Budget có thể là:
- số utterances;
- số giờ audio;
- số câu;
- số token/span;
- số speaker;
- số phút transcription.

Một câu dài và một câu ngắn có chi phí khác nhau. Với speech, WER/CER cần normalization cố định. Với NLP, cần giữ domain, language và entity coverage.

### 11.6. Time series

Budget có thể là số series được gán nhãn, số timestamp, số event windows hoặc số giờ chuyên gia review. Split phải theo thời gian và có thể theo entity để tránh leakage. Với forecasting, giữ forecast origins và horizon cố định.

### 11.7. Graph data

Budget có thể là số node labels, edge labels hoặc graph-level labels. Cần báo:
- số graph được annotate;
- số node/edge labels;
- class coverage;
- graph size distribution;
- group/source split.

Không được để các node của cùng graph hoặc các graph gần trùng xuất hiện giữa train/test nếu mục tiêu là generalization sang graph mới.

## 12. Python: tạo nested subsets theo ngân sách

### 12.1. Random nested order

Một permutation duy nhất tạo các subset lồng nhau:

~~~python
import numpy as np


def make_nested_order(n_samples, seed=0):
    rng = np.random.default_rng(seed)
    return rng.permutation(n_samples)


def subset_sizes(budgets, n_samples):
    sizes = []
    for budget in budgets:
        if isinstance(budget, (float, np.floating)):
            if not 0.0 < budget <= 1.0:
                raise ValueError("float budgets must be fractions in (0, 1]")
            size = int(np.ceil(budget * n_samples))
        else:
            size = int(budget)

        if not 1 <= size <= n_samples:
            raise ValueError("budget must be between 1 and n_samples")
        sizes.append(size)

    return sorted(set(sizes))


def make_nested_subsets(n_samples, budgets, seed=0):
    order = make_nested_order(n_samples, seed=seed)
    sizes = subset_sizes(budgets, n_samples)

    return {
        size: order[:size]
        for size in sizes
    }


budgets = [0.05, 0.1, 0.25, 0.5, 1.0]
subsets = make_nested_subsets(
    n_samples=len(y_train),
    budgets=budgets,
    seed=42,
)

for size, indices in subsets.items():
    print(size, len(indices), len(np.unique(indices)))
~~~

Hàm chấp nhận budget là tỷ lệ float từ 0 tới 1 hoặc số lượng nguyên. Nếu truyền số nguyên dưới dạng float lớn hơn 1, hàm báo lỗi thay vì tự làm tròn; quy ước này giúp tránh nhầm 0,5 (50%) với 0,5 mẫu.

### 12.2. Stratified nested order cho classification

Có thể tạo một thứ tự gần giữ tỷ lệ lớp bằng cách xáo trộn trong từng lớp rồi trộn các mẫu theo tiến độ tương đối của lớp:

~~~python
def make_stratified_nested_order(labels, seed=0):
    labels = np.asarray(labels)
    rng = np.random.default_rng(seed)
    ranked = []

    for class_label in np.unique(labels):
        class_indices = np.flatnonzero(labels == class_label)
        rng.shuffle(class_indices)

        class_count = len(class_indices)
        for rank, sample_index in enumerate(class_indices, start=1):
            progress = rank / class_count
            tie_breaker = rng.random()
            ranked.append(
                (progress, tie_breaker, sample_index)
            )

    ranked.sort(key=lambda item: (item[0], item[1]))
    return np.asarray(
        [item[2] for item in ranked],
        dtype=np.int64,
    )


def make_stratified_subsets(labels, budgets, seed=0):
    labels = np.asarray(labels)
    order = make_stratified_nested_order(labels, seed=seed)
    sizes = subset_sizes(budgets, len(labels))

    return {
        size: order[:size]
        for size in sizes
    }
~~~

Đây là cách tạo nested order gần bảo toàn prevalence, không bảo đảm mọi prefix có tỷ lệ lớp chính xác tuyệt đối. Ở budget nhỏ, lớp hiếm có thể chưa xuất hiện. Nếu cần minimum-per-class, phải triển khai policy riêng và báo đó là protocol stratified có ràng buộc. Với multilabel, dùng iterative stratification hoặc một sampler phù hợp với vector nhãn thay vì hàm trên.

### 12.3. Kiểm tra class coverage

~~~python
def class_counts(labels, indices):
    selected = np.asarray(labels)[np.asarray(indices)]
    classes, counts = np.unique(selected, return_counts=True)
    return dict(zip(classes.tolist(), counts.tolist()))


for budget_size, indices in subsets.items():
    print(
        "budget=", budget_size,
        "class_counts=", class_counts(y_train, indices),
    )
~~~

Kiểm tra coverage trước khi train giúp phát hiện budget quá nhỏ hoặc lớp hiếm bị thiếu. Không thay đổi subset sau khi xem test score.

## 13. Python: huấn luyện và đo learning curve

### 13.1. Ví dụ scikit-learn

Ví dụ dưới đây dùng một classifier có thể clone và fit độc lập ở từng budget. Validation set cố định; mỗi sampling seed tạo nested subsets riêng.

~~~python
import numpy as np
from sklearn.base import clone
from sklearn.metrics import accuracy_score, f1_score


def evaluate_learning_curve(
    estimator,
    X_train,
    y_train,
    X_valid,
    y_valid,
    budgets,
    seeds=(0, 1, 2, 3, 4),
):
    records = []

    for seed in seeds:
        subsets = make_nested_subsets(
            n_samples=len(y_train),
            budgets=budgets,
            seed=seed,
        )

        for budget_size, indices in subsets.items():
            model = clone(estimator)
            model.fit(X_train[indices], y_train[indices])

            predictions = model.predict(X_valid)

            records.append({
                "seed": seed,
                "budget": budget_size,
                "accuracy": accuracy_score(y_valid, predictions),
                "macro_f1": f1_score(
                    y_valid,
                    predictions,
                    average="macro",
                    zero_division=0,
                ),
            })

    return records
~~~

Mỗi budget huấn luyện một estimator mới. Ví dụ này phù hợp với estimator có API scikit-learn và dữ liệu đã được tiền xử lý. Với neural networks, cần tạo model mới hoặc xác định rõ warm-start policy, optimizer state và checkpoint initialization.

### 13.2. Tổng hợp mean và standard deviation

~~~python
import pandas as pd


def summarize_learning_curve(records, metric="macro_f1"):
    frame = pd.DataFrame(records)

    summary = (
        frame.groupby("budget")[metric]
        .agg(["mean", "std", "count"])
        .reset_index()
    )

    return summary


# records = evaluate_learning_curve(...)
# summary = summarize_learning_curve(records, metric="macro_f1")
# print(summary)
~~~

Nếu dùng nhiều training seeds lồng trong mỗi sampling seed, nên giữ cả hai cột seed để phân tích variance riêng. Gộp tất cả runs thành một nhóm duy nhất có thể che nguồn biến động.

### 13.3. AULC trên log budget

~~~python
import numpy as np


def normalized_log_aulc(budgets, utilities):
    budgets = np.asarray(budgets, dtype=np.float64)
    utilities = np.asarray(utilities, dtype=np.float64)

    order = np.argsort(budgets)
    budgets = budgets[order]
    utilities = utilities[order]

    if len(budgets) < 2:
        raise ValueError("need at least two budget points")
    if np.any(budgets <= 0):
        raise ValueError("budgets must be positive")
    if not np.all(np.isfinite(utilities)):
        raise ValueError("utilities must be finite")

    log_budget = np.log(budgets)
    area = np.trapz(utilities, x=log_budget)

    return area / (log_budget[-1] - log_budget[0])


# Higher utility should always mean better performance.
# For MAE, pass utility = -MAE or a documented skill score.
~~~

AULC ở đây là trung bình tích phân theo log budget trong khoảng đã chọn. Nếu dùng -MAE, giá trị càng lớn (ít âm hơn) là tốt hơn. So sánh AULC cần cùng budget range và cùng cách biến đổi metric.

## 14. Python: ước lượng ngân sách đạt mục tiêu

~~~python
def first_budget_meeting_target(
    budgets,
    metrics,
    target,
    higher_is_better=True,
):
    pairs = sorted(zip(budgets, metrics), key=lambda item: item[0])

    for budget, metric in pairs:
        if higher_is_better and metric >= target:
            return budget
        if not higher_is_better and metric <= target:
            return budget

    return None


# Example:
# required_budget = first_budget_meeting_target(
#     budgets=[100, 250, 500, 1000],
#     metrics=[0.61, 0.72, 0.81, 0.84],
#     target=0.80,
# )
# Result: 500
~~~

Hàm trả về None nếu chưa đạt mục tiêu trong phạm vi đã thử. Không nội suy hoặc ngoại suy ngầm. Nếu cần ước lượng giữa hai điểm, phải nêu mô hình nội suy và uncertainty.

## 15. Neural network training protocol

### 15.1. Khởi tạo model ở từng budget

Với mỗi budget, có thể:
- khởi tạo từ cùng loại pretrained checkpoint;
- khởi tạo ngẫu nhiên với seed được kiểm soát;
- fine-tune head trước rồi mở encoder;
- warm-start từ checkpoint budget nhỏ hơn.

Các lựa chọn này tạo learning curve khác nhau. Nếu warm-start budget lớn từ model budget nhỏ, thứ tự budget và optimizer state ảnh hưởng kết quả. Với curve đo khả năng học từ B nhãn độc lập, thường train mỗi budget từ cùng initialization policy.

### 15.2. Fixed epochs hay fixed optimization steps?

Nếu train cùng số epochs:
- budget lớn có nhiều minibatches hơn mỗi epoch;
- tổng số optimizer steps tăng theo budget.

Nếu train cùng số optimizer steps:
- budget nhỏ có thể lặp lại mẫu nhiều lần hơn;
- budget lớn có thể không đi qua toàn bộ labeled set.

Không có lựa chọn duy nhất đúng. Nên xác định câu hỏi:
- **Label efficiency dưới compute cố định:** cố định số optimizer steps hoặc wall-clock budget.
- **Best achievable quality với từng budget:** dùng schedule phù hợp từng budget và chọn checkpoint bằng validation.
- **Operational training policy:** mô phỏng chính xác số epochs/retraining schedule dự kiến.

Báo cả số nhãn và compute để người đọc diễn giải đúng.

### 15.3. Hyperparameter tuning

Learning curve có thể bị méo nếu một cấu hình chỉ phù hợp với một budget. Có hai cách:
- fixed hyperparameters cho mọi budget để đo độ nhạy với data size;
- tune riêng trên validation cho mỗi budget để đo hiệu suất tốt nhất có thể đạt.

Hai cách trả lời câu hỏi khác nhau. Không tune bằng test. Nếu tune riêng từng budget, ghi tuning budget và số trial vì ngân sách tìm kiếm cũng là tài nguyên.

### 15.4. Early stopping

Validation cố định có thể dùng early stopping. Nhưng với rất ít nhãn train, validation có thể lớn hơn labeled subset và trở thành nguồn giám sát mạnh. Điều này vẫn hợp lệ nếu validation labels được cho phép, nhưng cần báo rõ và giữ nguyên giữa các phương pháp.

Không chọn checkpoint theo test ở từng budget.

## 16. Đọc và diễn giải learning curve

### 16.1. Curve tăng nhanh ở ngân sách thấp

Nếu model tăng mạnh từ 50 lên 500 nhãn, có thể:
- representation pretrained đã tốt;
- task tương đối dễ;
- augmentation/regularization phù hợp;
- mẫu ban đầu có độ đại diện cao.

Kiểm tra nhiều seed để bảo đảm không phải do subset may mắn.

### 16.2. Curve phẳng ở mọi ngân sách

Nguyên nhân có thể:
- model underfit;
- feature không chứa tín hiệu;
- label noise;
- preprocessing sai;
- learning rate hoặc training schedule không phù hợp;
- metric không nhạy với thay đổi liên quan.

Thêm nhãn không tự giải quyết lỗi pipeline hoặc model capacity.

### 16.3. Curve tăng chậm rồi cải thiện

Một số task cần đủ coverage về:
- class hiếm;
- domain;
- biến thiên điều kiện;
- cấu trúc ngữ nghĩa;
- sự kiện hiếm.

Ở budget thấp, model chưa thấy đủ trường hợp để học decision boundary ổn định. Khi thêm nhãn từ group mới, metric có thể tăng nhanh.

### 16.4. Curve dao động hoặc giảm

Kiểm tra:
- class counts;
- subset overlap/nesting;
- seed và initialization;
- optimizer steps;
- early stopping;
- annotation quality;
- confidence intervals.

Nếu curve giảm có hệ thống, có thể do nhãn mới chứa domain shift hoặc noise; cần phân tích composition trước khi kết luận thêm nhãn làm hại model.

### 16.5. So sánh hai learning curves

Khi phương pháp A nằm trên B ở vùng budget thấp nhưng hội tụ gần nhau ở budget cao, A có thể hữu ích khi nhãn khan hiếm. Nếu A chỉ tốt ở budget cao, lợi ích có thể đến từ khả năng tận dụng dữ liệu nhiều hơn.

Báo:
- metric ở từng budget;
- confidence interval;
- AULC trên cùng range;
- budget đạt target;
- annotation cost;
- compute và model size.

## 17. Ngoại suy và dự báo nhu cầu nhãn

### 17.1. Fit power-law hoặc log-linear

Một số learning curves có thể được xấp xỉ bằng:

\[
E(B)=aB^{-\alpha}+c,
\]

trong đó E là error, a và alpha điều khiển tốc độ giảm, c là error floor.

Đây chỉ là một mô hình xấp xỉ. Không phải mọi task hoặc dải budget đều tuân theo power law. Fit trên ít điểm có thể tạo dự báo rất sai ở vùng ngoài quan sát.

### 17.2. Không ngoại suy ngoài dữ liệu mà không có uncertainty

Nếu thử tới 5.000 nhãn và dự đoán cần 50.000 nhãn để đạt target, đó là một ước lượng dựa trên giả định. Cần:
- khoảng dự báo;
- kiểm tra residual của curve fit;
- thêm budget points gần vùng target;
- kiểm tra có domain/class coverage mới;
- báo rõ giới hạn extrapolation.

### 17.3. Saturation và data ceiling

Curve phẳng có thể là saturation do model đã khai thác hết tín hiệu hiện có, nhưng cũng có thể do:
- nhãn sai;
- input thiếu thông tin;
- model capacity thấp;
- distribution mismatch;
- metric ceiling/floor;
- training budget không đủ.

Trước khi dừng annotation, hãy kiểm tra các nguyên nhân này.

## 18. Quyết định ngân sách nhãn trong thực tế

### 18.1. Tối ưu chất lượng theo chi phí

Một quyết định thực tế có thể chọn ngân sách B tối thiểu thỏa:

\[
M(B)\ge M^*
\quad\text{và}\quad
C(B)\le C_{\max},
\]

trong đó \(M^*\) là chất lượng mục tiêu và \(C_{\max}\) là chi phí tối đa.

Nếu không tồn tại B thỏa cả hai, cần thay đổi model, nguồn dữ liệu, annotation protocol hoặc SLA.

### 18.2. Giá trị của nhãn tiếp theo

Lợi ích biên giảm dần có thể gợi ý dừng annotation, nhưng cần cân nhắc:
- giá trị của cải thiện ở nhóm hiếm;
- rủi ro của false negatives;
- chi phí lỗi trong production;
- thời gian cập nhật dữ liệu;
- giá trị của dữ liệu mới theo thời gian.

Một cải thiện nhỏ ở lớp hiếm có thể có giá trị vận hành lớn hơn cải thiện tương tự ở lớp phổ biến.

### 18.3. Kết hợp random audit và active learning

Một quy trình annotation có thể dùng:
- phần ngân sách cho random sample để duy trì coverage;
- phần ngân sách cho active learning để tìm vùng model không chắc chắn;
- phần ngân sách cho audit/quality control;
- phần ngân sách cho domain/rare-case sampling.

Báo rõ tỷ lệ từng thành phần. Nếu toàn bộ ngân sách dùng active learning, model có thể bỏ sót vùng dữ liệu không giống các query đã chọn.

## 19. Các lỗi thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Thay test set theo budget | Metric thay đổi do độ khó test | Giữ test cố định |
| Split sau khi tạo augmented/duplicate samples | Leakage giữa train và test | Split theo nguồn/group trước |
| Chỉ dùng một sampling seed | Curve phụ thuộc subset may mắn | Lặp nhiều seed |
| Các budget dùng subset độc lập không kiểm soát | Khó quy cải thiện cho nhãn thêm | Nested subsets hoặc paired design |
| Stratify nhưng không công bố | Curve không phản ánh random acquisition | Ghi sampling policy |
| Budget quá nhỏ thiếu class | Metric/class coverage không ổn định | Báo support và minimum-class policy |
| Đếm ảnh thay cho annotation cost | Sai ước lượng ngân sách | Báo thời gian/chi phí thực |
| So active learning với random khác initial seed | So sánh không công bằng | Dùng cùng seed labeled set và pool |
| Thay unlabeled data giữa phương pháp | Không cô lập label efficiency | Giữ unlabeled protocol cố định |
| Dùng test để chọn budget | Test leakage | Chọn bằng validation |
| Fixed epochs nhưng không báo steps | Compute khác nhau theo budget | Báo epochs, steps và runtime |
| Warm-start không kiểm soát | Curve phụ thuộc thứ tự budget | Ghi initialization/optimizer policy |
| Chỉ báo accuracy | Che lớp hiếm | Macro/per-class metrics |
| Nhãn chất lượng khác nhau giữa budget | Confound số lượng và chất lượng | Chuẩn hóa annotation protocol |
| Ngoại suy power law như chắc chắn | Ngân sách dự báo sai | Báo uncertainty và kiểm chứng thêm |
| Chọn điểm dừng chỉ từ curve phẳng | Có thể nhầm underfit với saturation | Kiểm tra model/data/label quality |
| Không báo compute/pretraining corpus | Không so sánh được hiệu quả tổng | Công bố dữ liệu và compute |

## 20. Quy trình thực nghiệm đề xuất

1. **Định nghĩa budget:** số mẫu, annotation units hoặc chi phí.
2. **Khóa dataset protocol:** train pool, validation, test và group/time split.
3. **Chọn budget levels:** bao phủ vùng thấp, trung bình, cao và full budget.
4. **Chọn sampling policies:** random, stratified, group-aware hoặc active learning.
5. **Tạo nested subsets:** nhiều sampling seeds và ghi class/group coverage.
6. **Khóa annotation quality:** guideline, annotator policy và adjudication.
7. **Huấn luyện:** ghi initialization, optimizer, steps, epochs và compute.
8. **Evaluate:** cùng validation/test và metric theo tác vụ.
9. **Tổng hợp:** mean, standard deviation/CI và per-class/per-group metrics.
10. **Tính hiệu quả:** marginal gain, AULC và budget-to-target.
11. **Ablation:** supervised, transfer, SSL, semi-supervised và active learning.
12. **Kiểm tra robustness:** domain, rare classes, label noise và missingness.
13. **Quyết định ngân sách:** dựa trên target quality, annotation cost và risk.
14. **Lưu artifact:** subset indices, seeds, model/config, metrics và annotation log.

### 20.1. Mẫu báo cáo learning curve

| Hạng mục | Nội dung cần ghi |
| --- | --- |
| Dataset/version | ... |
| Train pool size | ... |
| Fixed validation/test | ... |
| Budget definition | Instances, labels, hours or cost |
| Budget levels | ... |
| Sampling policy | Random, stratified, group, active |
| Number of sampling seeds | ... |
| Training seeds | ... |
| Model/pretraining | ... |
| Unlabeled data | ... |
| Optimizer/training budget | ... |
| Primary metric | ... |
| Metric by budget | ... |
| Per-class/per-group results | ... |
| Mean and confidence interval | ... |
| AULC/log-AULC | ... |
| Marginal gain | ... |
| Budget to target | ... |
| Annotation cost | ... |
| Compute/runtime | ... |
| Limitations | ... |

## 21. Bài tập và tự đối chiếu

### 21.1. Đề bài

1. Một dataset có 20.000 mẫu train nhưng chỉ 2.000 mẫu có nhãn. Label budget là bao nhiêu nếu đo theo số mẫu có nhãn? Cần ghi thêm thông tin gì?
2. Vì sao validation và test nên cố định khi đo learning curve?
3. Phân biệt random subset độc lập và nested subsets.
4. Với budgets 100, 200, 500, 1.000, nếu dùng nested subsets thì quan hệ giữa các tập là gì?
5. Một lớp hiếm chỉ có 20 mẫu. Budget 100 lấy ngẫu nhiên có thể không có lớp này không? Hệ quả?
6. Vì sao stratified learning curve không hoàn toàn tương đương random labeling ngoài thực tế?
7. Active learning và random sampling cần bắt đầu từ điều kiện nào để so sánh công bằng?
8. Một ảnh segmentation tốn 5 phút annotation, ảnh classification tốn 10 giây. Vì sao số ảnh không phải budget tốt duy nhất?
9. Metric tăng từ 0,70 lên 0,78 khi budget tăng từ 200 lên 400. Marginal gain là bao nhiêu điểm metric trên mỗi nhãn?
10. AULC trên log budget khác gì trung bình metric đơn giản qua các budget points?
11. Nếu curve giảm nhẹ ở budget lớn hơn, cần kiểm tra điều gì trước khi kết luận thêm nhãn gây hại?
12. Vì sao cần tách sampling seed và training seed?
13. Khi nào fixed optimizer steps phù hợp hơn fixed epochs?
14. Một phương pháp SSL dùng 1 triệu mẫu không nhãn. Cần công bố gì khi so learning curve với supervised baseline?
15. Curve phẳng sau 2.000 nhãn có đủ để kết luận nên dừng annotation không?
16. Với forecasting, vì sao cần temporal split và cố định forecast origins?
17. Nếu target metric là MAE, cần biến đổi thế nào để dùng AULC theo quy tắc utility cao hơn tốt hơn?
18. Nếu chưa đạt target quality ở budget lớn nhất, nên báo ngân sách cần thiết ra sao?

### 21.2. Tự đối chiếu

1. Có 2.000 mẫu có nhãn trong tổng 20.000 mẫu train, nên budget nhãn là 2.000 instance (10% pool). Cần ghi lượng unlabeled data, nguồn và việc phương pháp nào được dùng nó.
2. Tập đánh giá cố định bảo đảm các điểm curve phản ánh thay đổi train budget thay vì thay đổi độ khó test/validation.
3. Subset độc lập được lấy riêng ở mỗi budget; nested subsets dùng chung một thứ tự nên tập nhỏ là tập con của tập lớn.
4. \(D_{100}\subseteq D_{200}\subseteq D_{500}\subseteq D_{1000}\).
5. Có thể. Nếu lớp hiếm không được chọn, model không có ví dụ để học lớp đó và per-class recall có thể bằng zero. Cần báo class support hoặc dùng policy stratified riêng.
6. Stratification sử dụng thông tin class để bảo đảm tỷ lệ, trong khi random annotation tự nhiên có thể không biết class trước khi gán nhãn. Hai protocol trả lời câu hỏi khác nhau.
7. Cùng initial labeled seed, unlabeled pool, validation/test, budget, annotation policy và training/evaluation protocol; sau đó chỉ thay acquisition policy.
8. Chi phí khác nhau hơn 30 lần. Nên báo số instance cùng thời gian/chi phí annotation, hoặc dùng cumulative cost làm trục ngân sách.
9. \((0,78-0,70)/(400-200)=0,0004\) điểm metric mỗi nhãn, tương đương 0,04 điểm phần trăm nếu metric được biểu diễn theo tỷ lệ 0–1.
10. AULC log-budget cho trọng số theo khoảng cách log của budget, phù hợp khi mức ngân sách trải nhiều bậc. Trung bình điểm đơn giản coi mọi budget point có trọng số bằng nhau dù khoảng cách budget khác nhau.
11. Kiểm tra subset composition, class coverage, sampling/training seeds, optimizer steps, early stopping, annotation quality và confidence intervals.
12. Sampling seed đo biến động do chọn mẫu; training seed đo biến động do khởi tạo và stochastic optimization. Tách chúng giúp biết uncertainty đến từ đâu.
13. Khi muốn so label efficiency dưới compute cố định hoặc tránh budget lớn nhận nhiều optimizer updates chỉ vì có nhiều minibatches hơn. Cần báo số lần lặp mẫu và runtime.
14. Ghi corpus, số lượng, nguồn, domain, thời điểm, overlap với benchmark, compute pretraining và protocol inductive/transductive. Giữ lượng unlabeled data cố định giữa các budget.
15. Không. Cần kiểm tra uncertainty, model capacity, underfitting, label noise, domain coverage và lợi ích ở nhóm hiếm; có thể cần thêm budget points.
16. Temporal split ngăn dùng tương lai để dự báo quá khứ. Forecast origins cố định bảo đảm mỗi budget được đánh giá trên cùng các thời điểm phát dự báo.
17. Có thể dùng utility \(U(B)=-MAE(B)\) hoặc một skill score cao hơn khi tốt hơn; phải ghi rõ phép biến đổi.
18. Báo chưa đạt target trong dải đã thử và \(B^*>B_{\max}\). Nếu ngoại suy, ghi rõ mô hình, khoảng dự báo và giả định, không báo như kết quả quan sát.

## 22. Checklist đánh giá learning curve theo ngân sách nhãn

- [ ] Đã định nghĩa ngân sách là instance, annotation, thời gian hay chi phí.
- [ ] Đã ghi train pool, unlabeled pool và nguồn dữ liệu.
- [ ] Đã chia train/validation/test trước khi tạo subsets.
- [ ] Đã giữ validation/test cố định giữa các budgets.
- [ ] Đã dùng group/time split khi dữ liệu có phụ thuộc.
- [ ] Đã chọn budget levels bao phủ vùng ít nhãn tới full budget.
- [ ] Đã ghi random/stratified/group/active sampling policy.
- [ ] Đã tạo nested subsets hoặc giải thích lý do dùng subsets độc lập.
- [ ] Đã lặp nhiều sampling seeds và training seeds phù hợp.
- [ ] Đã báo class/group coverage tại từng budget.
- [ ] Đã khóa annotation guideline và kiểm tra label quality.
- [ ] Đã giữ unlabeled data và pretraining protocol minh bạch.
- [ ] Đã báo epochs, optimizer steps, runtime và compute.
- [ ] Đã chọn metric chính và metric theo lớp/nhóm.
- [ ] Đã báo mean và uncertainty thay vì chỉ một đường cong.
- [ ] Đã tính marginal gain, AULC và budget-to-target khi phù hợp.
- [ ] Đã so sánh active learning với random trên cùng initial seed/pool.
- [ ] Đã thực hiện ablation giữa supervised, transfer, SSL và semi-supervised.
- [ ] Đã kiểm tra rare classes, domain shift và label noise.
- [ ] Đã thận trọng khi fit/extrapolate learning curve.
- [ ] Đã chọn ngân sách theo chất lượng mục tiêu, chi phí và rủi ro.
- [ ] Đã lưu subset indices, seeds, model/config và annotation log.

**Kết luận:** Learning curve cho biết mô hình chuyển hóa ngân sách nhãn thành chất lượng dự báo hoặc phân loại như thế nào. Một đánh giá đáng tin cậy cần giữ validation/test cố định, kiểm soát cách lấy subset, lặp nhiều seed, báo metric theo lớp/nhóm và tính cả chi phí annotation lẫn compute. Nested subsets giúp quan sát lợi ích của nhãn bổ sung; active learning cần được so với random sampling trong cùng điều kiện; AULC, marginal gain và budget-to-target hỗ trợ quyết định ngân sách. Đường cong phẳng hoặc dao động không tự động có nghĩa đã hết giá trị của nhãn mới: cần kiểm tra coverage, chất lượng nhãn, năng lực model và uncertainty trước khi dừng thu thập dữ liệu.
