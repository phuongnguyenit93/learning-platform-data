# Biến đổi dữ liệu bằng dplyr với filter, mutate, summarise và join

Trong **DATA_ANALYTICS**, một câu hỏi kinh doanh chỉ trở thành phân tích có căn cứ khi dữ liệu được lọc đúng đối tượng, biến được tạo đúng định nghĩa, số liệu được tổng hợp ở đúng đơn vị và các nguồn được ghép mà không nhân bản bản ghi. Với R, gói **dplyr** cung cấp một bộ động từ nhất quán để thực hiện những bước này: `filter()`, `mutate()`, `group_by()`, `summarise()` và các phép `join`.

Bài thuộc chương **Phân tích bằng R** hướng dẫn xây dựng một luồng từ câu hỏi kinh doanh → kiểm tra dữ liệu → làm sạch/chọn phạm vi → tạo đại lượng → tổng hợp → kết hợp nguồn → đối soát → diễn giải. Kết quả có thể được dùng làm đầu vào cho khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc hoặc dự báo. Nhưng **một pipeline chạy thành công không đồng nghĩa kết luận đã có ý nghĩa thống kê hoặc nhân quả**.

**Toàn bộ ngày, khóa, số lượt đặt và số tiền bên dưới là dữ liệu giả định dùng để học**, không phải số liệu của một doanh nghiệp. Các ví dụ minh họa với R và dplyr hiện đại; một số tùy chọn kiểm tra quan hệ khi `join` yêu cầu **dplyr từ phiên bản 1.1.0 trở lên**.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Nhận biết **grain** của bảng, khóa chính/khóa nối, phạm vi thời gian và kiểu dữ liệu trước khi biến đổi.
2. Dùng `filter()` để chọn hàng theo điều kiện nghiệp vụ, hiểu cách xử lý `NA` và khác biệt giữa lọc trước/sau JOIN.
3. Dùng `mutate()` tạo cột số, cờ nhị phân và các biến theo nhóm mà không làm đổi số hàng ngoài ý muốn.
4. Dùng `group_by()` cùng `summarise()` để tính số lượt, tỷ lệ và tổng tiền đúng tử số/mẫu số; hiểu `.groups = "drop"`.
5. Chọn `left_join()`, `inner_join()`, `semi_join()`, `anti_join()` và `full_join()` theo mục đích.
6. Phát hiện **fan-out** do nối bảng một-nhiều, tổng hợp giao dịch về mức lượt đặt trước khi ghép và kiểm tra tính duy nhất.
7. Tự đối soát kết quả với dữ liệu mẫu và nêu rõ giới hạn khi diễn giải KPI.

## 2. Từ câu hỏi kinh doanh đến hợp đồng dữ liệu

Giả sử một nền tảng đặt thuê cần trả lời:

> “Trong giai đoạn 01–03/10/2026, mỗi kênh web và app có bao nhiêu lượt đặt, bao nhiêu lượt được xác nhận, tổng giá trị các lượt được xác nhận và số tiền thực thu ròng theo giao dịch là bao nhiêu?”

Chúng ta cần xác định trước:

| Nội dung | Quy định trong ví dụ |
| --- | --- |
| **Tổng thể quan sát** | Tám lượt đặt được tạo trong ngày 01–03/10/2026; không phải tất cả lượt truy cập hoặc khách hàng |
| **Grain bảng chính** | Một hàng cho mỗi `booking_id` |
| **Khóa nhóm** | `channel` (web/app), tùy câu hỏi có thể thêm `booking_date` |
| **Trạng thái hợp lệ** | `confirmed` và `cancelled` theo snapshot giả định |
| **Giá trị lượt đặt** | `nights * nightly_vnd`; giá theo dữ liệu giả định, chưa tính giảm giá, thuế và phí |
| **Giá trị lượt xác nhận** | Giá trị lượt đặt nếu `booking_status == "confirmed"`, ngược lại bằng 0 |
| **Tỷ lệ xác nhận** | Số `booking_id` confirmed / tổng `booking_id` trong cùng nhóm |
| **Tiền thu ròng theo giao dịch** | Capture thành công trừ refund thành công; bỏ qua giao dịch failed |
| **Ngày nghiệp vụ** | `booking_date` đã là ngày địa phương, không cần tự quy đổi UTC ở bài này |
| **Mục đích phân tích** | Mô tả tập dữ liệu giả định; chưa chứng minh tác động của web/app hay doanh thu kế toán |

**Phân biệt đơn vị:** tỷ lệ xác nhận *lượt đặt* không phải tỷ lệ chuyển đổi *phiên truy cập*. Để tính chuyển đổi từ truy cập sang đặt thuê, cần nguồn phiên truy cập và quy tắc liên kết riêng. Tương tự, “giá trị lượt được xác nhận” chưa chắc bằng **tiền đã thu**, và tiền thu ròng chưa chắc bằng **doanh thu ghi nhận**.

### Khái niệm grain trong dplyr

- Bảng `bookings` có một hàng/lượt đặt, khóa `booking_id`.
- Bảng `payments` có một hàng/giao dịch, khóa `transaction_id`; một lượt đặt có thể có **nhiều giao dịch**.
- Bảng `channel_lookup` có một hàng/kênh; dùng để gắn nhãn kênh.
- Bảng tổng hợp mong muốn cuối cùng cần **một hàng/booking_id** trước khi cộng theo kênh.

Khi một pipeline làm thay đổi số hàng, hãy xác định đó là do **lọc**, **tổng hợp** hay **JOIN nhân dòng**. Không được suy rằng mọi biến động số hàng đều là lỗi, nhưng cần giải thích được.

## 3. Chuẩn bị R, dplyr và dữ liệu mẫu tự chứa

Trong môi trường R đã được tổ chức cho phép cài gói, có thể cài một lần:

~~~r
# Chạy trong R console nếu máy chưa có thư viện.
install.packages(c("dplyr", "tibble"))
~~~

Trong phiên làm việc hoặc notebook R, tải gói và kiểm tra:

~~~r
library(dplyr)
library(tibble)

cat("R version:", as.character(getRversion()), "\n")
cat("dplyr version:", as.character(packageVersion("dplyr")), "\n")

# Các ví dụ relationship=... bên dưới yêu cầu dplyr >= 1.1.0.
stopifnot(packageVersion("dplyr") >= "1.1.0")
~~~

**Lưu ý:** R console, RStudio và notebook có thể dùng môi trường thư viện khác nhau. Khi bàn giao, lưu phiên bản R/dplyr và nguồn dữ liệu; không đoán rằng tệp mã có thể tái lập chỉ vì đã chạy thành công một lần.

### 3.1. Bảng lượt đặt `bookings`

