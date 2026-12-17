# Dùng CALCULATE để thay đổi bộ lọc của một measure

Trong Power BI, cùng một measure doanh thu có thể trả lời nhiều câu hỏi khác nhau tùy bộ lọc đang áp dụng. Người xem chọn một khu vực trên slicer, biểu đồ lọc theo tháng, hoặc bảng chỉ hiển thị một nhóm sản phẩm. **CALCULATE** cho phép measure thay đổi hoặc bổ sung các bộ lọc đó ngay trong phép tính.

Ví dụ, từ measure tổng doanh thu, ta có thể tạo doanh thu chỉ của đơn đã thanh toán, doanh thu của nhóm Điện tử, doanh thu trên tất cả khu vực hoặc tỷ trọng của một nhóm hàng trên tổng được chọn. Hiểu đúng cách CALCULATE thay thế, giao hoặc loại bỏ bộ lọc giúp tránh những chỉ số nhìn có vẻ hợp lý nhưng trả lời sai câu hỏi nghiệp vụ.

Bài học thuộc chương **Ngữ cảnh tính toán DAX** của mô-đun **BUSINESS_INTELLIGENCE**. Sau khi hoàn thành, người học có thể:

1. Giải thích CALCULATE đánh giá một biểu thức trong filter context đã được điều chỉnh.
2. Viết measure dùng CALCULATE với điều kiện lọc trên một cột.
3. Phân biệt hành vi thay thế bộ lọc mặc định với giao bộ lọc bằng KEEPFILTERS.
4. Loại bỏ một phần hoặc toàn bộ bộ lọc bằng REMOVEFILTERS.
5. Dùng FILTER khi điều kiện lọc cần đánh giá một biểu thức phức tạp hoặc một measure.
6. Kết hợp nhiều điều kiện trong cùng CALCULATE.
7. Đọc kết quả measure trong slicer, visual và ngữ cảnh tổng.
8. Kiểm tra measure bằng dữ liệu mẫu và các tổng kiểm soát độc lập.

## 1. Filter context và vai trò của CALCULATE

### 1.1. Filter context là gì?

Filter context (ngữ cảnh bộ lọc) là tập điều kiện đang giới hạn những dòng dữ liệu mà một biểu thức DAX được phép tính. Bộ lọc có thể đến từ:

- Slicer trên trang báo cáo, ví dụ chọn khu vực North.
- Bộ lọc ở cấp visual, page hoặc report.
- Trường nằm trên hàng/cột của Table hoặc Matrix.
- Quan hệ giữa dimension và fact trong mô hình.
- Các điều kiện được thêm trực tiếp trong measure bằng CALCULATE.

Ví dụ, measure tổng doanh thu:

~~~dax
Total Sales =
SUM ( FactSales[AmountVND] )
~~~

Nếu không có bộ lọc nào, measure tính tổng mọi dòng trong FactSales. Nếu người xem chọn Region = North, quan hệ từ DimRegion sang FactSales truyền bộ lọc và measure chỉ tính các giao dịch ở North.

### 1.2. CALCULATE thay đổi ngữ cảnh bộ lọc

Cú pháp cơ bản:

~~~dax
CALCULATE (
    <expression>,
    <filter1>,
    <filter2>,
    ...
)
~~~

- **expression:** biểu thức hoặc measure cần tính lại.
- **filter:** điều kiện hoặc bảng bộ lọc được áp dụng khi tính expression.

Ví dụ:

~~~dax
Paid Sales =
CALCULATE (
    [Total Sales],
    FactSales[Status] = "PAID"
)
~~~

Measure này tính [Total Sales] trong ngữ cảnh có Status = PAID. Các bộ lọc khác như ngày, khu vực và nhóm hàng vẫn có hiệu lực, trừ khi measure có thêm điều kiện thay đổi chúng.

### 1.3. CALCULATE không thay thế measure gốc

[Total Sales] vẫn là measure tổng doanh thu dùng chung. Paid Sales chỉ gọi lại measure đó trong một ngữ cảnh được điều chỉnh.

Cách tổ chức này có lợi vì:

- Measure cơ sở chỉ định nghĩa một lần cách tính doanh thu.
- Measure nghiệp vụ thể hiện rõ bộ lọc riêng.
- Các measure có thể dùng lại trong KPI, Matrix, biểu đồ và measure khác.
- Dễ kiểm tra phần nào là logic tính toán, phần nào là logic lọc.

Không cần tạo một cột mới trong bảng dữ liệu cho mỗi cách lọc. Bộ lọc có thể được áp dụng khi measure được đánh giá.

## 2. Bộ dữ liệu thực hành và mô hình

### 2.1. Dữ liệu mẫu

Dùng bảng FactSales có một dòng cho mỗi giao dịch bán hàng. Các dòng sau là dữ liệu giả định cho kỳ 01–08/11/2026, đơn vị tiền VND.

