# Xử lý ngày giờ và chuỗi bằng lubridate, stringr

> **Chương:** Phân tích bằng R  
> **Phạm vi:** DATA_ANALYTICS — chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu; dùng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo, từ đó đưa ra khuyến nghị có căn cứ.

## 1. Bài toán: cùng một đơn thuê có thể bị tính sai ngày và sai nhóm

Trong báo cáo vận hành nền tảng cho thuê, dữ liệu thường có ít nhất hai loại trường khó xử lý:

- **Ngày giờ:** hệ thống lưu sự kiện theo UTC, nhưng báo cáo muốn tính theo ngày/tháng tại Việt Nam. Bản ghi ở ranh giới 00:00 dễ bị xếp nhầm tháng; dữ liệu có ngày không hợp lệ hoặc thiếu thời điểm.
- **Chuỗi:** cùng một kênh có thể được nhập thành `"Paid"`, `" paid "` và `"PAID"`; trạng thái có chữ hoa/thường khác nhau; ghi chú nghiệp vụ có khoảng trắng, dấu tiếng Việt và mã đơn nằm trong văn bản.

Ví dụ, một đơn được tạo lúc **2026-06-30 17:00:00 UTC** tương đương **2026-07-01 00:00:00** theo giờ Việt Nam. Nếu chọn tháng 6 bằng cách nhìn ngày UTC mà không chuyển múi giờ, đơn này bị tính **sai kỳ**. Một đơn có trạng thái `" completed "` có thể bị bỏ khỏi số đơn hoàn tất nếu chỉ so sánh đúng chuỗi `"COMPLETED"`.

Hai thư viện R giúp xử lý các vấn đề này:

- **lubridate:** parse, chuyển và so sánh ngày giờ; tạo mốc kỳ, trích xuất thành phần thời gian; xử lý duration và period.
- **stringr:** chuẩn hóa, phát hiện, trích xuất, thay thế và phân tích chuỗi bằng giao diện nhất quán, hỗ trợ biểu thức chính quy.

**Mục tiêu học tập:** Từ dữ liệu thô, người học có thể tạo các cột thời gian có múi giờ chính xác, lọc kỳ nghiệp vụ, nhận diện thời điểm lỗi; chuẩn hóa chuỗi nhưng giữ giá trị gốc; lấy mã từ ghi chú; đối soát số đơn và giải thích tác động tới KPI, phân khúc và phân tích dữ liệu.

Đây là một bài **phân tích dữ liệu bằng R**, không chỉ là giới thiệu hàm. Mọi thao tác chuyển đổi phải phục vụ **định nghĩa nghiệp vụ**, có kiểm tra chất lượng và có thể tái lập.

## 2. Quy ước nghiệp vụ và các kiểu dữ liệu cần phân biệt

Giả sử câu hỏi của nhóm vận hành là:

> Trong các đơn thuê **được tạo trong tháng 6/2026 theo giờ Việt Nam**, có bao nhiêu đơn **hợp lệ**, bao nhiêu đơn **hủy**, và chúng phân bổ theo kênh nào?

Chốt định nghĩa trước khi viết mã:

| Thành phần | Quy ước cho bài học |
| --- | --- |
| Đơn vị phân tích | Một `order_id` duy nhất; một dòng trên mỗi đơn |
| Trường chọn kỳ | `created_at_utc_raw` — chuỗi ngày giờ hệ thống nguồn khai báo **theo UTC** |
| Múi giờ báo cáo | `Asia/Ho_Chi_Minh` (UTC+07 tại thời điểm ví dụ) |
| Kỳ tháng 6 | `[2026-06-01 00:00 +07, 2026-07-01 00:00 +07)` |
| Đơn hợp lệ | `COMPLETED` hoặc `CONFIRMED`, theo quy ước minh họa |
| Đơn hủy | `CANCELLED` |
| Trạng thái khác | `PENDING`, `REFUNDED`; không tự gộp vào hợp lệ hoặc hủy |
| Kênh đã biết trong dữ liệu | `organic`, `paid`, `seo`, `affiliate` |
| Kênh trống | Nhãn báo cáo `MISSING_KEY`, giữ trong tổng chung |
| Đơn có thời điểm lỗi hoặc thiếu | **Cách ly để kiểm tra**, không tự ép vào tháng 6 |
| Giá trị tiền | `amount_vnd` là giá trị đơn tính bằng VND; không tự đồng nghĩa doanh thu kế toán |
| Dữ liệu đầu vào | Một snapshot giả định đã chốt, không tự cập nhật trong khi phân tích |

**Tất cả dữ liệu và kết quả trong bài là giả định để học**, không phải số liệu thực tế của nền tảng.

Cần phân biệt:

| Kiểu R | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| `character` | Chuỗi ký tự nguồn | `"2026-06-30 16:59:00"` |
| `Date` | Ngày lịch, không chứa giờ/phút/giây | `2026-06-30` |
| `POSIXct` | Một thời điểm cụ thể, có thể biểu diễn ở múi giờ khác nhau | `2026-06-30 23:59:00 +07` |
| `difftime` | Khoảng chênh thời gian đo giữa hai thời điểm | 25 giờ |
| `Period` (lubridate) | Đơn vị theo lịch như tháng, ngày, năm | `months(1)` |
| `Duration` (lubridate) | Khoảng giây chính xác | `dminutes(30)` |

Không nên đổi `POSIXct` sang `Date` quá sớm: một sự kiện lúc **23:59** và một sự kiện lúc **00:00** ở hai ngày sát nhau có thể bị sai kỳ nếu mất múi giờ trước khi phân loại.

## 3. Bộ dữ liệu tự chứa để học và kiểm tra

### 3.1. Bản ghi giả định

Nguồn trả `created_at_utc_raw` dưới dạng chuỗi `YYYY-MM-DD HH:MM:SS` và **quy định rõ tất cả thời điểm đều là UTC**. Giá trị trống là chuỗi rỗng; có một ngày không tồn tại (**31/06**) để luyện kiểm tra lỗi.

| order_id | created_at_utc_raw | channel_raw | status_raw | amount_vnd |
| --- | --- | --- | --- | ---: |
| R101 | 2026-05-31 16:59:00 | organic | COMPLETED | 550.000 |
| R102 | 2026-05-31 17:00:00 | " Organic " | " completed " | 500.000 |
| R103 | 2026-06-02 01:00:00 | PAID | CANCELLED | 200.000 |
| R104 | 2026-06-05 13:30:00 | seo | Confirmed | 400.000 |
| R105 | 2026-06-11 10:00:00 | "Paid " | completed | 800.000 |
| R106 | 2026-06-15 05:00:00 | organic | COMPLETED | 650.000 |
| R107 | 2026-06-20 03:20:00 | affiliate | cancelled | 150.000 |
| R108 | 2026-06-29 16:59:00 | SEO | pending | 300.000 |
| R109 | 2026-06-30 16:59:00 | Organic | COMPLETED | 700.000 |
| R110 | 2026-06-30 17:00:00 | paid | COMPLETED | 900.000 |
| R111 | **2026-06-31 08:00:00** | SEO | COMPLETED | 600.000 |
| R112 | **chuỗi trống** | organic | COMPLETED | 400.000 |
| R113 | 2026-06-01 10:20:00 | **NA** | CONFIRMED | 250.000 |
| R114 | 2026-06-22 02:00:00 | " paid  " | " REFUNDED " | 350.000 |

