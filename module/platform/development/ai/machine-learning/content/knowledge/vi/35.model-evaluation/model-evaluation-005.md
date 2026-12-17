# Metric cho ranking, clustering và anomaly detection

Không phải bài toán học máy nào cũng có một nhãn đúng/sai cho từng mẫu. Trong hệ thống tìm kiếm và gợi ý, ta cần biết thứ tự kết quả có hữu ích hay không. Trong clustering, ta cần đánh giá các nhóm được tạo ra có cấu trúc tốt và có ý nghĩa hay không. Trong anomaly detection, ta cần xác định mô hình có phát hiện đúng những trường hợp bất thường hiếm gặp và có kiểm soát được cảnh báo sai hay không.

Vì mục tiêu khác nhau, metric cũng khác nhau. Ranking thường quan tâm vị trí của kết quả liên quan; clustering quan tâm độ chặt, độ tách biệt hoặc mức khớp với nhãn tham chiếu; anomaly detection quan tâm khả năng xếp hạng điểm bất thường và sự cân bằng giữa phát hiện đúng với cảnh báo nhầm.

Không có một metric duy nhất phù hợp cho mọi hệ thống. Cần chọn metric theo quyết định mà mô hình hỗ trợ, cách thu thập nhãn, mức độ mất cân bằng, chi phí sai lầm và điều kiện triển khai. Bài này trình bày các metric phổ biến, cách tính trên ví dụ nhỏ, cách dùng thư viện Python và các lỗi đánh giá thường gặp.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Chọn metric ranking phù hợp với thứ tự và mức độ liên quan của kết quả.
2. Tính Precision@K, Recall@K, MRR, MAP và NDCG.
3. Phân biệt metric nội tại và metric ngoại tại cho clustering.
4. Diễn giải Silhouette, Davies–Bouldin, Calinski–Harabasz, ARI và NMI.
5. Chọn metric anomaly detection khi nhãn đầy đủ, một phần hoặc không có.
6. Giải thích vì sao accuracy và ROC-AUC có thể gây hiểu nhầm với anomaly hiếm.
7. Chọn threshold theo chi phí nghiệp vụ và giữ test độc lập.
8. Thiết kế đánh giá theo query, cluster, thời gian và nhóm dữ liệu phù hợp.

## 1. Chọn metric từ mục tiêu của bài toán

### 1.1. Ba câu hỏi khác nhau

| Bài toán | Câu hỏi đánh giá | Đối tượng được chấm |
| --- | --- | --- |
| Ranking | Kết quả quan trọng có đứng ở vị trí cao không? | Danh sách được xếp hạng cho từng query hoặc user |
| Clustering | Các điểm trong nhóm có giống nhau và các nhóm có khác nhau không? | Nhãn cluster được tạo cho các mẫu |
| Anomaly detection | Mẫu bất thường có được xếp điểm cao hoặc được cảnh báo đúng không? | Anomaly score hoặc quyết định bình thường/bất thường |

Ranking thường có nhiều kết quả cho một query và mức độ liên quan có thể khác nhau. Clustering thường không có nhãn chuẩn trong lúc huấn luyện. Anomaly detection thường có tỷ lệ lớp bất thường rất thấp và nhãn có thể đến muộn.

### 1.2. Metric phụ thuộc vào cách dùng kết quả

- Nếu người dùng chỉ xem 5 kết quả đầu, metric ở top 5 quan trọng hơn chất lượng ở vị trí rất sâu.
- Nếu hệ thống cần tìm được càng nhiều tài liệu liên quan càng tốt, Recall@K có thể quan trọng.
- Nếu chia nhóm để khám phá cấu trúc chưa biết, metric nội tại và đánh giá chuyên gia có thể phù hợp hơn nhãn lớp cũ.
- Nếu đội vận hành chỉ có thể điều tra 20 cảnh báo mỗi ngày, Precision@20 hoặc số cảnh báo sai trong top 20 có ý nghĩa thực tế.
- Nếu bỏ sót một sự cố nghiêm trọng gây thiệt hại lớn, recall và độ trễ phát hiện cần được xem xét cùng chi phí false negative.

Trước khi chọn metric, hãy xác định người hoặc hệ thống sẽ hành động thế nào với kết quả mô hình.

## 2. Metric cho ranking

### 2.1. Query, candidate và relevance

Một tác vụ ranking thường có:

- **Query:** truy vấn tìm kiếm, user, sản phẩm hoặc ngữ cảnh cần đề xuất.
- **Candidate:** tài liệu, sản phẩm hoặc đối tượng có thể được trả về.
- **Relevance:** mức độ liên quan của candidate với query.
- **Rank:** vị trí candidate trong danh sách đã sắp xếp theo score.

Relevance có thể là nhị phân (liên quan/không liên quan) hoặc nhiều mức, ví dụ 0 = không liên quan, 1 = có ích ít, 2 = có ích, 3 = rất hữu ích. Nhãn relevance phải được định nghĩa nhất quán và phản ánh mục tiêu của người dùng.

Metric ranking thường được tính riêng cho từng query rồi lấy trung bình qua các query. Nếu gộp tất cả candidate của mọi query thành một danh sách, cấu trúc từng truy vấn bị mất và kết quả có thể không còn ý nghĩa.

### 2.2. Precision@K

Precision@K đo tỷ lệ kết quả liên quan trong K vị trí đầu:

\[
Precision@K=
\frac{\text{số kết quả liên quan trong top }K}{K}.
\]

Ví dụ, top 5 có 3 kết quả liên quan:

\[
Precision@5=\frac{3}{5}=0{,}6.
\]

Precision@K phù hợp khi số vị trí hiển thị bị giới hạn và ta muốn phần lớn kết quả người dùng nhìn thấy đều hữu ích.

