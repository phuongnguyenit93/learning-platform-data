# Giảm số cột, mức chi tiết và độ phân biệt không cần thiết

## 1. Vì sao mô hình báo cáo cần ít dữ liệu hơn?

Một báo cáo bán hàng có thể chỉ cần doanh thu theo tháng, vùng và trạng thái đơn hàng. Nhưng bảng nguồn thường chứa nhiều trường hơn: mã giao dịch, mã thiết bị, địa chỉ giao hàng, ghi chú, thời gian cập nhật, thông tin kỹ thuật và nhiều thuộc tính chỉ phục vụ vận hành. Nạp toàn bộ các trường vào mô hình BI làm tăng dung lượng, thời gian xử lý và độ phức tạp khi xây dựng báo cáo.

Hiệu năng thường được cải thiện khi mô hình chỉ giữ những gì cần cho câu hỏi phân tích: chọn đúng cột, đúng mức chi tiết (grain), đúng khóa và đúng tập giá trị. Ba khái niệm cần phân biệt:

- **Số cột (width):** bảng có bao nhiêu trường và mỗi trường chiếm bao nhiêu bộ nhớ.
- **Mức chi tiết (grain):** một dòng đại diện cho điều gì, ví dụ một đơn hàng hay một dòng sản phẩm trong đơn.
- **Độ phân biệt (cardinality):** một trường có bao nhiêu giá trị khác nhau trong tập dữ liệu.

Giảm cột, grain hoặc cardinality không có nghĩa là xóa dữ liệu tùy ý. Mỗi thay đổi phải giữ nguyên ý nghĩa chỉ số, khả năng lọc và khả năng truy ngược mà báo cáo thực sự cần.

Trong **BUSINESS_INTELLIGENCE**, mô hình dữ liệu và báo cáo cần được thiết kế để hỗ trợ quyết định kinh doanh. Bài học thuộc chương **Hiệu năng**, tập trung giảm số cột, mức chi tiết và độ phân biệt không cần thiết nhằm giảm khối lượng xử lý nhưng vẫn bảo toàn định nghĩa KPI.

Sau bài học, người học có thể:

1. Xác định những cột thực sự cần cho báo cáo và mô hình.
2. Phân biệt grain của nguồn với grain của báo cáo.
3. Nhận diện trường có cardinality cao và đánh giá giá trị phân tích của chúng.
4. Loại bỏ cột dư thừa mà không làm mất khóa, quan hệ hoặc khả năng lọc cần thiết.
5. Tổng hợp dữ liệu sớm khi câu hỏi nghiệp vụ cho phép.
6. Chọn kiểu dữ liệu và khóa phù hợp để giảm dung lượng.
7. Nhận biết khi nào không được giảm chi tiết vì sẽ làm sai KPI.
8. Đo hiệu năng trước và sau thay đổi bằng số liệu có thể đối chiếu.

## 2. Dữ liệu mẫu và câu hỏi báo cáo

Tình huống: nhóm BI nhận bảng `sales_orders`, mỗi dòng là một đơn hàng. Báo cáo quản trị tháng chỉ cần theo dõi doanh thu, số đơn theo tháng, vùng và trạng thái đơn hàng.

### 2.1. Bảng nguồn minh họa

| order_id | order_ts | region | status | channel | customer_id | sales_amount | internal_note |
| --- | --- | --- | --- | --- | --- | ---: | --- |
| ORD-1001 | 2026-01-03 09:15 | North | completed | Web | C-01 | 1.000 | giao buổi sáng |
| ORD-1002 | 2026-01-05 10:20 | North | completed | Store | C-02 | 800 | khách quen |
| ORD-1003 | 2026-01-08 14:30 | South | cancelled | Web | C-03 | 500 | khách đổi ý |
| ORD-1004 | 2026-01-12 16:10 | South | completed | Partner | C-01 | 1.200 | đối tác A |
| ORD-1005 | 2026-02-02 11:05 | North | completed | Web | C-04 | 600 | giao buổi chiều |
| ORD-1006 | 2026-02-07 08:40 | South | completed | Store | C-05 | 400 | khách mới |

Đơn vị tiền trong ví dụ là đơn vị quy ước, không phải số liệu tiền tệ thực tế.

