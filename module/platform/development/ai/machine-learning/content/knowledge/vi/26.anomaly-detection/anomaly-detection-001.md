# Phân biệt outlier detection, novelty detection và nhãn hiếm

Trong dữ liệu thực tế, một số quan sát khác biệt rõ so với phần còn lại. Chúng có thể là lỗi cảm biến, giao dịch gian lận, sự cố hệ thống hoặc một trường hợp hợp lệ nhưng hiếm gặp. Việc tìm các quan sát này thường được gọi chung là phát hiện bất thường (*anomaly detection*), nhưng có nhiều bài toán khác nhau ẩn sau tên gọi đó.

Ba khái niệm cần phân biệt:

- **Outlier detection:** tìm các điểm bất thường trong một tập dữ liệu có thể đã chứa cả điểm bình thường lẫn điểm bất thường. Mục tiêu là nhận diện các quan sát lệch khỏi cấu trúc chung của tập.
- **Novelty detection:** học hình dạng hoặc phạm vi của dữ liệu bình thường từ một tập huấn luyện được xem là sạch, sau đó phát hiện quan sát mới nằm ngoài phạm vi đã học.
- **Phân loại lớp hiếm (rare-class classification):** dùng nhãn đã biết để học cách nhận diện một lớp có ít mẫu, chẳng hạn giao dịch gian lận. Đây là bài toán học có giám sát; lớp hiếm không mặc nhiên là bất thường.

Sự khác nhau quan trọng nhất nằm ở **giả định về dữ liệu huấn luyện và thông tin nhãn**. Chọn sai cách tiếp cận có thể khiến mô hình học nhầm bất thường như hành vi bình thường, hoặc đánh dấu một nhóm hợp lệ là lỗi chỉ vì nhóm đó ít xuất hiện.

Trong mô-đun **AI_MACHINE_LEARNING**, bài này đặt ba bài toán cạnh nhau, trình bày Isolation Forest, Local Outlier Factor (LOF), One-Class SVM và bộ phân loại có giám sát, rồi hướng dẫn cách hiệu chỉnh ngưỡng và đánh giá kết quả.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt outlier detection, novelty detection và phân loại lớp hiếm.
2. Xác định giả định về độ sạch của tập huấn luyện cho từng bài toán.
3. Giải thích cách Isolation Forest, LOF và One-Class SVM tạo điểm bất thường.
4. Hiểu vì sao điểm bất thường không tự động là xác suất một mẫu bị lỗi.
5. Chọn ngưỡng cảnh báo theo tỷ lệ báo động giả hoặc ngân sách điều tra.
6. Đánh giá mô hình khi có nhãn, khi chỉ có dữ liệu bình thường hoặc khi nhãn rất ít.
7. Thiết kế quy trình tránh rò rỉ dữ liệu và kiểm tra drift sau triển khai.

## 1. Ba bài toán gần nhau nhưng không giống nhau

### 1.1. Outlier detection

Outlier detection xem xét một tập dữ liệu đã thu thập, trong đó có thể tồn tại cả quan sát bình thường và quan sát bất thường. Thuật toán tìm các điểm khác biệt so với phần còn lại. Tập huấn luyện không nhất thiết sạch hoàn toàn.

Ví dụ:

- Một tập giao dịch lịch sử chứa phần lớn giao dịch thông thường và một số giao dịch gian lận.
- Dữ liệu cảm biến có các giá trị do lỗi thiết bị xen lẫn dữ liệu vận hành bình thường.
- Nhật ký truy cập có lưu lượng thông thường cùng một số hành vi đáng ngờ.

Mô hình học cấu trúc chung từ tập có thể bị nhiễm. Nếu tỷ lệ bất thường quá lớn hoặc các bất thường tạo thành một nhóm dày đặc, thuật toán có thể coi chúng là cấu trúc bình thường. Vì vậy, “có thể chứa outlier” không có nghĩa là thuật toán luôn chịu được mọi mức nhiễm.

### 1.2. Novelty detection

Novelty detection giả định tập huấn luyện đại diện cho **hành vi bình thường** và đã được làm sạch đủ tốt. Mô hình học vùng dữ liệu bình thường. Khi quan sát mới xuất hiện, điểm nằm ngoài vùng đó được xem là novelty đáng kiểm tra.

Ví dụ:

- Học từ dữ liệu máy móc vận hành ổn định, sau đó theo dõi dữ liệu của ca vận hành mới.
- Học mẫu truy cập bình thường của một tài khoản, sau đó phát hiện phiên đăng nhập mới khác thường.
- Học phân phối nhiệt độ của thiết bị trong điều kiện bình thường, rồi kiểm tra các lần đo trong tương lai.

Nếu tập huấn luyện chứa nhiều sự cố, mô hình có thể học một phần sự cố như bình thường và giảm khả năng phát hiện chúng. Vì thế, bước xác nhận dữ liệu huấn luyện sạch là rất quan trọng.

### 1.3. Phân loại lớp hiếm có giám sát

Nếu có nhãn cho từng mẫu, ví dụ `fraud=1` và `fraud=0`, ta có thể huấn luyện bộ phân loại có giám sát. Mô hình học mối quan hệ giữa đặc trưng và nhãn:

\[
P(Y=\text{hiếm}\mid X=x).
\]

Tập huấn luyện có thể mất cân bằng mạnh nhưng phải có đủ ví dụ đại diện cho lớp hiếm để mô hình học được quy luật. Các kỹ thuật như class weighting, resampling và threshold tuning có thể giúp xử lý mất cân bằng.

Một lớp hiếm có thể hoàn toàn hợp lệ. Ví dụ, khách hàng VIP chỉ chiếm 0,5% nhưng không phải lỗi; giao dịch quốc tế có thể ít nhưng không phải gian lận. Ngược lại, một hành vi bất thường có thể chưa từng có nhãn.

### 1.4. Bảng phân biệt

| Tiêu chí | Outlier detection | Novelty detection | Phân loại lớp hiếm |
| --- | --- | --- | --- |
| Loại học | Thường không giám sát hoặc bán giám sát | Thường không giám sát hoặc bán giám sát | Có giám sát |
| Tập train | Có thể lẫn bình thường và bất thường | Chủ yếu là dữ liệu bình thường đã được xác nhận | Có nhãn, thường mất cân bằng |
| Mục tiêu | Tìm điểm lệch trong tập đã thu thập | Phát hiện quan sát mới lệch khỏi vùng bình thường | Dự đoán một lớp hiếm đã định nghĩa |
| Nhãn lớp hiếm | Không bắt buộc | Không bắt buộc | Cần có |
| Đầu ra thường gặp | Điểm bất thường hoặc nhãn inlier/outlier | Điểm novelty hoặc nhãn normal/novel | Xác suất lớp, nhãn dự đoán |
| Rủi ro chính | Tập bị nhiễm quá nhiều hoặc có nhóm bất thường dày đặc | Tập normal bị nhiễm sự cố | Quá ít mẫu hiếm, lệch nhãn, ngưỡng không phù hợp |

### 1.5. Sơ đồ chọn cách tiếp cận

~~~mermaid
flowchart TD
    A["Mục tiêu: phát hiện quan sát đáng chú ý"] --> B{"Có nhãn tin cậy cho lớp cần phát hiện?"}
    B -->|Có| C["Phân loại có giám sát"]
    B -->|Không| D{"Tập train có thể xem là dữ liệu bình thường sạch?"}
    D -->|Có| E["Novelty detection"]
    D -->|Không / có thể đã lẫn bất thường| F["Outlier detection"]
    C --> G["Đánh giá precision, recall, PR-AUC và chi phí"]
    E --> H["Hiệu chỉnh ngưỡng trên dữ liệu normal giữ riêng"]
    F --> I["Kiểm tra mức nhiễm, điểm bất thường và độ ổn định"]
~~~

Đây là hướng dẫn chọn bài toán, không phải luật tuyệt đối. Có thể kết hợp mô hình có giám sát với bộ phát hiện bất thường để xử lý các kiểu lỗi khác nhau, nhưng cần đánh giá riêng từng nhánh.

## 2. Điểm bất thường, nhãn và ngưỡng quyết định

### 2.1. Điểm bất thường không phải xác suất

Nhiều thuật toán trả về một điểm số (*anomaly score*) dùng để xếp hạng quan sát. Điểm cao hơn có thể có nghĩa là bất thường hơn, nhưng thang đo thường không phải xác suất.

Ví dụ:

- Isolation Forest tạo score dựa trên mức dễ bị cô lập trong các cây ngẫu nhiên.
- LOF đo mức mật độ cục bộ của một điểm so với láng giềng.
- One-Class SVM đo vị trí của điểm so với biên quyết định đã học.

Một điểm số 0,8 không nhất thiết có nghĩa 80% khả năng mẫu là bất thường. Muốn có xác suất, cần một bước hiệu chỉnh trên dữ liệu có nhãn phù hợp và kiểm tra calibration.

### 2.2. Từ điểm số sang cảnh báo

Giả sử quy ước điểm bất thường \(s(x)\) càng lớn thì mẫu càng đáng ngờ. Ta đặt ngưỡng \(\tau\):

\[
\hat y(x)=
\begin{cases}
1 & \text{nếu } s(x)\geq\tau,\\
0 & \text{nếu } s(x)<\tau.
\end{cases}
\]

Ngưỡng thấp làm tăng số cảnh báo, thường tăng recall nhưng cũng có thể tăng false positive. Ngưỡng cao giảm số cảnh báo nhưng có thể bỏ sót sự cố.

Ngưỡng nên được chọn dựa trên:

- Tỷ lệ báo động giả tối đa chấp nhận được (false positive rate).
- Số cảnh báo mà nhóm vận hành có thể xử lý mỗi ngày.
- Chi phí bỏ sót so với chi phí điều tra nhầm.
- Kết quả trên tập validation đại diện cho dữ liệu triển khai.

### 2.3. Contamination và threshold là hai khái niệm cần hiểu đúng

Một số thuật toán có tham số contamination. Trong một số estimator của scikit-learn, tham số này được dùng để xác định ngưỡng phân chia inlier/outlier từ điểm số trên tập fit. Nó không chứng minh rằng tỷ lệ bất thường thật trong dữ liệu bằng giá trị đã khai báo.

