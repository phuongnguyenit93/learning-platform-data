# Logistic regression cho xác suất sự kiện nhị phân

> **Chương:** Hồi quy cho phân tích  
> **Học phần:** DATA_ANALYTICS — chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu. Dùng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo, từ đó đưa ra khuyến nghị có căn cứ.  
> **Mục tiêu:** mô hình hóa xác suất một sự kiện nhị phân bằng logistic regression; hiểu log-odds, odds ratio và tác động lên xác suất; ước lượng trên dữ liệu nhóm và dữ liệu cá thể; đánh giá chất lượng xác suất dự báo, hiệu chỉnh ngưỡng ra quyết định; phát hiện nhầm lẫn giữa dự báo, tương quan và nhân quả.

## 1. Câu hỏi kinh doanh: xác suất khách hàng chuyển đổi là bao nhiêu?

Một nhóm tăng trưởng muốn dự đoán **khả năng một người mua hàng trong vòng bảy ngày** sau khi được hiển thị một trang sản phẩm. Họ quan sát hai thuộc tính:

- `returning`: người đó **đã từng mua trước thời điểm quan sát** (`1`) hay chưa (`0`).
- `offer_shown`: người đó có được hiển thị một ưu đãi (`1`) hay không (`0`).

Biến kết quả là `converted`:

```text
converted = 1 nếu người có ít nhất một giao dịch hoàn tất
              trong vòng 7 ngày sau thời điểm quan sát;
converted = 0 nếu không.
```

Câu hỏi dự báo là: **“Với hai thuộc tính đã biết, xác suất người này chuyển đổi là bao nhiêu?”** Một câu hỏi khác — **“Nếu chủ động hiển thị ưu đãi thì người ấy có chuyển đổi nhiều hơn không?”** — là câu hỏi **nhân quả**. Logistic regression trên dữ liệu quan sát chỉ trả lời câu hỏi đầu nếu không có thiết kế, giả định và phân tích nhân quả bổ sung.

**Vì sao không dùng hồi quy tuyến tính thông thường trên biến 0/1?** Một đường thẳng `\hat p=\beta_0+\beta_1 x` có thể cho `\hat p<0` hoặc `\hat p>1`, trong khi xác suất phải nằm trong **[0,1]**. Logistic regression dùng một phép biến đổi để mọi dự đoán luôn nằm trong khoảng hợp lệ.

## 2. Từ xác suất đến log-odds và hàm sigmoid

### 2.1. Xác suất, odds và logit là ba đại lượng khác nhau

Với `0<p<1`:

\[
\operatorname{odds}(p)=\frac{p}{1-p},
\qquad
\operatorname{logit}(p)=\log\!\left(\frac{p}{1-p}\right).
\]

Ví dụ nếu xác suất mua là **20%**:

```text
p = 0,20.
Odds = 0,20/(1−0,20) = 0,25 = 1:4.
Log-odds = ln(0,25) ≈ −1,3863.
```

| Xác suất `p` | Odds `p/(1−p)` | Log-odds `ln(odds)` |
|--:|--:|--:|
| **10%** | ≈ **0,1111** | ≈ **−2,1972** |
| **20%** | **0,25** | ≈ **−1,3863** |
| **50%** | **1,00** | **0** |
| **80%** | **4,00** | ≈ **+1,3863** |

**Odds không phải xác suất.** Odds bằng 2 nghĩa là sự kiện có khả năng xảy ra gấp đôi khả năng không xảy ra, tương ứng xác suất `2/(1+2)=66,67%`, **không phải xác suất 200%**.

### 2.2. Công thức logistic regression

Mô hình nhị phân cho một người có vector đặc trưng `x=(x_1,\ldots,x_k)`:

\[
Y_i\mid x_i\sim\operatorname{Bernoulli}(p_i),\qquad
\log\frac{p_i}{1-p_i}
=\beta_0+\sum_{j=1}^{k}\beta_j x_{ij}.
\]

Gọi `\eta_i=\beta_0+\sum_j\beta_jx_{ij}` là **linear predictor**. Từ logit suy ra xác suất:

\[
p_i=\sigma(\eta_i)
=\frac{1}{1+\exp(-\eta_i)}.
\]

Hàm `\sigma` được gọi là **sigmoid/logistic**. Nó ánh xạ mọi `\eta` thực vào khoảng **(0,1)**.

```text
eta = −2  → p ≈ 11,92%.
eta =  0  → p = 50%.
eta = +2  → p ≈ 88,08%.
```

**Trọng tâm:** logistic regression **tuyến tính theo log-odds**, **không tuyến tính theo xác suất**. Cùng một thay đổi `\beta_j` có thể tạo mức tăng xác suất khác nhau ở các nhóm có xác suất nền khác nhau.

## 3. Dữ liệu minh họa: hai biến giải thích, bốn nhóm khách hàng

**Dữ liệu dưới đây hoàn toàn giả định để học tập**, không phải dữ liệu từ một doanh nghiệp thực. Giả sử một tập khách hàng đủ điều kiện được ghi nhận trong **tháng 11/2026**, mọi người có đủ bảy ngày theo dõi tính từ thời điểm vào tập. Mỗi người xuất hiện **một lần duy nhất**, thuộc đúng một tổ hợp `returning × offer_shown`.

| `returning` | `offer_shown` | Số người `n` | Người chuyển đổi `x` | Không chuyển đổi | Tỷ lệ `x/n` |
|:--|:--|--:|--:|--:|--:|
| **0 — mới** | **0 — không ưu đãi** | **100** | **20** | **80** | **20,00%** |
| **0 — mới** | **1 — có ưu đãi** | **120** | **40** | **80** | **33,33%** |
| **1 — quay lại** | **0 — không ưu đãi** | **70** | **30** | **40** | **42,86%** |
| **1 — quay lại** | **1 — có ưu đãi** | **50** | **30** | **20** | **60,00%** |
| **Tổng** | — | **340** | **120** | **220** | **35,29%** |

Đối soát:

```text
Tổng người = 100 + 120 + 70 + 50 = 340.
Tổng chuyển đổi = 20 + 40 + 30 + 30 = 120.
Tổng không chuyển đổi = 80 + 80 + 40 + 20 = 220.
120/340 ≈ 35,29%.
```

