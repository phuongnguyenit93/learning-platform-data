# Lựa chọn linear SVM cho dữ liệu thưa có số chiều lớn

## Mục tiêu bài học

Trong **AI_MACHINE_LEARNING**, ta chuyển bài toán thực tế thành bài toán tìm kiếm, suy luận hoặc học máy; chuẩn bị dữ liệu, xây dựng đặc trưng, huấn luyện và so sánh mô hình học máy cổ điển; sau đó phân tích sai số và khả năng khái quát hóa. Với dữ liệu văn bản, dữ liệu one-hot hoặc vector đặc trưng rất lớn nhưng mỗi mẫu chỉ có một phần nhỏ giá trị khác 0, **linear Support Vector Machine (linear SVM)** thường là một lựa chọn đáng cân nhắc.

Ví dụ, một bộ phân loại email có thể có hàng chục nghìn hoặc hàng trăm nghìn đặc trưng từ vựng. Mỗi email chỉ chứa một phần nhỏ từ trong toàn bộ từ điển, nên vector biểu diễn rất thưa. Một mô hình tuyến tính có thể học ranh giới phân loại trên không gian nhiều chiều mà không cần tính kernel phi tuyến tốn kém.

Bài học này tập trung vào cách lựa chọn linear SVM khi dữ liệu có dạng sparse và số chiều lớn. Sau bài học, bạn có thể:

1. Nhận biết cấu trúc dữ liệu thưa và lợi ích của biểu diễn sparse.
2. Giải thích biên phân loại, hinge loss, regularization và vai trò của tham số C.
3. Phân biệt LinearSVC với SVC(kernel="linear") và các mô hình tuyến tính khác.
4. Chọn chiến lược primal/dual phù hợp với số mẫu và số đặc trưng.
5. Xây pipeline xử lý sparse data mà không chuyển ma trận thành dense.
6. Đánh giá, điều chỉnh tham số và kiểm tra khả năng khái quát hóa.

## 1. Vì sao linear SVM phù hợp với dữ liệu thưa nhiều chiều?

### 1.1. Dữ liệu nhiều chiều nhưng ít giá trị khác 0

Một mẫu dữ liệu có thể được biểu diễn bằng vector:

\[
x_i=(x_{i1},x_{i2},\ldots,x_{id})\in\mathbb{R}^{d}.
\]

Nếu d rất lớn nhưng chỉ có một số ít thành phần khác 0, vector đó là **sparse (thưa)**. Ví dụ:

| Mẫu | từ "hoàn tiền" | từ "khuyến mãi" | từ "mật khẩu" | từ "xác minh" | từ "miễn phí" |
|---|---:|---:|---:|---:|---:|
| Email A | 1 | 0 | 0 | 1 | 0 |
| Email B | 0 | 1 | 1 | 0 | 1 |
| Email C | 0 | 0 | 1 | 1 | 0 |

Trong bài toán thực tế, từ điển có thể chứa hàng chục nghìn đặc trưng, nhưng mỗi văn bản chỉ kích hoạt một số nhỏ. Lưu cả các số 0 sẽ lãng phí bộ nhớ; ma trận sparse chỉ lưu tọa độ và giá trị khác 0.

Các ví dụ phổ biến:

- TF-IDF hoặc bag-of-words cho phân loại văn bản.
- One-hot encoding cho biến phân loại có nhiều mức.
- Vector đặc trưng từ log sự kiện hoặc hệ thống gợi ý.
- Ma trận tương tác người dùng–sản phẩm.

### 1.2. Ranh giới tuyến tính trong không gian nhiều chiều

Linear SVM tìm một siêu phẳng phân chia các lớp:

\[
f(x)=w^\top x+b.
\]

Với phân loại nhị phân, dự đoán theo dấu của điểm quyết định:

\[
\hat y=
\begin{cases}
+1,&f(x)\ge0,\\
-1,&f(x)<0.
\end{cases}
\]

Vector w xác định hướng của siêu phẳng; b xác định vị trí. Dù số chiều d có thể rất lớn, phép tính \(w^\top x\) trên vector sparse chỉ cần xử lý các thành phần khác 0:

