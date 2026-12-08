# Tránh nhân số hàng do khóa ghép không duy nhất

## 1. Mục tiêu: ghép đúng dữ liệu trước khi tin kết quả tính toán

Trong module **OBSERVABILITY_VISUALIZATION_GRAFANA**, người học xây dựng dashboard Grafana để truy vấn và trực quan hóa **metrics, logs và traces** từ Prometheus, Loki, Tempo hoặc các datasource tương thích; sử dụng Explore, panels, variables, transformations, liên kết tín hiệu, phân quyền và provisioning để phân tích sự cố. Ở chương **Ghép và tính toán**, bài này tập trung vào một lỗi rất dễ bỏ sót: **ghép dữ liệu bằng khóa không duy nhất làm một bản ghi xuất hiện nhiều lần, khiến số hàng và các phép tổng/tỷ lệ sau đó bị sai**.

Giả sử một Table panel có Query A trả tổng số HTTP responses theo `(service, region)` và Query B trả số 5xx theo `(service, status_code)`. Cả hai đều có field `service`. Nếu ghép **chỉ theo `service`**, một hàng traffic có thể kết hợp với nhiều hàng lỗi, và một hàng lỗi có thể xuất hiện ở nhiều vùng. Bảng trông vẫn hợp lý: đầy đủ cột, có số, thậm chí có thresholds xanh–đỏ. Nhưng tổng số request, số 5xx và tỷ lệ lỗi **không còn đại diện cho thực tế**.

Sau bài, bạn có thể:

1. Xác định **độ hạt dữ liệu (grain)** và **khóa ghép (join key)** của từng query trước khi thêm transformation.
2. Phân biệt quan hệ **một–một (1:1)**, **một–nhiều (1:N)** và **nhiều–nhiều (N:M)**; giải thích bằng số học tại sao join có thể **nhân hàng (fanout)**.
3. Nhận diện khóa không duy nhất do **thiếu region, environment, instance, status, time bucket hoặc request ID**, hay do metadata có các bản ghi trùng.
4. Dùng **SQL pre-aggregation**, **composite keys**, kiểm tra uniqueness và phép tính `sum(numerator)/sum(denominator)` để tránh cộng trùng.
5. Dùng Grafana **Join by field**, **Merge**, **Group by**, **Reduce**, **Labels to fields** một cách có kiểm soát; kiểm tra đầu ra tại **Transformations preview, Panel Inspect và Explore**.
6. Hiểu khác biệt giữa việc ghép bảng trong Grafana và **vector matching** trong PromQL; không dùng `group_left` như mẹo che lỗi cardinality.
7. Thiết kế các bài kiểm tra về **số hàng, khóa trùng, giá trị null, phạm vi thời gian và tổng kiểm soát** trước khi lưu hoặc provisioning dashboard.

> **Lưu ý phiên bản:** Tên modes của `Join by field` như **INNER**, **OUTER (TIME SERIES)**, **OUTER (TABULAR)**, cùng hành vi với nhiều frames và khóa lặp có thể khác theo phiên bản Grafana. Những phép đếm 2×3 dưới đây là kết quả xác định của **SQL join theo ngữ nghĩa quan hệ**; đối với Grafana transformation, phải **quan sát đầu ra thực tế** thay vì mặc định nó mô phỏng chính xác mọi trường hợp SQL.

## 2. Độ hạt dữ liệu phải được xác định trước khi ghép

**Grain** trả lời câu hỏi: **“Một hàng hoặc một series đại diện cho một đơn vị nào?”** Ví dụ:

| Nguồn | Một hàng hoặc một series đại diện cho | Khóa định danh theo mục tiêu |
| --- | --- | --- |
| Raw HTTP response events | Một HTTP response đã hoàn tất | `request_id` hoặc bộ khóa event đáng tin nếu thật sự duy nhất |
| Traffic aggregate | Tổng responses của một service tại một region trong 15 phút | `(environment, service, region, window_start)` |
| Error aggregate | Số HTTP 5xx tại một service, region, status code trong 15 phút | `(environment, service, region, status_code, window_start)` |
| Service metadata | Một service hiện tại | `(environment, service)` **nếu** danh mục thật sự bảo đảm duy nhất |
| Deployment metadata | Một lần deploy của service | `(environment, service, deployment_id)` |
| Pod metrics | Một metric cho một pod/instance theo thời gian | `(cluster, namespace, pod, metric, timestamp)` hoặc nhãn đầy đủ tương ứng |
| Loki log entries | Một dòng log hoặc một event tùy instrumentation | Timestamp + stream labels **không nhất thiết là khóa event duy nhất** |
| Tempo spans | Một span trong một trace | Trace ID + span ID; không tự là một HTTP request |
| Grafana Table sau transformations | Các hàng theo đúng cấu trúc query/transformations đã chọn | Phải kiểm tra lại, không tự suy từ tên cột |

Một query đã `GROUP BY service, region` khác về grain với query `GROUP BY service`. **Chung field `service` không có nghĩa hai query có cùng grain.**

Một bước tự kiểm tra rất hiệu quả là viết bên trên mỗi query:

```text
Query A: 1 row / (environment, service, region, 15-minute bucket)
Query B: 1 row / (environment, service, status_code, 15-minute bucket)
Wanted output: 1 row / (environment, service, region, 15-minute bucket)
```

Từ ba dòng này có thể thấy **Query B chưa có đúng grain kết quả mong muốn**, và join theo `service` không thể tự phân bổ 5xx về từng region một cách đáng tin.

## 3. Khóa ghép duy nhất hay không duy nhất: quan hệ 1:1, 1:N và N:M

### 3.1. Một–một (1:1)

Nếu Query A có đúng một hàng `(prod, checkout)` và Query B cũng có đúng một hàng `(prod, checkout)`, ghép theo bộ khóa `(environment, service)` là **1:1**. Một hàng khớp tạo một hàng kết quả. Đây là dạng đơn giản nhất để đưa `requests` và `errors_5xx` vào cùng một Table.

### 3.2. Một–nhiều (1:N)

Nếu Query A có **một hàng service** nhưng Query B có **ba hàng region** cho cùng service, một row A có thể lặp trong ba rows sau join. Điều đó **có thể hoàn toàn hợp lệ** nếu mục tiêu là gắn thông tin service-level vào mỗi region, nhưng khi tính lại tổng `requests` bằng cách cộng ba hàng, bạn đã **nhân ba tổng service**.

Ví dụ một service có `10.000 requests` và ba vùng. Nếu gắn `10.000` lên từng vùng, một phép `SUM(requests)` trên bảng kết quả sẽ ra `30.000`, không phải 10.000. Đây là **fanout** ngay cả khi mọi dòng đều đúng về liên hệ service.

### 3.3. Nhiều–nhiều (N:M)

Nếu A có **hai hàng** cùng khóa join, còn B có **ba hàng** cùng khóa, **SQL join** theo khóa đó sẽ tạo **2 × 3 = 6 hàng** khi tất cả đều khớp. Hàng A lặp ba lần, hàng B lặp hai lần.

```mermaid
flowchart LR
    A["Query A: 2 hàng cùng service"] --> J["Join chỉ theo service"]
    B["Query B: 3 hàng cùng service"] --> J
    J --> C["SQL: 2 × 3 = 6 hàng"]
    C --> D["SUM(requests), SUM(errors) bị nhân"]
    D --> E["Tỷ lệ và Top N có thể sai"]
    E --> F["Sửa: cùng grain + khóa duy nhất"]
```