Dữ liệu ghi chú `detail_raw` chứa mã `order=Rxxx` và mô tả ngắn như `"note=đã trả"`, `"reason=hủy"`. Trường này là **văn bản mô tả**, không phải nguồn sự thật để kết luận trạng thái giao dịch.

### 3.2. Khởi tạo dữ liệu và thư viện

Ví dụ dùng R cùng `lubridate`, `stringr`, `dplyr`, `tibble`. Người học cần cài các gói trong môi trường của mình nếu chưa có; **bài không tự chạy cài đặt hoặc truy cập dữ liệu ngoài**.

~~~r
library(lubridate)
library(stringr)
library(dplyr)
library(tibble)

orders <- tibble(
  order_id = c(
    "R101", "R102", "R103", "R104", "R105", "R106", "R107",
    "R108", "R109", "R110", "R111", "R112", "R113", "R114"
  ),
  created_at_utc_raw = c(
    "2026-05-31 16:59:00",
    "2026-05-31 17:00:00",
    "2026-06-02 01:00:00",
    "2026-06-05 13:30:00",
    "2026-06-11 10:00:00",
    "2026-06-15 05:00:00",
    "2026-06-20 03:20:00",
    "2026-06-29 16:59:00",
    "2026-06-30 16:59:00",
    "2026-06-30 17:00:00",
    "2026-06-31 08:00:00",  # Ngày không hợp lệ.
    "",                     # Thiếu timestamp.
    "2026-06-01 10:20:00",
    "2026-06-22 02:00:00"
  ),
  channel_raw = c(
    "organic", " Organic ", "PAID", "seo", "Paid ",
    "organic", "affiliate", "SEO", "Organic", "paid",
    "SEO", "organic", NA_character_, " paid  "
  ),
  status_raw = c(
    "COMPLETED", " completed ", "CANCELLED", "Confirmed",
    "completed", "COMPLETED", "cancelled", "pending",
    "COMPLETED", "COMPLETED", "COMPLETED", "COMPLETED",
    "CONFIRMED", " REFUNDED "
  ),
  detail_raw = c(
    "order=R101; note=cuối tháng 5",
    "  order=R102;  note=đã   trả  ",
    "order=R103; reason=hủy",
    "order=R104; note=ok",
    "order=R105;  note=ok",
    " order = R106; note=đã trả ",
    "order=R107; reason=cancel",
    "order=R108; note=chờ",
    "order=R109; note=ok",
    "order=R110; note=tháng 7",
    "order=R111; note=ngày sai",
    "",  # Thiếu mô tả.
    " order= R113 ; note=ok ",
    "order=R114; note=refund"
  ),
  amount_vnd = c(
    550000, 500000, 200000, 400000, 800000, 650000, 150000,
    300000, 700000, 900000, 600000, 400000, 250000, 350000
  )
)

stopifnot(nrow(orders) == 14L)
stopifnot(!anyNA(orders$order_id))
stopifnot(!anyDuplicated(orders$order_id))
~~~

**Chưa có cột `created_at` dạng thời gian ở đây.** `created_at_utc_raw` chỉ là chuỗi. Trước khi lọc kỳ, cần parse, ghi nhận lỗi và chuyển đúng múi giờ.

## 4. lubridate: parse chuỗi ngày giờ thành POSIXct

### 4.1. Chọn hàm theo cấu trúc nguồn

Các hàm parse thông dụng:

| Hàm | Cấu trúc thường dùng | Ví dụ |
| --- | --- | --- |
| `ymd()` | Năm–tháng–ngày, trả về Date | `"2026-06-30"` |
| `dmy()` | Ngày–tháng–năm, trả về Date | `"30/06/2026"` |
| `mdy()` | Tháng–ngày–năm, trả về Date | `"06/30/2026"` |
| `ymd_hms()` | Năm–tháng–ngày giờ:phút:giây | `"2026-06-30 16:59:00"` |
| `dmy_hm()` | Ngày–tháng–năm giờ:phút | `"30/06/2026 23:59"` |
| `parse_date_time()` | Nhiều định dạng được **khai báo** bằng `orders` | Nguồn hỗn hợp có hợp đồng rõ |

Trong ví dụ, ngày giờ được khai báo theo **UTC**, do đó:

~~~r
example_utc <- ymd_hms(
  "2026-06-30 16:59:00",
  tz = "UTC"
)

class(example_utc)
# POSIXct, POSIXt
~~~

**Không** dùng `dmy_hms()` cho chuỗi `YYYY-MM-DD` rồi hy vọng thư viện tự đoán chính xác. Cũng không dùng `mdy()` cho dữ liệu nhập theo ngày/tháng. Các chuỗi như `"06/07/2026"` có thể là **6 tháng 7** hoặc **7 tháng 6** nếu không có quy ước nguồn.

### 4.2. Parse toàn bộ cột và đánh dấu lỗi

~~~r
orders <- orders %>%
  mutate(
    # Chuỗi rỗng hoặc toàn khoảng trắng thành NA.
    created_at_text = na_if(
      str_squish(created_at_utc_raw), ""
    ),
    created_at_utc = ymd_hms(
      created_at_text,
      tz = "UTC",
      quiet = TRUE
    ),
    time_parse_failed = (
      !is.na(created_at_text) & is.na(created_at_utc)
    ),
    time_missing = is.na(created_at_text)
  )

bad_times <- orders %>%
  filter(is.na(created_at_utc)) %>%
  select(order_id, created_at_utc_raw,
         time_parse_failed, time_missing)

print(bad_times)

stopifnot(sum(is.na(orders$created_at_utc)) == 2L)
stopifnot(sum(orders$time_parse_failed) == 1L)
stopifnot(sum(orders$time_missing) == 1L)
~~~

Kết quả cần có **R111** (`2026-06-31` là ngày không tồn tại) và **R112** (thiếu thời điểm).

Ở đây `quiet=TRUE` giúp bài tập không in cảnh báo parse lặp lại; **không có nghĩa được phép bỏ qua lỗi**. Bảng `bad_times` phải được kiểm tra và gửi về chủ sở hữu nguồn nếu đây là dữ liệu thật.

**Không tự sửa `2026-06-31` thành `2026-07-01` hoặc `2026-06-30`**: không có bằng chứng nào xác định ngày thật mà hệ thống muốn ghi. Cũng không tự gán R112 về ngày hiện tại. Lỗi parse là lỗi chất lượng dữ liệu, không phải cơ sở để suy đoán.

### 4.3. Khi nguồn có nhiều định dạng

Một nguồn khác có thể gửi cả `"2026-06-30 16:59:00"` và `"30/06/2026 16:59:00"`. Nếu **hợp đồng nguồn** xác nhận hai dạng và cùng múi giờ, có thể dùng `parse_date_time()` với định dạng được khai báo:

~~~r
mixed <- c(
  "2026-06-30 16:59:00",
  "30/06/2026 16:59:00"
)

parsed_mixed <- parse_date_time(
  mixed,
  orders = c("ymd HMS", "dmy HMS"),
  tz = "UTC",
  quiet = TRUE
)

