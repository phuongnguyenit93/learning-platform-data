# Xếp hạng sản phẩm bằng RANKX và giải thích đồng hạng ở ngưỡng Top N

Cuối tháng, quản lý kinh doanh muốn xem 3 sản phẩm có doanh thu cao nhất trong từng danh mục. Có một tình huống dễ gây tranh luận: sản phẩm đứng thứ ba và thứ tư có doanh thu bằng nhau. Báo cáo nên hiển thị đúng 3 sản phẩm, hay hiển thị cả 4 vì hai sản phẩm cùng hạng? Nếu chỉ viết một measure xếp hạng mà không xác định cách xử lý đồng hạng, người dùng có thể hiểu Top 3 theo những cách khác nhau.

Trong chương **Mẫu tính DAX** của mô-đun **Business Intelligence (BI)**, bài học này hướng dẫn dùng RANKX để xếp hạng sản phẩm theo doanh thu, phân biệt hai kiểu đồng hạng SKIP và DENSE, và quyết định cách xử lý khi đồng hạng nằm đúng ngưỡng Top N. Người học sẽ xây measure xếp hạng theo filter context, giữ lựa chọn slicer bằng ALLSELECTED, kiểm tra Grand Total, và tạo một cách chọn đúng N sản phẩm khi doanh nghiệp yêu cầu số lượng cố định.

> **Nguyên tắc:** “Top N” phải được định nghĩa rõ: Top N vị trí có tính đồng hạng, Top N mức doanh thu khác nhau, hay đúng N sản phẩm theo một quy tắc phá hòa. RANKX cung cấp thứ hạng; chính sách hiển thị sản phẩm ở biên Top N là quyết định nghiệp vụ.

## 1. Kết quả học tập

Sau bài này, người học có thể:

1. Giải thích vai trò của RANKX và cách hàm đánh giá biểu thức trên một tập ứng viên.
2. Xây measure doanh thu và measure xếp hạng động theo filter context.
3. Phân biệt thứ hạng đồng hạng kiểu SKIP và DENSE.
4. Giải thích vì sao số sản phẩm trong Top N có thể lớn hơn N.
5. Phân biệt Top N vị trí với Top N mức giá trị phân biệt.
6. Dùng ALLSELECTED để xếp hạng trong tập sản phẩm người dùng đang chọn.
7. Quyết định có loại sản phẩm không có doanh thu khỏi tập xếp hạng hay không.
8. Chọn đúng N sản phẩm bằng khóa phụ duy nhất khi cần kết quả có số lượng cố định.
9. Kiểm tra thứ hạng tại biên, khi đồng hạng và ở Grand Total.

## 2. Tình huống và dữ liệu thực hành

Một nhà bán lẻ muốn xếp hạng sản phẩm theo doanh thu thuần trong tháng đang chọn. Mỗi sản phẩm có một mã duy nhất; một sản phẩm có thể xuất hiện trong nhiều dòng bán hàng.

### 2.1. Bảng sản phẩm

DimProduct có một dòng cho mỗi sản phẩm:

| ProductKey | ProductLabel | Category |
|---|---|---|
| P01 | Laptop Air (P01) | Computing |
| P02 | Phone Mini (P02) | Mobile |
| P03 | Laptop Pro (P03) | Computing |
| P04 | Phone Max (P04) | Mobile |
| P05 | Tablet Go (P05) | Mobile |

ProductLabel chứa mã để tên hiển thị là duy nhất. Nếu dùng ProductName không duy nhất làm trục visual, hai sản phẩm cùng tên có thể bị gộp vào một nhóm; nên dùng ProductKey hoặc nhãn duy nhất.

### 2.2. Bảng bán hàng

FactSales có một dòng cho mỗi dòng giao dịch:

| SalesLineKey | ProductKey | NetSalesVND |
|---|---|---:|
| L001 | P01 | 100.000.000 |
| L002 | P02 | 90.000.000 |
| L003 | P03 | 90.000.000 |
| L004 | P04 | 80.000.000 |
| L005 | P05 | 70.000.000 |
| **Tổng** | | **430.000.000** |

DimProduct[ProductKey] có quan hệ một–nhiều tới FactSales[ProductKey]. Bộ lọc sản phẩm truyền từ dimension tới fact.

~~~mermaid
flowchart LR
    Product["DimProduct<br/>một dòng / sản phẩm"] -->|"1 : *"| Sales["FactSales<br/>một dòng / dòng bán hàng"]
~~~

### 2.3. Doanh thu đã sắp xếp

