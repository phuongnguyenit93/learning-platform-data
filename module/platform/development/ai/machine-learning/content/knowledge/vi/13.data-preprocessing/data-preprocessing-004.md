# So sánh standard scaling, min-max scaling và robust scaling

## 1. Vì sao cần chuẩn hóa thang đo đặc trưng?

Một tập dữ liệu khách hàng có thể chứa:

- **Thu nhập tháng:** từ vài triệu đến hàng trăm triệu đồng.
- **Số lần truy cập:** từ 0 đến vài trăm lần.
- **Tuổi:** thường trong khoảng vài chục năm.
- **Số ngày kể từ lần mua gần nhất:** từ 0 đến hàng nghìn ngày.

Các cột này có đơn vị và độ lớn khác nhau. Với những thuật toán dựa trên khoảng cách, gradient hoặc độ lớn hệ số, một đặc trưng có giá trị số lớn có thể chi phối phép tính dù nó không quan trọng hơn về mặt nghiệp vụ.

**Feature scaling (co giãn thang đo đặc trưng)** biến đổi các giá trị số để chúng nằm trên thang đo phù hợp hơn. Ba phương pháp phổ biến là:

- **Standard scaling / standardization:** trừ trung bình và chia độ lệch chuẩn.
- **Min-max scaling:** đưa giá trị về một khoảng xác định, thường là [0,1].
- **Robust scaling:** trừ trung vị và chia khoảng tứ phân vị, giảm ảnh hưởng của ngoại lệ.

Trong module **AI_MACHINE_LEARNING**, tiền xử lý là bước chuẩn bị dữ liệu và xây dựng đặc trưng trước khi huấn luyện, so sánh mô hình và phân tích khả năng khái quát hóa. Chọn scaler phù hợp có thể giúp thuật toán học ổn định hơn, nhưng không tự sửa dữ liệu sai, không loại bỏ ngoại lệ và không bảo đảm mô hình tốt hơn trong mọi bài toán.

Sau bài học, người học có thể:

1. Giải thích công thức và ý nghĩa của StandardScaler, MinMaxScaler và RobustScaler.
2. So sánh tác động của ba phép biến đổi trên dữ liệu có phân phối thông thường và dữ liệu có ngoại lệ.
3. Chọn scaler theo thuật toán, đặc điểm dữ liệu và yêu cầu triển khai.
4. Fit scaler đúng trên tập huấn luyện, tránh rò rỉ thông tin từ validation/test.
5. Xử lý các tình huống như cột hằng, giá trị mới vượt miền train, dữ liệu thưa và đặc trưng phân loại.
6. Đánh giá tác động của scaling bằng quy trình kiểm định công bằng thay vì chỉ nhìn vào thang đo sau biến đổi.

## 2. Scaling tác động lên từng đặc trưng như thế nào?

Giả sử một ma trận dữ liệu có n hàng và d cột. Mỗi hàng là một quan sát, mỗi cột là một đặc trưng. Các scaler thông dụng **học tham số riêng cho từng cột** trên dữ liệu huấn luyện, sau đó áp dụng phép biến đổi ấy cho từng giá trị trong cột.

Với đặc trưng thứ j, ta ký hiệu giá trị đầu vào là xᵢⱼ. Sau khi biến đổi, giá trị mới là zᵢⱼ.

**Scaling không phải là chuẩn hóa từng hàng thành vector độ dài 1.** Phép chuẩn hóa vector (ví dụ L1/L2 normalization) có mục tiêu khác, thường làm cho độ dài vector của mỗi quan sát bằng 1. Ba scaler trong bài tập trung vào thang đo của từng cột.

Một điểm quan trọng khác: scaling thường áp dụng cho **đặc trưng số liên tục hoặc số đếm**. Không tự động coi mã danh mục như **region_id = 1, 2, 3** là đại lượng có khoảng cách tuyến tính. Với dữ liệu category, thường cần mã hóa phù hợp như OneHotEncoder trước hoặc trong một quy trình tiền xử lý riêng.

## 3. Standard scaling: đưa về trung bình 0 và độ lệch chuẩn 1

### 3.1. Công thức

Với đặc trưng xⱼ, StandardScaler tính trung bình μⱼ và độ lệch chuẩn σⱼ trên tập được fit:

**zᵢⱼ = (xᵢⱼ − μⱼ) / σⱼ**.

Trong đó:

- **μⱼ:** trung bình của đặc trưng j trên dữ liệu huấn luyện.
- **σⱼ:** độ lệch chuẩn của đặc trưng j trên dữ liệu huấn luyện.
- **zᵢⱼ:** giá trị sau chuẩn hóa.

Sau phép biến đổi, đặc trưng trên tập đã fit có trung bình xấp xỉ 0 và độ lệch chuẩn xấp xỉ 1. Trong scikit-learn, StandardScaler dùng độ lệch chuẩn theo cách tính population (ddof=0).

**Standard scaling không làm dữ liệu trở thành phân phối chuẩn (Gaussian).** Nó chỉ dịch chuyển và co giãn tuyến tính theo trung bình và độ lệch chuẩn. Nếu dữ liệu lệch phải, đa đỉnh hoặc có đuôi dài, hình dạng phân phối vẫn có thể lệch sau scaling.

### 3.2. Ví dụ

Xét số tiền giao dịch (đơn vị quy ước) của năm quan sát:

**x = [10, 12, 13, 15, 100]**.

