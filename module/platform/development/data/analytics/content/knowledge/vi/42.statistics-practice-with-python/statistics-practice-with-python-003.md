# So sánh hai nhóm bằng SciPy và kiểm tra giả định của phép kiểm định

Một đội vận hành thử hai quy trình xử lý hồ sơ. Nhìn vào dữ liệu, nhóm B có thời gian xử lý trung bình dài hơn nhóm A. Câu hỏi không chỉ là **“hai trung bình có khác nhau không?”**, mà còn là: mỗi dòng có đại diện cho một hồ sơ độc lập không, hai nhóm có ghép cặp không, phương sai có tương tự không, dữ liệu có ngoại lệ không, giả thuyết được chốt trước hay sau khi xem kết quả, và mức khác biệt **có đáng quan tâm về kinh doanh** hay không?

Bài thuộc chương **Thực hành thống kê với Python** trong dịch vụ **DATA_ANALYTICS**. Chúng ta đi từ câu hỏi kinh doanh tới kế hoạch phân tích, dùng **NumPy, pandas, SciPy** để khám phá dữ liệu, kiểm tra điều kiện của phép kiểm định, so sánh hai nhóm, lượng hóa bất định và đưa khuyến nghị có căn cứ. Trọng tâm là **chọn và diễn giải phép kiểm định phù hợp**, không phải tìm một lệnh SciPy trả về `p < 0,05`.

Toàn bộ ví dụ và số liệu dưới đây là **dữ liệu tổng hợp để học**, không phải kết quả đo từ doanh nghiệp thật. Các ví dụ độc lập được ghi nhãn riêng; **không gộp** dữ liệu độc lập, dữ liệu ghép cặp và dữ liệu nhị phân vào một phép kiểm định.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Viết câu hỏi phân tích thành **đơn vị quan sát, biến kết quả, hai nhóm, estimand và giả thuyết**.
2. Phân biệt **hai mẫu độc lập** với **hai phép đo ghép cặp**.
3. Mô tả dữ liệu bằng `n`, mean, median, sample standard deviation, IQR, biểu đồ và kiểm tra outlier.
4. Tính thủ công **hiệu trung bình, sai số chuẩn, bậc tự do Welch** và khoảng tin cậy.
5. Dùng `scipy.stats.ttest_ind(..., equal_var=False)` cho **Welch two-sample t-test**.
6. Hiểu khi nào `equal_var=True` (Student pooled t-test) hợp lệ và tại sao không chọn mặc định qua một “cổng p-value”.
7. Diễn giải điều kiện **độc lập, phân phối, phương sai, thang đo, dữ liệu thiếu và chọn mẫu**.
8. Sử dụng `shapiro`, `levene(center="median")`, Q–Q plot và biểu đồ như **diagnostics**, không biến chúng thành bằng chứng giả định “đã được chứng minh”.
9. Dùng `mannwhitneyu` đúng phạm vi, tránh gọi tự động là “kiểm định hai median”.
10. Dùng **permutation test** khi có lý do hợp lý về exchangeability và hiểu hạn chế.
11. Dựng **bootstrap CI** cho hiệu trung bình và biết giới hạn ở mẫu nhỏ.
12. Tính **Cohen's d/Hedges' g** mô tả và phân biệt ý nghĩa thống kê với ý nghĩa thực tế.
13. Dùng `ttest_rel` cho dữ liệu ghép cặp và kiểm tra giả định của **hiệu trong cặp**.
14. Nhận ra hai tỷ lệ nhị phân cần quy trình khác t-test trên thời gian liên tục.
15. Tránh kết luận nhân quả từ một so sánh quan sát không có thiết kế phù hợp.
16. Tái lập bằng Python, thực hành với bài tập có đáp án và checklist trước khi báo cáo.

## 2. Câu hỏi kinh doanh, đơn vị quan sát và estimand

Tình huống chính: một nhóm điều phối muốn biết **thời gian xử lý hồ sơ** dưới hai quy trình A và B có khác nhau hay không. Mỗi dòng đại diện cho **một hồ sơ hoàn tất**, đo bằng **phút**; giả sử các hồ sơ trong ví dụ được phân vào hai quy trình độc lập, mỗi hồ sơ chỉ có **một** bản ghi thời gian xử lý hợp lệ.

**Câu hỏi mô tả:** trung bình thời gian xử lý của những hồ sơ được quan sát tại A và B chênh lệch bao nhiêu?

**Câu hỏi suy luận:** nếu mẫu đủ phù hợp và giả định thống kê được chấp nhận, dữ liệu gợi ý chênh lệch **trung bình quần thể** `\mu_B-\mu_A` khác 0 hay không?

**Câu hỏi quyết định:** chênh lệch lớn đến mức nào và có đủ cơ sở để **thay đổi quy trình** không? Một p-value không đo được chi phí, rủi ro của những hồ sơ xử lý quá chậm hay tác động nhân quả nếu thiết kế không bảo đảm tính so sánh.

| Thành phần | Quy ước cho ví dụ chính |
| --- | --- |
| Unit / grain | **Một hồ sơ hoàn tất**, một kết quả mỗi hồ sơ |
| Outcome | `processing_minutes`, số phút xử lý, **càng thấp càng tốt** |
| Group | `A`: quy trình hiện tại; `B`: quy trình thay thế |
| Thiết kế | **Hai nhóm độc lập** trong ví dụ tổng hợp |
| Cỡ mẫu | `n_A=n_B=10` |
| Estimand | `\Delta=\mu_B-\mu_A`, phút |
| Null | `H_0:\mu_B-\mu_A=0` |
| Alternative chính | `H_1:\mu_B-\mu_A\ne0`, hai phía |
| Ý nghĩa dấu | `\Delta>0`: B **chậm hơn** A |
| Mức ý nghĩa minh họa | `\alpha=0,05`, chốt trước phân tích |
| Primary analysis | **Welch t-test** hai mẫu độc lập và CI 95% |
| Bổ sung | Kiểm tra dữ liệu, shape, outlier, variance; sensitivity tests |

Ở thực tế, một số hồ sơ có thể thuộc cùng khách hàng/nhân viên/ca trực. Khi đó các dòng **có tương quan**; t-test hai mẫu đơn giản không tự giải quyết vấn đề clustering. Phải kiểm tra tính độc lập của **đơn vị phân bổ** và đơn vị ghi nhận trước khi dùng bất kỳ p-value nào.

### 2.1. Câu hỏi nhân quả cần thiết kế bổ sung

Nếu hai quy trình được triển khai ở **hai văn phòng khác nhau** và văn phòng B thường nhận hồ sơ khó hơn, `\Delta` có thể phản ánh **độ khó hồ sơ**, không phải tác động của quy trình. Randomization, blocking, matching và các mô hình điều chỉnh có thể hữu ích, nhưng vẫn phải xác định **giả định nhân quả** và bias tiềm ẩn. Bài này chủ yếu dạy **so sánh thống kê hai nhóm**, không tự chứng minh B gây ra khác biệt.

## 3. Bộ dữ liệu tổng hợp hai nhóm độc lập

Thời gian xử lý từng hồ sơ (phút), đã sắp theo thứ tự tăng trong mỗi nhóm:

| Quan sát trong nhóm | Quy trình A | Quy trình B |
| --- | ---: | ---: |
| 1 | 8 | 9 |
| 2 | 9 | 10 |
| 3 | 9 | 12 |
| 4 | 10 | 12 |
| 5 | 10 | 13 |
| 6 | 10 | 14 |
| 7 | 10 | 14 |
| 8 | 11 | 15 |
| 9 | 11 | 15 |
| 10 | 12 | 16 |
| **Tổng** | **100** | **130** |
| **Trung bình** | **10** | **13** |

Lưu ý: **hai dòng cùng số thứ tự KHÔNG biểu thị cùng hồ sơ/khách hàng**. Đây là hai danh sách độc lập được trình bày cạnh nhau cho dễ nhìn. **Không** lấy hiệu `B_i-A_i` rồi dùng paired t-test chỉ vì cùng dòng trong bảng.

### 3.1. Ghi dữ liệu trong Python

~~~python
import numpy as np
import pandas as pd
from scipy import stats

A = np.array([8, 9, 9, 10, 10, 10, 10, 11, 11, 12], dtype=float)
B = np.array([9, 10, 12, 12, 13, 14, 14, 15, 15, 16], dtype=float)

df = pd.DataFrame({
    "group": ["A"] * len(A) + ["B"] * len(B),
    "processing_minutes": np.concatenate([A, B]),
    "case_id": [f"A-{i:02d}" for i in range(1, 11)]
             + [f"B-{i:02d}" for i in range(1, 11)],
})

assert len(df) == 20
assert df["case_id"].is_unique
assert not df["processing_minutes"].isna().any()
assert (df["processing_minutes"] >= 0).all()
assert set(df["group"]) == {"A", "B"}
assert np.isclose(A.sum(), 100)
assert np.isclose(B.sum(), 130)

print(df.to_string(index=False))
~~~

Các quan sát là **được tạo sẵn**, không phải mẫu ngẫu nhiên do SciPy sinh ra. Không gọi thứ tự trong bảng là thứ tự thời gian; không suy autocorrelation từ việc các giá trị đã được sắp xếp để trình bày.

## 4. Khám phá dữ liệu trước kiểm định

Nên mô tả **trung tâm, độ phân tán, độ lệch, ngoại lệ, cỡ mẫu và phạm vi** trước khi gọi `ttest_ind`.

| Thống kê | A | B |
| --- | ---: | ---: |
| `n` | **10** | **10** |
| Mean | **10** phút | **13** phút |
| Median | **10** phút | **13,5** phút |
| Sum | **100** | **130** |
| Sample variance, `ddof=1` | **12/9≈1,3333** | **46/9≈5,1111** |
| Sample SD | **√(12/9)≈1,1547** | **√(46/9)≈2,2608** |
| Min | **8** | **9** |
| Max | **12** | **16** |
| Range | **4** | **7** |

Như vậy:

\[
\boxed{\widehat\Delta=\bar B-\bar A=13-10=+3\text{ phút}.}
\]

Đây là **chênh lệch trung bình mẫu**. Cần dùng CI/thiết kế thống kê để diễn giải bất định cho một quần thể mục tiêu; riêng hiệu 3 phút không cho biết xác suất hay tính nhân quả.

### 4.1. Tính sample variance bằng tay

Theo định nghĩa:

\[
s^2=\frac{\sum_{i=1}^{n}(x_i-\bar x)^2}{n-1}.
\]

Nhóm A có tổng bình phương lệch trung bình:

\[
\underbrace{(8-10)^2}_{4}
+2(9-10)^2+4(10-10)^2+2(11-10)^2+(12-10)^2
=4+2+0+2+4=\boxed{12}.
\]

Nhóm B có tổng bình phương lệch trung bình:

\[
(9-13)^2+(10-13)^2+2(12-13)^2
+(13-13)^2+2(14-13)^2+2(15-13)^2+(16-13)^2
=16+9+2+0+2+8+9=\boxed{46}.
\]

Do đó `s_A^2=12/9` và `s_B^2=46/9`, cho tỷ số sample variances:

\[
\frac{s_B^2}{s_A^2}=\frac{46}{12}\approx\boxed{3,83}.
\]

Điều này cho thấy dữ liệu B **phân tán hơn** A trong mẫu; không tự chứng minh phương sai hai quần thể khác nhau. Nó là một lý do thực hành hợp lý để **ưu tiên Welch thay Student equal-variance**, mà không cần “kiểm định phương sai có p<0,05 rồi mới chọn”.

### 4.2. Code thống kê mô tả

~~~python
summary = (
    df.groupby("group")["processing_minutes"]
    .agg(
        n="count",
        mean="mean",
        median="median",
        std=lambda x: x.std(ddof=1),
        var=lambda x: x.var(ddof=1),
        minimum="min",
        maximum="max",
    )
)
print(summary.round(4))

assert np.isclose(A.mean(), 10)
assert np.isclose(B.mean(), 13)
assert np.isclose(A.var(ddof=1), 12/9)
assert np.isclose(B.var(ddof=1), 46/9)
assert np.isclose(np.median(A), 10)
assert np.isclose(np.median(B), 13.5)
~~~

## 5. Độc lập thống kê là giả định thiết kế, không phải p-value

Một two-sample t-test cơ bản coi:

1. Quan sát **trong** mỗi nhóm không chứa phụ thuộc chưa mô hình hóa.
2. Hai nhóm **không dùng chung** đơn vị/đối tượng được đo nhiều lần.
3. Quan sát được thu thập theo một thiết kế đủ phù hợp để suy rộng tới population/estimand.

Ví dụ vi phạm:

- Cùng một nhân viên xử lý 10 hồ sơ và mọi hồ sơ cùng chịu hiệu ứng kỹ năng/ca; các dòng có thể **cluster theo nhân viên**.
- Cùng một khách hàng được đo dưới A và B; đây có thể là **paired/crossover design**, không độc lập.
- Một hồ sơ có ba log duration do retry; nếu đếm ba log là ba hồ sơ sẽ tạo **pseudoreplication**.
- Quy trình B chỉ áp dụng buổi tối và A ban ngày; có **confounding về ca và độ khó**.

Không thể chạy `scipy.stats.shapiro` hoặc `levene` để “kiểm tra độc lập”. Độc lập cần **khóa ID, metadata phân bổ, kiến thức nguồn và thiết kế lấy mẫu**.

### 5.1. Đơn vị phân tích không nhất thiết là số dòng

Nếu ngẫu nhiên hóa ở **cấp đội**, 100 hồ sơ của hai đội không tạo 100 đơn vị randomized độc lập. Cần phương pháp phù hợp với randomization unit, chẳng hạn phân tích theo cluster, mixed model, cluster-robust inference hoặc permutation ở cấp phân bổ (nếu hợp lệ). Một p-value đẹp từ `n=100` dòng không thể sửa sai lệch do chỉ có hai đội.

## 6. Phân phối chuẩn liên quan tới điều gì?

Trong mô hình two-sample t cổ điển, để diễn giải chính xác phân phối t ở mẫu nhỏ, có thể giả định các quan sát độc lập trong mỗi quần thể có phân phối chuẩn, với điều kiện phương sai/loại t-test tương ứng. Tuy nhiên trong dữ liệu kinh doanh thực, **không phải mọi raw outcome đều chuẩn**.

Điểm cần phân biệt:

- **Giả định mô hình:** hình dạng phân phối của sai số/quan sát trong mỗi nhóm theo mô hình cụ thể.
- **Sampling distribution của mean:** khi mẫu đủ lớn dưới điều kiện phù hợp, có thể xấp xỉ chuẩn nhờ CLT dù raw data không hoàn toàn chuẩn.
- **Welch t-test:** không cần phương sai hai nhóm bằng nhau; độ chính xác trong mẫu nhỏ vẫn cần xem distribution/outliers/independence.
- **Q–Q plot và Shapiro–Wilk:** hỗ trợ phát hiện dấu hiệu không tương thích với normality, **không chứng minh** dữ liệu chuẩn nếu `p>0,05`.

Với `n=10` mỗi nhóm, Shapiro có **power thấp** để phát hiện nhiều lệch chuẩn; ngược lại ở mẫu cực lớn, nó có thể phát hiện lệch rất nhỏ **không ảnh hưởng đáng kể** đến mục tiêu ước lượng mean. Đừng dùng kết quả Shapiro như nút bấm tự động “p≥0,05 ⇒ t-test; p<0,05 ⇒ Mann–Whitney”.

## 7. Histogram, boxplot và Q–Q plot

Mục tiêu đồ thị là **nhìn dữ liệu gốc trước khi giảm thành một con số p**. Với mẫu nhỏ, histogram có thể tùy thuộc bin width; dotplot, boxplot và Q–Q plot thường giúp nhận diện mức độ chồng lấn và những điểm cực trị.

~~~python
import matplotlib.pyplot as plt

fig, axes = plt.subplots(1, 3, figsize=(14, 4))
axes[0].boxplot([A, B])
axes[0].set_xticks([1, 2], ["A", "B"])
axes[0].set_title("Thời gian xử lý theo nhóm")
axes[0].set_ylabel("Phút")

stats.probplot(A, dist="norm", plot=axes[1])
axes[1].set_title("Q–Q plot A")
stats.probplot(B, dist="norm", plot=axes[2])
axes[2].set_title("Q–Q plot B")

fig.tight_layout()
plt.show()
~~~

**Hỏi khi xem biểu đồ:** Có điểm nào đặc biệt cao/thấp do lỗi ghi nhận? Hai nhóm có hình dạng tương tự hay một nhóm lệch mạnh? Có nhiều giá trị trùng do làm tròn phút? Mẫu số đủ để suy luận sâu không? Phát hiện một điểm cực trị **không** là giấy phép xóa dòng cho đến khi có bằng chứng lỗi nguồn và chính sách loại trừ được áp dụng nhất quán.

## 8. Shapiro–Wilk: diagnostic, không là cổng chọn test

Trong SciPy:

~~~python
shapiro_A = stats.shapiro(A)
shapiro_B = stats.shapiro(B)

print("A: W =", shapiro_A.statistic, "p =", shapiro_A.pvalue)
print("B: W =", shapiro_B.statistic, "p =", shapiro_B.pvalue)
~~~

Giả thuyết của Shapiro–Wilk:

- `H_0`: mẫu tương thích với một phân phối chuẩn theo mô hình kiểm định.
- `H_1`: phân phối không chuẩn.

`p<0,05` cung cấp **bằng chứng chống normality** dưới điều kiện của Shapiro, không tự nói kiểm định t chắc chắn vô hiệu. `p≥0,05` nghĩa là **chưa bác bỏ normality**, không chứng minh normality, nhất là n nhỏ.

Nên dựa vào **độ lệch hình dạng, ngoại lệ, mục tiêu mean/median, cỡ mẫu, thiết kế và sensitivity analysis** để chọn phương pháp. Nếu p-value của Shapiro được dùng để quyết định test sau khi xem dữ liệu, hãy công bố đúng pipeline selection và hiểu rằng đó không phải một quy tắc được bảo đảm kiểm soát mức sai lầm chung trong mọi tình huống.

## 9. Brown–Forsythe/Levene và phương sai hai nhóm

Kiểm tra Levene với `center="median"` thường được gọi là biến thể **Brown–Forsythe**, ít nhạy hơn với lệch chuẩn so với centered-at-mean Levene.

~~~python
levene_median = stats.levene(A, B, center="median")
print(
    "Brown–Forsythe (median-centered Levene):",
    "statistic =", levene_median.statistic,
    "p =", levene_median.pvalue
)
~~~

Giả thuyết kiểm định:

- `H_0`: phương sai tổng thể bằng nhau dưới điều kiện thích hợp.
- `H_1`: có sự khác biệt phương sai.

Hai bẫy:

1. Nếu `p≥0,05`, không chứng minh phương sai bằng nhau; kiểm định có thể thiếu power ở n=10.
2. Nếu `p<0,05`, đó là dấu hiệu phương sai khác, nhưng vẫn cần xem **independence, outliers và phân phối**; đổi sang Welch không tự khắc phục mọi vi phạm.

Vì Welch xử lý phương sai khác và thường là mặc định thực dụng cho so **mean hai nhóm độc lập**, hãy **chọn Welch trước** thay vì tiến hành pretest phương sai rồi quyết định `equal_var` để tối ưu p-value.

### 9.1. Fligner–Killeen là lựa chọn khác để kiểm tra dispersion

~~~python
fligner = stats.fligner(A, B)
print("Fligner statistic:", fligner.statistic)
print("Fligner p-value:", fligner.pvalue)
~~~

Fligner dựa trên ranks của độ phân tán, có tính chất robust ở một số trường hợp non-normal. Kết quả vẫn là **diagnostic cho dispersion**, không là một cơ chế thay thế kiểm tra thiết kế và càng không chứng minh phương sai bằng nhau khi chưa bác bỏ null.

## 10. Welch two-sample t-test: lựa chọn mặc định cho hiệu trung bình độc lập

Welch t-test kiểm tra **hiệu trung bình hai quần thể** mà **không giả định phương sai bằng nhau**. Với B − A:

\[
\boxed{
t_W=
\frac{(\bar B-\bar A)-\Delta_0}
{\sqrt{s_B^2/n_B+s_A^2/n_A}}.
}
\]

Dưới null `\Delta_0=0`, từ dữ liệu:

\[
\bar B-\bar A=13-10=3,
\qquad
s_B^2=46/9,
\qquad
s_A^2=12/9,
\qquad n_B=n_A=10.
\]

Sai số chuẩn **không phải độ lệch chuẩn của hai nhóm**:

\[
\begin{aligned}
SE_W&=\sqrt{\frac{46/9}{10}+\frac{12/9}{10}}\\
&=\sqrt{\frac{58}{90}}
=\sqrt{\frac{29}{45}}
\approx\boxed{0{,}8028\text{ phút}}.
\end{aligned}
\]

Do đó:

\[
t_W=\frac{3}{\sqrt{29/45}}
\approx\boxed{3{,}737}.
\]

Nếu lấy chiều A − B, statistic sẽ có dấu âm, nhưng **p-value hai phía không đổi**. Phải giữ **cùng thứ tự nhóm** trong toàn bộ báo cáo.

### 10.1. Bậc tự do Welch–Satterthwaite

Khác Student t có bậc tự do `n_A+n_B-2`, Welch dùng xấp xỉ:

\[
\boxed{
\nu=
\frac{
(s_B^2/n_B+s_A^2/n_A)^2
}{
\frac{(s_B^2/n_B)^2}{n_B-1}
+\frac{(s_A^2/n_A)^2}{n_A-1}
}.
}
\]

Với `n_A=n_B=10`:

\[
\nu=
\frac{9(46+12)^2}{46^2+12^2}
=\frac{9(58)^2}{2116+144}
=\frac{30276}{2260}
\approx\boxed{13{,}3965}.
\]

Welch df **có thể không nguyên**. Không tự làm tròn df thành 13 trước khi tính p-value và CI; SciPy dùng df số thực trong tính toán.

## 11. SciPy: chạy Welch và đọc kết quả

~~~python
welch = stats.ttest_ind(
    B, A,                    # Phân tích B - A, không phải A - B
    equal_var=False,        # Welch
    alternative="two-sided",
    nan_policy="raise",
)
print("Welch statistic:", welch.statistic)
print("Welch p-value:", welch.pvalue)
print("Welch df (nếu phiên bản SciPy hỗ trợ):", getattr(welch, "df", None))

assert welch.statistic > 0
assert 3.7 < welch.statistic < 3.8
assert welch.pvalue < 0.01
~~~

**Cách đọc:**

- `statistic` ≈ **+3,74** theo `B−A`.
- `pvalue` hai phía **nhỏ hơn 0,01** dưới giả thuyết null và giả định kiểm định.
- `df` ≈ **13,40** nếu SciPy có thuộc tính này.

Với ngưỡng `\alpha=0,05` đã chốt, dữ liệu cung cấp bằng chứng chống `H_0:\mu_B=\mu_A` trong mô hình Welch. Điều đó **không có nghĩa “xác suất H0 đúng nhỏ hơn 1%”** và không chứng minh quy trình B **gây** tăng thời gian. Câu viết đúng phạm vi: **“Thời gian xử lý trung bình ở B lớn hơn A 3 phút trong mẫu; Welch test hai phía cho bằng chứng thống kê về khác biệt dưới giả định phân tích.”**

### 11.1. Vì sao dùng `nan_policy="raise"`?

Nếu một hồ sơ thiếu duration mà bị rơi vào mảng:

- `nan_policy="propagate"` có thể trả kết quả NA, dễ bị bỏ qua.
- `nan_policy="omit"` bỏ những NA **trong từng mẫu**, có thể thay population và gây selection bias.
- `nan_policy="raise"` buộc pipeline nhận biết missingness trước khi kiểm định.

Trong production, chính sách missing phải được quyết định ở bước data QA, không lấy `omit` làm giải pháp mặc định khi chưa biết vì sao dữ liệu thiếu.

## 12. Student pooled t-test và khác biệt với Welch

Student two-sample t-test với phương sai bằng nhau dùng:

\[
s_p^2=
\frac{(n_B-1)s_B^2+(n_A-1)s_A^2}
{n_B+n_A-2},
\]

\[
t_S=
\frac{\bar B-\bar A}{s_p\sqrt{1/n_B+1/n_A}},
\quad df_S=n_B+n_A-2.
\]

Trong bộ dữ liệu:

\[
s_p^2=\frac{46+12}{18}
=\frac{29}{9}\approx3{,}2222,
\quad
df_S=\boxed{18}.
\]

Vì **hai nhóm có cùng n=10**, **standard error pooled** tình cờ bằng Welch:

\[
s_p\sqrt{1/10+1/10}
=\sqrt{\frac{29}{9}\times\frac15}
=\sqrt{\frac{29}{45}}=SE_W.
\]

Như vậy **t statistic của Student và Welch bằng nhau trong ví dụ**, nhưng **bậc tự do khác (18 so với ≈13,40)**, nên p-value và CI có thể khác. Với **cỡ mẫu không bằng nhau kèm phương sai khác**, sự khác biệt giữa hai phương pháp thường đáng chú ý hơn.

~~~python
student = stats.ttest_ind(
    B, A, equal_var=True, alternative="two-sided"
)
welch = stats.ttest_ind(
    B, A, equal_var=False, alternative="two-sided"
)

assert np.isclose(student.statistic, welch.statistic)
assert np.isclose(student.statistic, 3/np.sqrt(29/45))
assert student.pvalue < 0.01
assert welch.pvalue < 0.01
print("Student:", student)
print("Welch:", welch)
~~~

**Không chọn Student chỉ vì p-value nhỏ hơn.** Việc chọn kiểm định phải dựa trên thiết kế, loại biến và giả định, không dựa vào phương án dễ cho kết quả có ý nghĩa thống kê hơn. Nếu doanh nghiệp thực sự có hai nhóm gần bằng nhau và phương sai xấp xỉ, Welch vẫn là một lựa chọn hợp lý.

## 13. Khoảng tin cậy 95% cho hiệu trung bình B − A

Một ước lượng hiệu trung bình **không nên đi một mình**. CI biểu diễn **độ chính xác theo mô hình lấy mẫu/kiểm định**, cho biết dải giá trị tham số tương thích với dữ liệu dưới giả định, không phải dải chứa 95% cá nhân.

Khoảng tin cậy Welch:

\[
\boxed{
\mathrm{CI}_{95\%}:
\widehat\Delta\ \pm\
t_{0{,}975,\nu}\cdot SE_W.
}
\]

Với `\widehat\Delta=3`, `SE_W≈0,8028`, `\nu≈13,3965` và t critical khoảng **2,16**, CI xấp xỉ:

\[
\boxed{[1{,}27;\ 4{,}73]\text{ phút}}.
\]

CI dương theo quy ước B−A, gợi ý B có thời gian xử lý trung bình **lớn hơn** A trong quần thể mục tiêu nếu các điều kiện suy luận được đáp ứng.

### 13.1. Code tính CI thủ công từ SciPy

~~~python
n_A, n_B = len(A), len(B)
mean_diff = B.mean() - A.mean()
s2_A = A.var(ddof=1)
s2_B = B.var(ddof=1)

v_A = s2_A/n_A
v_B = s2_B/n_B
se = np.sqrt(v_A+v_B)
welch_df = (v_A+v_B)**2 / (
    v_A**2/(n_A-1) + v_B**2/(n_B-1)
)
t_crit = stats.t.ppf(0.975, df=welch_df)
ci_low = mean_diff - t_crit*se
ci_high = mean_diff + t_crit*se

assert np.isclose(mean_diff, 3)
assert np.isclose(se, np.sqrt(29/45))
assert np.isclose(welch_df, 30276/2260)
assert 1.2 < ci_low < 1.4
assert 4.6 < ci_high < 4.8
print({
    "B_minus_A": mean_diff,
    "SE": se,
    "df_Welch": welch_df,
    "CI_95pct": (ci_low, ci_high),
})
~~~

### 13.2. Ý nghĩa CI frequentist

CI 95% không được diễn giải là **“với dữ liệu hiện tại, xác suất tham số cố định nằm trong đoạn này là 95%”** theo frequentist thông thường. Cách hiểu tần suất: nếu lặp lại quy trình lấy mẫu và dựng khoảng trong điều kiện mô hình, khoảng sẽ bao phủ tham số thật với tỷ lệ dài hạn gần 95%.

CI **không** sửa được confounding, attrition, lệch chọn mẫu, dữ liệu duplicate hay lỗi thang đo. Dữ liệu có bias hệ thống thì khoảng có thể rất hẹp mà vẫn tập trung quanh một estimand sai đối với câu hỏi kinh doanh.

## 14. Phân biệt p-value, alpha và hướng giả thuyết

Phân tích chính dùng giả thuyết **hai phía**:

\[
H_0:\mu_B-\mu_A=0,
\qquad
H_1:\mu_B-\mu_A\ne0.
\]

Nếu **trước khi xem dữ liệu**, một giả thuyết đã được chốt rằng quy trình B **chậm hơn** A, có thể cân nhắc kiểm định một phía:

\[
H_1:\mu_B-\mu_A>0
\]

và gọi:

~~~python
one_sided = stats.ttest_ind(
    B, A, equal_var=False, alternative="greater"
)
print("One-sided B slower than A:", one_sided)
~~~

**Không được chọn hai phía hay một phía sau khi thấy dấu của hiệu trung bình.** Việc đổi sang một phía để p-value nhỏ hơn làm mất ý nghĩa kiểm soát lỗi của thiết kế ban đầu. Nếu B thực sự nhanh hơn A, kết quả ở phía ngược lại cũng là thông tin quan trọng cho quyết định.

### 14.1. Không bác bỏ H0 không đồng nghĩa “hai nhóm bằng nhau”

Nếu `p≥0,05`, một cách viết là **“chưa đủ bằng chứng để bác bỏ giả thuyết không có khác biệt”**, không phải “đã chứng minh không có khác biệt”. Muốn kết luận hai quy trình **tương đương trong biên thực tế ±m**, cần **equivalence testing/TOST hoặc CI với biên đã chốt** và thiết kế power phù hợp.

### 14.2. Ý nghĩa thống kê không đồng nghĩa giá trị kinh doanh

Một khác biệt **0,1 phút** có thể statistically significant với hàng trăm nghìn hồ sơ nhưng không đáng đổi hệ thống. Một khác biệt **3 phút** có thể rất quan trọng nếu mục tiêu SLA chỉ 10 phút; vẫn cần nhìn **CI, rủi ro đuôi phân phối, chi phí, tác động chất lượng và thiên lệch**. Nên xác định **minimum practically important difference** trước khi phân tích.

## 15. Cohen's d và Hedges' g là kích thước hiệu ứng chuẩn hóa

Hiệu trung bình thô **3 phút** dễ hiểu theo vận hành. Có thể báo thêm **Cohen's d** chuẩn hóa theo sample pooled SD:

\[
\boxed{
d=\frac{\bar B-\bar A}{s_p},
\quad
s_p=\sqrt{\frac{(n_B-1)s_B^2+(n_A-1)s_A^2}
{n_B+n_A-2}}.
}
\]

Với `s_p=\sqrt{29}/3≈1,7951`:

\[
d=\frac{3}{\sqrt{29}/3}
=\frac9{\sqrt{29}}
\approx\boxed{1{,}67}.
\]

Một hiệu chỉnh bias cỡ mẫu nhỏ gần đúng cho **Hedges' g** dùng:

\[
J(df)\approx1-\frac3{4df-1},
\quad df=n_B+n_A-2=18,
\]

\[
\boxed{
g\approx d\left(1-\frac3{71}\right)
\approx1{,}60.
}
\]

Đây là các **ước lượng chuẩn hóa mô tả**. Nếu phương sai khác nhiều, pooled SD có thể không phù hợp cho mọi mục tiêu diễn giải; báo **hiệu thô + CI** làm primary, chuẩn hóa là bổ sung có giải thích. Ngưỡng quy ước kiểu `d=0,2/0,5/0,8` không phải tiêu chuẩn phổ quát cho giá trị kinh doanh.

~~~python
pooled_var = (
    (n_B-1)*s2_B + (n_A-1)*s2_A
) / (n_B+n_A-2)
pooled_sd = np.sqrt(pooled_var)
cohens_d = mean_diff / pooled_sd
df_pooled = n_A+n_B-2
j_approx = 1 - 3/(4*df_pooled-1)
hedges_g_approx = cohens_d*j_approx

assert np.isclose(pooled_var, 29/9)
assert np.isclose(cohens_d, 9/np.sqrt(29))
assert 1.59 < hedges_g_approx < 1.62
print("Cohen d:", cohens_d)
print("Hedges g approximate:", hedges_g_approx)
~~~

### 15.1. Khi nào dùng effect size tuyệt đối thay vì chuẩn hóa?

Nếu thời gian xử lý tính **phút** có SLA rõ, báo **+3 phút** thường hữu ích hơn “d≈1,67”. Nếu so kết quả với thang đo khác hoặc giữa nghiên cứu, chuẩn hóa có thể hỗ trợ nhưng phải ghi **cách chọn SD**, tính ổn định và population. Không biến Cohen's d thành “% cải thiện”.

## 16. Chẩn đoán ngoại lệ và phân tích độ nhạy

Ngoại lệ có thể xuất hiện do hồ sơ thật sự khó, gián đoạn hệ thống, nhân viên làm nhiều việc hoặc lỗi nguồn. Trước khi xóa:

1. Đối chiếu **raw record, timestamp, ID, unit, source status**.
2. Phân biệt **sai số ghi nhận** với giá trị hợp lệ nhưng hiếm.
3. Xác định trước chính sách loại trừ, tránh chỉ xóa điểm làm p-value giảm.
4. Chạy phân tích **có/không có giá trị nghi vấn** nếu phù hợp, công bố cả hai.
5. Nếu câu hỏi là thời gian trung bình để lập kế hoạch năng lực, outlier thật có thể **rất quan trọng** vì làm tăng tải.

Ví dụ **độc lập**: nhóm B có thêm một hồ sơ thật sự mất **120 phút**. Khi đó mean B và SD tăng mạnh; median B có thể thay đổi ít hơn. Không được nói “mean không robust, nên xóa 120” khi hồ sơ 120 phút thuộc population cần phục vụ.

### 16.1. Code sensitivity minh họa với outlier (không gộp vào số liệu chính)

~~~python
B_with_outlier = np.append(B, 120.0)
print("Mean B original:", B.mean())
print("Mean B with extra valid 120-min case:", B_with_outlier.mean())
print("Median B original:", np.median(B))
print("Median B with extra case:", np.median(B_with_outlier))

assert len(B_with_outlier) == 11
assert B_with_outlier.mean() > B.mean()
assert np.median(B_with_outlier) >= np.median(B)
~~~

Đây là một **scenario độc lập có 11 quan sát B**, không được ghép vào kết quả Welch chính n=10 hoặc kết luận “mô hình chính đã được kiểm chứng”. Trong dữ liệu thật, phải nói rõ vì sao hồ sơ 120 phút có xuất hiện và thuộc scope không.

## 17. Mann–Whitney U: câu hỏi về thứ hạng/phân phối

`scipy.stats.mannwhitneyu` là phép kiểm định phi tham số cho hai mẫu **độc lập**, dựa trên các thứ hạng/tương quan giá trị. Nó **không mặc định kiểm định hiệu hai median** cho hai phân phối bất kỳ. Nếu hai phân phối có **hình dạng giống nhau** và chỉ lệch vị trí, một cách diễn giải theo location shift/median có thể hợp lý; nếu độ phân tán/hình dạng khác, thay đổi U có thể phản ánh nhiều yếu tố.

~~~python
mw = stats.mannwhitneyu(
    B, A,
    alternative="two-sided",
    method="asymptotic",  # có tied ranks, chọn tie-aware asymptotic
)
print("Mann–Whitney U for B vs A:", mw.statistic)
print("Two-sided p:", mw.pvalue)
assert np.isclose(mw.statistic, 86.0)
~~~

Trong bộ này, với ngẫu nhiên rút một quan sát B và một quan sát A từ mẫu:

- Số cặp **B > A** là **82** trên 100 cặp.
- Số cặp **B = A** là **8** trên 100 cặp.
- Số cặp **B < A** là **10** trên 100 cặp.

Do đó U theo B:

\[
U_B=82+\tfrac12(8)=\boxed{86},
\]

\[
\frac{U_B}{n_Bn_A}=\frac{86}{100}
=\boxed{0{,}86}.
\]

Con số 0,86 là **sample probability-of-superiority có nửa trọng số cho ties**, không phải xác suất 86% một quy trình gây ra thời gian chậm hơn cho bất kỳ hồ sơ nào. Một hiệu ứng rank-biserial/Cliff's delta theo chiều B−A:

\[
\delta=\frac{82-10}{100}=\boxed{0{,}72}
=\frac{2U_B}{100}-1.
\]

### 17.1. Mann–Whitney không tự giải quyết vấn đề phương sai khác

Ở hai phân phối khác **cả spread và location**, Mann–Whitney có thể phát hiện sự thay đổi phân phối mà không chỉ đo mean/median. Nếu primary estimand là **hiệu trung bình xử lý phút**, Welch và CI của hiệu mean vẫn đáp ứng câu hỏi đó rõ hơn. Nếu câu hỏi chuyển thành **probability một hồ sơ B xử lý lâu hơn hồ sơ A**, Mann–Whitney/U cùng effect size rank có thể là bổ sung thích hợp.

## 18. Ties, exact method và phương pháp Mann–Whitney trong SciPy

Dữ liệu thời gian được làm tròn phút, nên có **nhiều ties** (ví dụ giá trị 10 xuất hiện ở cả A/B). Với SciPy, cách tính `mannwhitneyu(..., method="exact")` truyền thống không điều chỉnh ties; dùng exact một cách máy móc cho dữ liệu có nhiều ties có thể không kiểm soát tốt ý nghĩa p-value kỳ vọng.

Thực hành:

- `method="asymptotic"`: approximation có **tie correction** và quy tắc continuity correction.
- `method="exact"`: có thể phù hợp với cỡ mẫu nhỏ **không có ties** trong điều kiện công thức.
- Với ties dày và mẫu nhỏ, xem **permutation method** tương ứng với randomization/exchangeability và điều kiện phiên bản SciPy; không mặc định một “exact p” là đúng khi không xử lý ties.

Để tự ghi nhận ties:

~~~python
unique, counts = np.unique(np.concatenate([A, B]), return_counts=True)
ties = dict(zip(unique.astype(int), counts.astype(int)))
print("Counts by observed minute value:", ties)
assert sum(ties.values()) == 20
assert ties[10] == 5       # A has four 10s; B has one 10
assert ties[12] == 3       # A one; B two
~~~

**Một phương pháp dựa trên ranks vẫn cần độc lập**, nguồn đúng và sampling/assignment phù hợp. Không chuyển sang nonparametric chỉ để che một vấn đề duplicate, cluster hoặc missing data.

## 19. Permutation test cho hiệu trung bình

Một **permutation test** đánh giá thống kê `T=\bar B-\bar A` so với phân phối nhận được nếu **hoán đổi nhãn nhóm** theo thiết kế null thích hợp. Với 20 quan sát chia đều 10/10, số cách gán nhãn có thể là:

\[
\binom{20}{10}=\boxed{184.756}.
\]

Nếu chạy Monte Carlo ngẫu nhiên một phần nhãn, p-value chỉ **xấp xỉ** phân phối hoán vị. Mã SciPy:

~~~python
def mean_difference(b, a):
    return float(np.mean(b) - np.mean(a))

permutation_result = stats.permutation_test(
    data=(B, A),
    statistic=mean_difference,
    permutation_type="independent",
    alternative="two-sided",
    n_resamples=20_000,
    random_state=2026,
)

assert np.isclose(permutation_result.statistic, 3)
print("Observed mean difference:", permutation_result.statistic)
print("Monte Carlo permutation p:", permutation_result.pvalue)
~~~

Trong các phiên bản SciPy mới, API tạo số ngẫu nhiên có thể dùng tên `rng` thay vì `random_state`; nên cố định **môi trường/SciPy version** khi tái lập kết quả. Không chép số p mô phỏng làm “chính xác tuyệt đối” vì có **Monte Carlo error**, và không so p-value tới sáu chữ số để chọn phương pháp.

### 19.1. Exchangeability là điều kiện quan trọng

Permutation test hoán nhãn nhóm phù hợp nhất khi dưới null và thiết kế, các đơn vị có thể **trao đổi nhãn** theo đúng cơ chế phân bổ; ví dụ randomization toàn bộ hồ sơ độc lập giữa hai quy trình. Khi **phương sai hai quần thể khác nhau** hoặc phân bổ nhóm gắn với độ khó hồ sơ, giả định exchangeability của phép hoán nhãn raw values có thể **không đúng** cho mục tiêu chỉ kiểm tra hiệu mean bằng 0.

Do đó:

- Không gọi permutation test “luôn đúng dù phân phối bất kỳ”.
- Nếu randomization theo block/nhân viên, permutation phải tôn trọng **đơn vị và cấu trúc phân bổ**.
- Nếu chỉ quan tâm hiệu mean khi variance khác, **studentized permutation/Welch** hay kỹ thuật khác có thể phù hợp hơn tùy giả định và cỡ mẫu.
- Chọn phương pháp theo **giả thuyết và thiết kế**, không chỉ so p của Welch, Mann–Whitney và permutation rồi lấy p nhỏ nhất.

### 19.2. Số lần hoán vị và độ phân giải p-value

Với `R` hoán vị Monte Carlo, một ước lượng có hiệu chỉnh thường có mức phân giải xấp xỉ `1/(R+1)`; không diễn giải `p=0` đơn giản là “biến cố bất khả”. Nếu cần kết luận sát ngưỡng `\alpha`, tăng số permutation và báo bất định Monte Carlo hoặc cân nhắc enumerating khi khả thi. Trường hợp ties làm số thống kê khác nhau ít hơn số cách gán nhãn.

## 20. Bootstrap percentile CI cho hiệu mean

Bootstrap không cần giả định raw data chuẩn một cách trực tiếp, nhưng vẫn cần giả định về **độ đại diện, độc lập và cơ chế sinh dữ liệu**. Với hai nhóm độc lập, **lấy mẫu có hoàn lại trong từng nhóm** và tái tính `\bar B^*-\bar A^*`.

~~~python
rng = np.random.default_rng(2026)
n_boot = 20_000

index_A = rng.integers(
    low=0, high=len(A), size=(n_boot, len(A))
)
index_B = rng.integers(
    low=0, high=len(B), size=(n_boot, len(B))
)
mean_A_star = A[index_A].mean(axis=1)
mean_B_star = B[index_B].mean(axis=1)
delta_star = mean_B_star - mean_A_star

bootstrap_ci = np.quantile(delta_star, [0.025, 0.975])
assert delta_star.shape == (n_boot,)
assert bootstrap_ci[0] < bootstrap_ci[1]
print("Bootstrap percentile 95% CI for mean(B)-mean(A):",
      bootstrap_ci)
~~~

