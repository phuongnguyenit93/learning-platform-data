# Chuẩn bị môi trường R, dự án và quản lý gói

## Mục tiêu học tập

R là ngôn ngữ và môi trường tính toán phục vụ thống kê, trực quan hóa và phân tích dữ liệu. Để một kết quả phân tích **đáng tin, chạy lại được và bàn giao được**, người học cần chuẩn bị môi trường đúng cách, chứ không chỉ cài một phần mềm rồi viết vài lệnh trên Console.

Sau bài học, bạn có thể:

1. Phân biệt **R (runtime)**, **RStudio/IDE**, **dự án phân tích**, **package**, **library** và **repository**.
2. Thiết lập một dự án R với thư mục, đường dẫn và quy tắc quản lý mã nguồn rõ ràng; không phụ thuộc máy tính cá nhân hoặc lịch sử Console.
3. Cài, nạp và gọi hàm của package bằng `install.packages()`, `library()` và cú pháp `package::function()`.
4. Dùng **renv** để quản lý phụ thuộc theo dự án, tạo `renv.lock`, khôi phục môi trường bằng `renv::restore()` và kiểm tra tình trạng bằng `renv::status()`.
5. Tạo một script phân tích đơn hàng giả định, chạy lại trong phiên R sạch, kiểm tra kết quả và lưu đầu ra ở vị trí có thể tái lập.
6. Nhận diện lỗi thường gặp về phiên bản R, đường dẫn, package, dữ liệu thiếu, múi giờ, quyền truy cập và thông tin nhạy cảm.

Bài học thuộc chương **Phân tích bằng R** của module **DATA_ANALYTICS**: chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu, dùng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân khúc và dự báo, từ đó đưa ra khuyến nghị có căn cứ. Việc quản lý môi trường là **một phần của chất lượng phân tích**, không chỉ là thao tác cài đặt ban đầu.

## 1. Hiểu đúng các thành phần của môi trường R

### 1.1. R và công cụ soạn mã không phải một

| Thành phần | Vai trò | Có bắt buộc không? |
|---|---|---|
| **R** | Ngôn ngữ, bộ thông dịch, hàm cơ bản và môi trường thực thi mã. | **Có** nếu muốn chạy mã R. |
| **RStudio Desktop** | IDE giúp soạn script, quản lý dự án, xem bảng, biểu đồ, lỗi và tài liệu. | **Không**; có thể dùng công cụ khác. |
| **RStudio Project** (`.Rproj`) | Cách RStudio gắn nhiều file vào cùng một không gian làm việc. | Hữu ích, nhưng không bắt buộc nếu dùng IDE khác. |
| **Rscript** | Chạy một tệp `.R` từ terminal hoặc quy trình tự động. | Hữu ích khi tự động hóa; đi kèm R. |
| **Package** | Bộ mã, hàm, tài liệu và phụ thuộc có thể cài để mở rộng R. | Tùy bài toán; R nền tảng đã có sẵn nhiều hàm. |
| **Library** | Thư mục chứa những package đã cài, không đồng nghĩa với một package riêng. | R quản lý thư mục library khi chạy. |
| **CRAN/repository** | Nguồn phân phối và metadata của package. | Dùng khi cài hoặc cập nhật package. |
| **renv** | Công cụ quản lý thư viện package riêng cho dự án và lưu phiên bản phụ thuộc trong lockfile. | Khuyến nghị khi cần cộng tác, tái lập và bàn giao. |

Lỗi phổ biến: đã cài RStudio nhưng **chưa cài R**, hoặc đã cài R mà chưa biết IDE đang sử dụng bản R nào. IDE chỉ là nơi làm việc; mã R vẫn cần runtime phù hợp để thực thi.

### 1.2. Ba lớp tái lập kết quả

Một kết quả phân tích phụ thuộc đồng thời vào:

1. **Mã và đầu vào:** script, cấu hình, dữ liệu, định nghĩa KPI, quy tắc tiền xử lý.
2. **Môi trường phần mềm:** phiên bản R, package, package phụ thuộc, gói hệ thống và các công cụ ngoài R nếu có.
3. **Điều kiện thực thi:** thư mục dự án, múi giờ, locale, seed khi có ngẫu nhiên, quyền truy cập và thời điểm chốt dữ liệu.

`renv.lock` chủ yếu giúp **ghi và khôi phục các package R**, không tự đóng gói dữ liệu, cài hệ điều hành hoặc bảo đảm hai phiên bản R khác nhau cho kết quả số học hoàn toàn giống nhau. Vì vậy, cần kết hợp `renv` với cấu trúc dự án, tài liệu thiết lập và quy tắc dữ liệu.

## 2. Cài R và kiểm tra môi trường ban đầu

### 2.1. Các bước thiết lập cơ bản

