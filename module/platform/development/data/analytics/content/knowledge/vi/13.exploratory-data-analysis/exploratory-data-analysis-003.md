# Phân tích biến phân loại, nhóm hiếm và giá trị chưa biết

> **Chương:** Khám phá dữ liệu  
> **Học phần:** DATA_ANALYTICS — chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu; dùng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo, từ đó đưa ra khuyến nghị có căn cứ.  
> **Mục tiêu:** mô tả phân bố biến phân loại đúng mẫu số; chuẩn hóa nhãn; nhận diện nhóm hiếm, giá trị chưa biết và dữ liệu thiếu; quyết định khi nào gộp nhóm; so sánh KPI theo nhóm mà không đưa ra kết luận quá mức từ những nhóm có ít quan sát.

## 1. Một cột phân loại tưởng đơn giản có thể làm lệch kết luận

Giả sử nhóm marketing hỏi: **“Kênh thu hút nào mang lại tỷ lệ mua hàng tốt hơn, và dữ liệu nguồn truy cập đã đủ tin cậy chưa?”** Dữ liệu chứa cột `source_channel`. Những giá trị như `Organic`, `organic`, `Organic ` có thể cùng chỉ một kênh; ngược lại, `Unknown`, ô trống và một kênh hiếm **không mang cùng ý nghĩa**.

Nếu cộng các nhãn chưa chuẩn hóa, một kênh bị tách thành nhiều nhóm giả. Nếu bỏ các hàng không rõ kênh, mẫu số của tỷ lệ chuyển đổi bị thu hẹp. Nếu gộp mọi nhóm có một phiên vào “Khác”, kết quả có thể đánh mất một kênh kinh doanh quan trọng hoặc che khuất lỗi ghi nhận.

Vì vậy **khám phá biến phân loại** không chỉ là gọi `value_counts()`. Ta cần trả lời:

1. Những nhãn nào xuất hiện và chúng đại diện cho điều gì?
2. Có bao nhiêu quan sát và tỷ trọng của **mỗi nhóm**, tính trên mẫu số nào?
3. Nhãn nào là **nhóm kinh doanh thật nhưng hiếm**, nhãn nào **không rõ**, nhãn nào **bị thiếu** hoặc **không nằm trong danh mục hợp lệ**?
4. Khi phân nhóm để tính KPI, tỷ lệ chuyển đổi và tổng số phiên có còn đúng không?
5. Việc gộp nhóm có làm mất thông tin phục vụ quyết định hoặc tạo rò rỉ khi dùng dữ liệu cho mô hình dự báo không?

## 2. Hiểu loại biến và cấp độ bản ghi trước khi đếm

**Biến phân loại (categorical variable)** gán một bản ghi vào một lớp giá trị. Không phải mọi mã số đều là biến định lượng:

| Loại biến | Ví dụ | Cách mô tả phù hợp |
|:--|:--|:--|
| **Danh nghĩa (*nominal*)** | Kênh `Organic`, `Paid`, `Referral`; khu vực bán hàng. | Số lượng, tỷ trọng, nhóm hiếm, bảng chéo; **không tính trung bình tên/mã**. |
| **Thứ bậc (*ordinal*)** | Mức hài lòng `Thấp`, `Trung bình`, `Cao`. | Đếm từng mức **và giữ thứ tự có ý nghĩa**; khi gộp, không tùy ý phá trật tự. |
| **Nhị phân (*binary*)** | `converted` = 0/1; có/không đăng ký. | Tổng số 1 và 0, tỷ lệ trên mẫu số được định nghĩa. |
| **Mã định danh (*identifier*)** | `session_id`, `customer_id`, mã đơn. | Kiểm tra trùng và thiếu khóa; **không tự xem từng mã là một phân khúc**. |

Grain trong ví dụ dưới là **một dòng/một phiên truy cập hợp lệ đã được hệ thống phân tích quan sát**. Biến `converted` bằng **1** nếu phiên có ít nhất một đơn thành công theo quy ước của bài; mỗi phiên chỉ đếm một lần. Không suy diễn sang **số khách hàng duy nhất** hoặc tất cả traffic thực tế nếu còn những phiên không hề được theo dõi.

## 3. Bộ dữ liệu giả định: 20 phiên theo nguồn truy cập

