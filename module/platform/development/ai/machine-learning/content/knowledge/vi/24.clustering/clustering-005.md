# DBSCAN với mật độ, nhiễu và lựa chọn tham số

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích ý tưởng phân cụm dựa trên mật độ và phân biệt DBSCAN với K-means.
2. Phân biệt điểm lõi (core), điểm biên (border) và điểm nhiễu (noise).
3. Diễn giải lân cận epsilon, mật độ, density-reachable và density-connected.
4. Chọn `eps`, `min_samples` và metric khoảng cách dựa trên dữ liệu, thang đo và mục tiêu.
5. Dùng k-distance plot, kiểm tra độ nhạy tham số và hiểu giới hạn của heuristic.
6. Huấn luyện DBSCAN bằng scikit-learn, đọc nhãn cụm và phân tích noise.
7. Đánh giá kết quả bằng chỉ số nội tại, ngoại tại khi có nhãn tham chiếu và kiểm tra nghiệp vụ.
8. Nhận diện dữ liệu có mật độ thay đổi, không gian nhiều chiều, cụm chồng lấn và chi phí bộ nhớ.

Bài thuộc chương **Phân cụm** trong module **AI_MACHINE_LEARNING**. Module hướng tới chuyển bài toán thực tế thành bài toán tìm kiếm, suy luận hoặc học máy; chuẩn bị dữ liệu, xây dựng đặc trưng, huấn luyện và so sánh mô hình học máy cổ điển, phân tích sai số và khả năng khái quát hóa. DBSCAN (Density-Based Spatial Clustering of Applications with Noise) tìm các vùng có mật độ điểm đủ cao, mở rộng chúng thành cụm và để những điểm không thuộc vùng mật độ phù hợp ở trạng thái nhiễu. Khác với K-means, DBSCAN không yêu cầu khai báo trước số cụm và có thể tìm cụm hình dạng không lồi.

## 1. Bài toán phân cụm dựa trên mật độ

Giả sử một nền tảng học trực tuyến muốn khám phá các nhóm khóa học có hành vi sử dụng tương tự. Mỗi khóa học được biểu diễn bởi:

- `weekly_views`: lượt xem trung bình mỗi tuần.
- `completion_rate`: tỷ lệ hoàn thành.
- `avg_session_minutes`: thời lượng phiên học trung bình.
- `active_learners`: số học viên hoạt động.

Ta chưa biết có bao nhiêu nhóm khóa học. Một số khóa có thể tạo thành nhóm dày đặc; một số khóa mới hoặc rất đặc thù nằm xa các nhóm chính.

DBSCAN phù hợp để thử nghiệm khi:

- Cần tìm các vùng điểm tập trung trong không gian đặc trưng.
- Số cụm chưa biết trước.
- Có thể có điểm lẻ hoặc vùng thưa cần đánh dấu riêng.
- Cụm có thể có hình dạng bất quy tắc.

DBSCAN không tự biết ý nghĩa nghiệp vụ của một cụm. Sau khi phân cụm, cần xem hồ sơ đại diện, phân phối đặc trưng và kiểm tra với chuyên gia hoặc mục tiêu sản phẩm.

## 2. Ý tưởng mật độ và lân cận epsilon

Cho tập dữ liệu \(D=\{x_1,\ldots,x_n\}\) và một metric khoảng cách \(d\). Với điểm \(p\), lân cận epsilon được định nghĩa:

\[
N_{\varepsilon}(p)
=\{q\in D\mid d(p,q)\le\varepsilon\}.
\]

Trong đó:

- \(\varepsilon\) (eps) là bán kính lân cận.
- \(N_{\varepsilon}(p)\) gồm các điểm cách \(p\) không quá eps.
- `min_samples` là số điểm tối thiểu trong lân cận để xem một điểm là lõi.

Một điểm có mật độ cao khi có đủ số điểm nằm trong vùng bán kính eps xung quanh nó.

### 2.1. Điểm lõi (core point)

Điểm \(p\) là điểm lõi nếu:

\[
|N_{\varepsilon}(p)|\ge \text{min\_samples}.
\]

Trong scikit-learn, chính điểm \(p\) được tính vào số lượng láng giềng của nó. Vì vậy `min_samples=5` nghĩa là vùng lân cận phải có ít nhất 5 điểm tính cả điểm đang xét.

Điểm lõi là hạt nhân để mở rộng một cụm. Một điểm lõi có thể kết nối tới nhiều điểm khác thông qua các lân cận dày đặc.

### 2.2. Điểm biên (border point)

Điểm biên không đủ số láng giềng để tự trở thành điểm lõi, nhưng nằm trong lân cận eps của ít nhất một điểm lõi.

Điểm biên được gán vào cụm của điểm lõi có thể tiếp cận nó. Nó không tiếp tục mở rộng cụm như một điểm lõi.

Một điểm biên đôi khi nằm trong vùng eps của các điểm lõi thuộc hai cụm khác nhau. Vì điểm biên không mở rộng mật độ, nó không nối hai cụm lại với nhau; thuật toán sẽ gán nó cho một cụm theo thứ tự mở rộng. Trong trường hợp ranh giới mơ hồ này, nhãn của điểm biên có thể phụ thuộc thứ tự dữ liệu đầu vào.

### 2.3. Điểm nhiễu (noise point)

Một điểm không phải điểm lõi và không được nối vào cụm nào qua một điểm lõi sẽ được gán là nhiễu.

Trong scikit-learn, nhãn `-1` biểu thị điểm nhiễu. Noise không nhất thiết là lỗi dữ liệu:

- Có thể là đối tượng hiếm nhưng hợp lệ.
- Có thể là quan sát ngoại lệ.
- Có thể là điểm thuộc một vùng mật độ thấp mà DBSCAN không gom thành cụm.
- Có thể xuất hiện do eps hoặc metric chưa phù hợp.

