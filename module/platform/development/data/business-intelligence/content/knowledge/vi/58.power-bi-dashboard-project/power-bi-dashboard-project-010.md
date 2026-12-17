# Thử quyền xem của quản lý từng vùng và xác nhận dữ liệu không bị lộ chéo

> **Chương:** Dự án dashboard Power BI  
> **Mô-đun:** BUSINESS_INTELLIGENCE — xây dựng hệ thống báo cáo phục vụ quyết định kinh doanh; chuẩn hóa chỉ số, lập mô hình dữ liệu, thiết kế bảng tính và bảng điều khiển, kiểm tra số liệu và tổ chức cập nhật báo cáo với Excel, Power BI, Tableau hoặc Looker.

## 1. Mục tiêu dự án

Dự án xây dựng và kiểm thử Row-Level Security (RLS) cho một dashboard doanh số Power BI. Mỗi quản lý vùng chỉ được xem dữ liệu thuộc vùng mình phụ trách; giám đốc vùng có thể được cấp nhiều vùng; tài khoản chưa được cấp quyền phải mặc định không nhìn thấy dữ liệu nghiệp vụ.

Sau bài học, người học có thể:

- Phân biệt Row-Level Security (RLS), Object-Level Security (OLS), quyền workspace và quyền truy cập báo cáo.
- Thiết kế mô hình dữ liệu có dimension vùng để lọc xuyên suốt đến các fact.
- Tạo bảng ánh xạ người dùng với một hoặc nhiều vùng.
- Viết dynamic RLS bằng `USERPRINCIPALNAME()`.
- Phân biệt static RLS và dynamic RLS.
- Cấu hình role trong Power BI Desktop và gán thành viên trong Power BI Service.
- Hiểu vì sao workspace Admin, Member và Contributor có thể không bị RLS giới hạn.
- Kiểm thử bằng View as role và tài khoản người dùng thực trong Service.
- Kiểm tra visual, drill-through, export, Analyze in Excel và các đường truy cập khác.
- Phát hiện lỗi ánh xạ UPN, quyền kế thừa, role chồng lấn và quan hệ mô hình gây lộ dữ liệu.
- Lập ma trận kiểm thử, lưu bằng chứng và quy trình rà soát quyền định kỳ.

## 2. Tình huống nghiệp vụ

Doanh nghiệp có dashboard doanh số hợp nhất cho bốn vùng: North, South, Central và West. Lãnh đạo muốn dùng chung một semantic model và một báo cáo, nhưng mỗi quản lý chỉ được xem dữ liệu thuộc vùng mình phụ trách.

Yêu cầu truy cập:

- Quản lý North chỉ xem North.
- Quản lý South chỉ xem South.
- Giám đốc vùng xem North và South.
- Tài khoản chưa có ánh xạ vùng không xem được dữ liệu doanh số.
- Người dùng không thể nhìn thấy dữ liệu vùng khác qua trang khác, drill-through hoặc thao tác tương tác.
- Quản trị viên BI có quyền quản trị mô hình theo trách nhiệm được phê duyệt.

### 2.1. Câu hỏi cần trả lời

1. RLS được áp dụng ở bảng nào để filter truyền đến dữ liệu doanh số?
2. Làm sao ánh xạ một UPN đến nhiều vùng?
3. Khi người dùng không có mapping, kết quả mặc định là gì?
4. Người dùng có thể vượt RLS bằng cách đổi slicer, bookmark hoặc URL không?
5. Vai trò Workspace Member/Contributor có chịu RLS giống Viewer không?
6. App audience có thay thế RLS không?
7. Làm sao chứng minh không có dữ liệu chéo giữa các vùng?

### 2.2. Phạm vi và giả định

- Dữ liệu mẫu có bốn vùng và sáu giao dịch.
- UPN dùng miền `example.com` để minh họa, không phải tài khoản thực.
- `RegionKey` là khóa vùng chuẩn, không dùng tên vùng tự do làm khóa.
- Người dùng nghiệp vụ truy cập báo cáo với quyền Viewer hoặc qua Power BI App.
- Quản trị viên BI và người có quyền chỉnh sửa semantic model được quản lý riêng.
- Bài tập tập trung vào RLS theo vùng; các yêu cầu ẩn cột/bảng cần xem xét OLS riêng.
- Tên menu/cài đặt có thể thay đổi theo phiên bản Power BI và chính sách tenant.

## 3. Phân biệt RLS, OLS và quyền truy cập

### 3.1. Row-Level Security

RLS giới hạn những hàng dữ liệu mà người dùng có thể truy vấn trong semantic model. Ví dụ, quản lý North chỉ nhận các hàng có `RegionKey = "R-N"` trong các bảng fact được lọc qua dimension vùng.

RLS là kiểm soát ở lớp dữ liệu. Nó không phụ thuộc người dùng chọn slicer nào hoặc mở trang báo cáo nào.

### 3.2. Object-Level Security

OLS có thể giới hạn quyền truy cập đến bảng hoặc cột trong semantic model. Ví dụ, một nhóm người dùng được phép xem doanh số nhưng không được truy cập bảng chứa thông tin chi phí nhạy cảm.

