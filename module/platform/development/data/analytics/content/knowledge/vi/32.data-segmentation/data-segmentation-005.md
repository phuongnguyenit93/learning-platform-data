# Hierarchical clustering và đọc quan hệ giữa các nhóm

Một nền tảng cho thuê muốn hiểu người dùng có những **kiểu tương tác khác nhau** khi tìm tài sản: người mới chỉ xem vài tin, người có hoạt động vừa phải, và người thường xuyên lưu tìm kiếm, gửi yêu cầu liên hệ. Một cách làm là phân người dùng thành ba nhóm ngay từ đầu. Nhưng một câu hỏi sâu hơn là: **“Những nhóm ấy gần nhau như thế nào? Nếu tăng hoặc giảm số nhóm, nhóm nào sẽ tách ra, nhóm nào nhập lại trước?”**

**Hierarchical clustering (phân cụm phân cấp)** không chỉ đưa ra nhãn nhóm. Nó tạo **cấu trúc lồng nhau** từ những đối tượng tương tự tới các nhóm lớn hơn. Cấu trúc ấy thường được biểu diễn bằng **dendrogram (sơ đồ cây phân cụm)**, cho phép quan sát mức độ gần nhau theo khoảng cách đã chọn, xác định các phân khúc con và đánh giá liệu một đường chia nhóm có hợp lý với bài toán kinh doanh hay không.

Bài **“Hierarchical clustering và đọc quan hệ giữa các nhóm”** thuộc chương **Phân khúc dữ liệu** của module **DATA_ANALYTICS**. Phạm vi module là chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu; dùng Python hoặc R khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo, từ đó đưa ra khuyến nghị có căn cứ. Vì vậy, kết quả phân cụm cần được đặt trong **quyết định kinh doanh**, có dữ liệu và giả định rõ, được kiểm tra độ ổn định, rồi mới gắn thành những diễn giải hành vi dễ hiểu.

*Tất cả dữ liệu, tên người dùng và ví dụ trong bài là giả định dành cho học tập; chúng không đại diện số liệu thực của bất kỳ sản phẩm nào.*

## Mục tiêu học tập

Sau bài, người học có thể:

1. Giải thích sự khác nhau giữa **phân cụm phân cấp** và các kỹ thuật phân cụm không phân cấp như K-means.
2. Mô tả **agglomerative** (từ dưới lên), **divisive** (từ trên xuống), ma trận khoảng cách, quy tắc nhập nhóm và thứ bậc.
3. Chọn và giải thích khoảng cách **Euclidean, Manhattan, cosine** và khoảng cách cho dữ liệu hỗn hợp với điều kiện thích hợp.
4. Phân biệt **single, complete, average và Ward linkage**, nhận diện chaining, cụm chặt và tác động của kích thước/độ phân tán.
5. Đọc **dendrogram**: lá, nhánh, điểm nhập, chiều cao, thứ tự lá và ngưỡng cắt; không gán ý nghĩa sai cho hình vẽ.
6. Tính tay một ví dụ hai chiều nhỏ, giải thích vì sao linkage khác nhau cho những độ cao hợp nhất khác nhau.
7. Chọn **số cụm \(k\)** dựa trên cấu trúc cây, độ ổn định, chỉ số nội tại và tính sử dụng được trong kinh doanh.
8. Tạo bảng **một dòng trên một user** từ hành vi có cửa sổ đồng nhất; xử lý missing, outlier và chuẩn hóa đặc trưng.
9. Áp dụng hierarchical clustering với **Python (SciPy, scikit-learn)** và **R (hclust)** trên dữ liệu giả định tự chứa.
10. Đọc **quan hệ giữa các nhóm và nhóm con**, mô tả cluster profile, phân biệt đặc trưng đầu vào với outcome kiểm chứng ngoài mẫu.
11. Nhận diện rủi ro **selection bias, information leakage, không ổn định theo thời gian và quá diễn giải**.
12. Đưa ra báo cáo phân khúc có căn cứ, bài tập thực hành và checklist trước khi dùng kết quả ra quyết định.

## 1. Khi nào cần phân cụm phân cấp?

Nếu một doanh nghiệp có 100.000 người dùng và muốn chia thành ba nhóm hành vi để thiết kế thông điệp, K-means có thể là một lựa chọn thực dụng khi các giả định hình học phù hợp. Nhưng nếu nhóm phân tích cần biết:
- **Trong nhóm hoạt động cao**, có hai tiểu nhóm nào giống nhau nhưng khác về loại tương tác?
- **Nhóm ít xem tài sản** gần nhóm trung bình hơn hay gần nhóm chỉ quan tâm tin lưu?
- Nếu từ **5 nhóm gộp còn 3**, những nhóm nào nhập vào nhau?
- Khi không biết trước số nhóm, cấu trúc lồng nhau của dữ liệu gợi ý những mức phân giải nào?

thì hierarchical clustering là một phương pháp đáng thử.

### 1.1. Đầu ra chính không chỉ là cột cluster_id

Một phép phân cụm phân cấp kết tụ thường tạo ra:
- **Cây các lần nhập cụm**, mô tả thứ tự những nhóm nào được hợp nhất.
- **Linkage matrix** hoặc cấu trúc tương đương, lưu hai cụm con được nối, độ cao nhập và số đối tượng bên dưới.
- **Dendrogram**, hình ảnh của cây.
- **Cluster labels tại một mức cắt**: chẳng hạn `k=3`.
- **Cấu trúc nhóm con**: có thể cắt thành `k=6` rồi hiểu sáu tiểu nhóm nằm trong ba nhóm lớn nào.

Cluster label như `1, 2, 3` là **mã định danh**, không phải thứ hạng tốt–xấu. Không suy “cluster 3 tốt hơn cluster 1” từ số nhãn.

### 1.2. Phân cụm là học không giám sát

Trong học không giám sát, thuật toán không có nhãn đích kiểu “chắc chắn sẽ thuê” hay “không có nhu cầu”. Nó tìm cấu trúc dựa trên **đặc trưng và hàm khoảng cách do ta chọn**. Do đó:
- Cluster được tạo từ `views_30d`, `saves_30d` và `contacts_30d` sẽ phản ánh các chiều hành vi ấy.
- Cluster không tự tiết lộ **nguyên nhân** hành vi, thu nhập, sở thích thật hoặc sự sẵn sàng giao dịch.
- Nếu muốn biết phân nhóm có giúp dự báo **request hợp lệ** hoặc **retention** hay không, cần outcome riêng và thiết kế kiểm chứng phù hợp.

**Không có khái niệm “cụm tự nhiên duy nhất” độc lập với cách biểu diễn dữ liệu.** Cấu trúc quan sát phụ thuộc feature, phép biến đổi, khoảng cách, linkage và quần thể.

## 2. Đơn vị phân tích và bảng đặc trưng phải được chốt trước

Đối với DATA_ANALYTICS, phân khúc cần bắt đầu bằng một câu hỏi:

> “Đơn vị nào sẽ nhận hành động từ sản phẩm sau phân tích: user, account, workspace, listing hay đối tác?”

Ví dụ muốn tùy chỉnh onboarding cho **người dùng**, hãy xây **một hàng/user**. Không đưa từng click thành một hàng rồi cụm click, sau đó diễn giải như cụm người dùng.

### 2.1. Metric contract cho bộ feature giả định

| Feature | Đơn vị | Cửa sổ | Quy tắc |
| --- | --- | --- | --- |
| `views_30d` | Số lượt xem tin hợp lệ/user | 30 ngày đã trưởng thành trước mốc chốt | Loại bot, test, retry và view invalid |
| `saved_30d` | Số lượt tạo saved search hợp lệ/user | Cùng 30 ngày | Dựa trên business saved_search_id, không raw retries |
| `contacts_30d` | Số request liên hệ accepted/user | Cùng 30 ngày | Theo server accepted request_id |
| `eligible_days` | Số ngày user có cơ hội dùng sản phẩm | Khoảng theo dõi | Cần xem để công bằng với người mới vào |
| `user_id` | Khóa định danh | Ở mốc chốt | Không đưa ID vào phép tính khoảng cách |

Ba feature đầu là đầu vào phân cụm. `eligible_days` là **biến kiểm tra mức phơi nhiễm**; khi người dùng có thời lượng sử dụng không đồng đều, cần quyết định **chỉ lấy cohort đã đủ 30 ngày** hoặc chuyển sang rate trên **ngày được phép quan sát**, tùy mục tiêu.

Một người đăng ký hôm qua có 2 lượt xem không thể so trực tiếp với một người đã có đủ 30 ngày mà chỉ có 2 lượt xem nếu câu hỏi là **cường độ sử dụng**. Nếu business cần phân loại **tổng khối lượng thực tế** cho vận hành, count vẫn có thể phù hợp, nhưng phải ghi rõ chọn quần thể và ý nghĩa.

### 2.2. Tránh dữ liệu “rò rỉ tương lai”

Nếu cần phân nhóm tại thời điểm \(T_0\) để sau đó đánh giá retention 30 ngày tiếp theo, feature chỉ được tính từ dữ liệu **có sẵn trước hoặc tại \(T_0\)** theo nguồn hợp lệ. Không đưa `retained_next_30d` vào ma trận khoảng cách rồi báo rằng cụm phân biệt retention rất tốt: đó là **định nghĩa cụm bằng outcome tương lai**.

Một thiết kế rõ ràng:

~~~text
30 ngày trước T0      T0                    30 ngày sau T0
|--------------------|---------------------|
  views, saves,       gán cluster           outcome ngoài mẫu
  contacts            theo lịch sử         retention/request
  (input)             (assignment)         (validation)
~~~

### 2.3. Quyền riêng tư và feature nhạy cảm

Không đưa tên, số điện thoại, email, địa chỉ chính xác, ID thô hoặc thông tin nhạy cảm không cần thiết vào mô hình. Một cột có tính phân biệt mạnh về mặt toán học chưa chắc **được phép hoặc phù hợp đạo đức** để phân khúc tiếp thị. Cần tuân thủ mục đích sử dụng, phân quyền và kiểm tra thiên lệch đối với nhóm người dùng.

## 3. Từ dữ liệu đến ma trận khoảng cách

Giả sử mỗi user \(i\) được biểu diễn bằng vector \(x_i=(x_{i1},\ldots,x_{ip})\). Thuật toán cần một hàm thể hiện **mức khác nhau** giữa hai user:

\[
d(i,j)=d(x_i,x_j).
\]

Một **distance matrix** có kích thước \(n\times n\), thường đối xứng, đường chéo bằng 0, các phần tử không âm:

\[
D=
\begin{bmatrix}
0 & d(1,2)&\cdots\\
d(2,1)&0&\cdots\\
\vdots&\vdots&\ddots
\end{bmatrix}.
\]

Một số phương pháp cho phép **dissimilarity** không hoàn toàn thỏa các tiên đề metric, nhưng phải kiểm tra compatibility với linkage, đặc biệt Ward.

### 3.1. Khoảng cách Euclidean

\[
d_E(i,j)
=
\sqrt{\sum_{m=1}^p (x_{im}-x_{jm})^2}.
\]

Nếu hai user sau chuẩn hóa có vector \(x_A=(0,0)\) và \(x_B=(3,4)\), thì:

\[
d_E(A,B)=\sqrt{3^2+4^2}=\boxed{5}.
\]

Euclidean nhấn mạnh chênh lệch lớn ở từng chiều do bình phương; thường phù hợp feature số sau chuẩn hóa, nhưng nhạy với outlier.

### 3.2. Khoảng cách Manhattan

\[
d_M(i,j)
=
\sum_{m=1}^p |x_{im}-x_{jm}|.
\]

Với hai vector trên:

\[
d_M(A,B)=3+4=\boxed{7}.
\]

Manhattan đo tổng sai khác tuyệt đối; có thể ít nhấn outlier từng chiều hơn Euclidean, nhưng vẫn phụ thuộc thang đo và cấu trúc feature.

### 3.3. Cosine distance / dissimilarity

Với vector khác không:

\[
\operatorname{cos\_sim}(i,j)
=
\frac{x_i^\top x_j}{\|x_i\|\|x_j\|},
\qquad
d_{\cos}=1-\operatorname{cos\_sim}.
\]

Cosine thường hữu ích khi quan tâm **hướng/proportion của hành vi** hơn độ lớn tổng: hai người có lượt xem, lưu và liên hệ cùng tỷ lệ nhưng khác tổng volume có thể rất gần. Tuy nhiên:
- Vector **toàn số 0** phải được xử lý riêng vì cosine không xác định.
- Dùng `1−cosine` là dissimilarity, **không nhất thiết là metric**; không dùng nó với Ward vốn giả định Euclidean.
- Nếu tổng volume là tín hiệu kinh doanh trọng yếu, cosine có thể loại bớt thông tin cần thiết.

