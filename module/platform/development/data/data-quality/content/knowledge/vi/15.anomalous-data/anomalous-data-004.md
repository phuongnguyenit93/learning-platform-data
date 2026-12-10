# Sử dụng điểm chuẩn hóa và độ lệch tuyệt đối trung vị

## Mục tiêu học tập

Sau bài học này, người học có thể:

1. Phân biệt **dữ liệu bất thường (anomaly/outlier)** với **dữ liệu sai** và lỗi chất lượng đã có quy tắc xác định.
2. Giải thích **điểm chuẩn hóa Z-score**, trung bình, độ lệch chuẩn mẫu, **trung vị (median)** và **độ lệch tuyệt đối trung vị (Median Absolute Deviation, MAD)**.
3. Tính từng bước Z-score và **modified Z-score**, phân biệt MAD thô với MAD đã nhân hệ số hiệu chỉnh.
4. Hiểu vì sao điểm cực đoan có thể làm trung bình và độ lệch chuẩn tăng, gây **masking** khi dùng Z-score thông thường.
5. Thiết kế đúng **đơn vị quan sát, cohort, baseline, cửa sổ thời gian, cutoff** và điều kiện đủ dữ liệu.
6. Xử lý rõ ràng trường hợp **NULL, giá trị không hợp lệ, trùng cửa sổ, độ lệch chuẩn bằng 0, MAD bằng 0 và baseline quá nhỏ**.
7. Thực hành **PostgreSQL** để profiling, tính `AVG`, `STDDEV_SAMP`, `percentile_cont`, MAD và hai loại Z-score trên một tập dữ liệu có thể chạy lại.
8. Hiện thực các phép tính bằng **Java 17**, đối chiếu số liệu SQL và phân loại kết quả thành `REVIEW`, `IN_RANGE`, `UNKNOWN`.
9. Giám sát, kiểm chứng và điều tra cảnh báo mà không tự xóa hoặc “sửa” giá trị cực đoan chưa có bằng chứng.

## 1. Phát hiện bất thường nằm ở đâu trong DATA_QUALITY?

Mục tiêu của module **DATA_QUALITY** là đánh giá dữ liệu theo **độ đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và tính kịp thời**, không chỉ kiểm tra kiểu dữ liệu. Một số lỗi có thể xác định bằng quy tắc cứng, nhưng có những điểm **đúng kiểu, đúng miền** mà vẫn khác đáng kể hành vi thường thấy.

Ví dụ, hệ thống bán lẻ đếm số giao dịch thành công của một cửa hàng trong các cửa sổ năm phút:

~~~text
100, 102, 98, 101, 99, 100, 103, 97, 104, 150
~~~

Chín cửa sổ đầu quanh 100. Cửa sổ cuối có 150 giao dịch. Giá trị 150 có thể là:

- **Lưu lượng thật** trong chương trình khuyến mại.
- Sự kiện giao dịch bị **gửi lại**, chưa deduplicate.
- Bước aggregation **cộng hai lần**.
- Cửa sổ sai múi giờ hoặc bị gộp nhầm.
- Định nghĩa `successful_transaction_count` vừa thay đổi.
- Một hiện tượng bất thường thực sự cần điều tra nhưng không phải lỗi chất lượng dữ liệu.

Chỉ nhìn dãy số không thể kết luận 150 là sai. Phát hiện outlier nên tạo **tín hiệu REVIEW có thể kiểm toán**, sau đó đối chiếu chứng cứ nghiệp vụ.

> **Điểm anomaly là phép đo sự khác biệt với nhóm tham chiếu, không phải xác suất bản ghi sai.** Giá trị bất thường có thể đúng và hợp lệ; dữ liệu sai nhưng lặp lại thường xuyên vẫn có thể được coi là “bình thường” về mặt thống kê.

### 1.1. Phân biệt các tình huống

| Tình huống | Ví dụ | Kiểm tra phù hợp |
|---|---|---|
| Sai miền giá trị | Số giao dịch `-4` | Validity: số đếm phải không âm |
| Sai định dạng | Chuỗi `NaN` trong trường integer | Parse/format validation |
| Thiếu quan sát | Một cửa sổ kỳ vọng không có dữ liệu | Completeness và heartbeat/manifest |
| Trùng quan sát | Hai record cùng `source, window_start` | Uniqueness/idempotency |
| Bất thường đơn biến | Số giao dịch 150 thay vì khoảng 100 | Z-score, MAD, ngưỡng có hiệu chỉnh |
| Bất thường có điều kiện | 150 bình thường khi flash sale, lạ trong đêm | Baseline theo bối cảnh |
| Bất thường nhiều chiều | Số lượng, đơn giá và tổng tiền không khớp | Quy tắc chéo hoặc mô hình đa biến |
| Bất thường kéo dài | 20 cửa sổ liên tiếp đều tăng nhẹ | Trend/change point/chuỗi thời gian |

Trong bài này, trọng tâm là **outlier đơn biến** với Z-score và MAD. Các phép đo không tự thay thế reconciliation SQL, kiểm tra khóa, đối chiếu tổng tiền hay xác nhận nguồn dữ liệu.

## 2. Quy định grain và nhóm so sánh trước khi tính điểm

Một phép tính thống kê đúng trên **sai tập dữ liệu** vẫn dẫn tới cảnh báo sai. Hãy xác nhận hợp đồng đo trước khi triển khai.

**Ví dụ hợp đồng minh họa:**

~~~text
metric_name          = successful_transaction_count
source_system        = SHOP_A
grain                = one logical row per 5-minute event-time window
business_key         = (source_system, window_start)
unit                 = transactions / 5 minutes
valid_domain         = integer >= 0
time_reference       = UTC instant; business time derives explicitly
eligible_baseline    = finalized comparable windows
baseline_version     = recorded and reproducible
score_output         = statistical signal; not auto-correction
~~~

### 2.1. Những câu hỏi cần trả lời

1. Một hàng là **một giao dịch**, **một cửa sổ**, hay **một ngày**? Không trộn các grain.
2. Số liệu có đếm **sự kiện logic phân biệt** hay đếm số message, kể cả retry?
3. Một cửa sổ có thể có nhiều lần cập nhật; bản nào là **final**?
4. Hai nguồn có cùng thang số lượng không?
5. Có khác biệt theo **giờ, thứ, mùa, chiến dịch, tenant, trạng thái nguồn** không?
6. Baseline có chứa quan sát đang được kiểm tra, hoặc dữ liệu **tương lai** không?
7. Có đủ quan sát, và bao nhiêu trong số đó không thể đánh giá?
8. Cần phát hiện điểm **quá cao**, **quá thấp**, hay cả hai?
9. Kết quả `REVIEW` tác động thế nào đến cảnh báo/công bố?

**Ví dụ sai:** gộp một cửa hàng thường có 10 giao dịch và một cửa hàng thường có 1.000 giao dịch vào cùng baseline; sự khác biệt bình thường giữa hai cửa hàng bị xem là outlier.

### 2.2. Không được đưa mọi raw value vào baseline

Loại khỏi phép tính thống kê cho đến khi xác minh:

- `NULL` hoặc blank: **MISSING**, không phải 0.
- `NaN`, text tùy ý: **INVALID_FORMAT**.
- Count âm: **INVALID_DOMAIN**.
- Hai hàng cùng business key: **DUPLICATE_WINDOW/CONFLICT**.
- Cửa sổ chưa đủ thời gian kết thúc hoặc watermark: **PENDING**.
- Metric từ định nghĩa cũ chưa chuyển đổi: **INCOMPATIBLE_VERSION**.

Các hàng bị loại vẫn phải có trong **báo cáo chất lượng đầu vào**. Không được báo pipeline đạt 100% chỉ vì đã bỏ mọi hàng xấu trước khi tính Z-score.

## 3. Z-score cổ điển: trung bình và độ lệch chuẩn

### 3.1. Trung bình

Với \(n\) giá trị có thể so sánh \(x_1,\dots,x_n\):

\[
\bar{x}=\frac{\sum_{i=1}^{n}x_i}{n}.
\]

Đây là trung tâm theo tổng. Mỗi giá trị, kể cả cực lớn, đều tác động lên \(\bar{x}\).

### 3.2. Độ lệch chuẩn mẫu

\[
s=\sqrt{\frac{1}{n-1}\sum_{i=1}^{n}(x_i-\bar{x})^2},
\qquad n\ge2.
\]

Bài học sử dụng **độ lệch chuẩn mẫu** tương ứng hàm `STDDEV_SAMP` của PostgreSQL. Nếu dữ liệu được xem là toàn bộ tổng thể, định nghĩa `STDDEV_POP` dùng mẫu số \(n\), không phải \(n-1\).

Điều quan trọng là **thống nhất định nghĩa** với dashboard và Java. Hai hệ thống dùng sample và population SD có thể cho score khác nhau.

### 3.3. Điểm Z-score

\[
Z_i=\frac{x_i-\bar{x}}{s}, \qquad s>0.
\]

- \(Z_i=0\): bằng trung bình.
- \(Z_i>0\): cao hơn trung bình.
- \(Z_i<0\): thấp hơn trung bình.
- \(|Z_i|\) lớn: xa trung bình theo đơn vị độ lệch chuẩn.

