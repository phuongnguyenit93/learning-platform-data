# Thiết lập data quality report và cơ chế theo dõi vấn đề

Trong **DATA_ANALYTICS**, nhóm phân tích chuyển câu hỏi kinh doanh thành kế hoạch sử dụng dữ liệu, dùng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo, từ đó đưa ra khuyến nghị có căn cứ. Nhưng một phép tính hoặc mô hình đúng thuật toán vẫn có thể dẫn đến quyết định sai khi dữ liệu đầu vào bị trùng, thiếu, đến muộn hoặc không đại diện cho nhóm được hỏi.

Một **data quality report** (báo cáo chất lượng dữ liệu) là bản ghi có thể tái lập về **những quy tắc đã kiểm tra, kết quả, mức sai lệch và phạm vi ảnh hưởng** tại một thời điểm. **Cơ chế theo dõi vấn đề** (*data quality issue management*) chuyển những kết quả bất thường thành công việc có người chịu trách nhiệm, mức ưu tiên, thời hạn, bằng chứng xác minh và cách ngăn tái phát.

Bài học thuộc chương **Chất lượng dữ liệu** này hướng dẫn thiết lập cả báo cáo và quy trình xử lý. **Tất cả số liệu, tên bảng, mã issue, ngưỡng và thời hạn dưới đây đều là giả định dùng để học**, không phải dữ liệu của một doanh nghiệp hay SLA áp dụng mặc định.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **quy tắc chất lượng** (*rule*), **kết quả kiểm tra** (*check run*), **báo cáo** (*report*), **cảnh báo** (*alert*) và **vấn đề cần xử lý** (*issue*).
2. Xác định đúng tập dữ liệu, grain, thời gian, nguồn đối soát và các chiều chất lượng cần đo.
3. Thiết kế rule có **tử số, mẫu số, ngưỡng, owner, mức nghiêm trọng và điều kiện chặn công bố KPI**.
4. Tính các chỉ số lỗi, đọc báo cáo, tránh cộng trùng vi phạm và suy luận quá phạm vi dữ liệu.
5. Vận hành quy trình phát hiện → phân loại → điều tra → khắc phục → xác minh → đóng issue.
6. Liên hệ chất lượng dữ liệu với EDA, phân khúc, kiểm định, A/B testing, dự báo và khuyến nghị kinh doanh.

## 2. Chất lượng dữ liệu phải gắn với mục đích sử dụng

Một bảng có 99% trường không null chưa chắc đủ tốt: phần thiếu có thể tập trung vào khách hàng thuộc một khu vực quan trọng. Một bảng khác có mọi ID hợp lệ nhưng bị nhân bản sau phép JOIN. Vì vậy không có một điểm số tổng hợp duy nhất đủ để thay cho đánh giá theo từng quyết định.

| Chiều chất lượng | Câu hỏi cần hỏi | Ví dụ phép kiểm |
| --- | --- | --- |
| **Completeness** (độ đầy đủ) | Dữ liệu cần thiết có hiện diện không? | Mã đặt thuê không null; tỷ lệ thiếu kênh không vượt ngưỡng |
| **Uniqueness** (tính duy nhất) | Một đơn vị bị lặp quá số dòng cho phép không? | Một lượt đặt chỉ có một dòng trong bảng snapshot |
| **Validity** (tính hợp lệ) | Giá trị có thuộc miền hoặc định dạng quy định? | Trạng thái thuộc requested/confirmed/cancelled |
| **Consistency** (tính nhất quán) | Cùng khái niệm có giống nhau giữa nguồn/kỳ? | Mã trạng thái, múi giờ và cách xác định ngày thống nhất |
| **Integrity** (toàn vẹn tham chiếu) | Các quan hệ khóa có hợp lệ? | Lượt đặt tham chiếu đến khách hàng tồn tại nếu nghiệp vụ yêu cầu |
| **Freshness / timeliness** | Dữ liệu có đủ mới và kịp giờ công bố? | Snapshot ngày trước hoàn tất trước 08:00 |
| **Reconciliation** (đối soát) | Tập đối tượng có khớp nguồn chuẩn độc lập? | ID trong snapshot so với sổ giao dịch cùng kỳ |
| **Accuracy** (độ chính xác) | Giá trị có phản ánh nguồn chuẩn hoặc sự thật? | Số tiền được xác minh với bản ghi thanh toán |
| **Coverage/representativeness** | Dữ liệu có đại diện cho tổng thể cần kết luận? | Dữ liệu web không tự đại diện cho cả web lẫn app |

**Validity khác accuracy:** trạng thái “confirmed” hợp lệ về định dạng nhưng vẫn có thể sai với giao dịch thực. **Completeness khác coverage:** bảng có đủ cột vẫn có thể bỏ sót cả kênh app. Chỉ số chất lượng phải gắn với cách dùng; phép kiểm đạt yêu cầu cho báo cáo tổng đơn có thể chưa đủ cho phân tích hiệu quả chiến dịch.

### Năm khái niệm vận hành

