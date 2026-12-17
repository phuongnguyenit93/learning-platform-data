# Ước lượng cho median, quantile và tỷ lệ phức tạp

Một nhóm vận hành nền tảng cho thuê thiết bị báo cáo: **“Thời lượng thuê trung vị là 3 ngày; 90% đơn thuê không quá 7,6 ngày; tỷ lệ chuyển đổi là 29,4%.”** Những con số này có thể được tính chính xác từ bảng dữ liệu, nhưng người ra quyết định cần biết thêm: **chúng ước lượng đại lượng nào của tổng thể, có bao nhiêu quan sát, độ bất định ra sao, mỗi tỷ lệ có mẫu số gì và những đơn/lượt nào phụ thuộc nhau?**

Một mẫu nhỏ có thể cho **median** khá ổn định nhưng **phân vị 90%** rất bất định. Cùng một dữ liệu, tỷ lệ “người dùng từng chuyển đổi” có thể là **75%**, trong khi tỷ lệ “lượt truy cập đủ điều kiện dẫn đến chuyển đổi” chỉ **29,41%**. Nếu lấy nhiều lượt từ cùng người mà giả định độc lập như 51 người khác nhau, khoảng tin cậy có thể quá hẹp. Nếu người được chọn vào mẫu với xác suất khác nhau, bỏ qua trọng số cũng có thể làm sai đại lượng mục tiêu.

Bài thuộc chương **Ước lượng và khoảng tin cậy** của học phần **DATA_ANALYTICS**. Học phần hướng đến chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu; dùng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo, từ đó đưa ra khuyến nghị có căn cứ. Trọng tâm ở đây là **ước lượng điểm và khoảng tin cậy** cho **median, quantile, tỷ lệ có mẫu số phức tạp và tỷ lệ có trọng số**, kết hợp công thức, ví dụ minh họa bằng pandas/NumPy/SciPy và kiểm tra giả định.

**Nguyên tắc trung tâm:** phương pháp xây dựng khoảng tin cậy phải phù hợp với **đại lượng đích (estimand)**, cách lấy mẫu, **đơn vị độc lập thực sự**, độ đầy đủ của dữ liệu và đặc điểm phân phối. Không có một công thức `±1.96×SE` áp dụng an toàn cho mọi tỷ lệ, median hoặc phân vị cao.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **tham số tổng thể, ước lượng điểm, độ lệch chuẩn dữ liệu, sai số chuẩn (SE) và khoảng tin cậy (CI)**.
2. Tính **median, Q1, Q3, P90, P95** bằng pandas/NumPy và giải thích ảnh hưởng của quy tắc nội suy phân vị.
3. Xây dựng khoảng tin cậy median không tham số dựa trên **thứ tự quan sát và phân phối nhị thức**, hiểu điều kiện áp dụng cũng như giới hạn khi có nhiều giá trị trùng.
4. Giải thích vì sao một khoảng tin cậy **hai phía 95% cho P90** có thể không xây được chỉ bằng min/max của mẫu nhỏ.
5. Thực hiện **percentile bootstrap** cho median và quantile, nhận biết khi nào cần **bootstrap theo người/cụm** thay vì theo dòng.
6. Phân biệt **tỷ lệ người dùng, tỷ lệ lượt, trung bình tỷ lệ cá nhân, tỷ lệ có trọng số và tỷ số của hai tổng**.
7. Tính SE gần đúng cho một **ratio estimator** bằng phương pháp delta và hiểu khi nào kết quả Wald không đáng tin.
8. Hiểu tác động của **trọng số thiết kế, phân tầng, cụm, mẫu số bằng 0, dữ liệu thiếu và tập đối tượng chưa trưởng thành** tới khoảng tin cậy.
9. Viết nhận xét kết quả bằng ngôn ngữ nghiệp vụ, không nhầm thống kê mô tả với bằng chứng nhân quả hoặc dự báo chắc chắn.

## 2. Trước tiên: mình đang ước lượng **đại lượng nào**?

**Estimand** là đại lượng của quần thể mà phép phân tích thực sự muốn nói đến. Có thể cùng dùng cột `rental_days` nhưng estimand khác nếu thay quần thể:

- Trung vị số ngày thuê của **mọi đơn hoàn tất trong quý**.
- Trung vị số ngày thuê của **những đơn có thời lượng đã ghi đủ** trong tháng.
- Trung vị số ngày thuê của **khách mới**, tính **mỗi khách một lần**.
- Phân vị P90 của **thời gian giao thiết bị** theo khu vực và theo giờ Việt Nam.

Chúng không phải cùng một câu hỏi. Dữ liệu cấp đơn khác dữ liệu cấp người; đơn hoàn tất khác đơn đang chờ; ngày tạo đơn khác ngày hoàn tất. Một CI rất hẹp cho **sai estimand** vẫn có thể vô ích.

### 2.1. Các khái niệm cần phân biệt

| Thuật ngữ | Ý nghĩa | Ví dụ |
|---|---|---|
| **Population parameter** | Giá trị thật chưa biết của quần thể mục tiêu | Median thời lượng của tất cả đơn hợp lệ trong quý |
| **Point estimate** | Một con số tính từ mẫu | Median của 15 thời lượng quan sát được = 3 ngày |
| **Sample standard deviation (SD)** | Mức phân tán của những thời lượng **giữa các đơn** | Đơn dài ngày làm SD tăng |
| **Standard error (SE)** | Độ biến thiên lấy mẫu của **ước lượng** nếu lặp quy trình lấy mẫu | Median từ các mẫu khác nhau dao động thế nào |
| **Confidence interval (CI)** | Khoảng tạo bởi một thủ tục có **mức bao phủ dài hạn** theo giả định | CI cho median tổng thể, không phải khoảng chứa 95% đơn |

Một **khoảng tin cậy 95%** theo nghĩa tần suất (*frequentist*) không có nghĩa “xác suất 95% rằng tham số cố định nằm trong khoảng vừa tính” theo mô hình tham số ngẫu nhiên. Nghĩa đúng là **nếu lặp quy trình lấy mẫu và dựng khoảng theo cùng quy tắc, khoảng sẽ chứa tham số mục tiêu với tỷ lệ dài hạn xấp xỉ hoặc ít nhất 95% trong điều kiện nêu ra**. CI đã tính có thể chứa hoặc không chứa tham số thực; ta không biết trường hợp cụ thể.

### 2.2. Bốn câu hỏi tiền đề

1. **Đơn vị lấy mẫu độc lập là gì?** Người dùng, đơn thuê, ngày, nhóm thiết bị hay chi nhánh?
2. **Biến và mẫu số đo điều gì?** Một đơn hay một lượt? Một khách có nhiều lượt không?
3. **Mẫu được chọn như thế nào?** Ngẫu nhiên đơn giản, phân tầng theo kênh, trọng số, mẫu thuận tiện?
4. **Dữ liệu có đủ trưởng thành không?** Đơn chưa kết thúc, lượt chưa đủ 24 giờ để ghi nhận chuyển đổi, mất log hoặc missing?

Nếu thiếu một trong bốn thông tin, vẫn có thể **mô tả mẫu quan sát**, nhưng phải thận trọng khi tạo CI để suy rộng.

## 3. Bộ dữ liệu giả định xuyên suốt: 20 người dùng, 51 lượt và 15 đơn có thời lượng

Để học được sự khác nhau giữa phân vị và tỷ lệ, ta dùng **một bộ dữ liệu mô phỏng có hai cấp đo**:

- **Một dòng = một người dùng được đưa vào mẫu**; có `user_id` duy nhất.
- Mỗi người có `eligible_sessions` là số lượt đủ điều kiện trong khoảng quan sát.
- `converted_sessions` là số lượt có đơn hợp lệ trong cửa sổ attribution đã được theo dõi đầy đủ; trong ví dụ mỗi người có **0 hoặc 1** lượt chuyển đổi và **tối đa một đơn**.
- Với người có lượt chuyển đổi, `rental_days` là thời lượng của **một đơn tương ứng**. Với người không có đơn, `rental_days` **không áp dụng**, không phải 0 ngày.
- `channel` chỉ có `app` hoặc `web`, mỗi người được gán một kênh cố định trong ví dụ để đơn giản hóa; trong dữ liệu thực, người có thể dùng nhiều kênh và cần quy tắc attribution.

**Toàn bộ dữ liệu, điều kiện độc lập và giả định trọng số trong bài đều dùng để học tập**, không phải số liệu thực của bất kỳ nền tảng nào.

| user_id | channel | eligible_sessions | converted_sessions | rental_days |
|---|---|---:|---:|---:|
| U01 | app | 1 | 1 | 1 |
| U02 | web | 2 | 1 | 1 |
| U03 | app | 1 | 1 | 2 |
| U04 | web | 3 | 1 | 2 |
| U05 | app | 2 | 1 | 2 |
| U06 | web | 4 | 1 | 3 |
| U07 | app | 1 | 1 | 3 |
| U08 | web | 2 | 1 | 3 |
| U09 | app | 3 | 1 | 4 |
| U10 | web | 2 | 1 | 4 |
| U11 | app | 1 | 1 | 5 |
| U12 | web | 3 | 1 | 6 |
| U13 | app | 2 | 1 | 7 |
| U14 | web | 4 | 1 | 8 |
| U15 | app | 1 | 1 | **30** |
| U16 | web | 4 | 0 | — |
| U17 | app | 3 | 0 | — |
| U18 | web | 5 | 0 | — |
| U19 | app | 2 | 0 | — |
| U20 | web | 5 | 0 | — |

### 3.1. Số liệu đối soát

| Phạm vi | Người dùng | Lượt đủ điều kiện | Lượt chuyển đổi | Đơn có thời lượng |
|---|---:|---:|---:|---:|
| app | 10 | **17** | **8** | 8 |
| web | 10 | **34** | **7** | 7 |
| **Tổng** | **20** | **51** | **15** | **15** |

Dãy thời lượng của **15 đơn có chuyển đổi** sau sắp xếp:

\[
x_{(1)},\ldots,x_{(15)}
=(1,1,2,2,2,3,3,3,4,4,5,6,7,8,30).
\]

**Không coi năm người dùng không chuyển đổi là năm đơn có thời lượng 0.** Median thời lượng ở phần sau chỉ mô tả **những đơn đã có thời lượng**. Nếu mục tiêu là thời lượng của mọi đơn được tạo, còn có đơn chưa hoàn tất hoặc thiếu thời lượng, cần xác minh dữ liệu và có thể cần phương pháp xử lý kiểm duyệt.

### 3.2. Tạo DataFrame chạy độc lập

~~~python
import numpy as np
import pandas as pd
from scipy.stats import binom, norm

sessions = [
    1, 2, 1, 3, 2, 4, 1, 2, 3, 2,
    1, 3, 2, 4, 1, 4, 3, 5, 2, 5,
]
rental_days = [
    1, 1, 2, 2, 2, 3, 3, 3, 4, 4,
    5, 6, 7, 8, 30,
] + [None] * 5

df = pd.DataFrame({
    "user_id": pd.Series(
        [f"U{i:02d}" for i in range(1, 21)],
        dtype="string",
    ),
    "channel": pd.Series(
        ["app" if i % 2 == 0 else "web" for i in range(20)],
        dtype="string",
    ),
    "eligible_sessions": pd.Series(sessions, dtype="Int64"),
    "converted_sessions": pd.Series(
        [1] * 15 + [0] * 5,
        dtype="Int64",
    ),
    "rental_days": pd.Series(rental_days, dtype="Int64"),
})

assert df.shape == (20, 5)
assert df["user_id"].is_unique
assert (df["eligible_sessions"] > 0).all()
assert (df["converted_sessions"] <= df["eligible_sessions"]).all()
assert df["eligible_sessions"].sum() == 51
assert df["converted_sessions"].sum() == 15
assert df["rental_days"].count() == 15

# Một thời lượng chỉ tồn tại nếu người đó có đơn trong ví dụ.
assert (
    df["rental_days"].notna()
    == df["converted_sessions"].gt(0)
).all()

print(df.to_string(index=False))
~~~

Bài sử dụng **pandas, NumPy, SciPy**. Để học, chỉ cần chạy các đoạn Python theo thứ tự; không cần CSV, API hoặc kết nối kho dữ liệu. Không áp dụng trực tiếp các ngưỡng hoặc kết luận của bộ dữ liệu mô phỏng cho khách thật.

## 4. Ước lượng điểm cho median và quantile

### 4.1. Median và quantile đo gì?

Đối với một biến ngẫu nhiên `X`, một định nghĩa chuẩn cho phân vị mức `q` là:

\[
Q_q=\inf\{x:F(x)\ge q\},\qquad 0<q<1,
\]

trong đó `F(x)=P(X≤x)` là hàm phân phối tích lũy. Ở phân phối liên tục tăng đều quanh phân vị, đây là giá trị mà tỷ lệ `q` của quần thể nằm ở hoặc dưới nó.

- **Median** là phân vị mức `q=0.50`, thường ký hiệu `Q_0.50`.
- **Q1** là `Q_0.25`; **Q3** là `Q_0.75`.
- **P90** là `Q_0.90`; **P95** là `Q_0.95`.

**Cảnh báo:** với biến rời rạc và nhiều giá trị trùng, các định nghĩa phân vị/ước lượng trên mẫu có thể cho giá trị khác nhau tùy quy tắc, nhất là khi dùng **nội suy** giữa hai thời lượng nguyên. Giá trị `P90=7.6 ngày` không có nghĩa đã có một đơn thực tế thuê đúng 7,6 ngày.

### 4.2. Tính điểm với dữ liệu 15 đơn

Trong bài, ta dùng **nội suy tuyến tính mặc định** của `pandas.Series.quantile()` và `numpy.quantile(method="linear")`: vị trí `q(n−1)` theo chỉ số bắt đầu từ 0, rồi nội suy giữa hai giá trị kề.

Với dãy thời lượng đã sắp:

| Chỉ số | Kết quả mẫu | Giải thích |
|---|---:|---|
| **Median (P50)** | **3 ngày** | Giá trị thứ 8 của 15 quan sát |
| **Q1 (P25)** | **2 ngày** | Vị trí 3,5 theo chỉ số từ 0; hai giá trị kề đều bằng 2 |
| **Q3 (P75)** | **5,5 ngày** | Nội suy giữa 5 và 6 ngày |
| **P90** | **7,6 ngày** | Vị trí 12,6: giữa 7 và 8 ngày |
| **P95** | **14,6 ngày** | Vị trí 13,3: giữa 8 và 30 ngày |

~~~python
observed_days = (
    df["rental_days"].dropna().astype("float64")
)

point_quantiles = observed_days.quantile(
    [0.25, 0.50, 0.75, 0.90, 0.95]
)

print(point_quantiles)
# 0.25     2.0
# 0.50     3.0
# 0.75     5.5
# 0.90     7.6
# 0.95    14.6

assert len(observed_days) == 15
assert observed_days.median() == 3.0
assert np.isclose(observed_days.quantile(.90), 7.6)
assert np.isclose(observed_days.quantile(.95), 14.6)
~~~

**Điểm đáng chú ý:** P95 chịu ảnh hưởng cực lớn của một đơn **30 ngày**, trong khi median vẫn là 3. Báo P95 từ mẫu n=15 mà không nêu cỡ mẫu và độ bất định dễ tạo cảm giác chính xác giả.

### 4.3. Phương pháp nội suy khác nhau có thể cho kết quả khác

~~~python
x = np.sort(observed_days.to_numpy())

p90_linear = np.quantile(x, .90, method="linear")
p90_observed = np.quantile(x, .90, method="inverted_cdf")

print(p90_linear)     # 7.6
print(p90_observed)   # 8.0
~~~

Trong NumPy hiện đại, `method="linear"` nội suy, còn `method="inverted_cdf"` lấy phân vị theo hàm phân phối thực nghiệm dạng bậc thang. Hai giá trị khác nhau về **định nghĩa ước lượng** chứ không phải lỗi lập trình.

Khi đối chiếu Python, R, SQL hoặc dashboard, cần ghi **phiên bản thư viện/phương pháp quantile**. Một số cơ sở dữ liệu có hàm `PERCENTILE_CONT` và `PERCENTILE_DISC` với cách diễn giải khác nhau; cần đối chiếu kỹ hơn là chỉ so tên P90.

## 5. Khoảng tin cậy cho median bằng **thứ tự thống kê**

Với **mẫu ngẫu nhiên độc lập, cùng phân phối (iid)** từ một phân phối **liên tục** có median quần thể duy nhất `m`, có một cách dựng khoảng tin cậy không cần giả định Gaussian cho `X`: sử dụng các **giá trị quan sát đã sắp xếp**.

### 5.1. Ý tưởng từ phân phối nhị thức

Nếu `m` là median của phân phối liên tục, với mỗi quan sát độc lập:

\[
P(X_i<m)=P(X_i>m)=\tfrac12.
\]

Gọi `B` là số quan sát nằm dưới `m`; khi đó:

\[
B\sim\operatorname{Binomial}(n,0.5).
\]

Ký hiệu `X_(1)≤...≤X_(n)` là các thống kê thứ tự. Khoảng:

\[
\left[X_{(k)},\ X_{(n-k+1)}\right]
\]

chứa median khi có ít nhất `k` quan sát ở mỗi phía phù hợp. Với phân phối liên tục (không có ties tại median), **xác suất bao phủ** là:

\[
P\left(X_{(k)}\le m\le X_{(n-k+1)}\right)
=
1-2P(B\le k-1).
\]

Để được CI với mức bao phủ **ít nhất 95%**, chọn `k` sao cho biểu thức cuối **≥0.95**. Vì số thứ tự là rời rạc, có thể không đạt **đúng 95%**; chọn mức bao phủ thực tế cao hơn một chút.

### 5.2. Tính cụ thể với n = 15

Với `n=15`, chọn `k=4`:

\[
\begin{aligned}
\operatorname{Coverage}
&=1-2P\bigl(\operatorname{Binomial}(15,0.5)\le3\bigr)\\
&=1-2\frac{1+15+105+455}{2^{15}}\\
&=\boxed{0.96484375\ \approx96.48\%}.
\end{aligned}
\]

Trong dãy mẫu:

- `X_(4) = 2` ngày.
- `X_(12) = 6` ngày.

Vậy khoảng thu được là:

\[
\boxed{[2,\ 6]\ \text{ngày}}
\]

với **mức bao phủ danh nghĩa 96,48% dưới giả định mẫu iid liên tục**. Đây là một thủ tục **ít nhất 95%** trong điều kiện nêu ra, **không** phải bằng chứng rằng median quần thể chắc chắn nằm trong khoảng [2,6] hay rằng 95% đơn thuê nằm trong khoảng đó.

~~~python
sorted_days = np.sort(observed_days.to_numpy())
n = len(sorted_days)
k = 4

median_ci = (sorted_days[k - 1], sorted_days[n - k])
coverage_continuous = 1 - 2 * binom.cdf(k - 1, n, 0.5)

print("Khoảng median:", median_ci)  # (2.0, 6.0)
print("Bao phủ theo mô hình liên tục:", coverage_continuous)
# 0.96484375

assert n == 15
assert median_ci == (2.0, 6.0)
assert np.isclose(coverage_continuous, 0.96484375)
~~~

### 5.3. Các giả định không thể bỏ qua

