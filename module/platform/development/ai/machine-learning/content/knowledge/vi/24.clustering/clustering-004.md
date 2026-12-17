# Hierarchical clustering, linkage và đọc dendrogram

Giả sử một cửa hàng muốn nhóm khách hàng theo hành vi mua sắm nhưng chưa biết trước cần bao nhiêu nhóm. Một lựa chọn là K-means, nhưng phương pháp đó yêu cầu chọn K trước và trả về một cách chia phẳng. Nếu muốn xem nhóm nhỏ kết hợp thành nhóm lớn như thế nào, ta có thể dùng **hierarchical clustering (phân cụm phân cấp)**.

Hierarchical clustering xây dựng một cấu trúc cây thể hiện quan hệ lồng nhau giữa các cụm. Trong cách tiếp cận phổ biến từ dưới lên (agglomerative), ban đầu mỗi quan sát là một cụm riêng; thuật toán liên tục gộp hai cụm gần nhau nhất theo một tiêu chí gọi là **linkage**. Kết quả thường được biểu diễn bằng **dendrogram (sơ đồ cây phân cụm)**. Ta có thể cắt cây ở các độ cao khác nhau để thu được số cụm khác nhau.

Kết quả phụ thuộc vào cách đo khoảng cách giữa các điểm, cách đo khoảng cách giữa hai cụm, cách tiền xử lý và vị trí cắt cây. Vì vậy, đọc dendrogram cần hiểu cả trục độ cao lẫn quy tắc linkage đứng phía sau.

Bài học thuộc chương **Phân cụm** của module **AI_MACHINE_LEARNING**. Module tập trung chuyển bài toán thực tế thành bài toán tìm kiếm, suy luận hoặc học máy; chuẩn bị dữ liệu, xây dựng đặc trưng, huấn luyện và so sánh mô hình học máy cổ điển, phân tích sai số và khả năng khái quát hóa. Hierarchical clustering giúp khám phá cấu trúc nhóm mà không cần cố định số cụm ngay từ đầu.

Sau bài học, bạn có thể:

- Phân biệt agglomerative và divisive hierarchical clustering.
- Phân biệt distance metric giữa hai điểm với linkage giữa hai cụm.
- Giải thích single, complete, average, weighted, centroid và Ward linkage.
- Mô tả quy trình gộp cụm và ý nghĩa độ cao của lần gộp.
- Đọc dendrogram, xác định cụm bằng đường cắt ngang và hiểu ý nghĩa số cụm.
- So sánh kết quả khi thay linkage hoặc metric.
- Dùng SciPy và scikit-learn để huấn luyện, vẽ dendrogram và lấy nhãn cụm.
- Nhận biết ảnh hưởng của scale, ngoại lệ, dữ liệu hỗn hợp và độ phức tạp tính toán.

## 1. Hierarchical clustering là gì?

Hierarchical clustering tạo ra một hệ thống các cụm có quan hệ cha-con. Một cụm lớn có thể gồm nhiều cụm nhỏ; mỗi cụm nhỏ lại có thể gồm các quan sát riêng.

Khác với thuật toán phân cụm phẳng như K-means, kết quả tự nhiên của phương pháp phân cấp là một **cây phân cấp**. Số cụm được quyết định sau bằng cách chọn độ cao cắt cây hoặc một tiêu chí dừng.

### 1.1. Agglomerative: từ dưới lên

Agglomerative hierarchical clustering bắt đầu với mỗi quan sát là một cụm:

1. Tính khoảng cách giữa các cụm hiện tại.
2. Tìm cặp cụm gần nhau nhất theo linkage đã chọn.
3. Gộp hai cụm thành một cụm mới.
4. Cập nhật khoảng cách từ cụm mới đến các cụm còn lại.
5. Lặp lại cho đến khi chỉ còn một cụm hoặc đạt điều kiện dừng.

Nếu có n quan sát, quá trình đầy đủ thực hiện n−1 lần gộp.

### 1.2. Divisive: từ trên xuống

Divisive hierarchical clustering bắt đầu với toàn bộ dữ liệu trong một cụm, rồi liên tục chia cụm thành các cụm nhỏ hơn. Cách này có thể tạo ra cấu trúc phân cấp tương tự nhưng việc tìm phép chia tốt thường tốn kém hơn và cần một chiến lược chia cụ thể.

Trong thực hành cơ bản và thư viện phổ biến, agglomerative thường được dùng nhiều hơn. Các phần tiếp theo tập trung vào cách tiếp cận này.

### 1.3. Ví dụ trực quan

