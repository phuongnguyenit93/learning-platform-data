# Đếm khách hàng duy nhất mua nhiều nhóm sản phẩm bằng DISTINCTCOUNT

## 1. Bài toán kinh doanh

Một nhà bán lẻ muốn biết có bao nhiêu khách hàng đã mua sản phẩm thuộc từ hai nhóm sản phẩm (*Category*) trở lên trong kỳ đang xem. Chỉ tiêu này giúp đánh giá mức độ mua chéo nhóm hàng, tìm khách hàng có tiềm năng mua thêm và theo dõi hiệu quả bán kèm.

Điều kiện cần được xác định rõ: một khách hàng được tính **một lần** nếu trong ngữ cảnh lọc hiện tại họ đã mua sản phẩm thuộc ít nhất hai Category khác nhau. Mua nhiều SKU trong cùng một Category vẫn chỉ là một nhóm. Ví dụ, khách mua bàn phím và chuột đều thuộc Accessories thì chưa được tính là khách mua nhiều nhóm; nếu họ còn mua màn hình thuộc Displays thì được tính.

Trong chương **Mẫu tính DAX** của module **BUSINESS_INTELLIGENCE**, bài này xây dựng measure dùng DISTINCTCOUNT để đếm Category đã mua theo từng khách hàng, sau đó đếm số CustomerKey thỏa ngưỡng từ hai nhóm. Bài cũng làm rõ cách filter context từ slicer ảnh hưởng kết quả, vì sao một công thức nhìn có vẻ đúng có thể đếm sai trong mô hình sao, và cách kiểm tra bằng bảng chi tiết trước khi đưa KPI lên dashboard.

Trong công việc xây dựng hệ thống báo cáo phục vụ quyết định kinh doanh, chuẩn hóa chỉ số và mô hình dữ liệu là điều kiện để KPI có thể giải thích và đối soát. Measure này là một mẫu tính cho báo cáo Power BI: định nghĩa đúng đơn vị đếm, tôn trọng phạm vi lọc và kiểm tra số liệu trước khi sử dụng trên bảng điều khiển.

Sau bài học, bạn có thể:

- Phân biệt số SKU, số dòng giao dịch và số Category duy nhất.
- Tính số Category mà mỗi khách hàng đã mua trong filter context hiện tại.
- Đếm mỗi khách hàng đủ điều kiện đúng một lần bằng CustomerKey.
- Dùng DISTINCTCOUNT, VALUES, FILTER, CALCULATE và TREATAS đúng vai trò.
- Giải thích tác động của slicer Category và Date lên chỉ tiêu.
- Phát hiện các lỗi do đếm SKU thay cho Category hoặc do hướng lọc một chiều.

## 2. Định nghĩa chỉ tiêu và phạm vi lọc

Tên chỉ tiêu: **Khách hàng mua từ hai nhóm sản phẩm trở lên**.

Định nghĩa:

\[
\text{Customer Count}_{2+}
=
\#\{c:\text{Distinct Category Purchased}(c)\geq 2\}
\]

Trong đó:

- Khách hàng được nhận diện bằng CustomerKey, không dùng tên hiển thị vì tên có thể trùng hoặc thay đổi.
- Category được lấy từ danh mục sản phẩm chuẩn trong DimProduct.
- Một Category chỉ được tính một lần cho mỗi khách hàng, dù khách mua nhiều SKU hoặc nhiều giao dịch trong Category đó.
- Chỉ tính giao dịch có trong FactSales và thỏa filter context hiện tại.
- Nếu một khách chưa có giao dịch phù hợp trong kỳ, số Category đã mua là 0 và khách không đủ điều kiện.

### 2.1. Filter context của chỉ tiêu

Measure sẽ phản ánh những bộ lọc đang áp dụng, ví dụ:

- Slicer ngày giới hạn các giao dịch trong kỳ.
- Slicer Category giới hạn những nhóm sản phẩm được xét.
- Slicer kênh bán, cửa hàng hoặc khu vực (nếu mô hình có) tiếp tục giới hạn các dòng fact.
- Filter của visual có thể giới hạn khách hàng hoặc sản phẩm.

