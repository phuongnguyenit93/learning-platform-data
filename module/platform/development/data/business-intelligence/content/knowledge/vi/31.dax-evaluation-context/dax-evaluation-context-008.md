# Chọn ALL hoặc ALLSELECTED khi mẫu số phụ thuộc lựa chọn của người xem

> **Chương:** Ngữ cảnh tính toán DAX  
> **Phạm vi:** Business Intelligence (BI) — chuẩn hóa chỉ số, lập mô hình dữ liệu, thiết kế bảng tính và dashboard, kiểm tra số liệu và tổ chức cập nhật báo cáo với Excel, Power BI, Tableau hoặc Looker.

Một dashboard hiển thị doanh thu theo sản phẩm. Người xem chọn Năm = 2026, Khu vực = North và chỉ chọn ba sản phẩm Laptop, Mouse, Monitor trên slicer. Khi tính tỷ trọng doanh thu, mẫu số nên là doanh thu của tất cả sản phẩm trong khu vực North hay chỉ ba sản phẩm đang được chọn?

Hai câu trả lời đều có thể đúng, tùy câu hỏi kinh doanh:

- **ALL** loại bỏ bộ lọc trên bảng/cột được chỉ định. Mẫu số có thể đại diện cho toàn bộ sản phẩm, kể cả sản phẩm không được chọn trên slicer.
- **ALLSELECTED** loại bỏ bộ lọc hàng/cột do visual áp dụng trong truy vấn nhưng giữ các bộ lọc rõ ràng và ngữ cảnh bên ngoài visual. Mẫu số thường đại diện cho tổng của tập sản phẩm người xem đã chọn.

Điểm mấu chốt là xác định mẫu số cần trả lời câu hỏi nào. ALL và ALLSELECTED đều có thể tạo tỷ lệ phần trăm, nhưng chúng biểu diễn hai loại tổng khác nhau.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích filter context và vai trò của bộ lọc từ visual, slicer, page và report.
2. Phân biệt ALL(table), ALL(column) và ALLSELECTED(table/column).
3. Viết measure tỷ trọng doanh thu trên toàn bộ sản phẩm bằng ALL.
4. Viết measure tỷ trọng doanh thu trên tập sản phẩm đang được chọn bằng ALLSELECTED.
5. Giải thích vì sao bộ lọc Năm và Khu vực vẫn có thể được giữ khi loại bộ lọc Sản phẩm.
6. Đọc kết quả ở từng hàng Matrix và Grand Total.
7. Chọn phạm vi xóa bộ lọc đúng với mô hình dimension/fact.
8. Nhận biết các trường hợp dễ hiểu sai ALLSELECTED, auto-exist và bộ lọc từ bảng fact.
9. Kiểm tra mẫu số và tỷ lệ bằng dữ liệu đối soát độc lập.

## 2. Bắt đầu từ câu hỏi về mẫu số

Giả sử người xem muốn biết Laptop chiếm bao nhiêu phần trăm doanh thu:

- So với **tất cả sản phẩm** trong cùng năm và khu vực?
- Hay so với **nhóm sản phẩm đang được chọn** trên dashboard?

Đặt tên hai chỉ số thật rõ:

| Tên KPI | Câu hỏi | Hàm thường dùng |
|---|---|---|
| % doanh thu trên toàn bộ sản phẩm | Sản phẩm chiếm bao nhiêu phần trăm tổng doanh thu của mọi sản phẩm trong các bộ lọc ngày/khu vực hiện tại? | ALL |
| % doanh thu trong nhóm được chọn | Sản phẩm chiếm bao nhiêu phần trăm doanh thu của tập sản phẩm người xem đang chọn? | ALLSELECTED |

Nếu đặt cùng tên chung như “% doanh thu” mà không nêu mẫu số, người xem có thể hiểu sai khi slicer thay đổi.

## 3. Filter context trong một visual

Measure DAX được tính trong **filter context** tại vị trí nó xuất hiện. Ngữ cảnh này có thể hình thành từ:

- Hàng/cột của Matrix hoặc Table.
- Trục và legend của biểu đồ.
- Slicer trên trang.
- Page filter và report filter.
- Bộ lọc truyền qua quan hệ giữa dimension và fact.
- Điều kiện được thêm hoặc thay đổi bằng CALCULATE.