1. Cài **R** từ một bản phát hành phù hợp hệ điều hành tại **[The Comprehensive R Archive Network (CRAN)](https://cran.r-project.org/)**.
2. Nếu muốn giao diện phát triển thuận tiện, cài **[RStudio Desktop](https://posit.co/download/rstudio-desktop/)** của Posit hoặc một IDE hỗ trợ R. RStudio không thay cho bước cài R.
3. Khởi chạy R Console trong IDE hoặc chạy R từ terminal; kiểm tra R có được nhận diện hay không.
4. Chọn nguồn package đáng tin cậy, ví dụ CRAN, bảo đảm máy có kết nối mạng và quyền ghi thư viện package.
5. Tạo một **thư mục dự án riêng**, không dùng cùng một thư mục làm việc cho tất cả phân tích.

Nếu làm việc trên máy chủ hoặc môi trường doanh nghiệp, cần tuân thủ chính sách proxy, repository nội bộ và quyền truy cập dữ liệu. Không nên tự vô hiệu hóa các kiểm soát an toàn chỉ để cài được package.

### 2.2. Kiểm tra trong R Console

```r
# Phiên bản R đang chạy:
R.version.string

# Hệ điều hành và thông tin môi trường R:
sessionInfo()

# Thư mục làm việc hiện tại:
getwd()

# Các thư mục R tìm package:
.libPaths()

# Nguồn tải package được cấu hình:
getOption("repos")

# Múi giờ phiên hiện tại; có thể phụ thuộc cấu hình hệ thống:
Sys.timezone()
```

Các câu lệnh trên chỉ **kiểm tra** môi trường, không cài thêm package. Trong terminal hệ điều hành, có thể kiểm tra `R --version` và `Rscript --version`; nếu hệ thống báo không tìm thấy lệnh, cần kiểm tra đường dẫn cài R và cấu hình PATH, không mặc định rằng R chưa cài.

**R Console khác terminal hệ điều hành:** `install.packages("dplyr")` là lệnh R, không phải lệnh gõ trực tiếp vào PowerShell, Command Prompt hay Bash. Ngược lại, `Rscript scripts/01_summary.R` là lệnh chạy trong **terminal** tại thư mục dự án.

### 2.3. Phiên bản R và công cụ biên dịch

Một số package chỉ cần mã R; một số khác có thành phần biên dịch C/C++/Fortran hoặc phụ thuộc thư viện hệ thống. Tùy hệ điều hành và phiên bản R, việc cài package từ nguồn có thể cần công cụ biên dịch tương ứng (chẳng hạn bộ công cụ build dành cho Windows, công cụ biên dịch trên Linux hoặc công cụ phát triển trên macOS).

Không nên chỉ ghi “cài R bản mới nhất” trong tài liệu dự án. Hãy ghi **phiên bản đã dùng để xác minh**, kiểm tra với lockfile và giải thích có yêu cầu tối thiểu hay phụ thuộc hệ thống đặc biệt không. Khi nâng phiên bản R, cần chạy lại kiểm thử và so sánh kết quả.

## 3. Tổ chức một dự án phân tích dễ bàn giao

Giả sử nhóm phân tích muốn trả lời:

> “Trong bộ đơn thuê minh họa, các đơn hoàn tất phân bổ theo thành phố như thế nào và tổng giá trị đơn hoàn tất là bao nhiêu?”

Một cấu trúc dự án có thể là:

```text
rental-analytics-r/
├── rental-analytics-r.Rproj       # Tùy chọn nếu dùng RStudio
├── README.md                      # Mục tiêu, cách chạy, dữ liệu và kết quả
├── .gitignore                     # Quy tắc không đưa file tạm/bí mật lên Git
├── .Rprofile                      # Kích hoạt renv khi khởi động dự án
├── renv.lock                      # Phiên bản package đã khóa
├── renv/
│   ├── activate.R                 # Script kích hoạt renv
│   └── settings.json              # Cấu hình dự án do renv quản lý
├── R/
│   └── helpers.R                  # Hàm dùng chung khi dự án lớn hơn
├── scripts/
│   └── 01_summary.R               # Script phân tích chính
├── data/
│   ├── raw/                       # Đầu vào gốc theo quy định truy cập
│   └── processed/                 # Dữ liệu chuẩn hóa (có thể tái tạo)
├── outputs/                       # Bảng và hình xuất ra từ script
└── tests/
    └── README.md                  # Mô tả kiểm tra hoặc bộ test sau này
```

**Đây là cấu trúc gợi ý**, không phải yêu cầu R bắt buộc phải có từng thư mục. `R/` phù hợp khi cần tách các hàm có thể tái sử dụng; `scripts/` chứa thứ tự thao tác; `outputs/` lưu kết quả có thể tạo lại.

### 3.1. Tạo dự án trong IDE

Với RStudio, có thể chọn **File → New Project → New Directory** để tạo thư mục dự án, hoặc mở dự án từ một thư mục/Git repository có sẵn. Mục tiêu là có một **project root (gốc dự án)** ổn định khi chạy mã.

Nếu không dùng RStudio, vẫn có thể tạo thư mục bằng công cụ quản lý file, mở nó trong IDE khác và chạy `Rscript` từ **thư mục gốc**. Đường dẫn tương đối trong script phải được kiểm soát, không nên chỉ “tình cờ chạy được” vì Console đang ở một thư mục nào đó.

### 3.2. Tại sao tránh `setwd("C:/Users/...")` trong script?

```r
# KHÔNG KHUYẾN NGHỊ trong mã bàn giao:
# setwd("C:/Users/ten-ca-nhan/Desktop/du-an")

# Nên làm: chạy từ project root và tạo đường dẫn từ root.
getwd()

# Package here sẽ được cài và dùng ở các mục tiếp theo.
# here::here("data", "raw", "orders.csv")
```

Đường dẫn tuyệt đối của một người dùng thường không tồn tại trên máy của đồng nghiệp, CI hoặc máy chủ. Thay vào đó:

- Dùng **đường dẫn tương đối với project root**, `file.path()` hoặc `here::here()`.
- Khi chạy từ terminal, đứng tại **thư mục gốc** rồi gọi `Rscript scripts/01_summary.R`.
- Nếu script phụ thuộc một file, kiểm tra `file.exists(path)` và trả thông báo rõ khi không tìm thấy.
- Không lưu dữ liệu nhạy cảm vào tệp nguồn Git chỉ để tiện tái lập; thay bằng nguồn có kiểm soát hoặc dữ liệu mẫu ẩn danh.

### 3.3. Phân biệt dữ liệu nguồn, dữ liệu xử lý và kết quả

| Vùng | Ý nghĩa | Nguyên tắc |
|---|---|---|
| `data/raw/` | Dữ liệu đầu vào được nhận từ nguồn | Hạn chế sửa thủ công; ghi provenance, quyền truy cập và thời điểm trích xuất. |
| `data/processed/` | Dữ liệu đã chuẩn hóa, tạo bằng mã | Có thể tái tạo từ nguồn và script; tránh sửa bằng tay không ghi vết. |
| `outputs/` | Bảng kết quả và biểu đồ | Không coi là nguồn sự thật nếu có thể tạo lại từ pipeline. |
| `scripts/` | Các bước xử lý, phân tích, kiểm tra | Nên chạy theo trình tự định nghĩa, từ trạng thái sạch. |
| `README.md` | Hướng dẫn thiết lập, chạy và giải thích | Ghi phiên bản R, cách phục hồi môi trường, định nghĩa KPI và giới hạn. |

Không phải dữ liệu `raw` nào cũng nên commit lên Git: quyền riêng tư, dung lượng và quy chế công ty có thể cấm việc này. Khi dữ liệu không được lưu trong repo, README cần nói **cách lấy dữ liệu hợp lệ** mà không chứa thông tin xác thực.

## 4. Quản lý package R: cài, nạp, dùng và kiểm tra

### 4.1. Ba thao tác thường bị nhầm

```r
# 1. Cài package từ repository vào thư viện package:
install.packages("dplyr", repos = "https://cloud.r-project.org")

# 2. Nạp package đã cài vào phiên R:
library(dplyr)

# 3. Gọi thẳng một hàm từ namespace mà không cần attach:
dplyr::filter
```

- `install.packages()` thường chỉ cần khi cài lần đầu hoặc cập nhật, **không chạy trong mọi lần phân tích**.
- `library(dplyr)` nạp package để các hàm như `filter()`, `mutate()`, `summarise()` có thể gọi trực tiếp trong phiên R.
- `dplyr::filter()` gọi hàm rõ namespace, hữu ích khi tên hàm trùng với package khác. Cú pháp `package::function` không có nghĩa phải viết `library(package)` trước.

Ví dụ, `stats::filter()` và `dplyr::filter()` phục vụ những mục đích khác nhau. Nếu có nhiều package cùng export tên `filter`, gọi với `::` giúp người đọc biết đúng hàm nào đang được dùng.

### 4.2. Package cài ở đâu?

```r
.libPaths()

# Câu lệnh này chỉ có nghĩa nếu dplyr đã được cài:
packageVersion("dplyr")

# Câu lệnh không nạp package, chỉ kiểm tra package có sẵn:
requireNamespace("dplyr", quietly = TRUE)
```

Một phiên R có thể tìm package ở nhiều library khác nhau. Nếu hai người dùng chung máy nhưng cài các phiên bản `dplyr` khác nhau, mã có thể cho kết quả hoặc cảnh báo khác nhau. Đây là một trong những lý do nên dùng **thư viện phụ thuộc theo dự án**.

Không nhầm **package** (ví dụ `readr`) với **library path** (thư mục chứa package). Lệnh `library(readr)` là thao tác nạp package; nó không tự tải package mới từ internet.

### 4.3. Bộ package tối thiểu phù hợp bài phân tích

| Package | Dùng để làm gì? | Ví dụ |
|---|---|---|
| `dplyr` | Lọc, biến đổi, nhóm và tổng hợp bảng | `filter()`, `group_by()`, `summarise()` |
| `readr` | Đọc/ghi dữ liệu dạng văn bản có cấu trúc | `read_csv()`, `write_csv()` |
| `ggplot2` | Trực quan hóa dữ liệu | `ggplot()`, `geom_col()` |
| `here` | Xây đường dẫn từ gốc dự án | `here::here("outputs", "report.csv")` |
| `renv` | Quản lý package riêng cho dự án | `init()`, `snapshot()`, `restore()` |

Đừng cài tất cả package chỉ vì thấy tên quen thuộc. Chọn **những package thực sự cần** và nêu rõ chúng trong mã. Nếu một dự án chỉ dùng R cơ bản, có thể không cần thêm `dplyr` hay `ggplot2`.

## 5. Vì sao dùng renv để quản lý phụ thuộc?

Trong một dự án phân tích, mã được viết hôm nay có thể cần chạy lại sau nhiều tháng. Khi package được cập nhật, một API có thể đổi tên, giá trị mặc định có thể thay đổi, hoặc package cần phiên bản R khác.

**renv** hỗ trợ:

- Tạo một **project library** (thư viện package gắn với dự án) thay vì phụ thuộc hoàn toàn vào package toàn máy.
- Ghi các phiên bản package và metadata nguồn cài vào `renv.lock`.
- Cho phép người khác **khôi phục** các phiên bản đã ghi khi mở dự án.
- Kiểm tra khác biệt giữa package đang dùng, phần phụ thuộc được phát hiện và lockfile.

`renv.lock` **không phải bản sao chứa mã thực thi của package**. Nó là bản kê giúp quá trình `restore` tìm và cài lại các package phù hợp. Cần lưu mã nguồn, dữ liệu/quy tắc lấy dữ liệu, phiên bản R và phụ thuộc hệ thống riêng.

### 5.1. Quy trình thiết lập một dự án mới với renv

**Thực hiện các lệnh sau trong R Console tại project root, sau khi đã tạo thư mục dự án.** Lần đầu dùng `renv` có thể cần cài package từ nguồn tin cậy:

```r
# Bước chuẩn bị: cài renv nếu máy chưa có.
install.packages("renv", repos = "https://cloud.r-project.org")

# Khởi tạo renv trong dự án hiện tại với library ban đầu rỗng.
# Phù hợp một dự án mới; không chạy bừa trong repo đang có renv.
renv::init(bare = TRUE)

# Cài các phụ thuộc mà bài phân tích sẽ sử dụng,
# vào môi trường của dự án.
renv::install(c("dplyr", "readr", "ggplot2", "here"))
```

`renv::init(bare = TRUE)` phù hợp khi muốn **khởi tạo dự án sạch** và tự chọn package cần thiết. Với một dự án đã có `renv.lock`, **không chạy `init()` lại để ghi đè cấu hình cũ**; dùng `restore()` theo hướng dẫn của dự án.

Sau khi đã tạo các file mã nguồn có lệnh `library(dplyr)`, `library(readr)`, `library(ggplot2)`, `library(here)` hoặc tham chiếu bằng `::`, kiểm tra và chốt môi trường:

```r
# Xem trạng thái phụ thuộc của dự án.
renv::status()

# Ghi các dependency của dự án vào renv.lock.
renv::snapshot()

# Kiểm tra lại sau khi snapshot.
renv::status()
```

Theo cấu hình thường gặp, `renv` phát hiện package được **tham chiếu trong mã của dự án**. Vì vậy **cài package không có nghĩa chắc chắn package đó được ghi vào lockfile** nếu dự án không thực sự dùng nó. Hãy kiểm tra `renv::status()` và `renv.lock` sau khi đã viết mã, nhất là với package chỉ được gọi động hoặc chạy trong một quy trình ngoài phạm vi quét thông thường.

### 5.2. Các file nào cần đưa vào Git?

Một dự án renv thông thường cần phiên bản hóa:

- `renv.lock` — mô tả trạng thái package đã khóa.
- `.Rprofile` — thường kích hoạt `renv` khi khởi động R trong dự án.
- `renv/activate.R` và các **cấu hình renv cần thiết**, như `renv/settings.json`.
- Script phân tích, README, bộ test và cấu hình khác được phép chia sẻ.

Thông thường **không đưa toàn bộ `renv/library/` và các cache chứa package vào Git** vì các thư mục này lớn, có thể phụ thuộc hệ điều hành và có thể tái tạo bằng `restore()`. Giữ quy tắc `.gitignore` phù hợp với cấu hình `renv` thực tế; không xóa các file khởi động/cấu hình mà dự án đang cần.

Ví dụ một phần `.gitignore` cần cân nhắc:

```gitignore
# Tệp cá nhân và lịch sử phiên làm việc:
.Rhistory
.RData
.Ruserdata

# Thông tin đăng nhập và biến môi trường riêng:
.Renviron

# Đầu ra có thể tạo lại, nếu chính sách dự án không yêu cầu lưu:
outputs/
data/processed/

# Dữ liệu nguồn thật cần chính sách riêng:
# data/raw/
```

**Không dùng `.gitignore` để thay thế chính sách bảo mật.** Nếu dữ liệu nhạy cảm đã từng commit, thêm tên file vào `.gitignore` **không tự xóa nội dung khỏi lịch sử Git**. Với dữ liệu cá nhân hoặc giao dịch, phải tuân thủ quyền truy cập, phương án lưu trữ và quy trình xử lý của tổ chức.

### 5.3. Khôi phục môi trường trên một máy khác

Khi đồng nghiệp lấy mã dự án bằng phương thức được cho phép:

1. Cài **R** và kiểm tra phiên bản tương thích với dự án.
2. Mở **đúng project root**. Cơ chế khởi động `.Rprofile`/`renv/activate.R` của dự án có thể tự kích hoạt `renv`.
3. Kiểm tra repository/mạng, quyền cài package và các thư viện hệ thống nếu cần.
4. Chạy `renv::restore()` trong môi trường dự án để cài phiên bản package theo `renv.lock`.
5. Kiểm tra `renv::status()`, chạy script và đối chiếu các giá trị mong đợi.

```r
# Dùng trong một bản sao dự án đã có renv.lock,
# sau khi đọc và hiểu tác động thay đổi project library.
renv::restore()
renv::status()

# Thu thập thông tin phiên thực thi khi cần đối soát:
R.version.string
sessionInfo()
```

`restore()` có thể cài/gỡ/thay phiên bản package **trong project library** để khớp lockfile; nên đọc thay đổi dự kiến trước khi xác nhận, đặc biệt trên dự án đang có chỉnh sửa chưa lưu. Trong quy trình tự động đã kiểm soát, có thể cấu hình chế độ không hỏi, nhưng **không mặc định bỏ xác nhận cho môi trường chưa được đánh giá**.

**Giới hạn tái lập:** Hai máy có thể khác hệ điều hành, thư viện hệ thống, trình biên dịch, locale và phiên bản R. `renv` giúp quản lý package nhưng không cài lại bản R tương ứng hoặc đóng gói toàn bộ hệ điều hành. Với pipeline quan trọng, có thể cần thêm container, image môi trường hoặc tài liệu cấu hình hệ thống, cùng kiểm thử kết quả định lượng.

### 5.4. Khi muốn thêm hoặc nâng cấp package

Quy trình làm việc có kiểm soát:

```r
# Ví dụ bổ sung một package thực sự cần dùng:
renv::install("stringr")

# Chỉ khi mã có dùng stringr và đã kiểm tra:
renv::status()
renv::snapshot()
```

Với cập nhật package đã có, hãy thực hiện trên nhánh làm việc phù hợp, kiểm tra thay đổi phụ thuộc và chạy lại test. Chỉ commit lockfile mới **sau khi** xác minh code còn hoạt động. Khi kết quả so sánh kinh doanh thay đổi sau cập nhật, phải phân biệt **dữ liệu thay đổi** với **thay đổi thuật toán/API của package**.

`renv::snapshot()` ghi trạng thái **dự án hiện tại** vào lockfile; `renv::restore()` đưa thư viện dự án **về trạng thái lockfile**. Hai lệnh có hướng tác động khác nhau:

```text
Package đã cài/được dùng ── snapshot ──> renv.lock
renv.lock ──────────────── restore ──> project library
```

Không chạy `snapshot()` chỉ để “xóa cảnh báo” nếu không hiểu tại sao phụ thuộc thay đổi; tương tự không chạy `restore()` để thử may rủi khi dự án đang có package cần giữ lại mà lockfile chưa được cập nhật.

## 6. Ví dụ hoàn chỉnh: một script phân tích giao dịch có thể chạy lại

**Dữ liệu ở phần này hoàn toàn giả định**, không phải số liệu của một doanh nghiệp thực tế. Mục tiêu của ví dụ không phải xây mô hình thống kê phức tạp, mà là chứng minh một môi trường R đã được cấu hình đủ để chạy mã, tính số liệu đúng và xuất kết quả.

### 6.1. Dữ liệu đầu vào minh họa

| order_id | city | status | amount_vnd |
|---|---|---|---:|
| O101 | Hà Nội | completed | 450.000 |
| O102 | TP.HCM | cancelled | 200.000 |
| O103 | TP.HCM | completed | 300.000 |
| O104 | Hà Nội | completed | 600.000 |
| O105 | Đà Nẵng | pending | 500.000 |
| O106 | Đà Nẵng | completed | 150.000 |
| O107 | Hà Nội | refunded | 320.000 |
| O108 | TP.HCM | completed | 250.000 |

**Grain:** một dòng/`order_id`. Trong ví dụ, `completed` là trạng thái đã được xác nhận, còn `refunded` **không** tính là đơn hoàn tất đang có hiệu lực. `amount_vnd` là **giá trị danh nghĩa theo đơn**, không tự đồng nhất với doanh thu kế toán hoặc tiền thực nhận.

Kết quả kỳ vọng:

- Tổng **8 đơn**, trong đó **5 đơn `completed`**.
- Tổng giá trị danh nghĩa của các đơn `completed` là **1.750.000 VND**.
- Theo thành phố: **Hà Nội 2 đơn/1.050.000 VND**, **TP.HCM 2 đơn/550.000 VND**, **Đà Nẵng 1 đơn/150.000 VND**.

### 6.2. Tạo file `scripts/01_summary.R`

Sau khi đã khởi tạo project và cài các package ở mục 5, nội dung file script có thể là:

```r
# scripts/01_summary.R
# Chạy từ project root:
# Rscript scripts/01_summary.R

library(dplyr)
library(readr)
library(ggplot2)
library(here)

# Đặt neo gốc dự án theo đường dẫn script này.
here::i_am("scripts/01_summary.R")

# Dữ liệu minh họa: một dòng / order_id.
orders <- data.frame(
  order_id = sprintf("O%03d", 101:108),
  city = c(
    "Hà Nội", "TP.HCM", "TP.HCM", "Hà Nội",
    "Đà Nẵng", "Đà Nẵng", "Hà Nội", "TP.HCM"
  ),
  status = c(
    "completed", "cancelled", "completed", "completed",
    "pending", "completed", "refunded", "completed"
  ),
  amount_vnd = c(
    450000, 200000, 300000, 600000,
    500000, 150000, 320000, 250000
  ),
  stringsAsFactors = FALSE
)

# Kiểm tra dữ liệu nguồn trước khi tổng hợp.
stopifnot(nrow(orders) == 8L)
stopifnot(!anyNA(orders$order_id))
stopifnot(!anyDuplicated(orders$order_id))
stopifnot(!anyNA(orders$amount_vnd))
stopifnot(all(orders$amount_vnd >= 0))

completed <- orders |>
  filter(status == "completed")

by_city <- completed |>
  group_by(city) |>
  summarise(
    completed_orders = n(),
    completed_value_vnd = sum(amount_vnd),
    .groups = "drop"
  ) |>
  arrange(desc(completed_value_vnd))

print(by_city)

# Đối soát với kết quả dự kiến của bộ dữ liệu giả định.
stopifnot(nrow(completed) == 5L)
stopifnot(sum(by_city$completed_orders) == 5L)
stopifnot(
  isTRUE(all.equal(
    sum(by_city$completed_value_vnd),
    1_750_000
  ))
)

# Lưu đầu ra ở vị trí thuộc dự án.
dir.create(
  here::here("outputs"),
  recursive = TRUE,
  showWarnings = FALSE
)
readr::write_csv(
  by_city,
  here::here("outputs", "completed_by_city.csv")
)

# Biểu đồ đơn giản để kiểm tra khả năng vẽ và xuất file.
chart <- ggplot(
  by_city,
  aes(x = reorder(city, completed_value_vnd),
      y = completed_value_vnd)
) +
  geom_col() +
  coord_flip() +
  labs(
    title = "Giá trị đơn hoàn tất theo thành phố (minh họa)",
    x = "Thành phố",
    y = "Giá trị danh nghĩa (VND)"
  )

ggsave(
  filename = here::here("outputs", "completed_by_city.png"),
  plot = chart,
  width = 7,
  height = 4,
  dpi = 150
)

cat("Đã đối soát: 5 đơn completed, 1.750.000 VND.\n")
```

Lệnh `|>` là **pipe của base R** trong các phiên bản R hiện đại; khác với `%>%` từ một số package. Nếu dự án phải chạy trên bản R quá cũ không hỗ trợ `|>`, cần nâng phiên bản R hoặc chọn cú pháp tương thích rồi ghi rõ ràng buộc môi trường.

**Lưu ý về khóa:** `sprintf("O%03d", 101:108)` sinh đúng các ID O101–O108 theo thứ tự bảng. Trong tập dữ liệu thật, phải kiểm tra `order_id` duy nhất theo grain dự kiến; không lấy số dòng sau phép JOIN làm số đơn nếu một đơn có nhiều dòng hàng.

### 6.3. Chạy script và xác minh đầu ra

Tại thư mục gốc dự án, trong terminal:

```sh
Rscript scripts/01_summary.R
```

Trong RStudio, có thể mở file rồi **Source** hoặc chạy toàn bộ script trong một phiên sạch. Với bài thực hành này, đầu ra kỳ vọng là:

```text
Hà Nội   : 2 đơn completed, 1.050.000 VND
TP.HCM   : 2 đơn completed,   550.000 VND
Đà Nẵng  : 1 đơn completed,   150.000 VND
Tổng     : 5 đơn completed, 1.750.000 VND
```

Script còn tạo `outputs/completed_by_city.csv` và `outputs/completed_by_city.png`. Việc có ảnh biểu đồ chỉ kiểm tra **khả năng trực quan hóa và xuất file**, không tự chứng minh logic phân tích đúng; các câu `stopifnot()` kiểm tra số liệu giả định đã chốt.

Nếu `ggsave()` lỗi do thiết bị đồ họa hoặc thư viện hệ thống, cần kiểm tra thông báo cụ thể, không tự kết luận lỗi nằm ở `dplyr` hay dữ liệu. Ngược lại, nếu kiểm tra tổng tiền thất bại thì phải điều tra **logic lọc/trạng thái/dữ liệu đầu vào**, không chỉ sửa số trong câu `stopifnot()` để cho chạy qua.

### 6.4. Với dữ liệu CSV thật, chuyển đầu vào thành file được kiểm soát

Khi nguồn dữ liệu được cấp dưới dạng `data/raw/orders.csv` với bốn cột `order_id,city,status,amount_vnd`, có thể thay phần tạo dữ liệu bằng:

```r
input_path <- here::here("data", "raw", "orders.csv")
stopifnot(file.exists(input_path))

orders <- readr::read_csv(
  file = input_path,
  col_types = readr::cols(
    order_id = readr::col_character(),
    city = readr::col_character(),
    status = readr::col_character(),
    amount_vnd = readr::col_double()
  ),
  locale = readr::locale(encoding = "UTF-8"),
  show_col_types = FALSE
)

stopifnot(!anyDuplicated(orders$order_id))
stopifnot(!anyNA(orders$order_id))
```

**Cần thay kết quả `stopifnot()` theo số liệu thật**, không áp đặt 5 đơn hay 1.750.000 VND vào mọi tháng. Nếu tệp dùng dấu thập phân khác, đơn vị tiền khác hoặc ký tự nguồn không phải UTF-8, cần khai báo đúng cấu trúc và kiểm tra lỗi parse. Đừng sửa âm thầm dữ liệu nguồn để vượt qua phép kiểm tra.

## 7. Quản lý đường dẫn, ngôn ngữ, múi giờ và yếu tố ngẫu nhiên

### 7.1. Đường dẫn: chạy lại không phụ thuộc tên người dùng

```r
# Sau khi thư mục dự án được xác định đúng:
here::here()
here::here("data", "raw", "orders.csv")
here::here("outputs", "completed_by_city.csv")

# Có thể dùng file.path() với các thành phần đường dẫn:
file.path("data", "raw", "orders.csv")
```

`file.path()` ghép đường dẫn tương thích hệ điều hành, nhưng **đường dẫn tương đối vẫn được hiểu từ thư mục làm việc hiện tại**. `here::here()` giúp neo vào project root khi dự án được thiết lập đúng. Để tăng độ rõ ràng trong script, `here::i_am("scripts/01_summary.R")` cho biết vị trí file mã so với gốc dự án.

### 7.2. Dữ liệu văn bản và locale

Dữ liệu thực có thể chứa tên thành phố, tên sản phẩm hoặc mô tả tiếng Việt. Khi trao đổi CSV giữa nhiều hệ điều hành, nên thống nhất **UTF-8**, quy tắc dấu phân cách, ký tự thập phân và cách biểu diễn dữ liệu thiếu.

Không suy luận rằng một CSV đọc được **không báo lỗi** là đúng: vẫn phải so số dòng, số cột, mã định danh, giá trị thiếu và phân phối giá trị. Nếu số tiền bị đọc thành ký tự hoặc một giá trị 1.500.000 được hiểu sai vì dấu phân cách, KPI sẽ bị ảnh hưởng.

### 7.3. Múi giờ

Nếu KPI dựa trên ngày hoàn tất đơn, cần thống nhất **instant của sự kiện** và **múi giờ kinh doanh**. Một ví dụ đơn giản:

```r
utc_time <- as.POSIXct(
  "2026-11-30 17:05:00",
  tz = "UTC"
)

format(
  utc_time,
  tz = "Asia/Ho_Chi_Minh",
  format = "%Y-%m-%d %H:%M:%S %Z"
)
# Giờ Việt Nam tương ứng: 2026-12-01 00:05:00
```

Một sự kiện lúc 17:05 UTC ngày 30/11 thuộc **ngày 01/12 tại Việt Nam**. Không nhóm theo ngày UTC khi nghiệp vụ yêu cầu ngày Việt Nam. Việc cài `renv` **không tự sửa** sai sót về định nghĩa event time, ingestion time hoặc múi giờ.

### 7.4. Ngẫu nhiên và kiểm định giả thuyết

Nếu phân tích có lấy mẫu ngẫu nhiên, mô phỏng, chia tập huấn luyện/kiểm thử hoặc bootstrap, ghi và cố định seed **ở vị trí có chủ ý**:

```r
set.seed(2026)
sample(1:10, size = 4)
```

Seed giúp các lần chạy với **cùng thuật toán, cùng phiên bản R và điều kiện tương đương** tạo lại chuỗi ngẫu nhiên. Không nên hứa rằng mọi máy hoặc mọi phiên bản R sẽ luôn cho cùng kết quả từng bit, nhất là khi phép tính song song hoặc hệ thống thư viện số học khác nhau.

## 8. Quy trình phát triển và bàn giao một dự án R

### 8.1. Tạo — chạy — kiểm tra — khóa

```mermaid
flowchart TD
    A["Định nghĩa câu hỏi kinh doanh và KPI"] --> B["Tạo R project + cấu trúc thư mục"]
    B --> C["Khởi tạo renv, cài package cần thiết"]
    C --> D["Viết script và xác minh dữ liệu đầu vào"]
    D --> E["Chạy trong phiên R sạch; kiểm tra output"]
    E --> F["renv::snapshot + commit mã/lockfile"]
    F --> G["Máy khác: restore + chạy lại + đối soát"]
    G --> H["Báo cáo kết quả, giả định, giới hạn"]
```

Một lần chạy thành công trên máy tác giả mới chứng minh **máy đó có thể chạy**. Để gọi là có thể bàn giao, đồng nghiệp cần có cách thiết lập môi trường hợp lệ, lấy dữ liệu đúng và tạo ra kết quả nằm trong phạm vi sai số cho phép.

### 8.2. Nội dung README nên có

| Mục | Thông tin tối thiểu |
|---|---|
| Câu hỏi kinh doanh | KPI nào được tính, đơn vị quan sát và kỳ phân tích. |
| Điều kiện chạy | Phiên bản R đã kiểm tra, IDE tùy chọn, phụ thuộc hệ thống đặc biệt. |
| Cài package | Dự án dùng renv, cách `restore()`, repository hợp lệ. |
| Dữ liệu | Schema, nguồn, quyền truy cập, encoding, thời gian trích xuất, nơi đặt tệp. |
| Thứ tự script | File bắt đầu, các file phụ trợ, tham số, lệnh chạy. |
| Kết quả kỳ vọng | Tên file đầu ra, đối soát số đếm/tổng hoặc test. |
| Giới hạn | Quy tắc trạng thái, loại giao dịch chưa tính, múi giờ, dữ liệu đến muộn. |
| Bảo mật | Không commit khóa truy cập, dữ liệu cá nhân hoặc thông tin bí mật. |

### 8.3. Vấn đề thông tin xác thực

Nếu script kết nối database hoặc API, **không ghi mật khẩu và token vào script, README hay Git**. Có thể dùng biến môi trường cấu hình ở máy chạy hoặc secret manager của tổ chức; kiểm tra biến cần thiết mà không in giá trị bí mật vào log.

Ví dụ về cách đọc một biến môi trường **không nhúng credential vào mã**:

```r
db_host <- Sys.getenv("ANALYTICS_DB_HOST", unset = "")
if (!nzchar(db_host)) {
  message("Chưa cấu hình ANALYTICS_DB_HOST theo hướng dẫn dự án.")
}

# Không print mật khẩu, API token hoặc chuỗi kết nối nhạy cảm.
```

Tệp `.Renviron` cá nhân chứa bí mật phải được bảo vệ và **không commit**. Ở môi trường production, ưu tiên cơ chế secret manager/credential store được tổ chức cho phép.

## 9. Lỗi phổ biến khi chuẩn bị môi trường R

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra/khắc phục |
|---|---|---|
| RStudio mở được nhưng không chạy R | Chưa cài runtime R hoặc IDE trỏ sai bản R. | Kiểm tra R từ terminal và cấu hình runtime của IDE. |
| `Rscript` không được nhận diện | Chưa có PATH đến thư mục chứa `Rscript`. | Kiểm tra nơi cài R và cấu hình hệ điều hành. |
| `there is no package called ...` | Package chưa được cài vào thư viện mà phiên R đang dùng. | Kiểm tra `.libPaths()`, kích hoạt renv, `renv::restore()`. |
| `could not find function "filter"` | Chưa nạp package hoặc gọi nhầm namespace. | `library(dplyr)` hoặc `dplyr::filter()`. |
| `filter()` ra kết quả khác kỳ vọng | Có nhiều package cùng tên hàm, hoặc lọc sai điều kiện. | Dùng namespace rõ ràng, kiểm tra dữ liệu và phép lọc. |
| Package cài không thành công vì biên dịch | Thiếu công cụ build, thư viện hệ thống hoặc bản R phù hợp. | Đọc lỗi cài đặt; cài phụ thuộc hệ thống theo hướng dẫn được phép. |
| `renv::status()` báo lệch lockfile | Mã, thư viện dự án và lockfile chưa đồng bộ. | Xem nguyên nhân; `snapshot` khi đã kiểm tra cập nhật, `restore` khi muốn quay về lockfile. |
| Code chỉ chạy khi bấm lẻ từng dòng trong IDE | Phụ thuộc biến được tạo thủ công ở Console hoặc thứ tự chạy ngầm. | Chạy script trong **phiên sạch**, khai báo mọi đầu vào. |
| `cannot open file` | Đường dẫn phụ thuộc thư mục hiện hành hoặc thiếu quyền. | Xem `getwd()`, `here::here()`, `file.exists()`, quyền truy cập. |
| Chữ tiếng Việt bị lỗi mã hóa | Encoding nguồn/CSV khác với encoding khai báo. | Thống nhất UTF-8 và kiểm tra locale khi đọc. |
| Ngày báo cáo lệch một ngày | Quy đổi UTC ↔ múi giờ nghiệp vụ sai. | Lưu instant đúng và chuyển múi giờ trước khi nhóm ngày. |
| Khóa truy cập vô tình xuất hiện trong repo | Ghi bí mật vào script hoặc tệp đã commit. | Dùng secret manager, sửa quy trình chia sẻ và xử lý lộ lọt theo quy định. |
| Package đã khóa nhưng kết quả chưa tái lập | R, thư viện hệ thống, dữ liệu, thời điểm chốt hoặc seed khác nhau. | So `sessionInfo()`, dữ liệu đầu vào, hệ thống, tham số và output. |

## 10. Bài tập thực hành

### Bài 1 — Phân biệt R và IDE

Một đồng nghiệp nói: “Máy tôi đã cài RStudio rồi, vậy chắc chắn script R chạy được”. Phát biểu này có đúng không? Cần kiểm tra thêm những gì để chạy một dự án R có `renv.lock`?

### Bài 2 — Cài và nạp package

Hãy giải thích sự khác nhau giữa:

```r
install.packages("dplyr")
library(dplyr)
dplyr::filter
```

Nếu một script dùng `dplyr::filter(orders, status == "completed")`, có nhất thiết phải gọi `library(dplyr)` trong cùng phiên R không?

### Bài 3 — Chạy lại kết quả trên máy khác

Một bạn sao chép riêng file `scripts/01_summary.R` sang máy mới nhưng quên `renv.lock`, `.Rprofile` và thư mục cấu hình renv. Máy bạn đó vẫn có cài `dplyr`. Có thể coi dự án đã tái lập đúng môi trường không? Giải thích.

### Bài 4 — Tính kết quả đơn hoàn tất

Từ tám đơn minh họa ở mục 6, hãy tính số đơn `completed` và tổng giá trị theo từng thành phố. Vì sao không tính O107 vào tổng `completed`, dù đơn có giá trị 320.000 VND?

### Bài 5 — Xác minh đầu ra trong R

Hãy viết một câu `stopifnot()` kiểm tra số đơn hoàn tất bằng 5, và một câu khác kiểm tra tổng giá trị bằng 1.750.000 VND. Nếu không đạt, nên kiểm tra dữ liệu và quy tắc nào trước khi sửa điều kiện kiểm tra?

### Bài 6 — Nâng cấp package

Một đồng nghiệp muốn nâng phiên bản `dplyr` của dự án vì có tính năng mới. Hãy nêu thứ tự thao tác hợp lý để thay đổi này được quản lý bằng `renv` và không âm thầm làm lệch báo cáo đã xuất bản.

### Bài 7 — Đường dẫn và bảo mật

Script dùng `read.csv("C:/Users/An/Desktop/orders.csv")`, còn token truy cập database được ghi thẳng trong mã. Hãy chỉ ra hai rủi ro và đề xuất cách tổ chức đường dẫn/credential khi bàn giao.

### Bài 8 — Múi giờ

Một giao dịch có thời điểm `2026-11-30 17:05:00 UTC`. Báo cáo được nhóm theo ngày giờ Việt Nam. Giao dịch thuộc ngày nào, và thao tác R nào giúp hiển thị đúng ngày này?

<details>
<summary>Gợi ý tự đối chiếu</summary>

**Bài 1.** Chưa chắc đúng: cần có **R runtime** tương thích, không chỉ IDE. Kiểm tra `R.version.string`, `sessionInfo()`, project root, khả năng kích hoạt renv, `renv.lock`, phụ thuộc hệ thống và quyền truy cập dữ liệu.

**Bài 2.** `install.packages()` là **cài** package; `library()` là **nạp** package vào phiên; `dplyr::filter` là **tham chiếu rõ hàm** từ namespace. Có thể dùng `dplyr::filter(...)` mà không cần `library(dplyr)`, miễn package đã được cài và nạp namespace được.

**Bài 3.** **Chưa đủ**. Có `dplyr` trên máy mới không chứng minh cùng phiên bản package và các phụ thuộc. Cần chuyển cả mã, lockfile và các file cấu hình kích hoạt renv phù hợp, sau đó `renv::restore()`, `renv::status()`, chạy lại script và kiểm tra số liệu.

**Bài 4.** Có **5 đơn completed** với tổng **1.750.000 VND**. Hà Nội **2 đơn/1.050.000 VND**; TP.HCM **2 đơn/550.000 VND**; Đà Nẵng **1 đơn/150.000 VND**. O107 có `status = "refunded"`, nên không thuộc nhóm `completed` theo định nghĩa ví dụ.

**Bài 5.** Ví dụ `stopifnot(nrow(completed) == 5L)` và `stopifnot(isTRUE(all.equal(sum(by_city$completed_value_vnd), 1_750_000)))`. Nếu sai, kiểm tra grain, trạng thái đơn, cột số tiền, dữ liệu thiếu/trùng, đơn vị tiền và logic nhóm trước khi sửa số kỳ vọng.

**Bài 6.** Trao đổi tác động và lý do; tạo nhánh thay đổi; cập nhật package trong **project library** bằng quy trình renv, xem phụ thuộc bị ảnh hưởng; chạy lại script/test, so các chỉ số; khi đã duyệt thì `renv::snapshot()` và commit cả mã/lockfile. Người khác dùng `renv::restore()` để nhận môi trường đã chốt.

**Bài 7.** Đường dẫn tuyệt đối chỉ đúng trên máy An; token trong mã có thể bị lộ và khó luân chuyển an toàn. Dùng `here::here("data", "raw", "orders.csv")` hoặc đường dẫn cấu hình theo project root; đặt token trong secret manager/biến môi trường do tổ chức quản lý, không commit.

**Bài 8.** `17:05 UTC + 7 giờ = 00:05 ngày 01/12/2026` tại Việt Nam. Có thể parse thành instant bằng `as.POSIXct(..., tz = "UTC")` rồi dùng `format(x, tz = "Asia/Ho_Chi_Minh", ...)` để hiển thị giờ/ngày địa phương.

</details>

## Checklist trước khi bàn giao dự án

- [ ] Đã ghi **câu hỏi kinh doanh**, đơn vị quan sát, KPI, kỳ phân tích và giới hạn.
- [ ] R chạy được; phiên bản R và phụ thuộc hệ thống quan trọng đã được ghi nhận.
- [ ] Các đường dẫn dựa trên project root, không phụ thuộc tên người dùng hoặc ổ đĩa cá nhân.
- [ ] Package sử dụng được khai báo trong mã; `renv.lock` đã được tạo/cập nhật có chủ đích.
- [ ] Đã kiểm tra `renv::status()` và khả năng `restore()` theo quy trình dự án.
- [ ] Không commit bí mật, dữ liệu nhạy cảm hoặc cache không cần thiết.
- [ ] Script chạy lại từ một phiên sạch, không cần biến bí mật có sẵn trên Console.
- [ ] Có kiểm tra số dòng, khóa, trạng thái, tiền và kết quả đầu ra ở các bước trọng yếu.
- [ ] Thống nhất mã hóa chữ, múi giờ, seed và thời điểm chốt dữ liệu nếu ảnh hưởng kết quả.
- [ ] README đủ rõ để đồng nghiệp phục hồi môi trường, lấy dữ liệu đúng và đối soát đầu ra.

## Ghi nhớ

**Môi trường R không chỉ là RStudio và vài package đã cài.** Một dự án phân tích đáng tin cần có **R runtime phù hợp, cấu trúc file rõ, đường dẫn tái lập, phụ thuộc được quản lý bằng renv, nguồn dữ liệu có kiểm soát, script chạy độc lập và các phép kiểm chứng kết quả**. Dùng `renv::snapshot()` để ghi trạng thái package đã xác minh; dùng `renv::restore()` để phục hồi theo lockfile trên môi trường mới. Khi các nền tảng này ổn định, việc khám phá dữ liệu, kiểm định giả thuyết, phân khúc và dự báo bằng R mới có cơ sở để tạo khuyến nghị kinh doanh đáng tin.
