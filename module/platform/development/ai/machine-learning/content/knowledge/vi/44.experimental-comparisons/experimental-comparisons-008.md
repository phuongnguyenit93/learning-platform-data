# Đánh giá mô hình xác suất theo giả định và chất lượng suy luận

Một mô hình dự đoán xác suất không chỉ cần xếp hạng đúng các trường hợp. Nếu mô hình gán xác suất rời bỏ 0,8 cho một nhóm khách hàng, trong dài hạn khoảng 80% trường hợp tương tự có thực sự rời bỏ hay không? Nếu mô hình dự báo nhu cầu bằng một phân phối, phân phối đó có bao phủ được các giá trị quan sát và thể hiện đúng độ bất định hay không? Nếu mô hình thống kê đưa ra một khoảng tin cậy hoặc kết luận về tác động của một biến, kết luận có còn đứng vững khi các giả định thay đổi hay không?

Đánh giá mô hình xác suất vì thế cần nhiều hơn một metric tổng hợp. Ta phải xem xét **khả năng phân biệt**, **hiệu chuẩn xác suất**, **độ sắc của phân phối dự báo**, **mức độ phù hợp của giả định**, và **độ tin cậy của suy luận**. Một mô hình có thể xếp hạng tốt nhưng xác suất quá tự tin; một mô hình có khoảng dự báo rộng và coverage cao nhưng ít giá trị quyết định; một mô hình có hệ số có ý nghĩa thống kê nhưng giả định độc lập bị vi phạm.

Bài này xây dựng một quy trình đánh giá cho cả mô hình phân loại xác suất và mô hình dự báo phân phối. Ta sử dụng proper scoring rules, calibration diagnostics, kiểm tra giả định, posterior predictive checks, khoảng bất định và so sánh thực nghiệm có kiểm soát để đưa ra kết luận có căn cứ.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt discrimination, calibration, sharpness và goodness of fit.
2. Giải thích vì sao accuracy hoặc ROC-AUC không đủ để đánh giá xác suất dự đoán.
3. Tính và diễn giải log loss, Brier score, CRPS và interval score.
4. Kiểm tra calibration bằng reliability diagram, calibration intercept và slope.
5. Đánh giá phân phối dự báo bằng PIT, coverage và độ rộng khoảng.
6. Kiểm tra các giả định quan trọng của mô hình thống kê và mô hình xác suất.
7. Phân biệt khoảng tin cậy, khoảng credible và khoảng dự đoán.
8. So sánh mô hình trên cùng dữ liệu ngoài mẫu với độ bất định của chênh lệch metric.
9. Nhận diện những kết luận không hợp lệ do leakage, multiple testing hoặc giả định sai.
10. Viết báo cáo thực nghiệm nêu rõ bằng chứng, giới hạn và phạm vi áp dụng.

## 1. Mô hình xác suất cần được đánh giá như thế nào?

### 1.1. Dự đoán điểm và dự đoán xác suất

Mô hình phân loại thông thường có thể trả về một nhãn:

\[
\hat y\in\{0,1\}.
\]

Mô hình xác suất trả về:

\[
\hat p(x)=P(Y=1\mid X=x).
\]

Một xác suất giữ lại nhiều thông tin hơn nhãn sau threshold. Ví dụ, hai mẫu có xác suất 0,51 và 0,99 đều có thể được phân loại positive khi threshold là 0,5, nhưng mức độ chắc chắn được biểu diễn rất khác.

Với hồi quy xác suất, mô hình có thể trả về cả một phân phối:

\[
\hat F(y\mid x)
\quad\text{hoặc}\quad
\hat p(y\mid x).
\]

Từ phân phối đó, ta có thể tính mean, median, quantile, khoảng dự đoán hoặc xác suất một sự kiện vượt ngưỡng.

### 1.2. Bốn khía cạnh cần xem xét

| Khía cạnh | Câu hỏi | Ví dụ công cụ |
| --- | --- | --- |
| Discrimination | Mô hình có xếp mẫu positive cao hơn negative không? | ROC-AUC, PR-AUC |
| Calibration | Xác suất dự đoán có phù hợp với tần suất thực tế không? | Reliability diagram, Brier decomposition |
| Sharpness | Phân phối hoặc khoảng dự báo có tập trung và hữu ích không? | Độ rộng khoảng, độ phân tán dự báo |
| Assumption/model fit | Mô hình có mô tả hợp lý cơ chế dữ liệu và cấu trúc phụ thuộc không? | Residual diagnostics, posterior predictive checks |

Không có một khía cạnh nào thay thế được các khía cạnh còn lại. Một mô hình xác suất tốt thường cần discrimination đủ tốt, calibration phù hợp, dự báo đủ sắc và giả định không mâu thuẫn nghiêm trọng với dữ liệu.

### 1.3. Chất lượng suy luận không đồng nghĩa với điểm dự đoán

Mô hình dự đoán và mô hình suy luận có mục tiêu khác nhau:

- **Prediction:** dự đoán target chưa quan sát, tối ưu hóa chất lượng ngoài mẫu.
- **Inference:** ước lượng tham số hoặc đánh giá một giả thuyết, kèm độ bất định và điều kiện diễn giải.

Một mô hình có thể dự đoán tốt nhưng hệ số không thể diễn giải nhân quả. Ngược lại, một mô hình thống kê đơn giản có thể trả lời câu hỏi về hệ số trong một thiết kế nghiên cứu cụ thể nhưng không phải mô hình dự đoán tốt nhất.

