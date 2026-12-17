# Tạo measure doanh thu và đếm số khách duy nhất bằng DAX

## 1. Measure giúp Power Pivot trả lời câu hỏi kinh doanh như thế nào?

Một PivotTable bán hàng có thể cần hiển thị **doanh thu thuần**, **số khách đã mua hàng** và **doanh thu bình quân trên mỗi khách** theo tháng, khu vực hoặc sản phẩm. Nếu đếm các dòng dữ liệu, một khách mua nhiều lần sẽ bị tính nhiều lần; nếu cộng số khách của từng khu vực, một người mua ở hai khu vực sẽ bị tính thành hai khách. Vì vậy, cách tổ chức dữ liệu và phép tổng hợp quyết định độ tin cậy của báo cáo.

Trong chương **Power Pivot trong Excel** của module **BUSINESS_INTELLIGENCE**, chúng ta dùng **DAX (Data Analysis Expressions)** để tạo **measure** chung trong Data Model. Measure không chỉ là một công thức ô; nó được tính lại theo **ngữ cảnh lọc** từ PivotTable, slicer, chiều thời gian, khu vực và quan hệ dữ liệu. Cùng định nghĩa chỉ số có thể được tái sử dụng trong nhiều PivotTable/PivotChart và là nền tảng tư duy khi chuyển sang Power BI, Tableau hoặc Looker.

Ba câu hỏi trung tâm của bài:

1. Làm thế nào để tạo measure **doanh thu thuần VND** không cộng trùng các dòng?
2. Làm thế nào để đếm **khách hàng duy nhất có giao dịch hợp lệ** thay vì đếm dòng đơn hoặc toàn bộ khách trong danh mục?
3. Vì sao kết quả đếm duy nhất ở hàng **Grand Total** có thể **khác tổng các dòng con**, và kiểm thử điều đó ra sao?

Kết quả mong đợi: người học có thể tạo Data Model có quan hệ đúng, viết measure `SUM` và `DISTINCTCOUNT`, giải thích `filter context`, tính tỷ lệ có mẫu số phù hợp, xử lý khách thiếu mã, kiểm tra số liệu mẫu và phát hành PivotTable có thể đối soát.

## 2. Phân biệt Data Model, calculated column và measure

| Thành phần | Nó là gì? | Ví dụ áp dụng |
|---|---|---|
| **Data Model** | Tập các bảng và quan hệ dùng chung bên trong workbook | `FactSalesLine` liên kết với `DimDate`, `DimRegion` và `DimCustomer`. |
| **Calculated column** | Một giá trị được tính và lưu cho **từng hàng** trong bảng của model | Tạo mã nhóm từ một thuộc tính hàng, khi cần thiết. |
| **Measure** | Phép tính đánh giá **tại thời điểm truy vấn**, theo ngữ cảnh lọc của Pivot | `SUM(NetAmountVND)` theo tháng/khu vực; `DISTINCTCOUNT(CustomerID)`. |
| **PivotTable/PivotChart** | Giao diện chọn cấp phân nhóm và trình bày measure | Năm–tháng ở Rows, vùng ở Columns, measure ở Values. |

**Không tạo một cột tính “doanh thu tháng” trên từng dòng rồi cộng các tổng tháng lặp lại.** Trong trường hợp cơ bản, measure `SUM` trên tiền đã chuẩn hóa ở **grain dòng hàng** là thích hợp. Measure đếm khách dùng `DISTINCTCOUNT` trên mã khách có mặt trong các giao dịch hợp lệ, không dùng `COUNTROWS` trên fact rồi gọi đó là số khách.

Trong Power Pivot, measure còn được gọi là **explicit measure** khi tự tạo và đặt tên rõ. Một PivotTable dùng phép tổng hợp tự động (*implicit aggregation*) có thể tính Sum hoặc Count, nhưng **measure tường minh** cho phép kiểm soát định nghĩa nghiệp vụ, tái sử dụng và kiểm thử tốt hơn.

### Hai mức dữ liệu không được nhầm

- **Grain của fact:** một hàng tương ứng một dòng sản phẩm trong đơn, khóa `OrderID + LineID`. Hai sản phẩm của cùng đơn là **hai dòng**, không phải hai đơn.
- **Grain của khách:** một `CustomerID` đại diện một khách theo chính sách định danh được duyệt. Một khách có thể có nhiều đơn, nhiều dòng và mua ở nhiều khu vực.

Khi PivotTable thay đổi Row/Column filters, **measure được tính lại trên tập fact còn hiệu lực**. Đó là lý do measure đếm khách khác một công thức cộng các con số đã tổng hợp sẵn.

## 3. Mô hình sao tối thiểu trước khi viết DAX

Xây một mô hình có các bảng sau:

| Bảng | Grain | Khóa/thuộc tính thiết yếu |
|---|---|---|
| **`FactSalesLine`** | Một dòng sản phẩm của một đơn hợp lệ | `OrderID`, `LineID`, `BusinessDate`, `CustomerID`, `RegionCode`, `ProductID`, `NetAmountVND`. |
| **`DimDate`** | Một ngày kinh doanh, không trùng | `Date` duy nhất, `Year`, `YearMonth`, `MonthStart`. |
| **`DimRegion`** | Một khu vực hợp lệ | `RegionCode` duy nhất và tên vùng. |
| **`DimCustomer`** | Một khách hợp lệ trong danh mục mẫu | `CustomerID` duy nhất, tên hoặc mã hiển thị nếu được phép. |

~~~mermaid
flowchart TD
    D["DimDate\n1 dòng / Date"] -->|"1:n lọc theo BusinessDate"| F["FactSalesLine\n1 dòng / OrderID + LineID"]
    R["DimRegion\n1 dòng / RegionCode"] -->|"1:n"| F
    C["DimCustomer\n1 dòng / CustomerID"] -->|"1:n"| F
    F --> M["DAX measures\nNet Revenue / Purchased Customers / Orders"]
    M --> P["PivotTable và PivotChart"]