Một quy tắc minh họa là đánh dấu \(\lvert Z_i\rvert>3\). Đây **không** phải ngưỡng phổ quát và không tự biến Z-score thành xác suất lỗi. Nếu dữ liệu không gần phân phối chuẩn, cách diễn giải “ba sigma” thường gặp có thể không phù hợp.

### 3.4. Điều kiện không thể chia

Nếu \(n<2\), độ lệch chuẩn mẫu không xác định. Nếu mọi giá trị bằng nhau thì \(s=0\), phép tính Z-score chia cho 0 cũng không xác định. **Không tự gán Z=0** cho mọi điểm khi gặp trường hợp này rồi gọi chúng là bình thường.

## 4. Tính Z-score bằng tay trên mười cửa sổ

Bộ dữ liệu:

~~~text
100, 102, 98, 101, 99, 100, 103, 97, 104, 150
~~~

Số quan sát \(n=10\); tổng \(\sum x_i=1054\).

\[
\bar{x}=\frac{1054}{10}=105{,}4.
\]

Tổng bình phương các độ lệch quanh mean:

\[
\sum (x_i-105{,}4)^2=2252{,}4.
\]

Do đó:

\[
s=\sqrt{\frac{2252{,}4}{9}}
\approx15{,}820.
\]

Điểm của giá trị 150:

\[
Z(150)=\frac{150-105{,}4}{15{,}820}
\approx2{,}819.
\]

Nếu dùng \(|Z|>3\), **150 không bị gắn cờ**.

### 4.1. Hiện tượng masking

Tại sao cảm giác “150 cao hơn nhóm rất nhiều” nhưng Z chỉ 2,819?

- Chín giá trị đầu có mean khoảng **100,444**.
- Sample SD của riêng chín giá trị đầu khoảng **2,297**.
- Thêm 150 làm mean tăng thành **105,4** và sample SD thành **15,820**.

Chính quan sát cực đoan **kéo trung bình và làm phình độ lệch chuẩn**. Khoảng cách từ 150 tới trung tâm bị chia cho một mẫu số đã tăng mạnh. Đây là một dạng **masking**.

Kết quả không có nghĩa công thức Z-score sai. Công thức đang mô tả đúng **tập mười điểm**, nhưng tập này đã chứa điểm nghi ngờ. Nếu mục tiêu là phát hiện outlier, có thể cần một baseline bền vững hơn hoặc baseline độc lập từ lịch sử.

## 5. Trung vị và Median Absolute Deviation

### 5.1. Trung vị

Sắp mười số theo thứ tự tăng:

~~~text
97, 98, 99, 100, 100, 101, 102, 103, 104, 150
~~~

Vì có số quan sát chẵn, median là trung bình hai giá trị giữa:

\[
m=\frac{100+101}{2}=100{,}5.
\]

Trung vị không bị kéo lên tương ứng với độ lớn 150 như trung bình.

### 5.2. MAD thô

Định nghĩa **Median Absolute Deviation**:

\[
\operatorname{MAD}_{raw}
=\operatorname{median}\left(|x_i-m|\right).
\]

Tính từng độ lệch tuyệt đối:

| \(x_i\) | \(|x_i-100,5|\) |
|---:|---:|
| 100 | 0,5 |
| 102 | 1,5 |
| 98 | 2,5 |
| 101 | 0,5 |
| 99 | 1,5 |
| 100 | 0,5 |
| 103 | 2,5 |
| 97 | 3,5 |
| 104 | 3,5 |
| 150 | 49,5 |

Sắp độ lệch tuyệt đối:

~~~text
0,5, 0,5, 0,5, 1,5, 1,5, 2,5, 2,5, 3,5, 3,5, 49,5
~~~

Median của dãy độ lệch là:

\[
\operatorname{MAD}_{raw}=\frac{1{,}5+2{,}5}{2}
=\mathbf{2{,}0}.
\]

MAD thấp dù có một điểm cách trung vị 49,5 vì phần lớn quan sát nằm gần trung vị.

### 5.3. “MAD” có thể chỉ hai đại lượng khác nhau

Không nhầm lẫn:

- **Median Absolute Deviation:** median của độ lệch tuyệt đối quanh median.
- **Mean Absolute Deviation:** mean của độ lệch tuyệt đối quanh một trung tâm.

Bài này chỉ dùng **Median Absolute Deviation**. Trong metric và code nên đặt tên `mad_raw` hoặc `median_absolute_deviation` để tránh nhập nhằng.

### 5.4. MAD đã hiệu chỉnh theo chuẩn

Một số tài liệu/phần mềm trả:

\[
\operatorname{MAD}_{scaled}
\approx1{,}4826\times\operatorname{MAD}_{raw}.
\]

Hệ số khoảng **1,4826** khiến MAD đã hiệu chỉnh tương ứng với độ lệch chuẩn trong trường hợp phân phối chuẩn lý tưởng theo tính chất tiệm cận.

Trong ví dụ:

\[
\operatorname{MAD}_{scaled}
\approx1{,}4826\times2{,}0=2{,}9652.
\]

Đây **không phải** một phép biến dữ liệu thành phân phối chuẩn. Khi dùng thư viện, phải biết hàm trả MAD thô hay MAD đã scaled.

## 6. Modified Z-score dựa trên MAD

### 6.1. Công thức với MAD thô

\[
M_i=
\frac{0{,}6745(x_i-m)}
{\operatorname{MAD}_{raw}},
\qquad \operatorname{MAD}_{raw}>0.
\]

Hệ số 0,6745 được làm tròn từ một hằng số hiệu chỉnh thường dùng cho phân phối chuẩn.

Có thể dùng dạng xấp xỉ tương đương:

\[
M_i\approx
\frac{x_i-m}{1{,}4826\times\operatorname{MAD}_{raw}}.
\]

**Không được áp cả hai hệ số cùng lúc.** Nếu thư viện đã trả `MAD_scaled`, dùng \((x_i-m)/MAD_{scaled}\), không tiếp tục nhân 0,6745.

### 6.2. Tính cho 150

\[
M(150)=\frac{0{,}6745(150-100{,}5)}{2}
=\frac{0{,}6745\times49{,}5}{2}
\approx\mathbf{16{,}694}.
\]

Nếu ngưỡng minh họa là \(|M|>3,5\), điểm 150 được đánh dấu **REVIEW**.

Tính cho 104:

\[
M(104)=\frac{0{,}6745(104-100{,}5)}{2}
\approx\mathbf{1{,}180}.
\]

Giá trị 104 không bị gắn cờ theo ngưỡng trên.

### 6.3. So sánh hai phương pháp

| Thành phần | Z-score cổ điển | Modified Z-score |
|---|---|---|
| Trung tâm | Mean 105,4 | Median 100,5 |
| Độ phân tán | Sample SD ≈15,820 | MAD raw =2,0 |
| Giá trị 150 | Z ≈2,819 | M ≈16,694 |
| Ngưỡng minh họa | \(|Z|>3\) | \(|M|>3,5\) |
| Gắn cờ 150? | **Không** | **Có** |
| Mức nhạy với một giá trị rất lớn | Trung bình/SD dễ bị kéo | Median/MAD bền vững hơn trong ví dụ |

**Bền vững hơn** không có nghĩa **không thể sai**. MAD còn nhạy với nhóm so sánh không đồng nhất, phân phối nhiều đỉnh, các thay đổi có tính hệ thống, và trường hợp MAD bằng 0.

### 6.4. Không diễn giải score thành xác suất sai

- \(|M|=16,694\) **không** có nghĩa xác suất lỗi bằng 16,694%.
- \(|Z|=2,819\) **không** có nghĩa bản ghi chính xác 97,181%.
- Hai ngưỡng 3 và 3,5 là **heuristic**, phải backtest theo metric, số mẫu và mức chấp nhận cảnh báo.
- Với hàng triệu phép kiểm tra, số lượng cảnh báo giả có thể rất lớn dù dữ liệu bình thường.

## 7. Bộ dữ liệu thực hành gồm 13 hàng raw

Giả sử một nguồn `SHOP_A` gửi số giao dịch thành công cho từng cửa sổ năm phút trong ngày **09/12/2026**, theo UTC.

| raw_id | Giờ UTC | count_raw | Kết quả về dữ liệu đầu vào |
|---|---|---:|---|
| R01 | 09:00 | `100` | VALID |
| R02 | 09:05 | `102` | VALID |
| R03 | 09:10 | `98` | VALID |
| R04 | 09:15 | `101` | VALID |
| R05 | 09:20 | `99` | VALID |
| R06 | 09:25 | `100` | VALID |
| R07 | 09:30 | `103` | VALID |
| R08 | 09:35 | `97` | VALID |
| R09 | 09:40 | `104` | VALID |
| R10 | 09:45 | `150` | VALID, cần REVIEW theo MAD |
| R11 | 09:50 | `NULL` | MISSING_VALUE |
| R12 | 09:55 | `NaN` | INVALID_FORMAT |
| R13 | 10:00 | `-4` | INVALID_NEGATIVE |

Đây là **13 raw rows**, nhưng chỉ **10 giá trị numeric hợp lệ** được dùng minh họa Z-score và MAD.

### 7.1. Kết quả tính mong đợi

