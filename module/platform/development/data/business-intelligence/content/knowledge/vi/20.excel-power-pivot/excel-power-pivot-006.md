# Kiểm tra bộ lọc từ bảng lịch truyền tới bảng bán hàng

Một PivotTable trong Excel hiển thị doanh số tháng 11, tháng 12 và tháng 1 **bằng nhau** dù dữ liệu bán hàng mỗi tháng khác nhau. Người thiết kế có thể nghĩ phép tính DAX bị sai, trong khi nguyên nhân thực sự là **bộ lọc thời gian từ bảng lịch (DimDate) không truyền được tới bảng bán hàng (FactSales)**. Nếu không kiểm tra quan hệ dữ liệu, báo cáo có thể đưa ra kết luận sai một cách rất thuyết phục.

Trong module **BUSINESS_INTELLIGENCE**, mục đích của báo cáo là hỗ trợ quyết định kinh doanh bằng các chỉ số được chuẩn hóa, mô hình dữ liệu có kiểm soát, bảng tính và dashboard đã đối soát, được cập nhật qua **Excel, Power BI, Tableau hoặc Looker**. Chương **Power Pivot trong Excel** giúp người học chuyển từ công thức rời rạc sang **Data Model**, xây bảng chiều, bảng fact, quan hệ và measure DAX. Bài này tập trung vào một kỹ năng nền tảng: **chứng minh rằng khi chọn một ngày/tháng trong bảng lịch, chỉ các giao dịch tương ứng trong bảng bán hàng được đưa vào phép tính**.

Các mã đơn, ngày, giá trị, tên kênh và kết quả dưới đây là **dữ liệu giả định dành riêng cho bài tập**. Mức tiền trong ví dụ được tính bằng **nghìn VND**; đây là chỉ số vận hành về đơn hàng được thanh toán, không mặc nhiên là doanh thu kế toán hoặc giá trị đã trừ hoàn tiền.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích vai trò và **grain** của bảng lịch **DimDate** và bảng bán hàng **FactSales** trong mô hình dạng sao.
2. Tạo bảng lịch liên tục, khóa ngày không trùng, đúng kiểu dữ liệu và đủ phủ các ngày giao dịch.
3. Cấu hình quan hệ **DimDate[Date] (1) → FactSales[OrderDate] (*)** và hiểu hướng truyền bộ lọc từ phía **one** sang phía **many**.
4. Dùng PivotTable, slicer và measure DAX để **kiểm chứng bằng số** việc chọn tháng/năm từ bảng lịch làm thay đổi doanh số.
5. Phát hiện và sửa các lỗi: quan hệ thiếu hoặc bất hoạt, dùng ngày sai, DateTime có giờ, khóa trùng, dữ liệu ngoài phạm vi lịch, measure xóa filter.
6. Phân biệt phép đo **theo ngày tạo đơn** với phép đo **theo ngày thanh toán**, và sử dụng quan hệ bất hoạt đúng ngữ cảnh khi cần.
7. Xây checklist nghiệm thu, quy trình refresh và đối soát trước khi công bố báo cáo BI.

## 1. Hiểu đường truyền bộ lọc từ lịch sang giao dịch

### 1.1. Vì sao cần bảng lịch riêng?

Bảng bán hàng lưu sự kiện, ví dụ: đơn **F001** được tạo ngày **02/11/2026**, kênh WEB, trạng thái PAID, giá trị 200 nghìn VND. Ngày đơn chỉ là một thuộc tính của giao dịch; cùng một ngày có thể xuất hiện trên **nhiều đơn**.

Bảng lịch cung cấp **một dòng cho mỗi ngày**, bao gồm cả ngày **không có giao dịch**, với những thuộc tính dùng chung như:

- Ngày thực tế **Date**.
- Năm **Year**.
- Tháng số **MonthNo** và nhãn tháng **YearMonth**.
- Quý, tuần, năm tài chính nếu tổ chức đã xác định quy tắc.
- Thứ tự sắp xếp thời gian và danh mục ngày nghỉ nếu có nguồn đáng tin.

Bảng lịch cho phép nhiều báo cáo cùng dùng một cách hiểu về **kỳ**. Nó cũng tránh việc mỗi PivotTable tự nhóm ngày theo các quy tắc khác nhau. Tuy nhiên việc có bảng lịch **chưa đủ**: bảng lịch phải **có quan hệ hợp lệ với fact** và các measure phải tôn trọng ngữ cảnh lọc.

### 1.2. Mô hình một-nhiều và hướng lọc

~~~mermaid
flowchart LR
    A["DimDate<br/>1 dòng / ngày<br/>Date là khóa duy nhất"] -->|"(1) → (*) qua OrderDate"| B["FactSales<br/>1 dòng / OrderID<br/>Nhiều đơn có cùng OrderDate"]
    A --> C["Pivot Rows / Slicer:<br/>YearMonth"]
    C -.->|lọc các ngày của tháng| A
    B --> D["Measure DAX:<br/>Paid Amount K"]
    D --> E["PivotTable / Dashboard"]
~~~

**Chuỗi cần chứng minh:**

1. Người dùng chọn **DimDate[YearMonth] = 2026-11**.
2. Bảng lịch chỉ còn những ngày từ **01/11 đến 30/11/2026** trong ngữ cảnh lọc.
3. Quan hệ từ **DimDate[Date]** đến **FactSales[OrderDate]** giới hạn các dòng fact có ngày tạo đơn thuộc tập ngày đó.
4. Measure cộng tiền chỉ trên **các đơn PAID còn lại sau lọc**.
5. PivotTable hiện đúng số **1.400 nghìn VND**, không phải tổng cả nguồn **3.700 nghìn VND**.

**Filter context** là tập điều kiện có hiệu lực khi DAX tính một measure. Nó có thể đến từ hàng/cột PivotTable, slicer, Report Filter hoặc những phép sửa ngữ cảnh của **CALCULATE**. Bộ lọc bảng lịch cần đi qua quan hệ tới fact trước khi SUM được tính.

### 1.3. Không nhầm quan hệ với phép JOIN trực tiếp

Trong Data Model, quan hệ **không nhân bản từng dòng fact** khi hiển thị measure như một JOIN vật lý nhiều-nhiều không kiểm soát. Quan hệ cung cấp cơ chế để lọc và tổng hợp theo các bảng liên quan. Chất lượng số vẫn phụ thuộc:

- Khóa ở phía **one** thật sự duy nhất.
- Cột nối cùng kiểu và cùng ngữ nghĩa thời gian.
- Fact ở grain xác định, không trùng giao dịch hoặc snapshot.
- Measure có công thức phù hợp, không xóa bộ lọc cần thiết.

Một quan hệ hiện đường nối trong Diagram View không tự chứng minh báo cáo đã đúng; phải **kiểm bằng số thực tế**.

## 2. Thiết kế DimDate và FactSales trước khi tạo quan hệ

### 2.1. Hai bảng có grain khác nhau

| Bảng | Grain | Khóa chính trong ví dụ | Số dòng một ngày |
|---|---|---|---|
| **DimDate** | Một dòng cho **một ngày lịch** | **Date** | Đúng một |
| **FactSales** | Một dòng cho **một OrderID** | **OrderID** | Có thể 0, 1 hoặc nhiều |
| **Ngày nối** | Ngày lịch với ngày tạo đơn | **DimDate[Date] ↔ FactSales[OrderDate]** | Phía FactSales có thể lặp ngày |

Trong bài, mỗi **OrderID** là duy nhất và mỗi đơn thuộc một ngày tạo đơn. Không có bảng dòng hàng hoặc nhiều lần thanh toán trên một OrderID. Nếu nguồn thực tế có nhiều dòng/đơn, cần xử lý grain trước khi gọi **SUM AmountK** là tiền theo đơn.

### 2.2. Các trường của FactSales

