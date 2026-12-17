# Nạp bảng đơn hàng, sản phẩm và lịch từ Power Query vào mô hình Excel

Khi dữ liệu bán hàng nằm ở một bảng **dòng đơn hàng**, còn tên và nhóm sản phẩm nằm ở **danh mục sản phẩm**, người làm báo cáo thường dùng VLOOKUP để chép thuộc tính sản phẩm vào từng dòng hoặc tạo nhiều PivotTable riêng cho từng tháng. Cách làm đó dễ dẫn đến bảng tính rộng, thiếu đồng bộ, khó thay đổi phạm vi thời gian và có nguy cơ nhân tiền nếu khóa danh mục bị trùng. Một hướng tiếp cận phù hợp hơn là đưa **các bảng có vai trò khác nhau** vào **Excel Data Model**, tạo **quan hệ** rồi dùng **Power Pivot** để tính chỉ số chung.

Trong chương **Power Pivot trong Excel** của mô-đun **Business Intelligence (BI)**, bài này hướng dẫn một quy trình tự chứa: **Excel Table → Power Query → Data Model → quan hệ giữa bảng đơn hàng, sản phẩm và lịch → DAX measure → PivotTable kiểm chứng**. Kỹ năng này là nền tảng để tổ chức báo cáo phục vụ quyết định kinh doanh, chuẩn hóa KPI và đối soát dữ liệu, đồng thời giúp hiểu tư duy mô hình dùng trong Power BI, Tableau hoặc Looker.

> **Nguyên tắc:** **Power Query chuẩn bị và nạp dữ liệu; Data Model lưu các bảng và quan hệ; Power Pivot hỗ trợ xây mô hình và measure DAX; PivotTable hiển thị kết quả.** Việc nạp thành công ba bảng chưa bảo đảm số liệu đúng: cần kiểm tra **độ hạt, khóa duy nhất, kiểu ngày, trạng thái giao dịch, chiều lọc và kết quả tổng hợp**.

## 1. Kết quả học tập

Sau bài này, người học có thể:

1. Phân biệt **Power Query**, **Excel Data Model**, **Power Pivot** và **PivotTable**, biết nhiệm vụ của từng lớp.
2. Chuẩn bị bảng **dòng đơn hàng**, **danh mục sản phẩm** và **lịch** với độ hạt, kiểu dữ liệu và khóa phù hợp.
3. Dùng Power Query làm sạch cơ bản, kiểm soát trạng thái giao dịch, tạo cột tiền và **bảng lịch liên tục**.
4. Nạp cả ba query vào **Data Model**, không nhầm với chỉ nạp bảng ra worksheet hoặc chỉ tạo kết nối.
5. Tạo quan hệ **dimProduct → factOrderLines** và **dimDate → factOrderLines** theo hướng **một–nhiều**.
6. Tạo measure DAX cho tổng tiền, số lượng, số đơn phân biệt và tiền bình quân/đơn.
7. Đối soát PivotTable theo **tháng × sản phẩm**, xử lý lỗi khóa, phạm vi lọc và lần làm mới.

## 2. Bốn thành phần trong cùng một quy trình

| Thành phần | Vai trò | Ví dụ trong bài | Điều không tự làm |
|---|---|---|---|
| **Excel Table** | Giữ dữ liệu đầu vào có tên và cột rõ ràng trong workbook. | `tblOrderLineRaw`, `tblProductRaw`. | Không tự bảo đảm khóa đúng hoặc dữ liệu sạch. |
| **Power Query** | Kết nối, chọn cột, đổi kiểu, lọc, tính cột và làm mới theo quy tắc. | Query `factOrderLines`, `dimProduct`, `dimDate`. | Không tự xác nhận định nghĩa KPI hay mọi quan hệ nghiệp vụ. |
| **Excel Data Model / Power Pivot** | Lưu nhiều bảng có quan hệ và định nghĩa measure DAX. | Mô hình sao với một bảng fact, hai bảng chiều. | Không tự sửa lỗi trùng khóa, orphan hoặc dữ liệu cũ. |
| **PivotTable/PivotChart** | Phân tích kết quả theo tháng, tên/nhóm sản phẩm, phép đo. | `YearMonth` × `Category` và measure tổng tiền. | Không thay thế đối soát nguồn hoặc quy định quyền dữ liệu. |

~~~mermaid
flowchart LR
    A["Excel Table: dòng đơn hàng"] --> Q1["Power Query: factOrderLines"]
    B["Excel Table: danh mục sản phẩm"] --> Q2["Power Query: dimProduct"]
    C["Danh sách ngày"] --> Q3["Power Query: dimDate"]
    Q1 --> M["Excel Data Model"]
    Q2 --> M
    Q3 --> M
    M --> R["Quan hệ 1–n và DAX measures"]
    R --> P["PivotTable / PivotChart"]
    P --> D["Đối soát và báo cáo BI"]
~~~

**Giới hạn nền tảng:** Quy trình sử dụng các tính năng **Power Query, Data Model và Power Pivot** trên phiên bản Excel có hỗ trợ, đặc biệt phù hợp với **Excel desktop trên Windows** có chức năng Data Model/Power Pivot. Menu và mức hỗ trợ có thể khác theo phiên bản, hệ điều hành hoặc môi trường web. Nếu không thấy tùy chọn **Add this data to the Data Model** hoặc **Power Pivot**, cần xác minh tính năng của bản Excel đang dùng; không giả định mọi phiên bản đều thực hiện được trọn quy trình.

## 3. Chốt độ hạt và khóa của ba bảng trước khi nạp

Mô hình minh họa gồm:

| Bảng sau Power Query | Độ hạt: một dòng là gì? | Khóa/quan hệ chính | Vai trò |
|---|---|---|---|
| **factOrderLines** | **Một dòng sản phẩm** của một đơn bán **COMPLETED**. | `LineID` duy nhất; `ProductID`, `OrderDate` là khóa tham chiếu sang chiều. | Lưu số lượng, tiền gốc và tiền bán sau giảm. |
| **dimProduct** | **Một sản phẩm chuẩn hiện hành**. | `ProductID` duy nhất, không rỗng. | Lưu tên sản phẩm và nhóm hàng để phân rã. |
| **dimDate** | **Một ngày dương lịch** trong khoảng phân tích. | `Date` duy nhất, liên tục. | Lưu năm, tháng, `YearMonth`, ngày đầu tháng. |

**Khác biệt giữa LineID và OrderID:** Một đơn có nhiều mặt hàng nên `OrderID` **được phép lặp** trong fact. Đếm `COUNTROWS(factOrderLines)` sẽ cho **số dòng hàng**, không phải **số đơn phân biệt**. Quan hệ giữa sản phẩm và fact nên dựa trên **ProductID**, không dựa vào OrderID.

**Tư duy mô hình sao (star schema):** Hai bảng chiều ở phía **một** của quan hệ; fact ở phía **nhiều**. Bảng ngày không chứa tiền bán, bảng sản phẩm không chứa tổng doanh thu. Các measure tổng hợp số tiền của fact theo **filter context** đi từ chiều.

## 4. Dữ liệu giả định để thực hành và kiểm chứng

Giả sử nguồn có **10 dòng đơn hàng** trong tháng 10 và 11/2026. Giá là **VND/chiếc**, `DiscountPct` là tỷ lệ số từ **0 đến 1** được Excel hiển thị dạng **0%, 10%, 20%**. Không xét thuế, phí giao hàng hay hoàn tiền. Ngày `OrderDate` là ngày nghiệp vụ **theo giờ Việt Nam**, đã chuẩn hóa thành kiểu **Date** trước khi nạp mô hình.

### 4.1. Excel Table nguồn `tblOrderLineRaw`

