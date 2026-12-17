# Phân biệt decision score với xác suất đã được calibration

## Mục tiêu học tập

Một mô hình Support Vector Machine (SVM) có thể trả về điểm quyết định cho mỗi mẫu. Điểm này cho biết mẫu nằm về phía nào của ranh giới phân lớp và mức độ cách xa ranh giới theo thang đo của mô hình. Tuy nhiên, **decision score không phải xác suất**. Nếu hệ thống cần nói “khách hàng này có 80% khả năng rời bỏ dịch vụ” hoặc cần chọn hành động theo rủi ro, ta phải hiểu cách chuyển điểm quyết định thành xác suất và kiểm tra xem xác suất đó có đáng tin hay không.

Sau bài học, bạn có thể:

1. Giải thích decision function, siêu phẳng phân tách, margin và ý nghĩa dấu/độ lớn của decision score.
2. Phân biệt điểm quyết định, thứ hạng dự đoán, nhãn phân loại và xác suất.
3. Giải thích **probability calibration** và vì sao một mô hình phân loại tốt vẫn có thể dự đoán xác suất kém.
4. Mô tả hai phương pháp calibration phổ biến: **Platt scaling (sigmoid)** và **isotonic regression**.
5. Dùng scikit-learn để calibration SVM bằng cross-validation mà không rò rỉ dữ liệu.
6. Đánh giá calibration bằng reliability diagram, Brier score và log loss; phân biệt các chỉ số này với accuracy, ROC-AUC.
7. Chọn ngưỡng quyết định theo chi phí sai và bối cảnh vận hành thay vì mặc định dùng 0,5.

Bài thuộc chương **Máy vector hỗ trợ** trong module **AI_MACHINE_LEARNING**. SVM tìm ranh giới phân tách có margin lớn; điểm quyết định là đầu ra tự nhiên của mô hình. Khi cần dùng kết quả như xác suất trong hệ thống ra quyết định, ta cần một bước calibration và một quy trình đánh giá riêng.

## 1. Decision score của SVM là gì?

### 1.1. Hàm quyết định trong SVM tuyến tính

Với bài toán phân loại nhị phân, SVM tuyến tính học một siêu phẳng:

\[
\mathbf{w}^{\top}\mathbf{x}+b=0.
\]

Hàm quyết định thường được viết:

\[
\boxed{f(\mathbf{x})=\mathbf{w}^{\top}\mathbf{x}+b.}
\]

Quy tắc phân lớp cơ bản:

\[
\hat y=
\begin{cases}
+1,&f(\mathbf{x})\ge 0,\\
-1,&f(\mathbf{x})<0.
\end{cases}
\]

Trong đó:

- **Dấu của f(x):** cho biết mẫu nằm ở phía nào của siêu phẳng.
- **Giá trị tuyệt đối |f(x)|:** phản ánh mức độ xa ranh giới trên thang điểm của hàm quyết định.
- **f(x) = 0:** mẫu nằm trên ranh giới phân lớp.

Ví dụ, nếu ba mẫu có decision score lần lượt là -2,4; 0,3 và 3,1, mô hình xếp mẫu thứ nhất về phía lớp âm, hai mẫu còn lại về phía lớp dương. Mẫu có điểm 3,1 nằm xa ranh giới hơn theo thang điểm của mô hình so với mẫu có điểm 0,3.

Điểm số này **không có giới hạn trong [0,1]**. Giá trị 3,1 không có nghĩa xác suất lớp dương là 310%, cũng không thể tự hiểu là 93% hay 99%.

### 1.2. Liên hệ với margin

Với siêu phẳng tuyến tính, khoảng cách có dấu từ điểm x đến siêu phẳng trong không gian đặc trưng là:

\[
\boxed{
\operatorname{signed\_distance}(\mathbf{x})
=\frac{\mathbf{w}^{\top}\mathbf{x}+b}{\|\mathbf{w}\|_2}.
}
\]

Decision score f(x) và khoảng cách hình học có liên hệ qua chuẩn của w. Nếu chuẩn w thay đổi, điểm quyết định có thể đổi thang đo dù ranh giới phân lớp có vị trí tương tự. Vì vậy, score thô không phải đơn vị xác suất chung giữa các mô hình.

SVM soft-margin tối ưu một hàm mục tiêu có thành phần regularization và hinge loss. Với nhãn y thuộc {-1,+1}, hinge loss của một mẫu là:

\[
L_{\mathrm{hinge}}(y,f(x))=\max(0,1-yf(x)).
\]

Margin chuẩn hóa và các điểm support vector đóng vai trò trong việc xác định ranh giới. Điều này giải thích vì sao score có ý nghĩa hình học/phân lớp, nhưng không được huấn luyện trực tiếp như xác suất hậu nghiệm.

### 1.3. SVM kernel

Với kernel SVM, hàm quyết định có thể viết dưới dạng:

\[
f(\mathbf{x})=
\sum_{i\in SV}\alpha_i y_i K(\mathbf{x}_i,\mathbf{x})+b.
\]

Ở đây SV là các support vectors, alpha là hệ số học được và K là kernel. Dấu của f(x) vẫn xác định phía phân lớp. Nhưng với kernel phi tuyến, không nên diễn giải f(x) như khoảng cách Euclidean trực tiếp trong không gian đầu vào ban đầu. Nó là điểm của hàm quyết định trong biểu diễn kernel.

## 2. Bốn đầu ra cần phân biệt

