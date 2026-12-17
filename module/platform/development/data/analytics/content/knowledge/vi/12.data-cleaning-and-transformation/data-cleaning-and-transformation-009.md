# Tổng hợp dữ liệu về đúng đơn vị quan sát của câu hỏi

Trong **DATA_ANALYTICS**, một câu hỏi kinh doanh thường bắt đầu ở một **đơn vị quan sát** (người dùng, yêu cầu thuê, phiên truy cập, đơn hàng, ngày hoặc chiến dịch), trong khi dữ liệu thô lại nằm ở **đơn vị khác** (sự kiện, dòng hàng, giao dịch thanh toán). Nếu nhóm và nối dữ liệu không đúng cấp, người phân tích có thể nhận được những con số đúng cú pháp nhưng sai nghĩa: số người chuyển đổi bị đếm thành số sự kiện, giá trị đơn bị nhân đôi hoặc tỷ lệ tổng bị tính bằng trung bình không trọng số.

Bài thuộc chương **Làm sạch và biến đổi** này hướng dẫn cách **xác định grain (đơn vị của một dòng), xây dựng bảng ở đúng grain mà câu hỏi yêu cầu, kiểm tra quan hệ trước khi nối và đối soát sau khi tổng hợp**. Đây là bước nền tảng trước khi dùng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc, dự báo và đưa ra khuyến nghị có căn cứ.

Ví dụ xuyên suốt sử dụng **một nền tảng cho thuê giả định**. Tất cả mã, kênh, thời điểm, hành vi và kết quả bên dưới là **dữ liệu học tập tự đặt**, không đại diện cho bất kỳ hệ thống thực tế nào.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **grain của nguồn** với **grain của câu hỏi**, kể cả khi cả hai bảng đều có cột `user_id`.
2. Viết rõ **tập dân số đủ điều kiện, tử số, mẫu số, cửa sổ thời gian, quy tắc gán nhóm và khóa của bảng kết quả** trước khi tổng hợp.
3. Biến dữ liệu **event → session → user trong kỳ** bằng pandas hoặc SQL mà không nhân bản thực thể.
4. Biết khi nào dùng `COUNT(*)`, `COUNT(DISTINCT ...)`, `nunique()`, `MAX`, `SUM`, `groupby()` và khi nào **không** được dùng chúng thay thế nhau.
5. Ghép nhiều nguồn theo đúng quan hệ `one_to_one`/`many_to_one`, tránh **fan-out** khi nối các bảng một-nhiều.
6. Tính đúng tỷ lệ chung từ **tổng tử số/tổng mẫu số**, xử lý nhóm có mẫu số bằng 0, nguồn thiếu và dữ liệu đến trễ.
7. Thiết kế bảng đối soát và bài kiểm tra bảo đảm mỗi thực thể thuộc đúng nhóm, mỗi số tiền được tính đúng một lần.

## 2. Grain là gì và vì sao không chỉ cần biết tên cột?

**Grain (đơn vị quan sát, mức chi tiết)** là lời mô tả chính xác **một dòng của bảng đại diện cho điều gì**. Ví dụ:

| Bảng | Một dòng đại diện cho | Khóa kỳ vọng | Có thể có nhiều dòng cho một người? |
| --- | --- | --- | --- |
| `events` | Một lần ghi nhận sự kiện | `event_id` | Có, rất nhiều |
| `sessions` | Một phiên truy cập | `session_id` | Có |
| `requests` | Một yêu cầu liên hệ/thuê | `request_id` | Có |
| `request_lines` | Một dòng dịch vụ của yêu cầu | `line_id` | Có, kể cả nhiều dòng trên một yêu cầu |
| `users` | Một tài khoản người dùng trong snapshot hiện hành | `user_id` | Không, nếu bảng hiện hành thực sự duy nhất |
| `daily_channel_metrics` | Một ngày × một kênh | `(report_date, channel)` | Có, qua nhiều ngày/kênh |
| `user_month` | Một người dùng × một tháng | `(user_id, report_month)` | Một người xuất hiện nhiều tháng |

**Có cột `user_id` không có nghĩa bảng đang ở grain người dùng**. Trong bảng sự kiện, `user_id = u01` có thể xuất hiện hàng trăm lần. Nếu `COUNT(*)` bảng này để trả lời “bao nhiêu người dùng?”, đó là đếm sự kiện, không phải đếm người.

Grain còn đi kèm **phạm vi thời gian và điều kiện nghiệp vụ**. Bảng `user_month` chỉ có một dòng mỗi `(user_id, month)` sau khi chốt định nghĩa “hoạt động trong tháng”; bảng `users` thường gồm tất cả tài khoản, cả những người không hoạt động. Dù cùng có `user_id`, hai bảng không cùng **population**.

### 2.1. Từ câu hỏi kinh doanh đến hợp đồng đo lường

Trước khi viết `groupby`, hãy điền các thành phần:

| Thành phần | Câu hỏi cần trả lời | Ví dụ xuyên suốt |
| --- | --- | --- |
| **Câu hỏi** | Muốn quyết định điều gì? | “Trong tháng 11, tỷ lệ người dùng có ít nhất một phiên gửi liên hệ thành công theo kênh đầu kỳ là bao nhiêu?” |
| **Đơn vị đếm** | Người dùng, phiên, yêu cầu hay sự kiện? | **Người dùng đủ điều kiện trong kỳ** |
| **Tập đủ điều kiện** | Ai được vào mẫu số? | Người có ≥1 phiên hợp lệ trong kỳ |
| **Kết quả** | Điều gì được coi là chuyển đổi? | Có ≥1 phiên hợp lệ chứa sự kiện `contact_submitted` thành công |
| **Kỳ đo** | Theo mốc nào và timezone nào? | `[2026-11-01, 2026-12-01)` theo UTC |
| **Gán nhóm** | Nếu một người thuộc nhiều kênh, chọn kênh nào? | Kênh của **phiên hợp lệ đầu tiên trong kỳ** |
| **Grain đầu ra** | Khóa nào phải duy nhất? | `(user_id, month)` ở bảng người; `(month, first_channel)` ở bảng tổng hợp |
| **Dữ liệu đầy đủ** | Khi nào được khẳng định không xảy ra chuyển đổi? | Sau khi đã xác minh sự kiện và phiên của kỳ được nạp đầy đủ |

Định nghĩa trong bài là **quy tắc gán kênh để mô tả**, không chứng minh kênh đầu tiên **gây ra** hành vi chuyển đổi. Nếu muốn quy công theo kênh cuối cùng, chiến dịch quảng cáo hay mô hình multi-touch, phải viết lại hợp đồng và tính theo logic khác.

## 3. Ba đơn vị dễ nhầm: sự kiện, phiên và người dùng

Giả sử tháng 11/2026 có **9 phiên được ghi nhận**, trong đó **8 phiên đủ điều kiện** và **1 phiên của nguồn bot/test không đủ điều kiện**. Bảng phiên:

| session_id | user_id | started_at (UTC) | channel | is_eligible |
| --- | --- | --- | --- | --- |
| s01 | u01 | 2026-11-03 09:00 | organic | TRUE |
| s02 | u01 | 2026-11-06 10:00 | paid | TRUE |
| s03 | u02 | 2026-11-04 09:00 | paid | TRUE |
| s04 | u03 | 2026-11-08 09:00 | organic | TRUE |
| s05 | u03 | 2026-11-12 15:00 | organic | TRUE |
| s06 | u04 | 2026-11-14 16:00 | paid | TRUE |
| s07 | u05 | 2026-11-18 11:00 | referral | TRUE |
| s08 | u05 | 2026-11-20 11:00 | referral | TRUE |
| s09 | u06 | 2026-11-22 10:00 | organic | **FALSE** |

Mỗi hàng ở grain `session_id`. Người `u01` có **hai phiên ở hai kênh khác nhau**; `u06` có phiên nhưng **không vào mẫu số** theo quy tắc bài.

Các **12 sự kiện** dưới đây liên kết đến phiên bằng `session_id`. `success=1` chỉ có ý nghĩa là chuyển đổi khi `event_name = contact_submitted`; với `page_view`, giá trị 0 đơn giản có nghĩa không phải sự kiện chuyển đổi.

| event_id | session_id | event_name | success |
| --- | --- | --- | ---: |
| e01 | s01 | contact_submitted | 1 |
| e02 | s01 | contact_submitted | 1 |
| e03 | s01 | page_view | 0 |
| e04 | s02 | page_view | 0 |
| e05 | s03 | page_view | 0 |
| e06 | s04 | page_view | 0 |
| e07 | s05 | contact_submitted | 1 |
| e08 | s06 | contact_submitted | 0 |
| e09 | s07 | page_view | 0 |
| e10 | s08 | contact_submitted | 1 |
| e11 | s08 | contact_submitted | 1 |
| e12 | s09 | contact_submitted | 1 |

