# Đối soát kết quả LOD bằng truy vấn SQL cùng mức chi tiết

## 1. Vì sao phải đối soát LOD bằng SQL?

LOD (Level of Detail) expression trong Tableau cho phép tính một chỉ số ở mức chi tiết khác với mức chi tiết đang hiển thị trong view. Nhờ đó, người phân tích có thể tính doanh thu theo khách hàng, giá trị đơn hàng trung bình theo vùng hoặc tổng doanh thu vùng được lặp lại trên từng danh mục.

Một LOD expression có thể hợp lệ về cú pháp nhưng sai với câu hỏi nghiệp vụ. Nguyên nhân thường gặp là chọn sai grain, so sánh hai kết quả ở mức chi tiết khác nhau, không xét thứ tự filter, join làm nhân bản dòng fact hoặc cộng lại một giá trị LOD vốn đã được lặp trên nhiều mark.

Đối soát đúng cần tái tạo **cùng tập dữ liệu, cùng filter context và cùng mức chi tiết** trong SQL. Sau đó mới so sánh giá trị theo từng khóa, số dòng và tổng kiểm soát. So sánh riêng grand total có thể bỏ sót trường hợp phân bổ sai giữa khách hàng, vùng hoặc danh mục.

Bài này hướng dẫn ánh xạ FIXED, INCLUDE và EXCLUDE sang SQL, giải thích thứ tự filter của Tableau và xây dựng các truy vấn đối soát. Dữ liệu mẫu dùng fact bán hàng ở grain order-line để thể hiện cả trường hợp một đơn có nhiều dòng hàng.

Đây là bài thuộc chương **Tableau LOD và thứ tự lọc** của mô-đun **BUSINESS_INTELLIGENCE**: xây dựng hệ thống báo cáo phục vụ quyết định kinh doanh, chuẩn hóa chỉ số, lập mô hình dữ liệu, thiết kế bảng tính và bảng điều khiển, kiểm tra số liệu và tổ chức cập nhật báo cáo với Excel, Power BI, Tableau hoặc Looker.

Sau bài học, người học có thể:

1. Xác định grain của view và grain của LOD expression.
2. Chuyển FIXED, INCLUDE và EXCLUDE thành truy vấn SQL tương đương về ngữ nghĩa.
3. Giải thích tác động của context filter và dimension filter lên LOD.
4. Đối chiếu kết quả tại cùng khóa dimension, không chỉ ở grand total.
5. Phát hiện nhân bản dòng do join và tổng hợp sai grain.
6. Nhận biết giá trị LOD bị lặp khi view chi tiết hơn LOD.
7. Thiết kế truy vấn SQL với CTE để tái hiện thứ tự lọc của Tableau.
8. Lập biên bản đối soát có số dòng, khóa, tổng, sai lệch và kết luận.

## 2. Grain là nền tảng của phép đối soát

**Grain** là ý nghĩa của một dòng dữ liệu. Trước khi viết Tableau LOD hoặc SQL, cần ghi rõ grain của bảng nguồn, grain của LOD expression, grain của view và grain của kết quả SQL dùng để đối chiếu.

| Thành phần | Grain |
|---|---|
| FactSales | Một dòng cho mỗi dòng hàng trong đơn |
| FIXED theo CustomerID | Một giá trị cho mỗi CustomerID |
| View có CustomerID | Một mark cho mỗi khách hàng |
| View có Region và Category | Một mark cho mỗi cặp Region × Category |
| SQL kiểm tra FIXED customer | Một dòng cho mỗi CustomerID |

Nếu Tableau hiển thị một dòng cho mỗi khách hàng, SQL cũng phải trả một dòng cho mỗi khách hàng. Nếu SQL trả một dòng cho mỗi order-line, việc so sánh trực tiếp với bảng khách hàng là không cùng grain.

### 2.1. Ba câu hỏi cần trả lời trước khi viết SQL

1. Một mark trong Tableau đại diện cho những khóa nào?
2. LOD expression giữ lại hoặc bổ sung những dimension nào?
3. Filter đang được áp dụng trước hay sau bước tính LOD?

Chỉ khi trả lời được ba câu hỏi này, bạn mới xác định được GROUP BY, thứ tự CTE và vị trí đặt WHERE trong SQL.

## 3. Dữ liệu mẫu và kết quả chuẩn

Giả sử nguồn dữ liệu có grain một dòng cho mỗi dòng hàng trong đơn.

