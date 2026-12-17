# Đánh giá bằng silhouette, Davies-Bouldin và metric có nhãn tham chiếu

Phân cụm (*clustering*) chia dữ liệu thành các nhóm sao cho những điểm trong cùng nhóm có xu hướng giống nhau hơn những điểm ở các nhóm khác. Vì đây thường là bài toán học không giám sát, ta có thể không biết trước nhãn đúng của từng điểm. Điều đó khiến việc đánh giá khác với phân loại: không thể chỉ đếm số dự đoán đúng.

Có hai nhóm thước đo chính:

- **Chỉ số nội tại (internal metrics):** chỉ dùng dữ liệu và kết quả phân cụm, chẳng hạn Silhouette và Davies–Bouldin. Chúng đánh giá mức độ gọn của cụm và tách biệt giữa các cụm theo một metric khoảng cách.
- **Chỉ số ngoại tại (external metrics):** so sánh kết quả phân cụm với nhãn tham chiếu đã có, chẳng hạn Adjusted Rand Index (ARI), Adjusted Mutual Information (AMI), Normalized Mutual Information (NMI), Homogeneity, Completeness và V-measure.

Hai nhóm trả lời hai câu hỏi khác nhau. Chỉ số nội tại cho biết cấu trúc hình học của cụm có rõ theo metric đang dùng hay không. Chỉ số ngoại tại cho biết cách chia cụm có phù hợp với nhãn tham chiếu hay không. Một chỉ số cao không tự chứng minh rằng cụm có ý nghĩa nghiệp vụ hoặc sẽ ổn định khi dữ liệu mới xuất hiện.

Trong mô-đun **AI_MACHINE_LEARNING**, đánh giá phân cụm cần đi cùng quy trình chuẩn bị dữ liệu, chọn đặc trưng và phân tích sai số. Bài này dùng K-Means và DBSCAN để minh họa cách tính chỉ số, đọc kết quả và tránh các kết luận sai.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt chỉ số nội tại và ngoại tại, cũng như điều kiện cần có nhãn tham chiếu.
2. Giải thích và tính Silhouette Coefficient cho một điểm dữ liệu.
3. Giải thích Davies–Bouldin Index (DBI) qua độ phân tán trong cụm và khoảng cách giữa tâm cụm.
4. Phân biệt ARI, AMI, NMI, Homogeneity, Completeness và V-measure.
5. Tính các chỉ số bằng scikit-learn cho K-Means và DBSCAN.
6. Xử lý điểm nhiễu của DBSCAN khi báo cáo chỉ số nội tại và ngoại tại.
7. Chọn mô hình phân cụm bằng nhiều bằng chứng thay vì tối ưu một chỉ số duy nhất.

## 1. Đánh giá phân cụm cần trả lời câu hỏi nào?

### 1.1. Vì sao không dùng accuracy trực tiếp?

Giả sử một thuật toán tạo ba cụm với nhãn nội bộ 0, 1, 2. Nhãn tham chiếu có tên customer_A, customer_B, customer_C. Nếu thuật toán tìm đúng cấu trúc, nó vẫn có thể gán:

| Nhóm tham chiếu | Nhãn cụm thuật toán |
| --- | ---: |
| customer_A | 2 |
| customer_B | 0 |
| customer_C | 1 |

Nhãn cụm chỉ là mã định danh, không có ý nghĩa thứ tự. Cụm 2 không “kém đúng” cụm 0; nếu đổi tên ba cụm thì kết quả phân cụm không đổi. Vì vậy, so sánh trực tiếp nhãn cụm với nhãn thật bằng accuracy sẽ sai nếu chưa ánh xạ nhãn.

Các chỉ số như ARI, AMI và NMI được thiết kế để không phụ thuộc cách đặt tên cụm. Chúng so sánh quan hệ phân nhóm giữa các cặp điểm hoặc thông tin chung giữa hai cách chia.

### 1.2. Chỉ số nội tại và ngoại tại

| Nhóm | Dữ liệu cần có | Câu hỏi chính | Ví dụ |
| --- | --- | --- | --- |
| Nội tại | Vector đặc trưng và nhãn cụm | Cụm có gọn và tách biệt theo metric đang xét không? | Silhouette, Davies–Bouldin, Calinski–Harabasz |
| Ngoại tại | Nhãn cụm và nhãn tham chiếu cho cùng các điểm | Cách chia có khớp với phân nhóm tham chiếu không? | ARI, AMI, NMI, Homogeneity, Completeness |
| Ổn định | Nhiều lần chạy hoặc nhiều mẫu con | Cấu trúc cụm có thay đổi mạnh khi dữ liệu/seed thay đổi không? | ARI giữa các lần chạy trên cùng điểm |

Nhãn tham chiếu không nhất thiết là “sự thật tuyệt đối”. Ví dụ phân khúc khách hàng có thể không có nhãn đúng tự nhiên; nếu dùng nhãn mua hàng do chuyên gia gán, chỉ số ngoại tại chỉ đo mức độ phù hợp với cách phân nhóm đó. Một cấu trúc phân cụm hữu ích có thể không trùng hoàn toàn với nhãn hiện có.

### 1.3. Sơ đồ quy trình đánh giá