\[
w^\top x=\sum_{j:x_j\ne0}w_jx_j.
\]

Nếu mỗi mẫu có trung bình s phần tử khác 0, phép nhân vô hướng có chi phí gần O(s), thay vì O(d). Đây là lý do mô hình tuyến tính có thể hoạt động hiệu quả với dữ liệu sparse nhiều chiều.

### 1.3. Vì sao không nhất thiết cần kernel?

Kernel SVM có thể tạo ranh giới phi tuyến thông qua hàm kernel, nhưng nhiều bài toán văn bản hoặc one-hot đã có biểu diễn rất giàu chiều. Trong không gian TF-IDF lớn, một ranh giới tuyến tính thường đã là baseline mạnh, dễ huấn luyện và dễ triển khai.

Linear SVM không tự mô hình hóa mọi quan hệ phi tuyến. Nếu tín hiệu phụ thuộc mạnh vào tương tác phức tạp giữa đặc trưng, có thể cần feature engineering, kernel hoặc mô hình khác. Tuy nhiên, nên bắt đầu bằng mô hình tuyến tính để có baseline hiệu quả, dễ kiểm soát và dễ so sánh.

## 2. Linear SVM học gì?

### 2.1. Margin và hinge loss

Với nhãn \(y_i\in\{-1,+1\}\), margin có dấu của mẫu i là:

\[
m_i=y_i(w^\top x_i+b).
\]

Nếu \(m_i\ge1\), mẫu nằm đúng phía và ngoài vùng margin; nếu \(m_i<1\), mẫu nằm trong margin hoặc bị phân loại sai. Hinge loss phạt các mẫu có margin nhỏ hơn 1:

\[
\ell_{\text{hinge}}(y_i,f(x_i))
=\max(0,1-y_if(x_i)).
\]

Squared hinge loss bình phương phần vi phạm:

\[
\ell_{\text{squared hinge}}
=\max(0,1-y_if(x_i))^2.
\]

Linear SVM cân bằng giữa margin rộng và lỗi trên dữ liệu huấn luyện. Một dạng mục tiêu thường gặp:

\[
\min_{w,b}\quad
\frac{1}{2}\lVert w\rVert_2^2
+C\sum_{i=1}^{N}\max(0,1-y_i(w^\top x_i+b)).
\]

Đây là dạng hinge loss minh họa. Với squared hinge, hạng loss được bình phương; cách chuẩn hóa tổng loss và xử lý intercept có thể khác theo implementation.

### 2.2. Ý nghĩa của C

Tham số **C** điều khiển mức phạt đối với lỗi/vi phạm margin so với độ lớn của w:

- C nhỏ: regularization mạnh hơn, ưu tiên w nhỏ và margin rộng; chấp nhận nhiều vi phạm hơn.
- C lớn: phạt lỗi mạnh hơn, cố gắng khớp dữ liệu huấn luyện hơn; có thể giảm bias nhưng tăng nguy cơ overfit.

Trong nhiều thư viện SVM, C là nghịch đảo của cường độ regularization. Không nên chọn C chỉ dựa trên accuracy train; hãy điều chỉnh trên validation hoặc cross-validation.

Thường thử C theo thang log, ví dụ:

\[
C\in\{10^{-3},10^{-2},10^{-1},1,10,100\}.
\]

Miền tìm kiếm thực tế phụ thuộc scale của đặc trưng, số mẫu, loss và mục tiêu metric. Nếu dữ liệu được chuẩn hóa khác đi, giá trị C phù hợp cũng có thể thay đổi.

### 2.3. Regularization L2 và L1

Regularization L2 phạt bình phương độ lớn trọng số:

\[
\Omega_2(w)=\frac{1}{2}\lVert w\rVert_2^2.
\]

Nó thường làm nhiều hệ số nhỏ đi nhưng không nhất thiết đưa chúng về đúng 0. Với dữ liệu nhiều chiều, L2 thường là lựa chọn ổn định khi nhiều đặc trưng cùng đóng góp tín hiệu nhỏ.

Regularization L1 phạt tổng trị tuyệt đối:

\[
\Omega_1(w)=\lVert w\rVert_1.
\]

