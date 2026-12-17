# Tạo phân khúc động theo doanh số trong kỳ được chọn

## 1. Bài toán kinh doanh

Một doanh nghiệp muốn chia khách hàng thành các nhóm theo doanh số mua hàng trong kỳ đang xem, chẳng hạn Cơ bản, Tiềm năng và Trọng điểm. Khi người dùng chọn tháng, quý, danh mục sản phẩm hoặc khu vực, doanh số của từng khách hàng thay đổi; phân khúc của họ cũng phải được tính lại theo ngữ cảnh mới.

Đây là **phân khúc động**: khách hàng không bị gắn cố định vào một nhóm trong dữ liệu nguồn. Measure DAX tính doanh số của từng khách trong filter context hiện tại, so sánh với ngưỡng phân khúc và đếm khách thuộc từng nhóm. Một khách có thể ở nhóm Cơ bản trong tháng 1 nhưng chuyển sang Tiềm năng khi xem cả tháng 1 và tháng 2.

Trong chương **DAX nâng cao và kiểm thử** của module **BUSINESS_INTELLIGENCE**, bài này xây dựng mô hình phân khúc bằng một bảng ngưỡng rời (*disconnected table*), các measure DAX và slicer thời gian/sản phẩm. Bài cũng tách riêng khách không phát sinh giao dịch, dòng giao dịch thiếu doanh số, doanh số bằng 0 và doanh số âm để tránh ép mọi trường hợp vào một nhóm doanh thu dương.

Sau bài học, bạn có thể:

- Xác định phân khúc khách hàng theo doanh số trong filter context hiện tại.
- Tạo bảng phân khúc rời với ngưỡng dưới/trên và thứ tự hiển thị.
- Dùng VALUES, FILTER, CALCULATE và SUMX để đếm khách theo nhóm.
- Giải thích context transition khi tính doanh số cho từng CustomerKey.
- Làm cho phân khúc thay đổi theo slicer ngày, sản phẩm và các chiều khác.
- Phân biệt không có giao dịch, thiếu giá trị doanh số, doanh số bằng 0 và doanh số âm.
- Kiểm tra ranh giới ngưỡng, tổng khách và các trường hợp biên trước khi phát hành KPI.

## 2. Định nghĩa phân khúc và quy tắc nghiệp vụ

Doanh số của một khách hàng là tổng SalesAmount của các dòng FactSales còn lại sau khi áp dụng toàn bộ filter context. Bài dùng các ngưỡng cố định sau:

| Phân khúc | Điều kiện doanh số trong kỳ |
|---|---:|
| Cơ bản | Lớn hơn 0 và nhỏ hơn 5.000.000 VND |
| Tiềm năng | Từ 5.000.000 đến dưới 15.000.000 VND |
| Trọng điểm | Từ 15.000.000 VND trở lên |

Các trường hợp đặc biệt:

| Trạng thái | Điều kiện |
|---|---|
| Chưa phát sinh trong kỳ | Không có dòng FactSales phù hợp trong filter context |
| Thiếu doanh số | Có dòng giao dịch nhưng tất cả SalesAmount trong ngữ cảnh đều BLANK |
| Doanh số bằng 0 | Có giao dịch và tổng SalesAmount bằng 0 |
| Doanh số âm | Có giao dịch và tổng SalesAmount nhỏ hơn 0 |

Việc phân loại riêng giúp phân biệt “không có giao dịch” với “có giao dịch nhưng doanh số bằng 0”. Doanh số âm có thể xuất hiện khi giá trị hoàn trả/điều chỉnh lớn hơn doanh số bán trong kỳ. Nếu mô hình có quy tắc ghi nhận hoàn trả riêng, hãy xác nhận định nghĩa net sales với chủ sở hữu KPI.

### 2.1. Phân khúc động nghĩa là gì?

Các ngưỡng trong bài là cố định, còn doanh số và nhóm của khách hàng được tính lại mỗi khi filter context thay đổi. Ví dụ:

- Tháng 1, An có doanh số 3.000.000 VND nên thuộc Cơ bản.
- Khi chọn cả tháng 1 và tháng 2, An có doanh số 7.000.000 VND nên chuyển sang Tiềm năng.
- Nếu chỉ chọn Category = Accessories, doanh số của An chỉ còn 3.000.000 VND nên trở lại Cơ bản.