Khi đánh giá, phải nêu rõ câu hỏi là dự đoán, mô tả, kiểm định giả thuyết hay ước lượng tác động. Không chọn metric trước khi xác định mục tiêu.

## 2. Các giả định cần kiểm tra trước khi diễn giải

### 2.1. Định nghĩa target và đơn vị quan sát

Trước tiên cần xác định:

- Target là sự kiện nào và được đo trong khoảng thời gian nào?
- Một dòng dữ liệu đại diện cho người, giao dịch, thiết bị hay thời điểm?
- Các dòng có độc lập hay nhiều dòng thuộc cùng một thực thể?
- Feature có sẵn tại thời điểm dự đoán không?
- Nhãn đã trưởng thành hay còn bị trễ?

Nếu đơn vị quan sát không được xác định rõ, cả metric lẫn khoảng bất định đều có thể bị tính sai. Ví dụ, 10.000 giao dịch từ 100 khách hàng không tương đương 10.000 quan sát độc lập nếu các giao dịch của cùng khách hàng có tương quan.

### 2.2. Giả định về lấy mẫu và độc lập

Nhiều kiểm định và khoảng tin cậy dựa trên giả định quan sát độc lập hoặc một cấu trúc phụ thuộc đã được mô hình hóa. Các tình huống cần lưu ý:

- Repeated measures trên cùng người.
- Dữ liệu theo bệnh viện, cửa hàng hoặc thiết bị.
- Chuỗi thời gian có tự tương quan.
- Dữ liệu ghép cặp hoặc theo cụm.
- Nhiều cửa sổ thời gian chồng lấn.

Khi dữ liệu có nhóm, có thể dùng cluster-robust standard errors, hierarchical models, group bootstrap hoặc split theo group. Với chuỗi thời gian, dùng time-based validation và phương pháp bảo toàn thứ tự/phụ thuộc. Không dùng công thức standard error cho mẫu độc lập một cách máy móc.

### 2.3. Giả định về likelihood và phân phối

Mô hình xác suất thường giả định một dạng phân phối có điều kiện:

- Bernoulli hoặc Binomial cho target nhị phân hoặc số lần thành công.
- Poisson hoặc Negative Binomial cho count.
- Gaussian cho target liên tục trong một số mô hình.
- Gamma hoặc Log-normal cho target dương, lệch phải.
- Survival distributions cho thời gian đến sự kiện có censoring.

Chọn sai likelihood có thể làm xác suất, phương sai hoặc khoảng dự đoán sai. Ví dụ, dữ liệu count có overdispersion nhưng mô hình Poisson giả định variance bằng mean; dữ liệu thời gian chờ dương và lệch phải có thể không phù hợp với Gaussian.

Kiểm tra phân phối không chỉ bằng histogram target. Cần xem conditional residuals, độ phân tán theo feature và khả năng dự đoán ở các vùng quan trọng.

### 2.4. Link function và dạng quan hệ

Trong Generalized Linear Model (GLM), link function nối kỳ vọng của target với tuyến tính predictor:

\[
g(E[Y\mid X])=X\beta.
\]

Với Logistic Regression:

\[
\log\frac{P(Y=1\mid X)}{1-P(Y=1\mid X)}
=X\beta.
\]

Giả định tuyến tính nằm trên log-odds theo các feature đã đưa vào, không có nghĩa xác suất thay đổi tuyến tính theo feature. Nếu quan hệ phi tuyến hoặc có tương tác nhưng không được mô hình hóa, calibration và discrimination có thể suy giảm.

Có thể kiểm tra bằng residual plots, spline terms, interaction terms, calibration curves và so sánh trên validation. Mọi thay đổi feature hoặc dạng hàm cần được đánh giá lại ngoài mẫu.

### 2.5. Missingness và censoring

Giá trị thiếu có thể theo các cơ chế:

- MCAR: missingness không phụ thuộc dữ liệu quan sát hay không quan sát.
- MAR: missingness phụ thuộc dữ liệu đã quan sát.
- MNAR: missingness còn phụ thuộc giá trị chưa quan sát.

Không thể kết luận cơ chế missingness chỉ bằng cách nhìn tỷ lệ null. Nếu dữ liệu MNAR nhưng mô hình giả định MAR, suy luận tham số có thể bị lệch. Cần phân tích độ nhạy hoặc mô hình hóa cơ chế thiếu khi phù hợp.

Trong survival analysis, censoring không đồng nghĩa không có sự kiện. Đánh giá phải dùng phương pháp xử lý censoring phù hợp; không gán mọi quan sát bị censor là negative.

### 2.6. Priors và cấu trúc Bayesian

Trong mô hình Bayesian, posterior phụ thuộc likelihood và prior:

\[
p(\theta\mid D)\propto p(D\mid\theta)p(\theta).
\]

Prior có thể ổn định ước lượng khi dữ liệu ít, nhưng cũng có thể ảnh hưởng mạnh nếu dữ liệu yếu hoặc likelihood không nhận diện tốt tham số.

Cần báo:

- Prior được chọn và lý do.
- Mức nhạy của kết quả với prior hợp lý khác.
- Posterior distribution và khoảng credible.
- Chẩn đoán hội tụ và effective sample size.
- Posterior predictive checks.

Không chọn prior chỉ vì nó tạo kết quả mong muốn. Phân tích sensitivity là một phần của đánh giá suy luận.

## 3. Proper scoring rules: chấm chất lượng xác suất

### 3.1. Proper scoring rule là gì?

Một scoring rule là proper nếu kỳ vọng điểm số được tối ưu khi người dự báo công bố đúng phân phối xác suất thật của mình. Với quy ước loss càng thấp càng tốt, proper scoring rules khuyến khích dự báo xác suất trung thực thay vì cố tình quá tự tin hoặc quá dè dặt.