Ví dụ, đặt contamination=0.05 thường có nghĩa chọn ngưỡng để khoảng 5% điểm train bị gán outlier theo quy tắc của estimator. Nếu dữ liệu thực chỉ có 0,2% sự cố hoặc 15% sự cố, ngưỡng đó có thể không phù hợp.

Với novelty detection trên tập normal sạch, một cách dễ giải thích là giữ riêng một tập validation chỉ gồm dữ liệu normal, tính điểm bất thường trên tập này rồi chọn phân vị tương ứng với ngân sách false alarm. Ví dụ, phân vị 99,5% đặt ngưỡng sao cho khoảng 0,5% điểm normal validation nằm phía bị cảnh báo. Đây là ước lượng thực nghiệm, không bảo đảm tỷ lệ tương lai nếu phân phối thay đổi.

## 3. Isolation Forest

### 3.1. Trực giác

Isolation Forest dựa trên ý tưởng rằng điểm bất thường thường dễ bị cô lập hơn điểm bình thường. Thuật toán tạo nhiều cây ngẫu nhiên bằng cách chọn đặc trưng và ngưỡng chia ngẫu nhiên. Một điểm bị tách khỏi các điểm khác sau ít lần chia thường có đường đi ngắn hơn.

Quy trình khái quát:

1. Lấy một mẫu con từ dữ liệu.
2. Chọn ngẫu nhiên một đặc trưng.
3. Chọn ngẫu nhiên ngưỡng chia trong miền giá trị của đặc trưng.
4. Chia dữ liệu thành hai nhánh và lặp lại.
5. Lặp với nhiều cây.
6. Tổng hợp độ dài đường đi của mỗi điểm qua các cây để tạo điểm bất thường.

Điểm dễ cô lập có đường đi ngắn và được xem là đáng ngờ hơn.

### 3.2. Tham số quan trọng

| Tham số | Ý nghĩa | Tác động cần cân nhắc |
| --- | --- | --- |
| n_estimators | Số cây | Nhiều cây thường làm điểm số ổn định hơn nhưng tăng train time, model size và latency |
| max_samples | Số mẫu dùng để xây mỗi cây | Mẫu con nhỏ giảm chi phí mỗi cây nhưng có thể bỏ qua cấu trúc hiếm |
| max_features | Số đặc trưng dùng để xây cây | Ảnh hưởng đa dạng cây và chi phí |
| contamination | Cách xác định ngưỡng outlier | Ảnh hưởng nhãn dự đoán, không phải bằng chứng về prevalence thật |
| random_state | Seed ngẫu nhiên | Hữu ích để tái lập thực nghiệm |

Isolation Forest có thể dùng cho outlier detection trên tập có lẫn bất thường và novelty detection khi chỉ fit trên dữ liệu normal. Cách diễn giải phụ thuộc vào dữ liệu đã dùng để fit, không chỉ tên thuật toán.

### 3.3. Chiều của điểm số trong scikit-learn

Trong scikit-learn:

- score_samples(X) càng thấp thì mẫu càng bất thường.
- decision_function(X) âm thường biểu thị outlier, dương biểu thị inlier theo ngưỡng nội bộ.
- predict(X) trả -1 cho outlier và 1 cho inlier.

Để thống nhất quy ước “điểm càng cao càng bất thường”, có thể dùng:

\[
s_{\text{anomaly}}(x)=-\text{decision\_function}(x).
\]

Khi so sánh nhiều thuật toán, cần chuẩn hóa **chiều diễn giải**, không nhất thiết chuẩn hóa trị số thành cùng một thang xác suất.

## 4. Local Outlier Factor (LOF)

### 4.1. Trực giác mật độ cục bộ

LOF so sánh mật độ cục bộ của một điểm với mật độ của các láng giềng gần nó. Một điểm có mật độ thấp hơn đáng kể so với các láng giềng có thể là outlier.

Ý tưởng:

1. Tìm k láng giềng gần nhất.
2. Tính khoảng cách tiếp cận (*reachability distance*) tới từng láng giềng.
3. Ước lượng mật độ có thể đạt được cục bộ (*local reachability density*).
4. So sánh mật độ của điểm với mật độ trung bình của các láng giềng.

Nếu điểm thưa hơn đáng kể so với vùng xung quanh, LOF của nó cao hơn 1 theo định nghĩa cổ điển và có thể bị xem là bất thường.

### 4.2. Vì sao gọi là cục bộ?

Một điểm có thể rất xa phần lớn dữ liệu nhưng vẫn thuộc một cụm hợp lệ có mật độ thấp. So sánh mật độ cục bộ giúp LOF phát hiện các điểm lệch khỏi vùng lân cận của chính nó thay vì chỉ đo khoảng cách toàn cục.

Điều này hữu ích khi dữ liệu có nhiều vùng mật độ khác nhau, nhưng kết quả nhạy với số láng giềng, metric khoảng cách và cách biểu diễn đặc trưng.

### 4.3. Outlier mode và novelty mode trong LOF

Đây là điểm dễ nhầm khi dùng scikit-learn:

