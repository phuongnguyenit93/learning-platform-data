# Fit toàn bộ phép biến đổi chỉ trên dữ liệu được phép huấn luyện

## 1. Vì sao phải fit phép biến đổi trên đúng tập dữ liệu?

Một nhóm xây dựng mô hình dự báo giao trễ. Họ có tập dữ liệu gồm 10.000 đơn, trong đó 8.000 đơn được dùng để huấn luyện, 1.000 đơn để chọn mô hình và 1.000 đơn để đánh giá cuối. Trước khi chia tập, nhóm tính giá trị trung vị của toàn bộ cột thời gian giao hàng để điền dữ liệu thiếu, chuẩn hóa các cột số và chọn những biến có tương quan cao với nhãn.

Mô hình đạt điểm kiểm thử rất tốt. Tuy nhiên, các thống kê dùng để điền thiếu, chuẩn hóa và chọn biến đã được tính từ cả những mẫu mà mô hình được cho là chưa từng thấy. Như vậy, thông tin của validation và test đã tác động vào quy trình xây dựng mô hình, dù nhãn của test chưa trực tiếp được truyền vào thuật toán học.

Đây là **rò rỉ dữ liệu do tiền xử lý** (*preprocessing leakage*). Vấn đề nằm ở việc một phép biến đổi đã học tham số từ những mẫu không được phép tham gia bước fit. Khi chạy thật, hệ thống không có sẵn thống kê của những mẫu tương lai đó; điểm đánh giá vì vậy có thể lạc quan và không phản ánh đúng khả năng khái quát hóa.

Bài thuộc chương **Tiền xử lý dữ liệu** của mô-đun **AI_MACHINE_LEARNING**. Mô-đun hướng tới chuyển bài toán thực tế thành bài toán tìm kiếm, suy luận hoặc học máy; chuẩn bị dữ liệu, xây dựng đặc trưng, huấn luyện và so sánh mô hình học máy cổ điển, phân tích sai số và khả năng khái quát hóa. Trong quy trình này, tiền xử lý không chỉ là làm sạch dữ liệu: mỗi phép biến đổi phải được học từ đúng phần dữ liệu được phép huấn luyện và được áp dụng nhất quán ở các giai đoạn sau.

Sau bài học, bạn có thể:

1. Phân biệt thao tác **fit**, **transform** và **fit_transform**.
2. Giải thích vì sao phải chia dữ liệu trước khi fit các phép biến đổi có học tham số.
3. Xác định tập dữ liệu được phép dùng để fit trong train/validation/test và từng fold của cross-validation.
4. Áp dụng nguyên tắc này cho imputation, scaling, encoding, PCA, feature selection, target encoding và resampling.
5. Xây dựng pipeline để tránh tiền xử lý rò rỉ giữa các tập.
6. Nhận diện ngoại lệ như biến đổi xác định theo từng dòng và quy trình transductive được thiết kế riêng.
7. Kiểm tra tính nhất quán giữa tiền xử lý lúc huấn luyện và lúc suy luận.

## 2. Fit, transform và dữ liệu được phép huấn luyện

### 2.1. Ba thao tác cần phân biệt

Một transformer thường thực hiện hai công việc:

- **Fit:** học trạng thái hoặc tham số từ dữ liệu được truyền vào.
- **Transform:** sử dụng trạng thái đã học để biến đổi dữ liệu mới.
- **Fit_transform:** thường tương đương fit trên dữ liệu đầu vào rồi transform chính dữ liệu đó.

Ví dụ, bộ điền giá trị thiếu bằng trung vị cần học trung vị của từng cột. Bộ chuẩn hóa cần học trung bình và độ lệch chuẩn. Bộ mã hóa danh mục có thể học danh sách các giá trị đã gặp. Các thông tin này được lưu trong trạng thái của transformer sau khi fit.

Với tập huấn luyện \(D_{\mathrm{train}}\), ta viết:

\[
\theta=\operatorname{Fit}(D_{\mathrm{train}}),
\]

trong đó \(\theta\) là trạng thái đã học, ví dụ trung vị, trung bình, độ lệch chuẩn, danh sách category hoặc các thành phần chính.

Sau đó:

\[
\begin{aligned}
X_{\mathrm{train}}'&=\operatorname{Transform}(X_{\mathrm{train}};\theta),\\
X_{\mathrm{valid}}'&=\operatorname{Transform}(X_{\mathrm{valid}};\theta),\\
X_{\mathrm{test}}'&=\operatorname{Transform}(X_{\mathrm{test}};\theta).
\end{aligned}
\]

Cả ba tập dùng **cùng trạng thái \(\theta\)** được học từ train. Không fit lại trên validation hoặc test khi đánh giá mô hình.

### 2.2. Tập nào được phép tham gia fit?

Trong một lần đánh giá holdout thông thường:

| Tập | Mục đích | Có được fit transformer trong giai đoạn đánh giá? |
| --- | --- | --- |
| Train | Học tham số mô hình và trạng thái tiền xử lý | **Có** |
| Validation | Chọn mô hình, siêu tham số, ngưỡng | **Không**; chỉ transform bằng trạng thái fit trên train |
| Test | Đánh giá cuối trên dữ liệu chưa dùng để lựa chọn | **Không**; chỉ transform bằng trạng thái fit đã chốt |

“Không fit trên validation/test” không có nghĩa là không được đọc chúng để tính metric. Mô hình cần dự đoán trên validation/test để đánh giá, nhưng không được dùng phân phối hoặc nhãn của các tập đó để học trạng thái tiền xử lý trong vòng đánh giá tương ứng.

