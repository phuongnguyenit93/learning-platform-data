# Đọc dữ liệu bằng readr hoặc công cụ phù hợp định dạng

> **Chương:** Phân tích bằng R  
> **Học phần:** DATA_ANALYTICS — chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu; dùng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo, từ đó đưa ra khuyến nghị có căn cứ.  
> **Mục tiêu:** chọn đúng công cụ nhập dữ liệu theo định dạng; đọc CSV/TSV bằng `readr` với kiểu cột và quy tắc địa phương rõ ràng; phát hiện lỗi phân tích cú pháp, dữ liệu thiếu và sai đơn vị; đối soát số dòng trước khi tính KPI.

## 1. Đọc dữ liệu là bước kiểm soát chất lượng, không chỉ là mở tệp

Giả sử bộ phận kinh doanh gửi giao dịch tháng 10–11/2026 để trả lời: **“Mỗi tháng có bao nhiêu giao dịch hoàn tất và doanh thu bao nhiêu?”** Nếu mã giao dịch `0001` bị đọc thành số `1`, dấu phẩy thập phân bị hiểu sai, ngày bị đổi tháng hoặc một cột tiền đọc thành chuỗi, phân tích phía sau có thể cho kết quả không đáng tin mặc dù chương trình không báo lỗi nghiêm trọng.

Quy trình chuẩn cho DATA_ANALYTICS không bắt đầu bằng `sum(amount)`, mà bằng việc làm rõ:

1. **Nguồn là gì?** CSV, TSV, Excel, Parquet, JSON, RDS, dữ liệu từ hệ quản trị hay định dạng chuyên ngành?
2. **Cấu trúc mong đợi?** Tên cột, khóa, grain (một dòng biểu diễn gì), kiểu ngày giờ, kiểu tiền, giá trị thiếu và ký tự phân cách.
3. **Có đọc đúng không?** Số dòng, tên cột, kiểu cột, số lỗi parse, khóa thiếu/trùng, phạm vi thời gian và tổng đối soát.
4. **Có thể tái lập không?** Lưu tham số đọc, phiên bản nguồn, mốc chốt dữ liệu và quy tắc chuyển đổi trước khi đưa ra khuyến nghị.

`readr` là công cụ phù hợp cho **dữ liệu văn bản dạng bảng**. Không phải định dạng nào cũng nên ép thành CSV: Excel có nhiều sheet, Parquet có schema nhị phân, JSON có cấu trúc lồng nhau và cơ sở dữ liệu có thể truy vấn trực tiếp.

## 2. Chọn hàm đọc theo định dạng nguồn

| Dữ liệu nguồn | Hàm R thường dùng | Lưu ý quyết định |
|:--|:--|:--|
| CSV dấu phẩy (`,`) | `readr::read_csv()` | Xác nhận dấu phân cách, dấu thập phân, mã hóa và dòng tiêu đề. |
| TSV tab | `readr::read_tsv()` | Phù hợp khi các trường được ngăn bởi tab; trường chứa tab phải được trích dẫn đúng. |
| Văn bản dùng `;`, `|` hoặc ký tự khác | `readr::read_delim(delim = "...")` | Khai báo chính xác `delim`; không đoán từ đuôi `.txt`. |
| CSV2: dấu `;` phân cột, dấu `,` thập phân | `readr::read_csv2()` | Thường gặp trong hệ dùng dấu phẩy thập phân; khai báo `locale` để tránh mơ hồ. |
| Excel `.xlsx`/`.xls` | `readxl::read_excel()` | Chọn đúng sheet/range, kiểm tra cột ngày và công thức/giá trị được lưu. |
| Parquet | `arrow::read_parquet()` | Giữ kiểu dữ liệu theo schema, phù hợp kho phân tích cột. |
| RDS (đối tượng R) | `base::readRDS()` | Đối tượng trả về có thể là data frame hoặc loại khác; chỉ đọc nguồn tin cậy. |
| JSON | `jsonlite::fromJSON()` | Kết quả có thể là list hoặc dữ liệu lồng nhau; phải xác định grain trước khi làm phẳng. |
| Stata/SPSS | `haven::read_dta()`, `haven::read_sav()` | Kiểm tra biến có nhãn và kiểu ngày/giá trị thiếu đặc thù. |
| Bảng trong cơ sở dữ liệu | `DBI::dbGetQuery()` hoặc giao diện `DBI` | Đẩy lọc và tổng hợp phù hợp xuống nguồn, dùng kết nối an toàn. |