Ví dụ Matrix có ProductName ở Rows. Khi DAX tính hàng Laptop, filter context của hàng đó bao gồm ProductName = Laptop. Khi tính hàng Mouse, ngữ cảnh thay đổi thành ProductName = Mouse. Ở Grand Total, measure được đánh giá lại trong ngữ cảnh tổng, không phải lúc nào cũng cộng các giá trị ở từng hàng.

Slicer cũng tạo filter context. Nếu slicer chọn Laptop, Mouse và Monitor, tập sản phẩm được người xem chọn sẽ giới hạn dữ liệu mà measure nhìn thấy, trừ khi công thức chủ động thay đổi bộ lọc.

## 4. Mô hình dữ liệu dùng trong bài

Sử dụng mô hình sao đơn giản:

| Bảng | Grain | Cột chính |
|---|---|---|
| Sales | Một dòng doanh thu theo sản phẩm, ngày và khu vực | DateKey, ProductKey, RegionKey, NetSales |
| DimProduct | Một dòng cho mỗi sản phẩm | ProductKey, ProductName, Category |
| DimDate | Một dòng cho mỗi ngày | DateKey, Year, Month |
| DimRegion | Một dòng cho mỗi khu vực | RegionKey, RegionName |

Quan hệ một-nhiều:

- DimProduct[ProductKey] → Sales[ProductKey].
- DimDate[DateKey] → Sales[DateKey].
- DimRegion[RegionKey] → Sales[RegionKey].

Sử dụng các trường từ dimension trong slicer và visual. Đây là điều quan trọng: công thức ALL(DimProduct) xóa bộ lọc ở bảng dimension sản phẩm. Nếu visual hoặc slicer lại dùng trực tiếp Sales[ProductKey], bộ lọc đó không tự biến thành bộ lọc trên DimProduct để công thức xóa.

## 5. Bộ dữ liệu mẫu

Doanh thu năm 2026 theo sản phẩm và khu vực:

| Năm | Tháng | Khu vực | Sản phẩm | NetSales (nghìn VND) |
|---:|---|---|---|---:|
| 2026 | 2026-01 | North | Laptop | 100 |
| 2026 | 2026-02 | North | Laptop | 50 |
| 2026 | 2026-01 | South | Laptop | 40 |
| 2026 | 2026-01 | North | Mouse | 30 |
| 2026 | 2026-02 | North | Mouse | 20 |
| 2026 | 2026-01 | South | Mouse | 10 |
| 2026 | 2026-01 | North | Monitor | 50 |
| 2026 | 2026-02 | North | Monitor | 25 |
| 2026 | 2026-01 | South | Monitor | 20 |
| 2026 | 2026-01 | North | Keyboard | 20 |
| 2026 | 2026-02 | North | Keyboard | 10 |
| 2026 | 2026-01 | South | Keyboard | 5 |

Đơn vị tiền trong bảng được quy ước là nghìn VND để bảng ngắn gọn. Các kết quả bên dưới cũng dùng nghìn VND; ví dụ 150 tương ứng 150.000 VND.

Tổng doanh thu theo sản phẩm:

| Sản phẩm | North | South | Tất cả khu vực |
|---|---:|---:|---:|
| Laptop | 150 | 40 | 190 |
| Mouse | 50 | 10 | 60 |
| Monitor | 75 | 20 | 95 |
| Keyboard | 30 | 5 | 35 |
| **Tổng** | **305** | **75** | **380** |

Người xem thiết lập:

- Slicer Year = 2026.
- Slicer Region = North.
- Slicer ProductName chọn Laptop, Mouse, Monitor; bỏ chọn Keyboard.
- Matrix có DimProduct[ProductName] ở Rows.

Trong ngữ cảnh North và năm 2026:

- Tổng tất cả sản phẩm = 305.
- Tổng ba sản phẩm được chọn = 150 + 50 + 75 = 275.
- Keyboard không được chọn nhưng vẫn có doanh thu 30.

## 6. Measure nền tảng: doanh thu hiện tại

Tạo measure:

~~~dax
Sales Amount =
SUM ( Sales[NetSales] )
~~~

Measure này không tự xóa bộ lọc. Nó cộng NetSales trong filter context hiện tại.

Trong Matrix với bộ lọc đã nêu:

| ProductName | Sales Amount (nghìn VND) |
|---|---:|
| Laptop | 150 |
| Mouse | 50 |
| Monitor | 75 |
| **Tổng các sản phẩm được chọn** | **275** |

