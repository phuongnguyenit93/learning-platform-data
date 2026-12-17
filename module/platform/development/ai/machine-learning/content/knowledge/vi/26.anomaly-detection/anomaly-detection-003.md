# Isolation Forest và điểm bất thường từ quá trình chia tách

Trong nhiều bài toán thực tế, dữ liệu chủ yếu là các quan sát bình thường và chỉ một phần rất nhỏ có hành vi khác biệt. Ví dụ, nền tảng học tập có thể muốn phát hiện tài khoản đăng nhập bất thường, hoạt động học tăng đột biến hoặc lượt truy cập có mẫu khác hẳn phần còn lại. Các trường hợp này thường không có nhãn đầy đủ để huấn luyện một bộ phân loại có giám sát.

**Isolation Forest** là thuật toán phát hiện bất thường dựa trên ý tưởng: điểm khác biệt thường dễ bị cô lập khỏi phần lớn dữ liệu bằng ít phép chia ngẫu nhiên hơn. Thuật toán xây dựng nhiều cây chia tách ngẫu nhiên; mỗi cây ghi nhận độ dài đường đi cần thiết để đưa một mẫu đến nút lá. Điểm có đường đi trung bình ngắn thường được xem là bất thường hơn.

Trong module AI_MACHINE_LEARNING, Isolation Forest là một phương pháp học không giám sát để chuyển dữ liệu chưa có nhãn thành điểm bất thường, hỗ trợ xếp hạng và điều tra các quan sát đáng chú ý. Cần hiểu cách cây được tạo, cách độ dài đường đi trở thành anomaly score, cách chọn ngưỡng cảnh báo và cách đánh giá khi nhãn bất thường hiếm hoặc không có.

Sau bài học, người học có thể:

1. Giải thích vì sao điểm bất thường thường bị cô lập bằng ít lần chia hơn.
2. Mô tả cách tạo Isolation Tree bằng cách chọn ngẫu nhiên đặc trưng và ngưỡng chia.
3. Diễn giải path length và hiệu chỉnh độ dài tại nút lá.
4. Viết và giải thích công thức anomaly score của Isolation Forest.
5. Phân biệt điểm số trong bài báo gốc với score_samples và decision_function của scikit-learn.
6. Hiểu vai trò của n_estimators, max_samples, max_features, contamination và random_state.
7. Huấn luyện, xếp hạng và đánh giá cảnh báo bằng scikit-learn.
8. Nhận diện giới hạn do dữ liệu mất cân bằng, drift, đặc trưng không phù hợp và ngưỡng vận hành.

## 1. Bài toán phát hiện bất thường

Phát hiện bất thường (anomaly detection) tìm những quan sát lệch đáng kể khỏi cấu trúc phổ biến của dữ liệu. Một bất thường có thể là:

- Một giao dịch có giá trị hoặc tần suất khác thường.
- Một phiên đăng nhập từ thiết bị và vị trí chưa từng thấy.
- Một tài khoản tạo nhiều yêu cầu trong thời gian ngắn.
- Một học viên có chuỗi hoạt động khác xa hành vi thường thấy.
- Một cảm biến đột ngột ghi giá trị khác hẳn trạng thái vận hành ổn định.

Không phải mọi điểm hiếm đều là lỗi hoặc hành vi xấu. Một điểm bất thường có thể là sự kiện hợp lệ, lỗi thu thập dữ liệu, thay đổi quy trình hoặc hành vi cần điều tra. Điểm số của mô hình chỉ giúp ưu tiên xem xét; quyết định xử lý cần dựa trên bối cảnh và bằng chứng bổ sung.

### 1.1. Vì sao khó dùng phân loại có giám sát?

Nếu có đủ nhãn bình thường/bất thường, có thể huấn luyện một bộ phân loại. Nhưng trong nhiều hệ thống:

- Sự kiện bất thường rất hiếm.
- Nhãn chỉ có sau khi điều tra.
- Một phần dữ liệu chưa được kiểm tra nên nhãn thiếu.
- Hành vi bất thường thay đổi theo thời gian.
- Chi phí bỏ sót và cảnh báo nhầm rất khác nhau.

Isolation Forest không cần nhãn để xây dựng rừng cây. Nó học cấu trúc chia tách từ đặc trưng đầu vào và tạo điểm xếp hạng. Nhãn nếu có có thể được giữ riêng để đánh giá.

### 1.2. Outlier detection và novelty detection

- **Outlier detection:** dữ liệu dùng để fit có thể chứa một số điểm bất thường; thuật toán tìm các điểm cô lập trong tập quan sát.
- **Novelty detection:** mô hình được fit trên dữ liệu được xem là bình thường, sau đó chấm điểm các quan sát mới để phát hiện điểm khác với trạng thái đã học.

Isolation Forest thường được dùng cho outlier detection, nhưng cũng có thể fit trên tập tham chiếu sạch rồi dùng để chấm điểm dữ liệu mới. Cách chia dữ liệu và diễn giải ngưỡng phải phản ánh đúng tình huống triển khai.

## 2. Trực giác: điểm lạ dễ bị cô lập

Hãy tưởng tượng phần lớn học viên có số phút học mỗi ngày từ 20 đến 90 và tỷ lệ hoàn thành bài tập từ 0,3 đến 0,9. Một quan sát có số phút học 600 và tỷ lệ hoàn thành 0,02 nằm xa vùng tập trung.