Không gán giá trị số cố định cho CI bootstrap trong bài, vì nó phụ thuộc **quy tắc resampling, seed, phiên bản generator và số lần lấy mẫu**. Không tuyên bố CI bootstrap luôn tốt hơn Welch CI: với n=10, dữ liệu skew, tail hiếm hoặc sample không đại diện, percentile CI có thể có **coverage lệch**. Có thể nghiên cứu BCa/studentized bootstrap và đánh giá qua simulation nếu cần độ tin cậy cao.

### 20.1. Lấy mẫu bootstrap đúng cấp

Nếu dữ liệu là **cặp trước–sau**, không được bootstrap hai nhóm độc lập; phải resample **cặp** hoặc vector hiệu trong cặp. Nếu hồ sơ cluster theo nhân viên, nên bootstrap **cluster** theo thiết kế chứ không độc lập từng hồ sơ. Sai cấp resampling có thể làm CI quá hẹp.

### 20.2. Bootstrap không chữa được missing not at random

Nếu các hồ sơ xử lý quá lâu thường **không được ghi nhận duration**, bootstrap những hồ sơ được thấy sẽ lặp lại **thiên lệch thiếu hồ sơ lâu**, không khôi phục phần phân phối bị mất. Phải giải quyết coverage, missingness và selection trước khi nói về precision.

## 21. Đặt bốn cách nhìn cạnh nhau

| Phương pháp | Câu hỏi trọng tâm | Trả về | Điểm cần kiểm tra |
| --- | --- | --- | --- |
| **Welch t** | `\mu_B-\mu_A=0?` | t, p, CI hiệu mean | Độc lập, shape/outliers, inference cho mean |
| **Student pooled t** | `\mu_B-\mu_A=0?` và giả định variances bằng | t, p, CI | Equal population variances, độc lập |
| **Mann–Whitney U** | Phân phối/rank separation | U, p, probability-of-superiority effect | Độc lập, ties, shape nếu muốn nói median |
| **Permutation mean diff** | Mean-diff statistic dưới hoán nhãn hợp lệ | P-value Monte Carlo/exact | Exchangeability/randomization unit |
| **Bootstrap difference** | Độ bất định của hiệu mean qua resampling | CI và bootstrap distribution | Sampling, n, resampling unit, representativeness |

**Không có quy tắc “nếu Shapiro p<0,05 thì chuyển tất cả sang Mann–Whitney”**. Câu hỏi kinh doanh xác định estimand; thiết kế dữ liệu xác định giả định khả thi; diagnostics và sensitivity chỉ giúp đánh giá **độ đáng tin** của kết luận.

### 21.1. Sensitivity analysis nên có mục tiêu

Ví dụ, nếu Welch CI cho B−A nằm hoàn toàn trên 0 nhưng phương pháp robust cho kết luận **khác rất mạnh**, cần điều tra:

- Có một vài hồ sơ cực trị đang kéo mean?
- Nhiều ties do làm tròn duration?
- Group variance hoặc phân phối rất khác?
- Có unit/cluster bị đếm trùng?
- Phân phối B có long tail nhưng doanh nghiệp chỉ quan tâm **median** hay SLA percentiles?

Đừng chọn một p-value bất lợi để xóa khỏi báo cáo, cũng đừng lấy trung bình các p-value từ nhiều test làm một “p tổng”.

## 22. Dữ liệu ghép cặp: thiết kế khác hoàn toàn

**Tình huống độc lập**, không trộn vào A/B chính: cùng **8 hồ sơ loại tương đương được đo trước/sau** một thay đổi trong một thiết kế có ghép cặp hợp lệ. Ví dụ mỗi cặp là một đơn vị được đo hai lần dưới điều kiện kiểm soát, và hiệu được định nghĩa là:

\[
d_i=\mathrm{before}_i-\mathrm{after}_i.
\]

Giá trị dương nghĩa là **thời gian giảm sau thay đổi**. Bộ dữ liệu:

| Cặp | Trước (phút) | Sau (phút) | `d_i=before-after` |
| --- | ---: | ---: | ---: |
| 1 | 10 | 9 | **1** |
| 2 | 11 | 10 | **1** |
| 3 | 12 | 11 | **1** |
| 4 | 13 | 11 | **2** |
| 5 | 10 | 10 | **0** |
| 6 | 12 | 11 | **1** |
| 7 | 11 | 10 | **1** |
| 8 | 13 | 12 | **1** |
| **Tổng hiệu** | | | **8** |
| **Trung bình hiệu** | | | **1 phút** |

**Không** ghép cặp hai người khác nhau chỉ vì họ có cùng số thứ tự trong Excel. Cần một **pair_id hợp lệ** do thiết kế/identity mapping cung cấp. Cùng một người qua thời gian có thể còn hiệu ứng học tập, thứ tự, carryover hoặc seasonality; paired test không tự giải quyết confounding thời gian.

## 23. Paired t-test: giả định của hiệu trong cặp

Paired t-test thực chất là **one-sample t-test trên vector hiệu**:

\[
H_0:\mu_d=0,
\quad
t=\frac{\bar d}{s_d/\sqrt{n}},
\quad df=n-1.
\]

Với `d=[1,1,1,2,0,1,1,1]`:

\[
\bar d=\frac8{8}=\boxed{1},
\qquad
\sum(d_i-\bar d)^2=2,
\]

\[
s_d^2=\frac27,
\qquad
SE_d=\sqrt{\frac{2/7}{8}}
=\sqrt{\frac1{28}}
\approx\boxed{0{,}1890}.
\]

Do đó:

\[
t=\frac1{\sqrt{1/28}}=\sqrt{28}
\approx\boxed{5{,}2915},
\quad df=\boxed7.
\]

95% paired CI xấp xỉ:

\[
1\pm t_{0{,}975,7}\sqrt{1/28}
\approx\boxed{[0{,}55;\ 1{,}45]\text{ phút}}.
\]

Giả định normality (nếu cần dùng t exact ở mẫu nhỏ) liên quan đến **phân phối `d_i` của các cặp**, **không** đòi phân phối before và after riêng lẻ đều chuẩn. Các **cặp** phải đủ độc lập với nhau. Không dùng ttest_ind cho dữ liệu ghép cặp vì nó bỏ qua covariance within-pair và thay estimand/SE.

~~~python
before = np.array([10, 11, 12, 13, 10, 12, 11, 13], dtype=float)
after  = np.array([ 9, 10, 11, 11, 10, 11, 10, 12], dtype=float)
paired_diff = before - after

assert len(paired_diff) == 8
assert np.array_equal(
    paired_diff,
    np.array([1, 1, 1, 2, 0, 1, 1, 1], dtype=float)
)
assert np.isclose(paired_diff.mean(), 1)
assert np.isclose(paired_diff.var(ddof=1), 2/7)

paired_test = stats.ttest_rel(before, after)
assert np.isclose(paired_test.statistic, np.sqrt(28))
assert paired_test.pvalue < 0.01

se_paired = stats.sem(paired_diff, ddof=1)
tcrit = stats.t.ppf(.975, df=len(paired_diff)-1)
paired_ci = (
    paired_diff.mean() - tcrit*se_paired,
    paired_diff.mean() + tcrit*se_paired,
)
assert 0.5 < paired_ci[0] < 0.6
assert 1.4 < paired_ci[1] < 1.5
print("Paired t:", paired_test)
print("Paired before-after mean CI:", paired_ci)
~~~

### 23.1. Kiểm tra giả định paired

~~~python
print("Shapiro on paired DIFFERENCES:",
      stats.shapiro(paired_diff))
print("Mean paired difference:", paired_diff.mean())
print("Median paired difference:", np.median(paired_diff))
~~~

Do hiệu trong cặp có nhiều ties và một zero, Q–Q plot/Shapiro ở `n=8` chỉ cung cấp **tín hiệu hạn chế**. Không thể khẳng định hiệu chắc chắn tuân phân phối chuẩn bằng p>0,05; cũng không nên bỏ paired structure và chuyển qua independent t-test.

## 24. Wilcoxon signed-rank: không nhầm với Mann–Whitney

Với **hai phép đo ghép cặp**, một phép kiểm định thứ hạng phổ biến là **Wilcoxon signed-rank** trên các **hiệu trong cặp**; không phải `mannwhitneyu` cho hai mẫu độc lập.

~~~python
wilcoxon_result = stats.wilcoxon(
    paired_diff,
    alternative="two-sided",
    zero_method="wilcox",
    method="auto",
)
print("Paired Wilcoxon signed-rank:", wilcoxon_result)
~~~

Wilcoxon signed-rank thường được diễn giải dưới các giả định về **phân phối hiệu đối xứng** (và tính độc lập của cặp), liên quan tới vị trí trung tâm/pseudomedian; không tự kiểm định **mean paired difference** và không hoạt động như một nút “phi tham số luôn an toàn” khi hiệu lệch mạnh, nhiều zero hay ties.

Trong bộ này:

- Một hiệu bằng 0: `zero_method="wilcox"` **loại zero differences** khỏi phần ranking.
- Nhiều hiệu bằng 1: có **ties**.
- Phương pháp tính p trong SciPy phụ thuộc tùy chọn, kích thước dữ liệu và phiên bản.

Không chép một số p “exact” chưa kiểm chứng cho dữ liệu có zero/ties. Nếu câu hỏi chính là **mean improvement**, paired t/CI cho hiệu trung bình vẫn là cách mô tả trực tiếp; Wilcoxon bổ sung góc nhìn rank với điều kiện rõ.

## 25. Hai nhóm tỷ lệ nhị phân: câu hỏi và phép kiểm định khác

**Tình huống độc lập:** 40 người dùng A và 40 người dùng B, mỗi người có một kết quả **chuyển đổi 1/0** trong cùng cửa sổ đo. Đây không phải 20 thời gian xử lý của ví dụ chính.

| Nhóm | Chuyển đổi | Không chuyển đổi | Tổng | Tỷ lệ |
| --- | ---: | ---: | ---: | ---: |
| **A** | **18** | **22** | **40** | **45%** |
| **B** | **26** | **14** | **40** | **65%** |
| **Tổng** | **44** | **36** | **80** | **55%** |

Hiệu tỷ lệ:

\[
\widehat p_B-\widehat p_A
=0{,}65-0{,}45
=\boxed{0{,}20=20\text{ điểm phần trăm}}.
\]

**Không** dùng Welch t-test trên số phút cho dữ liệu nhị phân mới. Các lựa chọn gồm **Fisher exact test**, chi-squared test cho bảng 2×2, kiểm định hai tỷ lệ, logistic regression (nếu cần biến điều chỉnh) hoặc phương pháp randomization đúng thiết kế. Trong các thiết kế ngẫu nhiên theo cluster hoặc người dùng đo lặp, cần xử lý phụ thuộc.

### 25.1. SciPy: Fisher exact và Pearson chi-square

~~~python
table = np.array([
    [26, 14],   # B: converted, not converted
    [18, 22],   # A: converted, not converted
])
fisher = stats.fisher_exact(table, alternative="two-sided")
chi2 = stats.chi2_contingency(table, correction=False)

p_B = 26/40
p_A = 18/40
rate_diff = p_B-p_A
odds_ratio_sample = (26*22)/(14*18)

assert np.isclose(rate_diff, .20)
assert np.isclose(odds_ratio_sample, 572/252)
assert np.isclose(fisher.statistic, odds_ratio_sample)
assert np.all(chi2.expected_freq >= 5)
print("Rate difference B-A:", rate_diff)
print("Fisher exact:", fisher)
print("Pearson chi-square without Yates correction:", chi2)
~~~

**Odds ratio ≈2,27 không phải “B có conversion rate cao gấp 2,27”**: odds ratio và risk/rate ratio khác nhau. Risk ratio ở dữ liệu này là `0,65/0,45≈1,444`, trong khi rate difference là **+20pp**. Cần chọn và ghi đúng estimand.

### 25.2. Vì sao Fisher/chi-square không trả lời câu hỏi nhân quả?

P-value cho thấy mức tương thích của bảng quan sát với một null theo mô hình cụ thể. Nó không biết người dùng A/B có được randomize không, cùng điều kiện marketing không, có bot traffic không hoặc follow-up window khác nhau không. Nếu nhóm B nhận nhiều khách cũ hơn A, conversion khác có thể đến từ **cơ cấu khách hàng**.

## 26. Khoảng tin cậy cho hiệu tỷ lệ và lỗi Wald ở mẫu nhỏ

Với hai nhóm nhị phân độc lập, một **Wald CI xấp xỉ** cho hiệu tỷ lệ:

\[
SE_{\mathrm{diff}}\approx
\sqrt{\frac{\hat p_B(1-\hat p_B)}{n_B}
+\frac{\hat p_A(1-\hat p_A)}{n_A}}.
\]

Trong tình huống 40/40:

\[
SE\approx\sqrt{\frac{0{,}65(0{,}35)}{40}
+\frac{0{,}45(0{,}55)}{40}}
=\sqrt{0{,}011875}
\approx0{,}1090.
\]

95% Wald CI:

\[
0{,}20\pm1{,}96(0{,}1090)
\approx\boxed{[-0{,}014;\ 0{,}414]}.
\]

Tức khoảng xấp xỉ **−1,4 đến +41,4 điểm phần trăm**; nó chứa 0. Khoảng Wald cho tỷ lệ có thể **kém ở mẫu nhỏ hoặc tỷ lệ gần 0/1**; khi kết luận nghiêm túc nên ưu tiên phương pháp hiệu tỷ lệ phù hợp hơn như **Newcombe/Wilson**, score-based intervals, hoặc phương pháp phân tầng/cluster nếu thiết kế yêu cầu. Ví dụ Wald ở đây được trình bày để học cách tính, **không** gọi là khuyến nghị mặc định.

~~~python
se_rate = np.sqrt(
    p_B*(1-p_B)/40 + p_A*(1-p_A)/40
)
ci_wald = (
    rate_diff - 1.96*se_rate,
    rate_diff + 1.96*se_rate,
)
assert np.isclose(se_rate, np.sqrt(.011875))
assert ci_wald[0] < 0 < ci_wald[1]
print("Approximate Wald 95% CI for risk difference:", ci_wald)
~~~

### 26.1. Không gọi +20pp là tăng 20% tương đối

`65\%-45\%=20` **điểm phần trăm**. Mức tăng tương đối so A là:

\[
\frac{65-45}{45}
=\frac{20}{45}
\approx\boxed{44{,}44\%}.
\]