Vì vậy, “mua nhiều nhóm” ở đây nghĩa là mua ít nhất hai Category **trong tập giao dịch còn lại sau khi áp dụng các bộ lọc**. Nếu chọn duy nhất một Category trên slicer, không khách nào có thể đạt ngưỡng hai Category trong ngữ cảnh đó. Nếu yêu cầu kinh doanh muốn bỏ qua slicer Category khi xét điều kiện, cần dùng một biến thể measure khác; bài sẽ trình bày ở mục 9.

## 3. Bộ dữ liệu thực hành

Tạo mô hình sao gồm DimCustomer, DimProduct, DimDate và FactSales. Grain của FactSales là **một hàng cho mỗi dòng sản phẩm trong một đơn hàng**. SalesAmount là doanh thu của dòng hàng, đơn vị VND.

### 3.1. DimCustomer

| CustomerKey | CustomerName |
|---|---|
| C01 | An |
| C02 | Bình |
| C03 | Chi |
| C04 | Dũng |
| C05 | Hà |

Hà chưa có giao dịch trong fixture. Bản ghi này giúp kiểm tra measure có tự loại khách chưa mua hay không.

### 3.2. DimProduct

| ProductKey | ProductName | Category |
|---|---|---|
| P01 | Keyboard | Accessories |
| P02 | Mouse | Accessories |
| P03 | Monitor | Displays |
| P04 | Laptop | Computers |
| P05 | Headset | Accessories |

### 3.3. DimDate

| DateKey | Date |
|---:|---|
| 20260101 | 2026-01-01 |
| 20260102 | 2026-01-02 |

### 3.4. FactSales

| SalesLineID | OrderID | DateKey | CustomerKey | ProductKey | Qty | SalesAmount |
|---|---|---:|---|---|---:|---:|
| S001 | O101 | 20260101 | C01 | P01 | 1 | 200.000 |
| S002 | O102 | 20260102 | C01 | P03 | 1 | 300.000 |
| S003 | O103 | 20260101 | C01 | P02 | 1 | 100.000 |
| S004 | O104 | 20260101 | C02 | P01 | 1 | 200.000 |
| S005 | O105 | 20260102 | C02 | P05 | 1 | 120.000 |
| S006 | O106 | 20260101 | C03 | P03 | 1 | 300.000 |
| S007 | O107 | 20260102 | C03 | P04 | 1 | 500.000 |
| S008 | O108 | 20260102 | C03 | P04 | 1 | 250.000 |
| S009 | O109 | 20260101 | C04 | P04 | 1 | 500.000 |
| S010 | O110 | 20260102 | C04 | P04 | 1 | 250.000 |

Fixture có 10 dòng giao dịch, 10 đơn và 4 khách hàng đã mua. Hà (C05) không có dòng trong FactSales.

### 3.5. Kết quả Category theo từng khách hàng

| Customer | SKU đã mua | Category duy nhất | Số Category | Đạt ngưỡng 2+? |
|---|---|---|---:|---|
| An (C01) | P01, P02, P03 | Accessories, Displays | 2 | Có |
| Bình (C02) | P01, P05 | Accessories | 1 | Không |
| Chi (C03) | P03, P04 | Displays, Computers | 2 | Có |
| Dũng (C04) | P04 | Computers | 1 | Không |
| Hà (C05) | Không có | Không có | 0 | Không |

Lưu ý hai trường hợp dễ nhầm:

- An mua ba SKU nhưng chỉ có hai Category.
- Bình mua hai SKU khác nhau nhưng cả hai đều thuộc Accessories, nên chỉ có một Category.

Kết quả KPI kỳ vọng trên toàn bộ dữ liệu là **2 khách hàng**: An và Chi.

### 3.6. Tổng kiểm soát dữ liệu

| Chỉ tiêu | Kết quả |
|---|---:|
| Số dòng FactSales | 10 |
| Số khách hàng có giao dịch | 4 |
| Số khách hàng trong DimCustomer | 5 |
| Doanh thu Accessories | 620.000 VND |
| Doanh thu Displays | 600.000 VND |
| Doanh thu Computers | 1.500.000 VND |
| Tổng doanh thu | 2.720.000 VND |

## 4. Tạo mô hình và quan hệ