| Đầu ra | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| Nhãn dự đoán | Rời bỏ / tiếp tục | Quyết định lớp theo ranh giới và quy tắc phân loại |
| Decision score | -1,7; 0,2; 2,8 | Điểm có dấu của hàm quyết định, thường dùng xếp hạng hoặc kiểm tra margin |
| Xác suất chưa calibration | 0,82 | Một con số được mô hình/biến đổi đưa ra, chưa chắc phản ánh tần suất thực tế |
| Xác suất đã calibration | 0,82 | Được hiệu chỉnh và đánh giá để các dự đoán quanh 0,82 có tần suất dương gần 82% |

Với SVM, phương thức `decision_function(X)` trả về decision score. Phương thức `predict(X)` trả về nhãn. Phương thức `predict_proba(X)` chỉ khả dụng nếu mô hình hoặc bộ bọc đã được cấu hình để tạo xác suất, ví dụ SVC với `probability=True` hoặc SVM được bọc bởi bộ calibration.

Không nên dùng score thô làm xác suất chỉ bằng cách cắt vào khoảng [0,1]. Phép cắt này không học được mối liên hệ giữa score và tần suất lớp, đồng thời làm nhiều mẫu có điểm khác nhau thành cùng một giá trị.

## 3. Xác suất có calibration nghĩa là gì?

Một bộ phân loại được **calibrated** khi các xác suất dự đoán phù hợp với tần suất sự kiện quan sát được trong dài hạn.

Ví dụ, lấy tất cả mẫu mà mô hình dự đoán xác suất rời bỏ quanh 0,8. Nếu mô hình được calibration tốt, khoảng 80% mẫu trong nhóm đó thực sự rời bỏ. Đây là cách diễn giải theo nhóm, không phải cam kết rằng từng cá nhân có một kết quả ngẫu nhiên chính xác 80%.

### 3.1. Calibration khác với phân biệt lớp

Hai thuộc tính cần được tách riêng:

- **Discrimination (khả năng phân biệt):** mô hình có xếp mẫu dương cao hơn mẫu âm hay không? ROC-AUC và PR-AUC thường được dùng để đánh giá khả năng xếp hạng.
- **Calibration (độ hiệu chỉnh xác suất):** trong các mẫu nhận xác suất p, tần suất dương có gần p không?

Một mô hình có thể xếp hạng rất tốt nhưng dự đoán xác suất quá tự tin. Ví dụ, trong nhóm mẫu được dự đoán 0,9, chỉ 0,65 thực sự thuộc lớp dương. Thứ tự vẫn có thể tốt, nhưng xác suất chưa đáng tin để tính rủi ro hoặc chi phí kỳ vọng.

Ngược lại, mô hình dự đoán cùng một xác suất bằng tỷ lệ lớp nền có thể calibrated tổng thể nhưng không phân biệt được mẫu nào có rủi ro cao hơn. Vì thế, cần đánh giá cả discrimination và calibration nếu hệ thống cần hai chức năng.

### 3.2. Calibration không giống accuracy

Accuracy chỉ kiểm tra tỷ lệ nhãn dự đoán đúng sau khi áp dụng ngưỡng. Hai mô hình có thể cùng accuracy nhưng xác suất rất khác nhau. Một mô hình đưa ra xác suất 0,51 cho mọi mẫu dự đoán dương và mô hình khác đưa 0,99; nếu cùng nhãn dự đoán, accuracy không thể cho biết mô hình nào có xác suất đáng tin hơn.

## 4. Vì sao cần calibration cho SVM?

SVM được xây dựng chủ yếu để tìm ranh giới phân tách với margin lớn, không trực tiếp tối ưu log loss hoặc Brier score của xác suất. Vì vậy:

- Decision score có thể âm hoặc dương với độ lớn tùy thuộc cách fit.
- Thay đổi kernel, C, gamma, scale hoặc tập huấn luyện có thể làm phân phối score thay đổi.
- Hai SVM có AUC tương tự nhưng thang score khác nhau.
- Không có quy tắc phổ quát để chuyển score 1,2 thành một xác suất cụ thể.

Calibration học một ánh xạ từ đầu ra của mô hình sang xác suất dựa trên dữ liệu có nhãn. Ánh xạ phải được fit trên dữ liệu riêng hoặc dự đoán out-of-fold để tránh dùng chính mẫu đã huấn luyện như thể là dự đoán độc lập.

### Ví dụ về mô hình quá tự tin

Giả sử trên tập đánh giá có 100 mẫu được mô hình đưa xác suất vào khoảng 0,8–0,9. Trong số đó, chỉ 55 mẫu thực sự dương. Mô hình có xu hướng **over-confident** ở vùng này. Nếu calibration được fit phù hợp, các xác suất trong vùng đó có thể được kéo xuống gần 0,55–0,6.

Chiều ngược lại cũng có thể xảy ra: mô hình dự đoán quanh 0,4 nhưng tần suất dương quan sát được là 0,6; xác suất cần được điều chỉnh lên. Calibration không nhất thiết làm mọi xác suất nhỏ hơn.

## 5. Platt scaling — calibration bằng sigmoid

**Platt scaling** học một hàm sigmoid để ánh xạ decision score f(x) thành xác suất nhị phân:

\[
\boxed{
P(y=1\mid f)=
\frac{1}{1+\exp(Af+B)}.
}
\]

