# Kiểm tra calibration và phân bố xác suất dự đoán

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích **probability calibration** và phân biệt calibration với khả năng phân biệt lớp (discrimination) và độ chính xác của nhãn dự đoán.
2. Đọc biểu đồ reliability diagram để so sánh xác suất dự đoán trung bình với tần suất biến cố thực tế.
3. Kiểm tra phân bố xác suất dự đoán bằng histogram, phân vị, tỷ lệ dự đoán gần 0/1 và so sánh theo lớp, nhóm hoặc cohort.
4. Tính và diễn giải Brier score, log loss, Expected Calibration Error (ECE), calibration-in-the-large và calibration slope; hiểu giới hạn của các chỉ số.
5. Chọn cách hiệu chỉnh như sigmoid/Platt scaling, isotonic regression hoặc temperature scaling theo quy mô và dạng dữ liệu.
6. Tạo tập calibration hoặc dự đoán out-of-fold đúng cách, không dùng test để fit calibrator hay chọn ngưỡng.
7. Đánh giá calibration sau khi thay đổi tỷ lệ lớp, class weighting, sampling hoặc khi phân phối dữ liệu triển khai thay đổi.

Bài thuộc chương **Phân loại tuyến tính** của module **AI_MACHINE_LEARNING**. Trong quy trình chuyển bài toán thực tế thành tìm kiếm, suy luận hoặc học máy, mô hình phân loại thường cung cấp xác suất để hỗ trợ ra quyết định: người học có nguy cơ ngừng học, giao dịch có khả năng lỗi, hoặc yêu cầu có cần chuyển cho cố vấn hay không. Một xác suất dự đoán chỉ hữu ích khi ta hiểu nó biểu thị điều gì và mức độ tin cậy của nó. Calibration giúp kiểm tra xem các xác suất đó có phù hợp với tần suất quan sát được hay không.

## 1. Xác suất dự đoán là gì?

Trong phân loại nhị phân, mô hình thường trả về:

\[
\hat p_i=P(Y_i=1\mid X_i),
\qquad 0\le \hat p_i\le 1.
\]

Ở đây:

- \(Y_i=1\) là biến cố quan tâm, ví dụ người học không hoạt động trong 14 ngày tiếp theo.
- \(X_i\) là thông tin có sẵn tại thời điểm dự đoán.
- \(\hat p_i\) là xác suất mô hình ước lượng cho biến cố \(Y=1\).

Nếu mô hình dự đoán \(\hat p=0{,}8\), cách hiểu phù hợp là: **trong một nhóm lớn các trường hợp có xác suất dự đoán xấp xỉ 0,8, khoảng 80% trường hợp nên xảy ra biến cố**, nếu mô hình được calibration tốt trên quần thể đó.

Một dự đoán đơn lẻ không thể được xác nhận là “đúng 80%” hay “sai 80%” vì kết quả thực tế chỉ là 0 hoặc 1. Calibration là thuộc tính của **một tập dự đoán và tần suất biến cố trong nhóm**, không phải phán xét một trường hợp riêng lẻ.

## 2. Calibration khác discrimination và classification accuracy

Ba câu hỏi cần tách biệt:

| Khái niệm | Câu hỏi | Ví dụ chỉ số |
|---|---|---|
| **Discrimination** | Mô hình có xếp trường hợp dương cao hơn trường hợp âm không? | ROC-AUC, PR-AUC |
| **Calibration** | Xác suất 0,7 có tương ứng với tần suất biến cố khoảng 70% không? | Reliability diagram, Brier, log loss, ECE |
| **Classification performance** | Sau khi chọn threshold, nhãn dự đoán có đúng không? | Precision, recall, F1, confusion matrix |

Một mô hình có thể xếp hạng rất tốt nhưng xác suất quá tự tin. Ví dụ, mọi trường hợp mà mô hình đánh giá có nguy cơ cao đều được xếp trên nhóm nguy cơ thấp, nhưng dự đoán 0,95 trong khi tần suất thật chỉ là 0,75. ROC-AUC có thể cao dù calibration kém.

Ngược lại, một mô hình luôn dự đoán xác suất bằng tỷ lệ lớp trong quần thể có thể calibration-in-the-large tốt nhưng không phân biệt được ai có nguy cơ cao hơn ai. Ví dụ nếu 20% người học ngừng hoạt động, mô hình dự đoán 0,2 cho tất cả có thể có calibration tổng thể, nhưng không hữu ích để xếp hạng từng người.

**Accuracy không đo calibration.** Accuracy chỉ kiểm tra nhãn sau khi chọn ngưỡng. Hai mô hình có cùng nhãn dự đoán nhưng xác suất 0,51 và 0,99 có thể có accuracy giống nhau nhưng calibration rất khác.

## 3. Định nghĩa calibration

Một mô hình được calibration hoàn hảo nếu:

\[
\boxed{P(Y=1\mid \hat p=p)=p}
\]

với mọi giá trị xác suất \(p\) có đủ dữ liệu để đánh giá.

Trong thực tế, xác suất dự đoán liên tục nên ta thường chia thành các nhóm (bins). Với bin \(B_k\):

\[
\operatorname{meanPred}_k
=\frac{1}{|B_k|}\sum_{i\in B_k}\hat p_i,
\]

\[
\operatorname{eventRate}_k
=\frac{1}{|B_k|}\sum_{i\in B_k}y_i.
\]

Nếu calibration tốt, hai giá trị này gần nhau ở từng bin. Ví dụ:

| Bin xác suất | Số trường hợp | Xác suất trung bình | Tỷ lệ biến cố thực tế |
|---|---:|---:|---:|
| 0,0–0,2 | 200 | 0,11 | 0,10 |
| 0,2–0,4 | 160 | 0,31 | 0,30 |
| 0,4–0,6 | 100 | 0,50 | 0,54 |
| 0,6–0,8 | 80 | 0,70 | 0,625 |
| 0,8–1,0 | 60 | 0,89 | 0,75 |

Trong ví dụ, các bin đầu tương đối gần đường calibration lý tưởng; ở vùng xác suất cao, mô hình có vẻ **dự đoán quá cao (overconfident/overpredicting)**. Cần xem số lượng mẫu và khoảng bất định của từng bin trước khi kết luận.

Calibration phụ thuộc quần thể, thời điểm, nhãn và cách thu thập dữ liệu. Mô hình có thể calibration tốt ở một cohort nhưng kém ở cohort khác hoặc sau khi chính sách sản phẩm thay đổi.

## 4. Reliability diagram (calibration curve)

Reliability diagram là biểu đồ phổ biến để kiểm tra calibration:

- Trục X: xác suất dự đoán trung bình trong từng bin.
- Trục Y: tỷ lệ biến cố thực tế trong bin.
- Đường chéo \(y=x\): calibration lý tưởng.

~~~text
Tỷ lệ biến cố thực tế
1.0 |                         *
    |                    *
0.8 |                 *       Đường dưới y=x:
    |              *          mô hình dự đoán cao hơn
0.6 |           *              tần suất thực tế
    |        *
0.4 |      *
    |   *
0.2 | *
    |____________________________
      0.0  0.2  0.4  0.6  0.8  1.0
          Xác suất dự đoán trung bình
~~~

Các điểm **dưới** đường chéo cho thấy event rate thấp hơn probability trung bình: mô hình có xu hướng dự đoán quá cao. Các điểm **trên** đường chéo cho thấy event rate cao hơn probability trung bình: mô hình dự đoán quá thấp.

### Chọn cách chia bin

- **Uniform bins:** các bin có cùng độ rộng xác suất, ví dụ [0,0.1), [0.1,0.2), ...
- **Quantile bins:** mỗi bin có số mẫu gần bằng nhau, nhưng độ rộng xác suất có thể khác nhau.

Uniform dễ so vùng xác suất; quantile giúp tránh nhiều bin quá ít mẫu khi xác suất tập trung ở một vùng. Không có số bin tối ưu chung. Với mẫu nhỏ, 10 hoặc 20 bins có thể tạo tỷ lệ rất nhiễu; cần giảm số bin hoặc báo khoảng bất định.

### Số lượng mẫu trong mỗi bin rất quan trọng

Một bin có 8 trường hợp và 6 biến cố cho event rate 75%, nhưng khoảng bất định lớn. Không nên xem điểm trên reliability diagram như một tỷ lệ chính xác. Hãy hiển thị thêm histogram/count của bin và khoảng tin cậy (ví dụ bootstrap hoặc khoảng nhị thức phù hợp).

## 5. Phân bố xác suất dự đoán: xem điều gì?

Calibration curve cho biết quan hệ giữa xác suất và tần suất biến cố theo nhóm. **Histogram của xác suất dự đoán** trả lời câu hỏi khác: mô hình đang phát ra những mức xác suất nào và tập trung ở đâu?

Một số thống kê nên xem:

- Mean, median, standard deviation của \(\hat p\).
- Các phân vị p01, p05, p25, p50, p75, p95, p99.
- Tỷ lệ dự đoán gần 0 hoặc gần 1, ví dụ \(\hat p<0{,}01\), \(\hat p>0{,}99\).
- Histogram xác suất của toàn bộ tập.
- Histogram riêng theo \(Y=0\) và \(Y=1\).
- Phân bố theo cohort, thiết bị, nhóm người học hoặc nguồn dữ liệu.

### Các hình dạng thường gặp

| Hình dạng phân bố | Có thể gợi ý | Cần kiểm tra |
|---|---|---|
| Hầu hết xác suất gần tỷ lệ lớp | Mô hình ít phân biệt hoặc regularization mạnh | ROC-AUC/PR-AUC, feature signal |
| Nhiều xác suất gần 0 và gần 1 | Mô hình phân tách mạnh hoặc quá tự tin | Reliability curve, log loss, sample size |
| Xác suất dồn quanh 0,5 | Mô hình không chắc chắn hoặc dữ liệu khó phân loại | Discrimination và chất lượng feature |
| Phân bố thay đổi mạnh giữa các cohort | Thành phần đối tượng hoặc cơ chế dữ liệu thay đổi | Base rate, covariate/label shift, logging |
| Dải xác suất cao rất ít mẫu | Vùng nguy cơ hiếm | Số mẫu, khoảng tin cậy, precision/recall |

**Histogram xác suất không chứng minh calibration.** Mô hình có thể tạo phân bố rất đẹp nhưng xác suất sai; cũng có thể tạo phân bố tập trung ở 0,2 nhưng calibration tốt nếu nhóm đó thực sự có event rate 20%.

### So sánh theo nhãn

Nếu histogram xác suất của lớp dương dịch sang phải so với lớp âm, mô hình có khả năng phân biệt. Nhưng hai phân bố chồng lấn nhiều hay ít vẫn không cho biết xác suất đã calibration hay chưa. Cần dùng reliability diagram và proper scoring rules.

## 6. Brier score

