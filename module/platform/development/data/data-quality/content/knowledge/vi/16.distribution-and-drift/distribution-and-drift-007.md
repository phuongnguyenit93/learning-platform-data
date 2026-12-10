# Phân biệt biến động nghiệp vụ hợp lệ và sự cố chất lượng

> **Chương:** Phân bố và biến động  
> **Module:** DATA_QUALITY  
> **Mục tiêu:** Phân biệt **dịch chuyển phân bố (distribution drift)** với **sự cố chất lượng dữ liệu**, nhận diện thay đổi nghiệp vụ hợp lệ theo mùa vụ, chiến dịch và cơ cấu khách hàng, lựa chọn baseline đúng ngữ nghĩa, thực hành data profiling, PSI, phân tích theo cohort, SQL PostgreSQL và Java 17, đồng thời đưa ra quyết định giám sát có bằng chứng.

## 1. Cùng một biểu đồ thay đổi, nhưng có thể là ba câu chuyện khác nhau

Một hệ thống bán hàng theo dõi tỷ trọng đơn hàng giá trị trên **10 triệu VND**. Tuần trước chỉ 5%, tuần này lên 18%. Có ít nhất ba lời giải thích hoàn toàn khác nhau:

1. **Biến động nghiệp vụ hợp lệ:** chiến dịch tiếp cận khách B2B thành công; nhiều đơn lớn hơn, sự kiện và hợp đồng đã được đối soát.
2. **Sự cố chất lượng:** job chuẩn hóa nhân tiền lên 100 hoặc 1.000 lần vì nhầm minor unit, hoặc đổi USD sang VND hai lần; phân bố thay đổi do phép biến đổi sai.
3. **Chưa đủ dữ liệu để kết luận:** nguồn B2C tới muộn, B2B tới trước. Khi các đơn nhỏ chưa về đủ, tỷ trọng đơn lớn **trên tập đã nhận** tăng giả.

Một bộ phát hiện bất thường có thể phát đúng tín hiệu `distribution shifted` trong cả ba trường hợp. **Nhưng “khác” không đồng nghĩa “sai”, và không đủ để khẳng định nguyên nhân.**

| Quan sát | Giả thuyết hợp lý | Bằng chứng cần có | Kết luận tạm |
| --- | --- | --- | --- |
| Đơn B2B tăng đúng đợt mở bán | Tăng trưởng nghiệp vụ thật | Lịch chiến dịch, hợp đồng, event ID, nguồn đầy đủ | Có thể là legitimate drift. |
| Giá trị đơn cùng nhân 100 lần sau deploy | Sai scale/đơn vị tiền | Raw amount, conversion version, chứng từ | Nghi lỗi semantic/accuracy, cần đối soát. |
| Đơn B2C đột ngột thiếu hẳn | Thiếu partition/source | Manifest, watermark, expected keys, SLA | Chưa thể xác nhận business shift. |
| Giờ giao hàng giảm mạnh | Cải tiến vận hành | Hành trình thực, timestamp, timezone | Có thể hợp lệ hoặc sai timestamp. |
| Một source có nhiều dòng hơn nhưng số đơn không đổi | Nhiều trạng thái đơn hoặc JOIN fanout | Grain, event ID, key, SQL join | Có thể hợp lệ hoặc lỗi duplication. |

**Ví dụ xuyên suốt:** trong bài này, các phép kiểm phân bố được thiết kế để tìm **tín hiệu cần điều tra**. Kết luận sự cố phải dựa vào các rule chất lượng có định nghĩa, phạm vi và nguồn chứng cứ độc lập.

## 2. Phân biệt bốn loại thay đổi

### 2.1. Distribution drift

**Distribution drift** nghĩa là phân bố của một hoặc nhiều thuộc tính trong kỳ `current` khác phân bố ở kỳ `reference`, sau khi đã định nghĩa đúng quần thể và metric. Ví dụ:

- Tỷ trọng `channel=APP` tăng từ 25% lên 65%.
- Median số tiền đơn tăng, hoặc đuôi `p99` xuất hiện nhiều giá trị lớn.
- Mã sản phẩm mới xuất hiện; một mã cũ gần như biến mất.
- Tỷ lệ `NULL`, dữ liệu parse lỗi hoặc chuỗi rỗng tăng.
- Tần suất order theo giờ hoặc phân bố lượng đo theo thiết bị dịch chuyển.

Các biến động có thể là thật, là lỗi, hoặc do tính toán trên **mẫu chưa đủ**.

### 2.2. Data-quality incident

**Sự cố chất lượng dữ liệu** là tình huống vi phạm một hợp đồng hay quy tắc chất lượng có thể kiểm chứng. Ví dụ:

- Thiếu một batch quá thời hạn công bố trong khi manifest xác nhận phải có.
- Bản ghi thiếu khóa bắt buộc, mã ngoài miền đã duyệt, số lượng âm không hợp lệ theo loại giao dịch.
- Duplicate theo `event_id` khi hợp đồng chỉ cho phép một event logic.
- Dòng con không có cha sau khi reference snapshot đã chốt.
- Tiền VND sau chuyển đổi khác phép tính lại bằng tỷ giá/phiên bản đã duyệt.

Một incident có thể **không làm biểu đồ phân bố khác rõ**: 100 đơn bị gán nhầm khách, nhưng tổng tiền và histogram gần như không đổi.

### 2.3. Business change hợp lệ

**Biến động nghiệp vụ hợp lệ** là thay đổi của hành vi/luồng kinh doanh được xác minh bằng bằng chứng phù hợp: mở thị trường, chiến dịch, sản phẩm mới, ngày lễ, thay bảng giá được phê duyệt, thay cơ cấu kênh hoặc số lượng doanh nghiệp.

Một thông báo release **chưa đủ chứng minh kết quả đúng**. Cần kiểm thay đổi xuất hiện đúng ngày hiệu lực, đúng tập khách/sản phẩm, với dữ liệu nguồn và các quy tắc DQ vẫn được đánh giá độc lập. Chiến dịch thật và lỗi ETL **có thể diễn ra đồng thời**.

### 2.4. Drift trong mô hình dự báo

Trong ML, `covariate drift` thường đề cập thay đổi `P(X)`; `concept drift` là thay đổi quan hệ `P(Y|X)`; `target/label drift` là thay đổi `P(Y)`. Chúng liên quan đến hiệu năng mô hình nhưng **không tự là lỗi chất lượng dữ liệu**.

Ví dụ phân bố giá trị giao dịch gần như không đổi nhưng kiểu gian lận đổi, dẫn đến concept drift. Ngược lại, việc ETL đọc sai đơn vị khiến `amount` tăng gấp 1.000 là lỗi hợp đồng ngữ nghĩa; không nên chỉ gọi chung là `model drift` rồi cập nhật baseline.

## 3. Cần so đúng thứ trước khi so phân bố

### 3.1. Đúng grain, keys và mẫu số

| Tập dữ liệu | Grain đúng | Bẫy gây drift giả |
| --- | --- | --- |
| `order_events` | Một sự kiện theo `event_id`. | Nhiều event trong cùng `order_id` bị đếm như nhiều đơn. |
| `orders_current` | Một dòng cho `tenant + source + order_id`. | JOIN một-nhiều với `order_lines` làm nhân dòng. |
| `payment_attempts` | Một lần thử thanh toán với trạng thái riêng. | Retry bị cộng vào doanh thu như giao dịch thành công. |
| `measurements` | Một lần đo/thiết bị/metric/event time. | So °F với °C hoặc g với kg. |
| `supplier_master` | Một pháp nhân, chi nhánh hay tài khoản theo contract. | Xóa/gộp các tài khoản hợp lệ vì tên giống nhau. |

Một biểu đồ row count tăng có thể chỉ phản ánh **số event delivery tăng**, không phải số giao dịch logic tăng. Với dữ liệu CDC, xác định rõ có tính `INSERT/UPDATE/DELETE` như các event hay dựng snapshot mới nhất trước khi thống kê.

### 3.2. Cùng ngữ nghĩa của metric

Trước khi so kỳ tham chiếu với kỳ hiện tại, xác nhận:

- **Đơn vị đo và tiền tệ:** `G` khác `KG`, `USD` khác `VND`. Trường đã chuẩn hóa phải có `normalization_version`/`rate_set_version`.
- **Gross/net/refund:** tiền trước thuế không so cùng cột net sau thuế; hoàn tiền không được cộng như đơn bán.
- **Time:** `event_at` khác `ingested_at`; ngày theo timezone business calendar, không tự chọn `CURRENT_DATE` khi chạy backfill.
- **Enum/mã:** `APP` và `MOBILE_APP` có thể là cùng khái niệm sau mapping, hoặc hai kênh theo contract mới.
- **Phạm vi:** cùng tenant/source/region/customer segment, cùng trạng thái đơn và điều kiện lọc.
- **Phiên bản:** schema, reference, policy, cohort, calendar và phương pháp chia bin phải truy lại được.

Nếu hai kỳ khác định nghĩa metric, dừng việc **diễn giải drift như biến động kinh doanh** cho tới khi ánh xạ ngữ nghĩa được xác minh.

### 3.3. Nguồn đầy đủ và kỳ chốt

Giả sử:

```text
Kỳ tham chiếu đã chốt: 8.000 đơn B2C + 2.000 đơn B2B
Kỳ hiện tại đang nạp: 1.000 đơn B2C + 2.000 đơn B2B

Tỷ trọng B2B trong reference: 2.000/10.000 = 20%
Tỷ trọng B2B trong current observed: 2.000/3.000 ≈ 66,67%
```