A và B được ước lượng từ các cặp (decision score, nhãn) trên dữ liệu calibration. Một số tài liệu dùng quy ước dấu hoặc tham số khác tương đương; điều cốt lõi là học một hàm sigmoid đơn điệu từ score sang xác suất.

### 5.1. Trực giác

- Nếu score tăng theo hướng lớp dương, hàm sigmoid được fit để xác suất lớp dương tăng theo score.
- Độ dốc của sigmoid điều chỉnh mức thay đổi xác suất theo score.
- Hệ số dịch chuyển điều chỉnh vùng score mà xác suất đi qua khoảng 0,5.
- Ánh xạ bị giới hạn trong khoảng (0,1), phù hợp với xác suất.

Platt scaling chỉ học hai tham số nên tương đối gọn và thường phù hợp khi dữ liệu calibration không quá lớn. Nó giả định quan hệ score–xác suất có thể được mô tả đủ tốt bằng một đường cong sigmoid.

### 5.2. Ưu điểm và hạn chế

**Ưu điểm:**

- Ít tham số, thường ổn định hơn phương pháp linh hoạt khi mẫu calibration nhỏ.
- Có thể hiệu chỉnh score của SVM mà không thay đổi thứ tự xếp hạng nếu sigmoid được fit đơn điệu theo chiều đúng.
- Hữu ích khi cần xác suất cho quyết định nghiệp vụ.

**Hạn chế:**

- Nếu quan hệ score–xác suất có dạng phi tuyến phức tạp không giống sigmoid, calibration có thể chưa đủ.
- Cần dữ liệu calibration đại diện cho phân phối triển khai.
- Nếu dữ liệu rất ít hoặc lớp dương quá hiếm, tham số sigmoid có thể không ổn định.

## 6. Isotonic regression — calibration đơn điệu linh hoạt

**Isotonic calibration** học một hàm đơn điệu không giảm từ decision score sang xác suất. Thay vì ép quan hệ theo dạng sigmoid, phương pháp tìm một ánh xạ linh hoạt hơn dựa trên dữ liệu calibration.

Về trực giác, nếu hai score thỏa f1 < f2 thì ánh xạ được ràng buộc để xác suất tương ứng không giảm. Hàm có thể là dạng bậc thang, gồm nhiều đoạn hằng.

### 6.1. Ưu điểm và hạn chế

**Ưu điểm:**

- Không cần giả định dạng sigmoid.
- Có thể mô tả các quan hệ score–xác suất phức tạp hơn khi có đủ dữ liệu.
- Hữu ích khi tập calibration đủ lớn và sigmoid không mô tả tốt reliability curve.

**Hạn chế:**

- Linh hoạt hơn nên dễ overfit nếu tập calibration nhỏ.
- Dạng bậc thang có thể tạo nhiều xác suất giống nhau.
- Ở vùng score hiếm hoặc ngoài phạm vi calibration, ánh xạ có thể kém ổn định.

### 6.2. So sánh sigmoid và isotonic

| Tiêu chí | Sigmoid / Platt | Isotonic |
| --- | --- | --- |
| Dạng ánh xạ | Đường cong sigmoid | Hàm đơn điệu linh hoạt, thường dạng bậc thang |
| Độ linh hoạt | Thấp hơn | Cao hơn |
| Số dữ liệu calibration | Có thể dùng khi mẫu vừa/nhỏ hơn | Cần nhiều dữ liệu hơn để giảm overfit |
| Giả định | Quan hệ score–xác suất gần sigmoid | Chỉ áp đặt tính đơn điệu |
| Rủi ro chính | Sai dạng hàm | Overfit ở mẫu nhỏ hoặc vùng thưa |

Không có phương pháp thắng trong mọi bài toán. Hãy chọn bằng validation/cross-validation và kiểm tra reliability trên tập độc lập.

## 7. Calibration trong scikit-learn

scikit-learn cung cấp `CalibratedClassifierCV` để hiệu chỉnh xác suất của một estimator phân loại. Có thể chọn:

- `method="sigmoid"`: Platt scaling.
- `method="isotonic"`: isotonic regression.

Cross-validation bảo đảm mỗi calibrator được fit từ score của những mẫu mà estimator tương ứng chưa dùng để fit. Cách ghép cụ thể phụ thuộc tham số `ensemble`:

- Với `ensemble=True`, mỗi fold tạo một estimator fit trên phần train của fold và một calibrator fit trên score của phần validation held-out. Khi dự đoán, các xác suất từ những cặp estimator–calibrator được kết hợp.
- Với `ensemble=False`, scikit-learn tạo dự đoán out-of-fold trên tập train để fit một calibrator, sau đó fit estimator cơ sở trên toàn bộ tập train.

Cả hai cách đều tránh fit calibrator trên score in-sample quá lạc quan. Hãy kiểm tra phiên bản scikit-learn và cấu hình `ensemble` khi cần tái lập chính xác quy trình.

### 7.1. Pipeline SVM + sigmoid calibration

Ví dụ dưới đây giả sử X là ma trận đặc trưng số và y là nhãn nhị phân. Việc scale được đặt trong Pipeline để mỗi fold chỉ học tham số chuẩn hóa từ phần train của fold.