1. **Độc lập theo đơn vị lấy mẫu.** Trong bộ mẫu, mỗi đơn thuộc một người khác nhau, nên minh họa iid theo người có thể được xem là ứng viên. Nếu dữ liệu thực có nhiều đơn từ một người, cùng chi nhánh hoặc theo chuỗi thời gian, phải xem lại thiết kế.
2. **Lấy mẫu từ đúng quần thể mục tiêu.** Nếu chỉ có đơn đã hoàn tất và biết thời lượng, CI này không tự ước lượng median của **mọi đơn đang được đặt**.
3. **Phân phối liên tục để dùng chính xác công thức bao phủ.** Ngày thuê trong ví dụ là số nguyên có nhiều giá trị trùng. Với dữ liệu rời rạc/ties, công thức nhị thức liên tục trên **không còn là bao phủ chính xác từng trường hợp**; cần xác định median của phân phối rời rạc và dùng phương pháp thích hợp. Khoảng [2,6] có ích để học cách dựng, nhưng **không quảng bá nó là một CI 96,48% đã hiệu chuẩn chính xác cho mọi phân phối ngày thuê rời rạc**.
4. **Không phải khoảng dự đoán đơn mới.** CI cho median khác với khoảng chứa thời lượng của một đơn thuê tương lai.

Một trường hợp cực đoan: tất cả thời lượng đều bằng 3 ngày. Các thống kê thứ tự trùng nhau; khoảng có thể có **độ rộng bằng 0** dù công thức dựa trên mô hình liên tục không thể áp dụng nguyên xi. Không dùng “độ rộng 0” làm khẳng định hoàn toàn không còn bất định.

## 6. Khoảng tin cậy cho quantile tổng quát bằng thống kê thứ tự

### 6.1. Công thức bao phủ dưới giả định liên tục iid

Với phân vị quần thể `θ_q = Q_q` của phân phối liên tục và `B` là số quan sát nằm **dưới** `θ_q`:

\[
B\sim\operatorname{Binomial}(n,q).
\]

Một khoảng hai phía lấy từ các thống kê thứ tự `[X_(l),X_(u)]`, với `1≤l<u≤n`, có bao phủ:

\[
P\bigl(X_{(l)}\le\theta_q\le X_{(u)}\bigr)
=
P(l\le B\le u-1)
=
\sum_{j=l}^{u-1}\binom{n}{j}q^j(1-q)^{n-j}.
\]

Muốn CI mức 95%, cần chọn `l,u` sao cho tổng này ≥0.95. Khoảng từ các quan sát thực không nhất thiết **ngắn nhất**, vì lựa chọn thứ tự và độ bất đối xứng còn tùy mục tiêu. Đặc biệt ở các phân vị cao, khoảng có thể rất rộng hoặc không đạt được mức bao phủ mong muốn chỉ với dữ liệu trong khoảng min/max.

### 6.2. Ví dụ Q75 với n=15

Với `q=0.75`, một cặp thứ tự hợp lệ là `l=8`, `u=15`:

\[
P(8\le B\le14),
\quad B\sim\operatorname{Binomial}(15,0.75),
\]

xấp xỉ **96,93%** dưới mô hình liên tục iid.

Dãy mẫu có:

- `X_(8) = 3` ngày.
- `X_(15) = 30` ngày.

Khoảng thứ tự `[3,30]` ngày rất rộng, dù **ước lượng điểm Q75 = 5,5 ngày**. Đây là minh họa quan trọng: **phân vị mẫu có thể tính được tới chữ số thập phân nhưng CI hợp lệ vẫn rất rộng với n nhỏ**.

~~~python
q = .75
l, u = 8, 15

coverage_q75 = (
    binom.cdf(u - 1, 15, q)
    - binom.cdf(l - 1, 15, q)
)
ci_q75 = (sorted_days[l - 1], sorted_days[u - 1])

print("Q75 điểm:", observed_days.quantile(q))  # 5.5
print("Q75 khoảng thứ tự:", ci_q75)             # (3.0, 30.0)
print("Bao phủ liên tục iid:", coverage_q75)    # ≈ 0.96934

assert np.isclose(coverage_q75, 0.9693367006257176)
~~~

### 6.3. Vì sao P90 đặc biệt khó với mẫu n=15?

Với phân phối liên tục có phân vị `θ_0.90`, xác suất **tất cả 15 quan sát nằm dưới phân vị quần thể P90** là:

\[
P\bigl(X_{(15)}<\theta_{0.90}\bigr)=(0.90)^{15}
\approx20.59\%.
\]

Do đó ngay cả **giới hạn trên bằng giá trị lớn nhất của mẫu** cũng chỉ đạt xác suất nằm **trên hoặc bằng** P90 của quần thể xấp xỉ:

\[
1-(0.90)^{15}\approx\boxed{79.41\%}.
\]

Vì vậy **không thể dựng CI hai phía 95% có hai đầu đều là các giá trị nằm trong [min mẫu, max mẫu]** cho P90 với n=15 chỉ bằng thống kê thứ tự và không thêm giả định. Đây là hạn chế thông tin của mẫu nhỏ, **không phải lỗi thư viện**.

~~~python
prob_sample_max_below_true_p90 = .90 ** 15

print(prob_sample_max_below_true_p90)   # ≈ 0.20589
print(1 - prob_sample_max_below_true_p90)
# ≈ 0.79411
~~~

Nếu thực sự cần bảo đảm về **P90/P95**, phải tăng độ phủ mẫu và xem cách lấy mẫu theo nhóm, hoặc chấp nhận mô hình hóa đuôi với **giả định có thể kiểm tra**. Bootstrap thông thường **không tự tạo thông tin đuôi chưa từng được quan sát**.

## 7. Bootstrap cho median và quantile

**Bootstrap không tham số** ước lượng độ biến thiên của thống kê bằng cách **lấy mẫu lại có hoàn lại** từ những quan sát đã có. Với mẫu iid, mỗi lượt bootstrap có cùng cỡ `n` như mẫu gốc; tính lại median/quantile rồi xem phân phối của các ước lượng qua nhiều lượt.

### 7.1. Quy trình percentile bootstrap

1. Xác định đúng **đơn vị độc lập cần resample**. Trong phần thời lượng minh họa, có một đơn trên mỗi người đã chuyển đổi.
2. Từ `n=15` thời lượng, lấy ngẫu nhiên **15 giá trị có hoàn lại** cho một mẫu bootstrap.
3. Tính median và P90 trên mẫu đó.
4. Lặp lại, ví dụ **10.000 lần**, với seed để thuận tiện tái lập.
5. Lấy phân vị **2,5% và 97,5%** của các ước lượng bootstrap thành **percentile CI 95% gần đúng**.

~~~python
days_array = observed_days.to_numpy(dtype="float64")
rng_quantile = np.random.default_rng(2026)

B = 10_000
bootstrap_indices = rng_quantile.integers(
    low=0,
    high=len(days_array),
    size=(B, len(days_array)),
)
bootstrap_samples = days_array[bootstrap_indices]

bootstrap_medians = np.median(
    bootstrap_samples, axis=1
)
bootstrap_p90s = np.quantile(
    bootstrap_samples, 0.90, axis=1,
    method="linear",
)

median_percentile_ci = np.quantile(
    bootstrap_medians, [.025, .975]
)
p90_percentile_ci = np.quantile(
    bootstrap_p90s, [.025, .975]
)

print("Median điểm:", np.median(days_array))     # 3.0
print("Median percentile CI:", median_percentile_ci)
print("P90 điểm:", np.quantile(days_array, .90))
print("P90 percentile CI:", p90_percentile_ci)
~~~

Không ép kết quả bootstrap phải giống khoảng **thứ tự [2,6]**: đây là **hai phương pháp khác nhau**, có mức bao phủ khác nhau tùy phân phối, độ rời rạc và cỡ mẫu.

### 7.2. Vì sao percentile bootstrap không “đúng tự động”?

Bootstrap giả định **phân phối thực nghiệm của mẫu** là xấp xỉ hợp lý cho quá trình lấy mẫu. Với n nhỏ, phân vị rời rạc, nhiều ties hoặc phần đuôi gần như không có quan sát, xấp xỉ có thể kém:

- **Median:** khi nhiều giá trị bằng nhau, phân phối bootstrap có thể chứa nhiều bước nhảy và khoảng không ổn định.
- **P90/P95:** bootstrap chỉ chọn lại những giá trị **đã thấy**. Mẫu có tối đa 30 ngày, nên không cho biết những hợp đồng 45 hoặc 60 ngày chưa từng xuất hiện trong mẫu có khả năng bao nhiêu.
- **Mẫu thuận tiện:** lặp lại các quan sát thiên lệch không chữa thiên lệch đại diện.
- **Cấu trúc phụ thuộc:** resample từng dòng khi một người có nhiều đơn sẽ phá tương quan trong người và có thể báo CI quá hẹp.

Ngoài percentile còn có **basic bootstrap, BCa** và các phương pháp được thiết kế riêng cho quantile. **BCa không phải nút sửa tự động** khi mẫu rất nhỏ, phân vị nằm ở đuôi hoặc ước lượng rời rạc không trơn; các bước tính gia tốc có thể không ổn định.

### 7.3. Khi nào cần bootstrap theo cụm hoặc phân tầng?

- Nếu **mỗi người dùng có nhiều đơn**, đơn vị lấy mẫu độc lập có thể là **người dùng**, nên resample **người**, mang theo toàn bộ đơn của họ.
- Nếu mẫu là **nhiều cửa hàng** và các đơn cùng cửa hàng tương quan, có thể resample **cửa hàng** khi phù hợp với cách cửa hàng được lấy mẫu.
- Nếu chọn mẫu theo **tầng (strata)** với số lượng cố định trong mỗi tầng, resample trong từng tầng và tính lại chỉ số với đúng trọng số.
- Với dữ liệu **chuỗi thời gian** có tự tương quan, có thể cần block bootstrap hoặc mô hình thời gian; lấy ngẫu nhiên từng ngày có thể phá cấu trúc.

**Bootstrap phải mô phỏng cách mẫu được sinh ra**, không chỉ là một lệnh lấy mẫu ngẫu nhiên từ tất cả dòng.

## 8. “Tỷ lệ” không chỉ có một định nghĩa

Cùng từ **conversion rate** nhưng người phân tích có thể muốn một trong nhiều estimand:

| Câu hỏi | Tử số | Mẫu số | Kết quả trong dữ liệu |
|---|---|---|---:|
| **Tỷ lệ người dùng** có ít nhất một lượt chuyển đổi | 15 người | 20 người | **75,00%** |
| **Tỷ lệ lượt chuyển đổi** | 15 lượt chuyển đổi | 51 lượt đủ điều kiện | **29,41%** |
| **Trung bình tỷ lệ chuyển đổi của từng người** | Trung bình của `converted_sessions / eligible_sessions` theo người | 20 người, mỗi người trọng số ngang nhau | **45,00%** |
| **Tỷ lệ lượt chuyển đổi app** | 8 lượt chuyển đổi | 17 lượt app | **47,06%** |
| **Tỷ lệ lượt chuyển đổi web** | 7 lượt chuyển đổi | 34 lượt web | **20,59%** |

Các con số **không mâu thuẫn**. Chúng đo những khái niệm khác nhau vì **mẫu số và trọng số** khác nhau.

### 8.1. Tỷ số hai tổng khác trung bình của các tỷ số

Gọi `C_i` là số lượt chuyển đổi của người `i`, `S_i` là số lượt đủ điều kiện (`S_i>0`).

**Tỷ lệ theo lượt:**

\[
\widehat R_{\mathrm{sessions}}
=\frac{\sum_{i=1}^{20} C_i}{\sum_{i=1}^{20} S_i}
=\frac{15}{51}
\approx\boxed{29.41\%}.
\]

**Trung bình tỷ lệ của người dùng:**

\[
\widehat R_{\mathrm{user\ mean}}
=\frac{1}{20}\sum_{i=1}^{20}\frac{C_i}{S_i}
=\boxed{45.00\%}.
\]

Tỷ số đầu cho **người dùng có nhiều lượt** trọng số nhiều hơn, vì đóng góp nhiều lượt vào mẫu số. Trung bình tỷ lệ theo người cho mỗi người **trọng số bằng nhau**, bất kể họ có một hay năm lượt. Chọn theo câu hỏi:

- “Trong một lượt đủ điều kiện, khả năng có chuyển đổi là bao nhiêu?” → tỷ lệ theo lượt, sau khi xác định attribution và điều kiện lấy mẫu.
- “Một người dùng điển hình có tỷ lệ chuyển đổi các lượt của mình bao nhiêu?” → trung bình tỷ lệ theo người, nhưng phải giải thích những người có rất ít lượt có ước lượng cá nhân nhiễu.
- “Bao nhiêu người từng chuyển đổi?” → tỷ lệ người có ít nhất một lượt chuyển đổi.

~~~python
df["any_conversion"] = df["converted_sessions"].gt(0)

user_conversion_rate = df["any_conversion"].mean()
session_conversion_rate = (
    df["converted_sessions"].sum()
    / df["eligible_sessions"].sum()
)
mean_user_rate = (
    df["converted_sessions"] / df["eligible_sessions"]
).mean()

print(user_conversion_rate)     # 0.75
print(session_conversion_rate)  # ≈ 0.29411765
print(mean_user_rate)           # 0.45

assert np.isclose(float(user_conversion_rate), .75)
assert np.isclose(float(session_conversion_rate), 15 / 51)
assert np.isclose(float(mean_user_rate), .45)
~~~

**Không gọi `15/51` là xác suất chuyển đổi ở “một người ngẫu nhiên”**. Nó tương ứng với **một lượt được chọn theo đơn vị lượt** trong quần thể được xác định, với các giả định lấy mẫu/exposure và cách gắn chuyển đổi.

### 8.2. Quy tắc xác định tỷ lệ phải có trước khi dựng CI

Một tỷ lệ cần công bố tối thiểu:

1. **Tử số:** điều kiện nào được coi là chuyển đổi, trạng thái nào loại?
2. **Mẫu số:** ai/lượt nào đủ điều kiện, có trùng hay chưa trưởng thành không?
3. **Khung thời gian:** 24 giờ sau lượt, kỳ ngày tạo hay kỳ thanh toán?
4. **Khóa và attribution:** một chuyển đổi có thể gắn với bao nhiêu lượt?
5. **Nhóm và trọng số:** app/web, thị trường, ngày, chính sách lấy mẫu.
6. **Xử lý mẫu số 0, missing, dữ liệu đến trễ và khả năng xuất hiện nhiều đơn/lượt.**

Nếu một lượt có thể tạo **nhiều đơn**, `bookings/sessions` có thể **lớn hơn 1** và là **số đơn trên mỗi lượt**, không còn là xác suất Bernoulli. Trong ví dụ này `converted_sessions≤eligible_sessions` được kiểm tra và mỗi lượt chỉ được đếm chuyển đổi **một lần**.

## 9. CI cho tỷ lệ người dùng: Wilson khi đơn vị là người

Với **20 người dùng độc lập** được lấy mẫu theo cơ chế thích hợp, `Y_i=1` nếu người có chuyển đổi và `0` nếu không. Nếu mỗi người có cùng xác suất chuyển đổi `p`, một mô hình Bernoulli/binomial có thể dùng để ước lượng `p`.

Ở ví dụ: `x=15`, `n=20`, `p_hat=0.75`. **Khoảng Wilson hai phía 95%** là lựa chọn thường ổn định hơn khoảng Wald đơn giản khi `n` nhỏ hoặc tỷ lệ gần biên.

Đặt `z` là phân vị chuẩn tương ứng độ tin cậy (gần 1,96), `\hat p=x/n`:

\[
\mathrm{center}
=\frac{\hat p+z^2/(2n)}{1+z^2/n},
\]

\[
\mathrm{halfwidth}
=\frac{z}{1+z^2/n}
\sqrt{\frac{\hat p(1-\hat p)}{n}+\frac{z^2}{4n^2}}.
\]

Khoảng là `[center−halfwidth, center+halfwidth]`.

~~~python
x_users = int(df["any_conversion"].sum())
n_users = len(df)
p_hat_users = x_users / n_users

z = norm.ppf(.975)
denom = 1 + z**2 / n_users
center = (
    p_hat_users + z**2 / (2*n_users)
) / denom
halfwidth = (
    z / denom *
    np.sqrt(
        p_hat_users * (1-p_hat_users) / n_users
        + z**2 / (4*n_users**2)
    )
)
wilson_user_ci = (center - halfwidth, center + halfwidth)

print("Tỷ lệ người:", p_hat_users)  # 0.75
print("Wilson 95%:", wilson_user_ci)
# Xấp xỉ (0.531, 0.888)
~~~

**Diễn giải:** nếu cơ chế lấy người vào mẫu thực sự tương đương mô hình Bernoulli độc lập, khoảng Wilson 95% là khoảng tin cậy cho **xác suất một người thuộc tổng thể mục tiêu có ít nhất một chuyển đổi**. Nó **không** là khoảng cho tỷ lệ lượt `15/51`, cũng **không tự đúng** khi mẫu được lấy phân tầng với trọng số không đều.

Nếu người trong mẫu có xác suất chuyển đổi khác nhau hoặc mẫu có cụm/trọng số, cần phương pháp **design-aware** hoặc mô hình phù hợp. “20 người” không đủ để khẳng định điều kiện iid đã đúng.

## 10. CI cho tỷ số hai tổng: **ratio estimator** và phương pháp delta

Tỷ lệ theo lượt `15/51` là một **tỷ số**:

\[
\widehat R=\frac{\bar C}{\bar S}
=\frac{\sum_i C_i}{\sum_i S_i}.
\]

Ở đây dữ liệu được lấy theo **người dùng**, còn mỗi người đóng góp số lượt `S_i` khác nhau. Trong cùng người, các lượt có thể phụ thuộc nhau. Vì vậy **không được mặc định** lấy `15` thành công trong `51` lượt làm `51` thử Bernoulli độc lập rồi dùng công thức Wilson theo lượt.

### 10.1. Phương pháp delta cho tỷ số

Giả sử tạm thời **20 người dùng là các đơn vị iid**, cặp `(C_i,S_i)` của mỗi người quan sát đầy đủ, `E[S_i]>0`, có phương sai hữu hạn và cỡ mẫu đủ cho xấp xỉ.

Đặt:

\[
R=\frac{E[C_i]}{E[S_i]},\qquad
\widehat R=\frac{\bar C}{\bar S}.
\]

Một phép xấp xỉ sai số chuẩn dùng phần dư:

\[
z_i=C_i-\widehat R S_i.
\]

Với phương sai mẫu:

\[
s_z^2=\frac{1}{n-1}\sum_{i=1}^{n}(z_i-\bar z)^2
\]

và `\bar z=0` về đại số khi mẫu số dương, sai số chuẩn gần đúng:

\[
\boxed{
\widehat{\mathrm{SE}}_{\mathrm{delta}}(\widehat R)
=\frac{\sqrt{s_z^2/n}}{\bar S}.
}
\]

Công thức này tính ảnh hưởng chung của **tử số và mẫu số**, bao gồm sự phụ thuộc/covariance giữa `C_i` và `S_i` **trong một người**. Nếu định nghĩa đơn vị lấy mẫu là **người**, các cặp được coi độc lập **giữa người**, không coi 51 lượt độc lập.

### 10.2. Đối soát bằng Python

~~~python
c = df["converted_sessions"].to_numpy(dtype="float64")
s = df["eligible_sessions"].to_numpy(dtype="float64")

ratio = c.sum() / s.sum()
residual = c - ratio * s

n = len(df)
s2_residual = residual.var(ddof=1)
se_delta = np.sqrt(s2_residual / n) / s.mean()

zcrit = norm.ppf(.975)
delta_ci = (
    ratio - zcrit * se_delta,
    ratio + zcrit * se_delta,
)

print("Ratio:", ratio)                # 15/51 ≈ 0.29412
print("SE delta:", se_delta)          # ≈ 0.06449
print("CI Wald-delta gần đúng:", delta_ci)
# ≈ (0.1677, 0.4205) hay 16.77%–42.05%

assert np.isclose(ratio, 15/51)
assert np.isclose(se_delta, 0.06449073469177118)
~~~