~~~r
bookings <- tibble(
  booking_id = sprintf("B%03d", 101:108),
  customer_id = c(
    "C01", "C02", "C03", "C01",
    "C04", "C05", "C06", "C07"
  ),
  channel = c(
    "web", "app", "web", "app",
    "web", "app", "web", "app"
  ),
  booking_date = as.Date(c(
    "2026-10-01", "2026-10-01", "2026-10-01",
    "2026-10-02", "2026-10-02", "2026-10-02",
    "2026-10-03", "2026-10-03"
  )),
  booking_status = c(
    "confirmed", "confirmed", "cancelled", "confirmed",
    "confirmed", "cancelled", "confirmed", "cancelled"
  ),
  nights = c(2L, 3L, 1L, 1L, 2L, 2L, 2L, 1L),
  nightly_vnd = c(
    500000, 400000, 600000, 700000,
    300000, 450000, 550000, 800000
  )
)

stopifnot(
  nrow(bookings) == 8L,
  n_distinct(bookings$booking_id) == nrow(bookings),
  !anyNA(bookings$booking_id),
  !anyNA(bookings$channel),
  !anyNA(bookings$booking_date),
  !anyNA(bookings$booking_status),
  all(bookings$channel %in% c("web", "app")),
  all(bookings$booking_status %in% c("confirmed", "cancelled")),
  all(bookings$nights > 0),
  all(bookings$nightly_vnd >= 0)
)

print(bookings)
~~~

**Dữ liệu kỳ vọng:**

| booking_id | customer_id | channel | booking_date | booking_status | nights | nightly_vnd |
| --- | --- | --- | --- | --- | ---: | ---: |
| B101 | C01 | web | 2026-10-01 | confirmed | 2 | 500.000 |
| B102 | C02 | app | 2026-10-01 | confirmed | 3 | 400.000 |
| B103 | C03 | web | 2026-10-01 | cancelled | 1 | 600.000 |
| B104 | C01 | app | 2026-10-02 | confirmed | 1 | 700.000 |
| B105 | C04 | web | 2026-10-02 | confirmed | 2 | 300.000 |
| B106 | C05 | app | 2026-10-02 | cancelled | 2 | 450.000 |
| B107 | C06 | web | 2026-10-03 | confirmed | 2 | 550.000 |
| B108 | C07 | app | 2026-10-03 | cancelled | 1 | 800.000 |

Bảng có **8 lượt đặt** nhưng chỉ **7 khách hàng phân biệt** vì C01 xuất hiện hai lần. Không dùng số hàng làm mẫu số “số khách” nếu mục đích là tỷ lệ theo người dùng.

### 3.2. Bảng giao dịch `payments`

~~~r
payments <- tibble(
  transaction_id = sprintf("T%02d", 1:9),
  booking_id = c(
    "B101", "B102", "B102", "B104", "B105",
    "B107", "B107", "B108", "B103"
  ),
  transaction_type = c(
    "capture", "capture", "capture", "capture", "capture",
    "capture", "refund", "capture", "capture"
  ),
  payment_status = c(
    "succeeded", "succeeded", "succeeded",
    "succeeded", "succeeded", "succeeded",
    "succeeded", "failed", "failed"
  ),
  amount_vnd = c(
    1000000, 700000, 500000, 700000, 600000,
    1100000, 100000, 800000, 600000
  )
)

stopifnot(
  nrow(payments) == 9L,
  n_distinct(payments$transaction_id) == nrow(payments),
  !anyNA(payments$booking_id),
  all(payments$transaction_type %in% c("capture", "refund")),
  all(payments$payment_status %in% c("succeeded", "failed")),
  all(payments$amount_vnd >= 0)
)

print(payments)
~~~

| transaction_id | booking_id | transaction_type | payment_status | amount_vnd |
| --- | --- | --- | --- | ---: |
| T01 | B101 | capture | succeeded | 1.000.000 |
| T02 | B102 | capture | succeeded | 700.000 |
| T03 | B102 | capture | succeeded | 500.000 |
| T04 | B104 | capture | succeeded | 700.000 |
| T05 | B105 | capture | succeeded | 600.000 |
| T06 | B107 | capture | succeeded | 1.100.000 |
| T07 | B107 | refund | succeeded | 100.000 |
| T08 | B108 | capture | failed | 800.000 |
| T09 | B103 | capture | failed | 600.000 |

Giao dịch thất bại không tạo tiền thu. B102 có hai khoản **capture thành công**; B107 có một khoản **capture** và một khoản **refund**. B106 không có giao dịch. Điều này tạo quan hệ **một-nhiều** mà người phân tích phải xử lý trước khi tính KPI mức lượt đặt.

## 4. filter(): chọn đúng hàng thuộc phạm vi cần trả lời

`filter()` trả về những hàng thỏa các điều kiện logic. Nó **không** thay đổi cột trừ khi thao tác tiếp theo làm vậy. Trong pipe `%>%`, bảng bên trái trở thành đối tượng đầu tiên của hàm bên phải.

### 4.1. Lọc trạng thái và khoảng ngày

~~~r
confirmed_in_period <- bookings %>%
  filter(
    booking_status == "confirmed",
    booking_date >= as.Date("2026-10-01"),
    booking_date <= as.Date("2026-10-03")
  )

stopifnot(
  nrow(confirmed_in_period) == 5L,
  all(confirmed_in_period$booking_status == "confirmed")
)

print(confirmed_in_period %>%
  select(booking_id, channel, booking_date))
~~~

Có **5 lượt đặt confirmed**: B101, B102, B104, B105, B107. Hai điều kiện ngày tạo cửa sổ **bao gồm cả hai đầu mút**. Với timestamp trong hệ thống thật, cần chốt múi giờ và nên dùng quy tắc khoảng nửa mở như `[start, end)` để tránh giao nhau tại ranh giới khi tổng hợp nhiều kỳ.

**Quan trọng:** nếu lọc chỉ giữ confirmed **trước khi đếm mẫu số**, sau đó tính `n_confirmed / n()`, kết quả thành **100%** do mẫu số đã mất cancelled. Để tính tỷ lệ xác nhận, hãy giữ tất cả lượt **đủ điều kiện** và tạo cờ xác nhận bằng `mutate()`.

### 4.2. Điều kiện AND/OR và danh sách giá trị

~~~r
# Dấu phẩy trong filter tương đương AND nhiều điều kiện.
web_confirmed <- bookings %>%
  filter(channel == "web", booking_status == "confirmed")

# %in% chọn một trong những giá trị liệt kê.
two_channels <- bookings %>%
  filter(channel %in% c("web", "app"))

# | là OR; dùng ngoặc để làm rõ phạm vi từng nhánh.
app_or_web_cancelled <- bookings %>%
  filter(channel == "app" |
         (channel == "web" & booking_status == "cancelled"))

stopifnot(
  nrow(web_confirmed) == 3L,
  nrow(two_channels) == 8L,
  nrow(app_or_web_cancelled) == 5L
)
~~~

Kết quả cuối gồm **4 đơn app** và **1 đơn web cancelled** (B103), tổng 5. Khi điều kiện dài, viết ngoặc tường minh thay vì trông chờ người đọc nhớ thứ tự ưu tiên của toán tử.

### 4.3. filter() xử lý NA ra sao?