**Giả định để tính được kết quả:** mọi event trong bảng đã được liên kết đúng với phiên của nó, xảy ra trong cửa sổ ghi nhận chuyển đổi của phiên và đã được nạp đầy đủ tại mốc chốt. `event_id` duy nhất. `e01`/`e02` và `e10`/`e11` là **hai hành động thành công riêng** trong cùng một phiên, không phải hai bản sao gửi lại của cùng `event_id`; vì KPI cần “ít nhất một”, một phiên chỉ được đếm **một** chuyển đổi dù có nhiều hành động.

### 3.1. Nếu đếm ở grain sự kiện

Có **12 dòng sự kiện**, trong đó **6 sự kiện contact_submitted thành công** nếu không lọc phiên hợp lệ. Khi chỉ xét **8 phiên đủ điều kiện**, có **5 sự kiện thành công**: hai ở `s01`, một ở `s05` và hai ở `s08`.

Nhưng “5 sự kiện thành công” **không phải** “5 phiên chuyển đổi” và càng không phải “5 người chuyển đổi”.

### 3.2. Nếu tổng hợp về grain phiên

Một phiên được đánh dấu `converted_session = 1` nếu **có ít nhất một** event thành công theo định nghĩa. Kết quả cho 8 phiên hợp lệ:

| session_id | user_id | channel | converted_session |
| --- | --- | --- | ---: |
| s01 | u01 | organic | 1 |
| s02 | u01 | paid | 0 |
| s03 | u02 | paid | 0 |
| s04 | u03 | organic | 0 |
| s05 | u03 | organic | 1 |
| s06 | u04 | paid | 0 |
| s07 | u05 | referral | 0 |
| s08 | u05 | referral | 1 |

Tổng có **3/8 phiên chuyển đổi = 37,5%**. Phiên `s09` bị loại khỏi cả tử và mẫu vì `is_eligible = FALSE`.

### 3.3. Nếu tổng hợp về grain người dùng trong tháng

Một người được đánh dấu `converted_user = 1` nếu **có ít nhất một phiên hợp lệ chuyển đổi trong kỳ**. Đồng thời lấy kênh của **phiên hợp lệ đầu tiên** để mỗi người chỉ thuộc một kênh.

| user_id | Số phiên hợp lệ | first_channel | converted_user |
| --- | ---: | --- | ---: |
| u01 | 2 | organic | 1 |
| u02 | 1 | paid | 0 |
| u03 | 2 | organic | 1 |
| u04 | 1 | paid | 0 |
| u05 | 2 | referral | 1 |

Tổng có **5 người đủ điều kiện**, **3 người chuyển đổi**:

\[
\text{User conversion rate}
=\frac{3}{5}\times100\% = 60\%.
\]

Trong bộ dữ liệu nhỏ này có tình cờ **3 phiên** và **3 người** chuyển đổi, nhưng hai phép đếm khác grain và **không mặc nhiên bằng nhau**. Một người có thể chuyển đổi ở nhiều phiên; khi đó số phiên chuyển đổi lớn hơn số người chuyển đổi.

### 3.4. Vì sao cả 37,5% và 60% đều có thể đúng?

| Chỉ số | Tử số | Mẫu số | Kết quả | Trả lời câu hỏi |
| --- | ---: | ---: | ---: | --- |
| Số sự kiện thành công trong phiên hợp lệ | 5 sự kiện | Không có mẫu số trong KPI này | **5 lần** | Có bao nhiêu lần hành động thành công? |
| Tỷ lệ phiên chuyển đổi | 3 phiên | 8 phiên hợp lệ | **37,5%** | Bao nhiêu **phiên** có ≥1 thành công? |
| Tỷ lệ người chuyển đổi | 3 người | 5 người đủ điều kiện | **60%** | Bao nhiêu **người** có ≥1 thành công? |
| Số người với bất kỳ phiên nào được ghi nhận | 6 người | Bao gồm bot/test | Không dùng làm mẫu số KPI này | Có bao nhiêu ID xuất hiện trước lọc chất lượng? |

**Không có một phép chia “đúng nhất” nếu chưa biết câu hỏi cần người dùng hay phiên.** Bài học không phải ưu tiên tỷ lệ nào, mà là **chọn đúng grain trước khi viết phép đếm**.

## 4. Sơ đồ chuyển đổi grain

~~~mermaid
flowchart TD
  E["events: 12 dòng, grain event_id"] --> J["Liên kết và chuẩn hóa về session_id"]
  S["sessions: 9 dòng, grain session_id"] --> F["Lọc kỳ + phiên hợp lệ: 8 phiên"]
  J --> A["Cờ converted_session: MAX/ANY trên event"]
  F --> A
  A --> U["Tổng hợp user_id trong tháng: 5 người"]
  U --> C["Chọn first_channel: một nhóm duy nhất mỗi người"]
  C --> K["Tổng hợp channel: 3 nhóm"]
  A --> P["KPI phiên: 3/8 = 37,5%"]
  K --> R["KPI người: 3/5 = 60%"]
~~~

Ở mỗi mũi tên, hãy tự hỏi:

- **Đơn vị trước và sau khác nhau thế nào?** Event thành cờ phiên; phiên thành cờ người.
- **Phép tổng hợp đúng là gì?** “Có ít nhất một” dùng `MAX`/`any` trên cờ 0–1; số lượt dùng `COUNT`; tiền dùng `SUM` khi từng dòng tiền không bị nhân bản.
- **Có mất đối tượng không chuyển đổi không?** Phải giữ các phiên không có sự kiện thành công và người không chuyển đổi.
- **Một người có thuộc nhiều nhóm không?** Nếu có, bảng theo kênh có thể đếm trùng người; cần quy tắc gán hoặc một định nghĩa KPI khác.

## 5. Từ “ít nhất một” đến phép tổng hợp đúng

Câu hỏi kinh doanh quyết định hàm cần dùng:

| Câu hỏi | Grain đầu ra | Phép tổng hợp thường đúng | Sai lầm phổ biến |
| --- | --- | --- | --- |
| Phiên có ít nhất một liên hệ thành công? | `session_id` | `MAX(success_flag)` hoặc `any(success_flag)` | `SUM(success_flag)` rồi coi là số phiên |
| Người có ít nhất một phiên chuyển đổi? | `(user_id, month)` | `MAX(converted_session)` | Đếm các dòng phiên chuyển đổi làm số người |
| Người có bao nhiêu phiên? | `(user_id, month)` | `COUNT(DISTINCT session_id)`/`nunique()` | Đếm dòng sau khi nối event một-nhiều |
| Tổng số hành động thành công? | Kỳ × nhóm | `COUNT` các event hợp lệ, sau xử lý trùng `event_id` | Khử mọi sự kiện cùng phiên dù đó là hành động hợp lệ |
| Giá trị gộp đơn theo người? | `(user_id, month)` | Tổng hợp **một lần mỗi đơn**, sau đó `SUM(amount)` | Nối đơn với dòng hàng và sự kiện rồi `SUM` tiền đơn |
| Tỷ lệ chung qua kênh? | Một kỳ | `SUM(conversions)/SUM(eligible)` | `AVG` các tỷ lệ kênh không trọng số |
| Kênh đầu tiên trong kỳ? | `(user_id, month)` | Sắp theo thời gian, quy tắc hòa, lấy một dòng | Dùng `first()` khi dữ liệu chưa sắp xếp |

**`MAX` chỉ đúng cho câu hỏi “có xảy ra ít nhất một không?” khi cờ đầu vào đã là 0/1 và tập sự kiện đầy đủ.** Nếu cần số lần gửi liên hệ, `MAX` sẽ cố ý làm mất số lần. Nếu nguồn có giá trị thiếu do pipeline, không nên tự chuyển thành 0 trước khi xác minh đã quan sát đầy đủ.

## 6. Ví dụ pandas: từ sự kiện thành bảng người dùng-tháng

Đoạn mã dưới đây **tự chứa**, dùng dữ liệu của mục 3 và không cần truy cập cơ sở dữ liệu hay file bên ngoài. Chỉ cần Python với `pandas`. Mục tiêu cuối là **một dòng mỗi người dùng đủ điều kiện trong tháng 11**.

~~~python
import pandas as pd

# 1. Nguồn phiên: một dòng mỗi session_id.
sessions = pd.DataFrame(
    [
        ("s01", "u01", "2026-11-03T09:00:00Z", "organic",  True),
        ("s02", "u01", "2026-11-06T10:00:00Z", "paid",     True),
        ("s03", "u02", "2026-11-04T09:00:00Z", "paid",     True),
        ("s04", "u03", "2026-11-08T09:00:00Z", "organic",  True),
        ("s05", "u03", "2026-11-12T15:00:00Z", "organic",  True),
        ("s06", "u04", "2026-11-14T16:00:00Z", "paid",     True),
        ("s07", "u05", "2026-11-18T11:00:00Z", "referral", True),
        ("s08", "u05", "2026-11-20T11:00:00Z", "referral", True),
        ("s09", "u06", "2026-11-22T10:00:00Z", "organic",  False),
    ],
    columns=["session_id", "user_id", "started_at", "channel", "is_eligible"],
)
sessions["started_at"] = pd.to_datetime(sessions["started_at"], utc=True)

