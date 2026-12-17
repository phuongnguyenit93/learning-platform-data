# Tính đóng góp của nhóm sản phẩm dẫn đầu trên tổng đang được chọn

Một báo cáo kinh doanh thường cần trả lời hai câu hỏi cùng lúc: **nhóm sản phẩm nào đang đóng góp doanh thu lớn nhất**, và **nhóm đó chiếm bao nhiêu phần trăm tổng doanh thu trong phạm vi người xem đang chọn**. Khi người dùng đổi khoảng thời gian, khu vực hoặc tập nhóm sản phẩm trên slicer, nhóm dẫn đầu và tỷ trọng của nhóm đó cũng cần thay đổi theo.

Đây là một mẫu tính DAX kết hợp ba việc: đánh giá doanh thu từng nhóm trong filter context hiện tại, tìm nhóm có doanh thu cao nhất, rồi chia doanh thu của nhóm dẫn đầu cho tổng doanh thu của tập nhóm đang được chọn. Điểm quan trọng là mẫu số phải giữ các lựa chọn bên ngoài như ngày và khu vực, đồng thời bỏ bộ lọc hàng hiện tại khi measure được đặt trong Matrix.

Bài học thuộc chương **Mẫu tính DAX** của mô-đun **BUSINESS_INTELLIGENCE**. Sau khi hoàn thành, người học có thể:

1. Xác định đúng filter context dùng để xếp hạng nhóm sản phẩm.
2. Dùng ALLSELECTED để lấy tập nhóm đang được chọn và tính tổng mẫu số tương ứng.
3. Dùng ADDCOLUMNS, FILTER và TOPN để tìm nhóm dẫn đầu.
4. Tính doanh thu và tỷ trọng đóng góp của nhóm dẫn đầu.
5. Xử lý trường hợp không có dữ liệu, nhiều nhóm đồng hạng hoặc slicer chỉ chọn một số nhóm.
6. Phân biệt tổng đang được chọn với tổng toàn bộ dữ liệu.
7. Kiểm tra kết quả trong Card, Matrix và khi thay đổi slicer.

## 1. Bài toán và định nghĩa chỉ số

### 1.1. Câu hỏi nghiệp vụ

Giám đốc kinh doanh chọn tháng 11 và khu vực South. Báo cáo cần hiển thị:

- Nhóm sản phẩm nào có doanh thu cao nhất trong khu vực South ở tháng đang chọn?
- Nhóm đó tạo ra bao nhiêu doanh thu?
- Doanh thu đó chiếm bao nhiêu phần trăm tổng doanh thu của tất cả nhóm sản phẩm trong cùng lựa chọn?

Nếu người dùng đổi khu vực sang North hoặc chọn một tập nhóm sản phẩm khác, kết quả phải được tính lại. Không nên xếp hạng trên toàn bộ dữ liệu rồi hiển thị một tỷ trọng không liên quan đến lựa chọn của người xem.

### 1.2. Định nghĩa measure

Trong bài này:

- **Sales:** tổng doanh thu thuần của các dòng giao dịch hợp lệ trong FactSales.
- **Selected Total Sales:** tổng Sales của tất cả nhóm sản phẩm thuộc tập đang được chọn, sau khi giữ các bộ lọc ngoài chiều sản phẩm như ngày và khu vực.
- **Leading Product Group:** nhóm sản phẩm có Sales lớn nhất trong tập đang được chọn.
- **Leading Group Sales:** doanh thu của nhóm dẫn đầu.
- **Leading Group Contribution:** Leading Group Sales chia cho Selected Total Sales.

Tập đang được chọn có thể do slicer Product Group, filter trang/báo cáo hoặc ngữ cảnh ngoài của visual giới hạn. Bài học dùng ALLSELECTED để loại bộ lọc hàng hiện tại khi cần xem tổng của tập lựa chọn, nhưng vẫn tôn trọng lựa chọn bên ngoài.

### 1.3. Phân biệt tổng đang được chọn và tổng toàn bộ

Giả sử doanh thu toàn bộ danh mục là 1.150.000 VND. Người dùng lọc chỉ còn Electronics và Accessories, tổng đang được chọn là 620.000 VND. Nếu Electronics đạt 490.000 VND:

- Tỷ trọng trên tổng đang được chọn = 490.000 / 620.000 = **79,03%**.
- Tỷ trọng trên tổng toàn bộ = 490.000 / 1.150.000 = **42,61%**.

Hai tỷ lệ đều có thể đúng, nhưng trả lời hai câu hỏi khác nhau. Bài này sử dụng tỷ trọng trên **tổng đang được chọn**.

## 2. Bộ dữ liệu và mô hình thực hành

### 2.1. Dữ liệu mẫu

Dùng FactSales với một dòng cho mỗi dòng hàng bán đã được ghi nhận. Dữ liệu dưới đây là giả định, kỳ 01–06/11/2026, đơn vị VND. Các dòng đều là giao dịch hợp lệ được tính vào doanh thu thuần.