stopifnot(!anyNA(parsed_mixed))
~~~

Đừng tự liệt kê nhiều định dạng `dmy`, `mdy` khi dữ liệu chứa ngày mơ hồ. Ưu tiên **schema hoặc format cố định**; với nguồn có độ tin cậy cao, có thể tách pipeline theo phiên bản thay vì đoán định dạng trên từng bản ghi.

## 5. Múi giờ: with_tz khác force_tz như thế nào?

### 5.1. Cùng một thời điểm có thể hiển thị hai giờ khác nhau

`with_tz()` chuyển cách **biểu diễn cùng một thời điểm** sang múi giờ mới:

~~~r
instant_utc <- ymd_hms(
  "2026-06-30 16:59:00",
  tz = "UTC"
)

instant_vn <- with_tz(
  instant_utc, "Asia/Ho_Chi_Minh"
)

format(
  instant_vn,
  "%Y-%m-%d %H:%M:%S %Z",
  tz = "Asia/Ho_Chi_Minh"
)
# "2026-06-30 23:59:00 +07" (cách viết múi giờ có thể khác)
~~~

Cùng **một instant**, nhưng cách trình bày là 16:59 UTC hoặc 23:59 tại Việt Nam.

Chuyển toàn bộ cột:

~~~r
orders <- orders %>%
  mutate(
    created_at_vn = with_tz(
      created_at_utc, "Asia/Ho_Chi_Minh"
    )
  )

stopifnot(
  as.character(
    orders$created_at_vn[orders$order_id == "R109"],
    tz = "Asia/Ho_Chi_Minh"
  ) == "2026-06-30 23:59:00"
)
~~~

### 5.2. force_tz diễn giải lại nhãn giờ, không phải chuyển giờ

`force_tz(x, zone)` dùng khi **đồng hồ trong dữ liệu gốc vốn là giờ địa phương** nhưng chưa được gán múi giờ đúng. Nó giữ **giờ trên mặt đồng hồ** rồi diễn giải thành một instant mới.

Ví dụ:

~~~r
# Chuỗi này được nguồn khai báo là giờ địa phương Việt Nam.
local_clock <- ymd_hms(
  "2026-06-30 23:59:00",
  tz = "Asia/Ho_Chi_Minh"
)

# Đúng: nguồn đã nói local time nên parse với local timezone.
as.numeric(local_clock) ==
  as.numeric(ymd_hms(
    "2026-06-30 16:59:00", tz = "UTC"
  ))
# TRUE
~~~

Nếu đã parse chuỗi `16:59` theo UTC mà lại dùng `force_tz(..., "Asia/Ho_Chi_Minh")`, ta biến `16:59` thành **16:59 giờ Việt Nam**, tức đổi instant sớm hơn 7 giờ. Trong báo cáo ranh giới tháng, lỗi này làm sai cả ngày và tháng.

| Nghiệp vụ nguồn | Cách làm đúng | Cách làm sai |
| --- | --- | --- |
| Timestamp là **UTC** | Parse với `tz="UTC"`, rồi `with_tz(..., "Asia/Ho_Chi_Minh")` | Parse UTC xong dùng `force_tz` để “chuyển giờ” |
| Timestamp là **giờ địa phương chưa có zone** | Parse bằng timezone địa phương hoặc gán bằng `force_tz` trong điều kiện được xác nhận | Tự coi là UTC khi không có bằng chứng |
| Chuỗi đã có offset `+07:00` | Dùng bộ parser phù hợp, xác minh offset và timezone | Loại offset, giữ đồng hồ rồi đoán zone |

**Quy tắc quan trọng:** Timestamp nên lưu dưới dạng **instant có thể so sánh được** (thường chuẩn UTC), còn việc chọn “ngày kinh doanh” phải dựa trên **múi giờ báo cáo**. Không dựa vào timezone mặc định của máy đang chạy.

## 6. Lọc tháng 6 đúng ranh giới thời gian

Mốc tháng 6 theo giờ Việt Nam:

\[
[\text{2026-06-01 00:00 +07},\ \text{2026-07-01 00:00 +07}).
\]

Tương đương trong UTC:

\[
[\text{2026-05-31 17:00 UTC},\ \text{2026-06-30 17:00 UTC}).
\]

Điều kiện `>= start` và `< end` giúp một sự kiện tại **đúng 00:00 ngày 01/07** thuộc tháng 7, **không** thuộc tháng 6.

~~~r
start_vn <- ymd_hms(
  "2026-06-01 00:00:00",
  tz = "Asia/Ho_Chi_Minh"
)
end_vn <- ymd_hms(
  "2026-07-01 00:00:00",
  tz = "Asia/Ho_Chi_Minh"
)

orders <- orders %>%
  mutate(
    in_june_vn = (
      !is.na(created_at_vn) &
      created_at_vn >= start_vn &
      created_at_vn < end_vn
    )
  )

june_orders <- orders %>%
  filter(in_june_vn)

stopifnot(nrow(june_orders) == 10L)
stopifnot(!anyNA(june_orders$created_at_vn))
~~~

**Đối chiếu ranh giới:**

| order_id | UTC nguồn | Giờ Việt Nam | Thuộc tháng 6 VN? |
| --- | --- | --- | --- |
| R101 | 31/05 16:59 | **31/05 23:59** | Không |
| R102 | 31/05 17:00 | **01/06 00:00** | **Có** |
| R109 | 30/06 16:59 | **30/06 23:59** | **Có** |
| R110 | 30/06 17:00 | **01/07 00:00** | Không |
| R111 | 31/06 08:00 (ngày sai) | **NA** | Không phân loại; điều tra |
| R112 | Chuỗi trống | **NA** | Không phân loại; điều tra |

Trong bộ mẫu **14 bản ghi**:

- **10** đơn thuộc tháng 6 theo giờ Việt Nam.
- **1** đơn hợp lệ thuộc cuối tháng 5 (R101).
- **1** đơn hợp lệ thuộc đầu tháng 7 (R110).
- **2** đơn có timestamp không dùng được (R111, R112).

\[
14=10+1+1+2.
\]

Không gộp hai bản ghi có thời điểm lỗi vào tháng 6 chỉ vì raw string trông giống tháng 6. Nếu chúng là giao dịch thật thuộc tháng 6, số liệu phải được **đính chính sau khi xác minh thời điểm**.

## 7. Trích xuất ngày, giờ, tháng và tạo nhãn kỳ báo cáo

Sau khi có `created_at_vn`, ta có thể thêm cột để phân tích xu hướng:

~~~r
june_orders <- june_orders %>%
  mutate(
    business_date = as_date(created_at_vn),
    business_hour = hour(created_at_vn),
    business_month_start = floor_date(
      created_at_vn, unit = "month"
    ),
    business_weekday = wday(
      created_at_vn,
      label = TRUE,
      week_start = 1
    )
  )

stopifnot(all(
  format(
    june_orders$business_month_start,
    "%Y-%m",
    tz = "Asia/Ho_Chi_Minh"
  ) == "2026-06"
))
~~~

**Ý nghĩa hàm:**

