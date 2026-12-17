# Tính tỷ lệ, phân khúc và chỉ số có nhiều cấp tổng hợp

Trong **Business Intelligence (BI)**, bảng doanh thu không chỉ cần tổng tiền. Người quản lý còn muốn biết **tỷ lệ hoàn hàng**, **tỷ trọng doanh thu của mỗi cửa hàng**, **khách hàng thuộc phân khúc nào**, và kết quả khi chuyển từ **dòng giao dịch → nhóm sản phẩm → cửa hàng → toàn doanh nghiệp**.

Những câu hỏi này dễ tạo lỗi SQL nếu lấy **trung bình của các tỷ lệ**, cộng các số đếm **DISTINCT**, nối dữ liệu sai mức chi tiết hoặc tính mẫu số sau khi đã lọc mất phần cần so sánh. Bài học hướng dẫn thiết kế truy vấn phân tích từ **định nghĩa chỉ số và grain**, sau đó dùng **CTE, tổng hợp có điều kiện, hàm cửa sổ, GROUPING SETS/ROLLUP/CUBE** để tạo kết quả có thể dùng thống nhất trong **Excel, Power BI, Tableau hoặc Looker**.

## 1. Tư duy nền tảng: tử số, mẫu số, grain và phạm vi

Trước khi viết tỷ lệ, hãy trả lời bốn câu hỏi:

1. **Tử số là gì?** Ví dụ số lượng sản phẩm đã hoàn, giá trị hoàn, số đơn có hoàn hoặc doanh thu của một cửa hàng.
2. **Mẫu số là gì?** Tổng sản phẩm đã bán, tổng giá trị bán sau chiết khấu, tổng số đơn, hoặc doanh thu toàn doanh nghiệp.
3. **Hai vế có cùng phạm vi không?** Cùng kỳ, cửa hàng, đơn vị tiền tệ, điều kiện đơn hợp lệ, chính sách xử lý hoàn và dữ liệu đến muộn?
4. **Grain của dữ liệu gốc và kết quả là gì?** Một dòng sản phẩm trong đơn, một đơn, một khách hàng, một cửa hàng–nhóm hàng hay toàn công ty?

Ví dụ, ba chỉ tiêu sau **không tương đương**:

| Chỉ tiêu | Tử số | Mẫu số | Diễn giải |
|---|---|---|---|
| Tỷ lệ sản phẩm hoàn | Số đơn vị đã hoàn | Số đơn vị đã bán | Trong các sản phẩm đã bán, tỷ lệ đơn vị được hoàn |
| Tỷ lệ giá trị hoàn | Tổng tiền hoàn | Giá trị bán sau chiết khấu | Phần giá trị bán bị hoàn |
| Tỷ lệ đơn có hoàn | Số đơn có ít nhất một sự kiện hoàn | Tổng đơn bán hợp lệ | Phần đơn phát sinh hoàn, không phụ thuộc số sản phẩm trong đơn |

Chỉ tiêu cần có **tên nghiệp vụ, công thức, đơn vị, điều kiện lọc, mốc thời gian và chủ sở hữu**. SQL thực hiện một định nghĩa đã thống nhất; SQL không tự quyết định chính sách ghi nhận hoàn hàng.

### Phân biệt ba mức phép tính

- **Mức dòng (row level):** giá trị bán sau chiết khấu của một dòng = giá gốc − chiết khấu.
- **Mức nhóm (group level):** tổng giá trị bán hoặc số đơn của từng cửa hàng–nhóm hàng.
- **Mức cửa sổ (window level):** mỗi dòng nhóm vẫn được giữ, nhưng có thể so sánh với tổng của **cửa hàng** hoặc **toàn doanh nghiệp** mà không làm mất các dòng chi tiết.

Nguyên tắc quan trọng: **cộng tử số và mẫu số ở cấp cần báo cáo rồi mới chia**, thay vì mặc định lấy trung bình cộng của các tỷ lệ ở cấp thấp hơn.

## 2. Bộ dữ liệu thực hành xuyên suốt

Ví dụ **giả định**: doanh nghiệp bán lẻ thống kê các **dòng bán đã thanh toán trong tháng 11/2026**, theo **Asia/Ho_Chi_Minh**. Mỗi dòng tương ứng với **một sản phẩm trong một đơn bán**. Một đơn có thể gồm nhiều dòng và nhiều nhóm hàng. Mã khách hàng đã được chuẩn hóa; các mã đơn O01–O06 là duy nhất trong phạm vi mẫu.

Bảng phân tích có các cột:

| Trường | Ý nghĩa |
|---|---|
| business_date | Ngày bán theo giờ Việt Nam; là **ngày bán gốc**, không phải ngày hoàn |
| order_id, line_no | Mã đơn và số dòng, xác định một dòng bán trong mẫu |
| customer_id | Mã khách hàng chuẩn của đơn |
| store_id | Cửa hàng ghi nhận bán |
| category | Nhóm sản phẩm **tại thời điểm bán**, đã ánh xạ đúng lịch sử |
| qty_sold | Số lượng sản phẩm đã bán trên dòng |
| gross_vnd | Giá trị trước chiết khấu của dòng, VND |
| discount_vnd | Giá trị chiết khấu của dòng, VND |
| returned_qty | Số lượng hoàn liên kết với dòng bán gốc |
| refund_vnd | Giá trị hoàn liên kết với dòng bán gốc, VND |

Giả định **refund_vnd và returned_qty đã được tổng hợp về dòng bán gốc**, tính từ các sự kiện hoàn được xác nhận **đến hết 10/12/2026**. Như vậy, chỉ số sau hoàn trong bài là **phân tích theo cohort đơn bán tháng 11**, không phải doanh thu kế toán theo ngày phát sinh hoàn. Dòng bán đã thanh toán và được hoàn toàn bộ vẫn có mặt để đo lượng đã bán và tỷ lệ hoàn. Tất cả số tiền dưới đây **chưa tính thuế hoặc phí vận chuyển**, và không cộng thêm nguồn tiền tệ khác.

### Dữ liệu đầu vào

Trong bảng sau, tất cả cột tiền đều tính bằng **nghìn VND**; SQL phía dưới sử dụng số tiền thực tế bằng **VND**, tức nhân các giá trị tiền minh họa với 1.000.