Giả sử có bốn điểm trên một trục:

| Điểm | Tọa độ |
| --- | ---: |
| A | 1 |
| B | 2 |
| C | 8 |
| D | 9 |

Ban đầu có bốn cụm {A}, {B}, {C}, {D}. Hai cặp gần nhất là A–B và C–D, mỗi cặp cách nhau 1. Sau khi gộp, ta có hai cụm {A,B} và {C,D}. Cuối cùng, hai cụm này được gộp thành một cụm lớn.

Thứ tự và độ cao của lần gộp cuối phụ thuộc vào linkage. Đây là lý do cùng dữ liệu có thể tạo ra dendrogram khác nhau.

## 2. Distance metric và linkage là hai khái niệm khác nhau

**Distance metric** đo khoảng cách giữa hai quan sát. Ví dụ với hai vector x và y:

Euclidean distance:

$$
d_E(x,y)=\sqrt{\sum_{j=1}^{p}(x_j-y_j)^2}.
$$

Manhattan distance:

$$
d_M(x,y)=\sum_{j=1}^{p}|x_j-y_j|.
$$

Cosine distance thường được định nghĩa từ cosine similarity:

$$
d_{\cos}(x,y)=1-
\frac{x^\top y}{\|x\|\|y\|}.
$$

Metric phù hợp phụ thuộc ý nghĩa của dữ liệu và cách ta định nghĩa hai quan sát “giống nhau”.

**Linkage** quy định cách tính khoảng cách giữa hai cụm A và B từ các khoảng cách giữa những quan sát thuộc hai cụm đó. Một số linkage dùng khoảng cách nhỏ nhất, lớn nhất hoặc trung bình; Ward dùng mức tăng của tổng bình phương sai số trong cụm.

Do đó, cần trả lời hai câu hỏi riêng:

- Hai quan sát cách nhau bao xa?
- Hai nhóm quan sát cách nhau bao xa?

### 2.1. Chuẩn hóa trước khi tính khoảng cách

Nếu một đặc trưng là thu nhập tính bằng triệu đồng, còn một đặc trưng là số lần mua từ 0 đến 10, Euclidean có thể bị chi phối bởi cột thu nhập. StandardScaler thường được dùng cho các biến số có đơn vị khác nhau:

$$
z_j=\frac{x_j-\mu_j}{s_j}.
$$

Min-Max scaling đưa giá trị về khoảng xác định, thường là [0,1]:

$$
x'_j=\frac{x_j-\min(x_j)}
{\max(x_j)-\min(x_j)}.
$$

Chuẩn hóa không tự động làm dữ liệu có ý nghĩa hơn. Nếu ngoại lệ rất lớn, StandardScaler có thể bị ảnh hưởng; nếu một biến có nhiều giá trị hằng, cần xử lý riêng. Chọn scaler theo phân phối và ý nghĩa nghiệp vụ.

### 2.2. Dữ liệu phân loại và hỗn hợp

Không nên lấy mã số của danh mục rồi coi chúng như một trục số liên tục nếu thứ tự/khoảng cách đó không có ý nghĩa. Với dữ liệu hỗn hợp, có thể cần one-hot encoding, Hamming distance, Gower distance hoặc một metric theo miền nghiệp vụ.

Ward linkage trong các triển khai chuẩn yêu cầu Euclidean distance. Không thay Ward bằng cosine hay một khoảng cách tùy ý rồi giả định ý nghĩa tối thiểu hóa phương sai trong cụm vẫn còn đúng.

## 3. Single linkage

Single linkage (liên kết đơn) định nghĩa khoảng cách giữa hai cụm là khoảng cách nhỏ nhất giữa một điểm trong cụm A và một điểm trong cụm B:

$$
D_{\mathrm{single}}(A,B)
=\min_{a\in A,b\in B}d(a,b).
$$

### 3.1. Đặc điểm

- Hai cụm được gộp nếu tồn tại ít nhất một cặp điểm gần nhau.
- Có thể nối các cụm thành chuỗi dài (chaining effect).
- Có thể nhận ra các nhóm có hình dạng kéo dài hoặc uốn cong.
- Nhạy với các điểm cầu nối hoặc nhiễu nằm giữa hai nhóm.

Ví dụ, một chuỗi điểm thưa có thể nối hai nhóm dày thành một cụm lớn dù phần lớn điểm của hai nhóm cách xa nhau.

### 3.2. Khi nào cân nhắc?