| Chỉ tiêu | Kết quả |
|---|---:|
| Số raw rows | 13 |
| Số giá trị hợp lệ | 10 |
| Thiếu giá trị | 1 |
| Sai định dạng | 1 |
| Âm sai miền | 1 |
| Mean của 10 giá trị | 105,4 |
| Sample SD | ≈15,820 |
| Median | 100,5 |
| MAD raw | 2,0 |
| R10 Z-score | ≈2,819 |
| R10 modified Z | ≈16,694 |
| Số cảnh báo với \(|Z|>3\) | 0 |
| Số cảnh báo với \(|M|>3,5\) | 1 |

**Lưu ý:** R10 là dữ liệu **VALID** xét theo miền số đếm nhưng có `anomaly_decision=REVIEW`. R11–R13 không có score vì không thỏa điều kiện đầu vào. Không đưa `NULL` thành 0 rồi gọi đó là một quan sát thật.

### 7.2. Các tầng trạng thái không nên nhập làm một

~~~text
RAW VALIDITY:
    VALID, MISSING_VALUE, INVALID_FORMAT, INVALID_NEGATIVE

SCORE QUALITY:
    SCORED, INSUFFICIENT_SAMPLE,
    STDDEV_UNDEFINED_OR_ZERO, MAD_UNDEFINED_OR_ZERO

ANOMALY DECISION:
    REVIEW, IN_RANGE, UNKNOWN

INVESTIGATION:
    PENDING, EXPECTED_BUSINESS_SPIKE,
    CONFIRMED_DATA_ERROR, FALSE_ALARM
~~~

Một điểm không bị gắn cờ không chứng minh các nghiệp vụ liên quan đều chính xác. Một điểm REVIEW cũng chưa phải lỗi thật.

## 8. PostgreSQL: tạo dữ liệu raw

Ví dụ chạy trên PostgreSQL với **bảng tạm**. Raw được giữ ở dạng text để có thể thấy NULL, text lỗi và số âm trước khi ép kiểu.

~~~sql
CREATE TEMP TABLE dq_anomaly_raw (
    raw_id TEXT PRIMARY KEY,
    source_system TEXT NOT NULL,
    window_start TIMESTAMPTZ NOT NULL,
    count_raw TEXT,
    UNIQUE (source_system, window_start)
);

INSERT INTO dq_anomaly_raw
  (raw_id, source_system, window_start, count_raw)
VALUES
 ('R01','SHOP_A','2026-12-09 09:00:00+00','100'),
 ('R02','SHOP_A','2026-12-09 09:05:00+00','102'),
 ('R03','SHOP_A','2026-12-09 09:10:00+00','98'),
 ('R04','SHOP_A','2026-12-09 09:15:00+00','101'),
 ('R05','SHOP_A','2026-12-09 09:20:00+00','99'),
 ('R06','SHOP_A','2026-12-09 09:25:00+00','100'),
 ('R07','SHOP_A','2026-12-09 09:30:00+00','103'),
 ('R08','SHOP_A','2026-12-09 09:35:00+00','97'),
 ('R09','SHOP_A','2026-12-09 09:40:00+00','104'),
 ('R10','SHOP_A','2026-12-09 09:45:00+00','150'),
 ('R11','SHOP_A','2026-12-09 09:50:00+00',NULL),
 ('R12','SHOP_A','2026-12-09 09:55:00+00','NaN'),
 ('R13','SHOP_A','2026-12-09 10:00:00+00','-4');
~~~

**Giả định của ví dụ:** một `(source_system,window_start)` chỉ có một record logic ở snapshot. Khóa UNIQUE ngăn duplicate ngay tại bảng tạm; production thường cần lưu **mọi delivery attempt** trong raw bất biến, rồi phát hiện duplicate ở tầng đánh giá thay vì từ chối/loại mất bằng chứng.

### 8.1. Thực hành profiling trước parse

~~~sql
SELECT
    COUNT(*) AS raw_rows,
    COUNT(*) FILTER (
      WHERE count_raw IS NULL OR BTRIM(count_raw) = ''
    ) AS missing_or_blank,
    COUNT(*) FILTER (
      WHERE BTRIM(count_raw) ~ '^-[0-9]+$'
    ) AS negative_text,
    COUNT(*) FILTER (
      WHERE BTRIM(count_raw) = 'NaN'
    ) AS literal_nan
FROM dq_anomaly_raw;
~~~

Kết quả: 13 raw, 1 missing, 1 text negative, 1 `NaN`. Đây mới là **profiling ban đầu**, chưa phải kiểm tra mọi dạng invalid của hệ thống thực.

### 8.2. Parse an toàn và ghi reason code

Hợp đồng minh họa chấp nhận **1–9 chữ số ASCII**, số không âm. Độ dài tối đa 9 bảo đảm chuỗi đã qua regex nằm trong miền integer PostgreSQL. Production có thể cần kiểu `BIGINT`, giới hạn nghiệp vụ và nguồn cấu hình riêng.

~~~sql
CREATE TEMP VIEW dq_anomaly_evaluated AS
WITH normalized AS (
    SELECT
        raw_id,
        source_system,
        window_start,
        NULLIF(BTRIM(count_raw), '') AS count_text
    FROM dq_anomaly_raw
),
checked AS (
    SELECT
        n.*,
        COALESCE(
            count_text ~ '^[0-9]{1,9}$',
            FALSE
        ) AS count_shape_ok
    FROM normalized AS n
)
SELECT
    raw_id,
    source_system,
    window_start,
    count_text,
    CASE
      WHEN count_text IS NULL THEN 'MISSING_VALUE'
      WHEN count_text ~ '^-[0-9]+$'
        THEN 'INVALID_NEGATIVE'
      WHEN NOT count_shape_ok THEN 'INVALID_FORMAT'
      ELSE 'VALID'
    END AS data_status,
    CASE
      WHEN count_shape_ok THEN count_text::integer
    END AS transaction_count
FROM checked;
~~~

**Vì sao phải kiểm tra shape trước CAST?** Với R12 `"NaN"`, `count_raw::integer` trực tiếp có thể ném lỗi và làm hỏng truy vấn. Với R13, dấu âm không thuộc contract. Những giá trị này cần kết quả kiểm soát riêng chứ không tham gia baseline.

### 8.3. Đối soát số lượng theo loại lỗi

~~~sql
SELECT
    COUNT(*) AS raw_rows,
    COUNT(*) FILTER (
      WHERE data_status = 'VALID'
    ) AS valid_rows,
    COUNT(*) FILTER (
      WHERE data_status = 'MISSING_VALUE'
    ) AS missing_rows,
    COUNT(*) FILTER (
      WHERE data_status = 'INVALID_FORMAT'
    ) AS invalid_format_rows,
    COUNT(*) FILTER (
      WHERE data_status = 'INVALID_NEGATIVE'
    ) AS invalid_negative_rows
FROM dq_anomaly_evaluated;
~~~

Kết quả:

~~~text
raw_rows              = 13
valid_rows            = 10
missing_rows          = 1
invalid_format_rows   = 1
invalid_negative_rows = 1
~~~

\[
13=10+1+1+1.
\]

Nếu một hệ thống chỉ báo `valid_rows=10` mà không cho thấy ba hàng bị loại, đó là **lỗi về khả năng quan sát và mẫu số**.

### 8.4. Cửa sổ hoàn toàn không gửi hàng

Giả sử không có R11 thay vì R11 có NULL: phép đo `count_raw IS NULL` **không phát hiện** cửa sổ 09:50 mất hoàn toàn. Cần một **danh sách expected windows** từ lịch vận hành/manifest đã xác nhận rồi `LEFT JOIN` tới tập nhận.

Đừng mặc định cửa sổ không có hàng = **0 giao dịch** khi nguồn chưa có hợp đồng phát zero-count event.

## 9. PostgreSQL: thống kê mean, sample SD và median

~~~sql
SELECT
    source_system,
    COUNT(*) AS n_valid,
    ROUND(AVG(transaction_count::numeric), 3)
        AS mean_value,
    ROUND(STDDEV_SAMP(transaction_count::numeric), 3)
        AS sample_stddev,
    ROUND((
      percentile_cont(0.5) WITHIN GROUP (
        ORDER BY transaction_count::double precision
      )
    )::numeric, 3) AS median_value,
    MIN(transaction_count) AS min_value,
    MAX(transaction_count) AS max_value
FROM dq_anomaly_evaluated
WHERE data_status = 'VALID'
GROUP BY source_system;
~~~

Dự kiến:

~~~text
source_system = SHOP_A
n_valid       = 10
mean_value    = 105.400
sample_stddev = 15.820
median_value  = 100.500
min_value     = 97
max_value     = 150
~~~

**Tại sao `percentile_cont`?** Với số lượng chẵn, phép tính dùng nội suy, trung vị của 10 điểm là trung bình điểm thứ 5 và 6. `percentile_disc` có thể cho một điểm quan sát cụ thể, không tương đương nếu n chẵn. Java của bài sẽ dùng cùng định nghĩa trung vị.

## 10. PostgreSQL: tính MAD qua hai bước trung vị

Để có MAD, trước tiên tính trung vị của count cho mỗi nhóm nguồn; sau đó lấy trung vị của **độ lệch tuyệt đối** quanh trung vị đó.

