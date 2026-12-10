# Chọn cửa sổ so sánh và cập nhật đường cơ sở có kiểm soát

## Mục tiêu học tập

Trong chương **Phân bố và biến động** của module **DATA_QUALITY**, phát hiện drift không chỉ là tính độ lệch giữa hai tập dữ liệu. **So sánh với giai đoạn nào? Giai đoạn đó có đầy đủ và đáng tin không? Có cùng mùa vụ, nguồn, định nghĩa metric và thời điểm chốt không? Khi phân bố thay đổi thật thì lúc nào được phép cập nhật đường cơ sở?** Những quyết định này chi phối trực tiếp độ tin cậy của cảnh báo.

Nếu luôn tự cập nhật baseline bằng những tuần mới nhất, một lỗi mapping kéo dài có thể bị đưa vào đường cơ sở và dần trở thành “bình thường”. Ngược lại, nếu cố giữ baseline cũ mãi sau một thay đổi kinh doanh hợp lệ, hệ thống có thể cảnh báo dai dẳng và khiến người vận hành bỏ qua cảnh báo thật. Cần quy trình **lựa chọn cửa sổ, kiểm tra điều kiện, so sánh, xác minh nguyên nhân, phê duyệt, version hóa và theo dõi sau kích hoạt**.

Bài này gắn với mục tiêu **DATA_QUALITY**: đánh giá dữ liệu theo **độ đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và tính kịp thời** thay vì chỉ kiểm tra định dạng. Người học thực hành **data profiling, quy tắc/chỉ số, phát hiện bất thường, xử lý dữ liệu lỗi, giám sát pipeline và kiểm soát bằng PostgreSQL/Java 17**.

Sau khi học, bạn có thể:

1. Phân biệt **reference window**, **current/monitoring window**, **candidate baseline**, **holdout/shadow window**, cùng các kiểu cửa sổ cố định, trượt, mở rộng và theo mùa vụ.
2. Xác định **grain, cohort, event time, timezone, cutoff, population, snapshot, metric version** và tập nguồn kỳ vọng trước khi chọn cửa sổ.
3. Chọn thời lượng cửa sổ theo **chu kỳ kinh doanh, số mẫu hiệu dụng, độ trễ phát hiện, độ nhiễu và tính mùa vụ**, không chỉ theo một con số mặc định.
4. Dùng **Total Variation Distance (TVD)** và **Population Stability Index (PSI)** để so sánh phân bố danh mục, hiểu cách xử lý danh mục mới, tần suất bằng 0 và các giới hạn.
5. Giải thích vì sao **drift không tự là lỗi dữ liệu**; phân biệt thay đổi hợp lệ với lỗi schema/mapping, thiếu nguồn và dữ liệu đến muộn.
6. Tạo baseline hai phiên bản từ bộ dữ liệu tám tuần, đo drift bằng **PostgreSQL** và **Java 17** với số liệu có thể kiểm tra.
7. Thiết kế quy trình **freeze → candidate → quality gate → shadow → approval → activation → rollback** mà không làm mất lịch sử.
8. Lưu **PASS/ALERT/UNKNOWN**, mẫu số, phiên bản và bằng chứng để giám sát và tái hiện quyết định.

> **Thông điệp chính:** Không để một điểm dữ liệu bất thường tự trở thành chuẩn mới chỉ vì thời gian đã trôi qua. Baseline là **một chính sách đã được xác minh và có phiên bản**, không chỉ là trung bình của vài ngày gần nhất.

## 1. Định nghĩa đường cơ sở và cửa sổ so sánh

### 1.1. Đường cơ sở là gì?

**Baseline (đường cơ sở)** là mô tả đã được chấp nhận về phân bố hoặc hành vi kỳ vọng trong một **phạm vi dữ liệu nhất định**, tại một **phiên bản định nghĩa** và thời kỳ hiệu lực xác định. Có thể là:

- Tập tần suất danh mục của **channel**, **payment_method**, **country**, **order_status**.
- Phân bố số học của **order_amount**, **latency**, **item_count**, **age** theo các bin cố định.
- Các quantile, median, MAD, rate hoặc phân bố có điều kiện theo **weekday, source, region, customer segment**.
- Một mô hình thống kê được huấn luyện trên những cửa sổ đã đủ điều kiện.

Baseline **không phải chân lý vĩnh viễn**. Nó cần liên kết tới **nguồn đáng tin**, mục tiêu sử dụng và lịch sử phê duyệt.

### 1.2. Reference, monitoring và candidate khác nhau

| Khái niệm | Vai trò | Ví dụ |
|---|---|---|
| **Reference window** | Khoảng dữ liệu dùng xây phân bố chuẩn | Hai tuần đã chốt 05–18/10 |
| **Monitoring/current window** | Khoảng cần đánh giá với baseline đang hoạt động | Tuần 19–25/10 |
| **Candidate baseline window** | Khoảng đề xuất cho đường cơ sở mới; chưa được áp chính thức | Hai tuần 02–15/11 |
| **Shadow evaluation window** | Kiểm thử baseline đề xuất song song với baseline hiện hành | Tuần sau thay đổi kênh |
| **Holdout window** | Dữ liệu độc lập không dùng để xây candidate, dùng đánh giá tác động | Tuần 16–22/11 |
| **Quarantine/invalid window** | Khoảng có lỗi dữ liệu đã xác minh, không dùng làm reference | Tuần lỗi mapping 19/10 và 26/10 |

Một current window bị ALERT **không tự động** chuyển thành reference của kỳ sau. Nó chỉ trở thành ứng viên khi có **điều kiện và bằng chứng** thích hợp.

### 1.3. Drift gồm nhiều khái niệm

- **Data/distribution drift:** phân bố của dữ liệu đầu vào thay đổi, ví dụ phần trăm đơn theo kênh WEB/APP/STORE.
- **Covariate drift:** phân bố đặc trưng X thay đổi; chưa chắc quan hệ với nhãn hoặc mức độ đúng của hệ thống thay đổi.
- **Label/prior drift:** phân bố nhãn Y thay đổi; cần nhãn đã đủ độ trễ và có định nghĩa ổn định.
- **Concept drift:** quan hệ giữa đặc trưng và nhãn thay đổi; chỉ nhìn phân bố X **không đủ kết luận**.
- **Pipeline-induced drift:** thay đổi parser, mapping, dedupe, source coverage hoặc schema làm phân bố xuất bản thay đổi.
- **Business/seasonal drift:** thay đổi thật do mùa vụ, chiến dịch, nguồn/kênh mới, chính sách vận hành.

Trong DATA_QUALITY, một cảnh báo drift là **dấu hiệu cần phân tích nguyên nhân**, không phải mặc định chất lượng dữ liệu đã giảm. Độ đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và kịp thời phải được đo bằng **các quy tắc độc lập**.

## 2. Chọn phạm vi trước khi chọn số ngày

Một phép đo drift chỉ có nghĩa khi reference và current **so được với nhau**.

### 2.1. Cố định grain và population

Ví dụ đo **tỷ trọng số đơn PAID theo kênh**:

~~~text
Metric:
  PAID_ORDER_CHANNEL_SHARE

Grain nguồn:
  Một order_id đã thanh toán, khử trùng theo hợp đồng.

Phạm vi:
  Một thị trường, một loại đơn hàng, một bộ kênh
  WEB / APP / STORE được xác minh.

Time axis:
  event_at theo Asia/Ho_Chi_Minh.

Comparison unit:
  Một tuần ISO, thứ Hai đến hết Chủ nhật.

Quy tắc đếm:
  Mỗi order_id đóng góp đúng 1 kênh tại snapshot
  đã chốt; không nhân dòng do JOIN.

Population:
  Chỉ đơn thuộc scope, không thay đổi định nghĩa
  giữa reference và current mà không version hóa.
~~~

Nếu reference chỉ gồm WEB/APP nhưng current thêm STORE, **so sánh có thể phát hiện thay đổi tập danh mục**, nhưng việc quyết định “lỗi hay mở rộng hợp lệ” đòi kiểm tra mapping và source registry. Không âm thầm bỏ danh mục mới khỏi mẫu số.

### 2.2. Event time khác ingestion time

Một sự kiện phát sinh cuối Chủ nhật nhưng được nhận thứ Hai tuần sau phải thuộc **tuần phát sinh** nếu metric mô tả hành vi đặt đơn; nếu mục tiêu là **lưu lượng tiếp nhận**, mới dùng ingestion time.

Cần ghi:

- **event_at** và timezone dùng phân bucket;
- **ingested_at/available_at** để biết dữ liệu đã sẵn sàng vào lúc đánh giá hay chưa;
- **as_of/evaluated_at** khi tính drift;
- **finalized_at** và điều kiện cho FINAL;
- **source_snapshot_id** để cùng run có thể tái tạo.

Không dùng một snapshot đã được backfill nhiều tuần sau để giả lập việc detector “biết” dữ liệu đó vào thời điểm quá khứ. Đây là **rò rỉ thông tin tương lai qua availability time**.

### 2.3. Độ đầy đủ nguồn và phiên bản metric

Hai tuần mỗi tuần có 1.000 order_id trông đủ mẫu, nhưng nếu một tuần **thiếu một nguồn STORE** mà lại có nhiều WEB hơn, tỷ trọng có thể lệch do hệ thống, không do thị trường. Trước khi so cần:

1. Đối chiếu **expected source × expected date/partition** từ manifest độc lập.
2. Kiểm tra **late arrivals, expected watermark, duplicate order_id và rejected records**.
3. Kiểm tra **schema, quy tắc phân kênh, status PAID, phiên bản join/mapping** có đổi không.
4. Đảm bảo **cả hai cửa sổ đã FINAL hoặc dùng chế độ provisional riêng có baseline đồng tiến độ**.
5. Ghi các thay đổi scope/nguồn thành **metric version hoặc change log**.

**Một current window chưa đủ nguồn phải trả UNKNOWN_INCOMPLETE**, không nên công bố PASS chỉ vì tỷ lệ phân bố hiện có khớp baseline.

## 3. Các kiểu cửa sổ so sánh và trade-off

### 3.1. Fixed/frozen reference

Một baseline được lấy từ **một giai đoạn ổn định, đủ dữ liệu và phê duyệt**, giữ nguyên cho tới khi có một thay đổi version.

Ví dụ tuần W1+W2 là reference Bv1; W3, W4, W5 và W6 đều so với **cùng Bv1**.

**Ưu điểm:** dễ tái hiện, so sánh được theo thời gian, không để drift tự hòa vào chuẩn; thích hợp cho cảnh báo chất lượng và kiểm toán.

**Nhược điểm:** có thể trở nên lỗi thời sau thay đổi kinh doanh hợp lệ; cần quản trị cập nhật.

### 3.2. Rolling/trailing reference

Mỗi tuần current được so với các tuần trước, ví dụ **bốn tuần FINAL gần nhất**.

**Ưu điểm:** thích nghi với xu hướng thay đổi, không cần phê duyệt định kỳ cho mọi cập nhật nếu chính sách đã chứng minh an toàn.

**Rủi ro:** một lỗi mapping kéo dài có thể vào baseline và làm detector dần mất khả năng nhận biết. Nếu tuần W3/W4 bị lỗi và tự đưa vào reference W5, chuỗi có thể báo sai rằng W5 “khác thường” dù W5 phù hợp chính sách mới đã được phê duyệt.

Rolling reference chỉ phù hợp nếu có **quality gates, quarantine, exclusion rules, minimum trusted history và versioned snapshots**; “chạy trượt” không đồng nghĩa “tự động chấp nhận tất cả điểm mới”.

### 3.3. Expanding/reference tích lũy

