# Làm việc với vector, factor, data frame và tibble

## Mục tiêu học tập

Trong chương **Phân tích bằng R** của module **DATA_ANALYTICS**, việc chọn đúng cấu trúc dữ liệu ảnh hưởng trực tiếp đến khả năng biến câu hỏi kinh doanh thành kế hoạch phân tích, khám phá dữ liệu, kiểm định giả thuyết, phân khúc, dự báo và đề xuất khuyến nghị có căn cứ.

Sau bài này, bạn có thể:

1. Tạo và thao tác với **vector** trong R, hiểu kiểu dữ liệu, phép toán theo phần tử, chỉ mục và cách xử lý giá trị thiếu.
2. Sử dụng **factor** để biểu diễn biến phân loại; kiểm soát **levels**, thứ tự nhóm, giá trị chưa biết và những lỗi ép factor thành số.
3. Tạo, kiểm tra và lọc **data frame** trong base R, phân biệt việc lấy một cột dưới dạng vector và lấy bảng một cột.
4. Chuyển dữ liệu sang **tibble** và sử dụng các thao tác phổ biến của hệ sinh thái tidyverse; nhận biết điểm khác so với data frame.
5. Tính một số KPI theo nhóm từ cùng bộ booking giả lập và xác minh được kết quả bằng tay.
6. Nhận biết các lỗi như **mã khách hàng mất số 0 đầu**, tái sử dụng vector khác độ dài, quên xử lý NA, phân nhóm thiếu cấp và dùng sai đơn vị phân tích.

## 1. Bối cảnh kinh doanh và bộ dữ liệu dùng xuyên suốt

Giả sử nền tảng đặt chỗ cho thuê muốn trả lời:

> “Trong tháng 10/2026, mỗi kênh Web, App, Partner có bao nhiêu booking hoàn tất, tổng giá trị booking hoàn tất và giá trị bình quân trên một booking hoàn tất là bao nhiêu?”

Trước khi so sánh giữa các kênh, ta cần biết kiểu của từng cột, trạng thái nào được tính và cách biểu diễn nhóm trong R.

Dữ liệu dưới đây **hoàn toàn giả lập**; mỗi dòng đại diện cho **một booking duy nhất**, ngày tạo thuộc tháng 10/2026, giá trị tiền tính bằng VND. Đây là giá trị đặt chỗ giả lập, **không mặc nhiên là doanh thu thuần**.

| booking_id | customer_id | channel | status | amount_vnd | created_date |
| --- | --- | --- | --- | ---: | --- |
| R001 | 000124 | Web | completed | 120.000 | 2026-10-01 |
| R002 | 000007 | App | completed | 180.000 | 2026-10-02 |
| R003 | 000124 | Web | cancelled | 200.000 | 2026-10-03 |
| R004 | 091250 | Partner | completed | 90.000 | 2026-10-04 |
| R005 | 120000 | App | completed | 250.000 | 2026-10-04 |
| R006 | 000007 | Web | pending | 150.000 | 2026-10-05 |
| R007 | 091250 | Partner | completed | 110.000 | 2026-10-07 |
| R008 | 000900 | App | completed | 140.000 | 2026-10-08 |

Quy tắc phân tích của ví dụ:

- **Booking hoàn tất** là dòng có status bằng **completed** tại ngày chốt giả lập.
- **Tổng giá trị hoàn tất** là tổng amount_vnd của các dòng completed, không cộng cancelled/pending.
- **Giá trị bình quân/booking hoàn tất** là tổng giá trị hoàn tất chia số booking completed tương ứng.
- **customer_id** là **mã định danh**, phải lưu dưới dạng chuỗi để giữ những số 0 ở đầu.
- **channel** và **status** là các biến phân loại; **created_date** là ngày, không phải chuỗi dùng để cộng.
- **Một khách có thể có nhiều booking**. Vì vậy mã customer_id lặp trong bảng booking không phải lỗi khóa; booking_id mới là khóa duy nhất theo giả định.

Dữ liệu có tám booking, trong đó **sáu completed**, một cancelled và một pending. Tổng giá trị của **sáu booking hoàn tất** là **890.000 VND**. Những con số này sẽ được dùng nhất quán để đối chiếu code.

## 2. Vector: đơn vị dữ liệu cơ bản trong R

Một **atomic vector** là dãy các phần tử **cùng kiểu cơ bản**. R có nhiều kiểu vector thường gặp:

| Kiểu | Ví dụ | Công dụng phân tích |
| --- | --- | --- |
| **logical** | TRUE, FALSE | Đánh dấu booking hợp lệ hoặc điều kiện lọc |
| **integer** | 2L, 8L | Số lượng hoặc giá trị nguyên |
| **double/numeric** | 120000, 0.15 | Số tiền, khoảng cách, tỷ lệ tính toán |
| **character** | "000124", "Web" | Mã định danh, tên nhóm, ký tự |
| **complex** | 1 + 2i | Ít gặp trong KPI kinh doanh |
| **raw** | Dữ liệu byte | Xử lý nhị phân, không phải loại chính cho bảng booking |

Dạng ngày **Date** trong R là một lớp có biểu diễn nội bộ dựa trên số ngày, không phải kiểu atomic cơ bản mới. Tương tự, **factor** dùng mã nguyên bên trong nhưng có lớp và danh sách nhãn mức.

### 2.1. Tạo vector với c()

~~~r
booking_id <- c("R001", "R002", "R003")
customer_id <- c("000124", "000007", "000124")
amount_vnd <- c(120000, 180000, 200000)
is_completed <- c(TRUE, TRUE, FALSE)

