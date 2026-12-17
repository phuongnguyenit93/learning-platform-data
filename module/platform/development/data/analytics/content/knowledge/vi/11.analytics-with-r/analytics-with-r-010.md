# Sử dụng tidymodels cho tiền xử lý và đánh giá mô hình

## 1. Từ câu hỏi kinh doanh đến một quy trình mô hình hóa đáng tin

Trong **Data Analytics**, mô hình dự báo không chỉ là gọi hàm huấn luyện và xem độ chính xác. Một kết quả chỉ hữu ích khi người phân tích có thể giải thích **dữ liệu nào được phép dùng**, **quy trình tiền xử lý được học trên tập nào**, **mô hình được so sánh ra sao** và **năng lực dự báo trên dữ liệu chưa từng thấy được đánh giá như thế nào**.

Hệ sinh thái **tidymodels** trong R tổ chức những công việc đó thành các thành phần tương đối thống nhất: chia dữ liệu, tạo công thức tiền xử lý, khai báo mô hình, đóng gói workflow, đánh giá bằng resampling và đo chất lượng dự báo. Cách tổ chức này giúp tránh một lỗi nghiêm trọng: **tính trung vị, độ lệch chuẩn hoặc cách mã hóa trên toàn bộ dữ liệu trước khi chia train/test**, rồi tưởng rằng tập test vẫn độc lập.

Tình huống xuyên suốt bài: một nền tảng đặt thuê muốn dự đoán **checkout sẽ được xác nhận trong vòng 24 giờ hay không**, dựa trên thông tin có sẵn **ngay lúc checkout bắt đầu**. Dự báo có thể hỗ trợ ưu tiên kiểm tra trải nghiệm hoặc lập kế hoạch hỗ trợ khách; nó **không chứng minh** yếu tố nào gây ra chuyển đổi và không thay thế thử nghiệm nếu muốn đánh giá tác động của một can thiệp.

Sau bài học, bạn có thể:

1. Chuyển câu hỏi kinh doanh thành nhãn, đơn vị quan sát, thời điểm dự báo và tiêu chí đánh giá.
2. Dùng **rsample** chia train/test và tạo các fold đánh giá nội bộ.
3. Dùng **recipes** xử lý dữ liệu thiếu, biến phân loại, biến mới, biến hằng và chuẩn hóa số.
4. Dùng **parsnip** cùng **workflows** xây mô hình mà không để tiền xử lý rò rỉ sang tập kiểm tra.
5. Dùng **yardstick** đọc ROC-AUC, PR-AUC, accuracy, recall, specificity, confusion matrix và calibration.
6. Biết khi nào phải chuyển từ random split sang chia theo thời gian/khách hàng và khi nào cần tuning.

## 2. Các thành phần chính của tidymodels

| Thành phần | Nhiệm vụ | Câu hỏi nó trả lời |
| --- | --- | --- |
| **rsample** | Chia dữ liệu, tạo resample/fold | Sẽ học trên đâu và đánh giá trên quan sát nào? |
| **recipes** | Khai báo chuỗi tiền xử lý có thể học và áp dụng lại | Giá trị thiếu, biến phân loại và thang đo được xử lý như thế nào? |
| **parsnip** | Định nghĩa loại mô hình và engine | Học logistic regression, random forest hay mô hình khác bằng giao diện nào? |
| **workflows** | Gói recipe cùng đặc tả mô hình | Làm sao bảo đảm mỗi fold dùng đúng các bước xử lý? |
| **tune** | Đánh giá resampling, tìm tham số | Cấu hình nào thể hiện tốt hơn trên dữ liệu huấn luyện? |
| **yardstick** | Tính metric và tạo dữ liệu cho đường ROC/PR | Mô hình đúng ở khía cạnh nào và sai ở đâu? |
| **dials** | Khai báo miền giá trị tham số cần tối ưu | Tham số được tìm trên khoảng và thang đo nào? |

Một luồng làm việc cơ bản:

~~~mermaid
flowchart TD
    A["Câu hỏi kinh doanh + định nghĩa nhãn"] --> B["Xác nhận grain, thời điểm dự báo và dữ liệu đủ quan sát"]
    B --> C["Chia train/test trước khi học phép biến đổi"]
    C --> D["Khai báo recipe + model bằng workflow"]
    D --> E["Resampling trong train: fit recipe và model riêng mỗi fold"]
    E --> F["Chọn cấu hình/ngưỡng bằng dữ liệu train"]
    F --> G["Huấn luyện lại trên toàn train"]
    G --> H["Đánh giá holdout test một lần"]
    H --> I["Giải thích sai số, độ bất định và khả năng triển khai"]
    I --> J["Giám sát drift và chất lượng dữ liệu sau triển khai"]
~~~

**Phân biệt quan trọng:** một **recipe được định nghĩa** trước resampling chưa có nghĩa nó đã học trung vị hay độ lệch chuẩn. Khi workflow được fit trong từng fold, những tham số này phải được **ước lượng trên phần analysis của fold**, rồi mới áp dụng cho phần assessment. Nhờ đó, đánh giá không vô tình học thông tin từ dữ liệu đáng lẽ phải giữ lại.

## 3. Xác định đúng bài toán trước khi viết mã

Đối với ví dụ checkout:

| Thành phần | Quy ước trong bài |
| --- | --- |
| Đơn vị quan sát (grain) | Một dòng cho mỗi **checkout_id duy nhất** |
| Thời điểm dự báo | Khi checkout vừa bắt đầu |
| Nhãn | converted_24h = **yes** nếu có xác nhận booking hợp lệ trong 24 giờ tiếp theo; ngược lại **no** sau khi đã đủ quan sát |
| Biến đầu vào | Thiết bị, kênh thu hút, vùng, giá trị giỏ dự kiến, số lần xem trước checkout, giờ bắt đầu |
| Biến không dùng | Booking status sau checkout, confirmed_at, thời gian xác nhận, dữ liệu hỗ trợ phát sinh sau thời điểm dự báo |
| Tập đủ điều kiện | Checkout có đủ 24 giờ theo dõi và dữ liệu xác nhận đã được nhận/đối soát |
| Kiểu bài toán | **Phân loại nhị phân**; có thể xuất xác suất để xếp ưu tiên |
| Đơn vị đánh giá | Một checkout, không phải từng event hoặc từng payment attempt |