Nếu nghiệp vụ cần người dùng tự thay đổi ngưỡng, có thể kết hợp What-if parameters hoặc bảng cấu hình ngưỡng được quản trị riêng. Phần chính của bài tập trung vào việc phân nhóm theo kỳ đang chọn.

## 3. Bộ dữ liệu thực hành

Tạo mô hình sao gồm DimCustomer, DimProduct, DimDate và FactSales. Grain của FactSales là **một hàng cho mỗi dòng giao dịch bán hàng/điều chỉnh**. SalesAmount là giá trị ròng của dòng, đơn vị VND. Một dòng có SalesAmount BLANK được dùng để mô phỏng dữ liệu doanh số chưa được nạp đầy đủ.

### 3.1. DimCustomer

| CustomerKey | CustomerName |
|---|---|
| C01 | An |
| C02 | Bình |
| C03 | Chi |
| C04 | Dũng |
| C05 | Hà |
| C06 | Giang |
| C07 | Lan |
| C08 | Minh |

Lan chưa có giao dịch trong fixture. Minh có một dòng giao dịch nhưng giá trị SalesAmount bị thiếu.

### 3.2. DimProduct

| ProductKey | ProductName | Category |
|---|---|---|
| P01 | Keyboard | Accessories |
| P02 | Mouse | Accessories |
| P03 | Monitor | Displays |
| P04 | Laptop | Computers |

### 3.3. DimDate

| DateKey | Date | Month |
|---:|---|---|
| 20260101 | 2026-01-01 | 2026-01 |
| 20260201 | 2026-02-01 | 2026-02 |

### 3.4. FactSales

| SalesLineID | OrderID | DateKey | CustomerKey | ProductKey | SalesAmount |
|---|---|---:|---|---|---:|
| S001 | O101 | 20260101 | C01 | P01 | 2.000.000 |
| S002 | O102 | 20260101 | C01 | P02 | 1.000.000 |
| S003 | O103 | 20260201 | C01 | P03 | 4.000.000 |
| S004 | O104 | 20260101 | C02 | P01 | 5.000.000 |
| S005 | O105 | 20260101 | C03 | P03 | 14.999.999 |
| S006 | O106 | 20260201 | C03 | P01 | 1 |
| S007 | O107 | 20260101 | C04 | P03 | 15.000.000 |
| S008 | O108 | 20260101 | C05 | P02 | 0 |
| S009 | O109 | 20260101 | C06 | P01 | 1.000.000 |
| S010 | O110 | 20260101 | C06 | P03 | -3.000.000 |
| S011 | O111 | 20260101 | C08 | P01 | (blank) |

Fixture có 11 dòng fact, 11 đơn và 7 khách hàng có ít nhất một dòng giao dịch. C07 (Lan) không có dòng fact.

### 3.5. Doanh số theo khách hàng

| Khách hàng | Doanh số tháng 1 | Doanh số tháng 1–2 | Phân khúc tháng 1 | Phân khúc tháng 1–2 |
|---|---:|---:|---|---|
| An | 3.000.000 | 7.000.000 | Cơ bản | Tiềm năng |
| Bình | 5.000.000 | 5.000.000 | Tiềm năng | Tiềm năng |
| Chi | 14.999.999 | 15.000.000 | Tiềm năng | Trọng điểm |
| Dũng | 15.000.000 | 15.000.000 | Trọng điểm | Trọng điểm |
| Hà | 0 | 0 | Doanh số bằng 0 | Doanh số bằng 0 |
| Giang | -2.000.000 | -2.000.000 | Doanh số âm | Doanh số âm |
| Lan | (không có dòng) | (không có dòng) | Chưa phát sinh | Chưa phát sinh |
| Minh | BLANK | BLANK | Thiếu doanh số | Thiếu doanh số |

Khi xem tháng 1, phân khúc Cơ bản có An; Tiềm năng có Bình và Chi; Trọng điểm có Dũng. Khi xem cả tháng 1 và tháng 2, An chuyển từ Cơ bản sang Tiềm năng và Chi chuyển từ Tiềm năng sang Trọng điểm.

### 3.6. Tổng kiểm soát

