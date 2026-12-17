# Tạo báo cáo tự động bằng Python hoặc R

> **Mục tiêu:** Tạo báo cáo có thể chạy lại, kiểm tra, giải thích và truy nguyên. Cùng một phiên bản mã, cùng dữ liệu snapshot và cùng tham số phải cho cùng kết quả trong phạm vi sai số được chấp nhận. Báo cáo tự động đáng tin là một **quy trình phân tích có hợp đồng dữ liệu, phiên bản, kiểm tra chất lượng, nhật ký chạy và cơ chế xử lý lỗi**, không chỉ là script vẽ chart rồi gửi email.

Bài thuộc chương **Tái lập và tự động hóa** của module **DATA_ANALYTICS**. Module giúp chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu, dùng **Python hoặc R** để khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo, rồi đưa ra khuyến nghị có căn cứ. Bài này hướng dẫn thiết kế báo cáo định kỳ sao cho người khác có thể tái tạo số liệu và hiểu báo cáo được tạo từ dữ liệu nào, vào thời điểm nào, bằng phiên bản logic nào.

**Tính trung thực của ví dụ:** Toàn bộ số booking, sessions, ngày, kênh và bảng trong bài là **dữ liệu tổng hợp giả định** dùng để thực hành. Mã Python, R và SQL là ví dụ hướng dẫn, **không được thực thi trong bước biên soạn**. Tên bảng nguồn là tên minh họa; khi áp dụng phải thay bằng data contract và nguồn đã được chủ sở hữu dữ liệu phê duyệt.

## 1. Mục tiêu học tập

Sau bài, người học có thể:

1. Chuyển một câu hỏi kinh doanh thành **đặc tả báo cáo định kỳ** gồm độc giả, quyết định, KPI, kỳ, mẫu số và giới hạn.
2. Phân biệt **tái lập kết quả tính toán**, **tái lập dữ liệu đầu vào** và **tái lập môi trường thực thi**.
3. Thiết kế pipeline có các bước extract, validate, transform, analyze, render, publish và monitor.
4. Quản lý **tham số chạy** như ngày bắt đầu, ngày kết thúc loại trừ, timezone, data-as-of, snapshot và phiên bản mã.
5. Viết truy vấn SQL có tham số, xác định grain và tránh join làm nhân bản dữ liệu.
6. Dùng **pandas/NumPy** hoặc **dplyr/base R** để tính KPI từ nguồn có hợp đồng rõ ràng.
7. Kiểm tra dữ liệu thiếu, trùng, sai kiểu, sai khoảng ngày, tổng không khớp và outcome chưa trưởng thành.
8. Tạo báo cáo **HTML** có bảng, biểu đồ, thông điệp và metadata; dùng template để tách nội dung khỏi logic tính.
9. Tự động hóa lịch chạy, retry, backfill, idempotency, ghi log và thông báo lỗi.
10. Bảo vệ credentials và dữ liệu nhạy cảm; triển khai bằng quyền tối thiểu và có audit trail.
11. Đặt kiểm thử, ngưỡng cảnh báo và quy tắc **không xuất bản báo cáo sai hoặc chưa đầy đủ**.
12. Đánh giá khi nào cần người duyệt trước khi báo cáo được gửi hoặc dùng cho quyết định.

## 2. Báo cáo tự động là gì?

Một báo cáo tự động là quy trình có thể chạy theo lịch hoặc theo sự kiện để:
- lấy dữ liệu từ nguồn đã xác định;
- kiểm tra dữ liệu có đủ và đúng hợp đồng;
- tính KPI theo công thức đã phiên bản hóa;
- tạo bảng, biểu đồ và nội dung giải thích;
- lưu kết quả cùng metadata của lần chạy;
- thông báo thành công hoặc thất bại tới đúng người nhận.

**Tự động hóa không làm dữ liệu trở nên đúng một cách tự động.** Nếu định nghĩa KPI sai, dữ liệu đến trễ, truy vấn nhân bản hàng hoặc template gắn nhầm kỳ, pipeline có thể tạo ra báo cáo sai rất nhanh và lặp lại đều đặn.

### 2.1. Ba lớp tái lập

| Lớp | Câu hỏi | Ví dụ bằng chứng |
|---|---|---|
| **Tái lập phép tính** | Cùng dữ liệu và tham số có cho cùng KPI? | Mã có version, unit tests, công thức KPI |
| **Tái lập dữ liệu** | Có thể lấy lại đúng snapshot đầu vào? | Snapshot ID, watermark, query version, source lineage |
| **Tái lập môi trường** | Có thể chạy lại bằng thư viện và runtime tương thích? | Python/R version, lockfile, container/image digest |

Một script được lưu trong Git nhưng truy vấn lại dữ liệu đã bị cập nhật có thể cho kết quả khác. Đó không nhất thiết là lỗi tính toán; đó là **khác đầu vào**. Vì vậy báo cáo cần ghi **data-as-of/snapshot** và **code version**.

### 2.2. Phân biệt báo cáo, dashboard và alert

- **Báo cáo định kỳ:** đóng băng một kỳ và giải thích kết quả tại một thời điểm; ví dụ báo cáo hiệu suất tuần.
- **Dashboard:** giao diện truy vấn/khám phá dữ liệu thường xuyên; số có thể thay đổi khi nguồn cập nhật.
- **Alert:** thông báo khi điều kiện cụ thể xảy ra; ví dụ partition trễ hoặc KPI vượt ngưỡng.

Một dashboard không tự thay thế báo cáo đã chốt kỳ; một alert cũng không thay thế phần diễn giải. Có thể dùng chung metric layer, nhưng phải ghi rõ **freshness và semantics** của từng đầu ra.

## 3. Bắt đầu bằng câu hỏi kinh doanh và người đọc

Giả sử nhóm Growth cần một báo cáo hàng tuần để trả lời:

> **“Booking xác nhận và tỷ lệ booking/session của Organic, Paid thay đổi thế nào so với tuần liền trước; có cần điều tra thêm trước khi thay đổi phân bổ nguồn lực không?”**

Độc giả chính là Growth lead và người vận hành. Họ cần số booking tuyệt đối, sessions làm mẫu số, booking/session toàn bộ và theo kênh, chênh lệch tuyệt đối, thay đổi tương đối và điểm phần trăm, cảnh báo dữ liệu chưa final và một câu diễn giải không biến tương quan thành nhân quả.

**Không bắt đầu bằng “mỗi sáng gửi một file Excel”.** Hãy bắt đầu từ quyết định, KPI và mức độ tin cậy cần thiết. Định dạng HTML, PDF hay spreadsheet được chọn sau khi biết ai đọc và họ cần làm gì.

### 3.1. Đặc tả báo cáo tối thiểu

| Trường | Ví dụ trong bài |
|---|---|
| **Tên báo cáo** | Weekly channel performance |
| **Độc giả** | Growth lead, Operations |
| **Câu hỏi** | Booking và booking/session đổi thế nào theo kênh? |
| **Kỳ** | 7 ngày địa phương gần nhất đã chốt |
| **Kỳ đối chiếu** | 7 ngày liền trước, cùng thứ tự ngày |
| **Timezone** | `Asia/Ho_Chi_Minh` |
| **Grain nguồn** | Một dòng cho `business_date × channel` |
| **KPI** | Sessions, confirmed bookings, bookings/sessions |
| **Cutoff** | Snapshot đã final đến `data_as_of` |
| **Owner** | Analytics owner; nguồn do data owner xác nhận |
| **Người nhận** | Nhóm được phân quyền |
| **Quy tắc lỗi** | Thiếu ngày/kênh hoặc KPI không hợp lệ → fail, không publish |
| **Lịch chạy** | Sau khi data source xác nhận partition final |

### 3.2. Một báo cáo phải có hợp đồng KPI

Không dùng tên KPI mơ hồ như “conversion” nếu chưa định nghĩa:

\[
\text{Booking per session}
=\frac{\text{confirmed bookings}}{\text{eligible sessions}}.
\]

Trong ví dụ, đây là **số booking xác nhận trên một eligible session**. Nếu một session có thể tạo nhiều booking, tỷ lệ có thể không phải xác suất Bernoulli và về lý thuyết có thể vượt 100%. Không tự đổi mẫu số thành users hay gọi là “tỷ lệ khách hàng chuyển đổi”.

## 4. Bộ dữ liệu minh họa và các phép tính cần tái tạo

Báo cáo giả định chạy vào **15/12/2026 08:00, Asia/Ho_Chi_Minh**, sau khi dữ liệu đến hết ngày 14/12 đã được chốt. So sánh hai kỳ 7 ngày:
- **Kỳ trước:** từ `2026-12-01` đến trước `2026-12-08`.
- **Kỳ hiện tại:** từ `2026-12-08` đến trước `2026-12-15`.
- Hai khoảng ngày là **nửa mở** `[start, end_exclusive)`, không đếm trùng ngày ranh giới.
- Dữ liệu giả định có đủ hai kênh **Organic** và **Paid** mỗi ngày.

### 4.1. Bảng tổng hợp theo kỳ và kênh

