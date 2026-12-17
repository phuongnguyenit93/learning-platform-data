# So sánh kết quả phân cụm qua nhiều lần khởi tạo

Một nhóm phân tích muốn **phân khúc người dùng** dựa trên mức độ sử dụng và nhu cầu hỗ trợ. Khi chạy K-means hai lần trên **cùng một bảng dữ liệu**, đôi khi kết quả mang các số cụm khác nhau: cụm 0 của lần chạy thứ nhất lại thành cụm 2 ở lần chạy thứ hai. Đó có thể chỉ là **đổi nhãn**. Nhưng cũng có trường hợp những người dùng ở ranh giới chuyển sang cụm khác, kích thước cụm thay đổi và mô tả “nhóm khách cần hỗ trợ cao” không còn giống nhau.

Nếu chỉ so cột `cluster_id` theo phép bằng, analyst có thể kết luận sai rằng hai lời giải hoàn toàn khác. Nếu chỉ chọn lần có **inertia nhỏ nhất**, analyst có thể bỏ qua một phân khúc thiếu ổn định. Ngược lại, nếu dùng **điểm ổn định cao** làm bằng chứng “phân khúc đúng” thì cũng không hợp lý: một thuật toán có thể lặp lại rất nhất quán một lời giải không có ý nghĩa kinh doanh.

Bài **“So sánh kết quả phân cụm qua nhiều lần khởi tạo”** thuộc chương **Thực hành thống kê với Python**, học phần **DATA_ANALYTICS**. Học phần này hướng tới chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu; dùng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân khúc và dự báo, từ đó đưa ra khuyến nghị có căn cứ. Bài tập trung vào quy trình **thực hành Python với pandas, scikit-learn, SciPy và NumPy** để so sánh nhiều lần khởi tạo phân cụm có kiểm soát: khóa dữ liệu, đánh giá chất lượng hình học, so sánh phân hoạch không phụ thuộc nhãn và rút ra quyết định có ghi giới hạn.

**Toàn bộ bối cảnh người dùng, cụm và các số trong bài là dữ liệu học tập hư cấu, không phải dữ liệu nội bộ, KPI hay phân khúc chính thức của Rental App.** Bài có **hai thực hành được tách riêng**:

1. **Mini-case kiểm tay:** 12 đối tượng P01–P12 với **bốn phân hoạch giả định R1–R4** đã cho sẵn. Nhãn được đặt thủ công để học ARI, đổi nhãn và ma trận đồng cụm; **không tuyên bố chúng là output K-means đã chạy**.
2. **Notebook thực nghiệm:** tự tạo **240 quan sát 2 chiều** bằng `make_blobs`, rồi chạy K-means nhiều seeds trên **cùng dữ liệu và cùng cấu hình**, tính inertia, silhouette, ARI, contingency, consensus và trực quan hóa. Các metric cụ thể của notebook phải **được tính khi thực thi**, không tự bịa ra số.

**Thông điệp chính:** độ ổn định **theo khởi tạo** trả lời “thuật toán có lặp lại cùng một cách phân nhóm khi đổi điểm bắt đầu không?”, chứ không tự trả lời “có đúng số cụm không?”, “các cụm có ý nghĩa kinh doanh không?” hay “can thiệp vào nhóm này sẽ làm kết quả cải thiện không?”.

## 1. Mục tiêu học tập

Sau bài, người học có thể:

1. Giải thích vì sao K-means dùng nhiều điểm khởi tạo và có thể hội tụ tới **cực tiểu cục bộ** khác nhau.
2. Phân biệt **dữ liệu đầu vào**, **feature space**, **số cụm K**, **khởi tạo**, **seed** và **thuật toán tối ưu**.
3. Phân biệt **đổi số nhãn cụm** với **thay đổi membership thực sự**.
4. Nêu đúng **đơn vị quan sát** và khóa định danh khi so hai lần chạy.
5. Biết so sánh các lần chạy phải dùng **cùng hàng theo cùng thứ tự/ID**, cùng preprocessing, cùng K và cùng distance metric.
6. Giải thích inertia và giới hạn khi so sánh kết quả phân cụm.
7. Tính/diễn giải silhouette score và trường hợp không xác định.
8. Nêu ý nghĩa ARI (*Adjusted Rand Index*) và vì sao nó **bất biến khi hoán vị nhãn**.
9. Phân biệt ARI, AMI và các metric so sánh phân hoạch khác.
10. Tính ARI của những phân hoạch nhỏ bằng bảng giao và phép đếm cặp.
11. Tạo **ma trận ARI giữa nhiều lần chạy**, tóm tắt mean/min/max và cảnh báo khi một lần kém ổn định.
12. Xây **co-assignment/consensus matrix** và diễn giải cặp đối tượng có xác suất đồng cụm thực nghiệm cao/thấp.
13. Dùng contingency table và thuật toán Hungarian để **căn nhãn phục vụ hiển thị**.
14. Phân biệt **một run với n_init=1** và **một KMeans fit với n_init>1** tự chọn nghiệm theo objective.
15. Hiểu `random_state` giúp tái lập số ngẫu nhiên nhưng không tự bảo đảm khái quát hóa hoặc fairness.
16. Dựng dữ liệu mô phỏng, scale features và fit nhiều lần từ notebook tự chứa.
17. Kiểm số dòng, số nhóm, nhãn finite, centers, inertia, độ hội tụ và kích thước cụm.
18. Phân biệt đánh giá **trên cùng mẫu** với đánh giá **qua lấy mẫu lại**, **qua thời gian** và **qua thay đổi tham số**.
19. Biết vì sao resampling cần xử lý **khác tập ID** trước khi tính ARI.
20. Nhận diện các trường hợp K-means không phù hợp: cụm phi cầu, nhiễu, outliers, kích thước/variance rất khác.
21. Không dùng p-value tùy tiện từ nhiều random seeds như thể đó là nhiều mẫu người dùng độc lập.
22. Viết báo cáo so sánh có **hiệu quả objective, ổn định, quy mô cụm, mô tả feature và giới hạn**.
23. Xây một quy trình QA/reproducibility phù hợp trước khi triển khai phân khúc.

## 2. Khóa câu hỏi kinh doanh và định nghĩa “giống nhau”

Một yêu cầu vận hành hư cấu:

> “Nếu chạy K-means 20 lần từ các seeds khác nhau với **cùng 240 người dùng**, cùng hai đặc trưng đã chuẩn hóa và \(K=4\), những người dùng có được phân vào các nhóm tương tự nhau không? Lần chạy nào đạt inertia tốt? Những nhóm nào có membership không ổn định? Có đủ bằng chứng để dùng phân khúc trong dashboard thử nghiệm chưa?”

Trước khi mở notebook, ghi hợp đồng đo lường:

| Thành phần | Quy ước |
|---|---|
| Đối tượng nghiên cứu | Người dùng **giả định** tại một snapshot đã khóa |
| Grain | **Một hàng trên một user_id** |
| Features | Hai score số học mô phỏng; không chứa nhãn cụm từ lần chạy trước |
| K | **4** ở bài multi-start chính; có bài phụ K=3 để so cấu hình |
| Thuật toán | scikit-learn `KMeans` với Euclidean distance |
| Preprocessing | `StandardScaler` fit một lần trên đúng bảng dùng để khám phá |
| Randomness | Thay `random_state` ở **từng run**, `n_init=1` |
| Giữ cố định | X, thứ tự hàng/ID, scaler, K, init method, tolerance, max_iter, version |
| Chất lượng nội tại | Inertia; silhouette trên cùng feature space |
| Độ ổn định | Pairwise ARI/AMI, consensus, size distribution và per-cluster overlap |
| Baseline | So với lần run có inertia thấp nhất, nhưng không dùng nó như ground truth |
| Limitation | Một snapshot cùng mẫu; không chứng minh temporal/generalization stability |

**“Giống nhau” có nhiều cấp độ:**

- **Cùng mục tiêu tối ưu:** inertia xấp xỉ bằng nhau.
- **Cùng phân hoạch:** mọi cặp đối tượng có quan hệ cùng/khác cụm như nhau — bất kể số nhãn.
- **Cùng số lượng ở mỗi cụm:** histogram kích thước giống nhau, nhưng membership có thể rất khác.
- **Cùng đặc trưng kinh doanh:** profiles tương tự nhau theo features, dù vài người đổi cụm.
- **Cùng độ bền qua thời gian:** membership người dùng/logic nhóm có duy trì khi dữ liệu thay không?
- **Cùng tác dụng kinh doanh:** một hành động theo cụm tạo ra kết quả phù hợp — cần đánh giá/causal design riêng.

Không được đổi các định nghĩa này cho nhau chỉ vì bảng báo cáo đều ghi từ **stability**.

## 3. Vì sao phải chạy nhiều lần khởi tạo?

Với \(n\) điểm \(x_i\in\mathbb{R}^p\), K-means muốn tối thiểu hóa tổng bình phương khoảng cách trong cụm (*within-cluster sum of squares*, WCSS/inertia):

\[
J(\mathcal C,\mu)
=\sum_{j=1}^{K}
\sum_{i:x_i\in C_j}
\|x_i-\mu_j\|_2^2.
\]

Trong đó \(\mu_j\) là centroid của cụm \(j\). Thuật toán thường luân phiên:

1. Chọn/khởi tạo \(K\) centroids ban đầu.
2. Gán mỗi điểm vào centroid gần nhất.
3. Cập nhật centroid bằng trung bình các điểm được gán.
4. Lặp đến khi tiêu chí dừng thỏa hoặc hết số vòng.

Objective có thể có **nhiều cực tiểu cục bộ**. Khởi tạo khác nhau có thể cho:

- Các centroids khác vị trí.
- Các đối tượng ranh giới đổi nhóm.
- Inertia cuối cùng khác nhau.
- Cụm nhỏ bị gộp/tách khác nhau.
- Một cách gán giống hệt nhau nhưng **mã số nhãn** đảo vị trí.

**Nhiều seeds không sinh thêm dữ liệu độc lập.** Chúng tạo nhiều lời giải của **cùng bài toán tối ưu**.

### 3.1. `init="random"` và `init="k-means++"`

- `init="random"`: chọn centroids ban đầu ngẫu nhiên từ dữ liệu theo cơ chế thư viện; có thể kém ổn định hơn.
- `init="k-means++"`: khởi tạo có ưu tiên khoảng cách, thường giúp tìm nghiệm tốt hơn, **không bảo đảm tối ưu toàn cục**.
- Thay `random_state` thay đổi chuỗi số ngẫu nhiên; cùng seed+cấu hình+version+hardware thường giúp tái lập.
- `n_init=1`: một quá trình khởi tạo–tối ưu trong mỗi `.fit()`, thuận tiện khi muốn quan sát nhiều runs riêng.
- `n_init=20`: bên trong một lần `.fit()`, thư viện chạy nhiều restarts và **chọn một nghiệm có inertia nhỏ nhất**; muốn đo stability vẫn cần lưu các kết quả riêng thay vì chỉ output cuối.
- `n_init="auto"` có hành vi **tùy `init` và version**; để thực hành so chính xác nhiều runs nên **đặt n_init=1 tường minh** và lưu version.

### 3.2. Hội tụ không phải “đúng về mặt kinh doanh”

K-means có thể dừng hợp lệ với inertia thấp trong feature space, nhưng:

- Feature đã scale sai.
- K=4 không tương ứng bốn nhóm hành vi hữu ích.
- Một outlier làm lệch centroid.
- Nhóm có hình dạng phức tạp bị ép thành hình gần cầu.
- Nhóm chứa biến nhạy cảm/đại diện gián tiếp gây rủi ro công bằng.
- Dữ liệu chỉ là các users xuất hiện sau một selection filter.

Vì vậy báo cáo cần **objective, stability, diagnostic và diễn giải business**, không chỉ một số inertia.

## 4. Nhãn cụm là ký hiệu, không phải định danh có nghĩa cố định

Giả sử phân hoạch A:

| Đối tượng | Nhãn A | Nhóm theo bản chất |
|---|---:|---|
| P01–P04 | 0 | Nhóm thứ nhất |
| P05–P08 | 1 | Nhóm thứ hai |
| P09–P12 | 2 | Nhóm thứ ba |

Phân hoạch B:

| Đối tượng | Nhãn B | Nhóm theo bản chất |
|---|---:|---|
| P01–P04 | 2 | Nhóm thứ nhất |
| P05–P08 | 0 | Nhóm thứ hai |
| P09–P12 | 1 | Nhóm thứ ba |

A và B có **membership giống hệt nhau**; chỉ cách gắn con số 0,1,2 thay đổi. Phép so:

~~~python
# Ví dụ KHÔNG NÊN dùng để đo cùng phân hoạch.
np.mean(labels_A == labels_B)
~~~

có thể cho 0%, dù **Adjusted Rand Index bằng 1**. Đây là **label switching**. Một cụm 0 ở run sau **không tự là** cụm 0 ở run trước. Đừng nối lịch sử cluster_id thô để nói “người dùng đã chuyển phân khúc” nếu chưa có quy tắc căn nhãn và matching.

### 4.1. Câu hỏi đúng cho phân hoạch

> “Hai đối tượng \(i,j\) có được xếp **cùng một nhóm** trong cả hai lần chạy không?”

Quan hệ đồng cụm là bất biến với đổi mã nhãn. ARI, AMI và co-assignment matrix dùng quan hệ phân hoạch nên so sánh được ngay cả khi nhãn bị hoán vị.

## 5. Mini-case kiểm tay: 12 điểm, 4 phân hoạch giả định

