# Ước lượng CATE bằng causal forest trên dữ liệu thử nghiệm ngẫu nhiên và kiểm tra độ chồng lấp giữa hai nhóm

## Mục tiêu bài học

Trong **AI_MACHINE_LEARNING**, ta chuyển bài toán thực tế thành bài toán tìm kiếm, suy luận hoặc học máy; chuẩn bị dữ liệu, xây dựng đặc trưng, huấn luyện và so sánh mô hình học máy cổ điển; sau đó phân tích sai số và khả năng khái quát hóa. Trong học máy nhân quả, mục tiêu không chỉ là dự đoán kết quả Y mà còn là ước lượng tác động của một can thiệp T lên Y.

Một thử nghiệm ngẫu nhiên (randomized controlled trial, RCT) phân bổ can thiệp ngẫu nhiên giúp giảm nhiễu do yếu tố gây nhiễu đã đo và chưa đo, nếu quy trình thử nghiệm được thực hiện đúng. Tuy nhiên, tác động có thể khác nhau giữa các nhóm đối tượng. **Conditional Average Treatment Effect (CATE)** mô tả tác động trung bình có điều kiện theo đặc trưng trước can thiệp. Causal forest là một phương pháp ensemble dùng nhiều cây để ước lượng sự dị biệt này.

Bài học tập trung vào việc ước lượng CATE bằng causal forest trên dữ liệu RCT và kiểm tra **overlap (độ chồng lấp/hỗ trợ chung)** giữa hai nhóm điều trị và đối chứng. Sau bài học, bạn có thể:

1. Phân biệt ATE, CATE và hiệu ứng điều trị cá thể.
2. Giải thích vì sao randomization hỗ trợ nhận diện tác động nhân quả.
3. Hiểu overlap/positivity và kiểm tra cả xác suất phân bổ lẫn vùng đặc trưng có dữ liệu ở hai nhóm.
4. Mô tả cách causal forest học dị biệt tác động và vai trò của honesty.
5. Dùng EconML để ước lượng CATE, ATE và khoảng bất định.
6. Kiểm tra độ tin cậy của các nhóm CATE trên dữ liệu giữ lại, tránh kết luận quá mức từ một mô hình.

## 1. Từ dự đoán sang tác động nhân quả

### 1.1. Hai kết quả tiềm năng

Với mỗi đơn vị i, định nghĩa:

- \(Y_i(1)\): kết quả nếu đơn vị i nhận điều trị.
- \(Y_i(0)\): kết quả nếu đơn vị i nhận đối chứng.

Hiệu ứng điều trị cá thể (individual treatment effect, ITE) là:

\[
\tau_i=Y_i(1)-Y_i(0).
\]

Vấn đề căn bản là một đơn vị tại cùng một thời điểm chỉ quan sát được một trong hai kết quả tiềm năng. Nếu người dùng được nhận ưu đãi, ta quan sát kết quả khi có ưu đãi nhưng không quan sát được kết quả của chính người đó nếu không nhận ưu đãi. Kết quả còn lại là phản thực (counterfactual).

Vì vậy, dữ liệu quan sát không cho phép tính trực tiếp ITE của từng người. Các phương pháp nhân quả ước lượng những đại lượng trung bình hoặc có điều kiện dựa trên giả định và thiết kế nghiên cứu.

### 1.2. ATE và CATE

**Average Treatment Effect (ATE)** là hiệu ứng trung bình trong quần thể mục tiêu:

\[
ATE=E[Y(1)-Y(0)].
\]

**Conditional Average Treatment Effect (CATE)** tại đặc trưng X=x là:

\[
\tau(x)=E[Y(1)-Y(0)\mid X=x].
\]

Ví dụ, một chương trình nhắc học có thể làm điểm số trung bình tăng 2 điểm trong toàn bộ học viên (ATE = 2), nhưng tác động ở nhóm học viên có nền tảng yếu có thể là 4 điểm, trong khi ở nhóm đã có nền tảng tốt chỉ là 0,5 điểm. CATE giúp mô tả dị biệt tác động theo đặc trưng.

ATE có thể được xem là trung bình CATE theo phân phối X trong quần thể mục tiêu:

\[
ATE=E_X[\tau(X)].
\]

### 1.3. CATE không phải ITE

CATE là trung bình của hiệu ứng cá thể trong nhóm có cùng giá trị hoặc vùng đặc trưng X=x. Nó không cho biết chắc chắn tác động của một cá nhân cụ thể.

Không nên diễn giải dự đoán CATE = 3,2 là “can thiệp chắc chắn làm kết quả của người này tăng 3,2”. Diễn giải phù hợp hơn là: “với nhóm có đặc trưng tương tự, hiệu ứng trung bình ước lượng là khoảng 3,2 đơn vị”, kèm khoảng bất định và điều kiện nhận diện.

### 1.4. Chọn đặc trưng X trước can thiệp

Các biến dùng để mô tả dị biệt tác động nên được đo trước khi phân bổ/nhận điều trị. Không đưa biến phát sinh sau điều trị vào X nếu biến đó có thể là trung gian hoặc hậu quả của can thiệp. Điều này có thể làm sai estimand hoặc gây thiên lệch do conditioning on post-treatment variables.

Ví dụ, khi đánh giá tác động của chương trình giảm giá lên doanh thu:

- Tuổi tài khoản, lịch sử mua hàng trước chương trình, khu vực: có thể là đặc trưng trước can thiệp.
- Số lần truy cập sau khi nhận ưu đãi, số sản phẩm mua sau can thiệp: là biến sau điều trị, không nên tùy tiện dùng làm effect modifiers ban đầu.

## 2. Vì sao dữ liệu thử nghiệm ngẫu nhiên hữu ích?

### 2.1. Phân bổ điều trị ngẫu nhiên

Gọi T là chỉ báo nhận điều trị (T=1) hoặc đối chứng (T=0). Trong RCT, phân bổ ngẫu nhiên làm cho T độc lập với các kết quả tiềm năng và đặc trưng nền theo thiết kế:

\[
T\perp (Y(1),Y(0),X).
\]

Với xác suất điều trị \(e(x)=P(T=1\mid X=x)\), trong một RCT ngẫu nhiên đơn giản có thể có:

\[
e(x)=p,\qquad 0<p<1.
\]

Ví dụ phân bổ 1:1 có p=0,5. Do điều trị được phân bổ ngẫu nhiên, khác biệt kết quả trung bình giữa hai nhóm là ước lượng không chệch của ATE theo thiết kế, với điều kiện xử lý đúng đơn vị ngẫu nhiên hóa, mất mẫu và tuân thủ.

### 2.2. Ước lượng ATE đơn giản trong RCT

Với kết quả liên tục và phân bổ ngẫu nhiên, ước lượng chênh lệch trung bình:

\[
\widehat{ATE}
=\bar Y_{T=1}-\bar Y_{T=0}.
\]

Đây là baseline quan trọng trước khi dùng mô hình phức tạp. Causal forest không nên được dùng chỉ vì có sẵn thư viện; nó trả lời câu hỏi khác: tác động có thay đổi theo X như thế nào?

Nếu dùng biến nền để tăng độ chính xác, phải giữ nguyên logic thử nghiệm và quy trình đánh giá. Một mô hình CATE tốt nên được so sánh với ước lượng ATE đơn giản, đồng thời kiểm tra xem các dị biệt ước lượng có ổn định và có ý nghĩa thực tiễn hay không.

### 2.3. ITT và treatment received

Trong thử nghiệm, T có thể là **được phân bổ điều trị** (assignment) hoặc **thực sự nhận điều trị** (receipt). Nếu một số người được phân bổ nhưng không tuân thủ, phân tích theo assignment ước lượng **Intention-to-Treat (ITT)**. Đây thường là estimand được bảo vệ bởi randomization.

Nếu thay T bằng treatment received, người thực sự nhận can thiệp có thể khác người không nhận do động cơ, sức khỏe, mức độ tương tác hoặc các yếu tố khác. Khi đó, tính ngẫu nhiên của assignment không tự động áp dụng cho treatment received. Cần phương pháp phù hợp như instrumental variables/complier effects và giả định riêng; không được coi biến received là đã ngẫu nhiên.

## 3. Overlap và positivity

### 3.1. Định nghĩa

Overlap yêu cầu mỗi vùng đặc trưng trong quần thể mục tiêu có xác suất nhận cả hai trạng thái điều trị và đối chứng khác 0:

\[
0<P(T=1\mid X=x)<1.
\]

Nếu \(P(T=1\mid X=x)=1\), mọi đơn vị trong vùng x đều nhận điều trị; ta không có nhóm đối chứng tương ứng để ước lượng kết quả phản thực. Nếu xác suất bằng 0, vấn đề tương tự xảy ra ở chiều ngược lại.

Overlap còn được gọi là positivity hoặc common support. Điều kiện này cần được xem xét trên quần thể mục tiêu và các biến điều chỉnh liên quan.

### 3.2. Vì sao overlap quan trọng?

Giả sử một chương trình tư vấn chỉ được phân bổ cho người có mức rủi ro rất cao, còn nhóm rủi ro thấp chỉ nhận đối chứng. Khi so sánh tác động ở mức rủi ro thấp, ta thiếu người được điều trị tương tự; ở mức rủi ro cao, ta thiếu người đối chứng tương tự.

Mô hình có thể vẫn xuất ra CATE ở các vùng đó, nhưng dự đoán dựa trên ngoại suy từ vùng khác thay vì so sánh có dữ liệu hỗ trợ. Sai số và độ bất định có thể rất lớn.

Overlap yếu cũng làm trọng số nghịch đảo propensity score lớn, khiến ước lượng nhạy với một vài quan sát. Vì vậy, cần kiểm tra vùng hỗ trợ chung trước khi tin vào CATE ở mọi vùng X.

### 3.3. Randomization có đảm bảo overlap không?

Trong RCT Bernoulli đơn giản với xác suất phân bổ p cố định nằm giữa 0 và 1, positivity được bảo đảm theo thiết kế về mặt xác suất:

\[
P(T=1\mid X=x)=p,\quad
P(T=0\mid X=x)=1-p.
\]

Tuy vậy, trong mẫu hữu hạn, một vùng đặc trưng rất hiếm có thể tình cờ không có người ở một nhánh. Mất theo dõi, loại mẫu, không tuân thủ, lỗi ghi nhận hoặc giới hạn tuyển mẫu cũng có thể làm hỗ trợ thực tế bị suy giảm.

Với randomization theo block/strata, xác suất điều trị có thể khác giữa các tầng. Cần kiểm tra positivity trong từng stratum, không chỉ nhìn tỷ lệ điều trị toàn bộ.