Nếu B2C còn thiếu 7.000 event thì tỷ trọng quan sát **không đại diện kỳ hiện tại**. Trước khi giải thích drift, kiểm manifest/expected events theo `tenant + source + segment + window`, ingestion/readiness và watermark.

**`MAX(updated_at)` mới không chứng minh nguồn đã đủ.** Một dòng cập nhật muộn của B2B không xác nhận B2C đã gửi hết.

### 3.4. Snapshot bất biến và điều kiện so

```text
reference_version   = orders-week-48-closed
current_version     = orders-week-49-closed
business_calendar   = business-calendar-v3
normalization       = money-v5
metric_grain        = one_confirmed_order
comparison_scope    = tenant/source/segment/period
```

Nếu current còn đang nạp, kết quả có thể dùng cho **giám sát sớm** nhưng phải gắn `PRELIMINARY` và `recheck_at`, không ghi như một kết luận root cause đã xác minh.

## 4. Tín hiệu nào hỗ trợ giả thuyết nghiệp vụ hay lỗi?

| Tín hiệu | Có thể hợp lệ | Có thể là DQ incident | Chứng cứ phân biệt |
| --- | --- | --- | --- |
| Doanh thu tăng 40% | Tăng đơn do campaign. | Đếm event retry, nhân rate hai lần. | Event IDs, raw money, FX policy, hợp đồng. |
| Tỷ trọng `PREMIUM` tăng | Gói mới ra mắt. | Mapping `STANDARD` → `PREMIUM` sai. | Catalog/effective date và sample raw. |
| Median thời gian giao giảm | Quy trình giao nhanh hơn. | Đổi timezone hoặc thứ tự timestamp. | Log vận chuyển, business time semantics. |
| Null ở mã vùng tăng | Segment mới được miễn field. | Producer bỏ cột bắt buộc. | Applicability rule, schema contract. |
| Sản phẩm mới xuất hiện | Mở danh mục hợp lệ. | Parse nhầm một cột thành tên sản phẩm. | Approved catalog, raw source samples. |
| Nhiệt độ cảm biến tăng | Nhiệt độ môi trường thực tăng. | Sensor sai hoặc nhãn °F→°C lỗi. | Calibration, peer sensors, unit lineage. |
| Đơn chuyển từ WEB sang APP | Thay chiến lược kênh. | Mapping channel sai/mất WEB source. | Campaign evidence, source manifest, release log. |
| Dòng tăng 3 lần, distinct orders giữ nguyên | Một đơn có thêm nhiều dòng hàng. | JOIN one-to-many hoặc CDC replay. | Grain, keys, join cardinality. |

### 4.1. Bằng chứng đáng tin

Chứng cứ mạnh thường gồm manifest/expected IDs; chứng từ giao dịch; danh mục chuẩn đơn vị/tỷ giá và version; lịch promotion hay release được phê duyệt; log producer/CDC; đối soát raw-to-curated; dữ liệu vận hành độc lập. **Không lấy score drift làm ground truth của chính nó.**

### 4.2. Thay đổi hợp lệ không miễn kiểm tra chất lượng

Ví dụ thay giá bán hợp lệ 20% nhưng ETL lại áp đúng 20% **hai lần**. Lịch thay giá giải thích một phần shift; số tiền cuối cùng vẫn sai. Cần đánh dấu **business change và DQ incident cùng tồn tại** thay vì chọn một nhãn duy nhất.

## 5. Chọn baseline và xác định readiness

### 5.1. Các loại baseline

| Baseline | Điểm mạnh | Rủi ro |
| --- | --- | --- |
| **Fixed reference** | Có thể tái lập, hữu ích regression check. | Lỗi thời khi cơ cấu kinh doanh đổi. |
| **Rolling window** | Phản ánh xu hướng gần đây. | “Hấp thụ” lỗi kéo dài thành bình thường. |
| **Seasonal** | So cùng thứ, mùa hoặc đợt sale. | Đòi lịch nghiệp vụ và đủ lịch sử. |
| **Peer groups** | So cửa hàng/nguồn tương đồng cùng lúc. | Peer có thể khác thị trường hoặc cùng bị lỗi. |
| **Policy expectation** | So với miền/tỷ lệ nghiệp vụ đã duyệt. | Có thể quá cứng với thay đổi hợp lệ. |

Có thể duy trì hai baseline: fixed để theo dõi thay đổi dài hạn và seasonal/rolling để bắt sự cố mới. **Không tự chọn baseline sau khi nhìn dữ liệu để làm biến mất alert.**

### 5.2. Mùa vụ và calendar

Ngày sale, ngày lễ và cuối tuần có phân bố khác ngày thường. Để so đúng:

1. Dùng `calendar_version` và timezone được duyệt.
2. So cùng ngày thứ trong tuần, mùa, chu kỳ, nguồn và nhóm nghiệp vụ khi phù hợp.
3. Theo dõi số mẫu/độ phân tán; không ghép bừa các sự kiện đặc biệt khác nhau.
4. Phân biệt ngày nghiệp vụ với ngày ingest.
5. Không dùng dữ liệu **của chính kỳ đang xét** để tự xác nhận benchmark.

Một đỉnh doanh thu lễ hội không tự là lỗi; nhưng cũng không tự đúng nếu có dấu hiệu duplicate, sai currency hoặc missing source.

### 5.3. Quy trình thay baseline sau business shift

- Lưu reference version cũ, ngày hiệu lực và kết quả drift đã tính.
- Ghi `business_change_id`, owner, phạm vi nhóm và tài liệu phê duyệt.
- Xác nhận dữ liệu sau thay đổi **không chứa incident chưa sửa**; không huấn luyện baseline từ dữ liệu sai.
- Chạy shadow/canary để so tác động ngưỡng, kiểm false alerts và missed incidents.
- Chỉ kích hoạt baseline mới khi có approval; hỗ trợ rollback theo version.
- Vẫn chạy các hard DQ rules về completeness, validity, accuracy, consistency và uniqueness.

### 5.4. Readiness là điều kiện, không phải số lượng row lớn

Baseline/reference đủ tin cậy khi có đúng snapshot/period; các source kỳ vọng đủ; grain, unit, currency, null policy, code set nhất quán; số mẫu đủ; contamination bởi lỗi/quarantine được xử lý đúng policy; version và owner rõ.

Nếu baseline cũng bị lỗi, current giống reference có thể cho PSI thấp và **che một sự cố kéo dài**.

## 6. Phân rã thay đổi giữa các nhóm: tránh nghịch lý Simpson

Một dashboard báo đơn trung bình tăng mạnh:

| Kỳ | Số đơn B2C | TB/đơn B2C | Số đơn B2B | TB/đơn B2B |
| --- | ---: | ---: | ---: | ---: |
| Trước chiến dịch | 8.000 | 200.000 VND | 2.000 | 4.000.000 VND |
| Sau chiến dịch | 4.000 | 200.000 VND | 6.000 | 4.000.000 VND |

```text
Trước = (8000*200000 + 2000*4000000) / 10000
      = 960000 VND/đơn

Sau  = (4000*200000 + 6000*4000000) / 10000
      = 2480000 VND/đơn

Mean tổng tăng khoảng 158,33%.
```

**Mean bên trong từng nhóm không đổi**. Mức tăng tổng là do tỷ trọng B2B từ 20% lên 60% (*composition/mix shift*), không chứng minh mọi khách đang đặt đơn đắt hơn.

### 6.1. Công thức tách mix và within-group

```text
overall_mean(t) = SUM over group g [
    group_share_g(t) * group_mean_g(t)
]

group_share_g(t) = group_count_g(t)/total_count(t)
```

Sự khác biệt giữa hai kỳ có thể đến từ:

1. **Composition shift:** trọng số nhóm thay đổi.
2. **Within-group shift:** giá trị trung bình/phân bố trong nhóm đổi.
3. Cả hai cùng thay đổi.

Một nhóm mới không có mẫu ở reference **không có mean reference = 0**; đó là `NEW_COHORT` và cần chính sách so riêng. Chia cohort quá vụn khiến số mẫu thiếu và false negatives tăng. Cohort phải có logic nghiệp vụ, không được chọn tùy ý để “đánh tan” một cảnh báo.

### 6.2. Cách đọc đúng KPI

Nếu phân bố toàn bảng thay đổi nhưng từng nhóm ổn định, kiểm **mix shift** và manifest. Nếu mỗi nhóm cùng nhảy 1.000 lần, kiểm unit/scale/schema. Nếu một nhóm riêng lệch sau deploy, kiểm mapping/source của nhóm đó. Luôn báo cả **giá trị tuyệt đối, tỷ trọng, kích thước nhóm và completeness**.

## 7. Chọn metric drift phù hợp và hiểu giới hạn

| Phép đo | Dữ liệu thích hợp | Rủi ro diễn giải |
| --- | --- | --- |
| **Category share** | Mã nguồn, kênh, trạng thái, phân khúc. | Mã mới/missing cần bin riêng; category mapping có thể đổi. |
| **Mean, median, p90, p99** | Tiền đã chuẩn hóa, thời gian, lượng đo. | Mean bị outlier chi phối; median có thể che biến động ở đuôi. |
| **PSI (Population Stability Index)** | Phân bố qua những bin cố định. | Nhạy với cách chia bin, số mẫu và zero-bin; không tự đo lỗi DQ. |
| **Jensen–Shannon divergence** | Phân bố category có cùng support. | Thang đo phụ thuộc cơ số log; không giải thích nguyên nhân. |
| **Kolmogorov–Smirnov (KS)** | Phân bố số/CDF. | P-value đòi giả định; ties/các nhóm khác nhau cần xử lý. |
| **Wasserstein distance** | Biến số có thang khoảng cách đúng nghĩa. | Mang đơn vị theo biến; không so trực tiếp với metric khác unit. |
| **Null/invalid/duplicate rate** | Chất lượng schema, data contract. | Là phép đo DQ riêng; không được gộp vào một điểm drift chung. |
| **Manifest/arrival coverage** | Event IDs/partition/source kỳ vọng. | Chỉ thống kê row đã nhận không thấy source hoàn toàn thiếu. |

