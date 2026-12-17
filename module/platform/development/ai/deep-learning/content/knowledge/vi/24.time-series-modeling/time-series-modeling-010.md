# Ước lượng phân phối dự báo, quantile và khoảng dự báo

## 1. Từ dự báo một con số đến dự báo bất định

Giả sử một hệ thống cần dự báo nhu cầu điện trong 24 giờ tiếp theo. Một mô hình điểm có thể trả về 1.200 kWh cho giờ 18. Con số đó hữu ích để lập kế hoạch cơ bản, nhưng người vận hành còn cần biết nhu cầu thực tế có thể thấp hơn hoặc cao hơn bao nhiêu. Nếu mức tiêu thụ có thể dao động mạnh, một dự báo điểm duy nhất không thể hiện đầy đủ rủi ro.

**Probabilistic forecasting** (dự báo xác suất) mô tả phân phối của giá trị tương lai có điều kiện trên thông tin hiện tại. Thay vì chỉ dự báo một giá trị, mô hình ước lượng xác suất cho nhiều kết quả có thể xảy ra. Từ phân phối đó, ta có thể lấy mean, median, quantile, prediction interval hoặc tạo các kịch bản tương lai.

Trong chương **Chuỗi thời gian** của module **AI_DEEP_LEARNING**, bài học này trình bày cách ước lượng phân phối dự báo, quantile và khoảng dự báo. Module tập trung thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị; đồng thời so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu qua kết quả thực nghiệm. Với chuỗi thời gian, điều đó có nghĩa là kiểm tra cả chất lượng dự báo trung tâm lẫn độ tin cậy của bất định trên các giai đoạn tương lai, có kiểm soát data leakage.

> **Nguyên tắc:** Dự báo điểm trả lời “giá trị nào là đại diện?”. Dự báo xác suất trả lời “những giá trị nào có thể xảy ra và mức độ bất định ra sao?”. Khoảng dự báo là một cách tóm tắt phân phối, không phải bảo đảm rằng mọi quan sát tương lai đều nằm trong khoảng.

### 1.1. Ví dụ nhu cầu điện

Với một giờ cụ thể, mô hình có thể ước lượng:

- Median (quantile 0,5): 1.200 kWh.
- Quantile 0,1: 1.050 kWh.
- Quantile 0,9: 1.430 kWh.

Khoảng từ quantile 0,1 đến quantile 0,9 là khoảng dự báo trung tâm 80% theo mô hình. Nếu mô hình được hiệu chỉnh tốt trên dữ liệu tương lai cùng phân phối, khoảng này sẽ chứa giá trị thực tế xấp xỉ 80% số lần theo protocol đánh giá. Nếu chỉ đạt coverage 60%, mô hình đang quá tự tin hoặc dữ liệu đã thay đổi.

### 1.2. Mục tiêu học tập

Sau bài này, người học có thể:

- Phân biệt point forecast, predictive distribution, quantile và prediction interval.
- Giải thích aleatoric uncertainty và epistemic uncertainty.
- Huấn luyện quantile regression bằng pinball loss.
- Ước lượng phân phối bằng likelihood như Gaussian, Student-t hoặc phân phối đếm.
- Đánh giá calibration, coverage, sharpness, CRPS và interval score.
- Hiệu chỉnh khoảng dự báo bằng calibration set hoặc conformal prediction.
- Thiết kế backtesting theo thời gian, tránh leakage giữa train và test.
- Triển khai mô hình dự báo nhiều horizon bằng PyTorch.

## 2. Các đối tượng cần phân biệt

### 2.1. Point forecast

Với chuỗi quan sát \(y_1,\ldots,y_t\), mô hình dự báo giá trị tương lai:

\[
\hat y_{t+h|t}=f_\theta(\mathcal I_t,h),
\]

trong đó \(\mathcal I_t\) là thông tin được phép sử dụng tại thời điểm dự báo \(t\), còn \(h\) là forecast horizon.

Point forecast có thể là:

- Conditional mean: \(\mathbb E[Y_{t+h}\mid\mathcal I_t]\).
- Conditional median: quantile 0,5.
- Một quantile khác nếu chi phí sai số bất đối xứng.

MSE thường khuyến khích dự báo conditional mean; MAE khuyến khích conditional median. Vì vậy, “dự báo điểm tốt nhất” phụ thuộc hàm mất mát và chi phí của sai số.

### 2.2. Predictive distribution

Phân phối dự báo có điều kiện:

\[
\boxed{
F_{t,h}(y)=
P(Y_{t+h}\le y\mid\mathcal I_t).
}
\]

Đây là hàm phân phối tích lũy (CDF). Nếu phân phối liên tục, mật độ xác suất là:

\[
f_{t,h}(y)=\frac{\partial F_{t,h}(y)}{\partial y}.
\]

Mô hình có thể tham số hóa trực tiếp phân phối (ví dụ Gaussian), dự báo nhiều quantile hoặc tạo mẫu từ một mô hình sinh. Mỗi cách có ưu điểm và giả định riêng.

### 2.3. Quantile

Quantile mức \(\tau\in(0,1)\) là giá trị \(q_\tau\) sao cho:

\[
\boxed{
q_\tau=F^{-1}(\tau)
=\inf\{y:F(y)\ge\tau\}.
}
\]

Ví dụ:

- \(q_{0.1}\): khoảng 10% xác suất nằm ở phía dưới quantile này.
- \(q_{0.5}\): median.
- \(q_{0.9}\): khoảng 90% xác suất nằm ở phía dưới quantile này.

Với phân phối liên tục, \(P(Y\le q_\tau)=\tau\) nếu quantile được xác định chính xác. Với phân phối rời rạc, có thể không đạt đúng bằng \(\tau\) do xác suất tập trung tại một điểm; định nghĩa infimum ở trên vẫn dùng được.

### 2.4. Prediction interval

Khoảng dự báo mức danh nghĩa \(1-\alpha\) thường được biểu diễn:

\[
\boxed{
[L_{t,h},U_{t,h}]
=[q_{\alpha/2},q_{1-\alpha/2}].
}
\]

Ví dụ \(\alpha=0.2\) cho khoảng trung tâm 80%, lấy quantile 0,1 và 0,9. Với khoảng equal-tailed, mỗi đuôi phân phối có xác suất danh nghĩa \(\alpha/2\) trong trường hợp liên tục và mô hình đúng.

