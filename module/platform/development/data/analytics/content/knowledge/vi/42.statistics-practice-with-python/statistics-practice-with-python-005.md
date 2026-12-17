# Đọc hệ số, khoảng tin cậy và phần dư của mô hình statsmodels

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Xác định **đơn vị quan sát, biến kết quả, biến giải thích và đơn vị đo** trước khi chạy hồi quy.
2. Ước lượng **OLS** với Python, pandas và statsmodels, hiểu hệ số chặn, biến liên tục, biến giả và nhóm tham chiếu.
3. Đọc **coef, std err, t, P>|t|, [0.025, 0.975], R-squared, adjusted R-squared, F-statistic** trong bảng summary.
4. Phân biệt **khoảng tin cậy hệ số**, **khoảng tin cậy cho trung bình có điều kiện** và **khoảng dự đoán cho quan sát mới**.
5. Tính, kiểm tra và giải thích **fitted values, residuals, SSE, MSE và residual standard error**.
6. Chẩn đoán **phi tuyến, heteroskedasticity, outliers, leverage, influential observations và correlation trong phần dư**.
7. So sánh **standard errors OLS và robust HC3**; không coi robust SE là cách khắc phục confounding hoặc thiết kế nghiên cứu yếu.
8. Viết và đọc mã **Python/pandas/numpy/statsmodels** hoàn chỉnh, có kiểm tra số học và biểu đồ chẩn đoán.
9. Viết kết luận thống kê phục vụ quyết định kinh doanh nhưng **không nhầm tương quan với quan hệ nhân quả**, p-value với quy mô tác động, hoặc in-sample fit với khả năng dự báo.

Bài thuộc chương **Thực hành thống kê với Python**, trong dịch vụ **DATA_ANALYTICS**. Phạm vi dịch vụ là chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu; sử dụng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo, từ đó đưa ra khuyến nghị có căn cứ. Bài này tập trung thực hành bằng **Python và statsmodels**, không chỉ sao chép kết quả summary.

> **Câu hỏi kinh doanh:** “Số buổi trải nghiệm sản phẩm liên hệ thế nào với điểm tương tác? Sau khi so các tài khoản có cùng số buổi, nhóm Premium khác Standard bao nhiêu điểm? Khoảng tin cậy và phần dư gợi ý điều gì về mức độ chắc chắn của nhận định?”

**Phạm vi ví dụ:** Tất cả tài khoản và số liệu là **giả định để học tập**; không phải dữ liệu của doanh nghiệp thực. Không có PRACTICE_CONTEXT riêng trong lượt giao bài. Những tình huống bổ sung được ghi rõ là **độc lập**, không gộp vào bộ dữ liệu chính. Bộ dữ liệu chính được xây dựng có chủ đích để đối soát bằng tay; vì vậy **p-values và confidence intervals trong ví dụ là minh họa cách tính theo giả định mô hình, không phải kết luận suy luận về một tổng thể có thật**.

## 1. Bài toán hồi quy và ý nghĩa của từng biến

### 1.1. Đơn vị quan sát

Giả sử có **12 tài khoản** trong một tháng:

| Cột | Ký hiệu | Định nghĩa | Đơn vị |
| --- | --- | --- | --- |
| **account_id** | \(i\) | Một tài khoản/tháng | ID |
| **sessions** | \(x_i\) | Số buổi trải nghiệm trong tháng | Buổi |
| **plan** | — | Standard hoặc Premium | Nhóm |
| **premium** | \(g_i\) | 1 nếu Premium, 0 nếu Standard | 0/1 |
| **engagement_score** | \(y_i\) | Điểm tương tác cuối kỳ giả định | Điểm, thang 0–100 |

**Grain: một account × một kỳ.** Nếu JOIN bảng phiên sử dụng với bảng hóa đơn làm một account xuất hiện nhiều dòng, số quan sát và sai số chuẩn bị sai. Nếu một account xuất hiện qua nhiều tháng, quan sát **không chắc độc lập** và cần phương pháp phù hợp.

### 1.2. Mô hình dùng trong bài

\[
\boxed{y_i=\beta_0+\beta_1x_i+\beta_2g_i+\varepsilon_i}.
\]

- \(\beta_0\): điểm trung bình theo mô hình của tài khoản **Standard, sessions=0**.
- \(\beta_1\): chênh lệch điểm tương tác **ứng với một buổi trải nghiệm thêm, khi giữ gói không đổi**.
- \(\beta_2\): chênh lệch **Premium so với Standard tại cùng sessions**.
- \(\varepsilon_i\): phần dao động không được ba tham số mô hình giải thích.

Đây là **liên hệ có điều kiện**, không phải hiệu quả nhân quả của nâng gói hoặc tăng sessions: người mua Premium có thể khác về động cơ, nhu cầu và lịch sử. Việc các biến được đo cùng kỳ còn có thể gây **reverse causality**.

### 1.3. Ba mục tiêu cần tách

- **Mô tả:** so sánh có điều kiện giữa sessions, gói và điểm tương tác trong mẫu.
- **Suy luận:** đo độ bất định ước lượng, **nếu** dữ liệu được lấy theo một quy trình phù hợp với giả định của sai số chuẩn.
- **Dự báo:** đo sai số khi dự đoán tài khoản mới bằng dữ liệu ngoài mẫu.

Một mô hình có p-value rất nhỏ chưa chắc dự báo tốt, và một mô hình dự báo tốt chưa chắc cho phép đọc coefficient như tác động nhân quả.

## 2. Bộ dữ liệu 12 tài khoản có đáp số kiểm tra

### 2.1. Bảng quan sát

| Account | Sessions | Plan | Premium | Engagement score |
| --- | ---: | --- | ---: | ---: |
| S01 | 0 | Standard | 0 | 21 |
| S02 | 1 | Standard | 0 | 21 |
| S03 | 2 | Standard | 0 | 27 |
| S04 | 3 | Standard | 0 | 30 |
| S05 | 4 | Standard | 0 | 30 |
| S06 | 5 | Standard | 0 | 36 |
| P01 | 0 | Premium | 1 | 26 |
| P02 | 1 | Premium | 1 | 26 |
| P03 | 2 | Premium | 1 | 32 |
| P04 | 3 | Premium | 1 | 35 |
| P05 | 4 | Premium | 1 | 35 |
| P06 | 5 | Premium | 1 | 41 |

Mỗi gói có đủ sáu giá trị sessions từ 0 đến 5. **Một biến được cân bằng giữa nhóm trong bảng giả định không đồng nghĩa hai gói được phân ngẫu nhiên trong thực tế.**

### 2.2. Công thức sinh dữ liệu

Để dễ kiểm tra bằng tay, điểm trong bảng được tạo từ:

\[
y_i=20+3x_i+5g_i+e_i
\]

với mỗi nhóm sáu tài khoản có dãy:

\[
(e_0,e_1,e_2,e_3,e_4,e_5)=(1,-2,1,1,-2,1).
\]

Ta có:

\[
\sum_{x=0}^{5}e_x=0,\qquad
\sum_{x=0}^{5}xe_x=0.
\]

Vì quy tắc đúng trong từng nhóm, residual vector trực giao với intercept, sessions và premium, nên nghiệm OLS khôi phục:

\[
\boxed{\widehat\beta_0=20,\quad
\widehat\beta_1=3,\quad
\widehat\beta_2=5}.
\]

Đây là **thiết kế học tập**, không phải một kết quả khẳng định về khách hàng thật.

### 2.3. Các con số đối soát

| Đại lượng | Giá trị |
| --- | ---: |
| Số quan sát | **12** |
| Standard/Premium | **6/6** |
| Mean sessions mỗi nhóm | **2,5** |
| Tổng score Standard/Premium | **165/195** |
| Mean engagement_score toàn mẫu | **30** |
| Số tham số kể cả intercept | **3** |
| Residual degrees of freedom | **12−3=9** |
| Residual sum of squares (SSE) | **24 điểm²** |
| Residual mean square (MSE) | **24/9=8/3 điểm²** |
| Residual standard error | **\(\sqrt{8/3}\approx1{,}633\) điểm** |

**SSE không có đơn vị điểm; nó có đơn vị điểm bình phương.** Residual standard error mới có cùng đơn vị với engagement score.

## 3. Chuẩn bị môi trường và tạo DataFrame

### 3.1. Các gói cần sử dụng

- **Python 3** làm ngôn ngữ chính.
- **pandas, numpy** để tạo và kiểm tra bảng.
- **statsmodels** để ước lượng hồi quy và lấy kết quả suy luận.
- **scipy** cho phân phối t khi đối chiếu công thức khoảng tin cậy.
- **matplotlib** để vẽ chẩn đoán.

Code sử dụng API phổ biến của statsmodels; môi trường thực hành nên lưu **phiên bản thư viện** để tái lập. Worker này không thực thi Python hoặc cài phần mềm trong workspace; những assertions bên dưới là cách người học tự kiểm nghiệm khi chạy trong môi trường có đủ thư viện.

~~~python
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import statsmodels.api as sm
import statsmodels.formula.api as smf
from scipy.stats import t as student_t
from statsmodels.stats.diagnostic import het_breuschpagan

pd.set_option("display.max_columns", 30)
pd.set_option("display.width", 120)
~~~

### 3.2. DataFrame với grain account

~~~python
df = pd.DataFrame({
    "account_id": (
        [f"S{i:02d}" for i in range(1, 7)] +
        [f"P{i:02d}" for i in range(1, 7)]
    ),
    "sessions": list(range(6)) * 2,
    "premium": [0] * 6 + [1] * 6,
    "engagement_score": [
        21, 21, 27, 30, 30, 36,
        26, 26, 32, 35, 35, 41
    ],
})
df["plan"] = np.where(
    df["premium"].eq(1), "Premium", "Standard"
)

assert len(df) == 12
assert df["account_id"].is_unique
assert df["sessions"].between(0, 5).all()
assert set(df["premium"]) == {0, 1}
assert df["engagement_score"].between(0, 100).all()
assert df.notna().all().all()
assert df.groupby("plan").size().to_dict() == {
    "Premium": 6, "Standard": 6
}
assert df.loc[df["premium"].eq(0), "engagement_score"].sum() == 165
assert df.loc[df["premium"].eq(1), "engagement_score"].sum() == 195
assert np.isclose(df["engagement_score"].mean(), 30.0)

print(df.to_string(index=False))
~~~

**Dữ liệu thực:** Định nghĩa *engagement score* phải được chốt rõ: thang 0–100 là score tùy chỉnh hay điểm chuẩn hóa? Có bao nhiêu accounts bị thiếu score? Premium là gói tại đầu kỳ hay cuối kỳ? Một account có thể chuyển gói giữa kỳ không? Không nên chạy model trước khi kiểm tra những điều này.

### 3.3. Ước lượng OLS bằng statsmodels

~~~python
fit = smf.ols(
    formula="engagement_score ~ sessions + premium",
    data=df
).fit()

print(fit.summary())
print("\nEstimated coefficients:")
print(fit.params)
print("\nCoefficient standard errors:")
print(fit.bse)
print("\nCoefficient p-values:")
print(fit.pvalues)
print("\n95% coefficient CIs:")
print(fit.conf_int(alpha=0.05))
~~~

Formula có **intercept mặc định**; mô hình tương đương:

\[
\widehat y_i=\widehat\beta_0
+\widehat\beta_1 x_i+\widehat\beta_2 g_i.
\]

Nếu viết thêm **0 + sessions + premium**, bạn loại intercept và đã đổi đặc tả mô hình. Đừng dùng hai công thức để so hệ số mà quên sự thay đổi này.

~~~python
assert np.isclose(fit.params["Intercept"], 20.0)
assert np.isclose(fit.params["sessions"], 3.0)
assert np.isclose(fit.params["premium"], 5.0)
assert int(fit.nobs) == 12
assert np.isclose(fit.df_model, 2)
assert np.isclose(fit.df_resid, 9)
assert np.isclose(fit.ssr, 24.0)
assert np.isclose(fit.mse_resid, 8.0/3.0)

print("OLS sanity checks: PASS")
~~~

## 4. Đọc từng cột của bảng hệ số

Một đoạn tiêu biểu trong bảng summary có các cột:

| Term | coef | std err | t | P>|t| | [0.025 | 0.975] |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| **Intercept** | **20** | ≈0,9595 | ≈20,85 | Rất nhỏ | ≈17,83 | ≈22,17 |
| **sessions** | **3** | ≈0,2760 | ≈10,87 | Rất nhỏ | ≈2,376 | ≈3,624 |
| **premium** | **5** | ≈0,9428 | ≈5,30 | Nhỏ | ≈2,867 | ≈7,133 |

**Chú ý:** Giá trị p chính xác cần đọc từ Python; bảng làm tròn để hiểu ý nghĩa, không phải bản sao cam kết của một phiên bản statsmodels. Khoảng tin cậy là **theo OLS SE thường**, dưới các giả định cần thiết và \(df=9\).

### 4.1. Intercept: gói Standard, sessions=0

\[
\widehat\beta_0=20\text{ điểm}.
\]

Trong mô hình, với Standard (\(g=0\)) và sessions=0:

\[
\widehat y=20+3(0)+5(0)=20.
\]

Một quan sát Standard sessions=0 thực tế có y=21, **không có nghĩa intercept phải là 21**. Hồi quy chọn đường thẳng tối thiểu hóa tổng bình phương residual của **toàn bộ 12 quan sát**, không nhất thiết đi qua một điểm cụ thể.

Nếu sessions=0 không tồn tại trong dữ liệu học hoặc không có nghĩa kinh doanh, intercept có thể chỉ là phép ngoại suy. Trong fixture có hai tài khoản sessions=0, nhưng cỡ mẫu vẫn rất nhỏ.

### 4.2. Hệ số sessions: +3 điểm/buổi, điều kiện giữ gói