Trong Power BI Model view, tạo ba quan hệ Active, One-to-many, Cross filter direction = Single:

| Bảng phía 1 | Khóa | Bảng phía nhiều | Khóa |
|---|---|---|---|
| DimCustomer | CustomerKey | FactSales | CustomerKey |
| DimProduct | ProductKey | FactSales | ProductKey |
| DimDate | DateKey | FactSales | DateKey |

CustomerKey, ProductKey và DateKey phải duy nhất ở dimension. Khóa tương ứng trong FactSales được phép lặp. Các slicer Category và Date lọc FactSales qua quan hệ dimension-to-fact.

~~~mermaid
flowchart TB
    C["DimCustomer<br/>1 row per customer"]
    P["DimProduct<br/>1 row per product<br/>Category"]
    D["DimDate<br/>1 row per date"]
    F["FactSales<br/>1 row per sales line"]
    C -->|"CustomerKey 1 → *"| F
    P -->|"ProductKey 1 → *"| F
    D -->|"DateKey 1 → *"| F
~~~

Không tạo quan hệ trực tiếp giữa DimCustomer và DimProduct. Với hướng Single, Customer lọc FactSales và Product cũng lọc FactSales; nhưng Customer không lọc ngược Product. Đây là lý do công thức cần đưa tập ProductKey đã mua trở lại DimProduct bằng TREATAS khi muốn đếm Category theo khách hàng.

## 5. Đếm Category đã mua cho một khách hàng

Trước tiên tạo measure tổng doanh thu để dùng trong báo cáo:

~~~dax
Sales Amount =
SUM ( FactSales[SalesAmount] )
~~~

Tiếp theo tạo measure đếm Category duy nhất của khách hàng trong filter context hiện tại:

~~~dax
Categories Purchased =
VAR ProductKeysForCustomer =
    CALCULATETABLE (
        VALUES ( FactSales[ProductKey] )
    )
VAR CategoryCount =
    CALCULATE (
        DISTINCTCOUNT ( DimProduct[Category] ),
        TREATAS (
            ProductKeysForCustomer,
            DimProduct[ProductKey]
        )
    )
RETURN
    COALESCE ( CategoryCount, 0 )
~~~

### 5.1. Đọc từng bước

| Thành phần | Vai trò |
|---|---|
| VALUES(FactSales[ProductKey]) | Lấy tập ProductKey phân biệt trong các dòng fact còn lại. |
| CALCULATETABLE(...) | Đánh giá tập ProductKey trong filter context hiện tại; khi measure được gọi từ ngữ cảnh hàng của khách, context transition giúp áp dụng CustomerKey hiện tại. |
| TREATAS(...) | Áp dụng tập ProductKey đã mua lên DimProduct[ProductKey] như một bộ lọc ảo. |
| DISTINCTCOUNT(DimProduct[Category]) | Đếm số Category khác nhau của các sản phẩm thuộc tập ProductKey đó. |
| COALESCE(..., 0) | Hiển thị 0 khi khách không có Category phù hợp, thay vì BLANK. |

Vì quan hệ Customer → FactSales là Single, lọc C01 không tự lọc ngược DimProduct. ProductKeysForCustomer lấy đúng các sản phẩm của C01 từ fact; TREATAS chuyển danh sách khóa đó sang DimProduct để DISTINCTCOUNT đếm Category tương ứng.

### 5.2. Kiểm tra measure theo khách hàng

Tạo Table visual gồm:

- DimCustomer[CustomerName]
- [Categories Purchased]
- [Sales Amount]

Kết quả mong đợi khi không chọn slicer:

| Customer | Categories Purchased | Sales Amount |
|---|---:|---:|
| An | 2 | 600.000 |
| Bình | 1 | 320.000 |
| Chi | 2 | 1.050.000 |
| Dũng | 1 | 750.000 |
| Hà | 0 | (blank) |

Nếu bật Show items with no data, Hà vẫn xuất hiện với Categories Purchased = 0. Nếu tắt, Power BI có thể ẩn Hà vì measure doanh thu trả BLANK.

## 6. Đếm số khách hàng có từ hai Category trở lên

Sau khi có measure [Categories Purchased], tạo measure KPI:

~~~dax
Customers Buying 2+ Categories =
COUNTROWS (
    FILTER (
        VALUES ( DimCustomer[CustomerKey] ),
        CALCULATE ( [Categories Purchased] ) >= 2
    )
)
~~~

Measure thực hiện ba việc:

1. VALUES(DimCustomer[CustomerKey]) tạo danh sách CustomerKey duy nhất đang có trong filter context.
2. FILTER duyệt từng CustomerKey; CALCULATE chuyển row context của khách hiện tại thành filter context để tính [Categories Purchased] cho đúng khách đó.
3. COUNTROWS đếm số khách có CategoryCount lớn hơn hoặc bằng 2.

Kết quả trên toàn bộ fixture là **2**. Mỗi CustomerKey chỉ xuất hiện một lần trong VALUES, nên mỗi khách đủ điều kiện được đếm đúng một lần dù có nhiều đơn, nhiều dòng hàng hoặc nhiều SKU trong cùng Category.

### 6.1. Measure đánh dấu khách đủ điều kiện

Để giải thích kết quả trong Table visual, có thể tạo measure:

~~~dax
Customer Buys 2+ Categories Flag =
IF (
    [Categories Purchased] >= 2,
    1,
    0
)
~~~

Kết quả:

| Customer | Categories Purchased | Flag |
|---|---:|---:|
| An | 2 | 1 |
| Bình | 1 | 0 |
| Chi | 2 | 1 |
| Dũng | 1 | 0 |
| Hà | 0 | 0 |

Tổng Flag trên các dòng khách hàng là 2. Tuy nhiên, KPI tổng chính vẫn nên dùng Customers Buying 2+ Categories để thể hiện rõ việc đếm CustomerKey duy nhất trong ngữ cảnh hiện tại.

## 7. Vì sao không đếm trực tiếp Category trong DimProduct?

Một công thức trông có vẻ hợp lý nhưng sai trong mô hình sao:

~~~dax
Customers 2+ Categories (Incorrect) =
COUNTROWS (
    FILTER (
        VALUES ( DimCustomer[CustomerKey] ),
        CALCULATE (
            DISTINCTCOUNT ( DimProduct[Category] )
        ) >= 2
    )
)
~~~

Khi FILTER duyệt CustomerKey, CALCULATE chuyển khách hiện tại thành filter context. Nhưng quan hệ Single chỉ truyền lọc từ DimCustomer xuống FactSales; bộ lọc không đi ngược từ FactSales lên DimProduct. Vì vậy, DISTINCTCOUNT(DimProduct[Category]) có thể nhìn thấy cả ba Category trong DimProduct cho mỗi khách. Công thức có thể đếm cả khách không mua hàng.

Để đếm Category đã mua, cần giới hạn DimProduct bằng các ProductKey thực sự có trong FactSales của khách đó. Measure [Categories Purchased] làm điều này bằng TREATAS.

### 7.1. Đừng nhầm số SKU với số Category

Một công thức khác cũng sai với yêu cầu kinh doanh:

~~~dax
Customers Buying 2+ Products (Different KPI) =
COUNTROWS (
    FILTER (
        VALUES ( DimCustomer[CustomerKey] ),
        CALCULATE (
            DISTINCTCOUNT ( FactSales[ProductKey] )
        ) >= 2
    )
)
~~~

Measure này đếm khách mua ít nhất hai ProductKey khác nhau, không phải hai Category. Bình mua P01 và P05, tức hai SKU nhưng chỉ thuộc Accessories; Bình sẽ bị tính nhầm nếu dùng measure này cho KPI nhiều nhóm sản phẩm.

| Customer | Distinct ProductKey | Distinct Category |
|---|---:|---:|
| An | 3 | 2 |
| Bình | 2 | 1 |
| Chi | 2 | 2 |
| Dũng | 1 | 1 |
| Hà | 0 | 0 |

Đếm số dòng giao dịch, số đơn, số SKU và số Category là bốn câu hỏi khác nhau. Hãy đặt tên measure đúng với đơn vị được đếm.

## 8. Slicer thay đổi kết quả như thế nào?

