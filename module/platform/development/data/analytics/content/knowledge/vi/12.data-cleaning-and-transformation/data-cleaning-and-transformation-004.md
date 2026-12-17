# Tạo biến chỉ báo cho dữ liệu thiếu khi có ý nghĩa phân tích

## Mục tiêu học tập

Trong chương **Làm sạch và biến đổi**, một giá trị trống không nhất thiết chỉ là lỗi cần xóa hoặc điền ngay. **Việc một trường bị thiếu đôi khi mang thông tin có ý nghĩa**: khách hàng chủ động bỏ qua câu hỏi tùy chọn, chưa có phản hồi trong thời gian quan sát, hệ thống không theo dõi được sự kiện, hoặc bản ghi chưa được đồng bộ. Nếu xóa những dòng này hoặc điền một giá trị mặc định mà không giữ thông tin thiếu, ta có thể làm sai mẫu phân tích.

Sau bài học, bạn có thể:

1. Xác định **thực thể/grain**, định nghĩa “thiếu” và phân biệt `0`, chuỗi rỗng, `NULL`/`NaN`/`NA`, “không áp dụng” và “chưa quan sát được”.
2. Giải thích khi nào **biến chỉ báo dữ liệu thiếu (missingness indicator)** có ý nghĩa và khi nào tạo biến đó chỉ tăng độ phức tạp.
3. Tạo biến `is_missing` từ một hoặc nhiều cột bằng **pandas** và **R**, đồng thời giữ được giá trị gốc và nguyên nhân thiếu (nếu được ghi nhận).
4. Phân tích mức độ thiếu theo nhóm, phát hiện khác biệt giữa các kênh/phiên bản/hệ thống, nhưng **không suy luận quan hệ nhân quả** từ mối liên hệ mô tả.
5. Kết hợp **imputation** (điền giá trị) với chỉ báo thiếu một cách có kiểm soát, tránh làm mất ý nghĩa dữ liệu.
6. Ngăn **rò rỉ thông tin (data leakage)** khi biến thiếu được tính sau thời điểm cần dự đoán hoặc khi học tham số điền thiếu trên cả tập kiểm tra.

Đây là kiến thức nền của **DATA_ANALYTICS**: chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu; dùng Python hoặc R để khám phá, kiểm định giả thuyết, phân khúc và dự báo nhằm đề xuất khuyến nghị có căn cứ. **Biến chỉ báo thiếu không phải “mẹo tăng điểm mô hình”**, mà là một quyết định mô hình hóa cần định nghĩa, kiểm chứng và giải thích.

## 1. Vì sao dữ liệu thiếu có thể là một tín hiệu?

Giả sử một nền tảng cho thuê có biểu mẫu gửi yêu cầu thuê. Người dùng có thể khai báo **ngân sách hàng tháng**, nhưng trường này không bắt buộc. Sau khi gửi yêu cầu, hệ thống theo dõi **số phút đến phản hồi đầu tiên trong 24 giờ**.

Hai giá trị bị thiếu có thể có ý nghĩa hoàn toàn khác:

- **Ngân sách thiếu:** Người dùng không nhập ngân sách. Đây có thể là tín hiệu về hành vi hoàn thành biểu mẫu; cũng có thể do giao diện, thiết bị, lỗi tracking hoặc chính sách sản phẩm. **Chưa thể kết luận người dùng thiếu nhu cầu hay khả năng chi trả.**
- **Thời gian phản hồi thiếu:** Có thể **không có phản hồi trong 24 giờ**, hoặc có phản hồi nhưng **mất dữ liệu telemetry**. Hai trường hợp cần phân biệt; không được tự điền thời gian phản hồi bằng `0` phút.

Một biến chỉ báo điển hình:

\[
M_i =
\begin{cases}
1 & \text{nếu giá trị của bản ghi }i\text{ bị thiếu},\\
0 & \text{nếu giá trị được quan sát hợp lệ}.
\end{cases}
\]

Ví dụ, `budget_missing = 1` nghĩa là **không có giá trị ngân sách hợp lệ tại thời điểm ghi nhận**. Nó **không có nghĩa** ngân sách bằng 0 VND, không nói nguyên nhân thiếu và không chứng minh khách không đủ khả năng thuê.

Một chỉ báo đơn giản như vậy giúp giữ lại thông tin mà phép điền giá trị có thể làm mất. Tuy nhiên, **có nên dùng nó để giải thích hoặc dự báo hay không** là một câu hỏi khác: cần xét chất lượng nguồn, thời điểm có sẵn, thiên lệch và sự ổn định của mối liên hệ.

### 1.1. Các trạng thái dữ liệu không được đồng nhất

| Trạng thái | Ví dụ | Có nên gán bằng 0? | Cách biểu diễn phù hợp |
|---|---|---|---|
| **Giá trị 0 hợp lệ** | Số đơn phát sinh trong ngày đã đủ dữ liệu là `0` | **Có, giữ nguyên 0** | `0`; chỉ báo thiếu bằng `0` |
| **Không cung cấp** | Người dùng không nhập ngân sách tùy chọn | **Không** | Giá trị `NA` + `budget_missing = 1` |
| **Không áp dụng (structural N/A)** | Thời gian giao hàng đối với đơn chỉ cung cấp dịch vụ số | **Không** | Cờ `not_applicable` hoặc loại khỏi mẫu số đo thời gian |
| **Chưa xảy ra trong cửa sổ quan sát** | Chưa có phản hồi sau 24 giờ | Tùy định nghĩa; **không phải 0 phút** | `no_reply_24h`; thời gian phản hồi không quan sát được |
| **Mất dữ liệu kỹ thuật** | Sự kiện phản hồi không được ghi do lỗi SDK | **Không** | `telemetry_gap` + giám sát chất lượng dữ liệu |
| **Đến muộn/chưa đồng bộ** | Event ngày hôm trước mới tới warehouse ngày sau | **Không** | Trạng thái chưa trưởng thành, mốc chốt/snapshot |
| **Chuỗi rỗng/chuỗi đặc biệt** | `""`, `"N/A"`, `"unknown"` | **Không tự suy đoán** | Chuẩn hóa dựa trên hợp đồng dữ liệu và cột nguyên nhân |

**Bước đầu tiên là định nghĩa lại ngữ nghĩa nguồn**, không phải viết ngay `fillna(0)`. Một giá trị `0` thực sự có thể là thông tin quan trọng và cần được phân biệt với thiếu.

## 2. Bộ dữ liệu giả định xuyên suốt

Xét **10 yêu cầu thuê** có `lead_id` duy nhất. Mỗi dòng đại diện cho **một yêu cầu**, không phải một người dùng (một người có thể gửi nhiều yêu cầu). Tất cả số liệu là **giả định để học tập**, không đại diện cho sản phẩm hay doanh nghiệp thực tế.

Định nghĩa:

- `channel`: kênh mà yêu cầu đến từ, gồm `organic`, `ads` và `referral`.
- `budget_monthly_vnd`: ngân sách thuê hàng tháng người dùng **tự khai báo tại lúc gửi yêu cầu**; không bắt buộc.
- `reply_minutes_24h`: số phút đến phản hồi đầu tiên **trong vòng 24 giờ** sau khi gửi yêu cầu.
- `reply_state`: nguyên nhân hoặc tình trạng của việc ghi nhận phản hồi: `recorded`, `no_reply` hoặc `telemetry_gap`.
- `booked_7d`: có ít nhất một đặt thuê hợp lệ **trong 7 ngày sau lúc gửi yêu cầu** (`1`) hay không (`0`). Tất cả yêu cầu trong bảng đã được quan sát đủ cửa sổ 7 ngày và độ trễ nhận dữ liệu theo giả định.

| lead_id | channel | budget_monthly_vnd | reply_minutes_24h | reply_state | booked_7d |
|---|---|---:|---:|---|---:|
| L01 | organic | 4.000.000 | 20 | recorded | 1 |
| L02 | ads | **thiếu** | 45 | recorded | 0 |
| L03 | organic | 2.500.000 | **thiếu** | no_reply | 0 |
| L04 | referral | **thiếu** | 10 | recorded | 1 |
| L05 | ads | 3.000.000 | **thiếu** | no_reply | 0 |
| L06 | organic | 5.000.000 | 25 | recorded | 1 |
| L07 | referral | 3.500.000 | **thiếu** | telemetry_gap | 1 |
| L08 | ads | **thiếu** | 60 | recorded | 0 |
| L09 | organic | 4.500.000 | 35 | recorded | 1 |
| L10 | ads | **thiếu** | **thiếu** | no_reply | 0 |

### 2.1. Đối soát số liệu trước khi biến đổi

| Đại lượng | Kết quả đúng | Cách kiểm tra |
|---|---:|---|
| Tổng yêu cầu | **10** | L01–L10 |
| Yêu cầu có đặt thuê trong 7 ngày | **5** | L01, L04, L06, L07, L09 |
| Yêu cầu thiếu ngân sách | **4** | L02, L04, L08, L10 |
| Yêu cầu có ngân sách | **6** | L01, L03, L05, L06, L07, L09 |
| Yêu cầu thiếu thời gian phản hồi | **4** | L03, L05, L07, L10 |
| Không có phản hồi trong 24 giờ | **3** | L03, L05, L10 |
| Thiếu do telemetry | **1** | L07 |
| Ngân sách trung vị trên **6 giá trị quan sát** | **3.750.000 VND** | Trung vị của 2,5; 3; 3,5; 4; 4,5; 5 triệu |

Trong ví dụ, tất cả dòng `no_reply` và `telemetry_gap` đều có `reply_minutes_24h` bị thiếu, còn các dòng `recorded` đều có thời gian phản hồi. Đây là **bất biến của bộ dữ liệu học tập**; dữ liệu thực có thể vi phạm và cần audit.

### 2.2. Hai chỉ báo dễ tạo, nhưng chưa đủ ngữ nghĩa

| lead_id | budget_missing | reply_missing | Giải thích |
|---|---:|---:|---|
| L01 | 0 | 0 | Cả hai trường có giá trị. |
| L02 | 1 | 0 | Không khai ngân sách; có thời gian phản hồi. |
| L03 | 0 | 1 | Có ngân sách; không có phản hồi trong 24 giờ. |
| L04 | 1 | 0 | Không khai ngân sách; có thời gian phản hồi. |
| L05 | 0 | 1 | Có ngân sách; không có phản hồi trong 24 giờ. |
| L06 | 0 | 0 | Cả hai trường có giá trị. |
| L07 | 0 | 1 | Có ngân sách; **thiếu tracking phản hồi**, không thể coi là không phản hồi. |
| L08 | 1 | 0 | Không khai ngân sách; có thời gian phản hồi. |
| L09 | 0 | 0 | Cả hai trường có giá trị. |
| L10 | 1 | 1 | Không khai ngân sách; không có phản hồi trong 24 giờ. |

`reply_missing = 1` **không đủ** để suy ra “đơn chưa được trả lời” vì L07 thiếu do `telemetry_gap`. Để phân tích vận hành, cần giữ thêm **chỉ báo nguyên nhân thiếu**:

- `reply_no_response_24h = 1` nếu đã xác minh **không có phản hồi trong 24 giờ**.
- `reply_telemetry_gap = 1` nếu **không đáng tin về tình trạng ghi nhận**.

Hai biến này không mang cùng ý nghĩa. Với L07, `reply_telemetry_gap = 1`, còn `reply_no_response_24h = 0` (không được khẳng định “không phản hồi”).

## 3. Khi nào tạo biến chỉ báo dữ liệu thiếu?

Biến chỉ báo đặc biệt có ích khi **việc thiếu có thể mang ý nghĩa vận hành, hành vi hoặc quá trình thu thập** và tác động tới câu hỏi đang phân tích. Có thể cân nhắc:

1. **Câu hỏi mô tả chất lượng dữ liệu:** Có bao nhiêu yêu cầu thiếu ngân sách? Thiếu tập trung ở kênh hay phiên bản nào? Đây là trường hợp nên tạo chỉ báo vì mục tiêu **chính là đo tình trạng thiếu**.
2. **Phân khúc hành vi:** Người dùng có/không cung cấp ngân sách có hành vi khác nhau không? Chỉ báo giúp mô tả và kiểm định liên hệ, nhưng **không chứng minh việc không khai ngân sách gây ra thay đổi chuyển đổi**.
3. **Dự báo:** Tại thời điểm dự báo, việc thiếu có thể mang thông tin về kết quả tương lai mà mô hình cần giữ lại. Phải kiểm chứng trên dữ liệu ngoài mẫu/thời gian sau.
4. **Giữ thông tin khi điền giá trị:** Nếu tất cả `NA` được điền bằng trung vị, người học hoặc mô hình có thể không phân biệt giá trị **thật sự được khai báo** với giá trị **do quy tắc biến đổi tạo ra**.
5. **Giám sát pipeline:** Tỷ lệ thiếu tăng đột ngột có thể cho thấy lỗi thu thập hoặc migration; cờ `telemetry_gap` rất hữu ích cho cảnh báo, nhưng chưa chắc nên đưa vào mô hình kinh doanh.

Ngược lại, **không nhất thiết tạo một cột `is_missing` cho mọi trường**:

- Nếu giá trị không bao giờ thiếu trên tập dữ liệu và có ràng buộc đáng tin, cờ luôn bằng 0 sẽ không thêm thông tin.
- Nếu một trường không còn liên quan đến câu hỏi, có thể loại khỏi tập đặc trưng sau khi kiểm tra tác động thay vì sinh thêm một cột.
- Nếu dữ liệu thiếu vì **không áp dụng** (structural N/A), nên mô hình hóa trạng thái áp dụng và xác định mẫu số đúng, không mặc nhiên xem nó như thiếu ngẫu nhiên.
- Nếu cờ tiết lộ một thông tin chỉ có **sau khi kết quả xảy ra**, dùng nó để dự báo trước kết quả có thể gây **data leakage**.
- Nếu việc thiếu là hệ quả của nhóm người dùng không được thu thập công bằng, mô hình dùng cờ này có thể tái tạo sai lệch. Cần đánh giá tác động, không chỉ tối ưu độ chính xác.