~~~sql
WITH valid AS (
    SELECT
        raw_id,
        source_system,
        transaction_count::double precision AS x
    FROM dq_anomaly_evaluated
    WHERE data_status = 'VALID'
),
medians AS (
    SELECT
        source_system,
        percentile_cont(0.5) WITHIN GROUP (
            ORDER BY x
        ) AS median_x
    FROM valid
    GROUP BY source_system
),
deviations AS (
    SELECT
        v.source_system,
        v.raw_id,
        v.x,
        m.median_x,
        ABS(v.x - m.median_x) AS abs_deviation
    FROM valid AS v
    JOIN medians AS m
      ON m.source_system = v.source_system
)
SELECT
    source_system,
    COUNT(*) AS n_valid,
    ROUND(MIN(median_x)::numeric, 3) AS median_x,
    ROUND((
      percentile_cont(0.5) WITHIN GROUP (
        ORDER BY abs_deviation
      )
    )::numeric, 3) AS mad_raw
FROM deviations
GROUP BY source_system;
~~~

Dự kiến:

~~~text
source_system = SHOP_A
n_valid = 10
median_x = 100.500
mad_raw = 2.000
~~~

Không dùng trung bình các độ lệch tuyệt đối thay cho **median absolute deviation**, và không tự nhân 1,4826 nếu bài đang yêu cầu MAD **thô**.

### 10.1. Xem cụ thể từng độ lệch

Dùng lại ba CTE `valid`, `medians`, `deviations` ở trên, thay SELECT cuối:

~~~sql
SELECT
    raw_id,
    x,
    median_x,
    abs_deviation
FROM deviations
ORDER BY abs_deviation, raw_id;
~~~

Giá trị R10 có `abs_deviation=49.5`; phần còn lại không quá 3,5. Dòng mã SQL này minh họa rằng bước MAD **không xóa R10 khỏi tập**, mà đánh giá độ phân tán bền vững hơn trên chính tập đó.

## 11. PostgreSQL: Z-score và modified Z-score trên cùng tập

### 11.1. Tạo view kết quả

View này được thiết kế **cho ví dụ học thuật dùng baseline in-sample**. Với production phải có baseline độc lập, đã chốt trước thời điểm scoring.

~~~sql
CREATE TEMP VIEW dq_anomaly_scores AS
WITH valid AS (
    SELECT
        raw_id,
        source_system,
        window_start,
        transaction_count,
        transaction_count::double precision AS x
    FROM dq_anomaly_evaluated
    WHERE data_status = 'VALID'
),
baseline AS (
    SELECT
        source_system,
        COUNT(*) AS sample_count,
        AVG(x) AS mean_x,
        STDDEV_SAMP(x) AS stddev_samp,
        percentile_cont(0.5) WITHIN GROUP (
            ORDER BY x
        ) AS median_x
    FROM valid
    GROUP BY source_system
),
per_row AS (
    SELECT
        v.*,
        b.sample_count,
        b.mean_x,
        b.stddev_samp,
        b.median_x,
        ABS(v.x - b.median_x) AS abs_dev
    FROM valid AS v
    JOIN baseline AS b USING (source_system)
),
mad_by_source AS (
    SELECT
        source_system,
        percentile_cont(0.5) WITHIN GROUP (
            ORDER BY abs_dev
        ) AS mad_raw
    FROM per_row
    GROUP BY source_system
),
scores AS (
    SELECT
        p.raw_id,
        p.source_system,
        p.window_start,
        p.transaction_count,
        p.sample_count,
        p.mean_x,
        p.stddev_samp,
        p.median_x,
        m.mad_raw,
        (p.x - p.mean_x) /
            NULLIF(p.stddev_samp, 0.0) AS classical_z,
        (0.6745 * (p.x - p.median_x)) /
            NULLIF(m.mad_raw, 0.0) AS modified_z,
        CASE
          WHEN p.sample_count < 10
            THEN 'INSUFFICIENT_SAMPLE'
          WHEN p.stddev_samp IS NULL
            OR p.stddev_samp = 0
            THEN 'STDDEV_UNDEFINED_OR_ZERO'
          WHEN m.mad_raw IS NULL
            OR m.mad_raw = 0
            THEN 'MAD_UNDEFINED_OR_ZERO'
          ELSE 'SCORED'
        END AS score_status
    FROM per_row AS p
    JOIN mad_by_source AS m USING (source_system)
)
SELECT
    raw_id,
    source_system,
    window_start,
    transaction_count,
    sample_count,
    mean_x,
    stddev_samp,
    median_x,
    mad_raw,
    classical_z,
    modified_z,
    score_status,
    CASE
      WHEN score_status <> 'SCORED' THEN 'UNKNOWN'
      WHEN ABS(classical_z) > 3.0 THEN 'REVIEW'
      ELSE 'IN_RANGE'
    END AS classical_z_decision,
    CASE
      WHEN score_status <> 'SCORED' THEN 'UNKNOWN'
      WHEN ABS(modified_z) > 3.5 THEN 'REVIEW'
      ELSE 'IN_RANGE'
    END AS modified_z_decision
FROM scores;
~~~

**Thiết kế an toàn ở đây:**

- Chỉ dữ liệu `VALID` được dùng tính trung bình, median, SD và MAD.
- Baseline được tính theo `source_system`, tránh trộn các nguồn quy mô khác nhau.
- `NULLIF(...,0)` giúp tránh chia cho 0.
- Trạng thái `INSUFFICIENT_SAMPLE`, `STDDEV_UNDEFINED_OR_ZERO`, `MAD_UNDEFINED_OR_ZERO` tạo **UNKNOWN**, không im lặng trả `IN_RANGE`.
- `sample_count < 10` là **guardrail minh họa**, không bảo đảm 10 quan sát đủ để đặt ngưỡng production.
- Hai score và hai quyết định được giữ riêng để so sánh, không dùng `OR` rồi che phương pháp gây cảnh báo.

### 11.2. Kiểm tra R10

~~~sql
SELECT
    raw_id,
    transaction_count,
    ROUND(classical_z::numeric, 3) AS classical_z,
    ROUND(modified_z::numeric, 3) AS modified_z,
    classical_z_decision,
    modified_z_decision,
    score_status
FROM dq_anomaly_scores
WHERE raw_id = 'R10';
~~~

Kết quả gần đúng:

~~~text
R10 | 150 | 2.819 | 16.694 | IN_RANGE | REVIEW | SCORED
~~~

Các cửa sổ có count từ 97 đến 104 có modified Z nằm trong khoảng khoảng **−1,180 tới +1,180**, nên đều `IN_RANGE` với ngưỡng 3,5.

### 11.3. Số điểm review theo mỗi cách

~~~sql
SELECT
    source_system,
    COUNT(*) AS scored_valid_windows,
    COUNT(*) FILTER (
      WHERE classical_z_decision = 'REVIEW'
    ) AS classical_z_reviews,
    COUNT(*) FILTER (
      WHERE modified_z_decision = 'REVIEW'
    ) AS modified_z_reviews,
    COUNT(*) FILTER (
      WHERE score_status <> 'SCORED'
    ) AS unscorable_valid_windows
FROM dq_anomaly_scores
GROUP BY source_system;
~~~

Kết quả:

~~~text
source_system = SHOP_A
scored_valid_windows = 10
classical_z_reviews = 0
modified_z_reviews = 1
unscorable_valid_windows = 0
~~~

**Đừng suy ra raw có 0 lỗi:** ba raw rows sai hoặc thiếu đã bị tách khỏi view score nhưng vẫn tồn tại trong `dq_anomaly_evaluated`.

### 11.4. Giữ các hàng chưa có điểm trong một báo cáo

~~~sql
SELECT
    r.raw_id,
    r.source_system,
    r.window_start,
    r.count_raw,
    e.data_status,
    s.score_status,
    s.classical_z,
    s.modified_z,
    s.modified_z_decision
FROM dq_anomaly_raw AS r
JOIN dq_anomaly_evaluated AS e
  ON e.raw_id = r.raw_id
LEFT JOIN dq_anomaly_scores AS s
  ON s.raw_id = r.raw_id
ORDER BY r.window_start;
~~~

Với R11–R13, các cột của `s` là NULL. Đây là **UNKNOWN/not scored**, không được mặc định là bình thường. `LEFT JOIN` giữ dữ liệu lỗi trong kết quả tổng hợp; `INNER JOIN` chỉ lấy được những hàng có score.

## 12. Java 17: tính toán và kiểm tra tương đương

Ví dụ Java 17 sau xử lý đúng **13 raw rows**, xác minh grain `(source,window_start)`, phân loại missing/invalid, rồi tính mean, **sample SD**, median, MAD thô và hai loại score.

Mã demo dùng `double` cho thống kê, nhưng dữ liệu đầu vào là **count nguyên đã qua kiểm tra**. Nếu xử lý tiền, cần giữ giá trị gốc bằng kiểu chính xác (`NUMERIC` hoặc `BigDecimal`) trước khi tính điểm chẩn đoán.

### 12.1. Chương trình Java 17

~~~java
import java.time.Instant;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Set;
import java.util.regex.Pattern;

