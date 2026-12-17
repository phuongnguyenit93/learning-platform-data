# So sánh hiệu năng trước và sau khi giảm độ chi tiết của bảng dữ kiện

Một bảng dữ kiện ở cấp giao dịch có thể chứa hàng triệu dòng. Khi báo cáo chủ yếu tổng hợp doanh thu theo ngày, khu vực và nhóm sản phẩm, mỗi lần người dùng mở biểu đồ có thể khiến Power BI phải xử lý nhiều dòng hơn mức cần thiết. Tạo một bảng dữ kiện tổng hợp ở grain phù hợp có thể giảm số dòng phải xử lý, giảm dung lượng mô hình và cải thiện thời gian phản hồi.

Tuy nhiên, giảm độ chi tiết cũng làm mất thông tin. Bảng tổng hợp theo ngày không thể trả lời câu hỏi về một đơn hàng cụ thể hoặc thời điểm giao dịch trong ngày. Vì vậy cần xác định grain của báo cáo, chọn measure có thể tổng hợp an toàn, rồi đo hiệu năng trước và sau trên cùng một kịch bản.

Bài học thuộc chương **Hiệu năng Power BI** của mô-đun **BUSINESS_INTELLIGENCE**. Nội dung hướng dẫn thiết kế fact tổng hợp, bảo toàn kết quả nghiệp vụ, cấu hình mô hình và so sánh hiệu năng bằng các phép đo có thể lặp lại.

Sau khi hoàn thành, người học có thể:

1. Giải thích grain của bảng dữ kiện chi tiết và bảng dữ kiện tổng hợp.
2. Chọn các dimension cần giữ trong bảng tổng hợp theo câu hỏi báo cáo.
3. Xác định measure cộng gộp được và measure không thể cộng trực tiếp.
4. Tạo bảng tổng hợp bằng SQL hoặc Power Query.
5. Thiết kế mô hình Power BI cho báo cáo tổng hợp và nhu cầu drill-through.
6. Cấu hình aggregation table để truy vấn có thể dùng dữ liệu tổng hợp.
7. Đo thời gian truy vấn, thời gian hiển thị visual và dung lượng mô hình trước/sau.
8. Đối chiếu tính đúng đắn của số liệu và quyết định có nên giảm grain hay không.

## 1. Grain là gì và vì sao ảnh hưởng đến hiệu năng?

### 1.1. Grain của fact chi tiết

Grain là ý nghĩa của một dòng trong bảng dữ kiện. Ví dụ, FactSales có grain **một dòng cho mỗi dòng hàng trong đơn bán**. Một đơn hàng có ba sản phẩm sẽ tạo ba dòng fact, dù chỉ có một mã đơn hàng.

Fact ở grain thấp (chi tiết) lưu nhiều thông tin hơn:

- Mã đơn hàng và mã dòng hàng.
- Thời điểm giao dịch.
- Sản phẩm cụ thể.
- Số lượng, đơn giá, chiết khấu và doanh thu từng dòng.
- Khách hàng, nhân viên bán hàng hoặc cửa hàng nếu nghiệp vụ cần.

Grain càng chi tiết, số dòng và số giá trị phân biệt có thể càng lớn. Các cột có cardinality cao như TransactionID, OrderLineID hoặc timestamp thường làm mô hình tốn bộ nhớ hơn những cột phân loại ít giá trị.

### 1.2. Grain của fact tổng hợp

Nếu phần lớn báo cáo chỉ xem doanh thu theo ngày, khu vực và nhóm sản phẩm, có thể tạo FactSalesDailyAgg với grain:

**Một dòng cho mỗi tổ hợp Date × Region × ProductGroup.**

Bảng này lưu tổng doanh thu, tổng số lượng và số dòng giao dịch của tổ hợp đó. Nó không còn giữ mã đơn hàng hoặc từng dòng bán hàng.

| Bảng | Grain | Một dòng đại diện cho |
|---|---|---|
| FactSales | Dòng hàng bán | Một dòng sản phẩm trong một giao dịch |
| FactSalesDailyAgg | Ngày × Khu vực × Nhóm sản phẩm | Tổng hợp các dòng hàng trong một tổ hợp |
| FactSalesMonthlyAgg | Tháng × Khu vực × Nhóm sản phẩm | Tổng hợp cả tháng trong một tổ hợp |

Bảng tổng hợp có grain cao hơn (ít chi tiết hơn), vì nhiều dòng chi tiết được gộp thành một dòng.

### 1.3. Tại sao ít dòng hơn có thể nhanh hơn?

Khi truy vấn yêu cầu tổng doanh thu theo tháng và khu vực, fact chi tiết phải đọc hoặc xử lý nhiều dòng để cộng gộp. Fact tổng hợp đã lưu sẵn kết quả ở cấp ngày/khu vực/nhóm sản phẩm, nên truy vấn có thể xử lý ít dòng hơn.

Lợi ích có thể gồm:

- Ít dòng fact hơn trong mô hình Import.
- Giảm dung lượng lưu trữ và bộ nhớ VertiPaq.
- Ít dữ liệu phải quét khi tính KPI tổng hợp.
- Visual và slicer phản hồi nhanh hơn trong các truy vấn phù hợp.
- Refresh bảng tổng hợp có thể nhẹ hơn nếu được xây dựng ở nguồn dữ liệu.

Không thể kết luận chỉ từ số dòng. Tốc độ thực tế còn phụ thuộc cardinality, số cột, kiểu dữ liệu, quan hệ, DAX, chế độ Import/DirectQuery, cache và thiết kế visual. Phải đo cùng một truy vấn trước và sau.