### 3.1. “Thiếu” có thể phản ánh cơ chế khác nhau

Trong thống kê, người ta thường phân biệt ba cơ chế:

| Khái niệm | Diễn giải ngắn | Ví dụ **giả thuyết**, không phải kết luận từ 10 dòng |
|---|---|---|
| **MCAR** (Missing Completely At Random) | Xác suất thiếu không phụ thuộc vào giá trị dữ liệu được xét, kể cả các biến quan sát và không quan sát liên quan. | Một lượng bản ghi bị mất do lỗi ngẫu nhiên hoàn toàn không liên quan đến thiết bị, kênh hay hành vi. |
| **MAR** (Missing At Random) | Sau khi điều kiện hóa trên các thông tin quan sát được, việc thiếu không còn phụ thuộc vào **chính giá trị chưa quan sát**. | Người dùng `ads` ít khai ngân sách hơn; nếu đã biết đầy đủ kênh và các yếu tố giải thích, thiếu ngân sách không phụ thuộc thêm vào ngân sách thật của họ. |
| **MNAR** (Missing Not At Random) | Xác suất thiếu vẫn phụ thuộc vào chính giá trị không quan sát được, ngay cả khi đã xét các biến quan sát. | Người có ngân sách rất thấp có xu hướng chủ động bỏ qua trường ngân sách vì chính mức ngân sách đó. |

Đây là những **giả định về cơ chế sinh dữ liệu**, không phải nhãn có thể đọc trực tiếp từ `isna()`. Quan sát thấy kênh `ads` có tỷ lệ thiếu cao **không chứng minh MAR**; cũng không thể xác nhận hoặc loại trừ MNAR chỉ từ các giá trị đã quan sát. Có thể dùng kiểm tra độ nhạy, dữ liệu đối soát hoặc thiết kế thu thập bổ sung.

**Biến chỉ báo thiếu không tự khắc phục được sai lệch do MCAR/MAR/MNAR.** Nó chỉ giữ lại một phần thông tin và hỗ trợ kiểm tra giả định.

## 4. Tạo chỉ báo bằng pandas: từ dữ liệu thô đến kiểm chứng

Mã Python dưới đây dùng bộ dữ liệu giả định ở mục 2, không cần tải dữ liệu bên ngoài. Ví dụ dùng `pandas` và giữ mỗi yêu cầu ở **một dòng/`lead_id`**.

### 4.1. Khởi tạo và xác minh dữ liệu

```python
import pandas as pd

leads = pd.DataFrame({
    "lead_id": [
        "L01", "L02", "L03", "L04", "L05",
        "L06", "L07", "L08", "L09", "L10"
    ],
    "channel": [
        "organic", "ads", "organic", "referral", "ads",
        "organic", "referral", "ads", "organic", "ads"
    ],
    "budget_monthly_vnd": [
        4_000_000, None, 2_500_000, None, 3_000_000,
        5_000_000, 3_500_000, None, 4_500_000, None
    ],
    "reply_minutes_24h": [
        20, 45, None, 10, None,
        25, None, 60, 35, None
    ],
    "reply_state": [
        "recorded", "recorded", "no_reply", "recorded",
        "no_reply", "recorded", "telemetry_gap",
        "recorded", "recorded", "no_reply"
    ],
    "booked_7d": [1, 0, 0, 1, 0, 1, 1, 0, 1, 0],
})

leads["budget_monthly_vnd"] = pd.to_numeric(
    leads["budget_monthly_vnd"], errors="raise"
)
leads["reply_minutes_24h"] = pd.to_numeric(
    leads["reply_minutes_24h"], errors="raise"
)

assert len(leads) == 10
assert leads["lead_id"].is_unique
assert leads["booked_7d"].isin([0, 1]).all()
assert int(leads["booked_7d"].sum()) == 5
assert int(leads["budget_monthly_vnd"].isna().sum()) == 4
assert int(leads["reply_minutes_24h"].isna().sum()) == 4
```

`pd.to_numeric(..., errors="raise")` dùng để buộc cột số hợp lệ hoặc báo lỗi. Trong nguồn CSV thật, có thể gặp `"4.000.000 đ"`, khoảng trắng hoặc chuỗi `"unknown"`: cần **chuẩn hóa có quy tắc** trước khi chuyển kiểu, không dùng `errors="coerce"` rồi âm thầm biến mọi lỗi parse thành `NaN` mà không ghi lại số dòng bị ảnh hưởng.

### 4.2. Tạo chỉ báo trước khi điền dữ liệu

```python
# Mỗi flag có giá trị 0 hoặc 1 cho mỗi lead.
leads["budget_missing"] = (
    leads["budget_monthly_vnd"].isna().astype("int8")
)
leads["reply_missing"] = (
    leads["reply_minutes_24h"].isna().astype("int8")
)

# Tách nguyên nhân khác nhau của reply_missing.
leads["reply_no_response_24h"] = (
    leads["reply_state"].eq("no_reply").astype("int8")
)
leads["reply_telemetry_gap"] = (
    leads["reply_state"].eq("telemetry_gap").astype("int8")
)

assert int(leads["budget_missing"].sum()) == 4
assert int(leads["reply_missing"].sum()) == 4
assert int(leads["reply_no_response_24h"].sum()) == 3
assert int(leads["reply_telemetry_gap"].sum()) == 1

# Đối soát ngữ nghĩa trong đúng bộ dữ liệu giả định:
assert (
    leads["reply_minutes_24h"].isna()
    == leads["reply_state"].ne("recorded")
).all()
assert (
    leads["reply_no_response_24h"]
    + leads["reply_telemetry_gap"]
    == leads["reply_missing"]
).all()
```

**Tại sao tạo cờ trước khi điền giá trị?** Sau khi thay mọi `NaN` bằng trung vị, phép `isna()` mới có thể cho 0 hết; nếu không lưu chỉ báo trước, ta **mất thông tin những dòng ban đầu bị thiếu**.

**Tại sao phải giữ nguyên cột gốc?** Khi phân tích chất lượng dữ liệu, muốn phân biệt giá trị thật với giá trị suy diễn, cần biết `budget_monthly_vnd` đã có gì từ nguồn. Nên tạo cột dẫn xuất như `budget_imputed_vnd`, không ghi đè nguồn một cách không thể truy vết.

### 4.3. Xem các dòng thiếu thay vì chỉ đếm

```python
print(leads.loc[
    leads["budget_missing"].eq(1),
    ["lead_id", "channel", "booked_7d"]
])

print(leads.loc[
    leads["reply_missing"].eq(1),
    ["lead_id", "reply_state", "booked_7d"]
])
```

Danh sách ID thiếu ngân sách đúng là **L02, L04, L08, L10**. Danh sách thiếu thời gian phản hồi là **L03, L05, L07, L10**. L07 phải được đánh dấu **`telemetry_gap`**, không được phân loại là `no_reply`.

### 4.4. Xử lý chuỗi rỗng và giá trị sentinel

Trong một tập nguồn khác, dữ liệu thiếu có thể được mã hóa thành `""`, `"N/A"`, `"unknown"` hoặc `-1`. Không có một cách chuyển đổi áp dụng cho mọi cột:

```python
raw_budget = pd.Series([
    "4000000", "", "N/A", "0", "-1"
], dtype="string")

# Chỉ là ví dụ với hợp đồng nguồn xác nhận:
# "" và "N/A" nghĩa là không cung cấp;
# "-1" là sentinel thiếu; "0" là giá trị số cần
# kiểm tra tính hợp lệ theo chính sách nghiệp vụ.
clean_budget = raw_budget.replace({
    "": pd.NA,
    "N/A": pd.NA,
    "-1": pd.NA,
})

budget_num = pd.to_numeric(clean_budget, errors="raise")
missing_flag = budget_num.isna().astype("int8")

assert missing_flag.tolist() == [0, 1, 1, 0, 1]
```

Trong ví dụ `0` được giữ làm **giá trị số có mặt**, không phải thiếu. Nếu nghiệp vụ quy định ngân sách tối thiểu phải lớn hơn 0, `0` sẽ cần một **cờ không hợp lệ** (`invalid_value`) hoặc quy tắc riêng; điều đó khác với tự tuyên bố `0` là dữ liệu không được cung cấp.

## 5. Kiểm tra missingness theo nhóm và mối liên hệ với kết quả

### 5.1. Tỷ lệ thiếu theo kênh

```python
missing_by_channel = (
    leads.groupby("channel", dropna=False)
    .agg(
        n_leads=("lead_id", "size"),
        n_budget_missing=("budget_missing", "sum"),
        n_reply_missing=("reply_missing", "sum"),
    )
    .assign(
        pct_budget_missing=lambda x:
            100 * x["n_budget_missing"] / x["n_leads"],
        pct_reply_missing=lambda x:
            100 * x["n_reply_missing"] / x["n_leads"],
    )
    .reset_index()
)
print(missing_by_channel)
```

Đối soát dự kiến:

| channel | Số yêu cầu | Thiếu ngân sách | Tỷ lệ thiếu ngân sách | Thiếu thời gian phản hồi |
|---|---:|---:|---:|---:|
| ads | 4 | 3 | **75%** | 2 |
| organic | 4 | 0 | **0%** | 1 |
| referral | 2 | 1 | **50%** | 1 |
| **Tổng** | **10** | **4** | **40%** | **4** |

Với dữ liệu thật, tỷ lệ thiếu ngân sách cao ở `ads` có thể dẫn tới **giả thuyết cần kiểm tra**: khác giao diện biểu mẫu, chiến dịch, nền tảng thiết bị, kỳ phát hành hoặc cách thu thập. Đây **chưa phải bằng chứng** rằng kênh `ads` làm người dùng không khai ngân sách. Cỡ mẫu minh họa 10 dòng cũng quá nhỏ cho kết luận đại diện.

### 5.2. Nhóm có và không thiếu ngân sách có tỷ lệ đặt thuê khác nhau?

```python
by_missing = (
    leads.groupby("budget_missing")
    .agg(
        n_leads=("lead_id", "size"),
        n_booked=("booked_7d", "sum"),
        booking_rate=("booked_7d", "mean"),
    )
    .reset_index()
)
print(by_missing)
```

| budget_missing | Số yêu cầu | Số có đặt thuê | Tỷ lệ đặt thuê 7 ngày |
|---|---:|---:|---:|
| **0 (có ngân sách)** | 6 | 4 | **66,7%** |
| **1 (thiếu ngân sách)** | 4 | 1 | **25,0%** |

Chênh lệch quan sát được khoảng **41,7 điểm phần trăm**, nhưng **không phải tác động nhân quả** của việc khai ngân sách:

- Tỷ lệ thiếu khác nhau rõ theo `channel`; bản thân kênh có thể gắn với hành vi, giao diện và nguồn người dùng.
- Không biết mức ngân sách thật của người không khai; đây có thể là thông tin không quan sát ảnh hưởng cả việc thiếu lẫn đặt thuê.
- Cỡ mẫu chỉ có **10 yêu cầu**, ước lượng thiếu ổn định và nhạy với một bản ghi đơn lẻ.
- Trường ngân sách có thể được nhập/sửa sau thời điểm gửi yêu cầu trên một hệ thống khác. Nếu không chốt đúng mốc thời gian, chỉ báo thiếu có thể dùng thông tin tương lai.

Kết luận có căn cứ là: **Trong 10 dòng giả định này, nhóm thiếu ngân sách có tỷ lệ đặt thuê quan sát thấp hơn; cần kiểm tra chất lượng nguồn, kênh và thời điểm trước khi sử dụng kết quả cho chính sách hoặc mô hình.**

### 5.3. Trường thời gian phản hồi: kết quả bị đánh lừa nếu gộp hai nguyên nhân

```python
reply_summary = (
    leads.groupby("reply_state")
    .agg(
        n_leads=("lead_id", "size"),
        n_booked=("booked_7d", "sum"),
    )
    .reset_index()
)
print(reply_summary)
```

| reply_state | Số yêu cầu | Số đặt thuê | Diễn giải |
|---|---:|---:|---|
| recorded | 6 | 4 | Có phản hồi được đo trong 24 giờ. |
| no_reply | 3 | 0 | Được xác nhận không có phản hồi trong 24 giờ. |
| telemetry_gap | 1 | 1 | Không biết phản hồi do thiếu tracking. |

Nếu gộp `no_reply` và `telemetry_gap` thành một nhóm “không được phản hồi”, người phân tích sẽ **gắn nhãn sai L07**. Đây là ví dụ vì sao cần giữ **reason code** hoặc nhiều chỉ báo ngữ nghĩa, thay vì chỉ có một cờ `reply_missing`.

## 6. Điền giá trị và giữ biến chỉ báo: hai việc khác nhau

Một số thuật toán hoặc báo cáo cần cột số **không còn giá trị thiếu**. Khi đó có thể dùng imputation, ví dụ điền bằng trung vị. Nhưng quyết định này phải xét ý nghĩa cột và mục tiêu phân tích.

### 6.1. Ví dụ điền trung vị ngân sách (chỉ để minh họa)

Với **6 ngân sách được khai**, trung vị toàn bộ dữ liệu học tập là:

\[
\operatorname{median}(2{,}5;3{,}0;3{,}5;4{,}0;4{,}5;5{,}0)
=3{,}75\text{ triệu VND}.
\]

```python
leads["budget_imputed_vnd"] = (
    leads["budget_monthly_vnd"].fillna(
        leads["budget_monthly_vnd"].median()
    )
)

assert leads["budget_imputed_vnd"].notna().all()
assert (
    leads.loc[
        leads["budget_missing"].eq(1),
        "budget_imputed_vnd"
    ].eq(3_750_000).all()
)

print(leads.loc[
    leads["budget_missing"].eq(1),
    ["lead_id", "budget_monthly_vnd",
     "budget_imputed_vnd", "budget_missing"]
])
```

| lead_id | Ngân sách gốc | Ngân sách sau điền | budget_missing |
|---|---|---:|---:|
| L02 | thiếu | 3.750.000 | 1 |
| L04 | thiếu | 3.750.000 | 1 |
| L08 | thiếu | 3.750.000 | 1 |
| L10 | thiếu | 3.750.000 | 1 |

