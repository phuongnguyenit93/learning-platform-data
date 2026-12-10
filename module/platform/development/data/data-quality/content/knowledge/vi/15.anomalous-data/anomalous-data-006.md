# Phát hiện bất thường trong chuỗi thời gian

## Mục tiêu học tập

Trong chương **Dữ liệu bất thường** của module **DATA_QUALITY**, không phải mọi giá trị hợp lệ về kiểu dữ liệu đều bình thường theo thời gian. Một ngày có 250 đơn hàng đã thanh toán hoàn toàn hợp lệ nếu trường là số nguyên không âm, nhưng có thể bất thường khi các ngày trước chỉ có khoảng 100 đơn. Ngược lại, một ngày **không có dòng dữ liệu** không tương đương một ngày **có dòng và giá trị 0**.

Để phát hiện đúng, cần biết **sự kiện xảy ra khi nào, nguồn tiếp nhận khi nào, kỳ nào đáng lẽ có dữ liệu, mức biến động lịch sử và thời điểm đánh giá**. Nếu dùng dữ liệu tương lai để tạo baseline cho quá khứ, hoặc so Chủ nhật với ngày làm việc, thuật toán có thể báo sai.

Bài học áp dụng trong phạm vi **DATA_QUALITY**: đánh giá chất lượng theo **độ đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và tính kịp thời**, kết hợp data profiling, quy tắc và chỉ số, phát hiện dữ liệu bất thường, xử lý bản ghi lỗi, giám sát pipeline bằng **SQL/PostgreSQL** và **Java 17**.

Sau bài học, người học có thể:

1. Nhận biết **point anomaly, contextual anomaly, collective anomaly, level shift, trend drift** và bất thường cấu trúc thời gian.
2. Xác định **grain, event time, time zone, chu kỳ kỳ vọng, nguồn thẩm quyền, trạng thái chốt** cho chuỗi.
3. Phân biệt **missing bucket**, **zero có quan sát**, **late arrival**, **duplicate**, **out-of-order**.
4. So sánh **ngưỡng cứng, z-score, rolling median/MAD, IQR, seasonal baseline, EWMA/CUSUM**.
5. Tính baseline chỉ từ quá khứ, tránh **look-ahead leakage**, xử lý cold start và MAD=0.
6. Tái hiện một ví dụ **18 ngày** bằng PostgreSQL và Java 17 với phân loại rõ ràng.
7. Đo độ bao phủ, false alerts, tính kịp thời, quản lý review, backfill và lịch sử rule version.

> **Nguyên tắc:** Điểm khác thường về thống kê là **tín hiệu cần điều tra**, chưa chứng minh dữ liệu sai. Phải tách **lỗi dữ liệu**, **biến động nghiệp vụ thật** và **thiếu bằng chứng**.

## 1. Hợp đồng dữ liệu cho chuỗi thời gian

Không phải tập dữ liệu có một cột timestamp đều đã là chuỗi có thể phân tích. Cần xác định rõ **điểm dữ liệu**, **phạm vi nguồn** và **tập thời gian kỳ vọng**.

Ví dụ theo dõi **số đơn trạng thái PAID mỗi ngày**:

| Thành phần | Câu hỏi | Hợp đồng minh họa |
|---|---|---|
| Đối tượng | Đếm gì? | Đơn đã thanh toán thành công |
| Grain | Một điểm đại diện cho gì? | Một ngày nghiệp vụ × một kênh |
| Event time | Đơn thuộc ngày nào? | Ngày sự kiện thanh toán tại nguồn |
| Time zone | Theo lịch nào? | Asia/Ho_Chi_Minh |
| Expected interval | Bao lâu phải có một điểm? | Mỗi ngày theo lịch nguồn |
| Source of truth | Đối soát với đâu? | Payment ledger |
| Aggregation | Quy tắc đếm gì? | COUNT DISTINCT order_id |
| Data maturity | Đã chốt chưa? | PROVISIONAL/FINAL |
| Scope | Kênh/nguồn nào? | Registry WEB, APP, STORE |
| Rule version | Công thức/ngưỡng nào? | DAILY_PAID_ROBUST_V1 |

Nếu một ngày kênh STORE mới được đưa vào phép tổng hợp vốn chỉ có WEB, giá trị có thể tăng do **thay đổi scope**, không phải nhu cầu tăng thật.

### 1.1. Các mốc thời gian không thay thế nhau

- **event_at:** thời điểm nghiệp vụ xảy ra; dùng cho báo cáo theo ngày phát sinh.
- **received_at/ingested_at:** thời điểm dữ liệu được ghi nhận ở landing/broker; dùng đo ingest lag.
- **processed_at:** lúc pipeline xử lý thành công; dùng đo độ trễ xử lý.
- **evaluated_at/as_of:** lúc phép đánh giá DQ được chạy.
- **published_at:** lúc dữ liệu hoặc kết quả đến consumer.

Một đơn hàng thanh toán lúc **23:58 ngày 05/11**, được nhận vào **00:04 ngày 06/11**: theo event time thuộc 05/11, nhưng theo ingestion time thuộc 06/11. GROUP BY sai timestamp có thể tạo **giảm giả ở ngày 05** và **tăng giả ở ngày 06**.

Cả hai phép đo đều hợp lý nếu đặt **tên metric và ngữ nghĩa thời gian rõ ràng**. Không trộn chúng thành cùng một chuỗi.

### 1.2. Tập kỳ vọng phải độc lập với bảng đã nhận

Một nguồn có nghĩa vụ gửi **18 daily buckets** từ 01–18/11 phải được đánh giá trên đúng **18 kỳ vọng**, ngay cả khi đích có 17 dòng. Nếu chỉ SELECT ngày từ bảng đích, ngày bị mất sẽ không xuất hiện trên biểu đồ lẫn mẫu số.

Lịch kỳ vọng có thể đến từ:

- Calendar nghiệp vụ, ca hoạt động và ngày nghỉ.
- **Source registry** của những kênh/cửa hàng/partition bắt buộc.
- Manifest, source outbox và lịch orchestration.
- Hợp đồng gửi báo cáo theo giờ/ngày/tuần.

Không tự coi ngày nghỉ là thiếu nếu nguồn không có nghĩa vụ gửi vào ngày đó; ngược lại, nếu contract yêu cầu bản ghi giá trị zero cho ngày không có đơn, **vắng dòng vẫn là thiếu dữ liệu**.

### 1.3. Cửa sổ chưa chốt không nên so với ngày đã FINAL

| Trạng thái | Ý nghĩa |
|---|---|
| **PENDING** | Khoảng thời gian/cutoff chưa đến |
| **PROVISIONAL** | Có dữ liệu một phần, còn late arrivals |
| **READY** | Đạt điều kiện watermark/source manifest |
| **FINAL** | Đã đối soát và công bố theo chính sách |
| **MISSING_OVERDUE** | Quá hạn phải có dữ liệu nhưng chưa thấy |
| **REVISED** | Kết quả đã công bố có correction/backfill |

Nếu lúc 09:00 hiện có 30 đơn, không thể so với **100 đơn của cả ngày trước** rồi báo thấp nếu chưa chọn baseline **cùng giờ 09:00**. Khi cần near-real-time, dùng dữ liệu tích lũy cùng tiến độ ngày; khi chỉ có daily total, chấm sau cutoff và đủ nguồn.

Watermark cho biết tiến độ event time theo policy, **không tự chứng minh** nguồn đã gửi đủ mọi sự kiện. Cần source count, manifest hoặc ledger độc lập.

## 2. Các dạng bất thường trong chuỗi thời gian

### 2.1. Điểm tăng/giảm đột ngột

~~~text
Ngày:      01  02  03  04  05  06  07  08
Số đơn:   100 102  99 101 103  98 102 250
                                     ^ spike
~~~

Một **point anomaly** có thể do kinh doanh thật, retry tạo duplicate, replay sau sự cố, lỗi JOIN hoặc thay đổi scope. Detector chỉ sinh cờ cần kiểm chứng.

### 2.2. Bất thường theo ngữ cảnh

Một Chủ nhật có **35** đơn có thể bình thường trong hệ thống B2B (các Chủ nhật thường 30–40), nhưng cùng **35** đơn vào thứ Hai có thể là mức thấp bất thường (các thứ Hai thường 100–110). Context gồm:

- Giờ trong ngày, thứ trong tuần, mùa, ngày lễ.
- Kênh, địa bàn, loại sản phẩm, loại khách hàng.
- Chiến dịch, sự kiện đặc biệt, ngày đóng cửa được phê duyệt.
- Hệ thống nguồn, phiên bản API và khả năng nguồn đang hoạt động.

Không dùng một ngưỡng toàn cục cho mọi loại dữ liệu có quy mô khác nhau.

### 2.3. Bất thường tập thể

| Loại | Dấu hiệu | Ví dụ |
|---|---|---|
| **Sustained drop** | Nhiều điểm liên tục dưới baseline | Năm giờ thiếu giao dịch |
| **Level shift** | Mức trung bình thay đổi bền vững | Quanh 100 chuyển lên quanh 130 |
| **Trend shift** | Độ dốc tăng/giảm mới | Số đơn tăng nhanh bất thường |
| **Variance change** | Mức dao động lớn hơn | Lưu lượng rất thất thường dù mean tương tự |
| **Seasonal change** | Hình dạng chu kỳ thay đổi | Cuối tuần bất ngờ giống ngày làm việc |
| **Flatline** | Giá trị lặp nguyên vẹn quá lâu | Cache/stale hoặc quá trình ổn định thật |

Chỉ kiểm tra từng điểm vượt ngưỡng có thể bỏ sót các thay đổi nhỏ **kéo dài nhiều kỳ**.

### 2.4. Bất thường cấu trúc, không chỉ outlier số học

| Trường hợp | Ví dụ | Phân loại |
|---|---|---|
| **MISSING_BUCKET** | Không có hàng 13/11 | Thiếu dữ liệu cần đối soát |
| **EXPLICIT_ZERO** | Có hàng 14/11 với paid_orders=0 | Có quan sát, có thể là LOW_DROP |
| **DUPLICATE_BUCKET** | Hai hàng cùng grain/version | Dedupe/revision kiểm toán |
| **LATE_ARRIVAL** | Đơn 05/11 đến 07/11 | Giữ event time, backfill/revision |
| **OUT_OF_ORDER** | Bản cập nhật cũ đến sau bản mới | So version, event time |
| **INVALID_TIMESTAMP** | Ngày tương lai do timezone sai | Fail validity/điều tra |
| **STALE_SOURCE** | Dữ liệu ngừng cập nhật nhưng giá trị cũ còn hiển thị | Source heartbeat/freshness |
| **NEGATIVE_COUNT** | Số đơn = −5 | Fail domain validity |
| **REPLAY_SPIKE** | Cùng order_id bị đếm hai lần | Uniqueness/idempotency |
| **SCOPE_DRIFT** | Một kênh không còn xuất hiện | Registry và metric version |

**0 không đồng nghĩa NULL**, và **outlier không đồng nghĩa lỗi dữ liệu đã chứng minh**.

## 3. Các phương pháp thống kê và giới hạn

### 3.1. Ngưỡng cứng

Ví dụ các điều kiện theo data contract:

~~~text
paid_orders >= 0
0 <= error_rate <= 1
processed_at >= received_at
inventory_quantity >= 0 (nếu không cho âm)
~~~

Sai những điều kiện đã duyệt là **vi phạm tính hợp lệ**; không cần mô hình thống kê. Giá trị 250 vẫn hợp lệ về miền, nhưng có thể khác thường so với lịch sử.

### 3.2. Z-score dựa trên mean/std

Với giá trị \(x_t\), mean \(\mu\) và standard deviation \(\sigma\) từ lịch sử:

\[
z_t=\frac{x_t-\mu}{\sigma}
\]

Ngưỡng ví dụ **|z| ≥ 3** có thể báo điểm xa baseline. Nhưng mean/std bị kéo bởi spike, còn seasonality/trend có thể khiến các giả định không phù hợp. Nếu \(\sigma=0\), phải có trạng thái riêng, không chia cho 0.

### 3.3. Rolling median/MAD robust

Với lịch sử \(H_t\) **chỉ gồm những ngày trước t**:

\[
m_t=\operatorname{median}(H_t)
\]

\[
MAD_t=\operatorname{median}_{x\in H_t}(|x-m_t|)
\]

\[
r_t=\frac{x_t-m_t}{1.4826\,MAD_t}
\]

MAD ít nhạy với một vài outlier hơn độ lệch chuẩn. Hệ số **1,4826** thường dùng để hiệu chỉnh MAD thành ước lượng độ lệch chuẩn dưới giả định phân phối gần chuẩn; không có nghĩa số liệu thật luôn chuẩn.

Chính sách minh họa:

~~~text
Không có quan sát tại ngày t     -> MISSING_BUCKET
Có dưới 5 quan sát lịch sử       -> COLD_START
MAD = 0, x_t bằng median          -> NORMAL_FLAT
MAD = 0, x_t khác median          -> UNKNOWN_ZERO_MAD
robust_z >= +3.5                  -> HIGH_SPIKE
robust_z <= -3.5                  -> LOW_DROP
Các trường hợp còn lại            -> NORMAL
~~~

**NORMAL_FLAT** chưa chứng minh nguồn hoạt động bình thường; phải đo heartbeat/freshness. **UNKNOWN_ZERO_MAD** tránh tạo điểm vô hạn hoặc phát cảnh báo quá tự tin.

### 3.4. IQR và phân vị

Với \(Q_1\), \(Q_3\), \(IQR=Q_3-Q_1\), một ngưỡng phổ biến đánh dấu ngoài khoảng:

\[
[Q_1-1.5\,IQR,\quad Q_3+1.5\,IQR]
\]

IQR robust hơn mean/std trong một số chuỗi, nhưng cần lịch sử đủ dài. Nếu nhiều giá trị bằng nhau hoặc bằng 0, IQR/MAD có thể bằng 0; phải có fallback được phê duyệt.

### 3.5. Mùa vụ và phát hiện thay đổi dài hạn

| Cách tiếp cận | Thích hợp | Giới hạn |
|---|---|---|
| **Rolling median/MAD** | Điểm bất thường so với lịch sử gần | Mùa vụ hoặc ít dữ liệu tạo cảnh báo giả |
| **Weekday/hour baseline** | Chu kỳ giờ/ngày/tuần | Cần nhiều chu kỳ lịch sử |
| **EWMA** | Phát hiện thay đổi mức từ từ | Phụ thuộc hệ số smoothing |
| **CUSUM** | Thay đổi nhỏ nhưng kéo dài | Cần định nghĩa baseline và ngưỡng |
| **Change-point detector** | Tìm level/trend/variance shift | Thay đổi kinh doanh thật không tự là lỗi |
| **STL residual** | Chuỗi có trend và seasonality đủ dài | Cần train/test không nhìn tương lai |
| **Forecast residual** | Có mô hình dự báo đã kiểm định | Cần uncertainty và kiểm soát drift |

Không có detector tốt nhất cho mọi chuỗi. Bắt đầu bằng phương pháp **đơn giản, có thể giải thích và tái hiện**, rồi nâng cấp khi có incident labels.

## 4. Bộ dữ liệu mẫu: 18 ngày

### 4.1. Quy tắc chung

- **Grain:** một ngày × một tập nguồn duy nhất, không gộp nhiều scope khác nhau.
- **Tập kỳ vọng:** 18 ngày từ 01–18/11/2026; giả định đã FINAL.
- **Timezone:** Asia/Ho_Chi_Minh.
- **Đơn vị:** số đơn PAID nguyên không âm.
- **Detector:** DAILY_PAID_MAD_V1.
- **Baseline:** 7 **ngày lịch trước** ngày đang xét, không lấy ngày hiện tại.
- **Missing:** giữ là thiếu, không đổi thành 0 và không cho vào baseline.
- **Min history:** 5 quan sát hợp lệ.
- **Ngưỡng:** robust z ≥ +3,5 là HIGH_SPIKE; ≤ −3,5 là LOW_DROP.

### 4.2. Dữ liệu

