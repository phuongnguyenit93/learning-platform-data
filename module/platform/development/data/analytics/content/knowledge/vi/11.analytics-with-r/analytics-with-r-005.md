# Chuẩn hóa hình dạng dữ liệu bằng tidyr

Trong **Data Analytics**, một bảng dữ liệu có thể chứa đúng số liệu nhưng vẫn **khó phân tích hoặc rất dễ tính sai** vì cách bố trí hàng và cột. Ví dụ, báo cáo xuất từ Excel đặt mỗi tháng thành hai cột `orders_2026_09`, `revenue_kvnd_2026_09`; trong khi mô hình phân tích bằng R cần **một dòng cho mỗi chi nhánh trong mỗi tháng** để nhóm, so sánh và vẽ biểu đồ. Nếu biến đổi hình dạng thiếu kiểm soát, số dòng có thể bị nhân lên, khóa bị mất hoặc dữ liệu chưa đồng bộ bị biến nhầm thành số 0.

Gói **tidyr** trong hệ sinh thái tidyverse cung cấp các thao tác như `pivot_longer()`, `pivot_wider()`, `separate_wider_delim()`, `unite()` và `complete()` để chuẩn hóa cách tổ chức dữ liệu. Mục tiêu của bài học không phải chỉ “làm bảng gọn” mà là **giữ nguyên ý nghĩa nghiệp vụ khi thay đổi hình dạng bảng**, tạo đầu vào đáng tin cho khám phá dữ liệu, kiểm định giả thuyết, phân khúc, dự báo và khuyến nghị kinh doanh.

> **Dữ liệu và phạm vi:** các chi nhánh, tháng, số đơn và doanh thu trong bài đều là **giả định học tập**. Trường `revenue_kvnd` có đơn vị **nghìn VND**. Những số liệu này không phải doanh thu được kế toán xác nhận. Mã R sử dụng `tidyr`, `dplyr`, `tibble` từ tidyverse và không cần truy cập dữ liệu bên ngoài.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Nhận diện **dữ liệu dạng rộng (wide)** và **dữ liệu dạng dài (long)**, xác định hạt dữ liệu (*grain*) phù hợp với câu hỏi kinh doanh.
2. Dùng `pivot_longer()` và `.value` để tách thông tin **chỉ số × thời gian** từ tên cột mà không trộn những đại lượng khác đơn vị.
3. Dùng `pivot_wider()` tạo báo cáo dạng rộng và nhận biết khi **khóa không duy nhất** làm phát sinh list-column hoặc kết quả tổng hợp không mong muốn.
4. Tách và ghép khóa có cấu trúc bằng `separate_wider_delim()` và `unite()` khi hợp đồng dữ liệu cho phép.
5. Dùng `complete()` để nhận diện tổ hợp thiếu mà **không tự động coi thiếu dữ liệu là 0**.
6. Kiểm tra số dòng, khóa, kiểu dữ liệu, tổng đối chứng và độ bao phủ trước–sau biến đổi.

## 2. “Dữ liệu gọn” là một hợp đồng về ý nghĩa

Nguyên tắc thường dùng trong tổ chức dữ liệu theo tư duy **tidy data**:

- **Mỗi biến là một cột:** chẳng hạn `branch_id`, `month`, `orders`, `revenue_kvnd`.
- **Mỗi quan sát là một dòng:** chẳng hạn một **chi nhánh trong một tháng**.
- **Mỗi giá trị nằm ở một ô:** ví dụ số đơn của chi nhánh N01 trong tháng 09/2026.

Điều quan trọng nhất là xác định **đơn vị quan sát**. Một dòng có thể là **một sự kiện**, **một đơn hàng**, **một chi nhánh–tháng** hoặc **một khách–ngày**. Tidy không có nghĩa phải ép mọi bảng về cùng một độ dài; **hình dạng đúng là hình dạng phục vụ phép đo với khóa và hạt đã được định nghĩa**.

| Bố trí | Ví dụ | Khi hữu ích | Rủi ro |
| --- | --- | --- | --- |
| **Wide** — chỉ số/tháng thành nhiều cột | `orders_2026_09`, `orders_2026_10` | Biểu mẫu nhập liệu, xuất Excel, đối chiếu hai kỳ cạnh nhau | Mỗi tháng thêm cột; khó nhóm và tính chuỗi thời gian nhất quán |
| **Long** — thời gian là giá trị trong một cột | `branch_id`, `month`, `orders` | Tổng hợp, lọc kỳ, biểu đồ, phân tích xu hướng và mô hình hóa | Phải kiểm soát khóa `(branch_id, month)` |
| **Long theo cả tên chỉ số** | `branch_id`, `month`, `metric`, `value` | Một pipeline chung cho nhiều KPI cùng đơn vị hoặc cùng logic | Trộn số đơn với tiền nếu không mang theo tên/đơn vị chỉ số |
| **Wide theo một biến phân loại** | Một cột cho mỗi kênh, nhánh hoặc trạng thái | Ma trận, bảng đối chiếu và một số thuật toán | Trùng khóa có thể tạo list-column; số 0 điền vào chỗ trống có thể sai nghĩa |