**FactSales**

| LineID | OrderID | CustomerID | Region | Category | Sales |
|---|---|---|---|---|---:|
| L001 | O-101 | C01 | North | Furniture | 60 |
| L002 | O-101 | C01 | North | Technology | 40 |
| L003 | O-102 | C01 | North | Technology | 200 |
| L004 | O-103 | C02 | South | Furniture | 150 |
| L005 | O-104 | C02 | South | Office | 50 |
| L006 | O-105 | C03 | North | Office | 80 |
| L007 | O-106 | C03 | North | Furniture | 120 |

Đơn vị Sales là nghìn VND giả định. Một đơn hàng có thể có nhiều dòng hàng, ví dụ O-101 có hai dòng với tổng Sales bằng 100.

### 3.1. Tổng kiểm soát

| Chỉ tiêu | Kết quả |
|---|---:|
| Số dòng order-line | 7 |
| Số đơn phân biệt | 6 |
| Số khách hàng | 3 |
| Tổng Sales | 700 |

Theo khách hàng:

| CustomerID | Tổng Sales |
|---|---:|
| C01 | 300 |
| C02 | 200 |
| C03 | 200 |
| **Tổng** | **700** |

Theo vùng:

| Region | Tổng Sales |
|---|---:|
| North | 500 |
| South | 200 |
| **Tổng** | **700** |

Theo danh mục:

| Category | Tổng Sales |
|---|---:|
| Furniture | 330 |
| Technology | 240 |
| Office | 130 |
| **Tổng** | **700** |

Các tổng này là mốc kiểm soát để xác minh truy vấn Tableau và SQL.

## 4. Thứ tự thực thi filter trong Tableau

Tableau áp dụng filter theo một thứ tự xác định. Với bài toán LOD, các bước quan trọng là:

1. Extract filters.
2. Data source filters.
3. Context filters.
4. FIXED LOD expressions.
5. Dimension filters.
6. INCLUDE và EXCLUDE LOD expressions.
7. Measure filters.
8. Table calculation filters.
9. Table calculations.

Thứ tự này giải thích vì sao cùng một filter có thể tạo kết quả khác nhau khi là context filter hoặc dimension filter.

**Ngoại lệ cần lưu ý:** Tableau có bộ lọc ngày mới nhất (Latest Date Filter) được xác định sau data source filters và trước context filters. Sau khi xác định ngày mới nhất, nó hoạt động như một dimension filter trong view. Nếu workbook dùng bộ lọc này, hãy ghi rõ ngày được chọn khi dựng SQL đối chiếu; không mặc định nó có cùng vị trí với một dimension filter thông thường.

### 4.1. FIXED

FIXED được tính sau extract, data source và context filters, nhưng trước dimension filters thông thường. Vì vậy, dimension filter có thể ẩn một phần dữ liệu khỏi view mà không thay đổi kết quả FIXED. Nếu chuyển filter đó thành context filter, FIXED sẽ được tính trên tập dữ liệu đã bị giới hạn.

### 4.2. INCLUDE và EXCLUDE

INCLUDE và EXCLUDE được tính sau dimension filters. Vì vậy, dimension filter thông thường có tác động lên tập dữ liệu mà hai loại LOD này sử dụng.

### 4.3. Cách Tableau hiển thị giá trị LOD trên shelf

Khi đưa một LOD expression vào view, Tableau thường tự gán phép tổng hợp để hòa giải grain của expression với grain của view. Nếu LOD có grain thô hơn view, giá trị có thể được lặp trên nhiều mark. Với EXCLUDE, Tableau mặc định dùng ATTR để thể hiện giá trị lặp này thay vì cộng các bản sao.

Vì vậy, khi đối chiếu SQL, hãy phân biệt giá trị LOD ở grain gốc với cách nó được hiển thị ở grain view. Một giá trị RegionSales = 500 được lặp trên ba Category của North vẫn là một tổng vùng 500, không phải ba thành phần cần cộng thành 1.500.

### 4.3. Ý nghĩa khi dựng SQL

Để tái hiện ngữ nghĩa:

- Extract filter và data source filter phải được đưa vào tập dữ liệu cơ sở.
- Context filter phải được áp dụng trước CTE tính FIXED.
- Dimension filter thông thường phải được áp dụng sau kết quả FIXED đã được tính.
- Với INCLUDE/EXCLUDE, dimension filter phải được áp dụng trước bước group-by tương ứng với LOD.

