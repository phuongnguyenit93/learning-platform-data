# Diễn giải cụm theo bối cảnh và tránh xem cụm như nhãn sự thật

Trong chương **Phân cụm** của học phần **AI_MACHINE_LEARNING**, thuật toán clustering nhóm những quan sát có đặc điểm tương tự theo một biểu diễn dữ liệu và một tiêu chí khoảng cách hoặc mật độ. Kết quả thường là một tập cluster ID, centroid, medoid hoặc xác suất thuộc cụm. Những kết quả này giúp khám phá cấu trúc dữ liệu, nhưng **cluster ID không phải nhãn sự thật về bản chất của một người, khách hàng hay đối tượng**.

Một cụm có thể được gọi là “nhóm khách hàng mua thường xuyên” nếu dữ liệu và bối cảnh hỗ trợ cách mô tả đó. Nhưng thuật toán không chứng minh mọi thành viên có cùng động cơ, không giải thích nguyên nhân khiến họ giống nhau và cũng không đảm bảo nhóm sẽ tồn tại ổn định trong tương lai. Tên cụm là cách con người diễn giải một kết quả toán học, cần dựa trên bằng chứng và kiến thức miền.

Bài học này trình bày cách xây dựng hồ sơ cụm (*cluster profile*), so sánh cụm với toàn bộ quần thể, kiểm tra chất lượng và độ ổn định, kết hợp đánh giá định lượng với xác nhận nghiệp vụ. Ta cũng xem xét các rủi ro khi gán tên, khái quát hóa hoặc dùng cụm làm căn cứ ra quyết định.

Học phần **AI_MACHINE_LEARNING** hướng đến việc chuyển bài toán thực tế thành bài toán tìm kiếm, suy luận hoặc học máy; chuẩn bị dữ liệu, xây dựng đặc trưng, huấn luyện và so sánh mô hình học máy cổ điển, phân tích sai số và khả năng khái quát hóa. Bài học giúp người học diễn giải kết quả phân cụm trong đúng bối cảnh, nhận biết giới hạn của thuật toán và biến kết quả khám phá thành giả thuyết có thể kiểm chứng.

Sau bài học, bạn có thể:

1. Giải thích cluster ID là kết quả phân nhóm theo mô hình, không phải nhãn chân lý.
2. Xây dựng cluster profile bằng trung bình, trung vị, phân vị, tỷ lệ và phân phối.
3. So sánh từng cụm với toàn bộ dữ liệu và với các cụm khác.
4. Diễn giải kết quả theo thuật toán, metric, feature và preprocessing đã dùng.
5. Phân biệt mô tả thống kê, giả thuyết nghiệp vụ và kết luận nhân quả.
6. Kiểm tra chất lượng, độ ổn định, độ chồng lấn và các quan sát ngoại lệ.
7. Đặt tên cụm trung lập, có bằng chứng và tránh gán nhãn mang tính định kiến.
8. Dùng Python để tạo hồ sơ cụm, trực quan hóa và đánh giá kết quả một cách có kiểm soát.

## 1. Cụm là gì và không phải là gì?

Clustering là nhóm các quan sát dựa trên mức độ tương tự theo một biểu diễn và thuật toán cụ thể. Với dữ liệu gồm $N$ quan sát, thuật toán có thể tạo phân hoạch:

$$
\mathcal C=\{C_1,C_2,\ldots,C_K\},
$$

trong đó mỗi $C_k$ là một tập quan sát được gán vào cùng một cụm trong cách phân cụm cứng (*hard clustering*).

### 1.1. Cluster ID chỉ là mã định danh

Các giá trị 0, 1, 2 do K-means trả về chỉ là mã cụm. Nếu huấn luyện lại trên cùng dữ liệu với seed khác, thuật toán có thể đổi tên cụm: nhóm trước đây mang ID 0 có thể trở thành ID 2 mà cấu trúc phân nhóm gần như không đổi.

Vì vậy:

- Không diễn giải cluster 0 là “tốt hơn” cluster 1.
- Không xem ID lớn hơn là mức độ cao hơn.
- Không so sánh trực tiếp ID giữa hai lần fit nếu chưa đối chiếu thành viên hoặc hồ sơ.
- Khi lưu kết quả, nên gắn cluster ID với phiên bản mô hình, dữ liệu và cấu hình.

Cluster ID giống khóa kỹ thuật của một kết quả phân nhóm; nó không có ý nghĩa thứ bậc tự nhiên.

### 1.2. Cụm phụ thuộc vào cách mô hình hóa

Một thuật toán không tìm ra “nhóm thật duy nhất” ẩn sẵn trong dữ liệu. Nó tìm cấu trúc phù hợp với:

- Các feature được chọn.
- Cách xử lý missing, ngoại lệ và giá trị cực lớn.
- Phép chuẩn hóa hoặc biến đổi.
- Khoảng cách hoặc độ đo tương tự.
- Thuật toán và hyperparameter.
- Số cụm hoặc tiêu chí dừng.
- Tập quan sát được đưa vào phân tích.

Thay đổi một trong các yếu tố này có thể tạo ra kết quả khác. Hai thuật toán có thể chia cùng dữ liệu thành các cụm khác nhau mà không có nghĩa một kết quả chắc chắn sai.

### 1.3. Cụm không phải nhãn phân loại có sẵn

Trong supervised learning, nhãn thường được xác định từ một quy tắc, chuyên gia hoặc kết quả quan sát. Trong clustering, thuật toán tạo nhóm mà không cần nhãn mục tiêu trong quá trình học.

Nếu sau đó con người đặt tên:

- “Khách hàng mua thường xuyên”
- “Người dùng ít tương tác”
- “Thiết bị có tải cao”

thì đây là **nhãn mô tả do người phân tích gán sau khi xem hồ sơ cụm**. Nó không phải ground truth được thuật toán phát hiện. Tên gọi cần phản ánh đặc điểm quan sát được và phạm vi dữ liệu đã phân tích.

### 1.4. Cụm không giải thích nguyên nhân

Nếu một cụm có giá trị chi tiêu trung bình cao và tần suất mua lớn, ta có thể mô tả hai đặc điểm này cùng xuất hiện trong nhóm. Không thể kết luận tần suất mua cao gây ra chi tiêu cao, hoặc thành viên có cùng động cơ mua hàng.

Clustering mô tả sự tương đồng trong dữ liệu quan sát. Kết luận nhân quả cần thiết kế nghiên cứu và giả định nhân quả riêng.

## 2. Bắt đầu diễn giải từ câu hỏi nghiệp vụ

Trước khi nhìn vào centroid hoặc biểu đồ, hãy xác định vì sao cần phân cụm và kết quả sẽ được sử dụng như thế nào.

### 2.1. Xác định đơn vị phân tích

Một hàng dữ liệu có thể đại diện cho:

- Một khách hàng trong một khoảng thời gian.
- Một phiên truy cập.
- Một sản phẩm.
- Một giao dịch.
- Một thiết bị trong một ngày.
- Một khu vực hoặc chi nhánh.

Nếu không xác định rõ đơn vị, tên cụm có thể gây hiểu nhầm. Ví dụ, cụm được tạo từ các **phiên truy cập** không nhất thiết mô tả tính cách hay hành vi lâu dài của **người dùng**.

### 2.2. Xác định mục tiêu sử dụng

Một số mục tiêu thường gặp:

| Mục tiêu | Câu hỏi cần trả lời |
| --- | --- |
| Khám phá dữ liệu | Có những kiểu quan sát nào nổi bật? |
| Phân khúc | Các nhóm có hồ sơ khác nhau ở đặc điểm nào? |
| Vận hành | Nhóm nào cần quy trình phục vụ hoặc giám sát khác? |
| Phát hiện bất thường | Quan sát nào không phù hợp với nhóm đông hoặc cấu trúc đã biết? |
| Tạo feature | Cụm có giúp mô hình downstream cải thiện không? |
| Theo dõi thay đổi | Thành phần và hồ sơ nhóm biến đổi theo thời gian ra sao? |

Không phải mục tiêu nào cũng cần tên cụm. Trong một số bài toán, việc biết cấu trúc và ngoại lệ là đủ; đặt tên hấp dẫn nhưng không có ích có thể làm người dùng hiểu quá mức kết quả.

