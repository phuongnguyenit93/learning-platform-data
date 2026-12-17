# Mini-batch K-means cho dữ liệu có quy mô lớn

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích mục tiêu của K-means và cách Mini-batch K-means cập nhật tâm cụm bằng các lô dữ liệu nhỏ.
2. So sánh chi phí tính toán và bộ nhớ của K-means đầy đủ với Mini-batch K-means khi số mẫu tăng.
3. Phân tích ảnh hưởng của batch size, khởi tạo tâm cụm, số lượt quét dữ liệu và tiêu chí dừng.
4. Dùng MiniBatchKMeans của scikit-learn để fit trên tập dữ liệu lớn hoặc cập nhật theo luồng bằng partial_fit.
5. Chọn số cụm và đánh giá chất lượng phân cụm bằng inertia, silhouette, kích thước cụm và độ ổn định.
6. Xử lý các vấn đề về scale đặc trưng, dữ liệu sparse, chiều cao, ngoại lệ và cụm có kích thước khác nhau.
7. Thiết kế quy trình đánh giá trên dữ liệu chưa dùng để fit, tránh leakage và ghi nhận chi phí vận hành.

Bài thuộc chương **Phân cụm** của module **AI_MACHINE_LEARNING**. K-means là phương pháp phân cụm phổ biến, nhưng việc lặp qua toàn bộ dữ liệu để gán cụm và cập nhật tâm có thể tốn thời gian khi số mẫu rất lớn. Mini-batch K-means cập nhật tâm cụm từ từng lô nhỏ, giúp giảm chi phí mỗi bước và hỗ trợ xử lý dữ liệu theo luồng. Đổi lại, nghiệm có thể kém chính xác hoặc nhạy với khởi tạo và cách lấy batch hơn K-means đầy đủ.

## 1. Ôn lại mục tiêu của K-means

Cho tập dữ liệu gồm \(n\) điểm \(x_1,\ldots,x_n\), cần chia thành \(K\) cụm. Mỗi cụm có một tâm \(\mu_k\). K-means tối thiểu hóa tổng bình phương khoảng cách từ mỗi điểm đến tâm cụm gần nhất:

\[
\boxed{J=\sum_{i=1}^{n}\min_{k\in\{1,\ldots,K\}}
\lVert x_i-\mu_k\rVert_2^2.}
\]

Thuật toán Lloyd thường lặp hai bước:

1. **Assignment:** gán mỗi điểm vào tâm gần nhất.
2. **Update:** tính lại tâm của mỗi cụm bằng trung bình các điểm được gán vào cụm đó.

Lặp cho đến khi tâm gần như không đổi, đạt số vòng lặp tối đa hoặc mức cải thiện đủ nhỏ.

### Chi phí của một vòng lặp K-means đầy đủ

Với dữ liệu có \(n\) mẫu, \(d\) đặc trưng và \(K\) tâm, bước tính khoảng cách và gán cụm có chi phí gần:

\[
O(nKd).
\]

Nếu thuật toán chạy \(I\) vòng lặp, chi phí phần assignment có thể được ước lượng sơ bộ là:

\[
O(InKd).
\]

Đây là mô tả bậc lớn cho dữ liệu dense; chi phí thực tế còn phụ thuộc số vòng lặp, cấu trúc dữ liệu, phần cứng và cách tối ưu phép tính khoảng cách. Dữ liệu được lưu trong RAM cũng cần khoảng \(O(nd)\) phần tử nếu dense, ngoài bộ nhớ cho tâm, nhãn và mảng trung gian.

Khi \(n\) lên đến hàng triệu hoặc dữ liệu đến liên tục, lặp qua toàn bộ tập nhiều lần có thể trở thành nút thắt.

## 2. Ý tưởng của Mini-batch K-means

Mini-batch K-means thay việc cập nhật tâm bằng toàn bộ \(n\) mẫu ở mỗi bước bằng một batch nhỏ gồm \(b\) mẫu:

1. Lấy ngẫu nhiên hoặc đọc một batch \(B_t\) gồm \(b\) điểm.
2. Gán từng điểm trong batch vào tâm gần nhất.
3. Cập nhật các tâm dựa trên những điểm của batch vừa được gán.
4. Chuyển sang batch tiếp theo và tiếp tục cập nhật.

Với \(b\ll n\), số phép tính khoảng cách ở một bước giảm từ khoảng \(O(nKd)\) xuống \(O(bKd)\).

~~~text
Dữ liệu lớn
    |
    v
Lấy batch B1 ----> Gán cụm ----> Cập nhật tâm
                                      |
Lấy batch B2 ----> Gán cụm ----> Cập nhật tâm
                                      |
Lấy batch B3 ----> Gán cụm ----> Cập nhật tâm
                                      |
                                     ...
                                      |
                                      v
                         Kiểm tra hội tụ / dừng
~~~

