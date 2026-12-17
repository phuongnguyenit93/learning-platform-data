# Kiểm tra lại kết nối sau khi nguồn đổi cấu trúc hoặc phạm vi chia sẻ

Một báo cáo Google Sheets có thể vẫn mở bình thường sau khi bảng nguồn được đổi tên cột, chèn thêm trường hoặc thay quyền chia sẻ, nhưng dữ liệu nhập vào có thể đã thiếu cột, sai nhóm hoặc ngừng cập nhật. Một công thức QUERY vẫn trả về bảng đẹp không chứng minh kết nối còn đúng: nếu vị trí cột đã đổi, công thức có thể đang đọc nhầm trường; nếu quyền chia sẻ đích được mở rộng, những người mới có thể nhìn thấy dữ liệu đã nhập từ một nguồn vốn được giới hạn.

Trong module **BUSINESS_INTELLIGENCE**, bảng tính và dashboard cần hỗ trợ quyết định bằng chỉ số chuẩn hóa, dữ liệu có thể truy vết và quy trình cập nhật rõ ràng. Bài thuộc chương **Kết nối và cộng tác Sheets**; trọng tâm là kiểm tra lại kết nối khi **nguồn thay đổi cấu trúc** hoặc **phạm vi chia sẻ thay đổi**. Người học sẽ dùng IMPORTRANGE để nối hai Google Sheets, ARRAYFORMULA và QUERY để xử lý dữ liệu, sau đó xác minh số dòng, khóa, tổng tiền, quyền truy cập và thời điểm cập nhật.

Bộ giao dịch và tên tệp dưới đây là **giả định dành cho thực hành**. Giá trị tiền tính bằng VND; không đại diện dữ liệu của một tổ chức cụ thể.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt kết nối dữ liệu, công thức phụ thuộc, quyền truy cập nguồn và quyền chia sẻ tệp đích.
2. Thiết lập IMPORTRANGE, cấp quyền kết nối ban đầu và kiểm tra dữ liệu nhập vào.
3. Xác định các thay đổi schema có thể làm hỏng hoặc âm thầm đổi nghĩa công thức QUERY.
4. Kiểm tra số dòng, khóa TxnID, trạng thái PAID, số tiền và tổng theo tháng/kênh sau mỗi thay đổi.
5. Đánh giá tác động khi thay đổi quyền nguồn, quyền tệp đích, liên kết chia sẻ hoặc nhóm người dùng.
6. Hiểu vì sao dữ liệu đã nhập vào tệp đích vẫn có thể được người có quyền xem đích đọc, dù họ không có quyền trực tiếp với nguồn.
7. Thiết kế nguồn xuất dữ liệu ổn định, phân quyền tối thiểu, nhật ký thay đổi và quy trình kiểm thử hồi quy.
8. Phân biệt IMPORTRANGE với các loại kết nối khác như Connected Sheets cho BigQuery.

## 1. Kết nối dữ liệu có nhiều lớp

### 1.1. Hai tệp và một đường truyền

Bài thực hành dùng hai Google Sheets:

| Tệp | Vai trò | Sheet |
|---|---|---|
| **SalesSource** | Nguồn giao dịch do nhóm vận hành quản lý | Orders |
| **BI_Report** | Tệp đích để làm sạch, tổng hợp và chia sẻ báo cáo | Raw_Orders, Summary, Checks |

IMPORTRANGE lấy dữ liệu từ một vùng của spreadsheet nguồn sang spreadsheet đích. Sau khi kết nối được cấp quyền, dữ liệu nhập vào có thể được sử dụng bởi các công thức khác như QUERY, FILTER, SUMIFS và ARRAYFORMULA.

~~~mermaid
flowchart LR
    A["SalesSource<br/>Orders"] -->|"IMPORTRANGE"| B["BI_Report<br/>Raw_Orders"]
    B --> C["ARRAYFORMULA<br/>MonthKey"]
    C --> D["QUERY / SUMIFS"]
    D --> E["Summary và Checks"]
    E --> F["Người xem báo cáo"]
~~~

### 1.2. Bốn lớp cần kiểm

| Lớp | Câu hỏi cần kiểm | Ví dụ |
|---|---|---|
| **Định danh nguồn** | Công thức đang đọc đúng spreadsheet và sheet nào? | Spreadsheet ID, tab Orders |
| **Hợp đồng schema** | Các cột, thứ tự, kiểu dữ liệu và header còn đúng không? | TxnID ở A, Status ở E, AmountVND ở F |
| **Ủy quyền kết nối** | Người thiết lập có thể đọc nguồn và kết nối đã được cho phép chưa? | IMPORTRANGE lần đầu cần Allow access |
| **Quyền tệp đích** | Ai được xem/sửa dữ liệu sau khi đã nhập vào BI_Report? | Viewer, Commenter, Editor, nhóm và link |

Một lỗi ở bất kỳ lớp nào cũng có thể làm báo cáo sai. Ví dụ, quyền truy cập vẫn hợp lệ nhưng nguồn đã chèn một cột giữa Status và AmountVND; QUERY có thể tiếp tục chạy với các vị trí cột cũ và trả kết quả không còn đúng nghĩa.

### 1.3. Kết nối hoạt động không đồng nghĩa số liệu đúng

Có ít nhất bốn trạng thái cần phân biệt:

- **Kết nối truy cập được:** công thức không báo lỗi quyền.
- **Kết nối đọc đúng phạm vi:** đủ dòng và cột mong muốn.
- **Kết nối giữ đúng ngữ nghĩa:** cột Status, AmountVND, TxnDate vẫn là các trường dự kiến.
- **Kết nối đủ mới:** dữ liệu đã cập nhật đến mốc nguồn được xác nhận.

Không đánh dấu kết nối là PASS chỉ vì ô IMPORTRANGE không còn lỗi. Cần kiểm cả cấu trúc, số lượng, khóa, tổng và độ mới.

## 2. Bộ dữ liệu thực hành và hợp đồng nguồn

### 2.1. Cấu trúc ban đầu của Orders

Trong SalesSource, sheet **Orders** có một hàng tiêu đề và tám giao dịch:

| Cột | Trường | Kiểu mong đợi | Ý nghĩa |
|---|---|---|---|
| A | TxnID | Text | Mã giao dịch duy nhất |
| B | TxnDate | Date | Ngày giao dịch |
| C | CustomerID | Text | Mã khách hàng |
| D | Channel | Text | WEB hoặc APP |
| E | Status | Text | PAID hoặc CANCELLED |
| F | AmountVND | Number | Giá trị giao dịch, VND |

**Grain:** một dòng cho một TxnID. Trong bộ mẫu, TxnID phải không rỗng và không trùng. Mỗi dòng có một Channel và một Status. AmountVND là số; không gắn chữ VND vào giá trị ô.

### 2.2. Tám giao dịch ban đầu

| TxnID | TxnDate | CustomerID | Channel | Status | AmountVND |
|---|---|---|---|---|---:|
| **O001** | 02/11/2026 | C001 | WEB | PAID | **1.200.000** |
| **O002** | 03/11/2026 | C002 | APP | PAID | **800.000** |
| **O003** | 04/11/2026 | C001 | WEB | PAID | **600.000** |
| **O004** | 05/11/2026 | C003 | APP | CANCELLED | **500.000** |
| **O005** | 07/11/2026 | C004 | WEB | PAID | **1.400.000** |
| **O006** | 09/11/2026 | C002 | APP | PAID | **900.000** |
| **O007** | 01/12/2026 | C003 | WEB | PAID | **1.100.000** |
| **O008** | 03/12/2026 | C005 | APP | PAID | **700.000** |