```python
from sklearn.calibration import CalibratedClassifierCV
from sklearn.metrics import (
    classification_report,
    brier_score_loss,
    log_loss,
    roc_auc_score,
)
from sklearn.model_selection import train_test_split
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.svm import SVC


X_train, X_test, y_train, y_test = train_test_split(
    X,
    y,
    test_size=0.2,
    random_state=42,
    stratify=y,
)

base_svm = make_pipeline(
    StandardScaler(),
    SVC(kernel="rbf", C=1.0, gamma="scale"),
)

calibrated_svm = CalibratedClassifierCV(
    estimator=base_svm,
    method="sigmoid",
    cv=5,
)

# Calibration và các bước tiền xử lý chỉ học từ X_train, y_train.
calibrated_svm.fit(X_train, y_train)

probabilities = calibrated_svm.predict_proba(X_test)
predictions = calibrated_svm.predict(X_test)
positive_class = calibrated_svm.classes_[1]
y_test_binary = (y_test == positive_class).astype(int)
positive_probability = probabilities[:, 1]

print(classification_report(y_test, predictions))
print("ROC-AUC:", roc_auc_score(y_test_binary, positive_probability))
print("Brier:", brier_score_loss(y_test_binary, positive_probability))
print("Log loss:", log_loss(y_test, probabilities,
                            labels=calibrated_svm.classes_))
```

Ví dụ dùng API `estimator=` của các phiên bản scikit-learn hiện hành. Nếu môi trường cũ dùng tên tham số `base_estimator`, cần kiểm tra phiên bản và API đang cài; không nên thay đổi tham số một cách tùy tiện mà không xác minh.

### 7.2. Lấy decision score để quan sát

Để xem score thô, có thể fit một SVM chưa calibration trên train rồi gọi `decision_function`. Mô hình này dùng để quan sát đầu ra gốc:

```python
from sklearn.metrics import roc_auc_score
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.svm import SVC

raw_svm = make_pipeline(
    StandardScaler(),
    SVC(kernel="rbf", C=1.0, gamma="scale"),
)
raw_svm.fit(X_train, y_train)

decision_scores = raw_svm.decision_function(X_test)
positive_class = raw_svm.classes_[1]
y_test_binary = (y_test == positive_class).astype(int)

print("Decision score mẫu:", decision_scores[:10])
print("ROC-AUC từ decision score:",
      roc_auc_score(y_test_binary, decision_scores))
```

Decision score có thể dùng cho ROC-AUC vì ROC-AUC đánh giá thứ tự xếp hạng, không yêu cầu đầu vào là xác suất. Không được đưa decision score thô trực tiếp vào Brier score hoặc log loss như thể chúng là xác suất.

Trong ví dụ trên, `raw_svm` và `calibrated_svm` được fit riêng trên cùng tập train để minh họa hai đầu ra. Khi so sánh thực nghiệm, cần giữ cấu hình và thiết kế split nhất quán. Calibration CV tạo các estimator theo fold; score của một estimator fit toàn bộ train có thể không cùng thang với score từng fold, vì vậy không tự lấy score của một mô hình khác để áp dụng vào calibrator đã học.

### 7.3. So sánh sigmoid với isotonic

Có thể thay `method="sigmoid"` bằng `method="isotonic"` và so sánh trên cùng tập test độc lập. Nếu thử nhiều phương pháp, việc chọn phương pháp phải dựa trên validation/CV trong train; không liên tục xem test rồi chọn kết quả đẹp nhất.

```python
sigmoid_model = CalibratedClassifierCV(
    estimator=base_svm,
    method="sigmoid",
    cv=5,
)
isotonic_model = CalibratedClassifierCV(
    estimator=base_svm,
    method="isotonic",
    cv=5,
)

sigmoid_model.fit(X_train, y_train)
isotonic_model.fit(X_train, y_train)

sigmoid_prob = sigmoid_model.predict_proba(X_test)[:, 1]
isotonic_prob = isotonic_model.predict_proba(X_test)[:, 1]

print("Sigmoid Brier:",
      brier_score_loss(y_test_binary, sigmoid_prob))
print("Isotonic Brier:",
      brier_score_loss(y_test_binary, isotonic_prob))
```

Trong đoạn mã, `base_svm` là Pipeline chưa fit được clone bởi `CalibratedClassifierCV`. Cả hai bộ calibration đều được fit độc lập trên train. Để kết luận, nên so sánh thêm log loss và reliability diagram, đồng thời xét độ ổn định qua các fold.

## 8. SVC với probability=True và CalibratedClassifierCV

`SVC(probability=True)` là cách khác để yêu cầu SVC cung cấp `predict_proba`. scikit-learn dùng một bước calibration nội bộ dựa trên cross-validation, thường theo phương pháp Platt scaling. Cách này tiện nhưng có một số điểm cần hiểu:

- Huấn luyện chậm hơn do phải thực hiện thêm quá trình fit phục vụ xác suất.
- Xác suất có thể khác với kết quả nhãn từ `predict`; hai đầu ra không nhất thiết dùng cùng một quy tắc ngưỡng sau calibration.
- Với bài toán lớn hoặc cần kiểm soát rõ quy trình, `CalibratedClassifierCV` cho phép chọn phương pháp và CV rõ ràng.
- Dù dùng `probability=True` hay bộ calibration bên ngoài, vẫn cần đánh giá xác suất trên dữ liệu độc lập.

Không nên bật `probability=True` rồi mặc định xác suất đã hoàn hảo. Calibration là thuộc tính thực nghiệm của mô hình trên một phân phối dữ liệu cụ thể, không phải bảo đảm chỉ nhờ một tham số.

## 9. Đánh giá calibration