Khi báo cáo, viết “tỷ lệ nhóm B cao hơn A **20 điểm phần trăm**” hoặc “cao hơn **44,44% tương đối** so với 45%” chứ không trộn hai cách nói.

## 27. Có hai phương pháp thực ra đo hai estimand khác nhau

Ví dụ **không thuộc bộ số liệu chính**: doanh nghiệp chỉ muốn biết **50th percentile thời gian xử lý** vì SLA median, hay muốn tính **tổng công suất dựa trên mean**?

**Mean difference**:

\[
\Delta_{\mathrm{mean}}=\mu_B-\mu_A.
\]

**Median difference**:

\[
\Delta_{\mathrm{median}}=\mathrm{median}(B)
-\mathrm{median}(A).
\]

**Probability of superiority**:

\[
\theta=P(B>A)+\tfrac12P(B=A).
\]

Ba estimand không đồng nhất, dù trong bộ A/B tổng hợp cả ba đều gợi ý B thường chậm hơn:

- Mean difference mẫu: **3 phút**.
- Difference of sample medians: **13,5−10=3,5 phút**.
- Sample rank probability with half-ties: **0,86**.

**Mann–Whitney p-value không tự là p-value kiểm định `\Delta_{\mathrm{median}}=0`** nếu hai phân phối có spread khác. Nếu quyết định dựa trên percentile/SLA như P90, cần ước lượng quantile/CI phù hợp, đủ sample đuôi và quy tắc censoring dữ liệu xử lý chưa hoàn tất.

## 28. Một bộ kiểm tra và phân tích dữ liệu không nên hoạt động như thế nào?

Quy trình dễ mắc sai lầm:

~~~text
Chạy Shapiro từng nhóm.
  Nếu p < 0,05: dùng Mann–Whitney.
  Nếu p >= 0,05: chạy Levene.
      Nếu p < 0,05: Welch.
      Nếu p >= 0,05: Student pooled t.
Chọn kết quả có p nhỏ nhất trong nhiều phương án.
Kết luận quy trình B gây tăng thời gian.
~~~

Đây **không** phải quy trình khuyến nghị. Nó biến các p-value diagnostics có **power hạn chế** thành cổng xác định kiểm định chính và có thể khuyến khích **data-dependent test selection**, nhất là khi người phân tích nhìn kết quả liên tục để chọn phương pháp.

Một quy trình tốt hơn:

1. **Chốt câu hỏi/estimand**: mean difference của duration độc lập.
2. **Chốt primary test có lý do**: Welch hai phía, CI 95% cho hiệu B−A.
3. **Kiểm tra dữ liệu/thiết kế**: ID, độc lập, số đo hợp lệ, sampling bias và missing.
4. **Xem diagnostics**: hình dạng, Q–Q plots, Levene median nếu cần giải thích spread; **không** biến kết quả diagnostic thành giấy phép tự đổi primary estimand.
5. **Chạy sensitivity**: Mann–Whitney, permutation/bootstrap/trimmed mean theo giả định phù hợp, trình bày nhất quán.
6. **Diễn giải p+CI+effect size+business threshold**, nêu hạn chế nhân quả và bất định.

### 28.1. Phân tích có thể phải dừng nếu dữ liệu quá kém

Nếu không kiểm tra được liệu một hồ sơ có ba dòng duplicate, hoặc nhóm B chỉ gồm case được lọc khác A, **không nên tiếp tục như thể kết quả có thể tin cậy**. “Không đủ điều kiện suy luận” là một kết quả phân tích hợp lệ và hữu ích. Không có phép kiểm định SciPy nào biến một grain sai thành dữ liệu độc lập.

## 29. Robust/trimmed t-test: phương án độ nhạy cho dữ liệu đuôi dày

Nếu mục tiêu là **trung bình đã cắt bỏ một phần giá trị cực đoan**, có thể cân nhắc phép t trên trimmed means (kiểu Yuen) trong những phiên bản SciPy hỗ trợ tham số `trim`:

~~~python
# Phân tích độ nhạy, KHÔNG thay estimand mean gốc.
trimmed = stats.ttest_ind(
    B, A,
    equal_var=False,
    trim=0.2,                # trim 20% mỗi phía trong mỗi nhóm
    alternative="two-sided",
)
print("Trimmed Welch-like t:", trimmed)
~~~

Với n=10, trim 20% mỗi phía loại hai giá trị nhỏ nhất và hai giá trị lớn nhất của **mỗi nhóm** khỏi trimmed mean (và dùng cơ chế winsorized variance theo phương pháp). Tham số được kiểm tra **không còn là arithmetic mean của toàn bộ population gốc** theo cùng cách diễn giải Welch trên dữ liệu chưa trim.

### 29.1. Tính trimmed mean trực tiếp để không nhầm estimator

~~~python
def trimmed_mean_20pct(x):
    ordered = np.sort(np.asarray(x, dtype=float))
    cut = int(np.floor(0.2*len(ordered)))
    return ordered[cut:len(ordered)-cut].mean()

trim_mean_A = trimmed_mean_20pct(A)
trim_mean_B = trimmed_mean_20pct(B)
print("Trimmed mean A:", trim_mean_A)
print("Trimmed mean B:", trim_mean_B)
print("Trimmed difference B-A:", trim_mean_B-trim_mean_A)

assert np.isclose(trim_mean_A, 10)
assert np.isclose(trim_mean_B, 13 + 1/3)
~~~

**Kiểm toán kết quả:** với A bỏ `[8,9]` thấp nhất, `[11,12]` cao nhất, phần còn lại `[9,10,10,10,10,11]` có mean 10. Với B bỏ `[9,10]` thấp nhất, `[15,16]` cao nhất, phần còn lại `[12,12,13,14,14,15]` có sum **80**, mean **13⅓**. Trimmed mean difference **3⅓ phút**; nó có thể khác raw mean difference 3 phút.

**Caveat quan trọng:** trimmed t-test/CI có giả định riêng và không tự tương đương một Welch test trên các giá trị đã cắt chỉ bằng `stats.ttest_ind(B_trimmed,A_trimmed)`; phương pháp Yuen tính variance và degrees of freedom theo quy tắc robust riêng. Không xóa các giá trị từ dataset gốc để làm p đẹp.

## 30. Biến đổi log: đổi luôn câu hỏi tham số

Thời gian xử lý có thể lệch phải; nếu mọi thời gian đều **dương**, log transform có thể giảm ảnh hưởng của đuôi phải trong một số hoàn cảnh:

~~~python
assert np.all(A > 0) and np.all(B > 0)
log_test = stats.ttest_ind(
    np.log(B),
    np.log(A),
    equal_var=False,
)

log_mean_diff = np.log(B).mean() - np.log(A).mean()
geometric_mean_ratio = np.exp(log_mean_diff)
print("Welch test on log-time:", log_test)
print("Geometric mean ratio B/A:", geometric_mean_ratio)
~~~

**Đổi estimand:** hiệu mean trên log scale sau exponentiate thành **tỷ số geometric means** (dưới quy ước thích hợp), **không phải** hiệu arithmetic means tính bằng phút. Không lấy p-value log-test rồi giải thích là “B chậm hơn A đúng 3 phút”. Nếu duration có 0, `log(0)` không xác định; việc tự cộng hằng số trước log cần có cơ sở mô hình và sensitivity riêng.

### 30.1. Không “chọn log cho p nhỏ hơn”

Khi mục tiêu thực sự là thay đổi **tỷ lệ thời gian** (ví dụ B lâu hơn A bao nhiêu % tương đối), log scale có thể phù hợp. Khi mục tiêu **tổng nhân-phút cần vận hành**, arithmetic mean trên thang phút thường trực tiếp hơn. Chọn dựa trên **business estimand** và phân phối trước khi nhìn test kết quả, không phải lựa chọn hậu nghiệm để có significance.

## 31. Thiết kế mẫu và statistical power

Trước khi thu thập dữ liệu, nên chốt:

- **Mức khác biệt nhỏ nhất đáng quan tâm** `\delta` (ví dụ 1 phút).
- Độ phân tán dự kiến `\sigma` từ dữ liệu pilot phù hợp.
- Alpha, power mục tiêu, one/two-sided, tỷ lệ phân bổ, clustering và tỷ lệ missing.
- Khả năng thực hiện/chi phí thử nghiệm và tiêu chí quyết định nghiệp vụ.

Một công thức **xấp xỉ chuẩn** cho **hai nhóm bằng n, variance chung `\sigma^2`**, kiểm định hai phía:

\[
\boxed{
n_{\text{mỗi nhóm}}
\approx
\frac{
2(z_{1-\alpha/2}+z_{1-\beta})^2\sigma^2
}{\delta^2}.
}
\]

Ví dụ **độc lập để lập kế hoạch** với `\alpha=0,05`, power `1-\beta=0,80`, `\sigma=2` phút và `\delta=1` phút:

\[
n\approx
\frac{2(1{,}96+0{,}84)^2(2)^2}{1^2}
=2(2{,}8)^2(4)
\approx\boxed{62{,}72},
\]

tức xấp xỉ **63 hồ sơ mỗi nhóm** trước khi cộng buffer cho missing, bất cân bằng và điều chỉnh phân phối t hữu hạn. Đây **không phải phép tính power chính xác cho Welch n=10** của ví dụ chính, không nên lấy làm bảo đảm 80% trong mọi chế độ dữ liệu.

~~~python
alpha = 0.05
power_target = 0.80
sigma_planning = 2.0
min_mean_difference = 1.0

z_alpha = stats.norm.ppf(1-alpha/2)
z_power = stats.norm.ppf(power_target)
n_approx = (
    2*(z_alpha+z_power)**2
    *sigma_planning**2
    /min_mean_difference**2
)
print("Approximate n/group:", n_approx)
print("Round up n/group:", int(np.ceil(n_approx)))
assert 62 < n_approx < 64
~~~

### 31.1. Không dùng observed p-value để suy “achieved power”

“Observed/post-hoc power” tính lại từ hiệu mẫu vừa thấy thường **chỉ là biến đổi của kết quả kiểm định**, ít thêm thông tin để quyết định. Tốt hơn là báo **CI, độ lớn hiệu, mẫu số, dữ liệu thiếu**, rồi thiết kế nghiên cứu mới với effect size **có ý nghĩa nghiệp vụ** và ước lượng độ phân tán ngoài mẫu.

## 32. Nhiều phép so sánh và p-hacking

Giả sử một nhà phân tích so A/B trên **10 phân khúc** và mỗi lần dùng `\alpha=0,05`. Nếu **10 giả thuyết null đều đúng và các kiểm định độc lập**, xác suất có ít nhất một kết quả false positive là:

\[
1-(1-0{,}05)^{10}
=1-0{,}95^{10}
\approx\boxed{40{,}1\%}.
\]

Đây là ví dụ có giả định **độc lập**; thực tế các phân khúc chung khách hàng có thể tương quan nên công thức này không luôn áp dụng đúng. Tuy nhiên nó minh họa vì sao **tìm p nhỏ nhất trong nhiều nhánh** không giữ ý nghĩa alpha ban đầu.

Các chiến lược:

1. Định nghĩa trước **primary outcome, primary comparison và estimand**.
2. Đánh dấu rõ phân tích **exploratory**.
3. Sử dụng **Holm–Bonferroni** để kiểm soát family-wise error rate, hoặc FDR/BH cho bài toán khám phá phù hợp.
4. Với subgroup, kiểm tra **interaction** khi mục tiêu là “tác động A/B có khác giữa các nhóm không?”, không chỉ so hai p-value bên trong mỗi nhóm.

### 32.1. Ví dụ độc lập điều chỉnh Holm bằng NumPy

Giả sử bốn p-value exploratory đã được xác định trước là `[0,003;0,020;0,041;0,160]`:

~~~python
p_values = np.array([0.003, 0.020, 0.041, 0.160])
m = len(p_values)
order = np.argsort(p_values)
ranked = p_values[order]
weighted = (m - np.arange(m))*ranked
adjusted_sorted = np.minimum(
    1.0, np.maximum.accumulate(weighted)
)
holm_adjusted = np.empty_like(p_values)
holm_adjusted[order] = adjusted_sorted

assert np.allclose(
    holm_adjusted, [0.012, 0.060, 0.082, 0.160]
)
print("Holm adjusted p-values:", holm_adjusted)
~~~

Ở alpha 0,05, chỉ p đầu tiên vẫn dưới ngưỡng sau điều chỉnh. Đây **không phải bốn p-value của bộ thời gian xử lý A/B**; chúng chỉ minh họa kiểm soát nhiều so sánh.

## 33. Simpson's paradox và khác biệt cơ cấu nhóm

**Ví dụ độc lập**, xét thời gian xử lý trung bình (phút) theo **loại hồ sơ**:

| Quy trình | Hồ sơ dễ, mean 8 phút | Hồ sơ khó, mean 16 phút | Trung bình tổng |
| --- | --- | --- | ---: |
| **A** | **80 hồ sơ** | **20 hồ sơ** | `0,8(8)+0,2(16)=\boxed{9,6}` |
| **B** | **20 hồ sơ** | **80 hồ sơ** | `0,2(8)+0,8(16)=\boxed{14,4}` |

Trong **từng mức độ khó**, thời gian trung bình A và B **hoàn toàn bằng nhau**; nhưng tổng B cao hơn A **4,8 phút** vì B nhận nhiều hồ sơ khó.

Nếu chuẩn hóa cả hai quy trình về reference mix **50% dễ/50% khó**:

\[
0{,}5(8)+0{,}5(16)=\boxed{12\text{ phút}}
\]

cho cả A và B. Bảng này minh họa **composition effect**, không khẳng định tất cả chênh lệch tổng thật đều là Simpson's paradox. Khi dữ liệu có nhiều đặc tính tiền xử lý (case severity, kênh, đội, giờ), nên xem phân tầng/standardization hoặc hồi quy phù hợp thay vì chỉ gán hiệu aggregate là tác động quy trình.

### 33.1. Điều chỉnh không tự biến nghiên cứu thành randomized

Nếu đã chọn biến điều chỉnh sau khi xem outcome, hoặc điều chỉnh biến phát sinh **sau treatment**, vẫn có thể gây bias. Để ước lượng tác động quy trình, cần xác định thời điểm đo confounders, thiết kế assignment, điều kiện positivity, mô hình và sensitivity với yếu tố không đo được. **Hai nhóm có p nhỏ không đồng nghĩa có nhân quả**.

## 34. Missing data, censoring và incomplete cases