Bộ mẫu có **8 dòng**, **7 PAID** và **1 CANCELLED**. Giao dịch O004 có AmountVND nhưng không được tính vào chỉ số Paid Amount.

### 2.3. Tổng đối soát độc lập

| Chỉ tiêu | Kết quả |
|---|---:|
| Tổng số dòng nguồn | **8** |
| TxnID khác nhau | **8** |
| PAID rows | **7** |
| CANCELLED rows | **1** |
| CustomerID khác nhau trong các dòng PAID | **5** |
| Paid Amount toàn kỳ | **6.700.000 VND** |
| Tổng mọi trạng thái | **7.200.000 VND** |

Tổng theo tháng:

| MonthKey | Paid rows | Paid Amount |
|---|---:|---:|
| **2026-11** | **5** | **4.900.000 VND** |
| **2026-12** | **2** | **1.800.000 VND** |
| **Tổng** | **7** | **6.700.000 VND** |

Tổng theo kênh:

| Channel | Paid rows | Paid Amount |
|---|---:|---:|
| **WEB** | **4** | **4.300.000 VND** |
| **APP** | **3** | **2.400.000 VND** |
| **Tổng** | **7** | **6.700.000 VND** |

Các số này là mốc kiểm tra. Nếu dữ liệu nhập hoặc QUERY khác kết quả, phải tìm nguyên nhân trước khi chia sẻ báo cáo.

### 2.4. Hợp đồng schema

Ghi rõ một hợp đồng dữ liệu đơn giản cho tab Orders:

- Tên tab: **Orders**.
- Header nằm ở **hàng 1**.
- Vùng dữ liệu bắt đầu ở **A2**.
- Cột A:F theo đúng thứ tự trong bảng 2.1.
- TxnID là Text, duy nhất và không rỗng.
- TxnDate là Date thật.
- AmountVND là Number.
- Status chỉ nhận PAID/CANCELLED theo danh mục đã thống nhất.
- Dòng mới được thêm bên dưới header, không chèn hàng tiêu đề hoặc dòng tổng vào giữa dữ liệu.

Hợp đồng này giúp nhóm nguồn và nhóm báo cáo biết thay đổi nào cần thông báo. Không dùng vị trí cột hoặc tên tab như chi tiết có thể tự ý đổi mà không kiểm tra downstream.

## 3. Thiết lập IMPORTRANGE lần đầu

### 3.1. Chuẩn bị tệp đích

Trong BI_Report, tạo các sheet:

- **Raw_Orders:** chỉ nhận dữ liệu từ nguồn.
- **Summary:** bảng tổng hợp theo tháng/kênh.
- **Checks:** số dòng, khóa, trạng thái, tổng và thời điểm kiểm tra.

Không nhập thủ công vào vùng kết quả mà IMPORTRANGE sẽ mở rộng. Đặt các ghi chú vận hành ở một sheet riêng hoặc vùng không giao với kết quả nhập.

### 3.2. Công thức kết nối

Tại **Raw_Orders!A1**, nhập công thức sau và thay placeholder bằng ID hoặc URL thật của SalesSource:

~~~excel
=IMPORTRANGE("SOURCE_SPREADSHEET_ID","Orders!A1:F")
~~~

Có thể dùng URL đầy đủ của spreadsheet thay cho ID. Chuỗi phạm vi thứ hai là **Orders!A1:F**: tab Orders, từ hàng tiêu đề đến các cột A:F, gồm các dòng được thêm về sau.

Ở lần kết nối đầu tiên, Google Sheets có thể hiển thị **#REF!** kèm yêu cầu kết nối hai spreadsheet. Người thiết lập cần chọn **Allow access** bằng tài khoản có quyền đọc SalesSource. Nếu tổ chức chặn chia sẻ hoặc kết nối giữa các miền, cần xử lý theo chính sách quản trị thay vì tìm cách vượt giới hạn.

### 3.3. Xác minh sau Allow access

Sau khi cấp quyền, Raw_Orders phải hiển thị:

- Hàng 1 có đủ sáu header TxnID, TxnDate, CustomerID, Channel, Status, AmountVND.
- Tám dòng O001–O008.
- Không mất dòng đầu hoặc dòng cuối.
- AmountVND là số, không phải chuỗi.
- TxnDate có thể được nhận diện là ngày.
- O004 vẫn hiện CANCELLED, không bị xóa khỏi vùng raw.

Không sửa trực tiếp dữ liệu trong vùng IMPORTRANGE. Nếu cần chuẩn hóa, thực hiện trên sheet khác hoặc tạo cột dẫn xuất ngoài vùng nhập.

### 3.4. Xác nhận vùng nguồn có mở rộng đúng

Với công thức Orders!A1:F, các dòng được thêm bên dưới bảng nguồn sẽ nằm trong phạm vi tham chiếu mở. Nếu dùng vùng hữu hạn như Orders!A1:F9, các dòng mới ở hàng 10 trở đi sẽ không tự xuất hiện.

Chọn phạm vi theo khối lượng và thiết kế thực tế:

- Vùng mở như A1:F tiện cho dữ liệu tăng dòng nhưng có thể xử lý nhiều ô trống.
- Vùng hữu hạn nhẹ hơn nhưng phải được mở rộng khi nguồn tăng.
- Với nguồn lớn, nên dùng bảng xuất dữ liệu ổn định hoặc công cụ kết nối phù hợp, không để một công thức nhập cả triệu dòng nếu báo cáo chỉ cần một phần.

## 4. Tạo cột và bảng tổng hợp trong file đích

### 4.1. Tạo MonthKey bằng ARRAYFORMULA

Tại **Raw_Orders!G1**, đặt header MonthKey. Tại **G2**, nhập:

~~~excel
=ARRAYFORMULA(IF(B2:B="","",TEXT(B2:B,"yyyy-mm")))
~~~

Cột G nằm ngoài vùng IMPORTRANGE A:F nên không bị công thức nhập nguồn ghi đè. Vùng G2:G phải được để trống để mảng mở rộng.

Kết quả:

- O001–O006 có MonthKey **2026-11**.
- O007–O008 có MonthKey **2026-12**.

Nếu nguồn thêm giao dịch có ngày hợp lệ, MonthKey được tạo khi dữ liệu đã xuất hiện trong Raw_Orders.

### 4.2. QUERY tổng hợp theo tháng và kênh

Tại **Summary!A1**, nhập:

~~~excel
=QUERY(
    Raw_Orders!A1:G,
    "select G, D, count(A), sum(F)
     where E = 'PAID'
     group by G, D
     order by G, D
     label G 'MonthKey',
           D 'Channel',
           count(A) 'PaidRows',
           sum(F) 'PaidAmountVND'",
    1
)
~~~

Công thức giả định schema ban đầu:

- G = MonthKey.
- D = Channel.
- E = Status.
- F = AmountVND.
- A = TxnID.

Kết quả:

| MonthKey | Channel | PaidRows | PaidAmountVND |
|---|---|---:|---:|
| **2026-11** | APP | **2** | **1.700.000** |
| **2026-11** | WEB | **3** | **3.200.000** |
| **2026-12** | APP | **1** | **700.000** |
| **2026-12** | WEB | **1** | **1.100.000** |