~~~

Quan hệ nên có **bảng dimension ở phía một** (khóa duy nhất), fact ở phía nhiều. Bộ lọc từ `DimDate` hoặc `DimRegion` phải đi tới đúng các dòng `FactSalesLine`. Trong ví dụ học tập, không có khách trùng ID hoặc bản ghi đến muộn, không có thay đổi vùng lịch sử, và tất cả dòng fact đã hợp lệ.

Với dữ liệu thật, phải kiểm tra:

- **Khóa và tính duy nhất:** mỗi cặp `OrderID, LineID` duy nhất; `DimCustomer[CustomerID]`, `DimRegion[RegionCode]` và `DimDate[Date]` không có khóa lặp.
- **Quan hệ có đủ bản ghi:** mã khách, vùng và ngày trong fact tìm được bản ghi dimension tương ứng; khóa chưa biết được xử lý theo data contract, không âm thầm bỏ doanh thu.
- **Kiểu dữ liệu:** `NetAmountVND` là số, `BusinessDate` là Date thật, mã đơn và mã khách là Text; tránh mất số 0 đầu.
- **Định nghĩa tiền:** dữ liệu dòng hàng đã phân bổ đúng giảm giá và điều chỉnh, để `SUM(NetAmountVND)` phản ánh **doanh thu thuần**, không phải tổng hóa đơn nhân theo số dòng.
- **Thời điểm và quyền:** kỳ dùng ngày kinh doanh tại Việt Nam; những báo cáo có yêu cầu bảo mật cần áp quyền tại nguồn/chỗ phát hành chứ không dựa vào slicer Excel.

**Nếu nối fact vào nhiều phiên bản cùng một mã khách hoặc cửa hàng mà không chọn đúng phiên bản hiệu lực**, phép nối có thể nhân số tiền. `SUM` và `DISTINCTCOUNT` không tự chữa lỗi mô hình.

## 4. Dữ liệu xuyên suốt: 8 đơn, 10 dòng, 6 khách

Đây là **dữ liệu giả định** của một doanh nghiệp bán hàng tại Việt Nam, không phải dữ liệu thật. Bảng `FactSalesLine` có **10 dòng sản phẩm của 8 đơn PAID**, doanh thu ở **VND**, không có hoàn tiền/hủy, không trùng dòng và đã chuẩn hóa theo ngày kinh doanh **Asia/Ho_Chi_Minh**. Hai tháng 06/2026 và 07/2026 đều được xác minh tại snapshot **01/08/2026 08:00 giờ Việt Nam**. Mỗi đơn chỉ thuộc **một khách và một vùng bán**; một khách có thể mua ở nhiều vùng/tháng.

| BusinessDate | OrderID | LineID | CustomerID | RegionCode | ProductID | NetAmountVND |
|---|---|---:|---|---|---|---:|
| 2026-06-02 | O101 | 1 | C01 | BAC | P_A | 800.000 |
| 2026-06-02 | O101 | 2 | C01 | BAC | P_B | 200.000 |
| 2026-06-03 | O102 | 1 | C02 | BAC | P_B | 300.000 |
| 2026-06-05 | O103 | 1 | C03 | NAM | P_C | 700.000 |
| 2026-06-08 | O104 | 1 | C04 | NAM | P_A | 1.000.000 |
| 2026-06-08 | O104 | 2 | C04 | NAM | P_B | 200.000 |
| 2026-07-02 | O105 | 1 | C01 | BAC | P_C | 500.000 |
| 2026-07-03 | O106 | 1 | C05 | NAM | P_D | 900.000 |
| 2026-07-04 | O107 | 1 | C06 | BAC | P_B | 100.000 |
| 2026-07-05 | O108 | 1 | C01 | NAM | P_C | 600.000 |

Để tái tạo: tạo Excel Table tên **`tblSalesLine`** với bảy cột như bảng, nhập ngày dưới dạng **Date**, số tiền là **Number**, `OrderID`/`CustomerID`/`RegionCode`/`ProductID` là Text. Đừng gõ dấu chấm ngăn nghìn như một phần của chuỗi; dùng Number Format sau khi nhập số. Lưu ý **O101 và O104 mỗi đơn có hai dòng**, không được đếm thành hai đơn.

Tạo thêm:

- **`DimRegion`:** `BAC = Bắc`, `NAM = Nam`, khóa `RegionCode` không trùng.
- **`DimCustomer`:** sáu khóa `C01` đến `C06`, mỗi khách một hàng. Bảng này là danh mục **đủ sáu khách có mua** chỉ trong ví dụ; trên nguồn thật nó có thể chứa thêm khách chưa từng mua.
- **`DimDate`:** ngày liên tục từ **01/06/2026 đến 31/07/2026**, một hàng mỗi ngày, kèm `Year` và `YearMonth`. `YearMonth` có thể là text `2026-06`/`2026-07` hoặc `MonthStart` dạng Date; giữ năm trong khóa tháng.

### 4.1. Các con số đối soát độc lập

| Phạm vi | Doanh thu thuần (VND) | Số đơn duy nhất | Số khách duy nhất |
|---|---:|---:|---:|
| **Tất cả** | **5.300.000** | **8** | **6** |
| **Bắc** | **1.900.000** | **4** | **3** |
| **Nam** | **3.400.000** | **4** | **4** |
| **06/2026** | **3.200.000** | **4** | **4** |
| **07/2026** | **2.100.000** | **4** | **3** |

Doanh thu theo vùng: **1.900.000 + 3.400.000 = 5.300.000 VND**. Theo tháng: **3.200.000 + 2.100.000 = 5.300.000 VND**. Nhưng **3 + 4 = 7 không phải 6 khách**, vì **C01** có giao dịch cả Bắc và Nam; tương tự **4 + 3 = 7 không phải 6 khách** giữa hai tháng, vì C01 mua cả tháng 6 và tháng 7.

