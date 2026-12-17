# Kiểm tra thông tin kết nối khi chuyển truy vấn từ máy cá nhân sang môi trường dùng chung

Một truy vấn Power Query có thể làm mới thành công trên máy của người tạo nhưng thất bại khi chuyển workbook cho đồng nghiệp hoặc đưa mô hình lên Power BI Service. Nguyên nhân thường không nằm ở phép biến đổi dữ liệu mà ở **thông tin kết nối**: đường dẫn tệp chỉ tồn tại trên máy cá nhân, tài khoản không có quyền đọc nguồn, thông tin xác thực chưa được cấu hình ở môi trường mới, mức bảo mật dữ liệu không phù hợp hoặc gateway không truy cập được thư mục dùng chung.

Khi chuyển truy vấn, cần xem nguồn dữ liệu, đường dẫn, danh tính truy cập, quyền, privacy level và hạ tầng refresh như một phần của thiết kế. Chỉ sửa chuỗi đường dẫn rồi bấm Refresh All chưa đủ để bảo đảm người khác hoặc dịch vụ có thể làm mới dữ liệu.

Bài học thuộc chương **Làm mới truy vấn Power Query** của mô-đun **BUSINESS_INTELLIGENCE**. Nội dung tập trung vào việc kiểm tra và chuyển thông tin kết nối từ máy cá nhân sang môi trường nhóm, workbook dùng chung hoặc Power BI Service.

Sau bài học, người học có thể:

1. Kiểm kê nguồn dữ liệu và các kết nối mà truy vấn đang sử dụng.
2. Nhận diện đường dẫn cá nhân không thể dùng chung và chọn vị trí nguồn phù hợp.
3. Chuyển kết nối sang UNC, SharePoint/OneDrive for Business hoặc cơ sở dữ liệu dùng chung.
4. Dùng parameters để quản lý đường dẫn và cấu hình theo môi trường.
5. Phân biệt quyền truy cập tệp với thông tin xác thực của Power Query.
6. Cấu hình credentials và privacy levels phù hợp.
7. Xác định khi nào cần on-premises data gateway.
8. Kiểm thử refresh ở Desktop, workbook chia sẻ và Power BI Service trước khi phát hành.

## 1. Thông tin kết nối gồm những gì?

Một kết nối Power Query không chỉ là tên tệp hoặc URL. Khi chuyển sang môi trường dùng chung, cần kiểm tra ít nhất các thành phần sau:

| Thành phần | Ví dụ | Câu hỏi cần trả lời |
|---|---|---|
| **Connector** | Folder, Excel Workbook, SharePoint Folder, SQL Server, Web | Truy vấn đang dùng connector nào? |
| **Source location** | C:\Users\An\Documents\Sales.xlsx | Địa chỉ có tồn tại ở máy hoặc môi trường refresh mới không? |
| **Object** | Sheet, Excel Table, database, view | Tên bảng/sheet có ổn định không? |
| **Identity** | Tài khoản Windows, Organizational Account, OAuth | Truy vấn chạy dưới danh tính nào? |
| **Credentials** | Windows, Basic, Organizational Account, OAuth2 | Thông tin xác thực đã được cấp ở đúng môi trường chưa? |
| **Permissions** | Quyền đọc thư mục, tệp, database | Tài khoản refresh có quyền đọc mọi nguồn không? |
| **Privacy level** | Private, Organizational, Public | Power Query được phép kết hợp nguồn theo chính sách nào? |
| **Gateway/runtime** | Power BI Desktop, Power BI Service, on-premises gateway | Thành phần thực thi có truy cập được nguồn không? |
| **Refresh policy** | Refresh thủ công, lịch, incremental refresh | Ai hoặc dịch vụ nào sẽ làm mới, theo lịch nào? |

Các thành phần này liên quan nhưng không thay thế cho nhau. Ví dụ, một người có thể mở được file bằng File Explorer nhưng Power BI Service vẫn không refresh được vì chưa có gateway hoặc credentials cho data source.

### 1.1. Phân biệt ba lớp thường bị nhầm

**Đường dẫn nguồn** trả lời câu hỏi dữ liệu nằm ở đâu. Ví dụ C:\Users\An\Desktop\Sales.xlsx hoặc \\FS01\BI\Sales\Sales.xlsx.

**Quyền truy cập** trả lời câu hỏi tài khoản có được phép đọc nguồn không. Ví dụ tài khoản miền có quyền Read trên thư mục chia sẻ hoặc tài khoản Microsoft 365 có quyền truy cập site SharePoint.

**Credentials trong Power Query** là thông tin xác thực mà ứng dụng/dịch vụ sử dụng khi kết nối. Credentials có thể được lưu theo người dùng hoặc được cấu hình riêng trong Power BI Service/Gateway. Có quyền trên file nhưng credentials sai vẫn gây lỗi; credentials đúng nhưng tài khoản không có quyền cũng không đọc được dữ liệu.

### 1.2. Desktop refresh thành công không chứng minh môi trường dùng chung đã sẵn sàng

Power BI Desktop chạy dưới phiên đăng nhập của người đang mở ứng dụng. Tài khoản Windows của người đó có thể truy cập ổ đĩa, thư mục mạng và nguồn dữ liệu đã được xác thực trước.

Power BI Service chạy trong môi trường dịch vụ. Nếu nguồn là file nội bộ, Service thường cần gateway có thể truy cập file; nếu nguồn là SharePoint Online, Service cần credentials hợp lệ cho tài khoản tổ chức. Workbook mở trên máy khác lại có thể sử dụng danh tính và quyền của người dùng khác.

Vì vậy, sau khi chuyển truy vấn, cần thử refresh từ đúng môi trường đích hoặc một tài khoản đại diện có quyền tương đương môi trường vận hành.

## 2. Kiểm kê các nguồn trước khi chuyển

Trước khi sửa truy vấn, lập danh sách toàn bộ nguồn dữ liệu và các query phụ thuộc. Một workbook có thể có nhiều query, query tham chiếu query khác, parameter, function hoặc kết nối ẩn trong Data Model.

### 2.1. Xem Data Source Settings

Trong Power BI Desktop, mở **File → Options and settings → Data source settings**. Trong Excel, mở **Data → Get Data → Data Source Settings** (tên lệnh có thể khác theo phiên bản).

Tùy phiên bản, có thể xem các nguồn trong workbook hiện tại hoặc các nguồn đã được lưu cho người dùng hiện tại.

Kiểm tra:

- Địa chỉ nguồn (path, URL, server và database).
- Connector và loại nguồn.
- Credentials/permissions đã được lưu.
- Privacy level.
- Các nguồn không còn được sử dụng.
- Nguồn có đường dẫn hoặc tên máy cá nhân hay không.