Tổng PaidRows = **7**; tổng PaidAmountVND = **6.700.000 VND**.

### 4.3. Các kiểm tra cơ bản trên file đích

Trên Checks, dùng các công thức:

**Số dòng có TxnID:**

~~~excel
=COUNTA(Raw_Orders!A2:A)
~~~

Kết quả: **8**.

**Số TxnID duy nhất:**

~~~excel
=COUNTUNIQUE(FILTER(Raw_Orders!A2:A,Raw_Orders!A2:A<>""))
~~~

Kết quả: **8**.

**Số dòng PAID:**

~~~excel
=COUNTIF(Raw_Orders!E2:E,"PAID")
~~~

Kết quả: **7**.

**Số dòng CANCELLED:**

~~~excel
=COUNTIF(Raw_Orders!E2:E,"CANCELLED")
~~~

Kết quả: **1**.

**Tổng tiền PAID:**

~~~excel
=SUMIFS(Raw_Orders!F2:F,Raw_Orders!E2:E,"PAID")
~~~

Kết quả: **6.700.000 VND**.

**Số CustomerID duy nhất của PAID:**

~~~excel
=COUNTUNIQUE(FILTER(Raw_Orders!C2:C,Raw_Orders!E2:E="PAID",Raw_Orders!C2:C<>""))
~~~

Kết quả: **5**.

Đây là các phép kiểm độc lập với cách nhóm của QUERY. Nếu QUERY đúng tổng nhưng số dòng sai, hoặc số dòng đúng nhưng tổng sai, cần kiểm chi tiết từng nhóm và kiểu dữ liệu.

## 5. Thay đổi cấu trúc nguồn: điều gì có thể hỏng?

### 5.1. Chèn một cột vào giữa schema

Giả sử nhóm nguồn thêm **Region** vào sau Channel. Schema mới:

| Cột mới | Trường |
|---|---|
| A | TxnID |
| B | TxnDate |
| C | CustomerID |
| D | Channel |
| E | Region |
| F | Status |
| G | AmountVND |

Công thức IMPORTRANGE vẫn đang lấy **Orders!A1:F**. Do đó file đích chỉ nhận đến cột F của schema mới; cột AmountVND ở G không được nhập. Các cột mà QUERY từng hiểu là Status và AmountVND cũng đã đổi vị trí:

- E giờ là Region, không còn là Status.
- F giờ là Status, không còn là AmountVND.
- AmountVND mới nằm ở G.

QUERY cũ có thể trả bảng rỗng hoặc tổng không đúng vì đang lọc Region = PAID và cộng cột Status. Đây là **schema drift**: kết nối vẫn đọc được một vùng hợp lệ, nhưng ý nghĩa của cột đã thay đổi.

### 5.2. Sửa kết nối và QUERY theo schema mới

Cập nhật IMPORTRANGE tại Raw_Orders!A1 để nhập A:G:

~~~excel
=IMPORTRANGE("SOURCE_SPREADSHEET_ID","Orders!A1:G")
~~~

Chuyển MonthKey sang cột H:

~~~excel
=ARRAYFORMULA(IF(B2:B="","",TEXT(B2:B,"yyyy-mm")))
~~~

Cập nhật QUERY:

~~~excel
=QUERY(
    Raw_Orders!A1:H,
    "select H, D, count(A), sum(G)
     where F = 'PAID'
     group by H, D
     order by H, D",
    1
)
~~~

Nếu cần tổng hợp theo Region, thêm E vào SELECT và GROUP BY:

~~~excel
=QUERY(
    Raw_Orders!A1:H,
    "select H, E, D, count(A), sum(G)
     where F = 'PAID'
     group by H, E, D
     order by H, E, D",
    1
)
~~~

Không chỉ thay vùng import rồi coi là xong. Phải cập nhật mọi công thức phụ thuộc cột, các phép kiểm, biểu đồ, data validation, named range và tài liệu schema. Sau đó chạy lại toàn bộ số kiểm soát.

### 5.3. Các thay đổi cấu trúc thường gặp

| Thay đổi ở nguồn | Tác động có thể có | Việc cần kiểm |
|---|---|---|
| **Chèn cột giữa các trường** | QUERY theo vị trí đọc nhầm cột | So header và cập nhật chỉ số cột |
| **Đổi thứ tự cột** | Status/Amount/Date bị hoán đổi | So schema thực tế với hợp đồng |
| **Đổi tên header** | Công thức theo vị trí có thể vẫn chạy nhưng nhãn/tài liệu sai; công thức tìm header có thể lỗi | Kiểm tên trường và mapping |
| **Đổi tên tab Orders** | Chuỗi phạm vi Orders!A1:F không còn hợp lệ | Sửa range string theo tab mới |
| **Di chuyển sang spreadsheet khác** | Spreadsheet ID/URL cũ không trỏ tới nguồn mới | Cập nhật ID và cấp quyền kết nối mới |
| **Chèn hàng tiêu đề phía trên** | Header argument và vùng import bị lệch | Xác định lại hàng header và range |
| **Thêm dữ liệu ngoài vùng hữu hạn** | Dòng mới không được nhập | Mở rộng range hoặc dùng vùng mở |
| **Đổi Date thành Text** | TEXT, lọc ngày hoặc QUERY xử lý sai | Chuẩn hóa kiểu ngày |
| **Đổi Number thành Text** | SUM có thể bỏ qua giá trị hoặc trả kết quả sai | Chuẩn hóa AmountVND thành số |
| **Đổi PAID thành Paid hoặc thêm khoảng trắng** | Điều kiện where không còn khớp | Chuẩn hóa danh mục trạng thái |
| **Thêm trường mới ở cuối** | Có thể không ảnh hưởng trường cũ nếu range vẫn đúng, nhưng trường mới chưa được nhập | Cập nhật range nếu báo cáo cần trường đó |

### 5.4. Đổi tên tab và tên có dấu cách

Nếu tab Orders đổi thành **Sales Orders**, range string cần cập nhật theo tên tab mới:

~~~excel
=IMPORTRANGE("SOURCE_SPREADSHEET_ID","'Sales Orders'!A1:F")
~~~

Dấu nháy đơn quanh tên tab có dấu cách là một phần của cú pháp range. Nếu tab bị đổi tên mà công thức vẫn dùng Orders!A1:F, kết nối có thể báo không tìm thấy sheet hoặc range.

### 5.5. Đổi header nhưng giữ vị trí cột

Nếu nguồn đổi header **AmountVND** thành **NetAmountVND** nhưng vẫn ở cột F, QUERY dùng sum(F) có thể vẫn chạy. Tuy nhiên ngữ nghĩa chỉ số đã đổi: có thể AmountVND là tiền trước chiết khấu, còn NetAmountVND là tiền sau chiết khấu.

Một công thức chạy không chứng minh measure vẫn đúng. Hãy kiểm định nghĩa trường, đơn vị, cách tính và chủ sở hữu KPI. Đổi tên header có thể là thay đổi nghiệp vụ, không chỉ là chỉnh giao diện.

## 6. Giữ schema ổn định để giảm lỗi kết nối

### 6.1. Tạo tab xuất dữ liệu dành riêng cho người tiêu thụ

