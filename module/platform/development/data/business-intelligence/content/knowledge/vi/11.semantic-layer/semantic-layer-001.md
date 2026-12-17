# Thiết kế tập dữ liệu và lớp ngữ nghĩa dùng chung

> **Chương:** Lớp ngữ nghĩa  
> **Mô-đun:** BUSINESS_INTELLIGENCE — xây dựng hệ thống báo cáo phục vụ quyết định kinh doanh; chuẩn hóa chỉ số, lập mô hình dữ liệu, thiết kế bảng tính và bảng điều khiển, kiểm tra số liệu, tổ chức cập nhật báo cáo với Excel, Power BI, Tableau hoặc Looker.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt **tập dữ liệu phân tích dùng chung (curated dataset)** với **lớp ngữ nghĩa (semantic layer)** và báo cáo trực quan.
- Thiết kế bảng sự kiện, bảng chiều, khóa, quan hệ và các trường mô tả theo **mức chi tiết (grain)**.
- Chuẩn hóa phép đo/KPI theo tên, công thức, đơn vị, điều kiện nghiệp vụ, kỳ ghi nhận và quy tắc tổng hợp.
- Công bố một bộ định nghĩa có thể dùng lại trong Excel, Power BI, Tableau hoặc Looker, đồng thời nhận biết giới hạn chia sẻ giữa các nền tảng.
- Thiết kế phân quyền, kiểm tra số liệu, theo dõi nguồn gốc, thời điểm cập nhật và vòng đời phiên bản semantic model.
- Dùng dữ liệu mẫu để đối soát các KPI, phát hiện đếm trùng đơn hoặc cộng sai tỷ lệ khi lọc theo vùng và sản phẩm.

## 2. Vì sao BI cần dữ liệu và ngữ nghĩa dùng chung?

Ba bộ phận cùng hỏi “doanh thu tháng này” nhưng có thể nhận ba con số khác nhau:

- Phòng kinh doanh cộng mọi dòng đơn hàng đã tạo.
- Phòng vận hành chỉ tính đơn hoàn tất, theo ngày hoàn tất.
- Phòng tài chính lấy giá trị đã hạch toán, theo chính sách ghi nhận doanh thu.

Ba con số không nhất thiết sai; **chúng trả lời những câu hỏi khác nhau**. Vấn đề là khi cùng một nhãn “Doanh thu” được áp cho những phép đo có định nghĩa khác nhau mà người sử dụng không được biết.

**Lớp ngữ nghĩa dùng chung** biến cấu trúc kỹ thuật của dữ liệu thành một bộ khái niệm kinh doanh được xác nhận: **doanh thu thuần**, **số đơn hoàn tất**, **biên lợi nhuận**, **khu vực**, **kỳ báo cáo**, **danh mục sản phẩm**. Thay vì người làm dashboard tự viết lại công thức, họ dùng những phép đo đã được quản trị.

Lớp ngữ nghĩa không làm dữ liệu nguồn tự động đúng. Nếu bảng nguồn thiếu giao dịch, mã sản phẩm chưa ánh xạ hoặc phép nối làm nhân đôi dòng, measure ở trên vẫn có thể sai. Vì vậy, dữ liệu phân tích được chuẩn hóa và semantic layer phải được thiết kế như **hai tầng bổ trợ**.

### 2.1. Bốn tầng trong kiến trúc báo cáo

| Tầng | Nội dung | Trách nhiệm | Ví dụ |
|---|---|---|---|
| **Nguồn và tích hợp** | POS, ERP, CRM, sự kiện, cập nhật/xóa, bản ghi đến muộn | Thu thập và ghi nhận đầy đủ, giữ lịch sử thay đổi cần thiết | Dòng đơn bán từ POS |
| **Tập dữ liệu phân tích dùng chung** | Fact, dimension, view/bảng đã chuẩn hóa, khóa, grain, loại trùng | Giữ một định nghĩa dữ liệu đáng tin cậy | `fact_sales_line`, `dim_store`, `dim_product` |
| **Lớp ngữ nghĩa** | Measure, dimension nghiệp vụ, hierarchy, quan hệ, định nghĩa thời gian, quyền | Giải thích số liệu và cách tổng hợp nhất quán | Net Revenue, Completed Orders, Gross Margin |
| **Báo cáo và ứng dụng** | Dashboard, PivotTable, khám phá dữ liệu, cảnh báo | Giúp người dùng ra quyết định | Báo cáo doanh thu theo vùng |

**Tập dữ liệu dùng chung** có thể gồm **nhiều bảng có quan hệ**, không nhất thiết là một bảng phẳng. Nối tất cả fact thanh toán, bán hàng và tồn kho vào cùng một bảng thường gây sai grain và nhân bản giá trị.

**Lưu ý về khả năng tái sử dụng:** có hệ thống cung cấp semantic model tập trung để nhiều báo cáo cùng kết nối, nhưng không mặc định mô hình Power BI có thể được Tableau hoặc Looker sử dụng trực tiếp mà vẫn giữ nguyên mọi measure và quyền. Giải pháp đa công cụ thường cần **bảng/view được quản trị cùng metric contract**, sau đó kiểm tra các cách triển khai phép đo giữa các nền tảng.

## 3. Các thành phần của lớp ngữ nghĩa

