# Xây dựng semantic layer và định nghĩa chỉ số dùng chung

Một tổ chức có thể có một kho dữ liệu rất tốt nhưng vẫn nhận được ba con số “doanh thu” khác nhau từ dashboard bán hàng, báo cáo tài chính và mô hình phân tích khách hàng. Một nhóm tính trước giảm giá, nhóm khác trừ khoản hoàn tiền; có nhóm dùng ngày tạo đơn, nhóm khác dùng ngày thanh toán. Kết quả không nhất thiết xuất phát từ SQL sai: **cùng một tên chỉ số nhưng được diễn giải theo những hợp đồng khác nhau**.

**Semantic layer** (lớp ngữ nghĩa) giúp công bố một hệ thống định nghĩa thống nhất về thực thể, chiều phân tích, phép đo và chỉ số, để nhiều consumer có thể yêu cầu dữ liệu theo cùng quy tắc nghiệp vụ. Bài này thuộc chương **Cung cấp dữ liệu** của module **DATA_ENGINEERING**. Nội dung gắn với thiết kế warehouse/lakehouse, pipeline batch/streaming, dbt, Spark, data contract, chất lượng, lineage và vận hành DataOps. Mọi tên bảng, quy tắc KPI và con số bên dưới đều là ví dụ giả định; không được xem là định nghĩa kế toán hay chính sách kinh doanh mặc định.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt semantic layer với bảng Gold, mô hình dbt, data catalog, metric store và lớp trình bày của BI.
2. Định nghĩa **entity, grain, dimension, measure, metric, time dimension** và các quan hệ join có kiểm soát.
3. Viết **metric contract** nêu công thức, bộ lọc, đơn vị, thời gian, phạm vi, owner, phiên bản và quy tắc dữ liệu đến muộn.
4. Phòng tránh fanout, double counting, tổng hợp sai tỷ lệ, cộng nhầm đơn vị tiền tệ và dùng sai lịch sử dimension.
5. Thiết kế kiểm thử ngữ nghĩa, phân quyền, lineage, CI/CD và theo dõi freshness/timeliness cho chỉ số dùng chung.
6. Xây dựng phương án phát hành và thay đổi metric không làm dashboard downstream âm thầm đổi nghĩa.

## 2. Semantic layer nằm ở đâu trong kiến trúc dữ liệu?

Một kiến trúc Data Engineering có thể có các lớp:

```mermaid
flowchart LR
    S["Nguồn / sự kiện / CDC"] --> B["Bronze<br/>Dữ liệu gốc"]
    B --> SI["Silver<br/>Chuẩn hóa + kiểm tra"]
    SI --> G["Gold<br/>Fact / dimension / marts"]
    G --> SL["Semantic layer<br/>Entity, dimensions, measures, metrics"]
    SL --> BI["Dashboard / BI"]
    SL --> API["Metric API / ứng dụng"]
    SL --> NB["Notebook / phân tích tự phục vụ"]
    C["Catalog + contracts<br/>Lineage + owner"] -.-> G
    C -.-> SL
    O["DataOps<br/>CI, tests, freshness, audit"] -.-> G
    O -.-> SL
```

Sơ đồ minh họa một mô hình phổ biến, **không bắt buộc mọi kiến trúc đều có ba lớp Bronze–Silver–Gold**. Semantic layer có thể sinh SQL tại thời điểm truy vấn, đọc từ bảng materialized hoặc cache kết quả. Vì thế, nó **không mặc nhiên là một tầng lưu trữ vật lý mới**.

| Khái niệm | Vai trò chính | Không thay thế được |
|---|---|---|
| **Gold/data mart** | Cung cấp fact/dimension đã làm sạch, mô hình hóa và tối ưu cho phục vụ | Thỏa thuận chung về một tên KPI nếu mỗi consumer vẫn tự viết công thức |
| **Semantic layer** | Định nghĩa thực thể, quan hệ, phép đo, metric, chiều và quy tắc truy vấn nhất quán | Chất lượng của dữ liệu nguồn, IAM ở warehouse, tính đúng đắn pipeline |
| **Data catalog** | Cho phép tìm kiếm, mô tả, phân loại, xác định owner và lineage | Engine tính metric hoặc kiểm thử kết quả metric |
| **Data contract** | Cam kết giao diện, ngữ nghĩa, chất lượng và vận hành giữa producer–consumer | Bản thân quy trình tính toán hoặc khả năng cấp quyền thực tế |
| **Metric store/metric API** | Đăng ký hoặc phục vụ metric theo định nghĩa được quản lý | Không tự bảo đảm join/cardinality được thiết kế đúng |
| **BI semantic model** | Có thể chứa logic metric trong một công cụ BI riêng | Không bảo đảm các công cụ BI khác dùng cùng định nghĩa nếu không chia sẻ hợp đồng |

Điểm thiết kế quan trọng: **lớp ngữ nghĩa cung cấp một ngôn ngữ chung cho người dùng dữ liệu**, còn warehouse/lakehouse và pipeline đảm bảo dữ liệu nền đúng, đủ và có thể truy xuất.

## 3. Sáu khái niệm cốt lõi

| Thuật ngữ | Giải thích | Ví dụ trong đơn hàng |
|---|---|---|
| **Entity – thực thể** | Đối tượng có danh tính được xác định rõ | `order` với khóa `order_id`; `customer` với `customer_id` |
| **Grain – độ hạt** | Một dòng đại diện cho điều gì, ở thời điểm/phạm vi nào | Một dòng cho **một đơn hàng**, khác một dòng cho **một sự kiện đơn** |
| **Dimension – chiều** | Thuộc tính dùng để lọc, nhóm và diễn giải chỉ số | `region_at_purchase`, `currency`, `business_date` |
| **Measure – phép đo nền** | Giá trị có thể tập hợp bằng quy tắc rõ ràng | Tổng `gross_amount` trên đơn đã thanh toán |
| **Metric – chỉ số nghiệp vụ** | Phép tính có tên, ý nghĩa, grain đo lường và hợp đồng sử dụng | `net_order_value`, `paid_order_count`, `average_order_value` |
| **Time dimension – chiều thời gian** | Mốc dùng để gán số liệu vào kỳ, thường cần timezone và quy tắc late data | `paid_business_date` theo `Asia/Ho_Chi_Minh` |

Ví dụ, `amount` là **cột số**, không tự nhiên là “doanh thu”. Phải biết nó là gross/net, đã trừ thuế hay chưa, có bao gồm đơn hủy không, thời gian nào và đồng tiền nào. Đồng thời, `customer_id` không phải dimension có thể tự do nhóm trong mọi ngữ cảnh nếu việc công bố vi phạm chính sách dữ liệu nhạy cảm.