Một quy trình triển khai cuối cùng có thể được huấn luyện lại trên toàn bộ **development data** (ví dụ train cộng validation) sau khi đã chọn xong thiết kế. Khi đó transformer được fit lại từ đầu trên tập huấn luyện cuối cùng ấy. Test cuối vẫn được giữ ngoài quá trình lựa chọn và fit. Điều quan trọng là mỗi lần fit phải có một tập được chỉ định rõ, không âm thầm dùng dữ liệu đánh giá.

### 2.3. “Được phép huấn luyện” có cả nghĩa kỹ thuật lẫn quyền sử dụng

Một bản ghi chỉ nên tham gia fit nếu đồng thời đáp ứng:

1. Thuộc phần dữ liệu được phân vào tập huấn luyện của lần fit hiện tại.
2. Đã có sẵn tại thời điểm dự đoán tương ứng nếu bài toán có yếu tố thời gian.
3. Được phép sử dụng cho mục đích huấn luyện theo quyền, hợp đồng và chính sách dữ liệu áp dụng.
4. Có chất lượng và trạng thái nhãn phù hợp với phép biến đổi.
5. Không vi phạm ranh giới giữa đối tượng, nhóm hoặc thời gian mà thiết kế đánh giá yêu cầu.

Do đó, một bảng dữ liệu có thể truy cập không đồng nghĩa mọi dòng trong bảng được phép dùng để fit. Bộ lọc quyền, phạm vi và thời điểm cần được áp dụng **trước khi** tạo tập train cho transformer.

## 3. Ví dụ số: scaler fit sai trên toàn bộ dữ liệu

Giả sử đặc trưng thời gian xử lý (phút) của train là:

\[
X_{\mathrm{train}}=[10,20,30].
\]

Một mẫu test có giá trị 1000. Bộ chuẩn hóa z-score dùng:

\[
z=\frac{x-\mu}{\sigma}.
\]

Nếu fit đúng trên train:

\[
\mu_{\mathrm{train}}=20,\qquad
\sigma_{\mathrm{train}}=\sqrt{\frac{(10-20)^2+(20-20)^2+(30-20)^2}{3}}
\approx8.165.
\]

Nếu fit sai trên cả train và test, trung bình của bốn mẫu là:

\[
\mu_{\mathrm{all}}=\frac{10+20+30+1000}{4}=265.
\]

Ngay cả khi không sử dụng nhãn test, giá trị 1000 đã làm thay đổi trung bình và độ lệch chuẩn dùng để biến đổi train. Mô hình vì thế được huấn luyện trong một hệ tọa độ có thông tin về phân phối test.

| Cách fit | Dữ liệu dùng học scaler | Trung bình học được |
| --- | --- | ---: |
| Đúng | \([10,20,30]\) | 20 |
| Sai | \([10,20,30,1000]\) | 265 |

Trong thực tế, mức ảnh hưởng có thể khó nhận ra bằng mắt. Nhưng nguyên tắc không thay đổi: **thống kê của tập đánh giá không được tham gia fit transformer** trong quy trình đánh giá đó.

## 4. Những phép biến đổi phải fit trên train

### 4.1. Điền giá trị thiếu (imputation)

Các phương pháp như điền bằng trung bình, trung vị, mode hoặc giá trị ước lượng từ mô hình cần học tham số:

- Mean/median imputation học thống kê từ cột train.
- Mode imputation học category phổ biến từ train.
- KNN imputation có thể cần lưu dữ liệu train làm tập tham chiếu.
- Iterative imputation học mô hình dự đoán giá trị thiếu từ train.

Nếu tính median trên toàn bộ dataset trước khi chia, các giá trị validation/test có thể ảnh hưởng cách điền dữ liệu cho train. Khi triển khai, hệ thống không thể dùng phân phối của những mẫu tương lai đó.

**Cách đúng:** fit imputer trên train; transform train, validation, test bằng cùng imputer. Nếu một cột toàn giá trị thiếu trong một fold, cần quy định rõ cách giữ/bỏ cột và xử lý khác biệt schema giữa các fold.

### 4.2. Chuẩn hóa và biến đổi phân phối

Những transformer thường phải fit:

- StandardScaler: học trung bình và độ lệch chuẩn.
- MinMaxScaler: học min và max.
- RobustScaler: học median và các phân vị.
- QuantileTransformer: học phân phối thực nghiệm.
- PowerTransformer: học tham số biến đổi.

Không tính các thống kê này trên toàn bộ dữ liệu trước khi chia. Khi test có giá trị ngoài khoảng train, MinMaxScaler có thể tạo giá trị ngoài \([0,1]\); đó là tín hiệu dữ liệu mới khác phân phối, không nên tự fit lại scaler trên test để ép giá trị về khoảng cũ.

### 4.3. Mã hóa biến phân loại

One-hot encoding, ordinal encoding và các cách mã hóa dựa trên category có thể cần học danh sách giá trị hoặc quy tắc ánh xạ.

Ví dụ train chỉ có các loại dịch vụ **standard** và **express**, còn test xuất hiện **same_day**. Encoder phải có quy tắc xử lý category chưa thấy, chẳng hạn tạo cột unknown hoặc bỏ qua category lạ theo cấu hình. Không fit encoder trên test chỉ để thêm category đó vào danh sách đã học.

