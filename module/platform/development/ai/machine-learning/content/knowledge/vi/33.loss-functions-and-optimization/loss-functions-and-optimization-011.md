# Phân biệt học trực tuyến với suy luận trực tuyến và cập nhật mô hình tăng dần bằng partial_fit theo mẫu hoặc lô nhỏ

Một hệ thống học máy có thể nhận dữ liệu mới liên tục, nhưng điều đó không có nghĩa mô hình phải được huấn luyện lại sau mỗi request. Có hệ thống chỉ cần trả dự đoán ngay khi người dùng gửi yêu cầu; có hệ thống phải cập nhật tham số khi nhãn mới xuất hiện; và có hệ thống kết hợp cả hai.

**Suy luận trực tuyến (online inference)** là tạo dự đoán theo từng request hoặc luồng request đang đến. **Học trực tuyến (online learning)** là cập nhật mô hình dần dần khi dữ liệu mới được quan sát. Trong scikit-learn, một số estimator hỗ trợ phương thức partial_fit, cho phép cập nhật trạng thái đã học từ một mẫu hoặc một lô nhỏ mà không phải huấn luyện lại từ đầu trên toàn bộ lịch sử.

Bài học thuộc chương **Hàm mục tiêu và tối ưu** của module **AI_MACHINE_LEARNING**. Module hướng dẫn chuyển bài toán thực tế thành bài toán tìm kiếm, suy luận hoặc học máy; chuẩn bị dữ liệu, xây dựng đặc trưng, huấn luyện và so sánh mô hình học máy cổ điển, phân tích sai số và khả năng khái quát hóa. Bài này tập trung vào cách vận hành mô hình theo luồng dữ liệu, phân biệt dự đoán với cập nhật tham số và sử dụng partial_fit an toàn.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt online inference, online learning, batch training và incremental learning.
2. Mô tả vòng đời một request suy luận trực tuyến và một lần cập nhật mô hình.
3. Giải thích sự khác nhau giữa fit và partial_fit trong các estimator hỗ trợ học tăng dần.
4. Cập nhật estimator theo từng mẫu hoặc mini-batch và hiểu yêu cầu về shape của dữ liệu.
5. Khởi tạo lớp, feature schema và preprocessing ổn định cho luồng dữ liệu.
6. Đánh giá mô hình theo kiểu test-then-train/prequential mà không dùng nhãn tương lai.
7. Nhận diện label delay, concept drift, data leakage và các lỗi khi cập nhật liên tục.
8. Lưu, phiên bản hóa, giám sát và rollback mô hình sau cập nhật.
9. Thiết kế quy trình chọn kích thước batch, learning rate và tần suất cập nhật.
10. Xây dựng ví dụ Python với SGDClassifier.partial_fit cho cập nhật theo mẫu và theo lô nhỏ.

## 2. Ba khái niệm cần tách biệt

| Khái niệm | Hoạt động chính | Có cập nhật tham số mô hình không? |
| --- | --- | --- |
| Online inference | Nhận request và trả dự đoán ngay | Không nhất thiết |
| Online learning | Tiếp nhận dữ liệu/nhãn mới và cập nhật trạng thái đã học | Có |
| Batch/offline training | Huấn luyện theo đợt trên tập dữ liệu đã chuẩn bị | Có, thường tạo phiên bản mô hình mới |

Một API có thể suy luận trực tuyến bằng mô hình đã huấn luyện offline. Ngược lại, một pipeline có thể học tăng dần từ stream nhưng chỉ phục vụ dự đoán theo lô vào cuối mỗi giờ. Hai khái niệm mô tả hai phần khác nhau của hệ thống.

partial_fit là một API cho một số estimator hỗ trợ cập nhật tăng dần. Nó không phải tên gọi chung cho mọi thuật toán online learning và không biến mọi mô hình scikit-learn thành mô hình có thể học từ stream.

## 3. Batch training, online inference và online learning

### 3.1. Batch/offline training

Quy trình batch thường gồm:

1. Thu thập dữ liệu trong một khoảng thời gian.
2. Làm sạch, tạo feature và nhãn.
3. Chia train/validation/test.
4. Huấn luyện mô hình trên tập train.
5. Chọn cấu hình bằng validation.
6. Đánh giá trên test và phát hành phiên bản mô hình.

Ưu điểm là dễ tái lập, kiểm thử và so sánh. Hạn chế là mô hình có thể chậm thích nghi khi phân phối dữ liệu thay đổi nhanh hoặc dữ liệu mới đến liên tục.

### 3.2. Online inference

Online inference xử lý request độc lập hoặc gần độc lập:

1. Nhận dữ liệu đầu vào.
2. Kiểm tra schema và tính hợp lệ.
3. Áp dụng preprocessing đã được fit.
4. Gọi predict, predict_proba hoặc phương thức suy luận tương ứng.
5. Trả kết quả trong giới hạn latency.
6. Ghi log cần thiết để giám sát và đánh giá sau này.

