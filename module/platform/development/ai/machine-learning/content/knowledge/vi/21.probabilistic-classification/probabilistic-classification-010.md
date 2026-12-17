# So sánh mô hình sinh với mô hình phân biệt trên cùng nhiệm vụ

Trong một bài toán phân loại, ta có thể muốn biết một mẫu thuộc lớp nào, chẳng hạn một giao dịch có gian lận hay không. Có hai cách tiếp cận xác suất quan trọng. **Mô hình sinh** (*generative model*) mô hình hóa cách dữ liệu được tạo ra theo từng lớp, thường học \(P(X\mid Y)\) và \(P(Y)\), rồi dùng định lý Bayes để suy ra \(P(Y\mid X)\). **Mô hình phân biệt** (*discriminative model*) tập trung học trực tiếp \(P(Y\mid X)\) hoặc ranh giới phân chia các lớp.

Hai hướng tiếp cận có thể giải quyết cùng một nhiệm vụ, dùng cùng dữ liệu và cùng metric đánh giá, nhưng dựa trên giả định và mục tiêu học khác nhau. Bài này so sánh Gaussian Naive Bayes với Logistic Regression trên bài toán phân loại nhị phân, sau đó mở rộng sang Linear Discriminant Analysis (LDA), Quadratic Discriminant Analysis (QDA), cách đánh giá xác suất và tiêu chí lựa chọn mô hình.

Trong mô-đun **AI_MACHINE_LEARNING**, việc so sánh phải gắn với quy trình thực nghiệm: xác định nhãn và đặc trưng, chia dữ liệu công bằng, huấn luyện, đo sai số, xem xét giả định và kiểm tra khả năng khái quát hóa. Không có loại mô hình nào luôn tốt hơn trong mọi bộ dữ liệu.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt mô hình sinh và mô hình phân biệt qua phân phối xác suất mà chúng học.
2. Dùng định lý Bayes để chuyển \(P(X\mid Y),P(Y)\) thành \(P(Y\mid X)\).
3. Giải thích Gaussian Naive Bayes và Logistic Regression trên cùng một nhiệm vụ.
4. Thiết kế phép so sánh dùng cùng split, đặc trưng và metric.
5. Đánh giá cả nhãn dự đoán lẫn chất lượng xác suất bằng confusion matrix, log-loss, ROC-AUC và calibration.
6. Phân tích ảnh hưởng của giả định độc lập có điều kiện, dạng biên quyết định và kích thước dữ liệu.
7. Biết khi nào cân nhắc Naive Bayes, Logistic Regression, LDA hoặc QDA.

## 1. Hai câu hỏi xác suất khác nhau

### 1.1. Mô hình sinh học phân phối dữ liệu theo lớp

Gọi \(X\) là vector đặc trưng và \(Y\) là nhãn lớp. Mô hình sinh học:

\[
P(X,Y)=P(X\mid Y)P(Y).
\]

Nó học hai thành phần:

- **Prior** \(P(Y)\): tỷ lệ hoặc xác suất trước của mỗi lớp.
- **Likelihood** \(P(X\mid Y)\): phân phối đặc trưng nếu biết lớp.

Khi có mẫu mới \(x\), ta áp dụng định lý Bayes:

\[
\boxed{
P(Y=c\mid X=x)=
\frac{P(X=x\mid Y=c)P(Y=c)}
{\sum_{c'}P(X=x\mid Y=c')P(Y=c')}
}
\]

Khi \(X\) là biến liên tục, ký hiệu \(P(X=x\mid Y=c)\) trong công thức được hiểu là **mật độ xác suất** tại \(x\), không phải xác suất của một điểm đơn lẻ. Cách viết rút gọn này vẫn thể hiện đúng phép cập nhật Bayes giữa các lớp.

Mô hình có thể sinh dữ liệu giả bằng cách lấy một lớp từ prior, sau đó lấy đặc trưng từ phân phối có điều kiện của lớp đó. Đây là lý do gọi là mô hình sinh.

### 1.2. Mô hình phân biệt học trực tiếp xác suất nhãn

Mô hình phân biệt tập trung vào:

\[
P(Y\mid X).
\]

Trong phân loại nhị phân, Logistic Regression biểu diễn:

\[
P(Y=1\mid X=x)=\sigma(\beta_0+\beta^\mathsf Tx),
\]

với hàm sigmoid:

\[
\sigma(z)=\frac{1}{1+e^{-z}}.
\]

Mô hình học các hệ số để xác suất có điều kiện phù hợp với nhãn quan sát. Nó không cần mô hình hóa đầy đủ phân phối của các đặc trưng \(P(X)\) hoặc \(P(X\mid Y)\).

Mô hình phân biệt không nhất thiết phải xuất xác suất. Một số mô hình chỉ học điểm số hoặc ranh giới quyết định; Logistic Regression là ví dụ phân biệt có đầu ra xác suất.

### 1.3. Sơ đồ hai hướng tiếp cận

~~~mermaid
flowchart TD
    A["Dữ liệu huấn luyện (X, Y)"] --> B["Mô hình sinh"]
    A --> C["Mô hình phân biệt"]
    B --> D["Học P(Y) và P(X | Y)"]
    D --> E["Định lý Bayes"]
    E --> F["P(Y | X)"]
    C --> G["Học trực tiếp P(Y | X)"]
    F --> H["Dự đoán lớp / xác suất"]
    G --> H
~~~

Điểm khác nhau nằm ở phân phối được mô hình hóa và giả định dùng để học. Cả hai cuối cùng đều có thể đưa ra xác suất hậu nghiệm \(P(Y\mid X)\) để phân loại.

## 2. Ví dụ chung: dự đoán giao dịch có gian lận

Giả sử một hệ thống thanh toán cần dự đoán một giao dịch có gian lận hay không. Mỗi giao dịch có các đặc trưng:

| Đặc trưng | Ý nghĩa | Kiểu |
| --- | --- | --- |
| amount | Giá trị giao dịch đã biến đổi log | Số liên tục |
| hour_sin, hour_cos | Giờ trong ngày mã hóa chu kỳ | Số liên tục |
| distance_from_home | Khoảng cách so với vị trí thường dùng | Số liên tục |
| account_age_days | Số ngày từ khi mở tài khoản | Số liên tục |
| is_foreign | Giao dịch ở quốc gia khác | Nhị phân |
| is_fraud | Nhãn gian lận (0/1) | Mục tiêu |

Ta giả sử các đặc trưng đầu vào đã được chuẩn bị hợp lệ tại thời điểm ra quyết định. Không được dùng kết quả điều tra sau giao dịch, trạng thái chargeback tương lai hoặc bất kỳ trường nào chỉ xuất hiện sau khi nhãn đã được xác định.

Hai mô hình sẽ học trên **cùng các mẫu train, cùng các cột đầu vào và cùng nhãn**:

- Gaussian Naive Bayes (GaussianNB): mô hình sinh, giả định các đặc trưng độc lập có điều kiện theo lớp và mỗi đặc trưng có phân phối Gaussian trong từng lớp.
- Logistic Regression: mô hình phân biệt, học xác suất gian lận có điều kiện theo vector đặc trưng bằng hàm sigmoid.

Đây là phép so sánh minh họa. Kết quả thực tế phụ thuộc vào phân phối dữ liệu, chất lượng nhãn, đặc trưng và cách chia mẫu.

Trong bảng nghiệp vụ, `is_foreign` là biến nhị phân. Nếu đưa biến 0/1 này vào GaussianNB, mô hình sẽ xấp xỉ nó bằng Gaussian; đó không phải likelihood Bernoulli tự nhiên của biến. Với dữ liệu có nhiều biến nhị phân, có thể thử Bernoulli Naive Bayes; với dữ liệu pha trộn, cần likelihood phù hợp cho từng kiểu biến hoặc một mô hình sinh hỗn hợp. Đoạn thực nghiệm tái lập bên dưới dùng dữ liệu số liên tục được sinh tự động để so sánh GaussianNB và Logistic Regression.

## 3. Gaussian Naive Bayes: mô hình sinh

### 3.1. Phân rã theo Bayes

Với mỗi lớp \(c\), Gaussian Naive Bayes ước lượng:

\[
P(Y=c)
\]

và likelihood:

\[
P(X=x\mid Y=c).
\]

Giả định “naive” là các đặc trưng độc lập có điều kiện khi đã biết lớp:

\[
P(X_1,\ldots,X_p\mid Y=c)
=\prod_{j=1}^{p}P(X_j\mid Y=c).
\]

Mỗi đặc trưng số được mô hình hóa bằng phân phối Gaussian riêng cho từng lớp:

\[
X_j\mid Y=c\sim
\mathcal{N}(\mu_{jc},\sigma_{jc}^{2}).
\]

Do đó:

\[
P(x_j\mid Y=c)=
\frac{1}{\sqrt{2\pi\sigma_{jc}^{2}}}
\exp\left(
-\frac{(x_j-\mu_{jc})^2}{2\sigma_{jc}^{2}}
\right).
\]

Hậu nghiệm tỷ lệ với:

\[
P(Y=c\mid X=x)\propto
P(Y=c)\prod_j P(x_j\mid Y=c).
\]

Trong triển khai, thường tính log-xác suất để tránh tích nhiều số rất nhỏ:

\[
\log P(Y=c\mid x)
=\text{hằng số}+\log P(Y=c)
+\sum_j\log P(x_j\mid Y=c).
\]

Sau khi tính điểm cho từng lớp, chuẩn hóa các điểm bằng log-sum-exp để có xác suất tổng bằng 1.

### 3.2. Ước lượng tham số

Từ tập train, với từng lớp \(c\) và đặc trưng \(j\), mô hình ước lượng:

- Prior lớp: \(\hat P(Y=c)=n_c/n\) nếu dùng prior theo tần suất mẫu.
- Trung bình: \(\hat\mu_{jc}\), tính từ các mẫu train thuộc lớp \(c\).
- Phương sai: \(\hat\sigma_{jc}^{2}\), tính từ các mẫu train thuộc lớp \(c\).

Nếu một lớp có rất ít mẫu hoặc một đặc trưng gần như không đổi trong lớp, phương sai có thể rất nhỏ. Thư viện thường có tham số làm trơn phương sai (*variance smoothing*) để tránh số học không ổn định.

Prior tính từ tỷ lệ lớp trong train chỉ phản ánh đúng tỷ lệ triển khai khi cách lấy mẫu train đại diện cho môi trường sử dụng. Nếu train đã được cân bằng hoặc lấy mẫu lại để tăng lớp hiếm, prior thực nghiệm có thể lệch tỷ lệ thật; cần dùng prior phù hợp với tỷ lệ triển khai đã biết hoặc hiệu chỉnh xác suất trên dữ liệu validation đại diện.

### 3.3. Ưu điểm và giới hạn

**Ưu điểm**

- Ước lượng nhanh và tính toán đơn giản.
- Có thể hoạt động tốt với dữ liệu nhỏ khi giả định gần đúng.
- Tự nhiên xử lý prior lớp và cho xác suất hậu nghiệm.
- Không cần tối ưu lặp phức tạp như nhiều mô hình khác.

**Giới hạn**

- Giả định độc lập có điều kiện thường không đúng hoàn toàn; các đặc trưng tương quan có thể khiến cùng một tín hiệu bị tính lặp.
- Gaussian không phù hợp với mọi đặc trưng số, nhất là phân phối lệch mạnh hoặc nhiều ngoại lệ.
- Xác suất dự đoán có thể quá tự tin nếu giả định likelihood sai.
- Biến phân loại không thể được coi là Gaussian chỉ vì đã mã hóa thành số; cần dùng biến thể Naive Bayes phù hợp kiểu dữ liệu hoặc mã hóa/định nghĩa likelihood thích hợp.

## 4. Logistic Regression: mô hình phân biệt

### 4.1. Mô hình xác suất có điều kiện

Với nhãn nhị phân \(Y\in\{0,1\}\):

\[
P(Y=1\mid X=x)=
\frac{1}{1+\exp[-(\beta_0+\beta^\mathsf Tx)]}.
\]

Tương đương, log-odds tuyến tính:

\[
\log\frac{P(Y=1\mid x)}{1-P(Y=1\mid x)}
=\beta_0+\beta^\mathsf Tx.
\]

Hệ số \(\beta_j\) cho biết mức thay đổi log-odds theo một đơn vị của đặc trưng \(j\), khi giữ các đặc trưng khác không đổi. Diễn giải cần xét thang đo và các biến có tương quan; hệ số không tự chứng minh quan hệ nhân quả.

### 4.2. Hàm mất mát

Logistic Regression thường ước lượng hệ số bằng cách tối thiểu hóa negative log-likelihood, tương đương binary cross-entropy:

\[
\mathcal{L}(\beta)=
-\sum_{i=1}^{n}
\left[
y_i\log p_i+(1-y_i)\log(1-p_i)
\right],
\]

trong đó \(p_i=P(Y_i=1\mid x_i)\).

Có thể thêm regularization, chẳng hạn L2:

\[
\mathcal{L}_{\lambda}(\beta)=
\mathcal{L}(\beta)+
\frac{\lambda}{2}\sum_{j=1}^{p}\beta_j^2.
\]

Regularization làm giảm độ lớn hệ số để hạn chế quá khớp. Intercept thường không bị phạt. Mức phạt phải được chọn bằng validation hoặc cross-validation.

### 4.3. Ưu điểm và giới hạn

**Ưu điểm**

- Học trực tiếp ranh giới phân loại và xác suất có điều kiện.
- Không cần giả định phân phối Gaussian cho từng đặc trưng theo lớp.
- Có thể kết hợp regularization để kiểm soát độ phức tạp.
- Hệ số tương đối dễ diễn giải khi đặc trưng và cách mã hóa được thiết kế tốt.

**Giới hạn**

- Với dạng cơ bản, log-odds là tuyến tính theo đặc trưng; ranh giới có thể quá đơn giản nếu quan hệ phi tuyến.
- Cần tiền xử lý và mã hóa biến phù hợp.
- Có thể cần nhiều dữ liệu hơn một mô hình sinh đơn giản khi mô hình hóa xác suất có điều kiện phức tạp.
- Xác suất vẫn cần được kiểm tra calibration; việc mô hình trả về một con số trong [0,1] không tự bảo đảm con số đó được hiệu chỉnh tốt.

## 5. So sánh trực tiếp hai mô hình

| Tiêu chí | Gaussian Naive Bayes | Logistic Regression |
| --- | --- | --- |
| Loại mô hình | Sinh | Phân biệt |
| Học gì? | \(P(Y)\), \(P(X\mid Y)\) | \(P(Y\mid X)\) |
| Giả định chính | Độc lập có điều kiện; từng đặc trưng Gaussian theo lớp | Log-odds tuyến tính theo đặc trưng |
| Cách suy ra xác suất lớp | Định lý Bayes | Sigmoid/softmax trực tiếp |
| Tốc độ huấn luyện | Thường rất nhanh, ước lượng thống kê | Tối ưu lặp, phụ thuộc solver và dữ liệu |
| Dữ liệu nhỏ | Có thể tốt nếu giả định sinh gần đúng | Có thể cần regularization để ổn định |
| Đặc trưng tương quan | Có thể đếm lặp bằng chứng do giả định độc lập | Có thể xử lý tương quan nhưng hệ số dễ kém ổn định |
| Ranh giới quyết định | Có thể phi tuyến tùy phương sai theo lớp | Tuyến tính trong không gian đặc trưng ở dạng cơ bản |
| Sinh dữ liệu giả | Có mô hình \(P(X\mid Y)\) để lấy mẫu | Không mô hình hóa đầy đủ \(P(X)\) |
| Diễn giải | Prior và phân phối đặc trưng theo lớp | Hệ số log-odds có điều kiện |

Điểm cốt lõi: GaussianNB có cấu trúc giả định mạnh hơn về cách đặc trưng được tạo ra; Logistic Regression đặt giả định trực tiếp lên quan hệ giữa đặc trưng và xác suất nhãn. Nếu giả định của mô hình sinh gần đúng, nó có thể học hiệu quả với ít dữ liệu. Nếu giả định đó sai, mô hình phân biệt có thể dự đoán tốt hơn vì tập trung vào ranh giới cần cho nhiệm vụ. Đây là xu hướng có điều kiện, không phải định luật.

## 6. LDA và QDA: hai mô hình sinh khác

GaussianNB không phải đại diện duy nhất cho mô hình sinh. **Linear Discriminant Analysis (LDA)** và **Quadratic Discriminant Analysis (QDA)** cũng mô hình hóa phân phối đặc trưng theo lớp:

\[
X\mid Y=c\sim\mathcal{N}(\mu_c,\Sigma_c).
\]

- LDA giả định các lớp có chung ma trận hiệp phương sai \(\Sigma_c=\Sigma\), nên ranh giới quyết định tuyến tính.
- QDA cho phép mỗi lớp có ma trận hiệp phương sai riêng, nên ranh giới có thể bậc hai.

So với GaussianNB:

- GaussianNB giả định ma trận hiệp phương sai có dạng đường chéo, tức các đặc trưng độc lập có điều kiện.
- LDA cho phép tương quan giữa các đặc trưng nhưng dùng chung covariance giữa lớp.
- QDA cho phép covariance khác nhau theo lớp, cần ước lượng nhiều tham số hơn và thường cần nhiều dữ liệu hơn.

| Mô hình | Cấu trúc covariance | Dạng ranh giới thường gặp |
| --- | --- | --- |
| Gaussian Naive Bayes | Đường chéo riêng theo lớp | Có thể phi tuyến |
| LDA | Chung giữa các lớp | Tuyến tính |
| QDA | Riêng cho từng lớp | Bậc hai |
| Logistic Regression | Không mô hình hóa covariance của \(X\mid Y\) | Tuyến tính trong không gian đặc trưng |

LDA/QDA giúp thấy rằng “mô hình sinh” là một họ phương pháp chứ không đồng nghĩa với Naive Bayes.

## 7. Thiết kế phép so sánh công bằng

### 7.1. Giữ nguyên dữ liệu và cách chia

Để so sánh có ý nghĩa:

1. Xác định cùng một tập đặc trưng có sẵn tại thời điểm dự đoán.
2. Chia train/test một lần và dùng đúng các chỉ số mẫu đó cho cả hai mô hình.
3. Nếu dữ liệu mất cân bằng, dùng stratify khi chia ngẫu nhiên; nếu có nhóm hoặc thời gian, chia theo nhóm/thời gian để mô phỏng triển khai.
4. Fit mọi bước học từ dữ liệu (imputer, scaler, encoder, chọn đặc trưng) chỉ trên train.
5. Chọn siêu tham số bằng validation hoặc cross-validation, không chọn theo test cuối.
6. Đánh giá bằng cùng metric và cùng ngưỡng quyết định, hoặc báo rõ nếu mỗi mô hình dùng ngưỡng được chọn riêng trên validation.

Không nên cho một mô hình dùng thêm đặc trưng hoặc dùng test để chọn tham số trong khi mô hình kia không được làm như vậy.

### 7.2. Chuẩn bị dữ liệu cho ví dụ

GaussianNB và Logistic Regression trong ví dụ này dùng các đặc trưng số. Nếu có cột phân loại, cần mã hóa đúng. Ví dụ bên dưới tạo dữ liệu giả lập để minh họa quy trình:

~~~python
from sklearn.datasets import make_classification
from sklearn.model_selection import train_test_split

X, y = make_classification(
    n_samples=2000,
    n_features=10,
    n_informative=6,
    n_redundant=2,
    n_repeated=0,
    n_classes=2,
    weights=[0.70, 0.30],
    class_sep=0.8,
    random_state=42,
)

X_train, X_test, y_train, y_test = train_test_split(
    X,
    y,
    test_size=0.25,
    random_state=42,
    stratify=y,
)
~~~

Ví dụ cố ý có hai đặc trưng dư thừa được tạo từ các đặc trưng khác; điều này có thể làm giả định độc lập có điều kiện của GaussianNB kém phù hợp. Dữ liệu được sinh tự động không đại diện mọi bài toán gian lận; nó chỉ giúp minh họa phép so sánh trên cùng đầu vào.

### 7.3. Huấn luyện cả hai mô hình

~~~python
from sklearn.naive_bayes import GaussianNB
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

generative_model = make_pipeline(
    StandardScaler(),
    GaussianNB(var_smoothing=1e-9),
)

discriminative_model = make_pipeline(
    StandardScaler(),
    LogisticRegression(
        C=1.0,
        max_iter=1000,
        solver="lbfgs",
    ),
)

generative_model.fit(X_train, y_train)
discriminative_model.fit(X_train, y_train)
~~~

GaussianNB ước lượng prior, trung bình và phương sai theo lớp. Logistic Regression học hệ số bằng cách tối ưu log-loss. Cả hai pipeline đều fit `StandardScaler` chỉ trên train, nên so sánh dùng cùng cách biến đổi và không làm rò rỉ thống kê từ test. Phép biến đổi affine riêng từng cột giữ dạng Gaussian và giả định độc lập có điều kiện của GaussianNB về mặt lý thuyết; tham số làm trơn phương sai có thể khiến kết quả số thay đổi rất nhỏ.

### 7.4. Đánh giá bằng cùng metric

~~~python
from sklearn.metrics import (
    accuracy_score,
    balanced_accuracy_score,
    average_precision_score,
    log_loss,
    roc_auc_score,
    confusion_matrix,
)

models = {
    "GaussianNB": generative_model,
    "LogisticRegression": discriminative_model,
}

for name, model in models.items():
    prediction = model.predict(X_test)
    probabilities = model.predict_proba(X_test)[:, 1]

    print(f"\n{name}")
    print("Accuracy:", accuracy_score(y_test, prediction))
    print("Balanced accuracy:",
          balanced_accuracy_score(y_test, prediction))
    print("PR-AUC / Average precision:",
          average_precision_score(y_test, probabilities))
    print("Log-loss:", log_loss(y_test, model.predict_proba(X_test)))
    print("ROC-AUC:", roc_auc_score(y_test, probabilities))
    print("Confusion matrix:\n", confusion_matrix(y_test, prediction))
~~~

Không có kết quả số cố định được khẳng định trước. Hãy chạy cùng mã trên dữ liệu của mình và đọc metric theo mục tiêu nghiệp vụ. Nếu lớp gian lận hiếm, accuracy có thể cao ngay cả khi mô hình bỏ sót hầu hết giao dịch gian lận; balanced accuracy, precision, recall, PR-AUC và chi phí sai lầm thường hữu ích hơn.

## 8. Đọc kết quả: nhãn đúng và xác suất tốt là hai việc khác nhau

### 8.1. Accuracy và confusion matrix

Với phân loại nhị phân:

- True Positive (TP): gian lận được dự đoán là gian lận.
- False Positive (FP): giao dịch hợp lệ bị gắn cờ gian lận.
- True Negative (TN): giao dịch hợp lệ được nhận diện đúng.
- False Negative (FN): gian lận bị bỏ sót.

Accuracy:

\[
\text{Accuracy}=\frac{TP+TN}{TP+TN+FP+FN}.
\]

Precision và recall cho lớp dương:

\[
\text{Precision}=\frac{TP}{TP+FP},
\qquad
\text{Recall}=\frac{TP}{TP+FN}.
\]

Ngưỡng mặc định 0,5 không nhất thiết phù hợp với bài toán gian lận. Nếu chi phí bỏ sót lớn, có thể chọn ngưỡng thấp hơn; nếu chi phí điều tra nhầm cao, có thể cần ngưỡng cao hơn. Ngưỡng phải được chọn bằng validation theo chi phí hoặc mục tiêu đã xác định.

### 8.2. Log-loss đánh giá chất lượng xác suất

Với nhãn nhị phân:

\[
\text{LogLoss}=
-\frac{1}{n}\sum_{i=1}^{n}
\left[y_i\log p_i+(1-y_i)\log(1-p_i)\right].
\]

Log-loss phạt mạnh các dự đoán tự tin nhưng sai. Hai mô hình có thể có accuracy giống nhau nhưng log-loss khác đáng kể vì chất lượng xác suất khác nhau.

### 8.3. ROC-AUC và PR-AUC

ROC-AUC đo khả năng xếp hạng mẫu dương cao hơn mẫu âm trên nhiều ngưỡng. Với dữ liệu mất cân bằng mạnh, PR-AUC (diện tích dưới Precision–Recall curve) thường cung cấp góc nhìn trực tiếp hơn về precision và recall của lớp hiếm. Cần báo rõ cách tính PR-AUC và tỷ lệ lớp dương của tập đánh giá.

### 8.4. Calibration — xác suất có đáng tin không?

Một mô hình được hiệu chỉnh tốt có tính chất gần đúng: trong các dự đoán khoảng 0,8, khoảng 80% mẫu thực sự thuộc lớp dương. Có thể dùng reliability diagram và Brier score để kiểm tra.

~~~python
from sklearn.calibration import calibration_curve
from sklearn.metrics import brier_score_loss
import matplotlib.pyplot as plt

for name, model in models.items():
    probabilities = model.predict_proba(X_test)[:, 1]
    observed_rate, predicted_rate = calibration_curve(
        y_test,
        probabilities,
        n_bins=10,
        strategy="quantile",
    )
    plt.plot(predicted_rate, observed_rate, marker="o", label=name)
    print(name, "Brier score:",
          brier_score_loss(y_test, probabilities))

plt.plot([0, 1], [0, 1], linestyle="--", label="Perfect calibration")
plt.xlabel("Xác suất dự đoán trung bình")
plt.ylabel("Tỷ lệ dương quan sát")
plt.legend()
plt.show()
~~~

Trong ứng dụng thực tế, nên vẽ cả hai đường trên cùng một biểu đồ riêng và kiểm tra số mẫu trong từng bin. Brier score càng thấp càng tốt, nhưng chịu ảnh hưởng cả khả năng phân biệt lẫn calibration. Nếu cần hiệu chỉnh xác suất bằng Platt scaling hoặc isotonic regression, hãy fit calibrator trên dữ liệu validation phù hợp, không fit trên test.

GaussianNB đôi khi tạo xác suất quá cực đoan khi các đặc trưng tương quan hoặc likelihood Gaussian sai. Logistic Regression cũng có thể chưa hiệu chỉnh tốt khi mô hình sai dạng, dữ liệu lệch phân phối hoặc regularization mạnh. Không nên mặc định một loại mô hình luôn cho xác suất đáng tin hơn.

## 9. Vì sao kết quả hai mô hình có thể khác nhau?

### 9.1. Khi giả định của mô hình sinh gần đúng

Nếu đặc trưng trong từng lớp gần Gaussian và tương đối độc lập có điều kiện, GaussianNB có thể ước lượng tốt với ít tham số. Điều này có thể hữu ích khi dữ liệu train hạn chế. Tuy nhiên, “ít tham số” không đồng nghĩa luôn có hiệu năng cao: nếu giả định sai, sai lệch mô hình có thể lớn.

### 9.2. Khi đặc trưng tương quan

Giả sử `amount` và `amount_log` cùng mang gần như một thông tin. GaussianNB nhân hai likelihood như thể chúng cung cấp bằng chứng độc lập. Khi thực tế chúng tương quan mạnh, mô hình có thể tính cùng một tín hiệu nhiều lần và trở nên quá tự tin.

Logistic Regression không cần giả định các đặc trưng độc lập. Tuy nhiên, các cột tương quan có thể làm hệ số riêng lẻ kém ổn định; regularization L2 thường giúp kiểm soát điều này. Nếu mục tiêu là diễn giải hệ số, cần xem xét đa cộng tuyến và cách xây dựng đặc trưng.

### 9.3. Khi ranh giới phi tuyến

Logistic Regression cơ bản tạo ranh giới tuyến tính trong không gian đặc trưng:

\[
\beta_0+\beta^\mathsf Tx=0.
\]

GaussianNB có thể tạo ranh giới phi tuyến nếu phương sai đặc trưng khác nhau giữa các lớp. Nhưng không nên xem đó là bảo đảm nó mô tả đúng mọi dạng phi tuyến.

Có thể thêm đặc trưng tương tác, đa thức hoặc biến đổi miền vào Logistic Regression; khi đó vẫn là mô hình phân biệt, tuyến tính theo các hệ số của bộ đặc trưng mở rộng. Cần chọn mức phức tạp bằng validation.

### 9.4. Kích thước dữ liệu và bias–variance

Mô hình sinh với giả định mạnh có thể có phương sai ước lượng thấp hơn trong mẫu nhỏ, nhưng có nguy cơ bias cao nếu giả định không đúng. Mô hình phân biệt thường tập trung tốt hơn vào ranh giới dự đoán khi có đủ dữ liệu, nhưng cần ước lượng quan hệ có điều kiện và có thể quá khớp nếu đặc trưng nhiều hoặc mẫu ít.

Không thể kết luận chỉ dựa vào số mẫu. Hãy dùng learning curve hoặc cross-validation để xem hiệu năng thay đổi theo kích thước train.

## 10. Chọn mô hình theo mục tiêu

| Tình huống | Mô hình có thể thử trước | Lý do và điều cần kiểm tra |
| --- | --- | --- |
| Tập dữ liệu nhỏ, đặc trưng gần độc lập có điều kiện và gần Gaussian | GaussianNB | Ít tham số; kiểm tra giả định và calibration |
| Cần baseline xác suất có điều kiện, ranh giới gần tuyến tính | Logistic Regression | Dễ huấn luyện, regularization và diễn giải hệ số |
| Đặc trưng Gaussian có tương quan, covariance gần giống giữa lớp | LDA | Mô hình hóa covariance chung |
| Covariance khác nhau rõ giữa lớp và có đủ dữ liệu | QDA | Ranh giới bậc hai linh hoạt hơn, nhưng cần nhiều tham số |
| Dữ liệu có tương tác/phi tuyến | Logistic Regression với feature engineering hoặc mô hình khác | Kiểm tra mức tăng hiệu năng và quá khớp |
| Cần mô hình hóa/sinh \(X\) theo lớp | Mô hình sinh | Có thể mô phỏng dữ liệu và phân tích likelihood |

Quy trình lựa chọn:

1. Bắt đầu với baseline đơn giản.
2. Xác định loại xác suất hoặc ranh giới cần học.
3. Kiểm tra giả định quan trọng của từng mô hình.
4. Chọn siêu tham số bằng cross-validation.
5. So sánh metric phù hợp với chi phí lỗi và mục tiêu xác suất.
6. Kiểm tra calibration, phân tích lỗi và hiệu năng theo nhóm.
7. Đánh giá cuối trên test chưa dùng để chọn mô hình.

## 11. Bài tập tự luyện

Hãy giải trước khi xem phần tự đối chiếu.

### Bài 1 — Nhận diện loại mô hình

Một mô hình ước lượng \(P(Y)\) và \(P(X\mid Y)\), sau đó dùng định lý Bayes để tính \(P(Y\mid X)\).

a. Đây là mô hình sinh hay phân biệt?

b. Hai thành phần xác suất được dùng để làm gì?

c. Một mô hình học trực tiếp \(P(Y\mid X)\) thuộc loại nào?

### Bài 2 — Áp dụng định lý Bayes

Một bộ lọc thư rác có:

\[
P(\text{spam})=0{,}2,\quad
P(\text{ham})=0{,}8.
\]

Với một từ khóa \(w\):

\[
P(w\mid\text{spam})=0{,}7,\quad
P(w\mid\text{ham})=0{,}1.
\]

a. Tính \(P(w)\).

b. Tính \(P(\text{spam}\mid w)\).

c. Giải thích vì sao posterior khác prior.

### Bài 3 — Giả định Naive Bayes

Hai đặc trưng `amount` và `amount_log` có tương quan rất cao trong từng lớp.

a. Giả định nào của GaussianNB có thể bị vi phạm?

b. Điều gì có thể xảy ra với xác suất dự đoán?

c. Logistic Regression có giả định độc lập có điều kiện này không?

### Bài 4 — Hàm Logistic

Một Logistic Regression có logit \(z=-1\).

a. Tính gần đúng \(P(Y=1\mid x)=\sigma(-1)\).

b. Nếu ngưỡng phân loại là 0,5, mô hình dự đoán lớp nào?

c. Vì sao ngưỡng 0,5 có thể không phù hợp với phát hiện gian lận?

### Bài 5 — Thiết kế phép so sánh

Bạn cần so sánh GaussianNB và Logistic Regression trên cùng dữ liệu.

a. Nêu bốn điều kiện cần giữ giống nhau để so sánh công bằng.

b. Vì sao scaler phải fit trên train?

c. Nêu ít nhất ba metric nên báo cáo khi dữ liệu mất cân bằng.

### Bài 6 — Chọn mô hình

Một bộ dữ liệu có 10.000 mẫu, nhiều đặc trưng tương quan và ranh giới lớp gần tuyến tính.

a. Vì sao Logistic Regression là baseline hợp lý?

b. GaussianNB có thể gặp vấn đề gì?

c. Nêu hai phép kiểm tra trước khi kết luận mô hình nào tốt hơn.

### Gợi ý tự đối chiếu

**Bài 1.** a. Mô hình sinh. b. \(P(Y)\) là prior của lớp; \(P(X\mid Y)\) mô tả dữ liệu đặc trưng theo lớp. c. Mô hình phân biệt.

**Bài 2.** a. \(P(w)=0,7\times0,2+0,1\times0,8=0,22\). b. \(P(\text{spam}\mid w)=0,14/0,22\approx0,6364\). c. Từ khóa xuất hiện thường xuyên hơn trong spam nên bằng chứng likelihood làm tăng xác suất spam từ prior 0,2 lên posterior khoảng 0,6364.

**Bài 3.** a. Độc lập có điều kiện giữa các đặc trưng khi đã biết lớp. b. Mô hình có thể tính lặp bằng chứng tương quan và cho xác suất quá tự tin. c. Không; Logistic Regression học \(P(Y\mid X)\), dù đa cộng tuyến vẫn có thể làm hệ số kém ổn định.

**Bài 4.** a. \(\sigma(-1)=1/(1+e)\approx0,2689\). b. Lớp 0 vì xác suất nhỏ hơn 0,5. c. Chi phí bỏ sót và cảnh báo nhầm có thể khác nhau; ngưỡng cần chọn theo validation và mục tiêu nghiệp vụ.

**Bài 5.** a. Cùng mẫu train/test, cùng đặc trưng, cùng nhãn và cùng quy trình đánh giá/metric. b. Nếu fit trên cả test, thống kê của test đã ảnh hưởng phép biến đổi và gây leakage. c. Balanced accuracy, precision, recall, F1, PR-AUC, log-loss hoặc confusion matrix.

**Bài 6.** a. Mô hình tuyến tính theo log-odds phù hợp với ranh giới gần tuyến tính; regularization giúp kiểm soát hệ số. b. GaussianNB giả định đặc trưng độc lập có điều kiện, có thể đếm lặp tín hiệu do tương quan. c. So sánh cross-validation và test độc lập; kiểm tra log-loss/calibration, metric theo lớp và learning curve.

## Tổng kết

Mô hình sinh học \(P(Y)\) và \(P(X\mid Y)\), sau đó dùng Bayes để suy ra \(P(Y\mid X)\). Mô hình phân biệt học trực tiếp xác suất nhãn theo đặc trưng hoặc ranh giới phân lớp. Gaussian Naive Bayes là mô hình sinh với giả định độc lập có điều kiện và Gaussian theo từng đặc trưng; Logistic Regression là mô hình phân biệt với log-odds tuyến tính. LDA và QDA là các mô hình sinh khác với giả định covariance khác nhau. Muốn so sánh công bằng, cần giữ cùng dữ liệu, split, đặc trưng và quy trình chọn tham số; đánh giá cả chất lượng nhãn, xác suất, calibration và sai số theo lớp. Lựa chọn cuối cùng phải dựa trên giả định phù hợp, chi phí lỗi và khả năng khái quát hóa trên dữ liệu chưa dùng để huấn luyện.