Đây là phần **độc lập với 240 điểm notebook**; bốn cột nhãn được **đặt thủ công**, không phải kết quả thư viện đã chạy. Các đối tượng đều xuất hiện **một lần ở mỗi phân hoạch** và thứ tự P01→P12 cố định.

| ID | R1 | R2 | R3 | R4 |
|---|---:|---:|---:|---:|
| P01 | 0 | 2 | 0 | 0 |
| P02 | 0 | 2 | 0 | 0 |
| P03 | 0 | 2 | 0 | 0 |
| P04 | 0 | 2 | 1 | 0 |
| P05 | 1 | 0 | 1 | 1 |
| P06 | 1 | 0 | 1 | 1 |
| P07 | 1 | 0 | 1 | 1 |
| P08 | 1 | 0 | 1 | 2 |
| P09 | 2 | 1 | 2 | 2 |
| P10 | 2 | 1 | 2 | 2 |
| P11 | 2 | 1 | 2 | 2 |
| P12 | 2 | 1 | 2 | 2 |

Nhìn bảng:

- **R1 và R2** giống nhau **hoàn toàn về phân hoạch**, chỉ hoán vị số nhãn.
- **R3** chuyển P04 khỏi nhóm P01–P03 sang nhóm chứa P05–P08.
- **R4** chuyển P08 khỏi nhóm P05–P07 sang nhóm P09–P12.
- R3 và R4 đổi **hai đối tượng khác nhau** so với R1, nên độ giống nhau thấp hơn.
- Tất cả là ba nhóm không rỗng, nhưng quy mô không giống hệt nhau.

### 5.1. Kích thước cụm

| Run | Kích thước nhãn 0 | Nhãn 1 | Nhãn 2 | Tổng |
|---|---:|---:|---:|---:|
| R1 | 4 | 4 | 4 | **12** |
| R2 | 4 | 4 | 4 | **12** |
| R3 | 3 | 5 | 4 | **12** |
| R4 | 4 | 3 | 5 | **12** |

**Cùng histogram kích thước cụm không bảo đảm cùng membership.** R3 và R4 cùng có nhóm cỡ 3,4,5 nếu không quan tâm nhãn, nhưng **không phải cùng phân hoạch**. Đó là lý do phải dùng pairwise partition comparison.

## 6. ARI: so hai phân hoạch mà không cần “true labels”

**Adjusted Rand Index (ARI)** so quan hệ **cùng/khác cụm** trên mọi cặp đối tượng trong hai phân hoạch và điều chỉnh mức trùng kỳ vọng theo một null model hoán vị phân bố cụm.

Với bảng giao \(n_{ij}\) giữa các cụm của phân hoạch U và V, \(a_i=\sum_j n_{ij}\), \(b_j=\sum_i n_{ij}\), \(n\) điểm:

\[
ARI
=\frac{
\sum_{ij}\binom{n_{ij}}2
-\frac{\sum_i\binom{a_i}2\sum_j\binom{b_j}2}{\binom n2}
}{
\frac12\left(
\sum_i\binom{a_i}2+\sum_j\binom{b_j}2
\right)
-\frac{\sum_i\binom{a_i}2\sum_j\binom{b_j}2}{\binom n2}
}.
\]

Quy ước \(\binom x2=x(x-1)/2\).

Diễn giải:

- **ARI=1:** hai phân hoạch trùng **hoàn toàn**, kể cả khi số nhãn khác.
- **ARI≈0:** mức tương đồng gần kỳ vọng ngẫu nhiên **theo null điều chỉnh**; không có nghĩa “không có đối tượng nào cùng cụm”.
- **ARI có thể âm:** mức thỏa thuận thấp hơn kỳ vọng theo null.
- ARI **không yêu cầu nhãn ground truth**; có thể so hai đầu ra K-means cùng dataset.
- ARI không đo **độ tách hình học**, **có ý nghĩa kinh doanh**, **fairness** hoặc **causal effect**.
- Với K, phân bố sizes và số đối tượng quá nhỏ, một biến động nhãn có thể ảnh hưởng metric đáng kể.

**Điều kiện bắt buộc:** hai label vectors phải có **cùng đối tượng tương ứng ở từng vị trí**, không đơn thuần cùng độ dài.

### 6.1. Tính tay ARI R1 và R3

R1 có ba nhóm kích thước (4,4,4). R3 có ba nhóm (3,5,4). Bảng giao nếu xét R1 theo hàng và R3 theo cột:

| R1 \\ R3 | 0 | 1 | 2 | Tổng R1 |
|---|---:|---:|---:|---:|
| 0 | 3 | 1 | 0 | 4 |
| 1 | 0 | 4 | 0 | 4 |
| 2 | 0 | 0 | 4 | 4 |
| **Tổng R3** | **3** | **5** | **4** | **12** |

Số cặp cùng cụm ở **cả hai**:

\[
\sum_{ij}\binom{n_{ij}}2
=\binom32+\binom12+\binom42+\binom42
=3+0+6+6=\boxed{15}.
\]

Số cặp cùng cụm theo mỗi phân hoạch:

\[
A=\sum_i\binom{a_i}{2}
=3\binom42=\boxed{18},
\]

\[
B=\sum_j\binom{b_j}{2}
=\binom32+\binom52+\binom42
=3+10+6=\boxed{19}.
\]

Tổng cặp \(\binom{12}{2}=\boxed{66}\). Kỳ vọng theo null:

\[
E=\frac{18\times19}{66}
\approx\boxed{5,1818}.
\]

Do đó:

\[
ARI(R1,R3)
=\frac{15-E}{(18+19)/2-E}
\approx\boxed{0,737201}.
\]

Nhãn của R3 có đổi tên thì **bảng giao có thể hoán vị cột**, nhưng các tổ hợp \(\binom{n_{ij}}2\) và ARI **không đổi**.

### 6.2. Tính tay ARI R3 với R4

Hai phân hoạch cùng có tổng số cặp within-cluster:

\[
A=B=19.
\]

Số cặp cùng cụm ở cả hai chỉ còn **12**; kỳ vọng:

\[
E=\frac{19\times19}{66}
\approx5,469697.
\]

Suy ra:

\[
ARI(R3,R4)
=\frac{12-E}{19-E}
\approx\boxed{0,482643}.
\]

R3 và R4 có **ARI thấp hơn** dù số cụm bằng nhau. Đây là biến động membership ở P04/P08, không chỉ đổi tên nhãn.

## 7. Toàn bộ ma trận ARI của 4 phân hoạch

| ARI | R1 | R2 | R3 | R4 |
|---|---:|---:|---:|---:|
| **R1** | **1,000000** | **1,000000** | 0,737201 | 0,737201 |
| **R2** | **1,000000** | **1,000000** | 0,737201 | 0,737201 |
| **R3** | 0,737201 | 0,737201 | **1,000000** | **0,482643** |
| **R4** | 0,737201 | 0,737201 | 0,482643 | **1,000000** |

Có 4 runs → **6 cặp khác nhau**, không đếm 4 đường chéo hoặc đếm trùng A–B và B–A.

Các giá trị ngoài đường chéo:

\[
(1,\;0,737201,\;0,737201,\;0,737201,\;0,737201,\;0,482643).
\]

- **Min pairwise ARI ≈0,482643** (R3–R4).
- **Max pairwise ARI =1,000000** (R1–R2).
- **Mean of 6 pairwise ARIs ≈0,738575**.

Không gọi **0,738575** là “74% khách được phân cụm chính xác”: ARI là index điều chỉnh theo cặp, **không phải accuracy hay tỷ lệ phần trăm**. Những con số này chỉ mô tả **bốn phân hoạch do người viết dựng**, không là performance một mô hình trên khách thật.

### 7.1. Mean ARI có thể che một run bất thường

Nếu chỉ báo mean 0,739, người quản lý có thể nghĩ tất cả runs đều giống nhau ở mức khá cao; nhưng R3–R4 chỉ **0,483**. Nên báo ít nhất mean, median, min, phân vị nếu đủ seeds, ma trận hoặc heatmap và cỡ cụm. Với 4 runs, không nên diễn giải histogram hay phương sai như ước lượng population uncertainty đáng tin.

### 7.2. Chọn một reference run không biến nó thành ground truth

Có thể chọn **run có inertia tốt nhất** làm reference để nhìn “những ai thay đổi membership”. Nhưng reference là **lời giải tối ưu objective hơn** theo dữ liệu/k cố định, không tự là phân nhóm đúng. Nếu reference cũng là một cực tiểu cục bộ không có ý nghĩa, ARI cao so reference chỉ đo mức lặp lại lời giải đó.

## 8. Consensus: hai đối tượng có được gán cùng cụm không?

Cho \(M\) phân hoạch trên **cùng n đối tượng**, định nghĩa:

\[
C_{ij}
=\frac1M\sum_{r=1}^{M}
\mathbf1\{z_i^{(r)}=z_j^{(r)}\}.
\]

Với \(M=4\), giá trị thuộc \(\{0,\;0,25,\;0,50,\;0,75,\;1\}\).

- \(C_{ii}=1\), vì một đối tượng luôn cùng cụm với chính nó.
- \(C_{ij}=C_{ji}\), ma trận đối xứng.
- \(C_{ij}=1\): cặp đối tượng luôn đồng cụm trong 4 phân hoạch.
- \(C_{ij}=0\): không đồng cụm ở bất kỳ run nào.
- \(C_{ij}=0,75\): đồng cụm **3/4 runs**.
- **Không phải xác suất posterior** người dùng “thật sự” cùng một phân khúc; đây là **tần suất thực nghiệm trên các seeds đã chọn**.

### 8.1. Một vài cặp kiểm tay

| Cặp ID | Số lần cùng cụm trong 4 runs | Consensus |
|---|---:|---:|
| P01–P02 | 4 | **1,00** |
| P01–P04 | 3 | **0,75** |
| P04–P05 | 1 | **0,25** |
| P06–P07 | 4 | **1,00** |
| P07–P08 | 3 | **0,75** |
| P08–P09 | 1 | **0,25** |
| P11–P12 | 4 | **1,00** |

Các giá trị **0,25 và 0,75** giúp xác định **đối tượng/cặp ở ranh giới** nên được xem xét kỹ. Nhưng nếu nội dung chứa dữ liệu thật của người dùng, ma trận đồng cụm kích thước \(n\times n\) phải được **bảo vệ theo chính sách truy cập và quyền riêng tư**, không phát tán dưới dạng bảng pairwise danh tính.

## 9. ARI, AMI, silhouette và inertia không làm cùng việc

| Metric | Cần X features? | Cần hai label vectors? | Ý nghĩa | Cảnh báo |
|---|---|---|---|---|
| **Inertia** | Có | Không | Within-cluster squared Euclidean distances | Nhỏ hơn thường tốt hơn khi X/K cố định, không đo stability |
| **Silhouette** | Có | Một partition | So khoảng cách trong cụm với cụm gần nhất | Chỉ xác định khi \(2\le K_{\rm effective}\le n-1\), nhạy geometry |
| **ARI** | Không | Có | Thỏa thuận hai phân hoạch, chỉnh chance | Không đo business validity |
| **AMI** | Không | Có | Mutual information của hai partitions, chỉnh chance | Dùng cùng IDs, vẫn không đo geometry |
| **Raw accuracy nhãn** | Không | Có | Tỷ lệ label ID bằng nhau | **Sai** khi đổi số nhãn; chỉ sau alignment cho mục đích đọc |
| **Co-assignment** | Không | Nhiều partitions | Fraction runs hai đối tượng cùng cụm | \(O(n^2M)\), nhạy tập seeds |
| **Cluster profile** | Có | Partition và dữ liệu business | Mô tả mức/nhóm theo feature | Có thể phản ánh leakage/confounding |

**Inertia** có xu hướng giảm khi tăng K và có thể bằng 0 nếu K tiến tới n (với các điểm khác nhau). Vì vậy không chọn K chỉ vì inertia nhỏ; và không lấy **K=1** làm “mô hình ổn định hoàn hảo” vì không tạo phân khúc có ích. ARI theo khởi tạo cũng có thể cao khi tất cả runs hội tụ tới một phân hoạch không có tính tách biệt thực tế.

### 9.1. Silhouette tóm tắt điều gì?

Với một điểm \(i\), gọi \(a_i\) là **khoảng cách trung bình tới các điểm khác cùng cụm**, \(b_i\) là **khoảng cách trung bình nhỏ nhất tới một cụm khác**:

\[
s_i=\frac{b_i-a_i}{\max(a_i,b_i)}.
\]

Silhouette bình quân là trung bình \(s_i\) theo các điểm được xét, nằm trong khoảng **−1 đến +1** khi xác định.

- Giá trị cao thường nghĩa điểm gần cụm mình và xa các cụm khác.
- Gần 0 có thể là chồng lấn/ranh giới.
- Âm có thể gợi gán nhãn kém.
- Với cluster singleton, định nghĩa/thư viện có quy ước riêng; xem count cụm trước diễn giải.
- Không gọi silhouette là p-value, probability hoặc “accuracy”.

### 9.2. Vì sao cần cả metric hình học và ổn định?

Hai runs có thể đạt inertia gần nhau nhưng phân hoạch khác, nhất là khi dữ liệu đối xứng hoặc nhiều cách chia cục bộ có objective tương đương. Ngược lại, các runs ARI rất cao nhưng silhouette thấp, vì mọi lần đều gán cùng một partition trên dữ liệu không tách cụm rõ. Do đó **ổn định không thay thế chất lượng, chất lượng nội tại cũng không thay thế ổn định**.

## 10. Đơn vị quan sát và feature preprocessing phải khóa trước so sánh