## 2. Xác định phạm vi phân tích trước khi gộp dữ liệu

### 2.1. Câu hỏi báo cáo cần trả lời

Giả sử dashboard bán hàng thường xuyên cần:

- Doanh thu theo ngày, tháng và năm.
- Doanh thu theo khu vực.
- Doanh thu theo nhóm sản phẩm.
- Số lượng bán theo khu vực và nhóm sản phẩm.
- So sánh doanh thu giữa các tháng.
- Tỷ trọng nhóm sản phẩm trên tổng doanh thu.

Những câu hỏi này có thể được trả lời từ fact tổng hợp theo ngày × khu vực × nhóm sản phẩm.

Nhưng nếu người dùng cần xem từng đơn hàng, phân tích khách hàng cụ thể, thời gian giao dịch theo giờ/phút, chiết khấu từng dòng hoặc truy vết một giao dịch hoàn/đổi cụ thể thì grain ngày × khu vực × nhóm sản phẩm không đủ. Cần giữ fact chi tiết hoặc một bảng chi tiết riêng cho drill-through.

### 2.2. Chọn dimension cần giữ

Không gộp dữ liệu trước khi lập danh sách các chiều phân tích bắt buộc. Nếu người dùng cần lọc theo Channel, Store hoặc Salesperson, các khóa này có thể phải được giữ trong grain tổng hợp.

| Dimension | Có cần giữ trong grain? | Lý do |
|---|---|---|
| Date | Có | Phân tích ngày, tháng, năm |
| Region | Có | So sánh khu vực |
| ProductGroup | Có | So sánh nhóm sản phẩm |
| Channel | Tùy yêu cầu | Chỉ giữ nếu báo cáo phân tích kênh |
| Customer | Thường không | Giữ lại sẽ làm grain gần với giao dịch, ít giảm dòng |
| TransactionID | Không | Mỗi giao dịch làm tăng số tổ hợp, không phù hợp fact tổng hợp |

Mỗi dimension được thêm vào grain có thể làm số tổ hợp tăng đáng kể. Chỉ giữ chiều thực sự cần cho các báo cáo mục tiêu.

### 2.3. Chọn mức thời gian

- **Theo ngày:** giữ được xu hướng ngày và có thể cộng lên tháng/quý/năm.
- **Theo tháng:** phù hợp báo cáo quản trị tháng, nhưng không thể khôi phục số liệu từng ngày.
- **Theo giờ:** cần khi phân tích giờ cao điểm, nhưng số tổ hợp nhiều hơn ngày.
- **Theo kỳ tài chính:** phù hợp doanh nghiệp dùng lịch 4-4-5 hoặc kỳ kế toán riêng.

Nếu báo cáo cần cả ngày và tháng, fact tổng hợp theo ngày thường có thể đáp ứng cả hai nhờ DimDate. Fact tổng hợp theo tháng không thể trả lời chính xác biểu đồ theo ngày.

## 3. Bộ dữ liệu thực hành

### 3.1. FactSales ở cấp dòng hàng

Dùng dữ liệu mẫu sau, đơn vị tiền VND:

| SaleLineID | OrderDate | Region | ProductGroup | Quantity | SalesAmount |
|---|---|---|---|---:|---:|
| L001 | 01/11/2026 | North | Electronics | 2 | 100.000 |
| L002 | 01/11/2026 | North | Electronics | 1 | 50.000 |
| L003 | 01/11/2026 | North | Furniture | 1 | 150.000 |
| L004 | 01/11/2026 | South | Electronics | 2 | 200.000 |
| L005 | 02/11/2026 | North | Electronics | 1 | 80.000 |
| L006 | 02/11/2026 | South | Furniture | 1 | 120.000 |

FactSales có **6 dòng**, tổng số lượng **8** và tổng doanh thu **700.000 VND**.

### 3.2. FactSalesDailyAgg sau khi gộp

Gộp theo Date, Region và ProductGroup:

| Date | Region | ProductGroup | LineCount | TotalQuantity | SalesAmount |
|---|---|---|---:|---:|---:|
| 01/11/2026 | North | Electronics | 2 | 3 | 150.000 |
| 01/11/2026 | North | Furniture | 1 | 1 | 150.000 |
| 01/11/2026 | South | Electronics | 1 | 2 | 200.000 |
| 02/11/2026 | North | Electronics | 1 | 1 | 80.000 |
| 02/11/2026 | South | Furniture | 1 | 1 | 120.000 |

FactSalesDailyAgg có **5 dòng**, tổng số lượng **8** và tổng doanh thu **700.000 VND**. Số dòng giảm từ 6 xuống 5; đây chỉ là ví dụ nhỏ để kiểm tra logic, không đại diện mức cải thiện hiệu năng trong hệ thống lớn.

### 3.3. Kịch bản quy mô lớn

Giả sử hệ thống có:

- 18.000.000 dòng FactSales ở cấp dòng hàng.
- 5 năm dữ liệu, xấp xỉ 1.825 ngày.
- 12 khu vực.
- 30 nhóm sản phẩm.

Số tổ hợp tối đa theo grain ngày × khu vực × nhóm sản phẩm là:

\[
1.825 \times 12 \times 30 = 657.000 \text{ dòng}
\]

Trong dữ liệu thực tế, một số tổ hợp có thể không phát sinh giao dịch nên số dòng có thể thấp hơn. Với giả định đủ các tổ hợp, số dòng giảm khoảng:

\[
18.000.000 / 657.000 \approx 27,4 \text{ lần}
\]