Trung bình:

**μ = (10+12+13+15+100)/5 = 30**.

Phương sai population:

**σ² = [(10−30)²+(12−30)²+(13−30)²+(15−30)²+(100−30)²]/5**

**= 6.138/5 = 1.227,6**.

Độ lệch chuẩn:

**σ = √1.227,6 ≈ 35,037**.

Giá trị sau Standard scaling xấp xỉ:

| Giá trị gốc | z = (x−30)/35,037 |
| ---: | ---: |
| 10 | -0,571 |
| 12 | -0,514 |
| 13 | -0,485 |
| 15 | -0,428 |
| 100 | 1,998 |

Ngoại lệ 100 kéo trung bình lên 30 và làm độ lệch chuẩn lớn. Bốn giá trị còn lại nằm khá gần nhau sau chuẩn hóa. StandardScaler **không loại bỏ** ngoại lệ; nó dùng thống kê chịu ảnh hưởng của ngoại lệ để biến đổi toàn bộ cột.

### 3.3. Khi nào phù hợp?

Standard scaling thường là lựa chọn hợp lý cho:

- **Logistic Regression** và **Linear Regression có regularization**, vì thang đo ảnh hưởng đến độ lớn hệ số và mức phạt.
- **SVM**, đặc biệt với kernel RBF, vì khoảng cách và tích vô hướng chịu ảnh hưởng của scale.
- **K-nearest neighbors (KNN)**, vì đặc trưng lớn có thể lấn át khoảng cách.
- **PCA**, vì phương sai lớn do đơn vị đo có thể chi phối các thành phần chính.
- **K-means** và các phương pháp phân cụm dựa trên khoảng cách.
- Các mô hình tối ưu bằng gradient khi đặc trưng có scale quá chênh lệch.

StandardScaler nhạy với outlier. Nếu cột có phân phối lệch mạnh, giá trị lỗi cực lớn hoặc đuôi dài, cần kiểm tra RobustScaler, biến đổi log hoặc cách xử lý ngoại lệ phù hợp.

## 4. Min-max scaling: đưa về một khoảng xác định

### 4.1. Công thức

Với miền đích [a,b], MinMaxScaler dùng giá trị nhỏ nhất và lớn nhất của đặc trưng trên tập fit:

**z = a + [(x − x_min)/(x_max − x_min)] × (b − a)**.

Cấu hình mặc định của scikit-learn là **a=0, b=1**:

**z = (x − x_min)/(x_max − x_min)**.

Với dữ liệu huấn luyện không có cột hằng, giá trị nhỏ nhất được ánh xạ thành 0 và lớn nhất thành 1. Các giá trị còn lại nằm giữa hai mốc.

### 4.2. Ví dụ

Với **[10, 12, 13, 15, 100]**, ta có:

- x_min = 10.
- x_max = 100.
- Khoảng giá trị = 90.

Sau Min-max scaling về [0,1]:

| Giá trị gốc | z = (x−10)/90 |
| ---: | ---: |
| 10 | 0,0000 |
| 12 | 0,0222 |
| 13 | 0,0333 |
| 15 | 0,0556 |
| 100 | 1,0000 |

Bốn giá trị từ 10 đến 15 bị dồn vào khoảng rất hẹp vì giá trị 100 kéo cực đại lên cao. Đây là điểm yếu khi dữ liệu có ngoại lệ.

### 4.3. Giá trị mới có thể nằm ngoài [0,1]

MinMaxScaler học x_min và x_max từ tập huấn luyện. Khi dữ liệu mới có giá trị vượt miền đã thấy, kết quả mặc định **có thể nhỏ hơn 0 hoặc lớn hơn 1**.

Ví dụ train có min=10, max=100; giá trị mới 130 được biến đổi thành:

**(130−10)/(100−10) = 1,3333**.

Điều này không phải lỗi. Nó báo rằng giá trị mới nằm ngoài phạm vi quan sát trong train. Có thể đặt **clip=True** để cắt kết quả vào feature range, nhưng việc cắt làm mất thông tin về mức vượt ngưỡng và không giải quyết được data drift.

### 4.4. Khi nào phù hợp?

Min-max scaling hữu ích khi:

- Mô hình hoặc quy trình cần các đặc trưng nằm trong khoảng xác định.
- Dữ liệu có giới hạn vật lý rõ và ít outlier nghiêm trọng.
- Muốn giữ quan hệ thứ tự và vị trí tương đối trong miền train.
- Một số mạng neural hoặc thuật toán tối ưu hoạt động thuận lợi hơn khi đầu vào ở scale nhỏ, có kiểm soát.

Không nên mặc định mọi mô hình cần [0,1]. Min-max không làm phân phối đối xứng hoặc Gaussian, và không bảo vệ khỏi outlier. Nếu dữ liệu tương lai thường xuyên vượt min/max train, cần xem lại phân phối hoặc cách xây dựng đặc trưng.

## 5. Robust scaling: dùng trung vị và khoảng tứ phân vị

### 5.1. Công thức

RobustScaler sử dụng **median** và **interquartile range (IQR)**:

**z = (x − median(x)) / IQR(x)**,

với:

**IQR = Q₃ − Q₁**,

trong đó Q₁ là phân vị 25%, Q₃ là phân vị 75%.

Theo mặc định, RobustScaler của scikit-learn dùng quantile range (25,75), center bằng median và scale bằng IQR.