Hai metric phổ biến cho phân loại nhị phân là log loss và Brier score. Với dự báo phân phối liên tục, có thể dùng Continuous Ranked Probability Score (CRPS) hoặc các score phù hợp với mục tiêu.

### 3.2. Log loss

Với nhãn \(y_i\in\{0,1\}\) và xác suất dự đoán \(\hat p_i\):

\[
LogLoss=
-\frac{1}{n}\sum_{i=1}^{n}
\left[
y_i\log(\hat p_i)
+(1-y_i)\log(1-\hat p_i)
\right].
\]

Log loss phạt mạnh những dự đoán sai nhưng rất tự tin. Nếu nhãn là 1 nhưng mô hình dự đoán xác suất gần 0, loss rất lớn.

Trong tính toán, cần clip xác suất vào khoảng nhỏ tránh log(0). Giá trị clip phải được định nghĩa nhất quán và không dùng để che giấu xác suất cực đoan.

### 3.3. Brier score

Với xác suất dự đoán nhị phân:

\[
Brier=
\frac{1}{n}\sum_{i=1}^{n}(\hat p_i-y_i)^2.
\]

Brier score là mean squared error của xác suất. Giá trị thấp hơn tốt hơn; 0 là dự báo hoàn hảo trên tập đang xét.

Brier score phản ánh cả calibration và discrimination/resolution. Không nên xem nó là metric calibration thuần túy.

### 3.4. CRPS cho phân phối liên tục

Với phân phối dự báo \(F\) và quan sát thực \(y\):

\[
CRPS(F,y)=
\int_{-\infty}^{\infty}
\left(F(z)-\mathbf{1}(z\geq y)\right)^2 dz.
\]

CRPS đánh giá toàn bộ phân phối dự báo, kết hợp vị trí và độ phân tán. Giá trị thấp hơn tốt hơn.

Nếu phân phối được biểu diễn bằng các mẫu dự báo \(X_1,\ldots,X_M\), có thể xấp xỉ:

\[
CRPS\approx
\frac{1}{M}\sum_{m=1}^{M}|X_m-y|
-\frac{1}{2M^2}\sum_{m=1}^{M}\sum_{j=1}^{M}|X_m-X_j|.
\]

CRPS hữu ích khi mô hình trả về ensemble samples hoặc posterior predictive draws.

### 3.5. Pinball loss cho quantile

Nếu mô hình dự báo quantile mức \(\tau\), pinball loss:

\[
\rho_\tau(y-\hat q_\tau)=
\begin{cases}
\tau(y-\hat q_\tau), & y\geq\hat q_\tau,\\
(\tau-1)(y-\hat q_\tau), & y<\hat q_\tau.
\end{cases}
\]

Pinball loss đánh giá quantile dự báo. Ví dụ, quantile 0,9 nên có khoảng 90% quan sát thực không vượt quá dự báo đó nếu calibration đạt trên quần thể đánh giá.

### 3.6. Không so sánh các score khác thang đo một cách tùy tiện

Log loss, Brier score, CRPS và pinball loss có đơn vị và độ nhạy khác nhau. Không lấy giá trị 0,2 của Brier so với 0,5 của CRPS rồi kết luận metric đầu tốt hơn.

Chỉ so sánh các mô hình bằng cùng metric, cùng target, cùng tập đánh giá và cùng quy tắc xử lý. Nếu target được scale hoặc biến đổi, ghi rõ score được tính trên thang nào.

## 4. Discrimination không phải calibration

### 4.1. Discrimination

Discrimination đo khả năng xếp hạng các trường hợp theo mức độ có sự kiện.

- ROC-AUC đo xác suất một positive được xếp điểm cao hơn một negative được chọn ngẫu nhiên.
- PR-AUC tập trung vào precision và recall, thường hữu ích khi positive hiếm.

Một phép biến đổi đơn điệu tăng của score có thể giữ thứ tự và gần như giữ AUC nhưng thay đổi xác suất đáng kể.

### 4.2. Calibration

Một mô hình nhị phân được calibration lý tưởng nếu:

\[
P(Y=1\mid \hat p=p)=p.
\]

Trong nhóm các mẫu được dự đoán xác suất 0,7, tỷ lệ positive quan sát nên gần 70% nếu calibration phù hợp.

Calibration là thuộc tính của xác suất trong quần thể và giai đoạn đánh giá cụ thể. Nó có thể thay đổi theo nhóm, thời gian hoặc prevalence.

### 4.3. Reliability diagram

Quy trình:

1. Chia dự đoán thành các bins theo xác suất.
2. Tính mean predicted probability trong từng bin.
3. Tính observed event rate trong từng bin.
4. Vẽ observed rate theo mean predicted probability.

Đường lý tưởng nằm gần đường chéo 45 độ. Nếu điểm nằm dưới đường chéo, mô hình thường overpredict trong vùng đó; nếu nằm trên, mô hình thường underpredict.

Số lượng mẫu trong mỗi bin rất quan trọng. Bin có ít mẫu tạo tỷ lệ quan sát không ổn định. Nên hiển thị histogram hoặc số mẫu và khoảng tin cậy cho event rate.

### 4.4. Calibration intercept và slope

Một cách kiểm tra logistic calibration là fit:

\[
\operatorname{logit}P(Y=1)=
\alpha+\beta\operatorname{logit}(\hat p).
\]

