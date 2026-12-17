# Thử công thức và mã AI với giá trị thiếu, ngày biên và kiểu dữ liệu bất thường

Một công thức do AI đề xuất có thể chạy trơn tru trên vài dòng dữ liệu mẫu nhưng cho kết quả sai khi gặp ô trống, ngày đúng ranh giới, timestamp không có múi giờ hoặc một giá trị số được lưu dưới dạng chuỗi. Những lỗi này nguy hiểm vì kết quả vẫn có vẻ hợp lý: tỷ lệ chuyển đổi không âm, tổng doanh thu vẫn có số, biểu đồ vẫn hiện và notebook vẫn chạy hết.

Cách dùng AI có trách nhiệm trong phân tích dữ liệu là xem đầu ra do AI tạo như **một bản nháp cần được kiểm chứng**. Người phân tích phải cung cấp định nghĩa metric, hợp đồng dữ liệu, ví dụ biên và kết quả kỳ vọng; sau đó kiểm tra công thức/mã bằng các trường hợp có thể làm lộ lỗi. Một ví dụ “đẹp” không đủ chứng minh công thức đúng.

Bài **“Thử công thức và mã AI với giá trị thiếu, ngày biên và kiểu dữ liệu bất thường”** thuộc chương **Phân tích có AI hỗ trợ**, module **DATA_ANALYTICS**. Module chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu; dùng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo, từ đó đưa ra khuyến nghị có căn cứ.

> **Toàn bộ tên trường, dữ liệu, ngày tháng, số lượng và kết quả trong bài là dữ liệu tổng hợp để học tập; không phải dữ liệu của Rental App hoặc doanh nghiệp thật.** Các đoạn Python, SQL và công thức bảng tính là ví dụ tham khảo, chưa được thực thi trong lượt soạn bài. Không đưa dữ liệu cá nhân, thông tin khách hàng, token, credential hoặc dữ liệu nội bộ nhạy cảm vào prompt AI công cộng. Bài được soạn cho bước Knowledge; kiểm tra học thuật và chạy mã thuộc bước tiếp theo.

## 1. Mục tiêu học tập

Sau bài, người học có thể:

1. Giải thích vì sao công thức và mã do AI tạo cần được kiểm thử trước khi dùng trong báo cáo.
2. Chuyển câu hỏi kinh doanh thành metric contract có numerator, denominator, grain, timezone và cửa sổ quan sát.
3. Xác định cách xử lý giá trị thiếu, sai định dạng, ngày không hợp lệ và timestamp không có timezone.
4. Phân biệt cửa sổ thời gian nửa mở \([start,end)\) với cửa sổ đóng ở cả hai đầu.
5. Xử lý ngày bắt đầu, ngày kết thúc, đúng thời điểm biên và event đến muộn.
6. Phát hiện kiểu dữ liệu bất thường như số lưu dạng chuỗi, boolean, chuỗi tiền tệ và giá trị âm.
7. Viết hàm parse có quy tắc rõ, giữ lại cờ lỗi thay vì âm thầm sửa dữ liệu.
8. Tạo test fixture nhỏ có kết quả kỳ vọng để kiểm tra mã AI.
9. Dùng assertion, unit test và kiểm tra bất biến để bắt lỗi logic.
10. Đối chiếu cùng một metric bằng Python, SQL và bảng tính.
11. Phát hiện duplicate, fanout, denominator bằng 0 và dữ liệu chưa đủ maturity.
12. Yêu cầu AI giải thích giả định, nêu edge cases và đề xuất test có thể bác bỏ lời giải.
13. Đánh giá khác biệt giữa “code chạy được” và “code tính đúng metric”.
14. Lưu prompt, phiên bản mã, dữ liệu kiểm thử và kết quả test để có thể tái lập.
15. Bảo vệ dữ liệu nhạy cảm khi dùng AI hỗ trợ phân tích.
16. Biết khi nào phải dừng, yêu cầu review hoặc đưa trường hợp chưa rõ cho data owner.

## 2. Nguyên tắc: AI tạo bản nháp, test xác nhận hành vi

Một đoạn mã do AI tạo có thể sai theo nhiều cách:

- **Sai định nghĩa:** tính booking confirmed trên số booking thay vì số request đủ điều kiện.
- **Sai mẫu số:** loại các request không có booking khỏi denominator, khiến conversion bị thổi phồng.
- **Sai thời gian:** dùng điều kiện nhỏ hơn hoặc bằng end_date trong khi contract quy định end exclusive.
- **Sai timezone:** so sánh timestamp UTC với timestamp local hoặc coi thời gian không timezone là UTC.
- **Sai kiểu:** cộng chuỗi tiền tệ, coi True là số 1, hoặc chuyển unknown thành 0.
- **Sai grain:** join event table làm một request xuất hiện nhiều lần.
- **Sai xử lý thiếu:** fill missing bằng 0 cho cả timestamp, amount và category dù ý nghĩa khác nhau.
- **Sai diễn giải:** coi missing là không xảy ra, trong khi dữ liệu chưa đến hoặc chưa được ghi nhận.

Vì vậy, không chỉ hỏi AI “hãy viết code tính conversion”. Hãy đưa **định nghĩa, schema, quy tắc dữ liệu, ví dụ biên và kết quả mong đợi**, rồi yêu cầu AI tạo mã cùng test.

### 2.1. Bốn lớp kiểm chứng

| Lớp | Câu hỏi | Ví dụ kiểm tra |
| --- | --- | --- |
| **Syntax** | Mã có parse/chạy được không? | Import, compile, lint |
| **Type/schema** | Kiểu và cột có đúng hợp đồng không? | Timestamp, numeric, key |
| **Logic** | Mã có thực hiện đúng định nghĩa không? | End exclusive, 7-day window |
| **Decision meaning** | Kết quả có thể dùng để kết luận gì? | Denominator, maturity, uncertainty |

Một bài test syntax PASS không chứng minh logic đúng. Một test logic PASS trên fixture cũng không chứng minh dữ liệu production sạch hoặc metric đã được business owner phê duyệt.

### 2.2. Đặt quy tắc trước khi viết mã

Trong bài thực hành, ta dùng metric:

\[
ConversionRate_{7d}
=\frac{\text{số request có booking confirmed trong 7 ngày}}
{\text{số request đủ điều kiện}}.
\]

Metric contract:

| Thành phần | Quy tắc |
| --- | --- |
| Grain | Một dòng/request canonical |
| Khóa | request_id không rỗng, duy nhất |
| Cohort | created_at thuộc tháng 11/2026 UTC |
| Cohort window | \([2026\text{-}11\text{-}01T00{:}00Z,\ 2026\text{-}12\text{-}01T00{:}00Z)\) |
| Eligible | created_at parse được, có timezone, nằm trong cohort window |
| Conversion | Status confirmed và confirmed_at thuộc \([created_at,\ created_at+7\ ngày)\) |
| Đúng thời điểm bắt đầu | Được tính |
| Đúng thời điểm kết thúc cohort | Không được tính |
| Đúng thời điểm created_at + 7 ngày | Không được tính |
| Missing/invalid created_at | Không vào denominator; phải báo riêng |
| Missing/invalid confirmed_at | Không convert; phải phân loại chất lượng |
| confirmed_at < created_at | Không convert; đánh dấu temporal anomaly |
| Duplicate request ID | Dừng hoặc canonicalize theo quy tắc được phê duyệt |