# 2. Nguồn event: một dòng cho mỗi event_id, KHÔNG phải mỗi phiên.
events = pd.DataFrame(
    [
        ("e01", "s01", "contact_submitted", 1),
        ("e02", "s01", "contact_submitted", 1),
        ("e03", "s01", "page_view",         0),
        ("e04", "s02", "page_view",         0),
        ("e05", "s03", "page_view",         0),
        ("e06", "s04", "page_view",         0),
        ("e07", "s05", "contact_submitted", 1),
        ("e08", "s06", "contact_submitted", 0),
        ("e09", "s07", "page_view",         0),
        ("e10", "s08", "contact_submitted", 1),
        ("e11", "s08", "contact_submitted", 1),
        ("e12", "s09", "contact_submitted", 1),
    ],
    columns=["event_id", "session_id", "event_name", "is_success"],
)

# 3. Kiểm tra khóa + miền giá trị tại đúng grain nguồn.
assert sessions["session_id"].notna().all()
assert sessions["session_id"].is_unique
assert sessions["user_id"].notna().all()
assert events["event_id"].notna().all()
assert events["event_id"].is_unique
assert set(events["session_id"]).issubset(set(sessions["session_id"]))
assert events["is_success"].isin([0, 1]).all()

# 4. Tập phiên hợp lệ trong khoảng [start, end) UTC.
start = pd.Timestamp("2026-11-01", tz="UTC")
end = pd.Timestamp("2026-12-01", tz="UTC")
eligible = sessions.loc[
    sessions["is_eligible"]
    & sessions["started_at"].ge(start)
    & sessions["started_at"].lt(end)
].copy()
assert len(eligible) == 8

# 5. Tổng hợp sự kiện về một dòng mỗi session_id TRƯỚC khi merge.
events["is_conversion_event"] = (
    events["event_name"].eq("contact_submitted")
    & events["is_success"].eq(1)
)
event_flags = (
    events.groupby("session_id", as_index=False)
    .agg(
        converted_session=("is_conversion_event", "max"),
        event_rows=("event_id", "size"),
    )
)
assert event_flags["session_id"].is_unique

session_grain = eligible.merge(
    event_flags[["session_id", "converted_session"]],
    on="session_id", how="left", validate="one_to_one",
    indicator=True
)

# Chỉ ở bộ ví dụ đã xác minh event đầy đủ mới coi không ghi
# nhận chuyển đổi là False. Dữ liệu thật có thể có event đến muộn.
assert session_grain["_merge"].eq("both").all()
session_grain["converted_session"] = (
    session_grain["converted_session"].fillna(False).astype(bool)
)
assert len(session_grain) == len(eligible)
assert int(session_grain["converted_session"].sum()) == 3

# 6. Tổng hợp về MỘT dòng mỗi user_id trong tháng.
user_flags = (
    session_grain.groupby("user_id", as_index=False)
    .agg(
        eligible_sessions=("session_id", "nunique"),
        converted_user=("converted_session", "max"),
    )
)

# Quy tắc gán kênh: phiên hợp lệ ĐẦU TIÊN trong kỳ;
# dùng session_id làm tie-break nếu hai mốc thời gian bằng nhau.
first_channel = (
    session_grain.sort_values(
        ["user_id", "started_at", "session_id"], kind="stable"
    )
    .drop_duplicates("user_id", keep="first")
    [["user_id", "channel"]]
    .rename(columns={"channel": "first_channel"})
)
user_month = user_flags.merge(
    first_channel, on="user_id", how="left",
    validate="one_to_one"
)

assert len(user_month) == 5
assert user_month["user_id"].is_unique
assert int(user_month["eligible_sessions"].sum()) == 8
assert int(user_month["converted_user"].sum()) == 3

# 7. Tổng hợp theo kênh ở grain (report_month, first_channel).
channel_report = (
    user_month.groupby("first_channel", as_index=False, dropna=False)
    .agg(
        eligible_users=("user_id", "nunique"),
        converting_users=("converted_user", "sum"),
    )
)
channel_report["conversion_rate_pct"] = (
    100 * channel_report["converting_users"]
    / channel_report["eligible_users"]
)
channel_report["report_month"] = "2026-11"

assert int(channel_report["eligible_users"].sum()) == 5
assert int(channel_report["converting_users"].sum()) == 3
overall_user_rate = 100 * (
    user_month["converted_user"].sum() / len(user_month)
)
overall_session_rate = 100 * (
    session_grain["converted_session"].sum() / len(session_grain)
)
assert overall_user_rate == 60.0
assert overall_session_rate == 37.5

print("BẢNG MỖI NGƯỜI MỘT DÒNG")
print(user_month.sort_values("user_id").to_string(index=False))
print("\nBẢNG THEO KÊNH")
print(channel_report.sort_values("first_channel").to_string(index=False))
print("\nTỷ lệ người:", overall_user_rate)
print("Tỷ lệ phiên:", overall_session_rate)
~~~

### 6.1. Vì sao phải tổng hợp event trước khi `merge`?

`events` ở grain `event_id`, nhiều dòng có cùng `session_id`. Nếu `eligible.merge(events, on="session_id")` trực tiếp, phiên `s01` xuất hiện **3 lần**, `s08` xuất hiện **2 lần**, còn các phiên khác một lần. Như vậy 8 phiên hợp lệ có thể thành **11 dòng sau nối** trong ví dụ; `COUNT(*)` hay `len()` kết quả nối sẽ không còn là **số phiên**.

Đoạn mã tạo `event_flags` có **một dòng mỗi `session_id`**, rồi mới `merge` với `validate="one_to_one"`. Nhờ đó phép ghép được chứng minh không nhân số phiên. Nếu bảng cần giữ nhiều thuộc tính event (như sự kiện đầu tiên hoặc thời điểm chuyển đổi đầu tiên), phải chọn hàm tổng hợp phù hợp **theo đúng câu hỏi** thay vì chỉ lấy ngẫu nhiên một event.

### 6.2. Vì sao không dùng `drop_duplicates("user_id")` ngay từ đầu?

`drop_duplicates` có thể chọn **một phiên đại diện**, nhưng nếu dùng nó trước khi tính cờ chuyển đổi thì có thể làm mất sự kiện thành công nằm ở phiên sau. Ví dụ `u03` không chuyển đổi ở `s04` nhưng chuyển đổi ở `s05`. Giữ chỉ `s04` rồi kết luận “u03 không chuyển đổi” là sai.

Ta phải tính **`converted_user = MAX(converted_session)` qua tất cả phiên hợp lệ**, đồng thời **chọn `first_channel` độc lập** theo thứ tự thời gian. Hai phép tổng hợp phục vụ hai câu hỏi khác nhau: **“Có chuyển đổi bất kỳ không?”** và **“Thuộc nhóm kênh nào?”**.

### 6.3. Kết quả theo kênh

| first_channel | eligible_users | converting_users | conversion_rate_pct |
| --- | ---: | ---: | ---: |
| organic | 2 | 2 | **100%** |
| paid | 2 | 0 | **0%** |
| referral | 1 | 1 | **100%** |
| **Tổng** | **5** | **3** | **60%** |

Ở dữ liệu nhỏ này, tỷ lệ 100% của một kênh **không phải bằng chứng chắc chắn rằng kênh đó hiệu quả hơn**: nhóm referral chỉ có **một người**, organic chỉ có hai người, có thể có nhiễu, tự chọn kênh và sai số lấy mẫu. Bảng này dùng để học grain và đối soát, không dùng để kết luận tác động.

## 7. SQL: cùng câu hỏi, cùng grain, cùng kết quả

Truy vấn sau dùng **PostgreSQL** và bộ dữ liệu giả định như trên. Nó giữ tập phiên đủ điều kiện làm **đầu vào của mẫu số**, dùng `LEFT JOIN` tới event, tổng hợp theo phiên, rồi chuyển sang người.