**Grain dữ liệu:** bảng hiển thị là **bảng tổng hợp nhóm**; `n` và `x` là số lượng, **không** được đưa bốn dòng này vào mô hình Bernoulli không trọng số rồi coi đó là bốn người. Với dữ liệu thật, có thể dùng **một dòng trên người** hoặc dùng mô hình **binomial với số lần thử `n` của từng nhóm**.

### 3.1. Xem tỷ lệ quan sát trước khi mô hình hóa

Ở nhóm khách **mới**, ưu đãi đi cùng tỷ lệ chuyển đổi từ **20%** lên **33,33%**: chênh **+13,33 điểm phần trăm**.

Ở nhóm khách **quay lại**, ưu đãi đi cùng tỷ lệ từ **42,86%** lên **60,00%**: chênh **+17,14 điểm phần trăm**.

Nếu gộp theo tình trạng ưu đãi:

```text
Không có ưu đãi:
  20 + 30 = 50 chuyển đổi trên 100 + 70 = 170 người;
  tỷ lệ = 50/170 ≈ 29,41%.

Có ưu đãi:
  40 + 30 = 70 chuyển đổi trên 120 + 50 = 170 người;
  tỷ lệ = 70/170 ≈ 41,18%.

Chênh gộp ≈ +11,76 điểm phần trăm.
```

Chênh gộp **11,76 pp** khác chênh **13,33 pp** và **17,14 pp** trong từng nhóm. Muốn diễn giải điều này, phải giữ nguyên mẫu số và cơ cấu người mới/quay lại. Sự khác biệt tỷ lệ gộp và tỷ lệ theo nhóm không tự chứng minh ưu đãi **gây ra** chuyển đổi; phân bổ ưu đãi có thể có chọn lọc.

## 4. Xây dựng một mô hình logit kiểm tra được bằng số học

Giả sử mô hình chỉ chứa hai đặc trưng nhị phân, chưa có tương tác:

\[
\operatorname{logit}(p)
=\beta_0
+\beta_1\,\text{returning}
+\beta_2\,\text{offer\_shown}.
\]

Bộ số liệu học tập được thiết kế để tỷ lệ của **bốn nhóm** khớp chính xác mô hình logit cộng tính, với hệ số:

\[
\beta_0=\log(1/4)\approx-1,3863,\quad
\beta_1=\log(3)\approx1,0986,\quad
\beta_2=\log(2)\approx0,6931.
\]

Đây là **hệ số đúng theo cấu trúc giả định của bài**, kiểm chứng được bằng odds ở bốn ô; không phải tuyên bố đã huấn luyện một mô hình sản xuất.

### 4.1. Nhóm cơ sở: khách mới, không ưu đãi

Khi `returning=0` và `offer_shown=0`:

```text
eta = beta_0 = ln(1/4) ≈ −1,3863.
Odds = exp(eta) = 1/4 = 0,25.
p = 0,25/(1+0,25) = 0,20 = 20%.
```

Mô hình tái hiện **20/100** của nhóm cơ sở.

### 4.2. Chỉ đổi trạng thái ưu đãi

Với khách mới có ưu đãi:

```text
eta = ln(1/4) + ln(2) = ln(1/2) ≈ −0,6931.
Odds = 0,50.
p = 0,50/(1+0,50) = 1/3 ≈ 33,33%.
```

Giữ nguyên `returning`, khi `offer_shown` tăng từ 0 lên 1, **odds được nhân với `exp(beta_2)=2`**. Điều này **không** có nghĩa xác suất được nhân 2: từ **20%** sang **33,33%**, tức tăng khoảng **13,33 pp**, không phải từ 20% lên 40%.

### 4.3. Chỉ đổi trạng thái khách quay lại

Với khách quay lại không ưu đãi:

```text
eta = ln(1/4) + ln(3) = ln(3/4) ≈ −0,2877.
Odds = 3/4 = 0,75.
p = 0,75/(1+0,75) = 3/7 ≈ 42,86%.
```

Khi giữ nguyên trạng thái ưu đãi, odds của khách quay lại bằng **3 lần** odds của khách mới trong mô hình này, vì `exp(beta_1)=3`.

### 4.4. Khách quay lại và có ưu đãi

```text
eta = ln(1/4) + ln(3) + ln(2)
    = ln(3/2) ≈ +0,4055.
Odds = 1,50.
p = 1,50/(1+1,50) = 0,60 = 60%.
```

| returning | offer_shown | `eta` từ mô hình | Xác suất dự báo | Tỷ lệ nhóm quan sát |
|--:|--:|--:|--:|--:|
| 0 | 0 | ≈ **−1,3863** | **20,00%** | 20/100 = 20,00% |
| 0 | 1 | ≈ **−0,6931** | **33,33%** | 40/120 = 33,33% |
| 1 | 0 | ≈ **−0,2877** | **42,86%** | 30/70 = 42,86% |
| 1 | 1 | ≈ **+0,4055** | **60,00%** | 30/50 = 60,00% |

**Không diễn giải độ khớp hoàn hảo này như bằng chứng logistic regression luôn khớp dữ liệu thực.** Dữ liệu được dựng có chủ ý để thỏa công thức. Trong thực tế, một mô hình cộng tính trên log-odds có thể bỏ lỡ tương tác, biến bị thiếu hoặc quan hệ phi tuyến.

## 5. Diễn giải hệ số và odds ratio sao cho đúng

### 5.1. Hệ số không phải thay đổi điểm phần trăm

Trong mô hình:

\[
\operatorname{OR}_{\text{offer}}
=\exp(\beta_2)=2.
\]

**Diễn giải:** khi giữ nguyên `returning`, nhóm có `offer_shown=1` có **odds chuyển đổi gấp 2** nhóm `offer_shown=0` theo mô hình. Không được nói “ưu đãi làm xác suất tăng 200%” hoặc “tăng 2 điểm phần trăm”.

**Hai mức tăng xác suất tương ứng cùng OR = 2**:

| Nhóm khách | Không ưu đãi | Có ưu đãi | Chênh xác suất |
|:--|--:|--:|--:|
| Mới | 20,00% | 33,33% | **+13,33 pp** |
| Quay lại | 42,86% | 60,00% | **+17,14 pp** |

**Nguyên nhân:** sigmoid không tuyến tính trên thang xác suất, nên thay đổi log-odds cố định không tạo chênh xác suất cố định.

### 5.2. Odds ratio khác risk ratio

Với khách mới:

```text
Risk ratio (RR) = 33,33%/20% ≈ 1,6667.
Odds ratio (OR) = (40/80)/(20/80) = 0,50/0,25 = 2.
Risk difference (RD) = 33,33%−20% ≈ 13,33 pp.
```

Với khách quay lại:

```text
Risk ratio (RR) = 60%/(30/70) = 1,40.
Odds ratio (OR) = (30/20)/(30/40) = 1,50/0,75 = 2.
Risk difference (RD) = 60%−42,86% ≈ 17,14 pp.
```

**OR = 2 ở cả hai nhóm** trong ví dụ, nhưng RR lần lượt khoảng **1,67** và **1,40**. Khi sự kiện tương đối phổ biến, OR có thể khác đáng kể RR. Nếu người đọc quan tâm “tăng thêm bao nhiêu khách trong 1.000 người”, **mức chênh xác suất dự báo** hoặc một ước lượng rủi ro tuyệt đối sẽ trực quan hơn.

### 5.3. OR có điều kiện không nhất thiết bằng OR gộp

Khi gộp hai nhóm khách:

```text
Odds chuyển đổi của nhóm có ưu đãi = 70/100 = 0,70.
Odds nhóm không ưu đãi = 50/120 ≈ 0,4167.
OR gộp ≈ 0,70/0,4167 = 1,68.
```

Trong khi đó, OR của `offer_shown` sau khi giữ cố định `returning` trong mô hình là **2,00**. Đây là hai đại lượng **khác cách điều kiện hóa**.

Một phần khác biệt có thể liên quan thành phần người mới/quay lại; ngoài ra, **odds ratio có tính không gộp được (*non-collapsibility*)**: ngay cả khi không có nhiễu theo nghĩa nhân quả, OR gộp có thể khác OR có điều kiện nếu nguy cơ nền khác nhau. Không được giải thích **toàn bộ** độ lệch 2,00 so 1,68 là “mức thiên lệch được sửa” hoặc “phần tác động nhân quả”.

## 6. Ước lượng hệ số bằng maximum likelihood

Trong dữ liệu từng người độc lập, likelihood Bernoulli:

\[
L(\beta)
=\prod_{i=1}^{n}
p_i^{y_i}(1-p_i)^{1-y_i},
\]

với `p_i=\sigma(x_i^\top\beta)` và `y_i\in\{0,1\}`.

Để tính ổn định số học, thuật toán thường tối ưu **log-likelihood**:

\[
\ell(\beta)
=\sum_{i=1}^{n}
\left[y_i\log p_i+(1-y_i)\log(1-p_i)\right].
\]

Với dữ liệu đã **tổng hợp thành nhóm** có `x_g` chuyển đổi trên `n_g` người, bỏ các hệ số tổ hợp không phụ thuộc `\beta`:

\[
\ell(\beta)
=\sum_{g}
\left[
x_g\log p_g+(n_g-x_g)\log(1-p_g)
\right]+\text{hằng số}.
\]

Mô hình Beta–Binomial và logistic regression đều có thể xử lý biến nhị phân, nhưng **không phải cùng bài toán hoặc cùng giả định**: logistic regression liên kết xác suất với **nhiều đặc trưng**, còn mô hình Beta–Binomial liên hợp đơn giản thường áp dụng cho xác suất của một nhóm/arm. Một mô hình logistic Bayesian cũng có thể đặt prior lên `\beta` và dùng posterior, nhưng bài này giới thiệu ước lượng MLE để tập trung vào cách diễn giải xác suất.

**Lưu ý về định danh:** nếu dữ liệu chỉ có bốn nhóm và ba hệ số (intercept + returning + offer), ví dụ học tập được xây có đúng quan hệ cộng tính trên log-odds, dẫn tới dự báo trùng tỷ lệ quan sát. Với dữ liệu thật, cần nhiều quan sát độc lập, đủ chuyển đổi và không chuyển đổi ở các tổ hợp để ước lượng ổn định và đánh giá khả năng khái quát.

## 7. Python/pandas + statsmodels: mô hình với nhóm tổng hợp

Đoạn mã sau là một ví dụ **tự chứa**, tạo chính xác bảng đã cho trong bộ nhớ. Nó dùng `statsmodels` để khớp **Binomial GLM với liên kết logit**. Tham số `var_weights=n` thể hiện số lần thử cho mỗi tỷ lệ nhóm, tránh coi bốn dòng là bốn khách hàng với trọng số như nhau.

**Đây là mã thực hành, chưa được thực thi khi soạn nội dung.** Các `assert` là điều kiện người học cần tự chạy để đối chiếu.

```python
import numpy as np
import pandas as pd
import statsmodels.api as sm

groups = pd.DataFrame(
    [
        # returning, offer_shown, n, conversions
        (0, 0, 100, 20),
        (0, 1, 120, 40),
        (1, 0, 70, 30),
        (1, 1, 50, 30),
    ],
    columns=["returning", "offer_shown", "n", "conversions"],
)

# 1. Grain: mỗi tổ hợp đặc trưng có đúng một dòng tổng hợp.
assert not groups.duplicated(["returning", "offer_shown"]).any()
assert groups["n"].gt(0).all()
assert groups["conversions"].ge(0).all()
assert groups["conversions"].le(groups["n"]).all()
assert int(groups["n"].sum()) == 340
assert int(groups["conversions"].sum()) == 120

groups["non_conversions"] = groups["n"] - groups["conversions"]
groups["observed_rate"] = groups["conversions"] / groups["n"]

# 2. Binomial GLM: y là tỷ lệ nhóm, var_weights là số lần thử.
X = sm.add_constant(
    groups[["returning", "offer_shown"]], has_constant="add"
)
model = sm.GLM(
    groups["observed_rate"], X,
    family=sm.families.Binomial(link=sm.families.links.Logit()),
    var_weights=groups["n"],
)
fit = model.fit()

# 3. Hệ số và odds ratio của bộ dữ liệu được dựng theo logit cộng tính.
expected = np.array([np.log(1/4), np.log(3), np.log(2)])
assert np.allclose(fit.params.to_numpy(), expected, atol=1e-5)
odds_ratios = np.exp(fit.params)
assert np.isclose(odds_ratios["returning"], 3.0, atol=1e-5)
assert np.isclose(odds_ratios["offer_shown"], 2.0, atol=1e-5)

# 4. Dự báo xác suất từng nhóm và đối chiếu tỷ lệ quan sát.
groups["predicted_probability"] = fit.predict(X)
assert np.all(groups["predicted_probability"].between(0, 1))
assert np.allclose(
    groups["predicted_probability"],
    groups["observed_rate"],
    atol=1e-6,
)

print("Coefficients trên thang log-odds:\n", fit.params)
print("Odds ratios:\n", odds_ratios)
print(groups[[
    "returning", "offer_shown", "n",
    "conversions", "observed_rate", "predicted_probability"
]])

# 5. Predict cho hai bối cảnh khác nhau nhưng cùng trạng thái ưu đãi.
scenarios = pd.DataFrame(
    {"const": [1.0, 1.0],
     "returning": [0, 1],
     "offer_shown": [1, 1]}
)
new_probs = fit.predict(scenarios[X.columns])
assert np.allclose(new_probs, [1/3, 3/5], atol=1e-6)
print("Khách mới có ưu đãi, khách cũ có ưu đãi:", new_probs)
```