Trong R, biểu thức `NA == "web"` cho `NA`, không phải `FALSE`. `dplyr::filter()` giữ **chỉ những hàng mà điều kiện là TRUE**; các hàng điều kiện `FALSE` hoặc `NA` đều bị loại.

~~~r
toy <- tibble(
  row_id = 1:3,
  channel = c("web", "app", NA_character_)
)

only_web <- toy %>% filter(channel == "web")
web_or_unknown <- toy %>%
  filter(channel == "web" | is.na(channel))

stopifnot(
  identical(only_web$row_id, 1L),
  identical(web_or_unknown$row_id, c(1L, 3L))
)
~~~

Đừng viết `filter(channel != "web")` rồi mặc nhiên nghĩ hàng `NA` sẽ được giữ. Cần đếm dữ liệu thiếu, hiểu nguyên nhân và chủ động chọn **bao gồm nhóm không rõ**, **tách nhóm đó**, hay **chặn báo cáo**. Không tự gán kênh thiếu thành `app` hoặc `web` chỉ để thống kê đủ 100%.

## 5. mutate(): tạo đại lượng và cờ nghiệp vụ

`mutate()` thêm hoặc sửa cột, thông thường **giữ nguyên số hàng** nếu mỗi biểu thức cho một giá trị trên một hàng (hoặc một scalar được tái sử dụng hợp lệ). Đây là công cụ để chuyển định nghĩa KPI thành các biến có thể kiểm tra.

### 5.1. Giá trị lượt đặt và cờ confirmed

~~~r
booking_fact <- bookings %>%
  mutate(
    booking_value_vnd = nights * nightly_vnd,
    confirmed_flag = as.integer(booking_status == "confirmed"),
    confirmed_value_vnd = if_else(
      confirmed_flag == 1L,
      booking_value_vnd,
      0
    )
  )

stopifnot(
  nrow(booking_fact) == 8L,
  sum(booking_fact$confirmed_flag) == 5L,
  sum(booking_fact$confirmed_value_vnd) == 4600000,
  sum(booking_fact$booking_value_vnd) == 6900000,
  all(booking_fact$confirmed_flag %in% c(0L, 1L))
)

print(
  booking_fact %>%
    select(
      booking_id, channel, booking_status,
      booking_value_vnd, confirmed_flag, confirmed_value_vnd
    )
)
~~~

| booking_id | booking_value_vnd | confirmed_flag | confirmed_value_vnd |
| --- | ---: | ---: | ---: |
| B101 | 1.000.000 | 1 | 1.000.000 |
| B102 | 1.200.000 | 1 | 1.200.000 |
| B103 | 600.000 | 0 | 0 |
| B104 | 700.000 | 1 | 700.000 |
| B105 | 600.000 | 1 | 600.000 |
| B106 | 900.000 | 0 | 0 |
| B107 | 1.100.000 | 1 | 1.100.000 |
| B108 | 800.000 | 0 | 0 |
| **Tổng** | **6.900.000** | **5** | **4.600.000** |

Giá trị booked của đơn cancelled vẫn hiện diện ở bảng gốc để kiểm toán, nhưng `confirmed_value_vnd` của đơn đó bằng 0 theo định nghĩa đang dùng. Số 4.600.000 VND **không được tự gọi là doanh thu**, vì chưa xét hoàn tiền, phí, giảm giá hay quy tắc ghi nhận kế toán.

### 5.2. Vì sao dùng if_else() thay vì tùy tiện ép kiểu?

`if_else(condition, true, false)` kiểm soát tính nhất quán kiểu tốt hơn `ifelse()` kiểu cơ bản, đặc biệt khi làm việc với ngày, factor và các kiểu vector. Tuy nhiên, nếu `booking_status` bị thiếu thì điều kiện có thể là `NA` và kết quả cũng thiếu. Trong dự án thật, phải có quyết định minh bạch: trạng thái thiếu là **chưa biết**, không tự động là cancelled.

### 5.3. mutate() trong bảng đã group_by()

Nếu muốn gắn tỷ lệ confirmed **của kênh** vào mỗi dòng đơn:

~~~r
booking_with_channel_context <- booking_fact %>%
  group_by(channel) %>%
  mutate(
    channel_confirmed_rate = mean(confirmed_flag),
    channel_confirmed_value_vnd = sum(confirmed_value_vnd)
  ) %>%
  ungroup()

stopifnot(
  nrow(booking_with_channel_context) == 8L,
  all(
    booking_with_channel_context$channel_confirmed_rate[
      booking_with_channel_context$channel == "web"
    ] == 0.75
  ),
  all(
    booking_with_channel_context$channel_confirmed_rate[
      booking_with_channel_context$channel == "app"
    ] == 0.50
  )
)
~~~

Kết quả vẫn là **8 dòng mức lượt đặt**, nhưng mỗi dòng có **bối cảnh thống kê kênh**. Cột `channel_confirmed_value_vnd` **bị lặp ở từng đơn trong cùng kênh**: không được cộng tiếp cột này trên toàn bộ tám hàng rồi coi đó là giá trị xác nhận toàn nền tảng.

## 6. group_by() + summarise(): từ dòng lượt đặt thành KPI theo nhóm

`group_by()` xác định khóa nhóm; `summarise()` trả lại các thống kê theo nhóm. Với mỗi nhóm, các biểu thức dưới đây trả **một giá trị** nên kết quả là **một hàng cho mỗi kênh**.

### 6.1. Tổng hợp theo kênh

~~~r
channel_report <- booking_fact %>%
  group_by(channel) %>%
  summarise(
    n_bookings = n(),
    n_customers = n_distinct(customer_id),
    n_confirmed = sum(confirmed_flag),
    confirmed_value_vnd = sum(confirmed_value_vnd),
    .groups = "drop"
  ) %>%
  mutate(
    confirmed_rate = if_else(
      n_bookings > 0,
      n_confirmed / n_bookings,
      NA_real_
    )
  ) %>%
  arrange(channel)

print(channel_report)

stopifnot(
  nrow(channel_report) == 2L,
  n_distinct(channel_report$channel) == 2L,
  sum(channel_report$n_bookings) == 8L,
  sum(channel_report$n_confirmed) == 5L,
  sum(channel_report$confirmed_value_vnd) == 4600000
)
~~~

**Kết quả kỳ vọng:**

| channel | n_bookings | n_customers | n_confirmed | confirmed_value_vnd | confirmed_rate |
| --- | ---: | ---: | ---: | ---: | ---: |
| app | 4 | 4 | 2 | 1.900.000 | 50,00% |
| web | 4 | 4 | 3 | 2.700.000 | 75,00% |
| **Toàn bộ** | **8** | **7 khách phân biệt** | **5** | **4.600.000** | **62,50%** |

Dòng tổng là **phép tính đối chiếu**, không phải một dòng do truy vấn trên tự tạo. Lưu ý **n_customers của hai kênh cùng bằng 4**, nhưng cả tập chỉ có **7 khách phân biệt** do C01 xuất hiện ở cả app và web. Không lấy `sum(n_customers)` để báo số khách toàn bộ nếu một người có thể thuộc nhiều nhóm.