length(booking_id)   # 3
typeof(customer_id)  # "character"
typeof(amount_vnd)   # "double" trong ví dụ này
typeof(is_completed) # "logical"

amount_vnd[1]        # 120000: R đánh chỉ mục từ 1
amount_vnd[2:3]      # 180000 200000
~~~

Trong R, **chỉ mục bắt đầu từ 1**, khác với Python/NumPy thường bắt đầu từ 0. Dùng dấu ngoặc vuông **[ ]** để chọn một hoặc nhiều phần tử.

### 2.2. Phép toán theo phần tử và phép tổng hợp

~~~r
fee_vnd <- c(30000, 45000, 18000)
cost_vnd <- c(20000, 30000, 15000)

profit_vnd <- fee_vnd - cost_vnd
profit_vnd                 # 10000 15000 3000

profit_margin <- profit_vnd / fee_vnd
round(100 * profit_margin, 2)
# 33.33 33.33 16.67

sum(profit_vnd)            # 28000
mean(profit_margin)        # 0.2777778...
sum(profit_vnd) / sum(fee_vnd)
# 0.3010753...
~~~

**fee_vnd − cost_vnd** tạo một kết quả cho mỗi vị trí; **sum()** và **mean()** tạo chỉ số tổng hợp. Trung bình đơn giản ba tỷ lệ lợi nhuận (khoảng 27,78%) khác với **tổng lợi nhuận / tổng phí** (khoảng 30,11%) vì các phí có mức trọng số khác nhau.

**Quy tắc đơn vị:** VND trừ VND ra VND; VND chia VND ra tỷ lệ không thứ nguyên. Khi phần mềm không lưu metadata đơn vị, phải ghi rõ bằng tên cột và hợp đồng dữ liệu.

### 2.3. Cẩn thận khi R tái sử dụng phần tử vector (*recycling*)

Khi hai vector có độ dài khác nhau, R cơ sở có thể **lặp lại vector ngắn** để thực hiện phép toán. Điều này hữu ích khi cộng một hằng số, nhưng nguy hiểm nếu hai vector đáng lẽ ứng với cùng các booking.

~~~r
fees <- c(100, 200, 300, 400)
costs <- c(10, 20)

fees - costs
# 90 180 290 380
# Vector costs được lặp lại thành 10, 20, 10, 20.
~~~

Vì độ dài 4 là bội của 2, phép toán có thể chạy **không có cảnh báo**, dù hai vector chỉ có hai khoản chi phí. Nếu độ dài không chia hết nhau, base R thường phát cảnh báo nhưng vẫn có thể trả kết quả.

Đối với phép trừ theo booking, cần kiểm tra rõ:

~~~r
stopifnot(
  length(fees) == length(costs)
)
~~~

Dòng kiểm tra trên **cố ý thất bại** với hai vector minh họa. Trong thực hành, không chạy nó như điều kiện thành công mà phải sửa dữ liệu nguồn trước. Khi các vector đến từ nhiều bảng, kiểm tra **cùng thứ tự booking_id** còn quan trọng hơn chỉ kiểm tra độ dài.

### 2.4. R có thể tự ép kiểu khi trộn phần tử

~~~r
x <- c(10, 20, "30")

typeof(x) # "character"
x         # "10" "20" "30"
~~~

Vì atomic vector phải có một kiểu, số thường bị ép thành chuỗi khi trộn với character. Phép tính trên vector này cần quy trình chuyển kiểu được kiểm soát. Không tự dùng **as.numeric()** nếu dữ liệu chứa dấu phân cách nghìn, đơn vị tiền, giá trị không hợp lệ hoặc mã khách hàng.

Một chuỗi **"000124"** có thể chuyển thành số **124** và mất hai số 0 đầu. Với **mã định danh**, không được làm điều đó.

## 3. Giá trị thiếu trong vector: NA, NaN, NULL

R có các khái niệm khác nhau:

- **NA:** giá trị bị thiếu trong vector; có các dạng như **NA_real_**, **NA_integer_**, **NA_character_**.
- **NaN:** kết quả số không xác định, ví dụ **0/0**; **is.na(NaN)** cũng trả TRUE.
- **NULL:** đối tượng rỗng hoặc không có thành phần, không đồng nghĩa với một dòng dữ liệu có giá trị thiếu.
- **Inf/-Inf:** giá trị vô cực có thể xuất hiện trong phép chia số; không phải số tiền hoặc tỷ lệ bình thường.

~~~r
amount <- c(120000, NA_real_, 90000)

is.na(amount)
# FALSE TRUE FALSE

sum(amount)
# NA

sum(amount, na.rm = TRUE)
# 210000

sum(is.na(amount))
# 1: có một dòng thiếu giá trị
~~~

**na.rm = TRUE** giúp tính tổng trên **những giá trị không thiếu**, nhưng không có nghĩa dữ liệu đã đầy đủ. Nếu dòng thiếu là một booking lớn, tổng 210.000 sẽ thấp hơn tổng thực. Trong phân tích kinh doanh, phải ghi **số dòng thiếu**, tỷ lệ thiếu và cách xử lý được thống nhất.

Dùng **is.na(x)** để kiểm tra giá trị thiếu, không dùng **x == NA** vì kết quả so sánh với NA thường vẫn là NA.

~~~r
x <- c(10, NA_real_, 20)
x[!is.na(x)]  # 10 20
~~~

Khi lọc theo một điều kiện có NA, base R có thể giữ lại các dòng **NA giả** do chỉ mục logical chưa xác định. Vì vậy nên xử lý rõ:

~~~r
status <- c("completed", NA_character_, "pending")