Single linkage có thể phù hợp khi cấu trúc cụm không nhất thiết tròn/đặc và có ý nghĩa liên thông. Nếu dữ liệu có nhiều điểm nhiễu hoặc các cầu nối không mong muốn, cần xem xét kỹ vì chỉ một cặp điểm gần cũng đủ làm hai cụm nhập lại.

## 4. Complete linkage

Complete linkage (liên kết đầy đủ) định nghĩa khoảng cách giữa hai cụm là khoảng cách lớn nhất giữa một điểm thuộc A và một điểm thuộc B:

$$
D_{\mathrm{complete}}(A,B)
=\max_{a\in A,b\in B}d(a,b).
$$

### 4.1. Đặc điểm

- Chỉ gộp hai cụm khi ngay cả cặp điểm xa nhất giữa chúng cũng không quá xa theo tiêu chí.
- Có xu hướng tạo cụm compact (gọn) hơn single linkage.
- Ít bị hiệu ứng nối chuỗi hơn.
- Có thể nhạy với ngoại lệ vì một cặp điểm xa chi phối khoảng cách cụm.

Complete linkage phù hợp khi muốn các điểm trong một cụm không quá xa nhau. Tuy nhiên, một điểm ngoại lệ có thể trì hoãn việc gộp cả cụm.

## 5. Average linkage

Average linkage (liên kết trung bình, thường là UPGMA) lấy trung bình tất cả khoảng cách giữa các cặp điểm thuộc hai cụm:

$$
D_{\mathrm{average}}(A,B)
=\frac{1}{|A||B|}
\sum_{a\in A}\sum_{b\in B}d(a,b).
$$

### 5.1. Đặc điểm

- Xem xét toàn bộ cặp điểm giữa hai cụm.
- Ít bị chi phối bởi một cặp gần nhất như single hoặc một cặp xa nhất như complete.
- Thường là lựa chọn trung gian giữa single và complete.
- Kích thước hai cụm ảnh hưởng số cặp khoảng cách trong phép trung bình.

Average linkage hữu ích khi muốn một cách đo khoảng cách cụm cân bằng hơn. Nó vẫn phụ thuộc metric ban đầu và không đảm bảo mọi cụm có hình dạng hoặc phương sai giống nhau.

## 6. Weighted linkage và centroid linkage

### 6.1. Weighted linkage (WPGMA)

Weighted linkage cập nhật khoảng cách từ cụm mới A∪B đến cụm C bằng trung bình không trọng số của hai khoảng cách cụm con:

$$
D_{\mathrm{weighted}}(A\cup B,C)
=\frac{D(A,C)+D(B,C)}{2}.
$$

Hai cụm con A và B có trọng số bằng nhau trong bước cập nhật, bất kể số điểm của mỗi cụm. Điều này khác average linkage, vốn tương đương trung bình theo tất cả cặp điểm và vì vậy chịu ảnh hưởng bởi kích thước cụm.

### 6.2. Centroid linkage

Centroid linkage dùng khoảng cách giữa trọng tâm hai cụm:

$$
D_{\mathrm{centroid}}(A,B)
=d(\mu_A,\mu_B),
$$

với:

$$
\mu_A=\frac{1}{|A|}\sum_{a\in A}a.
$$

Centroid linkage có trực giác đơn giản, nhưng khoảng cách giữa hai trọng tâm có thể giảm sau một lần gộp. Vì thế độ cao gộp có thể không tăng đơn điệu (inversion), khiến cách đọc dendrogram như một chuỗi độ cao tăng dần trở nên khó hơn.

## 7. Ward linkage

Ward linkage gộp cặp cụm làm tăng ít nhất tổng bình phương sai số bên trong cụm (within-cluster sum of squares, WCSS).

Với một cụm C có trọng tâm μ_C:

$$
W(C)=\sum_{x\in C}\|x-\mu_C\|^2.
$$

Khi gộp A và B, mức tăng WCSS là:

$$
\Delta W(A,B)=
W(A\cup B)-W(A)-W(B).
$$

Ta có:

$$
\Delta W(A,B)=
\frac{|A||B|}{|A|+|B|}
\|\mu_A-\mu_B\|^2.
$$

Ward chọn cặp có mức tăng này nhỏ nhất ở mỗi bước. Trong quy ước Ward linkage của SciPy, độ cao được báo là \(\sqrt{2\Delta W}\), nên độ cao không phải chính mức tăng WCSS; thứ tự ưu tiên gộp vẫn tương ứng với việc chọn \(\Delta W\) nhỏ nhất.

### 7.1. Đặc điểm