Trung vị và IQR ít bị ảnh hưởng bởi một số giá trị cực đoan hơn trung bình và độ lệch chuẩn. Vì vậy phần lớn quan sát không bị nén mạnh chỉ do một outlier rất lớn.

### 5.2. Ví dụ

Vẫn dùng:

**x = [10, 12, 13, 15, 100]**.

Theo cách nội suy phân vị tuyến tính thường dùng trong ví dụ này:

- Median = 13.
- Q₁ = 11.
- Q₃ = 15.
- IQR = 15−11 = 4.

Sau Robust scaling:

| Giá trị gốc | z = (x−13)/4 |
| ---: | ---: |
| 10 | -0,75 |
| 12 | -0,25 |
| 13 | 0,00 |
| 15 | 0,50 |
| 100 | 21,75 |

Bốn giá trị thông thường giữ được độ phân tán tương đối rõ hơn. Giá trị 100 vẫn trở thành 21,75, tức **RobustScaler không loại bỏ hoặc tự cắt outlier**. Nó chỉ dùng thống kê robust để giảm ảnh hưởng của outlier lên phép định tâm và co giãn.

Lưu ý: với tập mẫu rất nhỏ, các thư viện hoặc quy ước nội suy phân vị khác nhau có thể cho Q₁/Q₃ khác đôi chút. Khi tái lập kết quả, nên ghi rõ cách tính quantile và cấu hình scaler.

### 5.3. Khi nào phù hợp?

Robust scaling thường hữu ích khi:

- Dữ liệu có outlier hợp lệ nhưng lớn hơn nhiều so với phần lớn quan sát.
- Phân phối lệch hoặc có đuôi dài.
- Muốn các thuật toán dựa trên khoảng cách/hệ số ít bị một số cực trị chi phối.
- Chưa muốn loại bỏ các giá trị cực đoan vì chúng có ý nghĩa nghiệp vụ.

RobustScaler vẫn cần được fit trên train. Nếu IQR bằng 0 do cột hằng hoặc phần lớn giá trị trùng nhau, cần kiểm tra đặc trưng; scikit-learn xử lý scale bằng 0 để tránh chia cho 0, nhưng điều đó không làm cột trở nên hữu ích cho mô hình.

## 6. So sánh trực tiếp ba phương pháp

### 6.1. Bảng tổng hợp

| Tiêu chí | Standard scaling | Min-max scaling | Robust scaling |
| --- | --- | --- | --- |
| Thống kê dùng để fit | Mean, standard deviation | Min, max | Median, IQR |
| Công thức cơ bản | (x−μ)/σ | (x−min)/(max−min) | (x−median)/IQR |
| Tâm sau biến đổi | Mean gần 0 | Theo feature range | Median gần 0 |
| Độ phân tán | Std gần 1 | Theo khoảng đã chọn | IQR gần 1 |
| Nhạy với outlier | Cao | Cao | Thấp hơn |
| Giới hạn đầu ra | Không cố định | Khoảng đích trên train | Không cố định |
| Phân phối có thành Gaussian? | Không | Không | Không |
| Giá trị mới ngoài miền train | Không có giới hạn cố định | Có thể ngoài feature range | Không có giới hạn cố định |
| Điểm cần lưu ý | Mean/std bị kéo bởi cực trị | Min/max bị kéo bởi cực trị | Outlier vẫn còn sau biến đổi |

### 6.2. Ba phép biến đổi trên cùng một dữ liệu

| x gốc | Standard | Min-max | Robust |
| ---: | ---: | ---: | ---: |
| 10 | -0,571 | 0,0000 | -0,75 |
| 12 | -0,514 | 0,0222 | -0,25 |
| 13 | -0,485 | 0,0333 | 0,00 |
| 15 | -0,428 | 0,0556 | 0,50 |
| 100 | 1,998 | 1,0000 | 21,75 |

Bảng này minh họa tác động của outlier 100. Không thể từ đó kết luận RobustScaler luôn tốt nhất: nếu 100 là giá trị thực sự quan trọng, một phép biến đổi làm giảm ảnh hưởng của nó có thể không phù hợp với mục tiêu mô hình. Nếu 100 là lỗi nhập sai, cần xử lý ở chất lượng dữ liệu trước.

### 6.3. So sánh không chỉ bằng hình dạng dữ liệu

Một scaler có thể làm biểu đồ trông “đẹp” nhưng không cải thiện mô hình. Cần đánh giá trong bối cảnh thuật toán:

- KNN có thể thay đổi mạnh vì khoảng cách Euclidean thay đổi.
- Logistic Regression có regularization có thể thay đổi vì penalty tác động lên hệ số trong scale mới.
- SVM RBF nhạy với scale qua khoảng cách và gamma.
- Cây quyết định và Random Forest thường ít nhạy với phép biến đổi đơn điệu riêng từng cột vì thứ tự và điểm chia có thể được bảo toàn, nhưng vẫn cần kiểm tra chi tiết triển khai và tiền xử lý khác.
- PCA thay đổi theo thang đo vì phương sai và hiệp phương sai của các cột thay đổi.

Do đó, so sánh scaler phải **giữ nguyên mô hình, cách chia dữ liệu, thước đo và quy trình validation**, chỉ thay lựa chọn scaler.

## 7. Chọn scaler theo thuật toán và dữ liệu

### 7.1. Những mô hình thường cần scaling