\[
\widehat\beta_1=3
\quad\text{điểm trên mỗi buổi}.
\]

Với cùng Standard hoặc cùng Premium:

\[
\widehat y(x+1,g)-\widehat y(x,g)=3.
\]

Đây là **độ dốc dự đoán** của đường hồi quy trong vùng sessions 0–5, **không phải** “mỗi buổi sẽ gây tăng 3 điểm” nếu không có bằng chứng nhân quả.

Vì model là tuyến tính cộng và **không có tương tác**, độ dốc +3 là như nhau cho cả Standard và Premium. Nếu dữ liệu thật gợi ý độ dốc khác giữa nhóm, có thể xem xét thêm tương tác nhưng phải dựa vào câu hỏi và dữ liệu, không tự thêm để chạy theo p-value.

### 4.3. Hệ số premium: +5 điểm so với Standard cùng sessions

\[
\widehat\beta_2=5.
\]

Đặt sessions=3:

\[
\widehat y_{\mathrm{Standard}}=20+3(3)=29,
\]

\[
\widehat y_{\mathrm{Premium}}=20+3(3)+5=34.
\]

Khác biệt **+5 điểm** là **điều chỉnh cho sessions trong mô hình đã chọn**. Nó không đo tác động của mua gói Premium, vì lựa chọn gói có thể gắn với nhân tố không được đo.

### 4.4. Standard error: đo độ biến động ước lượng theo giả định

**Standard error** cho coefficient là độ lệch chuẩn ước lượng của \(\widehat\beta\) dưới cơ chế lấy mẫu và mô hình thống kê giả định. SE khác **độ lệch chuẩn của y** hoặc residual standard error.

Trong OLS thông thường, nếu sai số có phương sai không đổi:

\[
\widehat{\operatorname{Var}}(\widehat{\boldsymbol\beta})
=s^2(X^\top X)^{-1},
\qquad
s^2=\frac{\mathrm{SSE}}{n-p}.
\]

\(p\) bao gồm intercept; trong fixture \(p=3\), \(n=12\). Nếu có heteroskedasticity, dependence hoặc misspecification, công thức phương sai này có thể không đáng tin.

### 4.5. t-statistic và P>|t|

Với giả thuyết \(H_0:\beta_j=0\), statsmodels báo thống kê:

\[
t_j=\frac{\widehat\beta_j}{\operatorname{SE}(\widehat\beta_j)}.
\]

Nếu kiểm định hai phía, **P>|t|** là xác suất, **giả sử null cùng các giả định tham chiếu đúng**, để có thống kê tuyệt đối cực đoan ít nhất bằng quan sát.

**Không được diễn giải p=0,01 là “xác suất giả thuyết null đúng chỉ 1%”**. P-value cũng không cho biết quy mô tác động có quan trọng về kinh doanh hay không.

### 4.6. [0.025, 0.975] là confidence interval cho hệ số

Khoảng 95% theo t:

\[
\widehat\beta_j \pm t_{0.975,9}
\operatorname{SE}(\widehat\beta_j),
\]

trong đó \(t_{0.975,9}\approx2{,}26216\).

Ví dụ:

\[
\mathrm{CI}_{95\%,sessions}
\approx[2{,}376;\,3{,}624]\text{ điểm/buổi},
\]

\[
\mathrm{CI}_{95\%,premium}
\approx[2{,}867;\,7{,}133]\text{ điểm}.
\]

Cách hiểu frequentist: **nếu** lặp lại quy trình lấy mẫu và tính interval rất nhiều lần trong điều kiện giả định phù hợp, khoảng 95% các intervals được tạo sẽ chứa hệ số tổng thể cố định. **Không nói “có 95% xác suất \(\beta_2\) nằm trong interval này”** như một xác suất hậu nghiệm cho hệ số cố định.

### 4.7. Bảng kiểm tra hệ số thay vì đọc màn hình thủ công

~~~python
ci = fit.conf_int(alpha=0.05)
coef_report = pd.DataFrame({
    "estimate": fit.params,
    "standard_error": fit.bse,
    "t_stat": fit.tvalues,
    "p_value": fit.pvalues,
    "ci_low_95": ci.iloc[:, 0],
    "ci_high_95": ci.iloc[:, 1],
})
print(coef_report.round(6).to_string())

assert list(coef_report.index) == [
    "Intercept", "sessions", "premium"
]
assert (coef_report["ci_low_95"] <
        coef_report["estimate"]).all()
assert (coef_report["ci_high_95"] >
        coef_report["estimate"]).all()
~~~

**Nên báo cả estimate, CI và đơn vị**, không chỉ sao p-value; ví dụ: “giữ gói cố định, thêm một sessions đi kèm ước lượng +3 điểm tương tác; khoảng tin cậy theo OLS 95% khoảng 2,38–3,62 điểm/buổi trong fixture”.

## 5. Tự tính SE và CI bằng công thức — không lệ thuộc một bảng in

### 5.1. MSE của residual

Dãy residual trong mỗi nhóm là \((1,-2,1,1,-2,1)\). Tổng bình phương một nhóm:

\[
1^2+(-2)^2+1^2+1^2+(-2)^2+1^2
=12.
\]

Hai nhóm:

\[
\mathrm{SSE}=12+12=\boxed{24\text{ điểm}^2}.
\]

Với ba hệ số gồm intercept:

\[
\widehat{\sigma}^2=\frac{24}{12-3}
=\frac83\approx2{,}6667,
\quad
\widehat{\sigma}=\sqrt{8/3}
\approx1{,}633\text{ điểm}.
\]

**Tại sao chia 9, không chia 12?** OLS đã ước lượng ba hệ số từ dữ liệu, làm tiêu hao ba bậc tự do. Đây là residual mean square, không phải mean squared residual theo mẫu số \(n\) để đánh giá train loss.

### 5.2. Standard error của sessions

Với mỗi nhóm có \(x=0,\ldots,5\), trung bình \(\bar x=2{,}5\). Tổng bình phương quanh mean:

\[
\sum_{x=0}^{5}(x-2{,}5)^2
=17{,}5.
\]

Hai nhóm cân bằng:

\[
S_{xx}=2\times17{,}5=\boxed{35}.
\]

Vì premium trực giao với sessions sau khi đã center theo nhóm trong fixture:

\[
\operatorname{SE}(\widehat\beta_1)
=\sqrt{\frac{\widehat{\sigma}^2}{S_{xx}}}
=\sqrt{\frac{8/3}{35}}
=\sqrt{\frac8{105}}
\approx\boxed{0{,}2760}.
\]

Khoảng tin cậy hai phía mức 95%:

\[
3\pm2{,}26216(0{,}2760)
\approx\boxed{[2{,}376;\,3{,}624]}.
\]

### 5.3. Standard error của premium

Hai nhóm cùng \(n_0=n_1=6\), và các mức sessions giống nhau. Trong **thiết kế đặc biệt cân bằng** này:

\[
\operatorname{SE}(\widehat\beta_2)
=\sqrt{\widehat{\sigma}^2
\left(\frac1{n_0}+\frac1{n_1}\right)}
=\sqrt{\frac83\times\frac13}
=\sqrt{\frac89}
\approx\boxed{0{,}9428}.
\]

Khoảng 95%:

\[
5\pm2{,}26216(0{,}9428)
\approx\boxed{[2{,}867;\,7{,}133]}.
\]

**Không áp công thức đơn giản của hai nhóm này cho mọi dữ liệu có covariates không cân bằng.** Nói chung phải dùng covariance matrix của chính thiết kế \(X\), kể cả tương quan giữa các predictors.

### 5.4. Standard error của intercept

Ở \(x=0,g=0\), intercept có phương sai (trong thiết kế này):

\[
\operatorname{Var}(\widehat\beta_0)
=\widehat{\sigma}^2\left(
\frac16+\frac{\bar x^2}{S_{xx}}\right)
=\frac83\left(\frac16+\frac{6{,}25}{35}\right)
=\frac{58}{63}.
\]

Vì thế:

\[
\operatorname{SE}(\widehat\beta_0)
=\sqrt{58/63}\approx0{,}9595.
\]

Mức 95% quanh intercept 20 khoảng **[17,83; 22,17]**. Cần nhớ **intercept uncertainty** không giống prediction uncertainty tại giá trị x bất kỳ.

### 5.5. Đối chiếu theo t-distribution trong Python

~~~python
critical_t = float(student_t.ppf(0.975, df=int(fit.df_resid)))
assert np.isclose(critical_t, 2.2621571628)

expected_se_sessions = np.sqrt(8.0/105.0)
expected_se_premium = np.sqrt(8.0/9.0)
expected_se_intercept = np.sqrt(58.0/63.0)

assert np.isclose(
    fit.bse["sessions"], expected_se_sessions
)
assert np.isclose(
    fit.bse["premium"], expected_se_premium
)
assert np.isclose(
    fit.bse["Intercept"], expected_se_intercept
)

manual_ci_sessions = [
    3.0 - critical_t*expected_se_sessions,
    3.0 + critical_t*expected_se_sessions,
]
manual_ci_premium = [
    5.0 - critical_t*expected_se_premium,
    5.0 + critical_t*expected_se_premium,
]

assert np.allclose(
    fit.conf_int().loc["sessions"].to_numpy(),
    manual_ci_sessions
)
assert np.allclose(
    fit.conf_int().loc["premium"].to_numpy(),
    manual_ci_premium
)
print("t critical:", critical_t)
print("Manual CI sessions:", manual_ci_sessions)
print("Manual CI premium:", manual_ci_premium)
~~~

**Dữ liệu và công thức ở đây làm OLS kiểm tra được bằng tay**, nhưng các con số p-value/SE này không phải kết quả nghiên cứu ngoài đời: sai lệch e đã được **chọn có chủ đích**, không hình thành từ một mẫu ngẫu nhiên được thiết kế để suy luận.

## 6. Các chỉ số mô hình ở phần đầu summary

### 6.1. R-squared

\[
R^2=1-\frac{\mathrm{SSE}}{\mathrm{SST}},
\quad
\mathrm{SST}=\sum_i(y_i-\bar y)^2.
\]

Trong fixture:

\[
\mathrm{SST}=\boxed{414},\qquad
\mathrm{SSE}=24,\qquad
R^2=1-\frac{24}{414}
=\boxed{0{,}9420\ldots}.
\]

Một cách đọc đúng: **mô hình giải thích theo nghĩa phân rã bình phương sai lệch xấp xỉ 94,2% biến thiên engagement score trong mẫu**. Không phát biểu “94,2% tương tác là do sessions và gói Premium gây ra” hay “mô hình dự đoán đúng 94,2% khách”.

R² **không trực tiếp đo khả năng dự báo ngoài mẫu**, và thường không giảm khi thêm biến vào OLS với intercept (dù biến mới vô ích).

### 6.2. Adjusted R-squared

\[
\overline{R}^2
=1-(1-R^2)\frac{n-1}{n-p}.
\]

Ở đây \(n=12,p=3\):

\[
\overline{R}^2
=1-\frac{24}{414}\frac{11}{9}
\approx\boxed{0{,}9291}.
\]

Adjusted R² điều chỉnh theo số predictors nhưng **không thay thế validation/test**, không xác định causal validity. Có thể âm trong mô hình kém.

### 6.3. F-statistic cho toàn bộ phần slope

Khi có intercept và hai predictors, kiểm định tổng quát:

\[
H_0:\beta_1=\beta_2=0.
\]

Tổng bình phương được mô hình giải thích:

\[
\mathrm{SSR}=\mathrm{SST}-\mathrm{SSE}
=414-24=390.
\]

Vì \(df_{\mathrm{model}}=2\), \(df_{\mathrm{resid}}=9\):

\[
F=\frac{\mathrm{SSR}/2}{\mathrm{SSE}/9}
=\frac{195}{8/3}
=\boxed{73{,}125}.
\]

F p-value nhỏ cho biết dữ liệu không phù hợp với null **theo giả định mô hình và quy trình lấy mẫu**. Nó không chứng minh cả hai predictors đều có tác động nhân quả, cũng không bảo đảm model không thiếu biến.

### 6.4. AIC/BIC và Likelihood

Statsmodels có thể in **Log-Likelihood, AIC, BIC**:

- Đây là tiêu chí so mô hình dựa trên likelihood và penalty cho độ phức tạp theo quy ước cụ thể.
- Giá trị AIC/BIC **không phải phần trăm đúng**, không tự nói mô hình có residual tốt hoặc là causal.
- So AIC/BIC có ý nghĩa nhất khi **cùng target, cùng số hàng quan sát và cùng nền tảng likelihood**, không so tùy tiện một model trên 12 tài khoản với model trên 200 tài khoản khác.
- Nếu trọng tâm là prediction, hãy có **holdout theo quy trình lấy mẫu phù hợp**.

### 6.5. Các chỉ số dễ nhầm

| Mục trong summary | Câu hỏi trả lời | Không phải |
| --- | --- | --- |
| **No. Observations** | Model thực sự dùng bao nhiêu hàng? | Tổng hàng nguồn nếu tự drop NA |
| **Df Model** | Có bao nhiêu bậc tự do predictors? | Bao gồm intercept trong con số này |
| **Df Residuals** | \(n-p\) bậc tự do residual | Số hàng dữ liệu còn lại |
| **R-squared** | Mức giải thích SSE/SST trong mẫu | Causal % hoặc accuracy % |
| **Adj. R-squared** | Điều chỉnh độ khớp theo tham số | Out-of-sample accuracy |
| **F-statistic** | Kiểm định slopes đồng thời | Kiểm định mọi giả định OLS |
| **Prob(F-statistic)** | P-value của giả thuyết chung | Khả năng null đúng |
| **AIC/BIC** | So likelihood/complexity dưới điều kiện thích hợp | Chỉ số hiệu quả kinh doanh |
| **Cond. No.** | Dấu hiệu conditioning của ma trận thiết kế | Phán quyết tự động có confounding |

