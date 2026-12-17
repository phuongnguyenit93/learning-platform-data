# Lần theo bộ lọc qua quan hệ giữa bảng sản phẩm và bảng bán hàng

## Mục tiêu học tập

Sau bài học này, người học có thể:

1. Đọc quan hệ một-nhiều giữa dimension Products và fact Sales trong mô hình Power BI.
2. Lần theo cách bộ lọc từ danh mục sản phẩm truyền qua ProductID tới các dòng bán hàng.
3. Giải thích vai trò của cardinality, hướng lọc, quan hệ active và tính duy nhất của khóa.
4. Viết measure DAX tổng hợp doanh thu theo sản phẩm hoặc danh mục và hiểu vì sao kết quả thay đổi theo filter context.
5. Phân biệt filter propagation với việc lấy thuộc tính dimension vào một dòng fact bằng RELATED.
6. Phát hiện mã sản phẩm không khớp, khóa trùng, kiểu dữ liệu không đồng nhất và quan hệ cấu hình sai trong mô hình BUSINESS_INTELLIGENCE.

## 1. Bài toán: chọn một danh mục và xem doanh thu tương ứng

Một báo cáo bán hàng có hai bảng:

- **Products:** danh mục sản phẩm, mỗi sản phẩm có một ProductID duy nhất, tên và danh mục.
- **Sales:** giao dịch bán hàng, mỗi dòng là một dòng hàng trong đơn và có ProductID để chỉ sản phẩm được bán.

Người quản lý chọn danh mục **Beverage** trên slicer và muốn xem doanh thu chỉ của các sản phẩm thuộc danh mục đó. Để báo cáo hoạt động đúng, bộ lọc phải đi từ Products sang Sales thông qua quan hệ ProductID.

Đây là một trường hợp điển hình của **filter propagation** (truyền bộ lọc) trong mô hình dữ liệu Power BI.

Bài học thuộc module **BUSINESS_INTELLIGENCE**, tập trung vào xây dựng hệ thống báo cáo phục vụ quyết định kinh doanh: chuẩn hóa chỉ số, lập mô hình dữ liệu, kiểm tra số liệu và tổ chức báo cáo. Việc hiểu bộ lọc đi qua quan hệ giúp người làm BI giải thích được vì sao một KPI thay đổi khi người dùng chọn sản phẩm hoặc danh mục.

## 2. Dữ liệu mẫu và mức hạt

### 2.1. Bảng Products

Mỗi dòng trong Products đại diện cho một sản phẩm:

| ProductID | ProductName | Category |
|---|---|---|
| P01 | Coffee 100g | Beverage |
| P02 | Green Tea 100g | Beverage |
| P03 | Ceramic Mug | Accessories |
| P04 | Coffee Grinder | Accessories |

ProductID là khóa duy nhất ở bảng Products. Một ProductID chỉ được xuất hiện một lần.

### 2.2. Bảng Sales

Mỗi dòng trong Sales đại diện cho một dòng hàng trong giao dịch:

| SalesLineID | OrderID | ProductID | Quantity | UnitPrice | Discount |
|---|---|---|---:|---:|---:|
| SL001 | O001 | P01 | 2 | 100.000 | 10.000 |
| SL002 | O001 | P02 | 1 | 80.000 | 0 |
| SL003 | O002 | P03 | 2 | 150.000 | 0 |
| SL004 | O003 | P01 | 1 | 100.000 | 0 |
| SL005 | O004 | P04 | 1 | 500.000 | 50.000 |
| SL006 | O005 | P99 | 1 | 200.000 | 0 |

ProductID P99 chưa có trong Products. Đây là dòng cố ý đưa vào để minh họa khóa ngoại không khớp; trong dữ liệu vận hành cần được điều tra.

Mức hạt của Sales là **một dòng hàng**, không phải một đơn hàng. Đơn O001 có hai dòng sản phẩm.

Doanh thu thuần từng dòng được tính theo quy tắc:

~~~text
Net Sales = Quantity × UnitPrice − Discount
~~~

| SalesLineID | Sản phẩm | Phép tính | Net Sales |
|---|---|---|---:|
| SL001 | P01 | 2 × 100.000 − 10.000 | 190.000 |
| SL002 | P02 | 1 × 80.000 − 0 | 80.000 |
| SL003 | P03 | 2 × 150.000 − 0 | 300.000 |
| SL004 | P01 | 1 × 100.000 − 0 | 100.000 |
| SL005 | P04 | 1 × 500.000 − 50.000 | 450.000 |
| SL006 | P99 | 1 × 200.000 − 0 | 200.000 |
| **Tổng** | | | **1.320.000 VND** |

