# Xử lý mẫu số bằng 0, null và kết quả không hữu hạn

## 1. Mục tiêu: một ô tỷ lệ phải có ý nghĩa trước khi có màu sắc

Trong module **OBSERVABILITY_VISUALIZATION_GRAFANA**, người học thiết kế dashboard Grafana để truy vấn và trực quan hóa **metrics, logs và traces** từ Prometheus, Loki, Tempo hoặc các nguồn tương thích; sử dụng **Explore, panels, variables, transformations, liên kết tín hiệu, phân quyền và provisioning** để điều tra sự cố. Trong chương **Ghép và tính toán**, bài này đi sâu vào điểm rất dễ tạo ra một báo cáo sai: **phép chia có mẫu số bằng 0, giá trị `null`, dữ liệu không tồn tại hoặc kết quả không hữu hạn như `NaN` và `±Inf`**.

Ví dụ bảng “5xx rate by service” có các hàng:

| Service | HTTP responses | Responses 5xx | Tỷ lệ hiển thị |
| --- | ---: | ---: | --- |
| checkout | 4.000 | 100 | 2,50% |
| catalog | 900 | 0 | 0,00% |
| preview | 0 | 0 | ? |
| billing | Không có dữ liệu | Không có dữ liệu | ? |
| payments | 0 | 3 | ? |
| worker | 200 | Không có dữ liệu 5xx | ? |

Nếu dùng quy tắc “mẫu số bằng 0 hoặc null thì cho tỷ lệ = 0%”, ba tình trạng rất khác nhau sẽ thành **màu xanh giống catalog**, khiến người trực ca có thể kết luận sai rằng preview, billing và payments đều khỏe. Ngược lại, nếu giữ mọi giá trị thành `NaN`/`Infinity` mà không giải thích, panel có thể khó hiểu, bị lọc mất hàng hoặc khiến phép tính phía sau tiếp tục sai.

Sau bài học, bạn có thể:

1. Phân biệt **0 đo được**, **null**, **không có series/hàng**, **`NaN`, `+Inf` và `-Inf`** ở datasource, query và Grafana data frame.
2. Xử lý mẫu số bằng 0 bằng **quy tắc nghiệp vụ tường minh**: không có traffic, thiếu telemetry, số liệu bất nhất hoặc phép chia hợp lệ.
3. Tính tỷ lệ đúng với **cùng grain, cùng time window và cùng scope**, nhất là khi sử dụng **Join by field** và **Add field from calculation**.
4. Viết **SQL `NULLIF`/`CASE`**, PromQL có điều kiện mẫu số và các kiểm tra riêng cho dữ liệu thiếu, không tạo tỷ lệ giả.
5. Dùng **Inspect, Explore, Table, Stat, Time series, value mappings, thresholds** để người xem thấy được dữ liệu không xác định.
6. Biết giới hạn khi suy tỷ lệ từ **Loki log lines** hoặc **Tempo sampled traces**, và cách kiểm chứng kết quả sau transformations.
7. Thực hành trên các trường hợp mẫu số 0, tử số 0, một phía join bị thiếu, số liệu quá cũ và giá trị không hữu hạn.

> **Nguyên tắc nền:** Không tồn tại một phép “điền 0” phù hợp cho mọi hệ thống. Phải định nghĩa ý nghĩa của sự thiếu vắng **từ dữ liệu nguồn và quy ước instrumentation**, rồi mới chọn công thức và cách hiển thị.

## 2. Bảng trạng thái: 0, null, No data, NaN và Infinity khác nhau ra sao?

| Trạng thái | Ý nghĩa thường gặp | Ví dụ | Có thể kết luận “0% lỗi” không? |
| --- | --- | --- | --- |
| **Giá trị số 0** | Một phép đo hiện diện và bằng 0 | 0 HTTP 5xx trong 900 responses quan sát được | **Có thể**, nếu số đo đúng và traffic/mẫu số dương |
| **`null`** | Có vị trí cho một field nhưng giá trị không xác định hoặc thiếu | Sau LEFT JOIN, trường errors của service không có bản ghi | **Không** nếu chưa có quy ước nguồn bảo đảm null nghĩa là zero |
| **No data / no rows / absent series** | Query không trả kết quả phù hợp | Không có samples trong range; selector sai label | **Không**; chưa biết do không traffic hay mất telemetry |
| **`NaN`** (*Not a Number*) | Kết quả phép toán không xác định hoặc một giá trị đặc biệt | `0 / 0` trong số học dấu phẩy động | **Không** |
| **`+Inf`** (*positive infinity*) | Giá trị vượt mọi số hữu hạn theo số học dấu phẩy động | `5 / 0` theo semantics kiểu float | **Không** |
| **`-Inf`** (*negative infinity*) | Giá trị âm vô hạn theo số học dấu phẩy động | `-5 / 0` theo semantics kiểu float | **Không** |
| **Query error** | Query không thực thi thành công | PostgreSQL báo division by zero | **Không**; khác hoàn toàn query hợp lệ trả rỗng |
| **Dữ liệu cũ (stale)** | Giá trị có tồn tại nhưng không còn phản ánh thời điểm hiện tại | Stat “0%” lấy từ mẫu cuối 20 phút trước | **Không** đối với trạng thái hiện tại nếu freshness không đạt |

Một số môi trường dùng **SQL `NULL`**, một số datasource trả **empty vector**, một số công cụ dùng **IEEE 754 NaN/Inf**, còn các API JSON có thể biểu diễn hoặc loại bỏ các giá trị đặc biệt theo quy ước riêng. **Đừng giả định mọi loại dữ liệu truyền nguyên vẹn qua datasource, JSON, data frame và visualization.**

### 2.1. Không cùng một lớp xử lý

- **`NULL` của SQL** là một giá trị thiếu/chưa biết trong ngữ nghĩa ba trị; các biểu thức như `5 / NULL` thường trả `NULL`.
- **`NaN`/`Inf`** là những giá trị số đặc biệt của phép tính hoặc kiểu số hỗ trợ chúng.
- **No data** có thể nghĩa là **không có hàng/series để render**, không phải một field chứa `null`.
- **Error state** có thể ngăn toàn bộ query trả frame, ngay cả khi dữ liệu nguồn còn tồn tại.
- **0** là một giá trị hữu hạn; nó chỉ có ý nghĩa “không có lỗi” khi **metric thật sự đo số lỗi** trong **một mẫu số có hiệu lực**.

## 3. Phép chia theo từng trường hợp: nhận biết trước khi “sửa”

Với một tỷ lệ `r = numerator / denominator`, hãy xét toán học và ngữ nghĩa riêng:

| Tử số | Mẫu số | Trong số học float | Với tỷ lệ HTTP 5xx |
| ---: | ---: | --- | --- |
| 0 | 900 | 0 | **0%** khi 900 responses có dữ liệu hợp lệ |
| 100 | 4.000 | 0,025 | **2,5%**; nếu nhân 100 để hiển thị |
| 0 | 0 | `NaN` | **Không xác định** vì không có mẫu số dương |
| 3 | 0 | `+Inf` | **Bất nhất:** không thể có 3 responses lỗi nếu tổng responses thật sự bằng 0 |
| -3 | 0 | `-Inf` | **Bất thường:** số lỗi âm không phải response count hợp lệ |
| `null` | 200 | `null` theo SQL | Thiếu tử số, chưa thể suy 0 lỗi |
| 0 | `null` | `null` theo SQL | Thiếu mẫu số, chưa thể tính tỷ lệ |
| 30 | -100 | -0,3 | Số hữu hạn nhưng **mẫu số âm không hợp lệ** cho request count |
| 120 | 100 | 1,2 | Số hữu hạn nhưng **120% 5xx** báo tử không phải tập con của mẫu hoặc dữ liệu sai |

**Điểm quan trọng:** “**kết quả hữu hạn**” chưa đủ chứng minh một tỷ lệ đúng. Một tỷ lệ âm, 120%, hoặc được tính từ số đếm trùng vẫn có thể là số hữu hạn. Hãy kiểm tra **miền giá trị** và **quan hệ tử–mẫu**.