Mini-batch không nhất thiết đọc toàn bộ dữ liệu trong mỗi lần cập nhật. Khi dùng fit, estimator có thể lặp qua nhiều batch trong nhiều lượt quét dữ liệu. Khi dùng partial_fit, người gọi chủ động đưa từng batch vào, phù hợp với dữ liệu được đọc từ file, kho dữ liệu hoặc luồng sự kiện.

## 3. Cách cập nhật tâm cụm

Giả sử batch hiện tại có \(m_k\) điểm được gán vào cụm \(k\), và trung bình của các điểm đó là \(\bar{x}_{B,k}\). Nếu trước batch, cụm đã tích lũy \(N_k\) điểm với tâm \(\mu_k\), cập nhật trung bình tích lũy có thể viết:

\[
N_k' = N_k+m_k,
\]

\[
\boxed{\mu_k'=
\mu_k+\frac{m_k}{N_k+m_k}
(\bar{x}_{B,k}-\mu_k).}
\]

Công thức cho thấy tâm mới dịch chuyển về phía trung bình batch; batch càng đóng góp nhiều điểm so với lượng thông tin đã tích lũy, mức cập nhật càng lớn.

Đây là trực giác cập nhật trung bình trực tuyến. Triển khai MiniBatchKMeans có các cơ chế theo dõi số lượng quan sát và xử lý tâm ít được sử dụng; không nên giả định mọi thư viện đều dùng đúng cùng một chi tiết nội bộ.

### So sánh cập nhật đầy đủ và mini-batch

| Đặc điểm | K-means đầy đủ | Mini-batch K-means |
|---|---|---|
| Dữ liệu dùng ở một lần cập nhật | Toàn bộ tập | Một batch nhỏ |
| Số phép tính khoảng cách mỗi bước | Khoảng \(O(nKd)\) | Khoảng \(O(bKd)\) |
| Bộ nhớ dữ liệu bổ sung mỗi bước | Có thể cần nhãn/khoảng cách cho \(n\) mẫu | Thường chỉ cần batch, tâm và trạng thái cập nhật |
| Tốc độ cập nhật | Chậm hơn khi \(n\) rất lớn | Thường nhanh hơn |
| Độ ổn định nghiệm | Cập nhật dựa trên toàn bộ tập | Có nhiễu do batch |
| Phù hợp dữ liệu luồng | Không thuận tiện | Có thể dùng partial_fit |

Mini-batch thường giảm chi phí tính toán và bộ nhớ trung gian, nhưng không tự động làm toàn bộ hệ thống có bộ nhớ hằng số. Tâm cụm vẫn cần \(O(Kd)\) phần tử; nếu dữ liệu dense được nạp toàn bộ trước khi fit, bản thân dữ liệu vẫn cần \(O(nd)\) bộ nhớ.

## 4. Độ phức tạp theo batch size

Gọi \(b\) là số mẫu trong batch. Chi phí gán cụm cho một batch gần:

\[
O(bKd).
\]

Nếu xử lý \(n\) mẫu một lượt, số batch xấp xỉ \(\lceil n/b\rceil\). Tổng số phép tính khoảng cách trong một lượt quét vẫn cùng bậc \(O(nKd)\), nhưng cập nhật theo batch cho phép:

- Giảm kích thước mảng trung gian.
- Cập nhật tâm sớm mà không phải chờ tính xong toàn bộ tập.
- Dừng hoặc xử lý thêm dữ liệu theo luồng.
- Giảm số lượt quét dữ liệu cần thiết trong nhiều tình huống thực tế.

Vì vậy, không nên diễn giải Mini-batch như một thuật toán luôn giảm tổng công việc xuống \(O(bKd)\) cho toàn bộ tập. \(O(bKd)\) là chi phí của **một bước trên một batch**; tổng chi phí phụ thuộc số batch và số lượt quét.

### Bộ nhớ

Với dữ liệu dense, phần bộ nhớ bổ sung chính thường gồm:

- Batch đầu vào: khoảng \(O(bd)\).
- Tâm cụm: \(O(Kd)\).
- Nhãn và khoảng cách trong batch: khoảng \(O(b)\) hoặc các mảng có kích thước tương tự.
- Trạng thái đếm/cập nhật: khoảng \(O(K)\).

Ước lượng trực giác:

\[
O(bd+Kd+b).
\]

Đây không bao gồm bộ nhớ lưu toàn bộ dữ liệu nếu dữ liệu đã được nạp sẵn trong RAM, cũng không bao gồm các bản sao do preprocessing hoặc thư viện tạo ra.

## 5. Chọn batch size

Batch size điều khiển lượng dữ liệu dùng trong mỗi lần cập nhật:

- **Batch nhỏ:** ít bộ nhớ, cập nhật nhanh, nhưng tâm cụm thay đổi nhiễu hơn.
- **Batch lớn:** ước lượng trung bình batch ổn định hơn, nhưng mỗi lần cập nhật tốn thời gian và bộ nhớ hơn.