| SaleID | Date | Region | Category | Status | AmountVND |
|---|---|---|---|---|---:|
| T001 | 01/11/2026 | North | Electronics | PAID | 100.000 |
| T002 | 02/11/2026 | North | Furniture | PAID | 150.000 |
| T003 | 03/11/2026 | South | Electronics | PAID | 200.000 |
| T004 | 04/11/2026 | South | Furniture | CANCELLED | 120.000 |
| T005 | 05/11/2026 | North | Electronics | PAID | 80.000 |
| T006 | 06/11/2026 | South | Furniture | PAID | 170.000 |
| T007 | 07/11/2026 | North | Furniture | PAID | 90.000 |
| T008 | 08/11/2026 | South | Electronics | PAID | 110.000 |

### 2.2. Mô hình đề xuất

Trong mô hình star schema, có thể tách các thuộc tính dùng để lọc thành dimension:

- FactSales: SaleID, Date, RegionKey, CategoryKey, Status, AmountVND.
- DimDate: Date, Year, Month, YearMonth.
- DimRegion: RegionKey, Region.
- DimCategory: CategoryKey, Category.

Tạo quan hệ 1:* từ DimDate, DimRegion và DimCategory tới FactSales, hướng lọc Single từ dimension sang fact. Status có thể nằm trực tiếp trong FactSales trong ví dụ này; nếu có DimStatus riêng thì điều kiện lọc tương ứng có thể đặt trên dimension đó.

Để đoạn DAX ngắn gọn, các bảng mẫu dưới đây dùng cột Region và Category trực tiếp trong FactSales khi cần minh họa; trong mô hình đã tách dimension, hãy thay bằng DimRegion[Region] hoặc DimCategory[Category]. Các ví dụ dùng DimRegion và DimCategory sẽ thể hiện cách lọc theo star schema.

### 2.3. Tổng kiểm soát độc lập

Trước khi viết measure, tính các tổng trực tiếp từ tám dòng mẫu:

| Chỉ tiêu | Số dòng | AmountVND |
|---|---:|---:|
| Tất cả giao dịch | 8 | **1.020.000** |
| PAID | 7 | **900.000** |
| CANCELLED | 1 | **120.000** |
| Electronics | 4 | **490.000** |
| Furniture | 4 | **530.000** |
| North | 4 | **420.000** |
| South | 4 | **600.000** |

Một số tổng kết hợp để kiểm tra measure:

| Điều kiện | AmountVND |
|---|---:|
| PAID + North | **420.000** |
| PAID + South | **480.000** |
| Electronics + North | **180.000** |
| Electronics + South | **310.000** |
| PAID + Electronics | **490.000** |
| PAID + Furniture | **410.000** |

Tổng North và South bằng 1.020.000 VND. Tổng Electronics và Furniture cũng bằng 1.020.000 VND. Tổng PAID và CANCELLED bằng 1.020.000 VND.

## 3. Tạo measure cơ sở và bộ lọc đơn giản

### 3.1. Measure tổng doanh thu

~~~dax
Total Sales =
SUM ( FactSales[AmountVND] )
~~~

Đặt measure này vào Card sẽ hiển thị 1.020.000 VND nếu không có bộ lọc. Đưa DimRegion[Region] vào hàng Matrix sẽ cho North = 420.000 và South = 600.000.

### 3.2. Lọc một trạng thái bằng CALCULATE

~~~dax
Paid Sales =
CALCULATE (
    [Total Sales],
    FactSales[Status] = "PAID"
)
~~~

Measure này chỉ tính các giao dịch PAID:

- Tổng Paid Sales = 900.000 VND.
- Trong ngữ cảnh Region = North, kết quả = 420.000 VND.
- Trong ngữ cảnh Region = South, kết quả = 480.000 VND.

Bộ lọc Status = PAID được thêm vào, còn bộ lọc Region từ visual vẫn được giữ.

### 3.3. Lọc một nhóm hàng

~~~dax
Electronics Sales =
CALCULATE (
    [Total Sales],
    DimCategory[Category] = "Electronics"
)
~~~

Kết quả là 490.000 VND. Nếu Matrix có Region trên hàng, measure vẫn giữ bộ lọc Region:

| Region | Electronics Sales |
|---|---:|
| North | **180.000** |
| South | **310.000** |
| **Tổng** | **490.000** |

Nếu dùng FactSales[Category] thay cho DimCategory[Category], điều kiện cũng có thể hoạt động trên bảng fact; tuy nhiên trong mô hình star schema nên ưu tiên lọc bằng dimension.

### 3.4. Kết hợp nhiều bộ lọc

Có thể truyền nhiều điều kiện vào một CALCULATE:

~~~dax
Paid Electronics Sales =
CALCULATE (
    [Total Sales],
    FactSales[Status] = "PAID",
    DimCategory[Category] = "Electronics"
)
~~~

Hai điều kiện cùng được áp dụng. Kết quả tổng là 490.000 VND vì tất cả giao dịch Electronics trong mẫu đều PAID.

Trong ngữ cảnh Region = North, kết quả là 180.000 VND; trong South, kết quả là 310.000 VND. CALCULATE vẫn giữ các bộ lọc hiện có trên những cột khác không bị điều kiện mới thay thế.

### 3.5. Dùng điều kiện nhiều giá trị

Dùng toán tử IN khi cần chọn một tập giá trị:

~~~dax
North And South Sales =
CALCULATE (
    [Total Sales],
    DimRegion[Region] IN { "North", "South" }
)
~~~

Với dữ liệu mẫu, kết quả là 1.020.000 VND. Nếu dimension có thêm khu vực khác, điều kiện trên vẫn chỉ chọn North và South.