| Thành phần | Giải thích | Ví dụ |
|---|---|---|
| **Business entity** | Thực thể mà người dùng hiểu và muốn phân tích | Đơn hàng, cửa hàng, khách hàng, sản phẩm |
| **Fact** | Dữ liệu đo lường theo một quy trình và grain xác định | Một dòng sản phẩm thuộc đơn hoàn tất |
| **Dimension** | Thuộc tính dùng để lọc/nhóm | Vùng, tên cửa hàng, nhóm sản phẩm |
| **Measure / metric** | Phép đo với công thức và ngữ cảnh tổng hợp | Doanh thu thuần, số đơn duy nhất |
| **Relationship** | Quy tắc liên kết giữa các bảng/đối tượng | Fact nhiều dòng → một bản dim_product hợp lệ |
| **Hierarchy** | Các cấp có ý nghĩa để drill-down/roll-up | Vùng → cửa hàng; năm → tháng → ngày |
| **Time role** | Ý nghĩa của từng thời điểm | Ngày tạo, ngày hoàn tất, ngày thanh toán |
| **Security** | Quyền xem trường, dòng, đối tượng, xuất dữ liệu | Quản lý TP.HCM chỉ xem TP.HCM |
| **Metadata/lineage** | Định nghĩa, nguồn, chủ sở hữu, kỳ, phiên bản và lịch cập nhật | KPI v1.2, as-of 08:00, owner kinh doanh |

Một trường kỹ thuật tên `amount` không nên được đưa thẳng lên catalog dưới tên “Doanh thu” nếu chưa biết nó là **gross, net, collected cash, VAT-inclusive** hay giá trị hạch toán. Cần có **định nghĩa đầy đủ** và người chịu trách nhiệm xác nhận.

## 4. Thiết kế bộ dữ liệu phân tích dùng chung

### 4.1. Chọn quy trình nghiệp vụ và grain trước

Ví dụ chọn quy trình **bán hàng đã hoàn tất**. Phát biểu grain:

> Một dòng của `fact_sales_line` đại diện cho **một dòng hàng của một đơn hoàn tất** tại hệ thống nguồn, được xác định duy nhất bởi bộ (`source_system`, `order_id`, `line_no`) trong phiên bản dữ liệu hiện hành.

Với grain này, có thể tính doanh thu theo sản phẩm, cửa hàng và ngày. Nhưng **một đơn có thể có nhiều dòng**. Số dòng hàng không bằng số đơn, và đếm mã đơn duy nhất theo từng sản phẩm rồi cộng lại có thể cao hơn tổng toàn doanh nghiệp.

Các measure cơ sở nên được giữ ở grain dòng hàng, như `quantity`, `gross_amount_kvnd`, `line_discount_kvnd`, `net_amount_kvnd` và `cost_amount_kvnd`. Nếu giảm giá đầu đơn chưa được phân bổ hợp lệ, không được gán toàn bộ khoản giảm ấy vào từng dòng.

### 4.2. Các dimension dùng chung

| Bảng | Grain mong muốn | Thuộc tính | Cách sử dụng |
|---|---|---|---|
| `dim_date` | Một dòng cho mỗi ngày lịch nghiệp vụ | date_key, month, quarter, fiscal_period | Nhóm theo ngày/tháng/quý cùng quy ước |
| `dim_store` | Một cửa hàng hoặc phiên bản cửa hàng | store_key, store_code, region | Lọc và tổng hợp theo vùng |
| `dim_product` | Một sản phẩm hoặc phiên bản sản phẩm | product_key, sku, category | Phân tích doanh thu theo sản phẩm |
| `dim_customer` | Một khách hàng hoặc phiên bản khách hàng | customer_key, segment | Phân khúc, nếu nguồn/quyền hợp lệ |
| `fact_sales_line` | Một dòng hàng hợp lệ của đơn | các khóa dimension, order_key, net, cost | Tính KPI |

Thông thường quan hệ là **dimension một → fact nhiều**. Nếu dimension có lịch sử SCD Type 2, một mã sản phẩm có nhiều phiên bản trong các khoảng hiệu lực khác nhau. Fact phải liên kết **đúng một phiên bản** hoặc JOIN theo mã và ngày hiệu lực, đảm bảo các khoảng không chồng nhau.

Sơ đồ mô hình sao cơ bản:

~~~mermaid
flowchart LR
    DA[dim_date] --> F[fact_sales_line]
    ST[dim_store] --> F
    PR[dim_product] --> F
    CU[dim_customer nếu có] --> F
    F --> SE[Semantic model: measures và dimensions]
    SE --> RE[Dashboard / bảng tính / truy vấn]
~~~

### 4.3. Không JOIN trực tiếp các fact khác grain

Các quy trình khác có thể có `fact_payment` (một lần thanh toán), `fact_return` (một dòng hoàn hàng) và `fact_inventory_daily` (một ngày × kho × SKU). Cùng có `order_id` hoặc `date_key` **không có nghĩa** những bảng này có thể nối thẳng rồi cộng mọi measure.

Ví dụ một đơn có hai dòng hàng và hai giao dịch thanh toán: JOIN trên `order_id` sinh **bốn tổ hợp**. Doanh thu và tiền thu đều có nguy cơ bị nhân. Nếu báo cáo cần so sánh doanh thu và thu tiền theo đơn, hãy **tổng hợp từng fact về một dòng/đơn** trước khi nối; nếu cần theo sản phẩm, tính doanh thu ở fact dòng và chỉ phân bổ tiền thu xuống sản phẩm khi đã có quy tắc được phê duyệt.

## 5. Ví dụ xuyên suốt: một nguồn, nhiều KPI

### 5.1. Dữ liệu giả lập và giả định

Một doanh nghiệp bán lẻ có hai vùng TP.HCM và Hà Nội. Báo cáo cần **doanh thu thuần từ đơn hoàn tất**, **số đơn hoàn tất** và **biên lợi nhuận gộp** theo ngày, vùng, sản phẩm.

Giả định:

- Nguồn duy nhất là `POS_A`, mọi đơn mẫu có trạng thái `COMPLETED`.
- Mỗi đơn có một vùng và ngày hoàn tất; một đơn có thể có nhiều dòng sản phẩm.
- Ngày báo cáo là **ngày hoàn tất** theo `Asia/Ho_Chi_Minh`.
- Tiền tính bằng **nghìn đồng (nghìn VND)**; không có hoàn hàng, thuế, phí, ngoại tệ hay giảm giá cấp đơn.
- `unit_cost_kvnd` là giá vốn đơn vị **tại giao dịch**; không dùng giá vốn hiện tại của sản phẩm để thay giá vốn lịch sử.
- `Gross = quantity × unit_price`; `Net = Gross − line_discount`; `Cost = quantity × unit_cost`; `Gross profit = Net − Cost`.

**Bảng dòng bán (đơn giá, giảm giá, giá vốn đều bằng nghìn đồng):**

| order_id | line_no | Ngày hoàn tất | Vùng | Sản phẩm | SL | Đơn giá | Giảm giá | Giá vốn/đv |
|---|---:|---|---|---|---:|---:|---:|---:|
| O100 | 1 | 03/11/2026 | TP.HCM | P01 | 2 | 300 | 50 | 180 |
| O100 | 2 | 03/11/2026 | TP.HCM | P02 | 1 | 200 | 0 | 120 |
| O101 | 1 | 03/11/2026 | Hà Nội | P01 | 1 | 300 | 20 | 180 |
| O102 | 1 | 04/11/2026 | Hà Nội | P03 | 3 | 100 | 0 | 60 |
| O103 | 1 | 04/11/2026 | TP.HCM | P02 | 2 | 200 | 40 | 120 |

### 5.2. Tính kết quả tại grain dòng

| Dòng | Gross | Discount | Net | Cost | Gross profit |
|---|---:|---:|---:|---:|---:|
| O100/1 | 600 | 50 | 550 | 360 | 190 |
| O100/2 | 200 | 0 | 200 | 120 | 80 |
| O101/1 | 300 | 20 | 280 | 180 | 100 |
| O102/1 | 300 | 0 | 300 | 180 | 120 |
| O103/1 | 400 | 40 | 360 | 240 | 120 |
| **Tổng** | **1.800** | **110** | **1.690** | **1.080** | **610** |

Tổng **số lượng bán = 9**, **số dòng = 5**, **số đơn duy nhất = 4**. Giá trị đơn trung bình (AOV) = `1.690 / 4 = 422,5` nghìn đồng/đơn. Biên lợi nhuận gộp = `610 / 1.690 × 100 ≈ 36,09%`.

### 5.3. Khi lọc theo vùng

| Vùng | Net | Cost | Gross profit | Đơn duy nhất | Gross margin |
|---|---:|---:|---:|---:|---:|
| TP.HCM | 1.110 | 720 | 390 | 2 | 35,14% |
| Hà Nội | 580 | 360 | 220 | 2 | 37,93% |
| **Toàn bộ** | **1.690** | **1.080** | **610** | **4** | **36,09%** |

Không được lấy trung bình đơn giản của **35,14% và 37,93%** để ra biên toàn công ty. Đúng là `(390 + 220) / (1.110 + 580) = 610 / 1.690 ≈ 36,09%`. Tỷ lệ cần tính lại từ **tử số/mẫu số đã tổng hợp ở ngữ cảnh lọc hiện tại**.

### 5.4. Khi lọc theo ngày và sản phẩm

| Ngày | Net | Số đơn duy nhất |
|---|---:|---:|
| 03/11/2026 | 1.030 | 2 |
| 04/11/2026 | 660 | 2 |
| **Tổng** | **1.690** | **4** |

| Sản phẩm | Net | Số đơn có sản phẩm |
|---|---:|---:|
| P01 | 830 | 2 |
| P02 | 560 | 2 |
| P03 | 300 | 1 |
| **Tổng net** | **1.690** | **Tổng đơn duy nhất vẫn là 4** |

Cộng số đơn từng nhóm cho ra **2 + 2 + 1 = 5**, vì O100 được đếm trong cả P01 và P02. Phép đo `Completed Orders` phải đếm **distinct khóa đơn** trên tập fact đã lọc, không cộng các ô số đơn theo sản phẩm.

## 6. Chuẩn hóa metric thành hợp đồng ngữ nghĩa

Một measure được dùng chính thức không chỉ có tên và công thức. Nên lưu:

| Thuộc tính | Ví dụ cho KPI |
|---|---|
| **metric_id** | `NET_REVENUE_COMPLETED` |
| **Tên nghiệp vụ** | Doanh thu thuần từ đơn hoàn tất |
| **Mục đích** | Đánh giá hiệu quả bán hàng đã hoàn tất |
| **Grain nguồn** | Một dòng sản phẩm của đơn |
| **Công thức** | `SUM(quantity × unit_price_kvnd − line_discount_kvnd)` |
| **Điều kiện** | Đơn COMPLETED, loại đơn hủy theo quy tắc được duyệt |
| **Ngày ghi nhận** | completed_at theo Asia/Ho_Chi_Minh |
| **Đơn vị** | Nghìn VND |
| **Tính cộng được** | Cộng theo ngày/vùng/sản phẩm khi không nhân fact |
| **Chủ sở hữu** | Bộ phận kinh doanh, phối hợp nhóm dữ liệu |
| **Phiên bản** | Ví dụ v1.0; trạng thái Draft/Certified/Deprecated |
| **Làm mới** | Chu kỳ, cut-off/as-of, trạng thái tạm tính/đã khóa |
| **Quyền** | Theo khu vực người dùng được phép truy cập |

### 6.1. Danh mục measures tối thiểu

