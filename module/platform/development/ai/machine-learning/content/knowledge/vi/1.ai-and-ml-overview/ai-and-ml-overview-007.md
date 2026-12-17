# Lựa chọn mô hình học máy cổ điển trước khi tăng độ phức tạp

Trong một dự án AI/ML, mô hình phức tạp nhất không mặc nhiên là mô hình phù hợp nhất. Một mô hình tuyến tính được xây dựng trên dữ liệu đúng, đánh giá đúng cách và triển khai ổn định có thể tạo ra giá trị lớn hơn một mô hình rất mạnh nhưng học nhầm tín hiệu, khó giải thích hoặc quá tốn chi phí vận hành.

Bài học này tập trung vào một quyết định cốt lõi của học máy: **biến bài toán thực tế thành nhiệm vụ có thể đo lường, thiết lập mốc so sánh, chọn họ mô hình cổ điển phù hợp, rồi chỉ tăng độ phức tạp khi có bằng chứng**. Đây là bước nối giữa việc chuẩn bị dữ liệu, xây dựng đặc trưng, huấn luyện, phân tích sai số và kiểm tra khả năng khái quát hóa.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt yêu cầu nghiệp vụ với bài toán phân loại, hồi quy, phân cụm hoặc phát hiện bất thường; nhận ra trường hợp chưa cần học máy.
- Chọn mốc so sánh (*baseline*) và thước đo đánh giá phù hợp với chi phí sai lầm của bài toán.
- Giải thích khi nào nên thử hồi quy tuyến tính, hồi quy logistic, Naive Bayes, k-nearest neighbors, cây quyết định, random forest, gradient boosting hoặc mô hình không giám sát.
- So sánh mô hình trên cùng một quy trình dữ liệu và đánh giá để hạn chế rò rỉ dữ liệu (*data leakage*).
- Dựa trên phân tích sai số, độ ổn định và ràng buộc triển khai để quyết định có cần mô hình phức tạp hơn hay không.

## 1. Bắt đầu từ quyết định cần hỗ trợ

Trước khi hỏi "dùng thuật toán nào?", cần trả lời "mô hình sẽ giúp ai ra quyết định gì, vào thời điểm nào?".

Ví dụ: một dịch vụ đăng ký muốn nhân viên chăm sóc khách hàng liên hệ sớm với người có nguy cơ ngừng sử dụng. Cách phát biểu "dùng AI dự đoán khách hàng" quá mơ hồ. Một đặc tả có thể kiểm chứng sẽ rõ hơn:

> Vào ngày đầu mỗi tháng, dự đoán khách hàng nào có thể hủy đăng ký trong **30 ngày tiếp theo**, dựa trên dữ liệu đã có đến hết ngày trước đó. Đội chăm sóc chỉ có thể liên hệ **100 người mỗi tuần**, nên cần xếp hạng rủi ro và đánh giá số khách sắp rời bỏ được phát hiện trong nhóm ưu tiên liên hệ.

Từ đặc tả này ta xác định được đầu vào, nhãn, thời điểm dự đoán, phạm vi can thiệp và thước đo thành công. Đặc biệt, những thông tin chỉ xuất hiện **sau** khi khách đã hủy không được dùng làm đặc trưng lúc dự đoán.

| Câu hỏi nghiệp vụ | Cách chuyển thành bài toán kỹ thuật |
| --- | --- |
| Khách có hủy đăng ký trong 30 ngày tới không? | **Phân loại nhị phân**: nhãn `1` nếu hủy, `0` nếu không. Có thể dùng xác suất dự đoán để xếp hạng. |
| Doanh số tuần tới là bao nhiêu? | **Hồi quy**: dự đoán một đại lượng liên tục, chẳng hạn doanh số tính bằng đồng. |
| Có thể chia người dùng thành những nhóm hành vi nào? | **Phân cụm**: khám phá nhóm khi chưa có nhãn đúng/sai cho từng người dùng. |
| Giao dịch nào có dấu hiệu khác thường? | **Phát hiện bất thường**: xếp hạng các trường hợp hiếm hoặc lệch mẫu, sau đó cần bước xác minh. |
| Có thể tra cứu chính xác một quy định đã được định nghĩa không? | Ưu tiên **tra cứu hoặc quy tắc xác định** nếu đã đáp ứng được yêu cầu; chưa có lý do dùng học máy. |

