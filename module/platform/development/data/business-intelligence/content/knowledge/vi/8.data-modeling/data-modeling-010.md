# Ngăn nhân bản số liệu do phép nối và sai mức chi tiết

> **Chương:** Mô hình dữ liệu  
> **Mô-đun:** BUSINESS_INTELLIGENCE — xây dựng hệ thống báo cáo phục vụ quyết định kinh doanh; chuẩn hóa chỉ số, lập mô hình dữ liệu, thiết kế bảng tính và bảng điều khiển, kiểm tra số liệu, tổ chức cập nhật báo cáo bằng Excel, Power BI, Tableau hoặc Looker.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích vì sao một phép `JOIN` có thể nhân bản dòng và làm sai KPI dù dữ liệu nguồn đúng.
- Xác định **mức chi tiết (grain)** của mỗi bảng và **lực lượng quan hệ (cardinality)** trước khi nối dữ liệu.
- Phát hiện các kiểu nối gây sai: nối hai bảng chi tiết khác grain, bảng chiều có khóa trùng, khoảng hiệu lực chồng nhau, bảng cầu nhiều–nhiều và thiếu trường trong khóa nối.
- Chọn cách xử lý phù hợp: giữ riêng các bảng sự kiện, tổng hợp về grain chung, dùng dimension duy nhất, hoặc phân bổ theo quy tắc đã duyệt.
- Kiểm tra trước/sau JOIN bằng số dòng, khóa duy nhất, tổng giá trị, số bản ghi không khớp và số bản ghi khớp nhiều lần.
- Thiết kế KPI nhất quán trong Excel, Power BI, Tableau hoặc Looker mà không che lỗi mô hình bằng `DISTINCT` hoặc phép tính vá ở dashboard.

## 2. Vì sao JOIN có thể làm doanh thu tăng dù không có giao dịch mới?

Một báo cáo doanh thu dùng bảng dòng đơn hàng và bảng thanh toán. Người xây báo cáo nối hai bảng theo mã đơn để hiển thị doanh thu cùng số tiền đã thanh toán. Nếu một đơn có **hai dòng sản phẩm** và **hai giao dịch thanh toán**, phép nối theo mã đơn trả ra **bốn tổ hợp**. Mỗi giá trị bán hàng được lặp hai lần, và mỗi giá trị thanh toán cũng được lặp hai lần.

Vấn đề không nằm ở cú pháp `SUM`; nguyên nhân là **hai bảng mô tả hai loại bản ghi với grain khác nhau**:

- Một dòng bán hàng là **một dòng sản phẩm trong đơn**.
- Một dòng thanh toán là **một lần thanh toán của đơn**.

Cùng có `order_id` không có nghĩa hai bảng có quan hệ một–một. Trước khi chọn biểu đồ hay viết SQL, cần biết **một khóa ở bảng trái khớp tối đa bao nhiêu dòng ở bảng phải**.

**Nguyên tắc trung tâm:** với một phép nối dùng để gắn thuộc tính mô tả vào mỗi dòng fact, mỗi dòng fact phải khớp **nhiều nhất một** dòng dimension hợp lệ. Nếu yêu cầu mọi dòng fact đều phải có dimension, số khớp phải **đúng một**. Khi các bảng đều có nhiều dòng theo cùng một khóa, cần xác định lại grain đích và quy tắc tổng hợp.

## 3. Ba khái niệm bắt buộc xác định trước phép nối

### 3.1. Grain: mỗi dòng đại diện cho điều gì?

| Bảng | Phát biểu grain | Khóa nghiệp vụ gợi ý |
|---|---|---|
| `orders` | Một dòng cho một đơn hàng | (`source_system`, `order_id`) |
| `sales_lines` | Một dòng cho một dòng sản phẩm trong đơn | (`source_system`, `order_id`, `line_no`) |
| `payments` | Một dòng cho một giao dịch thanh toán | (`source_system`, `payment_id`) |
| `dim_product` | Một dòng cho một sản phẩm/phiên bản được quản trị | `product_key` hoặc khóa sản phẩm + hiệu lực |
| `daily_store_sales` | Một dòng cho một ngày × cửa hàng | (`business_date`, `store_id`) |
| `inventory_snapshot` | Một dòng cho một ngày × kho × SKU | (`snapshot_date`, `warehouse_id`, `sku`) |

Grain được phát biểu bằng **ý nghĩa nghiệp vụ**, không chỉ bằng danh sách tên cột. Khóa kỹ thuật như `row_id` có thể duy nhất ở mọi dòng nhưng không chứng minh bảng không có hai bản ghi trùng của cùng giao dịch.

### 3.2. Cardinality: một dòng có thể khớp mấy dòng?

| Quan hệ theo khóa nối | Ví dụ | Tác động cần kiểm tra |
|---|---|---|
| **1:1** | Một đơn và một bản tổng hợp duy nhất theo đơn | Thường không làm tăng số dòng nếu cả hai phía thực sự duy nhất |
| **N:1** | Nhiều dòng bán hàng → một sản phẩm hợp lệ trong dimension | Phù hợp để gắn thuộc tính mô tả vào fact |
| **1:N** | Một đơn → nhiều dòng hàng | Lặp thuộc tính cấp đơn theo số dòng; nguy hiểm khi SUM giá trị cấp đơn |
| **N:M** | Nhiều dòng hàng ↔ nhiều thanh toán qua mã đơn | Dễ phát sinh **fan-out**, nhân bản các chỉ tiêu của cả hai bảng |