Data Source Settings giúp xem và quản lý quyền/credentials của nguồn, nhưng không tự liệt kê đầy đủ mọi phụ thuộc nghiệp vụ trong M code. Cần kết hợp với **Power Query Editor → View → Query Dependencies** và kiểm tra bước Source của từng query.

### 2.2. Lập bảng inventory

Ví dụ workbook BI_Sales có bốn nguồn:

| Query | Connector | Source hiện tại | Môi trường mới dự kiến |
|---|---|---|---|
| qSalesFolder | Folder | C:\Users\An\Documents\SalesMonthly | \\FS01\BI\SalesMonthly |
| qProductMap | Excel Workbook | C:\Users\An\Desktop\ProductMap.xlsx | SharePoint site của nhóm |
| qTargets | Excel.CurrentWorkbook | Bảng Targets trong workbook báo cáo | Giữ trong workbook nếu phù hợp |
| qERP | SQL Server | localhost; SalesDB | SQLBI01.contoso.local; SalesDB |

Đây là dữ liệu minh họa. Trong triển khai thực tế, ghi thêm owner, người phê duyệt, quyền cần có, lịch refresh và mức độ quan trọng của từng nguồn.

### 2.3. Kiểm tra Source step trong M code

Mỗi query thường có bước Source đầu tiên. Ví dụ:

~~~powerquery
let
    Source = Excel.Workbook(
        File.Contents("C:\Users\An\Desktop\Sales.xlsx"),
        null,
        true
    ),
    Sales = Source{[Item="tblSales", Kind="Table"]}[Data]
in
    Sales
~~~

Đường dẫn tuyệt đối gắn với hồ sơ người tạo. Khi chuyển workbook sang máy khác, thư mục C:\Users\An\Desktop có thể không tồn tại hoặc chứa dữ liệu khác.

Với Folder:

~~~powerquery
let
    Source = Folder.Files("C:\Users\An\Documents\MonthlyReports")
in
    Source
~~~

Với SQL Server:

~~~powerquery
let
    Source = Sql.Database("localhost", "SalesDB"),
    Sales = Source{[Schema="dbo", Item="FactSales"]}[Data]
in
    Sales
~~~

localhost trỏ tới chính máy đang chạy query. Trên máy của đồng nghiệp hoặc gateway server, nó có thể trỏ tới một máy khác và gây lỗi hoặc đọc nhầm database. Nên dùng tên máy chủ/database ổn định do quản trị dữ liệu cung cấp.

### 2.4. Tìm nguồn hardcode trong toàn bộ query

Các dấu hiệu cần rà soát:

- C:\Users\..., C:\Documents and Settings\..., Desktop, Downloads.
- Ký tự ổ đĩa như D:\, E:\ chỉ tồn tại trên một máy.
- localhost, tên máy cá nhân hoặc địa chỉ IP thay đổi.
- URL chứa tên tài khoản cá nhân hoặc đường dẫn chia sẻ riêng.
- Token, mật khẩu hoặc API key viết trực tiếp trong M.
- Function tạo URL/path động từ nhiều chuỗi.
- Query phụ thuộc vào workbook khác đang lưu ở thư mục cá nhân.

Không phải mọi đường dẫn tuyệt đối đều sai. Một UNC path hoặc SharePoint site URL có thể là địa chỉ dùng chung ổn định; điều cần kiểm tra là **môi trường refresh có thể truy cập địa chỉ đó bằng danh tính hợp lệ hay không**.

## 3. Chọn vị trí nguồn phù hợp cho nhóm

Chọn vị trí theo cách dữ liệu được quản lý, quyền truy cập, hạ tầng và nơi refresh chạy. Không nên chọn chỉ vì người tạo có thể mở được nguồn.

### 3.1. Thư mục mạng dùng chung (UNC path)

Ví dụ: **\\FS01\BI\SalesMonthly**

Ưu điểm:

- Một đường dẫn chung cho máy người dùng trong mạng tổ chức.
- Có thể quản lý quyền đọc/ghi ở cấp thư mục.
- Phù hợp với file nội bộ và quy trình có file server.
- On-premises data gateway có thể đọc nguồn nếu gateway server nằm trong mạng và tài khoản dịch vụ có quyền.

Yêu cầu:

- Dùng UNC path thay cho ổ đĩa ánh xạ như Z:\SalesMonthly; ổ đĩa map của người dùng có thể không tồn tại trong phiên chạy dịch vụ.
- Máy chạy refresh phải truy cập được file server.
- Tài khoản dùng bởi gateway phải có quyền đọc thư mục và file.
- DNS, firewall, VPN và chính sách mạng phải cho phép kết nối.

Không dùng đường dẫn dạng \\An-Laptop\Users\An\Desktop làm nguồn nhóm. Địa chỉ đó vẫn phụ thuộc máy cá nhân và máy có thể tắt hoặc rời mạng.

### 3.2. SharePoint Online hoặc OneDrive for Business

Đối với nhóm làm việc trên Microsoft 365, SharePoint document library thường phù hợp hơn đường dẫn đồng bộ cục bộ trên máy.

Ví dụ nguồn dùng SharePoint Folder:

~~~powerquery
let
    SiteUrl = "https://contoso.sharepoint.com/sites/BI",
    Source = SharePoint.Files(
        SiteUrl,
        [ApiVersion = 15]
    ),
    TargetFolder = Table.SelectRows(
        Source,
        each Text.StartsWith(
            [Folder Path],
            SiteUrl & "/Shared Documents/SalesMonthly/"
        )
    ),
    TargetFile = Table.SelectRows(
        TargetFolder,
        each [Name] = "Sales_2026-11.xlsx"
    )
in
    TargetFile
~~~

Cần thay contoso, site và thư mục bằng địa chỉ do tổ chức cung cấp. Cấu trúc URL thư viện có thể khác theo site/ngôn ngữ; kiểm tra giá trị Folder Path thực tế từ connector trước khi lọc.

Lưu ý:

- Kết nối bằng URL site SharePoint, không dùng đường dẫn sync kiểu C:\Users\An\Contoso\BI - Documents\...
- Chọn đúng Organizational Account khi được yêu cầu xác thực.
- Tài khoản refresh phải có quyền đọc site, library và file.
- Nếu dùng SharePoint.Files, lọc Folder Path, Name và extension để tránh lấy file ở thư mục con hoặc file không thuộc kỳ.
- Với OneDrive for Business, file thường được lưu trong SharePoint của tổ chức; dùng connector/URL tổ chức phù hợp, không dựa vào thư mục sync cục bộ.

