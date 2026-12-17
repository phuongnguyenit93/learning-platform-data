# Phân biệt biểu thức lọc trực tiếp với bảng trả về từ FILTER

## 1. Vì sao cần phân biệt hai cách lọc trong DAX?

Trong DAX, một measure thường được tính trong **filter context** do slicer, bộ lọc trang, visual, relationship và công thức tạo ra. Khi cần thay đổi filter context để tính một chỉ số khác, ta thường dùng `CALCULATE`.

`CALCULATE` nhận các đối số lọc theo nhiều dạng. Hai dạng phổ biến là:

- **Biểu thức lọc Boolean trực tiếp**, ví dụ `Sales[Channel] = "Online"`.
- **Biểu thức bảng**, thường được tạo bằng `FILTER`, ví dụ `FILTER(VALUES(Sales[Channel]), Sales[Channel] = "Online")`.

Hai cách có thể trả cùng một kết quả trong ngữ cảnh đơn giản, nhưng chúng không hoàn toàn tương đương. Chúng khác nhau ở cách tạo tập giá trị được lọc, phạm vi bảng được đưa vào bộ lọc, cách tương tác với filter context hiện tại và khả năng dùng measure trong điều kiện.

Nếu dùng `FILTER` cho một điều kiện cột đơn giản, công thức thường dài hơn và có thể khiến engine phải duyệt nhiều dòng hơn mức cần thiết. Ngược lại, nếu cần lọc theo một measure hoặc một điều kiện phức tạp, biểu thức Boolean trực tiếp có thể không đủ; khi đó `FILTER` là công cụ phù hợp.

Bài này tập trung vào cách lựa chọn đúng dạng lọc, hiểu tác động của `CALCULATE`, `KEEPFILTERS`, `ALL` và `VALUES`, đồng thời tránh lỗi do vô tình ghi đè hoặc giao cắt filter context.

Đây là bài thuộc chương **Ngữ cảnh tính toán DAX** của mô-đun **BUSINESS_INTELLIGENCE**: xây dựng hệ thống báo cáo phục vụ quyết định kinh doanh, chuẩn hóa chỉ số, lập mô hình dữ liệu, thiết kế bảng tính và bảng điều khiển, kiểm tra số liệu và tổ chức cập nhật báo cáo với Excel, Power BI, Tableau hoặc Looker.

Sau bài học, người học có thể:

1. Nhận diện Boolean filter argument và table filter argument trong `CALCULATE`.
2. Giải thích vì sao bộ lọc Boolean thường thay thế filter hiện có trên cùng cột.
3. Giải thích vì sao `FILTER(VALUES(...), ...)` phụ thuộc tập giá trị đang nhìn thấy trong filter context.
4. Dùng `KEEPFILTERS` khi muốn giao cắt điều kiện mới với lựa chọn hiện tại.
5. Dùng `FILTER` để lọc theo measure hoặc điều kiện không thể biểu diễn bằng Boolean filter đơn giản.
6. Chọn bảng đầu vào phù hợp cho `FILTER` thay vì duyệt toàn bộ fact không cần thiết.
7. Hiểu row context, context transition và tác động của relationship trong biểu thức lọc.
8. Kiểm tra tính đúng đắn và hiệu năng của measure trước khi đưa vào báo cáo.

## 2. CALCULATE nhận những loại đối số lọc nào?

`CALCULATE` đánh giá một biểu thức trong filter context đã được sửa đổi:

```dax
CALCULATE ( <expression>, <filter1>, <filter2>, ... )
```

Biểu thức đầu tiên thường là một measure hoặc phép tính vô hướng. Các đối số phía sau có thể là:

- Biểu thức Boolean lọc cột.
- Biểu thức bảng trả về một tập dòng.
- Hàm sửa đổi filter context như `REMOVEFILTERS`, `ALL`, `ALLEXCEPT`, `KEEPFILTERS` hoặc `USERELATIONSHIP` trong tình huống phù hợp.

Trong bài này, ta so sánh hai dạng đầu tiên.

### 2.1. Boolean filter argument

Ví dụ:

```dax
Sales Online =
CALCULATE (
    [Sales Amount],
    Sales[Channel] = "Online"
)
```

`Sales[Channel] = "Online"` là một biểu thức Boolean. Nó không trả về một bảng để người viết tự duyệt; nó mô tả điều kiện lọc trên cột `Sales[Channel]`.

Với Boolean filter argument, điều kiện phải tuân thủ các giới hạn của DAX:

- Tham chiếu cột từ một bảng.
- Không tham chiếu trực tiếp measure trong biểu thức Boolean.
- Không dùng một phép `CALCULATE` lồng bên trong biểu thức Boolean.
- Không dùng hàm quét/trả về bảng trong biểu thức Boolean, trừ khi hàm đó được đặt trong một phép tổng hợp vô hướng được hỗ trợ.

