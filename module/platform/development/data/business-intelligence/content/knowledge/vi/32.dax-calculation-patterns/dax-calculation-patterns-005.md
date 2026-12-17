# Dùng SELECTEDVALUE cho lựa chọn đơn, nhiều lựa chọn và trạng thái không lọc

## Mục tiêu học tập

Sau bài học này, người học có thể:

1. Giải thích cách `SELECTEDVALUE` lấy một giá trị duy nhất trong filter context.
2. Phân biệt một giá trị duy nhất, nhiều giá trị và trường hợp không có một giá trị duy nhất.
3. Dùng đối số `alternateResult` để hiển thị nhãn thay thế phù hợp.
4. Kết hợp `HASONEVALUE`, `ISFILTERED` và `ISCROSSFILTERED` để mô tả trạng thái bộ lọc.
5. Tạo tiêu đề động và measure điều khiển lựa chọn trong báo cáo.
6. Tránh nhầm lẫn giữa số mục người dùng bấm trên slicer và số giá trị phân biệt trong filter context của mô hình **BUSINESS_INTELLIGENCE**.

## 1. SELECTEDVALUE giải quyết vấn đề gì?

Trong báo cáo BI, một người quản lý có thể chọn một danh mục sản phẩm trên slicer và muốn tiêu đề hiển thị đúng danh mục đang xem. Khi chỉ có một danh mục trong filter context, measure có thể lấy tên danh mục đó. Nhưng khi người dùng chọn nhiều danh mục hoặc không lọc danh mục, measure cần một kết quả thay thế dễ hiểu.

Trong module **BUSINESS_INTELLIGENCE**, người học xây dựng hệ thống báo cáo phục vụ quyết định kinh doanh: chuẩn hóa chỉ số, lập mô hình dữ liệu, thiết kế bảng tính và bảng điều khiển, kiểm tra số liệu và tổ chức cập nhật với Excel, Power BI, Tableau hoặc Looker. SELECTEDVALUE giúp báo cáo phản hồi rõ ràng với lựa chọn và trạng thái bộ lọc của người dùng.

`SELECTEDVALUE` được thiết kế cho tình huống này. Hàm trả về giá trị của cột khi filter context hiện tại có đúng **một giá trị phân biệt**. Nếu có không hoặc nhiều hơn một giá trị phân biệt, hàm trả về kết quả thay thế; nếu không khai báo kết quả thay thế, hàm trả về BLANK.

Cú pháp:

~~~dax
SELECTEDVALUE(
    <columnName>,
    [<alternateResult>]
)
~~~

- `columnName` là một cột, không phải biểu thức tùy ý.
- `alternateResult` là giá trị trả về khi filter context không có đúng một giá trị phân biệt.
- Nếu bỏ qua `alternateResult`, kết quả thay thế mặc định là BLANK.

Ví dụ:

~~~dax
Selected Category =
    SELECTEDVALUE(
        Products[Category],
        "Nhiều hoặc chưa chọn một danh mục"
    )
~~~

Khi chỉ có Beverage trong filter context, measure trả về `Beverage`. Khi có cả Beverage và Accessories, measure trả về thông báo thay thế.

## 2. Dữ liệu mẫu và mô hình

Giả sử báo cáo có hai bảng:

**Products**

| ProductID | ProductName | Category |
|---|---|---|
| P01 | Coffee 100g | Beverage |
| P02 | Green Tea 100g | Beverage |
| P03 | Ceramic Mug | Accessories |
| P04 | Coffee Grinder | Accessories |

**Sales**

| SalesLineID | ProductID | Quantity | UnitPrice | Discount |
|---|---|---:|---:|---:|
| SL001 | P01 | 2 | 100.000 | 10.000 |
| SL002 | P02 | 1 | 80.000 | 0 |
| SL003 | P03 | 2 | 150.000 | 0 |
| SL004 | P01 | 1 | 100.000 | 0 |
| SL005 | P04 | 1 | 500.000 | 50.000 |

Products có một dòng cho mỗi ProductID. Sales có một dòng cho mỗi dòng hàng. Quan hệ một-nhiều được thiết lập từ `Products[ProductID]` sang `Sales[ProductID]`, hướng lọc Single.

