# Tổ chức Excel Table để vùng nguồn mở rộng khi thêm giao dịch

Trong báo cáo **Business Intelligence (BI)**, bảng tính thường bắt đầu bằng vài dòng giao dịch rồi tiếp tục nhận bản ghi mới mỗi ngày. Nếu công thức chỉ tham chiếu **A2:I6**, việc thêm hai giao dịch ở hàng 7 và 8 có thể không được tính trong báo cáo như mong đợi. Một biểu đồ hoặc PivotTable được cấu hình dựa trên vùng cố định cũng dễ bỏ sót dữ liệu mới. Sai lệch này có thể âm thầm ảnh hưởng đến quyết định kinh doanh dù bản thân công thức SUM hay COUNT vẫn hoàn toàn hợp lệ.

**Excel Table** — bảng có cấu trúc, tạo bằng **Insert → Table** hoặc **Ctrl + T** — giúp quản lý vùng dữ liệu như một tập bản ghi có tên, cột rõ ràng, bộ lọc và công thức tham chiếu theo tên cột. Khi được thiết kế đúng, Table **có thể tự mở rộng khi người dùng thêm giao dịch liền kề**, và các công thức dùng **structured references** có thể tự bao gồm dữ liệu mới mà không phải sửa tọa độ ô.

Bài thuộc chương **Excel và công thức cơ bản** của module **BUSINESS_INTELLIGENCE**: xây dựng báo cáo phục vụ quyết định kinh doanh, chuẩn hóa chỉ số, lập mô hình dữ liệu, bảng tính và dashboard, kiểm tra số liệu và tổ chức cập nhật báo cáo trong **Excel, Power BI, Tableau hoặc Looker**. Bài học hướng dẫn xây vùng nguồn Excel Table từ đầu đến cuối, kiểm chứng bằng một bộ giao dịch giả định, đồng thời làm rõ **giới hạn của tự mở rộng**: PivotTable, kết nối Power Query và dashboard không nhất thiết tự làm mới chỉ vì Table có thêm dòng.

Các mã, ngày, số tiền và định nghĩa KPI dưới đây là **dữ liệu thực hành giả định**, không phải thông tin của doanh nghiệp cụ thể.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích vì sao **vùng ô cố định** thường không phù hợp với dữ liệu giao dịch tăng theo thời gian.
2. Tạo, đặt tên và duy trì **Excel Table** với tiêu đề cột, grain và kiểu dữ liệu nhất quán.
3. Dùng **structured references** và **calculated columns** để công thức tự áp dụng cho giao dịch mới.
4. Viết **SUMIFS, COUNTIFS, SUBTOTAL** dựa trên Table, phân biệt số toàn bộ với tổng theo bộ lọc hiển thị.
5. Thêm giao dịch, xác minh Table đã mở rộng và đối soát báo cáo **trước/sau** bằng số liệu cụ thể.
6. Phân biệt **Table tự mở rộng** với **PivotTable refresh, Power Query refresh, biểu đồ và dữ liệu xuất ra công cụ BI**.
7. Thiết lập kiểm soát chất lượng nguồn và quy trình cập nhật giúp người khác sử dụng workbook an toàn.

## 1. Vấn đề của vùng dữ liệu cố định

### 1.1. Vì sao tham chiếu kiểu A2:I6 có thể gây lỗi?

Giả sử trang tính **Data** có năm giao dịch ở hàng 2–6. Một ô tổng được viết:

~~~excel
=SUM(I2:I6)
~~~

Khi người dùng nhập thêm giao dịch ở hàng 7–8, Excel **có thể** điều chỉnh một số tham chiếu trong một số thao tác/cấu hình, nhưng không nên dựa vào hành vi đó để bảo đảm vùng nguồn đã mở rộng. Ngoài ra, nếu chỉ số cần tính giao dịch trạng thái **PAID**, công thức SUM toàn cột còn có thể **tính cả giao dịch hủy**.

Hai nhóm lỗi cần phân biệt:

- **Lỗi vùng tham chiếu:** không lấy đủ các dòng mới.
- **Lỗi định nghĩa KPI:** lấy đủ dòng nhưng tính cả trạng thái không hợp lệ hoặc dùng sai trường.

Chuyển sang Excel Table xử lý tốt bài toán **vùng dữ liệu có thể lớn lên**, nhưng **không tự sửa** các lỗi định nghĩa KPI. Cần kết hợp Table với công thức có điều kiện và kiểm tra dữ liệu.

### 1.2. Table khác vùng ô thường ở đâu?

| Tiêu chí | Vùng ô thông thường | Excel Table |
|---|---|---|
| **Định danh** | A1:I6, vùng có thể thay đổi | Tên như **tblTransactions** |
| **Tham chiếu cột** | I2:I6 hoặc I:I | **tblTransactions[NetVND]** |
| **Thêm dòng** | Phải kiểm tra mọi tham chiếu liên quan | Thường tự mở rộng khi thêm ngay cạnh/ở cuối Table |
| **Công thức theo cột** | Sao chép hoặc kéo công thức | **Calculated column** có thể tự điền cho dòng mới |
| **Lọc/sắp xếp** | Cần bật bộ lọc, dễ chọn sai vùng | Có tiêu đề và filter tích hợp |
| **Định dạng** | Phải bảo trì vùng theo cách riêng | Kiểu hàng/cột của Table thường mở rộng cùng dữ liệu |
| **Nguồn Pivot/Power Query** | Có thể dùng nhưng vùng cố định dễ thiếu hàng | Có tên nguồn ổn định, dễ tham chiếu |
| **Điều kiện để số đúng** | Vẫn cần grain, khóa, kiểu và trạng thái hợp lệ | **Vẫn cần** grain, khóa, kiểu và trạng thái hợp lệ |

**Excel Table không phải cơ sở dữ liệu giao dịch.** Nó hỗ trợ tổ chức và phân tích trong workbook; nguồn có thể có trùng khóa, lỗi kiểu dữ liệu, thiếu ngày hoặc thiếu bản ghi nếu không có bước kiểm soát.

## 2. Chốt cấu trúc nguồn trước khi bấm Ctrl + T

### 2.1. Phát biểu grain và định nghĩa số

Trong bài này, **một dòng là một sự kiện giao dịch bán ở một nguồn giả định**, có mã giao dịch **TxnID duy nhất**. Mỗi dòng có ngày giao dịch **TxnDate**, kênh, trạng thái, số lượng, đơn giá và giảm giá.

Hai trạng thái trong bộ mẫu:

- **PAID:** giao dịch đã thanh toán, được tính vào chỉ số vận hành.
- **CANCELLED:** giao dịch hủy, **không** được tính vào chỉ số tiền đã thanh toán, dù vẫn giữ trong nguồn để đối soát.

**GrossVND = Quantity × UnitPriceVND.**

**NetVND = GrossVND − DiscountVND.**

Ở đây **NetVND là giá trị sau giảm giá của một dòng**, chưa xét hoàn tiền, thuế, phí, tỷ giá hoặc quy tắc kế toán. Chỉ số dùng trên báo cáo là:

**Paid Net Amount = SUM(NetVND) của các dòng Status = PAID trong kỳ và phạm vi đã chọn.**

Không gọi chỉ số này là “doanh thu thuần kế toán” hoặc “giá trị sau hoàn” khi nguồn chưa chứa các yếu tố đó.

### 2.2. Danh mục cột nên có

| Cột Excel Table | Kiểu/ý nghĩa | Quy tắc kiểm soát |
|---|---|---|
| **TxnID** | Mã giao dịch dạng văn bản | Không rỗng, không trùng trong phạm vi nguồn |
| **TxnDate** | Ngày giao dịch dạng ngày thực sự của Excel | Không phải chuỗi nhìn giống ngày |
| **Channel** | Mã kênh: WEB, APP… | Chỉ dùng danh mục đã thống nhất |
| **Status** | PAID, CANCELLED | Không trộn “Paid”, “PAID ” hoặc mã tự phát |
| **Quantity** | Số lượng | Số lớn hơn 0 theo quy tắc mẫu |
| **UnitPriceVND** | Đơn giá VND | Số không âm |
| **DiscountVND** | Tổng tiền giảm giá của dòng, VND | Không âm, không lớn hơn GrossVND |
| **GrossVND** | Cột tính = Quantity × UnitPriceVND | Cùng một công thức trên các dòng |
| **NetVND** | Cột tính = GrossVND − DiscountVND | Cùng một công thức trên các dòng |

Tên cột dùng ký tự dễ tham chiếu và không chứa khoảng trắng để công thức rõ ràng. Nếu nghiệp vụ cần tên cột thân thiện hơn, Excel vẫn hỗ trợ tên có khoảng trắng, nhưng cú pháp structured reference sẽ cần ngoặc phù hợp.

**Một hàng tiêu đề; một dòng một giao dịch; một cột một thuộc tính.** Tránh ô gộp, tiêu đề hai tầng, dòng tổng phụ hoặc các ghi chú chen giữa dữ liệu, vì chúng làm hỏng giả định hình chữ nhật của Table và có thể bị coi như giao dịch.

### 2.3. Dữ liệu ban đầu gồm năm giao dịch

Tại trang tính **Data**, nhập các trường A–G theo bảng dưới. Hai trường H–I sẽ được tạo bằng công thức.

| TxnID | TxnDate | Channel | Status | Quantity | UnitPriceVND | DiscountVND | GrossVND | NetVND |
|---|---|---|---|---:|---:|---:|---:|---:|
| TX001 | 02/11/2026 | WEB | PAID | 2 | 200.000 | 20.000 | 400.000 | **380.000** |
| TX002 | 03/11/2026 | APP | PAID | 1 | 300.000 | 0 | 300.000 | **300.000** |
| TX003 | 05/11/2026 | WEB | CANCELLED | 1 | 150.000 | 0 | 150.000 | **150.000** |
| TX004 | 10/11/2026 | WEB | PAID | 3 | 100.000 | 30.000 | 300.000 | **270.000** |
| TX005 | 11/11/2026 | APP | PAID | 1 | 250.000 | 25.000 | 250.000 | **225.000** |

Các giá trị H–I hiển thị ở bảng chỉ là **kết quả kỳ vọng để đối chiếu**; trong workbook thực hành phải nhập công thức, không gõ cứng các số kết quả.

Dữ liệu ngày dùng **tháng 11/2026**, kênh WEB và APP, đơn vị VND. Để tránh lỗi ngày tháng, nhập ngày dưới dạng **kiểu Date của Excel**, đặt định dạng hiển thị **dd/mm/yyyy**. Trong tập mẫu không có mã giao dịch trùng và không có khoản hoàn tiền.

## 3. Tạo và đặt tên Excel Table

### 3.1. Thao tác từng bước

1. Tại sheet **Data**, nhập hàng 1 gồm chín tiêu đề chính xác từ **TxnID** đến **NetVND**. Nhập năm dòng dữ liệu vào A2:G6; để H2:I6 trống trước khi thêm công thức.
2. Chọn một ô bên trong vùng A1:I6, hoặc chọn rõ toàn bộ **A1:I6**.
3. Nhấn **Ctrl + T** (hoặc chọn **Insert → Table**).
4. Kiểm tra vùng chọn **A1:I6**; bật **My table has headers / Bảng của tôi có tiêu đề**.
5. Xác nhận Table được tạo. Vào **Table Design / Thiết kế Bảng**, đổi **Table Name** thành **tblTransactions**.
6. Bật hoặc kiểm tra nút lọc ở tiêu đề; chọn kiểu màu bảng giúp nhìn hàng nhưng không coi màu là dữ liệu nghiệp vụ.
7. Kiểm tra số dòng dữ liệu ban đầu: **5 giao dịch**, không tính hàng tiêu đề.

Tên Table nên **duy nhất trong workbook**, không chứa khoảng trắng, không trông như địa chỉ ô và dễ phân biệt với tên sheet. Ví dụ dùng **tblTransactions** thay vì Table1, Table2 để công thức dễ bảo trì.

**Chú ý:** giao diện/ribbon có thể khác nhau giữa Excel Windows, Mac và web. Tên menu có thể khác theo ngôn ngữ; thao tác cốt lõi là **chuyển vùng thành Table có header và đặt tên**.

### 3.2. Phân biệt Table Name và worksheet Name

- **Data** là tên sheet chứa dữ liệu.
- **tblTransactions** là tên đối tượng Table.
- **NetVND** là tiêu đề cột bên trong Table.

Một công thức trên sheet Report có thể tham chiếu trực tiếp:

~~~excel
=SUM(tblTransactions[NetVND])
~~~

Không cần viết kiểu **Data!I2:I6** khi muốn dùng toàn bộ cột dữ liệu của Table. Tên Table vẫn được dùng khi chuyển nó sang một vị trí khác trong cùng workbook, miễn chưa bị xóa hoặc đổi tên không tương thích.

### 3.3. Table không nên chứa những gì?

Không đặt **tiêu đề báo cáo**, dòng **“Tổng tháng 11”**, hình ảnh, ghi chú hoặc dữ liệu hai loại sự kiện khác grain xen trong Table giao dịch. Nếu cần số tổng hoặc biểu đồ, tạo riêng sheet **Report** và lấy dữ liệu từ Table.

Tránh chừa **một hàng trống giữa dữ liệu và dòng mới**. Table có thể không nhận diện dòng mới nếu nó nằm cách vùng hiện tại, dữ liệu bên dưới vướng nội dung khác hoặc hành vi tự mở rộng đã bị tắt. Luôn kiểm tra vùng Table sau khi bổ sung.

## 4. Structured references: tham chiếu cột thay vì tọa độ ô

### 4.1. Những cách viết cần biết

