# Trực quan hóa theo grammar of graphics bằng ggplot2

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích tư duy **grammar of graphics**: một biểu đồ là sự phối hợp có chủ đích giữa dữ liệu, ánh xạ thẩm mỹ, hình học, phép thống kê, thang đo, hệ tọa độ, phân ô và giao diện.
2. Tạo biểu đồ trong **ggplot2** bằng cách ghép các lớp với toán tử **+**, phân biệt **mapping trong aes()** và **setting ngoài aes()**.
3. Chọn **geom_col**, **geom_line**, **geom_point**, **facet_wrap** và các thang đo phù hợp cho câu hỏi doanh thu, số đơn và tỷ lệ chuyển đổi.
4. Chuẩn bị dữ liệu ở đúng **grain**, tính tỷ lệ từ tử số và mẫu số, tránh đưa giá trị tổng hợp sai cấp vào biểu đồ.
5. Tinh chỉnh nhãn, màu, trục, chú giải, thứ tự nhóm và bố cục để biểu đồ dễ đọc, không làm người xem hiểu nhầm.
6. Đối soát số liệu biểu đồ với dữ liệu nguồn và diễn giải kết quả một cách có giới hạn, không suy ra quan hệ nhân quả chỉ từ hình dạng đường hay cột.

Trong module **DATA_ANALYTICS**, chúng ta chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu; dùng Python hoặc R để khám phá, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc, dự báo và đưa ra khuyến nghị có căn cứ. **Trực quan hóa** là cầu nối giữa phép tính với quyết định: nó giúp nhận ra khác biệt, biến động và ngoại lệ, đồng thời có thể gây hiểu nhầm nếu chỉ số hoặc thiết kế không phù hợp. Bài thuộc phần **Phân tích bằng R**, dùng thư viện **ggplot2** để học cả cú pháp lẫn cách tư duy.

## 1. Grammar of graphics: biểu đồ được tạo từ những thành phần nào?

Khác với cách nghĩ “gọi hàm vẽ biểu đồ cột”, **grammar of graphics** mô tả một biểu đồ như một hệ thống các quy tắc ghép lớp. Ta chọn dữ liệu nào, trường nào ánh xạ lên trục hoặc màu, đối tượng hình học nào dùng để biểu diễn, tính toán thống kê ở đâu và hiển thị bằng thang đo nào.

| Thành phần | Chức năng | Ví dụ trong bài |
| --- | --- | --- |
| **Data** | Bảng dữ liệu đưa vào biểu đồ. | Bảng doanh thu theo ngày × kênh. |
| **Aesthetic mapping — aes()** | Gán biến dữ liệu vào x, y, color, fill, size, shape, group, alpha... | x = date, y = conversion_rate, color = channel. |
| **Geometry — geom_*** | Chọn hình dạng biểu diễn. | geom_col cho tổng tiền; geom_line cho thay đổi theo ngày. |
| **Statistical transformation — stat_*** | Tính biến đổi thống kê trước khi vẽ. | geom_bar mặc định đếm dòng; geom_histogram chia dữ liệu thành bins. |
| **Scales — scale_*** | Quy định cách giá trị dữ liệu chuyển thành vị trí, màu, ký hiệu và nhãn. | Nhãn trục y theo triệu VND hoặc phần trăm. |
| **Coordinate system — coord_*** | Quy định hệ tọa độ và vùng quan sát. | coord_cartesian để phóng vào một khoảng trục. |
| **Faceting — facet_*** | Chia thành nhiều ô biểu đồ theo biến phân nhóm. | Một ô North, một ô South. |
| **Themes, labels, guides** | Trình bày tiêu đề, phông nền, chú giải, bố cục. | theme_minimal, labs, legend.position. |

Mô hình tư duy:

~~~text
DỮ LIỆU ở đúng grain
    ↓
ÁNH XẠ BIẾN: aes(x, y, color, fill, group...)
    ↓
LỚP HÌNH HỌC + PHÉP THỐNG KÊ: geom_col, geom_line, geom_point...
    ↓
THANG ĐO + TỌA ĐỘ: đơn vị VND, %, giới hạn nhìn
    ↓
PHÂN Ô + NHÃN + GIAO DIỆN: facet, labs, theme
    ↓
BIỂU ĐỒ + GIẢI THÍCH CHỈ SỐ, MẪU SỐ VÀ GIỚI HẠN
~~~

Trong ggplot2, các phần được ghép bằng **dấu +**. Một lớp có thể kế thừa ánh xạ chung từ ggplot hoặc khai báo ánh xạ riêng. Chính tính chất ghép lớp khiến cùng một bộ dữ liệu có thể tạo các biểu đồ phục vụ những câu hỏi khác nhau.

### 1.1. Một bộ khung đơn giản

~~~r
library(ggplot2)

# Mẫu cấu trúc, chưa chạy vì chưa tạo data_frame:
# ggplot(data = data_frame, aes(x = bien_x, y = bien_y)) +
#   geom_point() +
#   labs(title = "Tiêu đề", x = "Trục X", y = "Trục Y") +
#   theme_minimal()
~~~

**ggplot()** khai báo dữ liệu và ánh xạ mặc định; **geom_point()** thêm lớp điểm; **labs()** đặt nhãn; **theme_minimal()** quyết định phần giao diện. Khung này không tự chọn đúng grain hay đúng KPI: hai việc đó do người phân tích xác định.

## 2. Bộ dữ liệu thực hành: phiên truy cập, đơn hàng và giá trị đơn

Một nhóm sản phẩm hỏi: **“Giá trị đơn và tỷ lệ chuyển đổi thay đổi ra sao theo ngày, kênh web/app và khu vực North/South?”**

Bộ dữ liệu dưới đây là **số liệu giả định để học**, không phải dữ liệu của công ty thực tế. Mỗi dòng đại diện cho **một ngày × một kênh × một khu vực**. Trường:

- **sessions**: số phiên đủ điều kiện theo quy tắc đo lường giả định.
- **orders**: số đơn chuyển đổi hợp lệ được quy về đúng nhóm; trong ví dụ mỗi phiên tạo tối đa một đơn, nên orders không lớn hơn sessions.
- **revenue_vnd**: tổng giá trị của các đơn hợp lệ ở nhóm đó, đơn vị VND; không mặc định tương đương doanh thu thuần kế toán.
- **conversion_rate**: orders / sessions, chỉ tính khi sessions lớn hơn 0.

| date | channel | region | sessions | orders | revenue_vnd |
| --- | --- | --- | ---: | ---: | ---: |
| 2026-11-01 | web | North | 100 | 10 | 1.200.000 |
| 2026-11-01 | web | South | 80 | 6 | 750.000 |
| 2026-11-01 | app | North | 120 | 18 | 2.340.000 |
| 2026-11-01 | app | South | 100 | 12 | 1.560.000 |
| 2026-11-02 | web | North | 110 | 11 | 1.320.000 |
| 2026-11-02 | web | South | 90 | 9 | 1.080.000 |
| 2026-11-02 | app | North | 130 | 20 | 2.600.000 |
| 2026-11-02 | app | South | 110 | 15 | 1.950.000 |
| 2026-11-03 | web | North | 120 | 12 | 1.440.000 |
| 2026-11-03 | web | South | 100 | 8 | 1.000.000 |
| 2026-11-03 | app | North | 140 | 21 | 2.730.000 |
| 2026-11-03 | app | South | 120 | 18 | 2.340.000 |