Keyboard không xuất hiện trong Matrix vì slicer ProductName đã bỏ chọn nó. Tuy vậy, dữ liệu Keyboard vẫn nằm trong model.

## 7. ALL(DimProduct): mẫu số trên toàn bộ sản phẩm

ALL trả về các hàng hoặc giá trị của bảng/cột được chỉ định sau khi bỏ các bộ lọc đang tác động lên đối tượng đó. Khi dùng như filter modifier bên trong CALCULATE, nó thay đổi filter context của phép tính.

Tạo measure:

~~~dax
Sales All Products =
CALCULATE (
    [Sales Amount],
    ALL ( DimProduct )
)
~~~

ALL(DimProduct) xóa các bộ lọc trên toàn bộ bảng DimProduct, gồm ProductName, Category và các thuộc tính sản phẩm khác. Bộ lọc từ DimDate và DimRegion vẫn được giữ vì công thức không xóa các bảng đó.

Với Year = 2026 và Region = North:

- Laptop = 150.
- Mouse = 50.
- Monitor = 75.
- Keyboard = 30.
- Sales All Products = **305**.

Measure tỷ trọng:

~~~dax
Sales % All Products =
DIVIDE (
    [Sales Amount],
    [Sales All Products]
)
~~~

Định dạng measure thành Percentage trong Power BI. Kết quả:

| ProductName đang hiển thị | Sales Amount | Sales All Products | % All Products |
|---|---:|---:|---:|
| Laptop | 150 | 305 | 49,18% |
| Mouse | 50 | 305 | 16,39% |
| Monitor | 75 | 305 | 24,59% |
| **Tổng** | **275** | **305** | **90,16%** |

Grand Total là 90,16% vì ba sản phẩm đang được chọn chiếm 275/305 doanh thu của tất cả sản phẩm trong khu vực North. Phần còn lại 9,84% thuộc Keyboard đang bị loại khỏi lựa chọn trên slicer.

### 7.1. ALL(DimProduct) không xóa mọi bộ lọc trong báo cáo

Tên ALL có thể khiến người mới nghĩ rằng nó xóa toàn bộ filter context. Thực tế, ALL chỉ tác động lên bảng hoặc cột được truyền vào.

Trong công thức trên:

- Bộ lọc ProductName, Category, Brand... thuộc DimProduct bị xóa.
- Bộ lọc Year thuộc DimDate vẫn còn.
- Bộ lọc Region thuộc DimRegion vẫn còn.
- Các bộ lọc khác không bị công thức chỉ định xóa vẫn tiếp tục tác động.

Vì vậy Sales All Products là tổng mọi sản phẩm **trong năm và khu vực đang được lọc**, không phải tổng toàn bộ lịch sử và mọi khu vực.

## 8. ALLSELECTED(DimProduct): mẫu số trên tập được chọn

ALLSELECTED trả về ngữ cảnh của các hàng/cột trong truy vấn mà không giữ các bộ lọc hàng/cột nội bộ của visual, đồng thời giữ các bộ lọc rõ ràng và ngữ cảnh khác bên ngoài visual. Đây là lý do hàm thường được dùng để tính visual total.

Tạo measure:

~~~dax
Sales Selected Products =
CALCULATE (
    [Sales Amount],
    ALLSELECTED ( DimProduct )
)
~~~

Trong Matrix:

- Bộ lọc hàng ProductName = Laptop hoặc Mouse hoặc Monitor được gỡ khi tính mẫu số.
- Lựa chọn sản phẩm do slicer đặt ra vẫn được giữ.
- Bộ lọc Year = 2026 và Region = North vẫn được giữ.
- Keyboard không được đưa vào mẫu số vì người xem đã bỏ chọn Keyboard trên slicer.

Mẫu số Sales Selected Products = **275**.

Measure tỷ trọng:

~~~dax
Sales % Selected Products =
DIVIDE (
    [Sales Amount],
    [Sales Selected Products]
)
~~~

Kết quả:

| ProductName đang hiển thị | Sales Amount | Sales Selected Products | % Selected Products |
|---|---:|---:|---:|
| Laptop | 150 | 275 | 54,55% |
| Mouse | 50 | 275 | 18,18% |
| Monitor | 75 | 275 | 27,27% |
| **Tổng** | **275** | **275** | **100,00%** |

Mẫu số là tổng của ba sản phẩm người xem đã chọn. Vì thế Grand Total của tỷ trọng theo lựa chọn là 100%.