L1 có thể tạo nghiệm sparse hơn ở cấp hệ số, tức là một số đặc trưng có trọng số bằng 0. Điều này có thể hữu ích khi cần chọn đặc trưng, nhưng việc tối ưu và hỗ trợ của estimator phụ thuộc tổ hợp penalty/loss/solver.

Trong scikit-learn, LinearSVC thường dùng penalty L2 và squared hinge mặc định. Nếu muốn L1, phải chọn cấu hình được LinearSVC hỗ trợ, chẳng hạn penalty="l1" với loss="squared_hinge" và solver phù hợp theo tài liệu phiên bản đang cài. Không giả định mọi tổ hợp penalty, loss và dual đều hợp lệ.

## 3. Vì sao chọn LinearSVC thay vì SVC với kernel tuyến tính?

### 3.1. Cùng ranh giới tuyến tính, khác cách huấn luyện

scikit-learn cung cấp hai estimator thường được so sánh:

- **LinearSVC:** dùng thư viện LIBLINEAR, được thiết kế cho bài toán phân loại tuyến tính; hỗ trợ dữ liệu sparse và thường phù hợp với số mẫu lớn hoặc số chiều cao.
- **SVC(kernel="linear"):** dùng thư viện LIBSVM, giải bài toán SVM kernel tổng quát với kernel tuyến tính. Dù ranh giới là tuyến tính, cách huấn luyện và chi phí khác LinearSVC.

Với số mẫu lớn, SVC có chi phí huấn luyện tăng ít nhất theo bậc hai của số mẫu trong nhiều trường hợp và có thể trở nên không thực tế. LinearSVC thường là lựa chọn khởi đầu tốt hơn cho phân loại tuyến tính trên dữ liệu lớn, sparse.

Không nên hiểu rằng LinearSVC luôn nhanh hơn ở mọi bộ dữ liệu. Kích thước N, số chiều d, số phần tử khác 0, cấu hình solver, phần cứng và cách chia batch đều ảnh hưởng hiệu năng. Hãy benchmark nếu thời gian là ràng buộc quan trọng.

### 3.2. Bảng lựa chọn nhanh

| Estimator | Khi nên cân nhắc | Lưu ý |
|---|---|---|
| LinearSVC | Dữ liệu sparse, nhiều chiều; cần mô hình tuyến tính hiệu quả | Trả decision score; không có predict_proba trực tiếp |
| SVC(kernel="linear") | Dữ liệu vừa/nhỏ; cần API SVC hoặc muốn so sánh solver | Huấn luyện có thể tốn kém khi N lớn |
| SGDClassifier(loss="hinge") | Dữ liệu rất lớn hoặc cần huấn luyện theo mini-batch/out-of-core | Cần điều chỉnh learning rate, regularization và số epoch |
| LogisticRegression | Cần xác suất tự nhiên hơn từ mô hình logistic hoặc muốn baseline tuyến tính khác | Vẫn cần calibration/đánh giá xác suất đúng cách |

LinearSVC thường giải đa lớp theo chiến lược one-vs-rest (OvR): huấn luyện một bộ phân loại cho mỗi lớp so với phần còn lại. Với bài toán đa lớp, cần đánh giá recall và confusion matrix từng lớp, đặc biệt khi số lượng lớp lệch nhau.

### 3.3. Decision score không phải xác suất

LinearSVC cung cấp `decision_function`, là điểm số có dấu thể hiện vị trí tương đối so với ranh giới. Giá trị lớn hơn thường thể hiện xu hướng nghiêng về lớp dương hơn; độ lớn không mặc nhiên là xác suất.

LinearSVC không cung cấp `predict_proba` trực tiếp. Nếu ứng dụng cần xác suất, có thể dùng calibration như `CalibratedClassifierCV` trên dữ liệu phù hợp. Không diễn giải decision score 2.5 là xác suất 95% hoặc so sánh độ lớn score giữa các mô hình khác nhau như thể chúng cùng thang đo.

## 4. Primal và dual: chọn cách tối ưu

### 4.1. Hai dạng bài toán