~~~mermaid
flowchart TD
    A["Dữ liệu đã chuẩn bị"] --> B["Chọn đặc trưng và metric khoảng cách"]
    B --> C["Chạy thuật toán phân cụm"]
    C --> D["Nhãn cụm và các điểm nhiễu"]
    D --> E["Chỉ số nội tại: Silhouette, DBI"]
    D --> F["Chỉ số ngoại tại: ARI, AMI, NMI nếu có nhãn"]
    D --> G["Kiểm tra độ ổn định và ý nghĩa nghiệp vụ"]
    E --> H["Đối chiếu nhiều bằng chứng"]
    F --> H
    G --> H
~~~

## 2. Silhouette Coefficient

### 2.1. Ý tưởng

Silhouette đánh giá một điểm có gần các điểm trong cụm của nó và xa các cụm khác hay không. Với điểm i:

- a(i): khoảng cách trung bình từ i tới các điểm khác trong **cùng cụm**.
- b(i): khoảng cách trung bình nhỏ nhất từ i tới các điểm thuộc **một cụm khác**. Cụ thể, tính khoảng cách trung bình từ i tới từng cụm khác rồi lấy giá trị nhỏ nhất.

Hệ số silhouette:

\[
s(i)=\frac{b(i)-a(i)}{\max(a(i),b(i))}.
\]

Giá trị trung bình trên các điểm là Silhouette Score của toàn bộ kết quả phân cụm:

\[
S=\frac{1}{n}\sum_{i=1}^{n}s(i).
\]

Với a(i) và b(i) không đồng thời bằng 0, hệ số nằm trong [-1,1]. Nếu cả hai bằng 0, quy ước triển khai trả về 0.

### 2.2. Cách đọc giá trị

| Giá trị s(i) | Diễn giải |
| ---: | --- |
| Gần 1 | Điểm gần cụm của mình và cách xa cụm lân cận |
| Gần 0 | Điểm nằm gần ranh giới giữa hai cụm |
| Nhỏ hơn 0 | Điểm có thể gần một cụm khác hơn cụm hiện tại |

Silhouette Score trung bình cao thường là dấu hiệu tốt theo metric đang dùng. Tuy nhiên, không nên chỉ nhìn trung bình: một cụm nhỏ có thể có silhouette rất thấp trong khi các cụm lớn kéo điểm trung bình lên. Hãy xem thêm phân phối silhouette theo cụm và theo điểm.

### 2.3. Ví dụ tính tay

Một điểm i có:

- Khoảng cách trung bình tới các điểm trong cụm của mình: a(i)=2.
- Khoảng cách trung bình nhỏ nhất tới một cụm khác: b(i)=5.

Khi đó:

\[
s(i)=\frac{5-2}{\max(2,5)}=\frac{3}{5}=0{,}6.
\]

Điểm này có silhouette dương và tương đối cao. Nếu a(i)=4, b(i)=3, thì:

\[
s(i)=\frac{3-4}{4}=-0{,}25,
\]

cho thấy điểm có thể được gán vào cụm chưa phù hợp.

### 2.4. Ưu điểm và giới hạn

**Ưu điểm**

- Có diễn giải trực quan ở cấp điểm và toàn bộ phân cụm.
- Không cần nhãn tham chiếu.
- Có thể dùng để so sánh số cụm hoặc cấu hình thuật toán khi dữ liệu và metric giữ nguyên.
- Có thể xem silhouette từng mẫu để phát hiện điểm nằm sai cụm hoặc ở ranh giới.

**Giới hạn**

- Phụ thuộc metric khoảng cách. Euclidean trên dữ liệu chưa chuẩn hóa có thể khiến một đặc trưng thang đo lớn chi phối kết quả.
- Thường ưu ái các cụm gọn, tách biệt và có dạng gần lồi; có thể đánh giá thấp cấu trúc phi lồi hoặc cụm có mật độ khác nhau.
- Không tự phản ánh ý nghĩa nghiệp vụ, khả năng hành động hay độ ổn định theo thời gian.
- Tính khoảng cách giữa nhiều cặp điểm có thể tốn chi phí bộ nhớ và thời gian; với dữ liệu lớn, có thể ước lượng trên mẫu.

### 2.5. Điều kiện sử dụng

Trong scikit-learn, silhouette_score yêu cầu:

\[
2\leq \text{số cụm}\leq n_{\text{samples}}-1.
\]

Nếu tất cả điểm chỉ thuộc một cụm hoặc mỗi điểm thành một cụm riêng, silhouette không được định nghĩa. Với một cụm chỉ có đúng một điểm, a(i) không xác định; scikit-learn quy ước silhouette của điểm thuộc cụm singleton là 0. Điểm nhiễu của DBSCAN mang nhãn -1; nếu truyền trực tiếp tất cả nhãn vào hàm, -1 được xem như một cụm thông thường. Điều đó có thể làm kết quả khó diễn giải. Cần nêu rõ chính sách: tính riêng trên các điểm không nhiễu, đồng thời báo tỷ lệ nhiễu; hoặc báo thêm chỉ số trên toàn bộ điểm nếu mục tiêu đánh giá coi nhiễu là một nhóm riêng.

## 3. Davies–Bouldin Index (DBI)

### 3.1. Ý tưởng

Davies–Bouldin đo mức độ giống nhau giữa mỗi cụm với cụm giống nó nhất, dựa trên độ phân tán trong cụm và khoảng cách giữa tâm cụm.

Gọi:

- C_i: cụm thứ i.
- μ_i: tâm (centroid) của cụm i.
- S_i: độ phân tán trung bình của các điểm trong cụm i quanh tâm cụm.
- M_ij: khoảng cách giữa tâm hai cụm i,j.

Với khoảng cách Euclidean, một định nghĩa thường dùng:

\[
S_i=\frac{1}{|C_i|}
\sum_{x\in C_i}\|x-\mu_i\|_2.
\]

Độ tương đồng giữa hai cụm:

\[
R_{ij}=\frac{S_i+S_j}{M_{ij}}.
\]

Với mỗi cụm, lấy cụm khác có R_ij lớn nhất:

\[
D_i=\max_{j\neq i}R_{ij}.
\]

Davies–Bouldin Index là trung bình:

\[
\boxed{DBI=\frac{1}{k}\sum_{i=1}^{k}D_i}.
\]

### 3.2. Cách đọc giá trị

DBI **càng thấp càng tốt** theo giả định hình học của chỉ số:

- S_i nhỏ: điểm trong cụm gần tâm cụm.
- M_ij lớn: hai tâm cụm cách xa nhau.
- R_ij nhỏ: hai cụm gọn và tách biệt tương đối tốt.

DBI không có cận trên cố định và không thể so sánh trực tiếp với Silhouette Score vì hai chỉ số có công thức và thang đo khác nhau. DBI bằng 0 là trường hợp lý tưởng theo công thức, nhưng không nên kỳ vọng dữ liệu thực luôn đạt giá trị gần 0.

### 3.3. Ví dụ tính tay cho một cặp cụm

Giả sử:

- Độ phân tán của cụm 1: S_1=1.
- Độ phân tán của cụm 2: S_2=1,5.
- Khoảng cách giữa hai tâm: M_12=5.

Khi đó:

\[
R_{12}=\frac{1+1{,}5}{5}=0{,}5.
\]

Giá trị này là độ tương đồng của riêng cặp cụm đang xét. Nếu có nhiều cụm, DBI còn phải lấy giá trị lớn nhất cho từng cụm rồi tính trung bình theo công thức ở trên.

### 3.4. Ưu điểm và giới hạn

**Ưu điểm**

- Không cần nhãn tham chiếu.
- Có thể tính nhanh hơn silhouette trên nhiều tập dữ liệu vì dựa vào tâm cụm và độ phân tán.
- Dễ dùng để so sánh các cấu hình phân cụm centroid-based trên cùng dữ liệu.

**Giới hạn**

- Dựa trên tâm và độ phân tán nên phù hợp nhất với các cụm có dạng tương đối gọn, gần cầu hoặc lồi.
- Có thể không phản ánh đúng cụm phi lồi, cụm dạng vành khăn hoặc cụm có mật độ khác nhau.
- Dùng khoảng cách Euclidean trong triển khai scikit-learn; cần chuẩn hóa đặc trưng và kiểm tra xem Euclidean có ý nghĩa không.
- Nếu tâm hai cụm trùng nhau, mẫu số bằng 0 và chỉ số có thể không xác định hoặc rất lớn.

### 3.5. Điều kiện sử dụng

davies_bouldin_score của scikit-learn yêu cầu có ít nhất hai cụm và số cụm nhỏ hơn số mẫu. Hàm dùng không gian đặc trưng đầu vào và khoảng cách Euclidean. Với DBSCAN, nếu giữ nhãn -1, hàm sẽ coi các điểm nhiễu là một cụm. Khi báo DBI chỉ trên các điểm không nhiễu, cần nêu rõ đó là điểm số có điều kiện trên phần dữ liệu đã được thuật toán gán vào cụm.

## 4. Chỉ số ngoại tại khi có nhãn tham chiếu

Chỉ số ngoại tại cần hai vector cùng độ dài:

- y_true: nhãn tham chiếu.
- cluster_labels: nhãn cụm do thuật toán tạo ra.

Nhãn tham chiếu chỉ được dùng để **đánh giá**, không đưa vào thuật toán phân cụm nếu mục tiêu là học không giám sát. Việc dùng y_true để chọn đặc trưng hoặc điều chỉnh siêu tham số rồi báo điểm trên chính dữ liệu đó sẽ làm kết quả lạc quan.

### 4.1. Adjusted Rand Index (ARI)

Rand Index so sánh mọi cặp điểm:

- Cùng cụm trong cả hai cách chia.
- Khác cụm trong cả hai cách chia.

ARI điều chỉnh Rand Index theo mức đồng thuận kỳ vọng của việc gán ngẫu nhiên:

\[
ARI=\frac{RI-\mathbb{E}[RI]}{\max(RI)-\mathbb{E}[RI]}.
\]

Một cách viết theo bảng giao nhau n_ij, với a_i là tổng hàng, b_j là tổng cột, và n là tổng số điểm:

\[
ARI=
\frac{
\sum_{ij}\binom{n_{ij}}{2}
-\frac{\left(\sum_i\binom{a_i}{2}\right)
\left(\sum_j\binom{b_j}{2}\right)}{\binom{n}{2}}
}{
\frac{1}{2}\left[
\sum_i\binom{a_i}{2}+
\sum_j\binom{b_j}{2}
\right]
-\frac{\left(\sum_i\binom{a_i}{2}\right)
\left(\sum_j\binom{b_j}{2}\right)}{\binom{n}{2}}
}.
\]

Diễn giải:

- ARI=1: hai cách chia giống hệt nhau, không phụ thuộc tên nhãn.
- Gần 0: mức đồng thuận xấp xỉ ngẫu nhiên sau hiệu chỉnh.
- Có thể âm: đồng thuận thấp hơn mức kỳ vọng ngẫu nhiên.

ARI thường hữu ích khi so sánh hai cách phân hoạch trên cùng tập điểm. Nó phạt việc hai điểm bị gom cùng cụm trong cách chia này nhưng tách ra ở cách chia kia.

### 4.2. Normalized Mutual Information (NMI)

Mutual Information (MI) đo lượng thông tin chung giữa nhãn tham chiếu Y và nhãn cụm C:

\[
MI(Y,C)=\sum_{y,c}P(y,c)
\log\frac{P(y,c)}{P(y)P(c)}.
\]

NMI chuẩn hóa MI về miền [0,1] theo một cách chuẩn hóa đã chọn:

\[
NMI(Y,C)=
\frac{MI(Y,C)}{\operatorname{mean}(H(Y),H(C))}.
\]

Trong scikit-learn, cách chuẩn hóa mặc định là trung bình cộng của hai entropy; có thể chọn các cách chuẩn hóa khác. NMI bằng 1 khi hai cách chia hoàn toàn tương ứng và gần 0 khi ít thông tin chung.

NMI không hiệu chỉnh theo số cách chia ngẫu nhiên như AMI. Khi số cụm tăng, NMI có thể có xu hướng cao hơn trong một số tình huống ngẫu nhiên; nếu so sánh nhiều số cụm, nên xem thêm AMI hoặc ARI.

### 4.3. Adjusted Mutual Information (AMI)

AMI điều chỉnh Mutual Information theo giá trị kỳ vọng khi các nhãn được hoán vị ngẫu nhiên, đồng thời chuẩn hóa để so sánh:

\[
AMI=
\frac{MI-\mathbb{E}[MI]}
{\operatorname{mean}(H(Y),H(C))-\mathbb{E}[MI]}.
\]

AMI bằng 1 khi hai cách chia khớp hoàn toàn; gần 0 biểu thị mức thông tin chung tương đương ngẫu nhiên sau hiệu chỉnh. AMI có thể âm nếu mức đồng thuận thấp hơn kỳ vọng ngẫu nhiên.

### 4.4. Homogeneity, Completeness và V-measure

Ba chỉ số này diễn giải chất lượng cụm theo hai hướng:

- **Homogeneity:** mỗi cụm chỉ chứa các điểm thuộc một lớp tham chiếu hay không? Homogeneity cao nghĩa là cụm ít trộn nhiều lớp.
- **Completeness:** các điểm của cùng một lớp tham chiếu có được gom vào cùng một cụm hay không? Completeness cao nghĩa là lớp ít bị chia nhỏ qua nhiều cụm.
- **V-measure:** trung bình điều hòa của Homogeneity và Completeness.

\[
V_\beta=
\frac{(1+\beta)hc}{\beta h+c},
\]

trong đó h là Homogeneity, c là Completeness. Khi beta=1, V-measure là trung bình điều hòa cân bằng hai thành phần.

Ví dụ:

- Nếu mỗi điểm thành một cụm riêng, các cụm rất thuần nhất nên Homogeneity có thể cao, nhưng một lớp tham chiếu bị chia thành nhiều cụm nên Completeness thấp.
- Nếu tất cả điểm bị gom vào một cụm, Completeness có thể cao, nhưng cụm chứa nhiều lớp nên Homogeneity thấp.

### 4.5. So sánh nhanh các chỉ số ngoại tại

| Chỉ số | Cách nhìn | Giá trị tốt |
| --- | --- | --- |
| ARI | Đồng thuận theo cặp điểm, đã hiệu chỉnh ngẫu nhiên | Càng gần 1 càng tốt |
| AMI | Thông tin chung, đã hiệu chỉnh ngẫu nhiên | Càng gần 1 càng tốt |
| NMI | Thông tin chung đã chuẩn hóa, chưa hiệu chỉnh ngẫu nhiên | Càng gần 1 càng tốt |
| Homogeneity | Cụm có thuần nhất theo lớp tham chiếu không? | Càng gần 1 càng tốt |
| Completeness | Lớp tham chiếu có nằm gọn trong một cụm không? | Càng gần 1 càng tốt |
| V-measure | Cân bằng Homogeneity và Completeness | Càng gần 1 càng tốt |

Các chỉ số ngoại tại không yêu cầu số cụm bằng số lớp tham chiếu. Tuy nhiên, nếu số cụm khác nhiều so với số lớp, cần xem xét mục tiêu: thuật toán có thể đang chia một lớp lớn thành các phân nhóm nhỏ hữu ích, hoặc đang gom nhiều lớp khác nhau vào một cụm.

### 4.6. Vì sao không nên chỉ dùng accuracy?

Nếu cần tính accuracy, phải ánh xạ nhãn cụm sang nhãn tham chiếu, thường bằng thuật toán Hungarian trên bảng giao nhau. Kết quả phụ thuộc bài toán ánh xạ một-một và có thể bất lợi khi số cụm khác số lớp hoặc khi một lớp được chia thành nhiều cụm. ARI/AMI/NMI thường thích hợp hơn để đánh giá phân hoạch tổng thể vì bất biến với hoán vị tên cụm.

## 5. Tính chỉ số bằng scikit-learn