### 3.1. SQL không nhất thiết trả NaN khi chia 0

Ví dụ trong PostgreSQL, phép chia numeric/integer với mẫu số bằng 0 thường gây **lỗi thực thi division by zero**, không tự trả `NaN` hay `Infinity`. Vì thế có hai nhóm xử lý:
- **Chặn lỗi phép tính** trước khi chia ở query, ví dụ `NULLIF(denominator, 0)` hoặc `CASE`.
- **Giải thích kết quả không xác định** bằng một trạng thái riêng trong dữ liệu đưa lên Grafana.

Không xây dashboard dựa trên giả định “mọi phép chia 0 sẽ được Grafana hiển thị là Infinity”.

## 4. Phân biệt bốn tình huống vận hành rất dễ nhầm

Cùng là một ô “0 / ?”, nhưng hành động vận hành khác nhau:

1. **Có traffic, không có lỗi:** `0 errors / 900 responses` là **0% lỗi quan sát được**, nếu counters/events hoạt động đúng.
2. **Không có traffic được xác nhận:** `0 / 0` cho biết **không thể đánh giá error rate từ khoảng đó**. Hệ thống có thể đang nhàn rỗi, hoặc traffic bị chặn ở một tầng khác; vẫn cần kiểm tra tuyến và tín hiệu liên quan.
3. **Thiếu telemetry:** không có hàng/series, có thể do scrape/ingest/labels/quyền. Không có cơ sở khẳng định 0 traffic hoặc 0 lỗi.
4. **Số liệu mâu thuẫn:** `3 errors / 0 requests` hoặc `120 errors / 100 responses` có thể do **khác scope, window, data source hoặc join bị nhân hàng**. Không sửa bằng cách ép tỷ lệ vào 0–100% rồi bỏ qua nguyên nhân.

Một panel chỉ có **giá trị phần trăm** không đủ phân biệt các trường hợp này. Hãy đặt cạnh nó **total responses, 5xx count, sample age hoặc telemetry health** khi cần.

## 5. Mẫu dữ liệu chuẩn dùng xuyên suốt bài

Giả sử đây là dữ liệu **giả định** của sáu service trong cùng khoảng 15 phút của environment `prod`:

| Service | `requests` | `errors_5xx` | Kết quả đáng tin | Trạng thái cần biểu diễn |
| --- | ---: | ---: | --- | --- |
| checkout | 4.000 | 100 | 2,50% | `OK` |
| catalog | 900 | 0 | 0,00% | `OK` |
| preview | 0 | 0 | Không xác định | `ZERO_DENOMINATOR` nếu dữ liệu thực sự ghi 0 traffic |
| billing | Không có hàng dữ liệu | Không có hàng dữ liệu | Không xác định | `NO_RECORDS` |
| payments | 0 | 3 | Không hợp lệ | `INVALID_COUNTS` |
| worker | 200 | `null` | Không xác định | `MISSING_NUMERATOR` |

Tất cả các rows có số đếm được giả định đã tổng hợp theo **cùng service, environment và time window**. Một dashboard ngoài đời còn cần xác định `requests` là **responses từ gateway**, **responses từ app** hay một boundary khác: “tổng requests” chỉ là mẫu số đúng nếu nó chứa cùng tập response events có thể sinh `errors_5xx`.

### 5.1. Không xóa hàng bất thường chỉ để Top N đẹp hơn

Nếu bạn dùng `Filter data by values` bỏ mọi hàng có `error_rate_pct = null`, service `payments` bị mất khỏi bảng dù nó có dấu hiệu **lỗi dữ liệu nghiêm trọng**. Nên thiết kế **data_status** hoặc một bảng kiểm tra bổ sung. Các lỗi kỹ thuật làm biến mất hàng không nên được hiển thị như danh sách service đã khỏe.

## 6. Trước phép chia: xác nhận grain, khóa join và time window

Trong chương **Ghép và tính toán**, phép chia thường xảy ra **sau Join by field** hoặc sau khi thêm một field tính toán. Trước khi chia, cần chắc chắn rằng hai cột thuộc **cùng một đơn vị quan sát**.

Ví dụ:

- Query A: `requests` theo `(environment, service, region, 15m)`.
- Query B: `errors_5xx` theo `(environment, service, status_code, 15m)`.
- Kết quả muốn có: `5xx rate` theo `(environment, service, region, 15m)`.

Ghép chỉ theo `service` không tạo được phân bổ 5xx theo region; nếu A có 2 hàng region và B có 3 hàng status, **SQL join theo service** có thể tạo **6 hàng**. Một phép chia số học trên các hàng đó có thể vẫn hữu hạn nhưng **không có ý nghĩa theo region**.

```mermaid
flowchart TD
    A["Nguồn A: total requests"] --> C["Xác nhận grain, scope, time range"]
    B["Nguồn B: 5xx errors"] --> C
    C --> D{"Có cùng grain và khóa duy nhất?"}
    D -->|"Không"| E["Aggregate lại hoặc sửa nguồn; không chia"]
    D -->|"Có"| F["Join phù hợp hoặc tính chung trong một query"]
    F --> G{"Dữ liệu đủ? denominator > 0? counts hợp lệ?"}
    G -->|"Có"| H["Tính ratio và đơn vị"]
    G -->|"Không"| I["Giữ NULL/No data + data_status"]
    H --> J["Inspect / Table / Time series"]
    I --> J
```

**Quy tắc:** khi hai series vừa khác time range vừa khác grain, `NULLIF`/`clamp_min` không thể chữa sai ngữ nghĩa. Trước hết phải **chọn đúng tập dữ liệu và phép ghép**.

### 6.1. Không lấy tỷ lệ tổng bằng trung bình đơn giản các tỷ lệ con

| Region | Responses | 5xx | Tỷ lệ 5xx |
| --- | ---: | ---: | ---: |
| ap | 8.000 | 40 | 0,5% |
| eu | 2.000 | 60 | 3,0% |

Trung bình `(0,5% + 3,0%)/2 = 1,75%` **không** phải tỷ lệ toàn service. Phép tính đúng:

```text
overall_error_rate_pct
  = 100 × (40 + 60) / (8000 + 2000)
  = 1,0%
```

Chỉ thực hiện ratio-of-sums khi tổng mẫu số **dương** và dữ liệu cùng định nghĩa. Khi một region thiếu mẫu số, không âm thầm bỏ vùng đó rồi gọi kết quả là “toàn hệ thống” nếu phạm vi thực đã bị thu hẹp.

## 7. Thiết kế cột data_status trước khi định dạng màu

Một bảng vận hành nên trả **tỷ lệ và lý do không thể tính tỷ lệ** tách biệt.

| `data_status` minh họa | Điều kiện điển hình | Cách hiển thị hợp lý |
| --- | --- | --- |
| `OK` | `requests > 0`, `0 <= errors <= requests`, dữ liệu còn mới/đủ tin cậy | Hiển thị % theo ngưỡng có căn cứ |
| `ZERO_DENOMINATOR` | `requests = 0` với count có xác nhận | “Không có mẫu số” hoặc “Không có traffic quan sát được” |
| `NO_RECORDS` | Không có hàng aggregate cho service kỳ vọng | “Không có dữ liệu” và điều tra nguồn |
| `MISSING_NUMERATOR` | Có mẫu số nhưng trường lỗi null/không có đối ứng | “Thiếu số liệu lỗi”, chưa suy thành 0 |
| `MISSING_DENOMINATOR` | Có số lỗi nhưng không có tổng tương ứng | “Thiếu mẫu số”, chưa tính tỷ lệ |
| `INVALID_COUNTS` | Counts âm, `errors > requests` hoặc `errors > 0` khi `requests=0` | “Dữ liệu bất nhất”, kiểm tra query/join |
| `STALE_DATA` | Mẫu cuối quá cũ so với ngưỡng độ mới đã định | “Dữ liệu cũ”, tránh đọc là trạng thái hiện tại |
| `QUERY_ERROR` | Backend/datasource lỗi thực thi | Hiển thị lỗi truy vấn riêng, không giả là `OK` |

