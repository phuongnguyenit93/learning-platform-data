# Tổng hợp kết quả mô hình thành bảng bằng broom

Trong **DATA_ANALYTICS**, phân tích không dừng ở việc chạy một lệnh `lm()` hoặc `glm()`. Người phân tích còn phải trả lời: *Biến nào liên quan đến kết quả? Mức độ và độ bất định ra sao? Mô hình phù hợp đến đâu? Những quan sát nào dự đoán sai lớn? Kết quả của nhiều mô hình có thể so sánh và bàn giao như thế nào?*

Với **R**, các kết quả thường nằm trong đối tượng mô hình có cấu trúc khác nhau: `summary()` in ra thông tin dễ đọc nhưng không phải lúc nào cũng thuận tiện để nối, lọc, kiểm tra hoặc đưa vào báo cáo tự động. Gói **broom** chuyển nhiều loại kết quả mô hình thành **tibble/data frame có cấu trúc ổn định theo từng loại đầu ra**. Nhờ đó ta có thể tiếp tục dùng `dplyr` để tổng hợp bảng, dùng biểu đồ để kiểm tra, hoặc chuẩn bị dữ liệu cho các bước kiểm định giả thuyết, phân khúc, dự báo và khuyến nghị có căn cứ.

Bài thuộc chương **Phân tích bằng R**. Ví dụ xuyên suốt là một nền tảng cho thuê **giả định** đang tìm hiểu mối liên hệ giữa chi phí triển khai chiến dịch, kênh tiếp cận, giá trị đặt thuê và tỷ lệ phiên gửi liên hệ. Toàn bộ mã chiến dịch và con số do bài tự đặt, **không phải dữ liệu thực của bất kỳ doanh nghiệp nào**.

## 1. Mục tiêu học tập

Sau bài học, người đọc có thể:

1. Phân biệt bảng **cấp hệ số**, **cấp mô hình** và **cấp quan sát**.
2. Dùng `broom::tidy()` để lấy hệ số, sai số chuẩn, thống kê kiểm định, `p.value` và khoảng tin cậy.
3. Dùng `broom::glance()` để lấy chỉ số tóm tắt một mô hình như `r.squared`, `sigma`, `AIC`, `BIC` tùy loại mô hình.
4. Dùng `broom::augment()` để gắn giá trị dự đoán và phần dư với từng quan sát, và phân biệt dữ liệu huấn luyện với dữ liệu mới.
5. Tổng hợp kết quả **nhiều mô hình thành các bảng dễ đọc, có nhãn mô hình và đơn vị đo**.
6. Diễn giải đúng hệ số hồi quy tuyến tính so với hệ số log-odds và **odds ratio** của hồi quy logistic.
7. Kiểm tra số dòng, biến tham chiếu, kiểu dữ liệu, giá trị thiếu, khả năng so sánh chỉ số và giới hạn suy luận.

## 2. Bức tranh tổng thể: broom “làm gọn” đầu ra nào?

Ba hàm cốt lõi của `broom` trả về ba cấp dữ liệu khác nhau:

| Hàm | Grain của kết quả | Mỗi dòng đại diện cho | Thông tin thường có | Câu hỏi chính |
| --- | --- | --- | --- | --- |
| `tidy(model)` | **Hệ số/term** | Một tham số hoặc thành phần ước lượng | `term`, `estimate`, `std.error`, `statistic`, `p.value` | Hiệu ứng ước lượng cho biến này là bao nhiêu? |
| `glance(model)` | **Mô hình** | Một đối tượng mô hình | `r.squared`, `AIC`, `BIC`, `nobs`, `df.residual`… tùy lớp mô hình | Mô hình có đặc điểm và mức phù hợp tổng thể thế nào? |
| `augment(model, data=...)` | **Quan sát** | Một hàng dữ liệu được đem dự đoán/đánh giá | `.fitted`, `.resid`, và có thể các thống kê chẩn đoán | Mô hình dự đoán từng hàng như thế nào? |

**Không có một cột chung bắt buộc xuất hiện trong mọi phương thức broom.** Các cột trả về phụ thuộc **lớp mô hình**, tham số gọi hàm và phiên bản thư viện. `tidy(lm)` khác `tidy(glm)` về ý nghĩa của `estimate`, dù tên cột giống nhau. `glance(lm)` có thể cung cấp `r.squared`; `glance(glm)` binomial không tự có R² OLS tương đương.

~~~mermaid
flowchart LR
  D["Dữ liệu theo chiến dịch"] --> M1["lm(): giá trị đơn"]
  D --> M2["glm(binomial): phiên liên hệ"]
  M1 --> T["tidy(): hệ số"]
  M2 --> T
  M1 --> G["glance(): một dòng/mô hình"]
  M2 --> G
  M1 --> A["augment(): dự đoán và phần dư"]
  M2 --> A
  T --> R["Bảng hệ số có nhãn thang đo"]
  G --> S["Bảng chỉ số mô hình"]
  A --> Q["Bảng kiểm tra từng chiến dịch"]
~~~

**Một quy tắc vận hành:** nếu báo cáo ghép bảng kết quả, hãy gắn các cột **`model_id`, `outcome`, `estimate_scale`, `unit`, `nobs` và `run_as_of`** (khi có thời gian chốt) để người đọc biết con số đến từ mô hình và tập dữ liệu nào.

## 3. Dữ liệu giả định cho hai mô hình

Mỗi dòng đại diện cho **một chiến dịch** trong cùng một kỳ báo cáo đã chốt:

- `campaign_id`: mã chiến dịch duy nhất.
- `channel`: kênh triển khai, nhận giá trị `organic` hoặc `paid`.
- `spend_million`: chi phí triển khai tính theo **triệu VND/chiến dịch**. Với kênh organic, khoản này có thể là chi phí nội dung/vận hành, không mặc nhiên bằng 0.
- `eligible_sessions`: số phiên truy cập đủ điều kiện.
- `contacted_sessions`: số phiên đủ điều kiện gửi liên hệ thành công, mỗi phiên được đếm tối đa một lần.
- `gross_value_million`: tổng giá trị gộp đặt thuê liên quan đến chiến dịch, tính bằng **triệu VND**; chưa phải doanh thu kế toán.

| campaign_id | channel | spend_million | eligible_sessions | contacted_sessions | gross_value_million |
| --- | --- | ---: | ---: | ---: | ---: |
| C01 | organic | 1 | 80 | 5 | 5,4 |
| C02 | organic | 2 | 90 | 5 | 7,2 |
| C03 | organic | 3 | 105 | 7 | 8,1 |
| C04 | organic | 4 | 120 | 9 | 10,5 |
| C05 | organic | 5 | 130 | 11 | 12,0 |
| C06 | organic | 6 | 145 | 12 | 13,4 |
| C07 | paid | 2 | 85 | 4 | 4,8 |
| C08 | paid | 3 | 100 | 6 | 6,5 |
| C09 | paid | 4 | 112 | 7 | 8,3 |
| C10 | paid | 5 | 125 | 8 | 9,4 |
| C11 | paid | 6 | 140 | 9 | 10,8 |
| C12 | paid | 7 | 152 | 11 | 12,1 |

