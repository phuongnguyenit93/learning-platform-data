# Dùng CALCULATETABLE để kiểm tra tập bản ghi thực sự tham gia phép tính

## 1. Vì sao cần kiểm tra tập bản ghi?

Một measure trong Power BI thường chỉ trả về một kết quả tổng hợp như doanh thu, số đơn hoặc số khách hàng. Khi kết quả khác kỳ vọng, chỉ nhìn con số cuối cùng thường chưa đủ để tìm nguyên nhân. Người làm BI cần biết **những dòng dữ liệu nào đang được giữ lại trong ngữ cảnh tính toán**.

Ví dụ, measure doanh thu tháng 11 của nhóm Laptop đang thấp hơn báo cáo nguồn. Có thể do:

- Bộ lọc ngày chỉ giữ một phần tháng.
- Danh mục sản phẩm không ánh xạ đúng.
- Trạng thái giao dịch bị lọc thành PAID.
- Một slicer khác đang thu hẹp dữ liệu.
- Quan hệ giữa dimension và fact không truyền bộ lọc như dự kiến.
- Một điều kiện trong measure loại bỏ các dòng có giá trị bằng 0 hoặc âm.

Hàm **CALCULATETABLE** giúp kiểm tra vấn đề này bằng cách đánh giá một biểu thức bảng trong filter context được chỉ định. Thay vì chỉ xem tổng doanh thu, ta có thể trả về danh sách dòng FactSales thỏa cùng điều kiện để xem mã giao dịch, ngày, sản phẩm, trạng thái và số tiền.

Cú pháp tổng quát:

~~~dax
CALCULATETABLE (
    <table_expression>,
    <filter1>,
    <filter2>,
    ...
)
~~~

- Đối số đầu tiên là biểu thức bảng cần đánh giá.
- Các đối số tiếp theo thay đổi hoặc bổ sung filter context.
- Kết quả là một bảng (table value), có thể được dùng để kiểm tra, đếm dòng, tính tổng hoặc truyền vào hàm DAX khác.

**CALCULATETABLE là phiên bản trả về bảng của CALCULATE.** CALCULATE đánh giá một biểu thức scalar trong filter context đã sửa đổi; CALCULATETABLE đánh giá một biểu thức bảng trong filter context đã sửa đổi.

Bài thuộc chương **Ngữ cảnh tính toán DAX** của module **BUSINESS_INTELLIGENCE**: xây dựng hệ thống báo cáo phục vụ quyết định kinh doanh, chuẩn hóa chỉ số, lập mô hình dữ liệu, thiết kế bảng tính và dashboard, kiểm tra số liệu và tổ chức cập nhật bằng Excel, Power BI, Tableau hoặc Looker.

### Kết quả học tập

Sau bài này, người học có thể:

1. Giải thích vai trò của CALCULATETABLE trong việc đánh giá biểu thức bảng.
2. Phân biệt CALCULATETABLE và CALCULATE.
3. Dùng EVALUATE trong DAX query để xem các dòng được giữ lại.
4. Đọc filter context từ slicer, visual và các bộ lọc trong công thức.
5. Phân biệt hành vi ghi đè bộ lọc mặc định với KEEPFILTERS.
6. Dùng FILTER, REMOVEFILTERS và các filter modifier đúng mục đích.
7. Đối chiếu rowset với measure tổng hợp để tìm nguyên nhân sai lệch.
8. Hiểu context transition khi CALCULATETABLE được gọi trong row context.
9. Kiểm tra quan hệ ngày, sản phẩm, khách hàng và cửa hàng.
10. Tránh nhầm tập dòng được chọn với tập giá trị thực sự đóng góp vào phép tổng hợp.

## 2. CALCULATETABLE khác CALCULATE như thế nào?

Hai hàm có cấu trúc tương tự nhưng kiểu kết quả khác nhau:

| Hàm | Đánh giá | Kiểu kết quả |
|---|---|---|
| CALCULATE | Một biểu thức scalar, thường là measure hoặc phép tổng hợp. | Một giá trị như số, ngày, text hoặc BLANK. |
| CALCULATETABLE | Một biểu thức bảng như FactSales, FILTER(...) hoặc SELECTCOLUMNS(...). | Một table value. |

Ví dụ measure doanh thu:

~~~dax
Net Sales =
SUM ( FactSales[NetSalesVND] )
~~~

Dùng CALCULATE để tính doanh thu trong trạng thái PAID:

~~~dax
Paid Sales =
CALCULATE (
    [Net Sales],
    FactSales[Status] = "PAID"
)
~~~

Dùng CALCULATETABLE để lấy các dòng PAID:

~~~dax
Paid Sales Rows =
CALCULATETABLE (
    FactSales,
    FactSales[Status] = "PAID"
)
~~~

Biểu thức thứ hai trả về tập dòng FactSales có trạng thái PAID trong filter context đang xét. Nó không phải measure có thể đặt trực tiếp vào Card như một số doanh thu. Muốn biết số dòng, dùng COUNTROWS; muốn tính tổng, dùng SUMX hoặc CALCULATE.

~~~dax
Paid Sales Row Count =
COUNTROWS (
    CALCULATETABLE (
        FactSales,
        FactSales[Status] = "PAID"
    )
)
~~~

### 2.1. Vì sao rowset hữu ích khi kiểm tra measure?