### 6.6. Đối soát tổng độ khớp trong Python

~~~python
y = df["engagement_score"].to_numpy(dtype=float)
sst = float(np.sum((y - y.mean())**2))
sse = float(np.sum(fit.resid**2))
ssr = sst-sse
manual_r2 = 1.0 - sse/sst
manual_adj_r2 = 1.0 - (
    (sse / float(fit.df_resid)) /
    (sst / (len(df)-1))
)
manual_f = (
    (ssr / float(fit.df_model)) /
    (sse / float(fit.df_resid))
)

assert np.isclose(sst, 414.0)
assert np.isclose(sse, 24.0)
assert np.isclose(ssr, 390.0)
assert np.isclose(manual_r2, fit.rsquared)
assert np.isclose(manual_adj_r2, fit.rsquared_adj)
assert np.isclose(manual_f, 73.125)
assert np.isclose(manual_f, fit.fvalue)

print({
    "SST": sst,
    "SSE": sse,
    "SSR": ssr,
    "R_squared": manual_r2,
    "Adjusted_R_squared": manual_adj_r2,
    "F_statistic": manual_f,
    "residual_mse": fit.mse_resid,
})
~~~

## 7. Fitted values và residuals: tính trên từng tài khoản

### 7.1. Residual là gì?

\[
\widehat y_i=20+3x_i+5g_i,
\qquad
\widehat e_i=y_i-\widehat y_i.
\]

Trong bảng kết quả statsmodels, **fit.fittedvalues** là \(\widehat y_i\), còn **fit.resid** là \(y_i-\widehat y_i\). **Residual không phải forecast error trên tài khoản tương lai**: fitted values được ước lượng bằng chính 12 hàng đã dùng fit, nên có lợi thế in-sample.

### 7.2. Bảng residual đã biết trước bằng tay

| Account | Actual | Fitted | Residual = Actual − Fitted |
| --- | ---: | ---: | ---: |
| S01 | 21 | 20 | **+1** |
| S02 | 21 | 23 | **−2** |
| S03 | 27 | 26 | **+1** |
| S04 | 30 | 29 | **+1** |
| S05 | 30 | 32 | **−2** |
| S06 | 36 | 35 | **+1** |
| P01 | 26 | 25 | **+1** |
| P02 | 26 | 28 | **−2** |
| P03 | 32 | 31 | **+1** |
| P04 | 35 | 34 | **+1** |
| P05 | 35 | 37 | **−2** |
| P06 | 41 | 40 | **+1** |

Trong fixture, residual mỗi nhóm là cùng dãy đã thiết kế. Do vậy:

\[
\sum_i\widehat e_i=0,
\quad
\sum_i x_i\widehat e_i=0,
\quad
\sum_i g_i\widehat e_i=0.
\]

Đây là tính trực giao **đại số** của OLS với intercept và nghiệm chuẩn, **không phải chứng minh dữ liệu đến từ mô hình đúng, residuals độc lập hoặc phân phối chuẩn**.

### 7.3. Lấy fitted/residuals và kiểm tra số học

~~~python
diagnostic_table = df.copy()
diagnostic_table["fitted"] = np.asarray(fit.fittedvalues)
diagnostic_table["residual"] = np.asarray(fit.resid)
diagnostic_table["squared_residual"] = (
    diagnostic_table["residual"] ** 2
)

expected_residual = np.array(
    [1, -2, 1, 1, -2, 1] * 2, dtype=float
)
expected_fitted = (
    20 + 3*df["sessions"].to_numpy()
    + 5*df["premium"].to_numpy()
)

assert np.allclose(
    diagnostic_table["fitted"].to_numpy(), expected_fitted
)
assert np.allclose(
    diagnostic_table["residual"].to_numpy(),
    expected_residual
)
assert np.isclose(
    diagnostic_table["squared_residual"].sum(), 24.0
)
assert np.isclose(
    diagnostic_table["residual"].mean(), 0.0
)
print(diagnostic_table[[
    "account_id", "sessions", "premium",
    "engagement_score", "fitted", "residual"
]].round(6).to_string(index=False))
~~~

### 7.4. Kiểm tra normal equations bằng ma trận thiết kế

Với \(X\) gồm cột 1, sessions và premium, nghiệm OLS đáp ứng:

\[
X^\top\widehat{\boldsymbol e}=\boldsymbol 0.
\]

~~~python
X = np.column_stack([
    np.ones(len(df)),
    df["sessions"].to_numpy(dtype=float),
    df["premium"].to_numpy(dtype=float),
])
e = np.asarray(fit.resid, dtype=float)

assert X.shape == (12, 3)
assert np.allclose(X.T @ e, np.zeros(3), atol=1e-10)
assert np.linalg.matrix_rank(X) == 3

print("X' residual:", X.T @ e)
~~~

**Giới hạn:** Trực giao chỉ đúng theo predictors **có trong mô hình**. Residual vẫn có thể liên quan tới **biến bỏ sót** như tuổi tài khoản, marketing exposure hoặc chất lượng dịch vụ. Thỏa điều kiện \(X^\top e=0\) không loại bỏ confounding.

### 7.5. Phân biệt các thước đo lỗi

| Metric | Công thức | Fixture | Ý nghĩa |
| --- | --- | ---: | --- |
| **SSE** | \(\sum e_i^2\) | **24 điểm²** | Tổng bình phương residual |
| **In-sample MSE** | SSE/n | **2 điểm²** | Trung bình bình phương lỗi train |
| **Residual MSE** | SSE/(n−p) | **8/3 điểm²** | Ước lượng phương sai lỗi theo OLS |
| **Train RMSE** | \(\sqrt{\mathrm{SSE}/n}\) | **\(\sqrt2\approx1{,}414\) điểm** | Sai số khớp train với mẫu số n |
| **Residual standard error** | \(\sqrt{\mathrm{SSE}/(n-p)}\) | **≈1,633 điểm** | Thang dao động sai số sau chỉnh bậc tự do |
| **Train MAE** | \(\sum|e_i|/n\) | **16/12≈1,333 điểm** | Trung bình trị tuyệt đối residual |

**statsmodels fit.mse_resid = SSE/(n−p)**, không phải train MSE=SSE/n. Nếu một hệ thống báo “RMSE=1,41” còn summary báo residual standard error “1,63”, có thể hai công cụ dùng **mẫu số khác nhau**, không nhất thiết là lỗi.

~~~python
train_mse = float(np.mean(np.asarray(fit.resid)**2))
train_rmse = float(np.sqrt(train_mse))
train_mae = float(np.mean(np.abs(fit.resid)))
rse = float(np.sqrt(fit.mse_resid))

assert np.isclose(train_mse, 2.0)
assert np.isclose(train_rmse, np.sqrt(2.0))
assert np.isclose(train_mae, 16.0/12.0)
assert np.isclose(rse, np.sqrt(8.0/3.0))
print({
    "train_MSE": train_mse,
    "train_RMSE": train_rmse,
    "train_MAE": train_mae,
    "residual_standard_error": rse,
})
~~~

## 8. Nhìn residual để đánh giá mô hình có thể thiếu gì

### 8.1. Residual versus fitted

~~~python
fig, ax = plt.subplots(figsize=(8, 4.5))
ax.scatter(fit.fittedvalues, fit.resid)
ax.axhline(0, linestyle="--")
ax.set_xlabel("Fitted engagement score (điểm)")
ax.set_ylabel("Residual: actual - fitted (điểm)")
ax.set_title("OLS residuals vs fitted values — dữ liệu giả định")
ax.grid(alpha=0.25)
plt.tight_layout()
plt.show()
~~~

Diễn giải:

- **Dải quanh 0 không có hình dạng rõ:** phù hợp hơn với đặc tả tuyến tính, nhưng chưa chứng minh đúng.
- **Đường cong hình chữ U/S:** gợi ý cần biến phi tuyến hoặc interaction.
- **Hình phễu** (residual spread rộng khi fitted lớn): có thể là heteroskedasticity.
- **Một số residual rất lớn:** cần xem outliers, errors hoặc event đặc biệt.
- **Các dải riêng theo nhóm:** có thể còn hiệu ứng nhóm chưa mô hình đúng.

Fixture có chỉ **12 quan sát** và residual pattern được dựng tay; biểu đồ minh họa thao tác, **không phải một phép xác nhận giả định thống kê**.

### 8.2. Residual versus sessions, tách nhóm

~~~python
fig, ax = plt.subplots(figsize=(8, 4.5))
for plan_name, group in diagnostic_table.groupby("plan"):
    ax.scatter(
        group["sessions"], group["residual"],
        label=plan_name
    )
ax.axhline(0, linestyle="--")
ax.set_xlabel("Sessions (buổi/tài khoản/tháng)")
ax.set_ylabel("Residual (điểm)")
ax.set_title("Residual pattern theo sessions và plan")
ax.legend()
ax.grid(alpha=0.25)
plt.tight_layout()
plt.show()
~~~

Nếu residual của Premium tăng theo sessions nhưng Standard giảm, mô hình **cùng một slope cho cả hai nhóm** có thể sai. Khi đó có thể thử tương tác **sessions × plan** và đánh giá ngoài mẫu, không chỉ thêm vì p-value trông đẹp.

### 8.3. Histogram và Q–Q plot

~~~python
fig, ax = plt.subplots(figsize=(7, 4))
ax.hist(fit.resid, bins=5, edgecolor="black")
ax.set_xlabel("Residual (điểm)")
ax.set_ylabel("Số tài khoản")
ax.set_title("Phân bố residual — fixture nhỏ")
plt.tight_layout()
plt.show()

sm.qqplot(fit.resid, line="45", fit=True)
plt.title("Normal Q-Q plot — residual OLS")
plt.tight_layout()
plt.show()
~~~

Q–Q plot so các quantiles mẫu với phân phối chuẩn giả định. Trên 12 quan sát với residual chỉ nhận 1 hoặc −2, hình Q–Q không thể diễn giải như nghiên cứu thực tế có cỡ mẫu đủ lớn. **OLS không đòi residual luôn phân phối chuẩn để tính hệ số bình phương tối thiểu**, nhưng **t-/F-inference chính xác trong mẫu nhỏ** cần các giả định mạnh hơn (bao gồm dạng sai số chuẩn thích hợp).

### 8.4. Phần dư theo thời gian chỉ có nghĩa khi có trục thời gian

Một bảng 12 tài khoản được sắp theo Standard rồi Premium **không phải chuỗi thời gian**. Nếu in Durbin-Watson từ summary và đọc như “khách có autocorrelation”, bạn đang đặt quan hệ phụ thuộc theo **thứ tự hàng tùy ý**.

Durbin–Watson thường được dùng để xem autocorrelation bậc một trong **phần dư theo trật tự thời gian có nghĩa**. Nếu một account có nhiều tháng, cần sắp **account/date**, dùng mô hình panel/time-series hoặc cluster-robust covariance phù hợp; không dùng index dòng bất kỳ.

### 8.5. Kiểm định Breusch–Pagan như một tín hiệu

Breusch–Pagan test dùng để xem bằng chứng thống kê về **phương sai sai số có phụ thuộc predictors** hay không, theo đặc tả của test.

~~~python
bp_lm, bp_lm_p, bp_f, bp_f_p = het_breuschpagan(
    fit.resid, fit.model.exog
)
print({
    "BP_LM": bp_lm,
    "BP_LM_p_value": bp_lm_p,
    "BP_F": bp_f,
    "BP_F_p_value": bp_f_p,
})
~~~

**Không diễn giải p>0,05 là “chứng minh homoskedasticity”.** Mẫu 12 nhỏ, test có power thấp; dữ liệu residual được tạo theo thiết kế; kiểm định có giả định riêng. Ngược lại, p nhỏ là cảnh báo cần xem plots, measurement và đặc tả, không tự cho biết phải loại biến nào.

### 8.6. Heteroskedasticity, nonlinearity, dependence khác nhau

| Vấn đề | Biểu hiện | Tác động | Cách phản ứng |
| --- | --- | --- | --- |
| **Heteroskedasticity** | Variance residual thay theo fitted/x | Conventional SE có thể sai | HC3/HC2, sửa variance structure, kiểm tra mô hình |
| **Nonlinearity** | Residual có dạng cong | Model conditional mean có thể sai | Polynomial/spline/transform phù hợp, kiểm tra holdout |
| **Serial correlation** | Residual có mẫu theo thời gian | SE và forecast interval sai | Time-aware model, HAC hoặc error structure thích hợp |
| **Within-cluster dependence** | Nhiều hàng cùng tài khoản/cửa hàng | Pseudoreplication, SE có thể quá nhỏ | Cluster-robust hoặc mixed models, đúng randomization unit |
| **Outliers/influence** | Vài account làm đổi hệ số nhiều | Estimator nhạy | Kiểm tra nguồn, sensitivity, robust regression |
| **Missing omitted variable** | Residual liên hệ yếu tố bị bỏ qua | Biased association nếu tương quan với x | Thiết kế, bổ sung covariates, causal strategy |

**HC3 sửa cách ước lượng covariance theo một số điều kiện, không tự sửa nonlinearity, endogeneity, missing not at random hoặc dependence trong cụm.**

## 9. Leverage, residual chuẩn hóa và điểm có ảnh hưởng

### 9.1. Phân biệt outlier, leverage và influence

Ba khái niệm rất hay bị trộn:

- **Outlier theo y/residual:** quan sát có engagement score cách xa giá trị fitted theo chiều dọc.
- **High leverage:** quan sát có cấu hình predictors (sessions/gói) xa vùng trung tâm của ma trận thiết kế.
- **Influential observation:** quan sát mà sự có/không có nó hoặc biến động giá trị của nó **làm thay đổi đáng kể kết quả fit**.

