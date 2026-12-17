# Dùng ISINSCOPE để kiểm tra cấp hiện tại của phân cấp trong ma trận

## 1. Vì sao cần nhận biết cấp hiện tại trong Matrix?

Một báo cáo Power BI thường trình bày dữ liệu theo nhiều cấp phân cấp. Ví dụ, doanh thu được phân tích theo:

**Category → Subcategory → Product**

Người xem có thể mở rộng từ danh mục xuống danh mục con, rồi tới từng sản phẩm; cũng có thể thu gọn để xem subtotal ở cấp cao hơn. Cùng một measure có thể cần cách tính hoặc cách hiển thị khác nhau tùy cấp đang xem.

Ví dụ:

- Ở cấp Category, doanh nghiệp muốn xem tỷ trọng của từng danh mục trên tổng doanh thu.
- Ở cấp Subcategory, muốn xem tỷ trọng của danh mục con trong danh mục cha.
- Ở cấp Product, muốn xem tỷ trọng của sản phẩm trong danh mục con.
- Ở Grand Total, có thể muốn để trống tỷ lệ theo cấp cha vì tổng không có một cấp cha bên ngoài ma trận.

Hàm **ISINSCOPE** giúp DAX xác định một cột có đang là cấp phân nhóm hiện tại trong truy vấn của visual hay không. Nhờ đó, measure có thể nhận biết người dùng đang xem Category, Subcategory, Product hay Grand Total.

Cú pháp:

~~~dax
ISINSCOPE ( <columnName> )
~~~

Kết quả là TRUE khi cột được chỉ định đang nằm trong scope của cấp nhóm hiện tại; ngược lại là FALSE.

Điểm cần nhớ: ISINSCOPE kiểm tra **cấp nhóm của truy vấn**, không đơn thuần kiểm tra cột có đang chứa một giá trị duy nhất hay có bộ lọc hay không. Đây là lý do hàm phù hợp để phân biệt dòng chi tiết, subtotal và grand total trong Matrix.

Bài thuộc chương **DAX nâng cao và kiểm thử** của module **BUSINESS_INTELLIGENCE**: xây dựng hệ thống báo cáo phục vụ quyết định kinh doanh, chuẩn hóa chỉ số, lập mô hình dữ liệu, thiết kế bảng tính và dashboard, kiểm tra số liệu và tổ chức cập nhật bằng Excel, Power BI, Tableau hoặc Looker.

### Kết quả học tập

Sau bài này, người học có thể:

1. Giải thích ISINSCOPE và giá trị TRUE/FALSE theo cấp ma trận.
2. Nhận diện cấp Category, Subcategory, Product và Grand Total.
3. Viết measure dùng SWITCH(TRUE()) kết hợp ISINSCOPE.
4. Phân biệt ISINSCOPE với HASONEVALUE và ISFILTERED.
5. Tạo measure tỷ trọng doanh thu theo cấp cha.
6. Kiểm soát kết quả ở dòng chi tiết, subtotal và grand total.
7. Hiểu tác động của slicer và bộ lọc bên ngoài lên measure.
8. Kiểm tra hành vi khi drill down, drill up và expand/collapse.
9. Tránh dùng ISINSCOPE như một phép kiểm tra khóa duy nhất hoặc dữ liệu trống.
10. Kiểm thử measure trên Matrix trước khi phát hành dashboard.

## 2. ISINSCOPE hoạt động như thế nào?

ISINSCOPE nhận một cột và trả về TRUE nếu cột đó là cấp hiện tại trong hierarchy/grouping của truy vấn.

Ví dụ Matrix có Rows theo thứ tự:

1. DimProduct[Category]
2. DimProduct[Subcategory]
3. DimProduct[ProductName]

Khi người dùng xem các dòng ở cấp khác nhau, trạng thái scope có thể được hiểu như sau:

| Dòng trong Matrix | Category | Subcategory | ProductName |
|---|---:|---:|---:|
| Category subtotal | TRUE | FALSE | FALSE |
| Subcategory subtotal | TRUE | TRUE | FALSE |
| Product detail | TRUE | TRUE | TRUE |
| Grand Total | FALSE | FALSE | FALSE |

Tại dòng Product, cả ba cột tổ tiên đều đang thuộc grouping context. Vì vậy, khi dùng SWITCH, cần kiểm tra cấp sâu nhất trước rồi mới kiểm tra cấp cha.

### 2.1. ISINSCOPE không yêu cầu phải tạo hierarchy object

Có thể dùng:

- Hierarchy được tạo sẵn trong Model view.
- Các cột được kéo riêng vào Rows của Matrix theo đúng thứ tự.

Điều quan trọng là cột được kiểm tra phải là cột đang tham gia cấp grouping trong truy vấn của visual. Nếu Matrix dùng ProductKey nhưng measure lại kiểm tra ProductName, kết quả có thể không phản ánh đúng cấp sản phẩm mà người thiết kế mong muốn.

### 2.2. ISINSCOPE không phải kiểm tra “đang có đúng một giá trị”

