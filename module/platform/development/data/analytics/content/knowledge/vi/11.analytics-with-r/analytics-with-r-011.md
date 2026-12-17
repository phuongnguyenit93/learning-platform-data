# Tạo báo cáo có mã, kết quả và diễn giải bằng Quarto hoặc R Markdown

Một nhóm vận hành nhận báo cáo: “Tỷ lệ yêu cầu thuê được xác nhận trong 24 giờ đạt 66,67%”. Người quản lý muốn biết số liệu thuộc kỳ nào, đã loại dữ liệu test chưa, người tạo yêu cầu ngày cuối có đủ 24 giờ để được đánh giá không, vì sao khu vực Bắc thấp hơn Nam và liệu đồng nghiệp có thể tái tạo bảng kết quả hay không. Một ảnh chụp biểu đồ hoặc tệp trình chiếu tách rời mã nguồn không đủ để trả lời những câu hỏi này.

**Quarto** và **R Markdown** cho phép đặt **mã R, bảng và đồ thị do mã sinh ra, cùng phần diễn giải bằng ngôn ngữ kinh doanh** trong một tài liệu nguồn. Khi tài liệu được dựng (*render*), công cụ chạy các khối mã và tạo báo cáo HTML, PDF hoặc Word tùy cấu hình và các phần mềm đã cài. Nhờ vậy, người đọc nhìn thấy không chỉ con số mà còn câu hỏi, phương pháp, phạm vi, giả định và mức độ chắc chắn của kết luận.

Trong **DATA_ANALYTICS**, báo cáo tái lập là bước nối giữa việc biến câu hỏi kinh doanh thành kế hoạch phân tích và việc dùng R hoặc Python để khám phá dữ liệu, phân khúc, kiểm định giả thuyết, phân tích thử nghiệm hay dự báo. Báo cáo tốt phải giúp người ra quyết định **hiểu đúng bằng chứng** và giúp đồng nghiệp **kiểm tra được cách tạo bằng chứng đó**.

Sau bài học, người học có thể:

- Phân biệt vai trò của **tệp nguồn**, **đoạn mã**, **đối tượng kết quả**, **diễn giải** và **tệp báo cáo đã render**.
- Chọn Quarto hoặc R Markdown theo môi trường và nhu cầu xuất bản; hiểu điều kiện tiên quyết để render.
- Tạo một tệp **.qmd** chứa YAML, chunk R, bảng KPI, biểu đồ và kết luận nhất quán với dữ liệu.
- Chuyển cấu trúc tương đương sang **.Rmd** và nắm được các điểm khác nhau về YAML, chunk và lệnh dựng.
- Ghi rõ dữ liệu đầu vào, kỳ phân tích, thời điểm chốt, kiểm tra chất lượng, phiên bản công cụ và giới hạn diễn giải.
- Biết cách bàn giao tệp nguồn lẫn kết quả đã dựng, quản lý quyền truy cập và tránh công bố dữ liệu ngoài phạm vi.

## 1. Một báo cáo phân tích có thể kiểm chứng cần những gì?

Một báo cáo tốt trả lời **năm câu hỏi**:

| Câu hỏi | Thành phần trong báo cáo | Giá trị với người nhận |
| --- | --- | --- |
| **Vì sao phân tích?** | Vấn đề và quyết định cần hỗ trợ | Người đọc biết kết luận dùng vào việc gì |
| **Đo điều gì?** | KPI, tử số, mẫu số, quần thể và kỳ | Tránh so sánh những chỉ số khác định nghĩa |
| **Tính bằng cách nào?** | Nguồn, mã xử lý, điều kiện lọc, phép tổng hợp và kiểm tra | Người được cấp quyền có thể đối soát |
| **Thấy điều gì?** | Bảng, biểu đồ, số quan sát, chênh lệch theo nhóm | Giúp hiểu kết quả thay vì chỉ nhìn một số tổng |
| **Có thể kết luận gì?** | Diễn giải, giới hạn, khuyến nghị có điều kiện | Tránh nhầm tương quan với tác động nhân quả |

Báo cáo nên tách rõ:

1. **Mã nguồn phân tích**: tạo biến, xử lý dữ liệu, tính toán và vẽ biểu đồ.
2. **Đầu ra có thể nhìn thấy**: số liệu, bảng, biểu đồ và đôi khi log kiểm tra phù hợp.
3. **Diễn giải**: câu văn giải thích kết quả, giả thuyết, độ bất định và ý nghĩa đối với quyết định.

Việc đưa mã vào cùng tài liệu không tự động làm mã đúng. Người viết vẫn phải xác minh **đơn vị phân tích, độ bao phủ nguồn, kiểu dữ liệu, phương pháp thống kê và giả định**. Công cụ báo cáo giúp tái hiện quy trình; chất lượng học thuật phụ thuộc vào quy trình đó.

## 2. So sánh Quarto và R Markdown

| Tiêu chí | Quarto | R Markdown |
| --- | --- | --- |
| Tệp nguồn thường dùng | **.qmd** | **.Rmd** |
| Phần đầu | YAML metadata | YAML metadata |
| Khối mã R | Các chunk R theo cú pháp knitr | Các chunk R theo cú pháp knitr |
| Ngôn ngữ có thể sử dụng | Hỗ trợ nhiều engine/ngôn ngữ theo cấu hình | Chủ yếu hệ sinh thái R Markdown/knitr, có các engine khác khi cấu hình |
| Cách dựng thường gặp | Lệnh **quarto render** hoặc nút Render trong IDE | **rmarkdown::render()** hoặc nút Knit trong IDE |
| Thiết lập đầu ra HTML | YAML **format: html** | YAML **output: html_document** |
| Mở rộng tài liệu | Báo cáo, sách, website, slide và nhiều định dạng tùy cấu hình | Báo cáo, tài liệu và nhiều định dạng qua hệ sinh thái R Markdown |
| Khả năng tái lập | Phụ thuộc mã, snapshot, thư viện và môi trường | Phụ thuộc các yếu tố tương tự |

**Hai công cụ đều có thể tạo báo cáo phân tích tốt.** Chọn công cụ mà đội ngũ có thể cài đặt, kiểm tra phiên bản, render trong môi trường được phép và bảo trì. Nếu dự án đã có các tệp .Rmd ổn định, không nhất thiết phải chuyển sang Quarto chỉ để đổi công cụ. Ngược lại, nếu cần hệ thống tài liệu nhiều định dạng hoặc phối hợp nhiều ngôn ngữ, Quarto là một lựa chọn đáng xem xét.

### Điều kiện để chạy mã R trong tài liệu

- Có **R** và các gói được báo cáo sử dụng.
- Với Quarto: có **Quarto CLI** hoặc môi trường tích hợp hỗ trợ; để thực thi chunk R với knitr cần các gói R liên quan như **knitr**.
- Với R Markdown: có gói **rmarkdown** và **knitr**; việc render thường cần công cụ chuyển đổi như Pandoc theo cấu hình môi trường.
- Nếu xuất **PDF**, thường cần hệ thống LaTeX hoặc phương thức tạo PDF tương ứng; việc render HTML không mặc nhiên yêu cầu LaTeX.
- Quyền đọc nguồn dữ liệu và quyền ghi thư mục đầu ra phải được cấp hợp lệ.

Các lệnh và ví dụ trong bài là **mẫu hướng dẫn**, không phải kết quả chạy trực tiếp trên hệ thống của người học.

