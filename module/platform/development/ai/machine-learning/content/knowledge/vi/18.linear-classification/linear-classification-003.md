# Huấn luyện bằng log loss và regularization

Một mô hình phân loại tuyến tính tạo điểm số từ các đặc trưng rồi chuyển điểm số đó thành xác suất hoặc quyết định lớp. Để học được các hệ số từ dữ liệu, ta cần một **hàm mất mát (loss function)** đo mức độ dự đoán sai. Với Logistic Regression, hàm mất mát phổ biến là **log loss**; để hạn chế mô hình quá khớp, ta thêm **regularization** vào mục tiêu tối ưu.

Trong module **AI_MACHINE_LEARNING**, phân loại tuyến tính giúp chuyển bài toán thực tế thành mô hình dự đoán có thể huấn luyện, so sánh và phân tích sai số. Bài này giải thích cách log loss xuất phát từ likelihood Bernoulli, cách gradient cập nhật hệ số, tác động của L1/L2, cách chọn cường độ regularization và cách triển khai bằng scikit-learn mà không rò rỉ dữ liệu.

Sau bài học, bạn có thể:

- Diễn giải điểm tuyến tính, sigmoid và xác suất dự đoán của Logistic Regression.
- Suy ra log loss từ likelihood Bernoulli và hiểu vì sao phạt mạnh những dự đoán tự tin nhưng sai.
- Viết hàm mục tiêu có regularization L1 hoặc L2 và giải thích vai trò của tham số điều chuẩn.
- Hiểu ảnh hưởng của chuẩn hóa, đặc trưng tương quan, mất cân bằng lớp và ngưỡng phân loại.
- Huấn luyện, đánh giá và tìm siêu tham số bằng pipeline và cross-validation.
- Phân biệt chất lượng xếp hạng, chất lượng xác suất và quyết định theo ngưỡng.

## 1. Mô hình phân loại tuyến tính

Giả sử mỗi ví dụ có vector đặc trưng \(\mathbf{x}=(x_1,\ldots,x_p)\), nhãn nhị phân \(y\in\{0,1\}\). Ta xây dựng một điểm số tuyến tính:

\[
z=\beta_0+\sum_{j=1}^{p}\beta_jx_j
=\beta_0+\boldsymbol{\beta}^{T}\mathbf{x}.
\]

Trong đó:

- \(\beta_0\) là hệ số chặn (intercept).
- \(\beta_j\) là hệ số của đặc trưng \(x_j\).
- Dấu và độ lớn của hệ số mô tả hướng và mức thay đổi của **log-odds** khi đặc trưng thay đổi một đơn vị, nếu giữ các đặc trưng khác cố định.

Điểm số \(z\) có thể nhận mọi giá trị thực, nên chưa phải xác suất. Logistic Regression dùng hàm sigmoid:

\[
\sigma(z)=\frac{1}{1+e^{-z}},
\qquad
p=P(y=1\mid\mathbf{x})=\sigma(z).
\]

Xác suất lớp 0 là \(1-p\). Vì sigmoid luôn nằm trong khoảng (0,1), mô hình tạo ra xác suất có thể diễn giải được.

### 1.1. Từ log-odds đến xác suất

Từ công thức sigmoid:

\[
\frac{p}{1-p}=e^z
\quad\Longrightarrow\quad
\log\frac{p}{1-p}=z.
\]

Vế trái là **log-odds**. Do đó Logistic Regression giả định log-odds là hàm tuyến tính của đặc trưng:

\[
\log\frac{P(y=1\mid\mathbf{x})}
{1-P(y=1\mid\mathbf{x})}
=\beta_0+\boldsymbol{\beta}^{T}\mathbf{x}.
\]

Điều này không có nghĩa ranh giới quyết định trong mọi không gian đặc trưng đều là đường thẳng ban đầu: nếu ta tạo thêm đặc trưng phi tuyến như \(x_1^2\), tích \(x_1x_2\), hoặc spline trước mô hình, ranh giới trong không gian gốc có thể cong. Tuy nhiên, mô hình vẫn tuyến tính theo các cột đầu vào sau biến đổi.

### 1.2. Quyết định lớp và ngưỡng

Mặc định thường gặp là:

\[
\hat y=
\begin{cases}
1 & \text{nếu }p\ge0.5,\\
0 & \text{nếu }p<0.5.
\end{cases}
\]

Ngưỡng 0,5 là một quy ước quyết định, **không phải một phần bắt buộc của quá trình ước lượng hệ số**. Khi chi phí bỏ sót lớp dương lớn hơn chi phí báo động giả, ngưỡng phù hợp có thể thấp hơn 0,5. Ngưỡng cần được chọn theo yêu cầu nghiệp vụ trên validation, không điều chỉnh theo test cuối.

## 2. Log loss xuất phát từ likelihood Bernoulli

Với một quan sát \(i\), mô hình dự đoán xác suất \(p_i=P(y_i=1\mid\mathbf{x}_i)\). Giả định nhãn theo phân phối Bernoulli:

\[
P(y_i\mid\mathbf{x}_i)
=p_i^{y_i}(1-p_i)^{1-y_i}.
\]

Nếu các quan sát độc lập có điều kiện theo đặc trưng và tham số, likelihood của toàn bộ dữ liệu là:

\[
L(\boldsymbol{\beta})
=\prod_{i=1}^{n}p_i^{y_i}(1-p_i)^{1-y_i}.
\]

Lấy log:

\[
\ell(\boldsymbol{\beta})
=\sum_{i=1}^{n}
\left[y_i\log p_i+(1-y_i)\log(1-p_i)\right].
\]

Ước lượng maximum likelihood tìm hệ số làm log-likelihood lớn nhất. Tương đương, ta tối thiểu hóa **negative log-likelihood**:

\[
J_{\mathrm{log}}(\boldsymbol{\beta})
=-\frac{1}{n}\ell(\boldsymbol{\beta})
=-\frac{1}{n}\sum_{i=1}^{n}
\left[y_i\log p_i+(1-y_i)\log(1-p_i)\right].
\]

Đây là **binary log loss**, còn gọi là binary cross-entropy. Chia cho \(n\) giúp biểu diễn loss trung bình trên mỗi quan sát; một số thư viện quy ước phần regularization và loss theo cách chuẩn hóa khác, vì vậy không nên so sánh trực tiếp giá trị tham số phạt giữa các thư viện nếu chưa kiểm tra định nghĩa mục tiêu.

### 2.1. Vì sao log loss phạt dự đoán tự tin nhưng sai?

Xét một quan sát có nhãn \(y=1\):

\[
L_{\mathrm{log}}=-\log(p).
\]

- Nếu \(p=0.9\), loss nhỏ vì mô hình đặt xác suất cao cho lớp đúng.
- Nếu \(p=0.5\), loss bằng \(-\log(0.5)\approx0.693\).
- Nếu \(p=0.01\), loss lớn vì mô hình gần như chắc chắn vào lớp sai.

Với \(y=0\), loss là \(-\log(1-p)\), nên dự đoán \(p\) gần 1 cũng bị phạt mạnh.

| Nhãn thật | Xác suất dự đoán lớp 1 | Log loss |
| ---: | ---: | ---: |
| 1 | 0,90 | \(-\log(0,90)\approx0,105\) |
| 1 | 0,50 | \(-\log(0,50)\approx0,693\) |
| 1 | 0,01 | \(-\log(0,01)\approx4,605\) |
| 0 | 0,10 | \(-\log(0,90)\approx0,105\) |
| 0 | 0,50 | \(-\log(0,50)\approx0,693\) |
| 0 | 0,99 | \(-\log(0,01)\approx4,605\) |

Log loss đánh giá **xác suất**, không chỉ đánh giá nhãn sau khi áp ngưỡng. Một mô hình có accuracy khá nhưng thường xuyên đưa ra xác suất quá tự tin và sai có thể có log loss kém.

### 2.2. Dạng loss theo điểm số tuyến tính

Với \(p_i=\sigma(z_i)\), có thể viết loss cho một quan sát:

\[
L_i=\log(1+e^{z_i})-y_i z_i.
\]

Dạng này thường thuận tiện hơn khi tối ưu vì không cần tính riêng \(\log p_i\) và \(\log(1-p_i)\). Trong code số học, nên dùng hàm ổn định như `logaddexp` thay vì tính \(e^{z_i}\) trực tiếp khi \(z_i\) rất lớn.

### 2.3. Ví dụ tính log loss bằng tay

Một mô hình dự đoán cho 4 quan sát:

| Quan sát | Nhãn thật \(y\) | \(p=P(y=1\mid x)\) |
| --- | ---: | ---: |
| A | 1 | 0,8 |
| B | 0 | 0,2 |
| C | 1 | 0,4 |
| D | 0 | 0,7 |

Tổng loss:

\[
-\left[\log(0.8)+\log(0.8)+\log(0.4)+\log(0.3)\right].
\]

Loss trung bình:

\[
J_{\mathrm{log}}
\approx\frac{0.223+0.223+0.916+1.204}{4}
\approx0.642.
\]

Quan sát D bị phạt mạnh vì nhãn là 0 nhưng mô hình dự đoán xác suất lớp 1 bằng 0,7. Quan sát C cũng chưa tốt vì nhãn là 1 nhưng xác suất chỉ 0,4. Ví dụ cho thấy log loss xem xét **mức độ tự tin** chứ không chỉ việc dự đoán đúng hay sai.

### 2.4. Mở rộng cho nhiều lớp: softmax cross-entropy

Với \(K\) lớp, mô hình tạo một điểm số \(z_k\) cho mỗi lớp. Hàm softmax chuyển các điểm số thành phân phối xác suất:

\[
p_k=\frac{e^{z_k}}{\sum_{r=1}^{K}e^{z_r}},
\qquad \sum_{k=1}^{K}p_k=1.
\]

Nếu nhãn được biểu diễn one-hot \(y_k\in\{0,1\}\), cross-entropy cho một quan sát là:

\[
L=-\sum_{k=1}^{K}y_k\log p_k.
\]

Vì chỉ lớp đúng có \(y_k=1\), loss bằng âm log xác suất mà mô hình gán cho lớp đúng. Binary log loss là trường hợp đặc biệt với hai lớp. Regularization L1/L2 có thể áp dụng lên các vector hệ số của các lớp; cách tổng hợp hệ số để diễn giải hay chọn biến cần phù hợp với cấu trúc đa lớp của estimator.

## 3. Tối ưu log loss bằng gradient

Để tìm hệ số, ta tối thiểu hóa loss. Với \(p_i=\sigma(z_i)\), đạo hàm của log loss theo điểm số là:

\[
\frac{\partial J_{\mathrm{log}}}{\partial z_i}
=\frac{p_i-y_i}{n}.
\]

Vì \(z_i=\beta_0+\sum_j\beta_jx_{ij}\), theo quy tắc dây chuyền:

\[
\frac{\partial J_{\mathrm{log}}}{\partial\beta_j}
=\frac{1}{n}\sum_{i=1}^{n}(p_i-y_i)x_{ij}.
\]

Với intercept:

\[
\frac{\partial J_{\mathrm{log}}}{\partial\beta_0}
=\frac{1}{n}\sum_{i=1}^{n}(p_i-y_i).
\]

Trực giác:

- Nếu \(p_i>y_i\), mô hình dự đoán xác suất lớp 1 cao hơn nhãn thực; gradient góp phần kéo điểm số xuống.
- Nếu \(p_i<y_i\), gradient góp phần kéo điểm số lên.
- Đặc trưng có độ lớn lớn có thể tạo gradient lớn, một lý do nữa khiến scale quan trọng khi tối ưu.

Một bước gradient descent đơn giản:

\[
\boldsymbol{\beta}^{(t+1)}
=\boldsymbol{\beta}^{(t)}
-\eta\nabla_{\boldsymbol{\beta}}J,
\]

trong đó \(\eta>0\) là learning rate. Logistic Regression thực tế có thể dùng các solver tối ưu như LBFGS, Newton-CG, SAG hoặc SAGA; không nhất thiết phải tự cài gradient descent thủ công.

### 3.1. Vì sao không nên tối ưu accuracy trực tiếp?

Accuracy là hàm rời rạc theo quyết định ngưỡng. Khi xác suất thay đổi từ 0,51 lên 0,99, nhãn dự đoán vẫn là 1; accuracy không phản ánh mức cải thiện độ tự tin. Log loss thay đổi liên tục theo xác suất và có gradient hữu ích cho tối ưu.

Accuracy vẫn là metric có ích khi quyết định cuối quan tâm tỷ lệ dự đoán đúng, nhưng thường không phải loss thuận tiện để học hệ số bằng gradient.

### 3.2. Tính toán ổn định số

Nếu tính sigmoid trực tiếp với \(|z|\) rất lớn, \(e^{-z}\) hoặc \(e^z\) có thể tràn/thiếu số. Khi triển khai, nên dùng hàm loss ổn định hoặc thư viện đã xử lý số học. Với xác suất đã tính, có thể clipping trước log để tránh \(\log(0)\), nhưng clipping là biện pháp bảo vệ tính toán; không được diễn giải nó như thay đổi mô hình xác suất.

## 4. Regularization: thêm hình phạt vào mục tiêu

Nếu chỉ tối thiểu hóa log loss trên train, mô hình có thể dùng hệ số rất lớn để khớp nhiễu, đặc biệt khi có nhiều đặc trưng hoặc biến tương quan. Regularization thêm hình phạt vào hàm mục tiêu:

\[
J(\boldsymbol{\beta})
=J_{\mathrm{log}}(\boldsymbol{\beta})
+\lambda\,\Omega(\boldsymbol{\beta}).
\]

Trong đó \(\lambda\ge0\) điều khiển cường độ regularization. Khi \(\lambda=0\), ta trở về mục tiêu maximum likelihood không phạt. Khi tăng \(\lambda\), hệ số bị kiểm soát mạnh hơn; nếu quá lớn, mô hình có thể underfit.

Regularization tạo sự đánh đổi bias–variance: giảm độ nhạy với dữ liệu huấn luyện và thường cải thiện khái quát hóa, nhưng phạt quá mạnh có thể làm mô hình quá đơn giản.

### 4.1. L2 regularization (Ridge penalty)

L2 dùng tổng bình phương hệ số:

\[
\Omega_{L2}(\boldsymbol{\beta})
=\frac{1}{2}\sum_{j=1}^{p}\beta_j^2.
\]

Mục tiêu:

\[
J_{L2}
=J_{\mathrm{log}}
+\frac{\lambda}{2}\sum_{j=1}^{p}\beta_j^2.
\]

Đạo hàm theo hệ số \(j\):

\[
\frac{\partial J_{L2}}{\partial\beta_j}
=\frac{1}{n}\sum_{i=1}^{n}(p_i-y_i)x_{ij}
+\lambda\beta_j.
\]

L2 kéo hệ số về gần 0 một cách liên tục, thường không làm hệ số chính xác bằng 0. Nó hữu ích khi nhiều đặc trưng cùng mang tín hiệu hoặc tương quan cao và ta muốn hệ số bớt cực đoan.

### 4.2. L1 regularization (Lasso penalty)

L1 dùng tổng trị tuyệt đối:

\[
\Omega_{L1}(\boldsymbol{\beta})
=\sum_{j=1}^{p}|\beta_j|.
\]

Mục tiêu:

\[
J_{L1}
=J_{\mathrm{log}}+\lambda\sum_{j=1}^{p}|\beta_j|.
\]

L1 có thể đưa một số hệ số về **đúng 0**, nhờ đó vừa regularize vừa tạo tập đặc trưng thưa. Tại \(\beta_j=0\), trị tuyệt đối không khả vi theo nghĩa thông thường; các thuật toán dùng subgradient hoặc phương pháp tối ưu phù hợp với bài toán L1.

L1 có thể hữu ích khi số đặc trưng lớn và kỳ vọng chỉ một phần nhỏ mang tín hiệu. Tuy nhiên, khi nhiều biến tương quan mạnh, L1 có thể chọn một biến bất kỳ trong nhóm và lựa chọn thay đổi giữa các mẫu.

### 4.3. So sánh L1 và L2

| Thuộc tính | L1 | L2 |
| --- | --- | --- |
| Hình phạt | Tổng trị tuyệt đối | Tổng bình phương |
| Hệ số bằng 0 | Có thể tạo nhiều hệ số đúng 0 | Thường chỉ co nhỏ, không bằng 0 |
| Tác dụng | Regularization và selection thưa | Regularization, giảm hệ số cực đoan |
| Biến tương quan | Có thể chọn một vài biến không ổn định | Thường chia sẻ hệ số trong nhóm |
| Khi cân nhắc | Muốn mô hình gọn, có lý do chọn biến | Muốn hệ số ổn định khi nhiều biến cùng có tín hiệu |