Một measure có thể trả về 32.000.000 VND. Nếu con số đó sai, rowset cho phép kiểm tra:

- Có đúng các SalesLineID dự kiến không?
- Có giao dịch bị loại do Status không?
- Có dòng từ tháng khác lọt vào không?
- Có sản phẩm sai danh mục không?
- Có dòng bị lặp do quan hệ hoặc dữ liệu nguồn không?
- Tổng Amount của các dòng có bằng measure không?

Rowset giúp biến câu hỏi “vì sao tổng sai?” thành câu hỏi cụ thể “dòng nào được giữ và điều kiện nào giữ dòng đó?”.

## 3. Hiểu filter context trước khi gọi CALCULATETABLE

Filter context là tập các điều kiện đang giới hạn dữ liệu tại thời điểm biểu thức được đánh giá.

Filter context có thể đến từ:

- Slicer trên report page.
- Bộ lọc của visual.
- Page filter hoặc report filter.
- Bộ lọc được tạo trong CALCULATE/CALCULATETABLE.
- Quan hệ giữa dimension và fact.
- Row-Level Security (RLS).

Ví dụ người dùng chọn:

- YearMonth = 2026-11.
- Category = Laptop.
- Store = HN.

Nếu quan hệ trong mô hình cho phép truyền bộ lọc từ DimDate, DimProduct và DimStore sang FactSales, các dòng FactSales được xem xét sẽ bị thu hẹp theo cả ba điều kiện.

~~~mermaid
flowchart TD
    A["Slicer / Visual filters"] --> D["Filter context"]
    B["CALCULATETABLE filter arguments"] --> D
    C["RLS and active relationships"] --> D
    D --> E["Evaluate table expression"]
    E --> F["Returned rowset"]
~~~

CALCULATETABLE không tự biết ý nghĩa kinh doanh của bộ lọc. Nó chỉ đánh giá biểu thức bảng theo filter context sau khi các điều kiện được áp dụng.

### 3.1. Filter context không phải row context

- **Filter context** giới hạn tập dòng có thể được nhìn thấy bởi biểu thức.
- **Row context** xác định dòng hiện tại khi DAX lặp qua một bảng hoặc đánh giá biểu thức theo dòng.

CALCULATETABLE có thể thực hiện context transition: nếu được gọi trong row context, nó chuyển các giá trị của dòng hiện tại thành filter context trước khi đánh giá biểu thức bảng.

Sự khác biệt này quan trọng khi CALCULATETABLE nằm trong SUMX, ADDCOLUMNS hoặc một biểu thức lặp khác.

## 4. Bộ dữ liệu minh họa

Giả sử mô hình sao có các bảng:

- DimDate: ngày và kỳ báo cáo.
- DimProduct: mã sản phẩm và nhóm sản phẩm.
- DimStore: cửa hàng.
- FactSales: từng dòng hàng trong giao dịch.

Các quan hệ một chiều từ dimension sang FactSales:

~~~mermaid
flowchart TD
    Date["DimDate"] --> Sales["FactSales"]
    Product["DimProduct"] --> Sales
    Store["DimStore"] --> Sales
~~~

FactSales có các cột:

| Cột | Ý nghĩa |
|---|---|
| SalesLineID | Khóa duy nhất của dòng bán hàng. |
| OrderID | Mã giao dịch. |
| OrderDate | Ngày bán. |
| ProductKey | Khóa sản phẩm. |
| StoreKey | Khóa cửa hàng. |
| Status | Trạng thái giao dịch. |
| NetSalesVND | Doanh thu thuần của dòng. |

Dữ liệu mẫu:

| SalesLineID | OrderID | OrderDate | Category | Store | Status | NetSalesVND |
|---|---|---|---|---|---|---:|
| L001 | O001 | 2026-11-02 | Laptop | HN | PAID | 20.000.000 |
| L002 | O002 | 2026-11-05 | Laptop | HN | PAID | 12.000.000 |
| L003 | O003 | 2026-11-06 | Laptop | HN | CANCELLED | 10.000.000 |
| L004 | O004 | 2026-11-08 | Accessories | HN | PAID | 1.500.000 |
| L005 | O005 | 2026-12-01 | Laptop | HN | PAID | 11.000.000 |
| L006 | O006 | 2026-11-12 | Laptop | HN | PAID | 0 |

Các trường Category và Store trong bảng minh họa là thuộc tính tra cứu từ dimension. Trong model thật, FactSales lưu ProductKey/StoreKey và bộ lọc truyền qua quan hệ tới DimProduct/DimStore.

Yêu cầu kiểm tra: lấy các dòng trong tháng 11/2026, thuộc nhóm Laptop, tại HN, có Status = PAID và NetSalesVND lớn hơn 0.

Kết quả dự kiến là L001 và L002:

- Số dòng: 2.
- Tổng NetSalesVND: 32.000.000 VND.

Các dòng L003, L004, L005 và L006 bị loại bởi trạng thái, nhóm sản phẩm, kỳ báo cáo hoặc điều kiện số tiền.

## 5. Dùng CALCULATETABLE để lấy rowset

Một query DAX có thể dùng CALCULATETABLE để tạo tập dòng, sau đó EVALUATE để hiển thị kết quả.