Measure ở mục 6 tôn trọng filter context hiện tại. Slicer Category lọc DimProduct rồi truyền tới FactSales. Slicer Date lọc DimDate rồi truyền tới FactSales. Tập ProductKey dùng trong [Categories Purchased] vì thế chỉ gồm các sản phẩm còn lại sau khi áp dụng các bộ lọc.

### 8.1. Chọn Category

| Lựa chọn Category | Khách đủ điều kiện | Kết quả |
|---|---|---:|
| Tất cả | An, Chi | 2 |
| Chỉ Accessories | Không có | 0 |
| Accessories + Displays | An | 1 |
| Displays + Computers | Chi | 1 |
| Accessories + Computers | Không có | 0 |

Khi chỉ chọn Accessories, dù Bình mua hai SKU P01 và P05, cả hai vẫn thuộc một Category. Khi chọn Accessories + Displays, An có giao dịch ở cả hai nhóm nên được tính; Chi chỉ có Displays trong phạm vi lựa chọn nên không được tính.

### 8.2. Chọn Date

| Lựa chọn Date | Category khách đã mua trong phạm vi ngày | Khách đủ điều kiện |
|---|---|---:|
| Cả 01/01 và 02/01 | An: 2; Chi: 2 | 2 |
| Chỉ 01/01 | An: Accessories; Bình: Accessories; Chi: Displays; Dũng: Computers | 0 |
| Chỉ 02/01 | An: Displays; Bình: Accessories; Chi: Computers; Dũng: Computers | 0 |

Kết quả cho thấy chỉ tiêu được tính theo kỳ đang chọn, không phải lịch sử mua hàng mọi thời điểm. Nếu nghiệp vụ cần “đã từng mua nhiều nhóm trong toàn bộ lịch sử”, phải xác định rõ measure có bỏ bộ lọc ngày hay không.

### 8.3. Slicer không phải bộ lọc duy nhất

Ngoài slicer, filter cấp report, page, visual, hàng/cột của Matrix và tương tác từ visual khác cũng tham gia filter context. Nếu đặt CustomerName trên Rows, mỗi dòng khách hàng tạo ngữ cảnh khách riêng; KPI tổng trên Card lại tính trên toàn bộ tập khách đang được lọc. Hai visual có thể hiển thị giá trị khác nhau mà không mâu thuẫn.

## 9. Khi nào cần bỏ qua slicer Category?

Có hai cách hiểu hợp lệ cho yêu cầu “đếm khách hàng mua nhiều nhóm”:

- **Theo nhóm đang chọn:** chỉ tính các Category còn lại trong filter context. Đây là measure chuẩn ở mục 6.
- **Theo toàn bộ nhóm trong kỳ:** bỏ riêng bộ lọc Category khi xác định các nhóm khách đã mua, nhưng vẫn giữ Date, Customer, Channel và các bộ lọc khác.

Nếu dashboard có slicer Category để lọc doanh thu nhưng KPI khách mua chéo phải luôn xét tất cả Category trong kỳ, tạo measure biến thể:

~~~dax
Categories Purchased All Categories =
VAR ProductKeysForCustomer =
    CALCULATETABLE (
        VALUES ( FactSales[ProductKey] ),
        REMOVEFILTERS ( DimProduct[Category] )
    )
VAR CategoryCount =
    CALCULATE (
        DISTINCTCOUNT ( DimProduct[Category] ),
        REMOVEFILTERS ( DimProduct[Category] ),
        TREATAS (
            ProductKeysForCustomer,
            DimProduct[ProductKey]
        )
    )
RETURN
    COALESCE ( CategoryCount, 0 )
~~~

Sau đó dùng [Categories Purchased All Categories] trong công thức đếm khách thay cho [Categories Purchased]. Measure này bỏ filter Category ở cả lúc lấy ProductKey và lúc đếm Category; các filter ngày và khách hàng vẫn được giữ. Nếu slicer khác trên DimProduct (ví dụ Brand) còn hoạt động, filter đó vẫn có thể giới hạn tập sản phẩm.

Chỉ dùng biến thể này khi định nghĩa KPI yêu cầu bỏ qua Category slicer. Nếu không ghi rõ, người đọc có thể hiểu nhầm tại sao chọn một Category nhưng KPI vẫn báo khách đã mua nhiều nhóm.

## 10. Trình bày KPI và kiểm tra trong báo cáo

