# Tính lại số đo ở đúng cấp khi quy tắc nghiệp vụ yêu cầu cộng kết quả từng nhóm

## Mục tiêu học tập

Sau bài học này, người học có thể:

1. Phân biệt chỉ số cộng gộp được, không cộng gộp được và chỉ cộng gộp theo một số chiều.
2. Giải thích vì sao Grand Total của một measure có thể khác tổng các dòng đang hiển thị.
3. Xác định grain nghiệp vụ mà tại đó một measure phải được tính trước khi cộng.
4. Dùng SUMX kết hợp VALUES để tính measure tại từng nhóm rồi cộng kết quả.
5. Hiểu vai trò của row context, filter context và context transition trong iterator.
6. Thiết kế measure cho distinct count theo Category, Region, Month hoặc tổ hợp nhiều chiều.
7. Phân biệt tổng số đối tượng duy nhất với tổng lượt đối tượng xuất hiện trong các nhóm.
8. Tránh cộng tỷ lệ, số trung bình hoặc snapshot theo cách làm sai ý nghĩa nghiệp vụ.
9. Kiểm thử measure ở cấp dòng, subtotal và Grand Total.
10. Đối soát kết quả DAX với dữ liệu mẫu hoặc truy vấn SQL độc lập.

## 1. Bài toán: Grand Total có thể cần cộng kết quả từng nhóm

Trong báo cáo BI, một measure thường được đánh giá lại tại mỗi cấp của visual. Với chỉ số cộng gộp như doanh thu, Grand Total thường bằng tổng các dòng. Nhưng với distinct count, tỷ lệ hoặc số trung bình, kết quả ở Grand Total thường được tính lại trên toàn bộ tập dữ liệu trong filter context tổng.

Điều đó thường là đúng. Tuy nhiên, có những quy tắc nghiệp vụ yêu cầu một kết quả khác: **tính measure ở từng nhóm chi tiết rồi cộng các kết quả nhóm đó**.

Ví dụ, doanh nghiệp muốn biết tổng số lượt khách hàng được phục vụ theo từng nhóm hàng. Một khách mua Điện tử và Nội thất được tính một lần trong nhóm Điện tử và một lần trong nhóm Nội thất. Khi cộng kết quả các nhóm, khách đó được tính hai lượt vì chỉ số đang đo quan hệ khách hàng–nhóm hàng, không đo số người duy nhất toàn doanh nghiệp.

Đây là hai câu hỏi khác nhau:

- **Unique Customers:** Có bao nhiêu khách hàng khác nhau trong toàn bộ tập nhóm đang xét?
- **Customer-Category Memberships:** Tổng số khách hàng duy nhất tính riêng trong từng nhóm hàng là bao nhiêu khi cộng các nhóm?

Measure thứ hai cần lặp qua từng nhóm, đánh giá measure gốc trong filter context của nhóm đó, rồi cộng kết quả. Trong DAX, mẫu phổ biến là SUMX(VALUES(GroupColumn), [Measure]).

Phạm vi module BUSINESS_INTELLIGENCE là: **Xây dựng hệ thống báo cáo phục vụ quyết định kinh doanh. Chuẩn hóa chỉ số, lập mô hình dữ liệu, thiết kế bảng tính và bảng điều khiển, kiểm tra số liệu và tổ chức cập nhật báo cáo với Excel, Power BI, Tableau hoặc Looker.** Việc chuẩn hóa chỉ số và mô hình dữ liệu phải đi cùng định nghĩa nghiệp vụ. Trước khi viết DAX, hãy quyết định Grand Total cần thể hiện tổng đối tượng duy nhất, tổng kết quả từng nhóm hay một phép tính khác.

## 2. Phân loại khả năng cộng gộp của chỉ số

### 2.1. Additive measures — chỉ số cộng gộp được

Có thể cộng qua mọi chiều phù hợp với grain:

- Net Sales.
- Quantity Sold.
- Cost.
- Số dòng giao dịch.

Ví dụ, doanh thu của các nhóm hàng có thể cộng để ra tổng doanh thu nếu fact không bị nhân dòng và mỗi giao dịch chỉ được tính đúng một lần.

### 2.2. Semi-additive measures — chỉ số chỉ cộng theo một số chiều

Chỉ số có thể cộng theo một số dimension nhưng không cộng theo dimension khác.

Ví dụ:

- Số dư tài khoản có thể cộng giữa các tài khoản tại cùng ngày, nhưng không cộng số dư của nhiều ngày để ra số dư cuối kỳ.
- Headcount có thể cộng giữa các đơn vị không giao nhau tại cùng snapshot date, nhưng cộng headcount của nhiều tháng tạo ra person-months, không phải headcount hiện tại.
- Inventory on hand có thể cộng giữa sản phẩm tại cùng thời điểm, nhưng không cộng số tồn của nhiều ngày.

### 2.3. Non-additive measures — chỉ số không cộng gộp trực tiếp

Các ví dụ:

- Distinct customer count.
- Conversion rate.
- Average order value.
- Average selling price.
- Margin percentage.
- Median hoặc percentile.

Grand Total thường cần tính lại từ dữ liệu nền hoặc theo một quy tắc tổng hợp riêng. Không lấy tổng các tỷ lệ nhóm làm tỷ lệ tổng nếu nghiệp vụ không định nghĩa như vậy.

### 2.4. Bảng quyết định

| Chỉ số | Cách tính tổng thường phù hợp | Khi nào cần tính theo nhóm rồi cộng? |
|---|---|---|
| Revenue | SUM các dòng doanh thu | Khi doanh nghiệp cần tổng doanh thu nhóm đã phân bổ, cần tránh phân bổ trùng |
| Unique Customers | DISTINCTCOUNT toàn bộ tập | Khi KPI là tổng customer-group memberships |
| Conversion Rate | Tổng conversions / tổng eligible population | Khi quy tắc yêu cầu cộng số lượng kết quả riêng của từng nhóm; không cộng tỷ lệ |
| Average Order Value | Total Revenue / Total Orders | Khi cần tổng các giá trị trung bình nhóm như một KPI riêng, phải đặt tên rõ |
| Headcount snapshot | Đếm nhân viên tại một ngày | Khi KPI là person-months hoặc tổng headcount theo kỳ, phải ghi đúng tên |

Không có một cách tính Grand Total đúng cho mọi measure. Cấp tính phải xuất phát từ câu hỏi nghiệp vụ.

## 3. Dữ liệu mẫu và quy tắc nghiệp vụ

Giả sử FactSales có một dòng cho mỗi dòng hàng trong đơn. CustomerKey là mã khách hàng đã chuẩn hóa; Category là nhóm hàng.

| OrderLineKey | OrderID | CustomerKey | Category | NetSales |
|---|---|---|---|---:|
| L001 | O100 | C001 | Điện tử | 180 |
| L002 | O100 | C001 | Điện tử | 70 |
| L003 | O101 | C002 | Điện tử | 90 |
| L004 | O102 | C005 | Điện tử | 50 |
| L005 | O103 | C001 | Nội thất | 60 |
| L006 | O104 | C003 | Nội thất | 120 |
| L007 | O105 | C002 | Tạp hóa | 30 |
| L008 | O106 | C004 | Tạp hóa | 40 |

Khách hàng có thể có nhiều dòng giao dịch và có thể mua nhiều nhóm hàng.

### 3.1. Tập khách theo nhóm

| Category | CustomerKey khác nhau | Unique Customers |
|---|---|---:|
| Điện tử | C001, C002, C005 | 3 |
| Nội thất | C001, C003 | 2 |
| Tạp hóa | C002, C004 | 2 |

Tổng kết quả của từng nhóm:

\[
3 + 2 + 2 = 7
\]

Nhưng tập khách hàng duy nhất trên tất cả nhóm là:

\[
\{C001,C002,C003,C004,C005\}
\]

Do đó, Unique Customers toàn bộ là 5.

### 3.2. Định nghĩa hai measure

**Unique Customers**: số CustomerKey khác nhau có giao dịch hợp lệ trong filter context hiện tại.

**Customer-Category Memberships**: tổng số khách hàng khác nhau của từng Category trong phạm vi filter hiện tại, cộng các Category đang có trong ngữ cảnh.

Trong ví dụ:

- Unique Customers = 5.
- Customer-Category Memberships = 7.

Hai chỉ số đều đúng nếu được đặt tên và sử dụng đúng mục đích. Không thay thế chỉ số này bằng chỉ số kia chỉ để Grand Total trông giống tổng các dòng.

## 4. Mô hình dữ liệu và grain