### 7.1. PSI là gì?

Giả sử hai phân bố được chia thành cùng các bin cố định. Với mỗi bin `i`, `p_i` là tỷ trọng reference và `q_i` là tỷ trọng current.

\[
\mathrm{PSI}(p,q)=\sum_{i=1}^{k}(q_i-p_i)\ln\left(\frac{q_i}{p_i}\right)
\]

Nếu có ba bin, `p=(0.50,0.30,0.20)` và `q=(0.30,0.40,0.30)`:

```text
PSI =
  (0.30 - 0.50) * ln(0.30 / 0.50)
+ (0.40 - 0.30) * ln(0.40 / 0.30)
+ (0.30 - 0.20) * ln(0.30 / 0.20)
≈ 0.1715
```

**Không có nghĩa 17,15% bản ghi sai.** PSI là thước đo mức khác biệt tỷ trọng theo bin, không có phép quy đổi mặc định sang error rate. Các ngưỡng mốc 0,1/0,25 từng được dùng trong một số thực hành giám sát, nhưng **không phải chuẩn chung** cho mọi dataset, cỡ mẫu hoặc mục đích.

### 7.2. Zero-bin và smoothing

Nếu một kỳ không có bản ghi ở một bin, tỷ trọng bằng 0 và `ln(q/p)` không xác định. Có thể áp dụng **pseudocount** (ví dụ cộng 0,5 vào mỗi bin, rồi chia cho tổng đã cộng) hoặc báo riêng category vừa xuất hiện/mất đi. Chọn cách xử lý từ trước và ghi `metric_version`.

**Không** thay 0 bằng epsilon rồi quên chuẩn hóa lại: các `p_i` và `q_i` phải là hai phân phối tổng bằng 1. Smoothing cũng có thể làm PSI lệch nhiều ở nhóm rất ít mẫu, nên vẫn cần `minimum_n` và readiness.

### 7.3. Bin edges cố định

Nếu kỳ reference chia thành quantile bins 20/60/20 nhưng kỳ current **tự tính lại các quantile và ranh giới mới**, kết quả có thể cùng tỷ trọng dù giá trị tiền đã tăng 50%. Phải dùng **cạnh bin lấy từ reference/policy và giữ nguyên cho current**. Khi thay bin edges, tăng `binning_version` và không so các PSI khác version như cùng phép đo.

### 7.4. JSD và KS

Với `m=(p+q)/2`, Jensen–Shannon divergence:

\[
\operatorname{JSD}(p,q)=\frac{1}{2}D_{\mathrm{KL}}(p\|m)
+\frac{1}{2}D_{\mathrm{KL}}(q\|m)
\]

Với log tự nhiên, JSD nằm trong `[0,ln(2)]`. Với log cơ số 2, khoảng tương ứng `[0,1]`. Các hạng có tỷ trọng 0 được xác định theo giới hạn. JSD là tín hiệu khác biệt phân bố, **không phải xác suất lỗi dữ liệu**.

Với hai hàm phân phối tích lũy (CDF):

\[
D_{\mathrm{KS}}=\sup_x|F_{\mathrm{reference}}(x)-F_{\mathrm{current}}(x)|
\]

KS không cần bin nhưng đòi cẩn trọng khi xét p-value ở dữ liệu rời rạc/nhiều ties, phụ thuộc mẫu và giả định phép thử. Dùng thống kê KS để tìm shift, còn chẩn đoán lỗi phải dựa bằng chứng dữ liệu/nguồn.

### 7.5. Kích thước mẫu và ý nghĩa nghiệp vụ

Một nhóm 12 đơn có thể PSI cao do biến động ngẫu nhiên. Một nhóm hàng triệu đơn có thể có p-value rất nhỏ cho một thay đổi không đáng kể về nghiệp vụ. Vì vậy báo đồng thời:

- `n_reference`, `n_current` và coverage.
- Chênh lệch tuyệt đối/điểm phần trăm, quantiles và nhóm đóng góp lớn.
- Độ ổn định qua các kỳ, ngưỡng trong cùng season/cohort.
- Cỡ mẫu tối thiểu, phân phối bin hiếm và sai số ước lượng.
- Tác động xuống doanh thu, SLA hoặc hệ thống tiêu thụ.

**Statistical significance không đồng nghĩa business significance và càng không đồng nghĩa DQ incident.**

## 8. PostgreSQL: profiling cùng metric, cùng scope

Giả định hai bảng **minh họa** của pipeline học tập:

```text
dq_orders_closed(
  dataset_version text,
  tenant_id text,
  source_system text,
  order_id text,
  customer_segment text,
  channel_code text,
  order_status text,
  event_at timestamptz,
  amount_vnd_minor bigint,
  parse_status text,
  normalization_version text
)

dq_expected_sources(
  dataset_version text,
  tenant_id text,
  source_system text,
  expected_order_count bigint,
  expected_unique_key_count bigint,
  source_complete boolean,
  source_watermark timestamptz
)
```

**Giả định bắt buộc:** `dq_orders_closed` có đúng một dòng/đơn logic theo `dataset_version + tenant_id + source_system + order_id`; `amount_vnd_minor` biểu diễn **số nguyên đồng VND** và đã được kiểm đúng policy, rate/đơn vị. Nếu input thực tế là event log hoặc CDC, phải xử lý grain và idempotency trước. `CONFIRMED` có ý nghĩa như nhau ở hai kỳ.

### 8.1. Profiling của một kỳ

```sql
SELECT
    tenant_id,
    source_system,
    customer_segment,
    COUNT(*) AS observed_orders,
    COUNT(*) FILTER (
        WHERE order_id IS NULL OR BTRIM(order_id) = ''
    ) AS missing_order_ids,
    COUNT(*) FILTER (
        WHERE parse_status IS DISTINCT FROM 'PARSED'
    ) AS parse_errors_or_unknown,
    COUNT(*) FILTER (
        WHERE amount_vnd_minor IS NULL
    ) AS missing_amounts,
    COUNT(*) FILTER (
        WHERE amount_vnd_minor < 0
    ) AS negative_amounts,
    MIN(amount_vnd_minor) AS min_known_amount,
    MAX(amount_vnd_minor) AS max_known_amount,
    ROUND(AVG(amount_vnd_minor::numeric), 2)
        AS mean_known_amount,
    PERCENTILE_CONT(0.5) WITHIN GROUP (
        ORDER BY amount_vnd_minor
    ) AS median_known_amount
FROM dq_orders_closed
WHERE dataset_version = :dataset_version
  AND order_status = 'CONFIRMED'
GROUP BY tenant_id, source_system, customer_segment
ORDER BY tenant_id, source_system, customer_segment;
```

Hàm tổng hợp số thường bỏ qua `NULL`, do đó phải đếm missing riêng. `negative_amounts` chỉ là tín hiệu; có thể là sai nếu hợp đồng cấm âm, nhưng không nên gán mọi refund âm thành lỗi. Kỳ thiếu cả nguồn không xuất hiện trong các nhóm thống kê: cần manifest.

### 8.2. Phát hiện nhóm mới hoặc mất

```sql
WITH ref_groups AS (
    SELECT
        tenant_id, source_system, customer_segment,
        COUNT(*) AS n_reference
    FROM dq_orders_closed
    WHERE dataset_version = :reference_version
      AND order_status = 'CONFIRMED'
    GROUP BY tenant_id, source_system, customer_segment
),
cur_groups AS (
    SELECT
        tenant_id, source_system, customer_segment,
        COUNT(*) AS n_current
    FROM dq_orders_closed
    WHERE dataset_version = :current_version
      AND order_status = 'CONFIRMED'
    GROUP BY tenant_id, source_system, customer_segment
)
SELECT
    COALESCE(r.tenant_id, c.tenant_id) AS tenant_id,
    COALESCE(r.source_system, c.source_system) AS source_system,
    COALESCE(r.customer_segment, c.customer_segment)
        AS customer_segment,
    COALESCE(r.n_reference, 0) AS n_reference,
    COALESCE(c.n_current, 0) AS n_current,
    CASE
        WHEN r.tenant_id IS NULL THEN 'NEW_GROUP'
        WHEN c.tenant_id IS NULL THEN 'MISSING_GROUP'
        ELSE 'OBSERVED_BOTH'
    END AS group_state
FROM ref_groups AS r
FULL OUTER JOIN cur_groups AS c
  ON c.tenant_id = r.tenant_id
 AND c.source_system = r.source_system
 AND c.customer_segment IS NOT DISTINCT FROM r.customer_segment
ORDER BY tenant_id, source_system, customer_segment;
```

Query giả định `tenant_id` và `source_system` không `NULL`. Nếu khóa nullable, logic nhận diện nhóm mới/mất phải dùng marker `row_present` hoặc xác minh keys. Nhóm mới có thể do mở thị trường hợp lệ; nhóm mất có thể do hết sản phẩm, đóng nguồn có chủ đích hoặc lỗi ingestion.

### 8.3. Kiểm uniqueness ở đúng grain

```sql
SELECT
    tenant_id,
    source_system,
    order_id,
    COUNT(*) AS rows_per_order
FROM dq_orders_closed
WHERE dataset_version = :current_version
GROUP BY tenant_id, source_system, order_id
HAVING COUNT(*) > 1;
```