| SaleLineID | Date | Region | ProductGroup | SalesAmount |
|---|---|---|---|---:|
| L001 | 01/11/2026 | North | Electronics | 100.000 |
| L002 | 01/11/2026 | North | Furniture | 150.000 |
| L003 | 02/11/2026 | South | Electronics | 200.000 |
| L004 | 02/11/2026 | South | Furniture | 120.000 |
| L005 | 03/11/2026 | North | Electronics | 80.000 |
| L006 | 04/11/2026 | South | Furniture | 170.000 |
| L007 | 04/11/2026 | North | Furniture | 90.000 |
| L008 | 05/11/2026 | South | Electronics | 110.000 |
| L009 | 06/11/2026 | North | Accessories | 70.000 |
| L010 | 06/11/2026 | South | Accessories | 60.000 |

### 2.2. Mô hình star schema

Trong mô hình thực tế, nên tách các thuộc tính lọc thành dimension:

- **FactSales:** SaleLineID, DateKey, RegionKey, ProductGroupKey, SalesAmount.
- **DimDate:** Date, Year, Month, YearMonth.
- **DimRegion:** RegionKey, Region.
- **DimProductGroup:** ProductGroupKey, ProductGroupName.

Tạo quan hệ 1:* từ mỗi dimension tới FactSales, hướng lọc Single từ dimension sang fact. ProductGroupKey phải duy nhất trong DimProductGroup; ProductGroupName là nhãn hiển thị.

Mẫu DAX dưới đây dùng DimProductGroup làm chiều xếp hạng. Nếu mô hình đang dùng tên cột khác, thay bằng cột tương ứng nhưng giữ nguyên ý nghĩa và grain. Không xếp hạng bằng tên sản phẩm trong fact nếu một nhóm có nhiều dòng giao dịch; hãy xếp hạng trên danh sách nhóm duy nhất trong dimension.

### 2.3. Tổng kiểm soát độc lập

Tính trực tiếp từ mười dòng mẫu:

| ProductGroup | Số dòng | Sales |
|---|---:|---:|
| Electronics | 4 | **490.000 VND** |
| Furniture | 4 | **530.000 VND** |
| Accessories | 2 | **130.000 VND** |
| **Tổng** | **10** | **1.150.000 VND** |

Furniture là nhóm dẫn đầu khi không lọc khu vực hoặc nhóm sản phẩm. Tỷ trọng:

\[
\frac{530.000}{1.150.000} \times 100 = 46,09\%
\]

Theo khu vực:

| Region | Electronics | Furniture | Accessories | Tổng |
|---|---:|---:|---:|---:|
| North | 180.000 | 240.000 | 70.000 | **490.000** |
| South | 310.000 | 290.000 | 60.000 | **660.000** |
| **Tổng** | **490.000** | **530.000** | **130.000** | **1.150.000** |

- Khi chọn North, Furniture dẫn đầu: 240.000 / 490.000 = **48,98%**.
- Khi chọn South, Electronics dẫn đầu: 310.000 / 660.000 = **46,97%**.

Đây là các mốc để kiểm tra measure sau khi viết DAX.

## 3. Measure doanh thu và tổng đang được chọn

### 3.1. Measure cơ sở

~~~dax
Sales =
SUM ( FactSales[SalesAmount] )
~~~

Measure này cộng SalesAmount trong filter context hiện tại. Các bộ lọc ngày, khu vực và nhóm sản phẩm từ dimension sẽ được truyền tới FactSales qua relationships.

### 3.2. Tổng doanh thu của tập nhóm đang được chọn

~~~dax
Selected Total Sales =
CALCULATE (
    [Sales],
    ALLSELECTED ( DimProductGroup )
)
~~~

Khi đặt measure trong một Matrix có ProductGroupName ở hàng, dòng Electronics có filter context chỉ chứa Electronics. ALLSELECTED(DimProductGroup) bỏ bộ lọc hàng hiện tại để tính tổng trên các nhóm thuộc lựa chọn bên ngoài.

Các bộ lọc như Date và Region vẫn được giữ. Nếu slicer ProductGroup chọn Electronics và Accessories, Selected Total Sales là 620.000 VND; Furniture không nằm trong mẫu số.

### 3.3. Vì sao dùng ALLSELECTED?

ALLSELECTED thường hữu ích cho mẫu số “tổng của những gì người xem đang chọn”:

- Bỏ filter context do hàng/cột hiện tại của visual tạo ra trên dimension được chỉ định.
- Giữ các bộ lọc ngoài của truy vấn, chẳng hạn slicer hoặc filter trang.
- Cho phép tính tỷ trọng mỗi nhóm trên tổng của tập lựa chọn.

Không đồng nhất ALLSELECTED với ALL:

~~~dax
All Product Groups Sales =
CALCULATE (
    [Sales],
    REMOVEFILTERS ( DimProductGroup )
)
~~~

REMOVEFILTERS/ALL trên DimProductGroup xóa cả bộ lọc nhóm sản phẩm, kể cả lựa chọn slicer trên dimension đó. Nó phù hợp khi mẫu số phải là tổng tất cả nhóm, bất kể người dùng đã chọn nhóm nào.