Theo danh mục sản phẩm đã biết:

- Beverage: P01 và P02, doanh thu **370.000 VND**.
- Accessories: P03 và P04, doanh thu **750.000 VND**.
- P99 chưa có danh mục trong Products, doanh thu chưa phân loại **200.000 VND**.

## 3. Thiết lập quan hệ Products → Sales

### 3.1. Mô hình một-nhiều

Trong Model view của Power BI, tạo quan hệ:

~~~text
Products[ProductID]  1 ───── *  Sales[ProductID]
~~~

Ý nghĩa:

- Phía **1** là Products: mỗi ProductID chỉ có một dòng.
- Phía ***** là Sales: một sản phẩm có thể xuất hiện ở nhiều dòng bán hàng.
- Hai cột ProductID phải có kiểu dữ liệu tương thích.
- Quan hệ phải được bật (Active) để tự động truyền bộ lọc trong các truy vấn thông thường.
- Hướng lọc chéo mặc định phù hợp cho mô hình sao là **Single**, từ Products sang Sales.

Sơ đồ:

~~~mermaid
flowchart LR
    P["Products<br/>ProductID (unique)<br/>ProductName<br/>Category"] -->|"1 → many<br/>ProductID"| S["Sales<br/>SalesLineID<br/>OrderID<br/>ProductID<br/>Quantity / UnitPrice / Discount"]
~~~

Mũi tên biểu diễn hướng lọc từ dimension Products tới fact Sales. Quan hệ không sao chép cột Products vào Sales và cũng không tự cộng doanh thu; nó xác định các dòng Sales nào nằm trong filter context.

### 3.2. Tạo quan hệ trong Power BI Desktop

1. Mở **Model view**.
2. Kéo Products[ProductID] sang Sales[ProductID], hoặc dùng Manage Relationships → New.
3. Chọn bảng Products và cột ProductID ở phía một.
4. Chọn bảng Sales và cột ProductID ở phía nhiều.
5. Đặt Cardinality là **One to many (1:*)**.
6. Đặt Cross-filter direction là **Single**.
7. Bật **Make this relationship active**.
8. Xác nhận sơ đồ hiển thị 1 cạnh Products và * cạnh Sales.

Nếu Power BI không cho tạo quan hệ 1:*, kiểm tra ProductID có bị trùng hoặc null ở Products hay không. Không giải quyết bằng cách đổi sang many-to-many khi chưa hiểu nguyên nhân.

## 4. Lần theo bộ lọc qua ProductID

Giả sử người dùng chọn Category = Beverage trong slicer lấy từ **Products[Category]**.

Quá trình diễn ra theo các bước:

1. Slicer đặt điều kiện Category = Beverage lên bảng Products.
2. Trong Products, chỉ còn các dòng sản phẩm P01 và P02 thỏa điều kiện.
3. Các ProductID được giữ lại là {P01, P02}.
4. Quan hệ Products (1) → Sales (*) truyền bộ lọc ProductID sang bảng Sales.
5. Trong Sales, các dòng có ProductID thuộc {P01, P02} được giữ lại: SL001, SL002 và SL004.
6. Measure được đánh giá trên các dòng Sales còn lại.

Kết quả:

~~~text
Net Sales for Beverage
= 190.000 + 80.000 + 100.000
= 370.000 VND
~~~

Nếu người dùng chọn Accessories, bộ lọc Products giữ P03 và P04. Sales chỉ còn SL003 và SL005:

~~~text
Net Sales for Accessories
= 300.000 + 450.000
= 750.000 VND
~~~

Đây là filter propagation: bộ lọc trên dimension truyền qua quan hệ và giới hạn các dòng fact được measure tính toán.

### 4.1. Bộ lọc không làm thay đổi dữ liệu gốc

Khi chọn Beverage:

- Dữ liệu gốc trong Sales vẫn có sáu dòng.
- Các giá trị Quantity, UnitPrice, Discount của từng dòng không bị sửa.
- Measure chỉ tính trên tập dòng phù hợp với filter context hiện tại.
- Khi bỏ slicer, measure được đánh giá lại trên phạm vi rộng hơn.

Quan hệ chỉ xác định cách bộ lọc lan truyền trong mô hình. Nó không xóa hoặc ghi lại dòng dữ liệu.