**Nhãn phải độc lập với cách lấy mẫu không đủ trưởng thành.** Nếu một checkout bắt đầu cách đây 20 phút, nhãn “chưa thấy xác nhận” chưa thể được quy thành **no trong 24 giờ**. Chỉ huấn luyện/đánh giá trên các checkout có kết quả đã đủ thời gian quan sát, hoặc thiết kế bài toán kiểm duyệt riêng.

Giả sử trong ví dụ một khách chỉ xuất hiện đúng một checkout. Khi dữ liệu thực có **nhiều checkout thuộc cùng khách**, các dòng không còn độc lập; cần xét chia theo khách hàng hoặc theo thời gian để tránh cùng một khách xuất hiện ở cả train và test, khiến chất lượng đánh giá bị lạc quan.

**Lưu ý về diễn giải:** dự báo được xác suất hoàn tất không có nghĩa biến “thiết bị App” là **nguyên nhân** làm khách hoàn tất. Dữ liệu quan sát có thể chứa yếu tố gây nhiễu, sự tự chọn kênh và thay đổi chính sách giá.

## 4. Tạo dữ liệu giả định bằng R để thực hành độc lập

Ví dụ dưới đây tạo **1.000 checkout giả định**. Các biến đầu vào được tạo theo phân phối đơn giản và nhãn được mô phỏng từ một công thức xác suất; **không sử dụng dữ liệu thật**. Số hàng, khóa và nhãn được kiểm tra bằng điều kiện, nhưng tỷ lệ chuyển đổi thực tế của bộ dữ liệu mô phỏng phụ thuộc seed đã đặt.

Cần cài gói **tidymodels** và tải các thành phần bằng library(tidymodels). Hệ sinh thái có thể cần cài đặt các engine bổ sung nếu người học chọn mô hình khác ở phần mở rộng.

~~~r
library(tidymodels)
library(dplyr)
library(ggplot2)

set.seed(2026)
n <- 1000L

device <- sample(
  c("app", "web"), n, replace = TRUE, prob = c(0.6, 0.4)
)
channel <- sample(
  c("organic", "paid", "referral", NA_character_),
  n, replace = TRUE, prob = c(0.46, 0.35, 0.14, 0.05)
)
region <- sample(
  c("north", "central", "south"),
  n, replace = TRUE, prob = c(0.3, 0.2, 0.5)
)
prior_views <- rpois(n, lambda = 3)
start_hour <- sample(0:23, n, replace = TRUE)
basket_true <- round(rlnorm(n, log(350000), 0.45) / 1000) * 1000

# Tạo nhãn từ đặc tính thật TRƯỚC khi mô phỏng lỗi thiếu dữ liệu.
linear_score <- -1.25 +
  0.50 * (device == "app") +
  0.40 * (!is.na(channel) & channel == "organic") +
  0.16 * log1p(prior_views) -
  basket_true / 700000 +
  0.15 * (region == "south")
probability <- plogis(linear_score)

converted_24h <- factor(
  ifelse(rbinom(n, size = 1, prob = probability) == 1, "yes", "no"),
  levels = c("yes", "no")
)

# Sau khi sinh nhãn, mô phỏng 60 checkout thiếu giá trị giỏ dự kiến.
basket_value_vnd <- as.numeric(basket_true)
basket_value_vnd[sample.int(n, size = 60)] <- NA_real_

checkouts <- tibble(
  checkout_id = sprintf("C%04d", seq_len(n)),
  started_at = as.POSIXct(
    "2026-10-01 00:00:00", tz = "Asia/Ho_Chi_Minh"
  ) + seq_len(n) * 3600,
  device, channel, region,
  basket_value_vnd, prior_views, start_hour, converted_24h
)

stopifnot(
  nrow(checkouts) == 1000L,
  !anyDuplicated(checkouts$checkout_id),
  sum(is.na(checkouts$basket_value_vnd)) == 60L,
  !anyNA(checkouts$converted_24h),
  identical(levels(checkouts$converted_24h), c("yes", "no"))
)

count(checkouts, converted_24h)
summary(checkouts$basket_value_vnd)
~~~

Trong dữ liệu giả định, thời gian bắt đầu kéo dài từ đầu tháng 10 sang tháng 11/2026. Nếu giả sử trích nguồn vào **15/12/2026** và tất cả sự kiện trước đó đã được đối soát, các checkout trong ví dụ có đủ 24 giờ quan sát. Trên dữ liệu sản xuất, **độ đầy đủ phải được xác nhận**, không suy từ ngày hệ thống hiện tại.

**Tại sao có biến missing?** Bài này cần tiền xử lý **basket_value_vnd** có NA, đồng thời **channel** có một tỷ lệ giá trị chưa được ghi. Không được thay NA bằng giá trị đã biết từ tương lai hoặc làm sạch riêng cho test dựa trên phân phối của test.

## 5. Chia dữ liệu: train, test và các fold bên trong train

Quy trình tổng quát:

1. Chọn trước các biến thực sự có sẵn tại thời điểm dự báo.
2. Tách một **test set** để đo năng lực trên dữ liệu chưa dùng chọn mô hình.
3. Trong **training set**, tạo các fold để đánh giá lựa chọn recipe/mô hình và, nếu cần, tinh chỉnh hyperparameter.
4. Chốt cấu hình, fit trên toàn training set, sau đó mới xem test.