| Ngày | paid_orders | Nhận xét |
|---|---:|---|
| 01/11 | 100 | Baseline |
| 02/11 | 102 | Baseline |
| 03/11 | 99 | Baseline |
| 04/11 | 101 | Baseline |
| 05/11 | 103 | Baseline |
| 06/11 | 98 | Normal sau đủ năm điểm trước |
| 07/11 | 102 | Normal |
| 08/11 | 100 | Normal |
| 09/11 | 101 | Normal |
| 10/11 | 99 | Normal |
| **11/11** | **250** | **Tăng đột biến** |
| 12/11 | 104 | Normal |
| **13/11** | **—** | **Không có dòng** |
| **14/11** | **0** | **Có dòng với giá trị 0** |
| 15/11 | 103 | Normal |
| 16/11 | 100 | Normal |
| 17/11 | 102 | Normal |
| 18/11 | 101 | Normal |

Chuỗi mẫu giả định không có mùa vụ rõ để minh họa phương pháp. Với chuỗi có cuối tuần thấp thật, phải dùng seasonal baseline phù hợp.

### 4.3. Tính tay ngày 11/11

Dùng **04–10/11**:

~~~text
Giá trị: 101, 103, 98, 102, 100, 101, 99
Sắp xếp: 98, 99, 100, 101, 101, 102, 103
Median = 101

Độ lệch tuyệt đối:
0, 2, 3, 1, 1, 0, 2
Sắp xếp: 0, 0, 1, 1, 2, 2, 3
MAD = 1

robust_z = (250 - 101) / (1.4826 × 1)
         ≈ +100.50

Nhãn = HIGH_SPIKE
~~~

Spike rất mạnh nhưng vẫn cần kiểm chứng có phải **campaign** thật, **retry/replay**, JOIN duplication hoặc nguồn bị gộp sai hay không.

### 4.4. Tính tay ngày 14/11

Dùng **07–13/11**, trong đó 13/11 thiếu:

~~~text
Quan sát: 102, 100, 101, 99, 250, 104
Số quan sát = 6

Sắp xếp: 99, 100, 101, 102, 104, 250
Median = (101+102)/2 = 101.5

Độ lệch tuyệt đối:
0.5, 1.5, 0.5, 2.5, 148.5, 2.5
Sắp xếp: 0.5, 0.5, 1.5, 2.5, 2.5, 148.5
MAD = (1.5+2.5)/2 = 2

robust_z = (0 - 101.5)/(1.4826 × 2)
         ≈ -34.23

Nhãn = LOW_DROP
~~~

Ngày 14/11 có quan sát bằng 0 nên được chấm điểm; ngày 13/11 **không có quan sát**, chỉ có thể báo MISSING_BUCKET.

### 4.5. Kết quả kỳ vọng

| Status | Số ngày | Diễn giải |
|---|---:|---|
| **COLD_START** | **5** | Ngày 01–05 thiếu baseline |
| **NORMAL** | **10** | Có baseline và không vượt ngưỡng |
| **HIGH_SPIKE** | **1** | Ngày 11 |
| **LOW_DROP** | **1** | Ngày 14 |
| **MISSING_BUCKET** | **1** | Ngày 13 |
| **UNKNOWN_ZERO_MAD** | **0** | Không phát sinh |
| **Tổng** | **18** | Bằng số ngày kỳ vọng |

~~~text
Expected days      = 18
Observed days      = 17
Missing days       = 1
Observation coverage = 17/18 ≈ 94.44%

COLD_START         = 5
Scored days        = 12
NORMAL scored      = 10
Statistically flagged = 2
Flag rate on scored = 2/12 ≈ 16.67%
~~~

**Flag rate 16,67% không phải tỷ lệ lỗi dữ liệu đã xác nhận.** Điểm tăng/giảm cần được đối soát với nguồn và bối cảnh nghiệp vụ.


## 5. Thực hành PostgreSQL: tạo trục ngày và tính MAD

Đoạn SQL dưới đây dành cho **PostgreSQL**, dùng **bảng tạm** để tránh sửa dữ liệu production. Bộ dữ liệu đã được giả định tổng hợp theo event time, khử trùng order_id, có scope đồng nhất và đã FINAL. Trong hệ thống thực, phải kiểm tra các giả định này trước khi chấm điểm.

### 5.1. Nạp 17 ngày có quan sát

~~~sql
CREATE TEMP TABLE daily_paid_raw (
    event_day   date PRIMARY KEY,
    paid_orders integer NOT NULL CHECK (paid_orders >= 0)
);

INSERT INTO daily_paid_raw (event_day, paid_orders) VALUES
(DATE '2026-11-01', 100),
(DATE '2026-11-02', 102),
(DATE '2026-11-03',  99),
(DATE '2026-11-04', 101),
(DATE '2026-11-05', 103),
(DATE '2026-11-06',  98),
(DATE '2026-11-07', 102),
(DATE '2026-11-08', 100),
(DATE '2026-11-09', 101),
(DATE '2026-11-10',  99),
(DATE '2026-11-11', 250),
(DATE '2026-11-12', 104),
-- Không thêm dòng 13/11.
(DATE '2026-11-14',   0),
(DATE '2026-11-15', 103),
(DATE '2026-11-16', 100),
(DATE '2026-11-17', 102),
(DATE '2026-11-18', 101);
~~~

Trong ví dụ, **PRIMARY KEY(event_day)** ngăn nhiều hàng cùng một ngày vì bảng là **aggregate đã chốt**. Với staging raw có nhiều nguồn/version, không được chọn bản mới nhất hoặc lấy MAX tùy tiện rồi loại bản khác mà không kiểm tra tính hợp lệ của revision.

### 5.2. Sinh tập 18 ngày kỳ vọng

~~~sql
CREATE TEMP VIEW daily_expected_grid AS
SELECT
    gs::date AS event_day,
    r.paid_orders,
    (r.event_day IS NOT NULL) AS has_observation
FROM generate_series(
    TIMESTAMP '2026-11-01 00:00:00',
    TIMESTAMP '2026-11-18 00:00:00',
    INTERVAL '1 day'
) AS t(gs)
LEFT JOIN daily_paid_raw AS r
  ON r.event_day = gs::date;
~~~

**generate_series** dùng để tạo lịch ngày theo phạm vi đã chốt, không đại diện timestamp sự kiện gốc. Trong production, dùng calendar/registry nguồn thay vì luôn giả định mọi ngày đều phải có dữ liệu.

~~~sql
SELECT
    count(*) AS expected_days,
    count(*) FILTER (WHERE has_observation)
        AS observed_days,
    count(*) FILTER (WHERE NOT has_observation)
        AS missing_days,
    count(*) FILTER (
        WHERE has_observation AND paid_orders = 0
    ) AS explicitly_zero_days
FROM daily_expected_grid;
~~~

Kết quả:

~~~text
expected_days        = 18
observed_days        = 17
missing_days         = 1
explicitly_zero_days = 1
~~~

**Ngày 13/11** có NULL do không có row, **ngày 14/11** có zero do raw xác nhận. Đừng dùng **COALESCE(paid_orders, 0)** ở bước tạo trục: phép đó xóa khác biệt giữa missing và zero, làm sai cả completeness lẫn phát hiện LOW_DROP.

### 5.3. Profiling toàn kỳ để hiểu dữ liệu

~~~sql
SELECT
    count(*) AS observed_rows,
    min(paid_orders) AS min_count,
    max(paid_orders) AS max_count,
    avg(paid_orders)::numeric(12, 2) AS mean_count,
    percentile_cont(0.5)
        WITHIN GROUP (ORDER BY paid_orders)
        AS median_count
FROM daily_paid_raw;
~~~

Trung bình của cả kỳ bị kéo bởi **250** và **0**. Đoạn profiling này hữu ích để mô tả tập dữ liệu sau khi chốt, nhưng **không được dùng toàn bộ tháng làm baseline để giả lập detector chạy online vào 11/11** vì chứa giá trị tương lai.

### 5.4. Tính rolling median/MAD chỉ từ quá khứ

Dùng **LATERAL** để với mỗi ngày g, lấy những quan sát h trong **bảy ngày lịch trước g**, không lấy ngày g và không lấy ngày tương lai.