**Kiểm tra hợp lệ:**

- Có **12 chiến dịch**, gồm **6 organic** và **6 paid**.
- Mọi chiến dịch có `eligible_sessions > 0` và `0 <= contacted_sessions <= eligible_sessions`.
- Mỗi mã chiến dịch là duy nhất và không có giá trị thiếu trong các biến dùng để ước lượng.
- `gross_value_million` là **giá trị gộp**, không diễn giải thành tiền ròng đã thu hay lợi nhuận.

Ví dụ cố ý nhỏ để thấy cấu trúc kết quả. **Mười hai chiến dịch không đủ để khẳng định mô hình có khả năng dự báo hay tính khái quát cao.** Các số liệu và kiểm định chỉ minh họa cách tổ chức phân tích.

## 4. Chuẩn bị môi trường R và khớp dữ liệu

Cần các gói `broom`, `dplyr` và `tibble` đã được cài đặt trong môi trường R. Ví dụ dùng cú pháp `|>` của R hiện đại; nếu môi trường cũ không hỗ trợ, có thể dùng cú pháp gọi hàm lồng nhau hoặc `%>%` sau khi nạp gói tương ứng.

~~~r
# Chỉ cài gói một lần trong môi trường có quyền truy cập kho gói.
# install.packages(c("broom", "dplyr", "tibble"))

library(broom)
library(dplyr)
library(tibble)

campaigns <- tibble(
  campaign_id = sprintf("C%02d", 1:12),
  channel = factor(
    rep(c("organic", "paid"), each = 6),
    levels = c("organic", "paid")
  ),
  spend_million = c(1, 2, 3, 4, 5, 6, 2, 3, 4, 5, 6, 7),
  eligible_sessions = c(80L, 90L, 105L, 120L, 130L, 145L,
                        85L, 100L, 112L, 125L, 140L, 152L),
  contacted_sessions = c(5L, 5L, 7L, 9L, 11L, 12L,
                         4L, 6L, 7L, 8L, 9L, 11L),
  gross_value_million = c(5.4, 7.2, 8.1, 10.5, 12.0, 13.4,
                          4.8, 6.5, 8.3, 9.4, 10.8, 12.1)
)

# Các kiểm tra trước khi ước lượng.
stopifnot(
  nrow(campaigns) == 12L,
  !anyNA(campaigns),
  !anyDuplicated(campaigns$campaign_id),
  all(campaigns$eligible_sessions > 0),
  all(campaigns$contacted_sessions >= 0),
  all(campaigns$contacted_sessions <= campaigns$eligible_sessions)
)

campaigns <- campaigns |>
  mutate(
    non_contacted_sessions = eligible_sessions - contacted_sessions,
    observed_contact_rate = contacted_sessions / eligible_sessions
  )

print(campaigns)
~~~

**Vì sao đặt `channel` là factor?** Với `levels = c("organic", "paid")` và phép mã hóa mặc định cho biến phân loại của `lm()/glm()`, **`organic` là nhóm tham chiếu**. Hệ số `channelpaid` là chênh lệch/hiệu ứng so với organic khi giữ các biến còn lại cố định. Nếu thứ tự level đổi, cách đọc hệ số sẽ đổi, dù các giá trị dự đoán tương ứng vẫn có thể không đổi.

**Tại sao không chia `contacted_sessions / eligible_sessions` rồi hồi quy tuyến tính trực tiếp?** Tỷ lệ bị chặn trong khoảng 0–1, độ chính xác phụ thuộc số phiên và phân phối có thể không phù hợp giả định sai số của OLS. Mô hình binomial với số thành công và thất bại biết trước có thể phù hợp hơn cho ví dụ. Lựa chọn thật cần kiểm tra thiết kế và giả định.

## 5. Ước lượng hai mô hình để tổng hợp thành bảng

Ta xây hai mô hình **khác biến kết quả**, chỉ để minh họa đầu ra broom:

**Mô hình A — hồi quy tuyến tính OLS:**

\[
\text{gross_value_million}_i
=\beta_0+\beta_1\text{spend_million}_i
+\beta_2\mathbb{1}(\text{paid}_i)+\varepsilon_i.
\]

Nó trả lời: trong tập chiến dịch quan sát, **chi phí triển khai** và **kênh** liên quan đến **giá trị đặt thuê gộp** như thế nào, theo thang **triệu VND**?

**Mô hình B — hồi quy logistic binomial theo số phiên:**

\[
\operatorname{logit}(p_i)
=\alpha_0+\alpha_1\text{spend_million}_i
+\alpha_2\mathbb{1}(\text{paid}_i),
\quad
\operatorname{logit}(p)=\log\frac{p}{1-p}.
\]

Với `p_i` là xác suất một phiên đủ điều kiện gửi liên hệ thành công trong chiến dịch `i`. Ta truyền cả **số phiên có liên hệ** và **số phiên không liên hệ** cho `glm()`.

~~~r
fit_value <- lm(
  gross_value_million ~ spend_million + channel,
  data = campaigns
)

fit_contact <- glm(
  cbind(contacted_sessions, non_contacted_sessions) ~
    spend_million + channel,
  data = campaigns,
  family = binomial(link = "logit")
)

# Các kiểm tra hình dạng/đầu vào có thể tái lập.
stopifnot(
  nobs(fit_value) == 12L,
  nobs(fit_contact) == 12L,
  length(coef(fit_value)) == 3L,
  length(coef(fit_contact)) == 3L
)
~~~

**Cảnh báo về `nobs`:** ở mô hình binomial theo nhóm, `nobs(fit_contact)` là **12 dòng chiến dịch**, không phải tổng số phiên trong các nhóm. Một dòng chứa `contacted_sessions` và `non_contacted_sessions` đại diện cho nhiều thử nghiệm Bernoulli; hai con số “số nhóm” và “số phiên” phải có nhãn riêng trong báo cáo.

Mô hình không chứng minh **tăng chi phí gây tăng kết quả**. Hai biến có thể liên quan do kênh, mùa vụ, chất lượng chiến dịch hoặc nguyên nhân khác. Bài chỉ dùng chúng để học cách cấu trúc đầu ra mô hình.

## 6. `tidy()`: bảng hệ số dễ đọc và dễ xử lý

### 6.1. Cấu trúc cơ bản

~~~r
linear_terms <- broom::tidy(fit_value)
print(linear_terms)
~~~

Với mô hình OLS trong bài, bảng có **3 hàng**, tương ứng:

| term | Ý nghĩa | Thang `estimate` |
| --- | --- | --- |
| `(Intercept)` | Giá trị kỳ vọng khi `spend_million = 0` và kênh organic | Triệu VND; có thể là ngoại suy vì dữ liệu không có mức chi 0 |
| `spend_million` | Chênh lệch giá trị kỳ vọng khi chi phí tăng **1 triệu VND**, giữ kênh không đổi | Triệu VND giá trị gộp / 1 triệu VND chi phí |
| `channelpaid` | Chênh lệch giữa paid và organic tại cùng chi phí | Triệu VND |

Các cột thường có:

| Cột | Vai trò |
| --- | --- |
| `term` | Tên tham số, phụ thuộc công thức và mã hóa biến phân loại |
| `estimate` | Hệ số ước lượng trên **thang của mô hình** |
| `std.error` | Sai số chuẩn ước lượng hệ số |
| `statistic` | Thống kê kiểm định, thường là t ở OLS hoặc z ở logistic |
| `p.value` | p-value cho giả thuyết không của hệ số tương ứng, theo giả định mô hình |
| `conf.low`, `conf.high` | Cận khoảng tin cậy **nếu yêu cầu tạo khoảng** |

Không nên ghi một con số “có ý nghĩa thống kê” chỉ vì `p.value < 0.05`. Ý nghĩa thực tế còn phụ thuộc **đơn vị, độ lớn, khoảng tin cậy, chất lượng thiết kế và giả định thống kê**.

### 6.2. Thêm khoảng tin cậy

~~~r
linear_terms_ci <- broom::tidy(
  fit_value,
  conf.int = TRUE,
  conf.level = 0.95
)

stopifnot(
  nrow(linear_terms_ci) == 3L,
  all(c("term", "estimate", "std.error", "p.value",
        "conf.low", "conf.high") %in% names(linear_terms_ci))
)

linear_terms_ci |>
  select(term, estimate, std.error, conf.low, conf.high, p.value) |>
  print()
~~~

`conf.level = 0.95` yêu cầu **khoảng tin cậy 95%**. Cách tính khoảng có thể khác giữa các lớp mô hình và phương thức `tidy()`: với OLS thường dựa trên phân phối t và giả định sai số của `lm()`. Khoảng tin cậy **không có nghĩa** xác suất tham số cố định nằm trong chính khoảng đã tính là 95% theo cách diễn giải tần suất luận truyền thống.

Để tránh báo cáo hệ số quá nhiều chữ số thập phân, có thể **làm tròn khi trình bày** nhưng giữ dữ liệu gốc đủ độ chính xác cho tính toán.

### 6.3. Đừng ghép nhầm ý nghĩa các thống kê

`estimate` không phải luôn là xác suất, `std.error` không phải phần dư, `p.value` không phải xác suất “giả thuyết không đúng”, và khoảng tin cậy không phải khoảng chứa 95% **quan sát**. Mỗi khái niệm có vai trò riêng:

- **Hệ số:** mức liên hệ ước lượng với kết quả khi giữ các biến trong công thức cố định.
- **Sai số chuẩn:** độ biến thiên ước lượng của hệ số theo giả định lấy mẫu/mô hình.
- **Phần dư:** chênh lệch giữa giá trị quan sát và giá trị dự đoán ở cấp hàng; thường xem bằng `augment()`.
- **Khoảng tin cậy:** khoảng xây từ quy trình ước lượng nhằm biểu diễn bất định của **tham số**, không phải của một khách hàng/chiến dịch mới.

## 7. `tidy(glm)`: log-odds khác với odds ratio

Với `family = binomial(link = "logit")`, `tidy(fit_contact)` trả **hệ số trên thang log-odds**:

~~~r
logit_terms <- broom::tidy(
  fit_contact,
  conf.int = TRUE,
  conf.level = 0.95
)

print(logit_terms)
~~~

Nếu `estimate` của `spend_million` bằng `b`, tăng chi phí thêm 1 triệu VND gắn với thay đổi **`b` đơn vị log-odds**, giữ kênh cố định. Đây **không phải** tăng `b` điểm phần trăm xác suất chuyển đổi.

Để báo cáo dưới dạng **odds ratio (OR)**, dùng `exponentiate = TRUE`:

~~~r
odds_ratios <- broom::tidy(
  fit_contact,
  conf.int = TRUE,
  conf.level = 0.95,
  exponentiate = TRUE
)

stopifnot(nrow(odds_ratios) == 3L)

odds_ratios |>
  select(term, estimate, conf.low, conf.high, p.value) |>
  print()
~~~

Ở bảng này:

\[
\text{Odds ratio} = \exp(\text{hệ số log-odds}).
\]

| Giá trị OR | Diễn giải khi giữ các biến khác cố định |
| --- | --- |
| `OR = 1` | Odds không khác giữa hai mức so sánh |
| `OR > 1` | Odds cao hơn theo nhân tử OR |
| `0 < OR < 1` | Odds thấp hơn theo nhân tử OR |

Ví dụ giả định **OR = 1,20** cho `spend_million` nghĩa là **odds** gửi liên hệ lớn hơn khoảng 20% khi chi phí tăng 1 triệu VND, nếu các điều kiện và giả định phù hợp; **không** đồng nghĩa xác suất liên hệ tăng 20 điểm phần trăm. OR minh họa 1,20 này **không phải kết quả ước lượng được công bố từ bảng mẫu**.

**Lưu ý quan trọng:** khi `exponentiate = TRUE`, `estimate` và hai cận khoảng tin cậy được biểu diễn trên thang OR, nhưng những cột như `std.error` và `statistic` thường vẫn có nguồn gốc từ **thang hệ số logit gốc**. Vì vậy không nên ghi `std.error` của bảng OR là “sai số chuẩn của odds ratio” nếu không tự tính bằng phương pháp thích hợp. Báo cáo thông thường có thể giữ OR, khoảng tin cậy và `p.value`, ghi rõ thang đo.

### 7.1. Xác suất dự đoán vẫn cần `predict` hoặc `augment`

Từ xác suất `p`, odds được định nghĩa `p/(1-p)`. Khi p thay đổi từ 5% lên 6%, odds tương ứng là `0,05/0,95` và `0,06/0,94`; tỷ số odds không bằng tỷ số xác suất. Nếu doanh nghiệp cần biết “tỷ lệ liên hệ dự kiến tăng bao nhiêu **điểm phần trăm** khi chi phí thay đổi”, phải tính **dự đoán xác suất ở hai kịch bản** (và bất định tương ứng), không đọc trực tiếp từ hệ số logit.

## 8. `glance()`: một hàng cho một mô hình

`broom::glance()` lấy các thống kê tổng thể ở **cấp mô hình**:

~~~r
value_overview <- broom::glance(fit_value)
contact_overview <- broom::glance(fit_contact)

stopifnot(
  nrow(value_overview) == 1L,
  nrow(contact_overview) == 1L
)

print(value_overview)
print(contact_overview)
~~~

Các trường thường gặp:

| Chỉ số | Mô hình điển hình | Cách đọc và giới hạn |
| --- | --- | --- |
| `nobs` | Nhiều mô hình | Số đơn vị quan sát mà mô hình đã dùng (ở đây là chiến dịch), không nhất thiết bằng số hàng nguồn khi có NA |
| `r.squared` | `lm` | Tỷ trọng biến thiên của biến kết quả được giải thích **trong mẫu** theo OLS; không chứng minh mô hình dự báo tốt ngoài mẫu |
| `adj.r.squared` | `lm` | R² điều chỉnh theo số biến/quan sát; vẫn là chỉ số trong mẫu |
| `sigma` | `lm` | Ước lượng độ lệch chuẩn phần dư theo đơn vị kết quả, ở đây là triệu VND |
| `AIC`, `BIC` | Nhiều mô hình likelihood | Chỉ nên so sánh hợp lệ giữa mô hình ước lượng trên **cùng biến kết quả, cùng tập dữ liệu** và có cách định nghĩa likelihood tương thích |
| `deviance`, `null.deviance` | `glm` và các lớp phù hợp | Độ lệch mô hình trên thang deviance; cần biết family/link để giải thích |
| `df.residual` | Nhiều mô hình | Bậc tự do phần dư của mô hình, không phải số khách/phiên |
| `p.value` cấp mô hình | Một số lớp như `lm` | p-value cho kiểm định tổng thể theo giả định của mô hình; khác `p.value` của từng hệ số |

**Không dùng AIC của `fit_value` và `fit_contact` để tuyên bố mô hình nào “tốt hơn”**: chúng dự đoán **hai biến kết quả khác nhau** và có dạng likelihood khác nhau. Nếu bảng có cả hai, hãy ghi chúng ở hai dòng để **quản lý metadata**, không dùng để xếp hạng chéo một cách cơ học.

### 8.1. Tạo bảng cấp mô hình có nhãn

~~~r
model_overview <- bind_rows(
  broom::glance(fit_value) |>
    mutate(model_id = "lm_value", outcome = "gross_value_million",
           .before = 1),
  broom::glance(fit_contact) |>
    mutate(model_id = "glm_contact", outcome = "contacted_sessions",
           .before = 1)
)

model_overview |>
  select(model_id, outcome, nobs, AIC, BIC, df.residual,
         any_of(c("r.squared", "adj.r.squared",
                  "deviance", "null.deviance"))) |>
  print()

stopifnot(nrow(model_overview) == 2L)
~~~

Với `bind_rows()`, những chỉ số chỉ xuất hiện ở một lớp mô hình có thể là **`NA`** ở dòng mô hình khác. **`NA` ở đây nghĩa là không có/không áp dụng trường đó**, không có nghĩa mô hình đạt giá trị 0. Trước khi trình bày nên chọn những chỉ số có ý nghĩa và đặt chú thích riêng cho từng họ mô hình.

## 9. `augment()`: đưa dự đoán về đúng từng hàng

### 9.1. Dự đoán và phần dư ở mô hình OLS

~~~r
value_diagnostics <- broom::augment(
  fit_value,
  data = campaigns
) |>
  transmute(
    campaign_id,
    channel,
    observed_value_million = gross_value_million,
    fitted_value_million = .fitted,
    residual_million = .resid
  )

print(value_diagnostics)
stopifnot(nrow(value_diagnostics) == 12L)
~~~

Với `lm()`, về cơ bản:

\[
\text{Residual}_i
=\text{Observed}_i-\text{Fitted}_i.
\]

Phần dư dương nghĩa là giá trị thực tế cao hơn giá trị mô hình dự đoán; phần dư âm là thấp hơn. Độ lớn phần dư có **đơn vị triệu VND** trong ví dụ. Tùy phương thức `augment()`, có thể nhận thêm các cột chẩn đoán như `.hat`, `.cooksd` hoặc `.std.resid`; cần kiểm tra tên cột thực tế trước khi lập trình tự động trên những lớp mô hình khác.

**Không gọi phần dư lớn là dữ liệu sai ngay lập tức.** Đó có thể là quan sát khó dự đoán, yếu tố quan trọng chưa đưa vào mô hình, phi tuyến, ngoại lệ thực tế hoặc lỗi dữ liệu. Cần điều tra thêm thay vì xóa cơ học.

### 9.2. Dự đoán xác suất liên hệ từ mô hình binomial

~~~r
contact_diagnostics <- broom::augment(
  fit_contact,
  data = campaigns,
  type.predict = "response"
) |>
  transmute(
    campaign_id,
    channel,
    eligible_sessions,
    observed_contacted = contacted_sessions,
    predicted_probability = .fitted,
    expected_contacted = eligible_sessions * .fitted,
    model_residual = .resid
  )

print(contact_diagnostics)

stopifnot(
  nrow(contact_diagnostics) == 12L,
  all(contact_diagnostics$predicted_probability >= 0),
  all(contact_diagnostics$predicted_probability <= 1)
)
~~~

**Điểm quyết định:** `type.predict = "response"` yêu cầu dự đoán trên **thang đáp ứng** của GLM logit, tức **xác suất 0–1**, thay vì `log-odds` trên thang `link`. `expected_contacted` là số **kỳ vọng**, có thể không nguyên; không nên làm tròn thành số chuyển đổi đã quan sát rồi cộng vào KPI thực tế.

**Đừng nhầm `.resid` của `glm` với “số người liên hệ thực tế trừ dự đoán” một cách tự động.** Phương thức `augment.glm` thường trả **phần dư deviance**; nếu cần độ lệch số lượng theo nhóm, hãy tự tính `observed_contacted - expected_contacted` và ghi tên rõ ràng. Phần dư có cách định nghĩa khác nhau theo họ mô hình.

### 9.3. Dự đoán trên dữ liệu mới

Nếu mục tiêu là dự đoán cho hai kịch bản **chưa quan sát**, hãy dùng `newdata`:

~~~r
new_campaigns <- tibble(
  campaign_id = c("S01", "S02"),
  spend_million = c(3, 3),
  channel = factor(c("organic", "paid"),
                   levels = levels(campaigns$channel))
)

scenario_predictions <- broom::augment(
  fit_contact,
  newdata = new_campaigns,
  type.predict = "response"
) |>
  select(campaign_id, channel, spend_million, .fitted) |>
  rename(predicted_probability = .fitted)

print(scenario_predictions)
stopifnot(nrow(scenario_predictions) == 2L)
~~~

Các xác suất này là **dự đoán theo mô hình** cho mức chi 3 triệu VND, một cho organic và một cho paid. Chúng **không** chứng minh hiệu ứng nhân quả của kênh. Với dữ liệu mới **chưa có kết quả quan sát**, không có phần dư thực tế để tính; đừng mong `augment(newdata=...)` luôn có `.resid`.

Các biến phân loại trong `newdata` phải có **level phù hợp với lúc huấn luyện**; kênh hoàn toàn mới chưa từng thấy không thể được mô hình mã hóa một cách hợp lệ chỉ bằng việc thêm một tên mới.

## 10. Tổng hợp bảng hệ số từ nhiều mô hình