**Đây là dữ liệu tự tạo cho bài học**, không phải dữ liệu thực của doanh nghiệp. Các ngày và thời điểm hoàn tất đã được chốt trong một kỳ quan sát; không có phiên nào bị lặp `session_id`. Bảng cố tình có những biến thể viết hoa/thừa khoảng trắng, một nhãn `Unknown` do nguồn cung cấp và một ô thực sự thiếu.

| session_id | source_channel nguyên bản | converted |
|:--|:--|--:|
| S01 | Organic | 1 |
| S02 | organic | 0 |
| S03 | `Organic ` (thừa khoảng trắng cuối) | 1 |
| S04 | ORGANIC | 0 |
| S05 | Organic | 0 |
| S06 | organic | 1 |
| S07 | Organic | 0 |
| S08 | Organic | 0 |
| S09 | Paid | 1 |
| S10 | paid | 0 |
| S11 | ` Paid ` (thừa khoảng trắng hai bên) | 0 |
| S12 | PAID | 0 |
| S13 | paid | 0 |
| S14 | Referral | 1 |
| S15 | referral | 0 |
| S16 | Referral | 0 |
| S17 | Email | 1 |
| S18 | Affiliate | 0 |
| S19 | Unknown (nhãn nguồn) | 0 |
| S20 | **NULL** (không có giá trị) | 0 |

**Hợp đồng dữ liệu minh họa:** `source_channel` phải thuộc các kênh hợp lệ `Organic`, `Paid`, `Referral`, `Email`, `Affiliate` hoặc có trạng thái thiếu được phân loại rõ. `"Unknown"` là chuỗi do hệ thống nguồn cung cấp để báo rằng nguồn truy cập chưa xác định; ô `NULL` nghĩa là giá trị không được ghi vào trường. Hai tình trạng đó đều cần theo dõi, nhưng **không được coi là một kênh quảng cáo thật**.

### 3.1. Tổng hợp thủ công sau chuẩn hóa

Quy tắc chuẩn hóa: bỏ khoảng trắng dư ở hai đầu; không phân biệt chữ hoa/thường; ánh xạ các nhãn đã biết về tên chuẩn. **Không tự sửa** một nhãn bất ngờ thành kênh phổ biến nhất.

| Nhãn sau chuẩn hóa | Số phiên | Số phiên mua | Tỷ lệ trên 20 phiên | Tỷ lệ mua trong nhóm |
|:--|--:|--:|--:|--:|
| Organic | **8** | **3** | **40%** | **37,50%** |
| Paid | **5** | **1** | **25%** | **20,00%** |
| Referral | **3** | **1** | **15%** | **33,33%** |
| Email | **1** | **1** | **5%** | **100%** |
| Affiliate | **1** | **0** | **5%** | **0%** |
| Unknown | **1** | **0** | **5%** | **0%** |
| Missing (NULL gốc) | **1** | **0** | **5%** | **0%** |
| **Tổng** | **20** | **6** | **100%** | **30,00% trên toàn tập** |

Ví dụ, tỷ lệ mua Organic là `3/8 = 37,50%`. Tỷ lệ mua toàn bộ tập quan sát là `6/20 = 30%`. **100% của Email chỉ là 1 phiên mua trong 1 phiên**, không đủ căn cứ để tuyên bố Email là kênh tối ưu. Tương tự, 0% của Affiliate dựa vào đúng một phiên.

**Quy tắc mẫu số:** cột “tỷ lệ trên 20 phiên” mô tả **cơ cấu nguồn**; cột “tỷ lệ mua trong nhóm” mô tả **hiệu quả quan sát trong nhóm**. Không tráo hai mẫu số khi báo cáo.

## 4. Giá trị chưa biết, thiếu, không hợp lệ và nhóm hiếm khác nhau thế nào?