Không nên xóa tất cả điểm noise theo mặc định. Trước tiên cần hiểu chúng đại diện cho điều gì.

## 3. Density-reachable và density-connected

Hai khái niệm này giải thích cách DBSCAN mở rộng cụm.

### 3.1. Density-reachable

Điểm \(q\) density-reachable từ \(p\) nếu tồn tại một chuỗi điểm:

\[
p=p_1,p_2,\ldots,p_m=q
\]

sao cho mỗi điểm kế tiếp nằm trong lân cận eps của điểm trước và các điểm trung gian cần là điểm lõi để tiếp tục mở rộng.

Nói cách khác, có thể đi từ \(p\) tới \(q\) qua một chuỗi vùng lân cận dày đặc. Điểm cuối có thể là điểm biên.

Quan hệ density-reachable có tính bất đối xứng trong trường hợp điểm biên: một điểm biên có thể reachable từ điểm lõi, nhưng không nhất thiết có thể mở rộng ngược lại.

### 3.2. Density-connected

Hai điểm \(p\) và \(q\) density-connected nếu tồn tại một điểm \(o\) sao cho cả \(p\) và \(q\) đều density-reachable từ \(o\).

Khái niệm này cho phép gom các vùng dày đặc có đường nối qua các điểm lõi thành một cụm.

### 3.3. Trực giác mở rộng cụm

1. Chọn một điểm chưa được xét.
2. Tìm các điểm trong lân cận eps.
3. Nếu số điểm không đạt `min_samples`, tạm xem điểm đó là noise.
4. Nếu đủ số điểm, tạo cụm mới và đưa các láng giềng vào danh sách cần xét.
5. Với mỗi láng giềng là điểm lõi, thêm các điểm trong lân cận của nó vào vùng mở rộng.
6. Tiếp tục cho đến khi không còn điểm mới có thể nối vào cụm.
7. Chuyển sang điểm chưa xét tiếp theo.

Một điểm từng được xem là noise ở bước trước vẫn có thể được gán vào cụm sau đó nếu nó nằm trong lân cận của một điểm lõi. Vì vậy nhãn `-1` cuối cùng có nghĩa điểm không được gán vào cụm nào sau quá trình mở rộng.

## 4. DBSCAN hoạt động qua ví dụ nhỏ

Hãy tưởng tượng các điểm trên mặt phẳng tạo thành hai đám đông hình cong, cùng một số điểm nằm rải rác xa chúng.

<text color="secondary">Minh họa khái niệm: vòng tròn biểu thị lân cận eps quanh điểm đang xét.</text>

<svg viewBox="0 0 640 250" width="100%" xmlns="http://www.w3.org/2000/svg">
  <rect x="1" y="1" width="638" height="248" rx="12" fill="none" stroke="currentColor" opacity=".18"/>
  <g fill="#3B82F6" opacity=".9">
    <circle cx="92" cy="74" r="5"/><circle cx="115" cy="61" r="5"/><circle cx="139" cy="79" r="5"/><circle cx="160" cy="55" r="5"/><circle cx="180" cy="83" r="5"/><circle cx="112" cy="105" r="5"/><circle cx="143" cy="112" r="5"/><circle cx="172" cy="119" r="5"/><circle cx="202" cy="103" r="5"/>
  </g>
  <g fill="#16A34A" opacity=".9">
    <circle cx="376" cy="68" r="5"/><circle cx="400" cy="54" r="5"/><circle cx="426" cy="70" r="5"/><circle cx="451" cy="56" r="5"/><circle cx="477" cy="77" r="5"/><circle cx="395" cy="102" r="5"/><circle cx="425" cy="112" r="5"/><circle cx="455" cy="103" r="5"/><circle cx="485" cy="116" r="5"/>
  </g>
  <g fill="#D97706">
    <circle cx="284" cy="190" r="5"/><circle cx="550" cy="190" r="5"/><circle cx="330" cy="36" r="5"/>
  </g>
  <circle cx="143" cy="79" r="34" fill="#3B82F6" fill-opacity=".08" stroke="#3B82F6" stroke-width="2" stroke-dasharray="5 4"/>
  <circle cx="143" cy="79" r="7" fill="#1D4ED8" stroke="white" stroke-width="2"/>
  <g font-size="12" fill="currentColor">
    <text x="85" y="157">Cụm A</text><text x="403" y="157">Cụm B</text>
    <text x="250" y="222">Điểm rời rạc có thể là noise</text>
    <text x="184" y="51">eps</text>
    <text x="16" y="232" opacity=".65">Sơ đồ khái niệm, không phải dữ liệu đo thực tế</text>
  </g>
</svg>

Trong một đám đông:

- Điểm có nhiều láng giềng trong eps là core.
- Điểm ở rìa có ít láng giềng nhưng gần core là border.
- Điểm ở xa các vùng dày đặc có thể là noise.

DBSCAN không yêu cầu cụm phải có dạng hình cầu. Một cụm có thể kéo dài hoặc uốn cong miễn là các điểm được nối qua vùng mật độ phù hợp.

## 5. Hai tham số chính: eps và min_samples

Hai tham số này quyết định định nghĩa mật độ, vì vậy ảnh hưởng trực tiếp tới số cụm và tỷ lệ noise.

### 5.1. eps

`eps` là bán kính lân cận theo metric đã chọn.

- eps quá nhỏ: nhiều điểm không đủ láng giềng, cụm có thể vỡ thành nhiều cụm nhỏ và noise tăng.
- eps quá lớn: các vùng riêng biệt có thể bị nối với nhau, tạo một cụm lớn hoặc gom cả vùng thưa.

eps không phải số chiều hay một ngưỡng chung độc lập với scale. Giá trị eps chỉ có nghĩa cùng metric, cùng cách tiền xử lý và cùng đơn vị không gian.