Đây là trọng tâm của bài: **doanh thu cộng được trên các tập giao dịch không chồng lặp, số khách duy nhất thường không cộng được giữa các nhóm chồng lặp về khách**.

### 4.2. Đếm khách ở cấp đơn không thay đổi grain dòng hàng

| CustomerID | Các đơn có mua | Doanh thu (VND) |
|---|---|---:|
| C01 | O101, O105, O108 | **2.100.000** |
| C02 | O102 | **300.000** |
| C03 | O103 | **700.000** |
| C04 | O104 | **1.200.000** |
| C05 | O106 | **900.000** |
| C06 | O107 | **100.000** |
| **Tổng** | **8 đơn** | **5.300.000** |

Ở O101, hai dòng `800.000 + 200.000 = 1.000.000` đều thuộc **C01**, nhưng C01 vẫn chỉ là **một khách** khi đếm khách duy nhất. Ở O104 cũng vậy với C04.

## 5. Đưa dữ liệu vào Power Pivot và tạo quan hệ

Các bước dưới đây mang tính **hướng dẫn theo nguyên tắc giao diện Excel hỗ trợ Power Pivot**; tên tab và khả năng có thể khác theo phiên bản, license, nền tảng hoặc cấu hình tổ chức. Không phải mọi bản Excel (đặc biệt trên một số nền tảng không phải Windows) đều có cùng add-in Power Pivot.

1. **Chuẩn hóa nguồn:** tạo bốn Excel Table hoặc bốn query với tên/kiểu cột chính xác; phát hiện trùng khóa fact và dimension trước khi nạp.
2. **Bật Power Pivot** nếu phiên bản cho phép: kiểm tra Add-ins của Excel và add-in Microsoft Power Pivot for Excel, sau đó mở thẻ **Power Pivot**.
3. **Nạp vào Data Model:** với dữ liệu qua Power Query, chọn hình thức nạp phù hợp như **Only Create Connection** và **Add this data to the Data Model**; với Excel Table, dùng thao tác thêm Table vào Data Model của phiên bản đang dùng. Không chỉ tạo PivotTable từ một vùng bảng thông thường nếu mục tiêu là measure DAX trong model.
4. **Mở Power Pivot → Manage**, vào **Diagram View** hoặc công cụ quản lý quan hệ tương ứng. Thiết lập `DimDate[Date] → FactSalesLine[BusinessDate]`, `DimRegion[RegionCode] → FactSalesLine[RegionCode]`, `DimCustomer[CustomerID] → FactSalesLine[CustomerID]`.
5. **Xác minh chiều lọc và cardinality:** dimension có một khóa duy nhất; fact có nhiều dòng tương ứng; chọn trường dimension cho Rows/Slicers thay vì dùng tên vùng nhập tự do trong fact.
6. **Tạo PivotTable từ Data Model** sau khi các quan hệ đã được kiểm tra.

Không nối `FactSalesLine` với bảng tổng doanh thu theo tháng một cách tùy ý rồi cộng cả hai: đó là hai grain khác nhau. Nếu cần bảng tổng hợp hiệu năng cao, phải định nghĩa rõ vai trò và measure của từng bảng.

### Kiểm tra nhanh trước khi tạo measure

Trong danh sách trường của model, kiểm tra `FactSalesLine` có **10 dòng**; `DimRegion` có **2 khóa**; `DimCustomer` có **6 khóa**; `DimDate` có đủ các ngày trong kỳ. Nếu PivotTable chỉ tính được một tổng nhưng chọn YearMonth không làm đổi số, cần kiểm tra **quan hệ DimDate–FactSalesLine** và kiểu cột ngày, không vội viết công thức DAX phức tạp để bù lỗi mô hình.

## 6. Tạo measure doanh thu thuần bằng SUM

**Định nghĩa nghiệp vụ trong bài:** doanh thu thuần là tổng `NetAmountVND` của các dòng hàng thuộc đơn **PAID hợp lệ**, đã phân bổ giảm giá/điều chỉnh. Vì fact mẫu chỉ chứa những dòng hợp lệ đó, measure có thể dùng `SUM` trực tiếp:

~~~dax
Net Revenue VND =
    SUM ( FactSalesLine[NetAmountVND] )
~~~

**Cách nhập trong Excel:** tại **Power Pivot → Measures → New Measure** (hoặc công cụ tạo measure tương đương), chọn bảng lưu measure `FactSalesLine`, đặt tên `Net Revenue VND`, và nhập **biểu thức**:

~~~dax
=SUM ( FactSalesLine[NetAmountVND] )
~~~

Ở chế độ **Calculation Area** của Power Pivot, cú pháp thể hiện tên measure và biểu thức có thể dùng `:=` thay vì ký pháp `=` thường gặp trong ví dụ DAX:

~~~dax
Net Revenue VND:=SUM(FactSalesLine[NetAmountVND])
~~~

Ba cách hiển thị trên là **cùng một logic**; dùng định dạng thích hợp với giao diện đang nhập, không dán cả tên measure vào ô biểu thức của hộp thoại New Measure. Đặt Number Format theo **số nguyên VND**, hoặc định dạng Currency/Whole Number phù hợp tổ chức. Quy tắc làm tròn hiển thị không được thay đổi tổng tiền đang tính trên số gốc.

### Measure hoạt động ra sao khi lọc?

- Không có lọc vùng/tháng: `SUM` cộng **10 dòng = 5.300.000 VND**.
- Chọn `BAC`: chỉ các dòng thuộc Bắc đi vào phép tổng, ra **1.900.000 VND**.
- Chọn `NAM`: kết quả **3.400.000 VND**.
- Chọn `2026-06`: kết quả **3.200.000 VND**.
- Chọn `2026-07`: kết quả **2.100.000 VND**.

