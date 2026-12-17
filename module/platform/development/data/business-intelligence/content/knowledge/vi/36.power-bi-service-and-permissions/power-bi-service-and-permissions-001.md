# Chọn workspace, ứng dụng và nhóm người nhận báo cáo

## 1. Mục tiêu của bài học

Trong Power BI Service, chọn đúng nơi cộng tác và cách phân phối nội dung quan trọng không kém việc xây dựng báo cáo. Nếu đưa toàn bộ người xem vào workspace, họ có thể nhìn thấy nhiều nội dung hơn nhu cầu. Nếu chỉ chia sẻ từng báo cáo cho từng cá nhân, việc cấp quyền và thu hồi quyền trở nên khó quản lý. Nếu dùng audience của app như một cơ chế bảo mật dữ liệu, người dùng có thể vẫn nhìn thấy các hàng dữ liệu không phù hợp nếu mô hình chưa có RLS.

Bài học giúp người thiết kế BI quyết định:

- Báo cáo nên được phát triển và quản lý trong workspace nào.
- Ai cần là cộng tác viên workspace và ai chỉ cần xem báo cáo.
- Khi nào nên phát hành Power BI app.
- Nên chia app thành các audience nào.
- Nên cấp quyền qua nhóm Microsoft Entra nào.
- Khi nào cần Read, Build hoặc quyền chia sẻ trên semantic model.
- Cần kết hợp workspace role, app audience và Row-Level Security (RLS) ra sao.

Trong **BUSINESS_INTELLIGENCE**, doanh nghiệp xây dựng hệ thống báo cáo phục vụ quyết định kinh doanh bằng cách chuẩn hóa chỉ số, lập mô hình dữ liệu, thiết kế bảng tính và dashboard, kiểm tra số liệu và tổ chức cập nhật. Bài học thuộc chương **Power BI Service và phân quyền**, tập trung chọn workspace, ứng dụng và nhóm người nhận báo cáo.

Sau bài học, người học có thể:

1. Phân biệt workspace, Power BI app, audience và semantic model.
2. Chọn workspace theo mục đích cộng tác và vòng đời nội dung.
3. Phân biệt bốn workspace roles và phạm vi quyền của từng role.
4. Thiết kế app audience theo nhu cầu người dùng.
5. Tổ chức nhóm người nhận theo vai trò và phạm vi dữ liệu.
6. Hiểu sự khác nhau giữa Read, Build và Reshare.
7. Kết hợp app access với RLS và kiểm tra quyền thực tế.
8. Lập quy trình yêu cầu, phê duyệt, rà soát và thu hồi quyền.

## 2. Mô hình phân phối nội dung trong Power BI Service

### 2.1. Bốn khái niệm cần phân biệt

| Thành phần | Vai trò | Câu hỏi chính |
| --- | --- | --- |
| Workspace | Không gian cộng tác để tạo, quản lý và kiểm soát nội dung BI | Ai được phát triển hoặc quản trị nội dung? |
| Power BI app | Gói nội dung đã chọn để phân phối cho người tiêu thụ | Người dùng cần xem những báo cáo nào? |
| App audience | Nhóm nội dung và quyền truy cập được cấu hình trong một app | Nhóm người dùng nào thấy phần nội dung nào? |
| Entra security group | Nhóm danh tính dùng để cấp quyền cho nhiều người cùng lúc | Ai thuộc nhóm người nhận hoặc cộng tác viên? |

Ngoài ra, **semantic model** (trước đây thường gọi là dataset) chứa mô hình, quan hệ, measure và có thể có quy tắc RLS. Báo cáo sử dụng semantic model để hiển thị dữ liệu.

### 2.2. Luồng tổng quát

```mermaid
flowchart TD
    A[Data sources] --> B[Semantic model]
    B --> C[Reports and dashboards]
    C --> D[Workspace]
    D --> E[Publish Power BI app]
    E --> F[App audiences]
    F --> G[Entra security groups]
    B --> H[RLS / OLS]
    H --> I[Rows and objects each user can access]
```

Workspace quản lý hoạt động xây dựng và vận hành nội dung. App là bề mặt phân phối cho người tiêu thụ. Audience quyết định nội dung app nào được hiển thị cho từng nhóm. RLS/OLS kiểm soát dữ liệu bên trong semantic model. Các lớp này bổ sung cho nhau và không thay thế lẫn nhau.

### 2.3. Nguyên tắc thiết kế