Học máy cần dữ liệu có liên quan đến mục tiêu và một cách đánh giá phù hợp. Nếu chưa định nghĩa được nhãn đáng tin cậy, thời điểm có sẵn dữ liệu hoặc hành động sau dự đoán, việc chuyển sang thuật toán mạnh hơn không giải quyết được vấn đề gốc.

## 2. Lập mốc so sánh trước khi thử mô hình mạnh

*Baseline* trả lời câu hỏi: **một giải pháp đơn giản đạt kết quả ra sao?** Không có mốc so sánh, điểm số của mô hình nâng cao khó có ý nghĩa.

Các mốc thường hữu ích:

- **Quy tắc hiện có**: quy trình đang được nhân viên hoặc hệ thống sử dụng. Đây thường là chuẩn có ý nghĩa nghiệp vụ nhất.
- **Phân loại**: luôn dự đoán lớp phổ biến nhất, hoặc dùng xác suất theo tỷ lệ các lớp (`DummyClassifier`).
- **Hồi quy**: dự đoán trung bình, trung vị, hoặc giá trị gần nhất theo thời gian khi bài toán cho phép.
- **Dự báo theo thời gian**: lấy giá trị kỳ trước hoặc cùng kỳ gần nhất để so sánh với mô hình học máy.
- **Xếp hạng**: chọn ngẫu nhiên hoặc ưu tiên theo một quy tắc dễ kiểm tra và đo số trường hợp đúng trong nhóm được chọn.

Ví dụ, nếu chỉ có 15% khách thực sự rời dịch vụ, chiến lược luôn trả lời "không rời" đạt **85% accuracy** nhưng không tìm được một khách nào cần hỗ trợ. Vì vậy, accuracy cao chưa chứng minh mô hình hữu ích.

### Chọn thước đo theo chi phí sai lầm

| Nhiệm vụ | Thước đo nên xem xét | Điều cần lưu ý |
| --- | --- | --- |
| Phân loại cân bằng | Accuracy, precision, recall, F1; ma trận nhầm lẫn | Luôn xem các loại dự đoán sai, thay vì chỉ một điểm tổng. |
| Phân loại ít mẫu dương | Precision, recall, F1, **average precision / PR-AUC** | Độ chính xác tổng thể có thể che khuất việc bỏ sót lớp hiếm. |
| Chọn một số ít trường hợp để xử lý | Precision@K, Recall@K hoặc số ca đúng trong **top K** | `K` cần khớp năng lực xử lý thực tế. |
| Hồi quy | MAE, RMSE, đôi khi R² | MAE cho sai số tuyệt đối trung bình; RMSE nhạy hơn với sai số lớn. Cần giữ cùng đơn vị mục tiêu để diễn giải. |
| Xác suất dùng để quyết định | Log loss, Brier score, biểu đồ hiệu chuẩn (*calibration*) | Dự đoán "80%" cần tương ứng với tần suất xảy ra phù hợp trên dữ liệu tương tự. |
| Phân cụm | Silhouette cùng tính ổn định và khả năng diễn giải cụm | Điểm số hình học tốt không bảo đảm các cụm có giá trị nghiệp vụ. |

Với ví dụ liên hệ khách hàng, giả sử có **1.000 khách**, trong đó **150 khách** sẽ rời dịch vụ. Một mô hình chọn ra **100 khách** để liên hệ và trong nhóm này có **60 người** thực sự rời bỏ. Khi đó:

- `Precision@100 = 60 / 100 = 60%`: trong số người được liên hệ, 60% thuộc nhóm có nguy cơ thực tế.
- `Recall@100 = 60 / 150 = 40%`: mô hình tìm ra 40% tổng số người sẽ rời dịch vụ.
- Nếu chọn ngẫu nhiên 100 khách, số ca đúng **kỳ vọng** là `100 × 150 / 1.000 = 15`; đây là kỳ vọng theo tỷ lệ lớp, không phải kết quả của một lần chọn cụ thể.

Những con số này là **ví dụ giả định**. Chúng cho thấy vì sao một thước đo theo năng lực can thiệp đôi khi quan trọng hơn accuracy hoặc việc chỉ lấy xác suất lớn hơn `0.5`.