### 3.4. Dữ liệu hỗn hợp và Gower

Nếu feature gồm **count, binary, category và ordinal**, Euclidean trên các mã category gán tùy ý (ví dụ `Basic=1, Pro=2, Business=3`) có thể tạo khoảng cách giả. Có thể cân nhắc **Gower dissimilarity**, tính mức khác nhau theo loại biến và trọng số.

Với Gower hoặc ma trận khoảng cách tiền tính, **single/complete/average** thường là lựa chọn dễ triển khai hơn Ward. Cần cân nhắc missing, biến nhiều category, trọng số feature và support của thư viện. Không giả vờ “Ward + Gower” có cùng diễn giải tối thiểu hóa phương sai Euclidean.

## 4. Chuẩn hóa feature: khâu có thể đổi toàn bộ cây

Khoảng cách Euclidean trên dữ liệu gốc chịu ảnh hưởng **đơn vị đo**. Một feature dao động từ 0–10.000 có thể áp đảo feature dao động 0–5, dù feature thứ hai có giá trị nghiệp vụ cao.

### 4.1. Standard scaling (z-score)

\[
z_{ij}=\frac{x_{ij}-\mu_j}{s_j}.
\]

Mỗi feature được trừ trung bình và chia độ lệch chuẩn theo **tập tham chiếu**. Sau chuẩn hóa, các cột thường có trung bình xấp xỉ 0, độ lệch chuẩn xấp xỉ 1; nhờ đó khoảng cách không bị quyết định chỉ bởi đơn vị thô.

**Cần lưu ý:**
- Nếu cột không biến thiên (\(s_j=0\)), phải loại hoặc xử lý riêng.
- Nếu lệch phải mạnh, một số outlier có thể kéo \(\mu,s\); cân nhắc `log1p` trước scaling hoặc robust transformation theo metric contract.
- Nếu muốn so segment giữa các tháng, **không fit scaler độc lập mỗi tháng rồi so tuyệt đối centroid** mà không xét sự thay đổi hệ quy chiếu. Nên giữ version của scaler/feature definitions.
- Chuẩn hóa không tự khắc phục **feature trùng thông tin**: nếu có ba biến gần tương đương đo views, views có thể được ngầm gán trọng số gấp ba.

### 4.2. Min-max scaling và robust scaling

Min-max đưa feature về một khoảng, thường \([0,1]\) nếu dùng min–max của tập huấn luyện, nhưng nhạy khi có extreme values. Robust scaling dựa median/IQR giúp giảm ảnh hưởng của tail theo một số cấu hình, nhưng **không bảo đảm mọi điểm ngoại lai hết tác động**.

Không có phép scale mặc định “đúng”. Hãy xác định điều gì làm hai user **giống nhau về mặt quyết định kinh doanh**, rồi kiểm tra độ nhạy của cây khi dùng các lựa chọn có lý do.

### 4.3. Thiếu dữ liệu không phải lúc nào cũng bằng 0

- **0 views** có thể là không xem gì thật sự trong 30 ngày đã được quan sát đầy đủ.
- **NULL views** có thể do tracking bị mất hoặc user không có quyền xem nội dung.
- **0 contacts** có thể là hành vi thật.
- **NULL contacts** có thể do server/log ingestion chưa chốt.

Điền missing bằng 0 mà không kiểm tra có thể tạo **“cụm người tracking lỗi”** thay vì cụm hành vi. Với missing không ngẫu nhiên, việc điền median cũng có thể gây thiên lệch. Phải QA nguồn và báo tỷ lệ missing theo platform/cohort trước khi phân cụm.

### 4.4. Outlier và người dùng khối lượng cực lớn

Một user bot có 50.000 lượt xem trong 30 ngày có thể chi phối khoảng cách; single linkage có thể nối các điểm theo chuỗi, complete có thể tách, Ward có thể tạo một nhánh riêng. Cần:
- Loại bot/test dựa quy tắc có bằng chứng.
- Xem distribution, p95/p99, feature correlations.
- Cân nhắc `log1p` đối với count lệch phải nếu mục tiêu là kiểu hành vi tương đối.
- Kiểm tra mô hình **có và không có outlier**; không lặng lẽ xóa user “không hợp cụm” mà không có quy tắc.

## 5. Phân cụm phân cấp kết tụ (agglomerative) hoạt động thế nào?

Giả sử có \(n\) user. Ban đầu mỗi user là một cụm. Lặp:

1. Tính khoảng cách giữa các cụm theo **linkage** đã chọn.
2. Chọn **cặp cụm gần nhất** theo tiêu chí đó.
3. Nhập chúng thành cụm mới.
4. Cập nhật khoảng cách giữa cụm mới với các cụm còn lại.
5. Tiếp tục cho tới khi còn một cụm chứa toàn bộ \(n\) user.

Nếu không có ràng buộc bổ sung, thuật toán thực hiện **\(n-1\) lần nhập**; cây có các nhóm con lồng nhau. Khi “cắt cây” ở một độ cao hoặc chọn \(k\), ta nhận được phân hoạch của những đối tượng ban đầu.

### 5.1. Agglomerative và divisive

- **Agglomerative:** từ các điểm riêng lẻ tới một cây chung; ví dụ `scipy.cluster.hierarchy.linkage` và `stats::hclust` trong R.
- **Divisive:** bắt đầu từ toàn bộ dataset rồi chia tách dần theo quy tắc; cách chia và objective khác nhau tùy thuật toán. Không đồng nhất mọi divisive hierarchy với việc chạy ngược agglomerative.

Bài tập trung **agglomerative** vì phổ biến và dễ quan sát quá trình nhập cụm, nhưng cần hiểu mỗi cây phụ thuộc thuật toán.

### 5.2. Tính chất lồng nhau và giới hạn

Khi cây agglomerative đã dựng, một cụm ở mức cắt `k=5` sẽ nằm trọn trong một cụm cha ở mức `k=4`. Đó là ưu điểm để hiểu **quan hệ nhóm con – nhóm lớn**.

Tuy nhiên, cây tham lam kiểu agglomerative **không xem lại quyết định nhập trước**: một lần gộp sớm sai do noise có thể ảnh hưởng toàn bộ nhánh sau. Vì vậy không nên xem dendrogram như một “sơ đồ cây thật” của thế giới, mà là cấu trúc **theo khoảng cách và linkage**.

## 6. Bốn quy tắc linkage quan trọng

Gọi \(A,B\) là hai cụm. Các quy tắc dưới đây định nghĩa “gần nhau giữa hai nhóm” theo cách khác nhau.

### 6.1. Single linkage: khoảng cách hai điểm gần nhất

\[
D_{\mathrm{single}}(A,B)
=
\min_{i\in A,\ j\in B}d(i,j).
\]

Đặc điểm:
- Có thể kết nối các điểm theo **chuỗi (chaining)**.
- Nhạy với một “cầu nối” giữa hai nhóm lớn: chỉ một cặp rất gần đã khiến nhóm nhập.
- Có thể phù hợp khi quan tâm kết nối địa phương/nhánh kéo dài; có liên hệ với cấu trúc minimum spanning tree khi dùng khoảng cách phù hợp.

**Rủi ro diễn giải:** Nhóm \(A\) và \(B\) nhập nhau sớm **không có nghĩa mọi thành viên trong hai nhóm đều giống nhau**; chỉ có một cặp gần.

### 6.2. Complete linkage: khoảng cách hai điểm xa nhất

\[
D_{\mathrm{complete}}(A,B)
=
\max_{i\in A,\ j\in B}d(i,j).
\]

Đặc điểm:
- Ưu tiên các cụm **tương đối chặt** theo đường kính.
- Ít bị chaining hơn single.
- Có thể nhạy với outlier vì một điểm rất xa làm khoảng cách tối đa lớn.

**Rủi ro diễn giải:** Hai cụm nhập ở độ cao lớn có thể chỉ vì **một cặp cực trị**, không đồng nghĩa mọi thành viên đều xa nhau như thế.

### 6.3. Average linkage: trung bình khoảng cách các cặp

\[
D_{\mathrm{average}}(A,B)
=
\frac{1}{|A||B|}
\sum_{i\in A}\sum_{j\in B}d(i,j).
\]

Đặc điểm:
- Là một lựa chọn cân bằng giữa single/complete cho nhiều tình huống.
- Phản ánh khoảng cách trung bình giữa **mọi cặp điểm liên cụm**.
- Kết quả vẫn phụ thuộc scale, metric, distribution và cỡ nhóm.

Không đồng nhất average linkage với **khoảng cách giữa hai trung bình vector**; đó là một phép đo khác.

### 6.4. Ward linkage: tăng tổng bình phương sai lệch nội cụm

Với vector Euclidean \(x_i\), đặt tổng bình phương sai lệch nội cụm của \(A\):

\[
W(A)=\sum_{i\in A}\|x_i-\bar x_A\|_2^2.
\]

Nếu nhập \(A\) và \(B\), mức tăng:

\[
\Delta W(A,B)
=
W(A\cup B)-W(A)-W(B)
=
\frac{|A||B|}{|A|+|B|}
\|\bar x_A-\bar x_B\|_2^2.
\]

Ward chọn cặp có **mức tăng \(\Delta W\) nhỏ nhất** ở mỗi bước. Kết quả thường ưu tiên nhóm tương đối gọn theo Euclidean/variance criterion. Một số thư viện thể hiện **chiều cao của Ward** bằng cách biến đổi từ \(\Delta W\) (ví dụ SciPy dùng tỷ lệ \(\sqrt{2\Delta W}\) trong chuẩn Euclidean); **không đọc chiều cao Ward như chính \(\Delta W\) nếu chưa kiểm tra convention của thư viện**.

**Không tùy tiện dùng Ward với cosine/Gower dissimilarity** rồi giải thích như tối thiểu hóa variance Euclidean. Ward được thiết kế cho cấu trúc Euclidean; nếu có khoảng cách riêng, chọn linkage tương thích và nêu giả định.

### 6.5. So sánh nhanh các linkage

| Linkage | Khoảng cách giữa cụm | Cấu trúc thường thấy | Cần đề phòng |
| --- | --- | --- | --- |
| **Single** | Cặp gần nhất | Nhóm kéo dài, dây nối | Chaining/bridge points |
| **Complete** | Cặp xa nhất | Cụm tương đối gọn | Outlier và đường kính lớn |
| **Average** | Trung bình mọi cặp | Thỏa hiệp | Vẫn nhạy với scale, density |
| **Ward** | Tăng within-cluster SSE nhỏ nhất | Nhóm gọn quanh tâm Euclidean | Cỡ cụm, outliers, hình dạng, metric |

**Chọn linkage theo cơ chế “gần nhau” có ý nghĩa trong dữ liệu**, không chạy bốn phương pháp rồi chỉ công bố phương pháp tạo hình đẹp nhất mà không báo selection.


## 7. Ví dụ tính tay với năm điểm: cùng dữ liệu, linkage khác độ cao

Trước khi phân cụm người dùng có nhiều feature, hãy xét năm điểm hai chiều đã được biểu diễn trên cùng thang đo:

| Điểm | \(x\) | \(y\) | Nhóm hình học trực quan |
| --- | ---: | ---: | --- |
| **A** | 0 | 0 | Cạnh B |
| **B** | 0 | 2 | Cạnh A |
| **C** | 3 | 0 | Cạnh D |
| **D** | 3 | 2 | Cạnh C |
| **E** | 8 | 1 | Điểm xa hơn |

### 7.1. Khoảng cách Euclidean cần dùng

\[
d(A,B)=2,\qquad d(C,D)=2.
\]

\[
d(A,C)=3,\quad d(B,D)=3,
\]

\[
d(A,D)=d(B,C)=\sqrt{13}\approx3{,}606.
\]

\[
d(C,E)=d(D,E)=\sqrt{26}\approx5{,}099,
\]

\[
d(A,E)=d(B,E)=\sqrt{65}\approx8{,}062.
\]

Hai cặp gần nhất có cùng khoảng cách **2**: A–B và C–D. Thuật toán có thể chọn **A–B trước** hoặc **C–D trước** tùy quy tắc xử lý hòa; đây không phải hai kết luận nghiệp vụ khác nhau. Sau hai bước sẽ có các cụm \(\{A,B\}\), \(\{C,D\}\) và \(\{E\}\).

### 7.2. Nếu dùng single linkage

Khoảng cách giữa hai cặp:

\[
D_{\mathrm{single}}(AB,CD)
=\min\{3,\sqrt{13},\sqrt{13},3\}
=\boxed{3}.
\]

Sau khi gộp thành \(ABCD\), khoảng cách tới \(E\):