Với bài toán tổng đang được chọn, dùng ALLSELECTED. Nếu yêu cầu nghiệp vụ là tỷ trọng trên toàn bộ danh mục, dùng REMOVEFILTERS hoặc ALL và đặt tên measure thể hiện rõ mẫu số.

### 3.4. Measure tỷ trọng của từng nhóm

~~~dax
Product Group Contribution =
DIVIDE (
    [Sales],
    [Selected Total Sales]
)
~~~

Trong Matrix theo ProductGroupName, mỗi hàng có tử số của nhóm hiện tại và mẫu số là tổng của các nhóm đang được chọn. Định dạng measure là Percentage, ví dụ hai chữ số thập phân.

Kết quả chi tiết theo từng nhóm được dùng để kiểm tra trong mục 9.3.

## 4. Tìm nhóm sản phẩm dẫn đầu bằng TOPN

Sau khi có measure Sales, cần tạo một bảng tạm chứa từng nhóm sản phẩm và doanh thu tương ứng trong filter context hiện tại. TOPN chọn nhóm có doanh thu lớn nhất trong bảng đó.

### 4.1. Tạo tập nhóm được xếp hạng

~~~dax
Leading Group Sales =
VAR SelectedGroups =
    ALLSELECTED ( DimProductGroup )
VAR GroupScores =
    ADDCOLUMNS (
        SelectedGroups,
        "@GroupSales", [Sales]
    )
VAR GroupsWithSales =
    FILTER (
        GroupScores,
        NOT ISBLANK ( [@GroupSales] )
    )
VAR Winner =
    TOPN (
        1,
        GroupsWithSales,
        [@GroupSales], DESC,
        DimProductGroup[ProductGroupKey], ASC
    )
RETURN
    MAXX ( Winner, [@GroupSales] )
~~~

Giải thích từng bước:

1. SelectedGroups lấy tập nhóm thuộc lựa chọn bên ngoài.
2. ADDCOLUMNS thêm cột tạm @GroupSales, đánh giá measure Sales cho từng nhóm.
3. FILTER loại nhóm không có doanh thu trong ngữ cảnh hiện tại.
4. TOPN lấy một nhóm có doanh thu cao nhất.
5. ProductGroupKey ASC là tiêu chí phụ để kết quả ổn định nếu hai nhóm bằng doanh thu.
6. MAXX trả về doanh thu của nhóm được chọn.

Measure không xóa bộ lọc ngày hoặc khu vực. Nếu người dùng chọn South, Sales của từng nhóm được tính trong South; do đó Electronics có 310.000 VND và Furniture có 290.000 VND.

### 4.2. Hiển thị tên nhóm dẫn đầu

~~~dax
Leading Product Group =
VAR SelectedGroups =
    ALLSELECTED ( DimProductGroup )
VAR GroupScores =
    ADDCOLUMNS (
        SelectedGroups,
        "@GroupSales", [Sales]
    )
VAR GroupsWithSales =
    FILTER (
        GroupScores,
        NOT ISBLANK ( [@GroupSales] )
    )
VAR Winner =
    TOPN (
        1,
        GroupsWithSales,
        [@GroupSales], DESC,
        DimProductGroup[ProductGroupKey], ASC
    )
RETURN
    IF (
        ISEMPTY ( Winner ),
        BLANK (),
        CONCATENATEX (
            Winner,
            DimProductGroup[ProductGroupName],
            ", "
        )
    )
~~~

Đặt measure này vào Card để hiển thị tên nhóm dẫn đầu. Với dữ liệu mẫu:

- Không lọc khu vực: Furniture.
- Region = North: Furniture.
- Region = South: Electronics.

### 4.3. Tính tỷ trọng đóng góp của nhóm dẫn đầu

~~~dax
Leading Group Contribution =
DIVIDE (
    [Leading Group Sales],
    [Selected Total Sales]
)
~~~

Định dạng measure là Percentage với hai chữ số thập phân.

Kết quả mong đợi:

| Filter context | Nhóm dẫn đầu | Leading Group Sales | Selected Total Sales | Contribution |
|---|---|---:|---:|---:|
| Không lọc | Furniture | 530.000 | 1.150.000 | **46,09%** |
| Region = North | Furniture | 240.000 | 490.000 | **48,98%** |
| Region = South | Electronics | 310.000 | 660.000 | **46,97%** |

Cả tử số và mẫu số được tính trong cùng filter context ngày/khu vực. Tử số chọn nhóm cao nhất; mẫu số cộng tất cả nhóm đang được chọn.

### 4.4. Tính tên, doanh thu và tỷ trọng trong một visual

Có thể đặt ba measure vào các Card:

- Leading Product Group — tên nhóm.
- Leading Group Sales — doanh thu của nhóm đó.
- Leading Group Contribution — tỷ trọng trên tổng đang được chọn.

Đặt slicer từ DimDate và DimRegion để người dùng thay đổi kỳ và khu vực. Nếu có slicer DimProductGroup, nhóm dẫn đầu chỉ được tìm trong các nhóm mà người dùng giữ lại.

Không dùng trường ProductGroupName trực tiếp từ FactSales trong slicer nếu mô hình đã có DimProductGroup. Dùng cột dimension để filter context được truyền nhất quán và tập ALLSELECTED có một dòng cho mỗi nhóm.