Baseline cộng dồn từ thời điểm ban đầu tới trước current.

**Ưu điểm:** phương sai ước lượng có thể thấp hơn nhờ nhiều mẫu.

**Rủi ro:** quá phụ thuộc lịch sử cũ, phản ứng chậm với thay đổi hợp lệ; nếu dữ liệu cũ có lỗi sẽ làm bẩn reference rất lâu. Cần giữ nguồn/vai trò của từng cohort và chiến lược loại những khoảng không tương thích.

### 3.4. Seasonal/stratified reference

So thứ Hai tuần này với các thứ Hai trước, 09:00 với các 09:00 cùng loại, hoặc mùa khuyến mại với các mùa tương đương.

**Ưu điểm:** giảm cảnh báo giả do chu kỳ.

**Rủi ro:** chia quá nhiều nhóm làm sample nhỏ, gặp NULL/zero bins và tăng gánh nặng cập nhật. Cần lịch ngày lễ, cấu trúc segment và minimum sample riêng.

### 3.5. Tumbling, sliding, event-count và overlapping windows

| Kiểu | Ví dụ | Cần cảnh giác |
|---|---|---|
| **Tumbling** | Mỗi tuần thứ Hai–Chủ nhật, không chồng lấn | Trễ phát hiện nhưng dễ kiểm toán |
| **Sliding** | Cửa sổ bảy ngày cập nhật mỗi ngày | Các cửa sổ tương quan, alert liên tiếp có thể cùng một incident |
| **Event-count based** | Mỗi 10.000 giao dịch tạo một cửa sổ | Khoảng thời gian thực mỗi cửa sổ khác nhau; không phù hợp trực tiếp cho SLA |
| **Fixed historical** | So với tháng đã duyệt | Dễ stale nếu thị trường thay đổi |
| **Seasonal peers** | So với tám tuần cùng thứ | Cần đủ chu kỳ và tính đồng nhất |

Không so một **current window 2 ngày chưa chốt** với reference **7 ngày FINAL** mà không điều chỉnh cơ chế tạo mẫu.

### 3.6. Tiêu chí chọn độ dài cửa sổ

Không có công thức “mọi dữ liệu dùng bảy ngày”. Phải cân bằng:

- **Độ nhạy/độ trễ:** cửa sổ ngắn phát hiện nhanh nhưng nhiễu cao; dài ổn định hơn nhưng phát hiện chậm.
- **Cỡ mẫu thực:** tính số quan sát và số nhóm, không chỉ số ngày; một nguồn hiếm có thể cần nhiều tuần.
- **Mùa vụ:** nếu có chu kỳ tuần, nên có nhiều chu kỳ tương ứng.
- **Thay đổi quy trình:** reference không được pha trộn hai quy tắc metric không tương thích.
- **Tự tương quan:** giao dịch hoặc các bucket liên tiếp có thể không độc lập; 10.000 events không tự nghĩa có 10.000 quan sát độc lập.
- **Cơ chế trễ:** cửa sổ phải đủ mature để so công bằng.
- **Chi phí false alarm:** threshold, minimum effect size, nghiệp vụ rủi ro cao.
- **Sự đại diện:** reference phải cùng quần thể hợp lý với consumer, không chỉ dễ lấy.

Một thiết kế thực tế có thể dùng **tumbling week** làm đơn vị phát hành, cùng **seasonal hourly dashboard** cho phát hiện nhanh, nhưng cần ghi **metric_id và rule_version riêng**.

## 4. Đo mức khác biệt phân bố

### 4.1. Total Variation Distance (TVD)

Cho hai phân bố danh mục cùng tập nhãn \(C\), \(p_i\) là tỷ lệ category i của baseline và \(q_i\) là tỷ lệ category i của current:

\[
TVD(p,q)=\frac12\sum_{i\in C}|p_i-q_i|
\]

Với vector xác suất không âm và tổng bằng 1, **0 ≤ TVD ≤ 1**:

- **0:** hai phân bố có tỷ trọng danh mục giống nhau.
- **0,10:** tổng dịch chuyển tuyệt đối tính một chiều là 10 điểm phần trăm.
- **1:** hai phân bố không có category chung mang khối lượng xác suất.

TVD **không đo số bản ghi, độ chính xác nguồn hay tính nhân quả**. Nếu current có thiếu dữ liệu nhưng những bản ghi còn lại vẫn đúng tỷ trọng, TVD có thể bằng 0.

Ưu điểm: dễ giải thích, không phải chia cho tỷ lệ từng category, có thể dùng khi một category bằng 0 nếu xây **tập nhãn hợp** và điền xác suất 0 rõ ràng.

### 4.2. Population Stability Index (PSI)

Một định nghĩa PSI thường dùng:

\[
PSI(p,q)=\sum_i (q_i-p_i)\ln\frac{q_i}{p_i}
\]

Đây là một thước đo chênh lệch phân bố **đối xứng về mặt trao đổi p và q** khi các tỷ lệ dương, nhưng vẫn phụ thuộc **binning/nhóm**, cỡ mẫu và chính sách xử lý zero.

Với **p_i=0 hoặc q_i=0**, công thức log không xác định ở dạng trực tiếp. Không tự thay bằng epsilon rồi so PSI với một ngưỡng bất biến cho mọi dữ liệu: cần **quy tắc smoothing công bố trước, đánh dấu new category, bảo toàn tổng tỷ lệ và ghi version**.

Một số tài liệu thực hành dùng mốc PSI 0,1 hoặc 0,2, nhưng đó **không phải chuẩn phổ quát**. Mốc hành động phải được thử với đặc tính nguồn, cỡ mẫu, false alarms và hậu quả nghiệp vụ.

### 4.3. Các thước đo khác và giới hạn

| Dữ liệu/bài toán | Thước đo gợi ý | Điều cần lưu ý |
|---|---|---|
| Danh mục kênh/trạng thái | TVD, PSI, Jensen–Shannon | Cần xử lý new/unknown category |
| Numeric continuous | Quantile drift, KS statistic, Wasserstein | Sample size, units, binning, phạm vi |
| Có nhãn trễ | Label distribution, precision/recall by cohort | Không dùng nhãn chưa trưởng thành |
| Dữ liệu chuỗi giờ/ngày | Seasonal residual, median/MAD, change point | Tránh so khác giờ/ngày |
| Missing/source coverage | Completeness, freshness, heartbeat | Không thay bằng drift score |
| Schema/category mapping | Validity, consistency, mapping audit | Không coi thay đổi schema là nhu cầu thật |

**KS test** cho numeric có thể rất nhạy khi cỡ mẫu lớn, ngay cả khi khác biệt nhỏ về nghiệp vụ. Do đó nên báo đồng thời **effect size, confidence/uncertainty và mức ảnh hưởng**, không chỉ p-value.

### 4.4. Đọc drift theo từng category

Chỉ số tổng TVD/PSI cần đi kèm:

- Số lượng và tỷ trọng **mỗi category** trong reference/current.
- Độ thay đổi theo **điểm phần trăm**: \(100(q_i-p_i)\).
- Danh mục **mới, biến mất, UNKNOWN/OTHER**.
- Sample size, coverage, rejected records, dữ liệu chậm.
- Version mapping và những nguồn đóng góp biến động.

Hai cửa sổ có cùng TVD = 0,20 nhưng một do APP tăng hợp lệ, một do WEB bị phân loại sai; nguyên nhân và hành động hoàn toàn khác.

## 5. Ví dụ xuyên suốt: phân bố kênh đơn hàng theo tám tuần

### 5.1. Tập dữ liệu giả lập và chứng cứ nghiệp vụ

Giả định một thị trường có ba kênh **WEB, APP, STORE**. Mỗi tuần hoàn chỉnh trong W1–W7 có **1.000 đơn PAID đã khử trùng**. W8 là dữ liệu **chưa FINAL**, có 600 đơn nhận được và mới đủ 6/7 phân vùng ngày tại thời điểm đánh giá.

| Tuần | Tuần bắt đầu | WEB | APP | STORE | Tổng | Trạng thái và bằng chứng minh họa |
|---|---|---:|---:|---:|---:|---|
| **W1** | 05/10/2026 | 600 | 300 | 100 | 1.000 | FINAL, reference Bv1 |
| **W2** | 12/10/2026 | 600 | 300 | 100 | 1.000 | FINAL, reference Bv1 |
| **W3** | 19/10/2026 | 400 | 450 | 150 | 1.000 | FINAL, drift; **giả định sau điều tra có lỗi mapping** |
| **W4** | 26/10/2026 | 200 | 600 | 200 | 1.000 | FINAL, drift mạnh; **giả định đã xác minh cùng lỗi** |
| **W5** | 02/11/2026 | 500 | 400 | 100 | 1.000 | FINAL, thay đổi tỷ trọng **được owner xác minh hợp lệ** |
| **W6** | 09/11/2026 | 500 | 400 | 100 | 1.000 | FINAL, cửa sổ ứng viên được kiểm định |
| **W7** | 16/11/2026 | 500 | 400 | 100 | 1.000 | FINAL, kiểm tra sau kích hoạt Bv2 |
| **W8** | 23/11/2026 | 300 | 240 | 60 | 600 | **PROVISIONAL**, chỉ có 6/7 ngày cần có |

**Hai giả định khác nhau:** (a) số liệu W3/W4 *đã được xác minh có lỗi mapping* sau quá trình điều tra; bản thân TVD không chứng minh điều đó. (b) W5/W6 là **mẫu hợp lệ sau một thay đổi nghiệp vụ được phê duyệt**, không phải dữ liệu mới luôn mặc nhiên tốt. Trong hệ thống thật cần chứng cứ từ source ledger, version mapping, coverage và người sở hữu.

W8 có tỷ trọng 50/40/10 giống Bv2, nhưng vì thiếu dữ liệu và chưa FINAL nên **không được kết luận PASS** từ tỷ trọng hiện có.

### 5.2. Đường cơ sở Bv1

Chọn **W1 + W2**, hai tuần FINAL, cùng metric version, không có incident đã biết, được phê duyệt làm reference. Tổng **2.000** đơn:

~~~text
Bv1:
WEB   = 1200 / 2000 = 0.60
APP   =  600 / 2000 = 0.30
STORE =  200 / 2000 = 0.10

Tổng xác suất = 1.00
~~~

Vì hai tuần có cùng 1.000 đơn, việc pool counts và lấy trung bình tỷ lệ từng tuần cho kết quả giống nhau. Nếu các tuần có volume rất khác, **pooling counts** cho trọng số theo event volume; **equal-week weighting** là một metric khác cần định nghĩa riêng.

### 5.3. So W3 và W4 với cùng Bv1

W3: \(q=(0,40;0,45;0,15)\).

\[
TVD(Bv1,W3)=\frac{|0.40-0.60|+|0.45-0.30|+|0.15-0.10|}{2}
=\frac{0.20+0.15+0.05}{2}=\mathbf{0.20}
\]

W4: \(q=(0,20;0,60;0,20)\).

\[
TVD(Bv1,W4)=\frac{0.40+0.30+0.10}{2}=\mathbf{0.40}
\]

Nếu chính sách minh họa là **cảnh báo khi TVD ≥ 0,15** và cửa sổ đạt quality gate, cả W3 và W4 nhận **DRIFT_ALERT**.

Tách category:

| Category | Bv1 | W3 | Chênh W3 | W4 | Chênh W4 |
|---|---:|---:|---:|---:|---:|
| WEB | 60% | 40% | **−20 pp** | 20% | **−40 pp** |
| APP | 30% | 45% | **+15 pp** | 60% | **+30 pp** |
| STORE | 10% | 15% | **+5 pp** | 20% | **+10 pp** |