Không chia sẻ link có quyền cá nhân hoặc link tạm thời làm cấu hình nguồn lâu dài nếu tổ chức cần quyền truy cập ổn định.

### 3.3. SQL Server hoặc nguồn dữ liệu tập trung

Với nguồn database, dùng server và database do quản trị dữ liệu quản lý:

~~~powerquery
let
    Source = Sql.Database(
        "SQLBI01.contoso.local",
        "SalesDB"
    ),
    FactSales = Source{[
        Schema = "dbo",
        Item = "FactSales"
    ]}[Data]
in
    FactSales
~~~

Trước khi chuyển:

- Xác minh server/database là môi trường DEV, TEST hay PROD.
- Xác định phương thức xác thực được tổ chức hỗ trợ.
- Cấp quyền tối thiểu cần thiết cho tài khoản refresh.
- Kiểm tra firewall, DNS, port và gateway nếu nguồn on-premises.
- Không dùng tài khoản cá nhân có quyền quản trị rộng làm tài khoản refresh sản xuất.

### 3.4. Chọn connector theo kiến trúc

| Nguồn | Lựa chọn phù hợp | Điểm cần kiểm tra |
|---|---|---|
| File nội bộ trên file server | Folder/Excel với UNC path | Gateway và quyền tài khoản dịch vụ |
| File nhóm trên Microsoft 365 | SharePoint Folder/SharePoint Online | Organizational Account, site permissions |
| OneDrive for Business | SharePoint/OneDrive connector phù hợp | Dùng URL tổ chức, không dùng sync path |
| SQL Server nội bộ | SQL Server connector | Gateway, server/database, credentials |
| Database cloud | Connector cloud tương ứng | Network allowlist, authentication, service support |
| API/Web | Web connector hoặc custom connector được duyệt | Authentication, privacy, dynamic source support |

## 4. Dùng parameter để tách cấu hình khỏi logic truy vấn

Một query có thể dùng cùng một logic biến đổi ở DEV, TEST và PROD nhưng đọc dữ liệu từ các vị trí khác nhau. Thay vì sửa đường dẫn trực tiếp trong nhiều query, tạo parameter để quản lý giá trị theo môi trường.

### 4.1. Tạo parameter trong Power Query

Trong Power Query Editor:

1. Chọn **Home → Manage Parameters → New Parameter**.
2. Tạo parameter kiểu Text.
3. Đặt tên có ý nghĩa, ví dụ pRootFolder hoặc pSalesFilePath.
4. Đặt giá trị hiện tại trỏ tới nguồn của môi trường đang làm việc.
5. Thay đường dẫn hardcode trong Source step bằng parameter.

Ví dụ:

| Parameter | DEV | TEST | PROD |
|---|---|---|---|
| pRootFolder | \\FS-DEV\BI\Sales | \\FS-TEST\BI\Sales | \\FS-PROD\BI\Sales |
| pReportMonth | 2026-11 | 2026-11 | 2026-11 |
| pSqlServer | SQLDEV | SQLTEST | SQLPROD |
| pDatabase | Sales_Dev | Sales_Test | Sales |

Tên server và thư mục chỉ là ví dụ. Giá trị PROD phải do quản trị dữ liệu xác nhận; không tự suy ra từ tên môi trường.

### 4.2. Dùng parameter cho Folder.Files

~~~powerquery
let
    Source = Folder.Files(pRootFolder),
    VisibleFiles = Table.SelectRows(
        Source,
        each [Attributes]?[Hidden]? <> true
    ),
    CurrentPeriod = Table.SelectRows(
        VisibleFiles,
        each Text.Contains([Name], pReportMonth)
    )
in
    CurrentPeriod
~~~

Khi chuyển từ DEV sang PROD, chỉ cập nhật pRootFolder và các parameter liên quan. Các bước lọc, làm sạch và tổng hợp được giữ nguyên.

Cần kiểm tra giá trị parameter không bị dùng nhầm: pRootFolder phải trỏ đúng thư mục nguồn, pReportMonth đúng kỳ, còn tên file phải được lọc theo quy ước đã duyệt.

### 4.3. Dùng parameter cho Excel.Workbook

~~~powerquery
let
    Source = Excel.Workbook(
        File.Contents(pSalesFilePath),
        null,
        true
    ),
    Sales = Source{[
        Item = "tblSales",
        Kind = "Table"
    ]}[Data]
in
    Sales
~~~

Với file nguồn duy nhất, pSalesFilePath giúp thay đổi địa chỉ mà không phải sửa toàn bộ query. Nếu nguồn đặt trên SharePoint, nên dùng connector SharePoint tương ứng thay vì lấy đường dẫn sync cục bộ rồi truyền vào File.Contents.

### 4.4. Dùng parameter cho SQL Server

~~~powerquery
let
    Source = Sql.Database(
        pSqlServer,
        pDatabase
    ),
    FactSales = Source{[
        Schema = "dbo",
        Item = "FactSales"
    ]}[Data]
in
    FactSales
~~~

Parameters giúp tách cấu hình, nhưng không tự cấp quyền hoặc tự tạo credentials. Sau khi thay pSqlServer, người vận hành vẫn phải cấu hình credentials và gateway phù hợp với server mới.

### 4.5. Tránh tạo nguồn động không được môi trường refresh hỗ trợ

Một số connector hoặc kiểu truy vấn có thể không được Power BI Service nhận diện là nguồn tĩnh nếu URL/path được tạo động bằng cách nối chuỗi, đọc từ bảng hoặc gọi function. Khi đó Desktop có thể refresh nhưng Service báo dynamic data source hoặc không cấu hình được credentials.

Nguyên tắc:

- Dùng connector chuẩn với địa chỉ gốc ổn định.
- Ưu tiên parameter cho server, database, site hoặc root folder.
- Giữ các bước lọc tên file/thư mục ở sau bước kết nối.
- Không tạo URL tùy ý theo từng dòng dữ liệu.
- Kiểm tra khả năng scheduled refresh của connector trong môi trường đích trước khi triển khai.
- Nếu connector không hỗ trợ dynamic source theo cách đang dùng, thiết kế lại bằng nguồn tĩnh, dataflow hoặc staging phù hợp.

Parameter không phải cách vượt qua mọi hạn chế dynamic data source. Phải kiểm tra connector và kiến trúc refresh cụ thể.

## 5. Quản lý credentials và quyền truy cập

### 5.1. Credentials thường được lưu theo môi trường/người dùng