Những hàm trên thuộc các gói khác nhau; cần cài đặt gói thích hợp theo môi trường dự án và ghi phiên bản dùng khi tái chạy. Các ví dụ `readr` bên dưới giả định gói `readr` đã sẵn có; **không thực thi mã trong quá trình soạn bài**.

**Quy tắc chọn:** không đổi đuôi tệp để “biến” Excel hoặc Parquet thành CSV. Chọn trình đọc dựa trên **định dạng thực tế và hợp đồng dữ liệu**, rồi kiểm tra kết quả nhập trước khi phân tích.

## 3. Bộ dữ liệu giao dịch minh họa

Trong bài, bộ phận bán hàng xuất một tệp CSV dấu phẩy. Mỗi dòng là **một giao dịch duy nhất**; khóa `transaction_id` là chuỗi có thể bắt đầu bằng số `0`. `transaction_date` là ngày kinh doanh theo giờ Việt Nam; `amount_vnd` là số tiền **nguyên VND**, không có phân cách hàng nghìn trong tệp. Trạng thái khác `completed` được giữ trong dữ liệu gốc nhưng **không tính** vào doanh thu hoàn tất.

**Đây là dữ liệu giả định dùng để học**, không phải số liệu của doanh nghiệp thực.

| transaction_id | transaction_date | store_id | status | amount_vnd |
|:--|:--|:--|:--|--:|
| 0001 | 2026-10-02 | A | completed | 120.000 |
| 0002 | 2026-10-03 | B | completed | 200.000 |
| 0003 | 2026-10-05 | A | refunded | 50.000 |
| 0004 | 2026-10-06 | A | completed | 180.000 |
| 0005 | 2026-11-01 | B | completed | 300.000 |
| 0006 | 2026-11-02 | B | cancelled | 80.000 |
| 0007 | 2026-11-03 | A | completed | 150.000 |
| 0008 | 2026-11-04 | B | completed | 250.000 |

Trong **tệp CSV nguyên bản**, tiền được ghi `120000`, `200000`,…; dấu chấm trong bảng Markdown phía trên chỉ để **hiển thị** theo kiểu nhóm hàng nghìn tiếng Việt. Nếu dữ liệu thực có dấu chấm phân nhóm hoặc dấu phẩy thập phân, phải chọn hàm đọc và `locale` phù hợp thay vì coi dấu chấm luôn là dấu thập phân.

### Đáp án đối chiếu trước khi chạy mã

| Tháng kinh doanh | Tổng giao dịch | Giao dịch `completed` | Doanh thu `completed` (VND) |
|:--|--:|--:|--:|
| 10/2026 | 4 | 3 | **500.000** |
| 11/2026 | 4 | 3 | **700.000** |
| **Toàn kỳ** | **8** | **6** | **1.200.000** |

Theo cửa hàng, doanh thu từ giao dịch hoàn tất là **A = 450.000 VND** (120.000 + 180.000 + 150.000) và **B = 750.000 VND** (200.000 + 300.000 + 250.000).

Đây là **giá trị kỳ vọng của ví dụ**: một bước nhập dữ liệu đúng phải giữ **8 dòng, 8 mã duy nhất** trước khi lọc `status`; sau bộ lọc còn **6 dòng** và tổng **1.200.000 VND**. Không được đổi số dòng gốc thành 6 rồi gọi đó là “số dòng đã nhập”.

## 4. Đọc CSV bằng readr với kiểu cột được khai báo

### 4.1. Ví dụ R tự chứa

Đoạn mã sử dụng `readr::read_csv` trên **chuỗi CSV ngay trong bài**, qua `I(csv_text)` để đánh dấu dữ liệu văn bản literal. Khi dùng tệp thật, thay bằng đường dẫn được phép đọc, ví dụ `readr::read_csv("data/transactions_2026_10_11.csv", ...)` và giữ nguyên phần khai báo kiểu, kiểm tra.