## 9. So sánh trực tiếp ALL và ALLSELECTED

| Câu hỏi | ALL(DimProduct) | ALLSELECTED(DimProduct) |
|---|---|---|
| Bỏ bộ lọc ProductName do hàng Matrix áp dụng? | Có | Có |
| Bỏ lựa chọn sản phẩm từ slicer? | Có | Thường giữ lựa chọn tường minh từ slicer |
| Bỏ bộ lọc Category/Brand trên cùng dimension? | Có | Giữ các bộ lọc tường minh ngoài hàng/cột visual |
| Giữ bộ lọc Year từ DimDate? | Có | Có |
| Giữ bộ lọc Region từ DimRegion? | Có | Có |
| Mẫu số trong ví dụ | 305 | 275 |
| Ý nghĩa tỷ trọng | So với tất cả sản phẩm | So với nhóm sản phẩm được chọn |

Trong báo cáo thực tế, hãy kiểm tra trường được đặt ở slicer, Rows, Columns, page filter và report filter. Hành vi ALLSELECTED dựa trên cấu trúc truy vấn và ngữ cảnh thực tế; không nên hiểu đơn giản rằng nó “luôn giữ mọi slicer” bất kể cách visual được xây dựng.

Nếu slicer không giới hạn sản phẩm hoặc người xem chọn tất cả sản phẩm, hai mẫu số trong ví dụ đều bằng 305 và hai tỷ lệ sẽ trùng nhau. Sự khác biệt chỉ xuất hiện khi tập sản phẩm được chọn là một phần của toàn bộ danh mục.

## 10. ALL theo bảng và ALL theo cột

ALL có thể nhận một bảng hoặc một hay nhiều cột từ cùng một bảng.

Đối số của ALL phải là tham chiếu tới bảng hoặc cột có sẵn trong model; không truyền một biểu thức bảng tùy ý. Nếu truyền nhiều cột, các cột phải thuộc cùng một bảng.

### 10.1. Xóa tất cả bộ lọc của dimension

~~~dax
Sales All Product Attributes =
CALCULATE (
    [Sales Amount],
    ALL ( DimProduct )
)
~~~

Nếu người xem lọc Category = Computer, Brand = A hoặc ProductName = Laptop, tất cả bộ lọc trên DimProduct đều bị xóa trong mẫu số.

### 10.2. Chỉ xóa bộ lọc trên ProductName

~~~dax
Sales All Product Names in Current Category =
CALCULATE (
    [Sales Amount],
    ALL ( DimProduct[ProductName] )
)
~~~

ALL(DimProduct[ProductName]) chỉ xóa bộ lọc trên ProductName. Bộ lọc Category, Brand hoặc thuộc tính khác của DimProduct vẫn còn.

Ví dụ người xem chọn Category = Computing và Matrix có ProductName ở Rows. Mẫu số có thể là tổng tất cả sản phẩm trong Category = Computing, thay vì tất cả sản phẩm thuộc mọi Category.

### 10.3. Chọn ALLSELECTED theo bảng hay cột

~~~dax
Sales Selected Product Names =
CALCULATE (
    [Sales Amount],
    ALLSELECTED ( DimProduct[ProductName] )
)
~~~

Phiên bản theo cột tập trung vào ProductName. Các bộ lọc trên cột khác của DimProduct vẫn có thể giới hạn kết quả. Dùng ALLSELECTED(DimProduct) khi muốn tính visual total trên dimension sản phẩm trong khi giữ các bộ lọc tường minh bên ngoài visual.

Chọn đối số nhỏ nhất thể hiện đúng ý định nghiệp vụ. Đừng dùng ALL(DimProduct) nếu chỉ cần bỏ ProductName mà vẫn phải giữ Category.

## 11. REMOVEFILTERS và mối liên hệ với ALL

Khi mục đích duy nhất là xóa bộ lọc bên trong CALCULATE, có thể dùng REMOVEFILTERS:

~~~dax
Sales All Products =
CALCULATE (
    [Sales Amount],
    REMOVEFILTERS ( DimProduct )
)
~~~

Với vai trò filter modifier, cách này diễn đạt trực tiếp ý định xóa filter. ALL còn có thể được dùng như một hàm trả về bảng/giá trị trong các biểu thức DAX; REMOVEFILTERS chỉ dùng để xóa bộ lọc.

