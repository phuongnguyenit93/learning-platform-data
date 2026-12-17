# Ước lượng bất định từ bootstrap hoặc tổ hợp mô hình

Một mô hình không chỉ cần đưa ra dự đoán; trong nhiều tình huống, hệ thống còn cần biết dự đoán đó đáng tin đến mức nào. Hai khách hàng có thể nhận cùng một điểm rủi ro nhưng mức độ chắc chắn rất khác nhau: một người có lịch sử đầy đủ và giống dữ liệu huấn luyện, người kia có nhiều trường bị thiếu và thuộc nhóm hiếm. Nếu chỉ trả về một con số, hệ thống khó quyết định khi nào nên tự động xử lý, khi nào cần yêu cầu thêm thông tin hoặc chuyển cho con người xem xét.

**Ước lượng bất định (uncertainty estimation)** bổ sung thông tin về mức độ không chắc chắn của dự đoán. Hai cách tiếp cận phổ biến là:

- **Bootstrap:** tạo nhiều bộ dữ liệu huấn luyện bằng cách lấy mẫu có hoàn lại từ dữ liệu quan sát, fit lại mô hình trên từng bộ và xem dự đoán thay đổi ra sao.
- **Ensemble:** huấn luyện nhiều mô hình, sau đó xem xét dự đoán trung bình và mức độ bất đồng giữa các mô hình.

Hai phương pháp này thường cung cấp thông tin về độ nhạy của mô hình với dữ liệu hoặc quá trình huấn luyện. Chúng không tự động tạo ra xác suất được hiệu chuẩn hay khoảng dự đoán có mức bao phủ được bảo đảm. Muốn dùng bất định cho quyết định thực tế, cần kiểm tra hiệu chuẩn, coverage, độ rộng khoảng và hiệu quả trên các nhóm dữ liệu quan trọng.

Trong mô-đun **AI_MACHINE_LEARNING**, bài này trình bày bản chất của bất định, cách ước lượng bằng bootstrap và ensemble, cách diễn giải các khoảng dự đoán, cùng những giới hạn cần biết khi triển khai.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt aleatoric uncertainty và epistemic uncertainty.
2. Giải thích bootstrap và cách tạo phân phối dự đoán từ nhiều lần fit.
3. Ước lượng mức bất đồng của ensemble cho hồi quy và phân loại.
4. Phân biệt khoảng tin cậy của giá trị trung bình với khoảng dự đoán cho quan sát mới.
5. Đánh giá chất lượng khoảng bằng coverage và width.
6. Nhận biết các giới hạn của bootstrap và ensemble khi dữ liệu ít, phụ thuộc hoặc ngoài phân phối.
7. Thiết kế quy trình validation để chọn cách ước lượng bất định và chính sách abstention.
8. Báo cáo bất định theo nhóm, thời gian và điều kiện dữ liệu.

## 1. Bất định trong dự đoán là gì?

### 1.1. Dự đoán điểm chưa mô tả hết rủi ro

Giả sử mô hình dự đoán giá nhà:

- Nhà A: 3,2 tỷ đồng.
- Nhà B: 3,2 tỷ đồng.

Nhà A nằm trong khu vực có nhiều giao dịch tương tự trong dữ liệu huấn luyện. Nhà B thuộc khu vực mới, có ít giao dịch và nhiều đặc điểm khác biệt. Dự đoán điểm giống nhau không có nghĩa mức độ đáng tin giống nhau.

Một hệ thống có thể trả thêm:

- Giá trị dự đoán trung tâm.
- Khoảng bất định hoặc khoảng dự đoán.
- Mức độ bất đồng giữa các mô hình.
- Cảnh báo rằng mẫu nằm ngoài vùng dữ liệu đã quan sát.

Thông tin bổ sung giúp hệ thống quyết định có nên tự động đưa ra kết quả hay chuyển sang bước kiểm tra.

### 1.2. Aleatoric uncertainty

**Aleatoric uncertainty** là bất định do tính ngẫu nhiên hoặc nhiễu vốn có trong quá trình sinh dữ liệu. Ngay cả khi biết đầy đủ các đặc trưng đang có, target vẫn có thể biến động.

Ví dụ:

- Hai sản phẩm có đặc trưng gần giống nhau nhưng thời gian giao hàng khác nhau do giao thông ngẫu nhiên.
- Hai bệnh nhân có đặc điểm quan sát tương tự nhưng kết quả có thể khác do yếu tố sinh học chưa đo được.
- Cảm biến đo cùng một đại lượng nhiều lần nhưng có nhiễu đo.

Aleatoric uncertainty thường không biến mất chỉ bằng cách thu thập thêm nhiều mẫu cùng loại hoặc dùng mô hình phức tạp hơn. Muốn giảm nó có thể cần đo thêm biến giải thích, cải thiện thiết bị hoặc thay đổi cách định nghĩa target.

### 1.3. Epistemic uncertainty

**Epistemic uncertainty** là bất định do mô hình chưa biết đủ về quan hệ cần học, thường liên quan đến dữ liệu hữu hạn, thiếu coverage hoặc giới hạn của mô hình.

Ví dụ:

- Mô hình chưa thấy thiết bị mới.
- Một nhóm khách hàng chỉ có rất ít mẫu trong train.
- Mô hình phải dự đoán ở vùng feature nằm ngoài support của dữ liệu huấn luyện.
- Nhiều cấu hình hợp lý học được quan hệ khác nhau từ cùng tập dữ liệu nhỏ.

Epistemic uncertainty có thể giảm khi có dữ liệu đại diện hơn, feature phù hợp hơn hoặc mô hình được cải thiện. Tuy nhiên, các phương pháp bootstrap và ensemble chỉ ước lượng một phần bất định mô hình; chúng không bảo đảm nhận ra mọi dạng thiếu hiểu biết.

### 1.4. Phân rã phương sai dự đoán

Một cách nhìn khái niệm cho hồi quy là:

\[
Var(Y\mid x,D)=
E_{\theta}\left[Var(Y\mid x,\theta,D)\right]
+Var_{\theta}\left[E(Y\mid x,\theta,D)\right].
\]

Trong đó:

- \(D\) là dữ liệu huấn luyện.
- \(\theta\) biểu diễn trạng thái hoặc tham số mô hình.
- Thành phần thứ nhất mô tả biến động của target khi cố định mô hình, thường liên hệ với aleatoric uncertainty.
- Thành phần thứ hai mô tả mức biến động của dự đoán trung bình giữa các mô hình, thường liên hệ với epistemic uncertainty.

Đây là cách phân rã theo mô hình xác suất; không phải mọi thuật toán bootstrap hay ensemble đều ước lượng đầy đủ hai thành phần.

### 1.5. Bootstrap và ensemble đo được gì?

| Phương pháp | Cách tạo nhiều dự đoán | Tín hiệu bất định chủ yếu |
| --- | --- | --- |
| Bootstrap models | Fit lại mô hình trên các mẫu bootstrap | Độ nhạy với việc lấy mẫu dữ liệu huấn luyện |
| Deep/model ensemble | Fit nhiều mô hình với khởi tạo hoặc cấu hình khác nhau | Bất đồng giữa các nghiệm mô hình |
| Bagging | Fit các estimator trên bootstrap samples rồi tổng hợp | Giảm phương sai và cung cấp phân phối dự đoán giữa estimator |
| Residual/noise model | Mô hình hóa phân phối sai số hoặc phương sai có điều kiện | Biến động của target quanh dự đoán |

Bootstrap và ensemble thường hữu ích cho epistemic uncertainty. Để có predictive interval cho một quan sát mới, cần tính đến cả nhiễu target hoặc sai số quan sát.

## 2. Phân biệt các loại khoảng và phân phối

### 2.1. Khoảng tin cậy cho giá trị trung bình

Khoảng tin cậy cho giá trị trung bình dự đoán mô tả bất định về hàm trung bình \(E[Y\mid X=x]\) hoặc một đại lượng tham số. Nó không nhằm bao phủ một quan sát tương lai riêng lẻ.

Nếu nhiều mô hình bootstrap cho dự đoán trung bình ở một điểm x, các quantile của những dự đoán đó có thể phản ánh độ bất định do lấy mẫu của hàm dự đoán. Đây không tự động là khoảng tin cậy có coverage danh nghĩa chính xác; tính hợp lệ phụ thuộc giả định và phương pháp bootstrap.

### 2.2. Prediction interval

Prediction interval nhằm bao phủ một giá trị target mới \(Y_{new}\) tại x. Vì target mới còn có nhiễu riêng, khoảng dự đoán thường rộng hơn khoảng cho giá trị trung bình.

Nếu chỉ lấy quantile của dự đoán trung bình từ các bootstrap models, ta thường bỏ sót biến động quan sát. Không nên gọi khoảng đó là prediction interval cho target mới nếu chưa bổ sung mô hình hóa residual/noise hoặc phương pháp hiệu chỉnh thích hợp.

### 2.3. Confidence score không đồng nghĩa uncertainty

Một xác suất dự đoán 0,95 không có nghĩa mô hình chắc chắn 95% trong mọi nhóm dữ liệu. Nếu mô hình chưa được calibration hoặc đang gặp distribution shift, score cao vẫn có thể sai.

Phân biệt:

- **Confidence/probability:** giá trị mô hình trả về.
- **Calibration:** mức độ xác suất dự đoán phù hợp với tần suất thực tế.
- **Uncertainty estimate:** mô tả độ biến động hoặc thiếu chắc chắn theo một phương pháp cụ thể.
- **OOD score:** tín hiệu mẫu khác với dữ liệu tham chiếu; không phải xác suất sai.

### 2.4. Coverage và width

Với khoảng dự đoán \([L_i,U_i]\), empirical coverage trên tập đánh giá:

\[
Coverage=
\frac{1}{n}\sum_{i=1}^{n}
\mathbf{1}(L_i\leq y_i\leq U_i).
\]

Mean interval width:

\[
Width=\frac{1}{n}\sum_{i=1}^{n}(U_i-L_i).
\]

Khoảng quá rộng có thể đạt coverage cao nhưng ít hữu ích. Khoảng quá hẹp có thể gọn nhưng bỏ sót nhiều quan sát. Cần xem coverage và width cùng nhau, và xem riêng theo nhóm hoặc miền.

## 3. Bootstrap: nguyên lý và quy trình

### 3.1. Lấy mẫu có hoàn lại

Cho tập huấn luyện gồm n quan sát:

\[
D=\{(x_i,y_i)\}_{i=1}^{n}.
\]

Một bootstrap sample được tạo bằng cách lấy ngẫu nhiên n lần từ D với hoàn lại. Một quan sát có thể xuất hiện nhiều lần; một số quan sát không xuất hiện trong mẫu đó.

Lặp lại B lần để tạo:

\[
D^{(1)},D^{(2)},\ldots,D^{(B)}.
\]

Fit cùng một quy trình mô hình trên từng bộ dữ liệu:

\[
f^{(b)}=Train(D^{(b)}).
\]

Với điểm cần dự đoán x, thu được:

\[
\hat y^{(1)}(x),\hat y^{(2)}(x),\ldots,\hat y^{(B)}(x).
\]

Phân phối thực nghiệm của các dự đoán cho biết mức độ nhạy của mô hình với biến động lấy mẫu.

### 3.2. Bootstrap sample có bao nhiêu quan sát khác nhau?

Khi lấy n lần có hoàn lại từ n dòng, số dòng duy nhất trung bình xấp xỉ:

\[
n\left(1-\left(1-\frac{1}{n}\right)^n\right)
\approx 0{,}632n.
\]

Vì vậy, mỗi bootstrap sample thường chứa khoảng 63,2% dòng duy nhất; các dòng còn lại là out-of-bag đối với lần lấy mẫu đó. Đây là đặc tính của bootstrap thông thường, không có nghĩa mỗi model chỉ được huấn luyện trên 63,2% dữ liệu theo số lượt lấy mẫu: tổng số lượt fit vẫn là n, có lặp lại.

### 3.3. Tính thống kê từ các dự đoán bootstrap

Với B dự đoán tại x:

- Mean:

\[
\bar y(x)=\frac{1}{B}\sum_{b=1}^{B}\hat y^{(b)}(x).
\]

- Sample standard deviation:

\[
s(x)=
\sqrt{\frac{1}{B-1}
\sum_{b=1}^{B}(\hat y^{(b)}(x)-\bar y(x))^2}.
\]

- Percentile interval: lấy quantile thấp và cao của phân phối dự đoán, chẳng hạn 2,5% và 97,5%.

Standard deviation đo độ phân tán giữa các lần fit. Percentile interval mô tả khoảng giữa các quantile của phân phối bootstrap; cách gọi và diễn giải phải nêu rõ đây là khoảng của dự đoán trung bình hay đại lượng nào.

### 3.4. Chọn số lần bootstrap B

B càng lớn thì quantile và độ phân tán Monte Carlo thường ổn định hơn, nhưng chi phí fit tăng tuyến tính theo B.

Thực hành:

- B khoảng vài trăm có thể đủ để thử nghiệm ban đầu.
- Tăng B nếu quantile hoặc kết quả thay đổi đáng kể giữa các lần chạy.
- Dùng random seed để tái lập.
- Theo dõi thời gian, bộ nhớ và số lần fit.

Không có một giá trị B phù hợp cho mọi bài toán. Nên kiểm tra độ ổn định của kết quả khi tăng B.

## 4. Bootstrap cho hồi quy

### 4.1. Ước lượng phân tán dự đoán trung bình

Ví dụ dưới đây fit một pipeline trên nhiều bootstrap samples. Các quantile thu được mô tả phân phối bootstrap của dự đoán trung bình tại các điểm truy vấn. Chúng không bao gồm đầy đủ nhiễu của một target mới.

~~~python
import numpy as np
from sklearn.base import clone
from sklearn.pipeline import make_pipeline
from sklearn.impute import SimpleImputer
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import Ridge

# X_train, y_train: mảng số đã được chuẩn bị theo cùng thứ tự.
# X_query: các điểm cần ước lượng bất định của dự đoán trung bình.
base_model = make_pipeline(
    SimpleImputer(strategy="median"),
    StandardScaler(),
    Ridge(alpha=1.0),
)

rng = np.random.default_rng(42)
n_boot = 300
n_samples = len(y_train)

bootstrap_predictions = np.empty(
    (n_boot, len(X_query)),
    dtype=float,
)

for b in range(n_boot):
    indices = rng.integers(
        low=0,
        high=n_samples,
        size=n_samples,
    )
    model_b = clone(base_model)
    model_b.fit(X_train[indices], y_train[indices])
    bootstrap_predictions[b] = model_b.predict(X_query)

prediction_mean = bootstrap_predictions.mean(axis=0)
prediction_std = bootstrap_predictions.std(axis=0, ddof=1)
lower_mean = np.quantile(
    bootstrap_predictions, 0.025, axis=0
)
upper_mean = np.quantile(
    bootstrap_predictions, 0.975, axis=0
)

print("Mean prediction:", prediction_mean)
print("Bootstrap SD:", prediction_std)
print("Percentile range:", lower_mean, upper_mean)
~~~

Các phép biến đổi trong pipeline được fit lại trên từng bootstrap sample. Nếu impute hoặc scale trước vòng lặp, các thống kê đó sẽ không phản ánh biến động do lấy mẫu.

### 4.2. Diễn giải kết quả