**`SUM` không tự xác minh điều kiện “PAID”**. Nếu nguồn thực chứa cả CANCELED, PENDING và các dòng hoàn tiền, hãy chuẩn hóa tập hợp lệ trong tầng dữ liệu hoặc đưa điều kiện trạng thái rõ ràng vào measure đã được duyệt. Không được dùng measure trực tiếp trên cột tiền hỗn hợp rồi gọi đó là doanh thu thuần.

## 7. Đếm số khách duy nhất bằng DISTINCTCOUNT

Measure thứ hai trả lời: **bao nhiêu CustomerID khác nhau có ít nhất một dòng bán hợp lệ trong phạm vi đang xem?**

~~~dax
Purchased Customers =
    DISTINCTCOUNT ( FactSalesLine[CustomerID] )
~~~

Trong hộp thoại tạo measure, đặt tên `Purchased Customers` và nhập biểu thức:

~~~dax
=DISTINCTCOUNT ( FactSalesLine[CustomerID] )
~~~

Với dữ liệu mẫu, measure trả:

| Ngữ cảnh Pivot | Các CustomerID khác nhau | Kết quả |
|---|---|---:|
| Không lọc | C01, C02, C03, C04, C05, C06 | **6** |
| Bắc | C01, C02, C06 | **3** |
| Nam | C01, C03, C04, C05 | **4** |
| 06/2026 | C01, C02, C03, C04 | **4** |
| 07/2026 | C01, C05, C06 | **3** |

**C01 xuất hiện ở cả hai vùng và cả hai tháng**, nhưng trong tổng toàn công ty C01 chỉ được đếm một lần. DAX không tính **3 + 4** tại ô Grand Total; nó tính lại `DISTINCTCOUNT` trên **tất cả dòng fact còn hiệu lực** ở ngữ cảnh tổng.

### 7.1. Phân biệt số khách đã mua và số khách trong danh mục

Trong mô hình có quan hệ lọc **từ dimension tới fact**, công thức `COUNTROWS(DimCustomer)` hoặc `DISTINCTCOUNT(DimCustomer[CustomerID])` thường đếm **các khách trong danh mục hiện được lọc trực tiếp**, không tự động giới hạn thành **khách đã phát sinh đơn ở tháng đang chọn**. Ví dụ danh mục thực có thêm C07 chưa mua, số khách trong master có thể là 7 dù fact chỉ có 6 khách mua.

Để đo **khách có mua hàng**, dùng `DISTINCTCOUNT` trên `FactSalesLine[CustomerID]` như ví dụ, sau khi kiểm tra mọi mã khách trong fact được chuẩn hóa. Còn số **khách đăng ký**, **khách đủ điều kiện** hoặc **khách đang hoạt động trong CRM** là các KPI khác, có grain và điều kiện riêng.

### 7.2. DISTINCTCOUNT có tính BLANK không?

**Có thể có.** Trong DAX, `DISTINCTCOUNT` đếm `BLANK()` như một giá trị phân biệt khi cột được đếm có dòng chứa blank. Nếu nhiều giao dịch cùng thiếu mã khách, chúng có thể được tính thành **một “khách blank”**, làm số khách đã nhận diện bị sai.

Với nguồn được duyệt **không có CustomerID blank**, measure cơ bản ở trên là đủ. Nếu doanh nghiệp muốn đếm **chỉ khách có mã không blank**, có thể dùng phiên bản minh họa sau:

~~~dax
Known Purchased Customers =
VAR n =
    COUNTROWS (
        FILTER (
            VALUES ( FactSalesLine[CustomerID] ),
            NOT ISBLANK ( FactSalesLine[CustomerID] )
        )
    )
RETURN
    IF ( ISBLANK ( n ), 0, n )
~~~

`VALUES` lấy các mã khách phân biệt trong **ngữ cảnh fact hiện tại**; `FILTER` bỏ giá trị DAX `BLANK()`; `COUNTROWS` đếm số mã còn lại. Vì `COUNTROWS` có thể trả blank khi bảng rỗng, `IF` đổi về 0 cho trường hợp không có khách nhận diện.

**Giới hạn:** chuỗi text rỗng `""`, mã “UNKNOWN” hoặc nhiều ID đại diện cho cùng một người **không được giải quyết** chỉ bằng `ISBLANK`. Cần chuẩn hóa text, chính sách dedup/master customer ID và nhóm bản ghi chưa định danh tại nguồn; luôn báo **số giao dịch/doanh thu chưa có CustomerID**. Không xóa khách vãng lai khỏi fact doanh thu chỉ để làm đẹp tỷ lệ đếm.

## 8. Filter context: vì sao cùng measure cho nhiều con số?

**Filter context** là tập điều kiện đang tác động đến kết quả measure: hàng/cột PivotTable, slicer, bộ lọc trang, các quan hệ dimension–fact và điều kiện do DAX tạo bằng `CALCULATE`. Measure không có một giá trị cố định được lưu cho tất cả người xem.

~~~mermaid
flowchart TD
    A["Pivot row: BAC"] --> F["Filter context hợp lệ"]
    B["Slicer: 2026-07"] --> F
    C["Data Model: chỉ PAID"] --> F
    F --> D["FactSalesLine lọc theo BAC + 07/2026"]
    D --> E["Net Revenue = 600.000 VND\nPurchased Customers = 2"]
~~~

Trong ví dụ, khi cả **BAC + 07/2026** được chọn, fact còn **O105 (C01, 500.000)** và **O107 (C06, 100.000)**. Vì vậy measure trả **600.000 VND, 2 khách**, không phải 1.900.000 hoặc 2.100.000 của các phạm vi khác.

### 8.1. Ma trận khu vực × tháng dùng để kiểm thử