Lợi ích thực tế của broom là kết quả có thể **xếp thành bảng dài** để lọc, vẽ đồ thị hoặc xuất bản. Nhưng mỗi mô hình cần **nhãn thang đo riêng**. Dưới đây là bảng hệ số OLS (triệu VND) và bảng logistic sau khi mũ hóa (odds ratio):

~~~r
term_report <- bind_rows(
  broom::tidy(fit_value, conf.int = TRUE) |>
    mutate(
      model_id = "lm_value",
      outcome = "gross_value_million",
      estimate_scale = "linear_coefficient",
      unit = "million_VND",
      .before = 1
    ),
  broom::tidy(fit_contact, conf.int = TRUE,
              exponentiate = TRUE) |>
    mutate(
      model_id = "glm_contact",
      outcome = "contact_probability",
      estimate_scale = "odds_ratio",
      unit = "odds_multiplier",
      .before = 1
    )
) |>
  select(
    model_id, outcome, estimate_scale, unit, term,
    estimate, conf.low, conf.high, p.value
  )

print(term_report)

stopifnot(
  nrow(term_report) == 6L,
  length(unique(term_report$model_id)) == 2L
)
~~~

**Cách đọc bảng dài:**

- Mỗi mô hình có ba tham số: intercept, `spend_million`, `channelpaid`; tổng cộng **sáu dòng**.
- `estimate = 1.2` ở **OLS** (nếu có) mang thang **triệu VND** theo biến kết quả; `estimate = 1.2` ở **logistic đã mũ hóa** là **odds ratio**. Hai con số này **không cùng đơn vị để lấy trung bình hoặc so trực tiếp**.
- `p.value` và khoảng tin cậy phụ thuộc cách ước lượng, giả định mô hình và tập dữ liệu. Việc đưa chúng chung một bảng nhằm **trình bày**, không biến chúng thành các kiểm định có điều kiện giống nhau.
- `(Intercept)` ở hai mô hình cũng có ý nghĩa khác nhau; với odds ratio, intercept biểu diễn **odds cơ sở đã mũ hóa**, không phải xác suất cơ sở.

### 10.1. Gắn ý nghĩa cho từng `term`

Tên `channelpaid` có thể không thân thiện với người xem. Tạo từ điển nhãn để tránh báo nhầm:

~~~r
term_dictionary <- tibble(
  term = c("(Intercept)", "spend_million", "channelpaid"),
  term_label = c(
    "Mức cơ sở: organic, chi phí 0",
    "Chi phí triển khai tăng 1 triệu VND",
    "Paid so với organic, giữ nguyên chi phí"
  )
)

term_report_labeled <- term_report |>
  left_join(term_dictionary, by = "term") |>
  relocate(term_label, .after = term)

stopifnot(
  nrow(term_report_labeled) == nrow(term_report),
  !anyNA(term_report_labeled$term_label)
)
~~~

Với mô hình phức tạp hơn (tương tác, spline, các nhóm factor nhiều level), **không giả định** có đúng ba term hoặc mọi tên term đều biết trước. Nếu thêm mô hình vào báo cáo, từ điển nhãn phải cập nhật và kiểm tra tính đầy đủ.

### 10.2. Làm tròn để trình bày, không làm tròn dữ liệu tính toán

~~~r
term_report_display <- term_report_labeled |>
  mutate(
    estimate_display = round(estimate, 3),
    ci_low_display = round(conf.low, 3),
    ci_high_display = round(conf.high, 3),
    p_value_display = if_else(
      is.na(p.value), NA_character_,
      if_else(p.value < 0.001, "<0.001",
              format(round(p.value, 3), nsmall = 3))
    )
  ) |>
  select(model_id, term_label, estimate_scale,
         estimate_display, ci_low_display,
         ci_high_display, p_value_display)

print(term_report_display)
~~~

**Quan trọng:** bảng `term_report` giữ các giá trị số gốc; bảng `term_report_display` chỉ là **bản hiển thị**. Nếu đổi `p.value` thành chuỗi như `"<0.001"` thì không còn dùng cột đó để tính toán số học hay sắp xếp theo giá trị số. Không dùng `round()` trước khi so ngưỡng hoặc kết hợp kết quả.

## 11. So sánh nhiều mô hình: chỉ so khi cùng câu hỏi

Nếu cần so sánh hai mô hình về **cùng biến kết quả** `gross_value_million` trên **cùng 12 chiến dịch**, ta có thể tạo mô hình rút gọn:

~~~r
fit_value_reduced <- lm(
  gross_value_million ~ spend_million,
  data = campaigns
)

linear_comparison <- bind_rows(
  broom::glance(fit_value) |>
    mutate(model_id = "lm_with_channel", .before = 1),
  broom::glance(fit_value_reduced) |>
    mutate(model_id = "lm_spend_only", .before = 1)
) |>
  select(
    model_id, nobs, r.squared, adj.r.squared,
    sigma, AIC, BIC, df.residual
  )

print(linear_comparison)
stopifnot(
  nrow(linear_comparison) == 2L,
  all(linear_comparison$nobs == 12L)
)
~~~

Đây là so sánh **hợp ngữ cảnh hơn** so với việc lấy AIC của `lm` giá trị đơn so với `glm` liên hệ:

- **Cùng biến kết quả:** cả hai giải thích `gross_value_million`.
- **Cùng tập quan sát:** cùng 12 chiến dịch; nếu có NA khiến tập dùng khác, so sánh AIC/R² có thể không còn tương đương.
- **Cùng thước đo:** `r.squared` và `sigma` đều thuộc OLS trên cùng đơn vị triệu VND.
- **Có độ phức tạp khác nhau:** cần xem `adj.r.squared`, `AIC`/`BIC`, giả định và kiểm định phù hợp; **không chỉ chọn mô hình có R² cao nhất**.

Các chỉ số trong mẫu **không thay thế đánh giá ngoài mẫu**. Với dữ liệu đủ lớn, nên giữ tập kiểm tra hoặc dùng cross-validation phù hợp, đánh giá sai số dự đoán theo thời gian/nhóm. Nếu công việc là phân tích quan hệ nhân quả, điểm phù hợp dự đoán không giải quyết được vấn đề nhiễu và sai lệch chọn mẫu.

## 12. Gom bảng nhiều mô hình bằng danh sách

Khi phân tích nhiều biến kết quả hoặc phiên bản mô hình, có thể lưu **danh sách có tên**, rồi gom kết quả bằng `lapply()` của base R; không cần sao chép mã từng mô hình. Dưới đây là mẫu gom **bảng cấp mô hình** với mỗi phần tử một dòng:

~~~r
models <- list(
  lm_value = fit_value,
  glm_contact = fit_contact
)

many_model_glance <- bind_rows(
  lapply(names(models), function(id) {
    broom::glance(models[[id]]) |>
      mutate(model_id = id, .before = 1)
  })
)

stopifnot(
  nrow(many_model_glance) == length(models),
  setequal(many_model_glance$model_id, names(models))
)

