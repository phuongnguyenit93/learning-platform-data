# Kiểm tra tương quan giả và yếu tố gây nhiễu có thể có

> **Nguyên tắc:** Hai đại lượng biến động cùng nhau **không có nghĩa** đại lượng này gây ra thay đổi ở đại lượng kia. Trước khi đưa ra khuyến nghị kinh doanh, hãy kiểm tra **đơn vị quan sát, mẫu số, thời gian, cách phân nhóm, biến gây nhiễu, thiên lệch chọn mẫu và cơ chế phát sinh dữ liệu**. Đặc biệt, **tương quan gộp có thể đảo chiều** khi phân tích trong các nhóm liên quan.

Trong chương **Khám phá dữ liệu** của module **DATA_ANALYTICS**, người học chuyển câu hỏi kinh doanh thành kế hoạch phân tích; sử dụng Python hoặc R để khám phá, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo, rồi đưa ra khuyến nghị có căn cứ. EDA (*exploratory data analysis*) là bước kiểm tra xem một mối liên hệ quan sát được **có đáng tin để nghiên cứu tiếp không**, chứ không phải bước tự động chứng minh quan hệ nhân quả.

**Mục tiêu học tập:** Sau bài này, bạn có thể:

1. Phân biệt **tương quan**, **tương quan giả**, **yếu tố gây nhiễu** và **tác động nhân quả**.
2. Nhận diện nghịch lý Simpson khi kết quả gộp khác hoặc đảo chiều so với kết quả theo phân khúc.
3. Dùng pandas hoặc R kiểm tra mối liên hệ gộp, theo nhóm, cơ cấu mẫu và phép chuẩn hóa theo cùng tỷ trọng.
4. Phát hiện quan hệ giả do xu hướng thời gian, quy mô hoạt động, chọn mẫu, dữ liệu trùng hoặc nhiều phép so sánh.
5. Lập danh sách biến cần kiểm tra, tránh điều chỉnh nhầm cho biến xuất hiện **sau can thiệp**.
6. Báo cáo kết quả với độ bất định, giới hạn và hành động phân tích tiếp theo, không biến một phép EDA thành kết luận nhân quả.

## 1. Tương quan nói gì và không nói gì?

**Tương quan (*correlation*)** mô tả mức độ hai biến thay đổi cùng nhau theo một tiêu chí nhất định. Với hai biến số `X` và `Y`, hệ số Pearson được định nghĩa:

\[
r_{XY}=\frac{\operatorname{Cov}(X,Y)}
{\sigma_X\sigma_Y}, \qquad -1\leq r_{XY}\leq 1.
\]

- `r > 0`: hai biến có xu hướng tăng cùng nhau theo quan hệ tuyến tính.
- `r < 0`: một biến lớn hơn đi kèm biến kia nhỏ hơn.
- `r` gần 0: ít bằng chứng về **liên hệ tuyến tính**, nhưng vẫn có thể tồn tại quan hệ phi tuyến.
- `r` cao hoặc `p` nhỏ: **không** tự xác nhận nhân quả, tính phù hợp của mô hình, khả năng khái quát hay tác động kinh doanh.

Khi cả `X` và `Y` là biến nhị phân mã hóa 0/1, Pearson vẫn có thể tính và tương đương hệ số liên hệ phi cho bảng 2×2 theo mã hóa đó. Tuy nhiên, với một KPI tỷ lệ chuyển đổi, báo cáo **tử số, mẫu số và chênh lệch tỷ lệ** thường dễ hiểu hơn chỉ báo một hệ số tương quan.

### Bốn hiện tượng cần tách bạch

| Hiện tượng | Điều quan sát thấy | Diễn giải thận trọng |
|---|---|---|
| **Liên hệ quan sát** | Người được tiếp xúc chiến dịch có tỷ lệ đặt chỗ khác nhóm chưa tiếp xúc. | Chưa biết vì chiến dịch hay vì hai nhóm vốn khác nhau. |
| **Biến gây nhiễu (*confounder*)** | Khách quay lại vừa có xác suất nhận chiến dịch khác, vừa có xác suất đặt chỗ khác. | Sự khác biệt về cơ cấu khách có thể tạo hoặc đảo liên hệ gộp. |
| **Tương quan giả do xu hướng/quy mô** | Số đơn và số lượt hủy đều tăng khi hoạt động nền tảng mở rộng. | Có thể chỉ do số cơ hội phát sinh nhiều hơn; cần xem **tỷ lệ hủy**. |
| **Thiên lệch chọn mẫu** | Chỉ phân tích người đã nhấp vào quảng cáo hoặc người hoàn thành khảo sát. | Mẫu được chọn có thể không đại diện cho toàn bộ người đủ điều kiện. |

Một biến **không** tự trở thành confounder chỉ vì nó liên quan thống kê với kết quả. Cần cân nhắc **thứ tự thời gian** và **cơ chế tạo dữ liệu**. Các biến như khách mới/quay lại, độ tuổi tài khoản hoặc thành phố **được xác định trước lúc tiếp xúc** có thể là ứng viên; số lượt nhấp xảy ra **sau tiếp xúc** thường không thể tùy tiện dùng như biến hiệu chỉnh cho tổng tác động của chiến dịch.

## 2. Chốt câu hỏi kinh doanh và đơn vị quan sát

Giả sử một nền tảng cho thuê cần đánh giá:

> “Người dùng có nhìn thấy thông điệp khuyến khích đặt chỗ có tỷ lệ hoàn thành đặt chỗ trong bảy ngày khác người chưa nhìn thấy không?”

Ví dụ này **chỉ là dữ liệu giả định phục vụ học tập**, không phản ánh kết quả thực tế của bất kỳ doanh nghiệp nào. Đây là **phân tích quan sát**, không phải thử nghiệm A/B ngẫu nhiên: hệ thống có thể hiển thị thông điệp theo thói quen hoặc trạng thái khách hàng.

Trước khi phân tích, hợp đồng dữ liệu cần làm rõ:

| Thành phần | Quy tắc trong bài |
|---|---|
| **Đơn vị quan sát** | Một người dùng đủ điều kiện, một dòng/`user_id`, không phải mỗi lượt truy cập hay mỗi tin nhắn. |
| **Biến giải thích `X`** | `exposure`: `exposed` nếu đã nhìn thấy thông điệp tại mốc đánh giá, `not_exposed` nếu không. |
| **Biến kết quả `Y`** | `converted`: 1 nếu hoàn thành ít nhất một đặt chỗ hợp lệ trong **bảy ngày theo dõi**, ngược lại 0. |
| **Biến phân khúc `Z`** | `segment`: `new` hoặc `returning`; được xác định **trước** thời điểm có thể tiếp xúc thông điệp. |
| **Mẫu số** | Số người đủ điều kiện và được theo dõi đầy đủ theo cùng quy tắc của từng nhóm, không phải số phiên. |
| **Khoảng thời gian** | Bảy ngày sau một mốc bắt đầu so sánh tương đương cho cả hai nhóm; không dùng ngày phát thông điệp cho một nhóm nhưng ngày tạo tài khoản cho nhóm kia nếu không có cơ sở. |
| **Chỉ số** | Tỷ lệ chuyển đổi = số người `converted=1` / số người đủ điều kiện. |
| **Giới hạn** | Đây là liên hệ quan sát, **không phải** ước lượng tác động nhân quả đã được xác định. |

