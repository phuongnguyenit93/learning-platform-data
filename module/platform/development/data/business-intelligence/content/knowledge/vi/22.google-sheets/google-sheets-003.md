# Nhập CSV hoặc phản hồi Google Forms và kiểm tra tính hợp lệ của dữ liệu

## 1. Nhập được dữ liệu chưa có nghĩa là dữ liệu đã sẵn sàng phân tích

Một nhóm kinh doanh nhận tệp CSV từ hệ thống bán hàng và đồng thời thu thập thông tin bổ sung qua Google Forms. Sau khi nhập vào Google Sheets, bảng có đủ hàng, cột và số tiền. Tuy nhiên, một mã đơn có thể xuất hiện hai lần, email có thể sai định dạng, vùng có thể không nằm trong danh mục, ngày có thể bị hiểu thành văn bản và một ô doanh thu có thể chứa chữ thay vì số.

Nếu đưa thẳng bảng đó vào PivotTable hoặc dashboard, công cụ vẫn có thể tính được một tổng số. **Tính được không đồng nghĩa với hợp lệ.** Trong hệ thống **BUSINESS_INTELLIGENCE**, cần phân biệt ba việc:

1. **Thu nhận:** đưa dữ liệu từ CSV hoặc Google Forms vào đúng bảng tính.
2. **Kiểm tra và chuẩn hóa:** xác nhận kiểu dữ liệu, khóa, trường bắt buộc, danh mục, phạm vi ngày và quy tắc nghiệp vụ.
3. **Chấp nhận để phân tích:** chỉ đưa các dòng đã đạt tiêu chí vào bảng báo cáo; giữ lại dòng cần xem xét trong khu vực ngoại lệ.

Bài học thuộc chương **Google Sheets** và kết nối trực tiếp với mục tiêu chuẩn hóa chỉ số, kiểm tra số liệu, thiết kế bảng tính và tổ chức cập nhật báo cáo. Sau bài này, người học có thể:

- Nhập CSV đúng dấu phân cách, encoding, locale và kiểu dữ liệu.
- Kết nối Google Forms với Google Sheets và bảo toàn bảng phản hồi gốc.
- Phân biệt xác thực ngay lúc người dùng nhập với kiểm tra dữ liệu sau khi nhập.
- Dùng dropdown, quy tắc ngày/số, `COUNTIF`, `ISNUMBER`, `REGEXMATCH`, `FILTER` và `SUMIF` để phát hiện dữ liệu không hợp lệ.
- Nhận diện mã trùng, mã thiếu, số 0 hợp lệ, văn bản giả số và lỗi thời gian.
- Lập bảng tổng hợp chất lượng dữ liệu, xác định dòng được chấp nhận và đối soát trước khi phát hành báo cáo.

## 2. Luồng dữ liệu đề xuất trong Google Sheets

Một quy trình dễ kiểm soát thường chia dữ liệu thành các lớp:

```mermaid
flowchart TD
    A["CSV từ hệ thống nguồn"] --> C["Tab RAW: nhập nguyên trạng"]
    B["Google Forms"] --> D["Tab phản hồi Forms: ghi nhận tự động"]
    C --> E["STAGING / AUDIT: chuẩn hóa và kiểm tra"]
    D --> E
    E --> F{"Đạt tất cả quy tắc?"}
    F -->|Có| G["ACCEPTED: dữ liệu hợp lệ"]
    F -->|Không| H["REVIEW: dòng ngoại lệ"]
    G --> I["PivotTable / Dashboard / BI"]
    H --> J["Chủ dữ liệu xác minh và sửa nguồn"]
    J --> E
```

**Vai trò của từng lớp:**

| Lớp | Vai trò | Nguyên tắc |
| --- | --- | --- |
| `CSV_Raw` | Lưu bản nhập CSV ban đầu | Không sửa thủ công để làm cho số liệu trông đẹp |
| `Form Responses` | Nhận phản hồi Google Forms | Giữ header và cấu trúc do Forms quản lý |
| `DimRegion`, `DimChannel` | Danh mục giá trị hợp lệ | Có chủ sở hữu, mã chuẩn và quy tắc cập nhật |
| `Audit` hoặc `Staging` | Tạo cột kiểm tra và trạng thái | Mỗi lỗi có thể truy ra dòng nguồn |
| `Accepted` | Các dòng đã vượt kiểm tra | Có thể dùng cho báo cáo theo tiêu chí đã duyệt |
| `Review` | Dòng thiếu, trùng hoặc xung đột | Không tự động gộp/xóa khi chưa xác minh |

Không nhất thiết phải tạo sáu sheet cho một bài toán nhỏ. Điều quan trọng là **tách nguồn gốc khỏi phần phân tích**, giữ lại bằng chứng đầu vào và có cách xác định dòng nào được phép đi tiếp.

## 3. Nhập CSV vào Google Sheets

CSV (*Comma-Separated Values*) là định dạng văn bản mô tả các hàng và trường. CSV **không mang đầy đủ cấu trúc của một workbook**: không có quan hệ giữa các sheet, quy tắc xác thực dữ liệu, định dạng ô hoặc PivotTable. Cùng một tệp CSV có thể được diễn giải khác nhau tùy dấu phân cách, locale và tùy chọn chuyển kiểu khi nhập.

### 3.1. Chuẩn bị tệp trước khi nhập

Trước khi tải tệp lên, xác nhận:

1. **Encoding:** ưu tiên UTF-8 để giữ đúng dấu tiếng Việt. Nếu nguồn xuất ra Windows-1258 hoặc một encoding khác gây lỗi chữ, chuyển sang UTF-8 ở bước chuẩn bị nguồn; đừng sửa từng ô sau khi nhập.
2. **Dấu phân cách:** kiểm tra tệp dùng dấu phẩy, chấm phẩy hay tab. Một số hệ thống theo locale dùng dấu chấm phẩy làm delimiter.
3. **Dấu nháy kép:** trường có chứa delimiter hoặc xuống dòng phải được bao bằng dấu nháy kép. Ví dụ `"Khách yêu cầu, gọi lại"` phải được hiểu là **một trường**.
4. **Ngày:** ưu tiên định dạng rõ ràng như `2026-11-02` hoặc `2026-11-02 09:15:00`; tránh chuỗi `02/11/2026` nếu chưa xác định ngày/tháng.
5. **Mã định danh:** giữ mã như `00125`, `0007` ở dạng text; không để việc chuyển số làm mất số 0 ở đầu.
6. **Số và tiền:** thống nhất đơn vị, dấu thập phân và dấu phân nhóm. Không trộn VND với nghìn VND hoặc số có dấu phẩy thập phân khác quy ước.
7. **Header:** mỗi cột có một tên duy nhất, không có hàng tiêu đề phụ hoặc dòng tổng ở giữa dữ liệu.
8. **Khóa:** xác định trường nào duy nhất ở mức giao dịch, phản hồi hay khách hàng trước khi nhập.

CSV dùng quy tắc quote: nếu trường có dấu phẩy hoặc dấu nháy kép, dấu nháy kép bên trong thường được nhân đôi. Ví dụ `"Khách nói ""sẽ gọi lại"""` là một trường text, không phải ba cột.

### 3.2. Các bước nhập tệp

Trong Google Sheets:

1. Mở spreadsheet đích hoặc tạo spreadsheet mới.
2. Chọn **File → Import → Upload**, rồi chọn tệp `.csv`.
3. Chọn vị trí nhập, ví dụ **Insert new sheet(s)** để tạo tab `CSV_Raw`; thao tác này giúp giữ nguyên những sheet hiện có.
4. Trong phần preview, kiểm tra **Separator type**. Chọn dấu phẩy/chấm phẩy/tab hoặc tùy chỉnh đúng với cấu trúc tệp.
5. Kiểm tra xem một trường ghi chú có dấu phẩy trong dấu nháy kép có bị tách thành nhiều cột không.
6. Kiểm tra tùy chọn **Convert text to numbers, dates, and formulas** trước khi xác nhận. Quyết định theo kiểu dữ liệu và mức độ tin cậy của nguồn.
7. Nhập xong, đối chiếu header, số hàng, số cột, một vài mã, ngày và tổng tiền với tệp nguồn.

Tên mục hoặc bố cục hộp thoại có thể thay đổi theo giao diện Google Sheets. Nếu cần giữ dữ liệu nguồn không bị diễn giải tự động, có thể nhập như text trước, rồi chuyển đổi **từng cột có kiểm soát** trong vùng staging.

### 3.3. Khi nào nên bật hoặc tắt chuyển kiểu tự động?

Tùy chọn chuyển text thành số/ngày/công thức tiện cho dữ liệu sạch, nhưng có thể làm thay đổi ý nghĩa một trường:

| Dữ liệu CSV | Nguy cơ khi chuyển tự động | Cách xử lý |
| --- | --- | --- |
| Mã sản phẩm `00125` | Mất số 0 đầu nếu bị chuyển thành số 125 | Giữ mã ở dạng text |
| Ngày `03/04/2026` | Có thể bị hiểu là 03/04 hoặc 04/03 theo locale | Chuẩn hóa thành `2026-04-03` hoặc quy ước đã xác nhận |
| Số `1,25` | Dấu phẩy có thể là thập phân hoặc dấu phân cách | Đặt locale đúng và kiểm tra preview |
| Văn bản bắt đầu bằng `=` | Có thể bị hiểu thành công thức nếu bật chuyển công thức | Với nguồn không tin cậy, giữ text/kiểm tra công thức trước khi cho phép chuyển |
| Số tiền `450000` | Có thể chuyển đúng thành số, thuận tiện tính tổng | Xác nhận đơn vị và `ISNUMBER` sau nhập |
| Mã đơn dài | Có thể mất độ chính xác nếu chuyển thành số | Luôn lưu khóa dạng text |

Không có một lựa chọn tự động phù hợp cho mọi tệp. Một quy trình tốt có thể nhập tất cả vào `CSV_Raw` như text, sau đó dùng các cột staging để chuyển ngày/số sau khi đã xác nhận schema. Cách làm này cần công thức chuyển đổi và kiểm tra lỗi rõ ràng; không chỉ đổi định dạng hiển thị.

### 3.4. Locale, múi giờ và định dạng

Trong **File → Settings**, kiểm tra:

- **Locale:** ảnh hưởng cách hiển thị/nhập số, tiền tệ và ngày.
- **Time zone:** chọn múi giờ nghiệp vụ, ví dụ `Asia/Ho_Chi_Minh` cho báo cáo theo giờ Việt Nam.
- **Date and number formats:** dùng định dạng ngày/giờ và số thống nhất giữa các sheet.

Một ô hiển thị `02/11/2026` chưa đủ chứng minh nó là ngày. Google Sheets lưu ngày/giờ dưới dạng giá trị số; `ISNUMBER` có thể hỗ trợ xác định một timestamp đã được chuyển thành giá trị ngày giờ. Nếu ô vẫn là text, cần chuyển đổi theo **định dạng nguồn đã biết**; không dùng một phép `DATEVALUE` chung cho mọi locale mà chưa kiểm tra kết quả.

**Kiểm tra thực tế sau nhập:** chọn một ô ngày, xem thanh công thức, thử đổi định dạng hiển thị và kiểm tra `=ISNUMBER(B2)`. Nếu định dạng thay đổi mà giá trị ngày không đổi, dữ liệu có khả năng là ngày thật; nếu vẫn là chuỗi, phải xử lý trước khi lọc theo thời gian.