- Cấp quyền workspace cho người cần cộng tác hoặc quản trị.
- Dùng app để phân phối nội dung đã được chọn tới người xem.
- Dùng audience để tổ chức nội dung theo persona hoặc nhu cầu.
- Dùng RLS/OLS để bảo vệ hàng hoặc đối tượng dữ liệu trong semantic model.
- Dùng Entra security groups để cấp và thu hồi quyền theo nhóm.
- Kiểm tra quyền thực tế bằng tài khoản đại diện trước khi phát hành.

## 3. Chọn workspace phù hợp

### 3.1. Workspace là nơi cộng tác

Workspace là vùng làm việc chứa các nội dung như report, semantic model, dashboard, dataflow và những artefact Power BI khác tùy cấu hình. Người được thêm vào workspace nhận quyền theo workspace role.

Không nên thêm toàn bộ người dùng doanh nghiệp vào workspace chỉ để họ xem một báo cáo. Người có workspace access có thể nhìn thấy các nội dung trong workspace theo role và quyền của họ. Nếu cần phân phối nội dung có kiểm soát, app thường phù hợp hơn.

### 3.2. Cách phân chia workspace

Có thể tổ chức theo domain, sản phẩm BI hoặc vòng đời triển khai:

| Cách tổ chức | Khi phù hợp | Ví dụ |
| --- | --- | --- |
| Theo domain nghiệp vụ | Có owner, dữ liệu và lịch phát hành riêng | Finance, Sales, Operations |
| Theo sản phẩm BI | Một nhóm sản phẩm có nhiều báo cáo liên quan | Customer 360, Executive Performance |
| Theo môi trường | Cần kiểm soát phát triển, kiểm thử và production | DEV, TEST, PROD |

Không cần tạo workspace riêng cho từng report nhỏ nếu cùng owner, cùng chu kỳ phát hành và cùng nhóm cộng tác. Ngược lại, không nên gom các nội dung có audience, mức nhạy cảm hoặc owner khác nhau vào một workspace quá rộng.

### 3.3. Ví dụ quy ước tên

| Loại | Tên ví dụ | Mục đích |
| --- | --- | --- |
| Development | `WS_FINANCE_DEV` | Phát triển và thử nghiệm |
| Test | `WS_FINANCE_TEST` | UAT và xác nhận nghiệp vụ |
| Production | `WS_FINANCE_PROD` | Nội dung được duyệt để vận hành |
| App | `APP_FINANCE_MANAGEMENT` | Phân phối báo cáo tài chính quản trị |

Tên workspace và app nên thể hiện domain, môi trường hoặc sản phẩm, tránh tên cá nhân hay tên tạm như “New Workspace 2”.

### 3.4. Tiêu chí lựa chọn

Trước khi tạo workspace, xác định:

- Business owner và technical owner.
- Nhóm người phát triển và người phê duyệt.
- Phân loại dữ liệu và mức nhạy cảm.
- Các semantic model và báo cáo phụ thuộc.
- Nhu cầu DEV/TEST/PROD và lịch phát hành.
- Nhóm người tiêu thụ và app dự kiến.
- Capacity, license và chính sách tenant liên quan.

## 4. Hiểu workspace roles

Power BI workspace có bốn role chính: Admin, Member, Contributor và Viewer. Các role này xác định quyền trong workspace, không chỉ quyền xem một báo cáo.

| Role | Khả năng điển hình | Đối tượng phù hợp |
| --- | --- | --- |
| Admin | Quản lý workspace, thành viên, role và cài đặt; quản lý nội dung và app | Workspace owner hoặc quản trị viên được chỉ định |
| Member | Tạo/chỉnh sửa nội dung, quản lý quyền ở phạm vi được cấp và publish/update app | BI lead hoặc người chịu trách nhiệm phát hành |
| Contributor | Tạo và chỉnh sửa nội dung trong workspace; không có đầy đủ quyền quản trị và phát hành app như Member/Admin | Report author hoặc developer |
| Viewer | Xem và tương tác với nội dung được cấp trong workspace; không chỉnh sửa nội dung workspace | Người cần xem toàn bộ nội dung workspace nhưng không phát triển |

Quyền chi tiết có thể phụ thuộc loại artefact, cài đặt tenant và thay đổi sản phẩm. Khi thiết kế phân quyền production, hãy kiểm tra quyền hiện hành trong giao diện và tài liệu quản trị của tenant.

### 4.1. Nguyên tắc cấp role

- Admin: giữ số lượng nhỏ, có owner dự phòng.
- Member: chỉ cấp cho người cần quản lý nội dung hoặc phát hành app.
- Contributor: cấp cho người cần tạo hoặc chỉnh sửa nội dung.
- Viewer: chỉ dùng khi người dùng cần truy cập workspace; với người tiêu thụ rộng, cân nhắc app.