### 5.2. min_samples

`min_samples` là số điểm tối thiểu trong lân cận để một điểm là core.

- Giá trị nhỏ: dễ tạo core, có thể giữ nhiều cấu trúc nhỏ và nhạy với nhiễu.
- Giá trị lớn: yêu cầu mật độ cao hơn, thường tăng số điểm không thuộc cụm và có thể bỏ lỡ cụm nhỏ.

Trong scikit-learn, `min_samples` tính cả điểm đang xét.

### 5.3. Chọn min_samples ban đầu

Một heuristic thường dùng là bắt đầu với giá trị ít nhất bằng số chiều cộng 1, sau đó thử các giá trị lớn hơn, chẳng hạn khoảng \(2d\) hoặc cao hơn tùy quy mô và nhiễu.

Đây chỉ là điểm bắt đầu, không phải định luật. Nếu dữ liệu có nhiều chiều, nhiều nhiễu hoặc mật độ phức tạp, cần đánh giá bằng cấu trúc cụm, độ ổn định và kiến thức miền.

## 6. Chọn eps bằng k-distance plot

Một phương pháp thăm dò thường dùng:

1. Chọn `min_samples`.
2. Với mỗi điểm, tính khoảng cách tới láng giềng thứ `min_samples`.
3. Sắp xếp các khoảng cách tăng dần.
4. Vẽ đường cong k-distance.
5. Tìm vùng khuỷu tay (elbow) nơi khoảng cách bắt đầu tăng nhanh.
6. Dùng giá trị quanh vùng chuyển tiếp làm một vài eps ứng viên.

Trực giác: các điểm ở vùng mật độ cao có khoảng cách tới láng giềng thứ k tương đối nhỏ; các điểm rời rạc có khoảng cách lớn hơn. Vùng chuyển tiếp có thể gợi ý eps phân tách khu vực dày và thưa.

### 6.1. Code tạo k-distance plot

~~~python
import matplotlib.pyplot as plt
import numpy as np

from sklearn.neighbors import NearestNeighbors
from sklearn.preprocessing import StandardScaler

# X_numeric là DataFrame chỉ chứa đặc trưng số đã chọn.
X_scaled = StandardScaler().fit_transform(X_numeric)

min_samples = 8
neighbors = NearestNeighbors(
    n_neighbors=min_samples,
    metric="euclidean",
)
neighbors.fit(X_scaled)

# Truyền chính X_scaled: khoảng cách 0 tới bản thân nằm trong kết quả.
distances, indices = neighbors.kneighbors(X_scaled)
k_distances = np.sort(distances[:, -1])

plt.figure(figsize=(8, 4))
plt.plot(np.arange(len(k_distances)), k_distances)
plt.xlabel("Điểm sau khi sắp xếp")
plt.ylabel(f"Khoảng cách tới láng giềng thứ {min_samples}")
plt.title("K-distance plot")
plt.grid(True, alpha=0.3)
plt.show()
~~~

Trong ví dụ này, `kneighbors(X_scaled)` trả cả chính điểm đang xét với khoảng cách 0; phần tử cuối của mỗi hàng là khoảng cách tới láng giềng thứ `min_samples` nếu tính cả điểm đó. Cách tính phải nhất quán với quy ước `min_samples` của DBSCAN.

### 6.2. Không có elbow rõ ràng

Nếu đường cong tăng từ từ hoặc có nhiều khuỷu, có thể:

- Dữ liệu không có cấu trúc mật độ rõ.
- Các cụm có mật độ khác nhau.
- Metric hoặc scaling chưa phù hợp.
- Có nhiều nhóm ở quy mô khác nhau.
- Số chiều cao khiến khoảng cách kém phân biệt.

Không nên chọn eps chỉ bằng cách nhìn một điểm khuỷu không rõ ràng. Hãy thử một dải giá trị và kiểm tra kết quả.

## 7. Tiền xử lý và chọn metric

DBSCAN phụ thuộc vào khoảng cách, nên scale và cách biểu diễn đặc trưng đặc biệt quan trọng.

### 7.1. Chuẩn hóa biến số

Giả sử `weekly_views` có giá trị từ 0 đến 100.000, còn `completion_rate` từ 0 đến 1. Nếu dùng Euclidean trực tiếp, lượt xem có thể chi phối khoảng cách.

Standardization:

\[
z_j=\frac{x_j-\mu_j}{\sigma_j}.
\]

Hoặc Min-Max scaling:

\[
z_j=\frac{x_j-x_{j,\min}}{x_{j,\max}-x_{j,\min}}.
\]

Chọn scaler dựa trên phân phối, outlier và ý nghĩa đơn vị. StandardScaler cũng nhạy với outlier; RobustScaler có thể hữu ích khi phân phối có đuôi dài.

### 7.2. Chọn metric

| Kiểu dữ liệu | Metric có thể thử | Lưu ý |
|---|---|---|
Biến số đã scale | Euclidean | Phổ biến, nhạy với độ lớn sai khác |
Biến số cần cộng sai khác tuyệt đối | Manhattan | Có thể ít nhạy hơn L2 với chênh lệch cực lớn |
Vector văn bản/embedding | Cosine | So hướng vector; xử lý vector zero |
Biến phân loại cùng cấu trúc | Hamming | Đếm vị trí khác nhau |
Dữ liệu hỗn hợp | Gower hoặc metric thiết kế riêng | Quy tắc theo kiểu dữ liệu và missing phải rõ |

Metric trong k-distance plot phải giống metric khi chạy DBSCAN. Nếu chọn cosine để phân cụm, không dùng Euclidean trong bước tìm eps.

### 7.3. Trọng số đặc trưng

Có thể nhân trọng số vào từng chiều trước khi tính khoảng cách:

\[
d_w(x,z)=
\sqrt{\sum_{j=1}^{p}w_j(x_j-z_j)^2}.
\]

Trọng số lớn khiến sai khác ở chiều đó ảnh hưởng nhiều hơn. Chỉ dùng trọng số khi có giả thuyết nghiệp vụ và kiểm tra độ nhạy. Không nên tăng trọng số chỉ để ép ra số cụm mong muốn.

### 7.4. Missing và outlier

Khoảng cách Euclidean/các metric thông thường không tự xử lý giá trị thiếu. Cần:

- Impute bằng quy tắc phù hợp và có thể thêm cờ missing.
- Loại mẫu thiếu quá nhiều khi có căn cứ.
- Dùng metric hỗn hợp có xử lý missing được định nghĩa rõ.
- Kiểm tra giá trị cực đoan và lỗi đo lường trước khi scale.

DBSCAN có khả năng đánh dấu điểm rời rạc là noise, nhưng không thay thế bước kiểm tra lỗi dữ liệu. Một giá trị sai đơn vị có thể làm hỏng khoảng cách của nhiều điểm.

## 8. Chạy DBSCAN bằng scikit-learn

Ví dụ sau phân cụm hồ sơ khóa học dựa trên các đặc trưng số.

### 8.1. Chuẩn bị và fit

~~~python
import pandas as pd

from sklearn.cluster import DBSCAN
from sklearn.preprocessing import StandardScaler

feature_columns = [
    "weekly_views",
    "completion_rate",
    "avg_session_minutes",
    "active_learners",
]

X = courses[feature_columns].copy()

scaler = StandardScaler()
X_scaled = scaler.fit_transform(X)

dbscan = DBSCAN(
    eps=0.6,
    min_samples=8,
    metric="euclidean",
    algorithm="auto",
    n_jobs=-1,
)

labels = dbscan.fit_predict(X_scaled)

courses_result = courses.copy()
courses_result["cluster"] = labels

print(courses_result["cluster"].value_counts().sort_index())
~~~

`eps=0.6` chỉ là giá trị minh họa sau scaling, không phải mặc định phù hợp. Cần chọn dựa trên k-distance plot và kiểm tra nhiều cấu hình.

Đây là ví dụ phân cụm toàn bộ catalog hiện có nên scaler được fit trên toàn bộ tập đang phân tích. Nếu thiết kế đánh giá trên các tập train/validation riêng, hãy fit scaler trên train rồi chỉ transform validation để giữ quy trình nhất quán.

### 8.2. Đọc nhãn và điểm lõi

~~~python
import numpy as np

cluster_labels = dbscan.labels_
core_indices = dbscan.core_sample_indices_
core_mask = np.zeros(len(cluster_labels), dtype=bool)
core_mask[core_indices] = True

n_clusters = len(set(cluster_labels)) - (
    1 if -1 in cluster_labels else 0
)
n_noise = int(np.sum(cluster_labels == -1))
noise_ratio = n_noise / len(cluster_labels)

print("Number of clusters:", n_clusters)
print("Noise points:", n_noise)
print("Noise ratio:", noise_ratio)
print("Core points:", int(core_mask.sum()))
~~~

Các thuộc tính quan trọng:

- `labels_`: nhãn cụm của từng mẫu; `-1` là noise.
- `core_sample_indices_`: chỉ số các điểm lõi trong dữ liệu fit.
- `components_`: bản sao các điểm lõi được lưu trong mô hình.

Điểm biên thuộc một cụm nhưng không xuất hiện trong `core_sample_indices_`. Có thể xác định điểm biên bằng điều kiện nhãn khác `-1` và không phải core.

### 8.3. Tóm tắt cụm

~~~python
cluster_summary = (
    courses_result[courses_result["cluster"] != -1]
    .groupby("cluster")[feature_columns]
    .agg(["count", "mean", "median"])
)

print(cluster_summary)
~~~

Nên xem thêm phân phối và ví dụ đại diện của từng cụm. Trung bình có thể che giấu cấu trúc phi tuyến hoặc nhiều nhóm con.

## 9. Đánh giá kết quả DBSCAN

Không có một chỉ số duy nhất mô tả đầy đủ chất lượng phân cụm. Cần kết hợp metric, hình dạng cụm, noise và ý nghĩa nghiệp vụ.

### 9.1. Số cụm và tỷ lệ noise

Luôn báo cáo:

- Số cụm không tính nhãn `-1`.
- Số lượng và tỷ lệ noise.
- Kích thước từng cụm.
- Tỷ lệ điểm lõi và điểm biên.

Một cấu hình tạo 2 cụm nhưng 95% dữ liệu là noise có thể không hữu ích. Ngược lại, noise cao có thể đúng nếu bài toán chỉ cần phát hiện các vùng tập trung và giữ lại điểm hiếm để điều tra.

### 9.2. Silhouette score

Silhouette của một điểm so sánh khoảng cách trung bình tới cụm của chính nó với khoảng cách tới cụm gần nhất khác:

\[
s(i)=\frac{b(i)-a(i)}{\max(a(i),b(i))},
\]

trong đó:

- \(a(i)\): khoảng cách trung bình từ điểm \(i\) tới các điểm khác trong cùng cụm.
- \(b(i)\): khoảng cách trung bình nhỏ nhất từ điểm \(i\) tới một cụm khác.

Giá trị gần 1 thường biểu thị điểm nằm phù hợp trong cụm; gần 0 là gần biên; âm có thể cho thấy điểm gần cụm khác hơn cụm được gán.

Với DBSCAN, silhouette có một số hạn chế:

- Nếu tính cả noise như một cụm, các điểm noise bị xem là một nhóm duy nhất dù có thể nằm rải rác.
- Nếu loại noise trước khi tính, chỉ số không phản ánh chất lượng của phần dữ liệu bị loại.
- Silhouette dựa trên khoảng cách trung bình, có thể không đánh giá tốt cụm phi lồi hoặc hình dạng phức tạp.