Với phân loại nhị phân, Brier score là trung bình bình phương sai lệch giữa xác suất dự đoán và nhãn thực:

\[
\boxed{BS=\frac{1}{N}\sum_{i=1}^{N}(\hat p_i-y_i)^2.}
\]

Giá trị thấp hơn tốt hơn; bằng 0 là dự đoán xác suất hoàn hảo trên các quan sát đã đánh giá. Với nhị phân, Brier score nằm trong [0,1].

Ví dụ:

| Nhãn thật \(y\) | Xác suất \(\hat p\) | Brier contribution |
|---:|---:|---:|
| 1 | 0,9 | \((0,9-1)^2=0,01\) |
| 0 | 0,1 | \((0,1-0)^2=0,01\) |
| 1 | 0,4 | \((0,4-1)^2=0,36\) |
| 0 | 0,8 | \((0,8-0)^2=0,64\) |

Với bốn trường hợp này:

\[
BS=(0{,}01+0{,}01+0{,}36+0{,}64)/4=0{,}255.
\]

Brier score là **proper scoring rule**: về kỳ vọng, người dự đoán được khuyến khích đưa ra xác suất trung thực. Tuy nhiên, nó phản ánh đồng thời calibration, discrimination/resolution và độ bất định của biến cố; không nên diễn giải nó như một phép đo calibration thuần túy. Khi so sánh trên quần thể có base rate khác nhau, cần xem thêm baseline và các chỉ số khác.

## 7. Log loss (cross-entropy)

Log loss cho phân loại nhị phân:

\[
\boxed{LL=-\frac{1}{N}\sum_{i=1}^{N}
\left[y_i\log(\hat p_i)+(1-y_i)\log(1-\hat p_i)\right].}
\]

Log loss phạt rất nặng dự đoán tự tin nhưng sai. Ví dụ:

- \(y=1,\hat p=0{,}9\): loss nhỏ.
- \(y=1,\hat p=0{,}1\): loss lớn hơn nhiều.
- \(y=1,\hat p\) tiến gần 0: loss tiến tới vô hạn trong công thức lý tưởng.

Trong triển khai, thư viện thường clip xác suất để tránh log(0). Vì vậy cần hiểu quy ước clipping khi so sánh kết quả.

Log loss cũng là proper scoring rule, đánh giá chất lượng xác suất tổng thể. Nó không thay reliability diagram; hai mô hình có log loss gần nhau vẫn có thể có kiểu miscalibration khác nhau.

## 8. Expected Calibration Error (ECE)

ECE chia dự đoán thành \(K\) bins và tính trung bình có trọng số của chênh lệch giữa confidence trung bình và accuracy/tần suất thực tế:

\[
\boxed{ECE=\sum_{k=1}^{K}
\frac{|B_k|}{N}
\left|\operatorname{eventRate}_k-\operatorname{meanPred}_k\right|.}
\]

Với phân loại nhị phân, event rate là tỷ lệ \(y=1\) trong bin. ECE càng gần 0 thì sai khác trung bình theo cách chia bin càng nhỏ.

### Giới hạn của ECE

- Phụ thuộc số bin và cách chia bin.
- Có thể che giấu sai lệch trái chiều bên trong một bin.
- Không phản ánh đầy đủ độ lớn sai số ở từng vùng.
- Có thể đánh giá quá lạc quan hoặc không ổn định khi mẫu ít.
- Nhiều biến thể ECE tồn tại; phải ghi rõ cách tính.

Không nên dùng ECE như một con số duy nhất để tuyên bố mô hình đã calibration. Hãy báo thêm reliability diagram, số mẫu mỗi bin, Brier, log loss và calibration theo nhóm quan trọng.

### Ví dụ tính ECE

Giả sử có ba bin:

| Bin | Tỷ trọng mẫu | Mean predicted | Event rate | Sai khác tuyệt đối |
|---|---:|---:|---:|---:|
| 1 | 0,5 | 0,10 | 0,12 | 0,02 |
| 2 | 0,3 | 0,40 | 0,35 | 0,05 |
| 3 | 0,2 | 0,80 | 0,70 | 0,10 |

\[
ECE=0{,}5(0{,}02)+0{,}3(0{,}05)+0{,}2(0{,}10)=0{,}055.
\]

ECE bằng 0,055 theo cách chia bin này. Nó không có nghĩa mọi dự đoán sai đúng 5,5 điểm phần trăm; đây là trung bình có trọng số của sai khác theo bin.

## 9. Calibration-in-the-large và calibration slope

Reliability diagram phụ thuộc bin. Hai thống kê thường dùng trong hồi quy hiệu chỉnh logistic giúp tóm tắt sai lệch:

### Calibration-in-the-large

Với xác suất dự đoán \(\hat p_i\), có thể fit mô hình logistic với offset \(\operatorname{logit}(\hat p_i)\) và intercept tự do:

\[
\operatorname{logit}P(Y_i=1)
=a+\operatorname{offset}\{\operatorname{logit}(\hat p_i)\}.
\]

Lý tưởng \(a=0\). Nếu \(a>0\), tần suất biến cố tổng thể có xu hướng cao hơn dự đoán (mô hình dự đoán thấp); nếu \(a<0\), mô hình có xu hướng dự đoán cao.

### Calibration slope

Fit:

\[
\operatorname{logit}P(Y_i=1)
=a+b\operatorname{logit}(\hat p_i).
\]

Lý tưởng \(a=0,b=1\).

