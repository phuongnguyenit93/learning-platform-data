# Dùng dbt trên BigQuery để xây fact, dimension và mart có partition, clustering theo truy vấn tiêu thụ

## 1. Bài toán: từ raw BigQuery đến sản phẩm phục vụ truy vấn

Một pipeline **Data Engineering** trên Google Cloud có thể đưa dữ liệu từ PostgreSQL, API hoặc sự kiện vào Cloud Storage, Pub/Sub, Dataflow và BigQuery. Sau ingestion, nhóm dữ liệu cần biến đổi raw thành những bảng phân tích có **grain**, hợp đồng, lịch cập nhật và cách lưu trữ phù hợp với truy vấn của người dùng. **dbt** tổ chức SQL, dependency, tests và tài liệu; **BigQuery** thực thi phép biến đổi và lưu kết quả.

Đặt một bảng fact 2 TiB nhưng dashboard chỉ đọc 7 ngày gần nhất: nếu truy vấn không lọc partition, lượng byte quét có thể rất lớn. Ngược lại, tạo nhiều partition và cluster mọi bảng “cho chắc” có thể tăng độ phức tạp mà không có lợi nếu bảng nhỏ hoặc consumer không dùng các cột lọc đó.

**Mục tiêu bài học:** Dùng dbt trên BigQuery để xây **dimension**, **fact** và **mart** có ý nghĩa nghiệp vụ, rồi chọn **partition** và **clustering** dựa trên **query patterns của consumer**, không dựa vào cảm tính.

Bài thuộc chương **Pipeline trên Google Cloud** của module `DATA_ENGINEERING`: warehouse/lakehouse, thu thập batch/streaming, biến đổi dbt/Spark, điều phối, data quality, lineage và vận hành theo DataOps.

Kết thúc bài, người học cần làm được:

1. Xác định grain, khóa, measures, dimensional attributes và định nghĩa KPI.
2. Tổ chức project dbt BigQuery từ `source`, staging tới fact/dimension/mart.
3. Chọn cột partition và clustering theo tần suất, độ chọn lọc và cửa sổ truy vấn.
4. Tạo các model SQL, khai báo data tests và kiểm tra truy vấn tiêu thụ.
5. Hiểu giới hạn của incremental `merge` và `insert_overwrite` khi có CDC/late data.
6. Đo bytes processed, slot-ms, latency, chất lượng và chi phí trước khi phát hành.

## 2. Mô hình kiến trúc và ranh giới trách nhiệm

```mermaid
flowchart LR
    A["PostgreSQL / API / Events"] --> B["Batch / CDC / PubSub / Dataflow"]
    B --> R["BigQuery raw: dữ liệu nguồn & lịch sử CDC"]
    R --> S["dbt staging: chuẩn hóa & bản mới nhất"]
    S --> F["dbt fact: fct_orders"]
    S --> D["dbt dimension: dim_customers"]
    F --> M["dbt mart: mart_daily_revenue"]
    D --> M
    M --> BI["Dashboard / Finance / BI"]
    S --> T["dbt tests / quality"]
    F --> T
    D --> T
    M --> T
    T --> O["CI/CD + lineage + observability"]
```

- **BigQuery** là engine truy vấn và nơi lưu bảng. dbt biên dịch và gửi SQL, **không tự biến BigQuery thành cơ sở dữ liệu khác**.
- **`source()`** mô tả đầu vào bên ngoài project dbt; **`ref()`** mô tả quan hệ giữa các model do dbt quản lý.
- **Data mart** đóng gói KPI cho nhóm consumer cụ thể, thường có grain hẹp và dữ liệu đã tổng hợp.
- **BigQuery partitioning** chia dữ liệu theo đơn vị thời gian hoặc khoảng integer được hỗ trợ; **clustering** tổ chức các storage blocks theo cột để có thể giảm block phải đọc.
- **CI/DataOps** bảo vệ các hợp đồng dữ liệu, ngăn đổi nghĩa doanh thu/ngày mà không được review, và đo chất lượng sau phát hành.

Một pipeline có thể dùng Spark hoặc Dataproc để chuẩn hóa trước BigQuery; mô hình nghiệp vụ và tiêu chí chọn layout vẫn cần được quản lý giống nhau.

## 3. Fact, dimension và mart: bắt đầu từ grain

### Fact đơn hàng

Chọn grain: **một hàng cho mỗi `order_id` ở trạng thái hiện hành**. Không nhầm với bảng raw CDC có thể có nhiều sự kiện trên cùng một đơn hàng.

| Cột | Vai trò | Ví dụ |
| --- | --- | --- |
| `order_id` | Khóa nghiệp vụ của fact hiện hành | O1001 |
| `customer_id` | Khóa tham chiếu dimension | C01 |
| `order_date` | Ngày tạo đơn theo timezone trong contract | 2027-05-01 |
| `order_status` | Trạng thái hiện hành | COMPLETED |
| `gross_amount_vnd` | Tiền trước chiết khấu | 120000.00 |
| `discount_vnd` | Chiết khấu theo contract | 20000.00 |
| `net_amount_vnd` | Tiền ròng = gross - discount | 100000.00 |
| `source_version` | Thứ tự cập nhật từ nguồn | 12 |

**Bảng fact này giữ cả PENDING/CANCELED**, còn mart doanh thu chỉ chọn COMPLETED. Khi một đơn chuyển COMPLETED → CANCELED, fact được cập nhật **tại cùng khóa**, không tạo dòng trùng. Nếu fact là event fact hoặc order-line fact thì grain, test và aggregation sẽ khác.

### Dimension khách hàng

`dim_customers` giữ **một hàng hiện hành cho mỗi `customer_id`**, gồm `region`, `customer_segment` và `signup_date`. Đó là ví dụ **SCD Type 1**: nếu khách hàng đổi vùng, bảng chỉ giữ vùng mới.

**Lưu ý tính đúng lịch sử:** join fact cũ với dimension SCD1 sẽ có thể phân loại lại doanh thu lịch sử theo vùng hiện hành. Nếu cần vùng **tại thời điểm đặt đơn**, phải dùng thuộc tính snapshot trên fact hoặc SCD Type 2 với `valid_from/valid_to` và as-of join. Đừng dùng SCD1 để ngầm hứa rằng mọi báo cáo lịch sử là bất biến.

### Mart doanh thu

`mart_daily_revenue` có grain **(`order_date`, `region`)**, với `completed_orders` và `net_revenue_vnd`. Một dashboard có thể đọc bảng này trực tiếp mà không phải lặp lại JOIN/COUNT/SUM và định nghĩa trạng thái trên bảng raw.

Các bất biến cần được viết rõ:

- `order_id` unique, non-null ở fact hiện hành.
- `customer_id` unique ở dimension SCD1.
- (`order_date`, `region`) unique trong mart.
- `net_revenue_vnd` của mart bằng tổng `net_amount_vnd` trên những đơn COMPLETED cùng phạm vi.
- Mọi amount tính bằng **VND** với kiểu `NUMERIC`; logic xử lý NULL/discount được owner xác nhận.

## 4. Đo tập truy vấn tiêu thụ trước khi quyết định layout

Một ví dụ về nhu cầu:

| Consumer | Câu hỏi | Query filter thường gặp |
| --- | --- | --- |
| BI doanh thu | Doanh thu 7–30 ngày và một vùng | `order_date`, `region` |
| Customer support | Đơn của một khách trong 90 ngày | `customer_id`, `order_date` |
| Finance | Tổng theo tháng/khu vực | `order_date`, `region` |
| DataOps | Đối soát các ngày mới hoặc vừa backfill | `order_date` |
| Ad hoc | Khảo sát toàn bộ lịch sử | Có thể không lọc thời gian |

Đề xuất bắt đầu:

- Fact: partition theo `order_date`, cluster theo **`customer_id`** rồi cân nhắc `order_status` nếu có lọc.
- Dimension: có thể **không partition** vì là bảng hiện hành; cluster `customer_id` chỉ khi đủ lớn và lookup/filter thực sự được lợi.
- Mart: partition theo **`order_date`**, cluster **`region`** nếu mỗi partition đủ dữ liệu và dashboard thường lọc vùng.

Đây là **giả thuyết cần benchmark**. Với một mart chỉ vài MiB, lợi ích clustering có thể không đáng kể. Với fact có nhiều query theo `tenant_id` hơn khách hàng, nên cân nhắc lại cột/thứ tự cluster.

### Những dữ kiện nên ghi vào thiết kế

1. Top queries theo số lần chạy và tổng chi phí/slot-ms.
2. Cửa sổ thời gian: 1, 7, 30, 365 ngày, toàn lịch sử.
3. Filter cột nào thực sự xuất hiện; có function làm giảm partition pruning không.
4. Kích thước bảng và mỗi partition, skew, số dòng, cardinality các cột.
5. Query cần bảng gốc, tổng hợp hay kết quả đã phục vụ sẵn.
6. Tốc độ update/late data, yêu cầu backfill và chi phí refresh.
7. Ràng buộc bảo mật, quyền đọc, timezone và region BigQuery.

## 5. Partition trên BigQuery: chọn ngày nào?

| Kiểu partition | Khi nào phù hợp | Cần chú ý |
| --- | --- | --- |
| Time-unit column với DATE/TIMESTAMP/DATETIME | Query lọc thời gian nghiệp vụ thường xuyên | Granularity và kiểu cần đúng với khả năng BigQuery |
| Ingestion-time partition | Quan tâm luồng bản ghi đến kho khi nào | `_PARTITIONTIME`/`_PARTITIONDATE` không phải event time |
| Integer-range partition | Các query lọc theo khoảng số nguyên hợp lý | Không phù hợp với mọi khóa cardinality lớn |
| Không partition | Bảng nhỏ, query không có predicate thích hợp | Ít cấu hình hơn, có thể cluster riêng |

### Phân biệt ngày nghiệp vụ và ngày đến

Đơn O01 có `order_date=2027-05-01` nhưng sự kiện sửa đến raw ngày 04/05:

- Raw ingestion có thể đặt CDC vào partition của **04/05**.
- Fact partition theo `order_date` vẫn nằm trong partition của **01/05**.
- Một đợt incremental chọn raw theo ingestion window 04/05 phải cập nhật fact/mart của **ngày 01/05**.

Không thể suy ra ngày cần rebuild mart chỉ từ ngày ingested; phải đối chiếu khóa đơn và business date của bản đã được sửa.

### Partition pruning

Với fact partition trên `order_date`, truy vấn nên lọc trực tiếp:

```sql
SELECT
    order_date,
    SUM(net_amount_vnd) AS net_revenue_vnd
FROM `example-project.analytics.fct_orders`
WHERE order_date >= DATE '2027-05-01'
  AND order_date < DATE '2027-06-01'
  AND order_status = 'COMPLETED'
GROUP BY order_date;
```

Đây là đường truy vấn thuận lợi để loại partition không liên quan. Truy vấn chỉ lọc `customer_id` mà không giới hạn ngày sẽ không tự loại các day partitions. Filter chứa biểu thức phức tạp trên partition column hoặc subquery động cần được thử thực tế vì khả năng pruning có thể thay đổi.

Tùy policy, có thể bật **`require_partition_filter`** để tránh query toàn bảng ngoài ý muốn, nhưng phải kiểm tra tất cả consumer, dbt tests và backfill. Nếu thiếu filter, BigQuery có thể từ chối query; không nên bật đột ngột mà không lập kế hoạch chuyển đổi.

### Không chia partition quá vụn

Partition quá nhỏ tạo metadata overhead, còn partition quá rộng làm giảm khả năng bỏ qua dữ liệu. Không có granularity đúng cho mọi bảng: cân nhắc volume/ngày, truy vấn và giới hạn BigQuery thực tế. Các giới hạn dịch vụ và tùy chọn có thể thay đổi nên cấu hình phải được xác minh theo môi trường đang triển khai.

## 6. Clustering: thứ tự cột quyết định lợi ích

Clustering tổ chức blocks theo thứ tự các cột khai báo; BigQuery có thể bỏ qua một phần blocks khi query có predicate phù hợp. Với bảng partitioned, clustering áp dụng trong các partition.

```text
fct_orders
  PARTITION BY order_date
  CLUSTER BY customer_id, order_status

mart_daily_revenue
  PARTITION BY order_date
  CLUSTER BY region
```

Các nguyên tắc thiết kế:

- BigQuery thường cho khai báo tối đa **bốn clustering columns**.
- **Thứ tự cột** quan trọng: cột đứng đầu thường quyết định khả năng block pruning của các predicate.
- Ưu tiên cột mà query **lọc** thường xuyên và có tính chọn lọc; không mặc định clustering theo mọi join key đều nhanh.
- Clustering không phải chỉ mục B-tree và không bảo đảm giảm bytes đúng theo tỉ lệ rows thỏa filter.
- Bảng/partition nhỏ có thể không thấy lợi ích thực tế; BigQuery quản lý clustering/reclustering theo cơ chế của engine.

| Query | Partition ngày | Cluster customer | Cluster region của mart |
| --- | --- | --- | --- |
| Fact: 7 ngày | Có thể prune | Không rõ lợi ích nếu không filter customer | Không liên quan |
| Fact: 7 ngày, customer C01 | Có thể prune | Có thể giảm blocks | Không liên quan |
| Fact: customer C01 toàn bộ lịch sử | Không prune ngày | Có thể giảm blocks trên nhiều partition | Không liên quan |
| Mart: 30 ngày, South | Có thể prune | Không liên quan | Có thể giảm blocks |
| Toàn lịch sử, không filter | Ít tác dụng | Ít tác dụng | Ít tác dụng |

**Dry run** hữu ích cho ước lượng query, nhưng với clustering, hiệu quả block pruning có thể chỉ được xác định đầy đủ khi thực thi; nên đo job thực tế, kiểm soát result cache và cùng dữ liệu.

## 7. Phép tính gần đúng về dữ liệu được quét

Giả sử fact chứa **1.800 GiB** phân bố đều trong **180 ngày**, tương đương trung bình **10 GiB/ngày**. Dashboard hỏi 7 ngày:

```text
Dữ liệu trung bình/ngày = 1.800 / 180 = 10 GiB
Dữ liệu 7 ngày ≈ 70 GiB
Tỷ lệ số ngày được chọn = 7 / 180 ≈ 3,89%
```