Ví dụ ở Grand Total, người dùng chọn Category = Electronics trong slicer. Filter context có thể chỉ còn một Category, nhưng Category không phải cấp grouping hiện tại của dòng Grand Total.

Trong trường hợp này:

- HASONEVALUE(DimProduct[Category]) có thể TRUE.
- ISINSCOPE(DimProduct[Category]) vẫn FALSE.

Vì vậy, nếu cần phân biệt subtotal với grand total, không nên thay ISINSCOPE bằng HASONEVALUE.

## 3. Chuẩn bị mô hình và Matrix

Giả sử mô hình sao có DimProduct liên kết một-nhiều tới FactSales:

~~~mermaid
flowchart TD
    Product["DimProduct<br/>Category / Subcategory / ProductName"] --> Sales["FactSales<br/>ProductKey / NetSalesVND"]
    Date["DimDate"] --> Sales
    Store["DimStore"] --> Sales
~~~

DimProduct chứa các thuộc tính phân cấp:

| Cột | Ý nghĩa |
|---|---|
| ProductKey | Khóa duy nhất của sản phẩm. |
| ProductName | Tên sản phẩm. |
| Subcategory | Danh mục con. |
| Category | Danh mục cấp cao. |

FactSales chứa các dòng bán hàng và giá trị NetSalesVND.

Tạo measure cơ sở:

~~~dax
Net Sales =
SUM ( FactSales[NetSalesVND] )
~~~

Trong Matrix, đặt Rows:

- DimProduct[Category]
- DimProduct[Subcategory]
- DimProduct[ProductName]

Đặt Values:

- [Net Sales]
- Các measure chẩn đoán hoặc measure theo cấp được tạo ở các phần tiếp theo.

Bật subtotal theo nhu cầu để nhìn rõ tổng ở Category và Subcategory. Nếu không hiển thị subtotal, người dùng vẫn có thể drill giữa các cấp nhưng không có đầy đủ các dòng tổng cha để đối chiếu.

## 4. Tạo measure nhận diện cấp hiện tại

Mẫu phổ biến là SWITCH(TRUE()) và kiểm tra cấp sâu nhất trước:

~~~dax
Product Hierarchy Level =
SWITCH (
    TRUE (),
    ISINSCOPE ( DimProduct[ProductName] ), "Product",
    ISINSCOPE ( DimProduct[Subcategory] ), "Subcategory",
    ISINSCOPE ( DimProduct[Category] ), "Category",
    "Grand Total"
)
~~~

Giải thích:

1. Nếu ProductName đang ở scope, trả về Product.
2. Nếu không, nhưng Subcategory đang ở scope, trả về Subcategory.
3. Nếu không, nhưng Category đang ở scope, trả về Category.
4. Nếu không có cột nào trong ba cấp ở scope, trả về Grand Total hoặc ngữ cảnh không có hierarchy.

Đặt measure này vào Values của Matrix để kiểm tra từng dòng. Có thể tạm thời thêm vào tooltip hoặc một table visual trong giai đoạn phát triển.

### 4.1. Vì sao phải kiểm tra từ cấp sâu nhất?

Ở dòng Product, Category và Subcategory cũng đang nằm trong grouping context. Nếu kiểm tra Category trước:

~~~dax
Product Hierarchy Level (Incorrect) =
SWITCH (
    TRUE (),
    ISINSCOPE ( DimProduct[Category] ), "Category",
    ISINSCOPE ( DimProduct[Subcategory] ), "Subcategory",
    ISINSCOPE ( DimProduct[ProductName] ), "Product",
    "Grand Total"
)
~~~

Dòng Product có thể bị nhận diện là Category vì điều kiện đầu tiên đã TRUE. SWITCH(TRUE()) trả kết quả ở nhánh TRUE đầu tiên và không tiếp tục kiểm tra các nhánh sau.

Quy tắc thực hành: với hierarchy nhiều cấp, sắp xếp điều kiện từ **leaf level lên parent level**.

## 5. Tạo measure chẩn đoán scope

Khi measure trả kết quả không đúng, tạo một measure hiển thị trạng thái từng cột:

~~~dax
Product Scope Diagnostic =
"Category=" &
    IF ( ISINSCOPE ( DimProduct[Category] ), "1", "0" )
    & " | Subcategory=" &
    IF ( ISINSCOPE ( DimProduct[Subcategory] ), "1", "0" )
    & " | Product=" &
    IF ( ISINSCOPE ( DimProduct[ProductName] ), "1", "0" )
~~~

Kết quả dự kiến:

| Vị trí | Diagnostic |
|---|---|
| Category subtotal | Category=1 \| Subcategory=0 \| Product=0 |
| Subcategory subtotal | Category=1 \| Subcategory=1 \| Product=0 |
| Product detail | Category=1 \| Subcategory=1 \| Product=1 |
| Grand Total | Category=0 \| Subcategory=0 \| Product=0 |