Trong bộ dữ liệu mô phỏng, các quan sát được tạo theo giả định tương đối đồng nhất và không có khách lặp, nên minh họa **random stratified split** là phù hợp cho mục đích dạy tiền xử lý. Nó không mặc nhiên là lựa chọn tốt nhất khi dùng thực tế.

~~~r
# Loại cột ID và thời gian vì trong bài chúng không được chọn làm predictor.
# Đây là lựa chọn biến dựa trên thời điểm nghiệp vụ, không phải phép
# biến đổi "học" từ dữ liệu test.
model_data <- checkouts %>%
  select(
    converted_24h, device, channel, region,
    basket_value_vnd, prior_views, start_hour
  )

set.seed(2027)
split_obj <- initial_split(
  model_data, prop = 0.8, strata = converted_24h
)
train_data <- training(split_obj)
test_data  <- testing(split_obj)

# Chỉ resample bên trong TRAIN.
set.seed(2028)
folds <- vfold_cv(
  train_data, v = 5, strata = converted_24h
)

stopifnot(nrow(train_data) + nrow(test_data) == nrow(model_data))
count(train_data, converted_24h)
count(test_data, converted_24h)
~~~

**Stratification** giúp các tập có tỷ lệ nhãn yes/no gần nhau hơn trong ví dụ, nhưng **không loại bỏ sai lệch thời gian**, **không đảm bảo khách hàng tách biệt**, và **không sửa lỗi nhãn bị thiếu**.

**Quy tắc chống data leakage:** không chạy imputation, chuẩn hóa hoặc chọn đặc trưng trên toàn bộ checkouts rồi mới chia tập. Ngay cả những phép biến đổi “không giám sát” như lấy median hoặc standard deviation trên toàn bộ dữ liệu vẫn làm thông tin từ test đi vào quá trình xây mô hình.

## 6. Recipes: tiền xử lý là một quy trình được học từ train

Trong tidymodels, recipe khai báo chuỗi bước xử lý. Với dữ liệu ở trên, ta cần:

- **Imputation median:** điền biến số thiếu bằng trung vị **ước lượng trên train/fold**.
- **Unknown level:** biến giá trị phân loại thiếu thành nhãn riêng để giữ dòng thay vì xóa.
- **Novel level:** quy định cách xử lý giá trị phân loại chưa xuất hiện ở train nhưng có ở dữ liệu mới.
- **Dummy encoding:** đưa biến phân loại thành biến số phù hợp cho logistic regression.
- **Zero-variance removal:** bỏ predictor không biến thiên trong phần huấn luyện.
- **Normalization:** chuẩn hóa predictor số khi thích hợp.

~~~r
rec <- recipe(converted_24h ~ ., data = train_data) %>%
  step_impute_median(all_numeric_predictors()) %>%
  step_unknown(all_nominal_predictors(), new_level = "missing") %>%
  step_novel(all_nominal_predictors(), new_level = "new") %>%
  step_dummy(all_nominal_predictors()) %>%
  step_zv(all_predictors()) %>%
  step_normalize(all_numeric_predictors())

rec
~~~

**Tại sao thứ tự quan trọng?**

1. Điền thiếu của biến số trước khi chuẩn hóa để tránh mô hình hóa trên NA.
2. Tạo nhãn missing/novel cho biến phân loại trước khi biến chúng thành dummy.
3. Loại predictor không biến thiên sau khi tạo dummy, nhằm tránh cột dư thừa.
4. Chuẩn hóa trên tập số còn lại bằng tham số học từ phần training của từng fold.

Với mô hình logistic, dummy encoding là lựa chọn thông dụng. Với mô hình cây, một số engine xử lý biến phân loại trực tiếp; không nên sao chép cùng một recipe cho mọi thuật toán mà không xét nhu cầu của engine.

### Tránh prep dữ liệu toàn phần rồi mang đi cross-validation

Đây là **mẫu dễ gây lỗi**, không nên dùng cho đánh giá:

~~~r
# SAI về nguyên tắc đánh giá nếu học tiền xử lý trên toàn bộ model_data:
# leaked_recipe <- prep(rec, training = model_data)
# leaked_all <- bake(leaked_recipe, new_data = model_data)
# split_obj <- initial_split(leaked_all, prop = 0.8)
~~~

Ngược lại, khi dùng recipe **chưa prep** bên trong workflow rồi gọi fit_resamples(), workflow sẽ học các bước xử lý **riêng cho mỗi phần analysis** của fold. Các quan sát assessment chỉ được biến đổi bằng tham số đã học ở analysis.

### Cảnh báo về thiếu dữ liệu không ngẫu nhiên

Điền median là một giải pháp kỹ thuật, không phải bằng chứng rằng giá trị thực bằng median. Nếu việc thiếu basket_value_vnd phụ thuộc vào nhóm khách hoặc kết quả cần dự báo, mô hình có thể thiên lệch. Trước triển khai cần kiểm tra missing rate theo thời gian, thiết bị, vùng và outcome đã đủ quan sát; cân nhắc **cờ thiếu**, phương pháp imputation khác hoặc sửa pipeline dữ liệu nếu có cơ sở.

## 7. Parsnip và workflows: gói mô hình với recipe

Trong ví dụ, chọn **logistic regression** làm baseline dễ hiểu. Đây là mô hình phân loại xuất xác suất yes/no; không nên nhầm với một khẳng định quan hệ nhân quả.

~~~r
logit_spec <- logistic_reg(mode = "classification") %>%
  set_engine("glm")

logit_wf <- workflow() %>%
  add_recipe(rec) %>%
  add_model(logit_spec)

logit_wf
~~~

**Điểm mạnh của workflow:** người khác có thể kiểm tra một đối tượng chứa cả **quy tắc biến đổi** lẫn **đặc tả mô hình**. Khi fit, các biến dự báo mới đi qua đúng recipe đã khai báo, hạn chế việc analyst quên mã hóa biến hoặc dùng trung vị được tính từ bộ dữ liệu khác.

