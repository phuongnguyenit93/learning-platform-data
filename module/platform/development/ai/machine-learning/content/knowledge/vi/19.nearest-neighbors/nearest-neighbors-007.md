# Thiết kế baseline truy hồi hoặc phân loại bằng độ tương tự

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt bài toán **truy hồi láng giềng gần nhất** với bài toán **phân loại K-nearest neighbors (KNN)**.
2. Chuyển đối tượng thành vector đặc trưng có thể so sánh, xử lý biến số, biến phân loại, dữ liệu thiếu và thang đo khác nhau.
3. Chọn metric khoảng cách hoặc độ tương tự phù hợp với ý nghĩa của dữ liệu.
4. Thiết kế baseline top-k retrieval, KNN classification và weighted KNN.
5. Chọn \(k\), ngưỡng khoảng cách và cách bỏ phiếu bằng validation/cross-validation đúng cách.
6. Đánh giá bằng metric truy hồi và metric phân loại phù hợp với mục tiêu.
7. Chọn cách tìm kiếm chính xác hoặc approximate nearest neighbors theo quy mô, độ trễ và yêu cầu chất lượng.
8. Nhận diện leakage, self-match, dữ liệu trùng, curse of dimensionality và các lỗi vận hành thường gặp.

Bài thuộc chương **Láng giềng gần nhất** trong module **AI_MACHINE_LEARNING**. Module hướng tới chuyển bài toán thực tế thành bài toán tìm kiếm, suy luận hoặc học máy; chuẩn bị dữ liệu, xây dựng đặc trưng, huấn luyện và so sánh mô hình học máy cổ điển, phân tích sai số và khả năng khái quát hóa. Láng giềng gần nhất là baseline dễ hiểu: biểu diễn các đối tượng trong cùng một không gian, đo độ gần và dùng những đối tượng gần nhất để truy hồi hoặc suy luận. Chất lượng của baseline phụ thuộc mạnh vào cách biểu diễn và metric, không chỉ vào thuật toán tìm kiếm.

## 1. Hai bài toán khác nhau cùng dùng láng giềng gần nhất

Giả sử một nền tảng học trực tuyến có hồ sơ khóa học và hồ sơ học viên. Khi một học viên đang xem khóa học Python cơ bản, hệ thống có thể cần:

- Tìm 10 khóa học có nội dung hoặc đặc điểm gần nhất với khóa hiện tại.
- Dự đoán một học viên có nguy cơ ngừng hoạt động dựa trên các học viên có hành vi lịch sử tương tự.

Cả hai đều dùng khái niệm “gần”, nhưng mục tiêu và cách đánh giá khác nhau.

### 1.1. Truy hồi láng giềng gần nhất

**Nearest-neighbor retrieval** nhận một truy vấn \(q\), so sánh với tập ứng viên \(C\), rồi trả về \(k\) đối tượng gần nhất:

\[
\operatorname{TopK}_k(q,C)
=\{c_{(1)},\ldots,c_{(k)}\},
\qquad
d(q,c_{(1)})\le\cdots\le d(q,c_{(k)}),
\]

Trong đó \(d(q,c)\) là khoảng cách giữa truy vấn và ứng viên. Nếu dùng similarity score càng cao càng tốt, ta sắp xếp theo thứ tự giảm dần thay vì tăng dần.

Ví dụ:

- Truy vấn là một khóa học.
- Ứng viên là các khóa học trong catalog.
- Đặc trưng có thể gồm chủ đề, cấp độ, thời lượng, ngôn ngữ và vector nội dung.
- Kết quả là danh sách khóa học tương tự để người dùng khám phá.

Truy hồi không nhất thiết cần nhãn lớp. Tuy nhiên, để biết kết quả có hữu ích hay không, cần một định nghĩa **relevance** (mức độ liên quan) từ tương tác, đánh giá hoặc gán nhãn.

### 1.2. Phân loại bằng KNN

**K-nearest neighbors classification** nhận một mẫu chưa biết nhãn \(x\), tìm \(k\) mẫu gần nhất trong tập train, rồi dự đoán nhãn dựa trên nhãn của các láng giềng:

\[
\hat y(x)=\operatorname{mode}
\{y_i:i\in N_k(x)\}.
\]

Ví dụ:

- Mẫu cần dự đoán là một học viên.
- Tập train chứa hồ sơ học viên và nhãn đã biết: tiếp tục học hoặc ngừng hoạt động.
- Tìm các học viên có hành vi gần nhất.
- Dự đoán theo đa số nhãn hoặc bỏ phiếu có trọng số khoảng cách.

KNN cũng có thể dùng cho hồi quy bằng cách lấy trung bình hoặc trung bình có trọng số của giá trị mục tiêu ở các láng giềng.

### 1.3. So sánh hai mục tiêu

| Thành phần | Truy hồi | KNN classification |
|---|---|---|
| Đầu vào | Query và tập ứng viên | Mẫu cần dự đoán và tập train có nhãn |
| Đầu ra | Danh sách top-k đối tượng | Một nhãn hoặc phân phối điểm theo lớp |
| Vai trò nhãn | Có thể không cần lúc tìm kiếm; cần relevance để đánh giá | Bắt buộc có nhãn train |
| Thứ tự | Khoảng cách/similarity quyết định thứ tự | Có thể chỉ dùng đa số, hoặc weighted vote |
| Metric chính | Recall@k, Precision@k, MRR, NDCG | Accuracy, balanced accuracy, precision, recall, F1, log loss |
| Vấn đề đặc thù | Candidate filtering, self-match, ranking | Class imbalance, chọn k, biên quyết định |

Một hệ thống thực tế có thể dùng nearest-neighbor retrieval để tạo candidate, sau đó dùng một mô hình khác xếp hạng hoặc phân loại.

## 2. Biểu diễn đối tượng thành vector

Thuật toán chỉ có thể đo khoảng cách trên biểu diễn mà ta cung cấp. Vì vậy bước đầu tiên là xác định **đối tượng nào cần so sánh** và **điểm giống nhau có ý nghĩa gì**.

### 2.1. Xác định đơn vị so sánh

Ví dụ với bài toán khóa học:

- Mỗi dòng là một khóa học, không phải một lần đăng ký.
- ID khóa học dùng để truy xuất kết quả, không mặc định là đặc trưng số.
- Các trường nội dung mô tả thuộc tính khóa học.
- Truy vấn cần được chuyển thành cùng không gian đặc trưng với ứng viên.

Với bài toán học viên:

- Mỗi dòng có thể là một học viên tại một thời điểm cutoff.
- Cùng một học viên có thể xuất hiện nhiều lần ở các cutoff khác nhau.
- Cần quyết định tìm người tương tự tại cùng thời điểm hay so sánh hồ sơ tổng hợp.
- ID học viên thường là khóa định danh, không phải khoảng cách có ý nghĩa.

Nếu query và candidate là hai loại đối tượng khác nhau, chúng phải được ánh xạ vào một không gian chung có ý nghĩa. Không thể lấy vector hồ sơ học viên so trực tiếp với vector khóa học chỉ vì chúng có cùng số chiều.

### 2.2. Chọn đặc trưng có ý nghĩa

Một vector hồ sơ khóa học có thể gồm:

\[
x=[\text{duration},\text{level},\text{completion rate},
\text{topic indicators},\text{language indicators}].
\]