Cardinality phải được kiểm tra **trên điều kiện nối thực tế**, bao gồm mã nguồn, ngày hiệu lực, tenant và điều kiện lọc; không chỉ dựa vào tên quan hệ trong sơ đồ.

### 3.3. Measure có được cộng qua grain mới không?

- **Cộng được:** doanh thu thuần ở mức dòng hàng, số lượng sản phẩm bán, nếu mỗi dòng xuất hiện đúng một lần và đơn vị nhất quán.
- **Không cộng trực tiếp:** số đơn duy nhất của từng sản phẩm, tỷ lệ chuyển đổi, biên lợi nhuận hoặc giá trung bình; cần tính lại theo tập dòng đáp ứng phạm vi lọc.
- **Bán cộng gộp (semi-additive):** tồn kho/dư nợ tại một thời điểm có thể cộng qua sản phẩm/kho ở **cùng mốc**, nhưng không cộng nhiều ngày để ra số tồn tháng.

Cần giữ được **tử số, mẫu số hoặc định danh gốc** cho những KPI không cộng được. Tổng các chỉ số nhóm có thể khác chỉ số trên toàn bộ tập nếu các nhóm chồng lên nhau.

## 4. Ví dụ xuyên suốt: JOIN bán hàng và thanh toán

### 4.1. Dữ liệu nguồn đã kiểm tra

Một cửa hàng muốn phân tích **doanh thu thuần** theo sản phẩm và **tiền đã thu** theo đơn. Giả định:

- Nguồn duy nhất là `POS_A`, tất cả đơn đã hoàn tất và thanh toán trong ví dụ đều là giao dịch thu thành công.
- Một dòng bán hàng có khóa (`source_system`, `order_id`, `line_no`).
- Một giao dịch thanh toán có `payment_id` riêng; một đơn có thể thanh toán nhiều lần.
- Tiền tính bằng **nghìn đồng**; chưa xét thuế, phí, hoàn hàng hoặc chênh lệch ngoại tệ.
- Doanh thu thuần dòng = `quantity × unit_price_kvnd − discount_kvnd`.
- Dữ liệu dùng để minh họa diễn ra trong **03–04/11/2026**, ngày nghiệp vụ theo múi giờ **Asia/Ho_Chi_Minh**.

**Bảng `sales_lines` — grain: một dòng sản phẩm trong đơn**

| sales_line_id | order_id | Ngày hoàn tất | Sản phẩm | Số lượng | Đơn giá | Giảm giá dòng | Doanh thu thuần |
|---|---|---|---|---:|---:|---:|---:|
| L01 | O201 | 03/11/2026 | PA | 2 | 300 | 50 | 550 |
| L02 | O201 | 03/11/2026 | PB | 1 | 400 | 0 | 400 |
| L03 | O202 | 03/11/2026 | PA | 1 | 300 | 20 | 280 |
| L04 | O203 | 04/11/2026 | PC | 3 | 100 | 0 | 300 |
| **Tổng** | | | | **7** | | **70** | **1.530** |

Kiểm tra: doanh thu gộp = `2×300 + 1×400 + 1×300 + 3×100 = 1.600`; giảm giá = `50 + 20 = 70`; doanh thu thuần = **1.530 nghìn đồng**. Bảng có **4 dòng hàng** nhưng chỉ **3 đơn duy nhất**.

**Bảng `payments` — grain: một lần thu tiền**

| payment_id | order_id | Số tiền thu thành công (nghìn đồng) |
|---|---|---:|
| P01 | O201 | 600 |
| P02 | O201 | 350 |
| P03 | O202 | 280 |
| P04 | O203 | 300 |
| **Tổng** | | **1.530** |

Ở dữ liệu mẫu, tổng tiền thu bằng doanh thu thuần. Trong thực tế, không được mặc định hai số luôn khớp: thanh toán trả góp, đặt cọc, hoàn tiền hoặc khác thời điểm ghi nhận có thể làm chúng khác nhau.

### 4.2. Phép nối sai: nối hai bảng chi tiết bằng `order_id`

Ví dụ SQL gây fan-out:

~~~sql
SELECT
    s.order_id,
    SUM(s.net_amount_kvnd) AS net_sales_kvnd,
    SUM(p.paid_amount_kvnd) AS paid_kvnd
FROM sales_lines AS s
JOIN payments AS p
  ON p.source_system = s.source_system
 AND p.order_id = s.order_id
GROUP BY s.order_id;
~~~

Cả hai bảng đều có nhiều dòng cho O201. Phép nối tạo ra:

| Dòng bán | Dòng thanh toán | Doanh thu dòng bị lặp | Tiền thu bị lặp |
|---|---|---:|---:|
| L01 (O201) | P01 | 550 | 600 |
| L01 (O201) | P02 | 550 | 350 |
| L02 (O201) | P01 | 400 | 600 |
| L02 (O201) | P02 | 400 | 350 |
| L03 (O202) | P03 | 280 | 280 |
| L04 (O203) | P04 | 300 | 300 |
| **Tổng sau JOIN sai** | | **2.480** | **2.480** |

Đúng ra doanh thu thuần và tiền thu của ba đơn đều là **1.530**. Sai lệch sau JOIN là **+950 nghìn đồng**, chính là giá trị O201 bị lặp thêm một lần. Số bản ghi tăng từ **4 dòng bán** lên **6 dòng kết quả**; số giao dịch thanh toán gốc vẫn chỉ **4**.