Có thể kết hợp IN với Status hoặc Category trong cùng CALCULATE. Hãy đặt điều kiện trên cột có ý nghĩa nghiệp vụ và kiểm tra xem nó có thay thế lựa chọn hiện có trên cùng cột hay không.

## 4. Thay thế bộ lọc hiện có hay giao bộ lọc?

Đây là điểm quan trọng nhất khi dùng CALCULATE. Với một điều kiện Boolean thông thường, CALCULATE **thay thế bộ lọc hiện có trên chính cột được điều kiện đó chỉ định**. Các bộ lọc trên cột khác vẫn được giữ.

### 4.1. Ví dụ bộ lọc Category đang có trên slicer

Giả sử người xem chọn Category = Furniture trên slicer. Khi đó:

- Total Sales = 530.000 VND.
- Nếu measure thêm điều kiện Category = Electronics bằng CALCULATE thông thường, bộ lọc Furniture trên cùng cột Category bị thay thế.
- Electronics Sales trả về 490.000 VND, dù slicer đang chọn Furniture.

Measure:

~~~dax
Electronics Sales =
CALCULATE (
    [Total Sales],
    DimCategory[Category] = "Electronics"
)
~~~

Điều kiện mới trên DimCategory[Category] thay lựa chọn hiện tại của chính cột đó. Bộ lọc Region, Date và Status vẫn còn hiệu lực.

### 4.2. Dùng KEEPFILTERS để lấy phần giao

Nếu mục đích là chỉ lấy Electronics **trong tập Category người xem đã chọn**, hãy bọc điều kiện bằng KEEPFILTERS:

~~~dax
Electronics Sales - Keep Selection =
CALCULATE (
    [Total Sales],
    KEEPFILTERS (
        DimCategory[Category] = "Electronics"
    )
)
~~~

Kết quả:

| Lựa chọn Category trên slicer | Electronics Sales | Electronics Sales - Keep Selection |
|---|---:|---:|
| Không lọc Category | 490.000 | 490.000 |
| Furniture | 490.000 | *(blank)* |
| Electronics | 490.000 | 490.000 |
| Electronics và Furniture | 490.000 | 490.000 |

Không có giao giữa Furniture và Electronics nên kết quả KEEPFILTERS là blank. Nếu người xem chọn cả hai nhóm, phần giao chỉ còn Electronics.

### 4.3. KEEPFILTERS với trạng thái thanh toán

Tình huống tương tự xảy ra với Status. Giả sử slicer đang dùng chính cột FactSales[Status] và chọn CANCELLED:

~~~dax
Paid Sales =
CALCULATE (
    [Total Sales],
    FactSales[Status] = "PAID"
)
~~~

Paid Sales vẫn trả về PAID vì điều kiện Status = PAID thay thế bộ lọc CANCELLED trên cùng cột. Nếu mô hình có DimStatus riêng, hãy dùng DimStatus[Status] nhất quán trong cả slicer và filter argument để kiểm tra hành vi thay thế trên cùng cột dimension.

Nếu cần giao điều kiện:

~~~dax
Paid Sales - Keep Status =
CALCULATE (
    [Total Sales],
    KEEPFILTERS (
        FactSales[Status] = "PAID"
    )
)
~~~

Khi slicer chọn CANCELLED, measure thứ hai trả về blank. Khi slicer chọn PAID, kết quả là 900.000 VND.

### 4.4. Khi nào dùng mỗi cách?

- Dùng CALCULATE thông thường khi measure cần áp đặt một định nghĩa cố định, ví dụ Paid Sales luôn chỉ tính PAID bất kể slicer Status.
- Dùng KEEPFILTERS khi điều kiện measure phải tôn trọng lựa chọn hiện tại và chỉ lấy phần giao, ví dụ một measure chỉ hiển thị Electronics trong các nhóm người dùng đang chọn.
- Viết rõ ý định trong tên measure và mô tả KPI để người xem không hiểu nhầm kết quả.

KEEPFILTERS không có nghĩa là giữ mọi bộ lọc trong báo cáo bằng mọi giá. Nó điều chỉnh cách bộ lọc được áp dụng cho biểu thức filter tương ứng; các điều kiện trên cột khác vẫn tuân theo quy tắc CALCULATE thông thường.

## 5. Loại bỏ bộ lọc bằng REMOVEFILTERS

Đôi khi cần tính tổng trên toàn bộ một chiều phân tích trong khi vẫn giữ các bộ lọc khác. REMOVEFILTERS xóa bộ lọc khỏi bảng hoặc cột được chỉ định trong CALCULATE.

### 5.1. Tính doanh thu bất kể khu vực

~~~dax
Sales All Regions =
CALCULATE (
    [Total Sales],
    REMOVEFILTERS ( DimRegion )
)
~~~

Nếu người xem chọn North, Total Sales là 420.000 VND. Sales All Regions trả về 1.020.000 VND vì mọi bộ lọc trên DimRegion đã được xóa.

Nếu người xem đồng thời chọn Electronics, measure vẫn giữ Category = Electronics và trả về 490.000 VND. REMOVEFILTERS(DimRegion) chỉ xóa bộ lọc khu vực, không xóa bộ lọc nhóm hàng.

