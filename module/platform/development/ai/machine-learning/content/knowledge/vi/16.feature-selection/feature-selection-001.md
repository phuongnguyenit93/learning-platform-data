# Phân biệt lựa chọn đặc trưng với trích xuất đặc trưng

## 1. Vì sao cần phân biệt hai cách xử lý đặc trưng?

Một nhóm xây dựng mô hình dự báo đơn hàng có nguy cơ giao trễ. Dữ liệu ban đầu gồm thời gian tạo đơn, khu vực, loại dịch vụ, số lần quét vận đơn, khoảng cách ước tính và nhiều cột khác. Nhóm nhận thấy một số cột ít hữu ích, trong khi một số thông tin chỉ trở nên có ý nghĩa khi kết hợp với nhau.

Có hai hướng xử lý khác nhau:

- **Lựa chọn đặc trưng (feature selection):** chọn một tập con các biến đã có, chẳng hạn giữ **order_age**, **service_type** và **scan_count_24h**, loại những biến không cần thiết.
- **Trích xuất đặc trưng (feature extraction):** biến đổi dữ liệu ban đầu để tạo ra một biểu diễn mới, chẳng hạn kết hợp nhiều biến thành chỉ số tiến độ, chiếu dữ liệu sang các thành phần chính bằng PCA, hoặc chuyển văn bản thành vector TF-IDF.

Cả hai có thể làm mô hình gọn hơn hoặc cải thiện hiệu quả dự đoán, nhưng chúng thay đổi dữ liệu theo cách khác nhau. Nếu nhầm lẫn, nhóm có thể đánh mất khả năng giải thích của các biến gốc, chọn sai phương pháp giảm chiều, hoặc đánh giá mô hình với một pipeline không thể tái tạo khi triển khai.

Bài thuộc chương **Chọn đặc trưng** trong mô-đun **AI_MACHINE_LEARNING**. Mô-đun hướng tới chuyển bài toán thực tế thành bài toán tìm kiếm, suy luận hoặc học máy; chuẩn bị dữ liệu, xây dựng đặc trưng, huấn luyện và so sánh mô hình học máy cổ điển, phân tích sai số và khả năng khái quát hóa. Lựa chọn và trích xuất đặc trưng là hai cách xây dựng đầu vào cho mô hình; cần đặt chúng trong quy trình đánh giá đúng để biết cải thiện đến từ tín hiệu hữu ích hay chỉ từ rò rỉ dữ liệu.

Sau bài học, bạn có thể:

1. Nêu được khác biệt cốt lõi giữa selection và extraction.
2. Phân loại các phương pháp filter, wrapper, embedded và những kỹ thuật trích xuất phổ biến.
3. Chọn phương pháp dựa trên mục tiêu, loại dữ liệu, khả năng giải thích và chi phí tính toán.
4. Hiểu giới hạn của tương quan, PCA, LDA, feature importance và biểu diễn học được.
5. Đưa bước chọn/trích xuất vào pipeline và cross-validation để tránh leakage.
6. Đánh giá chất lượng, độ ổn định và khả năng sử dụng của đặc trưng sau biến đổi.

## 2. Hai khái niệm, hai phép toán khác nhau

### 2.1. Lựa chọn đặc trưng: giữ lại một số biến gốc

Giả sử dữ liệu ban đầu có \(p\) đặc trưng:

\[
X=(x_1,x_2,\ldots,x_p).
\]

Lựa chọn đặc trưng tìm một tập chỉ số \(S\subseteq\{1,\ldots,p\}\), rồi tạo:

\[
X_{\mathrm{selected}}=X[:,S].
\]

Mỗi cột được giữ lại vẫn là biến gốc, với ý nghĩa và đơn vị ban đầu (sau các bước tiền xử lý cần thiết). Ví dụ, từ 40 cột của đơn hàng, thuật toán chọn 8 cột có ích cho dự báo. Mô hình vẫn có thể được giải thích bằng các biến như tuổi đơn, khu vực hoặc số lần quét.

Selection không nhất thiết chỉ giữ một vài biến; có thể giữ hầu hết biến nếu chúng đều có giá trị. Mục tiêu là tìm tập con phù hợp với tiêu chí đã chọn, không phải giảm số chiều bằng mọi giá.

### 2.2. Trích xuất đặc trưng: tạo biểu diễn mới

Trích xuất đặc trưng xây dựng một phép biến đổi:

\[
\phi:\mathcal X\rightarrow\mathcal Z,
\]

và tạo:

\[
Z=\phi(X).
\]

Các cột mới có thể là tổ hợp của nhiều biến gốc hoặc biểu diễn số hóa của dữ liệu thô. Ví dụ, PCA tạo các thành phần chính:

\[
z_j=w_{j1}x_1+w_{j2}x_2+\cdots+w_{jp}x_p.
\]

Mỗi thành phần \(z_j\) là một tổ hợp có trọng số của nhiều biến. Nó không còn mang trực tiếp ý nghĩa “số lần quét” hay “khoảng cách” như một cột gốc.

Trích xuất có thể:

- **Giảm chiều:** từ 100 biến thành 10 thành phần PCA.
- **Giữ nguyên số chiều:** biến đổi một biểu diễn sang hệ tọa độ khác.
- **Tăng chiều:** tạo các tương tác hoặc đặc trưng đa thức, ví dụ \(x_1^2\), \(x_1x_2\).

Vì vậy, **feature extraction không đồng nghĩa với dimensionality reduction**. Giảm chiều là một nhóm mục tiêu/kỹ thuật thường dùng trong trích xuất.

### 2.3. So sánh trực quan

~~~mermaid
flowchart TD
    X["Dữ liệu gốc: x1, x2, x3, x4, x5"]
    X --> S["Feature selection"]
    X --> E["Feature extraction"]
    S --> SS["Giữ x1, x3, x5"]
    E --> EE["Tạo z1, z2 từ tổ hợp biến gốc"]
    SS --> M1["Mô hình"]
    EE --> M2["Mô hình"]
~~~

Selection chọn một số cột hiện có; extraction tạo một không gian đặc trưng mới. Cả hai đều cần được học/đánh giá trong phạm vi dữ liệu huấn luyện của từng lần fit.

### 2.4. Bảng phân biệt nhanh

| Tiêu chí | Feature selection | Feature extraction |
| --- | --- | --- |
| Đầu ra | Tập con biến gốc | Biểu diễn/biến mới |
| Ý nghĩa cột | Thường giữ nguyên ý nghĩa ban đầu | Có thể là tổ hợp hoặc mã hóa mới |
| Số chiều | Không lớn hơn số chiều ban đầu | Có thể giảm, giữ nguyên hoặc tăng |
| Giải thích | Thường dễ truy nguyên về biến gốc | Có thể khó giải thích hơn, tùy phép biến đổi |
| Mục tiêu | Loại biến dư thừa, nhiễu hoặc ít hữu ích | Tạo biểu diễn phù hợp hơn cho mô hình |
| Ví dụ | SelectKBest, RFE, L1 selection | PCA, LDA, TF-IDF, embedding, polynomial features |

## 3. Lựa chọn đặc trưng giải quyết vấn đề nào?

### 3.1. Giảm biến dư thừa và chi phí

Một tập dữ liệu có thể chứa hàng trăm cột nhưng chỉ một phần nhỏ thực sự hữu ích. Giữ biến cần thiết có thể:

- Giảm thời gian huấn luyện và suy luận.
- Giảm bộ nhớ, chi phí thu thập và kiểm tra.
- Giảm nhiễu từ các biến không liên quan.
- Giúp mô hình dễ giải thích và bảo trì.
- Giảm rủi ro phụ thuộc vào những nguồn dữ liệu khó duy trì.

Tuy nhiên, loại biến chỉ vì nó có tương quan đơn biến thấp có thể làm mất tín hiệu xuất hiện khi kết hợp với biến khác. Ví dụ, tác động của khoảng cách có thể phụ thuộc loại dịch vụ vận chuyển.

### 3.2. Giảm đa cộng tuyến và tăng tính ổn định

Hai biến có thể gần như chứa cùng thông tin, chẳng hạn khoảng cách tính bằng km và khoảng cách tính bằng mét. Giữ cả hai có thể làm một số mô hình tuyến tính khó diễn giải hệ số hoặc làm tăng tính không ổn định.

Selection có thể giữ một biến đại diện, nhưng nếu hai biến có ý nghĩa nghiệp vụ khác nhau thì không nên loại chỉ vì tương quan cao. Cần xem mục đích mô hình, chất lượng đo lường, khả năng duy trì và cách người dùng diễn giải kết quả.

### 3.3. Không bảo đảm rằng ít biến hơn luôn tốt hơn

Nếu loại một biến chứa tín hiệu hữu ích, hiệu năng có thể giảm. Nếu chỉ giữ các biến mạnh nhất theo từng phép đo riêng lẻ, mô hình có thể bỏ lỡ tương tác. Lựa chọn đặc trưng là một phần của model selection; phải đánh giá bằng validation/cross-validation phù hợp, không quyết định chỉ từ một bảng tương quan.

## 4. Các nhóm phương pháp feature selection

### 4.1. Filter methods — lọc trước khi huấn luyện mô hình

Filter đánh giá đặc trưng bằng một tiêu chí thống kê hoặc thông tin, thường độc lập với mô hình dự đoán cuối cùng.

Một số kỹ thuật:

- **Variance threshold:** loại biến gần như không thay đổi.
- **Correlation filter:** tìm các cặp biến tương quan cao, rồi cân nhắc loại bớt.
- **Chi-square:** đánh giá liên hệ giữa biến không âm dạng phù hợp và nhãn phân loại.
- **ANOVA F-test:** đánh giá khác biệt trung bình giữa các nhóm đối với đặc trưng số theo giả định của phép kiểm.
- **Mutual information:** đo mức thông tin thống kê mà đặc trưng cung cấp về nhãn; có thể nhận diện một số quan hệ phi tuyến.

