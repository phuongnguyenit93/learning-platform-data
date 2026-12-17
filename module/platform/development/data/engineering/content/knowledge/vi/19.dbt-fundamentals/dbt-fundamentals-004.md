# Xây dựng đồ thị phụ thuộc bằng ref và source

## 1. Từ những câu SQL rời rạc đến một luồng biến đổi có thể vận hành

Một kho dữ liệu có thể chứa nhiều câu SQL đều chạy đúng khi được thực hiện riêng lẻ, nhưng cả luồng vẫn sai nếu chạy sai thứ tự. Bảng tổng hợp doanh số đọc kết quả staging cũ, model khách hàng tham chiếu nhầm schema của môi trường sản xuất, hoặc một bảng raw đã được đổi tên nhưng chỉ một phần dự án cập nhật theo. Những lỗi này liên quan đến quan hệ giữa các bước biến đổi, chứ không chỉ nội dung từng câu truy vấn.

Trong dbt, ta diễn đạt quan hệ đó ngay tại chỗ model sử dụng dữ liệu:

- Dùng `source()` để tham chiếu dữ liệu đầu vào đã khai báo là source.
- Dùng `ref()` để tham chiếu tài nguyên do dbt nhận diện, thường là một model khác trong dự án.
- Để dbt tạo đồ thị phụ thuộc từ các tham chiếu, sau đó dùng đồ thị cho việc lập thứ tự thực thi, chọn tài nguyên và xem nguồn gốc dữ liệu.

Sau bài học, người học cần tự thực hiện được bốn việc: khai báo source với tên vật lý khác tên logic; viết chuỗi model dùng `ref()`; dự đoán chính xác phạm vi upstream/downstream của một lệnh chọn; tìm nguyên nhân khi SQL vẫn chạy được nhưng đồ thị lại thiếu cạnh.

Bài này tập trung vào luồng biến đổi trong kho dữ liệu hoặc lakehouse có adapter dbt phù hợp. Các ví dụ không cần Spark trực tiếp. Ở một nền tảng lớn hơn, Spark hoặc một công cụ ingestion có thể tạo dữ liệu đầu vào, còn dbt mô tả và thực hiện phần biến đổi phía sau. Không có ngữ cảnh thực hành bên ngoài được giả định.

## 2. Đồ thị phụ thuộc biểu diễn điều gì?

### 2.1. Nút, cạnh và chiều mũi tên

DAG là đồ thị có hướng và không có chu trình. Trong phạm vi bài này:

- **Nút** đại diện cho một source table hoặc một model.
- **Cạnh `A → B`** có nghĩa B phụ thuộc vào A.
- **Upstream của B** là các tài nguyên B cần trực tiếp hoặc gián tiếp.
- **Downstream của A** là các tài nguyên có thể bị ảnh hưởng bởi thay đổi ở A.

Giả sử SQL của `mart_customer_sales` có:

```sql
select *
from {{ ref('int_customer_sales') }}
```

Cạnh có hướng là:

```text
int_customer_sales → mart_customer_sales
```

Ta đọc từ nơi tạo đầu vào đến nơi tiêu thụ. Không đảo chiều chỉ vì người viết bắt đầu đọc SQL từ model cuối.

Một tài nguyên có thể có nhiều cha; một model staging có thể phục vụ nhiều model downstream. Các nhánh độc lập có thể thực hiện song song khi môi trường và số luồng cho phép. Vì vậy DAG thường mô tả một tập thứ tự hợp lệ, không ấn định duy nhất một danh sách chạy tuyến tính.

### 2.2. Không suy đồ thị từ tên folder hoặc thứ tự tên file

Tên `staging`, `intermediate` và `marts` giúp con người tổ chức dự án. Đặt một file trong folder `marts` không tự làm nó phụ thuộc mọi model trong `staging`. Đặt tiền tố `01_` trước file SQL cũng không phải cách tạo cạnh.

Trong các model của bài, cạnh dữ liệu được thể hiện bằng `ref()` hoặc `source()`. Nếu câu SQL viết trực tiếp `analytics.int_customer_sales`, dbt không thể coi riêng chuỗi tên bảng đó là một lời khai báo rằng model hiện tại phụ thuộc model `int_customer_sales` của dự án.

Đây là khác biệt giữa **truy vấn chạy được trong warehouse** và **dự án mô tả đầy đủ quan hệ phụ thuộc**. Cả hai cần đúng để vận hành ổn định.

### 2.3. Đồ thị dữ liệu không bao trùm mọi quan hệ vận hành

Một cạnh source-to-model không làm dbt tự tải dữ liệu từ hệ thống nghiệp vụ vào source. Nó cũng không chứng minh rằng lần tải raw đã hoàn tất, tất cả bảng raw thuộc cùng một thời điểm, hay một báo cáo đang đọc cùng một thế hệ dữ liệu.

Cần phân biệt:

| Điều cần biết | Cơ chế phù hợp |
|---|---|
| Model này đọc nguồn nào? | `source()`, `ref()` và DAG |
| Ai đưa dữ liệu vào source? | Pipeline ingestion và người sở hữu nguồn |
| Nguồn có cập nhật đúng hạn không? | Kiểm tra freshness theo cấu hình và phiên bản đang dùng |
| Khóa hoặc giá trị đầu vào có hợp lệ không? | Data tests và các quy tắc kiểm tra nghiệp vụ |
| Nhiều bảng có được công bố đồng thời không? | Giao thức transaction/publication của nền tảng |
| Job dbt được khởi động sau ingestion khi nào? | Orchestrator hoặc cơ chế điều phối tương ứng |

Không dùng một sơ đồ lineage đẹp để thay cho các bằng chứng còn lại.

## 3. Tình huống tự chứa: doanh số đã thanh toán theo khách hàng

### 3.1. Điều kiện chạy của ví dụ

Ví dụ SQL hướng đến một dự án dbt dùng PostgreSQL. Đã có profile kết nối hợp lệ, adapter tương thích với phiên bản dbt và quyền đọc nguồn/ghi vào schema phát triển. Thư mục model đang dùng là `models/`. Tên project giả định là `retail_analytics`.

Cơ sở dữ liệu của phiên làm việc là `shop_training`. Công cụ ingestion đã tạo hai bảng trong schema `landing_erp`:

- `orders_v2`: mỗi dòng là một đơn hàng hiện tại.
- `customers_v1`: mỗi dòng là một khách hàng hiện tại.

Đây là dữ liệu đã có sẵn. Bài học không chạy DDL hoặc lệnh nạp nguồn, và `dbt build` trong ví dụ không có nhiệm vụ tạo hai bảng raw đó. Khi chuyển sang Snowflake, BigQuery hay lakehouse, phải điều chỉnh cấu hình database/catalog/schema và kiểu dữ liệu theo adapter; không sao chép máy móc cách định danh PostgreSQL.

### 3.2. Dữ liệu đầu vào

Bảng `landing_erp.customers_v1`:

| id | full_name |
|---|---|
| C01 | An |
| C02 | Bình |
| C03 | Chi |

Bảng `landing_erp.orders_v2`:

| id | customer_id | status | amount_vnd |
|---|---|---|---:|
| O101 | C01 | paid | 120000 |
| O102 | C01 | cancelled | 50000 |
| O103 | C02 | paid | 80000 |
| O104 | C02 | paid | 20000 |
| O105 | C03 | pending | 30000 |

Các giả định chỉ áp dụng cho dữ liệu mẫu:

1. `id` của từng bảng không null và không trùng.
2. Mọi `customer_id` trong đơn hàng đều tồn tại trong bảng khách hàng.
3. `amount_vnd` là số tiền nguyên theo **đồng Việt Nam**, không phải nghìn đồng.
4. `status = 'paid'` được tính vào doanh số; `cancelled` và `pending` không được tính.
5. Không có hoàn tiền, đơn nhiều dòng hàng, tiền tệ khác hoặc lịch sử nhiều phiên bản trong tập mẫu.