| Kỳ | Kênh | Eligible sessions | Confirmed bookings | Booking/session |
|---|---|---:|---:|---:|
| **01–07/12** | **Organic** | **6.000** | **420** | **7,00%** |
| **01–07/12** | **Paid** | **4.000** | **160** | **4,00%** |
| **01–07/12 – Tổng** | | **10.000** | **580** | **5,80%** |
| **08–14/12** | **Organic** | **5.000** | **375** | **7,50%** |
| **08–14/12** | **Paid** | **7.000** | **315** | **4,50%** |
| **08–14/12 – Tổng** | | **12.000** | **690** | **5,75%** |

### 4.2. Các con số báo cáo phải tái tạo

- Booking: `690-580=\boxed{+110}`, thay đổi tương đối `110/580\approx\boxed{+18,97\%}`.
- Sessions: `12.000-10.000=\boxed{+2.000}`, thay đổi `\boxed{+20\%}`.
- Booking/session tổng: `5,75\%-5,80\%=\boxed{-0,05\text{ điểm phần trăm}}`.
- Organic booking/session: `7,00\%\rightarrow7,50\%`, `+0,50 pp`.
- Paid booking/session: `4,00\%\rightarrow4,50\%`, `+0,50 pp`.

**Cách viết phù hợp:** “Booking tăng 110 (+18,97%) giữa hai tuần; booking/session tổng giảm 0,05 pp dù tỷ lệ trong cả Organic và Paid đều tăng 0,5 pp.” Báo cáo có thể nhắc tỷ trọng Paid sessions tăng từ 40% lên 58,33% như một **giải thích số học về cơ cấu**, nhưng không khẳng định campaign gây ra biến động.

## 5. Kiến trúc pipeline: tách việc lấy dữ liệu khỏi việc kể kết quả

Một pipeline có thể chia thành các khối:

```mermaid
flowchart TD
  A["Lịch chạy / tham số kỳ"] --> B["Extract: SQL có parameter"]
  B --> C["Raw snapshot + metadata"]
  C --> D["Validate: schema, dates, grain, totals"]
  D -->|PASS| E["Transform: KPI, comparison, segments"]
  D -->|FAIL| X["Fail closed: log + alert"]
  E --> F["Analyze: thresholds, narrative facts"]
  F --> G["Render: HTML, tables, charts"]
  G --> H["QA: links, values, metadata, smoke test"]
  H -->|PASS| I["Publish versioned artifact"]
  H -->|FAIL| X
  I --> J["Update latest pointer / notify readers"]
```

**Ranh giới trách nhiệm:**
- **Extract** chỉ lấy đúng snapshot/kỳ, không nhúng logic diễn giải vào SQL phức tạp khó kiểm.
- **Validate** quyết định có được phép tiếp tục hay không.
- **Transform/analyze** tính KPI từ dữ liệu đã kiểm.
- **Render** trình bày kết quả; không tự thay đổi metric.
- **Publish** tạo artifact có version; chỉ đổi “latest” sau khi mọi kiểm tra đạt.
- **Monitor** theo dõi cả job và chất lượng dữ liệu sau khi xuất bản.

Nếu validation fail, **không xuất bản một báo cáo nhìn như thành công** với số thiếu. Có thể xuất một trang trạng thái lỗi cho người vận hành nếu được thiết kế riêng, nhưng không được thay thế báo cáo KPI chuẩn bằng dữ liệu chưa hoàn chỉnh.

## 6. Tham số hóa kỳ báo cáo, timezone và data-as-of

Một lỗi thường gặp là lấy `today()` ở nhiều chỗ trong code. Nếu job chạy qua nửa đêm hoặc retry sang ngày mới, SQL có thể dùng kỳ khác phần tiêu đề. Hãy tính tham số **một lần ở đầu lần chạy** và truyền xuyên suốt.

| Tham số | Giá trị giả định | Ý nghĩa |
|---|---|---|
| `current_start` | `2026-12-08` | Ngày bắt đầu kỳ hiện tại |
| `current_end_exclusive` | `2026-12-15` | Ngày kết thúc không bao gồm |
| `previous_start` | `2026-12-01` | Ngày bắt đầu kỳ trước |
| `as_of` | `2026-12-15T08:00:00+07:00` | Mốc dữ liệu được phép sử dụng |
| `timezone` | `Asia/Ho_Chi_Minh` | Múi giờ nghiệp vụ |
| `snapshot_id` | `weekly_kpi_2026w50_v1` | Snapshot bất biến giả định |
| `code_version` | Git commit SHA | Phiên bản logic tạo báo cáo |

**`as_of` không đồng nghĩa với thời gian sự kiện.** `event_at`/`business_date` mô tả sự kiện xảy ra khi nào; `ingested_at` mô tả dữ liệu vào hệ thống khi nào; `as_of` mô tả lần báo cáo được phép nhìn dữ liệu đến đâu. Chọn cutoff theo data contract và độ trễ của nguồn.

### 6.1. Vì sao dùng ngày kết thúc loại trừ?

Khoảng `[2026-12-08, 2026-12-15)` bao gồm ngày 8 đến ngày 14. Kỳ trước `[2026-12-01, 2026-12-08)` kết thúc đúng tại nơi kỳ hiện tại bắt đầu. Không có ngày ranh giới bị đếm hai lần hoặc bỏ sót.

### 6.2. Retry không được tự đổi kỳ

Nếu job kỳ 08–14/12 lỗi lúc 08:05 và chạy lại lúc 09:30 ngày 15/12, nó phải dùng **cùng tham số kỳ, cùng snapshot/version đã chốt**. Nếu dữ liệu có backfill sau đó, tạo **một run mới có snapshot mới** và ghi rõ restatement; không âm thầm ghi đè artifact cũ.

## 7. SQL: trích xuất có tham số và grain xác định

Giả sử warehouse có bảng minh họa `mart.daily_channel_metrics` với dữ liệu cộng gộp cho mỗi `business_date × channel × snapshot_id`. Tên bảng/cột dưới đây **không phải schema production đã xác nhận**.

```sql
SELECT
    business_date::date AS report_date,
    channel,
    SUM(eligible_sessions)::bigint AS sessions,
    SUM(confirmed_bookings)::bigint AS bookings
FROM mart.daily_channel_metrics
WHERE business_date >= :extract_start
  AND business_date <  :extract_end_exclusive
  AND snapshot_id = :snapshot_id
  AND data_status = 'FINAL'
  AND ingested_at <= :as_of
GROUP BY business_date::date, channel
ORDER BY report_date, channel;
```

Trong ứng dụng thực tế, `:extract_start`, `:extract_end_exclusive`, `:snapshot_id` và `:as_of` phải được truyền bằng **parameter binding** của driver/ORM. Không nối chuỗi input trực tiếp vào SQL. Quyền truy cập nguồn nên là **read-only** và giới hạn vào schema/bảng cần dùng.

### 7.1. Vì sao phải group đúng grain?

- Nếu nguồn là event-level, cần xác định một `booking_id` hợp lệ là gì trước khi đếm.
- Nếu nguồn đã aggregate theo ngày/kênh, không dùng `COUNT(*)` rồi gọi đó là bookings.
- Join dimension có nhiều dòng cho một channel có thể **nhân đôi sessions/bookings**.
- Nếu một booking có nhiều attribution touchpoints, phải có quy tắc phân bổ được phê duyệt; không tự cộng 100% booking cho mọi kênh.

**Quy tắc:** Grain được viết thành một câu và được kiểm bằng khóa duy nhất sau bước extract. Báo cáo không được tiếp tục nếu truy vấn trả nhiều hơn một dòng cho `report_date × channel` sau aggregation.

## 8. Python: cấu hình chạy và lấy dữ liệu

Ví dụ dùng Python, pandas và SQLAlchemy. Kết nối lấy từ biến môi trường `ANALYTICS_DSN`; **không ghi password, token hay DSN bí mật vào mã nguồn hoặc báo cáo**.

```python
from dataclasses import dataclass
from datetime import date, datetime, timedelta
import os

import pandas as pd
from sqlalchemy import create_engine, text


@dataclass(frozen=True)
class ReportConfig:
    current_start: date
    current_end_exclusive: date
    as_of: datetime
    snapshot_id: str
    timezone: str = "Asia/Ho_Chi_Minh"

    @property
    def days_per_period(self) -> int:
        return (self.current_end_exclusive - self.current_start).days

    @property
    def previous_start(self) -> date:
        return self.current_start - timedelta(days=self.days_per_period)


def load_config() -> ReportConfig:
    start = date.fromisoformat(os.environ["REPORT_START"])
    end = date.fromisoformat(os.environ["REPORT_END_EXCLUSIVE"])
    as_of = datetime.fromisoformat(os.environ["DATA_AS_OF"])
    snapshot_id = os.environ["SNAPSHOT_ID"]

    if end <= start:
        raise ValueError("REPORT_END_EXCLUSIVE must be after REPORT_START")
    if as_of.tzinfo is None:
        raise ValueError("DATA_AS_OF must include a UTC offset")

    return ReportConfig(
        current_start=start,
        current_end_exclusive=end,
        as_of=as_of,
        snapshot_id=snapshot_id,
    )


QUERY = text("""
SELECT
    business_date::date AS report_date,
    channel,
    SUM(eligible_sessions)::bigint AS sessions,
    SUM(confirmed_bookings)::bigint AS bookings
FROM mart.daily_channel_metrics
WHERE business_date >= :extract_start
  AND business_date <  :extract_end_exclusive
  AND snapshot_id = :snapshot_id
  AND data_status = 'FINAL'
  AND ingested_at <= :as_of
GROUP BY business_date::date, channel
ORDER BY report_date, channel
""")


def extract_data(engine, cfg: ReportConfig) -> pd.DataFrame:
    params = {
        "extract_start": cfg.previous_start,
        "extract_end_exclusive": cfg.current_end_exclusive,
        "snapshot_id": cfg.snapshot_id,
        "as_of": cfg.as_of,
    }
    with engine.connect() as connection:
        return pd.read_sql_query(QUERY, connection, params=params)


if __name__ == "__main__":
    cfg = load_config()
    dsn = os.environ["ANALYTICS_DSN"]
    engine = create_engine(dsn, pool_pre_ping=True)

    try:
        raw = extract_data(engine, cfg)
        print("Extracted rows:", len(raw))
    finally:
        engine.dispose()
```