Một điểm leverage cao có thể vẫn nằm sát đường và không ảnh hưởng nhiều. Một residual lớn nhưng x gần trung tâm có thể ít xoay slope. **Không nên tự loại dữ liệu chỉ vì Cook's D vượt một heuristic**.

### 9.2. Hat matrix

Trong OLS:

\[
\widehat{\boldsymbol y}=H\boldsymbol y,
\quad
H=X(X^\top X)^{-1}X^\top.
\]

\(h_{ii}\) là leverage của quan sát \(i\). Trung bình:

\[
\frac1n\sum_i h_{ii}=\frac pn.
\]

Với \(p=3,n=12\):

\[
\operatorname{mean}(h_{ii})=3/12=\boxed{0{,}25}.
\]

Trong thực hành, ngưỡng như \(2p/n\) hay \(3p/n\) chỉ là **gợi ý review**, không phải kiểm định chính thức hoặc tiêu chuẩn xóa dữ liệu.

### 9.3. Studentized residual và Cook's distance

**Internally/externally studentized residuals** điều chỉnh phần dư theo ước lượng variance và leverage; **Cook's D** xem độ nhạy tương đối của fitted coefficient vector khi bỏ một quan sát.

~~~python
influence = fit.get_influence()
influence_report = diagnostic_table[[
    "account_id", "sessions", "premium",
    "engagement_score", "fitted", "residual"
]].copy()
influence_report["leverage"] = (
    influence.hat_matrix_diag
)
influence_report["studentized_external"] = (
    influence.resid_studentized_external
)
influence_report["cooks_distance"] = (
    influence.cooks_distance[0]
)

assert len(influence_report) == 12
assert influence_report["leverage"].between(0, 1).all()
assert np.isclose(
    influence_report["leverage"].sum(), 3.0
)
assert np.isfinite(
    influence_report[[
        "leverage", "studentized_external",
        "cooks_distance"
    ]]
).all().all()

print(
    influence_report.sort_values(
        "cooks_distance", ascending=False
    ).round(5).to_string(index=False)
)
~~~

### 9.4. Biểu đồ residual so leverage

~~~python
fig, ax = plt.subplots(figsize=(8, 4.5))
ax.scatter(
    influence_report["leverage"],
    influence_report["studentized_external"],
    s=(
        40 +
        500 * influence_report["cooks_distance"]
    )
)
ax.axhline(0, linestyle="--")
ax.set_xlabel("Leverage (hat diagonal)")
ax.set_ylabel("Externally studentized residual")
ax.set_title("Leverage vs residual; bubble size theo Cook's D")
ax.grid(alpha=0.25)
plt.tight_layout()
plt.show()
~~~

**Không gắn nhãn “dữ liệu sai” chỉ từ điểm lớn**. Một account Premium có sessions cao và điểm cao có thể là trường hợp có thật, quan trọng cho sản phẩm. Điều tra **source accuracy, policy, tính lặp lại và sensitivity**, không tự xóa để p-value nhỏ hơn.

### 9.5. Thử nghiệm độ nhạy có chủ đích: một điểm bị nhập sai

**Tình huống độc lập, không thay bộ dữ liệu chính:** Giả sử điểm tương tác tài khoản P06 bị ghi là **90 thay vì 41**. Đây là lỗi nhập liệu giả định để minh họa độ nhạy OLS.

~~~python
contaminated = df.copy()
contaminated.loc[
    contaminated["account_id"].eq("P06"),
    "engagement_score"
] = 90

contaminated_fit = smf.ols(
    "engagement_score ~ sessions + premium",
    data=contaminated
).fit()

sensitivity = pd.DataFrame({
    "clean_coef": fit.params,
    "contaminated_coef": contaminated_fit.params,
})
sensitivity["difference"] = (
    sensitivity["contaminated_coef"] -
    sensitivity["clean_coef"]
)
print(sensitivity.round(4).to_string())
print({
    "original_SSE": float(fit.ssr),
    "contaminated_SSE": float(contaminated_fit.ssr),
})

assert (
    contaminated.loc[
        contaminated["account_id"].eq("P06"),
        "engagement_score"
    ].iloc[0] == 90
)
assert df.loc[df["account_id"].eq("P06"),
              "engagement_score"].iloc[0] == 41
assert not np.allclose(
    contaminated_fit.params.to_numpy(),
    fit.params.to_numpy()
)
~~~

**Không trộn kết quả contaminated vào phần tính CI/residual của fixture gốc.** Trên dữ liệu thật, thay đổi 41 thành 90 chỉ hợp lệ khi có **nguồn xác thực**; nếu 90 là outcome thực, cần báo sensitivity và chọn phương pháp phù hợp, không sửa thành 41 để giữ hệ số đẹp.

### 9.6. Leave-one-out như một cách kiểm tra ổn định

~~~python
loo_rows = []
for account in df["account_id"]:
    subset = df.loc[
        df["account_id"].ne(account)
    ]
    loo_fit = smf.ols(
        "engagement_score ~ sessions + premium",
        data=subset
    ).fit()
    loo_rows.append({
        "left_out": account,
        "intercept": float(loo_fit.params["Intercept"]),
        "sessions_coef": float(loo_fit.params["sessions"]),
        "premium_coef": float(loo_fit.params["premium"]),
    })

loo = pd.DataFrame(loo_rows)
loo["sessions_change"] = loo["sessions_coef"] - 3.0
loo["premium_change"] = loo["premium_coef"] - 5.0
assert len(loo) == 12
assert loo["left_out"].is_unique
print(loo.round(5).to_string(index=False))
~~~

Với n=12, loại một account có thể làm hệ số dao động. Đây là **sensitivity diagnostic**, không phải cross-validation forecast quality. Nếu một vài account quyết định gần hết kết quả, báo rõ uncertainty, sample composition và hạn chế ngoại suy.

## 10. Robust standard errors HC3: điều chỉnh suy luận, không thay hệ số

### 10.1. Vì sao OLS SE thông thường có thể sai?

OLS coefficient vẫn có thể nhất quán theo các điều kiện thích hợp dù sai số **heteroskedastic**; nhưng covariance \(\widehat\sigma^2(X^\top X)^{-1}\) giả định phương sai sai số như nhau. Nếu nhóm Premium có biến động score cao hơn Standard hoặc variance tăng với sessions, **SE thường** có thể làm CI/p-values quá tự tin hoặc quá thận trọng.

Một dạng sandwich covariance heteroskedasticity-consistent:

\[
\widehat V_{\mathrm{HC}}
=(X^\top X)^{-1}
\left(
\sum_i w_i\,x_i x_i^\top\widehat e_i^2
\right)
(X^\top X)^{-1},
\]

với \(x_i\) là vector predictors của tài khoản \(i\). **HC3** thường dùng trọng số \(\widehat e_i^2/(1-h_{ii})^2\) trong middle matrix để điều chỉnh theo leverage.

**Không có HC estimator nào bảo đảm SE chính xác cho mọi mẫu nhỏ hoặc mọi dạng phụ thuộc.** Với n=12, CI robust cũng cần được xem là ví dụ kỹ thuật, không là kết luận khảo sát thực tế.

### 10.2. Thay covariance, giữ nguyên fitted coefficients

~~~python
robust_hc3 = fit.get_robustcov_results(
    cov_type="HC3"
)

hc3_names = fit.model.exog_names
hc3_ci = robust_hc3.conf_int(alpha=0.05)
hc3_report = pd.DataFrame({
    "term": hc3_names,
    "OLS_coef": fit.params.to_numpy(),
    "OLS_SE": fit.bse.to_numpy(),
    "HC3_coef": np.asarray(robust_hc3.params),
    "HC3_SE": np.asarray(robust_hc3.bse),
    "HC3_p_value": np.asarray(robust_hc3.pvalues),
    "HC3_CI_low": hc3_ci[:, 0],
    "HC3_CI_high": hc3_ci[:, 1],
})

assert np.allclose(
    robust_hc3.params, fit.params.to_numpy()
)
assert len(hc3_report) == 3
assert np.isfinite(
    hc3_report[[
        "HC3_SE", "HC3_CI_low", "HC3_CI_high"
    ]]
).all().all()
print(hc3_report.round(5).to_string(index=False))
~~~

**Đọc kết quả:** Ước lượng coefficients không đổi vì HC3 chỉ thay cách tính covariance/SE, từ đó CI/t/p có thể đổi. Không mặc định HC3 SE **luôn lớn hơn** SE thường; hướng chênh phụ thuộc leverage và residual pattern. Cần ghi tên covariance estimator trong báo cáo.

### 10.3. Fit trực tiếp với covariance HC3

~~~python
fit_hc3_direct = smf.ols(
    "engagement_score ~ sessions + premium",
    data=df
).fit(cov_type="HC3")

assert np.allclose(
    fit_hc3_direct.params.to_numpy(),
    fit.params.to_numpy()
)
assert np.allclose(
    fit_hc3_direct.bse.to_numpy(),
    np.asarray(robust_hc3.bse)
)
print(fit_hc3_direct.summary())
~~~

**Quan trọng:** Hai cách gọi cho cùng coefficients và HC3 SE nhưng phần **p-value/CI tham chiếu** có thể phụ thuộc cấu hình **use_t** và phiên bản statsmodels (một cách dùng t, cách khác dùng normal). Nếu bạn cần so sánh confidence intervals chính xác giữa hai API, phải **đồng bộ reference distribution**, ví dụ chọn use_t rõ ràng theo phương pháp báo cáo. Đừng coi khác biệt p-values giữa hai bảng là do coefficients thay đổi.

### 10.4. Nếu dữ liệu có nhiều tháng/tài khoản?

Tình huống dữ liệu thật: một account xuất hiện qua **6 tháng**, residual trong cùng account có thể tương quan mạnh. HC3 chỉ xử lý heteroskedasticity dạng quan sát độc lập; **không tự sửa within-account dependence**.

Lúc đó có thể cần:

- **Cluster-robust covariance** theo account_id, nếu số cụm đủ lớn và điều kiện phù hợp.
- **Panel/mixed effects models** để mô hình hóa cấu trúc lặp.
- **HAC** khi sai số theo thời gian có tương quan theo một cấu trúc phù hợp.
- Thiết kế inference theo **đơn vị ngẫu nhiên hóa/cluster thực**, không xem mỗi sự kiện click là một lần ngẫu nhiên hóa độc lập.

Với **ít clusters**, cluster-robust SE và các p-values tiêu chuẩn có thể kém chính xác; cân nhắc small-sample adjustments, randomization inference hoặc phương pháp cụm thích hợp theo thiết kế.

### 10.5. Những điều HC3 không giải quyết

| Vấn đề | HC3 có giải quyết? | Cần làm thêm |
| --- | --- | --- |
| Heteroskedastic covariance theo giả định thích hợp | **Có thể giúp** | Residual diagnostics, sample adequacy |
| Omitted-variable/confounding | **Không** | Thiết kế, covariates/causal analysis |
| Biến đo sai hoặc score bị ghi nhầm | **Không** | Data QA, sensitivity |
| Endogeneity/reverse causality | **Không** | Nghiên cứu thiết kế phù hợp |
| Phi tuyến của conditional mean | **Không** | Sửa model form, interactions, spline |
| Within-account correlation | **Không** | Cluster/mixed/panel |
| Selection bias của sample | **Không** | Sampling/design, representativeness |
| Model overfitting | **Không** | Validation/test, regularization |
| Thiếu biến chính sách/segment | **Không** | Business context và model review |

## 11. Khoảng tin cậy cho trung bình và khoảng dự đoán cho cá nhân

### 11.1. Ba loại khoảng rất khác nhau

Giả sử muốn tính điểm tương tác của một tài khoản Premium có **3 sessions**. Mô hình cho:

\[
\widehat y_{\mathrm{Premium},x=3}
=20+3(3)+5=\boxed{34\text{ điểm}}.
\]

Có ít nhất ba câu hỏi cần phân biệt:

1. **Coefficient CI**: Chênh Premium so Standard (\(\beta_2\)) nằm ở khoảng nào? Khoảng ví dụ **[2,867;7,133] điểm**.
2. **Mean confidence interval**: Điểm tương tác **trung bình theo mô hình** của những tài khoản Premium có 3 sessions nằm ở khoảng nào?
3. **Prediction interval**: Một tài khoản Premium **mới, riêng lẻ** có 3 sessions có thể nhận điểm trong khoảng nào theo mô hình?

**Một observation mới biến động nhiều hơn trung bình có điều kiện**, vì interval phải tính cả độ bất định của mean lẫn nhiễu cá thể.

### 11.2. Công thức ma trận

Gọi \(x_0=(1,\mathrm{sessions},\mathrm{premium})^\top\). Mean prediction:

\[
\widehat\mu_0=x_0^\top\widehat{\boldsymbol\beta}.
\]

Với OLS homoskedastic:

\[
\operatorname{SE}(\widehat\mu_0)
=\sqrt{s^2x_0^\top(X^\top X)^{-1}x_0}.
\]

Khoảng tin cậy cho mean:

\[
\widehat\mu_0
\pm t_{0.975,n-p}
\operatorname{SE}(\widehat\mu_0).
\]

Khoảng dự đoán cho một y mới dưới cùng phân phối lỗi:

\[
\widehat\mu_0\pm t_{0.975,n-p}
\sqrt{s^2+\operatorname{SE}(\widehat\mu_0)^2}.
\]

Trong khoảng dự đoán có thêm **\(s^2\)** cho biến động cá thể quanh conditional mean. Do đó, với cùng điều kiện và công thức này, **prediction interval rộng hơn mean CI**.

### 11.3. Lấy hai loại khoảng trong statsmodels

~~~python
new_accounts = pd.DataFrame({
    "sessions": [3, 3],
    "premium": [0, 1],
})
new_accounts["plan"] = ["Standard", "Premium"]

