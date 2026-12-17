# Đối chiếu giữa Excel, SQL và công cụ BI theo cùng định nghĩa

Một báo cáo doanh thu cho cùng kỳ đang cho ba kết quả khác nhau: Excel là 4,2 triệu đồng, truy vấn SQL là 4,8 triệu đồng và dashboard Power BI là 3,1 triệu đồng. Nhóm BI không nên chọn ngay một con số làm chuẩn. Trước tiên cần xác định cả ba công cụ có đang tính cùng chỉ số, cùng tập giao dịch, cùng thời điểm dữ liệu và cùng cách xử lý chiết khấu, hoàn tiền hay không.

Trong chương **Kiểm tra số liệu** của mô-đun **Business Intelligence (BI)**, bài học này hướng dẫn đối chiếu kết quả giữa Excel, SQL và công cụ BI theo một định nghĩa KPI thống nhất. Người học sẽ xây dựng hợp đồng định nghĩa chỉ số, xác định độ hạt dữ liệu và snapshot, viết công thức tương đương trong Excel, SQL Server và Power BI/Tableau/Looker, đối chiếu tổng và số lượng theo kỳ, phát hiện sai lệch do bộ lọc, NULL, join, ngày giờ hoặc làm tròn, rồi ghi nhận kết quả kiểm định trước khi công bố báo cáo.

> **Nguyên tắc:** Chỉ so sánh các kết quả khi chúng cùng định nghĩa nghiệp vụ, cùng độ hạt, cùng phạm vi thời gian, cùng trạng thái giao dịch, cùng đơn vị tiền tệ và cùng snapshot dữ liệu. Nếu một điều kiện khác nhau, hãy làm rõ khác biệt trước khi kết luận có lỗi tính toán.

## 1. Kết quả học tập

Sau bài này, người học có thể:

1. Viết định nghĩa KPI đủ rõ để triển khai giống nhau ở nhiều công cụ.
2. Xác định độ hạt của dữ liệu và khóa dùng để đếm giao dịch.
3. Chuẩn hóa điều kiện lọc, trạng thái, ngày giờ, tiền tệ và quy tắc NULL.
4. Tạo công thức doanh thu thuần tương đương trong Excel, SQL và BI.
5. Đối chiếu tổng doanh thu, số giao dịch và kết quả theo tháng.
6. Phân biệt sai lệch do định nghĩa với sai lệch do dữ liệu hoặc triển khai.
7. Phát hiện trùng khóa, thiếu dòng, fanout và điều kiện join sai.
8. Kiểm tra thời điểm snapshot, timezone và biên khoảng ngày.
9. Thiết lập ngưỡng chênh lệch và quy trình xử lý sai lệch.
10. Lập biên bản kiểm định và phê duyệt số liệu trước khi phát hành báo cáo.

## 2. Tình huống và dữ liệu mẫu

Một doanh nghiệp bán lẻ muốn đối chiếu KPI doanh thu thuần tháng 01 đến tháng 03/2025 giữa Excel, SQL và dashboard BI. Bảng Orders có một dòng cho mỗi đơn hàng.

| Order ID | Order Date | Status | Channel | Gross Amount (VND) | Discount (VND) | Refund (VND) |
|---|---|---|---|---:|---:|---:|
| O001 | 05/01/2025 | Completed | Online | 1.000.000 | 100.000 | 0 |
| O002 | 18/01/2025 | Completed | Store | 500.000 | 0 | 50.000 |
| O003 | 20/01/2025 | Cancelled | Online | 300.000 | 0 | 0 |
| O004 | 04/02/2025 | Completed | Online | 800.000 | 80.000 | 0 |
| O005 | 12/02/2025 | Completed | Store | 700.000 | 70.000 | 100.000 |
| O006 | 20/02/2025 | Pending | Online | 400.000 | 0 | 0 |
| O007 | 25/02/2025 | Completed | Online | 600.000 | 60.000 | 40.000 |
| O008 | 02/03/2025 | Completed | Store | 1.200.000 | 100.000 | 0 |

Định nghĩa nghiệp vụ được phê duyệt cho bài thực hành:

- Một dòng dữ liệu đại diện cho một đơn hàng.
- Khóa giao dịch là Order ID, duy nhất và không NULL.
- Chỉ tính các đơn có Status = Completed.
- Doanh thu thuần của một đơn = Gross Amount − Discount − Refund.
- Đơn Cancelled và Pending không đóng góp doanh thu.
- Refund là tổng tiền hoàn đã ghi nhận cho đơn tại snapshot đối chiếu.
- Ngày phân nhóm là Order Date theo lịch Việt Nam, kiểu Date.
- Đơn vị báo cáo là VND; không quy đổi ngoại tệ trong ví dụ.
- Phạm vi ngày từ 01/01/2025 đến hết 31/03/2025.