Measure doanh thu:

~~~dax
Net Sales =
    SUMX(
        Sales,
        Sales[Quantity] * Sales[UnitPrice] - Sales[Discount]
    )
~~~

Kết quả đối soát:

- Beverage: 190.000 + 80.000 + 100.000 = **370.000 VND**.
- Accessories: 300.000 + 450.000 = **750.000 VND**.
- Tổng doanh thu: **1.120.000 VND**.

Khi slicer dùng `Products[Category]`, bộ lọc truyền qua quan hệ tới Sales. Measure `Net Sales` phản hồi theo filter context; measure `SELECTEDVALUE` đọc giá trị danh mục trong cùng ngữ cảnh đó.

## 3. SELECTEDVALUE hoạt động theo số giá trị phân biệt

### 3.1. Một giá trị phân biệt

Khi filter context chỉ còn một giá trị Category là Beverage:

~~~dax
Selected Category =
    SELECTEDVALUE(Products[Category])
~~~

Kết quả là `Beverage`.

Điều này có thể xảy ra vì:

- Người dùng chọn Beverage trong slicer Category.
- Filter pane đặt Category = Beverage.
- Visual có một hàng Beverage.
- Một bộ lọc khác, ví dụ ProductName = Coffee 100g, gián tiếp làm Category còn đúng Beverage.

Điểm quan trọng: SELECTEDVALUE không kiểm tra người dùng đã bấm đúng một mục trên slicer hay chưa. Nó kiểm tra cột có đúng một giá trị phân biệt trong filter context hiện tại hay không.

### 3.2. Nhiều giá trị phân biệt

Nếu filter context có cả Beverage và Accessories:

~~~dax
Selected Category =
    SELECTEDVALUE(
        Products[Category],
        "Nhiều danh mục"
    )
~~~

Kết quả là `Nhiều danh mục`.

Khi người dùng chọn hai danh mục trong slicer, có hai giá trị phân biệt nên hàm trả về alternateResult. Nếu slicer cho phép chọn nhiều sản phẩm nhưng các sản phẩm đều thuộc Beverage, cột Category vẫn chỉ có một giá trị phân biệt; SELECTEDVALUE vẫn trả về Beverage.

### 3.3. Không có bộ lọc trực tiếp

Khi không có bộ lọc nào giới hạn Category và cả hai danh mục đều tồn tại, SELECTEDVALUE không tìm thấy đúng một giá trị phân biệt. Nếu khai báo alternateResult, hàm trả về kết quả đó; nếu không, hàm trả về BLANK.

Tuy nhiên, không nên kết luận rằng “không lọc” luôn làm SELECTEDVALUE trả về alternateResult. Một bộ lọc khác có thể làm cột Category chỉ còn một giá trị. Ví dụ chọn ProductName = Coffee 100g có thể làm Category còn Beverage; SELECTEDVALUE lúc đó trả về Beverage dù người dùng không lọc trực tiếp cột Category.

### 3.4. Bảng hành vi

| Filter context trên Products[Category] | Số giá trị phân biệt | SELECTEDVALUE không có alternateResult | Có alternateResult `"Nhiều hoặc chưa chọn"` |
|---|---:|---|---|
| Chỉ Beverage | 1 | Beverage | Beverage |
| Chỉ Accessories | 1 | Accessories | Accessories |
| Beverage và Accessories | 2 | BLANK | Nhiều hoặc chưa chọn |
| Không giới hạn, cả hai danh mục đều hiện diện | 2 | BLANK | Nhiều hoặc chưa chọn |
| Một giá trị danh mục BLANK duy nhất | 1 | BLANK | BLANK |

Trường hợp cuối rất dễ nhầm: nếu giá trị duy nhất của cột thực sự là BLANK, SELECTEDVALUE trả về BLANK. Kết quả BLANK không tự nói rằng nguyên nhân là không lọc, nhiều giá trị hay một giá trị rỗng.

## 4. SELECTEDVALUE và HASONEVALUE

SELECTEDVALUE có thể được hiểu qua biểu thức tương đương:

~~~dax
Selected Category (Explicit) =
    IF(
        HASONEVALUE(Products[Category]),
        VALUES(Products[Category]),
        "Nhiều hoặc chưa chọn một danh mục"
    )
~~~

`HASONEVALUE` trả về TRUE khi cột có đúng một giá trị phân biệt trong filter context. `VALUES` trả về tập giá trị hiện có; trong nhánh TRUE của IF, tập này chỉ có một giá trị nên được dùng làm kết quả scalar.

Vì vậy, cách viết ngắn:

~~~dax
Selected Category =
    SELECTEDVALUE(
        Products[Category],
        "Nhiều hoặc chưa chọn một danh mục"
    )
~~~

thường dễ đọc và ít lặp hơn. Dùng phiên bản tường minh khi cần dạy hoặc kiểm tra riêng điều kiện HASONEVALUE.

### 4.1. SELECTEDVALUE không kiểm tra nguồn tạo ra bộ lọc

Giả sử không có slicer Category, nhưng người dùng chọn ProductName = Coffee 100g. Quan hệ và filter context làm Products chỉ còn sản phẩm P01; cột Category chỉ còn Beverage.

Khi đó:

- `HASONEVALUE(Products[Category])` trả về TRUE.
- `SELECTEDVALUE(Products[Category])` trả về Beverage.
- `ISFILTERED(Products[Category])` có thể trả về FALSE vì Category không bị lọc trực tiếp.
- `ISCROSSFILTERED(Products[Category])` trả về TRUE vì Category bị giới hạn qua bộ lọc trên cột khác trong cùng bảng.

Điều này cho thấy SELECTEDVALUE trả lời câu hỏi **“còn đúng một giá trị nào trong ngữ cảnh hiện tại?”**, không trả lời **“người dùng đã chọn giá trị này trực tiếp trên slicer nào?”**.

## 5. Phân biệt không lọc, lọc trực tiếp và lọc gián tiếp

Ba hàm thường phối hợp:

| Hàm | Câu hỏi | Ý nghĩa |
|---|---|---|
| `HASONEVALUE(Column)` | Có đúng một giá trị phân biệt không? | Kiểm tra số lượng giá trị trong filter context |
| `ISFILTERED(Column)` | Cột có bị lọc trực tiếp không? | Nhận biết bộ lọc trực tiếp trên cột/bảng |
| `ISCROSSFILTERED(Column)` | Cột có bị giới hạn bởi bộ lọc trực tiếp hoặc truyền qua quan hệ/cột khác không? | Nhận biết ảnh hưởng của filter propagation |

Ví dụ measure mô tả trạng thái Category:

~~~dax
Category Filter State =
VAR CategoryValue =
    SELECTEDVALUE(Products[Category])
VAR HasOneCategory =
    HASONEVALUE(Products[Category])
RETURN
    SWITCH(
        TRUE(),
        HasOneCategory && ISBLANK(CategoryValue),
            "Một giá trị danh mục trống",
        HasOneCategory,
            "Một danh mục: " & CategoryValue,
        ISFILTERED(Products[Category]),
            "Có lọc trực tiếp nhưng không còn đúng một danh mục",
        ISCROSSFILTERED(Products[Category]),
            "Danh mục bị giới hạn qua bộ lọc liên quan",
        "Không có bộ lọc danh mục"
    )
~~~

Đọc kết quả:

- **Một danh mục:** chỉ còn một giá trị phân biệt, bất kể bộ lọc đến từ slicer Category hay từ cột khác.
- **Có lọc trực tiếp nhưng không còn đúng một danh mục:** Category bị lọc trực tiếp nhưng có nhiều giá trị hoặc không còn giá trị phù hợp.
- **Danh mục bị giới hạn qua bộ lọc liên quan:** không có lọc trực tiếp trên Category, nhưng một cột/bảng khác làm tập Category bị thu hẹp.
- **Không có bộ lọc danh mục:** không có lọc trực tiếp hoặc lọc chéo được nhận diện trên Category.

Nếu Category có một giá trị BLANK duy nhất, nhánh đầu tiên giúp phân biệt nó với trường hợp nhiều giá trị hoặc không lọc. Nếu dữ liệu không có blank category, có thể bỏ nhánh đó.