Không dùng accuracy hoặc ROC-AUC để thay thế đánh giá calibration. Ba công cụ phổ biến là reliability diagram, Brier score và log loss.

### 9.1. Reliability diagram (calibration curve)

Quy trình:

1. Chia dự đoán xác suất thành các nhóm (bins), ví dụ 10 nhóm.
2. Với từng nhóm, tính xác suất dự đoán trung bình.
3. Tính tỷ lệ mẫu dương quan sát được trong nhóm.
4. Vẽ tỷ lệ dương quan sát được theo xác suất dự đoán trung bình.

Nếu mô hình được calibration tốt, các điểm nằm gần đường chéo y = x.

Ví dụ:

| Khoảng dự đoán | Xác suất dự đoán trung bình | Tỷ lệ dương quan sát |
| --- | ---: | ---: |
| 0,1–0,2 | 0,16 | 0,18 |
| 0,3–0,4 | 0,35 | 0,32 |
| 0,5–0,6 | 0,55 | 0,57 |
| 0,7–0,8 | 0,75 | 0,61 |
| 0,8–0,9 | 0,85 | 0,66 |

Ở hai nhóm cuối, mô hình dự đoán cao hơn tần suất thực tế, cho thấy over-confidence. Các nhóm đầu khá gần đường chéo.

### 9.2. Vẽ calibration curve

```python
import matplotlib.pyplot as plt
from sklearn.calibration import calibration_curve

fraction_positive, mean_predicted = calibration_curve(
    y_test_binary,
    positive_probability,
    n_bins=10,
    strategy="quantile",
)

plt.plot(mean_predicted, fraction_positive, marker="o",
         label="SVM calibrated")
plt.plot([0, 1], [0, 1], linestyle="--", label="Perfect calibration")
plt.xlabel("Mean predicted probability")
plt.ylabel("Observed fraction of positives")
plt.title("Reliability diagram")
plt.legend()
plt.show()
```

`strategy="uniform"` chia theo các khoảng xác suất có độ rộng bằng nhau; `strategy="quantile"` tạo các nhóm có số mẫu gần bằng nhau. Quantile hữu ích khi dự đoán tập trung ở một số vùng, nhưng độ rộng xác suất của từng nhóm sẽ khác nhau. Khi mẫu ít, số bins quá lớn khiến tỷ lệ quan sát dao động mạnh; cần chọn số bins hợp lý và báo số lượng mẫu mỗi nhóm.

### 9.3. Brier score

Với bài toán nhị phân, Brier score là trung bình bình phương sai khác giữa xác suất dự đoán và nhãn 0/1:

\[
\boxed{
\operatorname{Brier}
=\frac1N\sum_{i=1}^{N}(p_i-y_i)^2.
}
\]

Trong đó p_i là xác suất lớp dương và y_i thuộc {0,1}. Giá trị thấp hơn tốt hơn; bằng 0 là dự đoán xác suất hoàn hảo trên tập đang xét. Với bài toán nhị phân, Brier score nằm trong [0,1].

Brier score là proper scoring rule, nhưng không chỉ đo calibration thuần túy: nó còn phản ánh khả năng phân biệt (resolution) và độ bất định của tỷ lệ lớp. Vì vậy, khi so sánh calibration, nên xem Brier cùng reliability diagram và các chỉ số discrimination.

### 9.4. Log loss

Log loss cho bài toán nhị phân:

\[
\boxed{
\operatorname{LogLoss}
=-\frac1N\sum_{i=1}^{N}
\left[y_i\log p_i+(1-y_i)\log(1-p_i)\right].
}
\]

Log loss phạt rất nặng các dự đoán tự tin nhưng sai. Nếu nhãn thật là 1 mà mô hình dự đoán 0,001, tổn thất lớn; nếu dự đoán 0,55, tổn thất nhỏ hơn. Đây là đặc tính hữu ích khi xác suất được dùng trong quyết định rủi ro.

Với phân loại nhiều lớp, log loss dùng xác suất của lớp thật:

\[
L=-\frac1N\sum_{i=1}^{N}\log p_{i,y_i}.
\]

### 9.5. Expected calibration error (ECE)

Với bài toán nhị phân và xác suất của lớp dương, một dạng ECE theo lớp là sai khác tuyệt đối giữa tỷ lệ dương quan sát và xác suất dự đoán trung bình trong từng bin:

\[
\operatorname{ECE}_{\mathrm{binary}}
=\sum_{b=1}^{B}\frac{|S_b|}{N}
\left|
\frac{1}{|S_b|}\sum_{i\in S_b}y_i
-
\frac{1}{|S_b|}\sum_{i\in S_b}p_i
\right|.
\]

Với ECE dạng top-label cho phân loại nhiều lớp, công thức thường dùng sai khác giữa accuracy và confidence trung bình trong từng bin. Cần ghi rõ biến thể ECE đang báo cáo. ECE dễ diễn giải nhưng phụ thuộc số bins và cách chia bins; các dự đoán gần ranh giới bins có thể bị xử lý khác nhau. ECE không phải proper scoring rule và không nên là chỉ số duy nhất để kết luận calibration.

### 9.6. Bảng phân biệt các metric