Đây là phép ước tính theo grain, không phải cam kết giảm dung lượng hoặc thời gian truy vấn đúng 27,4 lần. Kết quả còn phụ thuộc số cột giữ lại, cardinality và cách mô hình lưu dữ liệu.

### 3.4. Tổng kiểm soát cần bảo toàn

| Chỉ tiêu | FactSales | FactSalesDailyAgg |
|---|---:|---:|
| Số dòng | 6 | 5 |
| Tổng Quantity | **8** | **8** |
| Tổng SalesAmount | **700.000** | **700.000** |
| North Sales | **380.000** | **380.000** |
| South Sales | **320.000** | **320.000** |
| Electronics Sales | **430.000** | **430.000** |
| Furniture Sales | **270.000** | **270.000** |

Các tổng phải khớp khi cùng phạm vi ngày, trạng thái và quy tắc nghiệp vụ. Nếu doanh thu sau khi gộp khác trước khi gộp, chưa được dùng bảng tổng hợp cho báo cáo.

## 4. Xác định measure nào có thể tổng hợp an toàn

### 4.1. Measure cộng gộp được (additive)

Các measure có thể cộng qua những chiều phù hợp:

- Tổng doanh thu.
- Tổng số lượng.
- Tổng chi phí nếu chi phí đã được phân bổ đúng grain.
- Số dòng giao dịch nếu mỗi dòng tổng hợp lưu số dòng nguồn.

~~~dax
Sales Detail =
SUM ( FactSales[SalesAmount] )
~~~

~~~dax
Sales Aggregate =
SUM ( FactSalesDailyAgg[SalesAmount] )
~~~

~~~dax
Quantity Aggregate =
SUM ( FactSalesDailyAgg[TotalQuantity] )
~~~

Cùng một filter context hợp lệ, Sales Detail và Sales Aggregate phải cho kết quả bằng nhau.

### 4.2. Measure không cộng trực tiếp được

Một số chỉ số không thể lấy tổng của các kết quả đã tính ở từng nhóm:

- **Average Price:** không cộng giá trung bình từng ngày; phải tính tổng doanh thu chia tổng số lượng.
- **Distinct Customers:** không cộng số khách hàng duy nhất từng ngày vì một khách có thể xuất hiện nhiều ngày.
- **Conversion Rate:** không cộng tỷ lệ chuyển đổi từng chiến dịch; phải cộng tử số và mẫu số rồi chia.
- **Inventory Balance:** số dư tồn kho là semi-additive; không cộng số dư cuối ngày qua các ngày.
- **Median:** không thể tính median toàn kỳ bằng cách lấy trung bình median của từng nhóm.

Ví dụ giá bán bình quân:

~~~dax
Average Selling Price =
DIVIDE (
    SUM ( FactSalesDailyAgg[SalesAmount] ),
    SUM ( FactSalesDailyAgg[TotalQuantity] )
)
~~~

Không tạo cột AveragePrice trong fact tổng hợp rồi SUM cột đó. Nếu cần lưu sẵn, phải lưu cả tổng doanh thu và tổng số lượng để tính lại tỷ lệ có trọng số.

### 4.3. Số lượng khách hàng duy nhất

Nếu cần distinct customer count, có thể phải giữ CustomerKey trong fact tổng hợp hoặc tính measure từ fact chi tiết. Không thể cộng CustomerCount của các ngày để ra số khách hàng duy nhất cả tháng vì một khách hàng mua nhiều ngày sẽ bị đếm lặp.

| Ngày | Khách hàng duy nhất |
|---|---:|
| 01/11 | 10 |
| 02/11 | 12 |
| 03/11 | 9 |
| Tổng số theo ngày | 31 |

Số khách hàng duy nhất của cả ba ngày có thể chỉ là 18 nếu có nhiều khách quay lại. Tổng 31 không phải distinct count của cả kỳ.

### 4.4. Quy tắc nghiệp vụ trước khi gộp

Trước khi tạo bảng tổng hợp, cần xác nhận:

- Doanh thu là trước hay sau chiết khấu/thuế?
- Đơn hủy và hàng hoàn được loại hay ghi số âm?
- Ngày giao dịch dùng timezone nào?
- Giao dịch qua nửa đêm thuộc ngày nghiệp vụ nào?
- Tiền đa tiền tệ được quy đổi theo tỷ giá nào?
- Dòng trùng hoặc dữ liệu đến muộn được xử lý ra sao?
- Chi phí phân bổ có thể cộng giữa các dimension hay không?

Gộp dữ liệu chỉ bảo toàn logic đã được định nghĩa. Nếu nguồn có quy tắc khác nhau theo vùng hoặc loại giao dịch, cần xử lý trước khi Group By.

## 5. Tạo bảng tổng hợp bằng SQL hoặc Power Query

### 5.1. Tạo bảng tổng hợp bằng SQL

Ví dụ SQL tạo fact tổng hợp theo ngày, khu vực và nhóm sản phẩm:

~~~sql
SELECT
    CAST(OrderDate AS date) AS OrderDate,
    RegionKey,
    ProductGroupKey,
    COUNT_BIG(*) AS LineCount,
    SUM(Quantity) AS TotalQuantity,
    SUM(SalesAmount) AS SalesAmount
FROM dbo.FactSales
WHERE IsValid = 1
GROUP BY
    CAST(OrderDate AS date),
    RegionKey,
    ProductGroupKey;
~~~

Cần bảo đảm điều kiện IsValid = 1 đúng với định nghĩa doanh thu. Nếu giao dịch hoàn được ghi số âm và phải giảm doanh thu, không loại chúng chỉ vì loại giao dịch khác bán hàng. Hãy áp dụng quy tắc nghiệp vụ nhất quán ở cả fact chi tiết và fact tổng hợp.