Với điều kiện đơn giản trên một cột, có thể hình dung Boolean filter như một bộ lọc được tạo từ toàn bộ giá trị của cột đó rồi giữ lại các giá trị thỏa điều kiện:

```dax
CALCULATE (
    [Sales Amount],
    Sales[Channel] = "Online"
)
```

Có thể diễn giải ý định lọc trên một cột bằng biểu thức bảng sau:

```dax
CALCULATE (
    [Sales Amount],
    FILTER (
        ALL ( Sales[Channel] ),
        Sales[Channel] = "Online"
    )
)
```

Đây là cách diễn giải để hiểu hành vi thay thế filter trên cột; không phải cam kết rằng engine luôn tạo cùng một kế hoạch thực thi cho hai cách viết.

Ví dụ Boolean filter hợp lệ:

```dax
Online Sales Above One Unit =
CALCULATE (
    [Sales Amount],
    Sales[Channel] = "Online",
    Sales[Quantity] > 1
)
```

Hai điều kiện là hai đối số lọc riêng. Kết quả yêu cầu đồng thời thỏa mãn cả hai điều kiện.

### 2.2. Table filter argument

Ví dụ:

```dax
Sales Online via Filter =
CALCULATE (
    [Sales Amount],
    FILTER (
        Sales,
        Sales[Channel] = "Online"
    )
)
```

`FILTER` nhận một bảng và một biểu thức Boolean, sau đó trả về **bảng con** chỉ chứa các dòng thỏa điều kiện. Bảng được trả về trở thành đối số lọc của `CALCULATE`.

Hàm có dạng:

```dax
FILTER ( <table>, <filter_expression> )
```

`FILTER` duyệt các dòng của bảng đầu vào. Trong mỗi lần duyệt, điều kiện được đánh giá trong row context của dòng đó. Đây là điểm khác với Boolean filter argument trực tiếp, vốn mô tả điều kiện lọc trên cột mà không yêu cầu người viết tạo một phép duyệt bảng rõ ràng.

### 2.3. FILTER không phải hàm trả về TRUE/FALSE

`FILTER` trả về một bảng, không trả về một giá trị Boolean đơn. Vì vậy, có thể dùng `FILTER`:

- Là đối số bảng của `CALCULATE` hoặc `CALCULATETABLE`.
- Là bảng đầu vào cho `COUNTROWS`, `SUMX`, `AVERAGEX` và các hàm nhận bảng.
- Để tạo một tập dòng trung gian phục vụ tính toán.

Không thể dùng kết quả bảng của `FILTER` như thể nó là một điều kiện Boolean vô hướng.

## 3. Ví dụ dữ liệu dùng xuyên suốt bài

Giả sử bảng `Sales` có grain một dòng cho mỗi dòng bán hàng:

| SalesLineID | Channel | Product | Quantity | NetAmount |
|---|---|---|---:|---:|
| S-001 | Online | A | 2 | 120.000 |
| S-002 | Online | B | 1 | 80.000 |
| S-003 | Store | A | 1 | 50.000 |
| S-004 | Store | C | 3 | 150.000 |
| S-005 | Online | A | 1 | 60.000 |

Measure cơ sở:

```dax
Sales Amount =
SUM ( Sales[NetAmount] )
```

Tổng theo kênh:

| Channel | Số dòng | Sales Amount |
|---|---:|---:|
| Online | 3 | 260.000 |
| Store | 2 | 200.000 |
| Tổng | 5 | 460.000 |

Các ví dụ sau giả định measure `[Sales Amount]` đang được đánh giá trong cùng một model và relationship hợp lệ.

## 4. Boolean filter trực tiếp thường thay thế bộ lọc trên cùng cột

Xét measure:

```dax
Sales Online =
CALCULATE (
    [Sales Amount],
    Sales[Channel] = "Online"
)
```

Khi `CALCULATE` áp dụng một Boolean filter lên `Sales[Channel]`, filter hiện có trên chính cột đó được thay bằng điều kiện mới theo hành vi mặc định. Các filter trên những cột không bị thay thế vẫn có thể tiếp tục tác động.

Ví dụ, người xem đang chọn slicer `Sales[Channel] = "Store"`. Khi measure `Sales Online` được tính:

1. Filter hiện tại trên `Sales[Channel]` là `Store`.
2. Đối số Boolean yêu cầu `Sales[Channel] = "Online"`.
3. Filter mới thay filter cũ trên cùng cột.
4. Measure trả tổng Online là 260.000.

Đây là hành vi mặc định của Boolean filter argument. Nếu muốn điều kiện mới giao cắt với lựa chọn hiện tại, dùng `KEEPFILTERS`.