Ví dụ với 1.000.000 mẫu:

| Batch size | Số batch trong một lượt quét (xấp xỉ) | Đặc điểm |
|---:|---:|---|
| 128 | 7.813 | Nhiều cập nhật nhỏ, overhead cao hơn |
| 512 | 1.954 | Batch vừa, dễ thử nghiệm |
| 1.024 | 977 | Ít batch hơn, cần thêm RAM |
| 4.096 | 245 | Cập nhật lớn, tốn bộ nhớ hơn |
| 8.192 | 123 | Batch lớn, có thể giảm nhiễu cập nhật nhưng ít linh hoạt hơn |

Các số chỉ minh họa số batch; batch cuối có thể nhỏ hơn. Không có một batch size tối ưu cho mọi phần cứng hoặc dữ liệu.

### Quy trình chọn batch size

1. Xác định RAM khả dụng sau khi trừ dữ liệu, tiến trình khác và các bước preprocessing.
2. Chọn một batch size nhỏ hơn giới hạn bộ nhớ an toàn.
3. Thử tăng dần batch size và đo thời gian mỗi lượt quét, tổng thời gian, inertia và chất lượng validation.
4. Kiểm tra độ ổn định theo random seed.
5. Chọn mức có trade-off phù hợp giữa tốc độ, bộ nhớ và chất lượng.

Batch size lớn không nhất thiết tạo cụm tốt hơn. Nếu batch liên tục thiếu một nhóm hiếm hoặc dữ liệu đến theo thứ tự có cấu trúc, tâm cụm có thể lệch.

## 6. Khởi tạo tâm cụm

K-means nhạy với vị trí tâm ban đầu. Khởi tạo kém có thể khiến thuật toán hội tụ vào nghiệm cục bộ không tốt hoặc bỏ sót một cụm.

Các cách khởi tạo thường gặp:

- **Random:** chọn tâm ban đầu theo quy tắc ngẫu nhiên.
- **k-means++:** chọn tâm có chủ đích để các tâm ban đầu cách nhau tương đối xa.
- **Khởi tạo từ tâm đã biết:** hữu ích khi cập nhật mô hình định kỳ hoặc có tâm từ phiên bản trước.

Mini-batch K-means thường hỗ trợ k-means++ và số lần khởi tạo qua tham số init và n_init. Việc khởi tạo có thể tốn chi phí riêng, nhất là khi dữ liệu lớn. Tham số init_size điều khiển số mẫu dùng để khởi tạo trong các phiên bản scikit-learn có hỗ trợ.

### Vì sao cần init_size?

Nếu chỉ dùng một tập khởi tạo quá nhỏ:

- Có thể không đại diện đủ các cụm.
- Cụm hiếm có thể không được chọn làm tâm ban đầu.
- Các tâm có thể nằm quá gần nhau.

Tập khởi tạo lớn hơn thường giúp có nhiều cơ hội quan sát cấu trúc dữ liệu, nhưng tăng chi phí khởi tạo. Hãy dùng mẫu đại diện, giữ được các nhóm quan trọng và kiểm tra kết quả qua nhiều seed.

### n_init

Chạy nhiều lần khởi tạo có thể giảm rủi ro mắc vào nghiệm kém. Đổi lại, chi phí fit tăng gần theo số lần khởi tạo. Khi dùng MiniBatchKMeans, API có thể cho phép n_init="auto" ở các phiên bản mới; để kết quả và thời gian dễ kiểm soát giữa môi trường, có thể đặt số nguyên tường minh và kiểm tra phiên bản scikit-learn.

## 7. Tiêu chí dừng và số lượt quét

MiniBatchKMeans có thể dừng theo:

- Số lượt lặp tối đa (max_iter).
- Không còn cải thiện đáng kể theo tiêu chí nội bộ (max_no_improvement).
- Mức dịch chuyển tâm tương đối nhỏ (tol).

Trong scikit-learn, max_iter biểu thị số lượt quét tối đa qua dữ liệu khi dùng fit; đây không phải số batch. Mỗi lượt có thể gồm nhiều batch.

max_no_improvement cho phép dừng khi chỉ số inertia theo dõi không cải thiện trong một số batch liên tiếp. tol điều khiển ngưỡng dựa trên chuyển động của tâm. Cách đánh giá nội bộ cụ thể phụ thuộc API/phiên bản.

Không nên đặt số vòng quá thấp chỉ để giảm thời gian. Cũng không nên chạy rất nhiều lượt mà không kiểm tra xem tâm và chất lượng đã ổn định hay chưa.

## 8. Các tham số MiniBatchKMeans trong scikit-learn