### 6.2. n(), count(), n_distinct() và NA

| Hàm | Ý nghĩa | Sai lầm dễ gặp |
| --- | --- | --- |
| `n()` | Số dòng hiện có trong nhóm | Đếm cả bản ghi trùng ID nếu chưa kiểm tra grain |
| `count(channel)` | Cú pháp nhanh đếm số hàng theo kênh | Kết quả là số hàng, không mặc nhiên là số khách |
| `n_distinct(booking_id)` | Số ID khác nhau trong nhóm | Nếu có ID NA, cần cân nhắc cách loại NA |
| `n_distinct(customer_id)` | Số khách khác nhau | Không thể cộng các nhóm nếu khách xuất hiện ở nhiều nhóm |
| `sum(confirmed_flag)` | Số lượt confirmed vì cờ là 0/1 | Chỉ đúng nếu cờ không thiếu và grain là một dòng/lượt |
| `mean(confirmed_flag)` | Tỷ lệ confirmed trong nhóm | Chỉ đúng với cờ 0/1 có mẫu số rõ, không tự đại diện cho khách |

Nếu cần ghi nhận số bản ghi thiếu, có thể tính `sum(is.na(channel))` trước khi `group_by(channel)`. `sum(x, na.rm = TRUE)` có thể hữu ích, nhưng **không sửa nguyên nhân thiếu dữ liệu**; nhóm toàn NA có thể bị báo là 0 nếu không kiểm soát.

### 6.3. .groups = "drop" để tránh giữ nhóm ngoài ý muốn

`summarise(.groups = "drop")` bảo đảm kết quả trở lại **bảng không còn nhóm**. Điều này quan trọng khi sau đó `mutate()`, `arrange()` hoặc tính tổng toàn bộ: nhóm còn lưu trên dữ liệu có thể khiến các bước sau tính theo nhóm mà người viết không định ý. Với nhiều khóa nhóm, mặc định của `summarise()` có thể giữ một phần nhóm; **đặt `.groups` tường minh** giúp mã dễ đọc và tái lập.

### 6.4. Tổng hợp theo ngày

~~~r
daily_report <- booking_fact %>%
  group_by(booking_date) %>%
  summarise(
    n_bookings = n(),
    n_confirmed = sum(confirmed_flag),
    confirmed_value_vnd = sum(confirmed_value_vnd),
    .groups = "drop"
  ) %>%
  mutate(confirmed_rate = n_confirmed / n_bookings) %>%
  arrange(booking_date)

print(daily_report)

stopifnot(
  identical(daily_report$n_bookings, c(3L, 3L, 2L)),
  identical(daily_report$n_confirmed, c(2L, 2L, 1L)),
  sum(daily_report$confirmed_value_vnd) == 4600000
)
~~~

| Ngày | n_bookings | n_confirmed | confirmed_value_vnd | confirmed_rate |
| --- | ---: | ---: | ---: | ---: |
| 2026-10-01 | 3 | 2 | 2.200.000 | 66,67% |
| 2026-10-02 | 3 | 2 | 1.300.000 | 66,67% |
| 2026-10-03 | 2 | 1 | 1.100.000 | 50,00% |

**Đừng lấy trung bình không trọng số** ba tỷ lệ ngày để báo tỷ lệ cả giai đoạn. Tỷ lệ đúng là:

\[
\frac{\text{Tổng confirmed}}{\text{Tổng lượt đủ điều kiện}}
=\frac{5}{8}=62{,}5\%.
\]

Trung bình số học của khoảng 66,67%, 66,67%, 50% cho khoảng 61,11% — **không phải** tỷ lệ toàn tập vì số lượt mỗi ngày khác nhau.

### 6.5. Nhiều khóa nhóm

~~~r
daily_channel_report <- booking_fact %>%
  group_by(booking_date, channel) %>%
  summarise(
    n_bookings = n(),
    n_confirmed = sum(confirmed_flag),
    confirmed_value_vnd = sum(confirmed_value_vnd),
    .groups = "drop"
  ) %>%
  arrange(booking_date, channel)

stopifnot(
  nrow(daily_channel_report) == 6L,
  sum(daily_channel_report$n_bookings) == 8L,
  sum(daily_channel_report$n_confirmed) == 5L,
  sum(daily_channel_report$confirmed_value_vnd) == 4600000
)

print(daily_channel_report)
~~~

Kết quả có một dòng cho mỗi **tổ hợp ngày × kênh được quan sát**. Nếu một ngày/kênh hoàn toàn không có hàng trong nguồn, `summarise()` không tự phân biệt “không có hoạt động” với “thiếu dữ liệu do đồng bộ trễ”. Trong báo cáo thực tế cần có lịch ngày, dữ liệu đối soát và chính sách bổ sung nhóm bị thiếu.

## 7. Join: nối hai nguồn theo đúng khóa và quan hệ

JOIN phục vụ hai loại nhu cầu khác nhau:

1. **Bổ sung thuộc tính**: thêm tên hiển thị kênh hoặc phân khúc cho từng booking.
2. **Kết hợp dữ liệu có grain khác nhau**: nối bookings mức lượt đặt với payments mức giao dịch — trường hợp này có thể nhân dòng.

Trước khi join, ghi ra: khóa chung, điều kiện khớp, số hàng kỳ vọng, phía nào được phép có nhiều hàng/khóa, cách xử lý không khớp và trạng thái dữ liệu thiếu.

### 7.1. Bảng tra cứu một hàng/kênh

~~~r
channel_lookup <- tibble(
  channel = c("web", "app"),
  platform_label = c("browser", "mobile_app")
)

stopifnot(
  n_distinct(channel_lookup$channel) == nrow(channel_lookup),
  !anyNA(channel_lookup$channel)
)

bookings_with_platform <- booking_fact %>%
  left_join(
    channel_lookup,
    by = "channel",
    relationship = "many-to-one"
  )

stopifnot(
  nrow(bookings_with_platform) == nrow(booking_fact),
  !anyNA(bookings_with_platform$platform_label)
)

print(bookings_with_platform %>%
  select(booking_id, channel, platform_label))
~~~

`left_join` giữ toàn bộ hàng ở bảng bên trái và bổ sung cột từ bảng bên phải. Vì bảng `channel_lookup` có **một hàng/kênh**, nối many-to-one không tăng số hàng. Tham số `relationship = "many-to-one"` giúp phát hiện khi một hàng bên trái khớp **nhiều** hàng bên phải ngoài kỳ vọng.

### 7.2. Bảng so sánh các phép join