Trong dạng primal, thuật toán tối ưu trực tiếp các tham số của siêu phẳng, chủ yếu là vector w có d thành phần và intercept b. Dạng dual tối ưu các hệ số gắn với các mẫu huấn luyện, thường có N biến đối ngẫu.

Vì vậy, kích thước tương đối giữa N và d có thể ảnh hưởng lựa chọn:

- Nếu N lớn hơn nhiều so với d, dạng primal thường đáng thử.
- Nếu d lớn hơn nhiều so với N, dạng dual thường đáng thử.

Đây là quy tắc định hướng, không phải định lý rằng một dạng luôn nhanh hơn. Solver, loss, penalty, độ thưa và cấu trúc dữ liệu cũng quyết định chi phí.

### 4.2. Tham số dual trong LinearSVC

LinearSVC có tham số `dual` để chọn dạng tối ưu. Ở các phiên bản scikit-learn mới, `dual="auto"` có thể tự chọn dựa trên số mẫu, số đặc trưng và cấu hình loss/penalty. Với phiên bản cũ hơn, có thể cần đặt True hoặc False thủ công; một số tổ hợp không hỗ trợ cả hai.

Ví dụ:

```python
from sklearn.svm import LinearSVC

# Phiên bản scikit-learn hỗ trợ dual="auto".
model = LinearSVC(
    C=1.0,
    loss="squared_hinge",
    penalty="l2",
    dual="auto",
    max_iter=5000,
    random_state=42,
)
```

Nếu gặp lỗi tham số hoặc cảnh báo cấu hình, kiểm tra phiên bản scikit-learn và bảng tương thích của LinearSVC. Không nên ép dual=True/False chỉ vì số chiều cao mà chưa xem cấu hình estimator và benchmark.

### 4.3. Theo dõi hội tụ

LinearSVC dùng solver tối ưu lặp. Nếu số vòng lặp không đủ, mô hình có thể phát cảnh báo chưa hội tụ:

- Tăng `max_iter` khi có lý do và theo dõi thời gian.
- Điều chỉnh `tol` để kiểm soát độ chính xác điều kiện dừng.
- Kiểm tra scale và chất lượng đặc trưng.
- Tìm C bằng validation; C quá lớn có thể làm tối ưu khó hơn.

Không bỏ qua cảnh báo hội tụ rồi coi metric là kết quả ổn định. Ghi lại cấu hình, số vòng lặp và cảnh báo khi so sánh các mô hình.

## 5. Giữ dữ liệu sparse trong toàn bộ pipeline

### 5.1. CSR và thao tác trên ma trận thưa

SciPy cung cấp các định dạng sparse như CSR (Compressed Sparse Row), CSC (Compressed Sparse Column) và COO. CSR thường phù hợp cho phép toán theo hàng và được nhiều estimator scikit-learn khuyến nghị cho đầu vào sparse.

Một ma trận dense N × d lưu gần N·d phần tử. Nếu N = 20.000, d = 100.000 và dùng float64, riêng mảng giá trị dense cần xấp xỉ:

\[
20.000\times100.000\times8
=16.000.000.000\text{ byte}\approx16\text{ GB}.
\]

Chưa tính bản sao, biến trung gian và bộ nhớ của tiến trình. Nếu mật độ chỉ 0,1%, CSR lưu giá trị khác 0 cùng chỉ số và con trỏ hàng, có thể tiết kiệm bộ nhớ rất lớn.

Không gọi `toarray()` hoặc `todense()` trên ma trận lớn chỉ để đưa vào mô hình. Một thao tác chuyển dense có thể làm hết bộ nhớ ngay cả khi dữ liệu sparse ban đầu rất nhỏ.

### 5.2. Chuẩn hóa mà không làm mất tính thưa

Chuẩn hóa có thể quan trọng với SVM vì khoảng cách/độ lớn đặc trưng ảnh hưởng regularization. Tuy nhiên, phép trừ trung bình theo từng cột thường biến các số 0 thành giá trị khác 0 và làm ma trận dense.

Các lựa chọn phù hợp:

- Với TF-IDF, `TfidfVectorizer` mặc định chuẩn hóa vector tài liệu theo L2; thường là baseline hợp lý cho văn bản.
- Với dữ liệu sparse số, `StandardScaler(with_mean=False)` giữ được số 0.
- `MaxAbsScaler` chia từng đặc trưng theo giá trị tuyệt đối lớn nhất và hỗ trợ sparse.
- Có thể dùng `Normalizer(norm="l2")` nếu ý nghĩa bài toán phù hợp chuẩn hóa từng mẫu theo độ dài vector.

Không áp dụng chuẩn hóa một cách máy móc. Với one-hot, TF-IDF hoặc count data, lựa chọn scaling cần phù hợp ý nghĩa đặc trưng và metric đánh giá.

### 5.3. Tiền xử lý phải nằm trong Pipeline

Nếu học từ vựng, IDF, mean, scale hoặc lựa chọn đặc trưng trên toàn bộ dữ liệu trước khi chia train/test, thông tin từ tập đánh giá có thể rò rỉ vào mô hình. Đặt vectorizer và scaler bên trong `Pipeline` để mỗi fold chỉ fit các phép biến đổi trên phần train của fold.

Đặc biệt với văn bản, từ điển và IDF phải được học từ tập train. Dữ liệu validation/test chỉ được transform bằng vocabulary và IDF đã fit, không được tham gia tạo chúng.

## 6. Xây dựng pipeline linear SVM cho dữ liệu văn bản

### 6.1. TF-IDF và LinearSVC

TF-IDF chuyển văn bản thành ma trận sparse:

- Term frequency phản ánh mức xuất hiện của từ trong tài liệu.
- Inverse document frequency giảm trọng số từ xuất hiện ở nhiều tài liệu.
- N-gram có thể giữ lại cụm từ như “không hài lòng” thay vì chỉ tách thành hai từ riêng.

Ví dụ pipeline:

```python
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.pipeline import Pipeline
from sklearn.svm import LinearSVC

text_svm = Pipeline([
    (
        "tfidf",
        TfidfVectorizer(
            ngram_range=(1, 2),
            min_df=2,
            max_features=200_000,
            sublinear_tf=True,
        ),
    ),
    (
        "classifier",
        LinearSVC(
            C=1.0,
            class_weight="balanced",
            dual="auto",
            max_iter=5000,
            random_state=42,
        ),
    ),
])
```

TF-IDF tạo ma trận sparse; LinearSVC xử lý trực tiếp ma trận này. Cấu hình `class_weight="balanced"` hữu ích khi lớp lệch, nhưng không mặc định là tối ưu. Nên so sánh với `class_weight=None` và các metric phù hợp trên validation.

### 6.2. Điều chỉnh C và class weight bằng cross-validation

Ví dụ dữ liệu văn bản có sẵn trong `texts` và nhãn nhị phân 0/1 trong `y`. Chia test riêng, sau đó dùng GridSearchCV trên train:

```python
from sklearn.model_selection import (
    GridSearchCV,
    StratifiedKFold,
    train_test_split,
)

X_train, X_test, y_train, y_test = train_test_split(
    texts,
    y,
    test_size=0.20,
    stratify=y,
    random_state=42,
)

cv = StratifiedKFold(
    n_splits=5,
    shuffle=True,
    random_state=42,
)

param_grid = {
    "tfidf__min_df": [2, 5],
    "classifier__C": [0.01, 0.1, 1.0, 10.0],
    "classifier__class_weight": [None, "balanced"],
}

search = GridSearchCV(
    estimator=text_svm,
    param_grid=param_grid,
    scoring="f1_macro",
    cv=cv,
    n_jobs=-1,
    refit=True,
)
search.fit(X_train, y_train)

print("Best parameters:", search.best_params_)
print("Best CV score:", search.best_score_)
```

`texts` và `y` là dữ liệu đầu vào của ứng dụng, mỗi phần tử văn bản phải tương ứng đúng một nhãn. Nếu lớp thiểu số có ít hơn số fold, StratifiedKFold có thể không chia được đủ mẫu; giảm số fold hoặc thu thập thêm dữ liệu. Không dùng test để chọn C, min_df hay class weight.

Vì vectorizer nằm trong Pipeline, vocabulary và IDF được fit lại bên trong từng fold. Đây là cách tránh leakage từ bước biểu diễn văn bản.