Không có quy tắc rằng L1 luôn tốt hơn L2 hoặc ngược lại. Cần so sánh bằng cross-validation phù hợp với cách triển khai.

### 4.4. Elastic Net

Elastic Net kết hợp L1 và L2:

\[
\Omega_{\mathrm{EN}}(\boldsymbol{\beta})
=\rho\|\boldsymbol{\beta}\|_1
+\frac{1-\rho}{2}\|\boldsymbol{\beta}\|_2^2,
\quad 0\le\rho\le1.
\]

Nó có thể tạo nghiệm thưa như L1, đồng thời thêm thành phần L2 để giảm một số bất ổn khi biến tương quan. \(\rho=1\) tương ứng L1; \(\rho=0\) tương ứng L2 theo dạng công thức này.

## 5. Thang đo đặc trưng và intercept

Regularization phạt hệ số, nên thang đo đặc trưng ảnh hưởng mức phạt tương đối. Nếu một cột đo số phiên trong khoảng 0–500 và một cột là tỷ lệ 0–1, hệ số cần thiết cho cùng mức thay đổi dự đoán sẽ khác nhau.

Với dữ liệu số, thường dùng chuẩn hóa:

\[
x'_{ij}=\frac{x_{ij}-\mu_j}{s_j},
\]

trong đó \(\mu_j\) và \(s_j\) được ước lượng **chỉ từ tập train**. Sau đó dùng đúng tham số này để biến đổi validation/test và dữ liệu mới.

Các lưu ý:

- Fit scaler trước khi regularization nhưng đặt scaler trong pipeline để tránh leakage.
- Không chuẩn hóa ID hoặc biến danh mục theo cách xem mã số là đại lượng liên tục.
- One-hot encoding biến category thành cột nhị phân; xem xét category hiếm và cách mã hóa tham chiếu.
- Nếu đặc trưng có đuôi dài, cân nhắc biến đổi phù hợp trước scaling.
- Với đặc trưng thưa, scaler cần cấu hình phù hợp để không làm mất tính sparse hoặc tăng chi phí bộ nhớ.

Trong các công thức ở bài này, intercept \(\beta_0\) được tách riêng và không nằm trong tổng phạt. Một số thư viện có quy tắc triển khai riêng cho intercept; hãy đọc tài liệu estimator đang dùng thay vì giả định mọi solver đều xử lý giống nhau.

## 6. Tham số regularization trong scikit-learn

Trong `sklearn.linear_model.LogisticRegression`, tham số `C` biểu diễn **nghịch đảo cường độ regularization** theo quy ước API:

- `C` nhỏ → regularization mạnh hơn.
- `C` lớn → regularization yếu hơn.
- `C` rất lớn → gần với mô hình ít bị regularize hơn, nhưng không nên mặc định là tốt.

Do cách chuẩn hóa loss và quy ước tối ưu có thể khác giữa thư viện, không đồng nhất số `C` trực tiếp với \(\lambda\) trong mọi công thức. Hãy hiểu chiều tác động và tìm `C` bằng validation/CV.

Về solver, các cấu hình thường gặp trong scikit-learn:

| Solver | Penalty thường hỗ trợ | Ghi chú |
| --- | --- | --- |
| `lbfgs` | L2 hoặc không phạt theo API/phiên bản | Lựa chọn phổ biến cho L2 |
| `liblinear` | L1, L2 | Hỗ trợ bài toán nhị phân; cách xử lý intercept có chi tiết riêng |
| `saga` | L1, L2, Elastic Net | Hữu ích với dữ liệu lớn/thưa và penalty khác nhau |
| `newton-cg`, `newton-cholesky` | L2 hoặc không phạt theo cấu hình | Có thể hiệu quả trong điều kiện phù hợp |

API có thể thay đổi theo phiên bản scikit-learn; kiểm tra tài liệu của phiên bản môi trường. Tham số `penalty` đang được chuyển đổi trong một số phiên bản mới, vì vậy không nên sao chép cấu hình mà không xác minh.

## 7. Ví dụ thực hành: huấn luyện Logistic Regression với log loss và regularization

Giả sử cần dự đoán một học viên có hoàn thành hoạt động trong tuần tới hay không. Bảng snapshot đã được tạo đúng thời điểm dự đoán, với các đặc trưng như số phiên gần đây, số ngày hoạt động, số ngày từ lần nộp cuối và tỷ lệ nộp bài. Nhãn `completed_next_week` chỉ được tạo sau khi cửa sổ theo dõi đã kết thúc.

Đoạn code dùng dữ liệu giả lập để minh họa quy trình đầy đủ. Trong dự án thực tế, thay dữ liệu mô phỏng bằng snapshot đã kiểm tra point-in-time.

### 7.1. Tạo dữ liệu minh họa và chia tập

```python
import numpy as np
import pandas as pd

from sklearn.datasets import make_classification
from sklearn.model_selection import train_test_split

X_array, y = make_classification(
    n_samples=2000,
    n_features=8,
    n_informative=4,
    n_redundant=2,
    n_repeated=0,
    n_classes=2,
    weights=[0.75, 0.25],
    class_sep=0.9,
    random_state=42,
)

feature_names = [
    "sessions_7d",
    "sessions_28d",
    "active_days_28d",
    "recency_days",
    "submission_ratio",
    "course_difficulty",
    "content_minutes",
    "prior_completion_rate",
]
X = pd.DataFrame(X_array, columns=feature_names)

# Tách test trước, giữ riêng cho đánh giá cuối.
X_train_valid, X_test, y_train_valid, y_test = train_test_split(
    X,
    y,
    test_size=0.2,
    stratify=y,
    random_state=42,
)

# Tách validation từ phần còn lại: train/valid/test = 60/20/20.
X_train, X_valid, y_train, y_valid = train_test_split(
    X_train_valid,
    y_train_valid,
    test_size=0.25,
    stratify=y_train_valid,
    random_state=43,
)
```