pred = fit.get_prediction(new_accounts).summary_frame(
    alpha=0.05
)
prediction_table = pd.concat(
    [
        new_accounts.reset_index(drop=True),
        pred.reset_index(drop=True),
    ],
    axis=1
)
print(prediction_table.round(4).to_string(index=False))

assert np.allclose(pred["mean"].to_numpy(), [29, 34])
assert (pred["mean_ci_upper"] > pred["mean_ci_lower"]).all()
assert (pred["obs_ci_upper"] > pred["obs_ci_lower"]).all()
assert (
    pred["obs_ci_upper"] - pred["obs_ci_lower"]
    >
    pred["mean_ci_upper"] - pred["mean_ci_lower"]
).all()
~~~

Các cột cơ bản:

| Cột từ summary_frame | Ý nghĩa |
| --- | --- |
| **mean** | \(\widehat E[y\mid x]\) |
| **mean_se** | SE của mean prediction |
| **mean_ci_lower/upper** | Confidence interval cho conditional mean |
| **obs_ci_lower/upper** | Prediction interval cho một observation mới |

**Đừng gọi mean_ci là khoảng dự đoán cho tài khoản mới.** Trên score bị giới hạn 0–100, khoảng OLS chuẩn có thể vượt miền điểm hợp lệ, nhất là khi sample nhỏ hoặc extrapolate; đó là lý do cần kiểm tra model suitability.

### 11.4. Một phép kiểm tra interval bằng tay ở sessions=3

Ở cả Standard và Premium, vì thiết kế cân bằng và \(x=3\) gần trung bình sessions=2,5, theo OLS:

\[
\operatorname{Var}(\widehat\mu_{x=3})
=\frac83\left(\frac16+\frac{(3-2{,}5)^2}{35}\right)
\approx0{,}46349,
\]

\[
\operatorname{SE}(\widehat\mu_{x=3})
\approx\boxed{0{,}681}.
\]

Với \(t_{0.975,9}\approx2{,}262\), **mean CI half-width ≈1,54 điểm**; còn prediction interval cho một observation mới có **half-width ≈4,00 điểm**.

| Đối tượng | Mean fitted | Approx. mean 95% CI | Approx. individual 95% PI |
| --- | ---: | --- | --- |
| Standard, 3 sessions | **29** | **[27,46;30,54]** | **[25,00;33,00]** |
| Premium, 3 sessions | **34** | **[32,46;35,54]** | **[30,00;38,00]** |

Các khoảng trên chỉ là **giá trị theo mô hình giả định**. Không khẳng định rằng 95% khách mới thực sẽ nằm trong khoảng, vì dữ liệu được tạo có chủ đích, phân phối residual/độ độc lập chưa được xác minh và cỡ mẫu chỉ 12.

~~~python
se_mean_theory = np.sqrt(
    (8.0/3.0) * (1.0/6.0 + 0.25/35.0)
)
ci_mean_halfwidth = critical_t * se_mean_theory
pi_halfwidth = critical_t * np.sqrt(
    (8.0/3.0) + se_mean_theory**2
)

assert np.allclose(
    pred["mean_se"].to_numpy(),
    [se_mean_theory, se_mean_theory]
)
assert np.allclose(
    pred["mean_ci_upper"].to_numpy() -
    pred["mean"].to_numpy(),
    [ci_mean_halfwidth, ci_mean_halfwidth]
)
assert np.allclose(
    pred["obs_ci_upper"].to_numpy() -
    pred["mean"].to_numpy(),
    [pi_halfwidth, pi_halfwidth]
)
print({
    "mean_SE_at_sessions3": se_mean_theory,
    "mean_CI_halfwidth": ci_mean_halfwidth,
    "prediction_interval_halfwidth": pi_halfwidth,
})
~~~

### 11.5. Extrapolation: sessions=10 chưa có trong mẫu

Mô hình tuyến tính có thể trả:

\[
\widehat y_{\mathrm{Premium},x=10}
=20+3(10)+5=\boxed{55}.
\]

Nhưng training chỉ có sessions từ **0 tới 5**. Đây là **ngoại suy**: độ dốc 3 điểm/buổi có thể không giữ nguyên khi người dùng đạt 10 buổi; engagement score cũng có giới hạn 100. Mean CI/PI dựa trên mô hình tuyến tính **không sửa được sai đặc tả do ngoại suy**.

~~~python
outside_range = pd.DataFrame({
    "sessions": [10],
    "premium": [1],
})
outside_prediction = fit.get_prediction(
    outside_range
).summary_frame(alpha=0.05)

assert np.isclose(
    outside_prediction["mean"].iloc[0], 55.0
)
assert outside_range["sessions"].iloc[0] > df["sessions"].max()
print(outside_prediction.round(4).to_string(index=False))
~~~

**Bài học:** Khi dự báo ngoài miền train, phải có cảnh báo. Một CI được tính chính xác bằng phần mềm **không bảo đảm model form còn đúng** ở x=10.

## 12. Biến phân loại, nhóm tham chiếu và tương tác

### 12.1. Dùng C(plan) thay vì cột premium viết tay

Statsmodels công thức cho phép tạo dummy từ cột nhóm:

~~~python
fit_categorical = smf.ols(
    formula=(
        "engagement_score ~ sessions + "
        "C(plan, Treatment(reference='Standard'))"
    ),
    data=df
).fit()

print(fit_categorical.params)
print(fit_categorical.conf_int(alpha=0.05))

assert np.isclose(
    fit_categorical.params["Intercept"], 20.0
)
assert np.isclose(
    fit_categorical.params["sessions"], 3.0
)
other_terms = [
    name for name in fit_categorical.params.index
    if name not in {"Intercept", "sessions"}
]
assert len(other_terms) == 1
assert np.isclose(
    fit_categorical.params[other_terms[0]], 5.0
)
assert np.allclose(
    fit_categorical.fittedvalues.to_numpy(),
    fit.fittedvalues.to_numpy()
)
~~~

**Nhóm tham chiếu là Standard** vì đã khai báo Treatment(reference='Standard'). Tên coefficient của Premium trong summary là một chuỗi dài do Patsy tạo; hãy xem **fit_categorical.params.index** thay vì giả định mọi công thức có tên cột giống nhau.

### 12.2. Đổi nhóm tham chiếu làm dấu coefficient thay đổi

Nếu dùng Premium làm reference, coefficient của Standard sẽ là **−5 điểm**, vì Standard trừ Premium ở cùng sessions:

\[
\widehat y_{\mathrm{Standard}}
-\widehat y_{\mathrm{Premium}}=-5.
\]

Intercept lúc này là **25** — điểm dự đoán Premium với sessions=0.

~~~python
fit_premium_reference = smf.ols(
    formula=(
        "engagement_score ~ sessions + "
        "C(plan, Treatment(reference='Premium'))"
    ),
    data=df
).fit()

terms = fit_premium_reference.params
assert np.isclose(terms["Intercept"], 25.0)
assert np.isclose(terms["sessions"], 3.0)
group_term = [
    x for x in terms.index
    if x not in {"Intercept", "sessions"}
]
assert len(group_term) == 1
assert np.isclose(terms[group_term[0]], -5.0)
assert np.allclose(
    fit_premium_reference.fittedvalues.to_numpy(),
    fit.fittedvalues.to_numpy()
)
print(terms)
~~~

**Đổi reference không làm fitted y, SSE hay R² đổi** nếu mô hình mã hóa tương đương. Nó chỉ làm **cách diễn giải hệ số và intercept** thay đổi. Nếu báo “Premium làm điểm tương tác tăng 5” mà không ghi nhóm tham chiếu, người đọc có thể hiểu sai hướng so sánh.

### 12.3. Thêm tương tác nếu muốn kiểm tra độ dốc theo plan

Mô hình tương tác:

\[
y_i=\beta_0+\beta_1 x_i+\beta_2 g_i
+\beta_3 x_i g_i+\varepsilon_i.
\]

Khi đó:

- Slope Standard: \(\beta_1\).
- Slope Premium: \(\beta_1+\beta_3\).
- Premium−Standard tại sessions=x: \(\beta_2+\beta_3x\).

Trong fixture, vì tạo cùng slope 3 ở cả hai nhóm, coefficient tương tác dự kiến gần **0**.

~~~python
fit_interaction = smf.ols(
    "engagement_score ~ sessions * premium",
    data=df
).fit()

print(fit_interaction.params)
assert np.isclose(
    fit_interaction.params["sessions:premium"], 0.0,
    atol=1e-10
)
assert np.allclose(
    fit_interaction.fittedvalues.to_numpy(),
    fit.fittedvalues.to_numpy()
)
assert np.isclose(fit_interaction.ssr, fit.ssr)
~~~

Trong dữ liệu thực, coefficient tương tác có CI rộng nếu mỗi nhóm ít người ở các mức sessions khác nhau. **Không thêm interactions hàng loạt rồi báo p-value nhỏ nhất** nếu chưa điều chỉnh mục tiêu và kiểm soát nhiều phép thử.

### 12.4. Scaling units ảnh hưởng số coefficient, không đổi mối liên hệ

Nếu sessions được chuyển thành **đơn vị 5 buổi**:

\[
z=x/5,
\quad
y=\beta_0+(5\beta_1)z+\beta_2g+\varepsilon.
\]

Coefficient của \(z\) sẽ là **15 điểm cho mỗi 5 buổi**, thay vì 3 điểm/buổi. Đó là cùng mô hình trên thang đo khác.

~~~python
rescaled = df.copy()
rescaled["sessions_per_five"] = rescaled["sessions"]/5.0
fit_rescaled = smf.ols(
    "engagement_score ~ sessions_per_five + premium",
    data=rescaled
).fit()

assert np.isclose(
    fit_rescaled.params["sessions_per_five"], 15.0
)
assert np.allclose(
    fit_rescaled.fittedvalues.to_numpy(),
    fit.fittedvalues.to_numpy()
)
~~~

Khi báo coefficient, **ghi đơn vị ngay cạnh giá trị**; so hệ số 15 với hệ số 3 mà không biết đơn vị sẽ sai.

## 13. Kiểm định giả thuyết về hệ số, tương phản và ngưỡng kinh doanh

### 13.1. Kiểm định một hệ số bằng statsmodels

Từ kết quả fit, câu hỏi \(H_0:\beta_1=0\) tương ứng kiểm định rằng **sessions không có liên hệ tuyến tính sau khi giữ gói cố định**, theo mô hình.

~~~python
sessions_test = fit.t_test("sessions = 0")
premium_test = fit.t_test("premium = 0")

print(sessions_test)
print(premium_test)

assert np.isclose(
    float(np.asarray(sessions_test.effect).reshape(-1)[0]),
    3.0
)
assert np.isclose(
    float(np.asarray(premium_test.effect).reshape(-1)[0]),
    5.0
)
~~~

Kiểm định \(\beta_j=0\) là **kiểm định liên hệ theo đặc tả**. Nếu có confounding, điểm tương tác bị đo sai hoặc sample không đại diện, p-value không cứu được cách diễn giải.

### 13.2. Kiểm định ngưỡng khác 0

Giả sử bộ phận sản phẩm coi **2 điểm** là ngưỡng chênh có ý nghĩa kinh doanh. Khi đó có thể kiểm tra giả thuyết:

\[
H_0:\beta_2=2.
\]

~~~python
test_premium_vs_two = fit.t_test("premium = 2")
print(test_premium_vs_two)
~~~

Khác với kiểm định null 0, test trên xem **hệ số có khác 2 theo giả định suy luận hay không**. Tuy vậy, quyết định “chênh đáng kể hơn 2 điểm” nên xem **một phía hay hai phía**, độ tin cậy, chi phí lợi ích và phân phối tổng thể. Vì fixture được dựng tay, không dùng p-value đó để ra quyết định sản phẩm thật.

### 13.3. Tương phản tuyến tính: thay cả sessions lẫn gói

Giả sử so:

- Standard có \(x\) sessions.
- Premium có \(x+1\) sessions.

Theo mô hình:

\[
\Delta=
\widehat y(x+1,1)-\widehat y(x,0)
=\widehat\beta_1+\widehat\beta_2
=3+5=\boxed{8\text{ điểm}}.
\]

Variance của tổng hai hệ số **không bằng cộng hai SE**, mà:

\[
\operatorname{Var}(\widehat\beta_1+\widehat\beta_2)
=\operatorname{Var}(\widehat\beta_1)
+\operatorname{Var}(\widehat\beta_2)
+2\operatorname{Cov}(\widehat\beta_1,\widehat\beta_2).
\]

Statsmodels tính covariance phù hợp theo model:

~~~python
contrast = fit.t_test("sessions + premium = 0")
print(contrast)

contrast_effect = float(
    np.asarray(contrast.effect).reshape(-1)[0]
)
assert np.isclose(contrast_effect, 8.0)

vcov = fit.cov_params()
manual_contrast_var = (
    vcov.loc["sessions", "sessions"]
    + vcov.loc["premium", "premium"]
    + 2.0*vcov.loc["sessions", "premium"]
)
assert np.isclose(
    np.asarray(contrast.sd).reshape(-1)[0]**2,
    manual_contrast_var
)
~~~

Trong fixture cân bằng, covariance giữa sessions và premium ở dạng mã hóa đã điều chỉnh intercept có thể gần 0. Trong dữ liệu không cân bằng, **không được tự bỏ covariance**.

### 13.4. Kiểm định đồng thời hai hệ số slope

~~~python
joint_test = fit.f_test(
    "sessions = 0, premium = 0"
)
print(joint_test)

assert np.isclose(
    float(joint_test.fvalue), 73.125
)
~~~