Điều đó **không bảo đảm mô hình tự động tốt**: workflow vẫn phải có nhãn đúng, biến đầu vào hợp lệ, split phù hợp và metric phù hợp với quyết định kinh doanh.

## 8. Resampling trên train: đánh giá mô hình ổn định hơn một lần chia

Khi dữ liệu huấn luyện chỉ được chia ngẫu nhiên một lần thành train/validation, kết quả có thể phụ thuộc vào may rủi của phép chia. **v-fold cross-validation** luân phiên dùng từng phần làm assessment và các phần còn lại làm analysis; nhờ đó có nhiều ước lượng hiệu suất.

Trong mỗi fold:

1. Recipe học median, mean/SD và các quy tắc mã hóa từ **analysis**.
2. Mô hình được huấn luyện trên analysis đã xử lý.
3. Chỉ sau đó mới dự đoán assessment bằng các tham số đã học.
4. Metric được tính trên assessment chưa tham gia học tham số.

~~~r
# levels của nhãn là c("yes", "no"); yardstick mặc định dùng
# level ĐẦU ("yes") là lớp sự kiện cho nhiều metric nhị phân.
cv_metrics <- metric_set(
  roc_auc, pr_auc, accuracy, sens, spec
)

set.seed(2029)
cv_result <- fit_resamples(
  logit_wf,
  resamples = folds,
  metrics = cv_metrics,
  control = control_resamples(save_pred = TRUE)
)

cv_summary <- collect_metrics(cv_result)
print(cv_summary)

# Dự đoán trên từng fold để phân tích lỗi hoặc kiểm tra chênh lệch.
cv_predictions <- collect_predictions(cv_result)
glimpse(cv_predictions)
~~~

collect_metrics() thường báo metric trung bình qua các fold cùng độ biến thiên/standard error theo thiết lập resampling. **Không nên diễn giải standard error giữa các fold là khoảng tin cậy tuyệt đối cho hiệu quả triển khai**: các fold không độc lập hoàn toàn, còn có thể tồn tại drift và sai lệch chọn mẫu.

**Không so mô hình dựa trên fold có điểm đẹp nhất.** Khi thử nhiều recipe/engine/hyperparameter, nên dùng cùng chiến lược resampling để so sánh, tránh đổi cách chia dữ liệu mỗi lần và không lặp đi lặp lại các quyết định theo test set.

## 9. Chọn metric theo quyết định kinh doanh

Với một mô hình dự đoán checkout confirmed, accuracy cao chưa chắc hữu ích. Nếu chỉ 10% checkout chuyển đổi, mô hình **luôn dự đoán no** có accuracy 90% nhưng **không tìm ra khách nào có khả năng chuyển đổi**.

| Metric | Ý nghĩa | Khi đặc biệt hữu ích | Giới hạn |
| --- | --- | --- | --- |
| **Accuracy** | Tỷ lệ dự đoán nhãn đúng tại một ngưỡng | Hai lớp tương đối cân bằng, chi phí lỗi gần nhau | Dễ đánh lừa khi nhãn lệch |
| **Sensitivity / recall** | Trong số checkout thật sự yes, bao nhiêu được nhận ra? | Không muốn bỏ sót nhóm mục tiêu | Tăng recall có thể làm tăng false positive |
| **Specificity** | Trong số checkout thật sự no, bao nhiêu được nhận ra? | Muốn hạn chế gắn sai nhóm no thành yes | Không cho biết hiệu quả tìm lớp yes khi hiếm |
| **Precision** | Trong số checkout dự báo yes, bao nhiêu thật sự yes? | Chỉ có ngân sách chăm sóc một nhóm nhỏ | Phụ thuộc tỷ lệ yes trong quần thể |
| **ROC-AUC** | Khả năng xếp hạng yes cao hơn no theo mọi ngưỡng | So khả năng phân biệt tổng quát | Có thể trông tốt dù precision của lớp hiếm thấp |
| **PR-AUC** | Tóm tắt precision–recall qua các ngưỡng | Lớp yes hiếm, quan tâm hiệu suất xác định yes | Phụ thuộc tỷ lệ nền của lớp yes |
| **Log loss/Brier score** | Mức phù hợp của xác suất dự báo | Sử dụng xác suất để ra quyết định, dự báo năng lực | Cần xem calibration, không chỉ một số tổng |

**Event level đặc biệt quan trọng.** Trong yardstick, nhiều metric nhị phân mặc định coi **mức factor đầu tiên** là sự kiện tích cực. Ta đã đặt:

~~~r
levels(checkouts$converted_24h)
# "yes" "no"  -> yes là lớp mục tiêu cho sens, roc_auc, pr_auc.
~~~

Nếu factor có levels c("no", "yes") mà không đổi event_level, một phép tính có thể đo khả năng nhận diện **no** thay vì yes. Một cách khác là truyền **event_level = "second"** tại nơi metric hỗ trợ; điều quan trọng là nhất quán với cột xác suất lớp mục tiêu.

### Confusion matrix: phép tính thủ công để tự kiểm

Giả sử trên **12 checkout độc lập** và một ngưỡng dự báo đã chọn:

| Thực tế / Dự báo | Dự báo yes | Dự báo no | Tổng thực tế |
| --- | ---: | ---: | ---: |
| **Thực tế yes** | **TP = 4** | **FN = 2** | 6 |
| **Thực tế no** | **FP = 1** | **TN = 5** | 6 |
| **Tổng dự báo** | 5 | 7 | 12 |

Ta có:

\[
\begin{aligned}
\text{Accuracy}&=\frac{TP+TN}{N}=\frac{4+5}{12}=75\%,\\
\text{Precision}&=\frac{TP}{TP+FP}=\frac{4}{5}=80\%,\\
\text{Recall}&=\frac{TP}{TP+FN}=\frac{4}{6}\approx66{,}67\%,\\
\text{Specificity}&=\frac{TN}{TN+FP}=\frac{5}{6}\approx83{,}33\%.
\end{aligned}
\]