Một hồ sơ mất nhiều thời gian hơn có thể **chưa hoàn tất tại snapshot**. Nếu dataset chỉ gồm hồ sơ đã completed, “processing time trung bình của các hồ sơ hoàn tất” khác câu hỏi “bao lâu để mọi hồ sơ ban đầu được hoàn tất”.

Ví dụ:

- Quy trình A hoàn tất 100/100 hồ sơ, duration quan sát đủ.
- Quy trình B mới hoàn tất 80/100; 20 hồ sơ khó còn pending và chưa có duration hoàn chỉnh.
- Nếu chỉ so duration của 80 hồ sơ completed B với 100 A, B có thể trông **nhanh giả** vì bỏ 20 hồ sơ chậm nhất.

Trong trường hợp này cần quyết định estimand: thời gian trong **complete cases**, **time to completion** có right censoring, tỷ lệ hoàn tất trước SLA, hay tổng tải backlog. Các phương pháp **survival analysis** hoặc chính sách censoring có thể phù hợp hơn t-test đơn giản trên completed durations.

### 34.1. Phân biệt incomplete nguồn và right censoring

- **Missing source:** hồ sơ đã hoàn tất nhưng hệ thống **không ghi duration**, có thể thiếu hoàn toàn dữ liệu.
- **Right censoring:** hồ sơ **chưa hoàn tất** tới as-of, biết nó đang kéo dài ít nhất một khoảng, không biết thời gian cuối cùng.

Không gán duration hồ sơ chưa hoàn tất bằng 0 hoặc bằng `as_of-start_at` rồi gọi đó là completed duration. Nếu cần outcome trong cửa sổ cố định (SLA 24 giờ), có thể định nghĩa **hoàn tất trong 24 giờ** theo population gốc và đo một biến nhị phân khác; phương pháp thống kê khi đó cũng thay đổi.

## 35. Cách thiết kế nghiên cứu có quyết định được

Trước khi mở notebook, viết một **analysis plan** ngắn:

| Mục | Nội dung phải có |
| --- | --- |
| Business decision | Thay quy trình B hay giữ A, theo chi phí và SLA nào |
| Population | Hồ sơ nào eligible, vùng/ca/loại hồ sơ |
| Unit/randomization | Hồ sơ, khách hàng, đội hay văn phòng |
| Outcome | Duration phút, SLA 95th percentile, hoàn tất trong 24 giờ |
| Primary estimand | `E[Y\mid B]-E[Y\mid A]` mô tả hoặc causal effect nếu thiết kế cho phép |
| Primary analysis | Welch hai phía cho mean độc lập, hoặc paired nếu cùng unit |
| Alpha/multiplicity | `0,05`, số primary outcomes và adjustment |
| Missing/censoring | Chính sách với pending, duration bị thiếu |
| Diagnostics | Distribution, outliers, independence, variance, coverage |
| Sensitivity | Rank, robust mean, permutation, bootstrap theo mục tiêu |
| Decision threshold | Chênh bao nhiêu phút thật sự quan trọng |
| Reporting | n, mean, SD, hiệu thô, CI, p, giới hạn, recommended next step |

**Một kết luận có thể hợp lý:** “Không triển khai B vội vì dữ liệu nhỏ n=10/nhóm, B chậm hơn trong mẫu; chạy nghiên cứu được phân bổ hợp lý với nhiều quan sát và theo dõi SLA nếu quy trình B còn những lợi ích khác.” Đây là **khuyến nghị có điều kiện theo bộ dữ liệu giả định**, không phải quyết định thay đổi quy trình thật của một doanh nghiệp.

### 35.1. Không trộn phân tích quan sát và A/B test ngẫu nhiên

Nếu B được phân ngẫu nhiên, `\Delta` có thể có diễn giải nhân quả dưới những điều kiện của thiết kế (SUTVA/interference, attrition, compliance, assignment integrity). Nếu B là lựa chọn tự phát của khách/nhân viên, `\Delta` chủ yếu là **association** trừ khi có chiến lược nhận dạng nhân quả. Cùng lệnh `ttest_ind` không quyết định nghiên cứu thuộc loại nào.

## 36. Sơ đồ quyết định chọn phép kiểm định hai nhóm

~~~mermaid
flowchart TD
    A["Câu hỏi: khác nhau ở estimand nào?"] --> B{"Outcome là gì?"}
    B -->|"Liên tục/định lượng"| C{"Hai nhóm độc lập hay ghép cặp?"}
    B -->|"Nhị phân"| I["Hai tỷ lệ: Fisher, chi-square, score/logistic"]
    C -->|"Độc lập"| D["Chốt primary Welch t cho hiệu mean"]
    C -->|"Ghép cặp"| E["Chốt paired t trên vector hiệu"]
    D --> F["Kiểm tra ID, độc lập, missing, shape, outliers"]
    E --> G["Kiểm tra pair ID, shape của hiệu, thời điểm đo"]
    F --> H["CI của hiệu mean + sensitivity rank/robust/permutation"]
    G --> J["CI của paired mean + signed-rank nếu phù hợp"]
    I --> K["Hiệu tỷ lệ + CI phù hợp + assumption/design"]
    H --> L["Báo n, effect, CI, p, giới hạn và quyết định"]
    J --> L
    K --> L
~~~

**Sơ đồ là định hướng học tập**, không thay thế một analysis plan chuyên môn cho dữ liệu cluster, time series, repeated measurements nhiều lần, censored outcome hoặc causal inference. Bất kỳ nhánh nào cũng phải dừng để sửa **data quality/design** nếu không đáp ứng các điều kiện cơ bản.

## 37. Bảng đối soát số liệu và kiểm tra kỹ thuật

Nếu chạy lại bằng SciPy/pandas ở một môi trường đã chốt version, các giá trị số học ở bài này phải khớp nhau. Một số p-value từ các thủ tục xấp xỉ/Monte Carlo có thể thay đổi theo **version/method/seed** và không nên so tới những chữ số thập phân vô nghĩa.

| Kiểm tra | Kết quả mong đợi | Điều cần phát hiện nếu sai |
| --- | --- | --- |
| Dữ liệu chính | **20 hồ sơ**, 10 A + 10 B | Trùng case ID, nhóm lệch |
| Tổng duration A/B | **100/130** phút | Nhập sai dữ liệu |
| Mean A/B | **10/13** phút | Sai grain/mean |
| Median A/B | **10/13,5** phút | Nhầm mean với median |
| Sample variance A | **12/9≈1,3333** | `ddof` phải là 1 |
| Sample variance B | **46/9≈5,1111** | `ddof` và giá trị 16 |
| Sample SD A/B | **1,1547/2,2608** | SD khác variance |
| Ratio variance B/A | **46/12≈3,8333** | Thứ tự nhóm |
| Mean difference B−A | **+3 phút** | Dấu và thứ tự mảng |
| Welch SE | **√(29/45)≈0,8028** | Không dùng SD của outcome làm SE |
| Welch t | **≈+3,737** | Giả thuyết null 0 |
| Welch df | **30276/2260≈13,3965** | Không thay bằng 18 |
| Welch two-sided p | **<0,01** | Sai tail/dữ liệu |
| Welch CI 95% | **xấp xỉ [1,27; 4,73] phút** | t critical và df |
| Student t | **cùng statistic với Welch** ở n bằng nhau | Pooled variance |
| Student df | **18** | Student pooled |
| Pooled variance | **29/9≈3,2222** | Cách tính weighted |
| Cohen's d | **9/√29≈1,6713** | Standardized effect đúng chiều |
| Hedges' g gần đúng | **≈1,60** | Small-sample correction |
| Mann–Whitney U(B,A) | **86** | Ties/chiều kiểm định |
| Số pair B>A / bằng / B<A | **82 / 8 / 10** | 100 pairs, không 20 |
| Rank probability B vs A | **0,86** | Nửa trọng số ties |
| Rank-biserial/Cliff delta | **0,72** | Chiều B−A |
| Tổng nhãn permutation | **C(20,10)=184.756** | Không trộn labels paired |
| Sample paired | **8 cặp độc lập** | Không ghép theo row index tùy tiện |
| Paired difference | **[1,1,1,2,0,1,1,1]** | before−after |
| Paired mean / variance | **1 / 2/7** | Hiệu trong cặp |
| Paired t / df | **√28≈5,2915 / 7** | Không dùng independent t |
| Paired CI 95% | **≈[0,55;1,45] phút** | Dùng n=8 pairs |
| Binary A / B conversion | **18/40=45% / 26/40=65%** | Không trộn n=10 duration |
| Binary difference | **+20pp** | Không gọi +20% relative |
| Binary odds ratio B/A | **572/252≈2,2698** | Odds khác rate |
| Binary risk ratio B/A | **65/45≈1,4444** | Không thay bằng OR |
| Binary Wald SE | **√0,011875≈0,1090** | Approximation only |
| Binary Wald CI | **≈[−0,014;0,414]** | CI chứa 0 |
| Holm example adjusted p | **[0,012;0,060;0,082;0,160]** | Bốn giả thuyết độc lập ví dụ |
| Planning n/group (normal approx) | **≈63** | δ1, σ2, α5%, power80% |

### 37.1. Python: gom các kết quả tính tay có thể xác minh

~~~python
def nearly(a, b, tol=1e-10):
    return np.isclose(a, b, atol=tol, rtol=tol)

assert nearly(A.mean(), 10)
assert nearly(B.mean(), 13)
assert nearly(A.var(ddof=1), 12/9)
assert nearly(B.var(ddof=1), 46/9)
assert nearly((B.var(ddof=1)/A.var(ddof=1)), 46/12)
assert nearly(se, np.sqrt(29/45))
assert nearly(welch_df, 30276/2260)
assert nearly(welch.statistic, 3/np.sqrt(29/45))
assert nearly(cohens_d, 9/np.sqrt(29))

print({
    "nA": len(A), "nB": len(B),
    "difference_B_minus_A": mean_diff,
    "welch_t": welch.statistic,
    "welch_p": welch.pvalue,
    "welch_df": welch_df,
    "ci": (ci_low, ci_high),
    "cohens_d": cohens_d,
    "hedges_g_approx": hedges_g_approx,
})
~~~

### 37.2. QA ngoài thống kê

- **Data lineage:** thời gian xử lý được đo lúc hồ sơ bắt đầu/hoàn tất theo quy tắc thống nhất?
- **Currency/units:** phút hay giây? Có trường hợp 300 giây bị ghi là 300 phút?
- **Business keys:** một case ID có nhiều status events/duplicate row không?
- **Allocation:** A/B có tương đồng độ khó, nhân viên, ngày, khu vực, kênh tiếp nhận?
- **Exposure:** có hồ sơ chưa hoàn tất/censored khiến tỷ lệ completed khác nhau?
- **Sampling:** có chọn mẫu thuận tiện, seasonal/campaign shock, attrition?
- **Timestamp:** có lệch timezone, ghi duration âm hoặc bằng 0 không hợp lệ?
- **Stability:** nếu loại một nguồn lỗi hợp lệ, kết quả thay đổi bao nhiêu?
- **Reproducibility:** environment SciPy/NumPy version, random seed, null/alternative, alpha và công thức CI?

## 38. Những sai lầm thường gặp khi so sánh hai nhóm

| Sai lầm | Vì sao sai | Cách sửa |
| --- | --- | --- |
| Lấy hai cột cùng số hàng là “paired” | Row cùng vị trí không phải cùng đơn vị | Chỉ paired khi có `pair_id` đúng |
| Dùng `ttest_ind` cho before/after cùng người | Bỏ covariance trong cặp | `ttest_rel` hoặc kiểm định hiệu cặp |
| Dùng `ttest_rel` cho A/B độc lập | Tạo cặp giả không có ý nghĩa | Welch independent |
| Dùng `ttest_ind(..., equal_var=True)` mặc định | Áp giả định equal variances thiếu căn cứ | Welch có lý do |
| Gọi Levene p≥0,05 là bằng chứng hai variance bằng | Không bác bỏ ≠ bằng nhau | Diagnostics và Welch |
| Chạy Shapiro để “chứng minh normality” | Mẫu nhỏ thiếu power | Q–Q/shape + sensitivity |
| Shapiro p<0,05 ⇒ t-test luôn bị cấm | T có tính robust trong điều kiện phù hợp | Xem estimand, n, tails và outliers |
| Dùng Mann–Whitney rồi báo “độ lệch median chắc chắn” | U đo ranks/distribution | Nêu shape assumption và estimand |
| Dùng exact Mann–Whitney với nhiều ties không xem hạn chế | Exact null truyền thống không tie correction | Tie-aware/asymptotic/permutation phù hợp |
| Thấy p<0,05 rồi gọi chắc chắn có causal effect | Significance không loại confounding | Thiết kế causal riêng |
| Đổi `alternative` sang one-sided sau khi xem dấu | Data-driven testing | Pre-specify direction |
| Dùng p-value làm “xác suất H0 đúng” | Không phải posterior | Định nghĩa p đúng |
| p≥0,05 ⇒ hai nhóm tương đương | Không bác bỏ không chứng minh equality | Equivalence margin/TOST |
| Chỉ in p-value, không báo effect/CI | Không biết quy mô và precision | Hiệu B−A, CI, n/SD |
| Đọc df Welch như số hồ sơ | df là tham số xấp xỉ t | Báo n và df riêng |
| Bị lẫn B−A và A−B | Đổi dấu interpretation | Chốt chiều trước |
| Dùng `np.std()` mặc định ddof=0 cho sample SD | Khác `ddof=1` trong SE mẫu | `ddof=1` |
| Dùng sample SD làm SE | Sai độ bất định mean | SE=√(sA²/nA+sB²/nB) |
| Đếm raw event rows như hồ sơ | Pseudoreplication | Dedup grain business |
| Bỏ clustering nhân viên/văn phòng | SE có thể quá nhỏ | Phân tích đúng cluster unit |
| Tự xóa outlier làm p nhỏ | Selective exclusion | Policy và sensitivity |
| Tự ghép vào dữ liệu chính một ví dụ outlier phụ | Đổi n/estimand vô thức | Giữ tình huống độc lập |
| Bootstrap từng row của paired dataset độc lập | Phá matching | Resample cặp/hiệu |
| Permutation mọi row khi randomize theo cluster | Phá exchangeability | Permute đúng cấp |
| Gọi permutation “đúng vô điều kiện” | Heteroskedastic/nonexchangeable làm sai | Nêu null/design |
| Trung bình p-value từ nhiều kiểm định | Không có cơ sở thống kê chung | Primary + sensitivity |
| Chọn p nhỏ nhất sau thử nhiều test | Tăng false positives | Pre-plan/multiplicity |
| Coi 10 phân khúc là 10 phát hiện độc lập | Multiple comparisons | Holm/FDR/interaction |
| Coi CI 95% là 95% cá nhân nằm trong CI | CI cho tham số, không individual prediction | Diễn giải chính xác |
| Odds ratio = risk ratio | Hai estimand khác | Báo công thức đúng |
| Chạy t-test trên bảng conversions counts | Không đúng đơn vị Bernoulli | Fisher/chi-square/two proportions |
| Tính MAPE trên outcome duration bằng 0 | Chia 0 | Metric khác |
| Missing durations bị bỏ tùy tiện | Selection bias/censoring | Missing/attrition policy |
| Chỉ báo complete cases khi backlog khác nhau | Survivorship bias | Time-to-event/SLA target |
| Dùng log test rồi diễn giải hiệu phút nguyên | Log đổi estimand | Geometric mean ratio |
| Trimmed test rồi gọi raw-mean t-test | Tham số thay đổi | Ghi trimmed mean |
| Tuyên bố mẫu n=10 đại diện cho mọi hồ sơ | Không có sampling guarantee | Scope/quần thể/CI hạn chế |
| Phân tích thêm cho tới khi có p<0,05 | Optional stopping | Stop rule hoặc sequential methods |