Không tự suy diễn định nghĩa khác khi triển khai. Nếu tổ chức định nghĩa doanh thu thuần theo ngày ghi nhận thanh toán, ngày giao hàng hoặc ngày hạch toán, phải thay hợp đồng KPI trước khi viết công thức.

## 3. Viết hợp đồng định nghĩa KPI trước khi tính

Hợp đồng KPI là mô tả thống nhất để Excel, SQL và BI cùng thực hiện một quy tắc.

### 3.1. Hợp đồng KPI mẫu

| Thuộc tính | Định nghĩa |
|---|---|
| Tên KPI | Doanh thu thuần |
| Mục đích | Đo giá trị bán hàng sau chiết khấu và hoàn tiền của đơn hoàn tất |
| Đơn vị | VND |
| Độ hạt nguồn | Một dòng/Order ID |
| Khóa | Order ID |
| Điều kiện đủ | Status chuẩn hóa = Completed |
| Công thức | Gross Amount − Discount − Refund |
| Ngày phân nhóm | Order Date |
| Khoảng thời gian | Từ ngày bắt đầu đến trước ngày kết thúc kế tiếp |
| Snapshot | Cùng một thời điểm dữ liệu đã nạp hoàn tất |
| NULL ở số tiền | Là lỗi chất lượng; không tự đổi thành 0 nếu chưa được phê duyệt |
| Làm tròn | Giữ độ chính xác ở cấp giao dịch; chỉ định dạng hiển thị khi trình bày |
| Chủ sở hữu | Business Owner phê duyệt định nghĩa; BI Owner duy trì triển khai |

### 3.2. Phân biệt Gross Amount, Net Sales và Cash Received

Ba khái niệm có thể cho kết quả khác nhau:

- Gross Amount: giá trị hàng trước chiết khấu và hoàn tiền.
- Net Sales: doanh thu sau các khoản điều chỉnh được định nghĩa trong KPI.
- Cash Received: tiền thực thu, có thể khác ngày ghi nhận đơn và có thể gồm phí hoặc thuế theo quy tắc kế toán.

Không dùng tên “Doanh thu” chung chung cho các measure có định nghĩa khác nhau. Tên hiển thị, mô tả field và tài liệu KPI phải nhất quán.

### 3.3. Ghi rõ điều kiện lọc

Trong ví dụ, chỉ Status = Completed được tính. Nếu một công cụ tính cả Pending hoặc Cancelled, kết quả không còn cùng KPI dù phép trừ tiền đúng.

Chuẩn hóa trạng thái trước khi so sánh:

- Loại khoảng trắng đầu/cuối.
- Thống nhất chữ hoa/thường.
- Ánh xạ mã trạng thái nguồn về danh mục chuẩn.
- Không tự gộp Refunded, Partially Refunded và Completed nếu nghiệp vụ phân biệt chúng.

## 4. Tính baseline độc lập từ dữ liệu mẫu

Tính doanh thu thuần từng đơn Completed:

| Order ID | Trạng thái | Gross | Discount | Refund | Net Sales |
|---|---|---:|---:|---:|---:|
| O001 | Completed | 1.000.000 | 100.000 | 0 | 900.000 |
| O002 | Completed | 500.000 | 0 | 50.000 | 450.000 |
| O003 | Cancelled | 300.000 | 0 | 0 | 0 |
| O004 | Completed | 800.000 | 80.000 | 0 | 720.000 |
| O005 | Completed | 700.000 | 70.000 | 100.000 | 530.000 |
| O006 | Pending | 400.000 | 0 | 0 | 0 |
| O007 | Completed | 600.000 | 60.000 | 40.000 | 500.000 |
| O008 | Completed | 1.200.000 | 100.000 | 0 | 1.100.000 |

Tổng hợp:

| Kỳ | Số đơn Completed | Gross Amount | Discount | Refund | Net Sales |
|---|---:|---:|---:|---:|---:|
| 01/2025 | 2 | 1.500.000 | 100.000 | 50.000 | 1.350.000 |
| 02/2025 | 3 | 2.100.000 | 210.000 | 140.000 | 1.750.000 |
| 03/2025 | 1 | 1.200.000 | 100.000 | 0 | 1.100.000 |
| **Tổng** | **6** | **4.800.000** | **410.000** | **190.000** | **4.200.000** |

Đối chiếu phương trình tổng:

\[
4.800.000 - 410.000 - 190.000 = 4.200.000\ \text{VND}
\]

Các đơn O003 và O006 không đóng góp doanh thu. Số đơn trong KPI là 6, dù bảng nguồn có 8 dòng.

## 5. Chuẩn bị dữ liệu Excel

### 5.1. Chuyển vùng dữ liệu thành Table

1. Chọn vùng dữ liệu Orders.
2. Nhấn Ctrl + T và xác nhận bảng có tiêu đề.
3. Đặt tên Table là Orders.
4. Kiểm tra Order ID không trùng và không trống.
5. Đặt Order Date thành kiểu Date thật, không phải chuỗi hiển thị giống ngày.
6. Đặt các cột tiền thành Number/Currency với đơn vị VND.

Không dùng màu ô hoặc định dạng hiển thị để thay thế dữ liệu chuẩn. Một ô hiển thị 1.000.000 vẫn có thể là text và không tham gia phép tính đúng.

### 5.2. Tạo cột Net Sales

Thêm cột Net Sales trong Table:

~~~excel
=IF(UPPER(TRIM([@Status]))="COMPLETED",
   [@[Gross Amount (VND)]]-[@[Discount (VND)]]-[@[Refund (VND)]],
   0)
~~~

Giải thích:

- TRIM loại khoảng trắng thừa đầu/cuối của trạng thái.
- UPPER chuẩn hóa chữ hoa.
- Chỉ đơn Completed mới được tính.
- Đơn khác trạng thái trả về 0 trong cột đóng góp KPI.

Ví dụ giả định ba cột tiền đều có giá trị số hợp lệ. Nếu một cột tiền bị trống, phải gắn cờ dữ liệu lỗi trước khi dùng công thức; không mặc định ô trống đồng nghĩa với 0 nếu hợp đồng KPI chưa quy định.

### 5.3. Kiểm tra số tiền thiếu

Thêm cột Amount Check:

~~~excel
=IF(OR([@[Gross Amount (VND)]]="",
       [@[Discount (VND)]]="",
       [@[Refund (VND)]]=""),
   "MISSING_AMOUNT",
   "OK")
~~~

Lọc các dòng MISSING_AMOUNT và xử lý theo quy tắc dữ liệu. Không âm thầm thay NULL bằng 0 chỉ để tổng Excel khớp với SQL.

### 5.4. Tính tổng doanh thu thuần

~~~excel
=SUM(Orders[Net Sales])
~~~

Kết quả mong đợi: **4.200.000 VND**.

### 5.5. Tính theo tháng

Doanh thu tháng 1:

~~~excel
=SUMIFS(Orders[Net Sales],
        Orders[Order Date],">="&DATE(2025,1,1),
        Orders[Order Date],"<"&DATE(2025,2,1))
~~~

Doanh thu tháng 2:

~~~excel
=SUMIFS(Orders[Net Sales],
        Orders[Order Date],">="&DATE(2025,2,1),
        Orders[Order Date],"<"&DATE(2025,3,1))
~~~

Doanh thu tháng 3:

~~~excel
=SUMIFS(Orders[Net Sales],
        Orders[Order Date],">="&DATE(2025,3,1),
        Orders[Order Date],"<"&DATE(2025,4,1))
~~~

Kết quả lần lượt là 1.350.000, 1.750.000 và 1.100.000 VND. Excel có thể dùng dấu chấm phẩy thay dấu phẩy làm dấu phân cách tham số tùy thiết lập vùng.

## 6. Tính cùng KPI bằng SQL

Giả sử dữ liệu nằm trong SQL Server ở bảng dbo.Orders. Truy vấn sau chuẩn hóa trạng thái và tổng hợp theo tháng:

Ví dụ dùng tên cột vật lý dạng snake_case: order_id, order_date, status, gross_amount, discount_amount và refund_amount. Đây là ánh xạ tương ứng với các tiêu đề hiển thị trong bảng mẫu.

~~~sql
WITH normalized AS (
    SELECT
        order_id,
        order_date,
        UPPER(LTRIM(RTRIM(status))) AS status_normalized,
        gross_amount,
        discount_amount,
        refund_amount
    FROM dbo.Orders
    WHERE order_date >= '20250101'
      AND order_date <  '20250401'
)
SELECT
    DATEFROMPARTS(
        YEAR(order_date),
        MONTH(order_date),
        1
    ) AS month_start,
    COUNT(*) AS source_rows,
    SUM(
        CASE
            WHEN status_normalized = 'COMPLETED'
            THEN gross_amount - discount_amount - refund_amount
            ELSE 0
        END
    ) AS net_sales,
    SUM(
        CASE
            WHEN status_normalized = 'COMPLETED' THEN 1
            ELSE 0
        END
    ) AS completed_orders