| Tham số | Ý nghĩa |
|---|---|
| n_clusters | Số cụm \(K\) |
| init | Phương pháp hoặc ma trận tâm khởi tạo |
| n_init | Số lần khởi tạo/thử nghiệm khi dùng fit |
| max_iter | Số lượt quét tối đa qua dữ liệu khi fit |
| batch_size | Số mẫu trong mỗi mini-batch |
| init_size | Số mẫu dùng cho bước khởi tạo, nếu áp dụng |
| max_no_improvement | Số batch liên tiếp không cải thiện trước khi dừng sớm |
| tol | Ngưỡng dừng dựa trên chuyển động tâm |
| reassignment_ratio | Ngưỡng liên quan đến việc gán lại tâm có số lượng quan sát thấp |
| compute_labels | Có tính nhãn và inertia trên toàn bộ dữ liệu sau khi fit hay không |
| random_state | Seed để tái lập khởi tạo và lấy mẫu |

### Reassignment ratio

Một tâm có thể nhận rất ít điểm nếu khởi tạo không tốt hoặc cụm tương ứng hiếm. reassignment_ratio cho phép thuật toán xem xét gán lại những tâm có số lượng tích lũy thấp tương đối so với tâm được dùng nhiều nhất.

- Giá trị quá cao có thể khiến tâm bị thay thế thường xuyên.
- Giá trị quá thấp có thể giữ lại tâm gần như không được sử dụng.
- Đặt bằng 0 có thể vô hiệu hóa cơ chế reassignment trong các phiên bản hỗ trợ.

Không nên thay đổi tham số này nếu chưa quan sát kích thước cụm, số lượng điểm được gán và hiện tượng tâm chết (dead centers).

### compute_labels

Khi compute_labels=True, estimator tính nhãn và inertia trên toàn bộ dữ liệu sau khi hoàn tất fit. Việc này có thể tốn thêm một lượt tính khoảng cách.

Khi compute_labels=False, inertia được ước lượng từ các batch theo cơ chế nội bộ thay vì tính đầy đủ trên toàn bộ tập. Nếu cần báo cáo inertia chính xác trên tập đánh giá, hãy tự dự đoán nhãn và tính tổng bình phương khoảng cách trên tập đó.

## 9. Dùng fit và partial_fit khác nhau thế nào?

### fit

fit(X) nhận dữ liệu đầu vào và tự lặp qua các mini-batch theo cấu hình. Cách này phù hợp khi tập dữ liệu có thể được cung cấp dưới dạng ma trận hoặc sparse matrix trong bộ nhớ.

### partial_fit

partial_fit(X_batch) cập nhật tâm bằng một batch do người gọi cung cấp. Có thể gọi lặp nhiều lần, mỗi lần đọc một phần dữ liệu:

1. Tạo estimator.
2. Gọi partial_fit lần đầu bằng batch đủ lớn và có tính đại diện để khởi tạo tâm.
3. Đọc các batch tiếp theo và gọi partial_fit.
4. Theo dõi chất lượng trên một tập validation cố định.
5. Dừng khi đã xử lý đủ dữ liệu hoặc tiêu chí giám sát đạt yêu cầu.

Khác với fit, partial_fit không tự quét toàn bộ dữ liệu nhiều epoch và tự chọn số lượt lặp cho luồng của bạn. Người gọi quyết định số lần và thứ tự đưa batch vào.

### Cẩn thận với batch đầu tiên

Batch đầu cần có ít nhất \(K\) mẫu hợp lệ để khởi tạo \(K\) tâm, và nên đại diện cho phân bố dữ liệu. Nếu batch đầu chỉ đến từ một khu vực hoặc một thời điểm, tâm ban đầu có thể thiên lệch. Có thể dùng một mẫu khởi tạo riêng có tính đại diện, sau đó tiếp tục cập nhật theo luồng.

## 10. Ví dụ Python: MiniBatchKMeans trên dữ liệu train

Ví dụ tạo dữ liệu tổng hợp, chia train/validation, scale đặc trưng rồi fit MiniBatchKMeans. Nhãn gốc chỉ dùng để minh họa đánh giá ngoài, không được truyền vào thuật toán phân cụm.

~~~python
import time
import numpy as np

from sklearn.datasets import make_blobs
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import StandardScaler
from sklearn.cluster import MiniBatchKMeans
from sklearn.metrics import silhouette_score, adjusted_rand_score

X, y_reference = make_blobs(
    n_samples=100_000,
    centers=6,
    n_features=10,
    cluster_std=1.5,
    random_state=42,
)

X_train, X_valid, y_train_ref, y_valid_ref = train_test_split(
    X,
    y_reference,
    test_size=0.2,
    random_state=42,
    stratify=y_reference,
)

# Fit scaler trên train; validation chỉ transform.
scaler = StandardScaler()
X_train_scaled = scaler.fit_transform(X_train)
X_valid_scaled = scaler.transform(X_valid)

model = MiniBatchKMeans(
    n_clusters=6,
    init="k-means++",
    n_init=3,
    batch_size=1024,
    max_iter=100,
    max_no_improvement=10,
    random_state=42,
    compute_labels=True,
)

