# Giảm phụ thuộc vòng và giới hạn độ phức tạp của DAG

## 1. Mục tiêu là một luồng dữ liệu có thể hiểu, chạy và thay đổi

Một dự án dbt có nhiều model không nhất thiết khó vận hành. Điều gây khó thường là không biết model nào cần có trước, một chỉ tiêu được định nghĩa ở đâu hoặc thay đổi nhỏ sẽ lan tới những đầu ra nào.

Hai loại vấn đề cần được tách rõ:

1. **Phụ thuộc vòng:** không tồn tại thứ tự xây các tài nguyên hiện tại mà vẫn đáp ứng mọi quan hệ đầu vào.
2. **Đồ thị không có chu trình nhưng phức tạp:** có thứ tự chạy hợp lệ, song nhiều tầng trung gian, giao diện không rõ, phạm vi ảnh hưởng rộng hoặc chi phí thực thi khó kiểm soát.

Loại thứ nhất phải được giải quyết để có một DAG đúng. Loại thứ hai cần được quản lý bằng các ranh giới mô hình hợp lý, hợp đồng dữ liệu và bằng chứng vận hành.

Bài học sử dụng một ví dụ tự chứa về đơn hàng và hạng khách hàng. Người học sẽ tìm vòng phụ thuộc, tách một model lõi để phá vòng, kiểm tra kết quả bằng fixture và đánh giá độ phức tạp mà không chỉ đếm số file.

Trong một nền tảng dữ liệu có warehouse hoặc lakehouse, dbt mô tả các bước biến đổi qua model và quan hệ tham chiếu. Spark, ingestion hoặc các job bên ngoài có thể tạo đầu vào cho dbt; những quan hệ vận hành này vẫn cần được xét riêng. Một DAG dbt không có cycle chưa chứng minh toàn bộ hệ thống không có vòng chờ ở cấp job.

## 2. Hiểu chính xác một cạnh phụ thuộc

### 2.1. Chiều cạnh đi từ đầu vào tới người tiêu thụ

Trong bài, cạnh `A → B` có nghĩa **B đọc hoặc phụ thuộc vào A**.

Nếu `dim_customers` đọc `int_customer_order_metrics`:

```sql
select *
from {{ ref('int_customer_order_metrics') }}
```

Cạnh là:

```text
int_customer_order_metrics → dim_customers
```