`ReportConfig` là cấu hình bất biến; kỳ trước được suy ra từ độ dài kỳ hiện tại, tránh nhập hai khoảng ngày không khớp. `DATA_AS_OF` phải có offset timezone. `snapshot_id` đóng băng nguồn; SQL chỉ lấy trạng thái `FINAL` và bản ghi đã ingest trước cutoff.

### 8.1. Truyền cấu hình từ scheduler

Ví dụ biến môi trường của một lần chạy:

```text
REPORT_START=2026-12-08
REPORT_END_EXCLUSIVE=2026-12-15
DATA_AS_OF=2026-12-15T08:00:00+07:00
SNAPSHOT_ID=weekly_kpi_2026w50_v1
ANALYTICS_DSN=<secret-managed-read-only-connection>
CODE_VERSION=<git-commit-sha>
QUERY_VERSION=weekly-channel-query-v1
DEPENDENCY_LOCK_HASH=<sha256-of-lockfile>
REPORT_OUTPUT=reports
REPORT_STAGING_DIR=reports/staging
```

`<secret-managed-read-only-connection>` là placeholder mô tả nơi scheduler/secret manager cấp thông tin kết nối; không phải giá trị có thể copy vào production. Mỗi lần chạy cần ghi **tham số thực tế đã dùng** (trừ secret), không chỉ ghi tên biến.

## 9. Kiểm tra hợp đồng dữ liệu trước khi tính KPI

Validation cần kiểm ít nhất **schema, null, kiểu, phạm vi, grain, coverage và tính hợp lý nghiệp vụ**. Chỉ kiểm `df.empty` là chưa đủ.

```python
from datetime import timedelta


def validate_source(df: pd.DataFrame, cfg: ReportConfig) -> pd.DataFrame:
    required = {
        "report_date", "channel", "sessions", "bookings"
    }
    missing_columns = required - set(df.columns)
    if missing_columns:
        raise ValueError(f"Missing columns: {sorted(missing_columns)}")

    if df.empty:
        raise ValueError("Source returned no rows")

    if df[list(required)].isna().any().any():
        raise ValueError("Null found in required source fields")

    checked = df.copy()
    checked["report_date"] = pd.to_datetime(
        checked["report_date"], errors="raise"
    ).dt.date

    if checked.duplicated(["report_date", "channel"]).any():
        raise ValueError("Duplicate report_date x channel grain")

    if not set(checked["channel"]).issubset({"Organic", "Paid"}):
        raise ValueError("Unexpected channel label")

    if (checked["sessions"] < 0).any() or (checked["bookings"] < 0).any():
        raise ValueError("Negative count found")

    if not pd.api.types.is_integer_dtype(checked["sessions"]):
        raise ValueError("sessions must be integer counts")
    if not pd.api.types.is_integer_dtype(checked["bookings"]):
        raise ValueError("bookings must be integer counts")

    expected_dates = pd.date_range(
        cfg.previous_start,
        cfg.current_end_exclusive - timedelta(days=1),
        freq="D",
    ).date
    expected = {
        (day, channel)
        for day in expected_dates
        for channel in ("Organic", "Paid")
    }
    actual = set(zip(checked["report_date"], checked["channel"]))

    missing_keys = expected - actual
    unexpected_keys = actual - expected
    if missing_keys or unexpected_keys:
        raise ValueError(
            f"Coverage mismatch: missing={sorted(missing_keys)}, "
            f"unexpected={sorted(unexpected_keys)}"
        )

    if (checked["sessions"] == 0).all():
        raise ValueError("No eligible sessions in requested window")

    return checked


validated = validate_source(raw, cfg)
```

**Coverage là quan trọng:** Một ngày thiếu cả Organic và Paid không được coi như ngày có 0 sessions. Nếu nguồn cho phép channel không hoạt động, phải có quy tắc phân biệt **zero thật** với **missing partition** và được data owner duyệt. Hàm trên trả lại DataFrame đã chuẩn hóa kiểu ngày; các bước sau phải dùng kết quả `validated`.

## 10. Tính KPI bằng phép tổng hợp có thể tái lập

Không tính booking/session bằng trung bình đơn giản của daily rates. Tính theo tổng tử số và tổng mẫu số trong từng kỳ:

\[
R_{\mathrm{period}}
=\frac{\sum_d\sum_c bookings_{d,c}}
{\sum_d\sum_c sessions_{d,c}}.
\]

### 10.1. Python: phân loại kỳ và tổng hợp

```python
import numpy as np


def build_metrics(df: pd.DataFrame, cfg: ReportConfig):
    work = df.copy()
    work["report_date"] = pd.to_datetime(
        work["report_date"], errors="raise"
    ).dt.date

    work["period"] = np.where(
        work["report_date"] >= cfg.current_start,
        "current",
        "previous",
    )

    by_channel = (
        work.groupby(["period", "channel"], as_index=False)
        .agg(
            sessions=("sessions", "sum"),
            bookings=("bookings", "sum"),
        )
    )
    if (by_channel["sessions"] <= 0).any():
        raise ValueError("Each period/channel must have positive sessions")

    by_channel["booking_per_session"] = (
        by_channel["bookings"] / by_channel["sessions"]
    )

    totals = (
        work.groupby("period", as_index=False)
        .agg(
            sessions=("sessions", "sum"),
            bookings=("bookings", "sum"),
        )
        .set_index("period")
    )

    required_periods = {"previous", "current"}
    if set(totals.index) != required_periods:
        raise ValueError("Both comparison periods must be present")
    if (totals["sessions"] <= 0).any():
        raise ValueError("Each period must have positive sessions")
    if totals.loc["previous", "bookings"] <= 0:
        raise ValueError("Previous bookings must be positive for growth")

    totals["booking_per_session"] = (
        totals["bookings"] / totals["sessions"]
    )

    previous = totals.loc["previous"]
    current = totals.loc["current"]

    headline = {
        "previous_sessions": int(previous["sessions"]),
        "current_sessions": int(current["sessions"]),
        "previous_bookings": int(previous["bookings"]),
        "current_bookings": int(current["bookings"]),
        "booking_delta": int(
            current["bookings"] - previous["bookings"]
        ),
        "booking_growth": (
            current["bookings"] / previous["bookings"] - 1
        ),
        "previous_rate": float(previous["booking_per_session"]),
        "current_rate": float(current["booking_per_session"]),
        "rate_change_pp": 100 * (
            current["booking_per_session"]
            - previous["booking_per_session"]
        ),
    }
    return by_channel, totals, headline
```

### 10.2. Kiểm tra kết quả tổng hợp trên bộ số giả định

| Metric | Kỳ trước | Kỳ hiện tại | Chênh |
|---|---:|---:|---:|
| Sessions | **10.000** | **12.000** | **+2.000 (+20%)** |
| Confirmed bookings | **580** | **690** | **+110 (+18,97%)** |
| Booking/session | **5,80%** | **5,75%** | **−0,05 pp** |

Đây là ví dụ kết quả sau tổng hợp; khi chạy thật, phải có assertions kiểm đúng các giá trị này trên **fixture tổng hợp** và không hardcode chúng như kết quả của nguồn production.

## 11. Python: tạo biểu đồ và render HTML bằng template

Sau khi dữ liệu được kiểm và KPI được tính, bước render chỉ **trình bày** kết quả đã có. Tách hàm vẽ và template khỏi SQL để thay cách trình bày mà không vô tình đổi công thức.

### 11.1. Biểu đồ có nhãn rõ

```python
from pathlib import Path
import matplotlib
matplotlib.use("Agg")  # Không cần màn hình
import matplotlib.pyplot as plt


def render_chart(by_channel, output_path: Path) -> None:
    pivot = by_channel.pivot(
        index="channel", columns="period", values="bookings"
    ).reindex(["Organic", "Paid"])

    fig, ax = plt.subplots(figsize=(7, 4))
    x = np.arange(len(pivot.index))
    width = 0.36
    ax.bar(
        x - width/2, pivot["previous"].to_numpy(),
        width, label="Kỳ trước"
    )
    ax.bar(
        x + width/2, pivot["current"].to_numpy(),
        width, label="Kỳ hiện tại"
    )
    ax.set_xticks(x, pivot.index)
    ax.set_ylabel("Confirmed bookings")
    ax.set_title("Booking theo kênh và kỳ")
    ax.legend()
    ax.grid(axis="y", alpha=0.2)
    fig.tight_layout()
    fig.savefig(output_path, dpi=140, bbox_inches="tight")
    plt.close(fig)
```