Ưu điểm: thường nhanh, dễ áp dụng cho số lượng biến lớn và ít phụ thuộc một thuật toán cụ thể.

Giới hạn: filter có thể bỏ lỡ tương tác; tương quan tuyến tính không nhận diện mọi quan hệ; kiểm định nhiều biến làm tăng nguy cơ phát hiện giả nếu không kiểm soát; kết quả phụ thuộc loại dữ liệu và cách tính điểm.

### 4.2. Wrapper methods — thử các tập con bằng mô hình

Wrapper đánh giá một tập đặc trưng bằng hiệu năng của mô hình cụ thể. Một số phương pháp:

- **Forward selection:** bắt đầu từ tập rỗng, thêm biến cải thiện tiêu chí nhiều nhất.
- **Backward elimination:** bắt đầu từ tập đầy đủ, lần lượt loại biến.
- **Sequential feature selection:** tìm tập con theo một quy tắc thêm/bớt.
- **Recursive Feature Elimination (RFE):** huấn luyện mô hình, xếp hạng biến rồi loại dần những biến ít quan trọng.

Ưu điểm: xem xét trực tiếp tác động của tập biến lên mô hình mục tiêu, có thể nắm bắt một số tương tác mà filter đơn biến bỏ lỡ.

Giới hạn: tốn kém vì phải huấn luyện nhiều mô hình; dễ overfit validation nếu thử quá nhiều tập; kết quả phụ thuộc thuật toán, metric, cách chia tập và ngân sách tìm kiếm.

### 4.3. Embedded methods — chọn biến trong quá trình học mô hình

Embedded kết hợp lựa chọn đặc trưng với huấn luyện:

- **L1 regularization (Lasso):** có thể đưa một số hệ số về 0.
- **Elastic Net:** kết hợp L1 và L2, hữu ích khi có nhóm biến tương quan.
- **Tree-based models:** có thể dùng feature importance hoặc split gain để xếp hạng biến.
- **Regularized linear models:** kiểm soát độ lớn hệ số, qua đó giảm ảnh hưởng của biến ít hữu ích.

Ưu điểm: thường hiệu quả hơn wrapper về chi phí; tiêu chí chọn gắn với mô hình học.

Giới hạn: tập biến được chọn phụ thuộc mô hình và regularization; cây có thể ưu tiên biến có nhiều điểm chia hoặc nhiều category trong một số thiết lập; các biến tương quan có thể chia sẻ hoặc thay thế importance. Hệ số bằng 0 không tự chứng minh biến không có giá trị trong mọi mô hình.

### 4.4. So sánh ba nhóm selection

| Nhóm | Dựa trên | Chi phí tương đối | Điểm mạnh | Hạn chế |
| --- | --- | --- | --- | --- |
| Filter | Thống kê/thông tin | Thấp đến vừa | Nhanh, sàng lọc diện rộng | Có thể bỏ qua tương tác |
| Wrapper | Metric của mô hình | Cao | Đánh giá tập con theo mô hình cụ thể | Tốn tính toán, dễ overfit quá trình chọn |
| Embedded | Cơ chế học của mô hình | Vừa | Gắn với quá trình huấn luyện | Phụ thuộc mô hình và cách regularize |

Không có nhóm nào tốt nhất cho mọi bài toán. Có thể dùng filter để giảm nhanh hàng nghìn biến, rồi wrapper/embedded để tinh chỉnh trong quy trình validation phù hợp.

## 5. Các cách trích xuất đặc trưng thường gặp

### 5.1. Feature engineering theo kiến thức miền

Một cách trích xuất phổ biến là tạo biến mới từ dữ liệu có sẵn bằng quy tắc nghiệp vụ:

| Dữ liệu gốc | Đặc trưng mới | Ý nghĩa |
| --- | --- | --- |
| Thời điểm tạo đơn và thời điểm dự đoán | **order_age_minutes** | Đơn đã tồn tại bao lâu |
| Thời hạn giao và thời điểm dự đoán | **remaining_time_minutes** | Còn bao lâu tới hạn |
| Số lần quét trong 24 giờ và 7 ngày | **scan_rate_change** | Nhịp cập nhật gần đây có tăng/giảm không |
| Khoảng cách và thời gian dự kiến | **average_required_speed** | Tốc độ trung bình cần có để kịp hạn |
| Nhiệt độ và độ ẩm | **heat_index** hoặc biến kết hợp phù hợp | Tóm tắt điều kiện môi trường |

Các biến mới có thể dễ giải thích hơn PCA vì chúng được định nghĩa bằng ngôn ngữ nghiệp vụ. Tuy nhiên, feature engineering cũng có thể tạo leakage nếu dùng thông tin tương lai, và có thể gây sai số nếu công thức hoặc đơn vị không phù hợp.

### 5.2. Polynomial features và interaction features

Với hai biến \(x_1,x_2\), có thể tạo:

\[
\phi(x_1,x_2)=
(x_1,x_2,x_1^2,x_2^2,x_1x_2).
\]