Một phép `COUNT(DISTINCT order_id)` trên bảng đã nối vẫn có thể cho **3 đơn**, làm người kiểm tra tưởng toàn bộ báo cáo đúng trong khi hai tổng tiền đều sai. **Không dùng một phép đếm đúng để kết luận các tổng khác cũng đúng.**

### 4.3. Phép nối đúng khi cần so sánh ở cấp đơn

Muốn đặt doanh thu và tiền thanh toán cạnh nhau, hãy tổng hợp từng bảng về **một dòng cho một đơn**, rồi nối hai tập đã thống nhất grain:

~~~sql
WITH sales_by_order AS (
    SELECT
        source_system,
        order_id,
        SUM(net_amount_kvnd) AS net_sales_kvnd
    FROM sales_lines
    GROUP BY source_system, order_id
),
payments_by_order AS (
    SELECT
        source_system,
        order_id,
        SUM(paid_amount_kvnd) AS paid_kvnd
    FROM payments
    WHERE payment_status = 'SUCCESS'
    GROUP BY source_system, order_id
)
SELECT
    s.source_system,
    s.order_id,
    s.net_sales_kvnd,
    p.paid_kvnd,
    s.net_sales_kvnd - p.paid_kvnd AS difference_kvnd
FROM sales_by_order AS s
LEFT JOIN payments_by_order AS p
  ON p.source_system = s.source_system
 AND p.order_id = s.order_id
ORDER BY s.order_id;
~~~

Ở ví dụ này, `payments` được giả định có trường `payment_status` bằng `SUCCESS` cho cả bốn giao dịch; nếu bảng thực tế chỉ chứa giao dịch thành công thì bỏ điều kiện đó. **Không thay NULL của tiền thu thành 0** khi chưa xác nhận “chưa có bản ghi thanh toán” nghĩa là “chắc chắn chưa thu”; dữ liệu có thể đến muộn hoặc chưa đồng bộ.

Kết quả dự kiến:

| Đơn | Net sales | Paid | Chênh lệch |
|---|---:|---:|---:|
| O201 | 950 | 950 | 0 |
| O202 | 280 | 280 | 0 |
| O203 | 300 | 300 | 0 |
| **Tổng** | **1.530** | **1.530** | **0** |

**Lưu ý về grain:** bảng kết quả này ở cấp **đơn**, phục vụ so sánh thu tiền theo đơn. Nếu cần **doanh thu theo sản phẩm**, hãy tổng hợp trực tiếp từ `sales_lines`; không thể lấy số tiền thu cấp đơn rồi tùy tiện gán toàn bộ cho từng dòng sản phẩm. Muốn phân bổ thu tiền xuống sản phẩm phải có quy tắc phân bổ nghiệp vụ riêng.

### 4.4. Sơ đồ sửa thiết kế

~~~mermaid
flowchart TD
    S[sales_lines: một dòng hàng] --> A[Tổng hợp doanh thu theo đơn]
    P[payments: một lần thanh toán] --> B[Tổng hợp tiền thu theo đơn]
    A --> C[Báo cáo đối soát: một dòng mỗi đơn]
    B --> C
    S --> D[Doanh thu theo sản phẩm: tính trực tiếp từ dòng hàng]
    C --> E[Kiểm tra chênh lệch và độ đủ dữ liệu]
~~~

Không phải mọi yêu cầu đều cần vật lý hóa bảng tổng hợp cấp đơn: có thể dùng CTE, view, semantic model hoặc bảng materialized tùy hiệu năng và quản trị. Dù triển khai bằng cơ chế nào, **grain của từng phép tính phải rõ**.

## 5. Các nguồn gây fan-out khác ngoài bảng thanh toán

### 5.1. Bảng chiều có khóa không duy nhất

Fact dòng bán hàng nối đến `dim_product` để lấy nhóm sản phẩm. Nếu `dim_product` có hai dòng cùng `product_code = 'PA'` và điều kiện JOIN không phân biệt được phiên bản hợp lệ, hai dòng bán PA trong ví dụ (L01 = 550, L03 = 280) đều bị lặp.

Kết quả:

- Fact gốc: **4 dòng**, tổng doanh thu **1.530**.
- Nối dimension bị trùng khóa PA: **6 dòng**, tổng doanh thu **1.530 + 550 + 280 = 2.360**.
- Số mã dòng hàng riêng biệt vẫn là **4**, nhưng giá trị bị thổi phồng thêm **830**.

**Không dùng `SELECT DISTINCT` bừa bãi để chữa lỗi.** Nếu hai giao dịch hợp lệ trùng các trường đang được chọn, `DISTINCT` có thể xóa cả giao dịch thật; nếu hai bản dimension khác thuộc tính, `DISTINCT` lại không xóa được bản lặp. Cần xử lý nguyên nhân: **khóa dimension, phiên bản và điều kiện hiệu lực**.

### 5.2. Slowly Changing Dimension (SCD) Type 2 bị chồng khoảng

Giả sử dữ liệu sản phẩm PA có hai bản:

| product_version_key | product_code | valid_from | valid_to (loại trừ) | Nhóm hàng |
|---|---|---|---|---|
| V1 | PA | 01/01/2026 | 01/12/2026 | Thiết bị |
| V2 | PA | 01/11/2026 | NULL | Phụ kiện |