Measure chỉ có thể tính đúng nếu relationship và grain được thiết kế đúng.

### 4.1. Grain của fact

Trong ví dụ, một dòng FactSales là một dòng sản phẩm trong một đơn hàng. CustomerKey lặp lại là bình thường vì một khách có thể:

- Mua nhiều sản phẩm trong cùng đơn.
- Có nhiều đơn hàng.
- Mua ở nhiều Category.

Không xóa các dòng lặp CustomerKey trong fact. Làm vậy sẽ làm mất giao dịch và sai doanh thu.

### 4.2. Dimension và relationship

Mô hình đơn giản:

~~~mermaid
flowchart TD
    DC[DimCustomer] -->|1 to many| FS[FactSales]
    DP[DimProduct] -->|1 to many| FS
    DD[DimDate] -->|1 to many| FS
    DP --> CAT[Category attribute]
~~~

DimProduct có một dòng cho mỗi ProductKey và chứa Category hoặc CategoryKey. DimCustomer có một dòng cho mỗi CustomerKey. FactSales nối với các dimension bằng khóa.

Khi slicer dùng DimProduct[Category], filter truyền từ DimProduct tới FactSales. Measure đếm CustomerKey trong FactSales sẽ nhận đúng tập dòng bán hàng thuộc Category đang chọn.

### 4.3. Tránh fanout

Nếu nối FactSales với một bảng chi tiết khác có nhiều dòng cho mỗi OrderID hoặc CustomerKey, số dòng có thể tăng. Khi đó doanh thu hoặc số lượt có thể bị nhân.

Trước khi viết measure:

- Kiểm tra khóa duy nhất ở phía dimension.
- Kiểm tra relationship cardinality.
- Kiểm tra hướng filter.
- Kiểm tra orphan keys.
- Giữ nguyên grain tự nhiên của fact.
- Aggregate các fact về grain chung trước khi kết hợp nếu cần.

Không sửa sai số bằng DISTINCT hoặc SUMX nếu nguyên nhân thực tế là relationship sai.

## 5. Measure gốc và filter context

### 5.1. Measure distinct customer

Tạo measure:

~~~dax
Unique Customers :=
DISTINCTCOUNT ( FactSales[CustomerKey] )
~~~

Measure đếm các CustomerKey khác nhau trong filter context hiện tại. Nếu đang xem dòng Category = Điện tử, measure trả về 3. Nếu không có filter Category, measure trả về 5.

DISTINCTCOUNT tính cả BLANK như một giá trị riêng. Nếu CustomerKey rỗng không đại diện cho một khách hàng hợp lệ, hãy loại blank theo quy tắc dữ liệu:

~~~dax
Unique Customers (Nonblank) :=
COUNTROWS (
    FILTER (
        VALUES ( FactSales[CustomerKey] ),
        NOT ISBLANK ( FactSales[CustomerKey] )
    )
)
~~~

Tốt nhất nên chuẩn hóa mã rỗng/null ở bước ingestion và ghi rõ chính sách cho khách không xác định. Không thay tất cả mã thiếu bằng một chuỗi chung rồi đếm chuỗi đó thành một khách hàng.

### 5.2. Measure phản ánh filter context

Filter context có thể đến từ:

- Category trên Rows của Matrix/PivotTable.
- Slicer Category chọn một hoặc nhiều nhóm.
- Date slicer.
- Region, Customer Segment hoặc Channel.
- Filter cấp visual, page hoặc report.

Measure gốc được đánh giá trong toàn bộ filter context đang áp dụng. Khi không có Category filter, DISTINCTCOUNT tính khách duy nhất qua tất cả Category; vì thế kết quả tổng là 5.

### 5.3. Vì sao Grand Total được tính lại?

Matrix không mặc định cộng các ô đang hiển thị cho mọi measure. Tại Grand Total, DAX đánh giá lại measure trong filter context của tổng.

Với DISTINCTCOUNT:

- Dòng Điện tử: đếm C001, C002, C005 = 3.
- Dòng Nội thất: đếm C001, C003 = 2.
- Dòng Tạp hóa: đếm C002, C004 = 2.
- Grand Total: đếm hợp của ba tập = 5.

Đây là hành vi đúng của Unique Customers. Nếu yêu cầu nghiệp vụ là cộng kết quả từng Category, cần một measure khác.

## 6. Dùng SUMX để cộng kết quả từng nhóm