Trong bước này, mô hình có thể hoàn toàn bất biến. Ghi nhận request hoặc dự đoán không đồng nghĩa với việc tham số đã được cập nhật.

### 3.3. Online learning

Online learning tiếp nhận các ví dụ mới theo thứ tự thời gian. Khi nhãn của một ví dụ đã sẵn sàng, hệ thống có thể cập nhật mô hình bằng ví dụ đó hoặc bằng một lô nhỏ.

Luồng khái quát:

1. Nhận x_t và dự đoán bằng mô hình hiện tại.
2. Lưu dự đoán cùng phiên bản mô hình.
3. Khi nhãn y_t xuất hiện, đánh giá dự đoán trước đó.
4. Cập nhật mô hình bằng cặp (x_t, y_t).
5. Theo dõi chất lượng và phát hành trạng thái mới theo chính sách.

Thứ tự này giúp tránh đánh giá dự đoán trên chính nhãn đã được dùng để cập nhật mô hình.

## 4. Kiến trúc một hệ thống học trực tuyến

Một kiến trúc đơn giản có thể có các thành phần:

~~~mermaid
flowchart LR
    A[Event hoặc request mới] --> B[Validate schema]
    B --> C[Feature transform]
    C --> D[Model hiện tại]
    D --> E[Dự đoán]
    E --> F[Log prediction và model version]
    A --> G[Label đến sau]
    F --> H[Join prediction với label]
    G --> H
    H --> I[Prequential metrics]
    H --> J[Incremental update]
    J --> K[Candidate model state]
    K --> L[Monitor và promote]
    L --> D
~~~

Trong thực tế, các thành phần có thể nằm ở nhiều service hoặc hàng đợi khác nhau. Điều quan trọng là lưu được liên kết giữa input, prediction, nhãn đến sau và phiên bản mô hình đã tạo dự đoán.

## 5. fit và partial_fit

### 5.1. fit

fit(X, y) thường huấn luyện estimator trên tập dữ liệu được truyền vào. Với nhiều estimator, gọi fit lần nữa sẽ khởi tạo lại quá trình học hoặc thay thế trạng thái đã học theo quy tắc của estimator.

fit phù hợp khi:

- Huấn luyện mô hình mới từ dataset đã chuẩn bị.
- Thực hiện train lại định kỳ.
- So sánh cấu hình trên train/validation.
- Dữ liệu đủ nhỏ để xử lý theo một đợt.

### 5.2. partial_fit

partial_fit(X_batch, y_batch) cập nhật trạng thái đã học bằng phần dữ liệu được truyền vào, nếu estimator hỗ trợ incremental learning.

Với nhiều estimator dựa trên stochastic optimization, mỗi lần gọi partial_fit thực hiện một lượt duyệt (one pass/epoch) trên batch được truyền vào; bên trong estimator có thể cập nhật tham số qua từng mẫu. Gọi lặp lại với các batch tiếp theo sẽ tiếp tục học từ trạng thái trước đó.

Điểm quan trọng:

- partial_fit không tự lưu hoặc truy xuất stream; ứng dụng phải quản lý dữ liệu đến.
- Không phải estimator nào cũng hỗ trợ phương thức này.
- Cách cập nhật chính xác phụ thuộc estimator và phiên bản thư viện.
- Không nên giả định gọi partial_fit nhiều lần tương đương với fit trên toàn bộ dữ liệu được ghép lại; thứ tự, learning rate và số lượt lặp có thể làm kết quả khác nhau.

### 5.3. Khi nào dùng phương thức nào?

| Tình huống | Cách tiếp cận phù hợp |
| --- | --- |
| Dataset tĩnh, huấn luyện theo đợt | fit |
| Dữ liệu mới đến liên tục và estimator hỗ trợ incremental | partial_fit |
| Cần tái huấn luyện trên lịch sử đã lưu | fit trên dataset được tái tạo |
| Cần so sánh online update với mô hình ổn định | Duy trì candidate model và baseline model riêng |

Không chọn partial_fit chỉ vì dữ liệu lớn. Có thể dùng batch training, distributed training hoặc huấn luyện theo cửa sổ nếu chúng đáp ứng yêu cầu latency và vận hành tốt hơn.

## 6. Cách partial_fit cập nhật trạng thái

Với một mô hình tuyến tính, dự đoán có thể dựa trên:

\[
f_\theta(x)=w^\top x+b.
\]

Một thuật toán tối ưu theo gradient cập nhật tham số dựa trên gradient của loss:

\[
\theta_{t+1}=\theta_t-\eta_t\nabla_\theta
\ell(y_t,f_{\theta_t}(x_t)),
\]

trong đó \(\eta_t\) là learning rate tại bước t.