### 5.1. Ma trận tình huống

| Tình huống | HASONEVALUE | ISFILTERED | ISCROSSFILTERED | SELECTEDVALUE |
|---|---|---|---|---|
| Chọn trực tiếp Beverage | TRUE | TRUE | TRUE | Beverage |
| Chọn trực tiếp cả hai danh mục | FALSE | TRUE | TRUE | Alternate result |
| Không lọc Category, không có lọc liên quan | FALSE nếu có nhiều danh mục | FALSE | FALSE | Alternate result |
| Chọn ProductName làm Category chỉ còn Beverage | TRUE | FALSE trên Category | TRUE | Beverage |
| Chỉ còn một giá trị Category là BLANK | TRUE | Tùy nguồn lọc | Tùy nguồn lọc | BLANK |

Các cờ lọc phản ánh filter context của truy vấn, không phải trạng thái đồ họa tuyệt đối của slicer. Ví dụ nút **Select all** có thể được Power BI xử lý như không đặt bộ lọc rõ ràng. Nếu giao diện không áp dụng filter khi tất cả giá trị được chọn, DAX không thể phân biệt hành động bấm Select all với trạng thái không lọc chỉ từ SELECTEDVALUE.

## 6. Tạo tiêu đề động cho báo cáo

Tiêu đề động giúp người đọc hiểu visual đang hiển thị một danh mục hay nhiều danh mục.

~~~dax
Sales Title =
VAR CategoryValue =
    SELECTEDVALUE(Products[Category])
RETURN
    SWITCH(
        TRUE(),
        HASONEVALUE(Products[Category]) && ISBLANK(CategoryValue),
            "Doanh thu - Danh mục trống",
        HASONEVALUE(Products[Category]),
            "Doanh thu - " & CategoryValue,
        ISFILTERED(Products[Category]),
            "Doanh thu - Nhiều danh mục được lọc",
        ISCROSSFILTERED(Products[Category]),
            "Doanh thu - Danh mục bị giới hạn bởi bộ lọc liên quan",
        "Doanh thu - Tất cả danh mục"
    )
~~~

Trong Power BI Desktop:

1. Chọn visual cần đặt tiêu đề.
2. Mở Format visual → General → Title.
3. Bật Title.
4. Chọn nút **fx** bên cạnh Title text.
5. Chọn Format style là Field value.
6. Chọn measure `[Sales Title]`.
7. Xác nhận và thử thay đổi slicer.

Kiểm tra ít nhất bốn trạng thái:

- Chọn Beverage: `Doanh thu - Beverage`.
- Chọn Accessories: `Doanh thu - Accessories`.
- Chọn cả hai: `Doanh thu - Nhiều danh mục được lọc`.
- Xóa lọc Category: `Doanh thu - Tất cả danh mục`, nếu không còn bộ lọc liên quan.

Nếu một slicer ProductName đang làm Category chỉ còn Beverage, tiêu đề hiển thị Beverage dù Category không được lọc trực tiếp. Đây là hành vi đúng theo filter context.

## 7. Dùng SELECTEDVALUE để điều khiển measure

Một mẫu hữu ích khác là tạo bảng lựa chọn không có relationship tới fact. Người dùng chọn chỉ số muốn xem; measure đọc lựa chọn bằng SELECTEDVALUE rồi chuyển sang measure tương ứng.

### 7.1. Tạo bảng lựa chọn

Tạo calculated table:

~~~dax
Metric Selector =
    DATATABLE(
        "Metric", STRING,
        {
            {"Net Sales"},
            {"Order Count"}
        }
    )
~~~

Không tạo relationship từ Metric Selector tới Sales hoặc Products. Đây là **disconnected table**; slicer của nó chỉ cung cấp giá trị để measure đọc.

Tạo measure đếm dòng hàng:

~~~dax
Sales Line Count =
    COUNTROWS(Sales)
~~~

Để đếm đơn hàng duy nhất, dùng:

~~~dax
Distinct Orders =
    DISTINCTCOUNT(Sales[OrderID])