### 2.3. Viết trước giả thuyết và tiêu chí hữu ích

Ví dụ mục tiêu phân khúc khách hàng:

- Giả thuyết: có các nhóm khác nhau về tần suất mua và giá trị đơn hàng.
- Đơn vị: khách hàng trong 90 ngày gần nhất.
- Feature phân cụm: số đơn, giá trị đơn trung vị, số ngày từ lần mua gần nhất.
- Feature kiểm tra sau phân cụm: tỷ lệ phản hồi chiến dịch trong tháng kế tiếp.
- Tiêu chí hữu ích: hồ sơ nhóm ổn định, có quy mô đủ lớn và giúp thử nghiệm chính sách phục vụ.

Tách feature dùng để tạo cụm và biến dùng để kiểm tra sau đó giúp tránh việc chỉ diễn giải lại đúng những gì thuật toán đã tối ưu. Biến kiểm tra sau phân cụm cũng phải sẵn có và hợp lệ theo thời điểm; không dùng kết quả tương lai nếu đang mô tả trạng thái tại một mốc lịch sử.

## 3. Xây dựng cluster profile

Cluster profile là bản tóm tắt đặc điểm của các quan sát trong từng cụm. Nó giúp chuyển cluster ID thành thông tin có thể đọc và kiểm tra.

### 3.1. Quy mô và tỷ trọng

Với cụm $C_k$ có $n_k$ quan sát trong tổng $N$:

$$
Size(C_k)=n_k,
\qquad
Share(C_k)=\frac{n_k}{N}.
$$

Luôn báo cáo cả số lượng và tỷ lệ. Một cụm chiếm 2% có thể là nhóm nhỏ đáng chú ý nếu số mẫu tuyệt đối lớn; một cụm có 20 quan sát trong tập 500 mẫu có thể quá nhỏ để suy rộng thành phân khúc ổn định.

### 3.2. Trung bình và trung vị

Với feature số $x_j$, có thể tính:

$$
\bar x_{kj}=\frac{1}{n_k}\sum_{i\in C_k}x_{ij},
\qquad
Median_{kj}=median\{x_{ij}:i\in C_k\}.
$$

Mean hữu ích khi phân phối tương đối cân đối và không có ngoại lệ quá mạnh. Median thường bền vững hơn với phân phối lệch hoặc có giá trị cực lớn.

Ví dụ, một cụm có chi tiêu trung bình 8 triệu nhưng trung vị 2 triệu có thể chứa một số ít quan sát chi tiêu rất cao. Chỉ báo mean sẽ che khuất phần lớn thành viên có chi tiêu thấp hơn.

### 3.3. Phân vị và độ phân tán

Ngoài mean/median, nên xem:

- Q1 (phân vị 25%).
- Q3 (phân vị 75%).
- IQR = Q3 − Q1.
- Độ lệch chuẩn hoặc MAD.
- Min/max sau khi kiểm tra ngoại lệ.

Hai cụm có cùng mean vẫn có thể khác nhau rõ về độ phân tán. Một cụm đồng nhất và một cụm rất rộng không nên được mô tả như nhau chỉ vì trung bình giống nhau.

### 3.4. Feature phân loại

Với feature phân loại, có thể tính:

- Tỷ lệ từng category trong cụm.
- Category phổ biến nhất và tỷ lệ của nó.
- Số category khác nhau.
- Tỷ lệ missing hoặc “unknown”.

Ví dụ, trong một cụm, 70% giao dịch thuộc kênh online; cách mô tả chính xác là “cụm có tỷ lệ giao dịch online cao trong dữ liệu quan sát”. Không nên suy ra tất cả thành viên chỉ sử dụng online.

### 3.5. So sánh với toàn bộ dữ liệu

Chỉ xem giá trị bên trong cụm thường không đủ. Cần đặt profile cạnh baseline toàn bộ quần thể:

| Feature | Toàn bộ dữ liệu | Cụm A | Cụm B |
| --- | ---: | ---: | ---: |
| Số đơn trung vị | 4 | 9 | 2 |
| Giá trị đơn trung vị | 450 nghìn | 700 nghìn | 300 nghìn |
| Số ngày từ lần mua gần nhất | 18 | 7 | 35 |

Các số liệu giả định. So sánh này giúp nhận ra Cụm A có số đơn và giá trị đơn cao hơn baseline, đồng thời lần mua gần nhất gần hơn. Cụm B có tần suất thấp hơn và thời gian từ lần mua gần nhất dài hơn.

### 3.6. Chênh lệch chuẩn hóa

Khi feature có đơn vị khác nhau, có thể mô tả chênh lệch mean theo độ lệch chuẩn toàn bộ dữ liệu:

$$
z_{kj}=\frac{\bar x_{kj}-\bar x_j}{s_j},
$$

trong đó $\bar x_j$ và $s_j$ là mean và standard deviation của feature $j$ trên toàn bộ tập dùng để lập profile.

Giá trị $z_{kj}>0$ nghĩa là mean cụm cao hơn baseline theo đơn vị độ lệch chuẩn; giá trị âm nghĩa là thấp hơn. Đây là thước đo mô tả tương đối, không phải kiểm định ý nghĩa thống kê và không cho biết nguyên nhân.

Nếu phân phối lệch mạnh hoặc có ngoại lệ, z-score có thể bị chi phối. Có thể dùng median, IQR hoặc robust scaling để mô tả chênh lệch.

### 3.7. Không chỉ nhìn feature đã dùng để phân cụm

Nên có hai nhóm hồ sơ:

1. **Clustering features:** những feature đã trực tiếp tạo nên khoảng cách hoặc cấu trúc cụm.
2. **Profiling/context features:** biến bổ sung dùng để hiểu nhóm trong bối cảnh, nhưng không tham gia tạo cụm.

Ví dụ, phân cụm khách hàng theo tần suất mua và giá trị đơn; sau đó kiểm tra tỷ lệ phản hồi email hoặc kênh hỗ trợ. Nếu biến bổ sung cho thấy khác biệt, đó là một phát hiện cần kiểm tra thêm, không phải bằng chứng rằng clustering đã học trực tiếp đặc điểm đó.

## 4. Diễn giải theo loại thuật toán

Không phải mọi thuật toán clustering tạo ra cụm theo cùng một ý nghĩa. Cách đọc centroid, thành viên, ranh giới và ngoại lệ phải phù hợp với thuật toán.

### 4.1. K-means

K-means chia dữ liệu thành $K$ cụm bằng cách gán mỗi điểm cho centroid gần nhất, rồi cập nhật centroid để giảm tổng bình phương khoảng cách trong cụm:

$$
J=\sum_{k=1}^{K}\sum_{x_i\in C_k}
\|x_i-\mu_k\|_2^2.
$$

Centroid $\mu_k$ là vector trung bình của các điểm trong cụm. Nó hữu ích để mô tả vị trí trung tâm theo từng feature, nhưng không nhất thiết là một quan sát thực tế.

Khi diễn giải K-means:

- Xem centroid trong đơn vị gốc sau khi inverse transform nếu dữ liệu đã scale.
- So sánh khoảng cách của các thành viên đến centroid.
- Kiểm tra độ phân tán và ngoại lệ trong cụm.
- Nhớ rằng K-means ưu tiên cụm có dạng tương đối lồi/tròn theo metric Euclidean và nhạy với scale, ngoại lệ, seed và K.

Nếu một cụm có centroid chi tiêu 3,7 đơn vị nhưng không có khách hàng nào có đúng vector đặc trưng đó, đó vẫn là trung tâm toán học, không phải “khách hàng đại diện” thực tế.

### 4.2. K-medoids

K-medoids chọn một quan sát thực tế làm medoid của cụm, thường là điểm có tổng khoảng cách đến các thành viên nhỏ nhất trong cụm. Vì medoid là một mẫu có thật, nó có thể dễ minh họa bằng một trường hợp đại diện.

Tuy nhiên, medoid vẫn không đại diện cho mọi thành viên. Cần kiểm tra khoảng cách của các điểm khác đến medoid và tránh mô tả mẫu medoid như một hình mẫu chung cho cả cụm.