Với category có thứ tự, thứ tự phải đến từ định nghĩa nghiệp vụ có căn cứ, không tự suy ra thứ tự số học từ nhãn chuỗi. Với one-hot, cần kiểm soát schema cột để train và inference nhất quán.

### 4.4. Giảm chiều và học biểu diễn

Các phép biến đổi như PCA, TruncatedSVD, NMF, ICA hoặc một bộ học embedding từ dữ liệu cần fit trên tập được phép. Nếu PCA học vector riêng từ toàn bộ dữ liệu, các thành phần chính đã phản ánh phân phối validation/test.

Đối với tokenizer/vocabulary học từ corpus, danh sách từ, tần suất, IDF hoặc từ điển cũng là trạng thái được học. Nếu đánh giá inductive learning, cần fit từ corpus train (và nguồn pretraining đã được cho phép, xác định trước), rồi transform validation/test bằng trạng thái đó.

### 4.5. Chọn đặc trưng và ngưỡng

Các phương pháp sau có thể học từ X hoặc y:

- SelectKBest, mutual information, ANOVA, chi-square.
- Recursive Feature Elimination (RFE).
- Chọn biến theo tương quan với nhãn.
- Chọn ngưỡng loại outlier dựa trên phân vị.
- Chọn ngưỡng phân loại dựa trên precision/recall hoặc chi phí nghiệp vụ.

Các bước dùng nhãn phải chỉ fit trên train của lần đánh giá tương ứng. Nếu chọn biến theo tương quan với y trên cả dataset trước cross-validation, mỗi fold validation đã ảnh hưởng đến danh sách feature của mô hình được đánh giá.

Ngưỡng phân loại cũng cần được chọn trên train/validation theo quy trình đã định; không chọn ngưỡng tối ưu trên test rồi báo metric test như một đánh giá độc lập.

### 4.6. Biến đổi dùng nhãn: target encoding

Target encoding thay category bằng thống kê mục tiêu, ví dụ tỷ lệ giao trễ trung bình của từng loại dịch vụ. Đây là phép biến đổi **có giám sát** vì nó sử dụng y.

Nếu tính tỷ lệ nhãn theo category trên toàn bộ dữ liệu, nhãn validation/test sẽ đi vào đặc trưng. Ngay cả khi chỉ tính trên train, một dòng train có thể tự góp nhãn của mình vào giá trị mã hóa, gây overfitting khi category hiếm.

Cách phù hợp là thực hiện target encoding bên trong pipeline và dùng **out-of-fold encoding** cho các dòng train: mỗi dòng được mã hóa bằng thống kê được tính từ những fold train khác, không dùng chính nhãn của dòng đó. Khi transform validation/test, dùng encoder đã fit trên toàn bộ train của lần fit hiện tại.

### 4.7. Cân bằng lớp và tạo mẫu tổng hợp

Các bước như random over-sampling, under-sampling, SMOTE hoặc Tomek links thay đổi phân phối mẫu hoặc tạo mẫu mới dựa trên dữ liệu:

- Chỉ resample train của từng fold.
- Không resample validation/test; các tập này cần giữ phân phối đại diện cho tình huống đánh giá.
- Trong cross-validation, thao tác resampling phải nằm trong pipeline phù hợp, thường dùng imbalanced-learn Pipeline.
- Nếu dùng SMOTE, phải kiểm tra khoảng cách và đặc trưng có ý nghĩa; không áp dụng mù quáng lên mã category đã one-hot nếu phương pháp không phù hợp.

Resampling trước khi chia có thể tạo các mẫu tổng hợp gần như chia sẻ thông tin giữa train và test, làm điểm đánh giá lạc quan.

## 5. Phép biến đổi xác định và phép biến đổi có trạng thái

Không phải mọi thao tác tiền xử lý đều học tham số từ tập dữ liệu. Cần phân biệt:

| Loại thao tác | Ví dụ | Có cần fit từ train? |
| --- | --- | --- |
| Biến đổi xác định theo từng dòng, dùng quy tắc cố định | Đổi đơn vị mét sang km; tách năm/tháng từ timestamp; chuẩn hóa chuỗi theo quy tắc cố định | Không cần học tham số; vẫn phải áp dụng đúng thời điểm và phiên bản |
| Biến đổi học thống kê | Điền median, scaler, phân vị | Có |
| Biến đổi học schema/category | One-hot category, vocabulary | Có |
| Biến đổi học từ X và y | Feature selection, target encoding | Có, chỉ từ train/fold train |
| Biến đổi tái lấy mẫu | SMOTE, random undersampling | Chỉ trên train |
| Biến đổi học từ nhiều mẫu không nhãn | PCA, clustering, imputer | Có; trong đánh giá inductive, chỉ fit từ dữ liệu train được phép |

Một hàm tính tuổi đơn từ ngày tạo và ngày dự đoán có thể là phép biến đổi xác định nếu cả hai mốc đã có tại thời điểm dự đoán. Nhưng nếu dùng ngày hiện tại của máy để tính tuổi cho dữ liệu lịch sử, hoặc lấy timestamp cuối cùng sau sự kiện, thì vẫn có thể rò rỉ thời gian.

**Không fit** không có nghĩa là **không cần kiểm tra**. Một phép biến đổi cố định vẫn có thể dùng sai cột, sai timezone, sai đơn vị hoặc thông tin tương lai.

## 6. Chia dữ liệu trước, fit sau

### 6.1. Holdout split cơ bản

Quy trình tổng quát:

1. Xác định đối tượng, nhãn, thời điểm dự đoán và dữ liệu đủ quyền.
2. Chia thành train, validation, test theo kịch bản triển khai.
3. Khởi tạo transformer và mô hình.
4. Fit transformer trên train; fit mô hình bằng đặc trưng train đã biến đổi.
5. Transform validation/test bằng trạng thái đã fit; chỉ dùng để đánh giá/chọn mô hình theo vai trò đã định.
6. Chốt cấu hình và đánh giá cuối trên test chưa dùng để điều chỉnh.
7. Nếu cần mô hình triển khai cuối, fit lại pipeline từ đầu trên toàn bộ tập huấn luyện cuối cùng được phép, theo quy trình đã chốt.

Sơ đồ:

~~~mermaid
flowchart TD
    A["Dữ liệu đủ điều kiện và được phép"] --> B["Chia train / validation / test"]
    B --> C["Fit transformer trên train"]
    C --> D["Transform train"]
    C --> E["Transform validation"]
    C --> F["Transform test"]
    D --> G["Fit mô hình trên train đã biến đổi"]
    G --> H["Đánh giá/chọn bằng validation"]
    H --> I["Chốt pipeline"]
    I --> J["Đánh giá cuối trên test"]
    J --> K["Nếu cần: fit lại pipeline trên development data đã được chỉ định"]
~~~

Không nên tạo scaler/imputer đã fit trước bước B rồi dùng nó cho cả ba tập. **Chia trước, fit sau** là quy tắc mặc định cho đánh giá inductive.

### 6.2. Cross-validation: fit lại trong từng fold

Giả sử 5-fold cross-validation. Ở mỗi vòng:

- 4 fold được dùng làm training fold.
- 1 fold là validation fold.
- Imputer, scaler, encoder, feature selector và mô hình đều được fit lại trên 4 fold train.
- Fold validation chỉ được transform bằng trạng thái fit trên 4 fold đó.

Không fit một lần transformer trên toàn bộ X rồi truyền dữ liệu đã biến đổi vào cross-validation. Khi đó mọi validation fold đã góp phần tạo ra thống kê tiền xử lý trước khi được đánh giá.

### 6.3. Nested cross-validation và chọn siêu tham số

Nếu cần chọn siêu tham số, có thể dùng inner cross-validation trong outer cross-validation:

- **Outer fold:** ước lượng khả năng tổng quát hóa.
- **Inner fold:** chọn siêu tham số, feature selection hoặc ngưỡng.
- Mỗi inner/outer training partition có transformer được fit riêng theo ranh giới tương ứng.

Nếu dùng outer validation để chọn hàng trăm thiết kế rồi báo chính điểm outer đó, dữ liệu outer đã tham gia quyết định mô hình và kết quả có thể lạc quan. Nested CV giúp tách vai trò chọn mô hình và đánh giá, dù chi phí tính toán cao hơn.

### 6.4. Chia theo thời gian hoặc nhóm

Với dữ liệu thời gian, random split thường không mô phỏng đúng triển khai. Hãy dùng time-based split và fit mọi transformer trên phần quá khứ của từng fold. Nếu nhãn có cửa sổ quan sát chồng lấn, cân nhắc purge/embargo.

Nếu nhiều dòng thuộc cùng khách hàng, bệnh nhân, thiết bị hoặc đơn hàng, cần chọn group split khi mục tiêu đánh giá yêu cầu tổng quát hóa sang nhóm mới. Mọi transformer vẫn chỉ fit trên các nhóm nằm trong training partition của fold hiện tại.

## 7. Pipeline giúp thực thi đúng ranh giới fit

### 7.1. Vì sao pipeline quan trọng?

Pipeline gom các bước tiền xử lý và mô hình thành một đối tượng. Khi gọi fit trên train, mỗi bước học trạng thái từ dữ liệu train theo thứ tự. Khi gọi predict trên dữ liệu mới, pipeline chỉ sử dụng trạng thái đã học.

Điều này giảm nguy cơ quên fit scaler trên train hoặc vô tình fit lại encoder trên test. Pipeline cũng giúp cross-validation clone và fit lại toàn bộ quy trình trong từng fold.

### 7.2. Ví dụ scikit-learn với cột số và category

~~~python
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

numeric_features = [
    "order_age_minutes",
    "promised_window_minutes",
    "scan_count_24h",
]
categorical_features = [
    "service_type",
    "region",
]

numeric_pipeline = Pipeline([
    ("imputer", SimpleImputer(strategy="median")),
    ("scaler", StandardScaler()),
])

categorical_pipeline = Pipeline([
    ("imputer", SimpleImputer(strategy="most_frequent")),
    ("encoder", OneHotEncoder(handle_unknown="ignore")),
])

preprocessor = ColumnTransformer([
    ("numeric", numeric_pipeline, numeric_features),
    ("categorical", categorical_pipeline, categorical_features),
])

model = Pipeline([
    ("preprocess", preprocessor),
    ("classifier", LogisticRegression(max_iter=1000)),
])

# X_train, y_train, X_valid, y_valid da duoc tach truoc.
model.fit(X_train, y_train)        # Fit tat ca transformer chi tren train.
valid_scores = model.predict_proba(X_valid)[:, 1]  # Chi transform.
~~~

Trong ví dụ, median và mode được học từ train; scaler học trung bình/độ lệch chuẩn từ train; encoder học category từ train. Khi validation có category mới, cấu hình handle_unknown cho phép pipeline xử lý theo quy tắc đã định mà không fit lại encoder.