`ref()` tạo quan hệ phụ thuộc với tài nguyên được tham chiếu và giải tên Relation theo cấu hình. Đây là nền tảng để dbt sắp xếp việc chạy và hỗ trợ phân tích tác động. [Tài liệu hàm ref](https://docs.getdbt.com/reference/dbt-jinja-functions/ref).

Không đảo chiều mũi tên chỉ vì người đọc mở file downstream trước.

### 2.2. Chu trình trực tiếp, gián tiếp và tự tham chiếu

| Dạng | Ví dụ | Vấn đề |
|---|---|---|
| Trực tiếp | `A → B → A` | Mỗi model cần model kia trước |
| Gián tiếp | `A → B → C → A` | Vòng đi qua nhiều bước vẫn không có thứ tự topo |
| Tự tham chiếu trong đồ thị hiện tại | `A → A` | Model tự yêu cầu chính đầu ra hiện tại của nó |

Đổi tên file, tăng threads hoặc yêu cầu orchestrator chạy A trước không tạo được một thứ tự thỏa mãn các cạnh này.

Một chu trình trong sơ đồ đang bị lỗi không còn là DAG đúng theo định nghĩa. Khi nói “DAG có cycle” trong lúc gỡ lỗi, ta đang nói đồ thị phụ thuộc dự định dùng làm DAG đã vi phạm điều kiện không chu trình.

### 2.3. Cạnh dư không phải cạnh giả

Giả sử B đọc A, C đọc cả A và B. Các cạnh `A → B`, `B → C` và `A → C` không tạo cycle.

Cạnh A→C có thể cần thiết vì SQL của C thật sự đọc A. Không xóa một lời khai báo phụ thuộc có thật chỉ để hình vẽ bớt đường nối.

Một phép rút gọn đồ thị giữ khả năng đi tới node không đồng nghĩa giữ chính xác lineage trực tiếp. Nếu muốn bỏ cạnh, phải sửa thiết kế dữ liệu sao cho người tiêu thụ không còn cần đọc trực tiếp đầu vào đó.

### 2.4. Đồ thị phụ thuộc không phải danh sách lệnh theo tên file

Folder `staging`, `intermediate`, `marts` và tiền tố tên model giúp tổ chức mã. Chúng không tự tạo một thứ tự chạy.

Trong ví dụ, các quan hệ được viết bằng `ref()` hoặc `source()`. Một script chạy model theo tên file vẫn có thể giấu một thiết kế sai; khi chạy riêng một nhánh hoặc tạo schema mới, vấn đề sẽ xuất hiện lại.

## 3. Fixture: đơn hàng, khách hàng và hạng hiện tại

### 3.1. Nguồn khách hàng

Nguồn logic `shop.customers`:

| customer_id | customer_name |
|---|---|
| C1 | An |
| C2 | Bình |
| C3 | Chi |
| C4 | Dũng |

Mỗi customer_id không null, duy nhất. Bài dùng dữ liệu tổng hợp, không cần thông tin cá nhân thật.

### 3.2. Nguồn đơn hàng

Nguồn logic `shop.orders`:

| order_id | customer_id | order_status | amount_vnd |
|---|---|---|---:|
| O1 | C1 | paid | 120000 |
| O2 | C1 | paid | 80000 |
| O3 | C2 | paid | 60000 |
| O4 | C2 | cancelled | 40000 |
| O5 | C3 | paid | 30000 |

Các giả định:

- Một dòng/đơn hàng; order_id không null và duy nhất.
- Mọi customer_id trong đơn đều tồn tại ở nguồn khách hàng.
- amount_vnd không null, không âm, đơn vị đồng Việt Nam.
- Chỉ paid được tính vào paid_amount_vnd; cancelled có đóng góp 0.
- Không có hoàn tiền, nhiều dòng hàng hay tiền tệ khác.
- Nguồn được giữ cố định trong phép đối chiếu của fixture.

Có 5 đơn, tổng tiền gốc **330000 đồng**. Có 4 đơn paid, tổng tiền paid **290000 đồng**.

### 3.3. Quy tắc hạng khách hàng

Hạng hiện tại được tính từ tổng tiền paid của toàn bộ đơn trong phạm vi nguồn:

```text
lifetime_paid_vnd >= 150000  → gold
lifetime_paid_vnd < 150000   → standard
```

Người chưa có đơn được giữ với tổng 0, số đơn paid 0 và hạng standard.

Đây là **hạng hiện tại tại thời điểm build**, không phải hạng của khách tại ngày đặt từng đơn. Khi tổng mua thay đổi, các đơn cũ trong fact enriched có thể mang hạng hiện tại mới. Nếu yêu cầu là hạng lịch sử, cần mô hình hiệu lực hoặc trạng thái tại thời điểm khác; không dùng kết quả hiện tại rồi đặt tên như dữ liệu point-in-time.

Kết quả mong đợi ở dimension:

| customer_id | lifetime_paid_order_count | lifetime_paid_vnd | customer_tier |
|---|---:|---:|---|
| C1 | 2 | 200000 | gold |
| C2 | 1 | 60000 | standard |
| C3 | 1 | 30000 | standard |
| C4 | 0 | 0 | standard |

## 4. Một thiết kế tạo vòng phụ thuộc

### 4.1. Ý định ban đầu có vẻ hợp lý

Nhóm muốn:

- `fct_orders_enriched` chứa mỗi đơn cùng hạng khách hàng để dashboard tiện dùng.
- `dim_customers` chứa tổng mua và hạng hiện tại.
- `int_customer_order_metrics` tổng hợp từ fact đã có.

Mỗi mong muốn riêng có vẻ dễ hiểu, nhưng ghép lại tạo thành vòng:

```text
fct_orders_enriched
    → int_customer_order_metrics
    → dim_customers
    → fct_orders_enriched
```

Cụ thể, metrics đọc fact; dimension đọc metrics; fact lại đọc dimension.

### 4.2. SQL tạo ra quan hệ quay lại

Một phần `int_customer_order_metrics.sql` bị lỗi thiết kế:

```sql
select
    customer_id,
    sum(paid_amount_vnd) as lifetime_paid_vnd
from {{ ref('fct_orders_enriched') }}
group by customer_id
```

Trong khi `fct_orders_enriched.sql` đã có:

```sql
select
    o.order_id,
    o.customer_id,
    o.amount_vnd,
    c.customer_tier
from {{ ref('stg_orders') }} as o
left join {{ ref('dim_customers') }} as c
    on o.customer_id = c.customer_id
```

Và dimension đọc metrics. Không thể xây dimension hiện tại trước fact hiện tại, cũng không thể xây fact hiện tại trước dimension hiện tại theo các cạnh đó.

Vấn đề gốc không phải tên fact hay dimension. Metrics thực ra chỉ cần thông tin paid ở grain đơn, nhưng bị gắn vào một fact đã làm giàu thêm thông tin ngược chiều.

### 4.3. Những cách che lỗi nhưng không sửa thiết kế

Không dùng các cách sau để “phá vòng”:

| Cách làm | Vì sao chưa giải quyết |
|---|---|
| Thay ref bằng tên bảng viết trực tiếp | Giấu cạnh khỏi dbt, vẫn đọc quan hệ dữ liệu cũ và có thể sai môi trường |
| Khai báo fact hiện tại thành source | Mô tả sai một đầu ra nội bộ như đầu vào bên ngoài nếu không có giao thức thực sự |
| Chạy dimension ở job trước rồi fact ở job sau | Có thể tạo phụ thuộc vào trạng thái cũ không được định nghĩa |
| Đổi model thành table | Dữ liệu tồn tại không làm vòng logic của các bản hiện tại biến mất |
| Đổi thành ephemeral | SQL có thể được nhúng, nhưng quan hệ hiện tại vẫn quay vòng |
| Thêm threads | Không có lịch chạy hợp lệ để song song hóa |
| Bỏ một dependency trong comment/macro | Khiến công cụ ít thấy hơn, không làm dữ liệu cần thiết sẵn sàng |

Nếu mục tiêu thật sự là đọc trạng thái đã công bố của kỳ trước, phải mô tả nó thành một đầu vào có phiên bản/cutoff riêng. Không ngầm đọc một bảng “đang có sẵn” rồi coi đó là cùng nghĩa với trạng thái hiện tại.

## 5. Cách sửa: tách fact lõi khỏi fact làm giàu

### 5.1. Tìm dữ kiện tối thiểu mà mỗi nhánh cần

Tổng mua để phân hạng chỉ cần:

- Khóa đơn.
- Khóa khách hàng.
- Trạng thái đơn.
- Số tiền paid theo quy tắc.

Nó không cần customer_tier. Vì vậy tạo `fct_orders_core` ở grain đơn và cho metrics đọc fact lõi.

Fact enriched đọc fact lõi cùng dimension để thêm hạng. Dimension được tính từ lõi, không đọc lại fact enriched.

### 5.2. Đồ thị sau sửa

```mermaid
flowchart LR
    SO["source: shop.orders"] --> A["A: stg_orders"]
    SC["source: shop.customers"] --> B["B: stg_customers"]
    A --> C["C: fct_orders_core"]
    C --> D["D: int_customer_order_metrics"]
    D --> E["E: dim_customers"]
    B --> E
    C --> F["F: fct_orders_enriched"]
    E --> F
    F --> G["G: mart_sales_by_tier"]
```

Chỉ xét 7 model A–G, có 7 cạnh model-to-model:

```text
A → C
C → D
D → E
B → E
C → F
E → F
F → G
```

Không có đường quay từ F về C/D/E. Một thứ tự hợp lệ:

```text
stg_orders
stg_customers
fct_orders_core
int_customer_order_metrics
dim_customers
fct_orders_enriched
mart_sales_by_tier
```

Hai staging độc lập nên có thể đảo thứ tự hoặc chạy song song trong điều kiện tài nguyên cho phép.

### 5.3. Số model tăng nhưng thiết kế dễ vận hành hơn

Trước sửa có 6 model nếu đếm hai staging, metrics, dimension, fact enriched và mart. Sau sửa có thêm fact core, thành 7 model.

Số node không giảm. Giá trị của thay đổi là:

- Không còn vòng giữa các đầu ra hiện tại.
- Dữ liệu lõi có grain rõ.
- Metrics không phụ thuộc vào phần làm giàu không cần thiết.
- Có thể kiểm tra tổng tiền trước và sau enrichment.
- Có một nơi định nghĩa paid_amount_vnd dùng chung.

Đây là lý do không dùng “ít file hơn” làm mục tiêu duy nhất của việc giảm độ phức tạp.

## 6. SQL đầy đủ cho thiết kế sau sửa

Ví dụ hướng đến PostgreSQL. Profile, adapter và quyền đọc/ghi đã được chuẩn bị trong schema thực hành. Bài trình bày mã để người học thực hiện, không khẳng định đã chạy trên một warehouse thật.

### 6.1. Khai báo source

```yaml
version: 2

sources:
  - name: shop
    schema: landing_shop
    tables:
      - name: orders
      - name: customers
```

Các bảng vật lý trong fixture có cùng tên cột với bảng dữ liệu đầu vào.

### 6.2. Hai model staging

`stg_orders.sql`:

```sql
{{ config(materialized='view') }}

select
    cast(order_id as text) as order_id,
    cast(customer_id as text) as customer_id,
    lower(trim(order_status)) as order_status,
    cast(amount_vnd as bigint) as amount_vnd
from {{ source('shop', 'orders') }}
```

`stg_customers.sql`:

```sql
{{ config(materialized='view') }}

select
    cast(customer_id as text) as customer_id,
    trim(customer_name) as customer_name
from {{ source('shop', 'customers') }}
```

Staging chuẩn hóa tên/kiểu theo nguồn. Không đưa quy tắc hạng dựa trên tổng mua vào staging khách hàng; nó cần dữ liệu đơn và thuộc bước biến đổi nghiệp vụ phía sau.

### 6.3. Fact lõi không đọc dimension đã tổng hợp từ nó

`fct_orders_core.sql`:

```sql
{{ config(materialized='table') }}

select
    order_id,
    customer_id,
    order_status,
    amount_vnd,
    order_status = 'paid' as is_paid,
    case
        when order_status = 'paid' then amount_vnd
        else 0
    end as paid_amount_vnd
from {{ ref('stg_orders') }}
```

Fact lõi giữ cả O4 cancelled với paid_amount_vnd=0. Grain vẫn một dòng/đơn.

Table là lựa chọn vật lý minh họa. Chính việc tách logic và đổi đầu vào của metrics mới phá vòng; chỉ materialize cùng một vòng thành table sẽ không đạt điều đó.

### 6.4. Tổng hợp chỉ đọc dữ kiện cần thiết

`int_customer_order_metrics.sql`:

```sql
{{ config(materialized='view') }}

select
    customer_id,
    sum(case when is_paid then 1 else 0 end)
        as lifetime_paid_order_count,
    sum(paid_amount_vnd) as lifetime_paid_vnd
from {{ ref('fct_orders_core') }}
group by customer_id
```

Kết quả có C1/C2/C3; không có C4 vì chưa có dòng đơn nào của khách đó.

Không dùng count(*) làm số đơn paid, vì fact lõi giữ cả đơn cancelled. C2 có 2 đơn gốc nhưng chỉ 1 đơn paid.

### 6.5. Dimension giữ khách chưa có đơn

`dim_customers.sql`:

```sql
{{ config(materialized='table') }}

with customers as (
    select
        customer_id,
        customer_name
    from {{ ref('stg_customers') }}
),

metrics as (
    select
        customer_id,
        lifetime_paid_order_count,
        lifetime_paid_vnd
    from {{ ref('int_customer_order_metrics') }}
),

customer_totals as (
    select
        c.customer_id,
        c.customer_name,
        coalesce(m.lifetime_paid_order_count, 0)
            as lifetime_paid_order_count,
        coalesce(m.lifetime_paid_vnd, 0)
            as lifetime_paid_vnd
    from customers as c
    left join metrics as m
        on c.customer_id = m.customer_id
)

select
    customer_id,
    customer_name,
    lifetime_paid_order_count,
    lifetime_paid_vnd,
    case
        when lifetime_paid_vnd >= 150000 then 'gold'
        else 'standard'
    end as customer_tier
from customer_totals
```

Dimension có một dòng/khách hàng. Quy tắc ngưỡng 150000 xuất hiện ở một nơi trong thiết kế này; không chép thêm các biến thể ngưỡng vào từng mart.

### 6.6. Fact enriched thêm thuộc tính hiện tại

`fct_orders_enriched.sql`:

```sql
{{ config(materialized='table') }}

select
    o.order_id,
    o.customer_id,
    o.order_status,
    o.amount_vnd,
    o.is_paid,
    o.paid_amount_vnd,
    c.customer_name,
    c.customer_tier
from {{ ref('fct_orders_core') }} as o
left join {{ ref('dim_customers') }} as c
    on o.customer_id = c.customer_id
```

Left join giữ mọi đơn. Fixture yêu cầu khóa dimension duy nhất và mọi khách hàng của đơn tồn tại; cần kiểm tra các điều kiện đó để enrichment không nhân dòng hoặc tạo thuộc tính không biết.

C4 không có đơn nên không tạo một dòng fact giả; nó vẫn có ở dimension với tổng 0.

### 6.7. Mart theo hạng hiện tại

`mart_sales_by_tier.sql`:

```sql
{{ config(materialized='table') }}

select
    customer_tier,
    count(*) as paid_order_count,
    sum(paid_amount_vnd) as paid_amount_vnd
from {{ ref('fct_orders_enriched') }}
where is_paid
group by customer_tier
```

Kết quả mong đợi:

| customer_tier | paid_order_count | paid_amount_vnd |
|---|---:|---:|
| gold | 2 | 200000 |
| standard | 2 | 90000 |

Tổng là 4 đơn paid và 290000 đồng. O4 không được tính vì is_paid=false. Mart này được phân nhóm theo hạng hiện tại của khách, đúng với định nghĩa đã nêu.

Một DAG hợp lệ vẫn có thể tính sai nếu join nhân dòng hoặc dùng nhầm count. Vì vậy phải kiểm chứng cả hình dạng phụ thuộc và kết quả dữ liệu.

## 7. Chẩn đoán vòng phụ thuộc theo một đường đi cụ thể

### 7.1. Viết lại quan hệ trước khi đổi mã

Khi gặp lỗi cycle, lấy từng model liên quan và trả lời:

1. Nó đọc model nào?
2. Nó thật sự cần cột/ý nghĩa nào từ model đó?
3. Đầu vào đó có thể được lấy ở một lớp upstream độc lập hơn không?
4. Có đang trộn dữ kiện lõi với thuộc tính được tính ngược từ cùng dữ kiện không?
5. Có đang muốn đọc trạng thái hiện tại hay trạng thái kỳ trước?

Với fixture, câu trả lời thứ hai làm rõ metrics không cần hạng. Tách fact core là sửa đúng nhu cầu đầu vào, thay vì xóa tùy ý một ref.

Một cách ghi chẩn đoán:

```text
Node gặp vấn đề: int_customer_order_metrics
Đang đọc: fct_orders_enriched
Cần thật sự: customer_id, is_paid, paid_amount_vnd
Không cần: customer_tier, customer_name
Đường vòng: metrics → dim_customers → enriched → metrics
Điểm cắt: chuyển metrics sang đọc fact core chưa enrichment
```

Cần xác minh cả chiều mũi tên. Trong ghi chú cuối dòng trên, đường đi bắt đầu từ metrics tới dimension vì dimension phụ thuộc metrics; tiếp tục tới enriched rồi quay lại metrics.

### 7.2. Dùng phân tích dự án và xem lựa chọn đồ thị

Các lệnh thực hành:

```bash
dbt parse
dbt ls --resource-type model --select "+mart_sales_by_tier" --output name
```

Parse đọc và kiểm tra dự án mà không kết nối warehouse; không thay thế việc build và kiểm tra SQL/dữ liệu. [Tài liệu lệnh parse](https://docs.getdbt.com/reference/commands/parse).

Tùy engine và giai đoạn liên kết đồ thị, lỗi cycle có thể hiện khi dbt chuẩn bị đồ thị cho lệnh. Cần đọc thông báo thực tế và không chỉ kết luận mọi thứ an toàn vì một bước xử lý riêng đã thành công.

Lệnh ls giúp kiểm tra phạm vi tài nguyên mà dbt hiểu trong cấu hình đang dùng. Nó không truy vấn database để chứng minh relation đã tồn tại hay dữ liệu mới. [Tài liệu lệnh ls](https://docs.getdbt.com/reference/commands/list).

Trên thiết kế sau sửa, `+mart_sales_by_tier` phải lấy cả 7 model của fixture nếu chỉ xét loại model.

### 7.3. Đọc manifest để biết cha/con được nhận diện

`target/manifest.json` có thông tin tài nguyên cùng `parent_map` và `child_map`. Đây là cách kiểm tra những cạnh được dbt ghi nhận, theo schema artifact phù hợp với phiên bản. [Tài liệu manifest](https://docs.getdbt.com/reference/artifacts/manifest-json).

Ví dụ rút gọn khi project tên `shop_analytics`:

```json
{
  "parent_map": {
    "model.shop_analytics.int_customer_order_metrics": [
      "model.shop_analytics.fct_orders_core"
    ],
    "model.shop_analytics.fct_orders_enriched": [
      "model.shop_analytics.fct_orders_core",
      "model.shop_analytics.dim_customers"
    ]
  }
}
```

Đây là hình minh họa cấu trúc, không phải manifest đầy đủ. Không sửa artifact để xóa một cạnh; sửa SQL/cấu hình nguồn rồi tạo lại artifact.

Nếu dự án đang có lỗi không sinh được manifest mới, đừng dùng manifest từ revision cũ như bằng chứng cho đồ thị lỗi hiện tại. Gắn artifact với đúng mã, target và thời điểm phân tích.

### 7.4. Nguyên lý thuật toán để tự đọc một đồ thị nhỏ

Một cách phát hiện cycle là cố sắp xếp topo:

1. Tính số cha của từng node trong phạm vi đồ thị.
2. Đưa các node chưa còn cha vào hàng chờ.
3. Lấy một node ra, đưa vào thứ tự, giảm số cha còn lại của các con.
4. Lặp lại.
5. Nếu đã lấy hết node, có một thứ tự topo. Nếu vẫn còn node nhưng không còn node sẵn sàng, phần còn lại có liên quan đến cycle.

Pseudocode:

```text
in_degree[v] = số cạnh đi vào v
ready = mọi v có in_degree[v] = 0
ordered = []

while ready không rỗng:
    v = lấy một node từ ready
    thêm v vào ordered

    for child trong children[v]:
        in_degree[child] -= 1
        if in_degree[child] = 0:
            thêm child vào ready

if số node ordered < tổng số node:
    không có thứ tự topo cho đồ thị này
```

Trong triển khai thực tế, các node còn lại có thể gồm cả node **nằm trong cycle** và node **bị chặn phía sau cycle**. Không gắn nhãn mọi node còn lại là thành viên trực tiếp của vòng.

Muốn xác định vòng chính xác, có thể lần theo đường đi hoặc tìm các thành phần liên thông mạnh. Một thành phần nhiều node mà các node đi tới nhau, hoặc một node có self-loop, là nơi cần xem xét chu trình. Đây là kiến thức thuật toán để giải thích lỗi, không phải yêu cầu thay thế bộ xử lý DAG của dbt bằng một script riêng.

## 8. Những phụ thuộc khó nhìn thấy

### 8.1. Dùng tên relation trực tiếp làm đồ thị đẹp hơn nhưng thiếu sự thật

Nếu metrics bỏ `ref('fct_orders_enriched')` và đọc trực tiếp `analytics_prod.fct_orders_enriched`, dbt có thể không còn thấy cạnh tương ứng. Nhưng truy vấn vẫn đọc bảng đó.

Hậu quả có thể gồm:

- Dùng kết quả cũ khi chạy schema mới hoặc một nhánh hẹp.
- Đọc nhầm production từ môi trường phát triển.
- Phân tích downstream bỏ sót model.
- Không biết phải rebuild khi logic đầu vào đổi.

Đồ thị ít cạnh hơn không có nghĩa phụ thuộc thực tế ít hơn. Phải giảm nhu cầu đọc hoặc thay ranh giới dữ liệu có chủ đích, không giấu tên tài nguyên.

### 8.2. Ref bên trong Jinja hoặc macro

Một lời gọi ref bị che trong điều kiện không được đánh giá lúc parse có thể không tạo cạnh mà người viết mong muốn. Với trường hợp cần khai báo tường minh một dependency thực sự, dbt có cơ chế SQL comment:

```sql
-- depends_on: {{ ref('some_upstream_model') }}
```

SQL comment vẫn có thể được xử lý Jinja; Jinja comment thì bị bỏ qua. Cách này giúp khai báo một quan hệ thật bị che, không phải cách cắt cycle. Nếu quan hệ thật tạo vòng, làm công cụ thấy rõ nó là điều cần làm để sửa thiết kế. [Hướng dẫn forcing dependencies](https://docs.getdbt.com/reference/dbt-jinja-functions/ref#forcing-dependencies).

Trong các model chính của fixture, mọi ref đều trực tiếp nên không cần comment này. Không thêm depends_on cho mọi model chỉ để “chắc chắn”, vì cạnh không có nhu cầu thật sẽ hạn chế lịch chạy và làm lineage sai.

### 8.3. this và trạng thái của chính incremental model

Một model incremental có thể cần đọc trạng thái đích hiện hữu qua `{{ this }}`, chẳng hạn tính mốc lọc. `this` là Relation của model hiện tại trong database. [Tài liệu this](https://docs.getdbt.com/reference/dbt-jinja-functions/this).

Không dùng `ref('ten_model_hien_tai')` để biểu diễn một dependency tới chính output hiện tại trong DAG.

Tuy nhiên thay ref bằng this không tự thiết kế xong một thuật toán trạng thái:

- Lần đầu chưa có bảng thì đọc gì?
- Full refresh xử lý thế nào?
- Đích đang chứa phiên bản/cutoff nào?
- Replay có làm tăng đếm hoặc làm lùi giá trị không?
- Hai writer có thể đọc cùng trạng thái cũ không?

Trong một incremental model đúng, cần phân biệt dữ liệu đích **đã tồn tại trước lần cập nhật** với kết quả **đang được tính của cùng lần chạy**. Đây không phải quyền tùy ý đọc mọi bảng downstream để che vòng hiện tại.

### 8.4. Phụ thuộc thời gian phải có phiên bản rõ

Một yêu cầu hợp lệ có thể là:

```text
state_t = transform(events_t, state_t_minus_1)
```

Nếu state_t_minus_1 là một trạng thái đã công bố, bất biến hoặc được xác định bằng cutoff/generation, việc triển khai có thể không có vòng trong cùng thời điểm.

Nhưng “đọc bảng hiện có” mà không biết nó thuộc kỳ nào không tương đương định nghĩa này. Cần cơ chế bootstrap, chọn phiên bản, kiểm tra completeness, retry và ngăn writer cạnh tranh.

Nếu hai nhóm có job:

```text
Job đơn hàng chờ dimension mới nhất.
Job khách hàng chờ fact đơn hàng mới nhất.
```

vòng chờ có thể tồn tại ở orchestrator dù từng project dbt nhìn riêng không có cycle. Đánh dấu một đầu ra khác project là source không tự giải quyết vòng điều phối.

### 8.5. Tính toán lặp có chủ đích không nên giả làm DAG model vòng

Một số thuật toán như lan truyền điểm trên mạng hoặc tính đến hội tụ cần lặp. Nếu yêu cầu thật sự là iteration, cần công cụ/thuật toán có điều kiện dừng, giới hạn số lần, cách lưu trạng thái và kiểm tra hội tụ.

Không tạo các model A và B ref qua lại rồi kỳ vọng dbt tự lặp đến ổn định. Tách phần thuật toán lặp vào cơ chế phù hợp, sau đó công bố đầu ra có giao diện rõ cho luồng biến đổi phía sau.

## 9. Đo độ phức tạp sau khi không còn cycle

### 9.1. Các chỉ số cần định nghĩa phạm vi

Trong bảng sau chỉ tính 7 model A–G, không tính source, test, macro hoặc exposure.

| Chỉ số | Cách đọc | Điều nó gợi ý |
|---|---|---|
| Số node/cạnh | Quy mô tài nguyên và quan hệ trực tiếp | Mức thay đổi cấu trúc, không đủ kết luận tốt/xấu |
| Fan-in | Số cha trực tiếp của một node | Số giao diện đầu vào cần hiểu/phối hợp |
| Fan-out | Số con trực tiếp của một node | Mức tái sử dụng trực tiếp |
| Số tổ tiên/hậu duệ | Phạm vi phụ thuộc/tác động bắc cầu | Quy mô một thay đổi có thể chạm tới |
| Độ sâu | Đường dài nhất tính theo cạnh từ root trong phạm vi | Bao nhiêu tầng phụ thuộc liên tiếp |
| Đường có thời gian dài nhất | Tổng thời gian theo một đường phụ thuộc | Giới hạn lịch thực thi theo dữ liệu đo được |
| Cạnh qua ranh giới nhóm | Những giao diện liên nhóm | Nhu cầu ownership và quản lý tương thích |

Không có con số fan-in, độ sâu hay số model tối đa đúng cho mọi dự án. Dùng baseline, xu hướng, mục tiêu vận hành và lý do tồn tại của từng ranh giới.

### 9.2. Tính các chỉ số cho fixture

Quy ước root model có độ sâu 0. Khi một node có nhiều cha, độ sâu của nó bằng độ sâu lớn nhất của cha cộng 1.

| Mã/model | Fan-in | Fan-out | Độ sâu |
|---|---:|---:|---:|
| A/stg_orders | 0 | 1 | 0 |
| B/stg_customers | 0 | 1 | 0 |
| C/fct_orders_core | 1 | 2 | 1 |
| D/int_customer_order_metrics | 1 | 1 | 2 |
| E/dim_customers | 2 | 1 | 3 |
| F/fct_orders_enriched | 2 | 1 | 4 |
| G/mart_sales_by_tier | 1 | 0 | 5 |

Root ở đây là root của **đồ thị model**, không phải khẳng định staging không có source phía trước.

Một số tập bắc cầu:

```text
Tổ tiên G = {A, B, C, D, E, F}
Hậu duệ A = {C, D, E, F, G}
Hậu duệ B = {E, F, G}
Hậu duệ C = {D, E, F, G}
```

Một thay đổi ở source khách hàng đi vào B có thể ảnh hưởng dimension, fact enriched và mart, dù không đi vào fact core. Đây là bằng chứng giá trị của việc tách phần lõi khỏi phần enrichment.

### 9.3. Fan-out lớn có thể là tái sử dụng tốt hoặc một điểm gắn kết quá rộng

Một staging được nhiều model dùng có thể là nơi chuẩn hóa nguồn tốt. Không nhân bản staging chỉ để mỗi node có ít con.

Nhưng một model tên `base_everything` chứa hàng trăm cột, nhiều grain và nhiều miền nghiệp vụ có thể làm mọi thay đổi kéo theo phạm vi lớn. Cần xem:

- Người dùng có cần cùng một hợp đồng không?
- Các cột có cùng grain và cùng nhịp cập nhật không?
- Chất lượng/ownership có thống nhất không?
- Một thay đổi nhỏ có khiến nhiều nhóm phải triển khai đồng thời không?

Số con chỉ là tín hiệu để điều tra. Không xem mọi node có fan-out cao là lỗi cần cắt.

### 9.4. Độ sâu lớn có thể chứa bước có ích hoặc tầng chuyển tiếp vô nghĩa

Các model chuyển grain, tổng hợp, phân xử phiên bản hoặc cung cấp một giao diện được tái sử dụng có thể xứng đáng là node riêng.

Ngược lại, một chuỗi dài chỉ đổi tên một cột ở mỗi tầng, không có người dùng độc lập, không có ranh giới kiểm tra và không có lý do vật lý có thể làm người đọc phải mở quá nhiều file để hiểu một công thức đơn giản.

Không gộp chỉ để giảm độ sâu mà làm một model trở thành một truy vấn khổng lồ khó kiểm tra. Cần giữ các điểm phân tách mà người đọc có thể giải thích mục đích.

### 9.5. Đường dài nhất theo số cạnh khác đường thực thi chậm nhất

Giả sử thời gian chạy model, đo trong một môi trường giả định, là:

```text
A=1, B=1, C=4, D=2, E=3, F=5, G=2 phút
```

Đường A→C→D→E→F→G có tổng `1+4+2+3+5+2 = 17` phút. Đây là một cận dưới lý tưởng cho hoàn tất G khi chỉ xét thời gian model đó, source sẵn sàng và không có tranh chấp tài nguyên/overhead.

Thêm threads không thể chạy F trước E và C. Nó có thể giúp B chạy đồng thời với nhánh đơn, nhưng không xóa đoạn nối tiếp chính.

Thời gian thực tế còn có chờ tài nguyên, compile, tests, đọc nguồn và hành vi materialization. Đo đường quan trọng bằng số liệu vận hành, không chỉ nhìn số cạnh.

## 10. Chọn điểm tách model và điểm dùng CTE

### 10.1. Một node mới cần có mục đích rõ

Nên cân nhắc tách khi có ít nhất một lý do có ý nghĩa:

- Chuyển từ grain này sang grain khác.
- Một kết quả dùng lại ở nhiều nơi.
- Một khái niệm nghiệp vụ có owner/hợp đồng riêng.
- Một bước phức tạp cần được xem xét và kiểm tra độc lập.
- Một ranh giới vật lý giúp kiểm soát chi phí hoặc mức cập nhật.
- Một bước tách được phần phụ thuộc quay vòng như fact core của fixture.

Một intermediate model nên thể hiện được công việc chuẩn bị cụ thể, thay vì chỉ có tên “step3”. [Hướng dẫn intermediate models của dbt](https://docs.getdbt.com/best-practices/how-we-structure/3-intermediate).

### 10.2. Dùng CTE cho bước cục bộ chưa cần giao diện riêng

Trong `dim_customers`, các CTE customers, metrics và customer_totals giúp người đọc theo dõi từng bước nhưng vẫn thuộc cùng một model dimension.

Không cần tách mỗi CTE thành một model nếu nó chỉ phục vụ truy vấn hiện tại, cùng grain và không có lý do vận hành riêng. CTE là một cách tổ chức SQL; nó không có vòng đời, owner hoặc relation riêng như một tài nguyên dbt.

Ngược lại, đưa mọi logic vào CTE trong một file không tự làm hệ thống đơn giản hơn. Model vẫn có thể đọc rất nhiều nguồn, chứa nhiều chính sách và khó tái sử dụng.

### 10.3. Macro dùng lại mã, model dùng lại tập dữ liệu

Một macro có thể chuẩn hóa cách sinh một biểu thức SQL. Một model tạo ra tập dữ liệu có grain và dependency cụ thể.

Nếu hai mart cần cùng tập đơn paid theo một quy tắc, một model lõi dùng chung có thể phù hợp. Nếu chúng chỉ cần cùng cách chuẩn hóa một chuỗi, macro hoặc biểu thức nhất quán có thể đủ.

Không bọc một truy vấn đọc nhiều relation vào macro chỉ để DAG nhìn ít node hơn. Cần bảo đảm các relation thực sự dùng vẫn được khai báo và hiểu rõ trong đồ thị.

### 10.4. Cấu trúc thư mục hỗ trợ giao tiếp

Một cách tổ chức cho fixture:

```text
models/
  staging/shop/
    stg_orders.sql
    stg_customers.sql
  core/
    fct_orders_core.sql
  customers/
    int_customer_order_metrics.sql
    dim_customers.sql
  reporting/
    fct_orders_enriched.sql
    mart_sales_by_tier.sql
```

Tên folder không tự thực thi ranh giới, nhưng giúp người mới tìm nơi định nghĩa dữ kiện đơn, chỉ tiêu khách hàng và đầu ra báo cáo.

Nhóm có thể chọn quy ước khác. Điều quan trọng là nguyên tắc được diễn đạt và sử dụng nhất quán, đi từ dữ liệu theo nguồn đến khái niệm nghiệp vụ dễ hiểu. [Hướng dẫn cấu trúc dự án dbt](https://docs.getdbt.com/best-practices/how-we-structure/1-guide-overview).

## 11. Ranh giới nghiệp vụ và giao diện giữa các nhóm

### 11.1. Không để mọi nhóm đọc sâu vào chi tiết triển khai của nhau

Một model có nhiều downstream trở thành một giao diện dù người viết chưa đặt tên nó như vậy. Nếu các nhóm tham chiếu các cột/tập trung gian có thể đổi tùy ý, mỗi chỉnh sửa nội bộ dễ trở thành một thay đổi liên nhóm.

Cần xác định những đầu ra nào là giao diện ổn định:

| Thành phần | Hợp đồng cần rõ |
|---|---|
| Fact lõi | Grain đơn, khóa, quy tắc paid và số tiền |
| Dimension khách hàng | Grain khách, nghĩa hiện tại/lịch sử, khóa duy nhất |
| Fact enriched | Grain đơn, thuộc tính đã thêm và điều kiện coverage |
| Mart báo cáo | Chỉ tiêu, phạm vi dữ liệu và mức cập nhật |

Một giao diện tốt giúp downstream không cần biết mọi bước SQL bên trong producer. Nó cũng cần owner và cách thông báo thay đổi tương thích.

Không dùng “dùng chung” để gom mọi dữ liệu của công ty vào một model duy nhất. Một giao diện rộng không có mục đích rõ có thể khiến coupling tăng dù số node giảm.

### 11.2. Group và model access có thể hỗ trợ ranh giới

dbt có các cơ chế groups và model access để diễn đạt owner và giới hạn việc các model được tham chiếu theo những phạm vi tương ứng. Chúng giúp phân biệt giao diện với chi tiết triển khai khi dự án có nhu cầu đó. [Tài liệu model access](https://docs.getdbt.com/docs/mesh/govern/model-access).

Ví dụ về ý định quản trị:

- Nhóm đơn hàng quản lý fact core.
- Nhóm khách hàng quản lý metrics và dimension.
- Nhóm báo cáo dùng các đầu ra đã công bố, không tự đọc mọi bước nội bộ.

Cấu hình cụ thể phải phù hợp phiên bản và cách tổ chức dự án. Không thêm nhiều cơ chế governance chỉ vì có sẵn nếu chúng chưa giải quyết một vấn đề hợp tác thực tế.

Model access không thay thế quyền user đọc/ghi tại warehouse. Một model được gọi là public ở tầng tham chiếu dbt không có nghĩa mọi tài khoản database được SELECT nó.

### 11.3. Chia project không làm vòng dữ liệu biến mất

Nếu đẩy dimension sang một project và fact enriched sang project khác nhưng vẫn giữ ý định hai đầu ra hiện tại cần nhau, vấn đề dữ liệu vẫn còn.

Cross-project references còn cần cấu hình phụ thuộc, giao diện và khả năng nền tảng tương ứng. Phải xem đồ thị ở mức model, không chỉ số project hoặc tên repository. [Tài liệu project dependencies](https://docs.getdbt.com/docs/mesh/govern/project-dependencies).

Hai project có một số giao diện tham chiếu theo hai hướng không tự chứng minh có cycle ở mức node. Cần đi theo từng đường model cụ thể. Ngược lại, mỗi project không thấy cycle nội bộ không đủ chứng minh hợp nhất luồng triển khai là không vòng.

Các yêu cầu freshness và thứ tự deployment giữa project cũng cần được tổ chức. Một ref được giải về đầu ra đã công bố của producer không tự chạy lại producer vào đúng kỳ mà consumer cần.

### 11.4. Thuộc tính dẫn xuất không luôn thuộc về một dimension lõi

Hạng dựa trên tổng mua trong fixture là một đặc điểm được dẫn xuất từ giao dịch. Nếu đặt mọi đặc điểm như vậy vào một dimension khách hàng dùng cho tất cả hệ thống, dimension có thể dần phụ thuộc vào quá nhiều fact.

Có thể cân nhắc một model customer_profile hoặc customer_features riêng, bên cạnh thông tin nhận diện khách hàng. Downstream chỉ đọc phần cần dùng.

Việc tách đó có giá trị khi khác owner, nhịp cập nhật hoặc ý nghĩa; không phải một yêu cầu phải thêm model cho fixture nhỏ này. Thiết kế mẫu vẫn giữ dim_customers cho dễ học, đồng thời ghi rõ cột hạng là thuộc tính hiện tại được tính từ paid orders.

## 12. Phân biệt đồ thị logic với cách thực thi vật lý

### 12.1. Table không phá cycle, nhưng có thể tạo ranh giới thực thi hữu ích

Khi fact core được materialize thành table, downstream đọc một kết quả đã được tạo. Điều này có thể hỗ trợ tái sử dụng, đo chi phí hoặc kiểm tra riêng.

Tuy nhiên table vẫn có dependency cần xây đúng. Đổi một model trong vòng sang table chỉ làm một dữ liệu cũ có thể tồn tại; nó không định nghĩa hợp lệ quan hệ của các bản hiện tại.

Một ranh giới table còn mang nghĩa độ mới: nguồn thay đổi không tự làm table cập nhật. Cần lịch chạy và phạm vi chọn phù hợp.

### 12.2. View và ephemeral có thể làm SQL phức tạp hơn sơ đồ

View giữ một truy vấn ở database; các view lồng nhau có thể làm thời gian truy vấn tăng tùy engine và kế hoạch thực thi.

Ephemeral được dbt đưa vào SQL downstream thay vì tạo relation độc lập. Nó có thể làm warehouse bớt đối tượng vật lý nhưng không làm node logic và nhu cầu tính toán biến mất. [Tài liệu materializations](https://docs.getdbt.com/docs/build/materializations).

Nếu một ephemeral được nhiều downstream dùng, logic có thể được mở rộng vào nhiều câu truy vấn. Đừng suy rằng “dùng ref cùng một ephemeral” nghĩa phần tính toán đó chỉ chạy một lần cho toàn job.

Cần kiểm tra SQL biên dịch, execution plan và dữ liệu đo thực tế. DAG gọn không đảm bảo SQL ngắn; số bảng vật lý ít không đảm bảo chi phí thấp.

### 12.3. Đo hiệu năng sau khi đã giữ đúng hợp đồng

Một thay đổi materialization có thể giảm thời gian nhưng làm đầu ra có mức cập nhật khác. Một model incremental có thể nhanh hơn full rebuild nhưng cần tính lại dòng cũ khi dimension hoặc quy tắc hạng đổi.

Trong fixture, nếu C1 vượt ngưỡng hạng hôm nay, fact enriched theo định nghĩa hạng hiện tại cần phản ánh lại các đơn cũ của C1. Chỉ thêm đơn mới vào fact enriched incremental có thể để các đơn cùng khách mang hạng hiện tại khác nhau.

DAG cho biết E ảnh hưởng F. Nó không tự quyết định khóa/partition nào của F cần backfill. Cần kết hợp thiết kế incremental với ngữ nghĩa của cột được làm giàu.

### 12.4. Nhất quán giữa nhiều output là một yêu cầu riêng

Sau refactor, C, E và F là các table trong ví dụ. Nếu job lỗi sau khi E đổi nhưng trước khi F đổi, người đọc có thể nhìn các output ở các lần build khác nhau tùy cách công bố của hệ thống.

Một DAG không vòng chỉ tạo khả năng xếp thứ tự. Nó không tự cung cấp transaction hoặc snapshot chung cho nhiều model và tests. Nếu cần công bố một bộ dữ liệu nhất quán, thiết kế vùng candidate, snapshot bundle hoặc cơ chế phù hợp của warehouse/catalog.

Không dùng việc “mọi model nằm trong cùng lệnh build” như bằng chứng duy nhất cho tính nguyên tử của toàn bộ luồng.

## 13. Giới hạn độ phức tạp bằng quy tắc có lý do

### 13.1. Những câu hỏi nên đặt khi thêm một model hoặc một ref

Trước khi chấp nhận một node mới:

- Grain và mục đích của nó là gì?
- Có thể mô tả nó bằng một câu rõ ràng không?
- Ai dùng kết quả độc lập với bước hiện tại?
- Nó tạo ranh giới nghiệp vụ, kiểm tra hoặc hiệu năng nào?
- Nếu giữ dưới dạng CTE, người đọc và vận hành mất điều gì?

Trước khi chấp nhận một cạnh mới:

- Downstream cần dữ kiện nào từ upstream?
- Có đang đọc một output quá giàu chỉ để lấy một cột lõi không?
- Cạnh có kéo ngược từ reporting về staging/core không?
- Có tạo đường quay về một tổ tiên không?
- Có làm một nhóm lệ thuộc vào chi tiết nội bộ của nhóm khác không?
- Cạnh mới có mở rộng đáng kể phạm vi chạy và backfill không?

Một quy tắc là công cụ để phát hiện thiết kế cần trao đổi, không phải lý do tự động cấm mọi ngoại lệ.

### 13.2. Theo dõi xu hướng thay vì chỉ đặt ngưỡng cứng

Có thể ghi baseline của từng miền:

```text
Số model hoạt động:
Số cạnh model-to-model:
Độ sâu tới các output quan trọng:
Model có nhiều cha/con hoặc hậu duệ:
Cạnh qua ranh giới nhóm:
Thời gian đường phụ thuộc chính:
Số lỗi/rebuild liên quan một thay đổi giao diện:
Owner và tài liệu còn thiếu:
```

Khi số tầng tăng mạnh nhưng không có grain/giao diện mới, đó là tín hiệu xem lại. Khi một staging có nhiều người dùng, có thể cần quản lý tương thích tốt hơn thay vì nhân bản nó.

Không quy định “mọi model tối đa 3 ref” như một định luật. Một fact hợp lệ có thể cần nhiều dimension; tách thành các bước không có ý nghĩa chỉ để đạt số 3 có thể làm chuỗi dài hơn mà không dễ hiểu hơn.

### 13.3. Giảm các tầng chỉ chuyển tiếp

Giả sử có chuỗi:

```text
orders_clean → orders_prepared → orders_ready → orders_final
```

Nếu ba bước sau chỉ SELECT cùng cột, không có consumer độc lập, test/hợp đồng hoặc lý do vật lý, có thể gộp chúng. Cần kiểm tra tất cả người tiêu thụ trước khi xóa relation/names.

Nếu một bước là giao diện đang được dùng, có thể giữ một compatibility view tạm thời trong kế hoạch chuyển đổi, kèm thời hạn và người chịu trách nhiệm. Không để lớp tương thích vô thời hạn tạo thêm một chuỗi mới mà không ai dọn.

### 13.4. Không giảm cạnh bằng cách sao chép logic

Nếu hai model dùng cùng quy tắc paid, bỏ một phụ thuộc bằng cách chép lại CASE vào mỗi nơi có thể làm graph ít nối hơn nhưng logic có nhiều bản.

Lần sửa cancelled/refunded tiếp theo có thể chỉ cập nhật một bản, khiến mart không đồng nhất. Giảm coupling cần giữ một định nghĩa chung phù hợp hoặc một cơ chế dùng lại rõ ràng.

Mục tiêu là giảm kiến thức mà một thay đổi phải đồng bộ thủ công, không chỉ giảm số đường trên sơ đồ.

### 13.5. Phụ thuộc không dùng nữa phải được xóa thật

Một SQL comment `depends_on` cũ có thể còn giữ một cạnh không cần thiết sau khi logic đã thay đổi. Một ref trong CTE không còn được dùng cũng làm người đọc khó xác định quan hệ cần thiết.

Khi bỏ một nhu cầu đọc, cập nhật mã để không còn tham chiếu thừa, rồi xác nhận lại manifest/selection. Không để cạnh giả chỉ vì “có cũng không sao”; nó có thể tăng thứ tự chờ và phạm vi ảnh hưởng.

Cần phân biệt với cạnh thật nhưng có một đường đi gián tiếp khác. Trong fixture, F đọc trực tiếp C và E; dù C cũng là tổ tiên của E, cạnh C→F vẫn là quan hệ thật phải được mô tả.

## 14. Kế hoạch refactor có thể kiểm chứng

### 14.1. Chốt nghĩa dữ liệu trước khi đổi topology

Trong fixture, những điều phải giữ:

| Đối tượng | Bất biến cần giữ |
|---|---|
| Fact core/enriched | Một dòng/order; giữ 5 đơn |
| Paid indicator | Chỉ paid được tính |
| Tổng paid | 290000 đồng, 4 đơn |
| Dimension | 4 khách, gồm C4 không có đơn |
| Hạng | C1 gold; C2/C3/C4 standard |
| Mart | Gold 200000/2 đơn; standard 90000/2 đơn |
| Thời gian | Hạng hiện tại, không đổi thành hạng lịch sử |

Một refactor đồ thị không được âm thầm đổi chính sách paid hoặc ý nghĩa thời gian để làm SQL đơn giản hơn.

### 14.2. Tạo phần lõi rồi chuyển người tiêu thụ

Một trình tự thiết kế:

1. Xác định các cột lõi metrics thật sự cần.
2. Tạo fact core không đọc dimension dẫn xuất.
3. Cho metrics đọc core.
4. Cho dimension đọc metrics và staging khách hàng.
5. Cho fact enriched đọc core và dimension.
6. Cho mart tiếp tục đọc enriched.
7. Cập nhật tài liệu, tests và phạm vi chạy.

Nếu thiết kế cũ đang có cycle nên không thể build mới, dùng fixture/oracle hoặc một kết quả đã được xác nhận riêng làm chuẩn. Không gọi một bảng cũ không rõ revision là “baseline đúng” chỉ vì nó đang tồn tại.

### 14.3. Kiểm tra bằng chính một schema trống

Chạy từ trạng thái chưa có các relation model giúp phát hiện phụ thuộc bị giấu vào bảng tồn tại từ lần trước.

Ví dụ:

```bash
dbt ls --resource-type model --select "+mart_sales_by_tier" --output name
dbt compile --select "mart_sales_by_tier"
dbt build --select "+mart_sales_by_tier"
```

Cần nguồn và quyền trong môi trường thực hành sẵn sàng. Compile tạo SQL và có thể cần truy vấn metadata/macro; nó không materialize toàn bộ đầu vào cho một schema trống. [Tài liệu lệnh compile](https://docs.getdbt.com/reference/commands/compile).

Kiểm tra SQL giải tên, thứ tự build, relation thực tế và log. Các lệnh là hướng dẫn để học viên chạy, không phải bằng chứng đã chạy trong bài viết.

### 14.4. Những data test có mục đích rõ

Cần kiểm tra khóa của source/staging cùng những ranh giới mới:

- order_id không null/duy nhất ở core và enriched.
- customer_id không null/duy nhất ở dimension.
- customer_id duy nhất ở metrics theo grain tổng hợp.
- Mọi order core có khách tương ứng ở dimension theo hợp đồng fixture.
- Số dòng và số tiền không tăng/giảm do enrichment.
- Các giá trị hạng và các tổng đúng với oracle.

Một test thiếu dimension:

```sql
select
    o.order_id,
    o.customer_id
from {{ ref('fct_orders_core') }} as o
left join {{ ref('dim_customers') }} as c
    on o.customer_id = c.customer_id
where c.customer_id is null
```

Một test này đọc hai model không có nghĩa nó tạo một cycle giữa hai model. Test là một tài nguyên tiêu thụ kết quả; nó không tự khiến core cần xây sau dimension.

Một phép đối chiếu tổng và số dòng:

```sql
with core_totals as (
    select
        count(*) as row_count,
        sum(amount_vnd) as gross_amount_vnd,
        sum(paid_amount_vnd) as paid_amount_vnd
    from {{ ref('fct_orders_core') }}
),

enriched_totals as (
    select
        count(*) as row_count,
        sum(amount_vnd) as gross_amount_vnd,
        sum(paid_amount_vnd) as paid_amount_vnd
    from {{ ref('fct_orders_enriched') }}
)

select
    c.row_count as core_row_count,
    e.row_count as enriched_row_count,
    c.gross_amount_vnd as core_gross_vnd,
    e.gross_amount_vnd as enriched_gross_vnd,
    c.paid_amount_vnd as core_paid_vnd,
    e.paid_amount_vnd as enriched_paid_vnd
from core_totals as c
cross join enriched_totals as e
```

Với fixture, kết quả tương ứng là 5/5 dòng, 330000/330000 tổng gốc và 290000/290000 tổng paid. Phép so tổng không thay kiểm tra từng khóa, vì hai sai lệch có thể bù nhau.

### 14.5. Kiểm tra phạm vi tác động trước khi triển khai

Với đồ thị sau sửa:

```bash
dbt ls --resource-type model --select "fct_orders_core+" --output name
```

Tập gồm C, D, E, F, G. Đây là các model chịu tác động downstream của core, không bao gồm A/B.

Nếu muốn xây nhánh downstream đó trên schema mới và cần đầy đủ các đầu vào, xem:

```bash
dbt ls --resource-type model --select "@fct_orders_core" --output name
```

Tập gồm cả 7 model. B được thêm vì E cần khách hàng dù B không là tổ tiên của C. Toán tử `+` và `@` có ý nghĩa khác nhau; cần kiểm tra tập thực tế. [Tài liệu graph operators](https://docs.getdbt.com/reference/node-selection/graph-operators).

Đừng đổi một ref rồi chỉ chạy riêng mart trên schema cũ và coi đó là đã chứng minh toàn nhánh có thể dựng lại.

### 14.6. Dọn interface cũ khi đã chuyển xong

Sau khi chuyển downstream, xác định:

- Còn model hoặc báo cáo nào đọc relation cũ không?
- Có script/hook/query ngoài dbt dùng tên vật lý cũ không?
- Còn ref/comment dependency không dùng nữa không?
- Tài liệu, owner và lịch chạy đã phản ánh thiết kế mới chưa?
- Có thể bỏ lớp tương thích vào thời điểm nào?

Thực hiện cleanup theo phạm vi đã được quản lý và có bằng chứng người tiêu thụ đã chuyển. Không xóa relation production chỉ vì nó không còn ref trong một project; consumer bên ngoài có thể không nằm trong manifest đó.

## 15. Bài tập

Dùng đúng fixture và đồ thị A–G sau sửa. Các phép đếm chỉ xét 7 model, không tính source/test.

### Bài 1 — Chỉ ra vòng thật

Thiết kế ban đầu có:

```text
fct_orders_enriched → int_customer_order_metrics
int_customer_order_metrics → dim_customers
dim_customers → fct_orders_enriched
```

1. Viết một đường khép kín.
2. Có thể giải bằng tăng threads hoặc đổi thứ tự gọi model không?
3. Cột nào metrics cần nhưng không đòi hỏi fact đã enrichment?
4. Vì sao tách fact core phá được vòng?

### Bài 2 — Đếm và sắp xếp đồ thị sau sửa

1. Liệt kê 7 cạnh model-to-model.
2. Viết một thứ tự topo hợp lệ.
3. Cặp model nào ở root có thể chạy độc lập?
4. Tính fan-in và fan-out của C, E, F.
5. Với root có độ sâu 0, G có độ sâu bao nhiêu?
6. Vì sao không xóa cạnh C→F chỉ vì có đường C→D→E→F?

### Bài 3 — Đối chiếu dữ liệu

1. Fact core và enriched phải có bao nhiêu dòng?
2. Tổng tiền gốc và paid là bao nhiêu?
3. C2 có mấy đơn gốc và mấy đơn paid?
4. C4 xuất hiện ở dimension hay fact, với số liệu nào?
5. Tính mart theo hạng hiện tại.
6. Nếu dimension có hai dòng C1, điều gì có thể xảy ra ở fact enriched dù DAG không có cycle?

### Bài 4 — Các cách sửa giả

Đánh giá từng phương án để xử lý vòng ban đầu:

1. Thay ref trong metrics bằng tên bảng production.
2. Đổi fact enriched sang ephemeral.
3. Cho metrics đọc fact core mới không có customer_tier.
4. Đọc dimension “của lần trước” mà không có cutoff hoặc phiên bản.
5. Thêm depends_on để khai báo đầy đủ một ref bị che.
6. Tách một thuật toán lặp thật sự sang cơ chế có điều kiện dừng rồi công bố đầu ra cho dbt.

Phân biệt phương án giải cấu trúc, phương án chỉ giúp công cụ thấy quan hệ và phương án che lỗi.

### Bài 5 — Số node và độ phức tạp

Một đồng đội đề nghị bỏ D và đưa aggregate của D vào CTE trong E, vì D hiện chỉ có một consumer. Một người khác muốn giữ D vì cần kiểm tra và tái sử dụng chỉ tiêu khách hàng trong kế hoạch gần.

1. Có quy tắc phổ quát buộc giữ hoặc bỏ D không?
2. Nếu bỏ D đúng cách và thay C→D→E bằng C→E, số model/cạnh còn bao nhiêu?
3. Độ sâu của G khi đó là bao nhiêu theo cùng quy ước?
4. Độ sâu giảm có tự chứng minh thời gian thực thi tốt hơn không?
5. Những dữ kiện nào cần trước quyết định?

### Bài 6 — Phạm vi ảnh hưởng

Xác định tập model:

1. `fct_orders_core+`
2. `+mart_sales_by_tier`
3. `+fct_orders_core+`
4. `@fct_orders_core`

Giải thích vì sao B có hoặc không có trong từng tập liên quan. Lệnh nào phù hợp hơn khi muốn xây downstream của core trên schema model hoàn toàn mới?

### Bài 7 — Đường phụ thuộc và thời gian

Dùng thời gian giả định A=1, B=1, C=4, D=2, E=3, F=5, G=2 phút.

1. Tính tổng đường A→C→D→E→F→G.
2. Nếu có nhiều threads và B chạy song song với A, có thể hoàn tất G trong 10 phút chỉ nhờ tăng threads không?
3. Vì sao số cạnh dài nhất chưa đủ để chọn tối ưu?
4. Nếu mọi model table đổi thành view, có được kết luận công việc vật lý giảm tương ứng số bảng không?

### Bài 8 — Kế hoạch kiểm chứng một refactor

Đề xuất kế hoạch gồm:

- Nghĩa dữ liệu cần giữ.
- Cách xác nhận không còn vòng và không giấu cạnh.
- Kiểm tra schema mới.
- Grain, khóa, coverage và số liệu.
- Cách đo phạm vi tác động/hiệu năng.
- Ownership và interface.
- Xử lý model cũ hoặc lớp tương thích.
- Cách bảo đảm người đọc dùng output đã chấp nhận.

Không cần thực hiện thay đổi trên hệ thống thật để trả lời.

## 16. Hướng dẫn tự đối chiếu

### Đáp án bài 1

Một đường khép kín là:

```text
fct_orders_enriched
→ int_customer_order_metrics
→ dim_customers
→ fct_orders_enriched
```

Không có thứ tự topo nên tăng threads hoặc đổi thứ tự dòng lệnh không giải quyết.

Metrics cần customer_id, is_paid và paid_amount_vnd ở grain đơn. Các dữ kiện đó không cần hạng khách hàng. Tách core cho phép metrics đọc dữ kiện trước enrichment; fact enriched sau đó mới đọc dimension. Không còn cạnh từ enriched quay về nhánh tạo dimension.

### Đáp án bài 2

Bảy cạnh:

```text
A→C, C→D, D→E, B→E, C→F, E→F, F→G
```

Một thứ tự hợp lệ là A, B, C, D, E, F, G. A và B độc lập trong đồ thị model.

| Node | Fan-in | Fan-out |
|---|---:|---:|
| C | 1 | 2 |
| E | 2 | 1 |
| F | 2 | 1 |

G có độ sâu 5 theo đường A→C→D→E→F→G.

F thật sự đọc cả C và E. Có một đường gián tiếp khác không làm nhu cầu đọc C biến mất; xóa cạnh khai báo mà không sửa SQL là làm sai mô tả lineage.

### Đáp án bài 3

Core và enriched đều có 5 dòng. Tổng gốc là 330000 đồng; paid là 290000 đồng. C2 có hai đơn gốc nhưng một đơn paid; O4 cancelled đóng góp 0 vào paid.

C4 có ở dimension với số đơn paid 0, tổng 0 và standard. Nó không tạo dòng đơn giả ở fact.

Mart:

| Tier | Số đơn paid | Tiền paid, đồng |
|---|---:|---:|
| gold | 2 | 200000 |
| standard | 2 | 90000 |

Nếu C1 có hai dòng dimension, O1/O2 có thể nhân đôi khi join, làm sai grain và tổng. DAG không chu trình vẫn không bảo vệ khỏi lỗi chất lượng khóa.

### Đáp án bài 4

1. Che cạnh, có thể đọc trạng thái cũ hoặc nhầm môi trường; không sửa vòng logic.
2. Đổi cách thực thi/nhúng SQL, không phá cycle model hiện tại.
3. Giải cấu trúc nếu core có đúng dữ kiện và không phụ thuộc ngược dimension.
4. Chưa đủ thiết kế; phải xác định trạng thái đã công bố, cutoff/phiên bản, bootstrap và chính sách cập nhật.
5. Làm công cụ thấy quan hệ thật bị che; nếu nó tạo cycle thì vẫn phải sửa cấu trúc.
6. Có thể là hướng phù hợp khi yêu cầu thật sự là thuật toán lặp, với cơ chế và bằng chứng đầy đủ; không giả vờ dbt tự chạy model ref vòng đến hội tụ.

### Đáp án bài 5

Không có quy tắc phổ quát. Cần xét mục đích độc lập, tái sử dụng, owner, kiểm tra, chi phí và độ dễ đọc.

Nếu bỏ D và thay hai cạnh bằng C→E, còn 6 model và 6 cạnh. Độ sâu G còn 4: A→C→E→F→G.

Độ sâu giảm không tự chứng minh runtime giảm. Aggregate vẫn phải tính; engine có thể tối ưu khác nhau, materialization có thể thay đổi và tests/quan hệ sử dụng có thể khác.

Quyết định cần dữ kiện về consumer hiện tại/dự kiến, mức ổn định của chỉ tiêu, lợi ích kiểm tra độc lập, SQL biên dịch và số liệu vận hành. Không thêm hoặc xóa node chỉ để đạt một con số.

### Đáp án bài 6

| Biểu thức | Tập model |
|---|---|
| `fct_orders_core+` | C, D, E, F, G |
| `+mart_sales_by_tier` | A, B, C, D, E, F, G |
| `+fct_orders_core+` | A, C, D, E, F, G |
| `@fct_orders_core` | A, B, C, D, E, F, G |

B không phải tổ tiên/hậu duệ của C nên không có trong `+C+`. Nhưng E là hậu duệ C và cần B; `@C` bổ sung tổ tiên cần cho các hậu duệ.

Trên schema mới, `@fct_orders_core` hoặc chọn upstream của mart cuối giúp lấy đủ các model đầu vào của nhánh trong fixture. Source, quyền và trạng thái ingestion vẫn cần sẵn sàng.

### Đáp án bài 7

Tổng đường chính là 17 phút. Dưới những giả định thời gian đã cho, tăng threads không thể giảm đoạn phụ thuộc nối tiếp đó xuống 10 phút; cần thay đổi công việc hoặc chi phí trên đường, không chỉ số worker.

Số cạnh không chứa trọng số thời gian. Một đường ít cạnh nhưng một model rất chậm có thể là đường quan trọng trong đồ thị khác.

Đổi thành view có thể dời công việc tính toán sang truy vấn downstream/người đọc. Nó không tự giảm công việc vật lý tương ứng số table bị bỏ; cần xem SQL, plan, cache và số lần dùng.

### Đáp án bài 8

Một kế hoạch đủ rõ:

| Phần | Bằng chứng |
|---|---|
| Bất biến | Grain, paid policy, hạng hiện tại và oracle fixture |
| Topology | Cạnh trước/sau, đường vòng đã cắt, manifest đúng revision |
| Không giấu dependency | Ref/source đúng, không dùng tên relation để né cycle |
| Khả năng dựng mới | Build đủ nhánh trên schema riêng chưa có model |
| Chất lượng dữ liệu | Khóa, không orphan, không nhân dòng, tổng và từng trường hợp đại diện |
| Tác động | Tập upstream/downstream, consumer bên ngoài, nhu cầu backfill |
| Hiệu năng | Thời gian/chi phí và đường phụ thuộc quan trọng theo số liệu |
| Giao diện | Owner, cột/ý nghĩa, tương thích và kế hoạch đổi consumer |
| Dọn cũ | Danh sách người dùng đã chuyển, thời điểm bỏ lớp tương thích |
| Công bố | Cơ chế chỉ đưa bộ output đã được chấp nhận đến người đọc theo yêu cầu |

Không cần mọi dự án có cùng mức quy trình. Cần giữ đủ bằng chứng để biết refactor đã sửa cấu trúc mà vẫn giữ đúng dữ liệu và khả năng vận hành.

## 17. Câu hỏi tự kiểm tra khi đồ thị bắt đầu khó hiểu

- Một cạnh có đang kéo dữ liệu từ output giàu về một lớp lõi chỉ để lấy vài cột cơ bản không?
- Mỗi model có grain, owner và mục đích giải thích được không?
- Có trạng thái kỳ trước đang bị dùng mà không định danh kỳ/cutoff không?
- Những model dùng chung có cùng hợp đồng hay đang gom các nhu cầu không liên quan?
- Macro, hook, tên relation trực tiếp hoặc dự án khác có che phụ thuộc không?
- Số tầng tăng do ranh giới có ích hay do các bước chuyển tiếp không cần thiết?
- Việc thay đổi một node ảnh hưởng những output nào và có cần backfill không?
- Đồ thị logic, SQL biên dịch và runtime đo được có được xem cùng nhau không?

Giảm phụ thuộc vòng bắt đầu từ việc làm rõ dữ kiện nào cần có trước và tách những lớp đang trộn ý nghĩa. Giới hạn độ phức tạp tiếp tục bằng các giao diện có mục đích, mô tả phụ thuộc trung thực và kiểm chứng cả dữ liệu lẫn quá trình thực thi.