Nếu predicate giúp partition pruning, phạm vi dữ liệu cần xét có thể nhỏ hơn rất nhiều so với 1.800 GiB. **70 GiB không phải bytes billed được BigQuery bảo đảm**: dữ liệu không đồng đều, column pruning, cache, format storage, clustering, chính sách pricing và nhiều yếu tố khác đều ảnh hưởng.

Khi thêm `region='South'` trên mart cluster theo region, có thể giảm đọc blocks hơn nữa, nhưng không được lấy phần trăm số dòng South làm tỉ lệ bytes saved chắc chắn. Hãy so các query tương đương và đo `total_bytes_processed`, `total_bytes_billed`, `total_slot_ms`, latency và tính đúng kết quả.

## 8. Tổ chức project dbt BigQuery

Cấu trúc ví dụ:

```text
commerce_analytics/
├── dbt_project.yml
├── models/
│   ├── sources.yml
│   ├── staging/stg_orders.sql
│   ├── dimensions/dim_customers.sql
│   ├── facts/fct_orders.sql
│   ├── marts/mart_daily_revenue.sql
│   └── schema.yml
├── tests/
├── macros/
└── snapshots/
```

Không bắt buộc dùng đúng folder này; quan trọng là model graph và ownership rõ ràng.

```yaml
# dbt_project.yml — ví dụ
name: commerce_analytics
version: "1.0.0"
config-version: 2
profile: commerce_analytics

model-paths: ["models"]
test-paths: ["tests"]

models:
  commerce_analytics:
    staging:
      +materialized: view
    dimensions:
      +materialized: table
    facts:
      +materialized: table
    marts:
      +materialized: table
```

Một profile phát triển với adapter `dbt-bigquery`:

```yaml
# profiles.yml — ví dụ local, không đặt credentials trong repo
commerce_analytics:
  target: dev
  outputs:
    dev:
      type: bigquery
      method: oauth
      project: "{{ env_var('BQ_PROJECT_ID') }}"
      dataset: "{{ env_var('BQ_DATASET', 'dev_analytics') }}"
      location: US
      threads: 4
      priority: interactive
```

Cần cài `dbt-core` và `dbt-bigquery` tương thích. Với production, nên dùng service identity/workload identity do runtime và adapter hỗ trợ, thay vì private-key file trong Git. `BQ_PROJECT_ID`, `BQ_DATASET`, region và danh tính thực thi cần được validate theo môi trường. BigQuery source/target phải tuân thủ location và data residency.

## 9. Khai báo nguồn và các giả định dữ liệu

Trong ví dụ xuyên suốt, có hai bảng raw CDC append-only:

- `raw_commerce.orders_cdc`: `order_id`, `customer_id`, `order_created_at`, `order_status`, `gross_amount_vnd`, `discount_vnd`, `source_version`, `ingested_at`, `event_id`.
- `raw_commerce.customers_cdc`: `customer_id`, `region`, `customer_segment`, `signup_at`, `source_version`, `source_updated_at`, `ingested_at`, `event_id`.

**Giả định học tập:** không có hard deletes; source_version tăng theo từng khóa nghiệp vụ; timestamp UTC; gross/discount chuyển thành NUMERIC; `discount_vnd=NULL` mang nghĩa **không giảm giá** (nếu nghiệp vụ khác phải sửa contract).

```yaml
# models/sources.yml
version: 2

sources:
  - name: commerce_raw
    database: "{{ env_var('BQ_SOURCE_PROJECT_ID') }}"
    schema: raw_commerce
    tables:
      - name: orders_cdc
        description: "Lịch sử bản ghi đơn hàng từ hệ giao dịch."
      - name: customers_cdc
        description: "Lịch sử thay đổi thuộc tính khách hàng."
```

Trong dbt-bigquery, `database` tương ứng Google Cloud project và `schema` tương ứng BigQuery dataset. `source()` giúp truy vết upstream trong dbt graph, nhưng không tự bao phủ lineage bên ngoài project (Dataflow, API, SQL ad hoc hay dashboard). Nguồn và quyền production cần được tách khỏi môi trường thử theo chính sách.

## 10. Staging: chuẩn hóa kiểu dữ liệu và chọn bản mới nhất

Một đơn hàng có thể có nhiều sự kiện CDC. Staging chọn phiên bản hiện hành theo `source_version` đã được hệ thống nguồn bảo đảm tăng theo `order_id`:

```sql
-- models/staging/stg_orders.sql
{{ config(materialized='view') }}

WITH typed AS (
  SELECT
    CAST(order_id AS STRING) AS order_id,
    CAST(customer_id AS STRING) AS customer_id,
    SAFE_CAST(order_created_at AS TIMESTAMP) AS order_created_at,
    CAST(order_status AS STRING) AS order_status,
    SAFE_CAST(gross_amount_vnd AS NUMERIC) AS gross_amount_vnd,
    SAFE_CAST(discount_vnd AS NUMERIC) AS discount_vnd,
    SAFE_CAST(source_version AS INT64) AS source_version,
    SAFE_CAST(ingested_at AS TIMESTAMP) AS source_ingested_at,
    CAST(event_id AS STRING) AS event_id
  FROM {{ source('commerce_raw', 'orders_cdc') }}
)

SELECT
  order_id,
  customer_id,
  order_created_at,
  DATE(order_created_at, 'UTC') AS order_date,
  order_status,
  gross_amount_vnd,
  discount_vnd,
  source_version,
  source_ingested_at,
  event_id
FROM typed
QUALIFY ROW_NUMBER() OVER (
  PARTITION BY order_id
  ORDER BY source_version DESC,
           source_ingested_at DESC,
           event_id DESC
) = 1
```

**Điểm cần kiểm tra:**

- `source_version` phải tăng theo mỗi khóa. `ingested_at` là giờ đến, **không** phải thứ tự nghiệp vụ khi có late event.
- Nếu hai bản cùng `order_id + source_version` nhưng payload khác nhau, cần phát hiện và quarantine thay vì chọn âm thầm bằng thứ tự `event_id`.
- `SAFE_CAST` trả NULL khi chuyển đổi lỗi; có kiểm tra null/domain để ngăn biến dữ liệu sai thành hợp lệ giả.
- `DATE(order_created_at, 'UTC')` dùng ngày UTC như contract minh họa. Muốn tính theo múi giờ kinh doanh khác phải sửa contract và test.
- View staging có thể quét lại toàn bộ raw CDC khi được tham chiếu; bảng rất lớn cần chiến lược raw partition/pruning, precompaction hoặc staging incremental.

## 11. Dimension `dim_customers`

Ví dụ dimension hiện hành (SCD Type 1), một dòng/khách hàng:

```sql
-- models/dimensions/dim_customers.sql
{{ config(materialized='table', cluster_by=['customer_id']) }}

WITH typed AS (
  SELECT
    CAST(customer_id AS STRING) AS customer_id,
    CAST(region AS STRING) AS region,
    CAST(customer_segment AS STRING) AS customer_segment,
    DATE(SAFE_CAST(signup_at AS TIMESTAMP), 'UTC') AS signup_date,
    SAFE_CAST(source_version AS INT64) AS source_version,
    SAFE_CAST(ingested_at AS TIMESTAMP) AS ingested_at,
    CAST(event_id AS STRING) AS event_id
  FROM {{ source('commerce_raw', 'customers_cdc') }}
)

SELECT
  customer_id, region, customer_segment, signup_date, source_version
FROM typed
QUALIFY ROW_NUMBER() OVER (
  PARTITION BY customer_id
  ORDER BY source_version DESC, ingested_at DESC, event_id DESC
) = 1
```

**Không nhất thiết partition** dimension hiện hành: mỗi khách có một dòng, truy vấn chủ yếu tra ID. Clustering `customer_id` chỉ nên giữ nếu dimension đủ lớn và truy vấn filter theo ID có lợi ích đo được; với bảng nhỏ có thể bỏ.

Khi vùng khách hàng thay đổi, SCD1 giữ **vùng mới nhất**, nên mart lịch sử có thể bị phân loại lại. Muốn vùng **tại thời điểm đặt đơn**, dùng dimension SCD Type 2 với khoảng hiệu lực và as-of join, hoặc lưu `region_at_order` đã được nguồn phê duyệt trên fact. Đây là quyết định ngữ nghĩa, không phải tối ưu vật lý đơn thuần.

## 12. Fact `fct_orders` có partition theo ngày

Dùng full table materialization ban đầu để kiểm chứng ngữ nghĩa và grain, rồi mới xem xét incremental.

```sql
-- models/facts/fct_orders.sql
{{ config(
  materialized='table',
  partition_by={
    'field': 'order_date',
    'data_type': 'date',
    'granularity': 'day'
  },
  cluster_by=['customer_id', 'order_status']
) }}

SELECT
  order_id,
  customer_id,
  order_date,
  order_created_at,
  order_status,
  gross_amount_vnd,
  COALESCE(discount_vnd, CAST(0 AS NUMERIC)) AS discount_vnd,
  gross_amount_vnd
    - COALESCE(discount_vnd, CAST(0 AS NUMERIC)) AS net_amount_vnd,
  source_version,
  source_ingested_at
FROM {{ ref('stg_orders') }}
```

Với query pattern đã nêu, `order_date` thường lọc trước nên là partition key. `customer_id` đứng đầu clustering vì bộ phận hỗ trợ thường hỏi đơn theo khách hàng trong một khoảng ngày; `order_status` chỉ là ứng viên thứ hai nếu được dùng trong filter.

Mô hình fact giữ cả `CANCELED` để khi trạng thái đơn thay đổi không làm mất vết hiện hành; mart sẽ chọn những dòng COMPLETED. Việc cập nhật trạng thái nên là **update một hàng `order_id`**, không append bản mới vào bảng fact snapshot.

Bắt buộc kiểm tra `order_id` unique/not null, `order_date` not null, `source_version` hợp lệ, numeric precision và quy tắc business về tiền. Một `SAFE_CAST` tạo NULL phải được phát hiện trước publish. Nếu nguồn có delete events, code ví dụ này chưa xử lý tombstone/delete.

## 13. Mart theo ngày và khu vực phục vụ BI

Mart `mart_daily_revenue` có grain (`order_date`, `region`); chỉ tính những đơn COMPLETED:

```sql
-- models/marts/mart_daily_revenue.sql
{{ config(
  materialized='table',
  partition_by={
    'field': 'order_date',
    'data_type': 'date',
    'granularity': 'day'
  },
  cluster_by=['region']
) }}

SELECT
  f.order_date,
  COALESCE(d.region, 'UNKNOWN') AS region,
  COUNT(*) AS completed_orders,
  SUM(f.net_amount_vnd) AS net_revenue_vnd
FROM {{ ref('fct_orders') }} AS f
LEFT JOIN {{ ref('dim_customers') }} AS d
  ON f.customer_id = d.customer_id
WHERE f.order_status = 'COMPLETED'
GROUP BY f.order_date, region
```

`COALESCE(region,'UNKNOWN')` giữ doanh thu khi dimension đến muộn, nhưng phải đo tỷ lệ UNKNOWN và điều tra. Không tự xem việc thiếu dimension là một trường hợp đúng về nghiệp vụ.

Query BI phù hợp với bố trí:

```sql
SELECT
  order_date,
  completed_orders,
  net_revenue_vnd
FROM `example-project.analytics.mart_daily_revenue`
WHERE order_date >= DATE '2027-05-01'
  AND order_date < DATE '2027-06-01'
  AND region = 'South'
ORDER BY order_date;
```

Filter `order_date` trực tiếp cho phép pruning theo ngày; filter `region` có thể giảm các block trong partition nếu clustering có ý nghĩa. Một báo cáo tổng hợp toàn tháng chỉ cần `SUM(net_revenue_vnd)` trên mart và điều kiện ngày, không cần scan raw hoặc JOIN lại dimension.

**Lưu ý lịch sử:** với SCD1, vùng hiện tại có thể làm thay đổi phân loại số liệu lịch sử. Nếu báo cáo Finance cần vùng tại thời điểm giao dịch, phải xây SCD2 hoặc snapshot thuộc tính lên fact; không thể sửa bằng clustering.

## 14. Data tests, contract và đối soát fact–mart

Một số generic tests bằng dbt:

```yaml
# models/schema.yml — ví dụ dbt
version: 2

models:
  - name: dim_customers
    columns:
      - name: customer_id
        data_tests:
          - not_null
          - unique

  - name: fct_orders
    description: "Một dòng cho mỗi order_id hiện hành."
    columns:
      - name: order_id
        data_tests:
          - not_null
          - unique
      - name: order_date
        data_tests:
          - not_null
      - name: customer_id
        data_tests:
          - not_null
          - relationships:
              arguments:
                to: ref('dim_customers')
                field: customer_id

  - name: mart_daily_revenue
    description: "Grain: (order_date, region)."
    columns:
      - name: order_date
        data_tests:
          - not_null
      - name: region
        data_tests:
          - not_null
```

Cấu trúc truyền tham số generic test có thể phụ thuộc phiên bản dbt; kiểm tra `dbt parse` và `dbt build` trong môi trường thực. Không bỏ qua `relationships` khi dimension thiếu; cần giải thích liệu do late ingestion, upstream hay sai khóa.

Test tự viết để kiểm tra grain mart:

```sql
-- tests/assert_mart_daily_grain.sql
SELECT
  order_date, region, COUNT(*) AS n
FROM {{ ref('mart_daily_revenue') }}
GROUP BY order_date, region
HAVING COUNT(*) > 1
```

Kỳ vọng **0 dòng**. Test đối soát doanh thu theo từng ngày giữa fact và mart:

```sql
-- tests/assert_daily_revenue_reconciled.sql
WITH fact_totals AS (
  SELECT order_date, SUM(net_amount_vnd) AS total_vnd
  FROM {{ ref('fct_orders') }}
  WHERE order_status = 'COMPLETED'
  GROUP BY order_date
),
mart_totals AS (
  SELECT order_date, SUM(net_revenue_vnd) AS total_vnd
  FROM {{ ref('mart_daily_revenue') }}
  GROUP BY order_date
)
SELECT
  COALESCE(f.order_date, m.order_date) AS order_date,
  f.total_vnd AS fact_total,
  m.total_vnd AS mart_total
FROM fact_totals AS f
FULL OUTER JOIN mart_totals AS m USING (order_date)
WHERE f.total_vnd IS DISTINCT FROM m.total_vnd
```