Từ một bảng events có nhiều dòng/user, cần tổng hợp về **một hàng trên user_id**, định nghĩa cửa sổ thời gian cho features, tỷ lệ missing và cách chọn users. Ví dụ các score giả lập trong notebook là **hai biến liên tục trên cùng 240 người**, không phải event counts từ một warehouse thực.

**Không được so ARI bằng hai label arrays nếu rows đã bị sort/filter khác nhau.** Dù cùng 240 phần tử, nếu run1 lấy thứ tự user_id tăng còn run2 lấy theo số booking giảm thì `adjusted_rand_score(run1,run2)` sẽ tính trên **cặp người sai**, trả một số có vẻ hợp lệ.

### 10.1. Chuẩn hóa features

K-means tối ưu khoảng cách Euclidean; một feature đo bằng **VND** với scale hàng triệu có thể lấn át feature đo bằng số lần dùng. Standardization:

\[
z_{ij}=\frac{x_{ij}-\mu_j}{\sigma_j}
\]

đưa feature \(j\) về trung bình 0 và variance xấp xỉ 1 trên **tập fit scaler**, nếu \(\sigma_j>0\).

Nhưng chuẩn hóa **không chứng minh** hai features có mức quan trọng business bằng nhau. Nếu một feature chủ động được ưu tiên, cần thiết kế trọng số/tính hữu ích có căn cứ; không chọn weights sau khi nhìn partition “đẹp”.

### 10.2. Xử lý missing, outliers và leakage

- Không tự `fillna(0)` khi thiếu dữ liệu không đồng nghĩa zero.
- Nếu users có nhiều events, tổng hợp features trong một **cửa sổ quá khứ đã khóa**, tránh dùng dữ liệu sau thời điểm muốn phân khúc.
- Kiểm extreme points và transform phù hợp; K-means rất nhạy outliers do bình phương khoảng cách.
- Kiểm feature duplication/correlation; hai features gần trùng có thể vô tình tăng gấp đôi trọng số một tín hiệu.
- Không đưa **cluster label** từ run trước hoặc một outcome dùng để đánh giá vào features rồi kết luận phân khúc có ý nghĩa.
- Nếu triển khai model cho users tương lai, **fit scaler trên training**, transform holdout/users mới bằng scaler đã lưu. Không fit lại scaler trên holdout rồi so như cùng hệ tọa độ.
- Nếu dùng feature liên quan thuộc tính nhạy cảm hoặc proxy, cần đánh giá quyền riêng tư, fairness và hạn chế sử dụng theo chính sách áp dụng.

## 11. Mô hình đánh giá nhiều khởi tạo: đừng trộn các nguồn biến động

Phân biệt ít nhất bốn thí nghiệm:

| Thí nghiệm | Điều thay đổi | Điều giữ nguyên | Câu hỏi |
|---|---|---|---|
| **Multi-start** | Seed/centroid init | Cùng X, preprocessing, K, algorithm | Local solutions có ổn định không? |
| **Sample perturbation** | Các users/rows được lấy lại/thay đổi | Quy tắc feature/K/model | Phân khúc có ổn định với biến động mẫu không? |
| **Time stability** | Snapshot/kỳ quan sát | Metric contract và phương pháp so | Nhóm có ổn định qua thời gian không? |
| **Model sensitivity** | K, distance, scaling, feature set, thuật toán | Câu hỏi, tập users nếu có thể | Kết luận có nhạy với lựa chọn phân tích không? |

**Đừng gọi một báo cáo 20 seeds trên một bảng 240 rows là “bootstrap stability” hay “temporal stability”.** Nó chỉ là **initialization stability** trên một tập điểm và một pipeline cố định.

### 11.1. Vì sao resampling phức tạp hơn khi tính ARI?

Nếu bootstrap 240 rows **có lặp**, sample A/B có thể chứa các user IDs khác nhau và một user có thể lặp nhiều lần. ARI cần **cùng tập đối tượng ở cùng vị trí**, nên không được truyền hai labels length 240 rồi giả định row i là cùng user.

Lựa chọn hợp lệ tùy mục tiêu:

1. Fit mỗi bootstrap sample rồi **predict labels trên cùng một tập reference users cố định**, tính ARI trên reference (cần bảo đảm feature transformation/refit được áp dụng nhất quán).
2. So trên **giao tập IDs duy nhất** với điều kiện cỡ giao đủ lớn, cẩn trọng selection bias.
3. Dùng **out-of-bag evaluation**, mapping/cluster match có định nghĩa rõ.
4. Với resampling có thay đổi scaler, ghi rõ stability đang đo **toàn pipeline** chứ không chỉ initialization.

Trong notebook chính, **không bootstrap** để tránh lẫn hai câu hỏi. Nếu cần bootstrap, phải thiết kế và báo như một **thí nghiệm riêng**, không cộng kết quả trực tiếp vào ma trận 20-seed multi-start.

## 12. Python: tạo mini-case 12 điểm và kiểm nhãn

Các đoạn từ mục 12–15 chỉ dùng **nhãn giả định**, không cần features và **không fit K-means**. Mục tiêu là xác nhận toán học trước khi thử thuật toán stochastic.

~~~python
import numpy as np
import pandas as pd

from sklearn.metrics import (
    adjusted_rand_score,
    adjusted_mutual_info_score,
)
from sklearn.metrics.cluster import contingency_matrix
from scipy.optimize import linear_sum_assignment

point_ids = [f"P{i:02d}" for i in range(1, 13)]

R1 = np.array([
    0, 0, 0, 0, 1, 1, 1, 1, 2, 2, 2, 2
])

R2 = np.array([
    2, 2, 2, 2, 0, 0, 0, 0, 1, 1, 1, 1
])

R3 = np.array([
    0, 0, 0, 1, 1, 1, 1, 1, 2, 2, 2, 2
])

R4 = np.array([
    0, 0, 0, 0, 1, 1, 1, 2, 2, 2, 2, 2
])

partitions = {
    "R1": R1,
    "R2": R2,
    "R3": R3,
    "R4": R4,
}

manual_labels = pd.DataFrame(
    partitions,
    index=point_ids,
)
manual_labels.index.name = "point_id"

assert manual_labels.shape == (12, 4)
assert manual_labels.index.is_unique
assert manual_labels.notna().all().all()

for name in partitions:
    values = manual_labels[name].to_numpy()
    assert values.shape == (12,)
    assert len(np.unique(values)) == 3

print(manual_labels.to_string())
~~~

**Tại sao cần `point_ids`?** Hai vectors chỉ cùng ý nghĩa nếu phần tử i của mọi run ứng với **cùng đối tượng**. Nếu một DataFrame được sort theo feature, phải align lại theo ID trước khi tính ARI.

### 12.1. Kiểm ARI/AMI không phụ thuộc nhãn

~~~python
ari_12 = adjusted_rand_score(R1, R2)
ari_13 = adjusted_rand_score(R1, R3)
ari_14 = adjusted_rand_score(R1, R4)
ari_34 = adjusted_rand_score(R3, R4)

assert np.isclose(ari_12, 1.0)
assert np.isclose(
    ari_13, 0.7372013651877133,
    atol=1e-12,
)
assert np.isclose(
    ari_14, 0.7372013651877133,
    atol=1e-12,
)
assert np.isclose(
    ari_34, 0.48264277715565507,
    atol=1e-12,
)

assert np.isclose(
    adjusted_mutual_info_score(R1, R2),
    1.0,
)

# So nhãn bằng trực tiếp cho kết quả 0%
# dù ARI xác nhận cùng phân hoạch.
assert np.mean(R1 == R2) == 0.0
assert adjusted_rand_score(R1, R2) == 1.0
~~~

Các API đôi khi đặt tên tham số `labels_true` và `labels_pred`; **không cần nhãn thật** để so kết quả của hai lần khởi tạo.

## 13. Kiểm công thức ARI bằng contingency table

~~~python
table_13 = contingency_matrix(R1, R3)

assert np.array_equal(
    table_13,
    np.array([
        [3, 1, 0],
        [0, 4, 0],
        [0, 0, 4],
    ]),
)


def choose2(x):
    array = np.asarray(x, dtype=float)
    return array*(array-1)/2


n = int(table_13.sum())
a_i = table_13.sum(axis=1)
b_j = table_13.sum(axis=0)

both_same = float(choose2(table_13).sum())
row_pairs = float(choose2(a_i).sum())
col_pairs = float(choose2(b_j).sum())

all_pairs = float(choose2(n))

expected = (
    row_pairs*col_pairs/all_pairs
)

ari_manual = (
    (both_same-expected)
    / (
        (row_pairs+col_pairs)/2
        - expected
    )
)

assert n == 12
assert both_same == 15
assert row_pairs == 18
assert col_pairs == 19
assert all_pairs == 66

assert np.isclose(
    expected, 5.181818181818182
)

assert np.isclose(
    ari_manual, ari_13,
    atol=1e-12,
)
~~~

Công thức này **chỉ minh họa trường hợp mẫu số khác 0**. Với partitions suy biến, mẫu số có thể bằng 0; hãy dùng metric triển khai đã kiểm của thư viện, không chia 0 tùy tiện.

## 14. Ma trận ARI và consensus của bốn phân hoạch

~~~python
from itertools import combinations

names = list(partitions.keys())

ari_matrix = pd.DataFrame(
    np.eye(len(names), dtype=float),
    index=names,
    columns=names,
)

ami_matrix = ari_matrix.copy()
pair_rows = []

for left, right in combinations(names, 2):
    ari = adjusted_rand_score(
        partitions[left],
        partitions[right],
    )
    ami = adjusted_mutual_info_score(
        partitions[left],
        partitions[right],
    )

    ari_matrix.loc[left, right] = ari
    ari_matrix.loc[right, left] = ari

    ami_matrix.loc[left, right] = ami
    ami_matrix.loc[right, left] = ami

    pair_rows.append({
        "left": left,
        "right": right,
        "ARI": ari,
        "AMI": ami,
    })

manual_pairs = pd.DataFrame(pair_rows)

assert len(manual_pairs) == 6
assert np.allclose(
    ari_matrix.to_numpy(),
    ari_matrix.to_numpy().T,
)

assert np.isclose(
    manual_pairs["ARI"].mean(),
    0.7385747063177512,
    atol=1e-12,
)
assert np.isclose(
    manual_pairs["ARI"].min(),
    0.48264277715565507,
    atol=1e-12,
)

print(ari_matrix.round(6).to_string())
print(manual_pairs.round(6).to_string(index=False))
~~~

**Không lấy mean cả ma trận 4×4**: bốn đường chéo bằng 1, các cặp ngoài đường chéo bị đếm hai lần. Chỉ lấy **sáu cặp không có thứ tự**.

### 14.1. Consensus theo từng cặp đối tượng

~~~python
label_stack = np.stack(
    [partitions[name] for name in names],
    axis=0,
)

assert label_stack.shape == (4, 12)

consensus_12 = (
    label_stack[:, :, None]
    == label_stack[:, None, :]
).mean(axis=0)

assert consensus_12.shape == (12, 12)
assert np.allclose(
    consensus_12, consensus_12.T,
)
assert np.allclose(
    np.diag(consensus_12), 1.0,
)

id_pos = {
    key: i for i, key in enumerate(point_ids)
}


def pair_consensus(left, right):
    return float(
        consensus_12[
            id_pos[left],
            id_pos[right],
        ]
    )


assert pair_consensus("P01", "P02") == 1.0
assert pair_consensus("P01", "P04") == 0.75
assert pair_consensus("P04", "P05") == 0.25
assert pair_consensus("P07", "P08") == 0.75
assert pair_consensus("P08", "P09") == 0.25
assert pair_consensus("P11", "P12") == 1.0
~~~

Ma trận này là **tần suất đồng cụm trong bốn phân hoạch đã cho**, không phải posterior probability hay “độ chính xác 75%”.

### 14.2. Hai heatmaps

~~~python
import matplotlib.pyplot as plt

fig, ax = plt.subplots(figsize=(6, 5))

im = ax.imshow(
    ari_matrix.to_numpy(),
    vmin=0, vmax=1,
)

ax.set_xticks(
    range(4), names
)
ax.set_yticks(
    range(4), names
)

for i in range(4):
    for j in range(4):
        ax.text(
            j, i,
            f"{ari_matrix.iloc[i,j]:.3f}",
            ha="center", va="center",
        )

ax.set_title(
    "ARI — bốn phân hoạch giả định"
)

fig.colorbar(im, ax=ax, label="ARI")
plt.tight_layout()
plt.show()
~~~

Ở đây ARI đều dương nên color scale 0–1 chấp nhận được; nếu có giá trị ARI âm, phải **mở rộng trục màu để không che thông tin**.

~~~python
fig, ax = plt.subplots(figsize=(7, 6))

im = ax.imshow(
    consensus_12,
    vmin=0, vmax=1,
)

ax.set_xticks(
    range(12), point_ids,
    rotation=90,
)
ax.set_yticks(
    range(12), point_ids,
)

ax.set_title(
    "Consensus — bốn phân hoạch giả định"
)

fig.colorbar(
    im, ax=ax,
    label="Fraction of runs co-assigned",
)
plt.tight_layout()
plt.show()
~~~

Nếu reorder hàng/cột để tạo block nhìn rõ, luôn phải reorder **cùng ánh xạ point IDs**, không dùng thứ tự matrix mới cho tên IDs cũ.

## 15. Khi cần căn nhãn: Hungarian matching

ARI/AMI **không cần** căn nhãn. Nhưng để báo “nhóm nào tương ứng với nhóm nào” giữa hai runs có **cùng K**, có thể tối đa hóa overlap 1–1 bằng `scipy.optimize.linear_sum_assignment`.