ok <- !is.na(status) & status == "completed"
status[ok]
# "completed"
~~~

Không tự biến status thiếu thành **pending** hay **cancelled** nếu nghiệp vụ chưa xác nhận.

## 4. Factor: biểu diễn và quản lý biến phân loại

**factor** phù hợp với những cột mang giá trị thuộc một danh sách nhóm, như **kênh**, **trạng thái booking** hoặc **mức ưu tiên**. Factor không chỉ lưu nhãn hiển thị mà còn có **levels**, giúp sắp xếp, tổng hợp và xây mô hình theo các cấp nhóm được chỉ định.

### 4.1. Factor danh nghĩa (*nominal*)

~~~r
channels <- c(
  "Web", "App", "Web", "Partner",
  "App", "Web", "Partner", "App"
)

channel_factor <- factor(
  channels,
  levels = c("Web", "App", "Partner")
)

channel_factor
levels(channel_factor)
# "Web" "App" "Partner"

table(channel_factor)
# Web      App  Partner
#   3        3        2
~~~

**Levels** quy định danh mục và thứ tự hiển thị. Chúng không có nghĩa Web lớn hơn App hay Partner có chất lượng kém hơn. Đây là **factor danh nghĩa**, chưa có thứ bậc.

Nếu dữ liệu mới chứa một giá trị **"Affiliate"** nhưng levels chỉ có Web, App, Partner, giá trị đó có thể chuyển thành **NA** khi tạo factor. Đây là cảnh báo quan trọng rằng xuất hiện kênh mới hoặc dữ liệu sai chuẩn, không phải lý do để tự động xóa dòng.

~~~r
factor(
  c("Web", "Affiliate"),
  levels = c("Web", "App", "Partner")
)
# Web <NA>
~~~

Khi có nhóm chưa biết, nên kiểm tra và xử lý theo hợp đồng danh mục: thêm cấp hợp lệ, lập nhóm Unknown có định nghĩa, hoặc yêu cầu chủ sở hữu dữ liệu xác nhận. Không để dòng kênh lạ bị bỏ khỏi báo cáo mà không ghi nhận.

### 4.2. Factor có thứ tự (*ordered factor*)

Chỉ đặt thứ tự khi nhóm thực sự có quan hệ trước/sau hay thấp/cao:

~~~r
priority <- factor(
  c("High", "Low", "Medium", "High"),
  levels = c("Low", "Medium", "High"),
  ordered = TRUE
)

priority[1] > priority[2]  # TRUE
~~~

Mức ưu tiên **Low < Medium < High** có thể là thứ bậc nghiệp vụ. Tuy nhiên **Web/App/Partner** không có thứ bậc tự nhiên. **Pending/cancelled/completed** cũng là những trạng thái khác bản chất, không nên tự gán thứ tự tăng dần rồi diễn giải thành mức “tốt hơn” nếu không có quy tắc rõ ràng.

### 4.3. Factor không phải số mặc dù có mã nguyên bên trong

Đây là một lỗi R kinh điển:

~~~r
f <- factor(c("120", "75"))

as.integer(f)
# 1 2: đây là mã vị trí level, KHÔNG phải 120 và 75

as.numeric(f)
# 1 2: cũng là mã level

as.numeric(as.character(f))
# 120 75: chuyển về nhãn chuỗi trước, rồi mới parse thành số
~~~

Nếu dữ liệu gốc là số tiền nhưng bị đọc thành factor, **as.numeric(f)** không khôi phục giá trị gốc. Cần đánh giá kiểu và định dạng nguồn, sau đó chuyển một cách hợp lệ; đừng dùng cách này cho customer_id vì mã có số 0 đầu phải được giữ **character**.

### 4.4. Cấp chưa xuất hiện và drop unused levels

Một factor có thể chứa danh mục được khai báo nhưng chưa có quan sát trong tập con:

~~~r
f <- factor(
  c("Web", "App", "Web"),
  levels = c("Web", "App", "Partner")
)

table(f)
# Web  App  Partner
#   2    1        0

f_web <- f[f == "Web"]
levels(f_web)
# "Web" "App" "Partner": vẫn giữ cả levels đã định nghĩa

levels(droplevels(f_web))
# "Web"
~~~

Việc giữ cấp Partner với số 0 có thể hữu ích khi dashboard cần hiển thị **mọi kênh**, kể cả kênh không có booking sau lọc. Nhưng cần phân biệt **0 booking hợp lệ** với **dữ liệu kênh bị thiếu hoặc chưa được tải**.

## 5. Data frame: bảng nhiều cột có thể khác kiểu dữ liệu

**data.frame** là cấu trúc hai chiều của base R. Mỗi cột là một vector hoặc đối tượng dạng cột phù hợp; các cột phải có **cùng số dòng**, nhưng **có thể khác kiểu**.

Tạo toàn bộ bộ dữ liệu giả lập từ mục 1:

~~~r
bookings <- data.frame(
  booking_id = sprintf("R%03d", 1:8),
  customer_id = c(
    "000124", "000007", "000124", "091250",
    "120000", "000007", "091250", "000900"
  ),
  channel = factor(
    c("Web", "App", "Web", "Partner",
      "App", "Web", "Partner", "App"),
    levels = c("Web", "App", "Partner")
  ),
  status = factor(
    c("completed", "completed", "cancelled", "completed",
      "completed", "pending", "completed", "completed"),
    levels = c("pending", "cancelled", "completed")
  ),
  amount_vnd = c(
    120000, 180000, 200000, 90000,
    250000, 150000, 110000, 140000
  ),
  created_date = as.Date(c(
    "2026-10-01", "2026-10-02", "2026-10-03", "2026-10-04",
    "2026-10-04", "2026-10-05", "2026-10-07", "2026-10-08"
  )),
  stringsAsFactors = FALSE
)