Không cấp Member hoặc Admin chỉ để người dùng tải dữ liệu hay xem report. Hãy xác định quyền cụ thể cần thiết và cấp đúng lớp quyền.

### 4.2. Workspace role và RLS

Đây là điểm bảo mật quan trọng:

- RLS được áp dụng cho người dùng truy cập với quyền Viewer hoặc qua app theo ngữ cảnh tiêu thụ.
- Workspace Admin, Member và Contributor có quyền chỉnh sửa nội dung và không bị giới hạn bởi RLS theo cách người xem bị giới hạn.

Vì vậy, nếu cần kiểm tra RLS cho một quản lý vùng, hãy kiểm tra họ là Viewer/app consumer trong môi trường kiểm thử. Nếu thêm họ vào workspace với Member hoặc Contributor, kết quả kiểm tra có thể không phản ánh trải nghiệm người xem thật.

### 4.3. Không dùng workspace Viewer để thay thế app một cách máy móc

Viewer vẫn có thể nhìn thấy các artefact trong workspace mà họ được cấp quyền. Nếu hai nhóm người xem cần các tập báo cáo khác nhau, hãy cân nhắc app audiences hoặc các app/workspace tách biệt phù hợp. Việc chỉ ẩn một report trong app không bảo vệ dữ liệu hàng bên trong semantic model.

## 5. Phân phối bằng Power BI app

### 5.1. App dành cho người tiêu thụ

Power BI app là gói nội dung được publish từ workspace để người dùng tiêu thụ. Người nhận app không cần trở thành thành viên workspace chỉ để xem nội dung app.

App giúp:

- Chọn nội dung đã được duyệt để phân phối.
- Tổ chức báo cáo theo mục tiêu hoặc nhóm người dùng.
- Cung cấp một điểm truy cập ổn định cho người tiêu thụ.
- Quản lý nội dung và audience theo phiên bản app.
- Giảm việc cấp quyền workspace cho số lượng lớn người xem.

Khi nội dung trong workspace thay đổi, người phát hành cần kiểm tra và cập nhật app theo quy trình. Không giả định mọi chỉnh sửa trong workspace tự động trở thành nội dung app đang phát hành.

### 5.2. Khi nào nên dùng app?

Dùng app khi:

- Báo cáo đã qua kiểm thử và có owner.
- Có nhiều người tiêu thụ không tham gia phát triển.
- Cần phân nhóm người xem theo vai trò.
- Muốn có điểm truy cập chung thay vì chia sẻ từng report rời rạc.
- Cần quản lý phát hành và cập nhật nội dung.

Không nhất thiết tạo app cho mọi báo cáo thử nghiệm hoặc báo cáo cá nhân. App nên đại diện cho một sản phẩm báo cáo có người dùng và quy trình vận hành rõ.

### 5.3. Workspace và app khác nhau ở đâu?

| Tình huống | Workspace | App |
| --- | --- | --- |
| Phát triển report | Phù hợp | Không phải nơi soạn nội dung |
| Quản lý semantic model | Phù hợp | Người tiêu thụ dùng model qua quyền được cấp |
| Cộng tác BI team | Phù hợp | Không phải mục đích chính |
| Phân phối nội dung đã duyệt | Có thể, nhưng cần cấp quyền workspace | Phù hợp |
| Tách nhóm người xem theo nội dung | Có thể cần workspace riêng | Có thể dùng audiences |
| RLS theo dữ liệu người dùng | Semantic model thực thi | Semantic model vẫn thực thi |

## 6. Thiết kế app audiences

### 6.1. Audience giải quyết điều gì?

Một app có thể có nhiều audience để hiển thị các tập nội dung khác nhau cho các nhóm người dùng. Ví dụ:

- Ban điều hành xem Executive Summary và Financial Performance.
- Trưởng đơn vị xem báo cáo chi phí và hiệu quả đơn vị.
- Finance team xem báo cáo đối soát và chi tiết quản trị.

Mỗi audience có danh sách nội dung được hiển thị và nhóm người dùng được gán. Việc thiết kế audience cần dựa trên nhiệm vụ và nội dung cần xem, không chỉ dựa trên chức danh.

### 6.2. Audience không phải RLS

Audience kiểm soát **người dùng nhìn thấy nội dung app nào**. RLS kiểm soát **người dùng nhìn thấy những hàng dữ liệu nào** trong semantic model.

Ví dụ, audience “North Managers” có thể chỉ nhìn thấy báo cáo hiệu quả vùng trong app. Nhưng nếu semantic model chứa toàn bộ vùng, RLS vẫn cần giới hạn người quản lý North chỉ xem dữ liệu North.