Ví dụ, `orders` và `revenue_kvnd` tuy cùng có thể biểu diễn bằng số nhưng mang **đơn vị khác nhau**. Không được cộng hoặc lấy trung bình một cột `value` chứa lẫn hai loại nếu chưa lọc theo `metric` hoặc chuẩn hóa đơn vị một cách có chủ đích.

## 3. Tình huống xuyên suốt: báo cáo chi nhánh theo hai tháng

Giả sử một nhóm kinh doanh nhận bảng rộng theo bốn chi nhánh trong hai tháng 09 và 10/2026:

| branch_id | region | orders_2026_09 | revenue_kvnd_2026_09 | orders_2026_10 | revenue_kvnd_2026_10 |
| --- | --- | ---: | ---: | ---: | ---: |
| N01 | Bắc | 40 | 80.000 | 50 | 110.000 |
| S01 | Nam | 60 | 138.000 | 55 | 121.000 |
| C01 | Trung | 10 | 20.000 | **NA** | **NA** |
| D01 | Tây | **0** | **0** | **0** | **0** |

**Các giả định nghiệp vụ phải giữ trong mọi bước biến đổi:**

1. **N01/S01/C01/D01** là bốn chi nhánh duy nhất trong phạm vi ví dụ.
2. Mỗi cặp **(branch_id, month)** đại diện cho **một quan sát**, có đúng **một số đơn** và **một tổng tiền** theo đơn vị nghìn VND.
3. **D01 = 0** ở cả hai tháng là số liệu **đã xác nhận**: chi nhánh không phát sinh đơn.
4. **C01 trong 10/2026 = NA** vì dữ liệu của tháng đó **chưa hoàn tất**. Chưa biết số đơn và tiền, không được tự điền 0.
5. Bảng chưa nêu thông tin giao dịch gốc hay chính sách kế toán; các tổng chỉ mô tả **hai cột tổng hợp giả định**, không tự là doanh thu thuần.

Số liệu có thể kiểm tra thủ công:

- **Tháng 09/2026:** số đơn \(40+60+10+0=\mathbf{110}\); tổng tiền \(80.000+138.000+20.000+0=\mathbf{238.000}\) nghìn VND.
- **Tháng 10/2026:** phần **đã biết** có \(50+55+0=\mathbf{105}\) đơn và \(110.000+121.000+0=\mathbf{231.000}\) nghìn VND. Vì **C01 còn thiếu**, **không thể khẳng định đó là tổng đầy đủ của bốn chi nhánh**.
- D01 có số 0 hợp lệ; C01 có NA chưa xác nhận. Hai trạng thái **không thể thay thế cho nhau**.

### 3.1. Tạo dữ liệu mẫu tự chứa trong R

~~~r
library(tibble)
library(dplyr)
library(tidyr)

wide <- tibble(
  branch_id = c("N01", "S01", "C01", "D01"),
  region = c("Bắc", "Nam", "Trung", "Tây"),
  orders_2026_09 = c(40L, 60L, 10L, 0L),
  revenue_kvnd_2026_09 = c(80000, 138000, 20000, 0),
  orders_2026_10 = c(50L, 55L, NA_integer_, 0L),
  revenue_kvnd_2026_10 = c(110000, 121000, NA_real_, 0)
)

stopifnot(
  nrow(wide) == 4L,
  !anyDuplicated(wide$branch_id),
  sum(is.na(wide$orders_2026_10)) == 1L,
  wide$orders_2026_10[wide$branch_id == "D01"] == 0L
)
~~~

Trong thực tế, kiểu dữ liệu nên được kiểm soát ngay khi đọc nguồn: `branch_id` có thể chứa số 0 đầu, nên thường phải giữ dưới dạng **character**, không chuyển sang số. `month` phải có định nghĩa nhất quán, không trộn định dạng `2026_09` với `09/2026` ở những dòng khác.

## 4. `pivot_longer()`: đưa tên tháng ra khỏi tên cột

Nếu chỉ đưa bốn cột đo lường vào một cột `value`, chúng ta sẽ trộn **số đơn** với **nghìn VND**. Trường hợp này phù hợp với cơ chế **`.value` trong `names_to`**: một phần tên cột xác định **tên cột giá trị** cần tạo (`orders` hoặc `revenue_kvnd`), phần còn lại xác định **tháng**.

~~~r
monthly_long <- wide |>
  pivot_longer(
    cols = -c(branch_id, region),
    names_to = c(".value", "month_key"),
    names_pattern = "^(orders|revenue_kvnd)_(\\d{4}_\\d{2})$"
  ) |>
  arrange(branch_id, month_key)

print(monthly_long)
~~~

**Cách đọc cấu hình:**