~~~sql
WITH sessions(session_id, user_id, channel, started_at, is_eligible) AS (
    VALUES
      ('s01', 'u01', 'organic',  TIMESTAMPTZ '2026-11-03 09:00:00+00', TRUE),
      ('s02', 'u01', 'paid',     TIMESTAMPTZ '2026-11-06 10:00:00+00', TRUE),
      ('s03', 'u02', 'paid',     TIMESTAMPTZ '2026-11-04 09:00:00+00', TRUE),
      ('s04', 'u03', 'organic',  TIMESTAMPTZ '2026-11-08 09:00:00+00', TRUE),
      ('s05', 'u03', 'organic',  TIMESTAMPTZ '2026-11-12 15:00:00+00', TRUE),
      ('s06', 'u04', 'paid',     TIMESTAMPTZ '2026-11-14 16:00:00+00', TRUE),
      ('s07', 'u05', 'referral', TIMESTAMPTZ '2026-11-18 11:00:00+00', TRUE),
      ('s08', 'u05', 'referral', TIMESTAMPTZ '2026-11-20 11:00:00+00', TRUE),
      ('s09', 'u06', 'organic',  TIMESTAMPTZ '2026-11-22 10:00:00+00', FALSE)
),
events(event_id, session_id, event_name, is_success) AS (
    VALUES
      ('e01', 's01', 'contact_submitted', 1),
      ('e02', 's01', 'contact_submitted', 1),
      ('e03', 's01', 'page_view', 0),
      ('e04', 's02', 'page_view', 0),
      ('e05', 's03', 'page_view', 0),
      ('e06', 's04', 'page_view', 0),
      ('e07', 's05', 'contact_submitted', 1),
      ('e08', 's06', 'contact_submitted', 0),
      ('e09', 's07', 'page_view', 0),
      ('e10', 's08', 'contact_submitted', 1),
      ('e11', 's08', 'contact_submitted', 1),
      ('e12', 's09', 'contact_submitted', 1)
),
period_bounds AS (
    SELECT
      TIMESTAMPTZ '2026-11-01 00:00:00+00' AS start_at,
      TIMESTAMPTZ '2026-12-01 00:00:00+00' AS end_at
),
eligible_sessions AS (
    SELECT s.*
    FROM sessions AS s
    CROSS JOIN period_bounds AS p
    WHERE s.is_eligible
      AND s.started_at >= p.start_at
      AND s.started_at < p.end_at
),
session_grain AS (
    -- Một dòng mỗi session; chỉ cờ có ít nhất một thành công.
    SELECT
      s.session_id,
      s.user_id,
      s.channel,
      s.started_at,
      MAX(CASE WHEN e.event_name = 'contact_submitted'
                 AND e.is_success = 1
               THEN 1 ELSE 0 END) AS converted_session
    FROM eligible_sessions AS s
    LEFT JOIN events AS e
      ON e.session_id = s.session_id
    GROUP BY s.session_id, s.user_id, s.channel, s.started_at
),
user_grain AS (
    -- Mỗi user_id một dòng: giữ toàn bộ phiên khi tính converted_user.
    SELECT
      user_id,
      COUNT(*) AS eligible_sessions,
      MAX(converted_session) AS converted_user
    FROM session_grain
    GROUP BY user_id
),
first_touch AS (
    SELECT user_id, channel AS first_channel
    FROM (
      SELECT
        user_id, channel,
        ROW_NUMBER() OVER (
          PARTITION BY user_id
          ORDER BY started_at, session_id
        ) AS rn
      FROM session_grain
    ) AS ranked
    WHERE rn = 1
),
user_month AS (
    SELECT
      u.user_id,
      u.eligible_sessions,
      u.converted_user,
      f.first_channel
    FROM user_grain AS u
    JOIN first_touch AS f ON f.user_id = u.user_id
)
SELECT
  first_channel,
  COUNT(*) AS eligible_users,
  SUM(converted_user) AS converting_users,
  ROUND(
    100.0 * SUM(converted_user) / NULLIF(COUNT(*), 0),
    2
  ) AS conversion_rate_pct
FROM user_month
GROUP BY first_channel
ORDER BY first_channel;
~~~

Kỳ vọng: **organic (2, 2, 100,00%)**, **paid (2, 0, 0,00%)**, **referral (1, 1, 100,00%)**.

### 7.1. Điều kiện nào phải thay khi dùng dữ liệu thực?

Truy vấn minh họa **không chứa thời điểm của từng event** để giữ tập dữ liệu dễ tự đối chiếu. Trên hệ thống thật, cần có `event_at`, kiểm tra event thuộc **cửa sổ chuyển đổi hợp lệ của phiên** và xử lý event đến muộn; không thể chỉ tin rằng có cùng `session_id` là đủ. Nếu định nghĩa “chuyển đổi trong 7 ngày từ phiên đầu tiên”, phải thay **mốc thời gian quan sát và grain** tương ứng.

Nếu `events` hoặc `sessions` chứa các dòng lặp do gửi lại/phiên bản cập nhật, phải chuẩn hóa **`event_id`/`session_id`** trước khi tổng hợp. Khi một `session_id` có nhiều `user_id` do lỗi identity, `GROUP BY session_id, user_id` trong ví dụ có thể tạo **hơn một dòng cho một session**; cần chặn hoặc giải quyết lỗi nguồn.

### 7.2. Một phiên không chuyển đổi không được biến mất

Lỗi SQL phổ biến:

~~~sql
-- SAI nếu mục tiêu là tỷ lệ trên TẤT CẢ phiên đủ điều kiện.
SELECT s.session_id
FROM eligible_sessions AS s
JOIN events AS e ON e.session_id = s.session_id
WHERE e.event_name = 'contact_submitted'
  AND e.is_success = 1;
~~~

Truy vấn trên **chỉ giữ phiên có thành công** và có thể có nhiều dòng cho một phiên. Nếu dùng kết quả này làm mẫu số, tỷ lệ có thể thành 100% giả tạo. Cần bắt đầu từ **tập đủ điều kiện** rồi `LEFT JOIN` hoặc tạo cờ chuyển đổi ở grain phiên trước khi tính tỷ lệ.

**Không nên dùng `COUNT(*)` trực tiếp sau phép nối phiên–event** vì một phiên có nhiều event. Dùng bảng `session_grain` đã chứng minh duy nhất hoặc `COUNT(DISTINCT s.session_id)` trong ngữ cảnh phù hợp. `COUNT(DISTINCT)` chỉ sửa phép đếm, **không tự sửa tổng tiền hay các thuộc tính bị nhân bản** sau JOIN.

## 8. Chọn kênh, chọn thời điểm: hai phép tổng hợp khác nhau

Người dùng có thể truy cập nhiều kênh trong kỳ. `u01` có phiên organic trước, paid sau; nếu vừa group theo kênh từng phiên, vừa gọi kết quả là “số người theo kênh”, `u01` có thể bị tính ở **hai nhóm**.

Có nhiều quy tắc hợp lệ, nhưng mỗi quy tắc trả lời câu hỏi khác nhau:

| Quy tắc phân nhóm | Grain của phép gán | Ưu điểm | Giới hạn |
| --- | --- | --- | --- |
| **Kênh phiên đầu tiên trong kỳ** | Một kênh mỗi người-tháng | Tổng khách qua kênh bằng số khách trong kỳ | Không chứng minh kênh đầu tiên tạo chuyển đổi |
| **Kênh phiên chuyển đổi** | Phiên chuyển đổi | Phù hợp phân tích hành vi tại phiên chuyển đổi | Người có nhiều phiên/kênh có thể thuộc nhiều nhóm |
| **Kênh xuất hiện gần nhất trước conversion** | Tùy quy tắc attribution | Hữu ích cho một dạng báo cáo attribution | Cần sắp xếp event theo thời gian và định nghĩa cửa sổ |
| **Mọi kênh đã tiếp xúc** | Quan hệ người–kênh, nhiều-nhiều | Đo độ phủ các điểm chạm | Tổng người theo kênh **có thể lớn hơn** số người duy nhất |

Trong bài này, `first_channel` lấy phiên hợp lệ đầu tiên trong kỳ. Nếu hai phiên cùng `started_at`, dùng `session_id` làm khóa phá hòa để kết quả **có tính xác định**. `min(channel)` theo thứ tự chữ cái **không** tương đương kênh đầu tiên theo thời gian.

Nếu câu hỏi là **“người đến từ organic bao nhiêu lần?”**, grain có thể là **phiên-kênh**. Nếu câu hỏi là **“bao nhiêu người được organic tiếp cận?”**, một người có thể xuất hiện ở nhiều kênh và kết quả cần ghi rõ đó là **reach theo kênh, không cộng được để ra tổng người duy nhất**.

## 9. Tại sao không lấy trung bình các tỷ lệ con?

Với định nghĩa **người dùng được gán một kênh duy nhất** của bài:

| first_channel | Người đủ điều kiện | Người chuyển đổi | Tỷ lệ |
| --- | ---: | ---: | ---: |
| organic | 2 | 2 | 100% |
| paid | 2 | 0 | 0% |
| referral | 1 | 1 | 100% |

Trung bình giản đơn các tỷ lệ:

\[
\frac{100\%+0\%+100\%}{3}\approx66{,}67\%.
\]

Nhưng **tỷ lệ của toàn bộ người dùng** là:

\[
\frac{2+0+1}{2+2+1}\times100\%=60\%.
\]