str(bookings)
nrow(bookings)  # 8
ncol(bookings)  # 6
names(bookings)
~~~

**stringsAsFactors = FALSE** nêu rõ không tự chuyển các cột character mới thành factor trong thao tác tạo data frame; hai cột channel và status vẫn là factor vì đã tạo **tường minh**. Hành vi mặc định khi nhập dữ liệu có thể phụ thuộc công cụ và phiên bản, nên tự chỉ định kiểu là cách dễ tái lập hơn.

**Giữ mã khách hàng là chuỗi**:

~~~r
typeof(bookings$customer_id)
# "character"

bookings$customer_id[1]
# "000124"

nchar(bookings$customer_id[1])
# 6
~~~

Nếu chuyển cột này thành numeric, số 0 đầu sẽ biến mất và phép nối bảng theo customer_id có thể sai.

### 5.1. Lấy cột và hàng bằng base R

~~~r
bookings$amount_vnd
# Vector số của cột amount_vnd

bookings[["amount_vnd"]]
# Cũng là một vector số

bookings["amount_vnd"]
# Một data frame CHỈ có một cột

bookings[1, , drop = FALSE]
# Data frame của dòng đầu, vẫn là bảng hai chiều

bookings[1:3, c("booking_id", "channel", "amount_vnd")]
# Ba hàng đầu, ba cột được chọn
~~~

Sự khác biệt giữa **[ ]** và **[[ ]]** quan trọng:

- Với **data frame**, **df["col"]** giữ kết quả dạng bảng một cột.
- **df[["col"]]** lấy vector cột.
- **df[, "col"]** trong base R thường rút gọn thành vector theo quy tắc **drop**; thêm **drop = FALSE** để giữ bảng.

Không xem vector và bảng một cột là hoàn toàn tương đương: một số hàm hoặc bước nối bảng đòi hỏi dạng bảng có tên cột.

### 5.2. Lọc dòng an toàn theo điều kiện

~~~r
completed_mask <- !is.na(bookings$status) &
  bookings$status == "completed"

completed_bookings <- bookings[
  completed_mask, , drop = FALSE
]

nrow(completed_bookings)
# 6

completed_bookings$booking_id
# "R001" "R002" "R004" "R005" "R007" "R008"
~~~

Lọc dựa trên **status**, không dựa trên việc giá trị tiền lớn hơn 0. Booking cancelled hoặc pending vẫn có thể chứa số tiền dự kiến nhưng không thuộc tập giá trị hoàn tất theo định nghĩa của bài.

### 5.3. Kiểm tra cấu trúc và khóa

~~~r
stopifnot(
  nrow(bookings) == 8L,
  length(unique(bookings$booking_id)) == 8L,
  all(!is.na(bookings$booking_id)),
  all(!is.na(bookings$customer_id)),
  all(bookings$amount_vnd >= 0),
  identical(
    levels(bookings$channel),
    c("Web", "App", "Partner")
  )
)
~~~

**booking_id** cần duy nhất vì mỗi dòng là một booking. Nhưng **customer_id** được phép lặp: R001/R003 cùng khách 000124 và R002/R006 cùng khách 000007. Kiểm tra duy nhất sai cấp dữ liệu có thể làm bạn xóa nhầm giao dịch hợp lệ.

Trong thực tế, cũng cần đối chiếu ngày/múi giờ, trạng thái đến muộn, hoàn tiền, bản ghi trùng do JOIN và định nghĩa doanh thu trước khi lập KPI.

## 6. Tính KPI bằng data frame của base R

Tập completed gồm sáu booking: R001, R002, R004, R005, R007 và R008. Có thể tính nhanh:

~~~r
completed_bookings <- bookings[
  bookings$status == "completed", , drop = FALSE
]

completed_count <- nrow(completed_bookings)
completed_total_vnd <- sum(completed_bookings$amount_vnd)
completed_aov_vnd <- completed_total_vnd / completed_count

completed_count      # 6
completed_total_vnd  # 890000
completed_aov_vnd    # 148333.3333...
~~~

**Kiểm tra bằng tay:** 120.000 + 180.000 + 90.000 + 250.000 + 110.000 + 140.000 = **890.000 VND**. Chia cho 6 booking được khoảng **148.333,33 VND/booking**.

### 6.1. Tổng giá trị theo factor channel

~~~r
revenue_by_channel <- tapply(
  completed_bookings$amount_vnd,
  completed_bookings$channel,
  sum
)

revenue_by_channel
# Web      App  Partner
# 120000 570000 200000

table(completed_bookings$channel)
# Web App Partner
#   1   3       2
~~~

Giá trị theo kênh:

| Kênh | Số booking completed | Tổng amount_vnd (VND) | Bình quân (VND/booking) |
| --- | ---: | ---: | ---: |
| Web | 1 | **120.000** | **120.000** |
| App | 3 | **570.000** | **190.000** |
| Partner | 2 | **200.000** | **100.000** |
| **Tổng** | **6** | **890.000** | **148.333,33** |

Tổng bình quân **không phải** trung bình đơn giản ba số 120.000, 190.000 và 100.000, vì mỗi kênh có số booking khác nhau. Bình quân toàn bộ phải tính lại từ **tổng tiền / tổng booking**.

### 6.2. aggregate() tạo lại bảng theo nhóm