Dữ liệu từ `make_classification` là dữ liệu mô phỏng, các tên cột chỉ nhằm minh họa và không mang đơn vị nghiệp vụ. Khi dùng dữ liệu thật, cần kiểm tra miền, đơn vị, missing và cách chia theo người học/thời gian trước khi huấn luyện.

### 7.2. Xây dựng pipeline L2

```python
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

l2_pipeline = Pipeline(steps=[
    ("imputer", SimpleImputer(strategy="median")),
    ("scaler", StandardScaler()),
    ("classifier", LogisticRegression(
        penalty="l2",
        C=1.0,
        solver="lbfgs",
        max_iter=2000,
        random_state=42,
    )),
])

l2_pipeline.fit(X_train, y_train)

probability = l2_pipeline.predict_proba(X_valid)[:, 1]
prediction = l2_pipeline.predict(X_valid)
```

Pipeline đảm bảo median imputation và scaling được fit trên `X_train`. Khi gọi `predict_proba` hoặc `predict`, pipeline dùng lại tham số đã học để biến đổi validation/test. Với dữ liệu không thiếu, bước imputation vẫn có thể giữ trong pipeline để quy trình nhất quán giữa train và production.

### 7.3. Đánh giá bằng log loss và metric phân loại

```python
from sklearn.metrics import (
    accuracy_score,
    average_precision_score,
    classification_report,
    confusion_matrix,
    log_loss,
    roc_auc_score,
)

print("Validation log loss:", log_loss(y_valid, probability))
print("Validation ROC-AUC:", roc_auc_score(y_valid, probability))
print("Validation average precision:", average_precision_score(y_valid, probability))
print("Validation accuracy:", accuracy_score(y_valid, prediction))
print("Confusion matrix:")
print(confusion_matrix(y_valid, prediction))
print(classification_report(y_valid, prediction))
```

Ý nghĩa các metric:

- **Log loss:** đánh giá chất lượng xác suất; càng thấp càng tốt.
- **ROC-AUC:** đánh giá khả năng xếp hạng dương cao hơn âm trên nhiều ngưỡng.
- **Average precision:** hữu ích khi lớp dương hiếm; đây là một cách tổng hợp đường precision–recall và không nhất thiết bằng diện tích tính bằng quy tắc hình thang. Cần đọc cùng tỷ lệ dương nền.
- **Accuracy:** tỷ lệ nhãn dự đoán đúng tại ngưỡng hiện hành.
- **Confusion matrix:** số true positive, false positive, true negative, false negative tại ngưỡng đó.

Không có một metric duy nhất đủ cho mọi quyết định. Nếu dự đoán hỗ trợ ưu tiên can thiệp cho nhóm nguy cơ, recall/precision và chi phí sai lầm có thể quan trọng hơn accuracy.

## 8. Chọn cường độ regularization bằng cross-validation

Ta thường thử nhiều giá trị `C` và chọn theo metric validation/CV. Toàn bộ preprocessing và mô hình phải nằm trong pipeline để từng fold chỉ học tham số từ fold train.

```python
from sklearn.model_selection import GridSearchCV, StratifiedKFold

cv = StratifiedKFold(
    n_splits=5,
    shuffle=True,
    random_state=42,
)

search = GridSearchCV(
    estimator=l2_pipeline,
    param_grid={
        "classifier__C": [0.001, 0.01, 0.1, 1.0, 10.0, 100.0],
    },
    scoring="neg_log_loss",
    cv=cv,
    n_jobs=-1,
    refit=True,
)

search.fit(X_train, y_train)

best_pipeline = search.best_estimator_
print("C tốt nhất:", search.best_params_)
print("Log loss CV tốt nhất:", -search.best_score_)

```

Scikit-learn dùng quy ước **score càng lớn càng tốt**. Vì vậy `neg_log_loss` là số âm của log loss; đổi dấu `best_score_` để đọc lại thành log loss. Pipeline tốt nhất được refit trên `X_train`; validation được dùng cho các quyết định tiếp theo, còn test vẫn được giữ độc lập cho đánh giá cuối.

Với dữ liệu theo thời gian, `StratifiedKFold(shuffle=True)` có thể không mô phỏng triển khai. Hãy dùng split theo thời gian hoặc nhóm, và bảo đảm cửa sổ nhãn đã trưởng thành. Khi cần chọn nhiều siêu tham số và báo ước lượng hiệu năng không thiên lệch, có thể dùng nested CV hoặc một test độc lập.

### 8.1. So sánh L1 và L2

Có thể tạo hai pipeline tương tự, khác penalty và solver:

```python
l1_pipeline = Pipeline(steps=[
    ("imputer", SimpleImputer(strategy="median")),
    ("scaler", StandardScaler()),
    ("classifier", LogisticRegression(
        penalty="l1",
        solver="saga",
        C=0.1,
        max_iter=5000,
        random_state=42,
    )),
])

l2_pipeline = Pipeline(steps=[
    ("imputer", SimpleImputer(strategy="median")),
    ("scaler", StandardScaler()),
    ("classifier", LogisticRegression(
        penalty="l2",
        solver="lbfgs",
        C=0.1,
        max_iter=2000,
        random_state=42,
    )),
])

l1_pipeline.fit(X_train, y_train)
l2_pipeline.fit(X_train, y_train)

l1_probability = l1_pipeline.predict_proba(X_valid)[:, 1]
l2_probability = l2_pipeline.predict_proba(X_valid)[:, 1]

print("L1 validation log loss:", log_loss(y_valid, l1_probability))
print("L2 validation log loss:", log_loss(y_valid, l2_probability))
```