### 4.2. Visual nên dùng trường từ dimension

Để slicer và trục phân tích truyền lọc theo thiết kế mô hình:

- Dùng Products[Category] cho slicer danh mục.
- Dùng Products[ProductName] cho hàng trong Matrix.
- Dùng measure doanh thu lấy từ bảng Sales.

Không nên tạo bản sao Category trong Sales chỉ để làm slicer nếu đã có dimension Products. Dùng trường dimension giúp mô hình rõ ràng và tránh nhiều phiên bản tên danh mục.

## 5. Viết measure và quan sát filter context

Tạo measure tổng doanh thu:

~~~dax
Net Sales =
    SUMX(
        Sales,
        Sales[Quantity] * Sales[UnitPrice] - Sales[Discount]
    )
~~~

SUMX duyệt từng dòng Sales trong filter context hiện tại, tính doanh thu thuần từng dòng rồi cộng kết quả. Khi Products[Category] lọc Sales qua quan hệ, SUMX chỉ duyệt các dòng còn lại.

Measure đếm dòng bán:

~~~dax
Sales Line Count =
    COUNTROWS(Sales)
~~~

Measure đếm sản phẩm khác nhau có trong các dòng Sales đang được lọc:

~~~dax
Products Sold =
    DISTINCTCOUNT(Sales[ProductID])
~~~

Đưa Products[Category] vào Rows của Matrix và các measure vào Values:

| Category | Net Sales | Sales Line Count | Products Sold |
|---|---:|---:|---:|
| Beverage | 370.000 | 3 | 2 |
| Accessories | 750.000 | 2 | 2 |
| (Blank) / chưa ánh xạ | 200.000 | 1 | 1 |
| **Total** | **1.320.000** | **6** | **5** |

P99 không có dòng tương ứng trong Products. Power BI có thể hiển thị một thành viên blank ở phía dimension để giữ các dòng fact không khớp; trong Matrix, dòng này thường xuất hiện dưới nhãn (Blank) nếu không bị lọc ẩn. Vì vậy, bảng trên bao gồm cả doanh thu chưa ánh xạ trong Grand Total.

Nếu visual chỉ hiển thị hai danh mục đã biết và ẩn blank member, tổng các dòng đang thấy sẽ là **1.120.000 VND**, thấp hơn tổng fact **1.320.000 VND**. Chênh lệch 200.000 VND là doanh thu chưa ánh xạ; hãy giữ chỉ báo kiểm soát này thay vì coi chênh lệch là sai số làm tròn.

## 6. Vì sao filter direction thường là Single?

Trong mô hình sao, dimension thường lọc fact:

~~~text
Products ──filters──> Sales
~~~

Với hướng Single:

- Category hoặc ProductName trong Products có thể lọc Sales.
- Measure tổng hợp từ Sales phản hồi theo sản phẩm/danh mục.
- Bộ lọc đặt trên Sales không tự động lọc ngược lên Products.

Đây thường là hành vi dễ dự đoán và phù hợp cho mô hình phân tích.

### 6.1. Không bật Both chỉ để “cho bộ lọc chạy”

Cross-filter direction = Both cho phép lọc theo cả hai hướng. Nó có thể cần trong một số mô hình đặc biệt, nhưng bật tùy tiện có thể:

- Tạo nhiều đường truyền bộ lọc giữa các bảng.
- Gây đường lọc mơ hồ (ambiguous paths).
- Làm thay đổi kết quả measure ngoài dự kiến.
- Tăng chi phí xử lý và làm mô hình khó giải thích.

Nếu người dùng muốn một slicer ở Sales lọc ngược Products, trước hết xem lại mô hình và mục tiêu nghiệp vụ. Không bật Both chỉ để che một quan hệ sai hoặc một dimension chưa được thiết kế đúng.

### 6.2. Khi nào cần quan hệ hai chiều?

Một số trường hợp như bridge table, phân tích nhiều-nhiều hoặc một số mẫu dimension dùng chung có thể cần hướng lọc hai chiều. Cần xác định rõ đường truyền, kiểm tra các đường lọc khác và thử kết quả trên các trường hợp biên.

Nếu chỉ cần truyền một bộ lọc trong một phép tính cụ thể, cân nhắc giải pháp có phạm vi biểu thức như CALCULATE hoặc TREATAS thay vì thay đổi hướng lọc toàn mô hình. Đây là kỹ thuật nâng cao và cần được kiểm thử riêng.