**pp** là điểm phần trăm; không nhầm thay đổi 20 điểm phần trăm với thay đổi 20% tương đối.

### 5.4. So W5/W6 với Bv1

W5 và W6 đều có \(q=(0,50;0,40;0,10)\).

\[
TVD(Bv1,W5)=TVD(Bv1,W6)
=\frac{0.10+0.10+0}{2}=\mathbf{0.10}
\]

Với ngưỡng **0,15**, chúng nhận **PASS_DRIFT** so Bv1 nếu các gate khác đạt. Tuy nhiên **PASS_DRIFT không tự phê duyệt việc đổi baseline**. Đề xuất Bv2 vẫn cần lý do nghiệp vụ, baseline candidate có sample đại diện, review và xác nhận.

### 5.5. Đường cơ sở mới Bv2 và W7 holdout

Khi W5 và W6 đã FINAL, đủ nguồn, được xác minh phù hợp định nghĩa mới và qua phê duyệt:

~~~text
Bv2 từ W5 + W6 (2.000 đơn):
WEB   = 1000 / 2000 = 0.50
APP   =  800 / 2000 = 0.40
STORE =  200 / 2000 = 0.10
~~~

Đường cơ sở Bv2 **chỉ có hiệu lực từ tuần W7 (16/11/2026)**; không ghi đè kết quả W3–W6 đã phát hành với Bv1.

W7 có cùng tỷ trọng 50/40/10:

\[
TVD(Bv2,W7)=\mathbf{0.00}
\]

Đây là một **holdout minh họa sau kích hoạt**. Một tuần W7 ổn định **không chứng minh** baseline Bv2 đúng trên mọi mùa vụ hoặc mọi thị trường. Trong production cần nhiều cohort, nhóm ngữ cảnh và thời gian theo dõi đủ dài hơn.

### 5.6. W8 có tỷ trọng giống Bv2 nhưng chưa được đánh giá

W8 đang có WEB=300, APP=240, STORE=60, tổng 600 nên tỷ trọng quan sát vẫn **50/40/10**; TVD thô với Bv2 sẽ là 0.

Nhưng ở thời điểm chốt bài toán, **mới có 6/7 ngày kỳ vọng** và **is_final=false**. Chính sách phải trả:

~~~text
W8:
raw_tvd_candidate = 0.00
quality_gate      = UNKNOWN_INCOMPLETE
published_verdict = UNKNOWN_INCOMPLETE
approved_for_baseline = NO
~~~

Không biến TVD=0 thành PASS khi dữ liệu chưa hoàn chỉnh. Ngày còn thiếu có thể mang tỷ trọng kênh khác rất nhiều.

### 5.7. Tóm tắt kỳ vọng và thời điểm áp dụng

| Tuần | Baseline active | TVD | Gate | Verdict được công bố |
|---|---|---:|---|---|
| W1, W2 | Chưa active; đang xây Bv1 | — | FINAL | **REFERENCE_BUILD** |
| W3 | **Bv1** | **0,20** | PASS | **DRIFT_ALERT** |
| W4 | **Bv1** | **0,40** | PASS | **DRIFT_ALERT** |
| W5 | **Bv1** | **0,10** | PASS | **PASS_DRIFT**, đồng thời có thể là Bv2 candidate |
| W6 | **Bv1** | **0,10** | PASS | **PASS_DRIFT**, đồng thời có thể là Bv2 candidate |
| W7 | **Bv2** | **0,00** | PASS | **PASS_DRIFT** |
| W8 | **Bv2** | **0,00** (tạm) | FAIL maturity/coverage | **UNKNOWN_INCOMPLETE** |

Cần **hai chuỗi metric** để xem thay đổi tương đối với baseline nào: drift so Bv1 và drift so Bv2 không phải cùng một đối tượng tham chiếu. Nếu so sánh xu hướng xuyên version, nên lưu cả **shadow scores** và chú thích điểm kích hoạt.

## 6. Vì sao không cho baseline tự học mọi tuần mới?

### 6.1. Baseline poisoning qua cửa sổ lỗi

Nếu chọn baseline rolling bằng W3+W4 mà **không qua quality gate**, ta có:

~~~text
W3: WEB 0.40, APP 0.45, STORE 0.15
W4: WEB 0.20, APP 0.60, STORE 0.20

Baseline sai từ W3+W4:
WEB   = 0.30
APP   = 0.525
STORE = 0.175
~~~

So W5 hợp lệ \(q=(0,50;0,40;0,10)\) với baseline đã nhiễm lỗi:

\[
TVD=\frac{|0.50-0.30|+|0.40-0.525|+|0.10-0.175|}{2}
=\frac{0.20+0.125+0.075}{2}=\mathbf{0.20}
\]

Với ngưỡng 0,15, W5 bị cảnh báo so baseline lỗi dù W5 là giai đoạn kinh doanh hợp lệ theo giả định. Ngược lại, một lỗi kéo dài cùng tỷ trọng với baseline mới bị nhiễm có thể **không còn bị phát hiện**.

### 6.2. Đường cơ sở quá cũ cũng gây nhiễu

Nếu định nghĩa metric hoặc cơ cấu kinh doanh thay đổi hợp lệ, giữ reference cố định mãi có thể sinh cảnh báo kéo dài. Giải pháp không phải tự động chấp nhận mọi cửa sổ mới mà là:

1. Thu thập **bằng chứng thay đổi hợp lệ**.
2. Đóng băng baseline cũ.
3. Tạo **candidate baseline** từ các cohort đủ điều kiện.
4. Đánh giá candidate trên **holdout/shadow data**.
5. Phê duyệt phiên bản mới và ghi **effective_from**.
6. Tiếp tục giám sát **các chỉ số độc lập**, gồm completeness, accuracy, uniqueness và freshness.
7. Có khả năng rollback nếu phát hiện lỗi sau kích hoạt.

Trong bộ dữ liệu này, **hai tuần candidate** được chọn cho phép tính minh họa, **không nên mặc định chỉ cần hai tuần trong production**. Tập đủ điều kiện, độ dài và seasonal representation phải được owner phê duyệt theo rủi ro và cỡ mẫu.


## 7. Thực hành PostgreSQL: baseline có phiên bản và kiểm soát cập nhật

Các truy vấn dưới đây dành cho **PostgreSQL 15+**, chỉ dùng bảng và view tạm để không tác động production. Chúng đo phân bố danh mục **WEB/APP/STORE** trên các tuần, không dùng giá trị nhãn nghiệp vụ để tự quyết định đúng/sai.

### 7.1. Bảng dữ liệu tuần và kiểm tra domain

~~~sql
CREATE TEMP TABLE weekly_channel_counts (
    week_start  date NOT NULL,
    channel     text NOT NULL CHECK (
        channel IN ('WEB', 'APP', 'STORE')
    ),
    paid_orders integer NOT NULL CHECK (paid_orders >= 0),
    PRIMARY KEY (week_start, channel)
);

INSERT INTO weekly_channel_counts
    (week_start, channel, paid_orders)
VALUES
    (DATE '2026-10-05', 'WEB',   600),
    (DATE '2026-10-05', 'APP',   300),
    (DATE '2026-10-05', 'STORE', 100),
    (DATE '2026-10-12', 'WEB',   600),
    (DATE '2026-10-12', 'APP',   300),
    (DATE '2026-10-12', 'STORE', 100),

    (DATE '2026-10-19', 'WEB',   400),
    (DATE '2026-10-19', 'APP',   450),
    (DATE '2026-10-19', 'STORE', 150),
    (DATE '2026-10-26', 'WEB',   200),
    (DATE '2026-10-26', 'APP',   600),
    (DATE '2026-10-26', 'STORE', 200),

    (DATE '2026-11-02', 'WEB',   500),
    (DATE '2026-11-02', 'APP',   400),
    (DATE '2026-11-02', 'STORE', 100),
    (DATE '2026-11-09', 'WEB',   500),
    (DATE '2026-11-09', 'APP',   400),
    (DATE '2026-11-09', 'STORE', 100),

    (DATE '2026-11-16', 'WEB',   500),
    (DATE '2026-11-16', 'APP',   400),
    (DATE '2026-11-16', 'STORE', 100),
    (DATE '2026-11-23', 'WEB',   300),
    (DATE '2026-11-23', 'APP',   240),
    (DATE '2026-11-23', 'STORE',  60);
~~~

Ở đây **PRIMARY KEY(week_start, channel)** giả định đã có đúng một tổng hợp cho mỗi tuần và kênh. Nếu staging cho phép nhiều revision, phải xác định **bản hiệu lực** trước khi gộp, không lấy MAX/MIN tùy tiện.

Khi kênh mới xuất hiện, CHECK ở bảng đã chuẩn hóa giúp phát hiện **NEW_CATEGORY** ngay từ bước nhận. Production cần một quy trình mapping/danh mục có version; **không âm thầm loại kênh mới** khỏi mẫu số và không tự đổi nó thành STORE.

### 7.2. Tách quality gate khỏi con số phân bố

~~~sql
CREATE TEMP TABLE weekly_quality_gate (
    week_start   date PRIMARY KEY,
    expected_days integer NOT NULL CHECK (expected_days > 0),
    observed_days integer NOT NULL CHECK (
        observed_days >= 0 AND observed_days <= expected_days
    ),
    is_final     boolean NOT NULL,
    evidence_state text NOT NULL
);

INSERT INTO weekly_quality_gate
    (week_start, expected_days, observed_days,
     is_final, evidence_state)
VALUES
    (DATE '2026-10-05', 7, 7, true,  'REFERENCE_V1_APPROVED'),
    (DATE '2026-10-12', 7, 7, true,  'REFERENCE_V1_APPROVED'),
    (DATE '2026-10-19', 7, 7, true,  'MAPPING_DEFECT_CONFIRMED'),
    (DATE '2026-10-26', 7, 7, true,  'MAPPING_DEFECT_CONFIRMED'),
    (DATE '2026-11-02', 7, 7, true,  'REFERENCE_V2_APPROVED'),
    (DATE '2026-11-09', 7, 7, true,  'REFERENCE_V2_APPROVED'),
    (DATE '2026-11-16', 7, 7, true,  'MONITOR'),
    (DATE '2026-11-23', 7, 6, false, 'PENDING_RECONCILIATION');
~~~

**Lưu ý quan trọng:** observed_days=7 không tự có nghĩa dữ liệu đầy đủ. Bộ minh họa dùng nó như một gate đã được nguồn ngoài xác minh. Trong hệ thống thật phải đo thêm **expected/observed source partitions, watermark, record-count reconciliation, mapping validity và duplicate rate**, vì một ngày có dòng vẫn có thể mất một kênh hoặc nhiều sự kiện.

W3/W4 là ví dụ **khác nguyên nhân đã xác minh**: dữ liệu có đủ ngày và FINAL nhưng **mã kênh bị mapping sai**. Do đó chúng vẫn có thể được chấm drift để hỗ trợ điều tra, song **không được dùng làm reference**.

### 7.3. Tạo sổ baseline và thành viên nguồn

~~~sql
CREATE TEMP TABLE baseline_versions (
    baseline_version text PRIMARY KEY,
    effective_from date NOT NULL UNIQUE,
    approved_at timestamptz NOT NULL,
    approved_by text NOT NULL,
    change_reason text NOT NULL
);

INSERT INTO baseline_versions VALUES
(
    'Bv1',
    DATE '2026-10-19',
    TIMESTAMPTZ '2026-10-18 16:00:00+07',
    'data-owner',
    'Reference ổn định từ W1/W2'
),
(
    'Bv2',
    DATE '2026-11-16',
    TIMESTAMPTZ '2026-11-15 16:00:00+07',
    'data-owner',
    'Thay đổi cơ cấu kênh hợp lệ, W5/W6 đã duyệt'
);