~~~

Tạo measure đọc lựa chọn:

~~~dax
Selected Metric =
    SELECTEDVALUE(
        'Metric Selector'[Metric],
        "Chọn đúng một chỉ số"
    )
~~~

Tạo measure kết quả:

~~~dax
Metric Value =
    SWITCH(
        [Selected Metric],
        "Net Sales", [Net Sales],
        "Order Count", [Distinct Orders],
        BLANK()
    )
~~~

Đưa `Metric Selector[Metric]` vào slicer và `[Metric Value]` vào Card:

- Chọn Net Sales: Card hiển thị 1.120.000 VND trong phạm vi toàn bộ dữ liệu.
- Chọn Order Count: Card hiển thị 4 đơn hàng duy nhất trong bộ dữ liệu mẫu.
- Chọn cả hai hoặc không chọn: measure Selected Metric trả về thông báo; Metric Value trả về BLANK.

Lưu ý: trong ví dụ này Sales có năm dòng hàng nhưng chỉ có bốn OrderID duy nhất vì O001 có hai dòng. Distinct Orders đếm đơn duy nhất; Sales Line Count đếm dòng hàng.

### 7.2. Vì sao cần alternateResult rõ ràng?

Nếu bỏ alternateResult:

~~~dax
Selected Metric =
    SELECTEDVALUE('Metric Selector'[Metric])
~~~

Khi không có đúng một lựa chọn, measure trả về BLANK. Khi dùng trong SWITCH, các nhánh không khớp có thể khiến kết quả trống mà người xem không biết cần thao tác gì.

Với alternateResult là `"Chọn đúng một chỉ số"`, trạng thái không có lựa chọn đơn được thể hiện rõ. Đây là lựa chọn giao diện có chủ đích; nếu muốn mặc định Net Sales khi không chọn, có thể dùng `"Net Sales"` làm alternateResult, nhưng khi người dùng chọn nhiều chỉ số, hệ thống cũng sẽ rơi về Net Sales. Hãy chọn hành vi phù hợp với yêu cầu báo cáo.

## 8. Chọn alternateResult đúng kiểu dữ liệu

Alternate result nên có kiểu tương thích với cột được truyền vào SELECTEDVALUE.

Ví dụ cột văn bản:

~~~dax
Selected Category =
    SELECTEDVALUE(
        Products[Category],
        "Nhiều danh mục"
    )
~~~

Ví dụ cột số:

~~~dax
Selected Discount Rate =
    SELECTEDVALUE(
        Scenario[DiscountRate],
        0
    )
~~~

Nếu không có lựa chọn đơn, measure số trên trả về 0. Chỉ dùng 0 khi nghiệp vụ thực sự muốn hiểu trạng thái đó là không có tỷ lệ chiết khấu. Nếu 0 có thể bị hiểu nhầm là giá trị đã chọn, dùng BLANK hoặc tạo một measure nhãn riêng.

Không dùng chuỗi thông báo như `"Nhiều lựa chọn"` làm alternateResult cho cột số hoặc ngày. Hãy giữ kết quả cùng kiểu dữ liệu và tạo measure văn bản riêng nếu cần thông báo cho người dùng.

### 8.1. Giá trị BLANK thực sự

Nếu filter context chỉ còn một giá trị và giá trị đó là BLANK, SELECTEDVALUE trả về BLANK chứ không trả về alternateResult. Muốn phân biệt:

- Không có đúng một giá trị phân biệt.
- Có đúng một giá trị phân biệt nhưng giá trị ấy là BLANK.

hãy kết hợp HASONEVALUE và ISBLANK như measure trạng thái ở mục 5.

Trong mô hình có khóa ngoại không khớp, Power BI có thể tạo blank member ở phía dimension. Vì vậy, Category hoặc ProductName có thể có giá trị BLANK trong filter context. Nên kiểm tra chất lượng khóa và quyết định cách hiển thị blank member thay vì tự động coi BLANK là “không chọn”.

## 9. Những giới hạn và lỗi thường gặp