### 2.2. Định nghĩa báo cáo

Người quản lý muốn xem:

- Doanh thu đơn hoàn tất theo tháng.
- Số đơn hoàn tất theo tháng.
- So sánh theo vùng và kênh bán.
- Lọc theo trạng thái đơn.

Báo cáo không cần hiển thị mã đơn, mã khách hàng, thời điểm đến từng phút hoặc ghi chú nội bộ. Những trường đó có thể vẫn cần ở hệ thống vận hành hoặc báo cáo tra cứu riêng.

Số kiểm soát:

| Kỳ | Vùng | Trạng thái | Số đơn | Doanh thu |
| --- | --- | --- | ---: | ---: |
| 2026-01 | North | completed | 2 | 1.800 |
| 2026-01 | South | completed | 1 | 1.200 |
| 2026-01 | South | cancelled | 1 | 500 |
| 2026-02 | North | completed | 1 | 600 |
| 2026-02 | South | completed | 1 | 400 |
| **Tổng** | | **completed** | **5** | **4.000** |

Doanh thu tất cả trạng thái là 4.500; doanh thu completed là 4.000. Phân biệt hai tổng này trước khi tối ưu mô hình.

## 3. Giảm số cột: chỉ nạp trường phục vụ câu hỏi

### 3.1. Vì sao `SELECT *` thường không phù hợp?

Truy vấn `SELECT *` lấy mọi cột, kể cả trường báo cáo không sử dụng. Với bảng lớn, điều này có thể:

- Tăng lượng dữ liệu đọc từ nguồn và truyền qua mạng.
- Tăng bộ nhớ cần để tạo extract hoặc nạp mô hình.
- Làm mô hình có nhiều trường khó quản lý và dễ chọn nhầm.
- Tăng chi phí xử lý khi refresh, đặc biệt với trường văn bản dài hoặc dữ liệu có nhiều giá trị khác nhau.

Nếu báo cáo chỉ cần tháng, vùng, trạng thái, kênh, số đơn và doanh thu, hãy truy vấn đúng các trường đó.

```sql
SELECT
    order_ts,
    region,
    status,
    channel,
    sales_amount
FROM analytics.sales_orders
WHERE order_ts >= TIMESTAMP '2026-01-01 00:00:00'
  AND order_ts <  TIMESTAMP '2026-03-01 00:00:00';
```

`order_id`, `customer_id` và `internal_note` không xuất hiện trong kết quả này vì báo cáo tổng hợp không cần chúng. Nếu cần drill-through tới từng đơn hoặc đếm khách hàng duy nhất, phải đưa khóa tương ứng vào một mô hình hoặc truy vấn phục vụ mục đích đó.

### 3.2. Lập danh sách trường theo vai trò

| Trường | Vai trò trong báo cáo | Quyết định |
| --- | --- | --- |
| order_ts | Xác định tháng | Giữ, có thể tạo month key |
| region | Phân tích theo vùng | Giữ |
| status | Lọc trạng thái | Giữ |
| channel | Phân tích kênh | Giữ |
| sales_amount | Measure doanh thu | Giữ |
| order_id | Đếm đơn hoặc drill-through | Giữ nếu cần đếm distinct hoặc tra cứu |
| customer_id | Phân tích khách hàng duy nhất | Chỉ giữ nếu có câu hỏi liên quan khách hàng |
| internal_note | Ghi chú vận hành | Bỏ khỏi mô hình báo cáo tổng quan |

Không bỏ khóa chỉ vì khóa có cardinality cao. Một khóa có thể cần để nối bảng, đếm thực thể duy nhất hoặc truy ngược chi tiết. Cần xác định chức năng của trường trước khi loại bỏ.

### 3.3. Cẩn thận với cột có vẻ dư thừa

Nếu `order_month` được tính từ `order_ts`, có thể không cần lưu cả hai trong mọi bảng. Tuy nhiên, giữ `order_month` đã chuẩn hóa trong bảng tổng hợp có thể giúp truy vấn đơn giản và tránh lặp phép chuyển đổi. Quyết định phụ thuộc vào nguồn, mô hình và nhu cầu drill-through.