- **Rule:** đặc tả logic kiểm tra ổn định, chẳng hạn “booking_id không được null”.
- **Check run/result:** kết quả thực thi một rule trên **một snapshot và thời điểm xác định**.
- **Data quality report:** báo cáo tổng hợp kết quả, xu hướng và tác động tới KPI.
- **Alert:** tín hiệu gửi tới người hoặc hệ thống khi một điều kiện cảnh báo xảy ra.
- **Issue:** hồ sơ một vấn đề cần xử lý, có owner, bằng chứng, mức ưu tiên và trạng thái. **Một issue có thể liên quan nhiều rule FAIL**, không nhất thiết tạo một issue cho mỗi cảnh báo.

## 3. Xác định dataset, grain và kỳ đánh giá trước khi viết rule

Giả sử một nền tảng đặt thuê có bảng tổng hợp theo ngày **booking_activity_snapshot**. Bảng này dùng để tính số lượt đặt, tỷ lệ được xác nhận, phân khúc và làm dữ liệu đầu vào cho dự báo.

**Grain mong muốn:** một dòng cho mỗi `booking_id` duy nhất trong bản snapshot chuẩn hóa. Bản ghi thô có thể chứa các sự kiện lặp lại hoặc cập nhật trạng thái; việc có nhiều dòng trên một ID ở nguồn sự kiện không nhất thiết là lỗi, nhưng sẽ là lỗi nếu chúng bị giữ nguyên ở bảng có quy định một dòng/một lượt đặt.

| Trường | Ý nghĩa | Quy tắc dự kiến |
| --- | --- | --- |
| `booking_id` | Mã lượt đặt | Bắt buộc, không null, duy nhất sau chuẩn hóa |
| `customer_id` | Khách tạo lượt đặt | Cần cho phân tích theo người dùng; sử dụng theo quyền dữ liệu |
| `created_at` | Thời điểm tạo lượt đặt | Timestamp hợp lệ, có quy ước múi giờ |
| `booking_status` | Trạng thái ở thời điểm chốt snapshot | Chỉ có requested, confirmed hoặc cancelled |
| `channel` | Kênh tiếp cận | Theo dõi tỷ lệ không xác định, không tự gán null thành organic |
| `event_day_local` | Ngày nghiệp vụ của lô | Ngày theo Asia/Ho_Chi_Minh |
| `ingested_at` | Thời điểm hệ thống nhận bản ghi | Phục vụ kiểm tra độ trễ và truy vết |

**Nguồn đối soát giả định:** `booking_registry` có tập ID các lượt đặt được tạo trong cùng ngày. Tên bảng chỉ minh họa. Muốn đối soát đúng, hai nguồn phải dùng cùng điều kiện lọc, định nghĩa “đã tạo”, trạng thái và thời điểm chốt.

**Hợp đồng kiểm tra cho ví dụ:**

- Ngày nghiệp vụ **03/11/2026**, múi giờ **Asia/Ho_Chi_Minh**.
- Raw snapshot được phân lô theo `event_day_local`. Các dòng có `created_at` sai vẫn nằm trong **mẫu kiểm tra lỗi**, không âm thầm bị loại trước khi đo.
- Mỗi `booking_id` chỉ xuất hiện một lần ở **bảng đầu ra hợp lệ**; bảng raw có thể cần khử trùng theo quy tắc nghiệp vụ.
- Lô phải sẵn sàng trước **08:00 ngày 04/11/2026** để dashboard nhận kết quả.
- Người sở hữu dashboard cần biết **khi nào phải chặn công bố chỉ số**, khi nào có thể dùng một phần dữ liệu với nhãn giới hạn.

Cần ghi rõ **snapshot ID**, ngày nghiệp vụ, thời gian tải, phiên bản rule và owner. Nếu thiếu các trường này, việc chạy lại sau khi dữ liệu được backfill có thể cho kết quả khác mà không biết nguyên nhân.

## 4. Thiết kế quy tắc kiểm tra có thể đo và giám sát

Mỗi rule cần có: `rule_id`, `version`, nguồn, grain, kỳ áp dụng, công thức, ngưỡng, mức nghiêm trọng, owner, cách cảnh báo và hành động khi không đạt.

**Ví dụ phân loại:**

| Rule | Phép kiểm | Ngưỡng giả định | Hành động khi không đạt |
| --- | --- | --- | --- |
| ID không null | Số dòng `booking_id` rỗng | Bằng 0 | Chặn KPI theo lượt đặt; điều tra nguồn |
| Dòng thừa do trùng ID | Tỷ lệ dòng có ID vượt quá một bản ghi/ID | Không quá 0,2% | Chặn hoặc tái xử lý trước khi tính tổng |
| Trạng thái hợp lệ | Tỷ lệ dòng có status ngoài miền | Không quá 0,5% | Hạn chế các KPI theo trạng thái |
| Kênh không xác định | Tỷ lệ `channel` null | Không quá 5% | Cảnh báo và giới hạn phân tích theo kênh |
| Thời gian hợp lệ | Số dòng `created_at` thiếu/sai | Bằng 0 | Chặn phân tích cohort/thời gian |
| Đối soát ID | Tỷ lệ ID nguồn chuẩn xuất hiện trong snapshot | Ít nhất 99,5% | Chặn KPI quan trọng nếu không giải thích được |
| Đúng hạn | Snapshot hoàn thành trước 08:00 | Trễ 0 phút | Cảnh báo/chặn cập nhật theo chính sách |