| Đơn–dòng | Ngày bán | Cửa hàng | Nhóm | Khách | SL bán | Gốc | Giảm | SL hoàn | Tiền hoàn |
|---|---|---|---|---|---:|---:|---:|---:|---:|
| O01-1 | 05/11 | CH01 | Phụ kiện | C01 | 2 | 300 | 20 | 0 | 0 |
| O01-2 | 05/11 | CH01 | Thời trang | C01 | 1 | 400 | 0 | 0 | 0 |
| O02-1 | 06/11 | CH01 | Phụ kiện | C02 | 1 | 150 | 0 | 1 | 150 |
| O03-1 | 09/11 | CH01 | Thời trang | C03 | 1 | 500 | 50 | 0 | 0 |
| O04-1 | 10/11 | CH02 | Phụ kiện | C01 | 3 | 450 | 30 | 1 | 140 |
| O04-2 | 10/11 | CH02 | Thời trang | C01 | 1 | 400 | 0 | 0 | 0 |
| O05-1 | 13/11 | CH02 | Phụ kiện | C04 | 1 | 200 | 0 | 0 | 0 |
| O06-1 | 15/11 | CH02 | Thời trang | C05 | 2 | 600 | 60 | 0 | 0 |
| **Tổng** | | | | | **12** | **3.000** | **160** | **2** | **290** |

Hai chỉ số về tiền được định nghĩa:

**Giá trị bán sau chiết khấu** = gross_vnd − discount_vnd.

**Giá trị bán ròng sau hoàn theo cohort** = gross_vnd − discount_vnd − refund_vnd.

Kiểm tra từng dòng:

| Đơn–dòng | Bán sau giảm (nghìn VND) | Hoàn (nghìn VND) | Ròng sau hoàn (nghìn VND) |
|---|---:|---:|---:|
| O01-1 | 280 | 0 | 280 |
| O01-2 | 400 | 0 | 400 |
| O02-1 | 150 | 150 | 0 |
| O03-1 | 450 | 0 | 450 |
| O04-1 | 420 | 140 | 280 |
| O04-2 | 400 | 0 | 400 |
| O05-1 | 200 | 0 | 200 |
| O06-1 | 540 | 0 | 540 |
| **Tổng** | **2.840** | **290** | **2.550** |

Tổng tiền ròng là **2.550.000 VND**, số lượng bán **12**, số lượng hoàn **2**, **6 đơn** O01–O06 và **5 khách hàng** C01–C05. Đây là các mốc đối soát dùng trong toàn bộ bài. Mỗi thay đổi về nhóm hoặc mẫu số phải giải thích được vì sao các tổng nguồn vẫn giữ nguyên.

## 3. Lập lớp dữ liệu nền trước khi tính tỷ lệ

Đầu tiên, giới hạn **cùng kỳ bán** và tạo biểu thức tiền với tên rõ ràng:

~~~sql
WITH scoped_lines AS (
    SELECT
        business_date,
        order_id,
        line_no,
        customer_id,
        store_id,
        category,
        qty_sold,
        returned_qty,
        gross_vnd,
        discount_vnd,
        refund_vnd,
        gross_vnd - discount_vnd AS sold_value_vnd,
        gross_vnd - discount_vnd - refund_vnd AS net_value_vnd
    FROM fact_sales_line
    WHERE business_date >= DATE '2026-11-01'
      AND business_date <  DATE '2026-12-01'
)
SELECT
    COUNT(*) AS sale_lines,
    COUNT(DISTINCT order_id) AS paid_orders,
    COUNT(DISTINCT customer_id) AS customers,
    SUM(qty_sold) AS sold_units,
    SUM(returned_qty) AS returned_units,
    SUM(sold_value_vnd) AS sold_value_vnd,
    SUM(refund_vnd) AS refund_value_vnd,
    SUM(net_value_vnd) AS net_value_vnd
FROM scoped_lines;
~~~

Kết quả dự kiến: **8 dòng bán**, **6 đơn**, **5 khách**, **12 đơn vị bán**, **2 đơn vị hoàn**, **2.840.000 VND bán sau chiết khấu**, **290.000 VND hoàn** và **2.550.000 VND ròng**.

**Giả định về khóa:** order_id trong bộ mẫu là duy nhất toàn bộ tập. Trong dữ liệu thực có mã đơn trùng giữa POS, cửa hàng hoặc hệ thống nguồn, phải dùng định danh đơn **đủ phạm vi** trước khi COUNT(DISTINCT); cách nối các cột thành khóa phải tránh va chạm và xét giá trị NULL.

**Giả định về NULL:** Các trường tiền và số lượng cần đã được kiểm tra là không NULL. Trong SQL, phép trừ có toán hạng NULL cho kết quả NULL và SUM có thể bỏ qua dòng đó, khiến tổng sai mà không có lỗi. Không tự COALESCE mọi NULL thành 0 nếu chưa có quy tắc nghiệp vụ xác nhận giá trị thiếu nghĩa là không có tiền/không có hoàn.

## 4. Tính tỷ lệ đúng cách

### 4.1. Tỷ lệ sản phẩm được hoàn

Công thức trên toàn tập:

\[
\text{Tỷ lệ hoàn theo số lượng} =
\frac{\text{Tổng số đơn vị hoàn}}{\text{Tổng số đơn vị bán}}\times100\%
\]

Kết quả = **2/12 × 100% = 16,67%**.

Truy vấn:

~~~sql
SELECT
    SUM(returned_qty) AS returned_units,
    SUM(qty_sold) AS sold_units,
    ROUND(
        100.0 * SUM(returned_qty) /
        NULLIF(SUM(qty_sold), 0),
        2
    ) AS unit_return_pct
FROM fact_sales_line
WHERE business_date >= DATE '2026-11-01'
  AND business_date <  DATE '2026-12-01';
~~~

**NULLIF(mẫu_số, 0)** trả về NULL khi mẫu số bằng 0 để tránh phép chia cho 0. Việc hiển thị NULL là “Chưa đủ dữ liệu”, “Không áp dụng” hay 0% phải được chủ KPI thống nhất; mặc định thay NULL bằng 0% có thể tạo kết luận sai. Hệ số **100.0** giúp biểu thức tính theo số thực/thập phân trong nhiều hệ SQL, tránh phép chia nguyên; với hệ quản trị cụ thể vẫn nên kiểm tra kiểu và quy tắc ROUND.

### 4.2. Tỷ lệ giá trị hoàn và tỷ lệ chiết khấu

Hai tỷ lệ có mẫu số khác nhau:

\[
\text{Tỷ lệ giá trị hoàn} =
\frac{\sum \text{refund\_vnd}}
{\sum(\text{gross\_vnd}-\text{discount\_vnd})}\times100\%
\]

\[
\text{Tỷ lệ chiết khấu} =
\frac{\sum \text{discount\_vnd}}
{\sum \text{gross\_vnd}}\times100\%
\]

Theo dữ liệu mẫu:

- Tỷ lệ giá trị hoàn = 290.000 / 2.840.000 × 100% ≈ **10,21%**.
- Tỷ lệ chiết khấu = 160.000 / 3.000.000 × 100% ≈ **5,33%**.

Không được đổi mẫu số mà giữ nguyên tên chỉ số. Tỷ lệ giá trị hoàn khác tỷ lệ hoàn theo số lượng vì đơn giá giữa các mặt hàng khác nhau.

### 4.3. Sai lầm: lấy trung bình của tỷ lệ nhóm

Theo cửa hàng:

| Cửa hàng | Đơn vị bán | Đơn vị hoàn | Tỷ lệ hoàn đơn vị |
|---|---:|---:|---:|
| CH01 | 5 | 1 | 20,00% |
| CH02 | 7 | 1 | 14,29% |
| **Toàn bộ** | **12** | **2** | **16,67%** |

Trung bình đơn giản hai tỷ lệ cửa hàng ≈ **17,14%**, **không phải** tỷ lệ toàn bộ. Lý do: CH01 có 5 đơn vị bán, CH02 có 7, nên mỗi tỷ lệ có trọng số khác nhau.

Cách đúng ở cấp doanh nghiệp là **SUM(returned_units)/SUM(sold_units)**. Nếu chỉ có tỷ lệ và mẫu số của các nhóm, có thể dùng **trung bình có trọng số theo mẫu số**; không cộng hoặc lấy trung bình các phần trăm tùy ý.

### 4.4. Tỷ lệ theo đối tượng nào?

**Tỷ lệ hoàn đơn** cần bảng hoặc logic nhận diện **đơn nào từng có hoàn**, rồi chia cho số **đơn bán hợp lệ**, thay vì lấy số dòng hoàn chia cho số dòng bán. Một đơn có ba sản phẩm hoàn vẫn chỉ là **một đơn có hoàn**.

Trong ví dụ có **2 đơn phát sinh hoàn** (O02, O04) trên **6 đơn bán**, nên tỷ lệ đơn có hoàn là **2/6 = 33,33%**. Con số khác 16,67% theo đơn vị và 10,21% theo giá trị; cả ba có thể cùng đúng vì phản ánh ba câu hỏi khác nhau.

## 5. Tổng hợp nhiều cấp bằng GROUPING SETS

Nhu cầu báo cáo thường gồm đồng thời:

- Chi tiết theo **cửa hàng × nhóm hàng**;
- Tổng của mỗi **cửa hàng**;
- Tổng của mỗi **nhóm hàng** trên tất cả cửa hàng;
- **Tổng toàn doanh nghiệp**.

Nếu viết bốn truy vấn riêng rồi UNION ALL, dễ bị lệch điều kiện lọc hoặc công thức. **GROUPING SETS** cho phép yêu cầu nhiều cấp tổng hợp trong một lệnh.

### 5.1. Truy vấn mẫu

~~~sql
WITH scoped_lines AS (
    SELECT
        order_id,
        store_id,
        category,
        qty_sold,
        returned_qty,
        gross_vnd - discount_vnd AS sold_value_vnd,
        refund_vnd,
        gross_vnd - discount_vnd - refund_vnd AS net_value_vnd
    FROM fact_sales_line
    WHERE business_date >= DATE '2026-11-01'
      AND business_date <  DATE '2026-12-01'
),
multi_level AS (
    SELECT
        store_id,
        category,
        GROUPING(store_id) AS all_stores,
        GROUPING(category) AS all_categories,
        SUM(sold_value_vnd) AS sold_value_vnd,
        SUM(refund_vnd) AS refund_value_vnd,
        SUM(net_value_vnd) AS net_value_vnd,
        SUM(qty_sold) AS sold_units,
        SUM(returned_qty) AS returned_units,
        COUNT(DISTINCT order_id) AS paid_orders
    FROM scoped_lines
    GROUP BY GROUPING SETS (
        (store_id, category),
        (store_id),
        (category),
        ()
    )
)
SELECT
    CASE WHEN all_stores = 1
         THEN 'TAT_CA_CUA_HANG' ELSE store_id END AS store_scope,
    CASE WHEN all_categories = 1
         THEN 'TAT_CA_NHOM' ELSE category END AS category_scope,
    sold_value_vnd,
    refund_value_vnd,
    net_value_vnd,
    sold_units,
    returned_units,
    paid_orders,
    ROUND(100.0 * returned_units /
          NULLIF(sold_units, 0), 2) AS unit_return_pct
FROM multi_level
ORDER BY all_stores, store_scope, all_categories, category_scope;
~~~

**GROUPING(cột)** phân biệt trường hợp NULL do **dòng tổng hợp** với NULL thực sự có trong dữ liệu. Không nên suy rằng cứ thấy category NULL là “Tổng nhóm”: một bản ghi nguồn chưa phân loại cũng có thể có category NULL và phải được xử lý riêng. Hỗ trợ GROUPING SETS và cú pháp GROUPING có thể khác theo hệ quản trị.

### 5.2. Kết quả và phép đối soát

Dưới đây, tiền tính bằng **nghìn VND**. Dấu **Tất cả** chỉ một cấp tổng hợp, không phải một giá trị danh mục có thật.

| Cửa hàng | Nhóm | Bán sau giảm | Hoàn | Ròng | SL bán | SL hoàn | Số đơn DISTINCT |
|---|---|---:|---:|---:|---:|---:|---:|
| CH01 | Phụ kiện | 430 | 150 | 280 | 3 | 1 | 2 |
| CH01 | Thời trang | 850 | 0 | 850 | 2 | 0 | 2 |
| CH01 | **Tất cả** | **1.280** | **150** | **1.130** | **5** | **1** | **3** |
| CH02 | Phụ kiện | 620 | 140 | 480 | 4 | 1 | 2 |
| CH02 | Thời trang | 940 | 0 | 940 | 3 | 0 | 2 |
| CH02 | **Tất cả** | **1.560** | **140** | **1.420** | **7** | **1** | **3** |
| **Tất cả** | Phụ kiện | **1.050** | **290** | **760** | **7** | **2** | **4** |
| **Tất cả** | Thời trang | **1.790** | **0** | **1.790** | **5** | **0** | **4** |
| **Tất cả** | **Tất cả** | **2.840** | **290** | **2.550** | **12** | **2** | **6** |

Kiểm tra theo ba cách **không được trộn lẫn cấp tổng hợp**:

- Tổng ròng từ **bốn ô chi tiết** = 280 + 850 + 480 + 940 = **2.550 nghìn VND**.
- Tổng từ **hai subtotal cửa hàng** = 1.130 + 1.420 = **2.550 nghìn VND**.
- Tổng từ **hai subtotal nhóm hàng** = 760 + 1.790 = **2.550 nghìn VND**.
- Grand total = **2.550 nghìn VND**.

