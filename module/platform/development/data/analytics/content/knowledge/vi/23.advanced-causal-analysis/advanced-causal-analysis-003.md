# Đánh giá cân bằng sau ghép cặp và nguy cơ nhiễu chưa quan sát

## Mục tiêu học tập

Trong chương **Phân tích nhân quả nâng cao** của module **DATA_ANALYTICS**, một nhóm phân tích có thể ghép những người dùng đã tiếp xúc với tính năng mới với những người dùng chưa tiếp xúc nhưng có đặc điểm trước can thiệp tương tự. Nếu mô hình ghép cặp chạy thành công, liệu đã đủ bằng chứng để khẳng định khác biệt outcome là **tác động nhân quả**?

**Chưa.** Ghép cặp (*matching*) có thể cải thiện tính so sánh về **các biến đã đo và được dùng để ghép**. Nó không tự loại bỏ **yếu tố gây nhiễu chưa quan sát** (*unobserved/unmeasured confounding*), không bảo đảm mọi người có đối chứng phù hợp, và không thay thế kiểm tra thiết kế nghiên cứu.

Bài học giúp bạn:

1. Xác định **can thiệp, outcome, đơn vị, thời điểm t0 và đại lượng tác động** như ATT trước khi ghép.
2. Đánh giá cân bằng của **biến trước can thiệp** bằng **standardized mean difference (SMD)**, tỷ số phương sai, phân phối và biểu đồ.
3. Phân biệt **cân bằng tốt**, **overlap/positivity**, **độ đại diện của mẫu ghép** và **khả năng nhận dạng nhân quả**.
4. Nhận diện sai lầm khi **dùng p-value để kiểm tra cân bằng**, ghép trên biến hậu can thiệp hoặc chỉ chọn cách ghép có outcome thuận lợi.
5. Diễn giải chênh lệch outcome của các cặp được ghép, hiểu giới hạn của **ước lượng sai số chuẩn và khoảng tin cậy** sau matching.
6. Làm một phân tích nhạy cảm kiểu **Rosenbaum bounds** để thấy giả định về **nhiễu ẩn** có thể thay đổi kết luận của một phép kiểm định theo cặp.
7. Thực hành với **Python và R**, từ dữ liệu giả lập tới báo cáo cân bằng, minh họa bias còn lại và khuyến nghị có căn cứ.

> **Toàn bộ ví dụ và số liệu đều là giả lập để đào tạo.** Bài có một biến ẩn chỉ người tạo dữ liệu mô phỏng biết; nhà phân tích thực tế không được giả định mình quan sát được biến ấy. Một kết quả thống kê từ bộ dữ liệu được tạo có chủ ý **không phải bằng chứng thực nghiệm về tác động sản phẩm thật**.

## 1. Bài toán nhân quả: tác động của một gợi ý lịch đặt

Giả sử một nền tảng cho thuê triển khai thử một **gợi ý lịch đặt** cho một số người dùng. Tính năng không được phân bổ ngẫu nhiên: những người dùng có nhu cầu mạnh có thể được hệ thống ưu tiên hiển thị gợi ý.

Câu hỏi là:

> “Gợi ý lịch đặt có làm tăng **điểm hoạt động trong bảy ngày sau thời điểm đủ điều kiện** đối với những người đã nhận gợi ý không?”

Cần chốt thiết kế:

| Thành phần | Định nghĩa |
| --- | --- |
| **Đơn vị** | Một **user_id** xuất hiện đúng một lần trong phân tích |
| **Thời điểm t0** | Ngay trước khi quyết định hiển thị gợi ý |
| **T=1** | Người dùng được hiển thị gợi ý tại t0 |
| **T=0** | Người dùng không được hiển thị tại t0 |
| **Y** | **post7d_score**: điểm hoạt động trong bảy ngày sau t0, đơn vị **điểm/người** |
| **X trước t0** | tenure_months, pre7d_sessions, pre30d_spend_kvnd, channel |
| **Đại lượng mục tiêu** | ATT — tác động trung bình trên **những người thực sự được nhận gợi ý** |
| **Thiết kế** | Quan sát, không phải A/B ngẫu nhiên |

Những biến X trên là **thông tin được giả định đã tồn tại trước t0**. Trong dữ liệu thật, phải xác minh bằng timestamp và quy tắc thu thập chứ không chỉ tin tên cột.

### 1.1. Ký hiệu kết quả tiềm năng

Với người dùng i:

- \(Y_i(1)\): điểm hoạt động mà người đó **sẽ có nếu nhận** gợi ý.
- \(Y_i(0)\): điểm hoạt động mà người đó **sẽ có nếu không nhận** gợi ý.

Ta quan sát:

\[
Y_i=T_iY_i(1)+(1-T_i)Y_i(0).
\]

Không thể quan sát đồng thời **cả hai kết quả tiềm năng của cùng một người tại cùng một thời điểm và điều kiện**. Đây là vấn đề cơ bản của suy luận nhân quả.

**Average treatment effect on the treated (ATT):**

\[
\boxed{
ATT=E[Y(1)-Y(0)\mid T=1].
}
\]

ATT khác **ATE**:

\[
ATE=E[Y(1)-Y(0)].
\]

Ghép đối chứng cho người đã nhận gợi ý thường nhằm ước lượng **ATT trên người được can thiệp mà có đối chứng phù hợp**. Nếu phải bỏ người được can thiệp vì thiếu đối chứng, estimand thực tế có thể thành **ATT trên tập được ghép**, không còn tự động là ATT cho mọi người được can thiệp.

### 1.2. Ba giả định nền tảng trước khi gọi đó là tác động

Một cách diễn đạt thường dùng:

**Consistency / can thiệp được định nghĩa rõ:** outcome quan sát tương ứng với kết quả tiềm năng của trạng thái thực nhận. “Nhận gợi ý” phải đủ cụ thể về phiên bản, liều lượng, thời điểm, và không có các phiên bản can thiệp gây tác động khác nhau mà ta không phân biệt.

**No interference:** việc một người nhận gợi ý không làm thay đổi outcome của người khác trong phạm vi mô hình. Trên nền tảng có cạnh tranh tài nguyên, hiệu ứng lan tỏa hoặc giới thiệu bạn bè, giả định này có thể không đúng.

**Conditional exchangeability / không nhiễu sau khi điều chỉnh X:**

\[
\bigl(Y(0),Y(1)\bigr)\perp T\mid X.
\]

Nghĩa là **sau khi điều kiện trên các biến X trước can thiệp**, việc ai nhận gợi ý không còn liên quan tới các kết quả tiềm năng. **Matching không kiểm chứng được giả định này chỉ bằng cân bằng X**.

**Positivity / overlap:** những cấu hình X cần so sánh phải có cơ hội hợp lý nhận cả T=0 và T=1. Với mục tiêu ATT, đặc biệt cần có đối chứng T=0 ở **miền X của người được can thiệp**.

Nếu các giả định này không hợp lý, chênh lệch sau matching có thể vẫn là **liên hệ quan sát** chứ không phải tác động nhân quả đã nhận dạng.

## 2. Matching đang cố sửa vấn đề gì?

Trong dữ liệu quan sát, người nhận gợi ý có thể:

- Đã dùng nền tảng lâu hơn.
- Mở nhiều phiên trước t0 hơn.
- Có lịch sử chi tiêu cao hơn.
- Thuộc những kênh khác đối chứng.
- Có **mức độ khẩn cấp hoặc động lực đặt dịch vụ** mà hệ thống không đo được.

Nếu trực tiếp trừ:

\[
E[Y\mid T=1]-E[Y\mid T=0],
\]

khác biệt này có thể gồm **tác động điều trị, khác biệt trước can thiệp và nhiễu ẩn**.

**Matching** chọn hoặc gán trọng số các đối chứng sao cho họ có đặc điểm X trước can thiệp tương tự người được can thiệp. Ví dụ:

- **Exact matching:** ghép khi tất cả biến được chỉ định bằng nhau.
- **Coarsened exact matching:** ghép theo các khoảng/nhóm đã phân mức từ trước.
- **Nearest-neighbor matching:** ghép theo khoảng cách trong không gian X hoặc **propensity score**.
- **Caliper matching:** chỉ cho phép ghép nếu khoảng cách không vượt ngưỡng đã xác định.
- **Matching with/without replacement:** một đối chứng có thể được dùng lặp lại hoặc chỉ được dùng một lần.
- **Mahalanobis distance:** khoảng cách có xét ma trận hiệp phương sai các predictor.

**Không có phương pháp ghép nào tự động “xóa nhiễu ẩn”.** Mỗi lựa chọn có trade-off về độ cân bằng, kích thước mẫu, overlap và estimand.

### 2.1. Thời điểm biến được đo quan trọng hơn tên biến

Một biến như **pre7d_sessions** có thể là biến trước can thiệp nếu nó đo **bảy ngày trước t0**. Nhưng cùng tên ấy, nếu pipeline lấy số phiên của **bảy ngày sau t0**, thì đó là outcome trung gian/hậu can thiệp.

**Không ghép trên biến hậu can thiệp** như số lần bấm gợi ý, số booking sau gợi ý, tiền chi sau gợi ý; làm vậy có thể **chặn một phần tác động** hoặc mở đường nhiễu qua collider.

## 3. Bộ dữ liệu giả lập: 12 người nhận gợi ý và 24 đối chứng

Để học cả cân bằng và nguy cơ nhiễu chưa quan sát, ta cố ý tạo dữ liệu nhỏ có thể kiểm tra bằng tay:

- **12 người được can thiệp**: T01–T12.
- **24 người không được can thiệp**: C01–C12 và E01–E12.
- Có **12 đối chứng C** có đúng cùng X trước can thiệp với 12 người T tương ứng.
- Có **12 đối chứng E** với X khác biệt; chúng giúp thể hiện mất cân bằng trong nhóm chưa ghép.
- Mỗi user_id chỉ xuất hiện một lần.

Các X trước t0:

| Biến | Đơn vị | Người T01–T12 | Đối chứng E01–E12 |
| --- | --- | --- | --- |
| **tenure_months** | Tháng | 6, 8, ..., 28 | 1–5 tháng, lặp theo danh sách minh họa |
| **pre7d_sessions** | Phiên/người trong 7 ngày trước t0 | 1,1,2,2,...,6,6 | Phần lớn 0, một số 1 |
| **pre30d_spend_kvnd** | Nghìn VND/người trong 30 ngày trước t0 | 100,125,...,375 | 10,20,...,120 |
| **channel** | App hoặc Web | 6 App, 6 Web | 12 Web |