Hai khoảng hiệu lực **chồng nhau từ 01/11 đến trước 01/12**. Khi nối các giao dịch PA ngày 03/11, mỗi fact khớp hai bản dimension. Điều kiện ngày đã có vẫn **không cứu được dữ liệu nếu cấu trúc SCD sai**.

Quy tắc cần kiểm:

- Với một khóa nghiệp vụ và một mốc thời gian, chỉ có **một phiên bản dimension có hiệu lực**, trừ khi mô hình có chủ đích khác và đã xử lý quan hệ nhiều–nhiều.
- Khoảng hiệu lực nên dùng **[valid_from, valid_to)** để tránh chồng tại biên.
- Các bản lịch sử phải được đóng/mở đúng; nếu V2 có hiệu lực từ 01/11, V1 phải kết thúc **01/11**, không phải 01/12, khi đó định nghĩa nguồn/hiệu lực đã được xác nhận.
- Khi dùng surrogate key theo phiên bản, fact cần trỏ đúng `product_version_key` hoặc JOIN cần xác định duy nhất bản hiệu lực theo ngày nghiệp vụ.

Ví dụ kiểm tra số lần khớp với dimension, giả sử bảng fact và dimension chứa các cột được mô tả:

~~~sql
SELECT
    f.sales_line_id,
    COUNT(d.product_version_key) AS matched_versions
FROM sales_lines AS f
LEFT JOIN dim_product_history AS d
  ON d.product_code = f.product_code
 AND f.business_date >= d.valid_from
 AND (
      d.valid_to IS NULL
      OR f.business_date < d.valid_to
 )
GROUP BY f.sales_line_id
HAVING COUNT(d.product_version_key) <> 1;
~~~

Truy vấn này phát hiện cả **không khớp** (`0`) và **khớp nhiều phiên bản** (lớn hơn `1`). Muốn kiểm tra tính hợp lệ của SCD toàn cục, cần kiểm tra các khoảng giao nhau **trên cả bảng dimension**, kể cả những mã chưa phát sinh giao dịch trong tập fact đang xem.

### 5.3. Thiếu thành phần của khóa nối

Hai nguồn POS_A và POS_B có thể cùng có `order_id = 'O201'`. Nối chỉ bằng `order_id` sẽ vô tình trộn hai đơn độc lập. Khóa thường cần cả (`source_system`, `order_id`); hệ thống nhiều tenant có thể cần thêm `tenant_id` hoặc pháp nhân.

Với dòng hàng, nếu số dòng `line_no` chỉ duy nhất trong đơn, nối bằng `line_no` hoặc chỉ `order_id` khi cần đối chiếu từng dòng sẽ tạo nhiều tổ hợp sai. Phải dùng khóa khớp với **đơn vị quan sát**.

### 5.4. Nối nhiều bảng có quan hệ nhiều–nhiều

Một sản phẩm có nhiều nhãn (tag), nhiều chiến dịch hoặc nhiều nhóm phân tích; một đơn có nhiều coupon. Đây có thể là **quan hệ nghiệp vụ nhiều–nhiều hợp lệ**, nhưng không có nghĩa toàn bộ giá trị giao dịch được phép cộng trong mọi nhãn.

Nếu đơn O201 có doanh thu **950 nghìn đồng** và được gắn hai chiến dịch, hiển thị **950** ở mỗi chiến dịch sẽ cho tổng **1.900** nếu cộng theo chiến dịch. Cần phân biệt:

- **Phân tích sự hiện diện (overlapping attribution):** một đơn có thể được tính ở nhiều nhãn; tổng nhóm **không được tuyên bố bằng** tổng duy nhất của doanh nghiệp.
- **Phân bổ duy nhất (allocated attribution):** chia 950 theo trọng số được phê duyệt, ví dụ **60% = 570** và **40% = 380**, tổng lại bằng **950**; trọng số áp dụng cho mỗi đơn phải cộng thành 1 trong phạm vi mô hình.
- **Quy nguồn duy nhất (single attribution):** chọn một nhãn/chủ thể chịu trách nhiệm theo quy tắc doanh nghiệp, ví dụ nguồn đầu tiên hoặc cuối cùng hợp lệ.

Không tự chọn 60/40 hoặc quy nguồn cuối cùng để hợp thức hóa số liệu; đó phải là **quy định nghiệp vụ** và cần ghi rõ trên báo cáo.

### 5.5. Lọc sau LEFT JOIN làm mất dòng

Giả sử mục tiêu giữ mọi dòng bán, kể cả dòng chưa có sản phẩm được phân loại. Nếu viết:

~~~sql
FROM sales_lines AS s
LEFT JOIN dim_product AS d
  ON s.product_code = d.product_code
WHERE d.is_active = TRUE
~~~

điều kiện trong `WHERE` loại những dòng fact không khớp dimension (vì `d.is_active` là NULL). Kết quả có thể **thiếu doanh thu** mà không có cảnh báo.

Khi yêu cầu giữ fact, cần định nghĩa rõ bộ lọc “dimension hợp lệ” ở phần `ON` hoặc chuẩn hóa trước, rồi giám sát dòng **chưa ánh xạ**. Việc đặt ở `ON` không tự khắc phục dimension trùng, vì thế vẫn phải kiểm tra cardinality và trạng thái hiệu lực.

## 6. Phòng ngừa sai grain khi kết hợp nhiều fact

Một mô hình BI có thể có nhiều fact cùng phục vụ lãnh đạo:

- `fact_sales_line`: một dòng sản phẩm được bán.
- `fact_payment_transaction`: một giao dịch thu/hoàn tiền.
- `fact_inventory_daily`: một SKU × một kho × một ngày chụp tồn.
- `fact_campaign_touch`: một lần tiếp xúc chiến dịch.

Các fact này có những **đơn vị quan sát khác nhau**. Có thể cùng liên kết đến dimension chung như ngày, cửa hàng, sản phẩm, nhưng không vì thế mà nối trực tiếp mọi fact thành một bảng phẳng trước khi tổng hợp.

### 6.1. Kết hợp tại grain cần trình bày

Nếu dashboard chỉ cần **doanh thu và tiền thu theo ngày–cửa hàng**, hãy:

1. Xác định nguồn gốc, công thức, thời điểm ghi nhận riêng của doanh thu và tiền thu.
2. Tổng hợp `fact_sales_line` về **ngày–cửa hàng** theo ngày ghi nhận doanh thu.
3. Tổng hợp `fact_payment_transaction` về **ngày–cửa hàng** theo ngày ghi nhận thanh toán.
4. Nối hai kết quả bằng bộ khóa (`date`, `store_id`) nếu định nghĩa hai trục thời gian đã được người sở hữu KPI chấp nhận.
5. Giữ các ngày/cửa hàng không có số ở một phía theo quy tắc báo cáo, không tự biến “chưa có dữ liệu” thành 0.
6. Kiểm tra số hàng kết quả và tổng từng measure so với hai nguồn riêng.

**Lưu ý:** doanh thu và tiền thanh toán khác ngày không nhất thiết là sai. Báo cáo phải ghi rõ **ngày bán** so với **ngày thanh toán**; nếu người dùng cần theo dõi “đã thu bao nhiêu cho các đơn hoàn tất ngày X”, việc kết hợp cần qua quan hệ đơn và có thể phải tổng hợp theo **ngày hoàn tất của đơn**, không phải ngày thu tiền.

### 6.2. Không tổng hợp sớm làm mất chiều phân tích

Nếu đầu ra chỉ lưu doanh thu theo **ngày–cửa hàng** thì không thể phân tích doanh thu theo **sản phẩm** chính xác từ bảng đó. Khi cần nhiều mức báo cáo, duy trì fact chi tiết đã chuẩn hóa và chỉ tạo bảng tổng hợp cho những truy vấn cụ thể hoặc mục đích tối ưu hiệu năng.

Tránh một bảng tổng hợp pha trộn: một số dòng ở cấp ngày–cửa hàng, dòng khác ở cấp ngày–cửa hàng–sản phẩm. Trong cùng một fact, phải có **một grain được phát biểu và áp dụng nhất quán**; nếu thật sự cần nhiều mức thì cần quy ước loại hàng và mô hình riêng, bảo đảm người sử dụng không thể SUM cả bản tổng hợp lẫn bản chi tiết.

### 6.3. Phép đo không cộng được qua các nhóm

Trong ví dụ bán hàng:

| Sản phẩm | Net (nghìn đồng) | Số đơn duy nhất chứa sản phẩm |
|---|---:|---:|
| PA | 830 | 2 (O201, O202) |
| PB | 400 | 1 (O201) |
| PC | 300 | 1 (O203) |
| **Toàn doanh nghiệp** | **1.530** | **3** |

Cộng số đơn của ba sản phẩm cho ra **4**, không phải **3**, vì O201 được tính trong cả PA và PB. Phép `COUNT(DISTINCT order_id)` phải được tính trên **toàn bộ tập giao dịch đã lọc**, hoặc được xử lý bằng cơ chế distinct tương đương. Nếu nhiều hệ thống có mã đơn trùng nhau, distinct phải xét **khóa đơn đầy đủ**, không chỉ chuỗi order_id.

## 7. Kiểm tra trước và sau JOIN

### 7.1. Bộ kiểm tra tối thiểu

| Kiểm tra | Cách làm | Điều cần kết luận |
|---|---|---|
| **Grain và khóa** | Viết “một dòng = …”, nhóm theo khóa nghiệp vụ để tìm COUNT > 1 | Bảng hiện hành có đúng một bản cho mỗi đơn vị quan sát hay không |
| **Số bản khớp** | Với mỗi khóa fact, đếm số dòng dimension/nguồn phụ được JOIN | 0, 1 hay nhiều; nhiều có nằm trong nghiệp vụ dự kiến không |
| **Số dòng trước/sau** | `COUNT(*)` trước và sau phép nối | Có fan-out hay mất dòng do JOIN/lọc không |
| **Số khóa fact phân biệt** | `COUNT(DISTINCT sales_line_key)` | Có làm mất đơn vị quan sát không; lưu ý riêng chỉ số này không phát hiện nhân tổng |
| **Tổng chỉ tiêu cộng được** | SUM doanh thu, số lượng, giảm giá trước/sau JOIN | Có thay đổi số tiền do kỹ thuật JOIN không |
| **Bản ghi không khớp** | LEFT JOIN, tìm mã dimension NULL | Có giao dịch bị mất phân loại hoặc cần quản lý ngoại lệ không |
| **Khoảng hiệu lực** | Kiểm tra giao nhau của các phiên bản mapping/dimension | Một sự kiện có khớp nhiều bản mô tả không |
| **Đối soát theo nhóm** | So kết quả theo ngày, cửa hàng, nguồn, đơn | Xác định chính xác nơi phát sinh chênh lệch |