Không xóa `order_ts` nếu báo cáo khác cần phân tích theo ngày hoặc giờ. Có thể tách bảng tổng hợp tháng và bảng chi tiết để mỗi bảng phục vụ một grain rõ ràng.

## 4. Grain: giảm mức chi tiết khi nghiệp vụ cho phép

### 4.1. Grain của bảng giao dịch

Trong bảng mẫu, một dòng đại diện cho một đơn hàng. Grain là **một dòng / đơn hàng**. Đây là mức cần thiết nếu người dùng cần tra cứu từng đơn, tính thời gian xử lý hoặc phân tích theo mã khách hàng.

### 4.2. Grain của báo cáo tháng

Nếu báo cáo chỉ cần doanh thu và số đơn theo tháng, vùng, trạng thái và kênh, có thể tổng hợp về grain:

**Một dòng / tháng / vùng / trạng thái / kênh.**

Truy vấn tổng hợp:

```sql
SELECT
    DATE_TRUNC('month', order_ts) AS order_month,
    region,
    status,
    channel,
    COUNT(*) AS order_count,
    SUM(sales_amount) AS sales_amount
FROM analytics.sales_orders
WHERE order_ts >= TIMESTAMP '2026-01-01 00:00:00'
  AND order_ts <  TIMESTAMP '2026-03-01 00:00:00'
GROUP BY
    DATE_TRUNC('month', order_ts),
    region,
    status,
    channel;
```

Bảng kết quả có tối đa một dòng cho mỗi tổ hợp bốn dimension. Nhiều đơn hàng có cùng tổ hợp sẽ được gộp thành một dòng. Trong bộ dữ liệu nhỏ này, cả sáu tổ hợp đều khác nhau nên số dòng chưa giảm; lợi ích giảm dòng sẽ rõ hơn khi có nhiều đơn cùng tháng, vùng, trạng thái và kênh. Báo cáo tháng không cần tải lại toàn bộ mã đơn và ghi chú.

### 4.3. Khi nào được tổng hợp sớm?

Có thể tổng hợp sớm khi:

- Grain tổng hợp vẫn đáp ứng tất cả dimension, filter và phép tính của báo cáo.
- Các measure có thể cộng gộp hợp lệ.
- Người dùng không cần truy ngược tới bản ghi chi tiết từ bảng tổng hợp.
- Quy tắc thời gian, trạng thái và loại trừ dữ liệu đã được áp dụng đúng.

Không tổng hợp sớm nếu người dùng cần:

- Tra cứu một đơn cụ thể.
- Tính trung vị, phân vị hoặc chỉ số phi cộng gộp mà chưa có cách tính đúng.
- Đếm khách hàng duy nhất qua nhiều nhóm bằng cách cộng các distinct count riêng lẻ.
- Thay đổi filter theo một dimension đã bị loại khỏi grain.
- Tính tỷ lệ cần mẫu số ở grain khác.

### 4.4. Không nhầm grain với số dòng

Hai bảng có cùng số dòng chưa chắc có cùng grain. Một bảng có thể có một dòng/đơn, bảng khác một dòng/khách hàng. Khi kết hợp chúng, cần xác định khóa và quan hệ trước khi tổng hợp.

## 5. Cardinality: hiểu độ phân biệt của trường

### 5.1. Cardinality là gì?

Cardinality của một trường là số lượng giá trị khác nhau trong tập dữ liệu. Với sáu đơn mẫu:

| Trường | Số giá trị khác nhau | Cardinality tương đối |
| --- | ---: | --- |
| status | 2 | Thấp |
| region | 2 | Thấp |
| channel | 3 | Thấp |
| order_month | 2 | Thấp |
| customer_id | 5 | Cao hơn các dimension nhóm |
| order_id | 6 | Cao nhất trong ví dụ |
| order_ts | 6 | Cao trong ví dụ |

Trong dữ liệu lớn, mã đơn hàng, mã người dùng, timestamp chi tiết hoặc chuỗi ngẫu nhiên có thể có cardinality rất cao.

### 5.2. Cardinality ảnh hưởng hiệu năng thế nào?