## 5. Xếp hạng nhóm và xử lý trường hợp đồng hạng

### 5.1. Measure thứ hạng

Nếu muốn hiển thị thứ hạng của từng nhóm trong Matrix:

~~~dax
Product Group Rank =
RANKX (
    ALLSELECTED ( DimProductGroup ),
    [Sales],
    ,
    DESC,
    DENSE
)
~~~

RANKX đánh giá Sales cho từng nhóm thuộc tập được chọn và xếp giảm dần. DENSE nghĩa là các nhóm đồng doanh thu nhận cùng thứ hạng; thứ hạng tiếp theo không bị bỏ số.

Ví dụ nếu Electronics và Furniture cùng đạt 300.000 VND, cả hai nhận rank 1 và nhóm kế tiếp nhận rank 2.

### 5.2. Chính sách khi nhiều nhóm đồng hạng

TOPN có hành vi quan trọng: nếu nhiều dòng bằng nhau tại vị trí N, hàm có thể trả về nhiều dòng. Trong ví dụ 4.1, thêm ProductGroupKey ASC làm tiêu chí phụ để chọn đúng một nhóm theo quy tắc xác định.

Có hai chính sách nghiệp vụ:

- **Chọn một nhóm đại diện:** dùng tiêu chí phụ ổn định như ProductGroupKey tăng dần. Đây là cách bài học đang dùng.
- **Hiển thị đồng dẫn đầu:** bỏ tiêu chí phụ khỏi TOPN để giữ tất cả nhóm có doanh thu bằng mức cao nhất; CONCATENATEX có thể hiển thị nhiều tên.

Nếu doanh nghiệp muốn coi mọi nhóm đồng hạng là đồng dẫn đầu, measure Leading Group Sales vẫn là mức doanh thu cao nhất, nhưng Leading Product Group cần hiển thị tất cả nhóm đồng hạng. Tỷ trọng đóng góp khi đó là tỷ trọng của **một mức doanh thu cao nhất**, không phải tổng cộng doanh thu của các nhóm đồng dẫn đầu; nếu muốn tổng đóng góp của các nhóm đồng hạng, cần cộng doanh thu của tất cả dòng trong Winner.

### 5.3. Biến thể hiển thị tất cả nhóm đồng dẫn đầu

~~~dax
Co-Leading Product Groups =
VAR GroupScores =
    FILTER (
        ADDCOLUMNS (
            ALLSELECTED ( DimProductGroup ),
            "@GroupSales", [Sales]
        ),
        NOT ISBLANK ( [@GroupSales] )
    )
VAR Winner =
    TOPN (
        1,
        GroupScores,
        [@GroupSales], DESC
    )
RETURN
    IF (
        ISEMPTY ( Winner ),
        BLANK (),
        CONCATENATEX (
            Winner,
            DimProductGroup[ProductGroupName],
            ", ",
            DimProductGroup[ProductGroupName],
            ASC
        )
    )
~~~

Không có tiêu chí phụ nên tất cả nhóm bằng doanh thu cao nhất đều được trả về. CONCATENATEX sắp xếp tên để kết quả hiển thị ổn định.

### 5.4. Không có dữ liệu trong lựa chọn hiện tại

Nếu slicer ngày chọn một khoảng không có giao dịch, GroupScores rỗng sau FILTER. Leading Group Sales và Leading Product Group trả về BLANK; DIVIDE trả về BLANK khi mẫu số rỗng hoặc bằng 0.

Đây thường là cách thể hiện đúng hơn việc trả về 0% hoặc tự gán một nhóm không có doanh thu làm nhóm dẫn đầu. Nếu báo cáo cần hiển thị thông báo, có thể tạo measure trạng thái riêng; ví dụ được trình bày ở mục 9.3.

## 6. Tôn trọng lựa chọn slicer và ngữ cảnh visual

### 6.1. Lựa chọn nhóm sản phẩm trên slicer

Giả sử người dùng chọn Electronics và Accessories:

- Electronics = 490.000 VND.
- Accessories = 130.000 VND.
- Selected Total Sales = 620.000 VND.
- Electronics là nhóm dẫn đầu.
- Leading Group Contribution = 490.000 / 620.000 = **79,03%**.

Furniture không được đưa vào bảng xếp hạng hoặc mẫu số vì đã bị loại khỏi tập lựa chọn.

Nếu chỉ chọn Furniture, nhóm dẫn đầu là Furniture và tỷ trọng là 100%. Đây là kết quả đúng: trong tập chỉ có một nhóm, nhóm đó chiếm toàn bộ tổng đang được chọn.

### 6.2. Lựa chọn khu vực và ngày

ALLSELECTED chỉ được dùng cho DimProductGroup trong các measure trên. Các bộ lọc từ DimRegion và DimDate vẫn được giữ:

- Region = North: nhóm dẫn đầu Furniture, doanh thu 240.000 VND, tỷ trọng 48,98%.
- Region = South: nhóm dẫn đầu Electronics, doanh thu 310.000 VND, tỷ trọng 46,97%.
- Chọn một ngày cụ thể: Sales từng nhóm và tổng mẫu số chỉ tính các giao dịch thuộc ngày đó.