### 7.3. Cross-validation với pipeline

~~~python
from sklearn.model_selection import StratifiedKFold, cross_validate

cv = StratifiedKFold(
    n_splits=5,
    shuffle=True,
    random_state=42,
)

scores = cross_validate(
    model,
    X_train,
    y_train,
    cv=cv,
    scoring=["roc_auc", "average_precision"],
    return_train_score=True,
)

print("Validation ROC-AUC:", scores["test_roc_auc"].mean())
print("Validation AP:", scores["test_average_precision"].mean())
~~~

Ở đây biến model là pipeline chưa fit. cross_validate sẽ clone pipeline và fit từng bản sao trên training fold tương ứng; preprocessing vì vậy được học lại trong mỗi fold. Với dữ liệu thời gian hoặc nhóm, thay StratifiedKFold bằng splitter phù hợp với mục tiêu và cấu trúc dữ liệu.

### 7.4. Resampling cần pipeline tương ứng

Các bộ resampler của imbalanced-learn cung cấp thao tác fit_resample thay vì transformer scikit-learn thông thường. Khi cần SMOTE hoặc resampling, dùng Pipeline của imbalanced-learn để resampling chỉ xảy ra ở bước fit trên training fold; validation/test chỉ đi qua bước transform thích hợp và giữ phân phối gốc.

~~~python
from imblearn.over_sampling import SMOTE
from imblearn.pipeline import Pipeline as ImbPipeline

resampled_model = ImbPipeline([
    ("preprocess", preprocessor),
    ("sampler", SMOTE(random_state=42)),
    ("classifier", LogisticRegression(max_iter=1000)),
])

resampled_model.fit(X_train, y_train)
valid_scores = resampled_model.predict_proba(X_valid)[:, 1]
~~~

Ví dụ này chỉ minh họa vị trí của sampler trong pipeline. Trong dữ liệu có biến category, cần thiết kế cách mã hóa và thuật toán resampling tương thích; SMOTE trên toàn bộ ma trận one-hot không phải lúc nào cũng là lựa chọn phù hợp. Có thể cân nhắc các phương pháp dành cho dữ liệu hỗn hợp hoặc dùng class weights.

## 8. Các trường hợp đặc biệt cần xử lý cẩn thận

### 8.1. Target encoding và out-of-fold

Target encoding sử dụng nhãn, vì vậy phải được fit bên trong từng training fold. Cách an toàn thường gồm:

1. Chia training fold thành các subfold.
2. Với mỗi subfold, tính thống kê category từ các subfold train còn lại.
3. Mã hóa subfold bị giữ lại bằng thống kê đó.
4. Ghép các mã hóa out-of-fold thành feature train.
5. Fit mapping cuối trên toàn bộ training fold để transform validation fold.

Cần smoothing cho category ít mẫu và quy tắc xử lý category mới. Không tính mean target trên cả dataset trước khi cross-validation, và không để mỗi dòng train tự dùng nhãn của chính nó mà không có kiểm soát.

### 8.2. Feature selection

Nếu chọn top-k feature theo tương quan hoặc mutual information, lựa chọn đó phải nằm trong pipeline/cross-validation. Khi mỗi fold có feature được chọn khác nhau, đó là điều bình thường: danh sách được chọn phản ánh dữ liệu huấn luyện của fold ấy.

Nếu đã dùng validation để chọn feature thủ công nhiều lần, validation đang tham gia model selection. Cần dành một test cuối độc lập hoặc dùng nested CV để ước lượng tổng quát hóa ít thiên lệch hơn.

### 8.3. Học không giám sát trên dữ liệu không nhãn

PCA hoặc clustering không dùng y, nhưng vẫn **học từ phân phối X**. Trong đánh giá inductive thông thường, không fit chúng trên validation/test. “Không dùng nhãn” không có nghĩa “không thể rò rỉ”.

Một số hệ thống được thiết kế theo kiểu **transductive**: cho phép dùng toàn bộ dữ liệu đầu vào không nhãn của một tập đích để thích nghi. Đây là một thiết lập khác, phải được tuyên bố trước và mô phỏng đúng điều kiện triển khai. Không được dùng transductive adaptation trong thí nghiệm rồi báo như đánh giá inductive thông thường.

### 8.4. Dữ liệu ngoài và mô hình pretrained

Có thể dùng mô hình pretrained hoặc corpus ngoài nếu quyền sử dụng, thời điểm và phạm vi được xác định trước. Tuy nhiên phải ghi rõ:

- Nguồn ngoài có độc lập với test không?
- Có chứa bản sao hoặc thông tin nhãn của test không?
- Quyền dùng corpus cho pretraining/fine-tuning có phù hợp không?
- Phiên bản và cutoff dữ liệu là gì?
- Trong thực tế triển khai có cùng nguồn và trạng thái đó không?

Việc dùng dữ liệu ngoài không tự động là leakage, nhưng phải có bằng chứng về tính độc lập, quyền sử dụng và điều kiện sẵn có.

### 8.5. Thêm dữ liệu sau khi đánh giá

Sau khi test đã được dùng để đánh giá cuối, nếu đưa test vào tập huấn luyện mô hình triển khai thì điều đó có thể hợp lệ cho một lần huấn luyện mới, nhưng **không được tiếp tục gọi test cũ là tập kiểm tra độc lập** cho mô hình mới. Nếu cần đánh giá lại, phải có một tập holdout mới hoặc thiết kế đánh giá khác được xác định trước.