Dùng cửa sổ nửa mở \([start,end)\) để hai kỳ liền nhau không đếm trùng thời điểm biên. Dùng cửa sổ outcome \([created_at, created_at+7 ngày)\) để booking đúng tại mốc 7 ngày được xem là ngoài cửa sổ.

**Đây là quy tắc của bài tập**, không phải quy tắc bắt buộc cho mọi sản phẩm. Metric thực tế có thể định nghĩa khác; điều quan trọng là phải chốt contract trước khi nhờ AI viết công thức.

## 3. Test fixture: cố ý đưa dữ liệu khó vào

Ta tạo 12 request tổng hợp. Fixture có ngày biên, timestamp lệch múi giờ, timestamp thiếu timezone, giá trị ngày không hợp lệ, event đến trước request, giá trị thiếu và amount không đúng kiểu.

| ID | created_at | confirmed_at | Status | Amount thô | Tình huống |
| --- | --- | --- | --- | ---: | --- |
| R001 | 2026-11-01T00:00:00Z | 2026-11-01T12:00:00Z | confirmed | 1200000 | Đúng đầu cohort |
| R002 | 2026-11-01T23:59:59Z | 2026-11-08T23:59:59Z | confirmed | 850000 | Đúng biên 7 ngày |
| R003 | 2026-11-02T00:00:00Z | 2026-11-01T23:00:00Z | confirmed | -50000 | Event trước request, amount âm |
| R004 | 2026-11-30T23:59:59Z | 2026-12-01T00:00:00Z | CONFIRMED | 2500000 | Cuối cohort, booking sang tháng sau |
| R005 | 2026-12-01T00:00:00Z | 2026-12-02T00:00:00Z | confirmed | 300000 | Đúng end cohort, phải loại |
| R006 | null | 2026-11-20T00:00:00Z | confirmed | null | Thiếu created_at |
| R007 | not-a-date | 2026-11-21T00:00:00Z | confirmed | unknown | Ngày sai định dạng |
| R008 | 2026-11-15T12:00:00+07:00 | 2026-11-22T04:59:59Z | confirmed | 1,200,000 | Timestamp có offset; gần biên 7 ngày |
| R009 | 2026-11-20T10:00:00Z | null | pending | null | Thiếu event xác nhận |
| R010 | 2026-11-20 10:00:00 | 2026-11-21T10:00:00Z | confirmed | true | Timestamp không timezone, boolean amount |
| R011 | 2026-02-30T10:00:00Z | 2026-11-22T10:00:00Z | confirmed | 450000 | Ngày lịch không tồn tại |
| R012 | 2026-11-30T00:00:00Z | 2026-12-07T00:00:00Z | confirmed | 450000 | Đúng mốc 7 ngày |

Kết quả mong đợi của fixture theo contract:

- 12 dòng thô.
- 7 request có created_at hợp lệ, có timezone và thuộc cohort tháng 11.
- 5 dòng không vào denominator: R005, R006, R007, R010, R011.
- 3 request convert: R001, R004, R008.
- R002 và R012 ở đúng mốc kết thúc 7 ngày nên không convert.
- R003 có confirmed_at trước created_at, nên không convert và phải đánh dấu anomaly.
- Conversion rate: \(3/7 \approx 42{,}857\%\).

Các số này là oracle kiểm thử của fixture. Nếu thay đổi metric contract, phải tính lại expected result và ghi phiên bản mới; không sửa assertion chỉ để làm test xanh.

## 4. Dựng dữ liệu và giữ nguyên giá trị thô

### Ô 1 — Tạo fixture với kiểu dữ liệu ban đầu

~~~python
import re
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

raw = [
    {"request_id":"R001","created_at":"2026-11-01T00:00:00Z",
     "confirmed_at":"2026-11-01T12:00:00Z","status":"confirmed",
     "amount_raw":"1200000"},
    {"request_id":"R002","created_at":"2026-11-01T23:59:59Z",
     "confirmed_at":"2026-11-08T23:59:59Z","status":"confirmed",
     "amount_raw":"850000"},
    {"request_id":"R003","created_at":"2026-11-02T00:00:00Z",
     "confirmed_at":"2026-11-01T23:00:00Z","status":"confirmed",
     "amount_raw":"-50000"},
    {"request_id":"R004","created_at":"2026-11-30T23:59:59Z",
     "confirmed_at":"2026-12-01T00:00:00Z","status":"CONFIRMED",
     "amount_raw":"2500000"},
    {"request_id":"R005","created_at":"2026-12-01T00:00:00Z",
     "confirmed_at":"2026-12-02T00:00:00Z","status":"confirmed",
     "amount_raw":"300000"},
    {"request_id":"R006","created_at":None,
     "confirmed_at":"2026-11-20T00:00:00Z","status":"confirmed",
     "amount_raw":None},
    {"request_id":"R007","created_at":"not-a-date",
     "confirmed_at":"2026-11-21T00:00:00Z","status":"confirmed",
     "amount_raw":"unknown"},
    {"request_id":"R008","created_at":"2026-11-15T12:00:00+07:00",
     "confirmed_at":"2026-11-22T04:59:59Z","status":"confirmed",
     "amount_raw":"1,200,000"},
    {"request_id":"R009","created_at":"2026-11-20T10:00:00Z",
     "confirmed_at":None,"status":"pending","amount_raw":None},
    {"request_id":"R010","created_at":"2026-11-20 10:00:00",
     "confirmed_at":"2026-11-21T10:00:00Z","status":"confirmed",
     "amount_raw":True},
    {"request_id":"R011","created_at":"2026-02-30T10:00:00Z",
     "confirmed_at":"2026-11-22T10:00:00Z","status":"confirmed",
     "amount_raw":"450000"},
    {"request_id":"R012","created_at":"2026-11-30T00:00:00Z",
     "confirmed_at":"2026-12-07T00:00:00Z","status":"confirmed",
     "amount_raw":"450000"},
]

df = pd.DataFrame(raw)
assert len(df) == 12
assert df["request_id"].is_unique
print(df.dtypes)
~~~

Giữ amount_raw và timestamp gốc để có thể truy vết. Tạo cột chuẩn hóa mới thay vì ghi đè dữ liệu nguồn.

### Ô 2 — Kiểm tra schema và grain trước khi tính metric

~~~python
required = {
    "request_id",
    "created_at",
    "confirmed_at",
    "status",
    "amount_raw",
}
assert required.issubset(df.columns)

if df["request_id"].isna().any():
    raise ValueError("request_id is missing")
if df["request_id"].duplicated().any():
    raise ValueError("request_id is not unique")

assert len(df) == df["request_id"].nunique()
assert df["status"].notna().sum() == 12