~~~dax
DEFINE
    VAR __ParticipatingRows =
        CALCULATETABLE (
            SELECTCOLUMNS (
                FactSales,
                "SalesLineID", FactSales[SalesLineID],
                "OrderID", FactSales[OrderID],
                "OrderDate", FactSales[OrderDate],
                "Status", FactSales[Status],
                "NetSalesVND", FactSales[NetSalesVND]
            ),
            KEEPFILTERS ( DimDate[YearMonth] = "2026-11" ),
            KEEPFILTERS ( DimProduct[Category] = "Laptop" ),
            KEEPFILTERS ( DimStore[StoreCode] = "HN" ),
            KEEPFILTERS ( FactSales[Status] = "PAID" ),
            KEEPFILTERS ( FactSales[NetSalesVND] > 0 )
        )

EVALUATE
    __ParticipatingRows

ORDER BY
    [OrderDate],
    [OrderID],
    [SalesLineID]
~~~

Kết quả:

| SalesLineID | OrderID | OrderDate | Status | NetSalesVND |
|---|---|---|---|---:|
| L001 | O001 | 2026-11-02 | PAID | 20.000.000 |
| L002 | O002 | 2026-11-05 | PAID | 12.000.000 |

### 5.1. Đọc cấu trúc query

- DEFINE khai báo biến bảng ở phạm vi query.
- __ParticipatingRows lưu kết quả CALCULATETABLE.
- SELECTCOLUMNS giới hạn các cột cần quan sát.
- Các đối số sau SELECTCOLUMNS thiết lập filter context.
- EVALUATE yêu cầu DAX query trả về table value.
- ORDER BY sắp xếp kết quả hiển thị.

Đây là cách kiểm tra trực tiếp các dòng của mô hình trong **DAX Query View** của Power BI hoặc công cụ truy vấn DAX như DAX Studio.

### 5.2. Vì sao dùng SELECTCOLUMNS?

Có thể trả trực tiếp toàn bộ FactSales:

~~~dax
EVALUATE
    CALCULATETABLE (
        FactSales,
        FactSales[Status] = "PAID"
    )
~~~

Nhưng fact table có thể chứa nhiều cột không cần thiết. SELECTCOLUMNS giúp:

- Chỉ hiển thị khóa và trường cần kiểm tra.
- Giảm lượng dữ liệu trả về.
- Làm kết quả dễ đọc.
- Tránh đưa các trường nhạy cảm không cần thiết vào kết quả debug.

Khi kiểm tra, chỉ chọn đủ cột để xác định dòng và giải thích vì sao dòng được giữ.

## 6. Dùng cùng điều kiện với measure để đối chiếu

Giả sử measure cần kiểm tra là doanh thu của các dòng PAID có NetSalesVND dương:

~~~dax
Paid Positive Sales =
CALCULATE (
    SUM ( FactSales[NetSalesVND] ),
    KEEPFILTERS ( FactSales[Status] = "PAID" ),
    KEEPFILTERS ( FactSales[NetSalesVND] > 0 )
)
~~~

Measure này dùng filter context hiện tại và bổ sung hai điều kiện:

- Status phải là PAID.
- NetSalesVND phải lớn hơn 0.

Để đối chiếu rowset, tạo biến bảng với cùng các điều kiện, đồng thời thêm kỳ, nhóm sản phẩm và cửa hàng:

~~~dax
DEFINE
    MEASURE FactSales[Paid Positive Sales] =
        CALCULATE (
            SUM ( FactSales[NetSalesVND] ),
            KEEPFILTERS ( FactSales[Status] = "PAID" ),
            KEEPFILTERS ( FactSales[NetSalesVND] > 0 )
        )

    VAR __Rows =
        CALCULATETABLE (
            SELECTCOLUMNS (
                FactSales,
                "SalesLineID", FactSales[SalesLineID],
                "OrderID", FactSales[OrderID],
                "NetSalesVND", FactSales[NetSalesVND]
            ),
            KEEPFILTERS ( DimDate[YearMonth] = "2026-11" ),
            KEEPFILTERS ( DimProduct[Category] = "Laptop" ),
            KEEPFILTERS ( DimStore[StoreCode] = "HN" ),
            KEEPFILTERS ( FactSales[Status] = "PAID" ),
            KEEPFILTERS ( FactSales[NetSalesVND] > 0 )
        )

EVALUATE
    ROW (
        "RowCount", COUNTROWS ( __Rows ),
        "RowsetTotalVND", SUMX ( __Rows, [NetSalesVND] ),
        "MeasureTotalVND",
            CALCULATE (
                [Paid Positive Sales],
                KEEPFILTERS ( DimDate[YearMonth] = "2026-11" ),
                KEEPFILTERS ( DimProduct[Category] = "Laptop" ),
                KEEPFILTERS ( DimStore[StoreCode] = "HN" )
            )
    )
~~~

Kết quả dự kiến:

| RowCount | RowsetTotalVND | MeasureTotalVND |
|---:|---:|---:|
| 2 | 32.000.000 | 32.000.000 |

Nếu RowsetTotalVND khác MeasureTotalVND, hãy kiểm tra xem hai biểu thức có cùng điều kiện, cùng quan hệ và cùng filter context không.

### 6.1. Điều kiện phải khớp với measure thật

Nếu measure thực tế còn lọc theo kênh, loại đơn hoặc trạng thái hoàn tiền, rowset debug cũng phải thể hiện các điều kiện đó. Nếu measure dùng USERELATIONSHIP, CROSSFILTER, REMOVEFILTERS hoặc TREATAS, query kiểm tra cần phản ánh đúng logic tương ứng.