\[
D_{\mathrm{single}}(ABCD,E)
=\boxed{\sqrt{26}\approx5{,}099}.
\]

Thứ tự theo độ cao: gộp A–B và C–D ở 2, gộp hai cặp ở **3**, cuối cùng nối E ở khoảng **5,099**. Single chỉ nhìn **hai điểm gần nhất** giữa các cụm.

### 7.3. Nếu dùng complete linkage

\[
D_{\mathrm{complete}}(AB,CD)
=\max\{3,\sqrt{13},\sqrt{13},3\}
=\boxed{\sqrt{13}\approx3{,}606}.
\]

\[
D_{\mathrm{complete}}(ABCD,E)
=\boxed{\sqrt{65}\approx8{,}062}.
\]

Cùng cấu trúc hai cặp nhỏ và E tách riêng, nhưng chiều cao nhập cuối **8,062**, khác single vì complete nhìn **cặp xa nhất**.

### 7.4. Nếu dùng average linkage

Giữa AB và CD có bốn cặp liên cụm:

\[
D_{\mathrm{average}}(AB,CD)
=\frac{3+\sqrt{13}+\sqrt{13}+3}{4}
=\frac{3+\sqrt{13}}{2}
\approx\boxed{3{,}303}.
\]

Giữa ABCD và E có bốn cặp:

\[
D_{\mathrm{average}}(ABCD,E)
=\frac{2\sqrt{65}+2\sqrt{26}}{4}
=\frac{\sqrt{65}+\sqrt{26}}{2}
\approx\boxed{6{,}581}.
\]

**Single = 5,099; average = 6,581; complete = 8,062** là ba **chiều cao nhập cuối của cùng dữ liệu** nhưng theo ba định nghĩa khác nhau. **Không so độ cao tuyệt đối giữa các linkage như thể chúng có chung một thước đo hợp nhất.**

### 7.5. Nếu dùng Ward

Sau khi gộp hai cặp có khoảng cách 2, mỗi cặp có trọng tâm:

\[
\bar x_{AB}=(0,1),\qquad \bar x_{CD}=(3,1).
\]

Với hai cụm có kích thước 2:

\[
\Delta W(AB,CD)
=\frac{2\cdot2}{2+2}\cdot3^2
=\boxed{9}.
\]

Nếu gộp toàn bộ ABCD với E, trọng tâm ABCD là \((1{,}5,1)\), độ lệch với E là \(6{,}5\):

\[
\Delta W(ABCD,E)
=\frac{4\cdot1}{4+1}\cdot6{,}5^2
=\boxed{33{,}8}.
\]

Trong quy ước chiều cao của **SciPy linkage Ward** cho Euclidean, các chiều cao tương ứng là:

\[
h_{AB,CD}=\sqrt{2\cdot9}\approx\boxed{4{,}243},
\]

\[
h_{ABCD,E}=\sqrt{2\cdot33{,}8}\approx\boxed{8{,}222}.
\]

Điều phải nhớ là **Ward chọn cặp làm tăng within-cluster SSE ít nhất**, và chiều cao vẽ phải được đọc theo **convention của thuật toán**. Không nhầm SSE tăng 9 với chiều cao 9.

### 7.6. Bài học từ năm điểm

- Các cặp **A–B**, **C–D** gần nhau trong cả bốn cách xét.
- \(E\) nhập muộn ở mức cây lớn vì xa các điểm còn lại theo cách biểu diễn này.
- Khoảng cách nhập hai cặp **AB/CD** khác nhau giữa single, average, complete và Ward.
- Với **k=3**, có thể lấy \(\{A,B\}\), \(\{C,D\}\), \(\{E\}\).
- Với **k=2**, có thể lấy \(\{A,B,C,D\}\) và \(\{E\}\).

**Không nên suy \(E\) là “người dùng bất thường có vấn đề”** chỉ vì điểm nằm xa trên hai chiều giả định: E có thể là một phân khúc giá trị cao, một trường hợp hợp lệ nhưng hiếm, hoặc noise. Cần xem ý nghĩa feature và nguồn.

## 8. Đọc dendrogram: chiều cao và quan hệ nhóm con

Một dendrogram thường trình bày:
- **Lá (leaves):** đối tượng hoặc nhóm được rút gọn.
- **Nhánh nối:** hai cụm được hợp nhất.
- **Độ cao nút nhập (merge height):** giá trị linkage tại bước nhập.
- **Đường cắt ngang:** chọn một mức độ cao, các nhánh còn tách ra là các cụm ở mức đó.

Sơ đồ ý tưởng với năm điểm:

~~~text
                nhập cuối cùng (E với ABCD)
                           |
           +---------------+-------------+
           |                             |
      nhóm ABCD                          E
           |
       nhập AB-CD
        /       \
       AB       CD
      /  \     /  \
     A    B   C    D
~~~

Đây là **sơ đồ quan hệ lồng nhau**, không phải biểu đồ theo độ cao tỉ lệ. Muốn so khoảng cách chính xác phải dùng dendrogram có **trục độ cao và linkage quy định rõ**.

### 8.1. Quy tắc đọc cây

1. Đọc **trục cao**: nhánh nào nhập ở độ cao thấp hơn thì **gần hơn theo linkage đang dùng**.
2. Dõi xuống lá để biết **cụm chứa những người nào**.
3. Chọn mức cắt, xem bao nhiêu nhánh chưa nhập và thành viên mỗi nhánh.
4. Nếu muốn biết hai user thuộc chung cụm ở mức nào, tìm **nút tổ tiên chung thấp nhất** của hai lá.
5. Muốn đọc “nhóm con trong nhóm lớn”, cắt cùng cây ở hai mức, đối chiếu tập thành viên.
6. Ghi metric và scaling khi diễn giải; cây không tồn tại độc lập với các lựa chọn ấy.

### 8.2. Thứ tự trái–phải của lá không thể hiện khoảng cách chính xác

Một nhánh có thể **xoay các lá** mà không đổi các lần nhập cụm. Vì thế, hai lá nằm cạnh nhau trên hình **không nhất thiết là cặp gần nhất theo khoảng cách gốc**, và hai lá vẽ ở hai phía xa nhau theo chiều ngang **không nhất thiết xa về dữ liệu**.

Chỉ trục cao, cấu trúc ancestor và khoảng cách đã chọn là căn cứ cho quan hệ. Các tùy chọn sắp xếp lá để biểu đồ đẹp hoặc giảm độ dài đường nối **không tự thay đổi cluster membership của cây**.

### 8.3. Độ cao lớn có nghĩa “khác bản chất” không?

Không. Độ cao chỉ là **mức dissimilarity/criterion khi nhập** theo feature, metric, linkage và scale. Một lần nhập ở độ cao 8 không có nghĩa “hai nhóm khác nhau 8 lần về nhu cầu thuê” hoặc “cách nhau tám ngày”. Đặc biệt:
- Chiều cao khác nhau giữa **Ward** và **single** không so trực tiếp.
- Cây cùng linkage nhưng scaler khác có thể có độ cao khác.
- Hai nhóm bị tách ở một độ cao không chứng minh có ranh giới tự nhiên trong quần thể, vì noise và sample size có thể làm cây thay đổi.

### 8.4. Cophenetic distance là gì?

**Cophenetic distance** giữa hai điểm là **độ cao nút nhập đầu tiên khi hai điểm nằm cùng một cụm** trên cây. Nó là một phép xấp xỉ các khoảng cách gốc dưới cấu trúc phân cấp.

Có thể tính **cophenetic correlation** giữa các khoảng cách gốc và cophenetic distances để xem cây mô tả mức dissimilarity ban đầu tốt đến đâu. Nhưng tương quan cao **không tự chứng minh cụm có ích hoặc ổn định** và không thay kiểm tra với dữ liệu/đích nghiệp vụ.

## 9. Chọn số cụm \(k\) hoặc ngưỡng cắt như thế nào?

Một dendrogram chứa **nhiều mức phân giải**. Chọn \(k=3\) tức cắt cây tại một mức để còn ba cụm; chọn \(k=5\) có nhiều nhóm con hơn. Không có lý do bắt buộc “k càng lớn càng tốt”.

### 9.1. Nhìn khoảng trống giữa các lần nhập

Nếu một cây có nhiều lần nhập ở độ cao nhỏ, sau đó có **bước tăng rõ** trước khi gộp những nhóm lớn, một mức cắt trước lần nhập cao ấy có thể là lựa chọn để xem. Nhưng:
- Bước nhảy lớn có thể do **một outlier**.
- Ward chiều cao phụ thuộc cỡ nhóm và scale.
- Nhìn hình rồi chọn đúng \(k\) cho câu chuyện mong muốn gây **confirmation bias**.
- Với khoảng cách gần như liên tục, không nhất thiết có ngưỡng tách rõ.

**Hãy coi bước nhảy là gợi ý**, không là kiểm định tồn tại đúng ba phân khúc tự nhiên.

### 9.2. Silhouette score

Với mỗi điểm \(i\):
- \(a(i)\): trung bình khoảng cách tới những điểm **cùng cụm**.
- \(b(i)\): trung bình khoảng cách nhỏ nhất tới một **cụm khác**.

\[
s(i)=\frac{b(i)-a(i)}{\max\{a(i),b(i)\}}.
\]

Silhouette thường thuộc \([-1,1]\); lớn hơn thường biểu thị tách biệt tốt theo **metric đang dùng**. Một điểm trong cụm chỉ có một thành viên được một số thư viện gán silhouette = 0 theo quy ước; cần xem trường hợp singleton và cách tính.

**Giới hạn:** Silhouette ưu ái cấu trúc tương đối gọn và có thể không phù hợp cluster hình phức tạp/chênh mật độ; nó không cho biết nhóm có ý nghĩa kinh doanh hay không. Nếu dùng khoảng cách Euclidean để phân cụm nhưng đánh silhouette bằng cosine, phải giải thích đây là **một tiêu chuẩn đánh giá khác**, không tự so tương đồng.

### 9.3. Độ ổn định và tái lập

Thử độ nhạy của phân cụm khi:
- Thay đổi hợp lý phương pháp scale hoặc thêm `log1p`.
- Lấy mẫu lại những người dùng hoặc bỏ một vài quan sát.
- Đo ở một tuần/khung thời gian khác nhưng giữ feature contract.
- Thử single/average/complete/Ward trên cùng ma trận feature với các giả định tương thích.
- Kiểm tra nhiễu nhỏ trong dữ liệu, nhất là khi nhiều điểm gần ranh cụm.

Có thể dùng **Adjusted Rand Index (ARI)** giữa hai bộ nhãn trên **cùng đối tượng** để so mức nhất quán phân hoạch mà không phụ thuộc tên nhãn; ARI gần 1 khi phân hoạch giống nhau, gần 0 dưới baseline ngẫu nhiên của chỉ số. Dùng resampling phải xử lý đúng điểm trùng, các ID chung và quy trình refit; không so ARI trên hai tập user khác nhau như thể chúng có thứ tự tương ứng.

### 9.4. Số cụm còn là quyết định vận hành

Nếu chia ra **12 cụm** mà mỗi cụm có 2 user và mỗi cụm cần một thông điệp riêng, kết quả có thể không triển khai được. Cân nhắc:
- Số người của mỗi cụm, phân bố theo platform/region.
- Khả năng mô tả **ngắn, dựa trên hành vi quan sát được**.
- Nhóm có phân biệt được các nhu cầu hành động?
- Nhóm có **đủ lớn để kiểm chứng** kết quả sau can thiệp?
- Cấu trúc và hồ sơ có ổn định theo kỳ hay không?
- Có cụm rủi ro/nhạy cảm cần hạn chế sử dụng?

**Ưu tiên một mức cắt có ý nghĩa và đáng tin**, không tối đa hóa một score rồi dùng số cụm một cách máy móc.

## 10. Dataset giả định: 12 người dùng, ba kiểu hành vi tương tác

*Dataset này độc lập với ví dụ hình học năm điểm ở phần 7. Không cộng hoặc so độ cao dendrogram giữa hai bộ số.*

Giả sử có 12 user đã có **đủ 30 ngày hoạt động khả dụng** trước mốc chốt \(T_0\), không phải bot/test, và ba feature đã được đối soát server/event contract. Số lần là **business action hợp lệ**, không phải số raw delivery logs. Dữ liệu được **cố ý thiết kế tách tương đối rõ** để dạy cách đọc cấu trúc cây, không phải bằng chứng sản phẩm thật tự nhiên có ba nhóm.