| Measure | Quy tắc tính | Ghi chú |
|---|---|---|
| **Gross Revenue** | `SUM(quantity × unit_price_kvnd)` | Đã lọc dòng đủ điều kiện |
| **Line Discount** | `SUM(line_discount_kvnd)` | Không tự bao gồm giảm giá cấp đơn |
| **Net Revenue** | `Gross Revenue − Line Discount` | Cộng được trên grain dòng |
| **Cost** | `SUM(quantity × unit_cost_kvnd)` | Giá vốn lịch sử tại giao dịch |
| **Gross Profit** | `Net Revenue − Cost` | Có thể cộng khi cùng phạm vi tiền tệ |
| **Gross Margin %** | `Gross Profit / Net Revenue` | Không cộng hoặc trung bình % tùy tiện |
| **Units Sold** | `SUM(quantity)` | Cộng được nếu không nhân dòng |
| **Completed Orders** | `COUNT DISTINCT order_key` | Không cộng các distinct ở nhóm chồng nhau |
| **Average Order Value** | `Net Revenue / Completed Orders` | Tính lại theo bộ lọc hiện tại |

Khi có nhiều hệ thống, `order_id` có thể trùng. Tạo `order_key` chuẩn duy nhất hoặc đếm khóa ghép (`source_system`, `order_id`) theo đúng hợp đồng dữ liệu.

### 6.2. Chuẩn hóa dimension và thời gian

Semantic layer cần có nhãn và logic phân cấp như `vùng → cửa hàng`, `danh mục → sản phẩm` và `năm → quý → tháng → ngày`. Nhưng phải xác định:

- Vùng là vùng **hiện hành** của cửa hàng hay vùng **tại thời điểm giao dịch**?
- Ngày của KPI là **ngày hoàn tất** hay **ngày tạo/thu tiền**?
- Tuần bắt đầu thứ Hai hay Chủ nhật? Kỳ tài chính có khác tháng dương lịch không?
- Một sản phẩm có **một** hay **nhiều** danh mục tại cùng mốc?
- Một trường số thể hiện **VND** hay **nghìn VND**?

Đối với cùng một KPI, bộ lọc mặc định và date role phải nhất quán giữa các dashboard. Không nên để một dashboard dùng `created_at`, dashboard khác dùng `completed_at` nhưng cả hai cùng hiển thị “doanh thu theo ngày”.

## 7. SQL chuẩn hóa phép tính và kiểm tra kết quả

### 7.1. Truy vấn minh họa tự chứa

Đoạn SQL dùng cú pháp **PostgreSQL** với đúng năm dòng dữ liệu giả lập, có thể dùng để đối chiếu kết quả theo vùng:

~~~sql
WITH sales_lines (
    order_id, line_no, completed_date, region, product_id,
    quantity, unit_price_kvnd, discount_kvnd, unit_cost_kvnd
) AS (
    VALUES
      ('O100', 1, DATE '2026-11-03', 'HCM', 'P01', 2, 300, 50, 180),
      ('O100', 2, DATE '2026-11-03', 'HCM', 'P02', 1, 200,  0, 120),
      ('O101', 1, DATE '2026-11-03', 'HN',  'P01', 1, 300, 20, 180),
      ('O102', 1, DATE '2026-11-04', 'HN',  'P03', 3, 100,  0,  60),
      ('O103', 1, DATE '2026-11-04', 'HCM', 'P02', 2, 200, 40, 120)
),
line_metrics AS (
    SELECT
        region,
        order_id,
        quantity,
        quantity * unit_price_kvnd - discount_kvnd AS net_kvnd,
        quantity * unit_cost_kvnd AS cost_kvnd
    FROM sales_lines
)
SELECT
    region,
    SUM(net_kvnd) AS net_revenue_kvnd,
    SUM(cost_kvnd) AS cost_kvnd,
    SUM(net_kvnd - cost_kvnd) AS gross_profit_kvnd,
    COUNT(DISTINCT order_id) AS completed_orders,
    ROUND(
        100.0 * SUM(net_kvnd - cost_kvnd)
        / NULLIF(SUM(net_kvnd), 0), 2
    ) AS gross_margin_pct
FROM line_metrics
GROUP BY region
ORDER BY region;
~~~

Kết quả kỳ vọng: HCM **net 1.110, cost 720, profit 390, orders 2, margin 35,14%**; HN **net 580, cost 360, profit 220, orders 2, margin 37,93%**.

Đây là truy vấn đối chiếu số học, **chưa tự tạo một semantic layer**. Trong hệ thống thật cần đặt công thức, trường dữ liệu, quyền truy cập và ngữ nghĩa thời gian vào mô hình dùng chung, có chủ sở hữu và phiên bản.

### 7.2. SQL kiểm tra khóa fact trùng

~~~sql
SELECT
    source_system,
    order_id,
    line_no,
    COUNT(*) AS row_count
FROM fact_sales_line
GROUP BY source_system, order_id, line_no
HAVING COUNT(*) > 1;
~~~

Trên fact **trạng thái hiện hành**, kỳ vọng không có dòng. Nếu bảng chứa nhiều bản lịch sử hợp lệ, phải lọc bản hiện hành hoặc xét khóa phiên bản trước khi kiểm tra.

### 7.3. SQL kiểm tra chiều có nhiều bản khớp

~~~sql
SELECT
    f.sales_line_key,
    COUNT(p.product_key) AS matched_versions
FROM fact_sales_line AS f
LEFT JOIN dim_product_history AS p
  ON p.source_system = f.source_system
 AND p.source_product_code = f.source_product_code
 AND f.completed_date >= p.valid_from
 AND (
      p.valid_to IS NULL
      OR f.completed_date < p.valid_to
 )