**Số kiểm tra nền:**

- Ngày 01/11: **400 phiên**, **46 đơn**, **5.850.000 VND**.
- Ngày 02/11: **440 phiên**, **55 đơn**, **6.950.000 VND**.
- Ngày 03/11: **480 phiên**, **59 đơn**, **7.510.000 VND**.
- Tổng ba ngày: **1.320 phiên**, **160 đơn**, **20.310.000 VND**.
- Theo kênh: **web 600 phiên, 56 đơn, 6.790.000 VND**; **app 720 phiên, 104 đơn, 13.520.000 VND**.
- Tỷ lệ chuyển đổi toàn bộ: **160 / 1.320 ≈ 12,12%**.

Đây là **định nghĩa KPI theo nhóm**. Khi dữ liệu thực tế cho phép nhiều đơn/phiên, cách đếm và mẫu số cần thay đổi theo hợp đồng kinh doanh, chứ không tự giữ giả định đơn/phiên như ở ví dụ.

### 2.1. Nhập dữ liệu và kiểm tra grain bằng R

Chạy các đoạn mã lần lượt trong cùng phiên R, với hai gói **ggplot2** và **dplyr**. Bộ dữ liệu được tạo trực tiếp trong mã, không cần tệp bên ngoài.

~~~r
library(ggplot2)
library(dplyr)

metrics <- tibble::tribble(
  ~date,        ~channel, ~region, ~sessions, ~orders, ~revenue_vnd,
  "2026-11-01", "web",    "North",      100L,     10L,     1200000,
  "2026-11-01", "web",    "South",       80L,      6L,      750000,
  "2026-11-01", "app",    "North",      120L,     18L,     2340000,
  "2026-11-01", "app",    "South",      100L,     12L,     1560000,
  "2026-11-02", "web",    "North",      110L,     11L,     1320000,
  "2026-11-02", "web",    "South",       90L,      9L,     1080000,
  "2026-11-02", "app",    "North",      130L,     20L,     2600000,
  "2026-11-02", "app",    "South",      110L,     15L,     1950000,
  "2026-11-03", "web",    "North",      120L,     12L,     1440000,
  "2026-11-03", "web",    "South",      100L,      8L,     1000000,
  "2026-11-03", "app",    "North",      140L,     21L,     2730000,
  "2026-11-03", "app",    "South",      120L,     18L,     2340000
)

metrics <- metrics %>%
  mutate(
    date = as.Date(date),
    channel = factor(channel, levels = c("web", "app")),
    region = factor(region, levels = c("North", "South")),
    conversion_rate = if_else(
      sessions > 0,
      orders / sessions,
      NA_real_
    )
  )

# Một ngày × một kênh × một khu vực có đúng một dòng.
stopifnot(nrow(metrics) == 12L)
stopifnot(
  nrow(distinct(metrics, date, channel, region)) == nrow(metrics)
)
stopifnot(!anyNA(metrics))
stopifnot(all(metrics$sessions > 0))
stopifnot(all(metrics$orders >= 0))
stopifnot(all(metrics$orders <= metrics$sessions))
stopifnot(all(metrics$revenue_vnd >= 0))

# Số kiểm tra nền.
stopifnot(sum(metrics$sessions) == 1320L)
stopifnot(sum(metrics$orders) == 160L)
stopifnot(sum(metrics$revenue_vnd) == 20310000)
print(metrics)
~~~

**Vì sao chuyển channel và region thành factor?** Factor cho phép quy định **thứ tự nhóm trên trục, chú giải và các ô phân nhóm** thay vì dựa vào thứ tự chữ cái. Ngày nên là **Date** để trục thời gian được sắp xếp và hiển thị đúng; dùng chuỗi chưa chuẩn hóa dễ làm sai thứ tự hoặc lẫn múi giờ.

### 2.2. Tổng hợp đúng cấp trước khi vẽ

Muốn xem doanh thu và tỷ lệ chuyển đổi theo **ngày × kênh**, ta phải gộp North và South trước:

~~~r
daily_channel <- metrics %>%
  group_by(date, channel) %>%
  summarise(
    sessions = sum(sessions),
    orders = sum(orders),
    revenue_vnd = sum(revenue_vnd),
    .groups = "drop"
  ) %>%
  mutate(
    conversion_rate = orders / sessions,
    date_label = format(date, "%d/%m")
  )

print(daily_channel)

stopifnot(nrow(daily_channel) == 6L)
stopifnot(sum(daily_channel$orders) == 160L)
stopifnot(sum(daily_channel$revenue_vnd) == 20310000)
~~~

Kết quả cần đối chiếu:

| date | channel | sessions | orders | revenue_vnd | conversion_rate |
| --- | --- | ---: | ---: | ---: | ---: |
| 01/11 | web | 180 | 16 | 1.950.000 | 8,89% |
| 01/11 | app | 220 | 30 | 3.900.000 | 13,64% |
| 02/11 | web | 200 | 20 | 2.400.000 | 10,00% |
| 02/11 | app | 240 | 35 | 4.550.000 | 14,58% |
| 03/11 | web | 220 | 20 | 2.440.000 | 9,09% |
| 03/11 | app | 260 | 39 | 5.070.000 | 15,00% |

**Không** tính tỷ lệ chuyển đổi ngày × kênh bằng trung bình đơn giản của hai tỷ lệ vùng nếu số phiên khác nhau:

\[
\mathrm{ConversionRate}
=\frac{\sum \mathrm{orders}}{\sum \mathrm{sessions}},
\]

chứ không nhất thiết bằng trung bình cộng của các tỷ lệ từng region.

## 3. Vẽ biểu đồ cột doanh thu với geom_col

Một câu hỏi phổ biến: **“Mỗi ngày, kênh nào có tổng giá trị đơn cao hơn?”** Dữ liệu đã gộp theo ngày × kênh, nên mỗi cột sẽ nhận **giá trị y có sẵn**.

~~~r
p_revenue <- ggplot(
  daily_channel,
  aes(
    x = date_label,
    y = revenue_vnd,
    fill = channel
  )
) +
  geom_col(
    position = position_dodge(width = 0.75),
    width = 0.65
  ) +
  scale_y_continuous(
    labels = scales::label_number(
      scale = 1e-6,
      accuracy = 0.1,
      suffix = " triệu VND",
      decimal.mark = ","
    ),
    expand = expansion(mult = c(0, 0.10))
  ) +
  labs(
    title = "Tổng giá trị đơn theo ngày và kênh",
    subtitle = "Dữ liệu giả định, 01–03/11/2026",
    x = "Ngày",
    y = "Giá trị đơn",
    fill = "Kênh",
    caption = "Chỉ số: tổng revenue_vnd của các nhóm đã xác thực"
  ) +
  theme_minimal(base_size = 12)

print(p_revenue)
~~~

Các thành phần đáng chú ý:

1. **ggplot(daily_channel, ...)** cung cấp đúng bảng **một dòng cho mỗi ngày × kênh**.
2. **aes(x, y, fill)** ánh xạ ngày lên trục ngang, tiền lên trục dọc, kênh vào màu tô cột.
3. **geom_col()** dùng **y đã có sẵn**; không tự đếm dòng.
4. **position_dodge()** xếp cột web và app cạnh nhau để so sánh cùng ngày. Nếu đổi sang position = "stack", cột sẽ chồng để thể hiện **tổng mỗi ngày và thành phần theo kênh**.
5. **scale_y_continuous()** chỉ đổi cách gắn nhãn thành triệu VND; không đổi dữ liệu gốc từ VND.
6. **labs()** ghi tên chỉ số, thời gian và phạm vi. Một biểu đồ không nên chỉ có tiêu đề “Doanh thu” khi nguồn thực tế chỉ phản ánh **giá trị đơn giả định**.

### 3.1. geom_bar và geom_col khác nhau như thế nào?

**geom_bar()** mặc định sử dụng **stat = "count"**: đếm số dòng thuộc mỗi giá trị x. Ví dụ:

~~~r
# Mỗi kênh có 6 dòng ngày × vùng.
# Biểu đồ này đếm dòng dữ liệu, không phải doanh thu hay số đơn.
ggplot(metrics, aes(x = channel)) +
  geom_bar() +
  labs(
    title = "Số dòng tổng hợp theo kênh (không phải số đơn)",
    x = "Kênh",
    y = "Số dòng"
  )
~~~

Kết quả sẽ có **6 dòng web và 6 dòng app**, bởi mỗi kênh có **3 ngày × 2 vùng**. Không được diễn giải đây là **6 đơn**, **6 phiên** hoặc doanh thu của kênh.

**geom_col()** tương đương việc vẽ cột với giá trị y đã được chỉ định, thích hợp khi muốn thể hiện **SUM doanh thu đã tính**. Chỉ nên vẽ trực tiếp trên các nhóm đã được kiểm tra grain; nếu dùng bảng chi tiết không đúng cấp, nhiều cột có thể chồng hoặc nhân bản và khó truy vết.

### 3.2. Dùng stacked bar hay dodged bar?

~~~r
p_revenue_stacked <- ggplot(
  daily_channel,
  aes(x = date_label, y = revenue_vnd, fill = channel)
) +
  geom_col(position = "stack") +
  scale_y_continuous(
    labels = scales::label_number(
      scale = 1e-6,
      suffix = " triệu VND",
      decimal.mark = ","
    )
  ) +
  labs(
    title = "Tổng giá trị đơn theo ngày",
    subtitle = "Phần đóng góp của web và app",
    x = "Ngày", y = "Giá trị đơn", fill = "Kênh"
  ) +
  theme_minimal()

print(p_revenue_stacked)
~~~

- **Dodge (cạnh nhau):** giúp so sánh trực tiếp web với app trong cùng ngày.
- **Stack (chồng):** giúp thấy tổng mỗi ngày và cơ cấu đóng góp, nhưng khó so sánh độ lớn của các mảng **không cùng đường chuẩn**.
- **Fill theo tỷ trọng 100%:** hữu ích khi câu hỏi là **cơ cấu phần trăm**, nhưng làm mất thông tin về tổng giá trị tuyệt đối; cần ghi rõ đây là tỷ trọng, không phải tổng tiền.

Tránh dùng biểu đồ cột có trục y bắt đầu từ một giá trị lớn hơn 0 nếu điều đó phóng đại chênh lệch độ cao. Với số tiền có ý nghĩa bằng 0, đường chuẩn 0 thường là lựa chọn dễ hiểu.

## 4. Vẽ chuỗi thời gian với geom_line và geom_point

Để trả lời **“Tỷ lệ chuyển đổi theo kênh thay đổi ra sao qua ba ngày?”**, đường là lựa chọn phù hợp hơn cột nếu muốn nhấn mạnh diễn biến theo thời gian.

~~~r
p_conversion <- ggplot(
  daily_channel,
  aes(
    x = date,
    y = conversion_rate,
    color = channel,
    group = channel
  )
) +
  geom_line(linewidth = 0.9) +
  geom_point(size = 2.7) +
  scale_x_date(date_breaks = "1 day", date_labels = "%d/%m") +
  scale_y_continuous(
    labels = scales::label_percent(
      accuracy = 0.1,
      decimal.mark = ","
    )
  ) +
  labs(
    title = "Tỷ lệ đơn trên phiên theo ngày",
    subtitle = "Tính bằng tổng đơn / tổng phiên của từng ngày × kênh",
    x = "Ngày",
    y = "Tỷ lệ chuyển đổi",
    color = "Kênh",
    caption = "Đơn vị quan sát của tỷ lệ: phiên đủ điều kiện"
  ) +
  theme_minimal(base_size = 12)

print(p_conversion)
~~~

**geom_line()** nối các điểm theo trật tự của trục x; **geom_point()** giúp người xem nhận ra đúng **ba ngày quan sát**. **group = channel** quy định các điểm của web được nối với web và app với app. Vì **color = channel** cũng phân nhóm, ggplot2 thường có thể suy ra group, nhưng khai báo **group** giúp biểu đạt rõ mục đích và tránh lỗi khi biểu đồ phức tạp hơn.

Tại ngày 03/11, app có tỷ lệ **39/260 = 15%**, web có **20/220 ≈ 9,09%**. Điều này **mô tả** sự khác biệt trong dữ liệu mẫu; chưa chứng minh app **gây ra** chuyển đổi tốt hơn vì cơ cấu khách, nguồn lưu lượng, điều kiện mua và các yếu tố khác có thể khác nhau.

### 4.1. Vì sao không nên nối các nhóm sai?

Nếu bỏ ánh xạ nhóm trong một biểu đồ mà ggplot2 không thể xác định nhóm đúng, đường có thể nối các điểm từ kênh **web sang app** theo ngày, tạo ra chuỗi không tồn tại. Đặc biệt khi trục x là factor và mỗi ngày có nhiều giá trị, cần chỉ rõ **group = channel** khi muốn mỗi kênh là một đường.

Tương tự, một đường đi qua ba ngày **không phải đường dự báo**. Không thêm geom_smooth rồi diễn giải độ dốc là xu hướng bền vững khi chỉ có ba ngày và chưa xem biến động mùa vụ hoặc sai số đo lường.

### 4.2. Trục thời gian phải đúng kiểu và đúng múi giờ

Trong ví dụ, date là **Date** đã chuẩn hóa theo ngày nghiệp vụ. Với dữ liệu sự kiện thô có timestamp UTC, trước khi tính doanh thu/ngày hoặc chuyển đổi/ngày, phải đổi sang **múi giờ báo cáo** rồi mới cắt ngày. Việc đổi trục từ Date sang chuỗi theo thứ tự chữ cái có thể làm đảo ngày hoặc làm khoảng cách thời gian trông bằng nhau dù thực tế không đều.

**Đồ thị không sửa được định nghĩa thời gian:** dữ liệu chỉ theo ngày đặt đơn sẽ khác dữ liệu theo ngày thanh toán; nhà phân tích phải công bố rõ.

## 5. Aesthetic mapping trong aes() khác với setting ngoài aes()

