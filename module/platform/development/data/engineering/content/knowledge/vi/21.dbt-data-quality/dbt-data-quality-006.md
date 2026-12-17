# Liên kết sản phẩm tiêu thụ với model bằng metadata phù hợp

## 1. Chất lượng dữ liệu cần được nhìn tới nơi sử dụng

Khi một model lỗi, nhóm dữ liệu thường biết tên bảng và câu SQL bị lỗi trước khi biết người dùng nào đang chịu ảnh hưởng. Nếu lineage dừng ở mart, người vận hành có thể không biết bảng đó phục vụ dashboard bán hàng, một notebook nghiên cứu hay một ứng dụng đang chạy.

Metadata về sản phẩm tiêu thụ bổ sung phần cuối của đường đi:

```text
Nguồn → model biến đổi → đầu ra dữ liệu → sản phẩm sử dụng
```

Liên kết này giúp trả lời những câu hỏi thực tế:

- Nếu thay một cột hoặc một quy tắc, sản phẩm nào cần được kiểm tra?
- Khi data test thất bại, ai chịu trách nhiệm về sản phẩm bị tác động?
- Muốn xây và kiểm tra dữ liệu phục vụ một dashboard, cần những model nào?
- Một dashboard được mô tả là cập nhật hằng ngày có thực sự đã refresh bản dữ liệu được chấp nhận chưa?