print({
    "rows": len(df),
    "unique_requests": df["request_id"].nunique(),
    "missing_created_raw": int(df["created_at"].isna().sum()),
    "missing_confirmed_raw": int(df["confirmed_at"].isna().sum()),
})
~~~

Nếu dữ liệu thật có nhiều event trên mỗi request, không ép unique ngay từ đầu. Trước hết phải xác định bảng đang ở grain event hay request, sau đó canonicalize theo quy tắc nghiệp vụ.


## 5. Parse timestamp: phân biệt missing, invalid và thiếu timezone

Một lỗi AI thường gặp là gọi thẳng:

~~~python
pd.to_datetime(df["created_at"], utc=True, errors="coerce")
~~~

Cách này tiện nhưng utc=True có thể diễn giải timestamp naive như UTC. Nếu contract yêu cầu timestamp phải có timezone, R010 phải bị đánh dấu là thiếu timezone thay vì tự gán UTC.

Ta phân loại bốn trạng thái:

- **MISSING:** không có giá trị.
- **INVALID:** giá trị không parse được hoặc ngày lịch không tồn tại.
- **NAIVE_NO_TIMEZONE:** parse được nhưng không có offset/timezone.
- **VALID:** parse được và có timezone; chuẩn hóa sang UTC.

### Ô 3 — Hàm kiểm tra timestamp có timezone

~~~python
def parse_aware_utc(value):
    if pd.isna(value):
        return pd.NaT
    try:
        ts = pd.Timestamp(value)
    except (TypeError, ValueError, OverflowError):
        return pd.NaT
    if ts.tzinfo is None:
        return pd.NaT
    return ts.tz_convert("UTC")


def timestamp_quality(value):
    if pd.isna(value):
        return "MISSING"
    try:
        ts = pd.Timestamp(value)
    except (TypeError, ValueError, OverflowError):
        return "INVALID"
    if ts.tzinfo is None:
        return "NAIVE_NO_TIMEZONE"
    return "VALID"


assert timestamp_quality(None) == "MISSING"
assert timestamp_quality("not-a-date") == "INVALID"
assert timestamp_quality("2026-11-20 10:00:00") == "NAIVE_NO_TIMEZONE"
assert timestamp_quality("2026-11-01T00:00:00Z") == "VALID"
~~~

Trong một hệ thống khác, data contract có thể cho phép timestamp naive và quy định timezone mặc định. Nếu vậy phải gắn quy tắc đó vào schema và manifest; không tự suy đoán timezone từ vị trí máy chạy.

### Ô 4 — Tạo cột timestamp chuẩn và cờ chất lượng

~~~python
df["created_at_quality"] = df["created_at"].map(
    timestamp_quality
)
df["confirmed_at_quality"] = df["confirmed_at"].map(
    timestamp_quality
)
df["created_at_utc"] = df["created_at"].map(parse_aware_utc)
df["confirmed_at_utc"] = df["confirmed_at"].map(parse_aware_utc)

created_quality_counts = (
    df["created_at_quality"].value_counts().to_dict()
)
assert created_quality_counts == {
    "VALID": 8,
    "MISSING": 1,
    "INVALID": 2,
    "NAIVE_NO_TIMEZONE": 1,
}
assert df.loc[
    df["request_id"].eq("R010"),
    "created_at_utc",
].isna().all()
assert df.loc[
    df["request_id"].eq("R008"),
    "created_at_utc",
].iloc[0] == pd.Timestamp("2026-11-15T05:00:00Z")

print(created_quality_counts)
~~~

Có 8 timestamp tạo request hợp lệ về cú pháp và timezone; trong số đó R005 nằm ngoài cohort. R010 không được tự chuyển thành UTC.

### Ô 5 — Kiểm tra timezone và ngày lịch bất thường

~~~python
assert str(
    df.loc[df["request_id"].eq("R001"), "created_at_utc"].dtype
) == "datetime64[ns, UTC]"

assert pd.isna(
    df.loc[
        df["request_id"].eq("R011"),
        "created_at_utc",
    ].iloc[0]
)
assert df.loc[
    df["request_id"].eq("R011"),
    "created_at_quality",
].iloc[0] == "INVALID"

assert (
    df.loc[
        df["request_id"].eq("R008"),
        "created_at_utc",
    ].iloc[0].hour
    == 5
)
~~~

2026-02-30 không phải ngày lịch hợp lệ. Không “sửa” thành ngày 28/02 hoặc 02/03; phải đưa vào quarantine/error report để owner nguồn xác minh.

## 6. Lọc cohort bằng khoảng thời gian nửa mở

### Ô 6 — Khai báo start inclusive và end exclusive

~~~python
cohort_start = pd.Timestamp("2026-11-01T00:00:00Z")
cohort_end = pd.Timestamp("2026-12-01T00:00:00Z")

eligible_mask = (
    df["created_at_utc"].ge(cohort_start)
    & df["created_at_utc"].lt(cohort_end)
)
eligible = df.loc[eligible_mask].copy()

assert len(eligible) == 7
assert set(eligible["request_id"]) == {
    "R001", "R002", "R003", "R004",
    "R008", "R009", "R012",
}
assert not eligible["created_at_utc"].isna().any()
~~~

Điều kiện >= cohort_start giữ request đúng đầu tháng. Điều kiện < cohort_end loại request đúng 00:00 UTC ngày 01/12. Không dùng <= cohort_end, vì sẽ đưa request đầu tháng kế tiếp vào cohort tháng 11.

### 6.1. Ngày cuối tháng không đồng nghĩa 23:59:59

Nếu dữ liệu có độ chính xác microsecond hoặc nanosecond, tự đặt end thành 23:59:59 có thể bỏ sót bản ghi trong phần giây còn lại. Chọn mốc đầu tháng tiếp theo và dùng < end là cách rõ ràng hơn.

### Ô 7 — Test ba trường hợp biên của cohort

~~~python
def in_half_open_window(value, start, end):
    return pd.notna(value) and start <= value < end

start = pd.Timestamp("2026-11-01T00:00:00Z")
end = pd.Timestamp("2026-12-01T00:00:00Z")

assert in_half_open_window(start, start, end)
assert not in_half_open_window(end, start, end)
assert in_half_open_window(
    end-pd.Timedelta(nanoseconds=1),
    start,
    end,
)
~~~

Test biên cần kiểm tra ít nhất: đúng start, ngay trước end và đúng end. Nếu chỉ kiểm tra một ngày ở giữa tháng, lỗi dùng <= thay cho < sẽ không xuất hiện.

## 7. Chuẩn hóa status và tính conversion trong cửa sổ 7 ngày

### Ô 8 — Chuẩn hóa chuỗi status

~~~python
df["status_normalized"] = (
    df["status"]
    .astype("string")
    .str.strip()
    .str.casefold()
)

assert df.loc[
    df["request_id"].eq("R004"),
    "status_normalized",
].iloc[0] == "confirmed"
assert df["status_normalized"].eq("confirmed").sum() == 11
~~~