| LineID | OrderID | OrderDate | ProductID | Quantity | UnitPriceVND | DiscountPct | Status |
|---|---|---|---|---:|---:|---:|---|
| L01 | O101 | 05/10/2026 | P01 | 2 | 100.000 | 0% | COMPLETED |
| L02 | O101 | 05/10/2026 | P02 | 1 | 150.000 | 10% | COMPLETED |
| L03 | O102 | 13/10/2026 | P03 | 1 | 300.000 | 0% | COMPLETED |
| L04 | O103 | 02/11/2026 | P01 | 3 | 100.000 | 10% | COMPLETED |
| L05 | O104 | 07/11/2026 | P02 | 2 | 150.000 | 0% | COMPLETED |
| L06 | O105 | 10/11/2026 | P03 | 1 | 300.000 | 20% | COMPLETED |
| L07 | O106 | 15/11/2026 | P01 | 1 | 100.000 | 0% | COMPLETED |
| L08 | O106 | 15/11/2026 | P03 | 1 | 300.000 | 0% | COMPLETED |
| L09 | O107 | 20/11/2026 | P04 | 2 | 200.000 | 0% | COMPLETED |
| L10 | O108 | 24/11/2026 | P02 | 1 | 150.000 | 0% | **CANCELLED** |

**Một dòng nguồn** chưa chắc tương ứng **một đơn**: O101 có hai dòng L01–L02; O106 có hai dòng L07–L08. L10 là một dòng **hủy**, vẫn tồn tại trong bảng nguồn nhưng **không thuộc chỉ số tiền bán hợp lệ** của bài.

### 4.2. Excel Table nguồn `tblProductRaw`

| ProductID | ProductName | Category |
|---|---|---|
| P01 | Bình giữ nhiệt | Gia dụng |
| P02 | Tai nghe | Điện tử |
| P03 | Balo | Phụ kiện |
| P04 | Áo khoác | Thời trang |

**ProductID** ở bảng chiều phải **duy nhất, không rỗng**. Một sản phẩm xuất hiện nhiều lần ở **fact** là bình thường; một ProductID xuất hiện nhiều lần ở **dimProduct hiện hành** là lỗi cấu trúc cần xử lý, không nên tự xóa một dòng tùy ý.

### 4.3. Quy ước tính tiền bán

Giả định KPI của bài là **tổng tiền hàng sau giảm giá của các dòng COMPLETED**, được tính ở từng dòng theo:

\[
\text{GrossVND}=\text{Quantity}\times\text{UnitPriceVND}
\]

\[
\text{NetSalesVND}=\operatorname{Round}(\text{GrossVND}\times(1-\text{DiscountPct}),0)
\]

Các số trong ví dụ đều cho kết quả nguyên VND; chính sách làm tròn trong dự án thực cần được KPI owner xác nhận. **NetSalesVND của bài không mặc nhiên là doanh thu thuần kế toán**, vì chưa trừ hoàn trả, thuế/phí hoặc ghi nhận doanh thu theo chuẩn kế toán.

| LineID | GrossVND | DiscountPct | NetSalesVND | Được nạp vào fact? |
|---|---:|---:|---:|---|
| L01 | 200.000 | 0% | **200.000** | Có |
| L02 | 150.000 | 10% | **135.000** | Có |
| L03 | 300.000 | 0% | **300.000** | Có |
| L04 | 300.000 | 10% | **270.000** | Có |
| L05 | 300.000 | 0% | **300.000** | Có |
| L06 | 300.000 | 20% | **240.000** | Có |
| L07 | 100.000 | 0% | **100.000** | Có |
| L08 | 300.000 | 0% | **300.000** | Có |
| L09 | 400.000 | 0% | **400.000** | Có |
| L10 | 150.000 | 0% | **150.000** | **Không: CANCELLED** |

Kết quả kỳ vọng **sau khi loại L10**:

| Phạm vi | Dòng hợp lệ | Đơn phân biệt | Số chiếc | NetSalesVND |
|---|---:|---:|---:|---:|
| **10/2026** | 3 | 2 | 4 | **635.000** |
| **11/2026** | 6 | 5 | 10 | **1.610.000** |
| **Tổng hai tháng** | **9** | **7** | **14** | **2.245.000** |

**Đối soát:** tháng 10 = 200.000 + 135.000 + 300.000 = **635.000**; tháng 11 = 270.000 + 300.000 + 240.000 + 100.000 + 300.000 + 400.000 = **1.610.000**; tổng = **2.245.000 VND**.

## 5. Chuẩn bị workbook và hai bảng nguồn

1. Tạo workbook mới trong **Excel có Data Model/Power Pivot**.
2. Nhập bảng đơn hàng và bảng sản phẩm vào **hai vùng riêng**, không chèn hàng tổng hay ô gộp vào giữa dữ liệu.
3. Chuyển từng vùng thành **Excel Table** bằng **Ctrl+T** hoặc **Insert → Table**, bật lựa chọn có hàng tiêu đề.
4. Đặt tên Table tương ứng **tblOrderLineRaw** và **tblProductRaw** trong **Table Design**.
5. Kiểm tra **ProductID, LineID, OrderID và Status** là text, **Quantity** là số nguyên, **UnitPriceVND** là số tiền và **DiscountPct** là số được định dạng phần trăm.
6. Kiểm tra **OrderDate** là ngày Excel thực sự, không phải text có hình thức giống ngày. Ví dụ `05/10/2026` phải được hiểu là **05 tháng 10**, không phải ngày 10 tháng 5.
7. Ghi rõ nguồn, thời điểm chốt và phạm vi dữ liệu: ví dụ giả định này chỉ dùng **tháng 10–11/2026** và trạng thái giao dịch đã được chuẩn hóa.

**Không tạo một bảng Excel gộp sản phẩm × mọi ngày × mọi đơn hàng**. Bảng giao dịch giữ độ hạt dòng bán; bảng sản phẩm và lịch giữ độ hạt riêng, sau đó liên kết bằng quan hệ trong Data Model.

## 6. Nạp và biến đổi bảng dòng đơn hàng bằng Power Query

### 6.1. Mở Power Query Editor

1. Chọn một ô trong **tblOrderLineRaw**.
2. Vào **Data → From Table/Range** (hoặc mục **Get Data** tương ứng).
3. Power Query Editor mở ra, có query tham chiếu bảng nguồn.
4. Đổi tên query thành **factOrderLines** trong phần tên query.
5. Kiểm tra các cột và kiểu ở **Applied Steps**; tránh để kiểu dữ liệu được suy đoán theo một vài dòng đầu khi nguồn có giá trị không nhất quán.

### 6.2. Các bước biến đổi cần có

| Bước | Cột / thao tác | Vì sao cần? |
|---|---|---|
| **Chọn đúng nguồn** | `tblOrderLineRaw` | Không nạp nhầm vùng hoặc bảng khác. |
| **Chuẩn hóa kiểu** | IDs text, OrderDate Date, Quantity số nguyên, UnitPriceVND tiền, DiscountPct số. | Tránh phép nhân lỗi hoặc ngày nhóm sai. |
| **Kiểm tra khóa dòng** | LineID không trống, không trùng trong phạm vi nguồn. | Tránh gửi lại giao dịch gây nhân tiền. |
| **Lọc trạng thái** | Giữ `Status = "COMPLETED"`. | Phù hợp định nghĩa KPI; loại L10. |
| **Tính tiền gốc** | Quantity × UnitPriceVND. | Giữ thành phần có thể đối soát. |
| **Tính tiền sau giảm** | GrossVND × (1 − DiscountPct), làm tròn. | Tạo cột additive để cộng trong model. |
| **Rà soát dữ liệu** | Ngày, ProductID, số lượng và giá hợp lệ; tỷ lệ từ 0 đến 1. | Không coi việc query chạy được là dữ liệu đã đúng. |

### 6.3. M code minh họa có thể tự tái hiện

Trong Power Query, mở **Advanced Editor** của query dòng đơn và dùng M sau nếu Table nguồn có **đúng tên cột** như ví dụ:

```powerquery
let
    Source = Excel.CurrentWorkbook(){[Name="tblOrderLineRaw"]}[Content],
    Typed = Table.TransformColumnTypes(
        Source,
        {
            {"LineID", type text},
            {"OrderID", type text},
            {"OrderDate", type date},
            {"ProductID", type text},
            {"Quantity", Int64.Type},
            {"UnitPriceVND", Currency.Type},
            {"DiscountPct", type number},
            {"Status", type text}
        }
    ),
    Completed = Table.SelectRows(
        Typed,
        each [Status] = "COMPLETED"
    ),
    WithGross = Table.AddColumn(
        Completed,
        "GrossVND",
        each [Quantity] * [UnitPriceVND],
        Currency.Type
    ),
    WithNet = Table.AddColumn(
        WithGross,
        "NetSalesVND",
        each Number.Round(
            [GrossVND] * (1 - [DiscountPct]),
            0,
            RoundingMode.AwayFromZero
        ),
        Currency.Type
    )
in
    WithNet
```

**Giải thích:**

- `Excel.CurrentWorkbook()` lấy dữ liệu của **Excel Table đang có trong workbook**, không tự đi tìm file bên ngoài.
- `Currency.Type` tương ứng kiểu **Fixed Decimal Number** của Power Query, phù hợp nhiều tình huống tính tiền; ở đây sử dụng **VND nguyên** để dễ kiểm tra. Trong thực tế vẫn phải xác nhận giới hạn/độ chính xác và quy tắc tiền tệ của nguồn.
- `Table.SelectRows` giữ **COMPLETED**, nên fact kết quả có **9 dòng** thay vì 10.
- `Number.Round(...,0,RoundingMode.AwayFromZero)` biểu thị rõ quy tắc làm tròn minh họa. Nếu chính sách tính tiền nguồn khác, phải thay quy tắc để bảo đảm đối soát đúng, không tự quyết định thay nghiệp vụ.
- `GrossVND` và `NetSalesVND` được tính cho **mỗi dòng**, còn tổng tiền sẽ là measure trong mô hình.

**Quan trọng:** M code chỉ thực hiện các bước được liệt kê, **không tự kiểm tra mọi lỗi dữ liệu**. Trước khi tin dữ liệu, cần thực hiện thêm các kiểm tra chất lượng ở mục 12. Khi gặp giá trị không thể chuyển kiểu, không dùng **Remove Errors** hàng loạt để “làm sạch” vì có thể mất doanh thu mà không được giải thích.

### 6.4. Kiểm tra kết quả trong Power Query

Ở cuối query `factOrderLines`, xác nhận:

- **9 dòng**, đã loại L10 (CANCELLED).
- `LineID` còn đủ L01–L09, không trùng.
- `OrderDate` là kiểu Date và ProductID là Text.
- `GrossVND` và `NetSalesVND` là kiểu số/tiền, không có lỗi chuyển kiểu.
- L02 có tiền sau giảm **135.000 VND**, L04 là **270.000 VND**, L06 là **240.000 VND**.
- Tổng kỳ vọng của NetSalesVND là **2.245.000 VND** (cần xác nhận lại sau khi nạp model bằng measure).

Các chỉ số thống kê trong Power Query Editor có thể dựa trên **preview/sample** tùy cấu hình, không nên dùng riêng con số thống kê preview làm chứng nhận toàn bộ 9 dòng đã được kiểm tra trong hệ thống thực tế.

## 7. Nạp và chuẩn hóa danh mục sản phẩm

Từ Table **tblProductRaw**, chọn **Data → From Table/Range**, đặt tên query là **dimProduct**.

Query minh họa:

```powerquery
let
    Source = Excel.CurrentWorkbook(){[Name="tblProductRaw"]}[Content],
    Typed = Table.TransformColumnTypes(
        Source,
        {
            {"ProductID", type text},
            {"ProductName", type text},
            {"Category", type text}
        }
    )
in
    Typed
```

### 7.1. Vì sao không Remove Duplicates ngay?

Trong ví dụ, dimProduct có **4 dòng P01–P04 và 4 ProductID duy nhất**. Nhưng trong dự án thực, nếu bảng nguồn có **hai dòng P02** cùng tồn tại với hai Category khác nhau, thao tác **Remove Duplicates** có thể giữ một dòng tùy theo thứ tự xử lý và che mất mâu thuẫn.

Nên kiểm tra:

1. ProductID **không NULL, không chuỗi rỗng** và được chuẩn hóa cùng kiểu với fact.
2. **Một ProductID hiện hành chỉ có một dòng**. Có thể Group By ProductID rồi Count Rows, đánh dấu các nhóm có Count Rows lớn hơn 1.
3. Mỗi ProductID của `factOrderLines` **tìm thấy một sản phẩm trong dimProduct**; các mã không tìm thấy phải được ghi nhận.
4. Nếu nguồn có sản phẩm đổi Category theo lịch sử (SCD Type 2), không dùng một dimProduct chỉ có ProductID làm khóa duy nhất khi cần giữ nhiều phiên bản. Phải chọn grain và quy tắc ngày hiệu lực phù hợp.

**Không dùng quan hệ trực tiếp theo ProductName.** Tên có thể trùng, đổi ngôn ngữ hoặc sửa chính tả; nên dùng mã sản phẩm/khóa có thẩm quyền.

## 8. Tạo bảng lịch liên tục trong Power Query

Để phân tích theo năm và tháng ổn định, tạo một **date dimension** có **một dòng/ngày**, không chỉ lấy những ngày có giao dịch. Nếu chỉ dùng ngày hiện diện trong fact, những ngày **không có bán hàng** biến mất, gây khó phân tích xu hướng hoặc kiểm tra thiếu dữ liệu.

### 8.1. Tại sao cần dimDate?

Ví dụ, bảng fact chỉ có bán vào một số ngày trong tháng 10 và 11. Bảng `dimDate` cần chứa **đủ mọi ngày từ 01/10/2026 tới 30/11/2026**, kể cả ngày không bán, để:

- Nhóm chính xác theo **Year**, **MonthNo** hoặc **YearMonth**.
- Cho phép các bộ lọc thời gian dùng **một nguồn ngày thống nhất**.
- Làm nền cho việc so sánh tháng/tuần hoặc phát triển các measure DAX thời gian khi mô hình được cấu hình phù hợp.
- Tách **ngày nghiệp vụ** trong fact khỏi **thuộc tính phân tích** của lịch.

Từ **01/10 đến hết 30/11/2026** có **61 ngày** (31 ngày tháng 10 + 30 ngày tháng 11). Một dòng cho mỗi ngày nghĩa là cột Date phải có đúng **61 giá trị ngày khác nhau, không rỗng**.

### 8.2. Tạo Blank Query với M

Trong Excel, vào **Data → Get Data → From Other Sources → Blank Query** hoặc tùy chọn tương đương được hỗ trợ; mở **Advanced Editor** và nhập:

```powerquery
let
    StartDate = #date(2026, 10, 1),
    EndDate = #date(2026, 11, 30),
    DayCount = Duration.Days(EndDate - StartDate) + 1,
    DateList = List.Dates(
        StartDate,
        DayCount,
        #duration(1, 0, 0, 0)
    ),
    AsTable = Table.FromList(
        DateList,
        Splitter.SplitByNothing(),
        {"Date"},
        null,
        ExtraValues.Error
    ),
    Typed = Table.TransformColumnTypes(
        AsTable,
        {{"Date", type date}}
    ),
    WithYear = Table.AddColumn(
        Typed, "Year", each Date.Year([Date]), Int64.Type
    ),
    WithMonth = Table.AddColumn(
        WithYear, "MonthNo", each Date.Month([Date]), Int64.Type
    ),
    WithYearMonth = Table.AddColumn(
        WithMonth,
        "YearMonth",
        each Date.ToText([Date], "yyyy-MM", "en-US"),
        type text
    ),
    WithMonthStart = Table.AddColumn(
        WithYearMonth,
        "MonthStart",
        each Date.StartOfMonth([Date]),
        type date
    )
in
    WithMonthStart
```

Đổi tên query thành **dimDate**.