Hai giá trị khác nhau vì nhóm referral chỉ có **1 người**, trong khi organic và paid mỗi nhóm có **2 người**. Tỷ lệ toàn kỳ phải được **tổng hợp lại từ tử số và mẫu số ở cùng grain**, không phải trung bình tỷ lệ các nhóm có kích thước khác nhau.

**Ngoại lệ có chủ đích:** trung bình giản đơn giữa các nhóm có thể là một chỉ số khác — chẳng hạn “hiệu suất trung bình của một nhóm kênh được chọn ngẫu nhiên, mỗi kênh trọng số bằng nhau”. Khi đó phải gọi đúng tên, nêu mục tiêu và không dùng thay cho tỷ lệ trên toàn bộ người dùng.

### 9.1. Trường hợp mẫu số bằng 0

Nếu một kênh được kỳ vọng xuất hiện trong bảng báo cáo nhưng **không có người đủ điều kiện**, tỷ lệ `0/0` là **không xác định**, không phải 0%. Nên trả `NULL`/`NaN` và trạng thái như **NO_ELIGIBLE**, kèm kiểm tra liệu nhóm thật sự không có người hay nguồn chưa nạp.

Trong pandas:

~~~python
# Áp dụng khi bảng groups có đủ hai cột tổng số và trạng thái nguồn.
groups["conversion_rate_pct"] = (
    100 * groups["converting_users"]
    / groups["eligible_users"].where(groups["eligible_users"].gt(0))
)
# Đoạn này là MẪU TỔNG QUÁT, không chạy độc lập nếu chưa có biến groups.
~~~

Trong SQL, dùng `NULLIF(eligible_users, 0)` hoặc `CASE` phù hợp. **Không dùng `fillna(0)` cho tỷ lệ một cách vô điều kiện**, vì như vậy sẽ che giấu cả nhóm không có người và nhóm bị thiếu dữ liệu.

## 10. Nhiều bảng một-nhiều: vì sao cần tổng hợp trước khi nối?

Ngoài event và session, dữ liệu kinh doanh thường có:

- `requests`: một dòng mỗi yêu cầu.
- `request_lines`: nhiều dòng dịch vụ trên mỗi yêu cầu.
- `payments`: có thể nhiều giao dịch trên mỗi yêu cầu.
- `refunds`: có thể nhiều khoản hoàn trên mỗi yêu cầu.

Giả sử một yêu cầu `r01` có **2 dòng dịch vụ** và **3 giao dịch thanh toán**. Nếu nối trực tiếp cả hai bảng con theo `request_id`:

~~~sql
-- Mẫu KHÔNG an toàn để SUM tiền khi chưa xét quan hệ.
SELECT r.request_id, l.line_amount_vnd, p.paid_amount_vnd
FROM requests AS r
LEFT JOIN request_lines AS l ON l.request_id = r.request_id
LEFT JOIN payments AS p ON p.request_id = r.request_id;
~~~

Với riêng `r01`, phép nối có thể tạo **2 × 3 = 6 hàng**, khiến mỗi dòng tiền dịch vụ bị lặp **3 lần** và mỗi giao dịch thanh toán bị lặp **2 lần**. Cú pháp SQL có thể hoàn toàn đúng, nhưng tổng tiền sai.

### 10.1. Thiết kế đúng khi mục tiêu là một dòng mỗi yêu cầu

~~~sql
-- MẪU TRUY VẤN: requests/request_lines/payments là bảng nghiệp vụ giả định.
WITH lines_by_request AS (
  SELECT
    request_id,
    COUNT(*) AS service_lines,
    SUM(line_amount_vnd) AS gross_line_amount_vnd
  FROM request_lines
  GROUP BY request_id
),
payments_by_request AS (
  SELECT
    request_id,
    COUNT(*) AS captured_transactions,
    SUM(paid_amount_vnd) AS captured_amount_vnd
  FROM payments
  WHERE payment_status = 'captured'
  GROUP BY request_id
)
SELECT
  r.request_id,
  r.user_id,
  COALESCE(l.service_lines, 0) AS service_lines,
  COALESCE(l.gross_line_amount_vnd, 0) AS gross_line_amount_vnd,
  COALESCE(p.captured_transactions, 0) AS captured_transactions,
  COALESCE(p.captured_amount_vnd, 0) AS captured_amount_vnd
FROM requests AS r
LEFT JOIN lines_by_request AS l ON l.request_id = r.request_id
LEFT JOIN payments_by_request AS p ON p.request_id = r.request_id;
~~~

Ở đây **mỗi bảng con được đưa về grain `request_id` trước**; chỉ sau đó mới nối vào bảng cha. Cần kiểm tra `requests.request_id` duy nhất, khóa ngoại hợp lệ, trạng thái tiền, kỳ ghi nhận và giá trị `NULL`. `COALESCE(...,0)` cho số tiền chỉ hợp lý nếu đã xác minh **không có bản ghi con nghĩa là không phát sinh khoản tương ứng**, không phải pipeline chưa nạp.

Trong pandas, cùng nguyên tắc là `groupby("request_id").agg(...)` cho từng bảng con, rồi `merge(validate="one_to_one")` vào bảng requests. Tránh `drop_duplicates("request_id")` trên bảng dòng hàng hoặc giao dịch: cách đó làm mất khoản tiền hợp lệ.

### 10.2. Khóa không đầy đủ và snapshot lịch sử

Nếu `request_id` chỉ duy nhất theo **thị trường**, khóa đúng có thể là `(market_id, request_id)`. Nếu bảng danh mục/hồ sơ chứa nhiều phiên bản theo thời gian, việc chỉ nối trên `user_id` có thể nhân bản hoặc dùng nhầm phiên bản hiện tại cho sự kiện quá khứ. Khi ấy cần định nghĩa **khóa đầy đủ và thời điểm hiệu lực** (temporal/as-of join) trước khi tổng hợp.

Không thể “sửa” fan-out bằng cách `SUM(DISTINCT amount)`: hai dòng có **cùng số tiền hợp lệ** sẽ bị cộng thiếu. Cần sửa **quan hệ và grain**, không sửa bằng phép khử trùng trị số.

## 11. Công thức chọn phép tổng hợp theo mục tiêu

Một số quy tắc thực dụng:

| Loại dữ liệu/câu hỏi | Grain trước | Grain sau | Phép hợp lý | Điều cần bảo vệ |
| --- | --- | --- | --- | --- |
| Có ít nhất một hành động | Event | Phiên | `MAX(success_flag)` | Không biến dữ liệu chưa nạp thành 0 |
| Có ít nhất một phiên thành công | Phiên | Người-tháng | `MAX(converted_session)` | Mọi phiên hợp lệ của người đều được xét |
| Tổng số giao dịch | Giao dịch | Người-tháng | `COUNT(DISTINCT transaction_id)` | ID trùng/thu hồi, trạng thái đủ điều kiện |
| Giá trị đơn | Dòng đơn | Đơn | `SUM(line_amount)` | Không nhân bản qua join, đúng đơn vị tiền |
| Giá trị đơn theo người | Đơn | Người-tháng | `SUM(order_amount)` | Mỗi đơn đúng một lần, kỳ theo ngày nào |
| Số người duy nhất | Phiên | Kênh-tháng | `COUNT(DISTINCT user_id)` | Người có thể thuộc nhiều kênh |
| Điểm số đầu tiên | Giao dịch | Người | `FIRST` sau khi **sắp theo timestamp + tie-break** | Không coi thứ tự hiện tại của DataFrame là thời gian |
| Thời gian hoạt động dài nhất | Phiên | Người-tháng | `MAX(duration)` | Đơn vị thời gian và các phiên lỗi |
| Trung vị số tiền đơn | Đơn | Phân khúc | `MEDIAN`/`quantile(0.5)` | Không lấy trung vị các trung vị để có trung vị toàn bộ |
| Tỷ lệ chuyển đổi tổng | Kênh-tháng | Tháng | `SUM(N)/SUM(D)` | Tử và mẫu cùng định nghĩa, không trung bình % |

**Một lưu ý về `COUNT(DISTINCT)`:** nó thường loại giá trị `NULL`. Nếu `user_id` bị thiếu, cần báo **số dòng thiếu ID** riêng. Không nên tự coi mọi giá trị `NULL` là một người duy nhất, cũng không nên gắn tất cả vào một người `"unknown"` rồi kết luận số người khớp thực tế.

## 12. Từ định nghĩa kỳ đến dữ liệu đúng thời gian

Mỗi KPI phải chốt **sự kiện nào quyết định kỳ**:

- **Phiên theo ngày bắt đầu:** `session_started_at`.
- **Yêu cầu theo ngày gửi:** `request_submitted_at`.
- **Thanh toán theo ngày thu thành công:** `captured_at`.
- **Cohort người đăng ký:** `registered_at`, rồi theo dõi hành động trong cửa sổ tiếp theo.