| Structured reference | Ý nghĩa | Trường hợp sử dụng |
|---|---|---|
| **tblTransactions[NetVND]** | Các ô dữ liệu trong cột NetVND của Table, không gồm header và Total Row | SUM/SUMIFS, biểu đồ, kiểm thử |
| **tblTransactions[Status]** | Toàn bộ cột trạng thái của Table | Điều kiện SUMIFS/COUNTIFS |
| **[@Quantity]** | Quantity ở **dòng hiện tại của Table** | Calculated column |
| **[@UnitPriceVND]** | UnitPriceVND ở dòng hiện tại | Tính tiền tại dòng |
| **[@GrossVND]** | GrossVND ở dòng hiện tại | Tính sau giảm giá |
| **tblTransactions[#Headers]** | Hàng tiêu đề của Table | Kiểm tra cấu trúc khi cần |
| **tblTransactions[#All]** | Toàn bộ Table gồm header và Total Row nếu bật | Không dùng trực tiếp cho SUM số giao dịch |

Dấu **@** có ý nghĩa quan trọng: nó tham chiếu giá trị **của chính dòng đang tính**, không phải toàn bộ cột. Một công thức ở cột GrossVND mà dùng toàn bộ Quantity không đúng với phép tính một dòng.

### 4.2. Tạo calculated columns

Nhập tại **H2** (cột GrossVND của Table):

~~~excel
=[@Quantity]*[@UnitPriceVND]
~~~

Nhập tại **I2** (cột NetVND):

~~~excel
=[@GrossVND]-[@DiscountVND]
~~~

Thông thường Excel nhận đây là **calculated column** và tự điền công thức cho các dòng còn lại của Table. Kiểm tra H2:H6 và I2:I6 đã có công thức hoặc kết quả nhất quán. Khi dòng mới được thêm vào Table, Excel thường **sao chép công thức cột** sang dòng mới.

Nếu Excel không tự điền, cần kiểm tra dữ liệu/công thức khác nhau trong cột và tùy chọn tự động **Fill formulas in tables to create calculated columns** trong cài đặt AutoCorrect/AutoFormat của phiên bản đang sử dụng. Không nên lặng lẽ để một số dòng có công thức còn dòng khác chứa số nhập tay.

### 4.3. Vì sao calculated column đáng tin cậy hơn sao chép thủ công?

Trong bảng thường, người dùng phải nhớ kéo **H7:I8** sau khi thêm giao dịch. Trong Table với calculated column nhất quán, công thức có thể tự áp dụng, giảm nguy cơ dòng mới **NetVND rỗng**.

Tuy vậy, vẫn cần xác minh sau khi paste nhiều dòng hoặc nhập dữ liệu từ nguồn bên ngoài. Nếu người dùng vô tình thay một ô công thức bằng một con số gõ tay, Table không thể tự chứng minh rằng công thức còn thống nhất.

### 4.4. Tên cột có khoảng trắng

Nếu dùng tiêu đề **Unit Price VND** thay vì UnitPriceVND, công thức tham chiếu cột cùng dòng có dạng như:

~~~excel
=[@Quantity]*[@[Unit Price VND]]
~~~

Cú pháp ngoặc vuông lồng nhau giúp Excel hiểu đây là một tên cột có khoảng trắng. Trong bài này ưu tiên tên không có khoảng trắng để người mới học dễ kiểm tra.

## 5. Thêm giao dịch và kiểm chứng Table mở rộng

### 5.1. Thêm hai giao dịch vào cuối Table

Sau khi đã tạo **tblTransactions** với năm dòng, nhập hai dòng mới ngay bên dưới vùng dữ liệu (lúc đầu là hàng 7–8 của sheet Data):

| TxnID | TxnDate | Channel | Status | Quantity | UnitPriceVND | DiscountVND | GrossVND kỳ vọng | NetVND kỳ vọng |
|---|---|---|---|---:|---:|---:|---:|---:|
| **TX006** | 12/11/2026 | APP | PAID | 2 | 175.000 | 10.000 | **350.000** | **340.000** |
| **TX007** | 15/11/2026 | WEB | PAID | 1 | 120.000 | 0 | **120.000** | **120.000** |

Có hai cách thường được dùng:

1. **Nhấn Tab ở ô cuối cùng của dòng cuối Table** để thêm một dòng mới rồi điền dữ liệu.
2. **Nhập hoặc paste ngay dưới Table**, đảm bảo dữ liệu liền kề đúng thứ tự cột và không có hàng trống/ngăn cách.

Nếu vùng không nới ra, chọn **Table Design → Resize Table** và điều chỉnh nguồn thành **A1:I8**, hoặc thêm dòng bằng thao tác **Insert Table Rows** trong Table. Cách khắc phục cần bảo đảm dữ liệu nằm **bên trong đường biên Table**, không chỉ trông giống hàng có cùng màu nền.

### 5.2. Ba kiểm tra bắt buộc sau khi thêm

1. **Phạm vi:** chọn một ô trong TX007, kiểm tra Excel còn hiện tên **tblTransactions** và hàng TX007 thuộc Table. Tổng số dòng dữ liệu phải là **7**.
2. **Công thức:** ô GrossVND/NetVND của TX006 và TX007 có công thức calculated column, trả đúng **350.000/340.000** và **120.000/120.000**.
3. **Báo cáo:** công thức structured reference trên sheet Report tự tính lại và đã bao gồm hai giao dịch mới. Nếu workbook ở chế độ **Manual Calculation**, cần tính lại theo quy trình trước khi kết luận số không đổi.

**Lưu ý Total Row:** nếu bật **Total Row**, Excel có một hàng tổng ở cuối Table. Người dùng phải thêm giao dịch như **dòng dữ liệu mới** của Table, không ghi đè ô tổng. Structured reference theo tên cột như **tblTransactions[NetVND]** chỉ lấy dòng dữ liệu, không lấy Total Row.

### 5.3. Sơ đồ luồng

~~~mermaid
flowchart TD
    A["Nguồn: giao dịch TX001–TX005"] --> B["Excel Table: tblTransactions"]
    C["Thêm TX006 và TX007"] --> B
    B --> D["Cột GrossVND, NetVND tự tính"]
    D --> E["Kiểm kiểu, khóa, trạng thái và số dòng"]
    E --> F["SUMIFS / COUNTIFS theo tên Table"]
    F --> G["Report + Pivot/Chart sau refresh cần thiết"]
    G --> H["Đối soát và ghi ngày cập nhật"]
~~~

Một luồng tốt không dừng ở bước **Table đã lớn lên**. Người vận hành phải chắc chắn mọi phần **tiêu thụ dữ liệu** cũng đã cập nhật và con số vẫn đúng định nghĩa.

## 6. Tạo báo cáo bằng SUMIFS và COUNTIFS với Table

### 6.1. Tham chiếu toàn cột nhưng vẫn phải lọc Status

Công thức dưới đây **không phù hợp để công bố Paid Net Amount**:

~~~excel
=SUM(tblTransactions[NetVND])
~~~

Vì nó cộng cả dòng **TX003 = CANCELLED**, trong bộ dữ liệu sau khi thêm hai giao dịch nó cho **1.785.000 VND**, cao hơn Paid Net Amount thực tế **150.000 VND**.

Nếu chỉ cần số tiền PAID của tất cả các ngày trong Table, dùng:

~~~excel
=SUMIFS(tblTransactions[NetVND],tblTransactions[Status],"PAID")
~~~

Sau khi thêm TX006 và TX007, kết quả đúng là **1.635.000 VND**.

### 6.2. Tổng tiền PAID trong tháng 11/2026

Dùng khoảng ngày **nửa mở** để bao trùm cả tháng và không bỏ sót giao dịch có thành phần giờ:

~~~excel
=SUMIFS(
    tblTransactions[NetVND],
    tblTransactions[Status],"PAID",
    tblTransactions[TxnDate],">="&DATE(2026,11,1),
    tblTransactions[TxnDate],"<"&DATE(2026,12,1)
)
~~~

**Kết quả sau khi mở rộng:** **1.635.000 VND**. Excel sử dụng kiểu Date/DateTime thực sự trong các điều kiện so sánh này; nếu TxnDate là **chuỗi ký tự**, kết quả có thể thiếu hoặc không đúng. Không chữa bằng cách tùy ý chuyển tất cả ngày lỗi thành số 0.

### 6.3. Phân tích riêng theo kênh

Để tính **WEB tháng 11/2026**:

~~~excel
=SUMIFS(
    tblTransactions[NetVND],
    tblTransactions[Status],"PAID",
    tblTransactions[Channel],"WEB",
    tblTransactions[TxnDate],">="&DATE(2026,11,1),
    tblTransactions[TxnDate],"<"&DATE(2026,12,1)
)
~~~

Kết quả **WEB = 770.000 VND** từ TX001 **380.000**, TX004 **270.000**, TX007 **120.000**.

Kênh APP có **865.000 VND** từ TX002 **300.000**, TX005 **225.000** và TX006 **340.000**. Đối soát **770.000 + 865.000 = 1.635.000 VND**.

**Đếm giao dịch PAID**, khi một dòng đúng một TxnID duy nhất như bộ mẫu:

~~~excel
=COUNTIFS(
    tblTransactions[Status],"PAID",
    tblTransactions[TxnDate],">="&DATE(2026,11,1),
    tblTransactions[TxnDate],"<"&DATE(2026,12,1)
)
~~~

Kết quả là **6 giao dịch PAID**. Trong dữ liệu thực tế, COUNTIFS đếm **dòng**, không mặc nhiên đếm **TxnID duy nhất**; nếu có mã giao dịch trùng, phép đếm này có thể bị phình và phải sửa lỗi nguồn/khử trùng theo quy tắc.

### 6.4. Dùng ô tham số để đổi tháng

Nếu sheet **Report** có:

- Ô **B2** là ngày đầu kỳ, nhập một **Date thực sự**: **01/11/2026**.
- Ô **B3** tính ngày đầu kỳ sau:

~~~excel
=EDATE(B2,1)
~~~

Thì công thức KPI có thể viết:

~~~excel
=SUMIFS(
    tblTransactions[NetVND],
    tblTransactions[Status],"PAID",
    tblTransactions[TxnDate],">="&$B$2,
    tblTransactions[TxnDate],"<"&$B$3
)
~~~

Cách này tái sử dụng công thức cho kỳ khác mà không phải sửa từng ngày trong nhiều công thức. Phải đảm bảo **B2 là ngày đầu tháng**, không nhập ngày 15/11 rồi nhầm là cả tháng.

Trong một số cài đặt Excel theo locale, dấu ngăn đối số hàm là **chấm phẩy (;)** thay vì **dấu phẩy (,)**. Ví dụ trong bài dùng dấu phẩy; người học cần điều chỉnh đúng thiết lập của Excel đang dùng.

### 6.5. SUMIFS không đồng nghĩa “tổng các dòng đang nhìn thấy”

Nếu người dùng lọc Table để chỉ hiện WEB, công thức SUMIFS không có điều kiện Channel vẫn tính cả WEB **và APP** theo các điều kiện mà công thức đã khai báo. Nó không tự nhận bộ lọc đang áp dụng trên Table như một điều kiện SUMIFS.

Để xem tổng của **các dòng đang hiển thị sau khi lọc Table**, có thể dùng:

~~~excel
=SUBTOTAL(109,tblTransactions[NetVND])
~~~

Mã **109** tính tổng và loại trừ các dòng bị filter hoặc ẩn thủ công theo hành vi SUBTOTAL của Excel. Nhưng nếu người dùng **không lọc Status = PAID**, SUBTOTAL vẫn có thể cộng **CANCELLED**. Muốn so cùng chỉ số, phải bảo đảm **bộ lọc được áp dụng đúng**.

Đây là hai nhu cầu khác nhau:

| Nhu cầu | Công thức thích hợp |
|---|---|
| KPI chính thức theo quy tắc PAID và kỳ | **SUMIFS có điều kiện rõ ràng** |
| Tổng dữ liệu **đang hiển thị** sau filter thủ công | **SUBTOTAL** (và kiểm đúng filter) |
| Đếm số dòng PAID trong Table | **COUNTIFS**, nếu đã bảo đảm mỗi giao dịch một dòng |
| Tính giá trị một dòng | Calculated column với **[@TênCột]** |

## 7. Đối soát trước và sau khi Table có giao dịch mới

### 7.1. Kiểm tra hai trạng thái dữ liệu

| Chỉ tiêu theo bộ mẫu | Trước khi thêm TX006–TX007 | Sau khi thêm |
|---|---:|---:|
| **Số dòng Table** | **5** | **7** |
| **Số giao dịch PAID** | **4** | **6** |
| **Số giao dịch CANCELLED** | **1** | **1** |
| **Gross của PAID** | **1.250.000 VND** | **1.720.000 VND** |
| **Giảm giá của PAID** | **75.000 VND** | **85.000 VND** |
| **Paid Net Amount** | **1.175.000 VND** | **1.635.000 VND** |
| **WEB PAID Net** | **650.000 VND** | **770.000 VND** |
| **APP PAID Net** | **525.000 VND** | **865.000 VND** |
| **SUM Net không lọc Status** | **1.325.000 VND** | **1.785.000 VND** |

**Đối chiếu mức tăng:** TX006 đóng góp **340.000 VND**, TX007 đóng góp **120.000 VND**; tổng tăng **460.000 VND**. Vì vậy **1.175.000 + 460.000 = 1.635.000 VND**.

**Đối chiếu giữa các công thức:** Gross PAID − Discount PAID = **1.720.000 − 85.000 = 1.635.000 VND**. Và tổng theo kênh **770.000 + 865.000 = 1.635.000 VND**. Nếu những phép đối chiếu này không khớp, chưa đủ điều kiện công bố báo cáo.

### 7.2. Vì sao tổng số dòng không đủ làm kiểm thử?

Table có đúng **7 dòng** chưa chứng minh dữ liệu chuẩn:

- TxnID TX006 có thể bị nhập **hai lần**, trong khi TX007 bị thiếu.
- NetVND của một dòng có thể bị **gõ cứng sai** hoặc thiếu công thức.
- Status có thể ghi “PAID ” với khoảng trắng thừa và bị SUMIFS bỏ qua.
- TxnDate có thể là chuỗi văn bản thay vì kiểu Date, gây sai khi lọc kỳ.
- Giảm giá có thể lớn hơn tổng tiền khiến NetVND âm không hợp lệ theo quy tắc của bài.
- Một sheet Report có thể đang đọc **Table khác** hoặc dùng vùng A2:I6 cũ.

Do đó kiểm thử phải kết hợp **số dòng, khóa, trạng thái, kiểu dữ liệu, công thức và tổng tiền**.

### 7.3. Kiểm tra công thức và phân rã

Trên sheet Report, nên đặt các KPI đối soát:

- **PaidCount** = COUNTIFS với Status = PAID.
- **CancelledCount** = COUNTIFS với Status = CANCELLED.
- **PaidGross** = SUMIFS trên GrossVND với Status = PAID.
- **PaidDiscount** = SUMIFS trên DiscountVND với Status = PAID.
- **PaidNet** = SUMIFS trên NetVND với Status = PAID.
- **ReconciliationDiff** = PaidGross − PaidDiscount − PaidNet.

**ReconciliationDiff phải bằng 0 VND** với bộ mẫu. Nếu khác 0, cần xem dữ liệu và công thức trước khi refresh báo cáo.

Có thể phân rã thêm theo Channel và TxnDate để chứng minh hai giao dịch mới đã đi vào báo cáo đúng nhóm.

## 8. Kiểm soát chất lượng dữ liệu ngay trong Table

### 8.1. Phát hiện mã giao dịch trùng

Thêm một cột **TxnIDCheck** bên phải Table, dùng công thức calculated column:

~~~excel
=IF([@TxnID]="","THIẾU MÃ",IF(COUNTIF(tblTransactions[TxnID],[@TxnID])>1,"TRÙNG","OK"))
~~~

Với bộ mẫu, cả bảy dòng phải trả về **OK**. Nếu cố ý thêm một dòng khác có TxnID = TX006, cả các dòng có cùng mã có thể bị đánh dấu **TRÙNG**.

Công thức này là **cảnh báo**, không tự ngăn được thao tác paste mã trùng. Trong nguồn nhiều hệ thống, khóa duy nhất có thể phải là **SourceSystem + TxnID**, thay vì TxnID đơn lẻ. Khi đó cần thiết kế cột mã nguồn và quy tắc kiểm tra khóa ghép.

### 8.2. Kiểm tra logic tiền

Một cột kiểm tra ví dụ có thể áp dụng:

~~~excel
=IF(
    OR(
        [@Quantity]<=0,
        [@UnitPriceVND]<0,
        [@DiscountVND]<0,
        [@DiscountVND]>[@GrossVND]
    ),
    "KIỂM TRA",
    "OK"
)
~~~

Đây chỉ là quy tắc **giá trị số hợp lệ theo bộ mẫu**, chưa phát hiện hết ô rỗng hoặc giá trị văn bản. Cần kết hợp thêm kiểm **bắt buộc nhập dữ liệu**, **kiểu số**, **ngày**, **mã kênh** và **trạng thái**. Không tự đổi giá trị lỗi thành 0 để công thức chạy, vì 0 và chưa biết là hai trạng thái khác nhau.

### 8.3. Sử dụng Data Validation

Có thể thiết lập kiểm soát nhập:

| Cột | Quy tắc Data Validation gợi ý | Lý do |
|---|---|---|
| **Channel** | Danh sách WEB, APP | Tránh tạo nhãn khác nhau cho cùng kênh |
| **Status** | Danh sách PAID, CANCELLED | SUMIFS nhận đúng điều kiện |
| **TxnDate** | Kiểu ngày trong khoảng được phép | Không bị hiểu là văn bản |
| **Quantity** | Số nguyên dương | Ngăn số lượng không hợp lệ theo tình huống |
| **UnitPriceVND** | Số không âm | Ngăn lỗi dấu/kiểu |
| **DiscountVND** | Số không âm; kiểm thêm không vượt Gross | Tránh Net âm ngoài quy tắc |

Data Validation giúp **giảm lỗi nhập tay** nhưng không thay kiểm tra sau paste hoặc import. Kiểm tra xem quy tắc có áp dụng **cả dòng mới** khi Table mở rộng hay không; tùy cách tạo cột, paste và thiết lập Excel, không nên mặc định mọi quy tắc sẽ tự đi theo mà không thử nghiệm.

### 8.4. Dữ liệu ngày và số thường trông giống nhau nhưng khác kiểu

- Chuỗi **"12/11/2026"** có thể được Excel hiểu theo locale; tốt nhất kiểm cột thực sự là ngày được lưu dưới dạng số seri ngày của Excel.
- Chuỗi **"340.000"** có thể được hiểu là ba trăm bốn mươi hoặc ba trăm bốn mươi nghìn, tùy dấu thập phân/hàng nghìn của locale. Không nên nhập tiền bằng một công thức ghép chuỗi.
- Khi import CSV, chọn kiểu dữ liệu/culture rõ ràng để tránh đổi ngày 02/11 thành 11/02 hoặc tiền thành text.
- Quy định **VND** ở metadata/cột hoặc tiêu đề báo cáo; không cộng các đồng tiền khác nhau nếu chưa có chính sách tỷ giá.

Khi dùng Excel Table như nguồn cho Power BI hoặc các công cụ khác, lỗi kiểu ngày/số có thể được truyền tiếp. Cần kiểm nguồn ngay tại **điểm nhập và làm mới**.

## 9. Table mở rộng nhưng PivotTable, chart và kết nối có tự cập nhật?

Đây là phân biệt quan trọng nhất khi vận hành một workbook BI.

### 9.1. Công thức structured reference

Những công thức như **SUMIFS(tblTransactions[...])** thường tự bao gồm các dòng mới **khi Table đã thực sự mở rộng và workbook được tính toán lại**. Nếu một báo cáo vẫn không đổi, kiểm tra phạm vi Table, status/ngày, calculation mode và công thức tham chiếu.

### 9.2. PivotTable lấy dữ liệu từ Table

Tạo PivotTable có nguồn là **tblTransactions** thay vì một vùng cố định như **Data!A1:I6**:

1. Chọn một ô trong tblTransactions.
2. Vào **Insert → PivotTable** và kiểm tra nguồn là tên Table.
3. Đặt **Status** làm filter, **Channel** vào Rows, **NetVND** vào Values.
4. Chọn **PAID** và định dạng tổng tiền là VND.
5. Thêm TX006/TX007 rồi **Refresh** PivotTable để đọc các dòng mới.

**Table mở rộng không đồng nghĩa PivotTable cache tự refresh ngay tức thì.** Một số thiết lập/phiên bản có thể cho phép làm mới khi mở file hoặc có tính năng tự làm mới, nhưng quy trình BI không được dựa vào điều đó khi chưa kiểm chứng. Nếu kết quả Pivot vẫn ở **1.175.000 VND**, kiểm tra **nguồn tblTransactions** và thực hiện refresh; kỳ vọng sau refresh là **1.635.000 VND**.

Một PivotTable xây từ **SUM toàn NetVND** mà không lọc Status vẫn cho **1.785.000 VND**. Refresh chỉ làm số mới, không sửa định nghĩa sai.

### 9.3. Biểu đồ trực tiếp và PivotChart

| Cách cấp dữ liệu cho biểu đồ | Hành vi cần kiểm tra |
|---|---|
| **Chart tham chiếu tới các cột Table** | Thường có thể mở rộng theo Table, tùy cách tạo series và cấu hình; kiểm thực tế sau thêm dòng |
| **Chart lấy các KPI SUMIFS trên sheet Report** | Đổi khi công thức tính lại; series nguồn phải tham chiếu đúng KPI |
| **PivotChart từ PivotTable** | Phụ thuộc dữ liệu Pivot đã được refresh |
| **Chart tham chiếu vùng cố định A2:I6** | Có nguy cơ không lấy TX006/TX007 |
| **Chart lấy dữ liệu đã xuất ra file khác** | Phải cập nhật nguồn hoặc kết nối theo quy trình riêng |

Để giảm rủi ro, **đối chiếu số trên biểu đồ với bảng Report/Pivot và Table** sau mỗi lần làm mới. Không chỉ quan sát hình dạng cột hoặc thời gian file được lưu.

### 9.4. Power Query và dữ liệu nhập từ file/API

Có hai chiều dữ liệu rất khác nhau:

**Trường hợp A — Table là nguồn nhập thủ công:** Người dùng thêm giao dịch trực tiếp vào tblTransactions. Công thức structured reference có thể tính lại ngay khi Table nới vùng. Một Power Query **đọc từ Table** có thể cần **Refresh** để đọc dữ liệu mới vào các bảng kết quả mà truy vấn tạo.

**Trường hợp B — Table là đầu ra của Power Query:** Query nhận dữ liệu từ CSV, folder hoặc cơ sở dữ liệu rồi **load ra Table**. Khi có giao dịch mới ở nguồn ngoài, cần **Refresh** truy vấn để cập nhật bảng kết quả; không nhập thủ công vào một Table đầu ra mà không có chính sách, vì lần refresh tiếp theo có thể **ghi lại hoặc loại bỏ** những chỉnh sửa ấy.

Trong một quy trình nạp tự động, **Refresh All** có thể cập nhật nhiều connection và PivotTable tùy thứ tự, tính năng và cấu hình. Hãy kiểm tra **kết quả thực tế**, các dependency và thời điểm refresh thành công; một nút Refresh All không thay đối soát.

### 9.5. Khi dùng Excel Table để đưa dữ liệu sang Power BI, Tableau hoặc Looker

Excel Table có tên giúp xác định rõ vùng nguồn khi công cụ khác được cấu hình để đọc workbook. Tuy nhiên:

- **Lưu file** và **refresh công cụ BI** là những bước riêng biệt.
- Một công cụ đang đọc **bản workbook cũ, extract cũ hoặc bản cache cũ** có thể không thấy TX006/TX007.
- Phải kiểm mapping kiểu dữ liệu, khóa, các dòng PAID và định nghĩa chỉ số ở lớp BI.
- Nếu dùng semantic model chứng nhận ở kho dữ liệu, Excel Table có thể là **tệp đầu vào/trung gian**, không nên tự trở thành nguồn KPI chính thức khi chưa có kiểm soát.
- Quyền đọc file, dữ liệu khách hàng và chính sách chia sẻ phải được xem xét; không chia sẻ workbook chứa giao dịch chi tiết vượt phạm vi.

Bảng Excel có thể là công cụ vận hành rất hữu ích ở quy mô phù hợp, nhưng **chỉ mở rộng Table không đủ để bảo đảm dashboard bên ngoài đã dùng dữ liệu mới**.

## 10. Tổ chức workbook và quy trình cập nhật cho BI

### 10.1. Cấu trúc workbook đề xuất

| Sheet | Vai trò | Nguyên tắc |
|---|---|---|
| **Data** | Chỉ chứa **tblTransactions**, cột nguồn và các cột tính/kiểm thử | Một hàng/một giao dịch; không xen dòng tổng |
| **Report** | KPI PAID, phân tích theo kênh, kỳ | Dùng structured references và measure đã định nghĩa |
| **Dictionary** (tùy nhu cầu) | Giải thích grain, cột, trạng thái, đơn vị, cutoff, người sở hữu | Không nhúng giá trị bí mật/nhạy cảm không cần thiết |
| **Checks** (tùy nhu cầu) | Đối soát tổng, số mã trùng, dòng lỗi, thời điểm nhập | Cảnh báo rõ trước khi phát hành |

Không bắt buộc có bốn sheet cho một bài nhỏ, nhưng **tách dữ liệu đầu vào khỏi báo cáo** giúp giảm rủi ro người dùng gõ đè lên công thức hoặc chèn dòng tổng vào nguồn.

### 10.2. Chu trình vận hành mỗi lần nhận giao dịch

~~~mermaid
flowchart TD
    A["Nhận giao dịch mới và xác nhận kỳ/nguồn"] --> B["Thêm vào đúng tblTransactions / refresh nguồn"]
    B --> C["Xác minh Table bao gồm toàn bộ dòng mới"]
    C --> D["Kiểm công thức, khóa, trạng thái, ngày, số tiền"]
    D --> E{"Đối soát đạt?"}
    E -->|Không| F["Dừng phát hành, sửa nguồn/lỗi và kiểm lại"]
    E -->|Có| G["Cập nhật công thức, Pivot, chart và kết nối cần thiết"]
    G --> H["Đối chiếu KPI trên Report với nguồn"]
    H --> I["Ghi ngày/kỳ, trạng thái và bàn giao báo cáo"]
~~~

Trước khi công bố, người phụ trách nên ghi **ngày nghiệp vụ**, **phạm vi nguồn**, **thời điểm nhận dữ liệu**, **thời điểm refresh thành công**, **người kiểm tra** và **các ngoại lệ**. Một file được lưu lúc 10:00 không có nghĩa dữ liệu giao dịch đã đầy đủ tới 10:00.

### 10.3. Ai chịu trách nhiệm phần nào?

- **Chủ nguồn:** cung cấp giao dịch đúng khóa, ngày, trạng thái và phạm vi.
- **Người quản trị workbook:** bảo vệ cấu trúc Table, đặt tên, quy tắc tính và kiểm dữ liệu.
- **Chủ KPI/nghiệp vụ:** chốt thế nào là PAID, thế nào là giá trị sau giảm giá, kỳ và phạm vi được tính.
- **Người phát triển BI:** dùng đúng Table/kết nối, bảo đảm Pivot, semantic model và biểu đồ được refresh/đối soát.
- **Người sử dụng:** xem kỳ, phạm vi và trạng thái công bố; báo lỗi khi số khác giữa các trang.

Một người có thể kiêm nhiệm, nhưng phải rõ **ai xác nhận dữ liệu đã đủ** và **ai xác nhận báo cáo đã cập nhật**.

## 11. Khắc phục khi Table không mở rộng hoặc báo cáo không đổi

| Hiện tượng | Khả năng nguyên nhân | Cách kiểm tra/khắc phục |
|---|---|---|
| TX006 hiện ở hàng 7 nhưng không thuộc Table | Có dòng trống, nhập cách vùng, không auto expand | Chọn TX006 kiểm Table Design, dùng Resize Table/Insert Table Rows |
| Dòng mới không có GrossVND/NetVND | Calculated column bị tắt/không đồng nhất, paste đè công thức | So công thức các dòng, phục hồi công thức cột, kiểm setting |
| SUMIFS vẫn bằng 1.175.000 | Table chưa nới, TX006/TX007 không phải PAID/ngày đúng, chế độ Manual | Kiểm phạm vi, kiểu ngày, Status, calculation mode |
| SUM(NetVND) thành 1.785.000 | Đã tính CANCELLED TX003 | Dùng SUMIFS Status=PAID thay vì SUM toàn Table |
| Pivot vẫn 1.175.000 | Chưa refresh hoặc nguồn Pivot là vùng cũ | Refresh Pivot, chọn đúng nguồn tblTransactions |
| Biểu đồ không thêm dòng mới | Series tham chiếu vùng cố định hoặc Pivot chưa refresh | Kiểm Select Data, Table source, refresh Pivot |
| Power Query không hiện TX007 | Chưa refresh query hoặc nguồn file khác | Kiểm query source, refresh, số dòng đầu/ra |
| Ngày 12/11 bị hiểu thành 11/12 | Locale/định dạng import khác | Chuyển theo locale đúng, kiểm kiểu Date thực tế |
| SUMIFS không tính một dòng PAID | Status có khoảng trắng/ký tự khác, ngày dạng text | Chuẩn hóa nguồn, validation và kiểm từng dòng |
| Một giao dịch bị tính hai lần | Trùng TxnID hoặc paste lặp | Chạy kiểm khóa trùng, sửa theo nguồn gốc, không dùng DISTINCT che lỗi |
| Tổng Pivot khác Report | Bộ lọc khác, cache chưa refresh, công thức KPI khác | So cùng kỳ, Status, Channel, snapshot và version |
| Workbook chậm khi nhiều dữ liệu | Quá nhiều công thức tham chiếu, định dạng, pivot, dữ liệu lớn | Giảm cột không cần thiết, gom dữ liệu, cân nhắc Power Query/kho BI |
| Nguồn Excel lên dashboard vẫn cũ | File chưa lưu, kết nối/extract/semantic chưa làm mới | Kiểm từng bước tới report, không chỉ Table |

**Câu hỏi chẩn đoán theo thứ tự:** dữ liệu mới **nằm trong Table chưa** → công thức **đã tính ở dòng mới chưa** → KPI **có điều kiện đúng chưa** → Pivot/chart/kết nối **đã refresh chưa** → dashboard **đang hiển thị phiên bản nào**?

## 12. Thực hành có kiểm soát: làm lại từ đầu

### 12.1. Nhiệm vụ

Dùng đúng bộ dữ liệu TX001–TX007 trong bài. Không thêm giao dịch tự tưởng tượng khi làm các câu tính toán.

1. Tạo workbook với **Data** và **Report**. Trên Data tạo **tblTransactions** từ năm dòng TX001–TX005, sau đó thêm calculated columns GrossVND và NetVND.
2. Tại Report, tính **số giao dịch PAID**, **Gross PAID**, **Discount PAID**, **Net PAID**, và **Net PAID theo WEB/APP** trước khi thêm dòng mới.
3. Thêm TX006–TX007 **ngay bên trong Table**. Xác nhận Table có bảy dòng, hai cột công thức chạy đúng.
4. Kiểm tra Report có tự cập nhật. Nếu chưa, xác định lỗi thuộc **vùng Table**, **công thức**, **kiểu dữ liệu** hay **calculation mode**.
5. Tạo PivotTable có nguồn **tblTransactions**; Status lọc PAID, Channel ở Rows và NetVND ở Values. Refresh để xem kết quả mới.
6. Đặt filter Channel = WEB trên Table. So **SUBTOTAL(109,tblTransactions[NetVND])** với **SUMIFS theo WEB + PAID**. Vì sao nếu chưa lọc Status thì hai số có thể khác?
7. Tạo trường hợp lỗi có kiểm soát bằng cách nhập thử **TxnID trùng** vào một bản sao workbook hoặc dòng thực hành; xem cảnh báo TxnIDCheck, sau đó **khôi phục dữ liệu đúng** trước khi đối soát.
8. Lập checklist phát hành gồm số dòng, số PAID, tổng tiền, số trùng, nguồn Pivot và thời điểm refresh.

### 12.2. Câu hỏi suy luận

**Câu 1.** Tại sao công thức **SUM(tblTransactions[NetVND])** dù tự mở rộng vẫn không phải KPI Paid Net Amount của bài?

**Câu 2.** Hai giao dịch thêm mới làm Net PAID tăng bao nhiêu, gồm những phần nào? Sau khi thêm, WEB và APP đóng góp bao nhiêu?

**Câu 3.** Nếu công thức Report cho ra 1.635.000 nhưng PivotTable vẫn 1.175.000, bước nào nên thử đầu tiên? Lỗi này có chứng minh Table chưa mở rộng không?

**Câu 4.** Nếu một nguồn CSV có thêm dòng TX008, chỉ việc chép CSV vào một folder có khiến Table tải qua Power Query và dashboard tự tăng ngay không? Vì sao?

**Câu 5.** Một người đưa Target của tháng 11 thành một dòng giao dịch trong tblTransactions để tiện SUM. Rủi ro là gì và nên tổ chức ở đâu?

**Câu 6.** Nếu Status bị nhập thành “PAID ” thay vì “PAID”, lỗi có thể biểu hiện thế nào? Nêu cách phòng ngừa.

**Câu 7.** Khi cần báo cáo doanh thu theo **ngày thanh toán** nhưng cột TxnDate của nguồn chỉ là **ngày tạo giao dịch**, có được đổi tên nó thành PaidDate rồi tính KPI không?

### Gợi ý tự đối chiếu

1. **SUM toàn Table** bao gồm dòng **CANCELLED TX003 = 150.000 VND**. Sau khi mở rộng, SUM NetVND = **1.785.000**, còn SUMIFS(Status="PAID") = **1.635.000 VND**. Vùng dữ liệu đúng không đồng nghĩa định nghĩa KPI đúng.
2. TX006 thêm **340.000 VND**, TX007 thêm **120.000 VND**, tổng tăng **460.000 VND**. Net PAID sau thêm **1.635.000 VND**: WEB **770.000**, APP **865.000**.
3. Kiểm Pivot có **nguồn tblTransactions** và thử **Refresh**. Table có thể đã mở rộng đúng nhưng Pivot cache còn cũ; không được kết luận chỉ từ số Pivot.
4. **Không.** Phải refresh nguồn/query, xác nhận nguồn CSV được chọn đúng, Table kết quả đã cập nhật và dashboard/extract được refresh hoặc tính lại theo cấu hình.
5. Target có **grain và ý nghĩa khác giao dịch**. Đưa vào bảng giao dịch dễ bị đếm như tiền đã thanh toán; nên tạo bảng mục tiêu riêng ở grain tháng/kênh phù hợp, rồi so actual–target trong Report/semantic model.
6. SUMIFS với tiêu chí PAID có thể **bỏ qua** trạng thái có khoảng trắng. Dùng danh mục nhập, kiểm dữ liệu nguồn, chuẩn hóa có kiểm soát và rà danh sách giá trị Status.
7. **Không.** Ngày tạo và ngày thanh toán là hai khái niệm khác nhau; phải có thời điểm thanh toán được nguồn xác nhận hoặc đổi định nghĩa KPI qua chủ nghiệp vụ. Chỉ đổi tên cột không tạo được dữ liệu đúng.

### 12.3. Bộ kết quả chuẩn để kiểm tra workbook

| Kiểm tra | Giá trị kỳ vọng |
|---|---:|
| Số dòng **tblTransactions** sau thêm | **7** |
| PAID | **6** |
| CANCELLED | **1** |
| Gross PAID | **1.720.000 VND** |
| Discount PAID | **85.000 VND** |
| Paid Net Amount | **1.635.000 VND** |
| Net PAID WEB | **770.000 VND** |
| Net PAID APP | **865.000 VND** |
| Chênh lệch Gross − Discount − PaidNet | **0 VND** |
| Số mã giao dịch trùng | **0** |

Bộ kết quả là **oracle thực hành** cho các dòng TX001–TX007. Nếu báo cáo lệch, kiểm lại những bước có thể gây lỗi trước khi sửa các số kỳ vọng.

## 13. Các sai lầm phổ biến khi dùng Excel Table cho BI

| Sai lầm | Hậu quả | Cách phòng tránh |
|---|---|---|
| Dùng A2:I6 cố định trong công thức hoặc chart | Bỏ sót giao dịch thêm cuối bảng | Dùng tên Table/structured refs và kiểm nguồn biểu đồ |
| Có Table nhưng thêm dữ liệu sau một hàng trống | Table không chứa dòng mới | Thêm ngay trong/tiếp giáp Table, kiểm Resize Table |
| Calculated column chứa nhiều công thức khác nhau | Dòng mới không tính đúng | Chuẩn hóa cột công thức, kiểm kết quả sau paste |
| Cộng toàn NetVND khi KPI chỉ lấy PAID | Bao gồm giao dịch hủy | SUMIFS/COUNTIFS theo định nghĩa nghiệp vụ |
| Coi FILTER đang nhìn thấy là filter SUMIFS | Số Report không đổi dù lọc Table | Hiểu khác biệt SUMIFS và SUBTOTAL |
| Dùng SUMIFS cho ngày đang lưu dưới dạng text | Lọc kỳ thiếu/sai | Chuẩn hóa ngày thực sự và locale |
| Chỉ đếm dòng mà không kiểm TxnID | Trùng giao dịch, nhân tổng tiền | Kiểm khóa duy nhất trước khi công bố |
| Thêm dòng nhưng quên Pivot refresh | Pivot hiển thị bản cũ | Đặt nguồn là Table và refresh có kiểm chứng |
| Chỉnh tay dòng Table đầu ra Power Query | Có thể mất sửa khi refresh | Sửa nguồn/quy trình biến đổi có quản trị |
| Đưa Target hoặc ghi chú vào Table nguồn giao dịch | Trộn grain và ý nghĩa chỉ số | Sheet/bảng riêng theo loại dữ liệu |
| Dùng Total Row như một giao dịch | Nhân hoặc lệch tổng | Hiểu ranh giới data rows và Total Row |
| Chia sẻ workbook không ghi kỳ/refresh | Người dùng tưởng số đang mới | Ghi trạng thái nguồn, kỳ và thời điểm xác minh |
| Chỉ dùng bảng Excel để khẳng định BI đã cập nhật | Dashboard bên ngoài có thể vẫn cache cũ | Đối soát tới semantic/extract/report cuối cùng |

## 14. Checklist trước khi sử dụng Table làm nguồn báo cáo

- [ ] **Grain** của Table đã được xác định: một dòng là một sự kiện giao dịch nào?
- [ ] **TxnID**, **TxnDate**, **Status**, **Channel** và các trường tiền có quy tắc rõ.
- [ ] Vùng nguồn đã được chuyển thành **Excel Table** với tiêu đề cột thật, tên **tblTransactions**.
- [ ] Không có ô gộp, hàng trắng xen giữa dữ liệu, dòng ghi chú hoặc target trong Table giao dịch.
- [ ] **GrossVND, NetVND** là calculated columns nhất quán và chạy ở dòng vừa thêm.
- [ ] Sau khi thêm dữ liệu, số dòng Table tăng từ **5 lên 7**; TX006/TX007 nằm **bên trong Table**.
- [ ] Công thức Report dùng **structured references**, không phụ thuộc vùng A2:I6 cũ.
- [ ] KPI **PAID** loại trừ dòng **CANCELLED** và dùng kỳ/ngày được định nghĩa rõ.
- [ ] Ngày là kiểu Date thật, tiền là số và mã trạng thái/kênh được chuẩn hóa.
- [ ] Không trùng TxnID; không có giảm giá hoặc số lượng không hợp lệ theo bộ mẫu.
- [ ] Paid Net **1.635.000 VND**, WEB **770.000**, APP **865.000**, chênh đối soát **0**.
- [ ] PivotTable/PivotChart và các nguồn Power Query/BI đã **refresh nếu cần**, không chỉ dựa vào Table tự lớn lên.
- [ ] Số trên chart/Report được đối chiếu với Table sau cùng một bộ lọc/kỳ.
- [ ] Workbook ghi rõ **ngày dữ liệu, lần cập nhật, trạng thái nguồn và giới hạn KPI**.
- [ ] Người chịu trách nhiệm nhập nguồn, kiểm thử, cập nhật và phát hành đã được xác định.

**Ghi nhớ:** **Excel Table giúp vùng nguồn tăng theo giao dịch mới; structured references giúp công thức đi theo vùng đó; calculated columns giúp dữ liệu tính được nhất quán.** Để biến Table thành nguồn BI đáng tin, vẫn phải **kiểm khóa, kiểu dữ liệu, trạng thái nghiệp vụ, đối soát số tiền và refresh các lớp tiêu thụ**. Tự mở rộng vùng không thay thế việc xác nhận rằng **báo cáo cuối cùng có đủ và đúng dữ liệu**.