~~~sql
CREATE TEMP VIEW daily_anomaly_scores AS
SELECT
    g.event_day,
    g.paid_orders,
    g.has_observation,
    b.n_history,
    b.median_history,
    m.mad_history,
    CASE
        WHEN g.paid_orders IS NOT NULL
         AND b.n_history >= 5
         AND m.mad_history > 0
        THEN round(
            (
                (g.paid_orders - b.median_history)
                / NULLIF(1.4826 * m.mad_history, 0)
            )::numeric,
            2
        )
        ELSE NULL
    END AS robust_z,
    CASE
        WHEN NOT g.has_observation
            THEN 'MISSING_BUCKET'
        WHEN b.n_history < 5
            THEN 'COLD_START'
        WHEN m.mad_history IS NULL
            THEN 'UNKNOWN_BASELINE'
        WHEN m.mad_history = 0
         AND g.paid_orders = b.median_history
            THEN 'NORMAL_FLAT'
        WHEN m.mad_history = 0
            THEN 'UNKNOWN_ZERO_MAD'
        WHEN (g.paid_orders - b.median_history)
            / NULLIF(1.4826 * m.mad_history, 0) >= 3.5
            THEN 'HIGH_SPIKE'
        WHEN (g.paid_orders - b.median_history)
            / NULLIF(1.4826 * m.mad_history, 0) <= -3.5
            THEN 'LOW_DROP'
        ELSE 'NORMAL'
    END AS anomaly_status
FROM daily_expected_grid AS g
LEFT JOIN LATERAL (
    SELECT
        count(*) AS n_history,
        percentile_cont(0.5)
          WITHIN GROUP (ORDER BY h.paid_orders)
          AS median_history
    FROM daily_expected_grid AS h
    WHERE h.event_day < g.event_day
      AND h.event_day >= g.event_day - 7
      AND h.paid_orders IS NOT NULL
) AS b ON TRUE
LEFT JOIN LATERAL (
    SELECT
        percentile_cont(0.5)
          WITHIN GROUP (
              ORDER BY abs(h.paid_orders - b.median_history)
          ) AS mad_history
    FROM daily_expected_grid AS h
    WHERE h.event_day < g.event_day
      AND h.event_day >= g.event_day - 7
      AND h.paid_orders IS NOT NULL
) AS m ON TRUE;
~~~

**Tại sao dùng hai phép aggregate?** Median của dữ liệu lịch sử phải tính trước; MAD là median của các **độ lệch tuyệt đối so với median đó**.

**Tại sao dùng bảy ngày lịch thay vì bảy hàng đã nhận?** Khi ngày 13/11 thiếu, phạm vi của baseline ngày 14 phải vẫn là **07–13/11**. Dùng bảy hàng mới nhất sẽ kéo thêm một ngày ngoài cửa sổ và thay đổi ngữ nghĩa phép đo.

**Tại sao dùng NULLIF?** Nếu MAD=0 thì không chia cho 0; kết quả được phân loại theo nhánh NORMAL_FLAT/UNKNOWN_ZERO_MAD.

### 5.5. Kiểm tra kết quả từng ngày

~~~sql
SELECT
    event_day,
    paid_orders,
    n_history,
    round(median_history::numeric, 2) AS median_history,
    round(mad_history::numeric, 2) AS mad_history,
    robust_z,
    anomaly_status
FROM daily_anomaly_scores
ORDER BY event_day;
~~~

Những điểm cần chú ý:

| Ngày | Giá trị | n lịch sử | Median | MAD | robust z | Nhãn |
|---|---:|---:|---:|---:|---:|---|
| 01/11 | 100 | 0 | NULL | NULL | NULL | COLD_START |
| 05/11 | 103 | 4 | 100,5 | 1,0 | NULL | COLD_START |
| **11/11** | **250** | **7** | **101** | **1** | **+100,50** | **HIGH_SPIKE** |
| **13/11** | **NULL** | **7** | có thể tính | có thể tính | NULL | **MISSING_BUCKET** |
| **14/11** | **0** | **6** | **101,5** | **2** | **−34,23** | **LOW_DROP** |
| 18/11 | 101 | 6 | 102,5 | 2 | khoảng −0,51 | NORMAL |

Ngày thiếu vẫn có thể có median/MAD của những ngày trước, nhưng **không có x_t để tính robust z**.

### 5.6. Tổng hợp chỉ số đúng mẫu số

~~~sql
WITH metrics AS (
    SELECT
        count(*) AS expected_days,
        count(*) FILTER (
            WHERE has_observation
        ) AS observed_days,
        count(*) FILTER (
            WHERE anomaly_status = 'MISSING_BUCKET'
        ) AS missing_days,
        count(*) FILTER (
            WHERE anomaly_status = 'COLD_START'
        ) AS cold_start_days,
        count(*) FILTER (
            WHERE anomaly_status IN (
                'HIGH_SPIKE', 'LOW_DROP'
            )
        ) AS flagged_days,
        count(*) FILTER (
            WHERE anomaly_status IN (
                'NORMAL', 'NORMAL_FLAT',
                'HIGH_SPIKE', 'LOW_DROP'
            )
        ) AS scored_days,
        count(*) FILTER (
            WHERE anomaly_status IN (
                'UNKNOWN_BASELINE', 'UNKNOWN_ZERO_MAD'
            )
        ) AS other_unknown_days
    FROM daily_anomaly_scores
)
SELECT
    *,
    round(
        100.0 * observed_days / nullif(expected_days, 0), 2
    ) AS observation_coverage_pct,
    round(
        100.0 * flagged_days / nullif(scored_days, 0), 2
    ) AS flagged_rate_among_scored_pct
FROM metrics;
~~~

Kết quả kỳ vọng:

~~~text
expected_days                  = 18
observed_days                  = 17
missing_days                   = 1
cold_start_days                = 5
flagged_days                   = 2
scored_days                    = 12
other_unknown_days             = 0
observation_coverage_pct       = 94.44
flagged_rate_among_scored_pct  = 16.67
~~~

Nên hiển thị **số ngày được chấm**, số ngày thiếu và số ngày cold start cùng tỷ lệ. Nếu loại ngày thiếu/cold start khỏi mọi mẫu số mà không nói, tỷ lệ có thể nhìn tốt hơn nhưng không phản ánh độ bao phủ thật.

### 5.7. Kiểm soát duplicate ở staging

Bảng tổng hợp có PRIMARY KEY theo ngày; dữ liệu thô hoặc staging có thể có nhiều dòng cùng grain/version. Một truy vấn kiểm tra mẫu:

~~~sql
-- Giả định có bảng staging ngoài ví dụ:
-- raw_daily_stage(event_day, source_system,
--                 snapshot_version, paid_orders)
-- Không chạy đoạn này nếu chưa tạo staging tương ứng.
SELECT
    event_day, source_system, snapshot_version,
    count(*) AS rows_with_same_version
FROM raw_daily_stage
GROUP BY event_day, source_system, snapshot_version
HAVING count(*) > 1;
~~~

Nếu có nhiều **revision hợp lệ** của cùng một ngày thì chưa chắc là duplicate; phải có chính sách chọn version hiệu lực, lineage và audit. Không dùng DISTINCT ON, MIN, MAX hay AVG tùy ý để “làm sạch” cảnh báo.

### 5.8. Kiểm tra nguồn hoặc kênh hoàn toàn vắng mặt

Nếu có ba kênh WEB, APP, STORE, phải lập **expected_day × expected_channel** từ registry, rồi LEFT JOIN số liệu đã nhận. Nếu chỉ GROUP BY những hàng đã tới, **STORE bị mất toàn bộ** có thể không tạo bất kỳ dòng cảnh báo nào.

Ở production, metric coverage nên có mẫu số từ **source manifest**, không chỉ từ bảng đích. Đồng thời phải giữ những kênh được miễn trừ theo lịch và không tạo FAIL giả cho kênh không có nghĩa vụ gửi dữ liệu.


## 6. Thực hành Java 17: tính cùng phép đo

Chương trình Java dùng **LocalDate** cho trục ngày nghiệp vụ và **Map** chứa những ngày đã quan sát. Nó không thêm ngày 13/11 vào Map; một vòng lặp từ ngày 01 đến ngày 18 tạo đủ 18 ô kỳ vọng.

### 6.1. Code hoàn chỉnh

~~~java
import java.time.LocalDate;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.EnumMap;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