Với bảng một dòng/đơn, đây là ứng viên duplicate cần phân tích. Với **event log**, nhiều sự kiện hợp lệ của cùng đơn không bị coi là duplicate: phải dùng `event_id` và loại event. Một JOIN fanout cũng có thể làm số hàng tăng mạnh và gây drift giả.

## 9. PostgreSQL: độ đầy đủ nguồn và tính kịp thời

### 9.1. Không suy expected từ observed

```sql
WITH observed AS (
    SELECT
        dataset_version, tenant_id, source_system,
        COUNT(*) AS observed_rows,
        COUNT(DISTINCT order_id)
            AS observed_distinct_order_keys
    FROM dq_orders_closed
    WHERE dataset_version = :current_version
    GROUP BY dataset_version, tenant_id, source_system
)
SELECT
    m.tenant_id,
    m.source_system,
    m.expected_order_count,
    COALESCE(o.observed_rows, 0) AS observed_rows,
    m.expected_unique_key_count,
    COALESCE(o.observed_distinct_order_keys, 0)
        AS observed_distinct_order_keys,
    m.source_complete,
    m.source_watermark,
    CASE
        WHEN m.source_complete IS DISTINCT FROM TRUE
            THEN 'INSUFFICIENT_DATA'
        WHEN o.observed_rows IS NULL
            THEN 'FAIL'
        WHEN o.observed_rows <> m.expected_order_count
            THEN 'FAIL'
        WHEN o.observed_distinct_order_keys
             <> m.expected_unique_key_count
            THEN 'FAIL'
        ELSE 'PASS'
    END AS completeness_outcome
FROM dq_expected_sources AS m
LEFT JOIN observed AS o
  ON o.dataset_version = m.dataset_version
 AND o.tenant_id = m.tenant_id
 AND o.source_system = m.source_system
WHERE m.dataset_version = :current_version
ORDER BY m.tenant_id, m.source_system;
```

**Hợp đồng của ví dụ:** expected count là **chính xác cho cùng logical grain và cùng dataset version**, không chỉ ước lượng. Khi source còn đang nạp thì `source_complete=false`. Với stream có retry/CDC, expected cần dựa trên event IDs/offsets hoặc phép đối soát khác, không áp `COUNT(*)` tùy tiện.

**Giới hạn:** query bắt đầu từ `dq_expected_sources`; nếu cả manifest của một nguồn biến mất, query không thể thấy nguồn đó. Production phải có **danh mục những source kỳ vọng** và kiểm manifest completeness riêng. Không có manifest là **thiếu bằng chứng**, không phải có 0 lỗi.

### 9.2. Tại sao timestamp mới chưa đủ?

Một hàng `ingested_at` rất mới từ tenant T1 không cho biết tenant T2 còn thiếu bao nhiêu event. Cần watermark/readiness và expected keys **theo source + tenant + period**, so deadline theo business calendar. Khi quá SLA, rule timeliness có thể `FAIL` dù drift của các record đã nhận vẫn chưa thể kết luận.

## 10. PostgreSQL: PSI trên sáu bin cố định

Quy ước so **một cohort cụ thể** theo `:tenant_id`, `:source_system`, `:customer_segment`. Hai tập gồm các đơn `CONFIRMED`, cùng chuẩn VND, cùng grain, snapshot đã chốt và có manifest hợp lệ.

```text
MISSING   : amount IS NULL
NEGATIVE  : amount < 0
LOW       : [0, 100000)
MID       : [100000, 1000000)
HIGH      : [1000000, 10000000)
VERY_HIGH : [10000000, +infinity)
```

Đây chỉ là cách chia bin để học SQL, **không phải chuẩn cho mọi loại đơn**. Với metric khác, phải thay các ranh giới bằng versioned binning policy.

### 10.1. Tính PSI có smoothing và ngưỡng số mẫu

```sql
WITH periods AS (
    SELECT 'REFERENCE'::text AS period
    UNION ALL SELECT 'CURRENT'::text
),
all_bins AS (
    SELECT unnest(ARRAY[
        'MISSING', 'NEGATIVE', 'LOW',
        'MID', 'HIGH', 'VERY_HIGH'
    ]) AS bin_name
),
input_rows AS (
    SELECT
        'REFERENCE'::text AS period,
        amount_vnd_minor
    FROM dq_orders_closed
    WHERE dataset_version = :reference_version
      AND tenant_id = :tenant_id
      AND source_system = :source_system
      AND customer_segment IS NOT DISTINCT FROM :customer_segment
      AND order_status = 'CONFIRMED'

    UNION ALL

    SELECT
        'CURRENT'::text AS period,
        amount_vnd_minor
    FROM dq_orders_closed
    WHERE dataset_version = :current_version
      AND tenant_id = :tenant_id
      AND source_system = :source_system
      AND customer_segment IS NOT DISTINCT FROM :customer_segment
      AND order_status = 'CONFIRMED'
),
binned AS (
    SELECT
        period,
        CASE
            WHEN amount_vnd_minor IS NULL THEN 'MISSING'
            WHEN amount_vnd_minor < 0 THEN 'NEGATIVE'
            WHEN amount_vnd_minor < 100000 THEN 'LOW'
            WHEN amount_vnd_minor < 1000000 THEN 'MID'
            WHEN amount_vnd_minor < 10000000 THEN 'HIGH'
            ELSE 'VERY_HIGH'
        END AS bin_name
    FROM input_rows
),
counts AS (
    SELECT
        period, bin_name, COUNT(*)::numeric AS n
    FROM binned
    GROUP BY period, bin_name
),
complete_grid AS (
    SELECT
        p.period, b.bin_name,
        COALESCE(c.n, 0::numeric) AS n
    FROM periods AS p
    CROSS JOIN all_bins AS b
    LEFT JOIN counts AS c
      ON c.period = p.period
     AND c.bin_name = b.bin_name
),
totals AS (
    SELECT period, SUM(n) AS n_total
    FROM complete_grid
    GROUP BY period
),
smoothed AS (
    SELECT
        g.period,
        g.bin_name,
        t.n_total,
        (g.n + 0.5::numeric)
        / (t.n_total + 0.5::numeric * 6) AS share
    FROM complete_grid AS g
    JOIN totals AS t ON t.period = g.period
),
pairs AS (
    SELECT
        r.bin_name,
        r.n_total AS n_reference,
        c.n_total AS n_current,
        r.share AS p_reference,
        c.share AS p_current
    FROM smoothed AS r
    JOIN smoothed AS c ON c.bin_name = r.bin_name
    WHERE r.period = 'REFERENCE'
      AND c.period = 'CURRENT'
)
SELECT
    MAX(n_reference) AS n_reference,
    MAX(n_current) AS n_current,
    CASE
        WHEN MAX(n_reference) < :min_reference_n
          OR MAX(n_current) < :min_current_n
            THEN NULL
        ELSE SUM(
            (p_current - p_reference)
            * LN(p_current / p_reference)
        )
    END AS psi,
    CASE
        WHEN MAX(n_reference) < :min_reference_n
          OR MAX(n_current) < :min_current_n
            THEN 'INSUFFICIENT_DATA'
        ELSE 'COMPUTED'
    END AS computation_status
FROM pairs;
```

### 10.2. Đọc kết quả mà không suy diễn quá mức

1. `:min_reference_n` và `:min_current_n` do policy duyệt. Không có số 30 hay 100 phù hợp mọi dataset.
2. Pseudocount cộng **0,5 vào mỗi bin** và tái chuẩn hóa bằng `n_total+6*0,5`. Tổng share của mỗi kỳ bằng 1, không có log của 0.
3. Một tập rỗng vẫn có thể tạo số do smoothing, nhưng CASE trên sẽ trả `INSUFFICIENT_DATA` nếu ít mẫu.
4. `MISSING` và `NEGATIVE` không bị bỏ khỏi mẫu số; chúng phải được kiểm bằng DQ rule riêng.
5. Query **không tự kiểm manifest/readiness/semantic compatibility**; các tiền đề đó phải được xác minh trước khi gọi kết quả là drift so sánh được.
6. Không tính PSI khác `binning_version` như cùng metric. Nếu một nhóm mới không có lịch sử, báo `NEW_COHORT`/U.
7. `customer_segment IS NOT DISTINCT FROM :customer_segment` có thể chọn nhóm NULL; đừng tự coi việc thiếu segment là hợp lệ, cần rule completeness riêng.

### 10.3. Bin nào đóng góp?

Dùng lại các CTE của mục 10.1 và đổi câu SELECT cuối:

```sql
-- CTE 'pairs' được định nghĩa trong mục 10.1.
SELECT
    bin_name,
    p_reference,
    p_current,
    p_current - p_reference AS share_delta,
    (p_current - p_reference)
      * LN(p_current / p_reference) AS psi_contribution
FROM pairs
ORDER BY psi_contribution DESC, bin_name;
```

Nếu `MISSING` chiếm phần lớn drift, điều tra schema/completeness; nếu `VERY_HIGH` tăng cùng tỷ trọng B2B, tách nhóm và so doanh nghiệp. Không tự đánh dấu từng record ở bin cao là `FAIL`.

## 11. Đối chiếu các cách nhìn khác nhau về một drift

### 11.1. Category drift: mã mới hoặc mã thiếu

Với `channel_code`, lưu category shares theo từng kỳ và mã nguồn. Tách rõ `NULL`, `UNKNOWN_CODE`, `NEW_APPROVED_CODE`. Một code mới có hiệu lực theo catalog có thể hợp lệ; cùng code xuất hiện vì parser lầm cột là lỗi cần tìm.

### 11.2. Quantiles và thay đổi ở đuôi

Một báo cáo nên có:

```text
count_reference, count_current
mean_ref, mean_current
p50_ref, p50_current, delta_p50
p90_ref, p90_current, delta_p90
p99_ref, p99_current, delta_p99
null_share_ref, null_share_current
category_share_delta_percentage_points
source_arrival_coverage
```

`p99` tăng nhưng `p50` không đổi có thể do xuất hiện đơn doanh nghiệp lớn hoặc lỗi đổi đơn vị ở một số record. Phải drill-down raw-to-curated cùng source/event IDs, không suy từ mean đơn thuần.

### 11.3. Một thay đổi có nhiều nguyên nhân

Giả sử đồng thời có:

- Chiến dịch mới kéo B2B từ 20% lên 50%.
- Tỷ giá báo cáo đổi đúng theo chính sách.
- Cột source B2C bị thiếu 10% records do ingestion lag.

Một PSI lớn sẽ trộn cả ba hiệu ứng. Cần xác nhận từng nguồn/nguyên nhân, chạy lại sau khi nguồn đủ và có thể cần **cả nhãn `VERIFIED_BUSINESS_CHANGE` lẫn `VERIFIED_DQ_INCIDENT`**. Không chọn một lời giải thích rồi bỏ qua phần còn lại.

## 12. Quy trình điều tra root cause có kiểm chứng

### 12.1. Năm lớp kiểm theo thứ tự

**Lớp 1 — Nguồn:** expected source/partition/event IDs có đủ không, watermark/offset có chốt không, có retry/trùng khóa không?

**Lớp 2 — Hợp đồng:** required fields, code set, unit/currency, temporal references, uniqueness, join cardinality và schema có thay đổi không?

**Lớp 3 — So sánh:** reference/current đúng grain, semantic version, event-time window, cohort và sample size không?

**Lớp 4 — Tín hiệu:** phân rã count vs share, between-group vs within-group, nhóm/số bin đóng góp, mùa vụ và thời điểm phát sinh.

**Lớp 5 — Chứng cứ nghiệp vụ:** campaign/release, source docs, chứng từ, lịch thay đổi giá có khớp direction, scope và thời gian? Có lỗi DQ nào cùng xảy ra không?

Nếu phát hiện **hard-rule FAIL có chứng cứ**, xử lý ngay theo policy; không cần chờ PSI đủ mạnh. Nếu nguồn chưa đủ, giữ `INSUFFICIENT_DATA` cho kết luận cần reference, có owner và `recheck_at`.

### 12.2. Ma trận giả thuyết

| Giả thuyết | Dấu hiệu | Kiểm chứng | Hướng xử lý |
| --- | --- | --- | --- |
| H1: B2B tăng thật | Nguồn đủ, campaign đúng kỳ, khách mới xác minh | Hợp đồng/source events, count/unique keys | Xác nhận shift hợp lệ khi quality rules đạt. |
| H2: Double conversion | Amount tăng bội số 100/1000/25.000 sau deploy | Raw vs normalized, FX/unit policy | Incident và reprocess phạm vi lỗi. |
| H3: B2C tới trễ | Watermark B2C chưa tới hết kỳ | Manifest, expected IDs, SLA | Chưa kết luận drift nghiệp vụ; timeliness rule. |
| H4: Mix shift kênh | Nội nhóm gần ổn định, tỷ trọng nhóm đổi | Cohort breakdown, channel mapping | Business shift nếu được xác minh. |
| H5: JOIN fanout | Tổng rows tăng, distinct orders không đổi | PK/FK/join cardinality, fanout ratio | Sửa ETL và đối soát aggregates. |
| H6: Baseline lỗi thời | Fixed reference khác, seasonal/peer phù hợp | Baseline/version và lịch nghiệp vụ | Đề xuất baseline mới có approval. |
| H7: Field đổi nghĩa | Amount chuyển từ gross sang net | Contract, producer changelog, source | Không so trực tiếp; version hóa metric. |

### 12.3. Một chuỗi điều tra minh họa

Giả sử `PSI(amount)=0.31` sau chốt kỳ:

1. Kiểm manifest: nếu B2C còn thiếu 25% thì chưa diễn giải như nhu cầu thật.
2. Khi đủ nguồn, kiểm currency/normalization version và số logical orders theo source.
3. Phát hiện nhóm USD sau release có amount VND cao bất thường; lấy raw amount, rate version và công thức.
4. Đối soát chứng minh job **nhân rate hai lần**. Rule `AMOUNT_CONVERSION_RECONCILIATION` kết luận `FAIL`; đó mới là bằng chứng DQ incident.
5. Quarantine/recompute phần sai, đối soát downstream và **không dùng kỳ lỗi làm baseline mới**.

Ngược lại, nếu không có lỗi transform, lượng đơn B2B tăng đúng hợp đồng/chiến dịch, các nguồn đủ và quality rules đạt, có thể xác minh đây là **business change hợp lệ**. Một PSI như nhau có thể dẫn tới hai hành động rất khác nhau.

## 13. Tách DQ outcome khỏi trạng thái giải thích drift

### 13.1. Hai trục độc lập

**Kết quả DATA_QUALITY của từng rule:**

- `PASS`: rule cụ thể đã được đánh giá đủ dữ liệu và đạt.
- `FAIL`: đã có bằng chứng vi phạm rule.
- `INSUFFICIENT_DATA`: thiếu nguồn, ngữ cảnh, snapshot, mẫu hoặc reference đáng tin.
- `NOT_APPLICABLE`: rule không áp dụng theo điều kiện có thể kiểm chứng.

**Trạng thái giải thích một phân bố:**

- `NO_MATERIAL_SHIFT`: không có tín hiệu vượt ngưỡng đáng chú ý theo metric/policy hiện hành.
- `SHIFT_UNEXPLAINED`: có signal nhưng chưa đủ chứng cứ để xác định nguyên nhân.
- `VERIFIED_BUSINESS_CHANGE`: thay đổi được xác minh hợp lệ theo scope/time, không có bằng chứng lỗi liên quan trong phạm vi đã kiểm.
- `VERIFIED_DQ_INCIDENT`: có rule DQ độc lập xác nhận sự cố liên quan đến phân bố.
- `MIXED_CAUSES`: vừa có thay đổi hợp lệ vừa có lỗi được xác minh.
- `NOT_EVALUABLE`: không so được do thiếu mẫu, sai semantic, nguồn/reference chưa sẵn sàng.

`NO_MATERIAL_SHIFT` không đồng nghĩa mọi record `PASS` accuracy. `VERIFIED_BUSINESS_CHANGE` không miễn các hard rules. Nếu run drift không chạy được do timeout, ghi `execution_status=FAILED` riêng, không gán kết quả chất lượng dữ liệu hàng loạt thành `FAIL`.

### 13.2. Ma trận trạng thái

| Tình huống | Drift classification | Rule DQ cụ thể | Hành động phù hợp |
| --- | --- | --- | --- |
| Campaign B2B đã xác minh; nguồn đủ và các rule liên quan đạt | `VERIFIED_BUSINESS_CHANGE` | `PASS` cho những rule thực sự đã đánh giá | Giải thích, giám sát, cân nhắc baseline mới. |
| FX conversion sai đã đối soát | `VERIFIED_DQ_INCIDENT` | `FAIL` accuracy/semantics | Quarantine/reprocess output bị ảnh hưởng. |
| Source B2C chưa đủ watermark | `NOT_EVALUABLE` hoặc signal tạm | `INSUFFICIENT_DATA` cho so phân bố, timeliness riêng | Recheck, theo dõi SLA. |
| PSI cao trên nhóm 8 record, minN=50 | `NOT_EVALUABLE` | `INSUFFICIENT_DATA` | Không ra kết luận, thu thập thêm mẫu. |
| PSI thấp, 200 event ID duplicate | `NO_MATERIAL_SHIFT` theo metric | `FAIL` uniqueness | Sửa duplicate; PSI thấp không miễn lỗi. |
| Metric amount không áp dụng event HEARTBEAT | `NOT_EVALUABLE` | `NOT_APPLICABLE` ở rule amount | Không chấm metric này, tiếp tục rule khác. |

### 13.3. Phạm vi của một kết luận

Kết luận về `amount_vnd` của `source=A, segment=B2B, week=W49` không được suy sang:

- Toàn bộ customer segments hoặc cả công ty.
- Các field khác như customer identity, shipping address, payment accuracy.
- Các cửa hàng chưa có reference readiness.
- Các tuần trước/sau có policy/rate version khác.

Giữ `rule_id`, `cohort_key`, `reference_version`, `current_version`, `evaluated_at`, `evidence_ref` và owner để giới hạn câu khẳng định ở đúng những gì đã được kiểm.

## 14. Java 17: triage bằng chứng, không biến PSI thành lỗi

Đoạn Java 17 dưới đây minh họa **quy trình quyết định sau khi đã có PSI**, không phải công cụ tự phát hiện root cause. Java code dùng kiểu dữ liệu bất biến, tách rule outcome, phân loại và hành động.