Vì vậy, nếu báo silhouette trên các điểm không phải noise, phải ghi rõ đó là **silhouette trên phần được gán cụm**, đồng thời báo tỷ lệ noise và số cụm. Metric dùng để tính silhouette nên nhất quán với metric đã dùng để tạo cụm. Ví dụ, nếu DBSCAN dùng cosine distance, hãy tính silhouette bằng cosine thay vì mặc định Euclidean.

### 9.3. Code silhouette trên phần được gán cụm

~~~python
import numpy as np

from sklearn.metrics import silhouette_score

assigned_mask = labels != -1
assigned_labels = labels[assigned_mask]
n_assigned_clusters = len(np.unique(assigned_labels))
n_assigned_samples = int(assigned_mask.sum())

if (
    n_assigned_clusters >= 2
    and n_assigned_samples > n_assigned_clusters
):
    score = silhouette_score(
        X_scaled[assigned_mask],
        assigned_labels,
        metric="euclidean",
    )
    print("Silhouette on assigned points:", score)
else:
    print("Silhouette is undefined for this clustering result.")
~~~

Nếu DBSCAN chỉ tạo một cụm hoặc không tạo cụm nào, silhouette không được xác định theo cách tính thông thường.

### 9.4. Chỉ số ngoại tại khi có nhãn tham chiếu

Nếu có nhãn tham chiếu độc lập, có thể dùng:

- Adjusted Rand Index (ARI).
- Normalized Mutual Information (NMI).
- Homogeneity, completeness và V-measure.

Đây là cách so sánh cấu trúc cụm với nhãn tham chiếu, không phải điều kiện để DBSCAN hoạt động. Nếu nhãn tham chiếu không phải ground truth đáng tin, các chỉ số này cũng cần diễn giải thận trọng.

Noise cần được xử lý nhất quán khi tính metric ngoại tại. Có thể báo riêng kết quả trên toàn bộ mẫu và trên phần được gán cụm; nêu rõ quy ước với nhãn `-1`.

### 9.5. Kiểm tra nghiệp vụ

Với mỗi cụm, hãy xem:

- Đặc trưng nào có median/quantile khác biệt?
- Có ví dụ đại diện nào dễ hiểu?
- Cụm có ổn định qua thời gian không?
- Các nhóm có hỗ trợ quyết định hoặc hành động cụ thể không?
- Điểm noise là lỗi, đối tượng hiếm hay phân khúc mới?

Một phân cụm có silhouette khá nhưng không tạo được diễn giải hoặc hành động hữu ích chưa chắc là kết quả tốt cho sản phẩm.

## 10. Chọn tham số có hệ thống

Không nên chọn eps và min_samples bằng cách chạy thử cho tới khi hình vẽ trông đẹp. Một quy trình có thể tái lập:

1. Xác định đối tượng và đặc trưng dùng để đo mật độ.
2. Xử lý missing, outlier và scale.
3. Chọn metric dựa trên ngữ nghĩa.
4. Chọn một vài giá trị `min_samples` hợp lý.
5. Vẽ k-distance plot tương ứng với từng giá trị.
6. Tạo dải eps quanh vùng chuyển tiếp.
7. Chạy DBSCAN cho các cặp tham số.
8. Ghi số cụm, noise ratio, kích thước cụm và silhouette trên phần được gán.
9. Kiểm tra độ ổn định và ý nghĩa nghiệp vụ.
10. Chọn cấu hình theo mục tiêu, không chỉ theo một metric.

### 10.1. Bảng so sánh cấu hình

| eps | min_samples | Số cụm | Noise ratio | Silhouette phần được gán |
|---:|---:|---:|---:|---:|
| 0,35 | 8 | 7 | 0,38 | 0,41 |
| 0,50 | 8 | 4 | 0,19 | 0,46 |
| 0,65 | 8 | 2 | 0,08 | 0,39 |
| 0,50 | 12 | 3 | 0,31 | 0,44 |

Đây là số liệu giả định để minh họa cách so sánh. Không thể chọn 0,50 chỉ vì silhouette cao nhất; cần xem kích thước cụm, noise, độ ổn định và mục tiêu. Nếu mục tiêu là phát hiện các vùng dày đặc riêng biệt, 4 cụm có thể hợp lý; nếu mục tiêu là phân khúc rộng, 2 cụm có thể dễ sử dụng hơn.

### 10.2. Độ nhạy tham số

Một kết quả tốt không nên thay đổi hoàn toàn khi eps dịch một lượng rất nhỏ, trừ khi dữ liệu thật sự nằm gần ngưỡng chuyển cấu trúc.

Có thể:

- So sánh phân cụm ở các eps lân cận.
- So sánh tập điểm core.
- Tính độ đồng thuận giữa nhãn của các điểm được gán ở hai cấu hình.
- Bootstrap hoặc subsample dữ liệu rồi fit lại.
- Kiểm tra cụm có tồn tại qua các cửa sổ thời gian hay không.

Với nhãn cụm khác nhau giữa hai lần chạy, cần đối chiếu theo thành viên hoặc dùng chỉ số đồng thuận như ARI, không so sánh trực tiếp số ID cụm.

## 11. DBSCAN và K-means

| Tiêu chí | DBSCAN | K-means |
|---|---|---|
Số cụm đầu vào | Không cần khai báo trước | Phải chọn \(k\) |
Hình dạng cụm | Có thể phi lồi | Phù hợp hơn với cụm quanh centroid |
Noise | Có nhãn noise `-1` | Mọi điểm được gán vào một cụm |
Tham số chính | eps, min_samples, metric | số cụm, khởi tạo, số lần lặp |
Nhạy với scale | Có | Có |
Mật độ khác nhau | Khó khi chênh lệch lớn | Không mô hình hóa mật độ trực tiếp |
Kích thước dữ liệu | Có thể tốn bộ nhớ vùng lân cận | Thường mở rộng tốt với dữ liệu số phù hợp |