Lưu ý: nếu query có ít hơn K candidate, cần quy định rõ mẫu số là K hay số candidate thực tế. Các thư viện và benchmark có thể dùng quy ước khác nhau; phải thống nhất trước khi so sánh.

### 2.3. Recall@K

Recall@K đo tỷ lệ tất cả kết quả liên quan được tìm thấy trong top K:

\[
Recall@K=
\frac{\text{số kết quả liên quan trong top }K}
{\text{tổng số kết quả liên quan của query}}.
\]

Nếu có 8 tài liệu liên quan và top 5 chứa 3 tài liệu trong số đó:

\[
Recall@5=\frac{3}{8}=0{,}375.
\]

Recall@K phù hợp khi bỏ sót kết quả liên quan là vấn đề lớn. Nó có thể thấp dù Precision@K cao nếu query có nhiều kết quả liên quan nằm sâu trong danh sách.

### 2.4. Hit Rate@K

Hit Rate@K (hay Success@K trong một số hệ thống) kiểm tra liệu top K có ít nhất một kết quả liên quan hay không:

\[
HitRate@K=
\begin{cases}
1,&\text{nếu top K có ít nhất một kết quả liên quan},\\
0,&\text{nếu không có}.
\end{cases}
\]

Khi đánh giá nhiều query, lấy trung bình các giá trị 0/1. Metric này hữu ích trong một số bài toán gợi ý khi chỉ cần ít nhất một đề xuất phù hợp, nhưng không phản ánh số lượng hoặc thứ tự của mọi kết quả liên quan.

### 2.5. Mean Reciprocal Rank (MRR)

MRR tập trung vào vị trí của kết quả liên quan đầu tiên:

\[
RR(q)=\frac{1}{rank_q},
\qquad
MRR=\frac{1}{|Q|}\sum_{q\in Q}RR(q).
\]

Nếu kết quả liên quan đầu tiên đứng ở vị trí 1, reciprocal rank là 1; ở vị trí 2 là 0,5; ở vị trí 4 là 0,25. Nếu không có kết quả liên quan trong danh sách được đánh giá, reciprocal rank bằng 0 theo quy ước thông dụng.

MRR phù hợp khi người dùng thường chỉ cần tìm được một kết quả đúng đầu tiên, chẳng hạn câu trả lời trực tiếp hoặc trang đích phù hợp.

### 2.6. Average Precision (AP) và Mean Average Precision (MAP)

Với relevance nhị phân, Average Precision tính precision tại mỗi vị trí có kết quả liên quan, rồi lấy trung bình:

\[
AP(q)=
\frac{1}{R_q}
\sum_{k=1}^{n}Precision@k\cdot rel_k,
\]

trong đó \(rel_k=1\) nếu kết quả ở vị trí \(k\) liên quan, \(R_q\) là tổng số kết quả liên quan của query trong tập ground truth.

Mean Average Precision là trung bình AP qua các query:

\[
MAP=\frac{1}{|Q|}\sum_{q\in Q}AP(q).
\]

AP thưởng danh sách đưa nhiều kết quả liên quan lên sớm. Nếu chỉ một query có nhiều tài liệu liên quan, AP vẫn tính đến các vị trí liên quan ở sâu hơn; vì vậy MAP cung cấp góc nhìn rộng hơn MRR.

### 2.7. Normalized Discounted Cumulative Gain (NDCG)

Khi relevance có nhiều mức, NDCG đánh giá cả mức độ liên quan và vị trí. Một quy ước phổ biến:

\[
DCG@K=
\sum_{i=1}^{K}
\frac{2^{rel_i}-1}{\log_2(i+1)}.
\]

IDCG@K là DCG của danh sách lý tưởng, được sắp theo relevance giảm dần. Khi đó:

\[
NDCG@K=\frac{DCG@K}{IDCG@K}.
\]

NDCG thường nằm trong [0, 1] khi relevance không âm và IDCG dương. Giá trị gần 1 nghĩa là danh sách gần thứ tự lý tưởng. Nếu không có kết quả nào có relevance dương, IDCG có thể bằng 0; benchmark cần quy định rõ cách xử lý query đó.

Ví dụ, relevance của top 3 là [3, 0, 2]. Với gain \(2^{rel}-1\):

\[
DCG@3=
7+\frac{0}{\log_2 3}
+\frac{3}{\log_2 4}
=8{,}5.
\]

Danh sách lý tưởng là [3, 2, 0]:

\[
IDCG@3=
7+\frac{3}{\log_2 3}
+\frac{1}{\log_2 4}
\approx9{,}393.
\]

Do đó \(NDCG@3\approx0{,}905\). NDCG phù hợp khi kết quả có nhiều mức hữu ích và vị trí đầu danh sách quan trọng hơn vị trí sau.

### 2.8. Ví dụ tính các metric ranking

Một query có 5 candidate được xếp theo thứ tự:

| Rank | Candidate | Relevant |
| ---: | --- | ---: |
| 1 | A | 1 |
| 2 | B | 0 |
| 3 | C | 1 |
| 4 | D | 1 |
| 5 | E | 1 |

Giả sử ground truth có đúng 4 candidate liên quan.

- Precision@3 = 2/3 ≈ 0,667.
- Recall@3 = 2/4 = 0,5.
- Hit Rate@3 = 1 vì top 3 có kết quả liên quan.
- Reciprocal Rank = 1 vì kết quả liên quan đầu tiên ở rank 1.
- AP = \((1+2/3+3/4+4/5)/4\approx0{,}804\).

Các metric khác nhau vì chúng trả lời câu hỏi khác nhau. Không thể nói một metric “đúng hơn” mà không biết mục tiêu ranking.

### 2.9. Aggregation và cách chia dữ liệu cho ranking

Khi đánh giá ranking:

- Tính metric theo từng query, sau đó báo macro average để mỗi query có trọng số như nhau.
- Nếu query có quy mô rất khác nhau, có thể báo thêm micro hoặc weighted aggregation, nhưng phải nêu quy tắc.
- Query không có positive item cần được xử lý nhất quán, đặc biệt với Recall, AP và NDCG.
- Không để cùng một user, session hoặc tài liệu gần trùng lọt qua train/test nếu mục tiêu là đánh giá trên user hoặc item mới.
- Với dữ liệu theo thời gian, chỉ dùng interaction có trước forecast/ranking time để tạo candidate và feature.

Ranking metric offline còn phụ thuộc vào cách tạo candidate set. Một mô hình có thể có NDCG cao trên tập candidate nhỏ nhưng kém khi phải xếp hạng toàn bộ catalog. Cần làm cho candidate generation gần với production.

## 3. Metric cho clustering

Clustering tạo nhãn nhóm mà không cần nhãn mục tiêu trong quá trình học. Vì không phải lúc nào cũng có ground truth, cần phân biệt metric nội tại (*internal*) và metric ngoại tại (*external*).

### 3.1. Internal metrics

Internal metrics chỉ dùng dữ liệu đầu vào và nhãn cluster do thuật toán tạo ra. Chúng đo độ chặt trong nhóm và độ tách biệt giữa các nhóm theo một định nghĩa khoảng cách.

#### Silhouette score

Với một điểm \(i\):

- \(a(i)\): khoảng cách trung bình từ \(i\) đến các điểm khác trong cùng cluster.
- \(b(i)\): khoảng cách trung bình nhỏ nhất từ \(i\) đến một cluster khác gần nhất.

Silhouette của điểm:

\[
s(i)=\frac{b(i)-a(i)}{\max(a(i),b(i))}.
\]

Silhouette trung bình là trung bình \(s(i)\) qua các điểm. Giá trị gần 1 cho thấy điểm gần cluster của mình và xa cluster khác. Gần 0 thường cho thấy điểm nằm gần ranh giới; giá trị âm gợi ý điểm có thể gần cluster khác hơn cluster được gán.

Silhouette thường nằm trong [-1, 1]. Metric này phụ thuộc vào distance metric và có thể thiên về các cluster dạng lồi, tách biệt tương đối rõ. Nó không phải tiêu chuẩn tuyệt đối cho mọi hình dạng cluster.

#### Davies–Bouldin Index (DBI)

DBI so sánh độ phân tán trong từng cluster với khoảng cách giữa các tâm cluster. Với cluster \(i,j\), một dạng tỷ số:

\[
R_{ij}=\frac{S_i+S_j}{M_{ij}},
\]

trong đó \(S_i\) là độ phân tán nội bộ của cluster \(i\), \(M_{ij}\) là khoảng cách giữa hai tâm. Với mỗi cluster lấy tỷ số lớn nhất:

\[
DBI=\frac{1}{K}\sum_{i=1}^{K}\max_{j\ne i}R_{ij}.
\]

DBI càng thấp thường càng tốt: cluster có độ phân tán nhỏ và tâm cách xa nhau. Kết quả phụ thuộc cách định nghĩa scatter và distance; DBI không so sánh công bằng mọi cấu trúc phi cầu.

#### Calinski–Harabasz Index (CH)

CH so sánh độ phân tán giữa các cluster với độ phân tán trong cluster:

\[
CH=
\frac{B_K/(K-1)}{W_K/(n-K)},
\]

trong đó \(B_K\) là between-cluster dispersion, \(W_K\) là within-cluster dispersion, \(K\) là số cluster và \(n\) là số mẫu.

CH càng cao thường cho thấy các cluster chặt và tách biệt theo hình học Euclid. Metric này thường được dùng để so sánh số cluster trong các phương pháp như K-Means, nhưng không nên xem giá trị cao là bằng chứng duy nhất rằng phân nhóm có ý nghĩa nghiệp vụ.

#### Inertia hoặc within-cluster sum of squares

Với K-Means:

\[
Inertia=\sum_{k=1}^{K}\sum_{x_i\in C_k}
\|x_i-\mu_k\|_2^2.
\]

Inertia đo tổng bình phương khoảng cách đến tâm cluster. Nó giảm hoặc không tăng khi tăng số cluster, nên không thể chọn K chỉ bằng cách lấy giá trị inertia nhỏ nhất. Elbow method tìm điểm mà mức giảm bắt đầu chậm lại, nhưng điểm khuỷu có thể không rõ.

### 3.2. External metrics

External metrics so sánh cluster được dự đoán với nhãn tham chiếu có sẵn. Nhãn này không được dùng để fit thuật toán clustering nếu mục tiêu là đánh giá unsupervised.

#### Adjusted Rand Index (ARI)

ARI đo mức đồng thuận giữa hai cách phân nhóm dựa trên các cặp điểm: hai điểm có được xếp cùng nhóm hoặc khác nhóm nhất quán không?

ARI điều chỉnh phần đồng thuận có thể xuất hiện do ngẫu nhiên:

\[
ARI=\frac{RI-\mathbb{E}[RI]}
{\max(RI)-\mathbb{E}[RI]}.
\]

ARI thường nằm trong [-1, 1]. Giá trị 1 biểu thị hai phép phân nhóm trùng khớp; gần 0 tương ứng mức đồng thuận gần ngẫu nhiên theo mô hình điều chỉnh; giá trị âm có thể thấp hơn mức ngẫu nhiên.

ARI không yêu cầu ID cluster giống nhau. Cluster 0 trong kết quả này có thể tương ứng cluster 2 trong nhãn tham chiếu mà vẫn được đánh giá đúng.

#### Normalized Mutual Information (NMI)