Ẩn cột hoặc ẩn bảng trong Model view chỉ là cách tổ chức giao diện; hidden object không phải OLS và không phải biện pháp bảo mật.

### 3.3. Quyền workspace và quyền báo cáo

Cần phân biệt:

- Workspace role quyết định mức quyền làm việc trong workspace.
- App audience quyết định người dùng nhìn thấy nội dung nào trong ứng dụng.
- Semantic model permissions quyết định khả năng đọc, build hoặc chia sẻ nội dung theo quyền được cấp.
- RLS quyết định hàng dữ liệu nào được trả về khi truy vấn semantic model.
- OLS quyết định bảng/cột nào được phép truy cập nếu đã cấu hình.

App audience không tự giới hạn dữ liệu theo vùng. Một người chỉ nhìn thấy một app audience vẫn có thể xem dữ liệu rộng hơn nếu semantic model và quyền của họ cho phép.

### 3.4. RLS chỉ giới hạn người dùng không có quyền chỉnh sửa mô hình

Trong Power BI Service, RLS áp dụng cho người dùng có quyền Viewer đối với workspace hoặc người dùng truy cập qua app theo role đã gán. Workspace Admin, Member và Contributor có quyền chỉnh sửa nội dung/mô hình nên không bị RLS giới hạn như Viewer.

Do đó, không cấp Member hoặc Contributor cho quản lý vùng chỉ để họ mở dashboard. Hãy dùng App hoặc quyền Viewer phù hợp và gán họ vào RLS role. Build permission tự nó không biến người dùng thành workspace editor, nhưng vẫn phải kiểm tra quyền semantic model được cấp kèm; không cấp Write/edit permission cho người cần bị giới hạn bởi RLS.

## 4. Xác định chính sách truy cập vùng

Trước khi viết DAX, cần có một chính sách được Business Owner và Data Owner xác nhận.

### 4.1. Ma trận truy cập mẫu

| Nhóm người dùng | Vùng được phép |
|---|---|
| alice.north@example.com | North |
| bao.south@example.com | South |
| director.region@example.com | North, South |
| no.mapping@example.com | Không vùng nào |
| bi.admin@example.com | Quản trị theo trách nhiệm riêng |

Không gán quyền mặc định toàn vùng cho người không có mapping. Nguyên tắc là **default deny**: không tìm thấy quyền hợp lệ thì không trả về dòng dữ liệu nghiệp vụ.

### 4.2. Quy tắc cấp quyền

- Mỗi mapping phải có UPN, RegionKey, trạng thái hiệu lực và người phê duyệt.
- Một UPN có thể có nhiều dòng nếu được cấp nhiều vùng.
- Không dùng email hiển thị thay cho UPN nếu hai giá trị khác nhau.
- Mapping hết hiệu lực phải được thu hồi.
- Không dùng ký tự đại diện như `*` để biểu thị toàn vùng trừ khi có chính sách và role quản trị riêng.
- Thay đổi quyền phải có ticket hoặc approval có thể truy vết.
- Rà soát quyền khi chuyển vùng, thay đổi vai trò hoặc nghỉ việc.

### 4.3. Phân biệt quyền xem và quyền quản trị

Quản lý vùng cần xem báo cáo trong phạm vi được giao. Họ không cần quyền sửa semantic model, chỉnh RLS role hoặc thay đổi thành viên bảo mật. Những quyền này thuộc BI Platform Owner hoặc quản trị viên được ủy quyền.

## 5. Dữ liệu mẫu cho dự án

### 5.1. DimRegion

| RegionKey | RegionName |
|---|---|
| R-N | North |
| R-S | South |
| R-C | Central |
| R-W | West |

### 5.2. FactSales

Grain: một dòng cho một dòng bán hàng đã được xác nhận trong ví dụ.

| SalesLineID | OrderID | RegionKey | SalesAmount |
|---|---|---|---:|
| SL-001 | SO-001 | R-N | 100 |
| SL-002 | SO-002 | R-N | 150 |
| SL-003 | SO-003 | R-S | 200 |
| SL-004 | SO-004 | R-S | 50 |
| SL-005 | SO-005 | R-C | 120 |
| SL-006 | SO-006 | R-W | 80 |
| **Tổng** | | | **700** |

### 5.3. UserRegionAccess

Grain: một dòng cho một UPN được cấp quyền vào một vùng.

| UPNNormalized | RegionKey | IsActive |
|---|---|---|
| alice.north@example.com | R-N | TRUE |
| bao.south@example.com | R-S | TRUE |
| director.region@example.com | R-N | TRUE |
| director.region@example.com | R-S | TRUE |

Tài khoản `no.mapping@example.com` không có dòng trong bảng này. Tài khoản không có mapping phải nhìn thấy 0 dòng trong FactSales.

### 5.4. Kết quả kỳ vọng

