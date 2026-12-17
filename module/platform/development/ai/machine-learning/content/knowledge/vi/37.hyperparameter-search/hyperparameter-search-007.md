# Chọn thang tuyến tính hoặc log cho tham số liên tục

Khi tìm siêu tham số, ta không chỉ chọn khoảng giá trị mà còn chọn cách phân bố các ứng viên trong khoảng đó. Với một tham số liên tục, hai cách thường gặp là **thang tuyến tính (linear scale)** và **thang logarit (log scale)**. Trên thang tuyến tính, các ứng viên cách nhau một lượng cộng gần như bằng nhau. Trên thang log, các ứng viên cách nhau theo tỷ lệ nhân; mỗi bậc độ lớn có thể nhận được mật độ tìm kiếm tương đương.

Ví dụ, nếu tìm learning rate trong khoảng từ \(10^{-5}\) đến \(10^{-1}\), một lưới tuyến tính có thể đặt phần lớn ứng viên ở vùng giá trị lớn. Lưới log phân bổ ứng viên qua các bậc \(10^{-5},10^{-4},10^{-3},10^{-2},10^{-1}\), giúp khảo sát cả vùng rất nhỏ lẫn vùng lớn. Ngược lại, nếu tham số là một tỷ lệ nằm trong khoảng hẹp quanh 0,5, thay đổi cộng có thể có ý nghĩa hơn và thang tuyến tính phù hợp hơn.

Bài học thuộc chương **Tìm siêu tham số** của module **AI_MACHINE_LEARNING**. Module hướng dẫn chuyển bài toán thực tế thành bài toán tìm kiếm, suy luận hoặc học máy; chuẩn bị dữ liệu, xây dựng đặc trưng, huấn luyện và so sánh mô hình học máy cổ điển, phân tích sai số và khả năng khái quát hóa. Chọn đúng thang tìm kiếm giúp dành ngân sách thử nghiệm cho những vùng giá trị có ý nghĩa, đồng thời tránh kết luận sai do thiết kế không gian tìm kiếm thiếu hợp lý.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt linear scale, log scale, linear spacing và log spacing.
2. Giải thích khác biệt giữa thay đổi cộng và thay đổi theo tỷ lệ nhân.
3. Nhận biết hyperparameter dương có thể trải qua nhiều bậc độ lớn.
4. Chọn khoảng tìm kiếm và thang đo dựa trên ý nghĩa của tham số.
5. Dùng np.linspace, np.geomspace, scipy.stats.uniform và scipy.stats.loguniform.
6. Thiết kế GridSearchCV và RandomizedSearchCV với không gian tìm kiếm phù hợp.
7. Xử lý tham số có giá trị 0, giá trị âm, tham số nguyên và tham số phân loại.
8. Hiểu ảnh hưởng của thang tìm kiếm đến xác suất lấy mẫu và ngân sách thử nghiệm.
9. Tránh leakage khi chọn hyperparameter bằng cross-validation.
10. So sánh các không gian tìm kiếm bằng validation và báo cáo kết quả có thể tái lập.

## 2. Hyperparameter liên tục và không gian tìm kiếm

Hyperparameter là giá trị được chọn trước hoặc trong quá trình huấn luyện, thay vì được mô hình trực tiếp học như trọng số. Một số hyperparameter là liên tục, chẳng hạn:

- Learning rate của thuật toán tối ưu.
- Cường độ regularization như alpha hoặc lambda.
- C trong Logistic Regression hoặc SVM.
- gamma trong RBF kernel.
- tol (tolerance) của thuật toán.
- Hệ số momentum hoặc một số hệ số điều khiển tối ưu.

Một không gian tìm kiếm không chỉ gồm cận dưới và cận trên. Nó còn gồm kiểu phân phối, cách biến đổi, độ hạt của lưới và quy tắc lấy mẫu. Hai cuộc tìm kiếm cùng dùng khoảng [1e-5, 1e-1] nhưng một bên lấy đều theo giá trị, bên kia lấy đều theo log có thể khám phá các vùng rất khác nhau.

## 3. Thay đổi cộng và thay đổi nhân

Thang tuyến tính phù hợp khi khác biệt có ý nghĩa là một lượng cộng cố định. Ví dụ, tăng nhiệt độ từ 20 lên 21 độ và từ 30 lên 31 độ đều là tăng 1 độ.