~~~r
revenue_table <- aggregate(
  amount_vnd ~ channel,
  data = completed_bookings,
  FUN = sum
)

names(revenue_table)[2] <- "completed_amount_vnd"
print(revenue_table)
~~~

Hàm **aggregate** trả về data frame có **một dòng cho mỗi nhóm** xuất hiện trong kết quả theo thiết lập tương ứng. Nếu có mức factor chưa xuất hiện trong tập con, cần xác định dashboard muốn **hiển thị nhóm với 0** hay bỏ nhóm; không tự suy diễn dữ liệu thiếu thành số 0.

### 6.3. Đếm người dùng khác đếm booking

~~~r
length(unique(completed_bookings$customer_id))
# 5 khách duy nhất hoàn tất booking

nrow(completed_bookings)
# 6 booking hoàn tất
~~~

Khách 091250 có hai booking hoàn tất (R004 và R007); vì vậy **6 booking không tương đương 6 khách**. Nếu KPI là tỷ lệ người dùng chuyển đổi, mẫu số phải là **toàn bộ người dùng đủ điều kiện**, kể cả người không có booking; riêng bảng booking không đủ để xác định mẫu số đó.

## 7. Tibble: bảng hiện đại thường dùng với tidyverse

**tibble** là một dạng mở rộng của data frame, được dùng phổ biến cùng **dplyr**, **readr**, **ggplot2** và các công cụ tidyverse. Tibble giữ cấu trúc cột có kiểu dữ liệu nhưng có cách **in kết quả**, **chọn cột** và **kiểm tra tên cột** thân thiện hơn với quy trình phân tích.

Tibble nằm trong gói **tibble**; không mặc nhiên có trong bản cài đặt base R.

~~~r
library(tibble)

bookings_tbl <- as_tibble(bookings)

class(bookings_tbl)
# "tbl_df" "tbl" "data.frame"

nrow(bookings_tbl)  # 8
names(bookings_tbl)
print(bookings_tbl)
~~~

**as_tibble()** giữ các kiểu cột vốn có như factor, character, numeric và Date. Nó không tự sửa dữ liệu thiếu hoặc đảm bảo bản ghi không trùng. Nếu bảng gốc có lỗi khóa hoặc ép kiểu thì chuyển sang tibble vẫn còn lỗi.

### 7.1. Những khác biệt thực tế giữa data frame và tibble

| Tình huống | data.frame base R | tibble |
| --- | --- | --- |
| In kết quả | Có thể in nhiều dòng/cột | Thường in bản xem trước gọn kèm thông tin kiểu cột |
| Chọn một cột bằng **x["col"]** | Data frame một cột | Tibble một cột |
| Chọn bằng **x[["col"]]** | Vector cột | Vector cột |
| Chọn bằng **x[, "col"]** | Thường rút gọn thành vector | **Giữ tibble** theo hành vi thông dụng |
| Truy xuất bằng **$** | Có thể có trường hợp khớp một phần tên cột | Không dựa vào khớp một phần; tên cột cần chính xác |
| Tên cột | Cần kiểm tra chuẩn hóa tên theo cách khởi tạo | Thường kiểm tra/sửa tên theo chính sách name repair |
| Rownames | Cơ chế quen thuộc của data frame | Nên biểu diễn khóa bằng **cột tường minh** thay vì dựa vào rownames |

Ví dụ:

~~~r
df_one <- bookings[, "amount_vnd"]
tb_one <- bookings_tbl[, "amount_vnd"]

is.numeric(df_one)           # TRUE
inherits(tb_one, "tbl_df")   # TRUE

is.numeric(bookings_tbl[["amount_vnd"]])
# TRUE
~~~

**Bẫy:** sau khi chuyển từ data frame sang tibble, một đoạn code mong **df[, "col"]** trả vector có thể nhận tibble một cột. Khi cần vector, viết rõ **[[ ]]** hoặc hàm trích cột phù hợp để tránh phụ thuộc hành vi rút gọn.

Một lợi ích khác: tibble ít âm thầm đoán tên cột hơn; nếu người viết gọi sai tên, nên sửa tên trong code, không dựa vào khớp một phần. Nhưng không được coi tibble là công cụ tự kiểm định toàn bộ chất lượng dữ liệu.

### 7.2. Tạo tibble trực tiếp

~~~r
small_tbl <- tibble(
  booking_id = c("R101", "R102"),
  channel = factor(
    c("Web", "App"),
    levels = c("Web", "App", "Partner")
  ),
  amount_vnd = c(50000, 80000)
)

print(small_tbl)
~~~

Đây là **ví dụ độc lập** để minh họa cú pháp tạo tibble; không cộng dữ liệu R101/R102 vào bộ R001–R008 của bài toán KPI.

## 8. Làm việc với tibble bằng dplyr

Các động từ của **dplyr** giúp viết pipeline ngắn, diễn đạt dễ kiểm tra:

- **select()**: chọn cột.
- **filter()**: lọc dòng.
- **mutate()**: thêm hoặc thay đổi cột theo vector.
- **group_by()**: xác định nhóm.
- **summarise()**: tính kết quả tổng hợp trên nhóm.
- **arrange()**: sắp xếp dòng.
- **count()**: đếm dòng theo nhóm.

Gói **dplyr** phải được cài đặt và nạp riêng hoặc thông qua tidyverse. Các ví dụ bên dưới sử dụng cú pháp **%>%** từ dplyr.

### 8.1. Chọn cột và lọc dòng

~~~r
library(dplyr)

completed_tbl <- bookings_tbl %>%
  filter(status == "completed") %>%
  select(booking_id, customer_id, channel, amount_vnd)