| Trạng thái | Ví dụ | Cách hiểu đúng | Xử lý gợi ý |
|:--|:--|:--|:--|
| **Nhóm hợp lệ nhưng hiếm** | `Email` chỉ có 1 phiên. | Kênh là thật, hiện ít quan sát trong kỳ. | Giữ nhãn gốc; cân nhắc gộp **chỉ cho một mục đích báo cáo/mô hình cụ thể**. |
| **Unknown có chủ ý từ nguồn** | Chuỗi `"Unknown"` ở S19. | Hệ nguồn xác nhận chưa xác định được nguồn truy cập. | Ghi riêng `Unknown` và điều tra cơ chế gán nguồn. |
| **Missing/null** | `None`/`NaN` ở S20. | Trường không có giá trị; chưa biết nguyên nhân. | Ghi riêng `Missing`, kiểm tra đường ghi nhận và dữ liệu gốc. |
| **Unmapped/invalid** | Chuỗi `"Orgnaic"` hoặc mã kênh không có trong danh mục. | Có dữ liệu nhưng không thể chuẩn hóa bằng danh mục hiện tại. | Gắn `Unmapped`, lưu giá trị gốc để rà soát; **không tự đoán**. |
| **Unseen khi chấm điểm** | Một kênh hợp lệ mới xuất hiện sau khi mô hình đã được huấn luyện. | Không thuộc danh sách nhóm có trong tập huấn luyện, dù hợp lệ ở thời điểm mới. | Dùng chính sách `Unseen` hoặc `Other` đã chốt từ train; không đánh đồng với dữ liệu thiếu. |
| **Not applicable** | Kênh truy cập không áp dụng cho giao dịch tại quầy. | Không phải lỗi nếu quy tắc nghiệp vụ đã xác nhận. | Đặt nhóm `Not applicable` riêng; không ép thành `Unknown`. |

**Không ghép `Unknown` và `Missing` vào “Other (rare)” chỉ vì mỗi nhóm có một dòng.** “Other” dành cho các **nhãn hợp lệ** nhưng nhỏ theo quy tắc gộp; “Unknown/Missing” mô tả **chất lượng nhận diện**, có thể cần một kế hoạch sửa dữ liệu khác.

Một tỷ lệ thiếu nhỏ không bảo đảm vô hại. Nếu các phiên không xác định kênh có hành vi mua khác nhau hoặc tập trung ở một thiết bị, tính tỷ lệ chỉ trên nhóm biết kênh có thể bị lệch. Trong bộ mẫu:

```text
Tỷ lệ biết kênh = 18 / 20 = 90%
Tỷ lệ Unknown hoặc Missing = 2 / 20 = 10%

Tỷ lệ mua toàn bộ phiên quan sát = 6 / 20 = 30,00%
Tỷ lệ mua khi CHỈ giữ 18 phiên có kênh hợp lệ = 6 / 18 = 33,33%
```

Hai tỷ lệ 30% và 33,33% mô tả **hai tập khác nhau**. Không được gọi 33,33% là tỷ lệ toàn bộ phiên. Ngoài ra, bảng này không cho biết **những phiên không vào hệ thống tracking**; muốn kiểm tra độ phủ toàn traffic phải có nguồn đối soát độc lập.

## 5. Phân tích tần suất và quyết định gộp nhóm hiếm

### 5.1. Tiêu chí nào làm một nhóm trở thành hiếm?

Có nhiều quy tắc tùy mục tiêu:

- **Theo số đếm tuyệt đối:** ví dụ nhóm hợp lệ có **ít hơn 3 phiên** trong kỳ.
- **Theo tỷ trọng:** ví dụ nhóm chiếm dưới 1% tập train hoặc tập báo cáo.
- **Theo khả năng ước lượng:** muốn tính tỷ lệ mua, cần xét cả **số phiên và số phiên mua**; một nhóm có 100 phiên nhưng chỉ 1 chuyển đổi vẫn có ước lượng tỷ lệ chưa ổn định.
- **Theo nghiệp vụ:** một kênh mới có thể ít phiên nhưng quan trọng cho chiến lược; phải giữ riêng ngay cả khi dưới ngưỡng thông thường.

**Trong ví dụ học, chọn rõ quy tắc `count < 3` chỉ áp dụng cho nhãn hợp lệ.** Vì thế `Email` (1) và `Affiliate` (1) được gộp thành `Other (rare)`; `Referral` (3) **không** thuộc nhóm hiếm theo ngưỡng này. `Unknown` (1) và `Missing` (1) vẫn độc lập.

**Kết quả sau gộp:**

| Nhóm báo cáo | Số phiên | Số phiên mua | Tỷ lệ mua |
|:--|--:|--:|--:|
| Organic | 8 | 3 | 37,50% |
| Paid | 5 | 1 | 20,00% |
| Referral | 3 | 1 | 33,33% |
| Other (rare): Email + Affiliate | 2 | 1 | 50,00% |
| Unknown | 1 | 0 | 0,00% |
| Missing | 1 | 0 | 0,00% |
| **Tổng** | **20** | **6** | **30,00%** |