```r
library(readr)

csv_text <- paste(
  c(
    "transaction_id,transaction_date,store_id,status,amount_vnd",
    "0001,2026-10-02,A,completed,120000",
    "0002,2026-10-03,B,completed,200000",
    "0003,2026-10-05,A,refunded,50000",
    "0004,2026-10-06,A,completed,180000",
    "0005,2026-11-01,B,completed,300000",
    "0006,2026-11-02,B,cancelled,80000",
    "0007,2026-11-03,A,completed,150000",
    "0008,2026-11-04,B,completed,250000"
  ),
  collapse = "\n"
)

transactions <- readr::read_csv(
  file = I(csv_text),
  col_types = readr::cols(
    transaction_id   = readr::col_character(),
    transaction_date = readr::col_date(format = "%Y-%m-%d"),
    store_id         = readr::col_character(),
    status           = readr::col_character(),
    amount_vnd       = readr::col_integer()
  ),
  na = c("", "NA"),
  locale = readr::locale(encoding = "UTF-8"),
  show_col_types = FALSE
)

print(transactions)
str(transactions)
print(readr::problems(transactions))
```

**Vì sao cần khai báo kiểu rõ ràng?**

- `col_character()` giữ mã `"0001"` là **chuỗi**, không biến thành số 1 và mất số `0` đầu.
- `col_date(format = "%Y-%m-%d")` xác định cách đọc ngày; không phỏng đoán 03/04 là ngày 3 tháng 4 hay 4 tháng 3.
- `col_integer()` biểu diễn tiền **nguyên VND** trong giới hạn số nguyên 32-bit; nếu dữ liệu thật có số tiền lớn hơn phạm vi này hoặc có phần thập phân, cần chọn kiểu/phương pháp phù hợp thay vì ép kiểu.
- `na = c("", "NA")` coi ô trống hoặc ký hiệu `NA` trong văn bản là dữ liệu thiếu; **không tự điền bằng 0**.
- `locale(encoding = "UTF-8")` nêu mã hóa dự kiến. Nếu nguồn thật dùng encoding khác, phải xác định đúng encoding trước khi đọc, tránh sửa chuỗi tiếng Việt sai dấu ở các bước sau.

Nếu không khai báo `col_types`, `readr` có thể **đoán kiểu cột** từ dữ liệu được quét. Việc đoán có thể hữu ích khi khám phá ban đầu nhưng không nên là hợp đồng duy nhất cho pipeline định kỳ: tháng mới có thể chứa giá trị khác, mã có số 0 đầu hoặc cột có giá trị thiếu.

### 4.2. Kiểm tra lỗi parse trước khi tính KPI

`readr::problems()` liệt kê những ô gặp vấn đề khi phân tích cú pháp, chẳng hạn ngày không khớp `%Y-%m-%d` hoặc ký tự không hợp lệ cho cột số. Tuy nhiên, **`problems()` rỗng chưa đủ**: nguồn có thể thiếu cả tệp, có ID trùng hoặc đúng kiểu mà sai quy tắc nghiệp vụ.

```r
expected_columns <- c(
  "transaction_id", "transaction_date",
  "store_id", "status", "amount_vnd"
)

# Cấu trúc và loại cột
stopifnot(identical(names(transactions), expected_columns))
stopifnot(inherits(transactions$transaction_date, "Date"))
stopifnot(is.character(transactions$transaction_id))
stopifnot(is.integer(transactions$amount_vnd))

# Tính đầy đủ, hợp lệ và duy nhất
stopifnot(nrow(readr::problems(transactions)) == 0L)
stopifnot(nrow(transactions) == 8L)
stopifnot(!anyNA(transactions$transaction_id))
stopifnot(!anyNA(transactions$transaction_date))
stopifnot(!anyNA(transactions$store_id))
stopifnot(!anyNA(transactions$status))
stopifnot(!anyNA(transactions$amount_vnd))
stopifnot(anyDuplicated(transactions$transaction_id) == 0L)
stopifnot(all(transactions$amount_vnd >= 0L))
stopifnot(all(transactions$status %in%
  c("completed", "cancelled", "refunded")))
stopifnot(transactions$transaction_id[1] == "0001")

# Kiểm tra lại phạm vi kỳ báo cáo
start_date <- as.Date("2026-10-01")
end_exclusive <- as.Date("2026-12-01")
stopifnot(all(
  transactions$transaction_date >= start_date &
  transactions$transaction_date < end_exclusive
))
```

**Lưu ý về mã tiền:** Nếu nguồn có `NA` ở `amount_vnd`, việc tự viết `sum(..., na.rm = TRUE)` có thể che mất doanh thu chưa rõ. Chỉ bỏ hoặc điền dữ liệu thiếu sau khi xác định được lý do và quy tắc KPI. Nếu `transaction_id` trùng vì dữ liệu ghi **nhiều phiên bản trạng thái**, cần sửa định nghĩa grain, không tự dùng `duplicated()` để xóa bừa.