| Khu vực | 06/2026: tiền / khách | 07/2026: tiền / khách | Tổng tiền / khách của vùng |
|---|---|---|---|
| **Bắc** | 1.300.000 / 2 | 600.000 / 2 | **1.900.000 / 3** |
| **Nam** | 1.900.000 / 2 | 1.500.000 / 2 | **3.400.000 / 4** |
| **Tổng từng tháng** | **3.200.000 / 4** | **2.100.000 / 3** | **5.300.000 / 6** |

Các khoản doanh thu của bốn ô cộng thành **5.300.000**, nhưng bốn ô khách có `2 + 2 + 2 + 2 = 8 lượt xuất hiện “khách trong ô”`, **không phải 8 khách duy nhất**. C01 xuất hiện ở ba ô: Bắc tháng 6, Bắc tháng 7, Nam tháng 7.

Thử đổi slicer tháng và quan sát: cùng measure `Purchased Customers` phải cập nhật theo tập khách thực sự mua trong kỳ, không giữ số 6 của toàn bộ hai tháng.

## 9. Tạo thêm measure hỗ trợ để đối soát và diễn giải

Để tránh người dùng nhầm **dòng hàng**, **đơn**, **khách** và **tỷ lệ**, nên tạo một nhóm measure nhỏ với tên rõ:

~~~dax
Sales Lines =
    COUNTROWS ( FactSalesLine )

Paid Orders =
    DISTINCTCOUNT ( FactSalesLine[OrderID] )

Net Revenue per Customer VND =
    DIVIDE ( [Net Revenue VND], [Purchased Customers] )

Net AOV VND =
    DIVIDE ( [Net Revenue VND], [Paid Orders] )
~~~

`DIVIDE` trả kết quả trống/`BLANK()` khi mẫu số 0 hoặc blank nếu không khai báo đối số thay thế. Đây thường là cách an toàn hơn phép chia trực tiếp cho dashboard, vì tránh báo lỗi chia cho 0. Khi không có giao dịch, hãy hiển thị **“Không có dữ liệu đủ điều kiện”** hoặc trạng thái phù hợp; đừng tùy tiện coi AOV bằng 0 nếu không có đơn.

| Measure | Không lọc | Bắc | Nam |
|---|---:|---:|---:|
| Sales Lines | **10** | 5 | 5 |
| Paid Orders | **8** | 4 | 4 |
| Purchased Customers | **6** | 3 | 4 |
| Net Revenue VND | **5.300.000** | 1.900.000 | 3.400.000 |
| Net Revenue per Customer VND | **883.333,33** | 633.333,33 | 850.000 |
| Net AOV VND | **662.500** | 475.000 | 850.000 |

**Diễn giải đúng:** “Doanh thu bình quân trên mỗi khách có mua trong kỳ” khác “giá trị vòng đời khách hàng”, khác “doanh thu bình quân mỗi đơn”. Trong ví dụ, một khách C01 có ba đơn, nên `Revenue per Customer` và AOV toàn công ty khác nhau.

**Không lấy trung bình các tỷ lệ/giá trị bình quân của vùng để ra toàn công ty.** Với doanh thu mỗi khách, phép tính đúng tại tổng là **5.300.000 / 6 ≈ 883.333,33 VND/khách**; không lấy `(633.333,33 + 850.000)/2`. Hơn nữa C01 mua ở hai vùng nên tổng số khách vùng (3+4) không phải mẫu số toàn công ty.

### 9.1. Chứng minh một cách cộng khách sai bằng DAX

Measure sau chỉ dùng **để minh họa sai lầm**, không dùng làm KPI chính:

~~~dax
Incorrect Sum of Region Customers =
    SUMX (
        VALUES ( DimRegion[RegionCode] ),
        [Purchased Customers]
    )
~~~

Tại Grand Total, nó cộng **3 khách Bắc + 4 khách Nam = 7**, trong khi measure chuẩn `Purchased Customers` trả **6**. Hai số trả lời hai đại lượng khác nhau: **7 lượt khách theo vùng** và **6 khách phân biệt toàn doanh nghiệp**.

Đối với số khách hoặc số đơn xuất hiện ở nhiều nhóm sản phẩm/địa bàn, luôn **tính DISTINCTCOUNT lại trong ngữ cảnh tổng**, không cộng các DISTINCTCOUNT đã tính ở từng nhánh.

## 10. CALCULATE, KEEPFILTERS và mẫu số tỷ trọng

`CALCULATE` đánh giá một measure trong **filter context được sửa đổi**. Đây là công cụ quan trọng nhưng cũng là nguồn lỗi khi một chỉ số “không chịu” slicer như người dùng kỳ vọng.

### 10.1. Measure doanh thu chỉ vùng Bắc

~~~dax
Net Revenue BAC VND =
    CALCULATE (
        [Net Revenue VND],
        KEEPFILTERS ( DimRegion[RegionCode] = "BAC" )
    )
~~~

Trong ngữ cảnh toàn bộ hai tháng, measure này trả **1.900.000 VND**. Nếu người dùng lọc **07/2026**, trả **600.000 VND**. `KEEPFILTERS` yêu cầu điều kiện BAC **giao với bộ lọc vùng hiện tại**, thay vì vô tình ghi đè một lựa chọn khác trên cùng cột; nếu Pivot đang ở hàng NAM, giao `NAM ∩ BAC` rỗng, không biến số Nam thành số Bắc.

Đây là measure minh họa để học `CALCULATE`. Trong báo cáo thông thường, đặt `DimRegion[RegionName]` lên Rows cùng measure `Net Revenue VND` thường đơn giản và dễ tái sử dụng hơn việc tạo hàng chục measure riêng cho từng vùng.

### 10.2. Tỷ trọng doanh thu vùng trong tổng các vùng

~~~dax
All Regions Revenue VND =
    CALCULATE (
        [Net Revenue VND],
        ALL ( DimRegion )
    )

Region Revenue Share =
    DIVIDE (
        [Net Revenue VND],
        [All Regions Revenue VND]
    )