### 3.1. Grain là điều kiện tiên quyết

So sánh ba bảng:

| Bảng | Grain | Khóa có thể dùng làm duy nhất | Dễ mắc lỗi |
|---|---|---|---|
| `fct_orders` | Một dòng / một đơn hàng | `order_id` | Đếm lại sau khi join dòng hàng |
| `fct_order_lines` | Một dòng / một dòng sản phẩm | `order_line_id` | Tổng tiền đơn hàng bị nhân lên theo số dòng |
| `fct_order_events` | Một dòng / một sự kiện trạng thái | `event_id` | Một đơn hàng có nhiều event nên `order_id` không duy nhất |

Không xây metric trước rồi mới đoán grain. Phải ghi rõ **grain của nguồn**, **grain của từng phép đo**, và **grain mà kết quả truy vấn sẽ được nhóm**. Độ hạt càng rõ, càng dễ kiểm tra join và duplicate.

### 3.2. Phép đo cộng được hay không?

Các loại thường gặp:

- **Additive:** có thể cộng trên các chiều hợp lệ. Ví dụ số tiền theo đơn *có cùng đồng tiền và cùng quy ước thời gian* có thể cộng theo khu vực/ngày.
- **Semi-additive:** cộng được theo một số chiều nhưng không theo các chiều khác. Ví dụ số dư tài khoản cuối ngày có thể cộng giữa tài khoản tại cùng thời điểm, nhưng **không cộng số dư của nhiều ngày** để ra “số dư tháng”.
- **Non-additive:** tỷ lệ và giá trị trung bình thường không được cộng; muốn tổng hợp phải tính lại từ **tử số và mẫu số**. Ví dụ trung bình giá trị đơn hàng giữa các vùng cần lấy tổng giá trị chia tổng số đơn, không lấy trung bình đơn giản của các AOV vùng.

Một semantic layer tốt cần khai báo **aggregation behavior**, không chỉ công thức SQL.

## 4. Thiết kế hợp đồng chỉ số dùng chung

Một metric chỉ có thể dùng chung đáng tin cậy nếu có đủ thông tin để consumer hiểu và kiểm thử:

| Thuộc tính | Cần ghi gì? | Câu hỏi kiểm chứng |
|---|---|---|
| **ID và tên hiển thị** | Định danh ổn định, tên, mô tả ngắn | Hai báo cáo dùng cùng ID có cùng nghĩa không? |
| **Business owner và technical owner** | Ai phê duyệt nghĩa, ai bảo trì mã/serving | Ai quyết định khi dữ liệu mâu thuẫn? |
| **Nguồn và grain** | Dataset, version, fact/event grain và khóa | Một đơn có bị đếm nhiều lần sau join không? |
| **Tử số / mẫu số / phép tổng hợp** | Công thức, điều kiện tính, xử lý `NULL` | Có cộng đúng tiền và tổng hợp tỷ lệ đúng không? |
| **Time semantics** | Event time, payment time, business date, timezone và cửa sổ | Một giao dịch lúc 23:30 UTC thuộc ngày nào? |
| **Bộ lọc hợp lệ** | Status, loại giao dịch, vùng, sản phẩm, phạm vi hoàn tiền | Có bỏ đơn hủy hay test record không? |
| **Đơn vị** | Currency, scale, conversion và chính sách làm tròn | Có cộng nhầm USD với VND không? |
| **Dimensions được cho phép** | Danh sách chiều/grouping và quan hệ liên quan | Có fanout hoặc lộ dữ liệu khi drill-down không? |
| **Freshness và revision** | Deadline/SLO, kỳ chốt, late data, snapshot/as-of | KPI có thể thay đổi sau khi công bố không? |
| **Quality & access** | Rule critical, quyền hàng/cột, phân loại dữ liệu | Metric được nhìn bởi đúng đối tượng không? |
| **Change policy** | Phiên bản, deprecation, consumer impact, rollback | Thay denominator có phải breaking change không? |

**Ví dụ quy ước:** thay vì đặt tên chung chung `revenue`, có thể công bố `net_order_value_usd` và diễn giải đây là *giá trị thuần của các đơn đã thanh toán sau giảm giá và hoàn tiền tích lũy tại snapshot*, **không mặc nhiên là doanh thu ghi nhận theo chuẩn kế toán**. Nếu Finance cần doanh thu được ghi nhận theo chuẩn riêng, hãy tạo metric khác với hợp đồng và owner phù hợp.

### 4.1. Bản đặc tả metric bằng YAML minh họa

Đoạn sau là **định dạng đặc tả nội bộ giả định**, không phải cú pháp chạy trực tiếp của dbt Semantic Layer hoặc một sản phẩm BI cụ thể:

```yaml
metric_id: net_order_value_usd
version: 1.0.0
label: "Giá trị đơn hàng thuần (USD)"
business_owner: commerce-finance
technical_owner: analytics-engineering
source_model: fct_orders_financial
source_grain: one_row_per_order
entity_key: order_id
eligible_rows: "paid_at_utc IS NOT NULL"
measure:
  expression: "gross_amount - discount_amount - refund_amount_total"
  aggregation: sum
unit: USD
time_dimension: paid_business_date
timezone: Asia/Ho_Chi_Minh
allowed_dimensions:
  - region_at_purchase
  - product_channel
quality_gates:
  - order_id_unique
  - paid_business_date_not_null_for_paid_orders
  - monetary_fields_nonnegative
  - refund_not_exceed_net_paid_amount
revision_policy: "Refunds update historical order cohorts; every release has snapshot/as_of"
access_policy: finance_approved_aggregate
data_slo: "Publish only after critical checks; target 08:00 local time"
```

Ý nghĩa các field cần chuyển thành policy và kiểm thử thật. Riêng `refund_not_exceed_net_paid_amount` trong ví dụ sẽ được kiểm tra dưới giả định **không có khoản hoàn vượt giá trị thanh toán sau giảm giá**; nếu nghiệp vụ có phí/adjustment đặc biệt, điều kiện phải được điều chỉnh và phê duyệt.

## 5. Ví dụ xuyên suốt: bộ chỉ số bán hàng thống nhất

Giả sử Gold có bảng `fct_orders_financial`, **một dòng cho một `order_id`**, được cập nhật từ nguồn đơn hàng và các khoản hoàn tiền. Tất cả tiền đã được chuẩn hóa thành **USD**, số liệu dùng giá trị decimal, chưa cần chuyển tỷ giá.