Chart này chỉ so **số booking theo kênh**. Nó không tự giải thích hiệu quả quảng cáo, không thể hiện CVR và không chứng minh nguyên nhân. Nếu headline nói về booking/session, cần bảng hoặc biểu đồ tỷ lệ có đúng mẫu số.

### 11.2. Template HTML có escaping

```python
from jinja2 import Environment, select_autoescape

HTML_TEMPLATE = """
<!doctype html>
<html lang="vi">
<head><meta charset="utf-8">
<title>Báo cáo hiệu suất kênh</title></head>
<body>
  <h1>Báo cáo hiệu suất kênh</h1>
  <p>Kỳ hiện tại: {{ current_start }} đến trước {{ current_end }}.</p>
  <p>Thông điệp: Booking thay đổi {{ booking_delta }}
     ({{ booking_growth_pct }}%); booking/session đổi
     {{ rate_change_pp }} điểm phần trăm.</p>
  <table>
    <thead><tr><th>Kênh</th><th>Booking kỳ trước</th>
      <th>Booking kỳ hiện tại</th><th>Rate hiện tại</th></tr></thead>
    <tbody>
    {% for row in rows %}
      <tr><td>{{ row.channel }}</td>
        <td>{{ row.previous_bookings }}</td>
        <td>{{ row.current_bookings }}</td>
        <td>{{ row.current_rate_pct }}%</td></tr>
    {% endfor %}
    </tbody>
  </table>
  <img src="bookings_by_channel.png" alt="Booking theo kênh và kỳ">
  <p>Snapshot: {{ snapshot_id }}; as-of: {{ as_of }};
     timezone: {{ timezone }}; code: {{ code_version }}.</p>
</body></html>
"""


def render_html(output_path, cfg, by_channel, headline, code_version):
    rows = []
    for channel in ("Organic", "Paid"):
        pair = by_channel[by_channel["channel"] == channel]
        previous = pair[pair["period"] == "previous"].iloc[0]
        current = pair[pair["period"] == "current"].iloc[0]
        rows.append({
            "channel": channel,
            "previous_bookings": int(previous["bookings"]),
            "current_bookings": int(current["bookings"]),
            "current_rate_pct": round(
                100 * float(current["booking_per_session"]), 2
            ),
        })

    env = Environment(autoescape=select_autoescape(
        enabled_extensions=("html", "xml"),
        default_for_string=True,
    ))
    html = env.from_string(HTML_TEMPLATE).render(
        current_start=cfg.current_start.isoformat(),
        current_end=cfg.current_end_exclusive.isoformat(),
        booking_delta=headline["booking_delta"],
        booking_growth_pct=round(100*headline["booking_growth"], 2),
        rate_change_pp=round(headline["rate_change_pp"], 2),
        rows=rows,
        snapshot_id=cfg.snapshot_id,
        as_of=cfg.as_of.isoformat(),
        timezone=cfg.timezone,
        code_version=code_version,
    )
    output_path.write_text(html, encoding="utf-8")
```

HTML autoescape giúp tránh chèn markup không mong muốn từ giá trị nguồn. Không nhúng dữ liệu cá nhân, email, số điện thoại hoặc địa chỉ nhà nếu người nhận không có quyền. Template chỉ render facts đã tính; không tự bịa giải thích như “campaign hiệu quả”.

## 12. R: tái tạo cùng logic bằng DBI, dplyr và R Markdown

Có thể dùng **DBI/RPostgres** để đọc, **dplyr** để tổng hợp, **ggplot2** để vẽ và **rmarkdown** để render HTML. Khóa phiên bản package trong project, ví dụ với `renv`.

### 12.1. Kết nối read-only và bind parameters

```r
library(DBI)
library(RPostgres)
library(dplyr)

current_start <- as.Date("2026-12-08")
current_end_exclusive <- as.Date("2026-12-15")
period_days <- as.integer(current_end_exclusive-current_start)
previous_start <- current_start-period_days
as_of <- as.POSIXct(
  "2026-12-15 08:00:00", tz="Asia/Ho_Chi_Minh"
)
snapshot_id <- "weekly_kpi_2026w50_v1"

extract_r <- function(previous_start, current_end_exclusive,
                      snapshot_id, as_of) {
  # Service/credentials được cấu hình bên ngoài project.
  con <- dbConnect(Postgres(), service="analytics_readonly")
  on.exit(dbDisconnect(con), add=TRUE)

  sql <- "
SELECT business_date::date AS report_date, channel,
       SUM(eligible_sessions)::bigint AS sessions,
       SUM(confirmed_bookings)::bigint AS bookings
FROM mart.daily_channel_metrics
WHERE business_date >= $1 AND business_date < $2
  AND snapshot_id = $3 AND data_status = 'FINAL'
  AND ingested_at <= $4
GROUP BY business_date::date, channel
ORDER BY report_date, channel
"
  dbGetQuery(
    con, sql,
    params=list(previous_start, current_end_exclusive,
                snapshot_id, as_of)
  )
}

raw <- extract_r(
  previous_start, current_end_exclusive, snapshot_id, as_of
)
```

`analytics_readonly` là tên service cấu hình ngoài project. Không ghi password vào source; dùng parameter binding thay cho nối chuỗi SQL. Placeholder có thể khác giữa các driver, cần theo đúng API của driver đang dùng.

### 12.2. Kiểm tra, tổng hợp và render

```r
stopifnot(
  nrow(raw)>0,
  !anyNA(raw[c("report_date","channel","sessions","bookings")])
)
raw$report_date <- as.Date(raw$report_date)
stopifnot(
  !anyDuplicated(paste(raw$report_date,raw$channel,sep="|")),
  all(raw$sessions>=0), all(raw$bookings>=0),
  all(raw$channel %in% c("Organic","Paid"))
)

expected_dates <- seq(
  previous_start, current_end_exclusive-1, by="day"
)
expected <- expand.grid(
  report_date=expected_dates,
  channel=c("Organic","Paid"),
  stringsAsFactors=FALSE
)
actual <- unique(raw[c("report_date","channel")])
missing_keys <- anti_join(
  expected, actual, by=c("report_date","channel")
)
unexpected_keys <- anti_join(
  actual, expected, by=c("report_date","channel")
)
stopifnot(nrow(missing_keys)==0, nrow(unexpected_keys)==0)

metrics <- raw %>%
  mutate(period=if_else(
    report_date>=current_start,"current","previous"
  ))
by_channel <- metrics %>%
  group_by(period,channel) %>%
  summarise(
    sessions=sum(sessions), bookings=sum(bookings),
    .groups="drop"
  ) %>%
  mutate(booking_per_session=bookings/sessions)
totals <- metrics %>%
  group_by(period) %>%
  summarise(
    sessions=sum(sessions), bookings=sum(bookings),
    .groups="drop"
  ) %>%
  mutate(booking_per_session=bookings/sessions)
stopifnot(
  all(c("previous","current") %in% totals$period),
  all(totals$sessions>0)
)

library(ggplot2)
output_dir <- Sys.getenv("REPORT_STAGING_DIR", "reports/staging")
dir.create(output_dir, recursive=TRUE, showWarnings=FALSE)
chart <- ggplot(
  by_channel, aes(x=channel,y=bookings,fill=period)
) +
  geom_col(position="dodge") +
  labs(
    title="Booking theo kênh và kỳ",
    x="Kênh", y="Confirmed bookings"
  ) +
  theme_minimal()
chart_path <- file.path(output_dir, "bookings_by_channel.png")
ggsave(chart_path, chart, width=7, height=4, dpi=140)

rmarkdown::render(
  input="weekly_report.Rmd",
  output_format="html_document",
  params=list(
    current_start=current_start,
    current_end_exclusive=current_end_exclusive,
    previous_start=previous_start,
    as_of=as_of,
    snapshot_id=snapshot_id,
    by_channel=by_channel,
    totals=totals,
    chart_path=chart_path
  ),
  envir=new.env(parent=globalenv()),
  output_file="weekly_report.html",
  output_dir=output_dir
)
```

`weekly_report.Rmd` là template được quản lý trong project; nó nhận tham số, trình bày bảng và chèn biểu đồ. Tách phần extract/validation khỏi phần render giúp logic KPI không bị thay đổi khi biên tập báo cáo.

## 13. Tách metric, narrative và template

Một báo cáo dễ bảo trì có ba lớp:

1. **Metric layer:** định nghĩa KPI và phép tính; có unit tests và owner.
2. **Narrative layer:** tạo câu thông điệp từ các số đã kiểm; có rule rõ ràng và không khẳng định vượt dữ liệu.
3. **Presentation layer:** HTML/R Markdown/Quarto, bảng, chart, style và metadata.

Ví dụ rule narrative có thể được mã hóa:

```python
def make_headline(headline: dict) -> str:
    delta = headline["booking_delta"]
    growth_pct = 100 * headline["booking_growth"]
    rate_pp = headline["rate_change_pp"]
    direction = "tăng" if delta >= 0 else "giảm"
    return (
        f"Booking {direction} {abs(delta):,} "
        f"({growth_pct:+.2f}%) so với kỳ trước; "
        f"booking/session thay đổi {rate_pp:+.2f} điểm phần trăm."
    )
```