Không chuẩn hóa mọi giá trị tùy ý thành confirmed. Các alias hợp lệ như booked, paid hoặc accepted chỉ được ánh xạ khi business/data owner xác nhận semantics. Chuỗi rỗng, unknown và trạng thái chưa biết cần được phân loại riêng.

### Ô 9 — Tạo indicator đúng cửa sổ outcome

~~~python
eligible["status_normalized"] = (
    eligible["status"]
    .astype("string")
    .str.strip()
    .str.casefold()
)
eligible["outcome_end_utc"] = (
    eligible["created_at_utc"]
    +pd.Timedelta(days=7)
)
eligible["confirmed_before_request"] = (
    eligible["confirmed_at_utc"].notna()
    &eligible["confirmed_at_utc"].lt(
        eligible["created_at_utc"]
    )
)
eligible["confirmed_in_7d"] = (
    eligible["status_normalized"].eq("confirmed")
    &eligible["confirmed_at_utc"].notna()
    &eligible["confirmed_at_utc"].ge(
        eligible["created_at_utc"]
    )
    &eligible["confirmed_at_utc"].lt(
        eligible["outcome_end_utc"]
    )
)

assert int(eligible["confirmed_in_7d"].sum()) == 3
assert eligible.loc[
    eligible["request_id"].eq("R003"),
    "confirmed_before_request",
].iloc[0]
assert not eligible.loc[
    eligible["request_id"].isin(["R002", "R012"]),
    "confirmed_in_7d",
].any()
~~~

confirmed_in_7d là indicator 0/1 ở grain request. Dù có nhiều event confirmed, một request vẫn chỉ đóng góp tối đa một vào numerator. Nếu cần đếm số booking hoặc số event, đó là metric khác.

### Ô 10 — Tính tỷ lệ và đối soát denominator

~~~python
denominator = len(eligible)
numerator = int(eligible["confirmed_in_7d"].sum())
conversion_rate = (
    numerator/denominator
    if denominator > 0
    else np.nan
)

assert denominator == 7
assert numerator == 3
assert np.isclose(conversion_rate, 3/7)
assert np.isclose(conversion_rate*100, 42.8571428571)

print({
    "eligible_requests": denominator,
    "confirmed_within_7d": numerator,
    "conversion_rate_pct": round(conversion_rate*100, 3),
})
~~~

Nếu denominator bằng 0, không báo conversion là0%. NaN/NULL có nghĩa không có cơ sở tính tỷ lệ; 0% có nghĩa đã quan sát các request đủ điều kiện nhưng không có request nào convert.

### Ô 11 — Báo cáo riêng các trường hợp bị loại và anomaly

~~~python
quality_report = (
    df.groupby("created_at_quality", dropna=False)
    .size()
    .rename("rows")
    .reset_index()
)
excluded_from_cohort = df.loc[
    ~eligible_mask,
    ["request_id", "created_at", "created_at_quality"],
].copy()
anomalies = eligible.loc[
    eligible["confirmed_before_request"],
    ["request_id", "created_at_utc", "confirmed_at_utc"],
].copy()

assert len(excluded_from_cohort) == 5
assert set(anomalies["request_id"]) == {"R003"}
assert quality_report["rows"].sum() == 12

print(quality_report.to_string(index=False))
print(anomalies.to_string(index=False))
~~~

Không xóa những dòng bị loại khỏi hồ sơ. Giữ bảng quality report để biết vì sao denominator còn 7, đồng thời giúp data owner sửa nguồn hoặc xác nhận quy tắc loại trừ.


## 8. Kiểu dữ liệu bất thường: tiền, số và boolean

### 8.1. Vì sao to_numeric chưa phải hợp đồng dữ liệu?

pandas.to_numeric với errors=coerce tiện để biến chuỗi không parse được thành missing. Nhưng nó không biết một chuỗi tiền "1,200,000" có dấu phẩy phân tách hàng nghìn hay dấu phẩy thập phân; cũng không tự biết True có được chấp nhận như số1 hay không.

Cần xác định locale và kiểu đầu vào trước khi parse. Trong fixture này:

- Số nguyên và số thực hữu hạn được chấp nhận.
- Chuỗi số có dấu phẩy phân tách hàng nghìn theo nhóm ba chữ số được chấp nhận.
- None/missing được phân loại missing.
- unknown và boolean bị từ chối.
- Số âm parse được nhưng bị đánh dấu invalid theo quy tắc booking amount không âm.

### Ô 12 — Parse amount theo định dạng đã công bố

~~~python
def parse_amount(value):
    if value is None or pd.isna(value):
        return np.nan, "MISSING"
    if isinstance(value, (bool, np.bool_)):
        return np.nan, "INVALID_BOOLEAN"
    if isinstance(value, (int, float, np.integer, np.floating)):
        number = float(value)
        if not np.isfinite(number):
            return np.nan, "INVALID_NONFINITE"
    elif isinstance(value, str):
        text = value.strip()
        pattern = r"-?\d{1,3}(?:,\d{3})*(?:\.\d+)?|-?\d+(?:\.\d+)?"
        if not re.fullmatch(pattern, text):
            return np.nan, "INVALID_FORMAT"
        number = float(text.replace(",", ""))
    else:
        return np.nan, "INVALID_TYPE"

    if number < 0:
        return number, "NEGATIVE"
    return number, "VALID"


parsed = df["amount_raw"].map(parse_amount)
df["amount_value"] = parsed.map(lambda x: x[0])
df["amount_quality"] = parsed.map(lambda x: x[1])

assert df.loc[
    df["request_id"].eq("R008"), "amount_value"
].iloc[0] == 1_200_000
assert df.loc[
    df["request_id"].eq("R003"), "amount_quality"
].iloc[0] == "NEGATIVE"
assert df.loc[
    df["request_id"].eq("R010"), "amount_quality"
].iloc[0] == "INVALID_BOOLEAN"
assert df.loc[
    df["request_id"].eq("R007"), "amount_quality"
].iloc[0] == "INVALID_FORMAT"
~~~

Nếu dữ liệu dùng decimal comma hoặc currency symbol, cần một parser theo locale/currency được khai báo. Không xóa mọi dấu phẩy và ký hiệu tiền một cách mù quáng; "1,25" có thể là1.25 ở một locale và125 ở locale khác.

### Ô 13 — Kiểm tra số âm, missing và kiểu sau parse

~~~python
amount_quality_counts = (
    df["amount_quality"].value_counts().to_dict()
)

assert amount_quality_counts["VALID"] == 7
assert amount_quality_counts["NEGATIVE"] == 1
assert amount_quality_counts["MISSING"] == 2
assert amount_quality_counts["INVALID_FORMAT"] == 1
assert amount_quality_counts["INVALID_BOOLEAN"] == 1

negative_amounts = df.loc[
    df["amount_quality"].eq("NEGATIVE"),
    ["request_id", "amount_raw", "amount_value"],
]
assert negative_amounts["request_id"].tolist() == ["R003"]
~~~