Các ngưỡng là **giả định để minh họa quy trình**, không phải “chuẩn ngành”. Phải chốt dựa trên mức ảnh hưởng, khả năng phát hiện lỗi, dữ liệu lịch sử và quyết định sử dụng chỉ số. Không sửa ngưỡng sau khi xem một lô dữ liệu chỉ để biến FAIL thành PASS.

### Định nghĩa công thức chặt chẽ

Với \(N\) là số dòng thô, \(L\) là số dòng có ID null, \(U\) là số ID khác null **phân biệt**, ta có:

\[
\text{Null ID rate} = \frac{L}{N}\times100\%.
\]

Số **dòng dư do ID lặp** là \(D=N-L-U\); khi \(N>L\), tỷ lệ dòng thừa tính trên các dòng có ID là:

\[
\text{Duplicate excess rate} = \frac{D}{N-L}\times100\%.
\]

Tỷ lệ trên **khác** tỷ lệ dòng thuộc nhóm ID bị lặp. Dictionary của rule phải định nghĩa rõ mẫu số và cách đếm; các số phần trăm không thể cộng tùy ý.

Nếu nguồn chuẩn có \(E\) ID và hai nguồn khớp được \(M\) ID, khi \(E>0\):

\[
\text{Matched-ID coverage} = \frac{M}{E}\times100\%.
\]

Cần đo thêm ID **chỉ có ở nguồn phân tích** nhưng không thuộc nguồn chuẩn. Một tỷ lệ coverage cao chưa bảo đảm không có bản ghi sai hoặc nhân bản trong nguồn phân tích.

## 5. Ví dụ báo cáo chất lượng một ngày

**Dữ liệu giả định cho kỳ 03/11/2026** với giờ hoàn tất lúc **08:20 ngày 04/11/2026**:

| Quan sát | Giá trị | Cách diễn giải |
| --- | ---: | --- |
| Tổng dòng thô | **10.000** | Sau tải lô, trước chuẩn hóa |
| Dòng ID null | **50** | 0,50% trên 10.000 |
| ID khác null phân biệt | **9.850** | Có 9.950 dòng ID khác null |
| Dòng dư do trùng ID | **100** | 9.950 − 9.850 |
| Dòng có trạng thái không hợp lệ | **80** | 0,80% dòng thô |
| Dòng thiếu `channel` | **600** | 6,00% dòng thô |
| Dòng `created_at` thiếu/sai | **20** | 0,20% dòng thô |
| ID khác nhau trong nguồn chuẩn | **10.200** | Cùng kỳ và định nghĩa |
| ID giao nhau giữa hai nguồn | **9.800** | Sau so sánh hai tập khóa |
| ID snapshot không có trong nguồn chuẩn | **50** | 9.850 − 9.800 |
| ID nguồn chuẩn chưa xuất hiện trong snapshot | **400** | 10.200 − 9.800 |
| Giờ lô hoàn tất | **08:20** | Trễ 20 phút so với hạn 08:00 |

**Lưu ý về phép đếm:** cùng một dòng có thể vừa thiếu kênh, vừa có trạng thái sai, và cũng có ID trùng. Không được cộng 50 + 100 + 80 + 600 + 20 rồi kết luận có 850 “dòng lỗi duy nhất”. Nếu muốn đếm số dòng vi phạm ít nhất một rule, phải lấy **hợp tập bản ghi lỗi** với khóa hoặc định danh dòng nhất quán.

Tính kết quả:

\[
\begin{aligned}
\text{Null ID} &= 50/10\,000 = 0{,}50\%,\\
\text{Duplicate excess} &= 100/9\,950 \approx 1{,}01\%,\\
\text{Invalid status} &= 80/10\,000 = 0{,}80\%,\\
\text{Missing channel} &= 600/10\,000 = 6{,}00\%,\\
\text{Matched-ID coverage} &= 9\,800/10\,200 \approx 96{,}08\%.
\end{aligned}
\]

“Matched-ID coverage” đo tỷ lệ ID có mặt trong **nguồn chuẩn theo cùng phạm vi**, **không phải** tỷ lệ đại diện cho toàn bộ khách hàng hoặc tỷ lệ đặt thuê thành công. Một khách có thể tạo nhiều lượt đặt nên thiếu 400 ID không có nghĩa thiếu 400 khách.

### Data quality report sau khi áp ngưỡng

| Rule ID | Ngưỡng | Thực tế | Kết quả | Mức ưu tiên ban đầu |
| --- | --- | ---: | --- | --- |
| `DQ-001` ID null | = 0 dòng | 50 | **FAIL** | P1 |
| `DQ-002` Dòng dư trùng ID | ≤ 0,2% | 1,01% | **FAIL** | P1 |
| `DQ-003` Trạng thái không hợp lệ | ≤ 0,5% | 0,80% | **FAIL** | P2 |
| `DQ-004` Kênh thiếu | ≤ 5% | 6,00% | **FAIL** | P2 |
| `DQ-005` Timestamp thiếu/sai | = 0 dòng | 20 | **FAIL** | P1 |
| `DQ-006` Khớp ID nguồn chuẩn | ≥ 99,5% | 96,08% | **FAIL** | P1 |
| `DQ-007` Độ trễ so với hạn | ≤ 0 phút | 20 phút | **FAIL** | P2 |

