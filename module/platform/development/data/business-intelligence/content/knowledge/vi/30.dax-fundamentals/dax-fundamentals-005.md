# Phân biệt BLANK, số 0 và chuỗi rỗng khi trình bày kết quả

## 1. Vì sao ba trạng thái này không thể dùng thay nhau?

Trong báo cáo BI, một ô không hiển thị số liệu có thể mang nhiều ý nghĩa:

- Không có dòng giao dịch nào trong phạm vi lọc.
- Có giao dịch nhưng nguồn chưa ghi nhận giá trị.
- Giá trị đã được ghi nhận và bằng 0.
- Một trường văn bản có chuỗi rỗng.
- Một measure chủ động trả về giá trị trống vì kết quả không áp dụng.

Nếu thay tất cả các trạng thái đó bằng số 0, báo cáo có thể khiến người xem hiểu rằng doanh nghiệp đã đo được một kết quả bằng 0, trong khi thực tế chưa có dữ liệu. Ngược lại, nếu giữ giá trị trống ở mọi trường hợp, người dùng có thể không phân biệt được kết quả thực bằng 0 với trường hợp chưa phát sinh giao dịch.

Trong DAX, **BLANK**, **0** và **chuỗi rỗng ""** là các giá trị khác nhau. Tuy nhiên, toán tử so sánh thông thường có quy tắc chuyển đổi khiến một số giá trị này được xem là bằng nhau. Vì vậy, viết điều kiện kiểm tra measure bằng 0 mà không kiểm tra blank có thể phân loại sai dữ liệu.

Bài học này giải thích cách DAX biểu diễn ba trạng thái, cách chúng ảnh hưởng tới phép so sánh và phép tổng hợp, cách phân biệt chúng bằng ISBLANK, toán tử bằng nghiêm ngặt và COALESCE, rồi chọn cách hiển thị phù hợp trong Power BI.

Đây là bài thuộc chương **DAX cơ bản** của mô-đun **BUSINESS_INTELLIGENCE**: xây dựng hệ thống báo cáo phục vụ quyết định kinh doanh, chuẩn hóa chỉ số, lập mô hình dữ liệu, thiết kế bảng tính và bảng điều khiển, kiểm tra số liệu và tổ chức cập nhật báo cáo với Excel, Power BI, Tableau hoặc Looker.

Sau bài học, người học có thể:

1. Giải thích sự khác nhau giữa BLANK(), số 0 và chuỗi rỗng.
2. Nhận biết tác động của toán tử = và == trong DAX.
3. Dùng ISBLANK, COALESCE, IF và SWITCH để xử lý trạng thái.
4. Phân biệt không có dòng dữ liệu, có dòng nhưng thiếu giá trị và tổng bằng 0.
5. Hiểu ảnh hưởng của blank tới visual, card, bảng và biểu đồ.
6. Giữ measure ở kiểu số khi cần tính toán, chỉ chuyển thành text ở lớp trình bày.
7. Thiết kế thông điệp báo cáo rõ ràng thay vì tự động thay mọi blank bằng 0.

## 2. Ba giá trị cơ bản trong DAX

### 2.1. BLANK()

BLANK() là giá trị trống đặc biệt của DAX. Nó thường biểu diễn dữ liệu không có, chưa được ghi nhận hoặc một kết quả không áp dụng trong ngữ cảnh hiện tại.

Ví dụ:

```dax
No Value = BLANK()
```

Một measure tổng doanh thu cũng có thể trả blank khi không có giá trị phù hợp trong filter context:

```dax
Sales Amount =
SUM ( FactSales[NetAmountVnd] )
```

Blank không có nghĩa là số 0. Nó có thể biểu thị chưa có giao dịch, không có giá trị số để cộng hoặc measure được thiết kế để không trả kết quả trong ngữ cảnh đó. Cần xem thêm số dòng và quy tắc nghiệp vụ để biết nguyên nhân.

### 2.2. Số 0

Số 0 là một giá trị số hợp lệ. Nó có thể có nghĩa:

- Giao dịch đã được ghi nhận nhưng số tiền bằng 0.
- Tổng các giá trị dương và âm triệt tiêu nhau.
- Số lượng tồn kho thực tế bằng 0.
- Chênh lệch giữa thực tế và kế hoạch bằng 0.
- Một KPI có kết quả bằng 0 theo định nghĩa.

Ví dụ:

```dax
Zero Value = 0
```