## 9. Khác biệt giữa fit trên train và cập nhật online

Một mô hình vận hành lâu dài có thể cần cập nhật scaler, vocabulary hoặc thống kê theo dữ liệu mới. Đây là **online/continual learning** hoặc tái huấn luyện, không phải lý do để fit lại transformer tùy tiện trên batch inference.

Cần xác định rõ một trong các chiến lược:

- **Frozen preprocessing:** giữ trạng thái transformer cố định giữa các lần dự đoán; chỉ refit trong đợt huấn luyện có kiểm soát.
- **Scheduled retraining:** định kỳ tạo training snapshot mới đã đủ quyền và nhãn; fit lại toàn pipeline rồi phát hành phiên bản mới.
- **Online update:** cập nhật trạng thái theo thuật toán và chính sách đã thiết kế, có giám sát drift, tính ổn định và khả năng rollback.

Nếu một batch inference được dùng để cập nhật scaler ngay trước khi dự đoán các mẫu trong batch, các mẫu có thể ảnh hưởng lẫn nhau và tạo hành vi khác với lúc train. Chỉ thực hiện khi kiến trúc được thiết kế rõ cho transductive/online setting và đánh giá đúng setting ấy.

## 10. Train-serving parity: dùng cùng trạng thái đã fit

Một lỗi triển khai thường gặp là huấn luyện bằng pipeline đúng nhưng production lại viết lại preprocessing bằng code khác:

- Train điền median, production điền 0.
- Train dùng category mapping đã fit, production tự tạo mapping mới theo batch.
- Train chuẩn hóa bằng mean/std của train, production tính lại mean/std của ngày hiện tại.
- Train dùng timezone UTC, production dùng local time.
- Train tính số lần quét trong 24 giờ trước \(t_0\), production lấy toàn bộ sự kiện hiện có.

Các khác biệt này tạo **training-serving skew**. Hãy lưu cùng model artifact:

- Pipeline/transformer đã fit.
- Danh sách feature, thứ tự và schema.
- Phiên bản code và thư viện.
- Quy tắc xử lý missing/unknown.
- Đơn vị, timezone và quy tắc thời gian.
- Metadata nguồn, cutoff và tập dữ liệu huấn luyện.

Khi suy luận, tải artifact đã fit và gọi transform/predict. Không fit transformer trên batch mới trừ khi đó là một quy trình online đã được thiết kế và kiểm định riêng.

## 11. Kiểm tra xem quy trình fit có rò rỉ hay không

### 11.1. Audit cho từng transformer

| Phép biến đổi | Trạng thái được học | Tập được phép fit trong một fold |
| --- | --- | --- |
| Mean/median imputer | Thống kê cột | Training fold |
| Standard/MinMax/Robust scaler | Mean/std/min/max/quantiles | Training fold |
| One-hot/ordinal encoder | Category và mapping | Training fold |
| PCA/SVD | Thành phần/biểu diễn | Training fold |
| Feature selector | Feature score hoặc mask | Training fold và nhãn train nếu có giám sát |
| Target encoder | Thống kê nhãn theo category | Training fold, dùng OOF cho train |
| Vocabulary/IDF | Từ vựng và tần suất | Corpus train được phép |
| SMOTE/undersampling | Mẫu tổng hợp/tập mẫu chọn | Chỉ training fold |
| Ngưỡng outlier học từ phân vị | Ngưỡng cắt | Training fold |

### 11.2. Các phép thử kỹ thuật

1. **Kiểm tra vị trí fit:** tìm mọi lệnh fit, fit_transform, fit_resample và xác nhận dữ liệu truyền vào thuộc training partition.
2. **Kiểm tra pipeline CV:** transformer phải nằm trong pipeline được cross-validation fit lại.
3. **Kiểm tra test bất biến:** nếu thay đổi giá trị test nhưng giữ nguyên train, trạng thái transformer đã fit phải không thay đổi.
4. **Kiểm tra category lạ:** test có category không gặp ở train phải được xử lý theo chính sách unknown, không làm encoder tự học lại.
5. **Kiểm tra dữ liệu thời gian:** feature snapshot chỉ dùng bản ghi có sẵn tại prediction_time.
6. **Kiểm tra target-derived features:** mọi phép tính dùng y phải fit trong training fold và không dùng nhãn của dòng validation/test.
7. **Kiểm tra train-serving parity:** cùng một mẫu và cùng snapshot phải tạo feature giống nhau qua pipeline train và inference.
8. **Kiểm tra quyền và phạm vi:** mọi dòng tham gia fit thuộc nguồn và mục đích được phép.

Một phép thử hữu ích: fit pipeline trên train, lưu trạng thái; thay toàn bộ giá trị validation/test bằng những giá trị cực đoan rồi kiểm tra trạng thái transformer. Nếu trạng thái thay đổi, có đường dữ liệu ngoài train đang đi vào bước fit.

### 11.3. Phân biệt lỗi leakage với distribution shift

Nếu phân phối test khác train, đó có thể là **distribution shift** thực sự chứ không phải lý do để fit scaler trên test. Hãy đo và báo cáo khác biệt, phân tích hiệu năng theo thời gian/nhóm, rồi thiết kế quy trình thích nghi có kiểm soát nếu cần.

Không “sửa” test bằng cách fit lại preprocessing trên test để metric đẹp hơn. Nếu deployment cho phép unlabeled adaptation, hãy mô tả đó là một chiến lược khác và đánh giá trong điều kiện tương ứng.