Một rowset chỉ lặp lại một phần điều kiện của measure không chứng minh được những dòng đó là toàn bộ tập dữ liệu đóng góp vào measure.

### 6.2. Dòng được chọn và giá trị đóng góp là hai khái niệm

Một dòng có thể nằm trong rowset nhưng cột được SUM đang BLANK. SUM bỏ qua giá trị BLANK. Vì vậy:

- Rowset mô tả các dòng thỏa điều kiện lọc.
- Measure tổng hợp mô tả giá trị được tính từ biểu thức trên những dòng đó.
- Nếu cần xác định dòng có đóng góp số học, hãy kiểm tra cả cột được tổng hợp và biểu thức thực tế của measure.

Với ví dụ trên, điều kiện NetSalesVND > 0 loại cả BLANK, 0 và giá trị âm. Nếu measure nghiệp vụ không có điều kiện đó, không tự thêm vào query debug.

## 7. KEEPFILTERS và hành vi ghi đè bộ lọc

Một filter argument dạng Boolean trong CALCULATE/CALCULATETABLE thường thay thế bộ lọc hiện có trên cùng cột. KEEPFILTERS thay đổi hành vi này: bộ lọc mới được giao với bộ lọc đang có (intersection).

Ví dụ người dùng đang chọn Category = Accessories trong slicer.

Không dùng KEEPFILTERS:

~~~dax
Laptop Rows =
CALCULATETABLE (
    FactSales,
    DimProduct[Category] = "Laptop"
)
~~~

Bộ lọc trên cùng cột Category có thể bị thay bằng Laptop trong phạm vi biểu thức.

Dùng KEEPFILTERS:

~~~dax
Laptop Rows Respecting Selection =
CALCULATETABLE (
    FactSales,
    KEEPFILTERS ( DimProduct[Category] = "Laptop" )
)
~~~

Nếu slicer đang chọn Accessories, giao giữa Accessories và Laptop là rỗng; rowset trả về không có dòng.

### 7.1. Khi nào dùng KEEPFILTERS?

Dùng khi điều kiện trong measure hoặc query phải **thu hẹp** lựa chọn hiện có, không ghi đè lựa chọn đó.

Ví dụ:

- Người dùng chọn một số cửa hàng, measure chỉ xét các cửa hàng đó và thêm điều kiện đang hoạt động.
- Người dùng chọn một nhóm sản phẩm, query cần kiểm tra một phân nhóm con.
- Report page đã có filter kỳ, measure bổ sung trạng thái PAID mà vẫn giữ kỳ hiện tại.

Không dùng KEEPFILTERS theo thói quen nếu mục tiêu là thay thế bộ lọc cũ. Hãy quyết định rõ cần ghi đè hay giao bộ lọc.

### 7.2. Ví dụ giao hai bộ lọc

~~~dax
Paid Rows in Current Status Selection =
CALCULATETABLE (
    FactSales,
    KEEPFILTERS ( FactSales[Status] = "PAID" )
)
~~~

Nếu người dùng đang lọc Status = CANCELLED, kết quả là bảng rỗng. Đây có thể là hành vi mong muốn khi query phải tôn trọng lựa chọn người dùng.

## 8. Dùng FILTER khi điều kiện phức tạp

Boolean filter argument phù hợp với các điều kiện cột đơn giản. Khi cần biểu thức phức tạp theo từng dòng, dùng FILTER để tạo table expression.

Ví dụ lấy các dòng có doanh thu lớn hơn mức trung bình của FactSales sau khi bỏ filter trực tiếp trên bảng fact, nhưng vẫn giữ các filter dimension hiện hành:

~~~dax
High Value Sales Rows =
VAR AverageInCurrentDimensions =
    CALCULATE (
        AVERAGE ( FactSales[NetSalesVND] ),
        REMOVEFILTERS ( FactSales[NetSalesVND] )
    )
RETURN
    CALCULATETABLE (
        FactSales,
        FILTER (
            ALL ( FactSales[NetSalesVND] ),
            FactSales[NetSalesVND] > AverageInCurrentDimensions
        )
    )
~~~

Biến AverageInCurrentDimensions được tính trước khi FILTER duyệt các giá trị NetSalesVND. REMOVEFILTERS chỉ bỏ filter trực tiếp trên cột số tiền; filter trên các cột fact khác và filter từ DimDate, DimProduct hoặc DimStore vẫn được giữ. FILTER dùng ALL trên đúng cột NetSalesVND để tạo tập giá trị so sánh, tránh xóa các filter dimension ngoài ý muốn.

FILTER trả về các dòng mà biểu thức điều kiện là TRUE. Nó thường hữu ích khi:

- Điều kiện cần so sánh với một phép tính.
- Điều kiện phụ thuộc nhiều cột của cùng dòng.
- Cần kiểm tra từng dòng theo logic phức tạp.
- Cần tạo một tập con của bảng trước khi dùng làm filter argument.

Không bọc mọi Boolean filter đơn giản trong FILTER nếu không cần. Boolean filter thường ngắn gọn và giúp engine tối ưu tốt hơn.

## 9. Dùng REMOVEFILTERS và ALL để kiểm tra phạm vi

Đôi khi cần so sánh rowset trong filter context hiện tại với rowset không chịu ảnh hưởng của một số bộ lọc.