Nếu chọn ngẫu nhiên một đặc trưng và một ngưỡng nằm giữa giá trị nhỏ nhất và lớn nhất của đặc trưng đó, quan sát cực đoan có thể bị tách khỏi phần lớn dữ liệu ngay sau vài lần chia. Ngược lại, một điểm nằm giữa đám đông thường cần nhiều lần chia mới trở thành một nút riêng.

Đây là trực giác chính của Isolation Forest:

- Điểm bất thường thường có đường đi ngắn.
- Điểm bình thường thường nằm trong vùng đông mẫu và có đường đi dài hơn.
- Nhiều cây với các phép chia ngẫu nhiên khác nhau giúp giảm phụ thuộc vào một cấu trúc cây duy nhất.

### 2.1. Khác với mô hình học mật độ

Isolation Forest không cần ước lượng trực tiếp mật độ xác suất của từng vùng như Gaussian Mixture Model. Nó đo mức dễ bị cô lập thông qua cấu trúc cây. Một vùng có mật độ thấp thường dễ bị cô lập, nhưng anomaly score không phải xác suất một điểm được sinh từ phân phối bất thường.

### 2.2. Không phải mọi điểm ở xa đều là bất thường

Một điểm xa có thể là một nhóm hợp lệ nhưng ít gặp, chẳng hạn nhóm người dùng mới hoặc một mùa vận hành khác. Isolation Forest có thể cho nhóm nhỏ này điểm bất thường cao nếu nó bị cô lập dễ dàng. Cần phân tích theo nhóm, thời gian và nghiệp vụ trước khi dùng điểm số làm cảnh báo.

## 3. Cách xây dựng một Isolation Tree

Isolation Forest gồm nhiều **Isolation Tree**. Mỗi cây được xây từ một mẫu con của dữ liệu và dùng các phép chia ngẫu nhiên.

### 3.1. Chọn mẫu con

Thay vì luôn dùng toàn bộ dữ liệu để tạo mỗi cây, thuật toán thường lấy một tập con có kích thước giới hạn. Việc lấy mẫu giúp cây đa dạng và giảm chi phí tính toán.

Trong scikit-learn, tham số **max_samples** điều khiển số mẫu được dùng để fit mỗi cây. Giá trị mặc định **auto** tương ứng min(256, số mẫu huấn luyện).

### 3.2. Chọn đặc trưng ngẫu nhiên

Tại một nút, cây chọn một đặc trưng từ tập đặc trưng được xét. Việc chọn ngẫu nhiên giúp các cây quan sát dữ liệu theo những hướng khác nhau.

### 3.3. Chọn ngưỡng chia ngẫu nhiên

Với đặc trưng đã chọn, thuật toán lấy một ngưỡng ngẫu nhiên trong khoảng giá trị nhỏ nhất và lớn nhất của đặc trưng tại nút:

\[
t\sim Uniform(x_{\min},x_{\max}).
\]

Các mẫu có giá trị không vượt ngưỡng đi sang một nhánh; các mẫu còn lại đi sang nhánh kia. Quá trình được lặp lại trên các nút con.

### 3.4. Khi nào cây dừng?

Một nhánh dừng khi:

- Nút chỉ còn một mẫu.
- Không thể chia tiếp vì các giá trị đặc trưng không còn biến thiên.
- Đạt giới hạn độ sâu được dùng khi xây cây.

Trong scikit-learn, chiều sâu tối đa của cây Isolation Forest được xác định theo kích thước mẫu con, thường là \(\lceil\log_2(\text{max\_samples})\rceil\). Nút lá có thể chứa nhiều hơn một mẫu; khi đó điểm số cần hiệu chỉnh theo độ dài tìm kiếm kỳ vọng trong nút lá.

### 3.5. Vì sao dùng nhiều cây?

Một cây ngẫu nhiên có thể cô lập một điểm nhanh hoặc chậm chỉ do may rủi của phép chia. Isolation Forest trung bình độ dài đường đi qua nhiều cây để có đánh giá ổn định hơn.

Sơ đồ quá trình:

```mermaid
flowchart TD
    A["Dữ liệu huấn luyện"] --> B["Lấy mẫu con cho mỗi cây"]
    B --> C["Chọn đặc trưng ngẫu nhiên"]
    C --> D["Chọn ngưỡng ngẫu nhiên trong khoảng min-max"]
    D --> E["Chia dữ liệu thành hai nhánh"]
    E --> F{"Nút đã dừng?"}
    F -->|Chưa| C
    F -->|Rồi| G["Ghi nhận đường đi của mẫu"]
    G --> H["Lặp trên nhiều cây"]
    H --> I["Tính độ dài đường đi trung bình"]
    I --> J["Tính điểm bất thường và xếp hạng"]
```

## 4. Path length — độ dài đường đi

**Path length** \(h(x)\) là số lần chia mà mẫu x đi qua từ root đến nút lá. Mỗi lần đi qua một phép chia làm độ dài tăng thêm một.

Ví dụ:

- Mẫu A đến lá sau 2 phép chia: path length = 2.
- Mẫu B đến lá sau 7 phép chia: path length = 7.

Nếu xét trên cùng kích thước mẫu con và cùng quy ước hiệu chỉnh, mẫu A được cô lập nhanh hơn nên có xu hướng bất thường hơn mẫu B.

### 4.1. Độ dài đường đi trong một cây

Giả sử một cây có các điều kiện:

1. x1 <= 30?
2. x2 <= 0,2?
3. x1 <= 70?