Một vector hành vi học viên có thể gồm:

\[
x=[\text{study minutes},\text{active days},
\text{completed lessons},\text{late submissions}].
\]

Chỉ đưa vào các giá trị có thể biết tại thời điểm sử dụng. Với truy hồi nội dung, các trường được cập nhật sau khi khóa học xuất bản có thể không hợp lệ nếu mục tiêu là so sánh theo trạng thái tại thời điểm cũ.

### 2.3. Không dùng ID như đại lượng liên tục

Giả sử course_id được mã hóa thành 101, 102, 103. Khoảng cách Euclidean sẽ coi khóa học 101 gần 102 hơn 103. Quan hệ đó không có ý nghĩa nếu ID chỉ là mã cấp phát.

ID nên được giữ để tra cứu kết quả hoặc dùng trong quy tắc nghiệp vụ. Nếu ID đại diện cho một thứ tự thực sự, cần xác minh rõ ngữ nghĩa trước khi dùng như đặc trưng.

## 3. Tiền xử lý trước khi đo khoảng cách

Khoảng cách phụ thuộc trực tiếp vào giá trị đầu vào. Một cột có thang đo lớn có thể chi phối toàn bộ kết quả.

### 3.1. Chuẩn hóa biến số

**Standardization**:

\[
z_{ij}=\frac{x_{ij}-\mu_j}{\sigma_j},
\]

trong đó \(\mu_j\) và \(\sigma_j\) được học từ tập tham chiếu/train.

**Min-max scaling**:

\[
z_{ij}=\frac{x_{ij}-x_{j,\min}}
{x_{j,\max}-x_{j,\min}}.
\]

Ví dụ, hồ sơ có study_minutes_7d từ 0 đến 1.000 và late_submissions_30d từ 0 đến 5. Nếu dùng Euclidean trực tiếp, số phút học có thể lấn át số lần nộp muộn. Scaling giúp các chiều đóng góp cân đối hơn theo quy tắc đã chọn.

Scaling không tự làm cho hai đặc trưng có tầm quan trọng nghiệp vụ bằng nhau. Nếu một chiều cần trọng số lớn hơn, hãy xác định trọng số dựa trên mục tiêu và validation.

### 3.2. Biến phân loại

Với dữ liệu không có thứ tự như device_type, có thể dùng one-hot encoding:

| device_type | desktop | mobile | tablet |
|---|---:|---:|---:|
| desktop | 1 | 0 | 0 |
| mobile | 0 | 1 | 0 |
| tablet | 0 | 0 | 1 |

Với Euclidean, hai danh mục khác nhau có khoảng cách \(\sqrt 2\) trong biểu diễn one-hot. Đây là một lựa chọn biểu diễn, không phải chân lý về mức độ khác biệt nghiệp vụ.

Không nên ordinal-encode danh mục tùy ý rồi tính Euclidean nếu các con số không mang thứ tự và khoảng cách thực.

### 3.3. Dữ liệu thiếu

Các metric thông thường cần vector có giá trị xác định. Có thể:

- Impute median cho biến số và thêm cờ missing nếu việc thiếu có ý nghĩa.
- Điền một nhóm missing riêng cho biến phân loại.
- Loại mẫu không đủ dữ liệu nếu có căn cứ nghiệp vụ.
- Dùng metric hỗn hợp có quy tắc xử lý missing rõ ràng.

Không mặc định missing bằng 0. “Không có phút học” khác với “không thu thập được dữ liệu phút học”.

### 3.4. Đặc trưng thưa và nhiều chiều

One-hot cho nhiều danh mục có thể tạo vector sparse rất rộng. Cần:

- Giữ dạng sparse nếu thuật toán hỗ trợ.
- Kiểm tra metric và solver có hỗ trợ sparse hay không.
- Tránh chuyển sang dense nếu kích thước gây áp lực bộ nhớ.
- Cân nhắc hashing, giảm chiều hoặc biểu diễn gọn hơn khi phù hợp.

Với scikit-learn, một số cấu hình nearest-neighbor trên sparse matrix sẽ dùng brute-force thay vì KD-tree/Ball-tree. Hãy benchmark trên dữ liệu thực.

## 4. Chọn metric khoảng cách hoặc độ tương tự

Không có metric tốt nhất cho mọi loại dữ liệu. Metric cần phản ánh điều ta muốn gọi là “gần”.

### 4.1. Euclidean distance (L2)

\[
d_2(x,z)=\sqrt{\sum_{j=1}^{p}(x_j-z_j)^2}.
\]

Đây là khoảng cách đường thẳng trong không gian vector.

Phù hợp khi:

- Các chiều là số và đã được scale hợp lý.
- Chênh lệch lớn ở một chiều cần bị phạt mạnh hơn.
- Hình học Euclidean có ý nghĩa với bài toán.

Nhạy với outlier vì sai khác lớn bị bình phương.

### 4.2. Manhattan distance (L1)

\[
d_1(x,z)=\sum_{j=1}^{p}|x_j-z_j|.
\]

Manhattan cộng độ lệch tuyệt đối theo từng chiều. Nó có thể phù hợp khi sai khác theo từng thuộc tính nên cộng tuyến tính và muốn giảm ảnh hưởng của sai khác cực lớn so với L2.

### 4.3. Minkowski distance

\[
d_p(x,z)=
\left(\sum_{j=1}^{p}|x_j-z_j|^p\right)^{1/p}.
\]

- \(p=1\): Manhattan.
- \(p=2\): Euclidean.
- Giá trị \(p\) khác thay đổi cách nhấn mạnh sai khác lớn.

Trong scikit-learn, metric minkowski có tham số p.

### 4.4. Cosine similarity

\[
\operatorname{cos}(x,z)=
\frac{x^Tz}{\|x\|_2\|z\|_2}.
\]

Cosine đo góc giữa hai vector, tập trung vào hướng thay vì độ lớn. Nó thường hữu ích với vector văn bản, bag-of-words hoặc embedding khi hướng biểu diễn mang ý nghĩa tương đồng.

Cosine distance thường được định nghĩa:

\[
d_{\cos}(x,z)=1-\operatorname{cos}(x,z).
\]

Lưu ý:

- Vector zero không có hướng nên cosine không được xác định theo công thức.
- Với vector có thành phần âm, cosine vẫn có thể âm; không được mặc định mọi similarity nằm trong [0,1].
- Cosine bỏ qua độ lớn vector, nên không phù hợp nếu độ lớn chính là tín hiệu quan trọng.

Nếu \(x,z\) đã chuẩn hóa L2 về độ dài 1:

\[
\|x-z\|_2^2=2(1-\operatorname{cos}(x,z)).
\]

Khi đó xếp hạng theo Euclidean distance tương đương xếp hạng theo cosine similarity.

### 4.5. Hamming distance

Hamming đo số hoặc tỷ lệ vị trí khác nhau giữa hai vector có cùng số chiều:

\[
d_H(x,z)=\sum_j\mathbb{1}(x_j\ne z_j).
\]

Phù hợp với chuỗi bit, vector nhị phân hoặc các thuộc tính rời rạc đã được mã hóa theo cùng cấu trúc. Cần xác định dùng số vị trí khác nhau hay tỷ lệ vị trí khác nhau.