| Chỉ số | Câu hỏi chính | Có đánh giá calibration trực tiếp không? |
| --- | --- | --- |
| Accuracy | Nhãn dự đoán đúng bao nhiêu? | Không |
| Precision / Recall / F1 | Chất lượng quyết định lớp ở ngưỡng đã chọn? | Không |
| ROC-AUC | Mẫu dương có được xếp hạng cao hơn mẫu âm? | Không |
| PR-AUC | Khả năng xếp hạng lớp dương, nhất là lớp hiếm? | Không |
| Brier score | Xác suất dự đoán lệch khỏi nhãn bao nhiêu theo bình phương? | Có liên quan, nhưng còn phụ thuộc discrimination và prevalence |
| Log loss | Xác suất gán cho nhãn thật tốt đến đâu? | Có; phạt dự đoán tự tin sai |
| Reliability diagram | Tần suất thực tế có khớp xác suất theo nhóm? | Có, trực quan |
| ECE | Sai lệch calibration trung bình theo bins? | Có, nhưng nhạy với cách chia bins |

## 10. Chọn ngưỡng dự đoán sau calibration

Sau khi có xác suất, ta vẫn cần chọn ngưỡng để chuyển thành hành động. Ngưỡng 0,5 không phải lựa chọn bắt buộc. Nó chỉ có ý nghĩa trong một số giả định về chi phí và mục tiêu.

Giả sử:

- C_FP là chi phí dự đoán dương khi thực tế âm (false positive).
- C_FN là chi phí dự đoán âm khi thực tế dương (false negative).
- p là xác suất lớp dương đã được calibration.

Nếu quyết định dương có chi phí kỳ vọng C_FP(1-p), còn quyết định âm có chi phí kỳ vọng C_FN p, thì trong mô hình chi phí đơn giản ta chọn dương khi:

\[
C_{\mathrm{FP}}(1-p)<C_{\mathrm{FN}}p.
\]

Suy ra ngưỡng:

\[
\boxed{
p>\frac{C_{\mathrm{FP}}}
{C_{\mathrm{FP}}+C_{\mathrm{FN}}}.
}
\]

Ví dụ, nếu false positive tốn 4 đơn vị và false negative tốn 16 đơn vị:

\[
\tau=\frac{4}{4+16}=0{,}2.
\]

Hệ thống nên cân nhắc hành động dương khi xác suất vượt 0,2 trong mô hình chi phí giả định này. Nếu chi phí phụ thuộc từng khách hàng, có giới hạn nguồn lực hoặc can thiệp làm thay đổi kết quả, cần xây dựng chính sách quyết định chi tiết hơn.

Calibration giúp p có diễn giải tần suất, nhưng **không tự chọn ngưỡng tối ưu**. Ngưỡng cần được xác định theo chi phí, mục tiêu vận hành và đánh giá trên validation; test cuối chỉ dùng để báo cáo hiệu năng đã chốt.

## 11. Phân loại nhiều lớp và các tình huống đặc biệt

### 11.1. SVM nhiều lớp

SVM nhiều lớp thường được xây dựng từ nhiều bộ phân loại nhị phân, chẳng hạn one-vs-one hoặc one-vs-rest. Decision score nhiều lớp không mặc nhiên là vector xác suất; các score có thể có thang khác nhau và không nhất thiết cộng thành 1.

Calibration cho nhiều lớp cần tạo phân phối xác suất hợp lệ trên các lớp. `CalibratedClassifierCV` hỗ trợ phân loại nhiều lớp bằng cách calibration theo lớp và chuẩn hóa xác suất đầu ra. Cần kiểm tra xác suất từng lớp, đặc biệt với lớp hiếm.

### 11.2. Mất cân bằng lớp

Khi lớp dương hiếm, tập calibration cần có đủ ví dụ dương và âm để học ánh xạ. Nếu một fold không có đủ mẫu của lớp hiếm, calibration có thể không ổn định hoặc không thể fit. Dùng stratified split phù hợp; với dữ liệu nhóm/thời gian, phải cân bằng giữa ràng buộc không leakage và khả năng đại diện lớp.

Nếu dùng `class_weight` hoặc resampling, phân phối score và xác suất có thể thay đổi. Đặc biệt, resampling làm thay đổi tỷ lệ lớp so với triển khai; calibration cần dựa trên dữ liệu đại diện cho prevalence mà hệ thống sẽ gặp hoặc có hiệu chỉnh prior phù hợp. Không lấy tập đã oversample làm tập calibration đại diện nếu mục tiêu xác suất là cho quần thể thật.

### 11.3. Drift sau triển khai

Calibration phụ thuộc phân phối dữ liệu. Nếu tỷ lệ lớp, nguồn dữ liệu hoặc hành vi người dùng thay đổi, quan hệ giữa score và xác suất có thể trôi. Cần theo dõi reliability trên nhãn đến muộn, Brier/log loss theo thời gian và các phân khúc quan trọng. Chỉ cập nhật calibrator khi có dữ liệu nhãn đủ tin cậy và quy trình đánh giá lại rõ ràng.

## 12. Quy trình thực hành đề xuất