Giá trị `3.750.000` **không phải ngân sách thực được người dùng xác nhận**. Nó chỉ là một giá trị điền theo quy tắc để phục vụ một phương pháp phân tích cụ thể. Không dùng nó để tính **trung bình ngân sách thực tự khai** rồi diễn giải như đã quan sát đủ cả 10 người.

### 6.2. Vì sao điền thiếu + chỉ báo có thể hữu ích?

Giả sử hai bản ghi sau biến đổi có cùng `budget_imputed_vnd = 3.750.000`:

- Bản ghi A: Người dùng **thực sự khai** 3.750.000 VND.
- Bản ghi B: Người dùng **không khai**, được điền 3.750.000 VND.

Nếu chỉ giữ cột đã điền, thuật toán thấy hai giá trị giống nhau. Nếu giữ thêm `budget_missing`, hệ thống vẫn phân biệt **quan sát thật** và **giá trị suy diễn**.

Điều này **có thể** giúp một mô hình dự báo nếu quá trình thiếu liên quan đến hành vi và mối liên hệ ổn định trong tương lai. Tuy nhiên, thêm cờ không bảo đảm cải thiện mô hình, không sửa được một phép điền sai giả định và có thể dẫn tới overfitting hoặc học theo lỗi tracking.

### 6.3. Không điền thời gian phản hồi theo cùng một cách một cách máy móc

Các giá trị `reply_minutes_24h` quan sát được là `10, 20, 25, 35, 45, 60` phút. Trung vị là **30 phút**, nhưng:

- **L03, L05, L10 – no_reply:** Không có phản hồi trong 24 giờ. Điền `30` phút sẽ biến “không phản hồi” thành “phản hồi sau 30 phút”, sai nghiệp vụ.
- **L07 – telemetry_gap:** Có lỗi ghi nhận. Điền `30` phút là một giả định thiếu căn cứ về thời gian thực tế; phải xem cần bổ sung log hay chấp nhận ẩn số.

Nếu KPI là **thời gian phản hồi trung bình của các yêu cầu có phản hồi được ghi nhận**, hãy chỉ tính các giá trị hợp lệ ở đúng tập mẫu và báo **độ bao phủ**. Nếu KPI là **tỷ lệ có phản hồi trong 24 giờ**, cần dùng trạng thái đã được xác minh; L07 **chưa xác định**, không được tự tính vào mẫu số như không phản hồi mà không nêu quy ước.

Trong các mô hình thời gian đến sự kiện, “không phản hồi đến hết 24 giờ” có thể là **right censoring** (chưa quan sát thấy sự kiện tới mốc chốt), cần phương pháp phù hợp thay vì biến thành một số phút tưởng tượng.

## 7. Tránh rò rỉ dữ liệu khi tạo chỉ báo cho mô hình dự báo

**Thời điểm sẵn có của dữ liệu** quyết định một biến có được sử dụng trong mô hình hay không.

Giả sử có hai bài toán:

| Bài toán | Khi nào đưa ra dự báo? | Biến có thể dùng | Biến không được dùng theo cách vô điều kiện |
|---|---|---|---|
| **A. Dự báo ngay khi người dùng gửi yêu cầu** | `t0` | Ngân sách tại lúc gửi, `budget_missing` tại `t0`, kênh ghi nhận khi gửi | `reply_state` và `reply_minutes_24h` hình thành **trong 24 giờ sau `t0`** |
| **B. Dự báo cho những yêu cầu chưa đặt thuê sau 24 giờ** | `t0 + 24h` | Dữ liệu được xác nhận **đã có trước cutoff**, gồm trạng thái phản hồi trong 24 giờ nếu tracking đáng tin | Những thông tin cập nhật **sau cutoff** hoặc kết quả đặt thuê được đo cùng/sau thời điểm dự báo |

Với bài toán B, nhãn mục tiêu nên được định nghĩa rõ, ví dụ **“có đặt thuê mới từ sau mốc 24 giờ đến hết ngày 7”**, và chỉ áp dụng cho yêu cầu **chưa đặt thuê ở mốc 24 giờ**. Bộ dữ liệu ví dụ `booked_7d` chỉ cho biết có đặt trong cả 7 ngày, **không có mốc thời điểm đặt thuê**, nên **chưa đủ để huấn luyện/đánh giá đúng bài toán B**.

**Rủi ro dễ bỏ qua:** Nếu tạo `reply_missing` trên bảng đã được cập nhật sau 7 ngày, nó có thể phản ánh tiến trình xử lý hoặc thay đổi trạng thái xảy ra sau cutoff. Mô hình dùng cờ đó để “dự đoán” kết quả ở `t0` sẽ có điểm đánh giá ảo.

### 7.1. Quy tắc tính đặc trưng tại một thời điểm chốt

Một feature được sử dụng cho dự báo tại `t` cần thỏa:

1. **Định nghĩa có thể quan sát tại `t`**, không cần dùng sự kiện xảy ra sau `t`.
2. **Giá trị đã khả dụng cho hệ thống dự báo tại `t`**, bao gồm cả độ trễ nhập dữ liệu nếu có.
3. **Phương pháp điền thiếu và chuẩn hóa được fit trên dữ liệu huấn luyện**, không xem trước test hoặc các kỳ tương lai.
4. Cột chỉ báo thiếu và các giá trị dẫn xuất không phụ thuộc vào nhãn kết quả của chính hàng đó.

Đối với dữ liệu thời gian, nên đánh giá theo **chia tập theo thời gian** khi phù hợp và duy trì cách tạo đặc trưng thống nhất giữa huấn luyện và triển khai.

### 7.2. Ví dụ `SimpleImputer(add_indicator=True)` chỉ học trên train

Ví dụ nhỏ sau **chỉ minh họa quy trình chống leakage**, không phải một đánh giá mô hình có ý nghĩa thống kê. Ta giả định các ID **L01–L08** thuộc tập train và **L09–L10** thuộc tập test, chỉ chọn biến ngân sách có tại lúc gửi yêu cầu.

```python
from sklearn.impute import SimpleImputer

train = leads.loc[
    leads["lead_id"].isin(
        ["L01", "L02", "L03", "L04",
         "L05", "L06", "L07", "L08"]
    )
].copy()

test = leads.loc[
    leads["lead_id"].isin(["L09", "L10"])
].copy()

feature_cols = ["budget_monthly_vnd"]

imputer = SimpleImputer(
    strategy="median",
    add_indicator=True
)

# Chỉ FIT trên train.
X_train = imputer.fit_transform(train[feature_cols])

# Test chỉ dùng phép biến đổi đã học.
X_test = imputer.transform(test[feature_cols])

print("Train median:", imputer.statistics_[0])
print("Test after transform:", X_test)

assert imputer.statistics_[0] == 3_500_000
assert X_train.shape == (8, 2)
assert X_test.shape == (2, 2)
assert X_test[0, 0] == 4_500_000  # L09 có giá trị thật.
assert X_test[0, 1] == 0
assert X_test[1, 0] == 3_500_000  # L10 bị thiếu -> train median.
assert X_test[1, 1] == 1
```