| Trường | Ý nghĩa | Ví dụ |
|---|---|---|
| **Date** | Khóa ngày, kiểu **Date**, một dòng/ngày. | 2026-11-15 |
| **Year** | Năm lịch. | 2026 |
| **MonthNo** | Tháng số 1–12. | 11 |
| **YearMonth** | Nhãn năm-tháng có thứ tự từ điển phù hợp. | 2026-11 |
| **MonthStart** | Ngày đầu tháng. | 2026-11-01 |

**Vì sao +1?** `Duration.Days(EndDate - StartDate)` đếm số khoảng cách ngày; cộng thêm **1** để bao gồm **cả ngày kết thúc**. Nếu quên +1, bảng sẽ kết thúc ở 29/11 thay vì 30/11.

### 8.3. Bảng lịch dùng trong thực tế có thể dài hơn

Khoảng ngày của bài **cố định** để người học dễ tái hiện và đối chiếu. Trong môi trường sản xuất, cần thiết kế bảng lịch **bao phủ toàn bộ ngày nghiệp vụ hiện có và kỳ báo cáo cần dùng**, thường có thể mở rộng theo tham số hoặc chính sách kỳ dữ liệu. Nếu dữ liệu phát sinh tháng 12 nhưng `dimDate` vẫn dừng ngày 30/11, bản ghi mới sẽ không khớp quan hệ ngày và có thể rơi vào nhóm trống khi phân tích theo lịch.

**Không tự đổi ngày lịch sang text để ghép với OrderDate**. Cả `dimDate[Date]` và `factOrderLines[OrderDate]` nên được chuẩn hóa về kiểu **Date** đồng nhất; nếu fact có datetime, cần tạo ngày nghiệp vụ sau quy đổi múi giờ hợp lệ trước khi nối.

## 9. Nạp đủ ba query vào Excel Data Model

Đây là bước trung tâm của bài: một query có thể tồn tại trong Power Query Editor nhưng **chưa được nạp vào Data Model**.

### 9.1. Thao tác nạp

Với mỗi query **factOrderLines**, **dimProduct**, **dimDate** trong Power Query Editor:

1. Chọn **Home → Close & Load To...** (hoặc từ **Queries & Connections**, chọn tùy chọn Load To tương đương).
2. Trong hộp thoại **Import Data**, chọn **Only Create Connection** nếu muốn giữ worksheet gọn và không xuất thêm bản sao bảng.
3. **Đánh dấu** lựa chọn **Add this data to the Data Model**.
4. Xác nhận, sau đó kiểm tra query có thông tin kết nối và Data Model nhận bảng.
5. Lặp lại cho **đủ cả ba query**, không chỉ query fact.

**Only Create Connection** mà **không** chọn **Add this data to the Data Model** chỉ tạo kết nối/query, **không đủ** để sử dụng như một bảng trong Excel Data Model. Ngược lại, chọn tải bảng ra **Worksheet** không tự đồng nghĩa đã bật nạp vào Data Model.

Nếu Excel đã nạp query ra worksheet, hãy kiểm tra lại **Load To...** và cấu hình Data Model thay vì tạo một bản Table mới rồi dùng nhầm bảng đó để nối quan hệ.

### 9.2. Kiểm tra danh sách bảng trong model

Mở **Power Pivot → Manage** hoặc giao diện quản lý mô hình dữ liệu được phiên bản Excel hỗ trợ. Trong **Data View/Diagram View**, phải thấy:

| Tên trong Data Model | Dòng kỳ vọng | Vai trò |
|---|---:|---|
| **factOrderLines** | **9** | Fact, chỉ COMPLETED. |
| **dimProduct** | **4** | Một dòng/sản phẩm. |
| **dimDate** | **61** | Một dòng/ngày, 01/10–30/11/2026. |

Khi số dòng sai, kiểm tra từ **Power Query Applied Steps và trạng thái nạp**, không điều chỉnh số ngay trong PivotTable. Những số trên là **kỳ vọng của dữ liệu học tập**; nguồn thật cần đối chiếu theo snapshot và quy tắc của riêng hệ thống.

**Lưu ý:** Power Pivot có thể là thành phần/add-in cần được kích hoạt trong bản Excel hỗ trợ; tùy phiên bản, có thể xem quan hệ qua **Data → Relationships**, **Power Pivot → Manage** hoặc chức năng tương đương. Các đường dẫn menu là chỉ dẫn thực hành, **không phải cam kết mọi phiên bản Excel có giao diện giống nhau**.

## 10. Tạo quan hệ giữa ba bảng trong Data Model

Sau khi thấy đủ ba bảng, tạo quan hệ qua **Power Pivot → Manage → Diagram View**, hoặc chức năng **Relationships / Create Relationship** tương đương trên phiên bản Excel đang dùng.