Đây là **test toàn bảng** nên có thể tốn bytes khi fact rất lớn. Production nên kết hợp kiểm tra partitions mới/có thay đổi mỗi run và một lượt kiểm tra toàn bộ theo lịch/rủi ro. Nếu bảng yêu cầu partition filter, test phải cung cấp điều kiện phù hợp; không được âm thầm bỏ contract. Cùng với parity tổng tiền, kiểm tra count, null, status, duplicate và dimension uniqueness.

## 15. Fact incremental `merge` và bản ghi CDC đến muộn

`materialized='table'` rebuild đơn giản nhưng tốn kém ở dữ liệu lớn. Với BigQuery, dbt có thể dùng incremental `merge` và `unique_key='order_id'`. Điều quan trọng là **ngày truy vấn** và **ngày bản ghi đến** khác nhau.

Ví dụ đơn O05 được tạo ngày 01/05, nhận phiên bản mới ngày 20/05. Cần đọc CDC theo **ingestion time 20/05** nhưng cập nhật fact/mart theo **business date 01/05**. Lọc raw theo `order_date` bảy ngày gần nhất có thể mất correction.

Skeleton incremental có kiểm tra source version:

```sql
-- Ví dụ thay fct_orders.sql bằng incremental khi phù hợp.
{{ config(
  materialized='incremental',
  incremental_strategy='merge',
  unique_key='order_id',
  partition_by={
    'field': 'order_date', 'data_type': 'date',
    'granularity': 'day'
  },
  cluster_by=['customer_id', 'order_status']
) }}

WITH incoming AS (
  SELECT
    CAST(order_id AS STRING) AS order_id,
    CAST(customer_id AS STRING) AS customer_id,
    SAFE_CAST(order_created_at AS TIMESTAMP) AS order_created_at,
    CAST(order_status AS STRING) AS order_status,
    SAFE_CAST(gross_amount_vnd AS NUMERIC) AS gross_amount_vnd,
    SAFE_CAST(discount_vnd AS NUMERIC) AS discount_vnd,
    SAFE_CAST(source_version AS INT64) AS source_version,
    SAFE_CAST(ingested_at AS TIMESTAMP) AS source_ingested_at,
    CAST(event_id AS STRING) AS event_id
  FROM {{ source('commerce_raw', 'orders_cdc') }}
  {% if is_incremental() %}
  WHERE ingested_at >= TIMESTAMP_SUB(
    CURRENT_TIMESTAMP(),
    INTERVAL {{ var('ingest_lookback_days', 7) }} DAY
  )
  {% endif %}
),
candidate AS (
  SELECT
    order_id,
    customer_id,
    DATE(order_created_at, 'UTC') AS order_date,
    order_created_at,
    order_status,
    gross_amount_vnd,
    COALESCE(discount_vnd, CAST(0 AS NUMERIC)) AS discount_vnd,
    gross_amount_vnd
      - COALESCE(discount_vnd, CAST(0 AS NUMERIC)) AS net_amount_vnd,
    source_version,
    source_ingested_at
  FROM incoming
  QUALIFY ROW_NUMBER() OVER (
    PARTITION BY order_id
    ORDER BY source_version DESC,
             source_ingested_at DESC, event_id DESC
  ) = 1
)

SELECT c.*
FROM candidate AS c
{% if is_incremental() %}
LEFT JOIN {{ this }} AS t
  ON c.order_id = t.order_id
WHERE t.order_id IS NULL OR c.source_version > t.source_version
{% endif %}
```

**Vì sao so với target?** dbt `MERGE` theo `unique_key` không tự hiểu bản CDC nào mới hơn. Nếu event cũ được replay với ingestion time mới, MERGE đơn giản có thể ghi đè trạng thái mới. Bộ lọc `source_version > t.source_version` ngăn trường hợp này theo contract nhưng có thể gây **scan target tốn kém**; cách tối ưu khác cần được thử và chứng minh đúng.

Giới hạn của ví dụ:

- `source_version` phải tăng; cùng version với payload khác cần quarantine.
- Raw phải có layout/ingestion field phù hợp cho window scan.
- Lookback 7 ngày không bao phủ mọi outage và late arrivals; cần backfill ngoài cửa sổ.
- Không hỗ trợ hard deletes/tombstones; cần thiết kế riêng.
- Concurrent writers, correction làm đổi `order_date` và MERGE target scan đều cần thử.
- Không đặt destination partition predicates thiếu chứng minh: có thể **không match đơn ở ngày cũ**, tạo duplicate thay vì update.
- Muốn tiết kiệm hơn có thể chọn incremental state upstream hoặc merge có điều kiện được quản trị, không bỏ tính đúng để giảm scan.

## 16. Mart incremental `insert_overwrite` theo partition

Với mart theo ngày, một thay đổi đơn hàng có thể ảnh hưởng **toàn bộ aggregate của ngày đó**. BigQuery dbt adapter có chiến lược incremental `insert_overwrite` theo partition trong các phiên bản hỗ trợ.

```sql
-- Ví dụ thay model mart bằng incremental, cần hoạch định ngày bị ảnh hưởng.
{{ config(
  materialized='incremental',
  incremental_strategy='insert_overwrite',
  partition_by={
    'field': 'order_date', 'data_type': 'date',
    'granularity': 'day'
  },
  cluster_by=['region']
) }}

SELECT
  f.order_date,
  COALESCE(d.region, 'UNKNOWN') AS region,
  COUNT(*) AS completed_orders,
  SUM(f.net_amount_vnd) AS net_revenue_vnd
FROM {{ ref('fct_orders') }} AS f
LEFT JOIN {{ ref('dim_customers') }} AS d
  ON f.customer_id = d.customer_id
WHERE f.order_status = 'COMPLETED'
{% if is_incremental() %}
  AND f.order_date >= DATE_SUB(
    CURRENT_DATE('UTC'), INTERVAL {{ var('mart_lookback_days', 7) }} DAY
  )
{% endif %}
GROUP BY f.order_date, region
```

**Đây là minh họa rolling-window, chưa đủ để bảo đảm correctness production.** Correction của đơn cũ có thể nằm ngoài 7 ngày. Hơn nữa, nếu **toàn bộ một ngày không còn đơn hoàn tất**, kết quả SELECT không có dòng nào cho ngày đó: chế độ dynamic discovery có thể **không đưa partition đó vào danh sách overwrite**, làm mart còn số liệu cũ.

Một quy trình chính xác:

1. Từ các CDC events mới, xác định tất cả **business dates bị ảnh hưởng**, kể cả ngày cũ/nếu partition key thay.
2. Từ fact current, tính lại **toàn bộ** kết quả cho các ngày ấy.
3. Thay/xóa đúng tập partition đã duyệt, kể cả partition trở nên rỗng; cơ chế cụ thể phải được kiểm tra trên adapter.
4. Đối soát completed_orders, doanh thu và uniqueness grain, rồi mới publish.
5. Lưu run ID, code/config version, affected partitions, snapshot và kế hoạch khôi phục.