Đây tương ứng **F-statistic tổng quát** của mô hình có hai predictors với intercept. Nếu kiểm định nhiều contrasts khác nhau, cần chú ý **multiple testing** và lựa chọn hậu nghiệm; không nên thử hàng trăm giả thuyết rồi chỉ báo vài p-values nhỏ.

### 13.5. Từ significance đến business relevance

Giả sử hệ số phiên hoạt động có CI hẹp quanh +3 điểm, vẫn cần hỏi:

- Thêm một sessions có tạo thêm chi phí support hoặc tài nguyên không?
- Chênh score +3 có phản ánh cải thiện mục tiêu retention hoặc revenue không?
- Sessions có phải biến can thiệp được không, hay chỉ là **dấu hiệu** của khách vốn tích cực?
- Điểm số đo từ self-report, log usage hay mô hình đánh giá? Có measurement bias?
- Hệ số có ổn định theo cohort, thị trường, thiết bị hoặc thời gian không?
- Có tài khoản bị **khuyết dữ liệu hoặc selection** ra khỏi mẫu không?

**Significance thống kê không thay thế quy đổi tác động thành đơn vị kinh doanh và phân tích chi phí–lợi ích.**

## 14. Các giả định cần kiểm tra khi diễn giải kết quả OLS

### 14.1. Ma trận thiết kế có đủ thông tin

OLS thường yêu cầu **full column rank** để xác định riêng coefficients:

\[
\operatorname{rank}(X)=p.
\]

Fixture có \(n=12,p=3\) và rank3. Nếu mọi Premium account đều có sessions cao còn Standard luôn sessions thấp, rất khó phân biệt nhóm effect và sessions effect. Nếu premium được tạo đúng bằng một dummy đã có, perfect multicollinearity làm coefficients không nhận dạng duy nhất.

~~~python
singular_values = np.linalg.svd(X, compute_uv=False)
condition_number = (
    singular_values.max() / singular_values.min()
)
assert np.linalg.matrix_rank(X) == 3
assert np.all(singular_values > 0)
print({
    "design_rank": int(np.linalg.matrix_rank(X)),
    "condition_number": float(condition_number),
})
~~~

**Condition number cao** có thể chỉ ra collinearity hoặc chênh lệch thang đo. Nó không trực tiếp đo confounding và không nên dùng một ngưỡng duy nhất cho mọi dữ liệu.

### 14.2. Conditional mean specification và exogeneity

Để hiểu hệ số như một mối liên hệ ước lượng không thiên lệch dưới thiết kế đã chọn, các điều kiện thường xét bao gồm:

\[
E[\varepsilon_i\mid X]=0
\]

và mean function đúng/đủ điều kiện. **Không thể kiểm chứng \(E[\varepsilon\mid X]=0\) chỉ từ residuals**: OLS đảm bảo residual trực giao với chính X do thuật toán, kể cả khi một yếu tố bị bỏ qua tạo bias.

**Ví dụ:** Người dùng có động lực cao có thể vừa đặt nhiều sessions vừa có engagement score cao; mô hình không đo động lực sẽ gán một phần liên hệ đó vào slope sessions.

### 14.3. Homoskedasticity, independence và normality

| Giả định | Vai trò chính | Nếu không phù hợp |
| --- | --- | --- |
| **Errors có conditional mean 0** | Căn cứ cho tính không thiên lệch/nhất quán thích hợp | Endogeneity/omitted-variable bias |
| **Full rank** | Coefficients nhận dạng | Không giải hệ số riêng đáng tin |
| **Independence hoặc covariance structure biết đúng** | Tính SE và kiểm định | Cluster/HAC/correlation-aware model |
| **Homoskedasticity** | OLS SE thường theo công thức cổ điển | HC3 hoặc variance model phù hợp |
| **Normal errors** | t/F exact ở cỡ mẫu nhỏ trong classical model | Robust/asymptotic hoặc inference khác nếu phù hợp |
| **Linear functional form** | Ý nghĩa slope không đổi theo x | Polynomial/interaction/spline phù hợp |
| **No severe influential miscoding** | Model không bị lỗi dữ liệu chi phối | Source QA và sensitivity |
| **Representative sampling** | Khả năng tổng quát hóa | Sampling weights/selection analysis |

**Hệ số OLS có thể tính được dù giả định suy luận sai**, nhưng **khoảng tin cậy và p-values có thể không có độ bao phủ danh nghĩa**. Không đọc summary như bản cam kết mọi giả định đã được đáp ứng.

### 14.4. Điểm tương tác bị chặn ở 0–100

Target là một score bị giới hạn. OLS tuyến tính có thể dự đoán ngoài **0–100**, nhất là khi x lớn hoặc các group effect quá mạnh. Với dữ liệu có nhiều điểm 0/100, phương sai thay đổi theo mean hoặc có ceiling effects, cần cân nhắc:

- Mô hình mean linh hoạt hơn: spline, polynomial, interactions.
- Biến đổi target nếu phù hợp với mục tiêu.
- Mô hình dành cho tỷ lệ/bounded outcomes khi score thật có ý nghĩa tỷ lệ; không áp Beta regression cho score tùy chỉnh nếu không đáp ứng giả định.
- Hồi quy robust hoặc quantile nếu chú ý tail/median.
- Xác định **out-of-sample score** theo cách business sẽ sử dụng.

**Không tự chuẩn hóa score 0–100 thành xác suất** nếu điểm không được định nghĩa là xác suất.

## 15. Missing data, dữ liệu phân cụm và ngoại suy

### 15.1. Statsmodels có thể loại hàng NA trong formula

Một số bước xây dựng model matrix qua Patsy có thể **bỏ hàng thiếu** theo chính sách, khiến No. Observations thấp hơn nguồn. Khi triển khai, cần **tự kiểm tra nobs và patterns missing**, không chỉ dựa vào bảng summary.

~~~python
required_cols = [
    "account_id", "sessions", "premium",
    "engagement_score"
]
missing_by_col = df[required_cols].isna().sum()
assert int(missing_by_col.sum()) == 0

fit_strict = smf.ols(
    "engagement_score ~ sessions + premium",
    data=df,
    missing="raise"
).fit()
assert int(fit_strict.nobs) == len(df) == 12
assert np.allclose(
    fit_strict.params.to_numpy(),
    fit.params.to_numpy()
)
print(missing_by_col.to_string())
~~~

Trong dữ liệu thật, những tài khoản thiếu điểm engagement có thể chủ yếu là khách rời ứng dụng; drop NA sẽ **tạo selection bias**, không được coi missing completely at random mà không kiểm tra.

### 15.2. Cụm và đơn vị độc lập

Tình huống giả định **không thuộc fixture 12 accounts**: 30 account được theo dõi mỗi tháng trong 4 tháng, tạo **120 account-month rows**. Mỗi account có đặc điểm khó quan sát ổn định; residual trong account có thể tương quan.

Đây không phải 120 tài khoản độc lập. Nếu dùng inference thông thường có thể **quá tự tin** về group effect; ít nhất cần cân nhắc:

- Standard errors cluster theo **account_id** nếu phù hợp và số cụm đủ.
- Fixed effects hoặc mixed models nếu quan tâm biến thiên **trong account**.
- Diễn giải plan effect cẩn thận: nếu gói không bao giờ đổi trong cùng account, fixed-effects account có thể hấp thụ toàn bộ group effect.
- Nếu dữ liệu được ngẫu nhiên hóa theo cửa hàng, cluster SE nên tương thích với **đơn vị phân bổ thực**, không chỉ account rows.

### 15.3. Việc có nhiều dữ liệu không tự tạo tính đại diện

Một mẫu có hàng triệu events từ nhóm khách Premium hoạt động nhiều không giúp suy luận chính xác về tất cả người dùng nếu nhóm ít hoạt động bị thiếu. **Độ lớn n** làm SE nhỏ trong mô hình nhưng **không xóa selection bias**.

### 15.4. External validity và phạm vi x

Fixture chỉ có sessions=0..5. Nếu sản phẩm thật có khách sử dụng 50 lần/tháng, coefficient +3 điểm/buổi không thể dùng thẳng để dự đoán score 170 mà không điều chỉnh. Cần kiểm tra **support overlap**, segment composition, seasonality và drift.

## 16. Từ summary đến báo cáo cho các bên liên quan

### 16.1. Một scorecard thống kê có cả hệ số và giới hạn

| Nội dung báo cáo | Giá trị/mô tả từ fixture |
| --- | --- |
| **Câu hỏi** | Sessions và plan liên hệ thế nào với engagement score? |
| **Grain** | Một account trong tháng |
| **Số quan sát** | **12 accounts**, 6 Standard + 6 Premium |
| **Biến kết quả** | Engagement score, 0–100 điểm |
| **Sessions** | **+3 điểm/buổi**, OLS SE≈0,276 |
| **95% CI sessions** | **[2,376;3,624] điểm/buổi** |
| **Premium vs Standard** | **+5 điểm** khi sessions bằng nhau |
| **95% CI Premium** | **[2,867;7,133] điểm** |
| **Fitted Standard, sessions=3** | **29 điểm** |
| **Fitted Premium, sessions=3** | **34 điểm** |
| **SSE / residual df** | **24 / 9** |
| **Residual standard error** | **≈1,633 điểm** |
| **R² / Adjusted R²** | **≈0,942 / ≈0,929** |
| **Cỡ mẫu/thiết kế** | Fixture tạo có chủ đích, không có lấy mẫu ngẫu nhiên thật |
| **Inference** | OLS CI/p chỉ minh họa assumptions, không là kết quả nghiên cứu |
| **Causality** | **Chưa được xác định** từ hồi quy quan sát |
| **Generalization** | **Chưa được kiểm định** ngoài miền sessions 0–5 |

**Bảng coefficient không nên tách khỏi bảng data-quality và assumptions.** Nếu có nguy cơ chọn mẫu hoặc thiếu biến, một CI hẹp vẫn có thể bao quanh một association bị thiên lệch so với câu hỏi thực sự muốn trả lời.

### 16.2. Báo cáo ngắn có căn cứ

> Trong dữ liệu giả định gồm 12 tài khoản, hồi quy tuyến tính ước lượng điểm tương tác bằng **20 + 3 × sessions + 5 × Premium**. Giữ gói trong mô hình không đổi, mỗi buổi trải nghiệm đi kèm chênh lệch **+3 điểm** (CI 95% cổ điển khoảng **2,38–3,62**); ở cùng số buổi, gói Premium cao hơn Standard **+5 điểm** (CI khoảng **2,87–7,13**). Mô hình giải thích khoảng **94,2%** biến thiên điểm trong mẫu, residual standard error khoảng **1,63 điểm**. Tuy nhiên đây là **fixture dựng tay, n=12**, nên không xem p-values/CI là bằng chứng khái quát hóa, không kết luận việc nâng gói hoặc tăng sessions **gây** tăng điểm. Cần dữ liệu đầy đủ và thiết kế nghiên cứu phù hợp, kiểm tra residuals/heteroskedasticity/ảnh hưởng và đánh giá ngoài mẫu trước khi ứng dụng.

**Lỗi nên tránh:** Đổi đoạn trên thành “Premium giúp nâng engagement 5 điểm với độ chắc chắn 95% và mô hình đúng 94,2%”. Cả “giúp nâng” mang nghĩa nhân quả lẫn “đúng 94,2%” đều vượt những gì R² và coefficient chứng minh.

### 16.3. Mẫu sinh bảng kết quả dùng lại

~~~python
def make_ols_report(results, alpha=0.05):
    ci = results.conf_int(alpha=alpha)
    report = pd.DataFrame({
        "coef": results.params,
        "std_error": results.bse,
        "t_stat": results.tvalues,
        "p_value": results.pvalues,
        "ci_low": ci.iloc[:, 0],
        "ci_high": ci.iloc[:, 1],
    })
    metadata = {
        "nobs": int(results.nobs),
        "df_model": float(results.df_model),
        "df_resid": float(results.df_resid),
        "R_squared": float(results.rsquared),
        "adj_R_squared": float(results.rsquared_adj),
        "SSE": float(results.ssr),
        "residual_standard_error": float(
            np.sqrt(results.mse_resid)
        ),
    }
    return report, metadata

coefficient_report, model_metadata = make_ols_report(fit)
assert np.isclose(
    coefficient_report.loc["sessions", "coef"], 3.0
)
assert model_metadata["nobs"] == 12
print(coefficient_report.round(4).to_string())
print(model_metadata)
~~~

Nếu model dùng **robust covariance**, bảng metadata cần bổ sung covariance type và cách tham chiếu degrees of freedom; không ghép CI robust với SE classical thành một báo cáo sai.

### 16.4. Nên kiểm tra kỹ thuật nào trước khi hành động?

| Mục tiêu kinh doanh | Bước tiếp theo |
| --- | --- |
| **Hiểu engagement thấp ở nhóm nào** | Phân tích cohort/plan, session distributions, missing scores, confounders |
| **Đánh giá hiệu quả nâng cấp gói** | Experiment/causal inference với eligibility/holdout phù hợp |
| **Dự báo engagement tài khoản mới** | Temporal/cross-sectional holdout, MAE/RMSE, calibration/prediction intervals |
| **Chọn mục tiêu tiếp cận CS** | Kiểm tra selection/fairness, false positive cost, privacy |
| **Ước lượng hệ số có uncertainty phù hợp** | Robust/cluster SE theo sampling structure, sensitivity |
| **Lập chính sách theo 2 điểm tăng** | Business threshold, CI, chi phí, feasibility, heterogeneity |

Trong hoạt động thật, số buổi sử dụng có thể là **biến hậu can thiệp hoặc một thước đo gần như trùng với score**. Nếu engagement score đã tính trực tiếp từ sessions, hồi quy +3 có thể chỉ phản ánh **định nghĩa toán học của KPI**, không là insight hành vi. **Phải kiểm tra metric lineage**.

## 17. Những nhầm lẫn phổ biến khi đọc statsmodels