| Cột | Nghĩa và ràng buộc trong ví dụ |
|---|---|
| `order_id` | Duy nhất, không null; grain của bảng |
| `paid_at_utc` | Thời điểm thanh toán thành công; `NULL` nếu chưa thanh toán |
| `paid_business_date` | Ngày kinh doanh theo `Asia/Ho_Chi_Minh`, chỉ áp dụng cho đơn đã thanh toán |
| `region_at_purchase` | Vùng tại thời điểm thanh toán, không tự thay đổi theo địa chỉ hiện tại |
| `currency` | `USD` trong toàn bộ ví dụ |
| `gross_amount` | Giá trị trước giảm giá, chưa xét hoàn tiền |
| `discount_amount` | Tổng giảm giá áp dụng vào đơn |
| `refund_amount_total` | Tổng hoàn tiền được ghi nhận **tính đến snapshot đang phục vụ** |

**Giả định nghiệp vụ học tập:** một đơn có `paid_at_utc` khác null được tính vào số đơn thanh toán dù sau đó hoàn tiền toàn phần. Tổng hoàn tiền không vượt quá `gross_amount - discount_amount`; các giá trị tiền đều không âm. KPI này đo **net order value quy về ngày thanh toán**, không đo luồng tiền thực thu hoặc doanh thu kế toán theo ngày phát sinh refund.

### 5.1. Các phép đo và metric

| Metric ID | Định nghĩa | Quy tắc tổng hợp |
|---|---|---|
| `paid_order_count` | Số đơn có `paid_at_utc IS NOT NULL` | Đếm **đơn** tại grain `order_id` |
| `gross_order_value_usd` | Tổng `gross_amount` của đơn đã thanh toán | `SUM`, cùng USD |
| `discount_value_usd` | Tổng `discount_amount` của đơn đã thanh toán | `SUM` |
| `refund_value_usd` | Tổng `refund_amount_total` của đơn đã thanh toán, tại snapshot | `SUM` |
| `net_order_value_usd` | Tổng (`gross_amount - discount_amount - refund_amount_total`) của đơn đã thanh toán | `SUM` |
| `average_order_value_usd` (AOV) | `net_order_value_usd / paid_order_count` | **Tính từ tổng tử số và mẫu số**, không trung bình AOV nhóm |

Chỉ số `refund_value_usd` ở đây gán refund về **cohort ngày đơn được thanh toán**, không phải ngày refund xảy ra. Nếu cần “refund trong ngày”, phải định nghĩa một metric khác trên **fact giao dịch hoàn tiền** với `refunded_at` làm time dimension. Hai metric không thể dùng thay thế nhau.

### 5.2. SQL tính metric từ một grain an toàn

Đoạn SQL dưới đây dùng cú pháp `ref` của dbt và các biểu thức SQL thông dụng; cột `paid_business_date` đã được chuẩn hóa upstream để tránh phụ thuộc cú pháp timezone của từng warehouse:

```sql
WITH paid_orders AS (
    SELECT
        order_id,
        paid_business_date,
        region_at_purchase,
        currency,
        gross_amount,
        discount_amount,
        refund_amount_total
    FROM {{ ref('fct_orders_financial') }}
    WHERE paid_at_utc IS NOT NULL
)
SELECT
    paid_business_date,
    region_at_purchase,
    currency,
    COUNT(*) AS paid_order_count,
    SUM(gross_amount) AS gross_order_value,
    SUM(discount_amount) AS discount_value,
    SUM(refund_amount_total) AS refund_value,
    SUM(gross_amount - discount_amount - refund_amount_total)
        AS net_order_value,
    SUM(gross_amount - discount_amount - refund_amount_total)
        / NULLIF(COUNT(*), 0) AS average_order_value
FROM paid_orders
GROUP BY
    paid_business_date,
    region_at_purchase,
    currency;
```

`COUNT(*)` đúng ở đây **chỉ vì** `fct_orders_financial` được kiểm thử duy nhất theo `order_id`. Không thay `SUM` bằng một công thức tương đương có rounding khác mà chưa thống nhất cách làm tròn và độ chính xác decimal. `NULLIF` tránh chia cho 0; metric contract phải quyết định trả `NULL` hay giá trị khác khi không có đơn hợp lệ, **không âm thầm đổi `NULL` thành 0** nếu 0 mang nghĩa nghiệp vụ khác.

SQL này tạo một aggregate theo ngày/vùng/currency để minh họa. Semantic layer có thể sinh truy vấn động theo những dimensions được công bố thay vì luôn materialize mọi tổ hợp dimension.

### 5.3. Dữ liệu minh họa và kết quả kỳ vọng

Giả sử cùng một `paid_business_date = 2026-12-15`, cùng currency USD, snapshot đã chứa toàn bộ refund được ghi nhận đến thời điểm chốt:

| `order_id` | Vùng | Đã thanh toán? | Gross | Discount | Refund tích lũy | Net được tính |
|---|---|---|---:|---:|---:|---:|
| O-101 | North | Có | 100 | 10 | 0 | 90 |
| O-102 | North | Có | 200 | 20 | 30 | 150 |
| O-103 | South | Không (đã hủy trước khi thanh toán) | 50 | 0 | 0 | *Loại khỏi metric* |
| O-104 | South | Có | 80 | 0 | 80 | 0 |

Tính trên ba đơn đã thanh toán:

```text
paid_order_count        = 3
gross_order_value_usd   = 100 + 200 + 80 = 380
discount_value_usd      = 10 + 20 + 0   = 30
refund_value_usd        = 0 + 30 + 80   = 110
net_order_value_usd     = 380 - 30 - 110 = 240
average_order_value_usd = 240 / 3 = 80
```

Theo vùng:

| Vùng | Số đơn paid | Net USD | AOV USD |
|---|---:|---:|---:|
| North | 2 | 240 | 120 |
| South | 1 | 0 | 0 |
| **Toàn hệ thống** | **3** | **240** | **80** |

**Không lấy** (`120 + 0`) / 2 = `60` để suy ra AOV toàn hệ thống: hai vùng có mẫu số khác nhau. Phải cộng lại **net value = 240** và **số đơn = 3** rồi tính `240/3 = 80`.

## 6. Join và fanout: lỗi phổ biến nhất của metric

Giả sử `fct_orders_financial` một dòng/đơn, còn `fct_order_lines` có **nhiều dòng/đơn**. Với O-101 có hai dòng sản phẩm, O-102 có một, O-104 có một. Nếu nối bảng dòng hàng rồi cộng `net_order_value` từ bảng đơn:

```sql
-- Ví dụ CỐ Ý SAI khi cộng số tiền cấp đơn sau join one-to-many.
SELECT SUM(o.gross_amount - o.discount_amount - o.refund_amount_total)
FROM fct_orders_financial AS o
JOIN fct_order_lines AS l
  ON o.order_id = l.order_id
WHERE o.paid_at_utc IS NOT NULL;
```

Giá trị O-101 bằng 90 bị tính **hai lần**. Kết quả sai thành `90 + 90 + 150 + 0 = 330`, thay vì `240`. `COUNT(*)` cũng biến từ 3 thành 4. Dùng `COUNT(DISTINCT order_id)` có thể chữa **số đơn** nhưng **không chữa** phép cộng số tiền đã bị nhân; thêm `DISTINCT` tùy tiện không phải giải pháp tổng quát.

### 6.1. Khai báo quan hệ và cardinality

| Quan hệ | Kỳ vọng | Kiểm tra cần có |
|---|---|---|
| `orders → order_lines` | Một–nhiều | Dòng hàng có `order_id` hợp lệ; aggregate dòng hàng trước khi gắn measure cấp đơn |
| `orders → customers_current` | Nhiều–một nếu customer dim thật sự duy nhất | `customer_id` duy nhất tại thời điểm dùng; xem xét SCD |
| `orders → refund_events` | Một–nhiều | Aggregate refund theo `order_id` trước khi join về fact đơn |
| `orders → calendar` | Nhiều–một | Một dòng cho mỗi ngày và khóa ngày nhất quán |

Biện pháp:

1. **Công bố grain và entity keys** cho từng semantic model.
2. **Chỉ cho phép đường join đã kiểm chứng** theo cardinality được hỗ trợ.
3. **Pre-aggregate về grain chung** trước khi tính measure, hoặc dùng cơ chế chống fanout được engine semantic hỗ trợ và kiểm thử.
4. Khi join đa fact như Orders và Refund Events, xác định thời gian và khóa liên kết, tránh nhân chéo hai quan hệ một–nhiều.
5. So sánh metric sau join với baseline không join trên fixture có quan hệ 1–N và dữ liệu thực đại diện.

Không phải semantic layer nào cũng tự giải quyết fanout trong mọi kiểu query. Muốn bảo vệ kết quả, phải kết hợp đặc tả quan hệ, quy tắc SQL sinh ra, data tests và truy vấn kiểm chứng.

### 6.2. Nguyên tắc một dòng tại một grain

Giả sử refund là sự kiện riêng, trước hết tính tổng theo `order_id`:

```sql
WITH refund_by_order AS (
    SELECT
        order_id,
        SUM(refund_amount) AS refund_amount_total
    FROM silver.refund_events
    WHERE refund_state = 'settled'
    GROUP BY order_id
)
SELECT
    o.order_id,
    o.gross_amount,
    o.discount_amount,
    COALESCE(r.refund_amount_total, 0) AS refund_amount_total
FROM silver.orders AS o
LEFT JOIN refund_by_order AS r
  ON o.order_id = r.order_id;
```

Ví dụ giả định `silver.orders` có đúng một dòng cho mỗi đơn, `refund_events` không bị duplicate theo event ID và các refund đã settled đủ điều kiện. `COALESCE(...,0)` **chỉ hợp lệ nếu không có refund thật sự nghĩa là 0**, không dùng để che lỗi thiếu nguồn refund. Bước này phải chờ/quy định trạng thái hoàn tất của dữ liệu refund, kiểm tra đối soát, và gắn snapshot/as-of.

## 7. Time semantics và dimension thay đổi theo thời gian

Chỉ số thường mâu thuẫn không phải do công thức cộng, mà do **kỳ thời gian và dimension lịch sử** khác nhau.

### 7.1. Những mốc thời gian không thay thế cho nhau

| Mốc | Ý nghĩa | Ví dụ câu hỏi |
|---|---|---|
| `created_at` | Khi đơn được tạo | Bao nhiêu đơn được tạo ngày hôm qua? |
| `paid_at` | Khi thanh toán hoàn tất | Giá trị đơn đã trả tiền theo ngày thanh toán? |
| `event_time` | Khi một thay đổi nghiệp vụ xảy ra | Bao nhiêu sự kiện hoàn tiền xảy ra hôm nay? |
| `ingested_at` | Khi dữ liệu tới hệ thống | Nguồn bị chậm hoặc mất gói ở thời điểm nào? |
| `published_at` | Khi snapshot metric được công bố | Người dùng BI nhìn thấy phiên bản nào lúc 08:00? |

Trong hợp đồng ví dụ, `paid_business_date` được tính bằng cách chuyển `paid_at_utc` sang `Asia/Ho_Chi_Minh` rồi lấy phần ngày. Một thanh toán lúc `2026-12-15T18:30:00Z` rơi vào **01:30 ngày 16/12/2026** theo giờ Việt Nam, nên thuộc kỳ **16/12**, không phải 15/12. Phải dùng cùng logic timezone trong Spark/dbt, semantic layer và filter BI.

### 7.2. SCD Type 2 và chiều tại thời điểm giao dịch

Giả sử khách hàng chuyển từ vùng North sang South ngày 16/12. Nếu dashboard tính “doanh thu theo vùng **tại thời điểm mua**” nhưng join đơn của 15/12 với bảng `dim_customers_current`, các đơn lịch sử có thể bị ghi nhận vào vùng South.

Hai cách hợp lệ tùy mục đích:

- **Lưu `region_at_purchase` trên fact** theo dữ liệu nguồn đã được kiểm chứng.
- Dùng **SCD Type 2** và temporal join theo hiệu lực: `valid_from <= paid_at < valid_to` (hoặc theo quy ước end-exclusive tương ứng). Đảm bảo các khoảng hiệu lực của cùng khách hàng không chồng lấn và chỉ khớp một dòng.

Nếu phân tích muốn biết “doanh thu lịch sử của khách hàng theo **vùng hiện tại**”, đó là một metric hoặc dimension interpretation **khác**, cần ghi rõ. Không để một dashboard tự đổi giữa hai ngữ nghĩa khi bảng dimension được cập nhật.

### 7.3. Late events, refund và snapshot

Khi refund của đơn ngày 15/12 chỉ được ghi nhận ngày 20/12:

- **Cohort net value** của ngày 15/12 có thể giảm ở snapshot ngày 20/12, vì metric gán refund về ngày thanh toán gốc.
- **Daily refund cashflow** của ngày 20/12 sẽ tăng, vì metric này gán refund về `refunded_at`.
- Một báo cáo đã **chốt kỳ** có thể áp dụng chính sách correction/restatement riêng. Lúc đó phải công bố phiên bản snapshot hoặc quy tắc khóa sổ, không tự thay lại giá trị lịch sử đã chốt nếu hợp đồng không cho phép.

Consumer cần biết metric là **as-of now**, **as-of snapshot** hay **frozen final**. Việc chỉ truyền `date=2026-12-15` mà không có thông tin revision có thể khiến cùng request trả các giá trị khác nhau qua thời gian.

## 8. Conformed dimensions, nhiều nguồn và currency

Khi kết hợp Orders, Payments và Marketing, semantic layer cần các chiều có nghĩa thống nhất (*conformed dimensions*), ví dụ:

- `date`: lịch ngày kinh doanh, múi giờ và week-start được thống nhất.
- `region`: danh mục vùng và lịch sử thay đổi vùng được quản lý.
- `channel`: mapping kênh quảng cáo/bán hàng, xử lý giá trị `unknown` rõ ràng.
- `customer`: định danh được nối giữa nguồn, có quyền truy cập và chính sách bảo mật phù hợp.

**Không ép mọi domain dùng một định nghĩa nếu chúng đo những sự kiện khác nhau.** “Đơn đã thanh toán” và “giao dịch thu tiền thành công” có thể chênh nhau vì split payment, refund hoặc xử lý ngoại lệ; cần giải thích quan hệ và phép đối soát thay vì chọn một tên “revenue” duy nhất cho tất cả.

### 8.1. Cộng tiền khác đồng tiền là lỗi ngữ nghĩa

Nếu dữ liệu có USD, VND và EUR, công thức `SUM(amount)` chung không có nghĩa kinh tế. Có hai lựa chọn rõ:

1. **Giữ nguyên currency dimension:** chỉ cộng/tính AOV trong từng currency; cấm tạo grand total tiền của nhiều currency.
2. **Chuẩn hóa về reporting currency:** định nghĩa tỷ giá, nguồn FX rate, thời điểm hiệu lực, chiều chuyển đổi, rounding, xử lý khi thiếu rate và owner. Bảng tỷ giá có grain theo đồng tiền/cặp tiền–ngày hoặc thời điểm, join phải có cardinality đúng.

Metric `net_order_value_usd` trong ví dụ **chỉ được dùng** khi toàn bộ fact đã chuẩn hóa và kiểm thử ở USD. Không nên tự động quy `NULL currency` thành USD.

### 8.2. Một metric chỉ số lượng và một metric tỷ lệ

Ví dụ tỷ lệ thanh toán thành công có thể định nghĩa:

```text
payment_success_rate
  = successful_payment_attempts / eligible_payment_attempts
```

Phải định nghĩa **attempt** (một lần thử hay một đơn?), trạng thái nào là `successful`, loại nào là `eligible`, cách xử lý retry và trường hợp thiếu trạng thái. Khi tổng hợp nhiều khu vực, phải **cộng successful attempts và eligible attempts**, rồi chia; không cộng hay lấy trung bình đơn giản các tỷ lệ khu vực. Nêu đơn vị phần trăm và quy tắc chia 0.

## 9. Triển khai semantic layer bằng dbt và warehouse

Có nhiều phương án triển khai, với mức độ tái sử dụng và quản trị khác nhau:

| Phương án | Cách hoạt động | Ưu điểm | Rủi ro/điểm cần kiểm tra |
|---|---|---|---|
| **Central metric definitions + query engine** | Semantic engine sinh SQL động từ entity/measure/metric | Một định nghĩa có thể phục vụ nhiều client | Hỗ trợ join, version, access, time-spine và khả năng tích hợp phụ thuộc sản phẩm |
| **Gold marts/views có hợp đồng** | Công bố SQL view/bảng aggregate chuẩn cho consumer | Dễ dùng với SQL/BI, quản lý query plan rõ | Cần quản lý nhiều grain/dimension, tránh nhân bản công thức khi thêm báo cáo |
| **BI-native semantic model** | Metric/relationship được quản lý bên trong BI tool | Trải nghiệm người dùng BI tiện lợi | Các công cụ khác có thể tái tạo logic khác nếu không chia sẻ contract |
| **Hybrid** | Gold cung cấp fact/dimension; semantic layer định nghĩa metric; cache/marts cho workload nóng | Linh hoạt giữa nhất quán và hiệu năng | Nhiều lớp cache có thể lệch freshness/version nếu thiếu kiểm soát |

Trong hệ sinh thái **dbt**, model SQL, source, data tests, documentation và lineage cung cấp nền tảng để xây semantic models và metrics qua các khả năng semantic/metric hiện có của phiên bản triển khai. Cú pháp và tính năng của dbt Semantic Layer/MetricFlow thay đổi theo phiên bản, adapter và cấu hình; **không coi YAML metric nội bộ ở mục 4 là file cấu hình dbt hợp lệ**.

### 9.1. dbt model có grain và test rõ

Ví dụ model Gold `fct_orders_financial` đã được tạo ở grain một dòng/đơn, có thể khai báo test nền tảng:

```yaml
version: 2

models:
  - name: fct_orders_financial
    description: "Một hàng cho một order_id; refund tích lũy tại snapshot."
    columns:
      - name: order_id
        data_tests:
          - not_null
          - unique
      - name: currency
        data_tests:
          - not_null
          - accepted_values:
              arguments:
                values: ["USD"]
      - name: gross_amount
        data_tests:
          - not_null
      - name: discount_amount
        data_tests:
          - not_null
      - name: refund_amount_total
        data_tests:
          - not_null
```

**Lưu ý phiên bản:** cấu trúc `accepted_values.arguments` và một số key của generic data tests có thể khác giữa các phiên bản dbt; ví dụ trên mô tả ý định kiểm thử và cần đối chiếu với phiên bản dbt/adapter của dự án. Các test `not_null`/`unique` **không đủ** kiểm tra số tiền không âm, số refund hợp lệ, grain thực hay tính đúng của metric.

### 9.2. Singular test kiểm tra tính hợp lệ của số tiền

```sql
-- tests/assert_financial_amount_bounds.sql
-- dbt singular test: trả về các dòng vi phạm.
SELECT order_id
FROM {{ ref('fct_orders_financial') }}
WHERE gross_amount < 0
   OR discount_amount < 0
   OR refund_amount_total < 0
   OR discount_amount > gross_amount
   OR refund_amount_total > gross_amount - discount_amount
   OR (paid_at_utc IS NOT NULL AND paid_business_date IS NULL);
```