~~~python
def align_labels_by_overlap(reference, other):
    reference = np.asarray(reference)
    other = np.asarray(other)

    if reference.shape != other.shape:
        raise ValueError(
            "Both vectors need same ordered IDs"
        )

    ref_codes = np.unique(reference)
    other_codes = np.unique(other)

    if len(ref_codes) != len(other_codes):
        raise ValueError(
            "Only equal-K 1-to-1 matching"
        )

    tab = contingency_matrix(
        reference, other,
    )

    row_ind, col_ind = (
        linear_sum_assignment(-tab)
    )

    mapping = {
        other_codes[col]: ref_codes[row]
        for row, col in zip(
            row_ind, col_ind
        )
    }

    aligned = np.array([
        mapping[value] for value in other
    ])

    return aligned, mapping, tab


aligned_R2, mapping_R2, _ = (
    align_labels_by_overlap(R1, R2)
)

assert np.array_equal(
    aligned_R2, R1
)

aligned_R3, mapping_R3, _ = (
    align_labels_by_overlap(R1, R3)
)

assert np.count_nonzero(
    aligned_R3 != R1
) == 1

assert adjusted_rand_score(
    R1, aligned_R2
) == adjusted_rand_score(R1, R2)
~~~

**Hungarian matching giải bài toán alignment theo overlap đã chọn**, không tìm “tên cụm thật”. Với K khác nhau hoặc split/merge, một cụm có thể khớp nhiều cụm khác; matching 1–1 không diễn đạt đủ. Nếu contingency có nhiều cách match cùng điểm, mapping cũng có thể không duy nhất. Profile/business meaning còn phải xem **sizes, centers, dispersion và context**, không chỉ tên nhãn sau matching.

## 16. Notebook chính: tạo 240 quan sát 2D hư cấu

Phần này **độc lập với mini-case 12 điểm**. Chúng ta tạo dữ liệu từ **ba trung tâm đã định sẵn**, nhưng thử \(K=4\) để quan sát một thuật toán có thể phân chia thêm nhóm ra sao. **K=4 là lựa chọn thực hành**, không được coi là số cụm thật.

### 16.1. Dựng features và khóa user ID

~~~python
from sklearn.datasets import make_blobs
from sklearn.preprocessing import StandardScaler

X_raw, source_codes = make_blobs(
    n_samples=[80, 80, 80],
    centers=[
        [-2.0, -1.0],
        [0.0, 2.4],
        [2.1, -0.9],
    ],
    cluster_std=[1.2, 1.25, 1.2],
    shuffle=True,
    random_state=2026,
)

feature_names = [
    "usage_score",
    "support_need_score",
]

user_table = pd.DataFrame(
    X_raw, columns=feature_names,
)

user_table.insert(
    0, "user_id",
    [f"S{i:03d}" for i in range(240)],
)

assert user_table.shape == (240, 3)
assert user_table["user_id"].is_unique
assert user_table[feature_names].notna().all().all()
assert np.isfinite(X_raw).all()
assert len(source_codes) == 240
~~~

Hai features là **điểm số giả định có thể âm**, không phải giá trị thực của sản phẩm. `source_codes` được trả về từ bộ sinh dữ liệu và **không được dùng làm đầu vào K-means hoặc nhãn ground truth trong phép đánh giá nhiều runs**.

### 16.2. Chuẩn hóa cùng một lần trước các starts

~~~python
scaler = StandardScaler()

X = scaler.fit_transform(
    user_table[feature_names]
    .to_numpy(dtype=float)
)

unit_ids = user_table[
    "user_id"
].to_numpy()

assert X.shape == (240, 2)
assert len(np.unique(unit_ids)) == 240
assert np.isfinite(X).all()

assert np.allclose(
    X.mean(axis=0),
    np.zeros(2),
    atol=1e-12,
)

assert np.allclose(
    X.std(axis=0, ddof=0),
    np.ones(2),
    atol=1e-12,
)
~~~

Fit scaler toàn bộ 240 rows ở đây **chỉ để phân tích exploratory trên cùng snapshot**. Khi cần đánh giá mô hình cho người mới, phải chia train/test trước, fit scaler trên train và transform test bằng scaler **đã fit**, không tái chuẩn hóa theo test.

### 16.3. Vẽ hình dạng dữ liệu không dùng nhãn nguồn

~~~python
fig, ax = plt.subplots(figsize=(8, 5))

ax.scatter(
    X[:, 0], X[:, 1],
    alpha=.7, s=20,
)

ax.set_xlabel(
    "usage_score — standardized"
)
ax.set_ylabel(
    "support_need_score — standardized"
)

ax.set_title(
    "240 đối tượng giả định trước phân cụm"
)
ax.grid(alpha=.2)

plt.tight_layout()
plt.show()
~~~

Việc một biểu đồ “trông có ba đám mây” **không đủ** chọn số cụm kinh doanh. K-means giả định geometry Euclidean và ưu tiên các nhóm gần hình cầu; phải kiểm nhiều K, metric và ý nghĩa phân khúc.

## 17. Chạy 20 random starts, mỗi start một fit

### 17.1. Giữ nguyên thuật toán, K, features và tối ưu

~~~python
from sklearn.cluster import KMeans
from sklearn.metrics import silhouette_score

K = 4
SEEDS = list(range(101, 121))

MAX_ITER = 300
TOL = 1e-4

models_by_seed = {}
labels_by_seed = {}
run_records = []

for seed in SEEDS:
    model = KMeans(
        n_clusters=K,
        init="random",
        n_init=1,
        random_state=seed,
        max_iter=MAX_ITER,
        tol=TOL,
        algorithm="lloyd",
    )

    labels = model.fit_predict(X)

    unique, counts = np.unique(
        labels, return_counts=True
    )

    if 2 <= len(unique) < len(X):
        silhouette = silhouette_score(
            X, labels,
            metric="euclidean",
        )
    else:
        silhouette = np.nan

    models_by_seed[seed] = model
    labels_by_seed[seed] = labels.copy()

    run_records.append({
        "seed": int(seed),
        "inertia": float(model.inertia_),
        "silhouette": float(silhouette),
        "n_iter": int(model.n_iter_),
        "effective_k": int(len(unique)),
        "min_size": int(counts.min()),
        "max_size": int(counts.max()),
        "hit_iter_cap": bool(
            model.n_iter_ >= MAX_ITER
        ),
    })

runs = pd.DataFrame(run_records)

assert len(SEEDS) == 20
assert len(set(SEEDS)) == 20
assert runs.shape[0] == 20
assert runs["seed"].is_unique

assert np.isfinite(
    runs["inertia"].to_numpy()
).all()

assert runs["inertia"].ge(0).all()

for seed in SEEDS:
    assert labels_by_seed[seed].shape == (240,)

print(
    runs.sort_values(
        ["inertia", "seed"]
    ).round(4).to_string(index=False)
)
~~~

**Không tự điền kết quả inertia/silhouette nếu chưa thực thi mã.** Một `n_iter_==MAX_ITER` là dấu hiệu cần kiểm warning/convergence, nhưng không tự chứng minh fit thất bại: thuật toán có thể dừng ở đúng vòng cuối.

**Vì sao `n_init=1`?** Mỗi `fit_predict` đại diện **một lần khởi tạo**. Nếu đặt `n_init=20` cho mỗi seed, mỗi fit sẽ tự so nhiều starts rồi chọn một nghiệm tốt theo inertia, làm mất khả năng quan sát từng start riêng.

### 17.2. Tái lập một seed

~~~python
check_seed = SEEDS[0]

repeat = KMeans(
    n_clusters=K,
    init="random",
    n_init=1,
    random_state=check_seed,
    max_iter=MAX_ITER,
    tol=TOL,
    algorithm="lloyd",
).fit(X)

assert np.array_equal(
    repeat.labels_,
    labels_by_seed[check_seed],
)

assert np.isclose(
    repeat.inertia_,
    models_by_seed[check_seed].inertia_,
)
~~~

Trong cùng môi trường và đầu vào, seed cố định thường tái lập. Để người khác tái tạo ngoài máy hiện tại, phải lưu **version, scaler, thứ tự features/rows, dữ liệu, seeds và tham số**, không chỉ `random_state`.

## 18. QA chất lượng từng run

### 18.1. Đảm bảo không mất hay đếm đôi users

~~~python
for seed in SEEDS:
    labels = labels_by_seed[seed]

    assert len(labels) == len(unit_ids)
    assert np.isfinite(labels).all()

    unique, counts = np.unique(
        labels, return_counts=True
    )

    assert int(counts.sum()) == 240
    assert counts.min() >= 1
    assert len(unique) <= K

    if len(unique) != K:
        print(
            "Effective K differs from requested K",
            seed, len(unique),
        )
~~~

Nếu dữ liệu có quá nhiều duplicate points hoặc cấu hình bất thường, algorithm có thể trả số clusters hữu hiệu ít hơn K. Không ép thêm nhãn cho đủ K rồi báo fit thành công.

### 18.2. Kích thước mỗi cụm

~~~python
size_rows = []

for seed in SEEDS:
    unique, counts = np.unique(
        labels_by_seed[seed],
        return_counts=True,
    )

    for label, count in zip(unique, counts):
        size_rows.append({
            "seed": int(seed),
            "cluster_label": int(label),
            "n_users": int(count),
        })

cluster_sizes = pd.DataFrame(size_rows)

assert cluster_sizes.groupby(
    "seed"
)["n_users"].sum().eq(240).all()

print(
    cluster_sizes.sort_values(
        ["seed", "cluster_label"]
    ).to_string(index=False)
)
~~~

Nhóm mang nhãn 0 giữa các runs **không nhất thiết tương ứng**. Để so cluster sizes theo đối tượng cùng loại cần align labels hoặc so histogram không nhãn với caveat.

## 19. Chọn best inertia để mô tả, không gọi là ground truth

~~~python
best_run = runs.sort_values(
    ["inertia", "seed"]
).iloc[0]

best_seed = int(best_run["seed"])
reference_labels = labels_by_seed[best_seed]

print("Lowest-inertia seed:", best_seed)

print(
    runs[[
        "inertia",
        "silhouette",
        "min_size",
        "max_size",
        "n_iter",
    ]].agg([
        "min", "median", "mean", "max"
    ]).round(4)
)
~~~

“Best inertia” chỉ là lời giải có **WCSS nhỏ nhất trong tập starts đã thử** trên X/K hiện tại. Inertia không so ngang giữa datasets đã scale khác nhau; tăng K thường làm inertia giảm nên không chọn K thuần từ inertia.

~~~python
fig, ax = plt.subplots(figsize=(10, 4.6))

ax.scatter(
    runs["seed"],
    runs["inertia"],
)

ax.set_xlabel(
    "Mã random seed — không phải thời gian"
)

ax.set_ylabel(
    "Inertia trên feature space đã chuẩn hóa"
)
ax.set_title("20 lần khởi tạo K-means")

ax.grid(alpha=.25)

plt.tight_layout()
plt.show()
~~~

Nếu runs có inertia rất gần mà labels khác, có thể có **nhiều phân hoạch gần như tối ưu objective**. Đây là tín hiệu cần xem membership và business profiles, không chỉ lấy sai khác inertia ở chữ số thập phân cuối.

## 20. Pairwise ARI/AMI giữa 20 runs

~~~python
from itertools import combinations

pair_rows = []

for left_seed, right_seed in combinations(
    SEEDS, 2
):
    left = labels_by_seed[left_seed]
    right = labels_by_seed[right_seed]

    pair_rows.append({
        "left_seed": left_seed,
        "right_seed": right_seed,
        "ARI": adjusted_rand_score(
            left, right
        ),
        "AMI": adjusted_mutual_info_score(
            left, right
        ),
    })

pair_scores = pd.DataFrame(pair_rows)

assert len(pair_scores) == (
    len(SEEDS)*(len(SEEDS)-1)//2
)

assert len(pair_scores) == 190

assert np.isfinite(
    pair_scores[["ARI", "AMI"]]
    .to_numpy(dtype=float)
).all()

print(
    pair_scores[[
        "ARI", "AMI"
    ]].agg([
        "min", "median", "mean", "max", "std"
    ]).round(4)
)
~~~

Có \(20\times19/2=\boxed{190}\) cặp, nhưng **190 ARI không phải 190 mẫu thống kê độc lập**: mỗi run xuất hiện trong 19 cặp. **Không thực hiện t-test trên 190 values để suy ra “độ ổn định có ý nghĩa thống kê”** như thể chúng là mẫu users lấy độc lập.

### 20.1. Vẽ heatmap pairwise ARI

~~~python
ari_20 = pd.DataFrame(
    np.eye(len(SEEDS), dtype=float),
    index=SEEDS,
    columns=SEEDS,
)

for row in pair_scores.itertuples():
    ari_20.loc[
        row.left_seed, row.right_seed
    ] = row.ARI

    ari_20.loc[
        row.right_seed, row.left_seed
    ] = row.ARI

assert np.allclose(
    ari_20.to_numpy(),
    ari_20.to_numpy().T,
)
assert np.allclose(
    np.diag(ari_20),
    1.0,
)

fig, ax = plt.subplots(figsize=(9, 7.5))

im = ax.imshow(
    ari_20.to_numpy(),
    vmin=float(pair_scores["ARI"].min()),
    vmax=1.0,
)

ax.set_xticks(
    range(20), SEEDS,
    rotation=90,
)
ax.set_yticks(
    range(20), SEEDS,
)

ax.set_title(
    "ARI giữa 20 khởi tạo trên cùng 240 users"
)

fig.colorbar(im, ax=ax, label="ARI")

plt.tight_layout()
plt.show()
~~~