### 4.3. Hierarchical clustering

Phân cụm phân cấp tạo cấu trúc cây (*dendrogram*) biểu diễn cách các quan sát hoặc cụm nhỏ được hợp nhất (agglomerative) hoặc tách ra (divisive).

Khi diễn giải:

- Đọc mức khoảng cách tại điểm cắt cây.
- Kiểm tra các nhóm có còn tách biệt rõ ở nhiều ngưỡng cắt không.
- Xem linkage (single, complete, average, Ward) vì nó ảnh hưởng cách đo khoảng cách giữa cụm.
- Nhớ rằng cắt dendrogram ở độ cao khác có thể tạo số cụm khác nhau.

Một nhánh dendrogram không phải taxonomy tự nhiên của thế giới; nó phản ánh metric, linkage và dữ liệu đã dùng.

### 4.4. DBSCAN và thuật toán dựa trên mật độ

DBSCAN nhóm những điểm thuộc vùng có mật độ đủ cao và có thể đánh dấu một số điểm là noise (nhãn thường là -1 trong scikit-learn).

Khi diễn giải:

- Không ép các điểm noise thành một “cụm bất thường” duy nhất.
- Kiểm tra số lượng và đặc điểm của noise riêng.
- Xem eps và min_samples vì chúng quyết định khái niệm mật độ.
- Lưu ý DBSCAN có thể tìm cụm hình dạng bất quy tắc, nhưng khó xử lý tốt khi mật độ các cụm khác nhau đáng kể.

Noise có nghĩa điểm không được thuật toán gán vào cụm theo cấu hình hiện tại; nó không tự động có nghĩa là gian lận, lỗi hoặc bất thường nghiệp vụ.

### 4.5. Gaussian Mixture Model

Gaussian Mixture Model (GMM) mô hình hóa dữ liệu như hỗn hợp của nhiều phân phối Gaussian:

$$
p(x)=\sum_{k=1}^{K}\pi_k
\mathcal N(x\mid\mu_k,\Sigma_k),
\qquad \sum_k\pi_k=1.
$$

GMM có thể trả về xác suất hậu nghiệm thuộc từng thành phần:

$$
r_{ik}=P(C_k\mid x_i).
$$

Khác với hard assignment, xác suất mềm (*soft assignment*) cho biết một quan sát có thể phù hợp với nhiều thành phần ở các mức khác nhau.

Ví dụ, một mẫu có xác suất 0,52 ở cụm A và 0,46 ở cụm B là mẫu nằm gần ranh giới theo mô hình; không nên trình bày nó như một thành viên chắc chắn của A chỉ vì A có xác suất lớn nhất.

### 4.6. Bảng so sánh cách diễn giải

| Thuật toán | Đối tượng nên đọc | Lưu ý chính |
| --- | --- | --- |
| K-means | Centroid, khoảng cách, profile thành viên | Centroid là trung bình, nhạy với scale và ngoại lệ. |
| K-medoids | Medoid thực tế, khoảng cách trong cụm | Medoid là một mẫu, không đại diện mọi thành viên. |
| Hierarchical | Dendrogram, linkage, ngưỡng cắt | Cấu trúc phụ thuộc metric và cách cắt cây. |
| DBSCAN | Vùng mật độ, thành viên và noise | Noise không đồng nghĩa nhãn bất thường nghiệp vụ. |
| GMM | Mean/covariance, mixing weight, posterior membership | Thành viên có thể không chắc chắn; các thành phần có thể chồng lấn. |

## 5. Kiểm tra mức độ tách biệt và chồng lấn

Một cluster profile có thể khác biệt về trung bình nhưng vẫn chồng lấn mạnh ở cấp độ cá thể. Cần phân biệt khác biệt phân phối với khả năng phân loại thành viên rõ ràng.

### 5.1. Silhouette score

Với một điểm $i$:

- $a(i)$ là khoảng cách trung bình từ $i$ đến các điểm cùng cụm.
- $b(i)$ là khoảng cách trung bình nhỏ nhất từ $i$ đến một cụm khác.

Silhouette:

$$
s(i)=\frac{b(i)-a(i)}{\max(a(i),b(i))}.
$$

Giá trị gần 1 cho thấy điểm gần cụm của mình và xa cụm khác; gần 0 cho thấy điểm ở gần ranh giới; giá trị âm có thể cho thấy điểm gần cụm khác hơn cụm được gán.

Silhouette là thước đo dựa trên khoảng cách và phụ thuộc metric. Nó không xác nhận cụm có ý nghĩa nghiệp vụ, không đánh giá tính công bằng và không chứng minh có các nhóm tự nhiên duy nhất.

### 5.2. Davies–Bouldin và Calinski–Harabasz

- **Davies–Bouldin index:** so sánh độ phân tán trong cụm với khoảng cách giữa các cụm; thấp hơn thường tốt hơn theo tiêu chí này.
- **Calinski–Harabasz index:** tỷ số giữa độ phân tán giữa cụm và trong cụm; cao hơn thường tốt hơn.

Hai chỉ số có giả định hình học riêng và có thể ưu tiên cấu trúc phù hợp với tiêu chí của chúng. Không nên dùng một chỉ số duy nhất để kết luận cụm “đúng”.

### 5.3. Kiểm tra phân phối thay vì chỉ mean

Với mỗi feature quan trọng, nên xem histogram, boxplot, violin plot hoặc ECDF theo cụm. Các biểu đồ cho thấy:

- Hai cụm khác nhau ở toàn bộ phân phối hay chỉ khác mean?
- Có ngoại lệ chi phối không?
- Có nhiều thành viên của hai cụm chồng lấn không?
- Cụm có nhiều nhóm con hoặc đa đỉnh không?

Nếu hai cụm có median khác nhau nhưng phân phối chồng lấn lớn, mô tả “cụm A thường có giá trị cao hơn cụm B” có thể phù hợp hơn câu “cụm A luôn cao”.

### 5.4. Không dùng biểu đồ 2D làm bằng chứng duy nhất

PCA, t-SNE hoặc UMAP có thể giúp trực quan hóa dữ liệu nhiều chiều. Tuy nhiên, phép chiếu xuống 2D có thể làm thay đổi khoảng cách và cấu trúc cục bộ/toàn cục. Một hình ảnh tách biệt đẹp không chứng minh các cụm tách biệt trong không gian gốc.

Khi trực quan hóa:

- Ghi rõ phương pháp giảm chiều và tham số.
- Nếu clustering được fit trong không gian gốc, nói rõ hình chỉ là phép chiếu để xem.
- Kiểm tra metric trên không gian clustering thật.
- Không kết luận ranh giới cụm chỉ từ màu sắc trên biểu đồ 2D.

### 5.5. Kiểm tra điểm gần ranh giới

Với K-means, có thể xem khoảng cách đến centroid gần nhất và chênh lệch giữa hai centroid gần nhất. Nếu hai khoảng cách gần nhau, việc gán cụm có thể nhạy với nhiễu nhỏ.

Với GMM, có thể xem posterior membership. Với DBSCAN, điểm border có thể nằm sát nhiều vùng mật độ. Các trường hợp này nên được đánh dấu là thành viên có độ chắc chắn thấp hoặc cần xem xét thêm, tùy mục tiêu sử dụng.

## 6. Kiểm tra độ ổn định của cụm

Một cấu trúc cụm hữu ích nên có mức ổn định hợp lý khi dữ liệu được lấy mẫu lại hoặc khi thay đổi nhỏ trong cấu hình. Nếu thành viên và hồ sơ thay đổi mạnh, tên cụm có thể không đáng tin để dùng lâu dài.

### 6.1. Stability qua nhiều seed

Với thuật toán có khởi tạo ngẫu nhiên như K-means:

1. Giữ cố định dữ liệu, feature, preprocessing, metric và K.
2. Fit nhiều lần với các random seed khác nhau.
3. So sánh phân hoạch, profile và metric.
4. Ghi nhận cụm nào ổn định, cụm nào thường bị chia/gộp.

Cluster ID có thể đổi giữa các lần fit. Không so sánh trực tiếp ID; hãy dùng chỉ số so sánh phân hoạch như Adjusted Rand Index (ARI), Normalized Mutual Information (NMI), hoặc ghép cụm theo độ tương đồng thành viên trước khi so sánh profile.