public final class ZScoreAndMadDetector {
    static final Pattern COUNT_PATTERN =
        Pattern.compile("[0-9]{1,9}");
    static final int MIN_BASELINE = 10;
    static final double Z_THRESHOLD = 3.0;
    static final double MODIFIED_Z_THRESHOLD = 3.5;

    record WindowKey(String source, Instant start) {}
    record Raw(
        String id,
        String source,
        Instant windowStart,
        String countRaw
    ) {}
    record Parsed(Raw raw, Integer count, String status) {}
    record Stats(
        int n,
        double mean,
        double sampleStd,
        double median,
        double madRaw
    ) {}

    static Instant at(String clock) {
        return Instant.parse("2026-12-09T" + clock + "Z");
    }

    static Raw row(String id, String clock, String rawCount) {
        return new Raw(id, "SHOP_A", at(clock), rawCount);
    }

    // Equivalent to removing outer ASCII spaces in the SQL example.
    static String trimOuterSpaces(String input) {
        if (input == null) return null;
        int start = 0;
        int end = input.length();
        while (start < end && input.charAt(start) == ' ') {
            start++;
        }
        while (end > start && input.charAt(end - 1) == ' ') {
            end--;
        }
        return start == end ? null : input.substring(start, end);
    }

    static Parsed parse(Raw raw) {
        String text = trimOuterSpaces(raw.countRaw());
        if (text == null) {
            return new Parsed(raw, null, "MISSING_VALUE");
        }
        if (text.matches("-[0-9]+")) {
            return new Parsed(raw, null, "INVALID_NEGATIVE");
        }
        if (!COUNT_PATTERN.matcher(text).matches()) {
            return new Parsed(raw, null, "INVALID_FORMAT");
        }
        return new Parsed(
            raw, Integer.parseInt(text), "VALID"
        );
    }

    static double median(List<Double> items) {
        if (items.isEmpty()) return Double.NaN;
        List<Double> sorted = new ArrayList<>(items);
        sorted.sort(Comparator.naturalOrder());
        int n = sorted.size();
        if (n % 2 == 1) return sorted.get(n / 2);
        return (sorted.get(n / 2 - 1)
            + sorted.get(n / 2)) / 2.0;
    }

    static Stats calculate(List<Parsed> validRows) {
        List<Double> x = validRows.stream()
            .map(p -> p.count().doubleValue())
            .toList();
        int n = x.size();
        if (n < 2) {
            return new Stats(
                n, Double.NaN, Double.NaN,
                Double.NaN, Double.NaN
            );
        }

        double mean = x.stream()
            .mapToDouble(Double::doubleValue)
            .average()
            .orElse(Double.NaN);

        double sumSqDev = 0.0;
        for (double value : x) {
            double d = value - mean;
            sumSqDev += d * d;
        }
        double sd = Math.sqrt(sumSqDev / (n - 1));

        double med = median(x);
        List<Double> absolute = new ArrayList<>();
        for (double value : x) {
            absolute.add(Math.abs(value - med));
        }
        double mad = median(absolute);
        return new Stats(n, mean, sd, med, mad);
    }

    static void scoreSource(
        String source, List<Parsed> values
    ) {
        Stats s = calculate(values);
        System.out.printf(
            Locale.ROOT,
            "%s n=%d mean=%.3f sample_sd=%.3f"
                + " median=%.3f mad_raw=%.3f%n",
            source, s.n(), s.mean(),
            s.sampleStd(), s.median(), s.madRaw()
        );

        if (s.n() < MIN_BASELINE) {
            System.out.println(
                "UNKNOWN: INSUFFICIENT_SAMPLE"
            );
            return;
        }
        if (!(s.sampleStd() > 0)) {
            System.out.println(
                "UNKNOWN: STDDEV_UNDEFINED_OR_ZERO"
            );
            return;
        }
        if (!(s.madRaw() > 0)) {
            System.out.println(
                "UNKNOWN: MAD_UNDEFINED_OR_ZERO"
            );
            return;
        }

        values.stream()
            .sorted(Comparator.comparing(
                p -> p.raw().windowStart()
            ))
            .forEach(p -> {
                double value = p.count();
                double z =
                    (value - s.mean()) / s.sampleStd();
                double modified =
                    0.6745 * (value - s.median())
                        / s.madRaw();

                String zDecision =
                    Math.abs(z) > Z_THRESHOLD
                        ? "REVIEW" : "IN_RANGE";
                String madDecision =
                    Math.abs(modified) > MODIFIED_Z_THRESHOLD
                        ? "REVIEW" : "IN_RANGE";

                System.out.printf(
                    Locale.ROOT,
                    "%s count=%d z=%.3f modified_z=%.3f"
                        + " classical=%s mad=%s%n",
                    p.raw().id(), p.count(),
                    z, modified,
                    zDecision, madDecision
                );
            });
    }

    public static void main(String[] args) {
        List<Raw> input = List.of(
            row("R01","09:00:00","100"),
            row("R02","09:05:00","102"),
            row("R03","09:10:00","98"),
            row("R04","09:15:00","101"),
            row("R05","09:20:00","99"),
            row("R06","09:25:00","100"),
            row("R07","09:30:00","103"),
            row("R08","09:35:00","97"),
            row("R09","09:40:00","104"),
            row("R10","09:45:00","150"),
            row("R11","09:50:00",null),
            row("R12","09:55:00","NaN"),
            row("R13","10:00:00","-4")
        );

        Set<String> rawIds = new HashSet<>();
        Set<WindowKey> businessKeys = new HashSet<>();
        Map<String, Integer> statuses = new HashMap<>();
        Map<String, List<Parsed>> bySource = new HashMap<>();

        for (Raw raw : input) {
            if (raw.id() == null
                || !rawIds.add(raw.id())) {
                throw new IllegalArgumentException(
                    "Duplicate or missing raw ID"
                );
            }
            WindowKey key = new WindowKey(
                raw.source(), raw.windowStart());
            if (!businessKeys.add(key)) {
                throw new IllegalArgumentException(
                    "Duplicate metric window: " + key
                );
            }

            Parsed p = parse(raw);
            statuses.merge(p.status(), 1, Integer::sum);
            if (p.status().equals("VALID")) {
                bySource.computeIfAbsent(
                    raw.source(), k -> new ArrayList<>()
                ).add(p);
            } else {
                System.out.println(
                    raw.id() + " => " + p.status()
                );
            }
        }

        System.out.println(
            "raw=" + input.size()
                + " statuses=" + statuses
        );
        bySource.entrySet().stream()
            .sorted(Map.Entry.comparingByKey())
            .forEach(e ->
                scoreSource(e.getKey(), e.getValue())
            );
    }
}
~~~

### 12.2. Kết quả mong đợi

~~~text
R11 => MISSING_VALUE
R12 => INVALID_FORMAT
R13 => INVALID_NEGATIVE
raw=13 statuses={VALID=10, MISSING_VALUE=1,
                 INVALID_FORMAT=1, INVALID_NEGATIVE=1}
SHOP_A n=10 mean=105.400 sample_sd=15.820
       median=100.500 mad_raw=2.000
...
R10 count=150 z=2.819 modified_z=16.694
    classical=IN_RANGE mad=REVIEW
~~~

Thứ tự của `HashMap` khi in không được bảo đảm; số lượng và các giá trị tính toán phải đúng.

### 12.3. Những điều code bảo đảm và chưa bảo đảm

- **Có:** kiểm tra raw ID và business window không trùng, phân loại NULL/text lỗi/count âm, chỉ tính trên VALID, dùng cùng công thức với PostgreSQL.
- **Có:** dừng phân loại thống kê khi số mẫu ít, SD/MAD bằng 0; không gán score giả.
- **Chưa có:** manifest source, watermark cửa sổ, calendar campaign, baseline lịch sử đã chốt, xử lý late events, so sánh nhiều cohort.
- **Chưa có:** bằng chứng rằng R10 sai hoặc đúng; đó là quyết định của investigation.
- **Chưa có:** stream processing nhiều triệu quan sát; production cần state/checkpoint, baseline version và kiểm soát memory.
- **Chưa có:** phép đo cho các ngành khác/metric skewed. Không được copy threshold mà bỏ qua định nghĩa metric.

## 13. MAD bằng 0: tình huống đặc biệt bắt buộc xử lý

Xét dãy:

~~~text
10, 10, 10, 10, 10, 11
~~~

Median = 10. Các độ lệch tuyệt đối:

~~~text
0, 0, 0, 0, 0, 1
~~~

MAD raw = **0**, dù có một điểm 11.

Modified Z của 11 theo công thức phải chia cho 0, vì vậy **không xác định**. Việc đặt `MAD=0.000001` không có cơ sở sẽ tạo score lớn tùy tiện, không phản ánh phân tán thực tế.

### 13.1. Phương án xử lý có kiểm soát

1. Trả `MAD_UNDEFINED_OR_ZERO` và không tự khẳng định mọi điểm IN_RANGE.
2. Kiểm tra bản chất metric: **integer ít biến thiên**, đo làm tròn, số lượng zero cao hay thật sự hằng?
3. Nếu có quy tắc nghiệp vụ, dùng **tolerance** hoặc điều kiện “giá trị thay đổi so với hằng số chuẩn”.
4. Có thể cân nhắc baseline lịch sử lớn hơn, IQR hoặc phương án khác **được kiểm thử**.
5. Nếu IQR cũng bằng 0, vẫn cần một chiến lược có lý do, không tạo epsilon tùy tiện.
6. Báo số lượng `MAD_ZERO` để thấy mất khả năng chấm điểm.