| Sản phẩm | Doanh thu | Vị trí theo doanh thu |
|---|---:|---:|
| Laptop Air (P01) | 100.000.000 | 1 |
| Phone Mini (P02) | 90.000.000 | 2 |
| Laptop Pro (P03) | 90.000.000 | 2 |
| Phone Max (P04) | 80.000.000 | 4 |
| Tablet Go (P05) | 70.000.000 | 5 |

P02 và P03 cùng doanh thu 90.000.000 VND. Vì vậy có một nhóm đồng hạng ở vị trí thứ hai. Nếu lấy Top 2 và giữ tất cả sản phẩm đồng hạng, kết quả có ba sản phẩm.

## 3. Tạo measure doanh thu nền

Trước tiên tạo measure:

~~~dax
Sales Amount =
SUM ( FactSales[NetSalesVND] )
~~~

Measure cộng doanh thu trong filter context hiện tại. Khi đặt ProductLabel vào hàng của Table hoặc Matrix, mỗi hàng lọc tới một sản phẩm và measure trả doanh thu của sản phẩm đó.

Nếu báo cáo có slicer theo tháng, vùng hoặc kênh bán, các bộ lọc đó cũng ảnh hưởng đến Sales Amount qua quan hệ mô hình. Measure xếp hạng sẽ dùng cùng measure này để xếp hạng theo đúng phạm vi người dùng đang phân tích.

## 4. Cú pháp và cách hoạt động của RANKX

RANKX đánh giá một biểu thức cho từng dòng trong một bảng ứng viên, rồi xác định thứ hạng của giá trị hiện tại trong tập kết quả đó.

### 4.1. Cú pháp

~~~dax
RANKX (
    <table>,
    <expression>,
    [<value>],
    [<order>],
    [<ties>]
)
~~~

| Tham số | Ý nghĩa |
|---|---|
| **table** | Bảng chứa các đối tượng cần xếp hạng, ví dụ tập sản phẩm đang được chọn. |
| **expression** | Biểu thức được tính cho từng dòng trong bảng ứng viên, thường là measure doanh thu. |
| **value** | Giá trị cần tìm thứ hạng; nếu bỏ qua, RANKX dùng expression trong ngữ cảnh hiện tại. |
| **order** | DESC xếp giá trị lớn nhất ở hạng 1; ASC xếp giá trị nhỏ nhất ở hạng 1. |
| **ties** | SKIP hoặc DENSE, quyết định cách đánh số thứ hạng sau khi đồng hạng. |

Trong bài này, doanh thu cao hơn có thứ hạng tốt hơn nên dùng DESC.

### 4.2. Vì sao cần một bảng ứng viên?

RANKX cần biết phải so sánh sản phẩm hiện tại với những sản phẩm nào. Có thể xếp hạng:

- Tất cả sản phẩm trong mô hình.
- Tất cả sản phẩm còn lại sau bộ lọc slicer.
- Sản phẩm trong danh mục hiện tại.
- Sản phẩm thuộc một nhóm kinh doanh cụ thể.

Tập ứng viên quyết định phạm vi xếp hạng. Chọn sai tập ứng viên có thể khiến hạng thay đổi ngoài mong muốn khi người dùng chọn slicer hoặc xem một danh mục.

## 5. Xếp hạng động với ALLSELECTED

Trong báo cáo tương tác, người dùng thường muốn xếp hạng trong phạm vi sản phẩm đang chọn. ALLSELECTED thường phù hợp vì nó bỏ ngữ cảnh hàng/cột hiện tại của visual trên cột được chỉ định, đồng thời giữ các lựa chọn bên ngoài như slicer và filter pane.

### 5.1. Measure xếp hạng DENSE

~~~dax
Product Sales Rank =
VAR CurrentSales =
    [Sales Amount]
VAR CandidateProducts =
    FILTER (
        CALCULATETABLE (
            VALUES ( DimProduct[ProductLabel] ),
            ALLSELECTED ( DimProduct[ProductLabel] )
        ),
        NOT ISBLANK (
            CALCULATE ( [Sales Amount] )
        )
    )
RETURN
    IF (
        NOT ISINSCOPE ( DimProduct[ProductLabel] )
            || ISBLANK ( CurrentSales ),
        BLANK (),
        RANKX (
            CandidateProducts,
            CALCULATE ( [Sales Amount] ),
            CurrentSales,
            DESC,
            DENSE
        )
    )
~~~

Đặt measure vào Table có DimProduct[ProductLabel] và Sales Amount.

Giải thích từng phần:

1. CurrentSales lưu doanh thu của sản phẩm trong hàng hiện tại.
2. ALLSELECTED(DimProduct[ProductLabel]) tạo tập sản phẩm theo lựa chọn bên ngoài visual, bỏ giới hạn ProductLabel của hàng hiện tại.
3. CALCULATETABLE lấy danh sách ProductLabel trong tập đó.
4. FILTER loại sản phẩm có doanh thu BLANK khỏi tập ứng viên; sản phẩm doanh thu bằng 0 vẫn được giữ.
5. RANKX tính doanh thu cho từng ứng viên và so sánh với CurrentSales.
6. ISINSCOPE để Grand Total không hiển thị một thứ hạng sản phẩm không có ý nghĩa.

Measure dùng ProductLabel làm trục và làm cột được mở rộng bởi ALLSELECTED. Nếu visual dùng ProductKey làm trục, hãy thay ProductLabel bằng ProductKey nhất quán trong ISINSCOPE, VALUES và ALLSELECTED.

### 5.2. ALLSELECTED khác ALL

| Hàm | Ý nghĩa trong bài toán xếp hạng |
|---|---|
| ALLSELECTED(DimProduct[ProductLabel]) | Xếp hạng trong tập sản phẩm còn lại sau các lựa chọn bên ngoài visual, bỏ giới hạn của hàng ProductLabel hiện tại. |
| ALL(DimProduct[ProductLabel]) | Xếp hạng trên toàn bộ ProductLabel, bỏ cả bộ lọc trên cột này từ slicer/filter. |
| REMOVEFILTERS(DimProduct[ProductLabel]) | Xóa bộ lọc ProductLabel; thường dùng khi muốn measure không chịu giới hạn của cột này. |

Ví dụ, người dùng chọn chỉ Computing trong slicer Category:

- ALLSELECTED(ProductLabel) vẫn chỉ xếp hạng các sản phẩm Computing.
- Bộ lọc Category vẫn còn vì measure chỉ mở rộng ProductLabel.
- Nếu người dùng chọn một vài sản phẩm cụ thể trên slicer ProductLabel, ALLSELECTED giữ tập lựa chọn đó làm phạm vi xếp hạng.

Nếu mục tiêu là xếp hạng mọi sản phẩm bất kể lựa chọn ProductLabel, dùng ALL có thể phù hợp hơn. Cần nói rõ phạm vi trong tên measure hoặc chú thích visual.

### 5.3. Xếp hạng trong từng danh mục

Nếu Matrix có Category ở cấp trên và ProductLabel ở cấp dưới, measure trên chỉ bỏ bộ lọc ProductLabel. Bộ lọc Category của hàng cha vẫn còn, do đó các sản phẩm được xếp hạng trong danh mục hiện tại.

Ví dụ:

- Trong Computing, Laptop Air được xếp hạng so với Laptop Pro.
- Trong Mobile, Phone Mini, Phone Max và Tablet Go được xếp hạng với nhau.

Đây là cách xếp hạng theo ngữ cảnh danh mục. Nếu cần xếp hạng toàn bộ sản phẩm xuyên danh mục, phải thay đổi tập ứng viên để loại cả bộ lọc Category theo quy tắc mong muốn.

## 6. Hai cách xử lý đồng hạng của RANKX

Tham số cuối ties quyết định cách đánh số sau khi nhiều sản phẩm có cùng giá trị.

### 6.1. SKIP — thứ hạng có khoảng trống

Với doanh thu:

| Sản phẩm | Doanh thu | Rank SKIP |
|---|---:|---:|
| P01 | 100.000.000 | 1 |
| P02 | 90.000.000 | 2 |
| P03 | 90.000.000 | 2 |
| P04 | 80.000.000 | 4 |
| P05 | 70.000.000 | 5 |

P02 và P03 đồng hạng 2. Vì có hai sản phẩm đứng ở hạng 2, hạng kế tiếp là 4; hạng 3 bị bỏ qua.

Đây là cách xếp hạng thường gặp trong bảng thành tích: hai người cùng vị trí thứ hai thì vị trí kế tiếp là thứ tư.

### 6.2. DENSE — thứ hạng liên tiếp

| Sản phẩm | Doanh thu | Rank DENSE |
|---|---:|---:|
| P01 | 100.000.000 | 1 |
| P02 | 90.000.000 | 2 |
| P03 | 90.000.000 | 2 |
| P04 | 80.000.000 | 3 |
| P05 | 70.000.000 | 4 |

Hai sản phẩm đồng hạng 2, nhưng hạng tiếp theo là 3. Không có khoảng trống trong chuỗi thứ hạng.

### 6.3. Measure SKIP

Có thể sao chép measure Product Sales Rank và đổi tham số cuối:

~~~dax
Product Sales Rank (Skip) =
VAR CurrentSales =
    [Sales Amount]