**Quy tắc kiểm soát:** với JOIN N:1 dùng để lấy thuộc tính dimension, nếu không lọc fact, **số dòng và tổng measure fact phải được bảo toàn**. Nếu thiếu dimension được phép, giữ dòng fact và phân loại “chưa ánh xạ”; nếu bắt buộc phải khớp, ngăn phát hành và lập lỗi để xử lý.

### 7.2. SQL tìm khóa trùng ở bảng đích

Với `sales_lines` chứa **trạng thái hiện hành** ở grain dòng hàng:

~~~sql
SELECT
    source_system,
    order_id,
    line_no,
    COUNT(*) AS duplicate_rows
FROM sales_lines
GROUP BY source_system, order_id, line_no
HAVING COUNT(*) > 1;
~~~

Kết quả kỳ vọng là **không có dòng**. Nếu bảng lưu nhiều phiên bản lịch sử của cùng dòng hàng, phải chỉ lọc **phiên bản hiện hành** hoặc xét thêm khóa phiên bản; không áp quy tắc bảng hiện hành cho mọi dòng lịch sử.

### 7.3. SQL phát hiện fan-out của mỗi dòng fact

Ví dụ nối dòng bán với thanh toán theo đơn:

~~~sql
SELECT
    s.sales_line_id,
    COUNT(p.payment_id) AS payment_matches
FROM sales_lines AS s
LEFT JOIN payments AS p
  ON p.source_system = s.source_system
 AND p.order_id = s.order_id
GROUP BY s.sales_line_id
HAVING COUNT(p.payment_id) > 1;
~~~

L01 và L02 của O201 có **hai payment_matches**. Điều này chứng minh quan hệ **một dòng bán → nhiều thanh toán**; cần xem lại grain báo cáo. Trong thực tế, việc một đơn có nhiều lần thanh toán **không phải lỗi dữ liệu**, lỗi là lấy JOIN đó để tính tổng ở grain dòng bán.

### 7.4. SQL giữ lại bản ghi không có dimension

~~~sql
SELECT
    s.sales_line_id,
    s.product_code,
    s.net_amount_kvnd
FROM sales_lines AS s
LEFT JOIN dim_product AS d
  ON d.product_code = s.product_code
WHERE d.product_code IS NULL;
~~~

Kết quả là danh sách mã sản phẩm chưa khớp. Với SCD Type 2, phép nối trong truy vấn kiểm tra phải có **điều kiện ngày hiệu lực**; nếu chỉ nối theo mã, có thể tưởng mã đã khớp dù không có phiên bản hợp lệ ở ngày giao dịch.

### 7.5. Thử dữ liệu biên trước khi duyệt

Ngoài dữ liệu bình thường, hãy thử:

- Một đơn có **nhiều dòng sản phẩm và nhiều giao dịch thanh toán**.
- Một mã nguồn xuất hiện ở **hai hệ thống khác nhau**.
- Một mã sản phẩm có **hai phiên bản SCD chồng hiệu lực** hoặc không có phiên bản hợp lệ.
- Một dòng fact chưa có dimension tương ứng.
- Một giao dịch được cập nhật, bị hủy hoặc gửi lại; fact hiện hành không được nhân đôi.
- Một đơn có nhiều tag/chiến dịch và quy tắc phân bổ được bật/tắt.
- Khoản giảm giá cấp đơn cần phân bổ hoặc giữ riêng.
- KPI đếm **đơn duy nhất** khi một đơn xuất hiện ở nhiều sản phẩm.

Đừng chỉ thử bảng “đẹp” với mỗi đơn một dòng và một lần thanh toán: trên dữ liệu như vậy, một JOIN sai grain vẫn có thể vô tình cho kết quả đúng.

## 8. Vận dụng trong Excel, Power BI, Tableau và Looker

| Công cụ | Mối nguy khi sai grain | Cách ngăn ngừa |
|---|---|---|
| **Excel / Power Query** | Merge bảng dòng đơn và thanh toán theo order_id tạo thêm hàng; PivotTable cộng số tiền bị lặp | Kiểm tra khóa của bảng tra cứu, Group By theo grain mong muốn trước Merge; đối soát số dòng và tổng; kiểm soát kiểu mã là Text |
| **Power BI** | Quan hệ nhiều–nhiều hoặc bộ lọc lan truyền thiếu kiểm soát; bảng phẳng tạo từ JOIN đã fan-out | Mô hình sao, dimension có khóa duy nhất, measure ở fact phù hợp; kiểm tra ngữ cảnh lọc DAX, nhất là DISTINCTCOUNT |
| **Tableau** | Join vật lý giữa hai bảng 1:N gây lặp; lọc hoặc aggregate không cùng grain | Xác định quan hệ logic/physical join, kiểm tra ở mức bản ghi và phép tổng; tổng hợp trước ở grain cần dùng khi cần |
| **Looker** | JOIN Explore có quan hệ nhiều–nhiều nhưng cấu hình quan hệ/khóa chưa đúng; measure có thể bị sai hoặc không được bảo vệ đúng | Khai báo khóa chính, `relationship` và SQL JOIN đúng trong LookML; kiểm thử tính duy nhất và số liệu trên Explore; không dựa vào cấu hình để thay thế mô hình đúng |