Nếu bảng có `NULL` ở số tiền, generic `not_null` ở phía trên phải bắt lỗi. Test ràng buộc này áp dụng đúng các giả định của ví dụ; không mặc định mọi mô hình kế toán đều cấm số âm, refund lớn hoặc adjustments. Phải tách các tình huống hợp lệ và mô tả business rule trước khi viết check.

### 9.3. Semantic layer không thể tự sửa dữ liệu sai

Nếu producer phát `order_id` trùng, việc layer định nghĩa `SUM` đúng vẫn có thể đếm trùng. Nếu nguồn thanh toán đến muộn, cached metric sẽ vẫn cũ đến khi refresh; nếu lineage thiếu, rất khó biết metric đã bị ảnh hưởng. Do đó cần **quality gate ở upstream**, contract test ở semantic layer và các bằng chứng phục vụ consumer.

## 10. Khả năng phục vụ: truy vấn động, pre-aggregation và cache

Thiết kế serving phải cân bằng độ linh hoạt, thời gian phản hồi, chi phí và độ mới:

| Phương án | Phù hợp | Đánh đổi |
|---|---|---|
| **Sinh SQL động từ semantic model** | Nhiều chiều phân tích, thay đổi yêu cầu thường xuyên | Có thể tốn compute cho join/aggregate lớn |
| **Bảng Gold aggregate theo ngày/vùng** | Dashboard có group-by và bộ lọc ổn định, truy vấn lặp lại nhiều | Tăng số bảng và công bảo trì; không phục vụ mọi tổ hợp chiều |
| **Materialized view/aggregate table** | Truy vấn nóng được engine hỗ trợ refresh hiệu quả | Refresh/maintenance và giới hạn định nghĩa tùy engine |
| **Result cache** | Lặp lại chính cùng request/snapshot | Cần invalidation đúng khi source hoặc metric version thay đổi |
| **Metric API** | Nhiều ứng dụng không muốn tự viết SQL | Cần kiểm soát schema đáp ứng, phân quyền, rate limit, version và SLO |

### 10.1. Khóa cache phải có ngữ nghĩa

Một cache key không nên chỉ gồm `metric_id + date` nếu giá trị còn phụ thuộc:

- Metric definition version và contract version.
- Dimension filters, granularity và timezone.
- Snapshot/as-of/data interval và trạng thái refresh.
- Vai trò/quyền truy cập (hoặc tenant) nếu row-level security ảnh hưởng tập dữ liệu.

**Không chia sẻ kết quả cache giữa hai vai trò có quyền khác nhau** nếu cache chưa được thiết kế để cô lập dữ liệu theo security context. Refresh upstream phải cập nhật/invalidate cache theo cách có thể truy vết, tránh dashboard cũ trong khi API mới hiển thị số khác.

### 10.2. Aggregate có thể sai khi dimension cần đổi theo lịch sử

Nếu tạo bảng doanh thu theo vùng hiện tại và ngày, rồi khách hàng chuyển vùng, việc re-aggregate có thể thay đổi các kỳ lịch sử mà consumer không mong đợi. Trước khi precompute, cần chọn chiều **tại thời điểm giao dịch** hay **hiện tại**, xác định key/phiên bản SCD và quy tắc snapshot. Chi phí tính lại không chỉ đến từ số dòng, mà còn từ số dimension được vật chất hóa.

## 11. Quyền truy cập, truy xuất nguồn gốc và kiểm toán

Semantic layer là một **giao diện truy cập dữ liệu**; phải tích hợp bảo mật chứ không được coi là nơi miễn kiểm soát.

- **Identity và authorization:** người dùng hoặc workload chỉ truy vấn những metric/dimensions được cấp; semantic API phải chuyển quyền xuống engine hoặc áp kiểm soát tương đương, không dùng một tài khoản toàn quyền để bỏ qua policy nguồn.
- **Row-level và column-level security:** ví dụ quản lý vùng North chỉ thấy dữ liệu vùng North; số liệu theo `customer_id` có thể yêu cầu quyền cao hơn báo cáo tổng hợp.
- **Data minimization:** không cho phép drill-down tới email, số điện thoại hoặc số đơn chi tiết chỉ vì KPI tổng hợp có thể tính được.
- **Small-group disclosure:** kết quả aggregate của nhóm rất nhỏ có thể tiết lộ dữ liệu nhạy cảm. Cân nhắc quy tắc suppression/threshold được Governance phê duyệt.
- **Audit:** lưu ai truy vấn, metric ID/version, dimensions, phạm vi dữ liệu, thời gian, resource và kết quả chính sách; không ghi tràn dữ liệu cá nhân vào log.
- **Lineage:** từ metric đi ngược qua semantic model → Gold fact/dimension → Silver/nguồn. Khi upstream lỗi, phải xác định được metric và consumer bị tác động.

Việc khai báo `access_policy` trong một file metadata không tự thực thi giới hạn đọc. Cần kiểm thử bằng identity thực, bao gồm **negative tests** (người không có quyền phải bị từ chối) và kiểm tra kết quả cache không vượt phạm vi người dùng.

## 12. CI/CD, phiên bản và kiểm thử ngữ nghĩa

Chỉ số dùng chung là một sản phẩm có người sử dụng; thay đổi công thức hoặc chiều có thể nguy hiểm tương đương thay đổi API.

### 12.1. Phân loại thay đổi

| Thay đổi | Rủi ro | Cách xử lý |
|---|---|---|
| Sửa mô tả không đổi nghĩa | Thường không breaking | Review tài liệu, cập nhật catalog |
| Thêm dimension được kiểm chứng không làm fanout | Có thể tương thích | Test join cardinality, access và metric totals trước/sau |
| Thêm metric mới | Thường tương thích | Gắn owner, version, chất lượng và giới hạn quyền |
| Đổi denominator của AOV/tỷ lệ | **Breaking về ngữ nghĩa** | Metric/version mới, đối soát, thông báo consumer |
| Đổi time dimension từ `paid_at` sang `created_at` | **Breaking** | Không silently overwrite metric cũ |
| Đổi USD thành VND nhưng giữ nguyên tên | **Breaking nghiêm trọng** | Metric khác và đơn vị rõ, quy tắc tỷ giá |
| Chuyển từ vùng tại thời điểm mua sang vùng hiện tại | **Breaking** cho phân tích lịch sử | Dimension/metric mới hoặc migration có phê duyệt |
| Thay đổi nguồn fact nhưng cam kết giữ nghĩa | Có điều kiện | Regression test, reconciliation và kiểm chứng SLO |
| Thay retention/snapshot/revision policy | Có thể breaking về vận hành | Kiểm tra dashboard, cache, backfill và quyền |