Nếu một sản phẩm có hai dòng điều chỉnh 100.000 và -100.000, tổng bằng 0 nhưng dữ liệu vẫn tồn tại. Nếu không có dòng giao dịch nào, tổng có thể là blank. Hai trường hợp này cần được trình bày khác nhau nếu chúng có ý nghĩa nghiệp vụ khác nhau.

### 2.3. Chuỗi rỗng

Chuỗi rỗng là một giá trị văn bản có độ dài bằng 0:

```dax
Empty Text = ""
```

Chuỗi rỗng không phải giá trị số 0 và cũng không phải BLANK(). Nó thường xuất hiện khi:

- Nguồn lưu một trường Text rỗng.
- Công thức hoặc bước biến đổi trả về chuỗi rỗng.
- Một measure dùng IF trả chuỗi rỗng để ẩn nội dung.
- Dữ liệu đầu vào chỉ còn khoảng trắng sau khi làm sạch.

Power Query phân biệt null và chuỗi rỗng ở bước xử lý dữ liệu. Khi nạp vào model, cách connector và nguồn biểu diễn giá trị rỗng có thể ảnh hưởng trạng thái được lưu. Hãy kiểm tra giá trị thực sau khi nạp thay vì giả định mọi ô nhìn trống đều cùng một loại.

## 3. So sánh = và == trong DAX

Đây là điểm dễ gây lỗi nhất khi phân biệt blank và zero.

- = là toán tử bằng thông thường. DAX có thể chuyển đổi kiểu để so sánh; trong một số trường hợp BLANK() được xem như 0, chuỗi rỗng hoặc FALSE.
- == là toán tử bằng nghiêm ngặt (strict equality). Nó không thực hiện kiểu chuyển đổi blank tương tự; blank chỉ bằng blank.

Ví dụ:

| Biểu thức | Kết quả | Giải thích |
|---|---|---|
| BLANK() = 0 | TRUE | Blank được chuyển đổi khi so sánh thông thường |
| BLANK() == 0 | FALSE | Blank không phải số 0 |
| BLANK() = "" | TRUE | Blank được xem tương đương chuỗi rỗng trong phép so sánh này |
| BLANK() == "" | FALSE | Blank khác chuỗi rỗng |
| BLANK() = FALSE() | TRUE | Blank được chuyển đổi trong phép so sánh thông thường |
| BLANK() == FALSE() | FALSE | Blank khác giá trị Boolean FALSE |
| ISBLANK(BLANK()) | TRUE | Đây là giá trị blank |
| ISBLANK(0) | FALSE | Số 0 không phải blank |
| ISBLANK("") | FALSE | Chuỗi rỗng không phải blank |

Khi cần kiểm tra một giá trị có đúng bằng 0 hay không, dùng strict equality:

```dax
Is Exact Zero =
    [Sales Amount] == 0
```

Khi cần kiểm tra blank, dùng:

```dax
Is Missing Result =
    ISBLANK ( [Sales Amount] )
```

Không dùng = 0 như một cách thay thế cho ISBLANK. Ví dụ sau có thể gắn nhãn blank thành zero:

```dax
-- Không nên dùng để phân loại zero
Amount Status Wrong =
IF (
    [Sales Amount] = 0,
    "Bằng 0",
    "Khác 0"
)
```

Cách viết an toàn hơn:

```dax
Amount Status =
SWITCH (
    TRUE (),
    ISBLANK ( [Sales Amount] ), "Không có giá trị",
    [Sales Amount] == 0, "Bằng 0",
    "Khác 0"
)
```

Hãy kiểm tra blank trước, rồi mới kiểm tra số 0. Trình tự này làm rõ ý nghĩa nghiệp vụ và tránh dựa vào chuyển đổi ngầm của toán tử =.

## 4. BLANK trong phép tính số học

Trong nhiều phép tính số học DAX, blank có thể được xử lý tương tự số 0. Ví dụ:

```dax
Blank Plus Ten = BLANK () + 10
```

Kết quả phép cộng này là 10. Điều đó không có nghĩa dữ liệu đầu vào ban đầu là 0; phép tính đã áp dụng quy tắc xử lý blank của DAX.

Vì vậy, không nên dùng riêng kết quả số học để kết luận nguồn có ghi nhận giá trị hay không. Nếu cần bảo toàn trạng thái đầu vào, hãy kiểm tra ISBLANK trước khi thực hiện phép tính.

Ví dụ:

```dax
Adjusted Amount =
VAR AmountValue = [Sales Amount]
RETURN
    IF (
        ISBLANK ( AmountValue ),
        BLANK (),
        AmountValue + 100000
    )
```