Đối soát: trước và sau gộp vẫn có **20 phiên, 6 phiên mua**. Gộp nhãn làm thay đổi **độ chi tiết**, không được làm thay đổi đối tượng phân tích hoặc tổng KPI. **50% của Other chỉ là 1/2**, không phải bằng chứng chắc chắn rằng các kênh nhỏ hoạt động tốt hơn Paid.

### 5.2. Khi nào không nên gộp?

- Khi nhãn thuộc một **nhóm rủi ro quan trọng**, một chiến dịch thí điểm cần theo dõi riêng hoặc một chiều phân loại bắt buộc trong báo cáo pháp lý.
- Khi Email và Affiliate có **cơ chế kinh doanh rất khác nhau**: gộp chỉ giúp biểu đồ gọn chứ không khẳng định chúng có cùng hành vi.
- Khi thời gian/địa bàn làm số đếm dao động mạnh: một nhãn hiếm tuần này có thể phổ biến tháng tới; cần xem nhiều kỳ hoặc tách nhóm cho quyết định cụ thể.
- Khi dùng gộp để giấu lỗi mã hóa hay các giá trị ngoài danh mục: `Unmapped` không được xem là kênh nhỏ hợp lệ.

Hãy giữ **cột nguyên bản, cột chuẩn hóa và cột gộp**. Như vậy người khác có thể tái kiểm tra quá trình, và báo cáo chi tiết vẫn có cơ sở.

## 6. Python/pandas: tạo dữ liệu, chuẩn hóa và kiểm tra

Đoạn mã dưới đây sử dụng `pandas`, tạo đúng 20 phiên ngay trong bộ nhớ. Đây là **mã thực hành để người học tự chạy**; bài không khẳng định đã chạy trên dữ liệu thực.

```python
import pandas as pd

sessions = pd.DataFrame(
    [
        ("S01", "Organic", 1),
        ("S02", "organic", 0),
        ("S03", "Organic ", 1),
        ("S04", "ORGANIC", 0),
        ("S05", "Organic", 0),
        ("S06", "organic", 1),
        ("S07", "Organic", 0),
        ("S08", "Organic", 0),
        ("S09", "Paid", 1),
        ("S10", "paid", 0),
        ("S11", " Paid ", 0),
        ("S12", "PAID", 0),
        ("S13", "paid", 0),
        ("S14", "Referral", 1),
        ("S15", "referral", 0),
        ("S16", "Referral", 0),
        ("S17", "Email", 1),
        ("S18", "Affiliate", 0),
        ("S19", "Unknown", 0),
        ("S20", None, 0),
    ],
    columns=["session_id", "source_channel_raw", "converted"],
)

assert len(sessions) == 20
assert sessions["session_id"].is_unique
assert sessions["converted"].isin([0, 1]).all()
assert int(sessions["converted"].sum()) == 6

# Khảo sát nhãn nguyên bản (không bỏ giá trị null).
print(sessions["source_channel_raw"].value_counts(dropna=False))
print("Số nhãn khác nhau, kể cả null:",
      sessions["source_channel_raw"].nunique(dropna=False))

known_mapping = {
    "organic": "Organic",
    "paid": "Paid",
    "referral": "Referral",
    "email": "Email",
    "affiliate": "Affiliate",
}
unknown_tokens = {"unknown", "not provided"}

def normalize_channel(value):
    if pd.isna(value):
        return "Missing"
    token = str(value).strip().casefold()
    if token == "":
        return "Missing"
    if token in unknown_tokens:
        return "Unknown"
    return known_mapping.get(token, "Unmapped")

sessions["channel"] = (
    sessions["source_channel_raw"].map(normalize_channel)
)
known_labels = set(known_mapping.values())

# Không được âm thầm gom một nhãn chưa ánh xạ vào kênh hợp lệ.
assert int(sessions["channel"].eq("Unmapped").sum()) == 0
counts = sessions["channel"].value_counts(dropna=False)
expected = {
    "Organic": 8, "Paid": 5, "Referral": 3,
    "Email": 1, "Affiliate": 1, "Unknown": 1, "Missing": 1,
}
assert counts.to_dict() == expected
assert int(counts.sum()) == len(sessions)

# Chỉ nhãn hợp lệ mới được xét quy tắc 'hiếm < 3 phiên'.
known_counts = sessions.loc[
    sessions["channel"].isin(known_labels), "channel"
].value_counts()
rare_labels = set(known_counts[known_counts < 3].index)
assert rare_labels == {"Email", "Affiliate"}

sessions["channel_grouped"] = sessions["channel"].where(
    ~sessions["channel"].isin(rare_labels), "Other (rare)"
)

summary = (
    sessions.groupby("channel_grouped", dropna=False)
    .agg(
        sessions=("session_id", "size"),
        purchases=("converted", "sum"),
    )
    .reset_index()
)
summary["conversion_rate_pct"] = (
    100 * summary["purchases"] / summary["sessions"]
)

expected_grouped = {
    "Organic": (8, 3),
    "Paid": (5, 1),
    "Referral": (3, 1),
    "Other (rare)": (2, 1),
    "Unknown": (1, 0),
    "Missing": (1, 0),
}
actual_grouped = {
    row.channel_grouped: (int(row.sessions), int(row.purchases))
    for row in summary.itertuples(index=False)
}
assert actual_grouped == expected_grouped
assert int(summary["sessions"].sum()) == 20
assert int(summary["purchases"].sum()) == 6

known_mask = sessions["channel"].isin(known_labels)
coverage = known_mask.mean()
known_conversion = sessions.loc[known_mask, "converted"].mean()
all_conversion = sessions["converted"].mean()
assert coverage == 0.9
assert abs(known_conversion - 6/18) < 1e-12
assert all_conversion == 0.3

print(summary.sort_values("sessions", ascending=False).to_string(index=False))
print(f"Biết kênh: {coverage:.1%}")             # 90.0%
print(f"Mua toàn tập: {all_conversion:.2%}")     # 30.00%
print(f"Mua nhóm biết kênh: {known_conversion:.2%}")  # 33.33%
```