Không phải mọi prediction interval đều đối xứng quanh mean hoặc median. Phân phối lệch phải có thể có khoảng lệch; điều này thường quan trọng với nhu cầu, lưu lượng, thời gian chờ và doanh thu.

### 2.5. Prediction interval và confidence interval

Hai khái niệm thường bị nhầm:

- **Prediction interval:** khoảng dự báo cho một quan sát tương lai, bao gồm biến thiên của chính quá trình sinh dữ liệu và bất định mô hình theo phương pháp đã dùng.
- **Confidence interval:** khoảng bất định cho một tham số hoặc đại lượng ước lượng (ví dụ mean có điều kiện), phản ánh sai số lấy mẫu/ước lượng theo thủ tục thống kê.

Prediction interval cho quan sát mới thường rộng hơn confidence interval của mean vì quan sát mới còn chịu nhiễu ngẫu nhiên.

## 3. Hai nguồn bất định trong dự báo

### 3.1. Aleatoric uncertainty

Aleatoric uncertainty là biến thiên vốn có của quá trình dữ liệu, chẳng hạn nhu cầu điện dao động do hành vi người dùng, thời tiết hoặc sự kiện không quan sát được. Ngay cả khi biết đúng tham số của mô hình, một phần biến thiên này vẫn còn.

Mô hình xác suất có thể biểu diễn aleatoric uncertainty bằng phương sai có điều kiện, scale của phân phối hoặc độ rộng của quantile/interval. Nếu biến thiên thay đổi theo thời gian hoặc ngữ cảnh, mô hình nên cho phép uncertainty thay đổi theo input (heteroscedasticity).

### 3.2. Epistemic uncertainty

Epistemic uncertainty đến từ việc mô hình chưa biết đủ về quy luật sinh dữ liệu: dữ liệu ít, miền mới, tham số chưa chắc chắn hoặc kiến trúc không phù hợp. Có thể giảm bằng dữ liệu đại diện hơn, mô hình tốt hơn hoặc cập nhật khi có quan sát mới.

Một số cách khảo sát epistemic uncertainty:

- Deep ensembles: huấn luyện nhiều mô hình với seed/khởi tạo hoặc bootstrap khác nhau.
- Bayesian neural networks: mô hình hóa phân phối trên trọng số.
- MC dropout: lấy nhiều dự báo với dropout còn bật theo phương pháp đã định.
- Phân tích độ bất định theo miền hoặc theo khoảng cách với dữ liệu train.

### 3.3. Tổng hợp bất định

Với ensemble, mỗi mô hình có thể dự báo một phân phối. Predictive distribution tổng hợp là mixture của các phân phối thành viên:

\[
p(y\mid x,\mathcal D)
\approx\frac{1}{M}\sum_{m=1}^{M}
p(y\mid x,\theta_m).
\]

Phương sai tổng có thể phân rã thành trung bình phương sai trong mô hình (aleatoric) và phương sai giữa các dự báo trung bình (một chỉ báo epistemic):

\[
\operatorname{Var}(Y)
=\mathbb E_m[\operatorname{Var}(Y\mid\theta_m)]
+\operatorname{Var}_m(\mathbb E[Y\mid\theta_m]).
\]

Đây là phân rã hữu ích trong thiết lập ensemble, nhưng không có nghĩa mọi nguồn bất định thực tế đều được mô hình hóa đầy đủ. Ensemble cùng kiến trúc và cùng dữ liệu vẫn có thể chia sẻ sai lệch.

## 4. Ước lượng phân phối dự báo bằng likelihood

### 4.1. Gaussian likelihood

Một mô hình có thể dự báo mean \(\mu_\theta(x)\) và scale \(\sigma_\theta(x)>0\):

\[
Y\mid x\sim\mathcal N(\mu_\theta(x),\sigma_\theta^2(x)).
\]

Negative log-likelihood cho một quan sát:

\[
\boxed{
\mathcal L_{\mathrm{NLL}}
=\frac12\log(2\pi\sigma^2)
+\frac{(y-\mu)^2}{2\sigma^2}.
}
\]

Mạng thường dự báo log variance hoặc log scale để bảo đảm phương sai dương, ví dụ \(\sigma=\operatorname{softplus}(s)+\epsilon\). NLL phạt mô hình nếu scale quá nhỏ nhưng dự báo sai; nếu scale quá lớn, thành phần log-scale làm loss tăng.

### 4.2. Khi Gaussian không phù hợp

Gaussian đối xứng và có đuôi mỏng hơn nhiều phân phối thực tế. Nếu residual lệch, có đuôi nặng hoặc có outlier, khoảng dự báo Gaussian có thể quá hẹp ở vùng cực trị.

Các lựa chọn:

- Student-t: đuôi nặng hơn, phù hợp dữ liệu có outlier.
- Laplace: likelihood liên quan absolute error, có đuôi dày hơn Gaussian.
- Log-normal hoặc Gamma: biến dương và lệch phải.
- Poisson: biến đếm với mean/variance bằng nhau theo mô hình cơ bản.
- Negative Binomial: biến đếm có overdispersion.
- Zero-inflated/hurdle models: khi có nhiều số 0 hơn phân phối cơ sở dự kiến.

Chọn phân phối dựa trên miền giá trị, cơ chế sinh dữ liệu và kiểm tra residual; không chọn chỉ vì code thuận tiện.

### 4.3. Phân phối đếm

Với dữ liệu đếm \(Y\in\{0,1,2,\ldots\}\), Poisson:

\[
P(Y=y\mid\lambda)=
\frac{e^{-\lambda}\lambda^y}{y!},
\qquad \lambda>0.
\]

Poisson có \(\mathbb E[Y]=\operatorname{Var}(Y)=\lambda\). Nếu dữ liệu có phương sai lớn hơn mean đáng kể (overdispersion), Negative Binomial thường linh hoạt hơn. Dự báo số khách, số sự cố hoặc số đơn hàng cần phân phối hỗ trợ giá trị không âm/nguyên thay vì Gaussian tùy tiện.

### 4.4. Lấy quantile từ phân phối tham số

Nếu mô hình dự báo Gaussian \((\mu,\sigma)\), quantile:

\[
q_\tau=\mu+\sigma\Phi^{-1}(\tau),
\]

với \(\Phi^{-1}\) là inverse CDF của chuẩn tắc.