Một quy ước version có thể là **MAJOR.MINOR.PATCH**, nhưng nhãn version không tự bảo đảm tính tương thích. Cần nêu **cụ thể consumer nào** và **kỳ dữ liệu nào** được hỗ trợ. Khi phá vỡ, có thể công bố song song `metric_v1` và `metric_v2`, thiết lập thời hạn deprecation, review các dashboard phụ thuộc rồi mới ngừng v1.

### 12.2. Bộ kiểm thử tối thiểu

| Loại test | Nội dung | Điều kiện PASS |
|---|---|---|
| **Schema & grain** | `not_null`, `unique` theo key, type, dimension key | Mỗi fact có grain đúng, join key hợp lệ |
| **Referential/cardinality** | Join fact với dimension, SCD temporal join | Không có nhiều bản dimension trùng hiệu lực |
| **Metric unit tests** | Fixture đã biết gross/discount/refund/paid | Đúng net, count, AOV kể cả `0` và `NULL` |
| **Fanout regression** | Thêm order lines/refund events và query theo chiều mới | Tổng cấp đơn không bị nhân |
| **Aggregate invariance** | So sánh metric tổng với tổng metric từ các nhóm hợp lệ | Tử số, mẫu số khớp; không lấy trung bình ratio |
| **Time semantics** | UTC sát nửa đêm, DST nếu khu vực có, late event | Gán đúng kỳ và snapshot/as-of |
| **Currency & units** | Hai đồng tiền, thiếu FX rate, rounding | Không cộng chéo currency sai hoặc convert vô căn cứ |
| **Permission tests** | Identity khác quyền, row/column policy, cache | Không rò kết quả ngoài phạm vi |
| **Data reconciliation** | So sánh Gold/semantic với nguồn hoặc bảng chuẩn | Sai lệch nằm trong ngưỡng được chủ sở hữu duyệt |
| **Freshness/SLO** | Snapshot mới và thời hạn dữ liệu đến | Chỉ publish metric bản mới sau quality gate |

### 12.3. Pipeline phát hành gợi ý

```mermaid
flowchart TD
    PR["PR thay semantic definition"] --> L["Lint + schema validation"]
    L --> T["Metric fixtures + grain + join tests"]
    T --> R["Regression: old vs new + consumer impact"]
    R --> S["Security + lineage + owner review"]
    S --> ST["Staging benchmark + snapshot reconciliation"]
    ST --> D{"Breaking hay thay đổi vận hành nhạy cảm?"}
    D -- Có --> V["Version song song + thông báo/migrate"]
    D -- Không --> P["Phê duyệt deploy"]
    V --> P
    P --> PUB["Publish metric definition + metadata"]
    PUB --> OBS["Theo dõi freshness, chất lượng, latency, usage"]
```

Quy trình này có thể được thực thi bằng Git-based DataOps và CI/CD. Nên lưu commit, artifact/semantic definition version, query engine version, dữ liệu fixture, snapshot được đối soát, người duyệt và kết quả phép đo. Không tự publish metric từ PR chưa kiểm thử chỉ vì câu SQL compile thành công.

## 13. Vận hành semantic layer như một sản phẩm dữ liệu

Một metric phục vụ nhiều consumer cần có **hợp đồng vận hành**:

| SLI/SLO | Ví dụ giả định | Trách nhiệm |
|---|---|---|
| **Freshness** | Snapshot được phục vụ phản ánh dữ liệu đầu vào đến kỳ nào | Data Engineering + data owner |
| **Timeliness** | Metric Gold đã đạt critical tests và sẵn sàng trước hoặc đúng 08:00 theo giờ doanh nghiệp | Pipeline owner + semantic owner |
| **Query latency** | P95 thời gian trả kết quả dưới ngưỡng do consumer thống nhất | Semantic/API và warehouse owner |
| **Availability** | Tỷ lệ request hợp lệ được xử lý thành công | Platform/SRE + người vận hành semantic service |
| **Correctness** | Bộ kiểm thử metric, đối soát tổng, không có fanout | Analytics Engineering + business owner |
| **Security** | Không có truy cập vượt chính sách đã duyệt | Security/Governance + platform |

**Phân biệt lỗi truy vấn và lỗi dữ liệu:** semantic engine có thể hoạt động bình thường nhưng Gold chưa được cập nhật; API trả giá trị cache nhanh không chứng minh dữ liệu mới hoặc đúng. Consumer nên nhận được các trường như `metric_version`, `data_as_of`, `snapshot_id` và `quality_status` (hoặc truy cập được metadata tương đương) tùy giao diện.

### 13.1. Khi dashboard số liệu không khớp

Runbook:

1. **So sánh yêu cầu:** metric ID/version, filter, dimension, time granularity, timezone, quyền và snapshot/as-of.
2. **Xác định khác biệt:** khác công thức, currency, denominator, ngày thanh toán/tạo đơn hay do một dashboard lấy dữ liệu từ cache cũ?
3. **Lần ngược lineage:** semantic definition → fact/dimension → upstream job, contract và data interval.
4. **Đối chiếu grain:** có join one-to-many, dimension SCD chồng lấn, refund bị nhân hoặc record trùng không?
5. **Kiểm tra quality và publish gate:** source có thiếu, có correction/refund đến muộn hay có lần refresh thất bại?
6. **Khắc phục có phiên bản:** sửa dữ liệu/contract/metric đúng chủ sở hữu, đối soát, thông báo consumer và invalidate cache có kiểm soát.
7. **Ghi kết quả:** affected consumers, snapshot, nguyên nhân, metric version, test mới và quyết định có cần restatement không.

Khi chưa rõ nguyên nhân, không chọn một dashboard làm “nguồn chuẩn” chỉ vì số của nó gần mong đợi. Cần so với **metric contract được phê duyệt** và dữ liệu có thể đối soát.

## 14. Bài thực hành: thiết kế metric contract và phát hiện double counting

Nhóm Data Engineering đang triển khai semantic layer cho hai consumer: dashboard vận hành theo ngày và API báo cáo khách hàng theo vùng. Nguồn được chuẩn hóa thành Gold `fct_orders_financial` với **một hàng cho mỗi `order_id`**, `paid_business_date` theo `Asia/Ho_Chi_Minh`, tiền đã được quy đổi sang USD theo chính sách giả định đã duyệt, và các giá trị tại một snapshot cố định.