~~~

`ALL(DimRegion)` bỏ **bộ lọc thông thường từ bảng vùng**, nhưng vẫn giữ những điều kiện khác như tháng, khách hoặc sản phẩm nếu còn tác động đến fact. Trong ví dụ **không có thêm slicer**, tỷ trọng vùng trên toàn hai tháng:

- Bắc: `1.900.000 / 5.300.000 ≈ 35,85%`.
- Nam: `3.400.000 / 5.300.000 ≈ 64,15%`.
- Trong tháng 6, mẫu số theo kỳ là **3.200.000**, nên Bắc `1.300.000 / 3.200.000 = 40,625%`, hiển thị **40,63%** khi làm tròn hai chữ số.
- Trong tháng 7, Bắc `600.000 / 2.100.000 ≈ 28,57%`.

**Đặt tên mẫu số đúng nghĩa:** “tổng các vùng trong cùng bộ lọc còn lại” khác “tổng các vùng được người dùng chọn”. Nếu người xem chỉ chọn Bắc và measure dùng `ALL(DimRegion)`, mẫu số vẫn có thể bao gồm Nam; đây có thể là thiết kế tỷ trọng đúng, nhưng cần ghi rõ. `ALL` không phải cách vượt qua chính sách bảo mật hoặc thay thế mô hình quyền dữ liệu.

**Power Pivot workbook không phải lớp bảo mật RLS tương đương Power BI Service.** Người có quyền mở/truy xuất dữ liệu trong workbook có thể tiếp cận dữ liệu khác ngoài những gì slicer đang hiển thị, tùy cách chia sẻ. Phải phân quyền ở nguồn và quá trình phân phối, không dùng filter DAX như hàng rào an ninh.

## 11. Dựng PivotTable và PivotChart từ các measure

Một bố cục PivotTable để kiểm tra:

1. Từ **Data Model**, chọn tạo PivotTable mới ở sheet `BI_Report`.
2. Đưa `DimRegion[RegionName]` vào **Rows** và `DimDate[YearMonth]` vào **Columns** (hoặc ngược lại). Dùng `YearMonth` chứa cả năm, không chỉ tên tháng “06”, “07” có thể trùng qua năm.
3. Đưa các measure **Net Revenue VND**, **Purchased Customers**, **Paid Orders**, **Net AOV VND** vào **Values**.
4. Dùng slicer `RegionName` hoặc timeline/điều khiển kỳ tương thích nếu muốn; kiểm tra chúng đang kết nối với đúng PivotTable/PivotChart.
5. Trong Value Field Settings/Measure formatting, đặt tiền là VND và số khách/đơn là **số nguyên**. Hiển thị tên measure phản ánh KPI.
6. Kiểm tra **Grand Total**: doanh thu **5.300.000 VND**, khách **6**, đơn **8**. Đừng cộng hai hàng khách vùng để “sửa” tổng thành 7.
7. Tạo PivotChart theo doanh thu bằng cột hoặc đường thời gian; số khách đặt ở biểu đồ riêng nếu thang đo khác xa doanh thu. Không đưa đồng thời VND và số khách lên một trục không ghi rõ đơn vị.

Nếu muốn PivotChart doanh thu theo tháng, một bảng đơn giản cho thấy **3.200.000 VND ở 06/2026** và **2.100.000 VND ở 07/2026**. Con số khách **4 và 3** không cộng thành 7 khách duy nhất; khi không lọc tháng, measure vẫn trả **6**.

### Kiểm tra trường hợp bộ lọc nhiều chiều

Chọn Bắc + 07/2026:

| KPI | Giá trị đúng |
|---|---:|
| Doanh thu thuần | **600.000 VND** |
| Số dòng sản phẩm | **2** |
| Số đơn duy nhất | **2** |
| Số khách duy nhất | **2** |
| Doanh thu/khách | **300.000 VND/khách** |
| AOV | **300.000 VND/đơn** |

Chọn Nam + 07/2026: **1.500.000 VND, 2 đơn, 2 khách**. C01 xuất hiện tại Nam tháng 7 **và** Bắc tháng 7, vì vậy khách duy nhất của cả tháng 7 là **3**, không phải 2 + 2 = 4.

## 12. Sai lệch thường gặp và cách chẩn đoán

| Triệu chứng | Nguyên nhân thường gặp | Cách xử lý |
|---|---|---|
| “Số khách” là 10 | Đang `COUNTROWS(FactSalesLine)`, đếm dòng hàng | Tạo `DISTINCTCOUNT(CustomerID)`. |
| “Số đơn” là 10 thay vì 8 | Đếm dòng sản phẩm, không đếm mã đơn | `DISTINCTCOUNT(OrderID)` hoặc fact đơn riêng. |
| Tổng khách ra 7 nhưng các ID thực chỉ có 6 | Cộng 3 khách Bắc với 4 khách Nam | Để DAX tính lại distinct tại Grand Total. |
| Chọn tháng 7 nhưng số khách vẫn là 6 | Đếm từ DimCustomer hoặc thiếu quan hệ DimDate–Fact | Dùng measure trên fact, xác minh quan hệ và kiểu Date. |
| Một khách thiếu ID vẫn làm số khách tăng | `DISTINCTCOUNT` đếm BLANK như một giá trị | Chuẩn hóa mã, báo coverage; dùng measure đếm khách có mã nếu KPI yêu cầu. |
| Doanh thu tăng gấp đôi sau Merge | Bảng dimension có hai phiên bản khớp một khóa, join gây fanout | Chọn đúng phiên bản/dùng surrogate key và kiểm tra grain. |
| Tổng doanh thu không khớp khi lọc sản phẩm | Giảm giá cấp đơn bị lặp trên mỗi dòng hoặc phân bổ sai | Phân bổ tiền đúng grain trước khi `SUM`. |
| DAX báo lỗi tên cột hoặc kiểu | Tên Table/cột không khớp; tiền là Text | Kiểm tra trường và Change Type trong Power Query. |
| Pivot không thấy measure | Pivot dựng từ Table thường thay vì Data Model; measure chưa được lưu | Tạo Pivot từ đúng Data Model, kiểm tra tên/bảng lưu measure. |
| Pivot không đổi sau khi nguồn thêm đơn | Chưa Refresh query/model/Pivot, vùng nguồn cố định | Kiểm tra nguồn Excel Table, Refresh All, snapshot và cache. |
| AOV/khách bình quân sai ở Grand Total | Đang AVG các giá trị bình quân từng vùng | Dùng `DIVIDE` trên tử số và mẫu số tính lại ở tổng. |
| Một dòng không xuất hiện do khóa khách không khớp | Fact có orphan customer hoặc dimension chuẩn hóa khác | Kiểm tra khóa chưa khớp, đừng âm thầm lọc mất dòng doanh thu. |