**Không SUM toàn bộ chín dòng của kết quả GROUPING SETS**, vì chúng là **những cách nhìn khác nhau lên cùng giao dịch**. Nếu cộng cả chi tiết, subtotal và grand total, số tiền bị đếm nhiều lần.

### 5.3. Vì sao COUNT(DISTINCT) không cộng được qua nhóm?

Đơn **O01** có cả Phụ kiện và Thời trang. Vì vậy:

- CH01/Phụ kiện có O01, O02 = **2 đơn**.
- CH01/Thời trang có O01, O03 = **2 đơn**.
- Nhưng CH01/Tất cả chỉ có O01, O02, O03 = **3 đơn**, **không phải 2 + 2 = 4**.

Tương tự, tổng số đơn theo hai nhóm toàn hệ thống là **4 + 4 = 8**, nhưng số đơn toàn công ty là **6**, vì có những đơn mua ở cả hai nhóm. Đây là tính chất **không cộng được (non-additive)** của distinct counts theo một số chiều.

Cách đúng là **đếm DISTINCT lại từ dữ liệu đủ chi tiết ở cấp tổng hợp mong muốn** hoặc dùng mô hình tập khóa/trung gian được kiểm chứng. Không lấy các số distinct của nhóm rồi SUM để làm chỉ số toàn hệ thống.

## 6. ROLLUP và CUBE khác GROUPING SETS thế nào?

Với hai chiều **store_id** và **category**:

| Cú pháp | Các cấp được sinh | Khi nên dùng |
|---|---|---|
| GROUP BY store_id, category | Chỉ chi tiết cửa hàng × nhóm | Bảng phân tích chi tiết |
| ROLLUP(store_id, category) | Chi tiết; tổng mỗi cửa hàng; grand total | Báo cáo phân cấp ưu tiên cửa hàng rồi nhóm |
| CUBE(store_id, category) | Chi tiết; tổng theo cửa hàng; tổng theo nhóm; grand total | Cần đầy đủ tổ hợp tổng hợp theo hai chiều |
| GROUPING SETS(...) | Chính xác những cấp đã liệt kê | Muốn kiểm soát chặt các cấp và tránh tính dư |

Trong bộ dữ liệu này:

- ROLLUP(store_id, category) sinh **4 chi tiết + 2 subtotal cửa hàng + 1 grand total = 7 dòng**.
- CUBE(store_id, category) sinh **9 dòng**, tương đương bốn grouping sets ở mục 5.
- Nếu có nhiều chiều, CUBE có thể tạo **rất nhiều tổ hợp cấp tổng hợp**; không nên dùng chỉ vì cú pháp ngắn.

Với báo cáo thực tế có cửa hàng → khu vực → toàn quốc, nên thiết kế **phân cấp có ý nghĩa nghiệp vụ**, xác định các chiều và tập tổng hợp cần phục vụ, thay vì tự cho rằng mọi chiều đều cộng độc lập được.

## 7. Hàm cửa sổ để tính tỷ trọng theo cấp cha

Một yêu cầu khác là: **“Trong mỗi cửa hàng, nhóm hàng này chiếm bao nhiêu phần trăm giá trị bán ròng?”**

Mẫu số của mỗi dòng chi tiết phải là **tổng ròng của chính cửa hàng đó**, không phải tổng toàn công ty.

### 7.1. Tổng hợp trước, tính tỷ trọng sau

~~~sql
WITH store_category AS (
    SELECT
        store_id,
        category,
        SUM(gross_vnd - discount_vnd - refund_vnd)
            AS net_value_vnd
    FROM fact_sales_line
    WHERE business_date >= DATE '2026-11-01'
      AND business_date <  DATE '2026-12-01'
    GROUP BY store_id, category
)
SELECT
    store_id,
    category,
    net_value_vnd,
    SUM(net_value_vnd) OVER (
        PARTITION BY store_id
    ) AS store_total_vnd,
    ROUND(
        100.0 * net_value_vnd /
        NULLIF(
            SUM(net_value_vnd) OVER (PARTITION BY store_id),
            0
        ),
        2
    ) AS pct_of_store
FROM store_category
ORDER BY store_id, category;
~~~

Kết quả:

| Cửa hàng | Nhóm | Ròng (nghìn VND) | Tổng cửa hàng (nghìn VND) | Tỷ trọng trong cửa hàng |
|---|---|---:|---:|---:|
| CH01 | Phụ kiện | 280 | 1.130 | **24,78%** |
| CH01 | Thời trang | 850 | 1.130 | **75,22%** |
| CH02 | Phụ kiện | 480 | 1.420 | **33,80%** |
| CH02 | Thời trang | 940 | 1.420 | **66,20%** |

**SUM(...) OVER (PARTITION BY store_id)** không gộp mất các dòng chi tiết: nó thêm một cột tổng cửa hàng vào mỗi dòng. Ngược lại, GROUP BY chỉ còn một dòng cho mỗi nhóm được khai báo.

**Thứ tự xử lý quan trọng:** nếu lọc chỉ Phụ kiện **trước khi tính cửa sổ**, tổng cửa hàng trong truy vấn chỉ còn Phụ kiện và tỷ trọng có thể sai thành **100%**. Muốn hiển thị riêng Phụ kiện nhưng vẫn chia cho doanh thu **tất cả nhóm**, hãy tính đủ các nhóm trong CTE/cửa sổ trước, rồi lọc kết quả ở lớp ngoài.

### 7.2. Tỷ trọng theo toàn doanh nghiệp

Nếu muốn tỷ trọng của **mỗi cửa hàng** trên toàn doanh nghiệp, phải đổi cấp tính:

~~~sql
WITH store_totals AS (
    SELECT
        store_id,
        SUM(gross_vnd - discount_vnd - refund_vnd)
            AS net_value_vnd
    FROM fact_sales_line
    WHERE business_date >= DATE '2026-11-01'
      AND business_date <  DATE '2026-12-01'
    GROUP BY store_id
)
SELECT
    store_id,
    net_value_vnd,
    ROUND(
        100.0 * net_value_vnd /
        NULLIF(SUM(net_value_vnd) OVER (), 0),
        2
    ) AS pct_of_company
FROM store_totals
ORDER BY store_id;
~~~

CH01 = 1.130/2.550 ≈ **44,31%**; CH02 = 1.420/2.550 ≈ **55,69%**. Không nên gắn nhãn chung chung “% doanh thu” mà không nói **% của cửa hàng hay % của công ty**.