ARI và NMI không phụ thuộc vào việc hoán đổi tên cluster ID. Tuy nhiên, chúng chỉ đo mức tương đồng giữa hai phân hoạch, không khẳng định một phân hoạch có ý nghĩa nghiệp vụ.

### 6.2. Bootstrap hoặc subsampling

Có thể lấy nhiều mẫu con hoặc bootstrap từ dữ liệu phát triển, fit clustering trên từng mẫu rồi đánh giá:

- Các cụm lớn có tái xuất hiện không?
- Những quan sát nào thường chuyển cụm?
- Profile của các cụm tương ứng thay đổi bao nhiêu?
- Số cụm hiệu quả có ổn định không?

Khi fit trên mẫu con, không phải quan sát nào cũng xuất hiện trong mọi lần. Cần định nghĩa rõ cách so sánh: dự đoán cụm cho một tập anchor cố định, hoặc so sánh trên phần quan sát giao nhau.

### 6.3. Stability theo cấu hình

Thay đổi K, eps, min_samples, linkage hoặc covariance type có thể tạo cấu trúc khác. Có thể lập bảng nhạy cảm:

| Cấu hình | Số cụm | Silhouette | Kích thước cụm nhỏ nhất | Nhận xét |
| --- | ---: | ---: | ---: | --- |
| A | 3 | 0,42 | 8% | Ba nhóm tương đối rõ. |
| B | 4 | 0,39 | 2% | Một nhóm nhỏ mới xuất hiện. |
| C | 5 | 0,31 | 0,4% | Nhiều nhóm nhỏ, profile khó ổn định. |

Số liệu giả định. Cấu hình có silhouette cao nhất chưa chắc hữu ích nhất nếu tạo ra cụm nhỏ không thể vận hành hoặc không có diễn giải hợp lý.

### 6.4. Độ ổn định theo thời gian

Nếu triển khai phân khúc định kỳ, hãy kiểm tra:

- Tỷ trọng từng cụm qua các giai đoạn.
- Profile feature của cụm tương ứng.
- Tỷ lệ thành viên chuyển từ cụm này sang cụm khác.
- Số lượng thành viên mới, rời đi hoặc không còn quan sát được.
- Thay đổi nguồn dữ liệu, định nghĩa feature và preprocessing.

Khi refit mỗi tháng, cluster ID có thể đổi. Cần đối chiếu bằng profile và thành viên, không mặc định cluster 0 tháng này tương ứng cluster 0 tháng trước.

### 6.5. Phân biệt drift thật và thay đổi kỹ thuật

Tỷ lệ cụm thay đổi có thể do:

- Hành vi hoặc quần thể thực sự thay đổi.
- Cửa sổ thời gian khác nhau.
- Dữ liệu thu thập thiếu hoặc thay đổi schema.
- Cách chuẩn hóa hoặc xử lý missing thay đổi.
- Seed, K hoặc tham số thuật toán thay đổi.

Trước khi giải thích thay đổi theo nghiệp vụ, hãy kiểm tra tính nhất quán của pipeline và định nghĩa dữ liệu.

## 7. Đặt tên cụm có căn cứ

Tên cụm giúp người đọc nhớ và trao đổi về nhóm, nhưng tên quá mạnh có thể biến một mô tả thống kê thành nhãn định kiến hoặc lời khẳng định không được dữ liệu hỗ trợ.

### 7.1. Bắt đầu bằng mô tả trung lập

Thay vì đặt tên ngay như “VIP”, “không trung thành”, “rủi ro cao” hoặc “người dùng lười”, hãy mô tả đặc điểm đo được:

- “Tần suất mua cao, giá trị đơn trung vị cao”.
- “Ít phiên truy cập trong cửa sổ quan sát”.
- “Thiết bị có tải trung vị cao và độ biến động lớn”.
- “Nhóm có tỷ lệ sử dụng kênh online cao”.

Sau khi có mô tả, chuyên gia miền có thể đề xuất tên ngắn hơn nếu tên đó phản ánh đúng dữ liệu và được xác nhận.

### 7.2. Mẫu đặt tên

Một tên cụm có căn cứ nên:

1. Dựa trên một hoặc hai đặc điểm nổi bật, có support đủ lớn.
2. Nêu rõ đơn vị và khoảng thời gian quan sát nếu cần.
3. Không gán động cơ, tính cách hoặc phẩm chất con người.
4. Không hàm ý nguyên nhân hay dự báo nếu chưa kiểm chứng.
5. Không che khuất sự đa dạng bên trong cụm.

Ví dụ:

| Tên nên tránh | Mô tả thận trọng hơn |
| --- | --- |
| Khách hàng trung thành | Khách hàng có tần suất mua cao trong 90 ngày quan sát. |
| Người dùng lười | Người dùng có ít phiên hoạt động trong cửa sổ quan sát. |
| Khách hàng VIP | Nhóm có giá trị đơn trung vị cao và số đơn nhiều hơn baseline. |
| Tài khoản gian lận | Nhóm có một số chỉ báo giao dịch khác biệt, cần điều tra riêng. |
| Thiết bị sắp hỏng | Thiết bị có tải và dao động nhiệt cao trong dữ liệu hiện tại. |

Tên trung lập không làm mất giá trị ứng dụng; nó giúp phân biệt điều đã quan sát với điều mới chỉ là giả thuyết.

### 7.3. Ghi chú phạm vi của tên

Một mô tả nên ghi rõ:

- Đối tượng: khách hàng, phiên, giao dịch, thiết bị hay đơn vị khác.
- Thời gian: 30 ngày, 90 ngày, một quý hay snapshot tại thời điểm.
- Feature dùng để tạo cụm.
- Cấu hình clustering và phiên bản.
- Các đặc điểm nổi bật cùng baseline so sánh.

Ví dụ: “Nhóm khách hàng có số đơn và giá trị đơn trung vị cao hơn baseline trong cửa sổ 90 ngày, theo K-means K=4 trên các feature hành vi đã chuẩn hóa.”

### 7.4. Không đặt tên theo một quan sát cực đoan

Một cụm có thể có một vài thành viên đặc biệt. Nếu đặt tên dựa trên trường hợp lớn nhất hoặc khác biệt nhất, tên sẽ không mô tả phần đông thành viên.

Hãy xem median, quantile, tỷ lệ thành viên thỏa điều kiện và phân phối. Tên cụm nên phản ánh xu hướng của nhóm, không phải một outlier.

## 8. Tránh các diễn giải sai và khái quát hóa quá mức

### 8.1. Không biến cụm thành bản chất cố định

Một khách hàng thuộc cụm “tần suất mua cao” trong cửa sổ 90 ngày có thể thuộc nhóm khác trong quý sau. Cụm phản ánh dữ liệu và thời gian quan sát, không phải tính cách cố định của cá nhân.

Không nên gắn nhãn lâu dài cho cá nhân nếu mô hình và dữ liệu chỉ mô tả một giai đoạn ngắn. Nếu cần dùng trong quy trình vận hành, hãy cập nhật, kiểm tra và cho phép nhãn hết hạn.

### 8.2. Không suy rộng từ cụm sang từng thành viên

Nếu mean của cụm cao, không có nghĩa mọi thành viên đều cao. Đây là lỗi suy luận từ nhóm sang cá nhân (*ecological fallacy*).

Ví dụ, một cụm có tỷ lệ phản hồi chiến dịch 70% không có nghĩa một thành viên cụ thể có 70% xác suất phản hồi. Để dự đoán cá nhân cần mô hình và đánh giá ở cấp cá nhân.

### 8.3. Không suy luận từ cá nhân lên toàn nhóm

Ngược lại, một số thành viên đặc biệt không đại diện toàn cụm. Nếu một vài khách hàng chi tiêu rất cao, không nên gọi cả cụm là “nhóm chi tiêu cực cao” nếu median và phần lớn phân phối không ủng hộ.

### 8.4. Tránh gán nhãn nhạy cảm hoặc mang tính định kiến

