# Kiểm soát max depth, min samples và độ phức tạp cây

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích vì sao cây quyết định dễ học quá sát dữ liệu huấn luyện khi cây phát triển quá sâu hoặc tạo các lá quá nhỏ.
2. Phân biệt các tham số tiền cắt tỉa (pre-pruning) như **max_depth**, **min_samples_split**, **min_samples_leaf**, **max_leaf_nodes** và **min_impurity_decrease**.
3. Mô tả cắt tỉa hậu nghiệm (post-pruning) bằng cost-complexity pruning và tham số **ccp_alpha**.
4. Đo độ phức tạp cây bằng độ sâu, số lá, số nút và kích thước mô hình; liên hệ các đại lượng này với khả năng khái quát hóa và chi phí dự đoán.
5. Chọn siêu tham số theo cross-validation, hiểu trade-off bias–variance và tránh dùng tập test để chọn cây.
6. So sánh chất lượng, độ ổn định và khả năng diễn giải của cây ở nhiều mức độ phức tạp.
7. Áp dụng các nguyên tắc tương tự cho DecisionTreeClassifier và DecisionTreeRegressor.

Bài thuộc chương **Cây quyết định** của module **AI_MACHINE_LEARNING**. Cây quyết định học các quy tắc phân nhánh để chuyển đặc trưng đầu vào thành dự đoán. Cây quá nông có thể bỏ lỡ cấu trúc quan trọng; cây quá sâu có thể ghi nhớ nhiễu và các trường hợp riêng lẻ. Kiểm soát độ phức tạp giúp cân bằng khả năng khớp dữ liệu, khả năng khái quát hóa, độ ổn định và khả năng giải thích mô hình.

## 1. Vì sao cần kiểm soát độ phức tạp?

Một cây quyết định phân vùng không gian đặc trưng thành các vùng nhỏ. Mỗi nút trong kiểm tra một điều kiện, ví dụ:

~~~text
số_lần_truy_cập <= 4.5
~~~

Các nhánh tiếp tục chia dữ liệu cho đến khi thỏa điều kiện dừng. Nếu cho phép cây phát triển không giới hạn, nó có thể tạo các lá chỉ chứa một vài mẫu, thậm chí một mẫu.

Ví dụ dự đoán người học có hoàn thành khóa học hay không:

- Cây nông có thể chỉ dùng số ngày hoạt động và số bài đã hoàn thành. Mô hình dễ giải thích nhưng có thể bỏ qua tương tác hữu ích.
- Cây sâu có thể tạo quy tắc rất cụ thể theo tổ hợp thời gian truy cập, thiết bị, khóa học và số lần xem video. Cây có thể khớp gần hoàn hảo train nhưng thay đổi mạnh khi gặp người học mới.

Một mô hình tốt cần đạt hiệu năng trên dữ liệu chưa thấy, không chỉ tối ưu kết quả trên train.

### Underfitting và overfitting

| Trạng thái | Dấu hiệu trên train | Dấu hiệu trên validation | Diễn giải |
|---|---|---|---|
| Underfitting | Sai số cao | Sai số cao | Cây quá đơn giản hoặc đặc trưng chưa đủ |
| Cân bằng | Sai số thấp vừa phải | Sai số thấp và ổn định | Cây nắm được cấu trúc có thể khái quát |
| Overfitting | Sai số rất thấp | Sai số cao hơn rõ rệt | Cây học cả nhiễu và chi tiết riêng của train |

Với phân loại, có thể theo dõi accuracy, balanced accuracy, macro-F1, log loss hoặc ROC-AUC tùy mục tiêu. Với hồi quy, dùng MAE, RMSE hoặc metric nghiệp vụ phù hợp. Không nên chỉ nhìn accuracy hoặc sai số train.

## 2. Độ phức tạp của cây được đo như thế nào?

Một số đại lượng trực tiếp:

- **Depth:** số cạnh lớn nhất từ nút gốc đến một nút lá. Cây càng sâu có thể biểu diễn các quy tắc càng chi tiết.
- **Number of leaves:** số nút lá, tương ứng số vùng dự đoán cuối cùng.
- **Number of nodes:** tổng số nút trong cây, gồm nút quyết định và lá.
- **Số điều kiện phân nhánh:** phản ánh số quy tắc mà người đọc cần xem xét.
- **Kích thước mô hình:** phụ thuộc số nút, đặc trưng được dùng, ngưỡng chia và metadata.

Trong cây nhị phân đầy đủ, nếu có \(L\) lá thì tổng số nút là \(2L-1\). Cây thực tế có thể không cân bằng, nhưng quan hệ này vẫn đúng với cây nhị phân mà mọi nút trong đều có đúng hai con.

### Depth không nói hết độ phức tạp