Đây là kiến thức căn bản của grammar of graphics nhưng cũng là nguồn gây lỗi phổ biến.

### 5.1. Mapping: một thuộc tính của hình được điều khiển bởi biến dữ liệu

~~~r
ggplot(
  daily_channel,
  aes(x = date, y = revenue_vnd, color = channel)
) +
  geom_line(aes(group = channel), linewidth = 1) +
  geom_point(size = 2.5)
~~~

Vì **color = channel** nằm trong **aes()**, ggplot2 dùng hai màu phân biệt cho hai giá trị của channel và tạo **chú giải (legend)** giải thích màu.

### 5.2. Setting: gán một giá trị cố định cho mọi điểm

~~~r
ggplot(
  daily_channel,
  aes(x = date, y = revenue_vnd, group = channel)
) +
  geom_line(color = "steelblue", linewidth = 1) +
  geom_point(color = "steelblue", size = 2.5)
~~~

Ở đây màu **steelblue** nằm **ngoài aes()** nên mọi đường/điểm cùng màu; không có chú giải hai kênh dựa trên màu. Các đường vẫn tách nhau vì đã khai báo **group = channel**.

Nếu đặt **aes(color = "steelblue")**, ggplot2 hiểu **chuỗi ký tự "steelblue" là một hạng mục dữ liệu** và đưa qua thang màu, có thể sinh ra một chú giải không cần thiết và màu hiển thị không phải màu mong đợi. Cần phân biệt:

- **color = channel bên trong aes():** biến dữ liệu quyết định màu.
- **color = "steelblue" bên ngoài aes():** giá trị cố định.
- **aes(color = "steelblue"):** ánh xạ một **hạng mục hằng** vào thang màu, thường không đúng ý định khi chỉ muốn đổi màu.

### 5.3. color và fill không phải lúc nào cũng thay thế được nhau

- **color** thường điều khiển màu nét của đường, viền điểm và viền hình.
- **fill** điều khiển màu **bên trong** cột, hộp, vùng diện tích hoặc những hình học có phần tô.
- **shape** có thể bổ trợ color để phân biệt nhóm khi in đen trắng hoặc hỗ trợ người khó phân biệt màu.
- **size** có thể biểu diễn quy mô, nhưng cần cân nhắc người xem có hiểu kích thước được dùng theo **diện tích điểm** hay không.
- **alpha** điều khiển độ trong suốt; hữu ích khi điểm bị chồng lắp, nhưng nhiều điểm mờ có thể làm vùng đậm trông giống mật độ cao hơn thực tế.

Không ánh xạ quá nhiều thuộc tính chỉ để làm biểu đồ “đẹp”: mỗi ánh xạ nên có **một mục đích đọc dữ liệu rõ ràng**.

## 6. Faceting: so sánh cùng chỉ số giữa các nhóm

Nếu muốn kiểm tra liệu chênh lệch chuyển đổi giữa web và app có xuất hiện tại cả hai khu vực không, ta có thể vẽ trực tiếp **12 dòng ngày × kênh × vùng** bằng faceting.

~~~r
p_region <- ggplot(
  metrics,
  aes(
    x = date,
    y = conversion_rate,
    color = channel,
    group = channel
  )
) +
  geom_line(linewidth = 0.9) +
  geom_point(size = 2.6) +
  facet_wrap(~ region, nrow = 1) +
  scale_x_date(date_breaks = "1 day", date_labels = "%d/%m") +
  scale_y_continuous(
    labels = scales::label_percent(accuracy = 1)
  ) +
  labs(
    title = "Chuyển đổi theo ngày, kênh và khu vực",
    subtitle = "Một ô cho North, một ô cho South",
    x = "Ngày", y = "Đơn / phiên", color = "Kênh"
  ) +
  theme_minimal()

print(p_region)
~~~

**facet_wrap(~ region)** chia tập dữ liệu thành hai ô, mỗi ô nhận những dòng thuộc một region. Trục y mặc định dùng **cùng thang đo** cho các ô, giúp so sánh trực tiếp độ cao.

Có thể viết **facet_grid(region ~ channel)** nếu muốn bố cục hàng theo vùng và cột theo kênh. Với dữ liệu có nhiều nhóm, faceting quá nhiều ô nhỏ có thể khiến nhãn khó đọc; hãy giới hạn số nhóm và ưu tiên những phân đoạn gắn với câu hỏi kinh doanh.

### 6.1. Cẩn thận với scales = "free_y"

~~~r
# Ví dụ lựa chọn thiết kế (không phải biểu đồ chính):
# p_region + facet_wrap(~ region, scales = "free_y")
~~~

Khi mỗi ô có trục y khác nhau, một biến động nhỏ có thể trông lớn bằng biến động mạnh ở ô khác. **free_y** hữu ích để xem **hình dạng biến động riêng từng nhóm**, nhưng **không thích hợp nếu muốn so sánh độ lớn tuyệt đối bằng vị trí trục y**. Với KPI tỷ lệ chuyển đổi, trục y dùng chung thường dễ so sánh hơn.

### 6.2. Tính tỷ lệ trước khi faceting, không dùng trung bình sai cấp

Nếu mỗi vùng có nhiều bản ghi trong cùng ngày × kênh do thiết bị hoặc chiến dịch, hãy **gộp tử số/mẫu số về đúng ngày × kênh × vùng** trước:

~~~r
region_kpi <- metrics %>%
  group_by(date, channel, region) %>%
  summarise(
    sessions = sum(sessions),
    orders = sum(orders),
    .groups = "drop"
  ) %>%
  mutate(
    conversion_rate = if_else(
      sessions > 0, orders / sessions, NA_real_
    )
  )

stopifnot(nrow(region_kpi) == 12L)
~~~

Trong dữ liệu mẫu vốn đã một dòng cho mỗi nhóm, phép tổng hợp không đổi giá trị. Trên dữ liệu thực, bước này giúp đảm bảo đúng grain trước khi vẽ đường. **Không dùng mean(conversion_rate)** làm tỷ lệ nhóm nếu các hàng ban đầu có số phiên khác nhau, trừ khi bài toán thật sự yêu cầu trung bình **đều trọng số giữa các phân đoạn**.

## 7. Scatter plot: biểu diễn nhiều biến cùng lúc

Biểu đồ điểm hữu ích khi hỏi **“Phân đoạn có nhiều phiên hơn có luôn có tỷ lệ chuyển đổi cao hơn không?”**. Mỗi điểm cần đại diện cho một đơn vị rõ ràng — ở đây là **một ngày × kênh × khu vực**.

~~~r
p_scatter <- ggplot(
  metrics,
  aes(
    x = sessions,
    y = conversion_rate,
    color = channel,
    shape = region,
    size = orders
  )
) +
  geom_point(alpha = 0.85) +
  scale_y_continuous(
    labels = scales::label_percent(accuracy = 1)
  ) +
  labs(
    title = "Quy mô phiên và tỷ lệ chuyển đổi của từng nhóm",
    subtitle = "Mỗi điểm: một ngày × kênh × khu vực",
    x = "Phiên đủ điều kiện",
    y = "Đơn / phiên",
    color = "Kênh",
    shape = "Khu vực",
    size = "Số đơn"
  ) +
  theme_minimal()