- Bootstrap SD lớn cho thấy dự đoán nhạy với thay đổi trong mẫu huấn luyện.
- Percentile range rộng cho thấy các lần fit đưa ra dự đoán khác nhau.
- Bất định thường tăng ở vùng ít dữ liệu hoặc vùng feature có leverage cao, nhưng không phải lúc nào cũng vậy.
- Range hẹp không bảo đảm dự đoán đúng: mọi bootstrap model có thể cùng mắc một sai lệch hệ thống.

Nếu tất cả bootstrap models cùng dựa vào một proxy không bền vững, mức bất đồng có thể thấp dù mô hình sai khi chuyển miền.

### 4.3. Từ khoảng của mean prediction đến prediction interval

Để dự đoán một quan sát mới, cần thêm biến động của target quanh hàm trung bình. Một cách tiếp cận là mô hình hóa residual hoặc conditional noise:

\[
Y_{new}=\mu(x)+\epsilon(x).
\]

Trong đó \(\mu(x)\) là giá trị trung bình có điều kiện và \(\epsilon(x)\) là nhiễu quan sát. Có thể ước lượng phân phối residual bằng dữ liệu validation hoặc out-of-fold predictions, rồi kết hợp với phân phối bootstrap của \(\mu(x)\).

Không nên lấy residual in-sample một cách máy móc: mô hình đã fit trên chính các mẫu đó nên residual có thể nhỏ hơn sai số trên dữ liệu mới. Dùng out-of-fold residuals hoặc một tập calibration độc lập sẽ đáng tin hơn.

Nếu cần coverage có kiểm soát dưới giả định exchangeability, có thể dùng conformal prediction với tập calibration riêng. Conformal prediction là phương pháp hiệu chỉnh khoảng riêng; bootstrap hoặc ensemble đơn thuần không tự cung cấp bảo đảm coverage hữu hạn mẫu.

## 5. Bootstrap cho phân loại

### 5.1. Phân phối xác suất dự đoán

Với phân loại nhị phân, mỗi bootstrap model tạo xác suất:

\[
\hat p^{(b)}(x)=P_b(Y=1\mid x).
\]

Ta có thể tính:

- Mean probability.
- Standard deviation giữa các model.
- Quantiles của xác suất.
- Tỷ lệ model dự đoán positive ở threshold đã chọn.

Ví dụ:

~~~python
import numpy as np
from sklearn.base import clone

# base_classifier phải hỗ trợ predict_proba.
rng = np.random.default_rng(42)
n_boot = 300
n_samples = len(y_train)

bootstrap_probabilities = np.empty(
    (n_boot, len(X_query)),
    dtype=float,
)

for b in range(n_boot):
    indices = rng.integers(
        0, n_samples, size=n_samples
    )
    model_b = clone(base_classifier)
    model_b.fit(X_train[indices], y_train[indices])
    bootstrap_probabilities[b] = (
        model_b.predict_proba(X_query)[:, 1]
    )

mean_probability = bootstrap_probabilities.mean(axis=0)
probability_std = bootstrap_probabilities.std(
    axis=0, ddof=1
)
probability_range = np.quantile(
    bootstrap_probabilities,
    [0.05, 0.95],
    axis=0,
)
~~~

Đây là phân phối xác suất do các lần fit tạo ra, không phải khoảng tin cậy chính xác cho xác suất thật nếu chưa kiểm tra giả định và calibration.

### 5.2. Bootstrap với lớp hiếm

Nếu lớp positive rất hiếm, một bootstrap sample có thể chứa rất ít positive hoặc thậm chí không có positive. Điều này có thể làm một số estimator không fit được hoặc tạo ra mô hình suy biến.

Các lựa chọn:

- Tăng kích thước dữ liệu hoặc thu thập thêm positive.
- Dùng stratified bootstrap để giữ số lượng mỗi lớp theo tỷ lệ quan sát khi mục tiêu là đánh giá có điều kiện theo prevalence đã quan sát.
- Ghi nhận rõ stratified bootstrap không phản ánh bất định về prevalence theo cách giống bootstrap toàn bộ mẫu.
- Kiểm tra số positive trong từng bootstrap sample và loại bỏ hoặc xử lý trường hợp không hợp lệ theo quy tắc định trước.

Không âm thầm bỏ các bootstrap samples lỗi sau khi xem kết quả; điều đó có thể làm phân phối ước lượng bị thiên lệch.

## 6. Ensemble: nguyên lý và cách đo bất đồng

### 6.1. Ensemble là gì?

Ensemble kết hợp nhiều mô hình để tạo dự đoán chung. Các thành viên có thể khác nhau về:

- Bootstrap sample dùng để fit.
- Random seed hoặc khởi tạo tham số.
- Kiến trúc hoặc loại estimator.
- Tập feature hoặc cấu hình huấn luyện.

Ensemble thường cải thiện độ ổn định nếu các thành viên có sai số không hoàn toàn tương quan. Nếu tất cả mô hình giống nhau và mắc cùng một lỗi, tăng số lượng thành viên có thể không giúp nhiều.

### 6.2. Bagging

Bagging (Bootstrap Aggregating) fit các estimator trên bootstrap samples rồi tổng hợp:

- Regression: lấy trung bình dự đoán.
- Classification: lấy trung bình xác suất hoặc voting theo nhãn.

Random Forest là ví dụ bagging kết hợp thêm lựa chọn feature ngẫu nhiên tại các node, giúp giảm tương quan giữa cây.