Trong mô hình cột như VertiPaq của Power BI, dữ liệu thường được nén bằng dictionary encoding và các cấu trúc lưu trữ theo cột. Trường có ít giá trị khác nhau thường có thể nén tốt hơn; trường có rất nhiều giá trị duy nhất có thể cần dictionary lớn và nhiều bộ nhớ hơn.

Tuy nhiên, cardinality không phải yếu tố duy nhất quyết định dung lượng hoặc tốc độ. Độ dài chuỗi, kiểu dữ liệu, phân bố giá trị, encoding, quan hệ và cách truy vấn cũng quan trọng. Một trường có cardinality thấp nhưng chuỗi rất dài vẫn có thể tốn dung lượng; một số nguyên lớn có thể được lưu hiệu quả tùy mô hình.

### 5.3. Không xóa dimension chỉ vì cardinality cao

`order_id` có cardinality gần bằng số dòng, nhưng vẫn cần nếu báo cáo phải đếm đơn duy nhất hoặc drill-through. Thay vì xóa, có thể:

- Ẩn trường khỏi field list nếu người dùng báo cáo tổng quan không cần chọn trực tiếp.
- Giữ khóa trong bảng chi tiết hoặc bảng bridge phù hợp.
- Dùng surrogate key số nguyên nếu kiến trúc dữ liệu cho phép và bảo toàn mapping.
- Tách bảng tổng hợp khỏi bảng chi tiết.
- Không đưa ID vào visual hoặc group by khi không cần.

Ẩn trường chỉ cải thiện trải nghiệm và giảm khả năng người dùng chọn nhầm; bản thân thao tác ẩn không nhất thiết làm giảm kích thước model. Muốn giảm dung lượng, cần loại trường khỏi dữ liệu nạp hoặc thay đổi cách lưu trữ.

## 6. Chọn kiểu dữ liệu phù hợp

Kiểu dữ liệu ảnh hưởng bộ nhớ, phép so sánh và cách công cụ xử lý:

| Dữ liệu | Kiểu phù hợp thường gặp | Lưu ý |
| --- | --- | --- |
| Mã định danh số không cần phép tính | Integer hoặc surrogate key | Chỉ chuyển khi không làm mất số 0 đầu hoặc ý nghĩa mã |
| Ngày giao dịch | Date | Không giữ giờ nếu nghiệp vụ chỉ cần ngày |
| Thời điểm sự kiện | Timestamp | Giữ độ chính xác cần thiết và quy ước múi giờ |
| Số lượng | Integer hoặc decimal | Chọn scale đúng với nghiệp vụ |
| Tiền | Decimal/fixed precision | Tránh floating point cho đối soát tiền |
| Trạng thái | Chuỗi ngắn hoặc mã dimension | Chuẩn hóa danh mục giá trị |
| Ghi chú dài | Text | Không nạp vào mô hình tổng quan nếu không sử dụng |

Không đổi mã như `000123` thành số 123 nếu số 0 đầu là một phần của định danh. Không chuyển timestamp thành DATE nếu người dùng cần phân tích theo giờ hoặc xác định thời điểm chốt.

## 7. Tổng hợp và mô hình hóa cho Power BI, Tableau, Looker và Excel

### 7.1. Power BI

- Trong Power Query, bỏ cột không cần ngay sau bước Source/Navigation khi không có bước sau phụ thuộc vào cột đó.
- Kiểm tra query folding để xác nhận phép chọn cột, lọc và tổng hợp có được đẩy xuống nguồn hay không.
- Với Import mode, giảm cột và số dòng nạp vào VertiPaq có thể giảm kích thước model và thời gian refresh.
- Dùng star schema: fact ở grain giao dịch, dimension chứa thuộc tính mô tả.
- Chỉ tạo bảng tổng hợp khi có truy vấn thường xuyên ở grain cao hơn và có quy tắc xử lý filter/drill-through phù hợp.

### 7.2. Tableau

- Trong nguồn dữ liệu hoặc Custom SQL, chỉ chọn trường phục vụ worksheet và dashboard.
- Với Extract, cân nhắc ẩn trường không dùng và aggregate data for visible dimensions khi nhu cầu phân tích cho phép.
- Khi aggregate extract, kiểm tra các phép tính cần dữ liệu chi tiết và khả năng drill-down.
- Tránh thêm dimension có cardinality cao vào Detail nếu chỉ cần hiển thị tổng hợp.