### 4.6. Jaccard similarity/distance

Với hai tập đặc trưng nhị phân \(A,B\):

\[
J(A,B)=\frac{|A\cap B|}{|A\cup B|},
\qquad
d_J(A,B)=1-J(A,B).
\]

Jaccard hữu ích khi sự hiện diện chung quan trọng hơn số lượng cùng vắng mặt. Ví dụ so sánh tập chủ đề hoặc kỹ năng mà hai khóa học đề cập.

Nếu cả hai tập rỗng, cần quy ước xử lý riêng vì mẫu số bằng 0.

### 4.7. Dữ liệu hỗn hợp

Khi vector chứa số, danh mục và nhị phân, có thể:

- Scale các biến số.
- One-hot các biến phân loại.
- Dùng trọng số cho từng nhóm đặc trưng.
- Dùng metric hỗn hợp như Gower nếu cần quy tắc so sánh theo kiểu dữ liệu.

Với Gower, từng chiều có cách đo riêng rồi tổng hợp theo trọng số và các chiều có dữ liệu hợp lệ. Cần kiểm tra cách thư viện xử lý missing, kiểu dữ liệu và trọng số; không giả định mọi triển khai có cùng hành vi.

### 4.8. Bảng chọn metric ban đầu

| Dữ liệu | Metric nên thử | Điều cần kiểm tra |
|---|---|---|
Biến số đã scale | Euclidean, Manhattan | Outlier, thang đo, tương quan |
Vector văn bản/embedding | Cosine | Vector zero, chuẩn hóa, ngữ nghĩa embedding |
Vector nhị phân | Hamming, Jaccard | Vai trò của bit 0 và bit 1 |
Danh mục cùng cấu trúc | Hamming | Mã hóa nhất quán |
Dữ liệu hỗn hợp | Gower hoặc metric có trọng số | Quy tắc theo kiểu dữ liệu |
Vector có trọng số theo nghiệp vụ | Weighted Euclidean/cosine | Trọng số được xác định và kiểm định trên validation |

## 5. Trọng số đặc trưng và thiết kế không gian tương tự

Euclidean có trọng số:

\[
d_w(x,z)=
\sqrt{\sum_{j=1}^{p}w_j(x_j-z_j)^2},
\qquad w_j\ge0.
\]

Trọng số lớn khiến sai khác ở chiều đó ảnh hưởng nhiều hơn.

Ví dụ khi so sánh khóa học:

- Chủ đề có thể quan trọng hơn thời lượng.
- Cấp độ có thể quan trọng hơn ngôn ngữ nếu mục tiêu là tìm nội dung cùng trình độ.
- Trạng thái đã phát hành có thể là điều kiện lọc bắt buộc, không nên chỉ đưa thành một chiều khoảng cách.

Nên tách:

- **Hard constraints:** điều kiện bắt buộc, ví dụ khóa học còn mở đăng ký, đúng ngôn ngữ hoặc người dùng đủ quyền truy cập.
- **Similarity features:** thuộc tính dùng để xếp thứ tự tương tự.

Nếu một điều kiện là bắt buộc, hãy lọc candidate theo điều kiện đó trước khi lấy top-k. Nếu lọc sau khi lấy top-k, cần truy hồi dư ứng viên để tránh danh sách cuối quá ngắn.

Trọng số có thể được chọn bằng hiểu biết nghiệp vụ rồi kiểm tra trên validation, hoặc được tối ưu bằng metric learning. Với baseline đầu tiên, giữ số chiều và trọng số đơn giản sẽ dễ chẩn đoán hơn.

## 6. Truy hồi top-k bằng nearest neighbors

Với truy hồi, thuật toán không cần nhãn lớp để tìm hàng xóm. Nó cần:

1. Tập candidate đã được biểu diễn trong vector space.
2. Cùng quy tắc tiền xử lý cho candidate và query.
3. Metric được chọn.
4. Số kết quả \(k\).
5. Quy tắc lọc, loại trùng và tie-breaking.

### 6.1. Ví dụ truy hồi khóa học

Giả sử catalog có các khóa học:

| ID | Chủ đề | Cấp độ | Thời lượng (giờ) |
|---|---|---|---:|
| C01 | Python | Beginner | 8 |
| C02 | Python | Intermediate | 14 |
| C03 | Statistics | Beginner | 9 |
| C04 | Machine learning | Intermediate | 16 |
| C05 | Python | Beginner | 10 |

Truy vấn là khóa học Python Beginner dài 9 giờ. Nếu biểu diễn chủ đề/cấp độ bằng one-hot và scale thời lượng, các khóa C01 và C05 có thể là láng giềng gần. C02 có cùng chủ đề nhưng khác cấp độ và thời lượng; kết quả phụ thuộc cách gán trọng số.

Không thể kết luận khóa học gần nhất chỉ từ bảng trên nếu chưa định nghĩa metric và scaling. Bài học chính là phải ghi rõ quy tắc trước khi xem kết quả.

### 6.2. Top-k là số lượng kết quả, không phải mức liên quan

Top-10 luôn trả tối đa 10 đối tượng nếu có đủ candidate, kể cả khi tất cả đều xa. Vì vậy, nhiều hệ thống cần cả:

- Giới hạn số kết quả \(k\).
- Ngưỡng khoảng cách tối đa hoặc similarity tối thiểu.

Ngưỡng phải được hiệu chỉnh trên validation hoặc dữ liệu relevance đã gán nhãn. Không dùng cùng một ngưỡng cho metric hoặc embedding khác nhau.

### 6.3. Xử lý query trùng với một candidate

Nếu truy vấn chính là một dòng trong tập catalog, kết quả láng giềng gần nhất đầu tiên có thể là chính nó với khoảng cách 0.

Trong gợi ý “các khóa học tương tự”, thường phải loại chính khóa học đang xem. Cách làm:

- Truy hồi dư \(k+1\) hoặc nhiều hơn.
- Loại candidate có ID bằng query ID.
- Lấy lại \(k\) kết quả còn lại.
- Nếu có nhiều bản ghi trùng nội dung, quyết định có loại theo ID hay theo nhóm nội dung.

Không loại mọi khoảng cách 0 một cách mù quáng: hai đối tượng khác ID nhưng có vector giống hệt nhau vẫn có thể là kết quả hợp lệ.

### 6.4. Tie-breaking và kết quả ổn định

Nhiều candidate có thể có cùng khoảng cách. Cần quy tắc phụ ổn định, ví dụ:

- ID tăng dần.
- Ưu tiên đối tượng còn khả dụng.
- Ưu tiên mức độ mới hoặc chất lượng đã được xác minh.

Không để thứ tự phụ thuộc ngẫu nhiên vào thứ tự lưu dữ liệu nếu tính tái lập quan trọng.

## 7. KNN classification: dự đoán từ các láng giềng

Giả sử mỗi học viên trong train có vector hành vi \(x_i\) và nhãn:

- 0: tiếp tục hoạt động.
- 1: ngừng hoạt động trong cửa sổ mục tiêu.

Với mẫu mới \(x\), tìm \(k\) láng giềng gần nhất và lấy nhãn của họ.

### 7.1. Majority vote

Với phân loại nhị phân:

\[
\hat y(x)=
\begin{cases}
1,&\sum_{i\in N_k(x)}\mathbb{1}(y_i=1)>k/2,\\
0,&\text{ngược lại}.
\end{cases}
\]