Đây là trực giác cho một số thuật toán stochastic optimization, không phải công thức nội bộ chung cho mọi estimator có partial_fit. Một estimator Bayes tăng dần có thể cập nhật thống kê đủ, còn clustering hoặc dimensionality reduction có quy tắc cập nhật khác.

partial_fit thường giữ trạng thái đã học như hệ số, bộ đếm, thống kê hoặc cấu trúc nội bộ, rồi cập nhật chúng khi nhận batch tiếp theo.

## 7. Các estimator scikit-learn hỗ trợ học tăng dần

Một số estimator phổ biến có partial_fit gồm:

- SGDClassifier, SGDRegressor.
- Perceptron.
- PassiveAggressiveClassifier, PassiveAggressiveRegressor.
- MultinomialNB, BernoulliNB, GaussianNB.
- MLPClassifier, MLPRegressor.
- MiniBatchKMeans.
- IncrementalPCA.
- Một số bộ tiền xử lý như StandardScaler.

Danh sách và hành vi có thể thay đổi theo phiên bản scikit-learn. Cần kiểm tra API của estimator cụ thể trước khi thiết kế pipeline.

Không phải mọi đối tượng trong sklearn.pipeline.Pipeline đều có thể cập nhật từng phần. Nếu một bước tiền xử lý hoặc estimator không hỗ trợ partial_fit, pipeline không thể tự làm cho bước đó trở thành incremental.

## 8. Cập nhật theo từng mẫu và theo mini-batch

### 8.1. Theo từng mẫu (single-sample)

Giả sử ứng dụng đã nhận một vector feature x_one và nhãn tương ứng y_value. Mỗi lần có một cặp (x_t, y_t), ứng dụng gọi:

~~~python
X_one = x_one.reshape(1, -1)
y_one_array = np.asarray([y_value])

model.partial_fit(X_one, y_one_array)
~~~

X_one phải có shape (1, n_features), còn y_one có một phần tử. Không truyền vector một chiều làm X nếu estimator yêu cầu ma trận hai chiều.

Ưu điểm:

- Có thể cập nhật ngay khi nhãn đến.
- Độ trễ cập nhật thấp.
- Phù hợp với luồng event tốc độ vừa phải.

Hạn chế:

- Chi phí gọi hàm và ghi trạng thái có thể lớn.
- Gradient theo một mẫu có phương sai cao.
- Khó tận dụng vectorization và phần cứng hiệu quả.

### 8.2. Theo mini-batch

Một lô nhỏ gồm nhiều mẫu:

\[
X_B\in\mathbb{R}^{B\times d},\qquad
y_B\in\mathbb{R}^{B},
\]

trong đó B là batch size và d là số feature.

Mini-batch giúp cân bằng độ trễ cập nhật với hiệu quả tính toán. Batch quá nhỏ có thể làm gradient nhiễu; batch quá lớn làm tăng độ trễ và giảm tính kịp thời khi dữ liệu thay đổi.

### 8.3. Chọn batch size

Batch size phụ thuộc:

- Tốc độ dữ liệu đến.
- Độ trễ tối đa cho phép từ lúc có nhãn đến lúc mô hình được cập nhật.
- Bộ nhớ và khả năng vectorization.
- Độ nhiễu của gradient.
- Mức độ drift trong khoảng thời gian gom batch.

Không có batch size tối ưu phổ quát. Nên thử một vài giá trị trên validation theo thời gian và đo cả chất lượng lẫn độ trễ cập nhật.

## 9. Khởi tạo lớp và trạng thái mô hình

Với một số classifier hỗ trợ partial_fit, lần gọi đầu tiên cần biết toàn bộ tập lớp có thể xuất hiện:

~~~python
classes = np.array([0, 1, 2])
classifier.partial_fit(X_initial, y_initial, classes=classes)
~~~

Sau lần đầu, các lần gọi tiếp theo thường không cần truyền classes nữa.

Điều này quan trọng khi batch đầu tiên không chứa tất cả lớp. Ví dụ, một luồng gian lận có thể không có positive trong vài batch đầu, nhưng mô hình vẫn phải biết lớp 1 là lớp hợp lệ.

Đối với regression hoặc estimator khác, quy tắc khởi tạo có thể khác. Hãy đọc tài liệu của estimator, không áp dụng tham số classes cho mọi phương thức partial_fit.

## 10. Feature schema và preprocessing ổn định

Online update chỉ có ý nghĩa khi feature ở các lần cập nhật có cùng ý nghĩa và thứ tự:

- Cùng số lượng cột.
- Cùng thứ tự feature.
- Cùng đơn vị và cách mã hóa.
- Cùng quy tắc xử lý missing.
- Cùng quy ước category và vocabulary.
- Cùng phiên bản logic tạo feature hoặc có cơ chế tương thích phiên bản.

Nếu một cột bị đổi đơn vị hoặc thứ tự, mô hình có thể nhận dữ liệu hợp lệ về mặt shape nhưng sai ý nghĩa.