Một số nền tảng BI có cơ chế chống fan-out cho từng kiểu measure và kiểu quan hệ, nhưng **không công cụ nào tự giải thích chính xác quy tắc phân bổ, ngày ghi nhận, khóa nghiệp vụ hay việc hai bản dimension chồng hiệu lực** nếu mô hình và metadata sai.

### 8.1. Đặc biệt lưu ý khi viết measure

- **Doanh thu dòng:** tính trên fact bán hàng đã bảo toàn grain. Nếu đã fan-out ở tầng SQL, một phép `SUM` trong BI thường không tự biết dòng nào là bản sao.
- **Số đơn:** dùng distinct theo khóa đơn trên phạm vi lọc. Không lấy tổng các ô distinct theo sản phẩm để ra tổng tất cả đơn.
- **Tiền thanh toán:** tính trên fact thanh toán, với trạng thái/kỳ/phương thức được định nghĩa riêng.
- **Tỷ lệ:** tổng hợp tử số/mẫu số đúng hạt trước, sau đó mới chia; không cộng hoặc trung bình tùy tiện các tỷ lệ dòng.
- **Thông tin cấp đơn:** nếu muốn hiển thị theo sản phẩm, phải có quy tắc phân bổ rõ và kiểm soát tổng phân bổ.

## 9. Quy trình rà soát thiết kế trước khi xuất bản báo cáo

~~~mermaid
flowchart TD
    A[Định nghĩa câu hỏi và KPI] --> B[Chốt grain, khóa và thời gian của từng nguồn]
    B --> C[Kiểm tra uniqueness và cardinality của từng quan hệ]
    C --> D{JOIN bảo toàn grain cần tính?}
    D -- Có --> E[JOIN và đối soát dòng, khóa, tổng số]
    D -- Không --> F[Đổi thiết kế: fact riêng hoặc aggregate về grain chung]
    F --> E
    E --> G{Khớp số nguồn và tiêu chí nghiệp vụ?}
    G -- Không --> H[Phân tích fan-out, mất dòng, sai phân bổ]
    H --> C
    G -- Có --> I[Công bố semantic model và báo cáo]
    I --> J[Giám sát thay đổi nguồn, mapping, version]
~~~

Một mẫu phê duyệt kỹ thuật và nghiệp vụ nên ghi:

1. **KPI và quyết định cần hỗ trợ:** doanh thu từ đơn hoàn tất, tiền thu, số đơn duy nhất, v.v.
2. **Grain của từng bảng:** mỗi dòng là gì, phạm vi hệ thống, ngày nghiệp vụ.
3. **Khóa JOIN đầy đủ:** tenant, nguồn, mã đơn/dòng, phiên bản hiệu lực nếu có.
4. **Cardinality kỳ vọng:** N:1, 1:1, N:M có chủ đích; cách xử lý khi khớp 0 hoặc hơn 1.
5. **Measure dùng từ bảng nào:** cột cộng được, chỉ số distinct, snapshot và phép đo tỷ lệ.
6. **Quy tắc phân bổ:** nếu có chia giá trị từ cấp đơn sang dòng sản phẩm hoặc nhiều chiến dịch.
7. **Bộ số đối soát:** số hàng, tổng tiền, số lượng, số đơn và chênh lệch trước/sau mỗi phép nối.
8. **Người xác nhận:** chủ KPI, người xây mô hình và người kiểm tra dữ liệu.
9. **Ảnh hưởng cập nhật về sau:** SCD, mapping, dữ liệu đến muộn và các partition phải tính lại.

Tài liệu như vậy giúp truy vết khi một dashboard bị lệch số sau khi cập nhật bảng sản phẩm hoặc thêm nguồn thanh toán mới.

## 10. Tiêu chí kiểm thử chấp nhận

Áp dụng trên dữ liệu minh họa mục 4 và tình huống SCD mục 5:

| Mã | Điều kiện kiểm tra | Kết quả mong đợi |
|---|---|---|
| **AC-01** | Kiểm tra khóa (`source_system`, `order_id`, `line_no`) ở bảng bán hiện hành | 4 khóa riêng biệt, không trùng |
| **AC-02** | Tổng hợp `sales_lines` độc lập | Gross **1.600**, discount **70**, net **1.530**, quantity **7** |
| **AC-03** | Tổng hợp `payments` độc lập | 4 giao dịch, tổng thu **1.530** |
| **AC-04** | JOIN thô theo mã đơn như ví dụ sai | Phát hiện 6 hàng kết quả, net bị cộng thành **2.480**; **không được đưa lên dashboard** |
| **AC-05** | Tổng hợp hai fact theo đơn rồi JOIN | 3 dòng đơn; tổng doanh thu và tổng tiền thu đều **1.530** |
| **AC-06** | Đếm đơn duy nhất theo sản phẩm rồi toàn công ty | PA: 2, PB: 1, PC: 1; toàn bộ: **3**, không phải 4 |
| **AC-07** | Dimension sản phẩm PA có hai phiên bản cùng hiệu lực | Phát hiện hai khớp cho L01/L03; không chấp nhận net bị tăng lên **2.360** |
| **AC-08** | Dimension sản phẩm thiếu mã PC | Giữ giao dịch L04 để đối soát; cảnh báo mã chưa ánh xạ, không âm thầm mất 300 |
| **AC-09** | Hai hệ thống có cùng mã đơn O201 | JOIN có `source_system`, không trộn hai đơn độc lập |
| **AC-10** | Nguồn gửi bản cập nhật hoặc xóa của một dòng bán | Chỉ một phiên bản hiện hành theo khóa; tái tính đúng kỳ, không nhân bản |