Khi người tạo query kết nối lần đầu, Power Query có thể yêu cầu chọn phương thức xác thực và lưu thông tin xác thực. Thông tin này thường gắn với hồ sơ người dùng hoặc môi trường chạy; không nên giả định credentials sẽ đi cùng file PBIX hoặc workbook khi gửi cho người khác.

Khi chuyển sang máy khác hoặc Power BI Service:

- Người dùng mới có thể cần đăng nhập nguồn.
- Power BI Service cần credentials được cấu hình trong semantic model/dataset settings.
- Gateway data source có thể cần credentials riêng.
- Token OAuth có thể hết hạn hoặc bị thu hồi.
- Chính sách Conditional Access/MFA của tổ chức có thể ảnh hưởng cách xác thực.

Không ghi username/password, access token, client secret hoặc API key trực tiếp trong M code, Excel cell hay tài liệu chia sẻ. Dùng cơ chế quản lý credentials được connector/nền tảng hỗ trợ.

### 5.2. Chọn phương thức xác thực phù hợp

| Nguồn | Phương thức thường gặp | Lưu ý |
|---|---|---|
| File server Windows/UNC | Windows authentication | Tài khoản chạy refresh phải có quyền NTFS và share |
| SharePoint Online | Organizational Account/OAuth | Đăng nhập tài khoản tổ chức có quyền site |
| SQL Server nội bộ | Windows hoặc Database authentication theo chính sách | Gateway cần kết nối được server và tài khoản có quyền |
| Database cloud | OAuth, service principal hoặc phương thức được connector hỗ trợ | Cấu hình theo tài liệu connector và quản trị tenant |
| Web/API | Organizational/OAuth, API key hoặc custom authentication được duyệt | Không hardcode secret vào query |

Không phải connector nào cũng hỗ trợ mọi phương thức trong mọi môi trường. Xác minh loại authentication được hỗ trợ bởi phiên bản Power Query, Power BI Service và gateway đang dùng.

### 5.3. Data Source Settings trong Desktop

Trong Excel hoặc Power BI Desktop:

1. Mở **Data source settings**.
2. Chọn nguồn hiện tại.
3. Dùng **Change Source** nếu cần đổi địa chỉ nguồn và connector hỗ trợ.
4. Chọn **Edit Permissions** để xem credentials và privacy level.
5. Nếu credentials cũ không còn hợp lệ, cập nhật hoặc xóa quyền đã lưu rồi kết nối lại.
6. Refresh và xác nhận query dùng đúng tài khoản.

Các tùy chọn có thể khác theo connector/phiên bản. **Clear Permissions** sẽ xóa thông tin xác thực đã lưu cho nguồn được chọn; sau đó cần đăng nhập lại. Không xóa hàng loạt credentials nếu chưa biết các workbook/query khác đang phụ thuộc.

### 5.4. Quyền thư mục và quyền file

Với UNC path, tài khoản cần quyền ở cả hai lớp:

- **Share permission:** quyền chia sẻ mạng.
- **NTFS permission:** quyền trên thư mục/file của hệ thống tệp.

Quyền hiệu lực là kết quả của cấu hình hai lớp và các nhóm người dùng liên quan. Có thể kiểm tra được thư mục nhưng không đọc được file cụ thể nếu quyền NTFS bị hạn chế.

Với SharePoint, xác minh quyền site/library/file. Với SQL, cấp quyền SELECT tối thiểu trên schema/view cần thiết. Không cấp quyền Owner hoặc Administrator chỉ để query refresh được.

### 5.5. Không dùng tài khoản cá nhân làm nền tảng vận hành lâu dài

Nếu một báo cáo quan trọng chỉ refresh khi nhân viên A còn làm việc, quyền truy cập và lịch refresh đang phụ thuộc vào một cá nhân.

Với quy trình sản xuất, phối hợp quản trị dữ liệu để chọn tài khoản tổ chức hoặc danh tính dịch vụ được phê duyệt, xác định chủ sở hữu và quy trình gia hạn credentials. Không tự tạo tài khoản dùng chung hoặc chia sẻ mật khẩu trái chính sách.

## 6. Thiết lập Privacy Levels khi kết hợp nguồn

Power Query có thể kết hợp dữ liệu từ nhiều nguồn. Privacy levels giúp kiểm soát cách dữ liệu từ một nguồn được chuyển tới nguồn khác trong quá trình kết hợp và đánh giá query.

Các mức phổ biến:

| Mức | Ý nghĩa tổng quát | Ví dụ |
|---|---|---|
| **Public** | Dữ liệu công khai, không nhạy cảm | Dữ liệu mở đã công bố |
| **Organizational** | Dữ liệu nội bộ trong tổ chức | Danh mục sản phẩm hoặc doanh số nội bộ |
| **Private** | Dữ liệu cần giới hạn chia sẻ | Dữ liệu nhân sự, khách hàng hoặc tài chính nhạy cảm |

Chọn mức theo chính sách dữ liệu của tổ chức, không chọn chỉ để query chạy nhanh hơn.

### 6.1. Ví dụ kết hợp hai nguồn

Một query kết hợp:

- SalesDB: dữ liệu giao dịch nội bộ.
- PublicExchangeRates: tỷ giá công khai từ một website.

Nếu SalesDB được đánh dấu Organizational và website là Public, Power Query có thể áp dụng quy tắc privacy khi ghép hai nguồn. Mức privacy và cơ chế Formula Firewall có thể khiến query yêu cầu tách bước, buffer hoặc thay đổi cách kết hợp để tránh chuyển dữ liệu nội bộ ra nguồn có mức riêng tư thấp hơn.

Không tự đổi nguồn SalesDB thành Public để hết lỗi. Hãy xem nguồn nào thực sự chứa dữ liệu nhạy cảm, chọn mức đúng và thiết kế cách kết hợp phù hợp.

### 6.2. Cấu hình privacy level trong Desktop

1. Mở **Data source settings**.
2. Chọn nguồn dữ liệu.
3. Chọn **Edit Permissions**.
4. Chọn Privacy Level theo phân loại của tổ chức.
5. Lặp lại cho các nguồn có liên quan.
6. Refresh lại và kiểm tra thông báo Formula.Firewall nếu có.

Một số tùy chọn privacy nằm trong **Options → Privacy** hoặc phần thiết lập của workbook; tên và vị trí có thể khác theo phiên bản.

### 6.3. Vì sao không nên bỏ qua kiểm tra privacy?

Power Query có tùy chọn bỏ qua kiểm tra privacy trong một số môi trường Desktop. Đây không phải giải pháp mặc định cho production. Tắt kiểm tra có thể làm dữ liệu từ nguồn riêng tư được truyền sang nguồn khác trong quá trình truy vấn.