**Cách đọc đầu ra:**

- `fit.params["const"]` là **log-odds dự báo** của nhóm `returning=0` và `offer_shown=0`, không phải xác suất trực tiếp.
- `np.exp(fit.params["offer_shown"])` là **OR có điều kiện** khi giữ `returning` cố định.
- `fit.predict(...)` trả **xác suất** từ 0 đến 1; phải truyền đúng tên cột, cách mã hóa và intercept như lúc fit.
- Bảng chỉ có **bốn tổ hợp đã quan sát**, không thể dùng để xác minh các giả định về mọi mức tuổi, mức mua hàng hay cấu trúc phức tạp chưa được đo.
- Không dùng p-value và khoảng Wald từ một bảng đồ chơi được thiết kế đúng công thức làm bằng chứng quyết định kinh doanh; mẫu có cụm, lựa chọn biến hậu nghiệm, quan hệ phi tuyến hoặc ít sự kiện cần cách suy luận phù hợp hơn.

### 7.1. Vì sao phải kiểm tra sự kiện và số không sự kiện?

Trong ví dụ, cả bốn nhóm đều có **ít nhất một chuyển đổi và một không chuyển đổi**, nên không xuất hiện phân tách hoàn hảo ở bốn tổ hợp. Trong dữ liệu thật, nếu một biến dự đoán hoàn hảo `Y`, hệ số maximum likelihood có thể **rất lớn hoặc không hữu hạn** (*complete separation*). Khi gặp cảnh báo hội tụ/hệ số cực trị, không nên chấp nhận mô hình chỉ vì `accuracy` trên dữ liệu huấn luyện cao.

Các lựa chọn có căn cứ có thể gồm thêm dữ liệu, giảm số biến quá hiếm, dùng regularization (L1/L2), phương pháp bias-reduced/Firth hoặc mô hình Bayes với prior hợp lý. Chọn cách nào phải phù hợp mục tiêu dự báo hay suy luận.

## 8. R: cùng dữ liệu bằng glm(..., family=binomial)

Trong `base R`, có thể cung cấp **hai cột số thành công và thất bại** cho biến kết quả nhị thức. Điều này giữ mẫu số ở từng nhóm:

```r
groups <- data.frame(
  returning = c(0, 0, 1, 1),
  offer_shown = c(0, 1, 0, 1),
  conversions = c(20, 40, 30, 30),
  non_conversions = c(80, 80, 40, 20)
)
groups$n <- groups$conversions + groups$non_conversions

stopifnot(
  nrow(groups) == 4L,
  sum(groups$n) == 340,
  sum(groups$conversions) == 120
)

fit <- glm(
  cbind(conversions, non_conversions) ~ returning + offer_shown,
  data = groups, family = binomial(link = "logit")
)

coefs <- coef(fit)
expected <- c(log(1/4), log(3), log(2))
stopifnot(max(abs(unname(coefs) - expected)) < 1e-5)

probabilities <- predict(fit, newdata = groups, type = "response")
observed <- groups$conversions / groups$n
stopifnot(
  all(probabilities > 0 & probabilities < 1),
  max(abs(probabilities - observed)) < 1e-6,
  abs(exp(coefs["returning"]) - 3) < 1e-5,
  abs(exp(coefs["offer_shown"]) - 2) < 1e-5
)

print(coefs)
print(exp(coefs))            # Odds ratios, không phải xác suất
print(probabilities)         # Xác suất theo từng tổ hợp
print(summary(fit))
```

Python/R dùng cùng giả định và cùng bốn nhóm sẽ cho các hệ số xấp xỉ nhau nếu khai báo đúng công thức. Việc hai phần mềm đồng ý **không thay thế kiểm tra dữ liệu nguồn, thiếu sót biến giải thích, thiết kế lấy mẫu hay đánh giá dự báo ngoài mẫu**.

## 9. Từ xác suất sang phân loại: ngưỡng không phải mặc định kinh doanh

Logistic regression **dự báo xác suất**, nhưng nhiều hệ thống còn cần quyết định **có can thiệp hay không**. Ví dụ: có gửi ưu đãi giữ chân cho khách dự báo khó chuyển đổi hay không, hoặc có đưa trường hợp vào danh sách chăm sóc chủ động không.

Ngưỡng phân loại `\tau`:

\[
\widehat y=
\begin{cases}
1,&\widehat p\ge\tau,\\
0,&\widehat p<\tau.
\end{cases}
\]

`\tau=0,5` thường là một mốc minh họa, **không phải lúc nào cũng tối ưu**. Ngưỡng phù hợp phụ thuộc chi phí dương tính giả, âm tính giả, nguồn lực và xác suất dự báo có được hiệu chuẩn hay không.

### 9.1. Ví dụ với ngưỡng 50% trên chính bảng giả định

Các xác suất dự báo là 20%, 33,33%, 42,86% và 60%. Ở ngưỡng `0,5`, **chỉ nhóm khách quay lại có ưu đãi** (50 người) được phân loại dự báo chuyển đổi.

| Kết quả thực tế × dự báo | Số người |
|:--|--:|
| **TP** — dự báo chuyển đổi và thực sự chuyển đổi | **30** |
| **FP** — dự báo chuyển đổi nhưng không chuyển đổi | **20** |
| **FN** — dự báo không chuyển đổi nhưng có chuyển đổi | **90** |
| **TN** — dự báo không chuyển đổi và không chuyển đổi | **200** |
| **Tổng** | **340** |

Các chỉ số tương ứng:

```text
Accuracy = (TP+TN)/340 = (30+200)/340 ≈ 67,65%.
Precision = TP/(TP+FP) = 30/50 = 60,00%.
Recall = TP/(TP+FN) = 30/120 = 25,00%.
Specificity = TN/(TN+FP) = 200/220 ≈ 90,91%.
```

Mặc dù accuracy khoảng 67,65%, mô hình ở ngưỡng 50% chỉ phát hiện **25% người chuyển đổi thật**. Luôn dự báo “không chuyển đổi” cũng đạt `220/340≈64,71%` accuracy trên tập này, nên accuracy một mình không thể hiện chất lượng.

**Cực kỳ quan trọng:** đây là số liệu **đánh giá trên đúng bộ dữ liệu được dùng dựng mô hình**, không phải kết quả kiểm tra độc lập. Tuyệt đối không đưa các chỉ số này vào báo cáo như độ chính xác vận hành thực tế. Muốn đánh giá khả năng dự báo cần **holdout theo người/thời gian hoặc kiểm định ngoài mẫu**.

## 10. Đánh giá chất lượng xác suất, không chỉ accuracy

### 10.1. Log loss: phạt mạnh dự đoán sai mà quá tự tin

Với `y_i\in\{0,1\}` và dự đoán xác suất `\hat p_i`:

\[
\operatorname{LogLoss}
=-\frac{1}{n}\sum_{i=1}^{n}
\left[
y_i\log\hat p_i+
(1-y_i)\log(1-\hat p_i)
\right].
\]

Log loss giảm khi dự báo xác suất đặt nhiều khối lượng vào kết quả thực tế. Nó phạt nặng những trường hợp nói **99,9% chuyển đổi** nhưng thực tế không chuyển đổi.

### 10.2. Brier score: trung bình bình phương sai số xác suất

\[
\operatorname{Brier}
=\frac{1}{n}\sum_{i=1}^{n}(\hat p_i-y_i)^2.
\]

Brier score có giá trị **0** khi mọi dự báo nhị phân đều hoàn hảo; càng nhỏ càng tốt. Nên so với **baseline xác suất đơn giản**, ví dụ tỷ lệ chuyển đổi của tập huấn luyện, chứ không chỉ nhìn số tuyệt đối.

### 10.3. ROC-AUC và PR-AUC

- **ROC-AUC** đo khả năng sắp hạng một người chuyển đổi thật cao hơn một người không chuyển đổi, qua nhiều ngưỡng; không kiểm tra trực tiếp **xác suất có đúng 20%, 40%... hay không**.
- **PR-AUC/average precision** thường hữu ích khi sự kiện **hiếm** và mục tiêu là tìm ra số ít trường hợp dương tính; vẫn cần so với tỷ lệ dương tính nền và định nghĩa dữ liệu.
- Một mô hình có **AUC cao nhưng xác suất dự báo sai mức** vẫn có thể đưa ra quyết định tài chính kém nếu dùng `\hat p` để tính lợi nhuận kỳ vọng.

### 10.4. Calibration: dự đoán 30% có xảy ra khoảng 30% không?

Nếu gom những người có `\hat p\approx0,30`, tỷ lệ chuyển đổi quan sát của nhóm đó trên dữ liệu kiểm tra đủ lớn nên xấp xỉ 30% nếu mô hình được hiệu chuẩn tốt. Có thể vẽ **reliability diagram** theo nhiều bin xác suất, nhưng phải xem **số người mỗi bin**.

Các nhóm rất nhỏ có tỷ lệ quan sát dao động mạnh. Cũng không nên kết luận hiệu chuẩn tốt chỉ vì các ô được dựng có tỷ lệ đúng dự báo **ngay trên tập huấn luyện**: đó không phải bằng chứng ngoài mẫu.

## 11. Python/scikit-learn: đánh giá dữ liệu cá thể ngoài mẫu

Để minh họa cách đánh giá, đoạn dưới **mở rộng các số đếm tổng hợp của ví dụ thành dòng nhị phân giả định**. Đây là cách tạo bộ thực hành từ số đếm đã biết, **không khôi phục dữ liệu người dùng thật** hay lịch sử thời gian/cụm.

Ta dùng `train_test_split` rồi chỉ huấn luyện trên tập train. Model có regularization L2 mặc định; vì vậy **không cần trùng chính xác** các hệ số MLE không regularization ở mục 4.

```python
import numpy as np
import pandas as pd
from sklearn.model_selection import train_test_split
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    log_loss, brier_score_loss, roc_auc_score,
    average_precision_score, confusion_matrix,
)

aggregated = pd.DataFrame(
    [
        (0, 0, 100, 20),
        (0, 1, 120, 40),
        (1, 0, 70, 30),
        (1, 1, 50, 30),
    ],
    columns=["returning", "offer_shown", "n", "converted_n"],
)

# Mỗi dòng giả định một người; chỉ gồm hai biến đầu vào và kết quả.
frames = []
for row in aggregated.itertuples(index=False):
    n = int(row.n)
    x = int(row.converted_n)
    frames.append(pd.DataFrame({
        "returning": np.full(n, row.returning, dtype=int),
        "offer_shown": np.full(n, row.offer_shown, dtype=int),
        "converted": np.r_[
            np.ones(x, dtype=int),
            np.zeros(n - x, dtype=int),
        ],
    }))

people = pd.concat(frames, ignore_index=True)
assert len(people) == 340
assert int(people["converted"].sum()) == 120

X = people[["returning", "offer_shown"]]
y = people["converted"]
X_train, X_test, y_train, y_test = train_test_split(
    X, y, test_size=0.25, random_state=42, stratify=y
)

clf = LogisticRegression(max_iter=1000)
clf.fit(X_train, y_train)
prob_test = clf.predict_proba(X_test)[:, 1]
assert len(prob_test) == len(y_test)
assert np.all((0 <= prob_test) & (prob_test <= 1))

# Baseline hợp lệ: chỉ dùng tỷ lệ chuyển đổi trên train.
baseline_prob = np.full(len(y_test), y_train.mean())

print("Log loss model:", log_loss(y_test, prob_test))
print("Log loss baseline:", log_loss(y_test, baseline_prob))
print("Brier model:", brier_score_loss(y_test, prob_test))
print("Brier baseline:", brier_score_loss(y_test, baseline_prob))
print("ROC-AUC:", roc_auc_score(y_test, prob_test))
print("Average precision:", average_precision_score(y_test, prob_test))

# Ví dụ chuyển xác suất thành dự báo nhị phân ở ngưỡng 0,5.
pred_test = (prob_test >= 0.5).astype(int)
print("Confusion matrix [TN, FP; FN, TP]:")
print(confusion_matrix(y_test, pred_test, labels=[0, 1]))
```