## 7. Quan hệ Active và Inactive

Một cặp bảng có thể có nhiều quan hệ theo các cột khác nhau, nhưng thông thường chỉ một quan hệ giữa cùng hai bảng được active tại một thời điểm.

Ví dụ Sales có:

- ProductID để nối Products.
- một trường khác có thể liên kết tới bảng phân loại sản phẩm thay thế.

Quan hệ active được dùng mặc định để truyền filter context. Quan hệ inactive không tự động truyền lọc trong truy vấn thông thường.

Khi cần dùng một quan hệ inactive trong measure, có thể kích hoạt trong phạm vi CALCULATE bằng USERELATIONSHIP:

~~~dax
Sales by Alternate Product Key =
    CALCULATE(
        [Net Sales],
        USERELATIONSHIP(
            Sales[AlternateProductID],
            Products[ProductID]
        )
    )
~~~

Đây là ví dụ minh họa cú pháp; chỉ dùng khi mô hình thực sự có quan hệ inactive giữa đúng hai cột đó. Không tạo quan hệ phụ chỉ để sao chép công thức. Với mô hình sản phẩm thông thường, giữ ProductID → ProductID active là lựa chọn rõ ràng.

## 8. RELATED khác với filter propagation

Quan hệ Products–Sales còn cho phép lấy thuộc tính sản phẩm vào từng dòng Sales bằng hàm RELATED:

~~~dax
Product Category =
    RELATED(Products[Category])
~~~

Tạo biểu thức trên dưới dạng **New column** trong bảng Sales.

Vì mỗi dòng Sales có một ProductID và quan hệ đi từ phía nhiều Sales tới phía một Products, RELATED có thể tìm danh mục của sản phẩm tương ứng với dòng hiện tại.

Ví dụ:

| SalesLineID | ProductID | Product Category |
|---|---|---|
| SL001 | P01 | Beverage |
| SL002 | P02 | Beverage |
| SL003 | P03 | Accessories |
| SL004 | P01 | Beverage |
| SL005 | P04 | Accessories |
| SL006 | P99 | (Blank) |

Phân biệt:

| Cơ chế | Mục đích |
|---|---|
| Relationship filter propagation | Lọc các dòng Sales khi Products bị lọc |
| RELATED | Đọc giá trị từ Products cho dòng hiện tại của Sales trong row context |
| Measure | Tổng hợp các dòng còn lại theo filter context |

Không cần tạo cột Product Category trong Sales chỉ để slicer hoạt động. Dùng Products[Category] trực tiếp trong visual thường giữ mô hình gọn hơn. RELATED phù hợp khi thật sự cần lưu thuộc tính theo dòng hoặc có yêu cầu cụ thể về phân loại.

## 9. Kiểm tra khóa sản phẩm không khớp

Trong dữ liệu mẫu, P99 có trong Sales nhưng không có trong Products. Đây là orphan foreign key (khóa ngoại mồ côi).

Có thể tạo measure đếm số dòng Sales không tìm thấy ProductID tương ứng:

~~~dax
Unmatched Sales Lines =
    COUNTROWS(
        FILTER(
            Sales,
            ISBLANK(
                RELATED(Products[ProductID])
            )
        )
    )
~~~

FILTER tạo row context trên Sales; RELATED tìm ProductID ở Products cho từng dòng. Nếu không tìm thấy sản phẩm tương ứng, kết quả RELATED là BLANK và dòng được đếm là unmatched.

Với dữ liệu mẫu, measure trả về **1**.

Có thể tạo measure giá trị doanh thu chưa ánh xạ:

~~~dax
Unmapped Product Sales =
    CALCULATE(
        [Net Sales],
        FILTER(
            Sales,
            ISBLANK(
                RELATED(Products[ProductID])
            )
        )
    )
~~~

Kết quả mẫu là **200.000 VND**.

Khi phát hiện khóa mồ côi:

1. Kiểm tra ProductID trong file nguồn và bảng master.
2. Xác định sản phẩm mới chưa được cập nhật, mã gõ sai hay dữ liệu lịch sử dùng mã cũ.
3. Yêu cầu chủ dữ liệu xác nhận mapping.
4. Bổ sung dimension hoặc bảng ánh xạ có quản trị.
5. Refresh và đối soát lại số dòng, doanh thu chưa phân loại và tổng fact.

Không tự gán P99 vào một sản phẩm gần giống chỉ dựa vào tên hoặc suy đoán.