| Hàm | Kết quả | Ứng dụng |
| --- | --- | --- |
| `as_date()` | Ngày lịch, mất giờ/phút/giây | Số đơn theo ngày kinh doanh |
| `hour()` | Giờ 0–23 theo timezone của thời điểm | Phân bố đơn theo khung giờ |
| `day()`, `month()`, `year()` | Thành phần ngày, tháng, năm | Tạo nhãn/kiểm tra |
| `floor_date(x, "month")` | Đầu tháng chứa thời điểm x | Group báo cáo theo tháng |
| `wday(..., week_start=1)` | Thứ trong tuần, tuần bắt đầu thứ Hai | So sánh ngày làm việc/cuối tuần |
| `ceiling_date()` | Ranh giới làm tròn lên | Xây bucket phù hợp khi đã rõ ranh giới |

Không chỉ `group_by(month(created_at_vn))` nếu dữ liệu trải qua nhiều năm: **tháng 6/2025** và **tháng 6/2026** có cùng số tháng là 6 nhưng là hai kỳ khác nhau. Có thể nhóm theo `floor_date(created_at_vn,"month")` hoặc tạo `year` + `month` đầy đủ.

### Ví dụ kiểm tra số đơn theo ngày

~~~r
orders_by_day <- june_orders %>%
  count(business_date, name = "orders") %>%
  arrange(business_date)

print(orders_by_day)
stopifnot(sum(orders_by_day$orders) == 10L)
~~~

Trong bộ mẫu, ngày **01/06** có **2 đơn** (R102 lúc 00:00 và R113 lúc 17:20); các ngày còn lại đã quan sát có **1 đơn** mỗi ngày. Những ngày không có đơn **không tự xuất hiện** trong bảng count. Nếu dashboard cần hiển thị đủ ngày 01–30/06, hãy xây tập ngày từ lịch báo cáo rồi điền số 0 **chỉ khi nguồn đã hoàn chỉnh**; 0 đơn không đồng nghĩa ngày đó thiếu dữ liệu.

### Nhóm theo khung giờ

~~~r
hourly_orders <- june_orders %>%
  count(business_hour, name = "orders") %>%
  arrange(business_hour)
~~~

Khi so sánh giờ mua hàng giữa địa bàn khác nhau, cần chốt liệu `business_hour` được tính theo **giờ địa phương của khách** hay **một múi giờ chung**. Không lấy giờ UTC rồi gọi là “giờ khách Việt Nam”.

## 8. Khoảng thời gian: duration, period và chênh lệch thực

Phân tích thuê lại, SLA xử lý hoặc thời gian giao hàng cần tính khoảng giữa **hai instant**. Nhưng `30 ngày lịch` và `30 \times 24 giờ` không phải lúc nào cũng giống nhau ở các khu vực có điều chỉnh giờ mùa hè.

### 8.1. Chênh lệch thực giữa hai thời điểm

~~~r
started <- ymd_hms(
  "2026-06-15 12:00:00",
  tz = "Asia/Ho_Chi_Minh"
)
finished <- ymd_hms(
  "2026-06-16 13:30:00",
  tz = "Asia/Ho_Chi_Minh"
)

hours_elapsed <- as.numeric(
  difftime(finished, started, units = "hours")
)

stopifnot(hours_elapsed == 25.5)
~~~

Đây là **25,5 giờ trôi qua**. Nếu một SLA là **24 giờ thực**, cần so trên instant và duration, không chỉ trừ hai ngày lịch.

### 8.2. Period và Duration khác nhau

~~~r
period_one_month <- months(1)   # Một tháng lịch.
duration_24_hours <- dhours(24)  # Đúng 24 * 3600 giây.

end_of_january <- ymd("2026-01-31")

# Rollback về ngày hợp lệ cuối tháng tiếp theo.
next_month_anchor <- end_of_january %m+% months(1)
stopifnot(
  as.character(next_month_anchor) == "2026-02-28"
)
~~~

`months(1)` là **một tháng theo lịch**, còn `dhours(24)` là **86.400 giây**. Một tháng có thể có 28, 29, 30 hoặc 31 ngày. Dùng `%m+%` khi doanh nghiệp quy định **cộng tháng với rollback** cho các ngày như 31/01.

**Không thay `months(1)` bằng 30 ngày** nếu nghiệp vụ yêu cầu chu kỳ tháng lịch. Ngược lại, không dùng `months(1)` để đo cửa sổ chính xác 30 × 24 giờ.

### 8.3. Interval và độ dài quan sát

~~~r
window <- interval(started, finished)
elapsed_hours <- as.numeric(
  as.duration(window),
  units = "hours"
)

stopifnot(elapsed_hours == 25.5)
~~~

Khi lọc tháng hoặc cửa sổ `[start,end)`, dùng **điều kiện so sánh tường minh**. Một số phép kiểm tra khoảng bằng lubridate có quy ước ranh giới khác; tránh tự suy rằng mọi cách viết đều loại trừ mốc cuối.

## 9. stringr: chuẩn hóa khoảng trắng và chữ hoa/chữ thường

### 9.1. Các hàm cơ bản

| Hàm | Tác dụng | Ví dụ đầu vào → đầu ra |
| --- | --- | --- |
| `str_trim()` | Xóa khoảng trắng đầu/cuối | `" paid "` → `"paid"` |
| `str_squish()` | Trim và gộp chuỗi khoảng trắng liên tiếp thành một | `"đã   trả"` → `"đã trả"` |
| `str_to_lower()` | Chuyển chữ thường có hỗ trợ locale | `"PAID"` → `"paid"` |
| `str_to_upper()` | Chuyển chữ hoa có hỗ trợ locale | `"completed"` → `"COMPLETED"` |
| `str_detect()` | Kiểm tra có khớp mẫu hay không | Ghi chú chứa `"reason="` |
| `str_extract()` | Lấy phần chuỗi đầu tiên khớp mẫu | Lấy `"R106"` |
| `str_match()` | Lấy toàn mẫu và **nhóm bắt** (capture groups) | Lấy ID sau `"order="` |
| `str_replace_all()` | Thay mọi đoạn khớp | Chuẩn hóa ký tự theo quy tắc |
| `str_split()` | Tách chuỗi theo dấu phân cách | `"a;b"` → `c("a","b")` |
| `str_count()` | Đếm số lần xuất hiện mẫu | Đếm một từ khóa |

`stringr` dùng biểu thức chính quy theo mặc định trong nhiều hàm. Khi muốn tìm **chuỗi literal** chứa các ký tự đặc biệt như `.`, `+`, `(`, hãy dùng **fixed()** hoặc escape đúng, không coi chúng là văn bản thường trong regex.

### 9.2. Giữ cột nguồn và tạo cột sạch

~~~r
orders <- orders %>%
  mutate(
    channel_clean = str_to_lower(
      str_squish(channel_raw),
      locale = "en"
    ),
    status_clean = str_to_upper(
      str_squish(status_raw),
      locale = "en"
    ),
    detail_clean = str_squish(detail_raw),
    channel_report = coalesce(
      channel_clean, "MISSING_KEY"
    )
  )

stopifnot(
  orders$channel_clean[orders$order_id == "R102"] ==
    "organic"
)
stopifnot(
  orders$status_clean[orders$order_id == "R102"] ==
    "COMPLETED"
)
stopifnot(
  orders$channel_report[orders$order_id == "R113"] ==
    "MISSING_KEY"
)
~~~