Đây là ví dụ so sánh cách fit trên validation, không phải một quy trình lựa chọn cuối vì `C` của hai mô hình chưa được tối ưu riêng bằng CV. Muốn so sánh công bằng, hãy tìm `C`/solver phù hợp cho mỗi penalty bằng cùng chiến lược CV, cùng metric và cùng split; chỉ sau khi chốt lựa chọn mới đánh giá test.

### 8.2. Kiểm tra hệ số và độ thưa

```python
l1_coefficients = l1_pipeline.named_steps["classifier"].coef_[0]
l2_coefficients = l2_pipeline.named_steps["classifier"].coef_[0]

coefficient_table = pd.DataFrame({
    "feature": X_train.columns,
    "l1_coefficient": l1_coefficients,
    "l2_coefficient": l2_coefficients,
})

print(coefficient_table)
print(
    "Số hệ số L1 bằng 0:",
    int(np.isclose(l1_coefficients, 0.0).sum()),
)
```

Ở ví dụ này các cột đầu vào đều là số và không thay đổi số lượng qua imputer/scaler, nên có thể ghép trực tiếp với tên cột gốc. Nếu dùng one-hot encoding hoặc feature selection, phải lấy tên cột sau biến đổi và kiểm tra đúng thứ tự trước khi ghép hệ số. Hệ số 0 chỉ phản ánh mô hình, cấu hình và dữ liệu cụ thể.

## 9. Mất cân bằng lớp và trọng số mẫu

Trong bài toán thực tế, lớp dương có thể hiếm. Ví dụ chỉ 3% học viên ngừng học trong một tuần. Nếu mô hình dự đoán tất cả là lớp 0, accuracy vẫn đạt 97%, nhưng gần như không tìm được trường hợp cần quan tâm.

Một cách là gán trọng số lớp trong loss:

\[
J_{\mathrm{weighted}}
=-\frac{1}{n}\sum_{i=1}^{n}w_{y_i}
\left[y_i\log p_i+(1-y_i)\log(1-p_i)\right].
\]

Các mẫu thuộc lớp có trọng số lớn đóng góp nhiều hơn vào mục tiêu. Trong scikit-learn có thể dùng `class_weight="balanced"` hoặc cung cấp trọng số theo mẫu. Tuy nhiên:

- Trọng số thay đổi mục tiêu tối ưu và có thể thay đổi xác suất dự đoán.
- `class_weight="balanced"` không tự giải quyết vấn đề dữ liệu thiếu, sai nhãn hoặc leakage.
- Chọn trọng số theo metric và chi phí nghiệp vụ trên train/validation.
- Nếu cần xác suất được hiệu chỉnh theo tỷ lệ quần thể, hãy đánh giá calibration trên dữ liệu đại diện cho triển khai; có thể cần hiệu chỉnh xác suất riêng.

Resampling như oversampling/undersampling cũng phải được thực hiện **bên trong fold train**, không áp dụng trước khi chia tập. Nếu dùng SMOTE, cần cân nhắc việc tổng hợp mẫu có phù hợp với cấu trúc đặc trưng và nhóm hay không.

## 10. Log loss, calibration và ngưỡng quyết định

Ba câu hỏi khác nhau:

1. **Xếp hạng:** mẫu dương có thường được chấm điểm cao hơn mẫu âm không?
2. **Calibration:** trong nhóm dự đoán xác suất 0,8, tỷ lệ dương thực tế có gần 80% không?
3. **Quyết định:** chọn ngưỡng nào để biến xác suất thành hành động?

ROC-AUC chủ yếu đo xếp hạng. Log loss đánh giá xác suất và phạt dự đoán tự tin nhưng sai. Calibration kiểm tra mức khớp giữa xác suất dự đoán và tần suất thực tế trong các nhóm. Ngưỡng quyết định còn phụ thuộc chi phí false positive/false negative và nguồn lực can thiệp.

### 10.1. Chọn threshold theo validation

Ví dụ chọn ngưỡng có F1 cao nhất trên validation. Nếu nghiệp vụ yêu cầu recall tối thiểu, có thể lọc các ngưỡng đạt recall đó rồi chọn theo precision hoặc chi phí:

```python
from sklearn.metrics import precision_score, recall_score

thresholds = np.linspace(0.05, 0.95, 19)
rows = []

# probability_valid được tạo từ pipeline đã fit, không phải test.
probability_valid = best_pipeline.predict_proba(X_valid)[:, 1]
for threshold in thresholds:
    pred_valid = (probability_valid >= threshold).astype(int)
    rows.append({
        "threshold": threshold,
        "precision": precision_score(
            y_valid, pred_valid, zero_division=0
        ),
        "recall": recall_score(
            y_valid, pred_valid, zero_division=0
        ),
    })

threshold_report = pd.DataFrame(rows)
denominator = threshold_report["precision"] + threshold_report["recall"]
threshold_report["f1"] = (
    2 * threshold_report["precision"] * threshold_report["recall"]
    / denominator.replace(0, np.nan)
).fillna(0.0)
print(threshold_report)

# Chỉ là ví dụ: chọn ngưỡng có F1 cao nhất trên validation.
best_threshold_row = threshold_report.loc[threshold_report["f1"].idxmax()]
chosen_threshold = float(best_threshold_row["threshold"])
print("Ngưỡng được chọn:", chosen_threshold)
```

Trong ví dụ này, ngưỡng được chọn bằng F1 trên validation; dự án thực tế nên thay bằng tiêu chí chi phí/recall/precision đã thống nhất. Sau khi chốt ngưỡng, giữ nguyên cho test cuối và khi triển khai. Không tối ưu ngưỡng trên test.