**Giải thích những kiểm tra quan trọng:**

- `value_counts(dropna=False)` giúp nhìn thấy **giá trị null thật**. Nếu bỏ `dropna=False` ở cột nguyên bản, S20 có thể biến mất khỏi bảng tần suất và tổng tỷ trọng bị hiểu sai.
- `strip()` và `casefold()` xử lý biến thể khoảng trắng/chữ hoa, nhưng **không chữa mọi lỗi chính tả**. Một nhãn `Orgnaic` bất ngờ phải bị đánh dấu `Unmapped` để điều tra, không tự gán Organic.
- `rare_labels` chỉ tính trên các **kênh hợp lệ**. `Unknown` và `Missing` có một phiên nhưng không bị gộp vào `Other (rare)`.
- `groupby(..., dropna=False)` là cách phòng trường hợp còn giá trị null trong dữ liệu sau chuẩn hóa; ở ví dụ này đã thay null bằng nhãn `Missing`.
- `assert` đối soát đồng thời **tổng số phiên và số phiên mua**. Nếu nhóm thay đổi nhưng tổng hai đại lượng không đổi, phép gộp chỉ làm giảm chi tiết thay vì làm mất bản ghi.

## 7. Trực quan hóa và đọc bảng chéo đúng cách

### 7.1. Biểu đồ số lượng và tỷ lệ không thay thế nhau

Biểu đồ cột cho **số phiên** trả lời “kênh nào chiếm bao nhiêu quan sát?”. Biểu đồ cho **tỷ lệ mua** trả lời một câu khác: “trong các phiên của kênh ấy, bao nhiêu phần trăm đã mua?”. Cả hai nên hiển thị **số mẫu `n`** để người đọc không so một nhóm có 1 phiên với nhóm có 8 phiên như thể độ chắc chắn tương đương.

```python
# Tiếp nối dữ liệu 'summary' đã tạo ở mục 6.
import matplotlib.pyplot as plt

to_plot = summary.sort_values("sessions", ascending=False)
ax = to_plot.plot(
    kind="bar",
    x="channel_grouped",
    y="sessions",
    legend=False,
    title="Số phiên theo nhóm nguồn truy cập",
)
ax.set_xlabel("Nhóm kênh")
ax.set_ylabel("Số phiên")
plt.xticks(rotation=30, ha="right")
plt.tight_layout()
plt.show()
```

Nếu muốn thêm biểu đồ tỷ lệ mua, nên dựng **biểu đồ riêng**, gắn nhãn `3/8`, `1/5`, `1/3`, `1/2`, `0/1` và `0/1`; không dùng một trục đứng cho cả số phiên và tỷ lệ phần trăm. **Chênh lệch quan sát** chưa chứng minh kênh gây ra hành vi mua khác nhau; có thể tồn tại khác biệt về thiết bị, nội dung chiến dịch, phân khúc và thời điểm.