### 5.2. Xóa bộ lọc một cột hoặc toàn bảng dimension

Có thể chỉ xóa bộ lọc trên cột Category:

~~~dax
Sales All Categories =
CALCULATE (
    [Total Sales],
    REMOVEFILTERS ( DimCategory[Category] )
)
~~~

Hoặc xóa toàn bộ bộ lọc trên dimension:

~~~dax
Sales All Category Attributes =
CALCULATE (
    [Total Sales],
    REMOVEFILTERS ( DimCategory )
)
~~~

Khác biệt:

- REMOVEFILTERS(DimCategory[Category]) xóa bộ lọc trên cột Category; bộ lọc trên các cột khác của DimCategory, chẳng hạn CategoryGroup, có thể vẫn còn.
- REMOVEFILTERS(DimCategory) xóa các bộ lọc từ toàn bộ bảng DimCategory.

Chọn phạm vi nhỏ nhất đủ đáp ứng yêu cầu. Nếu chỉ muốn bỏ bộ lọc Category, không nên xóa mọi thuộc tính của dimension khi mô hình có thêm nhóm ngành hoặc phân cấp sản phẩm.

### 5.3. Tính tỷ trọng trong tổng các nhóm hàng

Measure tổng doanh thu:

~~~dax
Total Sales =
SUM ( FactSales[AmountVND] )
~~~

Measure mẫu số bỏ bộ lọc Category:

~~~dax
Sales All Categories =
CALCULATE (
    [Total Sales],
    REMOVEFILTERS ( DimCategory )
)
~~~

Tỷ trọng:

~~~dax
Category Share =
DIVIDE (
    [Total Sales],
    [Sales All Categories]
)
~~~

Nếu Matrix đặt DimCategory[Category] trên hàng:

| Category | Total Sales | Sales All Categories | Category Share |
|---|---:|---:|---:|
| Electronics | 490.000 | 1.020.000 | **48,04%** |
| Furniture | 530.000 | 1.020.000 | **51,96%** |
| **Tổng** | **1.020.000** | **1.020.000** | **100,00%** |

Mẫu số xóa bộ lọc Category để mỗi hàng chia cho tổng hai nhóm, nhưng vẫn giữ các bộ lọc khác như Date, Region hoặc Status. Nếu người xem chọn Region = North, Electronics Share là 180.000 / 420.000 = **42,86%**.

### 5.4. REMOVEFILTERS và ALL

Trong CALCULATE, ALL có thể được dùng như một filter modifier để xóa bộ lọc, ví dụ:

~~~dax
Sales All Regions - ALL =
CALCULATE (
    [Total Sales],
    ALL ( DimRegion )
)
~~~

Với mục đích chỉ xóa bộ lọc, REMOVEFILTERS thường diễn đạt ý định rõ hơn. ALL còn có thể trả về một bảng không bị lọc khi được dùng trong biểu thức bảng; REMOVEFILTERS là hàm xóa bộ lọc, không dùng để trả về bảng.

Không dùng REMOVEFILTERS(FactSales) hoặc ALL(FactSales) nếu chỉ muốn bỏ một slicer khu vực. Xóa bộ lọc quá rộng có thể làm measure bỏ qua cả những giới hạn ngày, sản phẩm hoặc trạng thái mà nghiệp vụ vẫn cần giữ.

## 6. Dùng FILTER khi điều kiện phức tạp

Với điều kiện đơn giản trên một cột, ưu tiên biểu thức Boolean trực tiếp trong CALCULATE. Khi cần đánh giá một bảng hoặc một measure cho từng giá trị, dùng FILTER để tạo tập dòng thỏa điều kiện.

### 6.1. Điều kiện Boolean cho một cột

Ví dụ chỉ tính giao dịch có giá trị từ 150.000 VND trở lên:

~~~dax
Sales 150K Or More =
CALCULATE (
    [Total Sales],
    FactSales[AmountVND] >= 150000
)
~~~

Điều kiện Boolean này lọc trên một cột của FactSales. Nó thay bộ lọc hiện có trên FactSales[AmountVND], nhưng giữ bộ lọc trên Region, Category, Date và Status.

Khi điều kiện đơn giản, cách viết trực tiếp thường dễ đọc và có thể được engine tối ưu tốt hơn so với bọc FILTER trên toàn bộ fact.

### 6.2. FILTER với một measure

Giả sử muốn tính doanh thu của những nhóm hàng có Paid Sales lớn hơn 450.000 VND. Điều kiện này dựa trên measure, vì vậy cần duyệt từng Category rồi kiểm tra kết quả measure:

~~~dax
Sales From High Paid Categories =
CALCULATE (
    [Total Sales],
    FILTER (
        VALUES ( DimCategory[Category] ),
        [Paid Sales] > 450000
    )
)
~~~

Cách hoạt động:

1. VALUES lấy danh sách Category trong ngữ cảnh hiện tại.
2. FILTER duyệt từng Category.
3. Với mỗi Category, measure Paid Sales được đánh giá trong ngữ cảnh của Category đó.
4. FILTER trả về các Category có Paid Sales lớn hơn 450.000 VND.
5. CALCULATE tính Total Sales chỉ cho tập Category được trả về.