SQL optimizer có thể thay đổi kế hoạch vật lý, nhưng kết quả logic của truy vấn phải giữ đúng thứ tự lọc mà bạn muốn đối chiếu.

## 5. Đối soát FIXED theo CustomerID

Tạo calculated field trong Tableau:

```tableau
{ FIXED [CustomerID] : SUM([Sales]) }
```

Đặt CustomerID và trường tính toán này vào view. Kết quả phải là:

| CustomerID | Fixed Customer Sales |
|---|---:|
| C01 | 300 |
| C02 | 200 |
| C03 | 200 |

### 5.1. SQL cùng grain

Truy vấn SQL tương ứng:

```sql
SELECT
    CustomerID,
    SUM(Sales) AS CustomerSales
FROM FactSales
GROUP BY
    CustomerID
ORDER BY
    CustomerID;
```

GROUP BY CustomerID tạo đúng một dòng cho mỗi khách hàng, tương ứng với grain của FIXED CustomerID.

Kết quả mong đợi:

| CustomerID | CustomerSales |
|---|---:|
| C01 | 300 |
| C02 | 200 |
| C03 | 200 |

So sánh theo từng CustomerID, không chỉ so tổng 700. Nếu C01 bị tính 250 và C02 bị tính 250, grand total vẫn có thể là 700 nhưng phân bổ khách hàng đã sai.

### 5.2. SQL khi cần gắn LOD vào từng dòng fact

Nếu muốn xem customer total cạnh từng order-line, dùng CTE và join:

```sql
WITH CustomerLOD AS (
    SELECT
        CustomerID,
        SUM(Sales) AS CustomerSales
    FROM FactSales
    GROUP BY CustomerID
)
SELECT
    f.LineID,
    f.OrderID,
    f.CustomerID,
    f.Region,
    f.Category,
    f.Sales,
    l.CustomerSales
FROM FactSales AS f
INNER JOIN CustomerLOD AS l
    ON f.CustomerID = l.CustomerID
ORDER BY
    f.LineID;
```

CustomerSales sẽ được lặp trên mỗi dòng của cùng khách hàng. Ví dụ C01 có ba order-lines, mỗi dòng đều mang giá trị 300.

Không được cộng cột CustomerSales sau join trên toàn bộ order-line: C01 sẽ bị tính ba lần. Khi cần một giá trị ở mark có một CustomerID, có thể dùng ATTR hoặc một phép lấy giá trị duy nhất phù hợp; trong SQL, MAX(CustomerSales) chỉ dùng để thu về một giá trị lặp tại đúng grain, không phải để thay thế tổng khách hàng.

## 6. FIXED và dimension filter: vì sao kết quả khác SQL lọc trước?

Giả sử trong Tableau, tạo view có CustomerID và Category, sau đó tạo LOD:

```tableau
{ FIXED [CustomerID] : SUM([Sales]) }
```

Đặt dimension filter Category = Furniture nhưng không Add to Context.

View chỉ còn dòng Furniture, nhưng FIXED customer total vẫn được tính từ tất cả category:

| CustomerID | Sales của Furniture đang hiển thị | FIXED Customer Sales |
|---|---:|---:|
| C01 | 60 | 300 |
| C02 | 150 | 200 |
| C03 | 120 | 200 |
| **Tổng Sales đang hiển thị** | **330** | |

Đây là kết quả đúng theo thứ tự filter: FIXED đã tính trước dimension filter.

### 6.1. SQL mô phỏng dimension filter sau FIXED

```sql
WITH CustomerLOD AS (
    SELECT
        CustomerID,
        SUM(Sales) AS CustomerSales
    FROM FactSales
    GROUP BY CustomerID
)
SELECT
    f.CustomerID,
    f.Category,
    SUM(f.Sales) AS VisibleCategorySales,
    MAX(l.CustomerSales) AS FixedCustomerSales
FROM FactSales AS f
INNER JOIN CustomerLOD AS l
    ON f.CustomerID = l.CustomerID
WHERE
    f.Category = 'Furniture'
GROUP BY
    f.CustomerID,
    f.Category
ORDER BY
    f.CustomerID;
```

CTE CustomerLOD được tính trên toàn bộ FactSales. Điều kiện Category = 'Furniture' nằm ở truy vấn bên ngoài, sau khi customer total đã được tính. Kết quả:

| CustomerID | VisibleCategorySales | FixedCustomerSales |
|---|---:|---:|
| C01 | 60 | 300 |
| C02 | 150 | 200 |
| C03 | 120 | 200 |

Ở đây MAX chỉ thu một customer total duy nhất cho mỗi CustomerID × Category. Nó không được dùng để tìm doanh thu lớn nhất theo nghiệp vụ.

## 7. Chuyển dimension filter thành context filter

Trong Tableau, nhấp phải filter Category và chọn **Add to Context**. Filter Furniture lúc này được áp dụng trước FIXED.

Kết quả customer total thay đổi:

| CustomerID | Sales Furniture | FIXED Customer Sales sau context |
|---|---:|---:|
| C01 | 60 | 60 |
| C02 | 150 | 150 |
| C03 | 120 | 120 |
| **Tổng** | **330** | **330** |

### 7.1. SQL mô phỏng context filter trước FIXED

```sql
WITH ScopedSales AS (
    SELECT
        CustomerID,
        Category,
        Sales
    FROM FactSales
    WHERE Category = 'Furniture'
),
CustomerLOD AS (
    SELECT
        CustomerID,
        SUM(Sales) AS CustomerSales
    FROM ScopedSales
    GROUP BY CustomerID
)
SELECT
    s.CustomerID,
    SUM(s.Sales) AS VisibleCategorySales,
    MAX(l.CustomerSales) AS FixedCustomerSales
FROM ScopedSales AS s
INNER JOIN CustomerLOD AS l
    ON s.CustomerID = l.CustomerID
GROUP BY
    s.CustomerID
ORDER BY
    s.CustomerID;
```

Điểm khác với truy vấn ở phần trước là điều kiện Furniture nằm trong ScopedSales, trước khi CustomerLOD được tính. Đây là cách thể hiện context filter trong SQL.

Không phải mọi filter trong Tableau đều nên chuyển thành context filter. Context filter thay đổi tập dữ liệu đầu vào của FIXED và có thể ảnh hưởng hiệu năng. Chỉ thêm vào context khi kết quả nghiệp vụ cần filter đó tác động lên FIXED.

## 8. Đối soát INCLUDE theo OrderID

Giả sử view có Region và mục tiêu là tính **giá trị đơn hàng trung bình theo vùng**. Dùng:

```tableau
AVG(
    { INCLUDE [OrderID] : SUM([Sales]) }
)
```

INCLUDE OrderID bổ sung OrderID vào mức chi tiết hiện tại của view. Với view có Region, Tableau tính tổng Sales ở grain Region × OrderID, sau đó lấy trung bình các tổng đơn hàng trong từng Region.

Trong dữ liệu mẫu:

- North có đơn O-101 = 100, O-102 = 200, O-105 = 80, O-106 = 120. Average order value = 500 / 4 = 125.
- South có đơn O-103 = 150, O-104 = 50. Average order value = 200 / 2 = 100.

### 8.1. SQL cùng hai bước grain

```sql
WITH OrderTotals AS (
    SELECT
        Region,
        OrderID,
        SUM(Sales) AS OrderSales
    FROM FactSales
    GROUP BY
        Region,
        OrderID
)
SELECT
    Region,
    AVG(OrderSales) AS AverageOrderValue,
    SUM(OrderSales) AS RegionSales,
    COUNT(*) AS OrderCount
FROM OrderTotals
GROUP BY
    Region
ORDER BY
    Region;
```

CTE đầu tiên tạo một dòng cho mỗi Region × OrderID. Truy vấn ngoài đưa kết quả về grain Region, giống view ban đầu.

Kết quả:

| Region | AverageOrderValue | RegionSales | OrderCount |
|---|---:|---:|---:|
| North | 125 | 500 | 4 |
| South | 100 | 200 | 2 |

Đây là đối soát cùng ngữ nghĩa. Không so AVG INCLUDE với SUM(Sales) / COUNT(*) trên order-line, vì số dòng order-line có thể nhiều hơn số đơn hàng.

## 9. Đối soát EXCLUDE Category

Giả sử view có Region và Category, nhưng cần hiển thị tổng doanh thu vùng trên từng category. Tạo:

```tableau
{ EXCLUDE [Category] : SUM([Sales]) }
```

EXCLUDE Category loại Category khỏi mức chi tiết của view, giữ lại các dimension còn lại như Region. Vì vậy, tổng doanh thu vùng được hiển thị lặp lại trên từng category thuộc vùng đó.