| Nhầm lẫn | Điều cần hiểu |
| --- | --- |
| **coef=3 nghĩa là tăng một buổi gây tăng 3 điểm** | Chỉ là association điều kiện theo mô hình; cần causal design |
| **Premium coef=5 nghĩa là Premium luôn cao hơn 5 điểm thực tế** | Là chênh fitted giữa nhóm cùng x; từng account có residual |
| **Intercept=20 là điểm của mọi Standard không dùng sản phẩm** | Là model conditional mean tại x0,g0, không phải mọi quan sát |
| **std err là độ lệch chuẩn của engagement score** | Là SE của coefficient, khác SD(y) và RSE |
| **p=0,05 nghĩa H0 có xác suất đúng 5%** | P-value có điều kiện trên H0 và assumptions |
| **p nhỏ chứng minh kết quả có ý nghĩa kinh doanh** | Cần effect size, CI, chi phí và KPI |
| **95% CI nghĩa beta cố định có 95% xác suất nằm trong khoảng này** | Trong frequentist CI, 95% là coverage của thủ tục lặp lại |
| **Khoảng coefficient CI cũng là prediction interval** | Các đối tượng bất định khác nhau |
| **mean_ci cũng dùng cho cá nhân mới** | Individual obs_ci thường rộng hơn |
| **R²=0,942 nghĩa forecast chính xác 94,2%** | R² giải thích biến thiên in-sample theo SSE/SST |
| **Adjusted R² thay được holdout test** | Không đo future generalization |
| **F p-value nhỏ nghĩa mọi biến đều gây tác động** | F test joint associations trong model |
| **AIC thấp là ROI cao** | AIC đo likelihood/complexity, không phải ROI |
| **Residual sum=0 chứng minh mô hình đúng** | Là tính chất OLS với intercept |
| **Residual nhỏ nên không thể thiếu biến** | Omitted-variable bias có thể vẫn lớn |
| **Nếu residual Q–Q trông đẹp thì mọi giả định đúng** | Không kiểm chứng exogeneity, independence, sampling |
| **BP p>0,05 chứng minh homoskedasticity** | Không bác bỏ không đồng nghĩa chứng minh |
| **HC3 thay đổi coefficient** | HC3 chỉ đổi covariance/SE, không đổi OLS estimates |
| **HC3 sửa selection, confounding, serial correlation** | Không; cần phương pháp riêng |
| **Cluster observations là tất cả rows độc lập** | Nên xem đơn vị thực sự độc lập và số clusters |
| **Cook's D cao thì phải xóa observation** | Phải điều tra nguồn và sensitivity |
| **High leverage đồng nghĩa outlier sai** | Một điểm xa x-center có thể hoàn toàn hợp lệ |
| **Đổi reference làm Premium effect đổi bản chất** | Chỉ đổi coding/interpretation, fitted y không đổi |
| **Scale sessions thay đổi ý nghĩa dữ liệu** | Thay đơn vị coefficient, fitted dự đoán tương đương |
| **Tạo 7 dummies + intercept luôn an toàn** | Dummy-variable trap/perfect multicollinearity |
| **Không thấy NA trong bảng fit nghĩa source không missing** | Formula có thể loại hàng; phải check nobs/missing pattern |
| **Count 100 sessions trong khi train chỉ 0–5 vẫn tin CI** | Extrapolation không được bảo đảm bởi tính toán CI |
| **Một score bị chặn 0–100 có thể ngoại suy tuyến tính vô hạn** | Cần model form và outcome support |
| **Một account nhiều tháng là nhiều người độc lập** | Within-account correlation và panel structure |
| **Sample n lớn nên không còn bias do thiếu người dùng** | Size không sửa selection bias |
| **Thử nhiều mô hình rồi chỉ báo CI đẹp nhất** | Multiple-testing/model-selection bias |
| **Hệ số thống kê mô tả là đặc tả sản phẩm vĩnh viễn** | Metric definition, cohorts, market và policy có thể đổi |

## 18. Checklist kiểm tra trước khi công bố kết quả hồi quy

### 18.1. Xác định câu hỏi và grain

- [ ] Định nghĩa rõ engagement score, thang đo và cách tính.
- [ ] Grain là một tài khoản × một kỳ; không duplicate do JOIN fanout.
- [ ] Các account được chọn theo tiêu chí nào? Có bị thiếu nhóm rời ứng dụng?
- [ ] Sessions đo trong kỳ nào so với engagement score?
- [ ] Premium là trạng thái trước kỳ, trong kỳ hay cuối kỳ? Có đảo ngược nhân–quả?
- [ ] Đơn vị sessions/score được ghi trong báo cáo, timezone nếu là metric thời gian.
- [ ] Phân biệt câu hỏi **association, inference, prediction và causal impact**.

### 18.2. Dữ liệu và mô hình

- [ ] Có đúng **12 rows**, Standard=6, Premium=6 trong fixture.
- [ ] sessions là 0..5 mỗi nhóm, y đúng bảng.
- [ ] Missing/duplicates/outliers được kiểm tra trước fit.
- [ ] Formula có intercept và hai predictors, design matrix full rank.
- [ ] Categorical reference phù hợp và được khai báo.
- [ ] Coefficients kiểm tra được: intercept20, sessions3, premium5.
- [ ] Không lén chọn model sau khi xem p-values mà bỏ qua multiple testing.
- [ ] Có chẩn đoán residual pattern, variance, influence, điểm ngoại lệ.

### 18.3. Thống kê và uncertainty

- [ ] Nobs12, residual df9, SSE24, MSE8/3, RSE≈1,633.
- [ ] R²≈0,942, adjusted R²≈0,929, F≈73,125.
- [ ] SE sessions≈0,276, SE premium≈0,943.
- [ ] CI sessions≈[2,376;3,624] và Premium≈[2,867;7,133] theo OLS.
- [ ] P-values được giải thích là conditional probabilities theo null, **không** P(H0 đúng).
- [ ] Confidence intervals có assumptions và data-generation caveats.
- [ ] Mean CI và observation PI được ghi nhãn khác nhau.
- [ ] Nếu dùng HC3, ghi covariance type và reference distribution.
- [ ] Nếu có repeated units, cân nhắc cluster/panel và small-cluster caveats.
- [ ] Không dùng train R² làm forecast accuracy trên tài khoản mới.

### 18.4. Ra quyết định và quản trị dữ liệu

- [ ] Kết luận không gán causality cho sessions/Premium nếu không có causal design.
- [ ] Kiểm tra actionability của +3 điểm/buổi và +5 điểm/plan.
- [ ] Gắn business threshold, costs, capacity và rủi ro tác động không đồng đều.
- [ ] Có chiến lược external validation theo cohorts, thị trường và thời gian.
- [ ] Không xóa Cook's D cao chỉ để CI đẹp hơn.
- [ ] Không ngoại suy sessions=10 thành bằng chứng về khách tần suất cao.
- [ ] Nếu dữ liệu thật, hạn chế truy cập account-level identifiers và hành vi nhạy cảm.
- [ ] Ghi version thư viện, metric definition, cutoff, model formula, sample rules và covariance estimator.
- [ ] Xác nhận người chịu trách nhiệm model, quyết định và giám sát drift.

## 19. Gợi ý nâng cấp bài phân tích sau khi nắm OLS cơ bản

### 19.1. Nếu mục tiêu là prediction

- Dùng holdout theo thời gian hoặc cohorts phù hợp để tính MAE/RMSE.
- Kiểm tra sai số theo plan, mức sessions, tenure, device/market.
- Đánh giá prediction interval coverage trên dữ liệu mới đủ điều kiện.
- Cân nhắc regularization và flexible regression nếu target hoặc predictors phi tuyến.
- Dự báo **khi feature thật sự đã có**, không dùng biến hậu nghiệm.

### 19.2. Nếu mục tiêu là causal effect của Premium

Muốn trả lời “nâng gói Premium có làm engagement tăng không?”, cần thiết kế riêng:

1. Xác định **eligibility và intervention** (offer nâng gói, quyền truy cập tính năng hay thanh toán).
2. Định nghĩa **outcome sau intervention**, không điều chỉnh cho mediator hậu can thiệp tùy tiện.
3. Randomize offer/entitlement nếu phù hợp đạo đức và sản phẩm; hoặc dùng causal identification strategy với giả định rõ.
4. Xem **noncompliance, selection, spillover**, đơn vị ngẫu nhiên hóa và retention outcomes.
5. Báo effect, CI theo **design**, không lấy coefficient gói trong bảng quan sát làm effect causal mặc định.

### 19.3. Nếu mục tiêu là khám phá mô hình theo nhóm

Tăng cỡ mẫu **và đa dạng overlap** giữa Standard/Premium trên sessions; nếu nhóm có nhiều giá trị x không trùng nhau, so sánh tại x không có support là extrapolation. Kiểm tra tương tác, plan×tenure, metric version và sự thay đổi hệ số theo cohort; tránh coi một coefficient chung là đúng với mọi phân khúc.

## 20. Bài tập thực hành

**Bài A–F** sử dụng đúng fixture 12 tài khoản và mô hình của bài, trừ khi đề ghi rõ thay đổi giả định. **Bài G–H** có các tình huống riêng, không đưa thêm hàng vào fixture gốc. Đọc đề trước khi mở đáp án.

### Bài A — Đọc bảng statsmodels cơ bản

Cho mô hình:

\[
\widehat y=20+3\,\mathrm{sessions}
+5\,\mathrm{premium}.
\]

1. Xác định target, grain, đơn vị của y và sessions.
2. Giải thích intercept 20 trong trường hợp gói Standard.
3. Giải thích slope sessions 3 đúng về điều kiện giữ không đổi.
4. Giải thích premium coefficient 5 và nhóm tham chiếu.
5. Tính fitted score của **Standard sessions=3** và **Premium sessions=3**.
6. Tính fitted score của Premium sessions=4.
7. Vì sao không được nói Premium **gây** tăng 5 điểm?
8. Nếu tất cả Premium tự chọn gói vì họ vốn năng động, coefficient có thể bị sai lệch theo hướng nào? Có thể xác định chắc dấu sai lệch chỉ từ bảng không?

### Bài B — Tự tính residuals và tổng bình phương

Dữ liệu Standard:

| Sessions | Actual y |
| ---: | ---: |
| 0 | 21 |
| 1 | 21 |
| 2 | 27 |
| 3 | 30 |
| 4 | 30 |
| 5 | 36 |

Premium có cùng sessions và điểm **tăng thêm 5** ở từng hàng.

1. Liệt kê fitted y của sáu Standard và sáu Premium.
2. Liệt kê residuals theo quy ước **actual−fitted** của một nhóm.
3. Chứng minh tổng residuals của mỗi nhóm =0.
4. Chứng minh \(\sum x e=0\) trong mỗi nhóm.
5. Tính SSE của một nhóm và toàn bộ 12 accounts.
6. Tính residual df, model residual MSE và RSE.
7. Tính train MSE=SSE/n và train RMSE. Chúng có bằng residual MSE/RSE không?
8. Vì sao residuals trực giao với predictors không chứng minh mô hình không có confounding?

### Bài C — Confidence intervals và kiểm định

Trong fixture, \(n=12,p=3\), residual SSE=24, \(S_{xx}=35\), \(t_{0.975,9}\approx2{,}26216\).

1. Tính standard error của slope sessions.
2. Tính standard error của premium coefficient.
3. Lập CI 95% OLS thông thường cho slope sessions.
4. Lập CI 95% cho premium coefficient.
5. Tính t-statistic xấp xỉ của sessions và premium khi kiểm định null=0.
6. Giải thích tại sao CI sessions không chứa 0 nhưng điều đó chưa chứng minh tăng một sessions sẽ gây tăng engagement.
7. Câu “có 95% xác suất coefficient cố định nằm trong CI đã quan sát” có phải diễn giải frequentist chính xác không?
8. Nếu CI premium là [2,867;7,133], có thể kết luận chắc chắn cho mọi tài khoản Premium tăng ít nhất 2,867 điểm không?

### Bài D — R², adjusted R² và F

Với \(\bar y=30\), SSE=24, SST=414, hai predictors và một intercept:

1. Tính SSR.
2. Tính R².
3. Tính adjusted R².
4. Tính F-statistic chung.
5. Giải thích null của F-test.
6. Vì sao R²≈94,2% không có nghĩa mô hình dự báo đúng 94,2% khách mới?
7. Vì sao thêm nhiều predictors có thể làm R² in-sample tăng nhưng khiến model ngoài mẫu xấu?
8. Có được so AIC model 12 tài khoản với AIC model 200 tài khoản lấy từ population khác rồi tuyên bố model nào tốt hơn không?

### Bài E — Khoảng tin cậy trung bình và khoảng dự đoán

Với Premium, sessions=3, fitted score=34. Với Standard, sessions=3, fitted=29. Cho approximate SE mean tại x3 là 0,681, residual MSE=8/3 và t critical≈2,262.

1. Tính half-width của **mean CI 95%**.
2. Tính half-width của **individual prediction interval 95%**.
3. Lập approximate mean CI và PI cho Premium sessions3.
4. Vì sao PI rộng hơn mean CI?
5. Dùng phương thức nào trong statsmodels để lấy cả hai loại khoảng?
6. Nếu cần dự báo **Premium sessions=10**, kết quả tuyến tính là bao nhiêu?
7. Vì sao khoảng tính ra cho sessions=10 có thể không đáng tin dù phần mềm không báo lỗi?
8. Có nên dùng confidence interval của \(\beta_2\) làm khoảng dự đoán score cho một tài khoản Premium không?

### Bài F — Robust SE, leverage và kiểm tra ảnh hưởng