Measure này giữ blank nếu không có giá trị doanh thu; chỉ cộng 100.000 khi measure có giá trị. Nếu quy tắc kinh doanh quy định blank phải được xem là 0 trước khi cộng, hãy thể hiện rõ bằng COALESCE và ghi nhận ý nghĩa đó.

## 5. Dùng ISBLANK để phân loại chính xác

ISBLANK(expression) trả TRUE khi biểu thức trả về blank, FALSE trong các trường hợp còn lại.

### 5.1. Kiểm tra measure

```dax
Sales Result Exists =
NOT ISBLANK ( [Sales Amount] )
```

Kết quả là Boolean, phù hợp làm điều kiện trong IF, FILTER hoặc logic hiển thị.

### 5.2. Kiểm tra cột số

```dax
Missing Amount Rows =
COALESCE (
    COUNTROWS (
        FILTER (
            FactSales,
            ISBLANK ( FactSales[NetAmountVnd] )
        )
    ),
    0
)
```

Measure trên đếm số dòng fact có giá trị tiền bị thiếu. COALESCE bên ngoài giúp hiển thị 0 nếu tập dòng lọc không có bản ghi phù hợp.

### 5.3. Kiểm tra chuỗi rỗng trong cột Text

Nếu model giữ chuỗi rỗng riêng biệt, có thể đếm chúng như sau:

```dax
Empty Comment Rows =
COALESCE (
    COUNTROWS (
        FILTER (
            Customer,
            NOT ISBLANK ( Customer[Comment] )
                && Customer[Comment] == ""
        )
    ),
    0
)
```

Điều kiện NOT ISBLANK tách blank ra trước; == "" kiểm tra chính xác chuỗi rỗng. Nếu connector đã chuyển chuỗi rỗng thành blank trong lúc nạp, DAX không thể khôi phục nguồn gốc ban đầu. Khi đó cần kiểm tra ở nguồn hoặc Power Query.

### 5.4. Phân biệt chuỗi chỉ có khoảng trắng

Chuỗi "   " không phải chuỗi rỗng. Có thể chuẩn hóa trước khi phân loại:

Tạo biểu thức này dưới dạng **calculated column** trên bảng Customer để phân loại từng bản ghi:

```dax
Comment Status =
VAR CommentValue = Customer[Comment]
VAR TrimmedComment =
    TRIM ( CommentValue )
RETURN
    SWITCH (
        TRUE (),
        ISBLANK ( CommentValue ), "BLANK",
        TrimmedComment == "", "EMPTY OR SPACES",
        "HAS TEXT"
    )
```

TRIM loại bỏ khoảng trắng thông thường ở đầu/cuối và rút gọn các chuỗi khoảng trắng. Ký tự khoảng trắng không ngắt dòng (NBSP) hoặc ký tự Unicode đặc biệt có thể cần xử lý ở Power Query/nguồn dữ liệu. Không giả định TRIM làm sạch mọi ký tự trắng.

## 6. COALESCE: thay blank bằng giá trị thay thế có chủ đích

COALESCE(expression1, expression2, ...) trả về biểu thức đầu tiên không phải blank.

Ví dụ:

```dax
Sales Amount Display =
COALESCE ( [Sales Amount], 0 )
```

Nếu [Sales Amount] là blank, measure trả 0. Nếu [Sales Amount] đã là 0, kết quả vẫn là 0. Nếu [Sales Amount] có giá trị khác, giá trị đó được giữ nguyên.

Các ví dụ:

| Biểu thức | Kết quả |
|---|---|
| COALESCE(BLANK(), 0) | 0 |
| COALESCE(0, 99) | 0 |
| COALESCE(125, 99) | 125 |
| COALESCE("", "Chưa có") | "" |
| COALESCE(BLANK(), BLANK(), 99) | 99 |

Chuỗi rỗng là một giá trị Text không blank nên COALESCE không tự thay nó bằng "Chưa có". Nếu cần xử lý cả chuỗi rỗng, hãy kiểm tra và chuẩn hóa riêng.

### 6.1. COALESCE và IF(ISBLANK(...))

Hai cách sau tương đương khi chỉ cần thay blank bằng 0:

```dax
Sales Amount Zero =
COALESCE ( [Sales Amount], 0 )
```

```dax
Sales Amount Zero Alternative =
IF (
    ISBLANK ( [Sales Amount] ),
    0,
    [Sales Amount]
)
```

COALESCE ngắn gọn khi có nhiều giá trị thay thế dự phòng. IF hữu ích khi cần nhánh xử lý phức tạp hơn.