Một mẫu có thể đi qua ba phép chia mới đến lá. Mẫu khác rẽ sang nhánh chỉ có một điểm ngay sau phép chia đầu tiên. Mẫu thứ hai có đường đi ngắn hơn trong cây đó.

Path length không phải khoảng cách Euclidean từ điểm đến tâm cụm. Nó phụ thuộc cấu trúc phân vùng ngẫu nhiên của cây.

Với T cây trong rừng, độ dài đường đi trung bình đã hiệu chỉnh được tính:

\[
E[h(x)]=\frac{1}{T}\sum_{t=1}^{T}h_t(x),
\]

trong đó \(h_t(x)\) là path length đã hiệu chỉnh của mẫu x trong cây thứ t.

### 4.2. Hiệu chỉnh khi lá có nhiều mẫu

Nếu cây dừng vì đạt giới hạn độ sâu hoặc không thể chia tiếp, lá có thể chứa nhiều mẫu. Không thể coi mọi mẫu trong lá như đã được cô lập hoàn toàn ở cùng một độ dài quan sát được. Isolation Forest cộng một độ dài kỳ vọng để ước lượng phần đường đi còn lại.

Với nút lá chứa n mẫu, phần hiệu chỉnh thường dùng là \(c(n)\), kỳ vọng độ dài đường đi không thành công trong cây tìm kiếm nhị phân ngẫu nhiên:

\[
c(n)=
\begin{cases}
0, & n\le1,\\
1, & n=2,\\
2H(n-1)-\frac{2(n-1)}{n}, & n>2,
\end{cases}
\]

trong đó \(H(i)\) là số điều hòa:

\[
H(i)=\sum_{j=1}^{i}\frac{1}{j}.
\]

Do đó, path length đã hiệu chỉnh của mẫu trong cây có thể viết khái quát:

\[
h(x)=d+c(n_{\mathrm{leaf}}),
\]

với d là số lần chia thực tế đến lá và \(n_{\mathrm{leaf}}\) là số mẫu trong lá. Cách triển khai cụ thể có thể cộng hiệu chỉnh theo quy ước độ sâu của cây.

### 4.3. Vì sao cần chuẩn hóa theo kích thước mẫu?

Độ dài đường đi phụ thuộc kích thước mẫu con. Một cây tạo từ 64 mẫu và một cây tạo từ 256 mẫu không nên so sánh path length thô như thể chúng có cùng độ khó cô lập. Hàm \(c(n)\) giúp chuẩn hóa kỳ vọng độ dài theo quy mô mẫu.

## 5. Từ path length đến anomaly score

Trong công thức gốc của Isolation Forest, điểm bất thường của mẫu x với kích thước mẫu con n là:

\[
s(x,n)=2^{-\frac{E[h(x)]}{c(n)}}.
\]

Trong đó:

- \(E[h(x)]\): độ dài đường đi đã hiệu chỉnh trung bình qua các cây.
- \(c(n)\): độ dài đường đi kỳ vọng dùng để chuẩn hóa theo kích thước mẫu con.

### 5.1. Diễn giải điểm số gốc

Theo công thức trong bài báo:

- Điểm gần 1: mẫu có đường đi trung bình ngắn so với chuẩn hóa, có xu hướng bất thường.
- Điểm gần 0,5: đường đi gần mức kỳ vọng của mẫu bình thường trong mô hình.
- Điểm nhỏ hơn 0,5: đường đi dài hơn, thường ít bất thường hơn.

Đây là anomaly score theo công thức gốc. Không được nhầm trực tiếp với chiều tăng/giảm của **score_samples** trong scikit-learn.

### 5.2. Ví dụ tính điểm

Giả sử kích thước mẫu con n=256 và \(c(n)\) xấp xỉ 10,25. Nếu độ dài đường đi trung bình của một mẫu là 3:

\[
s(x,256)=2^{-3/10{,}25}\approx0{,}816.
\]

Nếu một mẫu khác có độ dài đường đi trung bình là 8:

\[
s(x,256)=2^{-8/10{,}25}\approx0{,}582.
\]

Mẫu có path length 3 có điểm gốc cao hơn, nên dễ bị cô lập hơn và được xem là bất thường hơn theo mô hình.

### 5.3. Điểm số không phải xác suất

Anomaly score là thước đo xếp hạng dựa trên đường đi. Giá trị 0,816 không có nghĩa xác suất mẫu là bất thường bằng 81,6%. Muốn biến điểm thành xác suất có ý nghĩa cần một quy trình calibration dựa trên dữ liệu gán nhãn phù hợp; Isolation Forest không tự cung cấp xác suất đã hiệu chuẩn.

## 6. Isolation Forest trong scikit-learn

scikit-learn cung cấp lớp **IsolationForest** trong **sklearn.ensemble**. Cần chú ý chiều điểm số giữa công thức gốc và API:

| API | Ý nghĩa | Chiều điểm số |
| --- | --- | --- |
| Công thức gốc \(s(x,n)\) | Anomaly score dựa trên path length | Cao hơn thường bất thường hơn |
| **score_samples(X)** | Điểm đối lập với anomaly score gốc | Thấp hơn thường bất thường hơn |
| **decision_function(X)** | score_samples(X) - offset_ | Âm là outlier theo ngưỡng mô hình |
| **predict(X)** | Nhãn dự đoán | -1 outlier, 1 inlier |

### 6.1. score_samples

**score_samples(X)** trả điểm mẫu theo quy ước scikit-learn. Điểm càng thấp thì mẫu càng bất thường. Nếu muốn một đại lượng tăng theo mức bất thường để xếp hạng trực quan, có thể dùng:

\[
anomaly\_score_{\mathrm{sklearn}}(x)
=-score\_samples(x).
\]

Đây chỉ là đổi dấu để thuận tiện xếp hạng, không biến điểm thành xác suất.

### 6.2. decision_function và offset

**decision_function(X)** được tính bằng:

\[
decision\_function(X)=score\_samples(X)-offset_.
\]

Giá trị âm được xem là outlier, giá trị không âm được xem là inlier. **offset_** xác định ngưỡng phân loại của mô hình.

### 6.3. predict

**predict(X)** trả:

- -1: outlier/anomaly.
- 1: inlier/normal.

Nhãn này phụ thuộc ngưỡng được xác định khi fit. Nếu cần thay đổi số lượng cảnh báo, có thể điều chỉnh quy tắc threshold trên điểm số theo dữ liệu validation và ngân sách điều tra.

## 7. Tham số quan trọng

| Tham số | Vai trò | Lưu ý |
| --- | --- | --- |
| n_estimators | Số cây trong rừng | Nhiều cây hơn thường làm điểm ổn định hơn nhưng tăng thời gian và bộ nhớ |
| max_samples | Số mẫu dùng cho mỗi cây | auto là min(256, n_samples) |
| contamination | Tỷ lệ outlier dự kiến hoặc auto | Chủ yếu xác định ngưỡng offset_ trong scikit-learn |
| max_features | Số đặc trưng được lấy để huấn luyện mỗi cây | Giá trị nhỏ có thể bỏ qua đặc trưng hữu ích trong một số cây |
| bootstrap | Có lấy mẫu bootstrap có hoàn lại hay không | Mặc định False |
| random_state | Seed ngẫu nhiên | Giúp tái lập kết quả |
| n_jobs | Số worker song song | -1 dùng tất cả CPU khả dụng |

### 7.1. n_estimators

Tăng số cây thường làm giảm biến động do ngẫu nhiên của một rừng nhỏ. Tuy nhiên, lợi ích giảm dần khi số cây đã đủ lớn. Có thể so sánh thứ hạng và điểm số giữa các random_state hoặc số cây để chọn mức ổn định với chi phí chấp nhận được.

### 7.2. max_samples

Giá trị nhỏ giúp cây nông hơn và giảm chi phí mỗi cây. Giá trị lớn cung cấp nhiều thông tin hơn cho mỗi cây nhưng có thể làm cây sâu hơn và thay đổi chuẩn hóa path length. Mặc định auto dùng tối đa 256 mẫu cho mỗi cây.

### 7.3. contamination

**contamination** không phải tham số cho biết tỷ lệ bất thường thật mà thuật toán tự học được. Trong scikit-learn:

- **contamination="auto"** dùng quy tắc ngưỡng mặc định của triển khai.
- Một số thực trong khoảng (0, 0.5] đặt ngưỡng theo phân vị của điểm **score_samples**, để số lượng mẫu bị đánh dấu trong tập fit xấp xỉ tỷ lệ đã chỉ định.

Với **contamination="auto"**, scikit-learn đặt **offset_ = -0.5** theo quy ước của triển khai. Thay đổi contamination chủ yếu thay đổi **offset_**, từ đó thay đổi **decision_function** và nhãn **predict**; các cây đã học và điểm **score_samples** không đổi. Nếu tỷ lệ bất thường thực tế chưa biết, không nên chọn contamination chỉ để ép số cảnh báo theo mong muốn mà không kiểm tra precision/recall.

### 7.4. max_features

Khi có nhiều đặc trưng, mỗi cây có thể chỉ xem một tập con. Điều này tạo thêm đa dạng, nhưng nếu một đặc trưng quan trọng hiếm khi được chọn thì khả năng cô lập các bất thường dựa vào đặc trưng đó có thể giảm. Hãy kiểm tra độ nhạy với tập đặc trưng và giá trị max_features.

## 8. Chuẩn bị dữ liệu cho Isolation Forest

Isolation Forest chia theo ngưỡng từng đặc trưng, không dùng khoảng cách Euclidean trực tiếp như K-Means hay KNN. Vì vậy, scale tuyến tính thường ít quan trọng hơn đối với cây.

### 8.1. Có cần StandardScaler không?

Một phép biến đổi affine tăng trên một cột, chẳng hạn đổi phút sang giờ, giữ nguyên thứ tự và vị trí tương đối của các giá trị trong khoảng min-max. Nếu ngưỡng được lấy đều trong khoảng, cấu trúc chia tương ứng về mặt thứ tự có thể được ánh xạ theo phép biến đổi đó. Vì vậy, Isolation Forest thường không cần StandardScaler chỉ để cân bằng đơn vị như RBF SVM.

Tuy nhiên, phép biến đổi phi tuyến, clipping hoặc log có thể thay đổi phân bố ngưỡng và cách các điểm bị cô lập. Cần xem biến đổi có phù hợp ý nghĩa dữ liệu và đánh giá tác động của nó.

### 8.2. Biến phân loại

Isolation Forest cần biểu diễn số. One-hot encoding có thể dùng được nhưng làm tăng số chiều; các cột hiếm hoặc category nhiều mức có thể ảnh hưởng đến xác suất chọn đặc trưng. Mã hóa ordinal tùy tiện có thể tạo thứ tự và khoảng cách giả. Chọn encoding theo ngữ nghĩa, kiểm tra độ ổn định và xem các nhóm category có bị chia vụn hay không.