Thang log phù hợp khi khác biệt có ý nghĩa là một tỷ lệ. Ví dụ, tăng learning rate từ 0,001 lên 0,002 là nhân đôi; tăng từ 0,01 lên 0,02 cũng là nhân đôi. Trong nhiều thuật toán, các thay đổi theo tỷ lệ như vậy có ý nghĩa tương tự hơn thay đổi cộng 0,001.

| Cách nhìn | Bước điển hình | Ví dụ |
| --- | --- | --- |
| Tuyến tính | \(x, x+\Delta, x+2\Delta\) | 0,1; 0,2; 0,3; 0,4 |
| Logarit | \(x, xr, xr^2\) | 0,001; 0,01; 0,1; 1 |

Không có quy tắc rằng mọi hyperparameter của mô hình đều phải dùng log. Hãy xét cách tham số ảnh hưởng đến mô hình và khoảng giá trị có ý nghĩa.

## 4. Linear scale là gì?

Với thang tuyến tính, các điểm ứng viên cách nhau một khoảng cộng không đổi:

\[
x_i=a+i\Delta,\qquad
\Delta=\frac{b-a}{n-1},
\]

trong đó a và b là cận dưới, cận trên; n là số điểm.

Ví dụ, np.linspace(0.1, 1.0, 10) tạo 10 điểm cách đều về trị số. Mật độ điểm trên trục số là đồng nhất.

Linear scale phù hợp khi:

- Khoảng giá trị tương đối hẹp.
- Thay đổi cộng cố định có ý nghĩa thực tế.
- Tham số có miền tự nhiên gồm 0 hoặc có thể âm.
- Ta đã biết vùng tốt và chỉ cần tinh chỉnh cục bộ.
- Các giá trị trong khoảng có ý nghĩa tương đương theo đơn vị đo gốc.

## 5. Log scale là gì?

Với log scale, ta làm việc trên logarit của tham số. Nếu \(z=\log(x)\), ta lấy điểm cách đều trên z rồi đổi ngược về x:

\[
z_i=\log(a)+i\frac{\log(b)-\log(a)}{n-1},
\qquad x_i=e^{z_i}.
\]

Các điểm liên tiếp có tỷ lệ gần như không đổi:

\[
\frac{x_{i+1}}{x_i}=r.
\]

Ví dụ, np.geomspace(1e-5, 1e-1, 5) tạo các điểm \(10^{-5},10^{-4},10^{-3},10^{-2},10^{-1}\).

Log scale phù hợp khi:

- Tham số phải dương.
- Giá trị hợp lý có thể khác nhau nhiều bậc độ lớn.
- Tác động của tham số gần với thay đổi theo tỷ lệ.
- Chưa biết vùng tốt nằm ở thập phân nào.
- Muốn phân bổ ngân sách tìm kiếm đều theo các khoảng logarit.

Log scale không xác định được tại 0 hoặc với giá trị âm. Nếu 0 có ý nghĩa đặc biệt, phải xử lý riêng.

## 6. So sánh linear spacing và log spacing

Giả sử cần tạo 5 ứng viên từ 0,0001 đến 1:

| Linear spacing | Log spacing |
| ---: | ---: |
| 0,0001 | 0,0001 |
| 0,250075 | 0,001 |
| 0,50005 | 0,01 |
| 0,750025 | 0,1 |
| 1,0 | 1,0 |

Linear spacing dành 4 trong 5 điểm ở vùng từ khoảng 0,25 trở lên. Nếu vùng tốt nằm quanh 0,001, lưới này gần như bỏ qua nó. Log spacing phân bố ứng viên theo từng bậc độ lớn.

Đây là khác biệt về cách đặt điểm, không phải bằng chứng rằng log spacing luôn tốt hơn. Nếu tham số có vùng tốt quanh 0,5 và chỉ cần tinh chỉnh từ 0,3 đến 0,7, linear spacing sẽ hữu ích hơn.

## 7. Phân phối xác suất trên thang tuyến tính

Khi dùng random search, ta có thể lấy mẫu từ phân phối đều trên giá trị gốc:

\[
x\sim Uniform(a,b).
\]

