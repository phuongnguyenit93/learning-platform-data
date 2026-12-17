# Chọn một nền tảng và lập bảng kết quả chuẩn bằng SQL trước khi dựng dashboard

## Mục tiêu dự án

Trong dự án tự chọn này, bạn sẽ xây dựng một báo cáo BI từ dữ liệu bán hàng mẫu. Bạn phải hoàn thành và kiểm tra bảng kết quả chuẩn bằng SQL trước, sau đó mới chọn **một** nền tảng để dựng dashboard. SQL là mốc đối chiếu chung để xác nhận các chỉ số trên dashboard không bị sai do công thức, relationship, filter hoặc cách tính Grand Total.

Sau dự án, bạn có thể:

1. Chuyển yêu cầu kinh doanh thành metric contract và câu hỏi phân tích có thể kiểm thử.
2. Xác định grain của dữ liệu bán hàng và phân biệt dòng hàng, đơn hàng, khách hàng.
3. Làm sạch dữ liệu, áp dụng quy tắc loại trừ và tạo các trường tính toán bằng SQL.
4. Tạo bảng kết quả chuẩn ở cấp tháng và nhóm hàng.
5. Tính lại distinct orders và distinct customers đúng ở từng cấp, bao gồm Grand Total.
6. Đối soát số liệu SQL với một nền tảng BI được chọn.
7. Thiết kế dashboard phục vụ quyết định, có bộ lọc và định nghĩa KPI rõ ràng.
8. Kiểm thử số liệu, filter context, refresh và khả năng sử dụng trước khi bàn giao.

## 1. Bài toán kinh doanh

Bạn là BI Analyst của một doanh nghiệp bán lẻ. Ban kinh doanh muốn theo dõi kết quả bán hàng theo tháng, nhóm hàng và khu vực để biết:

- Doanh thu thuần và lợi nhuận gộp đang thay đổi thế nào?
- Nhóm hàng nào đóng góp doanh thu và lợi nhuận lớn nhất?
- Số đơn hàng và số khách hàng duy nhất thay đổi ra sao?
- Giá trị đơn hàng trung bình (AOV) và biên lợi nhuận gộp là bao nhiêu?
- Kết quả của từng nhóm hàng có khớp với tổng toàn doanh nghiệp không?

Bạn được giao xây dựng một dashboard có thể lọc theo thời gian, nhóm hàng và khu vực. Dashboard phải hiển thị cùng một định nghĩa chỉ số ở mọi visual. Khi người dùng chọn nhiều nhóm hàng, số khách hàng duy nhất phải được tính lại trên toàn bộ tập giao dịch phù hợp, không cộng máy móc số khách của từng nhóm.

Phạm vi module BUSINESS_INTELLIGENCE là: **Xây dựng hệ thống báo cáo phục vụ quyết định kinh doanh. Chuẩn hóa chỉ số, lập mô hình dữ liệu, thiết kế bảng tính và bảng điều khiển, kiểm tra số liệu và tổ chức cập nhật báo cáo với Excel, Power BI, Tableau hoặc Looker.** Dự án này kết hợp SQL, mô hình dữ liệu, một nền tảng BI và quy trình kiểm tra kết quả trước khi công bố.

### 1.1. Nguyên tắc làm dự án

1. Chốt định nghĩa trước khi viết công thức.
2. Xác định grain trước khi join hoặc tổng hợp.
3. Tạo bảng kết quả chuẩn bằng SQL.
4. Kiểm tra tổng, nhóm, tháng và các trường hợp biên.
5. Chọn đúng một nền tảng BI để dựng sản phẩm.
6. Đối chiếu dashboard với kết quả SQL trên cùng filter context.
7. Ghi lại giả định, giới hạn và bằng chứng kiểm thử.

Không bắt đầu bằng việc kéo thả biểu đồ rồi điều chỉnh SQL để khớp với dashboard. Khi hai kết quả khác nhau, phải xác định nguồn sai lệch và sửa tại lớp định nghĩa, dữ liệu, model hoặc measure.

## 2. Chọn một nền tảng BI

Bạn chỉ triển khai dashboard cuối cùng trên một nền tảng. Hãy chọn dựa trên môi trường sử dụng, khả năng kết nối, quản trị, kỹ năng và cách bàn giao.

| Nền tảng | Phù hợp khi | Thành phần cần bàn giao |
|---|---|---|
| Excel + Power Pivot | Báo cáo nhóm nhỏ, phân tích ad hoc, người dùng quen PivotTable | Workbook, Data Model, measures, PivotTable và slicer |
| Power BI | Tổ chức dùng hệ sinh thái Microsoft, cần semantic model và chia sẻ dashboard | PBIX hoặc project tương ứng, semantic model, measures và report |
| Tableau | Tổ chức đã dùng Tableau, cần phân tích trực quan và tương tác | Workbook, data source, calculated fields và dashboard |
| Looker | Tổ chức quản trị metric tập trung bằng LookML và dùng Looker | LookML view/model, Explores và dashboard |

### 2.1. Ghi quyết định lựa chọn

Trước khi triển khai, ghi một decision record ngắn:

| Nội dung | Câu trả lời cần có |
|---|---|
| Nền tảng được chọn | Chỉ ghi một nền tảng |
| Người dùng chính | Executive, Sales Manager, Analyst hoặc nhóm khác |
| Cách kết nối dữ liệu | Import, extract, live connection hoặc workbook connection |
| Nơi chạy SQL | PostgreSQL hoặc môi trường SQL được cấp |
| Cách làm mới dữ liệu | Thủ công, theo lịch hoặc theo quy trình hiện có |
| Cách chia sẻ | Workbook, workspace, app hoặc folder được quản lý |
| Người sở hữu | Business Owner và BI Owner |