Đối chứng C01–C12 có **cùng đúng bốn biến X** với người T tương ứng.

### 3.1. Một yếu tố ẩn trong cơ chế mô phỏng

Người tạo bộ dữ liệu biết một biến:

\[
U=\text{priority\_hidden}\in\{0,1\},
\]

đại diện cho **mức nhu cầu/động lực đặt cao chưa được hệ thống đo**.

Trong dữ liệu giả lập:

- Trong 12 người T, **10 người có U=1** và **2 người có U=0**.
- Trong 12 người C đã chọn ghép, **2 người có U=1** và **10 người có U=0**.
- Các đối chứng E có U=0.

Outcome được tạo theo:

\[
\begin{aligned}
Y_i(0)={}&20
+0{,}5\,tenure_i
+2\,pre7d_i\\
&+0{,}02\,spend_i
+1\,\mathbf{1}(channel_i=App)
+5U_i.
\end{aligned}
\]

Đặt tác động nhân quả thật trong thế giới giả lập:

\[
\boxed{Y_i(1)=Y_i(0)+3\ \text{điểm}.}
\]

Vì hiệu bằng +3 với mọi người, **ATT thật trong mô phỏng = +3 điểm/người**.

Nhưng **U ảnh hưởng cả xác suất ai nhận gợi ý và outcome**. Nhà phân tích bình thường **không quan sát được U**, nên không thể điều chỉnh U chỉ bằng X.

**Quan trọng:** Biến U và \(Y(0)\) ở đây chỉ do người thiết kế mô phỏng giữ làm **ground truth**. Khi ghép và đánh giá cân bằng, ta cố ý tạo bảng **chỉ chứa các biến quan sát được**; không được lấy U ra để “làm đẹp” phân tích.

### 3.2. Tạo dữ liệu đầy đủ trong Python

Khối sau chạy độc lập, không cần file CSV hay dữ liệu nội bộ.

~~~python
import numpy as np
import pandas as pd

profiles = []

for i in range(12):
    profiles.append({
        "tenure_months": 6 + 2*i,
        "pre7d_sessions": 1 + i//2,
        "pre30d_spend_kvnd": 100 + 25*i,
        "channel": "App" if i < 6 else "Web",
    })

extra_tenure = [1, 2, 3, 4, 5, 1, 2, 3, 4, 5, 1, 2]
rows = []

def add_user(user_id, treatment, x, hidden_priority):
    # Chỉ phục vụ tạo ground truth của bài học.
    y0_truth = (
        20
        + 0.5 * x["tenure_months"]
        + 2.0 * x["pre7d_sessions"]
        + 0.02 * x["pre30d_spend_kvnd"]
        + float(x["channel"] == "App")
        + 5.0 * hidden_priority
    )

    rows.append({
        "user_id": user_id,
        "treatment": treatment,
        **x,
        "priority_hidden": hidden_priority,
        "y0_truth": y0_truth,
        "post7d_score": y0_truth + 3.0 * treatment,
    })

for i, x in enumerate(profiles):
    # T và C có cùng đặc điểm đo được.
    add_user(
        f"T{i+1:02d}", 1, x,
        hidden_priority=int(i < 10),
    )
    add_user(
        f"C{i+1:02d}", 0, x,
        hidden_priority=int(i >= 10),
    )

for j in range(12):
    extra_x = {
        "tenure_months": extra_tenure[j],
        "pre7d_sessions": int(j % 3 == 2),
        "pre30d_spend_kvnd": 10 + 10*j,
        "channel": "Web",
    }
    add_user(
        f"E{j+1:02d}", 0, extra_x,
        hidden_priority=0,
    )

simulated_truth = pd.DataFrame(rows)

# Đây là bảng nhà phân tích có thể quan sát.
observed = simulated_truth.drop(
    columns=["priority_hidden", "y0_truth"]
).copy()

assert len(observed) == 36
assert observed["user_id"].is_unique
assert observed["treatment"].sum() == 12
assert (observed["treatment"] == 0).sum() == 24
assert not {"priority_hidden", "y0_truth"} & set(observed.columns)

print(observed.head())
~~~

**Không dùng user_id như một predictor liên tục**, không dùng chính post7d_score để chọn đối chứng, và không đưa hidden_priority vào quy trình matching. Dòng T01/C01 được thiết kế trùng X phục vụ giảng dạy, **không phải quy tắc rằng người có ID tương tự ngoài đời có thể ghép**.

## 4. Kiểm tra cân bằng trước ghép: standardized mean difference

Một phương pháp phổ biến để kiểm tra **covariate balance** là **standardized mean difference (SMD)**.

Với predictor X, trung bình nhóm can thiệp và đối chứng:

\[
\bar X_T,\quad \bar X_C.
\]

Đặt độ lệch chuẩn tham chiếu:

\[
s_{\mathrm{ref}}
=\sqrt{\frac{s_{T,\mathrm{pre}}^2+s_{C,\mathrm{pre}}^2}{2}}.
\]

**SMD có dấu** được tính:

\[
\boxed{
SMD(X)=\frac{\bar X_T-\bar X_C}{s_{\mathrm{ref}}}.
}
\]

Ở đây ta dùng **độ lệch chuẩn tính trên mẫu chưa ghép làm mẫu số tham chiếu cố định** cho cả trước và sau ghép. Việc cố định mẫu số giúp thay đổi SMD phản ánh **mức chênh trung bình**, không bị ảnh hưởng cơ học bởi thay đổi độ phân tán sau khi chọn mẫu.

**Đối với biến nhị phân**, có thể tạo biến giả \(I(channel=App)\) rồi tính SMD như biến 0/1. Có nhiều quy ước chuẩn hóa nhị phân khác nhau; khi so hai báo cáo phải kiểm tra chúng dùng cùng công thức.

### 4.1. Vì sao không chỉ dùng phép thử t hoặc p-value để kiểm tra cân bằng?

Một kiểm định “hai nhóm có mean khác nhau không?” phụ thuộc **cỡ mẫu**:

- Mẫu nhỏ: p-value có thể lớn dù chênh lệch thực tế đáng kể.
- Mẫu rất lớn: p-value có thể rất nhỏ dù chênh lệch mức độ nhỏ.
- Sau matching, cấu trúc **cặp và chọn mẫu** cũng ảnh hưởng cách tính p-value.

Cân bằng là câu hỏi về **độ lớn của khác biệt X**, không phải tìm bằng chứng “khác biệt có ý nghĩa thống kê” ở X. Vì vậy, **SMD, phân phối, tỷ số phương sai và đồ thị** thường hữu ích hơn p-value cho chẩn đoán.

### 4.2. Tình trạng trước ghép trong bộ 36 người

| Biến X | Mean nhóm T (n=12) | Mean nhóm C toàn bộ (n=24) | SMD trước ghép, xấp xỉ |
| --- | ---: | ---: | ---: |
| **tenure_months** | 17,00 | 9,875 | **+0,881** |
| **pre7d_sessions** | 3,50 | 1,917 | **+0,821** |
| **pre30d_spend_kvnd** | 237,50 | 151,25 | **+0,854** |
| **is_app** | 0,50 | 0,25 | **+0,517** |

Các giá trị SMD cao có nghĩa nhóm đã được can thiệp có đặc điểm quan sát khác đáng kể đối chứng chưa ghép. Đây là lý do có thể muốn **tái thiết kế tập so sánh**.

**Quy ước thực hành:** \(|SMD|<0{,}1\) thường được dùng như **ngưỡng chẩn đoán kinh nghiệm**, **không phải chứng minh hết confounding** hoặc một chuẩn bảo đảm mọi nghiên cứu đúng. Một số bài toán cần ngưỡng chặt hơn, kiểm tra biến dự báo outcome mạnh, tương tác, đuôi và phân nhóm cụ thể.

### 4.3. Đo cân bằng bằng cùng mẫu số

~~~python
import numpy as np
import pandas as pd

def vector(df, variable):
    if variable == "is_app":
        return (df["channel"] == "App").astype(float).to_numpy()
    return df[variable].astype(float).to_numpy()

def smd_with_reference(group_t, group_c, variable,
                       reference_t, reference_c):
    x_t = vector(group_t, variable)
    x_c = vector(group_c, variable)
    r_t = vector(reference_t, variable)
    r_c = vector(reference_c, variable)

    variance_ref = (
        np.var(r_t, ddof=1) + np.var(r_c, ddof=1)
    ) / 2

    if variance_ref == 0:
        # Không thể chuẩn hóa chênh mean khi variance ref = 0.
        # Trường hợp hai mean bằng nhau đánh dấu 0 theo quy ước,
        # còn mean khác nhau cần flag riêng.
        return 0.0 if np.isclose(x_t.mean(), x_c.mean()) else np.nan

    return (x_t.mean() - x_c.mean()) / np.sqrt(variance_ref)

treated_before = observed.loc[observed["treatment"] == 1]
control_before = observed.loc[observed["treatment"] == 0]

variables = [
    "tenure_months",
    "pre7d_sessions",
    "pre30d_spend_kvnd",
    "is_app",
]

for col in variables:
    value = smd_with_reference(
        treated_before, control_before, col,
        treated_before, control_before,
    )
    print(f"{col:24s}: SMD before = {value:+.3f}")
~~~

**SMD là thước đo không thứ nguyên**, giúp so covariate có đơn vị khác nhau. Tuy nhiên, **SMD nhỏ của mean không đảm bảo toàn bộ phân phối cân bằng**, nhất là khi các nhóm có đuôi rất khác nhau.

## 5. Ghép cặp theo X trước can thiệp và đánh giá lại

Trong ví dụ, mỗi người T có đúng một đối chứng C với cùng bốn biến X, nên ta dùng **exact 1:1 matching không hoàn lại**.

Các khóa:

\[
X=(tenure,\ pre7d,\ pre30d\_spend,\ channel).
\]