Các biến bậc hai và tương tác giúp mô hình tuyến tính biểu diễn một số quan hệ phi tuyến. Đổi lại, số lượng biến tăng nhanh theo số biến gốc và bậc đa thức; cần kiểm soát overfitting, chuẩn hóa và regularization.

### 5.3. PCA — Principal Component Analysis

PCA là kỹ thuật trích xuất không giám sát, tìm các hướng trực giao giữ phương sai lớn nhất của dữ liệu đã chuẩn hóa phù hợp.

Với ma trận dữ liệu đã được căn giữa \(X\), PCA tìm vector riêng của ma trận hiệp phương sai:

\[
\Sigma=\frac{1}{n-1}X^\top X.
\]

Nếu chọn \(k\) thành phần chính, dữ liệu mới là:

\[
Z=XW_k,
\]

trong đó \(W_k\) gồm \(k\) vector riêng ứng với các trị riêng lớn nhất.

PCA có thể giảm chiều và giảm tương quan tuyến tính giữa các thành phần. Nhưng:

- Thành phần chính là tổ hợp của biến gốc, có thể khó diễn giải.
- PCA ưu tiên phương sai lớn, không trực tiếp tối ưu khả năng dự báo nhãn.
- Biến có phương sai thấp vẫn có thể rất quan trọng với mục tiêu.
- Cần fit PCA trên training fold; không fit trên toàn bộ dữ liệu trước cross-validation.

### 5.4. LDA — Linear Discriminant Analysis để chiếu dữ liệu

LDA có thể được dùng như phương pháp phân loại hoặc trích xuất biểu diễn có giám sát. Ở vai trò extraction, LDA tìm hướng chiếu giúp phân biệt các lớp bằng cách cân bằng độ phân tán giữa lớp và trong lớp.

Với \(C\) lớp, số chiều phân biệt tối đa thường không vượt quá \(C-1\), và cũng không vượt quá số chiều dữ liệu ban đầu. Vì LDA dùng nhãn \(y\), mọi bước fit phải chỉ sử dụng nhãn của training fold tương ứng. Không được fit LDA trên toàn bộ dữ liệu rồi mới cross-validation.

### 5.5. TF-IDF và biểu diễn văn bản

Với văn bản, trích xuất đặc trưng có thể gồm:

- Bag of Words: vector đếm từ/ngữ.
- TF-IDF: trọng số từ dựa trên tần suất trong văn bản và mức phổ biến trong corpus.
- N-gram: biểu diễn chuỗi từ liên tiếp.
- Word/sentence embeddings: vector biểu diễn được học từ corpus hoặc mô hình pretrained.

Các biểu diễn này biến dữ liệu văn bản thô thành vector số. Vocabulary, IDF và các trạng thái học từ corpus phải được fit trên phần dữ liệu được phép; mô hình pretrained cần kiểm tra nguồn, phiên bản, quyền và khả năng dữ liệu đánh giá đã xuất hiện trong pretraining hay chưa.

### 5.6. So sánh một số phương pháp extraction

| Phương pháp | Đầu vào | Đầu ra | Có dùng nhãn? | Ghi chú |
| --- | --- | --- | --- | --- |
| Feature engineering | Biến gốc, kiến thức miền | Biến mới theo công thức | Tùy cách thiết kế | Cần kiểm tra thời gian và đơn vị |
| Polynomial/interaction | Biến số | Lũy thừa, tích biến | Không bắt buộc | Tăng nhanh số chiều |
| PCA | Ma trận số | Thành phần chính | Không | Tối đa hóa phương sai |
| LDA projection | Biến số và nhãn | Hướng phân biệt lớp | Có | Số chiều phụ thuộc số lớp |
| TF-IDF | Văn bản | Vector thưa | Không | Vocabulary/IDF học từ corpus |
| Embedding | Văn bản/ảnh/âm thanh | Vector latent | Tùy mô hình | Khó diễn giải trực tiếp hơn |

## 6. Ví dụ xuyên suốt: dự báo nguy cơ giao trễ

### 6.1. Dữ liệu ban đầu

Giả sử mỗi dòng là một đơn tại thời điểm dự đoán 10:00. Nhãn **late** bằng 1 nếu có bằng chứng đơn giao sau hạn cam kết, bằng 0 nếu có bằng chứng giao đúng hạn; các đơn chưa đủ thời gian đối soát được giữ ngoài tập huấn luyện cho tới khi nhãn chín.

Các đặc trưng ứng viên:

- **order_age_minutes**
- **remaining_time_minutes**
- **service_type**
- **region**
- **scan_count_24h**
- **scan_count_7d**
- **distance_km**
- **delivered_at**
- **final_status**

Hai cột **delivered_at** và **final_status** chỉ được biết sau khi kết quả giao hàng xuất hiện; chúng **không được dùng làm feature** cho dự báo 10:00. Chúng có thể được dùng để tạo/đối soát nhãn theo quy tắc đã chốt.

### 6.2. Ví dụ selection

Sau khi chia train/validation/test đúng kịch bản thời gian, nhóm dùng một phương pháp filter để chọn các cột gốc phù hợp. Ví dụ tập được giữ:

\[
S=\{
\text{order\_age\_minutes},
\text{remaining\_time\_minutes},
\text{service\_type},
\text{scan\_count\_24h},
\text{distance\_km}
\}.
\]

Đầu ra vẫn là năm biến gốc. Nhóm có thể giải thích một dự đoán qua tuổi đơn, thời gian còn lại, loại dịch vụ, số lần quét và khoảng cách.

Đây là một lựa chọn minh họa, không phải kết quả thống kê từ dữ liệu thật. Tập feature thực tế cần được chọn trên train của từng fold và đánh giá bằng metric phù hợp.

### 6.3. Ví dụ extraction bằng PCA

Một phương án khác dùng các biến số đã làm sạch và chuẩn hóa:

\[
X_{\mathrm{numeric}}=
[\text{order age},\text{remaining time},
\text{scan count},\text{distance}].
\]

PCA tạo:

\[
Z=[PC_1,PC_2].
\]

Mô hình nhận hai thành phần thay vì bốn biến số. Các thành phần có thể tóm tắt những tổ hợp như “mức độ chậm tiến độ” hoặc “cường độ cập nhật”, nhưng không nên đặt tên như vậy nếu chưa kiểm tra loading và ý nghĩa thực tế.

Nếu mục tiêu là giải thích cho nhân viên vận hành vì sao một đơn bị cảnh báo, PCA có thể làm diễn giải khó hơn. Nếu mục tiêu là nén một tập biến số tương quan để thử mô hình, PCA có thể đáng thử.

### 6.4. Có thể kết hợp hai cách

Một pipeline kết hợp có thể:

1. Loại cột không có sẵn tại 10:00 hoặc không được phép sử dụng.
2. Dùng filter/embedded selection để giảm số biến dư thừa.
3. Chuẩn hóa các biến số.
4. Dùng PCA để tạo biểu diễn thấp chiều.
5. Huấn luyện mô hình và đánh giá trên validation/test.

Tuy nhiên, mỗi bước fit trạng thái phải nằm trong pipeline và được fit riêng trên training fold. Selection trước PCA có thể làm mất thông tin mà PCA cần; vì vậy phải so sánh pipeline kết hợp với selection-only, extraction-only và baseline dùng feature gốc.
## 7. Cài đặt bằng scikit-learn: so sánh selection và extraction

Đoạn mã sau tạo dữ liệu minh họa, sau đó xây dựng hai pipeline:

- Pipeline A: chuẩn hóa rồi chọn \(k\) biến bằng mutual information, giữ các cột được chọn.
- Pipeline B: chuẩn hóa rồi chiếu dữ liệu bằng PCA, tạo các thành phần mới.

Dữ liệu được chia trước; mỗi pipeline được fit trên train. Validation chỉ được dùng để đánh giá. Mã không sử dụng các cột tương lai hay nhãn chưa chín.

~~~python
from functools import partial

from sklearn.datasets import make_classification
from sklearn.feature_selection import SelectKBest, mutual_info_classif
from sklearn.decomposition import PCA
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

X, y = make_classification(
    n_samples=2000,
    n_features=20,
    n_informative=6,
    n_redundant=5,
    n_repeated=0,
    n_classes=2,
    random_state=42,
)

X_train, X_valid, y_train, y_valid = train_test_split(
    X, y,
    test_size=0.25,
    stratify=y,
    random_state=42,
)

# A: selection — giữ lại các cột gốc được chọn.
selection_pipeline = Pipeline([
    ("imputer", SimpleImputer(strategy="median")),
    ("scaler", StandardScaler()),
    ("select", SelectKBest(
        score_func=partial(mutual_info_classif, random_state=42),
        k=8,
    )),
    ("classifier", LogisticRegression(max_iter=1000)),
])

# B: extraction — PCA tạo các thành phần mới.
extraction_pipeline = Pipeline([
    ("imputer", SimpleImputer(strategy="median")),
    ("scaler", StandardScaler()),
    ("pca", PCA(n_components=8)),
    ("classifier", LogisticRegression(max_iter=1000)),
])

selection_pipeline.fit(X_train, y_train)
extraction_pipeline.fit(X_train, y_train)

print(
    "Selection validation accuracy:",
    selection_pipeline.score(X_valid, y_valid),
)
print(
    "Extraction validation accuracy:",
    extraction_pipeline.score(X_valid, y_valid),
)

selected_indices = (
    selection_pipeline.named_steps["select"].get_support(indices=True)
)
print("Selected original columns:", selected_indices)

print(
    "PCA explained variance ratio:",
    extraction_pipeline.named_steps["pca"].explained_variance_ratio_,
)
~~~

**Cách đọc kết quả:**

- **selected_indices** chỉ ra những cột gốc được giữ lại; selection không tạo một hệ tọa độ mới.
- **explained_variance_ratio_** cho biết tỷ lệ phương sai được giải thích bởi từng thành phần PCA; nó **không phải** mức đóng góp dự báo của từng thành phần đối với nhãn.
- Hai pipeline có thể có accuracy khác nhau. Không thể kết luận một phương pháp tốt hơn chỉ từ một lần chia dữ liệu; cần cross-validation, nhiều seed hoặc một thiết kế đánh giá phù hợp.
- Ví dụ dùng **make_classification** để minh họa cơ chế, không đại diện cho chất lượng trên bài toán giao hàng thật.