Nếu hai lớp hòa, cần quy tắc tie-break. Thư viện có thể dùng thứ tự lớp hoặc quy tắc nội bộ; hãy kiểm tra nếu trường hợp hòa có ý nghĩa.

### 7.2. Distance-weighted vote

Láng giềng gần hơn có thể được cho trọng số lớn hơn:

\[
w_i=\frac{1}{d(x,x_i)+\epsilon}.
\]

Điểm của lớp \(c\):

\[
s_c(x)=\sum_{i\in N_k(x)}
w_i\mathbb{1}(y_i=c).
\]

Chọn lớp có tổng trọng số lớn nhất.

Một số thư viện dùng quy tắc xử lý riêng khi khoảng cách bằng 0 để tránh chia cho 0. Với dữ liệu có nhiều mẫu trùng đặc trưng nhưng khác nhãn, dự đoán có thể nhạy cảm; cần kiểm tra duplicate và nhãn xung đột.

### 7.3. Chọn k nhỏ hay lớn?

- **k quá nhỏ:** dự đoán nhạy với nhiễu và một vài điểm bất thường; biên quyết định gồ ghề.
- **k quá lớn:** vùng lân cận rộng, có thể trộn các nhóm khác nhau; lớp phổ biến dễ lấn át lớp hiếm.

k là siêu tham số cần chọn bằng validation/cross-validation. Không có quy tắc căn bậc hai hay một giá trị mặc định nào thay thế được đánh giá thực nghiệm.

### 7.4. Xác suất từ KNN

Với weights uniform, tỷ lệ láng giềng thuộc lớp \(c\) có thể được dùng như ước lượng điểm xác suất cục bộ:

\[
\hat P(y=c\mid x)=
\frac{1}{k}\sum_{i\in N_k(x)}\mathbb{1}(y_i=c).
\]

Với distance weighting, tỷ lệ trọng số của lớp có thể tạo score dạng xác suất. Tuy nhiên, các giá trị này **không mặc định được calibration tốt**. Nếu cần xác suất đáng tin cậy cho quyết định nghiệp vụ, hãy đánh giá reliability/calibration trên dữ liệu riêng và cân nhắc hiệu chỉnh.

### 7.5. Ví dụ tính tay

Giả sử ba láng giềng gần nhất của một hồ sơ mới \(q=(2,2)\) là:

| Mẫu train | Vector | Nhãn | Khoảng cách Euclidean tới q |
|---|---|---:|---:|
| A | (2, 1) | 0 | 1 |
| B | (1, 1) | 0 | \(\sqrt 2\approx1{,}414\) |
| C | (4, 3) | 1 | \(\sqrt 5\approx2{,}236\) |

Với \(k=3\), majority vote cho lớp 0 vì có hai trong ba láng giềng thuộc lớp này. Nếu dùng trọng số nghịch đảo khoảng cách:

\[
w_A=1,\qquad
w_B\approx0{,}707,\qquad
w_C\approx0{,}447.
\]

Tổng trọng số lớp 0 khoảng \(1{,}707\), còn lớp 1 khoảng \(0{,}447\), nên weighted vote cũng dự đoán lớp 0. Ví dụ cho thấy weighting làm láng giềng gần có ảnh hưởng lớn hơn; nó không thay thế việc chọn metric và k bằng validation.

## 8. Chọn k và metric bằng validation

Không nên chọn k bằng cách xem score trên tập test. Có thể dùng cross-validation trên train:

1. Chia train thành các fold phù hợp.
2. Fit tiền xử lý chỉ trên phần train của từng fold.
3. Thử một dải k, metric và weighting.
4. Tổng hợp metric qua các fold.
5. Chọn cấu hình theo mục tiêu, độ ổn định và chi phí.
6. Fit lại pipeline đã chọn trên toàn bộ train; đánh giá một lần trên test giữ lại.

### 8.1. Dải k nên thử

Ví dụ thử \(k\in\{1,3,5,7,11,15,21\}\). Đây chỉ là dải khởi đầu. Cần điều chỉnh theo số mẫu, mật độ dữ liệu, số lớp và độ lớn neighborhood.

### 8.2. Chọn metric

Thử Euclidean sau scaling và Manhattan nếu biến số có ý nghĩa theo sai khác tuyệt đối. Nếu vector là embedding hoặc biểu diễn văn bản, thử cosine. Nếu đặc trưng là tập kỹ năng nhị phân, cân nhắc Jaccard.

Không thử quá nhiều metric mà không có giả thuyết. Việc tìm cấu hình tốt nhất trong quá nhiều lựa chọn có thể overfit validation.

### 8.3. Class imbalance

Nếu 95% học viên tiếp tục học và 5% ngừng hoạt động, majority vote có thể luôn nghiêng về lớp phổ biến.

Cần:

- Xem phân bố lớp và baseline majority-class.
- Dùng weights="distance" nếu phù hợp, nhưng không coi đó là giải pháp đầy đủ.
- Đánh giá recall, precision, F1, balanced accuracy và PR-AUC khi cần.
- Cân nhắc threshold theo chi phí false positive/false negative.
- Có thể cân nhắc sampling, nhưng mọi bước sampling chỉ thực hiện trong fold train.

## 9. Đánh giá truy hồi

Một danh sách gần về mặt vector chưa chắc liên quan theo cảm nhận người dùng. Cần ground truth relevance.

Giả sử query là khóa học C01. Người đánh giá hoặc hành vi thực tế xác định C05 và C02 là liên quan, còn C03 không liên quan. Ta có thể đo:

### 9.1. Precision@k

\[
P@k=\frac{\text{số kết quả liên quan trong top-k}}{k}.
\]

Precision@k trả lời: trong số kết quả đã hiển thị, tỷ lệ nào liên quan?

### 9.2. Recall@k

\[
R@k=
\frac{\text{số kết quả liên quan trong top-k}}
{\text{tổng số kết quả liên quan đã biết}}.
\]

Recall@k trả lời: hệ thống tìm được bao nhiêu phần trong toàn bộ tập liên quan đã biết?

Nếu một query không có item liên quan trong ground truth, cần quy ước loại query đó khỏi trung bình hoặc báo riêng; không chia cho 0.

### 9.3. Mean Reciprocal Rank (MRR)

Nếu kết quả liên quan đầu tiên nằm ở vị trí \(r_q\):

\[
RR(q)=\frac{1}{r_q}.
\]

MRR là trung bình reciprocal rank qua các query. Chỉ số này nhấn mạnh việc đưa một kết quả đúng lên đầu danh sách.

### 9.4. Mean Average Precision (MAP)

Average Precision của một query là trung bình Precision@k tại các vị trí có kết quả liên quan. MAP lấy trung bình AP qua các query.

MAP phù hợp khi có nhiều kết quả liên quan và thứ tự của chúng quan trọng.

### 9.5. Normalized Discounted Cumulative Gain (NDCG)

Khi relevance có nhiều mức, ví dụ 0 = không liên quan, 1 = ít liên quan, 2 = liên quan, 3 = rất liên quan:

\[
DCG@k=\sum_{i=1}^{k}
\frac{2^{rel_i}-1}{\log_2(i+1)}.
\]

\[
NDCG@k=\frac{DCG@k}{IDCG@k},
\]