Một cách tổ chức tốt là không để người dùng BI đọc trực tiếp tab tác nghiệp thường xuyên thay đổi. Trong SalesSource, tạo tab **BI_Export_Orders** với hợp đồng cột cố định:

| Vị trí | Trường xuất | Quy tắc |
|---|---|---|
| A | TxnID | Text, unique |
| B | TxnDate | Date |
| C | CustomerID | Text |
| D | Channel | Danh mục chuẩn |
| E | Status | PAID/CANCELLED |
| F | AmountVND | Number, VND |

Nhóm vận hành có thể bổ sung trường nội bộ hoặc thay đổi bố cục tab Orders, trong khi BI_Export_Orders giữ giao diện ổn định. Nếu phải thay đổi hợp đồng, phát hành schema version mới và báo nhóm tiêu thụ trước khi chuyển.

Không sao chép các trường nhạy cảm vào tab export nếu người nhận BI không cần chúng. Đây cũng là cách giảm dữ liệu được chia sẻ.

### 6.2. Version và change log

Trong tab Control của nguồn hoặc tài liệu vận hành, ghi:

- **SchemaVersion:** ví dụ v1.
- **SourceTab:** BI_Export_Orders.
- **Columns:** danh sách và thứ tự trường.
- **DataOwner:** người chịu trách nhiệm nguồn.
- **LastUpdatedAt:** mốc cập nhật dữ liệu.
- **ChangeDate:** ngày thay đổi schema.
- **ChangeSummary:** trường thêm/đổi/xóa.
- **ConsumerContact:** người nhận thông báo thay đổi.

Nếu thêm Region, có thể phát hành v2 với Region ở cuối bảng để không làm dịch chuyển các cột cũ, hoặc tạo một tab export v2 riêng. Không thay đổi âm thầm thứ tự cột đang được nhiều workbook sử dụng.

### 6.3. Kiểm tra bằng header thay vì chỉ tin vị trí

Trên Checks, hiển thị các header nhập được:

~~~excel
=Raw_Orders!A1:F1
~~~

So sánh với schema mong đợi:

- A1 = TxnID.
- B1 = TxnDate.
- C1 = CustomerID.
- D1 = Channel.
- E1 = Status.
- F1 = AmountVND.

Có thể tạo một trạng thái đơn giản cho từng header, hoặc so sánh cả hàng với một hàng chuẩn trên sheet Control. Khi một header không khớp, hiển thị **SCHEMA MISMATCH** và dừng công bố thay vì để QUERY chạy tiếp với cột sai.

Header check vẫn chưa đủ: cùng tên cột có thể đổi đơn vị hoặc ngữ nghĩa. Phải kiểm cả kiểu dữ liệu, đơn vị và định nghĩa nghiệp vụ.

## 7. Thay đổi quyền chia sẻ ở nguồn và đích

### 7.1. Quyền nguồn và quyền đích là hai phạm vi khác nhau

SalesSource chứa dữ liệu gốc; BI_Report chứa dữ liệu đã nhập. Hai tệp có danh sách người dùng và quyền riêng:

| Thay đổi | Điều có thể ảnh hưởng | Kiểm tra cần làm |
|---|---|---|
| Thu hồi quyền đọc SalesSource của người thiết lập kết nối | IMPORTRANGE có thể không còn đọc/refresh được theo quyền và ủy quyền hiện hành | Thử refresh bằng tài khoản chịu trách nhiệm, kiểm lỗi và mốc dữ liệu |
| Chia sẻ SalesSource cho thêm người | Nhiều người có thể mở nguồn trực tiếp | Rà người nhận, quyền và dữ liệu trong nguồn |
| Chia sẻ BI_Report cho thêm người xem | Người mới có thể xem dữ liệu đã nhập trong BI_Report | Kiểm dữ liệu nhạy cảm trong vùng import, sheet ẩn và bản tổng hợp |
| Cấp Editor cho người mới trên BI_Report | Editor có thể sửa công thức đích; khi kết nối đã được cho phép, editor có thể dùng IMPORTRANGE để lấy các phần khác của nguồn theo quyền kết nối | Chỉ cấp Editor cho người thực sự cần; kiểm phạm vi nguồn |
| Thu hồi link BI_Report | Chặn truy cập qua link đó theo cấu hình | Kiểm quyền trực tiếp, nhóm và link khác; dữ liệu đã tải vẫn có thể tồn tại |
| Thay đổi quyền của nhóm hoặc thư mục cha | Quyền kế thừa có thể thay đổi quyền hiệu lực của cả hai tệp | Kiểm Manage Access và quyền thực tế |

Đừng coi quyền của hai tệp là một. Người xem BI_Report không nhất thiết có quyền mở SalesSource trực tiếp, nhưng vẫn có thể nhìn thấy các ô dữ liệu đã được nhập vào BI_Report.

### 7.2. Hiểu đúng quyền IMPORTRANGE

Khi kết nối hai spreadsheet lần đầu, người thiết lập cần có quyền phù hợp với nguồn và chọn **Allow access**. Sau khi kết nối được cấp, **người có quyền Editor trên spreadsheet đích có thể sử dụng IMPORTRANGE để lấy dữ liệu từ các phần khác của spreadsheet nguồn** theo quyền kết nối đã được thiết lập.

Hệ quả thực tế:

- Không chia sẻ BI_Report cho nhóm rộng nếu nguồn chứa các trường mà nhóm đó không được phép xem.
- Không nghĩ rằng chỉ nhập A:F có nghĩa Editor của BI_Report chỉ có thể truy cập A:F ở nguồn.
- Không dùng Hide Sheet, Protected Range hoặc ẩn cột làm biện pháp giữ bí mật dữ liệu nguồn.
- Nếu chỉ được phép cung cấp một tập cột/dòng, hãy tạo **spreadsheet export riêng chỉ chứa dữ liệu đã được phép chia sẻ**, rồi kết nối tới tệp export đó.

Đây là điểm quan trọng nhất khi phạm vi chia sẻ thay đổi: **quyền Editor ở đích có thể mở rộng khả năng dùng kết nối**, còn mọi người có quyền xem đích đều có thể đọc kết quả đã được nhập vào đích.

### 7.3. Dữ liệu đã nhập không tự biến mất khi thu hồi quyền

Nếu quyền truy cập nguồn thay đổi, công thức nhập có thể ngừng cập nhật hoặc báo lỗi. Tuy nhiên, không được giả định rằng mọi giá trị đã nhập trước đó sẽ bị xóa khỏi file đích, bản sao, tệp tải xuống hoặc báo cáo xuất ra.

Khi cần ngừng chia sẻ dữ liệu:

1. Kiểm tra và thu hồi quyền ở **BI_Report**.
2. Kiểm tra link chia sẻ, nhóm và quyền kế thừa.
3. Xử lý hoặc xóa vùng dữ liệu đã nhập theo chính sách lưu trữ.
4. Kiểm bản sao, bản tải xuống và các dashboard đã lấy dữ liệu.
5. Xác minh quyền nguồn và ủy quyền kết nối theo quy trình của chủ nguồn.
6. Ghi nhận thời điểm thu hồi và người xác nhận.

Thu hồi quyền nguồn không thay thế việc xử lý dữ liệu đã được sao chép sang nơi khác.

### 7.4. Người xem và người chỉnh sửa

Google Sheets thường có các vai trò:

- **Viewer:** xem nội dung theo quyền được cấp.
- **Commenter:** xem và thêm nhận xét.
- **Editor:** chỉnh sửa nội dung không bị giới hạn và có thể thay đổi công thức được phép sửa.

Các vùng được **Protected sheets and ranges** có thể hạn chế ai được sửa ô hoặc vùng cụ thể. Đây là kiểm soát chỉnh sửa; người xem vẫn thấy nội dung trong vùng được chia sẻ. Không dùng bảo vệ vùng để che dữ liệu.

Nếu có yêu cầu hạn chế download, print hoặc copy, kiểm các tùy chọn và chính sách Workspace thực tế. Các biện pháp này không thể ngăn mọi hình thức chụp màn hình hoặc ghi lại nội dung; giảm dữ liệu nhạy cảm trong file vẫn là kiểm soát quan trọng.

## 8. Cộng tác an toàn với Protected ranges và chủ sở hữu

### 8.1. Phân vai nguồn và đích

| Vai trò | Trách nhiệm | Quyền gợi ý |
|---|---|---|
| **Source Owner** | Quản lý Orders, schema và người đọc nguồn | Editor trên SalesSource |
| **BI Owner** | Quản lý IMPORTRANGE, QUERY, Checks và phát hành | Editor trên BI_Report; quyền đọc nguồn theo nhu cầu |
| **Data Contributor** | Cập nhật giao dịch theo quy trình | Editor ở vùng nguồn được giao |
| **BI Viewer** | Xem số liệu đã kiểm tra | Viewer trên BI_Report |
| **External Reviewer** | Kiểm tra bản báo cáo được duyệt | Specific people, quyền xem và thời hạn phù hợp |

Không cấp quyền Editor cho cả nhóm chỉ để họ xem báo cáo. Nếu người xem cần bình luận, dùng Commenter nếu phù hợp.

### 8.2. Bảo vệ vùng công thức

Trên BI_Report, các vùng như:

- Raw_Orders!A:F: dữ liệu nhập từ nguồn, không sửa tay.
- Raw_Orders!G2:G: MonthKey do ARRAYFORMULA tạo.
- Summary!A:D: kết quả QUERY.
- Checks: công thức kiểm toán.

Có thể dùng **Data → Protect sheets and ranges** để giới hạn người được sửa công thức hoặc vùng kiểm soát. Chỉ người quản trị workbook nên có quyền sửa công thức và cấu trúc.

Protected ranges không ngăn Editor đọc dữ liệu hoặc tạo bản sao theo quyền nền tảng. Không đặt thông tin không được phép xem vào cùng workbook rồi chỉ khóa vùng.

### 8.3. Tránh sửa schema khi workbook đang chốt báo cáo

Nếu Source Owner cần đổi cấu trúc:

1. Thông báo BI Owner trước khi thay đổi.
2. Chốt thời điểm thay đổi và phiên bản schema.
3. Tạo bản kiểm thử hoặc tab export mới.
4. Cập nhật vùng IMPORTRANGE và công thức phụ thuộc.
5. Chạy bộ kiểm thử số dòng, khóa, tổng và quyền.
6. Chỉ chuyển sang nguồn mới sau khi người sở hữu báo cáo xác nhận.

Nếu nguồn đang dùng trực tiếp cho báo cáo đã phát hành, không đổi tên tab hoặc di chuyển cột giữa kỳ mà không có phương án tương thích. Một thay đổi nhỏ ở nguồn có thể ảnh hưởng nhiều workbook đích.

## 9. Ma trận kiểm thử sau thay đổi schema hoặc quyền

### 9.1. Kiểm thử dữ liệu sau thay đổi cấu trúc

| Mã test | Tình huống | Kết quả mong đợi |
|---|---|---|
| **S01** | Nguồn giữ schema v1 | Raw_Orders có 8 dòng và 6 cột |
| **S02** | Thêm dòng O009 dưới bảng | Raw_Orders nhận dòng mới nếu range bao phủ |
| **S03** | Chèn Region giữa Channel và Status | Header check báo mismatch; QUERY cũ không được coi là hợp lệ |
| **S04** | Mở rộng import và sửa QUERY theo schema mới | Các trường Status/Amount được map đúng |
| **S05** | Đổi tên tab Orders | Range cũ được kiểm và cập nhật theo tab mới |
| **S06** | Đổi tên AmountVND thành NetAmountVND | Owner xác nhận ngữ nghĩa và đơn vị |
| **S07** | Đổi AmountVND thành Text | Kiểm kiểu số, tổng và số giá trị hợp lệ |
| **S08** | Thêm hàng tiêu đề phía trên | Header row và tham số QUERY được cập nhật |
| **S09** | Nguồn chuyển spreadsheet ID | URL/ID và quyền kết nối được cấp lại |
| **S10** | Nguồn thêm cột ở cuối | Xác nhận range đích có cần nhận trường mới không |

### 9.2. Kiểm thử quyền sau thay đổi chia sẻ

| Mã test | Tình huống | Kết quả mong đợi |
|---|---|---|
| **P01** | BI Owner có quyền đọc nguồn | IMPORTRANGE đọc và refresh đúng |
| **P02** | Viewer chỉ có quyền xem BI_Report | Xem được đúng nội dung đã được phê duyệt |
| **P03** | Editor mới được thêm vào BI_Report | Chỉ nhận quyền cần thiết; đánh giá khả năng dùng IMPORTRANGE với nguồn |
| **P04** | Người không được chia sẻ BI_Report | Không truy cập được qua link hoặc quyền trực tiếp |
| **P05** | Thu hồi link cũ | Link đó không còn cho truy cập; kiểm link và quyền khác |
| **P06** | Thu hồi quyền nguồn | Kiểm tình trạng refresh, lỗi và dữ liệu cũ trong đích |
| **P07** | Mở rộng nhóm người xem BI_Report | Kiểm nội dung import, sheet ẩn, công thức và dữ liệu chi tiết |
| **P08** | Quyền kế thừa từ thư mục thay đổi | Quyền hiệu lực của cả nguồn và đích đúng thiết kế |
| **P09** | Editor thử sửa QUERY | Protected range ngăn sửa nếu chính sách cấu hình như vậy |
| **P10** | Người dùng ngoài tổ chức | Chỉ truy cập khi được phê duyệt và qua cơ chế xác thực phù hợp |

Các test quyền nên được chạy bằng tài khoản có đúng vai trò, không chỉ bằng tài khoản Owner. Owner thường có quyền rộng hơn người dùng thông thường nên không đại diện cho trải nghiệm của Viewer hoặc Editor khác.

## 10. Chẩn đoán lỗi kết nối và kết quả bất thường

### 10.1. #REF! yêu cầu kết nối

Triệu chứng: ô IMPORTRANGE báo **#REF!** với thông báo cần kết nối hai spreadsheet.

Kiểm tra:

1. Tài khoản thiết lập có quyền đọc SalesSource không?
2. Người dùng có quyền sửa BI_Report để thiết lập công thức không?
3. Đã chọn **Allow access** chưa?
4. Chính sách tổ chức có chặn kết nối hoặc chia sẻ liên miền không?
5. Spreadsheet ID/URL có đúng tệp nguồn không?

Không gửi tệp nguồn rộng hơn chỉ để làm hết lỗi quyền. Cấp quyền đúng người và đúng phạm vi.

### 10.2. #REF! không tìm thấy sheet hoặc range