### 7.1. Đặt selection/extraction bên trong cross-validation

Vì các bước **SelectKBest** và **PCA** nằm trong Pipeline, khi đưa pipeline vào cross-validation, mỗi fold sẽ fit imputer, scaler và bước selection/extraction trên training fold của chính vòng đó.

~~~python
from sklearn.model_selection import StratifiedKFold, cross_validate

cv = StratifiedKFold(
    n_splits=5,
    shuffle=True,
    random_state=42,
)

selection_scores = cross_validate(
    selection_pipeline,
    X_train,
    y_train,
    cv=cv,
    scoring=["accuracy", "roc_auc"],
)

extraction_scores = cross_validate(
    extraction_pipeline,
    X_train,
    y_train,
    cv=cv,
    scoring=["accuracy", "roc_auc"],
)

print("Selection ROC-AUC:", selection_scores["test_roc_auc"].mean())
print("Extraction ROC-AUC:", extraction_scores["test_roc_auc"].mean())
~~~

Với dữ liệu thời gian, không nên dùng **StratifiedKFold** ngẫu nhiên nếu nó không mô phỏng đúng tương lai; hãy thay bằng splitter theo thời gian. Với dữ liệu nhóm, giữ các đối tượng cùng nhóm theo đúng mục tiêu đánh giá. Quy tắc quan trọng vẫn là **mọi bước học trạng thái phải fit bên trong training partition**.

## 8. Cách đánh giá lựa chọn và trích xuất đặc trưng

### 8.1. Đánh giá theo nhiều tiêu chí

Không chỉ so sánh accuracy. Tùy bài toán, cần xem:

- Metric dự báo phù hợp: ROC-AUC, PR-AUC, precision, recall, F1, log loss, MAE/RMSE.
- Số đặc trưng hoặc số chiều đầu ra.
- Thời gian fit và thời gian suy luận.
- Bộ nhớ và chi phí tính toán.
- Khả năng giải thích và độ ổn định của đặc trưng.
- Mức độ phụ thuộc vào nguồn dữ liệu khó thu thập hoặc thay đổi.
- Hiệu năng theo nhóm, thời gian và các trường hợp quan trọng của nghiệp vụ.

Với bài toán mất cân bằng, accuracy có thể che giấu việc mô hình bỏ sót gần hết lớp hiếm. Hãy chọn metric gắn với chi phí sai lầm và cách sử dụng dự đoán.

### 8.2. Selection có ổn định qua các fold không?

Nếu một biến được chọn trong cả 5 fold, đó là dấu hiệu ổn định hơn so với biến chỉ xuất hiện ở một fold. Có thể đo tần suất lựa chọn:

\[
\operatorname{freq}(x_j)=
\frac{\text{số fold chọn }x_j}{\text{tổng số fold}}.
\]

Tần suất cao không chứng minh quan hệ nhân quả, nhưng giúp hiểu lựa chọn có phụ thuộc mạnh vào một cách chia dữ liệu hay không. Với các biến tương quan, các fold có thể thay phiên chọn một trong nhiều biến gần tương đương; cần đánh giá ở cấp nhóm biến hoặc theo kiến thức miền.

### 8.3. Extraction cần diễn giải theo biểu diễn

Với PCA, xem explained variance, loading và độ ổn định của thành phần. Với LDA, xem khả năng phân tách lớp và hiệu năng trên fold chưa thấy. Với TF-IDF/embedding, xem kích thước vocabulary, độ phủ từ mới, chi phí lưu trữ, khả năng khái quát hóa và quyền sử dụng corpus/mô hình pretrained.

Không nên nói “PCA giữ 95% phương sai nên giữ 95% thông tin dự báo”. Phương sai lớn không đồng nghĩa thông tin liên quan đến nhãn lớn. Tương tự, một embedding có chiều thấp không tự động tốt hơn vector gốc.

### 8.4. So sánh công bằng

Để so sánh selection với extraction:

1. Dùng cùng population và định nghĩa nhãn.
2. Dùng cùng chiến lược chia tập và cùng fold.
3. Đưa bước chọn/trích xuất vào pipeline.
4. Chọn siêu tham số trong validation/inner CV, không dùng test để điều chỉnh.
5. So sánh metric, số chiều, chi phí và khả năng giải thích.
6. Báo cáo biến thiên giữa fold hoặc seed, không chỉ một con số tốt nhất.
7. Kiểm tra train-serving parity và khả năng tạo lại feature khi triển khai.

Nếu một pipeline có nhiều cơ hội thử nghiệm hơn, cần lưu lại toàn bộ quá trình chọn để tránh báo cáo quá lạc quan do thử nhiều cấu hình.

## 9. Những lỗi thường gặp