### 5.1. Tạo dữ liệu giả lập và phân cụm

Ví dụ tạo ba nhóm dữ liệu có nhãn tham chiếu. Nhãn này chỉ dùng để đánh giá sau phân cụm:

~~~python
import numpy as np
from sklearn.datasets import make_blobs
from sklearn.preprocessing import StandardScaler
from sklearn.cluster import KMeans

X, y_true = make_blobs(
    n_samples=900,
    centers=3,
    cluster_std=[0.60, 0.80, 0.55],
    n_features=2,
    random_state=42,
)

X_scaled = StandardScaler().fit_transform(X)

kmeans = KMeans(
    n_clusters=3,
    n_init=10,
    random_state=42,
)
cluster_labels = kmeans.fit_predict(X_scaled)
~~~

Trong ví dụ khám phá này, scaler được fit trên toàn bộ tập dữ liệu vì ta đang mô tả và phân cụm chính tập đó. Nếu cần đánh giá khả năng áp dụng cho dữ liệu tương lai, phải thiết kế quy trình holdout phù hợp và fit mọi bước biến đổi chỉ trên phần train.

### 5.2. Chỉ số nội tại

~~~python
from sklearn.metrics import (
    silhouette_score,
    silhouette_samples,
    davies_bouldin_score,
)

silhouette = silhouette_score(
    X_scaled,
    cluster_labels,
    metric="euclidean",
)
dbi = davies_bouldin_score(X_scaled, cluster_labels)
per_sample_silhouette = silhouette_samples(
    X_scaled,
    cluster_labels,
    metric="euclidean",
)

print("Silhouette:", silhouette)
print("Davies-Bouldin:", dbi)
print("Silhouette trung bình theo cụm:")
for cluster_id in np.unique(cluster_labels):
    values = per_sample_silhouette[cluster_labels == cluster_id]
    print(cluster_id, values.mean(), "n =", len(values))
~~~

Trong scikit-learn, silhouette_score và davies_bouldin_score nhận cùng ma trận đặc trưng và nhãn cụm. Dùng cùng không gian đã chuẩn hóa giúp các khoảng cách có ý nghĩa nhất quán. Hãy ghi lại metric, phép chuẩn hóa và các tham số này trong báo cáo.

### 5.3. Chỉ số ngoại tại

~~~python
from sklearn.metrics import (
    adjusted_rand_score,
    adjusted_mutual_info_score,
    normalized_mutual_info_score,
    homogeneity_score,
    completeness_score,
    v_measure_score,
)

external_results = {
    "ARI": adjusted_rand_score(y_true, cluster_labels),
    "AMI": adjusted_mutual_info_score(y_true, cluster_labels),
    "NMI": normalized_mutual_info_score(y_true, cluster_labels),
    "Homogeneity": homogeneity_score(y_true, cluster_labels),
    "Completeness": completeness_score(y_true, cluster_labels),
    "V-measure": v_measure_score(y_true, cluster_labels),
}

for name, value in external_results.items():
    print(f"{name}: {value:.4f}")
~~~

Các hàm này không cần ánh xạ nhãn cụm 0, 1, 2 sang nhãn thật trước khi tính. Có thể đổi tên cụm mà điểm số vẫn giữ nguyên. Trong bài toán thực không có y_true, bỏ phần đánh giá ngoại tại; không tự tạo nhãn giả để thay thế ground truth.

## 6. Xử lý DBSCAN và điểm nhiễu

### 6.1. Nhãn -1 có nghĩa gì?

DBSCAN gán nhãn -1 cho điểm bị xem là nhiễu (*noise*) theo hai tham số eps và min_samples. Các điểm này không thuộc cụm mật độ nào mà thuật toán tìm được.

Nếu tính silhouette hoặc DBI trực tiếp trên toàn bộ nhãn, thư viện xem -1 là một cụm nữa. Điều đó có thể không phù hợp với mục tiêu đánh giá vì nhóm nhiễu không phải một cụm có cấu trúc. Một cách báo cáo thường dùng:

1. Tính tỷ lệ điểm nhiễu trên toàn bộ dữ liệu.
2. Tính chỉ số nội tại trên các điểm không nhiễu, nếu còn ít nhất hai cụm hợp lệ.
3. Ghi rõ các chỉ số nội tại này chỉ mô tả phần điểm được DBSCAN gán vào cụm.
4. Nếu có nhãn tham chiếu, báo ARI/AMI/NMI trên toàn bộ điểm với -1 được giữ như một nhãn cụm riêng; có thể báo thêm kết quả trên phần không nhiễu, nhưng phải ghi rõ mẫu số và tỷ lệ điểm bị loại.

Không nên âm thầm loại bỏ mọi điểm nhiễu rồi báo điểm số như thể đó là chất lượng trên toàn bộ dữ liệu.

### 6.2. Ví dụ tính nội tại trên phần không nhiễu

~~~python
from sklearn.cluster import DBSCAN
from sklearn.metrics import silhouette_score, davies_bouldin_score

dbscan = DBSCAN(
    eps=0.35,
    min_samples=6,
    metric="euclidean",
)
dbscan_labels = dbscan.fit_predict(X_scaled)

noise_mask = dbscan_labels == -1
non_noise_mask = ~noise_mask
noise_ratio = noise_mask.mean()

labels_non_noise = dbscan_labels[non_noise_mask]
X_non_noise = X_scaled[non_noise_mask]
n_clusters_non_noise = len(np.unique(labels_non_noise))