Rule này mô tả **hướng số học**. Nó không thể tự kết luận tại sao KPI đổi, liệu thay đổi có ý nghĩa thống kê hay nên tăng ngân sách. Những câu như “do campaign”, “nhờ tối ưu” cần bằng chứng causal riêng và người phân tích phê duyệt.

### 13.1. Đừng hardcode narrative từ kỳ mẫu

Một lỗi phổ biến là viết câu “Booking tăng 110” vào template. Khi kỳ sau booking giảm, câu cũ vẫn xuất hiện. Hãy truyền giá trị đã tính vào template và kiểm logic dấu:

- Nếu chênh lệch âm, không đặt dấu cộng.
- Nếu baseline bằng 0, phần trăm tăng trưởng phải trả về **N/A/undefined** theo policy, không chia cho 0.
- Nếu một kỳ thiếu dữ liệu, không thay bằng 0.
- Nếu rate thay đổi, ghi rõ **percentage points** thay vì nhầm với phần trăm tương đối.
- Nếu snapshot chưa final, hiển thị trạng thái provisional hoặc chặn publish theo policy.

## 14. Manifest: lưu đủ metadata để truy nguyên một lần chạy

Mỗi báo cáo nên có manifest (JSON/YAML) hoặc metadata tương đương. Không chứa secret hoặc PII.

| Trường metadata | Mục đích |
|---|---|
| `report_name`, `run_id` | Nhận dạng artifact |
| `period_start`, `period_end_exclusive` | Kỳ đã tính |
| `timezone`, `as_of` | Diễn giải ngày và cutoff |
| `snapshot_id`, `source_watermark` | Tái lấy dữ liệu |
| `query_version`, `code_version` | Tái lập logic |
| `python_version`/`R_version` | Tái lập runtime |
| `dependency_lock_hash` | Tái lập thư viện |
| `row_count`, `date_count`, `channel_count` | Chẩn đoán coverage |
| `validation_results` | Bằng chứng các check đã chạy |
| `created_at`, `duration_seconds` | Audit và vận hành |
| `artifact_checksum` | Phát hiện file bị thay đổi |

### 14.1. Ví dụ manifest giả định

```json
{
  "report_name": "weekly_channel_performance",
  "run_id": "weekly-2026-12-08-snapshot-v1-code-a1b2c3",
  "period_start": "2026-12-08",
  "period_end_exclusive": "2026-12-15",
  "timezone": "Asia/Ho_Chi_Minh",
  "as_of": "2026-12-15T08:00:00+07:00",
  "snapshot_id": "weekly_kpi_2026w50_v1",
  "code_version": "a1b2c3",
  "row_count": 28,
  "date_count": 14,
  "channel_count": 2,
  "validation": {
    "schema": "PASS",
    "grain": "PASS",
    "coverage": "PASS",
    "non_negative_counts": "PASS"
  }
}
```

Manifest là **bằng chứng cấu hình và kiểm tra**, không phải chứng nhận báo cáo đúng về mặt nghiệp vụ. Người đọc vẫn cần metric definition, data owner và nguồn đối soát.

## 15. Xuất bản versioned artifact và cập nhật “latest” an toàn

Không ghi đè một file báo cáo duy nhất mỗi lần chạy. Nếu job lỗi giữa chừng, người đọc có thể thấy HTML mới nhưng chart cũ hoặc manifest thiếu. Hãy tạo **thư mục staging riêng**, kiểm tra đủ artifact, sau đó publish thành một phiên bản bất biến.

### 15.1. Xác định run ID

Một run ID nên phụ thuộc vào:
- tên báo cáo và khoảng ngày;
- timezone và data-as-of;
- snapshot ID hoặc source watermark;
- code version và query version;
- phiên bản cấu hình/metric definitions.

Có thể tạo hash từ JSON đã chuẩn hóa (keys sắp xếp, không chứa secret). Cùng input và cùng version sẽ tạo cùng run key; nếu snapshot hoặc code đổi, run key đổi. **Không dùng thời gian hiện tại làm thành phần duy nhất của run ID**, vì retry sẽ tạo artifact mới dù đầu vào không đổi.

### 15.2. Trình tự publish đề xuất

1. Tạo thư mục tạm trong **cùng filesystem** với thư mục output.
2. Ghi chart, HTML, manifest và checksum vào staging.
3. Kiểm tra file tồn tại, kích thước hợp lệ, HTML parse/smoke test và manifest khớp tham số.
4. Nếu run ID đã tồn tại, đọc manifest; nếu giống thì coi là **idempotent** và có thể sửa latest pointer nếu cần; nếu khác thì báo collision.
5. Nếu run ID chưa tồn tại, đổi tên staging thành thư mục versioned cuối cùng bằng thao tác rename phù hợp filesystem.
6. Chỉ sau khi versioned artifact hoàn chỉnh mới cập nhật file pointer `latest.json` bằng cách ghi file tạm rồi replace nguyên tử.
7. Ghi log đường dẫn artifact và gửi thông báo thành công.

**Không ghi latest trước khi báo cáo hoàn chỉnh.** Với object storage, thao tác atomic rename có thể không tồn tại; cần dùng versioned object keys và cập nhật pointer/manifest theo semantics của storage.

### 15.3. Pseudocode cho quy trình publish

```python
import json
import os
import shutil
import tempfile
from pathlib import Path


def update_latest(output_root: Path, run_id: str) -> None:
    temp_pointer = output_root / f".latest-{run_id}.tmp"
    temp_pointer.write_text(
        json.dumps({"run_id": run_id}, ensure_ascii=False),
        encoding="utf-8",
    )
    os.replace(temp_pointer, output_root / "latest.json")


def publish_run(output_root: Path, run_id: str, build_artifacts):
    output_root.mkdir(parents=True, exist_ok=True)
    final_dir = output_root / run_id

    if final_dir.exists():
        manifest = final_dir / "manifest.json"
        if not manifest.is_file():
            raise RuntimeError("Existing run has no manifest")
        # Production: so sánh manifest với input hiện tại trước khi no-op.
        update_latest(output_root, run_id)
        return final_dir

    staging = Path(tempfile.mkdtemp(
        prefix=".staging-", dir=output_root
    ))
    try:
        build_artifacts(staging)
        required = [
            staging / "report.html",
            staging / "bookings_by_channel.png",
            staging / "manifest.json",
        ]
        if not all(path.is_file() and path.stat().st_size > 0
                   for path in required):
            raise RuntimeError("Staging artifact check failed")

        # Rename cùng filesystem; concurrency lock phải được quản lý riêng.
        staging.rename(final_dir)
        update_latest(output_root, run_id)
        return final_dir
    except Exception:
        if staging.exists():
            shutil.rmtree(staging)
        raise
```

Đây là **pseudocode**, cần bổ sung khóa concurrency và so sánh manifest khi run ID đã tồn tại. Không dùng đoạn ngắn này làm production publisher nếu chưa kiểm semantics filesystem, quyền truy cập, recovery và khả năng nhiều worker chạy đồng thời.

## 16. Khóa môi trường và đảm bảo tính xác định

Cùng code nhưng package version khác có thể làm thay đổi kết quả, định dạng ngày hoặc cách xử lý missing values. Quản lý môi trường cùng source code.

### 16.1. Python

- Khai báo dependency trực tiếp trong `pyproject.toml`.
- Sinh và commit lockfile (ví dụ `uv.lock`) với phiên bản đã resolve.
- Ghi Python version và platform/runtime image.
- Cài từ lockfile trong CI và scheduler; không cài package mới nhất tùy tiện mỗi lần chạy.
- Không dùng `pip freeze` từ một máy phát triển chưa được kiểm như bằng chứng duy nhất về dependency mong muốn.

### 16.2. R

- Dùng `renv` để snapshot dependency vào `renv.lock`.
- Khôi phục bằng `renv::restore()` trong môi trường sạch.
- Ghi R version và system libraries cần thiết.
- Không cập nhật toàn bộ package ngay trước lần chạy báo cáo quan trọng nếu chưa regression test.

### 16.3. Tính xác định của phép tính

- Nếu có random sampling, bootstrap hoặc mô hình stochastic, truyền **seed** từ tham số đã lưu.
- Không phụ thuộc thứ tự row ngẫu nhiên; sắp xếp theo khóa ổn định trước khi tạo artifact.
- Quy định cách làm tròn, locale, timezone và xử lý floating-point.
- Nếu dùng API bên ngoài hoặc nguồn thay đổi theo thời gian, lưu response/version hoặc snapshot hợp lệ để tái lập.
- Nếu có nondeterminism hợp lệ (parallel compute, model training), ghi rõ tolerance và phương pháp kiểm.

Không nhất thiết hai HTML file phải giống từng byte nếu chứa timestamp tạo file. Hãy kiểm **semantic outputs**: KPI, bảng, số dòng, nguồn, kỳ và các điều kiện nội dung; nếu cần checksum, checksum artifact bất biến sau khi render.

## 17. Kiểm thử nhiều lớp trước khi publish

Một báo cáo có thể render thành công nhưng tính sai. Kiểm thử cần bao phủ logic, dữ liệu và artifact.