### 10.1. Scaling

Scaling đặc biệt quan trọng với SGD và mô hình nhạy với độ lớn feature. Có thể dùng thống kê từ giai đoạn warm-up để fit scaler rồi cố định nó khi cập nhật classifier.

Nếu cập nhật scaler liên tục, tọa độ feature mà classifier đã học có thể thay đổi. Ví dụ, mean và standard deviation mới làm cùng một giá trị thô biến thành một giá trị scaled khác; hệ số cũ không tự động được chuyển sang hệ tọa độ mới. Vì vậy, không nên gọi StandardScaler.partial_fit rồi áp dụng scaler mới cho classifier cũ mà không có chiến lược tương thích.

Các lựa chọn:

- Fit scaler trên warm-up window và cố định trong một vòng đời model.
- Dùng phép biến đổi có scale ổn định theo miền nghiệp vụ.
- Nếu cần thay đổi scaler, chuyển đổi tham số mô hình một cách có cơ sở hoặc huấn luyện lại candidate model.
- Version hóa preprocessing cùng model artifact.

### 10.2. Encoding category và text

One-hot encoding với tập category thay đổi có thể làm số chiều feature thay đổi. Với stream text, HashingVectorizer cung cấp không gian feature có kích thước cố định, thuận tiện cho estimator incremental; đổi lại có thể xảy ra hash collision và không có vocabulary được học trực tiếp.

Nếu vocabulary, embedding model hoặc taxonomy thay đổi, phải xem đó là thay đổi schema và đánh giá khả năng tương thích với mô hình hiện tại.

## 11. Ví dụ Python: cập nhật theo từng mẫu

Ví dụ dưới đây dùng SGDClassifier với logistic loss. Scaler được fit trên một tập warm-up và giữ cố định để không làm thay đổi hệ tọa độ feature giữa các lần cập nhật.

~~~python
import numpy as np
from sklearn.datasets import make_classification
from sklearn.linear_model import SGDClassifier
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import StandardScaler

X, y = make_classification(
    n_samples=2000,
    n_features=12,
    n_informative=7,
    n_redundant=2,
    weights=[0.85, 0.15],
    random_state=42,
)

X_warm, X_stream, y_warm, y_stream = train_test_split(
    X,
    y,
    test_size=0.6,
    stratify=y,
    random_state=42,
)

scaler = StandardScaler()
X_warm_scaled = scaler.fit_transform(X_warm)

classes = np.array([0, 1])
model = SGDClassifier(
    loss="log_loss",
    alpha=1e-4,
    random_state=42,
)
model.partial_fit(X_warm_scaled, y_warm, classes=classes)

predictions = []
probabilities = []
observed_labels = []

for i in range(len(y_stream)):
    # Giữ X ở dạng ma trận 2D dù chỉ có một mẫu.
    X_one = X_stream[i:i + 1]
    y_one = y_stream[i:i + 1]
    X_one_scaled = scaler.transform(X_one)

    # Đánh giá bằng mô hình trước khi cập nhật bằng nhãn hiện tại.
    probabilities.append(model.predict_proba(X_one_scaled)[0, 1])
    predictions.append(model.predict(X_one_scaled)[0])
    observed_labels.append(y_one[0])

    # Nhãn chỉ được dùng sau khi dự đoán đã được ghi nhận.
    model.partial_fit(X_one_scaled, y_one)

print("Số dự đoán đã đánh giá:", len(observed_labels))
print("Accuracy prequential:", np.mean(
    np.asarray(predictions) == np.asarray(observed_labels)
))
~~~

Đây là ví dụ mô phỏng thứ tự test-then-train với nhãn có sẵn ngay sau mỗi dự đoán. Trong hệ thống thật, nhãn có thể đến muộn; khi đó cần lưu prediction và nối với nhãn sau bằng ID sự kiện hoặc ID thực thể.

Dữ liệu ở ví dụ được tạo ngẫu nhiên để minh họa API và thứ tự cập nhật; nó không mô phỏng một chuỗi thời gian có concept drift thật.

## 12. Ví dụ Python: cập nhật theo mini-batch

Ví dụ sau dùng cùng nguyên tắc nhưng gom dữ liệu thành các lô nhỏ. Mỗi batch được dự đoán trước, sau đó mới dùng nhãn để gọi partial_fit.

~~~python
import numpy as np
from sklearn.datasets import make_classification
from sklearn.linear_model import SGDClassifier
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import StandardScaler
from sklearn.metrics import accuracy_score, log_loss

X, y = make_classification(
    n_samples=4000,
    n_features=16,
    n_informative=9,
    n_redundant=3,
    weights=[0.9, 0.1],
    random_state=7,
)

X_warm, X_stream, y_warm, y_stream = train_test_split(
    X,
    y,
    test_size=0.65,
    stratify=y,
    random_state=7,
)