Kết quả mong đợi:

| Region | Category | Sales của Category | EXCLUDE Category Sales |
|---|---|---:|---:|
| North | Furniture | 180 | 500 |
| North | Technology | 240 | 500 |
| North | Office | 80 | 500 |
| South | Furniture | 150 | 200 |
| South | Office | 50 | 200 |

### 9.1. SQL cùng grain Region × Category

```sql
WITH CategorySales AS (
    SELECT
        Region,
        Category,
        SUM(Sales) AS CategorySales
    FROM FactSales
    GROUP BY
        Region,
        Category
),
RegionSales AS (
    SELECT
        Region,
        SUM(Sales) AS RegionSales
    FROM FactSales
    GROUP BY
        Region
)
SELECT
    c.Region,
    c.Category,
    c.CategorySales,
    r.RegionSales
FROM CategorySales AS c
INNER JOIN RegionSales AS r
    ON c.Region = r.Region
ORDER BY
    c.Region,
    c.Category;
```

Kết quả SQL có cùng grain Region × Category như view Tableau. Cột RegionSales được lặp theo category, giống ý nghĩa của EXCLUDE Category.

Tableau thường gán ATTR cho EXCLUDE LOD khi đưa lên shelf vì giá trị ở grain Region được lặp trên các mark Region × Category. Nếu đổi phép tổng hợp sang SUM, bạn có thể cộng nhiều bản sao của cùng một tổng vùng và làm sai grand total. Khi đối chiếu, hãy giữ rõ grain Region của LOD và grain Region × Category của view.

Không cộng cột RegionSales qua tất cả category để ra tổng công ty. North 500 được lặp ba lần và South 200 được lặp hai lần; tổng 1.900 là sai. Để lấy tổng công ty, truy vấn riêng trên RegionSales hoặc dùng một phép tổng hợp không đếm lặp.

## 10. So sánh ba loại LOD với GROUP BY

| Tableau LOD | Mức chi tiết được tính | Mẫu SQL tương ứng |
|---|---|---|
| FIXED CustomerID | CustomerID, độc lập với dimension trong view | GROUP BY CustomerID |
| INCLUDE OrderID trong view Region | Region × OrderID, rồi tổng hợp về Region | CTE GROUP BY Region, OrderID; truy vấn ngoài GROUP BY Region |
| EXCLUDE Category trong view Region × Category | Region, rồi lặp trên các Category | CTE GROUP BY Region, join về kết quả GROUP BY Region, Category |

Không nên hiểu ba biểu thức là ba cú pháp SQL khác nhau theo nghĩa máy móc. Chúng mô tả cách thay đổi grain; truy vấn SQL phải tái tạo đúng grain, filter order và phép tổng hợp cuối của view.

SQL trong bài là truy vấn tham chiếu về ngữ nghĩa. Tableau có thể sinh SQL khác nhau tùy connector, extract/live connection, logical relationships, tối ưu truy vấn và nền tảng cơ sở dữ liệu. Mục tiêu đối soát là tạo cùng tập kết quả tại cùng grain và filter context, không phải tái tạo nguyên văn câu SQL nội bộ Tableau gửi xuống nguồn.

## 11. Đối soát khi LOD bị lặp ở view chi tiết hơn

Một LOD có thể được tính ở grain CustomerID nhưng hiển thị trong view có CustomerID × Category. Khi đó, cùng một customer total có thể lặp ở nhiều category.

Ví dụ C01 có:

- Furniture = 60.
- Technology = 240.
- FIXED Customer Sales = 300.

Nếu view có CustomerID và Category, giá trị 300 có thể xuất hiện trên cả hai mark Furniture và Technology. Cộng hai mark sẽ thành 600, dù customer total thật chỉ là 300.

Khi đối soát, hãy tạo hai kết quả:

1. Bảng LOD ở đúng grain CustomerID để kiểm tra customer total.
2. Bảng ở grain CustomerID × Category để kiểm tra giá trị được lặp như thế nào khi đưa vào view.

SQL minh họa:

```sql
WITH CustomerLOD AS (
    SELECT
        CustomerID,
        SUM(Sales) AS CustomerSales
    FROM FactSales
    GROUP BY CustomerID
),
CustomerCategory AS (
    SELECT
        CustomerID,
        Category,
        SUM(Sales) AS CategorySales
    FROM FactSales
    GROUP BY
        CustomerID,
        Category
)
SELECT
    cc.CustomerID,
    cc.Category,
    cc.CategorySales,
    l.CustomerSales
FROM CustomerCategory AS cc
INNER JOIN CustomerLOD AS l
    ON cc.CustomerID = l.CustomerID
ORDER BY
    cc.CustomerID,
    cc.Category;
```