| Loại kiểm thử | Điều cần chứng minh | Ví dụ |
|---|---|---|
| **Unit test** | Hàm tính riêng đúng với input nhỏ | Tính booking/session từ 420/6.000 |
| **Contract test** | Nguồn có schema, kiểu, grain như cam kết | Không trùng `report_date × channel` |
| **Fixture/regression test** | Kết quả đã biết không đổi ngoài ý muốn | Kỳ mẫu 580→690 bookings |
| **Integration test** | Parameter binding và snapshot hoạt động | Query read-only trên schema test |
| **Render/smoke test** | HTML/chart được tạo, asset path tồn tại | HTML không thiếu ảnh |
| **Publication test** | Manifest và versioned path khớp | Latest trỏ đến run hoàn chỉnh |

### 17.1. Fixture kiểm số bằng Python

```python
from datetime import date

def spread_evenly(total: int, days: int = 7) -> list[int]:
    base, remainder = divmod(total, days)
    return [base + 1] * remainder + [base] * (days - remainder)


fixture_groups = [
    (date(2026, 12, 1), "Organic", 6000, 420),
    (date(2026, 12, 1), "Paid",    4000, 160),
    (date(2026, 12, 8), "Organic", 5000, 375),
    (date(2026, 12, 8), "Paid",    7000, 315),
]
fixture_rows = []
for start_day, channel, sessions, bookings in fixture_groups:
    dates = pd.date_range(start_day, periods=7, freq="D")
    session_values = spread_evenly(sessions)
    booking_values = spread_evenly(bookings)
    for day, session_count, booking_count in zip(
        dates, session_values, booking_values
    ):
        fixture_rows.append({
            "report_date": day.date(),
            "channel": channel,
            "sessions": session_count,
            "bookings": booking_count,
        })

sample_daily = pd.DataFrame(fixture_rows)
assert len(sample_daily) == 28

expected = {
    "previous_sessions": 10_000,
    "current_sessions": 12_000,
    "previous_bookings": 580,
    "current_bookings": 690,
    "booking_delta": 110,
}

# sample_daily là fixture tổng hợp 14 ngày x 2 kênh.
validated_fixture = validate_source(sample_daily, cfg)
by_channel, totals, headline = build_metrics(validated_fixture, cfg)

assert headline["previous_sessions"] == expected["previous_sessions"]
assert headline["current_sessions"] == expected["current_sessions"]
assert headline["previous_bookings"] == expected["previous_bookings"]
assert headline["current_bookings"] == expected["current_bookings"]
assert headline["booking_delta"] == expected["booking_delta"]
assert abs(headline["booking_growth"] - 110/580) < 1e-12
assert abs(headline["rate_change_pp"] - (-0.05)) < 1e-10
```

Fixture cần có **ngày/kênh đầy đủ**, không chỉ một bảng tổng hợp hai hàng; như vậy kiểm tra coverage cũng được thực hiện. Trong test thật, tạo fixture độc lập, không kết nối warehouse production.

### 17.2. Kiểm thử tình huống lỗi

Ít nhất phải có fixture kiểm:
- thiếu một ngày hoặc một channel;
- duplicate grain;
- giá trị null/âm hoặc sai kiểu;
- period có sessions bằng 0;
- previous bookings bằng 0 khi muốn tính phần trăm tăng trưởng;
- snapshot chưa final hoặc watermark quá cũ;
- chart/template bị thiếu file;
- người nhận không có quyền;
- run ID đã tồn tại nhưng manifest khác.

**Kết quả mong đợi:** pipeline fail với thông báo cụ thể và không cập nhật latest pointer. Không bắt exception rồi tiếp tục tạo báo cáo với giá trị mặc định 0.

## 18. Lập lịch, retry, backfill và idempotency

Job định kỳ nên chạy **sau khi upstream xác nhận partition/snapshot hoàn tất**, không chỉ chạy đúng 08:00 theo đồng hồ. Lịch chạy và điều kiện dữ liệu sẵn sàng là hai khái niệm khác nhau.

### 18.1. Quy tắc scheduler

- Đặt dependency chờ nguồn final, có timeout rõ ràng.
- Dùng tham số ngày/snapshot được xác định một lần cho mỗi run.
- Đặt giới hạn thời gian và retry có kiểm soát (ví dụ exponential backoff).
- Không retry vô hạn lỗi logic, schema hoặc quyền truy cập.
- Khóa concurrency theo `report_name + period + snapshot_id` để tránh hai job publish cùng một run.
- Có quy trình **backfill** cho kỳ cũ với snapshot và code version được ghi riêng.
- Không tự gửi email lặp lại khi retry; notification cần idempotency key hoặc kiểm trạng thái đã gửi.

Có thể dùng Airflow, Prefect, Dagster, scheduler của nền tảng dữ liệu hoặc cron có giám sát. Công cụ không thay thế **data contract, tests và recovery plan**.

### 18.2. Retry khác backfill

| Tình huống | Ý nghĩa | Xử lý |
|---|---|---|
| **Retry cùng run** | Cùng kỳ, snapshot và code version; lần trước lỗi tạm thời | Chạy lại idempotently, không tạo bản khác không cần thiết |
| **Backfill** | Chạy kỳ lịch sử hoặc snapshot mới | Tạo run ID mới, ghi rõ lý do và phiên bản |
| **Restatement** | Nguồn lịch sử được sửa sau lần publish | Lưu bản cũ, phát hành version mới và đánh dấu đã restate |
| **Rerender** | Chỉ đổi template/format, không đổi dữ liệu hoặc metric | Ghi code/template version mới và giữ snapshot gốc |

## 19. Logging, monitoring và trạng thái chạy

Mỗi run cần một `run_id` duy nhất và log có cấu trúc. Log đủ để chẩn đoán nhưng không tiết lộ credentials hoặc PII.

### 19.1. Những trường nên log

- `run_id`, report name, period, snapshot ID và code version;
- thời gian bắt đầu/kết thúc, duration, trạng thái;
- số dòng đọc, số ngày, số kênh, số bản ghi bị loại theo quy tắc;
- kết quả từng validation;
- phiên bản query, runtime và dependency lock hash;
- vị trí artifact và checksum sau khi publish;
- loại lỗi, bước lỗi và correlation ID (không log secret).

### 19.2. Theo dõi freshness và chất lượng dữ liệu

| Metric vận hành | Câu hỏi |
|---|---|
| **Source freshness** | Snapshot/partition có đến đúng hạn? |
| **Row/date coverage** | Có thiếu ngày hoặc kênh không? |
| **Duplicate rate** | Grain có bị nhân bản? |
| **Null/invalid rate** | Field bắt buộc có bị thiếu/sai? |
| **KPI drift** | Biến động có vượt ngưỡng điều tra đã thống nhất? |
| **Runtime** | Job có chậm hơn SLA? |
| **Publish status** | Artifact mới hoàn chỉnh và latest pointer đã cập nhật? |

Một KPI thay đổi mạnh không tự động có nghĩa dữ liệu sai. Alert nên phân biệt **data-quality failure** với **business metric anomaly**; gửi đúng nhóm chịu trách nhiệm và kèm run ID để truy nguyên.

### 19.3. Trạng thái pipeline rõ ràng

Có thể dùng các trạng thái:

- `PENDING`: đang đợi upstream.
- `RUNNING`: đang extract/transform/render.
- `VALIDATION_FAILED`: dữ liệu không đạt hợp đồng.
- `RENDER_FAILED`: dữ liệu hợp lệ nhưng tạo artifact lỗi.
- `PUBLISHED`: artifact hoàn chỉnh đã được publish.
- `NOTIFIED`: thông báo đã gửi hoặc được xác nhận.
- `RESTATED`: phiên bản thay thế đã được phát hành.

**Không đánh dấu PUBLISHED chỉ vì script kết thúc với exit code 0.** Cần kiểm artifact, manifest và pointer.

## 20. Bảo mật và quyền truy cập

Báo cáo định kỳ thường được gửi tự động nên lỗi phân quyền có thể lặp lại nhiều lần. Bảo mật phải được thiết kế vào pipeline.

- **Least privilege:** tài khoản truy vấn chỉ có quyền đọc đúng schema/view cần dùng; không dùng tài khoản admin.
- **Secrets:** lấy DSN/token từ secret manager hoặc cơ chế cấp credentials của runtime; không commit vào Git, notebook, log hay manifest.
- **Data minimization:** chỉ lấy trường cần cho KPI; không xuất customer-level PII nếu báo cáo chỉ cần aggregate.
- **Access control:** thư mục/artifact và danh sách người nhận phải có quyền tương ứng; kiểm tra quyền trước khi gửi.
- **Encryption/retention:** tuân thủ chính sách lưu trữ, mã hóa và xóa dữ liệu của tổ chức.
- **HTML safety:** escape giá trị nguồn, không cho input tạo script/markup tùy ý.
- **Audit:** lưu ai phê duyệt, run ID, nguồn, snapshot và danh sách người nhận theo quy định.
- **Third-party services:** không gửi dữ liệu nhạy cảm vào dịch vụ render/AI không được phê duyệt.

Không đưa token, password, địa chỉ nhà, số điện thoại hoặc identifier cá nhân vào tên file công khai. Nếu người nhận không cần dữ liệu chi tiết để quyết định, hãy chỉ gửi **tổng hợp đủ dùng**.

## 21. Ghép các bước thành một lần chạy hoàn chỉnh

Các hàm trước đó minh họa từng bước. Hàm điều phối dưới đây cho thấy thứ tự **load config → extract → validate → calculate → render → manifest → publish**. Nó dùng các hàm đã định nghĩa ở các mục 8–11 và 15; cần đặt chúng trong cùng module Python hoặc import từ package của dự án.