**Thứ tự điều tra thực tế:** (1) đúng kỳ/as-of, (2) đúng trạng thái PAID và doanh thu thuần, (3) đúng grain/khóa, (4) đúng quan hệ và hướng lọc, (5) đúng DAX và mẫu số, (6) đúng ngữ cảnh slicer/Pivot, (7) Refresh và quyền truy cập.

### Tránh các “cách chữa” làm nặng model

- Không bật quan hệ lọc hai chiều hoặc nối nhiều fact theo mã khách khi chưa hiểu cardinality. Điều này có thể tạo đường lọc mơ hồ hoặc nhân số tiền.
- Không tính lại cùng measure bằng nhiều cột công thức Excel khác nhau để “ép” kết quả khớp. Hãy sửa định nghĩa nguồn/model.
- Không dùng `SUMX` phức tạp thay `SUM` đơn giản nếu số tiền đã đúng ở grain dòng. `SUMX` hữu ích khi thực sự cần phép tính từng hàng, nhưng cũng có thể tốn tài nguyên hơn.
- Không dùng một sheet có dữ liệu khách định danh nhạy cảm làm báo cáo phát hành rộng rãi; tối thiểu hóa trường truy xuất và bảo vệ file/xuất dữ liệu theo chính sách.

## 13. Kiểm thử measure bằng ca có kết quả kỳ vọng

Khi viết measure xong, kiểm tra **cả số tiền, số đơn, số khách và ngữ cảnh lọc**. Bảng dưới đây dùng đúng 10 dòng gốc của mục 4; tất cả đơn đều PAID và không có khóa blank.

| Mã test | Ngữ cảnh lọc | Doanh thu (VND) | Đơn distinct | Khách distinct |
|---|---|---:|---:|---:|
| **T01** | Không lọc | **5.300.000** | **8** | **6** |
| **T02** | Chỉ Bắc | **1.900.000** | **4** | **3** |
| **T03** | Chỉ Nam | **3.400.000** | **4** | **4** |
| **T04** | Chỉ 06/2026 | **3.200.000** | **4** | **4** |
| **T05** | Chỉ 07/2026 | **2.100.000** | **4** | **3** |
| **T06** | Bắc + 06/2026 | **1.300.000** | **2** | **2** |
| **T07** | Nam + 06/2026 | **1.900.000** | **2** | **2** |
| **T08** | Bắc + 07/2026 | **600.000** | **2** | **2** |
| **T09** | Nam + 07/2026 | **1.500.000** | **2** | **2** |
| **T10** | Chỉ `ProductID = P_B` | **800.000** | **4** | **4** |
| **T11** | Chỉ `ProductID = P_A` | **1.800.000** | **2** | **2** |
| **T12** | Chỉ `ProductID = P_C` | **1.800.000** | **3** | **2** |
| **T13** | Chỉ `ProductID = P_D` | **900.000** | **1** | **1** |

**Lưu ý kiểm thử sản phẩm:** ở T10–T13, bộ lọc sản phẩm có thể đặt trên chính `FactSalesLine[ProductID]` của mẫu; khi dùng `DimProduct` trong model thực, quan hệ của bảng sản phẩm phải truyền lọc được tới fact. Tổng khách theo bốn nhóm sản phẩm là **4 + 2 + 2 + 1 = 9**, vẫn **không bằng 6** vì khách có thể mua nhiều SKU. Doanh thu theo bốn SKU cộng thành **5.300.000 VND**, vì mỗi dòng chỉ thuộc một SKU.

### Thử riêng các tình huống dữ liệu bất thường

1. **Khách không có ID:** trên bản sao dữ liệu, thêm một giao dịch `PAID` mới có `CustomerID = BLANK`. `DISTINCTCOUNT` cơ bản có thể đếm blank thành một giá trị; measure đếm khách có mã thì không. Kiểm tra doanh thu chưa có mã được báo riêng. **Không cộng giao dịch thử này vào số chuẩn 5,3 triệu của bảng gốc.**
2. **Trùng dòng fact:** tạo bản sao và nhân đôi dòng O101–1. Nếu doanh thu tăng thêm 800.000 nhưng số khách không tăng, đó là dấu hiệu **DISTINCTCOUNT không phát hiện được lỗi nhân doanh thu**. Kiểm tra khóa `OrderID + LineID` và tổng tiền.
3. **Khách danh mục không mua:** thêm C07 chỉ vào `DimCustomer`. `Purchased Customers` trên fact vẫn là **6**; đếm số hàng danh mục thành **7** trả lời một câu hỏi khác.
4. **Không có đơn trong phạm vi:** chọn một tháng không có giao dịch trong nguồn đã đầy đủ. Measure đếm/tổng có thể là `BLANK()` tùy biểu thức; KPI tỷ lệ không nên hiển thị một giá trị cũ.
5. **Quyền và export:** một slicer chỉ ẩn vùng không phải cơ chế bảo mật. Trước khi xuất workbook, kiểm tra dữ liệu được phép chia sẻ, trường định danh khách và nguồn dữ liệu gắn kèm.