| Sai lầm | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Gọi PCA là feature selection | Nhầm tổ hợp mới với biến gốc | PCA là extraction; nó tạo các thành phần mới |
| Loại biến chỉ vì tương quan đơn biến thấp | Bỏ mất tương tác hoặc quan hệ phi tuyến | So sánh với mô hình phù hợp và đánh giá trong CV |
| Chọn top feature trên toàn bộ dữ liệu trước CV | Leakage từ fold validation | Đặt selector trong Pipeline |
| Fit PCA trên toàn bộ X rồi mới split | Phân phối validation/test ảnh hưởng phép chiếu | Fit PCA trên training fold |
| Cho rằng phương sai PCA cao nghĩa là dự báo tốt | Nhầm cấu trúc X với thông tin về y | Đánh giá mô hình sau PCA bằng validation/test |
| Dựa duy nhất vào tree importance | Importance có thể thiên lệch và không ổn định | Kiểm tra permutation importance, stability và nhóm biến |
| Chọn feature bằng test | Test tham gia model selection | Dùng validation/inner CV; giữ test cho đánh giá cuối |
| Dùng wrapper thử quá nhiều tập trên một validation | Overfit validation | Giới hạn tìm kiếm, dùng nested CV hoặc holdout cuối |
| Chọn biến tương quan rồi không xem quan hệ nghiệp vụ | Giữ biến proxy hoặc loại biến quan trọng | Xem định nghĩa, nguồn, thời gian và khả năng triển khai |
| Trích xuất từ dữ liệu sau thời điểm dự đoán | Future leakage | Dựng feature point-in-time correct |
| Không lưu transformer đã fit | Inference tạo biểu diễn khác train | Lưu pipeline, schema và phiên bản |
| So sánh selection-only và PCA trên các split khác nhau | Không thể quy khác biệt cho phương pháp | Dùng cùng fold và cùng metric |

## 10. Quy trình thực hành đề xuất

Một quy trình lựa chọn hoặc trích xuất đặc trưng có thể triển khai theo các bước:

1. **Xác định mục tiêu và thời điểm dự đoán:** đơn vị mẫu, nhãn, cửa sổ quan sát, metric và quyết định nghiệp vụ.
2. **Kiểm tra nguồn và quyền sử dụng:** chỉ đưa vào các biến có nguồn gốc, mục đích và phạm vi hợp lệ.
3. **EDA và kiểm tra leakage:** loại biến chứa nhãn hoặc thông tin tương lai; kiểm tra timestamp và missingness.
4. **Tạo baseline với biến gốc:** đo hiệu năng ban đầu để có mốc so sánh.
5. **Thử selection:** filter để sàng lọc, sau đó wrapper/embedded nếu phù hợp.
6. **Thử extraction:** feature engineering, PCA, LDA hoặc vector hóa theo loại dữ liệu.
7. **Đặt bước fit trong Pipeline:** mọi transformer và selector được fit trên training fold.
8. **Đánh giá theo cùng split:** metric, số chiều, độ ổn định, thời gian và khả năng giải thích.
9. **Kiểm tra sai số và nhóm:** xem mô hình có giảm chất lượng ở vùng, loại dịch vụ hoặc giai đoạn nào không.
10. **Chốt biểu diễn và lưu artifact:** mapping, transformer, feature schema, phiên bản và logic tạo biến.
11. **Kiểm tra inference:** cùng dữ liệu và snapshot phải tạo biểu diễn nhất quán với lúc train.
12. **Theo dõi sau triển khai:** missing/unknown, drift, thay đổi nguồn và hiệu năng theo thời gian.

## 11. Bài tập tự luyện

### Bài 1 — Phân loại selection hay extraction

Phân loại các thao tác sau và giải thích:

1. Từ 30 cột gốc, giữ lại 8 cột theo SelectKBest.
2. Dùng PCA chuyển 30 cột thành 5 thành phần chính.
3. Tạo biến **remaining_time = deadline - prediction_time**.
4. Dùng L1 Logistic Regression để tạo hệ số bằng 0 cho một số biến.
5. Chuyển văn bản thành vector TF-IDF.
6. Tạo các biến \(x_1^2\) và \(x_1x_2\).

### Bài 2 — Chọn cách tiếp cận cho bài toán

Một nhóm cần dự báo nguy cơ hủy đăng ký khóa học. Họ có 200 biến gồm số lần đăng nhập, số bài đã nộp, thời gian học, loại khóa học và một số đặc trưng văn bản từ phản hồi.

Yêu cầu:

- Đề xuất một phương pháp selection để sàng lọc biến.
- Đề xuất một phương pháp extraction cho dữ liệu số hoặc văn bản.
- Nêu hai tiêu chí ngoài ROC-AUC để lựa chọn pipeline.
- Giải thích vì sao không fit selector/PCA trên toàn bộ dữ liệu trước cross-validation.

### Bài 3 — Diễn giải PCA

Một PCA giữ 90% phương sai của dữ liệu bằng 6 thành phần. Mô hình logistic regression sau PCA có ROC-AUC thấp hơn mô hình dùng 12 biến được chọn trực tiếp.