VAR CandidateProducts =
    FILTER (
        CALCULATETABLE (
            VALUES ( DimProduct[ProductLabel] ),
            ALLSELECTED ( DimProduct[ProductLabel] )
        ),
        NOT ISBLANK (
            CALCULATE ( [Sales Amount] )
        )
    )
RETURN
    IF (
        NOT ISINSCOPE ( DimProduct[ProductLabel] )
            || ISBLANK ( CurrentSales ),
        BLANK (),
        RANKX (
            CandidateProducts,
            CALCULATE ( [Sales Amount] ),
            CurrentSales,
            DESC,
            SKIP
        )
    )
~~~

Chỉ khác tham số ties: SKIP thay cho DENSE. Không cần thay đổi measure doanh thu nền.

### 6.4. Chọn SKIP hay DENSE?

| Nhu cầu | Cách chọn |
|---|---|
| Xếp hạng theo vị trí, đồng hạng làm các vị trí sau bị bỏ qua | SKIP |
| Xếp hạng theo các mức giá trị phân biệt, không tạo khoảng trống | DENSE |
| Xếp hạng để hiển thị vị trí trong cuộc thi hoặc bảng thành tích | Thường dùng SKIP |
| Đếm số mức doanh thu khác nhau đứng trước sản phẩm | DENSE |

Không có kiểu nào đúng cho mọi báo cáo. Điều quan trọng là tên cột, chú giải và quy tắc Top N phải nhất quán với kiểu đồng hạng đã chọn.

## 7. Đồng hạng tại ngưỡng Top N

Đây là nơi hai cách xếp hạng dễ bị diễn giải nhầm nhất.

### 7.1. Top 2 theo Rank

Với dữ liệu mẫu:

| Sản phẩm | Doanh thu | Rank SKIP | Rank DENSE |
|---|---:|---:|---:|
| P01 | 100.000.000 | 1 | 1 |
| P02 | 90.000.000 | 2 | 2 |
| P03 | 90.000.000 | 2 | 2 |
| P04 | 80.000.000 | 4 | 3 |
| P05 | 70.000.000 | 5 | 4 |

Điều kiện Rank <= 2 trả về P01, P02 và P03 với cả hai kiểu. Kết quả có **3 sản phẩm**, dù N = 2, vì hai sản phẩm cùng hạng ở ngưỡng thứ hai.

Nếu yêu cầu là “Top 2 hạng và giữ mọi sản phẩm đồng hạng”, đây là kết quả đúng.

### 7.2. Top 3 cho thấy khác biệt giữa SKIP và DENSE

Với điều kiện Rank <= 3:

- SKIP trả về P01, P02, P03. P04 có hạng 4 nên bị loại.
- DENSE trả về P01, P02, P03, P04. P04 có hạng 3 vì DENSE đếm các mức doanh thu khác nhau.

Vì vậy:

- SKIP với Rank <= N phản ánh các vị trí xếp hạng, có thể mở rộng số sản phẩm khi có đồng hạng tại vị trí N.
- DENSE với Rank <= N phản ánh N mức giá trị khác nhau, nên số sản phẩm có thể lớn hơn N và có thể bao gồm nhiều vị trí theo cách đếm thông thường.

### 7.3. Measure đánh dấu Top N có giữ đồng hạng

~~~dax
Product Top N (Include Ties) =
VAR N = 3
VAR CurrentRank =
    [Product Sales Rank (Skip)]
RETURN
    IF (
        NOT ISBLANK ( CurrentRank )
            && CurrentRank <= N,
        1,
        0
    )
~~~

Đặt measure vào Filters on this visual và lọc bằng 1. Với SKIP, sản phẩm đồng hạng tại ngưỡng N đều được giữ. Nếu thay bằng measure DENSE, ý nghĩa chuyển thành giữ N mức doanh thu khác nhau.

### 7.4. Khi nào số dòng vượt N?

Ví dụ Top 3 theo SKIP với doanh thu 100, 90, 80, 80, 70:

| Sản phẩm | Doanh thu | Rank SKIP |
|---|---:|---:|
| A | 100 | 1 |
| B | 90 | 2 |
| C | 80 | 3 |
| D | 80 | 3 |
| E | 70 | 5 |

Điều kiện Rank <= 3 trả về A, B, C và D. Có bốn sản phẩm vì C và D cùng hạng 3.

Đây là hành vi cần thiết nếu doanh nghiệp cam kết không loại một sản phẩm chỉ vì nó đồng doanh thu với sản phẩm ở vị trí cuối cùng của Top N.

## 8. Nếu cần đúng N sản phẩm: phá hòa bằng khóa phụ