### 8.3. Giá trị thiếu và vô hạn

Không nên để NaN hoặc vô cực lọt vào bước fit nếu estimator/phiên bản đang dùng không hỗ trợ chúng. Có thể dùng imputation trong Pipeline và fit thống kê thay thế chỉ trên train. Cần theo dõi cờ missingness riêng nếu bản thân việc thiếu dữ liệu là tín hiệu bất thường.

### 8.4. Đặc trưng theo ngữ cảnh

Một giá trị chỉ bất thường khi đặt trong bối cảnh phù hợp. 500 phút học có thể hợp lý trong một tuần nhưng không hợp lý trong một giờ; số lần đăng nhập cao có thể bình thường với tài khoản kiểm thử nhưng bất thường với tài khoản thông thường. Có thể tạo đặc trưng theo cửa sổ thời gian, nhóm người dùng hoặc lịch sử cá nhân, nhưng mọi thống kê lịch sử phải chỉ dùng thông tin có sẵn tại thời điểm dự đoán.

### 8.5. Leakage theo thời gian

Nếu mục tiêu là phát hiện sự kiện tại thời điểm t, không dùng đặc trưng chỉ xuất hiện sau t như trạng thái xử lý cuối cùng hoặc nhãn điều tra. Chia train/test theo thời gian khi cần mô phỏng triển khai tương lai; các thống kê chuẩn hóa, imputation và đặc trưng lịch sử phải được tính từ quá khứ tương ứng.

## 9. Thực hành Python với dữ liệu tổng hợp

Ví dụ tạo dữ liệu gồm phần lớn điểm bình thường và một số điểm ngoại lệ phân bố rộng. Nhãn chỉ dùng để đánh giá sau khi mô hình đã fit; Isolation Forest không nhận nhãn khi huấn luyện.

Cài thư viện nếu môi trường chưa có:

```bash
python -m pip install numpy pandas scikit-learn matplotlib
```

### 9.1. Tạo dữ liệu và chia tập

```python
import numpy as np

from sklearn.model_selection import train_test_split

rng = np.random.default_rng(42)

X_normal = rng.normal(
    loc=0.0,
    scale=1.0,
    size=(800, 2),
)
X_anomaly = rng.uniform(
    low=-6.0,
    high=6.0,
    size=(40, 2),
)

X = np.vstack([X_normal, X_anomaly])
y_reference = np.concatenate([
    np.zeros(len(X_normal), dtype=int),
    np.ones(len(X_anomaly), dtype=int),
])

X_train, X_test, y_train_reference, y_test_reference = (
    train_test_split(
        X,
        y_reference,
        test_size=0.30,
        stratify=y_reference,
        random_state=42,
    )
)

print("Train shape:", X_train.shape)
print("Test shape:", X_test.shape)
print("Reference anomaly fraction:", y_reference.mean())
```

Trong dữ liệu thực không có y_reference thì không thể stratify theo nhãn. Ở ví dụ tổng hợp, nhãn được giữ riêng để tạo tập đánh giá có đủ hai loại quan sát; nó không được truyền vào fit hoặc chọn tham số.

### 9.2. Fit Isolation Forest

```python
from sklearn.ensemble import IsolationForest

model = IsolationForest(
    n_estimators=300,
    max_samples=256,
    contamination=0.05,
    max_features=1.0,
    bootstrap=False,
    random_state=42,
    n_jobs=-1,
)

model.fit(X_train)

print("Offset:", model.offset_)
print("Number of trees:", len(model.estimators_))
```

contamination=0.05 là giả định vận hành minh họa về tỷ lệ điểm cần đánh dấu trong tập fit. Trong thực tế, cần chọn ngưỡng theo chi phí cảnh báo nhầm, khả năng điều tra và dữ liệu validation; không mặc định tỷ lệ bất thường luôn bằng 5%.

### 9.3. Lấy điểm và nhãn dự đoán

```python
score_samples = model.score_samples(X_test)
decision_scores = model.decision_function(X_test)
predictions = model.predict(X_test)

# Điểm tăng theo mức bất thường để tiện xếp hạng.
anomaly_scores = -decision_scores

predicted_anomalies = (predictions == -1).astype(int)

print("First 10 score_samples:", score_samples[:10])
print("First 10 decision scores:", decision_scores[:10])
print("First 10 anomaly scores:", anomaly_scores[:10])
print("First 10 predictions:", predictions[:10])
```

Quy ước cần nhớ: score_samples thấp hơn nghĩa là bất thường hơn; decision_function âm nghĩa là bị đánh dấu outlier; anomaly_scores ở ví dụ được đổi dấu từ decision_function nên giá trị cao hơn nghĩa là bất thường hơn.

### 9.4. Xếp hạng để điều tra

Nếu nhóm vận hành chỉ có thể kiểm tra 20 sự kiện mỗi ngày, có thể ưu tiên 20 điểm có anomaly score cao nhất:

```python
import pandas as pd

ranking = pd.DataFrame({
    "feature_1": X_test[:, 0],
    "feature_2": X_test[:, 1],
    "anomaly_score": anomaly_scores,
    "predicted_label": predicted_anomalies,
    "reference_label": y_test_reference,
})

top_cases = ranking.sort_values(
    "anomaly_score",
    ascending=False,
).head(20)

print(top_cases.to_string(index=False))
```

Trong môi trường thật, reference_label thường không tồn tại tại thời điểm xếp hạng. Cột này chỉ để đối chiếu sau trong bài thực hành; không dùng nó để sắp thứ tự hoặc chọn threshold.