### 6.1. Measure chính

~~~dax
Customer-Category Memberships :=
SUMX (
    VALUES ( DimProduct[Category] ),
    CALCULATE ( [Unique Customers] )
)
~~~

Giải thích:

1. VALUES(DimProduct[Category]) trả về danh sách Category duy nhất đang có trong filter context.
2. SUMX duyệt từng Category trong danh sách đó.
3. CALCULATE([Unique Customers]) đánh giá measure gốc trong filter context của Category hiện tại.
4. SUMX cộng các kết quả nhóm thành một số tổng.

Trong DAX, khi tham chiếu một measure bên trong iterator, context transition được thực hiện ngầm. Viết CALCULATE tường minh giúp người đọc thấy rõ ý định chuyển row context của Category thành filter context khi tính measure.

### 6.2. Kết quả ở từng cấp

| Category | Unique Customers | Customer-Category Memberships |
|---|---:|---:|
| Điện tử | 3 | 3 |
| Nội thất | 2 | 2 |
| Tạp hóa | 2 | 2 |
| **Grand Total** | **5** | **7** |

Ở mỗi dòng Category, VALUES(Category) chỉ có một nhóm nên hai measure giống nhau. Ở Grand Total, VALUES(Category) có ba nhóm và SUMX cộng 3 + 2 + 2 = 7.

### 6.3. Khi slicer chọn nhiều Category

Nếu slicer chọn Điện tử và Nội thất:

- Unique Customers đếm hợp hai tập: C001, C002, C003, C005 → 4.
- Customer-Category Memberships tính từng nhóm rồi cộng: 3 + 2 = 5.

Khách C001 được tính một lần ở mỗi nhóm, nên có hai membership. Khách C002 chỉ thuộc Điện tử, C003 chỉ thuộc Nội thất, C005 chỉ thuộc Điện tử.

### 6.4. Dùng VALUES hay DISTINCT?

VALUES thường phù hợp trong pattern này vì trả về các giá trị khác nhau trong filter context hiện tại và có thể bao gồm blank member do relationship/unknown member. DISTINCT cũng trả về các giá trị khác nhau của cột nhưng không tạo cùng hành vi blank row ảo trong một số tình huống relationship.

Chọn hàm theo chính sách xử lý unknown/blank. Nếu Category blank phải được xem là một nhóm “Chưa phân loại”, giữ nó và đặt nhãn rõ. Nếu không được tính, lọc blank ra một cách có chủ đích.

### 6.5. Measure loại Category blank

Nếu business rule yêu cầu bỏ Category chưa phân loại:

~~~dax
Customer-Category Memberships (Known Categories) :=
SUMX (
    FILTER (
        VALUES ( DimProduct[Category] ),
        NOT ISBLANK ( DimProduct[Category] )
    ),
    CALCULATE ( [Unique Customers] )
)
~~~

Không loại blank nếu đó là nhóm dữ liệu cần theo dõi để phát hiện lỗi mapping. Có thể hiển thị riêng “Unknown Category” thay vì âm thầm bỏ qua.

## 7. Cộng theo nhiều chiều và đúng grain nhóm

Một yêu cầu có thể định nghĩa nhóm ở mức Category–Month, Region–Category hoặc Store–Month. Khi đó cần lặp trên đúng tổ hợp khóa nhóm, không chỉ một cột label.

### 7.1. Ví dụ Category và Month

Giả sử nghiệp vụ muốn cộng số khách duy nhất theo từng Category trong từng tháng. Một khách mua một Category ở tháng 1 và tháng 2 sẽ có hai customer-month-category memberships.

~~~dax
Customer-Category-Month Memberships :=
VAR GroupsInScope =
    SUMMARIZECOLUMNS (
        DimDate[YearMonth],
        DimProduct[CategoryKey]
    )
RETURN
    SUMX (
        GroupsInScope,
        CALCULATE ( [Unique Customers] )
    )
~~~

SUMMARIZECOLUMNS tạo danh sách tổ hợp nhóm đang nằm trong filter context. SUMX đánh giá measure tại từng tổ hợp. Các tổ hợp không có giao dịch cho ra BLANK và không đóng góp vào tổng.

Tên measure cần nêu rõ grain. Customer-Category-Month Memberships không phải số khách duy nhất trong cả kỳ.

### 7.2. Dùng khóa nhóm ổn định