Nếu bảng nguồn lưu OrderDate ở UTC nhưng báo cáo dùng ngày địa phương, hãy chuyển timezone trước khi lấy phần Date và Group By.

### 5.2. Tạo bảng tổng hợp bằng Power Query

Trong Power Query Editor:

1. Chọn truy vấn nguồn FactSales.
2. Giữ các cột cần dùng: OrderDate, RegionKey, ProductGroupKey, Quantity và SalesAmount.
3. Chuyển OrderDate về kiểu Date theo timezone nghiệp vụ.
4. Chọn **Group By**.
5. Chọn Advanced để nhóm theo OrderDate, RegionKey và ProductGroupKey.
6. Tạo các phép tổng hợp:
   - LineCount: Count Rows.
   - TotalQuantity: Sum Quantity.
   - SalesAmount: Sum SalesAmount.
7. Đặt tên truy vấn FactSalesDailyAgg.
8. Kiểm tra query folding nếu nguồn hỗ trợ.
9. Load bảng tổng hợp vào model và đối chiếu với fact chi tiết.

Khi Group By được đẩy về nguồn dữ liệu (query folding), database có thể thực hiện phép tổng hợp gần nơi lưu dữ liệu, giảm lượng dữ liệu truyền về Power BI. Nếu query folding bị ngắt, Power Query có thể phải tải nhiều dòng chi tiết về rồi mới gộp; cần kiểm tra bằng View Native Query hoặc chỉ báo folding phù hợp với connector.

### 5.3. Giữ khóa và kiểu dữ liệu

FactSalesDailyAgg nên lưu khóa số nguyên thay vì chuỗi mô tả dài nếu dimension đã có:

- DateKey hoặc OrderDate.
- RegionKey.
- ProductGroupKey.

Các dimension kết nối tới cả fact chi tiết và fact tổng hợp. Không cần lưu RegionName hoặc ProductGroupName lặp lại trong từng dòng fact nếu có thể dùng dimension.

Sử dụng kiểu dữ liệu phù hợp:

- Key: Whole Number.
- Date: Date hoặc DateKey.
- Quantity: Whole Number/Decimal tùy nghiệp vụ.
- SalesAmount: Fixed Decimal/Currency hoặc Decimal theo yêu cầu độ chính xác.

Tránh lưu timestamp, mã giao dịch hoặc cột mô tả cardinality cao trong bảng tổng hợp nếu không cần cho grain.

## 6. Thiết kế mô hình Power BI sau khi giảm grain

### 6.1. Phương án A — Chỉ dùng fact tổng hợp

Dùng khi báo cáo chỉ cần phân tích tổng hợp và không cần truy cập giao dịch chi tiết.

Mô hình:

- DimDate → FactSalesDailyAgg.
- DimRegion → FactSalesDailyAgg.
- DimProductGroup → FactSalesDailyAgg.

Measure:

~~~dax
Sales =
SUM ( FactSalesDailyAgg[SalesAmount] )
~~~

Ưu điểm:

- Mô hình nhỏ hơn vì không load fact chi tiết.
- Các visual tổng hợp truy vấn trực tiếp bảng ít dòng.
- Dễ quản trị nếu grain của báo cáo ổn định.

Hạn chế:

- Không thể drill-through tới SaleLineID hoặc đơn hàng.
- Không thể phân tích theo dimension đã loại khỏi grain.
- Không thể tính lại chính xác các chỉ số phi cộng gộp nếu không lưu đủ thành phần hoặc giữ nguồn chi tiết.

### 6.2. Phương án B — Giữ fact chi tiết và thêm aggregation table

Dùng khi báo cáo tổng hợp cần nhanh nhưng người dùng vẫn cần drill-through hoặc truy vấn chi tiết.

Mô hình có:

- FactSales: bảng chi tiết.
- FactSalesDailyAgg: bảng tổng hợp.
- DimDate, DimRegion, DimProductGroup: các dimension dùng chung và liên kết đúng tới cả hai fact.

Không tạo relationship trực tiếp giữa FactSalesDailyAgg và FactSales. Hai bảng fact cùng được lọc bởi các dimension dùng chung.

Có thể cấu hình **Manage aggregations** trong Power BI để ánh xạ cột của bảng tổng hợp với cột của bảng chi tiết. Khi truy vấn đáp ứng grain và phép tổng hợp đã khai báo, engine có thể dùng aggregation table; truy vấn cần chi tiết hơn có thể chuyển về fact chi tiết.

Ví dụ ánh xạ khái niệm:

| Cột FactSalesDailyAgg | Cột FactSales | Summarization |
|---|---|---|
| OrderDate | OrderDate | GroupBy |
| RegionKey | RegionKey | GroupBy |
| ProductGroupKey | ProductGroupKey | GroupBy |
| SalesAmount | SalesAmount | Sum |
| TotalQuantity | Quantity | Sum |
| LineCount | SaleLineID hoặc dòng fact | Count |

Tên cột và kiểu mapping cần phù hợp với mô hình thực tế. Khi cấu hình Manage aggregations, kiểm tra từng mapping và chạy truy vấn thực tế để xác nhận aggregation được dùng. Chỉ tạo bảng tổng hợp thôi chưa bảo đảm Power BI tự động chuyển truy vấn sang bảng đó.

### 6.3. Chọn phương án nào?