**Những giới hạn quan trọng của ví dụ này:**

1. Các dòng cá thể là **dữ liệu giả lập từ bảng tổng hợp**, nên phép chia train/test **không phải bằng chứng mô hình hoạt động tốt trên sản phẩm thực**.
2. `stratify=y` giúp giữ tỷ lệ dương tính tương tự ở hai tập trong bài học; không thay thế chia theo **thời gian/khách/cụm** khi cấu trúc thực tế đòi hỏi.
3. Trong dữ liệu thật, cần ngăn **leakage**: không để cùng khách hàng hoặc thông tin sau thời điểm dự báo xuất hiện trong cả hai tập.
4. Chỉ số ngoài mẫu có thể dao động do cỡ mẫu nhỏ. Không nên chọn mô hình hoặc ngưỡng bằng cách nhìn đi nhìn lại trên **tập test cuối**.
5. Nếu tiền xử lý gồm chuẩn hóa số, điền thiếu hoặc mã hóa danh mục, phải **fit trên train** rồi áp lên validation/test, nên dùng `Pipeline`/`ColumnTransformer` khi thích hợp.

## 12. Chuyển xác suất thành quyết định kinh doanh

Giả sử một chương trình chăm sóc chủ động tốn **10.000 VND cho mỗi khách được liên hệ** và mang lại **50.000 VND lợi ích ròng tăng thêm nếu khách chuyển đổi nhờ liên hệ**. Không thể chỉ lấy xác suất `\hat p` người đó **vốn sẽ mua** làm xác suất chương trình **gây ra chuyển đổi tăng thêm**.

Hai xác suất khác nhau:

- `P(Y=1\mid X)`: xác suất người mua **trong điều kiện quan sát** — mục tiêu của logistic regression dự báo thông thường.
- `P(Y(1)=1)-P(Y(0)=1)` trên nhóm/người mục tiêu: **hiệu ứng tăng thêm** khi can thiệp, cần thiết kế nhân quả/uplift modeling. Một người vốn có xác suất mua cao chưa chắc **cần khuyến mãi**.

Nếu chỉ dùng mô hình chuyển đổi dự báo để ra quyết định nhắm mục tiêu, phải đặt câu hỏi liệu khách có mua dù **không nhận khuyến mãi** hay không, và chiến dịch có mang thêm tiền ròng hay chỉ giảm biên lợi nhuận.

### 12.1. Ngưỡng dựa trên chi phí lỗi phân loại

Trong một **bài toán quyết định khác**, giả sử tổ chức có **giá trị lợi ích `B` khi quyết định dương và sự kiện xảy ra**, **chi phí `C` khi quyết định dương bất kể kết quả**, và quyết định âm có lợi ích tăng thêm bằng 0. Nếu các giả định này thực sự phù hợp, lợi ích kỳ vọng của quyết định dương là:

\[
E[U(\text{quyết định dương})\mid p]=pB-C.
\]

Do đó nên quyết định dương khi `pB>C`, tức `p>C/B`. Ví dụ `C=10.000` và `B=50.000` thì **ngưỡng 20%**.

**Cảnh báo:** quy tắc 20% này chỉ hợp lệ nếu `p` đúng là **xác suất nhận lợi ích tạo thêm của hành động**, mô hình lợi ích chính xác và không có giới hạn nguồn lực. Nó **không** tự hợp lệ khi `p` chỉ là xác suất khách mua trong dữ liệu quan sát. Trong trường hợp có chi phí âm tính giả, giới hạn ngân sách, hiệu ứng can thiệp không đồng nhất hoặc rủi ro, cần xây lại hàm lợi ích.

Như vậy, logistic regression tạo **đầu vào xác suất cho quyết định**, nhưng mô hình xác suất và **bài toán tối ưu hành động** là hai bước cần tách rõ.

## 13. Những giả định, rủi ro và lỗi diễn giải phổ biến

| Vấn đề | Hệ quả | Cách kiểm soát |
|:--|:--|:--|
| Dùng cột `converted` 0/1 nhưng bỏ qua khóa người dùng | Trùng người/phiên làm thay đổi trọng số và độ bất định. | Chốt grain và khóa duy nhất trước khi fit. |
| Thu thập biến **sau khi mua** để dự báo mua | **Target leakage**, độ chính xác ảo. | Kiểm tra timestamp; chỉ dùng biến có tại thời điểm dự báo. |
| Đếm bốn hàng tổng hợp như bốn người | Sai likelihood, mẫu số và SE. | Dùng `Binomial` với `n` hoặc dữ liệu từng người. |
| Nói `exp(beta)=2` là xác suất gấp 2 | Nhầm OR với RR và chênh xác suất. | Báo cả OR và xác suất dự báo theo tình huống. |
| Kết luận `offer_shown` **gây ra** chuyển đổi | Nhầm tương quan điều chỉnh với nhân quả. | Kiểm tra ngẫu nhiên hóa, nhiễu, selection, uplift. |
| Coi linear predictor tuyến tính nghĩa là xác suất tăng tuyến tính | Dự đoán mức chênh xác suất sai. | Dùng sigmoid và marginal effects theo giá trị nền. |
| Sự kiện hiếm hoặc separation | Hệ số rất lớn, dự báo thiếu ổn định, Wald CI vô lý. | Xem đếm thành công/thất bại, regularization/phương pháp thích hợp. |
| Quá nhiều biến với ít sự kiện, danh mục quá hiếm | Overfitting và bất định cao. | Giới hạn độ phức tạp, validate ngoài mẫu, chia sẻ thông tin có căn cứ. |
| Đánh giá accuracy ở một ngưỡng `0,5` | Bỏ qua recall, precision, cost và calibration. | Đánh giá log loss, Brier, PR/ROC, calibration và utility. |
| Chọn ngưỡng bằng test rồi báo test performance | Lạc quan do dùng test cho tối ưu. | Chọn trên validation, báo test cuối độc lập. |
| Người trong cùng cửa hàng/khu vực có tương quan | SE quá nhỏ nếu giả định độc lập từng người. | Dùng SE theo cụm, GEE hoặc mô hình đa mức thích hợp. |
| Số chuyển đổi 0 trong một số tổ hợp | Hệ số MLE có thể không hội tụ. | Xem complete separation, thiết kế thêm dữ liệu hoặc regularization. |
| Chỉ nhìn odds ratio mà bỏ qua mức nền | Tác động trong xác suất có thể khác lớn theo nhóm. | Báo risk difference và dự báo cụ thể có mẫu số. |
| Điền thiếu hoặc mã hóa danh mục dựa trên toàn bộ dữ liệu | Leakage và đánh giá ngoài mẫu lệch. | Fit tiền xử lý trên train, theo pipeline. |
| Gộp người ở nhiều thời kỳ có hành vi khác nhau | Calibration và tác động thay đổi theo thời gian. | Giữ thời điểm, kiểm tra drift, đánh giá theo cohort. |