GROUP BY f.sales_line_key
HAVING COUNT(p.product_key) <> 1;
~~~

Đây là **mẫu kiểm tra** cho mô hình có lịch sử sản phẩm. Số khớp 0 biểu thị chưa ánh xạ; lớn hơn 1 biểu thị nguy cơ nhân bản fact. Cả hai phải được xử lý trước khi khẳng định báo cáo đã hoàn chỉnh.

### 7.4. Đối soát sau JOIN

Với JOIN chỉ nhằm bổ sung tên cửa hàng từ một dimension N:1, số dòng và tổng Net của fact **phải được giữ nguyên**. Đặt kiểm thử tự động theo các bước:

1. Tính `COUNT(*)`, `COUNT(DISTINCT sales_line_key)` và `SUM(net_amount_kvnd)` của fact gốc.
2. LEFT JOIN vào dimension bằng khóa/phiên bản hợp lệ.
3. Tính lại ba chỉ số trên và đếm các fact khớp 0, 1 hoặc nhiều dimension.
4. Chặn công bố nếu số dòng/tổng tiền bị nhân; báo ngoại lệ cho fact thiếu mã tham chiếu.
5. Ghi snapshot, thời điểm, phiên bản mapping và kết quả PASS/FAIL.

Với tập dữ liệu mẫu: **5 dòng, Net 1.690** trước và sau bước gắn dimension là kỳ vọng. Không dùng `SELECT DISTINCT` để che fan-out: hai giao dịch hợp lệ có thể có các giá trị giống nhau.

## 8. Triển khai phép đo trong các công cụ BI

### 8.1. Power BI: semantic model và DAX

Power BI có thể công bố semantic model chứa quan hệ, dimension, measure và vai trò bảo mật. Giả sử bảng `fact_sales_line` đã được chuẩn hóa để chỉ gồm đơn COMPLETED và có `order_key` duy nhất theo đơn:

~~~dax
Net Revenue :=
SUM ( fact_sales_line[net_amount_kvnd] )

Cost :=
SUM ( fact_sales_line[cost_amount_kvnd] )

Gross Profit :=
[Net Revenue] - [Cost]

Gross Margin % :=
DIVIDE ( [Gross Profit], [Net Revenue] )

Completed Orders :=
DISTINCTCOUNT ( fact_sales_line[order_key] )

Average Order Value :=
DIVIDE ( [Net Revenue], [Completed Orders] )
~~~

`order_key` cần phản ánh một đơn **trên toàn bộ các nguồn**, không phải `line_no` hay mã đơn có thể trùng giữa nguồn. Nếu fact còn PENDING/CANCELLED, phải thực thi bộ lọc nghiệp vụ ở mô hình hoặc measure; không giả định một cột tên `net` đã đủ điều kiện để được tính.

### 8.2. Looker: mô hình LookML

Looker có thể khai báo dimension, measure và quan hệ trong LookML. Ví dụ minh họa:

~~~lookml
view: sales_lines {
  sql_table_name: analytics.fact_sales_line ;;

  dimension: sales_line_key {
    primary_key: yes
    type: string
    sql: ${TABLE}.sales_line_key ;;
  }

  dimension: order_key {
    type: string
    sql: ${TABLE}.order_key ;;
  }

  measure: net_revenue {
    type: sum
    sql: ${TABLE}.net_amount_kvnd ;;
  }

  measure: completed_orders {
    type: count_distinct
    sql: ${order_key} ;;
  }
}
~~~

Ví dụ giả định `sales_line_key` là khóa duy nhất và dữ liệu đã hợp lệ. Khi triển khai cần cấu hình Explore, JOIN, các quyền và kiểm thử metric; không xem một đoạn định nghĩa measure là thay thế đầy đủ cho mô hình. **Looker** dùng LookML khác với **Looker Studio**, hai sản phẩm không có cùng mọi khả năng quản trị semantic layer.

### 8.3. Tableau: nguồn dữ liệu được công bố và calculations

Tableau có thể sử dụng nguồn dữ liệu được quản trị, quan hệ logic và trường tính toán:

~~~text
// Net Revenue
SUM([net_amount_kvnd])

// Gross Profit
SUM([net_amount_kvnd]) - SUM([cost_amount_kvnd])

// Gross Margin
IF SUM([net_amount_kvnd]) = 0 THEN NULL
ELSE
    (SUM([net_amount_kvnd]) - SUM([cost_amount_kvnd]))
    / SUM([net_amount_kvnd])
END
~~~

Cần kiểm tra quan hệ và grain: công thức SUM đúng **không thể tự sửa** một JOIN vật lý làm nhân đôi dòng. Khi dùng đếm đơn, `COUNTD([order_id])` chỉ an toàn nếu mã đơn đã duy nhất trong toàn bộ phạm vi dữ liệu; nếu có nhiều nguồn, cần order_key chuẩn.

### 8.4. Excel: dùng nguồn đã được kiểm soát

Excel có thể tiêu thụ view/bảng chuẩn qua Power Query, dùng PivotTable để nhóm theo vùng/sản phẩm, hoặc dùng Data Model/Power Pivot với measures khi môi trường hỗ trợ. Cần bảo đảm:

- Không nhân bản logic tính Net trong nhiều workbook độc lập.
- Kiểm tra trường mã như SKU/order ở kiểu **Text**, nhất là mã có số 0 ở đầu.
- Khi tính số đơn hoặc tỷ lệ, dùng mô hình/measure đúng grain; đừng lấy SUM đơn giản các nhóm đã đếm distinct.
- Ghi rõ thời điểm nạp dữ liệu, khoảng kỳ và đơn vị `nghìn VND`.
- Nếu workbook là bản xuất cố định, cần nhãn phiên bản; không trình bày nó như dữ liệu trực tiếp tự cập nhật.