| Nhóm mô hình | Scaling có quan trọng? | Lý do |
| --- | --- | --- |
| KNN | Thường rất quan trọng | Tính khoảng cách giữa các quan sát |
| K-means | Thường rất quan trọng | Cụm phụ thuộc khoảng cách và tâm |
| SVM tuyến tính/RBF | Thường quan trọng | Margin, kernel và khoảng cách chịu ảnh hưởng của scale |
| Logistic/Linear Regression có regularization | Thường quan trọng | Penalty tác động lên hệ số, thang đo khác nhau gây lệch |
| PCA | Quan trọng khi đơn vị/variance chênh lệch | Thành phần chính phụ thuộc phương sai |
| Neural network | Thường hữu ích | Giúp tối ưu gradient ổn định hơn trong nhiều bài toán |
| Decision Tree | Thường không bắt buộc | Chia theo ngưỡng và thứ tự giá trị |
| Random Forest | Thường không bắt buộc | Tập hợp cây dựa trên các phép chia ngưỡng |
| Naive Bayes | Tùy biến thể và giả định phân phối | GaussianNB giả định Gaussian theo đặc trưng; scaling tuyến tính có thể đổi tham số nhưng không nhất thiết cần |

**“Không bắt buộc” không có nghĩa “không bao giờ ảnh hưởng”.** Scaling có thể tương tác với xử lý thiếu, ngưỡng số học, regularization hoặc các bước tiền xử lý khác. Hãy so sánh trên validation nếu có nghi ngờ.

### 7.2. Quy tắc lựa chọn ban đầu

Có thể bắt đầu từ các gợi ý:

- **Dữ liệu tương đối cân đối, không có outlier lớn:** thử StandardScaler.
- **Đầu vào cần khoảng cố định và giá trị train nằm trong miền ổn định:** thử MinMaxScaler.
- **Nhiều outlier hợp lệ hoặc phân phối lệch:** thử RobustScaler.
- **Mô hình cây:** thử baseline không scaling; không thêm bước chỉ vì thói quen.
- **Đặc trưng có đơn vị vật lý hoặc ngưỡng nghiệp vụ:** cân nhắc giữ/biến đổi theo ngữ nghĩa, không scaling mù quáng.
- **Dữ liệu rất thưa (sparse):** kiểm tra khả năng giữ sparsity trước khi center.

Đây là cách chọn ứng viên để thử, không phải quy tắc thay thế đánh giá thực nghiệm.

### 7.3. Ngoại lệ cần xử lý trước hay dùng RobustScaler?

Hãy phân biệt ba tình huống:

1. **Outlier là lỗi dữ liệu:** ví dụ tuổi 999 do lỗi nhập. Cần sửa về nguồn, đánh dấu thiếu hoặc loại theo chính sách; RobustScaler không sửa được sự thật sai.
2. **Outlier là quan sát hợp lệ:** ví dụ một khách hàng doanh nghiệp có doanh thu lớn. Có thể giữ và thử RobustScaler, biến đổi log hoặc mô hình robust.
3. **Outlier là nhóm mục tiêu quan trọng:** ví dụ phát hiện giao dịch bất thường. Không nên loại chúng chỉ để làm phân phối đẹp; cần bảo đảm pipeline vẫn giữ tín hiệu phục vụ bài toán.

Một phép biến đổi **log1p(x)** có thể hữu ích với biến không âm và lệch phải, nhưng cần kiểm tra miền giá trị và ý nghĩa. Scaling và biến đổi phân phối là hai bước khác nhau; có thể kết hợp chúng bên trong Pipeline.

## 8. Quy trình đúng để tránh data leakage

### 8.1. Vì sao không fit scaler trên toàn bộ dữ liệu?

Giả sử tập test có một giao dịch trị giá 1 tỷ, còn tập train chỉ có giá trị tối đa 100 triệu. Nếu fit MinMaxScaler trên toàn bộ dữ liệu, min/max của test đã ảnh hưởng tới phép biến đổi dùng khi huấn luyện.

Tương tự, StandardScaler sẽ dùng cả mean/std của test; RobustScaler sẽ dùng median/IQR của test. Mặc dù scaler không dùng nhãn y, nó vẫn đã học thông tin phân phối từ dữ liệu test. Đây là **rò rỉ thông tin (data leakage)**.

Quy trình đúng:

1. Chia dữ liệu thành train và test trước.
2. Fit scaler **chỉ trên X_train**.
3. Transform X_train bằng tham số vừa học.
4. Transform X_test bằng **chính scaler đã fit**, không fit lại.
5. Trong cross-validation, mỗi fold phải fit scaler riêng trên phần train của fold.

### 8.2. Dùng Pipeline trong scikit-learn

Pipeline gói scaler và mô hình thành một đối tượng. Khi cross-validation, scaler được fit lại bên trong từng fold, tránh dùng thống kê của fold validation để huấn luyện.

~~~python
from sklearn.datasets import make_classification
from sklearn.model_selection import (
    train_test_split,
    StratifiedKFold,
    cross_val_score,
)
from sklearn.preprocessing import (
    StandardScaler,
    MinMaxScaler,
    RobustScaler,
)
from sklearn.pipeline import Pipeline
from sklearn.neighbors import KNeighborsClassifier
from sklearn.metrics import roc_auc_score

# Tạo dữ liệu giả lập có các cột khác thang đo.
X, y = make_classification(
    n_samples=1200,
    n_features=6,
    n_informative=4,
    n_redundant=0,
    random_state=42,
)