```java
import java.util.Objects;

public final class DistributionDriftTriage {
    public enum QualityOutcome {
        PASS, FAIL, INSUFFICIENT_DATA, NOT_APPLICABLE
    }

    public enum DriftCause {
        NO_MATERIAL_SHIFT,
        VERIFIED_BUSINESS_CHANGE,
        VERIFIED_DQ_INCIDENT,
        SHIFT_UNEXPLAINED,
        NOT_EVALUABLE
    }

    public enum Action {
        MONITOR,
        ALERT_REVIEW,
        HOLD_AND_REPROCESS,
        REBASELINE_REVIEW
    }

    public record Policy(
        String policyVersion,
        double alertPsi,
        long minimumReferenceCount,
        long minimumCurrentCount,
        boolean approved
    ) {}

    public record Evidence(
        boolean sourceReady,
        boolean referenceReady,
        boolean metricSemanticsVerified,
        boolean snapshotScopeVerified,
        boolean qualityBreachVerified,
        boolean businessChangeVerified,
        boolean businessEvidenceCoversShift,
        boolean ruleApplicable
    ) {}

    public record Distribution(
        long nReference,
        long nCurrent,
        Double psi,
        String baselineVersion,
        String currentVersion
    ) {}

    public record Assessment(
        QualityOutcome outcomeForDriftExplanationRule,
        DriftCause cause,
        Action action,
        String reasonCode
    ) {}

    public static Assessment assess(
        Policy policy,
        Evidence evidence,
        Distribution distribution
    ) {
        Objects.requireNonNull(evidence, "evidence");
        Objects.requireNonNull(distribution, "distribution");

        if (!evidence.ruleApplicable()) {
            return new Assessment(
                QualityOutcome.NOT_APPLICABLE,
                DriftCause.NOT_EVALUABLE,
                Action.MONITOR,
                "METRIC_OUTSIDE_RULE_SCOPE");
        }

        // Một breach đã được xác minh là sự cố DQ dù PSI thấp.
        // Caller phải xác minh breach bằng rule/evidence độc lập.
        if (evidence.qualityBreachVerified()) {
            return new Assessment(
                QualityOutcome.FAIL,
                DriftCause.VERIFIED_DQ_INCIDENT,
                Action.HOLD_AND_REPROCESS,
                "VERIFIED_QUALITY_BREACH");
        }

        if (!validPolicy(policy)
                || !evidence.sourceReady()
                || !evidence.referenceReady()
                || !evidence.metricSemanticsVerified()
                || !evidence.snapshotScopeVerified()
                || distribution.nReference()
                    < policy.minimumReferenceCount()
                || distribution.nCurrent()
                    < policy.minimumCurrentCount()
                || distribution.psi() == null
                || !Double.isFinite(distribution.psi())
                || distribution.psi() < 0.0
                || blank(distribution.baselineVersion())
                || blank(distribution.currentVersion())) {
            return new Assessment(
                QualityOutcome.INSUFFICIENT_DATA,
                DriftCause.NOT_EVALUABLE,
                Action.ALERT_REVIEW,
                "COMPARISON_NOT_READY");
        }

        if (distribution.psi() < policy.alertPsi()) {
            return new Assessment(
                QualityOutcome.PASS,
                DriftCause.NO_MATERIAL_SHIFT,
                Action.MONITOR,
                "PSI_BELOW_ALERT_THRESHOLD");
        }

        if (evidence.businessChangeVerified()
                && evidence.businessEvidenceCoversShift()) {
            return new Assessment(
                QualityOutcome.PASS,
                DriftCause.VERIFIED_BUSINESS_CHANGE,
                Action.REBASELINE_REVIEW,
                "BUSINESS_CHANGE_EXPLAINS_SHIFT");
        }

        return new Assessment(
            QualityOutcome.INSUFFICIENT_DATA,
            DriftCause.SHIFT_UNEXPLAINED,
            Action.ALERT_REVIEW,
            "DRIFT_REQUIRES_INDEPENDENT_EVIDENCE");
    }

    private static boolean validPolicy(Policy p) {
        return p != null
            && p.approved()
            && !blank(p.policyVersion())
            && Double.isFinite(p.alertPsi())
            && p.alertPsi() >= 0.0
            && p.minimumReferenceCount() > 0
            && p.minimumCurrentCount() > 0;
    }

    private static boolean blank(String text) {
        return text == null || text.isBlank();
    }
}
```

### 14.1. Vì sao `PASS` ở đây không có nghĩa mọi dữ liệu tốt?

`outcomeForDriftExplanationRule` chỉ là outcome **của rule giải thích phân bố**, không phải tổng hợp completeness/accuracy/validity. Khi PSI dưới ngưỡng, `PASS` nói **không có signal drift đáng quan tâm theo policy**; một lỗi customer identity hoặc duplicate có thể tồn tại mà không làm PSI tăng.

`qualityBreachVerified=true` chỉ được cung cấp **sau khi một rule khác có chứng cứ**, không được suy từ PSI. Ví dụ ưu tiên breach ngay cả khi đồng thời có business change; production nên lưu thêm nhãn `MIXED_CAUSES` và các evidence refs để thể hiện nhiều nguyên nhân.

### 14.2. Giới hạn của code minh họa

- `sourceReady/referenceReady` cần manifest/watermark được xác minh theo cùng scope, không phải boolean tự đoán.
- `businessEvidenceCoversShift` đòi campaign/release/effective date và nhóm phù hợp, không chỉ có một ticket không liên quan.
- `policyVersion` và các data versions phải được ghi ra decision ledger; code chưa làm IO hoặc transaction.
- `Double` phù hợp tính **chỉ số thống kê PSI**, nhưng không sử dụng `double` cho số tiền gốc hoặc FX conversion; dùng `BigDecimal/NUMERIC` cho tiền.
- Trong ví dụ, hành động `HOLD_AND_REPROCESS` là gợi ý xử lý breach; production cần gating theo dataset/destination và evidence.
- Không tính interval/CI hoặc kiểm data drift thực ở đây; bộ tính PSI phải được đánh giá riêng theo sample, smoothing, binning và null policy.
- Nếu `businessChangeVerified=true` nhưng data contract vẫn sai, nhánh breach được xử lý trước; change business không cho phép che lỗi.

### 14.3. Bộ test thiết yếu

| Input | Kết quả |
| --- | --- |
| PSI 0,05, threshold 0,1; nguồn đủ, không breach | `NO_MATERIAL_SHIFT` / MONITOR. |
| PSI 0,31, campaign đúng nhóm và xác minh | `VERIFIED_BUSINESS_CHANGE` / REBASELINE_REVIEW. |
| PSI 0,31, chưa có nghiệp vụ xác minh | `SHIFT_UNEXPLAINED` / ALERT_REVIEW. |
| PSI 0,01, nhưng sai unit đã có chứng cứ | `VERIFIED_DQ_INCIDENT` / HOLD_AND_REPROCESS. |
| PSI 0,31, `sourceReady=false` | `NOT_EVALUABLE` / U. |
| PSI 0,31, 8 record, minN 50 | `NOT_EVALUABLE` / U. |
| `normalization_version` khác, không comparable | `NOT_EVALUABLE` / U. |
| PSI `NaN`, `Infinity`, âm hoặc reference version rỗng | `NOT_EVALUABLE` / U. |
| Rule không áp dụng cho event HEARTBEAT | N/A cho rule này, vẫn kiểm rule khác. |

## 15. Pipeline phản ứng theo bằng chứng

```mermaid
flowchart TD
    A["Producer + business event + manifest"] --> B["Raw + source keys"]
    B --> C["Profiling, normalize unit/currency, validate"]
    C --> D["Reference snapshots + watermark + expected groups"]
    D --> E{"Source và metric có thể so?"}
    E -->|No| F["INSUFFICIENT_DATA + owner + recheck/SLA"]
    E -->|Yes| G["Stable cohorts + fixed baseline bins"]
    G --> H["PSI/quantiles + null/dup/arrival metrics"]
    H --> I{"Có hard DQ breach xác minh?"}
    I -->|Yes| J["FAIL rule + quarantine/correct/reprocess"]
    I -->|No| K{"Có material shift?"}
    K -->|No| L["MONITOR; quality checks vẫn chạy"]
    K -->|Yes| M["Drill-down cohort/mix/seasonality + source facts"]
    M --> N{"Evidence xác nhận nguyên nhân?"}
    N -->|Business change hợp lệ| O["Giải thích + review baseline"]
    N -->|DQ incident| J
    N -->|Chưa đủ| P["ALERT_REVIEW + recheck + risk gating"]
    F --> Q["Versioned evidence + decisions"]
    J --> Q
    L --> Q
    O --> Q
    P --> Q
```

### 15.1. Mức độ phản ứng

| Tình huống | Quyết định |
| --- | --- |
| Drift thấp, đủ dữ liệu, quality checks không có breach được chứng minh | Monitor, không tuyên bố mọi dữ liệu đúng tuyệt đối. |
| Drift cao, có change hợp lệ được xác minh | Giải thích trên dashboard; xem xét baseline mới **có duyệt**. |
| Drift cao, nguồn/reference chưa chốt | Ghi `INSUFFICIENT_DATA`; alert/recheck, khi quá SLA kiểm timeliness. |
| Drift cao, nghi lỗi mapping nhưng chưa xác minh | Khoanh vùng/điều tra; giữ publish hay cảnh báo tùy risk policy. |
| Hard rule `FAIL` đã có chứng cứ | Quarantine/correct/reprocess phạm vi bị ảnh hưởng. |
| Baseline stale sau thay đổi hợp lệ | Mở quy trình rebaseline, không xóa bản ghi drift cũ. |
| Mix shift hợp lệ cùng source bị thiếu | Lưu nhiều nguyên nhân; sửa source rồi tính lại, không che phần lỗi. |

Việc **chặn publish** phải do chính sách của dataset và destination quy định; PSI cao tự nó không đủ quyền chặn mọi dữ liệu. Hệ thống báo cáo tài chính có thể fail-closed theo policy, trong khi dashboard khám phá có thể gắn `PROVISIONAL`; mỗi lựa chọn phải có owner và chứng cứ.

### 15.2. Evidence log tái lập được