# Fit scaler trên warm-up rồi giữ cố định trong ví dụ này.
scaler = StandardScaler().fit(X_warm)
X_warm_scaled = scaler.transform(X_warm)

classes = np.array([0, 1])
model = SGDClassifier(
    loss="log_loss",
    alpha=5e-4,
    random_state=7,
)
model.partial_fit(X_warm_scaled, y_warm, classes=classes)

batch_size = 32
all_predictions = []
all_probabilities = []
all_labels = []

for start in range(0, len(y_stream), batch_size):
    stop = min(start + batch_size, len(y_stream))
    X_batch = scaler.transform(X_stream[start:stop])
    y_batch = y_stream[start:stop]

    # Dự đoán trước khi học từ batch này.
    batch_probabilities = model.predict_proba(X_batch)[:, 1]
    batch_predictions = (batch_probabilities >= 0.5).astype(int)

    all_probabilities.extend(batch_probabilities.tolist())
    all_predictions.extend(batch_predictions.tolist())
    all_labels.extend(y_batch.tolist())

    # Cập nhật trạng thái mô hình từ batch mới.
    model.partial_fit(X_batch, y_batch)

print("Prequential accuracy:", accuracy_score(all_labels, all_predictions))
print("Prequential log loss:", log_loss(
    all_labels,
    all_probabilities,
    labels=classes,
))
~~~

Batch cuối có thể nhỏ hơn batch_size. partial_fit nhận số mẫu thay đổi giữa các lần gọi miễn là số feature và schema vẫn tương thích.

## 13. Đánh giá online theo kiểu prequential

Đánh giá prequential (test-then-train) thực hiện:

1. Dự đoán mẫu hoặc batch mới bằng model hiện tại.
2. So sánh dự đoán với nhãn thật khi nhãn đã có.
3. Cập nhật metric tích lũy.
4. Dùng mẫu đã có nhãn để cập nhật mô hình.

Điểm mạnh của cách này là phản ánh hiệu năng trên dữ liệu mới theo đúng thứ tự mà hệ thống gặp chúng. Nó phù hợp khi mục tiêu là đánh giá khả năng thích nghi theo thời gian.

Một số metric cần theo dõi:

- Accuracy hoặc balanced accuracy.
- Precision, recall, F1 theo lớp.
- Log loss hoặc Brier score nếu cần đánh giá xác suất.
- MAE/RMSE cho hồi quy.
- Latency dự đoán và thời gian cập nhật.
- Tỷ lệ lỗi schema, missing feature và nhãn chưa ghép được.

Metric tích lũy trên toàn stream có thể che giấu drift gần đây. Nên báo thêm metric theo cửa sổ trượt hoặc theo cohort/thời gian.

## 14. Nhãn đến trễ (delayed labels)

Trong nhiều hệ thống, nhãn không xuất hiện ngay:

- Giao dịch cần vài ngày để xác định chargeback.
- Khách hàng cần thời gian để phản hồi.
- Kết quả kiểm duyệt cần chuyên gia xác nhận.
- Thiết bị cần hoàn tất một chu kỳ vận hành mới biết lỗi.

Khi đó, hệ thống không thể cập nhật classifier ngay tại thời điểm nhận x_t, vì chưa có y_t. Cần lưu:

- ID mẫu hoặc request.
- Feature snapshot đã dùng để dự đoán.
- Prediction và xác suất.
- Model version.
- Event time và label time.
- Nhãn cuối cùng và trạng thái xác minh.

Khi nhãn đến, đánh giá prediction đã lưu trước rồi mới cập nhật model. Nếu feature được tái tạo từ trạng thái hiện tại thay vì snapshot tại thời điểm dự đoán, có thể vô tình dùng thông tin tương lai.

## 15. Concept drift và thích nghi

Concept drift xảy ra khi quan hệ giữa feature và target thay đổi theo thời gian. Ngoài ra, phân phối feature P(X) hoặc tỷ lệ lớp P(Y) cũng có thể thay đổi.

Ví dụ:

- Hành vi gian lận thay đổi sau khi một biện pháp bảo mật được triển khai.
- Người dùng thay đổi ngôn ngữ hoặc cách tương tác.
- Thiết bị, cảm biến hoặc quy trình sản xuất được thay thế.
- Chính sách nghiệp vụ làm thay đổi định nghĩa nhãn.

Các cách ứng phó:

- Cập nhật incremental theo dữ liệu mới.
- Dùng sliding window hoặc trọng số giảm dần theo thời gian.
- Giám sát feature drift và performance drift.
- Duy trì baseline ổn định để so sánh.
- Kích hoạt retraining khi drift vượt ngưỡng đã định.

Online learning không tự động giải quyết drift. Nếu dữ liệu mới có nhãn sai, thiếu đại diện hoặc bị tấn công, cập nhật liên tục có thể làm mô hình xấu đi nhanh hơn.

## 16. Learning rate, thứ tự dữ liệu và số lượt cập nhật