Nếu người dùng chọn đồng thời Region = South và ProductGroup = Electronics + Accessories, mẫu số là 370.000 VND; Electronics dẫn đầu với 310.000 / 370.000 = **83,78%**.

### 6.3. Đặt measure vào Card và Matrix

**Card** phù hợp để hiển thị Leading Product Group, Leading Group Sales và Leading Group Contribution. Ba Card này phản ánh nhóm dẫn đầu trong toàn bộ tập filter hiện tại.

**Matrix** phù hợp để hiển thị từng nhóm với Sales, Selected Total Sales, Product Group Contribution và Product Group Rank. Mẫu số lặp lại trên mỗi hàng nhưng được tính trên tổng tập nhóm đang chọn.

Không nên đặt Leading Product Group vào từng hàng Matrix nếu mục tiêu là đọc tên nhóm của từng dòng; measure đó trả về cùng một nhóm dẫn đầu của tập lựa chọn trên mọi hàng. Dùng ProductGroupName ở hàng để nhận diện từng nhóm và Product Group Rank để xem thứ hạng.

### 6.4. Ví dụ kết quả khi thay đổi slicer

| Lựa chọn | Nhóm dẫn đầu | Sales dẫn đầu | Tổng đang chọn | Tỷ trọng |
|---|---|---:|---:|---:|
| Tất cả nhóm, mọi khu vực | Furniture | 530.000 | 1.150.000 | **46,09%** |
| Region = North | Furniture | 240.000 | 490.000 | **48,98%** |
| Region = South | Electronics | 310.000 | 660.000 | **46,97%** |
| Electronics + Accessories | Electronics | 490.000 | 620.000 | **79,03%** |
| Chỉ chọn Furniture | Furniture | 530.000 | 530.000 | **100,00%** |
| South + Electronics + Accessories | Electronics | 310.000 | 370.000 | **83,78%** |

Dòng cuối dùng tổng South Electronics 310.000 và Accessories 60.000. Khi thay slicer, cả bảng xếp hạng lẫn mẫu số phải thay đổi theo cùng filter context.

## 7. Mở rộng sang Top N nhóm sản phẩm

Nếu báo cáo cần hiển thị tổng đóng góp của ba nhóm dẫn đầu thay vì chỉ một nhóm, có thể dùng cùng mẫu bảng tạm với TOPN.

### 7.1. Tổng doanh thu Top 3 nhóm

~~~dax
Top 3 Groups Sales =
VAR GroupScores =
    FILTER (
        ADDCOLUMNS (
            ALLSELECTED ( DimProductGroup ),
            "@GroupSales", [Sales]
        ),
        NOT ISBLANK ( [@GroupSales] )
    )
VAR TopGroups =
    TOPN (
        3,
        GroupScores,
        [@GroupSales], DESC,
        DimProductGroup[ProductGroupKey], ASC
    )
RETURN
    SUMX (
        TopGroups,
        [@GroupSales]
    )
~~~

Với ba nhóm mẫu, Top 3 Groups Sales bằng 1.150.000 VND vì chỉ có ba nhóm. Nếu dimension có nhiều nhóm hơn, measure cộng doanh thu của ba nhóm cao nhất trong tập đang chọn.

### 7.2. Tỷ trọng Top 3

~~~dax
Top 3 Groups Contribution =
DIVIDE (
    [Top 3 Groups Sales],
    [Selected Total Sales]
)
~~~

Với dữ liệu mẫu chỉ có ba nhóm, tỷ trọng là 100%. Trong mô hình có nhiều nhóm, tỷ trọng cho biết Top 3 đóng góp bao nhiêu phần trăm tổng doanh thu của tập đang được chọn.

Nếu cần N thay đổi theo người dùng, có thể tạo What-if parameter hoặc bảng TopNParameter rời, rồi thay số 3 bằng SELECTEDVALUE(TopNParameter[Value], 3). Đảm bảo giá trị N dương và có giới hạn hợp lý.

## 8. Phân biệt ALLSELECTED, ALL và REMOVEFILTERS

| Hàm | Hành vi dùng trong mẫu này | Khi nào chọn |
|---|---|---|
| ALLSELECTED(DimProductGroup) | Lấy tập nhóm theo lựa chọn bên ngoài, bỏ filter hàng hiện tại của visual | Tính tổng đang được chọn và xếp hạng trong tập lựa chọn |
| ALL(DimProductGroup) | Bỏ mọi filter trên dimension nhóm sản phẩm | Tính trên toàn bộ danh mục, bỏ cả lựa chọn slicer nhóm |
| REMOVEFILTERS(DimProductGroup) | Xóa filter trên dimension khi dùng như filter modifier | Viết rõ ý định bỏ bộ lọc để tính tổng toàn danh mục |

ALLSELECTED không đơn giản là “lấy giá trị slicer”. Nó giữ các bộ lọc ngoài của truy vấn trong khi loại một số filter do visual tạo ra; kết quả có thể phức tạp trong visual lồng nhau, subtotal hoặc measure gọi measure khác.