Triệu chứng: tab Orders đã đổi tên hoặc bị xóa; range string vẫn là Orders!A1:F.

Cách xử lý:

- Xác minh tên tab hiện tại với Source Owner.
- Cập nhật range string, dùng dấu nháy đơn nếu tên tab có dấu cách.
- Kiểm hàng header và vùng cột mới.
- Xác nhận lại số dòng và header sau khi công thức hoạt động.

### 10.3. Kết nối không báo lỗi nhưng QUERY trả rỗng

Nguyên nhân có thể là:

- Cột E không còn là Status sau khi chèn cột.
- Giá trị PAID đổi cách viết hoặc có khoảng trắng/ký tự.
- Header row bị lệch và QUERY đọc sai hàng.
- Source range thiếu cột hoặc thiếu dòng.
- QUERY đang dùng điều kiện lọc cũ.

So sánh header thực tế và giá trị distinct của cột Status trước khi sửa query.

### 10.4. QUERY có dữ liệu nhưng tổng bằng 0 hoặc thấp bất thường

Kiểm:

- AmountVND có phải Number không?
- Cột sum có đang trỏ vào Channel/Status thay vì AmountVND?
- Có dòng số bị lưu dạng text không?
- QUERY có lọc nhầm Status hoặc MonthKey không?
- Source range có bỏ dòng cuối không?
- Có dữ liệu trùng/thiếu TxnID không?

Dùng SUMIFS độc lập trên Raw_Orders để đối chiếu, sau đó so từng nhóm tháng/kênh.

### 10.5. Dữ liệu cũ dù nguồn đã thay đổi

Kiểm:

- Nguồn đã lưu thay đổi chưa?
- Công thức IMPORTRANGE còn hoạt động hay đang báo lỗi?
- Người kết nối còn quyền nguồn không?
- Có công thức trung gian hoặc chuỗi import nhiều tầng làm cập nhật chậm không?
- Dashboard đích có đang đọc Summary cũ hoặc một bản sao không?
- Mốc LastUpdatedAt có được cập nhật từ nguồn không?

Không dùng thời điểm file đích được mở hoặc chỉnh sửa làm bằng chứng dữ liệu nguồn đã mới. Ghi mốc cập nhật nguồn và thời điểm kiểm tra thành hai thông tin riêng.

### 10.6. Kết quả mảng không thể mở rộng

Nếu Raw_Orders!A1 dùng IMPORTRANGE và vùng A1:F đã có dữ liệu nhập tay, công thức có thể không mở rộng vì ô đích bị chiếm. Xóa nội dung chặn theo quy trình hoặc đặt công thức ở vùng trống.

Tương tự, ARRAYFORMULA ở G2 cần vùng G3:G trống. Không đặt ghi chú vào các ô thuộc vùng đầu ra.

## 11. Kiểm thử hồi quy bằng số liệu độc lập

### 11.1. Đối chiếu nguồn và đích

Sau mỗi thay đổi schema hoặc quyền, so sánh:

| Kiểm tra | SalesSource | BI_Report kỳ vọng |
|---|---:|---:|
| Dòng giao dịch | **8** | **8** |
| TxnID duy nhất | **8** | **8** |
| PAID rows | **7** | **7** |
| CANCELLED rows | **1** | **1** |
| Paid Amount | **6.700.000** | **6.700.000** |
| Distinct paid customers | **5** | **5** |

Nếu nguồn có thêm dòng mới, cập nhật số kỳ vọng từ nguồn có kiểm soát trước khi so sánh. Không giữ cứng 8 dòng làm chuẩn sau khi dataset đã thay đổi.

### 11.2. Đối chiếu từng nhóm QUERY

| MonthKey | Channel | PaidRows | PaidAmountVND |
|---|---|---:|---:|
| 2026-11 | APP | **2** | **1.700.000** |
| 2026-11 | WEB | **3** | **3.200.000** |
| 2026-12 | APP | **1** | **700.000** |
| 2026-12 | WEB | **1** | **1.100.000** |

Tổng các nhóm phải bằng **7 dòng** và **6.700.000 VND**. Nếu chỉ kiểm Grand Total, hai nhóm bị hoán đổi vẫn có thể cộng ra đúng tổng. Vì vậy hãy đối chiếu cả từng nhóm.

### 11.3. Công thức SUMIFS kiểm độc lập

Tổng PAID:

~~~excel
=SUMIFS(Raw_Orders!F2:F,Raw_Orders!E2:E,"PAID")
~~~

Kết quả **6.700.000 VND**.

Tháng 11:

~~~excel
=SUMIFS(
    Raw_Orders!F2:F,
    Raw_Orders!E2:E,"PAID",
    Raw_Orders!B2:B,">="&DATE(2026,11,1),
    Raw_Orders!B2:B,"<"&DATE(2026,12,1)
)
~~~

Kết quả **4.900.000 VND**.

Tháng 12:

~~~excel
=SUMIFS(
    Raw_Orders!F2:F,
    Raw_Orders!E2:E,"PAID",
    Raw_Orders!B2:B,">="&DATE(2026,12,1),
    Raw_Orders!B2:B,"<"&DATE(2027,1,1)
)
~~~

Kết quả **1.800.000 VND**.

Nếu nguồn đã đổi schema và AmountVND chuyển sang G, cập nhật công thức kiểm sang cột G sau khi xác nhận header. Không để công thức SUMIFS cũ tiếp tục kiểm nhầm cột.

### 11.4. Test thêm giao dịch mới

Trên bản sao thực hành, thêm:

| TxnID | TxnDate | CustomerID | Channel | Status | AmountVND |
|---|---|---|---|---|---:|
| **O009** | 05/12/2026 | C006 | WEB | PAID | **300.000** |

Kết quả sau khi nguồn và đích cập nhật:

- Source rows: **9**.
- Unique TxnID: **9**.
- PAID rows: **8**.
- Paid Amount: **7.000.000 VND**.
- Tháng 12: **2.100.000 VND**.
- WEB: **4.600.000 VND**.
- APP: **2.400.000 VND**.

Đây là phép thử xác nhận phạm vi import mở rộng và công thức tổng hợp tiếp nhận giao dịch mới. Sau thử nghiệm, ghi nhận rõ đây là bản thực hành; không cộng giao dịch O009 vào số chuẩn ban đầu nếu chưa có thay đổi dữ liệu nguồn chính thức.

## 12. Những điều cần lưu ý khi dùng Connected Sheets hoặc nguồn khác

### 12.1. IMPORTRANGE không phải mọi loại connector

IMPORTRANGE nối hai Google Sheets bằng một công thức và một phạm vi ô. Các kiểu kết nối khác có cơ chế quyền và refresh riêng:

| Cơ chế | Nguồn | Điểm cần kiểm |
|---|---|---|
| **IMPORTRANGE** | Spreadsheet khác | Spreadsheet ID, tab, range, Allow access, schema và quyền đích |
| **Connected Sheets** | Ví dụ BigQuery | Kết nối dữ liệu, quyền dataset/project, truy vấn và refresh |
| **IMPORTDATA** | URL CSV/TSV | URL, định dạng tệp, quyền truy cập và nội dung trả về |
| **IMPORTHTML / IMPORTXML** | Trang web hoặc XML | Cấu trúc trang/đường dẫn, khả năng truy cập và thay đổi markup |
| **Apps Script / API** | Hệ thống bên ngoài | Credential, scope, quota, lịch chạy, lỗi và log |