- Mặc định novelty=False: LOF được dùng để phát hiện outlier trong chính tập fit. Có thể gọi fit_predict trên tập đó; các điểm số nội bộ nằm trong negative_outlier_factor_.
- Khi đặt novelty=True: LOF được dùng theo kiểu novelty detection. Fit trên tập normal, sau đó dùng predict, decision_function hoặc score_samples cho **mẫu mới chưa tham gia fit**.

Không dùng predict hoặc decision_function của chế độ novelty để đánh giá lại chính các mẫu train như thể đó là điểm outlier mode; cách tính mật độ và tập láng giềng khác nhau. Nếu muốn chấm điểm dữ liệu mới, hãy dành riêng chế độ novelty và kiểm tra trên holdout.

Trong scikit-learn, negative_outlier_factor_ càng âm thường biểu thị điểm train càng bất thường trong outlier mode. Ở novelty mode, decision_function dương thường là inlier và âm là outlier; có thể đổi dấu để tạo anomaly score tăng theo mức bất thường.

## 5. One-Class SVM

### 5.1. Ý tưởng

One-Class SVM học một vùng bao quanh phần lớn dữ liệu được xem là bình thường trong không gian đặc trưng. Với kernel, vùng quyết định có thể phi tuyến. Điểm nằm ngoài vùng đã học được xem là novelty hoặc outlier.

Mô hình tìm một biên quyết định tách dữ liệu khỏi gốc tọa độ trong không gian đặc trưng, với mục tiêu bao phủ phần lớn dữ liệu train và cho phép một phần điểm nằm ngoài biên.

### 5.2. Tham số chính

- kernel: loại kernel, thường thử rbf cho quan hệ phi tuyến.
- gamma: điều khiển phạm vi ảnh hưởng của một điểm trong kernel RBF. Gamma lớn làm biên linh hoạt hơn và dễ quá khớp; gamma nhỏ tạo vùng mượt hơn.
- nu: tham số điều khiển mức dung sai điểm train nằm ngoài biên và số support vector. Theo lý thuyết, nu là cận trên của tỷ lệ lỗi train và cận dưới của tỷ lệ support vector; không nên đồng nhất nó với tỷ lệ bất thường thật.

One-Class SVM nhạy với thang đo. Cần chuẩn hóa đặc trưng và chọn gamma/nu trên validation phù hợp. Với số mẫu rất lớn, huấn luyện kernel SVM có thể tốn kém đáng kể.

### 5.3. Chiều điểm số

Trong scikit-learn, decision_function dương thường là inlier và âm là outlier. Có thể lấy số đối của điểm này làm anomaly score để thống nhất quy ước tăng theo mức bất thường.

## 6. Ví dụ thực nghiệm: tập normal và một số quan sát bất thường

Ta tạo dữ liệu hai chiều để minh họa. Dữ liệu bình thường tập trung quanh một vùng; dữ liệu bất thường được sinh rải rác. Đây là dữ liệu giả lập, không phải kết quả vận hành.

### 6.1. Tạo train, calibration và test

Với novelty detection, tập fit chỉ chứa normal. Một phần normal được giữ riêng để hiệu chỉnh ngưỡng. Test có cả normal và anomaly để đánh giá sau cùng.

~~~python
import numpy as np
from sklearn.datasets import make_blobs
from sklearn.model_selection import train_test_split

X_normal, _ = make_blobs(
    n_samples=4000,
    centers=[[0.0, 0.0]],
    cluster_std=1.0,
    n_features=2,
    random_state=42,
)

rng = np.random.default_rng(42)
X_anomaly = rng.uniform(
    low=-6.0,
    high=6.0,
    size=(200, 2),
)

X_normal_train, X_normal_holdout = train_test_split(
    X_normal,
    test_size=0.40,
    random_state=42,
)
X_normal_cal, X_normal_test = train_test_split(
    X_normal_holdout,
    test_size=0.50,
    random_state=43,
)
X_anomaly_train, X_anomaly_test = train_test_split(
    X_anomaly,
    test_size=0.50,
    random_state=44,
)

X_test = np.vstack([X_normal_test, X_anomaly_test])
y_test = np.concatenate([
    np.zeros(len(X_normal_test), dtype=int),
    np.ones(len(X_anomaly_test), dtype=int),
])

# Tập dùng cho outlier detection có thể chứa cả normal và anomaly.
X_outlier_train = np.vstack([X_normal_train, X_anomaly_train])

print("Normal train:", X_normal_train.shape)
print("Mixed outlier train:", X_outlier_train.shape)
print("Test:", X_test.shape)
print("Test anomaly rate:", y_test.mean())
~~~

Trong một ứng dụng thật, nhãn của anomaly trong train không nhất thiết được biết; chúng chỉ được tạo ở đây để mô phỏng tập có lẫn điểm bất thường. Không truyền nhãn này vào thuật toán không giám sát.

### 6.2. Fit Isolation Forest theo hai giả định

Outlier detection fit trên tập có thể đã lẫn bất thường. Novelty detection fit trên tập normal đã được xác nhận. Mỗi nhánh dùng scaler được fit riêng trên dữ liệu huấn luyện tương ứng.

~~~python
from sklearn.ensemble import IsolationForest
from sklearn.preprocessing import StandardScaler