Với dữ liệu thật, exact matching trên nhiều predictor liên tục thường khó tìm đủ đối chứng; ví dụ được thiết kế để làm rõ **khác biệt giữa cân bằng X và nhiễu ẩn**, không phải để nói exact matching luôn tối ưu.

### 5.1. Code ghép theo X, không ghép dựa trên outcome

~~~python
match_keys = [
    "tenure_months",
    "pre7d_sessions",
    "pre30d_spend_kvnd",
    "channel",
]

treated = observed.loc[
    observed["treatment"] == 1,
    ["user_id", "post7d_score", *match_keys],
].copy()

controls = observed.loc[
    observed["treatment"] == 0,
    ["user_id", "post7d_score", *match_keys],
].copy()

assert not treated.duplicated(match_keys).any()
assert not controls.duplicated(match_keys).any()

pairs = treated.merge(
    controls,
    on=match_keys,
    how="inner",
    suffixes=("_treated", "_control"),
    validate="one_to_one",
)

assert len(pairs) == 12
assert pairs["user_id_treated"].is_unique
assert pairs["user_id_control"].is_unique

print(pairs[[
    "user_id_treated",
    "user_id_control",
    *match_keys,
]].to_string(index=False))
~~~

**Bảo vệ quan trọng:** việc có **12 cặp** là đặc tính của bộ giả lập. Trong dữ liệu thật, nếu không ghép được mọi người T, phải báo **số T bị loại, đặc điểm của T bị loại và quần thể mà kết quả còn áp dụng**.

**Không được** gán một đối chứng xa nhất có thể chỉ để giữ đủ n. Nếu ngoài vùng common support, lựa chọn đúng có thể là **không ước lượng tác động cho nhóm đó bằng phương pháp hiện tại**.

### 5.2. So cân bằng trước và sau ghép

~~~python
lookup = observed.set_index("user_id")

treated_after = lookup.loc[
    pairs["user_id_treated"]
].reset_index()

control_after = lookup.loc[
    pairs["user_id_control"]
].reset_index()

balance_rows = []

for col in variables:
    before = smd_with_reference(
        treated_before, control_before, col,
        treated_before, control_before,
    )
    after = smd_with_reference(
        treated_after, control_after, col,
        treated_before, control_before,
    )

    balance_rows.append({
        "variable": col,
        "smd_before": before,
        "smd_after": after,
        "abs_smd_after": abs(after),
    })

balance_table = pd.DataFrame(balance_rows)

print(balance_table.to_string(index=False))

assert len(treated_after) == len(control_after) == 12
assert np.allclose(balance_table["smd_after"], 0.0)
~~~

### 5.3. Kết quả cân bằng

| Biến X | \(|SMD|\) trước | \(|SMD|\) sau |
| --- | ---: | ---: |
| **tenure_months** | 0,881 | **0,000** |
| **pre7d_sessions** | 0,821 | **0,000** |
| **pre30d_spend_kvnd** | 0,854 | **0,000** |
| **is_app** | 0,517 | **0,000** |

Tất cả SMD sau ghép bằng 0 vì X của từng cặp **trùng khớp chính xác**.

Điều này cho phép một kết luận **hẹp nhưng đúng**:

> “Trong 12 cặp được tạo, bốn biến trước can thiệp **đã đo** và **đã dùng để ghép** có cùng phân phối biên giữa nhóm nhận gợi ý và đối chứng.”

Nó **không** cho phép kết luận “hai nhóm không còn bất kỳ confounding nào” vì biến U **không nằm trong dữ liệu quan sát**.

### 5.4. Love plot: đồ thị SMD trước/sau

~~~python
import matplotlib.pyplot as plt

chart = balance_table.sort_values(
    "abs_smd_after", ascending=True
).reset_index(drop=True)

fig, ax = plt.subplots(figsize=(9, 4.5))
positions = np.arange(len(chart))

ax.scatter(
    np.abs(chart["smd_before"]),
    positions,
    label="Trước ghép"
)
ax.scatter(
    np.abs(chart["smd_after"]),
    positions,
    label="Sau ghép"
)

ax.axvline(0.1, linestyle="--", label="Ngưỡng tham khảo |SMD|=0.1")
ax.set_yticks(positions)
ax.set_yticklabels(chart["variable"])
ax.set(
    xlabel="Absolute standardized mean difference",
    ylabel="Covariate trước can thiệp",
    title="Cân bằng covariate trước và sau matching"
)
ax.legend()
plt.tight_layout()
plt.show()
~~~

**Không tô xanh toàn bộ báo cáo chỉ vì các chấm sau ghép nằm bên trái ngưỡng 0,1.** Đó chỉ là chẩn đoán bốn predictor đã chọn, chưa phải kiểm định giả định không nhiễu.

## 6. SMD bằng 0 chưa đủ: kiểm tra phân phối, variance và overlap

Đặc biệt trong dữ liệu thật, hai nhóm có thể có **mean bằng nhau** nhưng phân phối rất khác nhau.

Ví dụ minh họa độc lập:

- Nhóm T có predictor \([0,0,10,10]\), mean = 5.
- Nhóm C có predictor \([4,4,6,6]\), mean = 5.

SMD của mean bằng 0, nhưng nhóm T tập trung ở **hai đầu** còn C ở **giữa**. Một quan hệ outcome **phi tuyến theo predictor** có thể tạo bias dù mean cân bằng.

### 6.1. Kiểm tra thêm ngoài SMD

| Chẩn đoán | Giúp phát hiện | Giới hạn |
| --- | --- | --- |
| **SMD của mean** | Chênh lệch trung bình chuẩn hóa | Không mô tả hết đuôi, đa đỉnh hoặc interaction |
| **Variance ratio** | Hai nhóm khác độ phân tán | Không thay thế kiểm tra vị trí và hình dạng |
| **Quantile / eCDF** | Khác trung vị, P10/P90 và phân phối | Mẫu nhỏ gây bước nhảy, cần đọc bối cảnh |
| **Kolmogorov–Smirnov statistic** | Khoảng cách tối đa giữa hai eCDF | Không phải chứng chỉ không nhiễu |
| **Balance theo interaction** | Cấu trúc chung như tenure×channel | Số tổ hợp có thể nhỏ và ít dữ liệu |
| **Histogram / density plot** | Đuôi và common support | Nhạy cách chia bin hoặc bandwidth |
| **Overlap / propensity score** | Vùng thiếu đối chứng có thể so | Propensity được ước lượng, không bao trùm biến chưa đo |

**Variance ratio** thường được tính:

\[
VR(X)=\frac{Var(X\mid T=1,\ matched)}
{Var(X\mid T=0,\ matched)}.
\]

Ở ví dụ exact matching, hai phân phối X giống nhau nên **VR=1** cho các X có phương sai khác 0. Nhưng trong một nghiên cứu khác, nếu cả hai nhóm đều có **phương sai bằng 0**, VR không xác định; phải báo **not applicable**, không đặt nó bằng 1 tùy ý.

### 6.2. Code kiểm tra variance ratio và quantile

~~~python
from scipy.stats import ks_2samp

for col in [
    "tenure_months",
    "pre7d_sessions",
    "pre30d_spend_kvnd",
]:
    x_t = treated_after[col].to_numpy(dtype=float)
    x_c = control_after[col].to_numpy(dtype=float)

    var_t = np.var(x_t, ddof=1)
    var_c = np.var(x_c, ddof=1)

    ratio = var_t/var_c if var_c > 0 else np.nan

    print(
        col,
        "variance ratio=", ratio,
        "median T/C=", np.median(x_t), np.median(x_c),
        "P90 T/C=", np.quantile(x_t, 0.90),
        np.quantile(x_c, 0.90),
        "KS statistic=", ks_2samp(x_t, x_c).statistic,
    )

    assert np.array_equal(np.sort(x_t), np.sort(x_c))
~~~

Ở bài này, các đại lượng đều trùng vì ghép exact. **Không được** suy ra điều tương tự với **động lực đặt dịch vụ U**, vì U không nằm trong bảng observed.

### 6.3. Overlap và tỷ lệ được giữ lại

Với estimand ATT, hãy ghi rõ:

- **Số T trước ghép:** 12.
- **Số T ghép thành công:** 12, tỷ lệ giữ lại **100%** trong ví dụ.
- **Số C trước ghép:** 24.
- **Số C được dùng:** 12, tỷ lệ dùng **50%**.
- **Tỷ lệ control bị loại:** 50%; điều này **không tự là lỗi** nếu estimand ATT và đối chứng được chọn phù hợp.
- **Phạm vi kết luận:** vẫn dựa trên **12 T được ghép**, không tự suy rộng ra mọi người dùng của nền tảng.

Nếu chỉ 50% người T có đối chứng, kết quả cho matched T có thể **khác ATT trên toàn bộ T**. Cần mô tả người bị loại và cân nhắc **trimming, overlap weighting, thay phương pháp hoặc tuyên bố chưa nhận dạng được tác động cho phần thiếu support**.

### 6.4. Propensity score không thay thế cân bằng

Propensity score là:

\[
e(X)=P(T=1\mid X).
\]

Trong những điều kiện thích hợp, nó giúp tìm người có **xác suất nhận can thiệp tương tự theo X**.

Nhưng **cùng propensity score không bảo đảm mọi covariate đã cân bằng trong mẫu hữu hạn**. Sau ghép bằng propensity, vẫn phải đo lại SMD, phân phối, overlap, số người bị loại và độ nhạy theo thuật toán.

**Không đưa outcome sau t0 vào mô hình propensity.** Không dùng propensity được fit trên cả nhãn kết quả để “chọn ghép tốt hơn”.

## 7. Outcome sau ghép: chênh lệch còn lại bao nhiêu?

Sau exact matching, tính hiệu outcome cho từng cặp:

\[
D_i=Y_{T_i}-Y_{C_i}.
\]

Vì mỗi cặp có X giống nhau, **thành phần outcome phụ thuộc X triệt tiêu** trong thế giới giả lập. Nhưng **U không cân bằng**.

### 7.1. Tính tay theo cơ chế mô phỏng

Với 10 cặp đầu:

- Người T có U=1.
- Người C có U=0.
- Tác động thật của can thiệp = **+3 điểm**.
- Khác biệt do U = \(5(1-0)=+5\) điểm.

Do đó hiệu quan sát:

\[
D_i=3+5=\boxed{+8\text{ điểm}},\quad i=1,\ldots,10.
\]

Với 2 cặp cuối:

- Người T có U=0.
- Người C có U=1.

\[
D_i=3+5(0-1)=\boxed{-2\text{ điểm}},\quad i=11,12.
\]

Vậy:

\[
D=(8,8,8,8,8,8,8,8,8,8,-2,-2).
\]

Ước lượng chênh lệch outcome đã ghép:

\[
\widehat\Delta_{matched}
=\frac{\sum_iD_i}{12}
=\frac{10(8)+2(-2)}{12}
=\frac{76}{12}
=\boxed{6{,}33\text{ điểm}}.
\]

Trong khi **ATT thật trong mô phỏng = 3 điểm**.

**Bias còn lại trong ví dụ:**

\[
6{,}33-3=\boxed{3{,}33\text{ điểm}}.
\]

Sự chênh lệch này **không đến từ mất cân bằng của bốn biến X**: chúng đã khớp hoàn toàn. Nó đến từ **yếu tố U chưa quan sát có liên quan cả T và Y**.

### 7.2. Tại sao sự khác biệt giữa trung bình thô và sau ghép quan trọng?

Trong bộ mô phỏng:

| Cách so sánh | Giá trị |
| --- | ---: |
| Mean outcome nhóm T, 12 người | **47,917 điểm** |
| Mean outcome toàn bộ C, 24 người | **32,463 điểm** |
| **Chênh lệch thô T − C** | **15,454 điểm** |
| Mean outcome nhóm C đã ghép, 12 người | **41,583 điểm** |
| **Chênh lệch sau ghép** | **6,333 điểm** |
| **ATT thật (chỉ biết trong mô phỏng)** | **3,000 điểm** |

Matching đã **giảm** chênh lệch thô bằng cách chọn đối chứng giống X hơn. Nhưng nó **không loại hết bias**.

**Trong nghiên cứu thật, ATT thật không được biết.** Không được công bố con số “bias = 3,33” trừ khi đó là một môi trường mô phỏng/kiểm định có ground truth như bài này. Ta chỉ có thể **phân tích độ nhạy, thiết kế bổ sung và trình bày giả định**.

### 7.3. Code ước lượng chênh lệch sau ghép

~~~python
pairs["paired_difference"] = (
    pairs["post7d_score_treated"]
    - pairs["post7d_score_control"]
)

raw_difference = (
    treated_before["post7d_score"].mean()
    - control_before["post7d_score"].mean()
)

matched_difference = pairs["paired_difference"].mean()

print("Raw treated-control difference:", raw_difference)
print("Matched treated-control difference:", matched_difference)
print("Number of matched pairs:", len(pairs))
print("Paired differences:", pairs["paired_difference"].tolist())

assert np.isclose(raw_difference, 15.454166666666666)
assert np.isclose(matched_difference, 76/12)
assert np.allclose(
    sorted(pairs["paired_difference"].tolist()),
    [-2.0, -2.0] + [8.0]*10,
)
~~~

### 7.4. Chỉ dành cho giảng dạy: xem ground truth U

Để thấy nguyên nhân bias trong **thế giới mô phỏng**, ta có thể truy cập bảng **simulated_truth** mà nhà phân tích thực tế **không có**:

~~~python
truth_by_user = simulated_truth.set_index("user_id")

u_t = truth_by_user.loc[
    pairs["user_id_treated"], "priority_hidden"
].to_numpy()

u_c = truth_by_user.loc[
    pairs["user_id_control"], "priority_hidden"
].to_numpy()

print("Mean hidden U in treated matches:", u_t.mean())
print("Mean hidden U in control matches:", u_c.mean())

true_att = 3.0
hidden_contribution = 5.0 * (u_t - u_c).mean()

print("True ATT in simulation:", true_att)
print("Hidden-confounding contribution:", hidden_contribution)
print("Observed matched contrast:", true_att + hidden_contribution)

assert np.isclose(u_t.mean(), 10/12)
assert np.isclose(u_c.mean(), 2/12)
assert np.isclose(hidden_contribution, 10/3)
assert np.isclose(true_att + hidden_contribution, 76/12)
~~~

**Hãy tách bạch:** code này là **kiểm tra ground truth của bài giảng**, không phải một phương pháp thực tế có thể sử dụng để đo nhiễu chưa quan sát khi U thật sự bị thiếu.

## 8. Vì sao cân bằng hoàn hảo vẫn không chứng minh tác động nhân quả?

Sơ đồ quan hệ giả định:

~~~mermaid
flowchart LR
  X["X: hành vi và lịch sử trước t0"] --> T["T: nhận gợi ý"]
  X --> Y["Y: điểm hoạt động sau t0"]
  U["U: nhu cầu/động lực chưa đo"] --> T
  U --> Y
  T --> Y
~~~

Matching trên X cố làm cho nhóm T và C có phân phối X tương tự. Tuy vậy, đường:

\[
T\leftarrow U\rightarrow Y
\]

vẫn **mở** vì U không được đo và không được điều chỉnh.

### 8.1. Ba phát biểu cần phân biệt

**Phát biểu được phép từ chẩn đoán cân bằng:**

> “Các biến X trước can thiệp đã đưa vào matching có cân bằng tốt giữa hai nhóm được ghép.”

**Phát biểu chỉ là giả định bổ sung:**

> “Không còn yếu tố trước can thiệp chưa quan sát ảnh hưởng đồng thời tới xác suất nhận gợi ý và outcome, sau khi đã điều kiện theo X.”

**Phát biểu không được suy ra trực tiếp từ SMD:**

> “Vì tất cả \(|SMD|<0{,}1\), chênh lệch outcome sau ghép là tác động nhân quả không chệch.”

SMD kiểm tra **sự khác biệt đo được**, không kiểm tra được biến mà hệ thống chưa thu thập.

### 8.2. Khi nào nên nghi ngờ U đặc biệt?

- Phân bổ tính năng do đội bán hàng chọn **khách có ý định mua cao**.
- Người dùng tự đăng ký nhận một dịch vụ và có **động lực khác đối chứng**.
- Nhân viên hỗ trợ ưu tiên người có **nguy cơ rời bỏ** nhưng nguy cơ ấy không có cột dữ liệu đáng tin.
- Nhóm treated có nhiều người **được gọi điện trực tiếp** mà hệ thống không ghi lại.
- Khác biệt về **khả năng thanh toán, hiểu biết sản phẩm, nhu cầu khẩn cấp** không được đo.

Trong các trường hợp đó, matching rất đẹp trên tuổi tài khoản, kênh và chi tiêu quá khứ vẫn không đủ để loại bỏ lựa chọn theo thông tin riêng.

### 8.3. Cân bằng hậu matching có thể tạo thiên lệch lựa chọn khác

Nếu đối chứng có vùng overlap hẹp, ghép chất lượng cao có thể đòi **loại bỏ nhiều treated**. Khi đó nhóm T được giữ khác với tổng thể T ban đầu, làm thay đổi câu hỏi đang trả lời.

Có thể xuất hiện trade-off:

- Giữ nhiều T → có thể phải nhận cặp không thật tương tự.
- Chọn cặp rất gần → giảm số T, đổi quần thể mà estimand áp dụng.
- Ghép với replacement → giữ nhiều T nhưng **một control được lặp nhiều lần**, làm thay đổi trọng số và cấu trúc phương sai.

Không tồn tại một điểm “cân bằng tốt nhất” độc lập khỏi **estimand và quần thể đích**.

## 9. Rosenbaum sensitivity analysis: nhiễu ẩn phải mạnh tới mức nào?

Khi matching chỉ điều chỉnh X quan sát, có thể đặt câu hỏi:

> “Nếu trong từng cặp, hai người có cùng X nhưng khác xác suất được can thiệp do U, kết luận kiểm định theo cặp sẽ nhạy ra sao?”

**Rosenbaum bounds** là một họ phương pháp phân tích nhạy cảm cho nghiên cứu quan sát đã ghép. Trong một dạng mô hình, \(\Gamma\ge1\) giới hạn **tỷ số odds nhận can thiệp** giữa hai đối tượng trong cùng cặp có cùng X đo được.

Nếu hai người i,j ở cùng một cặp có xác suất nhận can thiệp là \(\pi_i,\pi_j\), giả định nhạy cảm đặt:

\[
\boxed{
\frac1\Gamma
\le
\frac{\pi_i/(1-\pi_i)}{\pi_j/(1-\pi_j)}
\le\Gamma.
}
\]

- **\(\Gamma=1\):** hai người trong cặp có odds nhận can thiệp như nhau theo mô hình phân bổ.
- **\(\Gamma=1{,}5\):** cho phép odds của một người có thể lớn hơn người kia tới **1,5 lần** do yếu tố chưa đo.
- **\(\Gamma=2\):** cho phép chênh odds tới **2 lần**.

**\(\Gamma\) không phải hệ số tăng outcome, không phải cỡ bias bằng điểm, không phải odds ratio đo được của U trong dữ liệu.** Nó là **mức sai lệch cho phép trong cơ chế gán T có điều kiện theo cặp**.

### 9.1. Một kiểm định dấu minh họa trên 12 cặp

Trong bộ dữ liệu giả lập:

- **10 cặp có hiệu T−C dương.**
- **2 cặp có hiệu T−C âm.**
- **Không có cặp có hiệu bằng 0.**

Xét giả thuyết không **sắc nét** (*sharp null*) rằng can thiệp **không có tác động lên bất kỳ người nào**, và giả thuyết một phía đã chốt trước rằng can thiệp **tăng** outcome.

Nếu **phân bổ T trong mỗi cặp coi như ngẫu nhiên 50/50, độc lập giữa các cặp**, số hiệu dương S dưới sharp null có phân phối:

\[
S\sim Binomial(n=12,\,p=0{,}5).
\]

Với \(S_{\mathrm{obs}}=10\):

\[
p_{\mathrm{one-sided},\,\Gamma=1}
=P(S\ge10)
=\frac{\binom{12}{10}+\binom{12}{11}+\binom{12}{12}}
{2^{12}}.
\]

\[
=\frac{66+12+1}{4096}
=\boxed{0{,}0193}.
\]

Nếu chỉ xét kết quả kiểm định dấu trong **mô hình giả định \(\Gamma=1\)**, p-value một phía nhỏ hơn 0,05.