Một amount âm có thể là lỗi, refund hoặc adjustment hợp lệ tùy grain và định nghĩa. Trong bài, nó bị đánh dấu để review; không âm thầm thay bằng0. Nếu cần net revenue, phải định nghĩa refund/adjustment riêng.

## 9. Kiểm thử tự động: biến edge cases thành hợp đồng chạy được

### 9.1. Một bộ test nhỏ phải có expected result độc lập

Không để AI tự viết cả implementation lẫn expected result rồi chỉ kiểm tra code của nó với chính giả định của nó. Expected result phải suy ra từ metric contract hoặc được xác nhận bởi người chịu trách nhiệm nghiệp vụ.

### Ô 14 — Unit test cho cửa sổ thời gian và parse

~~~python
def test_start_is_included():
    start = pd.Timestamp("2026-11-01T00:00:00Z")
    end = pd.Timestamp("2026-12-01T00:00:00Z")
    assert in_half_open_window(start, start, end)


def test_end_is_excluded():
    start = pd.Timestamp("2026-11-01T00:00:00Z")
    end = pd.Timestamp("2026-12-01T00:00:00Z")
    assert not in_half_open_window(end, start, end)


def test_naive_timestamp_is_not_silently_utc():
    assert pd.isna(
        parse_aware_utc("2026-11-20 10:00:00")
    )


def test_timezone_offset_is_normalized():
    actual = parse_aware_utc(
        "2026-11-15T12:00:00+07:00"
    )
    expected = pd.Timestamp("2026-11-15T05:00:00Z")
    assert actual == expected


def test_invalid_calendar_date_is_rejected():
    assert pd.isna(
        parse_aware_utc("2026-02-30T10:00:00Z")
    )
~~~

### Ô 15 — Unit test cho amount và denominator

~~~python
def test_boolean_is_not_money():
    value, status = parse_amount(True)
    assert np.isnan(value)
    assert status == "INVALID_BOOLEAN"


def test_grouped_integer_amount():
    value, status = parse_amount("1,200,000")
    assert value == 1_200_000
    assert status == "VALID"


def test_unknown_amount_is_not_zero():
    value, status = parse_amount("unknown")
    assert np.isnan(value)
    assert status == "INVALID_FORMAT"


def safe_rate(numerator, denominator):
    if denominator == 0:
        return np.nan
    return numerator/denominator


def test_zero_denominator_is_undefined():
    assert np.isnan(safe_rate(0, 0))


def test_rate_is_bounded():
    assert 0 <= safe_rate(3, 7) <= 1
~~~

### Ô 16 — Kiểm tra invariants của metric

~~~python
def validate_request_level_metric(frame):
    if frame["request_id"].isna().any():
        raise ValueError("Missing request_id")
    if frame["request_id"].duplicated().any():
        raise ValueError("Duplicate request_id")
    if frame["confirmed_in_7d"].isna().any():
        raise ValueError("Outcome flag is missing")
    if not frame["confirmed_in_7d"].isin([True, False]).all():
        raise ValueError("Outcome must be boolean")
    if int(frame["confirmed_in_7d"].sum()) > len(frame):
        raise ValueError("Numerator exceeds denominator")
    return True

assert validate_request_level_metric(eligible)
assert int(eligible["confirmed_in_7d"].sum()) <= len(eligible)
assert eligible["request_id"].is_unique

def test_duplicate_request_is_rejected():
    broken = pd.concat(
        [eligible, eligible.iloc[[0]]],
        ignore_index=True,
    )
    try:
        validate_request_level_metric(broken)
    except ValueError as exc:
        assert "Duplicate request_id" in str(exc)
    else:
        raise AssertionError("Duplicate request was accepted")
~~~

Các bất biến như numerator không vượt denominator, rate nằm trong[0,1], request ID duy nhất và timestamp hợp lệ giúp bắt lỗi trước khi đưa số liệu vào dashboard.

### 9.2. Test thêm trường hợp không có dữ liệu

Một pipeline có thể nhận partition rỗng do upstream chưa hoàn tất. Test phải phân biệt:

- Không có request đủ điều kiện: rate không xác định.
- Có request đủ điều kiện nhưng không có booking: rate bằng0.
- Có request nhưng outcome chưa trưởng thành: chưa được đưa vào kết luận cuối.
- Dữ liệu không đọc được: pipeline phải báo lỗi, không giả làm partition rỗng.

### Ô 17 — Test kết quả fixture và báo cáo chất lượng

~~~python
expected = {
    "raw_rows": 12,
    "eligible_requests": 7,
    "confirmed_within_7d": 3,
    "conversion_rate": 3/7,
    "created_missing": 1,
    "created_invalid": 2,
    "created_naive": 1,
    "confirmed_before_request": 1,
}

actual = {
    "raw_rows": len(df),
    "eligible_requests": len(eligible),
    "confirmed_within_7d": int(
        eligible["confirmed_in_7d"].sum()
    ),
    "conversion_rate": conversion_rate,
    "created_missing": int(
        df["created_at_quality"].eq("MISSING").sum()
    ),
    "created_invalid": int(
        df["created_at_quality"].eq("INVALID").sum()
    ),
    "created_naive": int(
        df["created_at_quality"].eq("NAIVE_NO_TIMEZONE").sum()
    ),
    "confirmed_before_request": int(
        eligible["confirmed_before_request"].sum()
    ),
}

assert actual["raw_rows"] == expected["raw_rows"]
assert actual["eligible_requests"] == expected["eligible_requests"]
assert actual["confirmed_within_7d"] == expected["confirmed_within_7d"]
assert np.isclose(actual["conversion_rate"], expected["conversion_rate"])
assert actual["created_missing"] == expected["created_missing"]
assert actual["created_invalid"] == expected["created_invalid"]
assert actual["created_naive"] == expected["created_naive"]
assert actual["confirmed_before_request"] == expected["confirmed_before_request"]

print(actual)
~~~

### Ô 18 — Chạy một bộ test với pytest

~~~python
# Lưu các hàm và test ở trên trong test_metric_edges.py.
# Tại thư mục project, chạy:
# python -m pytest -q test_metric_edges.py

def test_fixture_expected_conversion():
    assert len(eligible) == 7
    assert int(eligible["confirmed_in_7d"].sum()) == 3
    assert np.isclose(conversion_rate, 3/7)


def test_boundary_requests_do_not_convert():
    boundary_ids = ["R002", "R012"]
    boundary = eligible.loc[
        eligible["request_id"].isin(boundary_ids)
    ]
    assert not boundary["confirmed_in_7d"].any()


def test_request_before_confirmation_order():
    row = eligible.loc[
        eligible["request_id"].eq("R003")
    ].iloc[0]
    assert row["confirmed_before_request"]
    assert not row["confirmed_in_7d"]
~~~

Trong notebook minh họa, các test function có thể được gọi trực tiếp; trong repository, lưu test riêng và chạy qua pytest. Không ghi “tests passed” cho một bộ test chưa thực sự chạy.

## 10. Đối chiếu bằng SQL và bảng tính

### 10.1. SQL: giữ grain request và dùng khoảng nửa mở