```yaml
run_id: "dq-20261210-1100"
dataset: "sales.orders"
metric_id: "CONFIRMED_ORDER_AMOUNT_VND"
cohort:
  tenant_id: "T1"
  source_system: "WEB_A"
  customer_segment: "B2B"
reference_version: "orders-week48-closed"
current_version: "orders-week49-closed"
normalization_version: "money-v5"
business_calendar_version: "calendar-v3"
binning_version: "order-amount-bins-v2"
baseline_version: "b2b-orders-v4"
policy_version: "drift-policy-v3"
reference_ready: true
source_manifest_verified: true
metric_semantics_verified: true
n_reference: 2500
n_current: 2700
psi: 0.31
drift_classification: "SHIFT_UNEXPLAINED"
outcome_for_drift_explanation: "INSUFFICIENT_DATA"
reason_code: "NEEDS_BUSINESS_AND_SOURCE_EVIDENCE"
evidence_refs: []
action: "ALERT_REVIEW"
owner: "sales-data-platform"
evaluated_at: "2026-12-10T11:00:00+07:00"
recheck_at: "2026-12-10T14:00:00+07:00"
execution_status: "SUCCEEDED"
```

**Các mốc và số PSI đều là giả định minh họa.** Một log production cần trỏ đến manifest/versions thực tế, key nhóm và reference có quyền truy cập phù hợp. Không sao chép dữ liệu cá nhân thô vào ticket nếu không cần.

### 15.3. Quản trị incident

1. **Detect**: metric vượt ngưỡng hoặc hard rule FAIL.
2. **Triage**: kiểm source completeness/semantics trước khi diễn giải.
3. **Contain**: giữ/cảnh báo dữ liệu ở đúng destination nếu rủi ro yêu cầu; không xóa raw.
4. **Diagnose**: so cohort, có business change hay DQ breach, cùng phạm vi/ngày.
5. **Repair**: sửa nguồn/transform, replay idempotent theo logical keys, không tạo duplicate.
6. **Reconcile**: kiểm số dòng, metric, downstream data version và báo cáo đã phát hành.
7. **Close**: lưu root cause, evidence, owner, mốc, ảnh hưởng và cải tiến rule/baseline.

Nếu đã xuất bản số liệu sai, **chỉ sửa staging chưa đủ**. Cần xác định report/consumer đã dùng phiên bản nào, công bố correction/restatement, theo dõi applied version và đối soát sau sửa.

## 16. KPI và đánh giá chất lượng bộ giám sát

### 16.1. Dashboard phải dùng đúng mẫu số

| KPI | Mẫu số/đơn vị | Ý nghĩa |
| --- | --- | --- |
| `arrival_coverage` | Distinct logical event IDs đã nhận / expected IDs từ manifest. | Bắt mất nguồn, không chỉ lỗi row. |
| `group_coverage` | Nhóm kỳ vọng có snapshot đủ / nhóm kỳ vọng. | Không để nhóm vắng biến khỏi biểu đồ. |
| `scoring_coverage` | Cohorts đủ điều kiện và được tính / cohorts phải tính. | Tránh “0 alert” khi scorer không chạy. |
| `not_evaluable_cohorts` | Nhóm U do thiếu mẫu, source hoặc semantics. | Giám sát vùng mù. |
| `unexplained_shift_count` | Số nhóm còn cần điều tra. | Backlog theo owner/SLA. |
| `verified_business_shifts` | Nhóm có evidence thay đổi hợp lệ. | Biết baseline nào nên review. |
| `verified_dq_incidents` | Incident đã xác minh, dedup theo incident ID. | Không đếm một lỗi qua 10 alert như 10 sự cố. |
| `affected_record_count` | Logical records trong phạm vi incident. | Khác cohort count. |
| `null/invalid/duplicate_rate` | Rule-level denominator đúng grain. | DQ metric độc lập PSI. |
| `mean_time_to_explain` | Thời gian từ alert đến phân loại có chứng cứ. | Hiệu quả điều tra. |
| `baseline_age` | Tuổi reference/phiên bản theo lịch. | Giám sát stale baseline. |
| `consumer_reconciliation_coverage` | Consumers đã áp bản sửa / consumers bị ảnh hưởng. | Đóng incident có căn cứ. |

### 16.2. Ví dụ 100 cohort

Có **100 nhóm** cần đánh giá trong ngày, **90** đủ nguồn, reference và mẫu; 10 chưa đủ. Trong 90 nhóm được tính, **30** có drift signal. Trong 30:

- 12 được xác minh là business shift hợp lệ.
- 5 được xác minh là DQ incident.
- 13 chưa đủ bằng chứng phân loại.

```text
scoring_coverage = 90 / 100 = 90%
flagged_share_scored = 30 / 90 ≈ 33,33%
explanation_coverage_flagged = (12 + 5) / 30 ≈ 56,67%
unresolved_flagged = 13
not_evaluable = 10
```

**Không** dùng 5/100 để nói “5% bản ghi sai”: đây là 5 **cohort có incident**, có thể liên quan vài record hoặc hàng triệu record; nhóm chưa đánh giá cũng có thể có sự cố.

### 16.3. Confusion matrix theo mục tiêu “phát hiện incident DQ”

| | Có DQ incident được xác minh | Không có incident sau kiểm độc lập |
| --- | ---: | ---: |
| Drift detector cảnh báo | TP | FP |
| Detector không cảnh báo | FN | TN |

```text
precision = TP / (TP + FP)
recall = TP / (TP + FN)
FPR = FP / (FP + TN)
FNR = FN / (FN + TP)
```

Ví dụ tập nhãn độc lập có 1.000 cohort, 100 incident thật. Detector cảnh báo 140 nhóm, trong đó 70 có incident:

```text
TP = 70; FP = 70; FN = 30; TN = 830
precision = 70/140 = 50%
recall = 70/100 = 70%
FPR = 70/900 ≈ 7,78%
FNR = 30/100 = 30%
```

Một số **FP đối với mục tiêu DQ** thực tế là biến động kinh doanh hữu ích, nên có thể chuyển vào kênh business-insights thay vì xóa tín hiệu. Nếu mục tiêu detector là phát hiện **mọi phân bố thay đổi**, nhãn truth cần định nghĩa lại.

Không thể đo FN nếu **chỉ review alert**. Phải lấy mẫu đủ đại diện từ cả non-alert và nhóm chưa score; giữ `UNRESOLVED` cho trường hợp chưa có truth, không tự coi là TN. Nhãn có thể đến trễ nên cần mốc review và đánh giá theo cohort/time window.

## 17. Những bẫy cần tránh

| Bẫy | Hậu quả | Phòng ngừa |
| --- | --- | --- |
| “PSI cao là dữ liệu sai.” | Báo sai campaign/mùa vụ. | Rule độc lập và source truth. |
| “PSI thấp chứng minh mọi dữ liệu đúng.” | Bỏ sót link/identity/accuracy errors. | Kiểm đầy đủ DQ dimensions. |
| So kỳ đã chốt với kỳ đang nạp | Drift giả do nguồn thiếu. | Manifest, watermark, as-of readiness. |
| Đếm delivery attempts là logical orders | Retry/CDC gây tăng trưởng giả. | Grain, event ID, dedup và idempotency. |
| So USD với VND hoặc g với kg | Nhầm unit thành shift. | Chuẩn hóa theo policy có version. |
| Dùng ngày ingest cho giao dịch lịch sử | So sai thời gian và seasonality. | Business event time/calendar. |
| Rebaseline ngay theo batch lỗi | Lỗi bị “nuốt” thành chuẩn. | Chỉ cập nhật khi nguồn đã xác minh. |
| Tự chia bin lại cho current | PSI mất tính so sánh. | Bins cố định từ reference/version. |
| Loại hết NULL/unknown trước khi tính | Metric đẹp giả, mất lỗi DQ. | Bin missing và completeness riêng. |
| Không chia nhóm | Mix shift bị hiểu là price shift nội nhóm. | Cohort breakdown, Simpson/mix analysis. |
| Chia nhóm quá vụn | Mọi nhóm dưới minN, không phát hiện. | Thiết kế cohort có căn cứ và giới hạn. |
| Ngưỡng PSI sao chép từ tài liệu | Nhiều FP/FN vì sample/cohort khác. | Calibrate bằng nhãn độc lập, tác động. |
| Source không đến nên không alert | Hiểu nhầm pipeline khỏe. | Expected group coverage. |
| Có announcement là miễn kiểm DQ | Che lỗi song hành với campaign thật. | Đối soát từng phạm vi/thời điểm. |
| Lấy `MAX(timestamp)` chứng nhận đầy đủ | Một nguồn mới che nguồn khác chậm. | Watermark theo tenant/source/period. |
| Dùng confidence chưa xác minh làm truth | Kết luận vòng tròn. | Review/đối chứng độc lập, audit. |

## 18. Bài thực hành có lời giải

### Bài 1 — Ba nguyên nhân của tỷ trọng B2B tăng

Tỷ trọng B2B của kỳ trước 20%, dashboard hôm nay 65%; có campaign mới và source B2C còn thiếu.

**Đáp án:** Chưa xác nhận `VERIFIED_BUSINESS_CHANGE` chỉ từ dashboard. Phải so manifest/expected keys và thời điểm chốt theo source/segment. Ghi `INSUFFICIENT_DATA` cho root cause, theo dõi SLA nguồn. Khi có đủ B2C, đánh giá lại shift; campaign chỉ giải thích phần dữ liệu được xác minh đúng scope và time.

### Bài 2 — Mix shift và mean tổng

```text
Before: 8000 B2C @ 200000 VND, 2000 B2B @ 4000000 VND
After:  4000 B2C @ 200000 VND, 6000 B2B @ 4000000 VND
```