| Chỉ tiêu | Tháng 1 | Tháng 2 | Tháng 1–2 |
|---|---:|---:|---:|
| Số dòng fact | 9 | 2 | 11 |
| Doanh số | 35.999.999 | 4.000.001 | 40.000.000 |
| Khách có dòng fact | 7 | 2 | 7 |
| Khách có doanh số khác BLANK | 6 | 2 | 6 |

Doanh số tháng 1 gồm 3 triệu của An, 5 triệu của Bình, 14.999.999 của Chi, 15 triệu của Dũng, 0 của Hà và -2 triệu của Giang. Dòng của Minh có SalesAmount BLANK nên không làm tăng tổng SUM.

## 4. Tạo mô hình sao

Trong Power BI Model view, tạo các quan hệ Active, One-to-many, Cross filter direction = Single:

| Bảng phía 1 | Khóa | Bảng phía nhiều | Khóa |
|---|---|---|---|
| DimCustomer | CustomerKey | FactSales | CustomerKey |
| DimProduct | ProductKey | FactSales | ProductKey |
| DimDate | DateKey | FactSales | DateKey |

Các khóa trong dimension phải duy nhất. FactSales được phép lặp CustomerKey, ProductKey và DateKey. Slicer ngày và sản phẩm truyền bộ lọc tới FactSales; measure sẽ tính doanh số khách hàng trong phần fact còn lại.

~~~mermaid
flowchart TB
    C["DimCustomer<br/>1 row per customer"]
    P["DimProduct<br/>1 row per product"]
    D["DimDate<br/>1 row per date"]
    F["FactSales<br/>1 row per transaction line"]
    C -->|"CustomerKey 1 → *"| F
    P -->|"ProductKey 1 → *"| F
    D -->|"DateKey 1 → *"| F
~~~

Không tạo quan hệ giữa DimSegment ở mục 5 với bất kỳ bảng nào. DimSegment là bảng phân khúc rời; measure sẽ đọc dòng phân khúc đang hiển thị và so sánh với doanh số của từng khách.

## 5. Tạo bảng phân khúc rời

Tạo calculated table trong Power BI bằng DAX:

~~~dax
DimSegment =
DATATABLE (
    "Segment", STRING,
    "SegmentType", STRING,
    "MinSales", CURRENCY,
    "MaxSales", CURRENCY,
    "MinInclusive", BOOLEAN,
    "SortOrder", INTEGER,
    {
        { "Chưa phát sinh trong kỳ", "NO_ACTIVITY", 0, 0, TRUE, 1 },
        { "Thiếu doanh số", "MISSING", 0, 0, TRUE, 2 },
        { "Doanh số bằng 0", "ZERO", 0, 0, TRUE, 3 },
        { "Doanh số âm", "NEGATIVE", 0, 0, TRUE, 4 },
        { "Cơ bản", "RANGE", 0, 5000000, FALSE, 5 },
        { "Tiềm năng", "RANGE", 5000000, 15000000, TRUE, 6 },
        { "Trọng điểm", "RANGE", 15000000, 0, TRUE, 7 }
    }
)
~~~

MaxSales = 0 được dùng làm ký hiệu không có giới hạn trên cho phân khúc Trọng điểm. Với SegmentType khác RANGE, MinSales và MaxSales không tham gia điều kiện.

Sau khi tạo bảng:

1. Chọn DimSegment[Segment].
2. Chọn **Sort by column → SortOrder**.
3. Mở Model view và xác nhận DimSegment không có relationship.

### 5.1. Quy tắc biên ngưỡng

| Doanh số | Phân khúc |
|---:|---|
| -1 | Doanh số âm |
| 0, có dòng giao dịch | Doanh số bằng 0 |
| Không có dòng fact | Chưa phát sinh trong kỳ |
| BLANK, có dòng fact | Thiếu doanh số |
| 1 đến 4.999.999 | Cơ bản |
| 5.000.000 đến 14.999.999 | Tiềm năng |
| 15.000.000 trở lên | Trọng điểm |

Điều kiện dưới của Cơ bản là lớn hơn 0; điều kiện dưới của Tiềm năng và Trọng điểm là lớn hơn hoặc bằng ngưỡng. Điều kiện trên của hai nhóm đầu là nhỏ hơn ngưỡng kế tiếp. Nhờ vậy, một khách không thể thuộc hai dải cùng lúc.