Tập train có 5 ngân sách quan sát: `2,5; 3; 3,5; 4; 5` triệu VND, trung vị bằng **3.500.000 VND**. Nếu fit trên cả 10 dòng, trung vị thành **3.750.000 VND** như mục 6 — đó sẽ là **nhìn dữ liệu test trước khi chuẩn bị đặc trưng cho mô hình**, không đúng quy trình đánh giá.

Trong `SimpleImputer`, `add_indicator=True` thêm cột chỉ báo cho **các feature bị thiếu tại thời điểm `fit`**. Nếu một feature chỉ thiếu ở test nhưng không thiếu trong train, mặc định nó có thể **không có cột chỉ báo riêng**. Khi muốn bộ chỉ báo cố định cho mọi feature, có thể tạo cờ một cách rõ ràng trước khi đưa vào pipeline hoặc xem công cụ `MissingIndicator(features="all")`. Cần thống nhất schema đầu vào giữa train, test và môi trường triển khai.

**Quan trọng:** Mẫu train 8 dòng và test 2 dòng chỉ giúp nhìn rõ phép biến đổi; không đủ để kết luận mô hình nào tốt hơn hoặc chọn chính sách kinh doanh.

### 7.3. So sánh “có cờ” với “không cờ” thế nào?

Nếu định dùng biến chỉ báo trong dự báo, thiết kế đánh giá:

- **Mô hình nền:** Điền thiếu phù hợp, không đưa chỉ báo thiếu.
- **Mô hình có chỉ báo:** Cùng đặc trưng, cùng phép chia tập, cùng chính sách điền, cộng `budget_missing`.
- So sánh trên **test/out-of-time**, theo metric phù hợp (ví dụ log loss, PR-AUC khi nhãn hiếm, calibration), kèm các phân nhóm có và không thiếu.
- Kiểm tra **drift**: nếu biểu mẫu đổi thành bắt buộc nhập ngân sách, cờ thiếu có thể gần như biến mất; tín hiệu đã học có thể không còn ổn định.
- Đánh giá tác động công bằng và tính hợp lý trước khi dùng một dấu hiệu thiếu để phân bổ ưu tiên, cơ hội hay quyền lợi.

Không dùng **chênh lệch tỷ lệ đặt thuê trong bộ 10 dòng** để tuyên bố cờ sẽ cải thiện mô hình. Mối liên hệ quan sát, giá trị dự báo và quan hệ nhân quả là **ba khái niệm khác nhau**.

## 8. Tạo chỉ báo bằng R

R có sẵn `is.na()`, dùng được trên vector numeric, character và nhiều kiểu dữ liệu khác. Ví dụ dưới tạo **đúng bộ 10 dòng giả định** như phần pandas; dùng base R để tránh yêu cầu cài package chỉ cho thao tác tạo cờ.

### 8.1. Khởi tạo và tạo biến

```r
leads <- data.frame(
  lead_id = sprintf("L%02d", 1:10),
  channel = c(
    "organic", "ads", "organic", "referral", "ads",
    "organic", "referral", "ads", "organic", "ads"
  ),
  budget_monthly_vnd = c(
    4000000, NA_real_, 2500000, NA_real_, 3000000,
    5000000, 3500000, NA_real_, 4500000, NA_real_
  ),
  reply_minutes_24h = c(
    20, 45, NA_real_, 10, NA_real_,
    25, NA_real_, 60, 35, NA_real_
  ),
  reply_state = c(
    "recorded", "recorded", "no_reply", "recorded",
    "no_reply", "recorded", "telemetry_gap",
    "recorded", "recorded", "no_reply"
  ),
  booked_7d = c(1L, 0L, 0L, 1L, 0L, 1L, 1L, 0L, 1L, 0L),
  stringsAsFactors = FALSE
)

leads$budget_missing <- as.integer(
  is.na(leads$budget_monthly_vnd)
)
leads$reply_missing <- as.integer(
  is.na(leads$reply_minutes_24h)
)
leads$reply_no_response_24h <- as.integer(
  leads$reply_state == "no_reply"
)
leads$reply_telemetry_gap <- as.integer(
  leads$reply_state == "telemetry_gap"
)

stopifnot(nrow(leads) == 10L)
stopifnot(!anyDuplicated(leads$lead_id))
stopifnot(sum(leads$budget_missing) == 4L)
stopifnot(sum(leads$reply_missing) == 4L)
stopifnot(sum(leads$reply_no_response_24h) == 3L)
stopifnot(sum(leads$reply_telemetry_gap) == 1L)
stopifnot(sum(leads$booked_7d) == 5L)
stopifnot(all(
  leads$reply_missing ==
    leads$reply_no_response_24h + leads$reply_telemetry_gap
))
```

Trong R, `NA` là giá trị thiếu (cần phân biệt các kiểu `NA_real_`, `NA_integer_`, `NA_character_`), còn `NULL` thường biểu diễn **không có đối tượng hoặc phần tử** trong một ngữ cảnh cấu trúc — không nên coi chúng như nhau. `NaN` cũng có thể xuất hiện trong phép tính số và thường được `is.na()` nhận diện; dùng `is.nan()` nếu cần phân biệt kết quả toán học không xác định với `NA` thông thường.

### 8.2. Tổng hợp tỷ lệ thiếu theo nhóm

Nếu đã có `dplyr` trong dự án:

```r
library(dplyr)

missing_by_channel <- leads |>
  group_by(channel) |>
  summarise(
    n_leads = n(),
    n_budget_missing = sum(budget_missing),
    n_reply_missing = sum(reply_missing),
    pct_budget_missing = 100 * mean(budget_missing),
    .groups = "drop"
  )

by_missing <- leads |>
  group_by(budget_missing) |>
  summarise(
    n_leads = n(),
    n_booked = sum(booked_7d),
    booking_rate = mean(booked_7d),
    .groups = "drop"
  )

print(missing_by_channel)
print(by_missing)
```

Kỳ vọng `budget_missing = 1` có **4 dòng, 1 đặt thuê, tỷ lệ 25%**; `budget_missing = 0` có **6 dòng, 4 đặt thuê, khoảng 66,7%**. Đó vẫn chỉ là so sánh mô tả.

### 8.3. Điền trung vị mà vẫn giữ cờ

```r
median_budget <- median(
  leads$budget_monthly_vnd,
  na.rm = TRUE
)

leads$budget_imputed_vnd <- leads$budget_monthly_vnd
leads$budget_imputed_vnd[
  leads$budget_missing == 1L
] <- median_budget

stopifnot(median_budget == 3750000)
stopifnot(!anyNA(leads$budget_imputed_vnd))
stopifnot(sum(leads$budget_missing) == 4L)
```

Với dữ liệu thật, nếu **tất cả giá trị đều thiếu**, `median(x, na.rm = TRUE)` không tạo một giá trị trung vị hữu ích. Phải có quy tắc ngoại lệ thay vì impute máy móc. Nếu dùng `dplyr` hoặc mô hình học máy, nguyên tắc **fit imputation trên train rồi áp dụng cho test** vẫn giống pandas.

## 9. Đánh giá chất lượng một biến chỉ báo thiếu

Không chỉ hỏi **có tạo được cờ không**, mà phải kiểm tra nó có còn đúng ngữ nghĩa và đủ đáng tin.