# Outlier detection: tập fit có thể đã lẫn bất thường.
outlier_scaler = StandardScaler().fit(X_outlier_train)
X_outlier_train_scaled = outlier_scaler.transform(X_outlier_train)
X_test_outlier_scaled = outlier_scaler.transform(X_test)
X_cal_outlier_scaled = outlier_scaler.transform(X_normal_cal)

outlier_model = IsolationForest(
    n_estimators=200,
    max_samples="auto",
    contamination="auto",
    random_state=42,
    n_jobs=-1,
)
outlier_model.fit(X_outlier_train_scaled)

# Novelty detection: chỉ fit trên dữ liệu normal đã được xác nhận.
novelty_scaler = StandardScaler().fit(X_normal_train)
X_normal_train_scaled = novelty_scaler.transform(X_normal_train)
X_cal_novelty_scaled = novelty_scaler.transform(X_normal_cal)
X_test_novelty_scaled = novelty_scaler.transform(X_test)

novelty_model = IsolationForest(
    n_estimators=200,
    max_samples="auto",
    contamination="auto",
    random_state=42,
    n_jobs=-1,
)
novelty_model.fit(X_normal_train_scaled)
~~~

Hai mô hình dùng cùng thuật toán nhưng khác giả định về dữ liệu fit. Đây là cách minh họa rằng outlier detection và novelty detection là hai cách đặt bài toán; không phải lúc nào cũng tương ứng với hai thuật toán riêng biệt.

### 6.3. Hiệu chỉnh ngưỡng trên normal validation

Tạo anomaly score bằng số đối của decision_function, để điểm lớn hơn biểu thị bất thường hơn. Dùng phân vị 99% của điểm trên tập normal calibration làm ngưỡng minh họa:

~~~python
def anomaly_scores(model, X):
    return -model.decision_function(X)

outlier_cal_scores = anomaly_scores(
    outlier_model,
    X_cal_outlier_scaled,
)
novelty_cal_scores = anomaly_scores(
    novelty_model,
    X_cal_novelty_scaled,
)

target_false_alarm_rate = 0.01
outlier_threshold = np.quantile(
    outlier_cal_scores,
    1.0 - target_false_alarm_rate,
)
novelty_threshold = np.quantile(
    novelty_cal_scores,
    1.0 - target_false_alarm_rate,
)

outlier_test_scores = anomaly_scores(
    outlier_model,
    X_test_outlier_scaled,
)
novelty_test_scores = anomaly_scores(
    novelty_model,
    X_test_novelty_scaled,
)

outlier_predictions = (
    outlier_test_scores >= outlier_threshold
).astype(int)
novelty_predictions = (
    novelty_test_scores >= novelty_threshold
).astype(int)
~~~

Ngưỡng này đặt mục tiêu khoảng 1% normal calibration bị cảnh báo. Nó không bảo đảm false positive rate ở production vẫn đúng 1%, nhất là khi phân phối dữ liệu thay đổi. Cần theo dõi tỷ lệ cảnh báo trên các giai đoạn normal mới và hiệu chỉnh lại theo quy trình được kiểm soát.

### 6.4. Đánh giá khi có nhãn test

~~~python
from sklearn.metrics import (
    confusion_matrix,
    precision_score,
    recall_score,
    f1_score,
    average_precision_score,
    roc_auc_score,
)

def evaluate_anomaly_scores(y_true, scores, predictions):
    return {
        "precision": precision_score(
            y_true, predictions, zero_division=0
        ),
        "recall": recall_score(
            y_true, predictions, zero_division=0
        ),
        "f1": f1_score(
            y_true, predictions, zero_division=0
        ),
        "average_precision": average_precision_score(
            y_true, scores
        ),
        "roc_auc": roc_auc_score(y_true, scores),
        "confusion_matrix": confusion_matrix(
            y_true, predictions
        ).tolist(),
    }

print(
    "Outlier detection:",
    evaluate_anomaly_scores(
        y_test, outlier_test_scores, outlier_predictions
    ),
)
print(
    "Novelty detection:",
    evaluate_anomaly_scores(
        y_test, novelty_test_scores, novelty_predictions
    ),
)
~~~

Average Precision và ROC-AUC đánh giá khả năng xếp hạng bằng điểm số trên test. Precision, recall và F1 phụ thuộc ngưỡng đã hiệu chỉnh. Trong dữ liệu mất cân bằng mạnh, nên đọc confusion matrix và số cảnh báo thực tế, không chỉ một điểm tổng hợp.

### 6.5. Thử LOF ở novelty mode

Để chấm điểm dữ liệu mới, LOF phải được khởi tạo với novelty=True và fit trên tập normal:

~~~python
from sklearn.neighbors import LocalOutlierFactor

lof_scaler = StandardScaler().fit(X_normal_train)
X_normal_train_lof = lof_scaler.transform(X_normal_train)
X_cal_lof = lof_scaler.transform(X_normal_cal)
X_test_lof = lof_scaler.transform(X_test)

lof_novelty = LocalOutlierFactor(
    n_neighbors=20,
    novelty=True,
    contamination="auto",
)
lof_novelty.fit(X_normal_train_lof)

lof_cal_scores = -lof_novelty.decision_function(X_cal_lof)
lof_threshold = np.quantile(
    lof_cal_scores,
    1.0 - target_false_alarm_rate,
)
lof_test_scores = -lof_novelty.decision_function(X_test_lof)
lof_predictions = (lof_test_scores >= lof_threshold).astype(int)