| Phép dplyr | Giữ lại những gì? | Cách dùng trong phân tích |
| --- | --- | --- |
| `left_join(x, y)` | Tất cả hàng của `x`, cộng các bản khớp ở `y` | Thêm dữ liệu phụ mà không chủ động loại đối tượng chính |
| `inner_join(x, y)` | Các cặp hàng có khóa khớp ở **cả hai** | Chỉ phân tích tập giao nhau, nhưng có thể mất đối tượng không khớp |
| `full_join(x, y)` | Các hàng khớp và không khớp ở cả hai phía | Kiểm kê đối soát hai nguồn, cần xử lý khóa chỉ có một phía |
| `semi_join(x, y)` | Các hàng của `x` có **ít nhất một** khóa khớp ở `y` | Lọc bookings có giao dịch mà **không nhân dòng** vì y có nhiều |
| `anti_join(x, y)` | Các hàng của `x` **không có** khóa khớp ở `y` | Tìm dữ liệu thiếu liên kết hoặc orphan |

**Cảnh báo:** các phép `left_join`, `inner_join`, `full_join` có thể tạo **nhiều hàng cho một bản ghi x** nếu phía y có nhiều khóa trùng. `semi_join` và `anti_join` chỉ lọc hàng của x theo sự tồn tại của khóa nên không làm nhân hàng x theo số bản ghi y.

### 7.3. Kiểm tra các khóa không khớp

~~~r
with_payment <- bookings %>%
  semi_join(payments, by = "booking_id")

without_payment <- bookings %>%
  anti_join(payments, by = "booking_id")

orphan_payment <- payments %>%
  anti_join(bookings, by = "booking_id")

stopifnot(
  nrow(with_payment) == 7L,
  nrow(without_payment) == 1L,
  identical(without_payment$booking_id, "B106"),
  nrow(orphan_payment) == 0L
)

print(without_payment %>% select(booking_id, channel))
~~~

Trong ví dụ, B106 **không có giao dịch**, còn mọi giao dịch đều nối được về lượt đặt. Nhưng “không có giao dịch trong bảng” **chưa đồng nghĩa** “chắc chắn chưa trả tiền”: hệ thống có thể đồng bộ trễ hoặc bảng bị lọc mất dữ liệu. Khi có vấn đề độ mới, không nên mặc định mọi trường thanh toán thiếu là 0.

### 7.4. Cần biết cách join với NA

Trong data frame cục bộ, dplyr có cách khớp `NA` với `NA` theo tùy chọn `na_matches` (mặc định có thể khác hệ SQL). Trên cơ sở dữ liệu SQL, `NULL = NULL` thông thường không trả TRUE. Để tránh việc hai khóa thiếu được ghép như một thực thể hợp lệ, **ưu tiên kiểm tra khóa không thiếu** hoặc quy định rõ `na_matches = "never"` ở phép join phù hợp. Không dựa vào quy tắc NA mặc định mà không xem đặc tính backend.

## 8. Sai lầm lớn: nối raw payments trực tiếp rồi cộng tiền booking

Bảng `bookings` có **một hàng/booking_id**, còn `payments` có thể có **nhiều giao dịch/booking_id**. Nếu muốn một báo cáo mức booking, không thể nối raw payments rồi tính tổng giá trị lượt đặt như thể một booking vẫn chỉ có một hàng.

### 8.1. Truy vấn có nguy cơ fan-out

~~~r
joined_raw <- booking_fact %>%
  left_join(
    payments,
    by = "booking_id",
    relationship = "one-to-many"
  )

print(joined_raw %>%
  count(booking_id, name = "rows_after_join"))

stopifnot(
  nrow(booking_fact) == 8L,
  nrow(joined_raw) == 10L,
  n_distinct(joined_raw$booking_id) == 8L
)

wrong_total_confirmed <- sum(joined_raw$confirmed_value_vnd)
correct_total_confirmed <- sum(booking_fact$confirmed_value_vnd)

stopifnot(
  wrong_total_confirmed == 6900000,
  correct_total_confirmed == 4600000
)

cat("SAI sau raw join:", wrong_total_confirmed, "\n")
cat("DUNG tren grain booking:", correct_total_confirmed, "\n")
~~~

Tại sao đầu ra có **10 hàng** thay vì 8?

- B102 có **hai giao dịch capture**, nên giá trị booking confirmed **1.200.000 VND bị lặp hai lần**.
- B107 có **capture và refund**, nên giá trị booking confirmed **1.100.000 VND bị lặp hai lần**.
- Các booking còn lại có một giao dịch hoặc được giữ một dòng với `NA` do `left_join`.

Vì vậy giá trị confirmed bị cộng thừa **1.200.000 + 1.100.000 = 2.300.000 VND**, từ 4.600.000 thành **6.900.000 VND sai**. Việc số sai tình cờ bằng tổng giá trị **tất cả booking kể cả cancelled** trong bộ dữ liệu này chỉ là trùng hợp số học, **không phải phép xác nhận**.

**Tình huống này không phải lỗi dplyr**: hàm làm đúng phép nối một-nhiều được yêu cầu. Lỗi là **người phân tích dùng bảng kết quả sai grain để cộng đại lượng cấp booking**.

Không chữa bằng `sum(distinct(confirmed_value_vnd))` hoặc bằng cách xóa các dòng giao dịch “trùng số tiền”. B102 có hai giao dịch capture hợp lệ khác nhau; hai booking cũng có thể có giá trị bằng nhau. Khử trùng phải dựa trên **khóa và định nghĩa nghiệp vụ**, không dựa trên số tiền.

## 9. Tổng hợp payments theo booking trước khi left_join

Giải pháp là biến nguồn thanh toán từ **grain giao dịch** thành **grain lượt đặt**, rồi mới nối vào bảng `booking_fact`.

### 9.1. Tạo các cột tiền theo loại giao dịch

~~~r
payment_fact <- payments %>%
  mutate(
    captured_vnd = if_else(
      transaction_type == "capture" &
        payment_status == "succeeded",
      amount_vnd,
      0
    ),
    refunded_vnd = if_else(
      transaction_type == "refund" &
        payment_status == "succeeded",
      amount_vnd,
      0
    ),
    failed_flag = as.integer(payment_status == "failed")
  )

stopifnot(
  sum(payment_fact$captured_vnd) == 4600000,
  sum(payment_fact$refunded_vnd) == 100000,
  sum(payment_fact$failed_flag) == 2L
)
~~~

Ở đây `amount_vnd` của giao dịch refund được lưu **dương**, còn việc trừ refund xảy ra **sau khi tổng hợp**. Giao dịch failed được ghi vào chỉ số lần thử thất bại, không cộng vào tiền thu hay hoàn thành công.

### 9.2. summarise payments về một dòng/booking

~~~r
payment_by_booking <- payment_fact %>%
  group_by(booking_id) %>%
  summarise(
    captured_vnd = sum(captured_vnd),
    refunded_vnd = sum(refunded_vnd),
    n_transactions = n(),
    failed_attempts = sum(failed_flag),
    .groups = "drop"
  ) %>%
  mutate(
    net_collected_vnd = captured_vnd - refunded_vnd
  )

stopifnot(
  nrow(payment_by_booking) == 7L,
  n_distinct(payment_by_booking$booking_id) ==
    nrow(payment_by_booking),
  sum(payment_by_booking$n_transactions) == 9L,
  sum(payment_by_booking$captured_vnd) == 4600000,
  sum(payment_by_booking$refunded_vnd) == 100000,
  sum(payment_by_booking$net_collected_vnd) == 4500000
)