| Trường | Kiểu cần có | Ý nghĩa |
|---|---|---|
| **OrderID** | Text | Mã đơn duy nhất |
| **OrderDate** | Date | Ngày tạo đơn dùng cho quan hệ **chính** |
| **PaidDate** | Date hoặc blank | Ngày ghi nhận thanh toán; blank cho đơn chưa thanh toán/hủy trong bộ mẫu |
| **Channel** | Text | WEB hoặc APP |
| **Region** | Text | Bắc hoặc Nam |
| **Status** | Text | PAID hoặc CANCELLED |
| **AmountK** | Number | Giá trị đơn, đơn vị **nghìn VND** |

**Paid Amount K** trong bài được định nghĩa là **SUM(AmountK) cho các dòng Status = PAID**. Khi quan hệ chính nối qua **OrderDate**, KPI chia kỳ **theo ngày tạo đơn**, dù đơn có thể được thanh toán sang tháng khác. Cần ghi rõ **cơ sở ngày** này trong tên hoặc mô tả KPI.

Cột AmountK ở dòng **CANCELLED** vẫn có thể chứa giá trị đơn ban đầu nhưng **không** được cộng vào chỉ số đơn đã thanh toán. Ví dụ không có thuế, phí, chiết khấu hay hoàn tiền.

### 2.3. Nguyên tắc của DimDate

Một bảng ngày dùng cho Power Pivot nên có:

- **Date duy nhất, không rỗng**, cùng kiểu với cột ngày nối.
- Các ngày **liên tục**, không bỏ cuối tuần hoặc ngày không phát sinh đơn.
- Khoảng ngày **bao phủ mọi ngày OrderDate** trong dữ liệu cần báo cáo; khi cần báo theo PaidDate, cũng bao phủ PaidDate hợp lệ.
- **Year, MonthNo, YearMonth** để lọc/sắp xếp; không chỉ một cột tên tháng “Tháng 11”.
- Không có **phần giờ** trong khóa Date; các giá trị 2026-11-02 14:30 không giống ngày 2026-11-02 00:00 nếu đem so bằng DateTime.

Trong bài, DimDate bao phủ từ **01/11/2026 đến hết 31/01/2027**, gồm **92 ngày**: tháng 11 có 30, tháng 12 có 31, tháng 1 có 31. Đây là phạm vi thử nghiệm, không phải lịch đầy đủ vĩnh viễn của một doanh nghiệp.

## 3. Bộ dữ liệu kiểm thử tự chứa

### 3.1. Mười ba dòng đơn hàng

Tạo nguồn **FactSales** với 13 đơn. Tiền tính bằng **nghìn VND**; ô PaidDate của đơn CANCELLED để **blank thực sự**.

| OrderID | OrderDate | PaidDate | Channel | Region | Status | AmountK |
|---|---|---|---|---|---|---:|
| **F001** | 02/11/2026 | 02/11/2026 | WEB | Bắc | PAID | **200** |
| **F002** | 05/11/2026 | 06/11/2026 | APP | Nam | PAID | **300** |
| **F003** | 10/11/2026 | 12/11/2026 | WEB | Nam | PAID | **150** |
| **F004** | 18/11/2026 | 19/11/2026 | APP | Bắc | PAID | **350** |
| **F005** | 27/11/2026 | *(blank)* | WEB | Bắc | CANCELLED | **500** |
| **F006** | 30/11/2026 | 02/12/2026 | WEB | Bắc | PAID | **400** |
| **F007** | 01/12/2026 | 01/12/2026 | APP | Bắc | PAID | **250** |
| **F008** | 06/12/2026 | 07/12/2026 | WEB | Nam | PAID | **450** |
| **F009** | 13/12/2026 | *(blank)* | APP | Nam | CANCELLED | **100** |
| **F010** | 18/12/2026 | 19/12/2026 | APP | Nam | PAID | **300** |
| **F011** | 29/12/2026 | 03/01/2027 | WEB | Bắc | PAID | **500** |
| **F012** | 31/12/2026 | 31/12/2026 | APP | Bắc | PAID | **200** |
| **F013** | 05/01/2027 | 06/01/2027 | WEB | Nam | PAID | **600** |

**Tình huống biên có chủ đích:**

- **F006** được tạo cuối tháng 11 nhưng trả tiền **tháng 12**.
- **F011** được tạo cuối tháng 12 nhưng trả tiền **tháng 1**.
- **F005/F009** bị hủy, có AmountK nhưng không có PaidDate.
- **F013** thuộc tháng **01/2027**, giúp kiểm bộ lọc qua ranh giới năm.
- Nhiều OrderID có thể trùng OrderDate hoặc Channel; chỉ **OrderID** phải duy nhất theo grain mẫu.

### 3.2. Tổng kiểm soát theo ngày tạo đơn

Khi chỉ tính Status = PAID và chia nhóm bằng **OrderDate**:

| Tháng của OrderDate | PAID Orders | WEB (nghìn VND) | APP (nghìn VND) | Tổng PAID (nghìn VND) |
|---|---:|---:|---:|---:|
| **2026-11** | **5** | **750** | **650** | **1.400** |
| **2026-12** | **5** | **950** | **750** | **1.700** |
| **2027-01** | **1** | **600** | **0** | **600** |
| **Tổng** | **11** | **2.300** | **1.400** | **3.700** |

Có **13 dòng nguồn**, **11 PAID** và **2 CANCELLED**. Tổng AmountK **không lọc Status** là **4.300** (nghìn VND), cao hơn tổng PAID **600** vì hai đơn hủy. Những số này là **oracle kiểm thử**: dùng để xác định mô hình và công thức đang trả đúng.

### 3.3. Tổng kiểm soát theo ngày thanh toán

Nếu cùng 11 dòng PAID được nhóm bằng **PaidDate**, kết quả khác:

| Tháng của PaidDate | Số đơn PAID | WEB (nghìn VND) | APP (nghìn VND) | Tổng PAID (nghìn VND) |
|---|---:|---:|---:|---:|
| **2026-11** | **4** | **350** | **650** | **1.000** |
| **2026-12** | **5** | **850** | **750** | **1.600** |
| **2027-01** | **2** | **1.100** | **0** | **1.100** |
| **Tổng** | **11** | **2.300** | **1.400** | **3.700** |

Hai cách nhóm đều có **tổng 3.700** nhưng khác phân bổ tháng. Bài không coi một cách là đúng cho mọi nhu cầu: **câu hỏi kinh doanh** quyết định dùng ngày tạo đơn hay ngày thanh toán. Không được lấy số tháng 11 là **1.400** rồi gắn nhãn “theo ngày thanh toán” nếu mô hình đang lọc qua OrderDate.

### 3.4. Phạm vi dữ liệu và độ mới

Bộ mẫu chỉ chứa các đơn đã liệt kê, không khẳng định tháng 11, tháng 12 hoặc tháng 1 đã **đủ nguồn thực tế**. Để công bố báo cáo chính thức, tổ chức phải xác nhận phạm vi, cutoff, quality gate và lần refresh tương ứng. Trong bài tập, giả định toàn bộ 13 dòng có sẵn, đúng dữ liệu, đủ để **kiểm số học và đường truyền filter**.

## 4. Xây bảng DimDate liên tục trong Excel

### 4.1. Tạo lịch 92 ngày

Trên sheet **Calendar**:

1. Đặt tiêu đề **Date, Year, MonthNo, YearMonth, YearMonthSort** ở A1:E1.
2. Tại **A2**, nhập ngày bắt đầu bằng công thức:

~~~excel
=DATE(2026,11,1)
~~~

3. Tại **A3**, nhập:

~~~excel
=A2+1
~~~

4. Sao chép công thức xuống liên tục tới ngày **31/01/2027**. Kiểm số ngày **92**, ô cuối có ngày **31/01/2027** và không có dòng trống.
5. Chọn vùng gồm header và 92 dòng, tạo **Excel Table** bằng **Ctrl + T**, đặt tên **DimDate**.

Trong một workflow lớn, có thể sinh bảng lịch bằng **Power Query** hoặc công cụ chuẩn của tổ chức thay vì kéo công thức. Điều quan trọng là kết quả **có một dòng/ngày và liên tục**, không phải cách nhập.