print(
    evaluate_anomaly_scores(
        y_test, lof_test_scores, lof_predictions
    )
)
~~~

Không gọi fit_predict để đánh giá novelty mode trên chính dữ liệu fit. Với novelty=True, hãy dùng decision_function, score_samples hoặc predict cho các mẫu mới. Nếu muốn dùng LOF để phát hiện outlier ngay trong tập đã fit, đặt novelty=False (mặc định), gọi fit_predict và xem negative_outlier_factor_; khi đó kết quả là đánh giá trên chính tập đã fit, không thay thế một phép đánh giá holdout.

### 6.6. Thử One-Class SVM ở novelty mode

One-Class SVM cũng có thể học từ dữ liệu normal đã xác nhận. Vì mô hình nhạy với thang đo, scaler chỉ được fit trên tập normal train:

~~~python
from sklearn.svm import OneClassSVM

ocsvm_scaler = StandardScaler().fit(X_normal_train)
X_normal_train_svm = ocsvm_scaler.transform(X_normal_train)
X_cal_svm = ocsvm_scaler.transform(X_normal_cal)
X_test_svm = ocsvm_scaler.transform(X_test)

one_class_svm = OneClassSVM(
    kernel="rbf",
    gamma="scale",
    nu=0.05,
)
one_class_svm.fit(X_normal_train_svm)

svm_cal_scores = -one_class_svm.decision_function(X_cal_svm)
svm_threshold = np.quantile(
    svm_cal_scores,
    1.0 - target_false_alarm_rate,
)
svm_test_scores = -one_class_svm.decision_function(X_test_svm)
svm_predictions = (svm_test_scores >= svm_threshold).astype(int)

print(
    evaluate_anomaly_scores(
        y_test, svm_test_scores, svm_predictions
    )
)
~~~

Ở đây `nu=0.05` là cấu hình minh họa cho One-Class SVM, không phải khẳng định 5% dữ liệu thật là bất thường. Ngưỡng cuối được hiệu chỉnh từ normal calibration độc lập. Cần chọn `nu` và `gamma` bằng validation, sau đó khóa cấu hình trước khi đánh giá trên test.

## 7. Phân loại lớp hiếm có giám sát

### 7.1. Khi đã có nhãn đáng tin

Nếu mỗi giao dịch có nhãn gian lận đã được xác nhận, có thể dùng bộ phân loại nhị phân. Ví dụ:

~~~python
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

rare_class_model = make_pipeline(
    StandardScaler(),
    LogisticRegression(
        class_weight="balanced",
        max_iter=1000,
        random_state=42,
    ),
)

# X_train_labeled và y_train_labeled phải là tập train có nhãn.
rare_class_model.fit(X_train_labeled, y_train_labeled)
rare_class_probability = rare_class_model.predict_proba(X_test_labeled)[:, 1]
~~~

class_weight="balanced" tăng trọng số của lớp ít mẫu trong hàm mất mát. Nó không tự tạo thêm thông tin cho lớp hiếm và không bảo đảm xác suất sau huấn luyện còn được calibration theo tỷ lệ triển khai. Nếu dùng resampling, chỉ resample bên trong từng fold train; không resample trước khi chia train/test.

### 7.2. Khi nào rare class không phải anomaly?

Một nhóm hiếm có thể:

- Hợp lệ và ổn định, chẳng hạn khách hàng doanh nghiệp lớn.
- Có giá trị kinh doanh cao, chẳng hạn đơn hàng đặc biệt.
- Là một nhóm mới xuất hiện do sản phẩm mở rộng.
- Có quy luật rõ ràng nhưng ít mẫu do tỷ lệ nền thấp.

Ngược lại, outlier không nhất thiết thuộc một lớp nghiệp vụ cụ thể. Một giao dịch có giá trị rất lớn có thể hợp lệ; một chuỗi giao dịch nhỏ nhưng có hành vi bất thường mới là vấn đề cần điều tra.

Vì vậy, câu hỏi “ít xuất hiện hay không?” khác với “có bất thường hay không?”.

### 7.3. Đánh giá lớp hiếm

Khi có nhãn, nên báo:

- Precision: trong số cảnh báo, bao nhiêu trường hợp thật sự thuộc lớp hiếm?
- Recall: trong số trường hợp lớp hiếm, mô hình tìm được bao nhiêu?
- F1 hoặc F-beta: cân bằng precision và recall theo mức ưu tiên.
- Average Precision / PR-AUC: chất lượng xếp hạng lớp hiếm qua nhiều ngưỡng.
- Confusion matrix: số false positive và false negative thực tế.
- Chi phí kỳ vọng: gắn trọng số cho bỏ sót và điều tra nhầm.

Accuracy thường không đủ. Nếu lớp hiếm chiếm 0,1%, mô hình luôn dự đoán lớp đa số có thể đạt 99,9% accuracy nhưng không phát hiện được trường hợp nào.

## 8. Đánh giá khi nhãn rất ít hoặc không có

### 8.1. Khi chỉ có nhãn cho một tập nhỏ