## 3. Bắt đầu từ metric contract trước khi làm đẹp báo cáo

Bài học dùng KPI giả định: **tỷ lệ yêu cầu thuê hợp lệ được xác nhận trong không quá 24 giờ**.

| Thành phần | Quy tắc minh họa |
| --- | --- |
| Đơn vị | Một **request_id** duy nhất |
| Cohort | Tạo từ 01/05/2027 00:00 đến trước 09/05/2027 00:00 giờ Việt Nam |
| Đủ điều kiện | Yêu cầu không phải test |
| Đủ thời gian quan sát | **created_at + 24 giờ ≤ as_of_at** |
| Mốc chốt | 09/05/2027 12:00 giờ Việt Nam |
| Tử số | Yêu cầu hợp lệ có xác nhận từ lúc tạo đến không quá 24 giờ sau tạo |
| Mẫu số | Yêu cầu hợp lệ trong cohort đã đủ thời gian theo dõi |
| Phân khúc | **region** tại thời điểm tạo yêu cầu |
| Cách tính | **100 × numerator / denominator** |
| Giới hạn nguồn | Giả định lịch sử xác nhận đầy đủ tại thời điểm chốt cho cohort trưởng thành |

Công thức:

\[
\text{Tỷ lệ xác nhận 24 giờ}
= \frac{\text{Số yêu cầu xác nhận đúng hạn}}{\text{Số yêu cầu hợp lệ đủ thời gian quan sát}}\times100\%.
\]

Một sự kiện xác nhận nằm sau 24 giờ có thể vẫn là **xác nhận thành công về mặt nghiệp vụ**, nhưng **không được tính vào tử số của KPI đúng hạn**. Một yêu cầu chưa hết 24 giờ không được coi là thất bại rồi đưa vào mẫu số hoàn chỉnh.

### Đối với quyết định kinh doanh

Người đọc muốn biết tỷ lệ giữa hai vùng có khác không để ưu tiên tìm hiểu quy trình. Nhưng nếu không có thử nghiệm, kiểm soát các yếu tố gây nhiễu hoặc thiết kế suy luận nhân quả phù hợp, báo cáo chỉ nên nói **các vùng có tỷ lệ quan sát khác nhau**, không nói **vùng địa lý gây ra sự khác biệt**.

Bản báo cáo cần hiện cả **mẫu số** vì tỷ lệ 80% trên 5 yêu cầu có độ bất định khác đáng kể với 80% trên 5.000 yêu cầu.

## 4. Dữ liệu thực hành giả định và phép tính mong đợi

Tạo một tập **12 yêu cầu thuê giả định** có ID, khu vực, thời điểm tạo/xác nhận và cờ test. Tất cả timestamp được hiểu theo múi giờ **Asia/Ho_Chi_Minh (UTC+07)**.

| ID | Khu vực | Tạo | Xác nhận | Test? | Ghi chú |
| --- | --- | --- | --- | --- | --- |
| r01 | Bắc | 01/05 09:00 | 01/05 11:00 | Không | Đúng hạn |
| r02 | Bắc | 02/05 09:00 | Không có | Không | Không thấy xác nhận |
| r03 | Bắc | 02/05 10:00 | 03/05 12:00 | Không | Trễ 26 giờ |
| r04 | Bắc | 03/05 10:00 | 03/05 12:00 | Không | Đúng hạn |
| r05 | Bắc | 04/05 08:00 | 04/05 09:00 | **Có** | Loại test |
| r06 | Bắc | 09/05 06:00 | 09/05 07:00 | Không | Ngoài cohort |
| r07 | Nam | 04/05 12:00 | 05/05 12:00 | Không | Đúng mốc 24 giờ |
| r08 | Nam | 05/05 11:00 | Không có | Không | Không thấy xác nhận |
| r09 | Nam | 06/05 08:00 | 06/05 14:00 | Không | Đúng hạn |
| r10 | Nam | 08/05 18:00 | 08/05 20:00 | Không | Chưa đủ 24 giờ khi chốt |
| r11 | Nam | 07/05 09:00 | 07/05 10:00 | Không | Đúng hạn |
| r12 | Bắc | 07/05 13:00 | 08/05 01:00 | Không | Đúng hạn |

Diễn giải từng bước:

1. Nguồn có **12 ID** khác nhau; một dòng mỗi yêu cầu.
2. Có **11 yêu cầu trong cohort**; r06 nằm ngoài.
3. Có **1 yêu cầu test** cần loại: r05; còn **10 yêu cầu hợp lệ**.
4. Có **1 yêu cầu chưa đủ 24 giờ tại mốc chốt**: r10; mẫu số còn **9**.
5. Tử số gồm r01, r04, r07, r09, r11, r12: **6 yêu cầu**.
6. Vùng Bắc: **3/5 = 60,00%**; vùng Nam: **3/4 = 75,00%**.
7. Toàn bộ: **6/9 ≈ 66,67%**.

| Vùng | Mẫu số | Tử số | Tỷ lệ |
| --- | ---: | ---: | ---: |
| Bắc | 5 | 3 | 60,00% |
| Nam | 4 | 3 | 75,00% |
| **Tổng** | **9** | **6** | **66,67%** |

Tỷ lệ tổng **không** bằng trung bình đơn giản của 60% và 75% (= 67,5%), bởi hai nhóm có mẫu số khác nhau. Phải cộng tử số và mẫu số trước khi tính tỷ lệ toàn bộ.

**Đây là dữ liệu học tập**, không phải thông tin từ bất kỳ hệ thống cho thuê cụ thể nào. Các phép kiểm tra nguồn và tác động đến chính sách trong môi trường thật còn cần được xác minh riêng.

## 5. Bố cục thư mục và các tệp cần bàn giao

Ví dụ cấu trúc một dự án nhỏ:

~~~text
rental-kpi-report/
  report.qmd
  README.md
  renv.lock
  data/
    toy_requests.csv            # chỉ dữ liệu giả định/được phép
  outputs/
    report.html
~~~

Đây là **cấu trúc tham khảo**, không phải yêu cầu phải tạo đủ các tệp khi đọc bài học. Có thể bắt đầu bằng một tệp **report.qmd** tự tạo dữ liệu minh họa; khi triển khai thực tế, dùng snapshot được quản lý và thay thế phần tạo dữ liệu.

Vai trò:

- **report.qmd:** Chứa metadata, mã và diễn giải.
- **README.md:** Giải thích mục tiêu, cách render, tham số và nguồn liên hệ.
- **renv.lock:** Nếu dự án dùng **renv**, ghi phiên bản các gói R để khôi phục môi trường phù hợp.
- **data/:** Chỉ chứa dữ liệu được phép lưu. Không đưa dữ liệu cá nhân vào kho Git chỉ vì cần tái lập.
- **outputs/:** Chứa đầu ra đã render, được kiểm tra và phân quyền theo phạm vi phát hành.

Để đồng nghiệp dựng lại, nên cung cấp cả **tệp nguồn** và **tệp đầu ra đã xem xét**. Một bản HTML đơn độc không đủ cho người được phép kiểm tra toàn bộ quy trình; một tệp .qmd đơn độc có thể không cho người quyết định xem kết quả nếu thiếu môi trường thực thi.


## 6. Cấu tạo tệp Quarto: YAML, Markdown, chunk và inline R