**Đừng** nhập các ngày như chuỗi “01/11/2026” khi cột thực sự đang là Text. Nếu dùng định dạng ngày Việt Nam, nên kiểm cột lưu dưới dạng **ngày thật của Excel** và hiển thị **dd/mm/yyyy**.

### 4.2. Thêm cột thuộc tính thời gian

Khi các cột nằm trong DimDate Table, dùng calculated columns của **Excel Table** (đây là công thức worksheet, khác cú pháp cột tính DAX):

| Cột | Công thức Excel cho dòng hiện tại | Ý nghĩa |
|---|---|---|
| **Year** | =YEAR([@Date]) | 2026 hoặc 2027 |
| **MonthNo** | =MONTH([@Date]) | 1–12 |
| **YearMonth** | =TEXT([@Date],"yyyy-mm") | 2026-11, 2026-12, 2027-01 |
| **YearMonthSort** | =YEAR([@Date])*100+MONTH([@Date]) | 202611, 202612, 202701 |

Để sao chép, một ví dụ:

~~~excel
=TEXT([@Date],"yyyy-mm")
~~~

**YearMonth phải chứa cả năm.** Nếu chỉ dùng MonthNo = 1, Pivot có thể gộp tháng 1 của **mọi năm**. Trường YearMonth dạng **yyyy-mm** có thứ tự văn bản hợp lý; khi mô hình dùng tên tháng riêng, cần **sort key** để sắp đúng tháng.

### 4.3. Kiểm tra bảng lịch

| Quy tắc | Kỳ vọng |
|---|---|
| Số dòng | **92** |
| Ngày đầu | **01/11/2026** |
| Ngày cuối | **31/01/2027** |
| Số ngày tháng 11/2026 | **30** |
| Số ngày tháng 12/2026 | **31** |
| Số ngày tháng 01/2027 | **31** |
| Date rỗng | **0** |
| Date trùng | **0** |
| Kỳ YearMonth | **2026-11, 2026-12, 2027-01** |
| Ngày cuối tuần | **Vẫn có trong lịch**, kể cả khi không có đơn |

Có thể kiểm thêm khoảng cách giữa hai ngày liền kề bằng phép **Date sau − Date trước = 1**. Nếu tạo thủ công và vô tình bỏ **31/12**, dữ liệu tháng 12 sẽ bị thiếu khi lọc qua DimDate — ngay cả khi FactSales có ngày đó.

### 4.4. Nạp hai bảng vào Data Model

Tạo sheet **Sales** với Excel Table tên **FactSales** chứa 13 dòng ở mục 3; chọn đúng Date cho OrderDate và PaidDate, Number cho AmountK.

Với từng bảng **DimDate** và **FactSales**:

1. Chọn một ô trong Table.
2. Sử dụng tùy chọn **Add to Data Model** hoặc đường dẫn **Power Pivot → Add to Data Model** nếu phiên bản Excel có Power Pivot.
3. Mở **Power Pivot → Manage** để kiểm hai bảng đã có trong Data Model, đúng số dòng và tên cột.
4. Kiểm kiểu dữ liệu của **DimDate[Date]**, **FactSales[OrderDate]** và **FactSales[PaidDate]** trong mô hình.

**Lưu ý phiên bản:** Power Pivot add-in và các mục menu khác nhau theo bản Excel và hệ điều hành; một số bản không hỗ trợ đầy đủ Power Pivot. Nếu không có khả năng tạo Data Model/relationship, bài không thể được kiểm nghiệm nguyên vẹn bằng workbook đó. Không nên giả định chỉ tạo Table trên sheet đã tự tạo quan hệ trong Data Model.

## 5. Tạo quan hệ DimDate → FactSales

### 5.1. Khai báo đúng hai phía

Trong Power Pivot **Diagram View** hoặc phần quản lý relationship:

- Phía **one (1): DimDate[Date]** — mỗi ngày duy nhất.
- Phía **many (*): FactSales[OrderDate]** — nhiều đơn cùng ngày.
- Quan hệ **active** cho việc phân tích theo ngày tạo đơn.
- Hướng lọc logic mong muốn: từ **DimDate** sang **FactSales**.