Ví dụ xuyên suốt bài chọn **Power BI Desktop** làm nền tảng minh họa. Nếu bạn chọn Excel, Tableau hoặc Looker, vẫn phải dùng cùng bộ định nghĩa và bảng kết quả SQL; chỉ phần kết nối, model và cách dựng visual thay đổi.

## 3. Xác định phạm vi và metric contract

### 3.1. Grain dữ liệu nguồn

Bảng nguồn raw_sales_order_lines có grain:

> Một dòng đại diện cho một sản phẩm trong một đơn hàng.

Một đơn hàng có thể có nhiều dòng sản phẩm. Một khách hàng có thể có nhiều đơn hàng và mua nhiều nhóm hàng. Vì vậy:

- COUNT(*) đếm dòng hàng.
- COUNT(DISTINCT order_id) đếm đơn hàng duy nhất.
- COUNT(DISTINCT customer_id) đếm khách hàng duy nhất.

Ba phép đếm này không thể thay thế cho nhau.

### 3.2. Metric contract

| KPI | Định nghĩa | Công thức | Quy tắc |
|---|---|---|---|
| Net Revenue | Doanh thu sau chiết khấu của các dòng thuộc đơn hoàn tất | SUM(quantity × unit_price − discount_amount) | Chỉ lấy Complete |
| Cost of Goods Sold | Giá vốn hàng bán | SUM(quantity × unit_cost) | Cùng tập dòng với Net Revenue |
| Gross Profit | Lợi nhuận gộp | Net Revenue − Cost of Goods Sold | Chưa trừ chi phí vận hành |
| Gross Margin % | Tỷ lệ lợi nhuận gộp trên doanh thu thuần | Gross Profit / Net Revenue | Tính lại từ tổng tử số/mẫu số |
| Units Sold | Số lượng sản phẩm bán | SUM(quantity) | Chỉ lấy Complete |
| Orders | Số đơn hàng duy nhất | COUNT DISTINCT order_id | Đơn có thể chứa nhiều nhóm hàng |
| Unique Customers | Số khách hàng duy nhất | COUNT DISTINCT customer_id | Không cộng distinct count của các nhóm |
| Average Order Value | Doanh thu thuần trung bình trên đơn | Net Revenue / Orders | Tính lại từ tổng doanh thu và tổng đơn |

### 3.3. Quy tắc thời gian và trạng thái

- Dùng order_date làm ngày ghi nhận doanh thu trong bài thực hành.
- Chỉ tính đơn có order_status = 'Complete'.
- Đơn Cancelled bị loại khỏi doanh thu, giá vốn, số lượng, đơn hàng và khách hàng.
- Mọi giá trị tiền trong dữ liệu mẫu dùng đơn vị **nghìn VND**.
- Không có thuế, phí vận chuyển, hoàn tiền hoặc điều chỉnh sau bán trong tập mẫu.
- discount_amount là tổng chiết khấu của dòng hàng, không phải chiết khấu trên từng đơn vị.
- Khách hàng không có customer_id không được tính vào Unique Customers; dữ liệu thiếu khóa phải được theo dõi như lỗi chất lượng.

Nếu doanh nghiệp dùng ngày ghi nhận kế toán, quy tắc refund hoặc trạng thái đơn khác, phải cập nhật metric contract và SQL trước khi dựng dashboard.

## 4. Bộ dữ liệu thực hành

Tạo bảng raw_sales_order_lines trong PostgreSQL hoặc môi trường SQL tương thích. Nếu tổ chức dùng hệ quản trị khác, điều chỉnh kiểu dữ liệu và cú pháp theo dialect, nhưng giữ nguyên grain và quy tắc tính.

### 4.1. Tạo bảng

~~~sql
CREATE TABLE raw_sales_order_lines (
    order_line_id    VARCHAR(20) PRIMARY KEY,
    order_id         VARCHAR(20) NOT NULL,
    order_date       DATE NOT NULL,
    customer_id      VARCHAR(20),
    product_id       VARCHAR(20) NOT NULL,
    product_name     VARCHAR(100) NOT NULL,
    category         VARCHAR(50) NOT NULL,
    region           VARCHAR(50) NOT NULL,
    quantity         INTEGER NOT NULL CHECK (quantity > 0),
    unit_price       NUMERIC(14, 2) NOT NULL CHECK (unit_price >= 0),
    discount_amount  NUMERIC(14, 2) NOT NULL DEFAULT 0
                     CHECK (discount_amount >= 0),
    unit_cost        NUMERIC(14, 2) NOT NULL CHECK (unit_cost >= 0),
    order_status     VARCHAR(20) NOT NULL,
    CHECK (discount_amount <= quantity * unit_price)
);
~~~

### 4.2. Nạp dữ liệu

~~~sql
INSERT INTO raw_sales_order_lines (
    order_line_id, order_id, order_date, customer_id,
    product_id, product_name, category, region,
    quantity, unit_price, discount_amount, unit_cost, order_status
)
VALUES
('L001', 'O100', DATE '2026-01-05', 'C001', 'P01', 'Laptop',
 'Electronics', 'North', 1, 1000, 100, 700, 'Complete'),
('L002', 'O100', DATE '2026-01-05', 'C001', 'P02', 'Mouse',
 'Accessories', 'North', 2, 50, 0, 20, 'Complete'),
('L003', 'O101', DATE '2026-01-12', 'C002', 'P03', 'Chair',
 'Furniture', 'South', 1, 300, 30, 180, 'Complete'),