Nếu gặp Formula.Firewall:

- Kiểm tra privacy level của từng nguồn.
- Kiểm tra query nào đang tham chiếu query khác.
- Xem bước kết hợp nguồn và nguồn nào có thể nhận dữ liệu từ nguồn kia.
- Tách staging query hoặc thiết kế lại luồng kết hợp.
- Trao đổi với quản trị dữ liệu nếu cần thay đổi chính sách.

Chỉ sử dụng tùy chọn bỏ qua privacy khi tổ chức đã đánh giá rủi ro và phê duyệt rõ cho môi trường phù hợp.

## 7. On-premises data gateway và Power BI Service

### 7.1. Khi nào cần gateway?

Power BI Service chạy trên nền tảng đám mây. Nếu semantic model cần truy cập nguồn nằm trong mạng nội bộ, thường cần **on-premises data gateway** để tạo cầu nối an toàn giữa Service và nguồn dữ liệu.

Ví dụ thường cần gateway:

- File trên UNC path trong mạng công ty.
- SQL Server đặt tại trung tâm dữ liệu nội bộ.
- Một số nguồn on-premises khác được connector/gateway hỗ trợ.

Nguồn cloud như SharePoint Online hoặc database cloud thường có thể kết nối trực tiếp từ Service nếu connector và cấu hình hỗ trợ. Một số kiến trúc mạng riêng hoặc connector đặc thù vẫn cần gateway/VNet data gateway; cần kiểm tra theo nguồn thực tế.

### 7.2. Chọn Standard mode cho môi trường nhóm

Gateway có hai cách triển khai phổ biến:

- **Standard mode:** cài trên máy chủ hoặc máy ảo luôn hoạt động, dùng cho nhiều người dùng và nhiều semantic model.
- **Personal mode:** gắn với một người dùng và phù hợp một số tình huống cá nhân trên Power BI; không phải lựa chọn mặc định cho nền tảng nhóm.

Với báo cáo BI dùng chung, thường ưu tiên Standard mode do quản trị tập trung, hỗ trợ nhiều người dùng và có thể cấu hình cluster để tăng khả năng sẵn sàng.

### 7.3. Yêu cầu với máy chạy gateway

- Máy luôn hoạt động trong khung giờ refresh.
- Có kết nối mạng tới file server/database.
- Gateway được cập nhật và đăng ký với tenant đúng.
- Tài khoản Windows/credentials được cấu hình cho data source có quyền đọc nguồn cần thiết.
- DNS, firewall, port theo tài liệu gateway được cấu hình.
- Có người chịu trách nhiệm vận hành, cập nhật và giám sát.
- Nếu có cluster, các node có cấu hình mạng và quyền tương đương.

Không cài gateway trên laptop của nhân viên rồi xem đó là nền tảng refresh ổn định. Khi laptop tắt, ngủ, rời VPN hoặc người dùng đổi mật khẩu, lịch refresh có thể thất bại.

### 7.4. Đường dẫn file và tài khoản gateway

Với nguồn file trên mạng, nên dùng UNC path như:

**\\FS01\BI\SalesMonthly\Sales_2026-11.xlsx**

Thông tin xác thực Windows được cấu hình cho data source trong gateway phải có quyền đọc cả share và NTFS. Máy chạy gateway cũng phải có kết nối mạng tới file server. Một người đăng nhập Desktop đọc được file không chứng minh danh tính refresh qua gateway cũng đọc được.

Tránh dùng mapped drive như Z:\BI\SalesMonthly vì drive map thường gắn với phiên đăng nhập tương tác. Dịch vụ gateway có thể không nhìn thấy ổ đĩa đã map đó.

### 7.5. Cấu hình nguồn trong Power BI Service

Sau khi publish PBIX:

1. Mở workspace trong Power BI Service.
2. Chọn semantic model tương ứng.
3. Mở **Settings**.
4. Kiểm tra **Gateway and cloud connections** hoặc mục quản lý kết nối nguồn tương ứng.
5. Map các nguồn on-premises tới gateway data source phù hợp.
6. Cấu hình credentials cho từng nguồn.
7. Kiểm tra privacy level nếu có cấu hình.
8. Chạy **Refresh now**.
9. Xem Refresh history để đọc kết quả và thông báo lỗi.
10. Chỉ đặt lịch refresh sau khi lần chạy thử thành công và số liệu được đối soát.

Tên menu có thể thay đổi theo phiên bản Power BI Service và quyền của người dùng. Người cấu hình cần có quyền thích hợp trong workspace và quyền sử dụng gateway/data source.

### 7.6. Data source trong gateway phải khớp nguồn của semantic model

Với SQL Server, server/database trong gateway mapping cần khớp thông tin nguồn mà semantic model sử dụng. Với file, đường dẫn phải trỏ tới vị trí mà gateway server truy cập được.

Nếu Desktop dùng server localhost và database SalesDB nhưng gateway trỏ SQLBI01.contoso.local, đó có thể là hai nguồn khác nhau. Không chỉ đổi mapping để hết lỗi; cần xác nhận dữ liệu đúng môi trường và đúng database.

Nếu query dùng UNC path, gateway phải nhìn thấy chính UNC path đó. Một path local C:\Users\An\... trên máy tác giả không tự chuyển thành path trên gateway server.

### 7.7. Nguồn cloud không có nghĩa là không cần credentials

SharePoint Online hoặc database cloud có thể không cần gateway, nhưng Service vẫn cần credentials và quyền truy cập hợp lệ. Kiểm tra:

- Tài khoản tổ chức có quyền đọc nguồn.
- Phương thức authentication được connector hỗ trợ.
- Token/consent còn hiệu lực.
- Chính sách Conditional Access hoặc MFA có ảnh hưởng không.
- Tất cả nguồn trong model đều đã được cấu hình, không chỉ nguồn chính.

## 8. Quy trình chuyển từ máy cá nhân sang môi trường dùng chung

Nên chuyển theo một quy trình có thể kiểm tra lại, không sửa đường dẫn tùy hứng trên bản đang phát hành.

### 8.1. Kiểm kê và chuẩn bị vị trí đích

Với mỗi nguồn, ghi query, connector, địa chỉ hiện tại/đích, chủ sở hữu dữ liệu, tài khoản cần quyền đọc, privacy level, yêu cầu gateway, lịch refresh/SLA và các khóa/KPI dùng đối soát.

Ví dụ chuyển file từ **C:\Users\An\Documents\BI\SalesMonthly** sang **\\FS01\BI\SalesMonthly**, hoặc chuyển lên document library của SharePoint site BI.