### 6.2. Không thay blank bằng 0 một cách máy móc

COALESCE([Sales Amount], 0) làm hai tình huống sau cùng hiển thị số 0:

- Không có dòng Fact trong filter context.
- Có dòng Fact nhưng mọi giá trị tiền đều blank.

Nếu hai tình huống này khác nhau về nghiệp vụ, hãy giữ measure gốc và dùng thêm measure đếm dòng để phân loại. Chỉ tạo measure hiển thị zero khi người dùng báo cáo thực sự cần quy ước đó.

## 7. Phân biệt không có dòng, có dòng nhưng thiếu giá trị và tổng bằng 0

Đây là ví dụ quan trọng nhất khi xây dựng KPI doanh thu.

Giả sử FactSales có các dòng:

| Product | SalesLineID | NetAmountVnd |
|---|---|---:|
| A | A-01 | 100.000 |
| A | A-02 | 0 |
| B | B-01 | BLANK |
| D | D-01 | 50.000 |
| D | D-02 | -50.000 |

Sản phẩm C không có dòng giao dịch trong FactSales ở kỳ đang xem.

| Sản phẩm | Số dòng Fact | Số giá trị tiền không blank | Tổng tiền | Ý nghĩa |
|---|---:|---:|---:|---|
| A | 2 | 2 | 100.000 | Có hai dòng, trong đó một dòng có giá trị bằng 0 |
| B | 1 | 0 | BLANK | Có dòng giao dịch nhưng thiếu giá trị tiền |
| C | 0 | 0 | BLANK | Không có dòng giao dịch |
| D | 2 | 2 | 0 | Có dữ liệu; giá trị dương và âm triệt tiêu nhau |

Chỉ nhìn [Sales Amount] thì B và C đều có thể trả blank. Chỉ nhìn tổng tiền thì A và D có giá trị số, nhưng tổng của D bằng 0 dù có hai dòng giao dịch.

### 7.1. Các measure nền

```dax
Sales Amount =
SUM ( FactSales[NetAmountVnd] )
```

```dax
Sales Rows =
COUNTROWS ( FactSales )
```

```dax
Nonblank Amount Rows =
COUNT ( FactSales[NetAmountVnd] )
```

COUNT phù hợp ở đây vì NetAmountVnd là cột số; nó đếm các giá trị số không blank. Nếu cột có kiểu Text, cần dùng phép kiểm tra phù hợp với kiểu dữ liệu thay vì dựa vào COUNT.

```dax
Zero Amount Rows =
COALESCE (
    COUNTROWS (
        FILTER (
            FactSales,
            NOT ISBLANK ( FactSales[NetAmountVnd] )
                && FactSales[NetAmountVnd] == 0
        )
    ),
    0
)
```

Điều kiện NOT ISBLANK kết hợp với == 0 bảo đảm dòng thiếu giá trị không bị đếm nhầm thành dòng có số tiền bằng 0.

### 7.2. Measure phân loại trạng thái

```dax
Sales Result Status =
VAR RowCount =
    COALESCE ( [Sales Rows], 0 )
VAR AmountValue =
    [Sales Amount]
RETURN
    SWITCH (
        TRUE (),
        RowCount = 0, "Không có dòng giao dịch",
        ISBLANK ( AmountValue ), "Có dòng nhưng thiếu giá trị tiền",
        AmountValue == 0, "Tổng giá trị bằng 0",
        "Có giá trị"
    )
```

Measure kiểm tra số dòng trước, sau đó mới kiểm tra tổng tiền. Vì vậy:

- Sản phẩm C trả "Không có dòng giao dịch".
- Sản phẩm B trả "Có dòng nhưng thiếu giá trị tiền".
- Sản phẩm D trả "Tổng giá trị bằng 0".
- Sản phẩm A trả "Có giá trị".

Nếu cần phân biệt tổng bằng 0 do các dòng tiền triệt tiêu với trường hợp có một hoặc nhiều dòng tiền thực sự bằng 0, hãy dùng thêm [Zero Amount Rows] và các measure đếm số giá trị dương/âm.

## 8. BLANK ảnh hưởng thế nào tới hàm tổng hợp?

Không phải mọi hàm tổng hợp đều xử lý blank giống nhau. Hãy hiểu hàm đang đếm dòng, đếm giá trị hay cộng giá trị.