Không dùng cluster để gán phẩm chất, động cơ hoặc mức độ đáng tin cậy cho con người khi dữ liệu không hỗ trợ kết luận đó. Cẩn trọng với feature có thể là proxy cho tuổi, giới, sức khỏe, điều kiện kinh tế hoặc nhóm xã hội.

Nếu cụm được dùng để phân bổ dịch vụ, tín dụng, tuyển dụng, bảo hiểm hoặc cơ hội, cần đánh giá tác động theo nhóm và có quy trình kiểm tra của con người. Một phân hoạch không giám sát không tự động hợp pháp, công bằng hoặc phù hợp để ra quyết định có ảnh hưởng lớn.

### 8.5. Không xem cụm là dự báo tương lai

Clustering thường mô tả cấu trúc tại thời điểm hoặc cửa sổ dữ liệu. Cụm “tần suất mua cao” không tự động dự đoán khách hàng sẽ tiếp tục mua trong tương lai. Muốn dự báo cần xác định nhãn tương lai, xây mô hình supervised phù hợp và đánh giá trên giai đoạn chưa thấy.

### 8.6. Không gọi noise là hành vi xấu

Trong DBSCAN, nhãn noise có nghĩa quan sát không nằm trong vùng mật độ đủ cao theo eps và min_samples. Nó có thể là:

- Một quan sát hiếm nhưng hợp lệ.
- Một dạng hành vi mới.
- Một lỗi dữ liệu.
- Một điểm nằm giữa các cụm.

Phải điều tra theo ngữ cảnh trước khi gán ý nghĩa nghiệp vụ.

## 9. Xác nhận cụm bằng dữ liệu và kiến thức miền

Diễn giải cụm là quá trình kết hợp thống kê, hiểu biết về nguồn dữ liệu và kiểm tra giả thuyết. Không nên chỉ nhìn một biểu đồ rồi đặt tên.

### 9.1. Xác nhận nội bộ

Internal validation đánh giá cấu trúc cụm từ chính dữ liệu và khoảng cách đã dùng:

- Silhouette.
- Davies–Bouldin index.
- Calinski–Harabasz index.
- Inertia hoặc within-cluster sum of squares với K-means.
- Kích thước cụm và tỷ lệ noise.

Các chỉ số giúp so sánh cấu hình theo tiêu chí định lượng. Chúng không chứng minh cụm là nhóm có ý nghĩa trong thực tế.

### 9.2. Xác nhận bên ngoài

Nếu có nhãn độc lập hoặc kết quả đã biết, có thể dùng external validation như:

- Adjusted Rand Index (ARI).
- Normalized Mutual Information (NMI).
- Homogeneity, completeness và V-measure.

Các metric này so sánh phân hoạch với nhãn tham chiếu. Cần xác định nhãn tham chiếu có thật sự phản ánh khái niệm cần khám phá hay chỉ là một quy ước khác.

Không dùng nhãn kết quả tương lai để tạo cụm rồi tuyên bố cụm dự báo kết quả đó. Nếu dùng nhãn để đánh giá, giữ nó ngoài feature clustering và mô tả rõ vai trò đánh giá.

### 9.3. Xác nhận theo tiêu chí nghiệp vụ

Đặt câu hỏi với chuyên gia miền:

- Các khác biệt trong profile có hợp lý với cách dữ liệu được tạo ra không?
- Feature nào có thể bị sai định nghĩa hoặc thiếu coverage?
- Cụm có đủ lớn và đủ ổn định để vận hành không?
- Có nhóm nào chỉ phản ánh kênh thu thập hoặc cách ghi log?
- Tên cụm có làm người dùng hiểu thành nguyên nhân hoặc phẩm chất không?
- Có thể thiết kế một thử nghiệm độc lập để kiểm tra giả thuyết không?

Ý kiến chuyên gia là nguồn xác nhận quan trọng nhưng không thay thế đánh giá định lượng. Người xem có thể có thiên kiến xác nhận và chỉ chọn những profile phù hợp với kỳ vọng ban đầu.

### 9.4. Xác nhận bằng biến không tham gia phân cụm

Một biến độc lập với quy trình tạo cụm có thể giúp kiểm tra xem nhóm có khác biệt ở khía cạnh quan trọng hay không. Ví dụ:

- Phân cụm dựa trên hành vi mua trong quý trước.
- Sau đó kiểm tra tỷ lệ phản hồi một chiến dịch mới trong quý tiếp theo.

Nếu các cụm có tỷ lệ phản hồi khác nhau, đó là bằng chứng mô tả về sự khác biệt trên giai đoạn kiểm tra. Nó chưa chứng minh phân cụm gây ra phản hồi hoặc nhóm nào sẽ luôn phản hồi cao hơn.

### 9.5. Xác nhận qua thử nghiệm

Nếu mục tiêu là hành động như gửi ưu đãi, thay đổi quy trình hỗ trợ hoặc ưu tiên kiểm tra, hãy thử nghiệm chính sách:

1. Định nghĩa hành động cụ thể cho từng nhóm.
2. Thiết kế nhóm đối chứng hoặc A/B test phù hợp.
3. Đo outcome đã xác định trước.
4. Kiểm tra tác động theo nhóm và tác động ngoài dự kiến.
5. Chỉ triển khai rộng khi có bằng chứng và quy trình giám sát.

Cluster giúp hình thành giả thuyết phân khúc; thử nghiệm mới đánh giá tác động của hành động.

## 10. Ví dụ diễn giải một phân khúc khách hàng

Giả sử một cửa hàng trực tuyến phân cụm khách hàng dựa trên ba feature trong cửa sổ 90 ngày:

- Số đơn hàng.
- Giá trị đơn hàng trung vị.
- Số ngày kể từ lần mua gần nhất.

Sau khi scale feature và chạy K-means với K=3, ta thu được profile minh họa:

| Chỉ số | Toàn bộ | Cụm A | Cụm B | Cụm C |
| --- | ---: | ---: | ---: | ---: |
| Số khách hàng | 10.000 | 2.200 | 5.800 | 2.000 |
| Tỷ trọng | 100% | 22% | 58% | 20% |
| Số đơn trung vị | 4 | 10 | 3 | 2 |
| Giá trị đơn trung vị | 450 nghìn | 720 nghìn | 390 nghìn | 280 nghìn |
| Ngày từ lần mua gần nhất, median | 18 | 6 | 20 | 42 |

Các con số là dữ liệu giả định để thực hành diễn giải, không phải kết quả thực nghiệm.

### 10.1. Mô tả ban đầu

- **Cụm A:** số đơn và giá trị đơn trung vị cao hơn baseline; lần mua gần nhất cũng gần hơn.
- **Cụm B:** quy mô lớn nhất, profile gần baseline ở số đơn và thời gian từ lần mua gần nhất.
- **Cụm C:** số đơn và giá trị đơn thấp hơn baseline; thời gian từ lần mua gần nhất dài hơn.

### 10.2. Đặt tên thận trọng

Có thể dùng các tên mô tả:

- Cụm A: “Tần suất mua và giá trị đơn cao trong 90 ngày”.
- Cụm B: “Hành vi mua gần mức phổ biến”.
- Cụm C: “Tần suất mua thấp và lần mua gần nhất đã lâu”.

Không nên tự động gọi Cụm A là “khách hàng trung thành” hoặc Cụm C là “khách hàng sắp rời bỏ”. Những tên đó đưa thêm giả định về động cơ hoặc tương lai mà profile hiện tại chưa chứng minh.

### 10.3. Các câu hỏi cần kiểm tra tiếp

1. Cụm A có đồng nhất hay bị một số khách hàng mua rất nhiều kéo mean lên?
2. Cụm C có phải khách hàng mới chỉ mới quan sát được vài ngày không?
3. Cửa sổ 90 ngày có bao phủ mùa vụ hay chiến dịch đặc biệt không?
4. Khác biệt có ổn định khi thay seed và K không?
5. Tỷ lệ phản hồi chiến dịch tiếp theo có khác biệt trên dữ liệu tương lai không?
6. Một chính sách khác nhau theo cụm có cải thiện outcome so với chính sách chung không?

Những câu hỏi này giúp biến mô tả thành kế hoạch xác minh, thay vì coi tên cụm là kết luận cuối cùng.