Hai công thức Sales All Products ở mục 7 và mục này có cùng ý nghĩa trong trường hợp đơn giản đang xét. Không thay ALLSELECTED bằng REMOVEFILTERS nếu yêu cầu là giữ tập lựa chọn bên ngoài visual.

## 12. Chọn đúng measure theo yêu cầu dashboard

### 12.1. Tỷ trọng so với tất cả sản phẩm

Dùng khi câu hỏi là: “Sản phẩm này đóng góp bao nhiêu phần trăm doanh thu của toàn danh mục, trong các bộ lọc ngày/khu vực hiện tại?”

~~~dax
Sales % of All Products =
DIVIDE (
    [Sales Amount],
    CALCULATE (
        [Sales Amount],
        ALL ( DimProduct )
    )
)
~~~

### 12.2. Tỷ trọng so với nhóm người xem chọn

Dùng khi câu hỏi là: “Trong nhóm sản phẩm đang xem, mỗi sản phẩm đóng góp bao nhiêu phần trăm?”

~~~dax
Sales % of Selected Products =
DIVIDE (
    [Sales Amount],
    CALCULATE (
        [Sales Amount],
        ALLSELECTED ( DimProduct )
    )
)
~~~

### 12.3. Tỷ trọng so với Category đang chọn

Nếu Category là phạm vi cần giữ và ProductName là cấp hiển thị:

~~~dax
Sales % of Category =
DIVIDE (
    [Sales Amount],
    CALCULATE (
        [Sales Amount],
        ALL ( DimProduct[ProductName] )
    )
)
~~~

Khi đó bộ lọc Category vẫn được giữ, còn bộ lọc ProductName của hàng Matrix được xóa khỏi mẫu số.

## 13. DIVIDE và mẫu số bằng 0 hoặc BLANK

Nên dùng DIVIDE thay cho phép chia trực tiếp khi tính tỷ lệ:

~~~dax
Sales % of Selected Products =
DIVIDE (
    [Sales Amount],
    [Sales Selected Products]
)
~~~

Nếu mẫu số bằng 0 hoặc BLANK, DIVIDE trả BLANK theo mặc định. Có thể chỉ định kết quả thay thế:

~~~dax
Sales % of Selected Products Display =
DIVIDE (
    [Sales Amount],
    [Sales Selected Products],
    0
)
~~~

Chỉ hiển thị 0 nếu người dùng báo cáo muốn số 0 thay cho BLANK. BLANK có thể có nghĩa là không có dữ liệu hoặc không có tập được chọn; không phải lúc nào cũng tương đương tỷ lệ 0%.

## 14. Các tình huống dễ hiểu sai

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| ALL(DimProduct) vẫn thay đổi khi chọn Region | Bộ lọc Region được giữ đúng theo thiết kế | Kiểm tra measure có chỉ xóa DimProduct hay không |
| ALL(DimProduct) vẫn chịu lọc ProductKey | Visual/slicer đang dùng cột ProductKey ở Sales fact | Dùng dimension trong visual hoặc xử lý đúng cột fact có filter |
| ALLSELECTED trả tổng khác dự kiến | Slicer, visual, page filter hoặc tương tác visual tạo ngữ cảnh khác | Kiểm tra từng trường trong Filters pane và thử measure trong Matrix tối giản |
| ALL(DimProduct[ProductName]) vẫn bị giới hạn Category | Công thức chỉ xóa ProductName | Dùng ALL(DimProduct) nếu muốn bỏ cả Category |
| Grand Total của % Selected = 100% | Đây là tỷ trọng trên tập đã chọn | Nếu muốn so với mọi sản phẩm, dùng % All Products |
| Tổng các tỷ trọng theo nhóm lớn hơn 100% | Các nhóm có thể chồng lấp hoặc distinct/entity không cộng dồn | Kiểm tra grain và tính duy nhất giữa các nhóm |
| Kết quả ALL thay đổi khi lọc nhiều cột cùng dimension | Có thể liên quan đến auto-exist và tổ hợp giá trị tồn tại | Thiết kế lại dimension/slicer hoặc kiểm tra ví dụ cụ thể |
| ALLSELECTED cho kết quả khó giải thích trong iterator | Ngữ cảnh do iterator và nested measure phức tạp | Tách measure, kiểm tra ở visual đơn giản và hạn chế gọi trong iterator nếu chưa hiểu shadow filter context |
| Mẫu số bằng 0 | Không có doanh thu trong ngữ cảnh hiện tại | Dùng DIVIDE và quyết định hiển thị BLANK hay 0 |