Trong mẫu này, dùng ALLSELECTED trên toàn bộ DimProductGroup để nhất quán khi dimension có nhiều cột như ProductGroupKey, ProductGroupName hoặc ProductFamily. Nếu chỉ dùng ALLSELECTED trên một cột, filter trên cột khác của cùng dimension có thể vẫn giới hạn tập nhóm.

Không dùng ALLSELECTED trên FactSales cho mẫu số. Xếp hạng phải duyệt danh sách nhóm duy nhất từ dimension, tránh lặp nhóm theo từng giao dịch.

## 9. Lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Tỷ trọng nhóm dẫn đầu luôn 100% | Mẫu số bị giữ filter của nhóm hiện tại | Dùng CALCULATE với ALLSELECTED(DimProductGroup) |
| Tỷ trọng không đổi khi chọn slicer nhóm | Mẫu số dùng ALL hoặc REMOVEFILTERS thay vì ALLSELECTED | Xác định lại định nghĩa “tổng đang được chọn” |
| Nhóm dẫn đầu không thay đổi theo Region | Bộ lọc Region không truyền tới FactSales hoặc measure xóa filter quá rộng | Kiểm tra relationship và phạm vi REMOVEFILTERS |
| Nhóm dẫn đầu sai khi chọn ngày | DimDate không có quan hệ đúng hoặc cột ngày không khớp kiểu | Kiểm tra Date relationship và Date/DateTime |
| Tên nhóm dẫn đầu trống dù có dữ liệu | Sai cột hiển thị, bảng dimension không liên kết hoặc measure Sales trả blank | Kiểm tra key, relationship và dữ liệu |
| Có nhiều nhóm dẫn đầu ngoài dự kiến | TOPN trả về các dòng đồng hạng tại vị trí cuối | Thêm tie-breaker duy nhất hoặc xác nhận chính sách đồng dẫn đầu |
| Nhóm không có doanh thu vẫn đứng đầu | Không loại giá trị blank khỏi GroupScores | FILTER với NOT ISBLANK([@GroupSales]) |
| Số liệu Top N vượt tổng đang chọn | Nhóm có thể bị đếm trùng do dùng bảng fact hoặc grain sai | Dùng dimension duy nhất và kiểm tra khóa nhóm |
| Tổng ở Matrix khác Card | Ngữ cảnh subtotal/grand total hoặc lựa chọn slicer khác | Kiểm tra filter context và định nghĩa mẫu số |
| Chia cho 0 gây lỗi | Selected Total Sales blank hoặc bằng 0 | Dùng DIVIDE và hiển thị blank/trạng thái phù hợp |

### 9.1. Kiểm tra relationship trước khi sửa DAX

Nếu DimProductGroup không có quan hệ active 1:* tới FactSales, bộ lọc nhóm không truyền xuống dữ liệu giao dịch. Khi đó mọi nhóm có thể hiển thị cùng một Sales và TOPN chọn một nhóm theo tiêu chí phụ, dù doanh thu thực tế khác nhau.

Kiểm tra:

- ProductGroupKey duy nhất trong DimProductGroup.
- FactSales.ProductGroupKey khớp với dimension.
- Relationship active và đúng cardinality.
- Hướng lọc từ dimension sang fact.
- Không có khóa null/unknown chưa được xử lý.

### 9.2. Kiểm tra mẫu số trên Matrix

Thêm tạm Selected Total Sales vào Matrix cùng ProductGroupName. Với lựa chọn tất cả nhóm và không lọc Region, mẫu số ở mọi hàng phải là 1.150.000 VND. Nếu Electronics row có mẫu số 490.000, ALLSELECTED chưa loại được filter hàng như mong đợi hoặc visual đang dùng một trường nhóm khác.



### 9.3. Measure trạng thái và bảng kết quả mẫu

~~~dax
Leading Group Status =
IF (
    ISBLANK ( [Leading Group Sales] ),
    "Không có dữ liệu",
    "Có dữ liệu"
)
~~~



| ProductGroup | Sales | Selected Total Sales | Contribution |
|---|---:|---:|---:|
| Electronics | 490.000 | 1.150.000 | **42,61%** |
| Furniture | 530.000 | 1.150.000 | **46,09%** |
| Accessories | 130.000 | 1.150.000 | **11,30%** |
| **Tổng** | **1.150.000** | **1.150.000** | **100,00%** |

## 10. Checklist nghiệm thu

### 10.1. Mô hình dữ liệu

- [ ] FactSales có grain được định nghĩa rõ.
- [ ] DimProductGroup có một dòng cho mỗi ProductGroupKey.
- [ ] Quan hệ DimProductGroup → FactSales là active, 1:* và lọc đúng hướng.
- [ ] DimDate và DimRegion lọc FactSales theo đúng quan hệ.
- [ ] Sales chỉ cộng các dòng doanh thu hợp lệ theo định nghĩa KPI.

### 10.2. Measure và filter context