## 10. Đánh giá khi có nhãn tham chiếu

Nếu một tập dữ liệu đã được điều tra và có nhãn bất thường, có thể đánh giá mô hình trên các quan sát chưa dùng để fit.

### 10.1. ROC AUC và Average Precision

ROC AUC đo khả năng xếp hạng một mẫu dương cao hơn mẫu âm trên nhiều ngưỡng. Với dữ liệu rất mất cân bằng, Precision–Recall và Average Precision thường hữu ích hơn vì tập trung vào chất lượng phát hiện lớp hiếm.

### 10.2. Precision, Recall và ngân sách cảnh báo

- Precision: trong số cảnh báo, tỷ lệ thực sự bất thường.
- Recall: trong số bất thường đã biết, tỷ lệ được phát hiện.
- False positive: quan sát bình thường bị đưa vào hàng đợi điều tra.
- False negative: bất thường bị bỏ sót.

Nếu nhóm chỉ có thể điều tra một số lượng nhỏ mỗi ngày, Precision@k hoặc Recall@k tại ngân sách cảnh báo thực tế có thể hữu ích hơn accuracy.

### 10.3. Code đánh giá

```python
from sklearn.metrics import (
    roc_auc_score,
    average_precision_score,
    classification_report,
    confusion_matrix,
)

print(
    "ROC AUC:",
    roc_auc_score(y_test_reference, anomaly_scores),
)
print(
    "Average Precision:",
    average_precision_score(y_test_reference, anomaly_scores),
)
print(
    classification_report(
        y_test_reference,
        predicted_anomalies,
        target_names=["normal", "anomaly"],
        zero_division=0,
    )
)
print("Confusion matrix:")
print(confusion_matrix(y_test_reference, predicted_anomalies))
```

ROC AUC và Average Precision dùng anomaly_scores liên tục, trong khi classification_report dùng nhãn sau threshold của contamination. Hai loại đánh giá trả lời câu hỏi khác nhau: khả năng xếp hạng và chất lượng quyết định tại một ngưỡng cụ thể.

### 10.4. Chọn threshold theo chi phí

Nếu có nhãn validation, có thể thử nhiều threshold trên anomaly_scores để xem precision/recall và số cảnh báo. Không chọn threshold bằng test rồi báo cáo chính tập test đó như đánh giá độc lập. Khi không có nhãn, có thể dùng percentile hoặc ngân sách cảnh báo để tạo hàng đợi, sau đó lấy phản hồi điều tra để xây dựng tập đánh giá dần.

## 11. Trực quan hóa điểm bất thường

Với dữ liệu hai chiều, có thể xem phân bố điểm và vùng có decision_function âm:

```python
import matplotlib.pyplot as plt

x_min, x_max = X_train[:, 0].min() - 1, X_train[:, 0].max() + 1
y_min, y_max = X_train[:, 1].min() - 1, X_train[:, 1].max() + 1

xx, yy = np.meshgrid(
    np.linspace(x_min, x_max, 250),
    np.linspace(y_min, y_max, 250),
)
grid = np.c_[xx.ravel(), yy.ravel()]
grid_decision = model.decision_function(grid).reshape(xx.shape)

plt.contourf(
    xx,
    yy,
    grid_decision,
    levels=20,
    cmap="coolwarm",
    alpha=0.45,
)
plt.contour(
    xx,
    yy,
    grid_decision,
    levels=[0],
    colors="black",
    linewidths=1.5,
)
plt.scatter(
    X_test[:, 0],
    X_test[:, 1],
    c=anomaly_scores,
    cmap="viridis",
    s=22,
    edgecolors="black",
)
plt.xlabel("Feature 1")
plt.ylabel("Feature 2")
plt.title("Isolation Forest anomaly scores")
plt.colorbar(label="Anomaly score")
plt.show()
```

Đường decision_function bằng 0 là ranh giới ngưỡng hiện tại của mô hình. Vùng có decision_function âm bị predict là outlier. Màu điểm biểu diễn anomaly score đã đổi dấu để điểm cao hơn là đáng chú ý hơn.

## 12. Diễn giải kết quả và điều tra

Isolation Forest cung cấp điểm và nhãn dự đoán, nhưng không tự giải thích nguyên nhân một điểm bị đánh dấu. Để điều tra:

1. Xem các đặc trưng có giá trị cực đoan hoặc kết hợp khác thường.
2. So sánh với các mẫu bình thường cùng nhóm, cùng thời điểm hoặc cùng loại tài khoản.
3. Kiểm tra dữ liệu thiếu, lỗi đơn vị, lỗi logging và thay đổi schema.
4. Xem lịch sử gần đây để xác định bất thường là đột biến hay xu hướng mới.
5. Ghi nhận kết quả điều tra để tạo tập nhãn phục vụ đánh giá sau này.

### 12.1. Điểm cao không chỉ ra đặc trưng gây bất thường

Một điểm có thể bị cô lập vì một đặc trưng rất khác biệt hoặc vì tổ hợp nhiều đặc trưng. Isolation Forest không cung cấp hệ số tác động trực tiếp như hồi quy tuyến tính. Có thể bổ sung phương pháp giải thích phù hợp, ví dụ phân tích đường đi trong cây, so sánh với nhóm tham chiếu hoặc công cụ giải thích cục bộ; cần kiểm tra tính ổn định của giải thích.

### 12.2. Phân tích theo nhóm