## 11. Thực hành Python: tạo profile và kiểm tra cụm

Ví dụ sau tạo dữ liệu khách hàng giả lập, chuẩn hóa các feature dùng cho clustering, fit K-means và lập profile trong đơn vị gốc. Dữ liệu được tạo ngẫu nhiên chỉ để minh họa quy trình, không mô phỏng một quần thể khách hàng thực.

~~~python
import numpy as np
import pandas as pd
from sklearn.preprocessing import StandardScaler
from sklearn.cluster import KMeans
from sklearn.metrics import silhouette_score

rng = np.random.default_rng(42)

# Tao ba nhom gia lap, moi nhom co phan tan rieng.
sizes = [220, 580, 200]
centers = [
    [10.0, 720.0, 6.0],
    [3.0, 390.0, 20.0],
    [2.0, 280.0, 42.0],
]
spreads = [
    [2.0, 100.0, 3.0],
    [1.2, 80.0, 7.0],
    [0.8, 70.0, 10.0],
]

parts = []
for size, center, spread in zip(sizes, centers, spreads):
    block = rng.normal(
        loc=center,
        scale=spread,
        size=(size, 3),
    )
    parts.append(block)

values = np.vstack(parts)
customers = pd.DataFrame(
    values,
    columns=[
        "orders_90d",
        "median_order_value_thousand",
        "days_since_last_order",
    ],
)

# Bao dam mien gia tri phu hop voi vi du.
customers["orders_90d"] = customers["orders_90d"].clip(lower=0)
customers["median_order_value_thousand"] = (
    customers["median_order_value_thousand"].clip(lower=1)
)
customers["days_since_last_order"] = (
    customers["days_since_last_order"].clip(lower=0, upper=90)
)

feature_cols = [
    "orders_90d",
    "median_order_value_thousand",
    "days_since_last_order",
]

scaler = StandardScaler()
X_scaled = scaler.fit_transform(customers[feature_cols])

clusterer = KMeans(
    n_clusters=3,
    n_init=20,
    random_state=42,
)
customers["cluster_id"] = clusterer.fit_predict(X_scaled)

counts = customers["cluster_id"].value_counts().sort_index()
sizes_table = pd.DataFrame({
    "count": counts,
    "share": counts / len(customers),
})

# Profile trong don vi goc, khong phai trong khong gian standardized.
profile_mean = customers.groupby("cluster_id")[feature_cols].mean()
profile_median = customers.groupby("cluster_id")[feature_cols].median()
profile_q25 = customers.groupby("cluster_id")[feature_cols].quantile(0.25)
profile_q75 = customers.groupby("cluster_id")[feature_cols].quantile(0.75)

print("Cluster sizes:")
print(sizes_table)
print("Mean profile:")
print(profile_mean.round(2))
print("Median profile:")
print(profile_median.round(2))
print("IQR profile:")
print((profile_q75 - profile_q25).round(2))

global_mean = customers[feature_cols].mean()
global_std = customers[feature_cols].std(ddof=0).replace(0, np.nan)
standardized_profile = (
    profile_mean - global_mean
) / global_std

print("Mean difference in global standard deviations:")
print(standardized_profile.round(2))

score = silhouette_score(
    X_scaled,
    customers["cluster_id"],
    metric="euclidean",
)
print("Silhouette score:", round(float(score), 3))
~~~

### 11.1. Đọc kết quả đúng cách

- cluster_id là mã do lần fit này tạo ra; không gắn ý nghĩa thứ bậc.
- sizes_table cho biết số lượng và tỷ trọng, giúp phát hiện cụm quá nhỏ.
- profile_mean và profile_median được tính từ feature gốc, nên có thể diễn giải bằng đơn vị nghiệp vụ.
- IQR cho biết độ rộng 50% quan sát ở giữa; cụm có IQR lớn có thể không đồng nhất.
- standardized_profile cho biết mean mỗi cụm lệch bao nhiêu độ lệch chuẩn so với toàn bộ tập mô phỏng.
- silhouette là chỉ số hình học trên không gian đã scale, không phải thước đo ý nghĩa nghiệp vụ.

### 11.2. Xem thành viên gần và xa centroid

Với K-means, có thể xem khoảng cách từng quan sát đến centroid của cụm được gán:

~~~python
distances = clusterer.transform(X_scaled)
assigned = customers["cluster_id"].to_numpy()

customers["distance_to_centroid"] = distances[
    np.arange(len(customers)),
    assigned,
]

for cluster_id, group in customers.groupby("cluster_id"):
    print("Cluster:", cluster_id)
    print("Closest examples:")
    print(
        group.nsmallest(3, "distance_to_centroid")[
            feature_cols + ["distance_to_centroid"]
        ]
    )
    print("Farthest examples:")
    print(
        group.nlargest(3, "distance_to_centroid")[
            feature_cols + ["distance_to_centroid"]
        ]
    )
~~~

Các điểm gần centroid có thể dùng làm ví dụ minh họa trung tâm. Các điểm xa centroid giúp tìm ngoại lệ hoặc thành viên nằm ở rìa. Không nên chỉ trình bày một điểm gần nhất như đại diện đầy đủ cho cụm.

### 11.3. Tách profiling khỏi clustering

Nếu có thêm feature không dùng để fit K-means, có thể nối vào bảng khách hàng sau khi đã gán cụm rồi so sánh tỷ lệ/median giữa nhóm. Hãy giữ rõ danh sách feature tham gia clustering và danh sách feature chỉ dùng profiling; nếu không, người đọc có thể tưởng mô hình đã phân nhóm dựa trên biến bổ sung.

Trong dự án thật, nếu profile có dùng biến phát sinh sau thời điểm clustering, hãy ghi rõ đó là phân tích hậu nghiệm trên giai đoạn khác. Không đưa biến tương lai vào quy trình gán cụm tại thời điểm trước đó.

## 12. Diễn giải kết quả trong quy trình sử dụng

Một kết quả phân cụm chỉ hữu ích khi người dùng hiểu nó được tạo ra như thế nào, giới hạn ở đâu và có thể dùng cho quyết định nào.

### 12.1. Phân biệt khám phá và vận hành

Trong giai đoạn khám phá, có thể thử nhiều thuật toán, K, metric và cách biểu diễn để hiểu cấu trúc dữ liệu. Kết quả này chủ yếu tạo giả thuyết.

Trong giai đoạn vận hành, cần cố định:

- Định nghĩa đơn vị quan sát và cửa sổ dữ liệu.
- Danh sách feature và quy tắc xử lý missing.
- Scaler/encoder hoặc phép biến đổi.
- Thuật toán, metric và hyperparameter.
- Quy tắc gán cụm cho dữ liệu mới.
- Phiên bản mô hình và thời điểm fit.

Nếu không cố định pipeline, hai lần chạy có thể tạo cụm khác nhau và người dùng tưởng rằng hành vi quần thể đã thay đổi trong khi thực tế chỉ có cấu hình kỹ thuật thay đổi.

### 12.2. Gán cụm cho quan sát mới

Không phải thuật toán nào cũng có cùng cơ chế gán điểm mới:

- K-means thường gán vào centroid gần nhất theo metric đã chọn.
- GMM có thể tính posterior membership theo các thành phần.
- DBSCAN không có quy tắc predict tổng quát giống K-means trong mọi triển khai; việc gán điểm mới phụ thuộc thư viện hoặc quy tắc bổ sung.
- Hierarchical clustering có thể cần chiến lược gán mới riêng hoặc fit lại.

Không nên giả định mọi clusterer đều có hàm predict và hành vi tương đương. Nếu triển khai online, cần định nghĩa rõ cách gán mẫu mới, cách xử lý điểm ngoài vùng đã biết và khi nào phải refit.

### 12.3. Quan sát chưa rõ cụm

Với hard clustering, mỗi điểm thường nhận một cluster ID ngay cả khi nó nằm gần ranh giới. Nếu ứng dụng cần độ chắc chắn, có thể:

- Dùng GMM posterior hoặc phương pháp soft assignment.
- Đo khoảng cách đến centroid gần nhất và thứ hai.
- Xác định vùng cần xem xét thủ công khi khoảng cách quá gần.
- Đặt ngưỡng out-of-distribution theo quy trình được kiểm chứng.