**Lưu ý hai nguyên tắc chất lượng:**

- Các cột `channel_raw` và `status_raw` vẫn được giữ nguyên, giúp điều tra khi cách chuẩn hóa thay đổi.
- `MISSING_KEY` là nhãn kỹ thuật cho **giá trị NULL** thật, không phải một kênh kinh doanh đã được xác minh. Nếu nguồn phát sinh một mã mới chưa được mapping, không tự biến mã ấy thành MISSING_KEY.

Mã kênh của ví dụ chỉ gồm chữ ASCII, nên dùng `locale="en"` cho việc chuẩn hóa chữ hoa/thường. Khi xử lý **văn bản tiếng Việt**, phải giữ dấu và ký tự Unicode; đừng xóa mọi ký tự ngoài A–Z bằng regex, vì sẽ làm hỏng nội dung như `"hủy"`, `"đã trả"`.

### 9.3. Xử lý giá trị thiếu một cách tường minh

~~~r
missing_channel <- orders %>%
  filter(is.na(channel_raw)) %>%
  select(order_id, channel_raw, channel_report)

print(missing_channel)
stopifnot(nrow(missing_channel) == 1L)
~~~

Với bộ mẫu, chỉ **R113** thiếu channel. Không được dùng `na.omit(orders)` hoặc lọc `!is.na(channel)` trước khi tính tổng đơn, vì R113 vẫn là một đơn thực và có trạng thái CONFIRMED.

Trong pipeline thật, còn có trường hợp chuỗi rỗng `""`, chuỗi chỉ chứa khoảng trắng `"   "`, hoặc mã đặc biệt `"UNKNOWN"`; không phải tất cả được R tự xem là `NA`. Cần quy định cách xử lý theo hợp đồng nguồn, ví dụ:

~~~r
raw <- c(" paid ", "", "   ", NA_character_, "UNKNOWN")

cleaned <- str_to_lower(str_squish(raw))
cleaned <- na_if(cleaned, "")

# Vẫn giữ "unknown" như một mã nguồn để kiểm tra chính sách;
# không tự kết luận nó tương đương NULL.
print(cleaned)
~~~

## 10. Regex: phát hiện, trích xuất và đối chiếu mã đơn trong ghi chú

Dữ liệu văn bản như `"order=R106; note=đã trả"` có thể chứa mã cần trích xuất. Ở đây, yêu cầu chính xác là:

> Lấy chuỗi có dạng **R + đúng ba chữ số** xuất hiện **sau khóa "order="**, cho phép khoảng trắng tùy ý quanh dấu bằng.

Ta cần tránh lấy nhầm một mã khác xuất hiện trong phần ghi chú.

### 10.1. str_detect và str_extract

~~~r
text_example <- " order = R106; note=đã trả "

str_detect(text_example, regex("order", ignore_case = TRUE))
# TRUE

str_extract(text_example, "R[0-9]{3}")
# "R106"
~~~

Biểu thức `[0-9]{3}` nghĩa là **đúng ba ký tự chữ số ASCII**; `R[0-9]{3}` khớp chuỗi kiểu R106. Nhưng `str_extract` không tự chứng minh mã nằm đúng **sau `order=`**; nếu ghi chú có mã khác trước, nó có thể lấy nhầm.

### 10.2. str_match và nhóm bắt

~~~r
pattern <- "(?i)\\border\\s*=\\s*(R[0-9]{3})\\b"

orders <- orders %>%
  mutate(
    extracted_order_id = str_match(
      detail_clean, pattern
    )[, 2]
  )

print(orders %>%
  select(order_id, detail_raw, extracted_order_id))

has_extracted_id <- !is.na(orders$extracted_order_id)

stopifnot(sum(has_extracted_id) == 13L)
stopifnot(all(
  orders$extracted_order_id[has_extracted_id] ==
  orders$order_id[has_extracted_id]
))
~~~

Giải thích regex:

| Thành phần | Ý nghĩa |
| --- | --- |
| `(?i)` | Không phân biệt chữ hoa/thường trong mẫu |
| `\\b` | Ranh giới từ, giúp tránh khớp giữa một từ dài hơn |
| `order` | Tên khóa cần tìm |
| `\\s*` | Không hoặc nhiều ký tự khoảng trắng |
| `=` | Dấu bằng literal |
| `(R[0-9]{3})` | **Nhóm bắt** mã đơn R theo đúng ba chữ số |
| `[,2]` | Cột capture group thứ nhất của ma trận `str_match()` |

Trong dữ liệu, **R112 có detail_raw trống** nên extracted_order_id là NA; các dòng còn lại có mã khớp order_id. Đây là **kiểm tra nhất quán nội bộ của mẫu**, không phải chứng minh rằng ghi chú từ hệ thống thật luôn đúng.

### 10.3. Escape regex và tìm kiếm literal

Ví dụ một bộ lọc muốn tìm ký tự dấu chấm **thật**, không phải “bất cứ ký tự nào” theo regex:

~~~r
x <- c("v1.2", "v1x2")

str_detect(x, fixed("."))
# TRUE FALSE

str_detect(x, regex("."))
# TRUE TRUE: "." là ký hiệu wildcard trong regex.
~~~

Đối với các ID, số điện thoại hoặc mã giao dịch, không nên ghép trực tiếp chuỗi đầu vào chưa kiểm soát thành regex. Chọn **fixed()** khi cần tìm literal, hoặc **escape** đầy đủ và kiểm tra kết quả nếu dùng biểu thức chính quy.

### 10.4. Không suy trạng thái nghiệp vụ chỉ từ ghi chú

Giả sử ghi chú có `"không hủy"`; bộ lọc:

~~~r
str_detect(
  "không hủy",
  regex("hủy", ignore_case = TRUE)
)
# TRUE
~~~

không có nghĩa là đơn đã bị hủy. Từ khóa có thể xuất hiện trong **câu phủ định**, lời phàn nàn hoặc lịch sử trao đổi. Trong ví dụ, trạng thái chuẩn phải lấy từ `status_clean` đã có định nghĩa nghiệp vụ, không từ sự xuất hiện của một từ trong `detail_raw`.

Đây là ranh giới giữa **trích xuất tín hiệu từ văn bản** và **xác định nhãn nghiệp vụ có thể dùng làm KPI**.

## 11. Chuẩn hóa danh mục mà không làm sai ý nghĩa

Chuẩn hóa chữ hoa/thường là biến đổi kỹ thuật. Việc **gộp mã danh mục** là quyết định nghiệp vụ.

Trong ví dụ:

- `" Organic "` và `"organic"` được coi là cùng mã `organic` sau trim/lowercase.
- `"PAID"` và `"paid "` được coi là `paid`.
- `seo` **không tự động** được gộp vào `organic` chỉ vì một số doanh nghiệp xem SEO là kênh tự nhiên.
- `affiliate` **không tự động** là paid; tùy hợp đồng kênh và chính sách phân bổ, nó có thể được xem là một nhóm độc lập.

Kiểm tra mã lạ trước khi tính tổng theo kênh:

~~~r
allowed_channels <- c(
  "organic", "paid", "seo", "affiliate"
)

unknown_codes <- orders %>%
  filter(
    !is.na(channel_clean),
    !(channel_clean %in% allowed_channels)
  ) %>%
  distinct(channel_clean)