Một mô hình toàn cục có thể đánh dấu nhóm nhỏ hợp lệ là bất thường vì nhóm đó ít xuất hiện trong dữ liệu tổng thể. Hãy xem tỷ lệ cảnh báo theo phân khúc, loại thiết bị, khu vực, cohort hoặc thời gian. Nếu cần, xây mô hình riêng theo nhóm có đủ dữ liệu hoặc bổ sung đặc trưng ngữ cảnh.

### 12.3. Theo dõi thay đổi phân phối

Hành vi bình thường có thể thay đổi do mùa vụ, chiến dịch, cập nhật sản phẩm hoặc thay đổi quy trình. Mô hình fit từ dữ liệu cũ có thể đánh dấu hành vi mới hợp lệ là bất thường. Theo dõi phân phối đặc trưng, tỷ lệ cảnh báo, score distribution và phản hồi điều tra; lên lịch đánh giá/refit khi dữ liệu thay đổi đáng kể.

## 13. Hạn chế của Isolation Forest

### 13.1. Bất thường không phải lúc nào cũng dễ cô lập

Một bất thường nằm trong vùng đông dữ liệu có thể có path length dài và bị bỏ sót. Ngược lại, một nhóm nhỏ nhưng hợp lệ có thể bị cô lập nhanh và nhận điểm cao.

### 13.2. Đặc trưng không mang tín hiệu

Nếu đặc trưng không phản ánh khác biệt cần phát hiện, cây ngẫu nhiên không thể tạo tín hiệu có ý nghĩa. Nhiều đặc trưng nhiễu cũng có thể làm loãng khả năng chọn đặc trưng hữu ích.

### 13.3. Dữ liệu chiều cao và category

Trong không gian nhiều chiều, các phép chia ngẫu nhiên có thể khó cô lập bất thường theo cấu trúc tương tác phức tạp. One-hot cho category nhiều mức có thể làm số chiều tăng mạnh. Có thể cần chọn đặc trưng, gộp category hợp lý hoặc so sánh với phương pháp khác.

### 13.4. Không học quan hệ thời gian tự động

Isolation Forest trên từng dòng không tự hiểu thứ tự sự kiện hoặc chuỗi thời gian. Nếu bất thường nằm ở nhịp điệu, chu kỳ hoặc thay đổi theo thời gian, cần tạo đặc trưng cửa sổ (rolling count, time since last event, deviation from personal baseline) chỉ từ dữ liệu quá khứ, hoặc dùng mô hình chuỗi phù hợp.

### 13.5. Ngưỡng phụ thuộc vận hành

Một điểm score cao không tự nói lên chi phí của cảnh báo. Ngưỡng cần gắn với số lượng điều tra viên, độ trễ phản hồi, hậu quả bỏ sót và hậu quả cảnh báo nhầm. contamination chỉ là một cách đặt threshold ban đầu, không thay thế thiết kế vận hành.

## 14. Các lỗi thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Nhầm chiều điểm giữa công thức gốc và scikit-learn | Xếp hạng ngược bình thường/bất thường | Nhớ score_samples thấp hơn là bất thường hơn |
| Coi anomaly score là xác suất | Diễn giải sai mức độ chắc chắn | Xem đây là điểm xếp hạng, không phải probability |
| Chọn contamination bằng tỷ lệ mong muốn mà không kiểm tra | Cảnh báo quá nhiều hoặc quá ít | Chọn ngưỡng trên validation hoặc theo ngân sách và đo precision/recall |
| Chỉ dùng predict, bỏ qua score liên tục | Mất khả năng xếp hạng và đổi threshold | Lưu score_samples/decision_function |
| Đánh giá bằng accuracy trên dữ liệu mất cân bằng | Điểm cao dù bỏ sót bất thường | Xem PR AUC, recall, precision và Precision@k |
| Fit đặc trưng lịch sử bằng dữ liệu tương lai | Leakage theo thời gian | Chỉ dùng thông tin có sẵn tại thời điểm chấm |
| Coi mọi điểm hiếm là lỗi | Loại bỏ nhóm hợp lệ | Điều tra theo ngữ cảnh và phân khúc |
| Dùng quá nhiều đặc trưng nhiễu | Tín hiệu cô lập bị loãng | Chọn đặc trưng có ý nghĩa và kiểm tra ablation |
| Không cố định random_state khi so sánh | Khó tái lập kết quả | Ghi lại seed và cấu hình |
| Bỏ qua drift | Tỷ lệ cảnh báo tăng hoặc giảm bất thường | Theo dõi score, phân phối và phản hồi theo thời gian |
| Dùng nhãn test để chỉnh threshold rồi báo cáo test | Test không còn độc lập | Chọn threshold bằng validation |
| Cho rằng path length là khoảng cách Euclidean | Hiểu sai cơ chế | Path length là số phép chia trong cây |

## 15. Bài tập thực hành và tự đối chiếu

### Bài tập 1 — So sánh đường đi

Hai mẫu được chấm trên cùng một rừng có cùng kích thước mẫu con:

- Mẫu A có path length trung bình đã hiệu chỉnh là 3.
- Mẫu B có path length trung bình đã hiệu chỉnh là 8.

1. Mẫu nào có xu hướng bất thường hơn?
2. Vì sao cần trung bình qua nhiều cây?
3. Vì sao không thể so sánh path length thô giữa các mô hình dùng kích thước mẫu con rất khác nhau?

### Bài tập 2 — Tính anomaly score gốc