| User | Views 30d | Saved searches 30d | Accepted contacts 30d |
| --- | ---: | ---: | ---: |
| u01 | 2 | 0 | 0 |
| u02 | 3 | 0 | 0 |
| u03 | 4 | 1 | 0 |
| u04 | 5 | 1 | 1 |
| u05 | 10 | 2 | 2 |
| u06 | 11 | 3 | 2 |
| u07 | 12 | 3 | 3 |
| u08 | 13 | 4 | 3 |
| u09 | 24 | 7 | 6 |
| u10 | 25 | 7 | 7 |
| u11 | 26 | 8 | 7 |
| u12 | 28 | 9 | 8 |

### 10.1. Vì sao không đưa `user_id` vào khoảng cách?

`user_id` là khóa nhận diện, không phải feature hành vi. Nếu mã `u01`...`u12` được biến thành 1...12 rồi đưa vào clustering, thuật toán có thể “phát hiện” nhóm theo **thứ tự ID**, một cấu trúc hoàn toàn vô nghĩa về kinh doanh.

Tương tự, không đưa `cohort_label`, `experiment_arm` hay `future_conversion` vào cùng ma trận nếu mục tiêu là phân khúc thuần hành vi trước \(T_0\). Các thuộc tính này có thể dùng **để kiểm tra hồ sơ sau**, nếu hợp pháp và có định nghĩa rõ.

### 10.2. Quy trình chuẩn hóa trong ví dụ

1. Xác nhận mọi user có cùng cửa sổ 30 ngày và feature count hợp lệ.
2. Lấy ba cột `views_30d`, `saved_30d`, `contacts_30d`.
3. Dùng **z-score StandardScaler** trên dataset giả định này.
4. Tính khoảng cách Euclidean.
5. Chạy Ward hierarchical clustering.
6. Vẽ dendrogram, cắt tại \(k=2,3,4\) để quan sát mức phân giải.
7. Mô tả cluster bằng **giá trị gốc** để người kinh doanh hiểu số lần, không chỉ trung bình z-score.

Với bộ số được cố tình tách, tại `k=3` thường quan sát ba nhóm gần tương ứng **u01–u04**, **u05–u08** và **u09–u12**. Điều này phải được xác nhận từ kết quả code khi thực hành, không dùng các nhóm dự kiến như **ground-truth labels** cho một kiểm định mô hình.

### 10.3. Hồ sơ các nhóm theo dải giá trị gốc

| Nhóm trực quan giả định | Views/user | Saved/user | Contacts/user | Ý nghĩa mô tả |
| --- | --- | --- | --- | --- |
| **Hoạt động thấp** (u01–u04) | 2–5 | 0–1 | 0–1 | Ít tương tác trong cửa sổ |
| **Hoạt động trung bình** (u05–u08) | 10–13 | 2–4 | 2–3 | Có nhiều hình thức tương tác hơn |
| **Hoạt động cao** (u09–u12) | 24–28 | 7–9 | 6–8 | Tương tác dày trong cửa sổ |

**Đây là tên mô tả theo dữ liệu**, chưa phải “khách không có nhu cầu”, “khách chất lượng cao” hoặc “sắp hoàn tất giao dịch”. Nhóm ít xem có thể đã tìm được nhà từ trước, chưa đủ thời gian chú ý, hoặc bị lỗi theo dõi; nhóm xem nhiều có thể gặp khó khăn vì chưa tìm được tài sản phù hợp.

## 11. Đọc quan hệ giữa ba nhóm và các nhóm con

Giả sử kết quả Ward từ bộ 12 user tạo ba nhánh lớn như bảng phần 10.

### 11.1. Hỏi “nhóm nào gần nhau hơn?”

Theo ba feature đã chuẩn hóa, nhóm hoạt động thấp và trung bình có **khoảng cách hành vi nhỏ hơn** so với khoảng cách từ nhóm trung bình tới nhóm rất cao. Vì thế ở một mức cắt thô như `k=2`, cây Ward có thể gộp **nhóm thấp và trung bình** thành một nhánh lớn, trong khi nhóm cao ở nhánh còn lại.

**Diễn giải đúng:**

> “Theo mức chênh lệch của ba feature sau chuẩn hóa và Ward linkage, hoạt động thấp và trung bình gần nhau ở một mức phân giải thô hơn nhóm hoạt động cao.”

**Không diễn giải:**

> “Nhóm trung bình sẽ tiến hóa thành nhóm cao” hoặc “nhóm thấp sẽ tự động lên nhóm trung bình.”

Dendrogram thể hiện **quan hệ tương đồng**, không phải **lộ trình thời gian hoặc trạng thái chuyển đổi**. Để phân tích người dùng chuyển nhóm theo thời gian, cần dữ liệu longitudinal và một phương pháp gán cụm nhất quán giữa các kỳ.

### 11.2. Đọc nhóm con ở `k=4` hay `k=5`

Nếu cắt cây sâu hơn, một nhánh có thể tách thành hai nhóm con. Ví dụ trong vùng hoạt động thấp:
- Một tiểu nhóm có **0 contacts**.
- Một tiểu nhóm có **1 contact** và nhiều views/saves hơn.

Đây là ví dụ **giả thuyết profile** cần kiểm tra bằng nhãn và member list của cây; không suy cấu trúc tiểu nhóm chỉ từ dự kiến khi chưa chạy thuật toán. Cần hỏi:
- Sự tách đó có được hỗ trợ bởi nhiều user hay chỉ một outlier?
- Nhóm con có khác thật về metric ngoài ba feature đã dùng không?
- Nếu tăng `k`, khả năng giải thích và sự ổn định tăng hay giảm?
- Sự tách nhỏ có dẫn tới **hai hành động sản phẩm khác nhau** không?

### 11.3. Quan hệ “gần” không phải độ tương tự ở mọi đặc trưng

Một user có số views giống nhóm cao nhưng contacts gần nhóm thấp có thể nối vào một nhánh theo **trọng số khoảng cách tổng**. Vì vậy không được nói “mọi người trong cụm giống nhau ở mọi chiều”. Hãy kiểm tra:
- Phân phối từng feature trong cluster.
- Khoảng chồng lấn giữa cluster profiles.
- Outlier và những điểm gần ranh cụm.
- Những feature không dùng để phân cụm nhưng có ý nghĩa nghiệp vụ (chỉ làm validation nếu phù hợp).

## 12. Cluster profile: gắn nhãn hành vi sau khi xem dữ liệu gốc

Một báo cáo kết quả phân cụm nên có ít nhất:

| Nội dung | Cách trình bày | Rủi ro nếu thiếu |
| --- | --- | --- |
| **N mỗi cluster** | `n` và phần trăm tổng user | Cụm nhỏ bị phóng đại ý nghĩa |
| **Median/mean của feature** | Views, saves, contacts theo đơn vị gốc | Không biết nhãn dựa vào đâu |
| **Phân phối trong cụm** | IQR, p10–p90, boxplot | Trung bình che user bất thường |
| **Hồ sơ so toàn bộ quần thể** | Chênh lệch với baseline, có denominator | Không thấy feature nào nổi bật |
| **Độ ổn định** | Khi scale, lấy mẫu/đổi kỳ | Nhãn nhóm dễ đổi |
| **Tính vận hành** | Nhóm nào nhận action, quy tắc xác định | Không triển khai được |
| **Quality check** | Missing/tracking, app mix, eligible days | Cluster phản ánh data bug |
| **Outcome ngoài mô hình** | Retention/accepted request giai đoạn sau | Tránh validation vòng tròn |
| **Giới hạn** | Mẫu, feature set, linkage, không nhân quả | Overclaim |

### 12.1. Tên nhóm nên phản ánh điều đo được

Tên có căn cứ:
- “Ít tương tác 30 ngày”.
- “Tương tác vừa, có lưu và liên hệ”.
- “Tương tác đa dạng và thường xuyên”.

Tên cần thận trọng:
- “Khách không nghiêm túc”.
- “Khách sẵn sàng ký hợp đồng”.
- “Người có thu nhập cao”.
- “Người dễ bị thuyết phục”.

Các nhãn thận trọng phía dưới **không được đo** từ ba count feature và có thể gây thiên lệch. Không dùng nhãn như sự thật về một cá nhân hoặc làm cơ sở cho quyết định ảnh hưởng quyền lợi khi chưa có thẩm định phù hợp.

### 12.2. Outcome ngoài tập đặc trưng để tránh validation vòng tròn

Nếu phân cụm bằng **contacts_30d**, phát hiện nhóm “hoạt động cao” có contacts_30d cao là **đặc điểm đương nhiên do input**, không chứng minh cluster có giá trị dự báo.

Một kiểm chứng phù hợp hơn:
- Tại \(T_0\), fit scaler/cây trên lịch sử 30 ngày.
- Lấy chỉ số **retained_next_30d** hoặc **qualified_request_next_30d** sau \(T_0\).
- So outcome giữa cụm trên cùng eligibility/horizon, có n và độ bất định.
- Ghi rõ so sánh **quan sát**, vì cluster membership không được randomize và có thể liên quan biến nền.

Nếu muốn dùng cluster để nhắm hành động, thử nghiệm can thiệp phải xác định đúng quần thể, quyền riêng tư và thiết kế đánh giá; **cụm có outcome cao không chứng minh việc nhắm họ sẽ tạo hiệu quả lớn nhất**.


## 13. Python: Ward clustering, dendrogram và hồ sơ nhóm

Ví dụ sau sử dụng **Python 3**, `pandas`, `numpy`, `scipy`, `scikit-learn` và `matplotlib`. Nó tạo dữ liệu ngay trong mã, không đọc file hoặc truy cập hệ thống thật. Mục tiêu là tái tạo từ bảng 12 user:
- Chuẩn hóa ba feature.
- Dựng cây Ward từ khoảng cách Euclidean.
- Cắt cây tại `k=2,3,4`.
- So sánh hai mức phân giải của **cùng một cây**.
- In cluster profiles và chỉ số silhouette.
- Vẽ dendrogram có trục height.

~~~python
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt

from scipy.cluster.hierarchy import linkage, dendrogram, fcluster
from scipy.spatial.distance import pdist
from scipy.cluster.hierarchy import cophenet

from sklearn.preprocessing import StandardScaler
from sklearn.metrics import silhouette_score, adjusted_rand_score


# 1) Dữ liệu giả định: một user = một hàng, đủ cửa sổ 30 ngày.
users = pd.DataFrame([
    ("u01", 2, 0, 0),
    ("u02", 3, 0, 0),
    ("u03", 4, 1, 0),
    ("u04", 5, 1, 1),
    ("u05", 10, 2, 2),
    ("u06", 11, 3, 2),
    ("u07", 12, 3, 3),
    ("u08", 13, 4, 3),
    ("u09", 24, 7, 6),
    ("u10", 25, 7, 7),
    ("u11", 26, 8, 7),
    ("u12", 28, 9, 8),
], columns=[
    "user_id", "views_30d", "saved_30d", "contacts_30d"
])

feature_cols = ["views_30d", "saved_30d", "contacts_30d"]
assert len(users) == 12
assert users["user_id"].is_unique
assert users[feature_cols].notna().all().all()
assert (users[feature_cols] >= 0).all().all()

# 2) Giữ feature matrix và params scaler có thể tái tạo.
X_raw = users[feature_cols].to_numpy(dtype=float)
scaler = StandardScaler()
X = scaler.fit_transform(X_raw)

assert X.shape == (12, 3)
assert np.isfinite(X).all()

# 3) Ward + Euclidean trên cùng standardized feature space.
Z = linkage(
    X, method="ward", metric="euclidean",
    optimal_ordering=True
)

# Z có n-1 hàng và bốn cột:
# cluster_a, cluster_b, merge_height, number_of_leaves.
assert Z.shape == (len(users) - 1, 4)

# 4) Cắt cùng một cây ở các mức phân giải.
labels_k2 = fcluster(Z, t=2, criterion="maxclust")
labels_k3 = fcluster(Z, t=3, criterion="maxclust")
labels_k4 = fcluster(Z, t=4, criterion="maxclust")

users["cluster_k3"] = labels_k3
users["cluster_k2"] = labels_k2

print("User assignments at k=3:")
print(users[["user_id", "cluster_k3", "cluster_k2"]])

print("Membership relation k=3 inside k=2:")
print(pd.crosstab(users["cluster_k3"], users["cluster_k2"]))

# 5) Cluster profiles bằng đơn vị gốc, không dùng z-score.
profile = (
    users.groupby("cluster_k3", as_index=False)
    .agg(
        n=("user_id", "size"),
        median_views=("views_30d", "median"),
        median_saved=("saved_30d", "median"),
        median_contacts=("contacts_30d", "median"),
        min_views=("views_30d", "min"),
        max_views=("views_30d", "max"),
    )
    .sort_values("median_views")
)
profile["share"] = profile["n"] / len(users)
print("Cluster profiles sorted by activity:")
print(profile.to_string(index=False))