### 13.1. Biến liên tục và các giả định của hồi quy logistic

Với biến liên tục như `visits_30d`, logistic regression cơ bản giả định **quan hệ tuyến tính giữa biến đó và log-odds** khi giữ các biến khác cố định. Nó **không yêu cầu** bản thân biến liên tục có phân phối chuẩn, nhưng quan hệ có thể **phi tuyến**. Có thể xem biểu đồ, chia bin để chẩn đoán, dùng spline hoặc phép biến đổi được lựa chọn hợp lý.

Cần kiểm tra **đa cộng tuyến** (biến giải thích trùng thông tin), ảnh hưởng quan sát bất thường, biến có cấp độ quá hiếm và độ phù hợp của mô hình. Nếu mục tiêu là suy luận hệ số, cần xem tính hợp lệ của mô hình, SE/CI và **vấn đề kiểm định nhiều giả thuyết**; với mục tiêu dự báo, ưu tiên hiệu năng **ngoài mẫu** và kiểm tra calibration.

### 13.2. Không suy “xác suất 60%” thành một dự báo chắc chắn

Nếu mô hình dự báo một nhóm khách có xác suất chuyển đổi khoảng 60%, vẫn có thể có **40% người không mua** theo mô hình. Một dự báo xác suất tốt phải chấp nhận biến thiên ngẫu nhiên, chứ không cố gắng đúng từng cá thể. Cần phân biệt:

- **Ước lượng xác suất có điều kiện** `P(Y=1\mid X)`.
- **Phân loại ở một ngưỡng** do quyết định kinh doanh đặt.
- **Ước lượng tác động nhân quả** của một hành động.
- **Dự báo số lượt chuyển đổi** trong một cohort tương lai, phải tính thêm số người và bất định.

## 14. Quy trình áp dụng logistic regression trong DATA_ANALYTICS

1. **Chuyển câu hỏi kinh doanh thành estimand**: xác suất sự kiện của ai, trong khoảng theo dõi nào, ở thời điểm quyết định nào.
2. **Xác định grain và dữ liệu nguồn**: một người/đơn/phiên, trùng ID, dữ liệu đến muộn, thời gian hoàn tất chuyển đổi.
3. **Khám phá biến và tỷ lệ nền**: phân bố `Y`, tỷ lệ chuyển đổi từng nhóm, missing, ngoại lệ, lớp hiếm.
4. **Chọn biến chỉ từ thông tin có sẵn trước khi dự báo**; lập lịch sử tính năng theo timestamp nếu cần.
5. **Thiết kế chia train/validation/test**: theo người, thời gian hoặc cụm tùy mục tiêu triển khai; không để rò rỉ.
6. **Fit logistic regression có mã hóa/regularization phù hợp**; kiểm tra hệ số, OR và hội tụ.
7. **Diễn giải trên thang xác suất**, cho các tình huống có ý nghĩa nghiệp vụ; không gọi OR là mức tăng xác suất.
8. **Đánh giá khả năng sắp hạng và hiệu chuẩn** ngoài mẫu: log loss, Brier, ROC-AUC, PR-AUC, calibration theo nhóm.
9. **Xác định ngưỡng hành động** dựa trên chi phí/lợi ích và nguồn lực; nếu hành động thay đổi hành vi, cần thiết kế nhân quả/uplift.
10. **Ghi báo cáo có giới hạn**: kết quả phụ thuộc dữ liệu, mô hình, cơ cấu phân khúc, thời gian và assumption về độc lập.
11. **Lưu khả năng tái chạy**: snapshot, schema, tập train/test, seed, phiên bản thư viện, hệ số, định nghĩa KPI và tiêu chí quyết định.

## 15. Bài tập tự kiểm tra

**Tình huống độc lập với bảng 340 người:** một đơn vị khác đo xác suất khách **đăng ký dùng thử dịch vụ**. Hai biến giải thích:

- `returning`: khách từng sử dụng dịch vụ trước đó (=1) hoặc khách mới (=0).
- `message_seen`: có nhìn thấy thông điệp giới thiệu (=1) hay không (=0).

Mỗi người có đúng một kết quả trong cùng cửa sổ theo dõi; các dòng dưới đây là **bảng tổng hợp theo hai biến**:

| returning | message_seen | Số người | Số đăng ký |
|--:|--:|--:|--:|
| 0 | 0 | **40** | **10** |
| 0 | 1 | **40** | **20** |
| 1 | 0 | **50** | **20** |
| 1 | 1 | **60** | **40** |

Giả sử mô hình `logit(p)=\beta_0+\beta_1\,returning+\beta_2\,message\_seen` **không chứa tương tác**. Các nhóm có tỷ lệ khớp chính xác cấu trúc này, nên có thể giải các hệ số bằng odds mà chưa cần phần mềm.

**Yêu cầu (tự làm trước khi xem đáp án):**

1. Tính tổng người, tổng đăng ký và tỷ lệ đăng ký gộp.
2. Viết odds và log-odds của nhóm cơ sở `returning=0, message_seen=0`; tìm `\beta_0`.
3. Tính **odds ratio** cho `message_seen` và `returning` khi giữ biến còn lại cố định; từ đó tìm `\beta_1,\beta_2`.
4. Dự báo xác suất cho khách quay lại có thông điệp từ công thức sigmoid; đối chiếu tỷ lệ nhóm quan sát.
5. Tính **chênh xác suất** do có thông điệp ở khách mới và khách quay lại. Vì sao cùng một OR vẫn cho chênh điểm phần trăm khác nhau?
6. Nếu mục tiêu là dự báo đăng ký khi khai thác thực tế, nêu **ít nhất ba bước kiểm tra** cần có trước khi công bố hiệu năng ngoài mẫu.
7. Có đủ bằng chứng để kết luận việc **hiển thị thông điệp gây ra** tăng đăng ký không? Vì sao?