# Tạo chênh lệch đơn vị ở một đặc trưng và một số giá trị cực trị.
X[:, 0] *= 1000
X[::97, 0] *= 30

X_train, X_test, y_train, y_test = train_test_split(
    X,
    y,
    test_size=0.2,
    random_state=42,
    stratify=y,
)

scalers = {
    "standard": StandardScaler(),
    "minmax": MinMaxScaler(),
    "robust": RobustScaler(),
}

cv = StratifiedKFold(
    n_splits=5,
    shuffle=True,
    random_state=42,
)

results = {}

# Chỉ dùng CV trên train để so sánh scaler.
for name, scaler in scalers.items():
    model = Pipeline(
        steps=[
            ("scaler", scaler),
            ("classifier", KNeighborsClassifier(n_neighbors=7)),
        ]
    )

    scores = cross_val_score(
        model,
        X_train,
        y_train,
        scoring="roc_auc",
        cv=cv,
    )

    results[name] = scores.mean()
    print(
        f"{name}: mean CV AUC={scores.mean():.4f}, "
        f"std={scores.std():.4f}"
    )

# Chọn scaler theo CV, không dùng test để chọn.
best_name = max(results, key=results.get)
best_model = Pipeline(
    steps=[
        ("scaler", scalers[best_name]),
        ("classifier", KNeighborsClassifier(n_neighbors=7)),
    ]
)

best_model.fit(X_train, y_train)
test_prob = best_model.predict_proba(X_test)[:, 1]
test_auc = roc_auc_score(y_test, test_prob)

print("Scaler chọn từ CV:", best_name)
print("Test AUC (đánh giá cuối):", round(test_auc, 4))
~~~

Các điểm cần hiểu:

- **cross_val_score** nhận toàn bộ Pipeline, vì vậy scaler được fit riêng trong mỗi fold.
- **StratifiedKFold** giữ tỷ lệ lớp gần nhau giữa các fold; nếu dữ liệu có nhóm khách hàng hoặc thứ tự thời gian, cần splitter phù hợp thay vì mặc định chia ngẫu nhiên.
- Mã chọn scaler dựa trên trung bình CV rồi mới đánh giá test một lần.
- AUC được dùng vì đây là bài phân loại nhị phân; với mục tiêu khác, cần chọn metric phù hợp.
- Dữ liệu giả lập có ngẫu nhiên và outlier nhân tạo; kết quả thực tế phụ thuộc lần chạy, cấu hình và phân phối.

**Lưu ý:** Sau khi đã nhìn kết quả test và tiếp tục đổi scaler/mô hình dựa trên test, test không còn độc lập. Khi thử nhiều lựa chọn, hãy dùng validation hoặc nested cross-validation; giữ test cho lần đánh giá cuối.

### 8.3. ColumnTransformer khi dữ liệu có cả số và category

Không áp StandardScaler/MinMaxScaler/RobustScaler trực tiếp lên mã category như **city_code**. Dùng **ColumnTransformer** để biến đổi theo loại cột:

~~~python
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.preprocessing import (
    RobustScaler,
    OneHotEncoder,
)
from sklearn.pipeline import Pipeline
from sklearn.linear_model import LogisticRegression

numeric_columns = ["age", "income", "days_since_last_order"]
categorical_columns = ["region", "channel"]

numeric_pipeline = Pipeline(
    steps=[
        ("imputer", SimpleImputer(strategy="median")),
        ("scaler", RobustScaler()),
    ]
)

categorical_pipeline = Pipeline(
    steps=[
        ("imputer", SimpleImputer(strategy="most_frequent")),
        ("encoder", OneHotEncoder(handle_unknown="ignore")),
    ]
)

preprocessor = ColumnTransformer(
    transformers=[
        ("numeric", numeric_pipeline, numeric_columns),
        ("categorical", categorical_pipeline, categorical_columns),
    ],
)

model = Pipeline(
    steps=[
        ("preprocess", preprocessor),
        ("classifier", LogisticRegression(max_iter=2000)),
    ]
)

# Fit duy nhất trên dữ liệu train.
model.fit(X_train, y_train)

# Dùng cùng quy trình đã fit cho dữ liệu mới.
predictions = model.predict(X_test)
~~~

Trong một bài toán thật, **X_train** cần là DataFrame có đủ các cột đã khai báo. Ví dụ này minh họa cách tổ chức pipeline; không thể thay trực tiếp DataFrame ví dụ bằng ma trận NumPy sáu cột của đoạn trước nếu chưa xác định đúng tên và loại cột.

## 9. Các trường hợp kỹ thuật đặc biệt

### 9.1. Cột hằng hoặc độ phân tán bằng 0

Nếu một đặc trưng luôn có cùng giá trị, ta có:

- StandardScaler: độ lệch chuẩn bằng 0.
- MinMaxScaler: max − min bằng 0.
- RobustScaler: IQR có thể bằng 0.

Nếu chia trực tiếp sẽ phát sinh chia cho 0. scikit-learn có cơ chế xử lý scale bằng 0 để phép biến đổi không lỗi số học; nhưng một cột không biến thiên thường không cung cấp thông tin phân biệt cho mô hình. Cần kiểm tra và cân nhắc loại cột, thay vì chỉ dựa vào việc scaler chạy thành công.