nrow(completed_tbl)
# 6

completed_tbl %>%
  arrange(channel, desc(amount_vnd))
~~~

Trong **dplyr::filter()**, điều kiện có giá trị **NA** không được giữ lại. Điều này khác với việc dùng chỉ mục logical có NA trong base R, nơi có thể tạo những dòng NA. Dù vậy, để báo cáo chất lượng dữ liệu, vẫn nên kiểm tra **bao nhiêu dòng status thiếu** thay vì chỉ âm thầm loại bỏ.

### 8.2. Tổng hợp KPI và tỷ trọng theo kênh

~~~r
kpi_by_channel <- bookings_tbl %>%
  filter(status == "completed") %>%
  group_by(channel) %>%
  summarise(
    completed_bookings = n(),
    completed_amount_vnd = sum(amount_vnd),
    .groups = "drop"
  ) %>%
  mutate(
    aov_vnd = completed_amount_vnd / completed_bookings,
    revenue_share_pct =
      100 * completed_amount_vnd / sum(completed_amount_vnd)
  ) %>%
  arrange(desc(completed_amount_vnd))

print(kpi_by_channel)
~~~

Kết quả kỳ vọng theo số liệu giả lập:

| channel | completed_bookings | completed_amount_vnd | aov_vnd | revenue_share_pct |
| --- | ---: | ---: | ---: | ---: |
| App | 3 | 570.000 | 190.000 | **64,04%** |
| Partner | 2 | 200.000 | 100.000 | **22,47%** |
| Web | 1 | 120.000 | 120.000 | **13,48%** |

Lý do công thức đúng:

1. **filter** bảo đảm chỉ lấy booking completed.
2. **group_by(channel)** thiết lập đơn vị tổng hợp theo kênh.
3. **summarise(..., .groups = "drop")** tính số booking và giá trị, rồi **bỏ nhóm**. Nhờ đó ở bước mutate, **sum(completed_amount_vnd)** là tổng doanh thu hoàn tất **của mọi kênh**: **890.000 VND**, không phải tổng trong từng kênh.
4. **revenue_share_pct** là tỷ trọng từng kênh trong 890.000 VND, không phải tỷ lệ booking hoàn tất của kênh.

**Lưu ý:** Ba tỷ trọng sau khi làm tròn hai chữ số có thể cộng thành **99,99%** thay vì đúng 100%; đó là sai lệch làm tròn, không phải dấu hiệu mất doanh thu. Hãy đối soát trên giá trị chưa làm tròn.

Nếu muốn hiển thị cả kênh chưa có completed, có thể cấu hình nhóm không bỏ cấp factor chưa xuất hiện hoặc kết hợp với bảng danh mục kênh. Nhưng mức **0 booking** chỉ nên ghi khi dữ liệu thực sự đầy đủ và nguồn xác nhận không phát sinh, không phải khi pipeline thiếu dữ liệu kênh.

### 8.3. Thêm cột dẫn xuất không làm thay đổi số dòng

~~~r
bookings_with_flags <- bookings_tbl %>%
  mutate(
    is_completed = status == "completed",
    amount_thousand_vnd = amount_vnd / 1000
  )

nrow(bookings_with_flags)
# 8

sum(bookings_with_flags$is_completed, na.rm = TRUE)
# 6
~~~

Ở đây **amount_thousand_vnd** có đơn vị **nghìn VND**; nếu người phân tích cộng với cột VND mà không đổi đơn vị, KPI sẽ sai 1.000 lần.

Trong dữ liệu thật, kiểm tra **sum(is.na(is_completed))** trước khi dùng na.rm = TRUE. Một trạng thái thiếu không tương đương với một booking chắc chắn chưa hoàn tất.

## 9. Mối quan hệ giữa vector, factor, data frame và tibble

Bốn khái niệm không phải bốn cách thay thế nhau tùy ý:

| Cấu trúc | Hình dung | Khi nào dùng |
| --- | --- | --- |
| **Vector** | Một dãy giá trị cùng kiểu | Tính toán theo phần tử, tạo cờ, tổng hợp trên một biến |
| **Factor** | Vector phân loại có danh sách mức | Phân nhóm, hiển thị thứ tự nhóm, tạo biến phân loại cho mô hình |
| **Data frame** | Bảng hai chiều có các cột khác kiểu | Nạp và xử lý dữ liệu bảng bằng base R hoặc các gói khác |
| **Tibble** | Data frame mở rộng cho hệ sinh thái tidyverse | Quy trình phân tích bằng select/filter/mutate/group_by/summarise |

Một tibble có thể chứa một cột factor. Một data frame có thể chứa cột character, vector numeric và Date. Khi dùng **[[ ]]** trên tibble, kết quả có thể là một factor hoặc vector khác, tùy cột.

**Chọn dựa trên vai trò dữ liệu:** dữ liệu booking nên lưu dưới dạng bảng; nhãn kênh là factor nếu cần giữ danh mục rõ ràng; số tiền là numeric; mã khách hàng là character. Không ép mọi cột sang factor chỉ để nhóm, hoặc mọi cột sang numeric chỉ để tính nhanh.

### So sánh một vài thao tác

| Nhiệm vụ | Base R với data frame | dplyr với tibble |
| --- | --- | --- |
| Chọn cột | **df[c("a", "b")]** | **select(tbl, a, b)** |
| Lọc theo status | **df[!is.na(df$status) & df$status == "completed", , drop = FALSE]** | **filter(tbl, status == "completed")** |
| Tạo cờ | **df$is_completed <- df$status == "completed"** | **mutate(tbl, is_completed = status == "completed")** |
| Tổng theo kênh | **aggregate(amount_vnd ~ channel, data = df, sum)** | **group_by(tbl, channel) %>% summarise(total = sum(amount_vnd), .groups = "drop")** |
| Sắp xếp | **df[order(df$amount_vnd), ]** | **arrange(tbl, amount_vnd)** |