public final class TimeSeriesAnomalyInspector {
    enum Status {
        MISSING_BUCKET,
        COLD_START,
        NORMAL,
        NORMAL_FLAT,
        HIGH_SPIKE,
        LOW_DROP,
        UNKNOWN_ZERO_MAD
    }

    record DayCount(LocalDate day, int paidOrders) {}

    record Assessment(
        LocalDate day,
        Integer observedValue,
        int nHistory,
        Double median,
        Double mad,
        Double robustZ,
        Status status
    ) {}

    static DayCount d(int day, int paid) {
        return new DayCount(LocalDate.of(2026, 11, day), paid);
    }

    static double median(List<Double> input) {
        if (input.isEmpty()) {
            throw new IllegalArgumentException("Baseline trống");
        }
        List<Double> sorted = new ArrayList<>(input);
        sorted.sort(Comparator.naturalOrder());
        int n = sorted.size();
        return n % 2 == 1
            ? sorted.get(n / 2)
            : (sorted.get(n / 2 - 1)
                + sorted.get(n / 2)) / 2.0;
    }

    static Assessment assess(
            LocalDate day,
            Map<LocalDate, Integer> observed) {
        List<Double> history = new ArrayList<>();

        // Bảy NGÀY LỊCH trước t: không lấy t,
        // không lấy ngày tương lai và không thay NULL bằng 0.
        for (int back = 7; back >= 1; back--) {
            Integer previous =
                observed.get(day.minusDays(back));
            if (previous != null) {
                history.add(previous.doubleValue());
            }
        }

        Integer current = observed.get(day);
        if (current == null) {
            return new Assessment(day, null, history.size(),
                null, null, null, Status.MISSING_BUCKET);
        }

        if (history.size() < 5) {
            return new Assessment(day, current, history.size(),
                null, null, null, Status.COLD_START);
        }

        double med = median(history);
        List<Double> deviations = new ArrayList<>();
        for (double past : history) {
            deviations.add(Math.abs(past - med));
        }
        double mad = median(deviations);

        if (mad == 0.0) {
            Status status = current.doubleValue() == med
                ? Status.NORMAL_FLAT
                : Status.UNKNOWN_ZERO_MAD;
            return new Assessment(day, current, history.size(),
                med, mad, null, status);
        }

        double z = (current - med) / (1.4826 * mad);
        Status status;
        if (z >= 3.5) {
            status = Status.HIGH_SPIKE;
        } else if (z <= -3.5) {
            status = Status.LOW_DROP;
        } else {
            status = Status.NORMAL;
        }

        return new Assessment(day, current, history.size(),
            med, mad, z, status);
    }

    public static void main(String[] args) {
        List<DayCount> raw = List.of(
            d( 1, 100), d( 2, 102), d( 3,  99),
            d( 4, 101), d( 5, 103), d( 6,  98),
            d( 7, 102), d( 8, 100), d( 9, 101),
            d(10,  99), d(11, 250), d(12, 104),
            // Ngày 13/11 không có dòng.
            d(14,   0), d(15, 103), d(16, 100),
            d(17, 102), d(18, 101)
        );

        Map<LocalDate, Integer> observed = new HashMap<>();
        for (DayCount record : raw) {
            if (record.paidOrders() < 0) {
                throw new IllegalArgumentException(
                    "Số đơn không được âm");
            }
            if (observed.putIfAbsent(
                    record.day(), record.paidOrders()) != null) {
                throw new IllegalArgumentException(
                    "Duplicate bucket: " + record.day());
            }
        }

        Map<Status, Integer> counts =
            new EnumMap<>(Status.class);
        for (Status s : Status.values()) {
            counts.put(s, 0);
        }

        Map<LocalDate, Assessment> results = new HashMap<>();
        LocalDate first = LocalDate.of(2026, 11, 1);
        LocalDate last = LocalDate.of(2026, 11, 18);

        for (LocalDate day = first;
                !day.isAfter(last);
                day = day.plusDays(1)) {
            Assessment a = assess(day, observed);
            counts.merge(a.status(), 1, Integer::sum);
            results.put(day, a);

            System.out.printf(
                "%s value=%s n=%d status=%s z=%s%n",
                day,
                a.observedValue(),
                a.nHistory(),
                a.status(),
                a.robustZ()
            );
        }

        int normal = counts.get(Status.NORMAL)
                   + counts.get(Status.NORMAL_FLAT);
        int flagged = counts.get(Status.HIGH_SPIKE)
                    + counts.get(Status.LOW_DROP);

        if (results.size() != 18
                || observed.size() != 17
                || counts.get(Status.MISSING_BUCKET) != 1
                || counts.get(Status.COLD_START) != 5
                || counts.get(Status.HIGH_SPIKE) != 1
                || counts.get(Status.LOW_DROP) != 1
                || counts.get(Status.UNKNOWN_ZERO_MAD) != 0
                || normal != 10
                || flagged != 2
                || results.get(LocalDate.of(2026, 11, 11)).status()
                    != Status.HIGH_SPIKE
                || results.get(LocalDate.of(2026, 11, 13)).status()
                    != Status.MISSING_BUCKET
                || results.get(LocalDate.of(2026, 11, 14)).status()
                    != Status.LOW_DROP) {
            throw new AssertionError("Sai số đếm ví dụ");
        }

        System.out.println("Expected buckets=18");
        System.out.println("Observed buckets=" + observed.size());
        System.out.println("Missing buckets=1");
        System.out.println("Cold start=5");
        System.out.println("Normal=" + normal);
        System.out.println("Flagged=" + flagged);
        System.out.println("Scored=" + (normal + flagged));
    }
}
~~~

Kết quả tổng hợp kỳ vọng:

~~~text
Expected buckets=18
Observed buckets=17
Missing buckets=1
Cold start=5
Normal=10
Flagged=2
Scored=12
~~~

Các điểm được chú ý trong output từng ngày:

~~~text
2026-11-11 value=250 ... status=HIGH_SPIKE ...
2026-11-13 value=null ... status=MISSING_BUCKET ...
2026-11-14 value=0 ... status=LOW_DROP ...
~~~

### 6.2. Vì sao SQL và Java cần bộ kiểm thử chung?

- Cả hai dùng **bảy ngày lịch trước**, không phải bảy quan sát gần nhất.
- Cả hai bỏ bucket thiếu khỏi phép tính baseline nhưng **giữ bucket thiếu trong tập kỳ vọng**.
- Cả hai yêu cầu **tối thiểu năm điểm lịch sử**.
- Cả hai dùng median, MAD, **1,4826** và ngưỡng **±3,5**.
- SQL **percentile_cont** và Java dùng số dấu phẩy động; nếu giá trị gần ngưỡng, cần thống nhất quy tắc làm tròn **chỉ để hiển thị**, còn quyết định phải dựa trên giá trị chưa làm tròn.
- Cả hai giả định dữ liệu là **FINAL** và đã đối soát. Dữ liệu PROVISIONAL cần chính sách tránh flag giả.

Bộ mẫu 18 ngày chỉ minh họa tính nhất quán của quy tắc, không chứng minh detector có precision cao trên sản phẩm thật. Cần kiểm thử thêm chuỗi hằng, nhiều ngày missing, nhiều spike, ngày có revision, dữ liệu với mùa vụ và các timezone khác.

## 7. Baseline theo mùa vụ và phát hiện biến động dài hạn

### 7.1. Vì sao không dùng một baseline cho mọi ngày?

Một hệ thống B2B có thể có:

~~~text
Thứ Hai–Thứ Sáu: khoảng 95–115 đơn
Thứ Bảy:         khoảng 30–45 đơn
Chủ Nhật:        khoảng 25–40 đơn
~~~

Một Chủ nhật 35 đơn có thể hoàn toàn bình thường, dù thấp hơn median của cả tuần. Nếu so với tất cả ngày như nhau, detector tạo **false LOW_DROP**.

Giải pháp:

1. Chọn **ngữ nghĩa event date** và timezone.
2. Xây baseline theo **weekday** hoặc **hour-of-week** khi đủ chu kỳ.
3. Chỉ dùng lịch sử **đã chốt, có thể biết vào lúc đánh giá**.
4. Đánh dấu holiday/campaign theo chính sách, không tự xóa chúng.
5. Đòi **số quan sát tối thiểu** trong mỗi nhóm ngữ cảnh; thiếu thì COLD_START.