**Bằng chứng kiểm thử** nên lưu: phiên bản source/model, số dòng fact, ngày chốt, công thức measure, bộ lọc, kết quả mong đợi/thực tế và ảnh Pivot nếu cần. Phân biệt rõ “measure đúng trên dữ liệu mẫu” với “dữ liệu thật đã qua kiểm toán chất lượng”.

## 14. Bài tập thực hành

Dùng **đúng 10 dòng FactSalesLine của 8 đơn và 6 khách** ở mục 4; không tự thêm đơn, sửa tiền hoặc đổi ID. Dùng bộ lọc ngày kinh doanh Việt Nam và hai khu vực Bắc/Nam đã thống nhất.

**Yêu cầu:**

1. Viết DAX measure `Net Revenue VND` và `Purchased Customers`. Giải thích vì sao một measure dùng `SUM` còn measure kia dùng `DISTINCTCOUNT`.
2. Tính doanh thu, số đơn, số khách toàn bộ nguồn; giải thích sự khác nhau giữa **10 dòng**, **8 đơn** và **6 khách**.
3. Tính doanh thu và số khách ở Bắc và Nam. Vì sao cộng số khách Bắc + Nam không ra tổng khách toàn công ty?
4. Tính doanh thu và số khách trong 06/2026 và 07/2026; xác định khách nào xuất hiện ở **cả hai tháng**.
5. Cho PivotTable lọc `BAC + 07/2026`. Nêu các OrderID, số dòng, doanh thu, số đơn và số khách.
6. Tính **doanh thu bình quân mỗi khách** và **AOV** toàn công ty; tại sao không lấy trung bình các giá trị đã tính theo khu vực?
7. Một người tạo measure `COUNTROWS(DimCustomer)` rồi gọi là “khách có mua trong tháng 7”. Nêu vấn đề về quan hệ/filter context.
8. Thêm một khách C07 vào **chỉ** danh mục `DimCustomer`, chưa có giao dịch. Số khách có mua có thay đổi không?
9. Khi lọc sản phẩm `P_B`, measure trả bao nhiêu tiền, đơn và khách? Có thể cộng số khách từ bốn SKU để ra tổng khách không?
10. Nêu ba kiểm tra cần làm trước khi phát hành workbook cho một người quản lý không được xem dữ liệu định danh khách.

### Đáp án tự đối chiếu

| Câu | Kết quả |
|---|---|
| 1 | `Net Revenue VND = SUM(FactSalesLine[NetAmountVND])`; `Purchased Customers = DISTINCTCOUNT(FactSalesLine[CustomerID])`. Tiền cộng theo dòng hợp lệ; khách phải khử lặp ID theo filter context. |
| 2 | **5.300.000 VND**, **8 đơn** (`DISTINCTCOUNT(OrderID)`), **6 khách**. Fact có **10 dòng** vì O101 và O104 mỗi đơn hai dòng. |
| 3 | Bắc **1.900.000 VND, 3 khách**; Nam **3.400.000 VND, 4 khách**. C01 xuất hiện ở cả hai vùng, nên 3 + 4 = 7 lượt khách-vùng, còn toàn công ty có 6 khách duy nhất. |
| 4 | 06/2026: **3.200.000 VND, 4 khách**; 07/2026: **2.100.000 VND, 3 khách**. **C01** xuất hiện ở cả hai tháng. |
| 5 | `O105`, `O107`; **2 dòng**, **600.000 VND**, **2 đơn**, **2 khách** (C01 và C06). |
| 6 | Doanh thu/khách = **5.300.000 / 6 ≈ 883.333,33 VND/khách**; AOV = **5.300.000 / 8 = 662.500 VND/đơn**. Phải chia lại tử số/mẫu số ở tổng; số khách vùng còn chồng lặp. |
| 7 | `COUNTROWS(DimCustomer)` đếm danh mục khách trong ngữ cảnh lọc trực tiếp lên dimension; lọc tháng trên fact không nhất thiết làm giảm số dòng dimension khi quan hệ chỉ lọc từ dimension sang fact. |
| 8 | **Không.** `Purchased Customers` trên fact vẫn là **6**; số khách trong danh mục thành **7**. |
| 9 | `P_B` có **800.000 VND**, **4 đơn**, **4 khách** (C01, C02, C04, C06); không cộng distinct counts của nhiều SKU vì có khách mua nhiều SKU. |
| 10 | (i) Chỉ xuất dữ liệu/tổng hợp phù hợp quyền, không kèm chi tiết CustomerID nếu không cần; (ii) đối soát measure và xác minh filter/snapshot; (iii) kiểm tra chia sẻ file, sheet ẩn, kết nối, cache và khả năng drill xem dữ liệu gốc theo chính sách. |

## 15. Ghi nhớ

Measure DAX trong Power Pivot tính một KPI trên **tập bản ghi đang chịu filter context**. Với fact đã chuẩn hóa đúng grain, **`SUM(FactSalesLine[NetAmountVND])`** cho doanh thu thuần và **`DISTINCTCOUNT(FactSalesLine[CustomerID])`** cho số khách duy nhất có mua. Doanh thu cộng được qua các vùng/tháng không chồng giao dịch; **số khách duy nhất phải tính lại ở Grand Total**, không cộng số khách từng nhóm. Hãy xác nhận quan hệ Date/Region/Customer, dữ liệu PAID, khóa không trùng, khách thiếu mã, phép chia có mẫu số đúng và số liệu sau Refresh trước khi công bố. Quy trình này giúp mô hình và báo cáo từ Excel sang Power BI, Tableau hoặc Looker nhất quán, phục vụ quyết định kinh doanh dựa trên số liệu đáng tin.