print(payment_by_booking %>% arrange(booking_id))
~~~

**Kết quả kỳ vọng:**

| booking_id | captured_vnd | refunded_vnd | n_transactions | failed_attempts | net_collected_vnd |
| --- | ---: | ---: | ---: | ---: | ---: |
| B101 | 1.000.000 | 0 | 1 | 0 | 1.000.000 |
| B102 | 1.200.000 | 0 | 2 | 0 | 1.200.000 |
| B103 | 0 | 0 | 1 | 1 | 0 |
| B104 | 700.000 | 0 | 1 | 0 | 700.000 |
| B105 | 600.000 | 0 | 1 | 0 | 600.000 |
| B107 | 1.100.000 | 100.000 | 2 | 0 | 1.000.000 |
| B108 | 0 | 0 | 1 | 1 | 0 |

B106 không có hàng trong `payment_by_booking` vì không có giao dịch. Hai khoản capture của B102 vẫn được giữ trong **một tổng 1.200.000 VND**, và B107 có thu ròng 1.000.000 VND sau refund.

### 9.3. Nối an toàn về bảng booking

~~~r
booking_with_payment <- booking_fact %>%
  left_join(
    payment_by_booking,
    by = "booking_id",
    relationship = "one-to-one"
  ) %>%
  mutate(
    captured_vnd = coalesce(captured_vnd, 0),
    refunded_vnd = coalesce(refunded_vnd, 0),
    net_collected_vnd = coalesce(net_collected_vnd, 0),
    n_transactions = coalesce(n_transactions, 0L),
    failed_attempts = coalesce(failed_attempts, 0L)
  )

stopifnot(
  nrow(booking_with_payment) == 8L,
  n_distinct(booking_with_payment$booking_id) == 8L,
  sum(booking_with_payment$confirmed_value_vnd) == 4600000,
  sum(booking_with_payment$captured_vnd) == 4600000,
  sum(booking_with_payment$refunded_vnd) == 100000,
  sum(booking_with_payment$net_collected_vnd) == 4500000
)

print(booking_with_payment %>%
  select(
    booking_id, channel, booking_status,
    confirmed_value_vnd, captured_vnd,
    refunded_vnd, net_collected_vnd
  ))
~~~

Ở đây `relationship = "one-to-one"` kiểm tra rằng **mỗi hàng bên trái khớp tối đa một hàng bên phải và ngược lại**. Điều kiện này đúng vì cả `booking_fact` và `payment_by_booking` có một hàng/booking_id. Nếu bảng thanh toán tổng hợp lại xuất hiện hai hàng cùng booking_id, phép join phải báo vấn đề thay vì âm thầm nhân dòng.

**Chính sách điền NA bằng 0 chỉ là giả định minh họa:** B106 không có giao dịch được xem là 0 khi hệ thống thanh toán đã được xác nhận **đầy đủ trong phạm vi kỳ và trạng thái**. Trên dữ liệu thật, cần phân biệt “không phát sinh giao dịch” với “giao dịch chưa đồng bộ”; nên lưu thêm cờ `has_payment_record` hoặc trạng thái nguồn trước khi `coalesce` nếu cần.

### 9.4. Tổng hợp báo cáo cuối theo kênh

~~~r
final_channel_report <- booking_with_payment %>%
  group_by(channel) %>%
  summarise(
    n_bookings = n(),
    n_confirmed = sum(confirmed_flag),
    confirmed_value_vnd = sum(confirmed_value_vnd),
    captured_vnd = sum(captured_vnd),
    refunded_vnd = sum(refunded_vnd),
    net_collected_vnd = sum(net_collected_vnd),
    .groups = "drop"
  ) %>%
  mutate(
    confirmed_rate = n_confirmed / n_bookings
  ) %>%
  arrange(channel)

print(final_channel_report)

stopifnot(
  sum(final_channel_report$n_bookings) == 8L,
  sum(final_channel_report$n_confirmed) == 5L,
  sum(final_channel_report$confirmed_value_vnd) == 4600000,
  sum(final_channel_report$captured_vnd) == 4600000,
  sum(final_channel_report$refunded_vnd) == 100000,
  sum(final_channel_report$net_collected_vnd) == 4500000
)
~~~

| channel | n_bookings | n_confirmed | confirmed_rate | confirmed_value_vnd | captured_vnd | refunded_vnd | net_collected_vnd |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| app | 4 | 2 | 50,00% | 1.900.000 | 1.900.000 | 0 | 1.900.000 |
| web | 4 | 3 | 75,00% | 2.700.000 | 2.700.000 | 100.000 | 2.600.000 |
| **Tổng** | **8** | **5** | **62,50%** | **4.600.000** | **4.600.000** | **100.000** | **4.500.000** |

Đây là bảng tổng hợp **theo kênh của lượt đặt**. Nếu muốn dòng tiền thực nhận **theo ngày giao dịch**, phải có timestamp của từng giao dịch và nhóm theo ngày giao dịch, **không được dùng booking_date thay thế một cách ngầm định**.

## 10. Bảng mẫu quyết định chọn động từ dplyr

| Muốn làm gì? | Chọn gì? | Grain kỳ vọng sau thao tác |
| --- | --- | --- |
| Chỉ giữ lượt confirmed trong kỳ | `filter(booking_status == "confirmed", ...)` | Một hàng/booking còn lại |
| Tạo cột giá trị và cờ confirmed | `mutate(...)` | Vẫn một hàng/booking |
| Tính một tỷ lệ kênh, gắn vào mỗi booking | `group_by(channel) %>% mutate(...)` | Vẫn một hàng/booking, thống kê nhóm lặp có chủ đích |
| Tính tổng và đếm theo kênh | `group_by(channel) %>% summarise(...)` | Một hàng/kênh |
| Tính theo ngày × kênh | `group_by(booking_date, channel) %>% summarise(...)` | Một hàng/tổ hợp ngày-kênh quan sát được |
| Bổ sung nhãn kênh từ bảng lookup | `left_join(..., relationship="many-to-one")` | Một hàng/booking nếu bảng lookup duy nhất theo kênh |
| Chọn booking có ít nhất một giao dịch | `semi_join(...)` | Tập con booking, không nhân dòng do số giao dịch |
| Tìm booking chưa có giao dịch | `anti_join(...)` | Tập booking không có khóa khớp |
| Ghép tiền đã thu vào booking | Tổng hợp payment theo booking, sau đó `left_join()` | Một hàng/booking |
| Tìm ID giao dịch không khớp booking | `payments %>% anti_join(bookings, ...)` | Grain giao dịch bị thiếu liên kết |

Một cách phân biệt ngắn: **`filter` chọn dòng; `mutate` tạo/sửa cột; `summarise` giảm dữ liệu về nhóm; `join` kết hợp bảng theo khóa**. Chọn sai thời điểm gọi một trong bốn động từ có thể làm thay đổi **đối tượng** mà KPI đang đo.