Theo **chính sách giả định** chặn công bố nếu bất kỳ rule P1 nào FAIL, lô này có trạng thái **BLOCKED_FOR_KPI_PUBLICATION**. Nghĩa là **chưa đủ điều kiện tính/công bố KPI trên dữ liệu này**; vẫn giữ dữ liệu thô và báo cáo lỗi để điều tra. Không tự xóa bản ghi hoặc suy rằng mọi lỗi đều cùng một nguyên nhân.

### Metadata bắt buộc của báo cáo

~~~text
report_id: DQR-2026-11-03-01
business_date: 2026-11-03
timezone: Asia/Ho_Chi_Minh
dataset: booking_activity_snapshot
expected_grain: one_row_per_booking_id
dataset_snapshot_id: SNAPSHOT-EXAMPLE-001
check_run_id: CHECK-EXAMPLE-001
rule_set_version: 1.0.0
evaluated_at: 2026-11-04 08:25 +07:00
required_ready_at: 2026-11-04 08:00 +07:00
source_of_truth: booking_registry
overall_status: BLOCKED_FOR_KPI_PUBLICATION
owner: data-quality-owner  # vai trò minh họa
affected_consumers:
  - daily_booking_dashboard
  - booking_forecast_input
issue_ids:
  - DQI-101
  - DQI-102
  - DQI-103
~~~

Các mã là **minh họa**, chưa phải bản ghi có thật. Khi chạy lại sau sửa lỗi, giữ bản report/check run cũ, tạo **run mới** gắn với snapshot, thời điểm và dữ liệu đã thay đổi. Nhờ vậy có thể so sánh kết quả ban đầu với dữ liệu được công bố lại.

## 6. Tính báo cáo kiểm tra bằng Python

Ví dụ dùng **pandas** trên các số tổng hợp đã nêu. Trong dự án thực, số đếm phải được sinh từ truy vấn có phiên bản, so sánh hai **tập ID**, xác nhận logic chọn bản ghi và kiểm tra dữ liệu nguồn. Đoạn code này **kiểm tra nhất quán phép tính minh họa**, không thay thế đối soát.

~~~python
from datetime import datetime
from zoneinfo import ZoneInfo

import pandas as pd

observed = {
    "raw_rows": 10_000,
    "null_id_rows": 50,
    "distinct_nonnull_ids": 9_850,
    "invalid_status_rows": 80,
    "missing_channel_rows": 600,
    "invalid_created_at_rows": 20,
    "expected_ids": 10_200,
    "matched_ids": 9_800,
    "unexpected_ids": 50,
}

n = observed["raw_rows"]
nonnull = n - observed["null_id_rows"]
distinct_ids = observed["distinct_nonnull_ids"]
expected_ids = observed["expected_ids"]
matched_ids = observed["matched_ids"]
duplicate_excess = nonnull - distinct_ids

# Kiểm tra số tổng hợp trước khi lập báo cáo.
assert n > 0 and expected_ids > 0
assert 0 <= distinct_ids <= nonnull
assert 0 <= matched_ids <= min(distinct_ids, expected_ids)
assert matched_ids + observed["unexpected_ids"] == distinct_ids
assert duplicate_excess == 100

tz = ZoneInfo("Asia/Ho_Chi_Minh")
deadline = datetime(2026, 11, 4, 8, 0, tzinfo=tz)
completed = datetime(2026, 11, 4, 8, 20, tzinfo=tz)
late_minutes = max(0.0, (completed - deadline).total_seconds() / 60)

# Tỷ lệ dùng đơn vị %, ví dụ 0.5 nghĩa là 0.5%.
actuals = {
    "DQ-001": observed["null_id_rows"],
    "DQ-002": 100 * duplicate_excess / nonnull,
    "DQ-003": 100 * observed["invalid_status_rows"] / n,
    "DQ-004": 100 * observed["missing_channel_rows"] / n,
    "DQ-005": observed["invalid_created_at_rows"],
    "DQ-006": 100 * matched_ids / expected_ids,
    "DQ-007": late_minutes,
}

# "le": <= ngưỡng; "ge": >= ngưỡng. Tất cả ngưỡng là giả định.
rules = [
    ("DQ-001", "Null booking_id (rows)", "le", 0.0, "P1"),
    ("DQ-002", "Duplicate excess (%)", "le", 0.2, "P1"),
    ("DQ-003", "Invalid status (%)", "le", 0.5, "P2"),
    ("DQ-004", "Missing channel (%)", "le", 5.0, "P2"),
    ("DQ-005", "Invalid created_at (rows)", "le", 0.0, "P1"),
    ("DQ-006", "Matched-ID coverage (%)", "ge", 99.5, "P1"),
    ("DQ-007", "Late completion (minutes)", "le", 0.0, "P2"),
]

rows = []
for rule_id, label, operator, threshold, severity in rules:
    value = actuals[rule_id]
    passed = value <= threshold if operator == "le" else value >= threshold
    rows.append({
        "rule_id": rule_id,
        "metric": label,
        "actual": round(value, 2),
        "operator": operator,
        "threshold": threshold,
        "severity": severity,
        "status": "PASS" if passed else "FAIL",
    })

report = pd.DataFrame(rows)
critical_failure = (
    (report["severity"] == "P1") & (report["status"] == "FAIL")
).any()