Ví dụ SQL tham khảo cho bảng lịch sử nhiều tuần, **không phải bảng tạm 18 ngày**:

~~~sql
-- Bảng giả định:
-- daily_series(event_day, value, final_state)
-- Cần ít nhất nhiều tuần dữ liệu đã FINAL.
SELECT
    cur.event_day,
    cur.value,
    (
        SELECT percentile_cont(0.5)
          WITHIN GROUP (ORDER BY hist.value)
        FROM daily_series AS hist
        WHERE hist.event_day < cur.event_day
          AND hist.event_day >= cur.event_day - 56
          AND extract(isodow FROM hist.event_day) =
              extract(isodow FROM cur.event_day)
          AND hist.final_state = 'FINAL'
          AND hist.value IS NOT NULL
    ) AS same_weekday_median
FROM daily_series AS cur;
~~~

Nếu chỉ có hai tuần lịch sử, baseline từng thứ chưa đủ tin cậy. Thay vì dùng median của một-hai điểm rồi báo chính xác cao, hãy trả **COLD_START**.

### 7.2. Một level shift có thể bị rolling baseline hấp thụ

Giả sử chuỗi đi từ mức quanh 100 lên 130 liên tục hai tuần. Rolling median có thể cảnh báo vài ngày đầu, sau đó **thích nghi với mức mới** và ngừng cảnh báo. Nếu mục tiêu là phát hiện thay đổi chế độ, cần thêm **CUSUM, EWMA, change-point detection** hoặc so baseline giữa các giai đoạn.

Cần kiểm tra liệu thay đổi do **kinh doanh thật, thêm nguồn/kênh, cập nhật logic tính, thay đổi data contract hay lỗi pipeline**.

### 7.3. Một điểm lỗi có thể ảnh hưởng baseline nhiều ngày

Một spike ngày 11/11 có thể tham gia baseline của những ngày 12–18/11. Rolling median chịu ảnh hưởng ít hơn mean, nhưng không hoàn toàn miễn nhiễm.

Sau khi có bằng chứng điểm lỗi, nếu quyết định **loại điểm đã xác nhận sai khỏi baseline**, phải ghi:

- Căn cứ lỗi đã được xác minh.
- Rule version, thời điểm và người phê duyệt.
- Những điểm đã được tái đánh giá do baseline thay đổi.
- Snapshot cũ và kết quả mới, liên kết revision.

Không lọc tất cả outlier để tạo baseline đẹp: một thay đổi kinh doanh thật có thể bị loại rồi gây báo sai kéo dài.


## 8. Đánh giá chất lượng cảnh báo dựa trên sự cố đã xác minh

Tỷ lệ điểm được detector gắn cờ (**flagged rate**) chỉ cho biết ngưỡng có bị vượt hay không. Nó **không bằng** tỷ lệ lỗi dữ liệu thật. Nếu một ngày tăng doanh thu do khuyến mại hợp lệ, điểm đó có thể là HIGH_SPIKE nhưng không phải DATA_DEFECT.

Để đo detector đúng tới mức nào, cần một tập **incident labels** được điều tra độc lập:

| Sự thật theo định nghĩa incident | Có cảnh báo | Không cảnh báo |
|---|---|---|
| **Có incident** | **TP** – cảnh báo đúng | **FN** – bỏ sót |
| **Không có incident** | **FP** – cảnh báo giả | **TN** – không cảnh báo đúng |

Các thước đo:

\[
\text{Alert precision}=\frac{TP}{TP+FP}
\]

\[
\text{Alert recall}=\frac{TP}{TP+FN}
\]

\[
F_1=\frac{2TP}{2TP+FP+FN}
\]

Giả sử có **một tập thí nghiệm khác**, không phải chuỗi 18 ngày ở trên: detector đưa ra sáu cảnh báo, bốn là sự cố thật và hai là cảnh báo giả; ngoài ra bỏ sót một sự cố.

~~~text
TP = 4
FP = 2
FN = 1

Alert precision = 4/6 ≈ 66.67%
Alert recall    = 4/5 = 80.00%
F1              = 8/(8+2+1) ≈ 72.73%
~~~

**Cần xác định thế nào là incident.** Nếu nhiệm vụ của DATA_QUALITY là phát hiện **dữ liệu sai**, một ngày bán được nhiều đơn thật không phải incident. Nếu mục tiêu khác là phát hiện **mọi thay đổi hoạt động lớn cần điều tra**, cùng ngày đó có thể là cảnh báo hữu ích. Không đổi định nghĩa nhãn sau khi xem kết quả chỉ để tăng chỉ số.

### 8.1. Không tự coi chưa được review là negative

Trong production, một số điểm chưa đủ chứng cứ để kết luận. Chúng cần nhãn **UNKNOWN_GOLD/NEEDS_REVIEW**, không gán bằng TN hoặc FP.

Nếu chỉ gán nhãn cho các điểm đã phát cờ, detector khó biết **bao nhiêu sự cố bị bỏ sót**. Phải lấy mẫu các điểm **không có cảnh báo**, những kênh mới, chuỗi có mùa vụ và các đoạn thiếu dữ liệu để đánh giá recall.

Metadata đánh giá cần gồm **gold_label_version, source evidence, reviewer, reviewed_at, effective_at** và lịch sử correction.

### 8.2. Ngưỡng theo tác động nghiệp vụ

- Ngưỡng quá thấp có thể tạo **alert fatigue**.
- Ngưỡng quá cao có thể bỏ sót incident.
- Có thể dùng **WARNING/CRITICAL** theo độ lệch, giá trị tuyệt đối và số nguồn ảnh hưởng.
- Với bất thường kéo dài, thử điều kiện **2 trong 3 kỳ** hoặc detector change point.
- Với count âm, timestamp vô lý, duplicate nghiêm trọng, dùng **rule cứng độc lập** với robust z.
- Nếu coverage chưa đạt hoặc dữ liệu chưa FINAL, phát **cảnh báo thiếu dữ liệu/kịp thời nguồn**, không tự xem phần quan sát là đầy đủ.

Ngưỡng được chọn trên **validation data** và đánh giá trên **holdout theo thời gian**; không tối ưu liên tục trên chính test set rồi công bố như hiệu suất tương lai.

## 9. Phân loại nguyên nhân và ứng cứu bất thường

### 9.1. Nhãn sau điều tra

| Verdict | Có nghĩa | Hành động |
|---|---|---|
| **DATA_DEFECT_CONFIRMED** | Đã có bằng chứng duplicate, thiếu nguồn, parse hoặc tính tổng sai | Sửa, quarantine, backfill và đối soát consumer |
| **REAL_BUSINESS_CHANGE** | Giá trị khác thường nhưng là hoạt động thật | Chấp nhận; cập nhật baseline theo policy |
| **BENIGN_SEASONALITY** | Quy luật mùa vụ hợp lệ, baseline chưa mô hình hóa | Tạo rule version phù hợp ngữ cảnh |
| **PENDING_LATE_DATA** | Bucket chưa chốt, late events còn tới | Hoãn kết luận thống kê cuối cùng |
| **UNKNOWN_REVIEW** | Chưa đủ chứng cứ đúng/sai | Giữ cờ, chỉ định owner |
| **INVALID_SOURCE_VALUE** | Giá trị ngoài miền hoặc timestamp vô lý | Xử lý validity riêng |

Không tự thay 250 thành median 101; cũng không tự điền 0 thành 100. Sửa số liệu cần **nguồn thẩm quyền, provenance và kiểm toán**.

### 9.2. Truy vết nguyên nhân spike/drop

Một danh sách kiểm tra hữu ích cho ngày 11/11 có 250 đơn:

1. **COUNT(*) so với COUNT(DISTINCT order_id)** để tìm record trùng.
2. Đối soát **ledger PAID** và các bản sửa trạng thái.
3. Kiểm tra **event_at vs ingested_at** để xác định sự kiện gửi dồn.
4. Kiểm tra JOIN cardinality, những thay đổi SQL/schema và pipeline version.
5. Kiểm tra source registry: có kênh mới hoặc nguồn bị mất không?
6. Xem campaign calendar, ngày lễ, marketing và những nguyên nhân nghiệp vụ thật.
7. Kiểm tra source offset, retry và backfill của các ngày trước.
8. Quan sát các chuỗi liên quan như gross revenue, refund, active users; chúng có cùng chuyển động hợp lý không?

