# So sánh ghi đè bộ lọc với lấy giao điều kiện bằng KEEPFILTERS

Một người dùng mở báo cáo doanh thu và chọn màu sản phẩm **Đỏ** trên slicer. Trên cùng trang, họ muốn xem thêm doanh thu của sản phẩm **Xanh** để so sánh. Nếu measure dùng CALCULATE với điều kiện màu Xanh, kết quả có thể bỏ qua lựa chọn Đỏ trên slicer. Đó có thể là hành vi đúng nếu mục tiêu là luôn xem doanh thu Xanh, nhưng lại sai nếu yêu cầu là chỉ tính những sản phẩm vừa thỏa lựa chọn hiện tại vừa có màu Xanh.

Trong chương **Ngữ cảnh tính toán DAX** của mô-đun **Business Intelligence (BI)**, bài học này so sánh hai cách truyền bộ lọc vào CALCULATE: **ghi đè bộ lọc đang có trên cùng cột** và **lấy giao điều kiện bằng KEEPFILTERS**. Người học sẽ theo dõi filter context từ slicer và Matrix, viết measure DAX, kiểm tra kết quả khi chọn một hoặc nhiều giá trị, và xác định trường hợp nào cần giữ hay thay thế bộ lọc hiện tại.

> **Nguyên tắc:** CALCULATE thay đổi filter context để tính lại biểu thức. Bộ lọc mới trên cùng cột mặc định thay thế bộ lọc đang có trên cột đó; KEEPFILTERS yêu cầu giao bộ lọc mới với bộ lọc hiện tại. Các bộ lọc trên cột khác vẫn tiếp tục có hiệu lực nếu không bị thay đổi.

## 1. Kết quả học tập

Sau bài này, người học có thể:

1. Giải thích vai trò của CALCULATE trong việc thay đổi filter context.
2. Nhận biết bộ lọc đến từ slicer, filter pane, hàng/cột của visual và quan hệ giữa các bảng.
3. Phân biệt hành vi ghi đè bộ lọc mặc định với phép giao do KEEPFILTERS tạo ra.
4. Viết measure dùng CALCULATE với điều kiện trên một cột dimension.
5. Dùng KEEPFILTERS cho một giá trị hoặc một tập giá trị.
6. Giải thích vì sao bộ lọc trên cột khác vẫn được giữ.
7. Đọc kết quả trong Table/Matrix và hiểu vì sao Grand Total được tính lại.
8. Chọn đúng hành vi theo yêu cầu phân tích và kiểm tra các trường hợp không có giao.

## 2. Tình huống và mô hình dữ liệu

Một nhà bán lẻ muốn theo dõi doanh thu theo màu và loại sản phẩm. Người xem có thể lọc báo cáo theo màu, loại sản phẩm, tháng hoặc khu vực. Nhóm BI cần hai measure riêng:

- **Doanh thu sản phẩm Xanh:** luôn tính doanh thu của sản phẩm màu Xanh trong các bộ lọc khác đang áp dụng.
- **Doanh thu Xanh trong lựa chọn hiện tại:** chỉ tính doanh thu Xanh nếu màu Xanh nằm trong lựa chọn hiện tại của người dùng.

Hai yêu cầu nghe gần giống nhau nhưng khác cách xử lý filter context.

### 2.1. Bảng sản phẩm

DimProduct có một dòng cho mỗi sản phẩm:

| ProductKey | ProductName | Color | Category |
|---|---|---|---|
| P01 | Laptop Air | Blue | Computing |
| P02 | Phone Mini | Blue | Mobile |
| P03 | Laptop Pro | Red | Computing |
| P04 | Phone Max | Red | Mobile |

### 2.2. Bảng doanh số

FactSales có một dòng cho mỗi dòng bán hàng:

| SalesLineKey | ProductKey | NetSalesVND |
|---|---|---:|
| L001 | P01 | 300.000 |
| L002 | P02 | 200.000 |
| L003 | P03 | 100.000 |
| L004 | P04 | 400.000 |
| **Tổng** | | **1.000.000** |

DimProduct[ProductKey] có quan hệ một–nhiều tới FactSales[ProductKey]. Bộ lọc trên DimProduct truyền tới FactSales qua quan hệ này.

~~~mermaid
flowchart LR
    P["DimProduct<br/>một dòng / sản phẩm"] -->|"1 : *"| F["FactSales<br/>một dòng / dòng bán hàng"]
~~~

### 2.3. Tổng doanh thu theo màu và loại

| Color | Category | Doanh thu |
|---|---|---:|
| Blue | Computing | 300.000 |
| Blue | Mobile | 200.000 |
| Red | Computing | 100.000 |
| Red | Mobile | 400.000 |
| **Tổng Blue** | | **500.000** |
| **Tổng Red** | | **500.000** |

Doanh thu Computing là 400.000 VND; doanh thu Mobile là 600.000 VND. Các con số này sẽ được dùng để kiểm tra hai cách viết measure.

## 3. Hiểu filter context trước khi dùng CALCULATE

Filter context là tập điều kiện đang giới hạn những dòng dữ liệu được measure nhìn thấy khi được tính. Filter context có thể đến từ:

- Slicer, ví dụ Color = Red.
- Filter ở cấp visual, trang hoặc toàn báo cáo.
- Hàng và cột trong Table hoặc Matrix.
- Bộ lọc truyền từ dimension sang fact qua quan hệ mô hình.
- Các biểu thức lọc được thêm vào trong DAX bằng CALCULATE.

Ví dụ, người dùng chọn Color = Red và Category = Computing. Bộ lọc này giới hạn DimProduct còn sản phẩm P03. Doanh thu nền chỉ còn 100.000 VND.

### 3.1. Measure nền

Tạo measure:

~~~dax
Sales Amount =
SUM ( FactSales[NetSalesVND] )
~~~

Measure này không tự chọn màu hoặc loại sản phẩm. Nó cộng doanh thu trong filter context hiện tại. Khi người dùng chọn Red và Computing, kết quả là 100.000 VND; khi bỏ bộ lọc màu, kết quả Computing là 400.000 VND.

### 3.2. Cú pháp CALCULATE

~~~dax
CALCULATE (
    <expression>,
    <filter1>,
    <filter2>,
    ...
)
~~~

- Expression là biểu thức cần tính lại, thường là một measure.
- Các filter argument thay đổi filter context dùng để tính expression.
- Bộ lọc có thể là điều kiện Boolean trên cột, biểu thức bảng hoặc modifier như REMOVEFILTERS.

Trong bài này, ta dùng điều kiện Boolean trên cột DimProduct[Color] để làm rõ hành vi ghi đè và giao bộ lọc.

## 4. CALCULATE mặc định ghi đè bộ lọc trên cùng cột

Tạo measure:

~~~dax
Sales Blue (Overwrite) =
CALCULATE (
    [Sales Amount],
    DimProduct[Color] = "Blue"
)
~~~

Khi tính measure này, CALCULATE áp dụng điều kiện Color = Blue. Nếu filter context trước đó đã có bộ lọc trên chính DimProduct[Color], bộ lọc mới thay thế bộ lọc cũ trên cột Color.

Điều này **không có nghĩa CALCULATE xóa mọi bộ lọc của báo cáo**:

- Bộ lọc Color hiện tại bị thay bằng Blue.
- Bộ lọc Category vẫn còn.
- Bộ lọc ngày, khu vực hoặc các dimension khác vẫn còn nếu không bị measure thay đổi.

### 4.1. Ví dụ người dùng chọn Red và Computing

Filter context ban đầu:

- DimProduct[Color] = Red.
- DimProduct[Category] = Computing.