- \(b<1\): xác suất thường quá cực đoan; các dự đoán cao có xu hướng quá cao và dự đoán thấp có xu hướng quá thấp.
- \(b>1\): xác suất có xu hướng chưa đủ cực đoan (quá gần trung tâm), trong điều kiện mô hình logistic recalibration phù hợp.
- \(a\ne0\): còn sai lệch mức nền sau khi xét slope.

Đây là các mô tả tổng quát; với dữ liệu nhỏ, separation, xác suất đúng bằng 0/1 hoặc mô hình recalibration không ổn định, ước lượng có thể khó tin cậy. Nên báo khoảng tin cậy và cỡ mẫu.

## 10. Phân tích calibration theo nhóm

Calibration tổng thể có thể che giấu sai lệch giữa các nhóm. Ví dụ:

| Nhóm | Số trường hợp | Xác suất dự đoán trung bình | Tỷ lệ biến cố |
|---|---:|---:|---:|
| Người học mới | 500 | 0,20 | 0,19 |
| Người học lâu | 500 | 0,20 | 0,31 |
| Tổng | 1.000 | 0,20 | 0,25 |

Mô hình dự đoán trung bình 0,20 cho cả hai nhóm, nhưng nhóm người học lâu có event rate 0,31. Sai lệch tổng thể là 0,05, trong khi nhóm riêng có sai lệch lớn hơn. Điều này có thể ảnh hưởng đến quyết định hỗ trợ nếu hai nhóm có chính sách khác nhau.

Nên kiểm tra calibration theo các phân khúc có ý nghĩa:

- Cohort theo thời gian đăng ký.
- Nhóm người học mới và đã hoạt động lâu.
- Thiết bị/kênh truy cập nếu cơ chế logging khác nhau.
- Nhóm khóa học hoặc cấp độ.
- Nhóm điểm nguy cơ hoặc phân khúc nghiệp vụ.

Chỉ phân tích các nhóm có cỡ mẫu đủ để ước lượng. Tránh chia nhỏ quá mức làm tỷ lệ biến cố nhiễu hoặc tiết lộ thông tin cá nhân. Nếu có nhiều nhóm, báo số lượng, khoảng bất định và quy tắc phân nhóm được xác định trước.

## 11. Phương pháp hiệu chỉnh xác suất

Nếu mô hình có discrimination phù hợp nhưng xác suất chưa calibration, có thể fit một **calibrator** trên dữ liệu độc lập với quá trình fit mô hình cơ sở.

### A. Sigmoid/Platt scaling

Platt scaling fit một hàm logistic lên score của mô hình:

\[
\hat p_{\mathrm{cal}}
=\frac{1}{1+\exp(Af(x)+B)}
\]

với \(f(x)\) là decision score hoặc logit score. Cách viết dấu của \(A,B\) phụ thuộc quy ước; mục tiêu là học ánh xạ sigmoid đơn điệu từ score sang xác suất.

Ưu điểm:

- Chỉ cần ít tham số.
- Tương đối ổn định khi tập calibration không quá lớn.
- Thường phù hợp khi sai lệch có dạng sigmoid.

Hạn chế:

- Không linh hoạt nếu quan hệ score–tần suất biến cố có dạng phức tạp.
- Nếu discrimination kém, sigmoid không tạo ra thông tin xếp hạng mới.

### B. Isotonic regression

Isotonic regression học một hàm không giảm linh hoạt:

\[
\hat p_{\mathrm{cal}}=g(f(x)),
\qquad g \text{ không giảm}.
\]

Ưu điểm:

- Có thể sửa nhiều dạng lệch phi tuyến đơn điệu.
- Không giả định đường hiệu chỉnh phải có dạng sigmoid.

Hạn chế:

- Dễ overfit khi tập calibration nhỏ.
- Có thể tạo nhiều xác suất bằng nhau (ties), làm thay đổi thứ hạng một phần.
- Cần đủ dữ liệu trên toàn dải score.

### C. Temperature scaling

Phổ biến trong mô hình phân loại neural network đa lớp. Với logits \(z_k\), temperature scaling dùng:

\[
\hat p_k=
\frac{\exp(z_k/T)}
{\sum_j\exp(z_j/T)}.
\]

Một \(T>1\) làm phân phối mềm hơn; \(T<1\) làm phân phối sắc hơn. Chọn \(T\) bằng cách tối thiểu log loss trên tập calibration. Phương pháp giữ thứ tự logits trong mỗi mẫu và thường giữ nhãn argmax, nhưng không thay đổi mọi sai lệch theo lớp hoặc theo nhóm.

### Chọn phương pháp

| Điều kiện | Phương pháp nên thử |
|---|---|
| Calibration set nhỏ/vừa, sai lệch gần sigmoid | Sigmoid/Platt |
| Calibration set đủ lớn, sai lệch phi tuyến đơn điệu | Isotonic |
| Mô hình neural network nhiều lớp, muốn điều chỉnh độ tự tin chung | Temperature scaling |
| Sai lệch khác nhau theo nhóm hoặc thời gian | Điều tra nguyên nhân; cân nhắc calibration theo nhóm nếu có dữ liệu và chính sách phù hợp |

Không chọn phương pháp chỉ vì metric ECE giảm trên chính tập đã dùng fit calibrator. Cần đánh giá trên dữ liệu độc lập.

## 12. Tạo calibration set đúng cách

Một quy trình đơn giản với holdout:

1. **Train set:** fit mô hình cơ sở.
2. **Calibration set:** dùng mô hình đã fit để tạo score; fit calibrator từ score và nhãn ở tập này.
3. **Test set:** đánh giá mô hình + calibrator đã khóa; không dùng test để điều chỉnh calibrator hoặc threshold.

~~~mermaid
flowchart LR
    A["Dữ liệu có nhãn"] --> B["Train"]
    A --> C["Calibration"]
    A --> D["Test cuối"]
    B --> E["Fit mô hình cơ sở"]
    E --> F["Tạo score trên calibration"]
    C --> F
    F --> G["Fit calibrator"]
    E --> H["Dự đoán test"]
    G --> I["Hiệu chỉnh xác suất test"]
    H --> I
    D --> I
    I --> J["Đánh giá calibration và discrimination"]
~~~

Một cách khác là **cross-validated calibration**: tạo score out-of-fold cho dữ liệu train, fit calibrator trên những dự đoán không được tạo từ mô hình đã fit trên chính dòng đó. Các thư viện như scikit-learn có thể thực hiện quy trình này qua `CalibratedClassifierCV`.

### Tránh các lỗi sau

- Fit calibrator trên score dự đoán từ mô hình đã fit trên chính những dòng đó (in-sample predictions) khi mô hình overfit.
- Dùng test để fit calibrator rồi báo metric trên cùng test.
- Chọn phương pháp/siêu tham số calibrator theo ECE trên test.
- Chia ngẫu nhiên nếu cùng một người dùng hoặc cuộc hội thoại xuất hiện ở nhiều tập trong khi mục tiêu là nhóm mới.
- Dùng calibration set có base rate khác xa môi trường triển khai mà không xem xét trọng số/điều chỉnh phù hợp.

## 13. Thay đổi tỷ lệ lớp và class weighting

Một mô hình có thể được huấn luyện trên tập đã oversample lớp dương hoặc dùng `class_weight="balanced"`. Điều này có thể giúp tối ưu khả năng học lớp hiếm, nhưng phân phối lớp trong train không còn giống prevalence của môi trường triển khai.

Ví dụ:

- Tỷ lệ biến cố trong quần thể triển khai: 10%.
- Tập huấn luyện được cân bằng thành 50% dương, 50% âm.
- Mô hình trả xác suất theo phân phối huấn luyện hoặc theo mục tiêu tối ưu có trọng số.

Xác suất đó có thể không phải xác suất thực tế trong quần thể 10% biến cố. Cần calibration trên **mẫu đại diện cho prevalence triển khai** hoặc dùng phép điều chỉnh dựa trên giả định rõ ràng.

Trong trường hợp **prior probability shift** (phân phối \(P(X\mid Y)\) ổn định nhưng prior \(P(Y)\) thay đổi), odds hậu nghiệm có thể điều chỉnh theo tỷ số prior:

\[
\operatorname{odds}_{target}(Y=1\mid X)
=\operatorname{odds}_{source}(Y=1\mid X)
\times
\frac{\pi_{target}/(1-\pi_{target})}
{\pi_{source}/(1-\pi_{source})}.
\]

Đây là công thức dựa trên giả định prior shift; không áp dụng máy móc khi quan hệ đặc trưng–nhãn cũng thay đổi hoặc sampling phụ thuộc vào X theo cách phức tạp.

## 14. Python: kiểm tra phân bố và calibration

Ví dụ sau dùng pandas, NumPy, matplotlib và scikit-learn. Giả định `X_train`, `X_test`, `y_train`, `y_test` đã được tạo theo split phù hợp; test chưa được dùng để chọn mô hình.

~~~python
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt

from sklearn.calibration import calibration_curve
from sklearn.metrics import (
    average_precision_score,
    brier_score_loss,
    log_loss,
    roc_auc_score,
)

# p_test là xác suất lớp dương trên tập test.
# Ví dụ: p_test = fitted_model.predict_proba(X_test)[:, 1]


def ece_binary(y_true, probability, n_bins=10):
    y_true = np.asarray(y_true)
    probability = np.asarray(probability)
    bin_id = np.digitize(
        probability, np.linspace(0, 1, n_bins + 1)[1:-1]
    )
    ece = 0.0
    for bin_index in range(n_bins):
        mask = bin_id == bin_index
        if mask.any():
            observed = y_true[mask].mean()
            predicted = probability[mask].mean()
            ece += mask.mean() * abs(observed - predicted)
    return float(ece)


def calibration_report(y_true, probability, name):
    return {
        "model": name,
        "prevalence": np.mean(y_true),
        "mean_probability": np.mean(probability),
        "Brier": brier_score_loss(y_true, probability),
        "LogLoss": log_loss(
            y_true, probability, labels=[0, 1]
        ),
        "ROC_AUC": roc_auc_score(y_true, probability),
        "PR_AUC": average_precision_score(y_true, probability),
        "ECE_10_uniform": ece_binary(
            y_true, probability, n_bins=10
        ),
    }


report = calibration_report(y_test, p_test, "baseline")
print(pd.DataFrame([report]).round(4))

# Reliability diagram: so mean probability với event rate.
fraction_positive, mean_predicted = calibration_curve(
    y_test,
    p_test,
    n_bins=10,
    strategy="quantile",
)

plt.figure(figsize=(6, 6))
plt.plot([0, 1], [0, 1], linestyle="--", label="Perfect calibration")
plt.plot(
    mean_predicted,
    fraction_positive,
    marker="o",
    label="Model",
)
plt.xlabel("Mean predicted probability")
plt.ylabel("Observed event rate")
plt.title("Reliability diagram")
plt.legend()
plt.tight_layout()
plt.show()