## 6. Tạo measure doanh số và số dòng

~~~dax
Sales Amount =
SUM ( FactSales[SalesAmount] )

Sales Rows =
COUNTROWS ( FactSales )
~~~

Sales Amount trả BLANK khi không có giá trị số để cộng. Sales Rows dùng để phân biệt không có giao dịch với có giao dịch nhưng SalesAmount thiếu hoặc bằng 0. Trong một số ngữ cảnh không có dòng fact, COUNTROWS có thể trả BLANK; các measure phân khúc sẽ dùng COALESCE để xem trường hợp đó là 0 dòng.

## 7. Đếm khách hàng trong một phân khúc

~~~dax
Customers in Segment =
VAR SegmentType =
    SELECTEDVALUE ( DimSegment[SegmentType] )
VAR MinSales =
    SELECTEDVALUE ( DimSegment[MinSales] )
VAR MaxSales =
    SELECTEDVALUE ( DimSegment[MaxSales] )
VAR MinInclusive =
    SELECTEDVALUE ( DimSegment[MinInclusive], TRUE () )
RETURN
    IF (
        NOT HASONEVALUE ( DimSegment[Segment] ),
        BLANK (),
        COALESCE (
            COUNTROWS (
                FILTER (
                    VALUES ( DimCustomer[CustomerKey] ),
                    VAR CustomerRows =
                        COALESCE (
                            CALCULATE ( [Sales Rows] ),
                            0
                        )
                    VAR CustomerSales =
                        CALCULATE ( [Sales Amount] )
                    VAR HasRows =
                        CustomerRows > 0
                    RETURN
                        SWITCH (
                            SegmentType,
                            "NO_ACTIVITY", NOT HasRows,
                            "MISSING",
                                HasRows && ISBLANK ( CustomerSales ),
                            "ZERO",
                                HasRows
                                    && NOT ISBLANK ( CustomerSales )
                                    && CustomerSales = 0,
                            "NEGATIVE",
                                HasRows
                                    && NOT ISBLANK ( CustomerSales )
                                    && CustomerSales < 0,
                            "RANGE",
                                HasRows
                                    && NOT ISBLANK ( CustomerSales )
                                    && IF (
                                        MinInclusive,
                                        CustomerSales >= MinSales,
                                        CustomerSales > MinSales
                                    )
                                    && (
                                        MaxSales = 0
                                            || CustomerSales < MaxSales
                                    ),
                            FALSE ()
                        )
                )
            ),
            0
            )
        )
    )
~~~

### 7.1. Đọc logic measure

1. SELECTEDVALUE lấy loại phân khúc và ngưỡng của dòng DimSegment đang hiển thị.
2. VALUES(DimCustomer[CustomerKey]) tạo danh sách khách duy nhất trong filter context hiện tại.
3. FILTER duyệt từng khách. CALCULATE([Sales Rows]) và CALCULATE([Sales Amount]) chuyển CustomerKey của hàng hiện tại thành filter context để tính doanh số của đúng khách đó.
4. SWITCH phân loại khách theo trạng thái dữ liệu hoặc dải doanh số.
5. COUNTROWS đếm số CustomerKey thỏa điều kiện của phân khúc hiện tại; COALESCE đổi kết quả BLANK của nhóm không có khách thành 0 để Matrix hiển thị rõ nhóm rỗng.

Vì DimSegment không có relationship, chọn dòng Cơ bản không lọc FactSales tự động. Measure đọc MinSales/MaxSales rồi tự so sánh doanh số khách hàng với ngưỡng. Đây là cách một bảng rời điều khiển logic measure.

Các quan hệ Customer, Product và Date đều là Single theo hướng dimension-to-fact. Vì vậy, slicer Date/Category lọc FactSales nhưng không lọc ngược danh sách CustomerKey trong DimCustomer. Measure vẫn duyệt được cả khách không có giao dịch trong kỳ đã chọn và xếp họ vào Chưa phát sinh trong kỳ. Nếu dùng một visual filter trực tiếp trên FactSales để loại khách không có dòng, nhóm này sẽ biến mất khỏi phép đếm.

### 7.2. Tạo measure tổng có subtotal