NMI đo lượng thông tin chung giữa nhãn cluster và nhãn tham chiếu, sau đó chuẩn hóa theo entropy:

\[
NMI(U,V)=\frac{I(U;V)}{\sqrt{H(U)H(V)}}
\]

theo một quy ước chuẩn hóa phổ biến. NMI thường nằm trong [0, 1], càng cao càng cho thấy hai cách phân nhóm chia sẻ nhiều thông tin.

Một số thư viện hỗ trợ các biến thể chuẩn hóa khác; khi báo cáo cần ghi rõ cách triển khai hoặc dùng mặc định của thư viện.

#### Homogeneity, completeness và V-measure

- Homogeneity cao khi mỗi cluster chỉ chứa mẫu của một lớp tham chiếu.
- Completeness cao khi các mẫu thuộc cùng một lớp tham chiếu được gom vào cùng cluster.
- V-measure là trung bình điều hòa của homogeneity và completeness:

\[
V=2\cdot
\frac{homogeneity\cdot completeness}
{homogeneity+completeness}.
\]

Homogeneity cao nhưng completeness thấp có thể cho thấy một lớp bị chia thành nhiều cluster nhỏ. Completeness cao nhưng homogeneity thấp có thể cho thấy nhiều lớp khác nhau bị gộp vào cùng cluster.

#### Purity và giới hạn

Purity gán mỗi cluster cho lớp chiếm đa số rồi tính tỷ lệ mẫu được gán đúng theo lớp đa số đó. Purity dễ giải thích nhưng có thể tăng khi tạo nhiều cluster, thậm chí mỗi điểm một cluster. Vì vậy không nên dùng purity một mình để chọn số cluster.

### 3.3. Chọn metric theo cấu trúc cluster

| Tình huống | Metric nên xem xét | Lưu ý |
| --- | --- | --- |
| Cluster gần cầu, khoảng cách Euclid có ý nghĩa | Silhouette, CH, DBI, inertia | Chuẩn hóa feature và chọn distance phù hợp |
| Có nhãn tham chiếu | ARI, NMI, V-measure | Không dùng nhãn tham chiếu để fit clustering |
| Số cluster khác nhau | Kết hợp internal và external metrics | Không chọn K chỉ theo inertia |
| Cluster có hình dạng phức tạp hoặc mật độ khác nhau | Silhouette với distance phù hợp, metric density-based, kiểm tra trực quan/chuyên gia | Một metric hình học có thể đánh giá bất lợi cho DBSCAN |
| Có noise/outliers | Báo riêng tỷ lệ noise và metric trên tập được quy định rõ | Nêu rõ label -1 được tính hay loại |

Với DBSCAN, mẫu bị gán nhãn noise thường có label -1. Nếu loại noise khi tính metric, cần báo tỷ lệ noise và lý do. Nếu coi noise như một cluster, metric có thể thay đổi đáng kể và không phải lúc nào cũng có ý nghĩa.

### 3.4. Ví dụ diễn giải clustering

Giả sử hai cấu hình K-Means cho kết quả:

| K | Inertia | Silhouette | ARI với nhãn tham chiếu |
| ---: | ---: | ---: | ---: |
| 2 | 1.250 | 0,42 | 0,51 |
| 3 | 820 | 0,48 | 0,68 |
| 4 | 610 | 0,39 | 0,55 |

Inertia giảm khi K tăng, như dự kiến. Trong ví dụ, K=3 có silhouette và ARI cao nhất trong các phương án. Đây là bằng chứng hỗ trợ chọn K=3 cho mục tiêu và dữ liệu đang xét, nhưng vẫn cần xem kích thước cluster, tính ổn định và ý nghĩa nghiệp vụ.

## 4. Metric cho anomaly detection

Anomaly detection tìm các mẫu hiếm, bất thường hoặc khác với hành vi thông thường. Có thể có nhãn đầy đủ, nhãn một phần hoặc không có nhãn.

### 4.1. Anomaly score và threshold

Nhiều thuật toán tạo anomaly score liên tục thay vì quyết định nhị phân. Cần thống nhất chiều score:

- Score cao nghĩa là bất thường hơn; hoặc
- Score thấp nghĩa là bất thường hơn.

Sau đó chọn threshold \(\tau\):

\[
\hat y_i=
\begin{cases}
1,&score_i\geq\tau,\\
0,&score_i<\tau.
\end{cases}
\]

Quy ước nhãn 1 là anomaly. Nếu thư viện trả về decision score cao cho mẫu bình thường, cần đổi dấu hoặc chuyển đổi để nhất quán trước khi tính metric.

### 4.2. Confusion matrix

Khi có nhãn:

| | Thực tế anomaly | Thực tế normal |
| --- | ---: | ---: |
| Dự đoán anomaly | True Positive (TP) | False Positive (FP) |
| Dự đoán normal | False Negative (FN) | True Negative (TN) |

- TP: phát hiện đúng bất thường.
- FP: cảnh báo nhầm mẫu bình thường.
- FN: bỏ sót bất thường.
- TN: nhận diện đúng mẫu bình thường.

### 4.3. Precision, Recall và F1

\[
Precision=\frac{TP}{TP+FP},
\qquad
Recall=\frac{TP}{TP+FN}.
\]

Precision đo tỷ lệ cảnh báo đúng trong số cảnh báo phát ra. Recall đo tỷ lệ anomaly thật được phát hiện.

F1 là trung bình điều hòa:

\[
F1=2\cdot
\frac{Precision\cdot Recall}
{Precision+Recall}.
\]

Precision cao có thể giảm khối lượng điều tra nhưng bỏ sót nhiều anomaly. Recall cao có thể phát hiện nhiều sự cố hơn nhưng tạo nhiều false alarms. F1 cân bằng hai đại lượng, song không phản ánh trực tiếp chi phí khác nhau giữa FP và FN.