Measure Sales Amount chỉ nhìn thấy P03 và trả 100.000 VND.

Measure Sales Blue (Overwrite) thay bộ lọc Color = Red bằng Color = Blue. Bộ lọc Category = Computing vẫn còn, nên chỉ nhìn thấy P01 và trả 300.000 VND.

Đây là kết quả đúng nếu yêu cầu là **luôn hiển thị doanh thu Xanh trong loại sản phẩm đang chọn**, bất kể người dùng đang chọn màu nào trên slicer.

### 4.2. Bộ lọc trên cột khác vẫn được giữ

| Bộ lọc ban đầu | Sales Amount | Sales Blue (Overwrite) |
|---|---:|---:|
| Color = Red | 500.000 | 500.000 |
| Color = Red, Category = Computing | 100.000 | 300.000 |
| Color = Red, Category = Mobile | 400.000 | 200.000 |
| Category = Computing, không lọc Color | 400.000 | 300.000 |

Measure ghi đè Color, nhưng không xóa Category. Đây là điểm quan trọng khi giải thích vì sao kết quả vẫn thay đổi theo các slicer khác.

## 5. Dùng KEEPFILTERS để lấy giao điều kiện

Nếu yêu cầu là chỉ tính sản phẩm Xanh **trong phạm vi màu mà người dùng đang chọn**, dùng KEEPFILTERS:

~~~dax
Sales Blue (Intersect) =
CALCULATE (
    [Sales Amount],
    KEEPFILTERS (
        DimProduct[Color] = "Blue"
    )
)
~~~

KEEPFILTERS thay đổi cách áp dụng filter argument: bộ lọc Blue được giao với bộ lọc hiện có trên cùng cột thay vì thay thế nó.

### 5.1. Ví dụ người dùng chọn Red và Computing

Filter context ban đầu:

- Color = Red.
- Category = Computing.

Điều kiện mới yêu cầu Color = Blue. Không có sản phẩm nào vừa Red vừa Blue, nên giao tập rỗng và measure trả BLANK.

Đây là kết quả đúng nếu yêu cầu là **chỉ tính Blue khi Blue thuộc lựa chọn hiện tại của người dùng**. Nếu người dùng chỉ chọn Red, measure không tự bỏ qua lựa chọn đó.

### 5.2. So sánh hai measure

| Bộ lọc hiện tại | Sales Amount | Sales Blue (Overwrite) | Sales Blue (Intersect) |
|---|---:|---:|---:|
| Không lọc Color | 1.000.000 | 500.000 | 500.000 |
| Color = Blue | 500.000 | 500.000 | 500.000 |
| Color = Red | 500.000 | 500.000 | BLANK |
| Color = Red và Blue | 1.000.000 | 500.000 | 500.000 |
| Color = Red, Category = Computing | 100.000 | 300.000 | BLANK |
| Color = Red, Category = Mobile | 400.000 | 200.000 | BLANK |

Khi không có bộ lọc Color, cả hai measure đều tính Blue. Khi chọn riêng Red, hai measure khác nhau: Overwrite vẫn trả Blue; Intersect trả BLANK vì không có giao giữa Red và Blue.

## 6. Hiểu phép giao khi slicer chọn nhiều giá trị

Slicer có thể cho phép chọn nhiều màu. KEEPFILTERS làm việc với tập giá trị được chọn, không chỉ một giá trị đơn.

Tạo measure:

~~~dax
Sales Blue or Black (Overwrite) =
CALCULATE (
    [Sales Amount],
    DimProduct[Color] IN { "Blue", "Black" }
)
~~~

~~~dax
Sales Blue or Black (Intersect) =
CALCULATE (
    [Sales Amount],
    KEEPFILTERS (
        DimProduct[Color] IN { "Blue", "Black" }
    )
)
~~~

Giả sử bảng sản phẩm có Blue, Black và Red:

| Lựa chọn trên slicer | Overwrite | Intersect |
|---|---|---|
| Chỉ Red | Tính Blue + Black | BLANK |
| Red và Blue | Tính Blue + Black | Chỉ Blue |
| Blue và Black | Tính Blue + Black | Blue + Black |
| Không lọc Color | Tính Blue + Black | Tính Blue + Black |

Phép giao giữ lại các giá trị đồng thời nằm trong lựa chọn của người dùng và trong tập giá trị do measure yêu cầu.

## 7. Ghi đè hay giao khi có nhiều điều kiện?

Một CALCULATE có thể nhận nhiều filter argument. Mỗi điều kiện cần được xem xét trên cột mà nó tác động.

### 7.1. Ghi đè trên hai cột

~~~dax
Blue Computing Sales (Overwrite) =
CALCULATE (
    [Sales Amount],
    DimProduct[Color] = "Blue",
    DimProduct[Category] = "Computing"
)
~~~

Measure này áp dụng Color = Blue và Category = Computing. Bộ lọc hiện có trên cả hai cột đó bị thay thế bằng điều kiện mới; bộ lọc trên các cột khác vẫn có hiệu lực.

### 7.2. Giao trên hai cột

~~~dax
Blue Computing Sales (Intersect) =
CALCULATE (
    [Sales Amount],
    KEEPFILTERS (
        DimProduct[Color] = "Blue"
    ),
    KEEPFILTERS (
        DimProduct[Category] = "Computing"
    )
)
~~~

Measure này yêu cầu kết quả đồng thời thỏa lựa chọn Color hiện tại, điều kiện Blue, lựa chọn Category hiện tại và điều kiện Computing.

Ví dụ:

- Nếu slicer chọn Color = Red, Category = Computing, measure Intersect trả BLANK.
- Nếu slicer chọn Color = Blue, Category = Mobile, measure Intersect trả BLANK.
- Nếu slicer chọn Color = Red, Blue và Category = Computing, measure Intersect trả 300.000 VND.

### 7.3. Chỉ giữ giao ở cột cần thiết

Có thể chỉ dùng KEEPFILTERS cho Color nhưng để Category ghi đè, hoặc ngược lại. Cách viết phải thể hiện đúng yêu cầu:

~~~dax
Blue Sales Within Current Category =
CALCULATE (
    [Sales Amount],
    KEEPFILTERS (
        DimProduct[Color] = "Blue"
    )
)
~~~

Measure này giữ giao trên Color; mọi bộ lọc Category hiện tại vẫn được giữ tự nhiên vì measure không thêm điều kiện mới lên Category.

Nếu muốn cố định Category = Computing bất kể lựa chọn Category hiện tại, có thể thêm điều kiện Category mà không bọc KEEPFILTERS. Khi đó Category bị ghi đè trong khi Color vẫn lấy giao. Hãy tránh thêm filter argument rộng hơn mức cần thiết.

## 8. Quan sát hành vi trong Matrix

Tạo Matrix trong Power BI:

- Rows: DimProduct[Color].
- Values: [Sales Amount].
- Values: [Sales Blue (Overwrite)].
- Values: [Sales Blue (Intersect)].

Kết quả với bộ dữ liệu mẫu:

| Color trên hàng Matrix | Sales Amount | Sales Blue (Overwrite) | Sales Blue (Intersect) |
|---|---:|---:|---:|
| Blue | 500.000 | 500.000 | 500.000 |
| Red | 500.000 | 500.000 | BLANK |
| **Grand Total** | **1.000.000** | **500.000** | **500.000** |

Ở hàng Red, measure Overwrite thay bộ lọc hàng Color = Red bằng Blue nên vẫn hiển thị 500.000 VND. Measure Intersect giữ giao Red với Blue nên không có dòng nào phù hợp.

### 8.1. Vì sao Grand Total không phải tổng các hàng?