CREATE TEMP TABLE baseline_members (
    baseline_version text NOT NULL REFERENCES
        baseline_versions(baseline_version),
    week_start date NOT NULL REFERENCES
        weekly_quality_gate(week_start),
    PRIMARY KEY (baseline_version, week_start)
);

INSERT INTO baseline_members VALUES
    ('Bv1', DATE '2026-10-05'),
    ('Bv1', DATE '2026-10-12'),
    ('Bv2', DATE '2026-11-02'),
    ('Bv2', DATE '2026-11-09');
~~~

**Các dòng baseline_members thể hiện quyết định đã được owner phê duyệt**, không phải kết quả tự động sinh bằng cách lấy hai tuần có tỷ lệ gần nhau nhất.

**Bv1** có hiệu lực từ W3 (19/10) sau khi W2 kết thúc. **Bv2** có hiệu lực từ W7 (16/11) sau khi W6 kết thúc, đã duyệt 15/11. Các đánh giá W3–W6 vẫn phải truy ra **Bv1**.

### 7.4. Kiểm tra không có reference vi phạm gate

~~~sql
SELECT
    m.baseline_version,
    m.week_start,
    q.observed_days,
    q.expected_days,
    q.is_final,
    q.evidence_state
FROM baseline_members AS m
JOIN weekly_quality_gate AS q
  ON q.week_start = m.week_start
WHERE q.is_final IS NOT TRUE
   OR q.observed_days <> q.expected_days
   OR (
       m.baseline_version = 'Bv1'
       AND q.evidence_state <> 'REFERENCE_V1_APPROVED'
   )
   OR (
       m.baseline_version = 'Bv2'
       AND q.evidence_state <> 'REFERENCE_V2_APPROVED'
   );
~~~

Kỳ vọng **0 dòng**. Truy vấn chỉ kiểm tra **những gate đã mô hình hóa** trong ví dụ. Thực tế còn cần baseline approval ID, quyền owner, nguồn thẩm quyền, mức độ đại diện, schema/metric version, kiểm tra seasonality, sample size và việc không có incident chưa xử lý.

**W3 và W4 không được tự chọn làm reference** vì đã có bằng chứng mapping defect dù chúng có đủ 1.000 order và đủ bảy ngày.

### 7.5. Tính tỷ trọng phân bố theo tuần

~~~sql
CREATE TEMP VIEW weekly_channel_share AS
SELECT
    week_start,
    channel,
    paid_orders,
    sum(paid_orders) OVER (
        PARTITION BY week_start
    ) AS total_orders,
    paid_orders::numeric / nullif(
        sum(paid_orders) OVER (PARTITION BY week_start), 0
    ) AS channel_share
FROM weekly_channel_counts;
~~~

Kiểm tra mỗi tuần có đúng **ba kênh** theo contract và tỷ trọng có tổng bằng 1:

~~~sql
SELECT
    week_start,
    count(*) AS channel_count,
    sum(paid_orders) AS total_orders,
    round(sum(channel_share), 5) AS sum_share
FROM weekly_channel_share
GROUP BY week_start
ORDER BY week_start;
~~~

Kỳ vọng W1–W7 mỗi tuần 3 kênh, total_orders=1000, sum_share=1; W8 cũng ba kênh nhưng total_orders=600 và **không FINAL**. Việc có đủ ba channel rows **không thay thế** gate dữ liệu nguồn.

### 7.6. Tạo phân bố reference cho từng phiên bản

~~~sql
CREATE TEMP VIEW baseline_channel_share AS
WITH by_category AS (
    SELECT
        m.baseline_version,
        w.channel,
        sum(w.paid_orders)::numeric AS reference_orders
    FROM baseline_members AS m
    JOIN weekly_channel_counts AS w
      ON w.week_start = m.week_start
    GROUP BY m.baseline_version, w.channel
)
SELECT
    baseline_version,
    channel,
    reference_orders,
    sum(reference_orders) OVER (
        PARTITION BY baseline_version
    ) AS total_reference_orders,
    reference_orders / nullif(
        sum(reference_orders) OVER (
            PARTITION BY baseline_version
        ), 0
    ) AS reference_share
FROM by_category;
~~~

~~~sql
SELECT
    baseline_version,
    channel,
    reference_orders,
    total_reference_orders,
    round(reference_share, 4) AS reference_share
FROM baseline_channel_share
ORDER BY baseline_version, channel;
~~~

Kỳ vọng:

| Baseline | WEB | APP | STORE | Tổng |
|---|---:|---:|---:|---:|
| **Bv1** | 0,60 | 0,30 | 0,10 | 2.000 đơn |
| **Bv2** | 0,50 | 0,40 | 0,10 | 2.000 đơn |

Công thức là **pool counts** từ các thành viên approved. Trong hệ thống nguồn có những tuần volume rất khác nhau, một tuần lớn sẽ có trọng số lớn hơn. Nếu mục tiêu là cho **mỗi tuần trọng số như nhau**, cần một metric contract và SQL tính khác.

### 7.7. Chọn baseline theo ngày hiệu lực, không nhìn tương lai

Một baseline chỉ active nếu **effective_from ≤ ngày bắt đầu current window** và **approved_at ≤ đầu current window** theo timezone nghiệp vụ.

~~~sql
CREATE TEMP VIEW weekly_active_reference AS
SELECT
    q.week_start,
    q.expected_days,
    q.observed_days,
    q.is_final,
    q.evidence_state,
    b.baseline_version
FROM weekly_quality_gate AS q
LEFT JOIN LATERAL (
    SELECT v.baseline_version
    FROM baseline_versions AS v
    WHERE v.effective_from <= q.week_start
      AND v.approved_at <=
          (q.week_start::timestamp AT TIME ZONE
             'Asia/Ho_Chi_Minh')
    ORDER BY v.effective_from DESC
    LIMIT 1
) AS b ON TRUE;
~~~

Kỳ vọng:

~~~text
W1 -> NULL (chưa active, build reference)
W2 -> NULL (chưa active, build reference)
W3 -> Bv1
W4 -> Bv1
W5 -> Bv1
W6 -> Bv1
W7 -> Bv2
W8 -> Bv2
~~~

**Không đánh giá W3 bằng Bv2**: Bv2 chỉ được phê duyệt nhiều tuần sau W3. Phép chấm lại lịch sử theo Bv2 có thể dùng cho phân tích hồi cứu nhưng phải là **shadow/research run** khác, không ghi đè quyết định đã công bố.

### 7.8. Tính TVD, PSI và trạng thái gate

Trong bộ mẫu, cả baseline và current đều có đúng ba channel cố định, tỷ lệ dương. Vì vậy phép JOIN theo channel và log của PSI là hợp lệ. **Production có danh mục mới hoặc tần suất 0 phải dùng union category và chính sách PSI zero-bin riêng**.

~~~sql
CREATE TEMP VIEW weekly_drift_scores AS
WITH point_differences AS (
    SELECT
        a.week_start,
        a.baseline_version,
        w.channel,
        w.channel_share AS current_share,
        b.reference_share AS baseline_share,
        abs(w.channel_share - b.reference_share)
            AS absolute_difference,
        (w.channel_share - b.reference_share)
            * ln(w.channel_share / b.reference_share)
            AS psi_component
    FROM weekly_active_reference AS a
    JOIN weekly_channel_share AS w
      ON w.week_start = a.week_start
    JOIN baseline_channel_share AS b
      ON b.baseline_version = a.baseline_version
     AND b.channel = w.channel
),
group_scores AS (
    SELECT
        week_start,
        baseline_version,
        count(*) AS compared_categories,
        sum(absolute_difference) / 2.0 AS tvd,
        sum(psi_component) AS psi
    FROM point_differences
    GROUP BY week_start, baseline_version
)
SELECT
    a.week_start,
    a.baseline_version,
    a.expected_days,
    a.observed_days,
    a.is_final,
    a.evidence_state,
    s.compared_categories,
    s.tvd,
    s.psi,
    CASE
        WHEN a.baseline_version IS NULL
            THEN 'REFERENCE_BUILD'
        WHEN a.is_final IS NOT TRUE
          OR a.observed_days < a.expected_days
            THEN 'UNKNOWN_INCOMPLETE'
        WHEN s.tvd IS NULL
          OR s.compared_categories <> 3
            THEN 'UNKNOWN_BASELINE'
        WHEN s.tvd >= 0.15
            THEN 'DRIFT_ALERT'
        ELSE 'PASS_DRIFT'
    END AS drift_verdict
FROM weekly_active_reference AS a
LEFT JOIN group_scores AS s
  ON s.week_start = a.week_start
 AND s.baseline_version = a.baseline_version;
~~~

Điểm **s.tvd** của W8 vẫn có thể tính bằng số đã nhận, nhưng **drift_verdict phải UNKNOWN_INCOMPLETE** do quality gate được xét **trước ngưỡng**. Không phát PASS hay ALERT cuối cùng từ dữ liệu chưa chốt.

Lưu ý kiểm thử cho code thực: điều kiện **compared_categories <> 3** dựa vào contract đúng ba kênh của ví dụ. Nếu thay danh mục, phải thay metric version và sử dụng **tập nhãn hợp**; không bỏ category mới bằng JOIN rồi cho TVD thấp giả.

~~~sql
SELECT
    week_start,
    baseline_version,
    observed_days,
    expected_days,
    is_final,
    round(tvd, 4) AS tvd,
    round(psi, 4) AS psi,
    drift_verdict
FROM weekly_drift_scores
ORDER BY week_start;
~~~

Kết quả TVD và verdict:

| Tuần | Baseline | TVD | Verdict |
|---|---|---:|---|
| W1 | NULL | N/A | REFERENCE_BUILD |
| W2 | NULL | N/A | REFERENCE_BUILD |
| W3 | Bv1 | 0,2000 | DRIFT_ALERT |
| W4 | Bv1 | 0,4000 | DRIFT_ALERT |
| W5 | Bv1 | 0,1000 | PASS_DRIFT |
| W6 | Bv1 | 0,1000 | PASS_DRIFT |
| W7 | Bv2 | 0,0000 | PASS_DRIFT |
| W8 | Bv2 | 0,0000 tạm tính | UNKNOWN_INCOMPLETE |

PSI trong bộ mẫu, làm tròn xấp xỉ:

~~~text
W3 vs Bv1: PSI ≈ 0.1622
W4 vs Bv1: PSI ≈ 0.7167
W5 vs Bv1: PSI ≈ 0.0470
W6 vs Bv1: PSI ≈ 0.0470
W7 vs Bv2: PSI = 0
W8 vs Bv2: PSI = 0 tạm tính; KHÔNG đủ điều kiện PASS
~~~

PSI được hiển thị để diễn giải mức khác biệt. **TVD ≥ 0,15** là threshold của **rule minh họa**, không phải một chuẩn pháp lý hay thống kê áp dụng toàn ngành.

### 7.9. Drill-down theo category để tìm nguyên nhân

~~~sql
SELECT
    a.week_start,
    a.baseline_version,
    w.channel,
    w.paid_orders,
    round(w.channel_share * 100, 2)
        AS current_share_pct,
    round(b.reference_share * 100, 2)
        AS reference_share_pct,
    round(
        (w.channel_share - b.reference_share) * 100,
        2
    ) AS delta_percentage_points
FROM weekly_active_reference AS a
JOIN weekly_channel_share AS w
  ON w.week_start = a.week_start
JOIN baseline_channel_share AS b
  ON b.baseline_version = a.baseline_version
 AND b.channel = w.channel