ROC-AUC và PR-AUC **không thể suy ra chỉ từ một confusion matrix tại một ngưỡng**; chúng cần điểm/xác suất liên tục để xét nhiều ngưỡng. Các chỉ số trên chỉ minh họa cách kiểm tra một confusion matrix, **không phải kết quả đã chạy** của mô hình trên 1.000 checkout.

## 10. Đánh giá holdout test sau khi chốt workflow

Sau khi quyết định dùng recipe và mô hình, fit trên **toàn bộ train_data** và đánh giá một lần trên **test_data**. Test không được dùng để chọn trung vị, threshold, feature, hyperparameter hay lựa chọn trong nhiều thử nghiệm lặp đi lặp lại.

~~~r
final_fit <- fit(logit_wf, data = train_data)

test_predictions <- bind_cols(
  test_data %>% select(converted_24h),
  predict(final_fit, new_data = test_data, type = "prob"),
  predict(final_fit, new_data = test_data, type = "class")
)

# Xác suất của lớp yes và nhãn dự đoán dùng cùng một factor level.
glimpse(test_predictions)

# Metric lớp: cần .pred_class.
print(
  metric_set(accuracy, sens, spec)(
    test_predictions,
    truth = converted_24h,
    estimate = .pred_class
  )
)

# Metric xác suất: truyền xác suất của lớp yes (factor đầu tiên).
print(
  metric_set(roc_auc, pr_auc)(
    test_predictions,
    truth = converted_24h,
    .pred_yes
  )
)

conf_mat(
  test_predictions,
  truth = converted_24h,
  estimate = .pred_class
)
~~~

Các con số đánh giá trong bước này sẽ do R tính khi người học chạy mã. **Không tự ghi một accuracy hay AUC cố định** cho dữ liệu mô phỏng khi chưa chạy, vì thay đổi phiên bản gói, seed hoặc chiến lược phân chia có thể thay đổi kết quả.

Nếu phát hiện mô hình hoạt động kém, không nên điều chỉnh vô hạn rồi xem lại test mỗi lần. Cần **trở lại CV trong train** để nghiên cứu nguyên nhân; nếu test đã được dùng lặp lại để lựa chọn, hãy xem xét tạo một tập đánh giá mới thực sự chưa bị khai thác.

## 11. Trực quan hóa ROC, precision–recall và xác suất

Một AUC đơn lẻ không cho thấy mô hình sai ở ngưỡng nào. Có thể vẽ hai loại đường:

~~~r
roc_data <- roc_curve(
  test_predictions,
  truth = converted_24h,
  .pred_yes
)
pr_data <- pr_curve(
  test_predictions,
  truth = converted_24h,
  .pred_yes
)

autoplot(roc_data) + ggtitle("ROC trên holdout test")
autoplot(pr_data) + ggtitle("Precision–Recall trên holdout test")
~~~

- **ROC:** trục hoành là false positive rate (1 − specificity), trục tung là true positive rate (sensitivity).
- **Precision–Recall:** có ích khi sự kiện yes hiếm hoặc ngân sách xử lý dự báo yes bị giới hạn. Đường baseline precision gắn với tỷ lệ yes trong bộ dữ liệu đánh giá.
- **AUC lớn** có nghĩa khả năng phân biệt/xếp hạng tốt hơn trong đánh giá tương ứng; nó **không đảm bảo xác suất 0,8 thực sự đúng khoảng 80%**.

### Calibration: xác suất 0,7 có đáng tin như 70%?

Nếu doanh nghiệp dùng xác suất để dự trù số booking, lên kế hoạch nhân sự hoặc phân bổ ưu tiên chăm sóc, cần kiểm tra **calibration**. Một cách sơ bộ là chia các checkout theo khoảng xác suất và so sánh:

\[
\text{Tỷ lệ yes quan sát trong nhóm} \quad\text{so với}\quad
\text{xác suất yes dự báo trung bình trong nhóm}.
\]

~~~r
calibration_table <- test_predictions %>%
  mutate(
    prob_bin = cut(
      .pred_yes,
      breaks = seq(0, 1, by = 0.2),
      include.lowest = TRUE
    ),
    actual_yes = converted_24h == "yes"
  ) %>%
  group_by(prob_bin) %>%
  summarise(
    n = n(),
    mean_predicted = mean(.pred_yes),
    observed_yes_rate = mean(actual_yes),
    .groups = "drop"
  )

print(calibration_table)

# Brier score cho lớp yes: càng nhỏ càng tốt.
brier_yes <- mean(
  (
    as.integer(test_predictions$converted_24h == "yes") -
    test_predictions$.pred_yes
  )^2
)
print(brier_yes)
~~~

Đây là kiểm tra **mô tả sơ bộ**, không phải chứng minh calibration hoàn hảo. Các nhóm có n nhỏ sẽ biến động mạnh; cách chia bin và khoảng bất định cũng ảnh hưởng diễn giải. Nếu muốn hiệu chỉnh xác suất, phương pháp calibration phải được học trên **dữ liệu huấn luyện/validation thích hợp**, không fit theo tập test đang dùng để báo chất lượng cuối.

## 12. Ngưỡng ra quyết định và chi phí kinh doanh

Một mô hình xác suất và một **quy tắc hành động** là hai lớp quyết định khác nhau.

Giả sử nhóm vận hành có thể gửi hỗ trợ cho một phần nhỏ checkout có nguy cơ **không** hoàn tất. Nếu dự báo p(yes), họ có thể ưu tiên những checkout có **p(yes) thấp**. Nhưng ngưỡng can thiệp phù hợp phụ thuộc vào:

- Chi phí liên hệ một khách, thời gian và năng lực của đội hỗ trợ.
- Lợi ích thực của can thiệp, **không phải** chỉ xác suất không chuyển đổi.
- Tổn thất khi bỏ sót hoặc liên hệ nhầm.
- Số khách trong mỗi ngày/nhóm và biến động tỷ lệ nền theo thời gian.

Ví dụ, với ngưỡng phân loại yes từ 0,5 xuống 0,35, recall của lớp yes **thường tăng** và false positive **có thể tăng**. Tuy nhiên, không nên mặc định ngưỡng 0,35 là tối ưu. Hãy chọn ngưỡng bằng **dự đoán ngoài fold trong train** và hàm chi phí/giới hạn ngân sách đã xác định, sau đó giữ cố định để đánh giá test.

Điều quan trọng hơn: mô hình dự báo ai ít có khả năng mua **không đồng nghĩa** xác định ai sẽ **tăng chuyển đổi khi được gọi hỗ trợ**. Nếu cần quyết định nên can thiệp cho ai, có thể cần thử nghiệm/uplift modeling hoặc nghiên cứu nhân quả, thay vì coi propensity score là tác động can thiệp.

## 13. Mở rộng: tuning hyperparameter bằng resampling

Baseline logistic regression dùng engine **glm** không cần hyperparameter trong ví dụ. Khi dùng hồi quy có regularization, ta có thể thử nhiều mức **penalty** bằng **tune** và **dials**, vẫn giữ recipe nằm trong workflow.

Khối dưới là **tùy chọn**, cần cài thêm engine **glmnet** nếu chưa có. Nó tiếp nối các biến train_data, folds và rec ở các phần trước:

~~~r
# install.packages("glmnet") # Chỉ chạy khi cần, ngoài ví dụ chính.

penalized_spec <- logistic_reg(
  penalty = tune(), mixture = 1, mode = "classification"
) %>%
  set_engine("glmnet")

penalized_wf <- workflow() %>%
  add_recipe(rec) %>%
  add_model(penalized_spec)

# penalty dùng thang log10; khoảng -4 đến -1 là 1e-4 đến 1e-1.
penalty_grid <- grid_regular(
  penalty(range = c(-4, -1)),
  levels = 4
)

set.seed(2030)
tuned_result <- tune_grid(
  penalized_wf,
  resamples = folds,
  grid = penalty_grid,
  metrics = metric_set(roc_auc, pr_auc),
  control = control_grid(save_pred = TRUE)
)

collect_metrics(tuned_result)
best_penalty <- select_best(tuned_result, metric = "pr_auc")
best_wf <- finalize_workflow(penalized_wf, best_penalty)
best_wf
~~~

**Ý nghĩa:** mọi tổ hợp penalty được đánh giá trên cùng hệ thống fold trong train. Tham số tốt nhất theo **PR-AUC** có thể khác lựa chọn tốt nhất theo **ROC-AUC**. Việc chọn metric cần bám vào quyết định và tỷ lệ lớp mục tiêu, không chỉ chọn chỉ số cho giá trị đẹp.

Sau khi chốt best_wf, fit trên toàn train và đánh giá **một lần trên test**, tương tự phần 10. Nếu cần so nhiều lựa chọn mô hình cùng lúc mà muốn đánh giá không thiên lệch của **quy trình chọn mô hình**, nên cân nhắc nested resampling hoặc một holdout hoàn toàn độc lập.

## 14. Chia dữ liệu theo thời gian hoặc theo khách khi triển khai thực tế

Random split với stratification là minh họa hữu ích khi dữ liệu gần giống phân phối độc lập, nhưng dễ quá lạc quan với các bài toán có **phụ thuộc thời gian** hoặc **đối tượng xuất hiện nhiều lần**.

### Nếu mô hình dự báo checkout trong tương lai

Giả sử huấn luyện bằng tháng 10–11 để triển khai tháng 12. Khi đó nên đánh giá trên **khoảng thời gian tương lai** so với train, để mô phỏng điều kiện triển khai. Trong R, có thể sắp xếp trước khi tạo **initial_time_split**:

~~~r
# Ví dụ minh họa CHIẾN LƯỢC CHIA khác, không dùng thay vào
# các code block của quy trình random split đang thực hành.
ordered_data <- checkouts %>% arrange(started_at)
time_split <- initial_time_split(ordered_data, prop = 0.8)
time_train <- training(time_split)
time_test  <- testing(time_split)

stopifnot(
  max(time_train$started_at) <= min(time_test$started_at)
)
~~~

Nếu dùng time split, các biến đầu vào vẫn phải là thông tin có sẵn tại thời điểm dự báo. Khi cross-validation bên trong train, nên chọn **rolling/sliding resampling tôn trọng thứ tự thời gian** nếu dữ liệu thực có drift; không tự động dùng vfold ngẫu nhiên rồi cho rằng mô hình đã được kiểm tra theo điều kiện triển khai.

### Nếu nhiều checkout thuộc cùng khách

Một người có thể có hành vi ổn định qua nhiều checkout. Nếu checkout của cùng người được chia sang cả train và test, mô hình có thể hưởng lợi từ dấu hiệu nhận diện cá nhân, khiến test đo không đúng bài toán “dự báo cho khách chưa gặp”.

Nếu mục tiêu đánh giá **khả năng dự báo trên khách mới**, hãy dùng cơ chế **chia theo nhóm khách hàng (group split/group resampling)**, sau đó kiểm tra không có customer_id nằm trong cả hai tập. Nếu mục tiêu thực tế là dự báo lần checkout tiếp theo của khách đã biết, cách đánh giá theo thời gian có thể phù hợp hơn. **Cách chia phải mô phỏng câu hỏi triển khai**, không có một split tốt nhất cho mọi tình huống.

### Đặc trưng phát sinh sau thời điểm dự báo