Đây là **minh họa xấp xỉ khi giả sử người được lấy mẫu iid**, **không phải CI thiết kế lấy mẫu chính thức** cho bảng giả định có trọng số phân tầng ở mục 12. Nếu cỡ mẫu hiệu dụng nhỏ, nhiều người có số lượt rất lớn hoặc tỷ lệ gần 0/1, khoảng **Wald-delta có thể lệch bao phủ, thậm chí cho cận ngoài [0,1]**.

### 10.3. Khi mẫu số là số ngẫu nhiên

Nếu một người có 1 lượt và một người có 100 lượt, mẫu số `S_i` không cố định giữa các mẫu người. Gọi `15/51` là tỷ lệ nhị thức với mẫu số `51` cố định sẽ bỏ qua **độ biến thiên của exposure và cấu trúc lấy người**.

Trong trường hợp phức tạp hơn, khi mẫu số trung bình `E[S_i]` **gần 0**, phân phối tỷ số có thể bất ổn và xấp xỉ delta/Wald không phù hợp. Phương pháp **Fieller** cho tỷ số trung bình, mô hình thích hợp hoặc khoảng dựa trên thiết kế có thể cần thiết; một CI hợp lệ đôi khi **không bị chặn hai phía**. Không ép CI về một đoạn gọn gàng bằng cách “cắt” kết quả mà không giải thích.

Với tỷ lệ lượt **bị chặn trong [0,1]** do định nghĩa tử ≤ mẫu, vẫn cần mô hình bảo đảm cận phù hợp và kiểm tra số quan sát; việc chặn hậu kỳ không tự khắc phục sai bao phủ.

## 11. Bootstrap theo **người dùng** cho tỷ lệ lượt

Trong bộ dữ liệu này, nếu **người dùng là đơn vị được lấy mẫu độc lập**, bootstrap hợp lý là lấy **20 người có hoàn lại**, mang theo **cả số lượt đủ điều kiện và số lượt chuyển đổi của người đó**, rồi tính lại `sum(C)/sum(S)`.

**Không** biến mỗi lượt thành một dòng độc lập để bootstrap nếu mục tiêu suy luận sử dụng mẫu người: cùng người có thể đóng góp nhiều lượt tương quan.

~~~python
rng_ratio = np.random.default_rng(2027)
B = 10_000
n_users = len(df)

# Mỗi dòng chỉ xuất hiện nguyên cặp (C_i, S_i) trong một lần resample.
indices = rng_ratio.integers(
    0, n_users, size=(B, n_users)
)

num_boot = c[indices].sum(axis=1)
den_boot = s[indices].sum(axis=1)

# Ở dữ liệu ví dụ, mỗi người có ít nhất một lượt nên mọi mẫu số >0.
assert (den_boot > 0).all()

ratio_boot = num_boot / den_boot
cluster_bootstrap_ci = np.quantile(
    ratio_boot, [.025, .975]
)

print("Ratio mẫu:", ratio)
print("Percentile bootstrap theo người, 95%:",
      cluster_bootstrap_ci)
~~~

Bootstrap theo người **giữ phụ thuộc trong người**, nhưng vẫn giả định đơn vị người được lấy mẫu phù hợp và các cụm người có cấu trúc đại diện cho mục tiêu. Nếu mẫu được lấy theo **chi nhánh**, cùng chi nhánh có thể tương quan; resample người chưa chắc đủ. Nếu số cụm nhỏ, phân phối bootstrap cũng có thể kém tin cậy.

**Không sử dụng cùng một công thức CI cho mọi chỉ số:** tỷ lệ người 15/20 có thể dùng Wilson khi giả định Bernoulli iid phù hợp; tỷ lệ lượt 15/51 lấy theo người cần phương pháp cặp/cụm; tỷ lệ có trọng số phức tạp cần xét cả thiết kế.

## 12. Tỷ lệ có trọng số và thiết kế lấy mẫu phức tạp

### 12.1. Vì sao cần trọng số?

Giả sử **đây là một tình huống thiết kế riêng trên chính bảng minh họa**: ta biết quy trình lấy người vào mẫu có xác suất:

- Người thuộc **app** được lấy với xác suất **1/3**, nên trọng số thiết kế nghịch xác suất là **3**.
- Người thuộc **web** được lấy với xác suất **1**, nên trọng số thiết kế là **1**.

Những xác suất này chỉ là **giả định để minh họa phép tính**, không được suy ra từ việc mẫu có 10 app và 10 web. Trong dữ liệu thực, trọng số phải đến từ **khung chọn mẫu, cơ chế lấy mẫu và bước điều chỉnh được phê duyệt**, không tự đặt để làm KPI “đẹp hơn”.

### 12.2. Tỷ số hai tổng có trọng số

Đặt `w_i` là trọng số của **người**:

\[
\widehat R_w
=\frac{\sum_i w_i C_i}{\sum_i w_i S_i}.
\]

Trong bảng:

| channel | Số người mẫu | Lượt `S` | Chuyển đổi `C` | Trọng số `w` | `wS` | `wC` |
|---|---:|---:|---:|---:|---:|---:|
| app | 10 | 17 | 8 | **3** | **51** | **24** |
| web | 10 | 34 | 7 | **1** | **34** | **7** |
| **Tổng** | 20 | 51 | 15 | | **85** | **31** |

Do đó:

\[
\widehat R_w=\frac{31}{85}\approx\boxed{36.47\%}.
\]

Trong khi tỷ lệ không trọng số là `15/51≈29.41%`.

~~~python
df["design_weight"] = np.where(
    df["channel"].eq("app"), 3.0, 1.0
)

weighted_num = (
    df["design_weight"] * df["converted_sessions"]
).sum()
weighted_den = (
    df["design_weight"] * df["eligible_sessions"]
).sum()

weighted_rate = weighted_num / weighted_den

print(weighted_num, weighted_den)  # 31.0, 85.0
print(weighted_rate)              # ≈ 0.36470588

assert np.isclose(weighted_num, 31)
assert np.isclose(weighted_den, 85)
assert np.isclose(weighted_rate, 31/85)
~~~

**Điều quan trọng:** `weighted_rate` là **tỷ số của hai tổng có trọng số**, không phải `mean(C_i/S_i)`, cũng không phải **trung bình đơn giản** của tỷ lệ app và tỷ lệ web.

### 12.3. Các tỷ lệ theo nhóm và sai lầm trung bình nhóm

~~~python
by_channel = df.groupby("channel").agg(
    people=("user_id", "size"),
    sessions=("eligible_sessions", "sum"),
    conversions=("converted_sessions", "sum"),
)
by_channel["rate"] = (
    by_channel["conversions"] / by_channel["sessions"]
)

print(by_channel)
# app: 8/17 ≈ 47.06%
# web: 7/34 ≈ 20.59%

equal_channel_average = by_channel["rate"].mean()
print(equal_channel_average)  # ≈ 33.82%

assert np.isclose(equal_channel_average, 0.3382352941176471)
assert not np.isclose(equal_channel_average, weighted_rate)
~~~

Trung bình tỷ lệ **hai kênh với trọng số 50/50** bằng khoảng **33,82%**, khác tỷ lệ có trọng số thiết kế `31/85≈36,47%`. Khác biệt đến từ **đại lượng được cân trọng số**, không phải thiếu dấu làm tròn.

Trong dữ liệu khảo sát thực, cần phân biệt:

- **Trọng số người dùng**: phản ánh xác suất một người thuộc mẫu.
- **Trọng số lượt**: cách một lượt được chọn hoặc được quy đổi về tổng thể lượt.
- **Trọng số hiệu chỉnh/calibration**: điều chỉnh về tổng biên đã biết, có thể ảnh hưởng phương sai.
- **Trọng số mô hình**: không phải lúc nào cũng có cùng ý nghĩa với trọng số khảo sát.

Nếu trọng số gắn với người được dùng để tính tổng các lượt của họ, cách suy luận phải phù hợp với cơ chế **lấy người trước rồi quan sát lượt**.

### 12.4. CI cho tỷ lệ có trọng số không thể dùng Wilson thô

Không đưa `weighted_num=31` và `weighted_den=85` vào công thức Wilson như thể có **85 lượt Bernoulli độc lập**. Hai tổng có trọng số là **số quy đổi**, không phải 85 phép thử độc lập được quan sát.

Trong thiết kế xác suất thật có thể cần:

- **Phân tầng** và đơn vị lấy mẫu sơ cấp (PSU).
- Trọng số thiết kế, điều chỉnh không phản hồi, hiệu chỉnh biên.
- Phương sai ước lượng bằng **Taylor linearization** có thiết kế, **replicate weights**, jackknife, BRR hoặc bootstrap theo thiết kế.
- Số **PSU và bậc tự do thiết kế**, không chỉ tổng số dòng.
- Xử lý trường hợp nhóm rất ít PSU và trọng số cực lớn.

Ví dụ về tỷ lệ trọng số ở đây chỉ cung cấp **ước lượng điểm**; bài **không công bố CI thiết kế lấy mẫu** vì không có thông tin đầy đủ về đơn vị chọn mẫu, cơ chế rút mẫu liên hợp hoặc phương pháp điều chỉnh trọng số. Đó là giới hạn trung thực, không phải thiếu một lệnh pandas.

## 13. Weighted median và weighted quantile

Nếu dữ liệu **thời lượng của các đơn** cũng xuất phát từ một thiết kế lấy mẫu người không đều, median/quantile không trọng số trên 15 đơn có thể không tương ứng với median/quantile của các đơn trong quần thể mục tiêu.

Với thời lượng `x_i` và trọng số dương `w_i` của đơn hợp lệ, hàm phân phối thực nghiệm có trọng số là:

\[
\widehat F_w(t)
=\frac{\sum_i w_i\,\mathbf{1}(x_i\le t)}
       {\sum_i w_i}.
\]

Một định nghĩa phân vị có trọng số là:

\[
\widehat Q_{q,w}
=\inf\{t:\widehat F_w(t)\ge q\}.
\]