Một tài liệu Quarto chạy R với knitr thường gồm bốn thành phần:

**1. YAML ở đầu tệp:** Đặt tiêu đề, định dạng xuất, mục lục, cách hiển thị mã và cấu hình thực thi.

~~~yaml
---
title: "Tỷ lệ xác nhận yêu cầu thuê trong 24 giờ"
lang: vi
format:
  html:
    toc: true
    number-sections: true
execute:
  echo: true
  warning: true
  message: false
---
~~~

- **format: html** chọn đầu ra HTML. Có thể đổi hoặc bổ sung định dạng khi cần và đã cài phụ thuộc tương ứng.
- **echo: true** cho phép người xem thấy mã trong báo cáo, phù hợp tài liệu kiểm chứng. Với báo cáo điều hành, có thể ẩn mã **ở bản công bố**, nhưng vẫn giữ trong nguồn .qmd được quản lý.
- **warning: true** giúp cảnh báo thực thi không bị giấu vô tình. Dự án cần xử lý các cảnh báo quan trọng, không dùng cấu hình tắt cảnh báo để coi là thành công.

**2. Markdown:** Viết tiêu đề, bảng, giải thích phương pháp, giả định và khuyến nghị. Văn bản này không phụ thuộc vào việc chạy R.

**3. Chunk R:** Ví dụ:

~~~text
```{r}
#| label: sample-count
n <- 9L
print(n)
```
~~~

Trong Quarto, các dòng **#|** ở đầu chunk là tùy chọn thực thi/trình bày, chẳng hạn **label**, **fig-cap**, **fig-alt**, **echo**.

**4. Biểu thức R nội tuyến:** Giá trị từ mã R có thể được chèn vào câu bằng biểu thức như **`r round(6/9*100, 2)`**. Khi render bằng engine knitr, kết quả nằm ngay trong đoạn văn. Với chỉ số được dùng nhiều nơi, nên **tính một lần** rồi tham chiếu đến đối tượng kết quả, tránh nhập lại các con số bằng tay.

Trong HTML đã dựng, phần trăm và biểu đồ phải khớp với bảng được tạo từ cùng bộ dữ liệu. Không nên chèn ảnh chụp một KPI kỳ trước trong khi phần văn bản lấy dữ liệu kỳ mới.

## 7. Ví dụ tệp report.qmd tự chứa từ đầu đến cuối

Bên dưới là **nội dung hoàn chỉnh** của một tệp **report.qmd minh họa**. Người học có thể lưu nguyên nội dung từ dòng YAML đầu đến câu kết sau cùng để thực hành trên máy đã cài R, knitr và Quarto. Tệp tự tạo dữ liệu giả định, không đọc dữ liệu cá nhân.

**Lưu ý:** Đoạn dưới được trình bày như **mã nguồn của một tệp .qmd**, không phải nội dung của bài học Markdown đang đọc. Những khối ```{r} bên trong là chunk mà Quarto sẽ thực thi khi dựng tệp .qmd riêng.

~~~~markdown
---
title: "Phân tích tỷ lệ xác nhận yêu cầu thuê trong 24 giờ"
subtitle: "Báo cáo minh họa với dữ liệu giả định"
lang: vi
date: "2027-05-09"
format:
  html:
    toc: true
    number-sections: true
execute:
  echo: true
  warning: true
  message: false
---

## Câu hỏi và định nghĩa KPI

Mục tiêu là mô tả tỷ lệ yêu cầu hợp lệ được xác nhận trong
**không quá 24 giờ**, theo vùng tạo yêu cầu. Mẫu số gồm các
yêu cầu trong cohort 01–08/05/2027 (giờ Việt Nam), không
phải test và đã đủ 24 giờ theo dõi tại mốc chốt.

Không suy luận nhân quả từ chênh lệch giữa các vùng.

## Tạo dữ liệu thực hành

```{r}
#| label: create-fixture

zone <- "Asia/Ho_Chi_Minh"

requests <- data.frame(
  request_id = sprintf("r%02d", 1:12),
  region = c(
    "Bắc", "Bắc", "Bắc", "Bắc", "Bắc", "Bắc",
    "Nam", "Nam", "Nam", "Nam", "Nam", "Bắc"
  ),
  created_text = c(
    "2027-05-01 09:00", "2027-05-02 09:00",
    "2027-05-02 10:00", "2027-05-03 10:00",
    "2027-05-04 08:00", "2027-05-09 06:00",
    "2027-05-04 12:00", "2027-05-05 11:00",
    "2027-05-06 08:00", "2027-05-08 18:00",
    "2027-05-07 09:00", "2027-05-07 13:00"
  ),
  confirmed_text = c(
    "2027-05-01 11:00", NA_character_,
    "2027-05-03 12:00", "2027-05-03 12:00",
    "2027-05-04 09:00", "2027-05-09 07:00",
    "2027-05-05 12:00", NA_character_,
    "2027-05-06 14:00", "2027-05-08 20:00",
    "2027-05-07 10:00", "2027-05-08 01:00"
  ),
  is_test = c(
    FALSE, FALSE, FALSE, FALSE, TRUE, FALSE,
    FALSE, FALSE, FALSE, FALSE, FALSE, FALSE
  ),
  stringsAsFactors = FALSE
)

requests$created_at <- as.POSIXct(
  requests$created_text,
  format = "%Y-%m-%d %H:%M", tz = zone
)
requests$confirmed_at <- as.POSIXct(
  requests$confirmed_text,
  format = "%Y-%m-%d %H:%M", tz = zone
)

stopifnot(
  !anyNA(requests$request_id),
  !anyDuplicated(requests$request_id),
  !anyNA(requests$created_at),
  !anyNA(requests$is_test)
)

bad_times <- (
  !is.na(requests$confirmed_at) &
    requests$confirmed_at < requests$created_at
)
stopifnot(!any(bad_times))
```

## Xử lý cohort và tính chỉ số

```{r}
#| label: compute-kpi

start_at <- as.POSIXct("2027-05-01 00:00", tz = zone)
end_at   <- as.POSIXct("2027-05-09 00:00", tz = zone)
as_of_at <- as.POSIXct("2027-05-09 12:00", tz = zone)
window_seconds <- 24 * 60 * 60

cohort <- requests[
  requests$created_at >= start_at &
    requests$created_at < end_at, ,
  drop = FALSE
]
eligible <- cohort[!cohort$is_test, , drop = FALSE]
mature <- eligible[
  eligible$created_at + window_seconds <= as_of_at, ,
  drop = FALSE
]

mature$success_24h <- (
  !is.na(mature$confirmed_at) &
    mature$confirmed_at >= mature$created_at &
    mature$confirmed_at <=
      mature$created_at + window_seconds
)

# Kiểm tra số lượng theo dữ liệu giả định.
stopifnot(
  nrow(requests) == 12L,
  nrow(cohort) == 11L,
  nrow(eligible) == 10L,
  nrow(mature) == 9L,
  sum(mature$success_24h) == 6L
)

rate_pct <- function(n, d) {
  if (d == 0L) return(NA_real_)
  round(100 * n / d, 2)
}

regions <- sort(unique(mature$region))
region_rows <- lapply(regions, function(g) {
  x <- mature[mature$region == g, , drop = FALSE]
  n <- nrow(x)
  k <- sum(x$success_24h)
  data.frame(
    region = g,
    denominator = n,
    numerator = k,
    rate_pct = rate_pct(k, n)
  )
})
by_region <- do.call(rbind, region_rows)
rownames(by_region) <- NULL