Với dữ liệu mẫu:

- Electronics có Paid Sales = 490.000 VND, đạt điều kiện.
- Furniture có Paid Sales = 410.000 VND, không đạt.
- Kết quả Sales From High Paid Categories = 490.000 VND.

Dùng VALUES giúp danh sách Category ban đầu tôn trọng bộ lọc hiện có. Nếu người xem chọn Furniture trên slicer, tập đang xét chỉ có Furniture; measure trả về blank vì Furniture không vượt ngưỡng.

### 6.3. FILTER và KEEPFILTERS có vai trò khác nhau

- FILTER tạo một bảng chứa những dòng/giá trị thỏa điều kiện.
- KEEPFILTERS thay đổi cách điều kiện của CALCULATE kết hợp với bộ lọc đang có trên cùng cột.
- Có thể dùng cả hai khi cần, nhưng phải hiểu tập giá trị FILTER trả về và phạm vi bộ lọc hiện tại.

Không dùng FILTER(FactSales, ...) theo thói quen cho mọi điều kiện. Lọc toàn bộ bảng fact có thể tạo filter rộng hơn cần thiết và tốn tài nguyên. Với điều kiện đơn giản, ưu tiên Boolean filter; với điều kiện dựa trên measure hoặc logic phức tạp, FILTER trên bảng/column cần thiết thường rõ ràng hơn.

### 6.4. Giới hạn của Boolean filter

Biểu thức Boolean trực tiếp trong CALCULATE có quy tắc:

- Tham chiếu cột thuộc một bảng trong filter expression.
- Không tham chiếu measure trực tiếp trong biểu thức Boolean.
- Không đặt một CALCULATE khác lồng trong biểu thức Boolean đó.
- Khi cần điều kiện dựa trên measure hoặc logic phải duyệt tập dòng, dùng FILTER với bảng phù hợp.

Ví dụ sau không hợp lệ vì measure không thể được đặt trực tiếp như một Boolean filter argument:

~~~dax
-- Không dùng dạng này
CALCULATE (
    [Total Sales],
    [Paid Sales] > 450000
)
~~~

Dùng FILTER như ví dụ 6.2 để đánh giá measure trên từng Category.

## 7. Kết hợp bộ lọc và hiểu phạm vi tác động

### 7.1. Mỗi điều kiện có thể tác động tới một chiều khác nhau

~~~dax
Paid Electronics - North =
CALCULATE (
    [Total Sales],
    FactSales[Status] = "PAID",
    DimCategory[Category] = "Electronics",
    DimRegion[Region] = "North"
)
~~~

Kết quả là **180.000 VND**: chỉ còn T001 và T005. Ba điều kiện được áp dụng đồng thời; bộ lọc ngày từ slicer vẫn được giữ nếu có.

### 7.2. Kết hợp lọc và loại bỏ lọc

~~~dax
Paid Sales - All Regions =
CALCULATE (
    [Total Sales],
    FactSales[Status] = "PAID",
    REMOVEFILTERS ( DimRegion )
)
~~~

Measure luôn chỉ tính PAID nhưng không phụ thuộc bộ lọc Region. Bộ lọc Category và Date vẫn có hiệu lực.

Ví dụ:

- Không lọc Category: 900.000 VND.
- Category = Electronics: 490.000 VND.
- Category = Furniture: 410.000 VND.

### 7.3. Đừng giả định các filter arguments chạy tuần tự

Các filter arguments trong CALCULATE được đánh giá độc lập trong ngữ cảnh ban đầu trước khi được áp dụng vào ngữ cảnh tính expression; chúng không chạy như chuỗi lệnh tuần tự kiểu “điều kiện đầu sửa bảng rồi điều kiện sau đọc bảng đã sửa”. Nếu cần một giá trị trung gian được tính trong ngữ cảnh cụ thể, hãy tính nó rõ ràng bằng VAR rồi dùng trong biểu thức.

Ví dụ, viết điều kiện cho cùng một cột thành một biểu thức duy nhất khi có thể:

~~~dax
North Or South Sales =
CALCULATE (
    [Total Sales],
    DimRegion[Region] IN { "North", "South" }
)
~~~

Điều này dễ đọc và tránh phải suy luận cách nhiều filter arguments tác động lên cùng một cột.

## 8. CALCULATE và context transition

CALCULATE không chỉ thay đổi filter context. Khi được gọi trong một row context, nó còn có thể chuyển row context hiện tại thành filter context. Hành vi này gọi là **context transition**.

Row context thường xuất hiện trong:

- Calculated column.
- Iterator như SUMX, AVERAGEX hoặc FILTER.
- Một số biểu thức DAX duyệt từng dòng hoặc từng giá trị.

### 8.1. Ví dụ trong calculated column

Giả sử thêm calculated column vào DimCategory:

~~~dax
Category Sales (Calculated Column) =
CALCULATE (
    SUM ( FactSales[AmountVND] )
)
~~~

Khi tính từng dòng của DimCategory, CALCULATE chuyển Category hiện tại thành filter context. Quan hệ DimCategory → FactSales truyền bộ lọc xuống fact:

| Category | Category Sales (Calculated Column) |
|---|---:|
| Electronics | 490.000 |
| Furniture | 530.000 |