print("Noise ratio:", noise_ratio)
print("Clusters excluding noise:", n_clusters_non_noise)

if 2 <= n_clusters_non_noise < len(X_non_noise):
    print(
        "Silhouette (non-noise only):",
        silhouette_score(X_non_noise, labels_non_noise),
    )
    print(
        "Davies-Bouldin (non-noise only):",
        davies_bouldin_score(X_non_noise, labels_non_noise),
    )
else:
    print("Không đủ cụm hợp lệ để tính chỉ số nội tại.")
~~~

Điều kiện kiểm tra tránh gọi chỉ số khi DBSCAN chỉ tìm thấy một cụm, không tìm thấy cụm hoặc mỗi điểm không nhiễu thành một cụm riêng. Tỷ lệ nhiễu phải được báo cùng điểm số: một cấu hình có silhouette cao trên một phần rất nhỏ dữ liệu có thể kém hữu ích hơn cấu hình có silhouette vừa phải nhưng bao phủ phần lớn điểm.

### 6.3. Chỉ số ngoại tại cho DBSCAN

~~~python
from sklearn.metrics import adjusted_rand_score, adjusted_mutual_info_score

ari_all = adjusted_rand_score(y_true, dbscan_labels)
ami_all = adjusted_mutual_info_score(y_true, dbscan_labels)

print("ARI including noise label:", ari_all)
print("AMI including noise label:", ami_all)

if non_noise_mask.any():
    ari_assigned = adjusted_rand_score(
        y_true[non_noise_mask],
        dbscan_labels[non_noise_mask],
    )
    print("ARI on assigned points only:", ari_assigned)
    print("Assigned-point coverage:", non_noise_mask.mean())
~~~

ARI trên toàn bộ dữ liệu coi tất cả điểm -1 là cùng một nhãn cụm. ARI trên phần được gán cụm bỏ qua các điểm nhiễu và trả lời câu hỏi khác; vì thế phải báo kèm coverage. Hai điểm số không nên được đặt cạnh nhau mà không giải thích cách chọn mẫu.

## 7. So sánh số cụm và cấu hình thuật toán

### 7.1. Thử nhiều giá trị k cho K-Means

Với K-Means, có thể thử nhiều số cụm k, tính Silhouette và DBI:

~~~python
from sklearn.cluster import KMeans
from sklearn.metrics import silhouette_score, davies_bouldin_score

comparison = []

for k in range(2, 8):
    model = KMeans(
        n_clusters=k,
        n_init=10,
        random_state=42,
    )
    labels = model.fit_predict(X_scaled)

    comparison.append({
        "k": k,
        "silhouette": silhouette_score(X_scaled, labels),
        "davies_bouldin": davies_bouldin_score(X_scaled, labels),
        "inertia": model.inertia_,
    })

for row in comparison:
    print(row)
~~~

Silhouette cao hơn và DBI thấp hơn thường được ưu tiên nếu các cấu hình dùng cùng dữ liệu và metric. Inertia của K-Means luôn không tăng khi tăng k, vì vậy không thể chọn k chỉ bằng cách lấy inertia nhỏ nhất. Có thể xem elbow như một tín hiệu bổ sung, không phải bằng chứng duy nhất.

### 7.2. Không tối ưu chỉ số một cách máy móc

Nếu chỉ chọn cấu hình có silhouette cao nhất, ta có thể chọn ít cụm hơn mục tiêu nghiệp vụ hoặc bỏ qua một cụm nhỏ quan trọng. Nếu chỉ chọn DBI thấp nhất, ta có thể ưu tiên cụm hình cầu dù cấu trúc thực tế phi lồi. Hãy kết hợp:

- Silhouette trung bình và phân phối theo cụm.
- DBI hoặc Calinski–Harabasz.
- Số cụm, kích thước cụm nhỏ nhất/lớn nhất.
- Tỷ lệ nhiễu (với thuật toán mật độ).
- ARI/AMI/NMI nếu có nhãn tham chiếu độc lập.
- Độ ổn định qua seed, mẫu con hoặc giai đoạn thời gian.
- Khả năng giải thích và hành động dựa trên cụm.

### 7.3. Độ ổn định qua nhiều lần chạy

K-Means có thể cho kết quả khác nhau theo khởi tạo. Một cách kiểm tra là chạy nhiều seed, lấy nhãn của cùng một tập điểm rồi tính ARI giữa từng cặp kết quả. ARI không phụ thuộc tên cụm nên phù hợp để đo mức tương đồng giữa các lần chạy.

~~~python
from itertools import combinations
from sklearn.cluster import KMeans
from sklearn.metrics import adjusted_rand_score

seed_labels = []
for seed in [1, 7, 21, 42, 99]:
    model = KMeans(
        n_clusters=3,
        n_init=1,
        random_state=seed,
    )
    seed_labels.append(model.fit_predict(X_scaled))

stability_scores = [
    adjusted_rand_score(seed_labels[i], seed_labels[j])
    for i, j in combinations(range(len(seed_labels)), 2)
]

print("Mean pairwise ARI:", np.mean(stability_scores))
print("Minimum pairwise ARI:", np.min(stability_scores))
~~~