Với RobustScaler, IQR bằng 0 có thể xuất hiện không chỉ ở cột hằng mà cả cột có nhiều giá trị trùng nhau. Hãy xem phân phối và ý nghĩa dữ liệu.

### 9.2. Dữ liệu thưa (sparse)

One-hot encoding có thể tạo ma trận rất thưa. Việc trừ trung bình trong StandardScaler sẽ biến nhiều số 0 thành giá trị khác 0 và làm ma trận trở nên dense, tiêu tốn bộ nhớ.

- **StandardScaler(with_mean=False)** có thể scale dữ liệu sparse mà không center.
- **RobustScaler(with_centering=False)** có thể tránh bước centering để hỗ trợ sparse input.
- **MinMaxScaler** không hỗ trợ sparse input theo cách thông thường; cần xem xét cấu trúc dữ liệu và phép biến đổi khác.

Không chuyển ma trận sparse sang dense một cách tự động khi số cột lớn. Hãy kiểm tra khả năng hỗ trợ của estimator và scaler trong phiên bản scikit-learn sử dụng.

### 9.3. Giá trị mới vượt miền train

Khi triển khai, phân phối có thể thay đổi:

- MinMaxScaler có thể trả về giá trị ngoài [0,1] nếu không bật clip.
- StandardScaler có thể tạo z-score rất lớn.
- RobustScaler có thể tạo giá trị rất lớn nếu điểm mới nằm xa median so với IQR.

Đây là tín hiệu cần giám sát **data drift**, không nhất thiết là lỗi transform. Nếu thường xuyên vượt miền train, cần xem lại dữ liệu, ngưỡng nghiệp vụ và kế hoạch cập nhật mô hình.

### 9.4. Cần giữ đơn vị gốc để giải thích

Scaler biến đổi đặc trưng cho mô hình; không có nghĩa dữ liệu gốc bị thay đổi vĩnh viễn. Nên lưu metadata của phép biến đổi và tên cột để có thể:

- Diễn giải giá trị trong không gian gốc.
- Tái lập pipeline.
- Phục vụ kiểm toán và gỡ lỗi.
- Đảm bảo dữ liệu suy luận dùng đúng schema, đơn vị và thứ tự cột.

Nếu cần trình bày kết quả cho người dùng, thường nên chuyển ngược hoặc hiển thị theo đơn vị nghiệp vụ thay vì nói “thu nhập bằng 1,4 độ lệch chuẩn”.

## 10. Scaling có thay đổi thứ tự và phân phối không?

Ba phép biến đổi trong cấu hình chuẩn là phép biến đổi tuyến tính tăng (khi scale dương), nên với cùng một đặc trưng, chúng thường **giữ thứ tự các quan sát**:

Nếu x₁ < x₂ thì z₁ < z₂.

Tuy nhiên, chúng thay đổi:

- Khoảng cách số giữa các điểm.
- Trung bình, độ lệch chuẩn, trung vị và các phân vị theo thang mới.
- Tương quan và khoảng cách khi kết hợp nhiều đặc trưng có thang khác nhau.
- Hệ số và mức regularization mà mô hình học được.

Scaling từng cột có thể làm thay đổi đáng kể khoảng cách giữa hai **vector quan sát**, vì mỗi chiều được nhân với hệ số khác nhau. Đây chính là lý do KNN/K-means/SVM có thể thay đổi kết quả.

Scaling không tự:

- Làm phân phối lệch thành đối xứng.
- Xóa ngoại lệ.
- Xử lý dữ liệu thiếu.
- Biến mã category thành đại lượng liên tục có ý nghĩa.
- Sửa nhãn sai hoặc rò rỉ dữ liệu.

## 11. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Fit scaler trên cả train và test | Rò rỉ thống kê của test vào huấn luyện | Chia trước, fit trên train, transform test |
| Fit scaler trước cross-validation | Thông tin validation lọt vào từng fold | Đặt scaler trong Pipeline rồi CV cả Pipeline |
| Chọn MinMax vì nghĩ dữ liệu luôn nằm [0,1] | Dữ liệu mới vượt min/max train có thể ra ngoài khoảng | Theo dõi giá trị mới; chỉ clip khi có lý do |
| Dùng StandardScaler cho dữ liệu nhiều outlier mà không kiểm tra | Mean/std bị kéo, phần lớn dữ liệu bị nén | Thử RobustScaler, log transform hoặc xử lý lỗi nguồn |
| Nghĩ RobustScaler loại bỏ outlier | Cực trị vẫn còn, có thể có giá trị rất lớn sau scale | Xử lý ngoại lệ theo nghiệp vụ nếu cần |
| Scaling mã định danh như số liên tục | Tạo khoảng cách giả giữa các ID | Loại ID hoặc xử lý như category |
| Scale cả one-hot một cách tùy tiện | Làm thay đổi độ thưa và ý nghĩa khoảng cách | Thiết kế nhánh riêng, đánh giá theo mô hình |
| Cột hằng gây chia cho 0 | Scale không mang thông tin | Kiểm tra phương sai/IQR và xử lý cột |
| Bật clip mà không kiểm tra | Mất thông tin mức độ vượt ngưỡng | Báo tỷ lệ bị clip và giám sát drift |
| Chỉ nhìn biểu đồ sau scaling | Chọn scaler theo hình thức thay vì mục tiêu | Đánh giá metric trên validation |
| Dùng scaler khác lúc train và inference | Đầu vào mô hình sai thang đo | Lưu và triển khai toàn bộ Pipeline |
| Coi standard scaling là chuẩn hóa Gaussian | Hiểu sai giả định phân phối | Phân biệt standardization với Gaussian/quantile transform |