# 6) Chỉ số nội tại là gợi ý, không là nhãn ground truth.
scores = {}
for k, labels in [
    (2, labels_k2), (3, labels_k3), (4, labels_k4)
]:
    if 1 < len(np.unique(labels)) < len(users):
        scores[k] = silhouette_score(
            X, labels, metric="euclidean"
        )
print("Silhouette scores:", scores)

# 7) Correlation giữa original distances và
#    cophenetic distances của cây (không phải external validity).
coph_corr, _ = cophenet(
    Z, pdist(X, metric="euclidean")
)
print("Cophenetic correlation:", coph_corr)

# 8) Vẽ dendrogram có height theo Ward, nhãn user.
fig, ax = plt.subplots(figsize=(10, 5))
dendrogram(
    Z,
    labels=users["user_id"].tolist(),
    leaf_rotation=90,
    ax=ax,
)
ax.set_title("Ward hierarchical clustering — standardized behavior")
ax.set_ylabel("Ward merge height (standardized Euclidean)")
ax.set_xlabel("User (leaf order is not an ordinal rank)")
plt.tight_layout()
plt.show()

# 9) Stability minh họa: thêm nhiễu nhỏ rồi refit
#    trên CÙNG 12 user, so partition bằng ARI.
#    Đây là stress test trên dữ liệu giả, không phải
#    external validation hay bootstrap population inference.
rng = np.random.default_rng(2026)
ari_values = []
for _ in range(30):
    X_noisy = X + rng.normal(
        loc=0.0, scale=0.08, size=X.shape
    )
    Z_noisy = linkage(
        X_noisy, method="ward", metric="euclidean"
    )
    noisy_labels = fcluster(
        Z_noisy, t=3, criterion="maxclust"
    )
    ari_values.append(
        adjusted_rand_score(labels_k3, noisy_labels)
    )
print("Mean perturbation ARI:", np.mean(ari_values))
print("Min perturbation ARI:", np.min(ari_values))
~~~

### 13.1. Đọc kết quả, không đọc nhãn `cluster_id` như thứ hạng

Các nhãn `1`, `2`, `3` có thể đổi khi thay thứ tự dữ liệu hoặc implementation. Muốn đặt tên “ít”, “vừa”, “cao” hãy nhìn **median_views / median_saved / median_contacts** trong `profile` sau khi gán cụm.

Với dữ liệu được cố ý tách rõ, kết quả `k=3` dự kiến gần **ba nhóm bốn người** ở phần 10, nhưng cần xem member list thực tế. Bài không coi nhãn được dự đoán trước là bằng chứng thuật toán luôn tìm được đúng ba phân khúc trong dữ liệu thật.

### 13.2. Cách đọc `Z`

Trong SciPy, một hàng của linkage matrix chứa:
- Hai ID của các cụm được nhập.
- `merge_height`.
- Số quan sát gốc bên dưới cụm mới.

ID từ `0` đến `n−1` đại diện cho **lá ban đầu**; ID mới sinh sau mỗi lần gộp. Muốn giải thích một bước nhập, cần truy ngược **các member IDs** của hai nhánh thay vì coi chỉ số cụm mới là một user thật.

### 13.3. Kết quả ở `k=2` giúp đọc quan hệ giữa nhóm `k=3`

`pd.crosstab(cluster_k3, cluster_k2)` cho biết **hai cụm con nào thuộc cùng một cụm cha** khi cắt cùng cây ở mức thô hơn. Các nhãn có thể khác số nên hãy đọc:
- Cụm `k=3` gồm những người nào?
- Tất cả những người ấy thuộc cụm `k=2` nào?
- Hai cụm `k=3` nào cùng thuộc một cụm `k=2`?
- Hồ sơ của nhóm cha có che mất khác biệt nào giữa hai nhóm con?

Đây là cách đọc **quan hệ lồng nhau**, không phải so sánh chỉ một con số score.

### 13.4. Về `optimal_ordering=True`

Tùy chọn này có thể sắp lại thứ tự các lá trong dendrogram để một số cặp lá kề nhau nhìn hợp lý hơn, nhưng **không biến thứ tự ngang thành thứ hạng hành vi**. Nó cũng có chi phí xử lý bổ sung; dữ liệu lớn có thể không nên bật. Nếu hai hình dendrogram có thứ tự lá khác nhưng cùng phân hoạch/độ cao, không mặc định mô hình đã đổi.

### 13.5. Vì sao không chỉ chọn `k` có silhouette cao nhất?

Silhouette đo cấu trúc dưới Euclidean trong feature space đã chuẩn hóa. Nó không biết:
- User có nhu cầu thuê thật hay không.
- Nhóm có ổn định qua mùa vụ không.
- Nhóm đủ quy mô để triển khai chiến dịch không.
- Có bias theo platform hoặc missing data không.
- Cụm có phân biệt outcome ngoài mô hình không.

Nên báo **silhouette + dendrogram + cluster size/profile + stability + business decision**, không chỉ một score.

## 14. R base: `dist`, `hclust`, `cutree` và đọc quan hệ nhóm

R có thể làm phân cụm phân cấp với `stats::dist`, `stats::hclust` và `stats::cutree` mà không bắt buộc cài thêm package. Ví dụ sử dụng cùng 12 user và ba feature trong phần Python.

~~~r
users <- data.frame(
  user_id = sprintf("u%02d", 1:12),
  views_30d = c(2, 3, 4, 5, 10, 11, 12, 13, 24, 25, 26, 28),
  saved_30d = c(0, 0, 1, 1, 2, 3, 3, 4, 7, 7, 8, 9),
  contacts_30d = c(0, 0, 0, 1, 2, 2, 3, 3, 6, 7, 7, 8),
  stringsAsFactors = FALSE
)

features <- c("views_30d", "saved_30d", "contacts_30d")
stopifnot(
  nrow(users) == 12L,
  length(unique(users$user_id)) == 12L,
  all(complete.cases(users[, features])),
  all(as.matrix(users[, features]) >= 0)
)

# 1) Chuẩn hóa, khoảng cách Euclidean, Ward.D2.
scaled <- scale(users[, features])
d <- dist(scaled, method="euclidean")
hc <- hclust(d, method="ward.D2")

stopifnot(length(hc$height) == 11L)
print(hc$height)

# 2) Cắt cùng cây ở k = 2, 3, 4.
cluster_k2 <- cutree(hc, k=2)
cluster_k3 <- cutree(hc, k=3)
cluster_k4 <- cutree(hc, k=4)

users$cluster_k2 <- cluster_k2
users$cluster_k3 <- cluster_k3
users$cluster_k4 <- cluster_k4

print(users[, c("user_id", "cluster_k3", "cluster_k2")])
print(table(
  k3 = users$cluster_k3,
  k2 = users$cluster_k2
))

# 3) Hồ sơ ở đơn vị gốc: đếm người, median mỗi feature.
sizes <- as.data.frame(table(users$cluster_k3))
names(sizes) <- c("cluster_k3", "n")

profile <- aggregate(
  users[, features],
  by = list(cluster_k3 = users$cluster_k3),
  FUN = median
)
print(sizes)
print(profile[order(profile$views_30d), ])

# 4) Dendrogram với trục Ward height.
plot(
  hc,
  labels = users$user_id,
  hang = -1,
  main = "Ward.D2 hierarchical clustering (standardized data)",
  xlab = "User leaves (order not a user rank)",
  sub = "",
  ylab = "Ward merge height"
)
rect.hclust(hc, k=3, border=2:4)

# 5) So hai mức cắt: k=3 lồng vào k=2.
# Mỗi row trong table(k3,k2) nên tập trung vào
# một k2 parent duy nhất nếu cắt cùng một cây.
relation <- table(
  k3 = users$cluster_k3,
  k2 = users$cluster_k2
)
print(relation)

# 6) Check rằng có đúng 12 user ở k=3.
stopifnot(sum(table(users$cluster_k3)) == 12L)
~~~

### 14.1. `ward.D2` không đồng nhất `ward.D`

Trong R, `hclust(method="ward.D2")` phù hợp tiêu chuẩn Ward với squared Euclidean distances nội tại; `ward.D` là biến thể lịch sử có tính chất khác. Nếu muốn diễn giải **tối thiểu hóa tăng within-cluster SSE**, dùng `ward.D2` với khoảng cách Euclidean theo contract của bài.

Không chạy `hclust(dist(...,method="manhattan"), method="ward.D2")` rồi giải thích là Ward Euclidean thuần túy mà không kiểm tra lý thuyết tương thích. Muốn dùng Manhattan hoặc Gower, cân nhắc complete/average linkage và giải thích dissimilarity tương ứng.

### 14.2. So sánh R với Python

Hai thư viện có thể khác:
- Cách đặt **cluster labels**.
- Cách xử lý hòa ở các khoảng cách bằng nhau.
- Cách sắp thứ tự lá trong dendrogram.
- Precision và một số convention hiển thị chiều cao tùy method.
- Default của scaler: `StandardScaler` dùng phương sai với mẫu số \(n\), còn `scale()` trong R thường dùng độ lệch chuẩn mẫu với \(n-1\).

Do đó chiều cao số học **không cần trùng tuyệt đối** nếu đầu vào đã được scale khác nhau. Một phép kiểm tra chéo đúng hơn là so **member sets/partition** và các kết quả mang ý nghĩa nghiệp vụ sau khi bảo đảm cùng biến đổi đầu vào.

### 14.3. R có thể xử lý dữ liệu hỗn hợp như thế nào?

Với mixed feature, có thể dùng package hỗ trợ Gower, ví dụ `cluster::daisy` khi được phép cài và cấu hình đúng. Sau đó `hclust` với `average` hoặc `complete` trên dissimilarity phù hợp. Không ép mọi biến category thành số 1,2,3 rồi dùng Euclidean chỉ vì code đơn giản.

## 15. SQL: dựng feature table trước khi đưa vào clustering

Hierarchical clustering thường thực hiện ở Python/R, nhưng dữ liệu đầu vào đến từ SQL. Nên xây **bảng feature một dòng/user** với cửa sổ, snapshot và loại sự kiện nhất quán.