# Histogram: phân bố xác suất dự đoán.
plt.figure(figsize=(7, 4))
plt.hist(p_test, bins=np.linspace(0, 1, 11), edgecolor="black")
plt.xlabel("Predicted probability")
plt.ylabel("Number of observations")
plt.title("Predicted probability distribution")
plt.tight_layout()
plt.show()

# So sánh phân bố xác suất theo nhãn thật.
plt.figure(figsize=(7, 4))
plt.hist(
    p_test[np.asarray(y_test) == 0],
    bins=np.linspace(0, 1, 11),
    alpha=0.6,
    label="y = 0",
)
plt.hist(
    p_test[np.asarray(y_test) == 1],
    bins=np.linspace(0, 1, 11),
    alpha=0.6,
    label="y = 1",
)
plt.xlabel("Predicted probability")
plt.ylabel("Number of observations")
plt.title("Probability distribution by true class")
plt.legend()
plt.tight_layout()
plt.show()
~~~

### Diễn giải kết quả

- `mean_probability` gần prevalence là dấu hiệu về calibration tổng thể, nhưng chưa chứng minh calibration theo từng vùng xác suất.
- Brier và log loss thấp hơn thường tốt hơn khi so trên cùng tập và cùng nhãn.
- ROC-AUC/PR-AUC đo discrimination, không thay thế calibration.
- ECE phụ thuộc cách chia bin; code dùng 10 bins đều cho ECE, còn reliability diagram dùng 10 quantile bins. Hai con số có thể không trùng vì cách chia khác nhau.
- Histogram mô tả nơi xác suất tập trung; reliability diagram mới so xác suất với tần suất biến cố.

## 15. Python: hiệu chỉnh bằng CalibratedClassifierCV

Ví dụ sử dụng `CalibratedClassifierCV` với sigmoid và cross-validation trên tập train. Calibrator học từ các dự đoán out-of-fold; test chỉ được dùng để đánh giá sau khi fit.

~~~python
import numpy as np
from sklearn.base import clone
from sklearn.calibration import CalibratedClassifierCV
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import brier_score_loss, log_loss
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from sklearn.impute import SimpleImputer
from sklearn.preprocessing import StandardScaler

# X, y là dữ liệu đã kiểm tra; y có hai lớp 0 và 1.
X_train, X_test, y_train, y_test = train_test_split(
    X,
    y,
    test_size=0.2,
    random_state=42,
    stratify=y,
)

base_pipeline = Pipeline([
    ("imputer", SimpleImputer(strategy="median")),
    ("scaler", StandardScaler()),
    ("classifier", LogisticRegression(max_iter=1000)),
])

# Mô hình gốc để so sánh xác suất chưa calibration.
raw_model = clone(base_pipeline).fit(X_train, y_train)
p_raw = raw_model.predict_proba(X_test)[:, 1]

# CalibratedClassifierCV fit base estimator trên các fold train
# và học calibrator từ dự đoán trên fold giữ lại.
calibrated_model = CalibratedClassifierCV(
    estimator=clone(base_pipeline),
    method="sigmoid",
    cv=5,
    ensemble=False,
)
calibrated_model.fit(X_train, y_train)
p_calibrated = calibrated_model.predict_proba(X_test)[:, 1]

print("Raw Brier:", brier_score_loss(y_test, p_raw))
print("Calibrated Brier:", brier_score_loss(y_test, p_calibrated))
print("Raw log loss:", log_loss(y_test, p_raw, labels=[0, 1]))
print(
    "Calibrated log loss:",
    log_loss(y_test, p_calibrated, labels=[0, 1]),
)
~~~

Lưu ý:

- `estimator=` là tên tham số trong các phiên bản scikit-learn mới; phiên bản cũ có thể dùng tên `base_estimator`. Kiểm tra API đúng với môi trường dự án.
- Ví dụ dùng LogisticRegression làm base model để minh họa; logistic regression không mặc nhiên calibration hoàn hảo.
- `cv=5` cần đủ mẫu của mỗi lớp trong từng fold. `ensemble=False` dùng dự đoán out-of-fold để fit calibrator rồi fit lại estimator cơ sở trên toàn bộ train; nhờ đó có thể so sánh gần hơn với mô hình raw fit trên toàn bộ train. Nếu dữ liệu có group hoặc thời gian, cần dùng splitter phù hợp thay vì mặc định chia ngẫu nhiên.
- Hai mô hình raw và calibrated được đánh giá trên cùng test độc lập.
- Chỉ chọn sigmoid hay isotonic dựa trên train/validation hoặc nested CV, không chọn bằng kết quả test.

## 16. Calibration đa lớp

Với \(K\) lớp, mô hình trả vector:

\[
\hat{\mathbf p}_i=(\hat p_{i1},\ldots,\hat p_{iK}),
\qquad \sum_{k=1}^{K}\hat p_{ik}=1.
\]

Calibration đa lớp phức tạp hơn nhị phân vì cần kiểm tra xác suất từng lớp và cấu trúc tổng bằng 1.

Các cách đánh giá:

- **Classwise calibration:** với mỗi lớp \(k\), xem \(\hat p_{ik}\) có phù hợp tần suất \(Y_i=k\) hay không.
- **Top-label calibration:** kiểm tra confidence của lớp được dự đoán cao nhất có tương ứng với accuracy trong nhóm đó không.
- **Multiclass Brier score:** tổng sai số bình phương trên các lớp:

\[
BS_{multi}=\frac{1}{N}\sum_{i=1}^{N}
\sum_{k=1}^{K}(\hat p_{ik}-\mathbf{1}[y_i=k])^2.
\]

- **Multiclass log loss:** âm log xác suất mô hình gán cho lớp thật.

Temperature scaling là lựa chọn phổ biến cho logits đa lớp. Một số phương pháp khác hiệu chỉnh từng lớp theo one-vs-rest, nhưng cần đảm bảo xác suất sau cùng hợp lệ và tổng bằng 1. Không nên lấy từng xác suất nhị phân đã hiệu chỉnh rồi dùng trực tiếp nếu tổng các xác suất không còn bằng 1.

## 17. Khi calibration thay đổi theo thời gian

Calibration không phải thuộc tính bất biến của mô hình. Nó có thể suy giảm khi:

- Tỷ lệ biến cố thay đổi theo mùa hoặc cohort.
- Chính sách sản phẩm/can thiệp thay đổi.
- Nguồn dữ liệu, logging hoặc định nghĩa nhãn thay đổi.
- Mô hình được dùng để tác động lên hành vi, khiến phân phối sau triển khai khác dữ liệu huấn luyện.
- Một nhóm người dùng mới xuất hiện.

### Theo dõi định kỳ

Khi nhãn đã đủ trưởng thành, theo dõi:

1. Prevalence thực tế và mean predicted probability.
2. Reliability diagram và ECE/Brier/log loss trên cửa sổ thời gian.
3. Calibration theo nhóm quan trọng.
4. Histogram xác suất, tỷ lệ near-zero/near-one.
5. ROC-AUC/PR-AUC để tách vấn đề discrimination khỏi calibration.
6. Cỡ mẫu và khoảng bất định; tránh kết luận từ cửa sổ quá nhỏ.

### Nhãn đến trễ và censoring

Nếu nhãn là “không hoạt động trong 14 ngày tới”, tại thời điểm đánh giá cần đợi đủ 14 ngày quan sát. Những mẫu chưa đủ thời gian không được mặc định là âm. Dùng nhãn chưa trưởng thành có thể làm event rate thấp giả tạo và khiến calibration trông sai.

Nếu người học mất theo dõi hoặc dữ liệu bị thiếu, cần xem cơ chế censoring/selection trước khi tính calibration. Chỉ đánh giá trên người có nhãn quan sát được có thể tạo sai lệch nếu việc có nhãn liên quan đến kết quả.

## 18. Từ xác suất đến quyết định nghiệp vụ

Calibration có giá trị khi xác suất được dùng để quyết định nguồn lực hoặc hành động.

Giả sử:

- \(C_{FP}\): chi phí can thiệp nhầm một trường hợp không có biến cố.
- \(C_{FN}\): chi phí bỏ sót một trường hợp có biến cố.

Trong bài toán nhị phân đơn giản, nếu chi phí không đổi theo người và xác suất đã calibration, dự đoán dương khi:

\[
\boxed{\hat p>
\frac{C_{FP}}{C_{FP}+C_{FN}}.}
\]

Ví dụ, nếu bỏ sót biến cố tốn 9 đơn vị và can thiệp nhầm tốn 1 đơn vị, threshold theo chi phí là \(1/(1+9)=0{,}1\), không phải mặc định 0,5.

Đây là quy tắc đơn giản giả định có hai hành động, chi phí cố định, không có giới hạn công suất và xác suất đúng với quần thể triển khai. Trong thực tế có thể cần xét chi phí theo nhóm, hiệu quả can thiệp, capacity và tác động công bằng.

### Calibration không tự chọn threshold

Calibration giúp xác suất có ý nghĩa; threshold cần được chọn theo:

- Chi phí false positive/false negative.
- Mục tiêu recall/precision hoặc capacity.
- Quy tắc nghiệp vụ và hậu quả của hành động.
- Dữ liệu validation đại diện.

Nếu thay đổi threshold sau khi xem test, metric theo threshold trên test không còn là đánh giá độc lập. Hãy khóa threshold trước lần đánh giá cuối.

## 19. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| “ROC-AUC cao nghĩa là xác suất đã calibration.” | AUC đo xếp hạng; reliability và scoring rules mới đánh giá xác suất. |
| “Accuracy cao nghĩa là probability tốt.” | Accuracy phụ thuộc threshold, không đo độ tin cậy của xác suất. |
| “Histogram xác suất cân đối chứng minh calibration.” | Histogram chỉ mô tả phân bố đầu ra; cần so với tần suất thực tế. |
| “ECE bằng 0 nghĩa là calibration hoàn hảo ở mọi điểm.” | ECE phụ thuộc bins và có thể che sai lệch trong từng bin. |
| “Brier score chỉ đo calibration.” | Brier phản ánh nhiều thành phần của chất lượng xác suất, gồm cả resolution/discrimination. |
| “Platt scaling luôn tốt hơn isotonic.” | Sigmoid ổn định hơn khi dữ liệu ít; isotonic linh hoạt hơn nhưng cần đủ mẫu. |
| “Calibration có thể fit trên test.” | Test phải giữ độc lập; fit calibrator trên calibration set hoặc out-of-fold predictions. |
| “Class weighting không ảnh hưởng xác suất.” | Weighting/resampling có thể làm thay đổi ý nghĩa xác suất theo prevalence triển khai. |
| “Mô hình calibrated tổng thể thì mọi nhóm đều calibrated.” | Cần kiểm tra theo cohort/nhóm vì sai lệch có thể triệt tiêu khi gộp. |
| “Xác suất 0,8 nghĩa là một cá nhân chắc chắn có 80% kết quả.” | Ý nghĩa là tần suất khoảng 80% trong nhóm trường hợp có dự đoán tương tự, trên quần thể phù hợp. |
| “Temperature scaling sửa mọi sai lệch đa lớp.” | Nó điều chỉnh độ sắc của logits chung; không nhất thiết sửa lệch theo lớp hoặc theo nhóm. |
| “Nhãn chưa đến hạn có thể coi là âm.” | Phải đủ cửa sổ theo dõi và xử lý nhãn trễ/censoring đúng cách. |