| Hàm | Ý nghĩa | Lưu ý về blank |
|---|---|---|
| SUM(Column) | Cộng các giá trị số | Bỏ qua giá trị blank; kết quả có thể blank khi không có giá trị số phù hợp |
| COUNT(Column) | Đếm giá trị số/ngày không blank | Không đếm blank |
| COUNTA(Column) | Đếm giá trị không blank | Cần lưu ý chuỗi rỗng là Text, không nên dùng thay cho kiểm tra blank |
| COUNTROWS(Table) | Đếm số dòng trong bảng | Trả blank nếu bảng không có dòng |
| DISTINCTCOUNT(Column) | Đếm giá trị khác nhau | Blank có thể được tính là một giá trị riêng |
| COUNTBLANK(Column) | Đếm giá trị blank | Dùng để kiểm tra thiếu dữ liệu; xác minh cách nguồn biểu diễn chuỗi rỗng |

Ví dụ, SUM trả blank không đủ để kết luận không có giao dịch. Có thể có dòng Fact nhưng cột tiền của tất cả các dòng đều blank. Hãy kết hợp [Sales Rows], [Nonblank Amount Rows] và [Missing Amount Rows].

Nếu cần hiển thị số dòng là 0 khi không có bản ghi, có thể tạo:

```dax
Sales Rows Display =
COALESCE ( [Sales Rows], 0 )
```

Giữ [Sales Rows] gốc nếu cần phân biệt blank do không có dòng với giá trị zero đã được chuẩn hóa cho lớp trình bày.

## 9. BLANK trong DIVIDE và các KPI tỷ lệ

DIVIDE là cách an toàn để thực hiện phép chia trong DAX:

```dax
Sales Achievement =
DIVIDE (
    [Actual Sales],
    [Sales Target]
)
```

Nếu mẫu số bằng 0 hoặc blank, DIVIDE trả blank theo mặc định. Có thể truyền kết quả thay thế:

```dax
Sales Achievement Display =
DIVIDE (
    [Actual Sales],
    [Sales Target],
    0
)
```

Chỉ dùng kết quả thay thế 0 khi quy ước nghiệp vụ nói rõ mẫu số bằng 0/không có mục tiêu phải hiển thị 0. Trong nhiều báo cáo, tỷ lệ khi không có mục tiêu là **không xác định** hoặc **không áp dụng**, không phải 0%.

Ví dụ:

| Actual | Target | Ý nghĩa tỷ lệ |
|---:|---:|---|
| 100 | 100 | 100% |
| 0 | 100 | 0% |
| 100 | 0 | Không xác định theo phép chia thông thường |
| 100 | BLANK | Không có mục tiêu để tính |
| BLANK | 100 | Chưa có thực tế được ghi nhận |

Không thay blank bằng 0 ở cả tử số và mẫu số trước khi chia nếu việc đó làm thay đổi ý nghĩa KPI.

## 10. BLANK trong SELECTEDVALUE và điều kiện lọc

SELECTEDVALUE(Column) trả về giá trị khi trong filter context chỉ có đúng một giá trị phân biệt. Nếu không có một giá trị duy nhất (không có giá trị hoặc có nhiều giá trị), hàm trả blank mặc định:

```dax
Selected Product =
SELECTEDVALUE ( DimProduct[ProductName] )
```

Có thể đặt kết quả thay thế:

```dax
Selected Product Label =
SELECTEDVALUE (
    DimProduct[ProductName],
    "Chọn một sản phẩm"
)
```

Thông điệp thay thế không có nghĩa là slicer chắc chắn chưa chọn gì. Có thể người dùng đã chọn nhiều sản phẩm. Nếu cần phân biệt:

```dax
Product Selection Status =
SWITCH (
    TRUE (),
    NOT ISFILTERED ( DimProduct[ProductName] ), "Chưa lọc sản phẩm",
    HASONEVALUE ( DimProduct[ProductName] ), "Một sản phẩm",
    "Nhiều sản phẩm"
)
```

Khi lọc cột số để lấy dòng có giá trị zero, hãy dùng strict equality:

```dax
Zero Amount Rows =
CALCULATE (
    COUNTROWS ( FactSales ),
    FactSales[NetAmountVnd] == 0
)
```

Nếu dùng FactSales[NetAmountVnd] = 0, blank có thể được coi như zero trong phép so sánh. Với kiểm soát chất lượng, cách kết hợp NOT ISBLANK và == 0 ở phần trước làm ý định rõ ràng hơn.

## 11. Chọn cách hiển thị trên visual

Không có một quy tắc duy nhất cho mọi KPI. Cách hiển thị phụ thuộc ý nghĩa kinh doanh và câu hỏi người dùng đang cần trả lời.