Không dùng quy tắc Allow access của IMPORTRANGE để giải thích mọi connector. Với BigQuery, cần kiểm quyền truy vấn dataset/project và tài khoản/credential mà kết nối sử dụng. Với Apps Script, cần kiểm quyền OAuth, người chạy và nhật ký thực thi.

### 12.2. Connected Sheets cho BigQuery

Nếu bảng tính kết nối BigQuery, việc thay đổi quyền dataset hoặc cấu trúc bảng có thể khiến truy vấn không chạy hoặc dữ liệu trả về khác. Kiểm:

- Project và dataset đang được kết nối.
- Quyền đọc bảng/view của tài khoản hoặc credential thực thi.
- Tên bảng, cột, kiểu dữ liệu và schema version.
- Truy vấn hoặc data source definition.
- Thời điểm refresh và trạng thái hoàn tất.
- Số dòng, tổng và các kiểm soát nghiệp vụ sau refresh.

Connected Sheets có thể hiển thị dữ liệu từ nguồn lớn mà không cần nhập mọi dòng thành một vùng ô thường. Vì vậy kiểm tra cần dựa trên kết quả truy vấn và trạng thái kết nối, không chỉ đếm số ô đang nhìn thấy.

### 12.3. Không coi công thức import là kho dữ liệu chính thức

Google Sheets phù hợp với nhiều luồng cộng tác và báo cáo vừa phải, nhưng khi dữ liệu lớn, nhiều người cùng sửa, quyền phức tạp hoặc cần lịch sử/audit nghiêm ngặt, nên cân nhắc kho dữ liệu và nền tảng BI được quản trị. Tệp Sheets có thể là lớp trình bày hoặc lớp kiểm tra; không nhất thiết là hệ thống lưu trữ giao dịch chuẩn.

## 13. Quy trình thay đổi và bàn giao kết nối

### 13.1. Quy trình trước khi thay đổi

~~~mermaid
flowchart TD
    A["Source Owner đề xuất đổi schema/quyền"] --> B["Thông báo BI Owner và ghi change request"]
    B --> C["Đánh giá cột, range, người nhận và dữ liệu nhạy cảm"]
    C --> D["Tạo bản thử hoặc tab export mới"]
    D --> E["Cập nhật IMPORTRANGE / QUERY / quyền"]
    E --> F["Chạy test schema, rows, keys, totals, access"]
    F --> G{"Tất cả kiểm tra đạt?"}
    G -->|Không| H["Giữ phiên bản cũ hoặc dừng phát hành"]
    G -->|Có| I["Phê duyệt, chuyển phiên bản và ghi thời điểm"]
    I --> J["Theo dõi refresh và rà quyền sau thay đổi"]
~~~

### 13.2. Change log tối thiểu

| Trường | Ví dụ |
|---|---|
| Change ID | SRC-2026-014 |
| Nguồn | SalesSource / BI_Export_Orders |
| Schema trước/sau | v1 → v2 |
| Thay đổi | Thêm Region sau Channel |
| Tác động | AmountVND chuyển từ F sang G |
| File đích bị ảnh hưởng | BI_Report |
| Người sở hữu nguồn | Source Owner |
| Người cập nhật đích | BI Owner |
| Thời điểm áp dụng | Ngày/giờ đã xác nhận |
| Test | Header, 8 rows, 8 keys, 7 PAID, 6.700.000 VND |
| Kết quả | PASS / FAIL |
| Phê duyệt | Người có trách nhiệm |

### 13.3. Trạng thái kết nối cần hiển thị

Trong sheet Checks, nên có:

- Source spreadsheet ID hoặc mã nguồn.
- Source tab và range.
- Schema version.
- Expected columns.
- Expected row count hoặc mốc đối soát.
- Last source updated time.
- Last checked time.
- Last successful refresh.
- Row/key/amount check status.
- Access status và người chịu trách nhiệm.

Không đặt mật khẩu hoặc token truy cập vào bảng kiểm. Chỉ ghi mã tham chiếu tới nơi lưu credential theo quy trình bảo mật.

## 14. Lỗi thường gặp và cách khắc phục

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Chỉ thấy IMPORTRANGE không báo lỗi đã kết luận PASS | Có thể đọc nhầm cột hoặc thiếu dòng | Kiểm header, row count, key, totals |
| Nguồn chèn cột giữa nhưng không cập nhật QUERY | Status/Amount bị dịch vị trí | So schema và cập nhật mapping |
| Nguồn đổi tên tab | Range string cũ không tìm thấy tab | Cập nhật tên tab và kiểm lại |
| Range nguồn hữu hạn không bao phủ dòng mới | Giao dịch mới bị bỏ sót | Mở rộng range hoặc dùng vùng mở |
| QUERY lọc nhầm cột sau schema change | Kết quả rỗng hoặc sai | Kiểm header thực tế và điều kiện where |
| Header vẫn đúng vị trí nhưng đổi ngữ nghĩa | KPI sai dù công thức chạy | Xác nhận định nghĩa, đơn vị và owner |
| Chỉ kiểm quyền nguồn, quên quyền đích | Người mới có thể xem dữ liệu đã nhập | Rà quyền BI_Report |
| Chỉ cấp Viewer nhưng nghĩ Editor ở đích không thể mở rộng IMPORTRANGE | Editor có thể lấy phần khác của nguồn sau khi kết nối được cho phép | Hạn chế Editor và dùng export riêng |
| Dùng Protected Range để che dữ liệu | Người xem vẫn đọc được giá trị | Không đưa dữ liệu không được phép vào tệp chia sẻ |
| Thu hồi quyền nguồn rồi nghĩ bản nhập đã bị xóa | Dữ liệu cũ/cached hoặc bản sao vẫn tồn tại | Xử lý dữ liệu ở đích và bản sao |
| Dùng link Anyone cho dữ liệu nội bộ | Link có thể được chuyển tiếp rộng | Dùng Specific people hoặc nhóm được duyệt |
| Không kiểm quyền kế thừa | Người bị xóa trực tiếp vẫn truy cập qua nhóm/thư mục | Kiểm quyền hiệu lực và Manage Access |
| Không cập nhật mốc refresh | Người dùng nhầm số cũ là số mới | Ghi thời điểm nguồn và thời điểm kiểm riêng |
| Chỉ so Grand Total | Hai nhóm có thể hoán đổi mà tổng vẫn đúng | Đối chiếu từng tháng/kênh |
| Thêm O009 vào bản thử nhưng không ghi nhận | Số chuẩn và số thử bị trộn | Tách test fixture khỏi nguồn chính thức |
| Dùng IMPORTRANGE cho khối lượng quá lớn hoặc nhiều tầng | Chậm, khó vận hành và khó truy vết | Giảm phạm vi, tránh chuỗi import, cân nhắc connector/kho dữ liệu |

## 15. Bài tập thực hành

Dùng **tám giao dịch O001–O008** trong mục 2. Không tự cộng thêm giao dịch O009 trừ câu 10.

**Câu 1.** Nêu bốn lớp cần kiểm khi kết nối SalesSource với BI_Report. Vì sao IMPORTRANGE không báo lỗi vẫn chưa đủ để kết luận kết nối đúng?