Nếu Subcategory Name có thể lặp ở nhiều Category, không nên chỉ dùng VALUES(DimProduct[SubcategoryName]) vì hai subcategory cùng tên có thể bị gộp thành một nhóm. Hãy dùng SubcategoryKey hoặc tổ hợp khóa:

~~~dax
Customer-Category-Subcategory Memberships :=
VAR GroupsInScope =
    SUMMARIZE (
        DimProduct,
        DimProduct[CategoryKey],
        DimProduct[SubcategoryKey]
    )
RETURN
    SUMX (
        GroupsInScope,
        CALCULATE ( [Unique Customers] )
    )
~~~

Grain của bảng nhóm phải khớp định nghĩa nghiệp vụ. Nếu nhóm được xác định bằng CategoryKey + SubcategoryKey, cả hai khóa cần có trong iterator.

### 7.3. Không vô tình xóa filter bên ngoài

Trong các measure cộng theo nhóm, tránh thêm ALL(DimDate), REMOVEFILTERS(DimProduct) hoặc ALL(FactSales) nếu không có yêu cầu cụ thể. Các hàm này có thể loại bỏ slicer hoặc filter mà người dùng mong muốn giữ.

VALUES và SUMMARIZECOLUMNS trong các mẫu trên được đánh giá trong filter context hiện tại, vì vậy các filter Date, Region, Segment hoặc Channel tiếp tục ảnh hưởng tới measure.

## 8. Phân biệt phép hợp, phép giao và tổng membership

Với các nhóm có đối tượng giao nhau, có ít nhất ba câu hỏi khác nhau.

| Câu hỏi | Logic | Ví dụ Điện tử + Nội thất |
|---|---|---:|
| Khách mua ít nhất một nhóm | Distinct count trên hợp các tập | 4 |
| Khách mua cả hai nhóm | Distinct count trên giao các tập | 1 |
| Tổng membership theo nhóm | Cộng distinct count từng nhóm | 5 |

Với tất cả ba Category:

- Hợp các tập khách: 5.
- Giao cả ba tập: 0.
- Tổng membership: 7.

Measure SUMX(VALUES(Category), [Unique Customers]) tính tổng membership. Nó không tính khách mua tất cả nhóm. Nếu cần phép giao, phải thiết kế measure riêng để kiểm tra từng khách có mặt trong tất cả nhóm đang chọn.

Ví dụ logic giao tập cho hai nhóm cố định cần xác định rõ cách xử lý slicer và số nhóm được chọn. Không dùng SUMX của distinct count để thay thế phép giao.

## 9. Các chỉ số khác cần tính tại cấp nhóm

Pattern iterator không chỉ dùng cho distinct count. Tuy nhiên, phải xác định chính xác biểu thức được tính ở mỗi nhóm và ý nghĩa của tổng.

### 9.1. Tổng các giá trị trung bình nhóm

Có trường hợp nghiệp vụ yêu cầu tổng các average theo từng cửa hàng, ví dụ tổng số “điểm phục vụ bình quân theo cửa hàng” trong một báo cáo vận hành. Khi đó:

~~~dax
Sum of Store Average Sales :=
SUMX (
    VALUES ( DimStore[StoreKey] ),
    CALCULATE ( [Average Sales per Store] )
)
~~~

Tên measure phải thể hiện đây là tổng các average theo Store. Đây không phải average sales toàn doanh nghiệp.

### 9.2. Tỷ lệ tổng phải tính lại từ tử số và mẫu số

Ví dụ conversion rate:

~~~dax
Conversion Rate :=
DIVIDE ( [Conversions], [Eligible Sessions] )
~~~

Tỷ lệ tổng thường phải là tổng conversions chia tổng eligible sessions. Không cộng conversion rate của các nhóm và cũng không lấy trung bình đơn giản các tỷ lệ nhóm nếu quy tắc không yêu cầu.

Nếu cần tính trung bình không trọng số của conversion rate từng Region, tạo measure riêng:

~~~dax
Average Region Conversion Rate :=
AVERAGEX (
    VALUES ( DimRegion[RegionKey] ),
    CALCULATE ( [Conversion Rate] )
)
~~~

Đây là average của tỷ lệ theo Region; mỗi Region có trọng số ngang nhau. Nó khác tỷ lệ tổng có trọng số theo số session. Tên và chú thích cần thể hiện rõ khác biệt.