**Chú ý:** Với nhóm không tiếp xúc, phải định nghĩa một mốc thời gian tham chiếu tương đương (*index time*). Nếu chỉ những ai “sống đủ lâu” để nhận thông điệp mới được xếp nhóm tiếp xúc, có thể xuất hiện **thiên lệch thời gian bất tử (*immortal-time bias*)**. Hợp đồng đơn giản trên giả định vấn đề đó đã được xử lý; dữ liệu thực cần kiểm tra.

## 3. Nghịch lý Simpson: kết quả gộp đảo chiều sau khi phân nhóm

Hãy xem bộ dữ liệu gồm **200 người dùng khác nhau**. Mỗi người chỉ xuất hiện một lần.

| Phân khúc trước tiếp xúc | Tiếp xúc thông điệp? | Số người | Số chuyển đổi | Tỷ lệ chuyển đổi |
|---|---|---:|---:|---:|
| Khách **quay lại** | Có (`exposed`) | 20 | 16 | **80%** |
| Khách **quay lại** | Không (`not_exposed`) | 80 | 56 | **70%** |
| Khách **mới** | Có (`exposed`) | 80 | 16 | **20%** |
| Khách **mới** | Không (`not_exposed`) | 20 | 2 | **10%** |
| **Tổng** | | **200** | **90** | **45%** |

### 3.1. Nếu chỉ nhìn dữ liệu gộp

Gộp cả hai phân khúc:

| Tiếp xúc | Số người | Chuyển đổi | Tỷ lệ |
|---|---:|---:|---:|
| Có | **100** | 16 + 16 = **32** | **32%** |
| Không | **100** | 56 + 2 = **58** | **58%** |

Chênh lệch tỷ lệ quan sát ở cấp gộp:

\[
\Delta_{\text{gộp}}=32\%-58\%=\boxed{-26\ \text{điểm phần trăm}}.
\]

Nếu chỉ nhìn bảng này, người phân tích có thể vội kết luận “thông điệp làm giảm chuyển đổi 26 điểm phần trăm”. Kết luận đó **không được hỗ trợ**: ta mới chỉ thấy hai nhóm có tỷ lệ chuyển đổi khác nhau, **chưa có bằng chứng về nguyên nhân**.

### 3.2. Nếu so trong từng phân khúc

| Phân khúc | Exposed | Not exposed | Chênh lệch trong phân khúc |
|---|---:|---:|---:|
| Khách quay lại | 16/20 = **80%** | 56/80 = **70%** | **+10 điểm phần trăm** |
| Khách mới | 16/80 = **20%** | 2/20 = **10%** | **+10 điểm phần trăm** |