**Cần phân biệt:** join N:M không phải lúc nào cũng sai; ví dụ một báo cáo chính thức về mọi cặp sản phẩm–khuyến mãi có thể cần các tổ hợp. Nhưng khi mục tiêu là **mỗi service/region một hàng với số đo không bị lặp**, join N:M là dấu hiệu phải dừng và kiểm tra.

## 4. Ví dụ xuyên suốt: traffic theo region, 5xx theo status code

Giả sử có dữ liệu trong **15 phút**, environment `prod`, service `checkout`:

**Query A — Tổng HTTP responses theo region**

| environment | service | region | requests |
| --- | --- | --- | ---: |
| prod | checkout | ap | 8.000 |
| prod | checkout | eu | 2.000 |
| **Tổng** | | | **10.000** |

**Query B — Tổng HTTP 5xx theo status code, đã cộng mọi region**

| environment | service | status_code | errors_5xx |
| --- | --- | ---: | ---: |
| prod | checkout | 500 | 30 |
| prod | checkout | 502 | 50 |
| prod | checkout | 503 | 20 |
| **Tổng** | | | | **100** |

Cả A và B đều có `environment` và `service`, nhưng **A phân nhóm theo `region`**, B phân nhóm theo `status_code`. **Không có khóa cho biết lỗi nào ở region nào.**

### 4.1. Ghép sai theo service tạo fanout

Với SQL hoặc phép join có ngữ nghĩa tương đương:

```sql
SELECT
  a.region,
  a.requests,
  b.status_code,
  b.errors_5xx
FROM requests_by_region AS a
JOIN errors_by_status AS b
  ON a.environment = b.environment
 AND a.service = b.service;
```

**Sáu hàng kết quả**:

| region | requests | status_code | errors_5xx |
| --- | ---: | ---: | ---: |
| ap | 8.000 | 500 | 30 |
| ap | 8.000 | 502 | 50 |
| ap | 8.000 | 503 | 20 |
| eu | 2.000 | 500 | 30 |
| eu | 2.000 | 502 | 50 |
| eu | 2.000 | 503 | 20 |

Nếu tiếp tục `SUM(requests)` sẽ được **30.000**, gấp ba số thật; `SUM(errors_5xx)` ra **200**, gấp đôi số thật. **Tỷ lệ sai** nếu lấy hai số đã nhân:

```text
Từ bảng join sai:    100 × 200 / 30000 ≈ 0,67%
Từ dữ liệu gốc:      100 × 100 / 10000 = 1,00%
```

Tỷ lệ sai ở đây **thấp hơn thực tế**, không phải lúc nào fanout cũng làm số đo phóng đại theo cùng chiều. Khi số hàng nhân khác nhau ở tử và mẫu, `errors/requests` có thể bị nâng lên, giảm xuống hoặc tình cờ trùng giá trị đúng. **Giá trị tỷ lệ có vẻ hợp lý không chứng minh join an toàn.**

### 4.2. Một lỗi đơn giản hơn: gắn tổng 5xx lên mỗi vùng

Giả sử Query B được tổng hợp thành **một hàng checkout có 100 lỗi** nhưng A vẫn có hai hàng region. Ghép theo service trả:

| region | requests | errors_5xx |
| --- | ---: | ---: |
| ap | 8.000 | 100 |
| eu | 2.000 | 100 |

Khi đó một người có thể đọc sai:
- `ap`: 100/8.000 = 1,25%.
- `eu`: 100/2.000 = 5,00%.
- Tổng sau join: 200 lỗi.

**Không tỷ lệ vùng nào có cơ sở**, vì B vốn không phân vùng. Cần **truy vấn lại lỗi có label region** hoặc thay mục tiêu về mức service, không “chia đều” số 5xx bằng suy đoán.

## 5. Kết quả mong muốn: một hàng theo service và region

Giả sử dữ liệu gốc thật sự cho phép xác định vùng của từng 5xx. Query B đúng grain theo region cho thấy:

| environment | service | region | errors_5xx |
| --- | --- | --- | ---: |
| prod | checkout | ap | 40 |
| prod | checkout | eu | 60 |
| **Tổng** | | | **100** |

Bây giờ A và B cùng grain **một hàng cho `(environment, service, region, 15m)`**. Kết quả đúng:

| region | requests | errors_5xx | error_rate_pct |
| --- | ---: | ---: | ---: |
| ap | 8.000 | 40 | 0,5% |
| eu | 2.000 | 60 | 3,0% |
| **Tổng** | **10.000** | **100** | **1,0%** |

Tỷ lệ tổng phải tính từ **tổng tử / tổng mẫu**:

```text
error_rate_pct(region) = 100 × errors_5xx(region) / requests(region)

ap:    100 × 40 / 8000  = 0,5%
eu:    100 × 60 / 2000  = 3,0%
global: 100 × (40+60) / (8000+2000) = 1,0%
```

**Không lấy trung bình đơn giản** `(0,5% + 3,0%)/2 = 1,75%` để đại diện toàn bộ checkout. Hai vùng có traffic khác nhau; phép gộp đúng dùng trọng số theo tổng responses. Kể cả khi join đã đúng, **aggregation sau join vẫn cần có ý nghĩa thống kê đúng**.

## 6. Ba điều kiện cần ghi rõ trước khi bấm Join by field

Đối với mỗi cặp nguồn A/B, ghi lại:

1. **Output grain:** muốn **một hàng cho service**, **service + region**, **service + pod**, hay **service + time bucket**?
2. **Uniqueness contract:** bộ field nào phải là **duy nhất trong mỗi nguồn trước join**? Ví dụ cả A/B duy nhất theo `(environment, service, region, window_start)`.
3. **Join semantics:** khi một bên **không có hàng**, kết quả nên giữ hay loại? Một bên có **nhiều hàng** thì phép ghép có chủ đích không? Điều gì xảy ra với `null` và unmatched rows?

Một bảng kiểm nhỏ:

| Kiểm tra | A — requests | B — 5xx | Quyết định |
| --- | --- | --- | --- |
| Grain | service+region+window | service+region+status+window | **Chưa thể ghép trực tiếp** |
| Khóa dự kiến | env+service+region+window | env+service+region+window | B phải aggregate status trước |
| Mỗi khóa có 1 row? | Có sau aggregation | Có sau aggregation | Có thể join |
| Cùng time window? | 15m, cùng biên | 15m, cùng biên | Hợp lệ để so |
| Cùng tập traffic? | Mọi HTTP responses | Chỉ responses 5xx của tập đó | Tử là tập con của mẫu |
| Missing B nghĩa gì? | Không áp dụng | Chưa có dữ liệu hay xác nhận 0 lỗi? | Phải phân biệt |
| Kết quả dự kiến | 2 rows | 2 rows | **2 rows**, không phải 4/6 |

Nếu không trả lời được một dòng nào, nên **tạm dừng thiết kế phép tính** và kiểm tra datasource trước. Đôi khi cần một Table hiển thị hai nguồn riêng để giữ ý nghĩa, thay vì cố ghép.

## 7. Ghép bằng khóa tổ hợp: environment, service, region và time

Dữ liệu thực thường có **nhiều môi trường, cluster, region và khoảng thời gian**. Một khóa chỉ `service` quá yếu.

### 7.1. Vì sao environment quan trọng?

Giả sử có:
- `prod / checkout / ap`, 8.000 requests.
- `staging / checkout / ap`, 100 requests.
- B chỉ có `checkout / ap`, 40 lỗi từ prod.

Join thiếu `environment` có thể gắn **40 lỗi prod** cả vào hàng staging, khiến staging xuất hiện tỷ lệ 40%. **Tên service giống nhau không tạo ra cùng thực thể**.