Ẩn một trang, report hoặc mục điều hướng trong audience không thay thế kiểm soát quyền dữ liệu. Không đưa thông tin nhạy cảm vào một report chỉ vì report đó đang bị ẩn khỏi một audience.

### 6.3. Thiết kế audience theo persona

| App | Audience | Nội dung gợi ý | Nhóm người nhận |
| --- | --- | --- | --- |
| Finance Management | Executive | P&L summary, cash overview, forecast | `SG_FIN_EXEC_VIEW` |
| Finance Management | Department Managers | Department budget, expense variance | `SG_FIN_MGR_VIEW` |
| Finance Management | Finance Analysts | Reconciliation, account detail, close status | `SG_FIN_ANALYST_VIEW` |

Nếu một người cần nhiều nhóm nội dung, hãy kiểm tra cách app xử lý thành viên thuộc nhiều audience và thử bằng tài khoản thực tế trước khi phát hành.

### 6.4. Tránh tạo quá nhiều audience

Không tạo một audience cho mỗi cá nhân hoặc mỗi report nếu nhu cầu có thể được nhóm theo persona. Quá nhiều audience làm tăng độ phức tạp của việc kiểm thử và bảo trì.

Nếu hai nhóm cần tập nội dung gần như giống nhau nhưng phạm vi hàng dữ liệu khác nhau, có thể dùng cùng một audience và RLS khác nhau. Nếu hai nhóm cần các báo cáo hoặc trải nghiệm hoàn toàn khác, audience riêng hoặc app riêng có thể dễ quản trị hơn.

## 7. Tổ chức nhóm người nhận bằng Microsoft Entra

### 7.1. Vì sao nên cấp quyền qua nhóm?

Thay vì thêm từng cá nhân vào workspace hoặc app, tổ chức có thể dùng nhóm Microsoft Entra để quản lý thành viên theo vai trò, phòng ban hoặc phạm vi dữ liệu.

Lợi ích:

- Cấp quyền nhất quán cho nhiều người.
- Dễ onboarding và offboarding.
- Có owner quản lý thành viên nhóm.
- Dễ rà soát và chứng minh ai được truy cập.
- Hạn chế quên thu hồi quyền trực tiếp khi nhân viên chuyển bộ phận.

Với phân phối BI có quản trị, Entra security group thường là lựa chọn phù hợp để đại diện một nhóm người dùng có mục đích và owner rõ ràng.

### 7.2. Quy ước tên nhóm

| Tên nhóm ví dụ | Mục đích |
| --- | --- |
| `SG_PBI_FINANCE_WS_ADMIN` | Quản trị workspace Finance |
| `SG_PBI_FINANCE_WS_DEV` | Người phát triển nội dung Finance |
| `SG_PBI_FINANCE_APP_EXEC` | Người nhận app audience Executive |
| `SG_PBI_FINANCE_APP_MGR` | Người nhận app audience Department Managers |
| `SG_PBI_FINANCE_RLS_NORTH` | Người dùng có phạm vi dữ liệu North |
| `SG_PBI_FINANCE_MODEL_BUILD` | Người cần Build trên semantic model Finance |

Tên nhóm cần thể hiện hệ thống, domain, mục đích và phạm vi. Không dùng nhóm chung như “All Staff” cho dữ liệu nhạy cảm nếu không có lý do được duyệt.

### 7.3. Phân tách nhóm theo mục đích

Một nhóm có thể được gán vào app audience, workspace role hoặc RLS role, nhưng không nên dùng chung một nhóm cho mọi quyền nếu các mục đích có vòng đời khác nhau.

Ví dụ:

- Nhóm cộng tác workspace: thành viên cần sửa hoặc phát hành nội dung.
- Nhóm app consumer: người cần xem báo cáo.
- Nhóm RLS: nhóm xác định phạm vi hàng dữ liệu.
- Nhóm Build: người cần tạo báo cáo mới dựa trên semantic model.

Phân tách giúp thu hồi quyền Build mà không vô tình loại người dùng khỏi app, hoặc thay đổi audience mà không làm thay đổi workspace role.

### 7.4. Quản trị thành viên nhóm

Mỗi nhóm nên có:

- Business owner xác nhận nhu cầu.
- Group owner quản lý thành viên.
- Mục đích và phạm vi truy cập.
- Quy trình yêu cầu và phê duyệt.
- Ngày rà soát định kỳ.
- Quy trình xử lý nhân viên chuyển vai trò hoặc nghỉ việc.