Hai cây có cùng depth có thể có số lá khác nhau. Một cây có depth 8 nhưng chỉ có vài nhánh được mở rộng; cây khác có thể gần đầy đủ và chứa rất nhiều lá. Vì vậy, nên xem cả depth, leaves và nodes.

Độ phức tạp cũng không chỉ là số nút. Một cây nhỏ nhưng dùng feature rất nhạy với nhiễu hoặc có ngưỡng khó đo vẫn có thể không ổn định khi triển khai.

## 3. Tiền cắt tỉa (pre-pruning)

Pre-pruning giới hạn cây ngay trong lúc phát triển. Thuật toán không tạo các nhánh nếu chúng vi phạm điều kiện đặt trước.

Các tham số thường dùng:

| Tham số | Điều khiển | Tác động thường gặp |
|---|---|---|
| **max_depth** | Độ sâu tối đa | Giới hạn số bước điều kiện từ gốc đến lá |
| **min_samples_split** | Số mẫu tối thiểu để một nút được phép chia | Ngăn chia nút có quá ít mẫu |
| **min_samples_leaf** | Số mẫu tối thiểu ở mỗi lá | Ngăn lá quá nhỏ, thường giúp dự đoán ổn định hơn |
| **max_leaf_nodes** | Số lá tối đa | Giới hạn số vùng dự đoán cuối |
| **min_impurity_decrease** | Mức giảm impurity tối thiểu để chấp nhận một split | Loại split mang lại cải thiện quá nhỏ |
| **min_weight_fraction_leaf** | Tổng trọng số tối thiểu ở mỗi lá theo tỷ lệ trọng số toàn bộ | Hữu ích khi dùng sample weights |

Các tham số không thay thế hoàn toàn cho nhau. Chúng ràng buộc những khía cạnh khác nhau của cấu trúc cây.

## 4. max_depth — giới hạn chiều sâu

**max_depth** đặt số mức phân nhánh tối đa tính từ gốc. Trong scikit-learn, giá trị None cho phép cây phát triển cho đến khi các lá thuần hoặc không thể chia thêm theo các điều kiện khác.

~~~python
from sklearn.tree import DecisionTreeClassifier

shallow_tree = DecisionTreeClassifier(
    max_depth=3,
    random_state=42,
)
shallow_tree.fit(X_train, y_train)
~~~

### Khi nào nên tăng hoặc giảm depth?

- Giảm depth khi train rất tốt nhưng validation kém, cây có nhiều nhánh sâu khó giải thích hoặc kết quả thay đổi mạnh theo split.
- Tăng depth khi cả train và validation đều kém, và có lý do cho rằng quan hệ cần nhiều tương tác hơn.
- Không chọn depth chỉ bằng cách tối thiểu hóa lỗi train; lỗi train thường không tăng khi cây được phép phức tạp hơn.

### Ưu điểm và hạn chế

Ưu điểm:

- Dễ hiểu, dễ trình bày cho người dùng nghiệp vụ.
- Giới hạn trực tiếp chiều dài đường đi và số điều kiện liên tiếp.
- Giảm chi phí suy luận và thường giảm kích thước mô hình.

Hạn chế:

- Không kiểm soát trực tiếp số lá; cây không cân bằng vẫn có thể có nhiều lá.
- Một depth cố định có thể quá chặt với nhánh này nhưng quá lỏng với nhánh khác.
- Cùng depth có thể tạo độ phức tạp khác nhau trên các tập dữ liệu khác nhau.

## 5. min_samples_split — điều kiện tối thiểu để chia nút

**min_samples_split** quy định một nút phải có ít nhất bao nhiêu mẫu mới được phép xem xét chia.

Trong scikit-learn:

- Số nguyên: số mẫu tối thiểu tuyệt đối.
- Số thực trong khoảng (0, 1]: tỷ lệ tối thiểu của tổng số mẫu train; số lượng tương ứng được làm tròn lên.

Ví dụ:

~~~python
tree = DecisionTreeClassifier(
    min_samples_split=20,
    random_state=42,
)
~~~

Nếu một nút chỉ có 12 mẫu và min_samples_split=20, nút đó không được chia tiếp.

### min_samples_split khác min_samples_leaf

Một nút có thể đủ mẫu để chia nhưng phép chia tạo ra một nhánh chỉ có một mẫu. min_samples_split tự nó không ngăn mọi lá rất nhỏ. min_samples_leaf đặt điều kiện trực tiếp lên số mẫu ở mỗi lá và thường hữu ích hơn khi muốn tránh các dự đoán dựa trên rất ít quan sát.