Measure Customers in Segment trả BLANK khi không có đúng một phân khúc, để tránh hiểu nhầm tổng chưa được định nghĩa. Tạo measure hiển thị cho Matrix, tính tổng bằng cách cộng các phân khúc đang có trong ngữ cảnh:

~~~dax
Customers by Dynamic Segment =
IF (
    HASONEVALUE ( DimSegment[Segment] ),
    [Customers in Segment],
    SUMX (
        VALUES ( DimSegment[Segment] ),
        CALCULATE ( [Customers in Segment] )
    )
)
~~~

Các phân khúc được thiết kế loại trừ lẫn nhau và bao phủ các trạng thái đã định nghĩa. Vì thế, tổng các phân khúc bằng số khách hàng trong phạm vi đang xét. Nếu visual chỉ hiển thị một vài phân khúc do filter, tổng chỉ cộng những phân khúc còn được chọn.

## 8. Measure hiển thị phân khúc của từng khách

~~~dax
Customer Segment Label =
VAR CustomerRows =
    COALESCE ( [Sales Rows], 0 )
VAR CustomerSales =
    [Sales Amount]
RETURN
    SWITCH (
        TRUE (),
        CustomerRows = 0, "Chưa phát sinh trong kỳ",
        ISBLANK ( CustomerSales ), "Thiếu doanh số",
        CustomerSales = 0, "Doanh số bằng 0",
        CustomerSales < 0, "Doanh số âm",
        CustomerSales < 5000000, "Cơ bản",
        CustomerSales < 15000000, "Tiềm năng",
        "Trọng điểm"
    )
~~~

Đặt DimCustomer[CustomerName], [Sales Amount], [Sales Rows] và [Customer Segment Label] trong Table visual. Khi chọn tháng 1, kết quả phải khớp bảng ở mục 3.5. Khi chọn cả tháng 1 và tháng 2, An chuyển từ Cơ bản sang Tiềm năng; Chi chuyển từ Tiềm năng sang Trọng điểm.

Measure nhãn lặp lại ngưỡng trong ví dụ để minh họa một khách thuộc nhóm nào. Trong mô hình thật, nên thống nhất một nguồn cấu hình ngưỡng để tránh measure nhãn và bảng DimSegment lệch nhau. Có thể tạo thêm measure trả SegmentType/Segment từ cùng logic hoặc dùng calculation group nếu mô hình lớn và cần tái sử dụng.

## 9. Dựng báo cáo phân khúc động

Tạo Matrix:

- **Rows:** DimSegment[Segment].
- **Values:** [Customers by Dynamic Segment].
- **Slicers:** DimDate[Date] hoặc DimDate[Month], DimProduct[Category].

Có thể thêm Table visual bên cạnh để hiển thị CustomerName, Sales Amount, Sales Rows và Customer Segment Label. Khi người dùng thay đổi kỳ hoặc Category, measure sẽ tính lại doanh số cho từng khách và cập nhật số khách trong mỗi phân khúc.

### 9.1. Kết quả khi chọn tháng 1

| Phân khúc | Khách hàng | Số khách |
|---|---|---:|
| Chưa phát sinh trong kỳ | Lan | 1 |
| Thiếu doanh số | Minh | 1 |
| Doanh số bằng 0 | Hà | 1 |
| Doanh số âm | Giang | 1 |
| Cơ bản | An | 1 |
| Tiềm năng | Bình, Chi | 2 |
| Trọng điểm | Dũng | 1 |
| **Tổng** | **8 khách** | **8** |

### 9.2. Kết quả khi chọn tháng 1 và tháng 2

| Phân khúc | Khách hàng | Số khách |
|---|---|---:|
| Chưa phát sinh trong kỳ | Lan | 1 |
| Thiếu doanh số | Minh | 1 |
| Doanh số bằng 0 | Hà | 1 |
| Doanh số âm | Giang | 1 |
| Cơ bản | Không có | 0 |
| Tiềm năng | An, Bình | 2 |
| Trọng điểm | Chi, Dũng | 2 |
| **Tổng** | **8 khách** | **8** |

Tổng số khách không đổi, nhưng số lượng trong từng phân khúc thay đổi theo kỳ. Đây là dấu hiệu measure đang phân loại dựa trên doanh số được tính lại, không dựa trên một nhãn cố định trong dimension.