### 4.1. Nhiều điều kiện Boolean

Có thể đưa nhiều đối số lọc vào `CALCULATE`:

```dax
Online Sales, Quantity Above One =
CALCULATE (
    [Sales Amount],
    Sales[Channel] = "Online",
    Sales[Quantity] > 1
)
```

Hoặc kết hợp điều kiện trong một biểu thức:

```dax
Online Sales, Quantity Above One Alternative =
CALCULATE (
    [Sales Amount],
    Sales[Channel] = "Online"
        && Sales[Quantity] > 1
)
```

Hai ví dụ minh họa cùng ý định: chỉ tính dòng Online có Quantity lớn hơn 1. Với nhiều điều kiện trên cùng bảng, hãy viết rõ ràng và giữ biểu thức ở dạng Boolean khi có thể.

## 5. FILTER(VALUES(...)) phụ thuộc tập giá trị hiện tại

Xét công thức:

```dax
Sales Online from Visible Channels =
CALCULATE (
    [Sales Amount],
    FILTER (
        VALUES ( Sales[Channel] ),
        Sales[Channel] = "Online"
    )
)
```

`VALUES(Sales[Channel])` trả về các giá trị Channel đang nhìn thấy trong filter context hiện tại. `FILTER` chỉ duyệt tập giá trị đó và giữ lại giá trị `Online`.

Các đối số lọc của `CALCULATE` được đánh giá trong ngữ cảnh hiện có trước khi các filter mới được áp dụng. Vì vậy, bảng do `FILTER(VALUES(...), ...)` tạo ra phản ánh lựa chọn Channel đang có tại thời điểm đánh giá đối số; nó không nhìn thấy một tập giá trị đã được mở rộng bởi filter Boolean khác trong cùng lời gọi.

Nếu không có slicer Channel, tập giá trị hiện tại gồm `Online` và `Store`; FILTER giữ lại `Online`, kết quả là 260.000.

Nếu slicer đang chọn `Store`, `VALUES(Sales[Channel])` chỉ có `Store`. FILTER không tìm thấy `Online`, trả về bảng rỗng và measure trả blank.

Điểm quan trọng: biểu thức bảng `FILTER(VALUES(...), ...)` được tạo từ tập giá trị đang nhìn thấy. Nó không tự động mở rộng ra toàn bộ giá trị của cột.

### 5.1. So sánh ba công thức trong cùng một slicer

```dax
Sales Online Replace =
CALCULATE (
    [Sales Amount],
    Sales[Channel] = "Online"
)
```

```dax
Sales Online Keep Selection =
CALCULATE (
    [Sales Amount],
    KEEPFILTERS ( Sales[Channel] = "Online" )
)
```

```dax
Sales Online Visible Values =
CALCULATE (
    [Sales Amount],
    FILTER (
        VALUES ( Sales[Channel] ),
        Sales[Channel] = "Online"
    )
)
```

Kết quả:

| Filter context trước CALCULATE | Replace | Keep Selection | Visible Values |
|---|---:|---:|---:|
| Không lọc Channel | 260.000 | 260.000 | 260.000 |
| Chọn Online | 260.000 | 260.000 | 260.000 |
| Chọn Store | 260.000 | BLANK | BLANK |

Giải thích:

- `Replace` thay filter trên Channel bằng Online.
- `Keep Selection` giao cắt Online với filter hiện tại. Nếu đang chọn Store, giao là tập rỗng.
- `Visible Values` bắt đầu từ các Channel đang nhìn thấy. Khi chỉ nhìn thấy Store, FILTER không thể tạo ra Online.

Vì vậy, không thể xem `FILTER(VALUES(Column), ...)` là cách viết dài hơn nhưng luôn tương đương với Boolean filter trực tiếp.

## 6. KEEPFILTERS khi muốn giao cắt thay vì thay thế

`KEEPFILTERS` yêu cầu filter mới được giao cắt với filter hiện có trên các cột liên quan, thay vì thay thế chúng theo hành vi mặc định của `CALCULATE`.

Ví dụ:

```dax
Sales Online Respecting Selection =
CALCULATE (
    [Sales Amount],
    KEEPFILTERS ( Sales[Channel] = "Online" )
)
```

Nếu report đang chọn Store, measure không có dòng phù hợp và trả blank. Nếu report đang chọn Online, measure trả 260.000.

Với điều kiện đơn giản trên cột, `KEEPFILTERS` thường rõ ràng hơn việc tự viết `FILTER(VALUES(...), ...)` chỉ để giữ lựa chọn hiện tại.

### 6.1. Khi nào cần giao cắt?

- Measure phải tuân theo lựa chọn slicer hiện tại.
- Điều kiện mới là một giới hạn bổ sung, không phải một lệnh chọn lại giá trị.
- Muốn chỉ tính một tập con trong tập đang được người dùng chọn.