('L004', 'O102', DATE '2026-02-03', 'C001', 'P01', 'Laptop',
 'Electronics', 'North', 1, 1000, 0, 700, 'Complete'),
('L005', 'O103', DATE '2026-02-10', 'C003', 'P04', 'Desk',
 'Furniture', 'South', 1, 500, 50, 300, 'Complete'),
('L006', 'O104', DATE '2026-02-12', 'C004', 'P05', 'Keyboard',
 'Accessories', 'East', 3, 40, 0, 15, 'Complete'),
('L007', 'O105', DATE '2026-02-18', 'C002', 'P02', 'Mouse',
 'Accessories', 'South', 1, 50, 5, 20, 'Complete'),
('L008', 'O106', DATE '2026-02-20', 'C005', 'P03', 'Chair',
 'Furniture', 'East', 2, 300, 60, 180, 'Complete'),
('L009', 'O107', DATE '2026-02-25', 'C006', 'P01', 'Laptop',
 'Electronics', 'West', 1, 1000, 0, 700, 'Cancelled');
~~~

Tập mẫu có 9 dòng: 8 dòng Complete và 1 dòng Cancelled. Đơn O100 có hai dòng hàng thuộc hai nhóm khác nhau. Đây là trường hợp quan trọng để kiểm tra số đơn và số khách khi tổng hợp theo Category.

### 4.3. Tự kiểm tra dữ liệu đầu vào

~~~sql
SELECT
    COUNT(*) AS source_rows,
    COUNT(DISTINCT order_line_id) AS distinct_order_lines,
    COUNT(DISTINCT order_id) AS distinct_orders_including_cancelled,
    COUNT(*) FILTER (WHERE order_status = 'Complete') AS complete_lines,
    COUNT(*) FILTER (WHERE order_status = 'Cancelled') AS cancelled_lines,
    COUNT(*) FILTER (WHERE customer_id IS NULL) AS missing_customer_keys
FROM raw_sales_order_lines;
~~~

Kết quả mong đợi:

| Kiểm tra | Kết quả |
|---|---:|
| Source rows | 9 |
| Distinct order lines | 9 |
| Distinct orders, gồm đơn hủy | 8 |
| Complete lines | 8 |
| Cancelled lines | 1 |
| Missing customer keys | 0 |

Nếu hệ quản trị không hỗ trợ FILTER trong aggregate, dùng SUM(CASE WHEN ... THEN 1 ELSE 0 END).

## 5. Tạo lớp dữ liệu sạch bằng SQL

### 5.1. Tạo view dòng bán hàng hợp lệ

View này tính các trường ở grain dòng hàng và loại đơn hủy:

~~~sql
CREATE OR REPLACE VIEW vw_sales_line_clean AS
SELECT
    order_line_id,
    order_id,
    order_date,
    customer_id,
    product_id,
    product_name,
    category,
    region,
    quantity,
    unit_price,
    discount_amount,
    unit_cost,
    quantity * unit_price AS gross_amount,
    quantity * unit_price - discount_amount AS net_revenue,
    quantity * unit_cost AS cost_amount,
    quantity * unit_price
        - discount_amount
        - quantity * unit_cost AS gross_profit
FROM raw_sales_order_lines
WHERE order_status = 'Complete';
~~~

View không aggregate. Mỗi dòng vẫn là một dòng hàng để các measure có thể được tính ở nhiều cấp khác nhau. Nếu có refund hoặc credit note trong hệ thống thực tế, cần đưa chúng vào mô hình theo quy tắc riêng thay vì giả định view này đã phản ánh doanh thu sau hoàn tiền.

### 5.2. Kiểm tra các phép tính dòng

~~~sql
SELECT
    order_line_id,
    gross_amount,
    discount_amount,
    net_revenue,
    cost_amount,
    gross_profit
FROM vw_sales_line_clean
ORDER BY order_line_id;
~~~

Một số dòng để tự đối chiếu:

| Dòng | Gross Amount | Discount | Net Revenue | Cost | Gross Profit |
|---|---:|---:|---:|---:|---:|
| L001 | 1.000 | 100 | 900 | 700 | 200 |
| L002 | 100 | 0 | 100 | 40 | 60 |
| L003 | 300 | 30 | 270 | 180 | 90 |
| L006 | 120 | 0 | 120 | 45 | 75 |
| L008 | 600 | 60 | 540 | 360 | 180 |

### 5.3. Kiểm tra tổng ở grain dòng

~~~sql
SELECT
    SUM(net_revenue) AS net_revenue,
    SUM(cost_amount) AS cost_amount,
    SUM(gross_profit) AS gross_profit,
    SUM(quantity) AS units_sold,
    COUNT(DISTINCT order_id) AS orders,
    COUNT(DISTINCT customer_id) AS unique_customers
FROM vw_sales_line_clean;
~~~

Kết quả chuẩn toàn bộ:

| KPI | Expected |
|---|---:|
| Net Revenue | 3.425 |
| Cost of Goods Sold | 2.345 |
| Gross Profit | 1.080 |
| Units Sold | 12 |
| Orders | 7 |
| Unique Customers | 5 |

Các số tiền ở bảng dùng nghìn VND. Gross Margin = 1.080 / 3.425 ≈ **31,53%**. AOV = 3.425 / 7 ≈ **489,29 nghìn VND**.

## 6. Lập bảng kết quả chuẩn bằng SQL

Đây là phần bắt buộc phải hoàn thành trước khi dựng dashboard.

### 6.1. Chọn grain cho bảng kết quả

Trong dự án này, bảng kết quả chuẩn chính có grain:

> Một dòng cho mỗi tháng × nhóm hàng có giao dịch hợp lệ.