| Tình huống | Cách hiển thị thường phù hợp | Lý do |
|---|---|---|
| Số lượng tồn kho thực tế bằng 0 | 0 | Hàng đã hết là trạng thái kinh doanh có ý nghĩa |
| Doanh thu có giao dịch và tổng bằng 0 | 0 | Kết quả tính được bằng 0 |
| Không có giao dịch trong kỳ | BLANK hoặc 0 theo định nghĩa KPI | Không có dòng phát sinh; cần thống nhất cách diễn giải |
| Có giao dịch nhưng thiếu số tiền | BLANK kèm chỉ báo chất lượng | Không được hiểu là doanh thu bằng 0 |
| Không có mục tiêu để tính tỷ lệ hoàn thành | BLANK hoặc N/A | Không có mẫu số hợp lệ |
| Chưa chọn đúng một sản phẩm | Thông điệp hướng dẫn | BLANK đơn thuần có thể khó hiểu |

### 11.1. Card

Card doanh thu có thể hiển thị 0 nếu người dùng cần biết không phát sinh doanh thu trong kỳ. Nhưng nếu blank có nghĩa nguồn chưa tải hoặc chưa có dữ liệu, nên hiển thị trạng thái riêng.

Có thể dùng measure text dành riêng cho card:

```dax
Sales Card Label =
VAR RowCount =
    COALESCE ( [Sales Rows], 0 )
VAR AmountValue =
    [Sales Amount]
RETURN
    SWITCH (
        TRUE (),
        RowCount = 0, "Chưa có giao dịch",
        ISBLANK ( AmountValue ), "Thiếu dữ liệu tiền",
        FORMAT ( AmountValue, "#,##0" ) & " VND"
    )
```

Measure trên trả Text để trình bày. Không dùng nó trong phép cộng, biểu đồ số hoặc tính toán KPI khác.

### 11.2. Table và Matrix

Trong Table/Matrix, blank có thể tạo ô trống khó hiểu. Có thể thêm một cột/measure trạng thái để giải thích:

- Không có dòng Fact.
- Có dòng nhưng giá trị chưa ghi nhận.
- Giá trị bằng 0.
- Có giá trị bình thường.

Tùy cấu hình visual, danh mục không có dữ liệu có thể không xuất hiện. Tùy chọn **Show items with no data** có thể giúp hiển thị các thành viên dimension không có fact, nhưng cần kiểm tra quan hệ và tác động tới số lượng dòng.

### 11.3. Chart

Trong biểu đồ, blank thường giúp tránh vẽ một điểm như thể giá trị đã được đo. Nếu đổi mọi blank thành 0, đường biểu diễn có thể tụt về 0 tại những kỳ không có dữ liệu và gây hiểu sai xu hướng.

Chỉ dùng zero khi kỳ đó thực sự có ý nghĩa là không phát sinh hoặc KPI quy định hiển thị 0. Với khoảng thời gian không có dữ liệu, có thể giữ khoảng trống và bổ sung trạng thái dữ liệu.

## 12. Giữ measure số và measure trình bày riêng biệt

Một nguyên tắc quan trọng: **measure dùng tính toán nên giữ kiểu số; measure hiển thị mới chuyển sang Text nếu cần thông điệp**.

Measure số:

```dax
Sales Amount =
SUM ( FactSales[NetAmountVnd] )
```

Measure thay blank bằng zero theo quy ước hiển thị:

```dax
Sales Amount Display =
COALESCE ( [Sales Amount], 0 )
```

Measure text:

```dax
Sales Amount Message =
VAR AmountValue = [Sales Amount]
RETURN
    IF (
        ISBLANK ( AmountValue ),
        "Chưa có dữ liệu",
        FORMAT ( AmountValue, "#,##0" ) & " VND"
    )
```

FORMAT trả về Text. Sau khi chuyển thành Text, measure không còn phù hợp để dùng làm trục số hoặc đầu vào cho phép tính tiếp theo. Hãy giữ [Sales Amount] để tính toán và dùng [Sales Amount Message] ở nơi cần thông điệp.

### 12.1. Định dạng số để trình bày zero

Nếu chỉ muốn hiển thị số 0 thành dấu gạch ngang mà vẫn giữ measure là số, có thể dùng custom format string có ba phần: số dương; số âm; số 0.

Ví dụ:

```text
#,##0;(#,##0);-
```