Grand Total của measure được tính lại trong filter context tổng, nơi không có một hàng Color cụ thể đang áp dụng. Do đó cả hai measure chỉ tính Blue một lần, bằng 500.000 VND.

Không cộng thủ công các giá trị hàng của measure Overwrite: 500.000 + 500.000 = 1.000.000 không phải tổng doanh thu Blue. Đây là measure không cộng tính theo hàng Matrix vì mỗi hàng đã thay bộ lọc màu bằng cùng một điều kiện Blue.

### 8.2. Thử với slicer màu

Thêm slicer DimProduct[Color] và lần lượt:

1. Chọn Red: Overwrite vẫn có doanh thu Blue; Intersect trống.
2. Chọn Blue: cả hai measure có cùng doanh thu Blue.
3. Chọn Red và Blue: cả hai measure có doanh thu Blue.
4. Bỏ chọn màu: cả hai measure có doanh thu Blue.

Nếu kết quả không giống bảng kỳ vọng, kiểm tra cột dùng trong slicer có đúng là DimProduct[Color] không, quan hệ DimProduct–FactSales có hoạt động không và visual có thêm filter nào khác không.

## 9. Phân biệt KEEPFILTERS với REMOVEFILTERS và ALL

Các hàm này đều có thể xuất hiện trong CALCULATE nhưng mục tiêu khác nhau.

| Công cụ | Tác dụng khái quát | Ví dụ mục đích |
|---|---|---|
| Điều kiện lọc trực tiếp | Mặc định thay bộ lọc hiện có trên cùng cột | Luôn tính doanh thu Blue. |
| KEEPFILTERS | Giao điều kiện mới với bộ lọc hiện có trên các cột liên quan | Chỉ tính Blue trong lựa chọn hiện tại. |
| REMOVEFILTERS | Xóa bộ lọc trên cột hoặc bảng được chỉ định | Tính doanh thu không phụ thuộc lựa chọn Color. |
| ALL | Có thể trả bảng hoặc loại bỏ bộ lọc tùy cách dùng | Tạo tập giá trị không bị lọc hoặc tính tỷ trọng trên toàn bộ tập. |

Ví dụ xóa riêng bộ lọc Color:

~~~dax
Sales All Colors =
CALCULATE (
    [Sales Amount],
    REMOVEFILTERS ( DimProduct[Color] )
)
~~~

Measure này bỏ bộ lọc Color nhưng vẫn giữ Category và các bộ lọc khác. Nó khác với Sales Blue (Overwrite): measure Blue áp một màu cụ thể, còn Sales All Colors không giới hạn màu.

Không dùng REMOVEFILTERS(DimProduct) nếu chỉ muốn bỏ Color, vì xóa bộ lọc cả bảng DimProduct có thể loại bỏ cả Category và các thuộc tính sản phẩm khác.

## 10. Lưu ý khi dùng filter argument dạng bảng

Các ví dụ chính dùng Boolean filter trên một cột, ví dụ DimProduct[Color] = "Blue". Đây thường là cách viết ngắn, dễ đọc và phù hợp khi điều kiện chỉ liên quan một cột.

Khi cần logic phức tạp, có thể dùng FILTER:

~~~dax
Blue Sales (Table Filter Example) =
CALCULATE (
    [Sales Amount],
    KEEPFILTERS (
        FILTER (
            DimProduct,
            DimProduct[Color] = "Blue"
        )
    )
)
~~~

FILTER trả một bảng gồm các dòng sản phẩm màu Blue; KEEPFILTERS yêu cầu áp dụng tập dòng này theo phép giao với ngữ cảnh hiện tại. Với filter table expression, phạm vi cột và hành vi của expanded table có thể phức tạp hơn điều kiện Boolean trên một cột. Hãy kiểm tra rõ cột nào bị ảnh hưởng và dùng biểu thức hẹp nhất đáp ứng yêu cầu.