Nếu matrix có **hai hoặc nhiều blocks** ARI nội bộ cao nhưng ARI giữa blocks thấp, có thể xuất hiện các **họ nghiệm cục bộ** khác nhau; cần so inertia, silhouette, profiles và thành viên ranh giới giữa các họ.

### 20.2. ARI so với run có inertia nhỏ nhất

~~~python
ref_scores = pd.DataFrame({
    "seed": SEEDS,
    "ARI_to_reference": [
        adjusted_rand_score(
            reference_labels,
            labels_by_seed[seed],
        )
        for seed in SEEDS
    ],
})

combined_report = runs.merge(
    ref_scores,
    on="seed",
    validate="one_to_one",
)

assert combined_report.shape[0] == 20

print(
    combined_report.sort_values(
        ["inertia", "seed"]
    ).round(4).to_string(index=False)
)
~~~

Reference có ARI=1 với chính nó là **tính chất định nghĩa**, không là xác thực từ một “nhãn chuẩn”. Nếu hai nghiệm có inertia gần nhau mà ARI thấp, phải báo **mơ hồ phân hoạch**, không che bằng một run tốt nhất.

## 21. Consensus 20 lần khởi tạo

~~~python
labels_stack = np.stack(
    [labels_by_seed[s] for s in SEEDS],
    axis=0,
)

assert labels_stack.shape == (20, 240)

consensus_240 = (
    labels_stack[:, :, None]
    == labels_stack[:, None, :]
).mean(axis=0)

assert consensus_240.shape == (240, 240)
assert np.allclose(
    consensus_240, consensus_240.T
)
assert np.allclose(
    np.diag(consensus_240), 1.0
)
assert np.all(
    (consensus_240 >= 0)
    & (consensus_240 <= 1)
)
~~~

Ma trận là **240×240 = 57.600 ô**, với 20 runs. Nó tăng **bậc hai theo n**, nên không nên tạo thẳng với hàng triệu users mà chưa tính memory/compute/privacy. Với 240 users học tập, có thể vẽ 40 hàng đầu:

~~~python
fig, ax = plt.subplots(figsize=(7, 6))

im = ax.imshow(
    consensus_240[:40, :40],
    vmin=0, vmax=1,
)

ax.set_title(
    "Consensus 40 đối tượng đầu, chưa reorder"
)
ax.set_xlabel("Vị trí user")
ax.set_ylabel("Vị trí user")

fig.colorbar(
    im, ax=ax,
    label="Fraction co-assigned",
)

plt.tight_layout()
plt.show()
~~~

Thứ tự đầu vào được shuffle khi sinh dữ liệu nên heatmap **không nhất thiết tự xuất hiện các block**. Nếu sort theo reference cluster để dễ xem, phải báo đó là **thủ thuật trình bày**, đồng thời reorder hàng/cột/IDs cùng nhau.

### 21.1. Tìm đối tượng có co-assignment yếu với reference peers

~~~python
n = len(reference_labels)

within_ref_consensus = np.full(
    n, np.nan, dtype=float,
)

for i in range(n):
    peers = np.flatnonzero(
        (reference_labels == reference_labels[i])
        & (np.arange(n) != i)
    )

    if peers.size > 0:
        within_ref_consensus[i] = float(
            consensus_240[i, peers].mean()
        )

boundary_table = pd.DataFrame({
    "user_id": unit_ids,
    "reference_cluster": reference_labels,
    "mean_coassignment_with_ref_peers": (
        within_ref_consensus
    ),
})

print(
    boundary_table.nsmallest(
        12,
        "mean_coassignment_with_ref_peers",
    ).to_string(index=False)
)
~~~

Đây là **diagnostic phụ thuộc reference và số peers**, không phải “xác suất cụm sai” cho người dùng. Đừng suy từ metric này để đối xử khác biệt với một cá nhân; dùng như **tín hiệu phải review mô hình**, với kiểm tra quyền riêng tư và công bằng.

## 22. Mô tả profile cụm và khả năng diễn giải

~~~python
reference_table = user_table.copy()
reference_table["cluster_label"] = (
    reference_labels
)

profile = (
    reference_table.groupby("cluster_label")
    .agg(
        n_users=("user_id", "nunique"),
        mean_usage=("usage_score", "mean"),
        median_usage=("usage_score", "median"),
        mean_support_need=(
            "support_need_score", "mean"
        ),
        sd_support_need=(
            "support_need_score", "std"
        ),
    )
)

assert int(profile["n_users"].sum()) == 240

print(profile.round(3).to_string())
~~~

Đây chỉ là **hai score mô phỏng**, không là nhu cầu hỗ trợ hay mức mua thật. Không đặt tên cụm “VIP”, “gian lận”, “ít giá trị” từ một centroid; muốn đặt tên business cần nguồn, giải thích context và review tác động tới người dùng.

## 23. `n_init=20` không giống 20 fits riêng

~~~python
single_multi_init_fit = KMeans(
    n_clusters=K,
    init="random",
    n_init=20,
    random_state=101,
    max_iter=MAX_ITER,
    tol=TOL,
    algorithm="lloyd",
).fit(X)

print(
    "One fit with 20 internal restarts:",
    single_multi_init_fit.inertia_,
)

print(
    "Best inertia of 20 distinct seed fits:",
    runs["inertia"].min(),
)

print(
    "ARI between these two outputs:",
    adjusted_rand_score(
        single_multi_init_fit.labels_,
        reference_labels,
    ),
)
~~~

Không assert hai inertia bằng nhau: **20 internal random starts** của cùng `random_state=101` không nhất thiết là 20 starts từ `random_state=101,...,120`. Với production, n_init lớn có thể giúp chọn nghiệm tốt; để học stability vẫn cần **lưu outputs riêng**.

## 24. So random init và k-means++ trên cùng X/K

~~~python
init_rows = []

for init_method in [
    "random", "k-means++",
]:
    for seed in SEEDS:
        fitted = KMeans(
            n_clusters=K,
            init=init_method,
            n_init=1,
            random_state=seed,
            max_iter=MAX_ITER,
            tol=TOL,
            algorithm="lloyd",
        ).fit(X)

        init_rows.append({
            "init": init_method,
            "seed": seed,
            "inertia": fitted.inertia_,
        })

init_comparison = pd.DataFrame(init_rows)

assert len(init_comparison) == 40

print(
    init_comparison.groupby("init")[
        "inertia"
    ].agg(
        ["min", "median", "mean", "max"]
    ).round(3)
)
~~~

So sánh này mô tả **phân bố objective trên cùng dữ liệu**. Cùng mã seed không có nghĩa hai init methods bắt đầu cùng centroids. Không suy phương pháp nào “tốt nhất thế giới” từ một dataset giả; cần so ở nhiều datasets và kiểm chi phí chạy.

## 25. Thay K là thay bài toán, không còn chỉ là thay seed

~~~python
k_rows = []

for k_value in [3, 4, 5]:
    per_k_labels = []

    for seed in SEEDS:
        fitted = KMeans(
            n_clusters=k_value,
            init="random",
            n_init=1,
            random_state=seed,
        ).fit(X)

        per_k_labels.append(
            fitted.labels_.copy()
        )

        k_rows.append({
            "k": k_value,
            "seed": seed,
            "inertia": fitted.inertia_,
            "silhouette": silhouette_score(
                X, fitted.labels_
            ),
        })

    per_k_ari = [
        adjusted_rand_score(left, right)
        for left, right in combinations(
            per_k_labels, 2
        )
    ]

    print(
        "K", k_value,
        "mean multi-start ARI:",
        float(np.mean(per_k_ari)),
    )

k_comparison = pd.DataFrame(k_rows)

print(
    k_comparison.groupby("k")[
        ["inertia", "silhouette"]
    ].agg(
        ["min", "median", "mean"]
    ).round(4)
)
~~~

**Không chọn K chỉ vì ARI cao nhất**; K=1 (không phân khúc) có thể hoàn toàn ổn định một cách tầm thường. Inertia thường giảm khi tăng K, silhouette thiên về dạng cụm theo metric, còn business utility cần đánh giá riêng. Khi K khác nhau, split/merge membership là chuyện tự nhiên — không gọi đó là lỗi khởi tạo.

## 26. Một thử nghiệm phụ: ổn định khi gán users chưa fit

Thực hành sau **khác** 20-start full-data ở mục 17–21. Chia 240 users thành **180 train, 60 test**, scaler chỉ fit trên train; mỗi run K-means fit cùng train nhưng dự báo nhãn trên **cùng 60 test IDs** để đo assignment stability ngoài tập fit.

~~~python
from sklearn.model_selection import train_test_split

positions = np.arange(len(user_table))

train_pos, test_pos = train_test_split(
    positions,
    test_size=0.25,
    random_state=404,
    shuffle=True,
)

raw_features = user_table[
    feature_names
].to_numpy(dtype=float)

holdout_scaler = StandardScaler()

X_train = holdout_scaler.fit_transform(
    raw_features[train_pos]
)

X_test = holdout_scaler.transform(
    raw_features[test_pos]
)

assert X_train.shape == (180, 2)
assert X_test.shape == (60, 2)

test_labels_by_seed = {}

for seed in SEEDS:
    model = KMeans(
        n_clusters=K,
        init="random",
        n_init=1,
        random_state=seed,
    ).fit(X_train)

    test_labels_by_seed[seed] = (
        model.predict(X_test)
    )

test_aris = [
    adjusted_rand_score(
        test_labels_by_seed[s1],
        test_labels_by_seed[s2],
    )
    for s1, s2 in combinations(
        SEEDS, 2
    )
]

assert len(test_aris) == 190

print(
    "Mean holdout assignment ARI:",
    float(np.mean(test_aris)),
)
~~~

Đây là **stability qua thay khởi tạo trên cùng train và same held-out test**, không phải “accuracy cho người mới” vì **không có nhãn thật**. Nó cũng không đo **temporal stability** vì chia ngẫu nhiên users, không phải split thời gian.

### 26.1. Nếu mỗi run fit trên bootstrap sample khác nhau

ARI cần **cùng IDs**. Một cách là fit model/scaler tương ứng trên mỗi bootstrap training set, sau đó `predict` trên **cùng reference/test users** bằng pipeline phù hợp; chỉ khi đó so ARI trên cùng hàng đã căn ID. Không truyền các label vectors từ hai bootstrap samples độ dài giống nhau nhưng chứa những người khác nhau.

## 27. Reproducibility, provenance và privacy

| Thông tin cần lưu | Lý do |
|---|---|
| Experiment ID, timestamp | Nhận diện lần đo |
| Population/snapshot/as-of | Ai được đưa vào |
| User ID/row order mapping | So cùng đối tượng |
| Feature list, unit, window | Biết X đang đo gì |
| Imputation, scaling, outlier rules | Tái lập feature space |
| K/metric/algorithm/init | Tái lập mục tiêu và mô hình |
| Random seed/n_init/max_iter/tol | Tái lập từng start |
| Package versions/platform | Theo dõi thay đổi triển khai |
| Inertia/silhouette/cluster sizes | Đo objective, geometry, coverage |
| ARI/AMI matrix, consensus summary | Đo ổn định |
| Reference selection | Không nhầm reference thành ground truth |
| Warnings/convergence | Kiểm fit hợp lệ |
| Business review/guardrails | Tránh ứng dụng chỉ từ kỹ thuật |

~~~python
import sklearn
import scipy
import pandas

print(
    "scikit-learn:", sklearn.__version__
)
print("SciPy:", scipy.__version__)
print("pandas:", pandas.__version__)
~~~

Một seed không đủ để tái lập nếu đã đổi data snapshot, feature order, scaler hoặc package version. Với dữ liệu thật, **ma trận đồng cụm theo từng user là dữ liệu nhạy cảm về liên hệ giữa cá nhân**, chỉ lưu/hiển thị theo quyền truy cập và chính sách bảo vệ phù hợp.

## 28. Những điều stability KHÔNG thể chứng minh

ARI/AMI cao qua 20 starts **không chứng minh**:

1. K được chọn là số nhóm “thật” hoặc tối ưu cho sản phẩm.
2. Có các phân khúc rõ rệt ngoài hình học Euclidean.
3. Nhóm được diễn giải chính xác, không có feature leakage.
4. Mẫu active users đại diện toàn quần thể.
5. Người dùng mới sẽ phân nhóm ổn định.
6. Membership qua tuần/quý sau sẽ giống nhau.
7. Mô hình không gây bất công hoặc xâm phạm riêng tư.
8. Chiến dịch nhắm tới cluster sẽ **gây** tăng chuyển đổi.
9. Cụm nhỏ cần quyết định bất lợi đối với khách hàng.
10. Một phân hoạch có inertia nhỏ là **chính sách triển khai sẵn sàng**.

Phải kết hợp **độ ổn định, độ tách hình học, đặc điểm phân khúc, tính đại diện, tác động quyết định, fairness/privacy và đánh giá theo thời gian**. Nếu triển khai hành động theo cụm, causal effect của hành động cần một thiết kế thực nghiệm/quasi-experimental riêng, không suy từ clustering output.

## 29. Cách đọc kết quả khi các metric không thống nhất

Khi chạy nhiều seeds, không nên ép một số đo thành quyết định tuyệt đối:

| Tình huống quan sát | Chẩn đoán khả dĩ | Bước tiếp theo |
|---|---|---|
| Inertia gần giống, ARI rất cao | Nhiều runs tìm cùng partition | Kiểm silhouette, profiles, k và sample validity |
| Inertia gần giống, ARI thấp | Nhiều nghiệm gần cùng objective nhưng khác membership | Xem contingency, consensus, đối tượng ranh giới |
| Inertia rất khác, ARI cũng thấp | Khởi tạo dẫn đến local minima khác nhau | Tăng n_init, thử k-means++, xem warnings |
| Inertia tốt, silhouette thấp | Objective giảm nhưng ranh giới không rõ theo khoảng cách | Xem geometry/feature scaling/K |
| ARI rất cao, một cụm cực nhỏ | Có thể cô lập outliers | Kiểm outlier và nhóm cỡ nhỏ |
| ARI cao theo starts, thấp theo sample bootstrap | Optimizer ổn định, population estimate nhạy mẫu | Thêm dữ liệu, xem resampling, uncertainty |
| ARI cao trên train, test assignment khác giữa starts | Ranh giới/centroids nhạy với khởi tạo | Kiểm holdout, feature drift, K |
| ARI cao qua tháng nhưng profiles thay đổi | Label matching có thể che drift | So feature distributions và versions |
| Silhouette cao, nhóm không hữu ích | Geometry tốt nhưng hành động không có value | Business validation/experiment |
| ARI thấp giữa K=3 và K=4 | Một partition chia nhỏ/nhập nhóm khác | Xem split–merge, không đổ lỗi optimizer |

**Không có ngưỡng “ARI trên 0,8 là đạt chuẩn cho mọi bài”**. Một báo cáo có thể đưa ngưỡng vận hành do nhóm chuyên môn phê duyệt, nhưng phải nêu use case, sample size, K và mức rủi ro của quyết định theo cụm.

### 29.1. Dựng một bảng ưu tiên điều tra

Giả định kết quả notebook khi chạy ra có hai họ nghiệm; không gán số đo cụ thể vì chưa thực thi. Có thể làm:

1. Chọn reference run có inertia thấp nhất, nhưng ghi đó là lựa chọn kỹ thuật.
2. Lấy 3–5 cặp runs có ARI thấp nhất.
3. So contingency để thấy cụm nào split/merge.
4. Căn nhãn cho **bảng trình bày**, không cho phép lấy mã label gốc làm identity.
5. Xem số đối tượng bị chuyển nhóm, feature distributions và khoảng cách tới centroid.
6. Kiểm các đối tượng ranh giới tập trung theo vùng/nguồn/kênh nào.
7. Kiểm nếu thay scaler, features hoặc K thì các cụm đó có còn không.
8. Đặt câu hỏi business: cùng một người chuyển nhóm có làm thay đổi thông điệp/giá/phục vụ không?
9. Nếu có tác động đến cá nhân, kiểm consent, fairness, privacy, cost và khả năng giải thích.
10. Ghi mức độ chắc chắn phù hợp; không công bố phân khúc là “ổn định” trước khi có đối soát.

## 30. Tính toán đúng độ bất định: số seeds không phải số người dùng độc lập

Sự khác biệt giữa **algorithmic randomness** và **sampling randomness** đặc biệt quan trọng.

- 20 starts trên **cùng 240 users** là 20 thí nghiệm tối ưu trên **một bảng dữ liệu**, không phải 4.800 người dùng độc lập.
- 190 pairwise ARIs hình thành từ **cùng 20 partitions**; chúng có phụ thuộc theo cặp, không thể dùng standard error của 190 quan sát IID.
- `random_state` kiểm nguồn ngẫu nhiên của thuật toán, không thay lấy mẫu mới từ quần thể.
- “Mean ARI ± t×SD/√190” không là confidence interval chuẩn cho độ ổn định ngoài quần thể.
- Nếu muốn uncertainty về population, thiết kế **nhiều datasets độc lập, resampling ở đúng unit**, hoặc evaluation trên những cohort thời gian độc lập, xử lý phụ thuộc và selection.
- Bootstrapping theo users giả định independent users; nếu mẫu chứa nhiều lần đo/user hoặc household/vendor clusters, phải bootstrap đúng **đơn vị độc lập**.

**Tách hai câu hỏi:**

1. “Model optimizer lặp lại partition ra sao khi đổi seed?” → pairwise ARI/AMI, inertia, consensus trên **fixed X**.
2. “Nếu lấy tập người dùng khác cùng population, segmentation có còn không?” → design đánh giá **sampling/temporal uncertainty** có tập tham chiếu và khả năng predict/mapping.

Dùng t-test hoặc p-value để “chứng minh mean pairwise ARI khác 0” trên 190 cặp thường **không phải phương pháp phù hợp**. Một ARI gần 0 hoặc âm cũng không thể tự quyết định khả năng phân khúc có ích khi chưa xét mục đích.

### 30.1. Cần bao nhiêu khởi tạo?

Không có đáp án cố định. Tăng số starts giúp khám phá thêm local minima và đo độ nhạy với initialization:

- 5 starts có thể chỉ bắt gặp một họ nghiệm tình cờ.
- 20 hoặc 50 starts cho cái nhìn phân phối objective/ARI tốt hơn **trên fixed X**, nhưng **không làm sample size population lớn lên**.
- Khi chi phí chạy lớn, đặt budget và stopping rule rõ: xem min inertia mới có còn giảm, các họ partitions có xuất hiện thêm, stability estimates có đổi hay không.
- Seeds nên được định trước và ghi lại; không bỏ các runs xấu vì “trông không đẹp”.
- Nếu model random init của một lần khởi tạo ra cực tiểu cục bộ rõ rệt, n_init lớn có thể giảm rủi ro khi lựa chọn production model.
- Nhưng để **báo stability**, vẫn phải lưu và phân tích các separate starts hoặc repeats của full pipeline, không chỉ một output được chọn.

## 31. Lỗi dữ liệu có thể giả làm “không ổn định”

| Lỗi dữ liệu hoặc tiền xử lý | Hậu quả |
|---|---|
| User IDs bị shuffle độc lập giữa hai runs | ARI thấp giả dù cùng phân hoạch |
| `inner join` làm rơi users khác nhau | So hai tập đối tượng khác |
| Cùng số dòng nhưng một bên duplicate users | Phép so ARI không cùng unit |
| Dùng scaler fit lại riêng từng run | Input geometry đã đổi, không còn chỉ thay seed |
| Đổi thứ tự feature columns | Các trục khác semantics |
| Dùng giá trị thực tương lai khi dựng features | Leakage, phân khúc không thể dùng tại origin |
| Impute NaN khác nhau theo runs | Vừa đổi X vừa đổi init |
| Coi một người có nhiều events là nhiều users | Trọng số ngầm thay và size sai |
| Quên outlier treatment/version | Centroid nhạy cực trị, partition đổi |
| Ngày đóng kỳ/ingestion backfill thay đổi | Population/snapshot khác |
| Categorical codes xử lý như Euclidean magnitude | Khoảng cách không có nghĩa |
| Feature duplicate/proxy | Cùng tín hiệu được nhân trọng số |
| Scale thành zero variance | Không có thông tin, có thể gây chia zero |
| Ghép cluster labels theo vị trí sau `sort_values` | Mismatch labels–IDs |
| Dùng reference từ một dataset khác không ghi version | Matching gượng ép |
| Impute tất cả missing bằng 0 | Giả nhóm “zero behavior” |
| Không kiểm nhóm ít người | Privacy risk, interpretability yếu |

### 31.1. Kiểm nhất quán bằng pandas keys

~~~python
labels_101 = pd.Series(
    labels_by_seed[101],
    index=unit_ids,
    name="cluster_101",
)

labels_102 = pd.Series(
    labels_by_seed[102],
    index=unit_ids,
    name="cluster_102",
)

# Cố ý xáo lại thứ tự một cột.
labels_102_shuffled = labels_102.sample(
    frac=1.0,
    random_state=999,
)

# Reindex về IDs gốc trước khi dùng .to_numpy().
labels_102_aligned = labels_102_shuffled.reindex(
    labels_101.index
)

assert labels_101.index.equals(
    labels_102_aligned.index
)

assert labels_102_aligned.notna().all()

ari_safe = adjusted_rand_score(
    labels_101.to_numpy(),
    labels_102_aligned.to_numpy(),
)

ari_from_recorded_runs = adjusted_rand_score(
    labels_by_seed[101],
    labels_by_seed[102],
)

assert np.isclose(
    ari_safe,
    ari_from_recorded_runs,
)
~~~

**Không dùng `DataFrame.sort_values("cluster_id")` rồi giả định các hàng còn giữ pairwise user alignment.** Khi khác thứ tự, có thể có ARI rất thấp hoặc rất cao một cách vô nghĩa mà không phát sinh lỗi kiểu dữ liệu.

### 31.2. Các phép biến đổi cần train-only nếu có holdout

Đối với exploratory multi-start trên cùng một bảng X, có thể fit scaler một lần toàn bảng để kiểm thuật toán. Nhưng nếu muốn **đánh giá generalization cho users mới**, cần:

1. Khóa cutoff/snapshot và tập train/test theo thiết kế.
2. Fit imputation/scaling/feature transforms trên train.
3. Fit K-means trên train và chọn K/init theo train/validation, không theo test outcomes.
4. Transform test bằng train-fitted processors.
5. Predict test, căn đúng IDs, tính stability trên **cùng test rows**.
6. Không dùng test để fit lại centroids, rồi gọi đó là out-of-sample assignment.
7. Lưu model/scaler versions để áp dụng sau.
8. Với thời gian, dùng **time-forward validation** nếu mục tiêu là người dùng ở kỳ tương lai.

## 32. Không phải mọi dữ liệu nên phân cụm bằng K-means

K-means Euclidean thích hợp hơn khi dữ liệu số được biểu diễn trong một không gian có khoảng cách hợp lý, cụm tương đối compact và centroid có nghĩa. Cần cân nhắc khác khi:

- Nhóm có hình **vành khăn, cong, dải dài** (non-convex).
- Nhiều outliers/noise và nhóm rất hiếm.
- Nhóm có mật độ chênh lớn.
- Categorical/ordinal/mixed data cần distance khác.
- K không biết và các cụm có kích thước thay đổi mạnh.
- Dữ liệu độ cao chiều lớn khiến khoảng cách kém phân biệt.
- Người dùng có hành vi thay đổi liên tục theo thời gian.
- Phân khúc phải đáp ứng những constraints về công bằng hoặc an toàn.

Một số lựa chọn so sánh: **Agglomerative clustering**, **DBSCAN/HDBSCAN**, **Gaussian Mixture Models** hoặc các mô hình chuyên biệt theo chuỗi/hỗn hợp dữ liệu. Các lựa chọn đó có **objective, assumptions và noise handling khác**, nên không lấy inertia của K-means làm thước đo chuẩn cho mọi thuật toán.

### 32.1. Cluster label “−1” của phương pháp density

Trong một số thuật toán density-based, label **−1** biểu thị noise/outliers chứ không phải “cụm kinh doanh thứ −1”. Nếu dùng ARI để so label outputs, metric có thể coi tất cả điểm noise có chung label như một nhóm đối tượng. Cần quyết định trước có xem noise là nhóm hay exclude như thế nào, kiểm sample alignment và ghi rõ policy, không im lặng diễn giải noise như cụm thông thường.

## 33. Memo kết quả trước khi quyết định phân khúc

Một memo có căn cứ cho **mini-case 12 đối tượng**, vì đây là phần có số đã kiểm tay:

> “Chúng tôi so sánh **bốn phân hoạch nhãn giả định R1–R4** trên cùng **12 đối tượng P01–P12**. R1 và R2 có các số nhãn khác nhau hoàn toàn nhưng **ARI=1**, cho thấy cùng một phân hoạch. R3 chuyển P04, R4 chuyển P08 so với R1. Cả bốn dùng ba nhóm, song sizes lần lượt (4,4,4), (4,4,4), (3,5,4) và (4,3,5). Trong sáu cặp so sánh, ARI thấp nhất **≈0,482643**, cao nhất **1**, trung bình **≈0,738575**. Consensus của P01–P04 là **3/4**, còn P04–P05 chỉ **1/4**, gợi ý nhạy cảm theo lựa chọn phân hoạch. Đây là dữ liệu đã dựng thủ công để minh họa metric, không phải output đã fit hay bằng chứng phân khúc kinh doanh đúng. Trước khi áp dụng, cần chạy nhiều K-means starts trên dữ liệu thật được phép, kiểm inertia/silhouette, features, stability qua mẫu và thời gian, và đánh giá rủi ro/hiệu quả business.”

Với notebook **240 users**, memo phải **thay các câu chứa score** bằng kết quả thực tính từ `runs`, `pair_scores`, `cluster_sizes` và diagnostics sau khi chạy. Không được copy ARI của mini-case 12 IDs vào báo cáo kết quả của 240 điểm.

### 33.1. Mẫu báo cáo gọn sau khi chạy 20 seeds

| Trường | Nên ghi gì |
|---|---|
| Unit/sample | 240 synthetic users, one row/user, snapshot hư cấu |
| Features | Two standardized simulated scores |
| K, init, runs | K=4; random; n_init=1; 20 seeds 101–120 |
| Data QA | 240 IDs unique, features finite, scaler fixed |
| Inertia | Min, median, max từ `runs` |
| Silhouette | Min, median, max trên X cố định |
| Pairwise ARI | Mean/median/min/max từ 190 pairs |
| Membership | Consensus/boundary cases và cluster sizes |
| Comparison | K=3/5 hoặc k-means++ như thí nghiệm khác |
| Stability scope | **Initialization only** trên cùng dataset |
| Reference run | Lowest inertia, không phải ground truth |
| Constraints | Feature/geometry/K sensitivity, sample selection |
| Business action | Không triển khai trước review và thử nghiệm phù hợp |

## 34. Những sai lầm phổ biến