Calculated column được tính khi refresh model và lưu trong mô hình; nó không tự thay đổi theo slicer báo cáo như measure. Trong báo cáo tương tác, thường nên dùng measure.

### 8.2. Ví dụ trong iterator

~~~dax
Sum Of Category Totals =
SUMX (
    VALUES ( DimCategory[Category] ),
    CALCULATE (
        SUM ( FactSales[AmountVND] )
    )
)
~~~

SUMX tạo row context cho từng Category trong VALUES. CALCULATE chuyển Category của dòng hiện tại thành filter context rồi tính tổng FactSales. Cộng các tổng nhóm hàng trả về 1.020.000 VND.

Khi gọi một measure bên trong iterator, measure invocation tự có cơ chế context transition. Vì vậy không phải lúc nào cũng cần viết CALCULATE tường minh quanh một measure; ví dụ trên dùng biểu thức SUM trực tiếp để thể hiện vai trò của CALCULATE.

## 9. Lỗi thường gặp khi viết CALCULATE

| Triệu chứng | Nguyên nhân thường gặp | Cách xử lý |
|---|---|---|
| Measure bỏ qua lựa chọn trên slicer Category | Điều kiện Category trong CALCULATE thay bộ lọc cùng cột | Xác định measure cần áp đặt hay giao điều kiện; dùng KEEPFILTERS nếu cần giao |
| Paid Sales vẫn hiện doanh thu khi slicer chọn CANCELLED | Điều kiện Status = PAID thay bộ lọc Status hiện có | Đây có thể là hành vi đúng của KPI cố định; dùng KEEPFILTERS nếu muốn tôn trọng lựa chọn slicer |
| Tỷ trọng luôn là 100% ở mọi hàng | Mẫu số vẫn còn filter Category | Dùng REMOVEFILTERS đúng bảng/cột dimension trong mẫu số |
| Tỷ trọng không còn chịu bộ lọc Region hoặc Date | REMOVEFILTERS được đặt quá rộng, xóa cả dimension cần giữ | Chỉ xóa bộ lọc của dimension Category |
| Measure dùng FILTER chạy chậm | FILTER duyệt toàn bộ FactSales trong khi điều kiện chỉ cần một cột | Dùng Boolean filter trực tiếp hoặc FILTER trên tập giá trị nhỏ nhất cần thiết |
| DAX báo lỗi với điều kiện measure > ngưỡng | Measure được dùng trực tiếp như Boolean filter argument | Dùng FILTER trên VALUES của dimension hoặc bảng thích hợp |
| Kết quả tổng khác tổng các hàng | Measure có filter logic riêng ở grand total, hoặc blank/duplicate/relationship | Kiểm tra filter context ở tổng, grain, khóa và quan hệ |
| Measure theo Category không lọc FactSales | Thiếu hoặc sai relationship từ DimCategory tới FactSales | Kiểm tra relationship, cardinality và hướng lọc |
| CALCULATE trong iterator cho kết quả lặp | Row context chưa được chuyển thành filter context cho biểu thức tổng hợp | Dùng CALCULATE đúng vị trí hoặc gọi measure có context transition |
| Dùng ALL(FactSales) làm mất nhiều slicer | Xóa filter toàn bộ fact hoặc expanded table ngoài ý muốn | Dùng REMOVEFILTERS trên dimension cụ thể |

### 9.1. Không nhầm filter trên cùng cột với filter trên cột khác

Ví dụ:

~~~dax
Paid Sales =
CALCULATE (
    [Total Sales],
    FactSales[Status] = "PAID"
)
~~~

Measure thay filter Status, nhưng vẫn giữ Region. Vì vậy nếu chọn North, kết quả là 420.000 VND; nếu chọn South, kết quả là 480.000 VND.

Nếu measure cho kết quả 900.000 VND ở cả hai hàng North và South, hãy kiểm tra xem có dùng REMOVEFILTERS(DimRegion) hoặc ALL quá rộng hay không.

### 9.2. Không dùng KEEPFILTERS chỉ để “giữ mọi thứ”

KEEPFILTERS hữu ích khi cần giao điều kiện của measure với bộ lọc hiện tại trên cùng cột. Nếu nghiệp vụ yêu cầu một KPI cố định, chẳng hạn doanh thu đã thanh toán, thì measure Paid Sales thông thường phải tiếp tục trả về doanh thu PAID ngay cả khi người dùng chọn CANCELLED trên slicer Status.

Điều quan trọng là định nghĩa KPI và hành vi slicer phải nhất quán. Không thay đổi measure chỉ để một visual có số liệu khác mong muốn mà chưa xác nhận ý nghĩa nghiệp vụ.

### 9.3. Kiểm tra measure ở nhiều cấp filter context

Một measure có thể đúng ở Card nhưng sai trong Matrix, hoặc đúng ở tổng nhưng sai khi đặt vào hàng Category. Kiểm tra ít nhất:

- Không có slicer.
- Chọn một Region.
- Chọn một Category.
- Chọn Status.
- Chọn đồng thời Region và Category.
- Xem từng hàng và grand total.

## 10. Quy trình xây dựng và kiểm thử measure

### 10.1. Viết measure theo thứ tự