Trước khi cập nhật query:

1. Xác nhận vị trí đích là thư mục chính thức.
2. Chuyển file nguồn và giữ nguyên cấu trúc/schema cần thiết.
3. Cấp quyền Read cho nhóm người vận hành.
4. Kiểm tra tài khoản chạy refresh có thể mở file.
5. Xác định ai được quyền thay thế hoặc xóa file nguồn.
6. Thống nhất quy tắc tên file và kỳ dữ liệu.

Không dùng thư mục cá nhân được chia sẻ tạm thời làm nơi lưu nguồn sản xuất.

### 8.2. Thay Source bằng parameter hoặc connector mới

Ví dụ trước:

~~~powerquery
Source = Folder.Files(
    "C:\Users\An\Documents\BI\SalesMonthly"
)
~~~

Sau khi chuyển:

~~~powerquery
Source = Folder.Files(pRootFolder)
~~~

Đặt pRootFolder thành UNC path hoặc nguồn được tổ chức duyệt. Với SharePoint, thay connector Folder bằng SharePoint.Files nếu kiến trúc đích là SharePoint Online; không chỉ thay URL vào Folder.Files.

Sau khi đổi Source, kiểm tra Filtered Rows, Navigation, Changed Type, Merge/Append, grain, khóa và các query tham chiếu.

### 8.3. Cấu hình credentials và kiểm thử

Trên máy tạo query, mở Data Source Settings, xác nhận địa chỉ mới, chọn authentication, đăng nhập bằng tài khoản được phép, chọn privacy level theo phân loại tổ chức rồi refresh thử.

Trên Power BI Service, cấu hình lại credentials cho semantic model và map gateway nếu nguồn on-premises. Không giả định thông tin xác thực của Desktop được publish cùng PBIX.

| Môi trường thử | Điều cần chứng minh |
|---|---|
| Máy tác giả | Query chạy với nguồn mới |
| Máy người dùng khác | Không phụ thuộc profile/path riêng của tác giả |
| Tài khoản refresh/gateway | Có quyền đọc mọi file/database cần thiết |
| Power BI Service | Refresh now và lịch refresh hoạt động |
| Tài khoản chỉ xem báo cáo | Có thể xem báo cáo mà không cần quyền sửa query |

Không nhất thiết mọi người xem báo cáo đều phải có quyền trực tiếp vào nguồn; quyền truy cập nguồn và quyền xem báo cáo cần được thiết kế theo chính sách bảo mật của nền tảng.

### 8.4. Đối soát và phát hành

So sánh trước và sau chuyển: số nguồn, số file/bản ghi, min/max BusinessDate, số khóa phân biệt, duplicate, tổng doanh thu/chi phí, số dòng lỗi/null, thời điểm refresh thành công, parameter và môi trường đang dùng.

Tạo bảng Connection_Register:

| Field | Ví dụ |
|---|---|
| QueryName | qSalesFolder |
| Connector | Folder |
| Environment | PROD |
| SourceLocation | \\FS01\BI\SalesMonthly |
| AuthMethod | Windows |
| PrivacyLevel | Organizational |
| Gateway | BI-GW-01 |
| Owner | BI Data Operations |
| LastTestedAt | Thời điểm kiểm tra thực tế |
| RefreshStatus | PASS |
| SourceCoveredThrough | Kỳ được chủ nguồn xác nhận |

Các giá trị chỉ là ví dụ. Không điền LastTestedAt bằng thời gian hiện tại nếu chưa thực sự chạy kiểm tra; SourceCoveredThrough phải đến từ metadata hoặc xác nhận nguồn.

## 9. Phân tách DEV, TEST và PROD

Khi cùng một báo cáo được phát triển và vận hành, cần tránh chỉnh sửa nhầm nguồn production trong lúc thử nghiệm.

| Thành phần | DEV | TEST | PROD |
|---|---|---|---|
| Folder/server | Nguồn phát triển | Nguồn kiểm thử | Nguồn chính thức |
| Database | Sales_Dev | Sales_Test | Sales |
| Credentials | Tài khoản developer | Tài khoản kiểm thử | Danh tính vận hành được duyệt |
| Gateway | Có thể không cần hoặc gateway DEV | Gateway TEST | Gateway production |
| Dữ liệu | Dữ liệu mẫu/ẩn danh | Snapshot kiểm thử | Dữ liệu vận hành |
| Refresh | Thủ công | Theo lịch kiểm thử | Theo SLA đã duyệt |

Không để parameter PROD trỏ tới database DEV hoặc ngược lại. Hiển thị rõ môi trường hiện tại trong trang Control của báo cáo để người vận hành biết đang refresh nguồn nào.

### 9.1. Chuyển parameter khi publish

Một số parameter có thể được thay đổi trong Power BI Desktop trước khi publish hoặc trong cấu hình semantic model trên Service nếu loại parameter/nguồn hỗ trợ. Sau khi publish, kiểm tra giá trị parameter thực tế trong môi trường đích và xác minh mapping gateway/credentials.

Không coi việc publish PBIX là bước tự động chuyển mọi đường dẫn và credentials. Cần xác nhận source location và authentication sau publish.

### 9.2. Quản lý thay đổi và rollback

Trước khi đổi nguồn production, lưu phiên bản PBIX/workbook đang hoạt động, ghi lại giá trị parameter và nguồn cũ, kiểm thử nguồn mới trong DEV/TEST, lập kế hoạch thời điểm chuyển và có cách quay lại nguồn cũ nếu nguồn mới không đạt.

Không xóa nguồn cũ cho đến khi quy trình mới vận hành ổn định và được chủ dữ liệu phê duyệt.

## 10. Chẩn đoán lỗi kết nối thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| DataSource.NotFound hoặc file not found | Path sai, file bị chuyển/xóa, gateway không thấy path | Kiểm tra địa chỉ từ đúng môi trường chạy và tài khoản |
| Access denied / Permission denied | Thiếu quyền share/NTFS, SharePoint hoặc database | Cấp quyền Read/SELECT tối thiểu cho danh tính refresh |
| Credentials are invalid | Sai phương thức đăng nhập, mật khẩu/token hết hạn | Cập nhật credentials tại đúng nơi: Desktop, Service hoặc gateway |
| Desktop chạy nhưng Service lỗi | Service thiếu credentials/gateway hoặc nguồn không hỗ trợ refresh | Kiểm tra semantic model settings, gateway mapping và connector |
| Gateway offline | Máy gateway tắt, mất mạng hoặc dịch vụ dừng | Kiểm tra máy, dịch vụ, mạng và gateway status |
| Gateway data source mismatch | Server/database/path không khớp semantic model | So sánh cấu hình nguồn chính xác |
| Formula.Firewall | Privacy level hoặc cách kết hợp nguồn không phù hợp | Kiểm tra privacy, query references và thiết kế kết hợp |
| Dynamic data source | URL/path được tạo động theo cách Service không hỗ trợ | Dùng connector/địa chỉ tĩnh và parameter được hỗ trợ |
| SharePoint không tìm thấy file | Sai site URL, Folder Path, tên file hoặc quyền | Kiểm tra giá trị Folder Path thực tế và quyền library |
| Refresh chạy nhưng dữ liệu cũ | Nguồn cũ, cache/refresh không đúng model, nguồn chưa cập nhật | Kiểm tra Refresh history, batch, source watermark và thời điểm bao phủ |
| Người khác không refresh được | Credentials của họ khác, quyền nguồn hoặc privacy chưa cấu hình | Kiểm tra tài khoản và quyền trong môi trường người dùng đó |