Các chiều chính:

- month_start: tháng của order_date.
- category: nhóm hàng.

Các chỉ số:

- Net Revenue.
- Cost of Goods Sold.
- Gross Profit.
- Units Sold.
- Orders.
- Unique Customers.

Distinct orders và distinct customers được tính lại trong từng nhóm. Không cộng chúng từ các dòng chi tiết nếu cần tổng cấp cao hơn.

### 6.2. Query bảng kết quả chuẩn

~~~sql
SELECT
    DATE_TRUNC('month', order_date)::date AS month_start,
    category,
    SUM(net_revenue) AS net_revenue,
    SUM(cost_amount) AS cost_of_goods_sold,
    SUM(gross_profit) AS gross_profit,
    SUM(quantity) AS units_sold,
    COUNT(DISTINCT order_id) AS orders,
    COUNT(DISTINCT customer_id) AS unique_customers
FROM vw_sales_line_clean
GROUP BY
    DATE_TRUNC('month', order_date)::date,
    category
ORDER BY
    month_start,
    category;
~~~

### 6.3. Kết quả kỳ vọng theo tháng và nhóm hàng

Đơn vị tiền: nghìn VND.

| Tháng | Category | Net Revenue | Cost | Gross Profit | Units | Orders | Customers |
|---|---|---:|---:|---:|---:|---:|---:|
| 2026-01 | Accessories | 100 | 40 | 60 | 2 | 1 | 1 |
| 2026-01 | Electronics | 900 | 700 | 200 | 1 | 1 | 1 |
| 2026-01 | Furniture | 270 | 180 | 90 | 1 | 1 | 1 |
| 2026-02 | Accessories | 165 | 65 | 100 | 4 | 2 | 2 |
| 2026-02 | Electronics | 1.000 | 700 | 300 | 1 | 1 | 1 |
| 2026-02 | Furniture | 990 | 660 | 330 | 3 | 2 | 2 |

Kiểm tra theo nhóm hàng:

| Category | Net Revenue | Cost | Gross Profit | Units | Orders | Customers |
|---|---:|---:|---:|---:|---:|---:|
| Accessories | 265 | 105 | 160 | 6 | 3 | 3 |
| Electronics | 1.900 | 1.400 | 500 | 2 | 2 | 1 |
| Furniture | 1.260 | 840 | 420 | 4 | 3 | 3 |

### 6.4. Query tổng toàn bộ — tính distinct lại

Grand Total phải được tính từ view dòng hợp lệ:

~~~sql
SELECT
    SUM(net_revenue) AS net_revenue,
    SUM(cost_amount) AS cost_of_goods_sold,
    SUM(gross_profit) AS gross_profit,
    SUM(quantity) AS units_sold,
    COUNT(DISTINCT order_id) AS orders,
    COUNT(DISTINCT customer_id) AS unique_customers,
    SUM(gross_profit) / NULLIF(SUM(net_revenue), 0) AS gross_margin,
    SUM(net_revenue) / NULLIF(COUNT(DISTINCT order_id), 0) AS average_order_value
FROM vw_sales_line_clean;
~~~

Kết quả tổng:

| KPI | Expected |
|---|---:|
| Net Revenue | 3.425 |
| Cost of Goods Sold | 2.345 |
| Gross Profit | 1.080 |
| Units Sold | 12 |
| Orders | 7 |
| Unique Customers | 5 |
| Gross Margin | 31,53% |
| Average Order Value | 489,29 |

**Không cộng cột Customers của bảng theo Category để tạo Grand Total.** Tổng 3 + 1 + 3 = 7 là tổng customer-category memberships. Số khách duy nhất toàn doanh nghiệp là 5 vì C001 và C002 xuất hiện ở nhiều Category.

Tương tự, Orders theo Category cộng thành 8 nhưng toàn bộ chỉ có 7 đơn vì đơn O100 chứa cả Electronics và Accessories. Đây là ví dụ cho thấy distinct count không cộng gộp được qua các nhóm giao nhau.

### 6.5. Query tổng theo tháng

~~~sql
SELECT
    DATE_TRUNC('month', order_date)::date AS month_start,
    SUM(net_revenue) AS net_revenue,
    SUM(cost_amount) AS cost_of_goods_sold,
    SUM(gross_profit) AS gross_profit,
    SUM(quantity) AS units_sold,
    COUNT(DISTINCT order_id) AS orders,
    COUNT(DISTINCT customer_id) AS unique_customers
FROM vw_sales_line_clean
GROUP BY DATE_TRUNC('month', order_date)::date
ORDER BY month_start;
~~~

Kết quả:

| Tháng | Net Revenue | Cost | Gross Profit | Units | Orders | Customers |
|---|---:|---:|---:|---:|---:|---:|
| 2026-01 | 1.270 | 920 | 350 | 4 | 2 | 2 |
| 2026-02 | 2.155 | 1.425 | 730 | 8 | 5 | 5 |

Unique Customers của hai tháng cộng thành 7, nhưng số khách duy nhất của toàn kỳ vẫn là 5. Khách C001 và C002 mua trong cả hai tháng.

## 7. Kiểm tra chất lượng và tính nhất quán của SQL

Không chuyển sang nền tảng BI khi query chuẩn còn sai hoặc chưa giải thích được.

### 7.1. Kiểm tra khóa dòng hàng

~~~sql
SELECT
    order_line_id,
    COUNT(*) AS row_count
FROM raw_sales_order_lines
GROUP BY order_line_id
HAVING COUNT(*) > 1;
~~~

Expected: không có dòng trả về.

### 7.2. Kiểm tra giá trị không hợp lệ

