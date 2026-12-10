# Theo dõi thay đổi phân vị, độ phân tán và tần suất giá trị

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích **phân bố dữ liệu**, **drift**, **phân vị** (quantile/percentile), **độ phân tán** và **tần suất giá trị** trong giám sát chất lượng dữ liệu.
2. Phân biệt thay đổi phân bố có thật, khác biệt do cách lấy mẫu, lỗi pipeline, thiếu bản ghi, thay đổi schema và thay đổi ngữ nghĩa chỉ số.
3. Tính và diễn giải **P10, P25, P50, P75, P90, P95, P99**, trung bình, độ lệch chuẩn mẫu, **IQR** và **MAD**; biết trường hợp thống kê trung tâm không đổi nhưng phần đuôi đã thay đổi.
4. So sánh tần suất danh mục bằng **count, tỷ trọng, top-K, nhóm hiếm/mới**, **Total Variation Distance (TVD)** và **Population Stability Index (PSI)** với các điều kiện áp dụng.
5. Tổ chức **baseline, cửa sổ hiện tại, grain, cohort, event time, watermark, snapshot, version** để đánh giá drift có thể tái lập.
6. Xử lý **NULL, định dạng sai, giá trị âm ngoài miền, thiếu category, phân phối nhiều đỉnh, mẫu nhỏ, baseline bằng 0 và category chưa từng xuất hiện**.
7. Viết truy vấn **PostgreSQL** tạo dữ liệu thực hành, profiling, đo phân vị/độ phân tán, histogram category, TVD và kiểm tra bảo toàn số lượng.
8. Hiện thực phép đo bằng **Java 17**, kiểm chứng số mẫu, nội suy phân vị, phân tán và tần suất danh mục, đồng thời tránh kết luận quá mức từ tập nhỏ.
9. Xây dashboard, SLI/SLO, cảnh báo và quy trình điều tra phù hợp sáu chiều của module **DATA_QUALITY**.

## 1. Vì sao cần theo dõi *phân bố*, không chỉ kiểm tra từng hàng?

Trong chương **Phân bố và biến động** của module **DATA_QUALITY**, chúng ta quan tâm dữ liệu có giữ nguyên cách hành xử đã được kỳ vọng hay không. Một pipeline có thể vẫn nhận đủ bản ghi, từng dòng đều parse được và qua kiểm tra miền, nhưng:

- P95 độ trễ tăng mạnh trong khi trung vị không đổi.
- Một kênh bán hàng từ 60% giảm xuống 30%, kênh khác tăng tương ứng.
- Nhóm giá trị 0 trở nên phổ biến bất thường.
- Các giá trị hiếm hoặc danh mục mới xuất hiện sau bản phát hành.
- Phân phối số lượng đơn chuyển từ một đỉnh sang nhiều đỉnh do join trùng hoặc đổi định nghĩa metric.
- Nhóm khách hàng của một nguồn bị mất, khiến mọi tỷ lệ trên những hàng còn lại có vẻ bình thường.

**Theo dõi phân bố** trả lời câu hỏi: “Tập dữ liệu ở cửa sổ mới khác tập tham chiếu ở đâu, khác bao nhiêu và khác trong bối cảnh nào?” Nó không tự trả lời “nguyên nhân là lỗi”.

Một ví dụ về độ trễ xử lý giao dịch, đơn vị **mili giây**:

~~~text
Kỳ chuẩn:
90, 92, 94, 96, 98, 100, 102, 104, 106, 108

Kỳ hiện tại:
90, 92, 94, 96, 98, 100, 102, 104, 106, 200
~~~

Hai dãy có trung vị **99 ms**. Nhưng dãy hiện tại có một quan sát **200 ms** thay cho 108 ms. Phân vị cao và độ lệch chuẩn thay đổi đáng kể; chỉ theo dõi P50 có thể bỏ sót.

> **Drift là tín hiệu về sự thay đổi phân bố, không mặc định là dữ liệu không hợp lệ.** Một đợt flash sale, thay đổi thành phần khách hàng hoặc mở kênh mới có thể tạo drift hợp pháp. Lỗi parse, join fan-out, mất phân vùng hoặc dữ liệu đến muộn cũng có thể tạo drift giả hoặc che drift thật.

### 1.1. Liên hệ sáu chiều chất lượng dữ liệu

| Chiều DATA_QUALITY | Biến động có thể phản ánh | Cách kiểm chứng |
|---|---|---|
| **Đầy đủ** | Một category biến mất vì nguồn không gửi | Manifest, expected keys, missing rate trước và sau |
| **Hợp lệ** | Tần suất mã không thuộc miền tăng | Schema/domain profiling, không đưa invalid vào mẫu mà không báo |
| **Chính xác** | Đuôi latency/tổng tiền tăng do sự kiện bị nhân | Đối soát chứng từ, event ID và aggregate |
| **Nhất quán** | Tên cùng channel được biểu diễn khác nhau | Contract, reference version, canonicalization |
| **Duy nhất** | Một nhóm bị phình vì replay hoặc join 1:N | Business key, duplicate rate, grain |
| **Kịp thời** | P95/p99 processing latency và late records tăng | Event-to-publish delay, watermark, cutoff |

Chỉ số drift bổ sung cho kiểm soát dữ liệu; không thay được phép kiểm tra **nghiệp vụ có đáp án xác định** như `net_amount = gross_amount - discount`.

## 2. Từ điển: phân vị, độ phân tán, tần suất và drift

| Thuật ngữ | Diễn giải | Cảnh báo khi dùng |
|---|---|---|
| **Distribution** | Phân bố giá trị cùng thuộc tính trong một tập xác định | Phụ thuộc cohort, thời gian, cách chọn hàng |
| **Reference/baseline** | Phân bố được chọn làm chuẩn so sánh | Không nhất thiết là “đúng tuyệt đối” |
| **Current window** | Tập dữ liệu mới cần đánh giá | Phải đủ tuổi và cùng định nghĩa |
| **Quantile** | Mốc chia phân bố theo tỷ lệ tích lũy | Cần quy ước nội suy và xử lý NULL |
| **P50/median** | Phân vị 50%, giá trị trung tâm theo thứ tự | Không phản ánh đầy đủ phần đuôi |
| **P95/P99** | Phân vị cao, nhạy với đuôi phải | Bất ổn nếu sample nhỏ |
| **IQR** | P75 − P25 | Có thể không đổi dù đuôi cực đoan tăng |
| **Sample SD** | Độ lệch chuẩn mẫu quanh trung bình | Nhạy với giá trị cực đoan và khác đơn vị |
| **MAD** | Median của độ lệch tuyệt đối quanh median | Có thể bằng 0 khi nhiều giá trị lặp |
| **Value frequency** | Số lần một giá trị/category xuất hiện | Count cần đi kèm mẫu số |
| **Relative frequency** | Count category chia tổng trong cohort | Thay đổi nếu coverage thay đổi |
| **TVD** | Một nửa tổng chênh lệch tuyệt đối các tỷ trọng category | Nằm trong [0,1], phụ thuộc tập category và mẫu |
| **PSI** | Tổng chênh tỷ trọng nhân log tỷ số giữa hai kỳ | Cần bins nhất quán, xử lý zero hợp lệ |
| **Covariate/data drift** | Phân bố của feature/biến đầu vào đổi | Không đồng nghĩa concept drift |
| **Concept drift** | Quan hệ giữa feature và nhãn/kết quả đổi | Không thể xác minh chỉ bằng histogram feature |

### 2.1. Ba loại thay đổi không nên nhập làm một

- **Input/data drift:** ví dụ tỷ trọng kênh WEB giảm; phân bố feature khác trước.
- **Target/label drift:** tỷ lệ hoàn tiền hoặc kết quả mục tiêu thay đổi.
- **Concept drift:** cùng đặc trưng đầu vào nhưng mối liên hệ với kết quả thay đổi; cần nhãn, mô hình và kiểm chứng riêng.

Bài này tập trung **phân vị, độ phân tán và tần suất** trên dữ liệu nhận được. Không thể từ TVD hoặc P95 một mình kết luận mô hình dự đoán đã gặp concept drift.

## 3. Hợp đồng đo: phải cố định grain, cohort và mẫu số

Trước khi tính số, hãy ghi hợp đồng:

~~~text
data_product: transaction_processing_monitor
source_system: SHOP_A
grain: one observation per finalized event-time 5-minute window
business_key: (source_system, window_start)
metric: processing_latency_ms
unit: milliseconds, non-negative integer
category: channel_code in {WEB, APP, POS}
reference_period: BASELINE / 2026-11-25
current_period: CURRENT / 2026-12-09
time_zone: UTC at storage; explicit business-zone conversion
eligible_subset: rows with valid latency AND valid channel
quantile_method: continuous linear interpolation, (n-1)*p
dispersion: STDDEV_SAMP; IQR=P75-P25; raw MAD
frequency_denominator: eligible rows in each period
publication: no auto-removal or auto-repair on drift alone
~~~

Đây là hợp đồng **minh họa**. Hệ thống thật phải gắn `schema_version`, `metric_definition_version`, `rule_version`, `snapshot_id` và nguồn tham chiếu độc lập.

### 3.1. Vì sao chọn đúng grain là quan trọng?

Nếu mỗi hàng đại diện cho một cửa sổ năm phút, nhưng job mới chuyển sang một hàng cho **mỗi giao dịch**, phân phối độ trễ và tần suất channel không còn là cùng một tập quan sát.

Nếu join một cửa sổ với nhiều records cấu hình và không giữ cardinality, mỗi cửa sổ có thể bị nhân 2–3 lần. Giá trị vẫn hợp lệ nhưng histogram/tỷ trọng bị bóp méo.

**Preflight** nên kiểm tra uniqueness của `(source_system,window_start)` hoặc khóa nghiệp vụ tương đương; nếu một cửa sổ có nhiều phiên bản, cần xác định bản final theo sequence/version nguồn, không dùng `DISTINCT` để che xung đột.

### 3.2. Phân biệt *row-weighted* và *event-weighted*

Trong ví dụ, mỗi cửa sổ đóng góp **một quan sát** cho phân vị; mỗi kênh của một cửa sổ cũng được đếm một lần. Đó là **window-weighted distribution**.

Nếu mục tiêu là phân bố kênh của **từng giao dịch**, phải tổng hợp có trọng số giao dịch hoặc lấy dữ liệu ở grain giao dịch. Đếm một cửa sổ WEB có 10.000 giao dịch ngang một cửa sổ APP có 10 giao dịch **không** mô tả market share giao dịch.

Không lấy chỉ số window-weighted để trả lời câu hỏi event-weighted mà không thay mô hình đo.

### 3.3. Kiểm soát thời gian và cutoff

- `event_time`: thời gian nghiệp vụ của quan sát.
- `ingested_at`: hệ thống nhận bản ghi khi nào.
- `finalized_at`: cửa sổ được chốt đủ dữ liệu khi nào.
- `baseline_cutoff`: chỉ dữ liệu đã biết trước thời điểm này được dùng làm tham chiếu realtime.
- `evaluated_at` và `published_at`: thời điểm đánh giá/công bố.

Cần ghi rõ cửa sổ đang mở, watermark và late-arrival policy. So một kỳ **đã final** với một kỳ **chưa đủ sự kiện** sẽ cho drift giả.

## 4. Phân vị: đo nhiều vùng của phân bố

### 4.1. Ý nghĩa của từng phân vị

Với độ trễ xử lý, thường theo dõi:

- **P10:** phần dưới của phân bố; hữu ích khi quan tâm nhóm rất nhanh/bất thường thấp.
- **P25:** tứ phân vị dưới.
- **P50:** trung vị.
- **P75:** tứ phân vị trên.
- **P90, P95, P99:** các vùng đuôi cao; phục vụ latency SLO và nhận diện tail regression.
- **Min/Max:** các cực trị, nhưng rất nhạy với một lỗi đơn lẻ.

Một giá trị P95 xấp xỉ 157,7 ms trên một mẫu nhỏ **không có nghĩa có một quan sát thật bằng 157,7 ms**. Đây có thể là kết quả của **phương pháp nội suy**.

### 4.2. Quy ước tính trong bài