- `cols = -c(branch_id, region)`: giữ hai cột định danh, chỉ trải các cột số liệu.
- `names_to = c(".value", "month_key")`: đặt nhóm chỉ số vào **tên cột đầu ra**, đặt nhóm thời gian vào `month_key`.
- `names_pattern`: biểu thức chính quy có **hai nhóm bắt**. Nhóm 1 là `orders` hoặc `revenue_kvnd`; nhóm 2 là `YYYY_MM`.
- Dấu `^` và `$` yêu cầu tên cột khớp **toàn bộ** quy tắc, giúp tránh biến đổi nhầm cột ngoài phạm vi.
- `arrange()` chỉ sắp thứ tự để dễ đọc, không làm thay đổi khóa hoặc giá trị.

Lưu ý: trong chuỗi R, biểu thức `\\d` được viết bằng **hai dấu gạch chéo ngược** để regex nhận một `\d`. Một lựa chọn khác là `[0-9]` nếu muốn tránh cách viết escape.

### 4.1. Kết quả mong đợi: tám dòng, hai chỉ số riêng biệt

| branch_id | region | month_key | orders | revenue_kvnd |
| --- | --- | --- | ---: | ---: |
| C01 | Trung | 2026_09 | 10 | 20.000 |
| C01 | Trung | 2026_10 | NA | NA |
| D01 | Tây | 2026_09 | 0 | 0 |
| D01 | Tây | 2026_10 | 0 | 0 |
| N01 | Bắc | 2026_09 | 40 | 80.000 |
| N01 | Bắc | 2026_10 | 50 | 110.000 |
| S01 | Nam | 2026_09 | 60 | 138.000 |
| S01 | Nam | 2026_10 | 55 | 121.000 |

Bảng dài có **8 dòng** = 4 chi nhánh × 2 tháng, với khóa `(branch_id, month_key)`. `orders` và `revenue_kvnd` là **hai biến giá trị khác đơn vị**, không bị trộn.

~~~r
stopifnot(
  nrow(monthly_long) == 8L,
  !anyDuplicated(monthly_long[c("branch_id", "month_key")]),
  sum(is.na(monthly_long$orders)) == 1L,
  sum(is.na(monthly_long$revenue_kvnd)) == 1L
)

known_zero <- monthly_long |>
  filter(branch_id == "D01", month_key == "2026_10")

unknown_month <- monthly_long |>
  filter(branch_id == "C01", month_key == "2026_10")

stopifnot(
  nrow(known_zero) == 1L,
  known_zero$orders == 0L,
  is.na(unknown_month$orders)
)
~~~

**Tác dụng phân tích:** thay vì viết điều kiện riêng cho từng cột tháng, ta có thể `filter(month_key == "2026_09")`, `group_by(month_key)` hoặc nối với một bảng lịch tháng. Việc thêm tháng mới sẽ tạo thêm **dòng**, thay vì buộc sửa cấu trúc toàn bộ mã phân tích.

## 5. Tách tên tháng thành kiểu thời gian thật

`month_key = "2026_09"` là **chuỗi**, chưa phải một ngày. Khi muốn so sánh thời gian, vẽ đồ thị hoặc nối lịch, có thể chuyển thành **ngày đầu tháng**.

~~~r
monthly_dated <- monthly_long |>
  mutate(
    month = as.Date(
      paste0(gsub("_", "-", month_key), "-01"),
      format = "%Y-%m-%d"
    )
  )

stopifnot(
  all(!is.na(monthly_dated$month)),
  identical(
    sort(unique(monthly_dated$month)),
    as.Date(c("2026-09-01", "2026-10-01"))
  )
)
~~~

Trường `month` biểu diễn **ngày đầu tháng**, không ngụ ý số liệu là giao dịch của riêng ngày mùng 1. Nếu nguồn dùng **tháng tài chính, tuần 4–4–5 hoặc kỳ kế toán không theo lịch**, phải dùng bảng lịch nghiệp vụ thay vì tự chuyển `YYYY_MM` thành tháng lịch.

Đầu vào có chuỗi như `2026_13` hoặc `2026_9` cần được **kiểm tra hợp đồng định dạng** trước khi xử lý. Không âm thầm sửa lỗi tên cột mà không lưu dấu vết.

## 6. `pivot_wider()`: chuyển từ long về wide có kiểm soát

Khi cần bảng để so sánh hai tháng cạnh nhau, `pivot_wider()` tạo lại các cột giá trị theo `month_key`.

~~~r
wide_rebuilt <- monthly_long |>
  pivot_wider(
    id_cols = c(branch_id, region),
    names_from = month_key,
    values_from = c(orders, revenue_kvnd),
    names_glue = "{.value}_{month_key}"
  ) |>
  select(all_of(names(wide))) |>
  arrange(branch_id)

wide_expected <- wide |>
  arrange(branch_id)

stopifnot(
  isTRUE(all.equal(wide_rebuilt, wide_expected))
)
~~~