Với ngày 14/11 có zero, cần kiểm tra liệu **source vẫn hoạt động**, có giao dịch thật, ledger có dữ liệu, kênh/store có đóng cửa hợp lệ, hay job trả giá trị mặc định khi upstream hỏng.

### 9.3. Luồng xử lý có kiểm toán

~~~mermaid
flowchart TD
    A["Source manifest + expected calendar"] --> B["Đối soát trạng thái FINAL và coverage"]
    B --> C["Validity / completeness / uniqueness"]
    C --> D["Detector theo metric + rule version"]
    D --> E{"NORMAL / FLAGGED / UNKNOWN?"}
    E -->|NORMAL| F["Công bố cùng provenance"]
    E -->|FLAGGED| G["Alert + baseline + snapshot"]
    E -->|UNKNOWN| H["Điều tra nguồn hoặc baseline"]
    G --> I["Đối soát ledger và bằng chứng"]
    H --> I
    I --> J["Correction / quarantine / replay"]
    J --> K["Tạo revision + tính lại chuỗi phụ thuộc"]
    K --> D
~~~

Không xóa các điểm flagged khỏi bảng nguồn rồi báo phần còn lại “sạch 100%”. Nếu một điểm sai được xử lý, cần giữ **raw, result cũ, reason code, rule version, source correction và bản mới**.

### 9.4. Replay an toàn và baseline phụ thuộc

Với cửa sổ **7 ngày trước**, sửa điểm ngày t có thể ảnh hưởng **baseline của những ngày t+1 đến t+7**. Nếu data product đã công bố chỉ số của các ngày đó, phải xác định cần **đánh giá lại** và giữ revision.

- Lưu raw events theo event_id và trạng thái nguồn.
- Upsert aggregate theo **metric + grain + event_day + version**, không INSERT nhân bản khi retry.
- Tách **bản số liệu nghiệp vụ** với **verdict bất thường**.
- Không tự loại mọi outlier khỏi baseline: có thể loại nhầm biến động thật.
- Nếu loại điểm đã xác minh sai khỏi baseline, ghi chính sách, bằng chứng, ngày áp dụng và version.
- Cảnh báo consumer về correction có ảnh hưởng đáng kể.

### 9.5. Routing cảnh báo

| Tình huống | Owner chính | Hướng ưu tiên |
|---|---|---|
| **MISSING_BUCKET** | Ingestion/platform | Source manifest, job, partition, heartbeat |
| **HIGH_SPIKE** | Data owner + DQ | Duplicates, chiến dịch, replay, ledger |
| **LOW_DROP** | Data owner + ingestion | Cửa hàng đóng, thiếu kênh, freshness |
| **INVALID_TIMESTAMP** | Source owner | Timezone, parser, clock skew |
| **COLD_START/UNKNOWN_ZERO_MAD** | Metric owner | Lịch sử, baseline, ngưỡng dự phòng |
| **LEVEL_SHIFT** | Business owner + platform | Deploy, phạm vi và thay đổi thật |
| **REVIEW_BACKLOG** | DQ operations | SLA điều tra, mức độ tác động |

Một incident nên ghi **metric, event_day, value, median, MAD, robust_z, n_history, expected/observed count, as_of, snapshot, owner và kết quả xác minh**. Tránh đưa dữ liệu cá nhân không cần thiết vào log.

## 10. Thiết kế metric contract và lịch sử đánh giá

### 10.1. Tách các chỉ số khác ý nghĩa

| Metric | Tử số/mẫu số hoặc đơn vị | Ý nghĩa |
|---|---|---|
| **OBSERVATION_COVERAGE** | Bucket có điểm / bucket kỳ vọng | Đầy đủ về thời gian |
| **COLD_START_RATE** | Bucket thiếu lịch sử / bucket kỳ vọng | Phần chưa thể chấm điểm |
| **SCORED_COVERAGE** | Bucket có baseline hợp lệ / bucket kỳ vọng | Khả năng đánh giá detector |
| **STATISTICAL_FLAG_RATE** | Bucket HIGH/LOW / bucket scored | Tỷ lệ vượt ngưỡng |
| **CONFIRMED_DEFECT_RATE** | Lỗi xác minh / điểm đã được review | Tỷ lệ dữ liệu sai thật trong tập review |
| **ALERT_PRECISION** | TP/(TP+FP) | Độ đáng tin của cảnh báo |
| **ALERT_RECALL** | TP/(TP+FN) | Khả năng tìm đủ sự cố |
| **SOURCE_FRESHNESS** | Tuổi bản ghi/heartbeat theo nguồn | Kịp thời cập nhật nguồn |
| **DETECTION_LATENCY** | Thời gian từ incident tới alert | Tốc độ phát hiện |
| **REVISION_COUNT** | Số lần sửa kết quả đã công bố | Độ ổn định của số liệu |

Nếu mẫu số bằng 0, trả **N/A**, không mặc định 100%. Không loại các nguồn bị mất khỏi mẫu số để làm đẹp tỷ lệ.

### 10.2. Bằng chứng đủ để tái hiện một run

Lưu tối thiểu:

~~~text
evaluation_run_id
metric_id / metric_version
detector_id / detector_version / threshold
scope / grain / source_snapshot_id
window_start / window_end / timezone
as_of / finalized_at / watermark
raw_value / n_history / median / MAD / robust_z
anomaly_status / reason_code / severity
expected_count / observed_count / missing_count
gold_incident_verdict / reviewer / reviewed_at
publication_state / revision / supersedes_run_id
~~~

**PROVISIONAL** cần hiển thị khi dữ liệu còn tới muộn. **FINAL** phải thỏa chính sách đối soát nguồn. Nếu kết quả đã FINAL được sửa, hãy phát **revision**, giữ bản cũ đã dùng để ra quyết định và liên kết lý do.

### 10.3. So sánh các kỳ công bằng

Trước khi kết luận hệ thống tốt hơn vì số cảnh báo giảm, kiểm tra:

- Tỷ lệ coverage có giảm vì nguồn ngừng gửi không?
- Số COLD_START/UNKNOWN có tăng khiến detector không còn kiểm tra đủ dữ liệu không?
- Có thay đổi **metric definition, scope, timezone, detector version, threshold** không?
- Hai kỳ có cùng trạng thái FINAL/PROVISIONAL không?
- Có biến động mùa vụ/ngày nghỉ hoặc thêm kênh mới không?
- Tỷ lệ được review và độ tin cậy nhãn incident có giống nhau không?
- Alert precision/recall và thời gian phát hiện có thay đổi không?

**Ít flag không tự đồng nghĩa ít lỗi.** Một detector không nhận đủ dữ liệu có thể không phát cờ nào.

## 11. Những bẫy thường gặp

### 11.1. Look-ahead leakage

Tính baseline từ **toàn bộ tháng** rồi đánh giá ngày 11/11 có thể dùng dữ liệu của ngày 12–30/11 chưa tồn tại tại thời điểm vận hành. Phân tích hồi cứu có thể dùng toàn tháng nếu công bố rõ, nhưng **backtest online** phải dùng những dữ liệu có thể biết **trước thời điểm đánh giá**.

Ngay cả event time thuộc ngày cũ cũng có thể được backfill sau này. Muốn tái hiện lịch sử thật, cần **recorded_at/availability time hoặc source snapshot tại as_of**, không chỉ dựa vào ngày phát sinh.

### 11.2. Dùng x_t trong baseline của x_t

Một spike tham gia tính median/MAD của chính mình có thể dịch baseline theo nó. Bài dùng **trailing-exclusive window**: chỉ những ngày **trước t**.

### 11.3. Gộp các nguồn không đồng nhất

Một kênh tăng và kênh khác giảm có thể triệt tiêu trong tổng. Đo cả **per-channel/per-region**, báo source coverage và giữ scope có version. Nếu một nguồn mất hoàn toàn, chỉ xem GROUP BY nguồn hiện diện sẽ không thấy lỗi.