### 7.3. Looker

- Khai báo dimension và measure có mục đích rõ trong view.
- Chỉ expose các trường cần cho Explore; có thể ẩn field kỹ thuật khỏi người dùng.
- Dùng derived table hoặc aggregate awareness khi truy vấn lặp lại ở grain tổng hợp và cấu hình phù hợp.
- Kiểm tra join relationship và fanout trước khi tổng hợp.

### 7.4. Excel và Power Query

- Dùng Power Query để chọn cột, lọc dòng và group by trước khi nạp vào worksheet hoặc Data Model.
- Tránh tải bảng giao dịch rất lớn vào worksheet nếu báo cáo chỉ cần bảng tổng hợp.
- Giữ bảng chi tiết trong nguồn hoặc Data Model khi cần pivot/drill-through.
- Dùng kiểu dữ liệu đúng để tránh cột số/ngày bị đọc thành text.

## 8. Những chỉ số không được tổng hợp tùy tiện

Một bảng tổng hợp nhỏ hơn không đồng nghĩa mọi measure đều có thể cộng hoặc lấy trung bình lại.

| Measure | Tính chất | Cách xử lý |
| --- | --- | --- |
| Doanh thu | Cộng gộp được nếu cùng định nghĩa và không trùng giao dịch | SUM |
| Số đơn | Đếm được ở grain đơn; không cộng các distinct count chồng lấn | Đếm khóa đơn hoặc dùng dữ liệu chi tiết |
| Số khách hàng duy nhất | Không cộng distinct count giữa các tháng/vùng nếu khách hàng xuất hiện nhiều nhóm | Tính lại distinct trên tập hợp cần báo cáo |
| Giá trị đơn trung bình | Không lấy trung bình các trung bình nhóm nếu quy mô nhóm khác nhau | Tổng doanh thu / tổng số đơn |
| Tỷ lệ chuyển đổi | Không lấy trung bình tỷ lệ nếu mẫu số khác nhau | Tổng tử số / tổng mẫu số |
| Tồn kho cuối kỳ | Là số dư tại thời điểm, không cộng qua ngày | Chọn snapshot cuối kỳ |

Ví dụ: nếu doanh thu tháng 01 là 3.000 với 3 đơn và tháng 02 là 1.000 với 1 đơn, giá trị đơn trung bình cả hai tháng là (3.000 + 1.000) / (3 + 1) = 1.000. Không lấy (1.000 + 1.000) / 2 nếu một tháng có nhiều đơn hơn tháng kia trong ví dụ tổng quát.

Khi tạo aggregate table, lưu các thành phần cần thiết như revenue và order_count để tính lại average; không chỉ lưu average đã tính ở từng nhóm.

## 9. Đo hiệu năng trước và sau tối ưu

Không đánh giá tối ưu chỉ bằng cảm giác. Tạo baseline với cùng dữ liệu, filter, công cụ và môi trường.

### 9.1. Chỉ số cần ghi nhận

| Chỉ số | Ý nghĩa |
| --- | --- |
| Số cột được nạp | Độ rộng mô hình |
| Số dòng trước/sau tổng hợp | Mức giảm grain |
| Cardinality theo trường | Độ phân biệt |
| Dung lượng model/extract | Bộ nhớ hoặc dung lượng lưu trữ |
| Thời gian refresh | Chi phí cập nhật |
| Thời gian truy vấn/visual | Tốc độ phản hồi người dùng |
| Số dòng trả về | Khối lượng kết quả |
| Tổng KPI kiểm soát | Bảo toàn ý nghĩa số liệu |

### 9.2. Ví dụ bảng tổng hợp

Từ sáu đơn hàng nguồn, báo cáo theo tháng, vùng, trạng thái và kênh chỉ có sáu tổ hợp có dữ liệu. Bảng tổng hợp giữ các dimension báo cáo cùng hai measure:

| order_month | region | status | channel | order_count | sales_amount |
| --- | --- | --- | --- | ---: | ---: |
| 2026-01 | North | completed | Web | 1 | 1.000 |
| 2026-01 | North | completed | Store | 1 | 800 |
| 2026-01 | South | cancelled | Web | 1 | 500 |
| 2026-01 | South | completed | Partner | 1 | 1.200 |
| 2026-02 | North | completed | Web | 1 | 600 |
| 2026-02 | South | completed | Store | 1 | 400 |

Trong ví dụ này có sáu tổ hợp, tương ứng sáu dòng. Nếu nhiều đơn cùng tổ hợp tháng/vùng/trạng thái/kênh, số dòng tổng hợp sẽ thấp hơn số dòng nguồn.

Nếu câu hỏi không cần phân tích theo kênh, có thể bỏ `channel` khỏi grain. Khi đó sáu đơn gộp thành năm tổ hợp tháng/vùng/trạng thái:

| order_month | region | status | order_count | sales_amount |
| --- | --- | --- | ---: | ---: |
| 2026-01 | North | completed | 2 | 1.800 |
| 2026-01 | South | cancelled | 1 | 500 |
| 2026-01 | South | completed | 1 | 1.200 |
| 2026-02 | North | completed | 1 | 600 |
| 2026-02 | South | completed | 1 | 400 |

Bảng này có năm dòng thay vì sáu, vẫn giữ tổng doanh thu 4.500 và doanh thu completed 4.000. Chỉ dùng grain ba dimension khi người xem không cần lọc hoặc so sánh theo channel; nếu cần channel, phải giữ trường đó trong grain hoặc truy vấn lại bảng chi tiết.

Đối chiếu:

- Tổng doanh thu tất cả trạng thái vẫn là 4.500.
- Doanh thu completed vẫn là 4.000.
- Số đơn completed vẫn là 5.
 - Bảng bốn dimension ở trên hỗ trợ phân tích theo tháng, vùng, trạng thái và kênh; bảng ba dimension chỉ hỗ trợ tháng, vùng và trạng thái.
- Không thể drill-through tới từng order_id chỉ từ bảng tổng hợp nếu không giữ mapping hoặc kết nối lại bảng chi tiết.

### 9.3. Ma trận đánh giá thay đổi

| Thay đổi | Kết quả hiệu năng mong đợi | Kiểm tra rủi ro |
| --- | --- | --- |
| Bỏ cột ghi chú dài không dùng | Giảm dữ liệu truyền/nạp | Có báo cáo khác cần ghi chú không? |
| Không nạp mã đơn vào bảng tổng hợp | Giảm cardinality và dung lượng | Có cần đếm distinct hoặc drill-through không? |
| Tổng hợp từ đơn sang tháng/vùng | Giảm số dòng nếu nhiều đơn cùng nhóm | Các filter và KPI có giữ được không? |
| Chuyển kiểu text số sang integer | Có thể giảm dung lượng và tăng hiệu quả so sánh | Có mất số 0 đầu hoặc độ chính xác không? |
| Ẩn trường khỏi người dùng | Field list gọn hơn | Đây không phải tối ưu dung lượng dữ liệu |

## 10. Lỗi thường gặp và cách điều tra

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| Model vẫn lớn dù visual ít trường | Nhiều cột vẫn được nạp nhưng không hiển thị | Kiểm tra danh sách cột trong model, không chỉ visual |
| Bỏ cột làm báo cáo lỗi | Cột vẫn được dùng trong join, filter, sort hoặc measure | Tìm toàn bộ dependency trước khi loại bỏ |
| Tổng doanh thu sau tổng hợp bị giảm | Lọc trạng thái hoặc grain không đúng | Đối chiếu tổng nguồn theo cùng filter |
| Số khách hàng sau tổng hợp bị cộng trùng | Cộng distinct count của từng nhóm | Tính lại distinct trên tập dữ liệu đích |
| Bảng tổng hợp không lọc được theo kênh | Kênh đã bị bỏ khỏi grain | Thêm dimension hoặc giữ bảng chi tiết cho nhu cầu đó |
| Dung lượng không giảm sau khi ẩn cột | Ẩn chỉ tác động field list | Loại khỏi truy vấn/model hoặc thay đổi cấu trúc lưu trữ |
| Join làm doanh thu tăng | Sai grain hoặc quan hệ một-nhiều bị fanout | Kiểm tra khóa, cardinality và relationship |
| Refresh vẫn chậm | Nút thắt nằm ở nguồn, join, phép biến đổi hoặc gateway | Đo từng bước và kiểm tra query folding/query plan |
| Chuyển ID sang số làm sai mã | Mã có số 0 đầu hoặc ký tự có ý nghĩa | Giữ kiểu text cho định danh dạng mã |