Một trang kiểm tra nên có:

- Card [Customers Buying 2+ Categories].
- Table theo CustomerName, [Categories Purchased], [Customer Buys 2+ Categories Flag] và [Sales Amount].
- Slicer DimProduct[Category].
- Slicer DimDate[Date].
- Card [Sales Amount] để quan sát doanh thu theo cùng filter context.

### 10.1. Định dạng KPI

Measure trả về số khách nguyên, không phải phần trăm hay doanh thu. Đặt format Whole number, không dùng đơn vị tiền tệ. Nếu muốn hiển thị tỷ lệ khách mua nhiều Category trên tổng khách có mua hàng, tạo một measure riêng:

~~~dax
Purchasing Customers =
DISTINCTCOUNT ( FactSales[CustomerKey] )

Customers Buying 2+ Category Rate =
DIVIDE (
    [Customers Buying 2+ Categories],
    [Purchasing Customers]
)
~~~

Trên toàn bộ fixture, Purchasing Customers = 4, Customers Buying 2+ Categories = 2, tỷ lệ = **50%**. Không dùng COUNTROWS(DimCustomer) làm mẫu số nếu muốn tỷ lệ trên khách có mua hàng, vì DimCustomer có cả Hà chưa phát sinh giao dịch.

### 10.2. Đừng cộng KPI ở từng Category

Một khách có thể mua nhiều Category nên xuất hiện trong nhiều nhóm khi phân tích theo Category. Ví dụ An xuất hiện ở Accessories và Displays; Chi xuất hiện ở Displays và Computers. Nếu đếm khách đủ điều kiện theo từng Category rồi cộng các dòng, một khách có thể bị tính nhiều lần.

KPI tổng phải được tính lại trong filter context của tổng, không cộng số đếm khách từ từng Category. DISTINCTCOUNT giúp đếm Category duy nhất cho mỗi khách; VALUES(CustomerKey) giúp đếm mỗi khách một lần ở cấp tổng.

## 11. Các trường hợp dữ liệu cần kiểm soát

### 11.1. Category bị trống

DISTINCTCOUNT có thể tính BLANK như một giá trị phân biệt. Nếu sản phẩm thiếu Category, khách mua một Category hợp lệ và một sản phẩm thiếu Category có thể bị tính thành hai giá trị. Cần chuẩn hóa Category ở DimProduct. Chỉ gán “Unknown” như một nhóm hợp lệ nếu định nghĩa kinh doanh chủ ý coi đó là một nhóm; nếu không, loại các sản phẩm chưa phân loại khỏi KPI bằng điều kiện rõ ràng hoặc sửa dữ liệu nguồn trước khi tính.

Không để BLANK vô tình trở thành một Category hợp lệ nếu định nghĩa kinh doanh chỉ tính nhóm sản phẩm đã được phân loại.

### 11.2. Khóa khách hàng không hợp lệ

- CustomerKey phải ổn định và duy nhất trong DimCustomer.
- Dòng FactSales có CustomerKey không khớp dimension cần được báo cáo như orphan key hoặc gán Unknown member theo quy tắc.
- Không dùng CustomerName làm khóa vì hai khách có thể trùng tên.
- Nếu khách hàng được hợp nhất hoặc đổi mã, cần ánh xạ lịch sử theo quy tắc master data để tránh đếm một người thành hai CustomerKey.

### 11.3. Giao dịch trùng và nhiều dòng cùng sản phẩm

DISTINCTCOUNT(DimProduct[Category]) không tăng chỉ vì khách mua thêm một dòng hàng hoặc thêm một đơn trong cùng Category. Tuy nhiên, giao dịch trùng vẫn có thể làm sai doanh thu và số lượng; cần kiểm tra khóa dòng giao dịch riêng. Không xóa duplicate trong DAX để che lỗi dữ liệu nguồn.

### 11.4. RLS và quyền xem dữ liệu

Measure được tính trên dữ liệu mà người dùng được phép nhìn thấy theo Row-Level Security. Nếu một vai trò chỉ được xem một phần khách hàng hoặc sản phẩm, kết quả khách mua nhiều Category sẽ phản ánh phần dữ liệu được cấp quyền. Hãy kiểm thử measure bằng **View as role** và xác nhận định nghĩa KPI có phù hợp với phạm vi dữ liệu của vai trò đó.