**Khác trường hợp:** tất cả giá trị `10,10,10,10` làm sample SD=0 và MAD=0. Cả Z cổ điển lẫn modified Z đều không xác định theo công thức chia.

### 13.2. Mẫu nhỏ

Với n=2, 3, 5, các ước lượng median/MAD có thể rất không ổn định. Guardrail `n>=10` trong code chỉ là **ngưỡng tối thiểu cho ví dụ**. Khi chạy thật, nên kiểm tra độ tin cậy theo kích thước mẫu, cách chia cohort, tần suất điểm bất thường và backtest.

## 14. Phân phối lệch và dữ liệu đa đỉnh

### 14.1. Phân phối lệch phải

Số tiền đơn hàng, thời gian phản hồi và một số lượng đếm thường có đuôi phải dài tự nhiên. Ngưỡng đối xứng \(|M|>3,5\) quanh median có thể đánh dấu quá nhiều giá trị lớn **hợp lệ**.

Các cách tiếp cận tùy hợp đồng:

- Score trên `log1p(x)` nếu metric không âm và biến đổi có ý nghĩa.
- Ngưỡng **một phía** khi chỉ quan tâm tăng đột biến hoặc giảm đột biến.
- Quantile/historical percentile theo cohort.
- Mô hình phù hợp cho số đếm, tỷ lệ hoặc phân phối lệch.
- Baseline theo giờ/đặc điểm ngày, kèm business calendar.

**Thay đổi thang đo phải được version hóa.** Score trên log scale không được coi tương đương score trên số gốc.

### 14.2. Phân phối nhiều đỉnh

Một cửa hàng có:

- Khung giờ ngày thường quanh 100.
- Khung flash sale quanh 300.

Gộp hai chế độ vào cùng baseline có thể tạo median không đại diện cho chế độ nào. MAD không tự nhận ra hai nhóm hợp lệ. Cần phân đoạn theo `campaign_context` và loại cửa sổ hoặc mô hình hóa mixture khi phù hợp.

### 14.3. Bất thường liên thuộc tính

Ví dụ:

~~~text
quantity=2, unit_price_vnd=50000, total_vnd=100000
quantity=2, unit_price_vnd=50000, total_vnd=900000
~~~

Quy tắc `quantity * unit_price = total` phát hiện trực tiếp trường hợp thứ hai; Z-score trên từng trường đơn lẻ có thể bỏ sót. **Không dùng thống kê thay cho kiểm tra nghiệp vụ có thể xác minh chính xác.**

## 15. Baseline đúng thời gian: tránh leakage và masking

### 15.1. In-sample trong bài học

Mười giá trị dùng **để tính baseline và để chấm điểm chính chúng**. Đây là phép tính hồi tố minh họa công thức. Nó giúp quan sát masking nhưng **không phải** thiết kế đánh giá realtime tối ưu.

### 15.2. Baseline lịch sử cho vận hành

~~~mermaid
flowchart LR
    A["Raw + manifest"] --> B["Validate/parse/dedup"]
    B --> C["Nhóm theo source, thời gian, ngữ cảnh"]
    C --> D["Baseline lịch sử đã FINAL"]
    D --> E["Mean/SD + Median/MAD có version"]
    E --> F["Chấm cửa sổ mới"]
    F --> G{"Score tính được?"}
    G -->|Không| H["UNKNOWN + reason"]
    G -->|Có| I{"Vượt ngưỡng?"}
    I -->|Có| J["REVIEW + investigation"]
    I -->|Không| K["IN_RANGE"]
~~~

Với cửa sổ cần chấm lúc 09:45, baseline phải được chốt từ **dữ liệu đã biết trước scoring cutoff** nếu hệ thống cần đưa ra quyết định ngay lúc đó. Dùng dữ liệu từ 10:00–11:00 để tính baseline cho 09:45 là **data leakage** trong đánh giá realtime.

Với phân tích hồi tố, có thể tính lại sau khi có dữ liệu mới nhưng phải ghi nhãn **RESTATED/OFFLINE** và lưu score ban đầu.

### 15.3. Không để lỗi tự hấp thụ vào baseline

Một đợt lỗi kéo dài có thể khiến trung tâm và MAD mới phản ánh luôn trạng thái lỗi. Nếu cập nhật baseline tự động từng phút mà không có chính sách:

- Ban đầu REVIEW nhiều.
- Sau đó baseline dịch chuyển.
- Cảnh báo biến mất dù nguồn vẫn lỗi.

Cần baseline được quản lý theo version, cutoff, nguồn và giai đoạn dữ liệu; có quy định khi nào **freeze**, khi nào **retrain**, khi nào loại incident đã xác minh khỏi dữ liệu huấn luyện.

### 15.4. Segmentation và vấn đề mẫu nhỏ

Baseline gợi ý theo:

~~~text
source_system
metric_name
day_of_week
time_of_day_slot
campaign_context
metric_definition_version
~~~

Nhưng chia quá chi tiết làm mỗi nhóm chỉ có 1–2 mẫu. Khi đó phải đưa `INSUFFICIENT_SAMPLE` hoặc có fallback được phê duyệt, không cố tạo score trông có vẻ chính xác.

### 15.5. Ví dụ SQL tạo cohort theo giờ địa phương

Đoạn sau **chỉ minh họa khóa cohort**. Dữ liệu một ngày của bài không đủ để xây baseline thực sự theo từng thứ/slot.

~~~sql
SELECT
    source_system,
    EXTRACT(
        ISODOW FROM window_start AT TIME ZONE
        'Asia/Ho_Chi_Minh'
    )::integer AS business_weekday,
    EXTRACT(
        HOUR FROM window_start AT TIME ZONE
        'Asia/Ho_Chi_Minh'
    )::integer AS business_hour,
    COUNT(*) AS valid_observations
FROM dq_anomaly_evaluated
WHERE data_status = 'VALID'
GROUP BY source_system, business_weekday, business_hour
ORDER BY source_system, business_weekday, business_hour;
~~~

Production cần nhiều tuần lịch sử hoàn chỉnh, loại cửa sổ chưa final và ghi đúng timezone hợp đồng. Không lấy `window_start` ở UTC rồi tự gọi giờ đó là giờ kinh doanh Việt Nam.

## 16. Giá trị đến muộn, sửa dữ liệu và lưu lịch sử score

Giả sử 09:45 nguồn báo 150 giao dịch. Một giờ sau, đối soát transaction ID phát hiện 47 sự kiện retry bị tính trùng; count đúng là 103.

Cần giữ:

~~~text
raw_snapshot:
  window_start=2026-12-09T09:45:00Z
  observed_count=150
  score_version=v1
  modified_z=16.694
  investigation=REVIEW

corrected_snapshot:
  corrected_count=103
  correction_reason=DUPLICATE_EVENTS_REMOVED
  correction_run_id=<approved-run-id>
  published_at=<new-time>
~~~

Các placeholder trong ví dụ là **metadata cần điền ở hệ thống thực**, không phải thông tin được tự suy.

Nếu không giữ snapshot cũ, người kiểm toán không thể biết tại sao hệ thống đã cảnh báo trước khi sửa. Cần phân biệt:

- **Raw at cutoff:** nguồn đã báo gì?
- **Corrected value:** sau khi có bằng chứng, số đúng là gì?
- **As-was-known score:** hệ thống đã đánh giá thế nào khi đó?
- **Restated score:** kết quả sau khi có dữ liệu sửa là gì?

Không tự thay mọi outlier bằng median; chỉ sửa khi có **nguồn chứng cứ và phê duyệt**.

## 17. Thiết kế quy tắc anomaly có provenance

Một cấu hình minh họa:

~~~yaml
rule_id: DQ-ANOMALY-COUNT-001
rule_version: v1
metric: successful_transaction_count
grain: [source_system, five_minute_window_start]
unit: transactions_per_5_minutes
input:
  type: nonnegative_integer
  only_final_windows: true
  business_window_must_be_unique: true
baseline:
  sources: approved_historical_final_windows
  dimensions: [source_system, comparable_time_slot]
  cutoff: before_scoring_window
  minimum_samples: 30
  versioned: true
score:
  z:
    center: sample_mean
    spread: sample_stddev
    abs_threshold: 3.0
  modified_z:
    center: median
    spread: mad_raw
    factor: 0.6745
    abs_threshold: 3.5
on_zero_spread: UNKNOWN_WITH_FALLBACK_POLICY
on_insufficient_data: UNKNOWN
on_score_exceed: REVIEW
on_invalid_value: DATA_QUALITY_FAIL
publication:
  no_automatic_delete_or_replace: true
audit:
  capture_baseline_id: true
  capture_input_snapshot: true
  capture_cutoff_and_versions: true
~~~

**Ví dụ này dùng min_samples=30 như một ngưỡng tham khảo thiết kế** khác với n=10 dùng cho phép tính tay. Không nên coi 30 là đủ trong mọi tình huống; lựa chọn phải được backtest và data owner phê duyệt.

### 17.1. Giữ các kết quả độc lập