| Kiểm tra | Câu hỏi cụ thể | Bằng chứng mong muốn |
|---|---|---|
| **Định nghĩa nguồn** | `NULL` nghĩa là không khai, không áp dụng, chưa đồng bộ hay lỗi ghi nhận? | Data contract, mô tả SDK và chủ sở hữu nguồn. |
| **Grain** | Mỗi dòng là yêu cầu hay người dùng? Có yêu cầu bị ghi lặp? | Kiểm tra khóa `lead_id`, quy tắc dedupe. |
| **Độ đầy đủ** | Tỷ lệ thiếu thay đổi theo kênh, ngày, ứng dụng, phiên bản? | Bảng quality theo nhóm và thời gian. |
| **Giá trị hợp lệ** | `0` có phải giá trị hợp lệ không? Có sentinel `-1` không? | Domain rule, kiểm tra giá trị ngoài miền. |
| **Thời điểm sẵn có** | Cờ có tồn tại tại cutoff dự báo không? | Timestamp sự kiện, ingestion time, snapshot. |
| **Liên hệ với nhãn** | Có mối liên hệ mô tả không, ổn định không? | Phân tích đa nhóm, validation ngoài mẫu. |
| **Nguyên nhân khác nhau** | Một cột thiếu có gộp `no_reply` và `telemetry_gap`? | Reason code, log vận hành. |
| **Sau điền giá trị** | Cờ còn giữ nguyên và cột gốc còn truy vết được không? | So sánh số thiếu trước/sau, schema dẫn xuất. |
| **Công bằng/ổn định** | Cờ có chủ yếu phản ánh hệ thống hoặc nhóm người dùng ít được đo đạc? | Đánh giá drift, coverage và tác động theo nhóm. |
| **Đầu ra kinh doanh** | Cờ được dùng để đo chất lượng hay ra quyết định về người dùng? | Mô tả mục đích và giới hạn sử dụng. |

### 9.1. Những phép kiểm tra bằng pandas

```python
# Kiểm tra tỷ lệ thiếu toàn bảng.
missing_rate = (
    leads[["budget_monthly_vnd", "reply_minutes_24h"]]
    .isna()
    .mean()
    .mul(100)
)
print(missing_rate)
# Cả hai cột đều thiếu 40% trong ví dụ.

# Kiểm tra khớp cờ và dữ liệu nguồn.
assert (
    leads["budget_missing"]
    == leads["budget_monthly_vnd"].isna().astype("int8")
).all()
assert (
    leads["reply_missing"]
    == leads["reply_minutes_24h"].isna().astype("int8")
).all()

# Kiểm tra không có giá trị phản hồi âm trong dữ liệu đã ghi nhận.
assert leads["reply_minutes_24h"].dropna().ge(0).all()
```

Trong thực tế nên bổ sung kiểm tra schema, cảnh báo theo ngưỡng và **thời điểm dữ liệu đủ trưởng thành**. Ví dụ tỷ lệ thiếu tăng sau bản phát hành SDK có thể là tín hiệu lỗi tracking, không phải thay đổi hành vi người dùng.

### 9.2. Kiểm tra sau biến đổi: bất biến quan trọng

Với bài toán giả định, một phép biến đổi hợp lệ nên thỏa:

```text
Số lead gốc = số lead sau xử lý = 10
Mỗi lead_id có đúng một dòng
Thiếu ngân sách gốc = 4; chỉ báo budget_missing có tổng = 4
Thiếu thời gian phản hồi gốc = 4
reply_no_response_24h = 3; reply_telemetry_gap = 1
Hai cờ nguyên nhân không chồng lên nhau trong bộ ví dụ
Sau khi điền ngân sách: cột budget_imputed_vnd không thiếu
Cột budget_monthly_vnd gốc vẫn có 4 giá trị thiếu
Số booked_7d vẫn = 5
```

Nếu một bước JOIN với bảng sự kiện làm **tăng số dòng yêu cầu**, cờ thiếu và tỷ lệ đặt thuê có thể bị **nhân trọng số ngoài ý muốn**. Hãy đưa dữ liệu trở lại grain một dòng/`lead_id` theo quy tắc nghiệp vụ trước khi tính thống kê.

## 10. Các sai lầm thường gặp

| Sai lầm | Hệ quả | Cách sửa |
|---|---|---|
| Dùng `fillna(0)` cho mọi cột | Đồng nhất thiếu với giá trị 0 thật. | Xác nhận ngữ nghĩa, tạo cờ, chọn cách xử lý từng cột. |
| Điền trung vị rồi mới tạo `is_missing` | Mất dấu vết những dòng ban đầu thiếu. | Tạo chỉ báo **trước** imputation, giữ cột gốc. |
| Xóa mọi dòng có ít nhất một `NA` | Mất mẫu có hệ thống, dễ thiên lệch phân tích. | Đo tỷ lệ và cơ chế thiếu, chọn xử lý phù hợp. |
| Coi `no_reply` và `telemetry_gap` là một | Đánh giá sai chất lượng phản hồi và lỗi tracking. | Lưu reason code hoặc các cờ nguyên nhân. |
| Mặc định “thiếu = xấu” | Gắn diễn giải chủ quan, dễ quyết định sai. | Dùng định nghĩa trung tính, kiểm tra giả thuyết. |
| Kết luận MCAR/MAR/MNAR chỉ từ `isna()` | Cơ chế thiếu chưa được nhận diện. | Nêu giả định, phân tích nhóm, độ nhạy và nguồn đối chiếu. |
| Coi tỷ lệ chuyển đổi khác nhau là nhân quả | Bỏ qua kênh, lựa chọn mẫu và yếu tố gây nhiễu. | Chỉ kết luận mô tả; cần thiết kế kiểm định phù hợp. |
| Fit median/imputer trên toàn bộ train + test | Rò rỉ thông tin từ tập đánh giá vào bước tiền xử lý. | Fit trên train, transform trên test trong pipeline. |
| Dùng cờ tạo sau nhãn kết quả để dự báo quá khứ | Rò rỉ thông tin tương lai, đánh giá quá lạc quan. | Xây feature đúng cutoff và lưu snapshot. |
| Coi `SimpleImputer(add_indicator=True)` luôn sinh cờ cho mọi cột | Cột không thiếu ở train có thể không có indicator. | Kiểm tra schema, tạo cờ cố định hoặc dùng `MissingIndicator(features="all")`. |
| Coi imputed value là giá trị được khai thật | Thống kê mô tả bị hiểu sai. | Tách observed/imputed và nêu phép suy diễn. |
| Bỏ qua thay đổi giao diện hay tracking | Mô hình học lỗi hệ thống hoặc lệch theo phiên bản. | Theo dõi drift/quality và kiểm chứng lại khi nguồn thay đổi. |
| Dữ liệu chưa trưởng thành bị xem là không chuyển đổi | Nhãn sai với người chưa đủ 7 ngày theo dõi. | Chốt thời gian quan sát và độ trễ trước khi tạo nhãn. |

## 11. Bài tập tự luyện

### Bài 1 — Tạo chỉ báo ngân sách thiếu