## 10. Các lỗi cấu hình quan hệ thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra/sửa |
|---|---|---|
| Chọn Category nhưng Net Sales không đổi | Slicer lấy từ bảng không liên quan, quan hệ inactive hoặc sai cột khóa | Kiểm tra trường slicer, trạng thái Active và ProductID |
| Không tạo được 1:* | ProductID bị trùng ở Products | Kiểm tra uniqueness và chuẩn hóa dimension |
| Một số doanh thu không nằm trong danh mục | ProductID trong Sales không có ở Products | Dùng measure unmatched và đối soát khóa |
| Quan hệ không khớp dù mã trông giống nhau | Một cột là Text, cột kia là Whole Number; khoảng trắng hoặc ký tự ẩn | Chuẩn hóa kiểu và giá trị khóa tại nguồn/Power Query |
| Tổng theo danh mục thấp hơn tổng fact | Có dòng không khớp hoặc blank member | Đếm orphan keys và kiểm tra dòng (Blank) |
| Bộ lọc truyền qua nhiều bảng ngoài ý muốn | Có quan hệ Both hoặc nhiều đường lọc | Rà soát cross-filter direction và ambiguous paths |
| RELATED báo lỗi hoặc không tìm thấy giá trị | Thiếu quan hệ phù hợp, sai chiều bảng hoặc dùng sai khóa | Kiểm tra active relationship và row context |
| Measure đúng ở card nhưng sai theo Category | Dimension không lọc được fact hoặc visual dùng cột khác bảng | Dùng Products[Category], kiểm tra relationship và filter context |

### 10.1. Kiểm tra tính duy nhất của Products

Trước khi tạo quan hệ 1:*, kiểm tra:

- ProductID không null.
- ProductID không trùng.
- Một ProductID chỉ đại diện một sản phẩm theo mức hạt dimension.
- Nếu có nhiều phiên bản sản phẩm theo thời gian, xác định khóa dimension phù hợp thay vì ép ProductID hiện tại phải duy nhất sai cách.

Nếu bảng Products có nhiều dòng cho cùng ProductID do lưu lịch sử thay đổi tên/danh mục, cần thiết kế dimension lịch sử (ví dụ surrogate key và khoảng hiệu lực) theo quy tắc mô hình. Không xóa các dòng lịch sử một cách tùy tiện.

### 10.2. Kiểu dữ liệu và chuẩn hóa khóa

ProductID thường nên là Text nếu mã có chữ hoặc số 0 ở đầu. Ví dụ 0012 không nên bị chuyển thành số 12 rồi mất số 0.

Chuẩn hóa ở Power Query:

- Chuyển cả hai cột về cùng kiểu dữ liệu.
- Trim khoảng trắng đầu/cuối.
- Loại ký tự điều khiển nếu có quy tắc.
- Giữ quy tắc chữ hoa/thường thống nhất.
- Không tự xóa dấu hoặc ký tự có ý nghĩa trong mã.

Sau khi làm sạch, đối chiếu số lượng distinct key và số dòng unmatched.

## 11. Mô hình sao và cách dùng dimension trong báo cáo

Trong mô hình sao, bảng dimension mô tả đối tượng kinh doanh; bảng fact lưu sự kiện hoặc số đo:

~~~mermaid
flowchart TB
    P["Dim Product<br/>ProductID<br/>ProductName<br/>Category"] --> F["Fact Sales<br/>ProductID<br/>DateKey<br/>StoreKey<br/>Quantity<br/>Amount"]
    D["Dim Date<br/>DateKey<br/>Month<br/>Year"] --> F
    S["Dim Store<br/>StoreKey<br/>StoreName<br/>Region"] --> F
~~~

Các dimension lọc fact qua các khóa quan hệ. Measure tính từ fact và phản hồi theo tổ hợp filter context, ví dụ:

- Category = Beverage.
- Year = 2026.
- Store Region = North.

Các bộ lọc từ dimension khác nhau được kết hợp để giới hạn Sales. Với mô hình chuẩn, mỗi dimension có khóa ở phía một và fact có khóa ngoại ở phía nhiều.

Nên dùng các trường mô tả từ dimension trong slicer, rows và columns; dùng measure từ fact để hiển thị số liệu. Điều này giúp người đọc hiểu rõ một bộ lọc đang đại diện cho đối tượng kinh doanh nào.

## 12. Bài thực hành: lần theo bộ lọc sản phẩm