## 11. Kiểm tra chất lượng và tái lập pipeline

### 11.1. Những kiểm tra nên có ở từng tầng

**Trước khi biến đổi:**

- `booking_id` không thiếu, không trùng; `transaction_id` không thiếu, không trùng.
- Các trạng thái, kênh và loại giao dịch nằm trong miền đã định nghĩa.
- `nights` dương; `nightly_vnd` và `amount_vnd` không âm, cùng đơn vị VND.
- Khoảng ngày và quy tắc timezone được xác nhận, không trộn timestamp theo vùng khác nhau.

**Sau `filter`:**

- Số hàng giảm như kỳ vọng và không bị mất các đối tượng cần ở mẫu số.
- Dữ liệu `NA` được xử lý theo chính sách, không âm thầm loại nhóm quan trọng.

**Sau `mutate`:**

- Các cờ có miền 0/1, không bất ngờ có NA.
- Giá trị tính được có kiểu số phù hợp; chưa làm tròn trước bước tổng hợp.
- Số hàng vẫn khớp với bảng gốc.

**Sau `summarise`:**

- Khóa nhóm duy nhất trong bảng tổng hợp.
- Tổng tử số/mẫu số và tổng tiền theo nhóm đối soát với nguồn cùng phạm vi.
- Không cộng số khách unique qua nhóm khi khách có thể xuất hiện ở nhiều nhóm.

**Sau `join`:**

- Biết trước quan hệ one-to-one/many-to-one/one-to-many.
- Đối soát số hàng, số khóa duy nhất và các khóa không khớp bằng `anti_join`.
- Cộng các đại lượng cấp booking **chỉ sau khi** bảo đảm không bị fan-out.
- Phân biệt dữ liệu 0 thực sự với dữ liệu thiếu/chưa cập nhật.

### 11.2. Một hàm đối soát đơn giản

~~~r
validate_booking_level <- function(data, expected_rows) {
  stopifnot(
    nrow(data) == expected_rows,
    !anyNA(data$booking_id),
    n_distinct(data$booking_id) == nrow(data)
  )
  invisible(TRUE)
}

validate_booking_level(bookings, 8L)
validate_booking_level(booking_fact, 8L)
validate_booking_level(booking_with_payment, 8L)

# Kiểm tra tổng tiền không đổi khi join bảng đã aggregate.
stopifnot(
  sum(booking_fact$confirmed_value_vnd) ==
    sum(booking_with_payment$confirmed_value_vnd)
)

# Kiểm tra các giao dịch đều có khóa booking thuộc tập mẫu.
stopifnot(
  nrow(anti_join(payments, bookings, by = "booking_id")) == 0L
)

cat("PASS: đúng grain booking, không mất hoặc nhân booking.\n")
~~~

**Giới hạn:** các phép `stopifnot` chỉ kiểm tra các điều kiện đã viết ra. Dữ liệu vẫn có thể sai vì thiếu nhóm khách, sự kiện đến muộn, định nghĩa trạng thái không nhất quán hoặc nguồn chuẩn khác bị sai. Cần ghi phiên bản nguồn, thời gian chốt và kiểm soát quyền truy cập khi dùng trong sản phẩm thật.

### 11.3. Khả năng tái lập

Có thể chạy mã trong một tệp `.R` hoặc R Markdown/Quarto. Hãy khai báo dữ liệu nguồn và các biến ngay trong bài chạy, dùng pipe có đầu vào rõ, ghi phiên bản thư viện, **chạy từ phiên R mới** và đối soát kết quả kỳ vọng. Không dựa vào đối tượng đang còn trong Global Environment từ lần thực thi trước.

Trong dự án thực, có thể dùng công cụ quản lý môi trường như `renv` nếu được tổ chức lựa chọn, nhưng một bản khóa thư viện **không thay thế** snapshot dữ liệu và mô tả định nghĩa KPI. Bài này không yêu cầu cài thêm công cụ ngoài `dplyr`/`tibble`.

## 12. Liên hệ EDA, kiểm định, phân khúc và dự báo

- **Khám phá dữ liệu (EDA):** dùng `filter` để định nghĩa cohort, `mutate` để tạo biến chất lượng, `summarise` để hiểu phân phối theo nhóm. Cần báo rõ điều kiện lọc để người khác biết mẫu bị thu hẹp như thế nào.
- **Phân khúc:** `group_by(channel)` cho bảng tỷ lệ theo kênh; có thể thêm khu vực, nhóm tài sản hoặc tháng. Nhưng không mặc định nhóm nhỏ có đủ cỡ mẫu để suy rộng.
- **Kiểm định giả thuyết:** khi một khách có nhiều booking, các dòng booking không nhất thiết độc lập. Chọn đơn vị kiểm định và ước lượng sai số phù hợp; không dùng `n()` ở mức booking rồi gọi là số khách độc lập.
- **Phân tích thử nghiệm:** trước khi ghép bảng assignment với booking, phải xác minh tính duy nhất của khóa thí nghiệm, cửa sổ exposure và thuộc tính outcome. Một join nhân dòng có thể bóp méo hiệu ứng giữa nhóm.
- **Dự báo:** sau `summarise` theo ngày cần kiểm tra đủ lịch ngày, ngày bị thiếu, thời điểm dữ liệu sẵn sàng và thay đổi tracking. Không biến ngày không nhận dữ liệu thành ngày có doanh số 0.
- **Khuyến nghị kinh doanh:** các tỷ lệ 75% web và 50% app trong **tám booking giả định** chỉ là mô tả. Không kết luận web gây ra hiệu quả tốt hơn app; cần dữ liệu đủ đại diện, biến gây nhiễu, hiệu quả kinh tế và thiết kế đánh giá.

## 13. Những lỗi thường gặp khi dùng dplyr

| Lỗi | Vì sao gây hại | Cách tránh |
| --- | --- | --- |
| Lọc chỉ giữ confirmed trước khi tính tỷ lệ xác nhận | Mẫu số mất cancelled, tỷ lệ thành 100% | Giữ tổng thể đủ điều kiện, tạo `confirmed_flag` rồi `summarise` |
| Dùng `n()` để gọi là số khách | Một khách có thể có nhiều booking | Dùng `n_distinct(customer_id)` nếu KPI theo khách |
| Bỏ qua `NA` trong `filter` | Hàng chưa biết bị loại im lặng | Kiểm tra thiếu và dùng `is.na()` khi cần |
| `sum(x, na.rm=TRUE)` cho mọi cột | Che mất dữ liệu còn thiếu, có thể tạo tổng sai | Có báo cáo completeness và quy tắc missing |
| Không gọi `ungroup()` sau mutate theo nhóm | Thao tác sau bị ảnh hưởng bởi nhóm còn lưu | Dùng `ungroup()` hoặc `.groups="drop"` đúng chỗ |
| Cộng một cột tổng nhóm đã lặp trên từng hàng | Tổng tiền/đếm bị nhân | Tính ở bảng mức nhóm hoặc dùng khóa duy nhất |
| Nối raw payment vào booking rồi cộng booked value | Một booking có nhiều giao dịch làm lặp giá trị | `summarise` payments theo booking trước `left_join` |
| Dùng `inner_join` mặc định cho báo cáo toàn bộ booking | Đơn không có payment bị mất | Xác định mục đích, thường dùng `left_join` và kiểm tra unmatched |
| Không kiểm tra uniqueness phía phải | Một dòng bên trái khớp nhiều dòng bên phải | Dùng `relationship` và kiểm tra `n_distinct` |
| Dùng tiền capture thành công làm doanh thu kế toán | Không phản ánh refund/settlement/quy tắc ghi nhận | Tách captured, refunded, net và định nghĩa doanh thu riêng |
| Gộp trung bình tỷ lệ các nhóm không cùng kích thước | Tổng tỷ lệ chung sai trọng số | Dùng tổng tử số / tổng mẫu số |
| Coi chênh lệch KPI giữa kênh là tác động | Dẫn tới quyết định nhân quả không có thiết kế | Nêu giới hạn và đánh giá biến gây nhiễu |