## 20. Bài tập tự kiểm tra

Hãy tự giải trước khi xem gợi ý.

### Bài 1 — Đọc calibration curve

Một bin có 100 trường hợp, xác suất dự đoán trung bình 0,7, có 55 trường hợp dương thực tế.

1. Event rate của bin là bao nhiêu?
2. Mô hình dự đoán cao hay thấp hơn tần suất quan sát?
3. Chênh lệch tuyệt đối là bao nhiêu điểm phần trăm?

### Bài 2 — Tính Brier score

Có ba trường hợp:

| \(y\) | \(\hat p\) |
|---:|---:|
| 1 | 0,8 |
| 0 | 0,2 |
| 1 | 0,4 |

Tính Brier score trung bình.

### Bài 3 — Tính ECE

Hai bin có tỷ trọng lần lượt 60% và 40%. Bin thứ nhất có mean predicted 0,2 và event rate 0,25; bin thứ hai có mean predicted 0,7 và event rate 0,6. Tính ECE.

### Bài 4 — Chọn phương pháp calibration

Bạn có:

- 300 mẫu calibration độc lập.
- 50.000 mẫu calibration độc lập.
- Một mô hình neural network đa lớp với logits.

Hãy đề xuất phương pháp ban đầu cho từng trường hợp và nêu giới hạn cần kiểm tra.

### Bài 5 — Phát hiện lỗi quy trình

Một nhóm fit LogisticRegression trên train, sau đó fit isotonic calibrator trên test, chọn threshold cũng trên test và báo cáo Brier/recall trên test. Nêu các điểm sai và trình tự thay thế.

### Gợi ý tự đối chiếu

1. Event rate \(=55/100=0{,}55\). Mean predicted 0,70 cao hơn event rate nên mô hình dự đoán cao. Chênh lệch \(0{,}70-0{,}55=0{,}15\), tức 15 điểm phần trăm.
2. Brier \(=[(0{,}8-1)^2+(0{,}2-0)^2+(0{,}4-1)^2]/3=(0{,}04+0{,}04+0{,}36)/3=0{,}1467\) (xấp xỉ).
3. \(ECE=0{,}6|0{,}25-0{,}2|+0{,}4|0{,}6-0{,}7|=0{,}03+0{,}04=0{,}07\).
4. Với 300 mẫu, thử sigmoid/Platt trước vì isotonic dễ overfit; với 50.000 mẫu, có thể so sigmoid và isotonic bằng validation; với neural network đa lớp, temperature scaling là baseline hợp lý. Cần kiểm tra cỡ mẫu theo lớp, nhóm và khoảng xác suất.
5. Test bị dùng để fit calibrator và chọn threshold nên không còn độc lập. Chia train/calibration/validation/test hoặc dùng out-of-fold calibration trong train; chọn phương pháp/threshold trên validation; khóa pipeline rồi đánh giá test cuối một lần.

## 21. Checklist trước khi sử dụng xác suất dự đoán

| Hạng mục | Câu hỏi kiểm tra |
|---|---|
| Nhãn | Positive class và cửa sổ nhãn có được định nghĩa rõ không? |
| Thời điểm | Mỗi feature có sẵn tại thời điểm dự đoán không? |
| Phân phối | Histogram xác suất, phân vị và near-0/near-1 có được kiểm tra không? |
| Calibration | Reliability diagram có số lượng mẫu và khoảng bất định mỗi bin không? |
| Metric | Có Brier, log loss, ECE và calibration slope/intercept phù hợp không? |
| Discrimination | Có ROC-AUC/PR-AUC để tách khả năng xếp hạng không? |
| Nhóm | Calibration có được kiểm tra theo cohort/nhóm quan trọng không? |
| Calibration set | Có độc lập với fit mô hình và test cuối không? |
| Phương pháp | Sigmoid, isotonic hay temperature scaling có phù hợp cỡ mẫu không? |
| Class imbalance | Sampling/class weight có làm prevalence train khác môi trường dùng không? |
| Threshold | Được chọn theo chi phí/capacity trên validation chưa? |
| Theo dõi | Có kiểm tra drift, nhãn trễ và calibration theo thời gian không? |
| Tái lập | Có lưu phiên bản model, calibrator, split, bins và threshold không? |

**Ghi nhớ:** Calibration hỏi **xác suất dự đoán có khớp tần suất biến cố thực tế hay không**; discrimination hỏi **mô hình có xếp hạng đúng hay không**; histogram xác suất cho biết **mô hình thường đưa ra mức tin cậy nào**. Hãy kết hợp reliability diagram, Brier/log loss/ECE, calibration theo nhóm và đánh giá trên tập độc lập. Chỉ sau khi xác suất được kiểm tra trên quần thể phù hợp, ta mới nên dùng chúng để đặt ngưỡng và phân bổ hành động nghiệp vụ.