Mô hình có hai bảng:

**Products**

| ProductID | ProductName | Category |
|---|---|---|
| P01 | Coffee 100g | Beverage |
| P02 | Green Tea 100g | Beverage |
| P03 | Ceramic Mug | Accessories |
| P04 | Coffee Grinder | Accessories |

**Sales**

| SalesLineID | OrderID | ProductID | Quantity | UnitPrice | Discount |
|---|---|---|---:|---:|---:|
| SL001 | O001 | P01 | 2 | 100.000 | 10.000 |
| SL002 | O001 | P02 | 1 | 80.000 | 0 |
| SL003 | O002 | P03 | 2 | 150.000 | 0 |
| SL004 | O003 | P01 | 1 | 100.000 | 0 |
| SL005 | O004 | P04 | 1 | 500.000 | 50.000 |
| SL006 | O005 | P99 | 1 | 200.000 | 0 |

**Yêu cầu:**

1. Xác định bảng phía một, bảng phía nhiều và khóa quan hệ.
2. Thiết lập quan hệ 1:* active, cross-filter direction Single.
3. Viết measure Net Sales bằng SUMX.
4. Đưa Products[Category] vào Rows và Net Sales vào Values.
5. Lần theo các ProductID còn lại khi chọn Beverage và Accessories.
6. Tính số dòng bán hàng chưa ánh xạ và doanh thu chưa ánh xạ.
7. Giải thích vì sao tổng doanh thu theo hai danh mục thấp hơn tổng doanh thu của Sales.
8. Nêu cách xử lý khi ProductID bị trùng ở Products hoặc sai kiểu giữa hai bảng.

### Gợi ý tự đối chiếu

- Products là phía 1; Sales là phía *; khóa là ProductID.
- Khi chọn Beverage, Products giữ P01 và P02; Sales còn SL001, SL002, SL004; Net Sales = **370.000 VND**.
- Khi chọn Accessories, Products giữ P03 và P04; Sales còn SL003, SL005; Net Sales = **750.000 VND**.
- Tổng fact Sales = **1.320.000 VND**.
- Hai danh mục đã biết cộng lại = **1.120.000 VND**.
- P99 không có trong Products: 1 dòng chưa ánh xạ, doanh thu **200.000 VND**.
- Quan hệ một-nhiều yêu cầu ProductID duy nhất ở Products và kiểu dữ liệu tương thích ở hai phía.
- Dùng Products[Category] trong slicer; measure được tính trên các dòng Sales được lọc qua relationship.

## 13. Checklist kiểm tra filter propagation

### Quan hệ

- [ ] ProductID ở Products là duy nhất và không null.
- [ ] ProductID ở hai bảng có kiểu dữ liệu tương thích.
- [ ] Quan hệ là One-to-many từ Products sang Sales.
- [ ] Quan hệ được đặt Active.
- [ ] Cross-filter direction là Single trừ khi có lý do mô hình rõ ràng để dùng Both.

### Visual và measure

- [ ] Slicer và trục danh mục dùng Products[Category]/Products[ProductName].
- [ ] Measure tính từ bảng Sales.
- [ ] Đã kiểm tra kết quả khi chọn từng Category và khi bỏ bộ lọc.
- [ ] Grand Total được đối chiếu với tổng fact.
- [ ] Không cộng các distinct count giữa nhóm nếu có khả năng trùng khóa.

### Chất lượng khóa

- [ ] Có kiểm tra ProductID mồ côi trong Sales.
- [ ] Có kiểm tra sản phẩm trùng hoặc thiếu trong Products.
- [ ] Có quy trình xác minh mapping với chủ dữ liệu.
- [ ] Dòng (Blank) và doanh thu chưa phân loại được theo dõi.
- [ ] Không bật quan hệ hai chiều chỉ để che lỗi thiết kế.

## Ghi nhớ

**Trong mô hình sao, dimension Products lọc fact Sales qua khóa ProductID.** Slicer Category giới hạn Products, quan hệ 1:* active truyền tập ProductID phù hợp sang Sales, rồi measure được tính trong filter context mới. Dùng Single direction làm mặc định, giữ khóa dimension duy nhất, theo dõi mã ngoại lai và dùng RELATED khi thật sự cần đọc thuộc tính dimension cho từng dòng fact. Đối soát tổng theo danh mục với tổng fact để phát hiện doanh thu chưa được ánh xạ trong báo cáo BUSINESS_INTELLIGENCE.