### 7.3. Dùng window để xếp hạng

Có thể kết hợp bảng cửa hàng đã tổng hợp với **ROW_NUMBER**, **RANK** hoặc **DENSE_RANK** theo giá trị ròng. Cần quyết định cách xử lý khi bằng điểm:

- ROW_NUMBER luôn cho thứ tự 1, 2, ... nhưng cần **cột phụ trong ORDER BY** để kết quả ổn định khi hòa.
- RANK cho cùng hạng khi bằng điểm và có thể bỏ qua thứ hạng kế tiếp.
- DENSE_RANK cho cùng hạng khi bằng điểm nhưng không bỏ qua thứ hạng kế tiếp.

Khi báo cáo “Top 5 cửa hàng”, phải chốt nghiệp vụ muốn **đúng 5 dòng** hay **cho phép nhiều dòng cùng hạng 5**. Không thể coi hai cách là tương đương.

## 8. Phân khúc khách hàng bằng CTE và CASE

**Phân khúc (segmentation)** là chia khách hàng thành các nhóm theo quy tắc nghiệp vụ. Ví dụ: phân khúc theo **giá trị bán ròng sau hoàn của đơn mua trong tháng 11**, với hoàn tính đến hết 10/12 như phần dữ liệu gốc.

Định nghĩa minh họa:

| Phân khúc | Giá trị ròng của khách trong kỳ |
|---|---|
| **High** | Từ **800.000 VND** trở lên |
| **Mid** | Từ **300.000 VND** đến dưới 800.000 VND |
| **Low** | Dưới **300.000 VND** |

Ngưỡng ở đây là **giả định cho bài tập**, không phải ngưỡng chuẩn của ngành. Khách mua ở nhiều cửa hàng vẫn là **một khách hàng**, nếu hệ thống đã ánh xạ được cùng customer_id.

### 8.1. Tổng hợp đến cấp khách trước khi phân khúc

~~~sql
WITH customer_metrics AS (
    SELECT
        customer_id,
        SUM(gross_vnd - discount_vnd - refund_vnd)
            AS net_value_vnd,
        COUNT(DISTINCT order_id) AS paid_orders
    FROM fact_sales_line
    WHERE business_date >= DATE '2026-11-01'
      AND business_date <  DATE '2026-12-01'
      AND customer_id IS NOT NULL
    GROUP BY customer_id
),
customer_segments AS (
    SELECT
        customer_id,
        net_value_vnd,
        paid_orders,
        CASE
            WHEN net_value_vnd >= 800000 THEN 'High'
            WHEN net_value_vnd >= 300000 THEN 'Mid'
            ELSE 'Low'
        END AS customer_segment
    FROM customer_metrics
),
segment_summary AS (
    SELECT
        customer_segment,
        COUNT(*) AS customer_count,
        SUM(paid_orders) AS customer_order_count,
        SUM(net_value_vnd) AS segment_value_vnd
    FROM customer_segments
    GROUP BY customer_segment
)
SELECT
    customer_segment,
    customer_count,
    customer_order_count,
    segment_value_vnd,
    ROUND(
        100.0 * segment_value_vnd /
        NULLIF(SUM(segment_value_vnd) OVER (), 0),
        2
    ) AS pct_of_known_customer_value
FROM segment_summary
ORDER BY
    CASE customer_segment
        WHEN 'High' THEN 1
        WHEN 'Mid' THEN 2
        ELSE 3
    END;
~~~

**Lưu ý về customer_order_count:** việc SUM(paid_orders) từ cấp khách chỉ là tổng **đơn trên khách** và bằng số đơn duy nhất của hệ thống khi **mỗi đơn thuộc đúng một khách** và mã đơn đúng phạm vi. Nếu một đơn có thể thuộc nhiều người hoặc mã đơn không duy nhất giữa nguồn, cần định nghĩa lại và đếm từ cấp đơn để tránh lặp.

### 8.2. Tự đối soát phân khúc

| Khách hàng | Đơn đã bán | Giá trị ròng theo cohort (nghìn VND) | Phân khúc |
|---|---:|---:|---|
| C01 | 2 | 1.360 | High |
| C02 | 1 | 0 | Low |
| C03 | 1 | 450 | Mid |
| C04 | 1 | 200 | Low |
| C05 | 1 | 540 | Mid |
| **Tổng** | **6** | **2.550** | **5 khách** |

Kết quả theo nhóm:

| Phân khúc | Số khách | Tổng tiền ròng (nghìn VND) | Tỷ trọng tiền trong khách đã định danh |
|---|---:|---:|---:|
| High | 1 | 1.360 | **53,33%** |
| Mid | 2 | 990 | **38,82%** |
| Low | 2 | 200 | **7,84%** |
| **Tổng** | **5** | **2.550** | **100% trước làm tròn** |

Tổng các tỷ lệ **làm tròn từng dòng** có thể là **99,99%**, không có nghĩa bị thiếu dữ liệu. Khi cần hiển thị tổng 100%, hãy quy định cách xử lý phần dư do làm tròn thay vì sửa các tử số gốc.

### 8.3. Hai lỗi phân khúc rất phổ biến

**Lỗi 1 — Phân khúc từng dòng bán rồi đếm khách.** C01 có nhiều dòng giá trị dưới 800.000 VND, nhưng tổng sau hoàn của C01 là **1.360.000 VND**. Nếu phân loại mỗi dòng trước, C01 sẽ bị gán sai phân khúc và còn có thể xuất hiện ở nhiều nhóm. **Phải tổng hợp tới cấp khách trước khi CASE**.

**Lỗi 2 — Cộng DISTINCT khách từ mỗi cửa hàng.** Trong ví dụ, CH01 có **3 khách khác nhau** (C01, C02, C03), CH02 có **3 khách khác nhau** (C01, C04, C05). Cộng 3 + 3 = 6 là sai vì C01 xuất hiện ở hai cửa hàng; toàn doanh nghiệp chỉ có **5 khách**. COUNT(DISTINCT customer_id) **không cộng được** qua cửa hàng khi khách có thể mua ở nhiều nơi.

### 8.4. Quy tắc cần chốt trước khi dùng phân khúc