all_n <- nrow(mature)
all_k <- sum(mature$success_24h)

overall <- data.frame(
  region = "Tổng",
  denominator = all_n,
  numerator = all_k,
  rate_pct = rate_pct(all_k, all_n)
)

report_table <- rbind(by_region, overall)

stopifnot(
  sum(by_region$denominator) == all_n,
  sum(by_region$numerator) == all_k,
  all(report_table$numerator <= report_table$denominator)
)
```

## Kết quả theo khu vực

```{r}
#| label: tbl-kpi
#| tbl-cap: "Số yêu cầu hợp lệ và tỷ lệ xác nhận trong 24 giờ"

knitr::kable(
  report_table,
  digits = 2,
  col.names = c(
    "Khu vực", "Mẫu số", "Tử số", "Tỷ lệ (%)"
  )
)
```

```{r}
#| label: fig-region-rate
#| fig-cap: "Tỷ lệ xác nhận đúng hạn theo khu vực"
#| fig-alt: "Biểu đồ cột hai khu vực: Bắc 60%, Nam 75%."

barplot(
  height = by_region$rate_pct,
  names.arg = by_region$region,
  ylim = c(0, 100),
  ylab = "Tỷ lệ (%)",
  main = "Xác nhận yêu cầu thuê trong 24 giờ"
)
```

## Diễn giải và giới hạn

Tỷ lệ chung là **`r overall$rate_pct`%**
(`r all_k`/`r all_n` yêu cầu hợp lệ đủ thời gian).
Khu vực Bắc đạt **`r by_region$rate_pct[by_region$region == "Bắc"]`%**, thấp hơn Nam
(**`r by_region$rate_pct[by_region$region == "Nam"]`%**) trong ví dụ này.

Chênh lệch mô tả là **15 điểm phần trăm**.
Không đủ bằng chứng để khẳng định khu vực **gây ra**
sự khác biệt; cỡ mẫu nhỏ, không có phân nhóm ngẫu nhiên
và chưa kiểm soát các yếu tố khác.

## Khuyến nghị

Kiểm tra thêm tính đầy đủ của trạng thái xác nhận,
cơ cấu yêu cầu và mức độ ổn định của chênh lệch qua
nhiều cohort. Chưa nên triển khai chính sách khác nhau
theo vùng chỉ dựa vào 9 yêu cầu minh họa.

**Nguồn:** dữ liệu giả định tạo trong chính tệp này.
**Mốc chốt:** 09/05/2027 12:00, Asia/Ho_Chi_Minh.
~~~~

### Vì sao đây là ví dụ báo cáo tái lập?

- Tệp mô tả **mục tiêu và KPI trước khi đưa ra con số**.
- Dữ liệu được tạo bằng mã, không phụ thuộc biến ngầm trong một phiên R đã mở lâu.
- Các mốc thời gian có **múi giờ tường minh**.
- Có kiểm tra ID duy nhất, thứ tự thời gian và số lượng qua các bước lọc.
- Bảng và biểu đồ được tính từ cùng đối tượng **report_table/by_region**.
- Câu văn dùng **biểu thức R nội tuyến** để tham chiếu kết quả thay vì chép riêng số liệu.
- Giới hạn diễn giải được ghi cùng kết quả, tránh ngộ nhận chênh lệch mô tả là quan hệ nhân quả.

Ở dự án thật, phần tạo dữ liệu sẽ được thay bằng đọc **nguồn đã được cấp quyền và snapshot có thể xác minh**; không phải dữ liệu nào cũng được phép đưa trực tiếp vào tệp báo cáo hay Git.

## 8. Kiểm tra kết quả mong đợi trước khi báo cáo

Với dữ liệu giả định trong ví dụ, các số cần khớp là:

| Kiểm tra | Giá trị mong đợi |
| --- | ---: |
| Số ID đầu vào | 12 |
| Số yêu cầu trong khoảng cohort | 11 |
| Số yêu cầu hợp lệ sau loại test | 10 |
| Số yêu cầu đủ 24 giờ theo dõi | 9 |
| Số xác nhận đúng hạn | 6 |
| Bắc: tử số / mẫu số | 3 / 5 |
| Nam: tử số / mẫu số | 3 / 4 |
| Tổng: tử số / mẫu số | 6 / 9 |
| Tỷ lệ toàn bộ | 66,67% |

Đây là **kết quả cần kỳ vọng khi thực thi đúng ví dụ**, không phải khẳng định đã chạy mã trên hệ thống. Người học cần render và so sánh với bảng này.

Nếu báo cáo được dựng nhưng cho số khác, hãy kiểm tra lần lượt: ký tự timestamp, cờ test, mốc chốt, điều kiện **<= 24 giờ** và việc đưa r10 vào mẫu số. Không sửa câu diễn giải thủ công để “khớp” với một bảng tính sai.

### Biểu đồ và bảng nói điều gì?

Bảng cho cả **tử số, mẫu số và tỷ lệ**, giúp người đọc nhận ra 60% ở Bắc chỉ dựa trên 5 yêu cầu và 75% ở Nam dựa trên 4 yêu cầu. Biểu đồ giúp nhận diện sự khác biệt về mặt trực quan, nhưng không cung cấp sai số chuẩn hay cơ sở nhân quả.

Nếu báo cáo phục vụ một quyết định có tác động lớn, cần bổ sung **ước lượng độ bất định phù hợp**, dữ liệu nhiều kỳ hoặc thiết kế thử nghiệm/quan sát có kiểm soát theo câu hỏi cụ thể. Không nên vẽ khoảng tin cậy thiếu căn cứ hay áp dụng p-value chỉ để tăng vẻ “khoa học”.

## 9. Viết diễn giải dựa trên kết quả, không dựa vào câu chữ cố định

Một báo cáo có thể **đúng mã nhưng sai diễn giải** nếu kết luận được gõ tay từ một lần chạy trước. Ví dụ, kỳ trước Bắc thấp hơn Nam 15 điểm phần trăm; kỳ sau số liệu đổi chiều nhưng câu “Bắc thấp hơn Nam” vẫn giữ nguyên.

Nên:

1. Dùng **inline R** cho số liệu và tỷ lệ khi cần.
2. Với phát biểu so sánh (cao hơn/thấp hơn), tính cả **dấu và độ lớn chênh lệch** bằng mã, không chỉ thay số trong câu.
3. Khi số quan sát quá nhỏ hoặc kết quả thiếu, hiển thị thông điệp phù hợp thay vì tỷ lệ trông có vẻ chính xác.
4. Dùng phần diễn giải con người để giải thích **ý nghĩa, cơ chế khả dĩ, giới hạn và hành động cần kiểm tra**.

Ví dụ logic diễn giải có điều kiện:

~~~r
north <- by_region$rate_pct[by_region$region == "Bắc"]
south <- by_region$rate_pct[by_region$region == "Nam"]

difference_pp <- south - north
direction_text <- if (is.na(difference_pp)) {
  "chưa thể so sánh do thiếu dữ liệu"
} else if (difference_pp > 0) {
  "Nam cao hơn Bắc"
} else if (difference_pp < 0) {
  "Nam thấp hơn Bắc"
} else {
  "hai khu vực có tỷ lệ bằng nhau"
}
~~~

Đoạn mã trả nhãn mô tả. Nó **không** tự tạo kết luận nhân quả hoặc ý nghĩa thống kê; để đánh giá các câu hỏi đó cần thiết kế nghiên cứu và phương pháp tương ứng. Các biểu thức inline có thể tham chiếu **direction_text** và **abs(difference_pp)** để tránh câu văn lỗi thời.

Nếu bài báo cáo chỉ cần một lần bàn giao cố định, có thể viết phần diễn giải thủ công sau khi đã xem kết quả, nhưng phải **rà soát lại diễn giải ở mỗi lần dựng lại** và ghi phiên bản kết quả.


## 10. Tham số hóa báo cáo để dùng lại giữa các kỳ

Nếu mỗi tháng đều viết lại mốc thời gian trong nhiều đoạn code, rủi ro không nhất quán rất cao. Một tài liệu có thể nhận **tham số phân tích** được khai báo trong YAML và được dùng bởi mã R.

Ví dụ trong một tệp **Quarto .qmd**:

~~~yaml
---
title: "Báo cáo chuyển đổi theo kỳ"
format: html
params:
  cohort_start: "2027-05-01"
  cohort_end: "2027-05-09"
  observation_hours: 24
---
~~~

Trong chunk R dùng engine **knitr**, có thể lấy các giá trị:

~~~r
start_date <- as.Date(params$cohort_start)
end_date <- as.Date(params$cohort_end)
window_hours <- as.integer(params$observation_hours)

stopifnot(
  !is.na(start_date),
  !is.na(end_date),
  start_date < end_date,
  window_hours > 0L
)
~~~

Tuy nhiên, việc nhận giá trị ngày từ tham số **không tự giải quyết vấn đề múi giờ**. Phải chọn rõ ngày địa phương, thời điểm UTC tương ứng và thời điểm chốt. **Ngày kết thúc cohort** trong ví dụ là ranh giới **loại trừ**, không phải yêu cầu có ngày đó cũng được đưa vào kỳ trước.

### Khi thay kỳ, điều gì phải giữ nguyên?

- Khái niệm KPI và cửa sổ chuyển đổi.
- Quy tắc loại dữ liệu test, hoàn tác và bản ghi trùng.
- Cách xử lý dữ liệu đến muộn và những yêu cầu chưa trưởng thành.
- Nguồn chuẩn và định danh đối tượng.
- Cách phân nhóm và cách cộng tổng.

Nếu một yếu tố định nghĩa thay đổi, nên tạo **phiên bản metric mới** hoặc ghi rõ thay đổi, thay vì gắn cùng tên KPI và âm thầm so sánh với kỳ trước.

Quarto hỗ trợ truyền tham số khi render; cú pháp lựa chọn tùy CLI hoặc môi trường tích hợp đang dùng. Khi vận hành thực tế, hãy lưu giá trị tham số đã áp dụng, không chỉ lưu cấu hình mặc định trong tài liệu nguồn.

## 11. Dựng báo cáo bằng Quarto và kiểm tra đầu ra

Với tệp **report.qmd** và môi trường đã cài R, knitr, Quarto, lệnh thường dùng là:

~~~bash
quarto render report.qmd --to html
~~~

Người dùng IDE có thể dùng chức năng **Render**. Kết quả dự kiến là **report.html** cùng các tài nguyên cần thiết theo cấu hình hiện tại. Nên xem cả trang đầu, bảng, biểu đồ, phần diễn giải và trang cuối sau khi dựng.

Để biết công cụ đã được cài và có nhận R hay không, có thể tham khảo các lệnh hỗ trợ của Quarto trong môi trường riêng:

~~~bash
quarto --version
quarto check
~~~

Nếu lỗi, cần phân biệt:

1. **Thiếu công cụ**: Quarto CLI, R, knitr hoặc phụ thuộc khác chưa sẵn sàng.
2. **Lỗi cú pháp YAML/chunk**: metadata sai mức thụt dòng, chunk không đóng hoặc tùy chọn không hợp lệ.
3. **Lỗi mã R**: đối tượng chưa được tạo, kiểu thời gian không đúng, gói thiếu hoặc nguồn dữ liệu thay đổi.
4. **Lỗi quyền truy cập**: không đọc được snapshot hoặc không ghi được thư mục đầu ra.
5. **Lỗi định dạng xuất**: ví dụ xuất PDF khi chưa có hệ thống LaTeX phù hợp.

**Render thành công không đồng nghĩa nội dung đúng về nghiệp vụ.** Vẫn phải kiểm tra mẫu số, tử số, trùng ID, độ hoàn chỉnh nguồn, bảng và câu diễn giải. Ngược lại, một tệp .qmd có code đúng nhưng thiếu phần mềm xuất PDF có thể render HTML bình thường; không nên nhầm lỗi định dạng với lỗi tính KPI.

### Cách kiểm tra bản HTML đã dựng

- Tiêu đề, ngày báo cáo và kỳ dữ liệu có đúng phiên bản?
- Bảng KPI có đủ **tử số, mẫu số, tỷ lệ** và đơn vị?
- Biểu đồ có nhãn trục, chú thích, văn bản thay thế phù hợp?
- Diễn giải có khớp cả **giá trị và chiều chênh lệch**?
- Có lỗi hoặc cảnh báo thực thi bị bỏ qua?
- Không có đường dẫn nội bộ, khóa kết nối, thông tin cá nhân hoặc dữ liệu vượt quyền trong HTML và các tài nguyên đi kèm?

Bản HTML cần được xem như một **sản phẩm dữ liệu phái sinh**: quyền công bố phụ thuộc nội dung, không chỉ phần mở rộng .html.

## 12. Cách triển khai tương đương với R Markdown

Nếu tổ chức sử dụng **R Markdown**, có thể chuyển cấu trúc logic sang **report.Rmd**. Phần khác biệt dễ thấy nhất nằm ở YAML:

~~~yaml
---
title: "Phân tích tỷ lệ xác nhận yêu cầu thuê"
output:
  html_document:
    toc: true
    number_sections: true
---
~~~

Một chunk R trong .Rmd có thể bắt đầu:

~~~text
```{r setup, include=FALSE}
knitr::opts_chunk$set(
  echo = TRUE,
  warning = TRUE,
  message = FALSE
)
```
~~~

Phần bảng kết quả và biểu đồ có thể dùng **cùng mã R** đã kiểm chứng của ví dụ Quarto. Câu văn có biểu thức inline **`r ...`** hoạt động theo cơ chế knitr tương ứng.

Cách dựng bằng R từ môi trường đã cài gói **rmarkdown**:

~~~r
rmarkdown::render(
  input = "report.Rmd",
  output_format = "html_document"
)
~~~

Không nên chỉ **đổi phần mở rộng .qmd thành .Rmd** mà giữ nguyên mọi YAML và tùy chọn Quarto; tên khóa và cách xử lý tùy chọn có thể khác. Ví dụ:

- Quarto dùng **format: html**.
- R Markdown dùng **output: html_document**.
- Tùy chọn chunk Quarto thường viết bằng **#|**; trong R Markdown có thể dùng tên và giá trị ngay trong dấu mở chunk hoặc **knitr::opts_chunk$set()**.
- Tính năng liên kết chéo, mục lục, chú thích, xuất PDF và một số phần mở rộng cần xem khả năng hỗ trợ của công cụ cụ thể.

Điểm **giữ nguyên** là phương pháp phân tích: cùng quần thể, cùng định nghĩa KPI, cùng R code được kiểm chứng và cùng giới hạn diễn giải. Như vậy, lựa chọn công cụ phục vụ tổ chức tài liệu, không được phép thay đổi chỉ số tùy tiện.

## 13. Tái lập kết quả: snapshot, môi trường và mã nguồn

Một tệp báo cáo có mã có thể cho kết quả khác vào tuần sau dù không ai sửa R code, bởi dữ liệu nguồn đã thay đổi hoặc bản ghi đến muộn được bổ sung.

Muốn kiểm chứng giữa các lần chạy, cần lưu:

| Thành phần | Thông tin cần có | Ví dụ minh họa |
| --- | --- | --- |
| Nguồn | Bảng, phiên bản hoặc snapshot ID | `toy_fixture_20270509` |
| Thời điểm chốt | Mốc dữ liệu đã quan sát | 09/05/2027 12:00 giờ VN |
| Phạm vi | Cohort, điều kiện loại, nhóm | Ngày 01–08/05, loại test |
| Mã | Phiên bản .qmd/.Rmd và truy vấn lấy dữ liệu | Mã commit nếu tổ chức dùng Git |
| R và gói | Phiên bản công cụ và thư viện | R, knitr, gói đồ thị nếu có |
| Đầu ra | HTML và bảng/tệp nguồn theo quyền | report.html |
| Người kiểm tra | Ai đối soát, khi nào, trên nguồn nào | Phiếu nghiệm thu hoặc biên bản kiểm tra |

### Kiểm soát gói R

Với dự án có nhiều phụ thuộc, có thể dùng **renv** để tạo tệp khóa phiên bản gói. Những lệnh thường dùng trong **môi trường dự án được phép** gồm:

~~~r
# Thiết lập môi trường dự án nếu chưa sử dụng renv:
# renv::init()

# Ghi các phiên bản package hiện có vào renv.lock:
# renv::snapshot()

# Khôi phục thư viện theo renv.lock ở máy khác:
# renv::restore()
~~~

Những dòng này là **minh họa cách dùng**, không phải lệnh đã được chạy cho bài học. Trước khi sử dụng, hãy kiểm tra yêu cầu cài đặt, môi trường mạng và chính sách doanh nghiệp. Tệp **renv.lock** giúp quản lý phụ thuộc R nhưng không tự cố định phiên bản dữ liệu, hệ điều hành, Quarto CLI hoặc các phần mềm hệ thống như LaTeX.

Có thể lưu thông tin phiên R trong đầu ra kiểm tra nội bộ:

~~~r
sessionInfo()
~~~

Nếu xuất bản rộng, cần cân nhắc thông tin môi trường nào nên hiển thị. Mọi thông tin nhạy cảm hoặc đường dẫn nội bộ không cần thiết nên được loại khỏi bản công bố theo chính sách.

### Không nên dùng setwd() để “chữa” đường dẫn

Hàm **setwd()** dựa vào môi trường người chạy và có thể khiến báo cáo chỉ hoạt động trên máy tác giả. Nên xây dựng cấu trúc thư mục dự án ổn định, dùng đường dẫn tương đối phù hợp và xác định rõ thư mục gốc khi render. Nếu đọc từ kho dữ liệu, cần tách thông tin kết nối bí mật khỏi tài liệu nguồn.

Không ghi mật khẩu hoặc API key vào .qmd, .Rmd, lịch sử Git hay ảnh chụp lỗi. Các tham chiếu tới snapshot cần giúp người được phép tái lập mà không làm lộ dữ liệu.

## 14. Tính toán và diễn giải khi có dữ liệu thiếu hoặc mẫu nhỏ

Trong ví dụ, cột confirmed_at có thể thiếu. Việc diễn giải thiếu dữ liệu là **vấn đề nghiệp vụ**, không phải lựa chọn cú pháp nhỏ trong R.

- Nếu đã xác minh nguồn ghi nhận đầy đủ, confirmed_at thiếu trong yêu cầu trưởng thành có thể được xem là **không có xác nhận hợp lệ**.
- Nếu nguồn có lỗi nạp hoặc tracking không đầy đủ, confirmed_at thiếu có thể là **kết quả chưa biết**. Không được tự đưa vào nhóm thất bại mà không nêu giả định.
- Nếu một yêu cầu chưa đủ thời gian quan sát, cần loại khỏi mẫu số của tỷ lệ **hoàn chỉnh** theo định nghĩa đã chốt, hoặc trình bày bằng phương pháp phù hợp với dữ liệu bị kiểm duyệt.

Bản báo cáo cần mô tả **độ bao phủ, dữ liệu đến muộn, quy tắc xử lý NULL** và tác động có thể có tới kết luận.

### Tránh suy diễn từ cỡ mẫu nhỏ

Tỷ lệ Bắc 60% trên 5 yêu cầu và Nam 75% trên 4 yêu cầu có chênh lệch **15 điểm phần trăm**, nhưng:

1. Đây chỉ là **9 yêu cầu giả định**.
2. Chênh lệch quan sát có thể dao động đáng kể nếu lấy mẫu khác.
3. Các vùng có thể khác về sản phẩm, cơ cấu khách hàng, năng lực cung ứng hoặc thời điểm ghi nhận.
4. Không thể kết luận chính sách theo vùng sẽ gây ra tỷ lệ xác nhận cao hơn nếu không có thiết kế phù hợp.

Trong báo cáo điều hành, một câu nêu **giới hạn** có thể quan trọng không kém bản thân biểu đồ. Nếu mục đích là so sánh ảnh hưởng nhân quả, phải định nghĩa đại lượng tác động, thiết kế nghiên cứu và điều kiện kiểm định tương ứng.

### Phân biệt “có mã” với “có thể kiểm định được”

Một chunk R in p-value không biến so sánh thành kết luận đáng tin nếu dữ liệu đo sai, nhóm không tương đương hoặc phép kiểm định không phù hợp. Tương tự, tính dự báo trong cùng .qmd không bảo đảm tránh rò rỉ dữ liệu tương lai. **Tài liệu tái lập được quy trình sai vẫn tạo ra kết quả sai một cách tái lập.**

## 15. Kiểm tra chất lượng trước khi công bố báo cáo

| Kiểm tra | Bằng chứng cần có | Trạng thái mong đợi |
| --- | --- | --- |
| Tệp nguồn có YAML hợp lệ | Render đọc được metadata | PASS |
| Mọi chunk cần thiết thực thi | Không có lỗi quan trọng hoặc đối tượng chưa được tạo | PASS |
| Nguồn/snapshot được xác định | Tham chiếu dữ liệu và thời điểm chốt | PASS |
| Khóa đơn vị không trùng | Kiểm tra request_id | PASS |
| Cohort và eligibility đúng | Đối chiếu các bước 12 → 11 → 10 → 9 | PASS |
| Tử số không vượt mẫu số | 0 ≤ numerator ≤ denominator | PASS |
| Tổng các vùng khớp toàn bộ | 3+3=6; 5+4=9 | PASS |
| Bảng, đồ thị và văn bản khớp | 60%, 75%, 66,67% | PASS |
| Đơn vị và mẫu số rõ | Tỷ lệ theo **yêu cầu**, không phải theo khách | PASS |
| Giới hạn diễn giải được ghi | Không suy nhân quả từ hai tỷ lệ mô tả | PASS |
| Đầu ra đọc được và hiển thị phù hợp | HTML, ký tự tiếng Việt, chú thích, hình | PASS |
| Phát hành đúng quyền | Không lộ dữ liệu cá nhân hoặc bí mật | PASS |

Nếu chưa thực hiện một kiểm tra, ghi **NOT VERIFIED**; đừng đánh dấu PASS chỉ vì tệp được tạo thành công.

### Một số lỗi thường gặp

| Lỗi | Hậu quả | Biện pháp |
| --- | --- | --- |
| Chỉ gửi HTML, không lưu .qmd/.Rmd | Người khác không kiểm được cách tính | Bàn giao nguồn trong kho được quản lý |
| Chỉ gửi tệp nguồn, không thử render | Người đọc có thể gặp lỗi phụ thuộc | Render từ phiên R sạch và kiểm tra bản xuất |
| Gõ tay phần trăm trong diễn giải | Số cũ tồn tại sau khi nguồn thay đổi | Dùng đối tượng KPI và inline R |
| Bỏ qua warning bằng tùy chọn trình bày | Có thể che lỗi đo hoặc lỗi dữ liệu | Phân loại, giải quyết và ghi nhận warning |
| Không kiểm tra mẫu số | Phân khúc khó so sánh, tổng sai | Xuất numerator và denominator |
| Đọc bảng nguồn sống nhưng không ghi as-of | Chạy lại ra kết quả khác mà không biết lý do | Ghi snapshot/mốc chốt và phiên bản dữ liệu |
| Dùng nhãn nhóm thay đổi sau kết quả | Rò rỉ thông tin tương lai | Gắn nhãn tại thời điểm phù hợp |
| Dùng cache cũ sau khi đổi tham số/nguồn | Báo cáo kết hợp số cũ và mới | Có quy tắc vô hiệu hóa cache và chạy lại đúng nguồn |
| Vẽ biểu đồ mà thiếu trục hoặc chú thích | Người đọc hiểu sai đơn vị hoặc nhóm | Dán nhãn, caption và văn bản thay thế |
| Đưa dữ liệu thô vào HTML | Có thể lộ thông tin ngoài quyền | Chỉ xuất mức tổng hợp phù hợp |
| Gọi chênh lệch quan sát là “tác động” | Khuyến nghị nhân quả không có căn cứ | Nêu rõ mô tả và thiết kế kiểm định riêng |

### Có nên bật cache để render nhanh?

Cache có thể tiết kiệm thời gian khi bước tính tốn kém nhưng cũng có thể khiến một phần báo cáo dùng **đầu ra cũ** nếu thay dữ liệu hoặc tham số không được theo dõi đầy đủ. Với báo cáo KPI cần tính đúng theo snapshot, hãy xác minh cơ chế cache, nguồn mà cache phụ thuộc và quy trình làm mới; khi nghi ngờ, render sạch để đối chiếu trước khi phát hành.


## 16. Quyền truy cập, bảo mật và trách nhiệm công bố

Một báo cáo có mã kết nối trực tiếp với dữ liệu CRM, lịch sử thanh toán hoặc log sản phẩm có thể làm phát sinh rủi ro ngay cả khi kết quả chính chỉ gồm vài tỷ lệ tổng hợp.

Cần phân biệt:

- **Quyền chạy mã:** Người phân tích được truy vấn những nguồn nào?
- **Quyền xem kết quả:** Người nhận được xem bảng tổng hợp hay bản ghi chi tiết?
- **Quyền chia sẻ:** Được phát hành HTML cho bộ phận nào, có được tải lên website công khai hoặc gửi ra ngoài không?
- **Trách nhiệm cập nhật:** Ai phê duyệt định nghĩa KPI, ai xác nhận nguồn, ai kiểm tra trước khi công bố?
- **Quyền và hạn lưu:** Tệp nguồn, bảng trung gian, cache, ảnh biểu đồ và kết quả được giữ trong bao lâu?

### Tránh đưa bí mật vào báo cáo

Không viết password, API key hoặc token trong chunk R, YAML, Git hay bản HTML. Nếu cần đọc cơ sở dữ liệu, hãy dùng cơ chế quản lý bí mật và xác thực được tổ chức phê duyệt; tuyệt đối không coi việc **echo: false** là biện pháp bảo mật. Nó chỉ ẩn đoạn mã khỏi đầu ra được render, không ngăn nguồn .qmd chứa bí mật bị chia sẻ.

Không in toàn bộ bảng dữ liệu cá nhân dưới một chunk để tiện debug rồi quên xóa khỏi báo cáo. Hãy dùng thống kê chất lượng ở mức tổng hợp và kiểm tra xem những nhóm ít quan sát có thể bị nhận diện từ các bộ lọc kết hợp hay không.

### Bàn giao theo hai đối tượng

| Người nhận | Cần gì | Không mặc nhiên cần gì |
| --- | --- | --- |
| Người ra quyết định | HTML/PDF hoặc trang báo cáo đã kiểm tra, KPI, mẫu số, diễn giải và khuyến nghị | Dữ liệu giao dịch thô, khóa kết nối |
| Đồng nghiệp kiểm tra | Tệp nguồn, manifest/snapshot reference, phiên bản môi trường, tiêu chí kiểm tra, quyền cần thiết | Quyền truy cập mọi dữ liệu cá nhân của hệ thống |
| Chủ sở hữu dữ liệu và QA | Bảng đối soát, định nghĩa KPI, ngoại lệ và lịch sử sửa lỗi | Phát hành rộng những thông tin nhạy cảm |

Có thể đáp ứng tính kiểm chứng bằng **mã và dữ liệu giả định**, kèm bằng chứng đối soát do người có quyền thực hiện trên nguồn thật. Không cần mở quyền dữ liệu thô quá mức cho mọi người chỉ để chứng minh phép tính.

## 17. Bài tập ứng dụng: báo cáo tỷ lệ hoàn tất onboarding

*Tình huống sau độc lập hoàn toàn với ví dụ thuê tài sản; không cộng các con số của hai ca.*

Một nhóm sản phẩm muốn dùng R để báo cáo tỷ lệ **người dùng hoàn tất onboarding trong 48 giờ** theo nền tảng. Tại thời điểm kiểm tra có **860 bản ghi người dùng duy nhất** trong khoảng cohort. Trong đó **20 tài khoản test** và **40 người chưa đủ 48 giờ quan sát** là hai nhóm không chồng lặp, đều cần loại khỏi mẫu số KPI hoàn chỉnh. Nhóm đã xác nhận sự kiện hoàn tất hợp lệ được ghi nhận đầy đủ cho các người dùng còn lại.

Dữ liệu sau lọc có:

| Nền tảng | Số người dùng đủ điều kiện, đủ quan sát | Hoàn tất trong 48 giờ |
| --- | ---: | ---: |
| Android | 500 | 240 |
| Web | 300 | 180 |

Người quản lý cần HTML gồm câu hỏi, định nghĩa KPI, bảng, biểu đồ, diễn giải và điều kiện áp dụng khuyến nghị.

**Yêu cầu:**

1. Hãy phác thảo năm phần chính của tài liệu .qmd hoặc .Rmd và giải thích vị trí nên đặt phần **định nghĩa mẫu số**.
2. Tính tỷ lệ hoàn tất theo nền tảng, tỷ lệ chung và chênh lệch theo điểm phần trăm. Vì sao trung bình không trọng số của hai tỷ lệ nhóm không phù hợp với tỷ lệ toàn bộ?
3. Viết ít nhất **hai phép kiểm tra** bằng R để đảm bảo các bước lọc và tổng hợp không sai.
4. Viết một câu diễn giải có số liệu và một câu nêu **giới hạn suy luận**.
5. Nêu ba thông tin phải lưu để đồng nghiệp chạy lại báo cáo trên cùng kỳ.
6. Giả sử bản HTML đã gửi nhưng dữ liệu đến muộn làm thay đổi 10 kết quả hoàn tất, cần làm gì trước khi ra quyết định dựa vào kết quả mới?
7. Nếu một nhóm phân khúc chỉ có hai người và báo cáo hiển thị trạng thái từng người, cần lưu ý điều gì trước khi phát hành?

### Gợi ý tự đối chiếu

**1. Bố cục tài liệu.** Có thể dùng: *Mục tiêu và quyết định* → *Định nghĩa KPI/nguồn/phạm vi* → *Phương pháp và kiểm tra* → *Kết quả bằng bảng/biểu đồ* → *Diễn giải, giới hạn, khuyến nghị*. Cần nêu tử số/mẫu số **trước khi trình bày kết quả**, để người đọc hiểu điều gì đang được đo.

**2. Phép tính.**

- Android: **240/500 = 48,00%**.
- Web: **180/300 = 60,00%**.
- Tổng số đủ điều kiện và đủ quan sát: **860 − 20 − 40 = 800**.
- Tổng số hoàn tất: **240 + 180 = 420**.
- Tỷ lệ chung: **420/800 × 100% = 52,50%**.
- Chênh lệch Web so với Android: **60,00% − 48,00% = +12 điểm phần trăm**.

Trung bình không trọng số của hai tỷ lệ nhóm là **(48% + 60%)/2 = 54%**, khác 52,5% vì kích thước hai nhóm không bằng nhau. Muốn tính tỷ lệ tổng, phải cộng đúng **tử số/mẫu số** của các nhóm không trùng lặp.

**3. Kiểm tra số học bằng R.**

~~~r
stopifnot(860L - 20L - 40L == 800L)
stopifnot(sum(c(500L, 300L)) == 800L)
stopifnot(sum(c(240L, 180L)) == 420L)
stopifnot(all(c(240L, 180L) <= c(500L, 300L)))
~~~

Trong dự án thực, tốt hơn là tính những số này từ dữ liệu đã đối soát thay vì chỉ gõ lại số cho bài tập.

**4. Diễn giải.** “Tỷ lệ hoàn tất onboarding trong 48 giờ là **52,50%** (420/800 người dùng), trong đó Web đạt 60% và Android đạt 48%, chênh lệch 12 điểm phần trăm.” Phần giới hạn có thể viết: “Chênh lệch quan sát **không chứng minh nền tảng gây ra hiệu ứng**; chưa biết các nhóm có khác về loại khách hàng, luồng sử dụng hoặc nguyên nhân mất theo dõi hay không.”

**5. Tái lập.** Ít nhất cần snapshot/source_ref và as-of, phiên bản mã .qmd/.Rmd cùng thư viện, tham số cohort/cửa sổ/điều kiện loại. Nên lưu cả bản HTML đã kiểm tra và biên bản đối chiếu KPI.

**6. Cập nhật do dữ liệu đến muộn.** Đối chiếu chính xác 10 trạng thái được cập nhật, xem có thuộc tử số/mẫu số hay không, tính lại trên snapshot và quy tắc rõ ràng, kiểm tra khác biệt, tạo phiên bản báo cáo mới và thông báo người đã nhận bản cũ nếu thay đổi ảnh hưởng tới kết luận. Không sửa câu văn trong HTML bằng tay mà bỏ qua mã nguồn.

**7. Quyền riêng tư.** Nhóm chỉ có hai người và thông tin chi tiết có thể khiến người dùng bị xác định lại; cần kiểm tra chính sách phát hành, mức tổng hợp, quyền người nhận và nguy cơ suy ngược qua nhiều bộ lọc. Có thể gộp hoặc ẩn nhóm nhỏ theo phương pháp được phép, đồng thời giữ minh bạch giới hạn của số liệu.

## 18. Checklist báo cáo Quarto/R Markdown trước khi bàn giao

- [ ] Câu hỏi kinh doanh và quyết định cần hỗ trợ được nêu ở đầu báo cáo.
- [ ] KPI có định nghĩa tử số, mẫu số, đơn vị phân tích, kỳ, timezone và thời điểm chốt.
- [ ] Quần thể đủ điều kiện, dữ liệu test và trường hợp chưa đủ thời gian quan sát được xử lý rõ.
- [ ] Có nguồn hoặc snapshot để người có quyền tái lập.
- [ ] Mã trong chunk tạo ra kết quả từ dữ liệu, không chỉ in các con số gõ tay.
- [ ] Có kiểm tra khóa duy nhất, timestamp, dữ liệu thiếu và tổng nhóm khớp tổng thể.
- [ ] Không lấy trung bình không trọng số của tỷ lệ nhóm nếu cần tỷ lệ của toàn quần thể.
- [ ] Bảng có tử số, mẫu số, tỷ lệ và nhãn đơn vị.
- [ ] Biểu đồ có nhãn, phạm vi trục, chú thích và văn bản thay thế khi phù hợp.
- [ ] Diễn giải khớp với dữ liệu và phân biệt phát hiện mô tả với giả thuyết nhân quả.
- [ ] Giá trị dùng nhiều nơi được tính một lần hoặc tham chiếu bằng inline R.
- [ ] Tệp có YAML đúng công cụ: **format** cho Quarto, **output** cho R Markdown.
- [ ] Tất cả chunk và phụ thuộc chạy được trong môi trường hợp lệ.
- [ ] Cảnh báo và lỗi được xử lý, không chỉ ẩn khỏi bản xuất.
- [ ] Tài liệu render thành công và bản HTML/PDF/Word được kiểm tra trực quan.
- [ ] Tham số, mã, phiên bản gói và mốc dữ liệu được lưu hoặc ghi trong manifest.
- [ ] Nếu dùng cache, đầu ra được làm mới đúng theo snapshot và tham số.
- [ ] Mã nguồn, tệp render và bảng kiểm đối chiếu được bàn giao đúng đối tượng.
- [ ] Không có bí mật, dữ liệu cá nhân hoặc nhóm nhỏ vượt quyền trong đầu ra.
- [ ] Có người chịu trách nhiệm cập nhật, sửa lỗi và thông báo khi kết quả lịch sử thay đổi.
- [ ] Người nhận biết giới hạn bằng chứng và việc cần xác minh thêm trước khi hành động.

**Ghi nhớ:** Quarto và R Markdown không chỉ giúp “viết đẹp một báo cáo”. Chúng kết hợp **câu hỏi, quy tắc đo, mã xử lý, bằng chứng và diễn giải** trong một nguồn có thể quản lý phiên bản. Muốn báo cáo thật sự đáng tin, hãy cố định nguồn và tham số, kiểm tra kết quả, trình bày giới hạn suy luận và bàn giao cả **tệp mã lẫn đầu ra đã được xác minh**.