Ví dụ tính doanh thu từ số lượng lớn hơn 1 nhưng vẫn tôn trọng các giá trị Quantity mà người dùng đang lọc:

```dax
Sales Quantity Above One, Keep =
CALCULATE (
    [Sales Amount],
    KEEPFILTERS ( Sales[Quantity] > 1 )
)
```

Nếu không dùng `KEEPFILTERS`, Boolean filter `Sales[Quantity] > 1` thay filter hiện tại trên cột Quantity theo mặc định.

## 7. Khi nào cần FILTER thay vì Boolean filter?

`FILTER` hữu ích khi điều kiện cần đánh giá theo từng dòng của một bảng hoặc phụ thuộc vào một biểu thức không thể dùng trực tiếp trong Boolean filter argument.

Các tình huống thường gặp:

1. Điều kiện có tham chiếu measure.
2. Cần tính toán theo từng dòng rồi quyết định giữ dòng.
3. Cần lọc một tập bảng đã được tạo bởi `VALUES`, `ALL`, `SUMMARIZE` hoặc một biểu thức bảng khác.
4. Điều kiện cần nhiều bước logic hoặc phép kiểm tra không thể biểu diễn bằng một Boolean filter hợp lệ.

Không nên dùng FILTER chỉ vì nó làm công thức trông tường minh hơn. Trước tiên hãy xem điều kiện có thể viết bằng Boolean filter trực tiếp hay không.

## 8. Ví dụ quan trọng: lọc theo measure

Giả sử model có `DimProduct` với quan hệ một-nhiều tới `Sales`. Mỗi sản phẩm có doanh thu tổng:

| ProductKey | Product | Sales Amount |
|---:|---|---:|
| 1 | A | 230.000 |
| 2 | B | 80.000 |
| 3 | C | 150.000 |
| 4 | D | BLANK |

Yêu cầu: tính tổng doanh thu của các sản phẩm có doanh thu ít nhất 150.000.

Không thể viết Boolean filter trực tiếp như sau:

```dax
-- Không hợp lệ: Boolean filter argument không tham chiếu trực tiếp measure
Sales from Large Products Wrong =
CALCULATE (
    [Sales Amount],
    [Sales Amount] >= 150000
)
```

Thay vào đó, dùng `FILTER` trên danh sách sản phẩm:

```dax
Sales from Large Products =
CALCULATE (
    [Sales Amount],
    FILTER (
        VALUES ( DimProduct[ProductKey] ),
        [Sales Amount] >= 150000
    )
)
```

Quy trình đánh giá:

1. `VALUES(DimProduct[ProductKey])` tạo danh sách ProductKey đang nhìn thấy trong filter context.
2. `FILTER` duyệt từng ProductKey trong danh sách.
3. Khi measure `[Sales Amount]` được gọi trong row context của ProductKey, DAX thực hiện context transition để measure được tính cho sản phẩm đang duyệt.
4. Chỉ các ProductKey có doanh thu ít nhất 150.000 được giữ lại.
5. `CALCULATE` tính `[Sales Amount]` trong filter context chứa tập ProductKey được giữ.

Với dữ liệu mẫu, sản phẩm A và C đạt điều kiện, kết quả là:

```text
230.000 + 150.000 = 380.000
```

Đây là tình huống điển hình mà FILTER cần thiết vì điều kiện dựa trên measure.

### 8.1. VALUES hay ALL?

`VALUES(DimProduct[ProductKey])` chỉ duyệt các sản phẩm đang nhìn thấy theo filter context hiện tại. Nếu slicer chọn một nhóm hàng, chỉ sản phẩm thuộc nhóm đó được xét.

Nếu yêu cầu là xét mọi ProductKey bất kể filter hiện tại trên chính cột ProductKey, có thể dùng:

```dax
Sales from All Large Products =
CALCULATE (
    [Sales Amount],
    FILTER (
        ALL ( DimProduct[ProductKey] ),
        [Sales Amount] >= 150000
    )
)
```

`ALL(DimProduct[ProductKey])` loại filter trên cột ProductKey khi tạo tập duyệt; các filter khác như Category, Region hoặc Date vẫn có thể tiếp tục tác động. Không hiểu `ALL` ở đây là xóa mọi filter của toàn bộ model.

Chọn `VALUES` hay `ALL` theo câu hỏi nghiệp vụ: xét trong tập người dùng đang chọn hay xét toàn bộ khóa sản phẩm.

## 9. Chọn đúng bảng đầu vào cho FILTER

Một lỗi thường gặp là dùng toàn bộ bảng fact cho một điều kiện chỉ cần kiểm tra một cột:

```dax
Sales Quantity Above One, Whole Fact =
CALCULATE (
    [Sales Amount],
    FILTER (
        Sales,
        Sales[Quantity] > 1
    )
)
```

Công thức có thể trả kết quả đúng trong một số ngữ cảnh, nhưng `FILTER(Sales, ...)` phải duyệt bảng Sales. Khi dùng một bảng fact lớn, điều này có thể tốn tài nguyên hơn một Boolean filter trực tiếp.

Việc đưa cả bảng Sales vào làm table filter cũng tạo filter từ các dòng của bảng đó trên phạm vi rộng hơn một cột. Trong mô hình có relationship, expanded table của fact có thể bao gồm các cột từ bảng phía một. Điều này có thể khiến tác động của table filter rộng hơn dự định và làm công thức khó đọc.

Với điều kiện đơn giản, nên viết:

```dax
Sales Quantity Above One =
CALCULATE (
    [Sales Amount],
    Sales[Quantity] > 1
)
```

Nếu muốn giao cắt với lựa chọn Quantity hiện tại:

```dax
Sales Quantity Above One Keep =
CALCULATE (
    [Sales Amount],
    KEEPFILTERS ( Sales[Quantity] > 1 )
)
```

Nếu thực sự cần FILTER, hãy cân nhắc duyệt một bảng hẹp chỉ chứa khóa cần thiết:

```dax
Sales from Products with Large Quantity =
CALCULATE (
    [Sales Amount],
    FILTER (
        VALUES ( DimProduct[ProductKey] ),
        CALCULATE (
            SUM ( Sales[Quantity] )
        ) > 1
    )
)
```

Ví dụ cuối lọc danh sách sản phẩm theo tổng số lượng của từng sản phẩm. Measure hoặc `CALCULATE` bên trong được đánh giá cho từng ProductKey đang duyệt. Chỉ dùng bảng khóa hẹp nếu điều đó đúng với grain và ý định lọc.

## 10. FILTER, row context và context transition

Để hiểu FILTER, cần phân biệt hai ngữ cảnh:

- **Row context:** xác định dòng hiện tại khi một hàm iterator đang duyệt bảng.
- **Filter context:** tập điều kiện giới hạn các dòng được dùng để tính measure.

`FILTER` tạo row context khi duyệt từng dòng của bảng đầu vào. Nhưng row context không tự động trở thành filter context cho một phép tổng hợp thông thường.

Ví dụ:

```dax
Products with Sales Above Threshold =
FILTER (
    VALUES ( DimProduct[ProductKey] ),
    [Sales Amount] >= 150000
)
```

Trong biểu thức trên, `[Sales Amount]` là measure. Khi một measure được gọi trong row context, DAX thực hiện context transition ngầm để row hiện tại trở thành filter context khi measure được tính. Vì thế mỗi ProductKey được kiểm tra theo doanh thu của chính sản phẩm đó.

Nếu thay measure bằng một biểu thức tổng hợp trực tiếp trên bảng fact, có thể cần `CALCULATE` để chuyển row context thành filter context:

```dax
Products with Quantity Above One =
FILTER (
    VALUES ( DimProduct[ProductKey] ),
    CALCULATE (
        SUM ( Sales[Quantity] )
    ) > 1
)
```

Ở đây `CALCULATE` thực hiện context transition từ ProductKey hiện tại; relationship truyền filter đó tới Sales. Nếu thiếu context transition trong một biểu thức cần nó, phép tổng hợp có thể trả cùng một tổng cho mọi dòng đang duyệt.

### 10.1. Measure có context transition ngầm

Hai cách sau thường tương đương trong FILTER vì biểu thức đầu gọi measure:

```dax
FILTER (
    VALUES ( DimProduct[ProductKey] ),
    [Sales Amount] >= 150000
)
```

```dax
FILTER (
    VALUES ( DimProduct[ProductKey] ),
    CALCULATE ( [Sales Amount] ) >= 150000
)
```

Viết `CALCULATE` tường minh có thể giúp người học nhìn thấy context transition. Trong measure thực tế, gọi measure trực tiếp thường ngắn gọn hơn.

## 11. FILTER trên cột dimension và cột fact

Khi điều kiện thuộc về một thuộc tính dimension, nên cân nhắc lọc trực tiếp trên dimension:

```dax
Sales for Beverage Products =
CALCULATE (
    [Sales Amount],
    DimProduct[Category] = "Beverage"
)
```

Nếu điều kiện phụ thuộc measure theo từng sản phẩm, duyệt danh sách khóa dimension:

```dax
Sales for Products Above Target =
CALCULATE (
    [Sales Amount],
    FILTER (
        VALUES ( DimProduct[ProductKey] ),
        [Sales Amount] > [Sales Target]
    )
)
```

Nếu điều kiện chỉ là một thuộc tính của từng dòng fact, Boolean filter trên cột fact thường phù hợp:

```dax
Sales for Large Orders =
CALCULATE (
    [Sales Amount],
    Sales[NetAmount] >= 100000
)
```

Lựa chọn bảng duyệt ảnh hưởng tới grain của điều kiện:

| Bảng được FILTER | Một lần duyệt đại diện cho | Ví dụ phù hợp |
|---|---|---|
| `VALUES(DimProduct[ProductKey])` | Một sản phẩm | Sản phẩm có doanh thu vượt ngưỡng |
| `VALUES(DimProduct[Category])` | Một nhóm hàng | Nhóm hàng có doanh thu vượt kế hoạch |
| `Sales` | Một dòng bán hàng | Điều kiện cần kiểm tra ở cấp dòng fact |
| `VALUES(Sales[Channel])` | Một kênh đang nhìn thấy | Lọc tập kênh theo quy tắc |

Hãy chọn bảng có grain nhỏ nhất nhưng vẫn đủ thông tin để đánh giá điều kiện.

## 12. Kết hợp FILTER với ALL, REMOVEFILTERS và KEEPFILTERS

Các hàm này giải quyết những mục đích khác nhau:

- `ALL(Column)` hoặc `REMOVEFILTERS(Column)` loại filter trên cột được chỉ định.
- `KEEPFILTERS` yêu cầu filter mới giao cắt với filter hiện tại.
- `FILTER(Table, Condition)` tạo một bảng con dựa trên bảng đầu vào đang được đánh giá.

Ví dụ tính tỷ trọng doanh thu Online trên tổng doanh thu mọi kênh:

```dax
Online Sales Share =
DIVIDE (
    CALCULATE (
        [Sales Amount],
        Sales[Channel] = "Online"
    ),
    CALCULATE (
        [Sales Amount],
        REMOVEFILTERS ( Sales[Channel] )
    )
)
```

Mẫu số xóa filter Channel để tính tổng các kênh, nhưng các filter khác như Date hoặc Region vẫn được giữ.

Nếu viết mẫu số bằng `FILTER(VALUES(Sales[Channel]), ...)` mà không có ý định xóa filter Channel, công thức có thể chỉ xét các giá trị đang nhìn thấy và không còn là tổng mọi kênh.

Ví dụ dùng `FILTER(ALL(...))` để tạo tập giá trị mới:

```dax
Sales for All Channels Above Zero =
CALCULATE (
    [Sales Amount],
    FILTER (
        ALL ( Sales[Channel] ),
        [Sales Amount] > 0
    )
)
```

`ALL(Sales[Channel])` tạo tập Channel không bị giới hạn bởi filter hiện tại trên cột Channel. FILTER đánh giá measure cho từng Channel rồi giữ các kênh có doanh thu dương.

Không nhầm công thức này với `FILTER(VALUES(Sales[Channel]), ...)`: VALUES dùng tập đang nhìn thấy, còn ALL mở rộng tập xét trên cột đó.

## 13. Boolean filter và FILTER: khác biệt về hiệu năng

Với điều kiện đơn giản trên một cột, Boolean filter argument thường là lựa chọn ưu tiên:

```dax
Sales Online =
CALCULATE (
    [Sales Amount],
    Sales[Channel] = "Online"
)
```

Thay vì:

```dax
Sales Online Filter Function =
CALCULATE (
    [Sales Amount],
    FILTER (
        Sales,
        Sales[Channel] = "Online"
    )
)
```

Lý do:

- Boolean filter thể hiện trực tiếp điều kiện trên cột.
- Engine có thể tối ưu bộ lọc cột hiệu quả, đặc biệt trong Import mode.
- `FILTER(Sales, ...)` có thể phải duyệt bảng fact và tạo table filter rộng hơn.
- Bảng đầu vào lớn làm iterator tốn thời gian và bộ nhớ hơn.

Đây là hướng ưu tiên chung, không phải bảo đảm rằng Boolean filter luôn nhanh hơn trong mọi model. Storage mode, cardinality, relationship, query plan và dữ liệu thực tế đều có thể ảnh hưởng. Nếu hiệu năng quan trọng, đo bằng Performance Analyzer, DAX Studio hoặc công cụ phù hợp với môi trường.

### 13.1. Không loại bỏ FILTER khi điều kiện thực sự cần nó

Nếu điều kiện dùng measure, không thể thay bằng Boolean filter đơn giản. Ví dụ lọc sản phẩm có doanh thu vượt target:

```dax
Products Above Target Sales =
CALCULATE (
    [Sales Amount],
    FILTER (
        VALUES ( DimProduct[ProductKey] ),
        [Sales Amount] > [Sales Target]
    )
)
```

Đây là trường hợp dùng FILTER có lý do. Có thể tối ưu bằng cách:

1. Duyệt bảng khóa dimension thay vì toàn bộ fact.
2. Giữ số cột trong bảng duyệt ở mức cần thiết.
3. Tránh lặp lại biểu thức tốn kém nếu có thể tạo biến trong điều kiện.
4. Kiểm tra filter context mà measure target sử dụng.
5. Đo lại trong dữ liệu thật và xác minh kết quả.

## 14. Những lỗi thường gặp

| Lỗi | Vì sao sai hoặc rủi ro | Cách xử lý |
|---|---|---|
| Dùng `[Measure] > 100` làm Boolean filter argument | Boolean filter không tham chiếu trực tiếp measure | Dùng `FILTER` trên tập khóa phù hợp |
| Nghĩ `FILTER(VALUES(...))` luôn tương đương filter trực tiếp | VALUES chỉ chứa giá trị đang nhìn thấy | Xác định có cần VALUES hay ALL |
| Dùng FILTER toàn bộ fact cho điều kiện một cột đơn giản | Có thể duyệt nhiều dòng và tạo filter rộng | Dùng Boolean filter trực tiếp |
| Muốn giữ slicer nhưng dùng Boolean filter thường | Filter mới có thể thay filter cùng cột | Dùng `KEEPFILTERS` |
| Dùng `FILTER(VALUES(Column))` để thay thế filter hiện tại | Tập VALUES đã bị giới hạn bởi filter cũ | Dùng Boolean filter hoặc ALL theo ý định |
| Cho rằng FILTER tự tạo filter context cho phép tổng hợp | FILTER tạo row context; measure/context transition cần được hiểu đúng | Dùng measure hoặc CALCULATE khi cần chuyển ngữ cảnh |
| Dùng ALL toàn bảng khi chỉ cần bỏ filter một cột | Có thể xóa nhiều điều kiện hơn dự kiến | Chỉ định đúng cột hoặc bảng cần bỏ filter |
| Chỉ kiểm tra kết quả tổng | Công thức có thể trả đúng tổng nhưng sai theo từng nhóm | Kiểm tra ở nhiều filter context và grain |
| Tối ưu bằng cách đổi FILTER thành Boolean mà không xét nghiệp vụ | Có thể thay đổi hành vi giữ/thay thế filter | Kiểm tra KEEPFILTERS và tập giá trị hiện tại |

## 15. Quy trình chọn dạng lọc

Khi viết một đối số lọc cho CALCULATE, tự hỏi theo thứ tự:

1. Điều kiện có chỉ kiểm tra một hay một số cột thuộc cùng bảng không?
2. Điều kiện có dùng measure hoặc kết quả tính toán theo từng nhóm không?
3. Muốn thay filter hiện tại trên cột hay giao cắt với filter hiện tại?
4. Tập cần duyệt là các giá trị đang nhìn thấy (VALUES) hay toàn bộ giá trị (ALL)?
5. Bảng đầu vào có đúng grain và nhỏ nhất cần thiết không?
6. Có relationship nào khiến filter truyền tới bảng khác không?
7. Kết quả có đúng dưới slicer, filter trang, filter visual và các tổ hợp lọc quan trọng không?

Sơ đồ quyết định:

```mermaid
flowchart TD
    A["Cần thêm điều kiện vào CALCULATE"] --> B{"Điều kiện chỉ dựa trên cột và không dùng measure?"}
    B -->|Có| C{"Muốn giao cắt filter hiện tại?"}
    C -->|Không| D["Dùng Boolean filter trực tiếp"]
    C -->|Có| E["Dùng KEEPFILTERS với Boolean filter"]
    B -->|Không| F["Chọn bảng có grain phù hợp"]
    F --> G{"Chỉ xét giá trị đang nhìn thấy?"}
    G -->|Có| H["Dùng VALUES trong FILTER"]
    G -->|Không| I["Dùng ALL/REMOVEFILTERS có chủ đích"]
    H --> J["FILTER với điều kiện theo dòng hoặc measure"]
    I --> J
    D --> K["Kiểm tra kết quả theo filter context"]
    E --> K
    J --> K
    K --> L["Đối soát số liệu và đo hiệu năng"]
```

## 16. Bài thực hành độc lập: chọn Boolean filter hay FILTER

**Tình huống giả định riêng:** báo cáo bán hàng có bảng `Sales` với một dòng cho mỗi dòng bán hàng. Model có dimension sản phẩm `DimProduct` và relationship một-nhiều từ DimProduct sang Sales. Measure cơ sở là `[Sales Amount] = SUM(Sales[NetAmount])`.

### 16.1. Dữ liệu Sales