Không tự thêm người vào nhóm nhạy cảm nếu không có phê duyệt theo chính sách tổ chức.

## 8. Phân biệt Read, Build và Reshare

### 8.1. Read

Read cho phép người dùng đọc hoặc tiêu thụ semantic model theo quyền được cấp. Đây là nền tảng để report truy vấn model. Người xem app thường cần quyền đọc nội dung và dữ liệu tương ứng để sử dụng báo cáo.

### 8.2. Build

Build cho phép người dùng tạo nội dung mới dựa trên semantic model, chẳng hạn tạo report riêng hoặc dùng model trong các trải nghiệm phân tích được hỗ trợ.

Build rộng hơn nhu cầu chỉ xem dashboard. Chỉ cấp cho analyst hoặc power user có nhiệm vụ rõ ràng. Build không tự động biến người dùng thành workspace Contributor hoặc Member và cũng không tự bỏ qua RLS của semantic model. Người dùng có thể tạo nội dung mới nhưng dữ liệu họ truy vấn vẫn phải chịu các quy tắc bảo mật áp dụng cho danh tính đó.

### 8.3. Reshare

Reshare cho phép người được cấp quyền chia sẻ lại nội dung hoặc quyền truy cập tương ứng trong phạm vi Power BI hỗ trợ. Quyền này có thể mở rộng audience ngoài nhóm dự kiến, nên cần cấp có kiểm soát.

### 8.4. Nguyên tắc cấp quyền semantic model

| Nhu cầu | Quyền cân nhắc |
| --- | --- |
| Chỉ xem báo cáo đã phát hành | Read theo app/report access |
| Tạo report mới từ semantic model | Build cùng quyền đọc cần thiết |
| Chia sẻ lại cho người khác | Reshare chỉ khi có nhu cầu được duyệt |
| Phát triển hoặc sửa model | Workspace role phù hợp và quyền xây dựng |

Không cấp Build hoặc Reshare mặc định cho mọi người nhận app. Quyền cụ thể có thể được cấu hình tại app, report hoặc semantic model; cần kiểm tra effective access để tránh quyền trực tiếp và quyền nhóm cộng dồn ngoài dự kiến.

## 9. Kết hợp workspace, app audience và RLS

### 9.1. Ba lớp có mục đích khác nhau

| Lớp | Kiểm soát | Ví dụ |
| --- | --- | --- |
| Workspace role | Ai được quản trị hoặc chỉnh sửa nội dung workspace | BI developers là Contributor |
| App audience | Ai nhìn thấy tập report nào trong app | Finance managers thấy Department Budget |
| RLS | Ai nhìn thấy hàng dữ liệu nào trong semantic model | Manager North chỉ thấy Region = North |

Để kiểm soát truy cập đúng, cần thiết kế cả ba lớp. Một người có thể được cấp quyền qua nhiều đường, vì vậy phải kiểm tra quyền hiệu lực chứ không chỉ một danh sách nhóm.

### 9.2. RLS tĩnh và động

RLS tĩnh gán người dùng hoặc nhóm vào một role có bộ lọc cố định. RLS động dùng bảng ánh xạ người dùng với phạm vi dữ liệu, thường dựa trên danh tính đăng nhập như USERPRINCIPALNAME().

Ví dụ bảng ánh xạ:

| UserPrincipalName | Region |
| --- | --- |
| manager.north@example.com | North |
| manager.south@example.com | South |

Trong triển khai thật, không hard-code email vào nhiều công thức nếu có thể quản lý mapping table và group membership tập trung. Bảng ánh xạ phải có owner, quy trình cập nhật và kiểm tra người dùng không được map nhầm nhiều phạm vi.

### 9.3. Quy tắc quan trọng về workspace role

Workspace Admin, Member và Contributor có quyền chỉnh sửa nội dung và không bị giới hạn bởi RLS như người xem. RLS áp dụng cho người tiêu thụ và workspace Viewer theo ngữ cảnh được hỗ trợ.

Vì vậy:

- Không thêm người cần giới hạn theo vùng vào Member/Contributor chỉ để họ xem báo cáo.
- Dùng app access hoặc Viewer khi họ chỉ cần tiêu thụ nội dung.
- Kiểm tra RLS bằng Test as role và tài khoản thực tế.
- Xác minh cả app consumer và workspace Viewer nếu hai đường truy cập cùng tồn tại.

### 9.4. Object-Level Security

Object-Level Security (OLS) có thể giới hạn việc xem một số bảng hoặc cột trong semantic model khi giải pháp và công cụ hỗ trợ. OLS khác RLS: RLS lọc hàng, OLS giới hạn đối tượng mô hình. Cả hai cần được kiểm thử cùng quyền workspace, app và Build.