### 6.3. Deep ensemble hoặc model ensemble

Deep ensemble thường huấn luyện nhiều mô hình cùng kiến trúc nhưng khác khởi tạo và có thể khác thứ tự mini-batch. Các mô hình có thể hội tụ về nghiệm khác nhau, tạo độ bất đồng có ích để đánh giá độ nhạy mô hình.

Một ensemble cũng có thể gồm nhiều họ mô hình. Tuy nhiên, khác kiến trúc không tự động bảo đảm bất định được ước lượng đúng; các mô hình có thể cùng chia sẻ dữ liệu thiên lệch và giả định sai.

### 6.4. Phương sai dự đoán của ensemble

Với M mô hình hồi quy:

\[
\bar y(x)=\frac{1}{M}\sum_{m=1}^{M}\hat y_m(x),
\]

\[
s^2(x)=\frac{1}{M-1}
\sum_{m=1}^{M}(\hat y_m(x)-\bar y(x))^2.
\]

Mean prediction là dự đoán ensemble. Standard deviation hoặc variance thể hiện mức độ bất đồng giữa các thành viên.

Với phân loại, có thể tính standard deviation của xác suất từng lớp hoặc độ phân tán của nhãn dự đoán. Nếu xác suất chưa calibration, độ bất đồng vẫn là tín hiệu tương đối, không phải xác suất lỗi.

### 6.5. Vote entropy

Nếu mỗi model bỏ phiếu cho một lớp, vote entropy đo mức độ phân tán phiếu:

\[
H_{vote}(x)=-\sum_{c}q_c(x)\log q_c(x),
\]

trong đó \(q_c(x)\) là tỷ lệ mô hình bỏ phiếu cho lớp c. Entropy cao nghĩa là các mô hình bất đồng nhiều; entropy thấp nghĩa là phần lớn đồng ý.

Vote entropy bỏ qua mức độ tự tin của từng mô hình. Hai mô hình có xác suất 0,51 và 0,99 cùng bỏ phiếu positive, dù mức tự tin rất khác nhau.

### 6.6. Predictive entropy và ensemble disagreement

Với xác suất lớp của model m là \(p_m(y\mid x)\), xác suất trung bình:

\[
\bar p(y\mid x)=\frac{1}{M}\sum_{m=1}^{M}p_m(y\mid x).
\]

Predictive entropy:

\[
H(\bar p)=-\sum_y\bar p(y\mid x)\log\bar p(y\mid x).
\]

Entropy trung bình của thành viên:

\[
\frac{1}{M}\sum_{m=1}^{M}H(p_m).
\]

Chênh lệch giữa hai đại lượng:

\[
MI(x)=H(\bar p)-
\frac{1}{M}\sum_{m=1}^{M}H(p_m)
\]

thường được dùng như một thước đo disagreement liên quan đến epistemic uncertainty trong một số thiết lập ensemble. Đây không phải ước lượng Bayesian chính xác cho mọi ensemble tùy ý.

## 7. Ví dụ Python: ensemble cho hồi quy

### 7.1. Huấn luyện nhiều mô hình độc lập

~~~python
import numpy as np
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.impute import SimpleImputer
from sklearn.pipeline import make_pipeline

n_models = 30
ensemble_predictions = []

for seed in range(n_models):
    model = make_pipeline(
        SimpleImputer(strategy="median"),
        HistGradientBoostingRegressor(
            max_iter=150,
            learning_rate=0.08,
            random_state=seed,
        ),
    )
    model.fit(X_train, y_train)
    ensemble_predictions.append(model.predict(X_query))

ensemble_predictions = np.asarray(ensemble_predictions)
mean_prediction = ensemble_predictions.mean(axis=0)
model_disagreement = ensemble_predictions.std(
    axis=0, ddof=1
)

lower_model = np.quantile(
    ensemble_predictions, 0.05, axis=0
)
upper_model = np.quantile(
    ensemble_predictions, 0.95, axis=0
)
~~~

Đoạn mã tạo ensemble bằng nhiều random seeds trên cùng training data. Độ phân tán ở đây phản ánh độ nhạy với ngẫu nhiên của quá trình fit; nó không bao gồm đầy đủ bất định do lấy mẫu dữ liệu. Nếu muốn đo cả độ nhạy với dữ liệu, có thể kết hợp bootstrap samples với nhiều seed.

### 7.2. Lưu ý về Random Forest

Random Forest chứa nhiều cây, nhưng các cây bên trong cùng một forest không phải lúc nào cũng là các mô hình độc lập được fit từ những tập dữ liệu hoàn toàn độc lập. Độ phân tán giữa cây có thể được dùng như một chỉ báo thô, nhưng không nên mặc định đó là standard error hoặc prediction interval đã hiệu chuẩn.

Để đo bất định giữa các forest, có thể huấn luyện nhiều Random Forest độc lập với seed khác nhau hoặc bootstrap datasets, rồi đo phân tán giữa dự đoán của các forest.

## 8. Ví dụ Python: ensemble cho phân loại

~~~python
import numpy as np
from sklearn.base import clone

# base_classifier là pipeline phân loại có predict_proba.
n_models = 25
probability_members = []