Mỗi khoảng con có cùng độ dài có xác suất bằng nhau. Ví dụ, với Uniform(0, 1), khoảng [0,0.1] có cùng xác suất với [0.8,0.9].

Điều này phù hợp nếu mọi đơn vị thay đổi cộng có ý nghĩa tương đương. Nhưng nếu khoảng trải dài nhiều bậc độ lớn, phần lớn khối xác suất sẽ tập trung ở vùng có độ dài lớn hơn theo trị số tuyệt đối.

Với tham số dương, nếu cần lấy mẫu tuyến tính trong khoảng [a,b], có thể dùng scipy.stats.uniform(loc=a, scale=b-a).

## 8. Phân phối log-uniform

Log-uniform phân phối đều theo log của tham số. Với 0<a<b:

\[
\log X\sim Uniform(\log a,\log b).
\]

Tương đương, mật độ xác suất trên trục giá trị tỷ lệ nghịch với x:

\[
f(x)=\frac{1}{x\log(b/a)},\qquad a\leq x\leq b.
\]

Một hệ quả hữu ích là các khoảng theo tỷ lệ có xác suất tương đương: khoảng [0,001,0,01] và [0,01,0,1] có cùng xác suất nếu chúng có cùng tỷ lệ cận trên/cận dưới.

Log-uniform phù hợp khi chưa biết bậc độ lớn tốt nhất. Nó không có nghĩa mọi giá trị trên trục gốc có xác suất ngang nhau.

## 9. Những hyperparameter thường nên khảo sát theo log

Một số tham số dương thường có vùng hợp lý trải dài nhiều bậc độ lớn:

| Hyperparameter | Ví dụ phạm vi khảo sát | Vì sao thường dùng log |
| --- | --- | --- |
| Learning rate | \(10^{-5}\) đến \(10^{-1}\) | Một thay đổi theo tỷ lệ có thể làm động lực tối ưu thay đổi mạnh |
| C của Logistic Regression/SVM | \(10^{-4}\) đến \(10^{4}\) | Phạm vi hữu ích có thể trải nhiều bậc; C nhỏ tương ứng regularization mạnh hơn |
| alpha của Ridge/SGD | \(10^{-7}\) đến \(10^{1}\) | Cường độ penalty thường cần khảo sát theo bậc độ lớn |
| gamma của RBF kernel | \(10^{-6}\) đến \(10^{1}\) | Độ rộng kernel có thể nhạy với nhiều mức gamma |
| tol | \(10^{-6}\) đến \(10^{-2}\) | Ngưỡng hội tụ thường có ý nghĩa theo tỷ lệ |

Các khoảng trên chỉ là ví dụ khởi đầu. Cận phù hợp phụ thuộc scale của feature, số mẫu, thuật toán, regularization convention và mục tiêu đánh giá.

## 10. Những trường hợp linear scale hợp lý hơn

Linear scale thường dễ diễn giải khi:

- Tham số là tỷ lệ hoặc xác suất trong một vùng hẹp, ví dụ 0,2 đến 0,8.
- Tham số có thể bằng 0 và giá trị 0 là một lựa chọn hợp lệ.
- Tham số có miền âm và dương, ví dụ một hệ số dịch chuyển.
- Ta đang tinh chỉnh quanh một giá trị tốt đã tìm thấy.
- Đơn vị đo có ý nghĩa cộng trực tiếp, chẳng hạn số phút hoặc nhiệt độ.

Ví dụ, nếu đã tìm được dropout rate tốt quanh 0,25, có thể khảo sát tuyến tính từ 0,15 đến 0,35. Việc tìm toàn khoảng từ 0 đến 1 bằng log là không phù hợp vì log không xác định ở 0.

## 11. Tham số có giá trị 0 hoặc âm

Log scale yêu cầu giá trị dương. Nếu miền tham số là [0,b], không thể đơn giản gọi loguniform(0,b).

Các cách xử lý:

1. Nếu 0 có nghĩa là tắt một cơ chế, đưa 0 thành một ứng viên rời rạc riêng; phần dương còn lại có thể dùng log-uniform.
2. Nếu miền chứa cả số âm và dương, dùng linear scale hoặc biến đổi phù hợp với ý nghĩa tham số.
3. Nếu tham số có miền [0,1] và mật độ gần biên quan trọng, cân nhắc phân phối Beta hoặc tìm kiếm theo logit sau khi xử lý hai biên.
4. Nếu tham số chỉ có một vài chế độ, xem nó là categorical thay vì ép thành continuous.