Với tháng 11/2026 UTC, dùng **khoảng nửa mở**:

~~~sql
WHERE ts >= TIMESTAMPTZ '2026-11-01 00:00:00+00'
  AND ts <  TIMESTAMPTZ '2026-12-01 00:00:00+00'
~~~

Không dùng `BETWEEN` với `end` bằng đúng đầu tháng sau nếu không muốn một dòng tại `2026-12-01 00:00` xuất hiện ở **cả hai kỳ**. Khi báo cáo theo **múi giờ Việt Nam (UTC+07)**, đổi đúng mốc đầu/cuối kỳ sang UTC tương ứng trước khi lọc, không chỉ thay nhãn ngày sau khi tổng hợp.

### 12.1. “Không có sự kiện” chưa chắc là “không chuyển đổi”

Nếu nguồn sự kiện bị mất một ngày, cờ `MAX(CASE WHEN success THEN 1 ELSE 0 END)` vẫn có thể trả 0 cho các phiên trong ngày ấy. Đó là **0 do không thấy sự kiện trong dữ liệu đang có**, chưa chắc là **0 chuyển đổi thực tế**.

Để công bố KPI, cần ghi lại:

1. **Event time**: sự kiện xảy ra khi nào.
2. **Ingestion time**: đến kho dữ liệu khi nào.
3. **Watermark/as-of**: đến mốc nào được coi là đã nhận đầy đủ các event.
4. **Cửa sổ chuyển đổi**: chuyển đổi phải xảy ra trong phiên, 24 giờ, hay 7 ngày?
5. **Chính sách backfill/restatement**: khi event cũ đến muộn, KPI đã phát hành có được tính lại không?

Đối với KPI chuyển đổi trong 7 ngày kể từ đăng ký, người mới đăng ký hôm qua **chưa hoàn thành cửa sổ quan sát**; không thể coi là “không chuyển đổi trong 7 ngày” chỉ vì hiện chưa có event.

## 13. Đối soát: kiểm chứng bảng sau biến đổi

Đối soát nên thực hiện ở **ba cấp**: nguồn, trung gian và kết quả.

### 13.1. Các bất biến trong ví dụ

| Kiểm tra | Kết quả mong đợi | Ý nghĩa |
| --- | ---: | --- |
| `sessions` gốc | 9 dòng, 9 `session_id` | Không trùng khóa phiên |
| `events` gốc | 12 dòng, 12 `event_id` | Không trùng khóa sự kiện |
| Phiên không đủ điều kiện | 1 (`s09`) | Không vào tử hoặc mẫu |
| Phiên đủ điều kiện | **8** | Mẫu số KPI phiên |
| Event thành công thuộc phiên hợp lệ | **5** | Có thể nhiều sự kiện trên một phiên |
| Phiên có ≥1 thành công | **3** | `s01, s05, s08` |
| Người có ≥1 phiên hợp lệ | **5** | Mẫu số KPI người |
| Người có ≥1 phiên thành công | **3** | `u01, u03, u05` |
| Tổng người theo first_channel | **2+2+1=5** | Không đếm chồng người giữa kênh |
| Tổng người chuyển đổi theo kênh | **2+0+1=3** | Không đếm chồng tử số |
| Tỷ lệ phiên | **3/8 = 37,5%** | Grain phiên |
| Tỷ lệ người | **3/5 = 60%** | Grain người |

### 13.2. Kiểm tra định danh và cardinality

Trong pandas:

~~~python
# Dùng tiếp các DataFrame từ ví dụ mục 6.
assert sessions["session_id"].is_unique
assert events["event_id"].is_unique
assert session_grain["session_id"].is_unique
assert user_month["user_id"].is_unique

# Một user có thể nhiều session, nhưng mỗi session chỉ có một user.
assert not sessions["session_id"].duplicated().any()

# Toàn bộ người trong bảng user_month đều có ít nhất một phiên hợp lệ.
assert user_month["eligible_sessions"].ge(1).all()

# Tổng số phiên theo người phải khớp tập phiên hợp lệ.
assert int(user_month["eligible_sessions"].sum()) == len(eligible)
~~~

**Không dùng duy nhất `COUNT(DISTINCT user_id)` làm “giấy chứng nhận” chất lượng.** Nếu hai ID đại diện cùng một người hoặc một phiên bị gán nhầm user, đếm distinct vẫn chạy đúng cú pháp nhưng định nghĩa **người** có thể sai. Cần xác minh logic nhận diện danh tính và độ phủ nguồn trước khi diễn giải.

### 13.3. Kiểm tra sự phân nhóm

Mỗi người thuộc **một và chỉ một** first_channel trong tháng theo quy tắc đã chốt; vì vậy:

\[
\sum_{c}\text{eligible\_users}_{c}
=\text{unique eligible users},
\quad
\sum_{c}\text{converting\_users}_{c}
=\text{unique converting users}.
\]

Nếu tổng theo kênh lớn hơn số người duy nhất, có thể một người được gán **nhiều kênh**; điều này có thể hợp lệ với báo cáo multi-touch nhưng **không** hợp lệ với KPI first-channel độc quyền trong bài. Nếu tổng thấp hơn, có thể nhóm kênh `NULL` bị `groupby` mặc định bỏ qua hoặc phép `INNER JOIN` đã loại người thiếu thuộc tính.

Vì pandas `groupby("channel")` mặc định có thể bỏ qua nhóm có khóa `NA`, ví dụ chủ động dùng `dropna=False` trong báo cáo kênh. Với sản phẩm thật cần trạng thái **UNKNOWN_CHANNEL** và kiểm tra nguồn; không dùng `fillna("organic")` chỉ để tổng đủ.

## 14. Phân biệt ba kiểu phép biến đổi: lọc, nối, tổng hợp

Ba thao tác có tác động khác nhau lên số dòng:

| Thao tác | Mục đích | Số dòng có thể thay đổi thế nào? | Câu hỏi kiểm tra |
| --- | --- | --- | --- |
| **Lọc (`filter`)** | Chọn dân số đúng nghiệp vụ | Thường giảm | Dòng bị loại có đúng điều kiện và được đếm trong log không? |
| **Nối (`join/merge`)** | Bổ sung thuộc tính hoặc ghép quan hệ | Có thể giữ, giảm hoặc tăng | Quan hệ khóa là một-một, một-nhiều hay nhiều-nhiều? |
| **Tổng hợp (`groupby/agg`)** | Đổi grain từ chi tiết lên tổng hợp | Thường giảm số dòng | Mỗi nhóm đầu ra đại diện đúng một thực thể/chìa khóa không? |

Không được đánh đồng **số dòng giảm** với mất dữ liệu. Nếu đổi 12 event thành 8 phiên đủ điều kiện rồi thành 5 người, số hàng giảm **theo chủ đích**. Điều cần bảo toàn là **đối tượng và các thước đo tương ứng**, không phải giữ nguyên số hàng ở mọi bước.

Ngược lại, nếu sau `LEFT JOIN` với bảng lookup một-một mà số hàng tăng từ 8 lên 11, cần điều tra **khóa không duy nhất ở phía phải**. Nếu số hàng giữ nguyên nhưng gán thuộc tính sai do khóa rỗng khớp nhau trong pandas, vẫn có lỗi ngữ nghĩa. Vì vậy đối soát **số dòng và ý nghĩa** song hành.

### 14.1. Không tổng hợp quá sớm

Nếu chỉ giữ tổng `COUNT(*)` event theo tháng, bạn không thể biết:

- Những event nào thuộc cùng phiên/người.
- Sự kiện nào là chuyển đổi thành công.
- Một người đã truy cập nhiều kênh hay chưa.
- Những phiên nào đủ điều kiện và thời điểm đầu tiên của người ấy.

Tổng hợp **làm mất chiều chi tiết**. Chỉ thực hiện sau khi đã tính các cờ/thuộc tính cần cho bước tiếp theo và ghi rõ grain, hoặc giữ một bảng chi tiết riêng phục vụ đối soát. **Tổng hợp là biến đổi có chủ đích, không phải cách xóa bớt dữ liệu để tính nhanh.**

### 14.2. Không đẩy dữ liệu về grain quá mịn để trả lời câu hỏi cấp cao

Nếu câu hỏi là “mỗi người có chuyển đổi trong tháng không?”, đầu ra chỉ cần **một dòng người-tháng**. Giữ một dòng sự kiện rồi gắn cột `converted_user` lặp lại trên mọi event có thể hữu ích cho một phân tích chi tiết, nhưng **không được `SUM(converted_user)` trên các event** để ra số người chuyển đổi. Cờ người bị lặp lại theo số event của người đó.

## 15. Những tình huống làm grain thay đổi mà người phân tích dễ bỏ sót

### 15.1. Một đơn có nhiều dòng sản phẩm