**Ý nghĩa:**

- `id_cols` chọn khóa một dòng ở bảng rộng: **chi nhánh** cùng thuộc tính vùng.
- `names_from` xác định giá trị tháng nào trở thành thành phần tên cột.
- `values_from` chọn cả **orders** và **revenue_kvnd**.
- `names_glue = "{.value}_{month_key}"` tái tạo kiểu tên `orders_2026_09` và `revenue_kvnd_2026_10`.
- `select(all_of(names(wide)))` đặt lại thứ tự cột để phép so sánh với bảng đầu vào rõ ràng.

Đây là một **phép kiểm tra round-trip** hữu ích: **wide → long → wide** rồi đối chiếu. Nó giúp phát hiện mất giá trị, đổi kiểu hoặc sai tên cột. Tuy nhiên, phép round-trip **không tự bảo đảm dữ liệu gốc đúng nghiệp vụ**; nó chỉ kiểm tra biến đổi không làm hỏng những gì đã có.

### 6.1. Nguy hiểm: `pivot_wider()` gặp khóa lặp

Giả sử dữ liệu long bị nạp lại bản ghi N01 của tháng 09:

~~~r
with_duplicate <- bind_rows(
  monthly_long,
  monthly_long |>
    filter(branch_id == "N01", month_key == "2026_09")
)

duplicate_keys <- with_duplicate |>
  count(branch_id, month_key, name = "n") |>
  filter(n > 1)

print(duplicate_keys)
# N01, 2026_09: n = 2
stopifnot(nrow(duplicate_keys) == 1L)
~~~

Khi tổ hợp **(branch_id, month_key)** không xác định **duy nhất một giá trị**, `pivot_wider()` không biết phải lấy dòng nào; nếu không được xử lý rõ, nó có thể tạo **list-column** và cảnh báo. Không nên che tình huống này bằng `values_fn = sum` nếu một trong hai dòng là **bản nạp lặp**: `sum` sẽ **nhân đôi** chỉ số.

Chỉ dùng tổng hợp như `values_fn = sum` hoặc `group_by(...) |> summarise(...)` khi dữ liệu đầu vào thực sự là **nhiều giao dịch hợp lệ cần cộng về một chi nhánh–tháng**, với công thức KPI được xác nhận.

Một bước bảo vệ trước khi pivot:

~~~r
key_check <- monthly_long |>
  count(branch_id, month_key, name = "n") |>
  filter(n != 1L)

stopifnot(
  nrow(key_check) == 0L,
  n_distinct(monthly_long$branch_id) == 4L,
  n_distinct(monthly_long$month_key) == 2L
)
~~~

Nếu có khóa lặp nhưng thuộc các **phiên bản lịch sử** khác nhau, khóa phù hợp có thể phải bổ sung `snapshot_id`, `version` hoặc thời điểm hiệu lực. Không loại trùng bằng `distinct()` một cách mù quáng.

## 7. `complete()`: hiện diện đủ tổ hợp không đồng nghĩa dữ liệu đủ

Trong bảng rộng ban đầu, mỗi chi nhánh có hai cột cho hai tháng, nên sau `pivot_longer()` ta vẫn có **dòng C01–10/2026**, dù hai số liệu của dòng đó là **NA**.

Trên dữ liệu long từ nguồn thực, một tổ hợp **chi nhánh–tháng** có thể **không có cả dòng**. `complete()` giúp tạo lưới tổ hợp theo phạm vi đã định, để ta **nhận diện lỗ hổng**:

~~~r
# Mô phỏng nguồn thiếu hoàn toàn dòng C01 trong tháng 10.
sparse <- monthly_long |>
  filter(!(branch_id == "C01" &
           month_key == "2026_10"))

stopifnot(nrow(sparse) == 7L)

complete_grid <- sparse |>
  complete(
    nesting(branch_id, region),
    month_key = c("2026_09", "2026_10")
  ) |>
  arrange(branch_id, month_key)

stopifnot(nrow(complete_grid) == 8L)

recovered_gap <- complete_grid |>
  filter(branch_id == "C01", month_key == "2026_10")

stopifnot(
  nrow(recovered_gap) == 1L,
  is.na(recovered_gap$orders),
  is.na(recovered_gap$revenue_kvnd)
)
~~~

`nesting(branch_id, region)` giữ những cặp chi nhánh–vùng **đã thực sự tồn tại**, tránh tạo mọi tổ hợp chi nhánh × vùng phi lý. Danh sách hai tháng được khai báo rõ để tránh bỏ qua một tháng hoàn toàn không xuất hiện trong dữ liệu nguồn.

**Quan trọng:** `complete()` tạo dòng thiếu với **NA**, không tự bảo đảm đây là tháng có **0 giao dịch**. Với ví dụ, **D01 có 0 đã xác minh**, còn **C01 tháng 10 chưa biết**. Tránh:

~~~r
# KHÔNG áp dụng máy móc cho dữ liệu chưa chốt:
# complete(..., fill = list(orders = 0, revenue_kvnd = 0))
#
# Điền 0 chỉ phù hợp nếu quy tắc nghiệp vụ và trạng thái nguồn
# xác nhận rằng tổ hợp thiếu thực sự không phát sinh giao dịch.
~~~

Nếu phải tạo **lịch đủ ngày** để tính trung bình trượt hoặc theo dõi KPI, nguyên tắc vẫn vậy: có đủ **hàng ngày** chưa có nghĩa giá trị của mọi ngày đã được **đồng bộ và chốt**.

## 8. Tách và ghép trường bằng `separate_wider_delim()` và `unite()`

Đôi khi nguồn lưu một khóa ghép như `N01|2026_09`, trong khi phân tích cần hai biến **chi nhánh** và **tháng**. Khi có hợp đồng ký tự phân cách và không có dấu phân cách xuất hiện trong thành phần khóa, có thể tách bằng `separate_wider_delim()`.

~~~r
packed <- tibble(
  branch_month = c(
    "N01|2026_09",
    "S01|2026_10",
    "D01|2026_09"
  ),
  orders = c(40L, 55L, 0L)
)

unpacked <- packed |>
  separate_wider_delim(
    branch_month,
    delim = "|",
    names = c("branch_id", "month_key")
  )

print(unpacked)
# branch_id  month_key  orders
# N01        2026_09       40
# S01        2026_10       55
# D01        2026_09        0

repacked <- unpacked |>
  unite(
    "branch_month",
    branch_id, month_key,
    sep = "|"
  )

stopifnot(
  identical(repacked$branch_month, packed$branch_month),
  identical(repacked$orders, packed$orders)
)
~~~

**Cảnh báo:** một khóa có thể chứa dấu `|` hoặc thiếu thành phần; khi đó phép tách bằng delimiter có thể sinh lỗi hoặc phân tích nhầm. Cần quy định rõ định dạng, kiểm tra số thành phần và cách escape ký tự đặc biệt. Nếu nguồn là JSON lồng nhau hoặc list-column, có thể cần các hàm như `unnest_longer()`/`unnest_wider()` thay vì tách một chuỗi tùy ý.

### 8.1. Không nhầm tách chuỗi với thay đổi grain

Tách `branch_month` thành hai cột chỉ **thay cách biểu diễn khóa**, không tạo thêm quan sát mới. Ngược lại, `pivot_longer()` làm **tăng số dòng** vì chuyển các cột tháng thành **những quan sát chi nhánh–tháng**. `unnest_longer()` có thể tăng số dòng vì một bản ghi chứa nhiều phần tử thực sự. Với mỗi thao tác, hãy ghi rõ:

1. **Khóa cũ** là gì?
2. **Khóa mới** là gì?
3. Số dòng **dự kiến** tăng, giảm hay không đổi?
4. Điều kiện nào khiến hai dòng được coi là **cùng một quan sát**?

## 9. Từ dữ liệu long đến báo cáo KPI có kiểm soát

Sau khi biến đổi, bảng long dễ dùng cho tổng hợp từng tháng. Nhưng **pandas/dplyr/R có thể tính một tổng số học ngay cả khi một số dòng là NA**. Trong `dplyr`, `sum(..., na.rm = TRUE)` chỉ cộng **những giá trị đã biết**, không chứng minh tháng đã đủ dữ liệu.

### 9.1. Tách “tổng đã biết” khỏi “tổng đủ điều kiện công bố”

~~~r
monthly_quality <- monthly_long |>
  group_by(month_key) |>
  summarise(
    branches = n(),
    missing_orders = sum(is.na(orders)),
    missing_revenue = sum(is.na(revenue_kvnd)),
    known_orders = sum(orders, na.rm = TRUE),
    known_revenue_kvnd = sum(revenue_kvnd, na.rm = TRUE),
    publishable = all(!is.na(orders) & !is.na(revenue_kvnd)),
    total_orders = if (all(!is.na(orders))) {
      sum(orders)
    } else {
      NA_integer_
    },
    total_revenue_kvnd = if (all(!is.na(revenue_kvnd))) {
      sum(revenue_kvnd)
    } else {
      NA_real_
    },
    .groups = "drop"
  )

print(monthly_quality)
~~~

**Kết quả kỳ vọng:**

| month_key | branches | missing_orders | missing_revenue | known_orders | known_revenue_kvnd | publishable | total_orders | total_revenue_kvnd |
| --- | ---: | ---: | ---: | ---: | ---: | --- | ---: | ---: |
| 2026_09 | 4 | 0 | 0 | **110** | **238.000** | TRUE | **110** | **238.000** |
| 2026_10 | 4 | 1 | 1 | **105** | **231.000** | FALSE | NA | NA |

~~~r
sep_row <- monthly_quality |>
  filter(month_key == "2026_09")