Một số báo cáo cần đúng 3 sản phẩm để vừa khung hiển thị hoặc để tạo danh sách hành động cố định. Khi đó cần quy tắc phá hòa được công bố, ví dụ:

1. Doanh thu giảm dần.
2. Nếu doanh thu bằng nhau, ProductKey tăng dần.

ProductKey phải duy nhất và thứ tự tăng dần phải được nghiệp vụ chấp nhận. Khi đó hai sản phẩm cùng doanh thu vẫn có thứ tự ổn định.

### 8.1. Measure cờ Top 3 chính xác

~~~dax
Product Top 3 (Exact) =
VAR CandidateProducts =
    CALCULATETABLE (
        ADDCOLUMNS (
            VALUES ( DimProduct[ProductKey] ),
            "@Sales", [Sales Amount]
        ),
        ALLSELECTED ( DimProduct[ProductLabel] )
    )
VAR EligibleProducts =
    FILTER (
        CandidateProducts,
        NOT ISBLANK ( [@Sales] )
    )
VAR TopProducts =
    TOPN (
        3,
        EligibleProducts,
        [@Sales], DESC,
        DimProduct[ProductKey], ASC
    )
VAR CurrentProductKey =
    SELECTEDVALUE ( DimProduct[ProductKey] )
RETURN
    IF (
        ISINSCOPE ( DimProduct[ProductLabel] )
            && NOT ISBLANK ( [Sales Amount] )
            && CONTAINS (
                TopProducts,
                DimProduct[ProductKey],
                CurrentProductKey
            ),
        1,
        0
    )
~~~

Đưa measure vào visual filter và lọc bằng 1. TOPN sắp xếp doanh thu giảm dần, sau đó ProductKey tăng dần. Vì ProductKey là duy nhất, cặp điều kiện sắp xếp không còn hòa; nếu có ít nhất 3 sản phẩm hợp lệ, kết quả có đúng 3 sản phẩm.

### 8.2. Vì sao TOPN vẫn có thể trả nhiều hơn N?

TOPN có thể trả nhiều hơn N dòng nếu nhiều dòng hòa ở toàn bộ biểu thức sắp xếp tại vị trí cuối cùng. Trong measure trên, ProductKey duy nhất là điều kiện phụ nên phá được hòa doanh thu.

Nếu bỏ ProductKey khỏi danh sách sắp xếp:

~~~dax
TOPN (
    3,
    EligibleProducts,
    [@Sales], DESC
)
~~~

nhiều sản phẩm cùng doanh thu ở vị trí thứ ba có thể được trả về, khiến số dòng vượt 3. Đây không phải lỗi; đó là cách TOPN giữ các dòng hòa ở ranh giới.

### 8.3. Chọn quy tắc phá hòa có ý nghĩa nghiệp vụ

ProductKey tăng dần chỉ là ví dụ kỹ thuật. Có thể dùng:

- Số lượng bán giảm dần.
- Biên lợi nhuận giảm dần.
- Tỷ lệ hoàn trả thấp hơn.
- Ngày ra mắt sớm hơn.
- Ưu tiên chiến lược do doanh nghiệp xác nhận.

Nếu các tiêu chí phụ vẫn bằng nhau, cần thêm khóa phụ duy nhất cuối cùng để thứ tự xác định. Không dùng một trường ngẫu nhiên hoặc thay đổi theo lần refresh.

### 8.4. So sánh ba chính sách Top N

| Chính sách | Công cụ | Ý nghĩa | Số dòng có thể trả |
|---|---|---|---|
| Giữ đồng hạng theo vị trí | RANKX SKIP, Rank <= N | Giữ mọi sản phẩm có hạng vị trí không vượt N | Có thể lớn hơn N |
| Giữ N mức doanh thu khác nhau | RANKX DENSE, Rank <= N | Giữ mọi sản phẩm thuộc N mức giá trị cao nhất | Có thể lớn hơn N |
| Chọn đúng N sản phẩm | TOPN với khóa phụ duy nhất | Phá hòa theo thứ tự được công bố | Đúng N nếu đủ ứng viên |

## 9. Xử lý sản phẩm không có doanh thu

RANKX có thể gặp BLANK trong biểu thức xếp hạng. Trong một số phép so sánh số, BLANK được xử lý tương tự 0. Vì vậy cần quyết định sản phẩm không có dòng bán hàng có được xếp hạng hay không.

### 9.1. Loại sản phẩm có doanh thu BLANK

Measure Product Sales Rank ở mục 5 đã dùng:

~~~dax
FILTER (
    CandidateProducts,
    NOT ISBLANK (
        CALCULATE ( [Sales Amount] )
    )
)
~~~