1. Viết measure cơ sở, ví dụ Total Sales.
2. Xác định KPI cần tính và bộ lọc bắt buộc.
3. Xác định điều kiện mới có thay bộ lọc cùng cột hay cần giao với lựa chọn hiện tại.
4. Xác định bộ lọc nào phải giữ và bộ lọc nào cần loại bỏ.
5. Chọn Boolean filter, KEEPFILTERS, REMOVEFILTERS hoặc FILTER phù hợp.
6. Đặt measure vào Card, Table và Matrix để kiểm tra ở nhiều ngữ cảnh.
7. Đối chiếu với tổng tính độc lập từ dữ liệu nguồn.

### 10.2. Bảng kết quả kiểm thử

| Measure | Không lọc | Điều kiện/ghi chú |
|---|---:|---|
| Total Sales | **1.020.000** | Tất cả giao dịch |
| Paid Sales | **900.000** | Status = PAID |
| Electronics Sales | **490.000** | Category = Electronics |
| Paid Electronics Sales | **490.000** | PAID và Electronics |
| Sales All Regions | **1.020.000** | Xóa filter Region |
| Sales All Categories | **1.020.000** | Xóa filter Category |
| Sales 150K Or More | **520.000** | AmountVND >= 150.000 |
| Sales From High Paid Categories | **490.000** | Paid Sales của Category > 450.000 |

Một số kết quả trong ngữ cảnh cụ thể:

| Ngữ cảnh | Measure | Kết quả |
|---|---|---:|
| Region = North | Total Sales | **420.000** |
| Region = South | Total Sales | **600.000** |
| Region = North | Paid Sales | **420.000** |
| Region = South | Paid Sales | **480.000** |
| Region = North, Category = Electronics | Total Sales | **180.000** |
| Region = South, Category = Electronics | Total Sales | **310.000** |
| Region = North, Category = Electronics | Category Share | **42,86%** |
| Category = Electronics | Category Share | **48,04%** |

### 10.3. Đối chiếu bằng phép tính độc lập

Không chỉ kiểm tra bằng một measure khác dùng lại cùng logic DAX. Hãy đối chiếu trực tiếp các dòng nguồn:

- Total Sales = 100 + 150 + 200 + 120 + 80 + 170 + 90 + 110 = 1.020 nghìn VND.
- Paid Sales = 1.020 - 120 = 900 nghìn VND.
- North = 100 + 150 + 80 + 90 = 420 nghìn VND.
- South = 200 + 120 + 170 + 110 = 600 nghìn VND.
- Electronics = 100 + 200 + 80 + 110 = 490 nghìn VND.
- Furniture = 150 + 120 + 170 + 90 = 530 nghìn VND.
- Electronics Share = 490 / 1.020 = 48,04%.

Các phép tính này độc lập với DAX và giúp phát hiện sai filter context.

## 11. Bài tập thực hành

Dùng bảng FactSales gồm tám giao dịch ở mục 2. Các bài tập độc lập, trừ khi đề bài nêu rõ đang dùng cùng một ngữ cảnh slicer.

### Bài 1 — Measure cơ sở và Paid Sales

1. Viết measure Total Sales.
2. Viết measure Paid Sales bằng CALCULATE.
3. Tính kết quả tổng của hai measure.
4. Khi chọn Region = North, Paid Sales bằng bao nhiêu?

### Bài 2 — Bộ lọc thay thế

Người xem chọn Category = Furniture trên slicer.

1. Viết Electronics Sales bằng CALCULATE.
2. Measure trả về bao nhiêu?
3. Vì sao kết quả vẫn là Electronics dù slicer chọn Furniture?
4. Bộ lọc Region có còn hiệu lực không?

### Bài 3 — Giao bộ lọc bằng KEEPFILTERS

1. Viết Electronics Sales - Keep Selection.
2. Khi slicer chọn Furniture, kết quả là gì?
3. Khi slicer chọn cả Electronics và Furniture, kết quả là gì?
4. Giải thích khác biệt với CALCULATE thông thường.

### Bài 4 — Loại bỏ bộ lọc

1. Viết Sales All Regions.
2. Khi slicer Region chọn North, measure trả về bao nhiêu?
3. Nếu đồng thời chọn Category = Electronics, kết quả là bao nhiêu?
4. Phân biệt REMOVEFILTERS(DimCategory[Category]) với REMOVEFILTERS(DimCategory).

### Bài 5 — Tính tỷ trọng

1. Viết Sales All Categories.
2. Viết Category Share bằng DIVIDE.
3. Tính tỷ trọng Electronics và Furniture khi không có bộ lọc khác.
4. Tính Electronics Share khi Region = North.

### Bài 6 — Điều kiện Boolean và FILTER

1. Viết Sales 150K Or More dùng điều kiện Boolean.
2. Tính kết quả tổng.
3. Viết Sales From High Paid Categories dùng FILTER và VALUES.
4. Vì sao điều kiện [Paid Sales] > 450000 cần FILTER thay vì đặt trực tiếp trong CALCULATE?

### Bài 7 — Kết hợp nhiều điều kiện

Viết measure chỉ tính doanh thu PAID, Electronics và Region = North.