print(p_scatter)
~~~

**Giải thích ánh xạ:**

- **x = sessions:** số phiên của nhóm.
- **y = conversion_rate:** tỷ lệ của nhóm.
- **color = channel:** kênh web hay app.
- **shape = region:** ký hiệu khác cho hai vùng, hữu ích ngay cả khi khó phân biệt màu.
- **size = orders:** quy mô số đơn, đã được ghi trong chú giải.

Với **12 nhóm**, biểu đồ này hữu ích cho **khám phá**. Nếu vẽ hàng nghìn nhóm, điểm có thể chồng lên nhau; khi ấy cân nhắc alpha, cỡ điểm nhỏ hơn, chia facet hoặc phương pháp thể hiện mật độ phù hợp. Không tự áp dụng jitter cho dữ liệu liên tục nếu dịch chuyển điểm làm người xem hiểu nhầm giá trị chính xác.

**Không suy ra quan hệ nhân quả** từ các điểm cùng tăng hoặc giảm: sessions và conversion_rate vốn có quan hệ toán học qua mẫu số, trong khi channel, region và cơ cấu khách cũng thay đổi.

## 8. Thang đo, nhãn, tọa độ và cách làm biểu đồ dễ đọc

### 8.1. Ghi rõ đơn vị tiền và phần trăm

Từ dữ liệu nguồn, revenue_vnd có đơn vị VND. Đổi nhãn thành **triệu VND** giúp trục không quá dài, nhưng người xem phải biết đây là **đổi cách hiển thị**, không phải đổi công thức tính. Với tỷ lệ:

~~~r
# Hai ví dụ tham số hữu ích cho scale_y_continuous:
money_labels <- scales::label_number(
  scale = 1e-6,
  accuracy = 0.1,
  suffix = " triệu VND",
  decimal.mark = ","
)

percent_labels <- scales::label_percent(
  accuracy = 0.1,
  decimal.mark = ","
)
~~~

Ví dụ **0,15** sẽ được hiển thị thành **15,0%** khi dùng nhãn phần trăm. **Đừng nhân dữ liệu conversion_rate với 100 rồi lại dùng label_percent()**; nếu làm vậy, giá trị 15 sẽ bị hiển thị thành 1.500%.

### 8.2. coord_cartesian và giới hạn thang đo

Đôi khi cần phóng vào phần biến động giữa **8% và 16%** của biểu đồ đường:

~~~r
# Zoom vào khoảng đọc; dữ liệu đầu vào vẫn được giữ.
p_zoom <- p_conversion +
  coord_cartesian(ylim = c(0.08, 0.16))
print(p_zoom)
~~~

**coord_cartesian()** thay đổi **vùng hiển thị** của tọa độ mà không loại bỏ dữ liệu khỏi các phép thống kê trước đó. Ngược lại, đặt **limits** trực tiếp trong scale_y_continuous có thể khiến những điểm ngoài giới hạn bị chuyển thành thiếu hoặc bị loại trước khi một lớp thống kê được tính.

Tuy nhiên, cách phóng trục 8–16% làm các thay đổi nhỏ **trông mạnh hơn** so với trục 0–100%. Chỉ dùng khi cần xem chi tiết, ghi rõ khoảng trục và tránh đặt hình zoom cạnh các nhóm có trục khác mà không giải thích.

Với biểu đồ cột, trục y bắt đầu từ **0** thường cần thiết để độ cao cột phản ánh tỷ lệ chiều dài trung thực. Với biểu đồ đường, một vùng zoom có thể phù hợp hơn nếu người đọc biết rõ mức giới hạn.

### 8.3. Chú giải và màu có ý nghĩa

Giữ **một màu ổn định cho cùng một kênh** xuyên suốt các biểu đồ. Tránh đổi màu app từ hình này sang hình khác chỉ vì mặc định palette thay đổi theo tập nhóm.

~~~r
p_consistent <- p_conversion +
  scale_color_manual(
    values = c(web = "#1B9E77", app = "#D95F02"),
    labels = c(web = "Website", app = "Ứng dụng")
  ) +
  theme(
    legend.position = "bottom",
    panel.grid.minor = element_blank()
  )

print(p_consistent)
~~~

Với biểu đồ cột dùng **fill**, dùng **scale_fill_manual()** thay vì scale_color_manual(). Không chỉ dùng màu để truyền thông tin quan trọng; biểu đồ có thể bổ trợ bằng **shape**, nhãn trực tiếp hoặc facet để dễ đọc khi in đơn sắc.

### 8.4. Thêm nhãn dữ liệu có chọn lọc

Khi chỉ có sáu cột ngày × kênh, có thể thêm nhãn doanh thu:

~~~r
ggplot(
  daily_channel,
  aes(x = date_label, y = revenue_vnd, fill = channel)
) +
  geom_col(
    position = position_dodge(width = 0.75),
    width = 0.65
  ) +
  geom_text(
    aes(label = sprintf("%.2f", revenue_vnd / 1e6)),
    position = position_dodge(width = 0.75),
    vjust = -0.35,
    size = 3
  ) +
  scale_y_continuous(
    labels = scales::label_number(
      scale = 1e-6, suffix = " triệu VND"
    ),
    expand = expansion(mult = c(0, 0.15))
  ) +
  labs(
    title = "Giá trị đơn theo ngày và kênh",
    subtitle = "Nhãn trên cột: triệu VND",
    x = "Ngày", y = "Giá trị đơn", fill = "Kênh"
  ) +
  theme_minimal()
~~~

**geom_text()** ở đây nhận cùng dữ liệu và ánh xạ fill từ ggplot; vị trí Dodge phải phù hợp với cột. Nhãn chỉ nên thêm khi còn đủ không gian; với nhiều chục cột, quá nhiều chữ sẽ làm hình khó đọc hơn là bổ sung thông tin.

### 8.5. Chọn tiêu đề giải thích kết luận nào?

Một tiêu đề hữu ích nêu **chỉ số**, **đơn vị**, **kỳ** và đôi khi **phân khúc**. Ví dụ:

- Tốt: **“Tỷ lệ đơn trên phiên theo ngày và kênh, 01–03/11/2026”**.
- Thiếu: **“Hiệu quả”** vì không rõ hiệu quả được tính bằng gì.
- Dễ gây suy luận quá mức: **“App làm tăng chuyển đổi”** khi chỉ có số liệu quan sát, chưa có nghiên cứu nhân quả.

Chú thích nên giải thích **phạm vi**, **định nghĩa sự kiện**, **trạng thái nguồn**, **đơn vị** hoặc **giới hạn cửa sổ dữ liệu** khi chúng ảnh hưởng trực tiếp tới cách hiểu hình.

## 9. Các biểu đồ thống kê khác trong grammar of graphics

Các ví dụ trên dùng dữ liệu đã gộp. Với **dữ liệu giao dịch ở grain một đơn hàng**, có thể phân tích **phân bố giá trị đơn**. Đây là **tình huống minh họa riêng**, không cộng các số liệu vào bộ 12 dòng ở mục 2.

### 9.1. Histogram và stat_bin