Không có cấu trúc nào tự bảo đảm tính đúng đắn nghiệp vụ. Một công thức đúng cú pháp nhưng lọc sai status hoặc dùng sai đơn vị vẫn làm báo cáo sai.

## 10. Các bẫy phổ biến và bảng kiểm

| Tình huống | Nguyên nhân | Cách kiểm tra/xử lý |
| --- | --- | --- |
| Customer ID **000124** trở thành **124** | Ép mã định danh sang numeric | Khai báo character khi nhập; kiểm tra độ dài và số 0 đầu |
| Phép trừ hai vector cho kết quả khó hiểu | Vector khác độ dài bị recycling hoặc sắp xếp khác nhau | Kiểm tra **length**, khóa và thứ tự; ghép theo ID trước khi tính |
| Biến tiền bị đọc thành factor | Dữ liệu nguồn sai kiểu hoặc import không tường minh | Kiểm tra **str()**, chuyển từ nhãn theo hợp đồng; không dùng thẳng as.numeric(factor) |
| Kênh mới biến thành **NA** | Không có trong danh sách factor levels | Kiểm tra **levels**, nhóm chưa biết và quy tắc cập nhật danh mục |
| SUM nhỏ hơn kỳ vọng | **NA** bị bỏ qua với na.rm = TRUE hoặc filter bỏ dòng | Báo số dòng thiếu và đối soát tổng nguồn |
| Data frame một cột biến thành vector | Dùng **df[, "col"]** với drop mặc định | Dùng **drop = FALSE** hoặc lấy vector chủ đích bằng **[[ ]]** |
| Code thay đổi khi dùng tibble | Tibble không rút gọn một cột như data frame thông thường | Chốt kiểu kết quả mong đợi, dùng **[[ ]]** nếu cần vector |
| Đếm khách bằng số booking | Một khách có thể tạo nhiều booking | Tách **n()** booking và **n_distinct(customer_id)** khách |
| Tỷ trọng kênh sai mẫu số | Quên **.groups = "drop"** hoặc dùng tổng theo từng nhóm | Xác định mẫu số toàn tập trước khi tính tỷ trọng |
| Tổng AOV sai | Lấy mean của AOV nhóm | Lấy **tổng giá trị / tổng số booking** |
| Tháng/ngày bị đọc thành character | Chưa chuyển bằng as.Date hoặc parser tương ứng | Kiểm tra class, định dạng nguồn và mốc thời gian |
| Dữ liệu giao dịch bị nhân bản sau JOIN | Quan hệ một-nhiều không được kiểm soát | Kiểm tra khóa giao dịch, số dòng và tổng tiền trước/sau JOIN |

### Bảng kiểm trước khi bắt đầu phân tích sâu

1. **Đơn vị quan sát**: mỗi dòng là booking, người dùng, giao dịch hay khách hàng-tháng?
2. **Định danh**: mã giữ kiểu character; khóa được kiểm tra trùng ở cấp phù hợp?
3. **Kiểu cột**: số tiền numeric, ngày Date, trạng thái/kênh character hoặc factor theo hợp đồng?
4. **Factor levels**: danh mục đầy đủ; có nhóm mới hoặc NA phát sinh không?
5. **Missing values**: số dòng thiếu theo biến và chính sách xử lý rõ ràng?
6. **Đơn vị đo**: VND và nghìn VND không bị trộn; số lượng booking khác số lượng khách?
7. **Bộ lọc nghiệp vụ**: status, khoảng thời gian và ngày chốt được xác định thống nhất?
8. **KPI đối soát**: số dòng, số booking completed, tổng amount_vnd và tỷ lệ gộp đúng?
9. **Tái lập**: lưu phiên bản nguồn, quy tắc xử lý, gói R và đoạn mã có thể chạy lại.

## 11. Ứng dụng cho phân khúc, kiểm định và dự báo

### Phân khúc

Kênh là factor thích hợp để nhóm doanh thu và số booking. Tuy nhiên, kênh có **giá trị hoàn tất cao hơn** không mặc nhiên có **tỷ lệ chuyển đổi tốt hơn**, vì số người đủ điều kiện trong từng kênh có thể khác nhau. Nếu phân khúc theo loại sản phẩm hoặc khu vực, cần chốt danh mục nhóm và giải quyết các cấp mới trước khi tổng hợp.

### Kiểm định giả thuyết

Muốn kiểm định liệu **giá trị booking trung bình** khác giữa kênh Web và App, dữ liệu cần chứa booking hoàn tất đúng điều kiện và một biến nhóm rõ ràng. Đồng thời, nhiều booking của cùng khách có thể **không độc lập**; phân tích phải xác định đơn vị lấy mẫu và phương pháp phù hợp. Việc tạo factor kênh chỉ giúp biểu diễn biến nhóm, **không tự khẳng định giả định thống kê**.

### Dự báo

Dùng tibble lưu chuỗi thời gian theo ngày hoặc tháng, vector số lượng booking làm mục tiêu và factor kênh làm biến nhóm nếu mô hình cần. Phải chuẩn hóa ngày, xử lý những ngày **không có booking** khác với những ngày **thiếu dữ liệu**, và chỉ dùng biến đã biết tại thời điểm dự báo. Khi đánh giá sai số, chia dữ liệu theo thời gian để tránh dùng thông tin tương lai.