Ví dụ, nút có 100 mẫu được phép chia theo min_samples_split=20. Nếu phép chia tạo hai nhánh có 99 và 1 mẫu, nó có thể vẫn hợp lệ khi min_samples_leaf=1; nhưng không hợp lệ nếu min_samples_leaf=5.

## 6. min_samples_leaf — kích thước tối thiểu của lá

**min_samples_leaf** đặt số mẫu tối thiểu phải nằm trong mỗi lá sau khi chia. Đây là tham số quan trọng để làm mượt dự đoán của cây.

~~~python
tree = DecisionTreeClassifier(
    min_samples_leaf=10,
    random_state=42,
)
tree.fit(X_train, y_train)
~~~

Nếu dùng giá trị 10, mỗi lá phải có ít nhất 10 mẫu train. Với phân loại, xác suất lớp trong lá được tính từ phân bố mẫu tại lá (có xét trọng số nếu dùng sample weights); lá có nhiều mẫu hơn thường cho tỷ lệ ít dao động hơn do một quan sát.

Với hồi quy, dự đoán ở lá thường là trung bình hoặc đại lượng thống kê theo criterion; yêu cầu số mẫu tối thiểu lớn hơn có thể làm dự đoán bớt nhạy với từng quan sát.

### Dùng số nguyên hay tỷ lệ?

Ví dụ:

- min_samples_leaf=5: mỗi lá cần ít nhất 5 mẫu dù tập train lớn hay nhỏ.
- min_samples_leaf=0.02: mỗi lá cần ít nhất khoảng 2% số mẫu train.

Giá trị tỷ lệ giúp ràng buộc tương đối nhất quán khi số mẫu thay đổi. Tuy nhiên, khi dữ liệu có nhóm hiếm hoặc lớp hiếm, tỷ lệ quá lớn có thể làm cây không thể tạo nhánh hữu ích cho nhóm đó.

### Tác động đến xác suất lá

Nếu một lá có 4 mẫu và cả 4 thuộc lớp dương, xác suất dương thực nghiệm là 1,0. Nhưng ước lượng này rất không chắc chắn. Nếu lá có 100 mẫu và 100 mẫu dương, bằng chứng mạnh hơn. Tăng min_samples_leaf có thể giảm các lá nhỏ có xác suất cực đoan chỉ do ít mẫu.

Điều đó không có nghĩa mọi lá lớn đều calibration tốt; xác suất vẫn cần được đánh giá trên dữ liệu độc lập.

## 7. max_leaf_nodes — giới hạn số lá

**max_leaf_nodes** đặt số lá tối đa. Scikit-learn phát triển cây theo chiến lược best-first, ưu tiên split có mức cải thiện impurity cao nhất trong số các lựa chọn đang có.

~~~python
tree = DecisionTreeClassifier(
    max_leaf_nodes=12,
    random_state=42,
)
tree.fit(X_train, y_train)
~~~

### Khi nào hữu ích?

- Cần giới hạn số quy tắc cuối cùng để giải thích.
- Muốn kiểm soát số vùng dự đoán.
- Cây có thể phát triển không cân bằng và depth không đủ phản ánh số lá.

### Khác max_depth ở đâu?

- max_depth giới hạn độ dài đường đi.
- max_leaf_nodes giới hạn số vùng cuối.

Có thể kết hợp hai tham số để kiểm soát cả chiều sâu và số lá. Nếu cả hai ràng buộc quá chặt, cây có thể underfit.

## 8. min_impurity_decrease — chỉ chia khi cải thiện đủ lớn

Một split được chấp nhận nếu mức giảm impurity có trọng số ít nhất bằng **min_impurity_decrease**.

Với nút \(t\), mức giảm impurity theo công thức của scikit-learn có dạng:

\[
\Delta I=
\frac{N_t}{N}
\left(
I_t-\frac{N_{t_L}}{N_t}I_{t_L}
-\frac{N_{t_R}}{N_t}I_{t_R}
\right),
\]

trong đó:

- \(N\): tổng trọng số mẫu ở gốc.
- \(N_t\): tổng trọng số mẫu tại nút hiện tại.
- \(N_{t_L},N_{t_R}\): trọng số ở hai nút con.
- \(I_t,I_{t_L},I_{t_R}\): impurity trước và sau split.

Chỉ split khi \(\Delta I\ge\text{min_impurity_decrease}\).

Tham số này có thể ngăn các nhánh đem lại cải thiện quá nhỏ. Do công thức có trọng số theo tỷ lệ mẫu ở nút, cùng một cải thiện impurity cục bộ ở nhánh nhỏ có thể đóng góp ít hơn so với ở nút lớn.

Không nên đặt giá trị quá cao nếu bài toán có những nhóm hiếm nhưng quan trọng; các split trên nhóm đó có thể bị loại dù có ý nghĩa nghiệp vụ.