| Người dùng | Vùng được phép | Doanh số nhìn thấy |
|---|---|---:|
| alice.north@example.com | North | 250 |
| bao.south@example.com | South | 250 |
| director.region@example.com | North + South | 500 |
| no.mapping@example.com | Không có | 0 |
| Người xem không có role hợp lệ | Không có | Không được cấp quyền truy vấn theo policy |

Tổng toàn mô hình là 700. Phần Central 120 và West 80 không được nhìn thấy bởi ba tài khoản quản lý mẫu.

## 6. Thiết kế mô hình dữ liệu

### 6.1. Star schema

~~~text
DimDate       1 -------- * FactSales * -------- 1 DimRegion
                              |
                              |
                         DimProduct
                              |
                         DimCustomer

UserRegionAccess
  (security mapping, disconnected from business dimensions)
~~~

Quan hệ chính:

- `DimRegion[RegionKey]` 1-to-many `FactSales[RegionKey]`.
- `DimDate[Date]` 1-to-many `FactSales[OrderDate]`.
- `DimProduct[ProductKey]` 1-to-many `FactSales[ProductKey]`.
- `DimCustomer[CustomerKey]` 1-to-many `FactSales[CustomerKey]`.
- `UserRegionAccess` là bảng ánh xạ bảo mật; trong mẫu này không tạo relationship trực tiếp với DimRegion.

### 6.2. Vì sao RLS nên đặt trên dimension vùng?

Khi RLS lọc `DimRegion`, filter được truyền qua quan hệ một-nhiều đến FactSales. Mọi measure và visual sử dụng FactSales sẽ nhận tập hàng đã bị giới hạn.

Nếu chỉ lọc một visual hoặc thêm filter Region trên trang, người dùng có thể bỏ filter hoặc truy cập visual khác. Đó không phải bảo mật.

### 6.3. Quy tắc relationship

- Dùng khóa RegionKey duy nhất trong DimRegion.
- Quan hệ one-to-many từ dimension đến fact.
- Giữ filter direction một chiều nếu không có lý do kỹ thuật đã kiểm định.
- Tránh many-to-many không cần thiết.
- Không bật bidirectional để “sửa” RLS khi chưa hiểu đường truyền filter.
- Kiểm tra mọi fact chứa dữ liệu vùng đều được lọc qua dimension được bảo vệ.
- Nếu có fact không có RegionKey, xác định rõ chính sách: loại khỏi báo cáo quản lý vùng, gán vùng hợp lệ hoặc xử lý exception; không để lọt dữ liệu không phân vùng.

### 6.4. Bảng ánh xạ bảo mật không phải bảng nghiệp vụ

UserRegionAccess chỉ phục vụ xác định quyền. Không dùng nó để tính doanh số. Nên ẩn bảng khỏi Report view để tránh người dùng kéo nhầm vào visual, nhưng vẫn phải áp dụng RLS cho chính bảng này nếu người dùng có quyền truy vấn semantic model.

Ẩn bảng không phải bảo mật. Trong bài tập, role sẽ lọc cả UserRegionAccess theo UPN hiện tại và lọc DimRegion theo các RegionKey được phép.

## 7. Chuẩn hóa UPN và bảng ánh xạ quyền

### 7.1. UPN là gì?

`USERPRINCIPALNAME()` trả về User Principal Name của người đang truy vấn semantic model. Giá trị này thường giống email đăng nhập, nhưng không được giả định luôn giống địa chỉ email hiển thị, đặc biệt với tài khoản khách B2B hoặc tenant có quy tắc định danh riêng.

Trước khi triển khai, xác minh giá trị thực tế mà Power BI Service trả về cho từng loại tài khoản.

### 7.2. Chuẩn hóa trong Power Query

Có thể tạo cột UPNNormalized:

~~~powerquery
Text.Lower(Text.Trim([UPN]))
~~~

Áp dụng cùng quy tắc cho bảng UserRegionAccess và danh sách user được quản lý. Không thay đổi domain hoặc tự biến đổi UPN theo suy đoán.

### 7.3. Các trường nên có

| Trường | Ý nghĩa |
|---|---|
| UPNNormalized | UPN đã trim và lowercase |
| RegionKey | Vùng được cấp |
| IsActive | Mapping còn hiệu lực |
| ValidFrom | Ngày bắt đầu |
| ValidTo | Ngày kết thúc, có thể rỗng |
| ApprovedBy | Người phê duyệt |
| ApprovedAt | Thời điểm phê duyệt |
| AccessTicket | Mã yêu cầu cấp quyền |

Cặp UPNNormalized + RegionKey cần duy nhất trong cùng khoảng hiệu lực. Nếu một người được cấp rồi thu hồi rồi cấp lại, lưu lịch sử hoặc quản lý effective date thay vì ghi đè không dấu vết.

### 7.4. Mapping không hợp lệ

Đưa vào exception các trường hợp:

- UPN rỗng.
- RegionKey không tồn tại.
- Mapping duplicate không giải thích được.
- IsActive sai kiểu hoặc không rõ trạng thái.
- ValidFrom sau ValidTo.
- Mapping đã hết hạn nhưng vẫn active.
- Người phê duyệt không hợp lệ theo quy trình.