WHERE a.week_start IN (
    DATE '2026-10-19',
    DATE '2026-10-26',
    DATE '2026-11-16'
)
ORDER BY a.week_start, w.channel;
~~~

Thấy W3 WEB −20 điểm phần trăm, APP +15; W4 WEB −40, APP +30. Các số này giúp **điều tra mapping và business events**, không chứng minh nguyên nhân nếu thiếu evidence.

### 7.10. Kiểm soát đồng nhất dữ liệu và ngăn baseline bị nhiễm

Các kiểm tra độc lập nên chạy trước khi phê duyệt candidate:

~~~sql
-- Tìm những tuần chưa đủ 7 ngày hoặc chưa FINAL.
SELECT
    week_start,
    expected_days,
    observed_days,
    is_final,
    evidence_state
FROM weekly_quality_gate
WHERE observed_days < expected_days
   OR is_final IS NOT TRUE
ORDER BY week_start;
~~~

Kỳ vọng chỉ W8. Để tìm những tuần **đã xác minh bị lỗi mapping**:

~~~sql
SELECT week_start, evidence_state
FROM weekly_quality_gate
WHERE evidence_state = 'MAPPING_DEFECT_CONFIRMED'
ORDER BY week_start;
~~~

Kỳ vọng W3/W4. Đây là lý do chúng **không thuộc baseline_members**, dù kết quả drift vẫn được tính và ghi lịch sử.

Một tổ chức không nên dùng một người vừa tạo candidate vừa tự duyệt nó nếu hợp đồng yêu cầu **segregation of duties**. Trong production nên có approval ID, check audit, quyền sửa baseline và kiểm toán trạng thái.

## 8. Quy trình cập nhật baseline có kiểm soát

### 8.1. Chu trình phiên bản

~~~mermaid
flowchart TD
    A["Baseline active và đã freeze"] --> B["Giám sát current windows"]
    B --> C{"Có drift hoặc business change?"}
    C -->|Không| B
    C -->|Có| D["Điều tra cause và phân loại"]
    D --> E{"Data defect, incomplete hay thay đổi hợp lệ?"}
    E -->|Defect / incomplete| F["Quarantine, sửa nguồn, giữ baseline cũ"]
    F --> B
    E -->|Hợp lệ đã xác minh| G["Đề xuất candidate baseline"]
    G --> H["Quality gates + đủ mẫu + đại diện mùa vụ"]
    H --> I{"Đạt gate?"}
    I -->|Không| F
    I -->|Có| J["Shadow / backtest / holdout"]
    J --> K["Review và approval có audit"]
    K --> L{"Được phê duyệt?"}
    L -->|Không| A
    L -->|Có| M["Kích hoạt version mới từ effective_from"]
    M --> N["Dual-monitor / canary / rollback plan"]
    N --> B
~~~

Mỗi quyết định phải có nguồn chứng cứ: **metric definition, source snapshot, validator, data owner, approval ID, hiệu lực, lý do, kết quả backtest và kế hoạch rollback**.

### 8.2. Cổng 1 — Chất lượng cửa sổ candidate

Một cửa sổ chỉ đủ tư cách candidate khi:

1. **FINAL**, quá cutoff hợp lệ, đối soát đủ các nguồn kỳ vọng.
2. Không có incident **confirmed data defect** chưa xử lý trong chính kỳ đó.
3. Không có schema/mapping/version thay đổi chưa được ghi nhận.
4. Không bị duplicate/replay làm tăng sai sample counts.
5. Có minimum sample size và đủ category coverage theo hợp đồng.
6. Có **lý do nghiệp vụ** khi distribution thật sự thay đổi.
7. Không dùng tương lai để phê duyệt một baseline trong quá khứ.
8. Có raw/snapshot và quyền truy cập để tái hiện.

Một tuần không phát alert **không mặc nhiên đủ chất lượng**. Ngược lại, một tuần drift lớn nhưng đã chứng minh **thay đổi hợp lệ** có thể là candidate sau khi đáp ứng gate và được phê duyệt.

### 8.3. Cổng 2 — Độ đại diện và tránh học theo incident

Nếu reference gồm hai tuần cùng mẫu và mỗi tuần đủ 1.000 đơn, phép tính được minh họa dễ dàng. Nhưng production phải hỏi:

- Có cần **8–12 tuần** để bao phủ mùa vụ? Đây là gợi ý thiết kế, **không phải số chuẩn áp cho mọi nguồn**.
- Có đủ ngày lễ, ngày cao điểm, cuối tuần, chiến dịch không?
- Có phân khúc nhỏ mà 1.000 đơn tổng hợp vẫn không đủ mẫu không?
- Các điểm trong cùng một khách hàng/sự kiện có phụ thuộc lẫn nhau không?
- Cần confidence intervals hoặc bootstrap theo **ngày/nhóm độc lập** không?
- Những cohort mới có bị ảnh hưởng bởi lỗi chưa adjudicate không?

Bài dùng 2 tuần chỉ để thấy rõ phiên bản hóa; **không nên triển khai một gate production chỉ vì bài có 2.000 sự kiện**.

### 8.4. Cổng 3 — Shadow, holdout và kiểm thử hồi quy

Trước khi kích hoạt Bv2:

- Chạy Bv1 và Bv2 **song song** trên những holdout windows được giữ tách biệt với tập xây baseline.
- So các metric **false alert, missed defect, coverage, drift severity và source segments**.
- Kiểm tra những lỗi W3/W4: liệu Bv2 có vô tình coi lỗi đã xác minh là bình thường không?
- Phân tích hậu quả với consumer, phát hiện khác biệt giữa nhóm nhỏ và tổng.
- Đảm bảo reference mới không lấy dữ liệu từ holdout rồi báo thành tích trên chính holdout.
- Ghi cấu hình mới: binning, threshold, segment scope, window length và code version.

Trong ví dụ, W7 phù hợp Bv2 và được xem như **holdout hậu kích hoạt**. Nó **không được dùng làm baseline_members của Bv2** trước khi đánh giá, để tránh tự chấm trên dữ liệu xây chuẩn.

### 8.5. Cổng 4 — Phê duyệt, kích hoạt và không viết lại lịch sử

Một quyết định phê duyệt tối thiểu có:

~~~yaml
baseline_version: Bv2
metric_id: PAID_ORDER_CHANNEL_SHARE
metric_version: v1
effective_from: 2026-11-16
approved_at: 2026-11-15T16:00:00+07:00
reference_windows:
  - 2026-11-02
  - 2026-11-09
reference_sample_size: 2000
approval_evidence: approved-business-change-and-source-reconciliation
threshold_tvd: 0.15
decision_policy: freeze-reference-until-next-approved-version
owner: data-owner
rollback_to: Bv1
~~~

Đây là **mẫu metadata giảng dạy**, không phải tệp YAML được phép thay đổi trong repository. Trong production, metadata cần có **ID phê duyệt, dấu vết kiểm tra, vị trí snapshot đáng tin, nguồn và quyền thực hiện**.

**Không thay đổi kết quả W3/W4 từ DRIFT_ALERT thành PASS bằng cách ghi đè reference_version.** Nếu chạy lại với Bv2 nhằm phân tích “điều gì sẽ xảy ra”, phải ghi **một run shadow riêng**, không thay run đã công bố.

### 8.6. Cổng 5 — Rollback và giám sát sau kích hoạt

Nếu Bv2 gây quá nhiều cảnh báo sai, bỏ sót lỗi hoặc sample gốc bị phát hiện có vấn đề:

1. Đóng băng Bv2, giữ snapshot và lý do kích hoạt.
2. Thử lại các cohort đã ảnh hưởng với Bv1 hoặc một candidate sửa mới.
3. Nếu cần rollback, tạo **quyết định có effective time mới**, không xóa bản ghi Bv2.
4. Giữ lịch sử những run đã sử dụng Bv2 và liên kết revision/correction.
5. Kiểm tra các consumer đã lấy quyết định từ metric: có cần phát lại cảnh báo hoặc công bố điều chỉnh không?
6. Phân biệt **rollback policy** với **sửa dữ liệu nguồn**. Chỉ đổi reference không giải quyết một lỗi mapping hoặc thiếu sự kiện.

Nếu thực hiện rollback về Bv1 sau W7, người đánh giá phải biết tuần nào chịu rule nào theo **evaluation_run_id**, không đoán bằng “baseline hiện tại”.


## 9. Thực hành Java 17: tái hiện baseline và verdict

Chương trình dưới đây dùng **Java 17** để:

- Nạp đúng tám tuần của bộ ví dụ.
- Kiểm tra số lượng category và dữ liệu không âm.
- Chỉ xây baseline từ **các tuần được owner phê duyệt** và đủ quality gate.
- Gắn baseline có hiệu lực theo **ngày đầu current week và thời điểm approval**.
- Tính **TVD/PSI**, nhưng **không công bố PASS** khi cửa sổ chưa FINAL hoặc thiếu ngày kỳ vọng.
- Kiểm thử bằng assertions đối với các kết quả W3–W8.

### 9.1. Mã Java độc lập

~~~java
import java.time.LocalDate;
import java.time.ZoneId;
import java.time.ZonedDateTime;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.EnumMap;
import java.util.HashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;

public final class DistributionBaselineInspector {
    enum Channel { WEB, APP, STORE }

    enum Evidence {
        REFERENCE_V1_APPROVED,
        MAPPING_DEFECT_CONFIRMED,
        REFERENCE_V2_APPROVED,
        MONITOR,
        PENDING_RECONCILIATION
    }

    enum Verdict {
        REFERENCE_BUILD,
        PASS_DRIFT,
        DRIFT_ALERT,
        UNKNOWN_INCOMPLETE,
        UNKNOWN_BASELINE
    }

    record Week(
        LocalDate start,
        Map<Channel, Integer> counts,
        int expectedDays,
        int observedDays,
        boolean isFinal,
        Evidence evidence
    ) {
        Week {
            counts = Map.copyOf(counts);
            if (expectedDays < 1 || observedDays < 0
                    || observedDays > expectedDays) {
                throw new IllegalArgumentException("Sai day coverage");
            }
            for (Channel channel : Channel.values()) {
                Integer value = counts.get(channel);
                if (value == null || value < 0) {
                    throw new IllegalArgumentException(
                        "Thiếu kênh hoặc count âm: " + channel);
                }
            }
            if (counts.size() != Channel.values().length) {
                throw new IllegalArgumentException("Unexpected channel");
            }
        }

        long totalOrders() {
            long total = 0;
            for (Channel channel : Channel.values()) {
                total += counts.get(channel);
            }
            return total;
        }

        boolean complete() {
            return isFinal && observedDays == expectedDays;
        }
    }

    record Policy(
        String version,
        LocalDate effectiveFrom,
        ZonedDateTime approvedAt,
        List<LocalDate> referenceWeeks,
        Evidence requiredEvidence
    ) {
        Policy {
            referenceWeeks = List.copyOf(referenceWeeks);
        }
    }

    record Assessment(
        LocalDate weekStart,
        String baselineVersion,
        Double tvd,
        Double psi,
        Verdict verdict
    ) {}

    static final ZoneId ZONE = ZoneId.of("Asia/Ho_Chi_Minh");
    static final double THRESHOLD_TVD = 0.15;

    static Week week(
            String start, int web, int app, int store,
            int observedDays, boolean isFinal, Evidence evidence) {
        return new Week(
            LocalDate.parse(start),
            Map.of(
                Channel.WEB, web,
                Channel.APP, app,
                Channel.STORE, store
            ),
            7, observedDays, isFinal, evidence);
    }