Các tên trên là **quy ước thiết kế bài học**, không phải status mặc định của Grafana. Một hệ thống có thể cần thêm `INSUFFICIENT_SAMPLE`, `SAMPLED`, `PARTIAL_COVERAGE` hoặc `UNKNOWN`.

**Lưu ý thứ tự ưu tiên:** với `requests=0, errors=3`, nên đánh dấu **INVALID_COUNTS** trước `ZERO_DENOMINATOR`. Một mẫu số 0 có **tử số dương** không đơn thuần nghĩa “không traffic”, mà còn cho thấy dữ liệu không nhất quán.

## 8. SQL: chặn chia cho 0 bằng NULLIF

Giả định PostgreSQL có bảng hoặc CTE `service_counts` với fields numeric `service, requests, errors_5xx`. Cách phổ biến để tránh lỗi phép chia là:

```sql
SELECT
  service,
  requests,
  errors_5xx,
  100.0 * errors_5xx / NULLIF(requests, 0)
    AS error_rate_pct
FROM service_counts;
```

`NULLIF(requests, 0)` trả `NULL` nếu `requests=0`. Do đó, `100.0 * errors_5xx / NULL` trả **NULL** thay vì thực hiện chia cho 0. Nếu `requests` đã null, kết quả cũng là null.

Nhưng **`NULLIF` chỉ chặn một lỗi toán học**, nó **không** kiểm tra `errors_5xx <= requests`, số âm, dữ liệu cũ hoặc null đến từ một join thiếu đối ứng.

### 8.1. CASE để kiểm tra tính hợp lệ trước khi chia

Nếu dữ liệu là HTTP response counts, một công thức chặt chẽ hơn:

```sql
SELECT
  service,
  requests,
  errors_5xx,
  CASE
    WHEN requests IS NULL OR errors_5xx IS NULL THEN NULL
    WHEN requests <= 0 THEN NULL
    WHEN errors_5xx < 0 OR errors_5xx > requests THEN NULL
    ELSE ROUND(
      100.0 * errors_5xx / NULLIF(requests, 0),
      2
    )
  END AS error_rate_pct
FROM service_counts;
```

- Khi `requests > 0` và `errors_5xx = 0`: trả **0%** hợp lệ.
- Khi `requests = 0`: trả **NULL**, không ép 0%.
- Khi `errors_5xx > requests`: trả **NULL** để tránh một tỷ lệ vô nghĩa.
- Khi một phía null: giữ **NULL**, cần truy ngược nguồn.

Đặt `100.0` giúp tránh nhầm phép chia kiểu integer trong những hệ SQL có quy tắc khác nhau; kiểu numeric thực tế vẫn cần kiểm tra. **CASE** chỉ là một phần của mô hình chất lượng dữ liệu: giữ thêm **`data_status`** để người dùng biết *vì sao* tỷ lệ null.

### 8.2. Vì sao không dùng COALESCE cho mọi NULL?

Biểu thức sau trông tiện nhưng có thể **đánh đồng thiếu dữ liệu với 0 lỗi**:

```sql
COALESCE(
  100.0 * errors_5xx / NULLIF(requests, 0),
  0
) AS error_rate_pct
```

Nếu `requests=0` hoặc một field thiếu, kết quả thành **0%**. Đây là lựa chọn không an toàn khi tình trạng thiếu có thể do scrape/ingest hoặc join mismatch. Chỉ dùng một fallback 0 khi **hợp đồng dữ liệu đã xác nhận** tình trạng cụ thể đó **thực sự có nghĩa là 0** và bạn vẫn có cách phân biệt nhóm **không có mẫu số** nếu tỷ lệ được công bố.

## 9. SQL: trả cả tỷ lệ lẫn lý do không tính được

Giả sử bảng `service_window_rollups` có **một row cho mỗi service và window** trong environment; fields:

```text
window_start (timestamptz)
environment (text)
service (text)
requests (numeric, có thể NULL khi thiếu)
errors_5xx (numeric, có thể NULL khi thiếu)
```

Một query tập hợp theo service trong time range Grafana chọn:

```sql
WITH counts AS (
  SELECT
    service,
    COUNT(*) AS observed_buckets,
    SUM(requests) AS requests,
    SUM(errors_5xx) AS errors_5xx
  FROM service_window_rollups
  WHERE $__timeFilter(window_start)
    AND environment = 'prod'
  GROUP BY service
)
SELECT
  service,
  observed_buckets,
  requests,
  errors_5xx,
  CASE
    WHEN requests IS NULL THEN 'MISSING_DENOMINATOR'
    WHEN errors_5xx IS NULL THEN 'MISSING_NUMERATOR'
    WHEN requests < 0 OR errors_5xx < 0
      OR errors_5xx > requests THEN 'INVALID_COUNTS'
    WHEN requests = 0 THEN 'ZERO_DENOMINATOR'
    ELSE 'OK'
  END AS data_status,
  CASE
    WHEN requests > 0
      AND errors_5xx >= 0
      AND errors_5xx <= requests
    THEN ROUND(100.0 * errors_5xx / NULLIF(requests, 0), 2)
    ELSE NULL
  END AS error_rate_pct
FROM counts
ORDER BY service;
```

**Cách đọc đúng:**

- `COUNT(*)` đếm **buckets/records**, không tự là số HTTP responses; một service có 10 buckets không nghĩa có 10 requests.
- `SUM` sẽ bỏ qua các giá trị null; nếu **chỉ một số buckets** null, `SUM` các buckets còn lại có thể tạo một tỷ lệ **có vẻ hữu hạn nhưng thiếu coverage**. Phần 10 bổ sung kiểm tra điều này.
- `GROUP BY service` chỉ xuất ra service **có ít nhất một row trong khoảng**. Service không có row **biến mất**, không xuất thành `requests=0`.
- Trạng thái `ZERO_DENOMINATOR` phù hợp cho một row/bucket được ghi nhận với `requests=0`; nó **chưa đủ chứng minh pipeline còn tốt** nếu thời gian mẫu hoặc thông tin completeness không được kiểm tra.
- Ví dụ giả định bảng rollup đã tránh đếm trùng buckets; nếu có nhiều shards trùng khóa, `SUM` có thể đếm đôi. Cần kiểm tra grain và khóa giống nội dung chương ghép dữ liệu.

## 10. SQL: phát hiện thiếu hàng và thiếu một phần dữ liệu

### 10.1. Hiển thị service kỳ vọng nhưng không có records

Một Table chỉ dựa vào `GROUP BY` của bảng dữ liệu sẽ **không có hàng** cho service hoàn toàn mất telemetry. Nếu tổ chức có bảng danh mục service **được phép truy vấn và bảo đảm unique theo `(environment, service)`**, có thể dùng `LEFT JOIN`:

```sql
WITH counts AS (
  SELECT
    service,
    COUNT(*) AS observed_buckets,
    SUM(requests) AS requests,
    SUM(errors_5xx) AS errors_5xx,
    MAX(window_start) AS last_bucket
  FROM service_window_rollups
  WHERE $__timeFilter(window_start)
    AND environment = 'prod'
  GROUP BY service
)
SELECT
  expected.service,
  c.observed_buckets,
  c.requests,
  c.errors_5xx,
  c.last_bucket,
  CASE
    WHEN c.observed_buckets IS NULL THEN 'NO_RECORDS'
    WHEN c.requests IS NULL THEN 'MISSING_DENOMINATOR'
    WHEN c.errors_5xx IS NULL THEN 'MISSING_NUMERATOR'
    WHEN c.requests < 0 OR c.errors_5xx < 0
      OR c.errors_5xx > c.requests THEN 'INVALID_COUNTS'
    WHEN c.requests = 0 THEN 'ZERO_DENOMINATOR'
    ELSE 'OK'
  END AS data_status,
  CASE
    WHEN c.requests > 0
      AND c.errors_5xx >= 0
      AND c.errors_5xx <= c.requests
    THEN ROUND(100.0 * c.errors_5xx / NULLIF(c.requests, 0), 2)
    ELSE NULL
  END AS error_rate_pct
FROM service_inventory AS expected
LEFT JOIN counts AS c
  ON expected.service = c.service
WHERE expected.environment = 'prod'
ORDER BY expected.service;
```