### Khuyến nghị có căn cứ

Từ dữ liệu giả lập, App có tổng giá trị completed **570.000 VND** và 3 booking, nhưng chưa thể kết luận App **gây ra** kết quả tốt hơn Web. Cần cân nhắc quy mô người dùng, loại sản phẩm, chi phí, hoàn tiền, thời gian và thiết kế phân tích. Dữ liệu được lưu đúng cấu trúc chỉ là bước đầu để đưa ra khuyến nghị đáng tin cậy.

## 12. Tự luyện tập

Mỗi bài chỉ dùng dữ liệu được nêu trong bài này, không cộng dồn với tình huống khác.

### Bài 1 — Vector và đơn vị

Cho hai vector phí **c(30000, 45000, 18000)** và chi phí **c(20000, 30000, 15000)**, đơn vị VND. Viết R tính lợi nhuận từng booking, tổng lợi nhuận và trung bình biên lợi nhuận từng booking. Giải thích vì sao trung bình ba tỷ lệ khác tỷ lệ **tổng lợi nhuận/tổng phí**.

### Bài 2 — Factor và mã khách hàng

Tạo factor cho kênh **c("App", "Web", "App", "Partner")** với levels theo thứ tự **Web, App, Partner**. Vì sao không dùng factor numeric để lưu customer_id **"000124"**? Nếu status xuất hiện một giá trị mới **"chargeback"** nhưng levels không chứa nó, điều gì có thể xảy ra?

### Bài 3 — data frame và lọc booking

Dùng data frame **bookings** của mục 5. Hãy tạo bảng chỉ chứa booking completed, tính số dòng, tổng amount_vnd và số customer_id duy nhất. Vì sao số khách khác số booking?

### Bài 4 — So sánh tibble và data frame

Chạy phép lấy cột **amount_vnd** bằng **[, "amount_vnd"]** trên data frame và tibble. Kiểm tra class hoặc typeof của kết quả. Viết một cách luôn lấy **vector số** ở cả hai trường hợp.

### Bài 5 — KPI theo kênh

Tính số booking completed và tổng amount_vnd theo channel bằng base R hoặc dplyr. Tính bình quân trên booking trong từng kênh và tỷ trọng giá trị hoàn tất của mỗi kênh trong tổng **890.000 VND**. Giải thích vì sao ba tỷ trọng sau làm tròn có thể không cộng đúng 100%.

### Bài 6 — Dữ liệu thiếu và recycling

(a) Vector số tiền **c(120000, NA, 90000)** cho kết quả gì với **sum(x)** và **sum(x, na.rm = TRUE)**? Khi nào việc bỏ NA có thể làm KPI sai?

(b) Nếu phí có bốn phần tử nhưng chi phí có hai phần tử, base R có thể tính phép trừ như thế nào? Tại sao cần xác minh ID và độ dài trước khi tính?

### Gợi ý tự đối chiếu

1. **Bài 1:** Profit **c(10000, 15000, 3000)** VND; tổng **28000 VND**. Trung bình biên lợi nhuận \((1/3+1/3+1/6)/3=5/18\approx27,78\%\). Tỷ lệ tổng \(28000/93000\approx30,11\%\) vì phí của mỗi booking khác nhau.
2. **Bài 2:** Dùng **factor(x, levels = c("Web", "App", "Partner"))**. Mã khách **"000124"** phải là character để bảo toàn số 0. Một trạng thái không thuộc levels được khai báo có thể trở thành **NA** khi ép factor; cần kiểm tra danh mục.
3. **Bài 3:** Có **6 booking completed**, tổng **890.000 VND**, **5 khách duy nhất** vì khách 091250 có hai booking completed.
4. **Bài 4:** Với data frame, **bookings[, "amount_vnd"]** thường là numeric vector; với tibble, **bookings_tbl[, "amount_vnd"]** là tibble một cột. Dùng **bookings[["amount_vnd"]]** và **bookings_tbl[["amount_vnd"]]** để nhận vector ở cả hai.
5. **Bài 5:** Web **1 booking, 120.000 VND, AOV 120.000, tỷ trọng khoảng 13,48%**; App **3 booking, 570.000 VND, AOV 190.000, tỷ trọng khoảng 64,04%**; Partner **2 booking, 200.000 VND, AOV 100.000, tỷ trọng khoảng 22,47%**. Tổng 6 booking, 890.000 VND; các phần trăm đã làm tròn có thể sai lệch 0,01 điểm phần trăm.
6. **Bài 6:** (a) **sum(x)** trả NA; **sum(x, na.rm = TRUE)** trả **210.000**, nhưng không phải tổng đầy đủ nếu dòng thiếu có số tiền thực. (b) R có thể lặp vector chi phí 2 phần tử thành 4 để trừ theo vị trí mà không cảnh báo; nếu không được chỉ định là phép recycling có chủ đích, kết quả có nguy cơ ghép sai booking.

## Kết luận

Trong R, **vector** là nền tảng của các phép toán theo phần tử; **factor** quản lý biến phân loại và danh sách mức; **data frame** lưu bảng nhiều cột khác kiểu; còn **tibble** bổ sung những quy ước thuận tiện cho tidyverse. Người phân tích DATA_ANALYTICS phải kiểm soát **kiểu dữ liệu, mã định danh, khóa, giá trị thiếu, factor levels, cấp dữ liệu và mẫu số KPI** trước khi dùng các cấu trúc này để khám phá dữ liệu, kiểm định, phân khúc, dự báo hoặc đưa ra khuyến nghị kinh doanh có căn cứ.