Measure này chỉ phục vụ chẩn đoán. Sau khi kiểm tra xong, có thể bỏ khỏi Matrix phát hành hoặc giữ trong tooltip kỹ thuật nếu nhóm BI cần theo dõi.

## 6. Phân biệt ISINSCOPE, HASONEVALUE và ISFILTERED

Ba hàm có mục đích khác nhau:

| Hàm | Câu hỏi mà hàm trả lời | Dùng khi |
|---|---|---|
| ISINSCOPE(Column) | Cột có đang là cấp grouping hiện tại của truy vấn không? | Nhận diện cấp hierarchy, subtotal và grand total. |
| HASONEVALUE(Column) | Trong filter context hiện tại có đúng một giá trị phân biệt không? | Kiểm tra ngữ cảnh chỉ còn một giá trị. |
| ISFILTERED(Column) | Cột có đang bị lọc trực tiếp không? | Kiểm tra có filter trực tiếp lên cột. |

### 6.1. Ví dụ một slicer làm HASONEVALUE khác ISINSCOPE

Giả sử Matrix có Category ở Rows và người dùng dùng slicer chỉ chọn Electronics.

Ở Grand Total:

- Category bị giới hạn còn một giá trị do slicer.
- HASONEVALUE(Category) có thể TRUE.
- ISFILTERED(Category) có thể TRUE.
- ISINSCOPE(Category) là FALSE vì Category không phải cấp grouping của dòng tổng.

Ở dòng Electronics:

- Category là cấp grouping hiện tại.
- ISINSCOPE(Category) là TRUE.

Vì vậy, nếu measure cần hiển thị nhãn “Category subtotal” trên dòng danh mục và “Grand Total” ở tổng cuối, ISINSCOPE là lựa chọn phù hợp hơn.

### 6.2. Bảng so sánh tình huống

| Tình huống | ISINSCOPE(Category) | HASONEVALUE(Category) | ISFILTERED(Category) |
|---|---:|---:|---:|
| Dòng Category trong Matrix | TRUE | Thường TRUE | Có thể TRUE |
| Grand Total, không chọn slicer Category | FALSE | Có thể FALSE | FALSE nếu không có filter trực tiếp |
| Grand Total, slicer chọn một Category | FALSE | TRUE | TRUE |
| Grand Total, slicer chọn nhiều Category | FALSE | FALSE | TRUE |

Kết quả HASONEVALUE và ISFILTERED còn phụ thuộc các filter khác và dữ liệu thực tế. Bảng này minh họa nguyên tắc, không thay thế việc kiểm tra filter context trong model.

### 6.3. Không dùng HASONEVALUE thay thế ISINSCOPE chỉ vì Matrix đang có một dòng

Một visual có thể chỉ hiển thị một Category do slicer, RLS hoặc filter khác. Điều đó không có nghĩa người dùng đang xem cấp Category của hierarchy. Hãy chọn hàm theo câu hỏi cần trả lời.

## 7. Dùng ISINSCOPE để tính tỷ trọng theo cấp cha

Một ứng dụng thực tế là tính doanh thu của dòng hiện tại trên doanh thu cấp cha trực tiếp.

Giả sử hierarchy:

**Category → Subcategory → ProductName**

Quy tắc:

- Product / Subcategory: doanh thu cấp hiện tại chia doanh thu Subcategory.
- Subcategory / Category: doanh thu Subcategory chia doanh thu Category.
- Category / Grand Total: doanh thu Category chia tổng doanh thu.
- Grand Total: để BLANK vì không có cấp cha bên ngoài Matrix.

Measure:

~~~dax
Sales % of Parent =
VAR CurrentSales =
    [Net Sales]
VAR ParentSales =
    SWITCH (
        TRUE (),
        ISINSCOPE ( DimProduct[ProductName] ),
            CALCULATE (
                [Net Sales],
                REMOVEFILTERS ( DimProduct[ProductName] )
            ),
        ISINSCOPE ( DimProduct[Subcategory] ),
            CALCULATE (
                [Net Sales],
                REMOVEFILTERS ( DimProduct[Subcategory] )
            ),
        ISINSCOPE ( DimProduct[Category] ),
            CALCULATE (
                [Net Sales],
                REMOVEFILTERS ( DimProduct[Category] )
            ),
        BLANK ()
    )
RETURN
    DIVIDE ( CurrentSales, ParentSales )
~~~

### 7.1. Cách measure hoạt động ở từng cấp

**Product detail**

Nếu đang ở ProductName = Notebook A:

- CurrentSales là doanh thu Notebook A.
- REMOVEFILTERS(ProductName) bỏ bộ lọc sản phẩm hiện tại.
- Category và Subcategory vẫn được giữ.
- ParentSales trở thành doanh thu của Subcategory chứa Notebook A.

**Subcategory subtotal**

Nếu đang ở Subcategory = Computers:

- CurrentSales là doanh thu Computers.
- REMOVEFILTERS(Subcategory) bỏ bộ lọc danh mục con.
- Category vẫn được giữ.
- ParentSales trở thành doanh thu của Category cha.