### 4.4. Vì sao accuracy dễ gây hiểu nhầm?

Giả sử có 10.000 giao dịch, chỉ 50 giao dịch gian lận. Một mô hình luôn dự đoán normal sẽ có:

\[
Accuracy=\frac{9950}{10000}=99{,}5\%.
\]

Nhưng recall của lớp anomaly bằng 0. Mô hình không phát hiện được giao dịch gian lận nào.

Với lớp anomaly hiếm, không nên dùng accuracy làm metric chính. Hãy xem precision, recall, PR-AUC, confusion matrix và số cảnh báo thực tế.

### 4.5. ROC-AUC

ROC curve biểu diễn:

\[
TPR=\frac{TP}{TP+FN}
\quad\text{theo}\quad
FPR=\frac{FP}{FP+TN}.
\]

ROC-AUC đo khả năng xếp anomaly cao hơn normal trên nhiều threshold. Giá trị 1 là phân biệt hoàn hảo; 0,5 tương ứng mức ngẫu nhiên trong trường hợp nhị phân thông thường.

Khi normal áp đảo, FPR có thể rất nhỏ ngay cả khi số false positives tuyệt đối lớn. Ví dụ FPR 1% trên 100.000 mẫu normal vẫn tạo 1.000 cảnh báo sai. Vì vậy ROC-AUC có thể trông tốt trong khi hệ thống vận hành không chịu nổi số cảnh báo.

### 4.6. Precision–Recall curve, Average Precision và PR-AUC

Precision–Recall curve thể hiện precision theo recall khi thay đổi threshold. Average Precision (AP) tổng hợp đường PR theo một quy ước tính diện tích/thứ tự recall của thư viện:

\[
AP=\sum_n(R_n-R_{n-1})P_n.
\]

PR-AUC thường được dùng như tên gọi chung cho diện tích dưới đường Precision–Recall, nhưng cách tính diện tích số có thể khác Average Precision. Khi báo cáo, ghi rõ dùng average precision hay trapezoidal PR-AUC.

PR metric thường hữu ích hơn ROC-AUC khi lớp anomaly rất hiếm vì tập trung vào chất lượng các dự đoán dương. Baseline AP của bộ phân loại ngẫu nhiên thường xấp xỉ prevalence của lớp dương, nên cần báo tỷ lệ anomaly để diễn giải.

### 4.7. Precision@K và Recall@K cho anomaly score

Nếu đội vận hành chỉ kiểm tra K cảnh báo có score cao nhất, có thể đánh giá:

\[
Precision@K=
\frac{\text{số anomaly thật trong top }K}{K}.
\]

\[
Recall@K=
\frac{\text{số anomaly thật trong top }K}
{\text{tổng số anomaly thật}}.
\]

Metric top-K phù hợp khi năng lực điều tra có giới hạn. K nên phản ánh số cảnh báo mà quy trình thực tế có thể xử lý, không chọn sau khi xem test.

### 4.8. Khi chưa có nhãn anomaly

Không có ground truth thì không thể tính precision, recall, F1 hoặc ROC-AUC một cách đáng tin cậy. Có thể dùng các cách đánh giá hỗ trợ:

- Chuyên gia xem xét mẫu có score cao.
- Kiểm tra tỷ lệ cảnh báo theo thời gian, nhóm hoặc thiết bị.
- Kiểm tra tính ổn định của top anomalies qua nhiều lần fit.
- Tạo anomaly tổng hợp có cơ sở miền để kiểm tra khả năng phát hiện, nhưng không xem kết quả synthetic là đại diện đầy đủ cho anomaly thật.
- Dùng phản hồi điều tra và nhãn đến muộn để xây dựng tập đánh giá theo thời gian.

Các phương pháp này cung cấp bằng chứng từng phần; không thay thế được một tập nhãn thực tế đại diện.

### 4.9. Anomaly detection cho chuỗi thời gian

Với anomaly theo thời gian, ngoài precision/recall theo điểm, có thể cần:

- Detection delay: thời gian từ lúc bất thường bắt đầu đến lúc hệ thống cảnh báo.
- Event-level recall: tỷ lệ sự kiện bất thường được phát hiện.
- False alarms per day/week: số cảnh báo sai trong một khoảng vận hành.
- Duration hoặc overlap: mức độ cảnh báo bao phủ khoảng bất thường.

Một sự kiện kéo dài 20 phút có thể tạo 20 điểm bất thường liên tiếp. Nếu chỉ tính từng điểm, metric có thể phạt hoặc thưởng khác với cách đội vận hành đánh giá một sự cố. Một số benchmark dùng point adjustment, tức coi một phát hiện trong đoạn bất thường là phát hiện cả đoạn; cách này có thể làm điểm số lạc quan và cần được nêu rõ, không áp dụng âm thầm.

## 5. Chọn metric theo chi phí sai lầm

### 5.1. Chi phí false positive và false negative

Trong anomaly detection:

- FP gây tốn thời gian điều tra, làm phiền người vận hành hoặc khóa nhầm giao dịch.
- FN có thể bỏ lọt gian lận, lỗi máy hoặc sự cố an toàn.

Nếu chi phí FN cao, cần ưu tiên recall và có thể chấp nhận nhiều cảnh báo hơn. Nếu chi phí điều tra cao, precision hoặc precision@K có thể quan trọng hơn.

Có thể mô hình hóa chi phí kỳ vọng:

\[
Cost=C_{FP}\cdot FP+C_{FN}\cdot FN.
\]

Threshold có thể được chọn để giảm cost trên validation, với điều kiện chi phí và phân phối validation đại diện cho tình huống triển khai.

### 5.2. Threshold phải được chọn trên validation

Quy trình đúng:

1. Fit mô hình trên train.
2. Tính score trên validation.
3. Chọn threshold theo metric hoặc chi phí nghiệp vụ.
4. Chốt threshold và mô hình.
5. Đánh giá trên test một lần.

Không chọn threshold bằng cách thử nhiều ngưỡng trên test rồi báo metric tốt nhất trên chính test đó như kết quả độc lập.

### 5.3. Metric theo năng lực vận hành

Một hệ thống có thể không cần tối đa hóa F1 nếu đội điều tra chỉ xử lý được 100 cảnh báo mỗi ngày. Khi đó, hãy báo:

- Precision@100 mỗi ngày.
- Tổng số cảnh báo.
- Số anomaly bị bỏ sót trong top 100.
- Detection delay.
- Chi phí điều tra ước tính.

Metric nên mô tả quyết định thực tế, không chỉ thuận tiện cho thư viện.

## 6. Thực hành Python: ranking

### 6.1. Tính Precision@K, Recall@K và AP cho một query

~~~python
import numpy as np

def ranking_metrics(relevance, k):
    relevance = np.asarray(relevance, dtype=int)
    top_k = relevance[:k]
    total_relevant = int(relevance.sum())

    precision_at_k = top_k.sum() / k if k > 0 else 0.0
    recall_at_k = (
        top_k.sum() / total_relevant
        if total_relevant > 0 else 0.0
    )

    hit_positions = np.flatnonzero(relevance) + 1
    if len(hit_positions) == 0:
        average_precision = 0.0
        reciprocal_rank = 0.0
    else:
        precision_at_hits = [
            relevance[:rank].sum() / rank
            for rank in hit_positions
        ]
        average_precision = (
            sum(precision_at_hits) / total_relevant
        )
        reciprocal_rank = 1.0 / hit_positions[0]

    return {
        "precision_at_k": precision_at_k,
        "recall_at_k": recall_at_k,
        "average_precision": average_precision,
        "reciprocal_rank": reciprocal_rank,
    }

relevance = [1, 0, 1, 1, 1]
print(ranking_metrics(relevance, k=3))
~~~

Hàm trên giả định relevance nhị phân, danh sách đã được sắp xếp từ rank cao xuống thấp và ground truth chứa đúng các positive cần tìm. Nếu candidate set bị thiếu positive, Recall và AP sẽ bị ảnh hưởng.

### 6.2. Tính NDCG với scikit-learn

~~~python
import numpy as np
from sklearn.metrics import ndcg_score

# Một hàng cho một query, mỗi cột là một candidate.
y_true = 2 ** np.array([[3, 0, 2, 1]]) - 1
y_score = np.array([[0.9, 0.2, 0.8, 0.5]])

# scikit-learn dung y_true nhu gain; chuyen relevance sang 2**rel - 1
# de khop quy uoc gain cua cong thuc DCG o tren.
score = ndcg_score(y_true, y_score, k=3)
print("NDCG@3:", score)
~~~

Trong ví dụ, y_true đã được chuyển từ relevance sang gain \(2^{rel}-1\), vì scikit-learn dùng trực tiếp các giá trị y_true làm gain trong DCG; y_score là score do mô hình tạo ra. Các cột phải tương ứng cùng candidate trong hai ma trận. Với nhiều query, mỗi hàng là một query và các query cần có cùng cách biểu diễn candidate hoặc được xử lý riêng theo nhóm.

## 7. Thực hành Python: clustering

### 7.1. Tính internal metrics

~~~python
from sklearn.cluster import KMeans
from sklearn.metrics import (
    silhouette_score,
    davies_bouldin_score,
    calinski_harabasz_score,
)
from sklearn.preprocessing import StandardScaler

# X là ma trận đặc trưng số đã được kiểm tra và làm sạch.
X_scaled = StandardScaler().fit_transform(X)

clusterer = KMeans(
    n_clusters=3,
    n_init=10,
    random_state=42,
)
cluster_labels = clusterer.fit_predict(X_scaled)

silhouette = silhouette_score(X_scaled, cluster_labels)
dbi = davies_bouldin_score(X_scaled, cluster_labels)
ch = calinski_harabasz_score(X_scaled, cluster_labels)

print("Silhouette:", silhouette)
print("Davies-Bouldin:", dbi)
print("Calinski-Harabasz:", ch)
~~~

Trong pipeline đánh giá có holdout, scaler phải được fit trên phần dữ liệu phát triển rồi transform tập đánh giá. Ví dụ trên minh họa metric trên cùng tập dùng để clustering; nó không phải ước lượng khả năng khái quát hóa sang dữ liệu mới.

Silhouette cần ít nhất hai cluster và ít hơn số mẫu; Davies–Bouldin và Calinski–Harabasz cũng cần từ hai cluster trở lên. Nếu thuật toán tạo một cluster duy nhất hoặc mỗi điểm thành một cluster riêng, các metric này không xác định hoặc không có ý nghĩa để so sánh.

### 7.2. So sánh với nhãn tham chiếu

~~~python
from sklearn.metrics import (
    adjusted_rand_score,
    normalized_mutual_info_score,
    homogeneity_score,
    completeness_score,
    v_measure_score,
)

# y_reference chỉ dùng để đánh giá, không đưa vào KMeans.fit.
ari = adjusted_rand_score(y_reference, cluster_labels)
nmi = normalized_mutual_info_score(
    y_reference,
    cluster_labels,
)
homogeneity = homogeneity_score(
    y_reference,
    cluster_labels,
)
completeness = completeness_score(
    y_reference,
    cluster_labels,
)
v_measure = v_measure_score(
    y_reference,
    cluster_labels,
)

print({
    "ARI": ari,
    "NMI": nmi,
    "homogeneity": homogeneity,
    "completeness": completeness,
    "V_measure": v_measure,
})
~~~