## 8. Dynamic RLS bằng USERPRINCIPALNAME

Dynamic RLS dùng một role chung, sau đó xác định vùng theo người đang đăng nhập. Cách này dễ quản lý hơn việc tạo một role riêng cho từng quản lý.

### 8.1. Tạo role

Trong Power BI Desktop:

1. Mở Modeling.
2. Chọn Manage roles.
3. Tạo role tên `RegionManager`.
4. Thêm filter vào bảng UserRegionAccess.
5. Thêm filter vào bảng DimRegion.
6. Lưu role và kiểm tra biểu thức DAX.

### 8.2. Filter trên UserRegionAccess

~~~dax
VAR CurrentUPN =
    LOWER(USERPRINCIPALNAME())
RETURN
    UserRegionAccess[UPNNormalized] = CurrentUPN
        && UserRegionAccess[IsActive] = TRUE()
~~~

Filter này chỉ giữ các mapping đang active của người đăng nhập hiện tại. Vì vậy, bảng ánh xạ cũng không hiển thị mapping của người dùng khác khi truy vấn dưới role này.

### 8.3. Filter trên DimRegion

~~~dax
VAR AllowedRegionKeys =
    CALCULATETABLE(
        VALUES(UserRegionAccess[RegionKey])
    )
RETURN
    DimRegion[RegionKey] IN AllowedRegionKeys
~~~

Biểu thức lấy các RegionKey từ bảng ánh xạ đã được lọc theo UPN hiện tại, sau đó chỉ giữ các hàng vùng nằm trong danh sách được phép.

Trong thiết kế này, UserRegionAccess không cần relationship với DimRegion; biểu thức RLS xác định trực tiếp tập RegionKey được phép. Quan hệ DimRegion → FactSales sẽ truyền filter vùng đến fact.

### 8.4. Kết quả khi không có mapping

Nếu UPN hiện tại không có dòng active trong UserRegionAccess, AllowedRegionKeys là tập rỗng. Khi đó không có hàng DimRegion nào được giữ lại và FactSales không trả về dữ liệu vùng.

Đây là hành vi default deny. Không thêm nhánh mặc định “nếu không tìm thấy user thì cho xem tất cả”.

### 8.5. Kiểm soát hiệu lực theo ngày

Nếu cần quyền có ngày bắt đầu/kết thúc, có thể thêm điều kiện hiệu lực vào filter UserRegionAccess:

~~~dax
VAR CurrentUPN =
    LOWER(USERPRINCIPALNAME())
VAR CurrentDate =
    TODAY()
RETURN
    UserRegionAccess[UPNNormalized] = CurrentUPN
        && UserRegionAccess[IsActive] = TRUE()
        && UserRegionAccess[ValidFrom] <= CurrentDate
        && (
            ISBLANK(UserRegionAccess[ValidTo])
                || UserRegionAccess[ValidTo] >= CurrentDate
        )
~~~

Cần thống nhất timezone/ngày hiệu lực với quy trình quản trị. Nếu quyền thay đổi theo thời điểm refresh thay vì thời điểm truy vấn, phải xác định rõ cách cập nhật mapping và thời điểm có hiệu lực.

## 9. Static RLS và Dynamic RLS

| Tiêu chí | Static RLS | Dynamic RLS |
|---|---|---|
| Cách lọc | Giá trị cố định trong role | Dựa vào user đăng nhập và bảng mapping |
| Ví dụ | RegionName = "North" | USERPRINCIPALNAME() → RegionKey |
| Số role | Thường tăng theo nhóm vùng | Có thể dùng một role chung |
| Quản trị | Phải quản lý membership nhiều role | Quản lý bảng ánh xạ |
| Phù hợp | Mô hình nhỏ, ít nhóm cố định | Nhiều user, quản lý nhiều vùng |
| Rủi ro | Role/member sai hoặc chồng lấn | Mapping UPN sai, thiếu hoặc quá hạn |

Static RLS có thể dùng cho một số nhóm cố định, nhưng nếu có hàng trăm quản lý hoặc một người được giao nhiều vùng, dynamic RLS thường dễ mở rộng hơn.

Không tạo role North, South, Central, West rồi thêm người dùng vào nhiều role nếu chưa hiểu cách Power BI kết hợp role.

### 9.1. Người dùng thuộc nhiều role

Khi một người là thành viên của nhiều RLS role, các bộ lọc role có thể kết hợp theo hướng mở rộng quyền (union/additive), không nên giả định chúng giao nhau để tạo quyền hẹp hơn.

Ví dụ người dùng thuộc role North và role South có thể nhìn thấy cả hai vùng. Rà soát role membership và tránh gán role chồng lấn ngoài chủ đích. Dynamic RLS với một role và một bảng mapping thường giúp giảm rủi ro này.

## 10. Measure và visual dùng để kiểm tra RLS

Tạo các measure đơn giản để kiểm tra dữ liệu trước khi thiết kế dashboard phức tạp.

~~~dax
Total Sales =
SUM(FactSales[SalesAmount])
~~~