Định dạng này hiển thị số dương bình thường, số âm trong ngoặc và số 0 thành dấu gạch ngang. Giá trị bên trong vẫn là số 0, có thể tiếp tục tính toán và sắp xếp số học. Cách hiển thị phụ thuộc locale và thiết lập định dạng của model.

Blank vẫn là blank; format string không thay thế blank bằng zero. Nếu muốn hiển thị trạng thái "Không có dữ liệu", dùng measure/visual riêng.

## 13. Làm sạch chuỗi rỗng từ nguồn

Chuỗi rỗng thường gây khó khăn trong phân tích văn bản vì ô nhìn trống nhưng không phải blank. Nên thống nhất quy tắc từ tầng dữ liệu:

1. Giữ giá trị raw để truy vết khi cần.
2. Phân biệt null với chuỗi rỗng.
3. Trim khoảng trắng theo quy tắc đã thống nhất.
4. Chuẩn hóa NBSP/ký tự đặc biệt nếu nguồn có thể phát sinh.
5. Chuyển chuỗi rỗng thành null nếu nghiệp vụ coi hai trạng thái đó cùng mang nghĩa thiếu dữ liệu.
6. Nếu chuỗi rỗng có ý nghĩa riêng, giữ nó và gắn trạng thái riêng.

Ví dụ Power Query cho cột Text:

```powerquery
NormalizedComment =
    Table.TransformColumns(
        Source,
        {
            {
                "Comment",
                each
                    if _ = null then
                        null
                    else
                        let
                            CleanText =
                                Text.Trim(
                                    Text.Replace(
                                        Text.Clean(_),
                                        Character.FromNumber(160),
                                        " "
                                    )
                                )
                        in
                            if CleanText = "" then null else CleanText,
                type nullable text
            }
        }
    )
```

Đoạn M trên chuyển null và chuỗi rỗng/chuỗi chỉ có khoảng trắng thành null sau chuẩn hóa. Chỉ áp dụng nếu chính sách dữ liệu xác nhận các trường hợp đó cùng mang nghĩa thiếu nội dung. Nếu chuỗi rỗng là một trạng thái nghiệp vụ riêng, hãy giữ trạng thái và không gộp chúng.

## 14. Các lỗi thường gặp khi xử lý BLANK

| Lỗi | Hậu quả | Cách sửa |
|---|---|---|
| Dùng [Measure] = 0 để tìm zero | Blank có thể bị phân loại như zero | Dùng ISBLANK và == 0 |
| Dùng COALESCE ở mọi measure | Không còn phân biệt không có dữ liệu và kết quả bằng 0 | Chỉ thay blank ở KPI có quy ước rõ |
| Cho rằng chuỗi rỗng là BLANK | Bỏ sót chuỗi rỗng trong kiểm tra văn bản | Dùng ISBLANK và == "" riêng |
| Dùng FORMAT cho measure chính | Kết quả thành Text, khó tính toán và sắp xếp số | Giữ measure số, tạo measure label riêng |
| Chỉ nhìn SUM để kết luận có giao dịch | Không phân biệt không có dòng và mọi giá trị đều blank | Kết hợp COUNTROWS và COUNT |
| Dùng DIVIDE(..., ..., 0) cho mọi tỷ lệ | Mẫu số không hợp lệ bị hiển thị thành 0% | Chọn alternate result theo định nghĩa KPI |
| Đếm zero bằng điều kiện = 0 | Có thể đếm nhầm blank | Dùng NOT ISBLANK cùng == 0 |
| Chỉ ẩn nhóm (Blank) trên visual | Che vấn đề chất lượng dữ liệu | Thống kê nguyên nhân và giá trị bị ảnh hưởng |
| Chuẩn hóa chuỗi rỗng mà không giữ ý nghĩa nguồn | Có thể làm mất trạng thái hợp lệ | Thống nhất quy tắc với chủ dữ liệu |

## 15. Bài thực hành độc lập: phân biệt ba trạng thái trong KPI doanh thu

**Tình huống giả định riêng:** nhóm BI xây dựng báo cáo doanh thu theo sản phẩm cho tháng 12/2026. FactSales có grain một dòng cho mỗi dòng bán hàng. NetAmountVnd là cột số nguyên, có thể null nếu nguồn chưa ghi nhận giá trị. Một sản phẩm không xuất hiện trong FactSales nghĩa là không có dòng giao dịch trong kỳ. Một dòng có NetAmountVnd = 0 là giao dịch đã ghi nhận với giá trị bằng 0.

### 15.1. Dữ liệu đầu vào