### 6.3. Đánh giá trên test

Sau khi chọn cấu hình bằng cross-validation, đánh giá mô hình tốt nhất trên test:

```python
from sklearn.metrics import (
    average_precision_score,
    classification_report,
    confusion_matrix,
)

best_model = search.best_estimator_
test_predictions = best_model.predict(X_test)
test_scores = best_model.decision_function(X_test)

print(classification_report(
    y_test,
    test_predictions,
    digits=3,
    zero_division=0,
))
print("Confusion matrix:")
print(confusion_matrix(y_test, test_predictions, labels=[0, 1]))
print(
    "Average precision:",
    average_precision_score(y_test, test_scores),
)
```

Với nhãn 0/1, decision score của lớp 1 được dùng để tính Average Precision. Báo cáo thêm precision, recall, F1 theo lớp và confusion matrix; không chỉ báo cáo accuracy. Nếu lớp dương không phải nhãn có thứ tự cao hơn trong một bài toán dùng nhãn chuỗi, cần xác định đúng chiều của decision score trước khi tính AP.

## 7. Tuning và đánh giá có kiểm soát

### 7.1. Chọn metric theo mục tiêu

Nếu dữ liệu lệch lớp:

- Macro F1 cho mỗi lớp trọng số ngang nhau trong phép tổng hợp.
- F1 của lớp dương tập trung vào precision và recall của lớp cần phát hiện.
- Average Precision phù hợp để đánh giá thứ tự xếp hạng lớp dương trên nhiều ngưỡng.
- Balanced accuracy xem recall trung bình các lớp.
- Confusion matrix giúp quy đổi sai lầm thành số trường hợp thực tế.

Không có một metric tốt nhất cho mọi tình huống. Nếu bỏ sót lớp dương có chi phí cao, recall có thể là ràng buộc; nếu cảnh báo giả gây tốn nhân lực, precision hoặc số FP cũng phải được kiểm soát.

### 7.2. Điều chỉnh ngưỡng từ decision score

LinearSVC mặc định dự đoán theo ranh giới score bằng 0. Có thể thay ngưỡng để thay đổi precision/recall:

\[
\hat y=
\begin{cases}
1,&f(x)\ge t,\\
0,&f(x)<t.
\end{cases}
\]

Ngưỡng t phải được chọn trên validation hoặc bằng cross-validation phù hợp. Không chọn ngưỡng trên test rồi báo cáo kết quả trên chính test. Vì decision score không phải xác suất, không dùng trực tiếp công thức ngưỡng chi phí dựa trên xác suất nếu chưa calibration.

### 7.3. Calibration nếu cần xác suất

Nếu hệ thống cần xác suất để xếp hạng rủi ro hoặc quyết định theo chi phí, dùng phương pháp calibration trên dữ liệu không dùng để fit base estimator trong cùng fold, ví dụ `CalibratedClassifierCV`. Cần bảo đảm cách chia fold phù hợp nhóm/thời gian và không dùng test để fit calibrator.

### 7.4. Chia tập đúng theo cấu trúc dữ liệu

Stratified split phù hợp khi các mẫu độc lập và tỷ lệ lớp cần được giữ gần nhau. Nếu nhiều văn bản thuộc cùng người dùng, khách hàng hoặc cuộc hội thoại, cần cân nhắc GroupKFold/StratifiedGroupKFold để tránh cùng thực thể xuất hiện ở cả train và test.

Với dữ liệu theo thời gian, chia train ở giai đoạn trước, validation ở giai đoạn sau và test ở giai đoạn mới hơn. Không để thông tin tương lai hoặc các phiên bản gần trùng của cùng bản ghi lọt vào train và test.

## 8. Khi nào linear SVM không phải lựa chọn phù hợp?

Linear SVM là baseline mạnh nhưng có giới hạn:

- Nếu ranh giới thực sự phi tuyến và feature engineering không đủ, mô hình tuyến tính có thể underfit.
- Nếu dữ liệu chứa nhiều nhãn sai hoặc đặc trưng nhiễu, C lớn có thể khiến mô hình cố khớp nhiễu.
- Nếu cần xác suất trực tiếp, LinearSVC cần thêm calibration.
- Nếu dữ liệu cực lớn và cập nhật liên tục theo luồng, SGDClassifier với hinge loss hoặc phương pháp incremental có thể phù hợp hơn.
- Nếu dữ liệu có quan hệ cấu trúc phức tạp (ảnh, âm thanh, ngôn ngữ tự nhiên thô), biểu diễn đặc trưng có thể quan trọng hơn việc chỉ thay estimator.

Có thể thử kernel SVM trên tập con để kiểm tra liệu ranh giới phi tuyến có cải thiện đáng kể hay không. Nếu số mẫu lớn, cần cân nhắc chi phí và không mặc định đưa SVC kernel vào toàn bộ tập.

## 9. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách xử lý |
|---|---|---|
| Chuyển ma trận sparse sang dense | Tốn bộ nhớ, có thể hết RAM | Giữ CSR/sparse từ vectorizer tới estimator |
| Chuẩn hóa bằng cách trừ mean trên sparse | Ma trận có thể trở thành dense | Dùng TF-IDF normalization, MaxAbsScaler hoặc StandardScaler(with_mean=False) |
| Fit TF-IDF trên toàn bộ dữ liệu | Leakage từ validation/test | Đặt vectorizer trong Pipeline |
| Chọn C theo training accuracy | Dễ overfit | Dùng cross-validation và metric mục tiêu |
| Chỉ xem accuracy với lớp lệch | Bỏ sót hiệu năng lớp thiểu số | Báo cáo macro F1, recall, AP và confusion matrix |
| Chọn SVC(kernel="linear") cho N rất lớn mà không benchmark | Huấn luyện có thể rất chậm | Thử LinearSVC làm baseline |
| Bỏ qua cảnh báo hội tụ | Hệ số và metric có thể chưa ổn định | Kiểm tra max_iter, tol, scale và C |
| Xem decision score như xác suất | Diễn giải rủi ro sai | Calibration nếu thật sự cần xác suất |
| Chọn ngưỡng trên test | Metric test bị lạc quan | Chọn ngưỡng trên validation |
| Chia ngẫu nhiên khi có nhóm/thời gian | Leakage giữa train và test | Group split hoặc time split phù hợp |

## 10. Quy trình lựa chọn linear SVM

1. Kiểm tra N, d, số phần tử khác 0 trung bình mỗi mẫu và tỷ lệ lớp.
2. Xác định metric, chi phí FP/FN và yêu cầu xác suất hay chỉ cần nhãn/điểm xếp hạng.
3. Giữ biểu diễn sparse; chọn CSR khi phù hợp.
4. Tạo baseline LinearSVC với loss/penalty mặc định và C ban đầu.
5. Đặt tiền xử lý trong Pipeline; với văn bản, bắt đầu bằng TF-IDF.
6. Điều chỉnh C, class weight, n-gram và ngưỡng bằng validation/cross-validation.
7. Kiểm tra hội tụ, thời gian fit, latency dự đoán, bộ nhớ và metric theo lớp.
8. So sánh với LogisticRegression hoặc SGDClassifier nếu cần baseline khác.
9. Đánh giá cuối trên test độc lập; lưu cấu hình và phiên bản thư viện để tái lập.

Một linear SVM phù hợp không chỉ là mô hình có F1 cao nhất. Nó phải đáp ứng giới hạn bộ nhớ, thời gian huấn luyện, latency và chi phí sai lầm trong môi trường triển khai.

## 11. Bài tập tự luyện

**Bài 1 — Sparse representation.** Một ma trận có 30.000 mẫu và 80.000 đặc trưng, mật độ 0,2%. Ước tính số phần tử khác 0. Vì sao lưu CSR có lợi hơn dense?

**Bài 2 — Chi phí phép nhân.** Một vector có 50.000 chiều nhưng chỉ 120 phần tử khác 0. Khi tính \(w^\top x\), có thể bỏ qua bao nhiêu thành phần bằng 0?

**Bài 3 — Margin.** Với \(y=+1\) và \(f(x)=1,4\), hinge loss bằng bao nhiêu? Với \(f(x)=0,6\), hinge loss bằng bao nhiêu?