### 11.4. Sai timezone hoặc bucket boundary

Nếu GROUP BY ngày theo UTC nhưng gọi đó là ngày Việt Nam, giao dịch gần nửa đêm có thể bị gán sai. Những khu vực có DST có ngày địa phương dài 23 hoặc 25 giờ; dùng **calendar + timezone**, không cộng giây cố định cho mọi ngày.

### 11.5. Multiple testing và alert fatigue

Với hàng trăm nghìn chuỗi giám sát, vẫn có thể xuất hiện nhiều false flags dù threshold nghiêm ngặt. Cần **dedup/grouping incident, severity, kiểm soát false discovery** phù hợp và ưu tiên theo tác động. Một sự cố nguồn tạo 20 điểm thấp liên tiếp có thể cần **một incident** với phạm vi 20 điểm thay vì 20 ticket rời rạc.

## 12. Bài tập tình huống

### Bài 1 — Missing và zero

Ngày 13/11 không có hàng, ngày 14/11 có hàng giá trị 0. Có được dùng COALESCE(value,0) rồi coi là hai ngày không bán hàng không? Nêu hậu quả.

### Bài 2 — Tính robust z cho spike

Lịch sử: **101, 103, 98, 102, 100, 101, 99**. Tính median, MAD, robust z khi giá trị hiện tại bằng **250**. Với threshold 3,5, trả trạng thái nào?

### Bài 3 — Baseline có missing

Ngày hiện tại bằng 0. Bảy ngày trước: **102, 100, 101, 99, 250, 104, thiếu một ngày**. Tính n_history, median, MAD, robust z và verdict.

### Bài 4 — Cold start và zero MAD

Chỉ có ba điểm lịch sử nhưng rule đòi năm. Trả trạng thái nào? Nếu có bảy điểm đều 100, ngày hiện tại bằng 120 thì xử lý MAD=0 thế nào?

### Bài 5 — Mùa vụ

Hệ thống bán khoảng 100 đơn mỗi ngày làm việc và khoảng 35 vào cuối tuần. Chủ nhật có 34 đơn. Có chắc chắn LOW_DROP không? Đề xuất baseline.

### Bài 6 — Dữ liệu tương lai

Một nhà phân tích dùng toàn tháng 11 để tạo baseline rồi đánh giá ngày 11/11. Vì sao việc này không tái hiện detector online? Nêu cách backtest đúng.

### Bài 7 — Spike do nghiệp vụ hay lỗi?

Ngày 11/11 có 250 đơn thay vì khoảng 100. Nêu ít nhất bốn bằng chứng để quyết định có sửa dữ liệu hay chấp nhận biến động thật.

### Bài 8 — Chỉ số 18 ngày

Có 18 bucket kỳ vọng, 17 quan sát, 5 COLD_START, 10 NORMAL, 2 FLAGGED, 1 MISSING. Tính observation coverage và flag rate trên tập đủ điều kiện chấm điểm. Có thể nói 16,67% dữ liệu sai không?

### Bài 9 — Tính độ chính xác cảnh báo

Một bộ nhãn sự cố có TP=4, FP=2, FN=1. Tính precision, recall, F1 và giải thích vì sao không thể suy các số này chỉ bằng số ngày bị detector gắn cờ.

### Bài 10 — Level shift

Một chuỗi chuyển từ mức 100 sang 130 trong hai tuần. Vì sao rolling median có thể ngừng cảnh báo? Cần thêm detector hoặc bằng chứng nào?

### Bài 11 — Thiết kế ba quy tắc production

Định nghĩa **MISSING_DAILY_BUCKET**, **DAILY_ROBUST_OUTLIER** và **STALE_SOURCE**: grain, tập kỳ vọng, cutoff, P/F/UNKNOWN, owner, severity và backfill.

### Bài 12 — Correction tác động nhiều ngày

Một sự kiện phát sinh ngày 05/11 nhưng đến muộn và làm tổng ngày 05 thay đổi. Với rolling baseline 7 ngày, những kết quả nào cần xem xét lại và phải lưu lịch sử gì?

### Đáp án và gợi ý

1. **Không.** Ngày 13 thiếu bằng chứng, ngày 14 có quan sát 0; COALESCE làm sai completeness và có thể tạo LOW_DROP giả.
2. Median **101**, MAD **1**, robust z ≈ **+100,50** → **HIGH_SPIKE**; cần điều tra trước khi kết luận lỗi.
3. **6 quan sát**, median **101,5**, MAD **2**, robust z ≈ **−34,23** → **LOW_DROP**.
4. Ba điểm → **COLD_START**. MAD=0 với x khác median → **UNKNOWN_ZERO_MAD** hoặc fallback đã duyệt; không chia 0.
5. **Không.** So với các Chủ nhật trước, xét ngày nghỉ, cửa hàng hoạt động và source coverage.
6. Có **look-ahead leakage**; dùng rolling-origin, chỉ dữ liệu và revision **đã biết trước t**.
7. Kiểm tra **COUNT DISTINCT order_id**, ledger nguồn, campaign, event_at/received_at, replay/queue, JOIN cardinality, source registry và deploy.
8. Coverage **17/18 ≈ 94,44%**, scored = **12**, flagged **2/12 ≈ 16,67%**. Flag chưa phải lỗi được xác minh.
9. Precision **4/6 ≈ 66,67%**, recall **4/5 = 80%**, F1 **8/11 ≈ 72,73%**; cần gold incident labels để biết TP/FP/FN thật.
10. Baseline trượt **thích nghi mức mới**. Dùng CUSUM/EWMA/change point và kiểm tra deploy/campaign/scope.
11. MISSING dựa vào **calendar/manifest và cutoff**; OUTLIER trên bucket FINAL có đủ lịch sử; STALE dựa vào **last_received_at/heartbeat**. Tách trạng thái chưa chắc chắn và ghi rule version.
12. Sửa ngày 05 có thể ảnh hưởng baseline **06–12/11**, ngoài kết quả riêng ngày 05. Tạo **revision** và giữ run/snapshot trước, reason và thời điểm công bố.

## 13. Checklist trước khi phát hành detector

- [ ] Xác định consumer, mục tiêu phát hiện và định nghĩa incident.
- [ ] Xác định metric, grain, event time, timezone, source registry và calendar.
- [ ] Phân biệt missing, zero, late arrivals, duplicate, out-of-order và provisional.
- [ ] Chạy rule validity/completeness/uniqueness trước detector thống kê.
- [ ] Baseline chỉ dùng dữ liệu quá khứ, không lấy x_t hoặc tương lai.
- [ ] Có chính sách n_history tối thiểu, cold start, MAD=0/IQR=0.
- [ ] Kiểm soát weekday, seasonality, holiday, trend và level shift khi cần.
- [ ] Có threshold, hướng HIGH/LOW, severity và minimum effect size.
- [ ] Không tự sửa outlier chỉ vì robust z-score lớn.
- [ ] Công bố expected/observed, P/F/UNKNOWN và scored coverage.
- [ ] Có incident labels, precision/recall và detection latency khi đủ chứng cứ.
- [ ] Kiểm thử tương đồng SQL/Java và rule version/time boundary.
- [ ] Có owner, runbook, alert grouping, quarantine, replay idempotent.
- [ ] Giữ as_of, source snapshot, watermark, FINAL/PROVISIONAL và revision.
- [ ] Có kế hoạch tính lại baseline phụ thuộc sau correction.
- [ ] Không coi detector tốt thay thế kiểm tra đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và kịp thời.

**Kết luận:** Phát hiện bất thường trong chuỗi thời gian bắt đầu từ **ngữ nghĩa điểm dữ liệu, trục thời gian, tập kỳ vọng và trạng thái chốt**, không phải từ công thức thống kê đơn lẻ. Khi kết hợp rolling median/MAD hoặc seasonal baseline với đối soát missing/zero/late/duplicate, xác minh incident, kiểm định SQL/Java và lưu lịch sử phiên bản, nhóm **DATA_QUALITY** có thể nhận diện vấn đề sớm mà không nhầm biến động kinh doanh hợp lệ với lỗi dữ liệu hoặc che khuất những khoảng thời gian thiếu quan sát.