Giữ rõ các giả định để người học giải bài mà không phải đoán chính sách nghiệp vụ.

### 3.3. Kết quả mong đợi và grain của từng lớp

Model cuối `mart_customer_sales` phải giữ mọi khách hàng, kể cả người chưa có đơn paid:

| customer_id | customer_name | paid_order_count | paid_amount_vnd |
|---|---|---:|---:|
| C01 | An | 1 | 120000 |
| C02 | Bình | 2 | 100000 |
| C03 | Chi | 0 | 0 |

Tổng số đơn paid là **3**, tổng tiền paid là **220000 đồng**. Tổng tiền của cả năm đơn là 300000 đồng, nhưng số này không phải doanh số theo quy tắc của bài.

| Model | Grain | Số dòng trong mẫu |
|---|---|---:|
| `stg_shop__orders` | Một dòng/đơn hàng | 5 |
| `stg_shop__customers` | Một dòng/khách hàng | 3 |
| `int_paid_orders` | Một dòng/đơn hàng đã paid | 3 |
| `int_customer_sales` | Một dòng/khách hàng có ít nhất một đơn paid | 2 |
| `mart_customer_sales` | Một dòng/khách hàng đã khai báo trong nguồn khách hàng | 3 |

DAG thể hiện model đọc model nào. Grain giải thích phép join và phép tổng hợp có ý nghĩa gì. Một đồ thị không có chu trình vẫn có thể chứa một phép join nhân đôi doanh số nếu khóa đầu vào bị trùng.

## 4. Khai báo source: tên logic và đối tượng vật lý

### 4.1. Một khai báo cho hai bảng đầu vào

Tạo nội dung sau trong file của dự án thực hành, chẳng hạn `models/staging/shop/_shop__sources.yml`:

```yaml
version: 2

sources:
  - name: shop
    description: Dữ liệu ERP đã được pipeline ingestion tải vào kho.
    database: shop_training
    schema: landing_erp
    tables:
      - name: orders
        identifier: orders_v2
        description: Một dòng cho mỗi đơn hàng hiện tại.
      - name: customers
        identifier: customers_v1
        description: Một dòng cho mỗi khách hàng hiện tại.
```

Ở đây có ba nhóm tên khác nhau:

| Thành phần | Giá trị mẫu | Ý nghĩa |
|---|---|---|
| Tên source | `shop` | Nhóm logic dùng trong đối số thứ nhất của `source()` |
| Tên source table | `orders` | Tên logic dùng trong đối số thứ hai |
| Database/schema | `shop_training.landing_erp` | Vị trí trong hệ quản trị |
| Identifier | `orders_v2` | Tên bảng thực tế trong vị trí đó |

Câu tham chiếu đúng là:

```sql
from {{ source('shop', 'orders') }}
```

Không viết `source('shop', 'orders_v2')` trong dự án này, vì `orders_v2` là identifier vật lý chứ không phải tên table khai báo dưới `tables:`.