Sản phẩm không có doanh thu bị loại khỏi tập ứng viên. Sản phẩm có doanh thu bằng 0 vẫn được giữ vì 0 không phải BLANK.

### 9.2. Nếu doanh thu BLANK được xem như 0

Nếu quy tắc nghiệp vụ nói rõ sản phẩm không phát sinh doanh thu vẫn cần nằm trong bảng xếp hạng ở mức 0, có thể dùng COALESCE:

~~~dax
Sales Amount (Zero for Display) =
COALESCE (
    [Sales Amount],
    0
)
~~~

Sau đó dùng measure này trong biểu thức RANKX. Tuy nhiên, chỉ nên làm vậy khi người đọc cần thấy sản phẩm không phát sinh như một giá trị 0. Không thay BLANK thành 0 một cách mặc định vì BLANK cũng có thể biểu thị dữ liệu chưa nạp hoặc không có mục tiêu tính toán.

### 9.3. Phân biệt không có dòng và doanh thu bằng 0

| Tình huống | Sales Amount | Quyết định xếp hạng |
|---|---:|---|
| Không có dòng FactSales trong ngữ cảnh | BLANK | Thường loại khỏi ứng viên. |
| Có dòng nhưng NetSalesVND = 0 | 0 | Có thể xếp hạng ở mức 0. |
| Có dòng nhưng giá trị doanh thu bị lỗi/không hợp lệ | Phụ thuộc xử lý dữ liệu | Cần xử lý chất lượng trước khi xếp hạng. |

## 10. Filter context và phạm vi xếp hạng

Measure RANKX luôn phụ thuộc vào tập ứng viên và filter context mà measure doanh thu nhìn thấy.

### 10.1. Xếp hạng trong lựa chọn slicer

Giả sử slicer Category chỉ chọn Mobile:

- Tập ứng viên chỉ còn Phone Mini, Phone Max và Tablet Go.
- Laptop Air và Laptop Pro không tham gia xếp hạng.
- Hạng của Phone Mini được tính trong nhóm Mobile.

Khi bỏ slicer Category, tất cả sản phẩm lại được đưa vào tập ứng viên.

### 10.2. Xếp hạng toàn bộ sản phẩm bất kể slicer sản phẩm

Nếu muốn giữ bộ lọc ngày, vùng và kênh nhưng bỏ mọi lựa chọn sản phẩm, có thể tạo tập ứng viên từ ALL trên ProductLabel:

~~~dax
Product Sales Rank (All Products) =
VAR CurrentSales =
    [Sales Amount]
VAR CandidateProducts =
    FILTER (
        CALCULATETABLE (
            VALUES ( DimProduct[ProductLabel] ),
            ALL ( DimProduct[ProductLabel] )
        ),
        NOT ISBLANK (
            CALCULATE ( [Sales Amount] )
        )
    )
RETURN
    IF (
        NOT ISINSCOPE ( DimProduct[ProductLabel] )
            || ISBLANK ( CurrentSales ),
        BLANK (),
        RANKX (
            CandidateProducts,
            CALCULATE ( [Sales Amount] ),
            CurrentSales,
            DESC,
            DENSE
        )
    )
~~~

ALL chỉ bỏ bộ lọc ProductLabel trong biểu thức tạo ứng viên. Các bộ lọc trên ngày, vùng, kênh và thuộc tính sản phẩm khác vẫn còn. Nếu muốn bỏ cả Category hoặc toàn bộ DimProduct, cần mở rộng phạm vi ALL một cách có chủ đích.

### 10.3. Grand Total

Measure xếp hạng dùng ISINSCOPE(DimProduct[ProductLabel]) để trả BLANK ở Grand Total. Không có một sản phẩm duy nhất ở dòng tổng để gán hạng.

Nếu muốn hiển thị số sản phẩm trong Top N hoặc doanh thu của Top N tại Grand Total, đó là một measure tổng hợp riêng; không nên cố hiển thị một hạng sản phẩm ở dòng tổng.

## 11. Kiểm tra kết quả và độ chính xác số học

### 11.1. Bảng kiểm tra thứ hạng

Với dữ liệu thực hành:

| Sản phẩm | Doanh thu | SKIP | DENSE |
|---|---:|---:|---:|
| Laptop Air (P01) | 100.000.000 | 1 | 1 |
| Phone Mini (P02) | 90.000.000 | 2 | 2 |
| Laptop Pro (P03) | 90.000.000 | 2 | 2 |
| Phone Max (P04) | 80.000.000 | 4 | 3 |
| Tablet Go (P05) | 70.000.000 | 5 | 4 |