## 12. Quy trình chọn và đánh giá scaler

Một quy trình thực hành có thể gồm:

1. **Khảo sát từng đặc trưng:** đơn vị, miền giá trị, phân phối, missing values, outlier và cột hằng.
2. **Xác định thuật toán:** khoảng cách, regularization, PCA, cây hay mô hình khác.
3. **Chọn baseline:** không scaling khi phù hợp; nếu cần, thử Standard, MinMax và Robust.
4. **Chia dữ liệu đúng:** theo nhóm hoặc thời gian nếu bài toán yêu cầu; giữ test độc lập.
5. **Đặt scaler trong Pipeline:** mọi tham số phải học trên train của mỗi fold.
6. **So sánh trên cùng metric:** cùng mô hình, cùng folds, cùng seed và cùng điều kiện tính.
7. **Phân tích sai số:** xem nhóm nào cải thiện/xấu đi, không chỉ so điểm trung bình.
8. **Kiểm tra dữ liệu mới:** giá trị ngoài miền, outlier mới, missing và schema.
9. **Lưu cả scaler và mô hình:** triển khai một Pipeline nhất quán.
10. **Giám sát drift:** nếu phân phối thay đổi đáng kể, đánh giá lại scaler và mô hình bằng quy trình có kiểm soát.

### 12.1. Bảng quyết định nhanh

| Đặc điểm dữ liệu / yêu cầu | Ứng viên nên thử đầu tiên | Cần kiểm tra thêm |
| --- | --- | --- |
| Không có outlier đáng kể, mô hình nhạy scale | StandardScaler | Phân phối lệch, regularization |
| Cần khoảng [0,1] hoặc khoảng cố định | MinMaxScaler | Giá trị mới vượt min/max |
| Có outlier hợp lệ, đuôi dài | RobustScaler | IQR nhỏ, ngoại lệ có ý nghĩa dự đoán |
| Đầu vào sparse one-hot | Không scale hoặc scaler không center phù hợp | Bộ nhớ và estimator hỗ trợ sparse |
| Mô hình cây | Baseline không scaling | Các bước tiền xử lý khác |
| Cột là ID hoặc mã category | Không dùng ba scaler như biến liên tục | One-hot/encoding phù hợp |

## 13. Bài tập tự luyện

### Bài 1 — Tính ba phép biến đổi

Cho một đặc trưng có các giá trị:

**[2, 4, 6, 8, 20]**.

Dùng độ lệch chuẩn population và cách tính phân vị tuyến tính với Q₁ là phân vị 25%, Q₃ là phân vị 75%.

1. Tính mean và standard deviation.
2. Tính min-max scaling về [0,1].
3. Tính median, Q₁, Q₃, IQR và robust scaling.
4. Nhận xét ảnh hưởng của giá trị 20 lên ba phương pháp.

### Bài 2 — Chọn scaler theo bối cảnh

Chọn một ứng viên phù hợp để bắt đầu thử và giải thích:

1. Dữ liệu thu nhập có vài giá trị rất cao nhưng đã xác minh là hợp lệ; dùng KNN.
2. Dữ liệu ảnh đã được biểu diễn thành pixel trong khoảng 0–255, mô hình cần đầu vào trong [0,1].
3. Dữ liệu đo cảm biến tương đối cân đối, không có ngoại lệ lớn; dùng Logistic Regression có regularization.
4. Dữ liệu có 20.000 cột one-hot, ma trận sparse; không muốn làm tăng mạnh bộ nhớ.

### Bài 3 — Phát hiện data leakage

Một nhóm thực hiện:

~~~python
scaler = StandardScaler()
X_scaled = scaler.fit_transform(X)
X_train, X_test, y_train, y_test = train_test_split(
    X_scaled, y, test_size=0.2, random_state=42
)
~~~

1. Đoạn mã sai ở đâu?
2. Sửa bằng Pipeline.
3. Nếu dùng 5-fold cross-validation, đối tượng nào cần được truyền vào cross_val_score?

### Bài 4 — Giá trị mới vượt miền train

MinMaxScaler fit trên train với min=10, max=50, feature_range=(0,1).

1. Giá trị train 30 được biến đổi thành bao nhiêu?
2. Giá trị mới 70 được biến đổi thành bao nhiêu khi clip=False?
3. Nếu clip=True, giá trị 70 thành bao nhiêu?
4. Nêu một lợi ích và một rủi ro của clipping.

### Bài 5 — Mô hình nào cần scaling?

Với từng mô hình KNN, SVM RBF, Random Forest, PCA và Logistic Regression có regularization:

1. Đánh dấu mô hình thường nhạy với thang đo.
2. Giải thích vì sao Random Forest thường ít cần scaling hơn KNN.
3. Vì sao không nên chỉ dựa trên quy tắc chung mà bỏ qua validation?

### Bài 6 — Đọc kết quả thực nghiệm

Một nhóm đánh giá cùng mô hình KNN trên cùng folds:

| Scaler | CV AUC trung bình | Độ lệch chuẩn AUC |
| --- | ---: | ---: |
| Standard | 0,81 | 0,02 |
| Min-max | 0,79 | 0,03 |
| Robust | 0,83 | 0,04 |