Với \(n\) giá trị được sắp tăng \(x_{(1)},\ldots,x_{(n)}\), dùng nội suy tuyến tính kiểu PostgreSQL `percentile_cont`:

\[
h=(n-1)p,\qquad 0\le p\le1.
\]

Đặt \(j=\lfloor h\rfloor\), \(a=h-j\); khi đánh số từ 0:

\[
Q(p)=(1-a)x_{[j]}+a\,x_{[j+1]}.
\]

Ở biên \(j=n-1\), lấy giá trị cuối. Quy ước này cần được **giữ giống nhau trong SQL, Java và dashboard**. `percentile_disc` hoặc phương pháp nearest-rank có thể cho kết quả khác, đặc biệt với P95/P99 trên ít mẫu.

### 4.3. Tính tay ở kỳ chuẩn

Tập BASELINE đã sắp:

~~~text
90, 92, 94, 96, 98, 100, 102, 104, 106, 108
~~~

Với \(n=10\):

- P10: \(h=0,9\) → \(90+0,9(92-90)=\mathbf{91,8}\).
- P25: \(h=2,25\) → \(94+0,25(96-94)=\mathbf{94,5}\).
- P50: \(h=4,5\) → \(98+0,5(100-98)=\mathbf{99}\).
- P75: \(h=6,75\) → \(102+0,75(104-102)=\mathbf{103,5}\).
- P90: \(h=8,1\) → \(106+0,1(108-106)=\mathbf{106,2}\).
- P95: \(h=8,55\) → \(106+0,55(108-106)=\mathbf{107,1}\).
- P99: \(h=8,91\) → \(106+0,91(108-106)=\mathbf{107,82}\).

### 4.4. Tính tay ở kỳ hiện tại

Tập CURRENT:

~~~text
90, 92, 94, 96, 98, 100, 102, 104, 106, 200
~~~

Tất cả tám giá trị đầu và giá trị thứ chín giữ nguyên. Vì thế P10/P25/P50/P75 **không đổi**.

- P90: \(106+0,1(200-106)=\mathbf{115,4}\).
- P95: \(106+0,55(200-106)=\mathbf{157,7}\).
- P99: \(106+0,91(200-106)=\mathbf{191,54}\).

Vậy P50 vẫn **99 ms**, trong khi P95 tăng **50,6 ms**, tương đương khoảng **47,25%** so với kỳ chuẩn.

**Kết luận đúng:** phần đuôi cao trong *mẫu minh họa* đã thay đổi. **Kết luận chưa được chứng minh:** toàn bộ hệ thống chậm 47,25%, vì đó là chênh P95 của n=10, không phải chênh trung bình hay bằng chứng lỗi nguồn.

## 5. Độ phân tán: SD, IQR và MAD cho những góc nhìn khác nhau

### 5.1. Trung bình và độ lệch chuẩn mẫu

Với \(n\) quan sát:

\[
\bar{x}=\frac{\sum x_i}{n},\qquad
s=\sqrt{\frac{\sum(x_i-\bar{x})^2}{n-1}},\quad n\ge2.
\]

Ví dụ:

- BASELINE: mean = **99 ms**, sample SD ≈ **6,055 ms**.
- CURRENT: mean = **108,2 ms**, sample SD ≈ **32,666 ms**.

Độ lệch chuẩn mẫu tăng khoảng:

\[
\frac{32{,}666}{6{,}055}\approx5{,}395\text{ lần}.
\]

**Vì sao?** Giá trị 200 kéo cả mean lẫn tổng bình phương độ lệch. SD hữu ích khi muốn phát hiện thay đổi toàn phương sai, nhưng dễ phản ứng mạnh với một cực trị. Không nên mặc định xem SD tăng là tất cả các cửa sổ đều biến động nhiều hơn.

### 5.2. IQR (interquartile range)

\[
IQR=Q(0{,}75)-Q(0{,}25).
\]

Cả hai kỳ:

\[
IQR=103{,}5-94{,}5=\mathbf{9\ ms}.
\]

IQR **không đổi** vì 50% dữ liệu ở vùng giữa không đổi, dù điểm đuôi phải tăng từ 108 lên 200.

Kết luận “IQR ổn nên không có drift” là sai; cần theo dõi **nhiều đặc trưng phân bố**.

### 5.3. Median Absolute Deviation (MAD)

Trung vị hai kỳ đều \(m=99\). MAD thô:

\[
MAD_{raw}=\operatorname{median}(|x_i-m|)=\mathbf{5\ ms}
\]

cho **cả hai kỳ**. Dữ liệu BASELINE có độ lệch quanh 99:

~~~text
9, 7, 5, 3, 1, 1, 3, 5, 7, 9
~~~

CURRENT thay độ lệch cuối 9 bằng 101 nhưng trung vị các độ lệch vẫn 5.

Trong bài này, MAD là **median absolute deviation thô**, chưa nhân hệ số ~1,4826. Dùng tên rõ khi triển khai; không nhầm với *mean absolute deviation*.

### 5.4. Cách đọc các số liệu cùng lúc

| Thống kê | BASELINE | CURRENT | Chênh lệch |
|---|---:|---:|---:|
| Số quan sát đủ điều kiện | 10 | 10 | 0 |
| Mean (ms) | 99,0 | 108,2 | +9,2 |
| Sample SD (ms) | 6,055 | 32,666 | +26,611 |
| P10 (ms) | 91,8 | 91,8 | 0 |
| P25 (ms) | 94,5 | 94,5 | 0 |
| P50 (ms) | 99,0 | 99,0 | 0 |
| P75 (ms) | 103,5 | 103,5 | 0 |
| P90 (ms) | 106,2 | 115,4 | +9,2 |
| P95 (ms) | 107,1 | 157,7 | +50,6 |
| P99 (ms) | 107,82 | 191,54 | +83,72 |
| IQR (ms) | 9,0 | 9,0 | 0 |
| MAD raw (ms) | 5,0 | 5,0 | 0 |

Đó là một trường hợp điển hình: **trung tâm và phân tán robust ổn định, nhưng đuôi cao thay đổi mạnh**. Nếu chỉ theo dõi P50/IQR/MAD, bạn có thể bỏ sót điểm tail; nếu chỉ theo dõi SD, bạn có thể phóng đại một thay đổi ít quan sát.

### 5.5. Nếu baseline bằng 0 hoặc median gần 0

Tỷ lệ phần trăm \((Q_{cur}-Q_{ref})/Q_{ref}\) **không xác định nếu \(Q_{ref}=0\)**. Nếu mẫu số rất nhỏ, tỷ lệ tương đối có thể cực lớn dù chênh tuyệt đối không đáng kể.

Nên lưu **chênh tuyệt đối theo đơn vị**, tỷ lệ tương đối khi mẫu số hợp lệ, và trạng thái `UNDEFINED_BASELINE_ZERO` nếu không tính được. Với tỷ lệ lỗi hoặc độ trễ thấp, ngưỡng cần gắn ý nghĩa nghiệp vụ, không chỉ phần trăm.

## 6. Tần suất giá trị: số lần xuất hiện khác tỷ trọng

### 6.1. Histogram category của ví dụ

Hai kỳ đều có 10 quan sát đủ điều kiện (mỗi hàng có một channel):

| Channel | BASELINE count | BASELINE tỷ trọng | CURRENT count | CURRENT tỷ trọng |
|---|---:|---:|---:|---:|
| WEB | 6 | 60% | 3 | 30% |
| APP | 3 | 30% | 4 | 40% |
| POS | 1 | 10% | 3 | 30% |
| **Tổng** | **10** | **100%** | **10** | **100%** |

WEB giảm **30 điểm phần trăm**, APP tăng **10 điểm**, POS tăng **20 điểm**. Việc cả hai kỳ có 10 hàng giúp dễ so, nhưng production có thể có n khác nhau; phải dùng **tỷ trọng** để so phân bố và **count/coverage** để phát hiện mất dữ liệu.

### 6.2. Count, proportion và mẫu số

Với category \(c\):

\[
p_t(c)=\frac{n_t(c)}{N_t},\quad N_t>0.
\]

Trong đó \(N_t\) là **tổng số bản ghi đủ điều kiện theo hợp đồng trong kỳ t**. Nếu current có 100 lần WEB còn baseline 60 nhưng tổng current lớn gấp 10, kết luận “WEB tăng tỷ trọng” có thể hoàn toàn sai.

Cần công bố:

- `category_count`: số hàng thuộc danh mục.
- `category_share`: tỷ trọng trong tập đủ điều kiện.
- `raw_missing_category_count`: số hàng thiếu category trên RAW.
- `invalid_category_count`: giá trị chưa thuộc danh mục đã duyệt.
- `unknown_or_pending_count`: hàng chưa xác minh, chưa được xem là “không có drift”.

### 6.3. Tần suất giá trị số và khoảng giá trị

Ngoài channel, có thể theo dõi **tần suất đuôi lớn**:

\[
\operatorname{HighLatencyRate}
=\frac{\#\{x>110\ \mathrm{ms}\}}{\#\{\text{eligible }x\}}.
\]

- BASELINE: 0/10 = **0%**.
- CURRENT: 1/10 = **10%** (giá trị 200).

Đây là **ngưỡng tuyệt đối theo đơn vị** minh họa, khác với P95. Có thể chia thành bins cố định `<100`, `100–109`, `110–149`, `≥150` và so histogram hai kỳ.

Nếu bin boundaries thay đổi theo mỗi kỳ, hai histogram không so trực tiếp được. Cần định nghĩa **cùng bins/canonicalization/đơn vị** và lưu version.

### 6.4. Tần suất của *giá trị chính xác* cần thận trọng

Với metric liên tục có nhiều giá trị không trùng, top-K exact values không ổn định. Thường hữu ích hơn khi dùng quantile, histogram cố định hoặc density summary.

Với dữ liệu rời rạc như `status_code`, `currency`, `channel_code` và error code, top-K và tỷ lệ danh mục hiếm/mới có thể phát hiện thay đổi quan trọng.

## 7. Đo thay đổi tần suất bằng TVD và PSI

### 7.1. Total Variation Distance (TVD)

Với hai phân phối category \(p(c)\), \(q(c)\) cùng tập danh mục \(C\):

\[
TVD(p,q)=\frac12\sum_{c\in C}|q(c)-p(c)|.
\]

Với WEB, APP, POS:

\[
TVD=\frac12(|0{,}3-0{,}6|
+|0{,}4-0{,}3|
+|0{,}3-0{,}1|)
=\frac12(0{,}3+0{,}1+0{,}2)
=\mathbf{0{,}30}.
\]

TVD nằm trong **[0,1]**. Giá trị 0 nghĩa là cùng tỷ trọng trên các bins/category đang xét; 1 là hai phân phối không chồng lấp về category. Với ví dụ, 0,30 thể hiện mức chênh phân bố có tổng phần dịch chuyển **30% khối lượng xác suất** trên hệ category đã xác định.

**TVD=0,30 không phải xác suất lỗi 30%**, cũng không phải kết quả kiểm định ý nghĩa thống kê. Với 10 hàng mỗi kỳ, bất định lấy mẫu lớn.

### 7.2. Population Stability Index (PSI)

Một chỉ số khác thường dùng khi theo dõi drift trên **bins cố định**:

\[
PSI(p,q)=\sum_{c\in C}
(q_c-p_c)\ln\left(\frac{q_c}{p_c}\right).
\]

Với ba channel đều có tỷ trọng dương:

\[
PSI=
(0{,}3-0{,}6)\ln(0{,}3/0{,}6)
+(0{,}4-0{,}3)\ln(0{,}4/0{,}3)
+(0{,}3-0{,}1)\ln(0{,}3/0{,}1)
\approx\mathbf{0{,}4564}.
\]

Các ngưỡng PSI thường được trích dẫn trên Internet chỉ là **kinh nghiệm theo bối cảnh**, không phải chuẩn thống kê phổ quát. Giá trị này với n=10/10 chỉ minh họa công thức.

### 7.3. Khi một category có tỷ trọng bằng 0

Nếu baseline không có category `NEW_CHANNEL` nhưng current có, biểu thức \(\ln(q/p)\) **không xác định** tại \(p=0\). Không thay 0 bằng epsilon tùy tiện rồi so PSI với ngưỡng cũ.

Các hướng đúng:

1. Gắn cờ riêng `NEW_CATEGORY_DETECTED`.
2. Nếu dùng PSI, xác định **smoothing** trước với hằng số, tập category, chính sách và version nhất quán.
3. Lưu cả **raw count** để thấy category mới chỉ có 1 trường hợp hay đã phổ biến.
4. Giới hạn top-K và nhóm `OTHER` dựa trên **reference taxonomy cố định**, không tạo OTHER khác nhau ở mỗi kỳ.
5. Không xóa category mới chỉ để phép log không bị chia cho 0.

TVD có thể tính kể cả khi một hoặc nhiều category có tỷ trọng 0, miễn **hai phân phối đều có mẫu số dương** và cùng universe category. Đó là một ưu điểm thực hành.

### 7.4. PSI, TVD không thay thế kiểm tra coverage

Nếu source ngừng gửi các bản ghi WEB, tỷ trọng APP/POS sẽ tăng. Phân bố có drift, nhưng nguyên nhân có thể là **thiếu dữ liệu** chứ không phải thay đổi hành vi khách hàng.

Vì vậy kết quả TVD/PSI phải đặt cạnh **expected manifest**, completeness theo category/source và số bản ghi bị lỗi hoặc chưa tới.

## 8. Bộ dữ liệu xuyên suốt: 24 raw, 20 hàng đủ điều kiện

Chúng ta dùng một nguồn `SHOP_A`, một metric latency có đơn vị ms và một channel trong ba mã `WEB/APP/POS`. Tên kỳ BASELINE và CURRENT lần lượt gắn với ngày **25/11/2026** và **09/12/2026** (UTC), mỗi row là một cửa sổ năm phút.

### 8.1. Mười quan sát đủ điều kiện của mỗi kỳ

| raw_id | Kỳ | latency_ms | channel |
|---|---|---:|---|
| B01 | BASELINE | 90 | WEB |
| B02 | BASELINE | 92 | WEB |
| B03 | BASELINE | 94 | WEB |
| B04 | BASELINE | 96 | WEB |
| B05 | BASELINE | 98 | WEB |
| B06 | BASELINE | 100 | WEB |
| B07 | BASELINE | 102 | APP |
| B08 | BASELINE | 104 | APP |
| B09 | BASELINE | 106 | APP |
| B10 | BASELINE | 108 | POS |
| C01 | CURRENT | 90 | WEB |
| C02 | CURRENT | 92 | WEB |
| C03 | CURRENT | 94 | WEB |
| C04 | CURRENT | 96 | APP |
| C05 | CURRENT | 98 | APP |
| C06 | CURRENT | 100 | APP |
| C07 | CURRENT | 102 | APP |
| C08 | CURRENT | 104 | POS |
| C09 | CURRENT | 106 | POS |
| C10 | CURRENT | 200 | POS |

### 8.2. Bốn hàng raw chưa đủ điều kiện

| raw_id | Kỳ | latency_raw | channel_raw | Mã lỗi ưu tiên |
|---|---|---|---|---|
| B11 | BASELINE | NULL | WEB | `MISSING_LATENCY` |
| C11 | CURRENT | `"N/A"` | APP | `INVALID_LATENCY_FORMAT` |
| C12 | CURRENT | `"-5"` | POS | `INVALID_NEGATIVE_LATENCY` |
| C13 | CURRENT | `"110"` | NULL | `MISSING_CHANNEL` |

Hợp đồng minh họa yêu cầu **cả latency và channel hợp lệ** để vào **tập complete-case dùng đồng thời cho numeric và category**. Do đó B11, C11–C13 vẫn phải được giữ trong bảng audit nhưng **không** vào phép tính phân bố chính.

**Giới hạn quan trọng:** C13 có latency hợp lệ 110 ms nhưng channel thiếu. Nếu nghiên cứu latency **đơn biến**, có thể cho C13 vào mẫu numeric theo một chính sách khác, làm kết quả quantile current thay đổi. Bài cố định tập complete-case để cả hai phương pháp dùng cùng 10 hàng; trong production nên đo **coverage của từng field** và phân tích *selection bias* thay vì luôn bỏ hàng thiếu channel khỏi phép tính latency.

### 8.3. Row conservation và coverage

| Kỳ | Raw rows | Eligible cả hai trường | Không đủ điều kiện | Tỷ lệ eligible/raw |
|---|---:|---:|---:|---:|
| BASELINE | 11 | 10 | 1 | 90,91% |
| CURRENT | 13 | 10 | 3 | 76,92% |
| **Tổng** | **24** | **20** | **4** | **83,33%** |

\[
24=20+1+1+1+1.
\]

Bốn hàng lỗi có các lý do riêng: thiếu latency 1, định dạng latency sai 1, latency âm 1, thiếu channel 1.

**Một tín hiệu chất lượng độc lập:** complete-case coverage current giảm so với baseline. Dù hai tập đủ điều kiện có cùng n=10, không được kết luận mức completeness không đổi.

### 8.4. Vì sao hai bộ số liệu có tính giáo dục?

- Một điểm cực đoan current làm **P95, P99 và SD** tăng rõ, P50/IQR/MAD vẫn giữ nguyên.
- Cấu trúc channel chuyển từ **WEB 60%/APP 30%/POS 10%** sang **WEB 30%/APP 40%/POS 30%**.
- Raw/current có thêm lỗi, cho thấy đánh giá drift phải đi kèm validity/completeness.
- Một giá trị latency hợp lệ bị loại khỏi complete-case vì channel thiếu, nhắc ta **mẫu số là quyết định thiết kế**.
- Số mẫu rất nhỏ; chỉ dùng để **minh họa phép tính**, không suy ra drift có ý nghĩa thống kê hoặc kết luận lỗi thật.

## 9. PostgreSQL: tạo bảng và dữ liệu raw

Ví dụ dùng **PostgreSQL** với bảng tạm, giúp chạy thử trong một phiên làm việc. Trong production, raw cần giữ bất biến, có source offset/batch, schema version và retention theo chính sách.

~~~sql
CREATE TEMP TABLE dq_drift_raw (
    raw_id TEXT PRIMARY KEY,
    period_name TEXT NOT NULL CHECK (
        period_name IN ('BASELINE', 'CURRENT')
    ),
    source_system TEXT NOT NULL,
    window_start TIMESTAMPTZ NOT NULL,
    latency_raw TEXT,
    channel_raw TEXT,
    UNIQUE (source_system, window_start)
);

INSERT INTO dq_drift_raw
  (raw_id, period_name, source_system, window_start,
   latency_raw, channel_raw)
VALUES
 ('B01','BASELINE','SHOP_A','2026-11-25 09:00+00','90','WEB'),
 ('B02','BASELINE','SHOP_A','2026-11-25 09:05+00','92','WEB'),
 ('B03','BASELINE','SHOP_A','2026-11-25 09:10+00','94','WEB'),
 ('B04','BASELINE','SHOP_A','2026-11-25 09:15+00','96','WEB'),
 ('B05','BASELINE','SHOP_A','2026-11-25 09:20+00','98','WEB'),
 ('B06','BASELINE','SHOP_A','2026-11-25 09:25+00','100','WEB'),
 ('B07','BASELINE','SHOP_A','2026-11-25 09:30+00','102','APP'),
 ('B08','BASELINE','SHOP_A','2026-11-25 09:35+00','104','APP'),
 ('B09','BASELINE','SHOP_A','2026-11-25 09:40+00','106','APP'),
 ('B10','BASELINE','SHOP_A','2026-11-25 09:45+00','108','POS'),
 ('B11','BASELINE','SHOP_A','2026-11-25 09:50+00',NULL,'WEB'),
 ('C01','CURRENT','SHOP_A','2026-12-09 09:00+00','90','WEB'),
 ('C02','CURRENT','SHOP_A','2026-12-09 09:05+00','92','WEB'),
 ('C03','CURRENT','SHOP_A','2026-12-09 09:10+00','94','WEB'),
 ('C04','CURRENT','SHOP_A','2026-12-09 09:15+00','96','APP'),
 ('C05','CURRENT','SHOP_A','2026-12-09 09:20+00','98','APP'),
 ('C06','CURRENT','SHOP_A','2026-12-09 09:25+00','100','APP'),
 ('C07','CURRENT','SHOP_A','2026-12-09 09:30+00','102','APP'),
 ('C08','CURRENT','SHOP_A','2026-12-09 09:35+00','104','POS'),
 ('C09','CURRENT','SHOP_A','2026-12-09 09:40+00','106','POS'),
 ('C10','CURRENT','SHOP_A','2026-12-09 09:45+00','200','POS'),
 ('C11','CURRENT','SHOP_A','2026-12-09 09:50+00','N/A','APP'),
 ('C12','CURRENT','SHOP_A','2026-12-09 09:55+00','-5','POS'),
 ('C13','CURRENT','SHOP_A','2026-12-09 10:00+00','110',NULL);
~~~

### 9.1. Raw không nên bị mất khi xử lý trùng

Ràng buộc `UNIQUE(source_system, window_start)` của bảng thực hành bảo vệ grain **trong snapshot này**. Với ingestion thật, cần lưu mọi delivery attempt hoặc nguồn log bất biến, rồi phân biệt **retry giống hệt, sửa bản hợp lệ và payload xung đột**. Không được từ chối dữ liệu trùng một cách âm thầm rồi báo toàn bộ nguồn “không có vấn đề”.

### 9.2. Profiling nguyên liệu trước chuyển kiểu

~~~sql
SELECT
    period_name,
    COUNT(*) AS raw_rows,
    COUNT(*) FILTER (
        WHERE latency_raw IS NULL
           OR BTRIM(latency_raw) = ''
    ) AS raw_missing_latency,
    COUNT(*) FILTER (
        WHERE channel_raw IS NULL
           OR BTRIM(channel_raw) = ''
    ) AS raw_missing_channel,
    COUNT(*) FILTER (
        WHERE latency_raw IS NOT NULL
          AND BTRIM(latency_raw) = 'N/A'
    ) AS literal_na_latency
FROM dq_drift_raw
GROUP BY period_name
ORDER BY period_name;
~~~

Kỳ BASELINE có raw_missing_latency = **1**; CURRENT có raw_missing_channel = **1** và literal_na_latency = **1**. Số âm được phân loại riêng ở bước domain; không trộn nó với NULL.

## 10. PostgreSQL: phân loại an toàn rồi mới tính phân bố

### 10.1. Vì sao phải kiểm tra trước CAST?

Nếu chạy `latency_raw::integer` cho toàn raw, chuỗi `"N/A"` có thể làm lỗi truy vấn. Nếu dùng `COALESCE(latency_raw, '0')`, missing thành độ trễ 0 giả. Nếu tự biến latency âm thành trị tuyệt đối, bạn biến **lỗi miền** thành một giá trị có vẻ bình thường.

Hợp đồng ví dụ chấp nhận **1–9 chữ số ASCII** cho latency không âm. Giá trị 0 hợp lệ; `-5` không hợp lệ. Giới hạn 9 chữ số là guardrail parse minh họa để số nằm trong miền `integer`.

### 10.2. Tạo view kết quả validation

~~~sql
CREATE TEMP VIEW dq_drift_validated AS
WITH surface AS (
    SELECT
        raw_id,
        period_name,
        source_system,
        window_start,
        NULLIF(BTRIM(latency_raw), '') AS latency_text,
        UPPER(NULLIF(BTRIM(channel_raw), ''))
            AS channel_code
    FROM dq_drift_raw
),
shape_checks AS (
    SELECT
        s.*,
        COALESCE(
            latency_text ~ '^[0-9]{1,9}$',
            FALSE
        ) AS latency_shape_ok
    FROM surface AS s
)
SELECT
    raw_id,
    period_name,
    source_system,
    window_start,
    latency_text,
    channel_code,
    CASE
      WHEN latency_shape_ok THEN latency_text::integer
    END AS latency_ms,
    CASE
      WHEN latency_text IS NULL
        THEN 'MISSING_LATENCY'
      WHEN latency_text ~ '^-[0-9]+$'
        THEN 'INVALID_NEGATIVE_LATENCY'
      WHEN NOT latency_shape_ok
        THEN 'INVALID_LATENCY_FORMAT'
      WHEN channel_code IS NULL
        THEN 'MISSING_CHANNEL'
      WHEN channel_code NOT IN ('WEB','APP','POS')
        THEN 'INVALID_CHANNEL'
      ELSE 'ELIGIBLE'
    END AS validation_status
FROM shape_checks;
~~~

Đặc điểm:

- `latency_ms` chỉ được cast khi regex cho phép.
- `channel_code` chuẩn hóa chữ hoa mã ASCII theo contract.
- Hàng thiếu channel nhưng latency hợp lệ (C13) vẫn lưu `latency_ms=110` để profiling, song không đạt `ELIGIBLE` của tập complete-case.
- Không xóa raw hay tự điền channel.
- View lưu **reason đầu tiên** theo mức ưu tiên đã xác định; production có thể lưu **tất cả lỗi theo rule** riêng.

### 10.3. Row conservation theo kỳ

~~~sql
SELECT
    period_name,
    COUNT(*) AS raw_rows,
    COUNT(*) FILTER (
        WHERE validation_status = 'ELIGIBLE'
    ) AS eligible_rows,
    COUNT(*) FILTER (
        WHERE validation_status = 'MISSING_LATENCY'
    ) AS missing_latency_rows,
    COUNT(*) FILTER (
        WHERE validation_status = 'INVALID_LATENCY_FORMAT'
    ) AS invalid_format_rows,
    COUNT(*) FILTER (
        WHERE validation_status = 'INVALID_NEGATIVE_LATENCY'
    ) AS negative_latency_rows,
    COUNT(*) FILTER (
        WHERE validation_status = 'MISSING_CHANNEL'
    ) AS missing_channel_rows
FROM dq_drift_validated
GROUP BY period_name
ORDER BY period_name;
~~~

Kỳ BASELINE: raw = **11**, eligible = **10**, missing_latency = **1**. Kỳ CURRENT: raw = **13**, eligible = **10**, invalid_format = **1**, negative_latency = **1**, missing_channel = **1**.

Kiểm tra tổng:

\[
N_{raw}=N_{eligible}+N_{missing}+N_{invalid}
\]

chỉ hợp lệ khi **mỗi raw row có một trạng thái cuối**. Nếu lưu lỗi theo từng rule, một hàng có thể bị đếm nhiều lần trong báo cáo rule violations; khi ấy cần dùng `COUNT(DISTINCT raw_id)` cho hàng có lỗi.

### 10.4. Không nhầm 20 complete-case với 21 latency hợp lệ

Trên **từng trường**, có **21 hàng latency hợp lệ** (10 BASELINE, 11 CURRENT); có **23 hàng channel hợp lệ** (11 BASELINE, 12 CURRENT). Nhưng trong tập có **đủ cả hai** là 20 hàng.

**Khác biệt mẫu số này quan trọng.** Một chỉ số latency univariate có thể dùng 21 hàng; bài chủ ý dùng complete-case 20 để so sánh đồng nhất hai biến. Dashboard nên lưu cả ba loại mẫu số, điều tra xem missing có phụ thuộc latency hoặc channel hay không.

## 11. PostgreSQL: phân vị, mean, SD, IQR và MAD

### 11.1. Profile numeric bằng một view có thể chạy lại

~~~sql
CREATE TEMP VIEW dq_drift_numeric_profile AS
WITH eligible AS (
    SELECT
        period_name,
        source_system,
        latency_ms::double precision AS x
    FROM dq_drift_validated
    WHERE validation_status = 'ELIGIBLE'
),
percentiles AS (
    SELECT
        period_name,
        source_system,
        COUNT(*) AS n,
        AVG(x) AS mean_ms,
        STDDEV_SAMP(x) AS sample_sd_ms,
        percentile_cont(0.10) WITHIN GROUP (
            ORDER BY x
        ) AS p10,
        percentile_cont(0.25) WITHIN GROUP (
            ORDER BY x
        ) AS p25,
        percentile_cont(0.50) WITHIN GROUP (
            ORDER BY x
        ) AS p50,
        percentile_cont(0.75) WITHIN GROUP (
            ORDER BY x
        ) AS p75,
        percentile_cont(0.90) WITHIN GROUP (
            ORDER BY x
        ) AS p90,
        percentile_cont(0.95) WITHIN GROUP (
            ORDER BY x
        ) AS p95,
        percentile_cont(0.99) WITHIN GROUP (
            ORDER BY x
        ) AS p99
    FROM eligible
    GROUP BY period_name, source_system
),
deviations AS (
    SELECT
        e.period_name,
        e.source_system,
        ABS(e.x - p.p50) AS abs_deviation
    FROM eligible AS e
    JOIN percentiles AS p
      ON p.period_name = e.period_name
     AND p.source_system = e.source_system
),
mad_by_period AS (
    SELECT
        period_name,
        source_system,
        percentile_cont(0.50) WITHIN GROUP (
            ORDER BY abs_deviation
        ) AS mad_raw
    FROM deviations
    GROUP BY period_name, source_system
)
SELECT
    p.period_name,
    p.source_system,
    p.n,
    p.mean_ms,
    p.sample_sd_ms,
    p.p10, p.p25, p.p50, p.p75,
    p.p90, p.p95, p.p99,
    (p.p75 - p.p25) AS iqr,
    m.mad_raw
FROM percentiles AS p
JOIN mad_by_period AS m
  ON m.period_name = p.period_name
 AND m.source_system = p.source_system;
~~~

Bước đầu tính `percentile_cont`; bước sau tính độ lệch tuyệt đối rồi **lấy trung vị một lần nữa** để có MAD. Không nhầm MAD với `AVG(ABS(x-AVG(x)))`.

### 11.2. Xem kết quả

~~~sql
SELECT
    period_name, n,
    ROUND(mean_ms::numeric, 3) AS mean_ms,
    ROUND(sample_sd_ms::numeric, 3) AS sample_sd_ms,
    ROUND(p10::numeric, 2) AS p10,
    ROUND(p50::numeric, 2) AS p50,
    ROUND(p90::numeric, 2) AS p90,
    ROUND(p95::numeric, 2) AS p95,
    ROUND(p99::numeric, 2) AS p99,
    ROUND(iqr::numeric, 2) AS iqr,
    ROUND(mad_raw::numeric, 2) AS mad_raw
FROM dq_drift_numeric_profile
ORDER BY period_name;
~~~

Kết quả theo bảng mục 5: BASELINE mean **99**, sample SD **6,055**, P95 **107,1**; CURRENT mean **108,2**, SD **32,666**, P95 **157,7**. Cả hai có P50 **99**, IQR **9**, MAD raw **5**.

### 11.3. So chênh lệch và tránh chia cho baseline 0

~~~sql
SELECT
    c.source_system,
    b.n AS baseline_n,
    c.n AS current_n,
    ROUND((c.p50 - b.p50)::numeric, 2)
        AS p50_delta_ms,
    ROUND((c.p90 - b.p90)::numeric, 2)
        AS p90_delta_ms,
    ROUND((c.p95 - b.p95)::numeric, 2)
        AS p95_delta_ms,
    ROUND(
      (100.0 * (c.p95 - b.p95)
        / NULLIF(b.p95, 0))::numeric, 2
    ) AS p95_delta_pct,
    ROUND((c.sample_sd_ms - b.sample_sd_ms)::numeric, 3)
        AS sd_delta_ms,
    ROUND((c.iqr - b.iqr)::numeric, 2)
        AS iqr_delta_ms
FROM dq_drift_numeric_profile AS b
JOIN dq_drift_numeric_profile AS c
  ON c.source_system = b.source_system
WHERE b.period_name = 'BASELINE'
  AND c.period_name = 'CURRENT';
~~~

Kết quả dự kiến:

~~~text
baseline_n     = 10
current_n      = 10
p50_delta_ms   = 0.00
p90_delta_ms   = 9.20
p95_delta_ms   = 50.60
p95_delta_pct  = 47.25
sd_delta_ms    ≈ 26.611
iqr_delta_ms   = 0.00
~~~

Với hai kỳ không có giá trị đủ điều kiện, cần bổ sung tập kỳ kỳ vọng rồi `LEFT JOIN` và trả `NO_EVALUABLE_DATA`. `INNER JOIN` ở đây chỉ minh họa hai kỳ **đều có** dữ liệu; không phù hợp nếu muốn phát hiện kỳ biến mất.

### 11.4. Quantile estimation cần sample-size guardrail

P95 trên **10** mẫu chịu ảnh hưởng rất lớn từ giá trị lớn nhất do vị trí nội suy nằm giữa điểm thứ 9 và 10. Production nên:

- Đặt `minimum_sample_size` theo biến động metric và độ tin cậy mong muốn.
- Theo dõi **khoảng bất định** bằng bootstrap nếu phù hợp, hoặc backtest trên lịch sử.
- Giữ nguyên phương pháp percentile giữa các môi trường.
- Không tự đánh đồng chênh 50,6 ms trên n=10 với một regression thống kê đã được chứng minh.

## 12. PostgreSQL: histogram và tần suất category

### 12.1. Đếm frequency và proportion theo kỳ

~~~sql
WITH eligible AS (
    SELECT period_name, channel_code
    FROM dq_drift_validated
    WHERE validation_status = 'ELIGIBLE'
),
period_totals AS (
    SELECT period_name, COUNT(*) AS total_rows
    FROM eligible
    GROUP BY period_name
),
categories(channel_code) AS (
    VALUES ('WEB'), ('APP'), ('POS')
),
periods(period_name) AS (
    VALUES ('BASELINE'), ('CURRENT')
),
observed AS (
    SELECT
        period_name, channel_code, COUNT(*) AS n
    FROM eligible
    GROUP BY period_name, channel_code
)
SELECT
    p.period_name,
    c.channel_code,
    COALESCE(o.n, 0) AS frequency,
    ROUND(
      (100.0 * COALESCE(o.n,0)
       / NULLIF(t.total_rows,0))::numeric, 2
    ) AS share_percent
FROM periods AS p
CROSS JOIN categories AS c
LEFT JOIN period_totals AS t
  ON t.period_name = p.period_name
LEFT JOIN observed AS o
  ON o.period_name = p.period_name
 AND o.channel_code = c.channel_code
ORDER BY p.period_name, c.channel_code;
~~~

Expected:

~~~text
BASELINE APP 3 30.00
BASELINE POS 1 10.00
BASELINE WEB 6 60.00
CURRENT  APP 4 40.00
CURRENT  POS 3 30.00
CURRENT  WEB 3 30.00
~~~

Vì query bắt đầu từ **periods × canonical categories**, category chưa xuất hiện trong một kỳ vẫn trả về **0** khi kỳ có mẫu số, không biến mất khỏi dashboard.

### 12.2. Histogram các bins numeric cố định

~~~sql
WITH binned AS (
    SELECT
        period_name,
        CASE
          WHEN latency_ms < 100 THEN '01_UNDER_100'
          WHEN latency_ms < 110 THEN '02_100_TO_109'
          WHEN latency_ms < 150 THEN '03_110_TO_149'
          ELSE '04_150_OR_MORE'
        END AS latency_bin
    FROM dq_drift_validated
    WHERE validation_status = 'ELIGIBLE'
)
SELECT
    period_name,
    latency_bin,
    COUNT(*) AS observations
FROM binned
GROUP BY period_name, latency_bin
ORDER BY period_name, latency_bin;
~~~

Dữ liệu:

| Bin | BASELINE | CURRENT |
|---|---:|---:|
| Dưới 100 ms | 5 | 5 |
| 100–109 ms | 5 | 4 |
| 110–149 ms | 0 | 0 |
| Từ 150 ms | 0 | 1 |

Query trên chỉ trả các nhóm có hàng. Nếu cần chart **hiển thị cả bin rỗng**, tạo danh sách bins cố định và `CROSS JOIN` với periods rồi `LEFT JOIN` số đếm.

### 12.3. Theo dõi một ngưỡng nghiệp vụ có đơn vị

~~~sql
SELECT
    period_name,
    COUNT(*) AS n,
    COUNT(*) FILTER (
      WHERE latency_ms > 110
    ) AS above_110_ms,
    ROUND(
      100.0 * COUNT(*) FILTER (
        WHERE latency_ms > 110
      ) / NULLIF(COUNT(*),0), 2
    ) AS above_110_pct
FROM dq_drift_validated
WHERE validation_status = 'ELIGIBLE'
GROUP BY period_name
ORDER BY period_name;
~~~

BASELINE **0%**, CURRENT **10%**. Đây là tỷ lệ điểm vượt ngưỡng, không phải tỷ lệ khách hàng, vì grain bài học là **cửa sổ**.

## 13. PostgreSQL: TVD và PSI trên kênh bán hàng

### 13.1. TVD có xử lý category chỉ có ở một kỳ

~~~sql
WITH eligible AS (
    SELECT period_name, channel_code
    FROM dq_drift_validated
    WHERE validation_status = 'ELIGIBLE'
),
baseline_hist AS (
    SELECT channel_code, COUNT(*)::numeric AS n
    FROM eligible
    WHERE period_name = 'BASELINE'
    GROUP BY channel_code
),
current_hist AS (
    SELECT channel_code, COUNT(*)::numeric AS n
    FROM eligible
    WHERE period_name = 'CURRENT'
    GROUP BY channel_code
),
category_universe AS (
    SELECT channel_code FROM baseline_hist
    UNION
    SELECT channel_code FROM current_hist
),
totals AS (
    SELECT
      (SELECT COUNT(*)::numeric FROM eligible
       WHERE period_name = 'BASELINE') AS baseline_n,
      (SELECT COUNT(*)::numeric FROM eligible
       WHERE period_name = 'CURRENT') AS current_n
),
shares AS (
    SELECT
        u.channel_code,
        COALESCE(b.n,0) /
          NULLIF(t.baseline_n,0) AS p_baseline,
        COALESCE(c.n,0) /
          NULLIF(t.current_n,0) AS p_current
    FROM category_universe AS u
    LEFT JOIN baseline_hist AS b USING (channel_code)
    LEFT JOIN current_hist AS c USING (channel_code)
    CROSS JOIN totals AS t
)
SELECT
    ROUND(
      (0.5 * SUM(ABS(p_current - p_baseline)))::numeric,
      4
    ) AS tvd
FROM shares;
~~~

Dự kiến **TVD = 0.3000**. Query dùng union của category từ hai kỳ nên một category mới không bị bỏ qua. Nhưng nếu một kỳ có **0 hàng ELIGIBLE**, cần trả **UNKNOWN/NO_DATA**, không diễn giải NULL thành TVD=0.

Phân biệt **category mới trong phân bố nhưng đã thuộc danh mục hợp lệ** (ví dụ POS đã được phê duyệt, chỉ có tỷ trọng 0 ở baseline) với **mã category chưa được danh mục chấp thuận**. Trường hợp thứ hai bị bộ kiểm tra `INVALID_CHANNEL` chặn ở bước validation và phải xuất hiện trong dashboard chất lượng riêng; không âm thầm đưa nó vào tập eligible dưới taxonomy cũ.

### 13.2. Tính PSI khi mọi category có tỷ trọng dương

Từ CTE `shares` của mục 13.1, có thể thay truy vấn cuối bằng:

~~~sql
SELECT
    CASE
      WHEN COUNT(*) FILTER (
        WHERE p_baseline IS NULL OR p_current IS NULL
           OR p_baseline <= 0 OR p_current <= 0
      ) > 0
        THEN NULL
      ELSE ROUND(
        SUM(
          (p_current - p_baseline)
            * LN(
                NULLIF(p_current, 0)
                / NULLIF(p_baseline, 0)
              )
        )::numeric, 4
      )
    END AS psi
FROM shares;
~~~

Trong ba channel của bài, mọi tỷ trọng đều dương; kết quả **PSI ≈0,4564**. Câu lệnh là một **mảnh thay SELECT** sử dụng lại CTE đã định nghĩa, không phải query đứng độc lập.

Với category 0, chính sách trên chủ động cho **NULL** và yêu cầu xử lý/smoothing có version. Không dùng `COALESCE(PSI,NULL)` thành 0 rồi nói không có drift.

Việc đưa `NULLIF` **vào bên trong phép chia và log** là chủ ý: PostgreSQL có thể đánh giá biểu thức tổng hợp trước khi chọn nhánh `CASE` ngoài cùng. Không chỉ kiểm tra điều kiện 0 ở nhánh `WHEN` rồi để một phép `LN(0)` hoặc chia cho 0 không được bảo vệ bên trong `SUM`.

**Giới hạn:** PSI sẽ nhạy với việc chọn bins/smoothing, còn TVD không cho biết thứ tự mức độ của numeric bins. Khi cần đo “đuôi lệch bao xa về ms”, nên đo trực tiếp quantile delta hoặc khoảng cách có đơn vị như Wasserstein theo phương pháp kiểm chứng.

## 14. Java 17: tính phân vị, dispersion và category TVD

Ví dụ Java chạy trên cùng 24 raw rows. Nó kiểm tra grain và trạng thái đầu vào, rồi áp dụng **nội suy tuyến tính như `percentile_cont`**, độ lệch chuẩn mẫu như `STDDEV_SAMP` và histogram theo cùng tập complete-case.

### 14.1. Chương trình hoàn chỉnh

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
import java.util.TreeMap;
import java.util.TreeSet;
import java.util.regex.Pattern;

public final class DistributionDriftMonitor {
    static final Pattern NONNEGATIVE =
        Pattern.compile("[0-9]{1,9}");
    static final List<String> PERIODS =
        List.of("BASELINE", "CURRENT");
    static final Set<String> CHANNELS =
        Set.of("WEB", "APP", "POS");

    record WindowKey(String source, Instant windowStart) {}

    record Raw(
        String rawId,
        String period,
        String source,
        Instant windowStart,
        String latencyRaw,
        String channelRaw
    ) {}

    record Evaluated(
        Raw raw,
        Integer latencyMs,
        String channelCode,
        String status
    ) {}

    record NumericProfile(
        int n,
        double mean,
        double sampleSd,
        double p10,
        double p25,
        double p50,
        double p75,
        double p90,
        double p95,
        double p99,
        double iqr,
        double madRaw
    ) {}

    static Instant time(String period, String hhmm) {
        String date = switch (period) {
            case "BASELINE" -> "2026-11-25";
            case "CURRENT" -> "2026-12-09";
            default -> throw new IllegalArgumentException(
                "Unsupported period: " + period);
        };
        return Instant.parse(date + "T" + hhmm + ":00Z");
    }

    static Raw row(
        String id, String period, String hhmm,
        String latency, String channel
    ) {
        return new Raw(
            id, period, "SHOP_A",
            time(period, hhmm), latency, channel
        );
    }

    // Equivalent to trimming only outer ASCII spaces in the
    // PostgreSQL exercise; not arbitrary Unicode changes.
    static String normalized(String raw) {
        if (raw == null) return null;
        int left = 0;
        int right = raw.length();
        while (left < right && raw.charAt(left) == ' ') {
            left++;
        }
        while (right > left && raw.charAt(right - 1) == ' ') {
            right--;
        }
        return left == right ? null
                             : raw.substring(left, right);
    }

    static Evaluated evaluate(Raw raw) {
        String latency = normalized(raw.latencyRaw());
        String channel = normalized(raw.channelRaw());
        if (channel != null) {
            channel = channel.toUpperCase(Locale.ROOT);
        }

        boolean latencyShapeOK = latency != null
            && NONNEGATIVE.matcher(latency).matches();
        Integer latencyMs = latencyShapeOK
            ? Integer.valueOf(latency) : null;

        String status;
        if (latency == null) {
            status = "MISSING_LATENCY";
        } else if (latency.matches("-[0-9]+")) {
            status = "INVALID_NEGATIVE_LATENCY";
        } else if (!latencyShapeOK) {
            status = "INVALID_LATENCY_FORMAT";
        } else if (channel == null) {
            status = "MISSING_CHANNEL";
        } else if (!CHANNELS.contains(channel)) {
            status = "INVALID_CHANNEL";
        } else {
            status = "ELIGIBLE";
        }
        return new Evaluated(
            raw, latencyMs, channel, status
        );
    }

    static double quantile(
        List<Double> values, double p
    ) {
        if (values.isEmpty() || p < 0 || p > 1) {
            return Double.NaN;
        }
        List<Double> sorted = new ArrayList<>(values);
        sorted.sort(Comparator.naturalOrder());
        double h = (sorted.size() - 1) * p;
        int lower = (int) Math.floor(h);
        int upper = Math.min(lower + 1, sorted.size() - 1);
        double fraction = h - lower;
        return sorted.get(lower)
            + fraction * (sorted.get(upper)
                        - sorted.get(lower));
    }

    static NumericProfile numericProfile(
        List<Evaluated> eligible
    ) {
        List<Double> x = eligible.stream()
            .map(v -> v.latencyMs().doubleValue())
            .toList();
        int n = x.size();
        if (n < 2) {
            throw new IllegalArgumentException(
                "Need >= 2 valid observations for sample SD");
        }

        double mean = x.stream()
            .mapToDouble(Double::doubleValue)
            .average().orElseThrow();
        double sumSquared = 0;
        for (double value : x) {
            double diff = value - mean;
            sumSquared += diff * diff;
        }
        double sampleSd = Math.sqrt(sumSquared / (n - 1));

        double median = quantile(x, 0.5);
        List<Double> deviations = new ArrayList<>();
        for (double value : x) {
            deviations.add(Math.abs(value - median));
        }
        double madRaw = quantile(deviations, 0.5);
        double p25 = quantile(x, 0.25);
        double p75 = quantile(x, 0.75);

        return new NumericProfile(
            n, mean, sampleSd,
            quantile(x,0.10), p25, median, p75,
            quantile(x,0.90), quantile(x,0.95),
            quantile(x,0.99), p75-p25, madRaw
        );
    }

    static Map<String, Integer> histogram(
        List<Evaluated> eligible
    ) {
        Map<String,Integer> result = new TreeMap<>();
        for (String channel : CHANNELS) {
            result.put(channel, 0);
        }
        for (Evaluated row : eligible) {
            result.merge(row.channelCode(), 1, Integer::sum);
        }
        return result;
    }

    static double tvd(
        Map<String,Integer> reference,
        Map<String,Integer> current
    ) {
        double nRef = reference.values().stream()
            .mapToInt(Integer::intValue).sum();
        double nCur = current.values().stream()
            .mapToInt(Integer::intValue).sum();
        if (nRef == 0 || nCur == 0) return Double.NaN;

        Set<String> all = new TreeSet<>();
        all.addAll(reference.keySet());
        all.addAll(current.keySet());

        double distance = 0;
        for (String category : all) {
            double p = reference.getOrDefault(category,0) / nRef;
            double q = current.getOrDefault(category,0) / nCur;
            distance += Math.abs(q - p);
        }
        return 0.5 * distance;
    }

    static double psiIfAllSharesPositive(
        Map<String,Integer> reference,
        Map<String,Integer> current
    ) {
        double nRef = reference.values().stream()
            .mapToInt(Integer::intValue).sum();
        double nCur = current.values().stream()
            .mapToInt(Integer::intValue).sum();
        if (nRef == 0 || nCur == 0) return Double.NaN;

        Set<String> all = new TreeSet<>();
        all.addAll(reference.keySet());
        all.addAll(current.keySet());
        double psi = 0;
        for (String category : all) {
            double p = reference.getOrDefault(category,0)/nRef;
            double q = current.getOrDefault(category,0)/nCur;
            if (!(p > 0) || !(q > 0)) {
                // New/disappeared category: smoothing policy required.
                return Double.NaN;
            }
            psi += (q-p) * Math.log(q/p);
        }
        return psi;
    }

    static List<Raw> example() {
        return List.of(
            row("B01","BASELINE","09:00","90","WEB"),
            row("B02","BASELINE","09:05","92","WEB"),
            row("B03","BASELINE","09:10","94","WEB"),
            row("B04","BASELINE","09:15","96","WEB"),
            row("B05","BASELINE","09:20","98","WEB"),
            row("B06","BASELINE","09:25","100","WEB"),
            row("B07","BASELINE","09:30","102","APP"),
            row("B08","BASELINE","09:35","104","APP"),
            row("B09","BASELINE","09:40","106","APP"),
            row("B10","BASELINE","09:45","108","POS"),
            row("B11","BASELINE","09:50",null,"WEB"),
            row("C01","CURRENT","09:00","90","WEB"),
            row("C02","CURRENT","09:05","92","WEB"),
            row("C03","CURRENT","09:10","94","WEB"),
            row("C04","CURRENT","09:15","96","APP"),
            row("C05","CURRENT","09:20","98","APP"),
            row("C06","CURRENT","09:25","100","APP"),
            row("C07","CURRENT","09:30","102","APP"),
            row("C08","CURRENT","09:35","104","POS"),
            row("C09","CURRENT","09:40","106","POS"),
            row("C10","CURRENT","09:45","200","POS"),
            row("C11","CURRENT","09:50","N/A","APP"),
            row("C12","CURRENT","09:55","-5","POS"),
            row("C13","CURRENT","10:00","110",null)
        );
    }

    public static void main(String[] args) {
        List<Raw> rows = example();
        Set<String> rawIds = new HashSet<>();
        Set<WindowKey> windowKeys = new HashSet<>();
        Map<String,List<Evaluated>> eligible =
            new HashMap<>();
        Map<String,Integer> statuses = new TreeMap<>();
        Map<String,Integer> rawByPeriod = new TreeMap<>();

        for (Raw raw : rows) {
            if (raw.rawId() == null
                || !rawIds.add(raw.rawId())) {
                throw new IllegalArgumentException(
                    "Missing or duplicate raw ID");
            }
            if (!windowKeys.add(new WindowKey(
                raw.source(), raw.windowStart()))) {
                throw new IllegalArgumentException(
                    "Duplicate business window");
            }

            rawByPeriod.merge(raw.period(), 1, Integer::sum);
            Evaluated e = evaluate(raw);
            statuses.merge(e.status(), 1, Integer::sum);
            if (e.status().equals("ELIGIBLE")) {
                eligible.computeIfAbsent(
                    raw.period(), ignored -> new ArrayList<>()
                ).add(e);
            } else {
                System.out.println(
                    raw.rawId() + " => " + e.status());
            }
        }

        System.out.println("raw=" + rows.size()
            + " statuses=" + statuses);
        Map<String,NumericProfile> profiles =
            new HashMap<>();
        Map<String,Map<String,Integer>> histograms =
            new HashMap<>();

        for (String period : PERIODS) {
            List<Evaluated> data =
                eligible.getOrDefault(period, List.of());
            if (data.size() < 10) {
                System.out.println(
                    period + " => INSUFFICIENT_SAMPLE");
                continue;
            }

            NumericProfile p = numericProfile(data);
            profiles.put(period, p);
            Map<String,Integer> h = histogram(data);
            histograms.put(period, h);

            System.out.printf(
                Locale.ROOT,
                "%s raw=%d eligible=%d mean=%.3f sd=%.3f"
                  + " p50=%.2f p90=%.2f p95=%.2f p99=%.2f"
                  + " iqr=%.2f mad_raw=%.2f%n",
                period, rawByPeriod.get(period), p.n(),
                p.mean(), p.sampleSd(), p.p50(), p.p90(),
                p.p95(), p.p99(), p.iqr(), p.madRaw()
            );
            System.out.println(
                period + " channel_counts=" + h);
        }

        if (profiles.size() == PERIODS.size()) {
            NumericProfile b = profiles.get("BASELINE");
            NumericProfile c = profiles.get("CURRENT");
            double p95Delta = c.p95() - b.p95();
            System.out.printf(
                Locale.ROOT,
                "p95_delta_ms=%.2f p50_delta_ms=%.2f%n",
                p95Delta, c.p50()-b.p50()
            );

            Map<String,Integer> h0 =
                histograms.get("BASELINE");
            Map<String,Integer> h1 =
                histograms.get("CURRENT");
            System.out.printf(
                Locale.ROOT, "tvd=%.4f psi=%.4f%n",
                tvd(h0,h1),
                psiIfAllSharesPositive(h0,h1)
            );
        }
    }
}
~~~

### 14.2. Kết quả chính

~~~text
B11 => MISSING_LATENCY
C11 => INVALID_LATENCY_FORMAT
C12 => INVALID_NEGATIVE_LATENCY
C13 => MISSING_CHANNEL

raw=24 statuses={ELIGIBLE=20, INVALID_LATENCY_FORMAT=1,
                INVALID_NEGATIVE_LATENCY=1,
                MISSING_CHANNEL=1, MISSING_LATENCY=1}

BASELINE raw=11 eligible=10 mean=99.000 sd=6.055
         p50=99.00 p90=106.20 p95=107.10 p99=107.82
         iqr=9.00 mad_raw=5.00
BASELINE channel_counts={APP=3, POS=1, WEB=6}

CURRENT raw=13 eligible=10 mean=108.200 sd=32.666
        p50=99.00 p90=115.40 p95=157.70 p99=191.54
        iqr=9.00 mad_raw=5.00
CURRENT channel_counts={APP=4, POS=3, WEB=3}

p95_delta_ms=50.60 p50_delta_ms=0.00
tvd=0.3000 psi=0.4564
~~~

Các dòng long output trong console có thể xuất hiện liền nhau thay vì xuống dòng giống khối minh họa; **giá trị, count và trạng thái** là điều cần kiểm chứng.

### 14.3. Tính quyết định giữa SQL và Java

Cả hai ví dụ dùng:

- Cùng 24 raw records, cùng thứ tự ưu tiên reason code.
- Khoảng trắng ASCII đầu/cuối; uppercase channel ASCII.
- Phân vị kiểu **continuous linear interpolation**, vị trí \((n-1)p\).
- `STDDEV_SAMP` với mẫu số \(n-1\).
- IQR = P75 − P25.
- MAD thô quanh P50.
- Category denominator là số hàng `ELIGIBLE` của từng kỳ.
- TVD bằng nửa tổng độ lệch tuyệt đối giữa tỷ trọng hai kỳ.
- PSI chỉ tính khi **các category trong union có tỷ trọng dương ở cả hai kỳ**.
- Cả hai mô tả cùng cohort có n=10 nhưng **không coi n=10 là đủ tin cho production**.

Khi bổ sung decimal latency, Unicode channel, nhiều nguồn, timezone khác hoặc quantile approximate, phải cập nhật đặc tả và golden tests, không cho rằng SQL và Java tự động tương đương.

### 14.4. Giới hạn demo

- Dữ liệu một ngày mỗi kỳ, không có seasonal matching.
- Kỳ BASELINE và CURRENT được chọn thủ công, chưa có production watermark.
- Không có raw manifest độc lập để kiểm tra cửa sổ **hoàn toàn vắng**.
- Không kiểm thử tính chính xác của metric latency so với log giao dịch nguồn.
- Tập complete-case có thể thiên lệch nếu missing channel liên hệ với latency.
- Java giữ dữ liệu trong RAM; dữ liệu lớn cần thiết kế streaming/approximate thống kê với sai số và version.
- Score/chênh lệch chưa phải **kiểm định ý nghĩa thống kê** và chưa là bằng chứng để tự sửa dữ liệu.

## 15. Những tình huống khiến kết quả drift bị hiểu sai

### 15.1. Mẫu quá nhỏ và phân vị cao không ổn định

P99 trên n=10 chủ yếu là phép nội suy giữa hai điểm lớn nhất. Khi thay một điểm từ 108 thành 200, P99 tăng vọt. Điều đó **đúng với số liệu minh họa**, nhưng không nói được phân vị 99 của toàn hệ thống một cách ổn định.

Production cần quy định:

- Số mẫu tối thiểu cho P90/P95/P99 theo đặc trưng nguồn.
- Có khoảng bất định hoặc thử nghiệm bootstrap khi phù hợp.
- Backtest false positives trên nhiều kỳ tương đồng.
- Cảnh báo khi n không đủ: `INSUFFICIENT_SAMPLE`, không mặc định `NO_DRIFT`.

### 15.2. Bỏ missing/invalid làm phân phối bị chọn lệch

Nếu hàng có latency rất cao cũng thường thiếu channel, tập complete-case sẽ **loại đúng nhóm chậm**, khiến P95 “đẹp” giả. Vì thế phải báo:

- Latency valid-rate và channel valid-rate theo **từng field**.
- Joint eligibility theo complete-case.
- Missingness by source/segment/time.
- Phân bố riêng trên tập latency-valid khi mục tiêu là drift của latency.
- Chênh lệch kết quả giữa hai tập nếu đủ số lượng.

Trong ví dụ, C13 có latency 110 nhưng channel NULL. Không được nói C13 là “latency sai”; nó chỉ **không đủ điều kiện của cohort hai biến**.

### 15.3. Seasonality và Simpson's paradox

Giả sử mỗi chi nhánh đều có latency ổn định nhưng kỳ hiện tại thu thập nhiều chi nhánh chậm hơn. P95 tổng tăng do **thành phần nhóm** đổi, không phải mỗi chi nhánh vận hành chậm đi.

Cần theo dõi song song:

- **Unconditional distribution:** phân bố toàn tập đã nhận.
- **Stratified distribution:** theo channel, chi nhánh, tenant, ngày/giờ và metric version.
- **Standardized/reweighted comparison:** nếu mục tiêu là giữ thành phần nhóm cố định; trọng số phải định nghĩa rõ.

Không tự kết luận “hệ thống chậm hơn” chỉ từ phân bố gộp nếu composition đã thay đổi mạnh.

### 15.4. Cách chuẩn hóa category thay đổi

Nếu nguồn đổi từ `WEB` sang `ONLINE` mà danh mục chuẩn chưa cập nhật, tỷ trọng WEB giảm hoặc xuất hiện category mới. Có thể đây là **schema/reference drift**, không phải thay đổi người dùng.

Lưu `mapping_version` và kiểm chứng alias. Không ép mọi mã chưa biết về WEB để dashboard trở nên ổn định; làm vậy che lỗi nhất quán và hợp lệ.

### 15.5. Trộn đơn vị

Một phiên bản producer gửi latency bằng **giây** còn bản cũ dùng **mili giây**. Nhiều giá trị vẫn là số dương hợp lệ; phân vị thay đổi gấp khoảng 1.000 lần. Đó là **semantic/unit drift**, không nhất thiết là performance regression.

Định nghĩa metric, đơn vị và parser phải nằm trong contract/version. Với giá trị sai đơn vị, nên gắn `INVALID_UNIT_VERSION` / quarantine cho đến khi chuyển đổi có phê duyệt.

### 15.6. Dữ liệu đến muộn

Một cửa sổ current chưa final có thể thiếu các giao dịch có latency cao; P95 tạm thời thấp, sau đó tăng khi dữ liệu đầy đủ. Cần định nghĩa:

- Cutoff, watermark, allowed lateness.
- Trạng thái `PROVISIONAL` vs `FINAL`.
- As-was-known result và restated/corrected result.
- Alert và correction propagation đến downstream.

Không so baseline final với current provisional như thể hai kỳ có mức quan sát tương đương.

### 15.7. Zero inflation, MAD=0 và SD=0

Nếu 80–95% giá trị là 0, median và MAD có thể bằng 0; không thể chia cho MAD để tính modified Z. Histogram/value frequency và tỷ lệ zero trở nên quan trọng hơn một scalar score.

Nếu SD=0, Z-score cũng không xác định. Không cộng epsilon tùy tiện hoặc gắn mọi hàng bình thường; dùng quy tắc miền/tolerance hoặc mô hình thay thế đã được phê duyệt.

## 16. Khi nào cần thêm các phép đo phân bố khác?

Quantile, dispersion và frequency là lớp nền; một số bài toán cần công cụ khác:

| Phương pháp | Có thể hữu ích khi | Không tự giải quyết |
|---|---|---|
| **KS statistic** | So hai phân phối số một chiều qua CDF | Kiểm soát seasonality, bias, dependency |
| **Wasserstein distance** | Cần độ lệch có đơn vị trên trục giá trị | Không tự quyết định mức lỗi cho nghiệp vụ |
| **Jensen–Shannon divergence** | So phân bố category/histogram một cách đối xứng | Không thay coverage và định nghĩa bins |
| **Chi-square test** | So tỷ lệ category khi giả định/phạm vi phù hợp | Ô có expected count nhỏ, independence |
| **PSI/TVD** | Theo dõi tần suất bins/category | Không tự chứng minh significance hoặc causality |
| **Change-point detection** | Chuỗi liên tiếp chuyển chế độ | Độ tin cậy phụ thuộc model và seasonality |
| **ADWIN/online drift detectors** | Dữ liệu streaming cần phát hiện thay đổi | Không tự biết thay đổi đúng hay sai |
| **Multivariate monitoring** | Nhiều thuộc tính phối hợp lệch | Khó giải thích, yêu cầu dữ liệu và governance |

**Đừng đổi mô hình đo chỉ để làm dashboard “xanh”.** Nếu dùng phép kiểm định, p-value cần được diễn giải theo giả thuyết, phụ thuộc mẫu và nhiều phép kiểm tra; p-value nhỏ không chứng minh dữ liệu sai.

Đối với kiểm soát chất lượng, hãy ưu tiên **tập metric đủ để giải thích nguyên nhân và hành động**, không chỉ một drift score tổng hợp.

## 17. Dashboard, SLI/SLO và publication gate

### 17.1. Metric nên theo dõi

| Metric | Grain/mẫu số | Ý nghĩa |
|---|---|---|
| `expected_windows` | Manifest/window calendar | Dự kiến bao nhiêu cửa sổ |
| `received_windows` | Unique received business windows | Bao nhiêu cửa sổ đã đến |
| `raw_missing_latency_rate` | Raw rows | Missing trước biến đổi |
| `raw_missing_channel_rate` | Raw rows | Thiếu category từ nguồn |
| `invalid_latency_count` | Raw rows | Định dạng/miền sai |
| `joint_eligible_rate` | Raw rows | Phần có đủ hai field để so chung |
| `latency_valid_rate` | Raw rows | Phần dùng được cho latency đơn biến |
| `channel_valid_rate` | Raw rows | Phần dùng được cho phân bố channel |
| `p50_latency_ms` | Cohort/version/window | Trung vị độ trễ |
| `p95_latency_ms` / `p99_latency_ms` | Cohort/version/window | Đuôi cao |
| `p95_delta_ms` | BASELINE vs CURRENT | Chênh lệch theo đơn vị |
| `sample_sd_ms`, `iqr_ms`, `mad_raw_ms` | Cohort/window | Các thước đo phân tán |
| `channel_share_by_value` | Channel × cohort | Tần suất/tỷ trọng |
| `new_category_count` | Current categories vs reference | Category chưa thấy ở baseline |
| `tvd_channel`, `psi_channel` | Hai phân phối có đủ mẫu | Mức dịch chuyển trên taxonomy |
| `baseline_sample_count` | Baseline ID | Độ đủ mẫu |
| `drift_review_count` | Quy tắc đủ điều kiện | Bao nhiêu nhóm cần điều tra |
| `unscorable_cohort_count` | Nhóm kỳ vọng | Không thể tính do thiếu dữ liệu |
| `confirmed_issue_count` | Alert đã xác minh | Đo chất lượng thật |
| `drift_time_to_triage_p95` | Alerts được xử lý | Kịp thời phát hiện/điều tra |

Không dùng mỗi `raw_id`/khách hàng làm label metric có cardinality rất cao. Trace cụ thể nên nằm trong exception store có phân quyền và retention phù hợp.

### 17.2. SLO minh họa

Ví dụ về chính sách chưa được data owner phê duyệt:

- **100% cửa sổ đã công bố** có metric đúng đơn vị, không âm, đúng business key và version.
- **≥99,5% cửa sổ kỳ vọng đã đủ tuổi** có dữ liệu final đúng hạn; nếu chưa đến phải có trạng thái và cảnh báo.
- **100% quan sát được chấm drift** có baseline ID, n, cutoff, quantile method, metric version và group key.
- **Không tính drift như “0”** khi một kỳ không có dữ liệu đủ điều kiện.
- **100% alert HIGH** có owner và thời gian triage theo SLA.
- **0 tự động xóa/thay thế outlier** chỉ dựa trên quantile hoặc PSI khi chưa có chứng cứ nguồn.

Các ngưỡng chỉ là **minh họa**. Ngưỡng P95 delta, TVD hay PSI cần backtest theo volume, biến động tự nhiên, mùa vụ, chi phí false alarm và mức ảnh hưởng nghiệp vụ.

### 17.3. Tách ba lớp trạng thái

~~~text
DATA QUALITY:
  VALID / MISSING / INVALID / DUPLICATE / PENDING

DRIFT EVALUATION:
  SCORED / INSUFFICIENT_SAMPLE / NO_BASELINE /
  INCOMPATIBLE_SCHEMA / UNFINALIZED_WINDOW

DRIFT DECISION:
  REVIEW / IN_RANGE / UNKNOWN

INVESTIGATION:
  EXPECTED_BEHAVIOR_CHANGE / CONFIRMED_DATA_ERROR /
  SOURCE_OUTAGE / METRIC_DEFINITION_CHANGE / PENDING
~~~

Một quan sát có `VALID` nhưng cohort `REVIEW` không tự là lỗi. Một cohort `UNKNOWN` vì thiếu baseline không được tô thành `IN_RANGE`.

### 17.4. Tránh alert storm

Khi theo dõi P95, P99, SD, TVD, PSI cho hàng nghìn cohort, cùng một sự cố có thể tạo rất nhiều alerts. Cần:

- Gom alert theo incident/nguồn/metric/root-cause.
- Cảnh báo riêng cho **data completeness** và **baseline health**.
- Ưu tiên theo CDE, độ lớn ảnh hưởng và số đối tượng bị tác động.
- Có cooldown và chính sách không che biến động mới.
- Theo dõi false-positive rate và missed incidents từ điều tra.

## 18. Quy trình điều tra khi phân bố thay đổi

Giả sử current có P95 tăng 50,6 ms và TVD channel = 0,30.

1. **Xác nhận phạm vi:** cùng source, metric version, grain, đơn vị, giờ và trạng thái final chưa?
2. **Xem raw counts:** BASELINE 11/10 eligible, CURRENT 13/10 eligible. Tại sao current có nhiều raw invalid hơn?
3. **Xem manifests:** có cửa sổ thiếu hoàn toàn, kênh bị mất hoặc partition chưa tải không?
4. **Xem mapping schema/category:** WEB có đổi alias sang ONLINE? Có release hoặc default mới không?
5. **Xem pipeline:** sự kiện retry, join fan-out, duplicate window, time parsing, timezone, filter, data contract.
6. **Đo theo cohort:** P95 có tăng riêng ở POS/APP hay chỉ do tỷ trọng channel thay đổi?
7. **Đối chiếu hoạt động thật:** campaign, nguồn giao dịch, tài nguyên hệ thống, batch processing, peak load.
8. **Phân loại nguyên nhân:** business shift có thật, upstream data error, incomplete ingestion, version mismatch, sample noise hoặc UNKNOWN.
9. **Nếu lỗi được chứng minh:** sửa upstream/mapper, nạp bù idempotent, giữ raw và correction snapshot.
10. **Chạy lại phân bố:** kiểm tra quantiles, dispersion, category histogram, coverage và KPI downstream.
11. **Lưu audit:** baseline ID, cutoff, số mẫu, rule/metric versions, affected business windows, evidence và quyết định.
12. **Theo dõi tái diễn:** thay đổi metric, runbook, alert threshold/segmentation có phê duyệt và regression tests.

### 18.1. Không tự sửa phân phối để trông giống baseline

Sai:

~~~sql
-- Chỉ minh họa điều KHÔNG làm khi chưa điều tra.
-- Không dùng để sửa dữ liệu thật:
-- UPDATE dq_drift_raw
-- SET latency_raw = '108'
-- WHERE raw_id = 'C10';
~~~

Giá trị 200 có thể là độ trễ có thật. Thay bằng 108 chỉ để giảm P95 sẽ làm sai **accuracy** và xóa bằng chứng. Nếu log nguồn chứng minh một phép nhân đơn vị hoặc duplicate đã xảy ra, cần correction event có lý do và đối soát downstream.

### 18.2. Mẫu exception record

~~~text
rule_id: DQ-DISTRIBUTION-DRIFT-003
rule_version: v1
metric: processing_latency_ms
unit: ms
grain: source_system x five_minute_window
source_system: SHOP_A
reference_snapshot: BASELINE_2026-11-25
current_snapshot: CURRENT_2026-12-09
eligibility_definition: VALID_LATENCY_AND_CHANNEL
baseline_eligible_n: 10
current_eligible_n: 10
baseline_p50_ms: 99
current_p50_ms: 99
baseline_p95_ms: 107.1
current_p95_ms: 157.7
p95_delta_ms: 50.6
baseline_sample_sd_ms: 6.055
current_sample_sd_ms: 32.666
baseline_mad_raw_ms: 5
current_mad_raw_ms: 5
category_tvd: 0.30
category_psi: 0.4564
current_raw_invalid_or_missing: 3
drift_decision: REVIEW_IF_APPROVED_RULE_MATCHES
investigation_status: PENDING
owner: Data Quality / Source Operations
~~~

Thông tin là **số liệu minh họa**, không phải một kết luận rằng chất lượng nguồn đã giảm vì lỗi. Trạng thái REVIEW cần điều kiện alert được duyệt và đủ số mẫu.

## 19. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách đúng |
|---|---|---|
| Chỉ kiểm tra mean | Bỏ sót tail regression | P50/P90/P95/P99 và dispersion |
| Chỉ nhìn P50 | Không thấy giá trị 200 ở đuôi | Theo dõi quantile cao và frequency tail |
| Chỉ nhìn SD | Một điểm cực đoan làm phản ứng quá mức | Kết hợp SD với IQR/MAD và phân bố |
| Chỉ nhìn IQR/MAD | Đuôi rất cao có thể thay đổi mà IQR/MAD giữ nguyên | Thêm P95/P99 và high-rate |
| Dùng count thay share | Volume khác nhau gây hiểu nhầm | Count + denominator + share |
| Bỏ category không thấy ở baseline | Drift biến mất khỏi bảng | Category union và new-category alert |
| PSI khi tỷ trọng bằng 0 mà không có chính sách | Log vô nghĩa/score giả | UNKNOWN hoặc smoothing versioned |
| Đổi bins giữa hai kỳ | Histogram không còn so sánh được | Bins cố định theo contract |
| Trộn source/unit/version | Drift giả | Cohort cùng ngữ nghĩa |
| Dùng dữ liệu kỳ current huấn luyện baseline realtime | Leakage và masking | Cutoff lịch sử độc lập |
| So baseline final với current provisional | Current thiếu dữ liệu làm drift giả | Watermark và finality |
| Chỉ dùng complete-case mà không báo missingness | Selection bias | Report per-field và joint coverage |
| Mẫu 10 vẫn kết luận “statistically significant” | Không đủ chứng cứ | Min n, CI/backtest |
| \`percentile_cont\` với \`percentile_disc\` dùng lẫn | Quantile không tương đương | Cố định phương pháp |
| Tính tỷ lệ khi baseline=0 | Chia cho 0 hoặc phần trăm cực lớn giả | Absolute delta + UNKNOWN |
| Join category taxonomy 1:N | Tần suất nhân và sum sai | Kiểm tra uniqueness reference |
| Coi TVD 0,3 là 30% dữ liệu sai | Sai ý nghĩa thước đo | TVD đo khác tỷ trọng |
| Coi PSI 0,45 là độ tin cậy 45% | Sai ý nghĩa và ngưỡng | Mô tả công thức, kiểm chứng |
| Tự xóa outlier làm P95 nhỏ | Mất dữ liệu thật | Investigation và correction có audit |
| Gộp `UNKNOWN` thành không có drift | Mất thông tin về giám sát | Trạng thái theo stage |
| Không lưu phiên bản baseline/rule | Không thể tái lập số liệu | Snapshot, lineage, cutoffs |
| Không đo correction propagation | Consumer vẫn dùng KPI sai | SLO timeliness và impact analysis |

## 20. Bài tập thực hành có lời giải

### Bài tập A — Phân vị nội suy

Cho kỳ chuẩn:

~~~text
90,92,94,96,98,100,102,104,106,108
~~~

**Yêu cầu:** tính P25, P50, P90 và P95 bằng quy tắc \((n-1)p\).

**Lời giải:** P25 tại vị trí 2,25 → **94,5**; P50 vị trí 4,5 → **99**; P90 vị trí 8,1 → **106,2**; P95 vị trí 8,55 → **107,1 ms**.

### Bài tập B — Trung vị giữ nguyên nhưng P95 thay đổi

Thay giá trị cuối 108 bằng 200.

**Yêu cầu:** P50 và P95 mới bằng bao nhiêu? Chênh P95 theo ms và %?

**Lời giải:** P50 vẫn **99**; P95 mới **157,7**. Chênh = **50,6 ms**, tương đối = \(50,6/107,1\times100\%\approx\mathbf{47,25\%}\). Đây là thay đổi đuôi mẫu nhỏ, chưa phải kết luận lỗi nguồn.

### Bài tập C — IQR và MAD thô

Với hai dãy của bài, tính P25, P75, IQR và MAD.

**Lời giải:** Cả hai kỳ P25=**94,5**, P75=**103,5**, IQR=**9**. Median=**99**, MAD raw=**5** ở cả hai. Điểm 200 nằm ở đuôi nên không làm những thống kê robust này thay đổi trong ví dụ.

### Bài tập D — Tần suất và TVD

BASELINE: WEB=6, APP=3, POS=1; CURRENT: WEB=3, APP=4, POS=3; mỗi kỳ có 10 eligible.

**Yêu cầu:** tính tỷ trọng từng category và TVD.

**Lời giải:** BASELINE (0,6;0,3;0,1), CURRENT (0,3;0,4;0,3). TVD = \((0,3+0,1+0,2)/2=\mathbf{0,30}\). Đây không là xác suất lỗi.

### Bài tập E — PSI và category chưa từng xuất hiện

Với tỷ trọng của bài, tính PSI. Nếu CURRENT có category mới `KIOSK` nhưng BASELINE không có thì sao?

**Lời giải:** PSI trên WEB/APP/POS = **≈0,4564** theo \(\sum(q-p)\ln(q/p)\). Nếu một category có tỷ trọng bằng 0 ở baseline hoặc current, phép log có thể không xác định; dùng **new-category alert** và smoothing đã được quy định hoặc trả `UNKNOWN`. Không tùy tiện bỏ category mới khỏi mẫu số.

### Bài tập F — Mẫu số và incomplete data

Raw BASELINE có 11 hàng, 10 eligible; raw CURRENT có 13 hàng, 10 eligible. C13 có latency 110 ms nhưng channel NULL.

**Yêu cầu:** tính joint eligible rate hai kỳ; giải thích vì sao không nên tự cho C13 vào tập đo category.

**Lời giải:** BASELINE \(10/11\approx\mathbf{90,91\%}\); CURRENT \(10/13\approx\mathbf{76,92\%}\). C13 thiếu channel nên **không có mã để gán category đáng tin**; không tự điền WEB/APP/POS. Nhưng C13 có thể tham gia **latency univariate** theo chính sách khác; cần công bố rõ mẫu số.

### Bài tập G — Cửa sổ vắng cả hàng

Một source có manifest final 100 cửa sổ nhưng bảng raw chỉ có 96 cửa sổ, tất cả có latency không NULL.

**Yêu cầu:** có được báo completeness 100% không? Dùng cách nào phát hiện thiếu?

**Lời giải:** Không. `COUNT(latency IS NULL)` trên raw không thấy **4 cửa sổ hoàn toàn vắng**. Cần expected window calendar/manifest và `LEFT JOIN`; received coverage = **96/100 = 96%**, không phải 100%.

### Bài tập H — Khác biệt grain

Một dashboard đo tỷ trọng WEB trên **cửa sổ**, mỗi cửa sổ đóng góp 1. Người dùng hỏi tỷ trọng WEB theo **từng giao dịch**, nhưng số giao dịch ở các cửa sổ khác nhau rất lớn.

**Lời giải:** Không dùng kết quả window-weighted trả lời câu hỏi transaction-weighted. Cần đếm giao dịch đúng grain hoặc tính tỷ trọng với trọng số số giao dịch, đồng thời kiểm tra uniqueness và nguồn đếm.

### Bài tập I — Drift có thể hợp lệ

CURRENT có P95 latency tăng và POS tăng tỷ trọng vì một chiến dịch offline. Các giao dịch được xác minh không trùng, thời gian xử lý khớp log nguồn.

**Yêu cầu:** có nên xóa các quan sát cao hay ép phân phối giống kỳ chuẩn?

**Lời giải:** **Không.** Ghi `EXPECTED_BEHAVIOR_CHANGE` sau điều tra, giữ raw và metric thực. Nếu cần, thêm `campaign_context`/cohort cho lần so sánh sau; không sửa dữ liệu thật chỉ để dashboard “xanh”.

### Bài tập J — Sai đơn vị

Kỳ chuẩn latency ghi ms, CURRENT một phiên bản SDK gửi giây nhưng vẫn trong trường số nguyên.

**Yêu cầu:** phân biệt vấn đề gì và cần làm gì?

**Lời giải:** Đây là thay đổi **ngữ nghĩa/đơn vị**, không chỉ statistical drift. Phải phát hiện metric version, cách ly các hàng khác contract, chuyển đổi đơn vị chỉ khi có quy tắc được phê duyệt, phát hành correction và tính lại phân bố.

### Bài tập K — Baseline tương lai

Hệ thống báo drift tại 09:45 nhưng dùng dữ liệu cửa sổ 10:00–11:00 để xây baseline.

**Lời giải:** Đây là **data leakage** nếu quyết định được mô tả là realtime. Baseline phải được chốt trước scoring cutoff và đủ điều kiện FINAL. Phép phân tích hồi tố có thể dùng dữ liệu tương lai nhưng phải gọi là `RESTATED/OFFLINE`.

### Bài tập L — 0 drift hay không thể tính?

Một cohort không có dữ liệu BASELINE đủ điều kiện; CURRENT có 1.000 hàng. Dashboard hiển thị `TVD=0`.

**Lời giải:** Sai. Với denominator baseline bằng 0, phân bố tham chiếu **không xác định**, nên không thể tính TVD/PSI hoặc quantile delta như thường. Cần `NO_BASELINE/UNKNOWN`, điều tra nguồn/baseline version và cơ chế fallback được phê duyệt.

## 21. Golden tests và checklist vận hành

### 21.1. Bộ hồi quy tối thiểu

| Kiểm thử | Tình huống | Kết quả kỳ vọng |
|---|---|---|
| Median n chẵn | 10 giá trị kỳ chuẩn | P50=99 |
| P95 nội suy | Giá trị cuối 108 | P95=107,1 |
| P95 sau thay tail | Giá trị cuối 200 | P95=157,7 |
| IQR robust | Hai kỳ khác cực trị | IQR=9 ở cả hai |
| MAD raw | Hai kỳ | MAD raw=5 |
| Sample SD | BASELINE và CURRENT | ≈6,055 và ≈32,666 |
| Category frequency | WEB baseline 6, current 3 | 60% → 30% |
| TVD | Ba channel | 0,3000 |
| PSI | Cả ba share dương | ≈0,4564 |
| Missing latency | B11 NULL | MISSING_LATENCY, không cast |
| Invalid latency | C11 N/A, C12 -5 | INVALID_FORMAT và NEGATIVE |
| Missing channel | C13 latency 110, channel NULL | MISSING_CHANNEL, giữ latency đo được |
| Row conservation | 24 raw | 20 eligible + 4 chưa đủ điều kiện |
| Duplicate key | Cùng source/window hai rows | Chặn hoặc HOLD, không nhân trọng số |
| New category | BASELINE không có KIOSK | TVD vẫn xác định, PSI cần rule zero |
| Empty baseline | 0 hàng reference | UNKNOWN, không tự TVD=0 |
| Zero-spread | Nhiều giá trị lặp | Không chia cho MAD/SD=0 |
| Different unit | ms vs s | INCOMPATIBLE_METRIC_VERSION |
| Same data and versions | Chạy lại | Cùng quantiles/frequency/decision |
| Late update | C10 được hiệu chỉnh có chứng cứ | Giữ snapshot trước/sau và re-score |
| Invalid window | Cửa sổ chưa final | PENDING, không so với FINAL |

### 21.2. Checklist triển khai

- [ ] Có **metric contract**: tên, đơn vị, grain, source/tenant, event-time window, schema/metric version.
- [ ] Có nguồn **expected records/windows** độc lập để phát hiện bản ghi vắng hoàn toàn.
- [ ] Preflight kiểm tra missing, invalid, duplicate, finality và reference mapping.
- [ ] Không điền NULL bằng 0 hoặc tự gộp category không rõ vào một category có thật.
- [ ] Định nghĩa **eligible subset và mẫu số theo từng field**, báo rõ complete-case bias.
- [ ] Baseline và current có cùng **định nghĩa, cohort, thời gian tương đồng**.
- [ ] Chốt **baseline cutoff và version**; không dùng thông tin tương lai cho realtime.
- [ ] Quantile dùng một phương pháp nhất quán: `percentile_cont` hay nearest-rank phải rõ.
- [ ] Đo cả **P10/P25/P50/P75/P90/P95/P99** khi phù hợp; không chỉ mean/median.
- [ ] Đo **SD, IQR, MAD** theo đúng định nghĩa; không nhầm MAD thô với scaled.
- [ ] Với tần suất, lưu **count, share, category universe, new/rare/unknown** và sample_count.
- [ ] Histogram numeric dùng **fixed bin edges** và cùng đơn vị giữa hai kỳ.
- [ ] Nếu dùng PSI, định nghĩa rõ zero-share handling, smoothing và rule version.
- [ ] Không dùng TVD/PSI một mình để khẳng định lỗi hoặc ý nghĩa thống kê.
- [ ] Sample size, quantile stability và uncertainty có guardrails, backtest theo dữ liệu thực.
- [ ] Trạng thái `UNKNOWN/NO_BASELINE/INSUFFICIENT_SAMPLE` không bị biến thành “0 drift”.
- [ ] Có phân tích **segment và composition drift**, tránh Simpson's paradox.
- [ ] Theo dõi seasonality, campaign context, schema/version rollout và late arrivals.
- [ ] Giữ raw/lineage, snapshot as-was-known, correction/restatement và audit.
- [ ] Alert có owner, severity, time-to-triage, remediation và chỉ số false alert.
- [ ] Kiểm thử SQL–Java cùng bộ golden vectors và phương pháp nội suy.
- [ ] Đối soát với source of truth và giám sát đồng thời **đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất, kịp thời**.

## Ghi nhớ

- **Một chỉ số trung tâm không mô tả cả phân bố.** Trong ví dụ, P50 giữ nguyên 99 ms, nhưng P95 tăng từ 107,1 lên 157,7 ms.
- **SD, IQR và MAD bổ sung cho nhau.** SD tăng từ khoảng 6,055 lên 32,666 ms, trong khi IQR vẫn 9 ms và MAD thô vẫn 5 ms; phần đuôi là nguyên nhân chính.
- **Tần suất phải có mẫu số.** WEB giảm từ 60% xuống 30%; TVD trên ba channel = 0,30 và PSI khoảng 0,4564 chỉ là mức chênh phân bố, không phải tỷ lệ dữ liệu sai.
- **Drift và data quality fail khác nhau.** Missing/invalid/duplicate là vấn đề cần kiểm tra riêng; một spike hoặc thay đổi thành phần danh mục có thể hoàn toàn hợp lệ.
- Phân tích drift đáng tin cần **baseline cùng ngữ nghĩa, quantile method rõ ràng, coverage, cutoff/finality, version, đối soát, điều tra và giám sát đủ sáu chiều DATA_QUALITY**.