Không thay 0 bằng một số cực nhỏ một cách tùy tiện. Giá trị 0 có thể biểu diễn một mô hình khác về cấu trúc, chẳng hạn không regularize hoặc không áp dụng dropout.

## 12. Tham số bị chặn trong khoảng [0,1]

Các tỷ lệ như dropout rate, subsampling ratio hoặc l1_ratio thường nằm trong [0,1]. Linear scale thường là lựa chọn ban đầu dễ hiểu nếu toàn khoảng có ý nghĩa.

Tuy nhiên, một số bài toán nhạy mạnh gần 0 hoặc gần 1. Khi đó, có thể:

- Chia vùng khảo sát thành các miền con.
- Tìm tuyến tính ở vùng đã biết là quan trọng.
- Dùng biến đổi logit cho phần nằm trong (0,1).
- Thêm riêng các giá trị biên 0 và 1 nếu API cho phép.

Logit là:

\[
z=\log\frac{p}{1-p},\qquad 0<p<1.
\]

Sau khi lấy mẫu z, chuyển ngược bằng sigmoid. Không dùng logit trực tiếp tại p=0 hoặc p=1; hai biên phải được xử lý riêng.

## 13. Tham số nguyên và tham số phân loại

Không phải hyperparameter nào cũng là continuous:

- max_depth, n_estimators, min_samples_leaf thường là integer.
- kernel, solver, penalty thường là categorical.
- learning_rate trong một số estimator có thể là tên schedule, không phải số thực.

Với tham số nguyên dương trải nhiều bậc, có thể tạo ứng viên theo log rồi làm tròn và loại trùng:

~~~python
import numpy as np

raw = np.geomspace(2, 512, num=12)
integer_candidates = sorted(set(np.rint(raw).astype(int)))
print(integer_candidates)
~~~

Sau khi làm tròn, các ứng viên có thể cách nhau không đều hoặc trùng nhau. Cần kiểm tra danh sách thực tế và bảo đảm mọi giá trị hợp lệ với estimator.

Với categorical, hãy liệt kê các lựa chọn rõ ràng. Không mã hóa tên thuật toán thành số rồi áp dụng log hoặc linear scale.

## 14. Cận dưới và cận trên quan trọng như thế nào?

Thang đo không thể cứu một khoảng tìm kiếm sai. Nếu optimum nằm ngoài [a,b], cả linear và log search đều có thể bỏ lỡ nó.

Khi đặt bounds:

1. Xác định miền hợp lệ theo API.
2. Dùng hiểu biết về thuật toán để chọn khoảng khởi đầu.
3. Xem xét scale của dữ liệu đầu vào.
4. Tìm kiếm thăm dò với phạm vi đủ rộng nếu chưa biết vùng tốt.
5. Kiểm tra xem best candidate có nằm sát cận không.
6. Nếu best candidate ở sát cận, mở rộng phạm vi theo hướng đó và chạy lại trên validation.

Không mở rộng bounds dựa trên test score. Test cần được giữ độc lập cho đánh giá cuối.

## 15. Chọn thang tìm kiếm theo ý nghĩa của tham số

Một quy trình quyết định đơn giản:

| Câu hỏi | Lựa chọn ban đầu |
| --- | --- |
| Tham số dương và hợp lý trải nhiều bậc độ lớn? | Log scale/log-uniform |
| Mỗi thay đổi cộng cố định có ý nghĩa tương tự? | Linear scale/uniform |
| Tham số có thể bằng 0? | Xử lý 0 riêng hoặc linear scale |
| Tham số có cả âm và dương? | Linear scale hoặc biến đổi có dấu phù hợp |
| Chỉ còn vùng hẹp quanh nghiệm tốt? | Linear refinement |
| Tham số là integer/categorical? | Integer candidates/categorical choices |

Hãy ghi lại lý do chọn scale. Đây là một giả định về nơi nghiệm tốt có thể xuất hiện, không phải một chi tiết triển khai vô nghĩa.

## 16. Grid search: lưới tuyến tính và lưới log