for seed in range(n_models):
    member = clone(base_classifier)
    # Ví dụ estimator trong pipeline có tham số random_state.
    member.set_params(classifier__random_state=seed)
    member.fit(X_train, y_train)
    probability_members.append(
        member.predict_proba(X_query)
    )

probability_members = np.asarray(probability_members)
mean_probability = probability_members.mean(axis=0)
disagreement = probability_members.std(axis=0, ddof=1)

predicted_class = mean_probability.argmax(axis=1)
confidence = mean_probability.max(axis=1)
~~~

Tên tham số classifier__random_state giả định bước cuối của pipeline được đặt tên classifier và estimator hỗ trợ random_state. Nếu pipeline dùng tên bước khác, cần đổi đường dẫn tham số tương ứng. Không phải mọi estimator đều có random_state.

Với phân loại nhị phân, có thể xem riêng cột xác suất positive. Với đa lớp, disagreement có một giá trị cho mỗi lớp; có thể tổng hợp bằng entropy hoặc một đại lượng đã định nghĩa trước.

### 8.1. Tính predictive entropy và disagreement

~~~python
eps = 1e-12
mean_p = np.clip(mean_probability, eps, 1.0)
member_p = np.clip(probability_members, eps, 1.0)

predictive_entropy = -np.sum(
    mean_p * np.log(mean_p),
    axis=1,
)

member_entropy = -np.sum(
    member_p * np.log(member_p),
    axis=2,
)

mean_member_entropy = member_entropy.mean(axis=0)
disagreement_information = (
    predictive_entropy - mean_member_entropy
)
~~~

Các xác suất đầu vào cần có tổng bằng 1 theo trục lớp. Trong tính toán thực tế, nên kiểm tra sai số số học và tránh diễn giải chênh lệch âm nhỏ do rounding như một hiện tượng bất định có ý nghĩa.

## 9. Đánh giá chất lượng ước lượng bất định

### 9.1. Coverage và interval width

Nếu phương pháp trả về khoảng dự đoán, đánh giá:

- Empirical coverage: tỷ lệ target thực nằm trong khoảng.
- Mean width: độ rộng trung bình.
- Coverage theo nhóm, thời gian và miền.
- Coverage theo quantile của target hoặc mức missingness.

Ví dụ, khoảng danh nghĩa 90% nên được so sánh với coverage thực tế trên test độc lập. Nếu coverage chỉ 72%, khoảng đang quá tự tin trong tập đánh giá đó.

### 9.2. Calibration cho xác suất

Với classification, calibration kiểm tra liệu các mẫu có dự đoán xác suất p có tần suất positive gần p hay không.

Các cách đánh giá:

- Reliability diagram.
- Brier score và log loss là proper scoring rules, đánh giá chất lượng xác suất dự đoán tổng thể; chúng không chỉ đo riêng calibration.
- Calibration error theo bins, với cách chia bin được mô tả rõ.

Reliability diagram và so sánh tần suất thực tế với xác suất dự đoán giúp kiểm tra calibration trực tiếp hơn. Calibration toàn cục tốt không bảo đảm calibration tốt ở mọi subgroup. Nên kiểm tra theo miền và nhóm quan trọng.

### 9.3. Error versus uncertainty

Một uncertainty estimate hữu ích thường gán mức bất định cao hơn cho các mẫu có khả năng sai cao hơn. Có thể:

1. Xếp mẫu theo uncertainty.
2. Chia thành các bins.
3. Tính error rate hoặc residual magnitude trong mỗi bin.
4. Kiểm tra error có tăng theo uncertainty không.

Nếu uncertainty cao không liên hệ với error, thước đo đó có thể chưa hữu ích cho việc chọn mẫu cần review.

### 9.4. Selective prediction và abstention

Hệ thống có thể từ chối dự đoán khi uncertainty vượt ngưỡng:

- Tự động dự đoán với mẫu có uncertainty thấp.
- Chuyển người xử lý với mẫu có uncertainty cao.
- Yêu cầu thêm dữ liệu hoặc phép đo.

Đánh giá bằng:

- **Coverage:** tỷ lệ mẫu hệ thống tự xử lý.
- **Selective risk:** error rate trên các mẫu được hệ thống giữ lại để tự dự đoán.
- **Risk–coverage curve:** selective risk thay đổi thế nào khi thay ngưỡng coverage.

Ngưỡng abstention phải được chọn trên validation theo chi phí và năng lực review, không điều chỉnh bằng test.

### 9.5. OOD không đồng nghĩa uncertainty

Một mẫu ngoài phân phối có thể khiến mô hình rất bất định, nhưng cũng có thể khiến mọi thành viên ensemble tự tin và đồng ý sai. Vì vậy, uncertainty cần được kết hợp với kiểm tra coverage, drift hoặc OOD detection.

Không nên dùng disagreement thấp làm bằng chứng rằng mẫu chắc chắn thuộc phân phối đã học.

## 10. Giới hạn và lỗi thường gặp

### 10.1. Bootstrap không sửa được bias chung

Nếu mô hình sai do thiếu feature hoặc dùng shortcut, các bootstrap samples có thể tái tạo cùng lỗi. Độ phân tán thấp không có nghĩa dự đoán đúng.

### 10.2. Bootstrap giả định cơ chế lấy mẫu phù hợp