Điểm mấu chốt:
- `LEFT JOIN` giữ service **được kỳ vọng** ngay cả khi không có dữ liệu đo.
- Lọc điều kiện của `counts` trong CTE, **không đặt `WHERE c.requests > 0` ở ngoài** nếu bạn muốn giữ rows bị thiếu sau left join.
- `service_inventory` phải có một row mỗi service cho môi trường được chọn. Nếu có metadata trùng, join có thể nhân hàng và làm báo cáo sai.
- `NO_RECORDS` nghĩa là **không quan sát thấy bản ghi trong nguồn đó**, không chứng minh service không nhận request. Cần thêm sức khỏe scrape/ingest và tín hiệu độc lập.

### 10.2. Kiểm tra các buckets một phần bị null

Giả sử một service có 5 buckets, trong đó 2 buckets `errors_5xx` null. `SUM(errors_5xx)` vẫn có thể trả số từ 3 buckets còn lại. Bạn cần một chỉ báo coverage:

```sql
SELECT
  service,
  COUNT(*) AS bucket_rows,
  COUNT(requests) AS buckets_with_requests,
  COUNT(errors_5xx) AS buckets_with_error_counts,
  SUM(requests) AS requests,
  SUM(errors_5xx) AS errors_5xx
FROM service_window_rollups
WHERE $__timeFilter(window_start)
  AND environment = 'prod'
GROUP BY service;
```

Nếu `buckets_with_requests < bucket_rows` hoặc `buckets_with_error_counts < bucket_rows`, hãy đánh dấu **PARTIAL_COVERAGE** trước khi công bố một tỷ lệ trên toàn time range. `COUNT(column)` bỏ qua null trong SQL; khác với `COUNT(*)` đếm mọi row. Cần kiểm tra thêm **số buckets kỳ vọng theo lịch thu thập** và các gaps thời gian, vì 3 rows đầy đủ không chứng minh 5 buckets đều đã đến.

## 11. Grafana: Add field from calculation không tự sửa mẫu số

Trong panel editor, transformation **Add field from calculation** có thể dùng **Binary operation** để tạo một field mới từ hai fields numeric, ví dụ:

```text
Field A: errors_5xx
Operator: /
Field B: requests
Alias: error_ratio
```

Nếu cần biểu diễn **% (0–100)**, phải bảo đảm công thức nhân 100 ở query hoặc transformation/formatter tương ứng; đừng gắn Unit Percent (0–100) cho giá trị `0,025` rồi tuyên bố nó là `2,5%`.

**Rủi ro trực tiếp:** Binary operation có thể nhận mẫu số `0`, `null` hoặc một field không tồn tại sau join. Kết quả có thể được thể hiện là một giá trị đặc biệt, null, missing hoặc lỗi tùy cách xử lý field type/phiên bản. Không giả định Grafana sẽ tự chọn một chính sách nghiệp vụ “an toàn”.

### 11.1. Quy trình đặt calculation đúng chỗ

```mermaid
flowchart TD
    A["Query A: requests"] --> C["Kiểm tra grain, scope, freshness"]
    B["Query B: errors_5xx"] --> C
    C --> D["Pre-aggregate về cùng khóa"]
    D --> E["Join hoặc query chung"]
    E --> F["Kiểm tra missing/invalid/zero denominator"]
    F --> G["Add field from calculation khi đầu vào hợp lệ"]
    G --> H["Unit, value mapping, thresholds"]
    H --> I["Table / Time series / Stat + Inspect"]
```

Một chuỗi `Join by field → Add field from calculation → Reduce → Value mappings` chỉ đúng nếu **Join by field** không làm nhân bản rows, và các phép biến đổi phía sau không làm mất tín hiệu missing.

### 11.2. Vì sao nên bảo vệ ở query khi có thể?

- SQL `CASE` có thể trả **numeric ratio + data_status** nhất quán, đồng thời kiểm tra các điều kiện dữ liệu.
- PromQL có thể lọc series có mẫu số không hợp lệ và dùng query trạng thái riêng.
- Một dashboard có nhiều panels/alerts có thể **tái sử dụng công thức chuẩn** tại nguồn/recording rule thay vì mỗi panel tự đặt một hành vi `null` khác nhau.
- Value mapping trong panel chỉ đổi **định dạng nhìn thấy**, không tạo hợp đồng dữ liệu có thể tái sử dụng cho backend.

Nếu data source không hỗ trợ query có phép bảo vệ hoặc đang làm bài tập trên frame nhỏ, có thể dùng transformations, nhưng phải kiểm tra đầy đủ từng trường hợp từ phần 5.

## 12. Join by field: null do không khớp khóa không phải số 0

Giả sử hai query theo service:

**A — traffic**

| service | requests |
| --- | ---: |
| checkout | 4.000 |
| catalog | 900 |
| worker | 200 |

**B — errors 5xx**

| service | errors_5xx |
| --- | ---: |
| checkout | 100 |
| catalog | 0 |

Nếu dùng **OUTER JOIN** theo service, hàng `worker` có thể có `errors_5xx = null`. Kết quả này có thể do:

- B thực sự **không có series 5xx vì không xảy ra lỗi**, theo một hợp đồng instrumentation cụ thể.
- B mất dữ liệu hoặc query B bị lọc khác `environment`/time range.
- B dùng label `service_name` không được ánh xạ đúng.
- Hai query có step/time bucket khác nhau.
- Một bên trả “worker” nhưng bên kia trả “worker-api”, không cùng khóa.

**Không tự `COALESCE(null,0)`** khi chưa loại bỏ các trường hợp thiếu telemetry. Nếu dùng **INNER JOIN**, hàng worker có thể biến mất hoàn toàn; một bảng “chỉ còn service khỏe” vì thiếu rows còn nguy hiểm hơn.

### 12.1. Kiểm tra uniqueness trước khi chia

Nếu Query A có một hàng mỗi `(service, region)` còn B một hàng mỗi `service`, ghép theo service sẽ lặp `errors_5xx` trên mọi region. Một tỷ lệ vùng có thể trở thành **5% hoặc 1%** dù tử số chung service không thể phân bổ theo vùng. Đây là **sai grain**, không phải lỗi mẫu số 0. Thay đổi NULL mapping không sửa được sai lệch.

### 12.2. Kiểm tra cardinality và time alignment

Trước phép tính, ghi lại:
- Số rows và distinct keys của A/B.
- Grain chính xác của từng nguồn.
- Tên fields, types và labels.
- Time picker, query window `[5m]`/`[15m]`, time override và step.
- Số rows sau Join/Group by/Reduce; tổng `requests`, tổng `errors_5xx` trước/sau join.
- Hàng nào bị `null` hoặc bị loại; tại sao.

Trong Grafana, **Inspect → Data** và preview của từng transformation là điểm bắt đầu; nếu cần, chạy hai query riêng trong Explore để xác minh.

## 13. Prometheus: mẫu số 0, NaN và các series không xuất hiện

Prometheus và PromQL có số học kiểu floating-point, nên một phép chia có thể tạo `+Inf`, `-Inf` hoặc `NaN` khi các vectors tương ứng thực sự có giá trị và gặp mẫu số 0. Nhưng **thiếu series** lại thường gây **không có phần tử kết quả**, không phải giá trị `NaN`.

Giả định có counter `http_requests_total` với labels `environment`, `service` và `status`:

**Tử số — 5xx responses/giây (cửa sổ 5 phút):**

```promql
sum by (service) (
  rate(http_requests_total{
    environment="prod",
    status=~"5.."
  }[5m])
)
```

**Mẫu số — mọi responses/giây:**

```promql
sum by (service) (
  rate(http_requests_total{
    environment="prod"
  }[5m])
)
```

**Tỷ lệ (%) khi đủ dữ liệu:**