- Thường tạo các cụm khá gọn và có kích thước tương đối cân bằng.
- Hữu ích khi các cụm có dạng compact và Euclidean distance có ý nghĩa.
- Nhạy với scale và ngoại lệ vì dựa trên bình phương khoảng cách.
- Không phù hợp với mọi hình dạng cụm, đặc biệt nhóm kéo dài hoặc không lồi.

### 7.2. Điều kiện dùng Ward

Ward linkage có ý nghĩa tối thiểu hóa WCSS trong không gian Euclidean. Trong SciPy, dùng `method="ward"` với dữ liệu quan sát và metric Euclidean (mặc định); trong scikit-learn, `linkage="ward"` yêu cầu `metric="euclidean"`.

Không dùng Ward với cosine distance rồi diễn giải kết quả như mức tăng phương sai trong cụm. Nếu bài toán cần cosine distance, hãy thử linkage tương thích như average hoặc complete và đánh giá theo mục tiêu.

## 8. So sánh linkage bằng ví dụ tính tay

Xét bốn điểm một chiều:

| Điểm | A | B | C | D |
| --- | ---: | ---: | ---: | ---: |
| Tọa độ | 1 | 2 | 8 | 9 |

Khoảng cách giữa hai điểm:

| Cặp | Khoảng cách |
| --- | ---: |
| A–B | 1 |
| C–D | 1 |
| B–C | 6 |
| A–C | 7 |
| B–D | 7 |
| A–D | 8 |

Ở bước đầu, A–B và C–D là hai cặp gần nhất nên đều được gộp ở độ cao 1 (bỏ qua thứ tự xử lý khi hòa).

Sau đó, khoảng cách giữa hai cụm {A,B} và {C,D}:

**Single:**

$$
\min(7,8,6,7)=6.
$$

**Complete:**

$$
\max(7,8,6,7)=8.
$$

**Average:**

$$
\frac{7+8+6+7}{4}=7.
$$

Như vậy, cùng một dữ liệu có cùng hai lần gộp đầu nhưng độ cao lần gộp cuối khác nhau: single = 6, average = 7, complete = 8. Dendrogram phản ánh đúng quy tắc linkage đã chọn, không phải một khoảng cách cụm duy nhất tồn tại khách quan.

## 9. Dendrogram là gì và đọc như thế nào?

Dendrogram là sơ đồ cây thể hiện thứ tự và độ cao của các lần gộp.

- **Trục ngang:** các quan sát hoặc nhánh cụm; thứ tự lá có thể được xoay mà không thay đổi cấu trúc gộp.
- **Trục dọc:** độ cao/khoảng cách tại thời điểm hai nhánh được gộp theo linkage.
- **Lá (leaf):** một quan sát ban đầu.
- **Nhánh (branch):** cụm được hình thành qua một hoặc nhiều lần gộp.
- **Nút (merge node):** vị trí hai cụm con được hợp thành cụm cha.

### 9.1. Độ cao gộp có ý nghĩa gì?

Nếu hai nhánh nhập ở độ cao nhỏ, chúng được xem là gần nhau theo linkage đã chọn. Nếu một lần gộp xảy ra ở độ cao lớn hơn nhiều các lần trước, đó có thể là dấu hiệu thuật toán đang nối hai nhóm vốn tách biệt rõ.

Độ cao không luôn bằng khoảng cách giữa hai trọng tâm. Ý nghĩa của nó phụ thuộc linkage:

- Single: khoảng cách nhỏ nhất giữa hai cụm.
- Complete: khoảng cách lớn nhất giữa hai cụm.
- Average: trung bình các khoảng cách cặp điểm.
- Ward: khoảng cách theo tiêu chí tăng WCSS.
- Centroid: khoảng cách giữa hai trọng tâm.

### 9.2. Cắt dendrogram để lấy cụm

Vẽ một đường ngang tại độ cao h. Mọi nhánh chưa bị đường cắt nối với nhánh khác thuộc cùng một cụm. Số nhánh dọc mà đường cắt đi qua chính là số cụm tại mức cắt đó.

Ví dụ với bốn điểm ở mục 8:

- Cắt ở độ cao nhỏ hơn 1: bốn cụm riêng.
- Cắt trên 1 nhưng dưới lần gộp cuối: hai cụm {A,B} và {C,D}.
- Cắt trên độ cao gộp cuối: một cụm chứa cả bốn điểm.

Khi các lần gộp có cùng độ cao, việc cắt đúng ngay tại độ cao đó cần tuân theo quy ước của thư viện. Nên chọn ngưỡng giữa hai độ cao liên tiếp để diễn giải rõ ràng.