~~~sql
SELECT *
FROM raw_sales_order_lines
WHERE quantity <= 0
   OR unit_price < 0
   OR discount_amount < 0
   OR unit_cost < 0
   OR discount_amount > quantity * unit_price;
~~~

Expected: không có dòng trả về. Nếu dữ liệu có dòng lỗi, lưu vào danh sách exception và xử lý theo quy tắc được duyệt; không âm thầm bỏ dòng.

### 7.3. Kiểm tra trạng thái đơn

~~~sql
SELECT
    order_status,
    COUNT(*) AS line_count,
    COUNT(DISTINCT order_id) AS order_count
FROM raw_sales_order_lines
GROUP BY order_status
ORDER BY order_status;
~~~

Expected trong tập mẫu: Complete có 8 dòng và 7 đơn; Cancelled có 1 dòng và 1 đơn.

### 7.4. Kiểm tra phép cộng doanh thu

Đối chiếu:

1. Tổng Net Revenue từ vw_sales_line_clean.
2. Tổng Net Revenue theo tháng rồi cộng.
3. Tổng Net Revenue theo Category rồi cộng.

Ba kết quả phải bằng nhau vì doanh thu là additive theo các nhóm phân hoạch trong dữ liệu này. Nếu không bằng nhau, kiểm tra filter, join fanout, duplicate hoặc điều kiện loại đơn.

Với Orders và Customers, tổng theo nhóm có thể lớn hơn tổng toàn cục vì cùng một đơn/khách có thể thuộc nhiều nhóm. Đây không phải lỗi nếu định nghĩa là distinct count trong từng nhóm.

### 7.5. Lưu query và expected result

Lưu tối thiểu:

- SQL tạo view sạch.
- SQL tổng theo tháng × Category.
- SQL tổng toàn kỳ.
- SQL tổng theo tháng.
- SQL kiểm tra chất lượng.
- Bản expected result hoặc CSV đã được kiểm tra.
- Thời điểm và phiên bản dữ liệu dùng để tạo kết quả.

Đặt tên file/query có phiên bản, ví dụ sales_baseline_v1.sql. Không sửa expected result để làm cho dashboard mới có vẻ đúng.

## 8. Chọn mô hình dữ liệu cho nền tảng

### 8.1. Mô hình khuyến nghị

Trong môi trường sản xuất, ưu tiên star schema:

~~~mermaid
flowchart TD
    DD[DimDate] --> FS[FactSales]
    DP[DimProduct] --> FS
    DC[DimCustomer] --> FS
    DR[DimRegion] --> FS
~~~

FactSales giữ grain một dòng hàng. Các dimension có khóa duy nhất:

- DimDate: một dòng mỗi ngày.
- DimProduct: một dòng mỗi sản phẩm, có Category.
- DimCustomer: một dòng mỗi khách.
- DimRegion: một dòng mỗi khu vực.

Trong bộ dữ liệu thực hành nhỏ, category và region đang nằm cùng bảng nguồn để dễ nạp. Khi dựng model, có thể tách dimension trong Power Query/SQL để minh họa star schema. Không tạo relationship nhiều-nhiều chỉ để làm slicer hoạt động.

### 8.2. Chọn bảng nguồn cho dashboard

Hai cách:

**Cách A — Kết nối FactSales sạch ở grain dòng hàng**

Ưu điểm: linh hoạt cho nhiều phân tích, filter và measure. Nền tảng BI tự tính measure ở từng filter context. Đây là cách được khuyến nghị cho dashboard tương tác.

**Cách B — Kết nối bảng aggregate tháng × Category**

Ưu điểm: đơn giản và nhẹ cho báo cáo chỉ có đúng grain đó. Hạn chế: không thể drill xuống Region hoặc sản phẩm nếu bảng aggregate không chứa các chiều đó. Không thể tính lại chính xác distinct customer toàn kỳ bằng cách cộng số distinct customer từng tháng.

Trong dự án này, hãy dùng FactSales sạch làm nguồn chính cho dashboard; dùng bảng kết quả aggregate SQL làm golden reference để đối chiếu.

## 9. Dựng dashboard trên nền tảng đã chọn

Phần này mô tả Power BI làm ví dụ. Nếu chọn nền tảng khác, giữ nguyên metric contract, nguồn SQL và bộ test ở các phần trước.

### 9.1. Kết nối Power BI với SQL

1. Mở Power BI Desktop.
2. Chọn Get Data → PostgreSQL database.
3. Nhập server/database được cấp.
4. Chọn vw_sales_line_clean.
5. Chọn Import hoặc DirectQuery theo mục tiêu và hạ tầng.
6. Kiểm tra kiểu dữ liệu: date, text, integer và decimal.
7. Đặt tên bảng trong model là FactSales.
8. Không lưu credential vào file hoặc ghi vào tài liệu dự án.

Với dữ liệu mẫu, Import phù hợp để học và kiểm tra. Trong môi trường thật, chọn mode theo yêu cầu freshness, dung lượng, hiệu năng và chính sách truy cập.

### 9.2. Tạo Date dimension

Có thể tạo Date table bằng SQL hoặc DAX. Nếu dùng DAX:

~~~dax
DimDate =
CALENDAR (
    MIN ( FactSales[order_date] ),
    MAX ( FactSales[order_date] )
)
~~~

Thêm Year, Month Number, Month Name và YearMonth; sắp xếp Month Name theo Month Number. Đánh dấu DimDate là Date table nếu mô hình và phiên bản Power BI yêu cầu.

### 9.3. Tạo relationship