- Phân khúc theo **một tháng**, 90 ngày gần nhất hay toàn bộ lịch sử? Cùng một khách có thể đổi phân khúc khi cửa sổ thời gian đổi.
- Hoàn tiền được tính theo **ngày hoàn** hay quy về **đơn bán gốc**? Trong bài đang dùng cách thứ hai.
- Chỉ tính khách có định danh hay cả **khách vãng lai**? Nhiều giao dịch customer_id NULL không được gộp thành **một khách** bằng GROUP BY NULL rồi diễn giải là người thật.
- Nếu giá trị ròng của khách **âm** do chính sách hoàn/điều chỉnh, phải xác định phân khúc và tỷ trọng có còn mang ý nghĩa không.
- Nếu cần báo cáo phân khúc **tại thời điểm mua**, phải quản lý lịch sử/snapshot của phân khúc; không nối mọi giao dịch quá khứ vào nhãn khách hiện tại và xem đó là sự thật lịch sử.
- Phân khúc theo giá trị mua là một cách; có thể mở rộng theo **RFM** (recency, frequency, monetary), tần suất đơn, nhóm hàng hoặc hoạt động, nhưng mỗi trục phải có công thức và grain rõ.

## 9. Chỉ số không cộng được và bán cộng được

Không phải mọi measure đều có thể dùng SUM khi chuyển cấp.

| Loại measure | Ví dụ | Quy tắc khi tăng cấp tổng hợp |
|---|---|---|
| **Additive (cộng được)** | Giá trị bán, giá trị hoàn, số lượng bán khi cùng đơn vị | SUM theo các chiều không chồng lấn và cùng quy tắc |
| **Non-additive (không cộng được)** | Tỷ lệ, tỷ trọng, COUNT(DISTINCT khách/đơn) khi đối tượng trùng giữa nhóm | Tính lại bằng tử số/mẫu số hoặc tập khóa ở cấp đích |
| **Semi-additive (bán cộng được)** | Tồn kho tại cuối ngày, dư nợ tại một thời điểm | Có thể cộng theo cửa hàng/sản phẩm **cùng thời điểm**, không cộng tùy tiện qua ngày |

Ví dụ tồn kho ngày 05/11 là 100 chiếc, ngày 06/11 là 90 chiếc. **Tồn cuối ngày 06/11 là 90**, không phải 100 + 90 = 190. Nhưng tồn kho của hai cửa hàng **tại cùng thời điểm** có thể cộng nếu đơn vị và quy tắc sở hữu hàng hóa nhất quán.

**Trung bình giá bán, tỷ lệ chuyển đổi, biên lợi nhuận và phần trăm chiết khấu** đều cần công thức kết hợp đúng tử số–mẫu số. Một measure trong Power BI hoặc Looker nên được thiết kế để **tái tính ở cấp filter hiện tại**, không lấy SUM các phần trăm đã hiển thị trong bảng khác.

## 10. Phân biệt WHERE, HAVING và filter của hàm cửa sổ

Vị trí áp điều kiện lọc quyết định kết quả:

| Vị trí | Tác dụng | Rủi ro nếu dùng sai |
|---|---|---|
| **WHERE** | Lọc **dòng nguồn** trước khi tổng hợp | Mất mẫu số hoặc loại các dòng cần tính tỷ lệ |
| **HAVING** | Lọc **nhóm** sau khi GROUP BY tính xong | Không tạo lại tổng công ty nếu đã tính từ một tập nhóm khác |
| **Window trong SELECT** | Tính trên các dòng của kết quả ở cấp đang xử lý | Nếu lọc trước cửa sổ, mẫu số thay đổi |
| **WHERE ở truy vấn ngoài của CTE** | Lọc **kết quả đã tính** | Hữu ích để hiển thị một nhóm nhưng giữ mẫu số toàn phần từ CTE |

Ví dụ câu hỏi **“Nhóm Phụ kiện chiếm bao nhiêu % giá trị ròng của CH01?”**:

- **Sai:** WHERE category = 'Phụ kiện', sau đó SUM theo CH01 và chia cho tổng của chính tập đã lọc → có thể thành **100%**.
- **Đúng:** tính tổng ròng CH01 của **mọi nhóm** = **1.130.000 VND**; tử số Phụ kiện = **280.000 VND**; tỷ trọng = **24,78%**.

Nếu yêu cầu **“Tỷ lệ hoàn của các nhóm có doanh thu trên 500.000 VND”**, phải nói rõ doanh thu nào, kỳ nào, đơn vị VND và nhóm cấp nào. Lọc nhóm bằng HAVING khác với loại từng dòng có doanh thu thấp ở WHERE; bước lọc có thể làm thay đổi phạm vi mẫu số toàn công ty.

## 11. Thiết kế đa cấp mà không làm nhân tiền khi JOIN

Trước khi GROUP BY, kiểm tra đường nối tới dimension:

- **fact_sales_line:** một dòng sản phẩm của đơn đã thanh toán.
- **dim_product:** nếu có lịch sử SCD Type 2 thì một sản phẩm có **nhiều phiên bản**.
- **dim_store:** một cửa hàng có thể có lịch sử vùng quản lý.
- **dim_customer:** nếu CRM gộp/sửa mã khách, định danh có thể thay đổi theo thời gian.

Nếu JOIN fact với dim_product chỉ bằng product_id mà **không xét surrogate key hoặc khoảng hiệu lực**, một dòng có thể khớp hai phiên bản và nhân đôi giá trị trước khi SUM. Tỷ lệ sau JOIN sẽ sai cho dù SQL dùng NULLIF và GROUPING SETS đúng.

### Kiểm tra đếm dòng và bảo toàn tiền

Trước và sau JOIN, phải đối soát:

1. **Khóa dòng fact:** một dòng nguồn xuất hiện đúng một lần ở đầu ra khi quan hệ kỳ vọng là nhiều–một.
2. **Số dòng:** 8 dòng fact mẫu vẫn là 8 dòng sau khi bổ sung dimension hợp lệ.
3. **Giá trị bán, hoàn và ròng:** 2.840.000 / 290.000 / 2.550.000 VND không đổi vì chỉ JOIN bổ sung thuộc tính.
4. **Mã chưa ánh xạ:** không bỏ dòng âm thầm bằng INNER JOIN; xử lý theo quy tắc được duyệt.
5. **Thời gian và lịch sử:** category trong mẫu được hiểu **tại ngày bán**, không phải nhóm hiện tại.

### Điều kiện nguồn và tỷ lệ theo cấp

Không lấy số khách hàng DISTINCT từ bảng dimension đã JOIN vào fact **mà quên kiểm tra số bản ghi dim khớp**; không dùng COUNT(*) thay COUNT(DISTINCT) nếu định nghĩa là số khách/đơn; và không lấy ngày nạp thay ngày kinh doanh chỉ để truy vấn chạy nhanh hơn.

Nếu báo cáo theo cả tỷ lệ khách hàng, số đơn, doanh thu và tồn kho, cân nhắc **nhiều fact có grain khác nhau** và lớp semantic chung, thay vì JOIN trực tiếp mọi fact theo ngày–cửa hàng rồi cộng tiền và số lượng.