Với Student-t, Poisson hoặc Negative Binomial, dùng inverse CDF tương ứng hoặc hàm quantile của thư viện. Không lấy \(\mu\pm1.96\sigma\) cho mọi phân phối; hệ số này gắn với giả định Gaussian và khoảng hai phía 95% đối xứng.

## 5. Quantile regression

### 5.1. Vì sao dự báo quantile?

Trong nhiều ứng dụng, sai số dự báo thấp và cao có chi phí khác nhau. Ví dụ:

- Dự báo thiếu hàng có thể gây mất doanh thu, trong khi dự báo thừa chỉ gây chi phí tồn kho.
- Dự báo phụ tải thấp hơn thực tế có thể nguy hiểm cho vận hành.
- Dự báo thời gian giao hàng quá lạc quan có thể làm vi phạm cam kết.

Quantile regression cho phép trực tiếp ước lượng quantile theo mức \(\tau\), thay vì giả định toàn bộ phân phối có dạng Gaussian.

### 5.2. Pinball loss

Với target \(y\), dự báo quantile \(q_\tau\), đặt residual:

\[
u=y-q_\tau.
\]

Pinball loss:

\[
\boxed{
\rho_\tau(u)=
\begin{cases}
\tau u,&u\ge0,\\
(\tau-1)u,&u<0.
\end{cases}
}
\]

Viết tương đương:

\[
\rho_\tau(u)=\max(\tau u,(\tau-1)u).
\]

Khi \(\tau=0.5\), pinball loss bằng một nửa absolute error. Với quantile cao như 0,9, dự báo thấp hơn quan sát bị phạt mạnh hơn dự báo cao hơn quan sát; điều này khiến mô hình học mốc mà khoảng \(\tau\) dữ liệu nằm phía dưới.

### 5.3. Ví dụ tính pinball loss

Cho \(y=100\), dự báo quantile 0,9 là \(q_{0.9}=90\). Khi đó \(u=10\):

\[
\rho_{0.9}(10)=0.9\times10=\boxed{9}.
\]

Nếu dự báo là 110 thì \(u=-10\):

\[
\rho_{0.9}(-10)=(0.9-1)(-10)=\boxed{1}.
\]

Mô hình bị phạt nặng hơn khi quantile 0,9 dự báo thấp hơn thực tế, phù hợp với mục tiêu đặt khoảng 90% quan sát ở phía dưới quantile.

### 5.4. Nhiều quantile

Ta có thể dự báo đồng thời:

\[
\tau\in\{0.05,0.1,0.5,0.9,0.95\}.
\]

Loss trung bình:

\[
\boxed{
\mathcal L_{\mathrm{quantile}}
=\frac{1}{|\mathcal T|BH}
\sum_{\tau\in\mathcal T}
\sum_{b=1}^{B}\sum_{h=1}^{H}
\rho_\tau(y_{b,h}-q_{b,h,\tau}).
}
\]

Trong đó \(B\) là batch size, \(H\) là forecast horizon và \(\mathcal T\) là tập quantile levels. Có thể cân trọng số quantile/horizon nếu chi phí ứng dụng khác nhau, nhưng phải xác định trước cách đánh giá.

### 5.5. Quantile crossing

Các quantile được dự báo độc lập có thể vi phạm thứ tự:

\[
q_{0.1}>q_{0.5}
\quad\text{hoặc}\quad
q_{0.5}>q_{0.9}.
\]

Đây là quantile crossing. Khi xảy ra, khoảng \([q_{0.1},q_{0.9}]\) có thể không còn ý nghĩa.

Các cách xử lý:

- Dùng penalty cho vi phạm thứ tự.
- Sắp xếp quantile đầu ra sau dự báo (cần đánh giá ảnh hưởng lên loss).
- Thiết kế output monotonic: dự báo quantile thấp nhất và các increment dương giữa các quantile.
- Dùng mô hình phân phối đơn điệu/CDF hợp lệ.

Không nên âm thầm sort output chỉ khi đánh giá mà không dùng cùng quy tắc trong validation và triển khai.

## 6. Khoảng dự báo: coverage và sharpness

### 6.1. Coverage

Với \(N\) dự báo ngoài mẫu, empirical coverage của khoảng \([L_i,U_i]\):

\[
\boxed{
\widehat C=
\frac{1}{N}\sum_{i=1}^{N}
\mathbf 1\{L_i\le y_i\le U_i\}.
}
\]

Nếu khoảng có mức danh nghĩa 90%, coverage mục tiêu xấp xỉ 0,9 trên tập đánh giá đại diện. Coverage thấp cho thấy khoảng quá hẹp, mô hình thiếu bất định hoặc có distribution shift. Coverage cao hơn nhiều có thể do khoảng quá rộng.

### 6.2. Sharpness

Độ rộng trung bình:

\[
\boxed{
\operatorname{Width}
=\frac{1}{N}\sum_{i=1}^{N}(U_i-L_i).
}
\]

Khoảng hẹp thường hữu ích hơn nếu vẫn giữ coverage đúng. Tuy nhiên, mô hình có thể đạt coverage 100% bằng cách tạo khoảng cực rộng; vì vậy không tối ưu coverage riêng lẻ.

### 6.3. Calibration và sharpness phải xem cùng nhau

- Calibration: tần suất sự kiện thực tế nằm trong khoảng có gần mức danh nghĩa không?
- Sharpness: khoảng dự báo có tập trung/hẹp không?

Một dự báo tốt cần calibration phù hợp và sharpness tốt nhất có thể dưới ràng buộc calibration. Khoảng hẹp nhưng coverage thấp là quá tự tin; khoảng rộng nhưng coverage cao có thể ít hữu ích.

### 6.4. Coverage tổng thể có thể che lỗi theo horizon

Với dự báo 24 bước, coverage tổng hợp có thể gần 90% trong khi:

- Horizon 1 coverage 98%.
- Horizon 24 coverage 72%.

Điều này có thể xảy ra nếu mô hình đánh giá thấp độ bất định ở horizon xa. Nên báo coverage và width theo từng horizon, mùa, nhóm tải hoặc regime.

### 6.5. Equal-tailed interval và interval khác

Khoảng equal-tailed \([q_{\alpha/2},q_{1-\alpha/2}]\) chia xác suất danh nghĩa đều cho hai đuôi. Một số phương pháp tạo highest-density interval hoặc khoảng bất đối xứng khác. Với phân phối đa mode, một khoảng liên tục có thể bao gồm vùng mật độ thấp giữa hai mode; nhiều khoảng rời nhau đôi khi mô tả phân phối tốt hơn nhưng khó dùng hơn trong vận hành.