Trong dbt, **exposure** là tài nguyên metadata mô tả một cách sử dụng downstream như dashboard, notebook, ứng dụng hoặc pipeline phân tích. Exposure có thể nối sản phẩm vào DAG và hỗ trợ chọn các tài nguyên nuôi sản phẩm. [Hướng dẫn exposures của dbt](https://docs.getdbt.com/docs/build/exposures).

Bài học tập trung vào exposure khai báo bằng YAML, kết hợp mô tả model/cột và metadata tùy chỉnh có quy ước. Ví dụ tự chứa dùng dữ liệu đơn hàng tổng hợp; không cần dữ liệu từ bài học khác.

Sau bài này, người học cần khai báo được sản phẩm tiêu thụ với dependency đúng, chọn metadata phù hợp thay vì nhét mọi thứ vào một trường, kiểm tra lineage với cấu hình sản phẩm thực tế và diễn giải chất lượng theo đúng phạm vi bằng chứng.

## 2. Phân biệt các loại thông tin trước khi viết YAML

### 2.1. Sản phẩm, model và chỉ tiêu không phải cùng một đối tượng

| Đối tượng | Ví dụ | Câu hỏi nó trả lời |
|---|---|---|
| Model | `mart_daily_sales` | Dữ liệu được tạo ở grain nào và bằng logic nào? |
| Chỉ tiêu | Số tiền của đơn paid | Giá trị đo có ý nghĩa gì, lọc theo quy tắc nào? |
| Sản phẩm tiêu thụ | Dashboard theo dõi bán hàng | Ai dùng dữ liệu, dùng ở đâu và nhằm mục đích gì? |
| Exposure | `sales_daily_dashboard` | Sản phẩm khai báo phụ thuộc những tài nguyên dbt nào? |
| Bằng chứng runtime | Kết quả job, test, refresh | Những gì thực sự đã xảy ra ở lần chạy cụ thể? |

Một exposure không tự định nghĩa một metric chuẩn hóa. Viết “doanh số” trong description không làm mọi biểu đồ dùng cùng phép tính. Cần mô tả phép tính tại model/metric phù hợp và đối chiếu cấu hình của công cụ tiêu thụ.

Một model cũng có thể phục vụ nhiều sản phẩm; một sản phẩm có thể đọc nhiều model.

### 2.2. Metadata khai báo khác bằng chứng quan sát

Ví dụ metadata ghi:

```text
Dashboard cần dữ liệu ngày D-1 trước 08:00 theo Asia/Ho_Chi_Minh.
```

Đây là yêu cầu hoặc cam kết cần được kiểm chứng. Nó không chứng minh hôm nay nguồn đã tải đủ, model đã build đúng và dashboard đã refresh.

Nên phân biệt ba lớp:

1. **Khai báo:** dependency, owner, ngữ nghĩa và mục tiêu cập nhật.
2. **Quan sát:** cấu hình dataset/query, log truy vấn, lineage từ tích hợp, trạng thái refresh.
3. **Kết quả kiểm chứng:** dữ liệu đạt kiểm tra, cutoff/generation nào đã công bố và sản phẩm đang đọc bản nào.

Chỉ khi các lớp khớp nhau mới có thể đánh giá một sản phẩm cụ thể đã sẵn sàng theo yêu cầu.

### 2.3. Các trường có vai trò khác nhau

| Trường/cơ chế | Vai trò | Không nên dùng thay cho |
|---|---|---|
| `description` | Diễn giải mục đích, phạm vi, giới hạn | Một schema máy đọc được cho mọi chính sách |
| `depends_on` của exposure | Khai báo các đầu vào của sản phẩm | Một URL hoặc tag chứa tên model |
| `owner` | Người/nhóm liên hệ của exposure | Quyền user hoặc cơ chế gửi cảnh báo tự động |
| `url` | Liên kết đến tài sản bên ngoài | Khai báo dependency |
| `maturity` | Mức ổn định/tin cậy được đánh giá cho sản phẩm | Kết quả test hiện tại hoặc mức độ khẩn cấp |
| `tags` | Nhóm nhãn dùng phân loại/chọn | Ownership, grants hoặc quan hệ dữ liệu |
| `meta` | Thông tin bổ sung theo quy ước của nhóm | Tính năng vận hành tự kích hoạt |
| Data tests | Kiểm tra giả định về dữ liệu | Bằng chứng sản phẩm BI đã refresh |
| Runtime refresh record | Trạng thái cập nhật của công cụ tiêu thụ | Chứng minh mọi phép tính BI đều đúng |

Nếu đặt một tên model trong `meta`, dbt không tự coi chuỗi đó là một cạnh. Nếu đặt `ready_by_local: '08:00'` vào metadata tùy chỉnh, không có nghĩa dbt tự tạo một lịch hoặc một cảnh báo lúc 08:00.

## 3. Fixture tự chứa: sáu model và ba sản phẩm

### 3.1. Dữ liệu nguồn

Nguồn logic `shop.orders` có grain một dòng/đơn:

| order_id | customer_id | order_date | order_status | amount_vnd |
|---|---|---|---|---:|
| O1 | C1 | 2026-08-10 | paid | 120000 |
| O2 | C1 | 2026-08-10 | cancelled | 50000 |
| O3 | C2 | 2026-08-10 | paid | 80000 |
| O4 | C3 | 2026-08-11 | paid | 50000 |

Nguồn logic `shop.customers` có grain một dòng/khách:

| customer_id | customer_name | region |
|---|---|---|
| C1 | An | north |
| C2 | Bình | south |
| C3 | Chi | north |
| C4 | Dũng | south |

Các dữ kiện của fixture:

- Khóa đơn/khách không null và duy nhất.
- Mọi đơn có customer_id tồn tại trong nguồn khách hàng.
- Tiền là số nguyên theo **đồng Việt Nam**; không phải nghìn đồng.
- Chỉ đơn paid được tính vào chỉ tiêu của bài.
- Không xét thuế, tỷ giá hoặc hoàn tiền.
- Ngày nghiệp vụ đã được nguồn định nghĩa; không chuyển múi giờ trong SQL mẫu.
- Tập nguồn được giữ cố định trong lúc đối chiếu.

Tổng tiền của bốn đơn là **300000 đồng**. Ba đơn paid có tổng **250000 đồng**. Đây là chỉ tiêu minh họa của bài, không phải một định nghĩa doanh thu kế toán.

### 3.2. Các model đã được thiết kế

| Mã | Model | Grain | Cha trực tiếp |
|---|---|---|---|
| A | `stg_orders` | Một dòng/đơn | `source:shop.orders` |
| B | `stg_customers` | Một dòng/khách | `source:shop.customers` |
| C | `fct_paid_orders` | Một dòng/đơn paid | A |
| D | `dim_customers` | Một dòng/khách hiện tại | B |
| E | `mart_daily_sales` | Một dòng/ngày có đơn paid | C |
| F | `mart_customer_sales` | Một dòng/khách có đơn paid | C |

F không có khách chưa mua vì nó là phép tổng hợp từ fact paid. D có đủ bốn khách. Sản phẩm muốn giữ khách chưa mua phải chọn đúng cách join D với F.

### 3.3. Ba sản phẩm tiêu thụ

| Mã | Exposure | Tài sản ngoài dbt | Đầu vào trực tiếp thực sự |
|---|---|---|---|
| X | `sales_daily_dashboard` | Dashboard tổng theo ngày | E |
| Y | `customer_value_dashboard` | Dashboard theo khách/vùng | F và D |
| Z | `paid_orders_notebook` | Notebook khám phá đơn paid | C và D |

Trong Y, dataset BI lấy D làm bên trái rồi left join F theo customer_id. Điều đó giữ C4 với số đơn và số tiền bằng 0. Y dùng region từ D để nhóm theo vùng.

Z đọc chi tiết đơn paid và thuộc tính khách, chưa phải một báo cáo được công bố chính thức. Nó vẫn cần metadata để không biến thành một consumer vô hình.

Các URL/email xuất hiện trong ví dụ dùng miền `example.invalid`, chỉ là giá trị giả để học cú pháp. Không cần mở hoặc gửi thông báo tới những địa chỉ đó.

### 3.4. Đồ thị đầy đủ

```mermaid
flowchart LR
    SO["source: shop.orders"] --> A["A: stg_orders"]
    SC["source: shop.customers"] --> B["B: stg_customers"]
    A --> C["C: fct_paid_orders"]
    B --> D["D: dim_customers"]
    C --> E["E: mart_daily_sales"]
    C --> F["F: mart_customer_sales"]
    E --> X["X: sales_daily_dashboard"]
    F --> Y["Y: customer_value_dashboard"]
    D --> Y
    C --> Z["Z: paid_orders_notebook"]
    D --> Z
```

Chỉ tính fixture gồm 2 source, 6 model và 3 exposure: có **11 nút, 11 cạnh**. Nếu chỉ xét model-to-model, có 6 model và 4 cạnh. Không cộng các test vào những con số này.

Điểm cần lưu ý: X không đọc D. Thay đổi riêng thuộc tính region/customer_name có thể ảnh hưởng Y và Z, nhưng không làm X trở thành downstream của D trong đồ thị đã nêu.

## 4. SQL tối thiểu để hiểu ngữ nghĩa của các dependency

Ví dụ dùng PostgreSQL. Profile, adapter, quyền và bảng nguồn được giả định đã được chuẩn bị trong môi trường học tập. Mã dưới đây giúp người học tự đối chiếu; bài không khẳng định đã chạy trên một warehouse thật.

### 4.1. Khai báo hai source

`models/staging/_shop__sources.yml`:

```yaml
version: 2

sources:
  - name: shop
    schema: landing_shop
    tables:
      - name: orders
      - name: customers
```

### 4.2. Staging giữ đúng grain nguồn

`stg_orders.sql`:

```sql
{{ config(materialized='view') }}

select
    cast(order_id as text) as order_id,
    cast(customer_id as text) as customer_id,
    cast(order_date as date) as order_date,
    lower(trim(order_status)) as order_status,
    cast(amount_vnd as bigint) as amount_vnd
from {{ source('shop', 'orders') }}
```

`stg_customers.sql`:

```sql
{{ config(materialized='view') }}

select
    cast(customer_id as text) as customer_id,
    trim(customer_name) as customer_name,
    lower(trim(region)) as region
from {{ source('shop', 'customers') }}
```

### 4.3. Hai giao diện lõi

`fct_paid_orders.sql`:

```sql
{{ config(materialized='table') }}

select
    order_id,
    customer_id,
    order_date,
    amount_vnd
from {{ ref('stg_orders') }}
where order_status = 'paid'
```

`dim_customers.sql`:

```sql
{{ config(materialized='table') }}

select
    customer_id,
    customer_name,
    region
from {{ ref('stg_customers') }}
```

C có ba dòng O1/O3/O4. D có bốn dòng C1–C4. Không dùng tên “paid” để che một quy tắc rộng hơn; khi quy tắc thay đổi cần cập nhật mô tả và người tiêu thụ liên quan.

### 4.4. Hai mart phục vụ sản phẩm khác nhau

`mart_daily_sales.sql`:

```sql
{{ config(materialized='table') }}

select
    order_date,
    count(*) as paid_order_count,
    sum(amount_vnd) as paid_amount_vnd
from {{ ref('fct_paid_orders') }}
group by order_date
```

`mart_customer_sales.sql`:

```sql
{{ config(materialized='table') }}

select
    customer_id,
    count(*) as paid_order_count,
    sum(amount_vnd) as paid_amount_vnd
from {{ ref('fct_paid_orders') }}
group by customer_id
```

Kết quả E:

| order_date | paid_order_count | paid_amount_vnd |
|---|---:|---:|
| 2026-08-10 | 2 | 200000 |
| 2026-08-11 | 1 | 50000 |

Kết quả F:

| customer_id | paid_order_count | paid_amount_vnd |
|---|---:|---:|
| C1 | 1 | 120000 |
| C2 | 1 | 80000 |
| C3 | 1 | 50000 |

Cùng tổng tiền không đồng nghĩa hai bảng thay thế nhau. E không có customer_id/region, F không có ngày. Nếu dashboard đổi từ E sang F nhưng vẫn được mô tả như có grain ngày, metadata và sản phẩm đã lệch nhau.

### 4.5. Phép join ở sản phẩm cũng cần được ghi rõ

SQL tương đương dataset của Y khi đã giải tên relation:

```sql
select
    d.customer_id,
    d.customer_name,
    d.region,
    coalesce(f.paid_order_count, 0) as paid_order_count,
    coalesce(f.paid_amount_vnd, 0) as paid_amount_vnd
from dim_customers as d
left join mart_customer_sales as f
    on d.customer_id = f.customer_id
```

Đây là minh họa logic BI, không phải một model dbt mới trong fixture và không thêm node vào DAG.

Y phải thấy bốn khách, tổng số đơn paid 3 và tổng tiền 250000 đồng. Theo vùng: north là 170000 đồng, south là 80000 đồng. C4 có 0; nó không làm tăng số đơn paid.

Nếu công cụ BI đổi thành inner join, C4 biến mất dù mọi model dbt vẫn đúng và exposure vẫn parse được. Vì vậy cần đối chiếu cả cấu hình tiêu thụ.

## 5. Khai báo exposure bằng các thuộc tính đúng vai trò

### 5.1. Phiên bản và nơi đặt cấu hình

Ví dụ dưới đây dùng cú pháp cấu hình `tags`/`meta` dưới `config` như tài liệu dbt từ v1.10. Nếu dự án đang dùng phiên bản trước, cần đối chiếu tài liệu của đúng phiên bản thay vì trộn hai cách đặt trường.

Exposures được khai báo trong YAML dưới `models/` hoặc model-paths tương ứng. Chúng là metadata của sản phẩm downstream; không phải file SQL tạo một bảng dashboard. Các thuộc tính exposure có quy tắc riêng, nên không đưa toàn bộ định nghĩa vào `config()` của một model. [Tài liệu exposure properties](https://docs.getdbt.com/reference/exposure-properties).

Một file gợi ý là `models/products/_consumer_exposures.yml`.

### 5.2. Ba exposure của fixture

```yaml
version: 2

exposures:
  - name: sales_daily_dashboard
    label: Theo dõi bán hàng theo ngày
    type: dashboard
    maturity: high
    url: https://bi.example.invalid/dashboards/sales-daily
    description: >
      Theo dõi số đơn paid và số tiền paid theo ngày nghiệp vụ.
      Chỉ tiêu dùng đồng Việt Nam, không phải nghìn đồng.
      Dữ liệu không bao gồm thuế hoặc hoàn tiền.
      Dashboard đọc trực tiếp mart_daily_sales.
    depends_on:
      - ref('mart_daily_sales')
    owner:
      name: Nhóm phân tích bán hàng
      email: sales-analytics@example.invalid
    config:
      tags: ['consumer_product', 'sales_reporting']
      meta:
        data_product:
          metadata_schema_version: 1
          product_id: sales.daily
          external_system: bi_demo
          external_asset_id: sales-daily
          lifecycle: active
          criticality: high
          refresh:
            mode: extract
            timezone: Asia/Ho_Chi_Minh
            ready_by_local: '08:00'
            required_period: previous_business_day
          support:
            team_id: sales_analytics
            runbook_id: sales_daily_refresh
          dependency_evidence:
            method: reviewed_dataset_configuration
            checked_at: '2026-08-12'

  - name: customer_value_dashboard
    label: Giá trị khách hàng theo vùng hiện tại
    type: dashboard
    maturity: medium
    url: https://bi.example.invalid/dashboards/customer-value
    description: >
      Dataset lấy dim_customers làm bên trái và left join
      mart_customer_sales bằng customer_id. Giữ khách chưa có đơn
      với số đơn và số tiền paid bằng 0. Region là thuộc tính hiện tại.
      Không dùng đầu ra này để suy ra vùng lịch sử tại ngày đặt đơn.
    depends_on:
      - ref('mart_customer_sales')
      - ref('dim_customers')
    owner:
      name: Nhóm phân tích khách hàng
      email: customer-analytics@example.invalid
    config:
      tags: ['consumer_product', 'customer_reporting']
      meta:
        data_product:
          metadata_schema_version: 1
          product_id: customers.value
          external_system: bi_demo
          external_asset_id: customer-value
          lifecycle: active
          criticality: high
          refresh:
            mode: extract
            timezone: Asia/Ho_Chi_Minh
            ready_by_local: '08:30'
            required_period: previous_business_day
          support:
            team_id: customer_analytics
            runbook_id: customer_value_refresh
          dependency_evidence:
            method: reviewed_dataset_configuration
            checked_at: '2026-08-12'

  - name: paid_orders_notebook
    label: Khám phá chi tiết đơn paid
    type: notebook
    maturity: low
    url: https://notebooks.example.invalid/paid-orders
    description: >
      Notebook khám phá chi tiết đơn paid kết hợp thuộc tính khách hiện tại.
      Đọc fct_paid_orders và dim_customers. Đây là sản phẩm thử nghiệm,
      chưa phải báo cáo chính thức có lịch refresh cam kết.
    depends_on:
      - ref('fct_paid_orders')
      - ref('dim_customers')
    owner:
      name: Nhóm nghiên cứu khách hàng
      email: customer-research@example.invalid
    config:
      tags: ['consumer_product', 'exploration']
      meta:
        data_product:
          metadata_schema_version: 1
          product_id: research.paid_orders
          external_system: notebook_demo
          external_asset_id: paid-orders
          lifecycle: experimental
          criticality: medium
          refresh:
            mode: on_demand
          support:
            team_id: customer_research
          dependency_evidence:
            method: reviewed_notebook_queries
            checked_at: '2026-08-12'
```

Tất cả ngày/URL/email trong YAML là dữ kiện của tình huống giả định. `checked_at` chỉ nói lần đối chiếu trong fixture; nó không được xem là ngày xác nhận cho một tài sản thật.

### 5.3. Những trường nào do dbt hiểu, trường nào do nhóm tự định nghĩa?

Các trường chuẩn trong ví dụ gồm name, label, type, maturity, url, description, depends_on và owner, cùng cấu hình tags/meta theo phiên bản.

Bên dưới `meta.data_product`, toàn bộ các khóa như product_id, criticality, refresh, support và dependency_evidence là **quy ước của ví dụ**. dbt lưu metadata tùy chỉnh nhưng không tự triển khai ý nghĩa của những khóa này.

`meta` phù hợp để gắn thông tin bổ sung có cấu trúc và đưa nó theo metadata/artifact. Muốn kiểm tra hay sử dụng các khóa tùy chỉnh phải có quy tắc hoặc công cụ của nhóm đọc chúng. [Tài liệu meta](https://docs.getdbt.com/reference/resource-configs/meta).

Ví dụ:

- `ready_by_local: '08:00'` không tự tạo lịch refresh.
- `criticality: high` không tự tạo cảnh báo khẩn cấp.
- `runbook_id` không tự mở hoặc thực thi runbook.
- `checked_at` không tự chạy lại việc đối chiếu dependency vào ngày hôm sau.
- `lifecycle: experimental` không tự giới hạn quyền truy cập.

Dùng namespace data_product và metadata_schema_version giúp người viết phân biệt hợp đồng metadata của nhóm với thuộc tính chuẩn của dbt. Khi đổi cấu trúc, cần migration/đọc tương thích cho các công cụ đang sử dụng nó.

### 5.4. Name, label và ID của tài sản ngoài dbt

`name` là định danh kỹ thuật dùng trong selector và DAG. Giữ nó ổn định khi chỉ đổi tên hiển thị của dashboard.

`label` dành cho tên dễ đọc, có thể thay theo ngôn ngữ hoặc nhu cầu trình bày. `external_asset_id` gắn với tài sản của hệ thống BI/notebook; URL có thể đổi khi công cụ di chuyển.

`product_id` là mã sản phẩm ổn định theo quy ước của nhóm. Nó không bắt buộc trùng tên dashboard, tên model hoặc ID của công cụ hiện tại.

Nên có cách xác định cặp môi trường/hệ thống/tài sản khi dev và prod có nhiều bản sao. Không tạo hai sản phẩm khác nhau chỉ vì cùng dashboard có URL dev/prod; cũng không gộp các tài sản có phạm vi/người sở hữu khác nhau chỉ vì nhãn hiển thị giống nhau.

Fixture chỉ mô tả một môi trường tiêu thụ. Khi mở rộng, quy ước môi trường phải rõ và không để một exposure dev dẫn nhầm người dùng đến tài sản production hoặc ngược lại.

## 6. Khai báo dependency trực tiếp, không liệt kê tùy ý

### 6.1. Liệt kê nơi sản phẩm thật sự đọc

X đọc E, nên depends_on chỉ khai báo E. A và C được tìm theo lineage của E.

Y đọc F và D, nên khai báo cả hai. Không chỉ ghi F vì dashboard có số tiền; region và danh sách khách chưa mua đến từ D.

Z đọc C và D trực tiếp. Nó không cần được khai báo phụ thuộc F nếu không dùng F.

Có thể đọc bảng đối chiếu:

| Exposure | Depends_on trực tiếp | Upstream bắc cầu do DAG cung cấp |
|---|---|---|
| X | E | C, A, source orders |
| Y | F, D | C, A, B và hai source |
| Z | C, D | A, B và hai source |

Đừng liệt kê mọi model của project vào mỗi exposure “cho chắc”. Cách đó làm phạm vi tác động và lựa chọn upstream phình ra, khó biết một sản phẩm thực sự cần gì.

Ngược lại, chỉ liệt kê một model chính rồi bỏ đầu vào phụ sẽ làm phạm vi tác động bị thiếu.

### 6.2. ref trong YAML không dùng cặp dấu Jinja của SQL

Trong depends_on:

```yaml
depends_on:
  - ref('mart_customer_sales')
  - ref('dim_customers')
```

Không viết tên schema vật lý như một chuỗi rồi mong dbt suy nó là model. Không chèn dấu `{{ }}` chỉ vì đó là cách viết trong một file SQL.

Nếu model có alias vật lý khác tên tài nguyên, ref vẫn dùng tên model đúng. Nếu model được quản lý phiên bản, có thể cần tham chiếu một phiên bản được định nghĩa trong dự án để giữ tương thích. Cần đối chiếu khả năng của phiên bản dbt và xác nhận công cụ BI thực sự đọc đúng relation phiên bản đó.

Một exposure trỏ v1 nhưng BI đọc v2 vẫn là metadata sai, dù cả hai model đều hợp lệ.

### 6.3. Source trực tiếp chỉ khi sản phẩm thực sự đọc source

Exposures có thể mô tả dependency tới source được hỗ trợ trong cấu trúc tương ứng. Tuy nhiên không khai báo source chỉ để né việc liên kết model đang dùng.

Nếu một dashboard thực sự truy vấn raw nguồn ngoài lớp chuẩn hóa, ghi nhận đúng đường đọc đó và đánh giá ý nghĩa chất lượng/quyền. Việc thêm source vào exposure không tự đưa dữ liệu raw qua các kiểm tra của model.

Với đầu vào ngoài phạm vi dbt, có thể cần một source khai báo phù hợp hoặc một catalog/lineage bên ngoài. Không tạo model giả không thực thi chỉ để hình vẽ có một node đẹp.

### 6.4. Metadata ở mức model không tự là lineage theo cột

Exposure Y phụ thuộc D cho region nhưng không nhất thiết dùng mọi cột của D. Cạnh ở mức tài nguyên mô tả model được sử dụng, không tự khẳng định cột nào tạo từng visual.

Có thể ghi các cột quan trọng trong hợp đồng bổ sung, ví dụ:

```yaml
config:
  meta:
    data_product:
      consumed_fields:
        dim_customers:
          - customer_id
          - region
        mart_customer_sales:
          - customer_id
          - paid_order_count
          - paid_amount_vnd
```

Đây là metadata tùy chỉnh bổ sung của Y. Các chuỗi dưới consumed_fields không thay depends_on và không tự tạo một cơ chế kiểm tra cột. Muốn dùng để chặn đổi schema phải có một bước kiểm chứng phù hợp.

Nếu công cụ tích hợp hỗ trợ lineage theo cột, đối chiếu kết quả đó với cấu hình BI thực tế và phạm vi hỗ trợ. Không coi một danh sách viết tay là bằng chứng quan sát chính xác mọi phép tính.

### 6.5. Exposure không phải SQL comment depends_on của model

YAML `depends_on` dưới exposure mô tả đầu vào của sản phẩm tiêu thụ. SQL comment `-- depends_on: ...` ở model dùng để giúp dbt nhận diện một phụ thuộc của model trong các trường hợp cần khai báo rõ.

Hai nơi cùng có chữ depends_on nhưng mục đích và vị trí khác nhau. Không thêm một SQL comment vào một file bất kỳ để tạo sản phẩm dashboard trong catalog.

## 7. Owner, maturity và mức độ quan trọng

### 7.1. Owner của sản phẩm khác người duy trì model

X có thể thuộc nhóm phân tích bán hàng, còn C/E do nhóm data engineering vận hành. Khi có sự cố:

- Model owner kiểm tra ingestion, SQL, dữ liệu và job.
- Product owner đánh giá ảnh hưởng tới người dùng, logic BI, refresh và cách hiển thị.
- Người sở hữu chỉ tiêu xác nhận nghĩa nghiệp vụ khi cần.

Một exposure có owner không tự phân công mọi trách nhiệm trong tổ chức. Cần quy ước liên lạc và người thay thế rõ, ưu tiên nhóm bền vững thay vì một tên cá nhân đã không còn phụ trách.

Owner không nhận email tự động chỉ vì địa chỉ xuất hiện trong YAML. Muốn gửi thông báo phải có cấu hình/điều phối riêng.

### 7.2. Maturity không phải trạng thái khỏe hiện tại

Trong fixture:

- X maturity high vì dashboard đã ổn định theo đánh giá giả định.
- Y maturity medium vì logic/dataset còn đang được hoàn thiện.
- Z maturity low vì là notebook thử nghiệm.

Một X có maturity high vẫn có thể bị dữ liệu cũ hôm nay. Một Z maturity low vẫn có thể đọc dữ liệu đúng trong một lần chạy.

Criticality dưới meta được dùng riêng để mô tả mức ảnh hưởng theo quy ước nhóm. Y có thể maturity medium nhưng criticality high. Không ép maturity dùng để biểu diễn mọi mức ưu tiên sự cố.

### 7.3. Tài liệu có owner nhưng owner phải còn hiệu lực

Các trường cần được định kỳ đối chiếu:

- Nhóm còn tồn tại và nhận trách nhiệm không?
- Địa chỉ liên hệ còn dùng được không?
- URL còn trỏ đúng tài sản không?
- Tài sản đã đổi trạng thái active/experimental/retired chưa?
- Có người tiêu thụ mới chưa được ghi nhận không?
- Thời điểm/evidence đối chiếu dependency đã quá cũ so với thay đổi sản phẩm chưa?

Không cần gửi thử một email để xác minh trong bài học. Trong hệ thống thật, việc xác nhận trách nhiệm phải theo quy trình liên lạc đã được nhóm cho phép.

## 8. Chọn phạm vi theo exposure

### 8.1. Xem tập model nuôi một sản phẩm

```bash
dbt ls --resource-type model --select "+exposure:sales_daily_dashboard" --output name
dbt ls --resource-type model --select "+exposure:customer_value_dashboard" --output name
dbt ls --resource-type model --select "+exposure:paid_orders_notebook" --output name
```

Trong fixture, kết quả theo tập là:

| Exposure | Model được chọn |
|---|---|
| X | A, C, E |
| Y | A, B, C, D, F |
| Z | A, B, C, D |

Bảng chỉ đếm model vì có bộ lọc resource type. Source/test/exposure không được tính vào số dòng model này.

Phương thức exposure kết hợp toán tử upstream giúp chọn tài nguyên phục vụ sản phẩm. [Tài liệu selector exposure](https://docs.getdbt.com/reference/node-selection/methods#exposure).

Dấu cộng ở trước có ý nghĩa rõ: đi lên phía đầu vào của exposure. Không thêm dấu cộng phía sau với kỳ vọng tự chạy refresh dashboard.

### 8.2. Build hoặc test upstream không thực thi sản phẩm bên ngoài

```bash
dbt build --select "+exposure:sales_daily_dashboard"
dbt test --select "+exposure:customer_value_dashboard"
```

Lệnh đầu có thể xây/kiểm tra các tài nguyên được build hỗ trợ trong phạm vi chọn. Lệnh sau chạy các tests được chọn theo cơ chế selection.

Chúng không tự:

- Gọi API refresh của công cụ BI.
- Mở dashboard để xác nhận visual.
- Chạy notebook Z.
- Cập nhật cache của ứng dụng.
- Kiểm tra quyền user BI.
- Chứng minh extract đang đọc đúng generation.

Exposure là tài nguyên khai báo để tổ chức lineage và chọn upstream. Việc thực thi consumer cần cơ chế riêng hoặc tích hợp được cấu hình thực tế.

### 8.3. Tìm các sản phẩm bị tác động bởi một model

```bash
dbt ls --resource-type exposure --select "fct_paid_orders+" --output name
dbt ls --resource-type exposure --select "dim_customers+" --output name
```

Kết quả:

- Từ C: X, Y và Z.
- Từ D: Y và Z.

Nếu C đổi quy tắc paid, cả ba sản phẩm cần được xem xét. Nếu D chỉ đổi region, X không có đường dependency từ D trong fixture.

Các tập này chỉ đúng khi dependency sản phẩm đã khai báo đầy đủ. Một dashboard chưa có exposure sẽ không tự xuất hiện trong kết quả chỉ vì con người biết nó tồn tại.

### 8.4. Selection không xác nhận dữ liệu hoặc tài sản đang tồn tại

`dbt ls` dùng metadata dự án và cấu hình target để liệt kê; nó không truy vấn warehouse hoặc hệ thống BI để xác minh tài sản/refresh. [Tài liệu lệnh ls](https://docs.getdbt.com/reference/commands/list).

Một tên exposure được tìm thấy không chứng minh URL truy cập được, owner còn đúng hoặc BI đã đổi dataset theo YAML. Cần các bước đối chiếu bên ngoài phù hợp.

Không dùng một danh sách đẹp làm bằng chứng duy nhất để xóa model hoặc đổi cột đang được phục vụ.

## 9. Metadata giúp định hướng kiểm tra chất lượng

### 9.1. Bắt đầu từ cách sản phẩm sử dụng dữ liệu

Với X:

- Grain E phải là một dòng/ngày.
- Không có order_date null.
- paid_order_count và paid_amount_vnd hợp lệ.
- Tổng E khớp fact C trong cùng phạm vi.
- Khoảng ngày nguồn phải đáp ứng kỳ báo cáo.

Với Y:

- D/F không trùng customer_id.
- Join giữ đúng bốn khách của fixture.
- Cờ/quy tắc zero cho khách chưa mua phải được giữ.
- Region là thuộc tính hiện tại.
- Tổng tiền sau join không bị nhân.

Với Z:

- C có khóa đơn đúng.
- D có khóa khách đúng.
- Notebook không tự thêm một bộ lọc/aggregate khác mà vẫn dùng nhãn cũ.
- Kết quả khám phá được phân biệt với báo cáo chính thức.

Không cần gắn trực tiếp mọi test vào exposure để có ý nghĩa kiểm tra. Đặt test lên model/nguồn đúng nơi giả định cần được giữ, rồi dùng lineage để biết sản phẩm nào phụ thuộc vào giả định đó.

### 9.2. Tests dữ liệu vẫn được khai báo trên tài nguyên phù hợp

Ví dụ properties cho model:

```yaml
version: 2

models:
  - name: fct_paid_orders
    description: Một dòng cho mỗi đơn paid; số tiền theo đồng Việt Nam.
    columns:
      - name: order_id
        data_tests:
          - not_null
          - unique
      - name: customer_id
        data_tests:
          - not_null
      - name: amount_vnd
        data_tests:
          - not_null

  - name: dim_customers
    description: Một dòng cho mỗi khách hiện tại, gồm khách chưa có đơn.
    columns:
      - name: customer_id
        data_tests:
          - not_null
          - unique

  - name: mart_daily_sales
    description: Một dòng cho mỗi ngày có đơn paid trong phạm vi nguồn.
    columns:
      - name: order_date
        data_tests:
          - not_null
          - unique

  - name: mart_customer_sales
    description: Một dòng cho mỗi khách có ít nhất một đơn paid.
    columns:
      - name: customer_id
        data_tests:
          - not_null
          - unique
```

Các kiểm tra trên không chứng minh bảng rỗng là đủ dữ liệu hoặc mọi số tiền đã đúng nghiệp vụ. Thêm kiểm tra miền/đối chiếu phù hợp với yêu cầu.

Data tests là các assertions trên dữ liệu, còn exposure mô tả sản phẩm downstream. [Hướng dẫn data tests](https://docs.getdbt.com/docs/build/data-tests).

### 9.3. Kiểm tra tổng ở đúng cutoff/phạm vi

Ví dụ truy vấn đối chiếu:

```sql
with fact_total as (
    select
        count(*) as paid_order_count,
        sum(amount_vnd) as paid_amount_vnd
    from {{ ref('fct_paid_orders') }}
),

daily_total as (
    select
        sum(paid_order_count) as paid_order_count,
        sum(paid_amount_vnd) as paid_amount_vnd
    from {{ ref('mart_daily_sales') }}
)

select
    f.paid_order_count as fact_count,
    d.paid_order_count as daily_count,
    f.paid_amount_vnd as fact_amount_vnd,
    d.paid_amount_vnd as daily_amount_vnd
from fact_total as f
cross join daily_total as d
```

Fixture cho 3/3 đơn và 250000/250000 đồng. Đây là phép đối chiếu trong nguồn cố định của bài.

Ở hệ thống đang thay đổi, hai bảng phải thuộc cùng cutoff hoặc bộ publication được so. Nếu fact mới hơn mart, khác biệt có thể do trạng thái cập nhật chứ không chỉ do công thức. Cần bằng chứng về lần chạy và thời điểm dữ liệu tương ứng.

Ngay cả khi tổng đúng, vẫn phải kiểm tra từng ngày/khách hoặc trường hợp đại diện. Hai sai lệch có thể bù nhau.

## 10. Đối chiếu metadata với sản phẩm thực tế

### 10.1. Không suy dependency chỉ từ tên dashboard

Dashboard tên “khách hàng” có thể đọc fact đơn hàng trực tiếp, một mart tổng hợp hoặc một dataset trung gian của BI. Tên không đủ để viết depends_on.

Một lần đối chiếu nên đi từ cấu hình thực tế:

1. Xác định ID tài sản và workspace/môi trường.
2. Xem dataset, query hoặc semantic model mà tài sản sử dụng.
3. Tìm database/catalog/schema và relation thực tế.
4. Ánh xạ relation đó về tài nguyên dbt và phiên bản tương ứng.
5. Ghi nhận các đầu vào ngoài dbt, các phép join và công thức quan trọng.
6. So với exposure đang khai báo.
7. Lưu revision/tài sản/thời điểm và cách xác minh theo quy trình.

Với Y, cần nhìn được cả F lẫn D. Không chỉ đọc query của một biểu đồ tiền rồi bỏ dataset phục vụ bộ lọc vùng hoặc trang danh sách khách.

### 10.2. Consumer có nhiều tầng cần chọn một ranh giới hữu ích

Một dashboard có thể đọc dataset BI; dataset lại đọc một view warehouse; view đọc mart. Exposure liên kết sản phẩm với những tài nguyên dbt mà chuỗi tiêu thụ thực sự phụ thuộc.

Nếu view warehouse không nằm trong dbt hoặc semantic model BI có logic riêng, ghi rõ phạm vi đó và đối chiếu giao diện. Có thể dùng thêm catalog/lineage của hệ thống tiêu thụ để mô tả tầng ngoài.

Không vẽ một cạnh model-to-dashboard rồi coi mọi biến đổi ở giữa đã được dbt kiểm tra. Ví dụ một measure trong BI dùng SUM(amount)/1000 có thể đổi đơn vị hiển thị mà không đổi cột dbt.

### 10.3. Tích hợp tự động có ích nhưng cần biết phạm vi

Một số tích hợp dbt có thể tạo downstream exposures tự động. Khả năng này phụ thuộc hệ thống BI, quyền, cấu hình và dịch vụ/phiên bản; không giả định mọi project local đều tự khám phá tài sản. [Mô tả exposures thủ công và tự động](https://docs.getdbt.com/docs/build/exposures).

Cần trả lời:

- Tích hợp quan sát những workspace/tài sản nào?
- Nó dựa trên cấu hình, lịch sử query hay thông tin nào?
- Khi nào metadata được cập nhật gần nhất?
- Custom SQL, dataset dùng chung, file export hoặc notebook có được bao phủ không?
- Tài sản bị xóa/đổi ID được xử lý thế nào?
- Exposure thủ công và tự động có đang mô tả trùng cùng sản phẩm không?

Một bảng kiểm kê nên phân biệt “không quan sát thấy” với “đã xác minh không phụ thuộc”. Một dashboard ít được mở có thể không có query trong khoảng log ngắn dù vẫn là consumer quan trọng.

### 10.4. Không trộn quyền xem metadata với quyền đọc dữ liệu

Việc một exposure xuất hiện trong docs không cấp cho user quyền xem dashboard hoặc SELECT bảng. Ngược lại, một user không có quyền xem catalog vẫn có thể đang dùng dữ liệu qua một ứng dụng đã được cấp riêng.

Các URL mô tả không được chứa access token, password, đường dẫn ký ngắn hạn hoặc thông tin nhạy cảm không cần thiết. Chỉ dùng địa chỉ tài sản ổn định; thông tin xác thực do hệ thống truy cập quản lý.

Kiểm soát quyền đối với docs/artifact cũng cần phù hợp vì tên tài sản, owner, cấu trúc dữ liệu và mục đích sử dụng có thể là thông tin nội bộ.

## 11. Từ model khỏe đến sản phẩm sẵn sàng

### 11.1. Chuỗi kiểm chứng nhiều bước

Với một dashboard dùng extract, đường cập nhật thường là:

```text
Ingestion hoàn tất phạm vi
→ model được xây
→ dữ liệu đạt kiểm tra/chấp nhận
→ bộ đầu ra được công bố
→ extract hoặc cache đọc đúng bộ đó
→ visual/công thức được kiểm tra
→ người dùng được thông báo trạng thái phù hợp
```

Nếu dùng live query, không có extract tương tự nhưng vẫn có thể có cache, quyền, bộ lọc và các phiên bản relation khác nhau. “Live” không tự chứng minh luôn đọc một bộ snapshot đồng nhất giữa mọi query.

Metadata exposure giúp biết sản phẩm cần chuỗi nào. Nó không tự tạo giao thức nguyên tử cho các bước đó.

### 11.2. Mốc nguồn, build và consumer khác nhau

| Mốc | Ý nghĩa | Không thể suy ra chỉ từ mốc đó |
|---|---|---|
| Thời điểm có bản ghi mới nhất | Có dữ liệu mang timestamp đó | Nguồn đã đủ toàn kỳ |
| Source cutoff hoàn tất | Nguồn đã công bố đủ phạm vi theo hợp đồng | Model đã xử lý hết phạm vi |
| Build completed | Các tài nguyên của lần chạy hoàn tất theo log | Dashboard đã đọc kết quả mới |
| Data tests pass | Các kiểm tra được chọn không tìm thấy vi phạm theo cấu hình | Mọi công thức BI đúng |
| Publication accepted | Bộ đầu ra được chấp nhận theo cơ chế nền tảng | Mọi extract đã chuyển sang bộ đó |
| Consumer refresh success | Công cụ báo một lần refresh thành công | Nó đọc đúng môi trường/generation hoặc giữ đúng grain |
| Visual validation | Một số trường hợp hiển thị đã được đối chiếu | Toàn bộ dữ liệu và mọi user filter đều đúng |

Đừng dùng max(order_date) làm bằng chứng completeness duy nhất. Một nguồn có một đơn của ngày 11 vẫn có thể thiếu nhiều đơn còn lại của ngày đó.

### 11.3. Tình huống runtime của fixture

Giả sử ngày kiểm tra là **12/08/2026**, múi giờ **Asia/Ho_Chi_Minh**. Hai dashboard cần dữ liệu đủ tới hết ngày nghiệp vụ **11/08/2026**:

- X phải sẵn sàng trước 08:00.
- Y phải sẵn sàng trước 08:30.

Nguồn và tập dữ liệu vẫn đúng bốn đơn/bốn khách đã cho. Giả định nền tảng của bài có một cơ chế ghi nhận bộ đầu ra đã chấp nhận mang nhãn **P28**; nó lưu liên hệ giữa cutoff nguồn, revision, model và kết quả kiểm tra. Nhãn này là cơ chế vận hành giả định của fixture, **không tự sinh do khai báo exposure**.

P27 là bộ đầu ra cũ chưa bao phủ phạm vi yêu cầu. Các công cụ tiêu thụ trong tình huống có bằng chứng đủ để nhận diện bộ chúng đã đọc. Nếu hệ thống thật không cung cấp bằng chứng tương đương, trạng thái phải ghi chưa xác minh, không đoán một generation.

Tại 07:45:

| Thành phần | Quan sát | Đánh giá |
|---|---|---|
| Warehouse | P28 đã được công bố sau build và kiểm tra lúc 07:10 | Đầu ra warehouse được chấp nhận trong fixture |
| X | Refresh lúc 07:30 báo success nhưng kết nối/extract vẫn đọc P27 | Chưa đáp ứng phạm vi dữ liệu mới |
| Y | Refresh lúc 07:35 đọc P28, nhưng dataset đổi sang inner join nên chỉ còn 3 khách | Độ mới đúng, hành vi sản phẩm sai yêu cầu giữ C4 |
| Z | Chưa chạy notebook trong ngày | Chưa có bằng chứng kết quả chạy hiện tại |

Không đánh dấu X sẵn sàng chỉ vì E đã pass test. Không đánh dấu Y đúng chỉ vì refresh đọc đúng P28. Không gọi Z lỗi dữ liệu chỉ vì notebook on-demand chưa được chạy.

### 11.4. Sửa và xác nhận lại ở đúng tầng

Trong fixture:

- X sửa cấu hình tiêu thụ và refresh lúc 07:50, xác nhận đọc P28, có hai ngày với 2/1 đơn và 200000/50000 đồng.
- Y khôi phục left join, refresh lúc 08:10, xác nhận đọc D/F thuộc bộ P28, giữ đủ C1–C4 và tổng 250000 đồng; north 170000, south 80000.
- Z vẫn giữ trạng thái “chưa chạy hiện tại” cho đến khi có kết quả on-demand.

Theo các dữ kiện này, X và Y được xác nhận trước hạn tương ứng. Cần lưu phạm vi kiểm tra, không chỉ sửa một trường checked_at trong YAML rồi coi công việc hoàn tất.

Nếu không thể xác nhận visual/filter, nói rõ phần nào đã kiểm tra và phần nào chưa. Một trạng thái sẵn sàng phải có quy tắc nhất quán với mục đích sản phẩm.

### 11.5. Ưu tiên sự cố dựa vào phạm vi thực tế

Nếu C sai quy tắc paid, X/Y/Z đều có đường ảnh hưởng. Người vận hành có thể dùng metadata để xác định đầu mối và các sản phẩm cần xem xét.

Nếu D có region sai, X không nằm downstream theo fixture; Y và Z cần kiểm tra. Nhưng phải nhớ dependency chưa khai báo có thể làm tập ảnh hưởng thực tế lớn hơn.

Mức maturity không quyết định duy nhất thứ tự xử lý. X/Y có deadline và criticality khác notebook thử nghiệm; cần cân nhắc người dùng, hậu quả và thời gian chấp nhận thực tế theo quy trình vận hành.

## 12. Kiểm tra metadata như một phần của dự án

### 12.1. Parse kiểm tra cấu trúc và tham chiếu, không kiểm tra hệ thống BI

```bash
dbt parse
```

Lệnh parse đọc và kiểm tra dự án, có thể giúp phát hiện YAML/Jinja hoặc tham chiếu chưa hợp lệ. Nó không kết nối warehouse để xác nhận dữ liệu và không đăng nhập công cụ BI để xem dashboard. [Tài liệu parse](https://docs.getdbt.com/reference/commands/parse).

Ví dụ một ref sai tên model cần được sửa trong YAML. Ngược lại, URL dashboard giả hoặc một owner đã đổi nhóm có thể vẫn là chuỗi hợp lệ về cú pháp; parse không chứng minh chúng đúng về vận hành.

Sau parse, dùng ls để đối chiếu các tập upstream/downstream đã tính. Nếu tập thiếu D cho Y, kiểm tra depends_on hoặc phần khai báo model trước khi tạo một job chỉ cho Y.

### 12.2. Manifest là giao diện để xem dbt đã hiểu metadata thế nào

Manifest có phần exposures cùng thông tin cha/con. Có thể xem dependency của một exposure và các trường metadata đã được giải theo cấu hình. Đọc theo schema artifact của đúng phiên bản dbt. [Tài liệu manifest](https://docs.getdbt.com/reference/artifacts/manifest-json).

Ví dụ rút gọn với project tên retail_products:

```json
{
  "exposures": {
    "exposure.retail_products.customer_value_dashboard": {
      "name": "customer_value_dashboard",
      "type": "dashboard",
      "depends_on": {
        "nodes": [
          "model.retail_products.mart_customer_sales",
          "model.retail_products.dim_customers"
        ]
      }
    }
  }
}
```

Đây là hình minh họa, không phải manifest đầy đủ. Không sửa artifact để thêm một cạnh thiếu. Sửa nguồn YAML/model rồi tạo lại artifact.

Gắn artifact với revision/target/lần chạy cụ thể. Manifest cũ không chứng minh exposure sau lần đổi dataset hôm nay đã được cập nhật.

### 12.3. Quy tắc kiểm tra metadata tùy chỉnh

dbt có thể chấp nhận một dictionary meta hợp lệ mà không hiểu chính sách của nhóm. Vì vậy cần kiểm tra riêng, ví dụ:

| Quy tắc của nhóm | Lỗi cần phát hiện |
|---|---|
| Mỗi product_id duy nhất trong phạm vi quản lý | Hai exposure khai cùng mã sản phẩm ngoài dự định |
| Mỗi exposure active có ít nhất một dependency hợp lệ | Sản phẩm không nối được vào dữ liệu |
| Owner có name hoặc email theo chuẩn nhóm | Không có đầu mối xử lý |
| external_system/external_asset_id đúng định dạng | Không đối chiếu được tài sản |
| metadata_schema_version được hỗ trợ | Công cụ đọc hiểu sai cấu trúc |
| ready_by_local cần timezone và required_period | Một mốc thời gian thiếu nghĩa |
| lifecycle/criticality thuộc bộ giá trị đã định nghĩa | Mỗi người viết một kiểu không thể tổng hợp |
| URL không chứa credential | Metadata làm lộ bí mật |
| Có bằng chứng dependency khi consumer đổi | Lineage khai báo bị cũ |

Những quy tắc này có thể được thực hiện bằng CI đọc artifact hoặc công cụ metadata của tổ chức. Chúng không phải các data tests SQL thông thường trên bảng đơn hàng.

Chỉ bật những quy tắc nhóm đã thống nhất. Không tạo hàng chục trường bắt buộc mà không ai dùng, khiến người viết điền giá trị giả để qua kiểm tra.

### 12.4. Tài liệu sinh ra cũng cần được cập nhật đúng cách

Với workflow CLI hỗ trợ, có thể tạo và xem docs bằng:

```bash
dbt docs generate
dbt docs serve
```

Cách tạo/hiển thị tài liệu khác nhau theo engine/phiên bản và môi trường hosted. Lệnh generate có thể compile hoặc lấy metadata theo cơ chế tương ứng; không mặc định đây là một thao tác offline không cần quyền. [Tài liệu lệnh docs](https://docs.getdbt.com/reference/commands/cmd-docs).

Kiểm tra trên giao diện docs/catalog:

- Exposure có tên/label đúng.
- Cạnh đi vào đúng model trực tiếp.
- Owner, mô tả và URL hiển thị phù hợp.
- Các cột model chứa grain/đơn vị/giới hạn cần thiết.
- Người đọc biết tài liệu thuộc môi trường/revision nào.

Không phát hành docs có URL token hóa hoặc thông tin nội bộ ngoài phạm vi người xem được phép.

## 13. Giữ liên kết chính xác trong vòng đời thay đổi

### 13.1. Một thay đổi model cần đánh giá consumer

Khi đổi E:

1. Xác định exposure downstream bằng DAG.
2. Xem các cột/ngữ nghĩa mà X sử dụng.
3. Đánh giá thay đổi tương thích hay phá vỡ.
4. Cập nhật model/description/tests và thông tin consumer cần thiết.
5. Đối chiếu dataset/visual của X trong vùng thử.
6. Chỉ xác nhận sau khi X thực sự dùng đầu ra mới phù hợp.

Nếu đổi grain E từ ngày sang ngày+region, một test unique order_date có thể không còn đúng. Dashboard vốn lấy một dòng/ngày có thể bị nhân hoặc tính lại sai. Cần thiết kế thay đổi hợp đồng, không chỉ sửa test để nó pass.

### 13.2. Một thay đổi sản phẩm cũng cần cập nhật exposure

Nếu Y bỏ D và chuyển sang một model mới đã chứa region, cần sửa depends_on theo cấu hình thực tế sau chuyển đổi.

Nếu chỉ đổi URL hoặc tên hiển thị, không cần tạo một exposure mới mất lịch sử liên hệ của sản phẩm. Giữ product ID ổn định và cập nhật các thuộc tính tương ứng.

Nếu Y thêm một trang dùng C trực tiếp, dependency của sản phẩm có thể cần thêm C, dù những trang cũ vẫn dùng F/D. Quy mô exposure nên phù hợp đơn vị người vận hành quản lý; không tự bỏ qua một trang “ít quan trọng”.

### 13.3. Sản phẩm ngừng dùng cần được ghi nhận

Một dashboard cũ có thể còn query qua một job extract dù không ai mở giao diện. Trước khi retire:

- Xác nhận người sở hữu và lịch chạy.
- Kiểm tra các tài sản/tác vụ còn dùng dataset.
- Dừng hoặc chuyển các consumer theo quy trình.
- Cập nhật trạng thái/định nghĩa exposure theo chính sách.
- Giữ bằng chứng cần cho audit hoặc hỗ trợ.

Tắt một exposure trong dbt không tự xóa dashboard hoặc dừng refresh bên BI. Xóa dashboard bên BI cũng không tự sửa YAML thủ công.

Đừng xóa model production chỉ vì một exposure được đánh dấu retired; còn consumer khác, query ngoài dbt hoặc export chưa được kiểm kê.

### 13.4. Tránh nhiều nguồn metadata mâu thuẫn

Nếu owner/criticality tồn tại ở YAML, catalog và hệ thống ticket, cần quy ước nguồn nào là chính và cách đồng bộ.

Ví dụ YAML quản lý product_id/dependency, catalog giữ trạng thái runtime, hệ thống hỗ trợ quản lý đội trực. Những hệ thống đó có thể bổ sung cho nhau nếu không cùng tự sửa một trường theo cách khác nhau.

Nếu tích hợp tự động ghi lineage nhưng YAML thủ công không được cập nhật, cần đối chiếu và xác định cách xử lý trùng/lệch. Không chọn nguồn nào “trông mới hơn” mà không biết phạm vi nó quan sát.

## 14. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách sửa |
|---|---|---|
| Chỉ gắn URL dashboard ở model | Không biểu diễn rõ sản phẩm và tập dependency | Tạo exposure phù hợp và giữ mô tả model riêng |
| Dùng tag tên dashboard thay dependency | Không có cạnh lineage cần thiết | Dùng depends_on/ref đúng |
| Ghi mọi model vào exposure | Phạm vi tác động và build phình ra | Khai báo đầu vào trực tiếp đã đối chiếu |
| Chỉ khai model có chỉ tiêu chính | Bỏ đầu vào cho filter/join/nhãn | Đối chiếu toàn dataset và trang liên quan |
| maturity high được xem như pass hôm nay | Bỏ qua dữ liệu cũ hoặc refresh sai | Dùng bằng chứng runtime/kiểm tra cụ thể |
| Metadata SLA được xem là một scheduler | Không có job hoặc cảnh báo thật | Nối quy ước với điều phối/quan sát được triển khai |
| dbt tests pass được xem là dashboard đúng | BI vẫn có cache, join hoặc công thức sai | Kiểm tra cả tầng tiêu thụ |
| Đổi alias nhưng không kiểm tra BI | Consumer có thể còn đọc tên cũ | Ánh xạ relation thực tế và kiểm tra phiên bản |
| Owner là một người đã nghỉ/đổi nhóm | Không có đầu mối sự cố | Rà soát ownership theo vòng đời |
| URL chứa token | Làm lộ credential qua repo/docs/artifact | Dùng liên kết ổn định và cơ chế đăng nhập riêng |
| Tắt exposure để xử lý refresh lỗi | Mất dấu consumer nhưng lỗi còn đó | Sửa cấu hình/cơ chế refresh và giữ lineage trung thực |
| Thấy ít exposure nên kết luận ít consumer | Bỏ sót tài sản chưa được đăng ký | Kiểm kê và đối chiếu quan sát thực tế |

Một metadata đầy đủ giúp đặt câu hỏi đúng và tìm đúng người. Nó vẫn cần được duy trì cùng mã và sản phẩm thay vì chỉ tạo một lần cho đủ tài liệu.

## 15. Bài tập

Các bài dùng đúng fixture A–F và X–Z. Chỉ đếm model khi đề yêu cầu model, không tính source/test.

### Bài 1 — Chọn metadata phù hợp

Với mỗi thông tin, chỉ ra nơi phù hợp trong thiết kế của bài:

1. URL tới dashboard X.
2. X đọc mart_daily_sales.
3. Dashboard Y dùng region hiện tại.
4. Nhóm chịu trách nhiệm về Y.
5. Y quan trọng với người dùng nhưng còn đang hoàn thiện.
6. Y cần dữ liệu trước 08:30 theo giờ Việt Nam.
7. Kết quả refresh Y hôm nay đã đọc P28.
8. Model F có grain một dòng/khách có đơn paid.

Phân biệt trường chuẩn, metadata tùy chỉnh và bằng chứng runtime.

### Bài 2 — Viết dependency

1. Viết depends_on trực tiếp cho X.
2. Viết depends_on trực tiếp cho Y.
3. Viết depends_on trực tiếp cho Z.
4. Có nên đưa A/B vào depends_on của Y chỉ vì chúng là upstream không?
5. Nếu Y đọc thêm một trang chi tiết từ C, điều gì cần xem lại?

### Bài 3 — Tính phạm vi selection và tác động

Xác định tập model:

1. `+exposure:sales_daily_dashboard`
2. `+exposure:customer_value_dashboard`
3. `+exposure:paid_orders_notebook`

Xác định tập exposure downstream:

4. Từ `fct_paid_orders`.
5. Từ `dim_customers`.

Nếu metadata Y quên D, phạm vi khai báo có thể thiếu những model nào?

### Bài 4 — Kiểm tra số liệu consumer

Từ dữ liệu fixture:

1. Số đơn paid và tổng tiền paid là bao nhiêu?
2. E có những dòng nào?
3. Y dùng D left join F phải có mấy khách?
4. Theo vùng hiện tại, north và south có số tiền bao nhiêu?
5. Nếu BI đổi sang inner join, khách nào mất?
6. Mọi data tests trên model vẫn pass có tự phát hiện thay đổi join trong BI không?

### Bài 5 — Đánh giá trạng thái lúc 07:45

Dùng tình huống P28:

1. Warehouse đã có P28 thì X có được coi sẵn sàng không khi extract còn P27?
2. Y đọc P28 nhưng chỉ có ba khách vì inner join thì phần nào đúng, phần nào sai?
3. Z chưa chạy on-demand có được coi là lỗi dữ liệu chắc chắn không?
4. Maturity high của X có thay được bằng chứng freshness không?
5. Cần kiểm tra gì sau khi X/Y sửa cấu hình?

### Bài 6 — Phát hiện metadata sai vai trò

Đánh giá:

1. Đặt `depends_on_models: ['mart_daily_sales']` dưới meta để thay depends_on.
2. Đặt `ready_by_local: '08:00'` rồi cho rằng scheduler tự chạy.
3. Điền maturity high sau khi một test pass.
4. Gắn owner email và cho rằng dbt tự gửi cảnh báo.
5. Parse thành công nên URL và dataset BI chắc chắn đúng.
6. Build upstream exposure thành công nên notebook đã chạy.
7. Thêm product_id ổn định, còn external_asset_id theo hệ thống bên ngoài.

### Bài 7 — Kế hoạch thay đổi model

E được đề xuất đổi grain từ một dòng/ngày thành một dòng/ngày+region, nhưng giữ nguyên tên model.

1. Sản phẩm nào có dependency trực tiếp tới E trong fixture?
2. Những hợp đồng/test/model description nào phải xem lại?
3. Có thể chỉ bỏ test unique order_date rồi triển khai không?
4. Cần đối chiếu gì bên dashboard?
5. Nếu chọn tạo model phiên bản/giao diện mới, metadata consumer phải khớp điều gì?

### Bài 8 — Thiết kế một quy trình duy trì

Đề xuất quy trình cho một sản phẩm mới:

- Xác định tài sản và đầu vào thực tế.
- Khai báo exposure/owner.
- Ghi ngữ nghĩa và yêu cầu cập nhật.
- Kiểm tra YAML/DAG và đối chiếu hệ thống ngoài.
- Gắn kiểm tra chất lượng đúng tầng.
- Xác nhận refresh/kết quả cuối.
- Xử lý thay đổi/retire.
- Quản lý quyền và tránh secrets trong metadata.

Không cần tạo tài sản thật hoặc gửi thông báo để trả lời.

## 16. Hướng dẫn tự đối chiếu

### Đáp án bài 1

| Thông tin | Nơi phù hợp |
|---|---|
| URL X | Trường chuẩn url của exposure |
| X đọc E | Depends_on với ref tới E |
| Y dùng region hiện tại | Description/hợp đồng sản phẩm và mô tả cột D |
| Nhóm owner Y | Owner của exposure; liên hệ hỗ trợ có thể bổ sung theo quy ước |
| Quan trọng nhưng còn hoàn thiện | Maturity medium theo đánh giá; criticality high là metadata tùy chỉnh riêng |
| Hạn 08:30 | Yêu cầu refresh có timezone/period trong metadata tùy chỉnh và cơ chế thực thi riêng |
| Hôm nay đã đọc P28 | Bằng chứng runtime gắn lần refresh/publication, không chỉ trường tĩnh |
| Grain F | Description của model và các kiểm tra khóa tương ứng |

Không dùng một trường cho mọi ý nghĩa. Metadata cần giúp người đọc biết đó là khai báo, đánh giá hay kết quả quan sát.

### Đáp án bài 2

X:

```yaml
depends_on:
  - ref('mart_daily_sales')
```

Y:

```yaml
depends_on:
  - ref('mart_customer_sales')
  - ref('dim_customers')
```

Z:

```yaml
depends_on:
  - ref('fct_paid_orders')
  - ref('dim_customers')
```

Không cần liệt kê lại A/B vào Y chỉ vì chúng đã là upstream bắc cầu. Nếu trang mới đọc C trực tiếp, phải xem phạm vi sản phẩm và cập nhật dependency/description/evidence phù hợp, không chỉ giữ metadata của các trang cũ.

### Đáp án bài 3

| Câu | Tập |
|---|---|
| 1 | A, C, E |
| 2 | A, B, C, D, F |
| 3 | A, B, C, D |
| 4 | X, Y, Z |
| 5 | Y, Z |

Nếu Y quên D, đường tới D và B bị thiếu trong lineage khai báo của Y; nguồn khách hàng cũng không còn nằm trên đường upstream đó. F/C/A vẫn có.

Kết quả selection chỉ phản ánh metadata đã khai báo và cấu hình liên quan. Nó không tự khám phá dependency bị bỏ sót của công cụ BI.

### Đáp án bài 4

Có 3 đơn paid, tổng 250000 đồng.

E có ngày 10/08 với 2 đơn/200000 đồng và ngày 11/08 với 1 đơn/50000 đồng.

Y left join đúng giữ 4 khách. North là C1 120000 + C3 50000 = 170000; south là C2 80000 + C4 0 = 80000.

Inner join làm mất C4. Các test trên model dbt không tự kiểm tra một cấu hình join bên BI chưa được đưa vào phạm vi kiểm chứng. Cần kiểm tra dataset/visual theo đúng tài sản.

### Đáp án bài 5

1. Chưa. X còn đọc P27 nên chưa đạt phạm vi mới dù warehouse đã sẵn sàng.
2. Y đúng về bộ dữ liệu P28, sai về yêu cầu giữ khách chưa mua; C4 bị rơi.
3. Không. Z là on-demand; chưa chạy nghĩa chưa có bằng chứng kết quả hiện tại, không đủ kết luận lỗi dữ liệu.
4. Không. Maturity là đánh giá ổn định, không phải tình trạng freshness hôm nay.
5. X cần bằng chứng đọc P28 và đúng tổng/ngày. Y cần đúng P28 của các đầu vào, left join, đủ 4 khách và các tổng theo hợp đồng.

Trong fixture X lúc 07:50 và Y lúc 08:10 được kiểm tra lại trước deadline của mỗi sản phẩm. Không chỉ cập nhật timestamp metadata.

### Đáp án bài 6

1. Sai vai trò. Chuỗi tùy chỉnh không thay cạnh depends_on.
2. Sai. Cần scheduler/điều phối thực tế đọc và thực hiện yêu cầu.
3. Không phù hợp. Maturity không phải kết quả một test.
4. Không tự động. Cần cơ chế cảnh báo và quyền/cấu hình riêng.
5. Không. Parse kiểm tra dự án, không đối chiếu tài sản BI.
6. Không. Build xử lý tài nguyên dbt được hỗ trợ, không tự chạy notebook/refresh ngoài.
7. Phù hợp nếu quy ước rõ; nó giúp tách sản phẩm ổn định khỏi ID của một công cụ/môi trường.

### Đáp án bài 7

X là exposure trực tiếp của E. Cần xem grain, khóa, test unique, số dòng và ngữ nghĩa cột/tổng của E, cùng những consumer thực tế khác chưa có trong fixture.

Bỏ test để qua build không chứng minh tương thích. Dashboard cần kiểm tra phép tổng, bộ lọc, join, cách tính count và giả định một dòng/ngày. Một visual có thể cộng đúng tổng tiền nhưng đếm sai số ngày hoặc nhân các phép join khác.

Nếu tạo một model phiên bản/giao diện mới, exposure phải trỏ đúng tài nguyên/phiên bản mà cấu hình BI thực sự sử dụng. Cần kế hoạch chuyển consumer và xác nhận sau refresh; metadata không tự đổi dataset bên ngoài.

### Đáp án bài 8

Một quy trình phù hợp:

| Bước | Bằng chứng |
|---|---|
| Kiểm kê | ID/workspace/môi trường và truy vấn/dataset thực tế |
| Khai báo | Exposure với dependency trực tiếp, owner và URL ổn định |
| Ngữ nghĩa | Grain, cột quan trọng, đơn vị, filter/join và giới hạn |
| Yêu cầu cập nhật | Period, timezone, deadline và owner vận hành |
| Kiểm tra dự án | Parse, tập selection và manifest đúng revision |
| Đối chiếu ngoài | Dependency, môi trường, relation/version thực tế khớp khai báo |
| Kiểm tra dữ liệu | Khóa, coverage, tổng/completeness theo đúng cutoff |
| Kiểm tra consumer | Refresh đọc đúng bộ đã chấp nhận, visual/trường hợp đại diện đúng |
| Duy trì | Quy trình thay đổi, rà soát owner/URL, xử lý tài sản retired |
| Bảo vệ metadata | Không chứa secret; quyền xem artifact/docs phù hợp |

Tùy quy mô có thể đơn giản hóa cách ghi nhận, nhưng không được đánh đồng mô tả tĩnh với bằng chứng runtime.

## 17. Các câu hỏi tự kiểm tra trước khi dùng lineage để ra quyết định

- Sản phẩm có định danh và owner rõ không?
- Depends_on mô tả những đầu vào trực tiếp thực sự hay chỉ đoán theo tên?
- Các trường chuẩn và metadata tùy chỉnh có được phân biệt?
- Grain, đơn vị và các phép join/filter quan trọng có đủ để người tiêu thụ hiểu?
- Những sản phẩm không được quan sát hoặc chưa đăng ký có được coi là khoảng trống thay vì không tồn tại?
- Tests và yêu cầu completeness được đặt ở đúng tầng chưa?
- Khi nói sản phẩm sẵn sàng, có bằng chứng cả dữ liệu lẫn refresh/công thức tiêu thụ không?
- Khi model hoặc consumer thay đổi, ai cập nhật metadata và xác nhận lại?
- Tài liệu/artifact có đúng revision/môi trường và không chứa credential không?

Liên kết sản phẩm tiêu thụ với model giúp chất lượng dữ liệu có điểm đến cụ thể: ai dùng, dùng gì và chịu tác động ra sao. Metadata có giá trị khi quan hệ được khai báo trung thực, được đối chiếu với hệ thống thực tế và được kết hợp với bằng chứng kiểm tra cùng quá trình cập nhật của sản phẩm.