stopifnot(nrow(unknown_codes) == 0L)
~~~

Ở dữ liệu thật, nếu có mã mới `"referral"`, không nên âm thầm biến nó thành NA hoặc bỏ hàng. Cần đưa vào danh sách **UNMAPPED_CODE**, kiểm tra ngày hiệu lực và xin chủ sở hữu dữ liệu phê duyệt mapping.

Ngoài ra, **chuỗi trống không phải luôn là NA**; nếu nguồn trả `"  "`, `str_squish()` sẽ thành `""`, nên cần `na_if(...,"")` khi hợp đồng cho phép.

### Dữ liệu tiếng Việt và Unicode

Văn bản tiếng Việt có thể có:

- Dấu và ký tự ghép Unicode, khiến hai chuỗi **hiển thị giống nhau** nhưng không đồng nhất về chuỗi byte.
- Khoảng trắng không thông thường; `str_squish()` hữu ích để chuẩn hóa whitespace.
- Khác biệt chữ hoa/chữ thường phụ thuộc locale.
- Từ viết tắt, lỗi nhập, dấu câu và từ phủ định làm keyword matching dễ sai.

Nếu cần so sánh Unicode sâu hơn, có thể áp dụng chuẩn hóa Unicode như **NFC** bằng thư viện phù hợp với chính sách dữ liệu (ví dụ `stringi`), **nhưng không tự ý bỏ dấu** ở tên người, địa chỉ hoặc nội dung nghiệp vụ. Đối với KPI, ưu tiên **mã danh mục có hợp đồng**, tránh suy diễn từ chuỗi mô tả tự do.

## 12. Kết hợp lubridate và stringr thành quy trình phân tích hoàn chỉnh

Ta đã có `orders` với các cột:

- `created_at_utc` và `created_at_vn` từ lubridate.
- `channel_clean`, `status_clean`, `channel_report` từ stringr.
- `time_parse_failed`, `time_missing` là cờ kiểm tra chất lượng nguồn.

Bây giờ tính KPI trên **10 đơn thuộc tháng 6 theo giờ Việt Nam**. Trước hết phải xác nhận trạng thái đã được chuẩn hóa vào đúng danh mục:

~~~r
allowed_statuses <- c(
  "COMPLETED", "CONFIRMED",
  "CANCELLED", "PENDING", "REFUNDED"
)

unmapped_statuses <- orders %>%
  filter(
    is.na(status_clean) |
    !(status_clean %in% allowed_statuses)
  ) %>%
  select(order_id, status_raw, status_clean)

stopifnot(nrow(unmapped_statuses) == 0L)
~~~

Tính cờ KPI và kết quả tổng:

~~~r
june_kpi <- orders %>%
  filter(in_june_vn) %>%
  mutate(
    is_valid = status_clean %in% c(
      "COMPLETED", "CONFIRMED"
    ),
    is_cancelled = status_clean == "CANCELLED",
    is_other = !(is_valid | is_cancelled)
  )

summary_june <- june_kpi %>%
  summarise(
    total_orders = n(),
    valid_orders = sum(is_valid),
    cancelled_orders = sum(is_cancelled),
    other_orders = sum(is_other),
    valid_amount_vnd = sum(amount_vnd[is_valid]),
    .groups = "drop"
  )

print(summary_june)

stopifnot(summary_june$total_orders == 10L)
stopifnot(summary_june$valid_orders == 6L)
stopifnot(summary_june$cancelled_orders == 2L)
stopifnot(summary_june$other_orders == 2L)
stopifnot(summary_june$valid_amount_vnd == 3300000)
~~~

Đối chiếu số học:

\[
10=6\;(\text{hợp lệ})+2\;(\text{hủy})+2\;(\text{khác}).
\]

Sáu đơn hợp lệ: **R102, R104, R105, R106, R109, R113**.

Tổng giá trị minh họa:

\[
500.000+400.000+800.000+650.000+700.000+250.000
=\boxed{3.300.000\ \text{VND}}.
\]

Các đơn **R111** và **R112** không thuộc phép tính không phải vì chúng chắc chắn không xảy ra tháng 6, mà vì **chưa có timestamp hợp lệ để xác định kỳ**. Đây là hạn chế quan trọng của kết quả.

### 12.1. Phân nhóm theo kênh

~~~r
by_channel <- june_kpi %>%
  group_by(channel_report) %>%
  summarise(
    orders = n(),
    valid_orders = sum(is_valid),
    cancelled_orders = sum(is_cancelled),
    other_orders = sum(is_other),
    .groups = "drop"
  ) %>%
  arrange(channel_report)

print(by_channel)

stopifnot(sum(by_channel$orders) == 10L)
stopifnot(sum(by_channel$valid_orders) == 6L)
stopifnot(sum(by_channel$cancelled_orders) == 2L)
~~~

Kết quả:

| channel_report | orders | valid_orders | cancelled_orders | other_orders |
| --- | ---: | ---: | ---: | ---: |
| organic | 3 | 3 | 0 | 0 |
| paid | 3 | 1 | 1 | 1 |
| seo | 2 | 1 | 0 | 1 |
| affiliate | 1 | 0 | 1 | 0 |
| MISSING_KEY | 1 | 1 | 0 | 0 |
| **Tổng** | **10** | **6** | **2** | **2** |

Nếu chỉ `filter(!is.na(channel_clean))` trước khi tổng hợp, đơn **R113** sẽ biến mất, số đơn hợp lệ còn 5 thay vì 6. Khi phân nhóm, giữ MISSING_KEY là cách làm **minh bạch về chất lượng dữ liệu**, không có nghĩa đã xác định được kênh thật.

### 12.2. Tỷ lệ hủy cần có mẫu số rõ

Hai tỷ lệ khác nhau:

\[
\text{Tỷ trọng hủy trên mọi đơn tháng 6}
=\frac{2}{10}=\boxed{20\%}.
\]

\[
\text{Tỷ trọng hủy trong nhóm hợp lệ hoặc hủy}
=\frac{2}{6+2}=\boxed{25\%}.
\]

Không thể gọi hai tỷ lệ này cùng một tên nếu mẫu số khác nhau. Với dữ liệu tháng mới chưa đủ thời gian theo dõi, `CONFIRMED` hoặc `PENDING` còn có thể đổi trạng thái, nên tỷ trọng trạng thái tại snapshot không đồng nghĩa xác suất hủy cuối cùng.

## 13. Kiểm tra đối soát dữ liệu gốc, parse, chuỗi và KPI

Một phân tích đáng tin cần có **bảng kiểm tra trước/sau** chứ không chỉ in kết quả cuối.