## 12. Những sai lầm thường gặp

| Sai lầm | Vì sao sai | Cách làm đúng |
| --- | --- | --- |
| Fit scaler/imputer trên toàn bộ X trước khi split | Validation/test ảnh hưởng trạng thái tiền xử lý | Split trước, fit trên train |
| Fit encoder trên train+test để biết mọi category | Test tham gia học schema trong đánh giá inductive | Fit train, quy định unknown category |
| Chọn feature bằng toàn bộ y rồi mới CV | Nhãn validation đã tác động lựa chọn | Đặt feature selection trong pipeline CV |
| SMOTE trước khi chia tập | Mẫu tổng hợp có thể lan thông tin giữa các tập | Resample trong training fold |
| Fit PCA trên toàn bộ dữ liệu vì PCA không dùng nhãn | PCA vẫn học phân phối X | Fit PCA trên training fold |
| Điền thiếu test bằng median test | Mỗi tập có trạng thái biến đổi riêng, không giống production | Dùng median đã fit từ train |
| Tính target encoding trên toàn dataset | Nhãn test/validation rò vào feature | OOF encoding trong train, mapping train để transform |
| Chọn ngưỡng dựa trên test | Test bị dùng cho model selection | Chọn trên validation/inner CV |
| Fit lại scaler trên từng batch inference | Trạng thái dự đoán trôi theo batch | Dùng artifact đã fit hoặc quy trình online được thiết kế |
| Cho rằng mọi phép biến đổi đều phải fit | Nhầm biến đổi cố định với transformer học trạng thái | Phân biệt stateless và stateful, vẫn kiểm tra thời điểm |
| Dùng test cũ sau khi đưa nó vào train | Mất tính độc lập của đánh giá | Tạo holdout mới cho đánh giá độc lập |

## 13. Quy trình chuẩn đề xuất

Một workflow có thể áp dụng cho nhiều bài toán ML cổ điển:

1. **Định nghĩa mục tiêu và đơn vị mẫu:** chốt nhãn, thời điểm dự đoán, population và metric nghiệp vụ.
2. **Kiểm tra quyền và nguồn:** chỉ dùng các dòng/biến được phép cho mục đích huấn luyện.
3. **Kiểm tra thời gian và nhãn:** xác định snapshot, available_at, nhãn đủ chín và loại thông tin tương lai.
4. **Chia tập:** holdout, temporal split, group split hoặc chiến lược phù hợp; giữ test độc lập.
5. **Xây pipeline:** đưa imputer, scaler, encoder, selector và mô hình vào cùng quy trình.
6. **Cross-validation:** fit lại pipeline trong từng training fold; không tiền xử lý toàn bộ dữ liệu trước CV.
7. **Chọn mô hình:** dùng validation/inner CV; không điều chỉnh theo test.
8. **Đánh giá cuối:** transform test bằng trạng thái train đã fit và báo cáo metric cùng sai số theo nhóm.
9. **Huấn luyện triển khai:** nếu cần, fit lại pipeline từ đầu trên tập development cuối cùng đã chỉ định.
10. **Đóng gói artifact:** lưu trạng thái transformer, schema, phiên bản và metadata.
11. **Giám sát:** theo dõi drift, missing/unknown category, train-serving skew và chất lượng dự đoán.
12. **Tái huấn luyện:** chỉ dùng dữ liệu mới đã đủ điều kiện, theo một quy trình có phiên bản và đánh giá độc lập.

## 14. Bài tập tự luyện

### Bài 1 — Phát hiện fit sai

Một nhóm làm bài toán phân loại khách hàng rời bỏ dịch vụ. Họ thực hiện:

1. Gộp train, validation và test thành một bảng.
2. Điền missing bằng median toàn bảng.
3. Chuẩn hóa bằng StandardScaler trên toàn bảng.
4. Chia ngẫu nhiên thành ba tập.
5. Huấn luyện Logistic Regression trên train và báo kết quả test.

Hãy chỉ ra các bước sai và viết lại thứ tự đúng. Có thể dùng validation để chọn ngưỡng phân loại không? Có thể dùng test để chọn ngưỡng không?

### Bài 2 — Chọn phạm vi fit trong cross-validation

Một tập train được chia thành 5 fold. Ở fold thứ nhất, fold 1 làm validation, fold 2–5 làm train. Với các phép biến đổi sau, hãy nêu dữ liệu được phép fit:

- Median imputation.
- StandardScaler.
- PCA.
- Feature selection dùng nhãn.
- SMOTE.
- Target encoding.

Giải thích cách mã hóa các dòng train trong target encoding để hạn chế việc nhãn của chính dòng đó lọt vào feature.

### Bài 3 — Biến đổi nào cần fit?

Phân loại từng thao tác là **stateful (cần fit trên train)** hay **stateless (không học trạng thái từ tập)**. Nêu thêm điều kiện để dùng an toàn:

1. Đổi mét sang kilômét bằng cách chia 1000.
2. Điền giá trị thiếu bằng median của cột.
3. Tách tháng từ timestamp đã có tại thời điểm dự đoán.
4. One-hot encoding học danh sách category.
5. PCA giảm chiều.
6. Chọn 20 biến có mutual information cao nhất với nhãn.
7. Tính tuổi đơn tại thời điểm dự đoán từ thời gian tạo đơn.
8. Tính số lần quét vận đơn bằng toàn bộ log hiện có, kể cả log đồng bộ sau thời điểm dự đoán.