- Calibration lý tưởng có \(\alpha=0\), \(\beta=1\).
- Intercept khác 0 thường phản ánh lệch mức tổng thể.
- Slope nhỏ hơn 1 thường gợi ý dự báo quá cực đoan.
- Slope lớn hơn 1 thường gợi ý dự báo chưa đủ cực đoan.

Ước lượng intercept và slope cần được thực hiện trên dữ liệu đánh giá độc lập. Không dùng cùng dữ liệu để fit calibration model rồi báo calibration như thể đó là kết quả ngoài mẫu.

### 4.5. Calibration toàn cục và theo nhóm

Một mô hình có thể calibration tốt tổng thể nhưng kém ở từng subgroup. Ví dụ, xác suất dự đoán trung bình 0,2 có thể đúng 20% trên toàn bộ dữ liệu, nhưng là 10% ở nhóm A và 35% ở nhóm B.

Nên kiểm tra theo các nhóm quan trọng:

- Khu vực, thiết bị hoặc nguồn dữ liệu.
- Thời gian hoặc cohort.
- Mức missingness.
- Nhóm target prevalence khác nhau.
- Nhóm nghiệp vụ cần quyết định riêng.

Khi chia quá nhiều bins hoặc subgroup, cần lưu ý multiple comparisons và số mẫu nhỏ. Không diễn giải một điểm lệch ngẫu nhiên như bằng chứng chắc chắn của bias.

## 5. Đánh giá phân phối dự báo và khoảng

### 5.1. Coverage

Với khoảng dự báo \([L_i,U_i]\), empirical coverage:

\[
\widehat{Coverage}=
\frac{1}{n}\sum_{i=1}^{n}
\mathbf{1}(L_i\leq y_i\leq U_i).
\]

Khoảng danh nghĩa 90% nên có coverage gần 90% trên dữ liệu phù hợp với giả định đánh giá. Sai lệch có thể do mô hình misspecified, dữ liệu shift, sample size nhỏ hoặc cách hiệu chỉnh không phù hợp.

### 5.2. Sharpness

Sharpness mô tả mức tập trung của phân phối dự báo, độc lập với kết quả thực tế. Với interval, có thể dùng mean width:

\[
\overline{Width}=
\frac{1}{n}\sum_{i=1}^{n}(U_i-L_i).
\]

Khoảng rộng hơn thường dễ đạt coverage hơn nhưng ít hữu ích. Mục tiêu là khoảng đủ hẹp trong khi vẫn đạt coverage phù hợp, không phải tối đa hóa coverage bằng cách tạo khoảng vô hạn.

### 5.3. Interval score

Với khoảng danh nghĩa \(1-\alpha\), interval score:

\[
IS_\alpha(L,U;y)=
(U-L)
+\frac{2}{\alpha}(L-y)\mathbf{1}(y<L)
+\frac{2}{\alpha}(y-U)\mathbf{1}(y>U).
\]

Score phạt độ rộng khoảng và phạt thêm khi quan sát nằm ngoài khoảng. Giá trị thấp hơn tốt hơn. Nó tạo cân bằng giữa sharpness và coverage.

### 5.4. Probability Integral Transform (PIT)

Với predictive CDF liên tục \(F_i\), tính:

\[
u_i=F_i(y_i).
\]

Nếu phân phối dự báo được calibration tốt và dữ liệu đánh giá phù hợp, PIT values thường gần Uniform(0,1).

Diễn giải histogram PIT:

- U-shape: phân phối dự báo thường quá hẹp.
- Hình chuông tập trung giữa: phân phối dự báo thường quá rộng.
- Lệch về một phía: có thể có bias hệ thống.
- Hình dạng phức tạp: có thể có misspecification hoặc hỗn hợp các nhóm khác nhau.

Với phân phối rời rạc, PIT cần biến thể randomized PIT hoặc kiểm tra phù hợp cho discrete predictive distributions. Không áp dụng diễn giải Uniform liên tục một cách máy móc cho count outcomes.

### 5.5. Coverage tổng thể có thể che giấu sai lệch có điều kiện

Một khoảng có coverage 90% toàn cục có thể chỉ bao phủ 70% ở nhóm target lớn và 99% ở nhóm target nhỏ. Vì vậy, hãy xem coverage theo:

- Quantile của target.
- Giá trị dự đoán.
- Thời gian.
- Khu vực hoặc nguồn dữ liệu.
- Nhóm có missingness cao.

Coverage theo subgroup có độ bất định riêng. Báo số mẫu và khoảng tin cậy, không chỉ tỷ lệ phần trăm.

## 6. Kiểm tra giả định và độ phù hợp mô hình

### 6.1. Residual diagnostics

Với hồi quy, residual:

\[
e_i=y_i-\hat y_i.
\]

Kiểm tra residual theo predicted values và feature:

- Pattern cong có thể cho thấy dạng hàm chưa phù hợp.
- Hình phễu có thể cho thấy heteroscedasticity.
- Cụm lệch có thể cho thấy thiếu biến hoặc nhóm chưa mô hình hóa.
- Autocorrelation có thể cho thấy phụ thuộc thời gian chưa được xử lý.

Residual không nhất thiết phải Gaussian trong mọi mô hình dự đoán. Điều quan trọng là giả định nào được dùng để suy luận hoặc tạo khoảng và giả định đó có hợp lý hay không.

### 6.2. Overdispersion

Với Poisson regression, mô hình cơ bản giả định:

\[
Var(Y\mid X)=E(Y\mid X).
\]

Nếu variance lớn hơn mean có hệ thống, có thể có overdispersion. Standard errors và khoảng suy luận từ Poisson đơn giản có thể quá lạc quan. Cân nhắc quasi-Poisson, Negative Binomial hoặc cấu trúc random effects nếu phù hợp.