### 9.3. Kết quả khi chỉ chọn tháng 2

| Phân khúc | Khách hàng | Số khách |
|---|---|---:|
| Chưa phát sinh trong kỳ | Bình, Dũng, Hà, Giang, Lan, Minh | 6 |
| Thiếu doanh số | Không có | 0 |
| Doanh số bằng 0 | Không có | 0 |
| Doanh số âm | Không có | 0 |
| Cơ bản | An, Chi | 2 |
| Tiềm năng | Không có | 0 |
| Trọng điểm | Không có | 0 |
| **Tổng** | **8 khách** | **8** |

Chi có 1 VND doanh số trong tháng 2 nên thuộc Cơ bản, không phải Tiềm năng. Các khách không có giao dịch trong tháng 2 được đưa vào Chưa phát sinh trong kỳ, dù một số người có giao dịch ở tháng 1.

## 10. Slicer Category và các chiều khác

Phân khúc được tính theo filter context hiện tại, không chỉ theo slicer ngày. Nếu chọn Category = Accessories cho cả hai tháng:

| Khách hàng | Doanh số Accessories | Phân khúc |
|---|---:|---|
| An | 3.000.000 | Cơ bản |
| Bình | 5.000.000 | Tiềm năng |
| Chi | 1 | Cơ bản |
| Dũng | Không có dòng | Chưa phát sinh trong kỳ |
| Hà | 0 | Doanh số bằng 0 |
| Giang | 1.000.000 | Cơ bản |
| Lan | Không có dòng | Chưa phát sinh trong kỳ |
| Minh | BLANK | Thiếu doanh số |

Giang chuyển từ Doanh số âm sang Cơ bản vì dòng hoàn trả -3.000.000 của P03 thuộc Displays đã bị loại khỏi ngữ cảnh; chỉ còn doanh số 1.000.000 của P01 thuộc Accessories. Dũng chuyển thành Chưa phát sinh trong kỳ vì giao dịch của Dũng chỉ thuộc Displays.

Nếu thêm slicer khu vực, kênh bán hoặc cửa hàng, các dimension đó cũng lọc FactSales và doanh số khách hàng được tính lại. Hãy xác nhận các quan hệ của chiều mới đang Active và truyền lọc tới fact.

## 11. Những lựa chọn nghiệp vụ cần xác nhận

### 11.1. Không phát sinh trong kỳ hay không có lịch sử mua?

Trong measure hiện tại, Chưa phát sinh trong kỳ nghĩa là không có dòng fact sau khi áp dụng tất cả bộ lọc hiện tại. Một khách mua trong tháng trước nhưng không mua trong tháng được chọn sẽ nằm ở nhóm này. Đây không phải phân loại “khách chưa từng mua”.

Nếu cần phân loại khách chưa từng mua trong toàn bộ lịch sử, phải tạo measure riêng bỏ bộ lọc thời gian (và xác định rõ có bỏ bộ lọc sản phẩm/kênh hay không). Không đổi ý nghĩa của nhãn Chưa phát sinh trong kỳ một cách âm thầm.

### 11.2. Doanh số âm

Measure xếp khách có net sales âm vào nhóm Doanh số âm. Nếu doanh nghiệp muốn phân khúc theo gross sales, net sales hay giá trị đơn hàng trước hoàn trả, hãy chọn đúng measure doanh số và thống nhất quy tắc với chủ sở hữu KPI.

### 11.3. Thiếu doanh số

Có dòng fact nhưng tất cả SalesAmount là BLANK được xếp vào Thiếu doanh số. Đây là trạng thái chất lượng dữ liệu, không phải một phân khúc giá trị khách hàng. Có thể hiển thị riêng trong báo cáo chất lượng hoặc loại khỏi mẫu số phân tích phân khúc, nhưng cần ghi rõ.

### 11.4. Khách hàng có trong DimCustomer nhưng bị giới hạn bởi RLS

Measure chỉ phân loại khách hàng còn nhìn thấy trong filter context và quyền RLS của người dùng. Hãy kiểm tra View as role để bảo đảm các nhóm khách được đếm đúng phạm vi dữ liệu mà người dùng có quyền xem.