`COUNT(*)` bảng `order_lines` đếm dòng hàng; muốn số **đơn** phải đếm `order_id` duy nhất, sau khi xác minh khóa/điều kiện. Muốn giá trị **đơn**, tổng hợp các dòng hàng về `order_id` rồi mới tính theo khách. Không lấy `COUNT(*)` dòng hàng làm số đơn.

### 15.2. Một yêu cầu được thanh toán nhiều lần

Nếu yêu cầu được chia thanh toán thành hai giao dịch hợp lệ, số giao dịch captured **có thể lớn hơn** số yêu cầu được thanh toán. Trước khi đối soát tiền, ghi rõ cần **giá trị gộp yêu cầu**, **tiền đã thu** hay **tiền sau hoàn**; không dùng tổng tiền ba nguồn thay thế nhau. Tổng hợp giao dịch theo `request_id` trước khi nối bảng yêu cầu.

### 15.3. Một người thuộc nhiều nhóm trong thời gian

Người có thể chuyển từ phân khúc `new` sang `returning` giữa các tháng, hoặc đổi kênh giữa các phiên. Một thuộc tính như `user_segment` có thể cần grain **`(user_id, report_month)`**, thay vì một nhãn “hiện tại” trong bảng người dùng gắn lại cho mọi tháng lịch sử.

### 15.4. Một phiên có nhiều người hoặc một ID đại diện nhiều người

Thiết bị dùng chung, phiên đăng nhập thay đổi tài khoản, cookie không ổn định hoặc thuật toán gộp danh tính có thể khiến quan hệ session–user **không còn nhiều-một**. Không được tự chọn “user_id đầu tiên” bằng `drop_duplicates` rồi gọi là đúng. Phải có quy tắc nghiệp vụ và kiểm tra nguồn để tách, gắn trạng thái chưa rõ hoặc xây grain mới.

### 15.5. Cột tiền là số thực hoặc lẫn đơn vị tiền tệ

Khi tổng hợp tiền, nên dùng **số nguyên đơn vị nhỏ nhất** hoặc kiểu số thập phân thích hợp thay vì dùng `float` làm căn cứ nghiệm thu chênh lệch chính xác. Không cộng tiền VND và USD nếu chưa có quy tắc quy đổi theo mốc đã chọn; không so giá trị trước và sau khi làm tròn từng dòng nếu chính sách làm tròn khác nhau.

## 16. Grain trong kiểm định, A/B test và dự báo

### 16.1. A/B test: đơn vị phân nhóm phải tương thích đơn vị phân tích

Nếu thử nghiệm phân nhóm **theo người dùng**, một người có 20 phiên và một người có 1 phiên **không nên trở thành 20 và 1 đơn vị độc lập** khi kiểm định kết quả **theo người**. Cần tính một hàng mỗi người theo cửa sổ thử nghiệm (ví dụ `converted_user` hoặc doanh thu/người), giữ đúng biến group đã được gán từ trước.

Nếu randomization theo phiên hoặc cụm, đơn vị phân tích và cách ước lượng sai số cần phù hợp thiết kế. Tổng hợp dữ liệu đúng grain là điều kiện cần, nhưng **không tự sửa** sự phụ thuộc giữa quan sát, nhiễu, data leakage hay vi phạm giả định thử nghiệm.

### 16.2. Dự báo: chọn hạt dữ liệu phù hợp chân trời dự báo

Nếu dự báo **số yêu cầu mỗi ngày** trong tháng sau, đầu ra training có thể là **một dòng mỗi ngày** (hoặc ngày × thị trường) với tổng số yêu cầu đúng định nghĩa. Không dùng một dòng event đơn lẻ rồi gán nhãn tổng yêu cầu của ngày cho từng event và coi đó là các mẫu độc lập.

Cũng cần phân biệt **ngày xảy ra sự kiện** với **ngày hệ thống nạp**, bảo đảm không dùng các biến chỉ biết sau thời điểm dự báo. Các ngày thiếu hoàn toàn trong nguồn không được tùy tiện điền 0 khi chưa xác minh là thật sự không phát sinh hoạt động.

### 16.3. Phân khúc: một người, một phiên hay một đơn?

“Giá trị đơn trung bình theo phân khúc khách hàng” cần xác định mẫu số là **đơn**, **người có đơn** hay **mọi người trong phân khúc**. Ví dụ:

\[
\text{Average order value}
=\frac{\text{Tổng giá trị đơn hợp lệ}}{\text{Số đơn hợp lệ}},
\]

còn:

\[
\text{Gross value per active user}
=\frac{\text{Tổng giá trị đơn hợp lệ}}{\text{Số người có đơn hợp lệ}}.
\]

Hai chỉ số khác nhau về **grain mẫu số**, có thể dẫn đến kết luận kinh doanh khác nhau; không nên gọi chung là “giá trị trung bình”.

## 17. Quy trình thực hành khi gặp một câu hỏi mới

| Bước | Hành động | Bằng chứng đầu ra |
| --- | --- | --- |
| **1. Viết lại câu hỏi** | Xác định hành động/biến kết quả và quyết định cần hỗ trợ | Câu hỏi có đối tượng, kỳ và quy tắc rõ |
| **2. Chốt grain** | Mỗi hàng đầu ra là ai/cái gì? Khóa nào duy nhất? | Ví dụ `(user_id, month)` |
| **3. Chốt dân số** | Điều kiện đủ tiêu chuẩn, loại bot/test, thời gian, timezone | Bộ lọc và mẫu số định nghĩa được |
| **4. Kiểm tra nguồn** | ID duy nhất, null, kiểu, mốc nạp, trùng event | Bảng kiểm tra chất lượng |
| **5. Tạo biến trung gian** | Cờ thành công ở event → phiên; tổng tiền ở dòng → đơn | Bảng trung gian đúng grain |
| **6. Chọn nhóm độc quyền** | Kênh đầu, nhóm trạng thái, cohort có quy tắc tie-break | Mỗi thực thể được gán nhất quán |
| **7. Tổng hợp ở grain đích** | `groupby/agg`, `GROUP BY`, `COUNT DISTINCT` đúng ý nghĩa | Bảng đã đổi grain, khóa duy nhất |
| **8. Ghép có kiểm soát** | Pre-aggregate con; validate cardinality, xử lý null | Không có fan-out/mồ côi bất ngờ |
| **9. Đối soát** | Tổng số, tổng tiền, số ngoại lệ, tỷ lệ trên đúng mẫu số | Kết quả và log kiểm tra |
| **10. Công bố** | Ghi grain, kỳ, định nghĩa, trạng thái nguồn, giới hạn | KPI có thể diễn giải và tái lập |

Nếu một nguồn thiếu dữ liệu làm không thể xác minh KPI, nên báo **giới hạn và phần chưa đủ điều kiện**, không “chỉnh” kết quả bằng cách xóa nhóm lỗi hay tự thay giá trị thiếu thành 0.

## 18. Bài tập thực hành

Tất cả bài tập dưới đây dùng **đúng 9 phiên và 12 event của mục 3**, trừ khi đề nói rõ đây là tình huống thay đổi. Hãy giải trước khi mở đáp án.

### Bài 1 — Tính cùng một hiện tượng ở ba grain

Tính (a) tổng event thành công nếu chưa lọc phiên, (b) tổng event thành công trên phiên hợp lệ, (c) số phiên hợp lệ chuyển đổi, (d) số người đủ điều kiện và số người chuyển đổi, (e) tỷ lệ phiên và tỷ lệ người. Giải thích vì sao không thể dùng (b) làm tử số cho tỷ lệ người.

### Bài 2 — Một người truy cập hai kênh

`u01` có phiên `s01` từ organic rồi `s02` từ paid. Nếu báo cáo “số người hoạt động theo từng kênh đã truy cập” có được cộng tổng số người ở các kênh để ra **người duy nhất** không? Trong quy tắc first-channel của bài, `u01` thuộc kênh nào và vì sao?

### Bài 3 — Phép nối event làm tăng số hàng

Nếu nối trực tiếp toàn bộ **8 phiên hợp lệ** với event qua `session_id`, trong bộ dữ liệu này có bao nhiêu dòng kết quả? Vì sao `COUNT(*)` trên kết quả nối không phải số phiên? Hãy nêu ít nhất **hai** cách tính đúng số phiên và một cách tính cờ `converted_session`.

### Bài 4 — Tỷ lệ trung bình không trọng số

Theo first-channel, organic có 2/2 người chuyển đổi, paid 0/2, referral 1/1. Tính (a) trung bình giản đơn ba tỷ lệ, (b) tỷ lệ chung trên 5 người. Kết quả nào đúng khi câu hỏi là “tỷ lệ người chuyển đổi toàn bộ tháng”?

### Bài 5 — Tổng hợp quá sớm

Một người dùng `drop_duplicates("user_id", keep="first")` trên bảng phiên sau khi sắp theo thời gian, rồi dùng chỉ phiên đã giữ để tính `converted_user`. Khách nào trong dữ liệu mẫu có thể bị đánh dấu sai? Phép tổng hợp đúng phải làm thế nào?