- [ ] Selected Total Sales dùng ALLSELECTED(DimProductGroup).
- [ ] GroupScores được tạo từ dimension, không phải danh sách giao dịch trong fact.
- [ ] Nhóm không có doanh thu được loại khỏi bảng xếp hạng.
- [ ] TOPN sắp xếp Sales giảm dần.
- [ ] Chính sách đồng hạng có tie-breaker hoặc cho phép đồng dẫn đầu.
- [ ] Leading Group Contribution dùng DIVIDE.
- [ ] Mẫu số vẫn giữ bộ lọc ngày/khu vực và lựa chọn nhóm bên ngoài.

### 10.3. Visual và đối soát

- [ ] Card hiển thị tên, doanh thu và tỷ trọng của nhóm dẫn đầu.
- [ ] Matrix hiển thị Sales, Contribution và Rank của từng nhóm.
- [ ] Slicer ProductGroup làm thay đổi tập xếp hạng và mẫu số.
- [ ] Slicer Date/Region làm thay đổi doanh thu và nhóm dẫn đầu.
- [ ] Tỷ trọng của các nhóm trong tập lựa chọn cộng lại 100% khi cùng định nghĩa Sales.
- [ ] Trường hợp không có dữ liệu hiển thị blank hoặc trạng thái đã thống nhất.
- [ ] Kết quả khớp với phép tính độc lập từ dữ liệu nguồn.

## 11. Bài tập thực hành

Dùng FactSales mười dòng ở mục 2. Các bài tập độc lập, trừ khi đề bài nêu rõ đang dùng cùng một lựa chọn slicer.

### Bài 1 — Xác định nhóm dẫn đầu

Khi không có bộ lọc:

1. Tính Sales của Electronics, Furniture và Accessories.
2. Xác định nhóm dẫn đầu.
3. Tính Selected Total Sales.
4. Tính Leading Group Contribution.

### Bài 2 — Thay đổi theo khu vực

1. Khi chọn North, nhóm nào dẫn đầu?
2. Tính doanh thu và tỷ trọng của nhóm đó.
3. Lặp lại với South.
4. Giải thích vì sao nhóm dẫn đầu thay đổi khi Region thay đổi.

### Bài 3 — Thay đổi tập nhóm được chọn

Người dùng chỉ chọn Electronics và Accessories trên slicer ProductGroup.

1. Tính Selected Total Sales.
2. Nhóm nào dẫn đầu?
3. Tính Leading Group Contribution.
4. Nếu chỉ chọn Furniture, kết quả tỷ trọng là bao nhiêu?

### Bài 4 — Phân biệt ALLSELECTED và ALL

1. Nếu mẫu số dùng ALLSELECTED(DimProductGroup), slicer nhóm sản phẩm có được tôn trọng không?
2. Nếu dùng ALL(DimProductGroup), mẫu số có còn bị giới hạn bởi slicer nhóm không?
3. Chọn South và Electronics + Accessories: mẫu số của ALLSELECTED là bao nhiêu?
4. Vì sao không dùng ALL(FactSales) cho mẫu số này?

### Bài 5 — Viết measure tổng đang được chọn

Viết DAX cho:

1. Measure Sales.
2. Measure Selected Total Sales.
3. Measure Product Group Contribution.
4. Giải thích vì sao Selected Total Sales không xóa filter Region hoặc Date.

### Bài 6 — Tìm nhóm dẫn đầu bằng TOPN

Viết measure Leading Product Group và Leading Group Sales sử dụng:

- ALLSELECTED(DimProductGroup).
- ADDCOLUMNS để tính Sales cho từng nhóm.
- FILTER để loại nhóm không có Sales.
- TOPN để lấy nhóm cao nhất.
- ProductGroupKey làm tie-breaker.

### Bài 7 — Xử lý đồng hạng

Hai nhóm cùng có Sales = 250.000 VND trong một lựa chọn lọc.

1. TOPN(1, ..., [@GroupSales], DESC) có thể trả về bao nhiêu nhóm?
2. Nếu cần một nhóm duy nhất, thêm tiêu chí nào?
3. Nếu nghiệp vụ muốn hiển thị đồng dẫn đầu, cần bỏ tiêu chí phụ nào?
4. Tỷ trọng nào phù hợp nếu muốn tính tổng đóng góp của tất cả nhóm đồng hạng?

### Bài 8 — Mở rộng Top 3

1. Viết measure Top 3 Groups Sales.
2. Viết measure Top 3 Groups Contribution.
3. Với dữ liệu mẫu chỉ có ba nhóm, tỷ trọng Top 3 là bao nhiêu?
4. Nếu mô hình có mười nhóm và Top 3 đạt 700.000 VND trên tổng 1.150.000 VND, tỷ trọng là bao nhiêu?

## 12. Gợi ý tự đối chiếu

### Bài 1

- Electronics = **490.000 VND**.
- Furniture = **530.000 VND**.
- Accessories = **130.000 VND**.
- Nhóm dẫn đầu = **Furniture**.
- Selected Total Sales = **1.150.000 VND**.
- Leading Group Contribution = 530.000 / 1.150.000 = **46,09%**.

### Bài 2