Việc đặt `name`, `schema` và `identifier` riêng giúp giữ một tên logic dễ hiểu khi tên vật lý của nguồn không thuận tiện. Khai báo source cũng là nơi gắn mô tả và các cấu hình kiểm tra nguồn. [Hướng dẫn khai báo sources của dbt](https://docs.getdbt.com/docs/build/sources).

### 4.2. source() làm gì khi xuất hiện trong SQL?

`source('shop', 'orders')` trả về một đối tượng Relation của source đã khai báo, được biên dịch thành tên đối tượng trong cơ sở dữ liệu và tạo quan hệ phụ thuộc từ source đến model hiện tại. Nó không phải truy vấn lấy tất cả dữ liệu ngay lúc ta viết file. [Tài liệu hàm source](https://docs.getdbt.com/reference/dbt-jinja-functions/source).

Với môi trường PostgreSQL của ví dụ, phần SQL liên quan sau biên dịch có thể trông như:

```sql
from "shop_training"."landing_erp"."orders_v2"
```

Cách quote và số thành phần tên phụ thuộc adapter. Điều quan trọng cần kiểm tra là Relation trỏ đúng đối tượng vật lý của target dự định, không phải hình thức dấu nháy trong ví dụ.

Khai báo trong YAML nhưng không gọi `source()` ở model không tự tạo cạnh đọc dữ liệu giữa source và model đó. Có một source trong danh mục không có nghĩa mọi truy vấn dùng tên raw trực tiếp sẽ tự được nối vào nó.

### 4.3. Khi nguồn đổi tên hoặc đổi vị trí

Giả sử ingestion đổi bảng đơn hàng thành `orders_current` nhưng giữ cùng cột, grain và ý nghĩa dữ liệu. Nhóm dữ liệu có thể cập nhật:

```yaml
      - name: orders
        identifier: orders_current
```

Các model tiếp tục gọi `source('shop', 'orders')`. Cần kiểm tra quyền truy cập và đối chiếu kết quả với bảng mới; đổi identifier không chứng minh hai bảng có cùng chất lượng hoặc cùng mức cập nhật.

Nếu bảng mới đổi từ một dòng/đơn hàng sang một dòng/dòng hàng, đây là thay đổi grain. Chỉ đổi identifier để SQL chạy tiếp có thể làm sai tổng tiền. Khi đó phải xem lại logic staging, phép tổng hợp và hợp đồng dữ liệu của nguồn.

Đối với môi trường, có thể dùng cơ chế cấu hình phù hợp để source dev và prod trỏ đúng vùng raw. `source()` không tự suy rằng mọi source của target dev đều phải nằm trong schema dev. Giá trị khai báo source vẫn phải được thiết kế có chủ đích.

## 5. Viết model bằng ref(): nối các lớp biến đổi

Cấu trúc file gợi ý:

```text
models/
  staging/
    shop/
      _shop__sources.yml
      stg_shop__orders.sql
      stg_shop__customers.sql
  intermediate/
    int_paid_orders.sql
    int_customer_sales.sql
  marts/
    mart_customer_sales.sql
```

Folder là cách tổ chức. Các lời gọi trong SQL bên dưới mới biểu diễn quan hệ phụ thuộc giữa những model này.

### 5.1. Staging đơn hàng

Nội dung `models/staging/shop/stg_shop__orders.sql`:

```sql
{{ config(materialized='view') }}

select
    cast(id as text) as order_id,
    cast(customer_id as text) as customer_id,
    lower(trim(status)) as order_status,
    cast(amount_vnd as bigint) as amount_vnd
from {{ source('shop', 'orders') }}
```

Staging đổi tên khóa, chuẩn hóa trạng thái và kiểu tiền. Nó chưa lọc đơn paid để lớp staging vẫn thể hiện đầy đủ năm đơn của mẫu.

Các phép ép kiểu ở đây dành cho PostgreSQL và dữ liệu hợp lệ đã nêu. Dữ liệu nguồn chứa chuỗi không ép được sang số cần chính sách kiểm tra/cách xử lý phù hợp; `ref()` không giải quyết lỗi kiểu.

### 5.2. Staging khách hàng

Nội dung `models/staging/shop/stg_shop__customers.sql`:

```sql
{{ config(materialized='view') }}

select
    cast(id as text) as customer_id,
    trim(full_name) as customer_name
from {{ source('shop', 'customers') }}
```

Ta dùng `source()` ở hai điểm vào từ dữ liệu bên ngoài và dùng `ref()` ở các bước đọc model dbt phía sau. Đây là quy ước thiết kế của ví dụ giúp thấy rõ ranh giới ingestion–transformation.

### 5.3. Chọn đơn hàng đã thanh toán

Nội dung `models/intermediate/int_paid_orders.sql`:

```sql
{{ config(materialized='view') }}

select
    order_id,
    customer_id,
    amount_vnd
from {{ ref('stg_shop__orders') }}
where order_status = 'paid'
```

Lời gọi `ref('stg_shop__orders')` tạo cạnh từ staging đơn hàng đến model này. Tên đối số là tên model, thường lấy từ tên file SQL không có đuôi `.sql`; không phải tên folder và không phải đường dẫn file.

### 5.4. Tổng hợp theo khách hàng có đơn paid

Nội dung `models/intermediate/int_customer_sales.sql`:

```sql
{{ config(materialized='view') }}

select
    customer_id,
    count(*) as paid_order_count,
    sum(amount_vnd) as paid_amount_vnd
from {{ ref('int_paid_orders') }}
group by customer_id
```

Kết quả tại đây chỉ có C01 và C02. Chưa có C03 vì không có dòng paid nào để nhóm. Điều này khác với yêu cầu giữ tất cả khách hàng ở mart cuối.

### 5.5. Ghép danh mục khách hàng với kết quả tổng hợp

Nội dung `models/marts/mart_customer_sales.sql`:

```sql
{{ config(materialized='table') }}

with customers as (
    select
        customer_id,
        customer_name
    from {{ ref('stg_shop__customers') }}
),

sales as (
    select
        customer_id,
        paid_order_count,
        paid_amount_vnd
    from {{ ref('int_customer_sales') }}
)

select
    c.customer_id,
    c.customer_name,
    coalesce(s.paid_order_count, 0) as paid_order_count,
    coalesce(s.paid_amount_vnd, 0) as paid_amount_vnd
from customers as c
left join sales as s
    on c.customer_id = s.customer_id
```

Hai `ref()` tạo hai cạnh đi vào mart. `left join` giữ C03; `coalesce` biến phần tổng hợp không tồn tại thành 0. CTE `customers` và `sales` là thành phần trong một câu SQL, không trở thành hai model dbt riêng.

Mỗi file SQL ở đây mô tả truy vấn của một model. dbt dùng cấu hình materialization để quyết định tạo view hay bảng; người viết không thêm một chuỗi `CREATE TABLE` thủ công quanh các truy vấn mẫu.

### 5.6. ref() vừa tra tên vừa khai báo phụ thuộc

`ref()` trả về Relation của model, seed hoặc snapshot được tham chiếu. dbt dùng tham chiếu để hình thành cạnh và giải tên đối tượng phù hợp với cấu hình. Với chuỗi ví dụ, người viết không cần biết schema vật lý của `int_paid_orders` trong từng môi trường. [Tài liệu hàm ref](https://docs.getdbt.com/reference/dbt-jinja-functions/ref).

Một câu SQL biên dịch minh họa:

```sql
select
    customer_id,
    count(*) as paid_order_count,
    sum(amount_vnd) as paid_amount_vnd
from "shop_training"."analytics_dev"."int_paid_orders"
group by customer_id
```

`analytics_dev` ở đây chỉ là schema minh họa của target. Kết quả thực tế còn phụ thuộc profile, cấu hình schema/database, macro đặt tên và adapter của dự án.

Không đặt dấu nháy SQL quanh toàn bộ biểu thức Jinja:

```sql
-- Đúng: chèn một Relation vào vị trí tên bảng.
from {{ ref('int_paid_orders') }}

-- Sai: biến kết quả thành một chuỗi SQL.
from '{{ ref("int_paid_orders") }}'
```

Tương tự, không viết `ref('models/intermediate/int_paid_orders.sql')`. Tên file cùng đường dẫn là thông tin để con người tìm mã; đối số `ref()` là tên tài nguyên.

## 6. Đọc DAG của ví dụ và suy ra thứ tự hợp lệ

### 6.1. Sơ đồ đầy đủ

```mermaid
flowchart LR
    SO["source: shop.orders"] --> STO["stg_shop__orders"]
    SC["source: shop.customers"] --> STC["stg_shop__customers"]
    STO --> IPO["int_paid_orders"]
    IPO --> ICS["int_customer_sales"]
    ICS --> MCS["mart_customer_sales"]
    STC --> MCS
```

Chỉ xét hai source và năm model, đồ thị có **7 nút, 6 cạnh**. Không tính những data test được thêm về sau vào con số này.

Danh sách cha trực tiếp:

| Nút | Cha trực tiếp |
|---|---|
| `source: shop.orders` | Không có cha trong phạm vi dự án mẫu |
| `source: shop.customers` | Không có cha trong phạm vi dự án mẫu |
| `stg_shop__orders` | `source: shop.orders` |
| `stg_shop__customers` | `source: shop.customers` |
| `int_paid_orders` | `stg_shop__orders` |
| `int_customer_sales` | `int_paid_orders` |
| `mart_customer_sales` | `stg_shop__customers`, `int_customer_sales` |

“Không có cha trong phạm vi dự án” không có nghĩa source tự sinh ra dữ liệu. Pipeline trích xuất và tải từ ERP nằm ngoài đồ thị biến đổi đang minh họa.

### 6.2. Các mức phụ thuộc

Nếu source đã sẵn sàng, một cách chia các model thành mức là:

1. `stg_shop__orders` và `stg_shop__customers`.
2. `int_paid_orders`.
3. `int_customer_sales`.
4. `mart_customer_sales`.

Hai staging không phụ thuộc nhau. Có thể hoàn tất `stg_shop__customers` trước, hoặc chạy nó trong lúc nhánh đơn hàng đang tiếp tục, miễn mart chỉ bắt đầu khi mọi cha cần thiết đã sẵn sàng theo cách thực thi được cấu hình.

Một trình tự hợp lệ là:

```text
stg_shop__orders
stg_shop__customers
int_paid_orders
int_customer_sales
mart_customer_sales
```

Một trình tự khác cũng hợp lệ:

```text
stg_shop__orders
int_paid_orders
int_customer_sales
stg_shop__customers
mart_customer_sales
```

Không có yêu cầu nghiệp vụ nào trong DAG buộc staging khách hàng chạy trước staging đơn hàng. Tuy nhiên mart không được đọc kết quả tổng hợp trước khi model tổng hợp cần chạy đã hoàn tất.

Độ dài nhánh đơn hàng từ source đến mart là bốn cạnh, còn nhánh khách hàng là hai cạnh. Một nhánh dài làm nhiều bước nằm trên đường phụ thuộc liên tiếp, nhưng thời gian thực tế còn phụ thuộc chi phí truy vấn, tài nguyên và trạng thái môi trường.

### 6.3. Quan hệ logic và vật lý

Trong ví dụ, staging và intermediate được materialize thành view, mart thành bảng. Ta có thể đổi `int_paid_orders` thành bảng mà vẫn giữ nguyên các `ref()` downstream và hình dạng quan hệ logic.

Nếu dùng `ephemeral` cho một model được adapter/engine hỗ trợ, dbt chèn SQL của model đó vào câu SQL downstream dưới dạng CTE, thay vì tạo một relation riêng có thể truy vấn như view/bảng. Nút vẫn có vai trò trong đồ thị logic; không nên đồng nhất số model với số bảng vật lý. [Tài liệu materializations](https://docs.getdbt.com/docs/build/materializations).

Vì vậy khi gỡ lỗi, cần hỏi riêng:

- DAG có đúng cha và con không?
- SQL biên dịch trỏ đến Relation nào?
- Materialization của tài nguyên tạo ra đối tượng gì?
- Đối tượng được đọc có dữ liệu, quyền truy cập và trạng thái cập nhật đúng không?

## 7. Chọn phạm vi thực thi bằng chính đồ thị

### 7.1. Một ref không tự đưa mọi cha vào lệnh chọn

Lệnh:

```bash
dbt run --select "mart_customer_sales"
```

chọn model mart để chạy. Nó không mặc nhiên yêu cầu xây lại tất cả model upstream. Nếu các view/bảng cha đã tồn tại, truy vấn mart có thể chạy và đọc chúng. Nếu thiếu một relation cha, lệnh có thể lỗi tại warehouse; nếu cha cũ, mart có thể được tạo từ dữ liệu cũ.

Cạnh phụ thuộc cho dbt biết thứ tự giữa các tài nguyên liên quan trong phạm vi được thực thi. Muốn mở rộng lựa chọn theo cha/con, phải dùng cú pháp chọn thích hợp.

Đây là khác biệt thường gặp khi phát triển: trên schema cũ, chạy một model cuối thành công; trên schema mới, cũng câu lệnh đó lại thất bại vì các relation upstream chưa từng được tạo.

### 7.2. Toán tử cộng trước và sau

`+` đặt trước tài nguyên mở rộng đến tổ tiên; đặt sau mở rộng đến hậu duệ. Cả hai trường hợp đều bao gồm tài nguyên bắt đầu. [Tài liệu graph operators](https://docs.getdbt.com/reference/node-selection/graph-operators).

Trước khi thực thi, dùng `dbt ls` để xem đúng phạm vi model:

```bash
dbt ls --resource-type model --select "+mart_customer_sales" --output name
dbt ls --resource-type model --select "stg_shop__orders+" --output name
dbt ls --resource-type model --select "mart_customer_sales" --output name
```

Trong dự án mẫu không có model nào khác, các tập model tương ứng là:

| Selector | Model được chọn |
|---|---|
| `mart_customer_sales` | Chỉ `mart_customer_sales` |
| `+mart_customer_sales` | Cả 5 model |
| `stg_shop__orders+` | `stg_shop__orders`, `int_paid_orders`, `int_customer_sales`, `mart_customer_sales` |
| `+int_customer_sales` | `stg_shop__orders`, `int_paid_orders`, `int_customer_sales` |
| `int_customer_sales+` | `int_customer_sales`, `mart_customer_sales` |
| `+int_customer_sales+` | Nhánh đơn hàng gồm 3 model nói trên và mart |

Trong hàng cuối, `stg_shop__customers` không được thêm vào chỉ vì nó cũng là cha của mart. Đừng diễn giải “tổ tiên và hậu duệ của X” thành “mọi tổ tiên của mọi hậu duệ của X”. Nếu mục tiêu là xây đầy đủ mart trên schema trống, `+mart_customer_sales` diễn đạt trực tiếp hơn. Toán tử `@` có một cách mở rộng khác dành cho những nhu cầu lấy cả tổ tiên cần thiết của các hậu duệ; cần xem tài liệu và kiểm tra tập chọn trước khi sử dụng.

Bảng trên chỉ đếm model nhờ `--resource-type model`. Nếu hiển thị nhiều loại tài nguyên, source và test có thể xuất hiện tùy selector; không so sánh số dòng output đó với số model rồi kết luận DAG sai.

### 7.3. Chọn theo source

Khi chỉ dữ liệu đơn hàng thay đổi, có thể khảo sát nhánh chịu ảnh hưởng:

```bash
dbt ls --resource-type model --select "source:shop.orders+" --output name
```

Trong ví dụ, tập model gồm:

```text
stg_shop__orders
int_paid_orders
int_customer_sales
mart_customer_sales
```

`stg_shop__customers` không phải hậu duệ của source đơn hàng. Việc nó là một cha khác của mart không tự đưa nó vào tập chọn này. Nhánh khách hàng phải đã sẵn sàng, hoặc cần chọn thêm để xây đầy đủ theo mục tiêu vận hành.

Sau khi đọc kết quả `ls` và biết trạng thái môi trường, một lệnh thực thi ví dụ là:

```bash
dbt build --select "source:shop.orders+"
```

Lệnh này không chạy pipeline tải raw orders. Nó thực thi các loại tài nguyên được lệnh build hỗ trợ trong phạm vi chọn; source là đầu vào đã được khai báo, không phải model dbt sẽ tạo bằng câu SQL.

Nếu muốn xây cả năm model cho lần thực hành đầu, dùng:

```bash
dbt build --select "+mart_customer_sales"
```

`dbt build` có thể chạy model cùng các tài nguyên như test, seed và snapshot theo DAG trong phạm vi được chọn. Hành vi với test còn liên quan cấu hình, mức độ lỗi và lựa chọn gián tiếp; cần xem log thay vì chỉ nhìn việc có bảng cuối hay chưa. [Tài liệu lệnh build](https://docs.getdbt.com/reference/commands/build).

### 7.4. Tập chọn không phải cam kết độ mới của dữ liệu

`dbt ls` liệt kê tài nguyên theo lựa chọn và không truy vấn cơ sở dữ liệu. Nó giúp kiểm tra “sẽ chọn gì”, không xác nhận “bảng nào đang tồn tại” hoặc “dữ liệu bảng nào mới nhất”. [Tài liệu lệnh ls](https://docs.getdbt.com/reference/commands/list).

Ví dụ, danh sách chọn bốn model phía đơn hàng đúng về đồ thị nhưng vẫn có thể không phù hợp nếu:

- Schema phát triển chưa có view khách hàng mà mart cần.
- Ingestion khách hàng vừa thay cấu trúc và view cũ đã hỏng.
- Nhóm yêu cầu cả hai nhánh cùng một kỳ dữ liệu, nhưng chỉ một nhánh đã cập nhật.
- Cấu hình target hoặc source trỏ sang vùng dữ liệu khác dự định.

Người vận hành cần ghép bằng chứng về DAG với bằng chứng về môi trường và nguồn.

## 8. Đọc kết quả parse và compile trước khi chạy dữ liệu

### 8.1. Parse: dbt có hiểu được dự án không?

Một bước thực hành phù hợp là:

```bash
dbt parse
```

Lệnh parse đọc dự án, xử lý cấu trúc tài nguyên và phát hiện các lỗi Jinja/YAML liên quan. Nó không kết nối warehouse để xác nhận bảng nguồn có tồn tại hoặc SQL nghiệp vụ có trả kết quả đúng. Parse còn tạo manifest cho việc xem cách dbt hiểu tài nguyên của dự án. [Tài liệu lệnh parse](https://docs.getdbt.com/reference/commands/parse).

Ví dụ, `source('shop', 'order')` có thể lỗi vì tên logical `order` chưa khai báo, dù warehouse có bảng `orders_v2`. Cần sửa tên tham chiếu hoặc khai báo; cấp thêm quyền database sẽ không giải quyết lỗi nhận diện tài nguyên này.

Ngược lại, source khai báo hợp lệ nhưng bảng vật lý `orders_v2` đã bị xóa là vấn đề không thể được chứng minh an toàn chỉ bằng parse.

### 8.2. Compile: dbt tạo ra SQL nào?

Để xem một model cụ thể:

```bash
dbt compile --select "mart_customer_sales"
```

Kiểm tra SQL được tạo trong thư mục `target/` tương ứng với project. Các `ref()` phải được giải thành relation của đúng target; các biểu thức Jinja không được còn nguyên ở vị trí phải thay thế.

`dbt compile` tạo SQL thực thi được từ mã nguồn dbt; đây không phải lệnh xây model thành bảng/view. Nó có thể cần kết nối warehouse, chẳng hạn khi thực hiện introspection hoặc macro phụ thuộc truy vấn. Nếu chỉ cần đọc dự án mà không kết nối, dùng parse. [Tài liệu lệnh compile](https://docs.getdbt.com/reference/commands/compile).

Với ví dụ, cần kiểm tra ít nhất:

1. `stg_shop__orders` đọc `landing_erp.orders_v2`.
2. `stg_shop__customers` đọc `landing_erp.customers_v1`.
3. `int_paid_orders` đọc staging đơn hàng và có điều kiện paid.
4. Mart đọc model tổng hợp và staging khách hàng của target dự định.
5. Không có tên schema sản xuất bị viết trực tiếp ngoài chủ đích cấu hình.

Một lệnh compile thành công vẫn không thay cho chạy thử và đối chiếu kết quả. SQL hợp lệ có thể dùng sai kiểu join hoặc thiếu điều kiện lọc.

### 8.3. Manifest: kiểm tra cạnh mà dbt ghi nhận

`target/manifest.json` biểu diễn tài nguyên và quan hệ mà dbt đã phân tích. Những trường như `parent_map` và `child_map` hữu ích khi cần biết cha/con trực tiếp mà không chỉ nhìn hình vẽ. Cần đọc theo phiên bản schema của artifact thay vì giả định mọi phiên bản dbt có cấu trúc hoàn toàn giống nhau. [Tài liệu manifest](https://docs.getdbt.com/reference/artifacts/manifest-json).

Một đoạn minh họa cấu trúc, đã rút gọn và chỉ dành cho dự án `retail_analytics`:

```json
{
  "parent_map": {
    "model.retail_analytics.int_paid_orders": [
      "model.retail_analytics.stg_shop__orders"
    ],
    "model.retail_analytics.mart_customer_sales": [
      "model.retail_analytics.stg_shop__customers",
      "model.retail_analytics.int_customer_sales"
    ]
  }
}
```

Đừng sửa trực tiếp manifest để thêm một cạnh thiếu. Nó là artifact được sinh từ dự án; phải sửa lời khai báo đúng trong mã nguồn rồi parse lại. Khi model đổi tên hoặc project/package khác, unique ID cũng có thể khác đoạn minh họa.

DAG ở mức tài nguyên cho biết model nào đọc model nào. Nó không tự giải thích đầy đủ công thức tạo từng cột. Chẳng hạn cạnh vào mart không đủ cho người đọc biết `paid_amount_vnd` đã loại cancelled; họ vẫn cần SQL, mô tả và kiểm thử thích hợp.

## 9. Những lỗi làm mất hoặc làm sai quan hệ phụ thuộc

### 9.1. Viết thẳng tên model dưới dạng tên bảng

Ví dụ không nên dùng cho quan hệ model-to-model trong dự án mẫu:

```sql
select *
from analytics_dev.int_paid_orders
```

Truy vấn có thể chạy vì bảng hoặc view tồn tại. Tuy nhiên lời viết này bỏ qua cơ chế tham chiếu model. Khi đổi target, schema có thể vẫn giữ nguyên tên dev; khi chọn model cha kèm downstream, model đang đọc tên trực tiếp có thể không được nhận diện là con.

Sửa tại nơi tiêu thụ:

```sql
select *
from {{ ref('int_paid_orders') }}
```

Không chỉ thay chuỗi schema bằng một biến rồi coi đó là đã mô tả phụ thuộc. Muốn quan hệ model-to-model hiện trong DAG, phải dùng cách khai báo mà dbt nhận diện.

### 9.2. Dùng source để chỉ vào model cùng dự án

Giả sử `int_paid_orders` do chính dự án tạo. Khai báo nó thành một source rồi dùng `source()` có thể giúp câu SQL tìm được bảng, nhưng đang mô tả nó như đầu vào bên ngoài. Đồ thị sẽ không còn thể hiện đúng quan hệ giữa model sản xuất và model tiêu thụ trong dự án.

Trong ví dụ:

- `landing_erp.orders_v2` do ingestion quản lý → khai báo source và dùng `source()`.
- `int_paid_orders` do dbt project tạo → dùng `ref('int_paid_orders')`.

Nếu một đầu ra thuộc dự án khác, cách chọn source hay cross-project reference còn tùy khả năng nền tảng và hợp đồng giữa các nhóm. Không gom mọi bảng đang có trong database vào source chỉ vì thấy chúng tồn tại.

### 9.3. Dùng tên alias trong ref

Giả sử file `int_customer_sales.sql` có:

```sql
{{ config(materialized='view', alias='customer_sales_rollup') }}
```

Tên relation vật lý được đặt thành `customer_sales_rollup`, nhưng tên model vẫn là `int_customer_sales`. Downstream tiếp tục viết:

```sql
from {{ ref('int_customer_sales') }}
```

Không chuyển sang `ref('customer_sales_rollup')` trừ khi thực sự có một tài nguyên khác mang tên đó. Alias điều chỉnh tên đối tượng được tạo ở database. [Tài liệu cấu hình alias](https://docs.getdbt.com/reference/resource-configs/alias).

Đây là lý do cần tách tên logic với tên vật lý ở cả source và model.

### 9.4. Tạo chu trình để xử lý dữ liệu cũ

Ví dụ lỗi:

```text
int_customer_sales → mart_customer_sales → int_customer_sales
```

Tình huống thường xuất hiện khi người viết thêm `ref('mart_customer_sales')` vào SQL của `int_customer_sales` để đọc giá trị kỳ trước, trong khi mart đã đọc model tổng hợp. Không có thứ tự topo hợp lệ: muốn xây model nào cũng cần model kia trước.

Cách xử lý bắt đầu từ ý nghĩa dữ liệu:

- Nếu cần một thành phần dùng chung, tách nó thành một model upstream mới.
- Nếu cần trạng thái lần chạy trước, thiết kế cơ chế lưu trạng thái có chủ đích, không tạo cạnh quay vòng.
- Nếu cần lịch sử nghiệp vụ, xác định nguồn lịch sử hoặc chiến lược snapshot/incremental phù hợp.

Không đổi sang tên bảng viết trực tiếp để che chu trình. Việc giấu cạnh làm đồ thị bớt báo lỗi nhưng vẫn giữ quan hệ dữ liệu khó vận hành.

### 9.5. Nhầm dependencies với thứ tự chạy thủ công

Một script lần lượt chạy staging rồi mart có thể tạm chạy được dù SQL mart dùng tên bảng trực tiếp. Khi thêm model mới, đổi tên schema hoặc chạy riêng một nhánh trong CI, script này dễ thiếu bước.

Đặt cạnh ở nơi dữ liệu thực sự được dùng giúp các lệnh chọn, tài liệu và việc xem tác động cùng dựa vào một mô tả. Orchestrator bên ngoài vẫn cần thiết cho lịch và các công việc ngoài dbt, nhưng không nên phải tự suy lại mọi quan hệ SQL bị giấu trong dự án.

## 10. Phụ thuộc khó thấy: Jinja, macro và ranh giới dự án

### 10.1. Cạnh phải được nhận diện khi phân tích dự án

Trong các model chính của ví dụ, mọi `ref()` đều xuất hiện trực tiếp trong SQL nên dễ đọc và phân tích. Khi đưa chúng vào điều kiện Jinja hoặc macro phức tạp, phải bảo đảm dbt vẫn biết quan hệ cần thiết trong giai đoạn parse.

Một tình huống nâng cao là lời gọi `ref()` chỉ nằm trong nhánh `if execute`. Nhánh đó có thể không được đánh giá lúc parse, làm dbt không thấy một phụ thuộc cần dùng về sau. [Tài liệu về giai đoạn parse và biến execute](https://docs.getdbt.com/reference/dbt-jinja-functions/execute).

Khi gặp đúng trường hợp này, có thể khai báo tường minh bằng SQL comment:

```sql
-- depends_on: {{ ref('int_paid_orders') }}
```

Jinja trong SQL comment vẫn được xử lý. Một Jinja comment như dưới đây bị bỏ qua, nên không có tác dụng khai báo cạnh:

```jinja
{# depends_on: {{ ref('int_paid_orders') }} #}
```

Chỉ thêm `depends_on` cho phụ thuộc có thật mà cơ chế phân tích không thấy; ưu tiên giữ `ref()` trực tiếp, rõ ràng trong SQL thông thường. [Hướng dẫn forcing dependencies trong tài liệu ref](https://docs.getdbt.com/reference/dbt-jinja-functions/ref).

Đây là tình huống ngoài chuỗi năm model chính, không thêm một cạnh mới vào con số 6 cạnh đã tính. Nếu một macro cần truy vấn một relation khi compile, người dùng còn phải bảo đảm relation đó đã có ở thời điểm compile. Khai báo cạnh không tự tạo bảng cho một lệnh compile riêng lẻ.

### 10.2. Không tự suy mọi quan hệ từ SQL đã có trong warehouse

Giả sử source `shop.orders` trỏ vào một view do nhóm ingestion tạo. Bên trong view có thể đọc ba bảng vận hành. Trong đồ thị của dự án mẫu, điểm vào vẫn là source đã khai báo. `source()` không đồng nghĩa dbt tự quản lý ba bảng nội bộ của view và pipeline tạo chúng.

Tương tự, macro ghép tên bảng từ chuỗi không tự có ý nghĩa như `ref()`. Khi cần dùng macro, nên để quan hệ model/source được thể hiện qua các hàm tham chiếu được dbt nhận diện, đồng thời kiểm tra manifest của cấu hình dự định chạy.

Điều kiện phụ thuộc môi trường cần được cân nhắc kỹ: cùng một tên model nhưng target khác nhau có thể tạo tập cạnh khác nhau nếu Jinja chọn các nhánh khác nhau. Đồ thị dùng để xem tác động phải thuộc đúng mã, cấu hình và môi trường liên quan.

### 10.3. Ref có namespace khi dùng tài nguyên từ package hoặc project khác

Dạng tham chiếu có namespace giúp phân biệt tài nguyên:

```jinja
{{ ref('finance_models', 'int_paid_orders') }}
```

Đối số đầu là tên package/project trong cấu hình dbt, không mặc nhiên là tên repository hoặc tên tổ chức. Tham chiếu sang project khác còn đòi hỏi cơ chế phụ thuộc và điều kiện hỗ trợ tương ứng; chỉ thêm đối số thứ nhất không tự kết nối mọi dự án. [Tài liệu project dependencies](https://docs.getdbt.com/docs/mesh/govern/project-dependencies).

Trong bài thực hành này, năm model đều thuộc `retail_analytics` và dùng `ref()` một đối số. Không cần cài package hoặc tạo project thứ hai.

Nếu dự án sử dụng model có phiên bản, cần thống nhất downstream dùng phiên bản cụ thể hay theo phiên bản mới nhất. Việc đổi phiên bản có thể đổi hợp đồng dữ liệu; đó là một quyết định quản lý tương thích ngoài phạm vi dựng chuỗi cơ bản ở đây.

## 11. Quy trình thực hành và bằng chứng cần giữ

### 11.1. Trước khi viết model

Xác nhận ba nhóm thông tin:

| Nhóm | Câu hỏi cần trả lời |
|---|---|
| Nguồn | Bảng vật lý ở đâu, ai nạp, một dòng đại diện cho gì? |
| Biến đổi | Model nào tạo từng kết quả trung gian, khóa join có duy nhất không? |
| Môi trường | Target nào được dùng, source trỏ đến đâu, relation đầu ra được tạo ở đâu? |

Với mẫu này, tên logic của source là `shop.orders` và `shop.customers`; grain cuối là một dòng/khách hàng; tiền dùng đơn vị đồng. Những thông tin đó không nên chỉ nằm trong trí nhớ người viết.

### 11.2. Thực hành theo từng lớp

Một trình tự có thể lặp lại:

1. Khai báo hai source bằng tên logic rõ ràng.
2. Viết hai model staging đọc bằng `source()`.
3. Viết các model intermediate và mart đọc model bằng `ref()`.
4. Vẽ hoặc đọc DAG, kiểm tra cha trực tiếp của từng model.
5. Dùng `dbt ls` để xem phạm vi chọn trước khi chạy.
6. Parse để phát hiện lỗi cấu trúc/Jinja/YAML.
7. Compile để xem SQL giải tên theo target.
8. Khi nguồn và môi trường đã sẵn sàng, build phạm vi đã chọn.
9. Đọc log, xem các trạng thái thực thi và đối chiếu kết quả dữ liệu.

Các bước có mục đích khác nhau; không thay bước 8–9 bằng việc chỉ thấy bước 6 thành công.

Ví dụ lệnh cho toàn bộ chuỗi model mẫu:

```bash
dbt parse
dbt ls --resource-type model --select "+mart_customer_sales" --output name
dbt compile --select "mart_customer_sales"
dbt build --select "+mart_customer_sales"
```

Chạy từ project thực hành có cấu hình hợp lệ. Các lệnh được trình bày để học viên thực hiện; bài viết không khẳng định rằng chúng đã được chạy trên một warehouse thực tế.

### 11.3. Đối chiếu dữ liệu với fixture

Sau build, truy vấn relation vật lý của `mart_customer_sales` trong schema đầu ra đã xác định. Không mặc định tên schema là `analytics_dev` nếu dự án đang cấu hình khác.

Các kiểm tra định lượng của mẫu:

- Mart có 3 dòng, 3 `customer_id` khác nhau.
- C01 có 1 đơn paid và 120000 đồng.
- C02 có 2 đơn paid và 100000 đồng.
- C03 vẫn tồn tại, số đơn và số tiền đều bằng 0.
- Tổng `paid_order_count` bằng 3 và tổng `paid_amount_vnd` bằng 220000.
- Tổng tại mart bằng tổng tính trực tiếp trên tập đơn paid sau staging.

Một truy vấn đối chiếu có thể lưu như analysis trong dự án thực hành, nếu người học muốn dùng Jinja ở đó:

```sql
with expected as (
    select
        count(*) as paid_order_count,
        sum(amount_vnd) as paid_amount_vnd
    from {{ ref('stg_shop__orders') }}
    where order_status = 'paid'
),

actual as (
    select
        sum(paid_order_count) as paid_order_count,
        sum(paid_amount_vnd) as paid_amount_vnd
    from {{ ref('mart_customer_sales') }}
)

select
    expected.paid_order_count as expected_count,
    actual.paid_order_count as actual_count,
    expected.paid_amount_vnd as expected_amount_vnd,
    actual.paid_amount_vnd as actual_amount_vnd
from expected
cross join actual
```

Với fixture, kết quả là `3, 3, 220000, 220000`. Truy vấn này là một phép đối chiếu tổng, chưa chứng minh phân bổ theo khách hàng đúng. Cần so thêm ba dòng cụ thể trong bảng kết quả mong đợi.

Các giá trị 3 và 220000 chỉ là oracle của fixture. Không đưa chúng thành điều kiện cố định cho một tập dữ liệu sản xuất luôn thay đổi.

### 11.4. Kiểm tra chất lượng không được suy ra từ ref

Giả sử nguồn khách hàng vô tình có hai dòng C02. Mọi `ref()` vẫn đúng, đồ thị vẫn không có chu trình, nhưng phép join tại mart có thể làm tổng của C02 xuất hiện hai lần.

Những kiểm tra phù hợp gồm:

- Khóa khách hàng và khóa đơn hàng không null, duy nhất tại lớp quy định.
- `customer_id` của đơn hàng thỏa quan hệ với danh mục khách hàng theo chính sách.
- Trạng thái được chuẩn hóa và nằm trong miền đã thống nhất.
- Grain của từng model được giữ sau join/tổng hợp.
- Các tổng đối chiếu vẫn đúng sau thay đổi mã.

DAG trả lời đường đi của dữ liệu. Data tests kiểm tra những giả định về dữ liệu trên đường đi đó. Một mô hình vận hành cần cả hai.

## 12. Chẩn đoán nhanh theo triệu chứng

| Triệu chứng | Nguyên nhân cần kiểm tra | Hướng xử lý |
|---|---|---|
| dbt báo không tìm thấy source | Tên logic chưa khai báo, sai đối số hoặc nguồn bị vô hiệu hóa | Đối chiếu `sources.name` và `tables.name` với `source()` |
| Warehouse báo bảng raw không tồn tại | Identifier/schema/database sai, bảng chưa nạp hoặc thiếu quyền | Kiểm tra đối tượng vật lý và pipeline nguồn |
| Ref không tìm thấy model | Sai tên tài nguyên, model disabled hoặc vấn đề namespace | Dùng tên model đúng và kiểm tra tài nguyên khả dụng |
| Ref theo alias bị lỗi | Dùng tên vật lý thay tên model | Ref tên model; giữ alias trong cấu hình |
| Mart chạy được nhưng không hiện là con của staging | SQL dùng tên relation trực tiếp | Thay bằng tham chiếu model đúng rồi parse lại |
| Model cuối chạy trên schema cũ, lỗi trên schema mới | Chỉ chọn model cuối nên thiếu relation upstream | Xem bằng `ls` và chọn upstream cần thiết |
| DAG có cycle | Tham chiếu quay lại downstream hoặc dùng model hiện tại sai cách | Thiết kế lại quan hệ dữ liệu để không có chu trình |
| Có cạnh nhưng tiền bị nhân đôi | Grain hoặc độ duy nhất khóa sai | Kiểm tra dữ liệu và join, không chỉ đồ thị |
| Nguồn đã mới nhưng mart vẫn cũ | Chưa thực thi nhánh cần thiết hoặc đang đọc target khác | Đối chiếu lựa chọn, log và vị trí relation |
| Có lỗi ref bất ngờ khi chạy macro | Tham chiếu bị che trong giai đoạn parse | Làm tham chiếu rõ ràng, cân nhắc `depends_on` đúng trường hợp |

Khi báo lỗi cho đồng đội, nên kèm tên model, câu lệnh đã chạy, target, đoạn log liên quan và Relation được giải tên. Câu “dbt chạy sai thứ tự” chưa đủ để phân biệt thiếu cạnh, chọn thiếu tài nguyên, hay source chưa được nạp xong.

## 13. Bài tập

Các bài tập dùng nguyên dữ liệu và tên tài nguyên ở trên, trừ khi đề nêu thay đổi. Chỉ xét hai source và năm model chính; bỏ qua node của test/analysis.

### Bài 1 — Ghép tên logic với tên vật lý

Khai báo source có:

```yaml
sources:
  - name: shop
    database: shop_training
    schema: landing_erp
    tables:
      - name: orders
        identifier: orders_v2
```

Trả lời:

1. Viết lời gọi Jinja đúng để đọc source.
2. Xác định source name, table name logic và tên bảng vật lý.
3. Nếu bảng vật lý đổi thành `orders_current` nhưng hợp đồng giữ nguyên, thay phần nào? Những model dùng lời gọi đúng có cần đổi đối số không?
4. Tại sao thay identifier thành công chưa đủ để kết luận doanh số sẽ đúng?

### Bài 2 — Vẽ cạnh và lập thứ tự

Từ năm file SQL trong bài:

1. Liệt kê toàn bộ cạnh trực tiếp.
2. Đếm số node và số cạnh.
3. Nêu một cặp model có thể chạy độc lập về quan hệ dữ liệu.
4. Viết một thứ tự hợp lệ của năm model.
5. Cho biết vì sao mart cần chờ hai cha, dù nhánh khách hàng ngắn hơn.

### Bài 3 — Chọn model theo đồ thị

Xác định chính xác tập model cho từng selector:

1. `mart_customer_sales`
2. `+mart_customer_sales`
3. `stg_shop__orders+`
4. `+int_customer_sales+`
5. `source:shop.customers+`

Giả sử schema đầu ra hoàn toàn mới, vì sao lựa chọn số 3 có thể chưa đủ để build mart? Viết một lệnh `dbt ls` phù hợp để kiểm tra phạm vi đầy đủ trước khi chạy.

### Bài 4 — Sửa SQL chạy được nhưng mất lineage

Một người viết mart bằng:

```sql
select
    c.customer_id,
    c.customer_name,
    s.paid_amount_vnd
from analytics_dev.stg_shop__customers as c
left join analytics_dev.int_customer_sales as s
    on c.customer_id = s.customer_id
```

1. Sửa phần tham chiếu để biểu diễn đúng hai cạnh vào mart.
2. Nêu hai rủi ro khi giữ tên schema/relation viết trực tiếp.
3. Nếu chỉ sửa thành `source()` trỏ đến hai relation trên, đồ thị có phản ánh đúng việc chính dự án sản xuất chúng không?
4. Còn khác biệt gì giữa truy vấn này và yêu cầu dữ liệu cuối của bài?

### Bài 5 — Model name, alias và chu trình

A. File `int_customer_sales.sql` có `alias='customer_sales_rollup'`. Một model khác nên dùng `ref('int_customer_sales')` hay `ref('customer_sales_rollup')`? Giải thích.

B. Người viết thêm `ref('mart_customer_sales')` vào `int_customer_sales` để lấy doanh số trước đó. Vẽ chu trình tạo ra và đề xuất hướng thiết kế lại mà không giấu tên bảng trong chuỗi SQL.

### Bài 6 — Phân biệt parse, compile và build

Với mỗi kết luận dưới đây, cho biết có được bảo đảm hay không:

1. “Parse thành công nên `landing_erp.orders_v2` chắc chắn tồn tại.”
2. “Compile thành công nên mart đã được tạo và có 3 dòng.”
3. “`dbt ls` liệt kê 5 model nên cả 5 relation vật lý đều có trong warehouse.”
4. “Build thành công trên fixture và đối chiếu kết quả đúng giúp xác nhận chuỗi biến đổi của fixture hoạt động.”
5. “DAG có đủ source nên ingestion đã hoàn tất trước khi build bắt đầu.”

Nêu bằng chứng bổ sung thích hợp cho các kết luận chưa đủ cơ sở.

### Bài 7 — Kiểm tra tác động của một thay đổi nghiệp vụ

Nhóm quyết định tính cả `pending` vào tập đơn hợp lệ, nhưng giữ nguyên tên các model để tập trung phân tích tác động.

1. Sửa logic ở model nào là hợp lý nhất trong thiết kế hiện tại?
2. Những model nào downstream của model vừa sửa?
3. Tính số đơn và số tiền của từng khách hàng ở mart sau thay đổi.
4. Viết selector để chọn model vừa sửa cùng downstream.
5. Vì sao nên xem lại tên `int_paid_orders` và tên các cột dù SQL đã cho ra số đúng?

### Bài 8 — Phụ thuộc bị che trong Jinja

Một macro chỉ đánh giá `ref('int_paid_orders')` bên trong một nhánh `if execute`, khiến dependency không được nhận diện khi parse.

1. Vì sao lỗi có thể không được giải quyết bằng cách sửa thứ tự tên file?
2. Trong trường hợp không thể đưa lời gọi ra vị trí SQL trực tiếp, viết SQL comment khai báo phụ thuộc.
3. Vì sao Jinja comment tương tự không có tác dụng?
4. Nếu lệnh chỉ là compile và relation cần đọc chưa tồn tại, comment khai báo có tự tạo relation không?

## 14. Hướng dẫn tự đối chiếu

### Đáp án bài 1

1. Lời gọi đúng:

```jinja
{{ source('shop', 'orders') }}
```

2. `shop` là source name; `orders` là tên logic của source table; `orders_v2` là identifier vật lý. Vị trí đầy đủ còn gồm database `shop_training` và schema `landing_erp`.
3. Đổi `identifier: orders_v2` thành `identifier: orders_current`. Giữ nguyên hai đối số của lời gọi vì tên logic không đổi.
4. Cần kiểm tra bảng mới có cùng cột, kiểu, grain, ý nghĩa, dữ liệu và độ mới theo yêu cầu. Tên được giải đúng chỉ chứng minh trỏ đúng đối tượng đã cấu hình, không chứng minh nội dung của đối tượng đáp ứng nghiệp vụ.

### Đáp án bài 2

Sáu cạnh trực tiếp:

```text
source: shop.orders    → stg_shop__orders
source: shop.customers → stg_shop__customers
stg_shop__orders       → int_paid_orders
int_paid_orders        → int_customer_sales
int_customer_sales    → mart_customer_sales
stg_shop__customers    → mart_customer_sales
```

Có 7 node: 2 source và 5 model. Hai staging độc lập về đồ thị.

Một thứ tự hợp lệ:

```text
stg_shop__customers
stg_shop__orders
int_paid_orders
int_customer_sales
mart_customer_sales
```

Mart cần cả danh mục khách hàng và tổng hợp đơn. Hoàn tất một nhánh không đủ thay cho việc hoàn tất nhánh còn lại trong lần xây chuỗi tương ứng.

### Đáp án bài 3

| Câu | Tập model |
|---|---|
| 1 | `mart_customer_sales` |
| 2 | Cả 5 model |
| 3 | `stg_shop__orders`, `int_paid_orders`, `int_customer_sales`, `mart_customer_sales` |
| 4 | `stg_shop__orders`, `int_paid_orders`, `int_customer_sales`, `mart_customer_sales` |
| 5 | `stg_shop__customers`, `mart_customer_sales` |

Câu 3 không chọn staging khách hàng. Trên schema mới, relation đó có thể chưa tồn tại nên mart thiếu đầu vào. Lệnh kiểm tra đầy đủ:

```bash
dbt ls --resource-type model --select "+mart_customer_sales" --output name
```

Sau đó có thể dùng cùng selector cho `dbt build` khi nguồn và quyền truy cập đã sẵn sàng. Câu 4 cũng không tự bổ sung staging khách hàng: nó mở rộng tổ tiên và hậu duệ của `int_customer_sales`, không lấy mọi cha khác của mart.

### Đáp án bài 4

Sửa các quan hệ đọc:

```sql
select
    c.customer_id,
    c.customer_name,
    coalesce(s.paid_order_count, 0) as paid_order_count,
    coalesce(s.paid_amount_vnd, 0) as paid_amount_vnd
from {{ ref('stg_shop__customers') }} as c
left join {{ ref('int_customer_sales') }} as s
    on c.customer_id = s.customer_id
```

Tên trực tiếp làm mã gắn với schema dev và bỏ qua cạnh model-to-model mà dbt cần nhận diện. Hậu quả có thể gồm chọn downstream thiếu tài nguyên hoặc đọc nhầm môi trường.

Dùng `source()` để trỏ vào hai model cùng dự án không mô tả đúng nơi chúng được sản xuất. Cần `ref()` tới các model đó.

Truy vấn ban đầu còn bỏ cột số đơn và để null ở tiền của C03. Bản sửa giữ đủ cột theo yêu cầu và chuyển tổng hợp không có thành 0. `ref()` sửa quan hệ phụ thuộc; `coalesce` và danh sách cột sửa hành vi dữ liệu. Hai vấn đề phải được kiểm tra riêng.

### Đáp án bài 5

A. Dùng `ref('int_customer_sales')`. Model name vẫn là `int_customer_sales`; alias chỉ đổi tên đối tượng được tạo trong database thành `customer_sales_rollup`.

B. Chu trình là:

```text
int_customer_sales → mart_customer_sales → int_customer_sales
```

Nếu mục tiêu là dùng logic chung, tách logic ra model upstream để hai nơi cùng đọc. Nếu mục tiêu là so sánh với lịch sử, xác định dữ liệu lịch sử hoặc trạng thái được lưu và thiết kế luồng tương ứng. Không xóa dấu vết phụ thuộc bằng tên bảng viết trực tiếp.

### Đáp án bài 6

1. Không bảo đảm. Parse kiểm tra cách dbt hiểu dự án, không xác minh sự tồn tại của bảng vật lý ở warehouse.
2. Không bảo đảm. Compile tạo SQL; cần build/run để tạo model và truy vấn dữ liệu để kiểm tra số dòng.
3. Không bảo đảm. `ls` liệt kê tài nguyên theo mã và lựa chọn; cần kiểm tra warehouse hoặc thực thi phù hợp để biết relation có tồn tại.
4. Có giá trị xác nhận cho fixture, môi trường và lần chạy được kiểm tra. Điều đó chưa chứng minh mọi dữ liệu sản xuất hoặc mọi cấu hình đều đúng.
5. Không bảo đảm. Cần bằng chứng từ ingestion, cơ chế điều phối, trạng thái dữ liệu và các kiểm tra nguồn phù hợp.

Một bộ bằng chứng hữu ích gồm: mã nguồn đã dùng, target, phạm vi chọn, DAG/manifest, SQL biên dịch, log thực thi và kết quả đối chiếu dữ liệu.

### Đáp án bài 7

1. Thay điều kiện ở `int_paid_orders` thành:

```sql
where order_status in ('paid', 'pending')
```

2. Các model downstream là `int_customer_sales` và `mart_customer_sales`.
3. Kết quả mới:

| customer_id | customer_name | Số đơn theo quy tắc mới | Số tiền theo quy tắc mới, đồng |
|---|---|---:|---:|
| C01 | An | 1 | 120000 |
| C02 | Bình | 2 | 100000 |
| C03 | Chi | 1 | 30000 |

Tổng mới là 4 đơn và 250000 đồng. Đơn O102 cancelled vẫn bị loại.

4. Selector:

```bash
dbt ls --resource-type model --select "int_paid_orders+" --output name
```

Dùng `dbt build --select "int_paid_orders+"` khi các staging cần thiết đã tồn tại và phù hợp. Nếu cần xây đầy đủ đầu vào trên schema mới, chọn upstream của mart thay vì giả định staging đã có.

5. Sau thay đổi, tên “paid” không còn mô tả đúng toàn bộ tập dữ liệu. Cần thống nhất tên model, cột, mô tả và hợp đồng với người sử dụng, rồi cập nhật các tham chiếu liên quan. Có cạnh đúng và số đúng vẫn chưa đủ nếu tên khiến downstream hiểu sai chỉ tiêu.

### Đáp án bài 8

1. Quan hệ được nhận diện qua khai báo mà dbt phân tích, không qua thứ tự alphabet của file.
2. SQL comment:

```sql
-- depends_on: {{ ref('int_paid_orders') }}
```

3. Jinja comment bị bỏ qua nên lời gọi bên trong không được đánh giá để khai báo quan hệ.
4. Không. Cạnh giúp diễn đạt phụ thuộc; compile riêng lẻ không tự materialize relation cần đọc. Phải thiết kế macro/giai đoạn chạy và trạng thái môi trường tương ứng.

## 15. Điểm tự kiểm tra trước khi đưa một nhánh model vào vận hành

Người học nên tự giải thích được từng câu sau bằng chính dự án của mình:

- Mỗi đầu vào bên ngoài có tên source logic và vị trí vật lý rõ ràng.
- Mỗi quan hệ model-to-model dùng tham chiếu đúng để dbt nhận diện phụ thuộc.
- Tên model, alias và identifier được phân biệt.
- DAG không có chu trình và phản ánh đúng ranh giới ingestion–transformation.
- Phạm vi chọn đã được xem trước, đặc biệt khi chạy trên schema mới.
- Grain và khóa join được kiểm tra độc lập với hình dạng đồ thị.
- Kết quả được đối chiếu với quy tắc nghiệp vụ, không chỉ với trạng thái lệnh thành công.
- Các yêu cầu về độ mới, hoàn tất ingestion và công bố dữ liệu được xử lý bằng cơ chế vận hành tương ứng.

Khi thực hiện những việc này, `ref()` và `source()` trở thành cách diễn đạt hợp đồng giữa các bước biến đổi: dữ liệu đến từ đâu, tài nguyên nào cần có trước, và thay đổi ở một điểm có thể lan đến những đầu ra nào.