### 7.2. Cùng region nhưng khác cluster

Một service triển khai trên hai clusters cùng region. Nếu query A phân theo `(cluster, service, region)` và B chỉ có `(service, region)`, các lỗi B có thể bị nhân trên hai clusters. Phải quyết định:
- **Muốn một hàng region?** Tổng hợp cả hai nguồn lên region.
- **Muốn một hàng cluster?** B phải có cluster từ nguồn đo, không suy cluster từ region.

### 7.3. Có time bucket thì join key phải bao gồm thời gian đã căn hàng

Hai query cùng service+region nhưng có nhiều hàng theo phút. Nếu join chỉ theo service+region, **mỗi phút của A có thể ghép với nhiều phút của B**. Một khóa cần có `window_start`/`time` đã chuẩn hóa và cùng ý nghĩa khoảng thời gian.

**Lưu ý với Grafana:** `Join by field` trong những phiên bản thường chọn **một field** làm khóa trực tiếp. Khi cần **composite key**, ưu tiên join ở SQL hoặc datasource có hỗ trợ nhiều điều kiện; nếu buộc tạo field khóa kết hợp để hiển thị, phải **thiết kế mã hóa không mơ hồ** và kiểm tra null/delimiter. Không ghép chuỗi tùy tiện `service + region` vì `("ab","c")` và `("a","bc")` có thể cho cùng `"abc"`.

## 8. SQL: cách an toàn nhất đôi khi là không Join

Nếu dữ liệu source là **một bảng HTTP response events** có đủ status, environment và region cho từng response, tính `requests` và `errors_5xx` **cùng một phép GROUP BY**, không cần join giữa hai kết quả.

Giả định PostgreSQL có bảng:

```text
http_response_events(
  response_time timestamptz,
  environment text,
  service text,
  region text,
  request_id text,
  status_code integer
)
```

Mỗi hàng được giả định là **một response đã hoàn tất, không bị ghi trùng**. Ví dụ SQL cho Grafana:

```sql
SELECT
  environment,
  service,
  region,
  COUNT(*) AS requests,
  COUNT(*) FILTER (
    WHERE status_code BETWEEN 500 AND 599
  ) AS errors_5xx,
  ROUND(
    100.0 * COUNT(*) FILTER (
      WHERE status_code BETWEEN 500 AND 599
    ) / NULLIF(COUNT(*), 0),
    2
  ) AS error_rate_pct
FROM http_response_events
WHERE $__timeFilter(response_time)
  AND environment = 'prod'
  AND service = 'checkout'
GROUP BY environment, service, region
ORDER BY errors_5xx DESC, region ASC;
```

**Vì sao an toàn hơn hai bảng ghép?**

- Tử và mẫu đến từ **cùng tập responses** trong cùng time range.
- `GROUP BY` tạo một hàng trên mỗi `(environment, service, region)`.
- Không có nguồn thứ hai với nhiều hàng cùng khóa làm nhân lượng traffic.
- `NULLIF(COUNT(*),0)` thể hiện phòng vệ mẫu số 0, dù mỗi group có hàng thực tế thì `COUNT(*) > 0`.
- `ORDER BY` dùng dữ liệu đã aggregate đúng, không tạo thứ hạng từ hàng nhân.

**Giới hạn:** nếu nguồn ghi **một request ở gateway và một request ở checkout** thành hai records mà bạn định nghĩa chúng là cùng request, `COUNT(*)` vẫn có thể đếm đôi. Khi đó cần định nghĩa event grain/ID duy nhất hoặc một phép dedup có lý do. Không coi `COUNT(DISTINCT request_id)` là phép chữa mọi dữ liệu trùng nếu request ID có thể vắng, lặp hoặc thay đổi qua retries.

## 9. SQL: pre-aggregate hai nguồn về cùng grain rồi Join

Không phải lúc nào tổng request và tổng 5xx cũng nằm cùng bảng. Khi A/B là các **bảng tổng hợp riêng**, có thể chuẩn hóa grain của từng bên trước join.

Giả định:
- `request_buckets(environment, service, region, window_start, requests)` có thể có nhiều shards/instances cho cùng bộ khóa.
- `error_buckets(environment, service, region, status_code, window_start, errors_5xx)` có nhiều mã 5xx và shards.
- `window_start` được tạo theo cùng biên bucket và timezone của cùng thời điểm.

Ví dụ PostgreSQL:

```sql
WITH traffic AS (
  SELECT
    environment, service, region, window_start,
    SUM(requests) AS requests
  FROM request_buckets
  WHERE $__timeFilter(window_start)
    AND environment = 'prod'
  GROUP BY environment, service, region, window_start
),
errors AS (
  SELECT
    environment, service, region, window_start,
    SUM(errors_5xx) AS errors_5xx
  FROM error_buckets
  WHERE $__timeFilter(window_start)
    AND environment = 'prod'
    AND status_code BETWEEN 500 AND 599
  GROUP BY environment, service, region, window_start
)
SELECT
  a.window_start AS "time",
  a.environment,
  a.service,
  a.region,
  a.requests,
  b.errors_5xx,
  CASE
    WHEN a.requests > 0 AND b.errors_5xx IS NOT NULL
    THEN ROUND(100.0 * b.errors_5xx / a.requests, 2)
    ELSE NULL
  END AS error_rate_pct
FROM traffic AS a
LEFT JOIN errors AS b
  ON a.environment = b.environment
 AND a.service = b.service
 AND a.region = b.region
 AND a.window_start = b.window_start
ORDER BY a.window_start, a.service, a.region;
```

Sau `GROUP BY`, cả CTE `traffic` và `errors` có **tối đa một hàng trên mỗi composite key** (nếu các trường khóa có giá trị so sánh được). `LEFT JOIN` giữ các hàng traffic khi không có hàng lỗi tương ứng, giúp nhìn thấy `errors_5xx = NULL` thay vì xóa nhóm khỏi bảng.

**Không tự ý `COALESCE(b.errors_5xx, 0)` trong mọi trường hợp**. Một hàng `errors` không có có thể nghĩa là **không có lỗi** nếu pipeline bảo đảm tạo đủ và thiếu hàng được định nghĩa rõ; nhưng cũng có thể nghĩa là **mất dữ liệu, filter không khớp hoặc ingest chậm**. Trước khi dùng zero cho numerator, cần biết quy ước dữ liệu và theo dõi telemetry completeness.

### 9.1. Vì sao cần cùng cửa sổ/biên thời gian?

Nếu A là mỗi 5 phút bắt đầu `14:00`, `14:05` nhưng B có các bucket bắt đầu `14:02`, `14:07`, join bằng timestamp chính xác sẽ **không khớp**. Nếu ghép bằng “cùng giờ” quá rộng, có thể làm **N:M** giữa nhiều buckets trong giờ đó.

**Cách đúng:** chuẩn hóa biên bucket ở truy vấn hoặc lưu trữ và quyết định cùng khoảng thống kê, thay vì bỏ thời gian khỏi join key để “cho có kết quả”.

### 9.2. Chú ý null trong composite key

Trong SQL, so sánh `NULL = NULL` không trả TRUE. Nếu `region` của một số rows là null, `a.region = b.region` sẽ **không ghép hai rows null** với nhau. Cần phân loại `UNKNOWN_REGION` hoặc chính sách xử lý null có chủ đích; không biến mọi region null thành một vùng duy nhất rồi cộng dữ liệu không liên quan.

## 10. SQL: kiểm tra uniqueness trước khi ghép