## 9. Các tham số bổ trợ

### min_weight_fraction_leaf

Khi mỗi quan sát có sample weight khác nhau, số lượng mẫu thô có thể không phản ánh lượng thông tin thực tế. **min_weight_fraction_leaf** yêu cầu mỗi lá có tổng trọng số tối thiểu theo tỷ lệ của tổng trọng số train.

### max_features

**max_features** giới hạn số đặc trưng được xem xét khi tìm split. Nó thường được nhắc đến nhiều trong random forest, nhưng cũng có trong decision tree đơn.

- Giảm số feature được xét có thể giảm chi phí tìm split.
- Việc giới hạn feature làm tăng tính ngẫu nhiên và có thể giảm độ ổn định của cây đơn.
- Đây không phải tham số trực tiếp giới hạn số lá hay depth.

### criterion

Criterion chọn cách đo độ tốt của split:

- Phân loại: Gini, entropy hoặc log loss tùy phiên bản và estimator.
- Hồi quy: squared error, absolute error, Poisson hoặc tiêu chí hỗ trợ khác tùy phiên bản.

Criterion ảnh hưởng cấu trúc được chọn, nhưng không phải công cụ thay thế cho pruning. Cần tuning cùng các ràng buộc độ phức tạp nếu có lý do.

## 10. Hậu cắt tỉa (post-pruning)

Post-pruning cho phép cây ban đầu phát triển tương đối đầy đủ, sau đó cắt bỏ các nhánh không đủ đóng góp so với độ phức tạp chúng tạo ra.

Một phương pháp phổ biến là **Minimal Cost-Complexity Pruning**. Với cây \(T\):

\[
\boxed{R_\alpha(T)=R(T)+\alpha|T|,}
\]

trong đó:

- \(R(T)\) là tổng impurity có trọng số của các lá.
- \(|T|\) là số lá của cây.
- \(\alpha\ge0\) là tham số phạt độ phức tạp.

Khi \(\alpha\) tăng, cây bị phạt mạnh hơn vì có nhiều lá; thuật toán có xu hướng chọn cây nhỏ hơn. Trong scikit-learn, tham số tương ứng là **ccp_alpha**.

### Diễn giải ccp_alpha

- ccp_alpha=0: không áp dụng cost-complexity pruning.
- Alpha nhỏ: chỉ loại các nhánh có lợi ích rất nhỏ so với số lá chúng tạo ra.
- Alpha lớn: chấp nhận impurity ở lá tăng để giảm số lá.
- Alpha quá lớn: cây có thể bị cắt về một lá gốc hoặc rất ít lá.

Độ sâu và số lá của cây sau pruning thường giảm khi alpha tăng dọc theo pruning path; độ chính xác validation không nhất thiết giảm đều hoặc tăng đều.

## 11. Tạo pruning path và chọn ccp_alpha

Scikit-learn cung cấp phương thức cost_complexity_pruning_path(X, y) để lấy các giá trị alpha hiệu dụng và impurity tổng tương ứng.

~~~python
from sklearn.tree import DecisionTreeClassifier

base_tree = DecisionTreeClassifier(random_state=42)
path = base_tree.cost_complexity_pruning_path(X_train, y_train)

alphas = path.ccp_alphas
impurities = path.impurities

print("Number of candidate alphas:", len(alphas))
print("First alphas:", alphas[:10])
print("Last alpha:", alphas[-1])
~~~

Alpha cuối thường tương ứng cây chỉ còn nút gốc. Không nên mặc định chọn alpha cuối hoặc alpha nhỏ nhất; hãy đánh giá các cây ứng viên trên validation hoặc cross-validation.

### Quy trình holdout rõ ràng

1. Chia dữ liệu thành train, validation và test.
2. Fit cây ban đầu trên phần train.
3. Tạo pruning path chỉ từ train.
4. Fit các cây với các alpha ứng viên trên train.
5. Chọn alpha theo metric validation và độ phức tạp chấp nhận được.
6. Fit lại cây trên train + validation với alpha đã chọn.
7. Đánh giá một lần trên test cuối.

Validation dùng để chọn mô hình; test chỉ dùng để ước lượng hiệu năng sau lựa chọn.

## 12. Ví dụ Python: chọn ccp_alpha bằng validation

Ví dụ sử dụng bộ dữ liệu Breast Cancer có sẵn trong scikit-learn để minh họa. Đây là dữ liệu số, hai lớp; trong bài toán thực tế cần dùng cách chia phù hợp theo người dùng, thời gian hoặc nhóm.

~~~python
import numpy as np
import pandas as pd

from sklearn.datasets import load_breast_cancer
from sklearn.model_selection import train_test_split
from sklearn.tree import DecisionTreeClassifier
from sklearn.metrics import balanced_accuracy_score