Ví dụ lấy toàn bộ dòng FactSales bỏ qua bộ lọc ngày:

~~~dax
Sales Rows Ignoring Date =
CALCULATETABLE (
    FactSales,
    REMOVEFILTERS ( DimDate )
)
~~~

Ví dụ lấy toàn bộ dòng sản phẩm Laptop bất kể slicer Category đang chọn gì:

~~~dax
All Laptop Rows =
CALCULATETABLE (
    FactSales,
    REMOVEFILTERS ( DimProduct[Category] ),
    DimProduct[Category] = "Laptop"
)
~~~

REMOVEFILTERS xóa bộ lọc trên bảng hoặc cột được chỉ định trong phạm vi biểu thức. ALL cũng có thể đóng vai trò filter modifier hoặc trả về bảng không bị lọc tùy cách dùng.

### 9.1. Khi debug, ghi rõ bộ lọc nào đã bị xóa

Nếu dùng REMOVEFILTERS hoặc ALL, rowset có thể lớn hơn rất nhiều so với dữ liệu người dùng đang nhìn trên report page. Đó không phải lỗi; query đang trả lời một câu hỏi khác.

Trong ghi chú kiểm tra, nên ghi:

- Filter nào được giữ.
- Filter nào bị xóa.
- Filter nào được thay thế.
- Filter nào được giao với lựa chọn hiện tại.

Không so sánh trực tiếp hai rowset có phạm vi filter khác nhau rồi kết luận một measure bị sai.

## 10. Dùng CALCULATETABLE với quan hệ ngày thay thế

Một FactSales có thể chứa OrderDate và ShipDate. DimDate chỉ có một quan hệ active tới OrderDate; quan hệ tới ShipDate là inactive.

Nếu muốn kiểm tra các dòng theo ngày giao hàng, kích hoạt quan hệ ShipDate trong CALCULATETABLE:

~~~dax
Sales Rows by Ship Date =
CALCULATETABLE (
    FactSales,
    USERELATIONSHIP (
        DimDate[DateKey],
        FactSales[ShipDateKey]
    ),
    KEEPFILTERS ( DimDate[YearMonth] = "2026-11" )
)
~~~

Rowset này sử dụng quan hệ ngày giao hàng trong phạm vi biểu thức. Nó có thể khác với rowset theo OrderDate.

### 10.1. Vì sao cần nêu rõ vai trò ngày?

Một slicer có thể mang nhãn “Tháng 11” nhưng người xem cần biết đang lọc theo:

- Ngày đặt hàng.
- Ngày xuất kho.
- Ngày giao hàng.
- Ngày thanh toán.

Nếu measure dùng ShipDate nhưng query debug chỉ lọc qua OrderDate, hai kết quả sẽ không khớp. Hãy sao chép đúng USERELATIONSHIP hoặc logic ngày của measure đang điều tra.

## 11. Context transition khi CALCULATETABLE nằm trong row context

CALCULATETABLE không chỉ sửa filter context. Nếu nó được gọi trong một row context đang tồn tại, nó thực hiện **context transition**: chuyển các giá trị của dòng hiện tại thành bộ lọc.

Ví dụ cần đếm số dòng bán hàng của từng khách hàng:

~~~dax
Sales Rows by Customer =
SUMX (
    VALUES ( DimCustomer[CustomerKey] ),
    COUNTROWS (
        CALCULATETABLE ( FactSales )
    )
)
~~~

Cách hoạt động:

1. VALUES tạo danh sách CustomerKey duy nhất trong filter context hiện tại.
2. SUMX lặp qua từng CustomerKey và tạo row context.
3. CALCULATETABLE chuyển CustomerKey của dòng hiện tại thành filter context.
4. FactSales được lọc theo khách hàng đó qua relationship.
5. COUNTROWS đếm số dòng bán hàng của khách hàng hiện tại.
6. SUMX cộng số dòng của từng khách hàng.

Nếu bỏ CALCULATETABLE trong ví dụ này:

~~~dax
Sales Rows by Customer - Incorrect =
SUMX (
    VALUES ( DimCustomer[CustomerKey] ),
    COUNTROWS ( FactSales )
)
~~~

COUNTROWS có thể trả cùng số dòng FactSales ở mỗi lần lặp vì row context không tự động lọc fact table. Kết quả sẽ bị nhân theo số khách hàng thay vì đếm từng khách hàng.

### 11.1. Khi nào context transition xuất hiện?

Context transition thường gặp trong:

- SUMX, AVERAGEX, FILTER, ADDCOLUMNS.
- Calculated column khi dùng CALCULATE/CALCULATETABLE.
- Hàm gọi measure bên trong row context (measure được đánh giá với context transition ngầm qua CALCULATE).

Khi debug rowset, hãy xác định CALCULATETABLE đang chạy trong filter context thông thường hay trong row context được chuyển đổi.

## 12. EVALUATE để xem bảng kết quả trong DAX Query View

Measure trong report không thể trả về một bảng để hiển thị như table visual. DAX query dùng EVALUATE để trả về một table expression.

Ví dụ tối giản:

~~~dax
EVALUATE
    CALCULATETABLE (
        FactSales,
        FactSales[Status] = "PAID"
    )
~~~

Trong Power BI Desktop, mở **DAX Query View** và chạy truy vấn. DAX Studio cũng có thể gửi DAX query tới model đang mở hoặc kết nối.