## 3. Những họ mô hình nên thử và điều kiện phù hợp

Không tồn tại một mô hình tốt nhất cho mọi tập dữ liệu. Bảng dưới đây là điểm xuất phát, không phải bảng xếp hạng chất lượng cố định.

| Mô hình / họ mô hình | Khi nào đáng thử sớm | Giới hạn cần kiểm tra |
| --- | --- | --- |
| **Linear Regression, Ridge, Lasso** | Hồi quy với quan hệ gần tuyến tính; cần hệ số dễ diễn giải và chi phí dự đoán thấp. | Không tự học được quan hệ phi tuyến phức tạp; bị ảnh hưởng bởi đặc trưng, ngoại lệ và giả định dữ liệu. Ridge/Lasso giúp điều chuẩn. |
| **Logistic Regression** | Phân loại có nhãn, đặc biệt với đặc trưng dạng bảng hoặc thưa; cần mốc mạnh, dễ vận hành. | Ranh giới tuyến tính theo không gian đặc trưng; muốn mô tả tương tác hoặc phi tuyến thường phải thiết kế thêm đặc trưng. |
| **Naive Bayes** | Văn bản dạng bag-of-words, dữ liệu nhiều chiều và cần mô hình nhanh. | Giả định độc lập có điều kiện giữa các đặc trưng thường chỉ là xấp xỉ; xác suất đầu ra có thể cần hiệu chuẩn. |
| **k-Nearest Neighbors (k-NN)** | Dữ liệu quy mô vừa, khoảng cách giữa quan sát có ý nghĩa; mốc phi tuyến đơn giản. | Nhạy với chuẩn hóa và đặc trưng không liên quan; dự đoán tốn kém khi tập huấn luyện lớn; chịu ảnh hưởng của nhiều chiều. |
| **Decision Tree** | Muốn quy tắc phân nhánh dễ minh họa; dữ liệu bảng có quan hệ phi tuyến. | Cây sâu dễ khớp nhiễu, thay đổi mạnh khi dữ liệu huấn luyện đổi; cần giới hạn độ sâu, số mẫu ở lá. |
| **Random Forest** | Dữ liệu bảng, có tương tác và phi tuyến; cần mô hình tổng hợp cây tương đối vững. | Tốn thêm bộ nhớ và thời gian; khó giải thích toàn cục hơn một cây đơn. |
| **Gradient Boosting Trees** | Dữ liệu bảng có cấu trúc, mốc đơn giản đã ổn nhưng còn bỏ sót quan hệ phi tuyến. | Có thêm siêu tham số và chi phí tinh chỉnh; cần theo dõi overfitting, dữ liệu thiếu, cách mã hóa đặc trưng tùy thư viện. |
| **Support Vector Machine (SVM)** | Tập nhỏ hoặc vừa, đặc trưng được chuẩn hóa; kernel hữu ích khi ranh giới không tuyến tính. | SVM kernel có thể huấn luyện chậm trên tập lớn; cách chọn kernel và siêu tham số ảnh hưởng mạnh. |
| **K-Means** | Cần chia cụm khi chưa có nhãn; các cụm tương đối gọn theo khoảng cách. | Phải chọn số cụm; nhạy với thang đo và điểm bất thường; không phù hợp mọi dạng hình học cụm. |
| **Isolation Forest** | Muốn tìm ứng viên bất thường để kiểm tra trong dữ liệu chưa có nhiều nhãn. | Điểm bất thường không tương đương bằng chứng gian lận hoặc lỗi; cần thẩm định bằng tình huống thực tế. |

Một số quy tắc khởi đầu:

1. **Dữ liệu bảng có nhãn:** thử mô hình tuyến tính/logistic và một cây có giới hạn; sau đó so với random forest hoặc gradient boosting nếu còn sai số có hệ thống.
2. **Văn bản được biểu diễn bằng từ/tần suất:** thử TF-IDF kết hợp logistic regression hoặc Naive Bayes trước khi chọn biểu diễn hay mô hình phức tạp hơn. Bộ biến đổi TF-IDF phải được học trên dữ liệu huấn luyện của từng lần chia.
3. **Dữ liệu ít mẫu, nhiều đặc trưng:** ưu tiên điều chuẩn, giảm đặc trưng, kiểm tra độ dao động giữa các lần chia; độ phức tạp cao dễ học nhiễu.
4. **Không có nhãn:** chỉ dùng phân cụm/phát hiện bất thường khi đầu ra dạng đó thực sự giúp quyết định. Không đánh giá các bài toán này bằng accuracy khi không có nhãn đáng tin cậy.