## 12. Hiệu năng và khả năng bảo trì

- **Dùng khóa thay cho tên:** lặp trên CustomerKey để mỗi khách được định danh duy nhất.
- **Giữ mô hình sao:** Dimension lọc FactSales theo Single; tránh bật Both chỉ để làm Customer lọc ngược Product.
- **Tách measure theo ý nghĩa:** [Categories Purchased] dùng để kiểm tra từng khách; [Customers Buying 2+ Categories] dùng làm KPI tổng.
- **Không lặp logic khó đọc:** gọi measure [Categories Purchased] trong công thức đếm khách để dễ kiểm thử và bảo trì.
- **Kiểm tra kích thước tập khách:** FILTER(VALUES(CustomerKey), ...) phải đánh giá theo số khách trong filter context; với mô hình lớn, kiểm tra hiệu năng bằng Performance Analyzer và DAX Studio nếu có.
- **Không tính trên toàn bộ lịch sử ngoài ý muốn:** xác định rõ bộ lọc ngày và Category được giữ hay bỏ.
- **Giữ Category chuẩn hóa:** tránh nhiều nhãn khác nhau do khoảng trắng, viết hoa/thường hoặc mã nhóm không thống nhất.

Nếu dữ liệu rất lớn, có thể cân nhắc tạo bảng tổng hợp CustomerKey–CategoryKey ở ETL/warehouse với một dòng cho mỗi cặp khách hàng và Category trong kỳ phân tích. Khi đó measure có thể đếm cặp đã chuẩn hóa. Chỉ tạo bảng tổng hợp khi đã xác định grain, thời gian làm mới và cách xử lý slicer; bảng tổng hợp không được làm mất khả năng lọc theo những chiều mà báo cáo cần.

## 13. Ma trận kiểm thử

Chạy các ca dưới đây trên fixture ở mục 3. Xóa lựa chọn slicer trước mỗi test trừ khi test yêu cầu kết hợp.

| Test | Thiết lập | Kết quả mong đợi |
|---|---|---|
| T01 — Baseline | Không chọn slicer | 2 khách: An và Chi. |
| T02 — Customer detail | Hiển thị Categories Purchased theo khách | An 2; Bình 1; Chi 2; Dũng 1; Hà 0. |
| T03 — Same category, multiple SKUs | Chỉ xem Bình | Categories Purchased = 1, không đủ điều kiện. |
| T04 — Multiple categories | Chỉ xem An | Categories Purchased = 2, đủ điều kiện. |
| T05 — No transactions | Chỉ xem Hà | Categories Purchased = 0; không được đếm. |
| T06 — Category slicer | Chỉ Accessories | 0 khách mua từ hai Category trong phạm vi chọn. |
| T07 — Category multi-select | Accessories + Displays | 1 khách: An. |
| T08 — Category multi-select | Displays + Computers | 1 khách: Chi. |
| T09 — Date slicer | Chỉ 2026-01-01 | 0 khách đủ điều kiện. |
| T10 — Date slicer | Chỉ 2026-01-02 | 0 khách đủ điều kiện. |
| T11 — Full period | Cả hai ngày | 2 khách đủ điều kiện. |
| T12 — Distinct customers | Không chọn slicer | 4 khách có giao dịch; 5 khách trong dimension. |
| T13 — Revenue control | Không chọn slicer | 2.720.000 VND. |
| T14 — Category totals | Không chọn slicer | Accessories 620.000; Displays 600.000; Computers 1.500.000 VND. |
| T15 — All-category variant | Chọn một Category nhưng dùng measure bỏ qua Category slicer | Kết quả vẫn xét các Category trong kỳ; phải khớp định nghĩa KPI đã công bố. |

## 14. Bài tập thực hành

Dùng năm khách hàng C01–C05, năm sản phẩm P01–P05, hai ngày và mười dòng FactSales trong mục 3. Mỗi khách được định danh bằng CustomerKey; mỗi sản phẩm có đúng một Category. Ngưỡng KPI là ít nhất hai Category duy nhất trong filter context hiện tại.