### 11.2. Kiểm tra tại biên Top N

Không chỉ thử trường hợp không đồng hạng. Cần thử:

- Không có đồng hạng tại vị trí N.
- Đồng hạng bắt đầu ngay tại vị trí N.
- Đồng hạng bắt đầu trước N và kéo qua biên.
- N lớn hơn số sản phẩm hợp lệ.
- Có sản phẩm BLANK và sản phẩm doanh thu 0.
- Bộ lọc slicer làm thay đổi tập ứng viên.

### 11.3. Kiểu số và độ chính xác

Doanh thu thường được lưu bằng kiểu Fixed Decimal/Currency hoặc kiểu số phù hợp với chính sách dữ liệu. Nếu dùng Decimal Number dạng dấu phẩy động, các giá trị nhìn giống nhau sau khi làm tròn có thể khác nhau ở phần thập phân rất nhỏ; RANKX có thể không xem chúng là đồng hạng.

Nếu nghiệp vụ xếp hạng theo doanh thu làm tròn đến đồng hoặc đến nghìn đồng, hãy tạo biểu thức xếp hạng đã làm tròn theo đúng quy tắc:

~~~dax
Sales Amount for Ranking =
ROUND (
    [Sales Amount],
    0
)
~~~

Chỉ dùng ROUND khi quy định xếp hạng thực sự dựa trên giá trị đã làm tròn. Nếu doanh thu gốc có phần lẻ hợp lệ và cần phân biệt, không làm tròn chỉ để tạo đồng hạng.

### 11.4. Kiểm tra khóa sản phẩm

Nếu ProductLabel không duy nhất, nhiều sản phẩm có thể bị gộp trong visual và bảng ứng viên. Cần dùng ProductKey hoặc một nhãn hiển thị duy nhất. Với cách chọn đúng N bằng TOPN, khóa phụ phải thực sự duy nhất để phá hòa.

## 12. Lỗi thường gặp khi xếp hạng và chọn Top N

| Lỗi | Hậu quả | Cách xử lý |
|---|---|---|
| Dùng ALL trên toàn bảng sản phẩm khi muốn tôn trọng slicer | Hạng bỏ qua lựa chọn của người dùng. | Dùng ALLSELECTED trên cột trục phù hợp. |
| Dùng ALLSELECTED sai cột | Tập ứng viên không khớp với hàng visual. | Dùng cùng cột ProductLabel hoặc ProductKey trong trục và hàm. |
| Dùng ProductName không duy nhất | Nhiều sản phẩm bị gộp hoặc hạng không đúng cấp. | Dùng khóa hoặc nhãn duy nhất. |
| Không xác định SKIP hay DENSE | Top N có số dòng khác kỳ vọng. | Công bố rõ chính sách đồng hạng. |
| Nghĩ Rank <= N luôn trả đúng N dòng | Kết quả có thể vượt N do đồng hạng. | Dùng TOPN với khóa phụ nếu cần đúng N. |
| Dùng DENSE nhưng diễn giải là N vị trí | Có thể lấy N mức giá trị khác nhau. | Phân biệt vị trí với mức doanh thu phân biệt. |
| Không xử lý BLANK | Sản phẩm không có doanh thu có thể tham gia xếp hạng như 0. | Lọc BLANK hoặc chuyển thành 0 theo chính sách. |
| Không dùng ISINSCOPE ở visual tổng | Grand Total hiển thị hạng không có ý nghĩa. | Trả BLANK ở cấp không phải sản phẩm. |
| Khóa phụ không duy nhất | TOPN vẫn có thể trả nhiều hơn N khi hòa toàn bộ thứ tự. | Thêm khóa cuối cùng duy nhất. |
| Làm tròn tùy tiện | Thay đổi thứ hạng và tạo đồng hạng giả. | Chỉ làm tròn theo chính sách được duyệt. |
| Không thử trường hợp đồng hạng tại biên | Dashboard có thể hiển thị số sản phẩm ngoài dự kiến. | Kiểm tra dữ liệu ngay tại ranh giới Top N. |

## 13. Bài thực hành có đáp án

Một cửa hàng có năm sản phẩm và doanh thu trong kỳ:

| ProductKey | Sản phẩm | Doanh thu |
|---|---|---:|
| P01 | A | 100.000.000 |
| P02 | B | 90.000.000 |
| P03 | C | 90.000.000 |
| P04 | D | 80.000.000 |
| P05 | E | 70.000.000 |

Khóa ProductKey là duy nhất. Người dùng chọn Top N = 2. Quy tắc doanh thu cao hơn xếp hạng cao hơn.

### Yêu cầu