Không chọn Negative Binomial chỉ vì metric ngoài mẫu nhỉnh hơn một chút; cần xem cơ chế sinh dữ liệu, chẩn đoán và độ ổn định kết luận.

### 6.3. Kiểm tra phụ thuộc

Với dữ liệu theo thời gian, kiểm tra:

- Residual autocorrelation.
- Seasonal patterns còn lại.
- Sai số theo horizon dự báo.
- Coverage theo thời điểm.

Với dữ liệu theo nhóm, kiểm tra:

- Residual giữa các group.
- Random effects hoặc intraclass correlation.
- Metric theo từng group.
- Khả năng tổng quát hóa sang group chưa thấy.

### 6.4. Posterior predictive checks

Trong Bayesian modeling, từ posterior draws \(\theta^{(s)}\), sinh dữ liệu tái tạo:

\[
y^{rep,(s)}\sim p(y\mid\theta^{(s)}).
\]

So sánh các thống kê của dữ liệu quan sát với dữ liệu tái tạo:

- Mean, variance, quantiles.
- Số lượng zero hoặc extreme values.
- Tần suất sự kiện theo nhóm.
- Correlation hoặc temporal patterns.

Nếu dữ liệu quan sát thường nằm ngoài pattern mà posterior predictive samples tạo ra, mô hình có thể thiếu cấu trúc quan trọng.

Posterior predictive p-value không giống p-value tần suất cổ điển và thường có xu hướng bảo thủ. Dùng nó như một chẩn đoán mô hình, không diễn giải như kiểm định có mức sai lầm loại I chuẩn.

### 6.5. Hội tụ và nhận diện tham số

Với MCMC, cần xem:

- Trace plots của các chain.
- \(\hat R\) gần 1.
- Effective sample size.
- Divergent transitions nếu dùng Hamiltonian Monte Carlo.
- Autocorrelation và mixing.

Hội tụ tốt không bảo đảm mô hình đúng; nó chỉ cho biết thuật toán có vẻ đã khám phá posterior mục tiêu. Tham số có thể vẫn không identifiable hoặc prior chi phối quá mạnh.

## 7. Khoảng bất định và chất lượng suy luận

### 7.1. Confidence interval

Trong frequentist inference, confidence interval 95% là thủ tục mà nếu lặp lại nghiên cứu nhiều lần dưới giả định mô hình, khoảng được tạo sẽ chứa tham số thật khoảng 95% số lần.

Không diễn giải một khoảng đã quan sát là xác suất 95% tham số cố định nằm trong khoảng đó.

### 7.2. Credible interval

Trong Bayesian inference, credible interval 95% chứa 95% posterior probability của tham số theo likelihood và prior đã chọn:

\[
P(\theta\in C\mid D)=0.95.
\]

Diễn giải này phụ thuộc mô hình và prior. Credible interval không tự động có coverage frequentist 95% dưới mọi cơ chế sinh dữ liệu.

### 7.3. Prediction interval

Prediction interval mô tả bất định của một quan sát mới, bao gồm biến động của target quanh tham số hoặc hàm trung bình. Nó thường rộng hơn khoảng cho tham số hoặc mean prediction.

Phải ghi rõ khoảng đang mô tả:

- Tham số.
- Giá trị trung bình có điều kiện.
- Một quan sát mới.
- Quantile hoặc một đại lượng khác.

Không gọi mọi dải quanh dự đoán là confidence interval.

### 7.4. Sensitivity analysis

Kết luận có thể phụ thuộc:

- Prior.
- Likelihood.
- Cách xử lý missing data.
- Feature set.
- Định nghĩa outlier.
- Cách chia train/test.
- Giả định independence hoặc functional form.

Thực hiện sensitivity analysis bằng cách thay đổi một giả định hợp lý tại một thời điểm, rồi ghi lại kết luận có thay đổi hay không. Nếu kết luận chỉ đúng dưới một cấu hình hẹp, cần nói rõ giới hạn đó.

### 7.5. Statistical significance và practical significance

P-value nhỏ không đồng nghĩa tác động lớn hoặc có ý nghĩa nghiệp vụ. Với dữ liệu rất lớn, một hiệu ứng nhỏ có thể có p-value rất nhỏ.

Báo cáo nên có:

- Ước lượng hiệu ứng.
- Khoảng bất định.
- Đơn vị và thang đo.
- Mức tác động thực tế.
- Giả định và thiết kế nghiên cứu.

Không chỉ báo có/không có ý nghĩa thống kê.

## 8. So sánh mô hình xác suất trong thực nghiệm

### 8.1. So sánh trên cùng các quan sát

Khi so sánh hai mô hình A và B, dùng cùng tập test và cùng các mẫu có nhãn hợp lệ. Với mỗi mẫu i, tính chênh lệch loss:

\[
d_i=L_A(i)-L_B(i).
\]

Trung bình:

\[
\bar d=\frac{1}{n}\sum_{i=1}^{n}d_i.
\]

Nếu loss càng thấp càng tốt:

- \(\bar d>0\): B có loss trung bình thấp hơn A.
- \(\bar d<0\): A có loss trung bình thấp hơn B.

So sánh paired giúp loại bớt biến động do hai mô hình được đánh giá trên các mẫu khác nhau.

### 8.2. Khoảng bất định của chênh lệch

Có thể dùng paired bootstrap:

1. Lấy mẫu các chỉ số test có hoàn lại.
2. Giữ cặp loss A và B của cùng một chỉ số.
3. Tính mean difference trên bootstrap sample.
4. Lặp lại nhiều lần.
5. Dùng quantiles để mô tả độ bất định của chênh lệch.

Nếu dữ liệu có group, resample theo group. Nếu là chuỗi thời gian, dùng block hoặc phương pháp phù hợp với phụ thuộc. Bootstrap từng dòng độc lập có thể làm khoảng quá hẹp.

### 8.3. Cross-validation và nested CV

Cross-validation ước lượng hiệu quả trên nhiều fold. Nếu dùng cùng CV để vừa chọn siêu tham số vừa báo score như kết quả cuối, ước lượng có thể lạc quan.

Nested CV dùng:

- Inner loop: chọn model và hyperparameters.
- Outer loop: đánh giá quy trình lựa chọn trên fold chưa tham gia tuning.

Nếu có test độc lập đủ đại diện, có thể tuning trên development data và chỉ đánh giá test một lần cuối.

### 8.4. Multiple comparisons

Khi thử nhiều mô hình, metric, subgroup hoặc giả thuyết, xác suất thấy một kết quả tốt do ngẫu nhiên tăng lên.

Biện pháp:

- Xác định metric chính trước khi xem test.
- Giới hạn số giả thuyết chính.
- Dùng validation cho model selection.
- Điều chỉnh multiple testing khi thực hiện nhiều kiểm định xác nhận.
- Báo cả kết quả không có ý nghĩa hoặc không cải thiện.

Không chọn mô hình chỉ vì một subgroup nhỏ có score tốt nhất trong hàng trăm subgroup đã thử.

### 8.5. Kết hợp score và kiểm tra giả định

Một mô hình có log loss tốt hơn nhưng residual có autocorrelation mạnh có thể không phù hợp cho suy luận hoặc khoảng dự báo trong tương lai. Một mô hình Bayesian có posterior predictive fit hợp lý nhưng prior sensitivity cao cần được báo rõ.

So sánh mô hình nên kết hợp:

- Proper scoring rule ngoài mẫu.
- Calibration hoặc PIT.
- Coverage và sharpness.
- Residual/posterior predictive diagnostics.
- Stability của tham số hoặc kết luận.
- Hiệu quả theo nhóm và theo thời gian.

## 9. Ví dụ Python: đánh giá xác suất phân loại

Ví dụ giả định y_test là nhãn nhị phân, còn p_a và p_b là xác suất positive do hai mô hình tạo trên cùng test observations. Xác suất cần nằm trong [0,1] và cùng thứ tự mẫu.

### 9.1. Tính log loss, Brier và AUC

~~~python
import numpy as np
from sklearn.metrics import (
    log_loss,
    brier_score_loss,
    roc_auc_score,
)

def evaluate_binary_probabilities(y_true, probability):
    probability = np.asarray(probability, dtype=float)
    y_true = np.asarray(y_true)

    if not np.isfinite(probability).all():
        raise ValueError("Probabilities must be finite")
    if ((probability < 0) | (probability > 1)).any():
        raise ValueError("Probabilities must be in [0, 1]")
    if set(np.unique(y_true)) - {0, 1}:
        raise ValueError("This example expects binary labels 0 and 1")

    return {
        "log_loss": log_loss(y_true, probability, labels=[0, 1]),
        "brier": brier_score_loss(y_true, probability),
        "roc_auc": roc_auc_score(y_true, probability),
    }

scores_a = evaluate_binary_probabilities(y_test, p_a)
scores_b = evaluate_binary_probabilities(y_test, p_b)

print("Model A:", scores_a)
print("Model B:", scores_b)
~~~

ROC-AUC không xác định nếu test chỉ có một lớp. Khi đó cần sửa thiết kế đánh giá hoặc báo metric phù hợp, không tự gán AUC bằng 0,5.

### 9.2. Reliability diagram

~~~python
import matplotlib.pyplot as plt
from sklearn.calibration import calibration_curve

observed_rate, mean_probability = calibration_curve(
    y_test,
    p_a,
    n_bins=10,
    strategy="quantile",
)

plt.plot(mean_probability, observed_rate, marker="o")
plt.plot([0, 1], [0, 1], linestyle="--")
plt.xlabel("Mean predicted probability")
plt.ylabel("Observed event rate")
plt.title("Reliability diagram")
plt.show()
~~~

Quantile bins giúp số mẫu mỗi bin tương đối cân bằng, nhưng vị trí bin phụ thuộc dữ liệu. Nên báo số mẫu mỗi bin và có thể dùng bootstrap hoặc binomial intervals để thể hiện bất định của observed rate.

### 9.3. Paired bootstrap cho chênh lệch Brier score

~~~python
import numpy as np

def paired_bootstrap_brier_difference(
    y_true,
    probability_a,
    probability_b,
    n_boot=2000,
    seed=42,
):
    y_true = np.asarray(y_true)
    probability_a = np.asarray(probability_a)
    probability_b = np.asarray(probability_b)

    if not (
        len(y_true) == len(probability_a) == len(probability_b)
    ):
        raise ValueError("All arrays must have the same length")

    loss_a = (probability_a - y_true) ** 2
    loss_b = (probability_b - y_true) ** 2
    paired_difference = loss_a - loss_b

    rng = np.random.default_rng(seed)
    n = len(y_true)
    differences = np.empty(n_boot)

    for b in range(n_boot):
        indices = rng.integers(0, n, size=n)
        differences[b] = paired_difference[indices].mean()

    return {
        "mean_difference": paired_difference.mean(),
        "interval_95": np.quantile(
            differences, [0.025, 0.975]
        ),
    }