| Bước | Kỳ vọng mẫu | Kiểm tra |
| --- | ---: | --- |
| Dòng nguồn | **14** | `nrow(orders)` |
| order_id khác NA và không trùng | **14/14** | `anyNA`, `anyDuplicated` |
| Thời điểm hợp lệ | **12** | `sum(!is.na(created_at_utc))` |
| Thời điểm invalid | **1** | R111 |
| Thời điểm thiếu | **1** | R112 |
| Đơn ở tháng 5 theo VN | **1** | R101 |
| Đơn ở tháng 6 theo VN | **10** | R102–R109, R113, R114 |
| Đơn ở tháng 7 theo VN | **1** | R110 |
| Kênh NULL trong tháng 6 | **1** | R113 |
| Trạng thái hợp lệ tháng 6 | **6** | COMPLETED/CONFIRMED |
| Trạng thái hủy tháng 6 | **2** | CANCELLED |
| Trạng thái khác tháng 6 | **2** | PENDING/REFUNDED |
| Giá trị đơn hợp lệ | **3.300.000 VND** | 6 đơn hợp lệ |
| Mã trong ghi chú lấy được | **13/14** | R112 trống |
| Mã ghi chú khớp order_id khi có | **13/13** | Đối chiếu chuỗi trích xuất |

Có thể viết các kiểm tra ngắn:

~~~r
stopifnot(
  nrow(orders) == 14L,
  sum(!is.na(orders$created_at_utc)) == 12L,
  sum(orders$time_parse_failed) == 1L,
  sum(orders$time_missing) == 1L,
  nrow(june_kpi) == 10L,
  sum(june_kpi$channel_report == "MISSING_KEY") == 1L,
  sum(june_kpi$is_valid) == 6L,
  sum(june_kpi$is_cancelled) == 2L,
  sum(june_kpi$is_other) == 2L
)

# Bảng các dòng không thể quy kỳ, cần đối soát với nguồn.
date_exceptions <- orders %>%
  filter(is.na(created_at_utc)) %>%
  select(order_id, created_at_utc_raw,
         time_parse_failed, time_missing)

stopifnot(
  identical(
    sort(date_exceptions$order_id),
    c("R111", "R112")
  )
)
~~~

Các `stopifnot()` trong bài xác nhận **số liệu của bộ ví dụ**. Trong pipeline thật, một số kiểm tra nên phát cảnh báo hoặc chặn báo cáo theo mức rủi ro thay vì cố dùng ngưỡng cố định của ví dụ.

### Vì sao không tự điền timestamp và channel bị thiếu?

Nếu R111 xảy ra thực sự ngày 30/06, việc loại nó có thể khiến tổng tháng 6 bị thiếu một đơn hợp lệ. Nhưng nếu sửa nó thành ngày 01/07, tổng tháng 6 lại không đổi. **Chưa biết sự thật thì không có giá trị duy nhất đúng**. Cần đối chiếu bản ghi nguồn, log nghiệp vụ hoặc hệ thống phát sự kiện.

Tương tự, R113 thiếu channel. Đoán nó là organic hay paid sẽ làm thay đổi cả phân khúc; cách rõ ràng hơn là giữ **MISSING_KEY** và báo mức độ thiếu.

## 14. Những lỗi thường gặp khi xử lý ngày giờ và chuỗi

| Cách làm dễ sai | Tác hại | Cách làm đúng |
| --- | --- | --- |
| Parse thời gian UTC như giờ Việt Nam | Dịch instant 7 giờ, đếm sai ngày/tháng | Xác nhận timezone nguồn, parse theo UTC rồi `with_tz` |
| Dùng `force_tz` để chuyển UTC sang VN | Thay đổi instant thay vì cách hiển thị | Dùng `with_tz` cho instant đã biết |
| Chọn tháng bằng `month(created_at_utc)==6` | Sai timezone và gộp nhiều năm | Chuyển VN; lọc `[start,end)` hoặc nhóm theo tháng/năm |
| Dùng `<= end` cho tháng | Đếm cả 00:00 tháng sau | Dùng `< end` |
| Dùng `ymd()` cho ngày giờ rồi tính theo giờ | Mất giờ phút giây | Parse `ymd_hms()` trước khi phân loại |
| Tự chuyển `2026-06-31` sang 30/06 | Bịa thời điểm, có thể sai KPI | Gắn cờ parse lỗi, đối soát nguồn |
| Xóa mọi dòng NA bằng `na.omit()` | Mất đơn thiếu channel, giảm mẫu số | Xử lý NA theo vai trò từng cột |
| Dùng `months(1)` như 30 ngày cố định | Sai ở các tháng có độ dài khác nhau | Phân biệt period theo lịch và duration |
| So sánh trạng thái chưa trim/lower/upper | `" completed "` không khớp `"COMPLETED"` | Chuẩn hóa mã vào cột mới |
| Xóa dấu tiếng Việt bằng regex ASCII | Làm hỏng ghi chú và dữ liệu địa phương | Giữ Unicode, chuẩn hóa có kiểm soát |
| Dùng `str_detect("hủy")` làm nhãn CANCELLED | Câu “không hủy” bị gắn nhầm | Dùng trạng thái chuẩn nguồn; văn bản chỉ hỗ trợ |
| Xem `""` như `NA` dù chưa chuyển | Bỏ sót chuỗi rỗng trong QC | `str_squish()`, `na_if(x,"")` nếu contract quy định |
| Gộp seo vào organic không có mapping | Thay đổi ý nghĩa phân khúc | Giữ raw code và mapping được duyệt |
| Dùng `str_extract("R[0-9]{3}")` như bằng chứng ID chắc chắn | Lấy nhầm ID khác trong văn bản | Dùng `str_match` neo vào `order=`, đối chiếu order_id |
| Chỉ so tổng số đơn mà bỏ lỗi parse | 10 đơn có vẻ hợp lý dù thiếu kỳ | Báo riêng 2 bản ghi chưa thể quy kỳ |
| Kết luận thay đổi doanh thu từ một snapshot | Vượt quá bằng chứng có sẵn | Kiểm tra đơn vị, kỳ, status, chất lượng và thiết kế phân tích |

### Hiệu năng và khả năng tái lập

Với dữ liệu lớn, không nên parse hàng triệu chuỗi trong nhiều dashboard khác nhau. Có thể chuẩn hóa một lần trong lớp dữ liệu tin cậy, lưu kiểu thời gian chuẩn và phiên bản quy tắc. Dùng **cột thô + cột chuẩn + cờ lỗi** để vừa phân tích được vừa kiểm toán được.

Cần ghi lại:

- Tên nguồn, phiên bản schema và **đơn vị múi giờ** của từng trường thời gian.
- Kiểu datetime, timezone báo cáo, quy ước đầu/cuối kỳ.
- Phiên bản từ điển trạng thái/kênh và logic chuẩn hóa chuỗi.
- Số dòng parse lỗi, chuỗi thiếu, mã lạ, số dòng bị loại.
- Snapshot/run ID và thời điểm trích xuất.
- Phiên bản gói R khi cần tái lập ở môi trường khác.

Khi nguồn thay đổi định dạng timestamp hoặc mã danh mục, cần có quy trình xác minh **data contract** trước khi triển khai thay đổi pipeline.

## 15. Bài tập thực hành

### Đề bài

Sử dụng đúng bộ dữ liệu **14 dòng** và định nghĩa nghiệp vụ ở mục 2. Giả định nguồn khai báo `created_at_utc_raw` theo UTC và không có sửa ngược trạng thái sau snapshot.