## 4. Ví dụ CSV dùng xuyên suốt

Tạo một tệp UTF-8 tên `orders_nov_2026.csv`. Dữ liệu dưới đây là **giả định để học tập**, đơn vị doanh thu **VND chưa VAT**. Trường `OrderID` được kỳ vọng duy nhất trong kỳ; `0` là doanh thu hợp lệ của một đơn miễn phí theo chính sách minh họa.

```csv
OrderID,SubmittedAt,Email,Region,Channel,NetRevenueVND,Note
ORD-001,2026-11-02 09:15:00,an@example.com,Bắc,WEB,450000,"Khách yêu cầu, gọi lại"
ORD-002,2026-11-02 10:30:00,binh@example.com,Nam,STORE,700000,"Đã xác nhận"
ORD-003,2026-11-03 11:00:00,chi@example.com,Bắc,WEB,0,"Đơn hợp lệ, miễn phí"
ORD-004,2026-11-03 12:20:00,dung@example.com,Trung Bộ,WEB,520000,"Sai nhãn vùng"
ORD-002,2026-11-04 08:10:00,binh@example.com,Nam,STORE,750000,"Trùng mã, khác doanh thu"
ORD-006,2026-11-04 14:00:00,khong-hop-le,Bắc,MOBILE,abc,"Sai email, kênh và số tiền"
```

Sau khi nhập vào `CSV_Raw`, cần thấy **7 cột và 6 dòng dữ liệu**. Trường `Note` của ORD-001 phải nằm trong **một ô** dù có dấu phẩy. Cột `SubmittedAt` phải là ngày giờ thật nếu muốn dùng bộ lọc thời gian; `NetRevenueVND` phải là số ở các dòng có giá trị hợp lệ.

### 4.1. Danh mục hợp lệ

Tạo tab `DimRegion`, cột A có header `Region`, các giá trị bên dưới:

| Region |
| --- |
| Bắc |
| Nam |
| Miền Trung |

Tạo tab `DimChannel`, cột A có header `Channel`:

| Channel |
| --- |
| WEB |
| STORE |

`Trung Bộ` không nằm trong danh mục vùng; `MOBILE` không nằm trong danh mục kênh. Đây là các giá trị cần xác minh với chủ dữ liệu. Không tự đổi tên vì một giá trị “trông gần giống” một giá trị chuẩn.

### 4.2. Kết quả cần nhận diện

| OrderID | Vấn đề | Kết luận ban đầu |
| --- | --- | --- |
| ORD-001 | Không có lỗi trong ví dụ | Có thể chấp nhận sau khi kiểm tra ngày và kiểu |
| ORD-002, dòng đầu | ID lặp ở dòng sau, doanh thu 700.000 | Cần xem xét khóa trùng |
| ORD-003 | Doanh thu bằng 0 | Hợp lệ theo giả định, không phải dữ liệu thiếu |
| ORD-004 | Vùng `Trung Bộ` không có trong danh mục | Cần xác minh/chuẩn hóa vùng |
| ORD-002, dòng sau | Cùng ID nhưng doanh thu 750.000 | Xung đột dữ liệu; không tự chọn dòng mới nhất |
| ORD-006 | Email sai, kênh không hợp lệ, doanh thu là text `abc` | Cần sửa hoặc loại khỏi tập phân tích |

Trong ví dụ này, chỉ **ORD-001 và ORD-003** vượt tất cả kiểm tra sau cùng. Tổng doanh thu có thể chấp nhận ban đầu là **450.000 VND**. Con số này không phải kết luận kinh doanh về toàn bộ tháng; nó chỉ là tổng của các dòng đã vượt bộ quy tắc minh họa.

## 5. Tạo cột kiểm tra trong Google Sheets

Giả sử `CSV_Raw` có các cột A:G như sau:

| Cột | Trường | Kiểu mong đợi |
| --- | --- | --- |
| A | `OrderID` | Text, bắt buộc và duy nhất trong phạm vi kỳ |
| B | `SubmittedAt` | Date-time thực |
| C | `Email` | Text theo định dạng email |
| D | `Region` | Giá trị trong `DimRegion` |
| E | `Channel` | Giá trị trong `DimChannel` |
| F | `NetRevenueVND` | Số, không âm; 0 được phép |
| G | `Note` | Text tùy chọn |

Tạo tab `Audit` hoặc dùng một tab staging riêng, để giữ `CSV_Raw` nguyên trạng. Trong ví dụ, tab `Audit` có **A:G phản chiếu theo đúng thứ tự bảy trường của `CSV_Raw`** (bằng công thức liên kết hoặc bản sao staging được làm mới có kiểm soát); các cột kiểm tra đặt từ H:N. Vì vậy các công thức bên dưới đọc `A2`, `B2`… ngay trên tab `Audit` và các công thức tổng hợp có thể đối chiếu cùng số thứ tự dòng với `CSV_Raw`:

| Cột | Tên kiểm tra | Quy tắc |
| --- | --- | --- |
| H | `IDStatus` | Thiếu ID hoặc ID xuất hiện nhiều lần |
| I | `TimestampStatus` | Ngày giờ thực, không phải text |
| J | `EmailStatus` | Có giá trị và khớp mẫu email cơ bản |
| K | `RegionStatus` | Thuộc danh mục vùng |
| L | `ChannelStatus` | Thuộc danh mục kênh |
| M | `AmountStatus` | Là số và không âm |
| N | `OverallStatus` | Chỉ ACCEPT khi mọi kiểm tra bắt buộc đều OK |