trong đó \(IDCG\) là DCG của thứ tự lý tưởng. NDCG thưởng cho kết quả relevance cao nằm ở vị trí đầu.

### 9.6. Chọn metric theo sản phẩm

| Mục tiêu | Metric nên theo dõi |
|---|---|
Tìm được nhiều item liên quan | Recall@k |
Danh sách ngắn, ít kết quả sai | Precision@k |
Kết quả đúng đầu tiên xuất hiện sớm | MRR |
Nhiều mức relevance, thứ tự quan trọng | NDCG@k |
So sánh tổng thể qua nhiều query | MAP |

Nên báo cáo theo nhóm query, loại nội dung, độ phổ biến và người dùng mới/cũ. Trung bình toàn hệ thống có thể che giấu chất lượng thấp ở một nhóm.

## 10. Đánh giá KNN classification

Với phân loại, metric phụ thuộc mục tiêu và chi phí sai lầm:

- **Accuracy:** tỷ lệ dự đoán đúng; có thể gây hiểu nhầm khi lệch lớp.
- **Precision:** trong các mẫu dự đoán dương, bao nhiêu mẫu thực sự dương.
- **Recall:** trong các mẫu dương thực tế, mô hình tìm được bao nhiêu.
- **F1:** trung bình điều hòa precision và recall.
- **Macro-F1:** tính F1 từng lớp rồi lấy trung bình đều, hữu ích khi muốn lớp nhỏ có trọng số ngang.
- **Balanced accuracy:** trung bình recall theo lớp.
- **ROC-AUC/PR-AUC:** đánh giá thứ tự score qua các ngưỡng; PR-AUC thường hữu ích khi lớp dương hiếm.
- **Log loss/Brier score:** đánh giá chất lượng xác suất nếu xác suất được sử dụng.

Không chọn metric chỉ vì phổ biến. Nếu bỏ sót học viên nguy cơ cao tốn kém hơn việc gửi nhắc nhở nhầm, recall có thể quan trọng hơn precision; nếu nguồn hỗ trợ có giới hạn, cần cân bằng cả hai.

### 10.1. Chọn ngưỡng dự đoán

KNN có thể trả score hoặc xác suất ước lượng. Ngưỡng 0,5 không mặc định tối ưu. Chọn ngưỡng trên validation theo chi phí, capacity hoặc mục tiêu recall/precision; giữ test cho đánh giá cuối.

### 10.2. Đánh giá theo nhóm

Kiểm tra metric theo người học mới và người học hiện hữu, thiết bị, trình độ khóa học, nhóm có lịch sử dữ liệu ít/nhiều, thời gian và nguồn thu thập.

Nhóm có ít láng giềng hoặc nằm ngoài phân phối train có thể nhận dự đoán kém tin cậy. Báo số lượng mẫu cùng khoảng bất định khi so sánh nhóm.

## 11. Chia dữ liệu và chống leakage

KNN lưu hoặc truy vấn trực tiếp các mẫu train. Vì vậy, rò rỉ dữ liệu có thể khiến láng giềng của một mẫu test gần như là chính mẫu đó hoặc một bản sao.

### 11.1. Duplicate và cùng thực thể

Nếu một học viên có nhiều snapshot:

- Chia ngẫu nhiên theo dòng có thể để snapshot của cùng người ở cả train và test.
- Các snapshot rất gần nhau có thể làm metric cao giả tạo.
- Nếu mục tiêu là dự đoán cho học viên mới, hãy group split theo học viên.
- Nếu mục tiêu là dự đoán tương lai của học viên hiện hữu, chia theo thời gian và cutoff.

### 11.2. Self-match trong truy hồi

Khi đánh giá retrieval trên catalog, nếu query có trong index, loại chính nó trước khi tính metric. Nếu không, khoảng cách 0 sẽ làm kết quả top-1 hoàn hảo giả tạo.

### 11.3. Fit preprocessing chỉ trên train

Scaler, imputer, encoder và dimensionality reduction phải được fit trong fold train. Nếu tính mean/std hoặc vocabulary trên toàn bộ dữ liệu trước khi chia, validation/test đã ảnh hưởng đến biểu diễn.

### 11.4. Target leakage

Không đưa vào vector:

- Trường được tạo sau thời điểm dự đoán.
- Kết quả hành động xảy ra sau query.
- ID hoặc mã có thể suy ra nhãn.
- Tổng hợp chứa chính nhãn hoặc tương lai của mẫu.

Với retrieval dựa trên lịch sử tương tác, phải dùng cutoff để chỉ tạo hồ sơ từ sự kiện đã có trước query.

## 12. Giới hạn của nearest neighbors trong không gian nhiều chiều

Nearest neighbors có vẻ đơn giản nhưng có thể giảm hiệu quả khi số chiều tăng.

### 12.1. Curse of dimensionality

Khi có nhiều chiều, khoảng cách giữa các điểm có xu hướng trở nên ít phân biệt hơn trong nhiều phân phối dữ liệu. Láng giềng gần nhất có thể không thực sự gần theo ngữ nghĩa.

Dấu hiệu:

- Khoảng cách gần nhất và xa hơn không chênh lệch đáng kể.
- Kết quả nhạy với việc thêm/bớt vài chiều.
- Nhiều chiều nhiễu lấn át tín hiệu.
- Tìm kiếm chậm và index không còn hiệu quả.

### 12.2. Giảm chiều và chọn đặc trưng

Có thể:

- Loại chiều không liên quan.
- Dùng PCA fit trên train nếu cấu trúc tuyến tính phù hợp.
- Dùng embedding có mục tiêu nếu có dữ liệu và nguồn lực.
- Dùng metric learning để học khoảng cách phù hợp nhãn/relevance.

PCA giữ hướng có phương sai lớn, không bảo đảm giữ hướng có ích nhất cho relevance hoặc nhãn. Cần đánh giá lại Recall@k/F1 sau giảm chiều.

### 12.3. Tương quan giữa các chiều

Euclidean cộng sai khác trên mọi chiều. Nếu nhiều cột đo cùng một khái niệm, khái niệm đó có thể bị tính trọng số nhiều lần. Có thể chọn đại diện, nhóm chiều hoặc học metric có trọng số; kiểm tra tác động trên validation.

### 12.4. Dữ liệu không đồng nhất mật độ

Một khoảng cách nhỏ ở vùng dày đặc có thể có ý nghĩa khác với khoảng cách tương tự ở vùng thưa. Hãy kiểm tra phân bố khoảng cách nearest-neighbor và mật độ theo nhóm. Một ngưỡng khoảng cách toàn cục có thể không phù hợp với mọi vùng dữ liệu.

## 13. Tìm kiếm chính xác và approximate nearest neighbors

Khi số candidate nhỏ, tính khoảng cách tới tất cả candidate là baseline đơn giản và chính xác. Khi catalog lớn, cần cân nhắc index hoặc thuật toán xấp xỉ.

### 13.1. Brute-force exact search

Với \(N\) candidate và \(d\) chiều, một truy vấn thường cần công việc tỷ lệ theo \(O(Nd)\) để tính khoảng cách đầy đủ, rồi chọn top-k.

Ưu điểm:

- Đơn giản.
- Kết quả chính xác theo metric đã chọn.
- Làm baseline để đánh giá approximate search.