## 39. Bộ bài tập thực hành

Các bài **1–18** dùng hai nhóm độc lập chính A/B với dữ liệu `A=[8,9,9,10,10,10,10,11,11,12]`, `B=[9,10,12,12,13,14,14,15,15,16]`, trừ khi ghi khác. Bài **19–22** dùng tình huống **8 cặp before/after**, bài **23–25** dùng tình huống **conversion 40/40**; các bài sau có thể dùng ví dụ độc lập ghi rõ. **Không cộng dữ liệu giữa các tình huống.**

### Bài 1 — Đơn vị quan sát

Một hồ sơ phát ba log `completed` do retry. Khi so thời gian xử lý A/B, có mấy đơn vị hồ sơ và khóa nào cần dùng?

### Bài 2 — Ước lượng hiệu

Tính số quan sát, tổng, mean và hiệu mean `B−A`, rồi diễn giải dấu theo mục tiêu “thời gian thấp là tốt”.

### Bài 3 — Median

Tính median A và B; khác biệt median mẫu là bao nhiêu?

### Bài 4 — Sample variance A

Từ A, tính tổng bình phương sai lệch mean, sample variance và sample SD với `ddof=1`.

### Bài 5 — Sample variance B

Từ B, tính tổng bình phương sai lệch mean, sample variance, SD và tỷ số variance B/A.

### Bài 6 — Welch SE

Tính `SE_W=\sqrt{s_B^2/n_B+s_A^2/n_A}`, chỉ rõ đơn vị.

### Bài 7 — Welch t

Tính Welch t statistic cho null hiệu 0 theo chiều B−A. Nếu đảo chiều A−B, statistic và p-value hai phía thay đổi thế nào?

### Bài 8 — Welch df

Tính bậc tự do Welch–Satterthwaite và so với df Student pooled.

### Bài 9 — Welch CI

Với t critical khoảng 2,16 cho df≈13,4, tính khoảng 95% của `\mu_B-\mu_A` và ý nghĩa kinh doanh.

### Bài 10 — Student pooled variance

Tính pooled variance, pooled SD và giải thích vì sao student t statistic **tình cờ bằng Welch** với bộ n=10/10.

### Bài 11 — Đọc p-value

Welch two-sided `p<0,01`. Có thể viết “xác suất H0 đúng nhỏ hơn 1%” hoặc “B chắc chắn gây thời gian chậm hơn” không?

### Bài 12 — Chẩn đoán normality

Nếu Shapiro–Wilk của B cho `p=0,08` ở n=10, có thể kết luận B “chắc chắn chuẩn” không? Nếu cho `p=0,02`, t-test tự động vô hiệu không?

### Bài 13 — Kiểm tra phương sai

Nếu Brown–Forsythe `p=0,20`, có được coi hai variance bằng nhau rồi mặc định Student pooled test không? Phép kiểm định nào phù hợp làm primary cho hiệu mean hai nhóm độc lập?

### Bài 14 — Cohen's d/Hedges' g

Tính pooled SD, Cohen's d và Hedges' g gần đúng. Có nên báo d mà bỏ hiệu 3 phút và CI không?

### Bài 15 — Mann–Whitney U

Trong 100 cặp kết hợp giữa B và A, có 82 cặp B>A, 8 ties và 10 cặp B<A. Tính `U_B`, probability-of-superiority và rank-biserial/Cliff delta.

### Bài 16 — Ties và median

Vì sao Mann–Whitney U không luôn là kiểm định hiệu median? Khi nhiều ties, tại sao cần xem `method="exact"`/`method="asymptotic"`?

### Bài 17 — Hoán vị

Với nA=nB=10, có bao nhiêu cách gán nhãn 10 B/10 A từ 20 quan sát? Điều kiện nào khiến permutation of raw labels đáng tin?

### Bài 18 — Bootstrap

Khi bootstrap hiệu mean hai nhóm độc lập, cần resample thế nào? Nếu hồ sơ cluster theo nhân viên, vì sao không nên bootstrap từng hồ sơ độc lập?

### Bài 19 — Paired difference

Trong tình huống độc lập before `[10,11,12,13,10,12,11,13]` và after `[9,10,11,11,10,11,10,12]`, tính vector hiệu before−after và mean hiệu.

### Bài 20 — Paired t statistic

Tính sample variance của hiệu, SE, t statistic và df cho paired t.

### Bài 21 — Paired CI

Với t critical khoảng 2,365 ở df=7, tính CI 95% của mean before−after và diễn giải dấu.

### Bài 22 — Chọn paired test

Tại sao `ttest_rel` phù hợp hơn `ttest_ind` với cặp thật? Nếu muốn dùng Wilcoxon signed-rank, phải kiểm tra thêm điều gì?

### Bài 23 — Conversion difference

Trong tình huống độc lập A=18/40, B=26/40 conversions, tính rate hai nhóm và hiệu B−A theo điểm phần trăm.

### Bài 24 — Odds vs risk

Tính odds ratio B/A, risk ratio B/A và mức tăng tương đối conversion B so A. Hai tỷ số có bằng nhau không?

### Bài 25 — Binary CI

Tính Wald SE và CI 95% xấp xỉ cho hiệu tỷ lệ B−A. Vì sao CI này chỉ dùng để minh họa ở n=40/nhóm và không là lựa chọn CI mặc định?

### Bài 26 — Multiple comparisons

Với 10 kiểm định null độc lập, mỗi cái có alpha 5%, xác suất có ít nhất một false positive là bao nhiêu? Nêu hai cách hạn chế multiple testing.

### Bài 27 — Sample-size planning

Một bài toán lập kế hoạch độc lập có `\delta=1` phút, `\sigma=2` phút, alpha 5%, power 80%, z≈1,96 và 0,84. Tính n mỗi nhóm xấp xỉ với công thức chuẩn, nêu hạn chế.

### Bài 28 — Composition bias

Một ví dụ độc lập: A có 80% hồ sơ dễ (mean 8) và 20% khó (mean16); B có 20% dễ và 80% khó, các mean trong mỗi loại không đổi. Tính mean A, B và standardized mean cho mix 50/50.

### Bài 29 — Missing/censoring

Quy trình A có 100/100 hồ sơ hoàn tất, B có 80/100 hoàn tất với 20 hồ sơ chưa xong. Nếu chỉ so time của 80 hồ sơ B đã hoàn tất, có thể kết luận B nhanh hơn A không? Cần đổi kế hoạch dữ liệu thế nào?

### Bài 30 — Viết báo cáo quản lý

Viết **6–8 câu** nêu estimand, sample n, mean/SD, hiệu B−A, Welch t/CI/p, assumptions và sensitivity tests, giới hạn nhân quả cùng khuyến nghị bước tiếp theo. Tránh gọi p-value là xác suất H0 đúng.

## 40. Đáp án và hướng tự đối chiếu

<details>
<summary>Mở đáp án chi tiết của 30 bài tập</summary>

**Bài 1:** Có **một** hồ sơ hoàn tất dù event log có ba bản ghi do retry. Phải xác định `case_id/order_id` duy nhất ở **grain hồ sơ**, trạng thái completed hợp lệ, thời gian bắt đầu và kết thúc đúng event time. Dedup/giải quyết version trước khi tính duration hoặc số quan sát. Ba event rows không thành ba đơn vị độc lập.

**Bài 2:** `n_A=n_B=10`, tổng A `100` phút, tổng B `130` phút. Mean A `100/10=\boxed{10}`, mean B `130/10=\boxed{13}` phút, hiệu `13-10=\boxed{+3\text{ phút}}`. Theo ý nghĩa của outcome, B **chậm hơn A trung bình ba phút trong mẫu**, không gọi là “cải thiện +3 phút”.

**Bài 3:** A sorted có vị trí 5 và 6 đều 10 ⇒ median **10**. B sorted có vị trí 5 là 13, vị trí 6 là 14 ⇒ median `(13+14)/2=\boxed{13{,}5}`. Hiệu sample medians `13{,}5-10=\boxed{3{,}5\text{ phút}}`. Đây không nhất thiết bằng hiệu mean hoặc estimand của Welch.

**Bài 4:** A có bốn giá trị 10, hai 9, hai 11, một 8, một 12. Tổng square deviations quanh mean 10: `4+2+0+2+4=\boxed{12}`. Sample variance `12/(10-1)=12/9=\boxed{1{,}3333}` phút²; sample SD `\sqrt{12/9}\approx\boxed{1{,}1547}` phút. Nếu dùng `ddof=0` sẽ là 12/10, **không** cùng estimator.

**Bài 5:** B mean 13 và square deviations `16+9+2+0+2+8+9=\boxed{46}`. Sample variance `46/9=\boxed{5{,}1111}` phút², SD `\sqrt{46/9}\approx\boxed{2{,}2608}` phút. Ratio variance `(46/9)/(12/9)=46/12\approx\boxed{3{,}8333}`. Sample B phân tán hơn; không tự suy ra quần thể B chắc chắn có phương sai lớn hơn.

**Bài 6:** `SE_W=\sqrt{(46/9)/10+(12/9)/10}=\sqrt{58/90}=\sqrt{29/45}\approx\boxed{0{,}8028}` **phút**. Đây là estimated standard error của **hiệu hai sample means** dưới mô hình Welch, không phải SD nhóm A hay B.

**Bài 7:** `t=(13-10)/\sqrt{29/45}=3/\sqrt{29/45}\approx\boxed{+3{,}737}` theo B−A. Nếu đổi thành A−B, t≈**−3,737**; với cùng null và **alternative hai phía**, p-value **không đổi**. Với alternative một phía, chiều thay đổi ý nghĩa tail.

**Bài 8:** Welch df:

\[
\nu=\frac{9(46+12)^2}{46^2+12^2}
=\frac{30276}{2260}\approx\boxed{13{,}3965}.
\]

Student pooled df `n_A+n_B-2=10+10-2=\boxed{18}`. Không dùng df18 để dựng Welch CI, ngay cả khi t statistic trùng do n bằng nhau.

**Bài 9:** Từ `\widehat\Delta=3`, SE≈0,8028, t critical≈2,16, margin≈`2{,}16\times0{,}8028=1{,}734`. CI95% ≈`[3-1{,}734,3+1{,}734]\approx\boxed{[1{,}27;4{,}73]\text{ phút}}`. Khoảng toàn dương gợi ý thời gian trung bình B lớn hơn A theo mô hình và population giả định, nhưng không xác lập nhân quả hay rằng từng hồ sơ B đều chậm hơn.

**Bài 10:** Pooled sample variance `s_p^2=(9\times46/9+9\times12/9)/(18)=(46+12)/18=\boxed{29/9}`. Pooled SD `s_p=\sqrt{29}/3\approx\boxed{1{,}7951}` phút. Student SE `s_p\sqrt{1/10+1/10}=\sqrt{29/45}=SE_W`, nên t statistic bằng nhau khi **n_A=n_B**, nhưng Student df18 và Welch df≈13,4 khác nhau.

**Bài 11:** **Không** với cả hai phát biểu. P-value là xác suất theo mô hình null thu được kết quả **ít nhất cực đoan như quan sát** trong phép kiểm định đã định nghĩa; không phải xác suất H0 đúng. Dữ liệu cho evidence thống kê về **khác biệt mean**, không chứng minh B **gây** khác biệt vì causal validity còn phụ thuộc phân bổ, confounders, attrition, clustering và đo lường.

**Bài 12:** Với Shapiro p=0,08 ở n=10, chỉ nói **“chưa bác bỏ normality”**, không chứng minh nhóm chuẩn. Với p=0,02, có bằng chứng chống mô hình phân phối chuẩn, nhưng **không tự vô hiệu hóa mọi t-test**; kiểm tra Q–Q, outliers, cỡ mẫu, độ bất cân bằng, business estimand và sensitivity. Không đổi primary test chỉ vì một p diagnostic.

**Bài 13:** **Không.** Brown–Forsythe p=0,20 không chứng minh phương sai bằng nhau; nhóm có thể thiếu power. Với estimand **hiệu arithmetic mean** hai nhóm **độc lập**, **Welch t-test** có lý do là lựa chọn primary mặc định, nhất là khi sample variances `46/9` và `12/9` chênh lệch đáng kể. Cần kiểm tra cả independence/data quality.

**Bài 14:** `s_p=\sqrt{29}/3\approx1{,}7951`; `d=3/s_p=9/\sqrt{29}\approx\boxed{1{,}6713}`. Với correction xấp xỉ `J=1-3/(4\times18-1)=68/71≈0{,}95775`, `g≈1{,}6713\times0{,}95775\approx\boxed{1{,}60}`. Nên báo thêm **mean difference +3 phút và Welch CI**: d/g chuẩn hóa không thay được mức rủi ro SLA có đơn vị phút.

**Bài 15:** `U_B=82+\tfrac12(8)=\boxed{86}`; probability with half-ties `86/100=\boxed{0{,}86}`; `\delta=(82-10)/100=\boxed{0{,}72}`. Đây là thống kê trên **100 tổ hợp giữa hai mẫu** (10×10), không có 100 quan sát độc lập mới. Khi so p-value phải xử lý tied ranks và chọn null phù hợp.