SQL giả định cột timestamp đã được parse và lưu kiểu TIMESTAMP WITH TIME ZONE; dữ liệu lỗi từ nguồn phải được quarantine trước. request_id phải unique ở bảng canonical.

~~~sql
WITH cohort AS (
    SELECT
        request_id,
        created_at,
        confirmed_at,
        LOWER(TRIM(status)) AS status_normalized
    FROM canonical_booking_requests
    WHERE created_at >= :cohort_start
      AND created_at < :cohort_end
),
request_flags AS (
    SELECT
        request_id,
        CASE
            WHEN status_normalized = 'confirmed'
             AND confirmed_at >= created_at
             AND confirmed_at < created_at + INTERVAL '7 days'
            THEN 1
            ELSE 0
        END AS confirmed_in_7d
    FROM cohort
)
SELECT
    COUNT(*) AS eligible_requests,
    SUM(confirmed_in_7d) AS confirmed_within_7d,
    SUM(confirmed_in_7d)::numeric
        / NULLIF(COUNT(*), 0) AS conversion_rate
FROM request_flags;
~~~

NULLIF tránh chia cho0. Nếu dữ liệu có duplicate request hoặc event fanout, phải canonicalize trước khi chạy; COUNT DISTINCT request_id không tự giải quyết mọi vấn đề join hoặc chọn event hợp lệ.

### 10.2. SQL: kiểm tra event sai thứ tự và ngày biên

~~~sql
SELECT
    request_id,
    created_at,
    confirmed_at,
    CASE
        WHEN confirmed_at < created_at
            THEN 'CONFIRMED_BEFORE_REQUEST'
        WHEN confirmed_at = created_at + INTERVAL '7 days'
            THEN 'EXACT_OUTCOME_END'
        WHEN created_at = :cohort_end
            THEN 'EXACT_COHORT_END'
        ELSE 'REVIEW'
    END AS edge_case
FROM canonical_booking_requests
WHERE created_at >= :cohort_start
  AND created_at <= :cohort_end
  AND (
       confirmed_at < created_at
       OR confirmed_at = created_at + INTERVAL '7 days'
       OR created_at = :cohort_end
  );
~~~

Truy vấn QA dùng <= cohort_end có chủ đích để tìm đúng bản ghi tại end boundary. Truy vấn metric ở mục trước vẫn dùng < cohort_end. Cùng một cột ngày nhưng mục tiêu truy vấn khác nhau thì điều kiện biên có thể khác.

### 10.3. Bảng tính: tách eligible flag và conversion flag

Giả sử Excel có các cột:

| Cột | Nội dung |
| --- | --- |
| A | request_id |
| B | created_at (Excel datetime thật) |
| C | confirmed_at (Excel datetime thật) |
| D | status |
| E | eligible_flag |
| F | confirmed_in_7d |

Ô H2 là cohort start; H3 là cohort end exclusive.

Công thức E2:

~~~excel
=--AND(ISNUMBER(B2),B2>=$H$2,B2<$H$3)
~~~

Công thức F2:

~~~excel
=IF(E2=0,0,--AND(LOWER(TRIM(D2))="confirmed",ISNUMBER(C2),C2>=B2,C2<B2+7))
~~~

Tỷ lệ toàn bộ cohort:

~~~excel
=IFERROR(SUM(F2:F13)/SUM(E2:E13),NA())
~~~

Công thức chỉ phù hợp khi B/C thực sự là Excel datetime numeric, không phải chuỗi trông giống ngày. ISNUMBER giúp từ chối text date; dữ liệu phải được parse theo timezone trước khi đưa vào bảng tính. Excel serial datetime không lưu timezone, nên nếu cần chuẩn UTC cần chuẩn hóa ở bước nhập và ghi rõ quy tắc.

## 11. Yêu cầu AI tạo mã có thể kiểm chứng

### 11.1. Prompt tốt phải mô tả contract, không chỉ mô tả mong muốn

Một prompt hữu ích nên nêu:

- Câu hỏi kinh doanh và mục đích sử dụng kết quả.
- Grain, khóa, schema và kiểu dữ liệu dự kiến.
- Numerator, denominator và cửa sổ thời gian.
- Timezone, start inclusive/end exclusive.
- Quy tắc missing, invalid, naive timestamp và event đến muộn.
- Quy tắc chuẩn hóa status/amount.
- Ví dụ edge cases có expected output.
- Yêu cầu tách parse, validation, transformation và aggregation.
- Yêu cầu test cho trường hợp bình thường, biên và bất thường.
- Yêu cầu nêu giới hạn và câu hỏi cần data owner xác nhận.

### 11.2. Prompt mẫu để yêu cầu AI viết code và test

~~~text
Bạn là trợ lý lập trình phân tích dữ liệu. Hãy tạo một bản nháp Python
pandas để tính confirmed booking rate trong 7 ngày theo request.

Contract:
- Một dòng/request canonical; request_id phải unique và non-null.
- Cohort UTC: [2026-11-01T00:00:00Z, 2026-12-01T00:00:00Z).
- created_at phải có timezone; timestamp naive là lỗi, không tự gán UTC.
- Eligible khi created_at parse được và nằm trong cohort window.
- Convert khi status trim/casefold = "confirmed" và
  confirmed_at thuộc [created_at, created_at + 7 days).
- Missing/invalid created_at không vào denominator, nhưng phải đếm riêng.
- Missing/invalid confirmed_at không convert và phải có quality flag.
- confirmed_at < created_at là temporal anomaly.
- Amount có thể là string; boolean và "unknown" phải bị từ chối.
- Không tự fill missing bằng 0.

Fixture có các trường hợp: đúng start, đúng cohort end, đúng outcome end,
timezone +07:00, missing date, invalid date, naive timestamp,
confirmed event trước request, amount âm và boolean amount.

Hãy trả về:
1. Hàm parse và validation riêng biệt.
2. Mã tính metric ở grain request.
3. Unit tests có expected values độc lập.
4. Bảng giả định và các trường hợp chưa được contract quyết định.
5. Giải thích vì sao dùng [start, end), và vì sao không được coi
   timestamp naive là UTC.

Không tuyên bố đã chạy test. Không dùng dữ liệu thật hoặc credential.
~~~

Không cần gửi toàn bộ dữ liệu thật cho AI nếu có thể tạo fixture tổng hợp giữ nguyên kiểu lỗi và cấu trúc. Nếu phải dùng connector/AI nội bộ được phê duyệt, tuân theo chính sách phân loại dữ liệu của tổ chức.

### 11.3. Yêu cầu AI giải thích từng điều kiện

Sau khi nhận code, hỏi tiếp:

- Denominator gồm chính xác những request nào?
- Dòng nào bị loại và vì sao?
- Event đúng tại created_at + 7 days được tính hay không?
- Timestamp naive được xử lý thế nào?
- Có tình huống nào True bị coi là1 không?
- Nếu không có request hợp lệ, kết quả là0 hay NULL?
- Test nào có thể làm code hiện tại thất bại?
- Phần nào cần data owner xác nhận?