Nhãn tham chiếu có thể không trùng với cấu trúc tự nhiên mà clustering tìm ra. External metrics đo mức khớp với cách phân loại tham chiếu cụ thể, không tự chứng minh cluster có ích cho mọi mục tiêu.

## 8. Thực hành Python: anomaly detection

### 8.1. Tạo anomaly score

Ví dụ dùng Isolation Forest. Trong scikit-learn, decision_function lớn hơn thường biểu thị mẫu bình thường hơn; đổi dấu để anomaly score cao nghĩa là bất thường hơn:

~~~python
from sklearn.ensemble import IsolationForest

detector = IsolationForest(
    contamination="auto",
    random_state=42,
)
detector.fit(X_train)

anomaly_score = -detector.decision_function(X_test)
~~~

Isolation Forest có thể được fit trên dữ liệu train không cần nhãn. Nếu train chứa nhiều anomaly hoặc phân phối train thay đổi, score và threshold vẫn cần được kiểm tra. Tham số contamination không thay thế việc chọn threshold theo yêu cầu vận hành.

### 8.2. Đánh giá khi có nhãn

Giả sử y_test dùng 1 cho anomaly và 0 cho normal:

~~~python
from sklearn.metrics import (
    average_precision_score,
    roc_auc_score,
    precision_recall_curve,
    precision_score,
    recall_score,
    f1_score,
)

ap = average_precision_score(y_test, anomaly_score)
roc_auc = roc_auc_score(y_test, anomaly_score)

precision_curve, recall_curve, thresholds = (
    precision_recall_curve(y_test, anomaly_score)
)

print("Average Precision:", ap)
print("ROC-AUC:", roc_auc)
~~~

Average Precision và ROC-AUC đánh giá thứ tự score trên nhiều threshold. Chúng không yêu cầu chọn một threshold cụ thể, nhưng không cho biết trực tiếp số cảnh báo ở ngưỡng vận hành.

### 8.3. Chọn threshold bằng validation

~~~python
import numpy as np
from sklearn.metrics import precision_recall_curve

valid_score = -detector.decision_function(X_valid)
p, r, thresholds = precision_recall_curve(
    y_valid,
    valid_score,
)

f1_values = (
    2 * p[:-1] * r[:-1]
    / np.maximum(p[:-1] + r[:-1], 1e-12)
)
best_index = int(np.argmax(f1_values))
threshold = thresholds[best_index]

test_prediction = (anomaly_score >= threshold).astype(int)
test_precision = precision_score(
    y_test,
    test_prediction,
    zero_division=0,
)
test_recall = recall_score(
    y_test,
    test_prediction,
    zero_division=0,
)
test_f1 = f1_score(
    y_test,
    test_prediction,
    zero_division=0,
)

print("Selected threshold:", threshold)
print("Test precision:", test_precision)
print("Test recall:", test_recall)
print("Test F1:", test_f1)
~~~

Threshold được chọn bằng validation, sau đó áp dụng nguyên trạng lên test. Nếu chi phí FP và FN khác nhau, thay tiêu chí tối đa F1 bằng expected cost hoặc một constraint như recall tối thiểu và precision mục tiêu.

## 9. Các lỗi đánh giá thường gặp

1. **Chỉ báo một metric:** Precision@K cao không có nghĩa Recall@K cao; silhouette tốt không đảm bảo cluster có ý nghĩa; ROC-AUC cao không đảm bảo số false alarms chấp nhận được.
2. **Gộp query trong ranking:** làm mất cấu trúc danh sách và trọng số theo query.
3. **Candidate set không thực tế:** đánh giá ranking trên một tập candidate dễ hơn production.
4. **Dùng nhãn tham chiếu để fit clustering:** biến đánh giá external thành học có giám sát mà không công bố.
5. **Chỉ dùng inertia để chọn K:** inertia giảm khi tăng số cluster.
6. **Không nêu cách xử lý noise:** kết quả clustering có thể đổi mạnh tùy cách tính label -1.
7. **Dùng accuracy cho anomaly hiếm:** mô hình dự đoán toàn normal vẫn có accuracy rất cao.
8. **Chọn threshold trên test:** làm test tham gia model selection.
9. **Bỏ qua prevalence:** AP/PR metric phụ thuộc tỷ lệ lớp dương và cần được đọc cùng prevalence.
10. **Không mô phỏng thời gian:** nhãn anomaly thường đến muộn; chia ngẫu nhiên có thể đưa thông tin tương lai vào train.
11. **Dùng nhãn chưa đầy đủ như ground truth hoàn hảo:** trường hợp chưa điều tra không nhất thiết là normal.
12. **Không báo chi phí vận hành:** một metric tốt vẫn có thể tạo quá nhiều cảnh báo cho năng lực xử lý thực tế.

## 10. Quy trình chọn và báo cáo metric

~~~mermaid
flowchart TD
    A["Xác định quyết định mà mô hình hỗ trợ"] --> B{"Loại bài toán"}
    B -->|Ranking| C["Chọn metric theo top-K, thứ tự và relevance"]
    B -->|Clustering| D["Chọn internal và/hoặc external metrics"]
    B -->|Anomaly detection| E["Chọn score metric, threshold metric và chi phí"]
    C --> F["Thiết kế split theo query, user và thời gian"]
    D --> G["Chọn distance, scaling và cách xử lý noise"]
    E --> H["Kiểm tra prevalence, nhãn và năng lực cảnh báo"]
    F --> I["Đánh giá validation"]
    G --> I
    H --> I
    I --> J["Chốt metric, threshold và cấu hình"]
    J --> K["Đánh giá test độc lập"]
    K --> L["Báo cáo metric cùng giới hạn và chi phí"]
~~~

Checklist:

1. Metric có phản ánh quyết định thực tế của người dùng không?
2. Ranking có được tính riêng theo query và đúng candidate set không?
3. K trong top-K có khớp vị trí hiển thị hoặc năng lực xử lý không?
4. Clustering có dùng đúng distance và scaling không?
5. External labels có được giữ ngoài quá trình fit clustering không?
6. Noise cluster được xử lý và báo cáo rõ không?
7. Anomaly score đã được thống nhất chiều chưa?
8. Prevalence và mức độ đầy đủ của nhãn anomaly đã được nêu chưa?
9. Threshold được chọn trên validation thay vì test chưa?
10. Đã báo cả metric tổng hợp và số lượng cảnh báo/lỗi thực tế chưa?

## 11. Bài tập tự luyện

Hãy tự giải trước khi xem phần tự đối chiếu.

### Bài 1 — Ranking top-K

Một query có 10 tài liệu liên quan. Trong top 5, hệ thống trả về 3 tài liệu liên quan.

a. Tính Precision@5.

b. Tính Recall@5.

c. Nếu kết quả liên quan đầu tiên ở vị trí 2, reciprocal rank là bao nhiêu?

### Bài 2 — MAP và NDCG

Một danh sách có relevance nhị phân [1, 0, 1, 1].

a. Tính precision tại từng vị trí liên quan.

b. Tính AP nếu ground truth có đúng 3 tài liệu liên quan.

c. Nêu một trường hợp nên dùng NDCG thay cho AP.

### Bài 3 — Chọn metric clustering

Hai cấu hình K-Means có kết quả:

- K=2: silhouette 0,40; inertia 1.000.
- K=3: silhouette 0,47; inertia 700.

a. Cấu hình nào có silhouette tốt hơn?

b. Vì sao không thể kết luận K=3 tốt chỉ vì inertia thấp hơn?

c. Nếu có nhãn tham chiếu, nêu hai external metrics.

### Bài 4 — Anomaly hiếm

Một tập test có 20.000 mẫu, trong đó 40 anomaly. Mô hình phát hiện đúng 30 anomaly và tạo 90 false positives.

a. Tính precision.

b. Tính recall.

c. Tính accuracy.

d. Vì sao accuracy không nên là metric chính trong ví dụ này?

### Bài 5 — Chọn threshold

Một mô hình anomaly tạo score cao hơn cho mẫu bất thường. Nhóm phát triển thử nhiều threshold và chọn threshold có F1 cao nhất trên test.

a. Có vấn đề gì trong quy trình này?

b. Nên chọn threshold trên tập nào?

c. Nếu đội vận hành chỉ xem được 50 cảnh báo mỗi ngày, metric nào nên được xem xét?

### Bài 6 — Không có nhãn anomaly

Một hệ thống phát hiện lỗi máy chưa có nhãn đầy đủ. Các cảnh báo được kỹ thuật viên xem xét dần theo thời gian.

a. Có thể tính ROC-AUC đáng tin cậy ngay không?

b. Nêu ba cách đánh giá tạm thời khi nhãn chưa đầy đủ.

c. Vì sao cần giữ thời điểm phát cảnh báo và thời điểm xác nhận lỗi?

### Gợi ý tự đối chiếu

**Bài 1.** a. \(3/5=0{,}6\). b. \(3/10=0{,}3\). c. \(RR=1/2=0{,}5\).

**Bài 2.** a. Các vị trí liên quan là 1, 3, 4; precision tương ứng là 1, 2/3, 3/4. b. \(AP=(1+2/3+3/4)/3\approx0{,}806\). c. Khi relevance có nhiều mức, cần phân biệt kết quả rất hữu ích với kết quả chỉ hữu ích một phần.

**Bài 3.** a. K=3 có silhouette 0,47 cao hơn 0,40. b. Inertia thường giảm khi K tăng; cần xem thêm silhouette, kích thước nhóm, độ ổn định và ý nghĩa nghiệp vụ. c. ARI và NMI hoặc V-measure.

**Bài 4.** a. \(Precision=30/(30+90)=0{,}25\). b. \(Recall=30/40=0{,}75\). c. Có 19.870 TN, nên \(Accuracy=(19.870+30)/20.000=0{,}995=99{,}5\%\). d. Accuracy rất cao dù precision chỉ 25%, tức phần lớn cảnh báo là sai.

**Bài 5.** a. Test đã bị dùng để chọn threshold nên không còn độc lập. b. Validation. c. Precision@50, số anomaly thật trong top 50 và số cảnh báo sai trong top 50.

**Bài 6.** a. Không, vì chưa có nhãn đầy đủ và đáng tin cho cả positive lẫn negative. b. Expert review top anomalies, kiểm tra stability của top-K, synthetic anomaly có cơ sở miền, theo dõi cảnh báo theo thời gian và thu thập nhãn xác nhận. c. Cần tính detection delay và bảo đảm không dùng xác nhận tương lai để giả lập thông tin có sẵn tại thời điểm cảnh báo.

## Tổng kết

Ranking đo chất lượng thứ tự kết quả bằng Precision@K, Recall@K, Hit Rate, MRR, MAP và NDCG; metric phải được tính theo query và candidate set phù hợp. Clustering dùng internal metrics như Silhouette, Davies–Bouldin, Calinski–Harabasz và inertia khi không có nhãn, hoặc external metrics như ARI, NMI và V-measure khi có nhãn tham chiếu. Anomaly detection cần xem precision, recall, F1, ROC-AUC, Average Precision/PR-AUC và metric top-K theo năng lực vận hành; accuracy thường gây hiểu nhầm khi anomaly hiếm. Với cả ba bài toán, phải chọn metric theo mục tiêu, giữ cấu trúc dữ liệu khi chia tập, chọn threshold trên validation và báo cáo giới hạn cùng chi phí sai lầm.