Độ phức tạp không chỉ là số tham số: số lượng đặc trưng, yêu cầu tiền xử lý, thời gian huấn luyện, độ trễ dự đoán, mức khó giám sát và khả năng giải thích cũng làm tăng chi phí của một giải pháp.

## 4. So sánh công bằng và tránh rò rỉ dữ liệu

Hai mô hình chỉ có thể được so sánh có ý nghĩa khi cùng nhìn vào **một nhiệm vụ, cùng tập quan sát và cùng cách đo**.

### 4.1. Chia dữ liệu theo cách ứng dụng thực sự hoạt động

Với phân loại độc lập, có thể giữ riêng một tập **test** và dùng phần còn lại cho huấn luyện và cross-validation. Với dữ liệu theo thời gian, hãy huấn luyện trên quá khứ rồi đánh giá ở giai đoạn tương lai. Nếu nhiều dòng thuộc cùng khách hàng/bệnh nhân/thiết bị, cân nhắc chia theo **nhóm** để các lần ghi của cùng thực thể không rơi vào cả tập huấn luyện và tập đánh giá khi mục tiêu là khái quát sang thực thể mới.

Sơ đồ quy trình đơn giản:

```text
Dữ liệu có thể sử dụng tại thời điểm dự đoán
                 |
        Tách tập test độc lập
                 |
           Tập phát triển
                 |
    Cross-validation trên tập phát triển
       |         |         |
   Baseline    Mô hình A  Mô hình B
       \         |        /
       So sánh cùng thước đo
                 |
      Chọn mô hình / tinh chỉnh
                 |
       Đánh giá test một lần
                 |
      Kiểm tra vận hành thực tế
```

Tập **test** là bằng chứng cuối cho khả năng khái quát hóa trên dữ liệu chưa dùng để lựa chọn. Nếu cứ thử nhiều mô hình, ngưỡng hoặc đặc trưng dựa trên kết quả test, test đã trở thành một phần của quá trình tối ưu và sẽ cho ước lượng lạc quan.

### 4.2. Học tiền xử lý trong từng lượt huấn luyện

Các thao tác như điền giá trị thiếu, chuẩn hóa, chọn đặc trưng, tính TF-IDF và giảm chiều có thể học thống kê từ dữ liệu. Chúng cần được `fit` **chỉ trên tập huấn luyện của từng fold**, sau đó `transform` tập xác thực bằng tham số đã học. Trong scikit-learn, `Pipeline` và `ColumnTransformer` giúp giữ trình tự này đúng khi cross-validation.

Ví dụ về rò rỉ dữ liệu:

- Tính giá trị trung bình trên toàn bộ dữ liệu rồi mới chia train/test.
- Dùng "lý do hủy dịch vụ" được ghi sau khi hủy để dự đoán nguy cơ hủy trước đó.
- Tạo biến tổng hợp có sử dụng dữ liệu từ tháng cần dự đoán.
- Chọn đặc trưng theo tương quan với nhãn trên toàn bộ dữ liệu trước khi chạy cross-validation.

Đặc biệt trong dữ liệu có thời gian, phải hỏi: **đặc trưng này đã thực sự tồn tại vào lúc mô hình ra dự đoán chưa?**

### 4.3. Đọc cả độ dao động của kết quả

Khi chạy cross-validation, xem **trung bình và độ phân tán** giữa các fold, không chỉ điểm cao nhất. Hai mô hình có chênh lệch rất nhỏ trên một mẫu hạn chế có thể không khác nhau đáng tin cậy. Nếu mô hình phức tạp chỉ cải thiện rất ít nhưng chậm hơn hoặc khó bảo trì hơn nhiều, giải pháp đơn giản có thể phù hợp hơn.

## 5. Ví dụ thực hành: so sánh mô hình trên dữ liệu giả lập