Bootstrap theo từng dòng giả định các quan sát có thể xem như độc lập và cùng cơ chế lấy mẫu. Nếu dữ liệu có nhóm, chuỗi thời gian hoặc cấu trúc không gian:

- Resample theo group khi đơn vị độc lập là group.
- Dùng block bootstrap hoặc phương pháp theo thời gian cho chuỗi có phụ thuộc.
- Không phá vỡ cấu trúc cặp hoặc repeated measures.

Bootstrap sai đơn vị có thể đánh giá thấp bất định.

### 10.3. Ensemble có thể thiếu đa dạng

Nếu các thành viên dùng cùng dữ liệu, cùng feature và hội tụ về nghiệm gần giống nhau, disagreement có thể thấp. Tăng số model không khắc phục được lỗi chung của dữ liệu hoặc giả định.

### 10.4. Bất định không tự động được calibration

Quantiles của bootstrap predictions hoặc ensemble predictions không mặc nhiên có coverage 90% hay 95%. Cần đo coverage trên dữ liệu độc lập và hiệu chỉnh nếu mục tiêu yêu cầu.

### 10.5. Dữ liệu ít và lớp hiếm

Bootstrap samples có thể rất khác nhau khi n nhỏ. Với lớp hiếm, số positive trong từng mẫu có thể dao động lớn. Hãy báo kích thước mẫu, prevalence và độ nhạy theo seed.

### 10.6. Chọn mô hình bằng uncertainty trên test

Nếu liên tục thay đổi mô hình dựa trên coverage hoặc error–uncertainty relationship của test, test đã tham gia model selection. Dùng validation để thiết kế phương pháp và giữ test độc lập cho đánh giá cuối.

### 10.7. Nhầm bất định mô hình với nhiễu quan sát

Ensemble disagreement thấp không có nghĩa target ít nhiễu. Các mô hình có thể đồng ý về mean prediction nhưng target vẫn có phương sai lớn quanh mean.

## 11. Chọn phương pháp theo bài toán

| Tình huống | Phương pháp gợi ý | Cần lưu ý |
| --- | --- | --- |
| Dữ liệu bảng, muốn đo độ nhạy với mẫu | Bootstrap refit | Fit lại toàn bộ pipeline trong từng mẫu |
| Mô hình có ngẫu nhiên khi huấn luyện | Ensemble nhiều seed | Độ bất đồng chủ yếu phản ánh độ nhạy với khởi tạo |
| Muốn giảm phương sai bằng bagging | Bootstrap ensemble | Không coi spread giữa thành viên là prediction interval đã hiệu chuẩn |
| Dữ liệu có nhóm | Cluster/group bootstrap hoặc group ensemble split | Resample theo đơn vị độc lập |
| Chuỗi thời gian | Block bootstrap hoặc rolling-origin ensemble | Bảo toàn phụ thuộc thời gian |
| Cần khoảng dự đoán có coverage mục tiêu | Calibration/conformal trên tập riêng | Cần giả định và kiểm tra coverage |
| Classification cần biết độ bất đồng | Probability variance, entropy, mutual information proxy | Xác suất thành viên cần được diễn giải và calibration phù hợp |

Không có một phương pháp duy nhất tốt nhất. Chọn theo đơn vị lấy mẫu, chi phí huấn luyện, loại đầu ra và yêu cầu coverage.

## 12. Quy trình xây dựng uncertainty estimate

~~~mermaid
flowchart TD
    A["Xác định quyết định cần hỗ trợ"] --> B["Phân biệt bất định mô hình và nhiễu quan sát"]
    B --> C["Chọn bootstrap hoặc ensemble phù hợp dữ liệu"]
    C --> D["Fit nhiều mô hình chỉ trên training data"]
    D --> E["Tạo phân phối dự đoán và disagreement"]
    E --> F["Hiệu chỉnh hoặc đánh giá coverage trên validation"]
    F --> G["Kiểm tra error-versus-uncertainty và subgroup"]
    G --> H["Chọn ngưỡng abstention theo chi phí"]
    H --> I["Đánh giá test độc lập"]
    I --> J["Theo dõi uncertainty và drift khi triển khai"]
~~~

Checklist:

1. Đã xác định bất định cần đo là epistemic, aleatoric hay predictive uncertainty chưa?
2. Bootstrap resample đúng đơn vị độc lập chưa?
3. Pipeline có được fit lại trong từng bootstrap sample không?
4. Ensemble members có đủ đa dạng để tạo tín hiệu bất đồng không?
5. Đã phân biệt khoảng của mean prediction với prediction interval chưa?
6. Coverage và width có được đo trên dữ liệu độc lập không?
7. Classification probabilities có được kiểm tra calibration không?
8. Error rate có tăng theo uncertainty không?
9. Các nhóm quan trọng có coverage và selective risk phù hợp không?
10. Đã kiểm tra OOD và drift riêng chưa?
11. Threshold abstention có được chọn trên validation không?
12. Test có được giữ độc lập sau model selection không?

## 13. Bài tập tự luyện

Hãy tự giải trước khi xem phần tự đối chiếu.

### Bài 1 — Aleatoric và epistemic

Một mô hình dự đoán thời gian giao hàng. Hai đơn hàng có feature gần giống nhau nhưng thời gian thực tế vẫn dao động do giao thông ngẫu nhiên. Một đơn khác đến từ khu vực chưa từng có trong train.