Một khóa chỉ an toàn khi **đúng mức duy nhất theo mục tiêu**. Có hai loại kiểm tra:

- **Hợp đồng dữ liệu nguồn:** một bảng dimension, `region_centroids`, có phải một hàng cho mỗi `region_id` không?
- **Hợp đồng sau aggregate:** Query A và B sau `GROUP BY` có phải một hàng cho mỗi `(environment, service, region, window_start)` không?

### 10.1. Tìm khóa trùng trong một bảng lẽ ra phải duy nhất

Giả định bảng `service_region_metadata` được thiết kế có **một dòng cho mỗi `(environment, service, region)`**:

```sql
SELECT
  environment,
  service,
  region,
  COUNT(*) AS copies
FROM service_region_metadata
GROUP BY environment, service, region
HAVING COUNT(*) > 1
ORDER BY copies DESC;
```

Nếu query trả rows, **metadata vi phạm uniqueness contract**. Một join từ 10 hàng traffic vào dimension có hai bản sao cho cùng khóa có thể làm traffic nhân đôi trong kết quả.

**Lưu ý:** raw event table **có chủ ý** chứa nhiều rows cùng `service/region`. Chạy query kiểm tra trên raw events rồi gọi đó là “duplicate” là sai. Đầu tiên phải xác nhận grain mà bảng được **mong đợi** có.

### 10.2. Kiểm tra uniqueness của hai kết quả aggregate

Với bảng snapshot hoặc output query đã được lưu, dùng mẫu chẩn đoán:

```sql
SELECT
  environment, service, region, window_start,
  COUNT(*) AS rows_per_key
FROM request_aggregate_snapshot
GROUP BY environment, service, region, window_start
HAVING COUNT(*) > 1;
```

Chạy tương đương cho bảng errors đã **gộp qua status_code**. Nếu kết quả không rỗng, chưa đạt điều kiện 1:1 theo khóa mục tiêu. Với PostgreSQL, có thể tạo **UNIQUE constraint/index** phù hợp trên bảng thực sự mang hợp đồng duy nhất, sau khi xử lý dữ liệu sai và hiểu chính sách null. Đừng thêm UNIQUE vào bảng raw events vốn cần nhiều rows.

### 10.3. Kiểm tra tổng trước và sau join

Ghi ba con số:

```text
A rows before join
B rows before join
Joined rows after join

SUM(A.requests) before join
SUM(A.requests) after join
SUM(B.errors_5xx) before join
SUM(B.errors_5xx) after join
```

Trong ví dụ phần 4, A có 2 hàng, B có 3 hàng, join sai trả 6 hàng. `SUM(requests)` nhảy từ **10.000 lên 30.000** và `SUM(errors_5xx)` từ **100 lên 200**. Đây là tín hiệu fanout có thể kiểm chứng ngay.

**Giới hạn:** tổng bằng nhau **không đủ** chứng minh join chính xác: một hàng mất đi và một hàng khác được nhân đôi có thể triệt tiêu số tổng. Cần xem **rows per key**, unmatched keys và phép đối chiếu theo nhóm quan trọng.

## 11. Những phép thử SQL đơn giản để phát hiện fanout

### 11.1. Đếm số hàng mỗi khóa ở cả hai phía

Giả định hai bảng `a_result` và `b_result` là các output đã materialize của query A/B trong bản thực hành:

```sql
SELECT
  'A' AS side,
  environment,
  service,
  COUNT(*) AS rows_per_service
FROM a_result
GROUP BY environment, service
UNION ALL
SELECT
  'B' AS side,
  environment,
  service,
  COUNT(*) AS rows_per_service
FROM b_result
GROUP BY environment, service
ORDER BY environment, service, side;
```

Ví dụ checkout sẽ cho **A=2**, **B=3** theo `(environment, service)`. Điều này không chứng minh data source trùng ngoài ý muốn; nó chứng minh **khóa dự định join đang không duy nhất** ở cả hai phía.

### 11.2. Tính fanout dự kiến theo từng khóa

```sql
WITH a_counts AS (
  SELECT environment, service, COUNT(*) AS n_a
  FROM a_result
  GROUP BY environment, service
),
b_counts AS (
  SELECT environment, service, COUNT(*) AS n_b
  FROM b_result
  GROUP BY environment, service
)
SELECT
  a.environment,
  a.service,
  a.n_a,
  b.n_b,
  a.n_a * b.n_b AS expected_inner_join_rows
FROM a_counts AS a
JOIN b_counts AS b
  ON a.environment = b.environment
 AND a.service = b.service
ORDER BY expected_inner_join_rows DESC;
```

Trong **SQL inner join** theo hai cột này, mỗi khóa có `n_a × n_b` kết quả. Nếu bạn định có **một hàng cho service**, bất kỳ `n_a > 1` hoặc `n_b > 1` đều yêu cầu xem lại grain. Nếu mục tiêu là **nhiều hàng có chủ đích**, phải định nghĩa phép tổng sau join không lặp số service-level.

### 11.3. Tìm hàng không có đối ứng

Một `INNER JOIN` có thể giảm số rows do loại bỏ những khóa chỉ có ở A hoặc B. Một `LEFT JOIN` giữ A nhưng điền `NULL` cho phần B không có. Trong bản thực hành, hãy đếm **unmatched keys** và xác định đó là thiếu telemetry, scope khác, label khác hay khác timestamp.

Không lấy `INNER JOIN` làm cách “loại bỏ lỗi” khi việc thiếu dữ liệu cũng là một tín hiệu cần điều tra.

## 12. Grafana Join by field: nhìn kỹ đầu ra thay vì tin tên transformation

Trong **panel editor → Transformations**, `Join by field` có thể ghép các frames theo một field chung. Một số phiên bản cung cấp các mode:

- **INNER:** chỉ giữ dữ liệu có khóa khớp theo ngữ nghĩa do implementation hỗ trợ.
- **OUTER (TIME SERIES):** hữu ích để giữ time points không hiện đồng thời trong những series khác nhau, nhưng phải hiểu alignment/gaps.
- **OUTER (TABULAR):** hữu ích để giữ các hàng bảng ngay cả khi thiếu đối ứng ở một số frames, tùy phiên bản.

**Không mặc định** mọi mode có chính xác cùng quy tắc SQL khi có **duplicate keys, frames khác cấu trúc hoặc timestamp lặp**. Điều phải làm là **kiểm tra actual output row count và field values** trước khi dùng Reduce/Group by để tạo số tổng.

### 12.1. Quy trình an toàn trước khi Join by field

1. Mở Query A và B riêng trong **Explore** nếu datasource cho phép, kiểm tra labels/time range của từng query.
2. Ở panel editor, xem **Transformations** và dữ liệu **trước join**: số frames, fields, types, số rows và grain của A/B.
3. Viết rõ **field dùng làm khóa**; ví dụ `service` có duy nhất không?
4. Nếu khóa không duy nhất, ưu tiên **sửa query để pre-aggregate** hoặc tách panel, thay vì thêm Join ngay.
5. Thử `Join by field` với mode thích hợp khi đã kiểm soát uniqueness.
6. So số hàng trước/sau, thử một khóa có dữ liệu thiếu ở B, kiểm tra `null` và các fields trùng tên.
7. Chỉ sau đó mới thêm `Organize fields`, `Group by`, `Reduce` hoặc field overrides để trình bày.
8. **Save/reload** dashboard và xác nhận output không đổi theo một số time ranges/variables đại diện.

### 12.2. JOIN mode không tự chữa khóa thiếu