Để kiểm tra tổng customer, dùng truy vấn CustomerLOD riêng. Không SUM cột CustomerSales trên kết quả đã join với CustomerCategory.

## 12. Cách đối chiếu cùng mức chi tiết trong thực tế

### Bước 1: Ghi lại grain của view

Liệt kê các dimension tạo mark. Ví dụ:

```text
Region × Category
```

Hoặc:

```text
CustomerID
```

Không chỉ ghi tên worksheet. Cần ghi rõ khóa dimension, date part và các trường trên Marks card có tham gia vào level of detail.

### Bước 2: Ghi lại grain của LOD

Ví dụ:

- FIXED CustomerID: một kết quả mỗi khách hàng.
- INCLUDE OrderID trong view Region: một kết quả trung gian mỗi vùng-đơn hàng.
- EXCLUDE Category trong view Region × Category: một kết quả mỗi vùng.

### Bước 3: Ghi rõ filter và vị trí trong order of operations

Với mỗi filter, ghi trường lọc, giá trị được chọn, loại filter, có được Add to Context không và filter áp dụng cho worksheet nào.

### Bước 4: Viết SQL theo cùng thứ tự logic

- Tạo CTE cho dữ liệu cơ sở sau source filters.
- Đặt context filters trước CTE tính FIXED.
- Tạo CTE group-by theo grain LOD.
- Áp dimension filters sau CTE FIXED nếu cần.
- Với INCLUDE/EXCLUDE, áp dimension filters trước CTE group-by tương ứng.
- Group hoặc join về đúng grain của view để so sánh.

### Bước 5: So sánh bằng khóa, không chỉ bằng tổng

So sánh số khóa dimension duy nhất, số dòng kết quả, giá trị từng key, tổng Sales/Profit, số dòng null hoặc không khớp và grand total theo đúng phép tổng hợp.

### Bước 6: Lưu bằng chứng

Lưu workbook/version, ảnh hoặc export crosstab từ Tableau, SQL query, kết quả SQL, filter context và bảng sai lệch. Ghi rõ thời điểm chạy và nguồn dữ liệu.

## 13. Các nguyên nhân làm SQL và Tableau không khớp

### 13.1. Join làm nhân bản fact

Nếu một dòng FactSales nối với nhiều dòng trong dimension hoặc bridge table, Sales có thể bị nhân lên trước khi LOD tính. Kiểm tra tính duy nhất của khóa dimension và cardinality của quan hệ.

Không chỉ kiểm tra tổng sau join. So sánh số dòng fact trước/sau join và số khóa LineID phân biệt.

### 13.2. So sánh khác grain

Không so Tableau một dòng mỗi CustomerID với SQL một dòng mỗi OrderID. Trước tiên phải group SQL về CustomerID hoặc drill Tableau xuống đúng OrderID. Hai bảng phải cùng khóa trước khi so giá trị.

### 13.3. Filter đặt sai vị trí

Nếu Tableau dùng dimension filter nhưng SQL đặt điều kiện vào CTE trước FIXED, SQL sẽ mô phỏng context filter thay vì dimension filter. Kết quả FIXED sẽ khác.

### 13.4. Null và giá trị mặc định

SUM thường bỏ qua NULL, nhưng biểu thức IF, phép join và COALESCE có thể làm thay đổi kết quả. Cần thống nhất:

- NULL có nghĩa là chưa biết hay bằng 0?
- Có giữ dòng không có dimension match không?
- Join là INNER hay LEFT?
- Tableau có hiển thị null member không?

### 13.5. Ngày và múi giờ

Nếu filter ngày trong Tableau dựa trên DateTime hoặc múi giờ, SQL phải dùng cùng ranh giới thời gian. Một giao dịch lúc gần nửa đêm có thể rơi vào ngày khác nếu một hệ thống chuyển UTC còn hệ thống kia dùng giờ địa phương.

### 13.6. Làm tròn và kiểu số

Đừng làm tròn từng dòng trước khi SUM nếu Tableau đang tổng hợp giá trị chưa làm tròn. So sánh ở độ chính xác đủ lớn rồi mới áp dụng định dạng hiển thị.