| Kết quả | Giá trị minh họa | Ý nghĩa |
|---|---|---|
| `data_quality_status` | VALID | Đúng kiểu/miền |
| `score_status` | SCORED | Có thể tính cả hai score |
| `classical_z` | 2.819 | Score dựa mean/SD |
| `modified_z` | 16.694 | Score dựa median/MAD |
| `anomaly_decision` | REVIEW | Vượt ngưỡng thống kê |
| `investigation_status` | PENDING | Chưa có kết luận nghiệp vụ |
| `confirmed_error` | UNKNOWN | Chưa xác minh sai |
| `baseline_id` | cohort-v3 | Tập tham chiếu có version |
| `rule_version` | v1 | Ngưỡng/công thức được lưu |

Đừng dùng một `is_anomaly=false` cho cả `IN_RANGE` và `UNKNOWN`: trạng thái không thể chấm không phải là đã chấm và bình thường.

## 18. Metric, SLO và cảnh báo

### 18.1. Các metric nên có

| Metric | Mẫu số/grain | Câu hỏi |
|---|---|---|
| `expected_windows` | Source × event-time window | Bao nhiêu cửa sổ đáng lẽ có? |
| `received_windows` | Window được nhận | Bao nhiêu đã đến? |
| `missing_window_count` | Expected windows | Cửa sổ nào chưa có dữ liệu? |
| `invalid_count_value_rows` | Raw rows | Bao nhiêu giá trị sai miền/format? |
| `duplicate_business_windows` | Window keys | Có nhân hàng khi retry không? |
| `scored_windows` | Valid windows đủ baseline | Bao nhiêu điểm đã được chấm? |
| `unknown_score_windows` | Windows không có score | Có bị mất khả năng quan sát không? |
| `baseline_sample_count` | Baseline key | Cohort có đủ mẫu không? |
| `baseline_median`, `baseline_mad` | Baseline version | Trung tâm/spread đã drift chưa? |
| `modified_z_review_rate` | Scored windows | Tỷ lệ cần xem xét theo MAD |
| `confirmed_data_error_rate` | Alerts đã phân loại | Tỷ lệ thực sự là lỗi |
| `false_positive_alert_rate` | Alerts đã phân loại | Mức nhiễu của quy tắc |
| `time_to_triage_p95` | Alerts đã xử lý | Điều tra có kịp thời không? |
| `correction_latency` | Confirmed corrections | Lỗi được sửa và công bố lại nhanh không? |

**Mẫu số phải minh bạch:**

- Validity rate trên **raw rows**.
- Coverage trên **expected windows**.
- Anomaly review rate trên **scored windows**.
- Confirmed error rate trên **alerts đã điều tra**.

Không nhân các tỷ lệ khác mẫu số rồi gọi là một điểm tổng hợp trừ khi có mô hình được xác minh.

### 18.2. SLO minh họa

Một tổ chức có thể yêu cầu:

- **100% count được công bố** phải là số không âm, đúng grain và không trùng window.
- **≥99,5% expected windows đã đủ tuổi** có bản final đúng hạn.
- **100% alerts mức HIGH** có owner và được phân loại trong thời gian vận hành được duyệt.
- **100% score công bố** có baseline ID, sample size, spread definition, metric/rule version và cutoff.
- **0 dữ liệu cực đoan** được tự xóa/sửa chỉ bởi statistical score nếu chưa có bằng chứng.

Đây là ngưỡng minh họa, không phải quy định chung. Quy tắc vận hành cần nêu rõ cửa sổ/nguồn áp dụng, mức nghiêm trọng, grace period và quyền phê duyệt.

### 18.3. Độ chính xác cảnh báo

Nếu có nhãn điều tra đáng tin:

\[
\operatorname{AlertPrecision}
=\frac{\text{số alert được xác nhận đúng loại bất thường mục tiêu}}
{\text{số alert đã được điều tra với kết luận}}.
\]

Muốn tính recall cần biết cả những sự kiện bất thường **bị bỏ sót**, thường khó có nhãn đầy đủ. Không gọi `1 - false_positive_rate` là recall.

Cần phân biệt “xác nhận bất thường kinh doanh thật” với “xác nhận lỗi dữ liệu”: mục tiêu cảnh báo khác nhau cho hai loại sẽ có precision khác nhau.

## 19. Runbook điều tra một cảnh báo modified Z-score cao

Giả sử R10 được báo `modified_z≈16,694`:

1. **Xác minh metric:** số giao dịch thành công trong năm phút, đúng source, UTC, definition version, cutoff và khóa cửa sổ.
2. **Đối soát raw:** kiểm tra transaction IDs, replay/retry, dedup và số record source.
3. **Kiểm tra completeness:** các cửa sổ khác có đến đủ không, có nguồn/manifest bị mất không?
4. **Kiểm tra validity:** các giá trị trong baseline đã parse đúng, có count âm hay sai format không?
5. **Kiểm tra phân nhóm:** cửa sổ 09:45 có cùng bối cảnh với baseline không, có flash sale không?
6. **Kiểm tra baseline:** mean/SD, median/MAD, n, version, giới hạn; có dùng dữ liệu tương lai không?
7. **Kiểm tra thay đổi:** deployment, schema, rule đếm, consumer restart, backfill, timezone, partition.
8. **Phân loại kết quả:** expected business spike, confirmed data error, baseline mismatch hay unresolved.
9. **Sửa nếu có chứng cứ:** upstream/idempotency, correction event, giữ lịch sử, đối soát KPI sau sửa.
10. **Đánh giá rule:** điều chỉnh segmentation/threshold nếu false positive nhiều, không sửa ngưỡng chỉ để che lỗi.
11. **Ghi audit:** owner, thời điểm, affected windows, bằng chứng và version trước/sau.

Mẫu ngoại lệ:

~~~text
rule_id: DQ-ANOMALY-COUNT-001
rule_version: v1
source_system: SHOP_A
window_start: 2026-12-09T09:45:00Z
metric: successful_transaction_count
metric_value: 150
raw_id: R10
data_status: VALID
baseline_kind: IN_SAMPLE_TUTORIAL
sample_count: 10
mean: 105.4
sample_sd: 15.820
median: 100.5
mad_raw: 2.0
classical_z: 2.819
modified_z: 16.694
decision: REVIEW
investigation_result: PENDING
remediation: NONE
~~~

Không lưu dữ liệu nhạy cảm/ID người dùng chi tiết trong metric label công khai; lưu raw evidence và trace trong kho có kiểm soát truy cập.

## 20. Các bẫy cần tránh

| Sai lầm | Tác hại | Cách làm đúng |
|---|---|---|
| Tính score trên NULL/NaN/âm | Baseline sai hoặc cast lỗi | Validate trước, reason code riêng |
| Điền NULL=0 | Tạo hoặc che outlier | Xác minh zero từ nguồn, manifest |
| Dùng cả outlier trong mean/SD mà không biết | Masking | Baseline độc lập hoặc robust method |
| Đặt `STDDEV_POP` lẫn `STDDEV_SAMP` | Score lệch | Version hóa công thức |
| Nhầm MAD thô với MAD scaled | Score sai hệ số | Chỉ dùng một cách hiệu chỉnh |
| Nhầm median với mean absolute deviation | Đo khác đại lượng | Ghi công thức và tên rõ |
| MAD=0 thì cộng epsilon tùy tiện | Score phụ thuộc số giả | UNKNOWN/fallback được duyệt |
| Mẫu quá nhỏ vẫn gắn IN_RANGE | Kết luận quá tự tin | Minimum n, kiểm tra coverage |
| Gộp các nguồn/giờ khác nhau | False positive/negative | Cohort theo bối cảnh |
| Dùng dữ liệu tương lai cho realtime | Leakage | Chốt baseline cutoff |
| Cập nhật baseline liên tục trong incident | Lỗi được hấp thụ thành bình thường | Freeze, version, quarantine baseline |
| Coi score là xác suất sai | Diễn giải sai thống kê | Backtest/cảnh báo có nhãn |
| Tự xóa 150 vì có REVIEW | Có thể xóa giao dịch thật | Điều tra và chứng cứ trước sửa |
| Chỉ báo số review của điểm đã chấm | Missing/invalid biến mất | Báo raw, expected, scored, unknown |
| Không xét duplicate window | Aggregation có thể cộng hai lần | Unique grain và đối soát |
| Không xét seasonality | Flash sale thành “lỗi” | Calendar/context |
| Tất cả metric dùng một ngưỡng | Sai mức biến động và rủi ro | Rule per metric/cohort |
| Không lưu baseline version/cutoff | Không tái lập kết quả | Lineage và audit |
| Nhầm statistical anomaly với DQ fail | Xử lý sai dữ liệu đúng | REVIEW khác CONFIRMED_ERROR |
| Không xác minh correction downstream | Lỗi KPI tồn tại | Recompute và reconciliation |

## 21. Bài tập thực hành có lời giải

### Bài tập A — Tính Z-score

Cho dãy `100,102,98,101,99,100,103,97,104,150`.

**Yêu cầu:** tính n, tổng, mean, sample SD và Z của 150. Với \(|Z|>3\), 150 bị gắn cờ không?