start = time.perf_counter()
model.fit(X_train_scaled)
fit_seconds = time.perf_counter() - start

valid_labels = model.predict(X_valid_scaled)
valid_distances = model.transform(X_valid_scaled)
valid_inertia = np.square(valid_distances.min(axis=1)).sum()

# Silhouette tính trên mẫu con để giảm chi phí.
silhouette = silhouette_score(
    X_valid_scaled,
    valid_labels,
    sample_size=5000,
    random_state=42,
)

# Chỉ dùng nhãn tham chiếu sau khi phân cụm để đánh giá ngoài.
ari = adjusted_rand_score(y_valid_ref, valid_labels)

print("Fit seconds:", round(fit_seconds, 3))
print("Train inertia:", model.inertia_)
print("Validation inertia:", valid_inertia)
print("Validation silhouette:", round(silhouette, 4))
print("Validation ARI (reference labels):", round(ari, 4))
print("Iterations:", model.n_iter_)
print("Cluster centers:", model.cluster_centers_.shape)
~~~

### Cách diễn giải

- Inertia thấp hơn thường cho biết các điểm gần tâm hơn, nhưng inertia luôn có xu hướng giảm khi tăng số cụm; không dùng nó một mình để chọn K.
- Silhouette cao hơn thường cho thấy cụm tách biệt tốt hơn theo khoảng cách đã chọn, nhưng cần xem cả kích thước cụm và hình dạng dữ liệu.
- ARI chỉ có ý nghĩa khi có nhãn tham chiếu bên ngoài; nó không được dùng để fit MiniBatchKMeans.
- Thời gian fit phụ thuộc phần cứng, batch size, khởi tạo và số lượt lặp; không so số đo giữa các máy khác nhau mà không ghi điều kiện.

## 11. Ví dụ Python: cập nhật dữ liệu theo luồng bằng partial_fit

Khi dữ liệu được đọc từng phần từ file hoặc hệ thống lưu trữ, có thể cập nhật tâm theo từng batch. Ví dụ dưới dùng mảng đã có sẵn để minh họa vòng lặp; trong hệ thống thực, thay vòng lặp bằng iterator đọc từng chunk.

~~~python
import numpy as np
from sklearn.cluster import MiniBatchKMeans

# X_train_scaled đã được scale bằng scaler fit trên dữ liệu train.
# Batch đầu cần đủ mẫu để khởi tạo tất cả các cụm.
n_clusters = 6
batch_size = 1024

stream_model = MiniBatchKMeans(
    n_clusters=n_clusters,
    init="k-means++",
    batch_size=batch_size,
    random_state=42,
)

for start in range(0, len(X_train_scaled), batch_size):
    batch = X_train_scaled[start:start + batch_size]
    if len(batch) == 0:
        continue
    stream_model.partial_fit(batch)

stream_labels = stream_model.predict(X_valid_scaled)
print("Centers:", stream_model.cluster_centers_.shape)
print("Validation labels:", stream_labels.shape)
~~~

Lưu ý:

- Với partial_fit, mỗi lần gọi xử lý batch đã truyền; không tự chạy nhiều epoch qua toàn bộ dữ liệu.
- Nếu chỉ đưa dữ liệu theo thứ tự thời gian một lần, các tâm có thể phản ánh mạnh dữ liệu đến sớm. Có thể xáo trộn train khi phù hợp, hoặc dùng nhiều lượt quét nếu dữ liệu có thể đọc lại.
- Batch đầu cần ít nhất K mẫu hợp lệ; nên có đủ đại diện cho các nhóm.
- n_init chủ yếu liên quan quá trình fit có nhiều lần khởi tạo; partial_fit là quy trình cập nhật tuần tự và không thực hiện nhiều lần khởi tạo độc lập theo cách tương tự fit.
- Nếu scaler cũng phải học từ luồng, cần thiết kế một bước fit thống kê trên dữ liệu train hoặc dùng bộ tiền xử lý incremental phù hợp; không fit scaler trên validation/test.

## 12. Chọn số cụm K

MiniBatchKMeans vẫn cần chọn trước K. Một số cách khảo sát:

### Elbow method

Fit các mô hình với nhiều giá trị K, ghi lại inertia. Khi K tăng, inertia không tăng và thường giảm. Điểm gấp khúc có thể gợi ý mức K hợp lý, nhưng không phải lúc nào cũng rõ.

### Silhouette score

Silhouette của một điểm so sánh độ gần với cụm của chính nó và độ gần với cụm khác:

\[
s(i)=\frac{b(i)-a(i)}{\max(a(i),b(i))},
\]

trong đó \(a(i)\) là khoảng cách trung bình đến điểm cùng cụm, \(b(i)\) là khoảng cách trung bình nhỏ nhất đến một cụm khác. Giá trị gần 1 thường tốt; gần 0 cho thấy điểm nằm gần ranh giới; âm có thể cho thấy gán cụm chưa phù hợp.