**Đây không phải chứng minh tác động thật trong ví dụ!** Chính bộ dữ liệu được tạo với U gây nhiễu, nên giả định phân bổ \(\Gamma=1\) **không được đảm bảo**. Bài cố ý dùng kết quả để cho thấy một kiểm định theo cặp có thể nhạy với giả định không nhiễu.

### 9.2. Cận p-value khi cho phép \(\Gamma>1\)

Đối với **kiểm định dấu một phía** với các cặp độc lập, không có tie, trong mô hình nhạy cảm Rosenbaum tương ứng, cận trên bảo thủ của p-value có thể tính bằng đuôi Binomial:

\[
p_{\mathrm{upper}}(\Gamma)
=
P\left[
Binomial\left(12,\frac{\Gamma}{1+\Gamma}\right)
\ge10
\right].
\]

Với \(\Gamma=1{,}5\):

\[
\frac{\Gamma}{1+\Gamma}=0{,}6,
\]

\[
p_{\mathrm{upper}}(1{,}5)
=P[Binomial(12,0{,}6)\ge10]
\approx\boxed{0{,}0834}.
\]

**So sánh:**

| Mức nhạy cảm giả định | Cận trên p-value một phía |
| --- | ---: |
| \(\Gamma=1{,}0\) | **0,0193** |
| \(\Gamma=1{,}5\) | **0,0834** |

Ở mức \(\Gamma=1{,}5\), cận trên p-value **đã lớn hơn 0,05**. Vậy bằng chứng kiểm định theo cặp **không bền vững trước mức nhiễu ẩn cho phép này** theo tiêu chí kiểm định đã chọn.

**Không nên nói:** “Đã đo được nhiễu ẩn thực là 1,5”, “tác động bằng 0” hoặc “matching thất bại”. Đây là **phân tích nhạy cảm với một mô hình sai lệch giả định**, không quan sát trực tiếp U và cũng không phải ước lượng bias bằng điểm.

### 9.3. Code tính cận nhạy cảm

~~~python
from scipy.stats import binom

n_pairs = 12
observed_positive = 10

for gamma in [1.0, 1.25, 1.5, 2.0]:
    max_positive_prob = gamma / (1.0 + gamma)

    # P(S >= 10) = survival function tại 9.
    upper_bound_p = binom.sf(
        observed_positive - 1,
        n=n_pairs,
        p=max_positive_prob,
    )
    print(f"Gamma={gamma:4.2f}: upper p={upper_bound_p:.4f}")

assert np.isclose(
    binom.sf(9, 12, 0.5),
    79/4096,
)
assert np.isclose(
    binom.sf(9, 12, 0.6),
    0.08344332288,
)
~~~

### 9.4. Rosenbaum bounds không phải công cụ thần kỳ

- Phải xác định **đúng cặp ghép, một treated/một control**, quy tắc xử lý ties và thống kê kiểm định.
- Kết quả phụ thuộc **mô hình phân bổ trong cặp** và mức \(\Gamma\) được xem xét.
- Ví dụ trên là **cận trên của p-value một phía cho sign test**, không phải cận cho mọi thống kê, mọi thiết kế hoặc mọi confidence interval.
- **Kiểm định dấu bỏ qua độ lớn hiệu**, nên có thể kém hiệu quả và trả lời câu hỏi thống kê khác với t-test mean.
- Với matching có replacement, nhiều-to-một, cấu trúc cụm hoặc biến liên tục phức tạp, **không được áp thẳng công thức Binomial 12 cặp này**.
- Chỉ báo “kết luận đổi ở \(\Gamma\approx...\)” mà không giải thích \(\Gamma\) theo bối cảnh dễ tạo cảm giác chính xác giả.

Phân tích nhạy cảm chỉ giúp lượng hóa **mức độ mong manh trước một lớp giả định về nhiễu ẩn**. Nó không nhận dạng tác động chỉ bằng công thức.

## 10. Đối chiếu các cách kiểm tra nhiễu chưa quan sát

Không có một phép thử duy nhất phát hiện hết hidden confounding. Người phân tích có thể kết hợp nhiều loại **bằng chứng bổ sung**.

| Phương pháp | Điều có thể soi sáng | Điều không chứng minh |
| --- | --- | --- |
| **Rosenbaum bounds** | Kết quả kiểm định theo cặp nhạy thế nào với chênh odds gán T chưa đo | Giá trị thật của \(\Gamma\), tác động thật hoặc không có U |
| **Benchmark với confounder đã đo** | Một biến quan sát mạnh liên hệ T/Y đến mức nào, làm thước tham chiếu | U không thể mạnh hơn biến đã đo |
| **Negative-control outcome** | T có liên hệ với một kết quả **không thể bị T ảnh hưởng** theo kiến thức miền không? | Không có âm tính giả hoặc mọi nguồn bias đều phát hiện được |
| **Negative-control exposure** | Một “can thiệp giả” không thể gây Y có liên hệ với Y không? | Mọi đường nhiễu đều đóng |
| **Placebo / pre-trend check** | Có khác biệt trước t0 hoặc xu hướng nền không? | Không có confounding sau t0 |
| **E-value cho effect scale phù hợp** | Mối liên hệ tối thiểu trên thang **risk ratio** mà U cần có với T và outcome để giải thích đi hiệu ước lượng | Không đo U trực tiếp, không chữa bias chọn mẫu |
| **Phân tích độ nhạy tham số hóa bias** | Kết luận thay đổi ra sao khi giả sử mức liên hệ U−T và U−Y khác nhau | Giá trị tham số bias thật đã biết |

### 10.1. Negative controls phải hợp lệ theo miền nghiệp vụ

**Ví dụ:** nếu gợi ý lịch đặt được hiển thị tại t0, nó **không thể gây ra** số phiên của người dùng trong **bảy ngày trước t0**.

Ta có thể kiểm tra liệu treatment có liên hệ với **một outcome trước can thiệp không được dùng để matching**, nếu biến đó phù hợp về cơ chế. Chênh lệch còn lại có thể gợi ý **selection bias hoặc nhiễu chưa điều chỉnh**.

Nhưng:

- Nếu pre-outcome đã được dùng để ghép exact, kiểm tra nó như negative control sau ghép sẽ **tự động bằng nhau**; phép kiểm tra ấy **không độc lập, ít giá trị phát hiện lỗi**.
- Một negative control tốt cần có đường nhiễu tương tự outcome chính, nhưng không bị can thiệp ảnh hưởng.
- Negative control không có liên hệ cũng **không chứng minh không có confounding**.

### 10.2. E-value chỉ dùng đúng thang đo

Trong một số bài toán outcome nhị phân, có thể dùng **E-value** như một cách lượng hóa mức liên hệ tối thiểu của U với cả treatment và outcome trên **thang risk ratio** để giải thích đi một association đã quan sát, theo giả định phù hợp.

Với \(RR\ge1\), công thức điểm:

\[
E\text{-value}
=RR+\sqrt{RR(RR-1)}.
\]

Với \(RR<1\), thường xét nghịch đảo phù hợp trước khi áp công thức.

**Không áp công thức E-value của risk ratio trực tiếp lên chênh lệch 6,33 điểm của outcome liên tục trong ví dụ**. Muốn dùng E-value cần đúng loại effect scale, giả định và phương pháp chuyển đổi đã được biện minh; odds ratio không luôn xấp xỉ risk ratio nếu outcome phổ biến.

### 10.3. Benchmark mức \(\Gamma\) bằng dữ liệu và chuyên môn

Nếu một yếu tố như **lịch sử người dùng quay lại** làm odds được ưu tiên hiển thị tính năng thay đổi đáng kể, nó có thể cho cảm nhận thực tế về mức mạnh yếu của cơ chế lựa chọn.

Nhưng không tự suy ra U chắc chắn yếu hơn hoặc tương đương biến ấy. U có thể là thông tin quan trọng mà đội vận hành **đã dùng để chọn can thiệp nhưng không được log**.

Một báo cáo tốt nêu cả **những biến đã kiểm tra**, **những yếu tố có thể còn thiếu** và **mức độ tác động mà giả định còn có thể cho phép**, không đưa một “điểm độ tin cậy nhân quả” tùy ý.

## 11. Ước lượng sai số chuẩn sau matching: không coi mọi dòng là độc lập

Sau ghép 1:1, các quan sát T/C trong từng cặp được liên kết qua X. Nếu chỉ chạy **two-sample t-test độc lập** trên 24 dòng đã ghép, ta có thể bỏ qua cấu trúc cặp.

Một thống kê mô tả tự nhiên là:

\[
D_i=Y_{Ti}-Y_{Ci}.
\]

Với n cặp:

\[
\bar D=\frac1n\sum_iD_i.
\]

Nếu các cặp thực sự **độc lập giữa cặp** và một mô hình suy luận cho \(\bar D\) được biện minh, sai số chuẩn mô tả của mean hiệu là:

\[
SE(\bar D)=\frac{s_D}{\sqrt n}.
\]

Nhưng **sử dụng công thức paired t thông thường sau matching được chọn từ dữ liệu quan sát không tự tạo một CI nhân quả hợp lệ**. Nó có thể bỏ qua:

- **Bất định do việc chọn/ước lượng propensity score hoặc ghép cặp**.
- **Matching bias** khi cặp không giống hoàn toàn hoặc số biến liên tục lớn.
- **Reuse của đối chứng** khi matching with replacement.
- **Phụ thuộc theo user_id/cụm/đợt chiến dịch**.
- **Nhiễu chưa quan sát**, vốn không được loại bằng bất kỳ SE thông thường nào.

Đặc biệt, **bootstrap từng dòng một cách ngây thơ** có thể không phù hợp cho một số ước lượng nearest-neighbor matching. Việc chọn variance estimator cần theo **thuật toán matching và estimand**, không chỉ tên hàm. Có thể dùng phương pháp suy luận riêng cho matching (ví dụ điều chỉnh bias/variance phù hợp với ước lượng nearest-neighbor), thiết kế paired randomization inference khi giả định cho phép, hoặc các phương pháp khác được nghiên cứu xác nhận.

**Mức ý nghĩa thống kê nhỏ không bù được confounding.** Một CI rất hẹp quanh một ước lượng bị bias vẫn có thể không bao phủ tác động thật.