**Category subtotal**

Nếu đang ở Category = Electronics:

- CurrentSales là doanh thu Electronics.
- REMOVEFILTERS(Category) bỏ bộ lọc danh mục hiện tại.
- ParentSales trở thành tổng doanh thu trong các filter context còn lại như ngày, cửa hàng và kênh.

**Grand Total**

Không cấp hierarchy nào được nhận diện là scope. ParentSales là BLANK, vì vậy tỷ lệ trả BLANK theo DIVIDE mặc định.

### 7.2. REMOVEFILTERS ảnh hưởng cả filter từ slicer trên cùng cột

Trong ví dụ, REMOVEFILTERS(DimProduct[Category]) xóa filter trên Category trong phạm vi tính ParentSales. Nếu người dùng có slicer Category, bộ lọc trực tiếp trên cột đó cũng có thể bị xóa.

Điều này phù hợp khi muốn tỷ trọng Category trên toàn bộ danh mục trong phạm vi ngày/cửa hàng/kênh đang chọn. Nếu cần tính tỷ trọng bên trong tập Category do người dùng chọn, phải thiết kế biến thể dùng ALLSELECTED hoặc một bảng lựa chọn riêng và kiểm tra kỹ filter context.

Không thay REMOVEFILTERS bằng ALLSELECTED theo thói quen. Hai cách trả lời những câu hỏi khác nhau:

- Tỷ trọng trên toàn bộ danh mục.
- Tỷ trọng trong các danh mục đang được người dùng chọn.

Tên measure và tiêu đề visual cần nêu rõ mẫu số đang đại diện cho phạm vi nào.

### 7.3. ProductName phải xác định đúng một sản phẩm trong cấp leaf

Nếu ProductName không duy nhất trong toàn dimension, cần bảo đảm cấp leaf có thêm khóa sản phẩm phù hợp. Có thể dùng ProductKey làm trường cấp cuối trong Matrix và thay điều kiện:

~~~dax
ISINSCOPE ( DimProduct[ProductKey] )
~~~

Đồng thời, trong ParentSales, loại bỏ filter ProductKey thay vì ProductName:

~~~dax
REMOVEFILTERS ( DimProduct[ProductKey] )
~~~

Cột dùng trong ISINSCOPE và cột bị loại bỏ trong REMOVEFILTERS phải phù hợp với trường đang tạo cấp leaf trong Matrix. Không chỉ đổi một bên mà quên bên còn lại.

## 8. Bộ dữ liệu mẫu và kết quả tỷ trọng

Dữ liệu doanh thu:

| Category | Subcategory | ProductName | Net Sales |
|---|---|---|---:|
| Electronics | Computers | Notebook A | 50.000.000 |
| Electronics | Computers | Notebook B | 30.000.000 |
| Electronics | Phones | Phone X | 20.000.000 |
| Home Appliances | Kitchen | Blender | 60.000.000 |
| Home Appliances | Laundry | Washer | 40.000.000 |

Tổng theo cấp:

- Electronics = 100.000.000.
- Home Appliances = 100.000.000.
- Tổng doanh nghiệp = 200.000.000.

Matrix kỳ vọng:

| Cấp | Thành phần | Net Sales | Sales % of Parent |
|---|---|---:|---:|
| Category | Electronics | 100.000.000 | 50% |
| Subcategory | Computers | 80.000.000 | 80% |
| Product | Notebook A | 50.000.000 | 62,5% |
| Product | Notebook B | 30.000.000 | 37,5% |
| Subcategory | Phones | 20.000.000 | 20% |
| Product | Phone X | 20.000.000 | 100% |
| Category | Home Appliances | 100.000.000 | 50% |
| Subcategory | Kitchen | 60.000.000 | 60% |
| Product | Blender | 60.000.000 | 100% |
| Subcategory | Laundry | 40.000.000 | 40% |
| Product | Washer | 40.000.000 | 100% |
| Grand Total | — | 200.000.000 | BLANK |

Các tỷ lệ được tính theo cấp cha trực tiếp:

- Notebook A: 50 / 80 = 62,5% của Computers.
- Computers: 80 / 100 = 80% của Electronics.
- Electronics: 100 / 200 = 50% của tổng doanh thu.
- Blender: 60 / 60 = 100% của Kitchen.

Tổng các tỷ lệ ở một cấp con trong cùng một parent thường bằng 100% nếu tất cả thành phần được hiển thị và không có dòng bị loại do filter hoặc BLANK. Nếu có slicer, RLS, nhóm không hiển thị hoặc dữ liệu không đầy đủ, cần xem lại phạm vi mẫu số.

## 9. Dùng ISINSCOPE để thay đổi logic theo cấp

Không chỉ tỷ trọng theo cấp cha, ISINSCOPE còn có thể điều khiển logic measure khác nhau ở từng cấp.

Ví dụ doanh nghiệp muốn hiển thị:

- Product detail: doanh thu theo sản phẩm.
- Subcategory subtotal: số lượng sản phẩm có bán.
- Category subtotal: số Subcategory có doanh thu.
- Grand Total: số Category có doanh thu.