print(many_model_glance |>
        select(model_id, nobs, AIC, BIC))
~~~

Với `tidy()`, cũng có thể lặp tương tự để thu bảng dài. Nhưng nếu các mô hình khác loại, hãy truyền **metadata thang đo riêng** trước khi `bind_rows()`, đặc biệt khi một mô hình được `exponentiate = TRUE` còn mô hình khác giữ hệ số gốc. Không có một lựa chọn `exponentiate` đúng cho mọi lớp mô hình.

### 12.1. Tổ chức ba bảng thay vì một bảng hỗn hợp

Một cấu trúc đầu ra rõ ràng thường gồm:

| Tên bảng | Khóa và grain | Cột chính | Mục đích |
| --- | --- | --- | --- |
| `model_terms` | `(model_id, term)` | `estimate`, `conf.low`, `conf.high`, `p.value`, `estimate_scale` | Hệ số và bất định |
| `model_metrics` | `model_id` | `nobs`, `AIC`, `BIC`, `r.squared` nếu áp dụng | Soát xét mức phù hợp và độ phức tạp |
| `model_predictions` | `(model_id, campaign_id)` | `observed`, `predicted`, `residual`, `prediction_scale` | Kiểm tra sai số theo quan sát |

**Không nối trực tiếp bảng term với bảng dự đoán theo `model_id` rồi tổng hợp tiền hoặc đếm số chiến dịch:** một mô hình có nhiều term và nhiều campaign nên phép nối tạo quan hệ **nhiều–nhiều**, làm nhân bản hàng. Chỉ ghép khi có mục tiêu cụ thể, đúng grain và kiểm soát cardinality.

Đối với báo cáo định kỳ, có thể bổ sung `run_id`, `data_snapshot`, `model_formula`, `family`, `link`, `software_version` và ngày chạy để tái lập kết quả. Việc thêm cột metadata **không thay thế** kiểm soát quyền truy cập dữ liệu nguồn.

## 13. Kiểm tra độ chính xác của bảng kết quả

Một bảng kết quả trông đẹp có thể bị sai khi dữ liệu đầu vào hoặc cách tổ chức đầu ra không nhất quán. Nên kiểm tra theo từng cấp.

### 13.1. Cấp dữ liệu và mô hình

- **Grain:** một chiến dịch mỗi hàng. Nếu cùng `campaign_id` có hai dòng, cần xác định có phải hai kỳ/phân khúc khác nhau hay lỗi trùng.
- **Giá trị thiếu:** `lm()/glm()` có thể loại dòng chứa NA tùy `na.action`. Khi đó `nobs` có thể thấp hơn `nrow(campaigns)` và `augment(data=...)` cần được kiểm tra kỹ.
- **Đếm nhị thức:** không âm; `contacted_sessions <= eligible_sessions`; không ép hàng không có phiên thành 0% mà không xác minh nguồn.
- **Biến phân loại:** factor levels và reference group nhất quán giữa huấn luyện và dự đoán.
- **Tập dự báo:** không dùng thông tin chỉ biết sau thời điểm dự đoán (data leakage).
- **Dữ liệu theo thời gian:** nếu chiến dịch/phân khúc lặp lại theo tháng, các hàng có thể tương quan; giả định độc lập cần được kiểm tra.

### 13.2. Cấp `tidy`

~~~r
# Những kiểm tra đơn giản với hai mô hình ví dụ.
stopifnot(
  nrow(broom::tidy(fit_value)) == length(coef(fit_value)),
  nrow(broom::tidy(fit_contact)) == length(coef(fit_contact)),
  !anyDuplicated(term_report[c("model_id", "term")]),
  all(c("lm_value", "glm_contact") %in% term_report$model_id)
)
~~~

Trong mô hình khác, `tidy()` có thể trả nhiều dòng hơn một tham số (chẳng hạn với nhiều thành phần mô hình) hoặc quy tắc tên term khác. Không dùng một `assert` minh họa cho hai mô hình này làm định luật cho mọi lớp.

Nếu `estimate`/`conf.low`/`conf.high` có `NA`, không tự `COALESCE` về 0: có thể do thiếu nhận dạng, thất bại hội tụ, điều kiện kiểm định không hỗ trợ, hoặc khoảng tin cậy chưa được yêu cầu. Nên xem cảnh báo mô hình và ghi trạng thái rõ ràng.

### 13.3. Cấp `glance`

- Kiểm tra `nrow(glance(model)) == 1` cho lớp mô hình mong đợi.
- Kiểm tra `nobs` có đúng tập dữ liệu được dùng không, đặc biệt khi có NA.
- Không so sánh `AIC` giữa biến kết quả khác nhau hoặc likelihood không tương thích.
- Không xem `R²` trong OLS là xác suất một dự đoán đúng; mô hình có R² cao vẫn có thể dự báo ngoài mẫu kém.
- Một mô hình `glm` có `deviance` không đồng nghĩa với `sigma` của OLS.

### 13.4. Cấp `augment`

~~~r
# Kiểm tra hình dạng và phân biệt từng khóa chiến dịch.
stopifnot(
  nrow(value_diagnostics) == nobs(fit_value),
  nrow(contact_diagnostics) == nobs(fit_contact),
  !anyDuplicated(value_diagnostics$campaign_id),
  !anyDuplicated(contact_diagnostics$campaign_id),
  all(is.finite(value_diagnostics$fitted_value_million)),
  all(is.finite(contact_diagnostics$predicted_probability))
)
~~~

Với **mô hình và dữ liệu ví dụ đầy đủ**, số dòng augment bằng 12. Trên dữ liệu thật có NA hoặc mô hình có quy tắc lọc riêng, phải lưu lại **danh sách ID được huấn luyện**, dùng `data`/`newdata` phù hợp, và ghép dự đoán bằng **khóa ổn định** chứ không dựa vào vị trí dòng. Đừng diễn giải một hàng bị loại khỏi tập huấn luyện là “phần dư bằng 0”.

## 14. Đọc kết quả thống kê một cách thận trọng

### 14.1. Khoảng tin cậy, kiểm định và điều kiện áp dụng

`broom` chỉ **chuyển đầu ra thành bảng**; nó **không sửa giả định của mô hình**. Các `p.value`/khoảng tin cậy từ `lm()` thường dựa trên giả định về dạng hàm, sai số, thiết kế và độc lập thích hợp. Nếu chiến dịch bị ảnh hưởng bởi cùng một sự kiện, lặp theo thời gian, khác phương sai hoặc có ngoại lệ mạnh, sai số chuẩn mặc định có thể thiếu tin cậy.

Với `glm(binomial)` trên dữ liệu tổng hợp, mỗi nhóm có `eligible_sessions` thử nghiệm và `contacted_sessions` thành công. Việc mô hình đếm nhị thức **không tự chứng minh** các phiên độc lập hay có cùng xác suất trong nhóm. Có thể tồn tại **overdispersion**, tương quan giữa các phiên/campaign hoặc sai lệch đo lường. Nếu có, cần cách đánh giá độ bất định phù hợp hơn; `tidy()` không tự phát hiện vấn đề.