| Sai lầm | Lý do sai | Hướng sửa |
|---|---|---|
| So nhãn bằng dấu `==` | Label switching | ARI/AMI hoặc align trước khi hiển thị |
| ARI=1 bị gọi là 100% accuracy đúng | Không có nhãn thật | Gọi là identical partitions |
| ARI 0,75 bị đọc là 75% users đúng | ARI không phải tỷ lệ | Diễn giải adjusted agreement |
| Coi high ARI=đúng K | Stability không là model selection | So K, geometry, business use |
| Chọn K nhỏ chỉ để tất cả runs giống nhau | Trivial stability | K/quality constraints |
| Chọn run có silhouette cao rồi gọi global optimum | Silhouette khác objective | Xem inertia, membership, validation |
| Chọn run inertia nhỏ rồi gọi phân khúc đúng | Objective không xác nhận business | Profile/fairness/business evidence |
| Trộn seeds khác với X khác | Không còn chỉ multi-start | Khóa X/scaler/K/init |
| Dùng 20 internal restarts và gọi 20 runs | Chỉ lưu một nghiệm cuối | Fit n_init=1 từng seed |
| Để n_init mặc định không ghi | Version/init-dependent | Explicit n_init/version |
| Dùng một seed và khẳng định ổn định | Không thử variability | Nhiều seeds & report all |
| Xóa các runs xấu trước khi báo mean | Selection bias | Report toàn bộ runs |
| Dùng 190 ARIs như 190 IID observations | Cặp dùng lại runs | Báo descriptive stability |
| Đo t-test trên seeds để xác nhận customer clusters | Không có independent sampling | Sampling/temporal validation |
| Xây ma trận ARI sau khi sort label columns riêng | Sai đối tượng | Reindex bằng IDs |
| So label vectors cùng length nhưng khác users | Không cùng sample | Align IDs/intersection policy |
| Coi 240 points là 240 independent events | Sai grain | One row per unit |
| Dùng standard scaler riêng mỗi run | Geometry khác | Fixed preprocessing |
| Scale toàn data khi đánh giá test users | Data leakage | Train-only fit transforms |
| Dùng silhouette khi một effective cluster | Score không xác định | Check 2≤K_eff<n |
| So inertia giữa các features/scales khác | Không cùng objective units | Chỉ so khi compatible |
| Xem cùng histogram sizes là cùng phân hoạch | Membership có thể khác | Pairwise ARI/contingency |
| Dùng Hungarian cho K khác mà không xem split | 1–1 không đủ | Cross-tab nhiều–nhiều |
| Dùng Hungarian alignment để thay ARI | Đổi labels không tạo validation | ARI trước, matching để đọc |
| Diễn giải consensus=0,8 như posterior truth probability | Tần suất theo seeds | Ghi empirical coassignment |
| In ra ma trận user×user khi không được phép | Privacy risk | Access control/aggregation |
| Dùng label −1 noise như một nhóm chuẩn | Sai semantic thuật toán | Noise policy |
| Profile label 0 giữa hai runs không match | Nhãn ngẫu nhiên | Align/compare profiles |
| Không kiểm những users ranh giới | Hành động dễ đổi nhóm | Membership uncertainty review |
| Gọi score giả định 12-point là kết quả fit 240 điểm | Trộn hai datasets | Tách case & số đã tính |
| Từ phân khúc ổn định suy campaign gây tăng chuyển đổi | Không có counterfactual | Causal design riêng |

## 35. Bài tập thực hành

### Đề bài

Sử dụng **đúng hai tình huống độc lập** của bài: (i) bốn phân hoạch **R1–R4 của 12 đối tượng P01–P12** được đặt sẵn, và (ii) notebook **240 đối tượng 2D** dùng K-means, 20 seeds và K=4. Các số ARI trong tình huống 12 điểm là **số đã kiểm tay**; **không được áp các số đó cho output 240 điểm**. Khi dùng dữ liệu notebook, các metric phụ thuộc kết quả chạy thật, nên chỉ yêu cầu **cách tính/cách kiểm** chứ không phán trước kết quả fit.

1. Vì sao K-means có thể cho phân hoạch khác khi đổi khởi tạo dù dữ liệu giống hệt?
2. Viết objective inertia của K-means, nêu distance metric và đơn vị cần chú ý.
3. Phân biệt “same X, different seed” với “different X, same seed”.
4. `random_state` kiểm điều gì, và điều gì nó không kiểm?
5. Phân biệt `init="random"` với `init="k-means++"`.
6. Vì sao dùng `n_init=1` trong thí nghiệm đo độ ổn định mỗi khởi tạo?
7. Vì sao một fit `n_init=20` không phải báo cáo 20 separate runs?
8. Tại sao nên ghi phiên bản scikit-learn nếu dùng `n_init="auto"`?
9. Mini-case có bao nhiêu đối tượng, phân hoạch và cụm trong mỗi phân hoạch?
10. Viết vector nhãn R1 theo thứ tự P01→P12.
11. Viết vector R2 và giải thích mối quan hệ với R1.
12. Có bao nhiêu vị trí mà mã nhãn R1 bằng mã nhãn R2?
13. ARI(R1,R2) bằng bao nhiêu và tại sao không mâu thuẫn với câu 12?
14. Ghi kích thước nhóm theo nhãn của R1 và R2.
15. Ghi kích thước nhóm theo nhãn của R3 và R4.
16. Đối tượng nào chuyển nhóm trong R3 so R1 (khi nhãn được căn)?
17. Đối tượng nào chuyển nhóm trong R4 so R1?
18. Vì sao R3 và R4 không phải cùng phân hoạch dù có cùng bộ kích thước không kể nhãn?
19. Lập contingency table R1 (rows) × R3 (columns).
20. Tính \(\sum_{ij}\binom{n_{ij}}2\) của R1/R3.
21. Tính \(\sum_i\binom{a_i}2\) của R1.
22. Tính \(\sum_j\binom{b_j}2\) của R3.
23. Có bao nhiêu cặp không thứ tự trong 12 đối tượng?
24. Tính số cặp kỳ vọng đồng cụm ở cả hai theo null ARI R1/R3.
25. Tính ARI(R1,R3), làm tròn sáu chữ số.
26. Tính ARI(R1,R4), ARI(R2,R3) và ARI(R2,R4).
27. Tính ARI(R3,R4) với both-same=12 và within sums đều bằng 19.
28. Có bao nhiêu cặp không thứ tự trong bốn phân hoạch? Có tính đường chéo không?
29. Tính min, max và mean của sáu ARI ngoài đường chéo.
30. Vì sao mean ARI không thể đọc thành phần trăm người dùng được phân nhóm đúng?
31. Consensus(P01,P02) và consensus(P01,P04) bằng bao nhiêu?
32. Consensus(P04,P05) và consensus(P08,P09) bằng bao nhiêu?
33. Consensus(P11,P12) bằng bao nhiêu?
34. Ma trận consensus có tính đối xứng và đường chéo như thế nào?
35. Vì sao consensus=0,75 không phải posterior probability cùng “nhóm thật”?
36. Nếu chỉ có 4 runs, consensus có thể nhận những giá trị rời rạc nào?
37. Tại sao ARI và AMI không cần align nhãn bằng Hungarian?
38. Hungarian alignment trong bài tối ưu mục tiêu nào? Giới hạn khi K khác là gì?
39. Inertia và ARI cần đầu vào gì và trả lời câu hỏi khác nhau thế nào?
40. Khi nào silhouette không xác định? Có thể có score âm không?
41. Vì sao K=1 không phải lựa chọn phân khúc tốt chỉ nhờ cùng phân hoạch giữa runs?
42. Với 240 synthetic rows, grain và feature list của notebook là gì?
43. Tại sao hai score mô phỏng có thể âm nhưng không được diễn giải như booking count âm?
44. Vì sao `StandardScaler` ảnh hưởng nghiệm của Euclidean K-means?
45. Trong multi-start chính, những tham số/đầu vào nào phải giữ cố định?
46. Mỗi run trong notebook dùng n_init và khởi tạo như thế nào?
47. Hai mươi seeds có bao nhiêu cặp ARI distinct không thứ tự?
48. Vì sao 190 ARIs không phải 190 independent samples để làm t-test?
49. Viết cách chọn reference run trong notebook và giải thích hạn chế.
50. ARI=1 khi so run với chính nó có ý nghĩa xác thực nào không?
51. Consensus matrix của 240 điểm có kích thước bao nhiêu ô?
52. Số cặp người dùng khác nhau trong 240 IDs là bao nhiêu?
53. Vì sao consensus có chi phí bộ nhớ tăng nhanh khi n lớn?
54. Nếu run A có 240 labels, run B cũng 240 labels nhưng IDs xáo thứ tự, tính ARI trực tiếp có hợp lệ không?
55. Nếu fit scaler mới trên từng run, đó còn là thí nghiệm chỉ thay initialization không?
56. Nếu bootstrap hai mẫu mỗi mẫu 240 rows nhưng IDs khác/lặp, có thể gọi ARI trực tiếp trên hai vectors không?
57. Trong thử nghiệm holdout phụ, train/test có bao nhiêu điểm; scaler fit trên phần nào?
58. Vì sao holdout ARI từ 20 starts không đồng nghĩa clustering accuracy hoặc temporal stability?
59. Nếu silhouette cao, ARI cao, có thể khẳng định chiến dịch phân khúc sẽ làm tăng conversion không? Nêu bước kiểm thích hợp.
60. Viết memo 8–10 câu, nêu dataset/đơn vị, sự khác nhau giữa đổi nhãn và đổi membership, số ARI đã kiểm ở mini-case, định nghĩa 20-start notebook, cách chọn model, giới hạn và một hành động kiểm tiếp.

## 36. Gợi ý tự đối chiếu và đáp án

Đây là đáp án cho **hai ví dụ học tập giả định**, không phải metrics/KPI đã đo trên người dùng thực. Các câu hỏi dựa vào notebook 240 điểm không có output fit cụ thể vì mã trong bài là **hướng dẫn thực hành**, không phải kết quả chạy được công bố.