### 4.3. Tính chỉ số sau khi đọc thành công

Đoạn mã bên dưới dùng các hàm **base R** để tránh phụ thuộc thêm gói `dplyr`. Dữ liệu được lọc theo `status` *sau* khi đã đối soát số dòng gốc.

```r
# Trạng thái hoàn tất mới được tính doanh thu trong bài.
completed <- transactions[
  transactions$status == "completed", ,
  drop = FALSE
]

stopifnot(nrow(completed) == 6L)
stopifnot(sum(completed$amount_vnd) == 1200000L)

completed$business_month <- format(
  completed$transaction_date, "%Y-%m"
)

monthly_revenue <- aggregate(
  amount_vnd ~ business_month,
  data = completed,
  FUN = sum
)
store_revenue <- aggregate(
  amount_vnd ~ store_id,
  data = completed,
  FUN = sum
)

print(monthly_revenue)
print(store_revenue)
# 2026-10: 500000; 2026-11: 700000
# A: 450000; B: 750000

stopifnot(
  monthly_revenue$amount_vnd[
    monthly_revenue$business_month == "2026-10"
  ] == 500000L
)
stopifnot(
  monthly_revenue$amount_vnd[
    monthly_revenue$business_month == "2026-11"
  ] == 700000L
)
stopifnot(sum(store_revenue$amount_vnd) == 1200000L)
```

Đây là bài toán mô tả doanh thu theo trạng thái. Với dữ liệu thực, cần xác nhận **giao dịch hoàn tiền**, thời điểm chốt trạng thái và định nghĩa doanh thu trước khi dùng để kết luận doanh số tăng/giảm. Mã nhập chính xác không tự bảo đảm KPI có định nghĩa đúng.

## 5. Đọc dữ liệu phân cách khác: TSV, dấu chấm phẩy và CSV2

### 5.1. TSV và ký tự phân cách tùy chỉnh

Nếu tệp dùng **tab**, dùng `read_tsv()`; nếu dùng ký tự **`|`**, dùng `read_delim(delim = "|")`:

```r
# Minh họa khi thực sự có tệp, không yêu cầu tệp tồn tại trong bài.
tsv_data <- readr::read_tsv(
  "data/transactions.tsv",
  col_types = readr::cols(.default = readr::col_character())
)

pipe_data <- readr::read_delim(
  "data/transactions.txt",
  delim = "|",
  col_types = readr::cols(.default = readr::col_character())
)
```

Trong đoạn mã này, `.default = col_character()` được dùng **để kiểm tra ban đầu mà không mất biểu diễn gốc của mã**. Trước khi tính tiền/ngày, phải chuyển và kiểm tra kiểu theo schema nghiệp vụ, không cộng các chuỗi ký tự trực tiếp. Với dữ liệu có trường chứa dấu phân cách ở bên trong nội dung, tệp phải dùng cơ chế trích dẫn đúng; không nên tự `strsplit` trên từng dòng.

### 5.2. CSV2 và dấu phẩy thập phân

Một tệp có thể chứa nội dung như sau:

```text
transaction_id;transaction_date;store_id;status;amount_vnd
0009;2026-12-01;A;completed;200000,0
0010;2026-12-02;B;completed;125000,0
```

Dấu `;` tách cột, còn `,` là dấu thập phân. Dùng `read_csv2()` thay vì `read_csv()`:

```r
csv2_text <- paste(
  c(
    "transaction_id;transaction_date;store_id;status;amount_vnd",
    "0009;2026-12-01;A;completed;200000,0",
    "0010;2026-12-02;B;completed;125000,0"
  ),
  collapse = "\n"
)

csv2_data <- readr::read_csv2(
  file = I(csv2_text),
  col_types = readr::cols(
    transaction_id   = readr::col_character(),
    transaction_date = readr::col_date(format = "%Y-%m-%d"),
    store_id         = readr::col_character(),
    status           = readr::col_character(),
    amount_vnd       = readr::col_double()
  ),
  locale = readr::locale(
    decimal_mark = ",",
    grouping_mark = "."
  ),
  show_col_types = FALSE
)

stopifnot(nrow(readr::problems(csv2_data)) == 0L)
stopifnot(identical(csv2_data$transaction_id, c("0009", "0010")))
stopifnot(sum(csv2_data$amount_vnd) == 325000)
```