### 3.4. Phân biệt propensity overlap và covariate support

Hai kiểm tra liên quan nhưng không giống nhau:

- **Propensity overlap:** phân phối xác suất điều trị ước lượng/đã biết giữa hai nhóm có nằm trong vùng hợp lý và không tập trung gần 0 hoặc 1 hay không.
- **Covariate support:** hai nhóm có quan sát thực tế trong các vùng đặc trưng tương tự hay không.

Trong RCT đơn giản, propensity theo thiết kế là hằng số p, nên histogram propensity của hai nhóm gần như không cung cấp nhiều thông tin ngoài việc xác nhận thiết kế. Khi đó, cần xem thêm số lượng và phân phối đặc trưng X ở hai nhánh, nhất là các tổ hợp đặc trưng hiếm.

Không kết luận overlap tốt chỉ vì histogram propensity trông giống nhau. Hãy kiểm tra cả covariate support và số lượng quan sát trong các vùng cần ước lượng CATE.

## 4. Kiểm tra overlap trong thực tế

### 4.1. Xác minh cơ chế phân bổ

Trước khi tính toán, cần biết:

- Xác suất phân bổ điều trị theo thiết kế là bao nhiêu?
- Phân bổ 1:1, theo tỷ lệ khác hay theo block/strata?
- Đơn vị ngẫu nhiên hóa là cá nhân, hộ gia đình, lớp học, cửa hàng hay cụm?
- Có crossover, không tuân thủ hoặc mất theo dõi không?
- T có biểu diễn assignment hay treatment received?

Nếu randomization theo cụm, các đơn vị trong cùng cụm có thể phụ thuộc nhau. Sai số chuẩn và cách chia dữ liệu cần tính đến cluster; không xem mỗi hàng là một quan sát độc lập.

### 4.2. Kiểm tra tỷ lệ điều trị tổng thể và theo strata

Đầu tiên, đếm số mẫu ở hai nhánh:

| Nhóm | Số mẫu | Tỷ lệ |
|---|---:|---:|
| Đối chứng (T=0) | \(n_0\) | \(n_0/N\) |
| Điều trị (T=1) | \(n_1\) | \(n_1/N\) |

Sau đó, nếu có block/strata, lập bảng số lượng T=0/T=1 trong từng strata. Một strata không có một trong hai nhánh là dấu hiệu thiếu positivity trong tầng đó hoặc có vấn đề triển khai/ghi nhận.

### 4.3. So sánh phân phối đặc trưng nền

Với biến số, có thể so sánh histogram, density, quantile và standardized mean difference (SMD). Một dạng SMD:

\[
SMD=
\frac{\bar X_1-\bar X_0}
{\sqrt{(s_1^2+s_0^2)/2}}.
\]

SMD gần 0 biểu thị trung bình hai nhóm gần nhau theo thang độ lệch chuẩn gộp. Mốc \(|SMD|<0,1\) thường được dùng như một quy tắc tham khảo, không phải kiểm định chứng minh randomization thành công hay overlap hoàn hảo.

Với biến phân loại, so sánh tỷ lệ từng mức; với nhiều chiều, xem thêm các biểu đồ hai chiều, khoảng cách tới láng giềng gần nhất ở nhóm còn lại hoặc các vùng đặc trưng có mật độ thấp.

Trong RCT, chênh lệch nền ngẫu nhiên nhỏ có thể xảy ra. Không nên chọn biến điều chỉnh dựa trên p-value của kiểm định cân bằng; hãy dựa vào thiết kế, hiểu biết trước can thiệp và kế hoạch phân tích đã định trước.

### 4.4. Kiểm tra propensity score

Trong dữ liệu quan sát, propensity score thường được ước lượng từ đặc trưng nền. Trong RCT, xác suất phân bổ thường đã biết từ protocol; nên ưu tiên dùng xác suất theo thiết kế thay vì cố học một mô hình propensity phức tạp.

Nếu dùng mô hình để chẩn đoán hoặc có randomization theo strata, kiểm tra:

- Phân vị thấp/cao của propensity.
- Số mẫu gần 0 hoặc 1.
- Phân phối propensity theo T=0 và T=1.
- Các strata có đủ mẫu ở hai nhánh không.

Không dùng propensity score ước lượng từ biến sau điều trị. Không điều chỉnh propensity bằng outcome Y; propensity mô tả cơ chế phân bổ T từ thông tin trước điều trị.

### 4.5. Xử lý vùng thiếu overlap

Nếu một vùng đặc trưng thiếu hỗ trợ chung:

1. Xác định chính xác vùng nào thiếu dữ liệu và vì sao.
2. Không diễn giải CATE ở vùng đó như kết quả được dữ liệu nhận diện tốt.
3. Có thể giới hạn quần thể mục tiêu vào vùng common support nếu phù hợp câu hỏi và báo cáo rõ estimand mới.
4. Thu thập thêm dữ liệu hoặc thiết kế thử nghiệm với xác suất phân bổ phù hợp nếu có thể.
5. Báo cáo độ nhạy với quy tắc trimming/truncation nếu sử dụng.

Không tùy tiện loại các quan sát khó để làm biểu đồ overlap đẹp hơn. Trimming thay đổi quần thể mục tiêu và do đó thay đổi ý nghĩa của ATE/CATE.

## 5. Causal forest ước lượng CATE như thế nào?

### 5.1. Từ cây quyết định tới rừng nhân quả