- DimDate[Date] 1 → * FactSales[order_date].
- DimProduct[product_id] 1 → * FactSales[product_id], nếu đã tách DimProduct.
- DimRegion[region] 1 → * FactSales[region], nếu đã tách DimRegion.
- DimCustomer[customer_id] 1 → * FactSales[customer_id], nếu đã tách DimCustomer.

Nếu giữ Category và Region trực tiếp trong FactSales để làm bài tập nhỏ, có thể dùng các cột này trong slicer. Khi mở rộng model, chuyển sang dimension và kiểm tra filter propagation.

### 9.4. Tạo measures

~~~dax
Net Revenue :=
SUM ( FactSales[net_revenue] )

Cost of Goods Sold :=
SUM ( FactSales[cost_amount] )

Gross Profit :=
SUM ( FactSales[gross_profit] )

Units Sold :=
SUM ( FactSales[quantity] )

Orders :=
COALESCE ( DISTINCTCOUNT ( FactSales[order_id] ), 0 )

Unique Customers :=
COALESCE ( DISTINCTCOUNT ( FactSales[customer_id] ), 0 )

Gross Margin % :=
DIVIDE ( [Gross Profit], [Net Revenue] )

Average Order Value :=
DIVIDE ( [Net Revenue], [Orders] )
~~~

Trong DAX, DISTINCTCOUNT tính cả BLANK như một giá trị riêng. Tập mẫu không có CustomerID rỗng. Nếu nguồn thực tế cho phép khóa rỗng, hãy quyết định rõ có loại blank không và triển khai measure phù hợp, ví dụ dùng DISTINCTCOUNTNOBLANK nếu phiên bản hỗ trợ hoặc lọc blank theo metric contract.

### 9.5. Thiết kế một trang tổng quan

Trang Overview đề xuất:

| Thành phần | Nội dung |
|---|---|
| KPI cards | Net Revenue, Gross Profit, Gross Margin %, Orders, Unique Customers |
| Line chart | Net Revenue theo tháng |
| Bar chart | Net Revenue theo Category |
| Matrix | Category × Month với Revenue, Orders, Customers |
| Slicers | Order Date, Category, Region |
| Footer | Data as of, currency unit, order status rule |

Không đặt quá nhiều visual lên một trang. Mỗi visual cần trả lời một câu hỏi cụ thể.

### 9.6. Kiểm tra cách hiển thị Grand Total

Với Category trong Rows:

- Net Revenue tổng các nhóm phải bằng 3.425.
- Gross Profit tổng các nhóm phải bằng 1.080.
- Orders Grand Total phải là 7, dù tổng Orders theo Category là 8.
- Unique Customers Grand Total phải là 5, dù tổng Customers theo Category là 7.
- Gross Margin Grand Total phải tính 1.080 / 3.425, không cộng tỷ lệ nhóm.
- AOV Grand Total phải tính 3.425 / 7, không cộng AOV nhóm.

Đây là các ca bắt buộc trong kiểm thử dashboard.

## 10. Nếu chọn Tableau, Looker hoặc Excel

Chỉ dùng phần tương ứng với nền tảng bạn đã chọn; không cần dựng lại dashboard trên cả bốn công cụ.

### 10.1. Tableau

- Kết nối tới vw_sales_line_clean hoặc view fact đã chuẩn hóa.
- Tạo relationship với Date/Product/Customer/Region nếu dimension được tách.
- Tạo calculated fields cho Net Revenue, Gross Profit, Gross Margin và AOV.
- Dùng COUNTD(OrderID) và COUNTD(CustomerID) cho distinct count.
- Tạo filter Category, Order Date và Region.
- Kiểm tra grand total/subtotal và aggregation level.
- Dùng cùng SQL golden results để đối chiếu.

Ví dụ calculated field:

~~~text
Net Revenue = [quantity] * [unit_price] - [discount_amount]
~~~

Nếu nguồn đã cung cấp NetRevenue, dùng trường đã chuẩn hóa thay vì tính lại bằng một công thức khác trong workbook.

### 10.2. Looker

- Tạo LookML view từ vw_sales_line_clean.
- Khai báo dimensions cho order date, category, region, order ID và customer ID.
- Khai báo measures type: sum cho doanh thu, giá vốn, lợi nhuận và số lượng.
- Khai báo type: count_distinct cho order và customer.
- Xác định primary key và relationship đúng grain.
- Kiểm tra fanout khi thêm join.
- Dựng Explore và dashboard theo metric contract.
- Đối chiếu kết quả Explore với SQL reference.

Ví dụ LookML rút gọn:

~~~lookml
measure: net_revenue {
  type: sum
  sql: ${TABLE}.net_revenue ;;
}

measure: orders {
  type: count_distinct
  sql: ${TABLE}.order_id ;;
}

measure: unique_customers {
  type: count_distinct
  sql: ${TABLE}.customer_id ;;
}
~~~

Đây là ví dụ cấu trúc, cần đặt trong view/model đúng cú pháp và quy ước của dự án Looker đang dùng.

### 10.3. Excel + Power Pivot

- Nạp vw_sales_line_clean bằng Power Query.
- Chọn Add this data to the Data Model.
- Tạo Date/Product/Customer/Region dimensions nếu cần.
- Tạo measures bằng DAX.
- Tạo PivotTable với Category, Month và các measures.
- Thêm slicers và kiểm tra multi-select.
- Lưu workbook trong vị trí được quản lý và ghi thời điểm refresh.

Không dùng Remove Duplicates trên FactSales theo OrderID hoặc CustomerID; điều đó sẽ xóa giao dịch hợp lệ.

## 11. Bộ kiểm thử đối chiếu SQL và dashboard

### 11.1. Test cases bắt buộc