~~~mermaid
erDiagram
    DimDate ||--o{ FactSales : "Date to OrderDate (active)"
    DimDate {
      date Date PK
      int Year
      int MonthNo
      string YearMonth
    }
    FactSales {
      string OrderID PK
      date OrderDate FK
      date PaidDate
      string Channel
      string Region
      string Status
      int AmountK
    }
~~~

Một bảng lịch hợp lệ không được có nhiều dòng **cùng Date**. Nếu DimDate có hai dòng 01/11/2026, nó không đáp ứng khóa phía one; cần xử lý nguồn lịch thay vì cố nối theo một trường không duy nhất.

### 5.2. Kiểm trạng thái đường nối

Sau khi tạo:

1. Mở sơ đồ, xác nhận đường nối xuất phát từ **DimDate[Date]** tới **FactSales[OrderDate]**.
2. Xác nhận quan hệ **đang active**, không phải một đường bất hoạt dành cho nhu cầu khác.
3. Kiểm không vô tình nối **DimDate[Date]** với **FactSales[PaidDate]** nếu KPI hiện đang muốn đo theo ngày tạo đơn.
4. Kiểm bên one chỉ có một Date/mỗi ngày và bên many không bị ép thành khóa duy nhất.
5. Kiểm cột ngày hai bên cùng kiểu, cùng chuẩn ngày/thời gian.

Một Data Model chỉ tạo liên kết giữa bảng lịch và bảng bán hàng khi quan hệ được cấu hình và dữ liệu thực sự phù hợp. Không lấy việc bảng nằm cạnh nhau trong Diagram View làm bằng chứng bộ lọc đã truyền.

### 5.3. Hướng lọc và quan hệ không hoạt động hai chiều theo mặc định

Trong mô hình dạng sao, bảng chiều thường **lọc xuống fact**. Chọn **YearMonth** từ DimDate phải ảnh hưởng tới số tiền ở FactSales. Ngược lại, chọn một giao dịch trong FactSales **không nhất thiết** khiến toàn bộ danh sách Date trong DimDate bị thu hẹp theo cùng cách.

Không tạo quan hệ hai chiều hoặc đường đi phức tạp chỉ để làm slicer “trông như có tác dụng”; nhiều đường lọc có thể gây kết quả mơ hồ. Nếu bài toán cần lọc ngược hoặc quan hệ nhiều-nhiều, phải thiết kế có chủ đích với kiểm thử riêng và xem khả năng phiên bản công cụ hỗ trợ.

## 6. Tạo measure DAX tôn trọng filter context

### 6.1. Measure nền tảng

Trong Power Pivot, tạo một measure để cộng **giá trị của các đơn PAID**:

~~~dax
Paid Amount K :=
    CALCULATE(
        SUM(FactSales[AmountK]),
        FactSales[Status] = "PAID"
    )
~~~

Đơn vị của measure là **nghìn VND**. **CALCULATE** tính SUM dưới điều kiện **Status = PAID** trong ngữ cảnh hiện hành. Khi người dùng chọn tháng ở DimDate, bộ lọc tháng **tiếp tục có hiệu lực**, trừ khi measure khác chủ động xóa hoặc ghi đè bộ lọc đó.

Đếm số đơn đã thanh toán:

~~~dax
Paid Orders :=
    CALCULATE(
        DISTINCTCOUNT(FactSales[OrderID]),
        FactSales[Status] = "PAID"
    )
~~~

Trong bộ mẫu, OrderID duy nhất nên Paid Orders cũng bằng số dòng PAID ở mỗi kỳ. Trong dữ liệu thật, DISTINCTCOUNT(OrderID) chỉ hữu ích khi khóa được chuẩn hóa đúng phạm vi; nếu OrderID có thể trùng giữa nhiều hệ thống, cần khóa ghép hoặc khóa thống nhất.

**Cú pháp thực tế:** ví dụ dùng dạng **Tên Measure := biểu thức** để trình bày rõ. Một số giao diện Power Pivot cho nhập **tên measure và biểu thức riêng**, khi đó chỉ nhập phần biểu thức bắt đầu bằng dấu **=** hoặc theo hướng dẫn UI. Dấu phân cách đối số có thể là dấu phẩy hoặc chấm phẩy tùy locale.

### 6.2. Measure kiểm thử cố ý bỏ bộ lọc bảng lịch

Để chứng minh filter từ DimDate là quan trọng, tạo một measure **chẩn đoán**:

~~~dax
Paid Amount Ignoring Calendar K :=
    CALCULATE(
        [Paid Amount K],
        ALL(DimDate)
    )
~~~

**ALL(DimDate)** loại bộ lọc của **bảng lịch** trong ngữ cảnh tính toán. Vì vậy, nếu Pivot chỉ phân nhóm tháng từ DimDate và không có bộ lọc khác:

- **Paid Amount K** theo tháng sẽ là **1.400; 1.700; 600**.
- **Paid Amount Ignoring Calendar K** sẽ là **3.700 ở mỗi hàng tháng**.

Điều này **không có nghĩa measure thứ hai sai về cú pháp**; nó trả lời câu hỏi khác: “Tổng PAID không bị giới hạn bởi filter lịch đang có”.

Nếu Pivot còn lọc **Channel = WEB**, measure bỏ lịch vẫn **giữ filter Channel** và có thể trả **2.300**, không phải 3.700. Tên “Ignoring Calendar” chính xác hơn tên “Total Company” hoặc “Tổng bất biến” vì nó **không xóa mọi bộ lọc**.

### 6.3. Vì sao một DAX measure có thể làm người dùng nghĩ quan hệ hỏng?

Nếu ai đó viết:

~~~dax
Wrong For Monthly Chart :=
    CALCULATE(
        [Paid Amount K],
        ALL(DimDate)
    )
~~~

rồi dùng measure này cho biểu đồ theo tháng, mọi tháng có thể hiện cùng giá trị tổng. Khi đó **quan hệ vẫn có thể đúng**, nhưng DAX đã cố ý **bỏ filter lịch**. Do đó khi chẩn đoán phải kiểm **cả mô hình lẫn công thức**, không chỉ nhìn kết quả Pivot.

### 6.4. Measure lọc trạng thái và slicer trạng thái

Trong ví dụ **Paid Amount K** luôn cộng các đơn PAID. Nếu người dùng chọn **Status = CANCELLED** ở slicer của FactSales, điều kiện trong CALCULATE có thể **ghi đè bộ lọc cùng cột Status** tùy cách measure được viết, dẫn đến hành vi không như trực giác nếu báo cáo cho phép chọn Status tùy ý.

Báo cáo chính thức nên:

- Giữ measure Paid Amount K với ngữ nghĩa PAID đã phê duyệt.
- Hạn chế hoặc giải thích rõ slicer Status nếu nó không nên thay định nghĩa chỉ số.
- Nếu cần phân tích nhiều trạng thái, tạo measure khác có tên phản ánh **giá trị đơn theo trạng thái đang chọn**, không dùng lại nhãn “Paid Amount”.

Mục tiêu của bài là kiểm **lọc theo lịch**, nên Status = PAID được giữ cố định trong các phép đối soát.

## 7. Tạo PivotTable và kiểm tra bộ lọc theo tháng

### 7.1. PivotTable phải được tạo từ Data Model

1. Từ Power Pivot hoặc Insert PivotTable, chọn tạo PivotTable **dựa trên Data Model** chứa DimDate và FactSales.
2. Trong Pivot Fields, đặt **DimDate[YearMonth]** vào **Rows**.
3. Đặt measure **Paid Amount K** và **Paid Orders** vào **Values**.
4. Nếu muốn phân tích kênh, thêm **FactSales[Channel]** vào Columns hoặc slicer; dùng cùng mô hình nguồn.
5. Định dạng Paid Amount K theo số, nhãn **“Nghìn VND”**, không bỏ đơn vị.
6. Để dễ kiểm, bật **Grand Total** và không dùng các field thời gian khác trong fact để thay cho DimDate lúc thử quan hệ.

**Điểm chẩn đoán quan trọng:** Rows phải lấy **YearMonth từ DimDate**, không lấy một cột MonthKey tính sẵn của FactSales. Nếu Rows lấy trực tiếp từ FactSales, Pivot vẫn có thể cho số tháng đúng **ngay cả khi quan hệ với DimDate bị thiếu**. Điều đó không chứng minh filter lịch đã truyền.

### 7.2. Kết quả kỳ vọng khi quan hệ hoạt động

| DimDate[YearMonth] | Paid Orders | Paid Amount K (nghìn VND) | Ignoring Calendar K (nghìn VND) |
|---|---:|---:|---:|
| **2026-11** | **5** | **1.400** | **3.700** |
| **2026-12** | **5** | **1.700** | **3.700** |
| **2027-01** | **1** | **600** | **3.700** |
| **Grand Total** | **11** | **3.700** | **3.700** |

Đây là **bài thử cốt lõi**: hai measure cạnh nhau giúp quan sát rõ vai trò của filter lịch. Khi chỉ có một tháng được chọn, **Paid Amount K** phải đổi; measure chẩn đoán ALL(DimDate) vẫn giữ tổng theo các bộ lọc khác.

Nếu cả ba hàng Paid Amount K đều hiển thị **3.700**, xem phần chẩn đoán ở mục 10 trước khi thay số bằng tay.

### 7.3. Test bằng slicer YearMonth

Thêm slicer **DimDate[YearMonth]** rồi thử:

| Lựa chọn slicer | Paid Orders | Paid Amount K (nghìn VND) |
|---|---:|---:|
| **2026-11** | **5** | **1.400** |
| **2026-12** | **5** | **1.700** |
| **2027-01** | **1** | **600** |
| **2026-11 + 2026-12** | **10** | **3.100** |
| **Cả ba tháng** | **11** | **3.700** |

Trường hợp chọn **2026-11 + 2026-12** giúp phát hiện lỗi chỉ phản ứng với một phần dữ liệu. Trường hợp qua năm **2027-01** giúp phát hiện bộ lọc chỉ dùng MonthNo mà không chứa Year.

### 7.4. Test tương tác với Channel

Thêm một slicer **FactSales[Channel]**, chọn WEB, rồi thử YearMonth:

| DimDate[YearMonth] với Channel = WEB | Paid Amount K (nghìn VND) |
|---|---:|
| 2026-11 | **750** |
| 2026-12 | **950** |
| 2027-01 | **600** |
| **Tổng WEB** | **2.300** |

Nếu chọn APP, kết quả là **650, 750, 0**, tổng **1.400**. Với tháng 01/2027, APP không có đơn PAID; visual có thể **ẩn nhóm không có dữ liệu** hoặc hiển thị blank tùy cấu hình. **Không tự coi blank trong Pivot là bằng chứng nguồn đã xác nhận số 0** nếu quy tắc và độ phủ chưa được kiểm.

Trong mọi phép thử, bộ lọc **Month** đến từ DimDate và **Channel** đến từ fact phải cùng thu hẹp tập đơn được measure tính.

## 8. Kiểm chứng quan hệ từ ngày đến giao dịch

### 8.1. Test ở độ phân giải ngày

Sau khi kiểm YearMonth, thử lọc trực tiếp **DimDate[Date]** cho một số ngày có kết quả đã biết:

| DimDate[Date] | Các đơn PAID theo **OrderDate** | Paid Amount K (nghìn VND) |
|---|---|---:|
| **02/11/2026** | F001 | **200** |
| **30/11/2026** | F006 | **400** |
| **01/12/2026** | F007 | **250** |
| **29/12/2026** | F011 | **500** |
| **05/01/2027** | F013 | **600** |

Nếu chọn **30/11** mà trả **0**, có thể quan hệ đang nối nhầm **PaidDate**, vì F006 được thanh toán **02/12**. Nếu trả **3.700**, có thể filter không truyền hoặc measure đã bỏ filter lịch. Đây là một cách phân biệt lỗi **quan hệ sai cột** với lỗi **quan hệ không hoạt động**.

### 8.2. Test ngày không có giao dịch

DimDate vẫn chứa các ngày như **04/11/2026** mà không có đơn trong bộ mẫu. Khi chọn ngày đó:

- Không có fact được nối qua OrderDate.
- Paid Amount K có thể hiển thị **blank** hoặc không có dòng trong Pivot, tùy hành vi measure/visual.
- Nếu muốn hiển thị **0** sau khi xác nhận nguồn đầy đủ, có thể dùng cách thể hiện phù hợp nhưng phải **không đánh đồng dữ liệu chưa đến với số 0**.

Bảng lịch không nên xóa ngày 04/11 chỉ vì không có đơn; đó là ưu điểm của một dimension thời gian đầy đủ.

### 8.3. Đối soát khi ngày ngoài lịch

Nếu FactSales có OrderDate = **01/02/2027** mà DimDate chỉ kết thúc 31/01/2027, dòng fact mới **không nằm trong các nhóm ngày của DimDate đang có**. Tùy mô hình và công cụ, nó có thể xuất hiện trong nhóm blank hoặc khiến tổng theo tháng không cộng khớp Grand Total.

Không sửa bằng cách gán giao dịch ngoài lịch vào **31/01**. Cần mở rộng DimDate đủ phạm vi, kiểm kiểu dữ liệu và refresh mô hình.

### 8.4. Kiểm mức độ khớp bằng công thức Excel

Nếu bảng nguồn vẫn là Excel Table **FactSales** và bảng lịch là **DimDate**, có thể thêm cột kiểm riêng trên fact:

~~~excel
=IF(
    [@OrderDate]="",
    "THIẾU NGÀY",
    IF(
        COUNTIF(DimDate[Date],[@OrderDate])=1,
        "OK",
        "NGÀY KHÔNG KHỚP LỊCH"
    )
)
~~~

Với bộ mẫu, **13 dòng đều phải OK**. Công thức này kiểm **có đúng một Date tương ứng** trong vùng Excel Table; nó không tự bảo đảm mọi relationship đã active hoặc measure đã giữ filter.

Nếu nguồn ngày chứa **thành phần giờ**, phép so sánh với Date-only cần chuẩn hóa theo quy tắc nghiệp vụ/múi giờ trước. Không tự chuyển ngày giờ sang một múi khác mà chưa xác nhận.

## 9. Một bảng lịch, hai vai trò ngày: OrderDate và PaidDate

### 9.1. Vì sao số tháng không khớp dù tổng khớp?

Cùng một đơn có thể có:

- **OrderDate:** ngày tạo đơn.
- **PaidDate:** ngày thanh toán thành công.

Trong bộ mẫu, F006 được tạo **30/11** nhưng thanh toán **02/12**; F011 được tạo **29/12** nhưng thanh toán **03/01**. Bởi vậy:

| Tháng | Paid Amount K **theo OrderDate** | Paid Amount K **theo PaidDate** |
|---|---:|---:|
| **2026-11** | **1.400** | **1.000** |
| **2026-12** | **1.700** | **1.600** |
| **2027-01** | **600** | **1.100** |
| **Tổng** | **3.700** | **3.700** |

Đơn vị: **nghìn VND**. Bảng này không phải lỗi số: hai cột trả lời **hai câu hỏi theo ngày khác nhau**.

### 9.2. Quan hệ active và inactive

Nếu mô hình Power Pivot hỗ trợ hai quan hệ từ **DimDate** tới cùng FactSales:

- **Active:** DimDate[Date] → FactSales[OrderDate].
- **Inactive:** DimDate[Date] → FactSales[PaidDate].

Thông thường **chỉ một quan hệ trong cặp hai bảng với các đường ngày thay thế được sử dụng mặc định** để tránh đường lọc mơ hồ. Đường bất hoạt không truyền filter lịch cho measure cơ bản cho đến khi được **kích hoạt trong phép tính** hoặc mô hình được thiết kế khác.

Khi tạo quan hệ thứ hai, cần kiểm trạng thái trong **Manage Relationships/Diagram View**; không giả định Excel đã tự chọn đúng vai trò bạn mong muốn.

### 9.3. Measure tính theo ngày thanh toán bằng USERELATIONSHIP

Khi đã có quan hệ bất hoạt **DimDate[Date] ↔ FactSales[PaidDate]**, có thể tạo:

~~~dax
Paid Amount by PaidDate K :=
    CALCULATE(
        [Paid Amount K],
        USERELATIONSHIP(DimDate[Date], FactSales[PaidDate])
    )
~~~

**USERELATIONSHIP** yêu cầu DAX dùng quan hệ **đã tồn tại** cho phép tính đó. Với hai quan hệ ngày thay thế giữa cùng cặp bảng, phép tính này áp dụng đường qua PaidDate thay cho quan hệ OrderDate mặc định trong ngữ cảnh thích hợp. Vì thế Pivot theo DimDate[YearMonth] cho kết quả **1.000; 1.600; 1.100**.

**Không tạo USERELATIONSHIP với một cặp cột chưa có relationship trong mô hình**; hàm chỉ kích hoạt đường quan hệ đã được định nghĩa. Nếu phiên bản/cấu hình Power Pivot không hỗ trợ cách làm này, cần thiết kế mô hình vai trò ngày khác (ví dụ bảng ngày riêng cho PaidDate) và kiểm thử cụ thể.

### 9.4. Lựa chọn mô hình khác: role-playing date dimensions

Khi báo cáo cần đồng thời hai slicer **Ngày tạo đơn** và **Ngày thanh toán**, hoặc nhiều fact dùng vai trò ngày khác nhau, một mô hình có thể dùng:

- **DimOrderDate** liên kết FactSales[OrderDate].
- **DimPaidDate** liên kết FactSales[PaidDate].

Hai bảng có thể được tạo từ cùng nguồn ngày nhưng là **hai vai trò lọc riêng biệt**, với tên trường rõ ràng. Cần hiểu rằng hai slicer được chọn cùng lúc thường áp dụng **giao điều kiện**, không tự chuyển từ một loại ngày sang loại kia.

Không tự nhân đôi bảng ngày để sửa một measure sai; lựa chọn mô hình phải dựa trên câu hỏi nghiệp vụ và yêu cầu tương tác.

## 10. Khắc phục khi slicer bảng lịch không tác động tới doanh số

### 10.1. Quy trình chẩn đoán theo thứ tự

**Bước 1 — Kiểm nơi lấy trường thời gian.** Hàng hoặc slicer trong Pivot có thật sự dùng **DimDate[YearMonth]**, hay đang lấy **FactSales[OrderDate]** / một MonthKey fact tự tính?

**Bước 2 — Kiểm nguồn Pivot.** PivotTable có được tạo từ **Data Model chứa cả hai bảng**, hay là Pivot thường chỉ tham chiếu một Excel Table nguồn?

**Bước 3 — Kiểm relationship.** Có đường **DimDate[Date] (1) → FactSales[OrderDate] (*)** và active không? Có lỡ nối PaidDate không?

**Bước 4 — Kiểm dữ liệu khóa.** DimDate[Date] duy nhất, không blank, liên tục; FactSales[OrderDate] đúng kiểu Date và nằm trong phạm vi lịch? Có timestamp/hệ múi giờ làm hai phía không khớp?

**Bước 5 — Kiểm DAX.** Measure có dùng **ALL(DimDate)**, **REMOVEFILTERS(DimDate)** hoặc một phép xóa/ghi đè filter lịch khác? Có tính SUM trên một bảng không liên quan tới FactSales không?

**Bước 6 — Kiểm refresh và kết nối slicer.** Data Model, Pivot cache, slicer connection và workbook calculation đã được cập nhật sau khi nguồn đổi chưa?

**Bước 7 — Đối chiếu một ngày và một tháng.** Kiểm **30/11 = 400** theo OrderDate và **tháng 11 = 1.400**; sau đó kiểm tháng 12 và tháng 1.

Đừng vội thêm một quan hệ khác hoặc sao chép measure sang mỗi tháng. Khi mô hình đúng, **một measure dùng được cho mọi tháng**.

### 10.2. Triệu chứng và nguyên nhân thường gặp

| Triệu chứng | Nguyên nhân khả dĩ | Cách kiểm/chỉnh |
|---|---|---|
| **Mọi tháng đều 3.700** | Thiếu/không active relationship hoặc measure bỏ filter DimDate | Kiểm đường nối, thử measure nền và measure ALL |
| **Rows từ FactSales cho số đúng nhưng slicer DimDate không tác động** | Đang nhóm fact trực tiếp, chưa có đường lọc từ DimDate | Đổi Rows sang DimDate[YearMonth], kiểm relationship |
| **Tháng 11 = 1.000 thay vì 1.400** | Quan hệ/measure đang dùng **PaidDate** | Xác minh ngày nghiệp vụ và USERELATIONSHIP |
| **Tháng 12 thiếu F012 hoặc dòng cuối kỳ** | Date table thiếu ngày, date/time khác nhau hoặc nguồn chưa refresh | Kiểm lịch 31/12, kiểu dữ liệu và phạm vi |
| **Có nhóm (blank) trên trục tháng** | Một số OrderDate blank hoặc ngoài lịch | Kiểm anti-match, mở rộng lịch, sửa nguồn |
| **Slicer thay đổi một Pivot nhưng không đổi Pivot khác** | Report Connections hoặc nguồn/cache khác | Kiểm liên kết slicer tới từng Pivot |
| **Biểu đồ không cập nhật sau thêm đơn** | Table có thêm dòng nhưng Data Model/Pivot chưa refresh | Refresh và đối soát lại |
| **Tổng = 4.300 thay vì 3.700** | Đang SUM cả CANCELLED | Áp dụng định nghĩa PAID; kiểm measure |
| **Chỉ một vài ngày không khớp** | DateTime có giờ, text date, nhập ngược dd/mm | Kiểm kiểu Date và chuẩn hóa ngày |
| **Chọn Year=2027 nhưng thấy số 2026** | Dùng MonthNo/MonthName không có năm, hoặc filter bị xóa | Dùng YearMonth và kiểm DAX |
| **Số theo Channel đổi, số theo tháng không đổi** | Fact được lọc trực tiếp nhưng Date relation không truyền | Tách hai phép thử, kiểm relationship lịch |
| **Không có Power Pivot/relationship UI** | Phiên bản Excel không hỗ trợ đầy đủ chức năng | Dùng môi trường Data Model phù hợp |

### 10.3. Không sửa một triệu chứng bằng cách đổi dữ liệu gốc

Nếu Pivot tháng 11 trả **3.700** thay vì **1.400**, không nên:

- Tạo các cột “Tháng11Amount” được gõ thủ công cho mỗi đơn.
- Đặt SUMIFS cố định vào visual rồi coi như quan hệ đã hoạt động.
- Xóa đơn tháng 12/tháng 1 ra khỏi nguồn để thử báo cáo tháng 11.
- Đổi PaidDate thành OrderDate chỉ để số khớp.
- Thêm bảng lịch có khóa trùng hoặc tạo đường quan hệ nhiều-nhiều không kiểm chứng.

Có thể dùng SUMIFS độc lập để **đối chiếu**, nhưng sửa nguyên nhân phải nằm ở **mô hình/measure/filter context**.

## 11. Kiểm thử DAX và Excel độc lập

### 11.1. SUMIFS theo OrderDate

Khi dữ liệu gốc vẫn nằm trong Excel Table **FactSales**, số PAID tháng 11 có thể kiểm độc lập:

~~~excel
=SUMIFS(
    FactSales[AmountK],
    FactSales[Status],"PAID",
    FactSales[OrderDate],">="&DATE(2026,11,1),
    FactSales[OrderDate],"<"&DATE(2026,12,1)
)
~~~

**Kết quả: 1.400 nghìn VND.**

Cho tháng 12:

~~~excel
=SUMIFS(
    FactSales[AmountK],
    FactSales[Status],"PAID",
    FactSales[OrderDate],">="&DATE(2026,12,1),
    FactSales[OrderDate],"<"&DATE(2027,1,1)
)
~~~

**Kết quả: 1.700 nghìn VND.**

Cho tháng 1/2027:

~~~excel
=SUMIFS(
    FactSales[AmountK],
    FactSales[Status],"PAID",
    FactSales[OrderDate],">="&DATE(2027,1,1),
    FactSales[OrderDate],"<"&DATE(2027,2,1)
)
~~~

**Kết quả: 600 nghìn VND.**

Dùng khoảng thời gian **nửa mở** để phù hợp cả khi trường OrderDate thực tế có giờ. Tuy nhiên khi tạo relationship với DimDate Date-only vẫn cần **chuẩn hóa khóa ngày**, không chỉ dựa vào việc SUMIFS trả đúng.

### 11.2. SUMIFS theo PaidDate

Số PAID **theo ngày thanh toán** tháng 11:

~~~excel
=SUMIFS(
    FactSales[AmountK],
    FactSales[Status],"PAID",
    FactSales[PaidDate],">="&DATE(2026,11,1),
    FactSales[PaidDate],"<"&DATE(2026,12,1)
)
~~~

**Kết quả: 1.000 nghìn VND.** Nếu model Power Pivot cho kết quả 1.400 nhưng nhãn của measure là **“theo ngày thanh toán”**, cần xem quan hệ hoặc tên measure.

### 11.3. Không chỉ so tổng cuối cùng

Cả hai cách nhóm ngày đều có thể cho **Grand Total = 3.700**. Do đó kiểm **tổng bằng nhau** không đủ để chứng minh quan hệ đúng; cần so:

- **Từng tháng**, đặc biệt F006 và F011 qua ranh giới tháng.
- **Ngày cụ thể**, ví dụ 30/11 và 02/12.
- **Phân đoạn kênh**: WEB/APP.
- **Số đơn** và tiền, cùng điều kiện Status.
- **Bản dữ liệu sau refresh** và trạng thái các relationship.

Tổng đúng nhưng phân phối tháng sai vẫn có thể làm các quyết định vận hành, kế hoạch và đánh giá xu hướng bị sai.

## 12. Vai trò của slicer, PivotChart và bộ lọc báo cáo

### 12.1. Slicer không phải measure

Một slicer **DimDate[YearMonth]** chỉ đặt điều kiện; bản thân nó không cộng tiền. Measure **Paid Amount K** nhận điều kiện đó qua relationship và DAX filter context. Nếu người dùng lọc tháng 12 và chọn Channel = APP, kỳ vọng là **750 nghìn VND**.

Các tình huống nên thử:

| Filter YearMonth | Filter Channel | Kết quả Paid Amount K |
|---|---|---:|
| 2026-11 | Tất cả | **1.400** |
| 2026-11 | WEB | **750** |
| 2026-11 | APP | **650** |
| 2026-12 | Tất cả | **1.700** |
| 2026-12 | WEB | **950** |
| 2026-12 | APP | **750** |
| 2027-01 | Tất cả | **600** |
| 2027-01 | WEB | **600** |
| 2027-01 | APP | **0 hoặc blank theo cách trình bày** |

Số **0** ở APP tháng 01 chỉ được coi là không phát sinh giao dịch theo **bộ mẫu đầy đủ cho mục đích kiểm thử**; trong báo cáo sản xuất phải xác minh completeness.

### 12.2. PivotChart dùng cùng ngữ cảnh

Một **PivotChart** theo DimDate[YearMonth] nên thể hiện các cột **1.400, 1.700, 600**. Khi lọc WEB, nó phải thành **750, 950, 600**. Khi chart không đổi dù PivotTable đã đổi:

1. Kiểm chart gắn với PivotTable/Data Model nào.
2. Kiểm slicer **Report Connections** tới Pivot nguồn của chart.
3. Kiểm refresh của Pivot và chart.
4. Kiểm trường trục tháng là **DimDate[YearMonth]**.
5. Kiểm measure và bộ lọc ẩn.

Không dựng một biểu đồ sử dụng dải số gõ tay 1.400/1.700/600 để che sự cố ở Data Model.

### 12.3. Slicer nối nhiều Pivot

Một dashboard có Pivot **doanh số** và Pivot **số đơn**. Nếu slicer YearMonth chỉ liên kết Pivot doanh số, người dùng có thể thấy tiền của tháng 11 nhưng số đơn của cả ba tháng.

Trong Excel, chức năng **Report Connections/PivotTable Connections** cho phép kết nối slicer tới các Pivot tương thích theo nguồn/cache. Cần kiểm **từng Pivot được kết nối thật**, thay vì suy rằng đặt một slicer gần các biểu đồ là đủ.

### 12.4. Dấu thời gian và trạng thái dữ liệu

Trang báo cáo nên thể hiện:

- Kỳ **theo OrderDate** hay **theo PaidDate**.
- Những tháng/ngày đang được lọc.
- Đơn vị **nghìn VND**.
- Phạm vi kênh và trạng thái **PAID**.
- Thời điểm nguồn hoàn tất, Data Model/Pivot refresh thành công và thời điểm xác minh.
- Giới hạn chất lượng hoặc nguồn thiếu (nếu có).

Một Pivot vừa refresh lúc 08:00 **không chứng minh mọi giao dịch đến 08:00 đều đã được nạp**. Điều này cần được công bố để người sử dụng không nhầm **thời điểm xử lý** với **kỳ nghiệp vụ**.

## 13. Quy trình refresh và kiểm thử hồi quy

### 13.1. Luồng vận hành đề xuất

~~~mermaid
flowchart TD
    A["Nguồn Sales và Calendar cập nhật"] --> B["Refresh/Load Excel Table hoặc Power Query"]
    B --> C["Kiểm schema, kiểu Date, grain, duplicate, coverage"]
    C --> D["Refresh Data Model / Power Pivot"]
    D --> E["Kiểm active relationship Date→OrderDate"]
    E --> F["Refresh PivotTable, slicer, PivotChart"]
    F --> G["Test filter theo tháng/ngày/kênh"]
    G --> H{"Kết quả khớp số đối soát?"}
    H -->|Không| I["Dừng công bố, xác định dữ liệu/quan hệ/DAX/filter"]
    H -->|Có| J["Gắn phiên bản, kỳ, trạng thái, bàn giao"]
~~~

**Refresh All** có thể làm mới nhiều thành phần tùy cấu hình, nhưng không thay thế việc đối chiếu đầu ra. Với bảng lịch mới mở rộng, phải kiểm DimDate và FactSales đều đã được đưa vào cùng model đang dùng.

### 13.2. Nếu phát sinh ngày mới ngoài DimDate

Ví dụ FactSales có F014 với OrderDate **02/02/2027**. Cần:

1. Mở rộng DimDate đến ít nhất **02/02/2027** và bảo đảm ngày liên tục.
2. Kiểm Date duy nhất, loại dữ liệu, YearMonth = **2027-02**.
3. Refresh cả Calendar và FactSales vào Data Model.
4. Kiểm relationship active và F014 nằm trong nhóm YearMonth tương ứng.
5. Đối soát lại các measure; không tự gán F014 về tháng 1 hoặc làm mất nó.

**Bảng lịch là dimension cần bảo trì theo phạm vi nguồn và kế hoạch báo cáo**, không phải một danh sách ngày tĩnh có thể bỏ quên.

### 13.3. Ai chịu trách nhiệm?

| Vai trò | Trách nhiệm |
|---|---|
| **Metric Owner** | Phê duyệt “theo ngày tạo đơn” hay “theo ngày thanh toán”, trạng thái PAID và đơn vị |
| **Data Owner/Engineering** | Đảm bảo OrderID, OrderDate, PaidDate, coverage, trạng thái và số tiền nguồn |
| **BI/Power Pivot Developer** | Xây DimDate, relationship, DAX, slicer, PivotChart và bộ kiểm thử |
| **Người vận hành báo cáo** | Refresh, xác minh từng kỳ, thông báo dữ liệu cũ/thiếu |
| **Người dùng nghiệp vụ** | Hiểu rõ cơ sở ngày và phạm vi filter trước khi so sánh KPI |

Nếu đổi cơ sở ngày mà không đổi tên measure/tài liệu, báo cáo có thể vẫn chạy bình thường nhưng các tháng **mang ý nghĩa khác**, gây rủi ro quyết định lớn hơn một lỗi hiển thị rõ.

## 14. Sai lầm phổ biến và cách phòng tránh

| Sai lầm | Hậu quả | Cách phòng tránh |
|---|---|---|
| Lấy YearMonth từ FactSales để “thử” quan hệ với DimDate | Pivot có số đúng dù DimDate không lọc được | Test bằng **DimDate[YearMonth]** |
| DimDate có ngày trùng hoặc ngày rỗng | Khóa phía one không hợp lệ | Kiểm unique/nonblank trước tạo relationship |
| Bảng lịch thiếu ngày không có giao dịch | Time series không liên tục, có thể rớt giao dịch | Tạo lịch liên tục đủ phạm vi |
| OrderDate là DateTime có giờ, DimDate Date-only | Khóa ngày không khớp chính xác | Tạo cột date-only theo quy tắc múi giờ |
| Quan hệ nối nhầm PaidDate | Tổng đúng, số theo tháng khác | Gắn nhãn cơ sở ngày, kiểm test F006/F011 |
| Active relationship sai hoặc thiếu | Slicer lịch không thu hẹp FactSales | Kiểm Diagram/Manage Relationships |
| DAX dùng ALL(DimDate) khi muốn theo tháng | Tháng nào cũng hiện tổng | Dùng measure tôn trọng filter lịch |
| Status không lọc PAID | 4.300 thay vì 3.700 | Điều kiện PAID trong measure |
| Chỉ kiểm Grand Total | Không phát hiện phân bổ tháng sai | So từng tháng, ngày và Channel |
| Slicer không kết nối PivotChart | Chart giữ số cũ khi bảng khác đổi | Kiểm Report Connections |
| Excel Table đã thêm dòng nhưng không refresh model | Bản fact trong Pivot cũ | Refresh và xác minh số mới |
| Chỉ sử dụng MonthNo hoặc tên tháng | Gộp các năm không mong muốn | Dùng YearMonth/năm rõ ràng |
| Coi blank là số 0 bất kể tình trạng nguồn | Che thiếu dữ liệu hoặc quan hệ sai | Kiểm completeness và ngày không khớp |
| Tạo hai quan hệ active thay thế mà không kiểm đường lọc | Có thể mơ hồ ngữ nghĩa ngày | Một đường active mặc định hoặc role-playing rõ |
| Báo cáo ghi “Doanh thu tháng 11” không nêu OrderDate/PaidDate | Người đọc hiểu khác cơ sở kỳ | Công bố Metric ID, cơ sở ngày, phạm vi và version |

## 15. Bài tập thực hành

Dùng **chính xác 13 đơn F001–F013** trong mục 3 và DimDate gồm ngày **01/11/2026–31/01/2027**. Không thêm dữ liệu giả định khác khi tính đáp án.

**Câu 1.** Hãy mô tả grain của DimDate và FactSales. Cột nào thuộc phía one, cột nào thuộc phía many? Vì sao không dùng OrderID của fact làm khóa nối lịch?

**Câu 2.** Lập bảng lịch liên tục từ 01/11/2026 đến 31/01/2027. Có bao nhiêu dòng? Vì sao cần giữ cả ngày không phát sinh đơn?

**Câu 3.** Viết measure DAX tính **Paid Amount K** và **Paid Orders**. Chỉ rõ vì sao lọc Status = PAID là bắt buộc.

**Câu 4.** Khi Pivot Rows là DimDate[YearMonth] và Values là Paid Amount K, hãy tính kết quả cho ba tháng và Grand Total theo **OrderDate**.

**Câu 5.** Nếu dùng **FactSales[OrderDate]** thay DimDate[YearMonth] để nhóm Pivot và kết quả đúng, điều đó đã chứng minh quan hệ DimDate → FactSales hoạt động chưa? Giải thích.

**Câu 6.** Khi slicer chọn **2026-11 và 2026-12**, Paid Orders và Paid Amount K phải bằng bao nhiêu? Nếu mọi tháng đều là 3.700, hãy nêu ba nguyên nhân cần kiểm.

**Câu 7.** Với filter YearMonth = 2026-11, Channel = WEB, số tiền là bao nhiêu? Nếu chuyển sang APP thì bao nhiêu? Điều này kiểm hai loại filter nào?

**Câu 8.** Tại sao **30/11/2026** cho 400 theo OrderDate nhưng số này được ghi vào **tháng 12** khi dùng PaidDate? Nêu OrderID làm bằng chứng.

**Câu 9.** Viết measure dùng **USERELATIONSHIP** để phân nhóm theo PaidDate, và liệt kê ba số tổng theo tháng. Điều kiện nào phải tồn tại trong Data Model trước khi dùng hàm?

**Câu 10.** Một đồng nghiệp dùng **ALL(DimDate)** bên trong measure trên Pivot theo tháng. Kết quả mỗi tháng có thể thế nào? Trong trường hợp lọc Channel = WEB, measure xóa lịch còn bao nhiêu?

**Câu 11.** Một giao dịch mới có OrderDate 02/02/2027 nhưng DimDate dừng ở 31/01. Vì sao Pivot theo YearMonth có thể không hiển thị đúng? Cần làm gì trước khi công bố?

**Câu 12.** Một báo cáo theo tháng hiện **3.700** ở cả 2026-11/2026-12/2027-01. Hãy viết runbook chẩn đoán theo thứ tự từ trường Rows tới refresh.

**Câu 13.** Khi PivotTable đã thay đổi theo slicer nhưng PivotChart vẫn giữ số cũ, cần kiểm gì? Vì sao vấn đề này không nhất thiết do relationship?

**Câu 14.** Nếu người dùng yêu cầu “giá trị thanh toán thực tế theo ngày thanh toán” nhưng báo cáo vẫn đang dùng OrderDate, nên đổi nhãn hay đổi quan hệ/measure? Điều kiện nghiệm thu là gì?

### Gợi ý tự đối chiếu

1. **DimDate:** một ngày/một dòng, **Date là unique phía one**; **FactSales:** một OrderID/một dòng, **OrderDate lặp trên nhiều đơn nên phía many**. OrderID không chứa ánh xạ ngày để nối với DimDate.
2. **92 ngày** (30 + 31 + 31). Giữ ngày không có giao dịch để lịch liên tục, nhóm thời gian và kiểm coverage không phụ thuộc sự xuất hiện của đơn.
3. **Paid Amount K := CALCULATE(SUM(FactSales[AmountK]),FactSales[Status]="PAID")**; **Paid Orders := CALCULATE(DISTINCTCOUNT(FactSales[OrderID]),FactSales[Status]="PAID")**. Nếu không lọc Status, AmountK sẽ bao gồm 600 nghìn VND từ hai đơn CANCELLED.
4. OrderDate: **2026-11 = 1.400**, **2026-12 = 1.700**, **2027-01 = 600**, Grand Total **3.700 nghìn VND**; Paid Orders **5, 5, 1**.
5. **Chưa.** Nhóm trực tiếp bằng fact không cần DimDate để lọc; phải dùng **DimDate[YearMonth]** hoặc slicer DimDate và kiểm measure.
6. **10 đơn PAID**, **3.100 nghìn VND**. Các nguyên nhân: relationship thiếu/bất hoạt, Rows không lấy từ DimDate, DAX xóa filter lịch (ví dụ ALL(DimDate)); cũng kiểm refresh và kiểu ngày.
7. Tháng 11 WEB **750**, APP **650 nghìn VND**. Kiểm filter lịch từ dimension và filter kênh từ fact kết hợp đúng trong measure.
8. **F006** tạo **30/11**, thanh toán **02/12**, giá trị **400 nghìn VND**; cách gán kỳ đổi theo cột ngày.
9. **CALCULATE([Paid Amount K],USERELATIONSHIP(DimDate[Date],FactSales[PaidDate]))** với quan hệ ngày thanh toán bất hoạt đã tồn tại. Kết quả **1.000, 1.600, 1.100 nghìn VND**.
10. Measure xóa bộ lọc DimDate có thể trả **3.700 ở mỗi tháng**; khi lọc WEB và không xóa Channel, giá trị là **2.300 nghìn VND**.
11. Ngày mới ngoài phạm vi DimDate có thể không được nhóm đúng theo tháng. Mở rộng lịch qua **02/02/2027**, kiểm kiểu, refresh model và đối soát.
12. Kiểm **DimDate[YearMonth]** trong Rows/slicer → Pivot dùng Data Model → active relationship Date→OrderDate → unique/coverage/type → DAX ALL/REMOVEFILTERS → refresh/model/slicer connections → đối soát 30/11 = 400 và tháng 11 = 1.400.
13. Kiểm PivotChart gắn Pivot nào, slicer Report Connections, nguồn và cache/refresh của chart. Quan hệ có thể đã đúng trong Pivot nguồn nhưng chart không cùng filter.
14. Phải **đổi mô hình/measure hoặc lựa chọn vai trò ngày phù hợp**, đồng thời **đổi tên/metadata** cho đúng; chỉ đổi nhãn không đủ. Nghiệm thu PaidDate phải cho **1.000/1.600/1.100** theo ba tháng với tổng **3.700**.

### Checklist nghiệm thu đường truyền filter từ DimDate tới FactSales

- [ ] DimDate có **92 ngày liên tục**, một dòng/ngày, Date unique và không rỗng.
- [ ] FactSales có **13 OrderID duy nhất**, 11 PAID và 2 CANCELLED trong bộ mẫu.
- [ ] **DimDate[Date]** và **FactSales[OrderDate]** cùng kiểu Date, không lệch phần giờ và được định nghĩa cùng múi giờ nghiệp vụ nếu cần.
- [ ] Relationship active **DimDate[Date] (1) → FactSales[OrderDate] (*)** được kiểm trong Data Model.
- [ ] PivotTable dùng **Rows/Slicer từ DimDate**, không chỉ dùng ngày từ fact để tạo phép thử giả.
- [ ] Paid Amount K đúng định nghĩa PAID; không vô tình dùng ALL(DimDate) trong measure tháng.
- [ ] Kỳ OrderDate **2026-11 = 1.400; 2026-12 = 1.700; 2027-01 = 600 nghìn VND**.
- [ ] Chọn tháng 11 + 12 ra **3.100 nghìn VND**, không phải 3.700.
- [ ] Kênh WEB theo ba tháng là **750/950/600** và APP là **650/750/0** theo nguồn mẫu.
- [ ] Ngày **30/11** cho **F006 = 400**, ngày **29/12** cho **F011 = 500** khi lọc OrderDate.
- [ ] Nếu cần phân tích PaidDate, có quan hệ/measure riêng, kết quả **1.000/1.600/1.100**.
- [ ] Kiểm ngày ngoài DimDate, trường DateTime, YearMonth qua năm, dữ liệu rỗng và độ bao phủ.
- [ ] Slicer và PivotChart cùng kết nối tới Pivot/Data Model mong muốn; refresh thành công và kiểm lại số.
- [ ] Có tổng đối soát độc lập bằng Excel SUMIFS hoặc nguồn chuẩn và biết giải thích khoản CANCELLED **600 nghìn VND**.
- [ ] Báo cáo công bố **cơ sở ngày, đơn vị, phạm vi, Status, thời điểm refresh và trạng thái nguồn**.
- [ ] Người chịu trách nhiệm định nghĩa KPI, source, model và nghiệm thu đã được xác định.

**Ghi nhớ:** Trong Power Pivot, **bảng lịch quyết định tập ngày được chọn; quan hệ active chuyển tập ngày đó đến bảng fact; measure DAX tính trên giao dịch còn lại**. Muốn chứng minh hệ thống đúng, đừng chỉ nhìn Grand Total: phải thử **từng tháng, từng ngày, slicer, kênh và hai vai trò ngày**. Khi các phép kiểm đều khớp, người dùng mới có cơ sở tin vào báo cáo bán hàng theo thời gian.