AI phải có thể giải thích lựa chọn. Nếu câu trả lời không khớp contract, sửa contract hoặc sửa code sau khi có quyết định; không chấp nhận câu giải thích mơ hồ.

## 12. Cách review kết quả AI đề xuất

### 12.1. Dùng bảng truy vết yêu cầu–test

| Yêu cầu | Test tối thiểu | Expected |
| --- | --- | --- |
| Start inclusive | created=start | Eligible |
| End exclusive | created=end | Excluded |
| Outcome end exclusive | confirmed=created+7d | Not converted |
| Timezone offset | +07:00 | Convert về UTC đúng |
| Missing created_at | null | Không vào denominator |
| Invalid calendar date | 2026-02-30 | INVALID |
| Naive timestamp | Không có offset | NAIVE_NO_TIMEZONE |
| Confirmed before created | confirmed<created | Anomaly, không convert |
| Missing confirmed_at | null | Không convert |
| Upper/lower status | CONFIRMED | Normalize thành confirmed |
| Unknown status | mystery | Không convert, cần review |
| Boolean amount | true | INVALID_BOOLEAN |
| Grouped amount | 1,200,000 | 1.200.000 theo locale contract |
| Negative amount | -50000 | Parse được, flagged negative |
| Duplicate request_id | Lặp khóa | Dừng/canonicalize |
| Empty cohort | 0 eligible | NULL/undefined rate |

### 12.2. Chấm câu trả lời AI theo rubric

| Tiêu chí | PASS khi | FAIL khi |
| --- | --- | --- |
| Contract fidelity | Giữ đúng grain và định nghĩa metric | Tự đổi denominator |
| Edge coverage | Có test ngày biên và missing | Chỉ test dữ liệu đẹp |
| Type safety | Phân biệt text, number, boolean, null | Ép mọi thứ sang số |
| Time handling | Có timezone policy rõ | Ngầm coi naive là UTC |
| Failure behavior | Báo lỗi/quarantine minh bạch | Âm thầm fill hoặc drop |
| Reproducibility | Có fixture và expected output | Không thể tái tạo |
| Explainability | Giải thích giả định và giới hạn | Khẳng định chung chung |
| Privacy | Dùng dữ liệu giả/được phép | Yêu cầu gửi credential/PII |

### 12.3. Không chấp nhận test chỉ xác nhận code lặp lại chính nó

Nếu implementation và expected result cùng được AI tạo từ một giả định sai, hai phần có thể khớp nhau nhưng vẫn sai business. Hãy tính expected result độc lập từ fixture nhỏ bằng tay hoặc bằng một implementation tham chiếu đơn giản đã được review.

## 13. Các lỗi cần nhận ra khi dùng AI hỗ trợ

| Đề xuất AI có vẻ tiện | Vì sao nguy hiểm | Cách yêu cầu sửa |
| --- | --- | --- |
| fillna(0) cho mọi cột | Biến missing thành giá trị thật | Quy tắc riêng theo từng field |
| to_datetime(..., utc=True) ngay | Có thể tự diễn giải naive timestamp | Kiểm tra timezone trước |
| <= end_date | Đếm trùng cohort kế tiếp | Dùng end exclusive |
| confirmed_at <= created_at + 7d | Tính cả event đúng mốc kết thúc | Dùng < outcome_end nếu contract nửa mở |
| to_numeric(errors=coerce) rồi bỏ NaN | Mất dấu invalid input | Lưu cờ parse quality |
| astype(bool) cho chuỗi | "False" có thể thành True | Parse boolean theo allowlist |
| bool chuyển thành số1 | Sai kiểu dữ liệu | Loại boolean trước numeric |
| drop_duplicates() không quy tắc | Giữ bản ghi tùy ý | Chọn canonical event có lý do |
| Join request với event rồi COUNT(*) | Fanout làm phình numerator | Aggregate event về request trước |
| Denominator chỉ lấy request có booking | Conversion bị thổi phồng | Dùng toàn bộ eligible request |
| Mặc định thiếu confirmation là chưa convert | Có thể là event chưa đến | Xét maturity và as-of |
| Không kiểm tra confirmed_at < created_at | Chấp nhận dữ liệu thời gian vô lý | Gắn temporal anomaly |
| SUM/COUNT khi denominator=0 | NaN/Inf hoặc lỗi | Trả NULL/NA có chủ đích |
| Test chỉ dùng ngày giữa tháng | Bỏ lọt lỗi biên | Test start, end và outcome end |
| Prompt có dữ liệu nhạy cảm | Rò rỉ thông tin | Dùng fixture tổng hợp hoặc công cụ được duyệt |

## 14. Bài tập thực hành

**Bài 1 — Xác định contract.** Viết numerator, denominator, grain, cohort window, timezone và outcome window cho conversion 7 ngày. Vì sao cần chốt các điều kiện này trước khi nhờ AI viết mã?

**Bài 2 — Tính denominator.** Từ 12 dòng fixture, liệt kê request nào đủ điều kiện trong cohort tháng 11 UTC. Giải thích từng dòng bị loại.

**Bài 3 — Tính numerator.** Liệt kê request có confirmed booking trong 7 ngày. Giải thích vì sao R002 và R012 không convert.

**Bài 4 — Tính metric.** Tính conversion rate theo fixture. So sánh 3/7 với 3/12 và giải thích mẫu số nào đúng contract.

**Bài 5 — Timezone.** Chuyển created_at của R008 từ +07:00 sang UTC. Tính outcome end và xác định confirmed_at có nằm trong cửa sổ không.

**Bài 6 — Timestamp naive.** Nếu AI dùng to_datetime với utc=True cho R010, điều gì có thể xảy ra? Nêu hai chính sách hợp lệ và bằng chứng cần có trước khi chọn.

**Bài 7 — Ngày không hợp lệ.** Vì sao R011 không thể tự sửa thành ngày cuối tháng 2? Đề xuất cách quarantine và báo cáo chất lượng.

**Bài 8 — Temporal anomaly.** Phân tích R003. Nêu ít nhất hai nguyên nhân hệ thống có thể tạo confirmed_at trước created_at và cách kiểm tra.

**Bài 9 — Numeric parser.** Phân loại amount của R003, R007, R008 và R010. Viết expected numeric value và quality status cho từng dòng.

**Bài 10 — Missing vs zero.** Giải thích sự khác nhau giữa amount missing, conversion bằng0 và denominator bằng0. Nêu cách báo cáo từng trường hợp.

**Bài 11 — Unit test.** Viết test cho start inclusive, cohort end exclusive, outcome end exclusive và timestamp lệch múi giờ. Expected result phải độc lập với implementation.

**Bài 12 — Duplicate và grain.** Mô tả lỗi có thể xảy ra nếu join một request với nhiều booking events rồi COUNT(*). Viết kiểm tra phát hiện duplicate request_id.

**Bài 13 — SQL.** Viết điều kiện cohort và outcome window dùng bind parameters. Giải thích vì sao truy vấn QA có thể tìm bằng dấu <= tại end trong khi metric query dùng <.