oct_row <- monthly_quality |>
  filter(month_key == "2026_10")

stopifnot(
  sep_row$known_orders == 110L,
  sep_row$total_revenue_kvnd == 238000,
  isTRUE(sep_row$publishable),
  oct_row$known_orders == 105L,
  oct_row$known_revenue_kvnd == 231000,
  !oct_row$publishable,
  is.na(oct_row$total_orders),
  is.na(oct_row$total_revenue_kvnd)
)
~~~

**Diễn giải:** tháng 09 có thể công bố tổng theo giả định bài học vì cả bốn chi nhánh có số liệu hoàn chỉnh. Tháng 10 chỉ có **tổng của ba chi nhánh đã biết**, nên không được đưa 105 và 231.000 lên dashboard dưới tên “tổng toàn hệ thống”.

### 9.2. Đúng hình dạng chưa đủ để tính đúng tỷ lệ

Ví dụ chỉ số **giá trị trung bình trên mỗi đơn** từ hai tổng tháng 09:

\[
\text{Giá trị trung bình/đơn}
=\frac{\text{Tổng tiền (nghìn VND)}}{\text{Tổng số đơn}}
=\frac{238.000}{110}
\approx\mathbf{2.163{,}64}\text{ nghìn VND/đơn}.
\]

Không lấy trung bình số học của các tỷ lệ riêng theo chi nhánh để thay tỷ lệ gộp nếu lượng đơn mỗi chi nhánh khác nhau. Với D01 có **0 đơn**, tỷ lệ `revenue / orders` ở chi nhánh này **không được định nghĩa**, không nên cố điền 0 rồi lấy trung bình cùng các chi nhánh khác.

Một bản `pivot_longer()` hoàn hảo về kỹ thuật vẫn có thể dẫn tới KPI sai nếu **đơn vị đo, mẫu số và cách gộp** không được định nghĩa rõ. Tidyr giúp chuẩn hóa cấu trúc; nó không thay thế kiểm tra nghiệp vụ.

## 10. Những lỗi thường gặp khi chuyển wide ↔ long

| Lỗi | Tác động | Biện pháp kiểm tra |
| --- | --- | --- |
| **Chọn quá nhiều cột trong `pivot_longer()`** | `branch_id` hoặc `region` bị biến thành giá trị; sai khóa và kiểu dữ liệu. | Chỉ định `cols` rõ; giữ các cột ID. |
| **Tách sai tên cột** | Nhầm năm/tháng hoặc tên chỉ số; dữ liệu rơi vào cột không mong muốn. | Dùng `names_pattern` có nhóm bắt rõ; kiểm tra số cột khớp. |
| **Gộp chung các đơn vị khác nhau** | Số đơn và nghìn VND bị cộng vào một biến `value`. | Dùng `.value` hoặc giữ `metric` và `unit` đi kèm. |
| **Khóa long không duy nhất** | `pivot_wider()` tạo list-column hoặc phép tổng hợp nhân đôi. | `count(key) |> filter(n > 1)` trước pivot. |
| **Tự điền NA thành 0** | Kết luận sai về tháng chưa đồng bộ. | Kiểm tra trạng thái nguồn; giữ NA nếu chưa xác minh. |
| **Thiếu cả tổ hợp chi nhánh–tháng** | Mẫu số bị giảm, báo cáo có vẻ đủ nhưng mất chi nhánh. | Dùng date/calendar spine hoặc `complete()` theo danh sách kỳ dự kiến. |
| **JOIN metadata tạo nhân dòng** | Một chi nhánh có nhiều bản ghi vùng hoặc phiên bản, làm tổng bị phóng đại. | Kiểm tra khóa của bảng metadata theo thời gian hiệu lực trước JOIN. |
| **Tự tổng hợp khi gặp trùng** | Bản nạp lặp bị cộng thành giao dịch mới. | Phân biệt bản sao kỹ thuật với nhiều sự kiện hợp lệ. |
| **Chuyển tháng sai kiểu** | Sắp thứ tự tháng sai hoặc so sánh chuỗi sai định dạng. | Dùng `Date`, kiểm tra kỳ hợp lệ, múi giờ/lịch nghiệp vụ nếu liên quan. |
| **Chỉ so tổng sau pivot** | Lỗi chuyển dữ liệu có thể bù trừ nhau ở mức tổng. | Đối chiếu theo khóa và round-trip, kiểm tra NA, số dòng, kiểu và tổng. |

### 10.1. Một cột `metric` và `value` khi nào hợp lý?

Với vài mục đích như xây dashboard tổng quát, có thể chuẩn hóa theo **tên chỉ số**:

~~~r
metric_long <- monthly_long |>
  pivot_longer(
    cols = c(orders, revenue_kvnd),
    names_to = "metric",
    values_to = "value"
  ) |>
  mutate(
    unit = case_when(
      metric == "orders" ~ "đơn",
      metric == "revenue_kvnd" ~ "nghìn VND",
      TRUE ~ NA_character_
    )
  )