DBSCAN là lựa chọn đáng thử khi noise và hình dạng phi lồi quan trọng. K-means có thể phù hợp hơn khi cần phân nhóm mọi điểm thành số nhóm cố định và cụm tương đối gần dạng cầu.

## 12. Giới hạn: cụm có mật độ khác nhau

DBSCAN dùng cùng một eps và min_samples cho toàn bộ không gian. Điều này tạo khó khăn khi:

- Một cụm rất dày, cụm khác thưa hơn.
- Mật độ thay đổi dọc theo cùng một cụm.
- Các cụm gần nhau nhưng mật độ khác biệt lớn.

Nếu eps đủ nhỏ để tách cụm dày, cụm thưa có thể vỡ thành noise. Nếu tăng eps để giữ cụm thưa, hai cụm dày gần nhau có thể bị nối thành một.

### 12.1. OPTICS

OPTICS sắp xếp điểm theo cấu trúc mật độ và cung cấp reachability distance, giúp khảo sát các cấu trúc ở nhiều mức mật độ. Nó hữu ích khi một eps duy nhất khó mô tả dữ liệu.

### 12.2. HDBSCAN

HDBSCAN xây dựng cấu trúc phân cấp dựa trên mật độ và chọn các cụm ổn định qua nhiều mức mật độ. Nó thường phù hợp hơn khi dữ liệu có các cụm mật độ khác nhau, nhưng có thêm tham số và chi phí cần hiểu.

Không nên chuyển sang OPTICS/HDBSCAN chỉ vì DBSCAN chưa cho kết quả đẹp. Trước tiên hãy kiểm tra feature representation, metric, scaling và chất lượng dữ liệu.

## 13. Giới hạn trong không gian nhiều chiều

Khi số chiều tăng, khoảng cách giữa các điểm có thể trở nên kém phân biệt. Các điểm gần nhất và xa nhất có khoảng cách tương đối gần nhau hơn trong nhiều phân phối.

Hệ quả:

- Khái niệm mật độ theo một eps cố định trở nên khó xác định.
- k-distance plot có thể không có elbow rõ.
- Một vài chiều nhiễu có thể làm khoảng cách mất ý nghĩa.
- Index không gian có thể giảm hiệu quả.

Các hướng xử lý:

- Chọn đặc trưng có ý nghĩa và loại chiều nhiễu.
- Chuẩn hóa hoặc thiết kế metric có trọng số.
- Giảm chiều bằng PCA hoặc embedding phù hợp.
- Đánh giá lại cấu trúc cụm sau giảm chiều, không giả định PCA luôn bảo toàn mật độ.

PCA giữ phương sai lớn, không bảo đảm giữ cấu trúc mật độ hoặc khoảng cách nghiệp vụ. Cần so sánh kết quả và khả năng diễn giải ở không gian mới.

## 14. Dữ liệu lớn và chi phí tính toán

DBSCAN cần tìm các láng giềng trong bán kính eps. Nếu số chiều thấp và cấu trúc không gian phù hợp, spatial index như KD-tree hoặc Ball-tree có thể giảm số phép so sánh.

Trong scikit-learn, DBSCAN bulk-compute các neighborhood queries. Bộ nhớ có thể tỷ lệ theo \(O(n\cdot d)\), với \(d\) là số láng giềng trung bình trong bán kính eps; trường hợp xấu nhất có thể tiến gần \(O(n^2)\) nếu eps lớn hoặc dữ liệu dày.

Một số cách giảm chi phí:

- Chọn eps hợp lý, tránh bán kính khiến hầu hết điểm thành láng giềng của nhau.
- Loại đặc trưng dư thừa và giảm chiều khi phù hợp.
- Dùng `algorithm="auto"` hoặc benchmark `ball_tree`, `kd_tree`, `brute` theo metric và dữ liệu.
- Dùng sparse distance graph khi dữ liệu phù hợp và hiểu rõ yêu cầu định dạng.
- Chạy trên sample đại diện để khảo sát tham số trước khi fit toàn bộ.

Không chọn `algorithm="kd_tree"` một cách máy móc. Với số chiều cao hoặc metric không hỗ trợ, thuật toán có thể fallback hoặc không hiệu quả.

## 15. DBSCAN không có predict cho điểm mới trong scikit-learn

DBSCAN trong scikit-learn là thuật toán phân cụm dựa trên tập dữ liệu đã fit. API không cung cấp `predict` tiêu chuẩn để gán cụm cho một điểm mới.

Lý do: nhãn cụm phụ thuộc cấu trúc mật độ và khả năng kết nối trong toàn bộ tập. Một điểm mới có thể làm thay đổi cấu trúc lân cận hoặc trở thành cầu nối giữa các vùng nếu refit.

Các cách xử lý khi có dữ liệu mới:

- Chạy lại DBSCAN trên tập cập nhật theo lịch.
- Dùng quy tắc gán gần đúng: gán điểm mới vào cụm nếu nó nằm trong eps của một core point; quy tắc này chỉ là heuristic, không tương đương refit DBSCAN.
- Dùng thuật toán phân cụm có cơ chế gán điểm mới nếu sản phẩm cần inference thường xuyên.
- Theo dõi điểm mới không thuộc cụm để phát hiện drift hoặc phân khúc mới.

Nếu dùng quy tắc gán gần đúng, cần định nghĩa cách xử lý khi một điểm gần core points thuộc nhiều cụm và cách xử lý khi không gần core nào. Không được trình bày heuristic đó như hành vi `predict` chính thức của DBSCAN.