## 10. License, capacity và tenant settings

Quyền truy cập nội dung không đồng nghĩa người dùng tự động có đủ license để mở nội dung. Trước khi phát hành app, cần xác minh:

- License của người tạo, người publish và người tiêu thụ.
- Workspace có nằm trên capacity đủ điều kiện cho cách tiêu thụ dự kiến không.
- Chính sách Premium/Fabric capacity và loại license áp dụng.
- Nếu dùng Premium Per User (PPU), người nhận có đáp ứng yêu cầu PPU không.
- Tenant settings cho phép app, export, sharing và external guest theo nhu cầu không.
- Quyền truy cập nguồn dữ liệu và semantic model có được cấu hình đúng không.

Điều kiện license và capacity có thể thay đổi theo SKU, loại workspace và chính sách dịch vụ. Không dùng một giả định license chung cho mọi tenant. Hãy xác minh với Power BI/Fabric administrator trước khi cam kết số lượng người dùng hoặc phương thức phân phối.

## 11. Chia sẻ với người dùng bên ngoài tổ chức

Nếu app hoặc report cần chia sẻ cho đối tác/khách hàng:

1. Xác định mục đích và dữ liệu được phép chia sẻ.
2. Xác nhận tenant cho phép external sharing và Microsoft Entra B2B.
3. Dùng guest identity và nhóm truy cập có owner.
4. Kiểm tra license/capacity cho guest theo chính sách hiện hành.
5. Áp dụng RLS nếu nhiều đối tác dùng chung semantic model.
6. Kiểm tra export, download, reshare và các đường truy cập phụ.
7. Đặt ngày hết hạn hoặc lịch rà soát quyền.
8. Thu hồi guest access khi hợp đồng hoặc mục đích kết thúc.

Không dùng Publish to web cho báo cáo nội bộ hoặc dữ liệu nhạy cảm. Publish to web tạo khả năng truy cập công khai trên Internet và không phải cơ chế phân phối có xác thực.

## 12. Quy trình chọn workspace, app và audience

### 12.1. Từ nhu cầu đến thiết kế quyền

1. Xác định sản phẩm báo cáo, business owner và technical owner.
2. Phân loại dữ liệu và mức nhạy cảm.
3. Xác định người phát triển, người phê duyệt và người tiêu thụ.
4. Chọn workspace theo domain và môi trường.
5. Gán workspace role cho nhóm cộng tác tối thiểu.
6. Chọn nội dung được phép phát hành trong app.
7. Nhóm người tiêu thụ thành audiences theo nhiệm vụ.
8. Tạo hoặc tái sử dụng Entra security groups có owner.
9. Cấu hình Read, Build, Reshare và RLS/OLS theo nhu cầu.
10. Kiểm tra license, capacity và tenant settings.
11. Kiểm thử bằng tài khoản đại diện cho từng persona.
12. Publish/update app và thông báo theo quy trình.
13. Lưu ma trận quyền, owner và ngày rà soát.

### 12.2. Ma trận quyết định

| Câu hỏi | Nếu có | Hướng thiết kế |
| --- | --- | --- |
| Người dùng cần chỉnh sửa report/model? | Có | Workspace Contributor/Member theo nhiệm vụ |
| Người dùng chỉ cần xem nội dung đã duyệt? | Có | Power BI app |
| Nhóm người xem cần các tập report khác nhau? | Có | App audiences hoặc app riêng |
| Cùng report nhưng mỗi người chỉ xem một vùng? | Có | RLS trong semantic model |
| Người dùng cần tạo report mới từ model? | Có | Cấp Build có kiểm soát |
| Người dùng cần chia sẻ lại? | Có | Xem xét Reshare và phê duyệt |
| Có guest hoặc đối tác? | Có | Entra B2B, tenant setting, license và rà soát |

## 13. Kiểm thử quyền trước khi phát hành

### 13.1. Xây ma trận kiểm thử

| Persona kiểm thử | Workspace role | App audience | Phạm vi RLS kỳ vọng | Build |
| --- | --- | --- | --- | --- |
| BI Developer | Contributor | Không cần app | Không dùng để xác nhận RLS người xem | Theo nhiệm vụ |
| Finance Executive | Không có workspace access | Executive | Toàn công ty theo quyền được duyệt | Không mặc định |
| North Manager | Không có workspace access hoặc Viewer | Department Managers | Chỉ North | Không mặc định |
| Finance Analyst | Viewer hoặc workspace role theo nhiệm vụ | Finance Analysts | Phạm vi Finance được duyệt | Chỉ khi cần |
| External Partner | Không có workspace access | Audience riêng hoặc app riêng | Chỉ dữ liệu đối tác | Không mặc định |