```python
import hashlib
import json
import logging
import os
from pathlib import Path


def make_run_id(cfg: ReportConfig, code_version: str) -> str:
    identity = {
        "report": "weekly_channel_performance",
        "current_start": cfg.current_start.isoformat(),
        "current_end_exclusive": cfg.current_end_exclusive.isoformat(),
        "as_of": cfg.as_of.isoformat(),
        "timezone": cfg.timezone,
        "snapshot_id": cfg.snapshot_id,
        "code_version": code_version,
        "query_version": os.environ["QUERY_VERSION"],
        "dependency_lock_hash": os.environ["DEPENDENCY_LOCK_HASH"],
    }
    canonical = json.dumps(
        identity, sort_keys=True, separators=(",", ":")
    ).encode("utf-8")
    return hashlib.sha256(canonical).hexdigest()[:20]


def run_report() -> Path:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(message)s",
    )
    cfg = load_config()
    code_version = os.environ["CODE_VERSION"]
    engine = create_engine(
        os.environ["ANALYTICS_DSN"], pool_pre_ping=True
    )
    try:
        raw = extract_data(engine, cfg)
    finally:
        engine.dispose()

    validated = validate_source(raw, cfg)
    by_channel, totals, headline = build_metrics(validated, cfg)
    run_id = make_run_id(cfg, code_version)
    output_root = Path(os.environ.get("REPORT_OUTPUT", "reports"))

    def build_artifacts(staging: Path) -> None:
        render_chart(by_channel, staging / "bookings_by_channel.png")
        render_html(
            staging / "report.html", cfg, by_channel,
            headline, code_version
        )
        artifact_files = {
            "report.html": staging / "report.html",
            "bookings_by_channel.png": staging / "bookings_by_channel.png",
        }
        artifact_checksums = {
            name: hashlib.sha256(path.read_bytes()).hexdigest()
            for name, path in artifact_files.items()
        }
        manifest = {
            "report_name": "weekly_channel_performance",
            "run_id": run_id,
            "period_start": cfg.current_start.isoformat(),
            "period_end_exclusive": cfg.current_end_exclusive.isoformat(),
            "timezone": cfg.timezone,
            "as_of": cfg.as_of.isoformat(),
            "snapshot_id": cfg.snapshot_id,
            "code_version": code_version,
            "query_version": os.environ["QUERY_VERSION"],
            "dependency_lock_hash": os.environ["DEPENDENCY_LOCK_HASH"],
            "created_at_utc": pd.Timestamp.now(tz="UTC").isoformat(),
            "artifact_checksum": artifact_checksums,
            "row_count": int(len(validated)),
            "date_count": int(validated["report_date"].nunique()),
            "channel_count": int(validated["channel"].nunique()),
            "validation": {
                "schema": "PASS",
                "grain": "PASS",
                "coverage": "PASS",
                "non_negative_counts": "PASS",
            },
        }
        (staging / "manifest.json").write_text(
            json.dumps(manifest, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )

    final_dir = publish_run(output_root, run_id, build_artifacts)
    logging.info("PUBLISHED run_id=%s artifact=%s", run_id, final_dir)
    return final_dir


if __name__ == "__main__":
    run_report()
```

**Điều kiện sử dụng:** Đây là skeleton tích hợp cho data contract đã mô tả, không phải script chạy ngay trên bất kỳ warehouse nào. Phải cấu hình driver, bảng, quyền, environment, scheduler và hàm publish; cần kiểm manifest khi run ID đã tồn tại, lock concurrency và alert trước production.

### 21.1. Điều gì làm một lần chạy có thể tái tạo?

Để tái tạo run ID, cần giữ code version và query/metric version; snapshot ID bất biến hoặc dữ liệu snapshot có thể truy cập; khoảng ngày, timezone và as-of; dependency lock và runtime version; cấu hình validation. Nếu một thành phần đổi, tạo run version mới. Không sửa trực tiếp artifact cũ; nếu cần sửa số quá khứ, phát hành **restatement** và ghi liên kết giữa bản cũ và bản mới.

## 22. R Markdown: template nhận tham số, không tự chọn kỳ

Đoạn dưới là **khung file** weekly_report.Rmd để minh họa việc render từ R ở mục 12. Dữ liệu và tham số được truyền từ script gọi; template không tự truy vấn warehouse hoặc dùng ngày hệ thống để đổi kỳ.

```rmarkdown
---
title: "Báo cáo hiệu suất kênh"
output:
  html_document:
    toc: true
    number_sections: true
params:
  current_start: !r as.Date("2026-12-08")
  current_end_exclusive: !r as.Date("2026-12-15")
  previous_start: !r as.Date("2026-12-01")
  as_of: !r as.POSIXct("2026-12-15 08:00:00", tz="Asia/Ho_Chi_Minh")
  snapshot_id: "weekly_kpi_2026w50_v1"
  by_channel: !r data.frame()
  totals: !r data.frame()
  chart_path: "bookings_by_channel.png"
---

## Phạm vi báo cáo

Kỳ hiện tại, kỳ đối chiếu, snapshot và data-as-of được truyền từ script gọi.

~~~~{r}
cat(
  "Kỳ hiện tại: ", as.character(params$current_start),
  " đến trước ", as.character(params$current_end_exclusive),
  "\nSnapshot: ", params$snapshot_id,
  "\nAs-of: ", format(params$as_of, tz="Asia/Ho_Chi_Minh")
)
~~~~

## Booking theo kênh

~~~~{r}
knitr::kable(params$by_channel, digits=3)
~~~~

## Tổng hợp theo kỳ

~~~~{r}
knitr::kable(params$totals, digits=3)
~~~~

## Biểu đồ booking

~~~~{r, echo=FALSE}
knitr::include_graphics(params$chart_path)
~~~~

## Diễn giải

Các bảng mô tả kết quả theo đúng định nghĩa KPI và kỳ được truyền vào. Không suy ra tác động nhân quả từ thay đổi quan sát; mọi khuyến nghị cần căn cứ và giới hạn riêng.
```

Dùng rmarkdown::render với params=list(...) để truyền dữ liệu đã kiểm. Trong project thực tế, có thể chuyển sang **Quarto**; nguyên tắc vẫn giống nhau: tham số rõ ràng, template có version, môi trường được khóa và artifact gắn metadata.

## 23. Checklist nghiệm thu báo cáo tự động

### 23.1. Đặc tả và nguồn dữ liệu

1. **Độc giả/decision:** Biết ai đọc và quyết định nào được hỗ trợ?
2. **Metric contract:** Numerator, denominator, grain, status và attribution được định nghĩa?
3. **Time contract:** Kỳ, timezone, cutoff và ngày kết thúc loại trừ thống nhất?
4. **Snapshot:** Có snapshot ID/watermark để tái lấy đúng đầu vào?
5. **Source readiness:** Partition đã final; late events/backfill được xử lý?
6. **SQL:** Parameter binding, read-only và không join nhân bản hàng?
7. **Coverage:** Có kiểm đủ ngày/kênh; missing khác zero?
8. **Lineage:** Biết nguồn, query version và data owner?

### 23.2. Tính toán và trình bày

9. **Validation:** Schema, null, type, range, grain và business rules được kiểm?
10. **KPI:** Tính tỷ lệ từ tổng numerator/denominator, không trung bình sai trọng số?
11. **Regression:** Fixture kiểm số trước khi phát hành?
12. **Narrative:** Headline sinh từ metric đã tính; không hardcode số của kỳ mẫu?
13. **Causal language:** Không biến mô tả thành kết luận nhân quả?
14. **Chart:** Đúng quan hệ cần chứng minh, có nhãn, đơn vị và mẫu số?
15. **HTML:** Autoescape, links và assets hoạt động; không có dữ liệu vượt quyền?
16. **Locale:** Ngày, dấu thập phân, phần trăm và điểm phần trăm rõ?

### 23.3. Tái lập và vận hành

17. **Environment:** Python/R và dependencies có lockfile?
18. **Manifest:** Run ID, period, as-of, snapshot, code version và validation được lưu?
19. **Publish:** Artifact versioned; latest chỉ cập nhật sau QA?
20. **Idempotency:** Retry không tạo email/artifact trùng hoặc thay kỳ?
21. **Backfill/restatement:** Có cách lưu phiên bản và giải thích sửa số lịch sử?
22. **Scheduler:** Chờ upstream, timeout, retry hữu hạn và concurrency lock?
23. **Monitoring:** Freshness, coverage, runtime, failure và publish status có alert?
24. **Security:** Least privilege, secrets manager, PII minimization và access control?
25. **Ownership:** Có owner, người duyệt, người nhận và phương án xử lý khi job fail?

**Chỉ publish khi các kiểm tra bắt buộc đạt.** Nếu một metric quan trọng không đủ dữ liệu, báo cáo phải dừng hoặc gắn trạng thái provisional theo policy đã duyệt; không tự lấp bằng 0 để đủ hình.

## 24. Bài tập thực hành

**Quy ước:** Các bài tính dùng bộ số tổng hợp tại mục 4: kỳ trước Organic **6.000 sessions/420 bookings**, Paid **4.000/160**; kỳ hiện tại Organic **5.000/375**, Paid **7.000/315**. Các bài về pipeline giả định bảng nguồn có grain business_date × channel, timezone Asia/Ho_Chi_Minh và snapshot final. Không có dữ liệu doanh nghiệp thật.