Một cây hồi quy thông thường chia X để dự đoán Y chính xác hơn. Causal tree hướng tới chia X sao cho tác động điều trị khác nhau giữa các lá. Trong mỗi lá, ước lượng hiệu ứng bằng chênh lệch kết quả giữa điều trị và đối chứng, có điều chỉnh phù hợp.

**Causal forest** xây nhiều cây nhân quả trên các mẫu/biến ngẫu nhiên khác nhau rồi tổng hợp dự đoán tác động. Mỗi cây tạo phân hoạch riêng; rừng làm mượt ước lượng và giảm phương sai so với một cây đơn.

Mục tiêu là ước lượng:

\[
\tau(x)=E[Y(1)-Y(0)\mid X=x],
\]

chứ không chỉ dự đoán \(E[Y\mid X=x]\).

### 5.2. Honesty

Một ý tưởng quan trọng trong causal forest là **honesty**. Dữ liệu của cây được tách thành hai phần:

- Một phần dùng để quyết định cấu trúc cây, tức cách chia các vùng X.
- Phần còn lại dùng để ước lượng tác động trong các lá đã được xác định.

Việc tách này giảm thiên lệch do dùng cùng một quan sát vừa chọn nhóm có hiệu ứng trông lớn, vừa ước lượng hiệu ứng trong nhóm đó. Đổi lại, mỗi bước dùng ít mẫu hơn, nên cần đủ cỡ mẫu để giữ độ chính xác.

### 5.3. Orthogonalization và nuisance functions

Một số triển khai như CausalForestDML dùng ý tưởng double/debiased machine learning. Đặt:

\[
m(x,w)=E[Y\mid X=x,W=w],
\qquad
e(x,w)=P(T=1\mid X=x,W=w).
\]

Trong đó X là các biến giải thích dị biệt tác động; W là biến nền bổ sung/biến điều chỉnh. Mô hình nuisance ước lượng kết quả và điều trị. Sau đó, thuật toán sử dụng các phần dư:

\[
\widetilde Y=Y-\widehat m(X,W),
\qquad
\widetilde T=T-\widehat e(X,W),
\]

để xây dựng ước lượng tác động có tính orthogonal, giảm nhạy với một số sai số nhỏ trong mô hình nuisance.

**Cross-fitting** chia dữ liệu thành các fold: nuisance model được fit trên các fold khác và dự đoán phần bị giữ lại. Cách này giảm overfitting khi tạo phần dư. Causal forest ở giai đoạn cuối học sự thay đổi của hiệu ứng theo X.

Trong RCT, e(x,w) đã được biết theo thiết kế (ví dụ p=0,5 trong randomization đơn giản). Có thể tận dụng kiến thức đó; nếu dùng model_t, phải bảo đảm nó phản ánh cơ chế phân bổ. Với randomization theo strata, xác suất có thể khác theo strata và cần được xử lý tương ứng.

### 5.4. Vai trò của X và W

- X: các effect modifiers trước can thiệp mà ta muốn mô tả dị biệt CATE.
- W: biến nền bổ sung giúp dự đoán outcome/treatment hoặc điều chỉnh theo thiết kế; trong RCT đơn giản có thể không cần.

Một biến có thể nằm trong cả X và W tùy mục tiêu và API. Không đưa biến sau điều trị vào chỉ để tăng metric. Số lượng biến X quá lớn so với cỡ mẫu có thể làm causal forest tìm ra dị biệt giả do thử nhiều cách phân nhóm.

## 6. Ví dụ dữ liệu RCT và kiểm tra overlap bằng Python

Giả sử một thử nghiệm ngẫu nhiên 1:1 đánh giá chương trình hỗ trợ học tập. T là assignment nhận chương trình; Y là điểm đánh giá cuối kỳ; X gồm tuổi và điểm rủi ro học tập đo trước can thiệp. Tác động có thể khác theo điểm rủi ro.

### 6.1. Tạo dữ liệu minh họa

```python
import numpy as np
import pandas as pd
from sklearn.model_selection import train_test_split

rng = np.random.default_rng(42)
n = 5000

X = pd.DataFrame({
    "age": rng.uniform(18, 60, size=n),
    "risk_score": rng.uniform(0, 1, size=n),
    "prior_absences": rng.poisson(2, size=n),
})

# Bernoulli randomization 1:1: assignment độc lập với X.
T = rng.binomial(1, 0.5, size=n)

# Tác động thật thay đổi theo risk_score.
tau_true = 1.0 + 2.0 * (X["risk_score"].to_numpy() > 0.6)

baseline = (
    65
    - 0.25 * X["age"].to_numpy()
    - 1.5 * X["prior_absences"].to_numpy()
    - 4.0 * X["risk_score"].to_numpy()
)
Y = baseline + tau_true * T + rng.normal(0, 5, size=n)

X_train, X_holdout, T_train, T_holdout, Y_train, Y_holdout = (
    train_test_split(
        X, T, Y,
        test_size=0.30,
        stratify=T,
        random_state=42,
    )
)
```

Dữ liệu này là mô phỏng: xác suất assignment là 0,5 và treatment effect thật bằng 1 ở nhóm risk_score <= 0,6, bằng 3 ở nhóm risk_score > 0,6. Trong dữ liệu thực, ta không quan sát được tau_true; phần này chỉ giúp kiểm tra thuật toán trên tình huống có hiệu ứng biết trước.