GridSearchCV thử mọi tổ hợp trong lưới được chỉ định. Vì vậy, số ứng viên tăng rất nhanh khi có nhiều hyperparameter.

Tạo lưới:

~~~python
import numpy as np

linear_values = np.linspace(1e-4, 1.0, num=8)
log_values = np.geomspace(1e-4, 1.0, num=8)

print("Linear:", linear_values)
print("Log:", log_values)
~~~

Với lưới log, mỗi bước nhân có tỷ lệ cố định. Với lưới tuyến tính, mỗi bước cộng có độ dài cố định. Dùng log grid khi cần bao phủ nhiều bậc độ lớn; dùng linear grid để tinh chỉnh một vùng nhỏ.

Grid search có tính tái lập và dễ giải thích, nhưng có thể lãng phí ngân sách ở vùng kém triển vọng. Khi có nhiều tham số hoặc không gian rộng, random search thường hiệu quả hơn.

## 17. Random search: uniform và log-uniform

RandomizedSearchCV lấy mẫu một số cấu hình từ phân phối được chỉ định. Với cùng ngân sách n_iter, ta có thể so sánh hai cách phân phối:

- uniform(loc=a, scale=b-a): lấy đều theo trị số.
- loguniform(a, b): lấy đều theo logarit trong miền dương.

Ví dụ, loguniform(1e-5, 1e1) dành xác suất tương đương cho mỗi khoảng theo tỷ lệ 10. Ngược lại, uniform(1e-5, 1e1) dành phần lớn xác suất cho các giá trị gần vùng lớn vì vùng đó chiếm gần hết độ dài trục số.

Random search không đảm bảo tìm được optimum. Nó phân bổ ngân sách theo phân phối đã chọn; bounds và scale vẫn cần được thiết kế có chủ đích.

## 18. Ví dụ Python: so sánh phân phối tuyến tính và log-uniform

Ví dụ sau dùng Logistic Regression và tìm C. Trong scikit-learn, C là nghịch đảo cường độ regularization: C nhỏ thường regularize mạnh hơn, C lớn regularize yếu hơn. Vì C dương và có thể cần khảo sát nhiều bậc độ lớn, log-uniform là lựa chọn hợp lý để thử.

~~~python
import numpy as np
from scipy.stats import uniform, loguniform
from sklearn.datasets import make_classification
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import (
    RandomizedSearchCV,
    StratifiedKFold,
    train_test_split,
)
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.metrics import roc_auc_score

X, y = make_classification(
    n_samples=3000,
    n_features=20,
    n_informative=8,
    n_redundant=4,
    weights=[0.85, 0.15],
    random_state=42,
)

X_train, X_test, y_train, y_test = train_test_split(
    X,
    y,
    test_size=0.25,
    stratify=y,
    random_state=42,
)

pipeline = make_pipeline(
    StandardScaler(),
    LogisticRegression(max_iter=3000),
)

cv = StratifiedKFold(n_splits=5, shuffle=True, random_state=42)
common = {
    "estimator": pipeline,
    "n_iter": 40,
    "scoring": "roc_auc",
    "cv": cv,
    "n_jobs": -1,
    "random_state": 42,
    "refit": True,
}

linear_search = RandomizedSearchCV(
    param_distributions={
        "logisticregression__C": uniform(loc=1e-5, scale=10.0 - 1e-5)
    },
    **common,
)

log_search = RandomizedSearchCV(
    param_distributions={
        "logisticregression__C": loguniform(1e-5, 1e1)
    },
    **common,
)

linear_search.fit(X_train, y_train)
log_search.fit(X_train, y_train)

print("Linear best C:", linear_search.best_params_)
print("Linear CV AUC:", linear_search.best_score_)
print("Log best C:", log_search.best_params_)
print("Log CV AUC:", log_search.best_score_)

# Chỉ dùng test sau khi đã chọn xong cấu hình.
linear_test_probability = linear_search.predict_proba(X_test)[:, 1]
log_test_probability = log_search.predict_proba(X_test)[:, 1]
print("Linear test AUC:", roc_auc_score(y_test, linear_test_probability))
print("Log test AUC:", roc_auc_score(y_test, log_test_probability))
~~~