**Điều cần chú ý:** `read_csv2` có quy ước mặc định cho dữ liệu kiểu châu Âu, nhưng viết rõ `locale` giúp hợp đồng nhập nhất quán. Với chuỗi tiền như `"1.234,50"` có ký tự nhóm hàng nghìn, phải dùng parser phù hợp (ví dụ `readr::parse_number` với `locale` được xác nhận) và kiểm tra dữ liệu sau chuyển. Không tự loại mọi dấu `.`/`,` bằng cách thay chuỗi toàn cục: cách đó dễ biến `1.234,50` thành số sai.

## 6. Vấn đề nâng cao khi đọc dữ liệu thực

| Vấn đề | Tín hiệu | Biện pháp thực hành |
|:--|:--|:--|
| **Mã hóa văn bản** | Tên cửa hàng/khách hàng sai dấu. | Xác minh UTF-8 hoặc encoding thật với bên cung cấp; đặt `locale(encoding = ...)`. |
| **Ngày tháng mơ hồ** | `03/04/2026` có thể là 3/4 hoặc 4/3. | Chốt định dạng ngày, dùng `col_date(format=...)`, đối chiếu ngày mẫu. |
| **ID có số 0 đầu** | `0007` bị đọc thành `7`. | Dùng `col_character()` cho mã, dù mọi ký tự đều là số. |
| **Tiền ở nhiều đơn vị** | Một tháng tính VND, tháng khác nghìn VND. | Ghi đơn vị cho từng nguồn, chuyển đổi có kiểm soát trước khi ghép/tổng hợp. |
| **Cột đổi tên/đổi nghĩa** | `amount_vnd` trở thành `amount` hoặc doanh thu đã trừ hoàn tiền. | Kiểm tra hợp đồng schema và định nghĩa nghiệp vụ theo phiên bản. |
| **Cột thiếu hoặc thừa** | Số dòng vẫn đúng nhưng thiếu các trường dùng trong KPI. | So `names()` với danh sách kỳ vọng, điều tra thay đổi schema. |
| **Dòng trống/dòng tiêu đề lặp** | Dòng dữ liệu bị đọc thành chuỗi tên cột. | Kiểm tra `nrow()`, `problems()`, khóa trống/trùng và phân bố dữ liệu. |
| **Dữ liệu nhận muộn** | Số tháng cũ thay đổi khi tải lại. | Lưu `as_of`, snapshot, thời điểm nạp và đối soát thay đổi. |
| **Tệp quá lớn** | Đọc toàn bộ khiến máy hết RAM. | Lọc từ cơ sở dữ liệu, dùng định dạng cột và xử lý theo lô/công cụ như Arrow; đo dung lượng trước khi tải. |
| **Tháng không có tệp** | Chỉ có 10 và 12, vắng 11. | So lịch tệp dự kiến với thực tế; không tự suy “không có giao dịch”. |

### 6.1. Kiểm tra cấu trúc trước khi ghép nhiều tệp

Khi nhập nhiều tháng, nên có một danh sách cột và kiểu dữ liệu **chung**. Nếu mỗi tháng được `read_csv` để đoán kiểu độc lập, một tháng có thể tạo `amount_vnd` số, tháng sau thành chuỗi. Ghép các bảng đó có thể làm đổi kiểu hoặc gây lỗi; phải kiểm tra trước.

```r
# Mẫu xử lý khi có sẵn các đường dẫn file phù hợp.
schema <- readr::cols(
  transaction_id   = readr::col_character(),
  transaction_date = readr::col_date(format = "%Y-%m-%d"),
  store_id         = readr::col_character(),
  status           = readr::col_character(),
  amount_vnd       = readr::col_integer()
)

paths <- c(
  "data/transactions_2026_10.csv",
  "data/transactions_2026_11.csv"
)

# Chỉ thực hiện khi cả hai tệp đều đã có và được xác minh đúng nguồn.
# pieces <- lapply(paths, function(path) {
#   df <- readr::read_csv(path, col_types = schema, show_col_types = FALSE)
#   stopifnot(nrow(readr::problems(df)) == 0L)
#   stopifnot(identical(names(df), names(transactions)))
#   df
# })
# combined <- do.call(rbind, pieces)
# stopifnot(nrow(combined) == sum(vapply(pieces, nrow, integer(1))))
```