### 14.2. Không gán ý nghĩa nhân quả cho hệ số hồi quy

Giả sử `term_report` hiển thị hệ số `spend_million` dương. Điều đó chỉ mô tả **mối liên hệ có điều kiện trong dữ liệu và mô hình đã nêu**. Chiến dịch có ngân sách cao có thể được ưu tiên ở thị trường nhu cầu lớn hơn, hoặc đội ngũ chỉ tăng ngân sách khi đã dự đoán nhu cầu cao. Để nói “tăng chi phí làm tăng liên hệ/giá trị đơn”, cần thiết kế thử nghiệm hoặc phương pháp suy luận nhân quả phù hợp và kiểm tra giả định.

### 14.3. Hệ số, dự đoán và quyết định là ba tầng khác nhau

| Tầng | Ví dụ câu hỏi | Bảng phù hợp |
| --- | --- | --- |
| Ước lượng quan hệ | Tăng 1 triệu VND chi phí gắn với thay đổi giá trị kỳ vọng thế nào? | `tidy(fit_value)` |
| Đánh giá mô hình | Mô hình giải thích và dự đoán trong mẫu ra sao? | `glance()` cùng `augment()`, thêm đánh giá ngoài mẫu |
| Quyết định kinh doanh | Có nên tăng ngân sách kênh paid không? | Cần thêm chi phí, lợi nhuận biên, bất định, dữ liệu thử nghiệm và rủi ro |

Không có hàm broom nào tự chuyển một hệ số thành **khuyến nghị hành động**. Vai trò của nó là giúp báo cáo **có cấu trúc, minh bạch và kiểm tra được**.

## 15. Mẫu báo cáo kết quả dành cho người ra quyết định

Một báo cáo tốt có thể tách ba phần rõ ràng:

**Bảng 1 — Hệ số và khoảng tin cậy:** trình bày `model_id`, `term_label`, `estimate_scale`, `estimate`, `conf.low`, `conf.high`, `p.value`. Ví dụ nhãn **“Hệ số OLS — triệu VND”** hoặc **“Odds ratio — không có đơn vị”**, không gộp thành một cột “tác động %” cho mọi mô hình.

**Bảng 2 — Tóm tắt mô hình:** trình bày `model_id`, `outcome`, `nobs`, các thống kê `glance()` phù hợp và ghi rõ mô hình nào dự đoán gì. Nếu so sánh mô hình, chỉ so khi cùng biến kết quả và tập quan sát phù hợp.

**Bảng 3 — Dự đoán và chẩn đoán:** thể hiện `campaign_id`, giá trị quan sát, giá trị dự đoán và phần dư trên **đúng thang của mô hình**. Với logistic, ghi xác suất dự đoán từ `type.predict="response"` thay vì dùng nhầm log-odds.

Mẫu diễn giải **không tự bịa số hệ số**:

> “Chúng tôi đã ước lượng hai mô hình trên **12 chiến dịch giả định**. Mô hình OLS mô tả giá trị đặt thuê gộp theo chi phí/kênh; mô hình binomial mô tả tỷ lệ phiên gửi liên hệ, với đầu ra hệ số và odds ratio được tách thang đo. Bảng `tidy` thể hiện ước lượng và bất định, `glance` trình bày chỉ số tổng thể, còn `augment` giúp kiểm tra dự đoán theo từng chiến dịch. Các kết quả chỉ minh họa quy trình báo cáo; không suy ra tác động nhân quả hay khả năng dự báo ngoài mẫu.”

Nếu phân tích dữ liệu thật, thay các thông tin minh họa bằng kết quả chạy đã xác minh; đính kèm phiên bản mô hình, thời điểm snapshot, kỳ quan sát, phương pháp và giới hạn.

## 16. Bài tập thực hành

Các bài tập dưới đây dùng **đúng dữ liệu 12 chiến dịch ở mục 3** và mô hình đã viết, trừ khi đề bài bổ sung một tình huống giả định. Hãy tự giải trước khi xem đáp án.

### Bài 1 — Chọn đúng hàm broom

Một nhóm phân tích cần ba bảng: (a) hệ số của từng biến và `p.value`, (b) R²/AIC/số quan sát của mô hình, (c) dự đoán và phần dư theo chiến dịch. Hãy chọn một hàm broom cho mỗi bảng, nêu **grain** và số dòng kỳ vọng của mỗi bảng trong hai mô hình ví dụ.

### Bài 2 — Không nhầm odds ratio với phần trăm xác suất

Một bảng `tidy(fit_contact, exponentiate=TRUE)` hiển thị OR giả định **1,20** ở `spend_million`. Một người viết: “Tăng chi phí thêm 1 triệu VND làm tỷ lệ liên hệ tăng 20 **điểm phần trăm**”. Câu nào sai? Hãy viết lại phát biểu đúng, nêu thêm ít nhất một giới hạn diễn giải.

### Bài 3 — Ghép bảng hệ số của hai mô hình

Vì sao nên thêm `model_id`, `outcome`, `estimate_scale` trước khi dùng `bind_rows()`? Trong ví dụ, vì sao `nrow(term_report) == 6`? Có được lấy trung bình `estimate` từ hai mô hình để báo “tác động chung” không?

### Bài 4 — Kiểm tra bảng `augment`

Chạy ý tưởng `augment(fit_contact, data=campaigns, type.predict="response")`. Cột `.fitted` đại diện cho điều gì? Nếu một chiến dịch có `eligible_sessions = 100` và `.fitted = 0.08`, `expected_contacted` bằng bao nhiêu? Đó có phải số phiên liên hệ đã quan sát không?

### Bài 5 — So sánh mô hình và tránh nhầm AIC

Bạn có (a) mô hình OLS dự đoán giá trị đặt thuê, (b) mô hình binomial dự đoán tỷ lệ liên hệ, (c) mô hình OLS rút gọn cũng dự đoán giá trị đặt thuê trên cùng 12 chiến dịch. Nên so sánh `AIC` và R² giữa những mô hình nào? Vì sao so AIC của (a) với (b) không có ý nghĩa lựa chọn cùng một mục tiêu?

### Bài 6 — Dữ liệu có giá trị thiếu

Giả sử một chiến dịch thiếu `gross_value_million` nên `lm()` chỉ dùng 11/12 dòng. Nếu đưa dự đoán vào bảng 12 chiến dịch bằng **vị trí hàng** mà không lưu khóa, điều gì có thể xảy ra? Hãy đề xuất cách xác minh quan sát được dùng và ghép kết quả an toàn.

### Bài 7 — Viết thông điệp phân tích

Viết đoạn tóm tắt tối đa bốn câu cho người quản lý: nêu **mục tiêu hai mô hình**, **ba bảng broom**, **sự khác nhau của thang đo**, và một giới hạn khiến chưa thể đưa ra khuyến nghị tăng ngân sách.