### 9.3. Lá nằm cạnh nhau không nhất thiết là gần nhất theo dữ liệu gốc

Thứ tự lá trên trục ngang có thể được xoay trong từng nhánh mà không thay đổi cấu trúc cây. Hai lá đứng cạnh nhau trong hình không nhất thiết là cặp có khoảng cách nhỏ nhất toàn cục. Muốn biết thứ tự gộp, hãy đọc các nút và độ cao, không chỉ nhìn khoảng cách ngang giữa nhãn.

### 9.4. Dendrogram không tự quyết định số cụm

Một khoảng trống lớn trên trục độ cao có thể gợi ý vị trí cắt, nhưng không phải quy tắc tuyệt đối. Số cụm cần được xem cùng:

- Mục tiêu nghiệp vụ.
- Độ ổn định của cụm.
- Chất lượng phân cụm.
- Khả năng giải thích và hành động với từng nhóm.

## 10. Chọn linkage và metric trong thực tế

| Mục tiêu hoặc cấu trúc dữ liệu | Lựa chọn có thể thử | Điều cần kiểm tra |
| --- | --- | --- |
| Muốn nhóm compact, Euclidean có ý nghĩa | Ward | Scale, ngoại lệ, giả định hình dạng cụm |
| Muốn tránh nối chuỗi | Complete hoặc Ward | Ngoại lệ có thể chi phối complete |
| Cụm kéo dài hoặc có cấu trúc liên thông | Single | Chaining effect và điểm cầu nối |
| Muốn tiêu chí trung gian | Average | Ảnh hưởng kích thước và metric |
| Cần cosine distance | Average/complete | Chuẩn hóa vector và ý nghĩa góc |
| Dữ liệu phân loại/hỗn hợp | Metric như Hamming/Gower kết hợp linkage tương thích | Mã hóa và trọng số các loại biến |

Không có linkage tốt nhất cho mọi dữ liệu. Hãy thử một số lựa chọn hợp lý trên cùng tập dữ liệu, cùng tiền xử lý và cùng cách đánh giá.

## 11. Thực hành SciPy: tạo linkage và vẽ dendrogram

SciPy cung cấp `scipy.cluster.hierarchy.linkage` để xây dựng cây và `dendrogram` để trực quan hóa. Ví dụ dùng dữ liệu nhỏ đã chuẩn hóa sẵn:

### 11.1. Tạo cây phân cấp

```python
import numpy as np
from scipy.cluster.hierarchy import linkage

X = np.array([
    [1.0],
    [2.0],
    [8.0],
    [9.0],
])

Z = linkage(X, method="average", metric="euclidean")
print(Z)
```

Ma trận `Z` có một dòng cho mỗi lần gộp và bốn cột:

| Cột | Ý nghĩa |
| --- | --- |
| `Z[i, 0]` | ID cụm/điểm thứ nhất được gộp |
| `Z[i, 1]` | ID cụm/điểm thứ hai được gộp |
| `Z[i, 2]` | Độ cao/khoảng cách gộp |
| `Z[i, 3]` | Số quan sát trong cụm mới |

Với n quan sát ban đầu, ID lá là 0 đến n−1. Lần gộp ở dòng i tạo cụm mới có ID n+i. Ma trận này là biểu diễn chuẩn để vẽ dendrogram và truy vết cấu trúc cây.

### 11.2. Vẽ dendrogram và đường cắt

```python
import matplotlib.pyplot as plt
from scipy.cluster.hierarchy import dendrogram

plt.figure(figsize=(8, 4))
dendrogram(
    Z,
    labels=["A", "B", "C", "D"],
    color_threshold=6.5,
)
plt.axhline(y=6.5, linestyle="--", label="cut height = 6.5")
plt.ylabel("Linkage distance")
plt.xlabel("Observation")
plt.legend()
plt.tight_layout()
plt.show()
```

Với average linkage trong ví dụ, lần gộp cuối ở độ cao 7; đường cắt 6,5 nằm giữa hai lần gộp cuối và cho hai cụm {A,B} và {C,D}.

### 11.3. Lấy nhãn cụm từ dendrogram

```python
from scipy.cluster.hierarchy import fcluster

labels = fcluster(
    Z,
    t=6.5,
    criterion="distance",
)
print(labels)
```

`criterion="distance"` cắt theo ngưỡng khoảng cách. Nhãn cụm là mã định danh do thuật toán gán; số 1 hoặc 2 không biểu thị thứ tự hay mức độ tốt/xấu.