Đếm số dòng sau ghép bằng tổng số dòng đầu vào **chỉ kiểm tra thao tác nối**, không chứng minh rằng tất cả tháng đã được xuất đủ hoặc không có khóa trùng giữa tháng. Cần kiểm tra **danh sách tháng, mã giao dịch toàn kỳ và đối soát nguồn độc lập**.

### 6.2. Vùng giờ, kiểu số và tính tái lập

- **Ngày/giờ:** `Date` phù hợp ngày kinh doanh, `POSIXct` phù hợp timestamp. Với timestamp, phải xác định múi giờ gốc và múi giờ báo cáo; một sự kiện gần nửa đêm có thể thuộc tháng khác sau chuyển múi giờ.
- **Tiền:** số nguyên VND trong ví dụ dùng `col_integer`. Khi giá trị lớn hoặc có phần lẻ, đừng ép về số nguyên không kiểm tra. Với phép tính tài chính cần độ chính xác tuyệt đối, cân nhắc lưu đơn vị nhỏ nhất dạng số nguyên đủ lớn hoặc dùng kiểu thập phân phù hợp; số thực nhị phân có thể mang sai số làm tròn.
- **Tái chạy:** lưu tên nguồn, phiên bản/snapshot, cấu trúc cột, `locale`, quy tắc `na`, kỳ báo cáo, số dòng gốc và thống kê lỗi parse. Cùng một tệp có thể được diễn giải khác nhau nếu quy tắc đọc bị thay đổi.

## 7. Đọc định dạng không phải văn bản phân cách

### Excel: chọn sheet, phạm vi và kiểu cột

```r
# Thực thi khi tệp có thật và được cấp quyền.
# library(readxl)
# sheets <- readxl::excel_sheets("data/bao_cao.xlsx")
# print(sheets)
# df <- readxl::read_excel(
#   "data/bao_cao.xlsx",
#   sheet = "GiaoDich",
#   range = "A1:E200",
#   col_types = c("text", "date", "text", "text", "numeric")
# )
```

Với Excel, cần kiểm tra **sheet đúng, cột tiêu đề, hàng tổng cộng phụ, ô gộp và kiểu ngày**. Giả định `range = "A1:E200"` có thể bỏ dòng mới nếu bảng tăng kích thước; trong quy trình định kỳ nên dùng phạm vi được xác minh hoặc vùng dữ liệu có quy tắc rõ ràng.

### Parquet, RDS, JSON và dữ liệu thống kê

```r
# Các ví dụ dưới đây mô tả lựa chọn công cụ, không yêu cầu tệp tồn tại.
# parquet_data <- arrow::read_parquet("data/transactions.parquet")
# object <- base::readRDS("data/transactions.rds")
# json_object <- jsonlite::fromJSON("data/events.json")
# stata_data <- haven::read_dta("data/survey.dta")
# spss_data <- haven::read_sav("data/survey.sav")
```

`readRDS` khôi phục **đối tượng R**, không đảm bảo đối tượng đó là một bảng. Với `JSON`, đối tượng có thể lồng tầng nhiều–nhiều; cần xác định “mỗi dòng = gì” trước khi biến danh sách thành data frame. Với dữ liệu khảo sát từ `haven`, phải chú ý **nhãn biến, mã thiếu đặc biệt và trọng số mẫu** trước khi đưa vào phân tích thống kê. Chỉ nhận tệp từ nguồn tin cậy và tuân thủ quyền truy cập dữ liệu.

### Cơ sở dữ liệu: đọc ít hơn bằng truy vấn phù hợp

```r
# 'con' là kết nối DBI đã thiết lập an toàn trong môi trường được cấp quyền.
# Không đặt mật khẩu trực tiếp vào mã phân tích.
# subset <- DBI::dbGetQuery(
#   con,
#   "SELECT transaction_id, transaction_date, store_id, status, amount_vnd
#    FROM transactions
#    WHERE transaction_date >= '2026-10-01'
#      AND transaction_date < '2026-12-01'"
# )
```

Khi nguồn là cơ sở dữ liệu lớn, nên **lọc kỳ và chọn cột cần thiết ở phía nguồn** nếu phù hợp quyền truy cập, thay vì tải toàn bảng vào RAM. SQL gửi đến cơ sở dữ liệu phải dùng tham số hóa khi chứa giá trị nhập từ bên ngoài; ví dụ trên chỉ dùng các ngày cố định để minh họa.

## 8. Bài tập tự kiểm tra