**Đáp án:** \(n=10\), tổng **1054**, mean **105,4**, tổng bình phương độ lệch **2252,4**, sample SD \(\sqrt{2252,4/9}\approx15,820\). Z của 150 \(\approx2,819\). **Không** vượt 3.

### Bài tập B — Tính MAD thô

Sắp dãy trên tăng dần. Tính median, toàn bộ độ lệch tuyệt đối đã sắp và MAD.

**Đáp án:** Median \((100+101)/2=\mathbf{100,5}\). Độ lệch đã sắp: `0,5,0,5,0,5,1,5,1,5,2,5,2,5,3,5,3,5,49,5`. MAD \((1,5+2,5)/2=\mathbf{2,0}\).

### Bài tập C — Modified Z

Tính modified Z của 150 và 104. Ngưỡng 3,5 có gắn cờ không?

**Đáp án:** \(M(150)=0,6745(49,5)/2\approx\mathbf{16,694}\), **REVIEW**. \(M(104)=0,6745(3,5)/2\approx\mathbf{1,180}\), **IN_RANGE**.

### Bài tập D — Mẫu số và dữ liệu thiếu

Có 13 raw rows, 10 valid, 1 NULL, 1 NaN, 1 số âm. Có một điểm REVIEW trong 10 valid.

**Yêu cầu:** tính tỷ lệ valid trên raw và tỷ lệ REVIEW trên các điểm được chấm. Có được gọi 3 hàng còn lại là bình thường không?

**Đáp án:** Valid = \(10/13\approx\mathbf{76,92\%}\). Review among scored = \(1/10=\mathbf{10\%}\). Ba hàng còn lại **MISSING/INVALID**, không có anomaly score; không phải `IN_RANGE`. Muốn biết cửa sổ chưa đến cần expected manifest độc lập.

### Bài tập E — MAD bằng 0

Dãy `10,10,10,10,10,11`.

**Yêu cầu:** tính median và MAD, giải thích vì sao không nên lấy MAD + \(10^{-6}\) để chấm.

**Đáp án:** Median **10**, MAD **0**. Phép chia không xác định; epsilon tùy ý cho score khổng lồ không mang ý nghĩa phân tán được kiểm chứng. Trả `MAD_UNDEFINED_OR_ZERO` và áp fallback có chính sách, ví dụ kiểm tra sai khác giá trị với mức ổn định mong đợi.

### Bài tập F — Thư viện trả MAD scaled

Một thư viện trả `MAD_scaled=2,9652` trên bộ dữ liệu có MAD thô 2.

**Yêu cầu:** tính \((150-100,5)/2,9652\), có nhân 0,6745 nữa không?

**Đáp án:** \(\approx\mathbf{16,694}\), có thể khác vài chữ số cuối do làm tròn hệ số. **Không nhân 0,6745 lần nữa** vì đã scale MAD bằng khoảng 1,4826.

### Bài tập G — Cửa sổ có flash sale

R10 count 150, modified Z 16,694; log chiến dịch chứng minh flash sale hợp lệ, transaction IDs phân biệt và tổng thanh toán khớp.

**Câu hỏi:** có nên tự thay 150 bằng median 100,5 không?

**Đáp án:** **Không.** Đánh dấu `EXPECTED_BUSINESS_SPIKE` có bằng chứng; giữ giá trị thật. Xem xét thêm `campaign_context` vào baseline tương lai, không làm mất dữ liệu hợp lệ chỉ để giảm cảnh báo.

### Bài tập H — Hai nguồn có quy mô khác nhau

SHOP_A có khoảng 100 giao dịch/cửa sổ, SHOP_B có khoảng 10. Kỹ sư dùng một median/MAD chung cho hai nguồn.

**Đáp án:** Baseline hỗn hợp không đại diện cho từng nguồn; có thể tạo false alert hoặc bỏ sót bất thường. Chia cohort ít nhất theo source và cùng định nghĩa metric, sau đó kiểm tra đủ mẫu và độ ổn định.

### Bài tập I — Dùng tương lai để dự đoán quá khứ

Hệ thống cần cảnh báo lúc 09:45 nhưng baseline có dữ liệu 10:00–11:00.

**Đáp án:** Đây là **data leakage** đối với quyết định realtime. Chỉ dùng dữ liệu lịch sử đã biết và final trước cutoff để xây baseline. Đánh giá sau này được phép nếu ghi `RESTATED/OFFLINE`, không giả đó là thông tin đã có lúc 09:45.

### Bài tập J — Sample SD khác population SD

Cho `10,20`.

**Yêu cầu:** tính mean, SD mẫu và SD tổng thể.

**Đáp án:** Mean **15**; tổng bình phương độ lệch **50**. Sample SD \(\sqrt{50/(2-1)}=\sqrt{50}\approx7,071\). Population SD \(\sqrt{50/2}=\mathbf{5}\). Hai score dùng hai loại denominator có thể khác; cohort n=2 cũng quá nhỏ để suy luận cảnh báo đáng tin.

### Bài tập K — Không có alert vì không có score

Dashboard báo “0% anomalous” nhưng 1.000 cửa sổ đều `UNKNOWN` do không có baseline.

**Đáp án:** Không được kết luận 0% anomalous. **Không có điểm nào được chấm**, nên tỷ lệ anomaly trong tập chấm là **không xác định**. Phải báo `scored=0`, `unknown=1000`, lý do thiếu baseline, cảnh báo khả năng quan sát và triển khai fallback được duyệt.

## 22. Checklist trước khi triển khai production

- [ ] Metric có **tên, đơn vị, grain, khóa nguồn, timezone, cửa sổ và định nghĩa đo** được xác nhận.
- [ ] Có manifest/heartbeat hoặc danh sách **cửa sổ kỳ vọng** để tìm bản ghi hoàn toàn không đến.
- [ ] Dữ liệu raw giữ bất biến, có source reference, raw ID, snapshot, cutoff, schema version và lineage.
- [ ] Đã profile **NULL/blank/sentinel, invalid format, domain, duplicate business window** trước chấm điểm.
- [ ] Chỉ đưa **giá trị hợp lệ, cùng định nghĩa** vào baseline; không biến missing thành 0.
- [ ] Cohort xét **source, giờ, thứ, mùa vụ, chiến dịch và quy mô** phù hợp; có min sample size.
- [ ] Baseline realtime chỉ dùng dữ liệu **biết trước scoring cutoff**, không leak tương lai.
- [ ] Có cơ chế freeze/version baseline khi incident hoặc source metric definition thay đổi.
- [ ] Công thức lưu rõ `STDDEV_SAMP` hay `STDDEV_POP`, median method, MAD raw hay scaled.
- [ ] Với MAD thô dùng `0,6745(x-median)/MAD`; không nhân hai lần hệ số.
- [ ] Khi MAD=0, SD=0, n nhỏ hoặc thiếu baseline, kết quả là **UNKNOWN** hay fallback phê duyệt, không score giả.
- [ ] Ngưỡng Z/MAD được **backtest** trên lịch sử và điều chỉnh theo cost/rủi ro.
- [ ] Không nhầm điểm score với **xác suất lỗi** hoặc tự động coi REVIEW là invalid.
- [ ] Kết quả score có `baseline_id`, sample count, rule version, metric version, cutoff và calculation method.
- [ ] Có phân biệt `VALID/INVALID`, `SCORED/UNKNOWN`, `REVIEW/IN_RANGE`, `CONFIRMED_ERROR/EXPECTED_SPIKE`.
- [ ] Có quy trình review và đối chiếu nguồn/transaction IDs, duplicate, campaign, job changes.
- [ ] Không xóa hoặc thay giá trị cực đoan nếu chưa có chứng cứ và phê duyệt.
- [ ] Khi correction, giữ score **as-was-known** và score **restated** để kiểm toán.
- [ ] Dashboard dùng đúng mẫu số: **expected**, **received**, **valid**, **scored**, **reviewed**.
- [ ] Có SLO/cảnh báo cho cửa sổ mất, score không thể tính, baseline drift và thời gian triage.
- [ ] SQL và Java có golden tests: n chẵn/lẻ, SD mẫu, median, MAD, NULL, âm, MAD=0, n nhỏ, threshold.
- [ ] Kiểm tra và giám sát đồng thời **đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và kịp thời**.

## Ghi nhớ

- **Z-score** dựa trên trung bình và độ lệch chuẩn; nếu chính outlier nằm trong baseline, mean/SD có thể bị kéo và xảy ra **masking**.
- **MAD** là **trung vị của các độ lệch tuyệt đối so với trung vị**. Nó thường ít bị một điểm cực đoan đơn lẻ làm thay đổi hơn độ lệch chuẩn.
- **Modified Z-score** dùng MAD thô: \(M=0{,}6745(x-median)/MAD_{raw}\). Với dãy minh họa, giá trị 150 có Z khoảng **2,819** nhưng modified Z khoảng **16,694**.
- **MAD=0 không được chia hoặc thay bằng epsilon tùy tiện.** Phải trả trạng thái không thể chấm và có fallback rõ ràng.
- **Điểm bất thường là lý do điều tra, không phải kết luận sai dữ liệu.** Để đưa vào DATA_QUALITY, cần baseline đúng ngữ cảnh/thời gian, giữ raw, đo missing/invalid, có provenance và kiểm soát đủ sáu chiều chất lượng.