**Yêu cầu:**

1. Tính số Category duy nhất An, Bình, Chi, Dũng và Hà đã mua.
2. Viết measure Categories Purchased dùng DISTINCTCOUNT và TREATAS.
3. Viết measure đếm CustomerKey có từ hai Category trở lên.
4. Giải thích vì sao Bình không đủ điều kiện dù mua hai ProductKey.
5. Giải thích vì sao DISTINCTCOUNT(DimProduct[Category]) trực tiếp trong vòng lặp khách có thể trả cùng một số Category cho mọi khách trong mô hình Single.
6. Tính kết quả khi slicer chỉ chọn Accessories.
7. Tính kết quả khi chọn Accessories + Displays.
8. Tính kết quả khi chỉ chọn ngày 2026-01-01.
9. Phân biệt measure theo filter context hiện tại với biến thể bỏ qua Category slicer.
10. Nêu cách kiểm soát BLANK Category để không đếm nhầm thành một nhóm sản phẩm.

### Đáp án tự đối chiếu

| Câu | Kết quả |
|---|---|
| 1 | An 2; Bình 1; Chi 2; Dũng 1; Hà 0. |
| 2 | Lấy ProductKey trong FactSales theo filter context của khách, dùng TREATAS áp khóa lên DimProduct rồi DISTINCTCOUNT(DimProduct[Category]). |
| 3 | COUNTROWS(FILTER(VALUES(DimCustomer[CustomerKey]), CALCULATE([Categories Purchased]) >= 2)). |
| 4 | P01 và P05 đều thuộc Accessories; hai SKU chỉ là một Category. |
| 5 | Quan hệ Single chỉ truyền Customer xuống FactSales, không lọc ngược DimProduct; cần chuyển tập ProductKey đã mua qua TREATAS. |
| 6 | 0 khách vì trong Accessories chỉ có một Category. |
| 7 | 1 khách: An. |
| 8 | 0 khách; mỗi khách trong ngày này chỉ mua một Category. |
| 9 | Measure chuẩn tôn trọng slicer Category; biến thể dùng REMOVEFILTERS để bỏ riêng Category filter khi tính số nhóm đã mua. |
| 10 | Chuẩn hóa thành Unknown theo quy tắc hoặc loại BLANK khỏi phép đếm bằng điều kiện tường minh; không để BLANK vô tình được tính là Category thứ hai. |

## 15. Checklist và ghi nhớ

- [ ] Định nghĩa rõ “nhiều nhóm” là từ hai Category duy nhất trở lên.
- [ ] Đếm theo CustomerKey, không đếm theo CustomerName.
- [ ] Phân biệt ProductKey (SKU) với Category.
- [ ] Đếm Category theo các ProductKey thực sự có trong FactSales của từng khách.
- [ ] Dùng DISTINCTCOUNT để loại lặp Category do nhiều đơn hoặc nhiều dòng giao dịch.
- [ ] Dùng VALUES(CustomerKey) và COUNTROWS để mỗi khách đủ điều kiện chỉ được tính một lần.
- [ ] Hiểu context transition khi gọi measure trong FILTER.
- [ ] Xác định slicer Category/Date có được giữ trong định nghĩa KPI hay không.
- [ ] Kiểm soát Category BLANK, orphan key và khách chưa có giao dịch.
- [ ] Đối soát kết quả với bảng chi tiết theo từng khách trước khi phát hành.

Để đếm khách hàng mua từ hai nhóm sản phẩm trở lên, trước hết phải tính số Category duy nhất mà từng khách đã mua trong filter context hiện tại. Trong mô hình sao có quan hệ Single, Customer lọc FactSales nhưng không lọc ngược DimProduct; vì vậy cần lấy tập ProductKey từ fact theo từng khách và dùng TREATAS để áp tập khóa đó lên DimProduct trước khi gọi DISTINCTCOUNT trên Category. Sau đó, duyệt VALUES(CustomerKey) và đếm khách có CategoryCount từ hai trở lên. Cách làm này loại việc đếm lặp do nhiều giao dịch, phân biệt đúng nhiều SKU với nhiều Category và cho kết quả có thể kiểm tra bằng bảng chi tiết, slicer và các tổng đối soát.