**Tình huống độc lập:** một cửa hàng gửi tệp `transactions_dec.csv` với dấu **chấm phẩy** phân cột và dấu **phẩy** biểu diễn phần thập phân:

```text
transaction_id;transaction_date;store_id;status;amount_vnd
0009;2026-12-01;A;completed;200000,0
0010;2026-12-02;B;completed;125000,0
0011;2026-12-03;A;cancelled;50000,0
0012;2026-12-04;A;completed;75000,0
```

Giả định cả bốn dòng là giao dịch duy nhất, tiền là VND, `transaction_date` theo giờ Việt Nam và chưa có dữ liệu thiếu.

Hãy trả lời **trước khi xem đáp án**:

1. Nên dùng `read_csv`, `read_csv2`, `read_excel` hay `readRDS`? Cần khai báo gì để mã `0009` giữ nguyên và cột tiền thành số?
2. Sau khi nhập, cần những kiểm tra tối thiểu nào để đảm bảo đúng **4 dòng** trước khi lọc?
3. Có bao nhiêu giao dịch `completed`? Tổng tiền `completed` là bao nhiêu? Bao nhiêu thuộc cửa hàng A và B?
4. Nếu tháng sau chuyển `amount_vnd` sang định dạng `"1.250,0"` có dấu phân nhóm hàng nghìn, vì sao không nên tiếp tục coi mọi dấu chấm là thập phân?

### Đáp án tự đối chiếu

1. Dùng **`readr::read_csv2()`**, với `col_character()` cho `transaction_id`, `col_date(format = "%Y-%m-%d")` cho ngày và `col_double()` cho tiền; khai báo hoặc xác nhận `locale(decimal_mark=",", grouping_mark=".")`. Không dùng parser đọc dấu phẩy để tách cột vì dấu phẩy nằm trong giá trị tiền.
2. Kiểm tra đúng tên/kiểu cột, `nrow(df) == 4`, `nrow(readr::problems(df)) == 0`, không thiếu khóa/ngày/tiền, `anyDuplicated(df$transaction_id) == 0`, mã đầu vẫn là `"0009"` và ngày nằm trong tháng 12/2026.
3. Có **3 giao dịch completed** (0009, 0010, 0012). Tổng `200.000 + 125.000 + 75.000 = 400.000 VND`; cửa hàng **A = 275.000 VND**, **B = 125.000 VND**. Giao dịch `cancelled` 0011 không tính tiền.
4. Chuỗi `1.250,0` theo quy ước này là **1.250 VND** (không phải 1,25 VND hay 12500 VND). Phải phân biệt `grouping_mark="."` với `decimal_mark=","`, dùng bộ phân tích số thích hợp và đối chiếu giá trị sau chuyển; không thay ký tự một cách tùy tiện.

## 9. Checklist khi đưa dữ liệu vào phân tích

- [ ] Đã xác minh **định dạng tệp thật**, không chỉ phần mở rộng; chọn trình đọc phù hợp.
- [ ] Đã ghi **grain, khóa, tên cột, đơn vị tiền, định dạng ngày/giờ và mã hóa** trong hợp đồng nguồn.
- [ ] Đã khai báo **`col_types`, `locale`, `na`** hoặc quy tắc tương đương thay vì phụ thuộc hoàn toàn vào suy đoán kiểu.
- [ ] Đã kiểm tra `problems()`, `nrow()`, `names()`, kiểu dữ liệu, mã trống/trùng và thời gian hợp lệ.
- [ ] Đã đối chiếu số dòng và chỉ số nguồn **trước khi lọc**, sau đó áp bộ lọc KPI có căn cứ.
- [ ] Đã lưu phiên bản dữ liệu, thời điểm chốt và tham số nhập để có thể tái tạo kết quả bằng R hoặc so sánh với SQL/Python.

**Ghi nhớ:** Đọc dữ liệu đúng không chỉ là thao tác `read_csv("file.csv")` thành công. Cần chọn công cụ đúng định dạng, bảo toàn mã định danh, ngày và tiền, phát hiện lỗi parse hoặc thiếu dữ liệu và đối chiếu đầu vào trước khi tính KPI. Chỉ khi các kiểm tra đó đạt, dữ liệu đọc bằng R mới là nền tảng đáng tin cho khám phá, kiểm định giả thuyết, phân khúc, phân tích thử nghiệm và dự báo trong DATA_ANALYTICS.