## 12. Ghép theo propensity score trong dự án thật: các điểm cần quyết định

Exact matching dùng để học khái niệm, nhưng dữ liệu thật thường có hàng chục biến liên tục hoặc category. Khi đó có thể ước lượng:

\[
e(X_i)=P(T_i=1\mid X_i)
\]

với một mô hình logistic trên **biến trước t0**, rồi ghép theo propensity.

Quy trình gợi ý:

1. **Chốt estimand ATT**, quần thể, định nghĩa T, Y, t0.
2. **Chọn covariate bằng hiểu biết nhân quả**, gồm các biến có khả năng liên quan T và Y trước can thiệp; không chọn chỉ vì chúng làm p-value đẹp.
3. **Ước lượng propensity** bằng X đã cho phép; không dùng Y.
4. **Kiểm tra common support** và xác định vùng không có đối chứng.
5. **Chọn thuật toán ghép** và caliper đã được mô tả rõ, kiểm soát replacement.
6. **Báo bảng cân bằng trước/sau**, gồm SMD, variance, phân phối, subgroup và số người giữ lại.
7. **Không chỉnh thuật toán chỉ để đạt outcome tốt**, và không giả định SMD<0,1 chứng minh exchangeability.
8. **Ước lượng ATT phù hợp với thiết kế matching** và dùng sai số chuẩn phù hợp.
9. **Phân tích nhạy cảm nhiễu ẩn** cùng các kiểm tra negative control hoặc placebo khi hợp lệ.
10. **Báo hạn chế nhân quả và phạm vi quần thể**, không suy rộng ra tất cả người dùng nếu overlap không đủ.

### 12.1. Không chạy propensity như một “hộp đen”

Một mô hình propensity có **AUC rất cao** không tự nghĩa matching tốt. Nếu treatment gần như được quyết định hoàn toàn bởi X, hai nhóm có thể **thiếu overlap**, gây khó ghép hơn.

Propensity được dùng để **tạo khả năng so sánh**, không phải để tối đa hóa khả năng dự đoán ai được chọn can thiệp. Vì vậy, kết quả cuối phải nhìn vào **balance và support sau ghép**.

### 12.2. Tránh post-treatment conditioning

Ví dụ:

- **pre30d_spend_kvnd:** nếu đã chốt trước t0, có thể là covariate điều chỉnh.
- **post7d_spend_kvnd:** có thể bị tác động bởi gợi ý, không được mặc định dùng làm confounder.
- **clicked_recommendation:** xảy ra sau khi hiển thị gợi ý; có thể là mediator.
- **completed_booking_after_t0:** chính nó hoặc biến hậu can thiệp liên quan outcome, không dùng để chọn đối chứng khi mục tiêu là total effect.

Ghép trên mediator có thể làm sai **tổng tác động**, và ghép trên collider có thể **tạo confounding mới**. Cần một **DAG có thời điểm rõ ràng** và kiến thức miền thay vì dùng mọi cột có sẵn.

## 13. Thực hành Python hoàn chỉnh: matching, balance, contrast, sensitivity

Chạy khối tạo dữ liệu ở **mục 3.2** trước, sau đó lần lượt các khối từ mục 4 đến mục 9; hoặc dùng khối cô đọng sau để rà lại các kết quả chính từ bảng **observed** đã tạo.

~~~python
import numpy as np
import pandas as pd
from scipy.stats import binom

keys = [
    "tenure_months",
    "pre7d_sessions",
    "pre30d_spend_kvnd",
    "channel",
]

t = observed.loc[observed["treatment"] == 1].copy()
c = observed.loc[observed["treatment"] == 0].copy()

assert len(t) == 12
assert len(c) == 24
assert not t.duplicated(keys).any()
assert not c.duplicated(keys).any()

matched = t[["user_id", "post7d_score", *keys]].merge(
    c[["user_id", "post7d_score", *keys]],
    on=keys,
    how="inner",
    suffixes=("_t", "_c"),
    validate="one_to_one",
)

assert len(matched) == 12

# Không dùng hidden priority hoặc post-treatment outcome để ghép:
assert "priority_hidden" not in observed
assert "post7d_score" not in keys

# Balance: hai bảng X tương ứng từng cặp giống nhau hoàn toàn.
lookup = observed.set_index("user_id")
matched_t = lookup.loc[matched["user_id_t"]].reset_index()
matched_c = lookup.loc[matched["user_id_c"]].reset_index()

balance = []
for col in ["tenure_months", "pre7d_sessions",
            "pre30d_spend_kvnd", "is_app"]:
    smd_pre = smd_with_reference(t, c, col, t, c)
    smd_post = smd_with_reference(
        matched_t, matched_c, col, t, c
    )
    balance.append((col, smd_pre, smd_post))

print("Cân bằng trước/sau:")
for row in balance:
    print(row)

assert all(abs(row[2]) < 1e-12 for row in balance)

# Outcome contrast sau matching.
diff = (
    matched["post7d_score_t"]
    - matched["post7d_score_c"]
).to_numpy()

print("Matched contrast:", diff.mean())
print("Số cặp có hiệu dương:", np.sum(diff > 0))

assert np.isclose(diff.mean(), 76/12)
assert np.sum(diff > 0) == 10
assert np.sum(diff < 0) == 2

# One-sided Rosenbaum-style upper p bound for sign statistic.
def sign_upper_p(gamma, n_pairs, positive_pairs):
    if gamma < 1:
        raise ValueError("Gamma phải >= 1")
    q = gamma / (1 + gamma)
    return binom.sf(positive_pairs - 1, n_pairs, q)

for gamma in [1.0, 1.25, 1.5, 2.0]:
    print(gamma, sign_upper_p(gamma, 12, 10))

assert np.isclose(sign_upper_p(1.0, 12, 10), 79/4096)
assert np.isclose(
    sign_upper_p(1.5, 12, 10),
    0.08344332288,
)

print("Lưu ý: gamma và p-bound chỉ có ý nghĩa")
print("dưới giả định phân bổ trong cặp và sharp null đã nêu.")
~~~

**Tóm tắt kết quả học được:**

| Thành phần | Kết quả trong ví dụ |
| --- | --- |
| Trước ghép | 12 treated, 24 controls |
| Sau ghép | 12 cặp exact 1:1 |
| SMD của bốn biến X sau ghép | **0** |
| Chênh lệch outcome sau ghép | **+6,33 điểm/người** |
| ATT thật của thế giới mô phỏng | **+3,00 điểm/người** |
| Bias do U trong mô phỏng | **+3,33 điểm/người** |
| Kiểm định dấu một phía, mô hình \(\Gamma=1\) | **p≈0,0193** |
| Cận trên p khi giả sử \(\Gamma=1,5\) | **≈0,0834** |

Đây là bài học quan trọng: **Balance of observed X = 0 không đồng nghĩa Bias = 0**.

## 14. Thực hành R: tạo, ghép, đối soát và phân tích nhạy cảm

Khối R dưới đây dùng **base R**, độc lập với Python và không cần tệp bên ngoài. Để giữ tính đối soát, R sử dụng **cùng công thức dữ liệu xác định** thay vì sinh nhiễu ngẫu nhiên.

~~~r
# 1. Cấu hình trước can thiệp của 12 người T.
profiles <- data.frame(
  tenure_months = 6 + 2*(0:11),
  pre7d_sessions = 1 + (0:11) %/% 2,
  pre30d_spend_kvnd = 100 + 25*(0:11),
  channel = ifelse((0:11) < 6, "App", "Web"),
  stringsAsFactors = FALSE
)

make_users <- function(ids, treatment, profiles, hidden) {
  y0 <- (
    20
    + 0.5 * profiles$tenure_months
    + 2.0 * profiles$pre7d_sessions
    + 0.02 * profiles$pre30d_spend_kvnd
    + as.numeric(profiles$channel == "App")
    + 5.0 * hidden
  )

  data.frame(
    user_id = ids,
    treatment = treatment,
    profiles,
    priority_hidden = hidden,
    y0_truth = y0,
    post7d_score = y0 + 3.0*treatment,
    stringsAsFactors = FALSE
  )
}

treated_full <- make_users(
  sprintf("T%02d", 1:12),
  treatment = 1,
  profiles = profiles,
  hidden = as.integer((1:12) <= 10)
)

control_matched_full <- make_users(
  sprintf("C%02d", 1:12),
  treatment = 0,
  profiles = profiles,
  hidden = as.integer((1:12) > 10)
)

extra <- data.frame(
  tenure_months = c(1,2,3,4,5,1,2,3,4,5,1,2),
  pre7d_sessions = as.integer((0:11) %% 3 == 2),
  pre30d_spend_kvnd = 10 + 10*(0:11),
  channel = rep("Web", 12),
  stringsAsFactors = FALSE
)

control_extra_full <- make_users(
  sprintf("E%02d", 1:12),
  treatment = 0,
  profiles = extra,
  hidden = rep(0, 12)
)

simulated_truth <- rbind(
  treated_full, control_matched_full, control_extra_full
)

# Bảng quan sát của analyst không chứa U và y0_truth.
observed <- simulated_truth[
  , !(names(simulated_truth) %in%
        c("priority_hidden", "y0_truth"))
]

stopifnot(
  nrow(observed) == 36,
  sum(observed$treatment == 1) == 12,
  sum(observed$treatment == 0) == 24,
  anyDuplicated(observed$user_id) == 0,
  !("priority_hidden" %in% names(observed))
)

# 2. Exact matching theo X trước can thiệp.
keys <- c(
  "tenure_months", "pre7d_sessions",
  "pre30d_spend_kvnd", "channel"
)

treated <- subset(observed, treatment == 1)
controls <- subset(observed, treatment == 0)

pairs <- merge(
  treated,
  controls,
  by = keys,
  suffixes = c("_t", "_c"),
  all = FALSE,
  sort = FALSE
)

stopifnot(
  nrow(pairs) == 12,
  anyDuplicated(pairs$user_id_t) == 0,
  anyDuplicated(pairs$user_id_c) == 0
)

# 3. Balance: SMD theo SD tham chiếu trước matching.
numeric_x <- function(df, field) {
  if (field == "is_app") {
    as.numeric(df$channel == "App")
  } else {
    as.numeric(df[[field]])
  }
}