Chuyển từ INNER sang OUTER có thể giúp **giữ hàng không khớp**, nhưng **không biến `service` thành khóa duy nhất** khi còn nhiều regions/status codes. Tương tự, chỉnh màu và đơn vị của Table không sửa được lỗi fanout.

Nếu số rows tăng khó hiểu ngay sau Join transformation, bước đầu tiên là **tạm ngắt các transformations phía sau** để đọc đúng output join. Một Table cuối cùng chỉ có vài hàng do Reduce không chứng minh các số đã được tính đúng.

## 13. Khác nhau giữa Join, Merge, Group by, Reduce và Labels to fields

Những transformations liên quan **không đồng nghĩa**:

| Transformation/chức năng | Mục đích thường gặp | Rủi ro cardinality |
| --- | --- | --- |
| **Join by field** | Ghép frames theo field chung | Khóa không duy nhất, field khác grain, null và unmatched |
| **Merge series/tables** | Hợp các frames theo những fields chung/khả năng tương ứng của phiên bản | Các khóa ngầm có thể không như mong đợi; cùng tên field chưa đủ |
| **Group by** | Tạo nhóm và tính aggregation theo khóa | Đặt **sau join sai** có thể cộng các số đã bị nhân |
| **Reduce** | Rút chuỗi/nhiều giá trị theo phép như Last/Mean/Sum | Chọn một số không đại diện do duplicate hoặc thiếu time |
| **Labels to fields** | Đưa labels của time series thành fields, thường liên quan bước merge | Labels khác nhau hoặc bị bỏ có thể làm hiểu sai grain |
| **Organize fields** | Chọn/đổi thứ tự/tên fields hiển thị | Ẩn trường khóa quan trọng khiến người xem khó phát hiện join sai |
| **Add field from calculation** | Tạo field từ các trường khác, ví dụ tỷ lệ | Tử/mẫu bị nhân/không cùng grain tạo tỷ lệ sai |
| **Filter data by values** | Giữ/bỏ rows theo điều kiện | Lọc trước join có thể bỏ một phía; lọc sau join che trường hợp null |

Đừng dùng `Group by service → SUM(requests)` để “sửa” một bảng join đã có `requests` lặp ba lần trên mỗi region. Tính tổng **sau khi nhân** chỉ làm kết quả sai được trình bày gọn hơn. Cần loại fanout **trước khi** tính toán hoặc chứng minh phép aggregation sau join không cộng lặp.

### 13.1. Chọn grain chung trước, sắp xếp fields sau

Một pipeline có thể phù hợp khi hai query đã trả một hàng mỗi service+region:

```mermaid
flowchart TD
    A["Query A: requests theo service + region"] --> D["Kiểm tra uniqueness từng nguồn"]
    B["Query B: 5xx theo service + region"] --> D
    D --> E["Join theo khóa đúng"]
    E --> F["So số hàng / tổng / unmatched keys"]
    F --> G["Add field calculation: errors / requests"]
    G --> H["Organize fields + Unit + Thresholds"]
    H --> I["Table / Stat"]
```

Nếu Grafana phiên bản đang dùng **không ghép được composite key đúng cách**, nên **tính trên backend** và trả một frame đã kết hợp thay vì cố xếp thêm transformations tùy tiện.

## 14. Ghép dữ liệu thời gian: timestamp cũng có thể không duy nhất

Trong Time series, field `Time` thường được chọn làm khóa. Nhưng **một thời điểm không nhất thiết định danh một sample duy nhất** khi query có nhiều services/instances. Ví dụ:

| Time | service | requests/s |
| --- | --- | ---: |
| 14:00 | checkout | 100 |
| 14:00 | catalog | 500 |

Và bảng khác:

| Time | service | 5xx/s |
| --- | --- | ---: |
| 14:00 | checkout | 2 |
| 14:00 | catalog | 5 |

Ghép **chỉ theo Time = 14:00** có thể tạo hoặc kết hợp các cặp không đúng service. **Khóa logic là `(Time, service)`**, không chỉ Time.

### 14.1. Bước query và bucket cần thống nhất

- Prometheus Query A đánh giá ở `14:00:00, 14:01:00`, Query B ở `14:00:30, 14:01:30`: **inner join theo timestamp chính xác** có thể rỗng.
- Một nguồn có bucket 5 phút, nguồn kia 1 phút: nếu rút thời gian về từng giờ rồi ghép, dễ tạo N:M.
- Loki logs dùng **event timestamps**, còn Tempo spans dùng **start time**; cả hai không tạo khóa request duy nhất chỉ bằng timestamp.
- Query A dùng `Last 15 minutes`, Query B dùng `Last 1 hour`: cùng service và timestamp cũng chưa chắc các giá trị tổng là so sánh được.

Khi chỉ cần **snapshot tỷ lệ 5xx hiện tại**, ưu tiên thực hiện tử/mẫu trong **một query hoặc query cùng grain/cửa sổ**; không ghép hai Time series khác cadence bằng cách làm tròn tùy tiện.

### 14.2. Không xóa label chỉ để join khớp

Một query `sum by (service, region)` có nhiều series, còn query kia `sum by (service)`. Xóa label `region` khỏi cái thứ nhất ở lớp hiển thị không tự phân bổ giá trị của cái thứ hai theo region. Muốn **một hàng mỗi service**, cả hai cần aggregate theo service; muốn **một hàng mỗi region**, cả hai phải có dữ liệu region phù hợp.

## 15. PromQL vector matching: khác SQL join nhưng cùng bài học về grain

Trong Prometheus, phép toán giữa hai **instant vectors** cần ghép những time series có nhãn tương ứng. Nó **không giống SQL join**: PromQL có quy tắc vector matching và thông thường **không chấp nhận many-to-many matching** cho phép toán số học/so sánh khi không xác định được một phía duy nhất.

Ví dụ tính **5xx rate theo service và region** với counter giả định `http_requests_total`:

```promql
100 *
sum by (service, region) (
  rate(http_requests_total{
    environment="prod",
    status=~"5.."
  }[5m])
)
/
sum by (service, region) (
  rate(http_requests_total{
    environment="prod"
  }[5m])
)
```

Hai vế đều được aggregate về **một series mỗi `(service, region)`**. Đây là cách tránh việc ghép hai bảng trong Grafana để tạo tỷ lệ. Nếu cần phân biệt nhiều environment đồng thời, giữ `environment` trong cả hai `sum by(...)` và có bộ lọc phù hợp; đừng trộn prod với staging.

### 15.1. Không thêm `on(...)`/`ignoring(...)` tùy tiện

Ví dụ có thêm nhãn `instance` ở numerator nhưng denominator đã được sum theo service. Ghép trực tiếp hai vectors có nhãn khác nhau thường gây mất match hoặc lỗi về tính duy nhất. **Giải pháp ưu tiên:** xác định grain mong muốn và aggregate cả hai vế tương thích, không vội thêm `ignoring(instance)` để “lấy số”.

`on(service, region)` có thể giới hạn nhãn dùng để matching khi cả hai vế thực sự có đúng một series cho mỗi bộ nhãn đó. Nhưng nếu một phía vẫn nhiều series khác `instance`, bạn chưa có một phép ghép một–một an toàn.

### 15.2. `group_left`/`group_right` không phải mẹo chữa trùng dữ liệu

PromQL cho phép matching **many-to-one** hoặc **one-to-many** trong một số phép toán bằng `group_left`/`group_right` khi có quan hệ xác định, ví dụ gắn một thông tin metadata duy nhất lên nhiều series chi tiết. Nhưng những modifiers này **không cho phép many-to-many số học tùy ý**, và không sửa một metadata vector chứa nhiều series cùng khóa mà bạn định coi là duy nhất.