    static Map<Channel, Double> shares(Week week) {
        long total = week.totalOrders();
        if (total <= 0) {
            throw new IllegalArgumentException("Empty count total");
        }
        Map<Channel, Double> result =
            new EnumMap<>(Channel.class);
        for (Channel channel : Channel.values()) {
            result.put(
                channel,
                week.counts().get(channel) / (double) total);
        }
        return Map.copyOf(result);
    }

    static Map<Channel, Double> buildApprovedBaseline(
            Policy policy,
            Map<LocalDate, Week> byWeek) {
        if (policy.referenceWeeks().isEmpty()) {
            throw new IllegalArgumentException("No reference members");
        }
        if (!policy.approvedAt().isBefore(
                policy.effectiveFrom().atStartOfDay(ZONE))) {
            throw new IllegalArgumentException(
                "Approval is not before effective date");
        }

        Map<Channel, Long> totals =
            new EnumMap<>(Channel.class);
        for (Channel channel : Channel.values()) {
            totals.put(channel, 0L);
        }

        for (LocalDate start : policy.referenceWeeks()) {
            Week week = byWeek.get(start);
            if (week == null || !week.complete()
                    || week.evidence() != policy.requiredEvidence()
                    || !start.isBefore(policy.effectiveFrom())) {
                throw new IllegalArgumentException(
                    "Reference quality gate FAIL: " + start);
            }
            for (Channel channel : Channel.values()) {
                totals.merge(
                    channel,
                    week.counts().get(channel).longValue(),
                    Long::sum);
            }
        }

        long denominator = 0;
        for (long count : totals.values()) {
            denominator += count;
        }
        if (denominator == 0) {
            throw new IllegalArgumentException(
                "Reference total is zero");
        }

        Map<Channel, Double> result =
            new EnumMap<>(Channel.class);
        for (Channel channel : Channel.values()) {
            result.put(channel,
                totals.get(channel) / (double) denominator);
        }
        return Map.copyOf(result);
    }

    static Policy activePolicy(
            LocalDate currentWeek,
            List<Policy> policies) {
        ZonedDateTime start = currentWeek.atStartOfDay(ZONE);
        return policies.stream()
            .filter(p -> !p.effectiveFrom().isAfter(currentWeek))
            .filter(p -> !p.approvedAt().isAfter(start))
            .max(Comparator.comparing(Policy::effectiveFrom))
            .orElse(null);
    }

    static double tvd(
            Map<Channel, Double> p,
            Map<Channel, Double> q) {
        double distance = 0;
        for (Channel c : Channel.values()) {
            distance += Math.abs(p.get(c) - q.get(c));
        }
        return distance / 2.0;
    }

    static double psi(
            Map<Channel, Double> p,
            Map<Channel, Double> q) {
        double result = 0;
        for (Channel c : Channel.values()) {
            double ref = p.get(c), current = q.get(c);
            if (ref <= 0 || current <= 0) {
                // Không tự đưa epsilon để che zero bin.
                return Double.NaN;
            }
            result += (current - ref)
                * Math.log(current / ref);
        }
        return result;
    }

    static Assessment assess(
            Week current,
            List<Policy> policies,
            Map<String, Map<Channel, Double>> references) {
        Policy policy = activePolicy(current.start(), policies);
        if (policy == null) {
            return new Assessment(
                current.start(), null, null, null,
                Verdict.REFERENCE_BUILD);
        }

        Map<Channel, Double> reference =
            references.get(policy.version());
        if (reference == null) {
            return new Assessment(
                current.start(), policy.version(), null, null,
                Verdict.UNKNOWN_BASELINE);
        }

        Map<Channel, Double> now = shares(current);
        double distance = tvd(reference, now);
        double psiValue = psi(reference, now);

        if (!current.complete()) {
            return new Assessment(
                current.start(), policy.version(),
                distance, psiValue, Verdict.UNKNOWN_INCOMPLETE);
        }

        Verdict verdict = distance >= THRESHOLD_TVD
            ? Verdict.DRIFT_ALERT
            : Verdict.PASS_DRIFT;

        return new Assessment(
            current.start(), policy.version(),
            distance, psiValue, verdict);
    }

    static void assertNear(double actual, double expected) {
        if (Double.isNaN(actual)
                || Math.abs(actual - expected) > 1e-10) {
            throw new AssertionError(
                "Expected " + expected + " got " + actual);
        }
    }

    static void check(
            Assessment actual, String version,
            double expectedTvd, Verdict verdict) {
        if (!version.equals(actual.baselineVersion())
                || actual.verdict() != verdict
                || actual.tvd() == null) {
            throw new AssertionError(
                "Wrong baseline or verdict: " + actual);
        }
        assertNear(actual.tvd(), expectedTvd);
    }

    static String fmt(Double value) {
        return value == null ? "N/A"
            : String.format(Locale.ROOT, "%.4f", value);
    }

    public static void main(String[] args) {
        List<Week> weeks = List.of(
            week("2026-10-05", 600, 300, 100,
                7, true, Evidence.REFERENCE_V1_APPROVED),
            week("2026-10-12", 600, 300, 100,
                7, true, Evidence.REFERENCE_V1_APPROVED),
            week("2026-10-19", 400, 450, 150,
                7, true, Evidence.MAPPING_DEFECT_CONFIRMED),
            week("2026-10-26", 200, 600, 200,
                7, true, Evidence.MAPPING_DEFECT_CONFIRMED),
            week("2026-11-02", 500, 400, 100,
                7, true, Evidence.REFERENCE_V2_APPROVED),
            week("2026-11-09", 500, 400, 100,
                7, true, Evidence.REFERENCE_V2_APPROVED),
            week("2026-11-16", 500, 400, 100,
                7, true, Evidence.MONITOR),
            week("2026-11-23", 300, 240, 60,
                6, false, Evidence.PENDING_RECONCILIATION)
        );

        Map<LocalDate, Week> byWeek = new HashMap<>();
        for (Week week : weeks) {
            if (byWeek.putIfAbsent(week.start(), week) != null) {
                throw new IllegalArgumentException(
                    "Duplicate week " + week.start());
            }
        }

        List<Policy> policies = List.of(
            new Policy(
                "Bv1",
                LocalDate.parse("2026-10-19"),
                ZonedDateTime.of(2026, 10, 18, 16, 0, 0, 0, ZONE),
                List.of(
                    LocalDate.parse("2026-10-05"),
                    LocalDate.parse("2026-10-12")
                ),
                Evidence.REFERENCE_V1_APPROVED
            ),
            new Policy(
                "Bv2",
                LocalDate.parse("2026-11-16"),
                ZonedDateTime.of(2026, 11, 15, 16, 0, 0, 0, ZONE),
                List.of(
                    LocalDate.parse("2026-11-02"),
                    LocalDate.parse("2026-11-09")
                ),
                Evidence.REFERENCE_V2_APPROVED
            )
        );

        Map<String, Map<Channel, Double>> references =
            new HashMap<>();
        for (Policy policy : policies) {
            Map<Channel, Double> ref =
                buildApprovedBaseline(policy, byWeek);
            references.put(policy.version(), ref);
        }

        assertNear(references.get("Bv1").get(Channel.WEB), .60);
        assertNear(references.get("Bv1").get(Channel.APP), .30);
        assertNear(references.get("Bv1").get(Channel.STORE), .10);
        assertNear(references.get("Bv2").get(Channel.WEB), .50);
        assertNear(references.get("Bv2").get(Channel.APP), .40);
        assertNear(references.get("Bv2").get(Channel.STORE), .10);

        Map<LocalDate, Assessment> results = new HashMap<>();
        Map<Verdict, Integer> counts =
            new EnumMap<>(Verdict.class);
        for (Verdict v : Verdict.values()) counts.put(v, 0);

        for (Week week : weeks) {
            Assessment a = assess(
                week, policies, references);
            results.put(week.start(), a);
            counts.merge(a.verdict(), 1, Integer::sum);
            System.out.printf(
                Locale.ROOT,
                "%s ref=%s TVD=%s PSI=%s status=%s%n",
                a.weekStart(),
                a.baselineVersion(),
                fmt(a.tvd()),
                fmt(a.psi()),
                a.verdict());
        }

        check(
            results.get(LocalDate.parse("2026-10-19")),
            "Bv1", .20, Verdict.DRIFT_ALERT);
        check(
            results.get(LocalDate.parse("2026-10-26")),
            "Bv1", .40, Verdict.DRIFT_ALERT);
        check(
            results.get(LocalDate.parse("2026-11-02")),
            "Bv1", .10, Verdict.PASS_DRIFT);
        check(
            results.get(LocalDate.parse("2026-11-09")),
            "Bv1", .10, Verdict.PASS_DRIFT);
        check(
            results.get(LocalDate.parse("2026-11-16")),
            "Bv2", .00, Verdict.PASS_DRIFT);
        check(
            results.get(LocalDate.parse("2026-11-23")),
            "Bv2", .00, Verdict.UNKNOWN_INCOMPLETE);

        if (counts.get(Verdict.REFERENCE_BUILD) != 2
                || counts.get(Verdict.DRIFT_ALERT) != 2
                || counts.get(Verdict.PASS_DRIFT) != 3
                || counts.get(Verdict.UNKNOWN_INCOMPLETE) != 1
                || counts.get(Verdict.UNKNOWN_BASELINE) != 0) {
            throw new AssertionError("Wrong verdict counts");
        }

        System.out.println(
            "REFERENCE_BUILD=2, DRIFT_ALERT=2, "
            + "PASS_DRIFT=3, UNKNOWN_INCOMPLETE=1");
    }
}
~~~

Chương trình in tám dòng tuần với giá trị TVD và PSI cùng nhãn cuối. Những dòng trọng tâm:

~~~text
2026-10-19 ref=Bv1 TVD=0.2000 ... status=DRIFT_ALERT
2026-10-26 ref=Bv1 TVD=0.4000 ... status=DRIFT_ALERT
2026-11-02 ref=Bv1 TVD=0.1000 ... status=PASS_DRIFT
2026-11-09 ref=Bv1 TVD=0.1000 ... status=PASS_DRIFT
2026-11-16 ref=Bv2 TVD=0.0000 ... status=PASS_DRIFT
2026-11-23 ref=Bv2 TVD=0.0000 ... status=UNKNOWN_INCOMPLETE
REFERENCE_BUILD=2, DRIFT_ALERT=2, PASS_DRIFT=3, UNKNOWN_INCOMPLETE=1
~~~

### 9.2. Hạn chế của mã minh họa

1. **Gold evidence giả định:** nhãn mapping defect và business approval được cung cấp từ nguồn xác minh ngoài thuật toán. Không được sinh approval từ chính TVD rồi dùng nó làm bằng chứng đúng.
2. **Một tập kênh đóng:** chương trình yêu cầu đúng WEB/APP/STORE. Production cần quy tắc phát hiện **category mới** và không âm thầm gộp nhóm.
3. **PSI zero bin:** nếu một category mất toàn bộ quan sát, ví dụ dùng **Double.NaN**; cần policy xử lý riêng, không tự xuất một PSI hợp lệ giả.
4. **Sample size:** hai tuần reference chỉ là minh họa. Production cần nhiều mùa vụ và nguồn đủ đại diện theo tác động.
5. **Evidence immutability:** record Week dùng Map.copyOf để bảo vệ count trong runtime, nhưng vẫn cần snapshot/dấu vết nguồn trong hệ thống lưu trữ.
6. **Time semantics:** approvedAt là thời điểm có timezone và phải trước lúc baseline active. Khi có replay as-of, còn cần **source data availability** để bảo đảm không dùng correction tương lai.
7. **Không tự động rollback:** code tính metrics nhưng không thực hiện hành động thay thế baseline nếu chưa có approval và audit.
8. **Rounding:** assert dùng tolerance trên double; kết quả hiển thị làm tròn bốn chữ số, không dùng chuỗi đã làm tròn làm điều kiện quyết định.
9. **Drift vs accuracy:** ngay cả khi W7 nhận PASS_DRIFT, vẫn cần kiểm tra uniqueness/accuracy và source counts; TVD=0 không chứng minh dữ liệu đúng.
10. **Run isolation:** production cần lưu riêng mỗi kết quả theo **evaluation_run_id + baseline_version + metric_version**.