**Câu 2.** Viết công thức IMPORTRANGE lấy Orders!A1:F. Khi chạy lần đầu, người thiết lập cần làm gì nếu xuất hiện #REF! yêu cầu kết nối?

**Câu 3.** Tính số dòng nguồn, số TxnID duy nhất, số PAID, số CANCELLED, số CustomerID duy nhất của PAID và Paid Amount.

**Câu 4.** Viết ARRAYFORMULA tạo MonthKey ở Raw_Orders!G2 và QUERY tổng hợp số dòng cùng tiền PAID theo tháng/kênh.

**Câu 5.** Kết quả QUERY theo tháng/kênh là bao nhiêu? Đối chiếu tổng các nhóm với 6.700.000 VND.

**Câu 6.** Nguồn chèn Region vào sau Channel, làm Status chuyển từ E sang F và AmountVND từ F sang G. QUERY cũ có thể sai thế nào? Viết cách cập nhật range và công thức tổng hợp.

**Câu 7.** Nguồn đổi tên tab Orders thành Sales Orders. Chuỗi range trong IMPORTRANGE cần thay đổi ra sao?

**Câu 8.** Sau khi IMPORTRANGE đã được cấp quyền, BI_Report được chia sẻ cho một Editor mới. Người này có thể nhìn thấy gì và có thể làm gì với kết nối? Đề xuất biện pháp giảm rủi ro.

**Câu 9.** Người xem BI_Report không có quyền mở SalesSource trực tiếp. Họ có thể xem dữ liệu đã nhập trong BI_Report không? Vì sao không nên dùng Protected Range để che trường nhạy cảm?

**Câu 10.** Thêm O009 ngày 05/12/2026, C006, WEB, PAID, 300.000 VND vào bản thực hành. Tính số dòng, số PAID, Paid Amount, tổng tháng 12 và tổng WEB sau cập nhật.

**Câu 11.** Quyền đọc nguồn của người thiết lập bị thu hồi. Hãy nêu các kiểm tra cần làm và giải thích vì sao không thể giả định dữ liệu cũ ở BI_Report đã tự biến mất.

**Câu 12.** Lập checklist kiểm thử sau khi đổi schema hoặc phạm vi chia sẻ trước khi phát hành lại dashboard.

### Gợi ý tự đối chiếu

1. **Định danh nguồn, schema, ủy quyền kết nối và quyền tệp đích.** Công thức có thể vẫn đọc được vùng hợp lệ nhưng cột đã dịch, dữ liệu thiếu hoặc ngữ nghĩa đổi.
2. IMPORTRANGE với spreadsheet ID đúng và range Orders!A1:F. Cấp quyền đọc nguồn, kiểm đúng spreadsheet ID/tab/range và chọn Allow access bằng tài khoản được giao.
3. **8 dòng**, **8 TxnID duy nhất**, **7 PAID**, **1 CANCELLED**, **5 CustomerID duy nhất có PAID**, Paid Amount **6.700.000 VND**.
4. MonthKey ở G2 dùng ARRAYFORMULA, IF và TEXT trên cột B. QUERY dùng G và D để nhóm, E='PAID' để lọc, count(A) và sum(F) để tổng hợp.
5. 2026-11 APP **2 / 1.700.000**, WEB **3 / 3.200.000**; 2026-12 APP **1 / 700.000**, WEB **1 / 1.100.000**. Tổng **7 dòng / 6.700.000 VND**.
6. Range nhập mới phải là A1:G; MonthKey chuyển sang H; QUERY dùng F cho Status, G cho AmountVND và H cho MonthKey. Kiểm lại header và mọi công thức phụ thuộc.
7. Dùng range string với tên tab mới được đặt trong dấu nháy đơn: Sales Orders!A1:F.
8. Editor đích có thể xem/sửa nội dung theo quyền và, sau khi kết nối được cấp, có thể dùng IMPORTRANGE lấy các phần khác của nguồn. Hạn chế Editor, tạo spreadsheet export chỉ có trường được phép và rà quyền đích.
9. Có. Giá trị đã nhập nằm trong BI_Report nên người có quyền xem đích có thể thấy. Protected Range hạn chế sửa, không che giá trị.
10. **9 dòng**, **8 PAID**, Paid Amount **7.000.000 VND**, tháng 12 **2.100.000 VND**, WEB **4.600.000 VND**.
11. Kiểm quyền nguồn, tài khoản thiết lập, trạng thái IMPORTRANGE, quyền đích, lỗi và mốc refresh. Giá trị đã nhập có thể còn hiển thị hoặc nằm trong bản sao; cần xử lý ở đích và các bản sao theo chính sách.
12. Kiểm source ID/tab/range/header/type; số dòng và khóa; PAID và tổng; QUERY/SUMIFS; quyền nguồn và đích; Editor/Viewer bằng tài khoản thử; dữ liệu nhạy cảm, link và quyền kế thừa; thời điểm refresh; change log và người phê duyệt.

### Checklist nghiệm thu kết nối Google Sheets

- [ ] Đã ghi rõ **Source ID, tab, range, owner và schema version**.
- [ ] Header, thứ tự cột, kiểu dữ liệu và đơn vị còn đúng hợp đồng nguồn.
- [ ] IMPORTRANGE dùng đúng spreadsheet và range; quyền Allow access được cấp bởi tài khoản phù hợp.
- [ ] Raw_Orders nhận đủ **8 dòng**, không mất header hoặc dòng cuối.
- [ ] TxnID có **8 giá trị**, không rỗng và không trùng.
- [ ] Có **7 PAID**, **1 CANCELLED**, Paid Amount **6.700.000 VND**.
- [ ] QUERY theo tháng/kênh khớp bốn nhóm và tổng **7 dòng / 6.700.000 VND**.
- [ ] SUMIFS độc lập khớp QUERY ở cùng điều kiện và cùng phạm vi.
- [ ] ARRAYFORMULA và vùng output không bị ô khác chặn.
- [ ] Đã thử schema drift: chèn cột, đổi header, đổi tab, mở rộng range và kiểu dữ liệu.
- [ ] Đã thử quyền nguồn, quyền đích, Viewer, Editor, link và quyền kế thừa.
- [ ] Đã đánh giá Editor của file đích có thể dùng IMPORTRANGE để đọc thêm phần khác của nguồn.
- [ ] Dữ liệu nhạy cảm không nằm trong file chia sẻ nếu người nhận không được phép xem.
- [ ] Protected ranges chỉ dùng để kiểm soát sửa, không dùng làm biện pháp che dữ liệu.
- [ ] Đã kiểm dữ liệu cũ, bản sao, link tải xuống và quy trình thu hồi.
- [ ] Ghi riêng thời điểm cập nhật nguồn, lần kiểm tra và lần refresh thành công.
- [ ] Change log, người phê duyệt và trạng thái PASS/FAIL được lưu trước khi phát hành.

**Ghi nhớ:** Sau khi nguồn hoặc phạm vi chia sẻ thay đổi, hãy kiểm **đúng nguồn → đúng schema → đúng quyền → đúng số dòng và khóa → đúng tổng → đúng độ mới**. IMPORTRANGE chỉ chuyển dữ liệu; QUERY chỉ tổng hợp dữ liệu đang có; quyền chia sẻ quyết định ai nhìn thấy file đích. Một kết nối chỉ đáng tin khi cả cấu trúc, kết quả và phạm vi người nhận đều được kiểm lại.