Dưới đây là **khung SQL minh họa PostgreSQL**, không phải câu lệnh cho bảng tồn tại thật. Giả sử:
- `eligible_users` có một dòng/user và thỏa đủ **30 ngày** đo trước \(T_0\).
- `canonical_feature_actions` có một dòng/**business action** hợp lệ với `action_id` duy nhất theo event type và scope.
- `event_name` nhận `listing_viewed`, `saved_search_created` hoặc `contact_request_accepted`.
- `occurred_at` là timestamp UTC đã xác minh.

~~~sql
-- Template, thay đúng source/grain và permission contract.
WITH params AS (
    SELECT TIMESTAMPTZ '2026-12-01 00:00:00+00' AS t0
),
cohort AS (
    SELECT
        u.user_id,
        p.t0
    FROM eligible_users u
    CROSS JOIN params p
    WHERE u.eligible_since <= p.t0 - INTERVAL '30 days'
      AND u.is_test = FALSE
      AND u.is_bot = FALSE
),
features AS (
    SELECT
        c.user_id,
        COUNT(DISTINCT CASE
            WHEN a.event_name = 'listing_viewed'
            THEN a.action_id
        END) AS views_30d,
        COUNT(DISTINCT CASE
            WHEN a.event_name = 'saved_search_created'
            THEN a.action_id
        END) AS saved_30d,
        COUNT(DISTINCT CASE
            WHEN a.event_name = 'contact_request_accepted'
            THEN a.action_id
        END) AS contacts_30d
    FROM cohort c
    LEFT JOIN canonical_feature_actions a
      ON a.user_id = c.user_id
     AND a.occurred_at >= c.t0 - INTERVAL '30 days'
     AND a.occurred_at <  c.t0
     AND a.result = 'accepted'
    GROUP BY c.user_id
)
SELECT *
FROM features
ORDER BY user_id;
~~~

### 15.1. Các điều phải sửa/kiểm tra trong hệ thống thật

- **View action ID:** Xác định `action_id` có semantics duy nhất cho **một lượt xem hợp lệ**, không phải mỗi lần retry. Nếu view là `listing_id` thì `COUNT(DISTINCT listing_id)` đo **số tin khác nhau**, không phải số lượt xem; hai KPI khác nhau.
- **Contact accepted:** Dùng source server accepted và business `request_id` thay vì click Submit hoặc raw delivery.
- **Saved search action:** Dùng business `saved_search_id`; một người có nhiều saved searches hợp lệ sẽ được giữ.
- **Time:** `t0` là mốc chốt phân tích, feature chỉ lấy dữ liệu **trước t0** để tránh leakage khi dùng cluster ở t0.
- **Permission:** Nếu user chưa có quyền dùng saved searches, 0 saved không đồng nghĩa thiếu nhu cầu; cần account/feature availability hoặc cohort đủ quyền đồng nhất.
- **Grain:** Một user thuộc nhiều tenant/workspace phải được gán scope và entitlement đúng.
- **LEFT JOIN:** Điều kiện filter đối với action đặt trong `ON` để giữ cả người đủ điều kiện **không có action**; nếu đặt điều kiện trong `WHERE` thiếu cẩn thận sẽ biến thành inner join và loại user hoạt động thấp.
- **Feature weights:** Sau khi lấy dữ liệu, kiểm tra correlation và double-counting của view/saved/contact trước khi scale.

### 15.2. Tách snapshot feature và snapshot outcome

Một bảng phân khúc có thể lưu:

| Trường | Ý nghĩa |
| --- | --- |
| `user_id` | Entity key |
| `feature_window_start_at` | \(T_0-30d\) |
| `feature_window_end_at` | \(T_0\), mốc nửa mở |
| `feature_version` | Quy tắc views/saves/contacts |
| `scaler_version` | Tham số biến đổi feature |
| `clustering_method` | Euclidean + Ward |
| `tree_version` | Cây được fit trên tập nào |
| `cut_k` | Ví dụ 3 |
| `cluster_id` | Mã nhóm trong **version này** |
| `assigned_at` | Thời điểm gán nhóm |
| `data_quality_status` | Kết quả QA |
| `future_outcome` | Nếu dùng để **kiểm chứng sau \(T_0\)**, không tham gia clustering |

Không coi `cluster_id` là một định danh bất biến qua mọi lần refit; nhãn nhóm có thể bị hoán vị ngay cả khi cấu trúc gần giống. Muốn xem chuyển đổi nhóm qua thời gian phải có **label alignment và versioning** phù hợp.

## 16. Kiểm tra độ bền: không chỉ một dendrogram đẹp

### 16.1. Sensitivity đối với scale và feature choice

Thực hiện các so sánh có chủ đích:
- Euclidean + z-score và Euclidean + `log1p` rồi z-score cho count lệch mạnh.
- Bộ ba views/saves/contacts so với một bộ giảm trùng thông tin.
- Average linkage so với Ward, cùng feature scale khi giả định tương thích.
- Bao gồm và loại bot/test được xác minh.
- Phân cụm ở các vùng/cohort có nguồn tracking tương đương.

Nếu chuyển đổi hợp lý làm đa số user nhảy cụm, **ranh giới nhóm chưa ổn định**. Cần cân nhắc có nên dùng nhóm cho can thiệp thật hay chỉ dùng để khám phá.

### 16.2. Tại sao stability không đồng nghĩa causal validity?

Giả sử hai tháng liên tục, nhiều user vẫn nằm trong cluster hoạt động cao. Điều đó chỉ chứng minh **một mô tả hành vi ổn định** dưới phép đo/nhãn, không chứng minh:
- Họ sẽ thuê nhà trong tháng tới.
- Họ đáp ứng tốt nhất với một chiến dịch.
- Tính năng mới làm họ hoạt động cao.
- Họ có giá trị cao về dài hạn.

Phải dùng outcome độc lập và một thiết kế kiểm chứng/tác động phù hợp. Không đặt tên nhóm như lời tiên tri chỉ vì silhouette/ARI tốt.

### 16.3. ARI và những giới hạn của đánh giá lặp

**Adjusted Rand Index** so các cặp đối tượng được xếp chung hay khác cụm giữa hai phân hoạch. Nó bất biến khi hoán vị nhãn cluster, hữu ích khi theo dõi **cùng tập user** qua hai lần fit. Tuy nhiên:
- Nếu dữ liệu được lấy mẫu lại, cần so trên **ID chung** đúng cách.
- Đổi \(k\) làm ARI thay đổi vì mức phân giải khác.
- Nếu cluster size rất mất cân đối, score có thể cần đọc cùng confusion matrix và profile.
- Một phép thêm noise vào 12 điểm giả định không mô tả biến động thực tế của hàng triệu user.
- Cần báo mean/min/độ phân tán qua nhiều lần thay vì chỉ kết quả tốt nhất.

### 16.4. Kiểm chứng ngoài thời gian

Một cách đánh giá thực tế hơn:

1. Fit feature transformations và hierarchical tree trên **nhóm user đủ điều kiện tại \(T_0\)**.
2. Lưu cut_k, member list, profile và code/seed/version.
3. Với người dùng đã được phân nhóm, theo dõi một **outcome tương lai** độc lập sau \(T_0\).
4. Kiểm tra sự khác nhau về outcome và độ ổn định theo tháng/địa bàn.
5. Nếu muốn gán **người dùng mới** sau \(T_0\), cần một **assignment rule riêng được kiểm chứng** (ví dụ dùng representative/centroid của cụm đã chốt và cùng scaler), vì phân cụm agglomerative cơ bản **không có hàm predict chính xác tự nhiên cho user mới** như một số mô hình supervised.
6. Không gọi nearest-centroid assignment là cùng thuật toán dendrogram nguyên bản; đó là **quy tắc mở rộng có thể khác khi refit cây**.

Nếu cluster dùng để đưa ra quyết định quan trọng, lưu trace: **user thuộc cluster do phiên bản feature/scaler/tree nào, ở mốc nào**. Không thay label giữa chừng mà không thông báo.

## 17. Độ phức tạp tính toán và phương án cho dữ liệu lớn

Hierarchical clustering truyền thống trên mọi cặp user có thể tốn bộ nhớ lớn vì ma trận khoảng cách cỡ \(O(n^2)\). Một mảng khoảng cách tam giác `condensed` thường cần:

\[
\frac{n(n-1)}{2}
\]

giá trị. Với \(n=100.000\):

\[
\frac{100.000\cdot99.999}{2}
=4.999.950.000\text{ khoảng cách}.
\]

Nếu mỗi khoảng cách lưu bằng số thực 64-bit (8 byte), riêng mảng này xấp xỉ **40 GB theo hệ thập phân**, chưa kể feature matrix, intermediate arrays, cây và chi phí runtime. Không nên chạy Ward full pairwise trên một tập cực lớn chỉ vì có sẵn thư viện.

### 17.1. Những lựa chọn thực dụng

- **Lấy mẫu khám phá có thiết kế:** Fit cây trên tập nhỏ có phân tầng theo cohort/plan/region cần thiết; đánh giá mức đại diện, không suy tự động cho toàn sản phẩm.
- **Cluster đại diện/micro-clusters:** Gom dữ liệu sơ bộ theo các đại diện rồi xem hierarchy của các đại diện; phải mô tả khác biệt với hierarchical trên từng user.
- **BIRCH hoặc phương pháp tăng dần:** Có thể hữu ích để tóm tắt cấu trúc lớn trước khi phân tích, nhưng kết quả không đồng nhất với Ward full dataset.
- **K-means/mini-batch:** Nếu mục tiêu là gán nhãn sản xuất cho hàng triệu người và không cần cây, có thể phù hợp hơn tùy hình dạng dữ liệu.
- **Giới hạn tập theo nghiệp vụ:** Chỉ dùng nhóm user đủ điều kiện cần giải quyết câu hỏi; không đưa toàn bộ event logs vào clustering.
- **Đánh giá đại diện và độ ổn định:** Một dendrogram trên 5.000 user không chứng minh cấu trúc ấy giống mọi người còn lại.

Không mô tả phương pháp thay thế như “cùng thuật toán nhưng chạy nhanh hơn” nếu objective và đầu ra thay đổi.

## 18. Từ phân khúc sang quyết định sản phẩm có căn cứ

Một nhóm Product Analytics có thể cân nhắc:
- Với nhóm ít tương tác, cải thiện **khả năng tìm kiếm/sự rõ ràng của kết quả**.
- Với nhóm trung bình, kiểm tra **friction khi lưu hoặc liên hệ**.
- Với nhóm hoạt động cao, xem liệu **quá nhiều lượt xem** là tín hiệu nhu cầu lớn hay là dấu hiệu **khó tìm được nhà phù hợp**.

Đây là **giả thuyết**, không phải hành động tự động dựa trên nhãn.

### 18.1. Phân nhóm không đo “độ ưu tiên can thiệp” trực tiếp

Một cluster có contacts cao chưa chắc sẽ hưởng lợi nhiều nhất từ ưu đãi hoặc hướng dẫn. Nếu mục tiêu là **tăng accepted requests**, hiệu quả can thiệp là một đại lượng nhân quả:

\[
\text{CATE}(g)
=
E[Y(1)-Y(0)\mid G=g],
\]

với \(G\) là cluster được định nghĩa **trước can thiệp**. Không thể suy \(\text{CATE}\) từ **mean contacts hiện tại**. Cần thử nghiệm ngẫu nhiên theo điều kiện phù hợp hoặc nghiên cứu quan sát có giả định nhận diện rõ.

### 18.2. Một thử nghiệm phù hợp hơn

Giả sử nhóm muốn kiểm tra thông điệp gợi ý lưu tìm kiếm:
- Chốt cluster assignment từ dữ liệu **trước randomization**.
- Randomize user hợp lệ trong mỗi cluster vào message A/B, tránh spillover nếu có.
- Outcome: tạo saved search hợp lệ trong kỳ sau.
- Guardrails: spam thông báo, unsubscribe, crash, ticket, tác động lên trải nghiệm đối tác.
- Báo cả tác động tổng và theo cluster, có kiểm tra multiple comparisons và power.
- Không thay cluster membership bằng hành vi **sau khi gửi message**, vì đó có thể là outcome của treatment.

Nhóm có use rate thấp chưa chắc có uplift cao. Nếu một chiến dịch được gửi nhiều lần tới một người hoặc user cùng household chia sẻ, có thể cần cân nhắc **sự phụ thuộc**.

### 18.3. Phân cụm và công bằng

Các feature hành vi có thể phản ánh chênh quyền truy cập, tốc độ mạng, khả năng sử dụng app hoặc chất lượng inventory ở vùng. Một nhóm ít tương tác có thể bị sản phẩm phục vụ kém chứ không phải “không quan tâm”. Trước khi dùng cluster để phân bổ lợi ích hoặc hạn chế tiếp cận:
- Kiểm tra coverage và data-quality theo platform/region.
- Không dùng cluster để suy thuộc tính nhân thân nhạy cảm.
- Tránh đưa ra quyết định phân biệt đối xử hoặc tước quyền chỉ từ nhãn chưa kiểm chứng.
- Thiết kế quyền giám sát, giải thích và xử lý phản hồi phù hợp.

+

## 19. Cách viết báo cáo phân cụm cho người ra quyết định

Một bản trình bày chỉ có dendrogram và ba màu cluster thường thiếu thông tin quan trọng. Người đọc cần biết **vì sao thuật toán cho ra quan hệ ấy**, mức chắc chắn đến đâu, và nhóm nào có hành động nghiệp vụ phù hợp.

### 19.1. Cấu trúc báo cáo tối thiểu

| Thành phần | Câu hỏi trả lời | Ví dụ từ bài |
| --- | --- | --- |
| **Decision context** | Phân khúc giúp quyết định gì? | Thiết kế nghiên cứu onboarding và cải thiện tìm thuê |
| **Population & grain** | Ai được đưa vào phân nhóm? | 12 user giả định, mỗi user đủ 30 ngày quan sát |
| **Feature contract** | Đã đo gì, trong cửa sổ nào? | Views, saved searches, accepted contacts trong 30 ngày |
| **Data QA** | Có trùng/missing/outlier/thiếu quyền không? | Nguồn đã được giả định đối soát cho ví dụ |
| **Feature transforms** | Có log, z-score, weight không? | Standard scaling ba feature |
| **Distance/linkage** | “Gần nhau” được định nghĩa ra sao? | Euclidean + Ward |
| **Cây và mức cắt** | Các nhóm lồng nhau thế nào, chọn k bao nhiêu? | Dendrogram; xem k=2,3,4 |
| **Cluster size** | Mỗi nhóm gồm bao nhiêu người? | Ba nhóm trực quan gần bốn user/nhóm |
| **Profiles** | Khác nhau ở giá trị gốc nào? | Dải views/saved/contacts |
| **Internal validation** | Phân tách theo metric đã chọn thế nào? | Silhouette, height pattern, cophenetic |
| **Stability** | Nhãn có bền khi đổi dữ liệu và cấu hình? | Perturbation, refit/subsample, ARI |
| **External validation** | Nhóm có liên hệ outcome ngoài mô hình không? | Next-30d qualified request/retention |
| **Action & guardrails** | Nên thử điều gì, rủi ro nào? | Thử onboarding, check spam/ticket |
| **Limitations** | Kết luận nào chưa được hỗ trợ? | Mẫu giả nhỏ, không nhân quả, có thể đổi khi refit |

### 19.2. Mẫu diễn giải tốt

> “Trên bộ dữ liệu minh họa gồm 12 người dùng có đủ 30 ngày quan sát, chúng tôi chuẩn hóa số lượt xem, số lần lưu tìm kiếm và số yêu cầu liên hệ được chấp nhận; sau đó dựng cây Ward với khoảng cách Euclidean. Ở mức cắt ba cụm, dữ liệu được thiết kế để hình thành các nhóm tương tác thấp, vừa và cao, phân biệt theo các đặc trưng đầu vào. Cây cho phép xem nhóm con nhập vào nhóm lớn theo thứ bậc; vị trí nhánh không phải thứ tự thời gian người dùng sẽ chuyển nhóm. Vì mẫu nhỏ và không có đối chứng, phân nhóm hiện chỉ hỗ trợ mô tả/khám phá; cần kiểm tra trên tập thật, đánh giá độ ổn định và outcomes tương lai trước khi triển khai hành động sản phẩm.”

Cách diễn giải này nêu **phương pháp, cấu trúc, số lượng, giới hạn và bước tiếp theo**, không tự khẳng định hiệu quả kinh doanh.

### 19.3. Mẫu diễn giải cần tránh

> “AI chứng minh có ba loại khách thuê tự nhiên. Nhóm cao chắc chắn chuyển đổi tốt nhất, nhóm thấp không có nhu cầu và nên ngừng hỗ trợ.”

Đây là một chuỗi suy luận sai:
- **Ba** là mức cắt được chọn, không phải số lượng “loại khách tự nhiên” đã được xác minh.
- Cluster input là count tương tác, không đo ý định thuê/khả năng chi trả.
- Không có outcome tương lai hoặc causal experiment.
- Cách dùng nhãn có thể tạo bất công, bỏ sót khách có nhu cầu nhưng bị hạn chế cơ hội tương tác.

### 19.4. Cây nên đi với một bảng chuyển mức phân giải

Ví dụ một **bảng ý tưởng** (phải được tạo từ `pd.crosstab`/`table` thực tế):

| Cụm ở mức k=3 | Cụm cha ở mức k=2 | Dữ kiện cần kiểm tra |
| --- | --- | --- |
| Nhóm ít tương tác | Nhánh thấp+vừa | Các thành viên có cùng cluster parent không? |
| Nhóm vừa tương tác | Nhánh thấp+vừa | Nhóm con khác thấp ở saved/contacts như thế nào? |
| Nhóm cao tương tác | Nhánh cao | Có phải nhánh tách xa vì volume hay outlier? |

Bảng giúp người ra quyết định **thấy quan hệ nhóm lớn–nhóm con** thay vì chỉ xem màu một dendrogram. Không gán bảng đó làm “kết quả thực” nếu kết quả code đã khác dự kiến.

## 20. Những sai lầm phân cụm phân cấp thường gặp

| Sai lầm | Vì sao gây hiểu nhầm | Cách khắc phục |
| --- | --- | --- |
| Cụm raw event rows rồi gọi là phân khúc user | Grain là sự kiện, user nhiều event có trọng số lớn | Một dòng/user sau QA và cửa sổ đồng nhất |
| Đưa `user_id` số vào khoảng cách | ID không có ý nghĩa khoảng cách hành vi | Chỉ dùng ID làm key/nhãn |
| Dùng Euclidean trên views 0–10000 và contacts 0–3 | Scale quyết định hình cây | Chuẩn hóa, xác minh trọng số |
| Standardize tất cả dữ liệu rồi bỏ qua quyền truy cập | 0 có thể là không được phép dùng | Chốt effective access và eligibility |
| Điền mọi NULL bằng 0 | Trộn tracking missing với không dùng thật | QA missing và chính sách xử lý |
| Không lọc bot/outlier có bằng chứng | Một điểm cực trị ảnh hưởng nhiều lần nhập | Kiểm tra phân phối và sensitivity |
| Coi single linkage là mọi thành viên đều giống nhau | Chỉ một cặp gần có thể nối hai cụm | Nhớ chaining, kiểm tra đường kính |
| Coi complete height là khoảng cách trung bình | Complete lấy cặp xa nhất | Đọc đúng linkage formula |
| Đọc Ward height là trực tiếp \(\Delta W\) | Library có convention biến đổi | Kiểm tra implementation và thang đo |
| Ward với cosine/Gower rồi diễn giải SSE Euclidean | Không tương thích với objective đã mô tả | Chọn metric/linkage phù hợp |
| “Hai lá vẽ cạnh nhau chắc chắn gần nhất” | Lá có thể xoay/sắp lại | Dõi tổ tiên chung và height |
| “Nhánh bên trái xếp hạng thấp hơn nhánh bên phải” | Thứ tự ngang không phải thứ hạng | Dùng profile gốc |
| Chọn k vì ba màu nhìn đẹp | Cắt cây có tính chủ quan | Kết hợp stability, silhouette, decision |
| Chọn k tối đa silhouette mà bỏ kích thước cụm | Một nhóm outlier có thể làm score đẹp | Báo n, phân phối và giá trị ứng dụng |
| Đổi `k` rồi gọi nhóm mã số 1 là cùng nhóm | Cluster ID tùy thuật toán/phiên bản | Align bằng member set/profile |
| Nhóm “hoạt động cao” có contacts cao = validation | Contacts là feature dùng để phân cụm | Dùng outcome ngoài mẫu sau T0 |
| So outcome tương lai nhưng feature chứa dữ liệu tương lai | Information leakage | Khóa cutoff T0 và feature window |
| Kết luận nhóm cao nên nhận ưu đãi | Không có ước lượng uplift/causal effect | A/B test theo nhóm pre-treatment |
| Xem dendrogram là đường đi qua các trạng thái | Clustering là cây tương đồng, không thời gian | Dùng longitudinal transitions khi cần |
| Bỏ qua refit sensitivity | Nhóm có thể đổi mạnh qua kỳ/scale | Versioning, perturbation, ARI và QA |
| Dùng nhãn nhóm để suy nhân thân/giá trị con người | Overclaim và rủi ro đối xử bất công | Nhãn trung tính theo metric đo được |
| Chạy full pairwise với hàng trăm nghìn user mà không tính bộ nhớ | \(O(n^2)\) storage | Sample/aggregate/giải pháp scalable |

### 20.1. Bẫy “nhóm ổn định” nhưng metric bị thay đổi

Nếu tracking `saved_search_created` đổi từ client click sang server accepted trong tháng sau, cùng user có thể chuyển cluster chỉ vì **metric contract thay đổi**. Khi đó cần version feature và có thể tái tính lịch sử cho so sánh công bằng. Độ ổn định của nhãn không thể đánh giá đúng nếu **đơn vị đo đã bị đổi âm thầm**.

### 20.2. Bẫy “nhiều feature tức nhiều bằng chứng”

Views, detail-page opens, listing impressions và scrolls có thể rất tương quan, đều phản ánh cùng **một chiều cường độ truy cập**. Nếu đưa cả bốn cùng saved/contacts, thuật toán ngầm cho intensity bốn lần ảnh hưởng hơn hành vi gửi yêu cầu. Cần:
- Xem correlation và định nghĩa hành vi.
- Giảm redundancy hoặc đặt trọng số feature có lý do.
- Kiểm tra cluster profiles có phản ánh một chiều volume hay các kiểu tương tác khác.
- Không xem kết quả “cao ở nhiều cột liên quan nhau” là bằng chứng độc lập của nhiều nhu cầu.

### 20.3. Bẫy các nhóm có khoảng cách gần nhưng hành vi vận hành khác

Hai cụm có thể gần theo Euclidean nhưng khác một **chỉ số rủi ro hiếm** không được đưa vào khoảng cách. Nếu một nhóm có nhiều yêu cầu bị từ chối, cùng số contacts accepted chưa nói đủ về chất lượng. Cần có guardrails và đánh giá độc lập, không dùng “gần trên cây” để tự động hợp nhất các chính sách áp dụng.

## 21. Bài tập độc lập: tính tay cây và thiết kế phân khúc hành vi

*Bài tập sau dùng dữ liệu hình học **khác ví dụ năm điểm ở phần 7 và khác bảng 12 user phần 10**. Không gộp khoảng cách hoặc kết luận giữa các dataset.*

Một nhóm DATA_ANALYTICS thử phương pháp trên sáu điểm hai chiều đã đưa về cùng thang đo:

| Đối tượng | \(x\) | \(y\) |
| --- | ---: | ---: |
| **P** | 0 | 0 |
| **Q** | 0 | 1 |
| **R** | 3 | 0 |
| **S** | 3 | 1 |
| **T** | 8 | 0 |
| **U** | 8 | 1 |

Giả sử distance = **Euclidean**. Các giá trị tọa độ chỉ dành cho bài tính tay; **không phải ID, giá, doanh thu hoặc thời gian**.

### Phần A — Khoảng cách, linkage và cây

1. Tính \(d(P,Q)\), \(d(R,S)\), \(d(T,U)\).
2. Tính \(d(P,R)\), \(d(Q,S)\), \(d(P,S)\), \(d(Q,R)\).
3. Với single linkage, khoảng cách giữa cụm `PQ` và cụm `RS` là bao nhiêu?
4. Với complete linkage, khoảng cách giữa `PQ` và `RS` là bao nhiêu?
5. Với average linkage, khoảng cách giữa `PQ` và `RS` là bao nhiêu?
6. Tính \(d(R,T)\) và \(d(S,U)\). Vì sao nhóm `TU` thường nhập muộn hơn `PQ` với `RS`?
7. Giả sử ba cặp `PQ`, `RS`, `TU` đã được tạo, single linkage sẽ nhập hai cặp nào trước?
8. Với `k=3`, nêu ba nhóm. Với `k=2` sau khi nhập cụm gần nhất theo single linkage, nêu hai nhóm.
9. Trên dendrogram, hai lá nằm cạnh nhau theo chiều ngang có nhất thiết là hai điểm gần nhất không? Vì sao?
10. Nếu đổi từ single sang complete mà **chiều cao nhập khác**, có thể kết luận dữ liệu đã đổi không?
11. Với Ward, tính \(\Delta W(PQ,RS)\) từ kích thước cụm và hai tâm.

### Phần B — Thiết kế phân khúc người dùng

Một phiên bản khác của sản phẩm thu thập `views_30d`, `saved_30d`, `contacts_30d` cho những user có đủ thời gian theo dõi. Trong các log giả định:
- User **a01** có 20 lượt xem hợp lệ và 2 request liên hệ.
- User **a02** có 20 lượt xem và 2 request liên hệ nhưng được cấp quyền lưu tìm kiếm **hôm qua**.
- User **a03** có 20 lượt xem và 2 request liên hệ, nhưng số saved search bị NULL vì tracking sự kiện bị gián đoạn.
- User **a04** có 20 lượt xem và 2 request liên hệ, nhưng 6 raw event save là **ba actions mỗi action bị gửi hai lần**.
- User **a05** có 50.000 lượt xem trong 30 ngày, đang bị nghi là bot nhưng chưa xác nhận.

12. Vì sao không được tự coi `saved_30d=0` cho cả a02 và a03?
13. a04 nên có saved action count là bao nhiêu nếu mỗi business `saved_search_id` là duy nhất?
14. Nêu cách kiểm tra a05 trước khi quyết định có loại khỏi clustering.
15. Nếu feature views có thang rất lớn còn contacts 0–3, Euclidean gốc có thể sai mục tiêu như thế nào?
16. Nếu `views`, `impressions` và `detail_opens` gần đồng nhất, điều gì xảy ra với trọng số ngầm của hành vi xem?
17. Chọn một cách fit data/scaler sao cho có thể so phân nhóm ở tháng kế tiếp mà vẫn hiểu các giới hạn.

### Phần C — Đọc cụm và đề xuất kiểm chứng

Một phân cụm Ward trên dữ liệu giả định cho ra ba nhãn ở `k=3`:
- **Cụm A:** 500 người, median views 3, median contacts 0.
- **Cụm B:** 2.000 người, median views 12, median contacts 2.
- **Cụm C:** 300 người, median views 40, median contacts 7.

Thông tin về giá trị thuê thật, retention tương lai và trải nghiệm chưa được cung cấp.

18. Có thể gọi cụm C là “người chắc chắn thuê” không?
19. Nếu ở `k=2`, cụm A và B hợp nhất, đó là **bằng chứng A sẽ chuyển sang B** hay điều gì khác?
20. Đề xuất hai kiểm tra **chất lượng và ổn định** trước khi dùng ba cụm cho chiến dịch.
21. Đề xuất một **outcome tương lai** để kiểm chứng và cách tránh leakage.
22. Nếu muốn biết chiến dịch trợ giúp nhóm A có tăng accepted requests không, vì sao profile A hiện tại không trả lời được? Chọn thiết kế đánh giá nào?
23. Nêu một trường hợp nên dừng ở **mô tả khám phá** thay vì triển khai cluster-based treatment.

**Tự tính trước khi xem lời giải**. Nhớ rằng **nhãn cụm không có thứ hạng tự nhiên**, và số liệu hành vi đầu vào không phải bằng chứng nhân quả về tác động chiến dịch.

## 22. Lời giải bài tập và nguyên tắc đọc cây

### Đáp án phần A — Khoảng cách và linkage

**1.** Ba cặp dọc có độ dài 1:

\[
d(P,Q)=d(R,S)=d(T,U)=\boxed{1}.
\]

**2.** Hai khoảng cách ngang và hai đường chéo:

\[
d(P,R)=3,\qquad d(Q,S)=3,
\]

\[
d(P,S)=d(Q,R)
=\sqrt{3^2+1^2}
=\boxed{\sqrt{10}\approx3{,}162}.
\]

**3. Single giữa PQ và RS:**

\[
D_{\mathrm{single}}(PQ,RS)
=\min\{3,\sqrt{10},\sqrt{10},3\}
=\boxed{3}.
\]

**4. Complete giữa PQ và RS:**

\[
D_{\mathrm{complete}}(PQ,RS)
=\max\{3,\sqrt{10},\sqrt{10},3\}
=\boxed{\sqrt{10}\approx3{,}162}.
\]

**5. Average giữa PQ và RS:**

\[
D_{\mathrm{average}}(PQ,RS)
=\frac{3+\sqrt{10}+\sqrt{10}+3}{4}
=\frac{3+\sqrt{10}}{2}
\approx\boxed{3{,}081}.
\]

**6.** \(d(R,T)=5\), \(d(S,U)=5\). T/U nằm xa hai cặp đầu, trong khi PQ–RS chỉ cách nhau ba đơn vị ở các điểm gần nhất. Tuy nhiên phải đọc theo **linkage đang dùng**, không suy khoảng cách của mọi cặp chỉ từ tâm.

**7.** Sau khi ba cặp độ dài 1 hình thành, single nhập **PQ với RS** trước ở độ cao **3** (vì khoảng cách gần nhất từ RS tới TU là **5**). Thứ tự tạo ba cặp đầu có thể thay đổi do ties.

**8.**
- Tại **k=3**: \(\boxed{\{P,Q\},\{R,S\},\{T,U\}}\).
- Tại **k=2**, sau khi PQ nhập RS: \(\boxed{\{P,Q,R,S\},\{T,U\}}\).

Đây là các **mức cắt cùng cây single**, không phải định luật ba nhóm tồn tại trong mọi không gian feature.

**9.** Không. Các nhánh dendrogram có thể xoay thứ tự lá; khoảng cách đáng đọc là **độ cao tổ tiên chung** theo linkage và ma trận khoảng cách gốc, không phải tọa độ ngang trên trang.

**10.** Không. Đổi single sang complete là **đổi định nghĩa khoảng cách liên cụm** nên chiều cao nhập khác ngay cả khi dữ liệu gốc giữ nguyên.

**11. Ward:** Hai trọng tâm là \(\bar x_{PQ}=(0,0{,}5)\) và \(\bar x_{RS}=(3,0{,}5)\). Kích thước hai cụm đều bằng 2:

\[
\Delta W(PQ,RS)
=\frac{2\cdot2}{2+2}\cdot3^2
=\boxed{9}.
\]

Nếu dùng convention SciPy `linkage Ward` cho chiều cao, đó là \(h=\sqrt{2\cdot9}=\sqrt{18}\approx4{,}243\), **không phải** độ cao 9.

### Đáp án phần B — Feature contract và QA

**12.** a02 có thể **chưa có cơ hội** dùng saved search trong 30 ngày nếu quyền mới cấp; a03 có **tracking missing** nên trạng thái hành vi chưa xác minh. Nếu điền cả hai thành 0, cây có thể phân nhóm người dựa trên cơ hội/thiếu dữ liệu thay vì hành vi.

**13.** a04 có **3 saved searches nghiệp vụ hợp lệ**, không phải 6; dùng business `saved_search_id` với nguồn accepted để dedup, không đếm raw transport rows.

**14.** Với a05, xem server logs, pattern view IDs, tần suất request, user-agent/bot policy, time window, distribution p99 và nguồn quyền. Nếu xác nhận bot/test, áp quy tắc loại đã chốt; nếu là user hợp lệ rất tích cực, thử clustering có/không có họ, `log1p`/scaling và xem tác động. Không tự xóa người chỉ vì “không giống cụm”.

**15.** Euclidean gốc có thể bị feature views chi phối vì phạm vi 0–50.000, khiến sự khác biệt 0–3 contacts gần như không ảnh hưởng. Cần scaling có lý do và sensitivity. Nếu views volume đúng là tiêu chí chính, có thể cho trọng số cao **có chủ đích**, nhưng phải giải thích.

**16.** Ba feature gần trùng nhau vô tình nhân trọng số của **cường độ xem**, khiến thuật toán xem hoạt động xem quan trọng hơn saved/contacts dù không có quyết định như vậy. Cần giảm redundant features hoặc đặt weighting theo mục tiêu.

**17.** Có thể chốt một **feature contract và scaler version** fit trên tập tham chiếu tại \(T_0\), lưu mean/std hoặc phép `log1p` và áp thống nhất cho các tháng kế tiếp; version cluster tree/assignment rule nếu gán user mới. Cũng cần phân biệt **đánh giá drift** với **so cùng cluster membership**, vì re-fit cây/đổi quần thể có thể làm nhãn thay đổi ngay cả khi scaler giữ nguyên.

### Đáp án phần C — Quan hệ nhóm và kiểm chứng

**18.** Không. C có median views/contacts cao, nhưng chưa có outcome thuê thành công hay bằng chứng dự báo. Có thể mô tả **“tương tác cao trong cửa sổ”**, không gọi **“chắc chắn thuê”**.

**19.** Việc A/B hợp nhất ở `k=2` nói rằng theo metric/linkage đã chọn, chúng nhập vào **cùng nhánh lớn ở mức phân giải thô hơn**. Nó **không** chỉ đường thay đổi trạng thái tương lai của người dùng.

**20.** Ví dụ:
- QA missing, quyền feature, bot/duplicate và lịch sử đầy đủ ở đúng time window.
- Chạy sensitivity với scale/linkage/outlier, so ARI/member sets trên cùng users và stability theo kỳ.
- Báo n và phân phối, nhất là cụm C có n=300 so B có n=2.000.

**21.** Chốt feature window **trước \(T_0\)**, gán cluster tại \(T_0\), rồi đo `accepted_request_next_30d` hoặc `retained_next_30d` trong cửa sổ sau \(T_0\). Báo tỷ lệ/n theo nhóm và độ bất định, không đưa future outcome vào input clustering. Nếu dùng để dự báo, kiểm thử ngoài thời gian và xem missingness.

**22.** Cụm A ít contact trước \(T_0\) không nói họ sẽ tăng contact khi nhận hỗ trợ. Cần **ước lượng causal effect** của thông điệp, ví dụ randomize A/B trong nhóm A đã gán **trước randomization**, cùng outcome accepted request và guardrails, có đủ cỡ mẫu. Tránh gán lại cluster dựa hành vi sau can thiệp.

**23.** Chỉ nên khám phá khi:
- Feature mapping/permission hoặc tracking chưa ổn định.
- Thay scaling hợp lý là nhãn thay đổi mạnh.
- Có cụm cực nhỏ không thể diễn giải/áp dụng.
- Dữ liệu có tính nhạy cảm hoặc có nguy cơ ảnh hưởng quyền lợi mà chưa thẩm định.
- Chưa rõ quyết định kinh doanh hoặc không có khả năng kiểm chứng outcome.

Khi ấy kết quả là **giả thuyết cấu trúc dữ liệu**, chưa phải rule tự động nhắm người dùng.

## 23. Checklist trước khi dùng hierarchical clustering để phân khúc

### Xác định mục tiêu và dữ liệu

- [ ] Đã xác định câu hỏi kinh doanh và hành động cần hỗ trợ.
- [ ] Đã quyết định entity/grain: user, account, workspace hay listing.
- [ ] Mỗi dòng tương ứng đúng một đơn vị tại mốc phân tích.
- [ ] Feature chỉ đo trước \(T_0\) nếu dùng để dự báo/can thiệp sau \(T_0\).
- [ ] Có cùng window và eligibility/permission cho các user cần so sánh.
- [ ] Có source-of-truth cho events/action IDs; loại retry duplicate.
- [ ] Không dùng ID thô hoặc trường nhạy cảm không cần thiết làm feature.
- [ ] Missing khác 0 được xử lý bằng QA và chính sách rõ.
- [ ] Có kiểm tra outlier, bot/test, nguồn app/region và độ bao phủ tracking.
- [ ] Có kiểm tra feature correlation và tác động weighting ngầm.
- [ ] Có snapshot feature contract, data cutoff, timezone và owner.

### Chọn khoảng cách/linkage và đọc cây

- [ ] Đã ghi feature transformations, scaler và phiên bản.
- [ ] Khoảng cách Euclidean/Manhattan/cosine/Gower phù hợp ý nghĩa hành vi.
- [ ] Không dùng cosine trên vector 0 mà không xử lý.
- [ ] Không gán số category tùy ý rồi coi chênh mã là khoảng cách.
- [ ] Ward dùng Euclidean theo cấu trúc/objective tương thích.
- [ ] Single, complete, average và Ward được diễn giải đúng công thức.
- [ ] Dendrogram có chú thích trục height, method và scale.
- [ ] Không đọc thứ tự ngang của lá như thứ hạng hoặc khoảng cách tuyệt đối.
- [ ] Biết độ cao là linkage criterion, không phải thời gian hoặc giá trị người dùng.
- [ ] Biết nhóm con ở `k+1` nằm trong nhóm cha tại `k` **trên cùng cây**.
- [ ] Đã xem bước nhập lớn, nhưng không gọi đó là “k tự nhiên” nếu chưa kiểm chứng.
- [ ] Mỗi cluster có n và median/distribution ở đơn vị gốc.
- [ ] Nhãn nhóm dựa hành vi quan sát được, không gán suy đoán nhân thân.

### Chất lượng, độ bền và triển khai

- [ ] Đã xem nhiều mức cắt `k` với quy mô nhóm vận hành được.
- [ ] Đã xem silhouette cùng giới hạn và không dùng score làm quyết định duy nhất.
- [ ] Có đánh giá độ nhạy theo scale, outliers và feature choice.
- [ ] Có stability/refit check, so member sets/ARI theo đúng cùng đối tượng.
- [ ] Không so cluster IDs giữa hai phiên bản mà bỏ label alignment.
- [ ] Đã kiểm tra time drift và contract/version nếu dùng qua nhiều tháng.
- [ ] Hiểu agglomerative clustering không có predict cho user mới một cách tự nhiên.
- [ ] Nếu có assignment mới bằng nearest representative/centroid, đã xác minh đó là rule mở rộng.
- [ ] Với dữ liệu lớn, đã ước lượng bộ nhớ \(O(n^2)\) hoặc chọn phương án phù hợp.
- [ ] Có kiểm chứng outcome **ngoài feature set**, đúng mốc sau \(T_0\).
- [ ] Không suy nhân quả từ khác biệt outcome quan sát giữa các cluster.
- [ ] Nếu thử can thiệp, cluster được chốt trước treatment và randomization/guardrails đúng.
- [ ] Đã cân nhắc tác động lên người dùng, quyền riêng tư và công bằng.
- [ ] Báo cáo phân biệt điều đã quan sát, giả thuyết và việc cần kiểm chứng thêm.
- [ ] Có lưu metric contract, scaler/linkage/cut, code, snapshot và người phụ trách.

**Ghi nhớ:** **Hierarchical clustering** giúp nhìn dữ liệu ở nhiều mức phân giải và đọc **quan hệ nhóm con–nhóm lớn** thông qua thứ tự nhập cụm và độ cao dendrogram. Nhưng “gần nhau” chỉ có nghĩa **gần theo feature, phép biến đổi, khoảng cách và linkage đã chọn**; nó không phải đường tiến triển thời gian, không nói nhóm nào tốt hơn hay chứng minh tác động nhân quả. Trong **DATA_ANALYTICS**, hãy bắt đầu từ câu hỏi kinh doanh và grain đúng, kiểm tra độ ổn định, mô tả nhóm bằng dữ liệu gốc, rồi chỉ đưa ra khuyến nghị trong phạm vi bằng chứng thực sự hỗ trợ.