Nếu chỉ một phần nhỏ dữ liệu được chuyên gia xác nhận:

1. Giữ tập nhãn đã xác nhận riêng cho đánh giá.
2. Không dùng các nhãn test đó để chọn đặc trưng hoặc ngưỡng rồi báo kết quả trên chính chúng.
3. Báo rõ số lượng và cách lấy mẫu các trường hợp được gán nhãn.
4. Nếu mẫu được chọn có chủ đích (ví dụ chỉ kiểm tra các cảnh báo cao), precision đo trên mẫu đó không đại diện precision của toàn hệ thống.
5. Có thể dùng active learning hoặc quy trình review theo ngân sách để bổ sung nhãn, nhưng phải lưu lại cách chọn mẫu.

### 8.2. Khi hoàn toàn không có nhãn

Không có nhãn thì không thể tính precision, recall, F1, ROC-AUC hoặc PR-AUC một cách có ý nghĩa. Có thể dùng bằng chứng thay thế:

- Chuyên gia xem xét các điểm có score cao và một mẫu ngẫu nhiên của điểm score thấp.
- Kiểm tra điểm bất thường có lặp lại qua nhiều lần chạy hoặc nhiều cửa sổ thời gian không.
- Đối chiếu với sự kiện vận hành đã biết, log sự cố hoặc thay đổi hệ thống.
- Đánh giá tỷ lệ cảnh báo và khả năng xử lý của nhóm vận hành.
- Tạo dữ liệu giả lập có kiểm soát để kiểm tra độ nhạy, nhưng không coi kết quả synthetic là bằng chứng đầy đủ cho production.

Không nên tối ưu ngưỡng chỉ để có một tỷ lệ cảnh báo đẹp nếu chưa kiểm tra các cảnh báo đó có giá trị hay không.

### 8.3. Ngưỡng theo ngân sách điều tra

Nếu nhóm vận hành chỉ xử lý được 100 cảnh báo/ngày, có thể chọn top 100 điểm score cao nhất mỗi ngày. Đây là chính sách top-k, không phải ngưỡng xác suất cố định. Cần theo dõi:

- Số lượng cảnh báo mỗi ngày.
- Phân phối điểm số theo thời gian.
- Tỷ lệ cảnh báo được xác nhận là hữu ích.
- Các sự cố bị bỏ sót trong mẫu kiểm tra ngẫu nhiên.

Top-k đảm bảo giới hạn số lượng cảnh báo, nhưng nếu một ngày dữ liệu hoàn toàn bình thường, hệ thống vẫn tạo đủ 100 cảnh báo. Vì vậy, có thể kết hợp ngưỡng tối thiểu và top-k.

## 9. Quy trình triển khai và theo dõi

~~~mermaid
flowchart TD
    A["Xác định sự kiện cần phát hiện"] --> B["Kiểm tra nhãn và độ sạch của train"]
    B --> C{"Train có nhãn tin cậy?"}
    C -->|Có| D["Phân loại lớp hiếm"]
    C -->|Không| E{"Train có thể xem là normal sạch?"}
    E -->|Có| F["Novelty detection"]
    E -->|Không| G["Outlier detection"]
    D --> H["Validation: metric, threshold, chi phí"]
    F --> H
    G --> H
    H --> I["Triển khai scoring và cảnh báo"]
    I --> J["Review, theo dõi drift và false alarms"]
    J --> K["Bổ sung nhãn / hiệu chỉnh / huấn luyện lại"]
~~~

Checklist trước khi đưa vào vận hành:

1. Định nghĩa bất thường theo nghiệp vụ có rõ ràng không?
2. Tập train có thể chứa bất thường không? Nếu có, mức nhiễm ước lượng là bao nhiêu?
3. Với novelty detection, dữ liệu normal đã được xác nhận và tách riêng chưa?
4. Mọi bước scaler/imputer/feature selection chỉ fit trên train chưa?
5. Điểm số tăng theo chiều bất thường đã được thống nhất chưa?
6. Ngưỡng được chọn bằng validation phù hợp với tỷ lệ báo động giả hoặc ngân sách chưa?
7. Đã báo precision/recall hoặc tỷ lệ cảnh báo được review chưa?
8. Đã kiểm tra các nhóm hợp lệ nhưng hiếm để tránh gắn nhãn bất thường oan chưa?
9. Có cơ chế lưu score, phiên bản model, ngưỡng và lý do cảnh báo không?
10. Có quy trình theo dõi drift và cập nhật dữ liệu normal không?

## 10. Bài tập tự luyện

Hãy tự giải trước khi xem gợi ý đối chiếu.

### Bài 1 — Chọn đúng bài toán

Một nhà máy có 6 tháng dữ liệu máy móc đã được kỹ sư xác nhận là vận hành bình thường. Từ tháng thứ bảy, hệ thống cần phát hiện các trạng thái mới khác thường.

a. Nên bắt đầu với outlier detection, novelty detection hay phân loại lớp hiếm?

b. Vì sao chất lượng tập train quan trọng?

c. Nếu phát hiện trong tập sáu tháng đầu có một số sự cố chưa được gắn nhãn, giả định nào bị ảnh hưởng?

### Bài 2 — Tập huấn luyện có lẫn bất thường