**Bài 1 — Định nghĩa báo cáo.** Viết ba câu hỏi cần chốt trước khi quyết định định dạng HTML/PDF/spreadsheet.

**Bài 2 — Tái lập ba lớp.** Nêu khác biệt giữa tái lập phép tính, dữ liệu và môi trường.

**Bài 3 — Kỳ nửa mở.** Khoảng [2026-12-08, 2026-12-15) gồm những ngày nào? Vì sao tốt hơn khoảng có hai đầu đều inclusive khi ghép kỳ?

**Bài 4 — Booking tổng.** Tính tổng booking kỳ trước và kỳ hiện tại.

**Bài 5 — Sessions tổng.** Tính tổng sessions hai kỳ.

**Bài 6 — Booking/session.** Tính tỷ lệ tổng mỗi kỳ và thay đổi theo điểm phần trăm.

**Bài 7 — Tăng trưởng.** Tính thay đổi booking tuyệt đối và tương đối.

**Bài 8 — Theo kênh.** Tính booking/session Organic và Paid của từng kỳ.

**Bài 9 — Trung bình sai.** Vì sao không lấy trung bình đơn giản của 7,00% và 4,00% để ra rate tổng kỳ trước?

**Bài 10 — Snapshot.** Nếu cùng code nhưng snapshot đổi, có nên dùng lại run ID cũ? Giải thích.

**Bài 11 — Grain.** Nguồn có hai dòng cho cùng business_date × channel. Pipeline nên làm gì trước khi tính KPI?

**Bài 12 — Missing vs zero.** Một ngày không có row Paid. Có thể tự điền sessions=0 không? Cần điều kiện gì?

**Bài 13 — Parameter binding.** Vì sao không ghép trực tiếp ngày và snapshot ID vào chuỗi SQL?

**Bài 14 — Validation.** Kể bốn kiểm tra data contract cần chạy trước transform.

**Bài 15 — Retry.** Job chạy lại sau lỗi tạm thời nhưng vẫn cùng kỳ/snapshot/code. Cần giữ những tham số nào để kết quả nhất quán?

**Bài 16 — Backfill.** Dữ liệu kỳ cũ được sửa sau khi báo cáo đã publish. Cần phát hành thế nào?

**Bài 17 — Atomic publish.** Vì sao không cập nhật latest pointer trước khi chart, HTML và manifest được kiểm?

**Bài 18 — Manifest.** Nêu ít nhất sáu trường metadata nên lưu để tái tạo một run.

**Bài 19 — Environment.** Nêu một cách khóa dependency cho Python và một cách cho R.

**Bài 20 — Failure policy.** Coverage thiếu một ngày nhưng script vẫn render được chart. Có nên publish? Hãy nêu hành động phù hợp.

**Bài 21 — Security.** Kể ba cách bảo vệ credentials/PII trong pipeline.

**Bài 22 — R Markdown.** Tại sao nên truyền tham số kỳ từ script gọi thay vì để template tự dùng ngày hiện tại?

**Bài 23 — Regression test.** Với fixture kỳ mẫu, nêu ba giá trị có thể dùng để phát hiện logic KPI bị đổi ngoài ý muốn.

**Bài 24 — Idempotency.** Nếu scheduler retry và gửi email hai lần cho cùng run, cần bổ sung cơ chế nào?

**Bài 25 — Báo cáo quyết định.** Viết một đoạn 4–6 câu tóm tắt KPI mẫu, data-as-of, snapshot, giới hạn và hành động tiếp theo.

## 25. Đáp án và ghi nhớ

### 25.1. Đáp án

1. **Ai đọc?**; **quyết định gì?**; **KPI/kỳ/mẫu số nào?** Định dạng chỉ được chọn sau khi rõ nhu cầu.
2. **Phép tính:** cùng code và input cho cùng kết quả; **dữ liệu:** tái lấy đúng snapshot; **môi trường:** runtime/dependencies tương thích.
3. Gồm ngày **08, 09, 10, 11, 12, 13, 14/12**. End-exclusive tránh ngày ranh giới bị tính hai lần khi ghép các kỳ liền nhau.
4. Kỳ trước `420+160=\boxed{580}`; kỳ hiện tại `375+315=\boxed{690}`.
5. Kỳ trước `6.000+4.000=\boxed{10.000}`; kỳ hiện tại `5.000+7.000=\boxed{12.000}`.
6. Kỳ trước `580/10.000=\boxed{5,80\%}`; kỳ hiện tại `690/12.000=\boxed{5,75\%}`; chênh `\boxed{-0,05\ pp}`.
7. Booking tăng `690-580=\boxed{110}`; tương đối `110/580\times100\%\approx\boxed{18,97\%}`.
8. Organic: `420/6.000=7,00\%` và `375/5.000=7,50\%`. Paid: `160/4.000=4,00\%` và `315/7.000=4,50\%`.
9. Mẫu số hai kênh khác nhau; rate tổng là `(420+160)/(6.000+4.000)=5,80\%`, không phải trung bình không trọng số 5,50%.
10. **Không.** Snapshot là đầu vào; snapshot đổi thì run ID và manifest phải đổi để truy nguyên.
11. **Dừng validation** và xác định nguồn có duplicate thật, join fanout hay grain chưa đúng. Không tự cộng hoặc xóa dòng nếu chưa biết quy tắc.
12. **Không tự điền 0.** Chỉ dùng zero khi source contract xác nhận channel không hoạt động và partition đầy đủ; missing partition phải fail hoặc gắn trạng thái chưa hoàn chỉnh.
13. Parameter binding tách dữ liệu khỏi SQL, tránh injection, lỗi quoting và chuyển kiểu; cũng giúp truy vấn được kiểm và tái lập.
14. Ví dụ: schema/cột; null; type/range; unique grain; date/channel coverage; non-negative counts; snapshot final.
15. Giữ **start/end, timezone, as-of, snapshot ID, code/query version, dependency version**; retry không tự tính lại kỳ theo ngày hiện tại.
16. Phát hành **restatement version mới**, lưu artifact cũ, snapshot mới, code/query version, lý do và link tới bản thay thế; không âm thầm ghi đè.
17. Nếu latest cập nhật sớm, người đọc có thể mở artifact thiếu hoặc không nhất quán. Chỉ cập nhật pointer sau khi tất cả artifact và manifest đạt QA.
18. Ví dụ: report name/run ID, kỳ, timezone, as-of, snapshot/watermark, code/query version, runtime, dependency lock hash, row/date counts, validation results, created_at và checksum.
19. Python: lockfile như **uv.lock**; R: **renv.lock** với restore từ lock.
20. **Không publish** như báo cáo hoàn chỉnh. Kiểm nguồn/partition, retry hoặc phát hành trạng thái lỗi/provisional theo policy; không thay missing bằng 0.
21. Dùng secret manager/env runtime; tài khoản DB read-only least privilege; aggregate/minimize PII và kiểm ACL người nhận; không ghi secret vào log/manifest.
22. Để retry cùng run dùng **cùng kỳ và cutoff**; template chỉ render dữ liệu đã kiểm, không tự chuyển kỳ theo đồng hồ.
23. Ví dụ: sessions trước **10.000**, bookings trước **580**, bookings hiện tại **690**, booking delta **110**, rate change **−0,05 pp**.
24. Dùng **idempotency key/run ID** để kiểm trạng thái gửi; notification service ghi nhận đã gửi và không gửi lại cùng run.
25. Một đoạn tốt nêu rõ kỳ 08–14/12/2026 so với 01–07/12/2026, booking **580→690 (+18,97%)**, sessions **10.000→12.000**, booking/session **5,80→5,75% (−0,05 pp)**. Ghi data-as-of **15/12/2026 08:00 Asia/Ho_Chi_Minh** và snapshot ID. Nêu đây là số mô tả, không chứng minh nguyên nhân. Chỉ publish khi coverage/validation đạt; nếu không, báo trạng thái lỗi và giao owner xử lý.

### 25.2. Ghi nhớ

- **Tự động hóa chỉ khuếch đại chất lượng của quy trình:** định nghĩa sai sẽ tạo báo cáo sai đều đặn.
- Báo cáo tái lập cần giữ **code, data snapshot, parameters và runtime/dependencies**.
- Chọn **người đọc, quyết định, KPI, grain, timezone và cutoff** trước khi lập lịch.
- Dùng **parameterized SQL**, validation schema/grain/coverage và công thức KPI có thể kiểm.
- Tách **extract, validate, transform, render, publish và monitor**; lỗi validation phải chặn publish.
- Python có thể kết hợp **pandas, SQLAlchemy, Matplotlib, Jinja2**; R có thể dùng **DBI, dplyr, ggplot2, R Markdown/Quarto**. Cả hai đều cần lock dependency.
- Versioned artifacts, manifest, checksum, run ID và restatement giúp truy nguyên thay đổi.
- Retry phải idempotent; backfill là run riêng; latest pointer chỉ đổi sau QA.
- Bảo vệ secrets, PII và quyền người nhận; không gửi dữ liệu vượt nhu cầu.
- Báo cáo tự động vẫn cần **owner, monitoring, decision rules và người chịu trách nhiệm** khi nguồn hoặc kết quả bất thường.