**Bài 14 — Spreadsheet.** Viết eligible flag, conversion flag và công thức rate. Nêu hạn chế timezone của Excel serial datetime.

**Bài 15 — Review AI.** Đánh giá một lời giải AI chỉ có code chạy được, dùng fillna(0), không có test ngày biên. Dùng rubric để chỉ ra ít nhất bốn điểm FAIL.

**Bài 16 — Prompt và privacy.** Soạn prompt để AI tạo hàm parse cùng unit tests cho một fixture tổng hợp. Nêu trường dữ liệu nào phải loại bỏ trước khi gửi prompt ra ngoài.

## 15. Đáp án tự đối chiếu

1. **Fixture và denominator:** 12 dòng thô; R005 ngoài cohort, R006 missing, R007 invalid, R010 naive, R011 invalid calendar date. Còn7 eligible: R001, R002, R003, R004, R008, R009, R012.

2. **Numerator:** R001, R004, R008 convert. R002 và R012 đúng outcome end nên loại; R003 event trước request; R009 thiếu confirmation. Numerator3.

3. **Conversion rate:** \(3/7=0,428571...\), tương đương **42,857%**. Không phải3/12 vì 5 dòng không thuộc denominator.

4. **Timezone:** R008 có +07:00, nên 12:00 local tương đương05:00 UTC. Confirm lúc04:59:59 UTC ngày22/11, tức trước outcome end05:00 UTC đúng một giây; được tính.

5. **Cohort boundary:** R001 đúng start được giữ. R005 đúng end 01/12 00:00 UTC bị loại. Dùng < cohort_end để tránh đếm trùng với tháng kế tiếp.

6. **Outcome boundary:** R002 có confirmed_at đúng created+7 ngày; R012 cũng vậy. Vì outcome window là [created_at, created_at+7d), cả hai không convert.

7. **Timestamp naive:** R010 không có timezone nên không đủ điều kiện; không tự gán UTC. Nếu business/data contract cho phép naive timestamp, phải chỉ định timezone nguồn rõ ràng và version quy tắc.

8. **Invalid date:** R011 chứa ngày 30/02/2026, không tồn tại. Đánh dấu INVALID và quarantine/review; không tự sửa.

9. **Temporal anomaly:** R003 confirmed_at sớm hơn created_at một giờ. Không convert và ghi anomaly để kiểm tra đồng hồ nguồn hoặc mapping event.

10. **Amount:** R008 1,200,000 parse thành1.200.000 theo quy tắc phân tách hàng nghìn. R010 boolean true bị từ chối. R007 unknown invalid format. R003 parse được -50.000 nhưng flagged NEGATIVE; không tự đổi thành0.

11. **Missing vs zero:** Không có confirmed_at là missing/unknown outcome, không nhất thiết đồng nghĩa booking thất bại. Denominator bằng0 làm rate undefined/NULL; numerator bằng0 với denominator dương mới là rate0%.

12. **Duplicate:** Một dòng/request là grain contract. Duplicate cần dừng hoặc canonicalize bằng quy tắc được duyệt; không gọi drop_duplicates() tùy tiện vì có thể giữ sai event.

13. **SQL:** Dùng created_at >= :cohort_start AND created_at < :cohort_end, confirmed event từ created đến trước created+7 ngày, NULLIF(COUNT(*),0) để tránh chia0. Canonicalize request trước khi aggregate.

14. **Spreadsheet:** E flag xác định eligible; F flag xác định confirmed trong7 ngày. Chia SUM(F)/SUM(E), không chia số booking cho số dòng có confirmed_at.

15. **AI review:** Yêu cầu AI nêu contract, giả định, test và trường hợp chưa rõ. Đối chiếu expected values độc lập. Không coi code chạy được hoặc test do chính AI tạo là bằng chứng đầy đủ.

16. **Privacy:** Dùng fixture tổng hợp, loại tên, email, số điện thoại, request ID thật và credential. Chỉ dùng công cụ AI được tổ chức cho phép với dữ liệu có phân loại phù hợp.

## 16. Checklist trước khi nhận công thức hoặc mã AI

### Metric và dữ liệu
- [ ] Có định nghĩa numerator, denominator, grain và time window.
- [ ] Có timezone, start inclusive/end exclusive và maturity rule.
- [ ] Có schema và quy tắc xử lý missing/invalid/unknown.
- [ ] Có quy tắc chuẩn hóa status và numeric locale.
- [ ] Có kiểm tra duplicate, event fanout và temporal order.

### Test
- [ ] Fixture có dữ liệu bình thường và dữ liệu bất thường.
- [ ] Test đúng start, đúng end và đúng outcome end.
- [ ] Test timezone offset, naive timestamp và invalid calendar date.
- [ ] Test missing, boolean, numeric string, negative và unknown.
- [ ] Test denominator=0, duplicate key và event trước request.
- [ ] Expected result được tính độc lập.
- [ ] Assertion kiểm tra cả counts, rates và quality flags.

### AI và bàn giao
- [ ] Prompt chứa contract, schema và edge cases.
- [ ] AI nêu giả định và giới hạn.
- [ ] Không gửi PII, credential hoặc dữ liệu chưa được phép.
- [ ] Code được review bởi người hiểu nghiệp vụ và dữ liệu.
- [ ] Chỉ tuyên bố test PASS sau khi thực sự chạy.
- [ ] Lưu phiên bản prompt, code, fixture, expected output và test result.

## 17. Ghi nhớ

- **AI sinh bản nháp; metric contract và test fixture xác nhận hành vi.**
- Một công thức đúng phải giữ đúng grain, numerator, denominator, timezone và cửa sổ thời gian.
- Dùng khoảng nửa mở [start, end) để tránh đếm trùng ngày biên.
- Timestamp naive không tự động là UTC; ngày lịch không hợp lệ phải được gắn cờ.
- Missing, invalid, zero, boolean, unknown và negative là các trạng thái khác nhau.
- Không fillna(0) hoặc ép kiểu hàng loạt nếu chưa có quy tắc nghiệp vụ.
- Giữ raw values, tạo normalized fields và quality flags để truy vết.
- Test ngày biên, missing values, kiểu bất thường, duplicate và denominator bằng0.
- Đối chiếu Python, SQL và bảng tính trên cùng fixture để phát hiện sai khác.
- Không để AI tự xác nhận lời giải của chính nó; expected output cần độc lập.
- Không gửi dữ liệu nhạy cảm cho công cụ AI không được phê duyệt.
- “Code chạy được” chỉ chứng minh một phần; phải chứng minh code tính đúng metric và kết quả có thể dùng cho quyết định.

Quy trình **“chốt metric contract → tạo fixture có edge cases → yêu cầu AI sinh code và test → review parse/logic/type → chạy test độc lập → đối chiếu Python/SQL/bảng tính → lưu kết quả và giới hạn”** giúp DATA_ANALYTICS dùng AI hiệu quả mà vẫn giữ được độ tin cậy của phép đo và khuyến nghị kinh doanh.