Không nên diễn giải nhãn hard assignment như xác suất thành viên. K-means không tự trả về posterior membership có hiệu chuẩn.

### 12.4. Cụm nhỏ và cụm lớn

Một cụm lớn có thể chứa nhiều kiểu con khác nhau; một cụm nhỏ có thể là nhóm đặc thù hoặc chỉ là nhiễu. Hãy kiểm tra:

- Tỷ trọng và số mẫu tuyệt đối.
- Mức độ phân tán bên trong.
- Độ ổn định qua split/seed.
- Giá trị thực tế nếu cần xử lý riêng.
- Chi phí duy trì chính sách cho nhóm nhỏ.

Không nên gộp mọi cụm nhỏ thành “nhóm bất thường” mà chưa kiểm tra bản chất dữ liệu.

### 12.5. Chọn số cụm không chỉ theo elbow

Elbow method xem mức giảm inertia khi tăng K. Điểm khuỷu có thể không rõ, phụ thuộc scale và phân phối. Silhouette hoặc các metric nội bộ cũng có thể ưu tiên cấu trúc không phù hợp mục tiêu nghiệp vụ.

Khi chọn K, nên kết hợp:

- Chất lượng hình học.
- Quy mô cụm và độ ổn định.
- Khả năng mô tả profile.
- Tính hữu ích và khả năng hành động.
- Chi phí vận hành và cập nhật.

Nếu K=4 tạo profile rõ và ổn định, còn K=5 chỉ tách một nhóm nhỏ không có giá trị thực tế, K=4 có thể là lựa chọn hợp lý dù metric nội bộ không cao nhất tuyệt đối.

### 12.6. Đánh giá kết quả sau khi triển khai

Sau khi gán cụm cho dữ liệu mới, theo dõi:

- Tỷ lệ quan sát trong từng cụm.
- Khoảng cách hoặc độ tin cậy membership.
- Tỷ lệ không được gán/được đánh dấu noise.
- Thay đổi profile và phân phối feature.
- Sự thay đổi outcome độc lập theo nhóm.
- Các lỗi hoặc tác động không mong muốn của chính sách dựa trên cụm.

Một cụm có thể trở nên ít phổ biến do hành vi thay đổi, nguồn dữ liệu đổi hoặc pipeline bị lỗi. Giám sát giúp phân biệt những nguyên nhân này.

## 13. Mẫu báo cáo diễn giải cụm

Một báo cáo ngắn có thể dùng cấu trúc sau:

### 13.1. Mục tiêu và phạm vi

- Câu hỏi nghiệp vụ.
- Đơn vị quan sát.
- Khoảng thời gian và nguồn dữ liệu.
- Quy mô dữ liệu sau làm sạch.
- Feature dùng để phân cụm và feature chỉ dùng profiling.

### 13.2. Cấu hình mô hình

- Thuật toán và phiên bản thư viện.
- Số cụm hoặc tham số mật độ.
- Metric/khoảng cách.
- Cách scale/encode.
- Random seed và thời điểm fit.
- Tiêu chí chọn cấu hình.

### 13.3. Chất lượng và độ ổn định

- Silhouette/DB/CH hoặc metric phù hợp.
- Kích thước và tỷ trọng từng cụm.
- Tỷ lệ noise nếu có.
- Stability qua seed, bootstrap hoặc thời gian.
- Giới hạn của metric và dữ liệu.

### 13.4. Profile và tên mô tả

| Cụm | Quy mô | Đặc điểm nổi bật so với baseline | Tên mô tả thận trọng |
| --- | ---: | --- | --- |
| A | 22% | Số đơn và giá trị đơn trung vị cao hơn | Tần suất mua và giá trị đơn cao |
| B | 58% | Gần baseline ở nhiều feature | Hành vi mua gần mức phổ biến |
| C | 20% | Số đơn thấp, lần mua gần nhất đã lâu | Tần suất mua thấp trong cửa sổ |

### 13.5. Giới hạn và hành động tiếp theo

- Những điểm chồng lấn hoặc thành viên không chắc chắn.
- Những giả thuyết chưa được xác nhận.
- Các biến độc lập cần kiểm tra.
- Thử nghiệm hoặc phân tích tiếp theo.
- Cách giám sát drift và cập nhật mô hình.

Một báo cáo tốt nói rõ điều gì được quan sát, điều gì là giả thuyết và điều gì chưa biết. Không trình bày tên cụm như sự thật tuyệt đối.

## 14. Những sai lầm thường gặp

| Sai lầm | Vì sao gây hiểu nhầm? | Cách khắc phục |
| --- | --- | --- |
| Xem cluster ID là nhãn có thứ bậc | ID chỉ là mã kỹ thuật, có thể hoán đổi. | Dùng profile/thành viên để đối chiếu giữa các lần fit. |
| Gọi cụm là nhóm sự thật tự nhiên | Cụm phụ thuộc feature, metric, thuật toán và tham số. | Ghi rõ cấu hình và phạm vi dữ liệu. |
| Đặt tên theo một outlier | Một quan sát cực đoan không đại diện nhóm. | Dùng median, phân vị và tỷ lệ thành viên. |
| Chỉ xem centroid | Bỏ qua phân tán và chồng lấn trong cụm. | Xem profile, IQR, khoảng cách và phân phối. |
| Diễn giải centroid như một đối tượng thật | Centroid có thể không tương ứng mẫu thực tế. | Dùng medoid hoặc ví dụ thành viên gần centroid để minh họa. |
| Coi noise là gian lận/lỗi | Noise chỉ là điểm không đạt tiêu chí mật độ. | Kiểm tra dữ liệu và bối cảnh riêng. |
| Coi silhouette cao là cụm có ý nghĩa nghiệp vụ | Metric chỉ đánh giá hình học theo khoảng cách. | Kết hợp xác nhận nghiệp vụ và biến độc lập. |
| Dùng biểu đồ 2D làm bằng chứng duy nhất | Chiếu chiều có thể làm méo cấu trúc. | Đánh giá trên không gian gốc và ghi rõ phương pháp chiếu. |
| So sánh cluster ID giữa các lần fit | Nhãn có thể hoán đổi. | Dùng ARI/NMI hoặc ghép theo thành viên. |
| Gọi nhóm mua nhiều là khách hàng trung thành | Dữ liệu quan sát chưa chứng minh lòng trung thành. | Dùng mô tả hành vi theo cửa sổ thời gian. |
| Suy ra nguyên nhân từ profile | Clustering không phải thiết kế nhân quả. | Trình bày như tương quan/mô tả và thử nghiệm riêng. |
| Suy rộng trung bình cụm cho từng cá nhân | Mắc lỗi ecological fallacy. | Phân tích phân phối cá nhân và mô hình cấp cá nhân khi cần. |
| Bỏ qua feature proxy và tác động nhóm | Cụm có thể tái tạo chênh lệch nhạy cảm. | Audit fairness, nguồn dữ liệu và chính sách sử dụng. |
| Coi cụm hiện tại là cố định | Thành viên có thể đổi theo thời gian và pipeline. | Theo dõi drift, version và hạn sử dụng của phân khúc. |

## 15. Bài tập tự luyện

### Bài 1 — Cluster ID

Một lần fit K-means tạo ba cụm có ID 0, 1, 2. Khi chạy lại với seed khác, hai nhóm có profile gần như giữ nguyên nhưng ID của chúng đổi chỗ.

a. Có thể kết luận cấu trúc cụm đã thay đổi hoàn toàn không?

b. Vì sao không nên diễn giải cluster 2 là mức cao hơn cluster 1?

c. Nêu một cách so sánh phân hoạch giữa hai lần fit.

### Bài 2 — Đọc cluster profile

Một cụm khách hàng có:

- 1.200 khách hàng trong tổng 10.000.
- Số đơn trung vị 9, toàn bộ dữ liệu là 4.
- Giá trị đơn trung vị 700 nghìn, toàn bộ dữ liệu là 450 nghìn.
- Số ngày từ lần mua gần nhất là 6, toàn bộ dữ liệu là 18.

a. Tính tỷ trọng cụm.