Ví dụ các cột **confirmed_at**, **booking_status cuối ngày**, **refund_flag phát sinh sau đơn**, **thời gian hỗ trợ sau checkout**, **số lần đặt thuê trong 30 ngày tiếp theo** sẽ làm rò rỉ kết quả nếu dùng để dự báo ngay lúc checkout bắt đầu. Một mô hình có AUC rất cao nhờ các biến này là **mô hình không dùng được tại thời điểm cần ra quyết định**.

## 15. Diễn giải sai số, độ ổn định và rủi ro khi dùng mô hình

Đánh giá tổng thể trên test là cần thiết nhưng **chưa đủ** để vận hành một mô hình đáng tin.

| Khía cạnh | Câu hỏi kiểm tra | Công cụ/cách làm |
| --- | --- | --- |
| **Baseline** | Có tốt hơn dự báo luôn theo lớp đa số hoặc tỷ lệ nền không? | So accuracy, PR-AUC, log loss/Brier với baseline |
| **Phân khúc** | Hiệu suất thay đổi theo App/Web, vùng, nhóm giá trị giỏ không? | Tính metric/tỷ lệ sai trên nhóm có đủ mẫu |
| **Drift** | Phân phối kênh, thiết bị, basket và tỷ lệ yes có thay đổi theo thời gian không? | Báo cáo theo kỳ, PSI/thống kê phân phối khi phù hợp |
| **Missingness** | Dữ liệu đầu vào thiếu tăng lên sau một bản phát hành sản phẩm không? | Theo dõi mức thiếu và nhóm lỗi tiền xử lý |
| **Calibration** | Xác suất dự báo có phản ánh tần suất quan sát được không? | Bảng calibration, Brier, phân tích theo xác suất |
| **Lỗi quyết định** | False positive và false negative gây chi phí gì? | Confusion matrix và phân tích theo ngưỡng |
| **Khả năng tái lập** | Người khác có thể chạy lại cùng phiên bản không? | Lưu seed, package version, recipe/workflow, split, data snapshot |
| **Rủi ro dữ liệu** | Có cột nhạy cảm, thông tin cá nhân hay ID trong mô hình/log không? | Data contract, phân quyền, tối thiểu hóa dữ liệu |

Không nên coi một mô hình có AUC cao là đã chứng minh tác động kinh doanh. Trước khi dùng để điều khiển quy trình, cần đánh giá **quyết định thực tế** trên dữ liệu mới, kiểm tra chi phí sai lệch và, nếu áp dụng can thiệp, thử nghiệm đo **tác động của can thiệp**.

### Vì sao coefficient của logistic regression không phải bằng chứng nhân quả?

Hệ số có thể mô tả mối liên hệ có điều kiện giữa predictor và log-odds dự báo, **trong cấu trúc mô hình và dữ liệu được chọn**. Nếu yếu tố chưa quan sát ảnh hưởng đồng thời device và conversion, hệ số device có thể bị nhiễu. Ngoài ra các bước dummy hóa/chuẩn hóa làm diễn giải hệ số phụ thuộc thang đo và mức tham chiếu. Vì vậy, báo cáo nên nói **“mô hình dự báo dựa trên biến X”**, không kết luận **“thay đổi X sẽ khiến conversion tăng Y%”** khi chưa có thiết kế xác định nhân quả.

## 16. Các lỗi thường gặp với tidymodels

| Lỗi | Hậu quả | Cách phòng tránh |
| --- | --- | --- |
| Điền NA trên toàn bộ dữ liệu trước khi chia | Train học phân phối của test | Đặt step_impute_* trong recipe của workflow |
| Tính mean/SD toàn bảng rồi chuẩn hóa | Đánh giá bị rò rỉ dữ liệu | Để step_normalize học trong mỗi fold |
| Tạo outcome từ sự kiện chưa đủ 24 giờ | Gán khách chưa có đủ thời gian thành no | Chỉ dùng cohort đủ quan sát, chốt watermark |
| Dùng biến phát sinh sau lúc dự báo | Mô hình có thành tích giả rất cao | Lập danh sách feature as-of checkout start |
| Quên thứ tự factor positive class | Recall/AUC có thể đo nhầm lớp | Kiểm tra levels và event_level |
| Dùng accuracy duy nhất khi lớp yes hiếm | Có thể không nhận ra lớp quan trọng | Xem PR-AUC, recall, precision, calibration |
| Chọn threshold theo test | Holdout mất tính độc lập | Chọn bằng CV trong train, test chỉ báo cuối |
| Dùng một khách ở cả train/test khi bài toán là khách mới | Rò rỉ đặc trưng cá nhân | Group split và kiểm tra ID chồng lấn |
| Dùng vfold ngẫu nhiên để chứng minh dự báo tương lai | Không mô phỏng drift | Time split và rolling/sliding resampling phù hợp |
| Xem kết quả trên một fold tốt nhất | Quá lạc quan | Báo trung bình, biến thiên các fold và holdout |
| Tự suy metric từ dữ liệu không cùng grain | Precision/recall và mẫu số sai | Một checkout hợp lệ một dòng, nhãn đúng |
| Dùng AUC như thước đo tác động của can thiệp | Nhầm tương quan với nhân quả | Đánh giá can thiệp bằng thiết kế thích hợp |

## 17. Bài tập thực hành

### Đề bài

Một nhóm phân tích muốn dự báo **một booking sẽ được xác nhận trong 48 giờ hay không**. Đây là **bài tập độc lập** với 1.000 checkout giả định ở trên.

Tại thời điểm lấy dữ liệu, nhóm có:

| Trường | Có trước lúc dự báo? | Ghi chú |
| --- | --- | --- |
| device | Có | App/Web |
| acquisition_channel | Có | Có một số NULL |
| expected_amount_vnd | Có | Có một số giá trị thiếu |
| previous_bookings | Có nếu tính từ lịch sử trước thời điểm bắt đầu | Cần cắt theo as-of |
| booking_confirmed_at | Không | Chỉ có khi booking đã xác nhận |
| support_tickets_next_48h | Không | Thông tin phát sinh sau lúc dự báo |
| converted_48h | Nhãn tương lai | Chỉ xác định khi đủ 48 giờ theo dõi |