| Product | SalesLineID | NetAmountVnd |
|---|---|---:|
| A | A-01 | 100.000 |
| A | A-02 | 0 |
| B | B-01 | null |
| D | D-01 | 50.000 |
| D | D-02 | -50.000 |

Danh mục sản phẩm có A, B, C và D. Sản phẩm C không có dòng nào trong FactSales trong kỳ.

### 15.2. Yêu cầu

1. Viết measure [Sales Amount] bằng SUM.
2. Viết measure [Sales Rows] bằng COUNTROWS và measure hiển thị số dòng bằng COALESCE.
3. Viết measure đếm số dòng có giá trị tiền không blank.
4. Viết measure đếm số dòng có tiền đúng bằng 0, loại blank khỏi điều kiện.
5. Viết measure trạng thái phân biệt không có dòng, có dòng nhưng thiếu tiền, tổng bằng 0 và có giá trị.
6. Giải thích vì sao B và C có thể cùng cho [Sales Amount] là blank nhưng mang ý nghĩa khác nhau.
7. Giải thích vì sao D có tổng bằng 0 dù không có dòng nào mang giá trị tiền bằng 0.
8. Tạo một measure text để hiển thị thông điệp trên card; giữ measure số riêng cho biểu đồ và phép tính.
9. Nêu trường hợp nào doanh nghiệp nên hiển thị blank và trường hợp nào nên hiển thị zero.
10. Nếu một cột Comment có giá trị BLANK(), "", "   " và "Đã xác nhận", hãy mô tả cách phân loại chúng.

### 15.3. Gợi ý tự đối chiếu

| Product | Sales Rows | Nonblank Amount Rows | Zero Amount Rows | Sales Amount |
|---|---:|---:|---:|---:|
| A | 2 | 2 | 1 | 100.000 |
| B | 1 | 0 | 0 | BLANK |
| C | 0 | 0 | 0 | BLANK |
| D | 2 | 2 | 0 | 0 |

Tổng giá trị có thể cộng được từ các dòng là:

```text
100.000 + 0 + 50.000 - 50.000
= 100.000 VND
```

B có một dòng fact nhưng giá trị tiền bị thiếu. C không có dòng fact. D có hai giá trị số triệt tiêu nhau nên tổng bằng 0, nhưng không có dòng nào có amount đúng bằng 0.

Với Comment:

- BLANK() là giá trị blank.
- "" là chuỗi rỗng nếu model giữ riêng trạng thái này.
- "   " là chuỗi có khoảng trắng; cần trim trước khi phân loại.
- "Đã xác nhận" là nội dung văn bản có giá trị.

## 16. Checklist trước khi công bố KPI

- [ ] Đã xác định rõ ý nghĩa nghiệp vụ của BLANK, zero và chuỗi rỗng.
- [ ] Đã kiểm tra cách nguồn và connector đưa null/empty text vào model.
- [ ] Không dùng = 0 thay cho ISBLANK.
- [ ] Dùng == 0 khi cần so sánh nghiêm ngặt với số 0.
- [ ] Blank được kiểm tra trước khi phân loại zero.
- [ ] Đã phân biệt không có dòng Fact với có dòng nhưng giá trị số bị thiếu.
- [ ] Đã phân biệt tổng bằng 0 do giá trị thực với tổng bằng 0 do triệt tiêu dương/âm.
- [ ] COALESCE chỉ được dùng khi quy ước KPI cho phép thay blank.
- [ ] Measure số được giữ riêng với measure text dùng FORMAT.
- [ ] Tỷ lệ dùng DIVIDE có quy tắc rõ cho mẫu số zero/blank.
- [ ] Visual không hiển thị zero giả cho kỳ không có dữ liệu.
- [ ] Blank và Unknown được thống kê thay vì bị ẩn để che ngoại lệ.
- [ ] Chuỗi rỗng và chuỗi chỉ có khoảng trắng được xử lý theo quy tắc dữ liệu.
- [ ] Đã đối chiếu số dòng, số giá trị không blank và tổng KPI với nguồn.

**Kết luận:** BLANK, số 0 và chuỗi rỗng mang ý nghĩa khác nhau trong DAX. Hãy dùng ISBLANK để kiểm tra blank, == để so sánh nghiêm ngặt và COALESCE khi có chủ đích thay blank. Kết hợp số dòng, số giá trị có mặt và tổng KPI giúp phân biệt không có dữ liệu, dữ liệu thiếu và kết quả bằng 0. Giữ measure số cho tính toán, còn thông điệp trình bày nên được thiết kế riêng theo ngữ nghĩa kinh doanh.