**Bài 4 — Vai trò C.** Mô hình có training score tăng khi C tăng nhưng validation F1 giảm. Giải thích hiện tượng và hướng điều chỉnh.

**Bài 5 — LinearSVC hay SVC?** Bạn có 500.000 email, mỗi email biểu diễn bằng TF-IDF 100.000 chiều. Nêu lý do nên thử LinearSVC trước SVC(kernel="linear").

**Bài 6 — Primal và dual.** Tập dữ liệu có 2.000 mẫu và 100.000 đặc trưng. Dạng dual là hướng đáng thử theo quy tắc kinh nghiệm nào? Vì sao vẫn cần benchmark?

**Bài 7 — Leakage.** Một nhóm fit TfidfVectorizer trên toàn bộ văn bản trước khi chia train/test. Nêu vấn đề và cách tổ chức lại pipeline.

**Bài 8 — Decision score.** LinearSVC trả decision score 1,7 cho một mẫu. Có thể kết luận xác suất thuộc lớp dương là 91% không? Cần làm gì nếu ứng dụng cần xác suất?

<details>
<summary>Gợi ý đáp án — mở sau khi tự giải</summary>

1. Số phần tử khác 0 xấp xỉ \(30.000\times80.000\times0,002=4.800.000\). CSR lưu giá trị khác 0 và chỉ số thay vì lưu 2,4 tỷ phần tử dense.
2. Chỉ 120 thành phần đóng góp vào tích vô hướng; có thể bỏ qua 49.880 thành phần bằng 0.
3. Với y = +1, margin là f(x). Hinge loss tại 1,4 là max(0, 1 - 1,4) = 0; tại 0,6 là 0,4.
4. C lớn làm phạt lỗi mạnh hơn, mô hình khớp train hơn nhưng có thể overfit. Thử C nhỏ hơn, kiểm tra regularization và chọn bằng cross-validation.
5. LinearSVC được thiết kế cho phân loại tuyến tính hiệu quả, hỗ trợ sparse và thường phù hợp dữ liệu lớn; SVC dùng LIBSVM, chi phí huấn luyện có thể tăng rất nhanh theo N.
6. d lớn hơn N nhiều nên dual là hướng đáng thử theo heuristic. Tuy nhiên loss, penalty, solver, độ thưa và phiên bản thư viện ảnh hưởng lựa chọn; dùng dual="auto" nếu hỗ trợ và đo thực tế.
7. Vocabulary và IDF đã nhìn thấy văn bản validation/test, gây leakage. Đặt TfidfVectorizer trong Pipeline và fit pipeline chỉ trên train hoặc train fold.
8. Không. Decision score không phải xác suất. Nếu cần xác suất, dùng calibration bằng dữ liệu riêng hoặc cross-validation phù hợp, sau đó đánh giá calibration trên tập độc lập.

</details>

## 12. Tổng kết

Linear SVM phù hợp để thử trên dữ liệu sparse nhiều chiều vì ranh giới tuyến tính chỉ cần một tích vô hướng; với vector thưa, phép tính có thể tận dụng số phần tử khác 0 thay vì quét toàn bộ không gian đặc trưng. Trong scikit-learn, LinearSVC thường là lựa chọn thực tế cho bài toán tuyến tính lớn, trong khi SVC(kernel="linear") có thể tốn kém hơn khi số mẫu tăng.

Để xây mô hình đáng tin cậy, cần hiểu margin, hinge loss, regularization và C; chọn primal/dual theo cấu hình và benchmark; giữ ma trận sparse trong pipeline; tránh centering làm dense; và fit vectorizer/scaler chỉ trên train. Đánh giá bằng metric phù hợp, kiểm tra hội tụ, điều chỉnh ngưỡng trên validation và calibration nếu cần xác suất.

Linear SVM không thay thế việc xây dựng biểu diễn dữ liệu tốt. Khi đặc trưng có ý nghĩa, pipeline không rò rỉ và phép đánh giá phản ánh môi trường triển khai, mô hình tuyến tính có thể đem lại hiệu năng tốt với chi phí tính toán và vận hành hợp lý.