| SalesLineID | Channel | ProductKey | Quantity | NetAmount |
|---|---|---:|---:|---:|
| S-001 | Online | 1 | 2 | 120.000 |
| S-002 | Online | 2 | 1 | 80.000 |
| S-003 | Store | 1 | 1 | 50.000 |
| S-004 | Store | 3 | 3 | 150.000 |
| S-005 | Online | 1 | 1 | 60.000 |

### 16.2. Doanh thu theo sản phẩm

| ProductKey | Product | Sales Amount |
|---:|---|---:|
| 1 | A | 230.000 |
| 2 | B | 80.000 |
| 3 | C | 150.000 |
| 4 | D | BLANK |

### 16.3. Yêu cầu

1. Viết measure tính doanh thu Online bằng Boolean filter trực tiếp.
2. Viết measure tính doanh thu Online nhưng tôn trọng slicer Channel bằng KEEPFILTERS.
3. Viết công thức dùng `FILTER(VALUES(Sales[Channel]), ...)` và giải thích kết quả khi slicer đang chọn Store.
4. Viết measure tính doanh thu từ các sản phẩm có Sales Amount ít nhất 150.000 bằng FILTER trên `VALUES(DimProduct[ProductKey])`.
5. Giải thích tại sao không thể viết `[Sales Amount] >= 150000` như một Boolean filter argument trực tiếp.
6. So sánh `VALUES(DimProduct[ProductKey])` và `ALL(DimProduct[ProductKey])` khi người dùng lọc ProductKey.
7. Viết measure lọc `Sales[Quantity] > 1` bằng Boolean filter; sau đó viết phiên bản giao cắt bằng KEEPFILTERS.
8. Giải thích vì sao `FILTER(Sales, ...)` có thể tốn kém hơn một Boolean filter trên cột Quantity.
9. Nêu vai trò của row context và context transition trong FILTER có gọi measure.
10. Đề xuất các filter context cần kiểm tra trước khi đưa measure vào dashboard.

### 16.4. Gợi ý tự đối chiếu

Doanh thu Online:

```text
120.000 + 80.000 + 60.000 = 260.000
```

Doanh thu Store:

```text
50.000 + 150.000 = 200.000
```

Nếu slicer chọn Store:

- Boolean filter trực tiếp Channel = Online thay lựa chọn Store và trả 260.000.
- KEEPFILTERS giao Online với Store nên không có dòng phù hợp và trả BLANK.
- FILTER(VALUES(Channel), Channel = Online) chỉ duyệt giá trị Store đang nhìn thấy, trả bảng rỗng và kết quả BLANK.

Các sản phẩm có doanh thu ít nhất 150.000 là A và C:

```text
230.000 + 150.000 = 380.000
```

Nếu dùng ALL ProductKey, công thức xét mọi sản phẩm bất kể filter trên chính ProductKey; các filter khác như Date hoặc Category vẫn có thể giới hạn tập sản phẩm.

## 17. Checklist trước khi sử dụng measure

- [ ] Đã xác định đối số lọc là Boolean expression hay table expression.
- [ ] Boolean filter chỉ tham chiếu cột thuộc một bảng và không tham chiếu measure trực tiếp.
- [ ] Đã hiểu filter Boolean mặc định thay thế filter hiện tại trên cùng cột.
- [ ] Dùng KEEPFILTERS nếu muốn giao cắt với lựa chọn hiện tại.
- [ ] Đã kiểm tra FILTER(VALUES(...)) chỉ duyệt các giá trị đang nhìn thấy.
- [ ] Dùng ALL hoặc REMOVEFILTERS chỉ khi thật sự muốn bỏ filter tương ứng.
- [ ] Nếu lọc theo measure, dùng FILTER trên bảng khóa có grain phù hợp.
- [ ] Không duyệt toàn bộ fact nếu chỉ cần một cột hoặc danh sách khóa dimension.
- [ ] Đã hiểu row context và context transition trong FILTER.
- [ ] Đã xem xét tác động của relationship và expanded table khi dùng table filter.
- [ ] Đã kiểm tra kết quả dưới nhiều slicer, page filter và visual filter.
- [ ] Đã đối soát tổng với dữ liệu mẫu hoặc control độc lập.
- [ ] Đã đo hiệu năng khi bảng lớn hoặc measure được dùng nhiều visual.

**Kết luận:** Boolean filter trực tiếp phù hợp với điều kiện đơn giản trên cột và thường là lựa chọn ưu tiên. `FILTER` trả về một bảng con, hữu ích khi cần duyệt tập giá trị, lọc theo measure hoặc dùng logic phức tạp. `VALUES` xét tập đang nhìn thấy; `ALL` mở rộng tập xét; `KEEPFILTERS` giữ phép giao với filter hiện tại. Chọn đúng dạng lọc và đúng grain của bảng đầu vào giúp measure vừa đúng ngữ nghĩa vừa dễ tối ưu.