### Bài 6 — JOIN hai bảng con

Một yêu cầu có 2 dòng dịch vụ và 3 giao dịch thanh toán. Nối trực tiếp cả hai bảng con với yêu cầu tạo bao nhiêu dòng? Vì sao `SUM(DISTINCT amount)` không phải giải pháp tổng quát? Hãy phác thảo cách tổng hợp trước khi nối.

### Bài 7 — Sự kiện đến muộn

Giả sử `e07` của phiên `s05` chưa được nạp vào kho khi báo cáo chạy. Nếu các event khác đã đủ như ví dụ, hệ thống có thể cho `u03` là người không chuyển đổi. Có thể kết luận tỷ lệ chuyển đổi thật tháng 11 là bao nhiêu ngay tại thời điểm này? Nêu các cột/trạng thái cần thêm để báo cáo có trách nhiệm.

### Bài 8 — Chọn mẫu số đúng

Câu hỏi A: “Mỗi **phiên** có bao nhiêu phần trăm gửi liên hệ thành công?” Câu hỏi B: “Mỗi **người dùng** có bao nhiêu phần trăm từng gửi liên hệ thành công trong tháng?” Câu hỏi C: “Trung bình **số lần gửi liên hệ thành công mỗi người** là bao nhiêu?”. Viết tử số, mẫu số đúng cho từng câu; nêu tại sao C không phải một tỷ lệ chuyển đổi nhị phân.

<details>
<summary>Đáp án và giải thích</summary>

**Bài 1:** (a) **6 event** thành công, gồm một event thuộc phiên không hợp lệ `s09`. (b) **5 event** thành công thuộc 8 phiên hợp lệ. (c) **3 phiên**: `s01, s05, s08`. (d) **5 người** đủ điều kiện `{u01,u02,u03,u04,u05}`; **3 người** chuyển đổi `{u01,u03,u05}`. (e) Tỷ lệ phiên **3/8 = 37,5%**, tỷ lệ người **3/5 = 60%**. Năm event thành công không đại diện năm người; `s01` và `s08` mỗi phiên có hai event thành công.

**Bài 2:** Không được cộng số người theo mọi kênh để suy ra tổng người duy nhất nếu có người đi qua nhiều kênh. Theo quy tắc first-channel ở bài, `u01` thuộc **organic** vì `s01` là phiên hợp lệ đầu tiên trong kỳ; `s02` ở paid không đổi nhãn.

**Bài 3:** Có **11 dòng** sau nối trực tiếp ở 8 phiên hợp lệ vì `s01` có 3 event và `s08` có 2 event, các phiên còn lại một. `COUNT(*)` đếm dòng sau nối, không phải 8 phiên. Có thể đếm từ bảng `eligible_sessions` gốc hoặc `COUNT(DISTINCT session_id)` trên kết quả nối sau khi xác minh ID; cờ `converted_session` tạo bằng `MAX(CASE WHEN event_name='contact_submitted' AND success=1 THEN 1 ELSE 0 END)` trên từng phiên.

**Bài 4:** Trung bình giản đơn **(100%+0%+100%)/3 ≈ 66,67%**, tỷ lệ trên toàn bộ người **(2+0+1)/(2+2+1)=3/5=60%**. Đúng cho câu hỏi toàn bộ người là **60%**; trung bình giản đơn là một đại lượng khác với trọng số kênh bằng nhau.

**Bài 5:** `u03` có phiên đầu `s04` không chuyển đổi, nhưng phiên sau `s05` chuyển đổi. Nếu chỉ giữ phiên đầu trước khi tính cờ sẽ kết luận sai `converted_user=0`. Cần tính `MAX(converted_session)` trên **tất cả phiên hợp lệ của người**; việc chọn first_channel là phép biến đổi khác, có thể thực hiện song song rồi nối ở grain người.

**Bài 6:** Hai dòng dịch vụ × ba giao dịch thanh toán = **6 dòng** cho yêu cầu đó. `SUM(DISTINCT amount)` có thể loại hai khoản tiền hợp lệ cùng giá trị và không sửa được quan hệ. Cần `GROUP BY request_id` riêng ở bảng dòng dịch vụ và thanh toán (sau lọc trạng thái phù hợp), rồi `LEFT JOIN` các bảng tổng hợp một dòng/yêu cầu vào bảng cha duy nhất.

**Bài 7:** Không thể khẳng định KPI thật đã hoàn chỉnh nếu nguồn event chưa đầy đủ. `u03` bị sai cờ, khiến số người chuyển đổi tạm tính có thể là **2/5 = 40%** thay vì **3/5 = 60%** của dữ liệu đầy đủ. Cần theo dõi `event_time`, `ingestion_time`, `watermark/as_of`, trạng thái partition và quy tắc backfill; gắn nhãn **provisional/incomplete** hoặc hoãn nghiệm thu.

**Bài 8:** A: tử **số phiên hợp lệ có ≥1 event thành công**, mẫu **số phiên hợp lệ**. B: tử **số người có ≥1 phiên hợp lệ thành công**, mẫu **số người có ≥1 phiên hợp lệ**. C: tử **tổng số event contact_submitted thành công trong các phiên hợp lệ** (sau xử lý event trùng thực sự), mẫu **số người có ≥1 phiên hợp lệ**; trong ví dụ là **5/5 = 1 lần/người**. Chỉ số C có thể lớn hơn 1 và không phải tỷ lệ nhị phân bị chặn ở 100%.

</details>

## 19. Checklist áp dụng vào công việc

- [ ] Tôi biết câu hỏi muốn đo **người, phiên, yêu cầu, đơn hay ngày**, không chỉ biết tên bảng đầu vào.
- [ ] Tôi đã ghi rõ **khóa duy nhất của mỗi grain** và xác minh ID trùng/null.
- [ ] Tôi đã định nghĩa **population đủ điều kiện**, trạng thái, cửa sổ thời gian, múi giờ và mốc chốt dữ liệu.
- [ ] Tôi đã bảo đảm **tập mẫu số bao gồm cả trường hợp không chuyển đổi**; không tạo mẫu số từ riêng event thành công.
- [ ] Khi chuyển “ít nhất một” thành cờ, tôi dùng **`MAX`/`any` trên đúng nhóm**, không dùng `SUM` làm số thực thể.
- [ ] Tôi tính đầy đủ hành vi người dùng **trước** khi chọn một phiên/kênh đại diện.
- [ ] Tôi tổng hợp các bảng con về đúng khóa cha trước `JOIN` và kiểm tra cardinality bằng `validate`/SQL.
- [ ] Tôi không dùng `drop_duplicates` hoặc `SUM(DISTINCT amount)` để che lỗi grain khi có nhiều giao dịch hợp lệ.
- [ ] Tôi không gộp nhóm/kênh nhiều-nhiều rồi cộng số người như thể các nhóm loại trừ nhau.
- [ ] Tôi tính tỷ lệ chung bằng **tổng tử số/tổng mẫu số**, không lấy trung bình giản đơn các phần trăm.
- [ ] Tôi phân biệt **0 thật, mẫu số bằng 0, dữ liệu thiếu và dữ liệu đến muộn**.
- [ ] Tôi đã đối soát **số dòng, số ID duy nhất, số chuyển đổi, tổng tiền và số ngoại lệ** ở từng bước.
- [ ] Khi thử nghiệm hoặc dự báo, tôi chọn đúng **đơn vị phân tích, tập thời gian quan sát và thông tin có sẵn tại thời điểm đo**.
- [ ] Tôi lưu **định nghĩa KPI, phiên bản truy vấn/mã, thời điểm snapshot và giới hạn** cùng bảng báo cáo.

## 20. Ghi nhớ

**Grain là một phần của câu hỏi, không chỉ là đặc điểm kỹ thuật của bảng dữ liệu.** Một sự kiện không phải một phiên, một phiên không phải một người, một dòng hàng không phải một đơn. `GROUP BY` chỉ có ý nghĩa đúng khi bạn biết **mỗi dòng đầu ra đại diện cho điều gì** và **phép tổng hợp có bảo toàn ý nghĩa nghiệp vụ hay không**.

Trong ví dụ, cùng bộ dữ liệu cho **5 sự kiện thành công ở phiên hợp lệ**, **3/8 phiên chuyển đổi = 37,5%** và **3/5 người chuyển đổi = 60%**. Các con số đều có thể đúng khi được gắn với **grain và mẫu số của chúng**. Muốn đưa ra khuyến nghị có căn cứ, hãy luôn thực hiện theo thứ tự: **chốt đơn vị quan sát → xây tập đủ điều kiện → tạo cờ/giá trị đúng grain trung gian → tổng hợp về grain đích → gán nhóm nhất quán → đối soát → diễn giải giới hạn**.