**Cả hai phân khúc đều có liên hệ dương** giữa tiếp xúc và chuyển đổi, nhưng số liệu gộp lại cho **liên hệ âm**. Đây là một dạng **nghịch lý Simpson** (*Simpson's paradox*): hướng hoặc độ lớn liên hệ thay đổi khi trộn các nhóm có thành phần khác nhau.

### 3.3. Vì sao có đảo chiều?

Hai nhóm tiếp xúc có **cơ cấu phân khúc rất khác**:

| Cơ cấu khách hàng | Exposed | Not exposed |
|---|---:|---:|
| Khách quay lại | 20/100 = **20%** | 80/100 = **80%** |
| Khách mới | 80/100 = **80%** | 20/100 = **20%** |

Khách quay lại có tỷ lệ chuyển đổi nền cao hơn khách mới trong **cả hai** trạng thái tiếp xúc. Nhưng nhóm exposed chủ yếu là khách mới; nhóm not exposed chủ yếu là khách quay lại. Do đó, tỷ lệ gộp phản ánh **đồng thời** sự khác biệt trong từng phân khúc và **khác biệt thành phần mẫu**.

Công thức phân rã cho tỷ lệ gộp là:

\[
P(Y=1\mid X=x)
=\sum_z P(Y=1\mid X=x,Z=z)\,P(Z=z\mid X=x).
\]

Trong ví dụ:

\[
\begin{aligned}
P(Y=1\mid X=\text{exposed})
&=0{,}8\times0{,}2+0{,}2\times0{,}8=0{,}32,\\
P(Y=1\mid X=\text{not exposed})
&=0{,}7\times0{,}8+0{,}1\times0{,}2=0{,}58.
\end{aligned}
\]

Hai vế sử dụng **trọng số phân khúc khác nhau**; đó là lý do dấu của liên hệ có thể bị đảo khi gộp.

### 3.4. Chuẩn hóa về cùng cơ cấu phân khúc

Để so sánh mô tả trên **cùng một cơ cấu khách hàng tham chiếu**, giả sử mỗi trạng thái tiếp xúc được áp trọng số **50% khách mới và 50% khách quay lại**:

\[
\begin{aligned}
R_{\text{exposed,std}}
&=0{,}5\times80\%+0{,}5\times20\%=50\%,\\
R_{\text{not exposed,std}}
&=0{,}5\times70\%+0{,}5\times10\%=40\%,\\
\Delta_{\text{std}}&=\boxed{+10\ \text{điểm phần trăm}}.
\end{aligned}
\]

Con số +10 điểm phần trăm ở đây là **chênh lệch tỷ lệ được chuẩn hóa theo cơ cấu giả định 50/50**, **không tự động là tác động nhân quả**. Chọn cơ cấu 50/50 chỉ để minh họa. Trong báo cáo thật, phải nói rõ **quần thể mục tiêu** và cách xác định trọng số tham chiếu (ví dụ toàn bộ người dùng đủ điều kiện trong kỳ).

Sự đảo chiều cũng không khẳng định thông điệp tốt cho cả hai nhóm trong thực tế: trong từng phân khúc vẫn có thể tồn tại những khác biệt chưa đo được giữa người thấy và không thấy thông điệp.

## 4. Sơ đồ giả thuyết gây nhiễu

Một cách đặt câu hỏi là vẽ **sơ đồ nhân quả giả định** (*DAG — directed acyclic graph*). Sơ đồ dưới đây biểu diễn **một giả thuyết cần kiểm tra**, không phải quan hệ đã được dữ liệu chứng minh:

```mermaid
flowchart LR
    Z["Z: khách mới / quay lại (trước tiếp xúc)"] --> X["X: có thấy thông điệp"]
    Z --> Y["Y: hoàn thành đặt chỗ"]
    X -. "tác động cần nghiên cứu" .-> Y
```

Nếu `Z` có quan hệ với cả `X` và `Y`, con đường `X ← Z → Y` có thể gây nhiễu cho phép so sánh gộp giữa `X` và `Y`.

**Ba câu hỏi giúp nhận diện ứng viên confounder:**

1. Biến đó có thể **ảnh hưởng hoặc dự đoán khả năng tiếp xúc** thông điệp không?
2. Biến đó có thể **ảnh hưởng hoặc dự đoán khả năng chuyển đổi**, ngay cả khi không có thông điệp không?
3. Biến đó được đo **trước tiếp xúc**, hay có thể bị chính thông điệp làm thay đổi?

Ví dụ ứng viên trong nền tảng cho thuê có thể gồm: khách mới/quay lại, lịch sử đặt chỗ, khu vực, loại sản phẩm, nguồn truy cập ban đầu, mức giá dự kiến, thiết bị **trước can thiệp**, mùa vụ và thời gian. Đây là **danh sách giả thuyết** để đánh giá với chuyên gia miền, không phải chỉ thị đưa tất cả các cột có sẵn vào mô hình.

**Không tự động kiểm soát mọi biến liên quan đến kết quả.** Một biến là hệ quả của thông điệp (ví dụ số lượt nhấp sau khi thấy thông điệp) có thể là **biến trung gian**. Một biến bị tác động bởi cả tiếp xúc và ý định mua còn có thể là **biến va chạm (*collider*)**. Điều chỉnh sai các biến này có thể tạo thêm thiên lệch hoặc làm thay đổi câu hỏi cần trả lời.

## 5. Python/pandas: dựng dữ liệu và phát hiện đảo chiều

Đoạn mã sau tạo đúng **200 quan sát ở cấp người dùng**, từ bốn nhóm đếm đã công bố. Không cần tệp hay dịch vụ bên ngoài. Mỗi `user_id` là duy nhất; các kết quả kiểm tra dựa trên phép tính của bộ dữ liệu giả định.

```python
import numpy as np
import pandas as pd

cells = pd.DataFrame(
    [
        ("returning", "exposed",     20, 16),
        ("returning", "not_exposed", 80, 56),
        ("new",       "exposed",     80, 16),
        ("new",       "not_exposed", 20,  2),
    ],
    columns=["segment", "exposure", "users", "conversions"],
)

assert cells["users"].sum() == 200
assert cells["conversions"].sum() == 90
assert (cells["conversions"] <= cells["users"]).all()

# Mở rộng số đếm thành một dòng/nguời dùng để kiểm tra grain.
records = []
for cell in cells.itertuples(index=False):
    outcomes = [1] * cell.conversions + [0] * (
        cell.users - cell.conversions
    )
    for converted in outcomes:
        records.append({
            "user_id": f"U{len(records) + 1:03d}",
            "segment": cell.segment,
            "exposure": cell.exposure,
            "converted": converted,
        })

users = pd.DataFrame(records)

assert len(users) == 200
assert users["user_id"].is_unique
assert users["converted"].isin([0, 1]).all()
assert users[["segment", "exposure", "converted"]].notna().all().all()

# 1) Tỷ lệ gộp theo trạng thái tiếp xúc.
overall = (
    users.groupby("exposure", as_index=True)
    .agg(
        n_users=("user_id", "nunique"),
        n_converted=("converted", "sum"),
    )
)
overall["rate"] = overall["n_converted"] / overall["n_users"]

# 2) Tỷ lệ theo phân khúc và trạng thái tiếp xúc.
strata = (
    users.groupby(["segment", "exposure"], as_index=True)
    .agg(
        n_users=("user_id", "nunique"),
        n_converted=("converted", "sum"),
    )
)
strata["rate"] = strata["n_converted"] / strata["n_users"]

# 3) Cơ cấu phân khúc trong từng nhóm tiếp xúc.
mix = pd.crosstab(
    users["segment"],
    users["exposure"],
    normalize="columns",
)

# 4) Chuẩn hóa cùng trọng số phân khúc 50/50.
weights = pd.Series({"new": 0.5, "returning": 0.5})
rates_by_segment = strata["rate"].unstack("exposure")

# Nhân mỗi hàng phân khúc với trọng số chung, sau đó cộng theo cột.
standardized = rates_by_segment.mul(
    weights, axis="index"
).sum(axis="index")

# Đối soát những giá trị có thể tính bằng tay.
assert overall.loc["exposed", "n_users"] == 100
assert overall.loc["not_exposed", "n_users"] == 100
assert overall.loc["exposed", "n_converted"] == 32
assert overall.loc["not_exposed", "n_converted"] == 58

assert np.isclose(overall.loc["exposed", "rate"], 0.32)
assert np.isclose(overall.loc["not_exposed", "rate"], 0.58)

assert np.isclose(
    strata.loc[("returning", "exposed"), "rate"], 0.80
)
assert np.isclose(
    strata.loc[("returning", "not_exposed"), "rate"], 0.70
)
assert np.isclose(strata.loc[("new", "exposed"), "rate"], 0.20)
assert np.isclose(
    strata.loc[("new", "not_exposed"), "rate"], 0.10
)

assert np.isclose(mix.loc["new", "exposed"], 0.80)
assert np.isclose(mix.loc["new", "not_exposed"], 0.20)
assert np.isclose(standardized["exposed"], 0.50)
assert np.isclose(standardized["not_exposed"], 0.40)

raw_diff_pp = 100 * (
    overall.loc["exposed", "rate"]
    - overall.loc["not_exposed", "rate"]
)
standardized_diff_pp = 100 * (
    standardized["exposed"] - standardized["not_exposed"]
)

assert np.isclose(raw_diff_pp, -26.0)
assert np.isclose(standardized_diff_pp, 10.0)

print("Gộp:\n", overall)
print("\nTheo phân khúc:\n", strata)
print("\nCơ cấu phân khúc:\n", mix)
print("\nChuẩn hóa 50/50:\n", standardized)
print("\nChênh lệch gộp (điểm %):", raw_diff_pp)
print("Chênh lệch chuẩn hóa (điểm %):", standardized_diff_pp)
```

**Kết quả quan trọng:** chênh lệch gộp là **−26 điểm phần trăm**, nhưng mỗi phân khúc riêng lẻ đều là **+10 điểm phần trăm**, và chênh lệch chuẩn hóa 50/50 cũng là **+10 điểm phần trăm**.

### 5.1. Vì sao dựng ở grain người dùng?

Nếu một người có năm lượt xem thông điệp và hai đặt chỗ, dùng `nrow(events)` làm mẫu số sẽ ngầm biến người đó thành nhiều “người”, sai câu hỏi chuyển đổi **theo người**. Trong hệ thống thật cần xây bảng một người/một lần phân nhóm, kiểm tra ngày bắt đầu và cửa sổ đo đồng nhất, rồi mới tính.

Đoạn mã tạo 200 dòng từ số đếm để minh họa kỹ thuật. Nó **không bổ sung bằng chứng** ngoài bảng bốn dòng ban đầu, và không được xem là dữ liệu ngẫu nhiên hóa hay dữ liệu đại diện cho quần thể thật.

### 5.2. Trực quan hóa gộp và theo phân khúc

```python
import matplotlib.pyplot as plt

fig, axes = plt.subplots(1, 2, figsize=(11, 4))

overall["rate"].mul(100).plot(kind="bar", ax=axes[0])
axes[0].set_title("Tỷ lệ chuyển đổi gộp")
axes[0].set_ylabel("% người chuyển đổi")
axes[0].set_ylim(0, 100)
axes[0].tick_params(axis="x", rotation=0)

rates_by_segment.mul(100).plot(kind="bar", ax=axes[1])
axes[1].set_title("Tỷ lệ theo phân khúc trước tiếp xúc")
axes[1].set_ylabel("% người chuyển đổi")
axes[1].set_ylim(0, 100)
axes[1].tick_params(axis="x", rotation=0)
axes[1].legend(title="Exposure")

plt.tight_layout()
plt.show()
```

Hai biểu đồ phải được **đọc cùng nhau**; nếu chỉ đưa biểu đồ gộp lên dashboard, người xem có thể bỏ qua khác biệt cơ cấu khách hàng.

**Ghi chú biểu đồ:** Khi so sánh tỷ lệ, nên hiển thị thêm **số người ở mỗi thanh**, không chỉ chiều cao thanh. Một thanh 80% từ 20 người có độ bất định khác 80% từ 20.000 người. Không suy ra ý nghĩa thống kê chỉ từ độ cao hoặc khoảng cách giữa các thanh.

## 6. Viết lại kiểm tra mô tả bằng R

Nếu quy trình phân tích dùng R, ta có thể thao tác trực tiếp trên **số đếm tổng hợp** ở bốn tổ hợp. Đoạn mã sau **không phải dữ liệu độc lập thứ hai**, mà là cách tái hiện cùng một ví dụ:

```r
cells <- data.frame(
  segment = c("returning", "returning", "new", "new"),
  exposure = c("exposed", "not_exposed",
               "exposed", "not_exposed"),
  users = c(20L, 80L, 80L, 20L),
  conversions = c(16L, 56L, 16L, 2L)
)

cells$rate <- cells$conversions / cells$users

overall <- aggregate(
  cbind(users, conversions) ~ exposure,
  data = cells,
  FUN = sum
)
overall$rate <- overall$conversions / overall$users
print(overall)

# Trong ví dụ có hai phân khúc với trọng số tham chiếu 50/50:
# Trung bình đơn giản hai tỷ lệ phân khúc ở mỗi exposure.
standardized <- aggregate(
  rate ~ exposure, data = cells, FUN = mean
)
print(standardized)

stopifnot(
  sum(cells$users) == 200,
  sum(cells$conversions) == 90,
  isTRUE(all.equal(
    overall$rate[overall$exposure == "exposed"], 0.32
  )),
  isTRUE(all.equal(
    overall$rate[overall$exposure == "not_exposed"], 0.58
  )),
  isTRUE(all.equal(
    standardized$rate[standardized$exposure == "exposed"], 0.50
  )),
  isTRUE(all.equal(
    standardized$rate[standardized$exposure == "not_exposed"], 0.40
  ))
)
```

**Lưu ý:** `aggregate(rate ~ exposure, FUN = mean)` ở đây là chuẩn hóa 50/50 **chỉ vì có chính xác hai phân khúc và ta chủ động gán trọng số bằng nhau**. Với ba phân khúc hoặc cơ cấu tham chiếu khác, phải viết phép **trung bình có trọng số** theo quần thể mục tiêu; không tự dùng trung bình đơn giản.

## 7. Kiểm tra confounding bằng các bước EDA có hệ thống

Nghịch lý Simpson là một tình huống rõ ràng, nhưng dữ liệu thực tế thường phức tạp hơn. Một quy trình khám phá có cấu trúc giúp tránh “đào dữ liệu đến khi tìm được câu chuyện hợp ý”.

### Bước 1 — Kiểm tra grain, tính đầy đủ và thời gian

- Mỗi `user_id` có một định nghĩa tiếp xúc và một kết quả theo cửa sổ thống nhất không?
- Dữ liệu có retry, join một-nhiều, đổi user ID hoặc người dùng cùng lúc thuộc nhiều nhóm không?
- Người ở hai nhóm có **cùng cơ hội được theo dõi đủ bảy ngày** không? Có dữ liệu đến muộn hoặc tài khoản bị xóa không?
- `segment` được đo trước khi có thể tiếp xúc không? Biến nào là kết quả sau tiếp xúc?
- Việc chỉ giữ người có phiên truy cập hoặc chỉ lấy người hoàn tất hành trình có làm thay đổi quần thể không?

Ví dụ với pandas:

```python
assert users["user_id"].notna().all()
assert users["user_id"].is_unique
assert users["exposure"].isin(["exposed", "not_exposed"]).all()
assert users["segment"].isin(["new", "returning"]).all()
assert users["converted"].isin([0, 1]).all()

quality = {
    "rows": len(users),
    "distinct_users": users["user_id"].nunique(),
    "missing_exposure": int(users["exposure"].isna().sum()),
    "missing_segment": int(users["segment"].isna().sum()),
    "missing_conversion": int(users["converted"].isna().sum()),
}
print(quality)
```

Trong dữ liệu thật, các dòng lỗi phải được báo cáo và xử lý theo quy tắc có thẩm quyền. Không `dropna()` hoặc `fillna(0)` trước khi biết giá trị thiếu tập trung ở nhóm nào và ý nghĩa của nó.

### Bước 2 — Vẽ hoặc lập danh sách biến có thể gây nhiễu

Bắt đầu từ **tri thức nghiệp vụ và thứ tự thời gian**, không bắt đầu từ việc thử từng cột và chọn cột có `p` nhỏ.

| Biến ứng viên trước tiếp xúc | Vì sao có thể liên quan tới tiếp xúc? | Vì sao có thể liên quan tới chuyển đổi? |
|---|---|---|
| Khách mới / quay lại | Hệ thống có thể ưu tiên thông điệp cho khách mới. | Khách quay lại có lịch sử tin tưởng và ý định khác. |
| Nguồn truy cập ban đầu | Chiến dịch có thể chỉ hiển thị ở một kênh. | Người đến từ tìm kiếm chủ đích có thể khác người từ mạng xã hội. |
| Thành phố / thị trường | Thời điểm mở chiến dịch có thể khác giữa thị trường. | Nguồn cung, mùa vụ và quy định địa phương có thể khác. |
| Loại nhu cầu/giá dự kiến | Nhắm mục tiêu thông điệp theo danh mục, khoảng giá. | Giá, loại phòng và mục đích thuê liên quan xác suất đặt. |
| Thời điểm tham gia/cohort | Thông điệp ra mắt vào một tuần cụ thể. | Mùa vụ, lễ và chiến dịch khác cũng thay đổi theo tuần. |
| Thiết bị/phiên bản ứng dụng trước tiếp xúc | Chỉ một số phiên bản hiển thị tính năng. | Trải nghiệm và lỗi kỹ thuật khác theo thiết bị. |

Đây chỉ là **ứng viên cần xác minh**. Một biến có thể không thực sự gây nhiễu hoặc có thể nằm trên đường nhân quả khác. Nếu không có thông tin đo lường và thời điểm, đừng tuyên bố đã “kiểm soát mọi biến”.

### Bước 3 — So sánh cơ cấu hai nhóm

Dùng **số lượng và tỷ lệ thành phần**, không chỉ dùng giá trị trung bình của kết quả:

```python
composition = pd.crosstab(
    users["segment"], users["exposure"], normalize="columns"
)
counts = pd.crosstab(users["segment"], users["exposure"])

print(counts)
print(composition)
```

Trong ví dụ, 80% nhóm exposed là khách mới nhưng 80% nhóm not exposed là khách quay lại. Đó là dấu hiệu **mất cân bằng thành phần mạnh**, cần báo rõ trước khi diễn giải liên hệ gộp.

Trong phân tích quan sát nhiều biến, có thể xem **standardized mean difference (SMD)** hoặc kiểm tra phân phối toàn bộ biến, không chỉ chạy kiểm định `p` cho sự khác biệt baseline. Một chênh lệch có ý nghĩa nghiệp vụ vẫn đáng quan tâm dù `p` không nhỏ, nhất là khi mẫu nhỏ.

### Bước 4 — Ước lượng liên hệ trong từng phân khúc

Đối với biến nhị phân, ưu tiên **tỷ lệ kèm tử số và mẫu số**. Đối với biến liên tục, xem scatter, phân bố, median và đường xu hướng trong từng nhóm. Nếu nhiều biến, có thể thêm mô hình hồi quy **như một kiểm tra liên hệ có điều kiện**, không phải bằng chứng nhân quả tự động.

Đừng chỉ phân nhóm thật nhỏ để thấy kết quả hấp dẫn: phân khúc nhỏ tạo ước lượng không ổn định, đặc biệt khi số người chuyển đổi ít. Cần kế hoạch trước về nhóm quan trọng và cách kiểm soát nhiều so sánh.

### Bước 5 — Chuẩn hóa so sánh và xem độ nhạy

Áp dụng **cùng cơ cấu tham chiếu** theo biến đã chọn, như 50/50 của ví dụ, hoặc cơ cấu người dùng đủ điều kiện trong kỳ. Kiểm tra xem kết luận có đổi khi:

- Dùng cơ cấu quần thể thực tế thay vì trọng số minh họa.
- Tách theo cohort, thị trường hoặc kênh chính.
- Loại giao dịch thử nghiệm, dữ liệu bị nhân dòng, các thời kỳ chưa chốt.
- Đổi cửa sổ đo từ 7 sang 14 ngày **theo kế hoạch phân tích**, không chỉ sau khi thấy kết quả.
- Kiểm tra ảnh hưởng của giá trị thiếu và các biến gây nhiễu chưa đo được.

**Thay đổi kết luận khi đổi cơ cấu trọng số** là thông tin quan trọng: không có một “tỷ lệ điều chỉnh đúng duy nhất” nếu quần thể mục tiêu chưa được xác định.

## 8. Mô hình điều chỉnh: hữu ích nhưng không thay thế thiết kế

Có thể dùng hồi quy logistic để kiểm tra liên hệ giữa tiếp xúc và chuyển đổi **sau khi xét phân khúc**:

```python
# Phần mở rộng nếu môi trường đã cài statsmodels.
import statsmodels.api as sm
import statsmodels.formula.api as smf

model_data = users.assign(
    exposed_bin=users["exposure"].eq("exposed").astype(int)
)

fit = smf.glm(
    "converted ~ exposed_bin + C(segment)",
    data=model_data,
    family=sm.families.Binomial(),
).fit()

print(fit.summary())
print("Odds ratio cho exposed_bin:", np.exp(fit.params["exposed_bin"]))
```

Cần đọc đúng:

- Hệ số `exposed_bin` trong logistic là chênh lệch **log-odds** tại cùng phân khúc theo giả định mô hình. `exp(hệ số)` là **odds ratio**, không phải chênh lệch xác suất hay phần trăm tăng chuyển đổi.
- Mô hình đang giả định ảnh hưởng tiếp xúc **cùng hệ số trên thang log-odds** ở các phân khúc; dữ liệu có thể cần mô hình tương tác `exposed_bin * C(segment)` nếu câu hỏi và cỡ mẫu cho phép.
- Kết quả có điều chỉnh có thể khác phép chuẩn hóa tỷ lệ thô 50/50, vì mô hình và thang đo khác nhau.
- Đưa `segment` vào mô hình không chứng minh đã loại hết confounding; những yếu tố chưa đo, chọn mẫu, sai lệch định nghĩa tiếp xúc hoặc thứ tự thời gian vẫn có thể gây sai lệch.
- Với tỷ lệ chuyển đổi rất thấp, separation, cỡ nhóm nhỏ hoặc dữ liệu lặp theo người, cần phương pháp và kiểm tra chuyên biệt. Không bỏ qua cảnh báo hội tụ hoặc sai số chuẩn.

**Tuyệt đối không nói** “hồi quy đã điều chỉnh ⇒ kết quả là nhân quả” khi chưa có thiết kế nhận diện tác động và giả định có thể bảo vệ.

### 8.1. Biến trung gian và collider: điều chỉnh cũng có thể tạo lỗi

Sơ đồ giả định thứ nhất: thông điệp làm tăng nhấp, rồi nhấp có thể làm tăng đặt chỗ:

```mermaid
flowchart LR
    X["Thông điệp X"] --> M["Số lần nhấp sau tiếp xúc M"]
    M --> Y["Đặt chỗ Y"]
    X --> Y
```

Nếu mục tiêu là **tổng tác động** của thông điệp lên đặt chỗ, điều chỉnh theo `M` có thể **chặn một phần đường tác động cần ước lượng**. `M` là biến trung gian, không đơn giản là confounder cần “kiểm soát”.

Sơ đồ thứ hai: chỉ phân tích người dùng **có phiên hoạt động sau chiến dịch**:

```mermaid
flowchart LR
    X["Tiếp xúc thông điệp X"] --> S["Được chọn vì có phiên hoạt động S"]
    U["Ý định đặt chỗ U (chưa đo)"] --> S
    U --> Y["Chuyển đổi Y"]
```

Nếu vừa `X` vừa ý định `U` ảnh hưởng việc lọt vào mẫu `S`, **lọc dữ liệu theo `S`** có thể tạo liên hệ giả giữa `X` và `U`, rồi giữa `X` và `Y`. Đây là nguy cơ **collider/selection bias**. Vì thế, “thêm nhiều điều kiện lọc để nhóm giống nhau hơn” không phải lúc nào cũng làm phân tích đúng hơn.

## 9. Tương quan giả do quy mô và xu hướng thời gian

Không phải mọi tương quan giả đều cần một biến phân khúc khách. Đôi khi hai đại lượng cùng tăng vì **quy mô hoạt động**.

Ví dụ độc lập sau đây là dữ liệu giả định theo bốn tuần, **không liên quan và không cộng vào mẫu 200 người**:

| Tuần | Tổng đặt chỗ | Số đơn bị hủy | Tỷ lệ hủy |
|---|---:|---:|---:|
| W1 | 100 | 10 | **10%** |
| W2 | 150 | 15 | **10%** |
| W3 | 200 | 20 | **10%** |
| W4 | 250 | 25 | **10%** |

Tương quan Pearson giữa **số đặt chỗ** và **số đơn hủy** bằng **+1** vì hai chuỗi được dựng tăng tuyến tính hoàn hảo. Tuy nhiên, **tỷ lệ hủy không đổi ở 10%**. Từ dữ liệu này không thể kết luận “nền tảng tăng đặt chỗ làm rủi ro hủy trên mỗi đơn tăng”; số lần hủy lớn hơn có thể chỉ do có nhiều đơn hơn.

```python
weekly = pd.DataFrame({
    "week": ["W1", "W2", "W3", "W4"],
    "bookings": [100, 150, 200, 250],
    "cancellations": [10, 15, 20, 25],
})
weekly["cancel_rate"] = (
    weekly["cancellations"] / weekly["bookings"]
)

assert np.isclose(
    weekly["bookings"].corr(weekly["cancellations"]), 1.0
)
assert np.allclose(weekly["cancel_rate"].to_numpy(), 0.10)
print(weekly)
```

**Bài học:** Đối với chỉ số đếm, kiểm tra **mẫu số/exposure** trước khi kết luận sự thay đổi hành vi hay rủi ro. Với dữ liệu theo thời gian, cần xem xu hướng chung, mùa vụ, tự tương quan và thay đổi chính sách/chất lượng thu thập.

### Xu hướng chung có thể làm tương quan tăng ảo

Hai chuỗi đều tăng qua từng tuần có thể có hệ số Pearson cao ngay cả khi không có cơ chế trực tiếp giữa chúng. Có thể:

- Vẽ đường thời gian cho từng biến, kiểm tra có cùng xu hướng, mùa vụ hoặc đứt gãy tại ngày triển khai.
- So sánh trong cùng kỳ hoặc cùng cohort; xem biến được chuẩn hóa theo quy mô.
- Xem **thay đổi theo thời gian** (*first difference*) hoặc phần dư sau khi loại xu hướng **như kiểm tra độ nhạy**, khi phù hợp.
- Chú ý rằng sai phân có thể làm mất thông tin dài hạn và tăng nhiễu; việc khử xu hướng không tự tạo bằng chứng nhân quả.
- Kiểm tra dữ liệu đến muộn, backfill, timezone và thay đổi định nghĩa đo lường trước khi gọi biến động là xu hướng thật.

Nếu hai biến tăng hoàn toàn tuyến tính theo thời gian, sau khi loại xu hướng phần dư có thể gần như không còn biến thiên; khi đó **không đủ thông tin** để ước lượng liên hệ riêng một cách đáng tin. Không ép mô hình trả ra hệ số để lấp khoảng trống bằng chứng.

## 10. EDA có thể phát sinh tương quan giả vì cách xử lý dữ liệu

| Nguồn sai lệch | Dấu hiệu dễ thấy | Kiểm tra/cách khắc phục |
|---|---|---|
| **Join một-nhiều** | Người có nhiều event bị nhân thành nhiều dòng; đếm như nhiều người. | Kiểm tra khóa và cardinality, `merge(validate=...)` khi đúng kỳ vọng, tính KPI ở grain người dùng. |
| **Thiếu dữ liệu khác nhau giữa các nhóm** | Nhóm exposed bị thiếu conversion hoặc nguồn truy cập nhiều hơn. | Báo số và tỷ lệ thiếu theo nhóm; kiểm tra cơ chế thiếu trước khi loại. |
| **Định nghĩa cohort sai** | Nhóm được tiếp xúc sau ngày tham gia lâu hơn nhưng so theo ngày tạo tài khoản. | Đồng bộ index time và cửa sổ theo dõi; xét thiên lệch thời gian bất tử. |
| **Phân khúc theo biến sau tiếp xúc** | Chỉ phân tích người đã nhấp hoặc đã truy cập một trang cụ thể. | Vẽ DAG; phân biệt mediator, collider và confounder trước khi lọc. |
| **Làm sạch phụ thuộc kết quả** | Chỉ giữ đơn thành công hoặc người mua để phân tích chuyển đổi. | Giữ mẫu số gồm người không chuyển đổi và quy tắc loại trừ thống nhất. |
| **Ngày, timezone, kỳ chốt không nhất quán** | Hai nhóm có chu kỳ đo khác nhau hoặc dữ liệu cuối ngày chưa đủ. | Chuẩn hóa thời gian nghiệp vụ và gắn trạng thái chốt dữ liệu. |
| **Thay đổi chính sách đồng thời** | Hiển thị chiến dịch cùng lúc giảm giá hoặc tăng nguồn cung. | Ghi lịch sử can thiệp; cân nhắc thiết kế thí nghiệm hoặc nhóm đối chứng phù hợp. |
| **Tìm nhiều cặp biến rồi chỉ báo liên hệ mạnh** | EDA thấy hàng trăm tương quan, chọn một kết quả cực đoan. | Ghi rõ đây là giả thuyết khám phá; kiểm định trên dữ liệu độc lập/điều chỉnh đa kiểm định. |
| **Outlier và quan hệ phi tuyến** | Một điểm cực trị kéo Pearson hoặc biểu đồ hình chữ U. | Xem scatter/boxplot, median, Spearman, biến đổi hợp lý; không xóa outlier tùy tiện. |
| **Tổng hợp quá mức** | Tương quan cấp thành phố được diễn giải thành hành vi cá nhân. | Tránh **ngụy biện sinh thái (*ecological fallacy*)**; đối chiếu ở cấp phù hợp với câu hỏi. |
| **Đảo chiều nguyên nhân** | Mức độ dùng app và số thông điệp cùng tăng. | Hỏi liệu người có ý định mua cao **được gửi thêm** thông điệp thay vì thông điệp tạo ý định. |
| **Một phần dữ liệu rò rỉ từ tương lai** | Đặc trưng chứa thông tin sau khi đơn đã hoàn tất. | Đóng băng dữ liệu tại thời điểm quyết định, kiểm tra tính sẵn có của feature. |

Không nên cố khắc phục mọi dấu hiệu này bằng một câu lệnh `drop_duplicates()`, `fillna(0)` hay bằng cách thêm tất cả biến vào hồi quy. Mỗi thao tác cần **mục đích và quy tắc nghiệp vụ có thể kiểm chứng**.

## 11. Khi nào được nói về tác động nhân quả?

**EDA tạo giả thuyết và phát hiện nguy cơ sai lệch**. Để ước lượng tác động nhân quả của một thông điệp, cần thiết kế nhận diện và các giả định riêng.

| Thiết kế | Thế mạnh | Giới hạn cần kiểm tra |
|---|---|---|
| **A/B ngẫu nhiên** | Phân bổ ngẫu nhiên giúp cân bằng các yếu tố trước can thiệp **trên kỳ vọng**. | Phải kiểm tra đơn vị gán, sample-ratio mismatch, tuân thủ nhóm, attrition, spillover và thời gian đo. |
| **Quan sát có điều chỉnh theo biến trước tiếp xúc** | Giảm một phần khác biệt cơ cấu đã đo được. | Không bảo đảm loại confounder **không đo được**, sai mô hình hay sai thời gian. |
| **Ghép đối tượng / trọng số xác suất** | Có thể tạo nhóm so sánh gần hơn theo biến đo được. | Cần overlap/positivity, kiểm tra cân bằng sau ghép và độ ổn định trọng số. |
| **Trước–sau** | Dễ phát hiện thay đổi theo thời gian. | Không tự tách ảnh hưởng mùa vụ, xu hướng hoặc các thay đổi đồng thời. |
| **Difference-in-differences** | Có thể so thay đổi giữa nhóm can thiệp/đối chứng. | Cần xem giả định **xu hướng song song** và các yếu tố khác; không chỉ chạy công thức. |

Không có phương pháp nào biến một dữ liệu sai grain hoặc sai mốc thời gian thành bằng chứng nhân quả đáng tin. Khi mục tiêu thật sự là quyết định triển khai tính năng, một thí nghiệm ngẫu nhiên với metric, guardrail và cỡ mẫu đã định trước thường có sức thuyết phục hơn tương quan quan sát đơn thuần — nếu việc thực hiện thử nghiệm là khả thi và phù hợp.

### Khi có nhiều ứng viên confounder

Có thể sử dụng chuẩn hóa trực tiếp, hồi quy, matching, propensity score, hoặc các phương pháp chuyên sâu hơn. Tuy nhiên:

- **Dự đoán tốt** xác suất chuyển đổi không đồng nghĩa **ước lượng tác động tốt**.
- Chọn biến dựa trên cơ chế và thời điểm đo, không chỉ theo mức tương quan cao với `Y`.
- Phải kiểm tra có đủ dữ liệu ở **mọi tổ hợp có ý nghĩa của `X` và `Z`** hay không. Nếu một phân khúc chỉ có nhóm exposed, không thể ước lượng so sánh trong phân khúc từ dữ liệu đó mà không ngoại suy mạnh.
- Sau điều chỉnh vẫn nên báo **ước lượng thô** để người đọc thấy thay đổi đến từ điều chỉnh nào.
- Không diễn giải một kết quả không có ý nghĩa thống kê thành bằng chứng tác động bằng 0; cần khoảng tin cậy và mức hiệu ứng tối thiểu quan trọng.

## 12. Báo cáo kết quả EDA một cách trung thực

Một báo cáo tốt phân biệt **điều đã quan sát**, **giả thuyết giải thích** và **điều chưa thể kết luận**.

### Ví dụ báo cáo ngắn cho nhóm sản phẩm

> “Trong dữ liệu giả định gồm 200 người dùng, tỷ lệ chuyển đổi gộp của nhóm nhìn thấy thông điệp là **32% (32/100)**, thấp hơn nhóm không nhìn thấy **58% (58/100)**, chênh lệch **−26 điểm phần trăm**. Tuy nhiên, hai nhóm có cơ cấu người dùng rất khác: **80%** nhóm thấy thông điệp là khách mới, trong khi **80%** nhóm không thấy là khách quay lại. Khi tách theo khách mới/quay lại, nhóm có tiếp xúc cao hơn **10 điểm phần trăm** trong mỗi phân khúc. Chuẩn hóa cùng cơ cấu 50/50 cho chênh lệch mô tả **+10 điểm phần trăm**. Đây là **liên hệ quan sát**; chưa đủ cơ sở quy kết thông điệp gây tăng hay giảm chuyển đổi. Đề xuất xác minh quy tắc hiển thị, mốc theo dõi, các confounder khác và cân nhắc A/B ngẫu nhiên trước khi quyết định triển khai.”

Đây là mô tả có thể kiểm chứng bằng các bảng và phép tính đã công bố, thay vì báo một hệ số tương quan đơn lẻ.

### Mẫu checklist chuyển từ EDA sang quyết định

```text
1. QUYẾT ĐỊNH:
   - Nhóm kinh doanh sẽ quyết định điều gì sau phân tích?
   - Hiệu ứng nhỏ nhất có ý nghĩa kinh tế là bao nhiêu?

2. DỮ LIỆU:
   - Grain và khóa duy nhất:
   - Định nghĩa exposure, outcome, index time, cửa sổ đo:
   - Dòng bị loại, NA, retry, mức độ đầy đủ:
   - Quần thể mục tiêu và các phân khúc được xác định trước:

3. KHÁM PHÁ:
   - Hiệu ứng gộp (số đếm, mẫu số, chênh lệch):
   - Hiệu ứng theo phân khúc, cỡ nhóm:
   - Mất cân bằng thành phần và biến có thể gây nhiễu:
   - Xu hướng thời gian, outlier, sự kiện đồng thời:
   - Có đảo chiều/nhạy với trọng số hoặc chọn mẫu không?

4. DIỄN GIẢI:
   - Chỉ là liên hệ hay đã có thiết kế nhân quả?
   - Các biến điều chỉnh có chắc chắn xảy ra trước exposure?
   - Giới hạn do confounder chưa đo, attrition, selection:
   - Mức độ bất định và khả năng khái quát:

5. HÀNH ĐỘNG:
   - Có nên thử nghiệm thêm, thu thập biến, sửa pipeline?
   - Người chịu trách nhiệm, mốc kiểm tra và điều kiện công bố:
```

Nếu có kết quả kiểm định hoặc hồi quy tiếp theo, cần nêu rõ phương pháp, giả định, khoảng tin cậy, độ bất định và việc kiểm soát nhiều kiểm định. **Đừng chọn một phân khúc thuận lợi sau khi nhìn dữ liệu rồi trình bày như giả thuyết đã xác định trước.**

## 13. Bài tập tự kiểm tra

Các câu dưới đây dùng **bộ dữ liệu 200 người** ở mục 3, trừ khi đề bài nói rõ bộ dữ liệu bốn tuần độc lập ở mục 9. Hãy tự tính rồi mới mở gợi ý.

**Bài 1 — Tỷ lệ gộp.** Nhóm exposed có 32/100 người chuyển đổi, nhóm not exposed có 58/100. Chênh lệch exposed trừ not exposed là bao nhiêu điểm phần trăm? Có thể kết luận tác động nhân quả không?

**Bài 2 — Trong từng phân khúc.** Tính tỷ lệ chuyển đổi và chênh lệch ở khách mới, khách quay lại. Hiện tượng hướng liên hệ ở cấp gộp trái ngược với cấp phân khúc gọi là gì?

**Bài 3 — Vì sao đảo chiều?** Trong nhóm exposed có bao nhiêu phần trăm là khách mới? Trong nhóm not exposed có bao nhiêu phần trăm là khách quay lại? Vì sao điều này ảnh hưởng tỷ lệ gộp?

**Bài 4 — Chuẩn hóa.** Với trọng số 50% khách mới, 50% khách quay lại ở cả hai trạng thái tiếp xúc, tính tỷ lệ chuẩn hóa và chênh lệch chuẩn hóa. Đây có phải tác động nhân quả đã được xác định không?

**Bài 5 — Mẫu số.** Người A có năm phiên truy cập và một đặt chỗ; người B có một phiên truy cập và không đặt. Muốn đo tỷ lệ **theo người**, mẫu số là hai người hay sáu phiên? Lỗi gì xảy ra khi xem phiên là người độc lập?

**Bài 6 — Tương quan theo quy mô.** Trong bốn tuần, số đặt chỗ lần lượt là 100, 150, 200, 250; số đơn hủy là 10, 15, 20, 25. Tương quan số đếm và tỷ lệ hủy có điều gì đáng chú ý?

**Bài 7 — Chọn biến điều chỉnh.** `segment` được đo trước chiến dịch, nhưng `clicked_after_exposure` được ghi sau khi người dùng nhìn thấy thông điệp. Có nên đưa cả hai vào hồi quy khi mục tiêu là **tổng tác động** của thông điệp không? Vì sao?

**Bài 8 — Phân tích đúng hay sai?** Người phân tích chỉ giữ các user có ít nhất một phiên hoạt động sau chiến dịch rồi so chuyển đổi giữa exposed/not exposed. Nêu một cơ chế khiến việc chọn mẫu này tạo liên hệ giả.

**Bài 9 — Bước tiếp theo.** Nếu nhóm sản phẩm muốn ra quyết định triển khai, hãy đề xuất một thiết kế thu thập dữ liệu/thử nghiệm, hai guardrail và một kiểm tra chất lượng dữ liệu trước khi phân tích.

<details>
<summary>Gợi ý tự đối chiếu</summary>

- **Bài 1:** `32% − 58% = −26 điểm phần trăm`. Chưa thể quy kết nhân quả, vì đây là so sánh quan sát với cơ cấu khách không tương đương.
- **Bài 2:** Khách quay lại: 80% so với 70%, **+10 điểm phần trăm**. Khách mới: 20% so với 10%, **+10 điểm phần trăm**. Hướng liên hệ bị đảo khi gộp là **nghịch lý Simpson**.
- **Bài 3:** Nhóm exposed có **80% khách mới**; nhóm not exposed có **80% khách quay lại**. Khách quay lại có tỷ lệ chuyển đổi nền cao hơn, nên trọng số phân khúc khác nhau kéo tỷ lệ gộp theo hướng khác.
- **Bài 4:** Exposed chuẩn hóa = `0,5×0,8 + 0,5×0,2 = 0,5` (**50%**). Not exposed = `0,5×0,7 + 0,5×0,1 = 0,4` (**40%**). Chênh lệch **+10 điểm phần trăm**; vẫn là so sánh mô tả với giả định cơ cấu mục tiêu và chưa xử lý hết confounding có thể có.
- **Bài 5:** Mẫu số là **2 người**, tỷ lệ chuyển đổi `1/2 = 50%`. Sáu phiên là mẫu số của một KPI **theo phiên**, không phải theo người; còn các phiên từ cùng một người không độc lập.
- **Bài 6:** Tương quan giữa hai **số đếm** bằng +1 theo dữ liệu giả định, nhưng tỷ lệ hủy là **10% ở mọi tuần**. Quy mô hoạt động làm hai số cùng tăng; không cho thấy rủi ro hủy trên mỗi đơn tăng.
- **Bài 7:** `segment` có thể là confounder cần xét do được xác định **trước tiếp xúc**. `clicked_after_exposure` có thể là mediator hoặc collider; điều chỉnh máy móc có thể chặn tác động hoặc tạo thiên lệch. Cần DAG và mục tiêu ước lượng rõ ràng.
- **Bài 8:** Nếu việc có phiên hoạt động sau chiến dịch bị ảnh hưởng bởi cả thông điệp và ý định mua tiềm ẩn, lọc theo hoạt động có thể tạo **selection/collider bias**.
- **Bài 9:** Có thể gán ngẫu nhiên người dùng đủ điều kiện trước tiếp xúc, dùng cùng cửa sổ đo 7 ngày, phân tích theo nhóm được gán. Guardrail ví dụ: tỷ lệ hủy, tỷ lệ khiếu nại hoặc độ trễ thao tác; kiểm tra chất lượng ví dụ: `user_id` duy nhất và tỷ lệ phân nhóm/độ phủ outcome đúng như kế hoạch. Mọi tiêu chí cần được xác định trước khi xem kết quả.

</details>

## Ghi nhớ

- **Tương quan không đồng nghĩa nhân quả.** Hãy bắt đầu từ grain, mẫu số, thời gian và cơ chế thu thập dữ liệu.
- **Nghịch lý Simpson** cho thấy kết quả gộp có thể **đảo chiều** so với kết quả trong từng phân khúc khi cơ cấu nhóm khác nhau.
- Kiểm tra **confounder được đo trước tiếp xúc**, nhưng không tùy tiện điều chỉnh biến trung gian, collider hoặc biến sau can thiệp.
- Đối với hai số đếm cùng tăng, hãy kiểm tra **tỷ lệ, exposure/quy mô hoạt động, xu hướng và mùa vụ** trước khi gọi đó là thay đổi hành vi.
- EDA giúp hình thành giả thuyết và phát hiện rủi ro sai lệch; kết luận đủ để ra quyết định cần **độ bất định, kiểm tra độ nhạy, thiết kế nhân quả phù hợp và minh bạch giới hạn dữ liệu**.