Nếu dùng tab riêng, có thể tham chiếu các cột `CSV_Raw!A2:G` bằng công thức mảng hoặc sao chép có kiểm soát. Điều quan trọng là **không thay đổi dữ liệu gốc** trong lúc kiểm tra.

### 5.1. Kiểm tra khóa trống và trùng

Tại `H2`:

```gs
=IF(A2="","MISSING_ID",IF(COUNTIF($A$2:$A,A2)>1,"DUPLICATE_ID","OK"))
```

Sao chép xuống các dòng dữ liệu. `COUNTIF` trên toàn cột ID giúp đánh dấu **tất cả các dòng có cùng ID**. Trong ví dụ, cả hai dòng `ORD-002` đều nhận `DUPLICATE_ID`; không tự giữ dòng có timestamp mới hơn vì chưa có quy tắc nghiệp vụ xác nhận đó là bản sửa hợp lệ.

Nếu quy trình cho phép nhiều phản hồi cho cùng một đơn, `OrderID` không phải khóa duy nhất của phản hồi. Khi đó cần xác định khóa theo nghiệp vụ, chẳng hạn `ResponseID` do hệ thống cấp hoặc tổ hợp `OrderID + SurveyType + ResponseWindow`. **Không xóa trùng chỉ vì email hoặc mã đơn lặp** nếu nhiều phản hồi là hợp lệ.

### 5.2. Kiểm tra timestamp

Tại `I2`:

```gs
=IF(B2="","MISSING_TIMESTAMP",IF(NOT(ISNUMBER(B2)),"INVALID_TIMESTAMP","OK"))
```

Google Sheets lưu ngày/giờ hợp lệ dưới dạng giá trị số. Công thức này giúp phát hiện chuỗi thời gian chưa chuyển kiểu. Nó không kiểm tra timestamp có nằm trong **kỳ báo cáo được phép** hay múi giờ có đúng hay không; cần thêm điều kiện nghiệp vụ về ngày bắt đầu/kết thúc khi phát hành báo cáo.

### 5.3. Kiểm tra email

Tại `J2`:

```gs
=IF(C2="","MISSING_EMAIL",IF(REGEXMATCH(C2,"^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$"),"OK","INVALID_EMAIL"))
```

Đây là **mẫu kiểm tra cú pháp cơ bản**, không chứng minh địa chỉ tồn tại hoặc người gửi có quyền sử dụng địa chỉ đó. Nếu Forms đã thu thập email qua tính năng xác thực tài khoản, vẫn cần kiểm tra trường có rỗng/không phù hợp với yêu cầu báo cáo hay không.

### 5.4. Kiểm tra danh mục vùng và kênh

Tại `K2`:

```gs
=IF(D2="","MISSING_REGION",IF(COUNTIF(DimRegion!$A$2:$A,D2)=1,"OK","UNKNOWN_REGION"))
```

Tại `L2`:

```gs
=IF(E2="","MISSING_CHANNEL",IF(COUNTIF(DimChannel!$A$2:$A,E2)=1,"OK","UNKNOWN_CHANNEL"))
```

Các công thức so với danh mục chuẩn thay vì tự đoán từ chữ. `COUNTIF` của Google Sheets không phân biệt chữ hoa/thường trong điều kiện thông thường; nếu quy tắc mã yêu cầu phân biệt chữ hoa/thường, cần phép so khớp khác. Khoảng trắng thừa hoặc ký tự dấu khác vẫn có thể khiến một giá trị không khớp. Có thể chuẩn hóa bằng `TRIM`/`CLEAN` sau khi đã giữ lại giá trị gốc để truy vết.

### 5.5. Kiểm tra doanh thu

Tại `M2`:

```gs
=IF(F2="","MISSING_AMOUNT",IF(NOT(ISNUMBER(F2)),"NOT_NUMERIC",IF(F2<0,"NEGATIVE_AMOUNT","OK")))
```

`0` được chấp nhận vì là **số không âm** theo giả định. Chuỗi `abc` bị đánh dấu `NOT_NUMERIC`. Nếu doanh thu âm có thể hợp lệ do điều chỉnh/hoàn tiền, phải thiết kế **quy tắc và loại giao dịch riêng** thay vì dùng điều kiện `>=0` một cách máy móc.

### 5.6. Trạng thái toàn dòng

Tại `N2`:

```gs
=IF(AND(H2="OK",I2="OK",J2="OK",K2="OK",L2="OK",M2="OK"),"ACCEPT","REVIEW")
```

Kéo công thức kiểm tra xuống hết dữ liệu. Chỉ những dòng có tất cả trạng thái bắt buộc `OK` mới được đưa vào `Accepted`. Các lỗi có thể **đồng thời xuất hiện trên một dòng**; ví dụ ORD-006 có thể bị gắn ba lỗi email, kênh và số tiền. Do đó, số lỗi theo từng cột không được cộng lại rồi gọi là số dòng lỗi duy nhất.

Nếu locale của spreadsheet dùng dấu chấm phẩy để ngăn đối số, đổi dấu phẩy trong công thức thành `;`. Tên hàm có thể hiển thị theo ngôn ngữ cài đặt, nhưng ý nghĩa logic không đổi.

## 6. Kết quả đối soát của bộ dữ liệu CSV

Với các công thức trên, kết quả dự kiến:

| Kiểm soát | Kết quả | Diễn giải |
| --- | ---: | --- |
| Tổng dòng nhập | **6** | Sáu bản ghi từ CSV |
| Số `OrderID` duy nhất | **5** | ORD-002 chỉ tính một khóa duy nhất |
| Dòng bị đánh dấu trùng ID | **2** | Cả hai dòng ORD-002 |
| Dòng có vùng ngoài danh mục | **1** | ORD-004 |
| Dòng có email sai | **1** | ORD-006 |
| Dòng có kênh ngoài danh mục | **1** | ORD-006 |
| Dòng có doanh thu không phải số | **1** | ORD-006 |
| Dòng được ACCEPT | **2** | ORD-001 và ORD-003 |
| Doanh thu của dòng ACCEPT | **450.000 VND** | 450.000 + 0 |