```promql
100 *
sum by (service) (
  rate(http_requests_total{
    environment="prod",
    status=~"5.."
  }[5m])
)
/
sum by (service) (
  rate(http_requests_total{
    environment="prod"
  }[5m])
)
```

**Điều cần xác minh trước khi dùng:**

1. Counter thực sự ghi nhận tập responses đầy đủ; `status=~"5.."` chọn tập con hợp lệ.
2. Hai `sum by (service)` có **cùng matching labels** và **cùng window**. Nếu dashboard có nhiều environments đồng thời, giữ cả `environment` khi cần, thay vì trộn.
3. Một service không phát series 5xx có thể **vắng tử số**, làm tỷ lệ thiếu hàng, không tự thành 0%.
4. Mẫu số 0 dù có series thật có thể tạo `NaN`/`Inf` tùy numerator.
5. `rate()` dựa trên mẫu trong cửa sổ, có xử lý counter resets và có thể không có kết quả khi **không đủ samples**; điều này khác với đo được tốc độ bằng 0.

### 13.1. Lọc series có mẫu số dương khi tính tỷ lệ

Ví dụ minh họa có thể dùng **set operator `and`** để chỉ giữ các service mà mẫu số lớn hơn 0:

```promql
(
  100 *
  sum by (service) (
    rate(http_requests_total{
      environment="prod",
      status=~"5.."
    }[5m])
  )
  /
  sum by (service) (
    rate(http_requests_total{
      environment="prod"
    }[5m])
  )
)
and on (service)
(
  sum by (service) (
    rate(http_requests_total{
      environment="prod"
    }[5m])
  ) > 0
)
```

Đây là **lọc kết quả ratio**, không phải chuyển `0/0` thành 0%: những service có denominator bằng 0 hoặc không có mẫu số phù hợp **không xuất hiện** trong query ratio này. Vì thế một dashboard nghiêm túc cần **bảng/series song song** cho `requests/s`, sự hiện diện của target và trường hợp vắng dữ liệu. Nếu không, việc lọc series không hợp lệ có thể khiến lỗi quan sát trở nên **vô hình**.

### 13.2. Tách “zero traffic” và “no telemetry”

- `sum(rate(http_requests_total[5m])) = 0` có thể chỉ ra **tốc độ quan sát bằng 0** nếu counter còn hiện diện với samples mới và định nghĩa đúng.
- Một query **không trả series** có thể do thiếu metric, selector không khớp hoặc target mất scrape; không được kết luận “không traffic”.
- `up == 0` thường biểu thị target scrape **không thành công nhưng series up vẫn có**, khác với không thấy `up`.
- Query `absent_over_time(up{job="checkout"}[10m])` có thể hỗ trợ phát hiện **không có series up trong cửa sổ**, nhưng không báo khi target còn series `up=0`; cần kiểm tra cả hai tín hiệu tùy mô hình hạ tầng.

```promql
absent_over_time(up{job="checkout"}[10m])
```

Tên job và cửa sổ là minh họa. Không coi một biểu thức `absent` đơn lẻ là công cụ kiểm tra sức khỏe ứng dụng hay request traffic.

## 14. Những mẹo PromQL dễ che lỗi: clamp_min và or vector(0)

### 14.1. Kẹp mẫu số lên một số rất nhỏ

Một cách xử lý thường bị lạm dụng:

```promql
errors_per_second / clamp_min(requests_per_second, 0.001)
```

**Đây chỉ là minh họa logic**, không phải query copy chạy trực tiếp vì `errors_per_second`/`requests_per_second` là tên đại lượng khái niệm, không phải metrics đã được khai báo. Nếu mẫu số gốc bằng 0, kẹp lên `0,001` tạo **một tỷ lệ hữu hạn nhưng không có ý nghĩa nghiệp vụ**; nếu tử số dương, nó có thể trở thành con số khổng lồ. Nếu mẫu số thật rất nhỏ nhưng dương, phép kẹp còn **làm sai tỷ lệ thật**.

Chỉ dùng dạng clamp khi bạn đang cố ý thiết kế một đại lượng **khác tỷ lệ gốc**, có quy tắc và đơn vị rõ, không dùng để giả lập SLI hợp lệ.

### 14.2. Fallback zero cho series vắng mặt

Một dạng pattern thường thấy khi muốn có 0 cho một metric chưa xuất hiện:

```promql
sum by (service) (
  rate(http_requests_total{
    environment="prod",
    status=~"5.."
  }[5m])
)
or on (service)
(
  0 *
  sum by (service) (
    rate(http_requests_total{
      environment="prod"
    }[5m])
  )
)
```

Kỹ thuật trên tạo **một tử số 0** cho các service có **series tổng requests hiện diện** nhưng không có series 5xx tương ứng. **Chỉ xem đó là hợp lệ khi instrumentation bảo đảm “không có series 5xx” thực sự nghĩa là 0 lỗi trong cửa sổ**. Nếu missing do ingest/scrape/filter, phép fallback có thể **che lỗi telemetry**. Nó cũng **không sửa mẫu số bằng 0**; vẫn cần kiểm tra denominator dương trước khi chia.

Tránh `or vector(0)` một cách tùy tiện cho nhiều series có labels: nó có thể tạo series không nhãn hoặc không khớp nhóm như kỳ vọng, và che mất việc không có series của service cụ thể.

## 15. Loki: logs có thể không xuất hiện khi không có dòng, nhưng đó không là 0 request lỗi

LogQL có thể đếm dòng log có nội dung phù hợp:

```logql
sum by (service_name) (
  count_over_time(
    {service_name="checkout"} |= "timeout" [5m]
  )
)
```

Kết quả là **số log lines** chứa `timeout` trong 5 phút, không phải **HTTP 5xx responses**. Nếu không có log lines, query có thể không trả series hoặc có hành vi phụ thuộc tập stream/kiểu query; không nên suy kết quả đó thành số request thành công hay error rate 0%.

**Tình huống nguy hiểm:** một panel lấy `timeout_logs` từ Loki làm tử, `requests_total` từ Prometheus làm mẫu và gọi đó là `5xx rate`. Một request có thể ghi 3 dòng timeout, hoặc không ghi dòng nào; số log lines không có quan hệ một–một mặc định với số request lỗi. Dù mẫu số dương và phép chia hữu hạn, **metric không còn là HTTP error-rate SLI**.

Khi log pipeline bị chậm hoặc mất dòng, một hàng `null` sau join với Prometheus **không thể được điền 0** nếu mục tiêu là báo rằng “không có timeout”. Cần xem ingestion lag, label `service_name`, giới hạn query, retention và nguồn metric độc lập.

## 16. Tempo: sampled traces không phải mẫu số traffic đầy đủ

Tempo lưu traces/spans. Một trace có thể có nhiều spans; một request có thể không có trace do **sampling, retention, ghi nhận không đầy đủ hoặc giới hạn tìm kiếm**.

Ví dụ TraceQL minh họa tìm spans dài hơn 500 ms khi instrumentation có `service.name`:

```traceql
{ resource.service.name = "checkout" && duration > 500ms }
```

Nếu query không trả trace nào, điều đó **không** chứng minh ứng dụng có **0 request chậm**. Nếu tìm được 20 traces chậm từ 100 sampled traces, **20%** chỉ mô tả tập trace phù hợp đã quan sát được theo phương pháp sampling/search, không tự là tỷ lệ request chậm của toàn hệ thống.

Khi ghép bảng từ Tempo với metrics để làm drilldown:
- Một trace ID có thể đi với **nhiều span rows**; không cộng request counts sau join 1:N.
- Một giá trị duration null/không có span không tự là **0 ms**.
- Các thuộc tính trace/span thiếu có thể do instrumentation, không phải tất cả phụ thuộc đều khỏe.
- Muốn SLI latency theo traffic, dùng nguồn metrics/histogram hoặc dữ liệu requests đủ đại diện theo một định nghĩa thống nhất.

## 17. Giá trị NaN và Inf trong Grafana: từ DataFrame tới panel

Một giá trị không hữu hạn có thể trải qua nhiều tầng:

```mermaid
flowchart LR
    A["Datasource trả giá trị/series"] --> B["Query response"]
    B --> C["Grafana data frames"]
    C --> D["Transformations / calculations"]
    D --> E["Field options / mappings / thresholds"]
    E --> F["Table / Stat / Time series"]
    F --> G["Người xem quyết định"]
    C -.-> H["Inspect để xem fields, types, values"]
    D -.-> H
```

Trong một số trường hợp, backend trả `NaN`/`Infinity`, nhưng trong kết quả JSON hoặc plugin, chúng có thể xuất hiện dưới dạng **null, chuỗi, giá trị đặc biệt hoặc lỗi**. Một phép tính trong Grafana có thể lại sinh kết quả không hữu hạn tại tầng transformation. Vì vậy, khi panel hiển thị “No data”, “NaN” hoặc trống, phải xác minh **nguồn phát sinh ở đâu**.

### 17.1. Checklist kiểm tra qua từng tầng

1. **Explore:** chạy query gốc, xác nhận series/rows, timestamps và labels có tồn tại không.
2. **Inspect → Query:** khi có, xem truy vấn đã thực thi, parameters, from/to và phản hồi/lỗi datasource.
3. **Inspect → Data:** kiểm tra frames, fields, field types và giá trị thực khi phiên bản cho phép.
4. **Preview transformations:** tạm kiểm tra đầu vào/đầu ra của Join, Add field from calculation, Reduce và Filter.
5. **Field options:** xác nhận Unit, Min/Max, Decimals, Value mappings và Thresholds không che trạng thái dữ liệu.
6. **Visualization:** thử Table để thấy nhiều fields trước khi dùng Stat hiển thị một giá trị.
7. **Readback:** Save/reload dashboard, kiểm tra các trường hợp `den=0`, `num=0`, missing và timestamp stale.

Không đổi hàng loạt cấu hình cùng lúc; hãy tìm **bước đầu tiên biến kết quả hợp lệ thành không xác định** hoặc **bước đầu tiên che một trạng thái thiếu dữ liệu**.

## 18. Value mappings, thresholds và display: đừng tô xanh điều chưa biết

Trong Grafana, **Value mappings** và **field overrides** có thể giúp trình bày các giá trị đặc biệt. Tùy phiên bản, mappings có thể có loại **Special** để xử lý một số trường hợp như null/NaN/empty string hoặc điều kiện tương tự. Không mặc định mọi loại Infinity đều được hỗ trợ bởi mọi visualization/plugin.

Một cách thiết kế bảng:

| Field | Giá trị | Cách trình bày |
| --- | --- | --- |
| `error_rate_pct` | 2,50 | `2,50%`, áp ngưỡng có định nghĩa |
| `error_rate_pct` | 0,00; `data_status=OK` | `0,00%`, là số đo hợp lệ |
| `error_rate_pct` | null; `data_status=ZERO_DENOMINATOR` | “Không có mẫu số”, **không phải 0%** |
| `error_rate_pct` | null; `data_status=NO_RECORDS` | “Không có dữ liệu”, cần xem telemetry |
| `error_rate_pct` | null; `data_status=MISSING_NUMERATOR` | “Thiếu số liệu lỗi” |
| `error_rate_pct` | null; `data_status=INVALID_COUNTS` | “Dữ liệu bất nhất” |
| `last_seen` | Timestamp cũ | Hiển thị sample age hoặc stale indicator |

**Không phụ thuộc hoàn toàn vào một mapping chung `null → No data`** nếu muốn phân biệt mẫu số 0, thiếu data và invalid counts: hiển thị **`data_status` riêng**.

### 18.1. Đơn vị tỷ lệ: 0–1 khác 0–100

- Query trả `error_ratio = 0.025` nghĩa 2,5% → chọn formatter phần trăm dành cho thang **0–1** nếu được hỗ trợ.
- Query trả `error_rate_pct = 2.5` nghĩa 2,5% → chọn **Percent (0–100)**.

Đừng nhân 100 hai lần hoặc lấy 0.025 rồi gắn unit 0–100 thành 0,025%. Một giá trị `NaN` không trở thành hợp lệ chỉ vì formatter phần trăm làm nó trông trống.

### 18.2. Thresholds phải đi kèm điều kiện hợp lệ

Ví dụ thresholds cảnh báo `error_rate_pct >= 5` (ngưỡng minh họa) chỉ áp dụng khi **`data_status=OK`** và error rate là số đúng thang. Nếu mẫu số null, một panel màu xanh do default mapping là tín hiệu đánh lừa. Chất lượng dữ liệu có thể cần **một Stat/Table/Alert riêng** thay vì chỉ một thang màu.

## 19. Reduce, Last và giá trị không hữu hạn theo thời gian

Một Time series có thể có dữ liệu:

| Time | Responses/s | 5xx/s | Error rate |
| --- | ---: | ---: | --- |
| 14:00 | 100 | 2 | 2% |
| 14:01 | 80 | 0 | 0% |
| 14:02 | 0 | 0 | Không xác định |
| 14:03 | Không có mẫu | Không có mẫu | No data |
| 14:04 | 120 | 6 | 5% |

Nếu dùng **Reduce → Last**, có thể nhận giá trị cuối `5%`; nếu dùng **Last non-null**, những khoảng không xác định trước đó có thể bị bỏ qua trong số tóm tắt. Điều này không nhất thiết sai khi câu hỏi là “giá trị cuối hợp lệ”, nhưng **không chứng minh telemetry liên tục** hay sự cố biến mất trong khoảng trống.

Đặc biệt:

- **Mean của các tỷ lệ theo phút** không tự là tỷ lệ chung 5 phút nếu traffic mỗi phút khác nhau.
- **Mean/Sum của NaN hoặc Infinity** có thể có hành vi khác tùy backend, transformation và phiên bản; không suy luận nếu chưa kiểm tra.
- **Connect null values** trong Time series có thể khiến một đường vẽ liên tục qua khoảng mất dữ liệu; đó là lựa chọn trình bày, không tạo thêm mẫu đo.
- **Fill null with zero** có thể tạo điểm 0% giả.
- **Last non-null** trên một series đã stale 20 phút không đủ để mô tả “hiện tại”.

Nếu mục tiêu là trạng thái hiện tại, nên hiện **age của mẫu cuối** hoặc thông tin freshness cạnh giá trị đã reduce.

## 20. Lỗi 0/0 xuất hiện khi nào trong một hệ giám sát thực?

Một phép `0/0` hợp lệ về mặt dữ liệu đầu vào có thể xảy ra trong nhiều bối cảnh:

1. **Service mới chưa nhận traffic:** counter tồn tại và còn được scrape, nhưng không tăng trong cửa sổ.
2. **Service tạm ngừng phục vụ:** counter còn sample bằng 0 rate; cần xác định đây là trạng thái mong đợi hay sự cố routing.
3. **Một route hiếm:** trong 5 phút không có request đến route, nên tỷ lệ route không có mẫu số.
4. **Một region/tenant được chọn quá hẹp:** không có requests trong bộ lọc, không đủ cơ sở tính SLI.
5. **Một đoạn time bucket rỗng:** bucket không có sự kiện, hoặc rollup được ghi với counts bằng 0.

Với cả năm, **không gọi 0/0 là 0%**. Tùy câu hỏi vận hành, có thể:
- Hiển thị “Không có traffic quan sát được”.
- Đánh dấu “Không đủ mẫu” khi có rất ít responses.
- Hiển thị traffic theo cửa sổ rộng hơn để kiểm tra ngữ cảnh, nhưng **không đánh tráo cửa sổ** trong tỷ lệ chính.
- Kiểm tra routing, scrape, error budgets và nguồn quan sát độc lập.

**Một bộ lọc không trả data** không phải trường hợp `0/0` nếu datasource **không hề trả hai số 0**. Phân biệt chính xác hai tình trạng là điều cốt lõi.

## 21. Case study: dashboard “0% lỗi” trong khi checkout mất telemetry