## 7. Các metric cho dự báo xác suất

### 7.1. Pinball loss

Pinball loss đánh giá trực tiếp quantile. Với nhiều quantile và horizon, tính trung bình hoặc tổng có trọng số. Điểm thấp hơn tốt hơn. Khi so mô hình, phải dùng cùng quantile levels, cùng đơn vị target và cùng cách chuẩn hóa.

### 7.2. Interval score

Với khoảng dự báo mức \(1-\alpha\), interval score:

\[
\boxed{
\operatorname{IS}_{\alpha}(L,U;y)
=(U-L)
+\frac{2}{\alpha}(L-y)\mathbf1(y<L)
+\frac{2}{\alpha}(y-U)\mathbf1(y>U).
}
\]

Điểm phạt độ rộng khoảng và phạt mạnh hơn khi quan sát nằm ngoài khoảng. Thấp hơn tốt hơn. Hệ số \(2/\alpha\) khiến lỗi ngoài khoảng có chi phí tăng khi mức coverage danh nghĩa cao.

### 7.3. Weighted Interval Score (WIS)

WIS kết hợp absolute error của median với interval scores ở nhiều mức coverage. Một dạng tính:

\[
\operatorname{WIS}
=\frac{1}{K+\frac12}
\left(
\frac12|y-m|
+\sum_{k=1}^{K}
\frac{\alpha_k}{2}
\operatorname{IS}_{\alpha_k}(L_k,U_k;y)
\right),
\]

trong đó \(m\) là median và mỗi khoảng \(k\) có mức miscoverage \(\alpha_k\). Có thể dùng quy ước trọng số/chuẩn hóa khác trong benchmark; phải ghi rõ implementation. WIS thấp hơn tốt hơn và cân bằng calibration với sharpness trên nhiều khoảng.

### 7.4. Continuous Ranked Probability Score (CRPS)

Với predictive CDF \(F\), CRPS:

\[
\boxed{
\operatorname{CRPS}(F,y)
=\int_{-\infty}^{\infty}
\left(F(z)-\mathbf1\{y\le z\}\right)^2dz.
}
\]

CRPS đánh giá toàn bộ phân phối dự báo và có đơn vị cùng với biến mục tiêu. Với phân phối liên tục, CRPS cũng có biểu diễn qua pinball loss trên mọi quantile:

\[
\operatorname{CRPS}(F,y)
=2\int_0^1\rho_\tau(y-q_\tau)d\tau.
\]

Nếu chỉ dự báo một vài quantile rời rạc, có thể xấp xỉ tích phân bằng tổng có trọng số, nhưng không có đầy đủ thông tin giữa các quantile. CRPS không chỉ kiểm tra một khoảng duy nhất.

### 7.5. Negative log-likelihood

Với mô hình tham số hóa mật độ \(p_\theta(y\mid x)\):

\[
\operatorname{NLL}
=-\frac1N\sum_{i=1}^{N}
\log p_\theta(y_i\mid x_i).
\]

NLL là proper scoring rule khi mô hình đưa ra phân phối hợp lệ và log score được tính đúng. Tuy nhiên, NLL có thể nhạy với outlier và cách chọn family phân phối. Không so NLL giữa các mô hình dùng likelihood/đơn vị khác nhau mà không xác định rõ phép biến đổi và chuẩn hóa.

### 7.6. Bảng chọn metric

| Metric | Đầu ra cần có | Đo điều gì? | Tốt hơn |
| --- | --- | --- | --- |
| Pinball loss | Một/nhiều quantile | Chất lượng quantile cụ thể | Thấp |
| Coverage | Khoảng dự báo | Tần suất chứa quan sát | Gần mức danh nghĩa |
| Mean width | Khoảng dự báo | Sharpness | Thấp, nếu coverage giữ đúng |
| Interval score | Khoảng + mức \(\alpha\) | Độ rộng và lỗi ngoài khoảng | Thấp |
| WIS | Median + nhiều khoảng | Chất lượng nhiều quantile/interval | Thấp |
| CRPS | CDF/phân phối | Chất lượng toàn phân phối | Thấp |
| NLL | Mật độ/PMF | Xác suất gán cho quan sát | Thấp |
| PIT | CDF dự báo | Calibration của phân phối | Gần Uniform |

Không có metric đơn lẻ trả lời mọi câu hỏi. Ví dụ, coverage đúng không đảm bảo interval hẹp; NLL tốt không đảm bảo quyết định tồn kho tối ưu nếu chi phí thiếu hàng và dư hàng bất đối xứng.

## 8. PIT và kiểm tra calibration

### 8.1. Probability Integral Transform

Với quan sát \(y_i\) và CDF dự báo \(F_i\), PIT:

\[
u_i=F_i(y_i).
\]

Nếu predictive distributions được calibration đầy đủ và điều kiện lý thuyết phù hợp, PIT của các dự báo ngoài mẫu liên tục có phân phối Uniform(0,1).

### 8.2. Đọc PIT histogram

- Histogram gần phẳng: phù hợp calibration biên ở mức tổng thể.
- Hình chữ U: phân phối dự báo thường quá hẹp (under-dispersed).
- Hình vòm: phân phối thường quá rộng (over-dispersed).
- Lệch trái/phải: có thể có bias hệ thống.

Đây là dấu hiệu chẩn đoán, không phải kết luận duy nhất. Tương quan theo thời gian, seasonality và việc gộp nhiều horizon có thể làm histogram khó diễn giải.

### 8.3. Dữ liệu rời rạc

Với phân phối rời rạc như Poisson, CDF có bước nhảy; PIT thông thường không liên tục Uniform ngay cả khi mô hình đúng. Có thể dùng randomized PIT:

\[
u_i=F_i(y_i^-)+v_i\,[F_i(y_i)-F_i(y_i^-)],
\quad v_i\sim U(0,1),
\]

trong đó \(F(y^-)=P(Y<y)\). Khi mô hình rời rạc được calibration đúng, randomized PIT có thể được kiểm tra với Uniform.

### 8.4. Calibration theo nhóm

Ngoài histogram tổng thể, kiểm tra theo:

- Forecast horizon.
- Giờ trong ngày/ngày trong tuần/mùa.
- Mức tải thấp, trung bình, cao.
- Nhóm địa điểm hoặc thiết bị.
- Khoảng cách với miền dữ liệu train.

Calibration tổng thể tốt không đảm bảo conditional calibration ở từng nhóm. Nếu mô hình thiếu coverage trong các giờ cao điểm, điểm trung bình toàn ngày có thể che rủi ro quan trọng.

## 9. Hiệu chỉnh khoảng bằng conformal prediction

### 9.1. Ý tưởng

Conformal prediction dùng một tập calibration riêng để điều chỉnh prediction sets/intervals sao cho coverage đạt mục tiêu dưới giả định exchangeability thích hợp. Với khoảng cơ sở \([L_i,U_i]\), định nghĩa nonconformity score:

\[
\boxed{
s_i=\max(L_i-y_i,\ y_i-U_i,\ 0).
}
\]

Score bằng 0 nếu quan sát nằm trong khoảng; càng lớn nếu quan sát nằm ngoài khoảng. Từ scores trên calibration set, lấy quantile hiệu chỉnh \(\hat q\) rồi mở rộng:

\[
\boxed{
[L_{\mathrm{new}}-\hat q,\ U_{\mathrm{new}}+\hat q].
}
\]

### 9.2. Quantile hiệu chỉnh hữu hạn mẫu

Với \(n\) calibration scores và mức miscoverage \(\alpha\), chọn rank:

\[
k=\left\lceil(n+1)(1-\alpha)\right\rceil.
\]

\(\hat q\) là phần tử thứ \(k\) sau khi sắp xếp tăng dần (đánh số từ 1). Nếu \(k>n\), quy tắc hữu hạn mẫu chuẩn tương ứng với quantile vô hạn, tạo khoảng không giới hạn. Trong thực tế cần đủ calibration samples để có khoảng hữu ích.

### 9.3. Giới hạn với chuỗi thời gian

Guarantee conformal cơ bản dựa trên exchangeability, trong khi quan sát chuỗi thời gian thường phụ thuộc và phân phối thay đổi theo thời gian. Vì vậy, không được tuyên bố coverage hữu hạn mẫu chính xác cho chuỗi thời gian tùy ý chỉ vì đã dùng công thức split conformal.

Các hướng xử lý:

- Calibration trên cửa sổ gần đây để thích nghi drift.
- Block conformal hoặc phương pháp conformal chuyên cho chuỗi phụ thuộc.
- Rolling/online calibration cập nhật scores theo thời gian.
- Đánh giá coverage trên backtest theo thời điểm và theo regime.

Các phương pháp này có trade-off giữa khả năng thích nghi và độ ổn định. Guarantee cụ thể phụ thuộc giả định của phương pháp, không chỉ tên “conformal”.

### 9.4. Hiệu chỉnh theo từng horizon

Trong dự báo nhiều bước, sai số ở horizon 1 và horizon 24 có thể khác nhau. Có thể tính calibration scores riêng cho mỗi horizon và mở rộng từng khoảng bằng \(\hat q_h\). Điều này tăng số calibration samples cần thiết; nếu dữ liệu ít, có thể gom horizon theo nhóm hoặc dùng cấu trúc chia sẻ nhưng phải kiểm tra coverage riêng từng bước.

### 9.5. Ví dụ số

Giả sử calibration scores đã sắp xếp là:

\[
[0,\ 0.2,\ 0.4,\ 0.5,\ 0.9,\ 1.1,\ 1.5,\ 2.0,\ 2.4].
\]

Với \(n=9\), mức coverage danh nghĩa 80% (\(\alpha=0.2\)):

\[
k=\lceil(9+1)\times0.8\rceil=8.
\]

Do đó \(\hat q=2.0\). Nếu khoảng cơ sở cho ngày mai là [10, 14], khoảng sau hiệu chỉnh là [8, 16]. Đây là minh họa tính toán; với chuỗi thời gian phụ thuộc, coverage thực tế vẫn phải được kiểm tra bằng backtesting.

## 10. Dự báo nhiều horizon và nhiều biến

### 10.1. Multi-horizon forecasting

Mô hình có thể dự báo \(H\) bước:

\[
\hat{\mathbf y}_{t+1:t+H}
=f_\theta(\mathcal I_t).
\]

Với quantile regression, đầu ra có thể có shape:

\[
Q\in\mathbb R^{B\times H\times K},
\]

trong đó \(K\) là số quantile levels. Loss có thể tính trên mọi horizon hoặc gán trọng số horizon:

\[
\mathcal L=
\frac{1}{BHK}
\sum_{b,h,k}
w_h\,\rho_{\tau_k}(y_{b,h}-Q_{b,h,k}).
\]

Nếu \(w_h\) không được chuẩn hóa, scale loss thay đổi; cần ghi rõ cách chuẩn hóa và so sánh.

### 10.2. Marginal quantiles không mô tả phụ thuộc liên thời gian

Giả sử mô hình dự báo quantile 0,1/0,5/0,9 riêng cho từng giờ. Các marginal quantiles mô tả phân phối từng giờ, nhưng không cho biết giờ 18 và giờ 19 cùng tăng hay biến động ngược chiều nhau.

Nếu cần mô phỏng tổng nhu cầu ngày, công suất đỉnh hoặc rủi ro vượt ngưỡng trong nhiều giờ liên tiếp, cần mô hình hóa joint distribution hoặc tạo coherent scenarios. Có thể dùng autoregressive probabilistic models, copula, latent-variable models hoặc ensemble trajectories.

Không cộng quantile từng giờ để suy ra quantile tổng ngày:

\[
q_\tau(Y_1+\cdots+Y_H)
\ne
\sum_{h=1}^{H}q_\tau(Y_h)
\]

nói chung. Phụ thuộc giữa các horizon quyết định phân phối của tổng.

### 10.3. Nhiều chuỗi và hierarchy

Với nhiều cửa hàng/khu vực, dự báo riêng lẻ có thể không nhất quán với tổng cấp vùng. Nếu cần forecast coherence, phải thiết kế reconciliation hoặc mô hình joint/hierarchical phù hợp. Khoảng dự báo sau reconciliation cũng cần được đánh giá lại; không mặc định coverage được giữ nguyên sau phép biến đổi.

## 11. Chia dữ liệu và backtesting không leakage

### 11.1. Không random split cửa sổ một cách tùy tiện