### 8.5. Định nghĩa nhất quán quan trọng hơn công cụ

| Công cụ | Vị trí thường đặt logic | Điểm cần xác nhận |
|---|---|---|
| **Excel** | Nguồn chuẩn, Power Query/Data Model/Power Pivot | Cách refresh, khóa, đơn vị, phép đo distinct |
| **Power BI** | Semantic model, DAX, quan hệ | Filter context, date role, quan hệ, RLS |
| **Tableau** | Published data source, relationships, calculated fields | Join/relationship, aggregation và quyền |
| **Looker** | LookML model, Explore, measures | Khóa chính, cardinality, phép đo và quyền |

Không tự động giả định một semantic model đã được công bố ở nền tảng A sẽ giữ nguyên mọi logic trong nền tảng B. Khi đa công cụ, cần **hợp đồng KPI dùng chung và bộ phép kiểm tra cho từng công cụ**.

## 9. Quyền truy cập, phân cấp và bảo mật

Lớp ngữ nghĩa dùng chung thường phục vụ nhiều vai trò. Ví dụ: trưởng phòng kinh doanh được xem toàn bộ dữ liệu, quản lý vùng TP.HCM chỉ xem vùng mình quản lý.

- **Row-level security (RLS):** hạn chế các dòng mà một vai trò được phép truy vấn. Với mẫu dữ liệu, quản lý TP.HCM phải thấy **Net 1.110, Orders 2**, không thấy các giao dịch Hà Nội.
- **Object/column-level restrictions:** hạn chế trường nhạy cảm như dữ liệu nhận dạng khách hàng hoặc giá vốn nếu vai trò không có quyền.
- **Quyền truy cập nguồn:** không để người dùng đi vòng RLS bằng cách truy vấn trực tiếp một bảng nguồn dùng tài khoản đặc quyền.
- **Xuất dữ liệu và chia sẻ:** kiểm soát quyền download, xuất chi tiết, cấp quyền cho tài khoản dịch vụ và các báo cáo dẫn xuất.

**Ẩn lựa chọn “Hà Nội” trên bộ lọc dashboard không phải RLS.** Quyền cần được áp dụng ở tầng truy vấn hoặc nguồn dữ liệu thực tế. Cần kiểm thử bằng tài khoản/role tương ứng và xác nhận không có dữ liệu bị rò rỉ qua tổng hợp hoặc tính năng drill-through.

Cũng cần định nghĩa rõ **trạng thái phân cấp theo thời gian**: khi cửa hàng chuyển vùng, báo cáo kỳ trước phân tích theo vùng lịch sử hay vùng hiện hành? Hai cách đều có thể có nhu cầu, nhưng semantic layer phải đặt tên rõ và không âm thầm đổi cách hiểu.

## 10. Data lineage, độ tươi và khả năng giải thích

Người dùng cần hiểu một con số **đến từ đâu, được tính như thế nào và có cập nhật đến khi nào**.

~~~mermaid
flowchart TD
    A[POS: đầu đơn và dòng hàng] --> B[ETL/ELT: kiểm tra, loại trùng, xử lý sửa đổi]
    B --> C[Curated fact + dimension]
    C --> D[Semantic model: Net, Orders, Margin]
    D --> E[Dashboard vùng]
    D --> F[Dashboard sản phẩm]
    D --> G[Bảng tính/phân tích được phân quyền]
~~~

Tối thiểu nên lưu hoặc hiển thị:

| Nhóm metadata | Ví dụ |
|---|---|
| **Nguồn** | Hệ thống POS_A, pipeline batch/log ID |
| **Kỳ và mốc dữ liệu** | Ngày nghiệp vụ, `as_of_at`, `last_refresh_at` |
| **Trạng thái** | Tạm tính, đã đối soát, đã khóa, phiên bản phát hành điều chỉnh |
| **Chất lượng** | Số giao dịch thiếu mã, trùng khóa, tổng chênh so với nguồn |
| **Định nghĩa** | Phiên bản metric/model và ngày hiệu lực |
| **Chủ sở hữu** | Data owner, người phụ trách vận hành dữ liệu |
| **Quyền** | Vai trò và phạm vi dữ liệu được phép xem |

Một dashboard “vừa refresh” chưa chắc đã có **đầy đủ dữ liệu nguồn**. Độ tươi dữ liệu phải kết hợp thời điểm cập nhật, mức hoàn chỉnh nguồn, lịch khóa kỳ và cách xử lý dữ liệu đến muộn.

## 11. Quản trị phiên bản và chứng nhận KPI

Semantic model dùng chung là **một sản phẩm dữ liệu** cần có vòng đời:

1. **Đề xuất:** nhận câu hỏi kinh doanh, nhu cầu phân tích và người dùng mục tiêu.
2. **Phân tích:** xác nhận grain, nguồn, thời gian, công thức, dữ liệu thiếu và quyền.
3. **Thiết kế:** tạo curated tables, dimensions, measures, nhãn, phân cấp.
4. **Kiểm thử:** so kết quả trên dữ liệu chuẩn và nhiều bộ lọc, bao gồm tài khoản phân quyền.
5. **Phê duyệt:** chủ nghiệp vụ xác nhận định nghĩa, nhóm dữ liệu xác nhận khả năng vận hành.
6. **Công bố:** gắn phiên bản và trạng thái `Draft`, `Certified` hoặc `Deprecated` theo quy ước nội bộ.
7. **Giám sát:** độ tươi, chất lượng, phản hồi sai lệch, tác động tới báo cáo.
8. **Thay đổi:** kiểm tra phụ thuộc, thông báo, phát hành phiên bản mới và hỗ trợ chuyển đổi.