Có thể tạo measure:

~~~dax
Hierarchy KPI =
SWITCH (
    TRUE (),
    ISINSCOPE ( DimProduct[ProductName] ),
        [Net Sales],
    ISINSCOPE ( DimProduct[Subcategory] ),
        [Products Sold Count],
    ISINSCOPE ( DimProduct[Category] ),
        [Subcategories with Sales],
    [Categories with Sales]
)
~~~

Các measure thành phần cần được định nghĩa riêng:

~~~dax
Products Sold Count =
CALCULATE (
    DISTINCTCOUNT ( DimProduct[ProductKey] ),
    FILTER (
        VALUES ( DimProduct[ProductKey] ),
        [Net Sales] > 0
    )
)
~~~

~~~dax
Subcategories with Sales =
COUNTROWS (
    FILTER (
        VALUES ( DimProduct[Subcategory] ),
        [Net Sales] > 0
    )
)
~~~

~~~dax
Categories with Sales =
COUNTROWS (
    FILTER (
        VALUES ( DimProduct[Category] ),
        [Net Sales] > 0
    )
)
~~~

Ví dụ này minh họa kỹ thuật chọn measure theo cấp. Tuy nhiên, một cột Values có thể chứa các đơn vị khác nhau (VND, số lượng sản phẩm, số danh mục). Không nên dùng chung một measure như vậy trên dashboard phát hành nếu người xem dễ hiểu nhầm đơn vị. Hãy dùng nhãn động, visual riêng hoặc chỉ số cùng đơn vị khi cần.

## 10. Dùng ISINSCOPE để điều khiển nhãn và định dạng

Có thể tạo nhãn động cho visual:

~~~dax
Current Hierarchy Label =
SWITCH (
    TRUE (),
    ISINSCOPE ( DimProduct[ProductName] ), "Theo sản phẩm",
    ISINSCOPE ( DimProduct[Subcategory] ), "Theo danh mục con",
    ISINSCOPE ( DimProduct[Category] ), "Theo danh mục",
    "Toàn bộ danh mục"
)
~~~

Measure có thể được đưa vào Card hoặc Tooltip để cho biết người dùng đang xem cấp nào. Khi kết hợp với field parameter hoặc nhiều hierarchy khác nhau, cần bổ sung điều kiện cho từng cột thực sự được đưa vào visual.

ISINSCOPE cũng có thể hỗ trợ conditional formatting, ví dụ chỉ tô đậm subtotal Category hoặc thay biểu tượng theo cấp. Nhưng điều kiện màu phải dựa trên measure số hoặc measure trạng thái rõ ràng, không nên mã hóa logic kinh doanh khó hiểu vào định dạng.

### 10.1. Giữ kiểu dữ liệu nhất quán

Nếu measure dùng SWITCH trả về số ở một nhánh và text ở nhánh khác, kiểu kết quả có thể không phù hợp cho visual số hoặc định dạng động.

Nên:

- Dùng một measure số cho doanh thu/tỷ lệ.
- Dùng một measure text riêng cho nhãn cấp.
- Dùng format string hoặc conditional formatting phù hợp nếu cần định dạng động.
- Không dùng FORMAT chỉ để thay đổi cách hiển thị nếu measure vẫn cần được tính toán như số.

## 11. Subtotal và Grand Total trong Matrix

Subtotal và Grand Total không phải là tổng cộng các giá trị đang hiển thị theo cách cộng cơ học trong mọi measure. DAX đánh giá measure lại trong filter context của từng dòng tổng.

Với ISINSCOPE:

- Dòng Category subtotal: Category ở scope.
- Dòng Subcategory subtotal: Category và Subcategory ở scope.
- Dòng Product detail: cả ba cấp ở scope.
- Grand Total: không cấp nào ở scope.

Đó là lý do measure cần có nhánh riêng cho tổng cuối.

### 11.1. Nếu tắt subtotal

Khi tắt subtotal của Subcategory, dòng tổng Subcategory không hiển thị. Tuy nhiên, nếu người dùng drill tới Product, ProductName vẫn có thể ở scope. ISINSCOPE phản ánh cấp grouping trong truy vấn hiện tại, không phụ thuộc đơn giản vào việc subtotal có được vẽ hay không.

Hãy kiểm tra cả cấu hình Matrix:

- Row subtotals.
- Per row level subtotals.
- Grand total.
- Expand/collapse icons.
- Stepped layout.

Cách trình bày ảnh hưởng những dòng nào người dùng nhìn thấy, còn ISINSCOPE phản ánh cột nào đang là cấp nhóm của truy vấn.

### 11.2. Grand Total có thể cần một quy tắc khác

Trong ví dụ Sales % of Parent, Grand Total để BLANK vì không có cấp cha bên ngoài. Một báo cáo khác có thể muốn Grand Total = 100%.

Nếu muốn hiển thị 100%, tạo nhánh riêng cho Grand Total sau các cấp hierarchy:

~~~dax
Sales % of Parent with Total =
VAR CurrentSales = [Net Sales]
VAR ParentSales =
    SWITCH (
        TRUE (),
        ISINSCOPE ( DimProduct[ProductName] ),
            CALCULATE (
                [Net Sales],
                REMOVEFILTERS ( DimProduct[ProductName] )
            ),
        ISINSCOPE ( DimProduct[Subcategory] ),
            CALCULATE (
                [Net Sales],
                REMOVEFILTERS ( DimProduct[Subcategory] )
            ),
        ISINSCOPE ( DimProduct[Category] ),
            CALCULATE (
                [Net Sales],
                REMOVEFILTERS ( DimProduct[Category] )
            ),
        CALCULATE (
            [Net Sales],
            REMOVEFILTERS (
                DimProduct[Category],
                DimProduct[Subcategory],
                DimProduct[ProductName]
            )
        )
    )
RETURN
    DIVIDE ( CurrentSales, ParentSales )
~~~

Ở Grand Total, tử số và mẫu số cùng là tổng doanh thu trong các filter context ngoài ba cột hierarchy nên tỷ lệ bằng 100% nếu tổng doanh thu khác 0. Chỉ dùng khi định nghĩa báo cáo yêu cầu hiển thị tỷ trọng tổng bằng 100%.

## 12. ISINSCOPE trong nhiều hierarchy khác nhau

Một Matrix có thể dùng các phân cấp khác nhau theo trang hoặc theo field parameter, ví dụ:

- Product: Category → Subcategory → Product.
- Geography: Region → Province → Store.
- Organization: Division → Department → Employee.

Không thể chỉ kiểm tra các cột Product nếu visual đang dùng Geography. Cần xác định rõ các cột grouping thực tế.

Ví dụ measure nhận diện địa lý:

~~~dax
Geography Level =
SWITCH (
    TRUE (),
    ISINSCOPE ( DimStore[StoreName] ), "Store",
    ISINSCOPE ( DimStore[Province] ), "Province",
    ISINSCOPE ( DimStore[Region] ), "Region",
    "All Regions"
)
~~~

Nếu một visual cho phép người dùng chuyển hierarchy bằng field parameter, measure cần xét tất cả các cột có thể được chọn. Khi danh sách hierarchy dài, cân nhắc tách measure theo từng phân cấp để dễ bảo trì.

## 13. Kiểm thử ISINSCOPE trong Matrix

Không chỉ kiểm tra khi mở đầy đủ hierarchy. Hãy thử từng trạng thái:

1. Chỉ hiển thị Category.
2. Expand một Category để xem Subcategory.
3. Expand một Subcategory để xem Product.
4. Thu gọn về Subcategory.
5. Thu gọn toàn bộ về Category.
6. Chọn một Category bằng slicer.
7. Chọn nhiều Category bằng slicer.
8. Chọn một Product bằng slicer khi đang ở Grand Total.
9. Bật/tắt subtotal và grand total.
10. Kiểm tra dưới các RLS role nếu mô hình có bảo mật theo hàng.

Tạo measure Product Scope Diagnostic ở phần 5 để xem trạng thái TRUE/FALSE khi thao tác. Nếu nhãn cấp không thay đổi như mong đợi, kiểm tra trường Matrix đang dùng có đúng là cột được truyền vào ISINSCOPE không.

### 13.1. Kiểm tra bằng DAX query

Có thể kiểm tra các tổ hợp grouping bằng SUMMARIZECOLUMNS:

~~~dax
EVALUATE
    SUMMARIZECOLUMNS (
        DimProduct[Category],
        DimProduct[Subcategory],
        DimProduct[ProductName],
        "Level", [Product Hierarchy Level],
        "Net Sales", [Net Sales]
    )
~~~

Query này nhóm theo cả ba cột và trả về các nhóm chi tiết có dữ liệu. Nó không tự tạo tất cả subtotal giống Matrix. Để kiểm tra subtotal và grand total, dùng Matrix thật hoặc bổ sung ROLLUPADDISSUBTOTAL trong DAX query.

### 13.2. Dùng Performance Analyzer khi cần tái hiện visual

Nếu kết quả DAX Query View khác Matrix:

- Mở Performance Analyzer.
- Bắt đầu recording.
- Refresh visual.
- Sao chép query do visual tạo ra.
- Kiểm tra các cột group-by và subtotal trong query.
- So sánh với điều kiện ISINSCOPE của measure.

DAX query độc lập không tự nhận mọi slicer và visual filter đang hoạt động trên report page. Phải tái tạo filter context tương ứng khi thử nghiệm ngoài visual.

## 14. Lỗi thường gặp khi dùng ISINSCOPE