1. Measure có kết quả bao nhiêu?
2. Nếu người xem chọn Region = South trên slicer, kết quả thay đổi thế nào?
3. Vì sao điều kiện Region trong measure thay lựa chọn Region trên slicer?
4. Nếu muốn giao điều kiện North với lựa chọn slicer, cần thay đổi gì?

### Bài 8 — Context transition

1. Nêu row context thường xuất hiện ở đâu.
2. Viết biểu thức SUMX duyệt VALUES(DimCategory[Category]) và dùng CALCULATE để tính tổng từng nhóm.
3. Kết quả tổng là bao nhiêu?
4. Measure được gọi bên trong iterator có cần CALCULATE tường minh trong mọi trường hợp không?

## 12. Gợi ý tự đối chiếu

### Bài 1

~~~dax
Total Sales =
SUM ( FactSales[AmountVND] )
~~~

~~~dax
Paid Sales =
CALCULATE (
    [Total Sales],
    FactSales[Status] = "PAID"
)
~~~

- Total Sales = **1.020.000 VND**.
- Paid Sales = **900.000 VND**.
- Khi Region = North, Paid Sales = **420.000 VND**.

### Bài 2

~~~dax
Electronics Sales =
CALCULATE (
    [Total Sales],
    DimCategory[Category] = "Electronics"
)
~~~

- Kết quả = **490.000 VND**.
- Điều kiện Category = Electronics thay filter Category = Furniture hiện tại.
- Bộ lọc Region vẫn còn vì nó thuộc dimension khác.

### Bài 3

~~~dax
Electronics Sales - Keep Selection =
CALCULATE (
    [Total Sales],
    KEEPFILTERS (
        DimCategory[Category] = "Electronics"
    )
)
~~~

- Slicer Furniture: **blank**, vì giao Furniture và Electronics rỗng.
- Slicer Electronics + Furniture: **490.000 VND**, vì phần giao chỉ còn Electronics.
- CALCULATE thông thường thay filter Category; KEEPFILTERS lấy phần giao.

### Bài 4

~~~dax
Sales All Regions =
CALCULATE (
    [Total Sales],
    REMOVEFILTERS ( DimRegion )
)
~~~

- Chọn North: **1.020.000 VND**.
- Chọn North và Electronics: **490.000 VND**.
- REMOVEFILTERS trên một cột chỉ xóa filter cột đó; trên cả bảng dimension sẽ xóa filter từ mọi cột của dimension.

### Bài 5

~~~dax
Sales All Categories =
CALCULATE (
    [Total Sales],
    REMOVEFILTERS ( DimCategory )
)
~~~

~~~dax
Category Share =
DIVIDE (
    [Total Sales],
    [Sales All Categories]
)
~~~

- Electronics: **48,04%**.
- Furniture: **51,96%**.
- Electronics khi Region = North: 180.000 / 420.000 = **42,86%**.

### Bài 6

~~~dax
Sales 150K Or More =
CALCULATE (
    [Total Sales],
    FactSales[AmountVND] >= 150000
)
~~~

Kết quả là **520.000 VND** (150.000 + 200.000 + 170.000).

~~~dax
Sales From High Paid Categories =
CALCULATE (
    [Total Sales],
    FILTER (
        VALUES ( DimCategory[Category] ),
        [Paid Sales] > 450000
    )
)
~~~

Kết quả là **490.000 VND** vì Electronics có Paid Sales 490.000, còn Furniture chỉ 410.000. Measure không thể đặt trực tiếp làm Boolean filter argument; FILTER duyệt tập Category và đánh giá measure theo từng Category.

### Bài 7

~~~dax
Paid Electronics - North =
CALCULATE (
    [Total Sales],
    FactSales[Status] = "PAID",
    DimCategory[Category] = "Electronics",
    DimRegion[Region] = "North"
)
~~~

- Kết quả = **180.000 VND** (T001 + T005).
- Khi slicer chọn South, điều kiện Region = North trong measure thay bộ lọc Region trên cùng cột; kết quả vẫn là **180.000 VND**.
- Nếu cần giao với lựa chọn slicer, bọc điều kiện Region bằng KEEPFILTERS. Khi slicer chọn South, phần giao North và South rỗng nên kết quả blank.

### Bài 8

~~~dax
Sum Of Category Totals =
SUMX (
    VALUES ( DimCategory[Category] ),
    CALCULATE (
        SUM ( FactSales[AmountVND] )
    )
)
~~~

- Row context xuất hiện trong calculated column và iterator như SUMX, AVERAGEX, FILTER.
- CALCULATE chuyển Category hiện tại thành filter context.
- Tổng kết quả = **1.020.000 VND**.
- Khi gọi measure bên trong iterator, measure invocation đã thực hiện context transition ngầm; không phải lúc nào cũng cần CALCULATE tường minh quanh measure.

**Ghi nhớ:** CALCULATE tính lại một biểu thức trong filter context đã điều chỉnh. Điều kiện thông thường thay bộ lọc trên cùng cột; KEEPFILTERS lấy phần giao; REMOVEFILTERS xóa bộ lọc được chỉ định; FILTER tạo tập giá trị theo logic phức tạp hoặc measure. Luôn xác định bộ lọc nào cần thay, bộ lọc nào cần giữ, rồi kiểm tra measure ở Card, Matrix, slicer và grand total bằng số liệu độc lập.