| Lỗi hoặc hiểu nhầm | Vì sao xảy ra | Cách xử lý |
|---|---|---|
| Nghĩ SELECTEDVALUE đếm số mục được bấm trên slicer | Hàm đếm giá trị phân biệt trong filter context | Kiểm tra cột và ngữ cảnh; dùng ISFILTERED/ISCROSSFILTERED khi cần nhận diện nguồn lọc |
| Nghĩ không có lọc trực tiếp luôn trả alternateResult | Bộ lọc từ cột khác có thể làm cột chỉ còn một giá trị | Kiểm tra HASONEVALUE trước; dùng ISCROSSFILTERED để nhận biết lọc gián tiếp |
| Dùng alternateResult khác kiểu | Cột số/ngày nhưng fallback là text | Giữ kiểu tương thích; tạo measure nhãn riêng |
| Coi BLANK luôn là nhiều lựa chọn | Một giá trị duy nhất có thể chính là BLANK | Kết hợp HASONEVALUE và ISBLANK |
| Chọn nhiều sản phẩm nhưng SELECTEDVALUE(Category) vẫn trả Beverage | Các sản phẩm có thể cùng thuộc một Category | Hiểu rằng hàm xét distinct Category, không xét số sản phẩm |
| Slicer Select all không được nhận diện như multi-select | Giao diện có thể bỏ bộ lọc khi tất cả giá trị được chọn | Không suy ra thao tác UI chỉ từ SELECTEDVALUE |
| Measure trả BLANK trong Card | Không có đúng một giá trị và chưa khai báo alternateResult | Thêm fallback hoặc measure trạng thái |
| Dùng SELECTEDVALUE trong calculated column để đọc lựa chọn slicer | Calculated column được tính khi refresh, không theo slicer | Dùng measure cho lựa chọn tương tác |

SELECTEDVALUE thường được dùng trong measure. Trong DirectQuery, hàm không được hỗ trợ trong calculated column hoặc quy tắc RLS ở một số ngữ cảnh theo giới hạn của nền tảng; kiểm tra storage mode và tài liệu Power BI trước khi dùng ở những vị trí đó.

## 10. Quy trình thiết kế measure với SELECTEDVALUE

Khi xây dựng một measure dựa trên lựa chọn:

1. Xác định cột cần đọc và bảng sở hữu cột đó.
2. Xác định người dùng chọn một giá trị, nhiều giá trị hay có thể không chọn.
3. Nhớ rằng SELECTEDVALUE kiểm tra số giá trị phân biệt trong filter context, không đọc trực tiếp thao tác giao diện.
4. Chọn alternateResult phù hợp và tương thích kiểu dữ liệu.
5. Nếu cần phân biệt direct filter với cross-filter, thêm ISFILTERED và ISCROSSFILTERED.
6. Nếu cột có thể chứa BLANK, quyết định cách hiển thị blank member.
7. Kiểm thử với một giá trị, nhiều giá trị, không lọc và lọc gián tiếp.
8. Đối soát kết quả measure với số liệu nền.

Một measure tốt cần có hành vi rõ ràng ở mọi trạng thái, kể cả khi người dùng chưa thao tác slicer.

## 11. Bài thực hành: tiêu đề và lựa chọn chỉ số

Mô hình có bảng Products:

| ProductID | ProductName | Category |
|---|---|---|
| P01 | Coffee 100g | Beverage |
| P02 | Green Tea 100g | Beverage |
| P03 | Ceramic Mug | Accessories |
| P04 | Coffee Grinder | Accessories |

Bảng Sales:

| SalesLineID | OrderID | ProductID | Quantity | UnitPrice | Discount |
|---|---|---|---:|---:|---:|
| SL001 | O001 | P01 | 2 | 100.000 | 10.000 |
| SL002 | O001 | P02 | 1 | 80.000 | 0 |
| SL003 | O002 | P03 | 2 | 150.000 | 0 |
| SL004 | O003 | P01 | 1 | 100.000 | 0 |
| SL005 | O004 | P04 | 1 | 500.000 | 50.000 |

Quan hệ Products (1) → Sales (*) dùng ProductID, Active và Single direction. Nhóm BI cần một tiêu đề động và một slicer cho phép chọn chỉ số.