~~~dax
Order Count =
DISTINCTCOUNT(FactSales[OrderID])
~~~

~~~dax
Visible Region Count =
DISTINCTCOUNT(DimRegion[RegionKey])
~~~

~~~dax
Visible Sales Rows =
COUNTROWS(FactSales)
~~~

Các measure này không tạo bảo mật. RLS phải được cấu hình ở semantic model; measure chỉ giúp quan sát kết quả sau khi filter bảo mật đã được áp dụng.

### 10.1. Bảng kiểm tra

Tạo table visual gồm:

- DimRegion[RegionName].
- Total Sales.
- Order Count.
- Visible Sales Rows.

Khi đăng nhập bằng quản lý North, visual chỉ được có North. Không nên có một hàng tổng hợp hoặc measure khác làm lộ dữ liệu vùng ngoài quyền.

### 10.2. Tổng toàn công ty

Không tạo measure “Company Total” bằng cách dùng ALL(DimRegion) để cố lấy tổng toàn công ty cho người dùng vùng. Các hàm ALL/REMOVEFILTERS không được dùng để vô hiệu hóa bộ lọc bảo mật RLS. Nếu người dùng cần KPI toàn công ty, phải cấp quyền theo policy hoặc cung cấp một nguồn tổng hợp đã được phê duyệt không làm lộ dữ liệu chi tiết.

## 11. Kiểm thử trong Power BI Desktop

### 11.1. View as

Trong Power BI Desktop:

1. Mở Modeling → View as.
2. Chọn role RegionManager.
3. Dùng tùy chọn Other user để mô phỏng UPN cụ thể nếu môi trường hỗ trợ.
4. Kiểm tra từng tài khoản North, South, Director và No Mapping.
5. Quan sát các visual tổng, bảng chi tiết và drill-through.
6. Thoát View as trước khi tiếp tục chỉnh sửa mô hình.

### 11.2. Kết quả mong đợi

| UPN mô phỏng | Visible Region Count | Visible Sales Rows | Total Sales |
|---|---:|---:|---:|
| alice.north@example.com | 1 | 2 | 250 |
| bao.south@example.com | 1 | 2 | 250 |
| director.region@example.com | 2 | 4 | 500 |
| no.mapping@example.com | 0 | 0 | 0 |

Nếu một user không có mapping mà vẫn thấy 700, kiểm tra biểu thức RLS, filter table, role đang được chọn và đường truyền quan hệ. Không phát hành cho đến khi default deny hoạt động.

### 11.3. Giới hạn của View as

View as hữu ích để kiểm tra logic role trong Desktop, nhưng không thay thế kiểm thử Power BI Service. Nó không chứng minh rằng:

- User thật đã được thêm vào role đúng.
- UPN thực tế khớp mapping.
- Workspace role không vượt quyền RLS.
- Quyền kế thừa và app audience được cấu hình đúng.
- Export, Analyze in Excel và các đường truy cập khác hoạt động như mong muốn.

## 12. Cấu hình trong Power BI Service

Sau khi publish semantic model và report:

1. Mở workspace chứa semantic model.
2. Mở Security của semantic model.
3. Chọn role RegionManager.
4. Thêm user hoặc security group được phê duyệt.
5. Kiểm tra nhóm người dùng thực tế thuộc role.
6. Cấp quyền workspace phù hợp; người quản lý vùng thường chỉ cần Viewer hoặc app access.
7. Nếu dùng Power BI App, kiểm tra audience và quyền semantic model riêng.
8. Kiểm tra Build permission nếu người dùng cần tạo report riêng.
9. Không cấp Admin/Member/Contributor cho người dùng cần bị giới hạn bởi RLS.
10. Dùng tài khoản thật đăng nhập kiểm thử sau khi publish.

Build permission cho phép tạo nội dung dựa trên semantic model nhưng không đồng nghĩa với quyền chỉnh sửa workspace. Khi người dùng vẫn là Viewer và truy vấn semantic model dưới danh tính của họ, RLS tiếp tục được áp dụng. Hãy kiểm tra riêng mọi quyền Write hoặc quyền chỉnh sửa được cấp trực tiếp hay qua nhóm.

### 12.1. Workspace role cần lưu ý

| Workspace role | RLS có giới hạn như Viewer không? | Ghi chú |
|---|---|---|
| Admin | Không | Có quyền quản trị workspace |
| Member | Không | Có quyền chỉnh sửa nội dung |
| Contributor | Không | Có quyền đóng góp/chỉnh sửa |
| Viewer | Có | RLS áp dụng theo role được gán |

Quyền thực tế còn phụ thuộc semantic model permissions và tenant settings. Hãy kiểm tra bằng tài khoản người dùng đúng vai trò thay vì suy ra từ giao diện chia sẻ.

### 12.2. App audience và RLS

App audience có thể chia nội dung cho nhóm người dùng khác nhau, nhưng không thay thế RLS. Nếu hai audience dùng cùng semantic model, vẫn cần role bảo mật và membership đúng cho từng người dùng.