Các sliding windows chồng lấp có thể chia sẻ phần lớn quan sát. Nếu random split sau khi tạo windows, train và test có thể chứa gần như cùng một đoạn lịch sử/target, làm metric quá lạc quan.

Với forecasting, ưu tiên chia theo thời gian:

- Train: giai đoạn cũ.
- Validation: giai đoạn sau train.
- Test: giai đoạn mới nhất, không dùng chọn mô hình.

Mọi preprocessing có tham số học từ dữ liệu (scaler, imputation, feature selection) phải fit trên train rồi áp dụng cho validation/test.

### 11.2. Rolling-origin evaluation

Một protocol backtesting:

1. Chọn cutoff thời gian đầu tiên.
2. Huấn luyện trên dữ liệu đến cutoff.
3. Dự báo \(H\) bước tương lai.
4. Lưu dự báo và quan sát thực tế.
5. Dời cutoff về phía trước và lặp lại.
6. Tổng hợp metric theo horizon và thời kỳ.

Có thể dùng expanding window (train tăng dần) hoặc rolling window (giữ độ dài train cố định). Chọn theo cách hệ thống được cập nhật khi triển khai.

### 11.3. Horizon và target alignment

Với input window dài \(L\), target horizon \(H\):

\[
X_t=[x_{t-L+1},\ldots,x_t],\quad
Y_t=[y_{t+1},\ldots,y_{t+H}].
\]

Đảm bảo target không trùng hoặc đi qua ranh giới split theo cách gây leakage. Nếu có feature tương lai, chỉ dùng biến đã biết tại thời điểm forecast (calendar, planned schedule) hoặc dự báo riêng; không dùng actual future weather/demand nếu triển khai không biết chúng.

### 11.4. Backtesting nhiều mùa

Một test period duy nhất có thể không bao gồm các regime quan trọng như mùa cao điểm, kỳ nghỉ hoặc sự kiện bất thường. Dùng nhiều rolling origins và báo kết quả theo nhóm thời gian giúp đánh giá độ bền vững.

## 12. Thực hành quantile forecasting bằng PyTorch

### 12.1. Mô hình GRU dự báo nhiều quantile

Ví dụ dùng input \([B,L,F]\): batch, lookback length và số feature. Mô hình trả quantiles \([B,H,K]\). Để tránh quantile crossing, đầu ra đầu tiên là quantile thấp nhất; các quantile tiếp theo được tạo bằng cumulative sum của softplus increments dương.

```python
import torch
import torch.nn as nn
import torch.nn.functional as F


class GRUQuantileForecaster(nn.Module):
    def __init__(
        self,
        input_size,
        hidden_size,
        horizon,
        quantiles=(0.1, 0.5, 0.9),
    ):
        super().__init__()
        if len(quantiles) == 0 or not all(
            0.0 < q < 1.0 for q in quantiles
        ):
            raise ValueError("Mỗi quantile phải nằm trong (0, 1)")
        if not all(
            quantiles[i] < quantiles[i + 1]
            for i in range(len(quantiles) - 1)
        ):
            raise ValueError("quantiles phải tăng nghiêm ngặt")

        self.horizon = horizon
        self.quantiles = tuple(quantiles)
        self.gru = nn.GRU(
            input_size=input_size,
            hidden_size=hidden_size,
            batch_first=True,
        )
        self.head = nn.Sequential(
            nn.Linear(hidden_size, hidden_size),
            nn.GELU(),
            nn.Linear(hidden_size, horizon * len(quantiles)),
        )

    def forward(self, x):
        # x: [B, lookback, input_size]
        _, hidden = self.gru(x)
        raw = self.head(hidden[-1])
        raw = raw.view(
            x.shape[0], self.horizon, len(self.quantiles)
        )

        # Đảm bảo quantile tăng theo thứ tự.
        first = raw[..., :1]
        if len(self.quantiles) == 1:
            return first
        increments = F.softplus(raw[..., 1:])
        rest = first + torch.cumsum(increments, dim=-1)
        return torch.cat([first, rest], dim=-1)


def pinball_loss(predictions, targets, quantiles):
    # predictions: [B, H, K], targets: [B, H]
    tau = torch.as_tensor(
        quantiles, dtype=predictions.dtype, device=predictions.device
    ).view(1, 1, -1)
    error = targets.unsqueeze(-1) - predictions
    loss = torch.maximum(tau * error, (tau - 1.0) * error)
    return loss.mean()


model = GRUQuantileForecaster(
    input_size=8,
    hidden_size=64,
    horizon=12,
    quantiles=(0.1, 0.5, 0.9),
)
x = torch.randn(16, 48, 8)
y = torch.randn(16, 12)
pred = model(x)
loss = pinball_loss(pred, y, model.quantiles)
print(pred.shape)  # [16, 12, 3]
print(float(loss))
```

Parameterization đơn điệu bảo đảm thứ tự quantile nhưng có thể giới hạn độ linh hoạt nếu quantile levels quá dày hoặc increment khó học. Cần kiểm tra calibration và pinball loss; không coi việc loại crossing là bằng chứng phân phối đã đúng.

### 12.2. Vòng huấn luyện

```python
import torch


device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
model = GRUQuantileForecaster(
    input_size=num_features,
    hidden_size=128,
    horizon=forecast_horizon,
    quantiles=(0.1, 0.5, 0.9),
).to(device)

optimizer = torch.optim.AdamW(
    model.parameters(), lr=1e-3, weight_decay=1e-4
)

for epoch in range(30):
    model.train()
    total_loss = 0.0
    count = 0

    for x_batch, y_batch in train_loader:
        x_batch = x_batch.to(device)
        y_batch = y_batch.to(device)

        predictions = model(x_batch)
        loss = pinball_loss(
            predictions, y_batch, model.quantiles
        )

        optimizer.zero_grad(set_to_none=True)
        loss.backward()
        torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
        optimizer.step()

        total_loss += float(loss.detach())
        count += 1

    print(f"epoch={epoch + 1}, train_loss={total_loss / max(count, 1):.4f}")
```

Chọn checkpoint bằng validation pinball loss và các metric interval phù hợp, không bằng training loss. Scaler của target nên được fit trên train; nếu scale target, phải inverse-transform cả quantiles trước khi báo interval width theo đơn vị thực.

### 12.3. Tính coverage và width