FROM normalized
GROUP BY
    DATEFROMPARTS(
        YEAR(order_date),
        MONTH(order_date),
        1
    )
ORDER BY month_start;
~~~

Kết quả mong đợi:

| month_start | source_rows | completed_orders | net_sales |
|---|---:|---:|---:|
| 2025-01-01 | 3 | 2 | 1.350.000 |
| 2025-02-01 | 4 | 3 | 1.750.000 |
| 2025-03-01 | 1 | 1 | 1.100.000 |

source_rows là số dòng nguồn trong từng tháng, còn completed_orders là số đơn đủ điều kiện. Hai con số khác nhau vì dữ liệu có Cancelled và Pending.

### 6.1. Truy vấn tổng toàn kỳ

~~~sql
SELECT
    COUNT(*) AS source_rows,
    COUNT(DISTINCT order_id) AS distinct_orders,
    SUM(CASE WHEN UPPER(LTRIM(RTRIM(status))) = 'COMPLETED'
             THEN 1 ELSE 0 END) AS completed_orders,
    SUM(CASE WHEN UPPER(LTRIM(RTRIM(status))) = 'COMPLETED'
             THEN gross_amount - discount_amount - refund_amount
             ELSE 0 END) AS net_sales
FROM dbo.Orders
WHERE order_date >= '20250101'
  AND order_date <  '20250401';
~~~

Kết quả mong đợi: source_rows = 8, distinct_orders = 8, completed_orders = 6, net_sales = 4.200.000 VND.

### 6.2. Kiểm tra khóa trùng

~~~sql
SELECT order_id, COUNT(*) AS row_count
FROM dbo.Orders
GROUP BY order_id
HAVING COUNT(*) > 1;
~~~

Kết quả mong đợi là không có dòng nào. Nếu có Order ID trùng, cần xác định bảng có đúng độ hạt một dòng/đơn hay thực tế là bảng lịch sử/chi tiết trước khi dùng COUNT(*) làm số đơn.

### 6.3. Kiểm tra NULL ở số tiền

~~~sql
SELECT
    COUNT(*) AS invalid_amount_rows
FROM dbo.Orders
WHERE gross_amount IS NULL
   OR discount_amount IS NULL
   OR refund_amount IS NULL;
~~~

Trong ví dụ, kết quả mong đợi là 0. Nếu có NULL, báo cáo kiểm định phải nêu số dòng lỗi và quyết định xử lý theo hợp đồng KPI; không tự động COALESCE thành 0 nếu chưa được thống nhất.

### 6.4. Vì sao dùng khoảng ngày nửa mở?

Điều kiện:

~~~sql
order_date >= '20250101'
AND order_date < '20250401'
~~~

bao gồm toàn bộ ngày 31/03 khi order_date là DateTime, bất kể có giờ, phút hoặc giây. Dùng điều kiện nhỏ hơn hoặc bằng mốc đầu ngày 31/03 có thể bỏ sót giao dịch sau 00:00 ngày 31/03 nếu cột chứa thời gian.

## 7. Triển khai cùng KPI trong công cụ BI

### 7.1. Power BI với DAX

Trong Power Query, chuẩn hóa tên cột thành OrderID, OrderDate, GrossAmount, DiscountAmount và RefundAmount; tạo Status_Normalized bằng cách Trim và Uppercase để mọi nguồn có trạng thái thống nhất. Tạo quan hệ một-nhiều đang hoạt động từ bảng Date tới Orders theo OrderDate; dùng trường ngày trong bảng Date để lọc báo cáo.

Measure:

~~~dax
Net Sales :=
CALCULATE(
    SUMX(
        Orders,
        Orders[GrossAmount]
            - Orders[DiscountAmount]
            - Orders[RefundAmount]
    ),
    KEEPFILTERS(
        Orders[Status_Normalized] = "COMPLETED"
    )
)
~~~

Measure đếm đơn:

~~~dax
Completed Orders :=
CALCULATE(
    DISTINCTCOUNT(Orders[OrderID]),
    KEEPFILTERS(
        Orders[Status_Normalized] = "COMPLETED"
    )
)
~~~

Đưa Date[MonthStart] vào trục và Net Sales vào Values. Kết quả theo tháng phải bằng SQL và Excel. Kiểm tra relationship Date → Orders đang dùng Order Date, không vô tình dùng Ship Date hoặc Created Date.