a. Trường hợp nào minh họa aleatoric uncertainty?

b. Trường hợp nào có thể làm tăng epistemic uncertainty?

c. Thu thập thêm dữ liệu cùng khu vực có thể giúp loại bất định nào?

### Bài 2 — Bootstrap

Tập train có 1.000 dòng. Mỗi bootstrap sample lấy 1.000 lần có hoàn lại.

a. Số dòng duy nhất kỳ vọng xấp xỉ bao nhiêu phần trăm?

b. Vì sao không phải mọi dòng đều xuất hiện?

c. Nếu bootstrap SD tại một điểm lớn, điều đó cho biết gì?

### Bài 3 — Mean interval và prediction interval

Các bootstrap models cho dự đoán trung bình tại x trong khoảng [95, 105].

a. Có thể kết luận 95% target mới sẽ nằm trong khoảng này không?

b. Thành phần bất định nào còn thiếu?

c. Nêu một cách bổ sung để xây dựng prediction interval.

### Bài 4 — Ensemble disagreement

Năm mô hình dự đoán xác suất positive lần lượt là [0,91; 0,89; 0,92; 0,90; 0,15].

a. Ensemble mean xấp xỉ bao nhiêu?

b. Dãy dự đoán cho thấy điều gì?

c. Vì sao disagreement cao không tự chứng minh mẫu là OOD?

### Bài 5 — Coverage và width

Trên 200 mẫu test, khoảng dự đoán bao phủ 184 target. Mean width là 12 đơn vị.

a. Empirical coverage là bao nhiêu?

b. Nếu khoảng mới có coverage 98% nhưng width 80, có chắc tốt hơn không?

c. Nêu hai lát cắt nên kiểm tra.

### Bài 6 — Bootstrap cho dữ liệu phụ thuộc

Một tập dữ liệu gồm 50 bệnh nhân, mỗi người có 20 phép đo. Nhóm resample từng dòng phép đo độc lập.

a. Vì sao cách này có thể đánh giá thấp bất định?

b. Nên resample theo đơn vị nào nếu muốn tổng quát hóa sang bệnh nhân mới?

c. Nếu mục tiêu là dự báo phép đo tiếp theo của cùng bệnh nhân, cần xem xét thiết kế nào?

### Gợi ý tự đối chiếu

**Bài 1.** a. Dao động giao thông không quan sát được là aleatoric uncertainty. b. Khu vực mới làm tăng nguy cơ epistemic uncertainty do thiếu coverage. c. Dữ liệu đại diện từ khu vực mới có thể giảm epistemic uncertainty; nó không loại bỏ hoàn toàn nhiễu giao thông.

**Bài 2.** a. Khoảng 63,2% dòng duy nhất. b. Lấy mẫu có hoàn lại nên một số dòng được chọn nhiều lần, một số không được chọn. c. Mô hình nhạy với thay đổi của mẫu huấn luyện tại điểm đó; chưa đủ kết luận dự đoán sai hoặc OOD.

**Bài 3.** a. Không. Đây là khoảng phân tán của dự đoán trung bình giữa bootstrap models. b. Nhiễu target quanh giá trị trung bình. c. Kết hợp residual ngoài mẫu hoặc dùng conformal prediction với calibration set riêng.

**Bài 4.** a. Mean = \((0{,}91+0{,}89+0{,}92+0{,}90+0{,}15)/5=0{,}754\). b. Bốn model đồng ý mạnh nhưng một model dự đoán khác biệt; cần kiểm tra độ đa dạng, dữ liệu và calibration. c. Disagreement có thể đến từ ngẫu nhiên fit, dữ liệu nhỏ hoặc model instability; OOD cần được kiểm tra riêng.

**Bài 5.** a. \(184/200=92\%\). b. Không; khoảng rộng 80 có thể ít hữu ích dù coverage cao. c. Theo khu vực/nguồn dữ liệu và theo quantile target hoặc nhóm missingness.

**Bài 6.** a. Các phép đo trong cùng bệnh nhân tương quan, resample từng dòng phá cấu trúc và làm số đơn vị độc lập có vẻ lớn hơn thực tế. b. Resample bệnh nhân như cluster. c. Dùng split và bootstrap theo thời gian trong từng bệnh nhân, bảo toàn thứ tự và mục tiêu dự báo tương lai.

## Tổng kết

Bootstrap ước lượng độ nhạy của dự đoán với việc lấy mẫu lại dữ liệu; ensemble đo mức bất đồng giữa nhiều mô hình được huấn luyện theo các cách khác nhau. Cả hai thường cung cấp tín hiệu về epistemic uncertainty nhưng không tự động mô hình hóa đầy đủ nhiễu quan sát hoặc tạo prediction interval có coverage danh nghĩa. Cần phân biệt khoảng của giá trị trung bình với khoảng cho target mới, đánh giá coverage cùng width, kiểm tra calibration và quan hệ giữa uncertainty với lỗi. Bootstrap phải tôn trọng đơn vị độc lập và cấu trúc thời gian; ensemble cần đủ đa dạng và có thể vẫn đồng ý sai ngoài phân phối. Chỉ dùng uncertainty cho abstention hoặc quyết định vận hành sau khi đã kiểm tra trên validation và đánh giá cuối trên test độc lập.