- North: Furniture = **240.000 VND**; tổng = **490.000 VND**; tỷ trọng = **48,98%**.
- South: Electronics = **310.000 VND**; tổng = **660.000 VND**; tỷ trọng = **46,97%**.
- Region lọc các giao dịch trong FactSales trước khi measure xếp hạng từng nhóm.

### Bài 3

- Electronics + Accessories: 490.000 + 130.000 = **620.000 VND**.
- Electronics dẫn đầu với **490.000 VND**.
- Tỷ trọng = 490.000 / 620.000 = **79,03%**.
- Chỉ Furniture: tổng = 530.000 VND, nhóm dẫn đầu Furniture và tỷ trọng = **100,00%**.

### Bài 4

- ALLSELECTED giữ lựa chọn slicer nhóm sản phẩm bên ngoài visual.
- ALL bỏ filter trên toàn bộ DimProductGroup, kể cả lựa chọn slicer nhóm.
- South + Electronics + Accessories: mẫu số = 310.000 + 60.000 = **370.000 VND**.
- ALL(FactSales) xóa quá nhiều filter, có thể làm mất cả ngày/khu vực và không còn phản ánh tổng đang được chọn.

### Bài 5

~~~dax
Sales =
SUM ( FactSales[SalesAmount] )
~~~

~~~dax
Selected Total Sales =
CALCULATE (
    [Sales],
    ALLSELECTED ( DimProductGroup )
)
~~~

~~~dax
Product Group Contribution =
DIVIDE (
    [Sales],
    [Selected Total Sales]
)
~~~

ALLSELECTED chỉ điều chỉnh filter của DimProductGroup theo tập lựa chọn bên ngoài; bộ lọc từ DimRegion và DimDate vẫn được giữ.

### Bài 6

~~~dax
Leading Product Group =
VAR SelectedGroups =
    ALLSELECTED ( DimProductGroup )
VAR GroupScores =
    ADDCOLUMNS (
        SelectedGroups,
        "@GroupSales", [Sales]
    )
VAR GroupsWithSales =
    FILTER (
        GroupScores,
        NOT ISBLANK ( [@GroupSales] )
    )
VAR Winner =
    TOPN (
        1,
        GroupsWithSales,
        [@GroupSales], DESC,
        DimProductGroup[ProductGroupKey], ASC
    )
RETURN
    IF (
        ISEMPTY ( Winner ),
        BLANK (),
        CONCATENATEX (
            Winner,
            DimProductGroup[ProductGroupName],
            ", "
        )
    )
~~~

~~~dax
Leading Group Sales =
VAR SelectedGroups =
    ALLSELECTED ( DimProductGroup )
VAR GroupScores =
    ADDCOLUMNS (
        SelectedGroups,
        "@GroupSales", [Sales]
    )
VAR GroupsWithSales =
    FILTER (
        GroupScores,
        NOT ISBLANK ( [@GroupSales] )
    )
VAR Winner =
    TOPN (
        1,
        GroupsWithSales,
        [@GroupSales], DESC,
        DimProductGroup[ProductGroupKey], ASC
    )
RETURN
    MAXX (
        Winner,
        [@GroupSales]
    )
~~~

### Bài 7

- TOPN có thể trả về nhiều nhóm nếu nhiều dòng bằng nhau tại vị trí thứ nhất.
- Thêm ProductGroupKey ASC (hoặc khóa duy nhất được doanh nghiệp chọn) để xác định một nhóm đại diện.
- Nếu muốn hiển thị tất cả nhóm đồng dẫn đầu, bỏ tiêu chí phụ.
- Nếu muốn tổng đóng góp của các nhóm đồng hạng, cộng Sales của tất cả dòng Winner rồi chia cho Selected Total Sales; không chỉ lấy doanh thu của một nhóm.

### Bài 8

~~~dax
Top 3 Groups Sales =
VAR GroupScores =
    FILTER (
        ADDCOLUMNS (
            ALLSELECTED ( DimProductGroup ),
            "@GroupSales", [Sales]
        ),
        NOT ISBLANK ( [@GroupSales] )
    )
VAR TopGroups =
    TOPN (
        3,
        GroupScores,
        [@GroupSales], DESC,
        DimProductGroup[ProductGroupKey], ASC
    )
RETURN
    SUMX (
        TopGroups,
        [@GroupSales]
    )
~~~

~~~dax
Top 3 Groups Contribution =
DIVIDE (
    [Top 3 Groups Sales],
    [Selected Total Sales]
)
~~~

- Với ba nhóm trong dữ liệu mẫu, Top 3 bằng toàn bộ danh mục nên tỷ trọng = **100,00%**.
- Nếu Top 3 đạt 700.000 VND trên tổng 1.150.000 VND, tỷ trọng = **60,87%**.

**Ghi nhớ:** Mẫu tính nhóm dẫn đầu phải dùng cùng một filter context cho việc xếp hạng, tử số và mẫu số. ALLSELECTED lấy tập nhóm người xem đang chọn; TOPN tìm nhóm có doanh thu cao nhất; DIVIDE tính tỷ trọng trên tổng tập đó. Xác định rõ chính sách đồng hạng, giữ đúng bộ lọc ngày/khu vực và đối soát bằng số liệu nguồn trước khi phát hành.