Ví dụ **minh họa** nếu metric `target_info` có đúng một series `team` cho mỗi `(job, instance)`:

```promql
rate(http_requests_total[5m])
  * on(job, instance) group_left(team)
    target_info
```

Phép này chỉ hợp lệ và có ý nghĩa nếu labels thực sự tồn tại, `target_info` có tính duy nhất phù hợp, và giá trị của `target_info` được định nghĩa sao cho phép nhân không làm đổi sai giá trị metric (ví dụ info metric có value 1). **Không copy nguyên vào production** khi chưa kiểm tra instrumentation.

Nếu `target_info` có hai series cùng `(job, instance)`, query có thể báo lỗi duplicate/matching; đây là **tín hiệu phải sửa metadata hoặc khóa**, không phải lý do bỏ hết labels.

### 15.3. Missing series và mẫu số 0

Ngay cả khi vector matching đúng, một series 5xx có thể **không tồn tại** nếu exporter chưa từng tạo counter cho status 5xx. Khi ấy numerator rỗng có thể làm tỷ lệ của region đó biến mất thay vì hiện 0%. Nếu mẫu số bằng 0, tỷ lệ không xác định. Cần kiểm tra `up`, traffic, missing labels và quy ước tạo zero series trước khi quyết định biểu diễn No data.

## 16. Loki: dòng log và request không có khóa 1:1 mặc định

Một log line có thể chứa `service`, `region` và `trace_id`, nhưng:
- **Một request có thể ghi nhiều log lines**, nhất là retry, middleware và dependency.
- **Một request có thể không ghi log**, hoặc logging bị sampling/drop.
- Một `trace_id` có thể xuất hiện trên nhiều log lines/spans.
- Timestamps có thể trùng đến cùng mili giây; không dùng timestamp làm khóa event duy nhất.

Ví dụ LogQL đếm dòng log chứa `timeout` theo service, region:

```logql
sum by (service_name, region) (
  count_over_time(
    {service_name="checkout"} |= "timeout" [5m]
  )
)
```

Kết quả là **log lines/5m**, không tự là **HTTP failed requests/5m**. Nếu ghép số log này với Prometheus request count theo `(service, region)`, Table có thể đúng grain số học nhưng hai cột vẫn **đo hai đại lượng khác nhau**. Không đặt tên `error_rate_pct = timeout_logs / requests` rồi trình bày như chuẩn HTTP 5xx SLI khi chưa định nghĩa tương đương.

**Khi correlation:** nếu có trace ID/request ID thật, join hoặc data link theo ID có thể hữu ích để tìm **bằng chứng**, nhưng phải kiểm tra một ID có nhiều log rows hay không. Với tác vụ đếm lỗi, ưu tiên metric request-level hoặc định nghĩa dedup đúng.

## 17. Tempo: nhiều spans trên một trace không phải nhiều requests

Tempo có traces chứa nhiều spans. Một trace ID có thể gắn 10, 50 hoặc hàng trăm spans tùy các dịch vụ và dependency tham gia.

Nếu bạn:
1. Lấy một danh sách **request summaries** mỗi trace ID một hàng.
2. Lấy danh sách **spans** mỗi trace ID nhiều hàng.
3. Join chỉ theo `trace_id` rồi `SUM(request_count)`.

Thì một request có thể bị tính **một lần cho mỗi span**. Đây là **join 1:N có chủ đích phục vụ điều tra** nhưng **không được dùng tổng request sau join**.

Cách dùng phù hợp:
- **Trace view** để xem cây spans và latency theo từng dependency.
- **Table span-level** giữ rõ một hàng mỗi `(trace_id, span_id)`.
- **Request summary** để đếm một hàng theo request/trace khi ngữ nghĩa và sampling cho phép.
- **Data links** để mở trace ID từ metrics/logs đã instrument.

Không coi mọi trace là một request duy nhất nếu trace có thể đại diện những loại công việc khác, và không coi mẫu traces được sampled là toàn bộ request traffic. Khi thấy nhiều spans, đừng “khử trùng” bằng `DISTINCT trace_id` để tính mọi loại throughput; số trace được quan sát khác số request thật nếu sampling và coverage không được xác nhận.

## 18. Một dạng fanout ít thấy: metadata có nhiều phiên bản

Một dashboard có bảng traffic theo service và bảng `deployment_metadata` chứa lịch sử deploy:

| service | deployment_id | version | deployed_at |
| --- | --- | --- | --- |
| checkout | d-101 | v1 | 13:00 |
| checkout | d-102 | v2 | 14:00 |
| checkout | d-103 | v3 | 15:00 |

Một hàng `checkout, 10.000 requests` join theo `service` với ba records lịch sử sẽ tạo ba hàng và làm tổng traffic thành **30.000** nếu bị cộng sau join.

Nếu mục tiêu là gắn **version tại thời điểm request**, cần điều kiện **effective time/as-of join** phù hợp, không chỉ chọn bản deploy mới nhất tại lúc mở dashboard. Nếu mục tiêu là **version hiện tại**, lấy một row hợp lệ và duy nhất theo quy ước (và kiểm tra có nhiều active deploy canary/rolling hay không).

**Đừng dùng `SELECT DISTINCT service` tùy tiện** khi các deployment versions thực sự khác nhau. Nó có thể xóa thông tin hoặc chọn giá trị tùy ý. Để biểu diễn phân vùng traffic theo version, nguồn request phải **có version label/attribute** hoặc phép quy thuộc được định nghĩa đáng tin.

## 19. Vì sao DISTINCT, Last và Reduce không phải thuốc chữa chung

Một số “cách sửa” thường làm kết quả đẹp hơn mà không đảm bảo chính xác:

| Cách làm | Vì sao có vẻ hiệu quả | Vấn đề còn lại |
| --- | --- | --- |
| `SELECT DISTINCT` sau join | Giảm rows giống nhau | Không sửa grain; không biết phải giữ bản nào nếu values khác |
| `Group by service + SUM` sau join | Trả một hàng/service | Có thể cộng số đã lặp nhiều lần |
| `Reduce → Last` | Cho một số thay vì nhiều rows | Có thể chọn bản trùng bất kỳ hoặc giá trị cũ |
| `Reduce → Mean` | Số có vẻ hợp lý | Mean của duplicated values/tỷ lệ có thể sai trọng số |
| `Fill missing values → 0` | Hết null | Che mất dữ liệu, sai khác với không lỗi |
| Lọc bớt labels/fields | Bảng gọn, keys ít hơn | Làm mất điều kiện phân biệt region/instance/status |
| `topk/LIMIT 10` trước join | Ít rows nên nhìn dễ | Có thể bỏ nhóm cần thiết và thay mẫu số |
| Sắp xếp/ẩn cột duplicate | Màn hình không còn nhìn thấy trùng | Không ngăn tính tổng sai phía sau |

**Cách sửa đúng tùy mục tiêu:** pre-aggregate, chọn khóa đủ, sửa data source uniqueness, định nghĩa snapshot/as-of đúng hoặc **không join**. Khi buộc ghép 1:N để hiển thị metadata chi tiết, **không tính lại tổng ở grain đã bị fanout**.

## 20. Time range, labels và variables có thể làm join không khớp

Một join có vẻ đúng trên một time range nhưng sai trên time range khác:

- Query A tính requests `[5m]` theo `service, region`, Query B tính 5xx `[1h]` theo cùng nhãn. Hai số không cùng cửa sổ, không được dùng để tính error rate.
- Query A dùng `environment="prod"` nhưng B dùng biến `$environment` hiện là `staging`. Nếu khóa bỏ environment, số liệu có thể ghép sai; nếu khóa có environment, kết quả có thể không khớp.
- Query A trả `service="checkout"`, Query B trả `service_name="checkout"` từ Loki. Tên field/labels khác nhau cần mapping có ý nghĩa, không chỉ đổi tên để giả định hai chỉ số cùng đơn vị.
- Query A có `region="ap"`, B có `region="ap-southeast-1"`. Trước khi map phải kiểm tra chúng có thật sự cùng phạm vi.
- Một query thực thi theo **UTC buckets**, query khác theo **local-day buckets**; timestamp/text gần giống có thể là những cửa sổ khác.

### 20.1. Phạm vi trùng nhau về tên nhưng khác tập quan sát

Một service ở gateway và ở backend cùng tên `checkout` có thể đếm những events khác nhau. Tử 5xx của gateway có thể bao gồm retries/redirects còn mẫu ở backend không có; dù join key unique, phép chia vẫn sai về ngữ nghĩa.

**Một phép join chỉ bảo toàn tương quan keys; nó không bảo đảm tử là tập con của mẫu.** Tính đúng SLI cần định nghĩa HTTP response boundary, labels, time range và sampling/coverage.

## 21. Case study: lỗi 5xx “giảm” sau khi ghép bảng

Trong một incident giả định, checkout production có 10.000 responses và 100 lỗi 5xx trong 15 phút. Query A tổng hợp requests theo vùng `ap=8.000`, `eu=2.000`. Query B tổng hợp 5xx theo status: `500=30`, `502=50`, `503=20`.

Người thiết kế dashboard dùng **Join by field = service** rồi bổ sung **Add field from calculation** để tính `100 * errors_5xx / requests` và **Group by → Sum**. Bảng cuối hiện nhiều rows cùng service, sau khi reduce có thể thành một con số khoảng `0,67%` hoặc kết quả khác tùy hành vi transformation cụ thể. Do giá trị nhỏ hơn 1%, panel được tô xanh.

Nhóm SRE nhận thấy Prometheus error-rate panel tính trực tiếp từ counters cho giá trị khác, khoảng **1%**. Họ kiểm tra:

1. **Explore từng query:** A = 2 hàng theo region, B = 3 hàng theo status; hai nguồn có grain khác nhau.
2. **Inspect trước join:** mỗi query có giá trị đúng và cùng time range.
3. **Kiểm tra khóa:** `service=checkout` xuất hiện 2 lần ở A và 3 lần ở B.
4. **Mô phỏng SQL:** nếu join theo service, tạo 6 rows; A requests thành 30.000 khi SUM, B errors thành 200.
5. **Kiểm tra scope:** cả hai đều prod/checkout nên nguyên nhân chính là **khóa thiếu region/status grain**, không phải environment sai.
6. **Sửa query:** tổng hợp A/B cùng service để có một hàng/service, hoặc truy vấn B thêm region rồi aggregate theo service+region.
7. **Tính lại ratio:** từ totals hợp lệ `100 / 10.000 = 1%`, rồi kiểm tra từng region từ nguồn có nhãn region.
8. **Đặt kiểm thử:** alerts hoặc dashboard health checks cho số hàng/keys và đối chiếu totals của nguồn trước/sau khi thay đổi query.

**Bài học:** một panel lỗi **xanh** có thể xuất phát từ fanout làm **mẫu số bị nhân nhanh hơn tử số**. Điều quan trọng là chứng minh grain và join keys trước, không điều chỉnh thresholds cho khớp con số mong đợi.

## 22. Bài thực hành: tự tạo và sửa fanout có kiểm soát

Thực hành trên **dashboard bản sao hoặc dữ liệu giả định**, không sửa pipeline hay bảng production khi chưa được phép. Nếu không có PostgreSQL datasource, có thể làm các phép tính bằng tay theo bảng, sau đó áp dụng kiểm tra tương tự cho nguồn thật trong Explore/Inspect.

### Bước 1 — Viết mục tiêu và grain

Mục tiêu: “Trong 15 phút, hiển thị mỗi `(service, region)` một hàng gồm số requests, 5xx count và tỷ lệ 5xx.” Viết khóa dự kiến **`(environment, service, region, window)`**, cùng tập responses và cùng time range.

### Bước 2 — Quan sát hai query không cùng grain

Tạo Query A và B từ bảng phần 4. Đếm A có **2 rows**, B có **3 rows**. Ghi rõ A theo region, B theo status. **Không join ngay**; xác định liệu B có thông tin để chia 5xx cho mỗi region hay không.

### Bước 3 — Mô phỏng join sai

Trên dữ liệu SQL demo, join A/B theo `(environment, service)`. Dự đoán **6 rows**, tính lại `SUM(requests)=30.000` và `SUM(errors)=200`. Trong Grafana, nếu thử Join by field, **ghi số rows thật** vì transformation có thể không giống SQL trong mọi trường hợp; kiểm tra field duplication và ratio.

### Bước 4 — Thêm bảng region-level errors đúng nghĩa

Thay B bằng một nguồn có `ap=40 errors` và `eu=60 errors`, cùng 15 phút và environment. Chứng minh B có **một hàng cho mỗi key**. Nếu không có metadata region trong B, **không tự chia số lỗi**; chọn output service-level thay thế.

### Bước 5 — Sửa tại query

Ưu tiên một trong hai:
- Một SQL query `GROUP BY environment, service, region` đồng thời tính total/errors như phần 8.
- Hai nguồn đã pre-aggregate cùng composite key trước khi join như phần 9.

Kiểm tra output có **2 rows**, tổng requests 10.000 và tổng errors 100. Tỷ lệ ap = 0,5%, eu = 3%, overall = 1%.

### Bước 6 — Thử khóa thiếu environment

Tạo bản demo có cùng tên `checkout` ở prod và staging. Nếu bỏ `environment` khỏi khóa, kiểm tra hàng nào có thể ghép sai. Khôi phục khóa đầy đủ và so sánh.

### Bước 7 — Thử khóa thời gian

Tạo hai time buckets `14:00` và `14:05` trong cả hai nguồn. Thử join chỉ theo service: số kết hợp có thể nhân. Sau đó join bằng cùng service, region và **time bucket đồng nhất**. Nếu Grafana không hỗ trợ composite key cần thiết, chuyển logic vào SQL.

### Bước 8 — Thử metadata không duy nhất

Thêm hai bản ghi `region=ap` trong một bảng metadata mà hợp đồng yêu cầu một hàng/region. Chạy `GROUP BY region HAVING COUNT(*)>1`. Quan sát join có thể nhân các metrics; sửa metadata/hợp đồng trước khi đo lại.

### Bước 9 — Đọc lại Grafana panel

Mở **Inspect → Data** và kiểm tra:
- Số rows, số frames và field names trước/sau transformations.
- Giá trị requests/errors trước và sau join, có lặp không.
- `No data`, null, unmatched keys và timestamps.
- Calculated error rate đúng mẫu số và unit **Percent (0–100)**.
- Time range, variables, labels và query type Instant/Range có phù hợp không.

Lưu dashboard theo quyền, reload và kiểm chứng lại. Nếu dashboard do provisioning/Git quản lý, cập nhật nguồn theo quy trình hoặc dùng bản sao.

## 23. Bảng chẩn đoán nhanh