Khác với nội suy tuyến tính của `Series.quantile()`, định nghĩa này là **nghịch đảo của CDF có trọng số** và thường trả về **một giá trị đã quan sát**. Vì vậy, nếu so kết quả giữa hai phương pháp, phải phân biệt **hiệu ứng trọng số** và **hiệu ứng định nghĩa phân vị**.

~~~python
def weighted_inverse_cdf_quantile(values, weights, q):
    """Weighted empirical inverse CDF, không nội suy."""
    if not 0 < q < 1:
        raise ValueError("q phải nằm giữa 0 và 1")

    v = np.asarray(values, dtype="float64")
    w = np.asarray(weights, dtype="float64")

    if len(v) == 0 or len(v) != len(w):
        raise ValueError("Giá trị và trọng số phải cùng độ dài, không rỗng")
    if (not np.isfinite(v).all()
        or not np.isfinite(w).all()
        or (w <= 0).any()):
        raise ValueError("Cần giá trị hữu hạn, trọng số dương")

    order = np.argsort(v, kind="stable")
    sorted_v = v[order]
    sorted_w = w[order]
    cumulative = np.cumsum(sorted_w) / sorted_w.sum()
    return sorted_v[np.searchsorted(cumulative, q, side="left")]


converted_rows = df["rental_days"].notna()
weighted_days = df.loc[converted_rows, "rental_days"]
weighted_w = df.loc[converted_rows, "design_weight"]

q50_weighted = weighted_inverse_cdf_quantile(
    weighted_days, weighted_w, .5
)
q75_weighted = weighted_inverse_cdf_quantile(
    weighted_days, weighted_w, .75
)

print(q50_weighted)  # 3.0
print(q75_weighted)  # 6.0
~~~

Trong ví dụ, weighted median theo nghịch đảo CDF là **3 ngày**, weighted Q75 là **6 ngày**. Kết quả này **không cùng định nghĩa nội suy** với Q75 không trọng số `5.5` của `Series.quantile()`.

**CI cho weighted quantile** cần tính đến trọng số **và thiết kế lấy mẫu**. Không thể đơn giản dùng khoảng order-statistic iid đã học ở mục 5 sau khi gắn trọng số, vì thứ tự thống kê không còn là mẫu iid cùng xác suất như công thức nhị thức giả định.

## 14. Tỷ số giữa các tỷ lệ: chênh lệch, relative lift và risk ratio

Khi so app và web từ bảng mẫu:

\[
\widehat p_{\mathrm{app}}=\frac{8}{17}\approx47.06\%,
\qquad
\widehat p_{\mathrm{web}}=\frac{7}{34}\approx20.59\%.
\]

**Chênh lệch tuyệt đối (risk difference theo lượt):**

\[
\widehat p_{\mathrm{app}}-\widehat p_{\mathrm{web}}
\approx\boxed{26.47\ \text{điểm phần trăm}}.
\]

**Tỷ số hai tỷ lệ (risk ratio theo lượt):**

\[
\frac{\widehat p_{\mathrm{app}}}{\widehat p_{\mathrm{web}}}
=\frac{8/17}{7/34}
\approx\boxed{2.29}.
\]

**Relative lift so với web:**

\[
\frac{\widehat p_{\mathrm{app}}-\widehat p_{\mathrm{web}}}
{\widehat p_{\mathrm{web}}}
\approx\boxed{128.57\%}.
\]

Ba đại lượng kể ba câu chuyện khác nhau. Không gọi tăng **26,47 điểm phần trăm** là tăng **26,47% tương đối**.

~~~python
p_app = float(by_channel.loc["app", "rate"])
p_web = float(by_channel.loc["web", "rate"])

absolute_pp = 100 * (p_app - p_web)
relative_risk = p_app / p_web
relative_lift_pct = 100 * (relative_risk - 1)

print(round(absolute_pp, 2))       # 26.47 điểm %
print(round(relative_risk, 2))     # 2.29 lần
print(round(relative_lift_pct, 2)) # 128.57%
~~~

### 14.1. CI cho tỷ số hai tỷ lệ phức tạp cần lưu ý điều gì?

- Tỷ số **không xác định** nếu tỷ lệ nhóm chuẩn bằng 0, và gần như bất ổn khi tỷ lệ mẫu nhóm chuẩn quá nhỏ.
- `p_app` và `p_web` có thể **tương quan** nếu một người có lượt ở cả hai kênh, nhóm bị chồng hoặc thiết kế lấy mẫu tạo phụ thuộc.
- CI cho **hiệu tuyệt đối**, **tỷ số** và **relative lift** là **các khoảng cho các estimand khác nhau**, không thể lấy hai CI riêng rồi tùy ý chia cận dưới/cận trên.
- Có thể cân nhắc biến đổi **log risk ratio**, delta method với covariance đầy đủ, bootstrap theo cụm, hoặc mô hình hồi quy/khảo sát theo thiết kế phù hợp.

Trong ví dụ, **app/web không được phân ngẫu nhiên**. Tỷ số 2,29 là **mô tả của mẫu**, không chứng minh dùng app làm một người có xác suất chuyển đổi cao gấp 2,29 lần. Người dùng app và web có thể khác thời gian, thiết bị, nhu cầu, nguồn traffic hoặc điều kiện giá.

## 15. Các trường hợp dễ làm CI sai

### 15.1. Dữ liệu thiếu và thiên lệch chọn mẫu

Trong bộ mẫu, 5 người không chuyển đổi có `rental_days=NA` vì **không có đơn**. Đây là **không áp dụng do định nghĩa**, không giống **đơn đã thuê nhưng thời lượng bị mất log**.

Nếu muốn median thời lượng của đơn, bỏ 5 giá trị này là phù hợp với **quần thể các đơn đã chuyển đổi trong ví dụ**. Nhưng nếu 5 đơn thực sự đã chuyển đổi mà **chưa hoàn tất** và thời lượng chưa quan sát được, bỏ chúng có thể gây **thiên lệch do kiểm duyệt**, đặc biệt nếu đơn dài hạn hoàn tất trễ. Khi đó cần xem phương pháp **phân tích thời gian đến sự kiện** hoặc xử lý kiểm duyệt, không chỉ `dropna()`.

### 15.2. Tỷ lệ chưa đủ thời gian theo dõi

Nếu định nghĩa “lượt chuyển đổi trong 24 giờ”, một lượt mới xảy ra 2 giờ trước khi chốt dữ liệu **chưa phải thất bại**. Cần đánh dấu **chưa trưởng thành** hoặc chỉ dùng cohort đã đủ cửa sổ quan sát. Khi tính CI, kích thước mẫu thực sự là các đơn vị có **kết quả xác định** theo quy tắc đã nêu, không tự biến missing thành 0.

### 15.3. Trọng số cực lớn và effective sample size

Một mẫu 1.000 người có thể chỉ chứa một số ít người với trọng số rất lớn. Mức bất định của ước lượng có trọng số có thể lớn hơn mức dự báo từ `n=1000` giả định đều.

Với trọng số dương, một đại lượng mô tả độ tập trung trọng số thường dùng là:

\[
n_{\mathrm{eff,Kish}}
=\frac{(\sum_i w_i)^2}{\sum_i w_i^2}.
\]

Trong ví dụ 10 người có trọng số 3 và 10 người trọng số 1:

\[
n_{\mathrm{eff,Kish}}
=\frac{(10\cdot3+10\cdot1)^2}
{10\cdot3^2+10\cdot1^2}
=\frac{1600}{100}
=\boxed{16}.
\]

~~~python
w = df["design_weight"].to_numpy(dtype="float64")
kish_n_eff = w.sum()**2 / np.square(w).sum()

print(kish_n_eff)  # 16.0
~~~

**Kish effective n không phải kích thước mẫu độc lập thực sự khi có phân tầng/cụm**, và không thể cắm thẳng vào Wilson để tạo một CI thiết kế hợp lệ. Đây chỉ là **thước đo mô tả mức tập trung trọng số** dưới những điều kiện liên quan.

### 15.4. Mẫu số bằng 0 và tỷ số không bị chặn trong [0,1]

Nếu một nhóm không có `eligible_sessions`, tỷ lệ `conversions/sessions` **không xác định**, không phải 0%. Phải chỉ rõ trạng thái **không đủ exposure/không áp dụng**.

Nếu chỉ số là `số đơn / số người hoạt động`, một người có thể đặt nhiều đơn nên tỷ số có thể **lớn hơn 1**. Chỉ khi tử số đếm một tập con của mẫu số **trên cùng đơn vị nhị phân**, nó mới được diễn giải như xác suất hoặc phần trăm tối đa 100%.

### 15.5. Suy luận theo thời gian và nhân quả

Các lượt trong cùng ngày có thể tương quan vì một chiến dịch, lỗi sản phẩm hoặc đợt khuyến mãi. Ngày này còn có thể phụ thuộc ngày trước. **Bootstrap từng người** không đủ nếu dữ liệu có phụ thuộc mạnh giữa người trong cùng ngày hoặc cửa hàng; có thể cần resample theo **ngày, cụm gốc** hoặc phương pháp chuỗi thời gian.

CI cho app/web **không đo tác động nhân quả** của việc đổi kênh. Muốn đánh giá cải tiến giao diện, cần thiết kế thử nghiệm ngẫu nhiên hoặc phương pháp suy luận có giả định rõ, cùng quy tắc phân bổ và thời gian theo dõi.

## 16. Quy trình quyết định phương pháp CI

~~~mermaid
flowchart TD
    A["Xác định estimand, quần thể, thời gian"] --> B{"Thống kê cần CI là gì?"}
    B -- "Median/quantile" --> C{"Có mẫu iid liên tục phù hợp?"}
    C -- "Có" --> D["Order-statistic CI; bootstrap có chẩn đoán"]
    C -- "Không/được lấy có trọng số" --> E["Phương pháp quantile theo thiết kế; cluster/stratified bootstrap"]
    B -- "Tỷ lệ 0/1 theo người" --> F{"Người iid Bernoulli phù hợp?"}
    F -- "Có" --> G["Wilson hoặc exact binomial, báo n"]
    F -- "Không" --> H["Xử lý thiết kế, cụm, mô hình phù hợp"]
    B -- "Tỷ số hai tổng" --> I{"Đơn vị lấy mẫu là gì?"}
    I -- "Người/cụm iid" --> J["Delta theo cặp hoặc bootstrap theo cụm"]
    I -- "Phân tầng/trọng số" --> K["Taylor/replicate-weight CI theo thiết kế"]
    D --> L["Kiểm cỡ mẫu, coverage, tính đại diện"]
    E --> L
    G --> L
    H --> L
    J --> L
    K --> L