Đoạn code giữ cùng toàn bộ điểm và thay seed khởi tạo. Nếu muốn đo độ ổn định trước thay đổi dữ liệu, cần lấy mẫu con hoặc bootstrap rồi so sánh trên phần điểm chung; cách đó đòi hỏi căn chỉnh các tập điểm trước khi tính ARI.

## 8. Các yếu tố làm chỉ số thay đổi

### 8.1. Chuẩn hóa đặc trưng

Nếu một cột là thu nhập tính bằng hàng triệu và cột khác là số lần mua hàng từ 0 đến 10, Euclidean trên dữ liệu thô có thể bị thu nhập chi phối. Kết quả silhouette và DBI khi đó phản ánh thang đo nhiều hơn cấu trúc mà ta muốn khám phá.

Hãy cân nhắc StandardScaler, RobustScaler hoặc MinMaxScaler theo phân phối và ý nghĩa đặc trưng. Việc chọn scaler cũng là một phần của mô hình phân cụm; cần báo rõ trong benchmark.

### 8.2. Số chiều và metric khoảng cách

Trong không gian nhiều chiều, khoảng cách giữa các điểm có thể trở nên ít phân biệt hơn (*distance concentration*). Silhouette dựa trên khoảng cách cặp điểm nên có thể giảm khả năng phân biệt cụm khi số chiều lớn hoặc có nhiều đặc trưng nhiễu.

Có thể xem xét chọn đặc trưng, giảm chiều (PCA/UMAP cho khám phá), hoặc metric phù hợp hơn. Nếu phân cụm trong không gian giảm chiều, cần nói rõ chỉ số được tính trên không gian gốc hay không gian đã giảm chiều; hai cách trả lời câu hỏi khác nhau.

### 8.3. Cụm phi lồi và mật độ khác nhau

Silhouette và DBI thường dễ diễn giải với các cụm gọn, tách biệt. DBSCAN có thể tìm cụm dạng cong hoặc mật độ, nhưng silhouette/DBI có thể không phản ánh đầy đủ chất lượng cấu trúc đó. Khi đó, cần xem trực quan, tỷ lệ nhiễu, độ ổn định và mức phù hợp với mục tiêu miền.

### 8.4. Điểm ngoại lệ và cụm rất nhỏ

Outlier có thể kéo tâm cụm, tăng độ phân tán và làm giảm chỉ số. Một cụm chỉ có một điểm cũng có thể khiến silhouette của điểm đó không được định nghĩa theo cách thông thường; scikit-learn quy ước silhouette của cụm một phần tử là 0. Cần xem phân phối kích thước cụm, không chỉ điểm trung bình.

### 8.5. Khác biệt giữa nhãn tham chiếu và mục tiêu phân cụm

Nhãn tham chiếu có thể mô tả một khía cạnh, trong khi thuật toán phát hiện một cấu trúc khác. Ví dụ nhãn khách hàng “VIP/standard” được gán theo doanh thu, nhưng phân cụm có thể tách theo tần suất và loại sản phẩm. ARI thấp không nhất thiết có nghĩa cụm vô dụng; nó cho biết kết quả không tái tạo nhãn tham chiếu.

## 9. Quy trình báo cáo kết quả

Một báo cáo phân cụm nên nêu:

1. Bài toán và mục đích dùng cụm.
2. Đơn vị quan sát, số mẫu, số đặc trưng và cách xử lý thiếu/ngoại lệ.
3. Phép biến đổi, chuẩn hóa và metric khoảng cách.
4. Thuật toán, siêu tham số và seed.
5. Số cụm, kích thước từng cụm và tỷ lệ nhiễu.
6. Silhouette và DBI, cùng chính sách xử lý điểm nhiễu.
7. ARI/AMI/NMI hoặc các metric ngoại tại khác nếu có nhãn tham chiếu.
8. Độ ổn định qua nhiều lần chạy hoặc mẫu con.
9. Ví dụ đại diện, điểm nằm sát ranh giới và cụm khó giải thích.
10. Giới hạn của kết luận và quyết định nghiệp vụ dựa trên cụm.

Một bảng báo cáo mẫu:

| Thuật toán | Số cụm | Noise ratio | Silhouette (non-noise) | DBI (non-noise) | ARI (all points) |
| --- | ---: | ---: | ---: | ---: | ---: |
| K-Means | 3 | 0% | 0,48 | 0,82 | 0,71 |
| DBSCAN | 4 | 8% | 0,55 | 0,69 | 0,75 |

Các số trong bảng chỉ là **ví dụ minh họa cách trình bày**, không phải kết quả từ đoạn code ở trên. Khi DBSCAN có noise, cột silhouette/DBI trong ví dụ được tính trên phần không nhiễu; ARI tính trên toàn bộ điểm. Phải ghi rõ như vậy để không hiểu nhầm hai cột dùng cùng tập mẫu.

## 10. Bài tập tự luyện

Hãy giải các bài sau trước khi xem phần tự đối chiếu.

### Bài 1 — Phân biệt chỉ số

Một nhóm có dữ liệu đặc trưng và nhãn cụm, nhưng không có nhãn tham chiếu.

a. Có thể tính Silhouette và DBI không?

b. Có thể tính ARI và NMI không?

c. Nếu sau đó chuyên gia gán nhãn tham chiếu cho một tập con, cần lưu ý điều gì khi tính chỉ số ngoại tại?

### Bài 2 — Tính Silhouette

Với một điểm i, khoảng cách trung bình trong cụm là a(i)=4, khoảng cách trung bình nhỏ nhất tới cụm khác là b(i)=6.