1. K-means tối ưu WCSS không lồi theo đồng thời assignment và centroid, nên các centroids đầu khác có thể tới **các cực tiểu cục bộ khác nhau**, dù X và K không đổi. Cũng có thể cùng partition nhưng đổi số nhãn.
2. \(J=\sum_{j=1}^K\sum_{i\in C_j}\|x_i-\mu_j\|_2^2\), Euclidean squared distance, tổng trên các điểm. Với features đã standardize, inertia tính theo squared standardized feature units; không so ngang với features/scales khác.
3. **Same X, different seed** đo độ nhạy khởi tạo trên đúng bài toán. **Different X, same seed** đo cả thay dữ liệu/feature space, không tách ảnh hưởng khởi tạo.
4. `random_state` giúp tái lập chuỗi số ngẫu nhiên của thuật toán trong môi trường giống nhau. Nó không bảo đảm đúng K, đúng business, không có bias, hoặc phân khúc khái quát hóa.
5. `random` chọn điểm bắt đầu ngẫu nhiên theo API, còn `k-means++` chọn các tâm có ưu tiên khoảng cách, thường cải thiện initial objective. Không phương pháp nào bảo đảm tối ưu toàn cục.
6. `n_init=1` làm mỗi fit là **một random start**, có labels/inertia riêng để so trực tiếp qua seeds.
7. `n_init=20` chạy nhiều starts **bên trong một fit** nhưng thường chỉ trả một nghiệm được chọn theo inertia; nếu không lưu từng start thì không có 20 partitions để tính stability.
8. `n_init="auto"` có thể phụ thuộc init method và hành vi triển khai/version; phải khóa `n_init` tường minh và lưu package version để so công bằng.
9. Có **12 đối tượng**, **4 phân hoạch giả định**, mỗi phân hoạch có **3 cụm**.
10. R1 là \((0,0,0,0,1,1,1,1,2,2,2,2)\).
11. R2 là \((2,2,2,2,0,0,0,0,1,1,1,1)\): cùng ba tập thành viên, chỉ đổi 0→2, 1→0, 2→1.
12. **0/12** vị trí mã nhãn bằng nhau, vì R1/R2 hoán vị hết mã nhãn.
13. **ARI=1**, vì ARI so quan hệ đồng cụm/khác cụm giữa cặp đối tượng, không so mã nhãn trực tiếp. Không mâu thuẫn với 0 vị trí label bằng nhau.
14. R1 size theo nhãn 0,1,2 là **4,4,4**. R2 cũng **4,4,4** theo nhãn 0,1,2 (nhưng các nhóm tương ứng đã đổi tên).
15. R3 size theo nhãn 0,1,2 là **3,5,4**; R4 là **4,3,5**.
16. **P04** chuyển từ nhóm P01–P04 (R1) sang nhóm chứa P05–P08 (R3).
17. **P08** chuyển khỏi nhóm P05–P08 sang nhóm P09–P12 (R4).
18. R3 chuyển P04, R4 chuyển P08; membership/cặp đồng cụm không giống, dù cả hai có bộ sizes 3,4,5. Histogram không đủ đánh giá partition equality.
19. Bảng R1×R3: \(\begin{bmatrix}3&1&0\\0&4&0\\0&0&4\end{bmatrix}\).
20. \(\binom32+\binom12+\binom42+\binom42=3+0+6+6=\boxed{15}\).
21. R1 có ba nhóm 4: \(3\binom42=3×6=\boxed{18}\) cặp cùng cụm.
22. R3 sizes 3,5,4: \(\binom32+\binom52+\binom42=3+10+6=\boxed{19}\).
23. \(\binom{12}{2}=\boxed{66}\) cặp **không có thứ tự**.
24. Kỳ vọng \(E=(18×19)/66=\boxed{5,181818\ldots}\).
25. \(ARI=(15-E)/(18,5-E)\approx\boxed{0,737201}\).
26. ARI(R1,R4)=ARI(R2,R3)=ARI(R2,R4)≈**0,737201**, do đổi nhãn không đổi ARI và R3/R4 đều có một đối tượng chuyển với kích thước tương tự.
27. \(E=(19×19)/66≈5,469697\), nên \(ARI=(12-E)/(19-E)\approx\boxed{0,482643}\).
28. \(\binom42=\boxed{6}\) cặp distinct; **không** đếm đường chéo tự so chính nó, không đếm cặp đảo ngược hai lần.
29. Min≈**0,482643**; max=**1,000000**; mean của sáu cặp≈**0,738575** (không phải mean 16 ô trong matrix).
30. ARI là index mức thỏa thuận đã điều chỉnh chance theo cặp, có thể âm và không là accuracy/percentage. Không có ground-truth labels trong ví dụ.
31. Consensus(P01,P02)=**4/4=1**; consensus(P01,P04)=**3/4=0,75**.
32. Consensus(P04,P05)=**1/4=0,25**; consensus(P08,P09)=**1/4=0,25**.
33. Consensus(P11,P12)=**4/4=1**.
34. \(C_{ij}=C_{ji}\); \(C_{ii}=1\). Mọi ô nằm từ 0 đến 1 và đều dựa trên cùng M runs.
35. 0,75 chỉ là cặp đó đồng cụm **3/4 lời giải đã chọn**, không có distribution posterior hay xác nhận nhãn phân khúc “thật”.
36. \(\{0,0,25,0,50,0,75,1\}\), vì số lần đồng cụm phải nguyên trong 0…4.
37. ARI/AMI đánh giá partition nên đã **bất biến với hoán vị nhãn**. Hungarian dùng để gắn nhãn tương ứng cho người đọc, không phải điều kiện tính ARI.
38. Hungarian trong bài tối đa hóa **số phần tử nằm ở các cặp cụm đã match** theo bảng giao, với mapping 1–1. Nếu K khác hoặc có split/merge, cần correspondence nhiều–nhiều/không ép mapping này.
39. Inertia cần **features X, centroids và partition**, đo WCSS. ARI cần **hai label vectors đã căn cùng IDs**, đo độ giống partitions; không thay thế nhau.
40. Silhouette không xác định nếu số effective groups ít hơn 2 hoặc bằng/sát n với mỗi điểm một nhãn (yêu cầu \(2\le K_{\mathrm{effective}}\le n-1\)). Score có thể âm khi một điểm gần cụm khác hơn cụm mình.
41. K=1 không tạo phân khúc; việc cùng một nhóm cho mọi người giữa starts là stability tầm thường, không chứng minh có cấu trúc nhóm có ích.
42. **240 rows, một row/user_id**, features **usage_score** và **support_need_score** là hai score số học mô phỏng.
43. Chúng là scores được sinh và chuẩn hóa, có thể âm; không phải booking count (vốn không âm) hay tiền; không được gán meaning thật cho trị âm.
44. K-means dùng khoảng cách Euclidean; đổi scale feature sẽ đổi trọng số đóng góp vào khoảng cách, centroids và nghiệm. Trong multi-start phải khóa scaler.
45. Khóa 240 rows và order IDs, feature list/scaler, K=4, init="random", n_init=1, max_iter=300, tol=1e−4, thuật toán, metric, package/version; **chỉ seed thay**.
46. Mỗi run dùng **KMeans(K=4, init="random", n_init=1)** và một seed trong 101…120.
47. \(\binom{20}{2}=\boxed{190}\) cặp không thứ tự.
48. Mỗi run được dùng trong 19 cặp, nên các ARIs có phụ thuộc lặp lại; chúng không tương đương 190 mẫu population độc lập để dùng SE t-test thông thường.
49. Lấy `best_seed = runs.sort_values(["inertia","seed"]).iloc[0]["seed"]`. Reference là nghiệm có objective nhỏ nhất **trong tập thử**, không phải ground truth; không suy mọi người khác reference là “sai”.
50. **Không**. ARI run với chính nó =1 theo định nghĩa và không thêm chứng cứ về chất lượng hay ổn định so các khởi tạo khác.
51. \(240×240=\boxed{57.600}\) ô, bao gồm diagonal và cả hai hướng i,j.
52. \(\binom{240}{2}=240×239/2=\boxed{28.680}\) cặp distinct không thứ tự.
53. Cần lưu \(n^2\) ô và tính so cặp giữa nhiều runs, chi phí tăng bậc hai theo n; với hàng triệu users rất tốn memory và rủi ro privacy.
54. **Không.** ARI ghép theo vị trí, không biết user ID. Cần `reindex` theo cùng IDs hoặc bảng join được validate trước khi chuyển sang NumPy.
55. **Không.** Khi mỗi run scale theo một fitted preprocessing khác, X đã thay; kết quả phản ánh cả biến đổi hình học, không chỉ initialization.
56. **Không.** Bootstrap có lặp và IDs khác; hai vectors length240 không đồng nghĩa mỗi vị trí cùng đối tượng. So trên cùng fixed reference/test IDs hoặc thiết kế resampling phù hợp.
57. **180 train, 60 test** (25% holdout). Scaler **fit trên 180 train**, sau đó transform 60 test bằng đúng scaler ấy.
58. Nó đo **sự giống nhau giữa nhãn test do nhiều starts tạo ra**. Không có ground truth để tính accuracy; split ngẫu nhiên không phải temporal validation.
59. **Không.** Clustering stability và silhouette không cung cấp counterfactual tác động của campaign; cần A/B/geo-lift hoặc quasi-experiment với assumptions phù hợp, guardrails và cost.
60. Ví dụ memo: “Bài đánh giá khởi tạo phân cụm xét **một hàng trên mỗi đối tượng**, không coi nhiều event rows là nhiều người. Mini-case bốn phân hoạch thủ công R1–R4 trên 12 IDs cho thấy R1/R2 có mã nhãn khác nhau hoàn toàn nhưng **ARI=1**, tức cùng membership. R3 và R4 chuyển lần lượt P04/P08, khiến ARI thấp nhất giữa hai run chỉ **0,482643**. Trong sáu cặp của mini-case, mean ARI **0,738575**, không phải 73,9% accuracy. Notebook riêng tạo **240 đối tượng hư cấu với hai scores** và dùng K=4 để fit **20 starts** với n_init=1, chỉ đổi seeds 101–120. Nên kiểm mỗi run về convergence, inertia, silhouette và sizes; sau đó tính **190 ARIs**, consensus và những đối tượng ranh giới. Run có inertia thấp nhất chỉ được xem là **reference theo objective**, không phải nhãn thật. Một báo cáo 20 starts trên cùng X không đo sample/temporal stability hoặc giá trị kinh doanh. Trước khi triển khai phân khúc, cần thêm đánh giá dữ liệu/feature drift, resampling theo đúng IDs, fairness/privacy, business usefulness và causal design nếu can thiệp theo cụm.”

## 37. Checklist trước khi trình bày kết quả nhiều lần khởi tạo

### 37.1. Câu hỏi, đơn vị và feature space

- [ ] Đã định nghĩa rõ vấn đề kinh doanh phân khúc cần giải quyết.
- [ ] Mỗi row có một observation unit và `user_id`/khóa ổn định.
- [ ] Phân biệt event/request/user grain nếu dữ liệu từ log.
- [ ] Population, thời điểm snapshot và phạm vi eligibility rõ.
- [ ] Feature list, unit và cửa sổ đo được khóa trước so runs.
- [ ] Không dùng outcome tương lai/cluster label cũ để tạo features.
- [ ] Missing/true zero/outliers và trùng feature được kiểm.
- [ ] StandardScaler/imputation được fit nhất quán khi chỉ thay seed.
- [ ] Nếu dùng holdout, preprocessing chỉ fit trên train.
- [ ] Đã xét tính hợp lý của Euclidean distance cho các features.
- [ ] Feature nhạy cảm/proxy và mục đích sử dụng có review privacy/fairness.
- [ ] Có data version, code version và logic join có thể tái lập.

### 37.2. Khởi tạo và objective

- [ ] Số cụm K được chọn như một giả thuyết, không từ nhãn có sẵn.
- [ ] Thuật toán/metric/init/max_iter/tol/version giống nhau giữa các starts.
- [ ] `n_init=1` mỗi run nếu mục tiêu là quan sát các random starts riêng.
- [ ] Danh sách seeds được ghi và không bỏ một run vì kết quả xấu.
- [ ] Đã phân biệt nhiều fits và một fit có n_init lớn.
- [ ] Đã kiểm convergence warnings, n_iter và trường hợp effective K khác K.
- [ ] Inertia được tính trên cùng X/K/scale khi so giá trị tuyệt đối.
- [ ] Có silhouette nếu \(2\le K_{\rm effective}<n\), không gán score giả.
- [ ] Có sizes mỗi cụm, kiểm nhóm cực nhỏ/trống.
- [ ] Đã báo số runs và chi phí, không chọn seed chỉ vì “thấy đẹp”.

### 37.3. Partition comparison và stability

- [ ] Mỗi vector nhãn được căn đúng **cùng IDs và thứ tự hàng**.
- [ ] Không dùng raw equality của cluster ID làm stability.
- [ ] Dùng ARI/AMI hoặc metric partition-invariant phù hợp.
- [ ] Nếu giải thích đổi nhãn, có contingency/Hungarian với caveat.
- [ ] Nếu K khác, xem split/merge thay vì ép matching 1–1.
- [ ] Đã tính số cặp \(M(M-1)/2\) đúng, không đếm đường chéo hai lần.
- [ ] Có min/median/mean/max ARI, không chỉ mean.
- [ ] Có ma trận ARI để nhận biết họ nghiệm/đối tượng ranh giới.
- [ ] Consensus \(n×n\) được dùng với memory/privacy policy rõ.
- [ ] Không đọc consensus như posterior probability.
- [ ] Reference seed có tiêu chí công khai, không là ground truth.
- [ ] ARI cao không được gọi là accuracy hoặc correctness.
- [ ] Không lấy số cặp ARIs làm sample size IID trong t-test.
- [ ] Đã tách multi-start, resampling, time drift và model/K sensitivity.
- [ ] Nếu bootstrap, luôn căn cùng reference IDs trước khi tính ARI.

### 37.4. Ý nghĩa thực tế, an toàn và bàn giao

- [ ] Profiles theo feature có đơn vị và nguồn, không gán nhãn kỳ thị.
- [ ] Có đánh giá quality/utility ngoài inertia và stability.
- [ ] Kiểm nhóm nhỏ, outliers và những người ở cluster boundary.
- [ ] Có tập holdout hoặc temporal review nếu muốn ứng dụng tới users tương lai.
- [ ] Không suy causal effect của campaign từ cụm được tạo.
- [ ] Đã xem fairness, privacy, consent, data retention và access.
- [ ] Đã xác định hành động khi cluster membership bất ổn.
- [ ] Có model/scaler/feature snapshot/version để đối soát.
- [ ] Hình vẽ có chú thích source, n, K, algorithm và phạm vi stability.
- [ ] Các kết quả của mini-case 12 điểm không bị dùng như outputs của 240 điểm.
- [ ] Mọi số liệu đều ghi rõ **hư cấu phục vụ học tập**, không phải KPI thật.
- [ ] Có owner, review và tiêu chí chấp nhận/phát hành phù hợp use case.

## 38. Tổng kết

**So sánh kết quả phân cụm qua nhiều lần khởi tạo** cần bắt đầu từ việc cố định dữ liệu và đúng **đơn vị quan sát**, sau đó thay có kiểm soát seed/centroid initialization. K-means có thể hội tụ tới các cực tiểu cục bộ khác nhau, nhưng **mã nhãn cụm chỉ là tên**: đổi 0→2, 1→0, 2→1 không làm membership thay đổi.

Trong **mini-case 12 đối tượng với bốn phân hoạch đặt sẵn**, ARI(R1,R2)=**1** dù không mã nhãn nào trùng; ARI(R1,R3)≈**0,737201**; ARI(R3,R4)≈**0,482643**; mean của **sáu cặp**≈**0,738575**. Consensus đo tần suất hai đối tượng cùng nhóm qua runs, ví dụ P01–P04=**3/4**, P04–P05=**1/4**. Đây là con số **đã được tạo và kiểm toán bằng toán học** cho bộ dữ liệu nhãn giả định, **không là kết quả fit K-means hay accuracy**.

Notebook thực hành khác dùng **240 điểm hai chiều**, \(K=4\), **20 random seeds** với `n_init=1`, từ đó tính inertia, silhouette, **190 ARI/AMI pairs**, consensus và profiles khi mã được thực thi. Các kết quả cụ thể của notebook phải lấy từ chương trình chạy thật, không bịa ra. Một fit `n_init=20`, việc đổi K, bootstrap users hoặc đo trên snapshot mới **là các câu hỏi đánh giá khác nhau** và phải báo riêng.

**Ghi nhớ cuối bài:** hãy khóa user IDs, features, scaler, K và cấu hình trước khi so khởi tạo; dùng ARI/AMI thay so số nhãn thô; đọc inertia/silhouette cùng ma trận ổn định và cụm nhỏ; không coi nhiều seeds là nhiều mẫu người dùng độc lập. Chỉ khi phân hoạch còn có **ý nghĩa kinh doanh, bền qua thay mẫu/thời gian khi cần, và đáp ứng privacy/fairness**, chúng ta mới nên cân nhắc đưa phân khúc vào quyết định có tác động tới người dùng.