Hai search dùng cùng số lượt thử, cùng CV và cùng seed để minh họa tác động của phân phối. Đây không phải benchmark công bằng tuyệt đối cho mọi tình huống: hai phân phối thể hiện hai giả định khác nhau về nơi giá trị tốt có thể nằm. Trong dự án thật, cần ghi lại các lần thử và tránh chọn phương pháp chỉ vì một kết quả test thuận lợi.

## 19. Ví dụ Python: tinh chỉnh lưới log bằng GridSearchCV

Khi đã có một khoảng hợp lý, có thể tạo lưới log hữu hạn:

~~~python
import numpy as np
from sklearn.model_selection import GridSearchCV, StratifiedKFold
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import LogisticRegression

pipeline = make_pipeline(
    StandardScaler(),
    LogisticRegression(max_iter=3000),
)

param_grid = {
    "logisticregression__C": np.geomspace(1e-4, 1e2, num=13)
}

search = GridSearchCV(
    estimator=pipeline,
    param_grid=param_grid,
    scoring="roc_auc",
    cv=StratifiedKFold(n_splits=5, shuffle=True, random_state=7),
    n_jobs=-1,
    refit=True,
)
search.fit(X_train, y_train)

print("Best C:", search.best_params_["logisticregression__C"])
print("Best CV AUC:", search.best_score_)
~~~

Nếu best C nằm gần cận dưới hoặc cận trên, hãy xem xét mở rộng khoảng. Nếu best candidate nằm giữa khoảng, có thể tinh chỉnh quanh vùng đó bằng lưới dày hơn hoặc dùng random search trong một khoảng hẹp hơn.

## 20. Kết hợp nhiều thang trong cùng không gian tìm kiếm

Một mô hình thường có nhiều loại hyperparameter. Không cần ép tất cả vào cùng một scale.

Ví dụ:

- C: log-uniform.
- fit_intercept: categorical Boolean.
- class_weight: None hoặc balanced.
- max_iter: integer trong một khoảng hợp lý.
- tol: log-uniform nếu khảo sát nhiều bậc.

RandomizedSearchCV chấp nhận dictionary trong đó mỗi tham số có thể dùng list hoặc một phân phối có phương thức rvs. Với các cấu hình có điều kiện, có thể truyền một danh sách dictionary để mô tả các nhánh hợp lệ.

Đừng tìm kiếm tham số không có ý nghĩa với estimator hiện tại. Không gian quá lớn làm tăng chi phí và tạo nhiều kết quả khó diễn giải.

## 21. Tìm kiếm thô rồi tinh chỉnh

Một chiến lược thực tế gồm hai giai đoạn:

1. **Coarse search:** khảo sát phạm vi rộng, thường dùng log scale cho tham số dương chưa rõ bậc độ lớn.
2. **Refinement:** tập trung quanh vùng tốt nhất bằng lưới dày hơn, có thể dùng linear scale hoặc log scale tùy độ rộng vùng.

Ví dụ, coarse search tìm được C tốt quanh 0,03. Ta có thể tinh chỉnh tuyến tính trong khoảng 0,01 đến 0,08. Nếu kết quả cho thấy vùng tốt vẫn thay đổi theo tỷ lệ, tiếp tục refinement theo log.

Không thu hẹp bounds quá sớm chỉ từ một fold. Nên xét mean/std qua CV và độ ổn định của kết quả.

## 22. Cross-validation, preprocessing và ngân sách tìm kiếm

Chọn thang tìm kiếm không thay thế thiết kế đánh giá:

- Fit scaler, imputer, feature selector và các bước học từ dữ liệu bên trong mỗi fold.
- Dùng cùng chiến lược CV khi so sánh các phân phối tìm kiếm.
- Nếu dữ liệu có nhóm, truyền group-aware splitter và group IDs.
- Nếu dự đoán tương lai, dùng temporal split phù hợp.
- Không dùng test để điều chỉnh bounds, scale, seed hoặc số lần thử.

Ngân sách nên được xác định trước, chẳng hạn số cấu hình tối đa hoặc thời gian tính toán. Khi so sánh linear và log search, giữ cố định số lượt thử và điều kiện đánh giá để diễn giải khác biệt có cơ sở.