a. Tính s(i).

b. Diễn giải dấu và độ lớn của kết quả.

c. Nếu a(i)=7, b(i)=5, silhouette có dấu gì và điều đó gợi ý điều gì?

### Bài 3 — Tính Davies–Bouldin

Hai cụm có độ phân tán S_1=1,2, S_2=0,8, khoảng cách hai tâm M_12=4.

a. Tính R_12.

b. Nếu giữ nguyên độ phân tán nhưng khoảng cách hai tâm tăng gấp đôi, R_12 thay đổi thế nào?

c. DBI thấp có bảo đảm cụm có ý nghĩa nghiệp vụ không?

### Bài 4 — Chỉ số ngoại tại

Một kết quả phân cụm có ARI = 0,92 và NMI = 0,94 so với nhãn tham chiếu.

a. Diễn giải kết quả theo cách thận trọng.

b. Vì sao không cần đổi nhãn cụm sang đúng tên lớp trước khi tính ARI?

c. Vì sao không thể chỉ dựa vào hai điểm số này để kết luận triển khai?

### Bài 5 — DBSCAN và điểm nhiễu

DBSCAN gán 15% mẫu là -1, phần còn lại tạo thành ba cụm.

a. Khi tính silhouette chỉ trên điểm không nhiễu, câu hỏi được trả lời là gì?

b. Cần báo thêm chỉ số nào để người đọc hiểu mức bao phủ?

c. ARI trên toàn bộ điểm và ARI trên điểm không nhiễu khác nhau về ý nghĩa thế nào?

### Bài 6 — Chọn cấu hình

Hai cấu hình cho kết quả:

| Cấu hình | Silhouette | DBI | Noise ratio | Số cụm |
| --- | ---: | ---: | ---: | ---: |
| A | 0,62 | 0,55 | 35% | 2 |
| B | 0,54 | 0,71 | 5% | 5 |

a. Cấu hình nào có chỉ số nội tại tốt hơn theo hai cột đầu?

b. Vì sao chưa đủ căn cứ để chọn A?

c. Nêu ba kiểm tra bổ sung trước khi ra quyết định.

### Gợi ý tự đối chiếu

**Bài 1.** a. Có, vì cả hai là chỉ số nội tại. b. Không, vì ARI/NMI cần nhãn tham chiếu. c. Chỉ so sánh đúng các điểm có cả nhãn tham chiếu và nhãn cụm; ghi rõ tập con được đánh giá, tránh dùng nhãn tham chiếu để tinh chỉnh rồi báo điểm trên cùng tập.

**Bài 2.** a. s=(6-4)/6=0,333... b. Dương nghĩa là điểm gần cụm của mình hơn cụm lân cận, nhưng mức tách biệt chưa quá cao. c. s=(5-7)/7≈-0,286; điểm có thể gần cụm khác hơn cụm hiện tại.

**Bài 3.** a. R_12=(1,2+0,8)/4=0,5. b. Khoảng cách tâm thành 8 nên R_12=2/8=0,25, giảm một nửa. c. Không; chỉ số phản ánh hình học theo metric, không phản ánh tự động ý nghĩa nghiệp vụ.

**Bài 4.** a. Cách chia có mức đồng thuận cao với nhãn tham chiếu theo hai metric, nhưng cần kiểm tra ổn định, chất lượng từng cụm và ý nghĩa thực tế. b. ARI so sánh cặp điểm và bất biến với hoán vị tên nhãn. c. Nhãn tham chiếu có thể không phản ánh mục tiêu nghiệp vụ; chưa biết độ ổn định, khả năng tổng quát hóa và chi phí vận hành.

**Bài 5.** a. Mức gọn và tách biệt của các cụm mà DBSCAN đã gán, bỏ qua 15% điểm nhiễu. b. Noise ratio hoặc assigned-point coverage (85%). c. ARI toàn bộ tính -1 như một cụm; ARI phần không nhiễu chỉ đánh giá các điểm đã được gán, nên có thể cao hơn nhưng không phản ánh các điểm bị loại.

**Bài 6.** a. A có silhouette cao hơn và DBI thấp hơn. b. A loại 35% dữ liệu thành noise và chỉ tạo hai cụm; có thể bỏ qua phần lớn cấu trúc cần thiết. c. Xem kích thước/ý nghĩa cụm, độ ổn định, nhãn tham chiếu nếu có, tỷ lệ bao phủ và khả năng hành động theo mục tiêu.

## Tổng kết

Silhouette đo mức gần gũi trong cụm so với cụm lân cận; giá trị cao thường tốt hơn. Davies–Bouldin so sánh độ phân tán trong cụm với khoảng cách giữa tâm; giá trị thấp thường tốt hơn. Cả hai là chỉ số nội tại, phụ thuộc biểu diễn và metric khoảng cách. ARI, AMI, NMI, Homogeneity, Completeness và V-measure cần nhãn tham chiếu, đồng thời không phụ thuộc tên cụm theo cách các chỉ số so sánh nhãn thông thường. Với DBSCAN, phải công khai cách xử lý nhãn nhiễu -1 và báo tỷ lệ bao phủ. Không chọn thuật toán chỉ bằng một con số: hãy kết hợp nhiều chỉ số, kích thước cụm, độ ổn định, phân tích điểm biên và ý nghĩa nghiệp vụ.