~~~mermaid
erDiagram
    dimProduct ||--o{ factOrderLines : "ProductID"
    dimDate ||--o{ factOrderLines : "Date = OrderDate"

    dimProduct {
        text ProductID PK
        text ProductName
        text Category
    }
    dimDate {
        date Date PK
        int Year
        int MonthNo
        text YearMonth
        date MonthStart
    }
    factOrderLines {
        text LineID PK
        text OrderID
        date OrderDate FK
        text ProductID FK
        int Quantity
        decimal GrossVND
        decimal NetSalesVND
    }
~~~

### 10.1. Hai quan hệ cần thiết

| Bảng phía một (lookup) | Trường duy nhất | Bảng phía nhiều (fact) | Trường tham chiếu | Ý nghĩa |
|---|---|---|---|---|
| **dimProduct** | **ProductID** | **factOrderLines** | **ProductID** | Một sản phẩm có thể xuất hiện trên nhiều dòng bán. |
| **dimDate** | **Date** | **factOrderLines** | **OrderDate** | Một ngày có thể chứa nhiều dòng bán. |

Khi tạo qua hộp thoại, thường có thể khai báo **Table = factOrderLines**, **Column = ProductID**, **Related Table = dimProduct**, **Related Column = ProductID**; tương tự với OrderDate và Date. Các tên trường phải khớp chính xác với model.

**Chiều lọc mong đợi:** Chọn một **ProductName/Category** từ dimProduct hoặc một **YearMonth** từ dimDate sẽ giới hạn các dòng tương ứng của fact trong PivotTable. Hai bảng chiều không cần quan hệ trực tiếp với nhau, và không cần thực hiện **Merge để chép tên sản phẩm vào mọi dòng fact**.

### 10.2. Kiểm tra điều kiện tạo quan hệ

1. **Phía một thực sự duy nhất:** dimProduct có 4 ProductID khác nhau; dimDate có 61 Date khác nhau.
2. **Kiểu khóa tương thích:** ProductID ở hai bảng cùng kiểu text và cùng quy ước mã; OrderDate và Date cùng kiểu ngày.
3. **Không thiếu khóa liên kết:** fact chỉ tham chiếu P01–P04 và các ngày nằm từ 01/10 đến 30/11/2026.
4. **Khóa fact được phép lặp:** P01 xuất hiện nhiều dòng, ngày 15/11 có L07 và L08; đó là quan hệ một–nhiều hợp lệ.
5. **Không nhầm nhiều–nhiều:** Nếu một ProductID ở dimProduct có nhiều dòng vì phiên bản lịch sử, phải thiết kế khóa phiên bản/surrogate key và điều kiện hiệu lực trước khi tạo mô hình.

Trong mô hình thực tế, một mã product không tìm thấy trong dimProduct có thể được phân vào **nhóm (Blank)** trong PivotTable hoặc khiến thuộc tính phân nhóm không xác định. Sự xuất hiện của (Blank) thường là tín hiệu kiểm tra **khóa trống, mã chưa ánh xạ hoặc phạm vi lọc**; không tự xóa giao dịch để làm biểu đồ đẹp.

### 10.3. Kiểm tra quan hệ bằng dữ liệu, không chỉ nhìn đường nối

Đường nối trên Diagram View **không phải chứng nhận nội dung đúng**. Sau khi tạo:

- Kéo **dimProduct[ProductName]** vào Rows và measure tiền bán vào Values; các giá trị phải **phân theo bốn sản phẩm**, không lặp cùng một tổng ở mọi hàng.
- Kéo **dimDate[YearMonth]** vào Rows; phải thấy **2026-10** và **2026-11** với số tương ứng.
- Khi lọc **Category = Điện tử**, kết quả chỉ là tiền bán của **P02**, không phải toàn bộ fact.

Nếu một ProductName nào cũng cho **2.245.000 VND**, khả năng cao trường chiều không đang lọc fact như dự định, hoặc measure đã vô tình bỏ filter. Trước tiên kiểm tra quan hệ và measure, không sửa số trong bảng kết quả.

## 11. Tạo DAX measures để tổng hợp có thể tái sử dụng

**DAX (Data Analysis Expressions)** cho phép định nghĩa phép tính trong Data Model. Ở bài này, các cột `GrossVND` và `NetSalesVND` đã được tính **từng dòng trong Power Query**; DAX measure cộng các cột đó theo ngữ cảnh của PivotTable.

### 11.1. Cột đã tính ở nguồn khác measure

| Loại phép tính | Chạy ở đâu? | Kết quả | Ví dụ |
|---|---|---|---|
| **Power Query Custom Column** | Khi query được xử lý/refresh. | Một giá trị cho **mỗi dòng fact**. | `Quantity × UnitPriceVND`. |
| **DAX calculated column** | Trong Data Model, lưu giá trị theo từng dòng. | Một giá trị cho **mỗi dòng trong model**, theo cách DAX tính. | Một phân loại dòng được định nghĩa từ thuộc tính dòng. |
| **DAX measure** | Khi PivotTable/báo cáo truy vấn model. | Một **giá trị tổng hợp** thay đổi theo bộ lọc hiện hành. | Tổng tiền tháng 11 của sản phẩm P03. |

Không tạo một calculated column chứa “tổng doanh thu tháng” ở mỗi dòng fact rồi cộng tiếp: giá trị tổng bị lặp lại nhiều lần và có thể nhân tiền. Dùng **measure** cho KPI tổng.

### 11.2. Tạo measure trong Power Pivot

Trên phiên bản có hỗ trợ, có thể dùng **Power Pivot → Measures → New Measure** hoặc mở **Power Pivot Manage → Calculation Area**. Chọn bảng chứa measure (ví dụ **factOrderLines**), nhập tên, công thức DAX và định dạng đơn vị tiền.

Các ví dụ dưới đây có **tên measure riêng**, còn công thức trong ô Formula có dạng **=...**:

| Tên measure | Công thức DAX | Ý nghĩa |
|---|---|---|
| **Net Sales VND** | `=SUM(factOrderLines[NetSalesVND])` | Tổng tiền hàng sau giảm theo tập fact đang được lọc. |
| **Gross Sales VND** | `=SUM(factOrderLines[GrossVND])` | Tổng tiền hàng trước giảm. |
| **Qty Sold** | `=SUM(factOrderLines[Quantity])` | Tổng số chiếc của các dòng hợp lệ. |
| **Sales Lines** | `=COUNTROWS(factOrderLines)` | Số dòng hàng hợp lệ. |
| **Orders** | `=DISTINCTCOUNT(factOrderLines[OrderID])` | Số đơn phân biệt trong phạm vi lọc. |
| **AOV VND** | `=DIVIDE([Net Sales VND],[Orders])` | Tiền bán bình quân trên đơn; xử lý an toàn mẫu số 0. |

Ví dụ, biểu thức của measure **Net Sales VND**:

```dax
=SUM(factOrderLines[NetSalesVND])
```

**Tại sao dùng DISTINCTCOUNT?** Bảng fact tháng 10 có 3 dòng nhưng 2 đơn; tháng 11 có 6 dòng nhưng 5 đơn. **COUNTROWS** trả số dòng hàng, còn **DISTINCTCOUNT(OrderID)** trả số đơn. Nếu OrderID chỉ duy nhất trong từng hệ thống, cần chuẩn hóa **khóa đơn ghép nguồn + mã đơn** trước khi đếm, không mặc nhiên dùng OrderID.

### 11.3. Filter context: cùng measure, kết quả khác nhau theo chiều

Khi PivotTable kéo **dimDate[YearMonth]** vào Rows và **Net Sales VND** vào Values:

- Với dòng **2026-10**, Data Model giới hạn fact có ngày thuộc tháng 10 → **635.000 VND**.
- Với dòng **2026-11**, model giới hạn fact có ngày thuộc tháng 11 → **1.610.000 VND**.
- **Grand Total** của hai tháng → **2.245.000 VND**.

Nếu kéo thêm **dimProduct[ProductName]** vào Rows, cùng một measure trả **tiền theo từng sản phẩm**, vì các quan hệ chuyển lựa chọn chiều thành ngữ cảnh lọc fact.

**Không cần viết một measure riêng cho từng tháng hay sản phẩm.** Điều đó là lợi ích chính của mô hình chung với bảng chiều. Tuy nhiên, measure phức tạp dùng `ALL` hoặc `REMOVEFILTERS` có thể cố ý bỏ ngữ cảnh lọc; trong bài này measure SUM đơn giản **giữ các bộ lọc hiện hành**.

### 11.4. Ngày chuẩn và các phép tính theo thời gian

Đối với phân tích xu hướng, nên dùng trường tháng từ **dimDate**, không tạo nhiều cách suy tháng riêng trong các sheet. Bảng lịch đang có một dòng/ngày liên tục, Date duy nhất và không rỗng; với các hàm DAX time intelligence, cần thêm các điều kiện cấu hình/đánh dấu **Date Table** phù hợp theo phiên bản và cách tổ chức model.

**Mốc ngày phải là ngày nghiệp vụ**: nếu nguồn ghi timestamp UTC nhưng kinh doanh chốt ngày Việt Nam, phải quy đổi đúng trước khi tạo `OrderDate` để nối dimDate. Việc nối hai trường cùng kiểu Date nhưng sai định nghĩa ngày vẫn cho quan hệ kỹ thuật hợp lệ mà tổng theo tháng có thể sai.

## 12. Tạo PivotTable từ Data Model và đối soát số

Sau khi nạp, tạo PivotTable từ **Data Model**, không chọn nhầm bảng nguồn `tblOrderLineRaw`:

1. Trong Excel, vào **Insert → PivotTable → From Data Model / Use this workbook's Data Model** hoặc lựa chọn tương đương.
2. Mở PivotTable Fields ở chế độ xem tất cả các bảng của model.
3. Chọn **dimDate[YearMonth]** vào Rows.
4. Chọn **factOrderLines[Net Sales VND]** vào Values, tức **measure** đã tạo chứ không phải nhãn cột nguồn.
5. Đặt tiêu đề **“Tiền bán sau giảm của đơn hoàn tất (VND)”** và ghi phạm vi tháng.

### 12.1. Kiểm tra theo tháng

| YearMonth | Net Sales VND | Qty Sold | Sales Lines | Orders | AOV VND |
|---|---:|---:|---:|---:|---:|
| **2026-10** | **635.000** | **4** | **3** | **2** | **317.500** |
| **2026-11** | **1.610.000** | **10** | **6** | **5** | **322.000** |
| **Grand Total** | **2.245.000** | **14** | **9** | **7** | **≈ 320.714,29** |

**AOV toàn kỳ:** `2.245.000 / 7 ≈ 320.714,29 VND/đơn`. **Không lấy trung bình đơn giản 317.500 và 322.000**, vì hai tháng có **2 và 5 đơn**.

Nếu nguồn thô 10 dòng chưa lọc CANCELLED, tổng tiền tính từ tất cả dòng sẽ thành **2.395.000 VND**; sai khác **150.000 VND** chính là L10. Đây là bài kiểm tra cụ thể để phát hiện đã nạp **query fact lọc trạng thái** hay bảng nguồn chưa lọc.

### 12.2. Kiểm tra theo sản phẩm và theo tháng

Chọn:

- **Rows:** `dimProduct[ProductName]` (hoặc ProductID).
- **Columns:** `dimDate[YearMonth]`.
- **Values:** measure **Net Sales VND**.

Kết quả:

| ProductID – ProductName | 2026-10 | 2026-11 | Tổng VND |
|---|---:|---:|---:|
| **P01 – Bình giữ nhiệt** | 200.000 | 370.000 | **570.000** |
| **P02 – Tai nghe** | 135.000 | 300.000 | **435.000** |
| **P03 – Balo** | 300.000 | 540.000 | **840.000** |
| **P04 – Áo khoác** | — | 400.000 | **400.000** |
| **Grand Total** | **635.000** | **1.610.000** | **2.245.000** |

Dấu **—** ở P04/tháng 10 ở đây nghĩa là **không có dòng giao dịch hợp lệ trong ô đó**; tùy thiết lập PivotTable, kết quả có thể hiện **blank** hoặc được định dạng thành **0**. Cần phân biệt với trường hợp **chưa nhận đủ dữ liệu**. Tổng 2.245.000 VND chỉ đáng tin nếu data owner xác nhận dữ liệu trong phạm vi đã hoàn chỉnh.

**Đối soát theo Category:** P01 thuộc Gia dụng **570.000**; P02 Điện tử **435.000**; P03 Phụ kiện **840.000**; P04 Thời trang **400.000**. Tổng các nhóm = **2.245.000 VND**, vì trong ví dụ **mỗi ProductID thuộc đúng một Category**.

### 12.3. Kiểm tra số đơn khi đưa sản phẩm vào Rows

O101 có **P01 và P02**; O106 có **P01 và P03**. Nếu dùng measure **Orders = DISTINCTCOUNT(OrderID)** theo từng sản phẩm:

| ProductID | Orders phân biệt trong sản phẩm |
|---|---:|
| P01 | 3 (O101, O103, O106) |
| P02 | 2 (O101, O104) |
| P03 | 3 (O102, O105, O106) |
| P04 | 1 (O107) |
| **Cộng các số nhóm** | **9** |
| **Orders toàn doanh nghiệp** | **7** |

Đây **không phải lỗi mô hình**. Một đơn chứa nhiều sản phẩm sẽ được đếm trong nhiều nhóm; khi tính **Grand Total DISTINCTCOUNT**, DAX đếm các mã đơn phân biệt trên **toàn tập**, nên là **7**, không phải 9. **Distinct Count không cộng được qua các nhóm có thể chồng lấn**.

## 13. Kiểm tra chất lượng trước khi công bố số từ Data Model

### 13.1. Kiểm tra ở cấp nguồn, query và model

| Lớp | Cần kiểm tra | Kỳ vọng dữ liệu bài |
|---|---|---|
| **Excel Table nguồn** | Đúng bảng, cột, kiểu và số dòng; không có dòng ngoài Table. | 10 dòng đơn hàng; 4 dòng sản phẩm. |
| **Power Query fact** | Lọc COMPLETED, tính tiền, không xóa lỗi vô căn cứ. | 9 dòng; NetSalesVND tổng 2.245.000. |
| **Power Query dimProduct** | ProductID không rỗng và duy nhất. | 4 ProductID P01–P04. |
| **Power Query dimDate** | Ngày liên tục, không lặp, bao phủ hai tháng. | 61 ngày từ 01/10 tới 30/11. |
| **Data Model** | Có đủ 3 bảng đúng query, kiểu và lần nạp. | factOrderLines, dimProduct, dimDate. |
| **Relationships** | Hai quan hệ một–nhiều, đúng khóa và phía chiều. | ProductID; OrderDate → Date. |
| **DAX và PivotTable** | Chỉ số, đơn vị, filter context, tổng theo tháng/sản phẩm. | 635.000 + 1.610.000 = 2.245.000. |

### 13.2. Kiểm tra mã sản phẩm chưa ánh xạ

Nếu thêm một dòng giao dịch với **ProductID = P99** nhưng không bổ sung P99 vào dimProduct, dòng fact có thể vẫn tồn tại và được tính vào tổng tiền; khi PivotTable phân theo **ProductName/Category**, nó không có thuộc tính tương ứng và có thể xuất hiện ở **(Blank)**.

Đối soát cần trả lời:

- **Có bao nhiêu dòng fact không tìm thấy ProductID ở chiều?**
- **Tổng NetSalesVND của các dòng đó là bao nhiêu?**
- **Nguồn dữ liệu nào là chủ sở hữu việc ánh xạ mã?**
- **Có đang vô tình loại (Blank) khỏi một visual, làm tổng phân nhóm không bằng tổng fact không?**

Một phương án quản trị là dùng **thành viên “Chưa ánh xạ”** theo quy tắc mô hình được xác nhận, giữ nguyên tiền giao dịch và báo cảnh báo chất lượng. **Không tự gán P99 sang một sản phẩm có thật** chỉ để mất nhóm trống.

### 13.3. Kiểm tra duplicate ở phía chiều

Nếu `dimProduct` có thêm một dòng **P02** lặp, **ProductID không còn là khóa phía một**. Excel Data Model có thể từ chối tạo quan hệ phù hợp hoặc báo vấn đề uniqueness. Phải xử lý mâu thuẫn ở nguồn/Power Query trước khi công bố; đừng tự giữ bản đầu tiên mà bỏ bản còn lại khi không có quy tắc nghiệp vụ.

**Khác biệt với Merge:** Nếu dùng Power Query Merge rồi Expand fact với bảng sản phẩm có hai P02, các dòng bán P02 có thể bị **nhân đôi** trước khi nạp. Việc chỉ xây quan hệ có ràng buộc khóa phía một giúp làm rõ cấu trúc mô hình, nhưng **không thay thế kiểm tra dữ liệu đầu vào**.

### 13.4. Kiểm tra bảng lịch thiếu phạm vi

Nếu `dimDate` kết thúc ngày 30/11 nhưng fact sau này chứa đơn hoàn tất **01/12**, khoản tiền đó có thể không được phân vào tháng **2026-12** khi dùng YearMonth từ dimDate. Cần:

1. Phát hiện ngày fact nhỏ hơn `MIN(dimDate[Date])` hoặc lớn hơn `MAX(dimDate[Date])`.
2. Mở rộng lịch đủ phạm vi theo chính sách đã chọn.
3. Refresh **dimDate**, fact, quan hệ/measure/PivotTable và đối soát lại.
4. Không đổi ngày giao dịch thành một ngày trong tháng 11 chỉ để làm nó khớp.

## 14. Lưu ý về kiểu dữ liệu, tiền và định nghĩa ngày

### 14.1. ID không phải đại lượng số học

`OrderID`, `LineID`, `ProductID` là **mã định danh**, cần lưu kiểu text khi có số 0 đầu hoặc các ký tự đặc biệt. Nếu một bên lưu `"0012"` và bên kia lưu **12**, quan hệ có thể không khớp theo quy tắc nghiệp vụ. Đổi cách hiển thị không tự khôi phục giá trị mã gốc đã mất.

### 14.2. Tiền tệ và độ chính xác

Không được cộng tiền USD với VND mà chưa có quy tắc quy đổi. Nếu có nhiều tiền tệ, cần lưu **CurrencyCode**, loại tỷ giá, thời điểm tỷ giá và cột tiền đã quy đổi theo KPI có thẩm quyền.

Với số tiền, lựa chọn **Fixed Decimal Number** trong Power Query/Power Pivot và quy tắc làm tròn đã được phê duyệt có thể hữu ích. Cần kiểm tra giới hạn kiểu số, đơn vị và thứ tự tính toán; việc làm tròn ở từng dòng có thể cho kết quả khác việc cộng số thập phân rồi làm tròn cuối cùng.

### 14.3. Ngày nghiệp vụ khác thời điểm tải

`OrderDate` đang đại diện cho **ngày bán theo giờ Việt Nam**, không phải ngày workbook được mở hoặc query được làm mới. Nếu hệ thống nguồn chứa timestamp UTC, phải quy đổi theo giờ nghiệp vụ trước khi lấy Date. Đồng thời ghi **refresh time** riêng để người xem biết dữ liệu mới đến lúc nào; không dùng refresh time thay cho ngày giao dịch.

## 15. Làm mới dữ liệu mà không làm sai model

Sau khi bổ sung hoặc sửa dữ liệu ở **Excel Table nguồn**:

1. Xác nhận dòng mới nằm **bên trong đúng Table**, đủ cột/kiểu và không trùng LineID.
2. Kiểm tra các query **factOrderLines**, **dimProduct**, **dimDate** có trạng thái nguồn hợp lệ.
3. Chạy **Data → Refresh All** hoặc quy trình refresh tương ứng; kiểm tra từng query được làm mới thành công.
4. Mở Data Model/PivotTable và xác nhận **số dòng, ngày mới, sản phẩm mới** đã vào model. Có thể cần thao tác Refresh PivotTable theo cấu hình.
5. Đối soát lại **Net Sales VND, Qty Sold, Sales Lines, Orders** với bảng nguồn theo cùng phạm vi.
6. Ghi lại mốc cập nhật, người xác nhận và cảnh báo nếu thiếu một phần nguồn.

**Không nhầm thời điểm nguồn thay đổi với thời điểm PivotTable hiển thị thay đổi.** Một truy vấn Power Query có thể refresh thất bại trong khi PivotTable còn giữ dữ liệu cũ; vì vậy chỉ nhìn dashboard vẫn có số không chứng minh rằng refresh thành công.

### 15.1. Ví dụ có thêm dòng bán

Giả sử thêm đúng **một dòng vào tblOrderLineRaw**:

| LineID | OrderID | OrderDate | ProductID | Quantity | UnitPriceVND | DiscountPct | Status |
|---|---|---|---|---:|---:|---:|---|
| **L11** | **O109** | **28/11/2026** | **P03** | **1** | **300.000** | **0%** | **COMPLETED** |

L11 hợp lệ, ngày nằm trong phạm vi dimDate, ProductID tồn tại trong dimProduct và mã đơn mới không trùng. Sau khi Refresh:

| Đại lượng | Trước bổ sung | Sau bổ sung |
|---|---:|---:|
| **Dòng nguồn** | 10 | **11** |
| **Dòng fact COMPLETED** | 9 | **10** |
| **Đơn phân biệt COMPLETED** | 7 | **8** |
| **Số lượng chiếc COMPLETED** | 14 | **15** |
| **Net Sales tháng 11** | 1.610.000 | **1.910.000 VND** |
| **Net Sales P03 toàn kỳ** | 840.000 | **1.140.000 VND** |
| **Net Sales cả hai tháng** | 2.245.000 | **2.545.000 VND** |

Nếu chỉ thấy tổng cũ, kiểm tra lần lượt: **L11 đã nằm trong Table chưa → query lọc trạng thái có giữ L11 không → query được nạp vào Model chưa → PivotTable đã Refresh chưa → bộ lọc có loại tháng 11/P03 không**.

### 15.2. Ngày mới hoặc sản phẩm mới có thể cần cập nhật chiều

Nếu bổ sung một dòng bán **tháng 12** hoặc **sản phẩm P05**, không chỉ cần refresh fact; còn phải bảo đảm:

- `dimDate` bao phủ tháng 12.
- `dimProduct` có P05 đã được kiểm tra ánh xạ.
- Quan hệ vẫn giữ khóa một–nhiều hợp lệ và kết quả tổng không rơi vào nhóm thiếu.

Điều này giải thích vì sao việc thiết kế **ba query độc lập** và kiểm tra **mỗi lần nạp** quan trọng hơn chỉ làm một PivotTable có thể đổi trường.

## 16. Những lỗi thường gặp và cách xác định nguyên nhân

| Hiện tượng | Nguyên nhân có thể | Hành động kiểm tra |
|---|---|---|
| **Không thấy bảng trong PivotTable Fields của Data Model** | Query mới **Only Create Connection** nhưng chưa chọn **Add this data to the Data Model**. | Xem lại Load To của query và mở Model. |
| **Chỉ thấy dữ liệu trong worksheet, không có quan hệ** | Query đã tải thành Table ra sheet nhưng chưa vào Model. | Kiểm tra mục tiêu load; nạp đủ các query vào Model. |
| **Không tạo được quan hệ ProductID** | Phía dimProduct có **ProductID trùng/blank**, hoặc kiểu khóa không tương thích. | Kiểm tra tính duy nhất và kiểu ID, không tự khử trùng mù quáng. |
| **PivotTable hiện tổng giống nhau cho mọi sản phẩm** | Quan hệ không có hiệu lực, đặt nhầm trường, hoặc measure bỏ lọc. | Kiểm tra Diagram View, trường từ dimProduct và công thức DAX. |
| **Tháng 11 cao hơn 150.000 VND** | L10 **CANCELLED** chưa bị loại khỏi fact hoặc KPI. | Kiểm tra Applied Steps `Status = COMPLETED`. |
| **Tổng tháng khớp nhưng có nhóm (Blank)** | Ngày ngoài bảng lịch hoặc sản phẩm không tìm thấy, hoặc khóa thiếu. | Đối soát orphan và ngày ngoài phạm vi. |
| **Ngày hiển thị sai tháng** | Kiểu Date bị hiểu sai tháng/ngày, hoặc lấy UTC chưa quy đổi. | Kiểm tra ngày gốc, locale và quy tắc ngày nghiệp vụ. |
| **Đếm 9 đơn tháng 11?** | Nhầm `COUNTROWS`/COUNT của mã đơn với DISTINCTCOUNT. | Với mẫu gốc, tháng 11 **6 dòng và 5 đơn**, toàn kỳ **9 dòng và 7 đơn**. |
| **Không có dữ liệu tháng mới sau refresh** | dimDate chưa mở rộng, nguồn chưa vào Table hoặc refresh thất bại. | Kiểm tra từng lớp nguồn → query → model → Pivot. |
| **AOV tổng không bằng trung bình AOV các tháng** | Mẫu số số đơn khác nhau theo tháng. | Tính **tổng tiền / tổng đơn phân biệt** trên toàn tập. |
| **Workbook nặng/chậm** | Nạp cả bảng lớn ra worksheet lẫn Model, cột không dùng, danh mục mất chuẩn. | Chỉ nạp cột cần, connection-only + Model khi phù hợp; kiểm tra hiệu năng trên dữ liệu thật. |

**Không dùng giải pháp “sửa số trực tiếp trong PivotTable”**. Phải xác định tầng nào gây lỗi, sửa tầng đó và đối soát lại. Nếu số liệu không thể đối soát, báo cáo cần gắn nhãn **chưa được xác minh** thay vì công bố như kết quả chính thức.

## 17. Bài thực hành có đáp án

Dùng lại hai Excel Tables **tblOrderLineRaw** (10 dòng L01–L10) và **tblProductRaw** (4 sản phẩm) tại mục 4. Tất cả số tiền VND và quy tắc KPI giữ nguyên, **chưa bổ sung L11** trừ khi câu hỏi yêu cầu.

### Yêu cầu

1. **Nhận diện ba bảng:** Nêu tên query, grain, khóa duy nhất (nếu có) và khóa tham chiếu của `factOrderLines`, `dimProduct`, `dimDate`. Giải thích vì sao OrderID được phép lặp trong fact.
2. **Làm sạch đơn hàng:** Nêu các bước Power Query để biến 10 dòng nguồn thành fact đủ điều kiện. Fact còn bao nhiêu dòng? Tổng NetSalesVND và số đơn phân biệt là bao nhiêu?
3. **Tạo bảng lịch:** Viết hoặc giải thích cách tạo ngày liên tục từ 01/10/2026 đến 30/11/2026, tạo YearMonth và xác định số dòng lịch.
4. **Nạp mô hình:** Trình bày thao tác **Close & Load To** để cả ba query vào Excel Data Model nhưng không tạo ba bản sao worksheet. Nếu chỉ chọn **Only Create Connection**, đã đủ chưa?
5. **Tạo quan hệ và DAX:** Nêu hai quan hệ một–nhiều và công thức DAX cho **Net Sales VND**, **Orders** và **AOV VND**.
6. **PivotTable kiểm chứng:** Tính Net Sales VND theo tháng và theo sản phẩm, kiểm tra tổng. Sản phẩm nào có tiền bán cao nhất? Vì sao cộng Distinct Count số đơn theo sản phẩm không được dùng làm số đơn toàn kỳ?
7. **Sau khi cập nhật:** Thêm dòng **L11/O109, 28/11/2026, P03, số lượng 1, đơn giá 300.000 VND, giảm 0%, COMPLETED**. Dự đoán số dòng fact, số đơn, tổng tiền tháng 11 và tổng hai tháng sau refresh.
8. **Xử lý lỗi:** Nếu thêm một dòng dimProduct trùng ProductID **P02**, hoặc thêm một dòng fact với ProductID **P99**, hãy đề xuất cách kiểm tra và khắc phục an toàn, không tự sửa doanh thu hay xóa giao dịch.

### Đáp án tự đối chiếu

**1. Bảng và grain:**

| Query | Một dòng | Khóa/quan hệ |
|---|---|---|
| `factOrderLines` | Một dòng sản phẩm của một đơn **COMPLETED**. | LineID duy nhất; ProductID và OrderDate là khóa tham chiếu. |
| `dimProduct` | Một sản phẩm hiện hành. | ProductID duy nhất. |
| `dimDate` | Một ngày. | Date duy nhất, liên tục. |

OrderID lặp hợp lệ khi một đơn có nhiều dòng hàng: O101 gồm L01/L02, O106 gồm L07/L08.

**2. Kết quả lọc:** đổi kiểu, kiểm tra khóa và giá trị, giữ **Status = COMPLETED**, tính GrossVND và NetSalesVND theo dòng. Fact còn **9 dòng**, **7 OrderID phân biệt**, **14 chiếc**, NetSalesVND **2.245.000 VND**. L10 không được tính vì CANCELLED.

**3. Bảng lịch:** dùng `List.Dates(#date(2026,10,1),61,#duration(1,0,0,0))`, chuyển sang Table có cột Date kiểu date, bổ sung Year, MonthNo, YearMonth; kết quả **61 ngày duy nhất**, bao trùm cả 30/11.

**4. Nạp:** với mỗi query dùng **Close & Load To... → Only Create Connection + Add this data to the Data Model**. Phải **chọn cả hai ý**, không chỉ Only Create Connection. Trong Model cần đủ **9 dòng fact, 4 dòng sản phẩm và 61 dòng lịch**.

**5. Quan hệ và measures:**

- `dimProduct[ProductID]` **1 → nhiều** `factOrderLines[ProductID]`.
- `dimDate[Date]` **1 → nhiều** `factOrderLines[OrderDate]`.
- Net Sales VND: `=SUM(factOrderLines[NetSalesVND])`.
- Orders: `=DISTINCTCOUNT(factOrderLines[OrderID])`.
- AOV VND: `=DIVIDE([Net Sales VND],[Orders])`.

**6. PivotTable:**

- Tháng 10 **635.000 VND**; tháng 11 **1.610.000 VND**; cả kỳ **2.245.000 VND**.
- P01 **570.000**, P02 **435.000**, P03 **840.000**, P04 **400.000 VND** → **P03** cao nhất.
- Số đơn theo từng sản phẩm lần lượt **3, 2, 3, 1**; cộng bằng **9**, nhưng tổng đơn phân biệt là **7** vì hai đơn O101/O106 xuất hiện ở nhiều nhóm sản phẩm.

**7. Khi thêm L11 đúng nguồn và refresh:** fact **10 dòng**, **8 đơn phân biệt**, **15 chiếc**, tháng 11 **1.910.000 VND**, tổng hai tháng **2.545.000 VND**; tiền của P03 toàn kỳ thành **1.140.000 VND**.

**8. Hai lỗi:**

- **P02 trùng ở dimProduct:** kiểm tra dữ liệu nguồn, owner và phiên bản; chỉ xây quan hệ khi ProductID của chiều duy nhất theo grain đã phê duyệt. Không xóa bừa một phiên bản để ép Excel tạo quan hệ.
- **P99 không tìm thấy:** lập danh sách fact chưa ánh xạ và tổng tiền tương ứng; kiểm tra bản ghi sản phẩm, kiểu mã và ngày hiệu lực. Bảo toàn dòng giao dịch, gắn cảnh báo hoặc nhóm chưa ánh xạ phù hợp; không tự gán P99 thành P01/P02.

### Bài mở rộng

Giả sử doanh nghiệp cần báo cáo **ngày đặt**, **ngày giao** và **ngày hoàn tiền** trên cùng fact. Hãy đề xuất vai trò của từng cột ngày và cách quản lý nhiều quan hệ tới dimDate; giải thích vì sao **một quan hệ ngày đang hoạt động** không tự thay thế các cách định nghĩa kỳ nghiệp vụ còn lại. Đây là bài gợi mở về **role-playing date dimension** và các measure theo vai trò ngày, cần thiết kế riêng trước khi dùng trong báo cáo.

## 18. Checklist trước khi dùng mô hình Excel cho báo cáo BI

- [ ] Đã xác định rõ **grain, khóa dòng fact và khóa duy nhất mỗi chiều**.
- [ ] Hai Excel Tables nguồn có tên rõ và dữ liệu thuộc đúng phạm vi kỳ/đơn vị.
- [ ] Power Query chuẩn hóa **kiểu ID, ngày, số lượng, tiền và phần trăm**.
- [ ] Trạng thái **COMPLETED/CANCELLED** được xử lý đúng quy tắc KPI.
- [ ] Cột tiền từng dòng có quy tắc làm tròn và có thể đối soát với nguồn.
- [ ] `dimProduct` có ProductID duy nhất, không rỗng và đầy đủ ánh xạ.
- [ ] `dimDate` có một Date/ngày, không trùng/khuyết và bao phủ fact.
- [ ] **Cả ba query đã thực sự vào Data Model**, không chỉ nằm trong Connections hay worksheet.
- [ ] Hai quan hệ một–nhiều dùng **đúng chiều, khóa và kiểu dữ liệu**.
- [ ] Measure DAX tính đúng **tổng tiền, số lượng, số dòng, đơn phân biệt và AOV**.
- [ ] PivotTable dùng **trường chiều từ dimDate/dimProduct**, measure từ model và các filter được hiểu rõ.
- [ ] Tổng theo tháng, sản phẩm và Grand Total **khớp 2.245.000 VND** của dữ liệu bài.
- [ ] Có kiểm tra **(Blank), ProductID không ánh xạ, ngày ngoài bảng lịch và khóa trùng**.
- [ ] Sau mỗi lần cập nhật, đã Refresh và xác nhận **số dòng, số tiền, số đơn** mới.
- [ ] Khi xuất/chia sẻ workbook, quyền truy cập phù hợp; **Data Model/PivotTable không thay thế cơ chế phân quyền nguồn**.
- [ ] Các cảnh báo dữ liệu thiếu hoặc sai được xử lý trước khi công bố KPI cho quyết định kinh doanh.

**Kết luận:** Để nạp ba bảng **đơn hàng, sản phẩm và lịch** vào mô hình Excel đáng tin, cần đi từ **dữ liệu có độ hạt và khóa rõ ràng**, xử lý bằng **Power Query**, nạp đúng tùy chọn **Add this data to the Data Model**, tạo **quan hệ một–nhiều**, rồi dùng **Power Pivot/DAX và PivotTable** để kiểm chứng. Lợi ích của mô hình không chỉ là bỏ bớt các phép tra cứu thủ công: nó cho phép tổ chức KPI tập trung, phân tích theo nhiều chiều và kiểm soát số liệu qua các lần làm mới — với điều kiện mọi kết quả đều được **đối soát với dữ liệu nguồn và ngữ cảnh nghiệp vụ**.