### 7.2. Bảng chéo danh mục với kết quả

Một bảng chéo giúp nhìn **cả số mua và không mua**, tránh chỉ xem những phiên có chuyển đổi:

```python
cross_tab = pd.crosstab(
    sessions["channel_grouped"],
    sessions["converted"],
    dropna=False,
)
cross_tab.columns = ["not_converted", "converted"]
cross_tab["total"] = cross_tab.sum(axis=1)
print(cross_tab)
```

Kỳ vọng từ dữ liệu mẫu:

| Nhóm | Không mua | Có mua | Tổng |
|:--|--:|--:|--:|
| Organic | 5 | 3 | 8 |
| Paid | 4 | 1 | 5 |
| Referral | 2 | 1 | 3 |
| Other (rare) | 1 | 1 | 2 |
| Unknown | 1 | 0 | 1 |
| Missing | 1 | 0 | 1 |
| **Tổng** | **14** | **6** | **20** |

Đây mới là **EDA mô tả**, chưa phải kiểm định giả thuyết về hiệu quả marketing. Một vài ô có tần suất chỉ 0–1 khiến các xấp xỉ thống kê thường dùng cho bảng chéo có thể không phù hợp. Nếu cần kiểm định, phải thiết kế câu hỏi, kiểm tra giả định và cân nhắc phương pháp phù hợp với kích thước mẫu.

## 8. Nhóm hiếm trong mô hình dự báo: tránh rò rỉ và mất ổn định

Trong báo cáo mô tả, có thể tính tần suất trên kỳ đang phân tích và công khai ngưỡng gộp. Nhưng khi biến `channel` là đặc trưng đầu vào mô hình dự báo, **quy tắc gộp phải được học trên tập huấn luyện** để tránh dùng thông tin từ validation/test.

Ví dụ nguyên tắc:

1. Chia dữ liệu theo thời gian hoặc thiết kế đánh giá phù hợp **trước khi ước lượng quy tắc**. Không nhìn vào tập test để chọn ngưỡng gộp hoặc danh sách nhóm thường gặp.
2. Trên **train**, thống kê tần suất của các **nhãn hợp lệ**, đặt ngưỡng có căn cứ và lưu các nhãn thường gặp/nhóm hiếm.
3. Dùng **cùng ánh xạ đã học** cho validation, test và dữ liệu mới. Không tính lại ngưỡng theo mỗi tập rồi vô tình thay đổi cách mã hóa.
4. Xử lý rõ **Unknown, Missing, Unmapped** và nhãn hợp lệ **Unseen** ở thời điểm dự đoán; không tự gán những trạng thái khác nghĩa thành một lớp nếu chưa thiết kế.
5. Khi mã hóa one-hot, bảo đảm tập cột và thứ tự cột cố định theo pipeline; thử nghiệm các giá trị mới chưa từng có ở train.

### Mẫu mã hóa train/apply rút gọn

```python
# 'train' và 'new_data' phải là DataFrame có cột 'channel' đã chuẩn hóa.
# Tập train được tạo theo thiết kế đánh giá, không lấy từ test.
known = {"Organic", "Paid", "Referral", "Email", "Affiliate"}
quality_labels = {"Unknown", "Missing", "Unmapped"}

def learn_categories(train, min_count=3):
    counts = train.loc[train["channel"].isin(known), "channel"].value_counts()
    major = set(counts[counts >= min_count].index)
    rare = set(counts.index) - major
    return major, rare

def apply_categories(series, major, rare):
    def transform(label):
        if label in quality_labels:
            return label
        if label in major:
            return label
        if label in rare:
            return "Other (rare)"
        if label in known:
            return "Unseen"  # Kênh hợp lệ nhưng không có trong train.
        return "Unmapped"
    return series.map(transform)

# major_train, rare_train = learn_categories(train, min_count=3)
# train["channel_feature"] = apply_categories(
#     train["channel"], major_train, rare_train
# )
# new_data["channel_feature"] = apply_categories(
#     new_data["channel"], major_train, rare_train
# )
```