| Test ID | Filter | Net Revenue | Orders | Unique Customers |
|---|---|---:|---:|---:|
| T01 | Không filter | 3.425 | 7 | 5 |
| T02 | Category = Electronics | 1.900 | 2 | 1 |
| T03 | Category = Accessories | 265 | 3 | 3 |
| T04 | Category = Furniture | 1.260 | 3 | 3 |
| T05 | Category = Electronics + Accessories | 2.165 | 4 | 3 |
| T06 | Region = North | 2.000 | 2 | 1 |
| T07 | Month = 2026-01 | 1.270 | 2 | 2 |
| T08 | Month = 2026-02 | 2.155 | 5 | 5 |
| T09 | Region = West | NULL/BLANK | 0 | 0 |

T05 là ca quan trọng: đơn O100 có cả Electronics và Accessories, vì vậy tổng Orders theo hai Category riêng là 2 + 3 = 5 nhưng số đơn duy nhất của tập được chọn là 4. Khách C001 cũng mua cả hai nhóm; số khách duy nhất là 3, không phải 1 + 3 = 4.

### 11.2. Test giá trị và trạng thái rỗng

Với mỗi test, ghi:

- SQL expected result.
- Dashboard actual result.
- Delta.
- Trạng thái BLANK hay zero.
- Filter context.
- Thời điểm refresh.

Trong bài này, khi filter không có dòng, các phép SUM doanh thu/giá vốn/lợi nhuận trả NULL trong SQL và BLANK trong DAX; các phép đếm Orders và Unique Customers trả 0. Measures Orders và Unique Customers dùng COALESCE để thống nhất với COUNT(DISTINCT ...) của SQL. Không tự đổi BLANK thành zero cho các phép SUM nếu metric contract chưa quy định.

### 11.3. Tolerance

Với số tiền decimal, chọn tolerance phù hợp với precision và quy tắc làm tròn. Với số đếm đơn hàng/khách hàng, tolerance phải bằng 0. Với tỷ lệ, so sánh giá trị chưa làm tròn và chỉ định dạng ở lớp trình bày.

Ví dụ:

- Revenue: chênh lệch không quá 0,01 nghìn VND do precision.
- Orders: delta = 0.
- Unique Customers: delta = 0.
- Gross Margin: chênh lệch không quá 0,0001 ở dạng decimal trước khi format.

Đây là tolerance minh họa; khi làm dữ liệu thật, phải ghi rõ precision của nguồn và quy tắc kế toán.

### 11.4. Regression sau refresh

Sau mỗi lần refresh hoặc thay đổi SQL/model:

1. Ghi batch/time của nguồn.
2. Chạy lại các SQL baseline.
3. Chạy lại T01–T09.
4. Kiểm tra số dòng, duplicate key và null key.
5. Kiểm tra dashboard cards, matrix và slicers.
6. Lưu kết quả PASS/FAIL và nguyên nhân nếu có sai lệch.

## 12. Thiết kế dashboard để hỗ trợ quyết định

### 12.1. Câu hỏi của từng visual

| Visual | Câu hỏi |
|---|---|
| KPI cards | Kết quả tổng thể hiện tại là bao nhiêu? |
| Revenue trend | Doanh thu đang tăng hay giảm theo thời gian? |
| Category bar chart | Nhóm hàng nào đóng góp doanh thu/lợi nhuận? |
| Category × Month matrix | Kết quả từng nhóm thay đổi qua các tháng thế nào? |
| Region slicer | Khu vực nào đang được phân tích? |
| Margin chart | Nhóm hàng nào có doanh thu cao nhưng biên lợi nhuận thấp? |

### 12.2. Quy tắc trình bày

- Hiển thị đơn vị tiền và khoảng thời gian.
- Nêu rõ chỉ tính đơn Complete.
- Dùng màu nhất quán cho doanh thu, lợi nhuận và cảnh báo.
- Không dùng trục bắt đầu tùy tiện làm phóng đại thay đổi.
- Không dùng biểu đồ tròn cho quá nhiều Category.
- Sắp xếp Category theo metric cần phân tích.
- Đặt tên rõ Unique Customers, không dùng Customers nếu có nguy cơ nhầm với lượt khách.
- Thể hiện Data as of và thời điểm refresh.

### 12.3. Viết nhận định dựa trên dữ liệu

Với tập dữ liệu mẫu:

- Tháng 2 có doanh thu 2.155, cao hơn tháng 1 là 1.270.
- Furniture có doanh thu 1.260 và lợi nhuận gộp 420.
- Electronics có doanh thu cao nhất là 1.900 nhưng chỉ có một khách hàng duy nhất trong tập mẫu; đây là kết quả dữ liệu giả lập, không nên suy rộng thành kết luận thị trường.
- Gross Margin toàn kỳ là 31,53%.

Nhận định phải mô tả điều dữ liệu chứng minh, không tự suy ra nguyên nhân khi không có dữ liệu giải thích.

## 13. Tài liệu bàn giao dự án

Một dự án hoàn chỉnh cần có:

| Deliverable | Nội dung |
|---|---|
| Platform decision | Nền tảng được chọn và lý do |
| Metric contract | KPI, định nghĩa, grain, filter và owner |
| SQL source | DDL, sample data, clean view và baseline queries |
| Golden result | Kết quả chuẩn theo tháng × Category và tổng độc lập |
| Data model | Fact, dimensions, grain và relationships |
| BI artifact | Một workbook/report/dashboard trên nền tảng đã chọn |
| Validation log | Test ID, SQL expected, BI actual, delta và PASS/FAIL |
| User guide | Cách dùng slicer, ý nghĩa KPI và giới hạn |
| Refresh note | Nguồn, lịch refresh, data-as-of và owner |