### 6.2. Kiểm tra phân bổ và cân bằng đặc trưng nền

```python
def standardized_mean_difference(x_treat, x_control):
    pooled_sd = np.sqrt(
        (x_treat.var(ddof=1) + x_control.var(ddof=1)) / 2
    )
    if pooled_sd == 0:
        return np.nan
    return (x_treat.mean() - x_control.mean()) / pooled_sd

data = X_train.copy()
data["T"] = T_train

print("Assignment counts:")
print(data["T"].value_counts().sort_index())
print("Assignment proportions:")
print(data["T"].value_counts(normalize=True).sort_index())

smd = {}
for column in X.columns:
    smd[column] = standardized_mean_difference(
        data.loc[data["T"] == 1, column],
        data.loc[data["T"] == 0, column],
    )

print("Baseline covariate SMD:")
print(pd.Series(smd).sort_values(key=np.abs, ascending=False))

# Propensity theo thiết kế cho Bernoulli randomization 1:1.
propensity_by_design = np.full(len(data), 0.5)
assert np.all((propensity_by_design > 0) & (propensity_by_design < 1))
```

Propensity theo thiết kế là 0,5 cho mọi X. SMD có thể không bằng 0 trong mẫu hữu hạn; đây là dao động ngẫu nhiên, không tự động chứng minh thử nghiệm thất bại. Hãy xem cả mức chênh lệch, cỡ mẫu, strata và quy trình randomization. Nếu thiết kế theo block, phải kiểm tra tỷ lệ trong từng block thay vì dùng một propensity hằng số.

### 6.3. Kiểm tra hỗ trợ đặc trưng theo vùng

Ta có thể chia một đặc trưng liên tục thành các khoảng và đếm số người ở hai nhánh:

```python
data["risk_bin"] = pd.qcut(
    data["risk_score"],
    q=5,
    duplicates="drop",
)

support_table = pd.crosstab(
    data["risk_bin"],
    data["T"],
).reindex(columns=[0, 1], fill_value=0)
support_table.columns = ["control_n", "treatment_n"]
print(support_table)

support_table["both_arms_present"] = (
    (support_table["control_n"] > 0)
    & (support_table["treatment_n"] > 0)
)
print(support_table)
```

Việc mỗi khoảng có cả hai nhánh là kiểm tra thô. Các khoảng một chiều có thể che giấu vùng thiếu hỗ trợ trong tổ hợp tuổi, risk_score và prior_absences. Cần xem các phân khúc có ý nghĩa nghiệp vụ, số mẫu tối thiểu và các chiều quan trọng cùng lúc.

## 7. Ước lượng CATE bằng EconML

### 7.1. Cài đặt và chọn nuisance model

Ví dụ sử dụng `CausalForestDML` trong EconML. Có thể cài gói bằng `pip install econml` trong môi trường dự án. Cần ghi lại phiên bản thư viện vì API và tham số có thể thay đổi theo phiên bản.

Trong RCT Bernoulli 1:1 đơn giản, propensity không phụ thuộc X và bằng 0,5 theo thiết kế. Để minh họa cơ chế này, ta dùng một classifier hằng số trả về đúng xác suất đã biết. Với thiết kế có xác suất phân bổ được chỉ định khác 0,5 hoặc phân bổ theo strata, thay bằng mô hình/đầu vào phản ánh đúng xác suất theo thiết kế; không dùng classifier hằng số toàn cục nếu xác suất thay đổi theo block.

```python
from sklearn.base import BaseEstimator, ClassifierMixin
from sklearn.ensemble import RandomForestRegressor
from econml.dml import CausalForestDML

class ConstantPropensityClassifier(ClassifierMixin, BaseEstimator):
    def __init__(self, propensity=0.5):
        self.propensity = propensity

    def fit(self, X, y):
        self.classes_ = np.array([0, 1])
        self.n_features_in_ = X.shape[1]
        if not 0 < self.propensity < 1:
            raise ValueError("propensity must be between 0 and 1")
        return self

    def predict_proba(self, X):
        p = np.full(X.shape[0], self.propensity)
        return np.column_stack([1 - p, p])

    def predict(self, X):
        return (self.predict_proba(X)[:, 1] >= 0.5).astype(int)

causal_forest = CausalForestDML(
    model_y=RandomForestRegressor(
        n_estimators=150,
        min_samples_leaf=10,
        random_state=42,
        n_jobs=-1,
    ),
    model_t=ConstantPropensityClassifier(),
    discrete_treatment=True,
    n_estimators=400,
    min_samples_leaf=20,
    max_samples=0.45,
    honest=True,
    inference=True,
    random_state=42,
    n_jobs=-1,
)

causal_forest.fit(
    Y_train,
    T_train,
    X=X_train,
)
```

Classifier minh họa ở đây trả về propensity 0,5 đã biết từ thiết kế Bernoulli 1:1, không học xác suất từ outcome hay đặc trưng X. Nếu assignment có xác suất khác 0,5, hãy khởi tạo classifier với xác suất đó; nếu randomization theo block/strata, xác suất phải phụ thuộc đúng strata hoặc dùng cách truyền propensity theo thiết kế mà estimator hỗ trợ. Không thay bằng xác suất chung khi xác suất thay đổi theo block. Nếu assignment không độc lập với X theo thiết kế, phải mô hình hóa đúng cơ chế phân bổ và kiểm tra positivity.