### 10.1. Trình tự cô lập lỗi

1. Xác định lần refresh thất bại ở Desktop, Excel hay Power BI Service.
2. Xác định query và connector gây lỗi.
3. Kiểm tra source location trong M code và parameter.
4. Mở nguồn bằng đúng tài khoản/máy chạy refresh.
5. Kiểm tra quyền truy cập và credentials.
6. Nếu nguồn nội bộ, kiểm tra gateway status và data source mapping.
7. Kiểm tra privacy levels khi kết hợp nhiều nguồn.
8. Refresh lại và đối soát số liệu.

Không thay đổi đồng thời path, credentials, privacy và query logic; nếu làm nhiều thay đổi cùng lúc sẽ khó xác định nguyên nhân đã được khắc phục.

## 11. Checklist nghiệm thu kết nối dùng chung

### 11.1. Trước khi chuyển

- [ ] Đã kiểm kê mọi query, function, parameter và nguồn phụ thuộc.
- [ ] Đã xác định owner và vị trí chính thức của từng nguồn.
- [ ] Không còn path phụ thuộc hồ sơ người tạo như Desktop/Downloads.
- [ ] Không dùng localhost hoặc tên máy cá nhân cho nguồn tập trung.
- [ ] Đã chọn connector phù hợp với UNC, SharePoint, SQL hoặc API.
- [ ] Đã kiểm tra query dependencies và Source step.
- [ ] Đã xác định authentication và privacy level.
- [ ] Không có secret/token/password hardcode trong M code.

### 11.2. Sau khi chuyển

- [ ] Parameter trỏ đúng DEV/TEST/PROD.
- [ ] Tài khoản refresh có quyền đọc mọi nguồn.
- [ ] Credentials được cấu hình tại đúng môi trường.
- [ ] UNC path dùng được từ máy gateway, nếu có.
- [ ] Gateway online và mapping đúng server/database/path.
- [ ] Privacy level phản ánh đúng phân loại dữ liệu.
- [ ] Refresh chạy từ môi trường đại diện, không chỉ máy tác giả.
- [ ] Refresh history không còn lỗi chưa xử lý.
- [ ] Số dòng, khóa, kỳ dữ liệu và tổng KPI được đối soát.
- [ ] Có owner, thời điểm kiểm tra và quy trình gia hạn credentials.

### 11.3. Trạng thái nghiệm thu

| Trạng thái | Điều kiện | Hành động |
|---|---|---|
| **PASS** | Đúng nguồn, quyền và credentials hợp lệ, refresh từ môi trường đích thành công, dữ liệu đối soát đạt | Có thể phát hành theo quy trình |
| **PROVISIONAL** | Kết nối hoạt động nhưng còn hạn chế đã được đánh giá và chính sách cho phép chạy thử/sơ bộ | Gắn cảnh báo, owner và thời hạn xử lý |
| **BLOCK** | Path cá nhân, sai môi trường, thiếu quyền, credentials lỗi, gateway không truy cập được hoặc dữ liệu chưa đối soát | Chưa phát hành; xử lý trước |

Không đánh dấu PASS chỉ vì Data Source Settings không còn cảnh báo. Bằng chứng phải bao gồm một lần refresh thành công từ môi trường vận hành và kiểm tra dữ liệu sau refresh.

## 12. Bài tập thực hành

Các bài tập dùng tình huống BI_Sales ở mục 2–3. Giả định báo cáo được chuyển từ máy cá nhân sang nhóm vận hành và Power BI Service.

### Bài 1 — Phân loại thông tin kết nối

Một query dùng file C:\Users\An\Desktop\Sales.xlsx. Người tạo có thể mở file, nhưng đồng nghiệp không thể refresh.

1. Vấn đề nào thuộc source location?
2. Vấn đề nào thuộc permissions?
3. Vấn đề nào thuộc credentials?
4. Vì sao gửi PBIX cho đồng nghiệp không tự giải quyết cả ba vấn đề?

### Bài 2 — Chọn nguồn đích

Nhóm có ba lựa chọn: thư mục mạng UNC, SharePoint Online và SQL Server nội bộ.

1. Nêu trường hợp phù hợp cho từng lựa chọn.
2. Nếu Power BI Service cần đọc file UNC, thường cần thành phần nào?
3. Nếu file đã nằm trong SharePoint Online, có nên dùng đường dẫn sync C:\Users\... không?
4. Vì sao cần xác minh connector hỗ trợ refresh trong Service?

### Bài 3 — Tham số hóa

Query hiện dùng:

~~~powerquery
Source = Folder.Files(
    "C:\Users\An\Documents\SalesMonthly"
)
~~~

1. Tạo parameter pRootFolder.
2. Viết lại bước Source.
3. Nêu hai parameter khác có thể cần khi chuyển DEV sang PROD.
4. Vì sao parameter không tự cấp credentials?

### Bài 4 — Credentials và quyền

Một workbook dùng SharePoint Online. Tác giả refresh được trên Desktop; Service báo credentials invalid.

1. Nơi nào cần cấu hình credentials sau publish?
2. Tài khoản dùng refresh cần quyền gì?
3. Vì sao credentials của Desktop không tự đi cùng PBIX?
4. Có nên lưu mật khẩu trong M code để tránh đăng nhập lại không?

### Bài 5 — Privacy levels

Một query kết hợp SalesDB nội bộ và tỷ giá từ website công khai. SalesDB được đánh dấu Organizational, website là Public; query báo Formula.Firewall.

1. Ý nghĩa của privacy level trong tình huống này là gì?
2. Cần kiểm tra những gì trước khi đổi mức privacy?
3. Vì sao không nên đặt SalesDB thành Public chỉ để query chạy?
4. Nêu một cách thiết kế lại có thể xem xét.