Hạn chế:

- Latency tăng theo số candidate và số chiều.
- Có thể tốn bộ nhớ nếu tạo ma trận khoảng cách lớn.
- Cần tối ưu batching/vectorization cho throughput.

### 13.2. KD-tree

KD-tree phân chia không gian theo các chiều, có thể tăng tốc truy vấn exact trong một số dữ liệu số có số chiều thấp hoặc vừa.

Khi số chiều cao, hiệu quả pruning giảm và tìm kiếm có thể gần brute-force. Không nên mặc định KD-tree luôn nhanh hơn.

### 13.3. Ball-tree

Ball-tree tổ chức dữ liệu thành các vùng hình cầu và có thể hữu ích với một số metric/dữ liệu. Hiệu quả phụ thuộc cấu trúc phân bố và metric; cần benchmark.

### 13.4. Approximate nearest neighbors (ANN)

ANN tìm láng giềng gần với tốc độ thấp hơn hoặc bộ nhớ phù hợp hơn bằng cách chấp nhận khả năng bỏ lỡ một số láng giềng chính xác.

Một số họ phương pháp:

- **HNSW:** đồ thị phân cấp cho tìm kiếm gần đúng; thường có trade-off giữa recall, latency và bộ nhớ.
- **IVF:** chia vector thành các cụm/inverted lists, chỉ tìm trong một số vùng.
- **Product quantization (PQ):** nén vector thành mã nhỏ để giảm bộ nhớ và tăng tốc so sánh.
- **Locality-sensitive hashing (LSH):** dùng hàm băm để đưa các điểm gần nhau vào bucket có xác suất va chạm cao hơn.

ANN không tự cải thiện chất lượng ngữ nghĩa. Nó chỉ tăng tốc tìm kiếm trong không gian đã được thiết kế.

### 13.5. Đánh giá ANN

So sánh kết quả ANN với exact search trên một tập query đại diện:

\[
Recall@k_{\text{ANN}}
=\frac{|N_k^{ANN}(q)\cap N_k^{exact}(q)|}{k}.
\]

Đây là recall của láng giềng so với exact top-k, khác với relevance Recall@k của sản phẩm. Cần phân biệt rõ hai chỉ số:

- **ANN neighbor recall:** ANN có tìm lại được các láng giềng exact không?
- **Task relevance recall:** các kết quả được trả có liên quan theo ground truth không?

Theo dõi thêm p50/p95/p99 latency, throughput, bộ nhớ index, thời gian build/update và chi phí khi dữ liệu thay đổi.

## 14. Triển khai baseline bằng scikit-learn

Ví dụ dưới đây dùng bảng học viên có cả biến số và phân loại. Mục tiêu là dự đoán nhãn inactive_next_7d.

### 14.1. Pipeline tiền xử lý và KNN classifier

~~~python
import pandas as pd

from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.neighbors import KNeighborsClassifier
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

numeric_features = [
    "study_minutes_7d",
    "active_days_7d",
    "completed_lessons_7d",
]

categorical_features = [
    "device_type",
    "course_level",
]

numeric_pipeline = Pipeline(steps=[
    ("imputer", SimpleImputer(strategy="median")),
    ("scaler", StandardScaler()),
])

categorical_pipeline = Pipeline(steps=[
    ("imputer", SimpleImputer(
        strategy="constant",
        fill_value="__MISSING__",
    )),
    ("onehot", OneHotEncoder(handle_unknown="ignore")),
])

preprocessor = ColumnTransformer(transformers=[
    ("num", numeric_pipeline, numeric_features),
    ("cat", categorical_pipeline, categorical_features),
])

knn_classifier = Pipeline(steps=[
    ("preprocess", preprocessor),
    ("classifier", KNeighborsClassifier(
        n_neighbors=7,
        weights="distance",
        metric="minkowski",
        p=2,
        algorithm="auto",
        n_jobs=-1,
    )),
])
~~~

Pipeline bảo đảm imputer, scaler và encoder được fit trong từng tập train của quy trình huấn luyện. Khi one-hot tạo sparse matrix, scikit-learn có thể chọn brute-force cho nearest-neighbor; hãy đo thời gian và bộ nhớ trên dữ liệu thật.

### 14.2. Chọn k bằng cross-validation

~~~python
from sklearn.model_selection import GridSearchCV, StratifiedKFold

cv = StratifiedKFold(
    n_splits=5,
    shuffle=True,
    random_state=42,
)

param_grid = {
    "classifier__n_neighbors": [3, 5, 7, 11, 15],
    "classifier__weights": ["uniform", "distance"],
    "classifier__p": [1, 2],
}

search = GridSearchCV(
    estimator=knn_classifier,
    param_grid=param_grid,
    scoring="f1_macro",
    cv=cv,
    n_jobs=-1,
)

# X_train, y_train chỉ gồm phần train; không dùng test để chọn k.
search.fit(X_train, y_train)

print("Best parameters:", search.best_params_)
print("Best CV macro-F1:", search.best_score_)
best_knn = search.best_estimator_
~~~

StratifiedKFold giữ tỷ lệ lớp tương đối giữa các fold. Nếu dữ liệu có nhiều dòng trên một học viên hoặc cần dự đoán tương lai, thay splitter bằng group/time split phù hợp. Grid search cần được đặt trong đúng quy trình split để không rò rỉ.

### 14.3. Đánh giá trên test

~~~python
from sklearn.metrics import (
    classification_report,
    confusion_matrix,
    balanced_accuracy_score,
)

y_pred = best_knn.predict(X_test)

print("Balanced accuracy:", balanced_accuracy_score(y_test, y_pred))
print(confusion_matrix(y_test, y_pred))
print(classification_report(y_test, y_pred, zero_division=0))
~~~

Chỉ đánh giá test sau khi đã chốt pipeline và siêu tham số. Nếu cần hiệu chỉnh threshold hoặc calibration, dùng validation riêng hoặc nested validation theo thiết kế.

## 15. Triển khai baseline truy hồi bằng scikit-learn

NearestNeighbors tìm các mẫu gần nhất mà không yêu cầu nhãn lớp.

### 15.1. Fit index trên catalog

~~~python
import pandas as pd

from sklearn.neighbors import NearestNeighbors
from sklearn.preprocessing import StandardScaler

item_ids = catalog["course_id"].reset_index(drop=True)
item_features = catalog[
    ["study_hours", "completion_rate", "difficulty_score"]
].copy()

# Fit scaler trên catalog tham chiếu và lưu lại cùng index.
scaler = StandardScaler()
item_matrix = scaler.fit_transform(item_features)

neighbor_index = NearestNeighbors(
    n_neighbors=10,
    metric="euclidean",
    algorithm="auto",
    n_jobs=-1,
)
neighbor_index.fit(item_matrix)
~~~

Trong ví dụ này, query phải có đúng các trường và thứ tự cột giống item_features, rồi dùng chính scaler đã fit:

~~~python
query = pd.DataFrame([{
    "study_hours": 9.0,
    "completion_rate": 0.82,
    "difficulty_score": 2.0,
}])

query_vector = scaler.transform(query)
distances, indices = neighbor_index.kneighbors(
    query_vector,
    n_neighbors=5,
)

results = pd.DataFrame({
    "course_id": item_ids.iloc[indices[0]].to_numpy(),
    "distance": distances[0],
})