Với thuật toán dựa trên gradient, learning rate điều khiển kích thước bước cập nhật:

- Quá lớn: mô hình có thể dao động hoặc quên kiến thức hữu ích.
- Quá nhỏ: mô hình thích nghi chậm với thay đổi.
- Giảm dần: có thể ổn định khi dữ liệu gần stationary.
- Thích nghi theo lịch: có thể hữu ích khi drift nhưng cần kiểm định.

Thứ tự mẫu cũng ảnh hưởng đến incremental training. Nếu dữ liệu được sắp theo thời gian, một giai đoạn riêng biệt có thể chi phối mô hình. Trong bài toán stream thực, không thể luôn shuffle tùy ý vì thứ tự thời gian là một phần của mục tiêu. Khi replay dữ liệu lịch sử để huấn luyện, cần quyết định rõ có shuffle hay giữ thứ tự.

Với partial_fit, nhiều estimator thực hiện một lượt học trên batch được truyền vào mỗi lần gọi. Muốn học nhiều epoch trên cùng tập, có thể gọi lặp lại, nhưng cần tránh vô tình làm mô hình overfit vào cửa sổ nhỏ.

## 17. Mất cân bằng lớp và cập nhật tăng dần

Trong stream, positive có thể hiếm và đến thành cụm. Một số batch có thể không có positive, dù toàn bộ bài toán có positive.

Cần:

- Khai báo đầy đủ classes ở lần partial_fit đầu tiên với classifier yêu cầu.
- Theo dõi metric theo lớp trên cửa sổ đủ lớn.
- Kiểm tra phân phối lớp theo thời gian.
- Cân nhắc sample_weight hoặc chiến lược lấy mẫu nếu estimator hỗ trợ.
- Không kết luận mô hình tốt chỉ từ accuracy của một batch toàn negative.

Một batch không chứa một lớp không có nghĩa lớp đó biến mất khỏi không gian nhãn. Nếu dùng sampling hoặc weighting, phải ghi lại để đánh giá xác suất và calibration phù hợp.

## 18. Online inference và serving model

Một mô hình được cập nhật bằng partial_fit vẫn cần một quy trình serving rõ ràng:

- Model artifact và preprocessing phải cùng phiên bản.
- Request cần được validate trước khi transform.
- Output phải có schema, timestamp và model version.
- Latency cần được đo ở percentile phù hợp, không chỉ trung bình.
- Khi update model, request đang chạy không nên đọc một trạng thái tham số dở dang.

Một pattern an toàn là tạo candidate model state, kiểm tra các điều kiện cơ bản rồi publish phiên bản mới theo cơ chế atomic swap hoặc versioned artifact. Serving process tiếp tục dùng model version ổn định cho đến khi candidate được chấp nhận.

Suy luận trực tuyến không nhất thiết dùng cùng process với cập nhật mô hình. Tách serving và learner có thể giảm ảnh hưởng của cập nhật lên latency request.

## 19. Lưu trạng thái, version và rollback

Để tái lập và phục hồi, cần lưu cùng nhau:

- Estimator state hoặc model artifact.
- Preprocessing/scaler/encoder.
- Feature schema và thứ tự feature.
- Class mapping.
- Hyperparameters và random seed nếu có.
- Thời điểm cập nhật và khoảng dữ liệu đã học.
- Metric trước/sau cập nhật.
- Phiên bản code và thư viện.

Không nên ghi đè duy nhất một model file đang được serving. Hãy lưu candidate theo version, xác minh có thể load lại, sau đó chuyển traffic sang version mới. Nếu metric hoặc hệ thống gặp lỗi, rollback về version trước.

Nếu dùng joblib để lưu estimator Python, chỉ load artifact từ nguồn đáng tin cậy; pickle/joblib không an toàn khi nạp file không tin cậy.

## 20. Đồng bộ và tính nhất quán khi cập nhật

Nếu nhiều worker cùng gọi partial_fit trên một estimator dùng chung, trạng thái có thể bị ghi đè hoặc cập nhật không nhất quán. Cần một cơ chế điều phối:

- Một learner duy nhất tuần tự nhận batch.
- Hàng đợi đảm bảo thứ tự hoặc có chính sách xử lý event đến muộn.
- Lock hoặc snapshot khi đọc/ghi trạng thái.
- Version hóa candidate model và atomic promotion.
- Idempotency để tránh cập nhật trùng cùng một event.

Nếu cập nhật song song, phải chọn thuật toán và cơ chế đồng bộ được thiết kế cho trường hợp đó; không giả định estimator scikit-learn thread-safe cho concurrent partial_fit.