~~~

**Cách áp dụng:**

**Bước 1 — Chốt câu hỏi.** Ví dụ: “Median thời lượng của đơn hoàn tất từ những người đủ điều kiện trong tháng, tính theo ngày thuê được định nghĩa trong hợp đồng.”

**Bước 2 — Xác định dữ liệu.** Đơn nào hoàn tất, những đơn chưa kết thúc được xử lý sao, một người có thể đóng góp bao nhiêu đơn?

**Bước 3 — Chọn thước đo và ước lượng điểm.** P50 khác P90; tỷ lệ theo người khác theo lượt. Thống nhất cách nội suy.

**Bước 4 — Xác định cách lấy mẫu và đơn vị độc lập.** Người, lượt, cửa hàng hay ngày; có trọng số/phân tầng/cụm không?

**Bước 5 — Dựng CI.** Dùng phương pháp phù hợp với cấu trúc, không mặc định một công thức chung.

**Bước 6 — Chẩn đoán.** Kiểm độ rộng, độ nhạy với điểm đuôi, phân vị cao khi n nhỏ, trọng số lớn, mẫu số gần 0, khả năng cận vượt miền hợp lệ.

**Bước 7 — Báo cáo trung thực.** Nêu point estimate, CI, mức tin cậy, n/PSU, phạm vi, quy tắc missing và các giới hạn **chưa được giải quyết**.

## 17. Cách trình bày kết quả cho người ra quyết định

Một bản tóm tắt tốt nên có:

| Chỉ số | Ước lượng điểm từ mẫu | Thông tin bất định / giới hạn |
|---|---:|---|
| **Median ngày thuê** trong 15 đơn đã có thời lượng | **3 ngày** | Order-statistic interval [2,6] có bao phủ liên tục iid danh nghĩa ≈96,48%; dữ liệu ngày nguyên/ties nên cần kiểm tra phương pháp khi suy luận |
| **P90 ngày thuê** trong 15 đơn | **7,6 ngày** theo linear quantile | n=15 quá ít cho CI hai phía 95% không tham số chỉ dựa vào min/max; điểm 30 ngày làm đuôi bất ổn |
| **Tỷ lệ người có chuyển đổi** | **15/20 = 75%** | Wilson khoảng **53,1%–88,8%** nếu người iid Bernoulli phù hợp |
| **Tỷ lệ lượt chuyển đổi không trọng số** | **15/51 ≈ 29,41%** | Delta CI xấp xỉ **16,77%–42,05%** chỉ dưới giả định lấy **20 người iid**, không phải 51 lượt iid |
| **Tỷ lệ lượt có trọng số thiết kế giả định** | **31/85 ≈ 36,47%** | **Không có CI thiết kế hợp lệ** khi chưa đặc tả đầy đủ PSU, strata, joint inclusion và xử lý trọng số |

**Không được chọn ngẫu nhiên một CI trên bảng rồi áp sang chỉ số khác**. Các estimand, giả định và mẫu số khác nhau.

### 17.1. Cách viết câu kết luận có trách nhiệm

Có thể viết:

> “Trong dữ liệu giả định, median thời lượng của 15 đơn có thời lượng là **3 ngày**, nhưng phân vị cao chịu ảnh hưởng mạnh của một đơn 30 ngày và cỡ mẫu nhỏ. Tỷ lệ có ít nhất một chuyển đổi theo người là **75%**, còn tỷ lệ theo lượt là **29,41%**, do mỗi người có số lượt khác nhau. Khoảng tin cậy cho tỷ lệ theo lượt cần tính theo đơn vị người, không giả định 51 lượt độc lập. Nếu suy rộng ra quần thể có thiết kế lấy mẫu khác nhau giữa app/web, cần dùng trọng số và phương sai theo thiết kế trước khi đưa ra quyết định.”

Không nên viết: “Chúng tôi chắc 95% rằng mọi khách thuê từ 2 đến 6 ngày”, “P90 chính xác là 7,6 ngày trong tương lai”, “app tăng chuyển đổi 2,29 lần so với web” hoặc “CI hẹp nên số liệu chắc đúng”. Những câu này đã thay đổi ý nghĩa thống kê hoặc đưa ra quan hệ nhân quả chưa được chứng minh.

## 18. Lỗi thường gặp và cách sửa

| Sai lầm | Hệ quả | Cách sửa |
|---|---|---|
| Coi median mẫu là median tổng thể đã biết | Bỏ qua độ bất định lấy mẫu | Báo n, CI và giả định |
| Dùng công thức `mean±1.96×SD` cho median | Nhầm độ phân tán dữ liệu với SE của ước lượng | Dùng order-statistic/quantile CI hoặc bootstrap phù hợp |
| Dùng order-statistic CI như thể quan sát rời rạc luôn liên tục | Mức bao phủ danh nghĩa có thể không đúng chính xác | Nêu giả định liên tục, kiểm tra ties và phương pháp khác |
| Báo P90/P95 từ rất ít đơn như kết luận chắc chắn | Ít thông tin về phần đuôi | Báo n, hạn chế suy rộng, thu thêm mẫu |
| Coi bootstrap luôn cho CI 95% đúng | Coverage kém ở đuôi, n nhỏ và ties | Chẩn đoán, cân nhắc order stats/mô hình phù hợp |
| Bootstrap các đơn khi cùng người có nhiều đơn | Phá tương quan trong người | Resample người/cụm đúng thiết kế |
| Coi đơn không chuyển đổi là thời lượng 0 | Thay “không áp dụng” thành 0 giả | Xác định quần thể đơn, giữ NA đúng nghĩa |
| Tính `mean(C/S)` nhưng đặt tên `sum(C)/sum(S)` | Hai cách lấy trọng số khác nhau | Ghi rõ estimand và mẫu số |
| Dùng Wilson với 51 lượt dù mẫu chọn theo 20 người | Giả định độc lập sai | Dùng delta/bootstrap theo người hoặc thiết kế |
| Dùng Wilson với tổng có trọng số giả định `31/85` | Xem trọng số là phép thử độc lập thật | Dùng phương sai theo thiết kế |
| Tự đặt trọng số theo tỷ lệ nhóm mong muốn | Làm méo quần thể đích | Lấy trọng số từ khung mẫu và quy trình duyệt |
| Trung bình hai tỷ lệ kênh không theo exposure | KPI tổng khác tỷ số hai tổng | Cộng tử/mẫu hoặc áp trọng số phù hợp |
| Chia khoảng CI của app cho khoảng CI của web | Không là CI hợp lệ cho ratio of rates | Dùng covariance/log-ratio/bootstrap phù hợp |
| Không kiểm mẫu số 0/gần 0 | Tỷ số vô nghĩa hoặc bất ổn | Có quy tắc undefined, đánh giá phương pháp |
| Trình bày `26.47 pp` thành `26.47%` | Nhầm chênh lệch tuyệt đối với relative lift | Tách điểm phần trăm và tăng tương đối |
| Lấy lượt chưa đủ 24 giờ làm thất bại | Hạ tỷ lệ giả tạo | Xác định cửa sổ theo dõi và cohort trưởng thành |
| CI hẹp nhưng mẫu lệch theo kênh/tuần | Có vẻ chính xác nhưng sai quần thể | Kiểm sampling frame, missing và trọng số |
| Tự kết luận app gây chuyển đổi cao hơn | Chỉ thấy tương quan | Thiết kế thử nghiệm/nhân quả phù hợp |
| Không ghi cách tính quantile giữa thư viện | P90/P95 khác nhau khi đổi công cụ | Ghi `method`, version và data contract |

## 19. Bài tập thực hành

### Đề bài

Sử dụng **đúng bộ dữ liệu giả định gồm 20 người ở mục 3**, không cần tệp ngoài. Các giả định trọng số nếu dùng phải lấy từ mục 12; không mặc định chúng mô tả một thiết kế khảo sát thực đã được kiểm định.