Tránh dùng FILTER trên toàn bảng dimension chỉ để viết một điều kiện đơn giản nếu có thể dùng điều kiện Boolean trực tiếp. Cách viết hẹp thường dễ bảo trì hơn và có thể giúp bộ máy DAX tối ưu tốt hơn.

## 11. Lỗi thường gặp

| Lỗi | Hậu quả | Cách xử lý |
|---|---|---|
| Nghĩ CALCULATE luôn giữ slicer cùng cột | Measure có thể bỏ qua lựa chọn của người dùng. | Nhớ rằng điều kiện mới mặc định ghi đè bộ lọc cùng cột. |
| Nghĩ CALCULATE xóa toàn bộ filter context | Bộ lọc Category, Date hoặc Region bị hiểu sai. | Chỉ cột/bảng bị tác động mới thay đổi; các bộ lọc khác tiếp tục có hiệu lực. |
| Dùng điều kiện trực tiếp khi cần phép giao | Lựa chọn hiện tại bị thay thế. | Bọc filter argument bằng KEEPFILTERS. |
| Dùng KEEPFILTERS khi muốn luôn xem một giá trị chuẩn | Kết quả có thể BLANK khi slicer chọn giá trị khác. | Dùng điều kiện ghi đè trực tiếp. |
| Bọc KEEPFILTERS quanh measure thay vì filter argument | Sai cú pháp hoặc sai mục tiêu. | Đặt KEEPFILTERS bên trong danh sách filter argument của CALCULATE. |
| Bỏ qua filter trên cột khác | Kết quả bị hiểu nhầm là không chịu ảnh hưởng slicer. | Kiểm tra Category, Date và các dimension khác. |
| Cộng các hàng của measure ghi đè trong Matrix | Tổng tự tính có thể khác tổng cộng tay các hàng. | Đọc Grand Total theo filter context tổng. |
| Dùng REMOVEFILTERS cả bảng khi chỉ muốn bỏ một cột | Xóa nhiều lựa chọn người dùng hơn dự kiến. | Chỉ định đúng cột trong REMOVEFILTERS. |
| Dùng FILTER trên toàn bảng cho điều kiện đơn giản | Biểu thức rộng và khó kiểm soát phạm vi lọc. | Ưu tiên Boolean filter trên cột khi phù hợp. |
| Không kiểm tra slicer chọn nhiều giá trị | Hiểu sai phép giao của tập giá trị. | Thử chọn đơn, đa lựa chọn và bỏ chọn. |

## 12. Bài thực hành có đáp án

Một báo cáo bán lẻ có dữ liệu:

| ProductKey | Color | Category | NetSalesVND |
|---|---|---|---:|
| P01 | Blue | Computing | 300.000 |
| P02 | Blue | Mobile | 200.000 |
| P03 | Red | Computing | 100.000 |
| P04 | Red | Mobile | 400.000 |

Measure nền:

~~~dax
Sales Amount =
SUM ( FactSales[NetSalesVND] )
~~~

Người dùng chọn Color = Red và Category = Computing trên slicer. Nhóm BI cần hai measure: một measure luôn tính Blue trong Category hiện tại; measure còn lại chỉ tính Blue nếu Blue nằm trong lựa chọn Color hiện tại.

### Yêu cầu

1. Viết measure Sales Blue (Overwrite).
2. Viết measure Sales Blue (Intersect).
3. Tính Sales Amount trong ngữ cảnh Red + Computing.
4. Tính kết quả của hai measure Blue trong cùng ngữ cảnh.
5. Nếu người dùng chọn Red + Blue và Category = Mobile, hai measure Blue trả về bao nhiêu?
6. Giải thích vì sao filter Category vẫn tác động đến measure ghi đè Color.
7. Nếu dùng REMOVEFILTERS(DimProduct[Color]), measure có còn bị giới hạn bởi Category không?
8. Trong Matrix có Color ở Rows, vì sao Sales Blue (Overwrite) có thể lặp cùng giá trị ở hàng Blue và Red nhưng Grand Total chỉ bằng doanh thu Blue một lần?