### 12.1. EVALUATE không tự nhận slicer từ report page

Một DAX query độc lập không mặc nhiên thừa hưởng các lựa chọn slicer của một report visual đang mở. Nếu muốn tái tạo filter context của visual:

- Ghi lại các giá trị slicer/page/report filter.
- Thêm các điều kiện tương ứng vào CALCULATETABLE.
- Hoặc dùng Performance Analyzer để sao chép DAX query của visual, sau đó rút gọn và kiểm tra phần filter.

Đây là lý do một query EVALUATE có thể trả nhiều dòng hơn visual trên report: query chưa tái tạo đầy đủ filter context của visual.

### 12.2. Dùng TOPN khi chỉ cần xem mẫu

Nếu bảng rất lớn, có thể xem một phần:

~~~dax
DEFINE
    VAR __Rows =
        CALCULATETABLE (
            FactSales,
            FactSales[Status] = "PAID"
        )

EVALUATE
    TOPN (
        100,
        __Rows,
        FactSales[OrderDate], DESC,
        FactSales[OrderID], ASC
    )
~~~

TOPN chỉ hiển thị tối đa 100 dòng theo thứ tự được chỉ định; nó không chứng minh toàn bộ rowset chỉ có 100 dòng. Muốn biết tổng số dòng, dùng COUNTROWS trên biến bảng đầy đủ.

## 13. Đếm và tổng hợp rowset để đối chiếu

Sau khi có rowset, hãy tính số dòng, tổng giá trị và số khóa duy nhất trực tiếp từ chính biến bảng đó:

~~~dax
DEFINE
    VAR __Rows =
        CALCULATETABLE (
            SELECTCOLUMNS (
                FactSales,
                "SalesLineID", FactSales[SalesLineID],
                "NetSalesVND", FactSales[NetSalesVND]
            ),
            KEEPFILTERS ( DimDate[YearMonth] = "2026-11" ),
            KEEPFILTERS ( DimProduct[Category] = "Laptop" ),
            KEEPFILTERS ( DimStore[StoreCode] = "HN" ),
            KEEPFILTERS ( FactSales[Status] = "PAID" ),
            KEEPFILTERS ( FactSales[NetSalesVND] > 0 )
        )

EVALUATE
    ROW (
        "RowCount", COUNTROWS ( __Rows ),
        "TotalNetSalesVND", SUMX ( __Rows, [NetSalesVND] ),
        "DistinctSalesLines",
            COUNTROWS (
                DISTINCT (
                    SELECTCOLUMNS ( __Rows, "LineID", [SalesLineID] )
                )
            )
    )
~~~

Với rowset L001 và L002, ba kết quả lần lượt là 2, 32.000.000 và 2.

## 14. Cách kiểm tra một measure đang trả kết quả sai

Thực hiện theo quy trình:

1. **Ghi lại measure gốc.** Xác định biểu thức scalar, filter argument và các measure phụ thuộc.
2. **Ghi lại filter context.** Thu thập slicer, visual filter, page filter, report filter và RLS liên quan.
3. **Tạo rowset kiểm tra.** Dùng CALCULATETABLE với cùng điều kiện lọc.
4. **Chọn cột truy vết.** Bao gồm khóa dòng, khóa giao dịch, ngày, trạng thái, danh mục và giá trị cần tổng.
5. **Chạy EVALUATE.** Xem các dòng thực tế được trả về.
6. **Đối chiếu từng điều kiện.** Kiểm tra dòng nào bị giữ hoặc loại bởi từng filter.
7. **Tính tổng từ rowset.** Dùng SUMX hoặc COUNTROWS để kiểm tra số liệu.
8. **So sánh với measure.** Bảo đảm hai biểu thức có cùng filter context và logic.
9. **Kiểm tra quan hệ.** Xác minh relationship active, hướng lọc và khóa dimension.
10. **Khôi phục logic chính thức.** Không để điều kiện debug tạm thời lọt vào measure phát hành.

### 14.1. Ghi nhật ký kết quả kiểm tra

Một bảng ghi nhận điều tra có thể chứa:

| Trường | Ví dụ |
|---|---|
| Measure | Paid Positive Sales |
| Report page/visual | Sales Overview / Net Sales Card |
| Filter context | 2026-11, Laptop, HN |
| Expected row count | 2 |
| Actual row count | 2 |
| Expected total | 32.000.000 |
| Actual total | 32.000.000 |
| Finding | Rowset khớp; kiểm tra tiếp tầng hiển thị nếu visual vẫn sai. |

Không lưu dữ liệu khách hàng hoặc giao dịch nhạy cảm vào log chia sẻ rộng nếu không cần. Có thể ghi khóa kỹ thuật và kết quả tổng hợp để phục vụ audit.

## 15. Những giới hạn cần nhớ

CALCULATETABLE là công cụ kiểm tra mạnh, nhưng không tự trả lời mọi câu hỏi về nguyên nhân.