`model_y` học kết quả nền có điều kiện; `model_t` mô tả cơ chế điều trị; `honest=True` hỗ trợ tách mẫu cấu trúc/ước lượng trong causal forest; cross-fitting của DML giảm overfit nuisance. Tập X phải chỉ chứa đặc trưng trước can thiệp.

### 7.2. Dự đoán CATE và khoảng bất định

```python
cate_hat = causal_forest.effect(X_holdout)
cate_lower, cate_upper = causal_forest.effect_interval(
    X_holdout,
    alpha=0.05,
)

ate_hat = causal_forest.ate(X=X_holdout)
ate_lower, ate_upper = causal_forest.ate_interval(
    X=X_holdout,
    alpha=0.05,
)

print("Estimated ATE:", ate_hat)
print("ATE 95% interval:", (ate_lower, ate_upper))
print("First CATE estimates:", cate_hat[:10])
```

Khoảng bất định là một phần quan trọng của kết quả. Nếu khoảng của một vùng rộng, dữ liệu có thể chưa đủ để phân biệt hiệu ứng ở vùng đó. Không chỉ xếp hạng CATE theo điểm ước lượng mà bỏ qua độ bất định.

## 8. Kiểm tra CATE trên dữ liệu giữ lại

### 8.1. Vì sao cần kiểm tra dị biệt hiệu ứng?

Causal forest có thể tìm ra các phân nhóm có CATE khác nhau, nhưng việc tìm kiếm trên nhiều biến và nhiều cách chia có nguy cơ phát hiện dị biệt ngẫu nhiên. Một kết quả có vẻ hấp dẫn trên dữ liệu dùng để fit chưa đủ để kết luận.

Dùng holdout chưa tham gia huấn luyện và chọn mô hình để kiểm tra. Có thể xếp các mẫu holdout theo CATE dự đoán, chia thành các nhóm phân vị rồi so sánh kết quả trung bình giữa T=1 và T=0 trong từng nhóm. Vì nhóm được xác định bằng mô hình fit trên tập khác, cách này giảm nguy cơ đánh giá quá lạc quan do chọn nhóm trên chính dữ liệu đánh giá.

### 8.2. So sánh chênh lệch kết quả theo nhóm CATE dự đoán

```python
holdout_eval = pd.DataFrame({
    "cate_hat": cate_hat,
    "T": np.asarray(T_holdout),
    "Y": np.asarray(Y_holdout),
})

holdout_eval["cate_group"] = pd.qcut(
    holdout_eval["cate_hat"],
    q=5,
    labels=False,
    duplicates="drop",
)

def randomized_group_effect(group):
    treated = group.loc[group["T"] == 1, "Y"]
    control = group.loc[group["T"] == 0, "Y"]
    if len(treated) == 0 or len(control) == 0:
        return pd.Series({
            "n_treated": len(treated),
            "n_control": len(control),
            "observed_difference": np.nan,
        })
    return pd.Series({
        "n_treated": len(treated),
        "n_control": len(control),
        "observed_difference": treated.mean() - control.mean(),
    })

group_check = holdout_eval.groupby(
    "cate_group",
    observed=True,
).apply(randomized_group_effect)

print(group_check)
```

Nếu mô hình xếp hạng dị biệt hợp lý, chênh lệch kết quả thực nghiệm giữa hai nhánh có xu hướng tăng theo nhóm CATE dự đoán. Đây là kiểm tra calibration/ranking thô, không phải chứng minh đầy đủ rằng từng CATE chính xác.

Nhóm phân vị cần đủ mẫu ở cả hai nhánh. Nên báo cáo khoảng tin cậy cho chênh lệch trong nhóm, lặp lại trên thử nghiệm độc lập nếu có và tránh chia quá nhiều nhóm khi cỡ mẫu nhỏ. Với phân tích chính thức, cân nhắc các phương pháp đánh giá dị biệt hiệu ứng như best linear projection, RATE/TOC hoặc policy value với suy luận phù hợp.

### 8.3. CATE và quyết định can thiệp

Nếu mục tiêu là quyết định ai nên nhận can thiệp, không chỉ xếp hạng theo CATE. Cần tính chi phí, rủi ro, năng lực triển khai và tác dụng phụ. Một người có CATE dương nhưng chi phí can thiệp quá lớn có thể không phải lựa chọn tối ưu; người có CATE âm có thể bị ảnh hưởng bất lợi.

Quy tắc chính sách cần được đánh giá trên dữ liệu giữ lại hoặc thử nghiệm tiếp theo, không đánh giá trên cùng dữ liệu đã dùng để học và chọn ngưỡng.

## 9. Các giả định và giới hạn cần báo cáo

### 9.1. Randomization, consistency và interference

Một diễn giải nhân quả cần giả định và thiết kế phù hợp:

- **Random assignment:** assignment thực sự được ngẫu nhiên hóa theo protocol.
- **Consistency:** kết quả quan sát dưới trạng thái nhận được tương ứng với kết quả tiềm năng của trạng thái đó; cần định nghĩa rõ treatment.
- **No interference/SUTVA:** điều trị của một đơn vị không làm thay đổi kết quả của đơn vị khác, hoặc cấu trúc can thiệp theo cụm được mô hình hóa đúng.
- **Positivity/overlap:** mỗi vùng mục tiêu có xác suất nhận hai trạng thái cần thiết.
- **Missingness/attrition:** mất theo dõi hoặc thiếu outcome không tạo thiên lệch không được xử lý.