Nhóm có 600 checkout hoàn chỉnh, trong đó 120 yes. Sau khi giữ lại một test set độc lập, mô hình tại một ngưỡng tạo confusion matrix có **TP = 24, FP = 12, FN = 16, TN = 148** trên 200 checkout test.

Hãy trả lời:

1. Biến nào không được đưa vào predictors khi dự báo ngay lúc bắt đầu? Vì sao?
2. Trong recipe, nên xử lý biến thiếu và phân loại như thế nào? Phép tính median phải học ở đâu khi đánh giá CV?
3. Với confusion matrix đã cho, tính accuracy, precision, recall và specificity.
4. Nếu chỉ 20% checkout là yes, tại sao accuracy không phải metric duy nhất?
5. Nếu mỗi khách có nhiều booking, cần điều chỉnh cách chia train/test thế nào khi muốn đánh giá trên khách mới?
6. Đề xuất một cách đánh giá xác suất trước khi dùng mô hình để lập kế hoạch hỗ trợ.

### Tự đối chiếu

1. **booking_confirmed_at** và **support_tickets_next_48h** không có ở thời điểm bắt đầu, nên không dùng làm predictor. **converted_48h** là nhãn, không phải feature. **previous_bookings** chỉ được tính từ sự kiện xảy ra **trước** thời điểm dự báo.
2. Có thể dùng **step_impute_median** cho expected_amount_vnd và **step_unknown + step_novel + step_dummy** cho acquisition_channel, đặt trong recipe của workflow. Mỗi fold học median và tham số khác chỉ từ **analysis** của fold, không từ assessment.
3. Tổng \(N=24+12+16+148=200\). **Accuracy = (24+148)/200 = 86%**. **Precision = 24/(24+12) = 66,67%**. **Recall = 24/(24+16) = 60%**. **Specificity = 148/(148+12) = 92,5%**.
4. Mô hình luôn dự báo no trên tập có 20% yes đạt khoảng **80% accuracy** nhưng recall của lớp yes bằng 0. Cần xét thêm precision, recall, PR-AUC, ROC-AUC và calibration tùy chi phí kinh doanh.
5. Nếu mục tiêu dự báo trên **khách mới**, chia theo **customer_id** để một khách không xuất hiện trong cả train/test; nếu dự báo theo thời gian, kiểm tra thêm yếu tố thời gian và drift.
6. Dùng xác suất dự báo ở **validation/test thích hợp**, lập bảng so sánh tỷ lệ yes quan sát với xác suất trung bình theo nhóm dự báo, kèm cỡ mẫu; hoặc kiểm tra **Brier score** và phân tích calibration. Không hiệu chỉnh ngưỡng/calibration bằng cách lặp đi lặp lại trên test cuối.

**Nhắc lại:** bài tập đã cho số liệu confusion matrix để luyện công thức; không được gán các metric 86%, 66,67%, 60%, 92,5% này cho mô hình ở ví dụ 1.000 checkout trước đó.

## 18. Checklist trước khi bàn giao mô hình tidymodels

- [ ] Đã chốt câu hỏi kinh doanh, nhãn, thời điểm dự báo, grain và quy tắc đủ thời gian quan sát.
- [ ] Feature chỉ chứa thông tin **có sẵn tại thời điểm dự báo**, không có outcome/leakage.
- [ ] Mỗi checkout và nhãn được xây từ nguồn đã xác minh, có xử lý trùng và dữ liệu đến muộn.
- [ ] Train/test được chia **trước khi học imputation, normalization, encoding hoặc feature selection**.
- [ ] Chiến lược chia mô phỏng điều kiện triển khai: random, thời gian hoặc nhóm khách tùy bài toán.
- [ ] Recipe xử lý thiếu, biến phân loại, giá trị mới và biến không biến thiên có lý do.
- [ ] Recipe và parsnip model được đóng gói trong workflow để fit riêng từng fold.
- [ ] Có resampling trong train với seed/quy tắc tái lập và metric phù hợp.
- [ ] Positive class và cột xác suất dùng trong ROC/PR được xác định nhất quán.
- [ ] Có so baseline, kiểm tra confusion matrix, PR-AUC/ROC-AUC và calibration khi dùng xác suất.
- [ ] Threshold/hyperparameter được chọn bằng train/CV, **không tối ưu theo test cuối**.
- [ ] Có báo cáo tử/mẫu số, số lớp yes/no, metric, mức biến thiên và phân khúc quan trọng.
- [ ] Mô hình đã được kiểm tra trên tập giữ lại độc lập, không chỉ tập train.
- [ ] Có kế hoạch giám sát drift, tỷ lệ thiếu và chất lượng dự báo sau triển khai.
- [ ] Kết luận phân biệt **dự báo** với **tác động nhân quả**, không khuyến nghị can thiệp chỉ dựa trên tương quan.
- [ ] Lưu phiên bản code, dữ liệu/snapshot, seed, engine, package và workflow để có thể kiểm tra lại.

**Ghi nhớ:** Lợi ích lớn của **tidymodels** không phải một lệnh giúp mô hình chính xác hơn, mà là cách xây một **quy trình tiền xử lý và đánh giá có thể kiểm tra lại**. Chia dữ liệu trước, học mọi phép biến đổi trong đúng phần huấn luyện, đánh giá nhiều fold bằng metric phù hợp rồi mới mở tập test. Khi kết hợp kết quả đó với định nghĩa nghiệp vụ, độ đầy đủ dữ liệu và giới hạn suy luận, mô hình R mới là nền tảng đáng tin cho phân tích và quyết định kinh doanh.