### Bài 4 — Huấn luyện cuối cùng sau khi chọn mô hình

Nhóm đã dùng train để fit và validation để chọn siêu tham số; test cuối chưa từng được mở. Khi đã chốt mô hình, nhóm muốn fit lại trên train+validation để có nhiều dữ liệu hơn trước khi triển khai.

Hãy giải thích có thể làm vậy không, transformer cần được fit lại trên phần nào và test còn vai trò gì. Nếu sau đó nhóm dùng test để huấn luyện lại lần nữa, có thể tiếp tục báo điểm trên chính test đó như đánh giá độc lập không?

### Đáp án tự đối chiếu

**Bài 1:** Sai ở bước 1–3 vì thống kê preprocessing đã học từ validation/test; bước 4 diễn ra quá muộn. Hãy chia dữ liệu trước, sau đó đặt imputer và scaler trong Pipeline, fit pipeline trên train, đánh giá validation/test bằng transform đã học. Có thể chọn ngưỡng trên validation (hoặc inner CV) theo metric/chi phí đã định; không chọn ngưỡng trên test nếu vẫn muốn báo test như đánh giá cuối độc lập.

**Bài 2:** Trong fold thứ nhất, tất cả transformer được fit trên phần gộp fold 2–5. Median imputation, scaler, PCA và feature selection đều chỉ học từ phần này; feature selection được dùng nhãn của fold 2–5. SMOTE chỉ resample phần train của fold, không áp dụng lên fold 1. Target encoding cần tạo mã hóa out-of-fold cho các dòng thuộc fold 2–5: mỗi phần được mã hóa bằng mapping tính từ các phần train còn lại; sau đó mapping fit trên toàn fold 2–5 được dùng để transform fold 1.

**Bài 3:**

1. Đổi đơn vị bằng hằng số — stateless; cần xác nhận đơn vị nguồn và không đổi sai trường.
2. Median imputation — stateful; median học từ train.
3. Tách tháng theo quy tắc lịch — stateless; timestamp phải sẵn có tại thời điểm dự đoán và timezone đúng.
4. One-hot học category — stateful; fit mapping từ train, quy định category lạ.
5. PCA — stateful; fit thành phần chính từ train.
6. Mutual information với nhãn — stateful/có giám sát; chọn biến trong training fold.
7. Tuổi đơn — stateless nếu mốc tạo và prediction_time đã có, phép tính không dùng thời điểm tương lai.
8. Số lần quét gồm log đến sau prediction_time — không hợp lệ do rò rỉ thời gian; phải dựng lại snapshot as-of.

**Bài 4:** Có thể fit lại pipeline trên train+validation sau khi đã chốt thiết kế, vì đó là tập huấn luyện cuối cùng được chỉ định cho mô hình triển khai. Cần fit lại toàn bộ transformer từ đầu trên train+validation, rồi fit mô hình trên dữ liệu đã biến đổi; không tái sử dụng scaler/imputer đã fit chỉ trên train nếu muốn pipeline cuối phản ánh tập mới. Test vẫn giữ độc lập để đánh giá cuối. Nếu đưa test vào huấn luyện, test cũ không còn là đánh giá độc lập; cần một tập holdout mới hoặc thiết kế đánh giá khác.

## 15. Bảng ghi nhớ

| Khái niệm | Điều cần nhớ |
| --- | --- |
| **Fit** | Học trạng thái/siêu tham số của transformer từ tập được phép huấn luyện. |
| **Transform** | Dùng trạng thái đã fit để biến đổi dữ liệu mới. |
| **Fit_transform** | Fit trên dữ liệu đầu vào rồi transform dữ liệu đó. |
| **Preprocessing leakage** | Validation/test hoặc dữ liệu ngoài phạm vi làm ảnh hưởng trạng thái tiền xử lý. |
| **Train-only fit** | Trong một lần fit, transformer chỉ học từ training partition tương ứng. |
| **Cross-validation pipeline** | Fit lại toàn bộ pipeline trong từng fold. |
| **Out-of-fold encoding** | Mã hóa dòng train bằng thống kê không dùng nhãn của chính dòng đó. |
| **Resampling** | Chỉ thực hiện trên training fold; validation/test giữ phân phối đánh giá. |
| **Stateless transform** | Quy tắc cố định, không học thống kê từ tập; vẫn phải đúng thời điểm và phiên bản. |
| **Train-serving parity** | Pipeline inference dùng cùng logic và trạng thái đã fit như lúc huấn luyện. |
| **Transductive setting** | Thiết lập đặc biệt cho phép dùng dữ liệu đầu vào đích chưa nhãn; phải công bố và đánh giá đúng bối cảnh. |
| **Final refit** | Sau khi chọn mô hình, có thể fit lại pipeline trên tập development cuối cùng; giữ test độc lập. |

**Kết luận:** Mọi phép biến đổi **có học trạng thái** phải fit trên đúng tập dữ liệu được phép huấn luyện của lần fit hiện tại. Với holdout, đó là train; với cross-validation, đó là training fold; với mô hình triển khai cuối, đó là tập huấn luyện cuối cùng đã được xác định sau khi lựa chọn mô hình. Validation và test được transform bằng trạng thái đã học, không tham gia fit trong vòng đánh giá. Kết hợp split đúng, pipeline, point-in-time checks và train-serving parity giúp điểm số phản ánh năng lực học từ dữ liệu hợp lệ, thay vì lợi thế do vô tình nhìn thấy thông tin đánh giá.