```python
import torch


def interval_metrics(y_true, lower, upper):
    # Cùng shape [N, H].
    covered = (y_true >= lower) & (y_true <= upper)
    coverage_by_horizon = covered.float().mean(dim=0)
    width_by_horizon = (upper - lower).mean(dim=0)
    return {
        "coverage_by_horizon": coverage_by_horizon,
        "mean_width_by_horizon": width_by_horizon,
        "coverage_overall": covered.float().mean(),
        "mean_width_overall": (upper - lower).mean(),
    }


# Với quantiles (0.1, 0.5, 0.9):
# lower = predictions[..., 0]
# upper = predictions[..., 2]
# metrics = interval_metrics(y_test, lower, upper)
```

Coverage nên được báo cùng width. Nếu muốn đánh giá khoảng trung tâm 80%, dùng quantile 0,1 và 0,9; không lấy quantile 0,05 và 0,95 rồi vẫn gọi là 80%.

## 13. Conformal calibration theo horizon

### 13.1. Ví dụ hiệu chỉnh split conformal

Code dưới đây minh họa cách mở rộng khoảng cơ sở theo từng horizon bằng calibration residual scores. Nó giả định calibration và test scores exchangeable theo từng horizon; giả định này thường không đúng hoàn toàn với chuỗi thời gian phụ thuộc, vì vậy code chỉ là baseline để hiểu phép tính.

```python
import math
import numpy as np


def conformal_expand_by_horizon(
    y_cal,
    lower_cal,
    upper_cal,
    lower_test,
    upper_test,
    alpha=0.1,
):
    # Tất cả arrays có shape [N, H], calibration và test tách biệt.
    n, horizon = y_cal.shape
    if not (0.0 < alpha < 1.0):
        raise ValueError("alpha phải nằm trong (0, 1)")
    if lower_cal.shape != y_cal.shape or upper_cal.shape != y_cal.shape:
        raise ValueError("Calibration arrays phải cùng shape")
    if lower_test.shape != upper_test.shape:
        raise ValueError("Test interval bounds phải cùng shape")
    if lower_test.shape[1] != horizon:
        raise ValueError("Calibration và test phải cùng số horizon")

    rank = math.ceil((n + 1) * (1.0 - alpha))
    qhat = np.empty(horizon, dtype=float)

    for h in range(horizon):
        scores = np.maximum.reduce([
            lower_cal[:, h] - y_cal[:, h],
            y_cal[:, h] - upper_cal[:, h],
            np.zeros(n),
        ])
        if rank > n:
            qhat[h] = np.inf
        else:
            qhat[h] = np.partition(scores, rank - 1)[rank - 1]

    calibrated_lower = lower_test - qhat[None, :]
    calibrated_upper = upper_test + qhat[None, :]
    return calibrated_lower, calibrated_upper, qhat
```

Không dùng test labels để tính qhat. Nếu qhat rất lớn, điều đó có thể phản ánh khoảng cơ sở quá hẹp, calibration regime khác hoặc ít dữ liệu; không nên che giấu bằng cách cắt qhat tùy tiện.

### 13.2. Rolling calibration

Trong triển khai chuỗi thời gian, có thể dùng một cửa sổ calibration gần nhất và cập nhật scores khi quan sát thực tế mới xuất hiện. Cần:

- Chỉ dùng residual đã quan sát tại thời điểm cập nhật.
- Chọn window length bằng validation/backtesting.
- Theo dõi coverage và width theo horizon.
- Đánh giá khi có regime change.
- Ghi rõ phương pháp có hay không có guarantee lý thuyết dưới giả định phụ thuộc.

## 14. Ví dụ diễn giải kết quả

### 14.1. Hai mô hình cùng coverage, khác sharpness

Giả sử hai mô hình được đánh giá trên cùng tập test:

| Model | Nominal coverage | Empirical coverage | Mean interval width |
| --- | ---: | ---: | ---: |
| A | 90% | 91% | 120 |
| B | 90% | 90% | 75 |

Nếu metric, split và protocol giống nhau, B có coverage gần nominal và khoảng hẹp hơn, nên có sharpness tốt hơn trong tập đánh giá này. Cần kiểm tra theo horizon/nhóm trước khi kết luận B tốt hơn toàn diện.

### 14.2. Coverage đúng nhưng interval không hữu ích

Một mô hình tạo khoảng [-1.000, 10.000] cho mọi dự báo có thể đạt coverage rất cao. Nhưng khoảng quá rộng khiến quyết định vận hành khó thực hiện. Interval score/WIS phạt độ rộng này.

### 14.3. Coverage thấp ở horizon xa

Nếu coverage giảm từ 92% ở horizon 1 xuống 65% ở horizon 24, mô hình có thể đánh giá thấp sai số tích lũy hoặc biến động dài hạn. Có thể cần:

- Quantile head riêng theo horizon.
- Feature lịch/seasonality tốt hơn.
- Mô hình heteroscedastic.
- Calibration riêng theo horizon.
- Mô hình joint/scenario nếu rủi ro phụ thuộc đường đi.

### 14.4. Không nhầm coverage với xác suất từng trường hợp

Khoảng 90% không có nghĩa mọi dự báo cụ thể đều có xác suất chính xác 90% theo một diễn giải đơn giản. Coverage là tần suất trên tập các trường hợp theo protocol; conditional calibration có thể khác nhau giữa nhóm. Nếu một quyết định cần rủi ro tại một thời điểm/nhóm cụ thể, phải kiểm tra calibration có điều kiện hoặc dùng mô hình và dữ liệu phù hợp hơn.

## 15. Bài tập tự kiểm tra

### Bài 1 — Quantile và khoảng dự báo

Một mô hình dự báo quantile 0,1 = 40, quantile 0,5 = 55 và quantile 0,9 = 80. Khoảng [40, 80] có mức danh nghĩa bao nhiêu? Median là bao nhiêu?

### Bài 2 — Pinball loss

Với quantile 0,8, target \(y=50\). Tính pinball loss nếu dự báo quantile là 45 và nếu dự báo là 60.

### Bài 3 — Coverage

Trên 200 dự báo ngoài mẫu, khoảng danh nghĩa 90% chứa 174 quan sát. Tính empirical coverage. Mô hình đang over-cover hay under-cover so với mức danh nghĩa?

### Bài 4 — Sharpness