Có thể kết luận PCA sai hoặc selection luôn tốt hơn không? Nêu ít nhất ba lý do và đề xuất kiểm tra tiếp.

### Bài 4 — Phát hiện leakage trong quy trình selection

Một nhóm tính mutual information giữa từng biến và nhãn trên toàn bộ dữ liệu, chọn top 10 biến, sau đó chạy 5-fold cross-validation trên 10 biến đó.

Hãy giải thích ranh giới nào đã bị vi phạm và sửa quy trình như thế nào. Nếu nhóm đã dùng test để chọn top 10 biến, tập test còn độc lập không?

### Đáp án tự đối chiếu

**Bài 1:**

1. Selection: giữ 8 cột gốc.
2. Extraction: PCA tạo 5 tổ hợp mới.
3. Extraction/feature engineering: tạo biến mới theo công thức; phép tính không học thống kê nhưng cần timestamp hợp lệ.
4. Embedded selection: L1 có thể đưa một số hệ số về 0.
5. Extraction: chuyển văn bản thành biểu diễn vector.
6. Extraction: tạo biến mới từ lũy thừa và tương tác.

**Bài 2:** Có thể dùng filter như mutual information hoặc ANOVA/chi-square phù hợp kiểu dữ liệu để sàng lọc, sau đó embedded như L1 hoặc tree-based để đánh giá. Với biến số, thử PCA; với văn bản, thử TF-IDF hoặc embedding được phép sử dụng. Ngoài ROC-AUC, có thể xem PR-AUC/recall ở ngưỡng vận hành, số chiều, thời gian suy luận và khả năng giải thích. Selector/PCA học từ toàn bộ dữ liệu sẽ thấy phân phối hoặc nhãn của validation fold, gây leakage; phải đặt trong Pipeline để fit riêng trên training fold.

**Bài 3:** Không thể kết luận PCA sai. PCA tối đa hóa phương sai chứ không tối ưu trực tiếp thông tin dự báo; tín hiệu liên quan nhãn có thể nằm ở hướng phương sai nhỏ. Selection có thể giữ các biến trực tiếp liên quan mục tiêu, trong khi PCA trộn cả biến nhiễu. Cũng có thể do scaling, số thành phần, split hoặc hyperparameter chưa phù hợp. Hãy kiểm tra loading, chuẩn hóa, số thành phần trong inner CV, độ ổn định qua fold và đánh giá trên cùng split/metric.

**Bài 4:** Mutual information đã được fit/chọn trên toàn bộ dữ liệu trước CV; nhãn của mỗi validation fold đã tham gia chọn top 10. Hãy đưa SelectKBest(mutual_info_classif, k=10) vào Pipeline cùng các bước tiền xử lý và mô hình, rồi chạy cross-validation trên pipeline. Nếu test đã được dùng để chọn feature, test không còn là đánh giá cuối độc lập; cần một holdout mới hoặc thiết kế đánh giá mới.

## 12. Bảng ghi nhớ

| Khái niệm | Ý chính |
| --- | --- |
| **Feature selection** | Chọn tập con các biến gốc; giữ tên/ý nghĩa biến được chọn. |
| **Feature extraction** | Biến đổi dữ liệu thành biểu diễn hoặc đặc trưng mới. |
| **Filter** | Chọn biến bằng tiêu chí thống kê/thông tin. |
| **Wrapper** | Đánh giá tập biến qua hiệu năng mô hình. |
| **Embedded** | Chọn biến trong quá trình học mô hình. |
| **Feature engineering** | Tạo biến mới dựa trên công thức hoặc kiến thức miền. |
| **PCA** | Trích xuất thành phần chính theo phương sai, không dùng nhãn. |
| **LDA projection** | Trích xuất hướng phân biệt lớp, có dùng nhãn. |
| **TF-IDF/embedding** | Chuyển văn bản thành vector đặc trưng. |
| **Leakage-safe selection** | Fit selector/extractor bên trong training fold của Pipeline. |
| **Selection stability** | Mức nhất quán của biến được chọn qua nhiều fold/lần lấy mẫu. |
| **Dimensionality reduction** | Giảm số chiều; có thể bằng selection hoặc extraction, nhưng hai cách tạo đầu ra khác nhau. |

**Kết luận:** Feature selection **giữ lại những biến gốc được chọn**, còn feature extraction **tạo ra một biểu diễn mới từ dữ liệu gốc**. Selection thường thuận lợi cho khả năng truy nguyên và giải thích; extraction có thể nén hoặc biểu diễn các quan hệ phức tạp nhưng đôi khi làm mất ý nghĩa trực tiếp của từng biến. Không nên chọn phương pháp chỉ theo số chiều hoặc điểm số trên một lần chia dữ liệu. Hãy xác định mục tiêu, kiểm tra nguồn và thời điểm của đặc trưng, đặt mọi bước fit trong pipeline của training fold, rồi so sánh hiệu năng, độ ổn định, chi phí và khả năng giải thích trên cùng một thiết kế đánh giá.