### 13.2. Các bước kiểm thử

- Dùng Test as role để xác minh biểu thức RLS trong semantic model.
- Dùng tài khoản thử nghiệm thực tế thuộc từng Entra group.
- Xác minh người dùng nhìn thấy đúng app và đúng audience content.
- Kiểm tra một người thuộc nhiều nhóm có quyền cộng dồn như dự kiến không.
- Kiểm tra trực tiếp URL report/semantic model để phát hiện đường truy cập ngoài app.
- Xác nhận người dùng không có direct share hoặc workspace access khác làm mở rộng nội dung ngoài audience dự kiến.
- Kiểm tra Build, export, reshare và Analyze in Excel nếu được cấp.
- Kiểm tra RLS khi truy cập từ app và khi truy cập qua workspace Viewer.
- Kiểm tra người dùng không có quyền nhận thông báo/access denied phù hợp.
- Kiểm tra license/capacity bằng tài khoản có license thực tế.

Test as role không thay thế kiểm thử bằng tài khoản người dùng thật. Cần kiểm tra cả membership, workspace role, app audience và quyền trực tiếp đã cấp trước đó.

### 13.3. Kiểm tra quyền cộng dồn

Một người có thể đồng thời thuộc nhóm app audience, nhóm RLS và nhóm Build. Nếu họ cũng được thêm trực tiếp vào workspace với Contributor, RLS có thể không giới hạn họ như mong muốn. Kiểm tra tất cả đường cấp quyền, bao gồm:

- Thành viên nhóm Entra.
- Workspace role trực tiếp hoặc qua nhóm.
- App audience.
- Report share.
- Semantic model Read/Build/Reshare.
- Guest access.

## 14. Quản trị vòng đời quyền truy cập

### 14.1. Yêu cầu và phê duyệt

Một yêu cầu truy cập nên có:

- Người yêu cầu và bộ phận.
- Báo cáo/app/workspace cần truy cập.
- Mục đích công việc.
- Phạm vi dữ liệu cần xem.
- Quyền cần thiết: xem, phát triển, Build hoặc Reshare.
- Người quản lý phê duyệt và data owner nếu dữ liệu nhạy cảm.
- Thời hạn hoặc ngày rà soát.

### 14.2. Rà soát định kỳ

Rà soát:

- Admin/Member/Contributor của workspace.
- Thành viên từng app audience.
- Thành viên nhóm RLS.
- Quyền Build và Reshare.
- Guest accounts.
- Direct shares và quyền cấp ngoài nhóm.
- Nhóm không còn owner hoặc không còn mục đích.

### 14.3. Thu hồi quyền

Khi người dùng chuyển bộ phận hoặc nghỉ việc:

1. Cập nhật trạng thái danh tính trong Entra theo quy trình IAM.
2. Loại khỏi nhóm không còn phù hợp.
3. Kiểm tra quyền được cấp trực tiếp trong Power BI.
4. Xóa khỏi workspace hoặc app audience nếu còn sót.
5. Kiểm tra quyền semantic model và guest access.
6. Xác nhận người dùng không còn truy cập nội dung.
7. Ghi lại thời điểm và người thực hiện.

Chỉ xóa người khỏi một nhóm chưa chắc đã thu hồi toàn bộ quyền nếu họ còn được cấp qua nhóm khác hoặc share trực tiếp.

## 15. Lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Người xem nhìn thấy nhiều report hơn dự kiến | Được thêm vào workspace Viewer hoặc audience quá rộng | Kiểm tra workspace membership và audience content |
| Người dùng thấy app nhưng không mở được report | Thiếu quyền model, license hoặc quyền truy cập phụ thuộc | Kiểm tra effective access, semantic model và license |
| Manager North thấy dữ liệu South | RLS chưa gán đúng hoặc người dùng có workspace role chỉnh sửa | Kiểm tra role, group mapping và đường truy cập |
| RLS Test as role đúng nhưng user thật thấy khác | Membership hoặc quyền cộng dồn khác | Kiểm tra account, Entra groups và workspace role thực tế |
| User có thể tạo report mới ngoài dự kiến | Được cấp Build | Rà soát semantic model permissions |
| User chia sẻ lại nội dung | Có Reshare hoặc quyền chia sẻ khác | Kiểm tra và thu hồi quyền không cần thiết |
| App audience không thấy nội dung mới | App chưa được update/publish hoặc content chưa gán audience | Kiểm tra app content và cập nhật app |
| Người nhận không mở được app | License/capacity hoặc tenant settings không phù hợp | Xác minh SKU, capacity và chính sách tenant |
| Guest không truy cập được | B2B chưa được phép, identity/license thiếu | Kiểm tra tenant settings, guest và license |
| Người đã rời nhóm vẫn truy cập | Direct share hoặc nhóm khác vẫn cấp quyền | Rà soát tất cả access paths |