**Dữ liệu của kỳ 15/12/2026:**

| Đơn | Vùng lúc thanh toán | `paid_at_utc` có giá trị? | Gross USD | Discount USD | Refund USD |
|---|---|---|---:|---:|---:|
| O-101 | North | Có | 100 | 10 | 0 |
| O-102 | North | Có | 200 | 20 | 30 |
| O-103 | South | Không | 50 | 0 | 0 |
| O-104 | South | Có | 80 | 0 | 80 |

Giả sử O-101 có **2** dòng sản phẩm, O-102 và O-104 mỗi đơn có **1** dòng sản phẩm. API có thể yêu cầu metric theo `region_at_purchase`, dashboard có thể yêu cầu tổng toàn hệ thống. Đơn O-103 bị hủy trước khi thanh toán nên **không thuộc metric đơn đã thanh toán**. Giá trị refund được gán về kỳ thanh toán gốc, theo snapshot hiện tại.

**Yêu cầu:**

1. Viết metric contract cho `paid_order_count`, `net_order_value_usd` và `average_order_value_usd`: định nghĩa, grain, công thức, time dimension, filters, đơn vị, owner, snapshot và chất lượng.
2. Tính ba metric toàn hệ thống và theo hai vùng North/South. Giải thích vì sao AOV toàn hệ thống không phải trung bình giản đơn giữa AOV của hai vùng.
3. Nêu kết quả **sai** của `SUM(net_order_value)` khi join trực tiếp fact cấp đơn với `fct_order_lines` trong giả định trên; mô tả cách sửa ở cấp semantic model hoặc SQL.
4. Giả sử ngày 20/12 có thêm khoản hoàn tiền hợp lệ **10 USD** cho O-102. Theo chính sách gán refund về ngày thanh toán gốc, metric `net_order_value_usd` ngày 15/12 ở **snapshot mới** thay đổi thành bao nhiêu? Vì sao dashboard cache cần có `as_of`?
5. Lập danh sách tối thiểu **sáu phép kiểm thử** gồm grain, khóa, join fanout, ràng buộc tiền, time semantics, security hoặc quality gate.
6. Đề xuất cách hai nhóm dùng chung định nghĩa, dữ liệu lineage và quyền truy cập mà không sao chép công thức SQL vào từng dashboard.
7. Mô tả kế hoạch version/migration nếu Finance muốn đổi metric từ “net order value theo ngày paid” thành “doanh thu ghi nhận theo ngày kế toán”.

### Gợi ý tự đối chiếu

Theo hợp đồng giả định ban đầu:

```text
paid_order_count    = 3
gross               = 380 USD
discount            = 30 USD
refund              = 110 USD
net_order_value_usd = 380 - 30 - 110 = 240 USD
AOV                 = 240 / 3 = 80 USD/đơn

North: count = 2, net = 240, AOV = 120
South: count = 1, net = 0, AOV = 0
```

Nếu join trực tiếp với dòng hàng, O-101 bị nhân hai lần; tổng sai là `90 + 90 + 150 + 0 = 330 USD`. Cần pre-aggregate dòng hàng hoặc chỉ tính measure cấp đơn từ grain đơn, không dùng `DISTINCT` tùy tiện để chữa một phép cộng sai.

Khoản refund bổ sung `10 USD` cho O-102 khiến net đơn đó từ `150` xuống `140`, nên **net toàn hệ thống của ngày 15/12 ở snapshot mới là 230 USD**, còn số đơn đã thanh toán là **3**, AOV mới là `230/3 ≈ 76,67 USD/đơn` nếu quy tắc làm tròn hai chữ số được áp dụng ở cấp kết quả. Số của snapshot cũ `240` không “sai” đối với thời điểm ghi nhận trước refund, nhưng consumer phải phân biệt thời điểm dữ liệu chốt và chính sách restatement.

Thay “net order value” bằng “recognized revenue” theo ngày kế toán là **thay đổi nghĩa và time dimension**, phải được Finance phê duyệt như metric/contract mới; không ghi đè cùng ID mà không có migration và kiểm tra consumer.

## 15. Checklist trước khi công bố semantic layer

- [ ] Có metric catalog với ID, mô tả, business owner, technical owner và phiên bản cho mỗi chỉ số dùng chung.
- [ ] Mọi semantic model công bố entity key, grain, time dimension, quan hệ và tính duy nhất của dimension.
- [ ] Công thức đo lường, mẫu số, bộ lọc, xử lý `NULL`, đơn vị, rounding và phạm vi được thống nhất với nghiệp vụ.
- [ ] Các metric tiền tệ không cộng chéo currency hoặc dùng tỷ giá không có nguồn, ngày hiệu lực và chính sách rõ ràng.
- [ ] Có cách phân biệt event time, payment time, ingestion time, business date, timezone và snapshot/as-of.
- [ ] Join paths đã được kiểm tra cardinality, fanout, SCD và khả năng nhân số dòng.
- [ ] Các ratio/average được tổng hợp bằng tử số–mẫu số gốc, không cộng hay lấy trung bình nhóm sai.
- [ ] Gold fact/dimension có quality gates về schema, not-null, unique, foreign keys và kiểm thử nghiệp vụ.
- [ ] Có regression tests trên dữ liệu fixture và đối soát metric xuyên BI/API/warehouse.
- [ ] Row/column access, classification, audit và cache isolation thực thi đúng; có negative permission tests.
- [ ] Serving được tối ưu cho query patterns, có freshness/timeliness/query latency SLO và metadata snapshot.
- [ ] Thay đổi breaking có owner review, version/deprecation, thông báo consumer, migration, rollback và lineage.

**Thông điệp cốt lõi:** Semantic layer không chỉ là một tập tên KPI đẹp. Đó là **hợp đồng ngữ nghĩa có thể thực thi và kiểm chứng** giữa dữ liệu và người sử dụng: mỗi chỉ số phải có grain, thời gian, đơn vị, phép tổng hợp, quan hệ, phạm vi, quyền truy cập và người chịu trách nhiệm rõ ràng. Kết hợp nó với dbt/Spark, catalog, data quality và DataOps giúp nhiều dashboard và ứng dụng trả lời **cùng một câu hỏi nghiệp vụ bằng cùng một định nghĩa**, ngay cả khi cách trình bày và công cụ truy vấn khác nhau.