Trong một tình huống giả định, sau khi thay đổi deployment, dashboard checkout có hai query:
- Query A trả `requests` theo service từ Prometheus.
- Query B trả số lỗi 5xx từ một dữ liệu tổng hợp hoặc một source khác.

Nhóm thiết kế ghép hai nguồn bằng **Join by field** rồi tính `errors_5xx / requests`. Để tránh các ô trống, một transformation/value mapping chuyển missing và mẫu số 0 thành 0%. Kết quả: panel `Checkout 5xx = 0%` màu xanh suốt 10 phút.

Nhưng trong thực tế **đường telemetry bị gián đoạn**; Query A không có series checkout mới, Query B cũng thiếu dữ liệu. Một số giá trị cuối còn được giữ lại trong Stat. Người trực ca dựa vào ô xanh để đánh giá đã phục hồi, dù chưa kiểm tra traffic và scrape health.

### 21.1. Điều tra đúng tầng

1. **Nhìn time picker**: xác nhận dashboard đang ở incident window, không phải một ngày lịch sử.
2. **Tắt các mappings/fill trong bản sao**: thấy các field raw không tồn tại hoặc null.
3. **Inspect Query A/B riêng**: kiểm tra series/hàng hiện có, labels, sample timestamps và lỗi datasource.
4. **Kiểm tra metric scrape/ingest**: phân biệt target `up=0`, không có series `up` và traffic rate bằng 0 có mẫu mới.
5. **Kiểm tra khóa join**: cùng `environment, service, region, window` hay đang nhân/mất hàng.
6. **Tính lại tỷ lệ có bảo vệ**: chỉ công bố `error_rate_pct` khi denominator dương, có dữ liệu hợp lệ và tử không vượt mẫu.
7. **Thêm cột `data_status` và freshness**: hiển thị “No telemetry” hoặc “Insufficient data” theo nguồn xác minh, không tự tạo 0%.
8. **Đối chiếu nguồn độc lập**: gateway metrics, access logs Loki, traces Tempo (nếu có) và tình trạng request từ hệ thống thử nghiệm; không coi không thấy logs/traces là bằng chứng không có lỗi.
9. **Kiểm chứng sau sửa:** khi có traffic và 5xx count hợp lệ, tỷ lệ về 0% chỉ khi tử thực sự bằng 0; nếu data pipeline còn gián đoạn, trạng thái vẫn phải được cảnh báo.

**Bài học:** xử lý mẫu số không phải “làm sao để phép chia không báo lỗi”. Đó là **cách giữ nguyên sự thật về độ đầy đủ và khả năng diễn giải của dữ liệu** qua các tầng datasource, join, calculation và visualization.

## 22. Alerting và báo cáo: No Data/Error là một quyết định riêng

Một dashboard Table có thể dùng mappings để nói “Không có mẫu số”, nhưng **Grafana-managed alerting** cần chính sách riêng cho:
- Số đo lỗi vượt SLO hay threshold.
- **No Data** khi rule không có kết quả.
- **Error** khi datasource/query lỗi.
- Các trường hợp **zero traffic** hoặc **stale telemetry** có ý nghĩa nghiệp vụ đặc biệt.

Cách xử lý No Data/Error trong rule có thể tùy phiên bản và thiết lập, chẳng hạn kích hoạt trạng thái cảnh báo riêng, giữ trạng thái trước đó hoặc cách xử lý khác theo chính sách tổ chức. **Không mặc định cấu hình dashboard panel sẽ tự sao chép sang alert rule.**

Một logic vận hành là:

```text
IF telemetry is unavailable OR data is stale:
    report observability/data-quality problem
ELSE IF denominator is 0:
    report "no observed traffic"; evaluate expected traffic separately
ELSE IF numerator is invalid or larger than denominator:
    report invalid measurements
ELSE:
    calculate ratio; compare against service-specific SLO/threshold
```

Thứ tự trên là **mô hình kiểm tra**, không phải cú pháp Grafana Alerting. Khi triển khai, thiết kế **nhiều tín hiệu/rules** nếu cần; kiểm thử trên dữ liệu có mẫu số 0, không có series và datasource error. Tránh hành vi “No data = OK” mặc định nếu mục tiêu là giám sát hệ thống mà mất telemetry phải được phát hiện.

## 23. Thực hành có hướng dẫn trong Grafana

Thực hiện trên dashboard **được phép sửa** hoặc bản sao thực hành. Những tên metric, bảng và thresholds là giả định; không tự tạo hoặc sửa nguồn production khi chưa có quyền.

### Bước 1 — Đọc bảng mẫu và phân loại thủ công

Dùng bảng sáu service ở phần 5. Không thực hiện phép chia ngay: ghi `data_status` đúng cho từng hàng. Xác nhận:
- Checkout: `100 / 4000 = 2,5%`.
- Catalog: `0 / 900 = 0%`.
- Preview: `0 / 0` không xác định.
- Billing: không có hàng → không thể gọi `0/0`.
- Payments: `3 / 0` bất nhất.
- Worker: `null / 200` không đủ dữ liệu lỗi.

### Bước 2 — Thử SQL với NULLIF và CASE

Nếu có PostgreSQL demo, dùng bảng số liệu tương đương và thử hai biểu thức ở phần 8. Ghi sự khác biệt giữa **`NULLIF`** chỉ chặn chia 0 và **`CASE`** kiểm tra miền hợp lệ. Thử một hàng `errors_5xx=120, requests=100`.

### Bước 3 — Hiển thị bảng dữ liệu và trạng thái

Trong Table panel, hiển thị `service, requests, errors_5xx, error_rate_pct, data_status`. Đặt unit **Percent (0–100)** nếu query đã nhân 100. Không ẩn `data_status` hoặc `requests` để chỉ còn một cột màu.

### Bước 4 — Thử Join và tính toán

Tạo hai query trả counts theo service (hoặc dùng số liệu mô phỏng). Ghép bằng `Join by field` trong bản thực hành, kiểm tra một hàng có B thiếu. Quan sát `null`, số rows trước/sau join, field names và types. Thử **Add field from calculation → Binary operation** để xem hành vi khi `requests=0`; **không dùng kết quả không hữu hạn như tỷ lệ thật**.

### Bước 5 — Thử PromQL trong Explore

Trên metrics thực có, chạy numerator và denominator ở phần 13 **riêng rẽ**, sau đó ratio. Nếu service không có series 5xx hoặc không có traffic, ghi rõ kết quả là **0**, **empty vector**, **NaN/Inf** hay lỗi. Chỉ thử query lọc mẫu số dương nếu đã có denominator và hiểu rằng các service không hợp lệ sẽ biến mất khỏi query ratio.

### Bước 6 — Kiểm tra completeness và freshness

Đối chiếu sample timestamps, `up`/scrape health, expected service inventory và ingest lag. Nếu query dùng **Last non-null**, kiểm tra có đang hiển thị giá trị cũ như trạng thái hiện tại không.

### Bước 7 — Thử mapping và thresholds

Tạo mapping hoặc cột mô tả “Không có mẫu số”/“Thiếu dữ liệu” theo khả năng phiên bản, nhưng giữ **`data_status`** tường minh. Dùng threshold thử nghiệm cho `error_rate_pct` chỉ khi `OK`. Kiểm tra không có hàng missing nào bị tô xanh như 0%.

### Bước 8 — Đối chiếu Loki và Tempo nếu có

Mở Explore Loki cùng service/time range để xem logs bổ sung, rồi trace Tempo nếu có ID thực. Không lấy số log lines hay số sampled spans làm mẫu số HTTP request. Nếu không có quyền hoặc không có các nguồn này, ghi hạn chế và kiểm chứng bằng metrics/SQL phù hợp.

### Bước 9 — Save, reload và kiểm thử hồi quy

Lưu dashboard theo quyền; với dashboard do provisioning/Git quản lý, cập nhật nguồn theo quy trình hoặc lưu bản sao. Reload và kiểm tra các trường hợp `0/x`, `0/0`, `x/0`, null, No data, stale, invalid counts, đồng thời kiểm tra URL/data links giữ đúng scope.