### Đáp án tự đối chiếu

**1. Tổng thể:**

```text
Tổng người = 40 + 40 + 50 + 60 = 190.
Tổng đăng ký = 10 + 20 + 20 + 40 = 90.
Tỷ lệ gộp = 90/190 ≈ 47,37%.
```

**2. Nhóm cơ sở:**

```text
p_00 = 10/40 = 0,25.
odds_00 = 10/(40−10) = 10/30 = 1/3.
beta_0 = ln(1/3) ≈ −1,0986.
```

**3. Hệ số từ OR:**

```text
Khách mới không có thông điệp:
  odds = 10/30 = 1/3.
Khách mới có thông điệp:
  odds = 20/20 = 1.
OR_message = 1 / (1/3) = 3.
beta_2 = ln(3) ≈ +1,0986.

Khách quay lại không có thông điệp:
  odds = 20/30 = 2/3.
OR_returning = (2/3)/(1/3) = 2.
beta_1 = ln(2) ≈ +0,6931.

Kiểm tra khách quay lại có thông điệp:
  odds = 40/(60−40) = 40/20 = 2.
  odds dự báo = (1/3) × 2 × 3 = 2.
```

**4. Xác suất khách quay lại có thông điệp:**

```text
eta = ln(1/3)+ln(2)+ln(3) = ln(2) ≈ 0,6931.
p = 2/(1+2) = 2/3 ≈ 66,67%.
Tỷ lệ thực của nhóm = 40/60 ≈ 66,67%.
```

**5. Chênh xác suất:**

- Khách mới: từ **25%** lên **50%**, tăng **25 pp**.
- Khách quay lại: từ **40%** lên **66,67%**, tăng khoảng **26,67 pp**.

OR của thông điệp bằng **3** ở cả hai nhóm, nhưng sigmoid biến đổi log-odds thành xác suất theo **mức nền từng nhóm**, nên chênh điểm phần trăm không giống nhau.

**6. Các bước kiểm tra:** xác nhận khóa duy nhất, grain và nhãn đăng ký; kiểm tra nguồn và thời điểm của đặc trưng để tránh leakage; chia train/test theo người hoặc thời gian; xem tỷ lệ sự kiện hiếm, dữ liệu thiếu và separation; kiểm tra log loss/Brier/AUC/calibration trên dữ liệu không dùng để fit; đối chiếu baseline và lựa chọn ngưỡng theo chi phí.

**7. Chưa đủ để khẳng định nhân quả.** Bảng cho thấy **mối liên hệ quan sát** giữa việc nhìn thấy thông điệp và đăng ký, khi giữ biến `returning`. Người tự xem thông điệp có thể khác người không xem về mức quan tâm hoặc hành vi trước đó. Cần thiết kế A/B ngẫu nhiên hoặc phương pháp phân tích nhân quả có giả định rõ để kết luận thông điệp **gây ra** thay đổi.

### Mã tự đối chiếu bài tập bằng Python

```python
import numpy as np

# Các hệ số suy từ odds trong đáp án.
beta_0 = np.log(1/3)
beta_returning = np.log(2)
beta_message = np.log(3)

def sigmoid(z):
    return 1 / (1 + np.exp(-z))

cases = [
    # returning, message, expected probability
    (0, 0, 0.25),
    (0, 1, 0.50),
    (1, 0, 0.40),
    (1, 1, 2/3),
]
for returning, message, expected in cases:
    z = beta_0 + beta_returning * returning + beta_message * message
    p = sigmoid(z)
    assert np.isclose(p, expected, atol=1e-12)

assert np.isclose(np.exp(beta_message), 3.0)
assert np.isclose(np.exp(beta_returning), 2.0)
print("Bốn xác suất khớp bảng, OR_message=3, OR_returning=2")
```

## 16. Checklist trước khi dùng logistic regression cho quyết định

- [ ] Đã xác định **sự kiện nhị phân, cửa sổ theo dõi, thời điểm dự báo và grain**.
- [ ] Đã kiểm tra **người/đơn trùng, sự kiện chưa hoàn tất và missing**; tử số không vượt mẫu số.
- [ ] Đã biết rõ mô hình đang dùng **dữ liệu từng người** hay **số thành công/thất bại theo nhóm**.
- [ ] Đã viết công thức logit và giải thích đúng **xác suất, odds, log-odds và odds ratio**.
- [ ] Đã báo xác suất cho **các tình huống cụ thể**, không gọi OR là mức tăng điểm phần trăm.
- [ ] Đã kiểm tra dấu hiệu **separation, ít sự kiện, quá nhiều biến và quan hệ phi tuyến**.
- [ ] Đã thiết kế train/validation/test phù hợp, **không dùng dữ liệu tương lai hoặc kết quả sau thời điểm dự báo**.
- [ ] Đã đánh giá ngoài mẫu bằng **log loss, Brier, khả năng sắp hạng và calibration**, không chỉ accuracy.
- [ ] Nếu phân loại, đã chọn **ngưỡng dựa trên bài toán chi phí/lợi ích** và không tối ưu bằng test cuối.
- [ ] Đã nêu rõ **mô hình dự báo không tự ước lượng tác động nhân quả** của ưu đãi/thông điệp.
- [ ] Đã kiểm tra cấu trúc người dùng/cửa hàng/khu vực, mức độ đại diện, drift và nguồn bất định.
- [ ] Đã lưu schema, phiên bản mô hình, seed, tập dữ liệu, định nghĩa KPI và quy tắc quyết định để tái chạy.

**Ghi nhớ:** Logistic regression trả lời **“với các thuộc tính đầu vào, xác suất xảy ra sự kiện nhị phân là bao nhiêu?”** bằng cách mô hình hóa **log-odds tuyến tính** rồi biến đổi qua **sigmoid**. Hệ số cho ta **odds ratio có điều kiện**, không phải một mức tăng xác suất cố định. Một phân tích DATA_ANALYTICS đáng tin cần giữ đúng mẫu số và grain, kiểm tra hiệu năng xác suất **ngoài mẫu**, hiểu rõ ngưỡng quyết định và tránh biến tương quan dự báo thành khẳng định nhân quả.