## 23. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Dùng linear uniform trên khoảng nhiều bậc độ lớn | Phần lớn mẫu rơi vào vùng giá trị lớn | Cân nhắc log-uniform |
| Dùng log cho tham số có thể bằng 0 | Không thể lấy log hoặc bỏ lỡ lựa chọn 0 | Xử lý 0 riêng |
| Dùng log cho tham số âm | Miền không hợp lệ | Linear scale hoặc biến đổi có dấu |
| Chọn bounds quá hẹp | Bỏ lỡ vùng tối ưu | Kiểm tra best candidate có sát biên không |
| Chọn bounds quá rộng mà không có lý do | Lãng phí lượt thử | Dựa trên API, scale feature và kiến thức thuật toán |
| Nhầm C với alpha | Diễn giải ngược mức regularization | Đọc quy ước của estimator |
| Dùng log grid cho categorical | Tạo ứng viên vô nghĩa | Dùng danh sách category |
| Làm tròn log grid integer mà không loại trùng | Thử lặp lại cùng giá trị | Khử trùng và kiểm tra ứng viên |
| Chọn scale bằng test score | Overfit vào test | Chọn bằng CV/validation, test chỉ đánh giá cuối |
| So sánh search với ngân sách khác nhau | Kết luận thiếu công bằng | Giữ số lượt thử và CV nhất quán |

## 24. Quy trình chọn scale và đánh giá kết quả

Quy trình gợi ý:

1. Liệt kê hyperparameter và kiểu dữ liệu: continuous, integer hay categorical.
2. Xác định miền hợp lệ theo API của estimator.
3. Hỏi thay đổi có ý nghĩa theo lượng cộng hay tỷ lệ nhân.
4. Kiểm tra tham số có thể bằng 0 hoặc âm không.
5. Đặt bounds dựa trên kiến thức thuật toán và scale feature.
6. Chọn linear, log hoặc cách biến đổi phù hợp.
7. Chọn GridSearchCV khi lưới nhỏ, RandomizedSearchCV khi không gian rộng.
8. Cố định CV, scoring, seed và ngân sách khi so sánh.
9. Kiểm tra best candidate có sát biên và kết quả có ổn định giữa fold không.
10. Chỉ đánh giá test sau khi đã khóa cấu hình.

Khi báo cáo, ghi rõ khoảng, scale, phân phối lấy mẫu, số lượt thử, CV strategy, metric và seed. Chỉ nêu "đã tuning" là chưa đủ để tái lập kết quả.

## 25. Bài tập, đáp án và checklist

Các số liệu trong bài tập là **giả định để luyện tập**, không phải kết quả thực nghiệm.

### Bài A — Chọn scale cho learning rate

Bạn cần tìm learning rate dương trong khoảng \(10^{-5}\) đến \(10^{-1}\), chưa biết vùng tốt.

1. Nên bắt đầu với linear hay log scale?
2. Vì sao uniform trên trị số gốc có thể bỏ qua vùng nhỏ?
3. Hãy viết một biểu thức tạo 9 điểm log-spaced.

### Bài B — Dropout rate

Một mô hình có dropout rate trong [0,1]. Giá trị 0 có nghĩa là tắt dropout.

1. Vì sao log-uniform trực tiếp không phù hợp?
2. Nêu một cách đưa lựa chọn 0 vào tìm kiếm.
3. Nếu đã biết vùng tốt quanh 0,25, nên tinh chỉnh thế nào?

### Bài C — C và alpha

Một nhóm tìm Logistic Regression bằng C và Ridge bằng alpha.

1. Vì sao cả hai thường được khảo sát theo log?
2. Khi C tăng, regularization thường mạnh hơn hay yếu hơn?
3. Khi alpha tăng trong Ridge, regularization mạnh hơn hay yếu hơn?

### Bài D — Tham số có dấu

Một hyperparameter có miền [-2,2], và giá trị âm/dương có ý nghĩa khác nhau.

1. Vì sao log scale thông thường không dùng được?
2. Cách tìm kiếm nào là lựa chọn ban đầu dễ hiểu?
3. Nếu miền có đối xứng theo dấu nhưng độ lớn trải nhiều bậc, có thể thiết kế biến đổi nào?

### Bài E — Đọc kết quả search

Một log search tìm được best value tại cận trên 10.0.

1. Điều đó gợi ý điều gì về bounds?
2. Có nên mở rộng bounds dựa trên test score không?
3. Cần làm gì trước lần search tiếp theo?