## 11. Quy trình tối ưu an toàn

1. Xác định câu hỏi kinh doanh và KPI cần giữ.
2. Ghi grain của từng bảng và khóa dùng cho join.
3. Liệt kê trường cần cho dimension, filter, measure, sort, security và drill-through.
4. Loại cột không có vai trò trong phạm vi báo cáo.
5. Kiểm tra cardinality và kiểu dữ liệu của các trường còn lại.
6. Xác định có thể tổng hợp sớm đến grain nào mà không làm mất câu hỏi phân tích.
7. Tạo bảng tổng hợp hoặc aggregate table nếu có lợi ích rõ ràng.
8. Đối chiếu số dòng, số thực thể, tổng tiền, tỷ lệ và distinct count.
9. Đo lại dung lượng, thời gian refresh và thời gian truy vấn.
10. Ghi rõ phần chi tiết đã tách sang nguồn hoặc mô hình nào để người dùng biết giới hạn drill-through.

## 12. Bài thực hành: tối ưu mô hình báo cáo bán hàng

**Tình huống:** nhóm BI có bảng `analytics.sales_orders` với grain một dòng/đơn hàng như phần 2. Báo cáo quản trị chỉ cần doanh thu và số đơn theo tháng, vùng, trạng thái và kênh. Người dùng không cần ghi chú nội bộ hoặc tra cứu mã khách hàng trong báo cáo tổng quan.

**Yêu cầu:**

1. Xác định grain của bảng nguồn và định nghĩa các KPI.
2. Chia cột thành nhóm cần giữ, chỉ dùng cho drill-through và không cần trong báo cáo tổng quan.
3. Viết truy vấn chỉ lấy các cột phục vụ báo cáo.
4. Tạo bảng tổng hợp theo tháng, vùng, trạng thái và kênh.
5. So sánh số dòng nguồn với số dòng tổng hợp.
6. Tính cardinality của status, region, channel, customer_id và order_id.
7. Đối chiếu tổng doanh thu tất cả trạng thái và doanh thu completed trước/sau tổng hợp.
8. Giải thích vì sao không thể cộng distinct customer count của từng tháng để ra số khách hàng toàn kỳ.
9. Đề xuất cách giữ drill-through tới đơn hàng nếu người dùng cần điều tra chi tiết.
10. Ghi baseline và kết quả sau tối ưu.

### 12.1. Phần tự đối chiếu

- Grain nguồn: **một dòng / đơn hàng**.
- Grain báo cáo: **một dòng / tháng / vùng / trạng thái / kênh**.
- Doanh thu tất cả trạng thái: **4.500**.
- Doanh thu completed: **4.000**.
- Số đơn completed: **5**.
- Cardinality trong sáu dòng mẫu: status **2**, region **2**, channel **3**, customer_id **5**, order_id **6**.
- Bảng tổng hợp phải giữ được tổng doanh thu 4.500 và tổng completed 4.000.
- Không cộng distinct customer count theo tháng nếu khách hàng có thể xuất hiện ở nhiều tháng.
- Bỏ `internal_note` khỏi mô hình báo cáo tổng quan; chỉ giữ `order_id` ở mô hình chi tiết nếu cần drill-through.

**Ghi nhớ:** Giảm số cột giúp mô hình hẹp hơn; giảm grain giúp giảm số dòng; giảm cardinality có thể giảm dung lượng và chi phí xử lý. Nhưng mỗi thay đổi phải giữ lại khóa, dimension, filter và measure cần thiết. Tối ưu đúng là làm dữ liệu vừa đủ cho câu hỏi báo cáo, rồi chứng minh bằng số kiểm soát và phép đo hiệu năng trước/sau.