| Nhu cầu | Phương án phù hợp |
|---|---|
| Chỉ xem KPI tổng hợp | A — Chỉ dùng fact tổng hợp |
| Cần xem giao dịch sau khi chọn KPI | B — Fact chi tiết + aggregation |
| Cần báo cáo ngày/tháng, không cần khách hàng | A có thể phù hợp |
| Cần drill-through tới đơn hàng | B hoặc mô hình có nguồn chi tiết riêng |
| Cần distinct customer chính xác | Giữ fact chi tiết hoặc thiết kế aggregate hỗ trợ distinct count đúng cách |
| Nguồn lớn, detail ở DirectQuery | B với aggregation Import có thể phù hợp |

Nếu dùng phương án B và cả hai fact đều ở Import, mô hình vẫn chứa dữ liệu chi tiết nên dung lượng tổng không giảm nhiều như phương án A. Lợi ích chính là tăng tốc truy vấn tổng hợp. Muốn giảm dung lượng model đáng kể, có thể giữ detail ở DirectQuery hoặc loại các cột/dữ liệu chi tiết không cần thiết, nhưng cần đo cả độ trễ nguồn và trải nghiệm drill-through.

## 7. So sánh hiệu năng trước và sau

### 7.1. Chuẩn bị baseline

Trước khi thay đổi:

1. Lưu một bản PBIX baseline.
2. Ghi số dòng, số cột và grain của FactSales.
3. Ghi dung lượng model và kích thước file.
4. Chọn một trang báo cáo đại diện, ví dụ doanh thu theo tháng, Region và ProductGroup.
5. Ghi các slicer, filter và trạng thái tương tác.
6. Chạy đo nhiều lần và lưu kết quả.

Không thay đổi DAX, visual, filter hoặc dữ liệu giữa hai lần đo nếu mục tiêu là cô lập ảnh hưởng của grain. Nếu có thay đổi khác, ghi rõ chúng để không quy toàn bộ mức cải thiện cho bảng tổng hợp.

### 7.2. Dùng Performance Analyzer

Trong Power BI Desktop:

1. Mở **Optimize → Performance Analyzer** (vị trí có thể khác theo phiên bản).
2. Chọn Start recording.
3. Chọn Refresh visuals.
4. Thực hiện đúng các thao tác người dùng sẽ làm: mở trang, đổi slicer, chọn một nhóm.
5. Ghi lại thời gian từng visual.
6. Mở chi tiết để phân biệt DAX query, DirectQuery và Visual display nếu các thành phần này được hiển thị.
7. Export kết quả để lưu làm baseline.

Performance Analyzer giúp xác định visual nào chậm và phần thời gian nào đáng chú ý. Tổng thời gian hiển thị visual không đồng nghĩa hoàn toàn với thời gian thực thi DAX; còn có thời gian render, gửi truy vấn và xử lý giao diện.

### 7.3. Dùng DAX Studio và VertiPaq Analyzer

Nếu có DAX Studio:

- Kết nối tới model đang mở.
- Bật Server Timings để xem thời gian Storage Engine và Formula Engine.
- Dùng Query Plan để xem đường thực thi khi cần.
- Chạy cùng truy vấn với cùng filter context.
- Phân biệt lần chạy cache lạnh và cache ấm.

VertiPaq Analyzer giúp xem dung lượng theo bảng/cột, cardinality và dictionary size. Dùng nó để xác định bảng/cột nào chiếm nhiều bộ nhớ trước và sau thay đổi.

Không so sánh một lần chạy cold-cache với một lần warm-cache rồi kết luận mô hình mới nhanh hơn. Hãy đo nhiều lần trong điều kiện tương đương, báo cáo median và ghi rõ cách xử lý cache.

### 7.4. Chỉ số cần ghi lại

| Chỉ số | Trước | Sau | Ý nghĩa |
|---|---:|---:|---|
| Số dòng fact |  |  | Mức giảm số dòng |
| Dung lượng model |  |  | Bộ nhớ cần dùng |
| Kích thước PBIX |  |  | Kích thước file lưu |
| Median DAX query |  |  | Thời gian truy vấn |
| Median visual display |  |  | Thời gian hiển thị |
| Storage Engine time |  |  | Thời gian xử lý storage |
| Formula Engine time |  |  | Thời gian xử lý công thức |
| Refresh duration |  |  | Chi phí cập nhật dữ liệu |

Công thức:

\[
\text{Row Reduction \%}
=
\frac{\text{Rows Before} - \text{Rows After}}
{\text{Rows Before}} \times 100
\]

\[
\text{Query Improvement \%}
=
\frac{\text{Time Before} - \text{Time After}}
{\text{Time Before}} \times 100
\]

Ví dụ, nếu median query giảm từ 2,0 giây xuống 0,8 giây:

\[
(2,0 - 0,8) / 2,0 \times 100 = 60\%
\]

Đây là ví dụ tính toán, không phải kết quả benchmark đã đo của một mô hình cụ thể.

### 7.5. So sánh đúng điều kiện

- Dùng cùng thiết bị, phiên bản Power BI và cấu hình nguồn.
- Dùng cùng dataset và cùng khoảng ngày.
- Dùng cùng visual, slicer, filter và thao tác.
- Đo ít nhất vài lần sau khi loại bỏ lần chạy bất thường; báo median.
- Ghi rõ cache lạnh/ấm và không trộn hai loại.
- Đo cả thời gian refresh vì bảng tổng hợp có thể tăng chi phí ETL hoặc xử lý nguồn.
- Nếu dùng DirectQuery, ghi thêm thời gian phản hồi database và điều kiện mạng.
- Không so file PBIX nén với kích thước model trong bộ nhớ như thể chúng là cùng một chỉ số.