### 7.2. Tableau calculated field

Tạo calculated field Net Sales:

~~~tableau
SUM(
    IF UPPER(TRIM([Status])) = "COMPLETED" THEN
        [Gross Amount (VND)] - [Discount (VND)] - [Refund (VND)]
    ELSE
        0
    END
)
~~~

Đặt MONTH(Order Date) trên Columns và Net Sales trên Rows. Các field trong biểu thức phải trỏ đúng ba cột tiền có đơn vị VND trong bảng nguồn. Đối chiếu từng tháng với bảng baseline. Nếu workbook có join sang bảng chi tiết sản phẩm, kiểm tra fanout trước khi so tổng doanh thu đơn hàng.

### 7.3. Looker measure

Trong LookML, measure cần áp dụng cùng điều kiện và cùng công thức:

~~~lookml
measure: net_sales {
  type: sum
  sql:
    CASE
      WHEN UPPER(TRIM(${status})) = 'COMPLETED'
      THEN ${gross_amount} - ${discount_amount} - ${refund_amount}
      ELSE 0
    END ;;
  value_format_name: decimal_0
}
~~~

Các field status, gross_amount, discount_amount và refund_amount phải trỏ đúng cột ở view nguồn. Nếu Explore nối thêm bảng làm tăng số dòng, xác minh primary key, relationship và symmetric aggregates trước khi tin kết quả.

### 7.4. So sánh cùng một phép tính, không so cách hiển thị

Các công cụ có thể hiển thị dấu phân cách hàng nghìn, ký hiệu tiền tệ hoặc số chữ số thập phân khác nhau. Hãy so giá trị số chưa định dạng, cùng đơn vị và cùng độ chính xác. Không coi 4.200.000, 4,200,000 và 4.2M là khác nhau nếu chúng đại diện cùng giá trị VND.

## 8. Bảng đối chiếu kết quả giữa các công cụ

Sau khi triển khai, ghi kết quả theo từng kỳ:

| Kỳ | Excel | SQL | Power BI/Tableau/Looker | Kết quả mong đợi |
|---|---:|---:|---:|---:|
| 01/2025 | 1.350.000 | 1.350.000 | 1.350.000 | 1.350.000 |
| 02/2025 | 1.750.000 | 1.750.000 | 1.750.000 | 1.750.000 |
| 03/2025 | 1.100.000 | 1.100.000 | 1.100.000 | 1.100.000 |
| **Tổng** | **4.200.000** | **4.200.000** | **4.200.000** | **4.200.000** |

Ngoài doanh thu, đối chiếu cả số đơn:

| Kỳ | Số dòng nguồn | Số đơn Completed | COUNT DISTINCT Completed |
|---|---:|---:|---:|
| 01/2025 | 3 | 2 | 2 |
| 02/2025 | 4 | 3 | 3 |
| 03/2025 | 1 | 1 | 1 |
| **Tổng** | **8** | **6** | **6** |

Nếu doanh thu khớp nhưng số đơn không khớp, có thể một đơn bị lặp hoặc một đơn có doanh thu bằng 0 bị bỏ sót. Nếu số đơn khớp nhưng doanh thu lệch, kiểm tra công thức tiền, chiết khấu, hoàn tiền, NULL và đơn vị.

## 9. Kiểm tra cùng snapshot, thời gian và phạm vi

### 9.1. Chốt snapshot

Excel có thể lấy file xuất lúc 09:00, SQL truy vấn nguồn lúc 09:15 và dashboard dùng extract refresh lúc 08:30. Ba kết quả không thể được coi là cùng snapshot nếu nguồn tiếp tục nhận giao dịch.

Biên bản đối chiếu cần ghi:

- Thời điểm xuất file Excel.
- Thời điểm chạy SQL.
- Thời điểm refresh extract hoặc dataset BI.
- Watermark ETL/ELT.
- Thời điểm dữ liệu nguồn được chốt.

Ưu tiên dùng cùng một bản snapshot hoặc cùng watermark cho cả ba công cụ.

### 9.2. Kiểm tra ngày và múi giờ

Các lỗi thường gặp:

- Excel hiểu 03/04/2025 là ngày 3 tháng 4, trong khi nguồn hiểu là ngày 4 tháng 3.
- SQL dùng khoảng ngày không bao gồm hết ngày cuối nếu cột là DateTime.
- Dashboard lọc theo Ship Date trong khi SQL lọc Order Date.
- Timestamp UTC bị chuyển sang giờ Việt Nam ở một công cụ nhưng không chuyển ở công cụ khác.

Ghi rõ:

- Trường ngày dùng cho KPI.
- Kiểu dữ liệu Date hay DateTime.
- Múi giờ nguồn và múi giờ báo cáo.
- Quy tắc chuyển đổi trước khi phân nhóm ngày.
- Khoảng lọc dùng ngày bắt đầu bao gồm và ngày kết thúc loại trừ.

### 9.3. Kiểm tra phạm vi dữ liệu

So sánh các điều kiện:

- Status nào được tính?
- Có loại đơn test, đơn nội bộ hoặc đơn bị xóa không?
- Có lọc chi nhánh, kênh hoặc khách hàng không?
- Có giới hạn theo quyền người dùng (row-level security) không?
- Có filter ở page/report, slicer, dashboard hoặc SQL WHERE không?

Một người dùng BI bị giới hạn vùng có thể thấy tổng nhỏ hơn SQL toàn công ty. Đây không nhất thiết là lỗi; phải so trong cùng phạm vi quyền hoặc dùng tài khoản kiểm định được phê duyệt.

## 10. Kiểm tra độ hạt, join và nguy cơ nhân dòng

Nếu SQL tổng trực tiếp từ Orders nhưng BI nối Orders với Order Items, mỗi đơn có nhiều dòng sản phẩm có thể làm lặp order amount.

Ví dụ O001 có hai dòng item. Sau join, order amount 1.000.000 xuất hiện hai lần nếu tính trên dữ liệu join thô. Tổng doanh thu có thể bị tăng dù điều kiện Status và phép trừ chiết khấu đều đúng.

Kiểm tra:

1. Một dòng ở bảng nguồn đại diện cho đơn hàng hay dòng sản phẩm?
2. Order ID có duy nhất trong bảng Orders không?
3. Join có tạo nhiều dòng cho cùng Order ID không?
4. Measure doanh thu được tính ở độ hạt đơn hàng hay item?
5. Công cụ BI có xử lý distinct/symmetric aggregation đúng theo model không?

Không dùng SUM(DISTINCT order_total) như cách sửa chung. Hai đơn khác nhau có thể có cùng giá trị order_total; DISTINCT trên số tiền sẽ làm mất một đơn hợp lệ. Hãy sửa độ hạt hoặc mô hình measure.

## 11. Phân loại và xử lý sai lệch

### 11.1. Sai lệch do định nghĩa

Ví dụ SQL tính Gross Amount, còn Excel tính Net Sales. Chênh lệch tổng 600.000 VND trong dữ liệu mẫu chính là:

\[
410.000\ \text{Discount} + 190.000\ \text{Refund}
= 600.000\ \text{VND}
\]

Đây không phải lỗi phép cộng; hai công cụ đang tính hai KPI khác nhau.

### 11.2. Sai lệch do phạm vi lọc

Nếu SQL chỉ lấy Completed nhưng BI lấy cả Pending, kết quả BI sẽ cộng thêm giao dịch O006. Nếu Excel lọc tháng 1 nhưng SQL lấy cả quý, tổng cũng khác.

Đối chiếu điều kiện WHERE, SUMIFS, DAX filter context, Tableau filter và Looker filter trước khi kiểm tra công thức.

### 11.3. Sai lệch do NULL hoặc kiểu dữ liệu

- Excel có thể coi ô trống trong phép tính khác với SQL NULL.
- SQL SUM bỏ qua biểu thức NULL; nếu một thành phần phép trừ là NULL, cả biểu thức có thể thành NULL.
- Power Query có thể đổi kiểu text thành number và tạo Error.
- Dữ liệu số dạng text có dấu phân cách khác locale có thể bị parse sai.

Tạo kiểm tra riêng cho giá trị thiếu, không dùng phép thay thế NULL để che lỗi.

### 11.4. Sai lệch do làm tròn

Nếu làm tròn từng đơn rồi cộng, kết quả có thể khác với cộng số chính xác rồi làm tròn một lần. Hợp đồng KPI phải nêu rõ:

- Độ chính xác ở cấp giao dịch.
- Quy tắc làm tròn.
- Làm tròn ở cấp dòng, cấp kỳ hay chỉ khi hiển thị.

### 11.5. Sai lệch do refresh hoặc dữ liệu đến trễ

Một đơn có thể được nạp vào warehouse sau khi extract đã refresh. Một bản ghi cũ có thể được cập nhật hoặc hoàn tiền sau ngày phát sinh. Hãy đối chiếu watermark, thời điểm refresh và chính sách cập nhật lịch sử trước khi kết luận.

### 11.6. Bảng chẩn đoán nhanh