1. Viết measure Sales Amount.
2. Viết measure RANKX dùng SKIP và DENSE.
3. Liệt kê thứ hạng của năm sản phẩm theo cả hai kiểu.
4. Với điều kiện Rank <= 2, có bao nhiêu sản phẩm được giữ?
5. Nếu N = 3, kết quả SKIP và DENSE khác nhau thế nào?
6. Nếu doanh nghiệp yêu cầu đúng 2 sản phẩm, cần bổ sung quy tắc nào?
7. Nếu ProductKey tăng dần được dùng làm tiêu chí phụ, sản phẩm nào được chọn khi P02 và P03 cùng doanh thu?
8. Vì sao cần kiểm tra BLANK và ProductKey duy nhất?

### Đáp án tự đối chiếu

**1. Measure doanh thu:**

~~~dax
Sales Amount =
SUM ( FactSales[NetSalesVND] )
~~~

**2. Hai cách xếp hạng:** Dùng cùng tập ứng viên và expression doanh thu; tham số cuối lần lượt là SKIP và DENSE.

**3. Thứ hạng:**

| Sản phẩm | SKIP | DENSE |
|---|---:|---:|
| A | 1 | 1 |
| B | 2 | 2 |
| C | 2 | 2 |
| D | 4 | 3 |
| E | 5 | 4 |

**4. Top 2:** Rank <= 2 giữ A, B và C, tức **3 sản phẩm** vì B và C đồng hạng tại ngưỡng thứ hai.

**5. Top 3:**

- SKIP giữ A, B, C; D có hạng 4 nên bị loại.
- DENSE giữ A, B, C, D vì D có hạng 3, tức mức doanh thu phân biệt thứ ba.

**6. Đúng 2 sản phẩm:** Cần quy tắc phá hòa xác định, chẳng hạn doanh thu giảm dần rồi ProductKey tăng dần; dùng TOPN với cả hai điều kiện sắp xếp.

**7. ProductKey tăng dần:** P02 đứng trước P03 vì P02 có khóa nhỏ hơn. Kết quả Top 2 chính xác là P01 và P02.

**8. BLANK và khóa duy nhất:** BLANK có thể bị xem tương tự 0 trong một số so sánh số, nên cần quyết định có đưa sản phẩm không có doanh thu vào tập ứng viên hay không. Khóa duy nhất bảo đảm mỗi sản phẩm là một đối tượng riêng và là tiêu chí phá hòa cuối cùng để TOPN trả đúng số lượng khi đủ ứng viên.

## 14. Checklist trước khi công bố bảng xếp hạng

- [ ] Định nghĩa rõ chỉ số dùng để xếp hạng, ví dụ doanh thu thuần hay lợi nhuận.
- [ ] Xác định chiều xếp hạng DESC hoặc ASC.
- [ ] Tập ứng viên phù hợp với yêu cầu: tất cả sản phẩm hay chỉ sản phẩm được chọn.
- [ ] Dùng ALLSELECTED hoặc ALL theo đúng ý nghĩa bộ lọc.
- [ ] Cột làm trục xếp hạng là khóa hoặc nhãn duy nhất.
- [ ] Đã chọn SKIP hoặc DENSE và ghi rõ ý nghĩa.
- [ ] Đã xác định Top N có giữ tất cả đồng hạng hay cần đúng N dòng.
- [ ] Nếu cần đúng N, đã có khóa phụ duy nhất và quy tắc phá hòa được duyệt.
- [ ] Sản phẩm BLANK và doanh thu 0 được xử lý riêng.
- [ ] Grand Total không hiển thị hạng sản phẩm vô nghĩa.
- [ ] Đã kiểm tra đồng hạng ngay tại ngưỡng N.
- [ ] Kiểu số và quy tắc làm tròn phù hợp với chính sách xếp hạng.
- [ ] Đã kiểm tra kết quả khi thay đổi slicer, kỳ và danh mục.
- [ ] Kết quả được đối soát bằng bảng dữ liệu mẫu và chủ sở hữu KPI.

**Kết luận:** RANKX xếp hạng một đối tượng trong tập ứng viên và cho phép chọn cách xử lý đồng hạng bằng SKIP hoặc DENSE. Khi dùng Rank <= N, số sản phẩm có thể vượt N nếu có đồng hạng; DENSE còn có ý nghĩa đếm N mức giá trị phân biệt. Nếu báo cáo cần đúng N sản phẩm, hãy công bố quy tắc phá hòa và dùng khóa phụ duy nhất trong TOPN. Luôn xác định tập ứng viên, xử lý BLANK và kiểm thử đúng tại ngưỡng Top N trước khi đưa bảng xếp hạng lên dashboard.