| Triệu chứng | Nghi vấn thường gặp | Kiểm tra đầu tiên |
| --- | --- | --- |
| Sau Join số rows tăng đột ngột | Khóa có nhiều bản ghi ở một/hai phía | `COUNT(*) GROUP BY join_key` ở cả A và B |
| Tổng requests tăng nhưng datasource gốc không đổi | Requests bị gắn lặp vào nhiều regions/status rows | So `SUM(A.requests)` trước/sau join |
| Error rate giảm bất thường dù 5xx tăng | Mẫu số bị nhân nhiều hơn tử | So total numerator/denominator theo grain |
| Service xuất hiện nhiều rows trùng tên | Thiếu `region`, `instance` hoặc `time` | Xác định grain từng query |
| `INNER JOIN` làm mất service | Khóa không khớp, label/time/tenant khác | Kiểm tra unmatched keys |
| `OUTER JOIN` có nhiều null | Thiếu dữ liệu phía kia hoặc key mismatch | Inspect source và expected keys |
| Joining theo Time tạo dữ liệu chéo service | Timestamp không unique trên toàn frame | Dùng `(Time, service)` hoặc query aggregate đúng |
| SQL ratio đúng, Grafana ratio sai | Transformation join/calculation sau query | Tắt thử từng transform trên bản sao |
| PromQL trả lỗi duplicate matches | Vector matching không unique một phía | Aggregate/đổi matching labels, kiểm tra `group_left` |
| Loki log count khác HTTP error count | Một request nhiều logs hoặc sampling | Kiểm tra event definition và coverage |
| Tempo span count lớn hơn số requests | Một trace có nhiều spans | Đếm theo đúng request/trace grain nếu phù hợp |
| Metadata join nhân đôi hàng | Bảng dimension có versions/shards trùng khóa | Kiểm tra uniqueness và effective time |
| `DISTINCT` làm số rows ít lại nhưng ratio vẫn sai | Khử row không sửa phép phân bổ | Tái thiết kế grain trước join |
| Biểu đồ chỉ sai trên range dài | Time buckets khác nhau, duplicate theo timestamp | So step, window và các label dimensions |
| Top 10 trông thay đổi sau join | Fanout/limit/sort diễn ra sai thứ tự | Aggregate và xếp hạng trên tập đúng trước LIMIT |

## 24. Checklist và câu hỏi tự đánh giá

### 24.1. Checklist trước khi xuất bản panel có join

- [ ] Tôi xác định rõ **một row/series ở A và B đại diện cho gì**.
- [ ] Tôi ghi rõ **output grain** muốn có sau join.
- [ ] Tôi biết **join key gồm những dimensions nào**, không chỉ dựa vào field trùng tên.
- [ ] Tôi đã kiểm tra **khóa có duy nhất trên mỗi phía** theo mục tiêu 1:1 hay không.
- [ ] Nếu cần 1:N, tôi biết **metric phía 1 không được cộng lại sau fanout**.
- [ ] Tôi đã loại/kiểm soát **N:M không có chủ đích** trước khi tính toán.
- [ ] Nếu có time dimension, bucket/window/step được **căn đúng và cùng timezone**.
- [ ] Tôi không ghép prod/staging hoặc cluster/region khác chỉ vì service trùng.
- [ ] Tử số và mẫu số của tỷ lệ thuộc **cùng tập, cùng thời gian, cùng grain**.
- [ ] Tôi đã so **row count, distinct join keys, tổng trước/sau và unmatched keys**.
- [ ] Tôi hiểu mode `Join by field` thực tế được phiên bản Grafana đang dùng xử lý như thế nào.
- [ ] Tôi không dùng `Group by`, `Reduce`, `DISTINCT`, `Fill 0` để che dữ liệu trùng hoặc thiếu.
- [ ] PromQL vector matching có labels/aggregation phù hợp, không dùng `group_left` như cách che lỗi.
- [ ] Tôi không đếm **Loki log lines** hoặc **Tempo spans** như request-level metrics khi chưa có định nghĩa đúng.
- [ ] Tôi đã xem **Explore/Inspect** ở những time ranges, variables và trường hợp No data tiêu biểu.
- [ ] Dashboard được lưu/đồng bộ provisioning đúng quyền và kiểm chứng sau reload.

### 24.2. Câu hỏi

**Câu hỏi 1 — fanout:** A có 4 rows cho cùng `service`, B có 3 rows cho cùng `service`. Với SQL inner join chỉ theo `service`, có bao nhiêu hàng kết quả? Nếu một giá trị ở mỗi row A bị lặp bao nhiêu lần?

**Câu hỏi 2 — khóa:** A theo `(environment, service, region)`, B theo `(environment, service, status_code)`. Vì sao không thể xác định error rate từng region chỉ bằng join theo service, kể cả khi mọi số đều numeric hợp lệ?

**Câu hỏi 3 — tỷ lệ:** Với ap 8.000 requests/40 errors và eu 2.000 requests/60 errors, tính tỷ lệ từng vùng và tổng. Vì sao trung bình hai tỷ lệ không cho tổng đúng?

**Câu hỏi 4 — metadata:** Một bảng `service_metadata` có ba deployment versions cho checkout. Join traffic theo `service` rồi SUM requests sai thế nào? Khi nào cần as-of join hoặc chọn version hiện hành?

**Câu hỏi 5 — PromQL:** Phép chia hai vectors theo service lỗi do một phía còn label `instance` và có nhiều series cùng service. Nêu cách xử lý dựa trên grain thay vì chỉ thêm `ignoring(instance)` hoặc `group_left`.

**Câu hỏi 6 — Grafana:** Query A/B độc lập cho số đúng, nhưng sau `Join by field` rồi `Group by SUM`, tổng requests tăng gấp đôi. Hãy mô tả trình tự chẩn đoán trong panel editor, Inspect và datasource.

### 24.3. Đáp án định hướng

- **1:** SQL inner join tạo **4 × 3 = 12 rows** khi mọi hàng cùng khóa; mỗi row A xuất hiện **3 lần**.
- **2:** B không có dimension region; không có căn cứ phân bổ status-level errors theo vùng. Cần dữ liệu lỗi có region hoặc chọn grain service-level.
- **3:** ap = **0,5%**, eu = **3,0%**, toàn bộ = `100 × (40 + 60) / (8000 + 2000) = 1,0%`; trung bình đơn giản là **1,75%**, sai vì traffic khác nhau.
- **4:** Một row traffic có thể bị lặp theo ba versions, làm tổng tăng gấp ba; cần bản metadata có khóa duy nhất theo mục tiêu, hoặc điều kiện hiệu lực theo thời gian nếu cần lịch sử.
- **5:** Định nghĩa rõ tính service-level hay instance-level. Tổng hợp hai phía về cùng grain bằng `sum by(...)`, rồi mới thực hiện phép chia; chỉ dùng vector matching modifiers khi biết quan hệ 1:1 hoặc N:1 thật sự.
- **6:** Kiểm tra field names/labels, rows per join key và totals của A/B trước join; tắt các transformations sau join trên bản sao; xác minh field join, output row count/unmatched; sửa grain ở datasource hoặc aggregate đúng trước khi join; kiểm chứng lại tỷ lệ và scope.

**Ghi nhớ:** **khóa ghép không duy nhất làm nhiều hàng xuất hiện hợp lệ về hình thức nhưng sai về định lượng**. Trước khi ghép, hãy biết **một hàng là gì, khóa nào định danh nó, mỗi phía có tối đa mấy hàng cho một khóa, và phép tổng sau join còn giữ nguyên ý nghĩa hay không**. Trong Grafana, việc hiển thị đầy đủ cột không thay cho kiểm tra uniqueness, time alignment, tử/mẫu và kết quả đối chiếu từ nguồn.