b. Viết một mô tả trung lập có căn cứ.

c. Vì sao chưa đủ bằng chứng để gọi cụm là “khách hàng trung thành”?

### Bài 3 — Mean và median

Một cụm có giá trị chi tiêu: [1, 2, 2, 3, 22] triệu.

a. Tính mean và median.

b. Nếu chỉ báo mean, người đọc có thể hiểu sai điều gì?

c. Nêu thêm một thống kê nên báo cáo.

### Bài 4 — Thuật toán và ý nghĩa

DBSCAN đánh dấu một quan sát là noise.

a. Điều đó có nghĩa gì theo thuật toán?

b. Có thể kết luận quan sát là gian lận không?

c. Nêu ba khả năng khác có thể giải thích nhãn noise.

### Bài 5 — Độ chắc chắn thành viên

Một quan sát có GMM posterior: cụm A = 0,52; cụm B = 0,46; cụm C = 0,02.

a. Nếu hard assignment, quan sát được gán cụm nào?

b. Vì sao cần thận trọng khi diễn giải thành viên này?

c. Đề xuất một cách xử lý nếu quyết định vận hành cần độ chắc chắn cao.

### Bài 6 — Độ ổn định

Hai cấu hình clustering có silhouette gần nhau. Cấu hình A có ba cụm lớn ổn định qua nhiều seed; cấu hình B có năm cụm nhưng một cụm chỉ chiếm 0,3% và thay đổi mạnh giữa các lần fit.

a. Có nên chọn B chỉ vì tạo nhiều nhóm chi tiết hơn không?

b. Nêu những thông tin cần xem trước khi quyết định.

### Bài 7 — Không suy luận nhân quả

Một cụm có tỷ lệ phản hồi email cao hơn các cụm khác.

a. Có thể kết luận việc thuộc cụm đó khiến khách hàng phản hồi nhiều hơn không?

b. Đề xuất cách kiểm tra giả thuyết rằng một chiến dịch khác nhau theo cụm có hiệu quả.

### Bài 8 — Chọn tên cụm

Profile của một cụm cho thấy số phiên truy cập trung vị thấp trong 30 ngày, nhưng dữ liệu không có thông tin về động cơ hoặc mức độ quan tâm.

a. Đề xuất một tên mô tả trung lập.

b. Nêu hai tên nên tránh và giải thích.

### Bài 9 — Thiết kế báo cáo

Bạn cần báo cáo kết quả K-means cho bộ dữ liệu sản phẩm. Hãy liệt kê:

- Thông tin về đơn vị quan sát, feature và preprocessing.
- Các chỉ số chất lượng và độ ổn định.
- Thống kê cần có trong cluster profile.
- Những giới hạn và giả thuyết cần xác nhận.

### Gợi ý tự đối chiếu

1. (a) Không nhất thiết; có thể chỉ đổi tên ID. (b) ID không có thứ bậc và không mang mức độ. (c) Dùng ARI/NMI hoặc đối chiếu thành viên/profile sau khi căn chỉnh cụm.
2. (a) 1.200/10.000 = 12%. (b) “Nhóm chiếm 12% mẫu, có số đơn và giá trị đơn trung vị cao hơn baseline, đồng thời lần mua gần nhất gần hơn trong cửa sổ quan sát.” (c) Trung thành là khái niệm về thái độ/duy trì quan hệ, không thể suy ra chỉ từ ba thống kê hành vi.
3. (a) Mean = 6 triệu; median = 2 triệu. (b) Người đọc có thể nghĩ thành viên điển hình chi 6 triệu, trong khi phần lớn quan sát thấp hơn. (c) Báo median, Q1/Q3 hoặc IQR.
4. (a) Điểm không nằm trong vùng mật độ đủ theo eps/min_samples. (b) Không. (c) Điểm hiếm hợp lệ, lỗi dữ liệu, hành vi mới, điểm giữa cụm hoặc do tham số không phù hợp.
5. (a) Cụm A. (b) Posterior A và B gần nhau, mẫu nằm gần ranh giới. (c) Đặt vùng cần xem xét thủ công hoặc chỉ hành động tự động khi posterior lớn hơn ngưỡng đã kiểm chứng.
6. (a) Không. (b) Xem stability, kích thước cụm, profile, khả năng hành động, mức chồng lấn, chi phí vận hành và mục tiêu nghiệp vụ.
7. (a) Không; đây là khác biệt quan sát, không chứng minh nhân quả. (b) Thiết kế A/B test hoặc thử nghiệm có nhóm đối chứng trong từng phân khúc, xác định outcome trước và kiểm soát yếu tố gây nhiễu.
8. (a) “Nhóm có số phiên truy cập thấp trong 30 ngày”. (b) “Người dùng lười” hoặc “không quan tâm”; dữ liệu chỉ đo số phiên, không đo động cơ.
9. Nêu đơn vị và thời gian, feature dùng để clustering, scaler/metric/K/seed; báo silhouette và các metric phù hợp, size/share, profile mean/median/quantile/category, stability qua seed/split; ghi giới hạn chồng lấn, outlier, phụ thuộc cấu hình và giả thuyết cần xác nhận.

## 16. Checklist trước khi công bố kết quả phân cụm

- [ ] Đã xác định đơn vị quan sát, cửa sổ thời gian và câu hỏi nghiệp vụ?
- [ ] Đã liệt kê feature dùng để clustering và feature chỉ dùng profiling?
- [ ] Đã ghi rõ preprocessing, metric, thuật toán, hyperparameter và seed?
- [ ] Cluster ID được xem là mã kỹ thuật, không phải nhãn có thứ bậc?
- [ ] Đã báo số lượng và tỷ trọng từng cụm?
- [ ] Đã xem mean, median, quantile, độ phân tán và missing?
- [ ] Đã so sánh profile với baseline toàn bộ dữ liệu?
- [ ] Đã kiểm tra overlap, điểm gần ranh giới và outlier/noise?
- [ ] Đã dùng metric nội bộ đúng giới hạn và không xem nó là ground truth?
- [ ] Đã kiểm tra stability qua seed, bootstrap, cấu hình hoặc thời gian?
- [ ] Đã đặt tên cụm dựa trên đặc điểm quan sát được, trung lập và có phạm vi?
- [ ] Đã tránh suy luận nguyên nhân, động cơ hoặc tính cách từ cluster?
- [ ] Đã tránh suy rộng thống kê cụm cho từng cá nhân?
- [ ] Đã xem xét feature proxy, fairness và tác động của chính sách?
- [ ] Đã kiểm tra giả thuyết bằng biến độc lập hoặc thử nghiệm khi cần?
- [ ] Đã lưu phiên bản dữ liệu, pipeline, mô hình và thời điểm fit?
- [ ] Đã có kế hoạch theo dõi drift và cập nhật cụm?

## 17. Tổng kết

Clustering tạo ra các nhóm theo feature, preprocessing, metric và thuật toán đã chọn. Cluster ID chỉ là mã kỹ thuật; cụm không phải nhãn sự thật, không mô tả bản chất cố định của thành viên và không giải thích quan hệ nhân quả.

Để diễn giải, hãy xây dựng cluster profile với số lượng, tỷ trọng, mean, median, phân vị, tỷ lệ và độ phân tán; so sánh với baseline; xem mức chồng lấn, thành viên gần ranh giới và độ ổn định. Cách đọc phải phù hợp với thuật toán: centroid của K-means, medoid, dendrogram, noise của DBSCAN hay posterior membership của GMM.

Tên cụm nên mô tả những gì dữ liệu thực sự cho thấy, gắn với đơn vị và thời gian quan sát. Hãy phân biệt mô tả thống kê với giả thuyết nghiệp vụ và kết luận nhân quả; không suy rộng trung bình cụm cho từng cá nhân hoặc biến noise thành nhãn tiêu cực. Nếu dùng cụm để hành động, cần xác nhận bằng biến độc lập, thử nghiệm và giám sát tác động.

**Một kết quả phân cụm có giá trị khi nó giúp đặt câu hỏi tốt hơn, tạo giả thuyết có thể kiểm tra và hỗ trợ quyết định có trách nhiệm — không phải khi tên cụm nghe có vẻ chắc chắn.**