~~~r
order_values <- tibble::tibble(
  amount_vnd = c(
    80000, 90000, 110000, 120000, 130000,
    130000, 140000, 150000, 180000, 200000,
    220000, 260000, 310000, 400000
  )
)

ggplot(order_values, aes(x = amount_vnd)) +
  geom_histogram(
    binwidth = 50000,
    boundary = 0,
    fill = "steelblue",
    color = "white"
  ) +
  scale_x_continuous(
    labels = scales::label_number(
      scale = 1e3, suffix = " nghìn VND"
    )
  ) +
  labs(
    title = "Phân bố giá trị đơn trong bộ minh họa riêng",
    x = "Giá trị một đơn",
    y = "Số đơn"
  ) +
  theme_minimal()
~~~

**geom_histogram()** dùng phép thống kê chia dữ liệu thành các khoảng (*bins*) rồi đếm số dòng trong mỗi khoảng. **binwidth = 50.000 VND** quyết định độ rộng mỗi khoảng. Đổi binwidth có thể làm hình dạng phân bố trông khác; cần công bố lựa chọn khi so sánh nhiều nhóm.

Không đưa **bảng doanh thu đã gộp theo ngày × kênh** vào histogram rồi gọi trục y là “số đơn”; mỗi dòng của bảng đó là **một nhóm**, không phải một đơn hàng. Grain của dữ liệu cần khớp với nhãn biểu đồ.

### 9.2. Boxplot, jitter và overplotting

Nếu có giá trị **mỗi đơn** theo kênh, **geom_boxplot()** giúp tóm tắt trung vị, tứ phân vị và các điểm có thể nằm xa phần lớn dữ liệu; **geom_jitter()** giúp nhìn điểm riêng khi số quan sát vừa phải.

~~~r
# Thêm kênh minh họa riêng, không dùng dữ liệu nhóm của mục 2.
order_example <- tibble::tibble(
  channel = rep(c("web", "app"), each = 7),
  amount_vnd = c(
    80000, 90000, 110000, 120000, 130000, 150000, 180000,
    100000, 120000, 140000, 180000, 200000, 260000, 400000
  )
)

ggplot(
  order_example,
  aes(x = channel, y = amount_vnd, fill = channel)
) +
  geom_boxplot(
    width = 0.55,
    outlier.shape = NA,
    alpha = 0.35
  ) +
  geom_jitter(
    width = 0.08,
    height = 0,
    alpha = 0.7,
    size = 1.8
  ) +
  scale_y_continuous(
    labels = scales::label_number(
      scale = 1e3, suffix = " nghìn VND"
    )
  ) +
  labs(
    title = "Giá trị từng đơn theo kênh (mẫu độc lập)",
    x = "Kênh", y = "Giá trị đơn"
  ) +
  guides(fill = "none") +
  theme_minimal()
~~~

**geom_jitter()** dịch nhẹ vị trí ngang để tránh điểm chồng lấp; **height = 0** giữ giá trị tiền trên trục y không bị thay đổi. Đối với dữ liệu đo lường chính xác theo thời gian, không nên jitter trục thời gian hoặc tiền một cách gây hiểu nhầm.

**Boxplot không trực tiếp biểu diễn tổng doanh thu**; nó mô tả phân bố **giá trị của từng đơn**. Không dùng nó thay biểu đồ tổng tiền nếu câu hỏi là tổng doanh thu theo nhóm.

### 9.3. Lớp thống kê và độ bất định

Các lớp như **stat_summary()**, **geom_smooth()** và **geom_errorbar()** cần hiểu dữ liệu đầu vào:

- **stat_summary()** có thể tính trung bình, trung vị hoặc một phép tổng hợp từ các quan sát; dùng sai grain có thể biến trung bình ô thành trung bình của các nhóm.
- **geom_smooth()** ước lượng xu hướng từ dữ liệu, nhưng đường trơn trên chỉ ba ngày có thể khiến người xem nghĩ đã có bằng chứng ổn định.
- **geom_errorbar()** chỉ vẽ khoảng đã cung cấp; để hiển thị **khoảng tin cậy**, phải tính khoảng theo mô hình, đơn vị mẫu và giả định phù hợp. Không tự lấy doanh thu ±10% rồi gọi là khoảng tin cậy thống kê.

Nếu thí nghiệm A/B ngẫu nhiên hóa theo người dùng nhưng bảng đầu vào có nhiều phiên trên một người, cần suy luận theo **đơn vị ngẫu nhiên hóa** hoặc phương pháp cụm thích hợp. Đồ thị nhiều điểm không biến các phiên có cùng người thành những quan sát độc lập.

## 10. Tránh các biểu đồ dẫn đến quyết định sai

### 10.1. Cộng nhầm tỷ lệ của các nhóm

Ví dụ tổng chuyển đổi theo kênh:

~~~r
channel_totals <- metrics %>%
  group_by(channel) %>%
  summarise(
    sessions = sum(sessions),
    orders = sum(orders),
    revenue_vnd = sum(revenue_vnd),
    .groups = "drop"
  ) %>%
  mutate(conversion_rate = orders / sessions)

print(channel_totals)

stopifnot(
  channel_totals$orders[
    channel_totals$channel == "web"
  ] == 56L
)
stopifnot(
  channel_totals$orders[
    channel_totals$channel == "app"
  ] == 104L
)
~~~

Kết quả **web: 56/600 ≈ 9,33%**, **app: 104/720 ≈ 14,44%**.

Truy vấn sai về mặt chỉ số là lấy **mean(conversion_rate)** của các nhóm ngày × vùng rồi gọi đó là tỷ lệ của cả kênh. Tỷ lệ đúng cho kênh là tổng đơn chia tổng phiên; chỉ khi bài toán hỏi **trung bình tỷ lệ của từng nhóm có trọng số bằng nhau** thì mới dùng mean theo nhóm.

Tương tự, không thể cộng tỷ lệ chuyển đổi app và web rồi gọi là tỷ lệ chung. Tỷ lệ chung của toàn bộ tập là **160/1320 ≈ 12,12%**.

### 10.2. Tự động điền 0 cho dữ liệu còn thiếu

Nếu kênh app ngày 03 chưa được nạp hoàn tất, một điểm 0 trên đường tỷ lệ sẽ tạo **giảm sốc giả**. Hãy phân biệt:

- **0 có thật:** nguồn đầy đủ và thật sự không có đơn trong số phiên đã quan sát.
- **NA/chưa biết:** chưa nhận được dữ liệu, mẫu số hoặc tử số chưa xác thực.
- **Không có nhóm:** không phát sinh nhóm trong phạm vi kỳ báo cáo.

Trước khi vẽ, báo cáo cần biết **last_updated_at, mức phủ nguồn, cửa sổ sự kiện đã hoàn tất hay chưa**. ggplot2 có thể bỏ dòng có giá trị thiếu và đưa cảnh báo; không nên dùng việc cảnh báo biến mất làm bằng chứng nguồn đã tốt.

### 10.3. Các nhóm chồng lắp và phép JOIN

Nếu một đơn được gán vào hai kênh marketing mà chưa có quy tắc phân bổ, cộng doanh thu hai kênh có thể **gấp đôi cùng một đơn**. Một biểu đồ cột hấp dẫn không giúp sửa lỗi đó.