publish_status = (
    "BLOCKED_FOR_KPI_PUBLICATION"
    if critical_failure else "ELIGIBLE_UNDER_DEFINED_GATES"
)
print(report.to_string(index=False))
print("Duplicate excess rows:", duplicate_excess)          # 100
print("Expected IDs missing:", expected_ids - matched_ids)  # 400
print("Quality gate:", publish_status)
~~~

**Đầu ra kỳ vọng:** cả bảy rule FAIL theo ngưỡng giả định; số dòng thừa ID là **100**, số ID nguồn chuẩn chưa có trong snapshot là **400**, và lô bị chặn công bố KPI.

### Cần có trạng thái thứ ba và thứ tư

Ngoài **PASS** và **FAIL**, hệ thống cần xử lý ít nhất:

- **ERROR:** phép kiểm không chạy được vì lỗi SQL/job/quyền truy cập.
- **NOT_EVALUATED:** chưa có nguồn chuẩn, chưa có điều kiện đánh giá hoặc không thể tính do mẫu số bằng 0.

**Không coi ERROR hoặc NOT_EVALUATED là PASS.** Quality gate phải quy định rõ các rule thiết yếu không có kết quả sẽ chặn công bố hay cần người có quyền duyệt ngoại lệ.

Đối với nguồn sự kiện thật, còn cần kiểm tra phép nối một-nhiều, trạng thái theo thời điểm, độ trễ dữ liệu, sự cố thay đổi schema và tỷ lệ thiếu **theo từng nhóm**, thay vì chỉ tính tổng.

## 7. Từ rule FAIL đến issue có người chịu trách nhiệm

Một lần kiểm tra FAIL chưa đủ để xác định nguyên nhân. Alert cần mang theo `check_run_id`, `rule_id`, giá trị, ngưỡng, kỳ, nguồn, snapshot, mức ảnh hưởng và liên kết tới mẫu bản ghi được xử lý theo quyền truy cập.

Ví dụ **issue log giả định** cho cùng lô:

| Issue ID | Bằng chứng | Ảnh hưởng bước đầu | Owner gợi ý | Ưu tiên | Trạng thái |
| --- | --- | --- | --- | --- | --- |
| **DQI-101** | DQ-001, DQ-002, DQ-005 | Khóa/timestamp không đạt; không bảo đảm grain | Data Engineering + Data Steward | P1 | TRIAGED |
| **DQI-102** | DQ-006: 400 ID nguồn chuẩn chưa có, 50 ID ngoài nguồn | KPI số lượt đặt có nguy cơ lệch | Data Steward + owner nguồn giao dịch | P1 | OPEN |
| **DQI-103** | DQ-003, DQ-004, DQ-007 | Phân khúc kênh và giờ cập nhật không đáng tin | Data Engineering + Product Analytics | P2 | OPEN |

Việc **nhóm nhiều rule vào một issue** chỉ là cách điều phối ban đầu, **chưa chứng minh chúng cùng nguyên nhân gốc**. Nếu điều tra thấy ba lỗi khác nhau cần owner khác nhau, tách issue và giữ liên kết tới những check run ban đầu. Ngược lại, nếu một thay đổi pipeline làm hỏng nhiều rule, tránh mở quá nhiều issue trùng nhau.

### Vòng đời xử lý

~~~text
DETECTED
   |
   v
TRIAGED ---> ASSIGNED ---> INVESTIGATING ---> MITIGATING
   |                                              |
   |                                              v
   |                                          VERIFYING
   |                                           /    \
   |                                     PASS /      \ FAIL
   |                                         v        v
   |                                      RESOLVED  INVESTIGATING
   |                                         |
   v                                         v
NOT_ACTIONABLE                             CLOSED
(có lý do)                            (có bằng chứng)
~~~

Các bước bắt buộc để một vấn đề không bị “mất” sau cảnh báo:

1. **Phát hiện:** lưu giá trị, rule, snapshot, thời gian và log chạy.
2. **Phân loại:** xác minh lỗi có thật, ảnh hưởng đến KPI nào, nhóm nào và người ra quyết định nào; phân biệt dữ liệu lỗi với ngưỡng cảnh báo không phù hợp.
3. **Giao xử lý:** có **owner chính**, người hỗ trợ, thời điểm ghi nhận và mốc cập nhật.
4. **Điều tra:** thu thập bằng chứng tái hiện, so sánh kỳ trước, lịch đổi schema, thay đổi ETL/tracking; tách giả thuyết khỏi nguyên nhân đã chứng minh.
5. **Giảm tác động:** chặn hoặc gắn nhãn dashboard, giữ lại kết quả đã chốt cuối cùng với thời gian rõ, hoặc tạm dừng phát dữ liệu có rủi ro.
6. **Khắc phục:** sửa nguồn, logic chuẩn hóa, xử lý trùng, bổ sung dữ liệu thiếu theo nguyên tắc có thể kiểm toán.
7. **Xác minh:** chạy lại trên snapshot mới, đối soát nguồn và kiểm tra các KPI phụ thuộc; không coi “pipeline xanh” là đủ.
8. **Đóng vấn đề và phòng tái phát:** ghi nguyên nhân (nếu xác minh được), hành động, người xác nhận, bằng chứng PASS, thông báo cho người dùng và rule phòng ngừa.