Đánh giá cuối sau khi đã chốt pipeline và ngưỡng:

```python
from sklearn.metrics import precision_score, recall_score

test_probability = best_pipeline.predict_proba(X_test)[:, 1]
test_prediction = (test_probability >= chosen_threshold).astype(int)

print("Final test log loss:", log_loss(y_test, test_probability))
print("Final test ROC-AUC:", roc_auc_score(y_test, test_probability))
print("Final test average precision:", average_precision_score(y_test, test_probability))
print("Final test precision:", precision_score(y_test, test_prediction, zero_division=0))
print("Final test recall:", recall_score(y_test, test_prediction, zero_division=0))
```

### 10.2. Kiểm tra calibration

Có thể dùng reliability diagram hoặc Brier score để đánh giá xác suất:

```python
from sklearn.calibration import CalibrationDisplay
from sklearn.metrics import brier_score_loss
import matplotlib.pyplot as plt

CalibrationDisplay.from_estimator(
    best_pipeline,
    X_valid,
    y_valid,
    n_bins=10,
    strategy="quantile",
)
plt.tight_layout()
plt.show()

valid_probability = best_pipeline.predict_proba(X_valid)[:, 1]
print("Brier score:", brier_score_loss(y_valid, valid_probability))
```

Brier score là sai số bình phương trung bình của xác suất dự đoán; giá trị thấp hơn thường tốt hơn. Reliability diagram so sánh xác suất dự đoán trung bình với tỷ lệ dương thực tế trong các nhóm. Cần đủ mẫu trong mỗi bin và dữ liệu validation đại diện. Nếu hiệu chỉnh xác suất bằng Platt scaling hoặc isotonic regression, bước calibration cũng phải được fit trên dữ liệu calibration riêng hoặc trong quy trình CV phù hợp, không fit trên test cuối.

## 11. Phân tích hệ số và giới hạn diễn giải

Với mô hình logistic:

\[
\log\frac{p}{1-p}
=\beta_0+\sum_j\beta_jx_j.
\]

Khi \(x_j\) tăng một đơn vị và các biến khác giữ nguyên, log-odds thay đổi \(\beta_j\). Tỷ số odds tương ứng là:

\[
OR_j=e^{\beta_j}.
\]

Ví dụ \(\beta_j=0.4\) cho \(OR\approx1.49\): odds được nhân khoảng 1,49 cho mỗi đơn vị tăng của đặc trưng, theo mô hình và điều kiện các biến khác cố định. Đây không phải xác suất tăng 49 điểm phần trăm.

Các giới hạn:

- Hệ số phụ thuộc đơn vị/thang đo; sau standardization, một đơn vị là một độ lệch chuẩn.
- Biến tương quan có thể làm hệ số khó ổn định.
- Hệ số không chứng minh quan hệ nhân quả.
- Regularization làm hệ số co lại, nên diễn giải như ước lượng không phạt có thể không phù hợp.
- Nếu có tương tác hoặc biến đổi phi tuyến, diễn giải hệ số phải xét cấu trúc feature đã tạo.

## 12. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Dùng accuracy làm loss tối ưu | Không có tín hiệu liên tục thuận tiện cho gradient | Dùng log loss hoặc loss phù hợp |
| Nhầm score \(z\) với xác suất | Có thể diễn giải giá trị ngoài [0,1] thành xác suất | Qua sigmoid/softmax |
| Chỉ đánh giá nhãn sau ngưỡng | Bỏ qua độ tự tin và chất lượng xác suất | Báo log loss và calibration |
| Không scale trước L1/L2 | Mức phạt phụ thuộc đơn vị đặc trưng | Fit scaler trên train trong pipeline |
| Chọn `C` bằng test | Test mất tính độc lập | Chọn bằng CV/validation |
| Chọn ngưỡng 0,5 mặc định cho mọi nghiệp vụ | Có thể bỏ sót lớp quan trọng hoặc báo động quá nhiều | Chọn theo chi phí/metric trên validation |
| Dùng class weight rồi tin xác suất vẫn calibrated | Trọng số có thể làm thay đổi xác suất ước lượng | Kiểm tra calibration trên dữ liệu đại diện |
| Fit scaler/imputer trước khi chia tập | Rò rỉ thống kê từ validation/test | Pipeline và CV |
| L1 loại biến tương quan rồi kết luận biến vô dụng | Bỏ qua thông tin thay thế giữa các biến | Kiểm tra nhóm biến và selection stability |
| Không kiểm tra hội tụ | Hệ số có thể chưa tối ưu | Xem warning, tăng `max_iter`, scale và kiểm tra solver |
| Chọn feature hoặc threshold lặp trên test | Overfit tập test | Giữ test cho đánh giá cuối |

## 13. Bài tập thực hành

### Bài 1 — Tính log loss

Một mô hình dự đoán ba quan sát:

| Quan sát | Nhãn thật | Xác suất lớp 1 |
| --- | ---: | ---: |
| A | 1 | 0,9 |
| B | 0 | 0,8 |
| C | 1 | 0,6 |

**Yêu cầu:**

1. Tính log loss từng quan sát.
2. Tính log loss trung bình.
3. Quan sát nào bị phạt nhiều nhất và vì sao?

### Bài 2 — Hiểu regularization

Một mô hình Logistic Regression có các hệ số sau:

| Đặc trưng | Không phạt | L1 | L2 |
| --- | ---: | ---: | ---: |
| `sessions_7d` | 1,8 | 0,9 | 0,8 |
| `active_days_7d` | 1,2 | 0,0 | 0,5 |
| `recency_days` | -1,5 | -0,7 | -0,6 |
| `course_level` | 0,4 | 0,0 | 0,1 |