### 13.7. Row-level security và quyền nguồn

Nếu Tableau kết nối nguồn có row-level security hoặc user filters, SQL chạy bằng tài khoản khác có thể nhìn thấy tập dữ liệu khác. Dùng cùng identity hoặc mô tả rõ phạm vi quyền khi đối soát.

## 14. Mẫu bảng đối soát

| Trường | Nội dung |
|---|---|
| Workbook / Worksheet | Tên và phiên bản |
| LOD expression | Công thức đầy đủ |
| View grain | Các dimension/keys tạo mark |
| LOD grain | Các dimension trong FIXED/INCLUDE/EXCLUDE |
| Filter context | Giá trị filter và loại filter |
| Data source | Nguồn, extract/live và thời điểm cập nhật |
| SQL query | Truy vấn CTE dùng đối chiếu |
| Row count | Số dòng Tableau và SQL |
| Key match | Số khóa khớp, thiếu, thừa |
| Value comparison | Sai lệch theo từng key |
| Grand total | Tổng kiểm soát và cách tổng hợp |
| Conclusion | PASS / INVESTIGATE / FAIL |

Ví dụ tiêu chí:

- PASS: mọi key đều khớp trong sai số cho phép và tổng kiểm soát đúng.
- INVESTIGATE: tổng khớp nhưng có key sai lệch hoặc số dòng khác nhau.
- FAIL: sai grain, thiếu dữ liệu, join nhân bản hoặc tổng sai vượt ngưỡng.

Không đặt ngưỡng sai số chung cho mọi chỉ số. Tiền tệ, số lượng, tỷ lệ và số đo xấp xỉ cần quy tắc riêng được nghiệp vụ phê duyệt.

## 15. Bài thực hành độc lập: đối soát FIXED và INCLUDE với SQL

**Tình huống giả định riêng:** nhóm BI cần xác minh ba worksheet Tableau trên cùng nguồn FactSales ở grain order-line:

1. Customer total bằng FIXED CustomerID.
2. Average Order Value theo Region bằng INCLUDE OrderID.
3. Region total trên từng Category bằng EXCLUDE Category.

### 15.1. Dữ liệu

| LineID | OrderID | CustomerID | Region | Category | Sales |
|---|---|---|---|---|---:|
| L001 | O-101 | C01 | North | Furniture | 60 |
| L002 | O-101 | C01 | North | Technology | 40 |
| L003 | O-102 | C01 | North | Technology | 200 |
| L004 | O-103 | C02 | South | Furniture | 150 |
| L005 | O-104 | C02 | South | Office | 50 |
| L006 | O-105 | C03 | North | Office | 80 |
| L007 | O-106 | C03 | North | Furniture | 120 |

### 15.2. Nhiệm vụ

1. Viết Tableau LOD tính tổng Sales theo CustomerID.
2. Viết SQL GROUP BY CustomerID và đối chiếu từng khách hàng.
3. Tạo dimension filter Category = Furniture; xác định kết quả FIXED customer total.
4. Chuyển Category thành context filter; viết SQL đặt điều kiện vào CTE trước khi group.
5. Tạo AVG INCLUDE OrderID trong view Region.
6. Viết SQL hai bước để group theo Region × OrderID rồi lấy AVG ở grain Region.
7. Tạo EXCLUDE Category trong view Region × Category.
8. Viết SQL tính CategorySales và RegionSales riêng rồi join về cùng grain.
9. Giải thích vì sao cộng RegionSales trên từng Category sẽ đếm lặp.
10. Lập bảng so sánh số dòng, khóa và giá trị Tableau/SQL.

### 15.3. Gợi ý tự đối chiếu

**FIXED theo khách hàng**

| CustomerID | CustomerSales |
|---|---:|
| C01 | 300 |
| C02 | 200 |
| C03 | 200 |

**FIXED sau dimension filter Category = Furniture**

| CustomerID | VisibleCategorySales | FixedCustomerSales |
|---|---:|---:|
| C01 | 60 | 300 |
| C02 | 150 | 200 |
| C03 | 120 | 200 |

**FIXED sau context filter Category = Furniture**

| CustomerID | FixedCustomerSales |
|---|---:|
| C01 | 60 |
| C02 | 150 |
| C03 | 120 |

**INCLUDE OrderID – Average Order Value**

| Region | AverageOrderValue | RegionSales |
|---|---:|---:|
| North | 125 | 500 |
| South | 100 | 200 |