- Nếu query không tái tạo filter context của visual, rowset sẽ khác visual.
- Nếu measure dùng iterator, context transition hoặc filter modifier phức tạp, cần tái hiện đầy đủ logic.
- Nếu measure có nhiều nhánh IF/SWITCH, tập dòng có thể phụ thuộc nhánh được chọn.
- Nếu measure dùng nhiều bảng hoặc virtual table, không phải lúc nào cũng tồn tại một bảng fact duy nhất đại diện toàn bộ phép tính.
- RLS vẫn được áp dụng; CALCULATETABLE không bỏ qua bảo mật.
- Một rowset có dòng không có nghĩa mọi giá trị trên dòng đều đóng góp vào SUM/AVERAGE.
- TOPN chỉ trả mẫu, không đại diện toàn bộ rowset.
- Truy vấn trả quá nhiều cột hoặc dòng có thể tốn bộ nhớ và thời gian.

Khi measure tính doanh thu từ FactSales và chi phí từ FactCost, có thể cần kiểm tra hai rowset riêng thay vì cố gộp thành một tập dòng duy nhất.

## 16. Lỗi thường gặp khi dùng CALCULATETABLE

| Triệu chứng | Nguyên nhân | Cách xử lý |
|---|---|---|
| Query trả nhiều dòng hơn visual | Chưa tái tạo slicer, page filter hoặc report filter. | Lấy filter context từ visual và bổ sung vào query. |
| Rowset rỗng khi thêm một điều kiện | KEEPFILTERS giao với filter hiện tại và tạo tập rỗng. | Kiểm tra lựa chọn hiện tại và quyết định cần giao hay ghi đè. |
| Kết quả không thay đổi theo dimension | Relationship không active, sai khóa hoặc hướng lọc không phù hợp. | Kiểm tra model relationship và cardinality. |
| Tổng từ rowset khác measure | Thiếu filter argument, khác context hoặc measure có logic bổ sung. | Sao chép đầy đủ logic measure và filter context. |
| COUNTROWS lớn hơn số giao dịch | Fact có grain dòng hàng, một OrderID có nhiều dòng. | Phân biệt đếm dòng fact với đếm giao dịch DISTINCTCOUNT. |
| Mọi khách hàng nhận cùng số dòng khi dùng SUMX | Row context chưa được chuyển thành filter context. | Dùng CALCULATETABLE/CALCULATE đúng chỗ để thực hiện context transition. |
| Query debug quá chậm | Trả toàn bộ bảng và nhiều cột không cần thiết. | Dùng SELECTCOLUMNS, lọc sớm và TOPN để xem mẫu. |
| Rowset khác khi dùng ngày giao hàng | Query dùng active OrderDate thay vì inactive ShipDate. | Dùng USERELATIONSHIP đúng như measure. |
| Tổng vẫn sai dù rowset đúng | Vấn đề nằm ở biểu thức tổng hợp, đơn vị, grain hoặc định nghĩa KPI. | Kiểm tra phép tính trên rowset và định nghĩa measure. |
| Kết quả debug khác người dùng cuối | Khác RLS role hoặc quyền truy cập. | Chạy kiểm tra dưới đúng vai trò bảo mật. |

## 17. Bài tập độc lập: xác định các dòng tham gia doanh thu

Một doanh nghiệp có mô hình sao với DimDate, DimProduct, DimStore và FactSales. Các dimension lọc FactSales theo hướng Single.

Dữ liệu tháng 11 và tháng 12/2026:

| SalesLineID | OrderID | OrderDate | Category | Store | Status | NetSalesVND |
|---|---|---|---|---|---|---:|
| L001 | O001 | 2026-11-02 | Laptop | HN | PAID | 20.000.000 |
| L002 | O002 | 2026-11-05 | Laptop | HN | PAID | 12.000.000 |
| L003 | O003 | 2026-11-06 | Laptop | HN | CANCELLED | 10.000.000 |
| L004 | O004 | 2026-11-08 | Accessories | HN | PAID | 1.500.000 |
| L005 | O005 | 2026-12-01 | Laptop | HN | PAID | 11.000.000 |
| L006 | O006 | 2026-11-12 | Laptop | HN | PAID | 0 |

Measure cần kiểm tra chỉ tính dòng PAID có NetSalesVND lớn hơn 0. Người dùng chọn tháng 11/2026, nhóm Laptop và cửa hàng HN.

### 17.1. Yêu cầu

1. Viết measure Net Sales Paid Positive.
2. Viết CALCULATETABLE trả về SalesLineID, OrderID, OrderDate, Status và NetSalesVND.
3. Dùng EVALUATE để hiển thị rowset.
4. Xác định những dòng được giữ và những dòng bị loại.
5. Tính RowCount và TotalNetSalesVND từ rowset.
6. Giải thích tác động nếu thay KEEPFILTERS bằng filter argument thông thường khi slicer Category đang chọn Accessories.
7. Giải thích vì sao L006 bị loại dù Status là PAID.
8. Nêu cách kiểm tra nếu rowset có 2 dòng nhưng measure trả tổng khác 32.000.000 VND.

### 17.2. Đáp án tự đối chiếu

Measure:

~~~dax
Net Sales Paid Positive =
CALCULATE (
    SUM ( FactSales[NetSalesVND] ),
    KEEPFILTERS ( FactSales[Status] = "PAID" ),
    KEEPFILTERS ( FactSales[NetSalesVND] > 0 )
)
~~~

Query kiểm tra:

~~~dax
DEFINE
    VAR __Rows =
        CALCULATETABLE (
            SELECTCOLUMNS (
                FactSales,
                "SalesLineID", FactSales[SalesLineID],
                "OrderID", FactSales[OrderID],
                "OrderDate", FactSales[OrderDate],
                "Status", FactSales[Status],
                "NetSalesVND", FactSales[NetSalesVND]
            ),
            KEEPFILTERS ( DimDate[YearMonth] = "2026-11" ),
            KEEPFILTERS ( DimProduct[Category] = "Laptop" ),
            KEEPFILTERS ( DimStore[StoreCode] = "HN" ),
            KEEPFILTERS ( FactSales[Status] = "PAID" ),
            KEEPFILTERS ( FactSales[NetSalesVND] > 0 )
        )

EVALUATE
    __Rows

ORDER BY
    [OrderDate],
    [OrderID]
~~~

Dòng được giữ:

| SalesLineID | Lý do |
|---|---|
| L001 | Tháng 11, Laptop, HN, PAID, Amount dương. |
| L002 | Tháng 11, Laptop, HN, PAID, Amount dương. |

Dòng bị loại:

- L003: Status = CANCELLED.
- L004: Category = Accessories.
- L005: thuộc tháng 12.
- L006: NetSalesVND = 0, không thỏa điều kiện lớn hơn 0.

Kết quả:

~~~text
RowCount = 2
TotalNetSalesVND = 20.000.000 + 12.000.000
                 = 32.000.000 VND
~~~

Nếu slicer Category đang chọn Accessories, KEEPFILTERS giao Accessories với Laptop nên rowset rỗng. Nếu dùng filter argument thay thế trên cùng cột Category, điều kiện Laptop có thể ghi đè lựa chọn Accessories trong phạm vi biểu thức.

Nếu rowset có hai dòng nhưng measure khác 32.000.000, hãy kiểm tra measure có thêm điều kiện nào khác, filter context có cùng kỳ/cửa hàng/danh mục không, quan hệ có truyền bộ lọc đúng không và measure có đang tính trên một bảng hoặc grain khác không.

## 18. Checklist trước khi kết luận tập bản ghi

- [ ] Đã xác định measure scalar cần điều tra.
- [ ] Đã liệt kê toàn bộ filter context của visual.
- [ ] Đã xác định các relationship active và hướng lọc.
- [ ] Đã tạo CALCULATETABLE với cùng logic lọc cần kiểm tra.
- [ ] Đã dùng SELECTCOLUMNS để trả các trường truy vết cần thiết.
- [ ] Đã dùng EVALUATE để xem rowset trong DAX Query View hoặc DAX Studio.
- [ ] Đã quyết định rõ filter mới cần ghi đè hay giao với filter hiện tại.
- [ ] Đã dùng KEEPFILTERS khi cần giữ lựa chọn hiện có.
- [ ] Đã dùng FILTER/ALL/REMOVEFILTERS có chủ đích và ghi rõ phạm vi filter bị xóa.
- [ ] Đã sao chép USERELATIONSHIP/CROSSFILTER/TREATAS nếu measure sử dụng chúng.
- [ ] Đã kiểm tra context transition nếu CALCULATETABLE nằm trong row context.
- [ ] Đã phân biệt số dòng fact với số giao dịch duy nhất.
- [ ] Đã tính row count và tổng từ chính rowset cần kiểm tra.
- [ ] Đã đối chiếu rowset với measure trong cùng filter context.
- [ ] Đã kiểm tra BLANK và giá trị không đóng góp vào phép tổng hợp.
- [ ] Đã xác minh RLS bằng đúng vai trò người dùng.
- [ ] Đã giới hạn số dòng/cột trả về để tránh query debug quá lớn.
- [ ] Đã ghi lại điều kiện và kết quả kiểm tra trước khi sửa measure chính thức.

## 19. Tài liệu tham khảo kỹ thuật

Đối chiếu tài liệu Microsoft hiện hành khi viết và kiểm tra DAX:

1. [CALCULATETABLE function (DAX)](https://learn.microsoft.com/dax/calculatetable-function-dax) — cú pháp và cách đánh giá biểu thức bảng trong filter context.
2. [CALCULATE function (DAX)](https://learn.microsoft.com/dax/calculate-function-dax) — thay đổi filter context cho biểu thức scalar.
3. [Filter context in DAX](https://learn.microsoft.com/power-bi/transform-model/desktop-quickstart-learn-dax-basics) — khái niệm ngữ cảnh lọc và cách DAX đánh giá biểu thức.
4. [EVALUATE statement (DAX)](https://learn.microsoft.com/dax/evaluate-statement-dax) — trả về table expression trong DAX query.
5. [KEEPFILTERS function (DAX)](https://learn.microsoft.com/dax/keepfilters-function-dax) — giao filter mới với filter context hiện tại.
6. [FILTER function (DAX)](https://learn.microsoft.com/dax/filter-function-dax) — tạo bảng con theo biểu thức điều kiện.
7. [Context transition in DAX](https://learn.microsoft.com/dax/calculate-function-dax) — vai trò của CALCULATE/CALCULATETABLE khi chuyển row context thành filter context.

**Ghi nhớ:** CALCULATETABLE cho phép nhìn thấy table value sau khi áp dụng filter context. Để biết dòng nào thực sự tham gia một phép tính, hãy tái tạo đầy đủ logic measure và bộ lọc của visual, dùng EVALUATE để xem rowset, rồi đối chiếu số dòng và tổng giá trị với measure. Khi rowset, filter context và quan hệ đều được xác minh, việc tìm nguyên nhân sai lệch sẽ có căn cứ rõ ràng hơn.