data = load_breast_cancer(as_frame=True)
X = data.data
y = data.target

# Tách test cuối trước khi chọn siêu tham số.
X_train_full, X_test, y_train_full, y_test = train_test_split(
    X,
    y,
    test_size=0.20,
    random_state=42,
    stratify=y,
)

# Chia phần train thành fit và validation.
X_fit, X_valid, y_fit, y_valid = train_test_split(
    X_train_full,
    y_train_full,
    test_size=0.25,
    random_state=42,
    stratify=y_train_full,
)

# Tạo pruning path chỉ từ phần fit.
unpruned = DecisionTreeClassifier(random_state=42)
path = unpruned.cost_complexity_pruning_path(X_fit, y_fit)
candidate_alphas = np.unique(path.ccp_alphas)

rows = []
for alpha in candidate_alphas:
    candidate = DecisionTreeClassifier(
        random_state=42,
        ccp_alpha=float(alpha),
    )
    candidate.fit(X_fit, y_fit)
    prediction = candidate.predict(X_valid)

    rows.append({
        "alpha": float(alpha),
        "balanced_accuracy": balanced_accuracy_score(
            y_valid, prediction
        ),
        "depth": candidate.get_depth(),
        "leaves": candidate.get_n_leaves(),
        "nodes": candidate.tree_.node_count,
    })

results = pd.DataFrame(rows)
print(results.sort_values(
    ["balanced_accuracy", "leaves"],
    ascending=[False, True],
).head(10))

# Chọn metric tốt nhất; nếu hòa, ưu tiên cây ít lá hơn.
best_row = max(
    rows,
    key=lambda row: (
        row["balanced_accuracy"],
        -row["leaves"],
    ),
)
best_alpha = best_row["alpha"]

# Refit trên toàn bộ train (fit + validation).
final_tree = DecisionTreeClassifier(
    random_state=42,
    ccp_alpha=best_alpha,
)
final_tree.fit(X_train_full, y_train_full)

# Chỉ đánh giá test sau khi đã khóa alpha.
test_prediction = final_tree.predict(X_test)
test_score = balanced_accuracy_score(y_test, test_prediction)

print("Selected alpha:", best_alpha)
print("Final depth:", final_tree.get_depth())
print("Final leaves:", final_tree.get_n_leaves())
print("Final nodes:", final_tree.tree_.node_count)
print("Test balanced accuracy:", test_score)
~~~

### Giới hạn của ví dụ

- Tập dữ liệu có sẵn chỉ để minh họa API; không đại diện cho mọi bài toán.
- Việc chọn alpha bằng một validation split có thể nhạy với cách chia. Dữ liệu nhỏ nên dùng cross-validation hoặc repeated CV.
- Pruning path được tạo trên X_fit; khi refit trên train đầy đủ, đường path có thể khác. Alpha đã chọn vẫn là một giá trị regularization hợp lệ để thử, nhưng cần đánh giá bằng quy trình phù hợp.
- Ví dụ chỉ tune ccp_alpha; chưa tune max_depth, min_samples_leaf hoặc các tham số khác.

## 13. Tuning nhiều tham số bằng cross-validation

Để chọn pre-pruning, có thể dùng GridSearchCV hoặc RandomizedSearchCV. Các tham số cần được chọn trong CV trên train:

~~~python
from sklearn.model_selection import GridSearchCV, StratifiedKFold
from sklearn.tree import DecisionTreeClassifier

parameter_grid = {
    "max_depth": [2, 3, 4, 6, 8, None],
    "min_samples_split": [2, 10, 20, 40],
    "min_samples_leaf": [1, 2, 5, 10, 20],
    "max_leaf_nodes": [None, 8, 16, 32],
    "ccp_alpha": [0.0, 0.0001, 0.001, 0.01],
}

cv = StratifiedKFold(
    n_splits=5,
    shuffle=True,
    random_state=42,
)

search = GridSearchCV(
    estimator=DecisionTreeClassifier(random_state=42),
    param_grid=parameter_grid,
    scoring="balanced_accuracy",
    cv=cv,
    n_jobs=-1,
    refit=True,
)

search.fit(X_train_full, y_train_full)

print("Best params:", search.best_params_)
print("Best CV score:", search.best_score_)
best_tree = search.best_estimator_
~~~

Grid ở trên có \(6\times4\times5\times4\times4=1.920\) cấu hình, mỗi cấu hình chạy 5 fold, tức 9.600 lần fit trước refit. Đây có thể là chi phí lớn với dữ liệu nhiều. Hãy thu hẹp search space, dùng RandomizedSearchCV hoặc chọn một số tham số theo hiểu biết dữ liệu.