## 16. Thực hành Python: khảo sát nhiều cặp eps/min_samples

Ví dụ sau chạy một lưới tham số nhỏ và ghi lại số cụm, noise ratio và silhouette trên các điểm được gán cụm. Dữ liệu đầu vào cần là ma trận số đã được tiền xử lý.

~~~python
import numpy as np
import pandas as pd

from sklearn.cluster import DBSCAN
from sklearn.metrics import silhouette_score

eps_values = [0.35, 0.50, 0.65]
min_samples_values = [6, 8, 12]

rows = []

for min_samples in min_samples_values:
    for eps in eps_values:
        model = DBSCAN(
            eps=eps,
            min_samples=min_samples,
            metric="euclidean",
        )
        labels = model.fit_predict(X_scaled)

        clusters = set(labels) - {-1}
        noise_ratio = float(np.mean(labels == -1))
        assigned = labels != -1
        assigned_labels = labels[assigned]

        silhouette = np.nan
        if (
            len(np.unique(assigned_labels)) >= 2
            and int(assigned.sum()) > len(np.unique(assigned_labels))
        ):
            silhouette = silhouette_score(
                X_scaled[assigned],
                assigned_labels,
            )

        rows.append({
            "eps": eps,
            "min_samples": min_samples,
            "n_clusters": len(clusters),
            "noise_ratio": noise_ratio,
            "silhouette_assigned": silhouette,
        })

results = pd.DataFrame(rows).sort_values(
    ["silhouette_assigned", "noise_ratio"],
    ascending=[False, True],
)

print(results)
~~~

Bảng kết quả chỉ hỗ trợ sàng lọc. Không tự động chọn hàng đầu theo silhouette vì score này được tính trên phần được gán cụm và có thể khuyến khích loại nhiều điểm khó thành noise.

## 17. Thực hành Python: kiểm tra kích thước và hồ sơ cụm

~~~python
import pandas as pd

result = X.copy()
result["cluster"] = labels

cluster_sizes = (
    result["cluster"]
    .value_counts()
    .rename_axis("cluster")
    .reset_index(name="n_samples")
    .sort_values("cluster")
)

cluster_profiles = (
    result[result["cluster"] != -1]
    .groupby("cluster")[feature_columns]
    .median()
)

noise_profile = (
    result[result["cluster"] == -1][feature_columns]
    .median()
)

print(cluster_sizes)
print(cluster_profiles)
print("Noise median:")
print(noise_profile)
~~~

Hồ sơ noise có thể khác biệt rõ, nhưng cũng có thể là tập hợp nhiều điểm không liên quan nhau. Không nên xem noise như một cụm có ý nghĩa thống nhất.

## 18. Các lỗi thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
Không scale đặc trưng | Chiều có thang đo lớn chi phối lân cận | Chọn scaler và metric có căn cứ |
Chọn eps bằng cảm tính | Cụm bị vỡ hoặc dính | K-distance plot và khảo sát lưới |
Xem min_samples là số cụm | Hiểu sai tham số mật độ | Diễn giải là số điểm tối thiểu trong lân cận |
Quên điểm đang xét được tính trong min_samples | Chọn sai k-distance | Dùng quy ước nhất quán với thư viện |
Xem mọi noise là lỗi | Mất đối tượng hiếm có ý nghĩa | Phân tích noise riêng |
Tính silhouette và bỏ qua noise ratio | Kết quả có thể đẹp giả | Báo số cụm, noise và silhouette cùng nhau |
So sánh nhãn ID cụm giữa các lần chạy | Tưởng cụm thay đổi chỉ vì số nhãn đổi | So thành viên hoặc dùng ARI |
Dùng DBSCAN cho mật độ rất khác nhau | Cụm thưa thành noise hoặc cụm dày bị nối | Thử OPTICS/HDBSCAN và kiểm tra đặc trưng |
Giả định DBSCAN có predict | Không gán đúng điểm mới | Refit hoặc thiết kế quy tắc gán gần đúng có ghi rõ |
Dùng eps lớn trên dữ liệu lớn | Neighborhood và bộ nhớ tăng mạnh | Khảo sát mật độ, giảm chiều, benchmark |
Đánh giá chỉ bằng hình vẽ 2D | Bỏ qua cấu trúc ở chiều khác | Đánh giá trong không gian metric thực sự dùng |

## 19. Bài tập thực hành

### Bài tập 1 — Phân loại core, border và noise

Cho `eps = 1` và `min_samples = 4` (tính cả điểm đang xét). Một tập điểm có các quan hệ lân cận:

- Điểm A có lân cận gồm A, B, C, D.
- Điểm B có lân cận gồm A, B, C.
- Điểm C có lân cận gồm A, B, C, D, E.
- Điểm D có lân cận gồm A, C, D.
- Điểm E có lân cận gồm C, E.
- Điểm F chỉ có lân cận gồm F.

Hãy xác định điểm nào là core, border và noise. Giả sử các quan hệ lân cận được cho là đầy đủ và đối xứng.

### Bài tập 2 — Ảnh hưởng của eps

Một bộ dữ liệu được chạy với `min_samples=8`:

| eps | Số cụm | Noise ratio |
|---:|---:|---:|
| 0,25 | 9 | 0,52 |
| 0,40 | 5 | 0,28 |
| 0,55 | 3 | 0,12 |
| 0,80 | 1 | 0,02 |

1. Mô tả xu hướng khi eps tăng.
2. Vì sao eps=0,80 chưa chắc là lựa chọn tốt?
3. Cần thêm bằng chứng nào để chọn cấu hình?

### Bài tập 3 — Đọc k-distance plot

Một đường k-distance tăng chậm đến khoảng 0,45 rồi bắt đầu dốc lên nhanh. Một số điểm cuối có khoảng cách lớn hơn 2,5.