**Giới hạn của đoạn minh họa:** một nhãn mới hợp lệ cần được đưa vào **danh mục nghiệp vụ** trước khi có thể phân biệt `Unseen` với `Unmapped`. Khi danh mục thay đổi, phải quản lý phiên bản ánh xạ. Một kênh có 0 hoặc 1 quan sát trên train không thể tự nhiên mang một ước lượng hiệu quả ổn định chỉ vì đã gộp.

Đối với biến thứ bậc, không nên tự gộp các mức cách xa nhau thành một nhãn không có thứ tự. Với biến có rất nhiều giá trị, như mã sản phẩm, cân nhắc phân nhóm theo taxonomy nghiệp vụ hoặc các phương pháp mã hóa phù hợp; **không dùng `session_id` làm nhãn phân khúc**.

## 9. Các lỗi thường gặp và cách kiểm tra

| Sai lầm | Điều có thể xảy ra | Cách khắc phục |
|:--|:--|:--|
| `value_counts()` mặc định rồi nghĩ dữ liệu đã đủ | `NULL` bị loại khỏi bảng đếm; tỷ trọng thiếu bị che. | Dùng `dropna=False` hoặc báo số thiếu riêng. |
| Đếm nhãn chưa chuẩn hóa | `Organic`, `organic` và `Organic ` bị tách thành ba nhóm. | Chuẩn hóa bằng danh mục đã phê duyệt; giữ giá trị gốc. |
| Gọi mọi giá trị lạ là `Other` | Không phân biệt kênh hiếm, nhãn chưa hiểu và lỗi tracking. | Giữ `Other (rare)`, `Unknown`, `Missing`, `Unmapped` riêng khi phù hợp. |
| Tính tỷ lệ chỉ trên nhóm có kênh | Mẫu số giảm từ 20 xuống 18; tỷ lệ đổi từ 30% thành 33,33%. | Hiển thị cả tỷ lệ toàn bộ và phạm vi các nhóm biết kênh. |
| Kết luận từ tỷ lệ 100% dựa trên một dòng | Hiểu nhầm nhiễu mẫu là hiệu quả thực. | Hiển thị tử số/mẫu số; theo dõi thêm kỳ hoặc có thiết kế kiểm định. |
| Chọn nhóm hiếm từ toàn bộ train + test | Thông tin phân bố tương lai lọt vào bước tiền xử lý. | Học ngưỡng và mapping trên train, đóng băng cho các tập còn lại. |
| Điền `Missing` bằng kênh phổ biến nhất | Thêm các quan sát không được đo vào kênh Organic, có thể lệch KPI. | Chỉ điền nếu có bằng chứng/giả định rõ; ưu tiên đối soát nguồn. |
| Xem số phiên có source là toàn bộ traffic | Bỏ qua phiên không gửi được sự kiện hoặc bị loại trước khi nạp. | So nguồn theo dõi với nguồn độc lập và thời điểm dữ liệu hoàn tất. |
| Gộp lại nhưng không kiểm tra KPI tổng | Có thể loại hoặc nhân dòng không chủ ý. | Đối soát `n` và tổng `converted` trước/sau nhóm. |

**Chất lượng dữ liệu khác hiệu quả kinh doanh:** tỷ lệ `Unknown + Missing` cao là vấn đề khả năng gán nguồn; nó không tự động có nghĩa đội marketing hoạt động kém. Cần điều tra SDK/UTM/referrer, thay đổi chính sách đồng ý và chất lượng pipeline trong phạm vi dữ liệu được phép sử dụng.

## 10. Bài tập tự kiểm tra

**Tình huống độc lập:** bảng phiên truy cập của một sản phẩm khác có **15 phiên đã quan sát**, mỗi phiên có một chỉ báo `converted` (0 hoặc 1). Sau chuẩn hóa nhãn, bạn nhận được:

| channel | Số phiên | Số phiên mua |
|:--|--:|--:|
| Social | 6 | 2 |
| Search | 4 | 2 |
| Email | 1 | 1 |
| Partner | 1 | 0 |
| Unknown (nhãn nguồn) | 2 | 0 |
| Missing (NULL gốc) | 1 | 0 |

Giả định Social, Search, Email và Partner là bốn nhãn **hợp lệ**. Chưa có nhãn `Unmapped`. Đặt ngưỡng **hiếm là ít hơn 2 phiên**, không áp dụng ngưỡng lên `Unknown` và `Missing`. Hãy trả lời trước khi xem đáp án:

1. Tổng số phiên, tổng số phiên mua và tỷ lệ mua của **toàn bộ tập quan sát** là bao nhiêu?
2. Tỷ lệ phiên có kênh hợp lệ là bao nhiêu? Nếu chỉ dùng các phiên đó, tỷ lệ mua thành bao nhiêu? Hai kết quả có cùng mẫu số không?
3. Nhãn nào vào `Other (rare)`? Sau gộp, số phiên và số phiên mua của nhóm ấy là bao nhiêu?
4. Vì sao không nên gộp `Unknown` và `Missing` vào `Other (rare)` dù mỗi nhãn ít quan sát? Có thể kết luận Email chắc chắn hiệu quả hơn Search không?
5. Khi dùng dữ liệu để huấn luyện mô hình, danh sách nhãn hiếm phải được xác định trên train hay trên toàn bộ train + test?

### Đáp án tự đối chiếu

1. Tổng `6+4+1+1+2+1 = 15` phiên; tổng mua `2+2+1 = 5`, nên tỷ lệ mua **5/15 = 33,33%**.
2. Phiên có nhãn hợp lệ: `6+4+1+1 = 12`, độ phủ **12/15 = 80%**. Trong nhóm biết kênh, tỷ lệ mua **5/12 = 41,67%**. **Không cùng mẫu số**: 33,33% áp dụng cho cả 15 phiên, còn 41,67% chỉ cho 12 phiên biết kênh.
3. `Email` và `Partner` có mỗi nhóm **1 phiên**, nên vào `Other (rare)` với **2 phiên, 1 phiên mua**, tỷ lệ **50%**. Social (6) và Search (4) giữ nguyên; Unknown (2) và Missing (1) giữ riêng. Tổng sau gộp vẫn **15 phiên, 5 phiên mua**.
4. `Unknown` mô tả nguồn chưa xác định, `Missing` mô tả thiếu trường dữ liệu; cả hai khác một kênh hợp lệ ít phiên. **Không** thể kết luận Email tốt hơn Search từ **1/1 so với 2/4**: cỡ mẫu Email quá nhỏ, còn nhiều yếu tố nhiễu và chưa có thiết kế kiểm định.
5. Học danh sách nhóm hiếm **chỉ từ train** theo quy tắc đã chốt, sau đó áp mapping cố định cho validation/test và dữ liệu mới. Không sử dụng phân bố của tập test để lựa chọn bước tiền xử lý.

## 11. Checklist hoàn thành một phân tích biến phân loại

- [ ] Đã chốt **grain**, tổng số bản ghi, thời gian và tổng thể mà bảng hiện tại thực sự bao phủ.
- [ ] Đã phân biệt biến **danh nghĩa, thứ bậc, nhị phân** với mã định danh.
- [ ] Đã liệt kê nhãn nguyên bản, kiểm tra `NULL`, khoảng trắng, viết hoa và **nhãn ngoài danh mục**.
- [ ] Đã có bảng **số đếm, tỷ trọng, tử số/mẫu số KPI** và tổng đối soát.
- [ ] Đã tách **kênh hợp lệ hiếm**, `Unknown`, `Missing`, `Unmapped` và `Not applicable` nếu có.
- [ ] Ngưỡng gộp nhóm có **mục đích và quy tắc rõ**, không che nhóm nghiệp vụ quan trọng.
- [ ] Tổng phiên và tổng kết quả **không đổi sau gộp**; đã ghi rõ các nhóm có số mẫu nhỏ.
- [ ] Nếu chuẩn bị cho mô hình, ngưỡng và từ điển ánh xạ đã được **fit trên train**, không rò rỉ từ tập đánh giá.
- [ ] Kết luận phân biệt **tương quan mô tả** với nguyên nhân hoặc hiệu quả chiến dịch.

**Ghi nhớ:** Trong khám phá dữ liệu, nhãn phân loại không chỉ là chữ nằm trong một ô. Cần biết **nhãn có hợp lệ không, xuất hiện bao nhiêu lần, được đo như thế nào và mất thông tin gì khi gộp nhóm**. Giữ tách biệt nhóm hiếm với giá trị chưa biết và dữ liệu thiếu, đối soát mọi mẫu số, rồi mới dùng các kết quả này để xây kế hoạch phân tích, kiểm định giả thuyết, phân khúc, phân tích thử nghiệm hoặc dự báo bằng Python/R trong DATA_ANALYTICS.