Một issue có thể chuyển sang **WAITING_FOR_SOURCE** khi phụ thuộc nguồn ngoài; việc chờ không có nghĩa đã xử lý xong.

### Mức ưu tiên dựa trên tác động

Ví dụ về **chính sách phản hồi minh họa**, phải được điều chỉnh theo lịch trực và nhu cầu kinh doanh thực tế:

| Mức | Ví dụ tác động | Phản hồi ban đầu | Phản ứng phù hợp |
| --- | --- | --- | --- |
| **P1** | Thiếu ID ảnh hưởng KPI trọng yếu hoặc báo cáo đã gửi có thể gây quyết định sai | Trong 30 phút khi có người trực | Chặn/cảnh báo dữ liệu; chỉ định owner và cập nhật tiến độ |
| **P2** | Sai lệch phân khúc, chậm dữ liệu nhưng có phương án tạm thời | Trong 4 giờ làm việc | Khoanh phạm vi, ưu tiên sửa và theo dõi hạn |
| **P3** | Sai lệch nhỏ chưa ảnh hưởng KPI hiện tại | Trong 2 ngày làm việc | Backlog có owner, mốc rà soát và lý do |

Cần phân biệt **thời gian xác nhận cảnh báo**, **thời gian giảm tác động** và **thời gian sửa xong**. Cam kết nhận P1 trong 30 phút không đồng nghĩa cam kết sửa xong trong 30 phút.

## 8. Điều tra nguyên nhân và cách sửa an toàn

Với lô ví dụ, người xử lý có thể:

1. Chạy lại đúng truy vấn và rule version trên snapshot cũ để **tái hiện 50 ID null, 100 dòng dư**.
2. Kiểm tra lỗi bắt đầu khi nào, có trùng thời điểm triển khai bản code, đổi schema hay sửa logic retry không.
3. So sánh **tập ID** với nguồn chuẩn, không chỉ so hai tổng số: 400 ID thiếu và 50 ID ngoài nguồn có thể đến từ bộ lọc ngày/trạng thái khác nhau.
4. Kiểm tra cụ thể các dòng `created_at` sai, rule chọn bản ghi khi một booking có nhiều sự kiện và độ trễ đồng bộ.
5. Phân tách vấn đề tracking kênh: 600 dòng thiếu `channel` tập trung ở nguồn/phiên bản/nhóm khách nào, có thể hồi phục từ dữ liệu đáng tin không.
6. Sửa tại tầng phù hợp, tái chạy lô theo cùng quy tắc đã duyệt, tạo snapshot/check run mới và so sánh mọi rule.
7. Xem lại các KPI/số liệu đã công bố, ghi chênh lệch và gửi bản đính chính khi cần.

**Không tự xóa mọi dòng trùng:** một bảng event log có thể hợp lệ khi một booking có nhiều sự kiện trạng thái. Nếu bảng đầu ra yêu cầu một dòng mỗi booking, phải có quy tắc chọn trạng thái **tại thời điểm báo cáo**. **Không tự điền channel null thành organic** vì sẽ làm sai phân khúc.

### Nếu KPI đã được công bố sai

Issue cần lưu: bản số ban đầu, nguồn/snapshot/version đã dùng, thời gian công bố, dashboard và quyết định bị ảnh hưởng, kết quả sau chạy lại, người phê duyệt đính chính và cách thông báo. Đừng âm thầm ghi đè lịch sử khiến người khác không thể tái hiện số đã xem trước đó.

## 9. Tự động hóa kiểm tra và theo dõi theo thời gian

Một luồng vận hành thực tế có thể mô tả:

~~~text
Nguồn giao dịch / event logs
             |
             v
  Kiểm tra schema, ID, thời gian nhận
             |
             v
        Snapshot có version
             |
             v
       DQ rules có version
         /            \
      PASS          FAIL / ERROR / NOT_EVALUATED
        |                     |
        v                     v
  Quality gate          Alert + issue log
        |                     |
        v                     v
  Publish KPI         Triage -> sửa -> backfill
        |                     |
        +<--- Xác minh lại ---+
~~~

**Kiểm tra theo lô** bảo vệ một kỳ báo cáo; **giám sát theo ngày/tuần** cho thấy xu hướng và issue lặp lại. Cùng một rule cần theo dõi ở cùng version và phạm vi, nếu không việc so sánh tỷ lệ FAIL qua nhiều tháng có thể sai.

| Chỉ số theo dõi | Ý nghĩa |
| --- | --- |
| **Check fail rate** | Số lượt kiểm tra FAIL / lượt đã đánh giá, cùng rule và phạm vi |
| **Open issues** | Vấn đề đang mở theo mức độ nghiêm trọng và owner |
| **Issue age** | Thời gian kể từ khi issue mở đến thời điểm báo cáo |
| **Time to acknowledge** | Thời gian từ alert tới khi có người xác nhận |
| **Time to mitigate / resolve** | Thời gian giảm tác động và thời gian sửa xong; theo dõi riêng |
| **Recurrence/reopen rate** | Issue tái phát hoặc phải mở lại sau lần đóng |
| **False-alert rate** | Tỷ lệ cảnh báo không cần xử lý; dùng rà soát ngưỡng |
| **Data freshness trend** | Thời gian hoàn tất theo ngày, nhận biết ngày trễ bất thường |
| **Failure by segment** | Tỷ lệ thiếu/trùng/sai theo nền tảng, kênh, khu vực, phiên bản app |