Với mỗi kiểm thử cần lưu **dữ liệu đầu vào, phiên bản nguồn, câu SQL/cấu hình mô hình, kết quả thực tế, kết quả kỳ vọng và PASS/FAIL**. Việc kiểm một bảng số đúng cho dữ liệu mẫu không bảo đảm mô hình đã đúng trên dữ liệu thật; cần có ngưỡng cảnh báo cardinality khi thêm dữ liệu hoặc đổi danh mục.

## 11. Bài tập vận dụng

Một đội BI nhận dữ liệu bán hàng của `POS_A` cho ngày **05/11/2026** (múi giờ `Asia/Ho_Chi_Minh`). Một dòng hàng có grain (`source_system`, `order_id`, `line_no`); tiền tính bằng **nghìn đồng**. Mọi đơn hoàn tất, không có thuế, hoàn hàng hay bản trùng nguồn.

**Bảng dòng bán:**

| order_id | line_no | Sản phẩm | Số lượng | Đơn giá | Giảm giá |
|---|---:|---|---:|---:|---:|
| X01 | 1 | A | 2 | 100 | 10 |
| X01 | 2 | B | 1 | 250 | 0 |
| X02 | 1 | A | 1 | 100 | 0 |

**Bảng thu tiền:** X01 có hai giao dịch `T01 = 200` và `T02 = 240`; X02 có một giao dịch `T03 = 100`. Mỗi giao dịch thanh toán có khóa riêng, tất cả đều là giao dịch thu thành công.

**Yêu cầu:**

1. Xác định grain và khóa nghiệp vụ của hai bảng; giải thích quan hệ khi JOIN bằng `order_id`.
2. Tính doanh thu thuần, tiền đã thu, số dòng bán và số đơn trước JOIN.
3. Nếu JOIN thô rồi SUM cả tiền bán lẫn tiền thu, kết quả ra bao nhiêu? Số dòng sau JOIN là bao nhiêu?
4. Đề xuất cách tính tổng doanh thu theo sản phẩm và cách đối soát doanh thu/tiền thu theo đơn mà không fan-out.
5. Số đơn có sản phẩm A và B lần lượt là bao nhiêu? Tổng số đơn duy nhất toàn tập có bằng tổng hai số đó không?
6. Nếu `dim_product` có **hai bản cùng hiệu lực cho A**, khi JOIN trực tiếp fact bán với dimension, tổng net bị tăng thành bao nhiêu? Cần kiểm soát điều gì trước khi phát hành?
7. Viết ít nhất ba quy tắc kiểm thử tự động để phát hiện một trong các lỗi: trùng khóa fact, match nhiều bản dimension, nhân tổng tiền sau JOIN hoặc mất giao dịch do thiếu dimension.

### Gợi ý tự đối chiếu

- Grain bán là **một dòng sản phẩm trong đơn**; thanh toán là **một giao dịch thu tiền**. X01 có hai dòng bán và hai lần thanh toán nên JOIN theo đơn là quan hệ N:M.
- Doanh thu dòng: X01/A = `2×100−10 = 190`, X01/B = **250**, X02/A = **100**; tổng net **540** nghìn đồng. Thu tiền = `200+240+100 = 540`. Có **3 dòng bán** và **2 đơn**.
- JOIN thô tạo **5 dòng** (4 cho X01 và 1 cho X02). Doanh thu và tiền thu đều bị cộng thành **980** nghìn đồng thay vì 540.
- Theo sản phẩm: A = **290**, B = **250**, tổng **540**. Muốn đối soát theo đơn, tổng hợp dòng bán và giao dịch thu **riêng từng bảng theo order_id** rồi mới JOIN.
- Đơn có A = **2**, đơn có B = **1**, nhưng toàn tập chỉ **2 đơn duy nhất** vì X01 thuộc cả A và B.
- Nếu A khớp hai bản dimension, hai dòng A (190 và 100) bị lặp thêm một lần, nên net thành **540 + 290 = 830**. Phải bảo đảm **mỗi khóa/mốc hiệu lực khớp đúng một dimension** và giữ dấu vết khi không khớp.
- Quy tắc tự động: kiểm uniqueness theo khóa dòng bán hiện hành; đếm số dimension hợp lệ khớp từng dòng (không quá một); đối chiếu `COUNT(*)` và SUM net trước/sau JOIN N:1; báo ngoại lệ cho khóa không khớp thay vì để inner join loại dòng.

## 12. Ghi nhớ

Sai số do JOIN thường xuất phát từ việc **không thống nhất grain và cardinality**, chứ không phải do sai cú pháp SUM. Trước mỗi phép nối, hãy nêu rõ một dòng đại diện cho gì, khóa có đủ ngữ cảnh không, mỗi dòng sẽ khớp bao nhiêu lần, và measure nào được phép cộng ở kết quả. Giữ các fact khác grain tách biệt hoặc tổng hợp về grain chung; bảo đảm dimension có khóa duy nhất và phiên bản hiệu lực không chồng nhau; khi dùng quan hệ nhiều–nhiều phải có quy tắc phân bổ hoặc chú thích về chồng lấn. Đối soát **số dòng, số khóa, tổng tiền và các trường hợp không khớp** là điều kiện để báo cáo Excel, Power BI, Tableau hay Looker phản ánh số liệu kinh doanh đáng tin cậy.