stopifnot(
  nrow(metric_long) == 16L,
  n_distinct(metric_long$metric) == 2L,
  !anyDuplicated(metric_long[c("branch_id", "month_key", "metric")])
)
~~~

Trong định dạng này, **mỗi chi nhánh–tháng–chỉ số** là một dòng; 4 × 2 × 2 = **16 dòng**. Có thể hữu ích để lọc theo `metric` và vẽ từng biểu đồ, nhưng trước khi tổng hợp phải **lọc đúng chỉ số và đơn vị**. Một lệnh `sum(value, na.rm = TRUE)` không có điều kiện `metric` sẽ cộng **số đơn** với **nghìn VND**, tạo con số vô nghĩa.

## 11. Quy trình chuẩn hóa dữ liệu có thể tái lập

Khi nhận một bảng wide từ Excel, CSV hoặc API, có thể theo thứ tự:

1. **Chốt câu hỏi phân tích:** cần một dòng mỗi đơn, mỗi khách–ngày hay mỗi chi nhánh–tháng? Xác định chỉ số và đơn vị.
2. **Ghi lại schema nguồn:** tên cột, kiểu, khóa, danh sách kỳ, ý nghĩa NA và số 0. Không tự sửa tên cột mà mất dấu vết.
3. **Xác định phép biến đổi:** `pivot_longer()` khi nhiều cột biểu diễn cùng một chiều; `pivot_wider()` khi cần cột theo phân loại; `separate_wider_delim()` khi một cột chứa nhiều thành phần.
4. **Kiểm tra trước:** số dòng, số khóa duy nhất, giá trị thiếu, tổng theo các chỉ số và trạng thái nguồn.
5. **Biến đổi có chủ đích:** dùng `.value`, `names_pattern`, `id_cols`, `names_from` và `values_from` rõ ràng.
6. **Kiểm tra sau:** khóa grain mới, số dòng kỳ vọng, tổng đối chiếu, NA còn giữ đúng nghĩa, kiểu thời gian, thứ tự cột/nhãn.
7. **Xác minh phạm vi đầy đủ:** dùng `complete()` hay một bảng lịch nếu cần; không tự giả định thiếu là 0.
8. **Lưu chứng cứ:** phiên bản mã R, ngày lấy, cấu hình kỳ, kết quả kiểm tra và các khác biệt trước–sau. Nếu thất bại, giữ dữ liệu ở trạng thái **chưa đủ điều kiện dùng cho KPI**.

### 11.1. Bảng kiểm nghiệm thu hình dạng

| Kiểm tra | Tiêu chí đúng trong ví dụ |
| --- | --- |
| **Khóa wide** | `branch_id` có đúng 4 giá trị duy nhất. |
| **Khóa long** | `(branch_id, month_key)` duy nhất với đúng 8 tổ hợp. |
| **Số liệu tháng 09** | 110 đơn; 238.000 nghìn VND. |
| **Số liệu tháng 10 đã biết** | 105 đơn; 231.000 nghìn VND; nhưng **không được xác nhận là tổng đầy đủ**. |
| **Số 0 hợp lệ** | D01 có orders=0 và revenue_kvnd=0. |
| **Giá trị thiếu** | C01 tháng 10 giữ NA ở cả hai chỉ số. |
| **Round-trip** | `wide → monthly_long → wide_rebuilt` khớp giá trị nguồn. |
| **Không nhân dòng** | Không có khóa `(branch_id, month_key)` bị lặp. |
| **Không trộn đơn vị** | Số đơn và nghìn VND ở cột riêng hoặc có trường `metric/unit`. |
| **Đủ điều kiện công bố** | Tháng 09 đạt theo giả định; tháng 10 chưa đạt do C01 chưa hoàn tất. |

## 12. Bài tập vận dụng

Dùng **đúng bộ dữ liệu giả định ở mục 3**; hãy tự giải trước khi xem phần tự đối chiếu.