## 12. Hiệu năng và khả năng mở rộng của SQL phân tích

**Đúng số liệu là điều kiện bắt buộc; tối ưu chỉ bắt đầu sau khi có bộ kiểm thử đúng.** Một truy vấn có thể nhanh nhưng thiếu dòng vì INNER JOIN, hoặc chậm vì vừa quét nhiều năm vừa tính DISTINCT trên quá nhiều khóa.

Các nguyên tắc hữu ích:

1. **Lọc kỳ ở đầu:** sử dụng khoảng ngày nửa mở trên trường phù hợp, ví dụ tháng 11/2026, để hệ thống có cơ hội partition pruning.
2. **Chỉ đọc cột cần thiết:** tránh SELECT * từ fact rất rộng khi chỉ cần ngày, mã, số tiền và số lượng.
3. **Tổng hợp ở grain hợp lý:** từ dòng bán lên khách trước khi phân khúc; từ dòng bán lên cửa hàng–nhóm trước khi tính tỷ trọng.
4. **Không mở rộng JOIN không kiểm soát:** xác nhận tính duy nhất phía dimension; giảm dữ liệu trước JOIN nếu không làm mất ngữ nghĩa.
5. **Chỉ tạo các grouping sets cần dùng:** CUBE nhiều chiều có thể tạo nhiều cấp tổng hợp và tăng chi phí.
6. **Tách measure cộng được và distinct:** có thể thiết kế bảng tổng hợp chứa tử số/mẫu số cộng được; distinct khách/đơn cần chính sách riêng.
7. **Xem execution plan:** lượng dữ liệu quét, số dòng sau JOIN, phép sort/shuffle, bộ nhớ, thời gian chờ và độ đồng thời.
8. **Kiểm soát dữ liệu đến muộn:** nếu khoản hoàn mới được xác nhận, nhóm và phân khúc của kỳ bán cũ có thể đổi; cần refresh dữ liệu bị ảnh hưởng và ghi phiên bản công bố.

Một dashboard Power BI dùng import, Tableau dùng extract hoặc Looker dùng cache có thể hiển thị **kết quả truy vấn cũ** sau khi ETL đã cập nhật. Vì vậy ngoài thời gian truy vấn cần theo dõi **thời điểm dữ liệu đã bao phủ**, thời điểm refresh semantic và lần công bố dashboard.

### Khi nào xây bảng tổng hợp?

Nếu dashboard thường xuyên hỏi tổng bán/hoàn theo **ngày–cửa hàng–nhóm**, có thể tạo bảng tổng hợp với các cột **sold_value_vnd, refund_vnd, sold_units, returned_units**. Từ đó vẫn tái tính được tỷ lệ hoàn đơn vị và tỷ lệ giá trị hoàn ở cấp cao hơn bằng **SUM tử số / SUM mẫu số**.

Tuy nhiên, nếu bảng tổng hợp chỉ giữ **return_pct** mà bỏ sold_units/returned_units, sẽ khó tái tính tỷ lệ toàn công ty chính xác. Nếu cần COUNT(DISTINCT khách) theo nhiều cấp mà một khách xuất hiện ở nhiều nhóm, bảng tổng hợp đơn giản không đủ: phải thiết kế cách đếm từ khóa hoặc cấu trúc tổng hợp đặc biệt có tính chất đã kiểm chứng.

## 13. Checklist nghiệm thu chỉ số đa cấp

Trước khi dùng truy vấn để cấp dữ liệu cho dashboard, nên xác nhận:

| Mục kiểm tra | Điều kiện đạt |
|---|---|
| Định nghĩa KPI | Tử số, mẫu số, kỳ, tiền tệ, trạng thái, quy tắc hoàn được duyệt |
| Grain | Một dòng fact, một đơn, một khách và các cấp báo cáo được mô tả rõ |
| Chống trùng | Khóa fact duy nhất; JOIN dimension không nhân dòng |
| Phạm vi lọc | Cùng ngày kinh doanh và mốc hoàn được chốt; không trộn ngày nhận |
| Kiểu tính toán | Không chia nguyên; mẫu số 0 có xử lý; NULL không bị thay 0 tùy tiện |
| GROUPING SETS | Có phân biệt dòng detail/subtotal/grand total; không cộng tất cả các cấp |
| Distinct count | Tính lại đúng cấp; không SUM số đơn/khách đã distinct ở nhóm con |
| Tỷ trọng | Mẫu số là nhóm cha hay toàn doanh nghiệp được đặt tên rõ |
| Segmentation | Tổng hợp tới cấp khách **trước khi CASE**; ngưỡng không chồng lấn và bao phủ |
| Đối soát | Tổng bán **2.840.000**, hoàn **290.000**, ròng **2.550.000 VND** trên bộ mẫu |
| Công bố | Có metadata kỳ, thời điểm cập nhật, phiên bản metric và trạng thái chất lượng |

### Lỗi thường gặp và cách sửa

| Lỗi | Hậu quả | Cách sửa |
|---|---|---|
| AVG(tỷ lệ cửa hàng) | Sai tỷ lệ toàn công ty | SUM(tử số)/SUM(mẫu số) |
| COUNT(*) trên dòng đơn | Nhầm dòng hàng thành đơn | COUNT(DISTINCT khóa đơn đủ phạm vi) |
| Cộng các COUNT(DISTINCT) theo nhóm | Trùng đơn giữa nhiều nhóm hàng | Đếm DISTINCT lại trên dữ liệu nguồn phù hợp |
| WHERE category trước khi tính tổng cửa hàng | Tỷ trọng thành 100% | Tính tổng cha trước, lọc hiển thị sau |
| CASE phân khúc trên từng dòng bán | Khách bị phân loại sai và trùng nhóm | SUM đến cấp customer_id rồi mới CASE |
| JOIN SCD Type 2 chỉ theo product_id | Nhân giá trị, sai mọi cấp báo cáo | Dùng surrogate key hoặc khoảng hiệu lực |
| Cộng toàn bộ kết quả ROLLUP/CUBE | Đếm nhiều lần cùng dòng fact | Chọn **một cấp** tổng hợp cho tổng cần kiểm |
| Dùng COALESCE(mẫu số 0, 1) | Tạo tỷ lệ có vẻ hợp lệ nhưng sai nghĩa | NULLIF, gắn nhãn không áp dụng |
| Gộp customer_id NULL thành một khách | Sai số khách và phân khúc | Chính sách khách ẩn danh riêng |
| Không ghi mốc chốt hoàn | KPI tháng cũ thay đổi khó giải thích | Mốc dữ liệu, version và quy tắc restatement |