### 14.1. Cẩn trọng khi xóa filter trên bảng fact

Trong mô hình sao, Product slicer thường lọc Sales qua quan hệ từ DimProduct. Nếu viết:

~~~dax
Sales All Products =
CALCULATE (
    [Sales Amount],
    ALL ( Sales )
)
~~~

thì không nên mặc định rằng mọi bộ lọc từ dimension đã bị xóa theo cách mong muốn. Bộ lọc từ dimension có thể tiếp tục truyền qua quan hệ. Nếu câu hỏi là xóa phạm vi sản phẩm, hãy chỉ rõ dimension:

~~~dax
CALCULATE (
    [Sales Amount],
    ALL ( DimProduct )
)
~~~

Thiết kế dimension/fact rõ ràng giúp công thức dễ đọc và dễ kiểm thử hơn.

### 14.2. ALL không vượt qua Row-Level Security

ALL và REMOVEFILTERS sửa filter context của phép tính, nhưng không phải cơ chế bỏ qua quyền bảo mật cấp dòng (RLS). Người xem vẫn chỉ được tính trên dữ liệu mà quyền của họ cho phép truy cập.

## 15. ALLSELECTED trong iterator và measure lồng nhau

ALLSELECTED hữu ích cho visual total, nhưng hành vi có thể phức tạp hơn khi được gọi bên trong iterator như SUMX hoặc trong measure lồng nhiều cấp. Iterator có thể tạo shadow filter context; ALLSELECTED có thể khôi phục một ngữ cảnh trước đó thay vì chỉ “giữ slicer” theo cách người mới hình dung.

Với tỷ trọng đơn giản trên Matrix, nên giữ ALLSELECTED ở measure denominator trực tiếp như mục 8. Khi cần dùng trong SUMX, ADDCOLUMNS hoặc measure lồng nhau:

1. Viết measure nhỏ riêng cho mẫu số.
2. Thử measure trên một visual tối giản với một dimension.
3. Kiểm tra khi thêm/bỏ slicer và khi đổi cấp drill-down.
4. So sánh từng hàng với Grand Total.
5. Dùng DAX Studio hoặc Performance Analyzer để kiểm tra truy vấn nếu kết quả vẫn khó giải thích.

Không đưa ALLSELECTED vào mọi measure phần trăm chỉ vì dashboard có slicer. Chỉ dùng khi mẫu số phải phản ánh tập lựa chọn trong truy vấn visual.

## 16. Quy trình kiểm tra trong Power BI

1. Tạo quan hệ DimProduct, DimDate, DimRegion tới Sales.
2. Tạo measure Sales Amount.
3. Tạo Sales All Products và Sales Selected Products.
4. Tạo hai measure phần trăm bằng DIVIDE.
5. Thêm Year và Region vào slicer.
6. Thêm ProductName vào slicer và chọn Laptop, Mouse, Monitor.
7. Tạo Matrix với ProductName ở Rows; thêm Sales Amount, Sales All Products, Sales Selected Products và hai measure tỷ trọng vào Values.
8. Kiểm tra các giá trị từng hàng và Grand Total theo bảng ở mục 7–8.
9. Bỏ slicer ProductName hoặc chọn thêm Keyboard; kiểm tra mẫu số thay đổi ra sao.
10. Thay Region = North bằng South; xác nhận cả hai mẫu số đổi theo khu vực nhưng vẫn khác nhau về phạm vi sản phẩm.

Với Region = South và vẫn chọn Laptop, Mouse, Monitor:

- Sales All Products = 40 + 10 + 20 + 5 = **75**.
- Sales Selected Products = 40 + 10 + 20 = **70**.
- Grand Total % All Products = 70/75 = **93,33%**.
- Grand Total % Selected Products = 70/70 = **100,00%**.

Nếu bỏ bộ lọc Region, vẫn giữ Year = 2026 và ba sản phẩm đã chọn:

- Sales All Products = **380**.
- Sales Selected Products = 190 + 60 + 95 = **345**.
- Grand Total % All Products = 345/380 = **90,79%**.
- Grand Total % Selected Products = **100,00%**.

### 16.1. Bộ measure đầy đủ

Tạo từng measure riêng trong Power BI Desktop:

~~~dax
Sales Amount =
SUM ( Sales[NetSales] )

Sales All Products =
CALCULATE (
    [Sales Amount],
    ALL ( DimProduct )
)