### 7.6. Đánh giá tổng thể

Một thay đổi được xem là có lợi khi:

- Truy vấn mục tiêu nhanh hơn trong điều kiện đo lặp lại.
- Dung lượng model giảm hoặc không tăng vượt mức chấp nhận.
- Refresh vẫn đáp ứng lịch vận hành.
- Số liệu sau gộp khớp với fact chi tiết.
- Các câu hỏi phân tích cần thiết vẫn được hỗ trợ.
- Drill-through và truy vấn chi tiết hoạt động đúng nếu nghiệp vụ yêu cầu.

Không chọn phương án chỉ vì số dòng giảm mạnh. Một bảng tổng hợp có thể nhỏ hơn nhưng không đáp ứng báo cáo hoặc làm sai các chỉ số phi cộng gộp.

## 8. Kiểm tra tính đúng đắn trước khi so hiệu năng

### 8.1. Đối chiếu tổng toàn bộ

Tính tổng doanh thu và số lượng từ hai fact trong cùng filter context:

~~~dax
Sales Detail =
SUM ( FactSales[SalesAmount] )
~~~

~~~dax
Sales Aggregate =
SUM ( FactSalesDailyAgg[SalesAmount] )
~~~

~~~dax
Sales Difference =
[Sales Detail] - [Sales Aggregate]
~~~

Sales Difference phải bằng 0 trong phạm vi dữ liệu đã gộp.

### 8.2. Đối chiếu theo từng dimension

Không chỉ so tổng toàn bộ. Cần kiểm tra:

- Theo ngày.
- Theo tháng.
- Theo khu vực.
- Theo nhóm sản phẩm.
- Theo tổ hợp ngày × khu vực.
- Theo tổ hợp khu vực × nhóm sản phẩm.

Hai bảng có thể có tổng toàn bộ giống nhau nhưng phân bổ sai giữa các nhóm do lỗi khóa hoặc timezone. Kiểm tra ở các chiều giúp phát hiện lỗi đó.

### 8.3. Đối chiếu số lượng và số dòng

~~~dax
Quantity Detail =
SUM ( FactSales[Quantity] )
~~~

~~~dax
Quantity Aggregate =
SUM ( FactSalesDailyAgg[TotalQuantity] )
~~~

~~~dax
Line Count Detail =
COUNTROWS ( FactSales )
~~~

~~~dax
Line Count Aggregate =
SUM ( FactSalesDailyAgg[LineCount] )
~~~

Các measure đối chiếu phải khớp nếu filter và định nghĩa dòng nguồn giống nhau. Nếu FactSales có dòng bị loại theo điều kiện IsValid, cả bảng tổng hợp và số dòng kiểm soát phải áp dụng cùng điều kiện.

### 8.4. Kiểm tra khóa và grain

- Tổ hợp Date × RegionKey × ProductGroupKey phải duy nhất trong FactSalesDailyAgg.
- Không có khóa dimension không hợp lệ hoặc bị mất khi gộp.
- Không có dòng trùng do join dimension trước Group By.
- Không gộp nhầm DateTime theo timestamp thay vì ngày nghiệp vụ.
- Không bỏ giao dịch hoàn/điều chỉnh theo quy tắc khác với fact chi tiết.

Nếu một tổ hợp xuất hiện hai lần trong bảng tổng hợp, measure SUM có thể vẫn cộng được nhưng số dòng và mapping aggregation có thể sai; cần kiểm tra tính duy nhất của grain.

## 9. Những lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Bảng tổng hợp nhanh nhưng tổng doanh thu lệch | Bộ lọc IsValid hoặc logic hoàn/đổi không giống nguồn | Dùng cùng quy tắc nghiệp vụ và đối chiếu theo dimension |
| Doanh thu khớp nhưng Average Price sai | Đã cộng giá trung bình từng nhóm | Lưu tổng Sales và Quantity rồi chia lại |
| Distinct Customer thấp hơn hoặc cao hơn | Đếm khách theo từng ngày rồi cộng | Tính distinct trên tập khách hàng phù hợp hoặc dùng fact chi tiết |
| Tồn kho cuối kỳ bị phóng đại | Cộng snapshot của nhiều ngày | Dùng snapshot cuối kỳ theo quy tắc semi-additive |
| Báo cáo không còn xem được đơn hàng | Đã bỏ fact chi tiết | Giữ detail hoặc thiết kế drill-through tới nguồn phù hợp |
| Số liệu theo ngày lệch một ngày | Chuyển timezone sau khi gộp hoặc không thống nhất timezone | Chuẩn hóa timezone trước khi tạo Date |
| Số dòng tổng hợp gần bằng fact chi tiết | Giữ TransactionID/CustomerKey hoặc dimension quá chi tiết | Xem lại grain và chỉ giữ chiều cần thiết |
| Model vẫn lớn dù có bảng tổng hợp | Fact chi tiết vẫn được load hoặc giữ nhiều cột cardinality cao | Cân nhắc phương án A, DirectQuery detail hoặc giảm cột |
| Truy vấn vẫn dùng fact chi tiết | Chưa cấu hình Manage aggregations hoặc mapping sai | Kiểm tra mapping và xác nhận bằng DAX Studio/Performance Analyzer |
| Visual nhanh nhưng refresh chậm hơn | Chi phí Group By/ETL tăng hoặc refresh hai bảng | Đo refresh duration và tối ưu ở nguồn |
| Kết quả benchmark không ổn định | So sánh cache lạnh/ấm hoặc môi trường khác nhau | Chuẩn hóa điều kiện, chạy lặp lại và dùng median |
| Một số slicer không lọc bảng tổng hợp | Thiếu dimension key hoặc relationship | Giữ khóa cần thiết và kiểm tra mô hình star schema |