## 14. Tự thực hành

**Bài 1 — filter và mẫu số.** Từ bảng `bookings`, lọc mọi booking confirmed và tính tỷ lệ confirmed trên kết quả lọc. Vì sao tỷ lệ vừa tính không dùng được làm KPI toàn bộ tám lượt? Viết phép tính đúng.

**Bài 2 — mutate và giá trị lượt.** Viết `mutate()` tạo `booking_value_vnd`, `confirmed_flag`, `confirmed_value_vnd`. Hãy đối chiếu ba tổng: tất cả giá trị booking, số confirmed và tổng giá trị confirmed.

**Bài 3 — summarise nhiều nhóm.** Tính số booking và số confirmed theo `booking_date × channel`. Có bao nhiêu hàng nhóm được quan sát? Tính tỷ lệ confirmed toàn giai đoạn bằng tổng tử số/mẫu số, không lấy trung bình tỷ lệ từng nhóm.

**Bài 4 — join và dữ liệu thiếu.** Dùng `semi_join`/`anti_join` để tìm các booking có và không có giao dịch. Có bao nhiêu booking không có giao dịch? Có bao nhiêu giao dịch không khớp booking?

**Bài 5 — fan-out.** JOIN trực tiếp `booking_fact` và `payments`, không tổng hợp trước. Kết quả có bao nhiêu hàng? Tổng `confirmed_value_vnd` bị cộng thành bao nhiêu, sai lệch với tổng đúng là bao nhiêu? Vì sao `count_distinct(booking_id)` riêng không phát hiện được sai lệch?

**Bài 6 — tiền thu ròng.** Dùng `mutate` để phân loại capture/refund/failed, sau đó `group_by(booking_id)` và `summarise`. Tính captured, refunded, net của B107 và tổng toàn bộ. Giải thích vì sao trạng thái failed của B108 không được cộng vào captured.

**Bài 7 — câu hỏi suy luận.** Báo cáo web có tỷ lệ confirmed 75%, app 50%. Có đủ căn cứ tăng ngân sách web hoặc khẳng định web **gây ra** xác nhận cao hơn không? Cần những dữ liệu và phương pháp bổ sung nào?

### Gợi ý tự đối chiếu

1. **Bài 1:** Sau lọc chỉ còn **5/5 confirmed**, tạo tỷ lệ 100% trên **tập đã loại cancelled**. KPI toàn bộ là **5/8 = 62,50%**, phải lấy mẫu số từ tám booking đủ điều kiện.
2. **Bài 2:** Tổng booked value mọi booking **6.900.000 VND**, có **5 lượt confirmed**, tổng confirmed booked value **4.600.000 VND**.
3. **Bài 3:** Có **6 tổ hợp ngày × kênh được quan sát**; tổng 8 lượt, 5 confirmed, tỷ lệ chung **62,50%**. Với 01/10: 3 lượt, 2 confirmed; 02/10: 3 lượt, 2 confirmed; 03/10: 2 lượt, 1 confirmed.
4. **Bài 4:** `semi_join` giữ **7 booking** có ít nhất một giao dịch; `anti_join(bookings, payments)` trả **B106**, đúng một booking; `anti_join(payments, bookings)` trả **0 giao dịch** orphan trong ví dụ.
5. **Bài 5:** `left_join` raw tạo **10 hàng**; tổng confirmed value bị cộng thành **6.900.000 VND** thay vì **4.600.000 VND**, sai lệch **2.300.000 VND** do B102/B107 mỗi booking có hai giao dịch. Số ID phân biệt vẫn là 8 nên không kiểm soát được tổng tiền.
6. **Bài 6:** B107 captured **1.100.000**, refunded **100.000**, net **1.000.000 VND**. Tổng captured **4.600.000**, refunded **100.000**, net **4.500.000 VND**. B108 chỉ có giao dịch failed nên captured = 0 theo quy tắc giả định.
7. **Bài 7:** **Chưa đủ.** Tập tám booking giả định quá nhỏ, không ngẫu nhiên và không có dữ liệu chi phí/phiên truy cập, cơ cấu khách, giá, kỳ dài hoặc thiết kế so sánh tác động. Phải định nghĩa KPI theo đúng mẫu số, kiểm tra chất lượng/khác biệt nhóm, ước lượng độ bất định và nếu cần nhân quả thì dùng thiết kế thí nghiệm hoặc phương pháp phù hợp có giả định rõ.

## Ghi nhớ

- **`filter` quyết định ai còn trong mẫu**; lọc sai đối tượng sẽ làm sai mẫu số trước cả bước tổng hợp.
- **`mutate` tạo biến nghiệp vụ ở grain hiện tại**; dùng cờ 0/1 và giá trị có điều kiện để giảm nguy cơ hiểu sai KPI.
- **`group_by + summarise` tạo bảng cấp nhóm**; chọn đúng khóa, kiểm tra số nhóm và tổng đối soát, đặt `.groups` tường minh.
- **JOIN có thể thay đổi số hàng**: kiểm tra khóa duy nhất, unmatched và quan hệ; tổng hợp nguồn một-nhiều về cùng grain **trước khi cộng đại lượng cấp booking**.
- **Số đúng vẫn cần nghĩa đúng**: captured, refunded, confirmed booked value và doanh thu kế toán không phải cùng một thứ.
- **Mỗi phân tích phải tái lập được** với code, dữ liệu, phiên bản và điều kiện lọc được ghi rõ; kết luận về chênh lệch nhóm không tự chứng minh nhân quả.

Với thói quen **“xác định grain → filter → mutate → summarise → join an toàn → đối soát → nêu giới hạn”**, người làm DATA_ANALYTICS có thể biến dữ liệu thô thành báo cáo đáng tin để tiếp tục khám phá, phân khúc, kiểm định giả thuyết, phân tích thử nghiệm, dự báo và đề xuất hành động có căn cứ.