Ví dụ trên không dùng test để chọn siêu tham số. Sau khi chọn xong, đánh giá best_tree trên test đã tách riêng:

~~~python
from sklearn.metrics import balanced_accuracy_score

test_prediction = best_tree.predict(X_test)
print(
    "Test balanced accuracy:",
    balanced_accuracy_score(y_test, test_prediction),
)
~~~

Nếu cần ước lượng hiệu năng của toàn bộ quy trình chọn mô hình ít thiên lệch hơn, dùng nested cross-validation: vòng trong chọn siêu tham số, vòng ngoài đánh giá quy trình lựa chọn. Trong sản phẩm, có thể giữ một test cuối độc lập sau khi hoàn tất thiết kế.

## 14. Kết hợp pre-pruning và post-pruning

Hai cách kiểm soát có thể kết hợp:

- Pre-pruning đặt giới hạn trong quá trình phát triển để tránh tạo cây quá lớn.
- Post-pruning bắt đầu từ cây đã fit rồi loại các nhánh không đáng giữ.

Ví dụ:

~~~python
tree = DecisionTreeClassifier(
    max_depth=12,
    min_samples_leaf=5,
    min_samples_split=12,
    ccp_alpha=0.001,
    random_state=42,
)
tree.fit(X_train, y_train)
~~~

Không nên đặt tất cả tham số ở mức quá chặt ngay từ đầu. Nếu cây bị giới hạn bởi max_depth=3, việc tăng ccp_alpha có thể không đem lại nhiều khác biệt vì cây đã nhỏ. Khi tuning, cần kiểm tra tham số nào thực sự đang ràng buộc cấu trúc.

Một cách làm thực tế là:

1. Dùng pre-pruning vừa phải để giới hạn cây cực lớn.
2. Xem pruning path hoặc tune alpha trong CV.
3. Đo depth, leaves, validation score và độ ổn định.
4. Chọn cây đơn giản nhất có hiệu năng nằm trong phạm vi chấp nhận được.

## 15. Bias–variance trade-off

Khi cây phức tạp hơn:

- Bias thường giảm vì mô hình có thể biểu diễn nhiều quy tắc hơn.
- Variance thường tăng vì cấu trúc cây nhạy hơn với mẫu huấn luyện.
- Train score thường cải thiện hoặc không giảm.
- Validation/test score có thể tăng rồi giảm khi độ phức tạp vượt mức phù hợp.

~~~text
Sai số
^
|  Bias^2
|  \ 
|   \             Variance
|    \          /
|     \        /
|      \______/ 
|          \       Tổng sai số kỳ vọng
|           \____/ \____
|____________________________> Độ phức tạp cây
       thấp       cao
~~~

Sơ đồ chỉ minh họa xu hướng thường gặp, không phải định luật cho mọi tập dữ liệu. Nhiễu không thể giảm chỉ bằng cách tăng depth; cây sâu hơn có thể học cả nhiễu.

### Không chọn cây chỉ vì train score cao

Nếu cây có accuracy train 99% nhưng validation 82%, trong khi cây nhỏ có train 91% và validation 88%, cây nhỏ thường là lựa chọn khái quát hóa tốt hơn. Quyết định cuối còn phụ thuộc metric, chi phí lỗi, độ ổn định và khả năng giải thích.

## 16. Kiểm tra độ ổn định của cây

Cây quyết định đơn có thể thay đổi cấu trúc đáng kể khi dữ liệu thay đổi nhẹ. Hai cây có metric tương tự nhưng chọn feature và threshold khác nhau.

Nên kiểm tra:

- Metric trên nhiều fold hoặc nhiều seed.
- Độ sâu và số lá qua từng fold.
- Tần suất một feature được chọn ở các split gần gốc.
- Ngưỡng chia có thay đổi nhiều không.
- Dự đoán của mô hình có ổn định với các mẫu gần ranh giới không.

### Độ ổn định cấu trúc và hiệu năng

Không nhất thiết mọi fold phải tạo cùng một cây để mô hình hữu ích. Nhưng nếu mục tiêu là diễn giải quy tắc nghiệp vụ, sự thay đổi lớn ở các split quan trọng là dấu hiệu cần thận trọng. Có thể cần dữ liệu nhiều hơn, feature ổn định hơn hoặc mô hình ensemble phù hợp.

## 17. Cây phân loại và cây hồi quy

Các tham số kiểm soát độ phức tạp tương tự nhau trong DecisionTreeClassifier và DecisionTreeRegressor, nhưng criterion và metric đánh giá khác nhau.