## 16. Bài thực hành: phân phối app Finance theo nhóm người nhận

**Tình huống:** doanh nghiệp có workspace `WS_FINANCE_PROD` chứa ba báo cáo:

- Executive P&L: tổng hợp doanh thu, lợi nhuận và forecast toàn công ty.
- Department Budget: thực tế so với ngân sách theo phòng ban.
- Account Reconciliation: đối soát tài khoản và trạng thái khóa sổ, chỉ dành cho Finance.

Các nhóm người dùng:

- Ban điều hành cần Executive P&L.
- Trưởng phòng ban chỉ xem chi phí và ngân sách của phòng mình.
- Finance Analysts cần cả ba báo cáo và có thể cần Build để tạo phân tích bổ sung.
- BI Developers phát triển và duy trì nội dung.

Semantic model có dữ liệu của nhiều phòng ban. Bảng RLS ánh xạ người dùng quản lý với DepartmentID. Dữ liệu tài khoản chi tiết được phân loại nhạy cảm. Tổ chức muốn người xem không tham gia chỉnh sửa workspace.

**Yêu cầu:**

1. Chọn workspace roles cho BI Developers và xác định ai cần Admin/Member/Contributor.
2. Thiết kế Power BI app và audiences cho Executive, Department Managers và Finance Analysts.
3. Đề xuất Entra security groups cho từng audience và workspace role.
4. Xác định nhóm nào cần RLS và phạm vi dữ liệu tương ứng.
5. Quyết định có cấp Build cho Finance Analysts không và điều kiện nào phải có.
6. Giải thích vì sao không thêm Department Managers thành Contributor.
7. Liệt kê license, capacity và tenant settings cần xác minh.
8. Lập ma trận kiểm thử quyền trước khi publish app.
9. Nêu quy trình thu hồi quyền khi trưởng phòng chuyển bộ phận.

### 16.1. Phần tự đối chiếu

- BI Developers cần quyền chỉnh sửa; có thể dùng Contributor. Chỉ người chịu trách nhiệm quản trị hoặc phát hành app mới cần Member/Admin. Giữ Admin ở số lượng nhỏ.
- Tạo một app Finance Management với ba audiences. Executive chỉ thấy Executive P&L; Department Managers thấy Department Budget; Finance Analysts thấy cả ba report.
- Nhóm ví dụ: `SG_PBI_FINANCE_WS_DEV`, `SG_PBI_FINANCE_APP_EXEC`, `SG_PBI_FINANCE_APP_MGR`, `SG_PBI_FINANCE_APP_ANALYST` và các nhóm RLS theo DepartmentID.
- Department Managers cần RLS để chỉ thấy phòng ban của mình. Audience chỉ giới hạn report nào hiển thị; nó không lọc các hàng DepartmentID.
- Finance Analysts chỉ được cấp Build nếu nhiệm vụ yêu cầu tạo report mới từ semantic model và data owner chấp thuận. Không cấp Reshare nếu không có nhu cầu chia sẻ lại.
- Không thêm Department Managers vào Contributor vì Contributor có quyền chỉnh sửa và không bị RLS giới hạn như người xem.
- Xác minh license người tạo/người xem, capacity, PPU nếu áp dụng, tenant app/sharing settings và quyền truy cập nguồn.
- Kiểm thử bằng tài khoản Executive, hai Department Managers ở hai phòng ban khác nhau, Finance Analyst và BI Developer; xác nhận audience, RLS, Build, export và workspace role.
- Khi trưởng phòng chuyển bộ phận, cập nhật Entra group membership, rà soát direct share và quyền khác, xác minh phạm vi mới bằng tài khoản thực tế và lưu audit trail.

**Ghi nhớ:** Workspace dành cho cộng tác và quản trị nội dung; app dành cho phân phối; audience chọn nội dung người dùng nhìn thấy; Entra groups giúp quản lý thành viên; RLS/OLS bảo vệ dữ liệu trong semantic model. Hãy cấp quyền theo nhiệm vụ tối thiểu, kiểm tra mọi đường cấp quyền và xác minh bằng tài khoản người dùng thực tế trước khi phát hành.