Các công thức tổng hợp minh họa (đặt ở tab `AuditSummary`):

```gs
=COUNTA(CSV_Raw!A2:A)
=COUNTUNIQUE(FILTER(CSV_Raw!A2:A,CSV_Raw!A2:A<>""))
=COUNTIF(Audit!H2:H,"DUPLICATE_ID")
=COUNTIF(Audit!N2:N,"ACCEPT")
=SUMIF(Audit!N2:N,"ACCEPT",CSV_Raw!F2:F)
```

Kết quả lần lượt là **6**, **5**, **2**, **2** và **450.000 VND**. Đặt tên vùng tham chiếu chính xác theo bố cục thực tế của workbook; nếu dữ liệu gốc được đưa vào tab khác, điều chỉnh tên sheet nhưng giữ nguyên nguyên tắc kiểm tra.

Tổng các giá trị doanh thu **dạng số** trong nguồn thô có thể là **2.420.000 VND** (450.000 + 700.000 + 0 + 520.000 + 750.000). Con số đó bao gồm các dòng có mã trùng hoặc vùng chưa hợp lệ; **không được coi là doanh thu đã chấp nhận**. Bảng `Accepted` chỉ chứa hai dòng hợp lệ theo quy tắc minh họa, tổng **450.000 VND**.

### 6.1. Đưa dòng ACCEPT vào vùng phân tích

Nếu tab `Audit` có dữ liệu A:N và cột N là `OverallStatus`, tab `Accepted` có thể dùng:

```gs
=FILTER(Audit!A2:N,Audit!N2:N="ACCEPT")
```

Tab `Review`:

```gs
=FILTER(Audit!A2:N,Audit!N2:N="REVIEW")
```

Nếu không có dòng phù hợp, `FILTER` có thể trả `#N/A` trong Google Sheets. Có thể bổ sung đối số `if_empty`, ví dụ:

```gs
=FILTER(Audit!A2:N,Audit!N2:N="ACCEPT","Không có dòng đạt kiểm tra")
```

Đây là thông báo **không có dòng**, không phải doanh thu bằng 0. Trước khi tạo PivotTable, hãy xác nhận `Accepted` có đúng header, kiểu dữ liệu và số dòng kỳ vọng.

## 7. Thu nhận phản hồi Google Forms

Google Forms phù hợp khi người dùng cần gửi thông tin qua biểu mẫu thay vì gửi tệp. Có thể dùng cho đăng ký, yêu cầu hỗ trợ, phản hồi dịch vụ, cập nhật giao dịch hoặc khảo sát. Khi biểu mẫu liên kết với Google Sheets, mỗi phản hồi được ghi thành một dòng trong bảng phản hồi.

### 7.1. Thiết kế biểu mẫu theo quy tắc dữ liệu

Ví dụ một Form nội bộ ghi nhận thông tin đơn:

| Câu hỏi | Loại câu hỏi gợi ý | Kiểm soát lúc nhập |
| --- | --- | --- |
| Mã đơn | Short answer, bắt buộc | Không để trống; định dạng mã theo quy ước |
| Email liên hệ | Thu thập email hoặc short answer | Kiểm tra định dạng email |
| Vùng | Dropdown | Bắc, Nam, Miền Trung |
| Kênh | Dropdown | WEB, STORE |
| Doanh thu thuần (VND) | Short answer | Response validation: số, lớn hơn hoặc bằng 0 nếu 0 hợp lệ |
| Ghi chú | Paragraph, tùy chọn | Không dùng làm khóa giao dịch |

Đối với khảo sát, thêm câu hỏi đánh giá có thang rõ ràng (ví dụ **1–5**) và kiểm tra giá trị nằm trong phạm vi. Đừng dùng một câu hỏi text tự do cho trường cần phân loại chuẩn như vùng hoặc kênh.

**Google Forms validation** giúp ngăn một số lỗi ngay lúc người dùng gửi:

- Đánh dấu **Required** cho trường bắt buộc.
- Dùng **Dropdown** cho giá trị từ danh mục cố định.
- Dùng **Response validation** cho số, độ dài, mẫu text hoặc phạm vi theo khả năng của loại câu hỏi.
- Dùng thu thập email hoặc xác thực định dạng email khi biểu mẫu cần email.

Form không tự bảo đảm **không có hai phản hồi cho cùng một OrderID**. Quy tắc duy nhất theo nhiều phản hồi phải kiểm tra trong Sheets hoặc hệ thống nghiệp vụ.

### 7.2. Liên kết Form với Google Sheets

1. Mở biểu mẫu, chọn tab **Responses**.
2. Chọn biểu tượng **Link to Sheets** (biểu tượng Google Sheets).
3. Tạo spreadsheet mới hoặc chọn spreadsheet đích theo quy trình nhóm.
4. Mở spreadsheet liên kết và xác nhận tab phản hồi, thường có tên như `Form Responses 1`.
5. Kiểm tra cột **Timestamp** và các header câu hỏi; gửi thử một phản hồi để xác nhận dữ liệu vào đúng cột.

Tên sheet, nhãn nút và vị trí có thể thay đổi theo giao diện Forms. Nếu thay đổi câu hỏi sau khi đã thu thập phản hồi, kiểm tra xem header/cột mới đã xuất hiện và schema của báo cáo có cần cập nhật không.

### 7.3. Giữ tab phản hồi gốc ổn định

Tab Forms là **nguồn dữ liệu đầu vào**. Nên:

- Giữ nguyên header và cấu trúc cột do Forms tạo.
- Không thêm các cột công thức nghiệp vụ hoặc chỉnh tay các phản hồi gốc vào giữa vùng Forms quản lý.
- Không xóa dòng phản hồi để giải quyết trùng; dùng cột trạng thái trong tab phân tích và lưu lý do loại.
- Không sắp xếp thủ công tab phản hồi đang nhận dữ liệu; dùng Filter view hoặc một tab `Audit`/`Analysis` riêng để sắp xếp và lọc.
- Khi thay đổi câu hỏi, kiểm tra header mới và cập nhật quy tắc kiểm tra tương ứng.

Có thể dùng công thức hoặc `QUERY`/`FILTER` ở tab phân tích để đọc dữ liệu từ tab phản hồi. Cần kiểm tra công thức có mở rộng khi Form thêm phản hồi mới và không đưa header vào vùng dữ liệu.

### 7.4. Kiểm tra phản hồi lặp theo đúng nghiệp vụ

Một email gửi Form hai lần không nhất thiết là lỗi: có thể người đó gửi hai yêu cầu khác nhau. Ngược lại, nếu quy trình quy định **mỗi đơn chỉ được phản hồi một lần**, khóa cần kiểm tra là `OrderID` hoặc `OrderID + SurveyType`, không phải email đơn thuần.

Ví dụ nếu `OrderID` nằm ở cột C của tab `Form Responses 1`, tại tab phân tích có thể kiểm tra:

```gs
=IF(C2="","MISSING_ORDER_ID",IF(COUNTIF('Form Responses 1'!$C$2:$C,C2)>1,"REVIEW_DUPLICATE","OK"))
```

Công thức chỉ đánh dấu **cần xem xét**. Người phụ trách cần xác định hai lần gửi là gửi lại do lỗi, bản sửa, hay hai phản hồi hợp lệ. Không tự động xóa phản hồi cũ hoặc giữ phản hồi mới nhất nếu chưa có chính sách.

## 8. Google Sheets Data validation: kiểm soát nhập thủ công và vùng staging

Data validation của Sheets giúp giới hạn giá trị khi người dùng nhập hoặc chỉnh sửa trực tiếp. Nó bổ sung cho kiểm tra bằng công thức, nhưng **không nên coi là lớp duy nhất** cho dữ liệu nhập từ CSV hoặc Forms. Dữ liệu nhập theo lô/được hệ thống ghi vào sheet vẫn phải được rà soát bằng công thức và quy tắc nghiệp vụ.

### 8.1. Tạo dropdown theo danh mục

Để kiểm tra vùng:

1. Chọn vùng ô cần nhập, ví dụ `D2:D`.
2. Mở **Data → Data validation → Add rule**.
3. Chọn tiêu chí **Dropdown (from a range)** và chỉ đến `DimRegion!A2:A`.
4. Chọn hành vi khi giá trị không hợp lệ: **Reject input** nếu phải bắt buộc theo danh mục, hoặc **Show warning** nếu có lý do cho phép ngoại lệ.
5. Lưu quy tắc và thử nhập một giá trị ngoài danh mục.

Lặp lại cho kênh với `DimChannel!A2:A`. Khi danh mục được cập nhật, vùng tham chiếu và quy tắc phải được duy trì cùng chủ sở hữu.

### 8.2. Quy tắc số, ngày và email

| Trường | Quy tắc gợi ý | Lưu ý |
| --- | --- | --- |
| `NetRevenueVND` | Number ≥ 0 | Nếu điều chỉnh âm hợp lệ, dùng trường loại giao dịch và quy tắc riêng |
| `SubmittedAt` | Date is valid / nằm trong khoảng kỳ cho phép | Kiểm tra cả timezone và nguồn |
| `Email` | Text is valid email nếu có tiêu chí hỗ trợ, hoặc công thức kiểm tra | Cú pháp đúng không chứng minh email tồn tại |
| `Rating` | Number between 1 and 5 | Dùng cho khảo sát có thang 1–5 |
| `Region`, `Channel` | Dropdown từ danh mục | Giảm lỗi gõ khác nhau |

### 8.3. Reject input hay Show warning?

- **Reject input:** ngăn người nhập lưu giá trị không thỏa quy tắc. Phù hợp với trường bắt buộc có danh mục hoặc phạm vi số rõ.
- **Show warning:** cho phép giữ giá trị nhưng báo rằng nó không theo quy tắc. Phù hợp khi cần nhận ngoại lệ có kiểm soát hoặc dữ liệu đang được điều tra.

Không chọn Show warning chỉ để người dùng dễ nhập nếu trường đó quyết định phân nhóm KPI. Ngược lại, không chặn cứng một giá trị mới hợp lệ nếu danh mục chưa được cập nhật; cần có quy trình yêu cầu bổ sung danh mục và người phê duyệt.

## 9. Chuẩn hóa dữ liệu mà vẫn giữ khả năng truy vết

### 9.1. Không ghi đè giá trị gốc

Giữ cột gốc như `Region_Raw`, `Channel_Raw`, `SubmittedAt_Raw` và tạo cột chuẩn hóa riêng nếu cần. Ví dụ:

```gs
=TRIM(D2)
```

`TRIM` loại khoảng trắng thừa ở đầu/cuối và thu gọn nhiều khoảng trắng liên tiếp. Nhưng nó **không tự sửa mọi lỗi chính tả, dấu tiếng Việt hoặc mã nghiệp vụ**. Với giá trị `Trung Bộ`, phải hỏi chủ danh mục có được ánh xạ sang `Miền Trung` hay không; không suy đoán.

### 9.2. Chuẩn hóa email và mã

Có thể dùng `LOWER` để tạo khóa so sánh email không phân biệt chữ hoa/thường:

```gs
=LOWER(TRIM(C2))
```

Không dùng cùng một quy tắc cho mọi mã: mã sản phẩm hoặc mã giao dịch có thể phân biệt chữ hoa/thường, có số 0 đầu hoặc ký tự đặc biệt. Giữ giá trị nguồn và xác nhận quy tắc trước khi chuyển kiểu.

### 9.3. Số và ngày lưu dưới dạng text

Nếu cột doanh thu là text, `SUM` có thể bỏ qua các chuỗi không phải số và làm tổng thấp hơn mà không báo lỗi dễ nhận biết. Dùng `ISNUMBER` để kiểm tra từng ô; chuyển đổi bằng `VALUE` chỉ khi biết định dạng và dấu phân cách. Tương tự, chuyển timestamp bằng `DATEVALUE`/`TIMEVALUE` cần biết format nguồn và locale; luôn so kết quả với thời điểm ban đầu.

Không đổi `abc` thành 0 hoặc ô ngày sai thành ngày mặc định để tránh lỗi. Hãy gắn trạng thái **NOT_NUMERIC**, **INVALID_DATE** và đưa dòng vào Review.

## 10. Tạo bảng Accepted, Review và chỉ số chất lượng

Một dashboard vận hành nên cho biết cả **kết quả kinh doanh** lẫn **độ tin cậy của dữ liệu**.

### 10.1. Các chỉ số chất lượng tối thiểu

| Chỉ số | Công thức khái niệm | Dùng để |
| --- | --- | --- |
| Số dòng nhận | Đếm dòng nguồn có khóa | Đối chiếu khối lượng tệp/Form |
| Số khóa duy nhất | Đếm ID khác nhau sau khi bỏ rỗng | Phát hiện trùng ở grain đã chọn |
| Số dòng trùng | Đếm dòng có ID lặp | Xác định phạm vi cần phân xử |
| Số dòng thiếu trường | Đếm `MISSING_*` theo cột | Biết trường nào đang thiếu |
| Tỷ lệ chấp nhận | Dòng ACCEPT / tổng dòng hợp lệ để xét | Đo độ sẵn sàng phân tích |
| Doanh thu ACCEPT | Tổng doanh thu chỉ từ dòng ACCEPT | KPI có phạm vi dữ liệu được xác nhận |
| Doanh thu REVIEW | Tổng số tiền số thuộc dòng cần xem | Theo dõi mức ảnh hưởng tài chính |

Trong ví dụ CSV:

- 6 dòng nhận; 5 `OrderID` duy nhất; 2 dòng bị đánh dấu trùng.
- 2 dòng ACCEPT; 4 dòng REVIEW.
- 450.000 VND doanh thu ACCEPT.
- 1.970.000 VND giá trị số thuộc dòng REVIEW (700.000 + 520.000 + 750.000). Dòng ORD-006 không được cộng vì `abc` không phải số.

Các loại lỗi có thể **chồng lấn**. Một dòng REVIEW có thể vừa sai email, vừa sai kênh, vừa sai số tiền; đếm lỗi theo cột không phải đếm số dòng REVIEW.

### 10.2. Phân biệt thiếu dữ liệu với số 0

Trong ví dụ, ORD-003 có doanh thu **0 VND hợp lệ**. Nó vẫn có thể được ACCEPT nếu các trường khác đúng. Nếu doanh thu trống hoặc là `abc`, trạng thái phải là **MISSING_AMOUNT** hoặc **NOT_NUMERIC**. Không dùng `IFERROR(...,0)` để biến lỗi nhập thành doanh thu 0.

### 10.3. Khi nào một dòng được chuyển từ Review sang Accepted?

Chỉ sau khi có một trong các bằng chứng phù hợp:

- Mã trùng được chủ dữ liệu xác định bản ghi chính thức hoặc sửa khóa theo hệ thống nguồn.
- Giá trị vùng/kênh được đối chiếu với danh mục chuẩn.
- Email được xác minh/sửa theo quy trình phù hợp với mục đích sử dụng.
- Số tiền được đối chiếu với hệ thống nguồn và lưu dưới kiểu số đúng.
- Timestamp được chuyển đúng múi giờ và kỳ, không chỉ thay định dạng hiển thị.

Ghi lại **người xác minh, thời điểm, lý do, giá trị trước/sau** khi thay đổi dữ liệu. Không tự động cập nhật bản ghi gốc bằng cách đoán.

## 11. Làm mới dữ liệu và kiểm tra schema theo từng lần nhận

### 11.1. CSV định kỳ

Khi mỗi ngày hoặc mỗi tháng nhận một tệp mới:

1. Đưa tệp vào tab/raw hoặc workbook theo tên kỳ và nguồn có thể truy vết.
2. So sánh header với hợp đồng cột đã duyệt; phát hiện cột bị thêm, xóa, đổi tên hoặc đổi thứ tự.
3. Kiểm tra delimiter, encoding, số dòng, kiểu ngày, đơn vị và khóa.
4. Chạy lại bộ kiểm tra và đối chiếu tổng với hệ thống nguồn.
5. Chỉ thay dữ liệu trong Accepted khi đạt tiêu chí; lưu Review và báo chủ dữ liệu nếu có ngoại lệ.

Không nối thêm CSV mới bằng cách dán vào dưới bảng cũ nếu chưa kiểm tra **kỳ trùng**. Một tệp gửi lại có thể chứa toàn bộ kỳ cũ; nếu append hai lần, doanh thu và số dòng sẽ bị nhân đôi.

### 11.2. Google Forms

Forms ghi nhận phản hồi mới theo thời gian. Sau khi thêm câu hỏi hoặc thay đổi lựa chọn:

- Kiểm tra header mới và thứ tự cột trong tab phản hồi.
- Cập nhật danh mục, công thức audit và báo cáo phân tích.
- Gửi thử một phản hồi để kiểm tra luồng từ Form tới Sheets.
- Kiểm tra phản hồi trùng theo khóa nghiệp vụ, không tự xóa chỉ vì cùng email.
- Xác nhận quyền truy cập spreadsheet; người chỉ cần xem dashboard không nhất thiết phải có quyền xem dữ liệu phản hồi chi tiết.

### 11.3. Độ mới và trạng thái hoàn tất

Một bảng có dữ liệu mới nhất lúc 10:00 không có nghĩa nguồn đã nạp đầy đủ đến 10:00. Nên theo dõi riêng:

| Trường | Ý nghĩa |
| --- | --- |
| `source_period` | Kỳ nghiệp vụ của dữ liệu |
| `data_as_of` | Nguồn bao phủ đến thời điểm nào |
| `last_refresh_at` | Lần làm mới gần nhất |
| `coverage_status` | COMPLETE / INCOMPLETE |
| `validation_status` | ACCEPT / REVIEW |
| `schema_version` | Phiên bản cấu trúc cột |

Không công bố số cuối kỳ nếu `coverage_status=INCOMPLETE`, dù tất cả dòng đã nhận đều ACCEPT. **Độ đầy đủ của nguồn** và **tính hợp lệ của các dòng đã nhận** là hai điều kiện độc lập.

## 12. Bài thực hành và phần tự đối chiếu

**Tình huống độc lập:** Một nhóm vận hành dùng Google Forms để nhận yêu cầu hỗ trợ. Mỗi phản hồi cần một mã ticket duy nhất trong đợt khảo sát; dữ liệu được liên kết với Google Sheets. Thang đánh giá là 1–5, email bắt buộc, vùng và kênh theo danh mục. Các dòng dưới đây là dữ liệu giả định.

| Timestamp | Email | TicketID | Region | Channel | Rating |
| --- | --- | --- | --- | --- | ---: |
| 2026-12-01 08:10 | ha@example.com | T-001 | Bắc | WEB | 5 |
| 2026-12-01 09:20 | nam@example.com | T-002 | Nam | STORE | 4 |
| 2026-12-01 10:15 | lan@example.com | T-003 | Bắc | WEB | 6 |
| 2026-12-01 11:05 | minh@example.com | T-004 | Trung Bộ | WEB | 3 |
| 2026-12-01 12:00 | nam@example.com | T-002 | Nam | STORE | 4 |
| 2026-12-01 13:30 | sai-email | T-006 | Bắc | MOBILE | *(trống)* |

Danh mục vùng hợp lệ: **Bắc, Nam, Miền Trung**. Danh mục kênh hợp lệ: **WEB, STORE**. Quy tắc nghiệp vụ của bài tập: mỗi TicketID chỉ có **một phản hồi được chấp nhận** trong đợt khảo sát.

**Yêu cầu:**

1. Thiết kế Google Form gồm TicketID, email, vùng, kênh và Rating; nêu câu hỏi nào bắt buộc, câu hỏi nào dùng dropdown và cách giới hạn Rating từ 1 đến 5.
2. Mô tả cách liên kết Form với Sheets và cách giữ tab phản hồi gốc ổn định.
3. Viết các công thức kiểm tra TicketID trùng, email, danh mục vùng/kênh và Rating có số trong khoảng 1–5.
4. Tính số phản hồi nhận, số TicketID duy nhất, số dòng trùng, số dòng ACCEPT và số dòng REVIEW.
5. Giải thích vì sao không thể coi phản hồi thứ hai của T-002 là hợp lệ chỉ vì email và rating giống phản hồi đầu.
6. Nêu ba kiểm thử cần chạy sau khi Form thêm một câu hỏi mới.

### 12.1. Phần tự đối chiếu

- Có **6 phản hồi**, **5 TicketID duy nhất**. Hai dòng T-002 bị đánh dấu trùng theo quy tắc mỗi ticket một phản hồi.
- T-003 có Rating **6**, ngoài phạm vi 1–5; T-004 có vùng **Trung Bộ** không thuộc danh mục; T-006 có email sai, kênh MOBILE không hợp lệ và Rating trống.
- Chỉ **T-001 và T-002 (dòng đầu nếu đã xác minh bản ghi chính thức)** có thể được chấp nhận sau khi xử lý quy tắc trùng; nếu chưa có bằng chứng xác định bản ghi chính thức của T-002, cả hai dòng T-002 phải ở REVIEW. Với chính sách nghiêm ngặt **không tự chọn bản trùng**, số ACCEPT chắc chắn hiện tại là **1**, số REVIEW là **5**.
- `COUNTUNIQUE` sau khi bỏ TicketID trống trả **5**; `COUNTIF` với cột trạng thái trùng trả **2** dòng. Đếm lỗi theo cột có thể lớn hơn số dòng REVIEW vì T-006 có nhiều lỗi cùng lúc.
- Khi thêm câu hỏi mới, kiểm tra header/cột mới trong tab phản hồi, cập nhật tham chiếu/công thức audit và gửi một phản hồi thử để xác nhận trường mới không làm lệch mapping hoặc dashboard.

**Ghi nhớ:** CSV và Google Forms là hai cách thu nhận dữ liệu, nhưng đều cần **kiểm tra sau khi nhận**. Hãy giữ nguồn gốc, xác định khóa và kiểu dữ liệu, dùng danh mục cùng quy tắc xác thực, tách ACCEPT khỏi REVIEW và đối soát số dòng/giá trị trước khi đưa vào dashboard. Một biểu mẫu có trường bắt buộc hoặc một tệp CSV nhập thành công vẫn chưa chứng minh dữ liệu đã đầy đủ và hợp lệ để ra quyết định kinh doanh.