Một số liệu ngày tăng mạnh có thể do kinh doanh tăng trưởng hoặc do ETL nhân bản. Dùng xu hướng lịch sử theo ngày trong tuần/mùa vụ để hỗ trợ phát hiện **volume anomaly**, nhưng vẫn phải đối soát nguyên nhân trước khi bỏ cảnh báo.

## 10. Dùng data quality report để bảo vệ phân tích

**Khám phá dữ liệu (EDA):** trước khi giải thích một đỉnh/đáy của phân phối, kiểm tra dữ liệu có bị chậm, lặp, sai thời gian hay thay đổi schema không. Nên đánh dấu những ngày “chưa đầy đủ” trên biểu đồ.

**Phân khúc:** tỷ lệ thiếu channel 6% ở toàn cục có thể che giấu một nhóm thiếu rất nhiều. Cần phân rã chất lượng theo phân khúc; không bỏ toàn bộ dòng unknown rồi coi mẫu còn lại đại diện cho tổng.

**Kiểm định giả thuyết:** nếu mỗi người dùng có nhiều bản ghi, tăng số dòng do trùng hoặc phép join sẽ làm sai cỡ mẫu và giả định độc lập. Dữ liệu thiếu có hệ thống theo nhóm có thể làm ước lượng thiên lệch dù p-value rất nhỏ.

**A/B testing:** đo riêng completeness của dữ liệu phân bổ, exposure và outcome theo từng nhánh; sự thiếu dữ liệu lệch nhánh có thể làm sai tác động. Phải định nghĩa metric và quy tắc lọc trước khi biết kết quả, không làm sạch mỗi nhóm theo logic khác nhau.

**Dự báo:** thiếu một ngày dữ liệu không đồng nghĩa không có hoạt động ngày đó. Không tự thay dữ liệu thiếu bằng 0, vì sẽ tạo xu hướng giả. Cần theo dõi định nghĩa nhãn, lịch sử, freshness, thời điểm biến có sẵn và chất lượng tập đánh giá theo thời gian/nhóm.

**Khuyến nghị:** nếu rule P1 chưa PASS, kết luận có thể phải hoãn, giới hạn phạm vi hoặc dùng kịch bản có ghi giả định. “Đã sửa dữ liệu” không tự chứng minh một can thiệp kinh doanh sẽ có tác động tốt.

### Quality gate phải theo sản phẩm phân tích

Thiếu `channel` có thể **chặn kết luận theo kênh**, nhưng không nhất thiết chặn tổng lượt đặt nếu các điều kiện liên quan tổng đều PASS. Ngược lại, thiếu 400 ID nguồn chuẩn có thể làm sai ngay cả tổng số lượt. Từng rule nên nêu rõ **những báo cáo, mô hình và quyết định bị ảnh hưởng**.

Ngoại lệ cần có người được phân quyền phê duyệt, lý do, thời hạn và cách theo dõi. Không được đổi một ngoại lệ tạm thời thành bỏ qua rule vô thời hạn.

## 11. Mẫu bàn giao báo cáo chất lượng và issue log

~~~text
TÊN DATASET / PURPOSE / GRAIN:
NGÀY KINH DOANH / MÚI GIỜ / CỬA SỔ:
SNAPSHOT ID / CHECK RUN ID / RULE SET VERSION:
DATA OWNER / BUSINESS OWNER / DATA STEWARD:
NGUỒN ĐỐI SOÁT VÀ THỜI ĐIỂM CHỐT:

A. EXECUTIVE QUALITY SUMMARY
- Trạng thái: PASS / WARNING / BLOCKED / NOT_EVALUATED
- Dữ liệu nào đủ điều kiện công bố? Dữ liệu nào bị chặn?
- KPI và phân khúc chịu tác động; mức sai lệch đã xác minh:
- Giả định và bằng chứng chưa có:

B. RULE RESULTS
- Rule ID/version:
- Tử số / mẫu số / kỳ / phạm vi:
- Giá trị thực tế, ngưỡng, PASS/FAIL/ERROR/NOT_EVALUATED:
- So sánh kỳ trước và theo nhóm:
- Liên kết code, truy vấn và snapshot:

C. ISSUE TRACKER
- Issue ID / severity / owner chính / trạng thái:
- Opened_at / acknowledged_at / due_at / updated_at:
- Bằng chứng và giả thuyết nguyên nhân:
- Giảm tác động / sửa tận gốc / người xác minh:
- Kết quả chạy lại và điều kiện đóng:

D. QUYẾT ĐỊNH
- Công bố / chặn / công bố có điều kiện:
- Người phê duyệt và thời hạn ngoại lệ:
- Bằng chứng hoặc nguồn cần bổ sung:
- Ngày rà soát tiếp theo:
~~~

Báo cáo cho người ra quyết định nên đưa **ảnh hưởng đến KPI** lên đầu; chi tiết truy vấn và dòng lỗi là phần truy vết cho người kỹ thuật. Không xuất định danh cá nhân thô vào báo cáo chia sẻ rộng; lưu bằng chứng theo phân quyền.