**Đáp án:** Mean trước 960.000 VND; mean sau 2.480.000 VND, tăng xấp xỉ 158,33%. **Không có within-group mean shift**; thay đổi do cơ cấu tỷ trọng B2B. Nếu nguồn đã đủ và chiến dịch thật, đây có thể là business change hợp lệ.

### Bài 3 — PSI ba bin

`p=(0.5,0.3,0.2)` và `q=(0.3,0.4,0.3)`:

```text
PSI =
 (0.3-0.5)*ln(0.3/0.5)
+(0.4-0.3)*ln(0.4/0.3)
+(0.3-0.2)*ln(0.3/0.2)
≈ 0.1715
```

**Hỏi:** Có phải 17,15% bản ghi sai? **Không**, đây chỉ là điểm khác biệt tỷ trọng theo bins.

### Bài 4 — Bins và zero-bin

Reference có `LOW=70%`, `HIGH=30%`; current `LOW=90%`, `HIGH=10%`. Một kỹ sư tự chia lại quantile bins tại mỗi kỳ cho bằng nhau.

**Đáp án:** Sai cách so vì biên bin đã thay đổi. Dùng **binning policy cố định** từ reference. Nếu bin có tỷ trọng 0, xử lý theo chính sách pseudocount + tái chuẩn hóa hoặc kiểm riêng category mới/mất; luôn ghi version và min sample.

### Bài 5 — Tiền tăng 1.000 lần

Sau release, median tiền tăng 1.000 lần ở mọi kênh; số đơn và source đều đủ. Raw và curated không khớp vì cùng một cặp tỷ giá bị nhân hai lần.

**Đáp án:** Đối soát source/FX lineage xác nhận semantic/accuracy rule `FAIL`, kết luận `VERIFIED_DQ_INCIDENT`. Quarantine/recompute phần bị ảnh hưởng, không gắn business growth và không lấy kỳ lỗi làm baseline mới.

### Bài 6 — Nghỉ kinh doanh và thiếu nguồn

Source cửa hàng A có 0 đơn Chủ nhật, lịch nghiệp vụ phê duyệt nghỉ. Source B cũng có 0 đơn nhưng manifest expected 5.000 và quá hạn.

**Đáp án:** A có thể `NOT_APPLICABLE` đối với rule “bắt buộc có đơn trong ngày” theo calendar. B là incident completeness/timeliness khi reference/manifest xác nhận đủ chứng cứ. Không dùng một ngưỡng “0 đơn = lỗi” cho mọi source.

### Bài 7 — SQL drill-down

Hãy thực hiện:

1. So `COUNT(*)` và `COUNT(DISTINCT order_id)` theo `version,tenant,source` để phát hiện fanout.
2. Tính tỷ trọng `channel_code`, tách `NULL`/code ngoài danh mục được duyệt.
3. Dùng `LEFT JOIN` từ manifest tìm nguồn expected có 0 row; kiểm manifest source coverage.
4. Tính p50/p90/p99 amount theo cùng policy VND, không trộn refund/confirmed.
5. Kiểm `normalization_version` của hai kỳ trước PSI.
6. Drill-down các bin `MISSING` và `VERY_HIGH`, nối raw-to-curated để đối chứng.

**Gợi ý:** dùng `FULL OUTER JOIN` cho nhóm mới/mất, kiểm keys nullable và tránh `INNER JOIN` khiến nhóm không đến biến mất khỏi báo cáo.

### Bài 8 — Java triage

Dùng `DistributionDriftTriage`, policy `alertPsi=0.1`, `minimumReferenceCount=50`, `minimumCurrentCount=50`.

| Case | Kết quả |
| --- | --- |
| PSI 0,05; nguồn đủ, không breach | `NO_MATERIAL_SHIFT` / MONITOR. |
| PSI 0,31; campaign đúng kỳ được xác minh | `VERIFIED_BUSINESS_CHANGE` / REBASELINE_REVIEW. |
| PSI 0,31; chưa có chứng cứ nghiệp vụ | `SHIFT_UNEXPLAINED` / ALERT_REVIEW. |
| PSI 0,01; sai unit có evidence | `VERIFIED_DQ_INCIDENT` / HOLD_AND_REPROCESS. |
| PSI 0,31; source chưa đủ watermark | `NOT_EVALUABLE` / U. |
| PSI 0,31; current có 8 records | `NOT_EVALUABLE` / U. |
| PSI `NaN`, `Infinity` hoặc âm | Không được `PASS`. |
| Rule metric không áp dụng event heartbeat | `NOT_APPLICABLE`, các rule khác vẫn chạy. |

### Bài 9 — Scoring coverage

Có 100 cohort cần kiểm; 90 đủ để tính, 30 có drift signal. Trong 30: 12 business shift, 5 DQ incident, 13 chưa phân loại.

```text
scoring_coverage = 90/100 = 90%
flagged_share_scored = 30/90 ≈ 33,33%
explanation_coverage_flagged = (12+5)/30 ≈ 56,67%
not_evaluable = 10
unresolved_flagged = 13
```

**Không** gọi 5/100 là “5% dữ liệu sai”; đây là cohort count, không phải row error rate.

### Bài 10 — Detector precision/recall

Tập nhãn độc lập có 1.000 cohort, 100 DQ incidents. Detector cảnh báo 140 cohort, trong đó 70 incident thật.

```text
TP=70, FP=70, FN=30, TN=830
precision=70/140=50%
recall=70/100=70%
FPR=70/900≈7,78%
FNR=30/100=30%
```

Nếu chỉ review alert, **không thể đo FN** đáng tin. Cần cả mẫu non-alert và nhóm chưa score; một business shift hợp lệ có thể là FP đối với mục tiêu **phát hiện DQ incident**, dù nó là tín hiệu hữu ích cho nhóm kinh doanh.

### Bài 11 — Mixed causes

Kỳ này có campaign B2B hợp lệ, source B2C chưa đủ dữ liệu, đồng thời một nhóm orders sai tỷ giá.

**Yêu cầu:** lập incident plan ghi `business_change_id`, `DQ incident_id`, `source readiness`, `reference/currency version`, owner, SLA, record keys và phạm vi các consumer.

**Đáp án gợi ý:** Giữ ba phát hiện riêng: campaign có evidence, lỗi FX đã xác minh `FAIL`, phần B2C đang `INSUFFICIENT_DATA`. Sửa/reprocess records sai; hoàn thiện nguồn; tính lại drift. Khi đủ chứng cứ, phân loại `MIXED_CAUSES` và đối soát báo cáo, không bắt mọi thay đổi về một nguyên nhân duy nhất.

### Bài 12 — Đúng hay sai?

| Nhận định | Đáp án | Giải thích |
| --- | --- | --- |
| “PSI cao chứng minh giá trị nguồn sai.” | **Sai** | PSI chỉ đo khác biệt phân bố. |
| “PSI thấp bảo đảm không có lỗi.” | **Sai** | Lỗi có thể không đổi histogram. |
| “Campaign đã duyệt có thể giải thích drift hợp lệ.” | **Đúng, có điều kiện** | Phải đúng nhóm/kỳ và kiểm DQ độc lập. |
| “Nguồn tới trễ có thể tạo tỷ trọng nhóm giả.” | **Đúng** | Mẫu chưa đủ. |
| “Bin cho PSI nên tính lại riêng ở current.” | **Sai** | Mất khả năng so sánh. |
| “Mean tổng tăng có thể do mix shift khi mean từng nhóm không đổi.” | **Đúng** | Trọng số nhóm thay đổi. |
| “0 alert cho thấy chất lượng tốt.” | **Sai** | Có thể scorer không chạy/thiếu nguồn. |
| “Manifest quan trọng khi kiểm drift.” | **Đúng** | Nó phát hiện nguồn vắng. |
| “Category mới có trong approved catalog có thể hợp lệ.” | **Đúng** | Xét hiệu lực và business context. |
| “Có thể sửa unit sai, chạy lại và giữ baseline cũ.” | **Đúng** | Tránh học chuẩn từ dữ liệu lỗi. |
| “Drift là nhãn cho từng record bất thường.” | **Sai** | Drift thường là metric cấp nhóm/kỳ. |
| “INSUFFICIENT_DATA vẫn có thể kèm ALERT.” | **Đúng** | Outcome và action là hai trục khác nhau. |

## 19. Ghi nhớ

- **Distribution drift trả lời “phân bố có khác?”, không trả lời “dữ liệu sai?”.** Mùa vụ, chiến dịch, mix khách hoặc giá có thể tạo drift hợp lệ; sai thực tế có thể tồn tại khi PSI gần 0.
- Trước khi tính, phải thống nhất **grain, business time, metric, unit/currency, semantic version, cohort, reference/current window, bins và nguồn đầy đủ**. Không so một kỳ đang nạp với kỳ chốt như hai quần thể tương đương.
- Kết hợp **profiling, quantiles, PSI/JSD/KS, decomposition mix vs within-group**, manifest/CDC và đối soát raw-to-curated để tìm đúng nguyên nhân. Không chọn ngưỡng phổ quát hoặc tự cập nhật baseline để che lỗi.
- Tách **DQ `PASS/FAIL/INSUFFICIENT_DATA/NOT_APPLICABLE`** khỏi **`VERIFIED_BUSINESS_CHANGE`, `SHIFT_UNEXPLAINED` và `VERIFIED_DQ_INCIDENT`**, lưu evidence, run, policy/baseline versions, owner, time và phạm vi.
- Trong DATA_QUALITY, dùng SQL PostgreSQL, Java 17, rule có chứng cứ, kiểm độ bao phủ và giám sát pipeline để bảo vệ **đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và tính kịp thời**, thay vì đánh đồng mọi thay đổi với một sự cố chất lượng.