| Hiện tượng | Kiểm tra đầu tiên |
|---|---|
| SQL cao hơn Excel đúng bằng tổng Discount + Refund | SQL có thể đang tính Gross Amount |
| BI cao hơn SQL theo bội số | Join fanout hoặc measure sai độ hạt |
| Số đơn khớp nhưng doanh thu lệch | Công thức tiền, NULL, refund, currency hoặc rounding |
| Doanh thu khớp nhưng số đơn lệch | Trùng Order ID, DISTINCT hoặc đơn doanh thu bằng 0 |
| Chỉ lệch ở ngày cuối kỳ | DateTime boundary, timezone hoặc snapshot |
| Chỉ một nhóm người dùng bị lệch | Row-level security hoặc filter theo quyền |
| Extract thấp hơn nguồn | Refresh cũ, incremental bỏ sót hoặc extract filter |
| Excel khác SQL dù công thức giống | Text/number, date parsing, hidden rows hoặc Table range |

## 12. Thiết lập ngưỡng và biên bản đối soát

### 12.1. Ngưỡng chấp nhận

Không đặt ngưỡng tùy ý chỉ để làm cho báo cáo pass. Ví dụ:

- Số đơn và số khóa duy nhất: phải khớp chính xác.
- Tổng tiền VND ở cấp nguyên đồng: phải khớp chính xác nếu không có quy tắc làm tròn khác.
- Số liệu tỷ lệ: có thể dùng tolerance đã được Business Owner phê duyệt, ví dụ sai số tối đa 0,01 điểm phần trăm.
- Dữ liệu snapshot khác thời điểm: không đánh dấu pass; cần chốt lại snapshot trước.

Ngưỡng phải gắn với loại chỉ số và được phê duyệt trước khi chạy kiểm định.

Có thể ghi hai phép đo chênh lệch:

\[
\text{Variance} = \text{Value}_{BI} - \text{Value}_{Baseline}
\]

\[
\text{Variance \%} =
\frac{\text{Value}_{BI} - \text{Value}_{Baseline}}
{\text{Value}_{Baseline}} \times 100\%
\]

Nếu baseline bằng 0, không tính phần trăm bằng phép chia; ghi N/A và đánh giá theo ngưỡng tuyệt đối đã phê duyệt.

### 12.2. Mẫu biên bản

| Trường | Giá trị cần ghi |
|---|---|
| KPI | Tên và phiên bản định nghĩa |
| Kỳ báo cáo | Từ ngày, đến ngày và timezone |
| Snapshot | Watermark/as-of timestamp |
| Nguồn | Tên bảng, file hoặc dataset |
| Độ hạt | Một dòng/đơn, một dòng/item hoặc độ hạt khác |
| Excel | File, sheet, công thức và kết quả |
| SQL | Query/version, thời điểm chạy và kết quả |
| BI | Model, measure, filter, user/role và kết quả |
| Chênh lệch | Giá trị tuyệt đối và tỷ lệ |
| Nguyên nhân | Định nghĩa, filter, dữ liệu, join, refresh hoặc rounding |
| Xử lý | Thay đổi và người phụ trách |
| Kết luận | Pass, Fail hoặc Pending |
| Phê duyệt | Business Owner và BI Owner |

### 12.3. Quy trình đối soát

1. Chốt định nghĩa KPI và phạm vi.
2. Chốt snapshot/watermark.
3. Kiểm tra khóa, độ hạt và chất lượng dữ liệu nguồn.
4. Tính baseline bằng SQL hoặc nguồn được chỉ định.
5. Tính cùng KPI bằng Excel.
6. Tính cùng KPI bằng measure BI.
7. So sánh tổng, số lượng và breakdown theo kỳ/chiều.
8. Phân loại sai lệch và truy tới bản ghi cụ thể.
9. Sửa định nghĩa hoặc triển khai tại đúng lớp.
10. Chạy lại toàn bộ phép kiểm tra và lưu bằng chứng.
11. Business Owner phê duyệt trước khi phát hành.

## 13. Bài thực hành có đáp án

Một nhóm BI nhận được ba kết quả cho cùng kỳ 01/01/2025 đến 31/03/2025:

| Công cụ | Kết quả |
|---|---:|
| Excel | 4.200.000 VND |
| SQL | 4.800.000 VND |
| Power BI | 3.100.000 VND |

Định nghĩa KPI đã thống nhất là doanh thu thuần của đơn Completed:

\[
\text{Net Sales} = \text{Gross Amount} - \text{Discount} - \text{Refund}
\]

Dữ liệu mẫu ở phần 2 là cùng snapshot và có một dòng cho mỗi Order ID. Khi kiểm tra:

- SQL đang cộng Gross Amount của đơn Completed nhưng chưa trừ Discount và Refund.
- Power BI có relationship tới bảng Date theo Ship Date, trong khi KPI yêu cầu Order Date; O008 có Order Date trong tháng 3 nhưng Ship Date ở tháng 4 nên bị loại khỏi khoảng báo cáo.
- Các đơn Completed còn lại có Ship Date trong quý 1/2025; chỉ O008 bị loại bởi quan hệ ngày sai trong tình huống này.
- Excel đã dùng công thức Net Sales theo hợp đồng KPI.

### Yêu cầu

1. Vì sao SQL cho kết quả 4.800.000 VND?
2. Tính tổng Discount và Refund của các đơn Completed.
3. Vì sao Power BI thấp hơn Excel 1.100.000 VND?
4. Cần sửa điều gì trong SQL và mô hình Power BI?
5. Kết quả theo tháng phải là bao nhiêu?
6. Nêu bốn kiểm tra phải chạy trước khi phê duyệt lại dashboard.

### Đáp án tự đối chiếu

**1. SQL:** SQL cộng Gross Amount của sáu đơn Completed nên trả 4.800.000 VND, chưa trừ điều chỉnh.

**2. Điều chỉnh:**

- Discount = 100.000 + 0 + 80.000 + 70.000 + 60.000 + 100.000 = **410.000 VND**.
- Refund = 0 + 50.000 + 0 + 100.000 + 40.000 + 0 = **190.000 VND**.

**3. Power BI:** O008 có Order Date 02/03/2025 và Net Sales 1.100.000 VND nhưng bị loại vì measure đang lọc qua Ship Date ở tháng 4. Kết quả 3.100.000 thấp hơn 4.200.000 đúng **1.100.000 VND**.

**4. Sửa:** SQL phải trừ Discount và Refund. Power BI phải dùng relationship/filter theo Order Date. Sau khi sửa, chạy lại cùng snapshot và cùng phạm vi.

**5. Baseline đúng theo dữ liệu mẫu:**

| Kỳ | Net Sales |
|---|---:|
| 01/2025 | 1.350.000 VND |
| 02/2025 | 1.750.000 VND |
| 03/2025 | 1.100.000 VND |
| **Tổng** | **4.200.000 VND** |

**6. Kiểm tra:** COUNTD(Order ID), khóa trùng/NULL, status filter, Order Date và timezone, tổng Gross/Discount/Refund, relationship fanout, snapshot/watermark và số liệu theo tháng.

## 14. Checklist trước khi công bố số liệu

- [ ] Có hợp đồng KPI với tên, mục đích, công thức và chủ sở hữu.
- [ ] Đã xác định độ hạt và khóa giao dịch.
- [ ] Định nghĩa trạng thái được tính đã thống nhất.
- [ ] Công thức Excel, SQL và BI dùng cùng điều kiện.
- [ ] Trường ngày và timezone giống nhau.
- [ ] Khoảng ngày có biên đầu/cuối rõ ràng.
- [ ] Cùng đơn vị tiền tệ và quy tắc quy đổi.
- [ ] NULL và dữ liệu thiếu được kiểm tra riêng.
- [ ] Đã kiểm tra khóa trùng và số dòng.
- [ ] Đã kiểm tra join, relationship và nguy cơ fanout.
- [ ] Cùng snapshot hoặc watermark dữ liệu.
- [ ] Đã đối chiếu tổng toàn kỳ và từng kỳ.
- [ ] Đã đối chiếu số đơn và khóa duy nhất.
- [ ] Đã kiểm tra Gross, Discount, Refund và Net Sales.
- [ ] Đã kiểm tra rounding và precision.
- [ ] Sai lệch có nguyên nhân và bằng chứng truy tới bản ghi.
- [ ] Ngưỡng chấp nhận được phê duyệt trước.
- [ ] Business Owner và BI Owner đã xác nhận kết quả.

**Kết luận:** Excel, SQL và công cụ BI chỉ cho kết quả tương đương khi cùng thực hiện một hợp đồng KPI trên cùng tập dữ liệu. Hãy chuẩn hóa định nghĩa, độ hạt, trạng thái, ngày, tiền tệ và snapshot trước khi so sánh. Khi có chênh lệch, phân loại theo định nghĩa, phạm vi lọc, chất lượng dữ liệu, join, thời gian hoặc làm tròn; truy nguyên đến giao dịch cụ thể rồi chạy lại toàn bộ phép kiểm tra trước khi phát hành báo cáo.