| Triệu chứng | Nguyên nhân | Cách xử lý |
|---|---|---|
| Product detail bị nhận là Category | SWITCH kiểm tra Category trước Product. | Kiểm tra cấp sâu nhất trước. |
| Grand Total bị nhận là Category | Dùng HASONEVALUE thay cho ISINSCOPE hoặc có nhánh logic khác. | Kiểm tra scope từng cột bằng measure diagnostic. |
| ISINSCOPE luôn FALSE | Measure kiểm tra cột không nằm trong Rows/grouping của Matrix. | Dùng đúng cột đang làm cấp phân cấp. |
| Subtotal không được nhận diện | Cột hierarchy bị thay bằng cột khác hoặc visual không group theo cột mong muốn. | Kiểm tra Rows và field parameter. |
| Tỷ trọng theo cha lớn hơn 100% | Parent denominator chưa loại đúng filter cấp hiện tại hoặc dữ liệu có khóa/trùng lặp. | Kiểm tra REMOVEFILTERS, grain và relationship. |
| Slicer Category không ảnh hưởng mẫu số | REMOVEFILTERS(Category) đã xóa cả filter trên cùng cột. | Xác định cần tổng toàn bộ hay trong selection; cân nhắc ALLSELECTED. |
| Tỷ lệ Grand Total trống | Measure chủ động trả BLANK khi không có cấp nào trong scope. | Giữ BLANK hoặc viết nhánh Total theo chính sách. |
| Scope diagnostic khác khi đổi field parameter | Visual đã đổi cột grouping. | Bổ sung điều kiện cho các cột có thể được chọn. |
| Matrix có một Category nhưng ISINSCOPE FALSE | Đó là Grand Total bị giới hạn bởi slicer, không phải Category row. | Phân biệt grouping level với số lượng giá trị trong filter context. |
| Tên sản phẩm trùng làm tỷ trọng sai | ProductName không xác định duy nhất leaf row. | Dùng ProductKey làm cấp leaf và kiểm tra ProductKey trong ISINSCOPE. |
| Measure trả text ở cột số | SWITCH trộn text và số hoặc dùng FORMAT. | Tách measure số và measure nhãn. |
| DAX query không có subtotal | SUMMARIZECOLUMNS đang group chi tiết, chưa dùng rollup. | Dùng Matrix hoặc ROLLUPADDISSUBTOTAL để kiểm tra subtotal. |

## 15. Bài tập độc lập: nhận diện cấp và tính tỷ trọng theo cha

Một doanh nghiệp dùng Matrix với Rows theo thứ tự:

**Category → Subcategory → ProductName**

Dữ liệu doanh thu:

| Category | Subcategory | ProductName | Net Sales |
|---|---|---|---:|
| Electronics | Computers | Notebook A | 50.000.000 |
| Electronics | Computers | Notebook B | 30.000.000 |
| Electronics | Phones | Phone X | 20.000.000 |
| Home Appliances | Kitchen | Blender | 60.000.000 |
| Home Appliances | Laundry | Washer | 40.000.000 |

Measure cơ sở:

~~~dax
Net Sales =
SUM ( FactSales[NetSalesVND] )
~~~

Chủ báo cáo yêu cầu:

- Product hiển thị tỷ trọng trong Subcategory.
- Subcategory hiển thị tỷ trọng trong Category.
- Category hiển thị tỷ trọng trong tổng doanh thu.
- Grand Total để BLANK.

### 15.1. Yêu cầu

1. Viết measure nhận diện cấp hiện tại.
2. Viết measure Product Scope Diagnostic.
3. Viết measure Sales % of Parent.
4. Xác định scope ở Category subtotal, Subcategory subtotal, Product detail và Grand Total.
5. Tính tỷ trọng của Notebook A, Computers và Electronics.
6. Giải thích vì sao cần kiểm tra ProductName trước Category.
7. Nêu kết quả nếu slicer chỉ chọn Electronics nhưng Matrix đang ở Grand Total.
8. Giải thích tác động của REMOVEFILTERS(Category) khi có slicer Category.

### 15.2. Đáp án tự đối chiếu

Measure nhận diện cấp:

~~~dax
Product Hierarchy Level =
SWITCH (
    TRUE (),
    ISINSCOPE ( DimProduct[ProductName] ), "Product",
    ISINSCOPE ( DimProduct[Subcategory] ), "Subcategory",
    ISINSCOPE ( DimProduct[Category] ), "Category",
    "Grand Total"
)
~~~

Measure tỷ trọng:

~~~dax
Sales % of Parent =
VAR CurrentSales = [Net Sales]
VAR ParentSales =
    SWITCH (
        TRUE (),
        ISINSCOPE ( DimProduct[ProductName] ),
            CALCULATE (
                [Net Sales],
                REMOVEFILTERS ( DimProduct[ProductName] )
            ),
        ISINSCOPE ( DimProduct[Subcategory] ),
            CALCULATE (
                [Net Sales],
                REMOVEFILTERS ( DimProduct[Subcategory] )
            ),
        ISINSCOPE ( DimProduct[Category] ),
            CALCULATE (
                [Net Sales],
                REMOVEFILTERS ( DimProduct[Category] )
            ),
        BLANK ()
    )
RETURN
    DIVIDE ( CurrentSales, ParentSales )