Kiểm tra **grain và khóa** trước khi group_by; nếu cùng order_id đã bị nhân sau JOIN, hãy tổng hợp về **một dòng trên mỗi đơn** hoặc phân bổ theo trọng số nghiệp vụ trước khi vẽ. Số khách duy nhất theo vùng/kênh cũng **không nhất thiết cộng được** khi một khách có mặt ở nhiều nhóm.

### 10.4. Tương quan không phải nhân quả

Từ số liệu mô tả, app có tỷ lệ đơn/phiên cao hơn web trong ba ngày. Nhưng có thể app tập trung khách quay lại, còn web có nhiều khách mới; một thay đổi bên ngoài hoặc tracking không nhất quán cũng có thể gây chênh lệch.

**Cách diễn giải phù hợp:** “Trong bộ mẫu giả định, tỷ lệ app cao hơn web theo chỉ số đã định.” Không diễn giải thành “dùng app làm khách chuyển đổi cao hơn” khi chưa có thiết kế nghiên cứu loại trừ các yếu tố gây nhiễu.

## 11. Quy trình tạo biểu đồ ggplot2 có thể tái sử dụng

Một quy trình từ câu hỏi kinh doanh đến biểu đồ đáng tin:

1. **Định nghĩa câu hỏi:** cần so sánh **quy mô**, **xu hướng**, **phân bố**, **mối liên hệ** hay **cơ cấu**?
2. **Xác định grain và KPI:** một dòng là gì, doanh thu/số phiên/số đơn được ghi nhận thế nào, có trùng khóa hay không?
3. **Chọn dữ liệu để vẽ:** bảng gốc hay bảng đã group_by? Cần tử số và mẫu số trước khi tính tỷ lệ không?
4. **Chọn geom:** cột cho tổng, đường cho chuỗi thời gian, điểm cho mối liên hệ, histogram/boxplot cho phân bố dữ liệu ở đúng grain.
5. **Ánh xạ trong aes():** biến nào ở x/y, biến nào làm color, fill, shape, group? Tránh ánh xạ quá nhiều lớp không cần thiết.
6. **Quy định thang đo và đơn vị:** VND, triệu VND, %, ngày địa phương; có cần giữ trục chung giữa các facet không?
7. **Đặt nhãn và trình bày:** tiêu đề, phụ đề, chú giải, màu nhất quán, nguồn và giới hạn của dữ liệu.
8. **Đối soát số liệu:** tổng tiền/số đơn trên hình có khớp bảng nền không? Nhóm nào bị thiếu hoặc chồng lắp?
9. **Giới hạn suy luận:** dữ liệu mô tả hay có cơ sở kiểm định/nhân quả? Có kỳ chưa chốt hoặc sai lệch đo lường không?

### 11.1. Mẫu hàm R cho nhiều chỉ số

Có thể tạo hàm dựng **biểu đồ cột** khi đã có **bảng tổng hợp đúng grain**. Hàm minh họa sau nhận tên cột y dưới dạng chuỗi và dùng cú pháp **.data[[...]]** trong aes:

~~~r
plot_grouped_bars <- function(data, y_col, y_label) {
  ggplot(
    data,
    aes(
      x = date_label,
      y = .data[[y_col]],
      fill = channel
    )
  ) +
    geom_col(
      position = position_dodge(width = 0.75),
      width = 0.65
    ) +
    labs(
      x = "Ngày",
      y = y_label,
      fill = "Kênh",
      title = paste("So sánh", y_label, "theo ngày và kênh")
    ) +
    theme_minimal(base_size = 12)
}

print(plot_grouped_bars(
  daily_channel,
  y_col = "orders",
  y_label = "Số đơn"
))
~~~

Hàm làm cho **phần trình bày nhất quán**, nhưng không kiểm tra tự động rằng cột y cộng được hoặc rằng date_label × channel duy nhất. Hãy kiểm tra đầu vào trước khi gọi; nếu có nhiều dòng cùng ngày × kênh, geom_col có thể cộng/chồng nhiều cột theo cách không mong muốn.

### 11.2. Kiểm tra bất biến của tập số liệu trước khi dùng biểu đồ

~~~r
daily_all <- metrics %>%
  group_by(date) %>%
  summarise(
    sessions = sum(sessions),
    orders = sum(orders),
    revenue_vnd = sum(revenue_vnd),
    .groups = "drop"
  ) %>%
  arrange(date)

stopifnot(
  identical(daily_all$sessions, c(400L, 440L, 480L))
)
stopifnot(
  identical(daily_all$orders, c(46L, 55L, 59L))
)
stopifnot(
  all(daily_all$revenue_vnd == c(5850000, 6950000, 7510000))
)
stopifnot(
  sum(daily_channel$sessions) == sum(metrics$sessions)
)
stopifnot(
  sum(daily_channel$orders) == sum(metrics$orders)
)
stopifnot(
  sum(daily_channel$revenue_vnd) == sum(metrics$revenue_vnd)
)

message("Các tổng ngày và tổng kênh đã đối soát.")
~~~

Đây là phép kiểm tra **tính nhất quán giữa các bước tính**, không chứng minh nguồn thực tế đã hoàn toàn đầy đủ hoặc không sai. Nếu mọi bảng đều bắt đầu từ một nguồn đã có lỗi, các phép đối soát nội bộ có thể cùng cho ra kết quả sai. Với dữ liệu thật còn cần kiểm tra khóa nguồn, độ trễ, trạng thái đơn, phạm vi nhóm và đối chiếu với hệ thống nghiệp vụ.

## 12. Bài tập thực hành

Sử dụng đúng **12 dòng tổng hợp giả định** ở mục 2. Các bài tập này cùng dùng một bộ dữ liệu, không cộng thêm tình huống histogram và boxplot độc lập ở mục 9.

### Bài A — Giải thích grammar of graphics

1. Trong biểu đồ đường chuyển đổi, hãy chỉ ra **data**, ánh xạ **x, y, color, group**, **geom**, **scale**, **labels** và **theme**.
2. Nếu chuyển **color = channel** từ trong aes() ra ngoài với một màu hằng, chú giải và đường sẽ thay đổi ra sao?
3. Khi muốn giữ một màu cố định cho toàn bộ điểm, vì sao **geom_point(color = "steelblue")** khác **geom_point(aes(color = "steelblue"))**?

### Bài B — Chọn biểu đồ và kiểm tra chỉ số

1. Dựng biểu đồ cột doanh thu theo **ngày × kênh** bằng geom_col, trục y nhãn **triệu VND**.
2. Dựng biểu đồ đường tỷ lệ **orders/sessions** theo ngày × kênh, nêu mẫu số của mỗi điểm.
3. Cho biết tổng doanh thu ba ngày, tổng web và tổng app. Nếu dùng geom_bar trên bảng metrics với x = channel, chiều cao cột nói lên điều gì?
4. Tại sao không nên lấy mean của các tỷ lệ theo vùng để thay cho tỷ lệ chuyển đổi của toàn kênh?

### Bài C — Facet và diễn giải