### Bài 6 — Gateway

Một semantic model đọc file từ \\FS01\BI\SalesMonthly. Desktop refresh được, Service refresh thất bại.

1. Có thể cần gateway vì sao?
2. Gateway nên được cài ở đâu?
3. Danh tính Windows dùng cho data source trong gateway cần quyền gì?
4. Vì sao mapped drive Z:\ không đáng tin cậy trong dịch vụ?
5. Cần kiểm tra gì trong Gateway and cloud connections?

### Bài 7 — Chẩn đoán lỗi sau khi chuyển

Sau khi publish, Service báo file not found. Query vẫn dùng C:\Users\An\Documents\BI\SalesMonthly.

1. Vì sao Service không tìm thấy đường dẫn?
2. Đề xuất hai hướng chuyển nguồn.
3. Nếu chuyển sang UNC, cần xác minh gì?
4. Nếu chuyển sang SharePoint, nên dùng connector nào và xác thực ra sao?

### Bài 8 — Kế hoạch chuyển môi trường

Một báo cáo có nguồn file, SharePoint và SQL Server. Nhóm chuẩn bị chuyển từ DEV sang PROD.

1. Lập danh sách thông tin cần kiểm kê cho từng nguồn.
2. Nêu thứ tự chuyển và kiểm thử.
3. Nêu bằng chứng cần có trước khi phát hành.
4. Nếu nguồn PROD chưa được cấp quyền, trạng thái báo cáo nên là gì?
5. Khi cần rollback, cần lưu lại thông tin nào?

## 13. Gợi ý tự đối chiếu

### Bài 1

- Source location: file nằm trên Desktop của An, không phải vị trí nhóm dùng chung.
- Permissions: đồng nghiệp có thể chưa có quyền đọc file/thư mục.
- Credentials: Power Query của đồng nghiệp chưa có thông tin xác thực phù hợp hoặc đang dùng tài khoản khác.
- PBIX/workbook lưu logic query và cấu hình nguồn, nhưng không bảo đảm file nguồn được chuyển cùng, quyền được cấp hoặc credentials được chia sẻ.

### Bài 2

- UNC phù hợp file server nội bộ; SharePoint phù hợp file nhóm trên Microsoft 365; SQL phù hợp dữ liệu tập trung có quản trị.
- File UNC trong mạng nội bộ thường cần on-premises data gateway để Power BI Service truy cập.
- Không dùng sync path cục bộ cho nguồn nhóm; dùng SharePoint connector và site URL ổn định.
- Connector có thể có giới hạn scheduled refresh, dynamic source hoặc authentication khác nhau giữa Desktop và Service.

### Bài 3

- Tạo parameter Text tên pRootFolder với giá trị path của môi trường.
- Viết Source = Folder.Files(pRootFolder).
- Có thể thêm pReportMonth, pSqlServer hoặc pDatabase.
- Parameter chỉ thay giá trị cấu hình trong query; quyền và credentials vẫn phải được cấp ở môi trường đích.

### Bài 4

- Cấu hình credentials trong Power BI Service ở Settings của semantic model/dataset, phần Data source credentials hoặc Gateway and cloud connections theo giao diện hiện tại.
- Tài khoản cần quyền đọc site, document library và file.
- Credentials thường gắn với profile người dùng hoặc cấu hình Service/Gateway, không phải secret được nhúng trong PBIX.
- Không lưu mật khẩu trong M code; dùng authentication được connector hỗ trợ và quy trình quản trị credentials.

### Bài 5

- Privacy level giúp kiểm soát cách dữ liệu giữa nguồn có mức bảo mật khác nhau được kết hợp/chia sẻ trong quá trình đánh giá query.
- Kiểm tra privacy level từng nguồn, query dependencies, bước merge, dữ liệu có thể được chuyển tới nguồn nào và chính sách tổ chức.
- SalesDB chứa dữ liệu nội bộ; đặt Public có thể làm giảm bảo vệ dữ liệu.
- Có thể tách staging query, thiết kế bước kết hợp lại trong môi trường phù hợp hoặc xin phê duyệt chính sách; không tắt privacy mặc định.

### Bài 6

- Power BI Service cần gateway để truy cập file server nội bộ.
- Cài Standard mode trên máy chủ/VM luôn hoạt động trong mạng có thể truy cập FS01.
- Danh tính Windows/credentials dùng cho data source trong gateway cần quyền đọc share và NTFS trên thư mục/file; máy gateway cũng phải truy cập được file server.
- Z:\ thường là drive map của phiên đăng nhập người dùng; dịch vụ gateway có thể không nhìn thấy.
- Kiểm tra gateway online, data source mapping khớp UNC path, credentials, quyền và privacy level.

### Bài 7

- Service không có ổ đĩa C: và hồ sơ Windows của An; đường dẫn đó chỉ tồn tại trên máy cá nhân.
- Chuyển file sang UNC có gateway hoặc sang SharePoint Online với connector tương ứng.
- Với UNC, kiểm tra máy gateway truy cập được đường dẫn, tài khoản dịch vụ có quyền share/NTFS, gateway online và mapping khớp.
- Với SharePoint, dùng SharePoint.Files/SharePoint Folder theo site URL và cấu hình Organizational Account có quyền đọc.

### Bài 8

- Kiểm kê connector, source location, server/site/database, owner, quyền, credentials, privacy level, gateway, query phụ thuộc và SLA.
- Chuẩn bị nguồn PROD, cấp quyền, cập nhật parameters/connectors, cấu hình credentials/gateway, refresh từ Service, kiểm tra Refresh history và đối soát.
- Cần refresh thành công ở môi trường đích, đúng kỳ, đủ dòng, khóa và tổng KPI khớp, không còn lỗi chưa xử lý.
- Nếu nguồn PROD bắt buộc chưa được cấp quyền, trạng thái là **BLOCK**; không phát hành như báo cáo chính thức.
- Lưu PBIX/workbook phiên bản trước, parameter cũ, source location cũ, credentials owner/mapping, kết quả đối soát và cách quay lại.

**Ghi nhớ:** Chuyển Power Query sang môi trường dùng chung là chuyển cả **địa chỉ nguồn, quyền truy cập, credentials, privacy level và hạ tầng refresh**. Dùng UNC hoặc connector cloud phù hợp, parameter hóa cấu hình, thiết lập gateway khi nguồn nội bộ cần được Service truy cập, và kiểm thử từ đúng môi trường vận hành. Chỉ phát hành khi refresh thành công và số liệu đã được đối soát.