## 21. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Nhầm online inference với online learning | Nghĩ rằng mỗi request làm mô hình tự học | Tách serving path và update path |
| Gọi partial_fit trên estimator không hỗ trợ | Lỗi API hoặc pipeline không cập nhật | Kiểm tra estimator và phiên bản |
| Quên classes ở lần đầu | Không khởi tạo được classifier đúng | Truyền đầy đủ class universe theo API |
| Truyền X một chiều | Sai shape | Dùng (1, n_features) cho một mẫu |
| Dùng scaler thay đổi liên tục với model cũ | Feature coordinate drift | Cố định preprocessing hoặc có chiến lược chuyển đổi/retrain |
| Đánh giá sau khi đã học batch | Metric bị lạc quan do train/test cùng mẫu | Dùng test-then-train |
| Bỏ qua label delay | Ghép nhãn sai thời điểm | Lưu prediction và nối nhãn bằng ID |
| Không giám sát concept drift | Chất lượng suy giảm âm thầm | Metric cửa sổ, drift monitor và retrain trigger |
| Batch quá nhỏ hoặc quá lớn | Nhiễu cập nhật hoặc trễ thích nghi | Thử nghiệm batch size theo SLO |
| Nhiều worker cập nhật cùng model | Race condition hoặc mất update | Tuần tự hóa hoặc cơ chế đồng bộ rõ |
| Không lưu preprocessing/version | Không tái lập được prediction | Version hóa model cùng feature transform |
| Cập nhật liên tục không có rollback | Khó phục hồi khi model xấu | Candidate, validation gate và rollback |

## 22. Quy trình triển khai học trực tuyến

Một quy trình có thể áp dụng:

1. **Xác định yêu cầu:** latency suy luận, tốc độ dữ liệu, độ trễ nhãn và tần suất cập nhật.
2. **Chọn estimator:** xác nhận có partial_fit và hiểu quy tắc của estimator.
3. **Định nghĩa schema:** feature, đơn vị, thứ tự cột, class mapping và missing policy.
4. **Tạo warm-up model:** fit preprocessing và khởi tạo classifier với đầy đủ lớp.
5. **Serving:** dự đoán bằng phiên bản model ổn định và ghi prediction log.
6. **Label join:** nối nhãn về đúng prediction khi nhãn đã sẵn sàng.
7. **Prequential evaluation:** đánh giá dự đoán trước khi dùng mẫu để cập nhật.
8. **Incremental update:** gọi partial_fit theo mẫu hoặc mini-batch.
9. **Monitoring:** theo dõi metric, drift, latency, schema error và tần suất cập nhật.
10. **Promotion/rollback:** chỉ phát hành candidate khi đạt gate và có thể quay lại phiên bản trước.

Không phải mọi sản phẩm cần cập nhật sau từng mẫu. Có thể gom batch theo phút, giờ hoặc theo số lượng mẫu nếu đáp ứng độ trễ và rủi ro.

## 23. Bài tập thực hành

Các dữ kiện dưới đây là **giả định để luyện tập**, không phải kết quả từ hệ thống thực tế.

### Bài A — Phân biệt hai loại online

Một dịch vụ nhận request dự đoán rủi ro theo thời gian thực. Mô hình được huấn luyện mỗi đêm bằng dữ liệu tích lũy.

1. Phần nào là online inference?
2. Hệ thống hiện tại có online learning không?
3. Cần thay đổi gì để cập nhật tăng dần khi nhãn đến?

### Bài B — Chọn fit hay partial_fit

Một mô hình SGD nhận thêm 500 mẫu mỗi phút, nhãn có sau vài giây và estimator hỗ trợ partial_fit.

1. Vì sao partial_fit có thể phù hợp?
2. Nêu hai lý do vẫn có thể chọn batch retraining.
3. Dữ liệu/nhãn cần được lưu như thế nào để đánh giá?

### Bài C — Shape và classes

Classifier nhị phân nhận một mẫu có 8 feature.

1. Shape của X_one nên là gì?
2. Shape của y_one nên là gì?
3. Vì sao cần truyền classes=[0, 1] ở lần gọi đầu tiên dù batch đầu chỉ có nhãn 0?

### Bài D — Test-then-train

Một nhóm gọi partial_fit(X_batch, y_batch) rồi mới tính accuracy trên chính X_batch.

1. Vì sao metric này không phản ánh dự đoán trước khi học?
2. Thứ tự prequential đúng là gì?
3. Với nhãn đến trễ, cần lưu những thông tin nào?

### Bài E — Preprocessing thay đổi

Một nhóm gọi StandardScaler.partial_fit mỗi batch, rồi dùng scaler mới để biến đổi dữ liệu cho classifier đã học bằng scaler cũ.

1. Điều gì thay đổi trong feature space?
2. Vì sao hệ số classifier cũ có thể không còn phù hợp?
3. Nêu hai phương án xử lý.

### Bài F — Concept drift

Sau một thay đổi chính sách, tỷ lệ positive tăng từ 2% lên 12%, đồng thời precision giảm.