1. Phân biệt residual lớn, leverage cao và influential observation.
2. Công thức covariance OLS classical giả định gì về error variance?
3. HC3 có làm thay đổi coefficients OLS 20/3/5 không?
4. HC3 có thể làm thay đổi standard errors, p-values và CI theo hướng nào?
5. Nếu một account được đo 12 tháng liên tiếp, HC3 độc lập theo hàng đã xử lý đủ correlation chưa?
6. Dùng property/method nào để lấy **hat diagonal**, **externally studentized residual** và **Cook's D** từ statsmodels?
7. Có nên xóa quan sát có Cook's D lớn mà không kiểm tra nguồn dữ liệu không?
8. Nếu P06 bị nhập thành 90 thay vì 41, đây là cùng một fixture gốc hay phải ghi rõ là **tình huống nhiễm bẩn độc lập**?

### Bài G — Reference và tương tác (tình huống độc lập)

Cùng dữ liệu, chuyển formula từ **engagement_score ~ sessions + premium** sang công thức categorical có **Premium làm reference**.

1. Intercept mới, slope sessions và coefficient Standard relative Premium lần lượt là bao nhiêu?
2. Fitted scores và SSE có đổi không?
3. Nếu dùng feature sessions_per_five=sessions/5, coefficient của biến này là bao nhiêu điểm trên mỗi 5 buổi?
4. Với model có tương tác sessions×premium, viết công thức slope Standard và Premium.
5. Viết công thức chênh Premium−Standard tại sessions=x khi có hệ số tương tác \(\beta_3\).
6. Nếu model thật có \(\beta_3=2\), \(\beta_1=3\), \(\beta_2=5\), tính chênh Premium−Standard tại x=4 (tình huống toán học độc lập).
7. Nếu đưa intercept và cả 7 dummies cho 7 nhóm được mã hóa đầy đủ, vấn đề gì xảy ra?
8. Vì sao phải kiểm tra support overlap của sessions khi đọc chênh hai gói?

### Bài H — Phản biện báo cáo điều hành

Một báo cáo giả định viết:

> “OLS trên 12 tài khoản cho R²=94,2%, vì vậy mô hình đúng 94,2%. Hệ số Premium +5 với p nhỏ chứng minh nâng gói giúp mọi khách tăng 5 điểm và ít nhất 95% khách Premium sẽ cao hơn Standard. Tổng residual bằng 0 nghĩa là mô hình không có confounders. Khoảng 95% cho Premium coefficient là prediction interval cho bất kỳ khách Premium nào. Một quan sát có Cook's D cao nên xóa ngay để tăng R². Chúng tôi đã dùng HC3 nên không cần lo thiếu biến, gói do khách tự chọn, hoặc một account xuất hiện ở nhiều tháng. Nhóm sản phẩm có thể lập tức nâng giá gói.”

1. Chỉ ra ít nhất **mười lỗi** hoặc giả định chưa được kiểm chứng.
2. Viết lại đoạn kết luận 4–6 câu đúng với fixture và giới hạn thống kê.
3. Đề xuất **năm data-quality checks** trước khi chạy statsmodels trên dữ liệu thật.
4. Đề xuất **năm model diagnostics/checks** sau khi fit.
5. Nếu mục tiêu là causal effect của nâng gói, cần bằng chứng/thiết kế nào?
6. Nếu mục tiêu là dự báo score khách mới, cần thêm bước đánh giá nào?
7. Cách bảo vệ dữ liệu nào cần áp dụng với account-level activity và contract plan?

### Tự đối chiếu

<details>
<summary>Đáp án và hướng dẫn</summary>

**Bài A.** Grain là **một account×tháng**, y là **điểm tương tác 0–100**, sessions là **số buổi/tài khoản/tháng**. Intercept20 là fitted score Standard sessions0. Slope3 là **+3 điểm/buổi giữ plan không đổi**. Premium5 là **Premium−Standard tại cùng sessions** theo mô hình. Standard sessions3: \(20+3(3)=\boxed{29}\). Premium sessions3: \(20+9+5=\boxed{34}\). Premium sessions4: \(20+12+5=\boxed{37}\). Vì plan do khách tự chọn, khách Premium có thể khác Standard về yếu tố không quan sát hoặc engage trước khi mua; coefficient là association, chưa có causal identification. Hướng omitted-variable bias **không xác định chắc từ bảng**; nếu động lực tăng cả xác suất chọn Premium và score, có thể bias dương, nhưng không thể khẳng định luôn như vậy.

**Bài B.** Standard fitted: **[20,23,26,29,32,35]**, Premium fitted: **[25,28,31,34,37,40]**. Residual mỗi nhóm là **[1,−2,1,1,−2,1]**. Tổng \(1-2+1+1-2+1=0\); tổng có trọng số sessions \(0-2+2+3-8+5=0\). SSE nhóm \(1+4+1+1+4+1=\boxed{12}\); hai nhóm **24 điểm²**. Residual df \(12-3=\boxed9\), MSE_resid \(24/9=\boxed{8/3}\) điểm², RSE \(\sqrt{8/3}\approx\boxed{1,633}\) điểm. Train MSE \(24/12=\boxed2\) điểm²; train RMSE \(\sqrt2\approx\boxed{1,414}\) điểm. Chúng khác residual MSE/RSE vì denominator **n vs n−p**. OLS residual orthogonality phát sinh từ bài toán tối ưu, không kiểm tra được điều kiện \(E[\varepsilon\mid X]=0\) với các biến chưa đo.

**Bài C.** \(\mathrm{SE}(\widehat\beta_1)=\sqrt{(8/3)/35}=\sqrt{8/105}\approx\boxed{0,2760}\) điểm/buổi. \(\mathrm{SE}(\widehat\beta_2)=\sqrt{(8/3)(1/6+1/6)}=\sqrt{8/9}\approx\boxed{0,9428}\) điểm. CI slope \(3\pm2,26216(0,2760)\approx\boxed{[2,376;3,624]}\). CI premium \(5\pm2,26216(0,9428)\approx\boxed{[2,867;7,133]}\). t-sessions ≈**10,87**, t-premium≈**5,30**. CI không chứa 0 cho thấy null tuyến tính không phù hợp dưới assumptions, **không xác nhận nhân quả**. CI frequentist là **thủ tục có repeated-sampling coverage**, không là posterior probability của tham số cố định nằm trong interval đã biết. CI coefficient cũng không nói mọi Premium có chênh ít nhất 2,867 điểm so từng Standard: individual y có residual và sai khác ngoài mô hình.

**Bài D.** SSR \(414-24=\boxed{390}\). \(R^2=1-24/414\approx\boxed{0,94203}\). Adjusted \(1-(24/414)(11/9)\approx\boxed{0,92915}\). \(F=(390/2)/(24/9)=\boxed{73,125}\). Null F là **sessions và premium slopes cùng bằng 0**, conditional on model. R² là phân rã variability **in-sample**, không phải dự báo đúng bao nhiêu phần trăm khách; thêm biến có thể hạ SSE train nhưng overfit, làm error test tăng. Không so AIC tùy tiện trên **different samples/likelihood bases/targets** và gọi đó là model tốt hơn.

**Bài E.** Mean CI half-width \(2,262\times0,681\approx\boxed{1,54}\); mean CI Premium x3 ≈**[32,46;35,54]**. PI half-width \(2,262\sqrt{8/3+0,681^2}\approx\boxed{4,00}\), PI ≈**[30,00;38,00]**. PI lớn hơn vì phải tính uncertainty của **new individual residual**. Dùng **fit.get_prediction(new_data).summary_frame(alpha=0.05)** để lấy mean, mean_ci và obs_ci. Premium sessions10 fitted \(20+3(10)+5=\boxed{55}\), nhưng sessions10 **ngoài vùng training 0–5**; model form có thể sai dù phần mềm vẫn trả interval. Coefficient CI premium [2,867;7,133] là khoảng cho **chênh nhóm \(\beta_2\)**, không phải score của một cá nhân.

**Bài F.** Outlier: residual y khác fitted lớn; high leverage: x-vector xa vùng trung tâm; influential: đổi hoặc bỏ hàng khiến coefficients/fitted thay mạnh. Classical covariance \(s^2(X^\top X)^{-1}\) dùng homoskedasticity và các assumptions khác cho inference. HC3 **không đổi coefficients OLS**, chỉ thay covariance nên SE/CI/p **có thể rộng/hẹp hơn tùy dữ liệu**. HC3 hàng độc lập không sửa within-account serial correlation; cần cluster/panel/HAC phù hợp thiết kế. API: **fit.get_influence().hat_matrix_diag**, **.resid_studentized_external**, **.cooks_distance[0]**. Cook's D cao là tín hiệu điều tra chứ không là lý do xóa ngay. P06=90 thay cho41 phải là **scenario nhiễm bẩn riêng**, không âm thầm sửa bộ 12 accounts gốc hoặc cộng số liệu hai phiên bản.

**Bài G.** Khi Premium làm reference, intercept **25**, slope sessions **3**, coefficient **Standard relative Premium=−5**. Fitted scores và SSE **không đổi** vì chỉ đổi cách mã hóa nhóm. sessions_per_five=sessions/5 có coefficient **15 điểm/mỗi 5 buổi**. Với interaction, slope Standard=\(\beta_1\), slope Premium=\(\beta_1+\beta_3\); chênh Premium−Standard tại x là \(\beta_2+\beta_3x\). Nếu \(\beta_2=5,\beta_3=2,x=4\), chênh=\(5+2(4)=\boxed{13}\) điểm (tình huống độc lập, **không phải** fit fixture). Intercept + đủ mọi group dummies gây **perfect multicollinearity**. Nếu sessions không overlap giữa hai gói, so ở cùng x có thể là **ngoại suy** và coefficients dễ thiếu ổn định.

**Bài H.** Lỗi gồm: (1) R² không phải accuracy; (2) hệ số gói không tự là causal effect; (3) không có chứng cứ “mọi khách tăng 5”; (4) CI group coefficient không là prediction interval cá nhân; (5) p nhỏ không đo P(H0 đúng); (6) residual sum0 chỉ là OLS algebra, không loại confounder; (7) xóa Cook's D cao không xác minh làm selection bias; (8) HC3 không sửa endogeneity; (9) HC3 không sửa within-account dependence; (10) sample n12 nhỏ được tạo có chủ đích; (11) thiếu check metric definitions/cohort/grain; (12) chưa có profitability/price elasticity; (13) chưa có causal test; (14) chưa đánh giá out-of-sample. Kết luận hợp lệ: “Trong fixture12 accounts, OLS fit y≈20+3sessions+5Premium. Sessions có association +3 điểm/buổi, Premium khác Standard khoảng +5 điểm cùng sessions; theo OLS SE truyền thống CI 95% tương ứng [2,38;3,62] và [2,87;7,13]. R²≈0,942 và RSE≈1,63 chỉ mô tả khớp in-sample. Vì dữ liệu được dựng tay và không có randomization, không kết luận nhân quả hoặc dự đoán accuracy thực; cần dữ liệu thật và diagnostics/validation trước quyết định.” QA: unique account×month, full metric lineage, missingness, timing of sessions/plan/score, group overlap, invalid scores. Diagnostics: residual-vs-fitted, Q–Q, heteroskedasticity/HC3, leverage/Cook's D, dependence/cluster, model form/out-of-sample. Causal effect cần intervention và randomization/causal assumptions thích hợp; prediction cần holdout theo cohort/time và MAE/RMSE/interval coverage. Với dữ liệu thật, áp **data minimization, pseudonymous account IDs, permissioned access, audit và aggregate reporting**.

</details>

## 21. Ghi nhớ

- **Hệ số statsmodels phải đọc kèm câu hỏi, đơn vị, điều kiện giữ biến khác không đổi và nhóm tham chiếu.**
- Dữ liệu giả định 12 accounts cho hồi quy: **engagement_score = 20 + 3 × sessions + 5 × premium**.
- **Intercept 20** là fitted Standard khi sessions=0; **sessions +3** là chênh điểm/buổi; **Premium +5** là chênh Premium−Standard ở cùng sessions.
- **OLS SE thường** trong fixture: sessions≈0,276, Premium≈0,943. CI95% ≈**[2,376;3,624]** và **[2,867;7,133]**.
- **SSE=24**, residual df9, residual MSE=8/3, RSE≈1,633; train RMSE≈1,414 vì dùng **mẫu số khác**.
- **R²≈0,942** mô tả độ khớp trong mẫu, **không phải forecast accuracy hoặc phần trăm tác động nhân quả**.
- **Residual = actual−fitted**; residual sum0 và Xᵀe≈0 là thuộc tính OLS với intercept, không phải bằng chứng dữ liệu không có confounding.
- **Outlier, leverage, Cook's D** trả lời các câu hỏi khác nhau; nên kiểm tra nguồn/sensitivity trước khi loại bất kỳ hàng nào.
- **HC3 thay SE/covariance, không đổi OLS coefficients**; nó không chữa endogeneity, selection bias, nonlinearity hoặc correlation do nhiều hàng cùng account.
- **Coefficient CI**, **mean CI** và **individual prediction interval** không thể dùng thay nhau; individual PI thường rộng hơn mean CI.
- Đổi **Standard/Premium reference** đổi cách diễn giải coefficient nhưng có thể giữ nguyên fitted y; đơn vị sessions đổi từ buổi sang 5 buổi làm coefficient đổi tỷ lệ tương ứng.
- Khi dùng hồi quy cho doanh nghiệp thật, luôn báo **cỡ mẫu, assumptions, uncertainty, model diagnostics, practical effect và giới hạn causal/prediction**.

Trước khi tin một bảng summary của statsmodels, hãy hỏi: **“Hệ số có đơn vị và nhóm tham chiếu gì, khoảng được báo dành cho tham số hay quan sát mới, phần dư có tín hiệu mô hình sai không, và dữ liệu có đủ thiết kế để suy luận mà tôi đang định đưa ra không?”**