**Yêu cầu:**

1. Viết measure Selected Category dùng SELECTEDVALUE với alternateResult.
2. Viết measure Category Filter State để phân biệt một giá trị, lọc trực tiếp nhiều giá trị, lọc gián tiếp và không lọc.
3. Viết measure Sales Title để hiển thị tên danh mục phù hợp.
4. Tạo bảng Metric Selector không có relationship, gồm Net Sales và Order Count.
5. Viết measure Selected Metric và Metric Value.
6. Kiểm tra kết quả khi chọn Beverage, Accessories, cả hai danh mục và xóa bộ lọc.
7. Giải thích tình huống chọn nhiều ProductName cùng thuộc Beverage nhưng SELECTEDVALUE(Products[Category]) vẫn trả về Beverage.
8. Giải thích vì sao một giá trị Category là BLANK khác với trường hợp có nhiều giá trị.

### Gợi ý tự đối chiếu

- Beverage có doanh thu **370.000 VND**.
- Accessories có doanh thu **750.000 VND**.
- Tổng doanh thu là **1.120.000 VND**.
- Có 5 dòng bán hàng và 4 OrderID duy nhất.
- Khi Category chỉ còn Beverage, SELECTEDVALUE trả Beverage dù bộ lọc có thể đến từ Category hoặc ProductName.
- Khi hai Category cùng nằm trong filter context, SELECTEDVALUE trả alternateResult.
- Khi không có lọc trực tiếp Category nhưng một bộ lọc liên quan chỉ giữ Beverage, HASONEVALUE = TRUE, ISFILTERED(Category) = FALSE và ISCROSSFILTERED(Category) = TRUE.
- Nếu Category có đúng một giá trị BLANK, HASONEVALUE = TRUE nhưng SELECTEDVALUE trả BLANK.
- Metric Selector là disconnected table; một lựa chọn hợp lệ sẽ chọn measure tương ứng, nhiều hoặc không chọn trả trạng thái dự phòng đã thiết kế.

## 12. Checklist trước khi phát hành

### Hành vi lựa chọn

- [ ] Đã kiểm thử một giá trị phân biệt.
- [ ] Đã kiểm thử nhiều giá trị phân biệt.
- [ ] Đã kiểm thử không có bộ lọc trực tiếp.
- [ ] Đã kiểm thử lọc gián tiếp qua cột hoặc bảng liên quan.
- [ ] Đã kiểm thử giá trị BLANK nếu dữ liệu cho phép.
- [ ] Đã xem xét hành vi Select all của slicer.

### Công thức và giao diện

- [ ] Cột truyền vào SELECTEDVALUE là một cột hợp lệ.
- [ ] Alternate result có kiểu dữ liệu tương thích.
- [ ] Tiêu đề động có thông báo rõ ràng cho từng trạng thái.
- [ ] Measure selector dùng disconnected table nếu phù hợp.
- [ ] Không dùng calculated column để phản hồi lựa chọn slicer.

### Chất lượng và vận hành

- [ ] Đã kiểm tra filter context trên visual thực tế.
- [ ] Đã kiểm tra relationship và filter propagation.
- [ ] Đã đối soát measure với dữ liệu nền.
- [ ] Đã xem xét giới hạn DirectQuery/RLS ở nơi sử dụng hàm.
- [ ] Người dùng hiểu rõ fallback có nghĩa là nhiều lựa chọn, không có lựa chọn đơn hay mặc định nghiệp vụ.

## Ghi nhớ

**SELECTEDVALUE trả về một giá trị khi cột chỉ có đúng một giá trị phân biệt trong filter context; nếu không, hàm trả alternateResult hoặc BLANK.** Hàm không tự phân biệt thao tác chọn một mục trên slicer với bộ lọc đến từ quan hệ. Kết hợp HASONEVALUE, ISFILTERED và ISCROSSFILTERED khi cần mô tả trạng thái; xử lý riêng giá trị BLANK; và kiểm thử cả lựa chọn đơn, nhiều lựa chọn, không lọc trực tiếp và lọc gián tiếp trước khi dùng measure trong báo cáo BUSINESS_INTELLIGENCE.