Giả sử ta thử dự đoán khách hàng có rời dịch vụ hay không bằng **12 đặc trưng số** đã có trước thời điểm dự đoán. Để đoạn mã tự chạy được và tránh phụ thuộc dữ liệu doanh nghiệp, ta **tạo dữ liệu giả lập** với tỷ lệ lớp dương khoảng 15%. Kết quả của mã chỉ minh họa quy trình, **không phải bằng chứng về hiệu năng trên dữ liệu khách hàng thật**.

Ta lần lượt so sánh:

- `DummyClassifier`: baseline theo tỷ lệ lớp.
- `LogisticRegression`: mô hình tương đối đơn giản, có chuẩn hóa bên trong pipeline.
- `DecisionTreeClassifier`: cây có giới hạn độ sâu để tránh khớp quá mức.
- `RandomForestClassifier`: tập hợp nhiều cây để xét lợi ích của bước tăng độ phức tạp.

```python
from sklearn.datasets import make_classification
from sklearn.dummy import DummyClassifier
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, classification_report
from sklearn.model_selection import StratifiedKFold, cross_validate, train_test_split
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.tree import DecisionTreeClassifier

# Dữ liệu giả lập: khoảng 15% quan sát thuộc lớp rời dịch vụ (1).
X, y = make_classification(
    n_samples=3000,
    n_features=12,
    n_informative=6,
    n_redundant=3,
    weights=[0.85, 0.15],
    flip_y=0.02,
    random_state=42,
)

# Giữ test riêng từ đầu. stratify bảo toàn tỷ lệ lớp tương đối.
X_train, X_test, y_train, y_test = train_test_split(
    X, y, test_size=0.2, stratify=y, random_state=42
)

models = {
    "Baseline": DummyClassifier(strategy="prior"),
    "Logistic regression": make_pipeline(
        StandardScaler(),
        LogisticRegression(max_iter=2000, class_weight="balanced"),
    ),
    "Decision tree": DecisionTreeClassifier(
        max_depth=5, min_samples_leaf=15,
        class_weight="balanced", random_state=42,
    ),
    "Random forest": RandomForestClassifier(
        n_estimators=150, min_samples_leaf=5,
        class_weight="balanced", random_state=42, n_jobs=-1,
    ),
}

cv = StratifiedKFold(n_splits=5, shuffle=True, random_state=42)
summary = {}

for name, model in models.items():
    scores = cross_validate(
        model, X_train, y_train, cv=cv,
        scoring={"ap": "average_precision", "f1": "f1", "recall": "recall"},
    )
    summary[name] = {
        "ap": scores["test_ap"].mean(),
        "ap_std": scores["test_ap"].std(),
        "f1": scores["test_f1"].mean(),
        "recall": scores["test_recall"].mean(),
    }
    print(name, summary[name])

# Chọn theo average precision trung bình của CV trên tập phát triển.
# Trong dự án thật, xem thêm độ dao động, chi phí và độ phức tạp.
winner = max(summary, key=lambda name: summary[name]["ap"])
best_model = models[winner].fit(X_train, y_train)

# Test chỉ được dùng sau khi đã chọn xong.
test_probability = best_model.predict_proba(X_test)[:, 1]
test_prediction = best_model.predict(X_test)
print("Selected:", winner)
print("Test average precision:", average_precision_score(y_test, test_probability))
print(classification_report(y_test, test_prediction, zero_division=0))
```

**Cách đọc và giới hạn của ví dụ:**

1. `average_precision` đánh giá **chất lượng xếp hạng** qua các mức precision/recall; nó không chọn sẵn ngưỡng để đội chăm sóc liên hệ khách.
2. `f1` và `recall` trong mã sử dụng nhãn dự đoán mặc định của mô hình. Nếu nghiệp vụ chỉ xử lý được 100 khách, cần chọn **top 100 theo xác suất** và đo `Precision@100`/`Recall@100` trên phần xác thực phù hợp.
3. `class_weight="balanced"` là một lựa chọn ban đầu cho dữ liệu lệch lớp; nó **không bảo đảm** điểm F1, độ chính xác của xác suất hoặc hiệu quả nghiệp vụ tăng. Phải kiểm chứng.
4. Mô hình tốt nhất theo average precision không nhất thiết tốt nhất theo thời gian phản hồi, chi phí liên hệ hay mức dễ giải thích. Khi điểm CV gần tương đương, có lý do ưu tiên mô hình đơn giản hơn.
5. Dữ liệu thực có giá trị thiếu hoặc biến phân loại cần thêm bước imputation/encoding **bên trong** pipeline; dữ liệu thời gian hoặc nhiều quan sát cùng khách hàng cần cách chia thích hợp thay cho chia ngẫu nhiên như ví dụ.