1. Phân biệt **median mẫu**, **median tổng thể**, **SD của ngày thuê** và **SE của ước lượng median**. CI 95% có nghĩa gì theo tần suất?
2. Tính `n`, median, Q1, Q3, P90 và P95 của 15 thời lượng theo nội suy tuyến tính. Vì sao P95 nhạy với đơn 30 ngày?
3. So `np.quantile(x,.90,method="linear")` với `method="inverted_cdf"`. Có thể có hai kết quả khác nhau mà đều đúng định nghĩa không?
4. Với `n=15`, dựng khoảng median `[X_(4),X_(12)]`, tính mức bao phủ theo công thức nhị thức liên tục iid và nêu giới hạn khi ngày thuê có ties.
5. Với Q75, kiểm tra độ bao phủ của khoảng `[X_(8),X_(15)]` và nêu vì sao khoảng có thể rất rộng.
6. Vì sao không thể có CI hai phía 95% chỉ nằm trong min/max mẫu cho P90 ở n=15, nếu không thêm giả định? Tính `0.9^15`.
7. Viết đoạn bootstrap percentile cho **median** với `B=10000` và seed, và giải thích vì sao kết quả không bắt buộc khớp khoảng thứ tự.
8. Phân biệt `15/20`, `15/51` và `mean(C_i/S_i)` về đơn vị lấy mẫu, mẫu số, trọng số và ý nghĩa nghiệp vụ.
9. Tính tỷ lệ theo lượt của app, web và chênh lệch **điểm phần trăm**. Có thể kết luận app gây chuyển đổi cao hơn web không?
10. Dưới giả định 20 người iid Bernoulli, dựng Wilson CI cho tỷ lệ người có ít nhất một chuyển đổi. Có được dùng khoảng này cho 15/51 không?
11. Dưới giả định **cặp (C,S) theo người iid**, tính ratio `15/51`, SE delta và khoảng Wald 95% gần đúng.
12. Vì sao bootstrap nên lấy **người có hoàn lại cùng mọi lượt của họ**, không lấy ngẫu nhiên từng lượt từ bảng gộp?
13. Theo giả định app có trọng số 3, web có trọng số 1, tính `sum(wC)/sum(wS)`. Vì sao không thể dùng Wilson với `31/85` như có 85 phép thử độc lập?
14. Tính trung bình đơn giản của tỷ lệ app/web và so với tỷ lệ lượt có trọng số. Nêu nguyên nhân khác nhau.
15. Tính **Kish effective sample size** cho 10 người trọng số 3 và 10 người trọng số 1. Nó có đủ để tính design-based CI không?
16. Với phân vị của đơn thuê, khi nào phải dùng **weighted quantile** thay vì quantile không trọng số? Vì sao không thể áp khoảng thứ tự iid trực tiếp sau khi gắn trọng số?
17. Nếu dữ liệu có nhiều đơn trên mỗi khách và 10 cửa hàng cùng lấy dữ liệu, bạn sẽ yêu cầu thêm thông tin gì về **đơn vị lấy mẫu/cụm** trước khi xây CI?
18. Một nhóm có mẫu số = 0, nhóm khác có tỷ lệ rất nhỏ. Có thể báo relative lift và CI như bình thường không?
19. Nếu khách vừa mở app chưa đủ 24 giờ theo dõi, có nên gán `converted=0`? Nếu đơn dài hạn chưa kết thúc, có nên gán `rental_days=0`?
20. Viết nhận xét ngắn có đủ **ước lượng điểm, mức độ bất định, giới hạn mẫu và hành động tiếp theo** cho median, P90 hoặc tỷ lệ theo lượt.

### Gợi ý tự đối chiếu

1. Median mẫu là thống kê từ 15 giá trị; median quần thể là tham số muốn biết; SD mô tả biến động giữa các đơn; SE mô tả biến động của ước lượng qua các mẫu. CI 95% là tính chất bao phủ **dài hạn của quy trình** dưới giả định.
2. `n=15`; median **3**, Q1 **2**, Q3 **5,5**, P90 **7,6**, P95 **14,6** ngày. P95 nội suy giữa 8 và 30 nên chịu ảnh hưởng lớn của 30.
3. Linear P90 **7,6**; inverted-CDF P90 **8**. Đây là hai định nghĩa phân vị trên mẫu khác nhau; phải ghi phương pháp.
4. `[2,6]` ngày; bao phủ liên tục iid **1−2P(Bin(15,.5)≤3)=96,484%**. Dữ liệu ngày nguyên có ties nên đây không phải mức bao phủ chính xác bảo đảm cho mọi phân phối rời rạc.
5. `[3,30]` ngày, bao phủ theo mô hình liên tục iid **≈96,934%**. Khoảng rộng vì ít dữ liệu, đặc biệt ở đuôi.
6. `0.9^15≈20,59%` là xác suất toàn bộ mẫu nằm dưới P90 thật trong mô hình liên tục; xác suất max mẫu nằm trên P90 chỉ **≈79,41%**. Không thể đạt hai phía 95% bằng khoảng bị chặn trong min/max mẫu.
7. Resample **15 đơn độc lập** có hoàn lại, tính median mỗi lượt rồi lấy quantile 2,5%/97,5%; khoảng bootstrap và order-stat CI có giả định/tính chất khác nhau.
8. `15/20=75%` người có chuyển đổi; `15/51≈29,41%` lượt chuyển đổi; trung bình tỷ lệ cá nhân **45%**, mỗi người trọng số bằng nhau. Ba estimand không tương đương.
9. App **8/17≈47,06%**, web **7/34≈20,59%**, chênh lệch **26,47 điểm phần trăm**; chưa thể kết luận nhân quả vì kênh không được gán ngẫu nhiên.
10. Wilson khoảng **53,1%–88,8%** cho tỷ lệ người nếu mô hình iid Bernoulli phù hợp; không dùng nguyên xi cho 51 lượt có cụm theo người.
11. Ratio **≈0,29412**, SE delta **≈0,06449**, Wald CI gần đúng **[0,1677;0,4205]**. Giả định người là các cặp iid, không phải phương sai theo thiết kế trọng số.
12. Lấy mẫu lại theo người giữ `C_i,S_i` cùng nhau và cấu trúc phụ thuộc các lượt trong người. Chọn từng lượt độc lập có thể làm SE quá nhỏ.
13. Weighted app: `wC=24,wS=51`; web: `7,34`; tổng `31/85≈36,47%`. Trọng số không tạo ra 85 phép thử Bernoulli độc lập thật.
14. Trung bình `(8/17+7/34)/2≈33,82%`, khác **36,47%** vì tỉ trọng các kênh trong hai phép tính không giống nhau.
15. `(10×3+10×1)^2/(10×3²+10×1²)=1600/100=16`. Kish effective n là mô tả tập trung trọng số, không thay thiết kế PSU/strata/covariance.
16. Khi muốn suy rộng qua thiết kế chọn người không đều, cần cân nhắc phân vị có trọng số, định nghĩa rõ quần thể đơn. Khoảng thứ tự iid liên tục không tự đúng khi các đơn có trọng số khác nhau.
17. Cần biết mỗi khách có bao nhiêu đơn, cửa hàng có phải cụm chọn mẫu không, số PSU, tầng, xác suất chọn mẫu, phụ thuộc theo thời gian và trọng số.
18. Mẫu số 0 làm tỷ lệ không xác định; mẫu số gần 0 gây ratio/relative lift bất ổn. Cần quy tắc undefined và phương pháp CI phù hợp, không chia tùy tiện.
19. **Không.** Lượt chưa trưởng thành là kết quả chưa biết; đơn chưa kết thúc không có thời lượng hoàn tất bằng 0. Cần cohort đủ theo dõi hoặc xử lý kiểm duyệt.
20. Ví dụ: “Trong 15 đơn có thời lượng, median là 3 ngày nhưng khoảng thứ tự [2,6] dựa trên mức bao phủ liên tục iid danh nghĩa khoảng 96,48%; dữ liệu rời rạc và n nhỏ nên cần xác minh phương pháp nếu suy rộng; nên thu thêm đơn, kiểm tính đại diện và thử phương pháp cho ties trước khi dùng để định chính sách”.

## 20. Checklist trước khi công bố median, quantile hoặc tỷ lệ phức tạp

- [ ] Đã xác định **estimand**, quần thể, kỳ và đơn vị quan sát.
- [ ] Có **cỡ mẫu hợp lệ**, tỷ lệ missing, trạng thái chưa trưởng thành và phạm vi bộ lọc.
- [ ] Đã phân biệt dữ liệu cấp **người, lượt, đơn, cửa hàng, ngày**.
- [ ] Đã thống nhất cách tính median/quantile và **quy tắc nội suy**.
- [ ] Với median/quantile, đã xem **phân phối, ties, n và độ nhạy phần đuôi**.
- [ ] Không gọi CI median là khoảng chứa 95% các đơn tương lai.
- [ ] Khi dùng order-statistic CI, đã nêu **iid, liên tục** và bao phủ danh nghĩa thực tế.
- [ ] Với P90/P95, đã kiểm độ đủ của dữ liệu; không coi bootstrap là cách bù thông tin đuôi thiếu.
- [ ] Bootstrap resample theo đúng **đơn vị lấy mẫu**, giữ nguyên cụm và phân tầng khi cần.
- [ ] Với tỷ lệ, đã nêu **tử số, mẫu số, attribution, cửa sổ** và biến cố nhị phân.
- [ ] Đã phân biệt tỷ lệ người, tỷ lệ lượt, mean tỷ lệ cá nhân và tỷ số hai tổng.
- [ ] Không dùng Wilson 51 lượt như thể độc lập khi dữ liệu được lấy theo **20 người**.
- [ ] Nếu dùng delta, đã tính **covariance của tử/mẫu** thông qua cặp `(C_i,S_i)`, xem cỡ mẫu và mẫu số.
- [ ] Nếu có trọng số khảo sát, đã dùng đúng **trọng số thiết kế** và cơ chế phương sai theo thiết kế.
- [ ] Không đổi `sum(wC)/sum(wS)` thành `mean(C/S)` hoặc trung bình nhóm không phù hợp.
- [ ] Đã kiểm **mẫu số 0/gần 0**, tỷ số vượt miền và nhóm có ít quan sát.
- [ ] Đã phân biệt **điểm phần trăm**, **relative lift** và tỷ số hai tỷ lệ.
- [ ] Không suy nhân quả từ chênh lệch theo kênh khi chưa có thiết kế hợp lệ.
- [ ] Đã nêu phương pháp CI, mức tin cậy, **n/PSU**, cỡ mẫu hiệu dụng khi có ý nghĩa và giả định.
- [ ] Có kiểm thử số bằng Python hoặc R, kiểm tra công thức bằng tính tay và ghi phiên bản công cụ.
- [ ] Kết luận tách **quan sát, bất định, giới hạn và hành động cần xác minh**.

**Ghi nhớ:** **median và quantile** ước lượng vị trí trong phân phối nhưng phần đuôi đòi hỏi dữ liệu đủ lớn và phương pháp phù hợp; **tỷ lệ phức tạp** phụ thuộc cách đếm tử/mẫu, trọng số và đơn vị lấy mẫu. Khoảng tin cậy không phải một lớp trang trí thêm sau khi đã tính KPI: nó là kết quả của **một thiết kế suy luận có giả định**. Chọn đúng estimand, đối soát dữ liệu, giữ cấu trúc phụ thuộc và công bố giới hạn là điều kiện để phân tích và khuyến nghị kinh doanh có căn cứ.