print(results)
~~~

Nếu query là một dòng catalog, cần loại chính ID của query khỏi kết quả. Nếu query được tạo từ người dùng hoặc văn bản, phải có cách chuyển nó vào cùng không gian vector với catalog; không thể áp dụng scaler của ví dụ nếu schema khác.

Khi query chính là một item đã có trong index, có thể truy hồi dư một candidate rồi loại ID của chính query:

~~~python
query_id = "C01"
k = 5
n_candidates = min(len(item_ids), k + 1)

# Lấy đúng vector đã được dùng để đưa item này vào index.
query_position = item_ids[item_ids.eq(query_id)].index[0]
query_vector = item_matrix[[query_position]]

distances, indices = neighbor_index.kneighbors(
    query_vector,
    n_neighbors=n_candidates,
)

neighbors = [
    (item_ids.iloc[index], float(distance))
    for index, distance in zip(indices[0], distances[0])
    if item_ids.iloc[index] != query_id
][:k]

print(neighbors)
~~~

Đoạn mã giả định mỗi ID xuất hiện một lần trong catalog. Nếu một ID có nhiều phiên bản hoặc nhiều dòng, cần định nghĩa khóa loại trừ phù hợp.

### 15.2. Truy hồi theo cosine

~~~python
from sklearn.neighbors import NearestNeighbors
from sklearn.preprocessing import normalize

# item_vectors là ma trận embedding cùng không gian.
item_vectors = normalize(item_vectors, norm="l2")

cosine_index = NearestNeighbors(
    n_neighbors=10,
    metric="cosine",
    algorithm="brute",
    n_jobs=-1,
)
cosine_index.fit(item_vectors)

# query_vector phải được tạo bởi cùng quy trình embedding.
query_vector = normalize(query_vector, norm="l2")
distances, indices = cosine_index.kneighbors(
    query_vector,
    n_neighbors=10,
)

cosine_similarities = 1.0 - distances[0]
~~~

Trong scikit-learn, metric cosine trả cosine distance. Vì vậy similarity tương ứng là 1 - distance. Nếu dùng vector zero, cần xử lý trước vì cosine không có hướng xác định.

### 15.3. Đánh giá Recall@k cho truy hồi

~~~python
def recall_at_k(retrieved_ids, relevant_ids, k):
    relevant = set(relevant_ids)
    if not relevant:
        return float("nan")

    retrieved = set(retrieved_ids[:k])
    return len(retrieved & relevant) / len(relevant)


def precision_at_k(retrieved_ids, relevant_ids, k):
    if k <= 0:
        raise ValueError("k must be positive")

    relevant = set(relevant_ids)
    retrieved = retrieved_ids[:k]
    return sum(item_id in relevant for item_id in retrieved) / k


retrieved = ["C05", "C02", "C04", "C03", "C06"]
relevant = {"C02", "C05", "C06"}

print("Recall@3:", recall_at_k(retrieved, relevant, 3))
print("Precision@3:", precision_at_k(retrieved, relevant, 3))
~~~

Với ví dụ trên, top-3 có hai item liên quan trong tổng ba item liên quan đã biết: Recall@3 = 2/3; Precision@3 = 2/3. Nếu hệ thống trả ít hơn k kết quả, cần thống nhất cách tính precision: chia cho k để phạt danh sách thiếu, hoặc chia cho số kết quả thực tế và báo riêng độ đầy đủ.

## 16. Tối ưu hiệu năng và vận hành

Một baseline chính xác trên vài nghìn dòng có thể không đáp ứng latency khi catalog tăng lên hàng triệu đối tượng.

### 16.1. Batch query

Nếu có nhiều query, xử lý theo batch có thể tận dụng vectorization và giảm overhead gọi hàm. Tuy nhiên, batch quá lớn làm tăng bộ nhớ và tail latency. Chọn batch size theo throughput/SLA.

### 16.2. Index và cập nhật dữ liệu

Cần biết:

- Index được build bao lâu một lần?
- Thêm/xóa candidate có cần rebuild không?
- Có cần tìm kiếm trên snapshot nhất quán không?
- Làm sao rollback index lỗi?
- Embedding và index có cùng phiên bản không?

Một index chứa vector phiên bản cũ nhưng query dùng embedding phiên bản mới có thể cho kết quả sai dù phép tìm kiếm vẫn chạy bình thường.

### 16.3. Bộ lọc và quyền truy cập

Áp dụng bộ lọc candidate phù hợp trước khi trả kết quả:

- Nội dung còn khả dụng.
- Ngôn ngữ hoặc cấp độ phù hợp.
- Quyền truy cập của người dùng.
- Không gợi ý nội dung đã hoàn thành nếu mục tiêu là khám phá nội dung mới.

Không xem khoảng cách gần là lý do để bỏ qua điều kiện sản phẩm hoặc quyền truy cập. Nếu lọc sau truy hồi, cần lấy dư candidate và kiểm tra trường hợp không đủ kết quả.

### 16.4. Giám sát chất lượng

Theo dõi:

- Recall@k/Precision@k hoặc metric classification khi nhãn đã có.
- Phân bố khoảng cách nearest-neighbor.
- Tỷ lệ query không có candidate đủ gần.
- Latency p50/p95/p99 và throughput.
- Tỷ lệ candidate bị loại bởi filter.
- Kích thước index, thời gian build và lỗi cập nhật.
- Drift của vector, tỷ lệ vector zero hoặc thiếu.

Không có nhãn ngay lập tức thì vẫn có thể theo dõi freshness, schema, khoảng cách và tỷ lệ fallback. Khi relevance/label trưởng thành, bổ sung metric tác vụ.

## 17. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
Dùng Euclidean trên cột khác thang đo | Một chiều chi phối khoảng cách | Scale và kiểm tra trọng số |
Dùng ID như số liên tục | Tạo quan hệ gần/xa giả | Giữ ID làm khóa, không làm metric |
Ordinal-encode danh mục tùy ý | Khoảng cách mã số không có ý nghĩa | One-hot hoặc metric phù hợp |
Dùng metric không khớp dữ liệu | Láng giềng gần về toán học nhưng sai ngữ nghĩa | Định nghĩa relevance và thử metric có giả thuyết |
Không fit scaler trong fold train | Leakage từ validation/test | Đặt tiền xử lý trong Pipeline |
Để query tự tìm thấy chính nó | Metric retrieval cao giả | Loại self-match bằng ID |
Chọn k trên test | Overfit tập đánh giá cuối | Chọn trên validation/CV |
Chỉ dùng accuracy khi lệch lớp | Bỏ sót lớp hiếm | Macro-F1, recall, balanced accuracy, PR-AUC |
Không xử lý duplicate | Nhãn xung đột hoặc hàng xóm giả | Kiểm tra duplicate và quy tắc gộp |
Giả định distance là xác suất | Score bị diễn giải sai | Calibration riêng nếu cần xác suất |
Dùng exact search cho catalog quá lớn | Latency và chi phí cao | Benchmark index/ANN |
Dùng ANN mà không đo recall | Mất candidate quan trọng | So với exact top-k trên query đại diện |
Bỏ qua drift embedding/index | Query và candidate không cùng không gian | Version hóa và rebuild đồng bộ |
Chỉ đo latency trung bình | Che giấu tail latency | Theo dõi p50/p95/p99 dưới tải |