smd_ref <- function(t_new, c_new, field, t_ref, c_ref) {
  x <- numeric_x(t_new, field)
  y <- numeric_x(c_new, field)
  sx <- numeric_x(t_ref, field)
  sy <- numeric_x(c_ref, field)

  scale <- sqrt((var(sx)+var(sy))/2)

  if (scale == 0) {
    return(if (isTRUE(all.equal(mean(x), mean(y)))) {
      0
    } else {
      NA_real_
    })
  }

  (mean(x)-mean(y))/scale
}

t_after <- observed[
  match(pairs$user_id_t, observed$user_id),
]
c_after <- observed[
  match(pairs$user_id_c, observed$user_id),
]

covariates <- c(
  "tenure_months", "pre7d_sessions",
  "pre30d_spend_kvnd", "is_app"
)

balance <- data.frame(
  variable = covariates,
  smd_before = sapply(covariates, function(x) {
    smd_ref(treated, controls, x, treated, controls)
  }),
  smd_after = sapply(covariates, function(x) {
    smd_ref(t_after, c_after, x, treated, controls)
  }),
  row.names = NULL
)

print(balance)
stopifnot(all(abs(balance$smd_after) < 1e-10))

# 4. Outcome đã ghép.
differences <- (
  pairs$post7d_score_t - pairs$post7d_score_c
)

cat("Raw contrast:",
    mean(treated$post7d_score)-mean(controls$post7d_score), "\n")
cat("Matched contrast:", mean(differences), "\n")

stopifnot(
  isTRUE(all.equal(unname(mean(differences)), 76/12)),
  sum(differences > 0) == 10,
  sum(differences < 0) == 2
)

# 5. Rosenbaum-style one-sided sign-test upper p-bound.
upper_sign_p <- function(gamma, n_pairs, n_positive) {
  stopifnot(gamma >= 1)
  q <- gamma/(1+gamma)
  pbinom(n_positive-1, n_pairs, q, lower.tail = FALSE)
}

for (gamma in c(1, 1.25, 1.5, 2)) {
  cat("Gamma=", gamma,
      "upper p=", upper_sign_p(gamma, 12, 10), "\n")
}

stopifnot(
  abs(upper_sign_p(1, 12, 10) - 79/4096) < 1e-10,
  abs(upper_sign_p(1.5, 12, 10) - 0.08344332288) < 1e-10
)
~~~

### 14.1. Cách đọc output R/Python

Hai ngôn ngữ phải thống nhất trên:

- Cỡ mẫu **12 T, 24 C**, sau matching **12 cặp**.
- Bốn SMD trước matching xấp xỉ **+0,881; +0,821; +0,854; +0,517** theo thứ tự ở bảng.
- Bốn SMD sau matching đều **0**.
- Chênh lệch outcome đã ghép **+6,333 điểm/người**.
- Cận p-value sign test một phía ở \(\Gamma=1\) khoảng **0,0193**, ở \(\Gamma=1,5\) khoảng **0,0834**.

Không dùng việc Python và R ra cùng một kết quả **dữ liệu xác định** để khẳng định một giả định nhân quả trong thế giới thực đã được thỏa.

### 14.2. Điều gì chưa được tính?

Bài **không** tạo một CI nhân quả chính thức cho ATT vì dữ liệu đã được ghép từ một quá trình quan sát có U gây nhiễu, và phương pháp variance cần phụ thuộc chính xác vào thiết kế matching. Đưa ra một “CI 95% tác động thật” trong ví dụ mà không giải quyết U có thể gây hiểu nhầm.

## 15. Chuyển kết quả thành báo cáo kinh doanh có căn cứ

### 15.1. Mẫu diễn giải được phép

> “Trong bộ dữ liệu giảng dạy giả lập gồm 12 người nhận gợi ý và 24 người đối chứng ban đầu, exact matching theo bốn covariate trước can thiệp đã tạo 12 cặp. SMD của bốn biến này giảm về 0, và chênh lệch điểm hoạt động bảy ngày giữa người được can thiệp và đối chứng đã ghép là **+6,33 điểm/người**. Tuy nhiên, cân bằng trên các biến đo được **không bảo đảm không còn nhiễu ẩn**. Trong chính mô phỏng, tác động được cài vào bằng +3 điểm và sự mất cân bằng ở yếu tố nhu cầu chưa đo giải thích phần chênh lệch còn lại. Một phân tích nhạy cảm kiểm định dấu cho cận p-value một phía tăng từ khoảng **0,0193 (\(\Gamma=1\))** lên **0,0834 (\(\Gamma=1,5\))**. Không thể dùng chênh lệch +6,33 điểm để khẳng định một tác động thực đã được nhận dạng.”

### 15.2. Nếu dữ liệu là thực tế, cần thêm gì?

1. **Thiết kế dữ liệu và thời gian:** xác nhận X có trước t0, outcome đo cùng cửa sổ, không có người lặp, không có missing thiên lệch.
2. **Mục tiêu causal:** ATT trên nhóm T nào, ở kỳ nào, có T nào thiếu đối chứng và bị loại không.
3. **Balance report:** SMD trước/sau, variance ratio, phân phối, các tương tác quan trọng và support, **không chỉ một p-value**.
4. **Cơ chế phân bổ:** vì sao người nhận gợi ý lại được chọn, có danh sách ưu tiên, đội vận hành gọi điện, nhu cầu chưa log, thay đổi chính sách không.
5. **Phân tích nhạy cảm U:** mức \(\Gamma\) hợp lý theo thông tin miền và kết quả có thay đổi kết luận không.
6. **Thiết kế bổ sung:** negative controls hoặc placebo hợp lệ, dữ liệu bổ sung về nhu cầu, đo lường tốt hơn, hoặc **A/B ngẫu nhiên** nếu khả thi và phù hợp đạo đức/vận hành.
7. **Độ bền theo phân khúc:** kết quả có ổn định theo thời điểm, kênh, nhóm người mới/quay lại và chất lượng dữ liệu không.
8. **Tác động thực tiễn:** một mức tăng vài điểm có đáng chi phí triển khai và có làm xấu guardrail như hủy booking, khiếu nại, chất lượng dịch vụ không.

### 15.3. Khi nào nên đề xuất A/B test?

Nếu chính sách sản phẩm cho phép **phân bổ gợi ý ngẫu nhiên ở cấp user_id** trước khi tiếp xúc, thử nghiệm có thể làm giảm sự phụ thuộc vào giả định “đã đo đủ confounder” — dù vẫn cần kiểm tra randomization, compliance, missing, interference, contamination và định nghĩa outcome.

Không nên gọi A/B test là **giải pháp tự động** nếu có ràng buộc an toàn hoặc không thể phân bổ ngẫu nhiên; trong trường hợp đó, cần thận trọng hơn với các giả định nhận dạng và có thể dùng thiết kế quasi-experimental khác khi đủ điều kiện.

## 16. Những lỗi thường gặp khi báo cáo kết quả matching

| Lỗi | Vì sao nguy hiểm | Cách sửa |
| --- | --- | --- |
| SMD tất cả biến dưới 0,1 nên tuyên bố **không còn nhiễu** | SMD không phát hiện biến chưa đo | Nêu rõ conditional exchangeability là giả định |
| Dùng p-value “không significant” để kết luận **cân bằng** | p-value phụ thuộc n và cấu trúc cặp | Dùng SMD, phân phối, overlap |
| Ghép trên số phiên sau t0 | Có thể là mediator/collider | Chỉ dùng X trước can thiệp phù hợp DAG |
| Chỉ báo SMD mean, bỏ qua đuôi | Mean có thể giống nhưng phân phối khác | Xem eCDF, quantile, variance ratio |
| Bỏ 60% treated rồi vẫn gọi ATT cho toàn bộ T | Estimand có thể thay đổi | Báo T được giữ, bị loại, và target mới |
| Ghép có replacement mà coi mỗi control lặp là người độc lập | SE dễ sai | Dùng trọng số và phương sai theo thiết kế |
| Matching theo outcome hoặc p-value hiệu ứng | Chọn thiết kế theo kết quả | Chốt X/thuật toán độc lập outcome |
| Dùng propensity AUC cao làm tiêu chí thành công | Có thể thiếu overlap | Xem support và balance sau matching |
| Chỉ có 12 cặp mà tự tuyên bố kết quả phổ quát | Mẫu quá nhỏ, thiếu đại diện | Giới hạn kết luận, thêm dữ liệu/thiết kế |
| Lấy CI paired t tùy ý làm CI causal chắc chắn | Bỏ qua matching bias/U/thiết kế | Chọn variance estimator phù hợp, báo giả định |
| Tính \(\Gamma=1,5\) rồi gọi đó là mức U thực tế | Gamma là **giả định nhạy cảm**, không đo U | Báo range Gamma và cách diễn giải |
| Áp sign-test bound cho matching many-to-one | Công thức n cặp 1:1 có giả định riêng | Dùng sensitivity method hợp thiết kế |
| Dùng E-value RR cho chênh lệch điểm liên tục | Sai effect scale | Dùng phương pháp nhạy cảm đúng loại tham số |
| Negative control là biến đã exact-match | Đương nhiên cân bằng, ít kiểm tra độc lập | Chọn negative control hợp lệ, chưa bị ép khớp |
| Chênh outcome lớn nên kết luận treatment gây ra | U có thể vừa ảnh hưởng T vừa Y | Kết luận association có điều kiện, kiểm tra causal assumptions |
| Công bố kết quả từ dữ liệu tự tạo như số liệu thực | Gây hiểu nhầm bằng chứng | Gắn nhãn **giả lập/giảng dạy** rõ ràng |

## 17. Bài tập thực hành

Các bài tập sử dụng **bộ dữ liệu giả lập của mục 3** trừ khi đề nêu một ví dụ độc lập. Không trộn dữ liệu với những bài khác của module.

### Bài 1 — Xác định mục tiêu nhân quả

Giả sử tính năng gợi ý lịch đặt được hiển thị cho 12 người và không hiển thị cho 24 người. Viết ATT theo potential outcomes. ATT khác ATE thế nào, và tại sao không thể quan sát trực tiếp hai kết quả tiềm năng cho cùng người?

### Bài 2 — Covariate trước và sau t0