1. Đây có thể là thay đổi phân phối nào?
2. Cần theo dõi metric nào ngoài accuracy?
3. Vì sao không nên lập tức cập nhật bằng mọi nhãn mới mà không kiểm tra?

## 24. Gợi ý đáp án và tự đối chiếu

**Bài A.**

1. API nhận request và trả dự đoán ngay là online inference.
2. Chưa có online learning vì mô hình chỉ được huấn luyện theo batch mỗi đêm.
3. Cần một learner nhận cặp feature/label khi nhãn có, dùng estimator hỗ trợ incremental, lưu prediction trước cập nhật và giám sát chất lượng.

**Bài B.**

1. partial_fit cho phép cập nhật từ các batch mới mà không cần nạp lại toàn bộ lịch sử.
2. Batch retraining có thể dễ tái lập hơn, xử lý thay đổi schema hoặc feature, và phù hợp nếu cần tối ưu lại toàn bộ dữ liệu.
3. Lưu input/feature snapshot, prediction, model version, event time, label time và nhãn xác minh.

**Bài C.**

1. X_one có shape (1, 8).
2. y_one có shape (1,).
3. Classifier cần biết toàn bộ không gian lớp hợp lệ để khởi tạo output/state, kể cả lớp chưa xuất hiện trong batch đầu.

**Bài D.**

1. Mô hình đã học từ batch nên metric đo trên dữ liệu huấn luyện, có thể lạc quan.
2. Dự đoán, lưu kết quả, so sánh với nhãn, cập nhật metric rồi mới gọi partial_fit.
3. Lưu ID, feature snapshot, prediction, model version, event time, label time và nhãn sau xác minh.

**Bài E.**

1. Mean/scale thay đổi khiến cùng một giá trị thô được ánh xạ sang tọa độ mới.
2. Hệ số đã học tương ứng với tọa độ cũ nên phép biến đổi mới làm ý nghĩa của score thay đổi.
3. Fit scaler trên warm-up rồi cố định trong vòng đời model; hoặc tạo candidate pipeline/model mới và huấn luyện/đánh giá lại đồng bộ với preprocessing mới.

**Bài F.**

1. Có thể có prior probability shift, concept drift hoặc thay đổi do chính sách/nguồn dữ liệu.
2. Theo dõi precision, recall, PR-AUC, calibration, confusion matrix theo cửa sổ và cohort.
3. Nhãn mới có thể sai, trễ, bị thao túng hoặc không đại diện; cần xác minh chất lượng và kiểm tra candidate trước khi promote.

## 25. Checklist và ghi nhớ

**Phân biệt và thiết kế**

- [ ] Đã phân biệt online inference với online learning.
- [ ] Đã xác định latency dự đoán, tốc độ dữ liệu và độ trễ nhãn.
- [ ] Estimator được chọn có hỗ trợ partial_fit.
- [ ] Feature schema và class mapping ổn định.

**Cập nhật**

- [ ] Lần gọi đầu khởi tạo đầy đủ lớp nếu estimator yêu cầu.
- [ ] Shape của X/y đúng với từng mẫu hoặc batch.
- [ ] Batch size và learning rate được kiểm định.
- [ ] Preprocessing không làm thay đổi feature space ngoài kiểm soát.
- [ ] Event trùng và event đến muộn được xử lý.

**Đánh giá và vận hành**

- [ ] Dự đoán được ghi trước khi cập nhật nhãn tương ứng.
- [ ] Có prequential metrics và metric theo cửa sổ.
- [ ] Theo dõi class imbalance và concept drift.
- [ ] Model, preprocessing và schema được version hóa cùng nhau.
- [ ] Có candidate validation, promotion và rollback.
- [ ] Có cơ chế tránh concurrent update không an toàn.

Ghi nhớ:

- Online inference là trả dự đoán theo request; online learning là cập nhật trạng thái mô hình từ dữ liệu mới.
- partial_fit chỉ dùng được với estimator hỗ trợ incremental learning và có quy tắc khởi tạo riêng.
- Có thể cập nhật theo một mẫu với shape (1, n_features) hoặc theo mini-batch.
- Với classifier, lần gọi đầu có thể cần truyền toàn bộ classes.
- Đánh giá prequential phải dự đoán trước, đánh giá khi nhãn có rồi mới cập nhật.
- Feature schema, preprocessing, label delay và concept drift là những phần quan trọng ngang với lời gọi partial_fit.
- Cập nhật liên tục cần monitoring, versioning và rollback; không nên để model state đang được serving thay đổi thiếu kiểm soát.

Trong module **AI_MACHINE_LEARNING**, học trực tuyến mở rộng quy trình huấn luyện và đánh giá sang dữ liệu đến theo thời gian. Phân biệt rõ suy luận với cập nhật, chọn đúng estimator và kiểm soát thứ tự dự đoán–đánh giá–học giúp hệ thống thích nghi có căn cứ mà vẫn đo được sai số và khả năng tổng quát hóa.