comparison = paired_bootstrap_brier_difference(
    y_test, p_a, p_b
)
print(comparison)
~~~

Quy ước ở đây là loss A trừ loss B. Giá trị dương có lợi cho B. Đoạn mã giả định test observations độc lập; nếu nhiều dòng thuộc cùng người hoặc có phụ thuộc thời gian, cần thay cách resample.

## 10. Ví dụ tính tay và diễn giải

### 10.1. Hai mô hình có xác suất khác nhau

Giả sử bốn nhãn thực tế:

\[
y=[1,0,1,0].
\]

Hai mô hình dự đoán:

\[
p_A=[0.9,0.2,0.6,0.1],
\]

\[
p_B=[0.7,0.1,0.8,0.3].
\]

Brier score của A:

\[
\frac{(0.9-1)^2+(0.2-0)^2+(0.6-1)^2+(0.1-0)^2}{4}
=0.055.
\]

Brier score của B:

\[
\frac{(0.7-1)^2+(0.1-0)^2+(0.8-1)^2+(0.3-0)^2}{4}
=0.0575.
\]

Log loss xấp xỉ:

| Mô hình | Brier score | Log loss |
| --- | ---: | ---: |
| A | 0,0550 | 0,2362 |
| B | 0,0575 | 0,2605 |

Trên bốn quan sát này, A có loss thấp hơn theo cả hai score. Tuy nhiên, n=4 quá nhỏ để kết luận A tốt hơn trong quần thể. Cần tập test lớn hơn và khoảng bất định của chênh lệch.

### 10.2. Vì sao accuracy có thể che giấu vấn đề?

Với threshold 0,5:

- A dự đoán nhãn [1,0,1,0].
- B cũng dự đoán nhãn [1,0,1,0].

Accuracy của hai mô hình đều là 100% trên ví dụ này, nhưng xác suất và proper scores khác nhau. Accuracy không đánh giá mô hình có dự đoán xác suất 0,6 hay 0,99 phù hợp với tần suất hay không.

### 10.3. Calibration không thể kết luận từ vài điểm

Reliability diagram với bốn điểm có quá ít mẫu cho mỗi bin. Không nên kết luận calibration chỉ từ ví dụ này. Ví dụ chỉ minh họa phép tính loss, không phải bằng chứng về hiệu chuẩn hoặc khả năng tổng quát hóa.

## 11. Các lỗi diễn giải thường gặp

1. **Dùng ROC-AUC để kết luận calibration:** AUC đo discrimination, không đánh giá trực tiếp xác suất có đúng tần suất hay không.
2. **Dùng accuracy để so sánh xác suất:** threshold làm mất thông tin về mức độ tự tin.
3. **Chỉ báo Brier hoặc log loss tổng thể:** có thể che giấu calibration kém ở subgroup.
4. **Tối đa hóa coverage mà bỏ qua width:** khoảng rộng có thể bao phủ nhiều nhưng không hữu ích.
5. **Gọi credible interval là confidence interval:** hai cách diễn giải xác suất khác nhau.
6. **Bỏ qua phụ thuộc:** standard errors và bootstrap theo dòng có thể quá nhỏ khi dữ liệu theo cụm hoặc thời gian.
7. **Tin posterior predictive p-value như p-value cổ điển:** hai đại lượng có cách diễn giải khác nhau.
8. **Chọn metric sau khi xem test:** tạo selection bias và làm kết quả lạc quan.
9. **Bỏ qua prior sensitivity:** posterior có thể bị prior chi phối khi dữ liệu ít.
10. **Nhầm significance với importance:** p-value nhỏ không đảm bảo tác động có ý nghĩa thực tế.
11. **Không báo số mẫu trong bins:** calibration plots có thể gây hiểu nhầm khi bins quá nhỏ.
12. **Không phân biệt prediction và inference:** mô hình dự đoán tốt không tự động hỗ trợ kết luận nhân quả.

## 12. Quy trình đánh giá đầu-cuối

~~~mermaid
flowchart TD
    A["Xác định câu hỏi: prediction hay inference"] --> B["Định nghĩa target, đơn vị và thời điểm"]
    B --> C["Ghi rõ likelihood, link và giả định phụ thuộc"]
    C --> D["Chọn split và metric chính trước khi đánh giá"]
    D --> E["Fit mô hình trên development data"]
    E --> F["Đánh giá proper scores và discrimination"]
    F --> G["Kiểm tra calibration, PIT, coverage và width"]
    G --> H["Kiểm tra residual và posterior predictive fit"]
    H --> I["So sánh paired và ước lượng bất định"]
    I --> J["Sensitivity analysis và kiểm tra subgroup"]
    J --> K["Báo cáo kết luận cùng giới hạn áp dụng"]
~~~

Checklist:

1. Câu hỏi đánh giá đã được xác định là prediction, inference hay cả hai chưa?
2. Target, prediction horizon và đơn vị quan sát có rõ không?
3. Split có bảo toàn group/time structure cần thiết không?
4. Likelihood, link function và giả định phụ thuộc đã được nêu chưa?
5. Proper scoring rule chính có được chọn trước khi xem test không?
6. Discrimination và calibration có được báo riêng không?
7. Calibration bins có số mẫu và khoảng bất định không?
8. Coverage được xem cùng sharpness/width chưa?
9. Residual hoặc posterior predictive checks có phát hiện pattern chưa giải thích không?
10. Khoảng được gọi đúng là confidence, credible hay prediction interval chưa?
11. Prior, missingness và giả định mô hình có sensitivity analysis phù hợp chưa?
12. Chênh lệch metric có được đánh giá paired và có khoảng bất định không?
13. Multiple comparisons và model selection có được kiểm soát không?
14. Kết luận có nêu rõ phạm vi và giới hạn tổng quát hóa không?