## 10. Quy trình thực hiện một benchmark có thể lặp lại

1. Chọn trang báo cáo và truy vấn đại diện.
2. Lưu PBIX baseline, ghi grain, số dòng, dung lượng model và refresh duration.
3. Chạy Performance Analyzer và lưu kết quả.
4. Tạo FactSalesDailyAgg theo grain đã xác định.
5. Kiểm tra tổng Sales, Quantity, LineCount và phân bổ theo dimension.
6. Chọn phương án chỉ dùng aggregate hoặc dual fact + Manage aggregations.
7. Chạy lại đúng thao tác, cùng filter context và điều kiện cache.
8. Ghi median query/visual duration, dung lượng model và refresh duration.
9. Tính phần trăm giảm số dòng và cải thiện truy vấn.
10. Kiểm tra các báo cáo chi tiết, drill-through và measure phi cộng gộp.
11. Ghi rõ kết quả, giới hạn và quyết định giữ/thay đổi mô hình.

### Mẫu bảng benchmark

| Kịch bản | Rows | Model size | Median DAX query | Median visual display | Refresh duration |
|---|---:|---:|---:|---:|---:|
| Baseline — FactSales detail |  |  |  |  |  |
| After — FactSalesDailyAgg |  |  |  |  |  |
| Difference |  |  |  |  |  |
| Improvement % |  |  |  |  |  |

Ghi thêm ngày đo, phiên bản Power BI, thiết bị, chế độ Import/DirectQuery, trạng thái cache, visual và filter context. Không điền số liệu ước đoán vào báo cáo benchmark chính thức.

## 11. Checklist nghiệm thu

### 11.1. Grain và nghiệp vụ

- [ ] Grain của FactSales và FactSalesDailyAgg được mô tả rõ.
- [ ] Các dimension giữ lại đáp ứng câu hỏi báo cáo.
- [ ] Các measure phi cộng gộp đã được xử lý đúng.
- [ ] Quy tắc thuế, chiết khấu, hoàn hàng, timezone và dữ liệu lỗi nhất quán.
- [ ] Không giữ khóa chi tiết không cần thiết làm grain tổng hợp phình to.

### 11.2. Mô hình và hiệu năng

- [ ] Fact tổng hợp có grain duy nhất.
- [ ] Dimension kết nối đúng tới fact.
- [ ] Không tạo relationship fact-to-fact không cần thiết.
- [ ] Manage aggregations được cấu hình và xác minh nếu dùng dual fact.
- [ ] Đo cùng visual, filter, dữ liệu, thiết bị và điều kiện cache.
- [ ] Báo cáo median và ghi rõ phương pháp đo.
- [ ] Đo cả truy vấn, visual, dung lượng model và refresh duration.

### 11.3. Tính đúng và phạm vi sử dụng

- [ ] Tổng doanh thu, số lượng và số dòng khớp với fact chi tiết.
- [ ] Kết quả khớp theo ngày, tháng, khu vực và nhóm sản phẩm.
- [ ] Drill-through vẫn hoạt động nếu được yêu cầu.
- [ ] Distinct count, average, ratio và snapshot được kiểm tra riêng.
- [ ] Báo cáo nêu rõ những phân tích không còn hỗ trợ ở grain mới.

## 12. Bài tập thực hành

Dùng sáu dòng FactSales và năm dòng FactSalesDailyAgg trong mục 3. Kịch bản quy mô lớn ở mục 3.3 chỉ dùng để tính mức giảm dòng lý thuyết.

### Bài 1 — Xác định grain

1. Mô tả grain của FactSales.
2. Mô tả grain của FactSalesDailyAgg.
3. Vì sao fact tổng hợp có ít dòng hơn?
4. Nêu hai câu hỏi có thể trả lời từ fact tổng hợp và hai câu hỏi cần fact chi tiết.

### Bài 2 — Tạo bảng tổng hợp

Viết SQL Group By theo OrderDate, RegionKey và ProductGroupKey, tính LineCount, TotalQuantity và SalesAmount. Nêu điều kiện dữ liệu nào phải được xử lý trước khi gộp.

### Bài 3 — Đối chiếu số liệu

1. Tính tổng SalesAmount từ FactSales.
2. Tính tổng SalesAmount từ FactSalesDailyAgg.
3. Tính North, South, Electronics và Furniture ở cả hai bảng.
4. Nêu những kiểm tra bổ sung để phát hiện lỗi grain hoặc khóa.

### Bài 4 — Chọn measure phù hợp

Phân loại các measure sau thành additive, semi-additive hoặc non-additive:

- Total Sales.
- Total Quantity.
- Average Selling Price.
- Distinct Customers.
- End-of-day Inventory.
- Conversion Rate.

Giải thích cách lưu thành phần cần thiết để tính lại Average Selling Price và Conversion Rate.

### Bài 5 — Chọn kiến trúc

Một dashboard cần KPI tổng hợp nhanh nhưng người dùng vẫn phải drill-through tới đơn hàng.

1. Chọn phương án A hay B?
2. Các dimension nào cần kết nối tới hai fact?
3. Có nên tạo relationship trực tiếp giữa FactSalesDailyAgg và FactSales không?
4. Cần xác minh điều gì sau khi cấu hình Manage aggregations?

### Bài 6 — Tính mức giảm số dòng

Với 18.000.000 dòng chi tiết và 657.000 dòng tổng hợp:

1. Tính số lần giảm số dòng.
2. Tính Row Reduction %.
3. Vì sao không thể suy ra Query Improvement % bằng cùng tỷ lệ?

### Bài 7 — Thiết kế benchmark

Nêu các bước dùng Performance Analyzer và DAX Studio để so sánh baseline với phiên bản tổng hợp. Giải thích vì sao phải phân biệt cache lạnh và cache ấm, và vì sao nên dùng median.

### Bài 8 — Đưa ra quyết định

Sau khi gộp:

- Số dòng giảm 90%.
- Dung lượng model giảm 35%.
- Median DAX query giảm 20%.
- Refresh duration tăng 15%.
- Báo cáo không còn phân tích theo Customer.

1. Có thể kết luận mô hình mới tốt hơn trong mọi trường hợp không?
2. Nhóm người dùng nào được lợi?
3. Nhóm người dùng nào bị ảnh hưởng?
4. Cần cân nhắc phương án nào nếu vẫn cần drill-through và phân tích khách hàng?

## 13. Gợi ý tự đối chiếu

### Bài 1

- FactSales: một dòng cho mỗi dòng hàng bán.
- FactSalesDailyAgg: một dòng cho mỗi tổ hợp ngày × khu vực × nhóm sản phẩm.
- Nhiều dòng giao dịch cùng tổ hợp được gộp thành một dòng tổng.
- Fact tổng hợp trả lời doanh thu theo ngày/khu vực/nhóm; cần fact chi tiết cho đơn hàng, khách hàng hoặc timestamp giao dịch.

### Bài 2

~~~sql
SELECT
    CAST(OrderDate AS date) AS OrderDate,
    RegionKey,
    ProductGroupKey,
    COUNT_BIG(*) AS LineCount,
    SUM(Quantity) AS TotalQuantity,
    SUM(SalesAmount) AS SalesAmount
FROM dbo.FactSales
WHERE IsValid = 1
GROUP BY
    CAST(OrderDate AS date),
    RegionKey,
    ProductGroupKey;
~~~

Cần thống nhất trạng thái giao dịch, hoàn/đổi, chiết khấu, thuế, timezone, khóa dimension và dữ liệu trùng trước khi gộp.

### Bài 3

- Tổng SalesAmount ở cả hai bảng = **700.000 VND**.
- North = **380.000 VND**.
- South = **320.000 VND**.
- Electronics = **430.000 VND**.
- Furniture = **270.000 VND**.
- Kiểm tra thêm theo ngày, ngày × khu vực, khu vực × nhóm, khóa null, duplicate grain và tổng số lượng.

### Bài 4

| Measure | Phân loại | Cách xử lý |
|---|---|---|
| Total Sales | Additive | SUM |
| Total Quantity | Additive | SUM |
| Average Selling Price | Non-additive | Tổng Sales / tổng Quantity |
| Distinct Customers | Non-additive | Distinct count trên tập khách hàng phù hợp |
| End-of-day Inventory | Semi-additive | Lấy snapshot cuối kỳ, không cộng qua ngày |
| Conversion Rate | Non-additive | Tổng conversions / tổng eligible sessions |

Đối với Average Selling Price, giữ cả Sales và Quantity. Với Conversion Rate, giữ cả số conversions và số eligible sessions.

### Bài 5

- Chọn phương án B vì vẫn cần drill-through.
- DimDate, DimRegion và DimProductGroup liên kết tới cả hai fact.
- Không tạo relationship fact-to-fact; dùng dimension chung và Manage aggregations.
- Xác minh mapping, DAX query plan/Server Timings và kết quả truy vấn có thực sự dùng aggregation table.

### Bài 6

- Số lần giảm: 18.000.000 / 657.000 ≈ **27,4 lần**.
- Row Reduction = (18.000.000 - 657.000) / 18.000.000 × 100 ≈ **96,35%**.
- Query Improvement phụ thuộc DAX, cardinality, cache, storage engine, visual, nguồn dữ liệu và nhiều yếu tố khác; không thể lấy tỷ lệ giảm dòng thay thế phép đo truy vấn.

### Bài 7

- Lưu baseline, cùng trang/visual/filter và cùng dataset.
- Dùng Performance Analyzer để đo từng visual và export kết quả.
- Dùng DAX Studio Server Timings/Query Plan để phân tích truy vấn.
- Đo cold-cache và warm-cache riêng; không trộn hai loại.
- Chạy lặp lại, loại lần chạy bất thường theo quy tắc đã định và báo median để giảm ảnh hưởng của một lần đo ngoại lệ.

### Bài 8

- Không thể kết luận tốt hơn cho mọi trường hợp. KPI tổng hợp nhanh hơn nhưng refresh chậm hơn và phân tích Customer không còn hỗ trợ.
- Người dùng xem dashboard tổng hợp được lợi.
- Người dùng cần phân tích khách hàng bị ảnh hưởng.
- Cân nhắc phương án B: giữ fact chi tiết và thêm aggregation table, hoặc cung cấp trang drill-through tới nguồn chi tiết có quyền truy cập phù hợp.

**Ghi nhớ:** Giảm grain có thể làm mô hình nhỏ và truy vấn tổng hợp nhanh hơn khi bảng mới giữ đủ chiều phân tích cần thiết. Hãy định nghĩa grain trước, bảo toàn các thành phần của measure, đối chiếu kết quả theo nhiều chiều và đo trên cùng điều kiện. Chỉ chọn mức tổng hợp sau khi xác nhận cả hiệu năng lẫn phạm vi phân tích vẫn đáp ứng nhu cầu kinh doanh.