Dựa trên 10 yêu cầu ở mục 2, hãy viết một biểu thức pandas và một biểu thức R tạo cột `budget_missing`. Chỉ ra những `lead_id` có giá trị 1, và tính tỷ lệ thiếu ngân sách toàn bảng.

### Bài 2 — Phân biệt 0 và thiếu

Một nguồn có `number_of_bookings = 0` ở một ngày đã đủ dữ liệu, còn `budget_monthly_vnd = NA` ở một yêu cầu. Vì sao không nên chuyển cả hai thành `0`? Nếu một ngân sách bằng `0` nhưng vi phạm miền giá trị nghiệp vụ, nên tạo cờ nào khác với `is_missing`?

### Bài 3 — Hai cơ chế thiếu thời gian phản hồi

Với L03, L07 và L10, hãy chỉ ra sự khác nhau giữa `reply_missing`, `reply_no_response_24h` và `reply_telemetry_gap`. Tại sao không nên điền thời gian phản hồi bằng trung vị rồi dùng kết quả đó tính KPI thời gian phản hồi thực tế?

### Bài 4 — Tỷ lệ đặt thuê và suy luận nhân quả

Tính tỷ lệ đặt thuê trong 7 ngày của nhóm có ngân sách và nhóm thiếu ngân sách. Có thể kết luận “bắt buộc nhập ngân sách sẽ làm tỷ lệ đặt thuê tăng khoảng 41,7 điểm phần trăm” không? Nêu ít nhất hai nguyên nhân cần điều tra.

### Bài 5 — Kiểm tra theo kênh

Tính tỷ lệ thiếu ngân sách ở từng kênh `ads`, `organic` và `referral`. Dựa vào bảng này, nêu một giả thuyết về quy trình thu thập nên kiểm tra và một việc **không nên kết luận**.

### Bài 6 — Imputation và data leakage

Trên toàn bộ 10 yêu cầu, trung vị ngân sách quan sát là bao nhiêu? Trên **8 yêu cầu L01–L08 (train)**, trung vị là bao nhiêu? Khi biến đổi L10 (test), nên điền bằng giá trị nào? Biến chỉ báo của L10 bằng bao nhiêu?

### Bài 7 — Thời điểm dự báo

Một mô hình muốn dự báo khả năng đặt thuê **ngay lúc gửi yêu cầu `t0`**. Có được sử dụng `reply_missing` đo từ cửa sổ 24 giờ sau `t0` không? Nếu muốn dự báo ở `t0+24h` cho những yêu cầu chưa đặt thuê, cần thay đổi định nghĩa nhãn và bổ sung dữ liệu gì?

### Bài 8 — Chọn cách xử lý phù hợp

Hãy chọn hướng xử lý ban đầu cho ba trường hợp: (a) ngân sách tùy chọn không khai; (b) phí vận chuyển không áp dụng cho sản phẩm số; (c) không có log phản hồi do SDK lỗi. Đâu là trường hợp có thể tạo `is_missing` kèm imputation, đâu cần cờ cấu trúc và đâu cần giám sát chất lượng dữ liệu?

<details>
<summary>Gợi ý tự đối chiếu</summary>

**Bài 1.** Pandas: `leads["budget_missing"] = leads["budget_monthly_vnd"].isna().astype("int8")`. R: `leads$budget_missing <- as.integer(is.na(leads$budget_monthly_vnd))`. Các ID thiếu là **L02, L04, L08, L10**, tức **4/10 = 40%**.

**Bài 2.** `0` đơn ở ngày hoàn chỉnh là **giá trị quan sát**, còn ngân sách `NA` là **không có thông tin**. Nếu ngân sách 0 có mặt nhưng không hợp lệ theo domain, nên tạo một cờ như `budget_invalid` và xác minh quy tắc sửa; không tự đổi một giá trị đã quan sát thành “không khai”.

**Bài 3.** L03 và L10: `reply_missing=1`, `reply_no_response_24h=1`, `reply_telemetry_gap=0`. L07: `reply_missing=1`, `reply_no_response_24h=0`, `reply_telemetry_gap=1`. Điền trung vị sẽ gán thời gian phản hồi tưởng tượng cho người không có phản hồi và bản ghi mất tracking, làm sai KPI.

**Bài 4.** Có ngân sách: **4/6 ≈ 66,7%**; thiếu: **1/4 = 25%**; chênh lệch khoảng **41,7 điểm phần trăm**. Không thể kết luận bắt buộc nhập làm tăng chuyển đổi: có khác biệt theo kênh, dữ liệu rất ít, có yếu tố không quan sát và chưa có thiết kế thử nghiệm nhân quả.

**Bài 5.** `ads`: **3/4 = 75%**; `organic`: **0/4 = 0%**; `referral`: **1/2 = 50%**. Nên kiểm tra phiên bản biểu mẫu/thiết bị và việc log trường ngân sách theo kênh. Không được kết luận kênh `ads` khiến người dùng có ngân sách thấp hoặc không có nhu cầu.

**Bài 6.** Trung vị trên 10 dòng (6 giá trị không thiếu) là **3.750.000 VND**. Trung vị trên train L01–L08 (5 giá trị không thiếu) là **3.500.000 VND**. L10 cần dùng **3.500.000 VND đã fit từ train** và cờ `budget_missing = 1`.

**Bài 7.** **Không** được dùng thông tin phản hồi trong 24 giờ tương lai cho dự báo tại `t0`. Nếu dự báo ở `t0+24h`, phải chỉ xét yêu cầu chưa đặt trước thời điểm đó, bổ sung **thời điểm đặt thuê thực tế** và định nghĩa nhãn mới cho khoảng sau cutoff (ví dụ từ sau 24 giờ đến hết ngày thứ 7), đồng thời xử lý độ trễ ghi nhận.

**Bài 8.** (a) Có thể lưu `budget_missing` và cân nhắc imputation riêng cho mô hình; không coi là giá trị khai thật. (b) Là **structural N/A**, cần cờ áp dụng và mẫu số phù hợp, không điền tiền như thiếu ngẫu nhiên. (c) Là **lỗi quan sát/telemetry**, cần reason code và đối soát nguồn, không biến thành “không có phản hồi”.

</details>

## Ghi nhớ

**Dữ liệu thiếu không chỉ là khoảng trống cần điền; cách một giá trị bị thiếu đôi khi là thông tin cần đo.** Tạo `is_missing` khi có câu hỏi phân tích rõ ràng, nhưng luôn phân biệt **không cung cấp, không áp dụng, chưa phát sinh, đến muộn và lỗi ghi nhận**. Giữ cột nguồn, tạo biến chỉ báo trước khi imputation, đo tỷ lệ thiếu theo nhóm, kiểm tra giả thuyết thay vì suy luận nhân quả và tạo đặc trưng đúng thời điểm sẵn có. Đối với dự báo, học quy tắc điền thiếu trên **train**, chỉ biến đổi trên **test** và đánh giá xem cờ thực sự có ích ngoài mẫu hay không. Làm đúng các bước này giúp việc làm sạch dữ liệu phục vụ phân khúc, kiểm định và dự báo có căn cứ, thay vì che giấu sai lệch của nguồn.