## 12. Lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Mọi khách cùng vào một phân khúc | Doanh số không được tính theo CustomerKey; measure bỏ filter khách | Kiểm tra DimCustomer → FactSales và CALCULATE trong FILTER. |
| Bảng phân khúc không đổi khi chọn slicer | Slicer không lọc FactSales hoặc measure dùng ALL/REMOVEFILTERS | Kiểm tra relationship và logic measure doanh số. |
| Tổng các phân khúc lớn hơn số khách | Điều kiện dải bị chồng lấn hoặc khách bị tính ở nhiều nhóm | Kiểm tra ranh giới < và >=; kiểm tra từng khách bằng Customer Segment Label. |
| Tổng nhỏ hơn số khách trong phạm vi | Có trạng thái dữ liệu chưa được phân loại hoặc visual lọc mất một nhóm | Kiểm tra BLANK, doanh số âm, no activity và filter trên DimSegment. |
| Khách không giao dịch không xuất hiện | Visual dùng fact field hoặc Show items with no data tắt | Dùng DimCustomer field và bật tùy chọn khi cần hiển thị khách không phát sinh. |
| Doanh số âm vào nhóm Cơ bản | Measure chỉ kiểm tra dưới 5 triệu mà quên điều kiện lớn hơn 0 | Thêm nhóm âm và điều kiện dưới rõ ràng. |
| Khách có dòng BLANK bị tính là không phát sinh | Chỉ kiểm tra Sales Amount mà không đếm Sales Rows | Dùng Sales Rows để phân biệt no activity với missing amount. |
| Total Matrix trống | Base measure chỉ định nghĩa cho một Segment | Dùng measure tổng Customers by Dynamic Segment có SUMX qua các Segment. |

## 13. Ma trận kiểm thử

Chạy các ca sau với fixture tại mục 3. Xóa các lựa chọn slicer trước mỗi test trừ khi test yêu cầu kết hợp.

| Test | Ngữ cảnh | Kết quả mong đợi |
|---|---|---|
| T01 — January | Chọn 2026-01 | Cơ bản 1; Tiềm năng 2; Trọng điểm 1; Doanh số bằng 0: 1; Doanh số âm: 1; Thiếu doanh số: 1; Chưa phát sinh: 1. |
| T02 — Full period | Chọn Jan + Feb | Cơ bản 0; Tiềm năng 2; Trọng điểm 2; Doanh số bằng 0: 1; Doanh số âm: 1; Thiếu doanh số: 1; Chưa phát sinh: 1. |
| T03 — February | Chọn 2026-02 | Cơ bản 2; Chưa phát sinh 6; các nhóm khác 0. |
| T04 — Accessories | Chọn Category = Accessories, Jan + Feb | Cơ bản 3; Tiềm năng 1; Doanh số bằng 0: 1; Thiếu doanh số: 1; Chưa phát sinh 2; Doanh số âm 0; Trọng điểm 0. |
| T05 — Lower boundary | Customer có doanh số 5.000.000 | Tiềm năng. |
| T06 — Upper boundary | Customer có doanh số 14.999.999 | Tiềm năng. |
| T07 — Strategic boundary | Customer có doanh số 15.000.000 | Trọng điểm. |
| T08 — Zero with rows | Hà, có giao dịch và doanh số 0 | Doanh số bằng 0, không phải Chưa phát sinh. |
| T09 — No rows | Lan, không có giao dịch trong kỳ | Chưa phát sinh trong kỳ. |
| T10 — Missing amount | Minh, có dòng fact nhưng SalesAmount BLANK | Thiếu doanh số. |
| T11 — Negative net | Giang, doanh số ròng -2.000.000 | Doanh số âm. |
| T12 — Total | Không chọn slicer | Tổng phân khúc = 8 khách hàng. |

T05–T07 có thể kiểm tra bằng cách tạo các dòng test riêng hoặc tạm thay doanh số trên bản sao fixture. Không sửa dữ liệu sản xuất chỉ để tạo ca biên.

## 14. Bài tập thực hành

Dùng tám khách hàng, bốn sản phẩm, hai ngày và mười một dòng FactSales trong mục 3. Các ngưỡng là Cơ bản > 0 và < 5.000.000; Tiềm năng >= 5.000.000 và < 15.000.000; Trọng điểm >= 15.000.000. Phân loại trạng thái đặc biệt theo số dòng fact và Sales Amount.