1. Scaler nào có mean CV AUC cao nhất?
2. Có thể khẳng định RobustScaler chắc chắn tốt hơn StandardScaler không?
3. Nêu ít nhất hai kiểm tra cần làm trước khi chọn RobustScaler triển khai.

---

## 14. Đáp án tự đối chiếu

**Bài 1.** Dữ liệu [2,4,6,8,20].

- Mean = (2+4+6+8+20)/5 = **8**.
- Phương sai population = [(−6)²+(−4)²+(−2)²+0²+12²]/5 = 200/5 = 40; standard deviation = **√40 ≈ 6,325**.
- Min=2, max=20, range=18. Min-max kết quả: **[0; 0,111; 0,222; 0,333; 1]**.
- Median=6; theo phân vị tuyến tính Q₁=3, Q₃=14; IQR=11. Robust kết quả: **[−0,364; −0,182; 0; 0,182; 1,273]**.
- Giá trị 20 kéo mean/std và min/max; Robust dùng median/IQR nên các giá trị ở giữa ít bị nén hơn. Outlier vẫn hiện diện trong cả ba kết quả.

**Bài 2.**

1. **RobustScaler** là ứng viên nên thử vì một số giá trị cao nhưng hợp lệ có thể kéo mean/std và min/max; KNN nhạy khoảng cách. Có thể so thêm log transform nếu thu nhập lệch phải.
2. **MinMaxScaler(feature_range=(0,1))** phù hợp với yêu cầu đầu vào; nếu dữ liệu mới vượt miền train, cần giám sát hoặc quyết định rõ có clipping không.
3. **StandardScaler** là lựa chọn khởi đầu hợp lý vì phân phối tương đối cân đối và Logistic Regression có regularization nhạy scale.
4. Có thể **không scale** one-hot hoặc dùng biến đổi không center phù hợp nếu cần; không ép dense. Giữ sparsity và kiểm tra estimator.

**Bài 3.**

1. Scaler được fit trên toàn bộ X trước khi tách, nên mean/std của test đã tham gia vào tiền xử lý.
2. Đặt scaler trong Pipeline, sau đó split dữ liệu gốc và gọi **pipeline.fit(X_train, y_train)**.
3. Truyền **toàn bộ Pipeline** vào **cross_val_score(pipeline, X_train, y_train, cv=5, ...)**, để mỗi fold fit scaler riêng.

**Bài 4.**

1. (30−10)/40 = **0,5**.
2. (70−10)/40 = **1,5** khi clip=False.
3. Với clip=True, kết quả bị cắt thành **1,0**.
4. Lợi ích: giới hạn giá trị đầu vào vào khoảng đã chọn, có thể giảm tác động của giá trị vượt miền. Rủi ro: mất mức độ vượt ngưỡng, che dấu drift và làm nhiều giá trị mới trở thành giống nhau.

**Bài 5.**

1. **KNN, SVM RBF, PCA và Logistic Regression có regularization** thường nhạy với scale; Random Forest thường ít nhạy hơn.
2. KNN dùng khoảng cách nên cột lớn có thể chi phối; Random Forest chia theo ngưỡng trên từng đặc trưng, phép biến đổi đơn điệu thường giữ thứ tự và cấu trúc chia tương đương.
3. Dữ liệu, cách xử lý missing/outlier, tương tác thuật toán và mục tiêu metric có thể khác; chỉ validation mới cho thấy scaler nào có ích trong bài toán cụ thể.

**Bài 6.**

1. **RobustScaler** có mean CV AUC cao nhất: 0,83.
2. **Không thể khẳng định chắc chắn** chỉ từ mean; độ lệch chuẩn của Robust là 0,04, cao hơn Standard 0,02. Cần xem paired fold scores, độ bất định và khác biệt có ổn định không.
3. Kiểm tra outlier và IQR của các cột; xem hiệu quả theo từng fold/nhóm; đánh giá trên test độc lập sau khi chọn; kiểm tra thời gian và dữ liệu mới vượt miền; xác nhận không có leakage.

## 15. Ghi nhớ

- **StandardScaler:** trừ mean, chia standard deviation; hữu ích cho nhiều mô hình nhạy scale nhưng nhạy với outlier.
- **MinMaxScaler:** ánh xạ min/max train vào khoảng đích; dễ hiểu nhưng outlier có thể nén phần lớn dữ liệu và giá trị mới có thể vượt khoảng.
- **RobustScaler:** trừ median, chia IQR; giảm ảnh hưởng của outlier lên tham số scale nhưng không loại bỏ cực trị.
- Không scaler nào tự làm dữ liệu Gaussian, xử lý missing hoặc sửa dữ liệu sai.
- Fit mọi scaler trên **train**; đặt trong **Pipeline** để cross-validation không rò rỉ thống kê.
- Chọn scaler dựa trên thuật toán, cấu trúc dữ liệu, mục tiêu và validation; cây quyết định thường ít cần scaling hơn mô hình dựa trên khoảng cách.
- Theo dõi dữ liệu mới, giá trị ngoài miền train, cột hằng, sparse matrix và thay đổi phân phối khi triển khai.

Câu hỏi đúng không phải “scaler nào tốt nhất trong mọi trường hợp?”, mà là **“với dữ liệu, thuật toán và yêu cầu cụ thể này, phép biến đổi nào giúp mô hình hoạt động tốt hơn mà vẫn giữ quy trình đánh giá và triển khai đáng tin cậy?”**