Hai mô hình có coverage lần lượt 90% và 89% trên khoảng danh nghĩa 90%. Mean width lần lượt là 30 và 18. Có thể kết luận mô hình B tốt hơn ngay không? Cần kiểm tra thêm gì?

### Bài 5 — Quantile crossing

Một mô hình dự báo \(q_{0.1}=12\), \(q_{0.5}=10\), \(q_{0.9}=17\). Vi phạm nào xảy ra? Nêu hai cách xử lý.

### Bài 6 — Gaussian interval

Một mô hình Gaussian dự báo \(\mu=100\), \(\sigma=10\). Dùng xấp xỉ 1,96 sigma để tính khoảng trung tâm 95%. Nêu giả định quan trọng của cách tính này.

### Bài 7 — Conformal rank

Calibration set có \(n=99\) scores, muốn coverage danh nghĩa 90%. Tính rank \(k=\lceil(n+1)(1-\alpha)\rceil\). Nếu score thứ 90 sau sắp xếp là 1,7 thì qhat bằng bao nhiêu?

### Bài 8 — Backtesting

Bạn dự báo nhu cầu 24 giờ tiếp theo bằng sliding windows. Hãy đề xuất cách chia train/validation/test và rolling-origin backtesting để tránh leakage. Nêu cách báo coverage theo horizon.

### Đáp án và hướng tự đối chiếu

**Bài 1.** Khoảng từ quantile 0,1 đến 0,9 là khoảng trung tâm danh nghĩa 80% (equal-tailed trong phân phối liên tục). Median là 55.

**Bài 2.** Residual \(u=y-q\).

Nếu dự báo 45: \(u=5\ge0\), loss \(=0{,}8\times5=\boxed{4}\).

Nếu dự báo 60: \(u=-10<0\), loss \(=(0{,}8-1)(-10)=\boxed{2}\).

**Bài 3.**

\[
\widehat C=174/200=\boxed{0{,}87=87\%}.
\]

Coverage thấp hơn nominal 90%, tức under-cover trong tập test này.

**Bài 4.** Chưa thể kết luận chắc chắn. B hẹp hơn và coverage gần nominal, nhưng cần khoảng tin cậy/kiểm định độ ổn định, kiểm tra coverage theo horizon và subgroup, cùng interval score/WIS. Chênh lệch 1 điểm phần trăm có thể do biến thiên mẫu.

**Bài 5.** Quantile 0,1 = 12 lớn hơn quantile 0,5 = 10, gây crossing. Có thể dùng monotonic output với softplus increments hoặc thêm crossing penalty; cần đánh giá trên validation và dùng cùng quy tắc khi inference.

**Bài 6.**

\[
[100-1{,}96(10),100+1{,}96(10)]
=\boxed{[80{,}4,\ 119{,}6]}.
\]

Cách tính giả định phân phối dự báo Gaussian và \(\mu,\sigma\) mô tả đúng phân phối có điều kiện; với phân phối lệch/đuôi nặng, khoảng này có thể sai coverage.

**Bài 7.**

\[
k=\lceil(99+1)\times0{,}9\rceil
=\boxed{90}.
\]

Vì rank không vượt n, qhat là score thứ 90, tức 1,7.

**Bài 8.** Chia theo thời gian: train ở giai đoạn cũ, validation sau train, test ở giai đoạn mới nhất. Dùng rolling-origin: tại mỗi cutoff, fit trên lịch sử đến cutoff, dự báo 24 bước tiếp theo, lưu dự báo/actual, dời cutoff và lặp lại. Không random split các windows chồng lấp. Tính coverage riêng từng horizon \(h=1,\ldots,24\), đồng thời báo mean width và interval score theo horizon; tổng hợp qua nhiều cutoff.

## 16. Checklist trước khi dùng probabilistic forecasting

### Mô hình và phân phối

- [ ] Xác định point forecast là mean, median hay quantile theo chi phí tác vụ.
- [ ] Chọn predictive distribution phù hợp miền giá trị và residual.
- [ ] Nếu dùng quantile, khai báo rõ các mức \(\tau\).
- [ ] Kiểm tra quantile crossing.
- [ ] Phân biệt bất định aleatoric và epistemic khi diễn giải.
- [ ] Với multi-horizon, kiểm tra phụ thuộc giữa các horizon nếu cần scenario/tổng.

### Khoảng dự báo và calibration

- [ ] Ghi mức coverage danh nghĩa và cách tạo interval.
- [ ] Báo empirical coverage và mean width cùng nhau.
- [ ] Đánh giá theo horizon, mùa và subgroup.
- [ ] Dùng pinball loss, interval score/WIS, CRPS hoặc NLL phù hợp đầu ra.
- [ ] Kiểm tra PIT nếu có predictive CDF.
- [ ] Nếu dùng conformal, mô tả calibration set và giả định exchangeability/dependence.
- [ ] Không dùng test labels để hiệu chỉnh khoảng.

### Dữ liệu và backtesting

- [ ] Chia theo thời gian trước khi tạo hoặc gán windows.
- [ ] Scaler/imputer chỉ fit trên train.
- [ ] Không dùng actual future covariates chưa biết tại thời điểm dự báo.
- [ ] Target windows không vượt ranh giới split.
- [ ] Backtest trên nhiều rolling origins và regime.
- [ ] Ghi forecast horizon, lookback và thời điểm cutoff.

### Báo cáo và vận hành

- [ ] So sánh baseline point và probabilistic.
- [ ] Báo cả calibration, sharpness và task utility.
- [ ] Ghi model/data/preprocessing version.
- [ ] Theo dõi drift và cập nhật calibration khi dữ liệu thay đổi.
- [ ] Không diễn giải khoảng danh nghĩa như bảo đảm cho từng trường hợp.

**Ghi nhớ:** Dự báo xác suất mô tả phân phối tương lai có điều kiện trên thông tin hiện tại. Quantile regression học các mốc phân vị bằng pinball loss; prediction interval có thể lấy từ hai quantile và phải được đánh giá bằng coverage lẫn sharpness. Likelihood models mô tả toàn phân phối theo một family; CRPS, NLL, WIS, interval score và PIT cung cấp các góc nhìn khác nhau. Với chuỗi thời gian, chia dữ liệu theo thời gian, backtesting rolling-origin và kiểm tra calibration theo horizon là điều kiện quan trọng để tránh đánh giá lạc quan và đưa ra khoảng dự báo đáng tin trong vận hành.