Có thể dùng `criterion="maxclust"` để yêu cầu tối đa một số cụm nhất định:

```python
labels_k = fcluster(
    Z,
    t=2,
    criterion="maxclust",
)
```

`maxclust` yêu cầu không quá K cụm; khi có các lần gộp hòa ở cùng độ cao, kết quả có thể có ít cụm hơn K.

### 11.4. Truyền ma trận khoảng cách có sẵn

Nếu đã có ma trận khoảng cách vuông D kích thước n×n, SciPy `linkage` không nên nhận trực tiếp ma trận vuông như thể đó là ma trận đặc trưng. Hãy chuyển nó thành condensed distance vector:

```python
from scipy.spatial.distance import pdist, squareform
from scipy.cluster.hierarchy import linkage

distances = pdist(X, metric="euclidean")
Z = linkage(distances, method="average")

# Nếu đang có ma trận vuông D:
# condensed = squareform(D, checks=True)
# Z = linkage(condensed, method="average")
```

`pdist` trả về dạng condensed gồm các khoảng cách cặp đôi không lặp. Nếu truyền ma trận vuông D trực tiếp, thư viện có thể hiểu mỗi hàng của D là một quan sát mới và phân cụm các hàng đó — đây là lỗi thường gặp.

Ward cần Euclidean distances từ biểu diễn điểm phù hợp; không dùng một ma trận khoảng cách cosine tùy ý với `method="ward"`.

## 12. Thực hành scikit-learn: AgglomerativeClustering

`AgglomerativeClustering` trả về nhãn cụm phẳng sau khi cắt cây. Ví dụ:

```python
from sklearn.cluster import AgglomerativeClustering
from sklearn.preprocessing import StandardScaler

X_scaled = StandardScaler().fit_transform(X_numeric)

model = AgglomerativeClustering(
    n_clusters=3,
    metric="euclidean",
    linkage="ward",
)

cluster_labels = model.fit_predict(X_scaled)
```

Với dữ liệu thực, scaler phải được fit trong quy trình train phù hợp; nếu cần đánh giá tổng quát hóa, hãy tách dữ liệu và tránh fit preprocessing trên test.

### 12.1. Cắt theo distance threshold

Nếu muốn chọn ngưỡng khoảng cách thay vì đặt số cụm:

```python
model = AgglomerativeClustering(
    n_clusters=None,
    distance_threshold=5.0,
    metric="euclidean",
    linkage="ward",
    compute_full_tree=True,
    compute_distances=True,
)

cluster_labels = model.fit_predict(X_scaled)
```

Khi dùng `distance_threshold`, đặt `n_clusters=None`. `compute_distances=True` lưu khoảng cách gộp trong thuộc tính `distances_`, hữu ích khi cần kiểm tra các lần gộp.

### 12.2. Chọn metric và linkage trong scikit-learn

Một số kết hợp thường dùng:

```python
# Ward: chỉ dùng Euclidean
AgglomerativeClustering(
    n_clusters=3,
    metric="euclidean",
    linkage="ward",
)

# Average với cosine distance
AgglomerativeClustering(
    n_clusters=3,
    metric="cosine",
    linkage="average",
)

# Complete với Manhattan distance
AgglomerativeClustering(
    n_clusters=3,
    metric="manhattan",
    linkage="complete",
)
```

Tên tham số hiện dùng trong scikit-learn là `metric`; các phiên bản cũ từng dùng `affinity`. Nếu môi trường có phiên bản cũ, kiểm tra API tương ứng thay vì trộn hai cách gọi.

### 12.3. Lưu ý về dendrogram

`AgglomerativeClustering` trả nhãn và cây gộp qua các thuộc tính như `children_`; nó không trực tiếp trả ma trận linkage theo định dạng SciPy trong mọi phiên bản. Nếu cần dendrogram đầy đủ, có thể dùng SciPy `linkage` trên cùng biểu diễn và linkage, hoặc chuyển `children_` cùng `distances_` thành ma trận linkage theo đúng quy ước chỉ số cụm.

## 13. Đánh giá chất lượng phân cụm

Phân cụm thường không có nhãn thật, vì vậy không thể chỉ dùng accuracy. Một số cách đánh giá:

### 13.1. Silhouette score

Với một điểm i:

- a(i): khoảng cách trung bình từ i đến các điểm cùng cụm.
- b(i): khoảng cách trung bình nhỏ nhất từ i đến một cụm khác.

Silhouette:

$$
s(i)=\frac{b(i)-a(i)}{\max(a(i),b(i))}.
$$