**Bài 16:** Mann–Whitney chủ yếu so ranks/phân phối theo giả thuyết, không nhất thiết chỉ so medians nếu **hình dạng/variance** khác. Nhiều ties làm công thức exact truyền thống không điều chỉnh tie phù hợp; `method="asymptotic"` thường có tie correction trong SciPy. Với mẫu nhỏ có ties, có thể nghiên cứu permutation đúng điều kiện, không gọi một p exact bất kỳ là chuẩn.

**Bài 17:** Số cách chia 20 đơn vị thành hai nhãn kích thước 10/10: `\binom{20}{10}=\boxed{184.756}`. Hoán vị nhãn raw observations đáng tin khi **exchangeability dưới null** phù hợp với phân bổ, và các đơn vị độc lập/tôn trọng block/cluster. Nếu variance khác hoặc lựa chọn B theo độ khó, permutation không tự đúng cho mean-null chỉ bằng việc trộn nhãn.

**Bài 18:** Với hai nhóm độc lập, mỗi bootstrap replicate phải **lấy mẫu có hoàn lại n_A từ A** và **n_B từ B**, rồi tính `\bar B^*-\bar A^*`. Nếu hồ sơ cluster theo nhân viên, resampling từng hồ sơ độc lập phá cấu trúc phụ thuộc, có thể làm CI quá hẹp; dùng resampling ở **cluster/assignment unit** nếu thiết kế và số cluster cho phép. Bootstrap không chữa missing/selection bias.

**Bài 19:** Các hiệu before−after là `\boxed{[1,1,1,2,0,1,1,1]}` phút, tổng **8**, mean `8/8=\boxed{1}` phút. Dương nghĩa là sau thay đổi **ít thời gian hơn trung bình** trong mẫu ghép cặp; không trộn các dòng paired này vào A/B độc lập.

**Bài 20:** Các hiệu lệch mean 1 là sáu 0, một +1 và một −1 ⇒ square deviations sum **2**. Sample variance `s_d^2=2/7`; `SE_d=\sqrt{(2/7)/8}=\sqrt{1/28}\approx\boxed{0{,}1890}`; `t=1/SE_d=\sqrt{28}\approx\boxed{5{,}2915}`, `df=8-1=\boxed7`. Phép kiểm định là trên **hiệu trong tám cặp**, không trên 16 quan sát rời rạc.

**Bài 21:** `CI95\%\approx1\pm2{,}365\sqrt{1/28}\approx\boxed{[0{,}55;1{,}45]\text{ phút}}`. Vì định nghĩa là **before−after**, CI dương gợi ý thời gian giảm sau thay đổi trong phạm vi thiết kế/giả định. Nó không tự loại hiệu ứng học tập/thời gian nếu thiết kế chỉ so trước–sau.

**Bài 22:** `ttest_rel` dùng **cùng pair_id**, phân tích `d_i` và covariance của hai lần đo, trong khi `ttest_ind` giả định độc lập không phù hợp. Wilcoxon signed-rank cần xem **độc lập giữa các cặp, phân phối hiệu và đối xứng, zero differences, ties**, đồng thời giải thích effect/estimand rank đúng; không tự là kiểm định mean difference.

**Bài 23:** A `18/40=\boxed{45\%}`, B `26/40=\boxed{65\%}`. Hiệu `65\%-45\%=\boxed{20\text{ điểm phần trăm}}` theo B−A, không phải “tăng 20% tương đối”. Đây là một **binary outcome**, không cùng bài duration.

**Bài 24:** Odds ratio B/A `(26/14)/(18/22)=(26\times22)/(14\times18)=572/252≈\boxed{2{,}2698}`. Risk ratio `(26/40)/(18/40)=0{,}65/0{,}45=\boxed{1{,}4444}`. Relative increase `(0{,}65-0{,}45)/0{,}45≈\boxed{44{,}44\%}`. Odds ratio **không bằng** risk ratio, nhất là khi sự kiện không hiếm.

**Bài 25:** `SE=\sqrt{0{,}65(0{,}35)/40+0{,}45(0{,}55)/40}=\sqrt{0{,}011875}\approx\boxed{0{,}1090}`. 95% Wald CI `0{,}20\pm1{,}96(0{,}1090)\approx\boxed{[-0{,}014;0{,}414]}`, tức khoảng −1,4 đến +41,4 điểm phần trăm, có chứa 0. Wald có thể coverage kém ở mẫu nhỏ/tỷ lệ cực đoan; để báo cáo nghiêm túc nên xem **Newcombe/Wilson/score** và thiết kế thật.

**Bài 26:** Dưới giả định 10 null đúng và các kiểm định độc lập, `P(\ge1\text{ false positive})=1-(1-0{,}05)^{10}=1-0{,}95^{10}\approx\boxed{40{,}1\%}`. Hạn chế bằng **định nghĩa primary comparison trước**, điều chỉnh **Holm/Bonferroni** cho FWER hoặc **BH/FDR** cho mục tiêu khám phá phù hợp. Trong dữ liệu có tương quan, công thức xác suất đơn giản cần diễn giải thận trọng.

**Bài 27:** `n\approx2(1{,}96+0{,}84)^2(2^2)/(1^2)=2(2{,}8)^2(4)=62{,}72` ⇒ làm tròn lên **≈63 hồ sơ mỗi nhóm**. Đây là **xấp xỉ normal** với n bằng và assumptions lập kế hoạch, chưa gồm t correction, unequal variances, cluster design, attrition và các yếu tố khác; không bảo đảm power thực đúng 80% với mọi phân phối.

**Bài 28:** Mean A `0{,}8(8)+0{,}2(16)=6{,}4+3{,}2=\boxed{9{,}6}` phút. Mean B `0{,}2(8)+0{,}8(16)=1{,}6+12{,}8=\boxed{14{,}4}` phút. Hiệu aggregate **4,8 phút** chỉ do B nhận nhiều hồ sơ khó; standardized mix 50/50 cho mỗi quy trình `0{,}5(8)+0{,}5(16)=\boxed{12}` phút, không khác nhau trong từng nhóm độ khó.

**Bài 29:** **Không thể kết luận** B nhanh hơn chỉ từ 80 completed cases; 20 hồ sơ còn pending có thể là những ca lâu nhất, gây **selection/survivorship bias**. Cần định nghĩa population tất cả hồ sơ được nhận, theo dõi đầy đủ outcome/mốc thời gian, kiểm tra tính phụ thuộc và cân nhắc **time-to-completion with right censoring**, tỷ lệ hoàn tất trong SLA/cửa sổ hoặc mô hình thích hợp. Không gán duration pending =0 hay tùy tiện loại họ khỏi câu hỏi về mọi hồ sơ.

**Bài 30:** Một đoạn báo cáo minh họa: “Chúng tôi so sánh **thời gian xử lý trung bình theo hồ sơ hoàn tất** giữa hai nhóm độc lập A và B, mỗi nhóm **10 hồ sơ**, theo chiều `\mu_B-\mu_A`; thời gian thấp hơn là tốt hơn. Mean A là **10 phút** (SD≈**1,15**) và mean B **13 phút** (SD≈**2,26**), hiệu mẫu B−A là **+3 phút**. Welch t-test hai phía cho `t≈3,74`, df≈**13,40**, **p<0,01**, với CI 95% hiệu mean xấp xỉ **1,27–4,73 phút**. Diagnostics về hình dạng, độ phân tán, ties và nguồn dữ liệu cần được báo cùng kết quả; Levene/Shapiro không phải bằng chứng các giả định đã được xác nhận hoàn toàn. Có thể so sensitivity bằng Mann–Whitney, bootstrap/permutation hoặc trimmed mean nếu estimand và điều kiện phù hợp, **không chọn p nhỏ nhất**. Kết quả cho thấy B chậm hơn trong mẫu nhưng chưa chứng minh quy trình B gây chậm nếu chưa xác nhận phân bổ độc lập, độ khó hồ sơ, missing và clustering. Trước khi thay đổi vận hành, cần xác minh metric contract/SLA, điều tra cơ cấu hồ sơ, thu thập mẫu đủ mạnh hoặc thiết kế thử nghiệm được kiểm soát và đo thêm tác động chất lượng.”

</details>

## 41. Checklist khi dùng SciPy so sánh hai nhóm

- [ ] Câu hỏi kinh doanh, biến kết quả và **đơn vị đo** được viết cụ thể.
- [ ] Đã xác định estimand: hiệu **mean**, median, rank effect, tỷ lệ hay causal effect?
- [ ] Chốt chiều `B−A` và ý nghĩa dấu dương/âm.
- [ ] Chốt primary hypothesis và **hai phía/một phía** trước khi nhìn dữ liệu.
- [ ] Đã mô tả population và cách chọn mẫu/khả năng suy rộng.
- [ ] Mỗi `case_id` được đếm một lần; không dùng raw status log làm độc lập giả.
- [ ] Biết hai nhóm **independent** hay **paired**; có pair ID nếu paired.
- [ ] Xem clustering theo nhân viên, khách hàng, địa bàn, ca hoặc thời gian.
- [ ] Kiểm tra assignment/randomization trước khi cân nhắc kết luận nhân quả.
- [ ] Đã có policy cho pending/censored/missing observations.
- [ ] Duration/metric có thang đo hợp lệ, đơn vị phút không nhầm giây.
- [ ] Đã kiểm tra negative durations, duplicate, extreme values, backfill.
- [ ] Báo `n`, mean, median, SD (`ddof=1`), range và hình dạng từng nhóm.
- [ ] Có biểu đồ raw/boxplot/Q–Q phù hợp, không chỉ một p diagnostic.
- [ ] Không coi Shapiro p≥0,05 là dữ liệu chắc chắn chuẩn.
- [ ] Không coi Levene p≥0,05 là quần thể chắc chắn cùng variance.
- [ ] Với **hiệu mean độc lập**, Welch là primary có lý do (`equal_var=False`).
- [ ] Với **before/after trong cặp**, kiểm tra assumptions của **hiệu trong cặp** và dùng paired t phù hợp.
- [ ] Với dữ liệu nhị phân, dùng phép kiểm định hai tỷ lệ/bảng 2×2 phù hợp, không lấy t của thời gian.
- [ ] Đã ghi rõ `alternative="two-sided"/"greater"/"less"` và tại sao.
- [ ] Có SE, df, hiệu mean thô và **CI**; không chỉ in p-value.
- [ ] CI và p sử dụng **cùng quy tắc hướng nhóm/alpha/model**.
- [ ] Diễn giải đúng p-value, không gọi xác suất H0 đúng.
- [ ] Không kết luận equality chỉ vì p≥0,05; dùng equivalence design nếu đó là mục tiêu.
- [ ] Có minimum practically important difference / SLA threshold.
- [ ] Effect size Cohen d/g (nếu có) ghi rõ pooled SD/assumptions.
- [ ] Khi dùng Mann–Whitney, không tự gọi thành kiểm định median nếu shape khác.
- [ ] Với ties/zero values, kiểm tra thuật toán exact/asymptotic có phù hợp.
- [ ] Khi dùng permutation, kiểm tra exchangeability và randomization unit.
- [ ] Khi dùng bootstrap, resample đúng cấp: independent groups/pairs/clusters.
- [ ] Sensitivity tests không được trở thành “chọn p-value đẹp nhất”.
- [ ] Khi transform log hoặc trim, đã ghi **estimand mới**.
- [ ] Multiple comparisons có plan, primary/exploratory và correction phù hợp.
- [ ] Sample size/power được tính **trước** thu thập dữ liệu dựa trên effect quan trọng.
- [ ] Tránh optional stopping/peeking và post-hoc one-sided testing.
- [ ] Có đánh giá confounding, composition, selection và data quality.
- [ ] Các ví dụ độc lập **không** được cộng chung denominator/dataset.
- [ ] SciPy/NumPy version, random seed, alternative, method và na handling được lưu để tái lập.
- [ ] Báo cáo có scope, CI, p, tác động thực tế, bất định và hạn chế nhân quả.

## 42. Ghi nhớ

Để so hai nhóm bằng SciPy có căn cứ, cần trả lời **năm câu hỏi trước khi chạy test**: **đơn vị quan sát là gì**, **hai nhóm độc lập hay ghép cặp**, **muốn so mean/rank/tỷ lệ**, **nguồn và thiết kế có hỗ trợ giả định không**, và **khác biệt bao nhiêu thì quan trọng trong kinh doanh**?

Với **hai nhóm độc lập** và estimand hiệu trung bình, Welch t-test thường là primary thực dụng:

\[
\boxed{
\widehat\Delta=\bar B-\bar A,\quad
SE_W=\sqrt{\frac{s_B^2}{n_B}+\frac{s_A^2}{n_A}},\quad
t_W=\frac{\widehat\Delta}{SE_W}.
}
\]

Trong bộ A/B tổng hợp:

- `n_A=n_B=10` hồ sơ, mean A **10 phút**, mean B **13 phút**.
- Hiệu `\widehat\Delta_{B-A}=\boxed{+3}` phút, B **chậm hơn** trong mẫu.
- Variance A **12/9**, B **46/9** phút²; Welch không đòi giả định hai variances bằng nhau.
- Welch t ≈ **3,74**, df ≈ **13,40**, p hai phía **<0,01**, CI 95% khoảng **[1,27;4,73] phút**.
- Mann–Whitney U(B,A)=**86**, rank probability with half-ties=**0,86**; phép này **không tự đo hiệu mean** và không tự kiểm định median trong mọi phân phối.

Với **dữ liệu ghép cặp**, phân tích **hiệu trong từng cặp** (`ttest_rel`), còn **chuyển đổi 0/1** cần kiểm định tỷ lệ/bảng 2×2. Shapiro/Levene là **công cụ chẩn đoán**, không chứng minh giả định bằng một p-value. Bootstrap, permutation và robust test có điều kiện sử dụng riêng; không một công cụ nào sửa được duplicate, confounding, clustering hoặc missingness.

Một kết quả “có ý nghĩa thống kê” **không tự chứng minh** lợi ích nhân quả. Quy trình **DATA_ANALYTICS** nên là **chốt câu hỏi/estimand → kiểm tra grain/design/missing → mô tả mean/SD/shape → chọn primary test phù hợp → kiểm tra giả định và sensitivity → báo hiệu thô/CI/p/effect size → diễn giải theo ngưỡng kinh doanh và giới hạn nhân quả → khuyến nghị nghiên cứu/kiểm chứng tiếp theo**. Giá trị của phân tích không nằm ở việc luôn tìm được p nhỏ hơn 0,05, mà ở chỗ tránh đưa ra quyết định quá tự tin từ dữ liệu và giả định chưa được hiểu đúng.