**Yêu cầu:**

1. Biến nào bị L1 loại trong mô hình minh họa?
2. Vì sao L2 vẫn giữ hệ số khác 0?
3. Có thể kết luận hai biến bị L1 loại không có ích trong mọi mô hình không?

### Bài 3 — Chọn C

Một nhóm thử các giá trị `C`:

| C | Log loss CV |
| ---: | ---: |
| 0,001 | 0,62 |
| 0,01 | 0,49 |
| 0,1 | 0,43 |
| 1 | 0,45 |
| 10 | 0,53 |

**Yêu cầu:** Chọn giá trị tốt nhất theo log loss CV. Giải thích vì sao C quá nhỏ hoặc quá lớn có thể làm kết quả kém.

### Bài 4 — Mất cân bằng lớp

Một tập dữ liệu có 1.000 quan sát, trong đó 30 quan sát thuộc lớp dương. Mô hình dự đoán tất cả là âm.

**Yêu cầu:**

1. Accuracy là bao nhiêu?
2. Recall lớp dương là bao nhiêu?
3. Vì sao accuracy không đủ? Nêu hai metric khác cần xem.

### Bài 5 — Ngăn leakage

Một nhóm fit StandardScaler trên toàn bộ dữ liệu, sau đó chia train/test và huấn luyện Logistic Regression L1.

**Yêu cầu:** Giải thích leakage và viết thứ tự xử lý đúng. Nếu dùng GridSearchCV, scaler và selector cần nằm ở đâu?

<details>
<summary>Đáp án và gợi ý tự đối chiếu</summary>

**Bài 1:**

- A: \(-\log(0,9)\approx0,105\).
- B: \(-\log(1-0,8)=-\log(0,2)\approx1,609\).
- C: \(-\log(0,6)\approx0,511\).
- Trung bình: \((0,105+1,609+0,511)/3\approx0,742\).
- B bị phạt nhiều nhất vì nhãn thật là 0 nhưng mô hình dự đoán xác suất lớp 1 rất cao.

**Bài 2:**

1. L1 đặt `active_days_7d` và `course_level` bằng 0 trong mô hình này.
2. L2 co nhỏ hệ số nhưng thông thường không tạo hệ số chính xác bằng 0.
3. Không. Hai biến có thể tương quan với biến khác, bị thay thế trong mô hình hoặc hữu ích với dữ liệu/thuật toán khác. Cần đánh giá theo validation và độ ổn định.

**Bài 3:** Chọn `C=0,1` vì log loss CV thấp nhất (0,43). C quá nhỏ tạo regularization mạnh, có thể underfit; C quá lớn phạt yếu, có thể fit nhiễu và overfit. Chọn cuối cùng vẫn cần xem biến động qua fold và đánh giá test độc lập.

**Bài 4:**

1. Accuracy \(=970/1000=97\%\).
2. Recall \(=0/30=0\%\).
3. Accuracy che giấu việc bỏ sót toàn bộ lớp dương. Có thể xem recall, precision, PR-AUC, ROC-AUC, log loss và confusion matrix tùy mục tiêu.

**Bài 5:** Scaler đã học trung bình và độ lệch chuẩn từ test trước khi chia, nên thông tin phân phối test ảnh hưởng preprocessing. Đúng là chia tập trước, đặt imputer/scaler/selector và Logistic Regression trong một Pipeline, fit pipeline trên train hoặc fold train, transform validation/test bằng tham số đã fit. Với GridSearchCV, toàn bộ preprocessing và selector phải nằm bên trong estimator pipeline được CV fit lại ở từng fold.

</details>

## 14. Bảng kiểm trước khi chốt mô hình phân loại tuyến tính

- [ ] Nhãn nhị phân, đơn vị quan sát và thời điểm tạo nhãn được định nghĩa rõ.
- [ ] Đặc trưng đầu vào chỉ chứa thông tin có sẵn tại thời điểm dự đoán.
- [ ] Đã hiểu \(z\) là điểm tuyến tính, \(p=\sigma(z)\) là xác suất.
- [ ] Log loss được tính theo nhãn và xác suất, không nhầm với accuracy.
- [ ] Đã kiểm tra dự đoán tự tin nhưng sai và độ ổn định số.
- [ ] Đã chọn L1/L2/Elastic Net theo mục tiêu và cấu trúc tương quan.
- [ ] Đã scale/impute trong pipeline, chỉ fit trên train/fold train.
- [ ] Đã chọn solver tương thích penalty và kiểm tra hội tụ.
- [ ] `C` hoặc cường độ phạt được chọn bằng validation/CV.
- [ ] Nếu lớp mất cân bằng, đã xem xét metric, class weight và calibration.
- [ ] Ngưỡng phân loại được chọn theo chi phí/metric trên validation.
- [ ] Đã kiểm tra log loss, ROC-AUC/PR-AUC, confusion matrix và calibration phù hợp.
- [ ] Test cuối không được dùng để chọn feature, siêu tham số hay threshold.
- [ ] Hệ số được diễn giải theo thang đo, odds và giới hạn không nhân quả.

**Ghi nhớ:** Log loss là negative log-likelihood của nhãn Bernoulli, khuyến khích mô hình gán xác suất cao cho kết quả đúng và phạt mạnh dự đoán tự tin nhưng sai. Regularization thêm hình phạt lên hệ số để kiểm soát độ phức tạp: L2 co nhỏ hệ số, L1 có thể tạo hệ số bằng 0. Muốn kết quả đáng tin, hãy chuẩn hóa và chọn cường độ phạt bên trong pipeline/CV, đánh giá xác suất cùng quyết định theo ngưỡng, và giữ test độc lập.