## 13. Bài tập tự luyện

Hãy tự giải trước khi xem phần tự đối chiếu.

### Bài 1 — Discrimination và calibration

Hai mô hình có ROC-AUC gần như nhau. Mô hình A có log loss 0,42, mô hình B có log loss 0,61.

a. Hai mô hình giống nhau ở khía cạnh nào?

b. Khác biệt log loss gợi ý điều gì?

c. Cần xem thêm biểu đồ hoặc kiểm tra nào?

### Bài 2 — Proper scoring rules

Nhãn thực là y=1. Mô hình A dự đoán 0,9; mô hình B dự đoán 0,6.

a. Tính Brier loss của từng mô hình.

b. Mô hình nào có Brier loss thấp hơn?

c. Nếu y=0, mô hình nào bị phạt nặng hơn?

### Bài 3 — Coverage và sharpness

Hai mô hình dự báo khoảng danh nghĩa 90%:

- A có coverage 92%, mean width 20.
- B có coverage 91%, mean width 8.

a. Mô hình nào có khoảng hẹp hơn?

b. Có thể kết luận B tốt hơn chỉ từ hai con số không?

c. Cần kiểm tra gì thêm?

### Bài 4 — Giả định độc lập

Một tập dữ liệu có 5.000 giao dịch từ 80 khách hàng. Nhóm dùng bootstrap từng giao dịch độc lập để tạo khoảng tin cậy cho chênh lệch Brier score.

a. Giả định nào có thể bị vi phạm?

b. Vì sao khoảng có thể quá hẹp?

c. Nên resample theo đơn vị nào nếu muốn suy rộng sang khách hàng mới?

### Bài 5 — Bayesian inference

Posterior mean của một hệ số là 0,4 và 95% credible interval là [0,1; 0,7].

a. Diễn giải đúng credible interval.

b. Vì sao không gọi nó là confidence interval frequentist?

c. Nêu hai kiểm tra cần thực hiện trước khi kết luận.

### Bài 6 — So sánh thực nghiệm

Nhóm thử 30 cấu hình và chọn cấu hình có log loss thấp nhất trên test set.

a. Vấn đề phương pháp luận là gì?

b. Nên chọn cấu hình trên dữ liệu nào?

c. Làm sao đánh giá quy trình lựa chọn một cách ít thiên lệch hơn?

### Gợi ý tự đối chiếu

**Bài 1.** a. Khả năng xếp hạng/discrimination gần nhau. b. A có chất lượng xác suất tổng thể tốt hơn theo log loss trên tập đã đánh giá, có thể do calibration hoặc độ tự tin tốt hơn. c. Reliability diagram, calibration intercept/slope, Brier score và phân tích theo subgroup.

**Bài 2.** a. Với y=1, Brier A = (0,9-1)^2 = 0,01; B = (0,6-1)^2 = 0,16. b. A thấp hơn. c. Với y=0, A loss 0,81 và B loss 0,36; A bị phạt nặng hơn vì dự đoán positive rất tự tin nhưng sai.

**Bài 3.** a. B có khoảng hẹp hơn. b. Chưa. Cần biết coverage có bất định bao nhiêu, test có đại diện không và coverage theo subgroup. c. Interval score, coverage theo nhóm/thời gian, số mẫu và khoảng tin cậy của coverage.

**Bài 4.** a. Các giao dịch cùng khách hàng có thể tương quan. b. Bootstrap từng dòng giả vờ có 5.000 đơn vị độc lập dù chỉ có 80 cụm độc lập, nên thường đánh giá thấp biến động giữa khách hàng. c. Resample khách hàng theo cluster.

**Bài 5.** a. Theo posterior và prior đã chọn, 95% posterior mass của hệ số nằm trong [0,1; 0,7]. b. Confidence interval có diễn giải theo tần suất lặp lại của thủ tục, không phải xác suất posterior của tham số. c. Kiểm tra prior sensitivity, MCMC convergence/ESS, posterior predictive fit và identifiability.

**Bài 6.** a. Test đã tham gia model selection nên log loss thấp nhất bị optimistic. b. Chọn cấu hình trên validation hoặc inner CV trong development set. c. Dùng nested CV hoặc một test độc lập chỉ mở sau khi toàn bộ quy trình đã được chốt.

## Tổng kết

Đánh giá mô hình xác suất cần xem discrimination, calibration, sharpness và mức độ phù hợp của giả định. Log loss, Brier score, CRPS và pinball loss đánh giá chất lượng xác suất hoặc phân phối dự báo theo những cách khác nhau; ROC-AUC chỉ phản ánh khả năng xếp hạng. Reliability diagrams, calibration slope/intercept, PIT, coverage và interval width giúp tìm ra dự báo quá tự tin, quá rộng hoặc sai có điều kiện. Với mô hình suy luận, cần kiểm tra độc lập, likelihood, link function, missingness, prior, residual và posterior predictive fit; đồng thời phân biệt confidence interval, credible interval và prediction interval. So sánh thực nghiệm phải dùng cùng quan sát ngoài mẫu, paired differences, khoảng bất định và kiểm soát multiple comparisons. Kết luận tốt không chỉ nêu mô hình nào có score thấp hơn mà còn giải thích giả định nào được hỗ trợ, nhóm nào còn rủi ro và phạm vi nào kết quả có thể áp dụng.