### 9.3. Snapshot và thời gian

Nếu business muốn tổng headcount cuối mỗi tháng cộng qua các tháng, kết quả đó là tổng person-month snapshots. Không gọi nó là headcount hiện tại.

Nếu muốn headcount cuối kỳ:

- Chọn đúng snapshot date cuối kỳ.
- Đếm nhân viên active tại ngày đó.
- Không cộng các tháng.

Nếu muốn average monthly headcount, tính headcount tại từng tháng rồi lấy average theo định nghĩa. Đừng sử dụng SUMX chỉ vì Grand Total hiện tại không giống tổng dòng.

## 10. Kiểm thử measure ở từng cấp

Một measure cần được kiểm tra ít nhất ở cấp nhóm, subtotal, Grand Total và các filter kết hợp.

### 10.1. Ma trận kiểm thử mẫu

| Test | Filter | Unique Customers | Memberships |
|---|---|---:|---:|
| T01 | Điện tử | 3 | 3 |
| T02 | Nội thất | 2 | 2 |
| T03 | Tạp hóa | 2 | 2 |
| T04 | Điện tử + Nội thất | 4 | 5 |
| T05 | Tất cả nhóm | 5 | 7 |
| T06 | Điện tử + Tạp hóa | 4 | 5 |

### 10.2. Kiểm tra filter ngoài Category

Thêm các filter:

- Date range.
- Region.
- Customer Segment.
- Order Status.
- Channel.

Mỗi filter phải tác động đúng tới cả measure gốc và measure SUMX. Ví dụ khi chọn tháng 3, cả hai measure chỉ dùng các dòng FactSales trong tháng 3, sau đó mới tính theo Category.

### 10.3. SQL đối soát độc lập

Truy vấn sau tính distinct customer theo từng Category rồi cộng các kết quả:

~~~sql
WITH customer_count_by_category AS (
    SELECT
        p.category_key,
        COUNT(DISTINCT s.customer_key) AS unique_customers
    FROM fact_sales AS s
    JOIN dim_product AS p
      ON p.product_key = s.product_key
    WHERE s.order_status = 'Complete'
      AND s.customer_key IS NOT NULL
    GROUP BY p.category_key
)
SELECT
    SUM(unique_customers) AS customer_category_memberships
FROM customer_count_by_category;
~~~

Để tính số khách duy nhất toàn bộ:

~~~sql
SELECT
    COUNT(DISTINCT s.customer_key) AS unique_customers
FROM fact_sales AS s
JOIN dim_product AS p
  ON p.product_key = s.product_key
WHERE s.order_status = 'Complete'
  AND s.customer_key IS NOT NULL;
~~~

Với dữ liệu mẫu, truy vấn thứ nhất trả về 7 và truy vấn thứ hai trả về 5. Cả hai phải dùng cùng status, date range, customer key rule và category scope với measure DAX.

### 10.4. Kiểm tra tập khóa, không chỉ tổng số

Nếu DAX trả về 4 và SQL cũng trả về 4, hai tập khách vẫn có thể khác nhau. Trong môi trường kiểm thử, đối chiếu danh sách CustomerKey đã được bảo vệ:

- DAX/SQL cho Điện tử + Nội thất phải cùng trả về C001, C002, C003, C005.
- Không đưa danh sách định danh khách hàng thật vào báo cáo tổng hợp.
- Ghi lại filter context và thời điểm snapshot khi so sánh.

## 11. Lỗi DAX thường gặp

| Triệu chứng | Nguyên nhân | Cách xử lý |
|---|---|---|
| Grand Total là 5 nhưng kỳ vọng 7 | Đang dùng Unique Customers | Tạo measure SUMX theo Category nếu nghiệp vụ cần membership |
| Grand Total là 7 nhưng người dùng cần 5 | Đang cộng kết quả nhóm | Dùng DISTINCTCOUNT toàn bộ tập |
| Measure SUMX trả về cùng một số ở mọi nhóm | Iterator không lọc đúng fact hoặc relationship sai | Kiểm tra Category relationship và filter propagation |
| Số bị tăng bất thường | Fact bị fanout hoặc nhóm không đúng grain | Kiểm tra relationship, khóa và group key |
| Category bị lặp | Dùng label không duy nhất hoặc dimension lỗi | Dùng key ổn định, kiểm tra uniqueness |
| Tổng thay đổi khi thêm slicer không liên quan | Filter propagation hoặc DAX removefilters sai | Kiểm tra model và filter context |
| Unknown Category không xuất hiện | Blank bị loại trong iterator hoặc mapping mất | Xem lại blank policy và unknown member |
| Measure chậm | Iterator trên quá nhiều nhóm hoặc model lớn | Giảm cardinality, tối ưu model và đo query |