Không đưa credential, connection password, dữ liệu cá nhân hoặc file nguồn không được phép vào gói bàn giao.

## 14. Bài thực hành dự án

Hoàn thành theo thứ tự:

1. Chọn đúng một nền tảng trong Excel + Power Pivot, Power BI, Tableau hoặc Looker.
2. Tạo bảng nguồn và nạp chín dòng dữ liệu mẫu.
3. Viết metric contract cho tám KPI ở phần 3.
4. Tạo vw_sales_line_clean.
5. Chạy query tổng toàn kỳ và đối chiếu với expected results.
6. Tạo bảng kết quả tháng × Category.
7. Chạy các kiểm tra duplicate, giá trị âm, discount vượt gross amount và trạng thái đơn.
8. Xây dựng model với FactSales và các dimension phù hợp.
9. Dựng một dashboard tổng quan có KPI cards, trend, category comparison và slicers.
10. Chạy T01–T09 trên dashboard.
11. Giải thích vì sao tổng Customers theo Category là 7 nhưng toàn kỳ chỉ có 5.
12. Giải thích vì sao Orders theo Category cộng thành 8 nhưng toàn kỳ chỉ có 7.
13. Viết ba nhận định kinh doanh và nêu giới hạn dữ liệu.
14. Chuẩn bị validation log và tài liệu bàn giao.

### Câu hỏi tự đánh giá

- Bạn có chứng minh được dashboard đang dùng đúng định nghĩa Net Revenue không?
- Bạn có biết filter nào loại đơn Cancelled không?
- Bạn có tính lại distinct count tại Grand Total không?
- Bạn có đối chiếu số đơn và khách với SQL trên cùng filter context không?
- Bạn có giải thích được mọi sai lệch hoặc BLANK không?
- Người khác có thể refresh và kiểm tra dashboard theo tài liệu bạn bàn giao không?

## 15. Tiêu chí nghiệm thu

| Nhóm | Điều kiện PASS |
|---|---|
| SQL source | Tạo được view sạch, loại đúng đơn Cancelled |
| Metric contract | Đủ định nghĩa, đơn vị, grain và quy tắc lọc |
| Golden result | Khớp doanh thu 3.425, giá vốn 2.345, lợi nhuận 1.080, 12 units, 7 orders, 5 customers |
| Aggregation | Distinct counts được tính lại tại từng cấp, không cộng sai |
| BI model | Relationship và filter propagation đúng |
| Dashboard | Có KPI, xu hướng, so sánh Category và slicers |
| Validation | T01–T09 đạt; count metrics delta bằng 0 |
| Documentation | Có platform decision, SQL, validation log và hướng dẫn |
| Governance | Không lộ credential; quyền chia sẻ đúng phạm vi |

Nếu một test bắt buộc FAIL, chưa nghiệm thu dashboard. Ghi lỗi, nguyên nhân, người xử lý và kết quả chạy lại.

## 16. Checklist cuối dự án

### Trước khi dựng dashboard

- [ ] Đã chọn đúng một nền tảng.
- [ ] Đã ghi platform decision.
- [ ] Đã chốt metric contract.
- [ ] Đã xác định grain nguồn.
- [ ] Đã nạp và kiểm tra dữ liệu mẫu.
- [ ] Đã tạo view sạch bằng SQL.
- [ ] Đã chạy golden queries và lưu expected results.

### Trong khi dựng dashboard

- [ ] Model giữ đúng grain và relationships.
- [ ] Measures dùng đúng định nghĩa.
- [ ] Filter và slicer tác động đúng.
- [ ] Grand Total của distinct counts được tính lại.
- [ ] Dashboard có đơn vị, kỳ, trạng thái đơn và data-as-of.

### Trước khi bàn giao

- [ ] T01–T09 PASS.
- [ ] SQL và dashboard đã đối soát.
- [ ] Sai lệch BLANK/zero đã được giải thích.
- [ ] Không có credential trong file bàn giao.
- [ ] Có hướng dẫn sử dụng và refresh.
- [ ] Có owner và validation evidence.

## Ghi nhớ

**SQL phải tạo ra mốc kết quả có thể kiểm chứng trước khi dashboard được dựng.** Hãy xác định grain, metric contract và quy tắc lọc; tính toán ở SQL; lưu golden results; sau đó chọn một nền tảng và xây model/visual theo cùng định nghĩa. Revenue có thể cộng theo các nhóm phân hoạch, nhưng Orders và Unique Customers là distinct count nên phải tính lại trong filter context của tổng. Dashboard chỉ sẵn sàng khi các ca thử SQL và BI khớp nhau, các sai lệch được giải thích và người khác có thể refresh, kiểm tra và sử dụng đúng cách.

## Tài liệu tham khảo

- [PostgreSQL — Aggregate Functions](https://www.postgresql.org/docs/current/functions-aggregate.html)
- [PostgreSQL — Date/Time Functions](https://www.postgresql.org/docs/current/functions-datetime.html)
- [Microsoft Learn — Power BI star schema guidance](https://learn.microsoft.com/power-bi/guidance/star-schema)
- [Microsoft Learn — DAX DISTINCTCOUNT](https://learn.microsoft.com/dax/distinctcount-function-dax)
- [Tableau Help — Data Model](https://help.tableau.com/current/pro/desktop/en-us/datasource_datamodel.htm)
- [Google Cloud — Looker modeling](https://cloud.google.com/looker/docs/what-is-lookml)
- [Microsoft Learn — Power Query overview](https://learn.microsoft.com/power-query/power-query-what-is-power-query)