Nếu cần điều chỉnh siêu tham số (`max_depth`, `min_samples_leaf`, `C`...), hãy làm trên tập phát triển bằng cross-validation hoặc tập validation. Nếu cần chọn **ngưỡng xác suất**, cũng chọn trong quá trình phát triển và chỉ đánh giá ngưỡng đã chốt trên test. Không tìm ngưỡng tối ưu bằng cách liên tục thử trên tập test.

## 6. Phân tích sai số trước khi tăng độ phức tạp

Sau khi có baseline và mô hình đầu tiên, câu hỏi có ích hơn "nên thử mô hình nào nữa?" là **"mô hình đang sai ở đâu và vì sao?"**

### Thiếu khớp, quá khớp và chất lượng dữ liệu

| Quan sát | Khả năng cần kiểm tra | Bước tiếp theo hợp lý |
| --- | --- | --- |
| Điểm train và validation đều thấp | Thiếu đặc trưng hữu ích, quan hệ phi tuyến, nhãn nhiễu hoặc mô hình đang **underfit** | Kiểm tra nhãn và đặc trưng; thử biến đổi hợp lý, thêm thông tin có trước thời điểm dự đoán, rồi mới tăng độ linh hoạt. |
| Điểm train cao nhưng validation thấp | **Overfit**, tập dữ liệu nhỏ, rò rỉ ở khâu train hoặc cách chia chưa phù hợp | Rà soát pipeline và cách chia; điều chuẩn, cắt tỉa cây, giảm đặc trưng hoặc thêm dữ liệu phù hợp. |
| Điểm thay đổi mạnh giữa các fold | Ít mẫu, phân bố không đều, trường hợp hiếm hoặc khác biệt giữa nhóm/thời kỳ | Xem kích thước nhóm và độ đại diện; đánh giá theo thời gian/nhóm, báo cáo độ dao động. |
| Cùng một nhóm khách luôn bị bỏ sót | Đặc trưng thiếu, phân bố nhóm lệch hoặc nhãn không nhất quán | Phân tích false negative theo nhóm, kiểm tra chất lượng dữ liệu và tác động nghiệp vụ. |
| Điểm offline tốt nhưng khi triển khai kém | Dữ liệu mới khác dữ liệu cũ (*distribution shift*), trễ dữ liệu hoặc sai lệch quy trình | So sánh phân phối đầu vào, theo dõi chất lượng và thời điểm tạo đặc trưng; thiết kế đánh giá lại. |

Với bài toán rời dịch vụ, hãy xem một số ca **false positive** (mô hình báo nguy cơ nhưng khách vẫn ở lại) và **false negative** (mô hình bỏ sót khách rời đi). Phân tích theo thời gian sử dụng, kênh đăng ký hoặc mức độ hoạt động có thể chỉ ra chất lượng dữ liệu hay phân khúc khó dự đoán. Khi chia theo nhóm, cần đủ số mẫu trước khi kết luận một nhóm tốt hoặc kém hơn nhóm khác.

Mô hình phức tạp hơn không thể tự sửa nhãn sai, quy trình thu thập dữ liệu yếu hoặc dữ liệu rò rỉ. Nhiều trường hợp, thay đổi **định nghĩa mục tiêu, bổ sung đặc trưng thực sự có sẵn, làm sạch dữ liệu và cách đánh giá** mang lại lợi ích lớn hơn đổi thuật toán.

## 7. Khi nào nên nâng cấp mô hình?

Chỉ tăng độ phức tạp khi có một **lý do có thể kiểm nghiệm**. Một quy trình thực dụng:

1. **Chốt yêu cầu tối thiểu:** ví dụ số ca đúng trong top 100, sai số MAE chấp nhận được, giới hạn thời gian dự đoán, nhu cầu giải thích và chi phí vận hành.
2. **Đo baseline và mô hình đơn giản:** dùng cùng dữ liệu, cách chia, thước đo và điều kiện phục vụ dự đoán.
3. **Xác định điểm nghẽn:** phân tích sai số theo loại, theo nhóm, theo thời gian; kiểm tra leakage, nhãn, tính đại diện và đặc trưng.
4. **Đề xuất một cải tiến có giả thuyết rõ ràng:** chẳng hạn "tương tác giữa mức hoạt động và thời gian sử dụng khiến logistic regression bỏ sót nhiều trường hợp; random forest có thể học tương tác này".
5. **So sánh bằng validation/cross-validation:** đo cả lợi ích và chi phí bổ sung; giữ tập test độc lập đến cuối.
6. **Chọn giải pháp đáp ứng mục tiêu với chi phí phù hợp:** chấp nhận mô hình phức tạp khi mức cải thiện bền vững và đáng giá; giữ mô hình đơn giản nếu đã đủ tốt.

Các yếu tố cần cân nhắc ngoài điểm số: độ trễ, bộ nhớ, tần suất cập nhật, khả năng tái huấn luyện, tính ổn định theo thời gian, khả năng giải thích dự đoán và mức độ sẵn có của dữ liệu khi hệ thống thực sự chạy. Với những quyết định có ảnh hưởng đáng kể đến con người, cần xem xét tác động của sai số và khác biệt hiệu năng giữa các nhóm liên quan.

## 8. Tình huống tự áp dụng

**Tình huống A — Dự đoán nhu cầu:** Cửa hàng muốn dự báo lượng sản phẩm bán ra từng tuần. Bạn có dữ liệu bán hàng lịch sử, mùa vụ và giá khuyến mãi đã biết trước tuần cần dự báo. Hãy bắt đầu bằng dự báo bằng số lượng kỳ trước hoặc cùng kỳ; sau đó thử hồi quy có đặc trưng mùa vụ. Đánh giá MAE/RMSE trên **các tuần tương lai**. Nếu sai số tập trung vào dịp khuyến mãi, hãy kiểm tra độ đầy đủ của thông tin khuyến mãi trước khi thử ensemble.

**Tình huống B — Chăm sóc khách hàng:** Trong 1.000 khách có 150 người sẽ rời dịch vụ; chỉ 100 người có thể được liên hệ. Một mô hình đạt accuracy 90% nhưng chỉ tìm đúng 20 khách trong top 100; một mô hình khác đạt accuracy 84% và tìm đúng 60 khách trong top 100. Nếu mục tiêu là **tìm người có nguy cơ để hỗ trợ** và chi phí liên hệ tương đương, mô hình thứ hai có lợi thế theo số ca đúng trong giới hạn can thiệp. Tuy nhiên vẫn cần kiểm tra kết quả trên dữ liệu chưa dùng để chọn mô hình, số ca liên hệ sai và hiệu quả thật của hành động hỗ trợ.

**Tình huống C — Phân nhóm người dùng:** Nhóm sản phẩm muốn chia khách theo hành vi nhưng chưa có nhãn. Hãy xác định đặc trưng có ý nghĩa và chuẩn hóa những biến cần thiết trước khi thử K-Means. Sau đó kiểm tra cụm có ổn định và giúp đưa ra hành động khác nhau hay không. Không coi một điểm silhouette cao là bằng chứng rằng các nhóm đã đúng về mặt nghiệp vụ.

## Ghi nhớ

- **Bài toán và thời điểm dự đoán quyết định dữ liệu và phép đo**; thuật toán chỉ là một phần của lời giải.
- **Baseline là bắt buộc để biết mô hình mới có tạo thêm giá trị hay không.**
- **So sánh công bằng** đòi hỏi chia dữ liệu đúng, tiền xử lý bên trong pipeline và không tối ưu lặp lại trên test.
- **Phân tích sai số trước, tăng độ phức tạp sau.** Một cải tiến chỉ đáng dùng khi đem lại lợi ích có thể kiểm chứng và phù hợp điều kiện vận hành.
- Kết quả offline là bước đánh giá kỹ thuật; khả năng khái quát hóa và giá trị sau triển khai còn phải được theo dõi bằng dữ liệu mới và tác động thực tế.