### 11.1. Không dùng SUM trên measure

SUM nhận một cột số, không nhận một measure để tự cộng qua nhóm. Muốn đánh giá measure ở từng nhóm rồi cộng, dùng iterator như SUMX.

### 11.2. Không iterator trên fact row khi chỉ cần group

Không nên:

~~~dax
Wrong Pattern :=
SUMX (
    FactSales,
    [Unique Customers]
)
~~~

FactSales có nhiều dòng cho cùng khách và cùng Category. Iterator này đánh giá measure ở grain dòng hàng, dễ tạo kết quả sai và tốn tài nguyên. Hãy iterator trên bảng nhóm duy nhất như VALUES(DimProduct[Category]).

### 11.3. Không cộng các ô đã bị làm tròn

Nếu measure nhóm trả về phần trăm hoặc giá trị đã làm tròn, tổng các giá trị hiển thị có thể khác tổng tính từ giá trị chính xác. Hãy tính bằng precision đầy đủ rồi chỉ định dạng ở lớp trình bày, trừ khi quy tắc nghiệp vụ yêu cầu làm tròn từng nhóm trước khi cộng.

## 12. Hiệu năng và khả năng bảo trì

### 12.1. Chọn iterator table có cardinality phù hợp

SUMX(VALUES(Category), ...) thường nhẹ hơn iterator qua hàng triệu dòng FactSales vì số Category nhỏ hơn rất nhiều. Hãy lặp ở grain nghiệp vụ cần tính, không lặp ở grain chi tiết hơn mức cần thiết.

### 12.2. Tách measure nền

Tạo measure gốc có thể tái sử dụng:

~~~dax
Unique Customers :=
DISTINCTCOUNT ( FactSales[CustomerKey] )

Customer-Category Memberships :=
SUMX (
    VALUES ( DimProduct[CategoryKey] ),
    CALCULATE ( [Unique Customers] )
)
~~~

Dùng CategoryKey ổn định trong iterator. Có thể dùng CategoryName để hiển thị, nhưng key giúp tránh trùng nhãn.

### 12.3. Đo hiệu năng

- Kiểm tra số nhóm trong iterator.
- Tránh lặp nhiều lần cùng một biểu thức nặng.
- Dùng VAR để giữ table/giá trị trung gian khi cần.
- Kiểm tra relationship và cardinality.
- Dùng Performance Analyzer hoặc DAX Studio để xác định measure/query chậm.
- Đo với các filter context thực tế, không chỉ trang report trống.

### 12.4. Tên measure và tài liệu

Tên nên mô tả chính xác quy tắc:

- Unique Customers.
- Customer-Category Memberships.
- Customer-Category-Month Memberships.
- Average Region Conversion Rate.
- End-of-Month Headcount.

Mỗi measure cần ghi definition, grain iterator, blank policy, filter behavior và ví dụ Grand Total. Điều này giúp người phát triển sau không dùng nhầm measure cho một câu hỏi khác.

## 13. Quy trình xây dựng measure cộng theo nhóm

1. Viết câu hỏi nghiệp vụ bằng ngôn ngữ người dùng.
2. Xác định measure nền và đơn vị đếm.
3. Xác định grain nhóm cần tính.
4. Chọn key/group column ổn định.
5. Kiểm tra relationship và filter propagation.
6. Tạo measure nền.
7. Tạo iterator table bằng VALUES hoặc SUMMARIZECOLUMNS.
8. Dùng SUMX đánh giá measure ở từng nhóm.
9. Xác nhận filter context và context transition.
10. Kiểm thử row, subtotal, total và slicer.
11. Đối soát với SQL hoặc phép tính độc lập.
12. Đặt tên measure và công bố định nghĩa.

## 14. Bài thực hành: tổng khách theo từng nhóm hàng

Sử dụng dữ liệu mẫu ở phần 3. FactSales có tám dòng hàng, năm CustomerKey khác nhau và ba Category.

Yêu cầu:

1. Tạo mô hình FactSales, DimProduct, DimCustomer và DimDate.
2. Tạo measure Unique Customers.
3. Tạo measure Customer-Category Memberships bằng SUMX và VALUES.
4. Đưa Category vào Rows và cả hai measure vào Values.
5. Kiểm tra từng Category và Grand Total.
6. Chọn Điện tử + Nội thất bằng slicer.
7. So sánh số khách duy nhất với tổng membership.
8. Thêm filter Date hoặc Region và kiểm tra filter vẫn được giữ.
9. Tạo measure loại Category blank nếu business rule yêu cầu.
10. Đối soát hai measure bằng SQL.
11. Giải thích tại sao Grand Total của hai measure khác nhau.
12. Đặt tên và viết chú thích để người xem không hiểu nhầm.

### Gợi ý tự đối chiếu

- Điện tử: Unique Customers = 3; Memberships = 3.
- Nội thất: Unique Customers = 2; Memberships = 2.
- Tạp hóa: Unique Customers = 2; Memberships = 2.
- Tất cả nhóm: Unique Customers = **5**; Memberships = **7**.
- Điện tử + Nội thất: Unique Customers = **4**; Memberships = **5**.
- Khách C001 thuộc hai Category nên đóng góp hai memberships nhưng chỉ là một unique customer trong hợp hai nhóm.

## 15. Checklist trước khi công bố

### Định nghĩa nghiệp vụ

- [ ] Đã xác định câu hỏi là unique entities hay tổng kết quả từng nhóm.
- [ ] Đã ghi rõ grain nhóm và đơn vị đếm.
- [ ] Tên measure phân biệt rõ Unique Count và Memberships.
- [ ] Quy tắc blank/unknown được thống nhất.
- [ ] Đã xem xét các chiều additive, semi-additive và non-additive.

### Mô hình và DAX

- [ ] Fact giữ đúng grain.
- [ ] Dimension có khóa duy nhất.
- [ ] Relationship và hướng filter được kiểm tra.
- [ ] Iterator chạy trên bảng nhóm, không chạy trên fact row không cần thiết.
- [ ] Context transition được hiểu và kiểm tra.
- [ ] Không vô tình xóa filter bằng ALL/REMOVEFILTERS.
- [ ] Composite group dùng đủ khóa để phân biệt nhóm.

### Kiểm thử

- [ ] Đã kiểm tra từng Category.
- [ ] Đã kiểm tra multi-select.
- [ ] Đã kiểm tra subtotal và Grand Total.
- [ ] Đã kiểm tra filter Date/Region/Segment.
- [ ] Đã đối soát với SQL hoặc tập khóa độc lập.
- [ ] Đã kiểm tra blank, duplicate, orphan key và fanout.
- [ ] Đã đo hiệu năng với filter context thực tế.
- [ ] Đã ghi chú ý nghĩa Grand Total.

## Ghi nhớ

**Khi nghiệp vụ yêu cầu cộng kết quả của từng nhóm, hãy tính measure ở đúng grain nhóm rồi mới cộng bằng iterator.** SUMX(VALUES(Group), CALCULATE([Measure])) là pattern phổ biến để thực hiện điều đó. Nhưng không dùng pattern này chỉ vì muốn Grand Total bằng tổng các dòng: trước hết phải phân biệt số đối tượng duy nhất, tổng membership, tỷ lệ tổng và các chỉ số snapshot. Định nghĩa đúng quyết định measure nào đúng.

## Tài liệu tham khảo

- [Microsoft Learn — SUMX function (DAX)](https://learn.microsoft.com/dax/sumx-function-dax)
- [Microsoft Learn — VALUES function (DAX)](https://learn.microsoft.com/dax/values-function-dax)
- [Microsoft Learn — CALCULATE function (DAX)](https://learn.microsoft.com/dax/calculate-function-dax)
- [Microsoft Learn — DISTINCTCOUNT function (DAX)](https://learn.microsoft.com/dax/distinctcount-function-dax)
- [Microsoft Learn — Understanding context transition](https://learn.microsoft.com/dax/calculate-function-dax#context-transition)
- [Microsoft Learn — SUMMARIZECOLUMNS function (DAX)](https://learn.microsoft.com/dax/summarizecolumns-function-dax)
- [Microsoft Learn — DAX overview](https://learn.microsoft.com/dax/dax-overview)