Sales Selected Products =
CALCULATE (
    [Sales Amount],
    ALLSELECTED ( DimProduct )
)

Sales % All Products =
DIVIDE (
    [Sales Amount],
    [Sales All Products]
)

Sales % Selected Products =
DIVIDE (
    [Sales Amount],
    [Sales Selected Products]
)
~~~

Định dạng hai measure tỷ trọng thành Percentage, chọn số chữ số thập phân phù hợp với quy ước báo cáo.

## 17. Bài tập độc lập: tỷ trọng doanh thu theo nhóm điện tử

**Bộ dữ liệu riêng**, không cộng với bảng Laptop/Mouse/Monitor/Keyboard ở các mục trước.

Bảng Sales có các giá trị doanh thu năm 2026:

| Khu vực | Sản phẩm | NetSales (nghìn VND) |
|---|---|---:|
| North | Phone | 150 |
| South | Phone | 30 |
| North | Tablet | 100 |
| South | Tablet | 20 |
| North | Camera | 50 |
| South | Camera | 10 |
| North | Accessory | 15 |
| South | Accessory | 5 |

Người xem chọn:

- Year = 2026.
- Region = North.
- Slicer ProductName chọn Phone và Tablet; bỏ chọn Camera và Accessory.
- Matrix có ProductName ở Rows.

**Yêu cầu:**

1. Viết measure Sales Amount.
2. Viết measure mẫu số bằng ALL(DimProduct).
3. Viết measure mẫu số bằng ALLSELECTED(DimProduct).
4. Tính tỷ trọng Phone và Tablet theo cả hai mẫu số.
5. Tính Grand Total của hai measure phần trăm.
6. Giải thích vì sao mẫu số ALL vẫn gồm Camera và Accessory còn mẫu số ALLSELECTED không gồm hai sản phẩm đó.
7. Nêu điều gì xảy ra khi bỏ chọn Region = North.

### 17.1. Gợi ý tự đối chiếu

Trong North:

- Phone = 150.
- Tablet = 100.
- Camera = 50.
- Accessory = 15.
- Tổng tất cả sản phẩm = 315.
- Tổng hai sản phẩm được chọn = 250.

| ProductName | Sales Amount | % All Products | % Selected Products |
|---|---:|---:|---:|
| Phone | 150 | 47,62% | 60,00% |
| Tablet | 100 | 31,75% | 40,00% |
| **Tổng** | **250** | **79,37%** | **100,00%** |

Khi bỏ bộ lọc Region = North, cả mẫu số ALL và ALLSELECTED đều bao gồm dữ liệu North + South; mẫu số ALL vẫn bao gồm cả bốn sản phẩm, còn ALLSELECTED chỉ gồm Phone và Tablet nếu slicer sản phẩm vẫn giữ nguyên.

Khi đó:

- Tổng tất cả sản phẩm = 380.
- Tổng Phone và Tablet = 180 + 120 = 300.
- Grand Total % All Products = 300/380 = **78,95%**.
- Grand Total % Selected Products = **100,00%**.

## 18. Tiêu chí chấp nhận có thể kiểm thử

Dùng bộ dữ liệu ở mục 5 và bài tập ở mục 17:

| Mã | Tình huống | Kết quả chấp nhận |
|---|---|---|
| **AC-01** | Sales Amount khi chỉ lọc Year = 2026, Region = North và không giới hạn sản phẩm | 305 nghìn VND |
| **AC-02** | Product slicer chọn Laptop, Mouse, Monitor | Sales Amount = 275 nghìn VND |
| **AC-03** | Sales All Products dùng ALL(DimProduct) | Mẫu số = 305 nghìn VND |
| **AC-04** | Sales Selected Products dùng ALLSELECTED(DimProduct) | Mẫu số = 275 nghìn VND |
| **AC-05** | % All Products của Laptop | 49,18% |
| **AC-06** | % Selected Products của Laptop | 54,55% |
| **AC-07** | Grand Total % All Products | 90,16% |
| **AC-08** | Grand Total % Selected Products | 100,00% |
| **AC-09** | Xóa ProductName filter bằng ALL(DimProduct) | Keyboard được tính trong mẫu số |
| **AC-10** | Dùng ALLSELECTED với product slicer | Keyboard bị loại khỏi mẫu số khi không được chọn |
| **AC-11** | Thay Region North bằng South | Cả hai mẫu số thay đổi theo Region |
| **AC-12** | Dùng ALL(DimProduct[ProductName]) | Bộ lọc Category/Brand trên cột khác vẫn được giữ |
| **AC-13** | Dùng ALL(DimProduct) | Bộ lọc trên toàn bộ thuộc tính DimProduct được xóa |
| **AC-14** | Dùng REMOVEFILTERS(DimProduct) trong CALCULATE | Cho kết quả cùng ý nghĩa với ALL(DimProduct) trong tình huống mẫu |
| **AC-15** | Mẫu số bằng 0 | DIVIDE trả BLANK hoặc giá trị thay thế đã khai báo |
| **AC-16** | Product filter đặt trực tiếp trên Sales[ProductKey] | Không giả định ALL(DimProduct) tự xóa bộ lọc fact trực tiếp |
| **AC-17** | Dùng measure trong Matrix theo ProductName | Mỗi hàng và Grand Total được tính theo filter context tương ứng |
| **AC-18** | Bài tập Phone/Tablet | Mẫu số ALL = 315; ALLSELECTED = 250; tỷ trọng Grand Total lần lượt 79,37% và 100% |
| **AC-19** | Đổi Region sang South, vẫn chọn ba sản phẩm chính | Mẫu số ALL = 75; ALLSELECTED = 70; Grand Total lần lượt 93,33% và 100% |
| **AC-20** | Bỏ bộ lọc Region trong bài tập Phone/Tablet | Mẫu số ALL = 380; ALLSELECTED = 300; Grand Total lần lượt 78,95% và 100% |

Với mỗi AC, ghi các bộ lọc đang hoạt động, measure, mẫu số, tử số, giá trị mong đợi và PASS/FAIL. Các AC-11, AC-12 và AC-16 đặc biệt hữu ích để xác nhận phạm vi xóa filter đúng với thiết kế model.

## 19. Checklist trước khi phát hành measure tỷ trọng

- [ ] Đã mô tả rõ mẫu số là toàn bộ danh mục hay chỉ tập được chọn?
- [ ] Slicer và visual đang dùng cột từ dimension hay fact?
- [ ] Đã xác định đúng bảng/cột cần xóa bộ lọc?
- [ ] ALL(DimProduct) có đang xóa thêm Category/Brand mà nghiệp vụ muốn giữ?
- [ ] ALLSELECTED có giữ đúng các bộ lọc tường minh của người xem?
- [ ] Bộ lọc ngày, khu vực và các dimension khác có được giữ đúng?
- [ ] Đã kiểm tra kết quả ở từng hàng và Grand Total?
- [ ] Đã thử bỏ/chọn thêm sản phẩm trên slicer?
- [ ] Đã thử thay đổi slicer Region và Year?
- [ ] Đã dùng DIVIDE để xử lý mẫu số bằng 0?
- [ ] Đã kiểm tra hành vi khi measure được đặt trong iterator hoặc measure lồng nhau?
- [ ] Đã xác nhận RLS vẫn giới hạn dữ liệu theo quyền người xem?
- [ ] Tên measure và tiêu đề visual có nói rõ mẫu số?

**Ghi nhớ:** ALL xóa bộ lọc trên bảng/cột được chỉ định; ALLSELECTED thường dùng để tính visual total trên tập người xem đã chọn, giữ các bộ lọc tường minh bên ngoài hàng/cột của visual. Hãy xác định mẫu số trước, dùng đúng dimension trong model, rồi kiểm tra cả từng hàng và Grand Total. Không coi ALLSELECTED là cách “giữ mọi slicer” trong mọi cấu trúc truy vấn.

**Tài liệu tham khảo chính thức:**

- [ALL — Microsoft Learn](https://learn.microsoft.com/en-us/dax/all-function-dax)
- [ALLSELECTED — Microsoft Learn](https://learn.microsoft.com/en-us/dax/allselected-function-dax)
- [CALCULATE — Microsoft Learn](https://learn.microsoft.com/en-us/dax/calculate-function-dax)
- [REMOVEFILTERS — Microsoft Learn](https://learn.microsoft.com/en-us/dax/removefilters-function-dax)
- [DIVIDE — Microsoft Learn](https://learn.microsoft.com/en-us/dax/divide-function-dax)
- [Filter functions — Microsoft Learn](https://learn.microsoft.com/en-us/dax/filter-functions-dax)
- [Understanding filter context in DAX — Microsoft Learn](https://learn.microsoft.com/en-us/dax/dax-overview)