Cho \(c(n)=10{,}25\). Tính điểm gốc:

\[
s(x,n)=2^{-E[h(x)]/c(n)}
\]

cho hai mẫu có path length trung bình lần lượt là 3 và 8. Mẫu nào bất thường hơn theo công thức gốc?

### Bài tập 3 — Đọc API scikit-learn

Một mẫu có:

- score_samples = -0,61
- offset_ = -0,50

1. Tính decision_function.
2. predict sẽ gán mẫu là inlier hay outlier?
3. Nếu muốn xếp hạng điểm tăng theo mức bất thường, nên biến đổi score thế nào?

### Bài tập 4 — Contamination

Một nhóm đặt contamination=0,02 rồi nhận thấy khoảng 2% mẫu train bị predict là outlier.

1. Điều này có chứng minh tỷ lệ bất thường thật là 2% không?
2. Contamination ảnh hưởng chủ yếu đến thành phần nào của mô hình trong scikit-learn?
3. Nếu số cảnh báo vượt khả năng điều tra, cần đánh giá thêm điều gì?

### Bài tập 5 — Chọn metric

Một hệ thống có 10.000 sự kiện, trong đó chỉ 40 sự kiện được xác nhận là bất thường. Mô hình dự đoán tất cả là bình thường và đạt accuracy 99,6%.

1. Vì sao accuracy gây hiểu nhầm?
2. Nên xem những metric nào?
3. Nếu nhóm chỉ điều tra 20 sự kiện mỗi ngày, metric xếp hạng nào hữu ích?

### Bài tập 6 — Thiết kế dữ liệu theo thời gian

Mục tiêu là phát hiện tài khoản có hoạt động bất thường tại cuối mỗi ngày.

1. Nêu ba đặc trưng có thể tính chỉ từ lịch sử đến cuối ngày đó.
2. Nêu hai đặc trưng gây leakage nếu chỉ được biết vào ngày hôm sau.
3. Nên chia train/test như thế nào để mô phỏng triển khai tương lai?

### Gợi ý tự đối chiếu

**Bài 1:** Mẫu A có path length ngắn hơn nên thường dễ bị cô lập và bất thường hơn. Trung bình nhiều cây giúp giảm ảnh hưởng của một chuỗi phép chia ngẫu nhiên. Path length phụ thuộc quy mô mẫu con nên cần chuẩn hóa bằng \(c(n)\) khi tính anomaly score.

**Bài 2:** Với path length 3: \(2^{-3/10,25}\approx0,816\). Với path length 8: \(2^{-8/10,25}\approx0,582\). Theo công thức gốc, mẫu A có điểm cao hơn và bất thường hơn.

**Bài 3:** decision_function = \(-0,61-(-0,50)=-0,11\). Vì kết quả âm, predict gán outlier (-1). Có thể dùng \(-score\_samples\) hoặc \(-decision\_function\) để xếp hạng với chiều cao hơn là bất thường hơn; cần ghi rõ quy ước.

**Bài 4:** Không. Contamination là giả định để đặt threshold, không phải tỷ lệ bất thường được xác minh. Nó chủ yếu ảnh hưởng offset_ và nhãn predict. Cần xem precision, recall, số cảnh báo theo ngày, chi phí false positive/false negative và kết quả điều tra.

**Bài 5:** Accuracy cao chỉ vì lớp bình thường áp đảo; mô hình bỏ sót toàn bộ bất thường. Xem precision, recall, F1, PR AUC/Average Precision và confusion matrix. Với giới hạn 20 sự kiện, xem Precision@20 hoặc Recall@20 trên tập đã gán nhãn.

**Bài 6:** Có thể dùng số lần đăng nhập trong 24 giờ kết thúc tại thời điểm chấm, số thiết bị khác nhau đã dùng đến thời điểm đó, và thời gian từ lần hoạt động gần nhất. Tránh dùng kết quả điều tra ngày sau hoặc tổng số sự kiện của cả ngày nếu tại thời điểm chấm chưa có. Chia theo thời gian: fit trên các ngày trước, đánh giá trên giai đoạn sau.

## 16. Ghi nhớ

Isolation Forest phát hiện điểm bất thường qua quá trình cô lập:

1. **Lấy mẫu con:** tạo các tập dữ liệu nhỏ cho từng cây.
2. **Chia ngẫu nhiên:** chọn đặc trưng và ngưỡng trong khoảng min-max.
3. **Path length:** đếm số lần chia để mẫu đến nút lá.
4. **Hiệu chỉnh:** cộng độ dài kỳ vọng khi lá còn nhiều mẫu.
5. **Trung bình nhiều cây:** giảm ảnh hưởng của một phép chia ngẫu nhiên.
6. **Anomaly score gốc:** đường đi ngắn hơn tạo điểm bất thường cao hơn.
7. **API scikit-learn:** score_samples thấp hơn là bất thường hơn; decision_function âm được predict là outlier.
8. **Threshold:** contamination đặt ngưỡng ban đầu, không xác nhận tỷ lệ bất thường thật.
9. **Đánh giá:** ưu tiên metric cho lớp hiếm, ngân sách cảnh báo, điều tra và drift.

Isolation Forest hữu ích khi cần xếp hạng các quan sát khác biệt mà không cần nhãn đầy đủ. Điểm số chỉ là tín hiệu để ưu tiên kiểm tra; hiệu quả thực tế phụ thuộc đặc trưng, cách chia dữ liệu, ngưỡng vận hành và phản hồi điều tra theo thời gian.