Một kho dữ liệu truy cập chứa 98% phiên bình thường và 2% phiên đáng ngờ, nhưng chưa có nhãn xác nhận.

a. Outlier detection có phù hợp để thử không?

b. Vì sao không nên coi 2% là tỷ lệ bất thường chắc chắn?

c. Nêu một cách kiểm tra cảnh báo.

### Bài 3 — Rare class không phải anomaly

Một ngân hàng có 0,3% khách hàng doanh nghiệp lớn. Nhóm này có giao dịch khác hẳn khách hàng cá nhân nhưng đều hợp lệ.

a. Vì sao không nên tự động coi nhóm này là anomaly?

b. Nếu mục tiêu là nhận diện khách hàng doanh nghiệp lớn, nên dùng cách tiếp cận nào khi đã có nhãn?

c. Nêu hai metric phù hợp.

### Bài 4 — Hiệu chỉnh ngưỡng

Điểm anomaly trên tập validation normal có phân vị 99% bằng 0,72. Một mẫu mới có điểm 0,80.

a. Theo ngưỡng minh họa, mẫu có bị cảnh báo không?

b. Phân vị 99% nói gì về false alarm trên tập validation?

c. Vì sao không bảo đảm false alarm production luôn bằng 1%?

### Bài 5 — Đọc chiều điểm số

Trong scikit-learn, một mô hình trả decision_function(x) = -0,4 và một mẫu khác có giá trị 0,2.

a. Với Isolation Forest, One-Class SVM hoặc LOF novelty mode, dấu âm thường biểu thị gì?

b. Nếu định nghĩa anomaly score bằng số đối của decision function, mẫu nào bất thường hơn?

c. Vì sao cần kiểm tra quy ước của estimator thay vì mặc định mọi score đều cùng chiều?

### Bài 6 — Đánh giá khi lớp hiếm

Một bộ phân loại có accuracy 99,5%, nhưng lớp cần phát hiện chỉ chiếm 0,5%.

a. Accuracy có đủ để kết luận mô hình tốt không?

b. Nêu ít nhất ba metric hoặc thông tin nên báo.

c. Vì sao cần chọn threshold trên validation?

### Gợi ý tự đối chiếu

**Bài 1.** a. Novelty detection, vì tập train được xác nhận là normal và mục tiêu là phát hiện quan sát mới. b. Sự cố lọt vào train có thể bị học thành hành vi bình thường. c. Giả định train sạch bị vi phạm; cần điều tra/làm sạch hoặc cân nhắc outlier detection và đánh giá lại.

**Bài 2.** a. Có thể thử outlier detection vì tập có thể chứa cả normal và bất thường. b. Chưa có nhãn nên không biết chắc 2% đó là bất thường; contamination chỉ là giả định hoặc cách đặt threshold. c. Review chuyên gia các điểm score cao và một mẫu ngẫu nhiên điểm score thấp, rồi ghi lại kết quả xác nhận.

**Bài 3.** a. Nhóm hiếm có thể hợp lệ; hiếm không đồng nghĩa bất thường. b. Phân loại có giám sát nếu đã có nhãn tin cậy. c. Precision, recall, F1, average precision/PR-AUC hoặc chi phí phân loại.

**Bài 4.** a. Có, vì 0,80 lớn hơn 0,72. b. Khoảng 1% mẫu normal validation nằm ở phía score từ phân vị đó trở lên, tùy cách tính phân vị và ties. c. Phân phối vận hành có thể thay đổi, validation hữu hạn và dữ liệu tương lai có thể khác.

**Bài 5.** a. Dấu âm thường biểu thị outlier/novelty theo decision function của các estimator này. b. Điểm -0,4 tạo anomaly score 0,4; điểm 0,2 tạo anomaly score -0,2, nên mẫu đầu bất thường hơn. c. Một số hàm như score_samples có thể dùng chiều ngược; cần xem tài liệu estimator và thống nhất chiều trước khi so sánh.

**Bài 6.** a. Không; mô hình luôn dự đoán lớp đa số cũng có thể đạt accuracy rất cao. b. Precision, recall, F1, average precision/PR-AUC, confusion matrix và số false negative/false positive. c. Threshold ảnh hưởng đánh đổi precision-recall và chi phí; chọn trên test sẽ rò rỉ thông tin đánh giá.

## Tổng kết

Outlier detection tìm điểm lệch trong một tập có thể đã lẫn bất thường; novelty detection học vùng normal từ dữ liệu huấn luyện sạch rồi đánh giá quan sát mới; phân loại lớp hiếm học từ nhãn đã biết và không đồng nhất lớp hiếm với lỗi. Isolation Forest cô lập điểm bằng cây ngẫu nhiên, LOF so sánh mật độ cục bộ và One-Class SVM học biên của vùng dữ liệu. Điểm bất thường thường chỉ là score xếp hạng, cần hiệu chỉnh ngưỡng trên validation phù hợp với false alarm hoặc ngân sách điều tra. Khi có nhãn, hãy đánh giá precision, recall, PR-AUC và chi phí sai lầm; khi thiếu nhãn, kết hợp review chuyên gia, độ ổn định và theo dõi vận hành. Luôn kiểm tra giả định về dữ liệu train trước khi chọn thuật toán.