1. Vùng quanh 0,45 gợi ý điều gì?
2. Các điểm cuối có thể đại diện cho điều gì?
3. Vì sao không nên lấy 0,45 làm eps cuối cùng mà không kiểm tra kết quả?

### Bài tập 4 — Mật độ thay đổi

Hai cụm thật có hình dạng tương tự nhau. Cụm A rất dày; cụm B thưa hơn nhiều. Không có một eps nào vừa giữ nguyên cụm B vừa tách cụm A khỏi các điểm lân cận.

1. Giải thích giới hạn của DBSCAN trong trường hợp này.
2. Nêu hai thuật toán hoặc hướng tiếp cận có thể thử.
3. Những đặc điểm nào cần so sánh trước khi thay thuật toán?

### Bài tập 5 — Đánh giá kết quả

Một cấu hình DBSCAN tạo 3 cụm, 45% điểm noise và silhouette trên phần được gán là 0,62. Cấu hình khác tạo 5 cụm, 12% noise và silhouette là 0,48.

1. Có thể kết luận cấu hình đầu tốt hơn chỉ từ silhouette không?
2. Cần xem những bảng/biểu đồ nào?
3. Khi nào tỷ lệ noise 45% vẫn có thể chấp nhận được?

## 20. Gợi ý tự đối chiếu

### Đáp án Bài tập 1

- A là core vì có 4 điểm trong lân cận.
- B không đủ 4 điểm để là core nhưng nằm trong lân cận của A/C nên là border.
- C là core vì có 5 điểm.
- D không đủ 4 điểm nhưng nằm trong lân cận của A/C nên là border.
- E không đủ 4 điểm nhưng nằm trong lân cận của core C nên là border.
- F chỉ có chính nó, không đủ số điểm và không gần core nào nên là noise.

### Đáp án Bài tập 2

Khi eps tăng, lân cận rộng hơn, số điểm đủ điều kiện core thường tăng, các vùng có thể nối với nhau và noise ratio thường giảm. eps=0,80 tạo một cụm duy nhất, có thể đã nối các nhóm vốn khác nhau. Cần xem k-distance plot, kích thước cụm, cấu trúc hình học, silhouette, noise profile, độ ổn định và ý nghĩa nghiệp vụ.

### Đáp án Bài tập 3

Vùng quanh 0,45 có thể là khuỷu nơi khoảng cách tới láng giềng thứ k bắt đầu tăng nhanh, gợi ý một eps ứng viên. Các điểm cuối có thể là outlier hoặc các vùng rất thưa. Elbow không phải ngưỡng đúng tuyệt đối; cần thử các eps lân cận và xem số cụm, noise ratio, kích thước và độ ổn định.

### Đáp án Bài tập 4

DBSCAN dùng cùng eps/min_samples cho toàn bộ dữ liệu nên khó mô tả đồng thời hai mức mật độ. Có thể thử OPTICS hoặc HDBSCAN; cũng có thể xem lại metric, scale và biểu diễn đặc trưng. So sánh khả năng giữ cụm thưa, tách cụm dày, tỷ lệ noise, độ ổn định, chi phí, khả năng gán điểm mới và khả năng diễn giải.

### Đáp án Bài tập 5

Không thể kết luận cấu hình đầu tốt hơn chỉ vì silhouette cao hơn. Silhouette chỉ tính trên phần được gán cụm nên cấu hình loại nhiều điểm khó thành noise có thể đạt score cao. Cần xem noise ratio, số lượng/kích thước cụm, phân phối đặc trưng theo cụm, ví dụ noise, độ ổn định và mục tiêu nghiệp vụ. Noise 45% có thể chấp nhận nếu mục tiêu là tìm các nhóm mật độ cao đáng tin và phần còn lại thực sự là đối tượng hiếm cần xử lý riêng; phải có cách xử lý phần đó.

## 21. Checklist trước khi sử dụng DBSCAN

- [ ] Đã xác định đối tượng, mục tiêu phân cụm và đơn vị mỗi dòng.
- [ ] Đã chọn đặc trưng có ý nghĩa và loại ID không mang thông tin khoảng cách.
- [ ] Đã xử lý missing, outlier và khác biệt thang đo.
- [ ] Đã chọn metric nhất quán giữa k-distance và DBSCAN.
- [ ] Đã chọn min_samples có căn cứ và hiểu quy ước tính điểm đang xét.
- [ ] Đã khảo sát eps bằng k-distance plot và nhiều cấu hình lân cận.
- [ ] Đã báo số cụm, kích thước cụm, core/border và noise ratio.
- [ ] Đã diễn giải silhouette đúng phạm vi và nêu rõ cách xử lý noise.
- [ ] Đã kiểm tra độ ổn định qua tham số, sample và thời gian.
- [ ] Đã xem xét mật độ thay đổi và curse of dimensionality.
- [ ] Đã đo chi phí thời gian/bộ nhớ trên quy mô dự kiến.
- [ ] Đã xác định cách xử lý dữ liệu mới vì DBSCAN không có predict chuẩn trong scikit-learn.
- [ ] Đã kiểm tra ý nghĩa nghiệp vụ của từng cụm và nhóm noise.

**DBSCAN tạo cụm bằng cách mở rộng từ các điểm lõi trong vùng mật độ đủ cao; điểm biên được gắn vào cụm, còn điểm không nối được với vùng lõi được đánh dấu noise.** Kết quả phụ thuộc trực tiếp vào eps, min_samples, metric và cách scale dữ liệu. K-distance plot giúp tìm tham số ứng viên, nhưng quyết định cuối cần xem số cụm, noise ratio, độ ổn định, hình dạng và ý nghĩa nghiệp vụ. Khi mật độ thay đổi mạnh hoặc số chiều cao, cần cân nhắc OPTICS, HDBSCAN hoặc thiết kế lại không gian đặc trưng.