| Nội dung | DecisionTreeClassifier | DecisionTreeRegressor |
|---|---|---|
| Mục tiêu lá | Phân bố lớp / lớp dự đoán | Giá trị số dự đoán |
| Criterion thường gặp | Gini, entropy, log loss (tùy phiên bản) | Squared error, absolute error, Poisson (tùy phiên bản) |
| Metric validation | Macro-F1, balanced accuracy, log loss, AUC | MAE, RMSE, \(R^2\) |
| Tác động min_samples_leaf | Làm xác suất lớp ở lá bớt dao động | Làm dự đoán lá bớt nhạy với mẫu ít |
| Pruning | Giảm các vùng phân loại quá nhỏ | Giảm vùng hồi quy quá chi tiết |

Với hồi quy, cây quá sâu có thể tạo lá dự đoán gần đúng từng điểm train, dẫn đến sai số train rất thấp nhưng dự đoán không ổn định. min_samples_leaf và ccp_alpha có thể giúp làm mượt mô hình.

## 18. Các lưu ý khi dữ liệu mất cân bằng hoặc có trọng số

### Phân lớp hiếm

Nếu lớp dương hiếm, một split có thể tạo lá chỉ chứa một vài mẫu dương. Cây có thể dự đoán xác suất 1,0 cho lá đó nhưng bằng chứng rất ít.

Có thể xem xét:

- Tăng min_samples_leaf nhưng không đặt quá lớn khiến lớp hiếm biến mất.
- Dùng class_weight hoặc sample_weight nếu chi phí lớp khác nhau.
- Đánh giá macro-F1, recall lớp dương, PR-AUC và calibration thay vì accuracy đơn thuần.
- Xem confusion matrix và hiệu năng theo cohort.

min_samples_leaf đếm số mẫu theo quy tắc của estimator; nếu muốn ràng buộc tổng trọng số mẫu ở lá, xem min_weight_fraction_leaf. Class weighting thay đổi impurity có trọng số nhưng không làm số quan sát thực tế tăng lên.

### Dữ liệu có trọng số

Sample weights có thể làm một số quan sát đóng góp nhiều hơn vào impurity và lựa chọn split. Khi dùng trọng số, cần ghi rõ nguồn gốc và mục tiêu của trọng số. Không dùng trọng số chỉ để ép cây khớp nhóm mong muốn mà không đánh giá tác động.

## 19. Lỗi thường gặp

| Lỗi | Vì sao không tốt | Cách khắc phục |
|---|---|---|
| Chỉ nhìn accuracy train | Không đo khả năng khái quát hóa | Dùng validation/CV và test cuối |
| Chỉ chỉnh max_depth | Có thể vẫn tạo lá rất nhỏ hoặc quá nhiều lá | Xem min_samples_leaf, max_leaf_nodes và pruning |
| Chỉ chỉnh min_samples_split | Không trực tiếp bảo đảm mỗi lá đủ lớn | Kết hợp min_samples_leaf |
| Chọn ccp_alpha trên test | Làm test mất vai trò đánh giá độc lập | Chọn trên validation/CV |
| Dùng quá nhiều cấu hình grid | Tốn thời gian và dễ overfit validation | Thu hẹp search, dùng randomized search |
| Không kiểm tra số lá và depth | Khó biết mô hình thực sự phức tạp đến đâu | Báo depth, leaves, nodes và metric |
| Đặt min_samples_leaf quá cao | Có thể underfit hoặc xóa nhóm hiếm | Tuning theo phân phối và metric theo lớp |
| Bỏ qua random_state | Khó tái lập một số lựa chọn khi có tie/ngẫu nhiên | Ghi seed và phiên bản thư viện |
| Dùng scaler như bắt buộc cho cây | Tree split không dựa trên khoảng cách nên thường không cần scale | Chỉ scale khi bước tiền xử lý khác cần |
| Xem cây nhỏ là luôn tốt hơn | Cây quá nhỏ có thể bỏ lỡ quan hệ thật | Chọn trade-off trên validation và mục tiêu |

## 20. Bài tập tự kiểm tra

Hãy tự giải trước khi xem gợi ý.

### Bài 1 — Phân biệt tham số

Một nút có 100 mẫu. Một split tạo hai nhánh có 96 và 4 mẫu.

1. Split có thể được phép khi min_samples_split=20 không?
2. Split có hợp lệ khi min_samples_leaf=5 không?
3. Vì sao hai tham số kiểm soát hai điều kiện khác nhau?

### Bài 2 — Tính số nút

Một cây nhị phân đầy đủ có 15 lá. Có bao nhiêu nút tất cả? Công thức áp dụng khi nào?

### Bài 3 — Ước lượng chi phí grid

Grid có 4 giá trị max_depth, 3 giá trị min_samples_leaf, 2 giá trị ccp_alpha, chạy 5 fold.

1. Có bao nhiêu cấu hình?
2. Có bao nhiêu lần fit trong CV, chưa tính refit?
3. Nêu hai cách giảm chi phí mà vẫn giữ quy trình đánh giá hợp lý.