## 10. Giám sát, diễn giải và xử lý bất thường phân bố

### 10.1. Khi có DRIFT_ALERT, không sửa dữ liệu ngay

Một cảnh báo trên phân bố cần dẫn tới **điều tra có cấu trúc**:

| Dấu hiệu | Nguyên nhân có thể | Bằng chứng ưu tiên |
|---|---|---|
| WEB giảm, APP tăng | Mapping WEB → APP sai, hoặc khách hàng chuyển kênh thật | Order ledger, source channel code, version mapping, campaign |
| STORE biến mất | Collector/partition mất, cửa hàng đóng theo lịch hoặc danh mục đổi | Manifest, heartbeat, lịch mở cửa, ingest logs |
| Cỡ mẫu hiện tại giảm mạnh | Late data, missing source, lọc dữ liệu sai | Expected source × date, watermark, rejection count |
| Phân bố đổi đồng loạt sau deploy | Schema/ETL transform mới | Commit version, data contract, before/after sample |
| TVD nhỏ nhưng doanh thu lệch lớn | Cơ cấu kênh giữ nguyên, giá trị tiền có lỗi | Accuracy/amount distribution, reconciliation |
| Một phân khúc drift mạnh, tổng gần ổn định | Các nhóm bù trừ lẫn nhau | Segment drill-down, cohort size, Simpson-like masking |
| Nhiều ALERT sau khi chuyển baseline | Candidate không đại diện, seasonal effect hoặc ngưỡng quá chặt | Shadow results, baseline member audit, mùa vụ |
| Drift tự biến mất sau rolling refresh | Baseline bị nhiễm dữ liệu lỗi | Source quality gates và lịch sử reference membership |

**Không tự xem tất cả DRIFT_ALERT là FAIL_DATA_DEFECT.** Hành động sửa data source chỉ khi có bằng chứng xác minh, và phải giữ record gốc để khôi phục.

### 10.2. Lưu lý do riêng thay vì nhãn tổng quát

Một run có thể có nhiều verdict độc lập:

~~~text
QUALITY_GATE:
  PASS / FAIL / UNKNOWN_INCOMPLETE

DISTRIBUTION_CHECK:
  PASS_DRIFT / DRIFT_ALERT / UNKNOWN_BASELINE

ROOT_CAUSE:
  CONFIRMED_MAPPING_DEFECT
  CONFIRMED_SOURCE_MISSING
  APPROVED_BUSINESS_CHANGE
  BENIGN_SEASONALITY
  UNKNOWN_REVIEW

BASELINE_MEMBERSHIP:
  APPROVED / REJECTED / PENDING

PUBLICATION:
  PROVISIONAL / FINAL / REVISED
~~~

Ví dụ **W3** có thể là QUALITY_GATE=PASS về nguồn đầy đủ, DISTRIBUTION_CHECK=DRIFT_ALERT, ROOT_CAUSE=CONFIRMED_MAPPING_DEFECT. **W8** có thể có TVD số học bằng 0, nhưng QUALITY_GATE=UNKNOWN_INCOMPLETE, nên không thể công bố PASS_DRIFT.

### 10.3. Chỉ số vận hành cần công bố

| Metric | Tử số/mẫu số hoặc đơn vị | Tác dụng |
|---|---|---|
| **REFERENCE_ELIGIBILITY_RATE** | Cửa sổ ứng viên đủ gate / cửa sổ đề xuất | Kiểm tra chất lượng dữ liệu xây chuẩn |
| **WINDOW_COVERAGE** | Ngày/phân vùng đã đối soát / kỳ vọng từ manifest | Ngăn missing data gây PASS giả |
| **FINALIZATION_DELAY** | Thời gian từ hết cửa sổ đến FINAL | Theo dõi timeliness |
| **CURRENT_DISTRIBUTION_TVD** | \(\frac12\sum|q_i-p_i|\) | Độ lệch phân bố theo baseline version |
| **PSI** | Công thức đã chọn, cùng binning/smoothing version | Metric bổ trợ |
| **DRIFT_ALERT_RATE** | Cửa sổ đã scored vượt ngưỡng / cửa sổ đủ điều kiện | Mức cảnh báo; không tự là tỷ lệ lỗi |
| **UNKNOWN_WINDOW_RATE** | Cửa sổ chưa đủ nguồn/baseline / cửa sổ kỳ vọng | Phát hiện coverage yếu |
| **NEW_CATEGORY_RATE** | Events thuộc mã mới/unknown / event trong scope | Kiểm soát mapping/schema drift |
| **BASELINE_AGE** | Thời gian từ kỳ cuối của reference/activation | Đánh giá độ cũ của đường cơ sở |
| **BASELINE_UPDATE_RATE** | Số lần activation có approval theo kỳ | Phát hiện cập nhật quá thường xuyên |
| **REVIEW_BACKLOG** | Cảnh báo chưa có owner/verdict cuối | Quản lý SLA điều tra |
| **ALERT_PRECISION/RECALL** | TP/(TP+FP), TP/(TP+FN) trên nhãn đã xác minh | Đánh giá hiệu quả phát hiện |
| **BASELINE_ROLLBACK_COUNT** | Số lần khôi phục policy có audit | Kiểm soát rủi ro cập nhật |

**Không làm đẹp drift rate bằng cách loại hết các cửa sổ UNKNOWN** khỏi dashboard. Có thể tính tỷ lệ trên tập scored, nhưng phải luôn công bố **expected_count, scored_count và unknown_count** riêng.

### 10.4. Contract có version cho phép đo

Một cấu hình minh họa:

~~~yaml
metric_id: PAID_ORDER_CHANNEL_SHARE
metric_version: v1
grain: business_week_and_channel
event_time_zone: Asia/Ho_Chi_Minh
category_domain: [WEB, APP, STORE]
window_policy:
  monitoring: non_overlapping_7_calendar_days
  reference: approved_fixed_cohorts
  use_only_final: true
reference_policy:
  minimum_complete_windows: 2
  same_metric_version_required: true
  exclude_confirmed_defects: true
  require_owner_approval: true
drift:
  distance: total_variation_distance
  alert_threshold: 0.15
  category_policy: fail_on_unmapped_category
  zero_denominator: UNKNOWN
publication:
  incomplete_window: UNKNOWN_INCOMPLETE
  no_active_baseline: REFERENCE_BUILD
  keep_prior_runs: true
~~~

Đây là ví dụ cho **bộ mẫu**, không phải hợp đồng production chuẩn chung. Trong thực tế cần điều chỉnh minimum windows và minimum sample size, mùa vụ, rủi ro, source mix, SLA và điều kiện phê duyệt.

### 10.5. Vì sao sample size và độ không chắc chắn quan trọng?

Hai phân bố có cùng TVD nhưng độ đáng tin về drift khác nhau nếu một current window có **n=50** và window khác có **n=100.000**. Sự dao động ngẫu nhiên của tỷ trọng có thể lớn khi sample nhỏ.

- Đặt **minimum sample size** trước khi chấm điểm.
- Với nhóm hiếm, cần kiểm soát **minimum per-category count** hoặc cảnh báo UNKNOWN_LOW_SUPPORT.
- Nếu tự tương quan theo ngày/khách hàng, không coi mọi giao dịch là mẫu độc lập.
- Có thể dùng **bootstrap theo ngày/cluster** hoặc confidence interval với thiết kế lấy mẫu phù hợp.
- Khi kiểm tra nhiều category/segment mỗi ngày, quản lý **nhiều phép thử** và alert grouping.
- Kết hợp **effect-size threshold** với business impact để tránh báo lỗi nhỏ dù p-value rất nhỏ.

**TVD=0,20** chỉ nói phân bố tỷ trọng khác nhau 20 điểm phần trăm theo một cách tổng hợp, không có nghĩa xác suất 20% dữ liệu sai.

### 10.6. Độ đo phân bố không thay thế kiểm tra các chiều DQ khác

Một pipeline có thể có tỷ trọng WEB/APP/STORE chính xác như baseline nhưng vẫn:

- Thiếu 40% order_id ở mọi kênh theo cùng tỷ lệ (**completeness fail**).
- Đếm trùng 20% mọi kênh theo cùng tỷ lệ (**uniqueness fail**).
- Đưa đơn CANCELLED vào nhóm PAID nhưng tỷ trọng chưa đổi (**validity/accuracy fail**).
- Tổng tiền sai đơn vị nhưng kênh không đổi (**accuracy fail**).
- Tính event time theo UTC ở một nguồn và giờ Việt Nam ở nguồn khác (**consistency fail**).
- Đến chậm hơn SLA hai ngày nhưng tỷ trọng vẫn ổn (**timeliness fail**).

Vì vậy quality gate không thể chỉ hỏi **TVD có nhỏ không**. Nó phải đối soát dữ liệu đầu vào và định nghĩa nghiệp vụ độc lập.

## 11. Cập nhật qua lịch sử, replay và rollback

### 11.1. Mỗi kết quả cần đủ metadata

Nên lưu tối thiểu:

~~~text
evaluation_run_id
metric_id / metric_version / grain / scope
monitoring_window_start / monitoring_window_end
timezone / source_snapshot_id / as_of / finalized_at
expected_source_days / observed_source_days
baseline_version / baseline_effective_from
reference_member_window_ids
baseline_approved_at / approval_id / owner
category_counts_current / category_counts_reference
category_shares / TVD / PSI / threshold_version
quality_gate_verdict / drift_verdict / root_cause
published_at / publication_state
revision / supersedes_evaluation_run_id
~~~

Nếu mỗi run chỉ lưu một con số TVD mà không lưu baseline_version, sẽ không thể biết một lần giảm từ 0,20 xuống 0,00 là dữ liệu thực cải thiện hay do **reference được thay**.

### 11.2. Replay phải giữ đúng trạng thái as-of

Khi mô phỏng lại lịch sử, một điểm cũ có thể được backfill hoặc sửa sau ngày đó. Phải chọn:

- **Operational as-of replay:** chỉ dùng dữ liệu và baseline **đã khả dụng** tại thời điểm đó; hữu ích để đánh giá detector từng biết gì.
- **Restated analysis:** dùng dữ liệu đã được correction để hiểu trạng thái sau điều tra; phải ghi run **REVISED/RESTATED**, không thay thế âm thầm output lịch sử.

Cùng một kỳ W3 có thể có:
- Original run: Bv1 và dữ liệu chưa điều tra → DRIFT_ALERT.
- Restated run: dữ liệu W3 sau sửa mapping, cùng policy hoặc policy đã công bố rõ → kết quả có thể khác.

Không dùng **Bv2** đã phê duyệt vào 15/11 như thể nó được kích hoạt từ 19/10 trong báo cáo vận hành nguyên gốc.

### 11.3. Rollback là thay đổi chính sách, không phải xóa lịch sử

Nếu baseline mới sai:

1. Đóng băng current policy và phân tích phạm vi ảnh hưởng.
2. Khôi phục bằng **một quyết định rollback có effective time và phê duyệt**, không ghi đè Bv2.
3. Gửi thông báo/revision cho consumer chịu ảnh hưởng.
4. Đối chiếu raw/snapshot và baseline_members để biết bản lỗi xuất phát từ đâu.
5. Giữ cả kết quả **trước và sau rollback** cùng người duyệt.
6. Nếu source dữ liệu đã sai, phải **sửa nguồn và replay idempotent**; chỉ đổi baseline không sửa dữ liệu.

### 11.4. Tách tình trạng baseline với tình trạng metric

Trong vận hành nên có hai đồ thị hoặc bảng giám sát:

- **Chất lượng dữ liệu**: completeness, validity, accuracy, consistency, uniqueness, timeliness, source freshness và các incident đã xác minh.
- **Chính sách reference**: baseline age, active version, candidate eligibility, approval history, shadow metrics, drift alert rate và rollback.

Số cảnh báo thấp sau khi cập nhật baseline **không đủ** chứng minh chất lượng dữ liệu cải thiện, vì chính bộ chuẩn đã thay đổi.

## 12. Bài tập thực hành

### Bài 1 — Chọn reference/current window

Bạn đang theo dõi số đơn PAID theo kênh của các tuần W1–W8. W1/W2 đã FINAL, W3/W4 có mapping defect đã xác minh, W5/W6 là giai đoạn kinh doanh mới đã được duyệt, W8 thiếu một ngày và chưa FINAL. Hãy xác định tuần nào phù hợp xây Bv1, tuần nào phù hợp xây Bv2, tuần nào chưa được dùng làm baseline.

### Bài 2 — Tính TVD

Cho baseline Bv1 với WEB=0,60, APP=0,30, STORE=0,10. Current W3 có 0,40/0,45/0,15. Tính TVD. Với ngưỡng 0,15 và quality gate PASS, verdict gì?

### Bài 3 — Drift nghiêm trọng hơn

W4 có 0,20/0,60/0,20. Tính TVD so Bv1 và chênh theo điểm phần trăm của mỗi kênh. Vì sao không thể chỉ từ TVD xác nhận lỗi mapping?

### Bài 4 — Cập nhật baseline

Với W5/W6 đều có 500 WEB, 400 APP, 100 STORE, hãy tính Bv2 bằng cách pooling counts. So W7 cùng phân bố. Tại sao W7 không nên có trong danh sách member của Bv2 nếu muốn đánh giá nó như holdout?

### Bài 5 — Đường cơ sở bị nhiễm

Giả sử một quy tắc rolling tự chọn W3/W4 bị lỗi làm reference. Tính tỷ trọng baseline mới và TVD của W5 so nó. Bài học về **tự động cập nhật baseline** là gì?

### Bài 6 — TVD bằng 0 nhưng không PASS

W8 mới có 600 đơn, tỷ trọng 50/40/10 khớp Bv2, nhưng chỉ đủ 6/7 ngày và is_final=false. Hãy xác định verdict và những metadata cần tiếp tục đối soát.

### Bài 7 — Chọn thời lượng cửa sổ

Một API có hàng triệu request mỗi giờ; một phân khúc vùng hiếm chỉ có 20 giao dịch mỗi tuần. Có nên cho cả hai dùng current window 1 giờ và baseline 7 ngày không? Nêu ít nhất bốn tiêu chí cần cân nhắc.

### Bài 8 — Fixed và seasonal reference

Một cửa hàng có ngày làm việc 100 đơn/ngày, cuối tuần 30 đơn/ngày. Chọn reference tháng trước hay cùng thứ trong tuần? Mô tả cách tránh false alert vào Chủ nhật và tránh dùng dữ liệu tương lai.

### Bài 9 — Khi category mới xuất hiện

Current có thêm kênh MARKETPLACE ngoài WEB/APP/STORE. Nếu SQL INNER JOIN vào ba category có sẵn rồi chỉ tính TVD trên những category đó thì xảy ra vấn đề gì? Đề xuất chính sách xử lý và version.

### Bài 10 — Lấy số liệu PSI

Với Bv1=(0,6;0,3;0,1) và W5=(0,5;0,4;0,1), viết công thức PSI. Làm gì nếu một category có reference share=0 nhưng current share>0?

### Bài 11 — So sánh qua ngày đổi version

Báo cáo tháng 10 có TVD 0,20, báo cáo cuối tháng 11 có TVD 0. Bạn có được kết luận dữ liệu đã “tốt lên 20%” không? Cần biết những trường nào của lịch sử run?

### Bài 12 — Sự cố và rollback

Bv2 được kích hoạt từ W7; sau đó phát hiện một trong hai member weeks W5/W6 có dữ liệu sai nguồn. Hãy đề xuất trình tự freeze, đánh giá ảnh hưởng, rollback, sửa nguồn, backfill và phát hành revision.

### Bài 13 — Chứng minh PSI không đủ

Một nguồn mất 40% mọi order_id theo cùng tỷ lệ kênh; phân bố tỷ trọng vẫn 60/30/10 như baseline. TVD và PSI có thể bằng bao nhiêu? Những rule DQ nào phải phát hiện sự cố?

### Bài 14 — Hợp đồng phê duyệt

Thiết kế schema tối thiểu cho **baseline_versions**, **baseline_members**, **evaluation_runs**: khóa, ngày hiệu lực, approval ID, reference member lineage, metric version, snapshot và trạng thái publication.

### Bài 15 — P/F/UNKNOWN và mẫu số

Có 20 weekly windows kỳ vọng; 3 chưa FINAL, 2 chưa có baseline, 2 được gắn DRIFT_ALERT, 13 PASS_DRIFT. Hãy tính scored coverage và drift alert rate trên tập scored; tại sao không thể loại năm UNKNOWN rồi công bố 100% dữ liệu được kiểm soát?

### Đáp án và hướng dẫn

1. **Bv1 từ W1/W2**; **Bv2 candidate từ W5/W6 sau xác minh/phê duyệt**; W3/W4 bị lỗi đã xác nhận và W8 chưa FINAL **không đủ tư cách reference**.
2. TVD=(0,20+0,15+0,05)/2=**0,20**, nên DRIFT_ALERT nếu mọi gate đều đạt.
3. TVD=(0,40+0,30+0,10)/2=**0,40**. WEB −40 pp, APP +30 pp, STORE +10 pp. Phải đối soát source/mapping mới kết luận nguyên nhân.
4. Bv2=(**0,50;0,40;0,10**), TVD(W7,Bv2)=**0**. Dùng W7 làm cả reference lẫn holdout sẽ gây **evaluation leakage**.
5. Rolling baseline W3+W4=(**0,30;0,525;0,175**), TVD(W5)=**0,20**; lỗi reference làm biến dạng phép đo. Cần gates/freeze/approval.
6. **UNKNOWN_INCOMPLETE** dù TVD thô bằng 0; kiểm tra expected_days, observed_days, source manifest, cutoff, watermark, late data và is_final.
7. **Không**. Cân nhắc event volume, sample size hiệu dụng, seasonality, latency cần phát hiện, độ lệch ngẫu nhiên, trễ nguồn, nguồn hiếm và cost of false alerts.
8. Nên có **seasonal peers** như các Chủ nhật quá khứ, đủ nhiều tuần và dữ liệu FINAL; nếu mục tiêu là backtest vận hành, chỉ dùng dữ liệu **đã sẵn sàng trước thời điểm đánh giá**.
9. JOIN có thể **bỏ kênh mới khỏi tử số và mẫu số**, làm TVD thấp giả. Phải phát **NEW_CATEGORY**, dùng tập nhãn hợp trong phép đo hoặc tạo **metric version + mapping approval**, không âm thầm bỏ.
10. \(PSI=(-0,1)\ln(0,5/0,6)+(0,1)\ln(0,4/0,3)+0\approx\mathbf{0,0470}\). Zero bin cần xử lý riêng: UNKNOWN/NEW_CATEGORY hoặc smoothing được phê duyệt với version; không tự log(0).
11. **Không**. TVD=0 của W7 đo so **Bv2**, còn W3/W4 so **Bv1**. Cần baseline_version, metric_version, scope, population, maturity, snapshot và approval history.
12. Freeze Bv2, điều tra member sai, đánh giá các run W7+, phê duyệt **rollback có effective time**, sửa raw/source, xây candidate sạch, replay có revision và thông báo consumer.
13. Nếu phần còn lại vẫn đúng tỷ trọng, **TVD=0, PSI=0**, nhưng dữ liệu thiếu nghiêm trọng. Kiểm tra **completeness, expected source/count, freshness, uniqueness và reconciliation**.
14. Baseline version có **version, effective_from, approved_at/by, change_reason, metric_version**; members chứa **baseline_version + source_window_id/snapshot**; runs chứa **window, as_of, baseline_version, TVD, gate verdict, revision, supersedes_run_id**.
15. Scored=**15/20 = 75% coverage**. Drift alert rate=**2/15≈13,33%** trên scored. Năm cửa sổ chưa đánh giá phải vẫn có trạng thái **UNKNOWN/REFERENCE_BUILD**, không coi đó là PASS.

## 13. Checklist trước khi đưa baseline mới vào production

- [ ] Đã xác định **consumer, metric/grain, category, scope, event time và timezone**.
- [ ] Có **expected registry/calendar**, source snapshot, cutoff và watermark.
- [ ] Phân biệt **reference, current, candidate, shadow và holdout**.
- [ ] Chọn **fixed/rolling/expanding/seasonal** theo dữ liệu và rủi ro, không theo một mặc định duy nhất.
- [ ] Có **minimum windows, sample size, effective sample và category support**.
- [ ] Kiểm tra **FINAL/PROVISIONAL, completeness, validity, uniqueness và mapping consistency** trước khi chấm.
- [ ] Công bố **TVD/PSI cùng category counts/shares và thay đổi điểm phần trăm**.
- [ ] Không bỏ **new category, missing category hoặc zero bins** âm thầm khi tính metric.
- [ ] Không coi drift cao là lỗi dữ liệu được xác minh, hoặc drift thấp là toàn bộ dữ liệu đúng.
- [ ] Có bằng chứng **business change vs mapping defect**, reviewer và root-cause verdict.
- [ ] Loại confirmed incident khỏi **candidate reference** trừ khi có chính sách sửa/duyệt rõ ràng.
- [ ] Có **shadow, holdout, per-segment regression và false-alert monitoring**.
- [ ] Đã phê duyệt **baseline_version, effective_from, approval ID và reference membership**.
- [ ] Không ghi đè run lịch sử khi đổi baseline hoặc correction.
- [ ] Có **P/F/UNKNOWN, số expected/scored/unknown, denominator và snapshot lineage**.
- [ ] Có **alert routing, rollback, replay idempotent và audit**.
- [ ] Đo thêm **completeness, accuracy, consistency, uniqueness và timeliness** độc lập với drift.
- [ ] Có lịch kiểm tra **baseline age**, nhưng không tự refresh nếu chưa qua quality gate.

**Kết luận:** Việc chọn cửa sổ so sánh quyết định một thay đổi phân bố sẽ được thấy như **tín hiệu có ý nghĩa** hay như nhiễu do mùa vụ, thiếu nguồn và ngữ nghĩa thời gian sai. Baseline phải được xây từ những cửa sổ **đủ chất lượng, cùng hợp đồng và đại diện**, sau đó **freeze, kiểm thử và chỉ cập nhật theo phiên bản được phê duyệt**. Khi kết hợp TVD/PSI, kiểm soát nguồn, thời điểm hiệu lực, shadow evaluation và khả năng rollback, nhóm **DATA_QUALITY** có thể theo dõi biến động kịp thời mà không để lỗi dữ liệu âm thầm trở thành “bình thường mới”.