Tính silhouette chính xác trên hàng triệu mẫu có thể tốn chi phí lớn vì cần nhiều khoảng cách giữa các cặp điểm. Dùng mẫu con đại diện hoặc các metric thay thế phù hợp.

### Kích thước và ý nghĩa cụm

Kiểm tra:

- Số điểm mỗi cụm.
- Tỷ lệ cụm quá nhỏ hoặc rỗng.
- Tâm cụm và đặc trưng nổi bật.
- Độ ổn định qua seed hoặc batch order.
- Khả năng sử dụng của cụm trong nghiệp vụ.

Không chọn K chỉ vì một metric nội bộ đạt cực đại. Cụm có thể tốt về hình học nhưng không hữu ích cho mục tiêu phân tích.

## 13. Inertia và đánh giá trên tập validation

Inertia trên tập X được tính:

\[
I(X)=\sum_{i=1}^{n}
\min_{k}\lVert x_i-\mu_k\rVert_2^2.
\]

Với tập validation:

1. Dùng scaler đã fit trên train để transform validation.
2. Dùng tâm đã fit trên train để gán cụm cho validation.
3. Tính khoảng cách từ từng điểm validation đến tâm gần nhất.
4. Cộng bình phương khoảng cách nhỏ nhất.

Không fit lại tâm trên validation nếu mục tiêu là đo khả năng gán cụm cho dữ liệu mới. Nếu fit trên toàn bộ dữ liệu để khám phá sau khi đánh giá xong, cần ghi rõ mục tiêu khác với đánh giá generalization.

### So sánh các K

| K | Train inertia | Validation inertia | Silhouette | Cụm nhỏ nhất | Nhận xét |
|---:|---:|---:|---:|---:|---|
| 3 | Đo | Đo | Đo | Đo | Có thể gộp các nhóm khác nhau |
| 4 | Đo | Đo | Đo | Đo | Kiểm tra mức cải thiện |
| 5 | Đo | Đo | Đo | Đo | Kiểm tra cụm nhỏ |
| 6 | Đo | Đo | Đo | Đo | Đối chiếu với hiểu biết miền |
| 7 | Đo | Đo | Đo | Đo | Xem có chia quá vụn không |

Bảng là mẫu ghi kết quả, không chứa số đo giả định. So sánh phải dùng cùng preprocessing, cùng split và cùng điều kiện khởi tạo/tuning hợp lý.

## 14. Tiền xử lý dữ liệu trước khi phân cụm

K-means dùng khoảng cách Euclidean nên chất lượng phụ thuộc mạnh vào cách biểu diễn dữ liệu.

### Scale đặc trưng số

Nếu một feature có đơn vị hàng nghìn và feature khác nằm trong [0,1], feature có thang đo lớn có thể chi phối khoảng cách. StandardScaler thường được dùng khi dữ liệu phù hợp với chuẩn hóa theo trung bình và độ lệch chuẩn.

Nếu có ngoại lệ mạnh, StandardScaler có thể bị ảnh hưởng. Có thể khảo sát RobustScaler hoặc biến đổi phù hợp, nhưng phải đánh giá ảnh hưởng đến hình dạng cụm.

### Dữ liệu phân loại

One-hot encoding tạo vector nhị phân, nhưng khoảng cách Euclidean giữa các tổ hợp category có thể không phản ánh đúng độ tương tự nghiệp vụ. Cần cân nhắc metric/thuật toán phù hợp với dữ liệu hỗn hợp thay vì mặc định dùng K-means.

### Dữ liệu thưa và văn bản

MiniBatchKMeans hỗ trợ dữ liệu sparse trong scikit-learn. Tuy nhiên:

- Tâm cụm có thể là biểu diễn dense với kích thước \(K\times d\), nên chiều rất lớn vẫn tiêu tốn RAM.
- Với TF-IDF, thường cần chuẩn hóa nhất quán và có thể dùng TruncatedSVD để giảm chiều trước khi phân cụm.
- Nếu dùng L2 normalization cho văn bản, cần hiểu rằng K-means vẫn tối ưu khoảng cách Euclidean đến tâm; nó không hoàn toàn tương đương spherical K-means.

### Thiếu dữ liệu và ngoại lệ

K-means không xử lý NaN trực tiếp trong nhiều pipeline thông thường; cần imputation hoặc loại bản ghi theo quy tắc có căn cứ. Ngoại lệ xa tâm có thể kéo centroid khỏi vùng tập trung của cụm; cần kiểm tra phân phối khoảng cách và cách xử lý outlier.

## 15. Mini-batch K-means có phù hợp mọi hình dạng cụm không?

Không. Mini-batch thay đổi cách tối ưu K-means, không thay đổi giả định hình học cơ bản:

- Cụm được mô tả bằng một tâm (centroid).
- Khoảng cách Euclidean là tiêu chí mặc định.
- Thuật toán phù hợp hơn với cụm có dạng tương đối lồi/đặc và kích thước/độ phân tán không quá chênh lệch.

Nó có thể hoạt động kém với:

- Cụm hình vòng cung hoặc hình dạng phi lồi.
- Cụm có mật độ rất khác nhau.
- Cụm có kích thước chênh lệch mạnh.
- Dữ liệu có nhiều ngoại lệ.
- Đặc trưng không gian Euclidean không phản ánh ý nghĩa tương tự.

Khi hình dạng cụm không phù hợp, cân nhắc DBSCAN/HDBSCAN, Gaussian Mixture, spectral clustering hoặc thuật toán dành cho dữ liệu hỗn hợp. Việc chọn thuật toán phải dựa trên giả định và quy mô, vì một số phương pháp khác có chi phí bộ nhớ/thời gian cao hơn.

## 16. Dữ liệu thay đổi theo thời gian và concept drift

Trong hệ thống thực, phân bố dữ liệu có thể thay đổi:

- Người học mới có hành vi khác cohort cũ.
- Danh mục khóa học hoặc sản phẩm thay đổi.
- Quy trình thu thập dữ liệu hoặc thiết bị thay đổi.
- Các cụm cũ tách ra hoặc hợp nhất.

Với partial_fit, tâm cụm tiếp tục được cập nhật theo batch mới. Tuy nhiên, việc cập nhật liên tục không tự giải quyết mọi dạng drift:

- Nếu tâm tích lũy quá nhiều lịch sử, dữ liệu mới có thể khó làm thay đổi tâm đủ nhanh.
- Nếu batch mới không đại diện, tâm có thể lệch theo một luồng ngắn hạn.
- Nếu số cụm thực tế thay đổi, giữ nguyên K có thể không còn phù hợp.

Nên theo dõi inertia trên cửa sổ thời gian, kích thước cụm, khoảng cách đến tâm, phân bố đặc trưng và độ ổn định. Khi có drift rõ, cân nhắc khởi tạo lại hoặc huấn luyện lại theo cửa sổ dữ liệu được định nghĩa.

## 17. Các lỗi thường gặp

| Lỗi | Vì sao không tốt | Cách khắc phục |
|---|---|---|
| Cho rằng một batch là toàn bộ quá trình fit | Tổng công việc phụ thuộc số batch và số lượt quét | Phân biệt chi phí mỗi batch và toàn bộ epoch |
| Chọn batch size lớn nhất có thể | Có thể hết RAM và cập nhật kém linh hoạt | Đo trade-off batch size |
| Dùng batch đầu không đại diện với partial_fit | Tâm khởi tạo thiên lệch | Chọn mẫu khởi tạo đa dạng, đủ K điểm |
| Chỉ chạy một seed | Có thể gặp nghiệm cục bộ hoặc cụm chết | Thử nhiều seed và so độ ổn định |
| Chọn K bằng inertia thấp nhất | Inertia luôn giảm khi tăng K | Dùng elbow, silhouette, kích thước và ý nghĩa cụm |
| Tính silhouette trên hàng triệu mẫu mà không lấy mẫu | Chi phí cặp khoảng cách rất lớn | Dùng sample_size đại diện |
| Fit scaler trên cả train và validation | Rò rỉ thông tin phân phối validation | Fit preprocessing trên train |
| Đưa nhãn tham chiếu vào thuật toán | Biến đánh giá ngoài thành supervised leakage | Chỉ dùng nhãn sau khi phân cụm để đánh giá |
| Bỏ qua cụm rỗng/nhỏ | Kết quả có thể không hữu ích hoặc không ổn định | Theo dõi counts và reassignment |
| Dùng K-means cho cụm phi lồi | Giả định hình học không phù hợp | Thử thuật toán khác |
| Không theo dõi drift | Tâm cụm dần không còn đại diện | Đánh giá theo cửa sổ thời gian |

## 18. Bài tập tự kiểm tra

Hãy tự giải trước khi xem gợi ý.

### Bài 1 — Chi phí một batch

Một dữ liệu có \(K=20\) cụm, \(d=50\) đặc trưng và batch size \(b=2.000\).

1. Chi phí assignment của một batch có bậc lớn nào?
2. Nếu tăng batch size lên 4.000, số phép tính khoảng cách mỗi batch thay đổi thế nào?
3. Có thể kết luận tổng thời gian xử lý toàn bộ dữ liệu giảm một nửa không?

### Bài 2 — Bộ nhớ

Một tập có 5 triệu mẫu, 100 đặc trưng dense float32. So sánh bộ nhớ lưu dữ liệu toàn bộ với bộ nhớ lưu một batch 2.000 mẫu. Chưa tính tâm và bản sao.

### Bài 3 — Chọn batch size

Một máy có RAM hạn chế. Batch 4.096 cho inertia tốt hơn batch 256 nhưng thường xuyên gây memory pressure. Bạn sẽ chọn và đánh giá phương án nào?