## 18. Bài tập thực hành

### Bài tập 1 — Phân biệt truy hồi và phân loại

Một nền tảng muốn:

1. Tìm 10 khóa học tương tự khóa học người dùng đang xem.
2. Dự đoán học viên có ngừng hoạt động trong 7 ngày tới không, dựa trên các học viên có hành vi tương tự.

Với mỗi mục tiêu, hãy xác định query, candidate/train set, đầu ra và metric đánh giá phù hợp.

### Bài tập 2 — Chọn metric

Bạn có ba loại dữ liệu:

- Vector thời lượng học, số ngày hoạt động và tỷ lệ hoàn thành.
- Vector embedding nội dung khóa học.
- Tập kỹ năng nhị phân của mỗi khóa học.

Đề xuất metric ban đầu cho từng loại và giải thích vì sao phải scale hoặc chuẩn hóa ở trường hợp tương ứng.

### Bài tập 3 — Chọn k và weighting

Một KNN classifier cho kết quả validation:

| k | Uniform macro-F1 | Distance macro-F1 |
|---:|---:|---:|
| 3 | 0,68 | 0,71 |
| 5 | 0,72 | 0,74 |
| 7 | 0,73 | 0,75 |
| 11 | 0,70 | 0,72 |
| 15 | 0,66 | 0,68 |

1. Cấu hình nào là ứng viên tốt nhất theo bảng?
2. Cần kiểm tra thêm điều gì trước khi chốt?
3. Vì sao không chọn k lớn nhất?

### Bài tập 4 — Phát hiện leakage trong retrieval

Một nhóm đánh giá hệ thống tìm khóa học tương tự. Mỗi query chính là một khóa học trong catalog và hệ thống trả về chính khóa học đó ở vị trí đầu với distance bằng 0.

1. Vì sao metric top-1 bị lạc quan?
2. Mô tả cách loại self-match.
3. Nếu có hai khóa học khác ID nhưng vector giống hệt, có nên tự động loại cả hai không?

### Bài tập 5 — Chọn exact hay ANN

Catalog tăng từ 20.000 lên 5 triệu vector. Brute-force vẫn đúng nhưng p95 latency vượt SLA.

1. Đề xuất các họ index/ANN cần benchmark.
2. Nêu cách tính ANN neighbor recall so với exact top-k.
3. Ngoài recall, cần đo những chỉ số vận hành nào?
4. Vì sao cần version hóa embedding và index cùng nhau?

## 19. Gợi ý tự đối chiếu

### Đáp án Bài tập 1

**Truy hồi:** query là khóa học đang xem; candidate là catalog khóa học đủ điều kiện; đầu ra là danh sách top-10 theo khoảng cách hoặc similarity. Đánh giá bằng relevance ground truth như Recall@10, Precision@10, MRR hoặc NDCG@10.

**Phân loại:** query là hồ sơ học viên tại cutoff; train set là các hồ sơ học viên có nhãn đã trưởng thành; đầu ra là nhãn hoặc score nguy cơ. Đánh giá bằng macro-F1, recall/precision, balanced accuracy và PR-AUC nếu lớp ngừng hoạt động hiếm.

### Đáp án Bài tập 2

- Biến số: thử Euclidean sau scaling hoặc Manhattan nếu sai khác tuyệt đối phù hợp.
- Embedding: thử cosine; chuẩn hóa L2 nếu cần so hướng và kiểm tra vector zero.
- Tập kỹ năng nhị phân: thử Jaccard vì sự hiện diện chung có thể quan trọng hơn cùng vắng mặt; Hamming là lựa chọn khác nếu mọi vị trí khác nhau đều có ý nghĩa.

Metric phải được xác nhận bằng relevance/nhãn và mục tiêu thực tế; scaling không thay thế việc xác định trọng số nghiệp vụ.

### Đáp án Bài tập 3

Theo bảng, k=7 với weights=distance có macro-F1 cao nhất 0,75. Trước khi chốt, kiểm tra độ lệch chuẩn qua fold/seed, confusion matrix, recall từng lớp, cỡ mẫu, latency và chất lượng theo nhóm; dùng test giữ lại để đánh giá cuối. k lớn hơn có thể trộn các vùng khác nhau và làm lớp phổ biến lấn át tín hiệu cục bộ.

### Đáp án Bài tập 4

Query tự xuất hiện ở vị trí đầu nên hệ thống không chứng minh được khả năng tìm item khác liên quan. Truy hồi dư một số candidate, loại candidate có ID bằng query ID rồi lấy đủ k kết quả. Hai item khác ID nhưng vector giống hệt vẫn có thể là kết quả hợp lệ nếu chúng thực sự là nội dung tương đương; cần quy tắc duplicate theo nghiệp vụ thay vì loại mọi distance bằng 0.

### Đáp án Bài tập 5

Benchmark HNSW, IVF và PQ hoặc LSH tùy metric, bộ nhớ và kiểu dữ liệu. Trên query đại diện, tính giao giữa ANN top-k và exact top-k chia cho k. Đo thêm p50/p95/p99 latency, throughput, RAM, kích thước index, thời gian build/update và chi phí lọc candidate. Embedding phiên bản mới và index cũ có thể không cùng không gian; cần version hóa và phát hành đồng bộ để query/candidate được so sánh nhất quán.

## 20. Checklist thiết kế baseline nearest neighbors

- [ ] Xác định rõ truy hồi hay phân loại/hồi quy.
- [ ] Xác định đơn vị đối tượng, query, candidate và cutoff thời gian.
- [ ] Chọn đặc trưng có ý nghĩa; không dùng ID tùy ý như đại lượng liên tục.
- [ ] Xử lý missing, categorical, outlier và scaling trong pipeline.
- [ ] Chọn metric dựa trên kiểu dữ liệu và định nghĩa “gần”.
- [ ] Xác định k, weighting, threshold và tie-breaking bằng validation.
- [ ] Loại self-match và kiểm tra duplicate/nhãn xung đột.
- [ ] Chia dữ liệu theo thời gian hoặc thực thể khi mục tiêu yêu cầu.
- [ ] Đánh giá bằng metric phù hợp: retrieval hoặc classification.
- [ ] Kiểm tra chất lượng theo nhóm và độ ổn định qua nhiều fold.
- [ ] Benchmark exact search trước khi chuyển sang ANN.
- [ ] Đo latency phân vị, throughput, bộ nhớ, index freshness và chi phí cập nhật.
- [ ] Version hóa preprocessing, vector, embedding và index.
- [ ] Có fallback khi query thiếu dữ liệu hoặc không có candidate đủ gần.

**Nearest neighbors là baseline mạnh về tính đơn giản và khả năng giải thích cục bộ, nhưng chất lượng phụ thuộc vào không gian đặc trưng và metric.** Với truy hồi, cần định nghĩa relevance và đo chất lượng thứ hạng; với KNN classification, cần chọn k, weighting và metric phân loại theo validation. Khi quy mô tăng, exact search là mốc tham chiếu để đánh giá ANN. Một baseline chỉ đáng tin khi tránh leakage, xử lý đúng self-match và dữ liệu trùng, đồng thời đáp ứng yêu cầu độ trễ và cập nhật trong môi trường triển khai.