## 24. Những cách xử lý dễ sai và cách phòng tránh

| Cách xử lý hoặc hiện tượng | Nguy cơ | Cách làm đúng hơn |
| --- | --- | --- |
| `COALESCE(ratio, 0)` vô điều kiện | Mẫu số 0, null hoặc thiếu data thành **0%** | Trả NULL + data_status, chỉ fallback theo hợp đồng dữ liệu |
| `errors / clamp_min(requests, epsilon)` | Tỷ lệ hữu hạn nhưng sai, có thể cực lớn | Lọc/đánh dấu denominator không hợp lệ |
| `or vector(0)` cho mọi missing series | Series không nhãn hoặc che telemetry lỗi | Chỉ dùng zero fallback khi instrumentation xác nhận nghĩa |
| Dùng Value mapping `null → 0` | Che missing và bất nhất | Hiển thị không xác định/No data |
| Bỏ mọi hàng `NaN/Inf` khỏi bảng | Mất đối tượng có lỗi dữ liệu | Có bảng data-quality riêng hoặc status |
| Chỉ dùng reducer Last non-null | Giữ lại giá trị cũ không còn đại diện | Hiển thị sample age và chính sách freshness |
| Thấy denominator 0 rồi kết luận service nhàn rỗi | Có thể traffic bị chặn/mất scrape | Kiểm tra router/gateway, telemetry và nguồn độc lập |
| `INNER JOIN` làm mất hàng không có numerator | Dashboard giảm số service dù dữ liệu thiếu | Xem OUTER/expected inventory và lý do mismatch |
| Ghép errors service-level vào từng region | Fanout; tỷ lệ vùng sai | Aggregate/join đúng grain hoặc bỏ ý định phân bổ |
| Tính trung bình các tỷ lệ vùng | Tỷ lệ chung sai vì traffic khác nhau | Sum numerators / sum denominators |
| Trộn 5xx count/5m với requests count/1h | Tỷ lệ sai cửa sổ | Đồng nhất time range và window |
| Unit phần trăm 0–100 trên ratio 0–1 | Hiển thị sai 100 lần | Chọn đúng formatter hoặc nhân 100 ở query |
| Coi log count Loki là số requests thất bại | Một request nhiều log hoặc mất log | Dùng request-level metric với coverage phù hợp |
| Coi sampled trace count là mọi request | Sampling và giới hạn search | Traces để điều tra cụ thể, không tự là SLI |
| Dùng panel threshold làm alert No Data | Không có đánh giá/notification riêng | Thiết kế Grafana Alerting rules độc lập |
| Chỉ kiểm tra tỷ lệ mà không có cột mẫu số | Dễ đọc sai mức tin cậy và impact | Hiển thị count, sample/coverage, time window |

## 25. Checklist và câu hỏi tự đánh giá

### 25.1. Checklist

- [ ] Tôi biết **numerator và denominator đo cái gì**, theo grain, scope, time window nào.
- [ ] Join keys ở hai phía có **đủ dimensions và đúng uniqueness** để không nhân hàng.
- [ ] Tôi biết sự khác nhau giữa **số 0, null, No data, NaN, ±Inf và query error**.
- [ ] Tử số 0 với mẫu số dương được biểu diễn đúng là **0%**, nếu có số liệu hợp lệ.
- [ ] Mẫu số 0 hoặc thiếu **không tự biến thành 0%**.
- [ ] Các trường hợp `errors > requests`, counts âm hoặc dữ liệu stale được phát hiện.
- [ ] Tỷ lệ tổng là **tổng tử / tổng mẫu**, không phải mean không trọng số của các tỷ lệ.
- [ ] SQL dùng `NULLIF`/`CASE` phù hợp và có **data_status/coverage** khi cần.
- [ ] PromQL không dùng `clamp_min` hoặc fallback zero để che mất samples.
- [ ] Nếu lọc ratio có denominator 0, có nơi hiển thị **những service đã bị loại**.
- [ ] Tôi kiểm tra `rate()` có dữ liệu trong cửa sổ, không nhầm empty vector với rate 0.
- [ ] Tôi không đếm **log lines** hay **sampled spans** thành requests khi chưa có cơ sở.
- [ ] Tôi đã kiểm tra **Inspect, Explore, DataFrame types và transformation order**.
- [ ] Unit và thresholds áp đúng **thang 0–1 hoặc 0–100**.
- [ ] Mappings, reducers và style không làm **No data** trông như trạng thái khỏe.
- [ ] Policy về Grafana Alerting No Data/Error được kiểm tra riêng với visualization.
- [ ] Sau Save/reload/provisioning, các trường hợp biên vẫn có kết quả/nhãn nhất quán.

### 25.2. Câu hỏi

**Câu hỏi 1 — toán học và ngữ nghĩa:** Tại sao `0/900` có thể là tỷ lệ lỗi 0%, còn `0/0` phải được xem là không xác định? Một hàng không tồn tại khác `0/0` ở điểm nào?

**Câu hỏi 2 — SQL:** `NULLIF(requests,0)` giúp giải quyết lỗi gì? Tại sao `COALESCE(errors_5xx/NULLIF(requests,0),0)` có thể gây kết luận sai?

**Câu hỏi 3 — PromQL:** Một service có `rate(all_requests)=0` và `rate(5xx)=0`, còn một service khác không có series `all_requests`. Hai trường hợp ấy có giống nhau không? Bạn sẽ tìm bằng chứng gì để phân biệt?

**Câu hỏi 4 — join:** Query A theo `service,region`, Query B theo `service`. Vì sao sau join theo service, tỷ lệ mỗi region có thể sai dù cả A/B đều có số đếm đúng?

**Câu hỏi 5 — dữ liệu không hữu hạn:** Một Stat hiện Infinity, trong khi SQL Table báo query error division by zero. Có mâu thuẫn không? Giải thích khác nhau giữa float/PromQL và lỗi phép chia ở PostgreSQL.

**Câu hỏi 6 — vận hành:** Bảng cho thấy catalog 0/900, preview 0/0, billing không có rows, payments 3/0. Hãy ghi data_status tương ứng và nêu **service nào có bằng chứng hợp lý để hiển thị 0%**.

### 25.3. Đáp án định hướng

- **1:** `0/900` có mẫu số dương, nên phép tính hợp lệ cho 0%; `0/0` không xác định; **no rows** nghĩa là chưa có cặp giá trị để chia, không tự bằng hai số 0.
- **2:** `NULLIF` biến mẫu số 0 thành NULL để tránh chia cho 0. `COALESCE(...,0)` có thể che thiếu mẫu số, thiếu numerator và tình trạng dữ liệu sai thành 0%.
- **3:** “Rate 0 có series mới” khác “không có series”; kiểm tra timestamps, `up`, selector, scrape/ingest và source coverage.
- **4:** B chưa phân theo region. Số errors của B có thể lặp ở nhiều regions; một phép chia vùng không thể suy ra từ số service-level.
- **5:** Các lớp số học có semantics khác nhau: phép chia float trong PromQL có thể sinh Inf/NaN, còn PostgreSQL numeric/int có thể báo division by zero. Cần guard ở nơi phép tính diễn ra.
- **6:** Catalog = `OK` và **0%** nếu telemetry đúng; preview = `ZERO_DENOMINATOR`; billing = `NO_RECORDS`; payments = `INVALID_COUNTS`. Chỉ catalog có mẫu số dương và lỗi bằng 0.

**Ghi nhớ:** **mẫu số bằng 0, null hoặc dữ liệu vắng mặt là một trạng thái cần giải thích**, không phải một con số để tô màu xanh. Tính tỷ lệ chỉ khi **cùng grain, cùng phạm vi, cùng thời gian, dữ liệu đủ và mẫu số hợp lệ**. Trong Grafana, hãy bảo vệ phép tính tại nguồn khi có thể, giữ trạng thái chất lượng dữ liệu trong bảng, và dùng Explore/Inspect để chứng minh rằng giá trị hiển thị còn đúng ý nghĩa trước khi ra quyết định.