~~~

Scope:

| Dòng | Category | Subcategory | ProductName | Level |
|---|---:|---:|---:|---|
| Category subtotal | TRUE | FALSE | FALSE | Category |
| Subcategory subtotal | TRUE | TRUE | FALSE | Subcategory |
| Product detail | TRUE | TRUE | TRUE | Product |
| Grand Total | FALSE | FALSE | FALSE | Grand Total |

Tỷ trọng:

- Notebook A = 50.000.000 / 80.000.000 = **62,5%**.
- Computers = 80.000.000 / 100.000.000 = **80%**.
- Electronics = 100.000.000 / 200.000.000 = **50%**.
- Grand Total = **BLANK** theo yêu cầu.

Nếu slicer chỉ chọn Electronics nhưng Matrix đang ở Grand Total, Category có thể chỉ còn một giá trị trong filter context. HASONEVALUE(Category) có thể TRUE, nhưng ISINSCOPE(Category) vẫn FALSE vì Grand Total không group theo Category.

REMOVEFILTERS(Category) xóa filter trên cột Category trong phép tính mẫu số. Do đó, ở dòng Electronics, mẫu số có thể bao gồm cả Home Appliances. Nếu cần tỷ trọng bên trong tập Category đang chọn, phải thiết kế mẫu số theo selection bằng ALLSELECTED hoặc logic phù hợp và kiểm thử với slicer.

## 16. Checklist trước khi phát hành Matrix có hierarchy

- [ ] Đã xác định thứ tự cấp trong Rows.
- [ ] Các cột dùng trong ISINSCOPE khớp với cột grouping của Matrix.
- [ ] Cấp leaf xác định đúng một thực thể, dùng khóa nếu nhãn không duy nhất.
- [ ] SWITCH(TRUE()) kiểm tra cấp sâu nhất trước.
- [ ] Có nhánh riêng cho Grand Total.
- [ ] Đã phân biệt ISINSCOPE với HASONEVALUE và ISFILTERED.
- [ ] Đã kiểm tra Category, Subcategory và Product detail.
- [ ] Đã kiểm tra drill down, drill up và expand/collapse.
- [ ] Đã kiểm tra subtotal bật/tắt và grand total.
- [ ] Đã kiểm tra slicer một lựa chọn và nhiều lựa chọn.
- [ ] Đã xác định REMOVEFILTERS có xóa filter từ slicer cùng cột hay không.
- [ ] Đã xác định mẫu số là tổng toàn bộ hay tổng trong selection.
- [ ] Đã kiểm tra tỷ trọng ở từng cấp bằng phép tính độc lập.
- [ ] Đã kiểm tra khóa trùng và relationship cardinality.
- [ ] Đã kiểm tra measure dưới đúng RLS role.
- [ ] Measure số và measure nhãn được tách riêng.
- [ ] Đã kiểm tra query của visual nếu DAX Query View cho kết quả khác Matrix.
- [ ] Đã ghi rõ ý nghĩa tỷ trọng và quy tắc Grand Total cho người dùng báo cáo.

## 17. Tài liệu tham khảo kỹ thuật

Đối chiếu tài liệu Microsoft hiện hành khi triển khai DAX:

1. [ISINSCOPE function (DAX)](https://learn.microsoft.com/dax/isinscope-function-dax) — kiểm tra cột có nằm trong scope của cấp grouping hiện tại hay không.
2. [HASONEVALUE function (DAX)](https://learn.microsoft.com/dax/hasonevalue-function-dax) — kiểm tra filter context có đúng một giá trị phân biệt.
3. [ISFILTERED function (DAX)](https://learn.microsoft.com/dax/isfiltered-function-dax) — kiểm tra filter trực tiếp trên cột hoặc bảng.
4. [SWITCH function (DAX)](https://learn.microsoft.com/dax/switch-function-dax) — chọn kết quả theo các điều kiện.
5. [REMOVEFILTERS function (DAX)](https://learn.microsoft.com/dax/removefilters-function-dax) — xóa bộ lọc trong phép tính.
6. [ALLSELECTED function (DAX)](https://learn.microsoft.com/dax/allselected-function-dax) — làm việc với ngữ cảnh lựa chọn bên ngoài trong visual.
7. [Matrix visual in Power BI](https://learn.microsoft.com/power-bi/visuals/power-bi-visualization-matrix-visual) — cấu hình phân cấp, subtotal và drill trong Matrix.

**Ghi nhớ:** ISINSCOPE trả lời câu hỏi “cột này có phải cấp grouping hiện tại của Matrix không?”. Nó khác HASONEVALUE, vốn chỉ kiểm tra số giá trị còn lại trong filter context. Với hierarchy, hãy kiểm tra từ cấp sâu nhất lên cấp cha, viết nhánh Grand Total rõ ràng và kiểm tra tác động của slicer lên mẫu số. Khi scope và filter context được hiểu đúng, measure theo từng cấp sẽ dễ kiểm thử, giải thích và duy trì hơn.