1. Dùng dữ liệu metrics vẽ tỷ lệ chuyển đổi theo ngày, tách hai ô North/South và giữ hai đường web/app trong mỗi ô.
2. Giải thích vì sao trục y **chung** hỗ trợ so sánh độ lớn giữa vùng.
3. Khi nào scales = "free_y" có thể hữu ích, và rủi ro diễn giải là gì?
4. Có được kết luận app **gây ra** chuyển đổi cao hơn web từ hình này không? Vì sao?

### Bài D — Phát hiện sai trong biểu đồ

Một đồng nghiệp dựng dashboard từ bảng metrics như sau:

~~~r
wrong_daily <- metrics %>%
  group_by(date, channel) %>%
  summarise(
    conversion_rate = mean(conversion_rate),
    .groups = "drop"
  )

ggplot(wrong_daily, aes(date, conversion_rate, color = channel)) +
  geom_line()
~~~

1. Mã này có chạy được không, và tại sao kết quả có thể không phải tỷ lệ **đơn/phiên** của ngày × kênh?
2. Viết cách tính đúng bằng cách cộng orders và sessions trước, sau đó chia.
3. Sửa biểu đồ bằng cách ghi rõ group = channel, đơn vị y và nhãn cho người đọc.
4. Nếu ngày 03 thiếu một vùng vì dữ liệu đến muộn, cần cảnh báo điều gì trước khi báo xu hướng?

### Bài E — Đọc kết quả và đặt câu hỏi tiếp theo

1. Theo bảng ngày × kênh, app có bao nhiêu phiên và bao nhiêu đơn trong cả ba ngày? Tỷ lệ chung là bao nhiêu?
2. Web có bao nhiêu phiên, đơn và giá trị đơn?
3. Ngày nào có tổng giá trị đơn cao nhất? Ngày có tổng doanh thu cao nhất có phải luôn có tỷ lệ chuyển đổi cao nhất không?
4. Nêu hai giả thuyết kinh doanh **có thể kiểm tra tiếp** và một dữ liệu bổ sung cần thu thập để kiểm định từng giả thuyết.

### Tự đối chiếu

<details>
<summary>Đáp án và hướng dẫn</summary>

**Bài A:** data là daily_channel; x = date, y = conversion_rate, color và group theo channel; geom_line và geom_point biểu diễn chuỗi; scale_x_date và scale_y_continuous định dạng ngày/phần trăm; labs đặt nhãn; theme_minimal tạo giao diện. Đưa color ra ngoài aes gán **một màu cố định**, không còn chú giải biến channel theo màu. Một chuỗi ký tự nằm **trong aes** bị hiểu là **hạng mục ánh xạ**, không phải lệnh đặt giá trị màu trực tiếp.

**Bài B:** Dùng daily_channel đã có **một dòng/ngày × kênh**, geom_col và scale_y_continuous nhãn triệu VND. Đường chuyển đổi dùng orders/sessions của từng hàng daily_channel. Tổng là **20.310.000 VND**, web **6.790.000 VND**, app **13.520.000 VND**. geom_bar với x = channel trên metrics chỉ **đếm sáu dòng mỗi kênh**, không đếm phiên hay doanh thu. Tỷ lệ chung phải tính **tổng đơn/tổng phiên**, không mean không trọng số của các nhóm có số phiên khác nhau.

**Bài C:** Dùng geom_line, geom_point, facet_wrap(~ region) và một thang y phần trăm chung. Trục y chung giúp khoảng cách trực quan tương ứng cùng độ lớn. free_y có thể giúp xem biến động rất nhỏ riêng từng vùng nhưng dễ khiến người đọc đánh đồng các độ lệch khác quy mô. Không thể suy ra quan hệ nhân quả từ khác biệt quan sát: cơ cấu khách, nguồn lưu lượng, thiết bị và tracking có thể khác nhau.

**Bài D:** Truy vấn có thể chạy nhưng đang lấy **trung bình đơn giản tỷ lệ của North và South**, trong khi hai vùng có số phiên khác nhau. Cách đúng:

~~~r
correct_daily <- metrics %>%
  group_by(date, channel) %>%
  summarise(
    sessions = sum(sessions),
    orders = sum(orders),
    .groups = "drop"
  ) %>%
  mutate(conversion_rate = orders / sessions)

ggplot(
  correct_daily,
  aes(date, conversion_rate, color = channel, group = channel)
) +
  geom_line() +
  geom_point() +
  scale_y_continuous(
    labels = scales::label_percent(accuracy = 0.1)
  ) +
  labs(
    x = "Ngày", y = "Đơn / phiên", color = "Kênh",
    title = "Tỷ lệ chuyển đổi theo ngày và kênh"
  ) +
  theme_minimal()
~~~

Nếu một vùng chưa nạp dữ liệu, tỷ lệ của ngày/kênh sẽ dựa trên **mẫu số thiếu**, nên phải công bố tình trạng **chưa hoàn tất nguồn** hoặc trì hoãn chốt kỳ. Không mặc định vẽ tỷ lệ từ dữ liệu một vùng còn lại rồi diễn giải như đại diện toàn kênh.

**Bài E:** App có **720 phiên, 104 đơn**, tỷ lệ **104/720 ≈ 14,44%**, giá trị đơn **13.520.000 VND**. Web có **600 phiên, 56 đơn**, tỷ lệ **56/600 ≈ 9,33%**, giá trị đơn **6.790.000 VND**. Ngày 03 có giá trị đơn lớn nhất **7.510.000 VND**, nhưng tỷ lệ đơn/phiên ngày 03 là **59/480 ≈ 12,29%**, thấp hơn ngày 02 **55/440 = 12,50%**. Hai giả thuyết có thể kiểm tra: app có nhiều khách quay lại hơn nên chuyển đổi cao; cần phân đoạn khách mới/quay lại. Hoặc trang thanh toán web có nhiều lỗi hơn; cần tỷ lệ lỗi từng bước và dữ liệu thiết bị/phiên bản, tốt hơn nữa là một thiết kế thử nghiệm khi muốn xác định tác động của thay đổi sản phẩm.

</details>

## Ghi nhớ

- **Grammar of graphics** giúp xây dựng biểu đồ bằng các lớp: data + aes + geom + stat + scale + coord + facet + theme.
- **Mapping trong aes()** nối biến dữ liệu với màu/vị trí/kích thước; **setting ngoài aes()** đặt một thuộc tính cố định.
- **geom_col** phù hợp với tổng đã có; **geom_bar** mặc định đếm dòng; **geom_line** thể hiện diễn biến theo trục thời gian; **facet** giúp so sánh phân đoạn.
- **Biểu đồ đúng hình thức vẫn có thể sai KPI.** Trước khi vẽ phải xác nhận grain, tổng tiền, tử số/mẫu số của tỷ lệ, mức độ đầy đủ và tình trạng đến muộn.
- Ghi rõ **đơn vị, kỳ, phạm vi và giới hạn suy luận**; chỉ số mô tả không tự chứng minh nguyên nhân.

Trước khi công bố biểu đồ ggplot2, hãy hỏi: **“Mỗi điểm hoặc cột đại diện cho đối tượng nào, chỉ số đã được tính đúng cấp chưa, và cách hiển thị có giúp người xem hiểu đúng dữ liệu không?”**