## 13. Kiểm tra không lộ chéo trên báo cáo

RLS phải được kiểm tra trên mọi đường truy cập, không chỉ trang tổng quan đầu tiên.

### 13.1. Visual và filter

- Slicer Region không thể mở vùng ngoài quyền.
- Page filter và report filter không thể mở vùng ngoài quyền.
- Bookmark không thể mở vùng ngoài quyền.
- Drill-down và hierarchy không vượt RLS.
- Tooltip page không hiển thị dữ liệu ngoài quyền.
- Cross-highlight/cross-filter không làm lộ tổng vùng khác.
- Matrix và subtotal chỉ tính các hàng được phép.

Slicer chỉ là công cụ tương tác. Nếu RLS đúng, kể cả khi bỏ slicer Region, người dùng vẫn chỉ thấy vùng được phép.

### 13.2. Drill-through và URL

Kiểm tra:

- Drill-through từ một vùng được phép.
- Thử truyền RegionKey khác trong URL hoặc filter parameter.
- Mở bookmark do người khác tạo.
- Mở link trực tiếp đến trang chi tiết.
- Truy cập report khác dùng cùng semantic model.

Không dựa vào ẩn trang hoặc xóa nút điều hướng để bảo mật. RLS phải được áp dụng tại semantic model.

### 13.3. Export và Analyze in Excel

Kiểm tra theo đúng quyền được cấp:

- Export summarized data.
- Export underlying data nếu được phép.
- Analyze in Excel nếu Build permission được cấp.
- Download PBIX nếu tenant và quyền cho phép.
- Paginated report hoặc công cụ khác truy vấn cùng semantic model.

RLS được áp dụng khi người dùng truy vấn semantic model dưới danh tính của họ, nhưng khả năng export/download phụ thuộc quyền và cài đặt. Phải kiểm tra nội dung thực tế xuất ra và không suy đoán từ visual trên màn hình.

## 14. Kiểm soát dữ liệu và bảo mật mapping

### 14.1. Các kiểm tra mapping

- UPNNormalized không null.
- UPN khớp với danh tính thực trong tenant.
- RegionKey tồn tại trong DimRegion.
- Không có mapping active ngoài phê duyệt.
- Không có mapping hết hạn nhưng vẫn active.
- Không có user cũ còn quyền.
- Một UPN có nhiều vùng phải có approval tương ứng.
- Security group membership được rà soát.

### 14.2. Bảo vệ bảng UserRegionAccess

- Áp dụng filter RLS riêng cho bảng mapping theo UPN hiện tại như trong bài.
- Không cấp quyền chỉnh sửa semantic model cho người dùng nghiệp vụ.
- Ẩn bảng khỏi Report view để giảm thao tác nhầm, nhưng không coi hidden là security.
- Không đưa toàn bộ mapping vào report visual.
- Hạn chế Build permission theo nhu cầu.
- Kiểm tra export và Analyze in Excel để đảm bảo mapping không bị lộ.

### 14.3. Fact không có RegionKey

Nếu một fact chứa dữ liệu không có vùng, phải có quy tắc:

- Gán RegionKey từ nguồn tham chiếu đáng tin cậy.
- Đưa vào quarantine/exception cho đến khi xác định.
- Không tự gán vào vùng mặc định mà quản lý nào cũng nhìn thấy.
- Không để fact không liên kết với DimRegion xuất hiện trên visual nhạy cảm.

RLS trên DimRegion không tự lọc một bảng fact độc lập không có đường quan hệ đến dimension được bảo vệ. Đây là một nguồn rò rỉ thường bị bỏ sót.

## 15. Quy trình thay đổi quyền và vòng đời người dùng

### 15.1. Cấp quyền

1. Nhận yêu cầu có người phê duyệt.
2. Xác minh UPN thực.
3. Xác minh RegionKey.
4. Kiểm tra người yêu cầu có quyền phê duyệt.
5. Thêm mapping vào UserRegionAccess.
6. Refresh semantic model nếu mapping được import.
7. Thêm user/group vào RLS role trong Service.
8. Kiểm thử bằng tài khoản người dùng.
9. Ghi AccessTicket và thời điểm hiệu lực.

### 15.2. Thu hồi quyền

- Xóa hoặc vô hiệu hóa mapping.
- Thu hồi role membership nếu user không còn nhu cầu.
- Kiểm tra group membership và quyền kế thừa.
- Xác nhận user không còn truy cập app/report theo policy.
- Kiểm thử lại default deny.
- Ghi lại người thực hiện và thời điểm thu hồi.

Nếu dùng bảng mapping import vào semantic model, việc cập nhật quyền có thể cần refresh trước khi thay đổi có hiệu lực. Phải xác định SLA thu hồi quyền và không hứa rằng thay đổi trong nguồn sẽ có hiệu lực tức thời nếu model chưa refresh.

### 15.3. Rà soát định kỳ