1. **Xác định mục tiêu đầu ra:** cần nhãn, thứ hạng hay xác suất để tính rủi ro/chi phí?
2. **Tạo baseline SVM:** chọn kernel, C, scale và đánh giá discrimination bằng validation/CV.
3. **Giữ tập đánh giá độc lập:** không dùng test để fit vectorizer, scaler, SVM hoặc calibrator.
4. **Calibration trong train:** dùng cross-validation trong `CalibratedClassifierCV` hoặc dành riêng calibration set độc lập.
5. **So sánh sigmoid và isotonic:** dùng cùng thiết kế CV; tránh chọn theo một lần test.
6. **Đánh giá đồng thời:** ROC-AUC/PR-AUC cho discrimination; Brier, log loss và reliability diagram cho xác suất.
7. **Chọn ngưỡng:** dựa trên chi phí sai, năng lực xử lý và mục tiêu nghiệp vụ trên validation.
8. **Kiểm tra phân khúc:** xem calibration theo lớp, thời gian, nguồn và nhóm quan trọng.
9. **Đóng băng pipeline:** lưu cả preprocessing, SVM và calibrator cùng phiên bản.
10. **Giám sát sau triển khai:** theo dõi drift và lên lịch đánh giá lại khi nhãn thực tế có sẵn.

### Calibration set riêng hay cross-validation?

| Cách làm | Ưu điểm | Điều cần cân nhắc |
| --- | --- | --- |
| Calibration set độc lập | Dễ giải thích, calibrator fit trên dự đoán của mô hình cố định | Phải dành một phần dữ liệu; mô hình cơ sở không được fit trên calibration set |
| CalibratedClassifierCV | Tận dụng dữ liệu qua out-of-fold predictions | Chi phí fit tăng; mỗi fold có estimator/calibrator riêng hoặc được kết hợp theo cấu hình |

Nếu dữ liệu ít, CV calibration thường tận dụng dữ liệu tốt hơn. Nếu dữ liệu lớn và có đủ calibration set đại diện, cách hold-out có thể đơn giản. Với chuỗi thời gian hoặc dữ liệu nhóm, splitter phải giữ đúng cấu trúc thời gian/nhóm để tránh rò rỉ.

## 13. Những lỗi thường gặp

| Lỗi | Vì sao sai? | Cách làm đúng |
| --- | --- | --- |
| Xem decision score 2,0 là xác suất 2,0 | Score không bị giới hạn trong [0,1] | Phân biệt decision_function và predict_proba |
| Cắt score vào [0,1] để tạo xác suất | Không học quan hệ score–tần suất | Dùng calibration có nhãn |
| Cho rằng score càng lớn luôn có xác suất cao như nhau giữa hai mô hình | Thang score phụ thuộc fit, kernel, C và preprocessing | Calibration riêng cho từng mô hình |
| Dùng cùng dữ liệu train để fit SVM rồi fit calibrator trên score in-sample | Score train quá lạc quan | Dùng out-of-fold hoặc calibration set độc lập |
| Fit scaler trên toàn bộ dữ liệu trước CV | Rò rỉ thống kê từ validation/test | Đặt scaler trong Pipeline bên trong calibrator |
| Dùng accuracy để kết luận xác suất tốt | Accuracy không đánh giá độ khớp xác suất | Dùng reliability diagram, Brier và log loss |
| Nghĩ ROC-AUC cao đồng nghĩa calibrated | AUC đo ranking, không đo xác suất | Báo cả discrimination và calibration |
| Dùng isotonic với rất ít dữ liệu | Dễ overfit do ánh xạ linh hoạt | Thử sigmoid và kiểm tra ổn định |
| Chọn sigmoid chỉ vì nó đơn giản | Quan hệ thực tế có thể không giống sigmoid | So sánh bằng validation và reliability |
| Mặc định ngưỡng 0,5 | Bỏ qua chi phí FP/FN và năng lực vận hành | Chọn ngưỡng theo chi phí/utility |
| Calibration trên dữ liệu đã oversample | Prevalence khác quần thể triển khai | Dùng calibration set đại diện hoặc hiệu chỉnh prior |
| Không theo dõi drift | Xác suất có thể mất độ tin cậy theo thời gian | Giám sát calibration khi nhãn thực tế đến |

## 14. Bài tập thực hành và tự đối chiếu

### Bài 1 — Đọc decision score

Một SVM nhị phân trả về decision score cho ba mẫu:

| Mẫu | Decision score |
| --- | ---: |
| A | -2,4 |
| B | 0,3 |
| C | 3,1 |

1. Mẫu nào nằm về phía lớp âm, mẫu nào nằm về phía lớp dương nếu quy ước score không âm là lớp dương?
2. Mẫu nào gần ranh giới hơn?
3. Có thể kết luận mẫu C có xác suất dương 99% không? Giải thích.

### Bài 2 — Nhận diện calibration

Một mô hình đưa 200 dự đoán vào vùng xác suất 0,7–0,8. Có 150 mẫu thực sự thuộc lớp dương.

1. Xác suất dự đoán trung bình xấp xỉ 0,75 có calibrated trong nhóm này không?
2. Nếu chỉ có 110 mẫu dương, mô hình đang có xu hướng gì?
3. Vì sao một nhóm đơn lẻ chưa đủ kết luận toàn bộ mô hình calibrated?

### Bài 3 — Chọn phương pháp calibration

Một bộ dữ liệu có 600 mẫu, trong đó lớp dương chiếm 10%. Hãy so sánh Platt scaling và isotonic regression:

1. Phương pháp nào nên thử đầu tiên và vì sao?
2. Cần kiểm tra điều gì nếu vẫn muốn dùng isotonic?
3. Vì sao phải dùng stratified CV hoặc cách chia phù hợp để tạo dự đoán out-of-fold?

### Bài 4 — Chọn metric đánh giá

Ghép chỉ số với câu hỏi:

1. Khả năng xếp hạng mẫu dương cao hơn mẫu âm.
2. Sai lệch bình phương giữa xác suất và nhãn 0/1.
3. Tổn thất lớn khi mô hình gán xác suất rất thấp cho lớp thực tế xảy ra.
4. Tỷ lệ dương quan sát được so với xác suất dự đoán theo nhóm.

Chọn từ: ROC-AUC, Brier score, log loss, reliability diagram.

### Bài 5 — Tính ngưỡng theo chi phí

Một hệ thống phát hiện gian lận có chi phí false positive là 3 đơn vị và false negative là 12 đơn vị. Giả sử xác suất đã calibrated và chi phí là hằng số:

1. Tính ngưỡng xác suất theo quy tắc chi phí kỳ vọng đơn giản.
2. Một giao dịch có xác suất gian lận 0,18. Hệ thống nên chọn hành động nào theo ngưỡng đó?
3. Nêu hai lý do thực tế có thể khiến ngưỡng cuối cùng khác ngưỡng tính tay.

### Bài 6 — Thiết kế pipeline tránh leakage

Một nhóm làm như sau:

1. Chuẩn hóa toàn bộ X.
2. Fit SVM trên 80% dữ liệu.
3. Lấy decision score của chính 80% train.
4. Fit sigmoid trên score train và nhãn train.
5. Báo cáo Brier score trên 20% test.

Hãy chỉ ra rủi ro trong quy trình và viết lại thiết kế dùng `CalibratedClassifierCV` với Pipeline. Nêu cách đánh giá cuối cùng.

<details>
<summary>Đáp án và gợi ý tự đối chiếu</summary>

**Bài 1.** A thuộc phía âm; B và C thuộc phía dương. B gần ranh giới nhất vì |0,3| nhỏ nhất. Không thể suy ra C có xác suất 99% từ score 3,1; cần calibration và đánh giá trên dữ liệu độc lập.

**Bài 2.** Tỷ lệ dương quan sát là 150/200 = 0,75, gần với xác suất trung bình 0,75 nên nhóm này có dấu hiệu calibration tốt. Nếu chỉ 110/200 = 0,55, mô hình over-confident trong vùng đó. Một nhóm chưa đủ vì calibration có thể tốt ở vùng này nhưng sai ở vùng khác; cần reliability diagram trên toàn dải và đủ mẫu.

**Bài 3.** Sigmoid/Platt là lựa chọn đầu tiên hợp lý với 600 mẫu và lớp dương chỉ 10% vì ít tham số hơn, thường ít overfit hơn isotonic. Nếu dùng isotonic, cần đủ mẫu dương/âm trong các fold và kiểm tra reliability, Brier/log loss ổn định. Stratified CV giúp phân bố lớp tương đối nhất quán; với nhóm/thời gian, phải dùng splitter giữ cấu trúc dữ liệu và bảo đảm mỗi fold có đủ lớp cần thiết.

**Bài 4.** (1) ROC-AUC. (2) Brier score. (3) Log loss. (4) Reliability diagram.

**Bài 5.** Ngưỡng = 3/(3+12) = 0,2. Với p=0,18, dự đoán âm theo quy tắc chi phí đơn giản. Ngưỡng thực tế có thể khác do chi phí không cố định, giới hạn năng lực điều tra, lợi ích can thiệp, prevalence thay đổi hoặc ràng buộc chính sách.

**Bài 6.** Chuẩn hóa toàn bộ X gây leakage; sigmoid fit trên score in-sample có thể học từ dự đoán quá lạc quan; nếu calibration và lựa chọn tham số dựa vào test sẽ làm test không còn độc lập. Chia train/test trước; tạo Pipeline gồm StandardScaler và SVC; đặt Pipeline trong CalibratedClassifierCV với stratified CV trên train; chọn cấu hình bằng CV trong train; đánh giá một lần trên test bằng classification metrics, ROC-AUC/PR-AUC, Brier, log loss và reliability diagram.

</details>

## Tổng kết

- **Decision score** của SVM là đầu ra của hàm quyết định. Dấu xác định phía phân lớp; độ lớn phản ánh vị trí tương đối theo thang score, không phải xác suất.
- **Probability calibration** học ánh xạ từ score sang xác suất để các nhóm dự đoán p có tần suất sự kiện gần p trên phân phối được đánh giá.
- **Platt scaling** dùng sigmoid, thường ổn định hơn với dữ liệu calibration vừa/nhỏ; **isotonic** linh hoạt hơn nhưng cần nhiều dữ liệu để tránh overfit.
- Dùng `CalibratedClassifierCV` hoặc calibration set độc lập; đặt preprocessing trong Pipeline và chỉ fit calibration trên dữ liệu train/out-of-fold.
- Đánh giá calibration bằng reliability diagram, Brier score và log loss; dùng ROC-AUC/PR-AUC để đánh giá discrimination. Accuracy không thay thế được các chỉ số xác suất.
- Xác suất đã calibration vẫn cần ngưỡng quyết định theo chi phí, năng lực vận hành và mục tiêu. Theo dõi drift vì calibration có thể thay đổi khi phân phối dữ liệu thay đổi.

SVM cung cấp một ranh giới và decision score hữu ích cho phân loại. Khi cần xác suất để định lượng rủi ro hoặc ra quyết định, hãy calibration trên dữ liệu phù hợp, đánh giá độc lập và giải thích rõ giới hạn của xác suất trong bối cảnh triển khai.