1. Bảng rộng ban đầu có bao nhiêu dòng và bao nhiêu cột? Nếu trải hai tháng mà vẫn giữ `orders` và `revenue_kvnd` thành hai cột riêng, bảng dài có bao nhiêu dòng?
2. Xác định **grain** và khóa dự kiến của bảng rộng và bảng dài. Vì sao cần kiểm tra trùng khóa trước `pivot_wider()`?
3. Viết cấu hình `pivot_longer()` để phân tích tên cột theo `orders/revenue_kvnd` và `YYYY_MM`. Nêu vai trò của `.value`.
4. Tính tổng số đơn và tổng tiền tháng 09. Vì sao **không được gọi 105 đơn/231.000 nghìn VND là tổng tháng 10 của cả bốn chi nhánh**?
5. D01 có **0 đơn** tháng 10, còn C01 có **NA**. Hai giá trị này khác nhau thế nào khi phân tích tỷ lệ chi nhánh phát sinh đơn?
6. Nếu một bản nạp lặp thêm dòng `(N01, 2026_09)` vào bảng dài, điều gì xảy ra khi dùng `pivot_wider()`? Có được phép tự dùng `values_fn = sum` không?
7. Nếu một dòng `(C01, 2026_10)` biến mất hoàn toàn khỏi bảng, `complete()` có thể giúp phát hiện thiếu thế nào? Có được tự điền 0 vào dòng mới không?
8. Tính giá trị tiền bình quân trên mỗi đơn của **toàn bộ bốn chi nhánh tháng 09** theo tổng gộp. Vì sao không thể thay bằng trung bình đơn giản của các tỷ lệ từng chi nhánh?
9. Khi tiếp tục `pivot_longer()` hai cột `orders` và `revenue_kvnd` thành `metric/value`, bảng có bao nhiêu dòng? Vì sao không được `sum(value)` trên tất cả metric?
10. Nêu ba phép kiểm tra nên chạy sau biến đổi để đảm bảo báo cáo dùng được cho KPI và phân tích tiếp theo.

### Tự đối chiếu

1. Bảng wide có **4 dòng, 6 cột** (`branch_id`, `region` và 4 cột đo lường). Bảng long sau `.value` có **8 dòng, 5 cột** (`branch_id`, `region`, `month_key`, `orders`, `revenue_kvnd`).
2. Wide: **một dòng/chi nhánh**, khóa `branch_id`. Long: **một dòng/chi nhánh–tháng**, khóa `(branch_id, month_key)`. Trùng khóa khiến một ô wide nhận nhiều giá trị, có thể tạo list-column hoặc bị tổng hợp sai.
3. Dùng `names_to = c(".value", "month_key")` và `names_pattern = "^(orders|revenue_kvnd)_(\\d{4}_\\d{2})$"`. `.value` giữ **hai chỉ số ở hai cột riêng**, `month_key` nhận tháng từ tên cột.
4. Tháng 09 có **110 đơn** và **238.000 nghìn VND**. Tháng 10 chỉ biết số liệu N01, S01, D01; **C01 bị thiếu** nên 105 và 231.000 chỉ là tổng phần đã biết.
5. D01 **được xác nhận không phát sinh đơn**; C01 **chưa biết số đơn**. Không coi C01 là không phát sinh đơn khi tính tỷ lệ chi nhánh có hoạt động.
6. Khóa trùng khiến `pivot_wider()` không xác định duy nhất một giá trị; có thể tạo list-column/cảnh báo. **Không tự cộng** nếu đây là bản sao nạp lại; phải đối chiếu nguồn, xác minh khóa và chỉ khử hoặc tổng hợp theo quy tắc đã duyệt.
7. Tạo đầy đủ tổ hợp **chi nhánh–tháng** bằng `complete(nesting(branch_id, region), month_key = c("2026_09", "2026_10"))`. Dòng C01 tháng 10 được tạo lại với **NA**; chỉ điền 0 nếu nguồn xác nhận tháng thật sự không có giao dịch.
8. Tổng gộp \(238.000/110\approx\mathbf{2.163{,}64}\) **nghìn VND/đơn**. Các chi nhánh có số đơn khác nhau, D01 có mẫu số 0; trung bình đơn giản tỷ lệ chi nhánh không phản ánh tỷ lệ gộp theo tổng đơn.
9. **16 dòng** = 4 chi nhánh × 2 tháng × 2 chỉ số. Không được cộng `orders` (đơn) với `revenue_kvnd` (nghìn VND), vì hai loại mang đơn vị khác nhau.
10. Ví dụ: **khóa long duy nhất** và số dòng đúng 8; **round-trip wide–long–wide** khớp; **tổng tháng 09** đối chiếu đúng; **C01 tháng 10 giữ NA**; **D01 giữ 0 thật**; kiểm tra không nhầm đơn vị hoặc kiểu tháng.

## Ghi nhớ

**Chuẩn hóa hình dạng dữ liệu bằng tidyr là chuyển đổi cấu trúc mà vẫn bảo toàn ngữ nghĩa, khóa và đơn vị đo.** `pivot_longer()` đưa thời gian/nhóm từ tên cột thành giá trị; `pivot_wider()` tạo lại cấu trúc theo một khóa có tính duy nhất; `.value` giúp giữ các chỉ số khác đơn vị ở cột riêng; `complete()` làm lộ tổ hợp thiếu nhưng **không chứng minh thiếu bằng 0**. Trước khi dùng dữ liệu cho KPI, phân khúc, kiểm định hay dự báo, hãy xác định **grain**, kiểm tra **số dòng, trùng khóa, giá trị thiếu, tổng đối chứng và khả năng round-trip**. Một bảng được biến đổi đúng kỹ thuật chỉ hữu ích khi các con số bên trong vẫn trả lời đúng câu hỏi kinh doanh.