**EXCLUDE Category – Region total trên từng Category**

| Region | Category | CategorySales | RegionSales |
|---|---|---:|---:|
| North | Furniture | 180 | 500 |
| North | Technology | 240 | 500 |
| North | Office | 80 | 500 |
| South | Furniture | 150 | 200 |
| South | Office | 50 | 200 |

## 16. Lỗi thường gặp

| Lỗi | Hậu quả | Cách xử lý |
|---|---|---|
| So Tableau ở grain Customer với SQL ở grain Order | Không thể đối chiếu từng dòng | Group SQL về CustomerID |
| Đặt dimension filter trước CTE FIXED | SQL mô phỏng context filter thay vì dimension filter | Tính FIXED trước, lọc dimension ở truy vấn ngoài |
| Quên context filter trước FIXED | SQL không phản ánh đúng Tableau | Đưa context filter vào CTE dữ liệu cơ sở |
| Dùng INCLUDE nhưng SQL chỉ group theo Region | Thiếu OrderID ở grain trung gian | Group theo Region × OrderID rồi aggregate về Region |
| Dùng EXCLUDE nhưng SQL group theo Region × Category | Không loại Category khỏi grain LOD | Group riêng theo Region rồi join lại |
| Cộng LOD bị lặp trên nhiều mark | Tổng bị nhân lên | Đối chiếu tại grain LOD hoặc dùng giá trị duy nhất tại mark |
| Join dimension không duy nhất | Sales bị nhân bản | Kiểm tra khóa và cardinality trước join |
| Chỉ so grand total | Bỏ sót sai lệch bù trừ giữa các key | So từng key và row count |
| Dùng INNER JOIN khi cần giữ dòng không có match | Mất dòng null/unmatched | Xem xét LEFT JOIN và quy tắc null |
| Làm tròn trước khi tổng hợp | Sai lệch tổng | So số chưa làm tròn |

## 17. Checklist trước khi xác nhận LOD

- [ ] Đã ghi grain của bảng nguồn.
- [ ] Đã ghi các dimension tạo mark trong Tableau view.
- [ ] Đã xác định grain của LOD expression.
- [ ] Đã phân loại từng filter theo Tableau order of operations.
- [ ] FIXED được tính sau source/context filters và trước dimension filters.
- [ ] INCLUDE/EXCLUDE được đối chiếu sau dimension filters.
- [ ] SQL dùng CTE hoặc subquery để thể hiện đúng thứ tự logic.
- [ ] SQL GROUP BY đúng các khóa của LOD.
- [ ] Kết quả SQL cuối có cùng grain với view Tableau.
- [ ] Đã kiểm tra số dòng và khóa phân biệt.
- [ ] Đã kiểm tra join có nhân bản fact hay không.
- [ ] Đã kiểm tra null, zero, ngày, múi giờ và làm tròn.
- [ ] Đã so từng key, không chỉ so grand total.
- [ ] Đã kiểm tra trường hợp LOD lặp trên view chi tiết hơn.
- [ ] Đã lưu Tableau workbook, SQL và biên bản đối soát.

## 18. Tài liệu tham khảo

- Tableau Help: [Level of Detail Expressions](https://help.tableau.com/current/pro/desktop/en-us/calculations_calculatedfields_lod.htm)
- Tableau Help: [How Level of Detail Expressions Work](https://help.tableau.com/current/pro/desktop/en-us/calculations_calculatedfields_lod_overview.htm)
- Tableau Help: [LOD Expressions and Aggregation](https://help.tableau.com/current/pro/desktop/en-us/calculations_calculatedfields_lod_replication.htm)
- Tableau Help: [Order of Operations](https://help.tableau.com/current/pro/desktop/en-us/order_of_operations.htm)

**Kết luận:** Đối soát LOD bằng SQL chỉ đáng tin khi hai bên dùng cùng tập dữ liệu, cùng thứ tự filter và cùng grain. FIXED thường tương ứng với một phép group-by độc lập với dimension của view; INCLUDE bổ sung dimension vào grain trung gian rồi tổng hợp về view; EXCLUDE bỏ dimension khỏi grain view. Hãy dùng CTE để thể hiện rõ thứ tự lọc, so sánh từng khóa và kiểm tra dòng bị lặp trước khi xác nhận tổng. Một grand total khớp chưa đủ chứng minh LOD đúng.