### Gợi ý đáp án

**Bài A.**

1. Log scale vì miền dương trải bốn bậc độ lớn.
2. Linear uniform phân bổ xác suất theo độ dài trị số; phần lớn khoảng là vùng gần 0,1 nên các giá trị rất nhỏ có ít cơ hội được lấy.
3. np.geomspace(1e-5, 1e-1, num=9).

**Bài B.**

1. Log không xác định tại 0.
2. Thêm 0 như một ứng viên rời rạc riêng, còn miền dương dùng log-uniform.
3. Dùng linear grid hẹp, chẳng hạn từ 0,15 đến 0,35, và đánh giá bằng validation.

**Bài C.**

1. Cả hai là tham số dương và vùng hữu ích có thể trải nhiều bậc độ lớn.
2. C tăng làm regularization yếu đi vì C là nghịch đảo cường độ regularization trong Logistic Regression của scikit-learn.
3. Alpha tăng làm penalty L2 mạnh hơn trong Ridge.

**Bài D.**

1. Log thông thường chỉ xác định cho số dương.
2. Linear scale trên [-2,2].
3. Có thể lấy dấu riêng (âm/dương) như một lựa chọn rời rạc và lấy log-uniform cho độ lớn dương; phải xử lý riêng giá trị 0 nếu nó hợp lệ.

**Bài E.**

1. Có thể vùng tốt nằm ngoài cận trên hoặc optimum đang ở sát biên.
2. Không. Test phải giữ độc lập và không dùng để điều chỉnh search.
3. Dựa trên CV/validation, xem xét mở rộng cận trên rồi chạy lại với cùng quy trình đánh giá.

### Checklist

**Thiết kế không gian**

- [ ] Đã phân loại tham số là continuous, integer hay categorical.
- [ ] Đã xác định miền hợp lệ và ý nghĩa của 0/giá trị âm.
- [ ] Đã xem xét thay đổi cộng hay thay đổi theo tỷ lệ nhân.
- [ ] Bounds có cơ sở từ thuật toán và scale feature.

**Chọn thang**

- [ ] Dùng linear khi thay đổi cộng có ý nghĩa hoặc vùng hẹp.
- [ ] Dùng log khi tham số dương trải nhiều bậc độ lớn.
- [ ] Không đưa 0 hoặc số âm vào log-uniform.
- [ ] Integer log candidates đã được làm tròn và loại trùng.
- [ ] Categorical được tìm bằng danh sách lựa chọn.

**Tìm kiếm và đánh giá**

- [ ] Đã chọn GridSearchCV hoặc RandomizedSearchCV phù hợp.
- [ ] Ngân sách, CV, scoring và seed được ghi lại.
- [ ] Preprocessing nằm trong pipeline.
- [ ] Bounds được điều chỉnh bằng validation/CV.
- [ ] Test chỉ được dùng sau khi cấu hình đã khóa.
- [ ] Đã báo best value, bounds, scale, phân phối và độ biến động.

Ghi nhớ:

- Linear scale phân bố đều theo lượng cộng; log scale phân bố đều theo logarit, tương ứng với tỷ lệ nhân.
- Log scale thường hữu ích cho hyperparameter dương trải nhiều bậc độ lớn như learning rate, C, alpha, gamma và tolerance.
- Linear scale phù hợp với vùng hẹp, tham số có thể bằng 0/âm hoặc thay đổi cộng có ý nghĩa.
- Log-uniform không thể lấy mẫu tại 0; hãy xử lý giá trị 0 như một lựa chọn riêng nếu cần.
- Bounds và scale cùng quyết định vùng mà search có thể khám phá.
- Dùng CV/validation để chọn hyperparameter; giữ test độc lập.
- Ghi lại phân phối lấy mẫu, bounds, ngân sách và quy trình đánh giá để kết quả có thể tái lập.

Trong module **AI_MACHINE_LEARNING**, chọn đúng thang tuyến tính hoặc log giúp tìm siêu tham số hiệu quả hơn, tận dụng ngân sách huấn luyện và tạo ra so sánh mô hình đáng tin cậy. Quyết định này cần dựa trên bản chất tham số và mục tiêu triển khai, không dựa vào một quy tắc áp dụng cho mọi mô hình.