### Checklist trước khi công bố

- [ ] Dataset, grain, KPI, kỳ và múi giờ đã được chốt.
- [ ] Rule có cách tính, ngưỡng, version, owner và mức nghiêm trọng.
- [ ] Đã kiểm tra null, trùng, hợp lệ, freshness, đối soát và chất lượng theo nhóm cần thiết.
- [ ] Phân biệt PASS, FAIL, ERROR và NOT_EVALUATED; không coi không chạy được là đạt.
- [ ] Mỗi FAIL có bằng chứng, mức ảnh hưởng và liên kết issue có người phụ trách.
- [ ] Quality gate ghi rõ KPI nào bị chặn hoặc chỉ được dùng có điều kiện.
- [ ] Khi sửa/backfill, giữ bản snapshot và kết quả cũ để đối chiếu.
- [ ] Có thời hạn phản hồi, người phê duyệt và quy tắc đóng/mở lại issue.
- [ ] Các hạn chế về quyền riêng tư và dữ liệu nhạy cảm được tôn trọng.
- [ ] Không suy diễn kết quả rule thành kết luận nhân quả hay giá trị kinh doanh.

## 12. Tự thực hành

**Bài 1 — Đếm lỗi:** Một lô có 10.000 dòng, 50 `booking_id` null và 9.850 ID khác null phân biệt. Hãy tính số dòng dư do trùng, tỷ lệ null và duplicate excess rate theo định nghĩa của bài.

**Bài 2 — Đối soát:** Nguồn chuẩn có 10.200 ID, tập ID snapshot giao với nguồn chuẩn có 9.800 và snapshot có 9.850 ID khác null. Tính số ID thiếu so với nguồn chuẩn, ID ngoài nguồn chuẩn và matched-ID coverage. Có được nói thiếu 400 **khách hàng** không?

**Bài 3 — Thiếu theo nhóm:** `channel` null ở 600/10.000 dòng. Một quản lý yêu cầu xóa hết 600 dòng để tính tỷ lệ chuyển đổi theo kênh. Cần kiểm tra gì và phải cảnh báo điều gì trong báo cáo?

**Bài 4 — Issue:** Ba rule về ID, coverage và freshness cùng FAIL. Có nên mở ba issue không liên quan nhau và đóng ngay khi pipeline chạy xanh? Đề xuất cách xử lý.

**Bài 5 — Quality gate:** Sau sửa, các rule ID, timestamp và đối soát PASS; channel vẫn thiếu 6% so với ngưỡng 5%. Khi nào có thể phát hành **tổng số lượt đặt**? Khi nào không được kết luận hiệu quả theo kênh?

### Gợi ý tự đối chiếu

1. **Bài 1:** Có 9.950 dòng ID không null; dòng dư = **100**; null = **0,50%**; duplicate excess \(100/9\,950\approx1{,}01\%\).
2. **Bài 2:** Thiếu **400 booking ID**, có **50 ID ngoài nguồn chuẩn**; coverage \(9\,800/10\,200\approx96{,}08\%\). **Không** suy ra 400 khách vì một người có thể đặt nhiều lượt.
3. **Bài 3:** Kiểm tra mức thiếu theo kênh/thiết bị/ngày, nguyên nhân và khả năng khôi phục từ nguồn đáng tin, tác động mẫu số/tử số. Giữ nhóm **unknown** và nêu hạn chế nếu chưa đủ bằng chứng.
4. **Bài 4:** Lưu cả ba kết quả; triage xem chúng có chung nguyên nhân hay cần các owner khác nhau. Chỉ đóng khi đã **chạy lại rule, đối soát nguồn và xác minh KPI phụ thuộc**, có bằng chứng và biện pháp ngăn tái phát.
5. **Bài 5:** Có thể dùng số tổng nếu chính sách gate và mọi điều kiện có ảnh hưởng đến tổng đều đạt; phân tích theo kênh phải được chặn hoặc công bố có giới hạn và ngoại lệ được duyệt. Không giả định 6% thiếu là ngẫu nhiên.

## Ghi nhớ

- **Data quality report** cần nêu dataset/kỳ/snapshot/rule, phép đo, ngưỡng, mức sai lệch và tác động tới quyết định.
- **Một số rule PASS không có nghĩa dữ liệu đủ cho mọi bài toán.** Chọn rule và quality gate theo grain, KPI, nhóm và rủi ro.
- **Theo dõi vấn đề là quy trình xử lý có bằng chứng:** phát hiện, phân loại, giao việc, khắc phục, kiểm tra lại, đóng và giám sát tái phát.
- **Giữ lịch sử snapshot và check run** để có thể giải thích số KPI trước và sau khi sửa.
- **Nếu dữ liệu chưa đủ tin, quyết định phù hợp có thể là sửa nguồn, giới hạn suy luận hoặc hoãn kết luận.**

Một cơ chế chất lượng hữu ích giúp đội DATA_ANALYTICS trả lời: **“Đã kiểm tra được gì?”**, **“Sai lệch ảnh hưởng kết luận nào?”**, và **“Ai chịu trách nhiệm bảo đảm dữ liệu đủ tin trước khi hành động?”**