Randomization không tự sửa lỗi đo lường, mất mẫu có chọn lọc, contamination giữa hai nhóm hoặc sai lệch khi dùng treatment received thay assignment.

### 9.2. Cỡ mẫu và độ phức tạp của dị biệt

Ước lượng ATE thường cần ít dữ liệu hơn việc tìm nhiều dạng dị biệt CATE. Causal forest phải học cả quan hệ outcome và sự thay đổi của treatment effect theo X. Nếu mẫu ít, số effect modifiers quá lớn hoặc hiệu ứng dị biệt yếu, kết quả có thể rất nhiễu.

Nên bắt đầu bằng giả thuyết dị biệt có cơ sở, hạn chế số biến X, dùng honesty/cross-fitting, kiểm tra độ ổn định và báo cáo khoảng bất định. Không tìm các nhóm “có ý nghĩa” bằng cách thử vô số ngưỡng rồi chỉ báo cáo nhóm tốt nhất.

### 9.3. Overlap yếu và ngoại suy

Ngay cả khi RCT có randomization hợp lệ, một số vùng X hiếm có thể có rất ít người ở một nhánh. Causal forest có thể đưa ra dự đoán ở đó nhưng khoảng bất định thường lớn và kết quả phụ thuộc giả định mô hình. Cần ghi rõ vùng có hỗ trợ kém và tránh ra quyết định cá thể chỉ từ dự đoán thiếu dữ liệu.

### 9.4. Báo cáo kết quả

Một báo cáo CATE tối thiểu nên có:

- Định nghĩa treatment, outcome, đơn vị ngẫu nhiên hóa và thời điểm đo.
- Estimand: ITT hay hiệu ứng của treatment received; ATE/CATE trên quần thể nào.
- X và W gồm những biến nền nào, có loại biến sau can thiệp không.
- Xác suất phân bổ theo thiết kế, strata và kiểm tra overlap.
- Cỡ mẫu từng nhánh, số mẫu thiếu outcome và xử lý attrition.
- Cấu hình causal forest, cross-fitting, honesty và random seed.
- ATE, phân phối CATE, khoảng bất định và kiểm tra trên holdout.
- Giới hạn về cỡ mẫu, vùng hỗ trợ và khả năng khái quát hóa.

## 10. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách xử lý |
|---|---|---|
| Gọi CATE là hiệu ứng cá thể | Diễn giải quá mức điều dữ liệu nhận diện | Nói rõ đây là hiệu ứng trung bình có điều kiện |
| Dùng biến sau điều trị làm effect modifier | Có thể conditioning on mediator/collider | Chỉ dùng biến trước can thiệp theo estimand |
| Chỉ kiểm tra tỷ lệ T toàn bộ | Bỏ sót strata/vùng X thiếu một nhánh | Kiểm tra theo strata và covariate support |
| Coi randomization bảo đảm mọi vùng đều đủ mẫu | Bỏ qua mẫu hữu hạn, attrition và strata hiếm | Kiểm tra số mẫu hai nhánh theo vùng |
| Ước lượng propensity phức tạp trong RCT đơn giản | Tạo nhiễu không cần thiết | Dùng xác suất theo thiết kế hoặc nuisance phù hợp |
| Dùng treatment received thay assignment mà không điều chỉnh | Mất lợi thế randomization | Phân biệt ITT và treatment-on-treated |
| Chọn nhóm CATE trên chính holdout đánh giá | Đánh giá dị biệt lạc quan | Fit/chọn trên train, đánh giá nhóm trên holdout độc lập |
| Chỉ báo cáo điểm CATE | Che giấu độ bất định | Báo khoảng, cỡ mẫu và vùng overlap |
| Coi SMD nhỏ là chứng minh không có confounding | SMD không chứng minh mọi cân bằng hay randomization | Kiểm tra protocol, biến nền và dữ liệu thiếu |

## 11. Bài tập tự luyện

**Bài 1 — ATE và CATE.** Một thử nghiệm cho ATE = 2 điểm. Nhóm có risk_score cao có CATE = 4 điểm, nhóm risk_score thấp có CATE = 1 điểm. Giải thích vì sao ATE không nhất thiết bằng trung bình số học của hai CATE nếu quy mô hai nhóm khác nhau.

**Bài 2 — Positivity.** Trong một vùng X, 100% đơn vị được điều trị. Có thể ước lượng tác động nhân quả tại vùng đó bằng chênh lệch trực tiếp giữa điều trị và đối chứng không? Vì sao?

**Bài 3 — RCT và overlap.** Một RCT Bernoulli 1:1 có propensity theo thiết kế bằng 0,5. Vì sao vẫn cần kiểm tra số mẫu và phân phối X ở hai nhánh?

**Bài 4 — ITT.** Có 20% người được phân bổ điều trị nhưng không thực sự nhận can thiệp. Phân tích theo assignment ước lượng đại lượng nào? Vì sao không thể tùy tiện thay T bằng treatment received?

**Bài 5 — Honesty.** Giải thích vì sao causal forest tách dữ liệu dùng chọn cấu trúc cây và dữ liệu dùng ước lượng tác động trong lá.

**Bài 6 — Overlap theo strata.** Một thử nghiệm có hai strata. Stratum A phân bổ 1:1; stratum B có toàn bộ đơn vị ở nhánh điều trị do lỗi triển khai. Tỷ lệ toàn bộ vẫn có cả T=0 và T=1. Vấn đề nằm ở đâu?