<details>
<summary>Đáp án và hướng tự đối chiếu</summary>

**Bài 1:** (a) `tidy()`, grain **term**; trong ví dụ **3 dòng/mô hình**. (b) `glance()`, grain **mô hình**, **1 dòng/mô hình** (các cột tùy lớp). (c) `augment()`, grain **chiến dịch**, dự kiến **12 dòng/mô hình** vì dữ liệu sạch và mỗi chiến dịch chỉ một hàng. Các con số là theo công thức mẫu, không phải quy luật cho mọi lớp mô hình.

**Bài 2:** Sai ở việc chuyển OR thành **20 điểm phần trăm** và ở từ **“làm”** hàm ý nhân quả. OR 1,20 nghĩa là **odds** cao hơn 20% cho mỗi 1 triệu VND chi phí tăng, **giữ kênh cố định**, dưới giả định mô hình; không xác định thay đổi xác suất bằng số điểm phần trăm khi chưa biết mức xác suất cơ sở. Ví dụ OR là giả định, không phải hệ số tính từ dữ liệu mẫu.

**Bài 3:** Cần metadata để phân biệt hệ số OLS (triệu VND) và OR logistic (hệ số nhân odds), biến kết quả và model. Hai mô hình có intercept, `spend_million` và `channelpaid` nên **3 + 3 = 6 dòng**. Không được trung bình các `estimate` khác đơn vị/thang đo; phải xác định một estimand chung và phương pháp thích hợp nếu thực sự muốn tổng hợp hiệu ứng.

**Bài 4:** Với `type.predict="response"`, `.fitted` là **xác suất dự đoán** liên hệ ở mức chiến dịch, không phải log-odds. `expected_contacted = 100 × 0.08 = 8` phiên kỳ vọng. Đây không phải số thực tế; số quan sát nằm ở `contacted_sessions`.

**Bài 5:** So sánh `fit_value` và `fit_value_reduced` có thể phù hợp vì cùng biến kết quả, mẫu và thang đo, song vẫn cần kiểm tra giả định/likelihood và đánh giá ngoài mẫu. `fit_contact` có biến kết quả và likelihood khác `fit_value`; lấy AIC giữa chúng để xếp hạng một nhiệm vụ dự báo là sai ngữ cảnh. R² OLS không có ý nghĩa so trực tiếp với một mô hình logistic khác outcome.

**Bài 6:** Nếu một hàng bị loại, ghép theo vị trí có thể **gán dự đoán của chiến dịch này sang chiến dịch khác**. Kiểm tra `nobs()`, `model.frame()`/danh sách ID được giữ, `na.action` và số dòng `augment()`. Giữ `campaign_id` trong dữ liệu phân tích, gắn dự đoán theo **khóa định danh**, không giả định số hàng và thứ tự luôn bất biến.

**Bài 7:** Mẫu: “Mô hình OLS mô tả giá trị đặt thuê gộp, còn mô hình binomial mô tả tỷ lệ phiên gửi liên hệ trên 12 chiến dịch giả định. `tidy()` lập bảng hệ số/khoảng tin cậy, `glance()` lập bảng chỉ số mô hình và `augment()` lập bảng dự đoán theo chiến dịch. Hệ số OLS là triệu VND, còn logistic có thể được báo dưới dạng OR; hai thang đo không cộng/trung bình trực tiếp. Vì dữ liệu quan sát nhỏ và chưa có thiết kế nhân quả hay kiểm tra ngoài mẫu, chưa thể khẳng định tăng chi phí sẽ làm tăng kết quả.”

</details>

## 17. Checklist trước khi đưa bảng mô hình vào báo cáo

- [ ] Viết rõ **câu hỏi kinh doanh, biến kết quả, biến giải thích và đơn vị quan sát**.
- [ ] Kiểm tra dữ liệu huấn luyện: khóa, NA, thời gian, số đếm nhị thức, định nghĩa nguồn và độ đầy đủ.
- [ ] Giữ factor levels/nhóm tham chiếu ổn định và ghi nhận công thức mô hình.
- [ ] Dùng `tidy()` cho **hệ số**, `glance()` cho **chỉ số mô hình**, `augment()` cho **quan sát**.
- [ ] Yêu cầu `conf.int=TRUE` khi cần khoảng tin cậy; kiểm tra cột thực có trong lớp mô hình.
- [ ] Ghi rõ `estimate_scale`: OLS là hệ số trên thang kết quả; `glm(binomial, logit)` là log-odds, hoặc OR khi `exponentiate=TRUE`.
- [ ] Không diễn giải **odds ratio** thành thay đổi **điểm phần trăm xác suất**.
- [ ] Không gọi `std.error` trong bảng OR đã mũ hóa là sai số chuẩn OR nếu chưa tự tính đúng thang.
- [ ] Dùng `type.predict="response"` khi cần **xác suất** từ GLM logit; kiểm tra `.resid` thuộc loại phần dư nào.
- [ ] Khi báo nhiều mô hình, gắn **model_id/outcome/unit/scale**, không trộn AIC khác outcome hoặc lấy trung bình hệ số khác thang.
- [ ] Kiểm tra `nobs`, số dòng bảng `tidy/glance/augment`, khóa ổn định và việc loại quan sát thiếu dữ liệu.
- [ ] Giữ bảng số gốc để tính toán; định dạng làm tròn chỉ ở tầng trình bày.
- [ ] Tách bảng term, bảng model và bảng prediction để tránh phép nối nhiều–nhiều gây nhân bản.
- [ ] Ghi độ bất định, giới hạn giả định, rủi ro overdispersion/tương quan và khả năng dự báo ngoài mẫu.
- [ ] Không suy luận **nhân quả** hay khuyến nghị tăng ngân sách chỉ từ bảng hệ số quan sát.

## 18. Ghi nhớ

**broom không thay đổi kết quả thống kê của mô hình; broom thay đổi cách chúng ta tổ chức và truyền đạt kết quả.** `tidy()` tạo bảng **mỗi term một dòng**, `glance()` tạo bảng **mỗi mô hình một dòng**, còn `augment()` tạo bảng **mỗi quan sát một dòng**. Ba bảng này phục vụ ba câu hỏi khác nhau nên không được ghép hoặc diễn giải như một loại dữ liệu duy nhất.

Trong mô hình OLS, `estimate` thường nằm trên thang của **biến kết quả**; trong mô hình logistic logit, hệ số gốc nằm trên thang **log-odds**, và `exponentiate=TRUE` đưa hệ số sang **odds ratio** chứ không sang xác suất. Khi tổng hợp nhiều mô hình, hãy giữ **nhãn mô hình, biến kết quả, đơn vị, thang đo, số quan sát và mức bất định**. Làm được như vậy, các đầu ra của R mới trở thành bằng chứng phân tích rõ ràng, có thể đối soát và hữu ích cho quyết định kinh doanh trong **DATA_ANALYTICS**.