Tương tự, nếu MERGE mart theo khóa (`order_date`, `region`) mà nhóm aggregate biến mất khỏi source, upsert thông thường sẽ **không xóa** dòng cũ. Cần delete handling hoặc rebuild partition có kiểm chứng.

## 17. Chọn chiến lược materialization theo mục đích

| Model | Chiến lược khởi đầu | Khi dữ liệu tăng | Kiểm soát quan trọng |
| --- | --- | --- | --- |
| `stg_orders` | View latest CDC | Staging compacted/incremental | Conflict, cast lỗi, scan raw |
| `dim_customers` | Table SCD1 | Merge/SCD2 khi yêu cầu | SCD semantics, unique ID |
| `fct_orders` | Table partitioned, clustered | Incremental merge | Source version, late updates |
| `mart_daily_revenue` | Table partitioned, clustered | Rebuild affected partitions | Xác định đủ ngày và nhóm biến mất |
| BI view | View từ mart | Mart riêng cho workload khác | Tránh KPI lệch định nghĩa |

**Không cần tất cả model incremental.** Dimension nhỏ hoặc mart nhỏ có thể rebuild toàn bộ nhanh, đơn giản và an toàn hơn. Quyết định nên dựa trên workload, chi phí, freshness và khả năng kiểm chứng, không theo xu hướng.

## 18. Điều phối pipeline và điều kiện công bố dữ liệu

Một lịch chạy dbt hoàn chỉnh cần bảo đảm raw đã đạt mức đầy đủ thích hợp trước khi các fact/mart được publish:

```mermaid
flowchart TD
    A["Batch / CDC / Dataflow vào BigQuery raw"] --> B{"Raw freshness & completeness"}
    B -- "Không đạt" --> X["Giữ pipeline, retry có giới hạn, cảnh báo"]
    B -- "Đạt" --> C["dbt staging, dimensions, facts"]
    C --> D["dbt tests + contract + reconciliation"]
    D --> E{"Quality pass?"}
    E -- "Không" --> X
    E -- "Có" --> F["dbt mart refresh / partition publish"]
    F --> G["Mart smoke test, BI availability"]
    G --> H["Run metadata + lineage + audit"]
```

Orchestrator có thể là Cloud Composer/Airflow, Workflows, Cloud Run Jobs hoặc hệ thống DataOps hiện hữu, theo nền tảng đang dùng. Đừng gắn logic nghiệp vụ vào riêng scheduler; model dbt phải có khả năng chạy lại với cùng snapshot/cấu hình.

**Metadata tối thiểu của run**:

| Trường | Mục đích |
| --- | --- |
| `run_id`, `environment` | Xác định lần chạy và nơi thực thi |
| `code_sha`, `dbt_manifest_digest` | Tái hiện SQL và đồ thị phụ thuộc |
| `config_revision`, `BQ_PROJECT_ID`, `BQ_DATASET` | Biết target và các tham số có hiệu lực |
| `input_watermark`, `snapshot_ref` | Xác định dữ liệu nguồn được phép đọc |
| `affected_partitions` | Theo dõi ngày đã sửa, phục hồi và backfill |
| `bq_job_ids` | Tra query profile, bytes và chi phí |
| `quality_results` | Không chỉ biết job báo thành công |
| `published_at` | Freshness phục vụ dashboard |
| `business_contract_version` | Biết cách tính doanh thu và timezone |

Nếu ingestion chưa hoàn thành một cửa sổ ngày, job dbt có thể **thành công cú pháp** nhưng tạo mart thiếu dữ liệu. Điều kiện xuất bản phải gắn với completeness/watermark và data tests, không chỉ job status.

### Vai trò của source freshness

dbt có thể theo dõi freshness nguồn khi metadata loaded-at được cấu hình phù hợp phiên bản. Tuy nhiên một timestamp cuối cùng rất mới **không chứng minh tất cả events trước đó đã đến**. Với CDC, cần theo dõi source offsets/checkpoints, source lag và khả năng có missing range; với batch cần manifest/count/batch success theo contract.

## 19. Đo BigQuery query performance và chi phí đúng cách

BigQuery hỗ trợ nhiều mô hình cấp phát/tính phí compute; không nên học thuộc một mức giá USD/TiB rồi áp dụng cho mọi dự án. Để quyết định layout, cần nhìn workload và số liệu thực tế:

- `total_bytes_processed`: lượng dữ liệu xử lý trong query.
- `total_bytes_billed`: thông số liên quan byte billing khi áp dụng; có thể khác processed.
- `total_slot_ms`: mức tiêu thụ slot thời gian, hữu ích khi so năng lực compute.
- Query duration/queueing: độ trễ người dùng cảm nhận, kể cả chờ resource.
- Result cache: có thể khiến benchmark query tưởng như rẻ/nhanh hơn.
- Chi phí **refresh/merge/backfill** và storage: không chỉ SELECT.
- Region/location, quotas, concurrency và workload BI khác cùng thời điểm.

### Truy vấn metadata một location

```sql
-- Ví dụ kiểm tra jobs chạy ở multi-region US;
-- thay region cho đúng location thực tế.
SELECT
    job_id,
    creation_time,
    total_bytes_processed,
    total_bytes_billed,
    total_slot_ms
FROM `region-us`.INFORMATION_SCHEMA.JOBS_BY_PROJECT
WHERE creation_time >= TIMESTAMP_SUB(
    CURRENT_TIMESTAMP(), INTERVAL 7 DAY
)
  AND job_type = 'QUERY'
ORDER BY creation_time DESC
LIMIT 100;
```

Người chạy cần quyền xem job metadata tương ứng. Các INFORMATION_SCHEMA region-scoped chỉ phản ánh jobs phù hợp location; không dùng kết quả US để kết luận về một dataset thuộc location khác. Không sao chép query text chứa PII vào báo cáo không được phép.

### Phương pháp benchmark partition và clustering

1. Chọn 3–5 query **đại diện** cho BI, support, Finance và DataOps; ghi tần suất.
2. Ghi baseline: SQL, version schema, volume, distribution ngày/vùng, result row count, bytes, slot-ms và latency.
3. Dựng bảng thử có bố trí partition/clustering thay thế trong environment có quyền phù hợp.
4. Chạy **cùng query logic và input snapshot** trên từng thiết kế, kiểm soát cache, concurrency, location.
5. So kết quả **theo row và aggregate**; truy vấn nhanh nhưng lệch tiền không hợp lệ.
6. Đo cả chi phí **tạo/refesh** bảng và truy vấn tiêu thụ.
7. Lặp benchmark để tránh kết luận từ một lần cache ấm hoặc tài nguyên nhàn rỗi khác nhau.
8. Xem kết quả trên **toàn bộ tập consumer**, không chỉ một query dễ tối ưu.

Dry run có thể ước tính bytes scanned nhưng không luôn phản ánh chính xác **clustering block pruning** cuối cùng; dùng query jobs thực tế để đánh giá.

### Ví dụ so sánh có kiểm soát

Giả định query logic và kết quả giống nhau:

| Thiết kế thử | Processed bytes giả định | Slot-ms giả định | Kết luận sơ bộ |
| --- | ---: | ---: | --- |
| Bảng không partition | 1.800 GiB | 8.000.000 | Baseline |
| Partition theo ngày | 75 GiB | 500.000 | Giảm scan rõ cho query 7 ngày |
| Partition + cluster phù hợp filter | 28 GiB | 260.000 | Có thể thêm lợi ích theo workload |

Đây là **số giả định minh họa**, không phải dự đoán BigQuery cho mọi bảng. Nếu cùng cấu trúc lại làm merge/backfill đắt hơn đáng kể, cần tính tổng chi phí và SLO trước khi chọn.

## 20. Tối ưu truy vấn tiêu thụ nhưng không phá mô hình

Một số nguyên tắc thực hành:

| Hiện tượng | Rủi ro | Hướng xử lý |
| --- | --- | --- |
| Dashboard quét fact khi chỉ cần doanh thu/ngày | Scan nhiều, lặp business logic | Dùng mart tổng hợp có contract |
| Dùng `SELECT *` cho 2 cột | Đọc dữ liệu không cần | Chọn cột cụ thể |
| Filter không hạn chế ngày của bảng partition | Quét nhiều partition | Truyền date window đúng nghĩa nghiệp vụ |
| Clustering theo cột chỉ dùng trong JOIN | Lợi ích không chắc chắn | Benchmark theo **predicate filter** thực tế |
| Cluster tất cả dimension nhỏ | Tăng complexity nhưng ít lợi ích | Đo trước, bỏ nếu không đáng |
| Fact incremental quét target nhiều | Merge cost cao | State/CDC compact, tối ưu có bảo vệ late corrections |
| Mart chỉ lấy các order mới rồi overwrite cả ngày | Mất những order cũ cùng ngày | Recompute đủ **toàn bộ partition** |
| Cache giúp benchmark đẹp | Sai kết luận về cost scan | Kiểm soát query cache và đo nhiều lần |
| Xóa dữ liệu cũ để giảm storage | Mất backfill/đối soát | Retention theo policy và yêu cầu nghiệp vụ |

**Đặt dữ liệu gần consumer** không nhất thiết là sao chép mọi thứ. Một mart đúng grain thường tránh việc nhiều dashboard tự join/sum theo cách khác nhau, giảm lệch định nghĩa KPI. Nhưng mỗi mart thêm một lịch refresh, contract và owner: chỉ tạo khi có nhu cầu thật.

## 21. IAM, vùng dữ liệu và bảo mật trên Google Cloud

Một pipeline dbt production cần phân tách:

- **CI identity**: chạy parse/build/test ở dataset kiểm thử, quyền source theo môi trường và giới hạn phù hợp.
- **Production deployment identity**: quyền tạo BigQuery jobs, đọc raw và ghi **chính dataset đích** cần thiết; không dùng tài khoản admin chung.
- **BI consumer identity**: đọc mart đã phê duyệt; không tự được cấp quyền xem raw chứa thông tin nhạy cảm.
- **Dev/staging/prod isolation**: dataset hoặc project, workloads, secret references và audit riêng, hạn chế cross-environment writes.
- **Data governance**: row/column-level controls, masking, policy tags, encryption, data retention và audit theo hệ thống thực.
- **Secrets**: không commit service account JSON/private key vào Git; dùng cơ chế identity và secret management được môi trường hỗ trợ.
- **Location**: BigQuery dataset và các phép truy vấn phải tuân thủ location, data residency và quy tắc chia sẻ dữ liệu của tổ chức.

Thay `partition_expiration_days`, retention hoặc cấu hình xóa partition có thể làm mất dữ liệu cần đối soát/hồi phục; phải có approval theo mức ảnh hưởng, không chỉ thay thông số chi phí.

Một người có thể được quyền đọc `mart_daily_revenue` nhưng không được phép truy cập `raw_commerce.orders_cdc`. Việc materialize mart có thể giúp cung cấp số liệu đã tổng hợp với quyền hạn và hợp đồng rõ ràng hơn, **không tự bảo đảm ẩn danh** nếu group quá nhỏ hoặc dữ liệu có thể suy luận lại cá nhân.

## 22. CI/CD và thay đổi layout có kiểm soát

Một release an toàn có các bước:

1. **PR:** trình bày thay đổi grain, SQL, business KPI, `partition_by`, `cluster_by`, materialization và impact consumer.
2. **Static/test:** `dbt parse`, `dbt compile`, secret scan, model contracts, source schemas, unit tests.
3. **Staging:** chạy `dbt build` với data snapshot/đầu vào đại diện, kiểm tra BigQuery table properties và kết quả.
4. **Performance:** so query benchmark theo tần suất consumer và chi phí refresh/merge.
5. **Approval:** data product owner cho KPI, platform owner cho migration/cost, security khi đổi quyền/PII.
6. **Promote:** cùng project code/adapter/dependency version với cấu hình được xác nhận; ghi artifact digest, config SHA và environment.
7. **Post-deploy:** data tests, freshness, mart values, BI query performance, cost guardrails.
8. **Rollback:** có snapshot/version/candidate table, runbook khôi phục và kiểm tra downstream đã dùng dữ liệu sai chưa.

### Thay partition key không chỉ là đổi một dòng config

Đổi fact từ partition `order_date` sang `source_ingested_at` có thể cần **tạo bảng mới và di chuyển/công bố** theo chiến lược hỗ trợ của BigQuery/dbt. Kế hoạch:

- Tạo bảng v2, nạp đầy đủ dữ liệu có kiểm tra.
- So grain, row count, totals, null và performance trên cùng input.
- Cập nhật model references/consumer queries, permissions và `require_partition_filter` theo policy.
- Cutover có phê duyệt; giữ bản cũ hoặc backup để rollback.
- Theo dõi merge/backfill và loại bỏ quyền/bảng v1 theo retention khi an toàn.

Không ép query dashboard thay partition key vật lý nếu nó không khớp **câu hỏi nghiệp vụ**; cần cân nhắc source ingestion và fact consumption là hai workload khác nhau.

### Idempotency và retry

dbt job có thể chạy lại sau lỗi mạng, timeout hoặc orchestration retry. Fact phải giữ một hàng/order hiện hành (khóa và version), còn mart phải rebuild đúng nhóm/partition ảnh hưởng. `mode append` tương đương về ngữ nghĩa sẽ không phù hợp cho bảng current nếu không có chống trùng. Một run báo SUCCESS mà dữ liệu có bản ghi nhân đôi vẫn là thất bại DataOps.

## 23. Bài thực hành: fact, dimension, mart và layout

### Dữ kiện

Nhóm commerce xây ba model BigQuery qua dbt. Hệ dữ liệu đã dedup đúng `source_version`, không có hard deletes, không có thay đổi `region` trong phạm vi bài. Ngày theo UTC; tiền theo VND, `discount_vnd=NULL` có nghĩa không giảm giá.

Dimension:

| customer_id | region |
| --- | --- |
| C01 | North |
| C02 | South |
| C03 | South |

Fact đầu vào:

| order_id | order_date | customer_id | status | gross_amount_vnd | discount_vnd |
| --- | --- | --- | --- | ---: | ---: |
| O01 | 2027-05-01 | C01 | COMPLETED | 120.000 | 20.000 |
| O02 | 2027-05-01 | C02 | COMPLETED | 200.000 | 0 |
| O03 | 2027-05-02 | C01 | CANCELED | 80.000 | 10.000 |
| O04 | 2027-05-02 | C03 | COMPLETED | 150.000 | 30.000 |
| O05 | 2027-05-02 | C02 | COMPLETED | 90.000 | 10.000 |
| O06 | 2027-05-03 | C01 | COMPLETED | 100.000 | NULL |

Consumption patterns:

- BI xem doanh thu theo `order_date` và `region` trong 7–30 ngày.
- Support tìm `customer_id` trong 90 ngày.
- Mart chỉ tính `COMPLETED`; fact vẫn giữ mọi trạng thái.
- Job có thể retry và backfill; kết quả sau chạy lại phải như một lần xử lý.

**Yêu cầu:**

1. Xác định grain và unique key của fact, dimension, mart.
2. Đề xuất partition/clustering cho ba model, giải thích bằng query patterns.
3. Tính `net_amount_vnd` từng đơn và xử lý NULL discount.
4. Tính mọi dòng mart (`order_date`, `region`, `completed_orders`, `net_revenue_vnd`).
5. Tính doanh thu South từ 01/05 đến hết 02/05.
6. Viết một query BigQuery giúp prune partition và lọc region.
7. Đề xuất ít nhất sáu dbt tests/kiểm tra chất lượng, gồm cả reconciliation.
8. Giải thích vì sao query fact theo customer không có ngày có thể phải đọc nhiều partition.
9. Khi nguồn gửi một event sửa đơn ngày cũ, mô tả cách xác định partition mart phải rebuild.
10. Chọn một cách benchmark so sánh bảng cluster và không cluster, có kiểm soát cache.

### Trường hợp sửa dữ liệu sau lần chạy đầu

CDC gửi **phiên bản mới** của O05, đổi status từ `COMPLETED` sang `CANCELED`, giữ nguyên order_date/amount, source_version tăng. Xác định:

- Trạng thái fact sau MERGE.
- Ngày nào của mart cần tính lại.
- Tổng doanh thu và số đơn hoàn tất mới.
- Trường hợp nào merge mart theo khóa (`date`, `region`) không xóa được số liệu cũ.

### Gợi ý tự đối chiếu

Từng đơn:

| Order | Net VND | Được tính vào mart? |
| --- | ---: | --- |
| O01 | 100.000 | Có |
| O02 | 200.000 | Có |
| O03 | 70.000 | Không, CANCELED |
| O04 | 120.000 | Có |
| O05 | 80.000 | Có |
| O06 | 100.000 | Có; NULL discount = 0 |

Mart ban đầu:

| order_date | region | completed_orders | net_revenue_vnd |
| --- | --- | ---: | ---: |
| 2027-05-01 | North | 1 | 100.000 |
| 2027-05-01 | South | 1 | 200.000 |
| 2027-05-02 | South | 2 | 200.000 |
| 2027-05-03 | North | 1 | 100.000 |

**Tổng ban đầu: 5 đơn hoàn tất, 600.000 VND.** Riêng South trong 01–02/05: 3 đơn, **400.000 VND**. Truy vấn:

```sql
SELECT
  SUM(completed_orders) AS completed_orders,
  SUM(net_revenue_vnd) AS net_revenue_vnd
FROM `example-project.analytics.mart_daily_revenue`
WHERE order_date >= DATE '2027-05-01'
  AND order_date < DATE '2027-05-03'
  AND region = 'South';
```

Sau correction O05, fact vẫn có O05 nhưng trạng thái **CANCELED** và source_version mới; không có dòng trùng. Mart của **2027-05-02** phải tính lại: South còn **1 đơn, 120.000 VND**. Tổng toàn bộ giảm **80.000 VND** còn **520.000 VND**, **4 đơn hoàn tất**. Riêng South 01–02/05 còn **320.000 VND**, 2 đơn.

Nếu **mọi** đơn trong một (`date, region`) bị hủy, nguồn aggregate mới không còn dòng nhóm đó; MERGE kiểu upsert-only không tự xóa dòng cũ. Phải delete/rebuild các partition đã ảnh hưởng với logic hoàn chỉnh.

## 24. Checklist production

### Mô hình và ngữ nghĩa

- [ ] Grain và unique key của mỗi fact, dimension, mart được mô tả và kiểm thử.
- [ ] Quy tắc SCD1/SCD2, timezone, trạng thái đơn và giá trị tiền được owner phê duyệt.
- [ ] CDC có version/ID, phát hiện xung đột, null/cast errors và delete events khi cần.
- [ ] Có consumer catalog và mẫu truy vấn thật làm cơ sở thiết kế layout.

### BigQuery và dbt

- [ ] Partition column/kiểu/granularity phù hợp filter và retention.
- [ ] Clustering columns/thứ tự được chứng minh qua benchmark, không chỉ dự đoán.
- [ ] Query tiêu thụ có partition predicates trực tiếp và không đọc cột thừa.
- [ ] dbt sources, refs, tests, manifest và docs được version hóa.
- [ ] Incremental xử lý late arrival, source version, changed dates và idempotency.
- [ ] Mart rebuild đủ partition và xử lý aggregate groups biến mất.

### CI/CD, bảo mật và quan sát

- [ ] Dev/staging/prod tách danh tính, dataset/permissions và secrets.
- [ ] Có quality gate, freshness, source completeness và reconciliation.
- [ ] Có benchmark bytes/slot-ms/latency trên queries của consumer.
- [ ] Ghi run metadata, affected partitions, BigQuery job IDs và config/code revision.
- [ ] Có approval/rollback cho đổi grain, KPI, partition key, IAM, backfill lớn.
- [ ] Sau deploy kiểm tra đúng dataset/partition, BI result, cost, freshness và lineage.
- [ ] Không tắt test hoặc xóa dữ liệu lịch sử ngoài retention policy để giảm chi phí.

## 25. Tổng kết

Một thiết kế **dbt trên BigQuery** tốt bắt đầu từ **nghĩa và grain của dữ liệu**, không bắt đầu từ số partition hay tên bảng. Fact lưu quan sát/trạng thái nghiệp vụ; dimension cung cấp ngữ cảnh; mart tổng hợp theo đúng câu hỏi của consumer. dbt quản lý SQL, dependencies, data contracts và tests; BigQuery xử lý và phục vụ các bảng với cấu trúc vật lý phù hợp.

**Partition** có lợi khi truy vấn thường giới hạn theo thời gian hoặc phạm vi partition hợp lệ. **Clustering** được cân nhắc theo các cột lọc có tính chọn lọc và thứ tự ưu tiên trong workload. Mức hiệu quả phải được **đo** bằng truy vấn thực tế, bytes processed, slot-ms, độ trễ và chi phí làm mới dữ liệu.

Kết hợp điều đó với ingestion/CDC có version, incremental đúng khi late data đến, mart rebuild theo ngày bị ảnh hưởng, IAM, CI/CD và quan sát DataOps giúp nhóm `DATA_ENGINEERING` cung cấp dữ liệu warehouse/lakehouse vừa tin cậy vừa có chi phí truy vấn được kiểm soát.