## 14. Bài tập thực hành

### Bài 1 — Tính ba tỷ lệ có mẫu số khác nhau

Dùng bộ dữ liệu mục 2, hãy tính:

1. Tỷ lệ hoàn **theo số lượng**;
2. Tỷ lệ hoàn **theo giá trị bán sau chiết khấu**;
3. Tỷ lệ **đơn bán có ít nhất một sản phẩm hoàn**.

Nêu tử số/mẫu số và vì sao ba kết quả không giống nhau.

### Bài 2 — Đếm đơn ở nhiều cấp

Đơn O01 có hai dòng thuộc Phụ kiện và Thời trang ở CH01, đơn O04 cũng có hai nhóm ở CH02. Hãy tính:

1. Số đơn DISTINCT của từng ô CH01/Phụ kiện, CH01/Thời trang, CH02/Phụ kiện, CH02/Thời trang.
2. Số đơn của CH01, CH02 và toàn hệ thống.
3. Vì sao cộng số đơn của bốn ô chi tiết không ra tổng số đơn doanh nghiệp?

### Bài 3 — Tỷ trọng doanh thu

1. Tính ròng sau hoàn của Phụ kiện và Thời trang tại CH01.
2. Tính **tỷ trọng Phụ kiện trong tổng ròng CH01**.
3. Tính **tỷ trọng CH01 trong tổng ròng toàn doanh nghiệp**.
4. Mô tả vì sao đặt WHERE category = 'Phụ kiện' trước khi chạy window sum theo cửa hàng có thể cho kết quả sai.

### Bài 4 — Phân khúc khách

Dựa vào các ngưỡng High/Mid/Low ở mục 8:

1. Tính ròng của C01–C05 trước khi gán phân khúc.
2. Tính số khách, số đơn và tiền ròng trong từng phân khúc.
3. Tính tỷ trọng tiền ròng của phân khúc High.
4. Nếu một khách mua ở cả hai cửa hàng, tại sao không cộng số khách DISTINCT từng cửa hàng để tính số khách toàn công ty?

### Bài 5 — Chọn đúng kỹ thuật tổng hợp

Một dashboard cần hiển thị (a) bốn ô cửa hàng × nhóm; (b) subtotal mỗi cửa hàng; (c) subtotal mỗi nhóm; (d) grand total. Chọn giữa ROLLUP, CUBE và GROUPING SETS; cho biết số dòng kết quả kỳ vọng trong dữ liệu mẫu, và cách tránh hiển thị giá trị NULL của danh mục thật như một subtotal.

### Bài 6 — Giải thích biến động do trả hàng đến muộn

Báo cáo tháng 11 đã công bố khi chưa nhận khoản hoàn 140.000 VND của dòng O04-1; sau đó khoản hoàn được liên kết với dòng bán gốc theo chính sách cohort. Hãy xác định **ròng trước khi bổ sung khoản hoàn**, **ròng sau khi bổ sung**, và nêu những kiểm tra cần thực hiện trước khi phát hành lại báo cáo. Giải thích vì sao nếu KPI dùng **ngày thực tế hoàn** thay vì cohort, cách ghi nhận theo tháng sẽ khác.

### Đáp án và gợi ý tự đối chiếu

- **Bài 1:** (1) 2/12 = **16,67%** đơn vị; (2) 290.000/2.840.000 ≈ **10,21%** giá trị; (3) hai đơn O02 và O04 trên sáu đơn O01–O06 = **33,33%** số đơn. Các mẫu số khác nhau nên chỉ số khác nhau.
- **Bài 2:** Mỗi ô chi tiết có **2 đơn**; CH01 **3**, CH02 **3**, toàn hệ thống **6**. Cộng bốn ô = **8** vì O01 và O04 xuất hiện ở hai nhóm. Distinct count không cộng được qua những nhóm chồng lấn.
- **Bài 3:** CH01/Phụ kiện **280.000 VND**, CH01/Thời trang **850.000 VND**, tổng CH01 **1.130.000 VND**. Tỷ trọng Phụ kiện = **24,78%** trong CH01; tỷ trọng CH01 = 1.130.000/2.550.000 = **44,31%** toàn công ty. Lọc trước cửa sổ làm mất các nhóm của mẫu số.
- **Bài 4:** C01 **1.360.000 VND (High, 2 đơn)**; C02 **0 (Low, 1 đơn)**; C03 **450.000 (Mid, 1 đơn)**; C04 **200.000 (Low, 1 đơn)**; C05 **540.000 (Mid, 1 đơn)**. High **1 khách, 2 đơn, 1.360.000 VND**; Mid **2 khách, 2 đơn, 990.000 VND**; Low **2 khách, 2 đơn, 200.000 VND**. Tỷ trọng High ≈ **53,33%**. C01 xuất hiện ở cả CH01 và CH02, nên cộng distinct từng cửa hàng đếm khách này hai lần.
- **Bài 5:** CUBE(store_id, category) hoặc GROUPING SETS liệt kê bốn tập ở mục 5 đều tạo **9 dòng**: 4 chi tiết + 2 tổng cửa hàng + 2 tổng nhóm + 1 toàn bộ. ROLLUP(store_id, category) mặc định chỉ có **7 dòng** và thiếu subtotal nhóm trên mọi cửa hàng. Dùng GROUPING(cột), không suy từ giá trị NULL.
- **Bài 6:** Trước khi nhận hoàn 140.000 VND của O04-1, tổng hoàn mới là **150.000 VND** và giá trị ròng = 2.840.000 − 150.000 = **2.690.000 VND**. Sau cập nhật, hoàn **290.000 VND**, ròng **2.550.000 VND**, giảm **140.000 VND**. Đối soát khóa dòng bán/hoàn, tổng số lượng, mốc chốt hoàn, các cấp subtotal và phiên bản công bố. Nếu KPI theo ngày hoàn, khoản hoàn thuộc kỳ của **sự kiện hoàn**, không tự điều chỉnh ngược kỳ bán.

**Ghi nhớ:** SQL phân tích không khó nhất ở phép chia hay GROUP BY, mà ở việc giữ **đúng đối tượng đếm, đúng grain, đúng phạm vi, đúng cấp mẫu số và đúng thời điểm nghiệp vụ**. Tính **tử số và mẫu số trước rồi chia**, phân khúc **sau khi tổng hợp tới cấp khách**, và sử dụng **GROUPING SETS/ROLLUP/CUBE hoặc window function** khi cần so nhiều cấp. Chỉ đưa số liệu vào dashboard khi các cấp tổng hợp đối soát được với fact gốc và quy tắc KPI đã được phê duyệt.