### 11.1. Thay đổi tương thích và thay đổi ngữ nghĩa

| Thay đổi | Tác động | Quyết định quản trị |
|---|---|---|
| Thêm mô tả cho measure | Thường không đổi số | Cập nhật tài liệu và kiểm tra giao diện |
| Thêm phân cấp từ cửa hàng lên vùng | Có thể thêm khả năng lọc/nhóm | Kiểm tra quan hệ và dữ liệu lịch sử |
| Đổi **ngày tạo** sang **ngày hoàn tất** | Thay đổi định nghĩa thời gian | Cần phê duyệt và so số trước/sau |
| Đổi đếm dòng thành đếm **mã đơn duy nhất** | Có thể sửa sai KPI trên mọi báo cáo | Kiểm thử hồi quy và thông báo ảnh hưởng |
| Đổi từ VND thành **nghìn VND** | Rủi ro lệch hệ số 1.000 | Thay nhãn/đơn vị, kiểm thử và quản trị phiên bản |
| Đổi cách xử lý đơn hủy/hoàn hàng | Thay đổi tập dữ liệu hợp lệ | Chốt với chủ nghiệp vụ, kiểm tra báo cáo lịch sử |
| Loại bỏ measure/cột đã dùng | Có thể phá báo cáo | Thông báo deprecation, kiểm tra dependency và chuyển đổi |
| Thay đổi RLS/quyền xem giá vốn | Rủi ro lộ dữ liệu hoặc chặn nhầm | Kiểm thử vai trò trước phát hành |

Không tự sửa định nghĩa KPI đã chứng nhận mà không ghi dấu vết. Người dùng phải biết con số lịch sử được công bố với **phiên bản định nghĩa nào** và liệu có phát hành lại sau điều chỉnh hay không.

## 12. Bộ kiểm thử chấp nhận

Áp dụng trên dữ liệu ở mục 5:

| Mã | Tình huống | Kết quả kỳ vọng |
|---|---|---|
| **AC-01** | Kiểm tra khóa fact | 5 dòng, 5 khóa (`source_system`, `order_id`, `line_no`) riêng biệt |
| **AC-02** | Xem toàn bộ 03–04/11/2026 | Gross **1.800**, discount **110**, Net **1.690**, Cost **1.080**, Profit **610** |
| **AC-03** | Kiểm tra số lượng và đơn | 9 đơn vị bán, 4 mã đơn duy nhất; không lấy 5 dòng làm số đơn |
| **AC-04** | Lọc TP.HCM | Net **1.110**, Cost **720**, Profit **390**, Orders **2** |
| **AC-05** | Lọc Hà Nội | Net **580**, Cost **360**, Profit **220**, Orders **2** |
| **AC-06** | Biên lợi nhuận toàn công ty | **36,09%**, từ 610/1.690, không trung bình hai tỷ lệ vùng |
| **AC-07** | Lọc ngày | 03/11 Net **1.030**, 04/11 Net **660** |
| **AC-08** | Nhóm theo sản phẩm và đếm đơn | P01: 2, P02: 2, P03: 1; tổng distinct toàn bộ vẫn **4** |
| **AC-09** | JOIN fact với dimension | Số dòng và Net trước/sau JOIN không đổi; phát hiện mã thiếu/trùng |
| **AC-10** | Truy cập bằng role quản lý TP.HCM | Không thấy/không xuất được giao dịch Hà Nội |
| **AC-11** | Cùng kỳ, bộ lọc, role và snapshot trên hai công cụ | KPI có kết quả nhất quán trong giới hạn làm tròn |
| **AC-12** | Dữ liệu đến muộn hoặc refresh thất bại | Có trạng thái, mốc as-of và thông báo; không gắn nhãn chính thức sai |
| **AC-13** | Thay đổi định nghĩa metric | Có phê duyệt, phiên bản, bảng chênh trước/sau và kiểm thử phụ thuộc |
| **AC-14** | Mẫu số Net = 0 | Trả blank/NULL hoặc trạng thái không xác định theo quy tắc đã duyệt |

AC-10 phải được kiểm chứng bằng tài khoản, quyền và môi trường triển khai thực tế; bản vẽ mô hình không chứng minh đã có bảo mật. AC-11 yêu cầu **cùng quyền, cùng kỳ, cùng snapshot và cùng quy tắc KPI**, không so hai báo cáo được refresh ở hai mốc khác nhau rồi kết luận hệ thống sai.

Với mỗi kiểm thử lưu: dữ liệu đầu vào, bộ lọc, phiên bản, thời điểm, quyền, kết quả kỳ vọng, kết quả thực tế, bằng chứng và PASS/FAIL.

## 13. Lỗi phổ biến và cách phòng tránh