### Bài 4 — partial_fit

Batch đầu của một luồng chỉ chứa người học mới thuộc một khóa học; các batch sau mới có dữ liệu từ nhiều khóa học. Vì sao kết quả có thể thiên lệch? Đề xuất cách khởi tạo và cập nhật.

### Bài 5 — Chọn K

Inertia giảm khi K tăng từ 3 đến 10, nhưng silhouette tốt nhất tại K=5; K=8 tạo hai cụm rất nhỏ. Bạn cần xem thêm những thông tin nào trước khi quyết định?

### Bài 6 — Đánh giá ngoài

Bạn có nhãn tham chiếu của một bộ dữ liệu tổng hợp. Hãy giải thích vì sao nhãn này không được đưa vào fit MiniBatchKMeans, nhưng có thể dùng để tính ARI sau khi dự đoán cụm.

### Gợi ý tự đối chiếu

1. Assignment một batch có bậc \(O(bKd)\). Tăng batch size gấp đôi làm số phép tính của một batch xấp xỉ gấp đôi. Tổng thời gian không nhất thiết giảm một nửa vì số batch giảm, số lượt quét, overhead, cache và hội tụ đều ảnh hưởng.
2. Dữ liệu có \(5.000.000\times100=500\) triệu phần tử; float32 cần khoảng 2 tỷ byte, xấp xỉ 2 GB thập phân. Batch 2.000 mẫu có 200.000 phần tử, khoảng 0,8 MB. Chưa tính tâm, nhãn và bản sao.
3. Chọn batch nhỏ hơn nếu nó nằm trong giới hạn RAM an toàn và chất lượng chấp nhận được; đo thời gian tổng, inertia/validation và độ ổn định. Có thể thử batch trung gian hoặc tối ưu preprocessing.
4. Tâm ban đầu được khởi tạo từ một phân bố hẹp nên các cụm khác có thể bị gán sai hoặc không có tâm thích hợp. Dùng mẫu khởi tạo đa dạng từ nhiều khóa học, sau đó xáo trộn batch nếu phù hợp hoặc dùng nhiều lượt cập nhật.
5. Xem validation inertia, kích thước cụm, khoảng cách giữa tâm, độ ổn định theo seed, ý nghĩa nghiệp vụ và mức độ tách biệt. Không chọn chỉ theo một metric.
6. Fit không dùng nhãn vì đây là phân cụm không giám sát. ARI đo mức tương đồng giữa phân hoạch dự đoán và nhãn tham chiếu, nên được dùng sau fit như một metric đánh giá ngoài.

## 19. Checklist triển khai Mini-batch K-means

| Hạng mục | Câu hỏi kiểm tra |
|---|---|
| Mục tiêu | Phân cụm phục vụ khám phá, phân khúc hay gán cụm cho dữ liệu mới? |
| Biểu diễn | Euclidean distance có phù hợp với dữ liệu và mục tiêu không? |
| Scale | Đặc trưng số đã được scale theo thống kê train chưa? |
| Thiếu dữ liệu | NaN và ngoại lệ đã có quy tắc xử lý chưa? |
| Số cụm | Đã khảo sát nhiều K bằng inertia, silhouette và kích thước cụm chưa? |
| Khởi tạo | init, init_size, n_init và random_state có được kiểm soát không? |
| Batch size | Batch có nằm trong ngân sách RAM và cho chất lượng ổn định không? |
| Số lượt | max_iter, max_no_improvement và tol có phù hợp không? |
| Tâm ít dùng | Có theo dõi cụm rỗng/nhỏ và reassignment không? |
| Streaming | Batch đầu partial_fit có đủ K mẫu và tính đại diện không? |
| Validation | Tâm chỉ fit trên train; validation được gán bằng tâm đã học chưa? |
| Metric | Có báo inertia, silhouette, cluster counts và độ ổn định không? |
| Quy mô | Có đo RAM, thời gian fit, throughput và latency predict không? |
| Drift | Có theo dõi phân bố batch mới và kế hoạch cập nhật tâm không? |
| Tái lập | Có lưu seed, scaler, tâm cụm, K, batch size và phiên bản thư viện không? |

**Ghi nhớ:** Mini-batch K-means cập nhật tâm bằng từng lô nhỏ, giúp giảm chi phí của một bước từ khoảng \(O(nKd)\) xuống \(O(bKd)\), với \(b\ll n\). Tổng công việc vẫn phụ thuộc số batch và số lượt quét; batch size lớn hơn cần nhiều RAM hơn, còn batch quá nhỏ làm cập nhật nhiễu. Hãy khởi tạo tâm bằng mẫu đại diện, scale đặc trưng đúng cách, chọn K bằng nhiều tiêu chí, dùng partial_fit khi dữ liệu đến theo luồng và đánh giá trên tập chưa dùng để fit.