Giá trị gần 1 thường cho thấy điểm nằm gần cụm của mình và xa cụm khác; gần 0 cho thấy điểm ở ranh giới; âm cho thấy có thể điểm phù hợp với cụm khác hơn. Silhouette phụ thuộc metric và không phù hợp như nhau với mọi hình dạng cụm.

### 13.2. Cophenetic correlation

Khoảng cách cophenetic của hai điểm là độ cao tại đó hai điểm lần đầu thuộc cùng một cụm trong cây. Cophenetic correlation đo tương quan giữa khoảng cách gốc và khoảng cách cophenetic:

- Giá trị cao cho thấy cây bảo toàn tương đối cấu trúc khoảng cách cặp đôi.
- Nó không chứng minh các cụm có ý nghĩa nghiệp vụ hoặc dự đoán tốt.
- Kết quả phụ thuộc metric gốc và linkage.

### 13.3. Độ ổn định và khả năng diễn giải

Có thể đánh giá thêm:

- Thay đổi mẫu hoặc seed có làm cụm biến động mạnh không?
- Các cụm có đặc trưng khác nhau rõ ràng không?
- Có cụm chỉ chứa vài ngoại lệ không?
- Kết quả có ổn định khi thay linkage hoặc ngưỡng cắt hợp lý không?
- Nhóm có hỗ trợ hành động nghiệp vụ cụ thể không?

Một cấu hình có silhouette cao hơn chưa chắc là lựa chọn tốt nhất nếu các cụm khó diễn giải hoặc không ổn định.

## 14. Giới hạn, độ phức tạp và lỗi thường gặp

### 14.1. Chi phí tính toán

Hierarchical clustering thường cần lưu hoặc cập nhật nhiều khoảng cách cặp đôi. Với n quan sát, số cặp khoảng cách là:

$$
\frac{n(n-1)}{2}.
$$

Vì vậy bộ nhớ cho ma trận khoảng cách tăng theo bậc hai của n. Các thuật toán và thư viện có thể tối ưu thời gian, nhưng phương pháp phân cấp đầy đủ thường khó mở rộng tới hàng triệu quan sát.

### 14.2. Gộp sai không thể tách lại

Trong agglomerative clustering, mỗi lần gộp là quyết định tham lam. Khi hai cụm đã nhập, thuật toán cơ bản không tách chúng ra ở bước sau. Một lần gộp sớm không tốt có thể ảnh hưởng toàn bộ phần còn lại của cây.

### 14.3. Ngoại lệ và scale

- Single có thể bị nối bởi điểm cầu.
- Complete có thể bị một điểm xa chi phối.
- Ward nhạy với bình phương khoảng cách.
- Scale không phù hợp làm một số cột chi phối metric.

Kiểm tra ngoại lệ, đơn vị đo và cách chuẩn hóa trước khi diễn giải kết quả.

### 14.4. Dendrogram có inversion

Với single, complete, average và Ward, độ cao gộp có tính đơn điệu theo cách dùng chuẩn. Centroid và median linkage có thể tạo inversion: một lần gộp sau xảy ra ở độ cao thấp hơn một lần gộp trước. Vì vậy không nên áp dụng máy móc quy tắc “đường cắt ngang ở mọi độ cao đều tạo cùng diễn giải lồng nhau” cho các linkage không đơn điệu.

### 14.5. Nhầm thứ tự lá với khoảng cách

Các lá có thể được xoay trong từng nhánh. Khoảng cách ngang giữa hai lá không biểu diễn khoảng cách dữ liệu; độ cao nút gộp mới là thông tin linkage.

### 14.6. Chọn số cụm chỉ từ một khoảng trống

Khoảng nhảy lớn trong độ cao là gợi ý, không phải chứng minh có số cụm “đúng”. Cần xem silhouette, độ ổn định, kích thước nhóm và ý nghĩa thực tế.

## 15. Bài tập tự luyện

Các bài tập độc lập. Hãy tự giải trước khi xem phần tự đối chiếu.

**Bài 1 — Phân biệt metric và linkage.** Giải thích sự khác nhau giữa Euclidean distance và average linkage. Mỗi khái niệm dùng để trả lời câu hỏi nào?

**Bài 2 — Tính linkage.** Hai cụm A={1,2} và B={8,9} trên trục số. Tính single, complete và average linkage theo khoảng cách Euclidean.

**Bài 3 — Chọn Ward.** Vì sao Ward linkage gắn với Euclidean distance và WCSS? Có nên dùng Ward với cosine distance rồi diễn giải là giảm phương sai trong cụm không?