### Đáp án tự đối chiếu

**1. Ghi đè:**

~~~dax
Sales Blue (Overwrite) =
CALCULATE (
    [Sales Amount],
    DimProduct[Color] = "Blue"
)
~~~

**2. Lấy giao:**

~~~dax
Sales Blue (Intersect) =
CALCULATE (
    [Sales Amount],
    KEEPFILTERS (
        DimProduct[Color] = "Blue"
    )
)
~~~

**3. Red + Computing:** Chỉ P03 phù hợp; doanh thu là **100.000 VND**.

**4. Hai measure Blue:**

- Overwrite: thay Red bằng Blue, giữ Computing; chỉ P01 còn lại, kết quả **300.000 VND**.
- Intersect: Red giao Blue là tập rỗng; kết quả **BLANK**.

**5. Red + Blue và Mobile:** Overwrite thay lựa chọn màu bằng Blue nhưng giữ Mobile, nên P02 cho **200.000 VND**. Intersect lấy giao {Red, Blue} với {Blue}, vẫn còn Blue; kết quả cũng **200.000 VND**.

**6. Category vẫn có hiệu lực:** Filter argument chỉ thay đổi DimProduct[Color]. Không có filter argument nào thay đổi DimProduct[Category], nên Computing vẫn giới hạn tập sản phẩm.

**7. REMOVEFILTERS(Color):** Có. Nó xóa riêng bộ lọc Color, còn Category = Computing vẫn được giữ.

**8. Matrix:** Mỗi hàng Color tạo filter context riêng. Measure Overwrite thay màu của hàng bằng Blue, vì vậy cả hàng Red và Blue đều tính doanh thu Blue. Grand Total được tính lại khi không có filter Color từ hàng Matrix, nên doanh thu Blue chỉ được tính một lần.

## 13. Checklist chọn đúng cách áp dụng bộ lọc

- [ ] Đã xác định yêu cầu là thay thế lựa chọn hiện tại hay giao với lựa chọn hiện tại.
- [ ] Đã xác định đúng cột dimension mà slicer/visual đang lọc.
- [ ] Measure nền được kiểm tra độc lập trước khi thêm CALCULATE.
- [ ] Điều kiện Boolean trực tiếp được dùng khi muốn ghi đè bộ lọc cùng cột.
- [ ] KEEPFILTERS được dùng khi cần giao bộ lọc mới với bộ lọc hiện có.
- [ ] Bộ lọc trên các cột khác được kiểm tra riêng.
- [ ] Đã thử trường hợp chọn một giá trị, nhiều giá trị và không chọn.
- [ ] Đã kiểm tra giao rỗng và cách hiển thị BLANK hoặc 0.
- [ ] Đã kiểm tra Matrix ở từng hàng và Grand Total.
- [ ] REMOVEFILTERS chỉ được áp dụng trên cột/bảng thực sự cần bỏ lọc.
- [ ] Filter table expression được giới hạn đúng phạm vi.
- [ ] Measure có tên thể hiện rõ ý nghĩa ghi đè hoặc lấy giao.
- [ ] Kết quả được đối soát bằng dữ liệu mẫu và yêu cầu nghiệp vụ.

**Kết luận:** CALCULATE với điều kiện lọc trực tiếp trên một cột thường thay thế bộ lọc hiện tại trên chính cột đó, trong khi vẫn giữ các bộ lọc khác. KEEPFILTERS biến thao tác này thành phép giao, phù hợp khi measure phải tôn trọng lựa chọn hiện tại của người dùng. Hãy đặt tên measure theo ý nghĩa nghiệp vụ, thử các lựa chọn slicer và đọc Grand Total theo filter context thực tế để tránh diễn giải sai kết quả.