| Sai lầm | Hậu quả | Cách phòng tránh |
|---|---|---|
| Mỗi dashboard có một công thức KPI riêng | Cùng nhãn nhưng số khác nhau | Quản lý metric catalog, measure chung |
| Nối nhiều fact vào một bảng phẳng | Nhân bản dòng và doanh thu | Xác định grain, giữ fact riêng, tổng hợp khi cần |
| Dùng tên hoặc mã không đầy đủ làm khóa | Nhầm sản phẩm/khách hàng giữa nguồn | Khóa chuẩn có ngữ cảnh, quản lý mapping |
| SUM các số đơn distinct từng sản phẩm | Đếm một đơn nhiều lần | Distinct ở phạm vi truy vấn cuối cùng |
| Trung bình các phần trăm nhóm | Tỷ lệ toàn công ty sai | Tính lại từ tử số/mẫu số tổng hợp |
| Không ghi múi giờ, kỳ, đơn vị | Lệch thời gian hoặc hệ số tiền | Metric contract có đủ metadata |
| Dùng giá vốn sản phẩm hiện hành cho giao dịch quá khứ | Lợi nhuận lịch sử đổi sai | Giữ giá vốn theo giao dịch hoặc quy tắc lịch sử |
| Dùng bộ lọc dashboard thay cho bảo mật | Có thể lộ dữ liệu qua truy vấn khác | Áp dụng RLS/quyền tại tầng truy vấn và nguồn |
| Chỉ kiểm tra refresh thành công | Không nhận ra nguồn thiếu dữ liệu | Kiểm tra as-of, độ hoàn chỉnh và đối soát |
| Sửa metric đã công bố không có phiên bản | Không giải thích được số lịch sử | Quy trình phê duyệt, phát hành và kiểm thử hồi quy |

## 14. Bài tập vận dụng

Một doanh nghiệp muốn dùng một tập dữ liệu bán hàng chung cho nhóm phân tích trong Excel, Power BI và Tableau. Mọi dòng dưới đây thuộc đơn `COMPLETED` trong ngày **05/11/2026** theo giờ Việt Nam; nguồn duy nhất `POS_B`, tiền tính bằng **nghìn đồng**, không có thuế, phí, hoàn trả hoặc giảm giá đầu đơn.

| order_id | line_no | Vùng | Sản phẩm | SL | Đơn giá | Giảm giá | Giá vốn/đv |
|---|---:|---|---|---:|---:|---:|---:|
| Q201 | 1 | Bắc | A | 2 | 150 | 20 | 80 |
| Q201 | 2 | Bắc | B | 1 | 250 | 0 | 140 |
| Q202 | 1 | Nam | A | 1 | 150 | 10 | 80 |

**Yêu cầu:**

1. Phát biểu grain và khóa nghiệp vụ của `fact_sales_line`; đề xuất ba dimension.
2. Viết định nghĩa Net Revenue, Cost, Gross Profit và Completed Orders; nêu measure không được cộng theo các nhóm chồng lấn.
3. Tính Net, Cost, Gross Profit, Gross Margin và số đơn của toàn bộ tập.
4. Tính Net theo vùng Bắc/Nam và sản phẩm A/B. Giải thích vì sao cộng số đơn có A với số đơn có B cho kết quả lớn hơn số đơn duy nhất.
5. Nêu một quy tắc RLS cho quản lý vùng Nam và cách kiểm thử.
6. Nêu ba metadata quan trọng cần có khi công bố model và cách kiểm tra Excel, Power BI và Tableau cho ra cùng kết quả.
7. Phòng kinh doanh muốn đổi `Net Revenue` sang chỉ tính **đơn đã thanh toán** thay vì **đơn hoàn tất**. Đây là loại thay đổi gì? Cần xử lý thế nào?

### Gợi ý tự đối chiếu

- **Grain:** một dòng hàng của một đơn hoàn tất từ POS_B, khóa (`source_system`, `order_id`, `line_no`). Dimension: ngày hoàn tất, vùng/cửa hàng, sản phẩm.
- **Measures:** Net = SUM(qty × unit_price − discount); Cost = SUM(qty × unit_cost); Gross Profit = Net − Cost; Completed Orders = COUNT DISTINCT khóa đơn. Biên và đơn distinct không được SUM tùy tiện qua các nhóm giao nhau.
- **Tính toàn bộ:** Q201/A Net `2×150−20 = 280`, Cost 160; Q201/B Net 250, Cost 140; Q202/A Net 140, Cost 80. Tổng **Net 670**, **Cost 380**, **Gross Profit 290** nghìn đồng; Gross Margin `290/670 ×100 ≈ 43,28%`; **2 đơn**.
- **Theo vùng:** Bắc **530**, Nam **140**. **Theo sản phẩm:** A **420**, B **250**. Đơn có A = 2, có B = 1; tổng distinct toàn bộ chỉ **2**, vì Q201 xuất hiện ở cả A và B.
- **RLS:** role quản lý Nam chỉ được truy vấn fact vùng Nam; kiểm thử Net = **140** và không thể xem/xuất bản ghi Bắc dù đổi bộ lọc.
- **Metadata:** tên và phiên bản metric, grain/đơn vị, mốc as-of, chủ sở hữu và trạng thái chứng nhận. So cùng dữ liệu, kỳ, quyền và bộ lọc ở các công cụ: Net **670**, Orders **2**.
- **Đổi từ COMPLETED sang PAID:** là **thay đổi ngữ nghĩa trọng yếu** về điều kiện và có thể cả thời gian ghi nhận. Cần xác nhận nguồn thanh toán, kiểm tra grain/đối soát, xin phê duyệt, quản lý phiên bản và thông báo các báo cáo chịu ảnh hưởng; không âm thầm sửa metric chính thức.

## 15. Ghi nhớ

Tập dữ liệu dùng chung cần có **grain, khóa, fact/dimension và chất lượng dữ liệu đáng tin cậy**. Lớp ngữ nghĩa dùng chung cần có **KPI, dimension, quan hệ, thời gian, đơn vị, quyền và metadata được chuẩn hóa**. Để Excel, Power BI, Tableau và Looker trả lời nhất quán, phải truy vấn **cùng định nghĩa, cùng phạm vi, cùng quyền và cùng phiên bản dữ liệu**, chứ không chỉ dùng chung tên cột. Semantic model được công bố cần kèm đối soát số liệu, kiểm thử quyền, theo dõi độ tươi và quản trị phiên bản để người sử dụng có thể tin và giải thích kết quả.