**Bài 4 — Đọc dendrogram.** Một dendrogram có các lần gộp ở độ cao 1, 1, 4, 9. Nếu cắt tại 6, có bao nhiêu cụm? Nếu cắt tại 0,5 thì sao?

**Bài 5 — Single chaining.** Vì sao single linkage có thể nối hai nhóm dày qua một chuỗi điểm trung gian? Nêu một rủi ro.

**Bài 6 — Average và weighted.** Average linkage và weighted linkage khác nhau ở đâu khi hai cụm được gộp có kích thước rất khác nhau?

**Bài 7 — SciPy input.** Bạn có ma trận khoảng cách vuông D. Vì sao không nên truyền trực tiếp D vào `linkage`? Cần chuyển đổi thế nào?

**Bài 8 — Dữ liệu hỗn hợp.** Dữ liệu gồm thu nhập, tuổi và vùng địa lý. Nêu hai vấn đề nếu mã hóa vùng thành 0,1,2 rồi dùng Ward. Đề xuất hướng xử lý.

**Bài 9 — Chọn số cụm.** Dendrogram gợi ý cắt tại 3 cụm nhưng silhouette cao nhất ở 5 cụm. Bạn sẽ kiểm tra thêm điều gì trước khi quyết định?

### Tự đối chiếu đáp án

1. Euclidean đo khoảng cách giữa hai điểm; average linkage đo khoảng cách giữa hai cụm bằng trung bình khoảng cách của mọi cặp điểm nằm ở hai cụm.
2. Các khoảng cách giữa A và B là 7, 8, 6, 7. Single = **6**; complete = **8**; average = **7**.
3. Ward chọn lần gộp làm tăng WCSS ít nhất trong không gian Euclidean. Cosine không phải metric Euclidean tương đương trong cách dùng này; dùng Ward với cosine sẽ không còn diễn giải đúng tiêu chí tăng WCSS.
4. Có 5 lá và 4 lần gộp. Cắt tại 6 nằm sau lần gộp ở độ cao 4 nhưng trước độ cao 9 nên có **2 cụm**. Cắt tại 0,5 thấp hơn lần gộp đầu ở độ cao 1 nên vẫn có **5 cụm**.
5. Chỉ cần một cặp điểm giữa hai nhóm gần nhau là single có thể gộp chúng. Chuỗi nhiễu hoặc cầu nối mỏng có thể làm các nhóm vốn tách biệt nhập thành một cụm.
6. Average tính trung bình trên tất cả cặp điểm nên cụm lớn có nhiều cặp hơn; weighted cập nhật bằng trung bình hai khoảng cách cụm con với trọng số bằng nhau, không phụ thuộc kích thước cụm con.
7. `linkage` có thể hiểu từng hàng D là một vector quan sát, dẫn tới phân cụm các hàng của ma trận khoảng cách. Hãy chuyển ma trận vuông thành condensed vector bằng `scipy.spatial.distance.squareform(D)` rồi truyền vector đó.
8. Mã 0,1,2 áp đặt thứ tự và khoảng cách giả cho vùng địa lý; thu nhập có scale lớn có thể lấn át tuổi và danh mục. Có thể one-hot/metric hỗn hợp như Gower, chuẩn hóa biến số và dùng linkage tương thích; Ward chỉ dùng khi biểu diễn Euclidean có ý nghĩa.
9. Kiểm tra kích thước và diễn giải cụm, độ ổn định theo mẫu, silhouette theo metric phù hợp, cophenetic correlation, ngoại lệ và mục tiêu nghiệp vụ. Không chọn chỉ vì một metric hoặc một khoảng trống trên dendrogram.

## Ghi nhớ

Hierarchical clustering xây dựng cây cụm bằng cách gộp hoặc chia các nhóm. Trong agglomerative clustering, distance metric đo khoảng cách giữa điểm, còn linkage quyết định khoảng cách giữa cụm: single dùng min, complete dùng max, average dùng trung bình các cặp, weighted cho hai cụm con trọng số ngang nhau, centroid dùng trọng tâm và Ward tối thiểu hóa mức tăng WCSS trong không gian Euclidean. Dendrogram cho thấy thứ tự và độ cao gộp; cắt ngang cây tạo ra các cụm phẳng. Hãy chuẩn hóa và chọn metric phù hợp, so sánh linkage, kiểm tra độ ổn định và chất lượng cụm, rồi mới quyết định ngưỡng cắt theo mục tiêu thực tế.