**Yêu cầu:**

1. Tạo bảng DimSegment không có relationship với các bảng khác.
2. Viết measure Sales Amount và Sales Rows.
3. Viết measure Customers in Segment sử dụng SELECTEDVALUE, VALUES, FILTER và CALCULATE.
4. Viết measure Customers by Dynamic Segment để grand total cộng các nhóm.
5. Tính phân khúc từng khách trong tháng 1.
6. Tính phân khúc khi chọn cả tháng 1 và tháng 2. Khách nào thay đổi nhóm?
7. Tính phân khúc khi chỉ chọn tháng 2.
8. Giải thích vì sao Giang chuyển từ Doanh số âm sang Cơ bản khi chỉ chọn Accessories.
9. Phân biệt Lan và Minh trong kỳ tháng 1.
10. Nêu ba kiểm tra để bảo đảm các dải doanh số không chồng lấn hoặc bỏ sót.

### Đáp án tự đối chiếu

| Câu | Kết quả |
|---|---|
| 1 | DimSegment là bảng rời, chỉ dùng Segment/SegmentType/ngưỡng trong measure; không tạo relationship. |
| 2 | Sales Amount = SUM(FactSales[SalesAmount]); Sales Rows = COUNTROWS(FactSales). |
| 3 | Duyệt VALUES(DimCustomer[CustomerKey]); dùng CALCULATE lấy Sales Rows/Sales Amount theo khách; SWITCH phân loại trạng thái và dải. |
| 4 | Dùng SUMX(VALUES(DimSegment[Segment]), CALCULATE([Customers in Segment])) khi ở total. |
| 5 | An Cơ bản; Bình và Chi Tiềm năng; Dũng Trọng điểm; Hà Zero; Giang Negative; Lan No activity; Minh Missing. |
| 6 | An chuyển Cơ bản → Tiềm năng; Chi chuyển Tiềm năng → Trọng điểm; các khách khác giữ trạng thái. |
| 7 | An và Chi Cơ bản; sáu khách còn lại Chưa phát sinh trong kỳ. |
| 8 | Dòng -3 triệu thuộc Displays bị loại bởi slicer Accessories; doanh số còn lại của Giang là +1 triệu. |
| 9 | Lan không có dòng fact; Minh có một dòng nhưng SalesAmount BLANK. |
| 10 | Kiểm tra đúng dấu < và >= tại biên; kiểm tra các giá trị 0 và âm riêng; đối chiếu tổng số khách của mọi nhóm với số CustomerKey trong phạm vi. |

## 15. Checklist và ghi nhớ

- [ ] Đã định nghĩa doanh số dùng để phân khúc và kỳ áp dụng.
- [ ] Đã thống nhất ngưỡng dưới/trên và tính bao gồm của từng biên.
- [ ] DimSegment là bảng rời, không có relationship ngoài ý muốn.
- [ ] Doanh số từng khách được tính trong filter context hiện tại.
- [ ] Dùng CustomerKey duy nhất để đếm khách.
- [ ] Đã xử lý riêng no activity, missing amount, zero và negative.
- [ ] Đã kiểm tra slicer ngày, sản phẩm và các chiều khác làm thay đổi phân khúc.
- [ ] Tổng Matrix cộng các phân khúc loại trừ lẫn nhau và khớp số khách trong phạm vi.
- [ ] Đã kiểm tra các giá trị đúng tại biên 5 triệu và 15 triệu.
- [ ] Đã kiểm thử với RLS và các bộ lọc báo cáo thực tế.

Phân khúc động được tính bằng cách lấy doanh số của từng khách trong filter context hiện tại, so sánh với các ngưỡng của một bảng phân khúc rời và đếm CustomerKey thỏa từng điều kiện. Slicer ngày, sản phẩm hoặc khu vực làm thay đổi tập giao dịch, nên một khách có thể chuyển nhóm khi kỳ phân tích thay đổi. Hãy đặt ranh giới ngưỡng không chồng lấn, tách rõ không phát sinh với dữ liệu thiếu/zero/âm, và dùng measure tổng để kiểm tra mỗi khách chỉ được xếp vào một phân khúc trong cùng một ngữ cảnh.