### Bài 4 — Chọn tham số

Train score gần 100%, validation score thấp và cây có 80 lá. Bạn sẽ kiểm tra những tham số nào trước? Giải thích lý do.

### Bài 5 — Chọn alpha

Pruning path có 20 alpha. Alpha tăng dần thì cây giảm từ 60 lá về 1 lá. Validation score cao nhất tại alpha thứ 7, nhưng alpha thứ 6 có score thấp hơn chỉ 0,002 và cây nhỏ hơn nhiều. Bạn sẽ cân nhắc điều gì trước khi chọn?

### Bài 6 — Thiết kế đánh giá

Dữ liệu người học có nhiều bản ghi của cùng một người qua thời gian. Vì sao random split theo từng dòng có thể làm metric lạc quan? Nên chọn cách chia nào nếu mục tiêu là dự đoán cho người học mới hoặc dự đoán tương lai?

### Gợi ý tự đối chiếu

1. Với min_samples_split=20, nút 100 mẫu đủ điều kiện được xem xét chia. Nhưng split 96/4 không hợp lệ nếu min_samples_leaf=5, vì một lá chỉ có 4 mẫu. min_samples_split kiểm soát mẫu tại nút cha; min_samples_leaf kiểm soát từng nút con cuối.
2. Cây nhị phân đầy đủ có \(2L-1=2(15)-1=29\) nút. Công thức áp dụng khi mọi nút trong đều có đúng hai con.
3. Có \(4\times3\times2=24\) cấu hình; 24×5 = 120 lần fit CV, chưa tính refit. Có thể thu hẹp vùng tham số dựa trên thử nghiệm sơ bộ, dùng RandomizedSearchCV hoặc giảm số fold nếu thiết kế dữ liệu cho phép.
4. Xem max_depth, min_samples_leaf, min_samples_split, max_leaf_nodes và ccp_alpha. Cây nhiều lá và train gần hoàn hảo gợi ý overfit; tăng kích thước lá, giới hạn depth/leaves hoặc pruning rồi so validation.
5. Chênh lệch 0,002 có thể nhỏ hơn biến động do split. So sánh độ ổn định qua nhiều fold, khoảng bất định, độ phức tạp và chi phí giải thích. Nếu hiệu năng thực tế tương đương, cây nhỏ hơn có thể đáng chọn.
6. Các bản ghi cùng người có thông tin gần nhau, nếu xuất hiện ở train và test thì mô hình có thể tận dụng dấu hiệu cá thể. Dùng Group split theo người học nếu mục tiêu là người mới; dùng time-based split nếu mục tiêu là dự đoán tương lai.

## 21. Checklist trước khi chốt độ phức tạp cây

| Hạng mục | Câu hỏi kiểm tra |
|---|---|
| Mục tiêu | Metric chính và chi phí lỗi đã được xác định chưa? |
| Baseline | Có cây mặc định hoặc mô hình đơn giản làm mốc không? |
| Depth | Độ sâu có phù hợp khả năng giải thích và lượng dữ liệu không? |
| Split | min_samples_split có ngăn chia nút quá nhỏ không? |
| Leaf | min_samples_leaf có tránh xác suất/dự đoán dựa trên quá ít mẫu không? |
| Leaf count | max_leaf_nodes có cần giới hạn số quy tắc không? |
| Impurity | min_impurity_decrease có loại split cải thiện không đáng kể không? |
| Pruning | Đã xem pruning path và chọn ccp_alpha trên validation/CV chưa? |
| Bias–variance | Train và validation có khoảng cách quá lớn không? |
| Ổn định | Cấu trúc và metric có ổn định qua fold/seed không? |
| Nhóm hiếm | Lớp hiếm/cohort quan trọng có còn được đại diện không? |
| Leakage | Tiền xử lý và tuning chỉ fit/chọn trên train/fold chưa? |
| Test | Test cuối có được giữ độc lập đến khi khóa mô hình không? |
| Tái lập | Có lưu tham số, seed, phiên bản và số nút/lá/depth không? |

**Ghi nhớ:** max_depth giới hạn chiều sâu, min_samples_split giới hạn khả năng chia nút cha, min_samples_leaf bảo đảm mỗi lá có đủ mẫu, còn max_leaf_nodes giới hạn số vùng dự đoán. ccp_alpha cắt tỉa hậu nghiệm bằng cách cân bằng impurity và số lá. Không có một bộ tham số tốt cho mọi dữ liệu: hãy chọn bằng validation hoặc cross-validation, xem cả metric lẫn độ phức tạp, giữ test độc lập và ưu tiên cây đơn giản khi hiệu năng tương đương.