- Hàng tháng hoặc theo policy: rà soát user và region mapping.
- Khi chuyển vùng: cập nhật ngày hiệu lực và thu hồi quyền cũ.
- Khi nghỉ việc: thu hồi group, app và workspace access.
- Sau thay đổi mô hình: chạy lại bộ kiểm thử RLS.
- Trước phát hành: xác nhận sign-off của Data Owner/Security.

## 16. Ví dụ thực hành: kiểm thử dashboard doanh số bốn vùng

### 16.1. Yêu cầu thực hành

1. Tạo DimRegion gồm North, South, Central và West.
2. Tạo FactSales với sáu dòng dữ liệu ở mục 5.
3. Tạo UserRegionAccess cho Alice, Bao và Director; thêm cả no.mapping@example.com vào RLS role nhưng không tạo dòng mapping cho tài khoản này để kiểm thử default deny.
4. Tạo role dynamic RegionManager.
5. Áp dụng filter trên UserRegionAccess và DimRegion.
6. Tạo relationship DimRegion → FactSales.
7. Tạo measure Total Sales, Visible Region Count và Visible Sales Rows.
8. Dùng View as để kiểm tra bốn UPN.
9. Publish lên Service và gán role.
10. Kiểm tra tài khoản thật bằng Viewer hoặc App.
11. Kiểm tra slicer, drill-through, export và Analyze in Excel theo quyền.
12. Ghi bằng chứng cho từng test và xác nhận không lộ chéo.

### 16.2. Kết quả tự đối chiếu

| Người dùng | Vùng nhìn thấy | Số dòng | Total Sales |
|---|---|---:|---:|
| Alice North | North | 2 | 250 |
| Bao South | South | 2 | 250 |
| Director | North, South | 4 | 500 |
| No Mapping | Không có | 0 | 0 |

Tổng toàn mô hình là 700. Tổng vùng được cấp cho Director là 500; Central và West không được đưa vào kết quả của tài khoản này.

### 16.3. Tình huống lỗi cần thử

- Đổi UPN mapping thành email không khớp UPN đăng nhập.
- Đặt IsActive = FALSE.
- Xóa mapping của một user.
- Thêm mapping R-C cho Director.
- Thêm một user vào hai static roles North và South.
- Cấp nhầm Contributor workspace cho Alice.
- Tạo fact không có RegionKey.
- Tạo visual dùng bảng UserRegionAccess.
- Mở link drill-through với RegionKey R-W.
- Cấp Build permission rồi thử Analyze in Excel.

Mỗi tình huống phải ghi rõ kết quả mong đợi, kết quả thực tế và cách khắc phục.

## 17. Lỗi thường gặp và cách khắc phục

| Hiện tượng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| User North thấy cả bốn vùng | RLS chưa gán hoặc role expression sai | Kiểm tra role, Service membership và DAX |
| User không thấy vùng nào | UPN không khớp mapping | Kiểm tra USERPRINCIPALNAME thực tế |
| Director chỉ thấy một vùng | Thiếu mapping vùng thứ hai | Kiểm tra bảng UserRegionAccess |
| User chưa mapping thấy toàn bộ dữ liệu | Có nhánh mặc định allow-all | Chuyển sang default deny |
| Desktop đúng nhưng Service sai | Chưa gán role hoặc workspace role vượt quyền | Kiểm tra Service Security và workspace role |
| Viewer thấy dữ liệu rộng | Role membership sai hoặc semantic model không áp dụng RLS | Kiểm tra role và đường truy cập |
| Contributor vẫn thấy toàn bộ dữ liệu | Contributor có quyền chỉnh sửa workspace | Chuyển sang Viewer/App |
| App audience bị nhầm là RLS | Chỉ giới hạn nội dung app | Cấu hình semantic model RLS |
| Slicer Region không giới hạn dữ liệu | Chỉ dùng page/report filter | Áp dụng RLS ở semantic model |
| Drill-through lộ vùng khác | Bảng fact hoặc model path chưa được lọc | Kiểm tra relationship và RLS coverage |
| Fact độc lập không bị lọc | Fact không có đường quan hệ tới DimRegion | Bổ sung RegionKey/relationship hoặc policy riêng |
| User thấy mapping người khác | Bảng UserRegionAccess chưa được bảo vệ | Thêm RLS filter trên security table |
| Người dùng có nhiều role thấy vùng rộng | Role filters cộng gộp quyền | Rà soát membership, ưu tiên dynamic role |
| UPN khách B2B không khớp email | Guest identity có UPN khác | Kiểm tra giá trị thực trong Service |
| RLS đúng nhưng export sai kỳ vọng | Export setting hoặc quyền truy cập khác | Kiểm tra dữ liệu xuất và policy |
| Mapping thu hồi chưa có hiệu lực | Semantic model chưa refresh | Thực hiện refresh và kiểm tra SLA thu hồi |

## 18. Bộ kiểm thử nghiệm thu