**Bài 7 — Kiểm tra cân bằng.** Hai nhóm có SMD của tuổi bằng 0,04 và SMD của prior_absences bằng 0,18. Nêu cách diễn giải thận trọng; vì sao không nên chỉ dựa vào p-value?

**Bài 8 — Validation CATE.** Bạn chia holdout thành 5 nhóm theo CATE dự đoán. Chênh lệch Y(T=1)-Y(T=0) tăng dần từ nhóm 1 đến nhóm 5. Điều này hỗ trợ kết luận gì và chưa chứng minh điều gì?

**Bài 9 — Đặc trưng sau điều trị.** Một mô hình dùng số lần đăng nhập sau khi nhận chương trình làm biến X để dự đoán CATE. Vì sao điều này có thể gây sai lệch?

**Bài 10 — Báo cáo.** Liệt kê ít nhất năm thông tin cần có để người đọc đánh giá độ tin cậy của một phân tích CATE bằng causal forest trên RCT.

<details>
<summary>Gợi ý đáp án — mở sau khi tự giải</summary>

1. ATE là trung bình CATE có trọng số theo tỷ lệ từng nhóm trong quần thể. Nếu hai nhóm có quy mô khác nhau, phải dùng trọng số quy mô chứ không lấy trung bình 50:50.
2. Không có đối chứng trong vùng đó nên không có common support để so sánh trực tiếp. Mọi dự đoán cần ngoại suy từ vùng khác và phụ thuộc giả định; nên báo rõ giới hạn hoặc thay quần thể mục tiêu nếu có cơ sở.
3. Tỷ lệ phân bổ 0,5 là xác suất theo thiết kế, nhưng mẫu hữu hạn có thể thiếu một nhánh trong vùng đặc trưng hiếm; attrition hoặc lỗi triển khai cũng có thể làm hỗ trợ thực tế yếu.
4. Assignment phân tích ITT. Treatment received có thể phụ thuộc động cơ hoặc yếu tố sau phân bổ nên không còn ngẫu nhiên; cần phương pháp nhân quả riêng nếu muốn ước lượng hiệu ứng nhận điều trị.
5. Nếu dùng cùng mẫu để chọn lá có hiệu ứng lớn nhất và ước lượng hiệu ứng trong lá, hiệu ứng bị chọn lọc có thể phóng đại. Tách mẫu giảm adaptive bias, đổi lại giảm cỡ mẫu hiệu dụng.
6. Stratum B thiếu đối chứng nên positivity vi phạm trong strata đó dù tỷ lệ toàn bộ có cả hai nhánh. Cần điều tra lỗi triển khai và không suy rộng kết quả tới vùng thiếu hỗ trợ.
7. Tuổi cân bằng khá tốt theo quy tắc tham khảo, prior_absences có chênh lệch lớn hơn và cần xem phân phối/cỡ mẫu. P-value phụ thuộc cỡ mẫu, không đo mức mất cân bằng thực tế và không xác nhận randomization.
8. Kết quả hỗ trợ khả năng mô hình xếp hạng dị biệt tác động trên holdout. Nó chưa chứng minh từng CATE chính xác, chưa chứng minh cơ chế nhân quả ngoài giả định RCT và cần khoảng tin cậy/replication.
9. Đăng nhập sau điều trị là biến hậu can thiệp, có thể là trung gian hoặc hậu quả của treatment. Conditioning vào nó có thể làm sai estimand hoặc tạo thiên lệch; dùng biến nền trước điều trị.
10. Ví dụ: định nghĩa treatment/outcome/estimand, đơn vị randomization, propensity theo thiết kế và strata, cỡ mẫu hai nhánh, attrition, biến X/W và thời điểm đo, cấu hình forest/honesty/cross-fitting, khoảng bất định, overlap diagnostics và kiểm tra holdout.

</details>

## 12. Tổng kết

CATE là hiệu ứng điều trị trung bình có điều kiện theo đặc trưng trước can thiệp; ATE là trung bình CATE trên quần thể mục tiêu. RCT giúp nhận diện tác động nhờ phân bổ ngẫu nhiên, nhưng cần xác định đúng assignment, outcome, đơn vị ngẫu nhiên hóa, tuân thủ và mất theo dõi. Causal forest kết hợp nhiều cây để học dị biệt tác động; honesty và cross-fitting giúp giảm một số dạng overfit và thiên lệch do lựa chọn nhóm.

Overlap yêu cầu mỗi vùng đặc trưng mục tiêu có xác suất nhận điều trị và đối chứng dương. Trong RCT đơn giản, propensity theo thiết kế có thể là hằng số, nhưng vẫn phải kiểm tra số mẫu thực tế và covariate support ở cả hai nhánh, nhất là theo strata và các vùng X hiếm. Không ngoại suy thiếu cảnh báo ở nơi thiếu hỗ trợ.

Cuối cùng, hãy so sánh causal forest với chênh lệch trung bình RCT, báo cáo khoảng bất định và kiểm tra xếp hạng CATE trên holdout độc lập. CATE là công cụ hỗ trợ hiểu dị biệt tác động và thiết kế chính sách; nó không phải hiệu ứng chắc chắn của từng cá nhân và không thay thế thiết kế thử nghiệm, kiểm tra overlap hay diễn giải nhân quả thận trọng.