1. Vì sao **R102** có timestamp UTC là **31/05 17:00** nhưng lại được tính trong báo cáo tháng 6 Việt Nam?
2. Vì sao **R110** có ngày UTC là 30/06 nhưng **không** thuộc tháng 6 Việt Nam?
3. Viết R code parse cột `created_at_utc_raw` và tách hai trường hợp **chuỗi trống** và **ngày không hợp lệ**. Có bao nhiêu dòng mỗi loại?
4. Viết điều kiện lọc `created_at_vn` để lấy tháng 6 theo khoảng nửa mở. Có bao nhiêu đơn?
5. Chuẩn hóa `" completed "`, `"Confirmed"`, `" REFUNDED "` bằng stringr. Đầu ra mong đợi là gì?
6. Lấy danh sách những `order_id` có `status_clean` thuộc `COMPLETED` hoặc `CONFIRMED` trong tháng 6. Có bao nhiêu đơn?
7. Tổng `amount_vnd` của các đơn hợp lệ là bao nhiêu? Có bao nhiêu đơn hủy?
8. Sau chuẩn hóa chuỗi, kênh organic có bao nhiêu đơn trong tháng 6? Kênh paid có bao nhiêu? R113 được xử lý ra sao?
9. Dùng `str_match()` lấy mã sau khóa `order=` từ `detail_raw`. Vì sao không nên chỉ lấy chuỗi đầu tiên trông giống mã đơn ở bất kỳ đâu?
10. Nếu ghi chú có cụm `"không hủy"`, `str_detect(...,"hủy")` có đủ để kết luận status CANCELLED không?
11. `months(1)` và `dhours(24)` khác nhau về ý nghĩa thế nào? Khi nào cần `%m+%`?
12. Giả sử nguồn thay đổi từ UTC sang giờ Việt Nam nhưng tên cột vẫn giữ nguyên. Những kiểm tra nào cần đặt trước khi chấp nhận KPI của tháng mới?

### Tự đối chiếu

1. `with_tz()` chuyển **31/05 17:00 UTC** thành **01/06 00:00 +07**; mốc đầu tháng 6 được **bao gồm**.
2. **30/06 17:00 UTC** là **01/07 00:00 +07**, bằng mốc cuối **không bao gồm** của tháng 6.
3. Dùng `str_squish()`, `na_if(...,"")`, `ymd_hms(..., tz="UTC")` và kiểm tra `is.na()`. Có **1 ngày sai R111**, **1 chuỗi trống R112**.
4. `created_at_vn >= start_vn & created_at_vn < end_vn`, với start/end là `POSIXct` theo Asia/Ho_Chi_Minh. Kết quả **10 đơn**.
5. Lần lượt **COMPLETED**, **CONFIRMED**, **REFUNDED** sau `str_squish()` và `str_to_upper()`.
6. **R102, R104, R105, R106, R109, R113** — tổng **6**.
7. **3.300.000 VND**, đơn hủy **2** (R103 và R107).
8. Organic **3**, paid **3**; R113 thiếu kênh nên giữ dưới nhãn **MISSING_KEY**, không loại khỏi tổng.
9. Dùng capture group neo vào `order=`, vì ghi chú có thể chứa nhiều mã khác và có khoảng trắng không chuẩn; cần **đối chiếu** kết quả với order_id nguồn.
10. **Không**: có thể là câu phủ định. Trạng thái phải lấy từ nguồn có định nghĩa nghiệp vụ, không chỉ từ khóa trong mô tả.
11. `months(1)` là tháng theo lịch, `dhours(24)` là 24 giờ thực. Dùng `%m+%` khi cộng tháng phải **rollback về ngày hợp lệ cuối tháng**, như 31/01 → 28/02/2026.
12. Kiểm tra hợp đồng timezone, instant mẫu ở ranh giới tháng, cảnh báo shift 7 giờ, tỷ lệ parse lỗi, quy tắc `with_tz/force_tz`, snapshot nguồn và đối soát với bản ghi nghiệp vụ thật.

## 16. Checklist trước khi dùng dữ liệu ngày giờ và chuỗi cho phân tích

~~~text
NGỮ NGHĨA VÀ NGUỒN
[ ] Câu hỏi kinh doanh, KPI, grain và trạng thái hợp lệ đã được định nghĩa.
[ ] Biết timestamp đại diện cho tạo đơn, hoàn tất, thanh toán hay ingestion.
[ ] Có hợp đồng timezone nguồn và mốc trích xuất/snapshot.
[ ] Biết danh mục mã trạng thái/kênh hợp lệ và phiên bản của chúng.

NGÀY GIỜ VỚI LUBRIDATE
[ ] Chọn parser đúng cấu trúc: ymd_hms, dmy_hms, ymd hoặc loại khác.
[ ] Không đoán ngày/tháng nếu định dạng mơ hồ.
[ ] Parse lỗi và timestamp thiếu được đếm, phân loại và truy vết.
[ ] Dùng with_tz để hiển thị cùng instant ở múi giờ báo cáo.
[ ] Chỉ dùng force_tz khi thật sự diễn giải lại giờ trên đồng hồ.
[ ] Báo cáo theo [start,end) và mốc tháng đúng timezone.
[ ] Không nhóm chỉ theo month mà quên year.
[ ] Phân biệt Date, POSIXct, duration, period và tháng lịch.
[ ] Đã kiểm tra bản ghi đúng ranh giới 00:00.

CHUỖI VỚI STRINGR
[ ] Giữ raw string và tạo cleaned string riêng.
[ ] Dùng str_trim/str_squish để kiểm soát whitespace.
[ ] Dùng str_to_lower/str_to_upper đúng locale cho mã nguồn.
[ ] Chuỗi rỗng, NA và mã lạ được phân loại theo hợp đồng dữ liệu.
[ ] Regex được kiểm tra, escape ký tự đặc biệt hoặc dùng fixed.
[ ] str_match/str_extract có kiểm tra đối chiếu với ID nguồn.
[ ] Không biến từ khóa trong ghi chú thành nhãn nghiệp vụ thiếu căn cứ.
[ ] Không làm mất dấu tiếng Việt hoặc thay đổi mã danh mục ngoài chính sách.

ĐỐI SOÁT VÀ DIỄN GIẢI
[ ] Tổng dòng nguồn = dòng hợp lệ ngoài kỳ + trong kỳ + lỗi thời gian.
[ ] Tập đơn KPI có order_id không trùng và đủ trạng thái theo định nghĩa.
[ ] Tổng theo kênh gồm MISSING_KEY, không làm mất khách/đơn.
[ ] Tử số, mẫu số, tổng tiền và đơn vị đã được đối soát.
[ ] Không tự sửa timestamp lỗi hoặc gán kênh thiếu khi chưa có bằng chứng.
[ ] Kết luận chỉ phản ánh mẫu, kỳ, thời điểm và chất lượng dữ liệu đã nêu.
~~~

**Ghi nhớ:** `lubridate` giúp chuyển **chuỗi thời gian** thành các thời điểm có thể so sánh và phân loại kỳ đúng múi giờ; `stringr` giúp chuyển **chuỗi thô** thành những mã và thuộc tính nhất quán hơn. Cả hai chỉ phát huy tác dụng trong phân tích DATA_ANALYTICS khi **ý nghĩa nguồn được xác nhận**, dữ liệu lỗi được ghi nhận riêng và **số liệu trước/sau xử lý được đối soát**. Một hàm chạy thành công không thay thế cho việc chứng minh dữ liệu đúng và khuyến nghị có căn cứ.