| Mã | Tình huống | Kết quả mong đợi |
|---|---|---|
| **AC-01** | DimRegion có 4 vùng | RegionKey duy nhất |
| **AC-02** | FactSales có 6 dòng | Tổng doanh số 700 |
| **AC-03** | Alice mapping R-N | Chỉ thấy North |
| **AC-04** | Bao mapping R-S | Chỉ thấy South |
| **AC-05** | Director mapping R-N và R-S | Thấy đúng hai vùng |
| **AC-06** | User không mapping | Không thấy dòng FactSales |
| **AC-07** | Mapping inactive | Không cấp vùng |
| **AC-08** | UPN viết hoa/thường | Chuẩn hóa và khớp đúng |
| **AC-09** | UPN có khoảng trắng | Chuẩn hóa trước khi đối chiếu |
| **AC-10** | RegionKey không tồn tại | Bị phát hiện trong data quality |
| **AC-11** | Mapping duplicate | Bị phát hiện hoặc xử lý theo policy |
| **AC-12** | RLS trên UserRegionAccess | User không thấy mapping người khác |
| **AC-13** | RLS trên DimRegion | Filter đúng các RegionKey được phép |
| **AC-14** | Relationship DimRegion–FactSales | Filter truyền đến FactSales |
| **AC-15** | Fact không có RegionKey | Không bị lộ qua báo cáo; vào exception |
| **AC-16** | Slicer bỏ chọn vùng | Không vượt RLS |
| **AC-17** | Bookmark của user khác | Không vượt RLS |
| **AC-18** | Drill-through sang vùng khác | Không trả dữ liệu ngoài quyền |
| **AC-19** | Tooltip/cross-highlight | Không lộ số liệu ngoài quyền |
| **AC-20** | Export summarized | Chỉ có dữ liệu được phép |
| **AC-21** | Export underlying | Kiểm tra theo policy và RLS |
| **AC-22** | Analyze in Excel | Truy vấn dưới danh tính và RLS của user |
| **AC-23** | Viewer trong workspace | RLS được áp dụng |
| **AC-24** | Contributor workspace | Nhận diện quyền edit có thể bypass RLS |
| **AC-25** | Admin/Member | Không dùng làm tài khoản kiểm thử giới hạn RLS |
| **AC-26** | App audience | Không thay thế semantic model RLS |
| **AC-27** | User thuộc nhiều role | Kiểm tra quyền cộng gộp ngoài ý muốn |
| **AC-28** | Thu hồi mapping | Không còn dữ liệu sau khi cập nhật có hiệu lực |
| **AC-29** | Refresh security mapping | Có timestamp và trạng thái thành công |
| **AC-30** | Sign-off | Business Owner/Security xác nhận không lộ chéo |

Mỗi test lưu model version, role, UPN test, workspace role, app audience, filter context, expected/actual, tester, thời điểm và bằng chứng. Không ghi token, password hoặc dữ liệu cá nhân nhạy cảm vào test log.

## 19. Checklist phát hành và ghi nhớ

### 19.1. Checklist

| Hạng mục | Điều kiện đạt |
|---|---|
| **Access policy** | Mỗi vai trò và vùng được phê duyệt |
| **UPN mapping** | UPN thực, chuẩn hóa và còn hiệu lực |
| **Default deny** | User không mapping thấy 0 dòng |
| **Security table** | UserRegionAccess được bảo vệ |
| **Region dimension** | RegionKey duy nhất và hợp lệ |
| **Relationships** | Fact vùng đều đi qua dimension được bảo vệ |
| **Dynamic RLS** | USERPRINCIPALNAME và mapping đúng |
| **Role membership** | Không có role chồng lấn ngoài chủ đích |
| **Workspace roles** | Quản lý vùng không là Admin/Member/Contributor |
| **App audience** | Không bị nhầm với RLS |
| **Desktop testing** | View as role đạt |
| **Service testing** | Tài khoản thật đạt |
| **Drill/export** | Không có đường truy cập lộ chéo |
| **Build permission** | Được cấp theo nhu cầu và đã kiểm tra |
| **Access lifecycle** | Cấp/thu hồi/rà soát có owner |
| **Refresh** | Mapping cập nhật theo SLA |
| **Sign-off** | Business Owner/Security phê duyệt |

### 19.2. Ghi nhớ

RLS phải được áp dụng ở semantic model để giới hạn hàng dữ liệu, không dựa vào slicer, page filter hoặc ẩn visual. Dynamic RLS dùng USERPRINCIPALNAME() kết hợp bảng ánh xạ UPN–RegionKey giúp một quản lý có thể xem một hoặc nhiều vùng. Người không có mapping phải mặc định không nhìn thấy dữ liệu.

RLS không giống OLS, quyền workspace hoặc app audience. Workspace Admin, Member và Contributor có quyền chỉnh sửa nên không bị giới hạn như Viewer; cần chọn đúng quyền khi phát hành cho quản lý vùng. Bảng mapping cũng phải được bảo vệ, các fact phải có đường lọc vùng và mọi đường truy cập như drill-through, export hoặc Analyze in Excel cần được kiểm tra.

**Chỉ phát hành dashboard khi đã kiểm thử bằng tài khoản thật trong Power BI Service, xác nhận đúng vùng được phép, không có dữ liệu chéo và quyền workspace không vô tình vượt qua chính sách RLS.**