Cho các cột tenure_months, pre7d_sessions, pre30d_spend_kvnd, channel_at_t0, clicked_hint_after_t0, post7d_bookings. Cột nào có thể cân nhắc làm confounder để matching, cột nào không nên đưa vào nếu mục tiêu là total effect? Nêu điều kiện về timestamp.

### Bài 3 — Tính SMD

Trước matching, mean tenure của T là 17 và của C là 9,875 tháng. Độ lệch chuẩn tham chiếu trong bài dẫn tới SMD≈0,881.

1. SMD có đơn vị tháng không?
2. Hệ số dương nói nhóm nào có tenure trung bình cao hơn?
3. Sau exact matching SMD bằng mấy?
4. Điều này có chứng minh U cân bằng không?

### Bài 4 — Cân bằng phân phối

Hai nhóm có mean X đều bằng 5, nhưng các giá trị là T=[0,0,10,10] và C=[4,4,6,6]. Mean SMD bằng 0. Hãy nêu ít nhất ba cách kiểm tra để nhận ra khác biệt khác còn tồn tại.

### Bài 5 — Chọn thuật toán ghép

Một dữ liệu thật có 5.000 treated, nhưng exact matching trên 20 biến liên tục chỉ giữ được 700 người. Nếu mục tiêu ATT cho toàn bộ treated, hệ quả của việc loại 4.300 người là gì? Đề xuất hai hướng xử lý hợp lý và kiểm tra bắt buộc.

### Bài 6 — Tính chênh lệch sau ghép

Trong 12 cặp: 10 cặp có hiệu Y_T−Y_C = +8 điểm; 2 cặp có hiệu −2 điểm. Tính matched mean difference và so với ATT thật = +3 điểm trong thế giới giả lập. Tính mức bias minh họa và nói vì sao nhà phân tích thật không thể tự đo được bias này.

### Bài 7 — Nguồn nhiễu ẩn

Theo cơ chế mô phỏng, U có tác động +5 điểm lên outcome. Trong nhóm T sau ghép, U=1 ở 10/12 người; trong nhóm C đã ghép U=1 ở 2/12 người. Tính phần chênh outcome do U gây ra và đối chiếu với bài 6.

### Bài 8 — Kiểm định dấu dưới giả định Gamma=1

Có 10 cặp hiệu dương và 2 cặp hiệu âm, không tie. Với sharp null tác động bằng 0 cho tất cả người, phân bổ T như ngẫu nhiên 50/50 trong cặp, kiểm định một phía H1 hướng tăng:

1. Viết biểu thức p-value.
2. Tính p-value xấp xỉ.
3. Vì sao không được dùng kết quả để khẳng định thiết kế quan sát thật thỏa Gamma=1?

### Bài 9 — Sensitivity với Gamma=1,5

Cho \(\Gamma=1,5\), xác suất dương lớn nhất theo mô hình nhạy cảm mỗi cặp là \(\Gamma/(1+\Gamma)=0,6\). Viết biểu thức cận trên p-value một phía cho 10/12 dấu dương và kết quả xấp xỉ. Điều này thay đổi kết luận kiểm định 5% như thế nào?

### Bài 10 — Negative controls

Một nghiên cứu dùng pre7d_sessions để exact match. Sau matching, tác giả báo “pre7d_sessions cân bằng nên negative-control test đã đạt”.

Vì sao kiểm tra này ít giá trị như một negative control độc lập? Hãy mô tả tiêu chí để chọn một negative-control outcome đáng tin hơn.

### Bài 11 — Sai số chuẩn sau matching

Một analyst ghép 1:3 với replacement, nhiều treated dùng chung một control, rồi chạy kiểm định t hai mẫu độc lập trên toàn bộ bản ghi đã nhân bản.

Điều gì sai với giả định độc lập? Cần kiểm tra những phần nào khi xây một phương pháp uncertainty phù hợp?

### Bài 12 — Đọc kết quả SMD đúng mức

Sau matching, bốn covariate được đo đều có SMD=0. Một người quản lý nói: “Như vậy tính năng chắc chắn tăng score 6,33 điểm”.

Hãy viết câu trả lời ngắn: tách **điều đã kiểm tra**, **điều chỉ là giả định**, **điều còn thiếu**.

### Bài 13 — Code tái lập bằng Python hoặc R

Tạo lại bảng 36 user giả lập, ghép exact 12 cặp, in SMD trước/sau cho tenure, pre7d_sessions, spend, is_app; in mean hiệu và cận p một phía ở Gamma 1,0 và 1,5. Kiểm tra khóa trùng và không đưa U vào matching.

### Bài 14 — Viết khuyến nghị kinh doanh

Nhóm sản phẩm cân nhắc triển khai gợi ý lịch đặt toàn hệ thống dựa trên một nghiên cứu quan sát đã matching. Hãy đề xuất 4–6 câu báo cáo có **ATT mục tiêu, số T/C còn lại sau ghép, balance, nguy cơ U, sensitivity analysis, chi phí/guardrail và kế hoạch xác nhận**.

### Gợi ý tự đối chiếu

1. **Bài 1:** \(ATT=E[Y(1)-Y(0)\mid T=1]\); ATE lấy kỳ vọng trên toàn quần thể. Mỗi người chỉ nhận một trạng thái can thiệp tại thời điểm nghiên cứu nên không quan sát cả hai kết quả tiềm năng đồng thời.
2. **Bài 2:** tenure, phiên trước t0, chi tiêu trước t0 và kênh tại t0 **có thể** là X nếu phù hợp DAG và có timestamp xác nhận. clicked_hint_after_t0 và post7d_bookings là biến hậu can thiệp, không tự đưa vào matching cho total effect.
3. **Bài 3:** SMD **không thứ nguyên**; SMD dương nghĩa T có mean tenure cao hơn C; sau exact matching SMD=0 cho tenure. Không suy ra U cân bằng.
4. **Bài 4:** Xem **variance ratio**, quantile/P90, histogram, eCDF hoặc KS statistic; hai nhóm mean bằng nhau nhưng phân phối có đuôi khác nhau.
5. **Bài 5:** Chỉ giữ 700/5.000 treated có thể đổi target sang **matched subset**, không còn ATT chung. Cân nhắc coarsened matching/propensity caliper hoặc weighting khi có overlap, thu thập thêm đối chứng; báo positivity, overlap, balance và đặc điểm người bị loại.
6. **Bài 6:** Mean hiệu = \((10\times8+2\times(-2))/12=76/12≈6,33\) điểm. Bias trong **mô phỏng** = 6,33−3 = **3,33 điểm**. Trong dữ liệu thật, \(Y(0)\) của treated không quan sát được nên không tự tính bias như vậy.
7. **Bài 7:** Chênh mean U là \(10/12−2/12=8/12=2/3\); đóng góp từ U là \(5\times2/3≈3,33\) điểm. Cộng tác động thật 3 cho chênh matched 6,33.
8. **Bài 8:** \(P[Binomial(12,0,5)\ge10]=(66+12+1)/4096≈0,0193\). Gamma=1 là **giả định ngẫu nhiên trong cặp**, không được chứng minh bằng SMD; trong mô phỏng thực tế có U gây nhiễu.
9. **Bài 9:** \(P[Binomial(12,0,6)\ge10]≈0,0834\). Vì cận trên lớn hơn 0,05, mức ý nghĩa một phía **không bền vững** khi cho phép mức nhiễu theo giả định Gamma=1,5. Không kết luận U thật bằng 1,5.
10. **Bài 10:** pre7d_sessions đã bị ép cân bằng do exact matching, nên kiểm tra lại nó **không độc lập và không đánh giá U**. Negative control tốt phải **không thể bị T ảnh hưởng**, có cơ chế nhiễu tương đồng với outcome thật và chưa bị tạo cân bằng máy móc.
11. **Bài 11:** Một control dùng lại nhiều lần làm các hiệu không độc lập; việc nhân bản dòng **không tạo thêm thông tin độc lập**. Cần estimator và phương sai phù hợp matching with replacement, trọng số control, phụ thuộc/cụm, matching uncertainty và phân tích U.
12. **Bài 12:** Chỉ biết bốn biến X đã đo cân bằng theo thiết kế. Conditional exchangeability và không nhiễu ẩn vẫn là **giả định chưa kiểm chứng**. Chênh 6,33 là association trong matched sample; cần sensitivity, dữ liệu bổ sung và thiết kế mạnh hơn trước khi tuyên bố tác động.
13. **Bài 13:** Đối chiếu khối Python mục 13 hoặc R mục 14: **36 user; 12 T, 24 C; 12 cặp; bốn SMD sau =0; chênh outcome 76/12≈6,33; p-upper Γ=1≈0,0193 và Γ=1,5≈0,0834**.
14. **Bài 14:** Một báo cáo đúng nêu rõ estimand ATT, số mẫu ban đầu/giữ lại, các SMD và phân phối đã kiểm tra, chênh outcome cùng giới hạn không nhiễu, kết quả nhạy theo Gamma, yêu cầu đánh giá guardrail và đề xuất **A/B ngẫu nhiên hoặc chiến lược nhận dạng khác** nếu phù hợp.

## Kết luận

**Đánh giá cân bằng sau ghép cặp là bước bắt buộc nhưng không đủ để suy luận nhân quả.** SMD, variance ratio, phân phối, overlap và tỷ lệ giữ lại cho biết liệu **những yếu tố trước can thiệp đã đo** có được so sánh công bằng hơn không. Chúng **không xác nhận** giả định không còn biến gây nhiễu chưa quan sát.

Trong ví dụ DATA_ANALYTICS, exact matching làm bốn SMD về 0 nhưng chênh lệch outcome còn **+6,33 điểm**, trong khi ATT thật của **thế giới mô phỏng** chỉ **+3 điểm** vì một biến U ẩn gây nhiễu. Phân tích nhạy cảm theo \(\Gamma\) cho thấy kết luận của kiểm định dấu có thể thay đổi khi nới giả định phân bổ treatment trong cặp. Vì vậy, trước một khuyến nghị triển khai, cần kết hợp **đánh giá cân bằng, giả định nhận dạng, phân tích nhạy cảm, thiết kế xác nhận và giá trị kinh doanh thực tế** để đưa ra **khuyến nghị có căn cứ**.
