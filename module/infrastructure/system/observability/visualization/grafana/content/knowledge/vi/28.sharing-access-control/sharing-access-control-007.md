# Phân biệt quyền thư mục, dashboard với quyền truy vấn nguồn dữ liệu

> **Chương:** Chia sẻ và phân quyền  
> **Module:** `OBSERVABILITY_VISUALIZATION_GRAFANA`  
> **Phạm vi:** Thiết kế dashboard Grafana để truy vấn và trực quan hóa metrics, logs và traces từ Prometheus, Loki, Tempo hoặc nguồn tương thích. Người học sử dụng Explore, panels, variables, transformations, liên kết tín hiệu, phân quyền và provisioning để phân tích sự cố hệ thống.

Một nhóm vận hành đặt dashboard **Payments | Error investigation** trong thư mục **Payments Restricted** và chỉ cho nhóm Payments quyền View. Người quản trị tưởng rằng một người thuộc nhóm Checkout, không thấy dashboard này, cũng không thể đọc dữ liệu thanh toán trong Prometheus hoặc Loki. Nhưng ở cấu hình Grafana mặc định, **quyền xem dashboard và quyền truy vấn datasource là hai cơ chế riêng**. Nếu người dùng vẫn có quyền truy vấn cùng datasource, họ có thể truy vấn dữ liệu được backend cho phép qua những đường truy cập hợp lệ khác, dù không có quyền xem dashboard Payments.

Ngược lại, một người có quyền View dashboard chưa chắc xem được tất cả panels: nếu datasource Prometheus/Loki/Tempo bị giới hạn quyền Query, panel có thể báo lỗi truy cập. **Link tới dashboard không cấp quyền xem; quyền xem dashboard không tự cấp quyền Query trên datasource bị hạn chế; quyền Query không tự cấp quyền sửa dashboard.**

Bài học tập trung vào ba lớp bảo vệ thường bị nhầm với nhau:

1. **Folder permissions:** ai được duyệt, xem, sửa và quản trị một nhánh tài nguyên Grafana?
2. **Dashboard permissions:** ai được xem, sửa hoặc quản lý quyền của một dashboard cụ thể?
3. **Data source query permissions:** ai được gửi truy vấn qua một datasource, bất kể truy vấn ấy đến từ dashboard nào?

Ngoài ba lớp, **backend authorization, tenant isolation và label-based access control** có thể quyết định dữ liệu thực sự được trả về. Đây là điểm then chốt với observability: một Prometheus datasource có thể chứa metrics của nhiều service; Loki có thể chứa logs nhạy cảm; Tempo có thể chứa attributes có thông tin định danh.

**Kết quả học tập:** Người học có thể vẽ ranh giới quyền ba lớp; giải thích kế thừa folder và quyền hiệu lực của dashboard; nhận diện default datasource query access; biết khác biệt giữa Grafana OSS và Enterprise/Cloud; kiểm tra Data source Query/Edit/Admin; phân biệt RBAC/LBAC/backend tenant; thiết kế quyền tối thiểu cho metrics/logs/traces; kiểm thử với các tài khoản đại diện; xử lý tình huống dashboard hiển thị nhưng query bị từ chối hoặc dashboard bị ẩn mà datasource vẫn truy vấn được.

## 1. Mô hình quyền ba lớp

~~~mermaid
flowchart TD
    U["Người dùng / team / service account"] --> F{"Folder permission?"}
    F -->|"View trở lên"| D{"Dashboard permission hiệu lực?"}
    F -->|"Không đủ"| X["Không duyệt được folder hoặc dashboard"]
    D -->|"Đủ quyền View"| P["Panel được hiển thị"]
    D -->|"Không đủ"| Y["Không thể mở dashboard"]
    P --> Q{"Datasource Query permission?"}
    Q -->|"Không"| ERR["Panel báo lỗi truy vấn/quyền"]
    Q -->|"Có"| B{"Backend token / tenant / LBAC cho phép dữ liệu?"}
    B -->|"Không"| DENY["403 / No data / giới hạn phạm vi, tùy backend"]
    B -->|"Có"| OK["Dữ liệu được trả về và trực quan hóa"]
    U --> API["Đường truy vấn hợp lệ khác"]
    API --> Q
~~~

Sơ đồ thể hiện những kiểm tra cần thực hiện, **không phải mọi yêu cầu API phải đi qua folder và dashboard**. Một người có khả năng gọi datasource query API hoặc dùng giao diện được cấp quyền có thể đi tới kiểm tra Query mà không cần mở một dashboard cụ thể. Đây chính là lý do **folder/dashboard permissions không thay thế datasource permissions**.

### Ba câu hỏi độc lập

| Câu hỏi | Quyền liên quan | Dấu hiệu kiểm tra |
|---|---|---|
| Người dùng thấy thư mục chứa dashboard không? | Folder View/Edit/Admin | Duyệt được trong Dashboards |
| Người dùng mở hoặc sửa dashboard được không? | Effective dashboard View/Edit/Admin | Dashboard mở được; nút Save/Edit theo quyền |
| Người dùng gửi PromQL/LogQL/TraceQL qua datasource được không? | Datasource Query/Edit/Admin, RBAC và backend authorization | Query thành công, 403 hoặc dữ liệu bị giới hạn |

Một người có thể **không** xem dashboard nhạy cảm nhưng **vẫn** truy vấn datasource dùng chung. Một người có thể **xem** dashboard nhưng không truy vấn được datasource hạn chế. Chỉ xét một cột để kết luận bảo mật là chưa đủ.

## 2. Tài nguyên, vai trò và quyền: không phải một khái niệm

Grafana có các **basic organization roles** như Viewer, Editor và Admin. Ngoài ra, người dùng có thể nhận grants trực tiếp hoặc qua team; Enterprise/Cloud hỗ trợ RBAC chi tiết bằng fixed/custom roles và action scopes.

| Cấp | Ví dụ đối tượng | Quyền/điều khiển |
|---|---|---|
| Organization role | Viewer / Editor / Admin | Quyền cơ bản trong tổ chức |
| Team membership | Checkout Team / Payments Team | Gán quyền theo nhóm |
| Folder grant | View/Edit/Admin trên Payments Restricted | Kế thừa xuống subfolders/dashboards |
| Dashboard grant | View/Edit/Admin của dashboard cụ thể | Quyền với tài nguyên dashboard |
| Data source permission | Query/Edit/Admin đối với Loki Payments | Quyền thao tác datasource |
| Data source RBAC scope | `datasources:query` theo nguồn | Kiểm soát actions/scopes có hỗ trợ |
| Backend authorization | Tempo tenant hoặc Loki access policy | Dữ liệu nào backend cho trả |

### “Editor” không đồng nghĩa “sửa tất cả”

Nếu người dùng có basic role Editor, quyền thực tế vẫn phụ thuộc grants/folders và các chính sách RBAC được áp dụng. Khi một Editor đã có quyền Edit từ folder cha hoặc rule tổng quát, cố gán View riêng trên dashboard con **không làm giảm quyền cao hơn**. Muốn hạn chế sửa thực sự phải kiểm tra toàn bộ quyền hiệu lực, không chỉ rule trực tiếp trên dashboard.

### “Viewer” không đồng nghĩa “không truy vấn dữ liệu”

Theo tài liệu Grafana, mặc định người dùng trong organization, bao gồm Viewer, có khả năng **Query datasource của organization**. Điều đó không có nghĩa Viewer mặc định có quyền mở toàn bộ giao diện Explore như Editor; quyền sử dụng một UI và quyền gửi truy vấn qua datasource là những quyền khác nhau. Không dựa vào việc Viewer không thấy menu Explore để kết luận datasource đã được bảo vệ.

## 3. Quyền thư mục (Folder permissions) quản lý những gì?

Folder là đơn vị tổ chức và phân quyền cho dashboards cùng một số tài nguyên Grafana liên quan. Quyền đặt trên folder áp dụng cho **folder, các subfolders và tài nguyên bên trong**, bao gồm dashboards và những đối tượng được hỗ trợ như Library panels, alert rules, annotations.

### Ba cấp quyền

| Quyền | Khả năng điển hình |
|---|---|
| **View** | Xem folder, dashboards và tài nguyên tương ứng được phép |
| **Edit** | View + tạo/sửa dashboards và nhiều tài nguyên thuộc folder; quản lý nội dung theo chức năng được hỗ trợ |
| **Admin** | Edit + quản lý permissions của folder/dashboard theo quyền được cấp |

Tên action chi tiết khác nhau tùy loại tài nguyên, phiên bản và edition. Không xem quyền Edit là chỉ “chỉnh màu biểu đồ”: theo tài liệu Grafana hiện hành, Edit trên folder có thể liên quan đến tạo subfolder và xóa/sửa một số tài nguyên. Vì vậy cấp quyền Edit cho team phải có chủ đích.

### Ví dụ cây thư mục

~~~text
Operations
├── Shared Dashboards
│   ├── Fleet Overview
│   └── Availability
├── Checkout Team
│   ├── Service Monitoring
│   └── Incident Diagnostics
└── Payments Restricted
    ├── Service Monitoring
    └── Sensitive Logs
~~~

Nếu team All-Editors có quyền Edit ở folder `Operations`, họ **kế thừa Edit** xuống cả `Payments Restricted`. Thêm rule View hoặc xóa rule Edit riêng ở folder con không phải cách chặn quyền cha đã được cấp.

### Nguyên tắc kế thừa

> **Quyền từ folder cha chảy xuống folder con; không thể dùng một grant thấp ở con để phủ định grant cao của cha.**

Nếu một nhóm không được xem tài nguyên Payments, hãy tránh đặt nó dưới một folder cha mà nhóm ấy đã có View/Edit. Thiết kế cây folder phải phản ánh **security boundary** ngay từ cấp phù hợp.

## 4. Quyền dashboard (Dashboard permissions) quản lý những gì?

Dashboard permissions áp dụng cho **một dashboard cụ thể**. Chúng có thể được dùng để cấp View/Edit/Admin cho user, team hoặc role khi không có grant tương ứng từ folder, hoặc để cấp thêm quyền phù hợp.

### Cách hiểu

| Tác vụ | Folder permission | Dashboard permission |
|---|---|---|
| Cho cả team xem nhiều dashboards trong một nhánh | Rất phù hợp | Cần nhiều grant nếu dùng từng dashboard |
| Cấp Edit một dashboard đơn lẻ cho user Viewer | Có thể nhưng ảnh hưởng cả folder | Phù hợp nếu không có rule kế thừa mâu thuẫn |
| Quản lý quyền cho mọi dashboard trong nhánh | Folder Admin | Không thay thế quản lý toàn nhánh |
| Giảm Edit trên dashboard đang kế thừa Edit từ folder | Không thể chỉ bằng folder con | Không thể phủ định grant cao đã kế thừa |
| Chặn truy vấn Loki ngoài dashboard | Không | Không |

### Quyền hiệu lực và quy tắc “cao hơn thắng”

Theo tài liệu Grafana, **người dùng nhận mức quyền cao nhất trong các grants áp dụng cho tài nguyên**, xét organization role, team, folder và dashboard. Ví dụ:

- Viewer được team cấp Edit cho dashboard → có thể có Edit trên dashboard.
- Viewer được team cấp Admin và user grant chỉ View → Admin vẫn hiệu lực.
- Editor đã được role hoặc folder cấp Edit → rule View cá nhân không giảm thành View.
- Organization Admin không thể bị chặn theo cách đặt rule thấp hơn ở dashboard.

Quyền có thể phức tạp khi sử dụng custom RBAC; cần kiểm tra effective permissions trong deployment thực.

### Chú ý khi đã có quyền từ folder

Tài liệu quản lý dashboard permissions nêu rằng nếu một người đã được cấp quyền qua folder, không thể tự gán rule dashboard riêng để ghi đè rule kế thừa đó theo cách hạ cấp. Dùng folder theo nhóm quyền từ đầu thường an toàn và dễ audit hơn việc trộn nhiều quyền cá nhân ở từng dashboard.

## 5. Quyền truy vấn nguồn dữ liệu là một ranh giới khác

Prometheus, Loki, Tempo được cấu hình thành **Grafana data sources**. Một dashboard có thể có nhiều panels, mỗi panel truy vấn một hoặc nhiều data sources. Một user được xem dashboard không đồng nghĩa người đó được cấp mọi quyền với mỗi datasource.

### Data source permissions: Query, Edit, Admin

| Quyền datasource | Khả năng |
|---|---|
| **Query** | Thực hiện truy vấn qua data source |
| **Edit** | Query và thay đổi cấu hình datasource, bao gồm những thao tác quản trị mà Grafana cho phép |
| **Admin** | Quyền Edit + quản lý permissions của datasource |

Phải phân biệt:

- **Dashboard Edit:** sửa panel query/visualization trong dashboard có quyền Edit.
- **Datasource Edit:** sửa cấu hình datasource (URL, authentication, query settings...), nhạy cảm hơn nhiều.
- **Datasource Query:** được gửi truy vấn; không có nghĩa được đọc toàn bộ tenant nếu backend còn áp dụng authorization.

Một người chỉ có Viewer trên dashboard vẫn có thể Query datasource được cấp quyền. Người có Editor dashboard không tự được Edit datasource.

### Tính năng theo edition

Theo tài liệu Grafana hiện hành, **data source permissions** với Query/Edit/Admin ở cấp datasource là tính năng **Grafana Enterprise và Grafana Cloud**. Không mặc định Grafana OSS có tab Permissions hoặc RBAC datasource granular tương đương.

**Mặc định rất quan trọng:** nếu không triển khai hạn chế phù hợp, tài liệu Grafana cho biết *bất kỳ user trong organization đều có thể Query bất kỳ datasource thuộc organization*, kể cả không có dashboard chứa nguồn đó trong danh sách dashboards mà user được mở.

Đây là lý do bài học phải tách **bảo vệ giao diện hiển thị** khỏi **bảo vệ dữ liệu truy vấn**.

## 6. Ví dụ phản trực giác: không thấy dashboard nhưng vẫn truy vấn dữ liệu

Giả định tổ chức có:

~~~text
Grafana Organization: Main

Folder: Payments Restricted
  - Dashboard: Payments | Incident | Logs
  - View: payments-team
  - Edit: payments-maintainers

Datasource: loki-shared
  - Chứa logs của checkout và payments
  - Datasource Query vẫn mở mặc định cho organization
~~~

Một Viewer thuộc `checkout-team` không thấy dashboard Payments Restricted. Tuy nhiên, nếu có một đường truy vấn hợp lệ tới `loki-shared` và backend không hạn chế theo team/tenant, user có thể đọc những logs mà credentials của datasource cho phép.

### Hai kiểm tra khác nhau

1. **Dashboard navigation test:** user có mở được dashboard Payments không? → Không.
2. **Datasource authorization test:** user có Query `loki-shared` với selector Payments không? → Phụ thuộc datasource/backend policy; **không tự động bị chặn do thiếu dashboard View**.

Không nên tạo một “dashboard kiểm tra quyền” mở dữ liệu nhạy cảm trong production. Thử bằng dữ liệu canary/tenant lab có sự phê duyệt, dùng đúng role đại diện.

## 7. Trường hợp ngược: xem dashboard được nhưng panel lỗi Query

Giả định:

~~~text
Folder: Shared Operations
  - View: oncall-team

Dashboard: Fleet Overview
  - Panel A dùng prometheus-shared
  - Panel B dùng loki-sensitive
  - Panel C dùng tempo-prod

Data source permissions:
  - prometheus-shared: oncall-team được Query
  - loki-sensitive: chỉ security-team được Query
  - tempo-prod: oncall-team được Query
~~~

Người thuộc `oncall-team` mở Fleet Overview nhưng panel B có thể hiện lỗi access denied. Panel A và C vẫn có thể thành công. Đây không phải bằng chứng dashboard permissions bị sai; đó có thể là **datasource Query permission không đủ** hoặc backend authorization từ chối.

### Không nhầm lỗi

| Biểu hiện | Nguồn kiểm tra đầu tiên |
|---|---|
| Dashboard không hiển thị trong danh sách và URL bị chặn | Folder/dashboard effective permissions |
| Dashboard mở được nhưng một panel 403 | Data source Query, RBAC và backend credentials |
| Panel ghi No data nhưng không có lỗi quyền | Label/tenant selector, time range, retention, sampling |
| Panel 401/403 sau khi datasource được đổi | Data source permissions, token/tenant của nguồn mới |
| Một người Admin xem được nhưng Viewer không | So effective permissions, không kết luận dữ liệu bị mất |

“No data” khác “Forbidden” và khác “Error executing query”. Dùng Query inspector/Explore khi được cấp quyền, xem response/error chính xác trước khi xử lý.

## 8. So sánh Grafana OSS, Enterprise và Cloud

| Tính năng | Grafana OSS | Grafana Enterprise/Cloud |
|---|---|---|
| Basic roles Viewer/Editor/Admin | Có | Có |
| Folder permissions và kế thừa | Có | Có |
| Dashboard permissions | Có | Có |
| Data source Query/Edit/Admin restrictions riêng | Không phải tính năng OSS tương đương được mô tả trong docs | Có, theo tài liệu hiện hành |
| Granular action/scope RBAC, fixed/custom roles | Giới hạn ở basic roles | Có, tùy edition/quyền |
| Label-Based Access Control cho dữ liệu | Không mặc định | Có cho nguồn hỗ trợ, theo edition/backend |
| Backend token/tenant isolation | Thiết kế độc lập tại backend/proxy | Vẫn cần xem xét |
| External/public sharing | Có các tùy chọn phụ thuộc deployment | Tùy Cloud/Enterprise và feature availability |

Không suy từ tên phiên bản “Grafana 12/13” rằng mọi tính năng Enterprise đều có. Kiểm tra **edition, license, Grafana Cloud plan, plugin/data source version và chính sách tổ chức** trước khi đưa một bước UI vào runbook.

### Hệ thống tự quản lý không có granular datasource permissions

Trong môi trường chỉ dùng Grafana OSS, nếu cần đảm bảo một team không truy vấn dữ liệu team khác, nên thiết kế tại các lớp có enforcement thật:

- Backend/tenant authorization, tokens có scope hẹp.
- Tách tenant hoặc Grafana instances/organizations theo nhu cầu bảo mật.
- Datasource riêng có credentials không thể truy cập ngoài phạm vi được duyệt.
- Proxy/backend access policy và network controls thích hợp.
- Không dựa vào ẩn menu Explore hoặc giấu dashboard URL.

Cần kiểm tra kiến trúc thực tế; một datasource có service token quyền rộng không thể được xem là an toàn chỉ vì dashboard áp dụng biến mặc định `service=checkout`.

## 9. Một bảng quyền hiệu lực minh họa

Giả định Grafana Enterprise/Cloud đã cấu hình datasource permissions.

| Người dùng | Folder View | Dashboard View | Datasource Query | Kết quả |
|---|---|---|---|---|
| A | Có | Có | Có | Mở dashboard và query thành công nếu backend cho phép |
| B | Không | Không | Có | Không mở dashboard; Query có thể được phép qua đường khác |
| C | Có | Có | Không | Mở dashboard nhưng panel truy vấn datasource bị từ chối |
| D | Có | Edit | Có | Sửa dashboard và query; không tự sửa datasource |
| E | Admin folder | Admin dashboard | Không | Quản lý dashboard; Query datasource hạn chế vẫn cần quyền riêng |
| F | Có | Có | Có, nhưng backend hạn chế tenant | Chỉ xem dữ liệu backend cho phép |
| G | Có | Có | Có, nhưng time range hết retention | Không có dữ liệu, không đồng nghĩa thiếu quyền |

**Bảng là mô hình học thuật**, không thay cho đánh giá effective grants thực tế. Một user có thể nhận thêm quyền từ organization role, team, custom RBAC; cần xác minh tất cả.

### Giải thích trường hợp B

Ở Grafana mặc định, datasource có thể còn truy vấn được bởi Viewer trong organization. “Không thấy dashboard” chỉ chặn đường xem trang đó, **không phải bảo đảm tách dữ liệu**.

### Giải thích trường hợp E

Quản trị dashboard/folder không tương đương quyền datasource Query nếu organization đã bật hạn chế Query. Một user được giao quản trị nội dung nhưng không được duyệt xem logs nhạy cảm vẫn cần được giới hạn ở tầng datasource/backend.

## 10. Thiết lập quyền folder qua UI

Thử trong môi trường lab, với quyền phù hợp:

1. Vào **Dashboards**.
2. Tìm folder cần quản lý.
3. Mở menu folder hoặc folder detail.
4. Chọn **Manage permissions** (hoặc tab Permissions theo phiên bản).
5. Xem các grants hiện có của User/Team/Service Account/Role.
6. Kiểm tra grants được kế thừa từ folder cha.
7. Chọn Add a permission nếu cần cấp thêm.
8. Chọn đúng team/user/role và View, Edit hoặc Admin.
9. Save/confirm.
10. Đăng nhập bằng user lab đại diện để kiểm thử; không chỉ nhìn admin UI.

### Cẩn thận với default grants

Theo Grafana hiện hành:

- Folder tạo qua **UI** thường được cấp sẵn cho basic roles: Admin→Admin, Editor→Edit, Viewer→View.
- Folder tạo theo **as-code** chỉ có những grants được khai báo, cộng quyền Admin role mặc định theo tài liệu.

Điều này giải thích vì sao cùng tên folder nhưng tạo bằng hai phương pháp khác nhau có thể cho kết quả phân quyền khác nhau. Không đánh giá một folder chỉ theo tên hoặc vị trí: đọc **effective permissions**.

### Không thử bằng cách chặn Admin thật

Organization Admin có quyền rộng; rule thấp hơn ở folder/dashboard không chặn được họ theo mô hình thông thường. Hãy dùng tài khoản Viewer/Editor lab riêng để kiểm thử, không dùng organization admin làm đại diện người dùng.

## 11. Thiết lập quyền dashboard qua UI

Khi chỉ cần cấp quyền cho một dashboard đặc biệt mà user chưa có quyền từ folder:

1. Mở dashboard mục tiêu.
2. Mở **Dashboard settings**.
3. Chọn **Permissions** hoặc mục tương đương.
4. Xem các grants/đường kế thừa đã có.
5. Add permission cho User/Team/Service Account/Role phù hợp.
6. Chọn View/Edit/Admin theo nhu cầu.
7. Save.
8. Kiểm tra user có mở, chỉnh sửa và lưu được theo quyền dự kiến.

### Không dùng direct dashboard grant để phủ định quyền folder

Nếu người dùng đã có Edit ở folder cha, gán View cho dashboard con **không làm người đó chỉ còn View**. Xem ví dụ của Grafana Manage dashboard permissions: permission thấp hơn không làm giảm quyền cao hơn từ quy tắc tổng quát.

### Thiết kế tốt hơn

Nếu một dashboard nhạy cảm cần nhóm Viewer hẹp, đặt nó trong một folder **không có View/Edit quá rộng ở parent**, rồi cấp nhóm được phép. Nếu vẫn cần liên kết từ dashboard công khai nội bộ, link có thể hiển thị nhưng người không được phép sẽ bị chặn khi mở; không tự mở rộng quyền để link “chạy”.

## 12. Thiết lập Data source permissions qua UI (Enterprise/Cloud)

Tính năng này chỉ áp dụng khi Grafana deployment có hỗ trợ:

1. Với role có quyền phù hợp, mở **Connections → Data sources**.
2. Chọn Prometheus/Loki/Tempo datasource cần giới hạn.
3. Mở tab **Permissions**.
4. Xem grants hiện có: basic roles, users, teams, service accounts.
5. Xác định nhóm thật sự cần Query/Edit/Admin.
6. Loại bỏ grant Query quá rộng **chỉ theo quy trình được phê duyệt**, vì có thể làm nhiều dashboards/alerts bị lỗi.
7. Add permission cho team mục tiêu, chọn **Query** nếu chỉ cần đọc dữ liệu.
8. Save và kiểm thử bằng các users thuộc/không thuộc team.
9. Kiểm tra panel cùng datasource trên nhiều dashboards.
10. Kiểm tra backend tenant/labels sau khi datasource Query thành công.

### Quyền của datasource không phải quyền của dashboard

Không cấp Datasource Edit cho người dùng chỉ vì họ cần sửa panel PromQL. Thường họ cần:

- Dashboard Edit: tạo/sửa query biểu đồ của dashboard.
- Datasource Query: chạy query.
- **Không** cần Datasource Edit nếu không quản lý URL, credentials hoặc datasource configuration.

### RBAC bổ sung

Grafana Enterprise/Cloud có thể cấp `datasources:query` theo scoped RBAC; các fixed/custom roles có thể cần được gán qua user/team/service account hoặc RBAC APIs phù hợp, không nhất thiết xuất hiện trực tiếp trong danh sách basic roles của tab datasource.

## 13. Thiết kế quyền cho nhóm Checkout và Payments

Một thiết kế theo nguyên tắc quyền tối thiểu:

~~~text
Grafana organization: Production Observability

Folders:
  Shared Operations
    View: checkout-oncall, payments-oncall, sre-oncall
    Edit: sre-maintainers

  Checkout Team
    View: checkout-oncall
    Edit: checkout-maintainers

  Payments Team
    View: payments-oncall
    Edit: payments-maintainers

Data sources:
  prometheus-shared
    Query: checkout-oncall, payments-oncall, sre-oncall
    Data scope: cần LBAC/tenant policy nếu dữ liệu nhạy cảm

  loki-checkout
    Query: checkout-oncall, sre-oncall
    Backend credentials: scope chỉ checkout

  loki-payments
    Query: payments-oncall, sre-oncall
    Backend credentials: scope chỉ payments

  tempo-production
    Query: theo nhóm được duyệt
    Tenant/backend authorization: được đánh giá riêng
~~~

Đây là **kiến trúc gợi ý**, không phải cấu hình có sẵn hay quyền được áp dụng tự động. Tên roles/teams và khả năng tách datasource phụ thuộc Grafana edition, IAM và backend thực tế.

### Vì sao tách folder chưa đủ?

Checkout Team không được mở Payments dashboard, nhưng nếu `prometheus-shared` trả cả metrics Payments cho tất cả người dùng được Query, họ vẫn có thể đọc metrics Payments qua datasource. Nếu Payments metrics nhạy cảm, phải có **data-level policy** chứ không chỉ folder restriction.

### Vì sao tách datasource đôi khi hiệu quả?

Một datasource dùng backend token scoped chỉ Checkout giúp giảm quyền của đường query đó. Nhưng nếu cùng người dùng còn có quyền Query vào datasource toàn quyền khác, giới hạn trở nên vô nghĩa. **Luôn kiểm tra mọi đường truy vấn còn mở**.

## 14. Prometheus: biến và label selector không phải biên giới quyền

Một dashboard có thể chạy query PromQL:

~~~promql
sum by (service_name) (
  rate(
    http_requests_total{
      environment=~"${environment:regex}",
      service_name=~"${service:regex}"
    }[$__rate_interval]
  )
)
~~~

Nếu variable `service` mặc định là `checkout`, query chỉ hiển thị Checkout trong panel đó. Tuy nhiên, người dùng có Query permission đối với datasource và backend cho phép dữ liệu rộng hơn **không bị ràng buộc về bảo mật bởi mặc định của dashboard**. Query khác có thể bỏ matcher service hoặc dùng giá trị khác.

### Phân biệt ba phạm vi

| Điều khiển | Phạm vi | Có thực thi ranh giới bảo mật? |
|---|---|---|
| Dashboard variable `service=checkout` | Query panel khi dùng biến | Không |
| PromQL selector `service_name="checkout"` | Kết quả của một query cụ thể | Không tự hạn chế các query khác |
| Backend authorization / LBAC hỗ trợ | Những series user/team có thể truy vấn | Có, nếu được cấu hình và enforce đúng |

**Không bảo vệ Prometheus production bằng cách ẩn biến environment hoặc hard-code một label matcher trong dashboard.** Một variable có Multi-value/All có thể mở rộng scope; regex cũng có thể khớp nhiều series hoặc labels không xuất hiện theo quy tắc PromQL.

### Kịch bản quản trị an toàn

Nếu Checkout chỉ được phép xem metrics Checkout:

1. Xác định datasource Prometheus backend có đang chứa cả Checkout và Payments không.
2. Xác định datasource Query được cấp cho những teams nào.
3. Thiết kế backend tenant isolation hoặc LBAC supported để giới hạn dữ liệu.
4. Dùng dashboard variables để **tăng khả năng sử dụng**, không để thực thi authorization.
5. Kiểm thử cùng một dataset canary với hai user/teams và xác minh scope được trả về.

### Phân biệt datasource Query với read-only dashboard

Dashboard chỉ có panels read-only không nhất thiết khiến datasource Query thành read-only theo ý nghĩa bảo mật đối với dữ liệu. Query là khả năng đọc dữ liệu qua datasource; chính sách quản lý datasource và backend phải chặn những query không được phép.

## 15. Loki: dashboard logs dễ chứa dữ liệu nhạy cảm

Logs thường có nhiều thông tin chi tiết hơn metrics: request path, error message, trace ID, thậm chí có thể chứa thông tin cá nhân nếu instrumentation/logging không được kiểm soát.

Ví dụ LogQL:

~~~logql
{environment="production", service_name="payments"}
  | json
  | __error__ = ""
  | level = "error"
~~~

Dashboard có thể hiển thị lỗi Payments chính xác. Tuy nhiên, việc chỉ giới hạn folder Payments không ngăn một user **vẫn được Query vào Loki datasource toàn quyền** gửi các LogQL queries khác mà backend chấp nhận.

### Ba hàng rào cần kiểm tra

1. **Dashboard/folder:** ai được mở dashboard Logs Payments?
2. **Datasource Query:** ai được gửi LogQL qua datasource đó?
3. **Backend/label/tenant controls:** ngay cả khi Query được phép, log streams/entries nào thực sự được trả?

### Các lỗi thường gặp

| Biểu hiện | Giả thuyết | Cần kiểm tra |
|---|---|---|
| Viewer không thấy Payments Logs | Folder/dashboard restricted | Đúng mục tiêu giao diện, nhưng chưa chứng minh data isolation |
| Viewer mở dashboard Shared Logs nhưng panel Payments 403 | Loki datasource Query bị hạn chế | Data source permission và backend |
| Người dùng thấy logs từ hai namespaces | Label filters quá rộng hoặc backend tenant policy chưa đúng | Truy vấn và enforcement thật |
| Log line bị ẩn field nhưng vẫn có trong raw data | Chỉ là presentation masking/transform | Redaction tại nguồn/backend và chính sách quyền |
| Một dashboard dùng biến namespace ẩn | Biến có thể vẫn bị thay đổi theo ngữ cảnh hoặc query khác | Không coi hidden variable là ACL |

### Cardinality và quyền

Không biến user ID, token, request ID hoặc trace ID thành Loki stream labels chỉ để làm “phân quyền theo nhãn”. Các labels có cardinality rất cao gây hại vận hành. Với LBAC, sử dụng những labels phạm vi phù hợp như namespace/team/cluster và một backend có enforcement đáng tin.

## 16. Tempo: trace ID không phải chứng chỉ truy cập

Tempo lưu distributed traces. Một trace có thể chứa resource attributes, span attributes, request metadata và thông tin liên hệ service. Dù trace ID khó đoán, **trace ID không phải authentication token**.

Ví dụ TraceQL trong bài học:

~~~traceql
{ resource.service.name = "payments" && resource.k8s.namespace.name = "prod-payments" }
~~~

### Những tình huống cần tách

- User có quyền View dashboard Trace Search nhưng không Query Tempo datasource → có thể bị chặn.
- User không có quyền xem Trace Search dashboard nhưng vẫn Query Tempo datasource được cấp → dashboard restriction không bảo vệ backend.
- User có quyền Query Tempo nhưng backend tenant của datasource chỉ chứa Checkout → Query Payments không trả dữ liệu, bất kể biến dashboard.
- Trace không tìm thấy do **sampling/retention** → không tự kết luận permission bị từ chối.
- Data link gửi trace ID qua URL → URL có thể xuất hiện trong lịch sử/tracking logs; phải phân loại mức nhạy cảm của ID/attributes.

### Khi dùng TraceQL từ Explore

Trước khi kết luận thiếu quyền, phân biệt:

1. **403/permission denied:** quyền datasource hoặc backend.
2. **Query error/timeout:** lỗi query/path/availability.
3. **No results:** search time range/attributes, sampling/retention, tenant scope hoặc không có trace.
4. **Trace found:** trace hiện còn truy vấn được; vẫn phải đánh giá user có được phép xem nội dung đó không.

Hệ thống có thể quản lý Tempo tenant bằng cơ chế backend/proxy/Cloud Traces. Không mặc định LBAC có mặt trên mọi Tempo instance, đặc biệt Tempo OSS tự quản lý.

## 17. LBAC: phân quyền đến từng label/attribute khi được hỗ trợ

**Label-Based Access Control (LBAC)** bổ sung lớp lọc dữ liệu theo team membership và labels/attributes. Đây là cơ chế **khác** với datasource Query:

- Datasource Query: user có quyền gửi truy vấn tới datasource hay không?
- LBAC: trong datasource đã được phép, user có thể thấy phần dữ liệu nào?

### Ví dụ

Datasource Prometheus chứa:

~~~text
http_requests_total{team="checkout", service_name="checkout"}
http_requests_total{team="payments", service_name="payments"}
~~~

Với chính sách LBAC supported và được enforce theo team:

~~~text
checkout-team → dữ liệu team="checkout"
payments-team → dữ liệu team="payments"
~~~

Nội dung trên là **mô tả chính sách**, không phải cấu hình YAML/Terraform LBAC thực thi. Query Grafana vẫn cần đúng nguồn có LBAC, và tester phải xác minh data response, không chỉ kiểm tra dropdown.

### Hỗ trợ theo edition/backend hiện hành

| Nguồn | Hỗ trợ LBAC theo tài liệu Grafana hiện hành | Ràng buộc |
|---|---|---|
| Prometheus-compatible | GA trong Grafana Cloud; Enterprise với GEM | Phải dùng backend/loại datasource hỗ trợ |
| Loki | GA trong Grafana Cloud; Enterprise với GEL | Có các điều kiện backend, nguồn dữ liệu |
| Tempo/Cloud Traces | **Public preview** | Yêu cầu Grafana Cloud Traces làm backend, không hỗ trợ Tempo OSS tự quản lý hoặc GET theo tài liệu hiện hành |

Điều kiện cụ thể còn tùy version, loại authentication và cách datasource được tạo. Trong Grafana Enterprise, metrics LBAC thường gắn với Grafana Enterprise Metrics (GEM), logs với Grafana Enterprise Logs (GEL). Hỗ trợ traces còn đang trong preview, không giả định production đã bật.

### Những giới hạn quan trọng

- LBAC cho dữ liệu phụ thuộc **đúng datasource** được cấu hình; một datasource khác có query quyền rộng vẫn có thể mở đường đọc khác.
- Theo tài liệu hiện hành, LBAC-enabled datasource cần được tạo thủ công; provisioning datasource trực tiếp cho LBAC chưa hỗ trợ như một datasource đã bật LBAC sẵn, dù có thể quản lý rules bằng công cụ như Terraform theo khả năng cụ thể.
- Cần kiểm tra tương tác với Cloud Access Policy selectors, các policies ở backend và team memberships.
- Từng LBAC rule có semantics match riêng; nhiều rules/team memberships có thể kết hợp theo những quy tắc được công bố. Không tự giả định “deny luôn thắng” nếu tài liệu feature không hỗ trợ deny.
- Không coi preview Tempo LBAC là cơ chế có sẵn với Tempo OSS.

### Câu hỏi cần trả lời khi nghiệm thu

“Người Checkout truy vấn qua datasource X với query rộng được **chính backend/LBAC** trả về những series/logs/spans nào?” — đây là kiểm thử đúng. “Dropdown chỉ có Checkout” không đủ để trả lời.

## 18. Backend tenant và token: biên giới cuối cùng

Grafana là tầng truy vấn/trực quan hóa. Prometheus-compatible backend, Loki và Tempo có thể có cơ chế bảo mật riêng: IAM, API tokens, multi-tenancy, reverse proxy auth, network policies, namespace scope hoặc service accounts.

### Ví dụ hai cách tổ chức

~~~mermaid
flowchart LR
    U["Grafana user"] --> G["Grafana"]
    G --> A["Datasource checkout; token scoped"]
    G --> B["Datasource payments; token scoped"]
    A --> BA["Checkout tenant"]
    B --> BB["Payments tenant"]
~~~

Trong mô hình này, datasource token chỉ có quyền tenant phù hợp. Nếu nguồn tự quản lý cùng sử dụng một token toàn quyền ở backend, việc đặt hai tên datasource khác nhau **không tự tạo phân tách dữ liệu**.

### Credential model

| Cấu hình | Tác động |
|---|---|
| Datasource dùng token toàn quyền | Những user được Query datasource có thể nhận dữ liệu rộng theo quyền token |
| Datasource dùng tenant-specific credential | Giảm phạm vi dữ liệu backend có thể trả |
| Datasource có LBAC được hỗ trợ | Lọc theo team/label/attribute trong một datasource |
| Datasource tách tenant và folder tách team | Cả giao diện lẫn query có cơ hội được phân quyền tương ứng |
| Dashboard chỉ ẩn variables | Không hạn chế quyền backend |

**Defense in depth:** tổ chức nên dùng folder/dashboard để quản lý người xem/trang, datasource Query permissions để hạn chế ai được hỏi backend, và tenant/LBAC/backend authorization để giới hạn dữ liệu có thể được trả.

### Không đặt token trong URL hoặc variables

Không chèn API token, session cookie, Grafana service account token, cloud access policy token hoặc secrets vào dashboard variables, dashboard links hay panel descriptions. Credential dành cho backend/secret management cần được quản lý tại môi trường bảo mật phù hợp; tránh ghi secrets vào dashboard JSON hay ảnh chụp.

## 19. Explore và các đường truy vấn ngoài dashboard

Khi người dùng chỉ được Viewer, UI của Grafana có thể không mở Explore như Editor mặc định, nhưng điều đó **không chứng minh** user không có Query permission. Tài liệu data source management nói rõ Viewer có thể gửi các truy vấn tới datasource theo quyền mặc định, không chỉ những query lưu trong các dashboards mà họ có quyền xem.

### Những đường truy vấn có thể tồn tại

- Panels trên dashboard mà user có quyền View.
- Explore hoặc query editor nếu quyền giao diện cho phép.
- Grafana Query API/ứng dụng tích hợp được cấp quyền.
- Một dashboard khác đã dùng cùng datasource.
- Các workflow khác do plugins/integrations hỗ trợ theo permissions của chúng.

**Không hướng dẫn vượt quyền hay khai thác endpoint trái phép.** Nhiệm vụ của người quản trị là kiểm thử quyền thông qua lab, dữ liệu canary và tài khoản được duyệt, không phải thử truy vấn dữ liệu nhạy cảm của team khác trên production.

### Một bài học bảo mật

Việc **giấu dashboard link**, **ẩn Explore menu**, **ẩn variable** hoặc **xóa tag nhạy cảm** chỉ thay cách người dùng tìm đến tài nguyên. Chúng không thay thế ACLs thực thi tại datasource hoặc backend. Khi kiểm thử, cần đo kết quả từ lớp đã được cấp phép, thay vì đánh giá mức an toàn từ UI navigation.

## 20. Chia sẻ link nội bộ không cấp thêm quyền

Một dashboard internal link có thể có dạng:

~~~text
/d/payments-incident/payments-incident-logs?var-environment=production&from=now-1h&to=now
~~~

Link này mang:

- Dashboard UID.
- Time range.
- Template variable selections.

**Nó không phải bearer token, không tự cấp dashboard View và không mở Query datasource**. Người nhận vẫn phải đăng nhập/được cho phép theo Grafana và backend.

### Khi người nhận link gặp lỗi

1. Kiểm tra họ thuộc đúng Grafana organization chưa.
2. Kiểm tra folder/dashboard effective View.
3. Nếu dashboard mở được, xem từng datasource Query permission.
4. Kiểm tra backend tenant/Cloud policy nếu panel 403 hoặc trả dữ liệu ngoài scope.
5. Kiểm tra time range và retention nếu panel No data.
6. Không cấp datasource Query toàn organization chỉ để một link hoạt động.

### Nút Share và Lock time range

Grafana hỗ trợ **Share internally** và có thể Lock time range (chuyển khoảng tương đối sang khoảng tuyệt đối cho link) cùng Shorten link theo UI/version. Đừng nhầm chức năng **chia sẻ địa chỉ** với **cấp quyền xem**.

## 21. Chia sẻ ra ngoài: cơ chế khác, rủi ro khác

Không phải mọi “Share” đều sử dụng mô hình authentication/authorization của internal dashboard.

| Hình thức | Đặc điểm | Điều cần kiểm soát |
|---|---|---|
| Internal link | Người nhận cần quyền phù hợp trên Grafana | Folder/dashboard/datasource |
| External shared dashboard | Có thể xem bằng link không cần tài khoản org tùy cấu hình | Nội dung dữ liệu công khai, quyền tạo link, revocation |
| Dashboard snapshot | Bản chụp dữ liệu/series tại thời điểm tạo | Không tiết lộ dữ liệu nhạy cảm, expiration, revoke/delete |
| Export PNG/PDF | Bản sao nội dung đã render | Phân phối, lưu trữ, thông tin nhạy cảm |
| Embedded dashboard | Yêu cầu quyền xem/đăng nhập trừ khi thiết lập anonymous phù hợp | Browser auth, embedding policy, quyền |

### External shared dashboards

Grafana có tính năng trước đây gọi **Public dashboards**, hiện được mô tả là **Externally shared dashboards**. Nếu chọn loại **Anyone with the link**, người có link có thể xem **bản external share** mà không cần trở thành thành viên organization. Bản này thường read-only và chỉ chạy các queries đã được lưu trong dashboard, không cho chạy arbitrary queries thông qua external share.

Điều đó **không khiến dữ liệu hiển thị tự nhiên an toàn**: nếu dashboard có logs chứa PII, external link có thể công bố chúng. External sharing phải qua phê duyệt và review dữ liệu, đồng thời kiểm tra tính năng, quyền tạo và khả năng Pause/Revoke.

### Snapshots

Snapshot loại bỏ queries/panel links khỏi bản chia sẻ nhưng **vẫn chứa dữ liệu đã hiển thị**, bao gồm series names và metrics; ai có link snapshot công khai có thể xem nội dung snapshot. Vì vậy:

- Không chia sẻ snapshot có PII, tenant identifiers hoặc dữ liệu nhạy cảm chưa duyệt.
- Thiết lập expiration phù hợp khi có thể.
- Không coi việc xóa query text khỏi snapshot là ẩn dữ liệu.
- Xem lại mục tiêu chia sẻ và kênh nhận trước khi Publish.

### Embedding

Theo tài liệu Grafana, embed thông thường yêu cầu người xem được phép trên Grafana trừ khi deployment tự quản lý đã chủ động bật anonymous access; hỗ trợ embed/anonymous không giống nhau giữa OSS, Enterprise và Cloud. Không bật anonymous chỉ để tránh xử lý lỗi permission của một dashboard.

## 22. Service accounts, APIs và provisioning không bỏ qua quy tắc quyền

Tự động hóa dashboard có thể dùng **service accounts** và APIs. Một service account cũng phải có các grants thích hợp; không dùng token quản trị rộng cho một CI job chỉ cần tạo/sửa dashboards trong một folder.

### Quyền tối thiểu theo tác vụ

| Tác vụ | Quyền cần cân nhắc |
|---|---|
| CI triển khai dashboard | Quyền tạo/sửa dashboard/folder phù hợp |
| Job kiểm tra query | Datasource Query đúng nguồn, backend token scoped |
| Job cấu hình datasource | Datasource Edit/Admin cần được phê duyệt |
| Job điều chỉnh datasource permissions | Datasource Admin hoặc RBAC phù hợp |
| Job tạo external shared link | Quyền tạo external share theo Grafana |

### Provisioned datasource

Grafana datasource được tạo bằng provisioning có thể **read-only trong UI** ngay cả khi người dùng có datasource Admin. Đây là một tính chất **source-of-truth**, khác với việc có Query permission hay không. Phải sửa ở provisioning/IaC nguồn và reload/deploy theo quy trình.

### Provisioned dashboards/folders

Thay đổi dashboard/folder permissions nên được quản lý nhất quán giữa UI và as-code; đừng cho rằng đổi file dashboard JSON sẽ tự điều chỉnh datasource Query grants. Sau deploy, kiểm tra quyền thực tế bằng accounts đại diện, không chỉ nhìn diff code.

### Quản lý token an toàn

- Dùng service accounts tách theo workflow và scope.
- Bảo quản token trong secret store phù hợp, không commit vào repository.
- Rotate khi có nghi ngờ lộ hoặc theo chính sách.
- Không đưa token trong câu lệnh demo, dashboard URL, log line hoặc artifact.
- Có owner và lịch sử review.

## 23. Alerting và quyền: đường đánh giá riêng

Grafana-managed alert rules có vòng đời/evaluation và permissions riêng. Không thể giả định alert evaluation luôn chạy với user Viewer đang mở dashboard. Các cảnh báo có thể sử dụng datasource credentials/backend connections do Grafana quản lý.

### Những câu hỏi cần kiểm tra

1. Ai có quyền xem/sửa alert rule trong folder?
2. Alert rule đang dùng datasource UID/tenant nào?
3. Datasource có bị giới hạn Query cho users nhưng vẫn dùng được trong alert evaluation theo chính sách hiện hành không?
4. Labels/annotations của alert có tiết lộ thông tin nhạy cảm cho notification channels không?
5. URL trong notification dẫn tới dashboard có yêu cầu View phù hợp không?

Không bật quyền Query quá rộng cho mọi Viewer chỉ vì một alert rule không evaluate được. Kiểm tra permission/evaluation model của phiên bản triển khai và dùng principal/service identity được hỗ trợ.

## 24. Quy trình chẩn đoán khi gặp lỗi permission

~~~mermaid
flowchart TD
    A["Một người dùng báo không thấy dữ liệu"] --> B{"Mở được dashboard?"}
    B -->|"Không"| C["Kiểm tra org role + folder inheritance + dashboard grants"]
    B -->|"Có"| D{"Panel lỗi 401/403?"}
    D -->|"Có"| E["Datasource Query permissions/RBAC"]
    E --> F["Backend token, tenant, LBAC/CAP"]
    D -->|"Không, No data"| G["Variables + selector + time range + retention"]
    D -->|"Query error/timeout"| H["Kiểm tra syntax, backend availability, limits"]
    C --> I["Kiểm thử với account lab cùng role"]
    F --> I
    G --> I
    H --> I
~~~

### Cách ghi nhận tối thiểu

~~~text
User / group (redacted): [role / team]
Grafana organization: [org]
Folder path / UID: [path / UID]
Dashboard UID: [UID]
Folder effective permission: [View/Edit/Admin/None]
Dashboard effective permission: [View/Edit/Admin/None]
Datasource name / UID: [source]
Datasource Query permission: [granted/denied/not supported]
Backend tenant / access policy: [non-secret summary]
Query result: [success/No data/401/403/timeout]
Time range and variables: [scope]
Grafana edition and version: [details]
Expected access: [yes/no and rationale]
Observed access: [yes/no and evidence]
Remediation owner: [team]
~~~

### Quy tắc gỡ lỗi

- Một lỗi 403 từ Grafana/datasource proxy không đồng nghĩa credential của Prometheus/Loki/Tempo sai; xác định **lớp nào từ chối**.
- “No data” không chứng minh quyền bị chặn.
- Admin xem được không chứng minh Viewer cũng có quyền.
- Đổi folder có thể đổi View/Edit nhưng không tự thay datasource Query.
- Đổi datasource UID của panel có thể làm Query grants khác dù dashboard UID không đổi.
- Chính sách tenant/backend và LBAC có thể lọc dữ liệu trả về mà UI không hiển thị thông báo denied riêng.

## 25. Troubleshooting: thường hỏng ở lớp nào?

| Triệu chứng | Lớp cần kiểm tra | Cách xử lý |
|---|---|---|
| User không thấy folder trong Dashboards | Folder View hoặc parent inheritance | Xem effective folder grants |
| User có link nhưng bị chặn mở dashboard | Dashboard/Folder View | Kiểm tra UID, org, team grants |
| Viewer chỉ có View nhưng vẫn sửa được dashboard | Quyền cao hơn từ team/folder/role | Kiểm tra mọi grant đang áp dụng |
| Editor không được hạ thành Viewer bằng rule dashboard | Parent/role Edit có mức cao | Thiết kế lại folder permissions hoặc RBAC |
| User xem được trang nhưng một panel 403 | Datasource Query/backend token | Kiểm tra datasource UID, Query grant |
| User bị cấm dashboard nhạy cảm nhưng datasource vẫn query được | Folder restriction không đồng nghĩa datasource restriction | Thiết lập data-level policy |
| Grafana OSS không có tab Datasource Permissions | Khác biệt edition | Dùng backend/tenant isolation, cân nhắc edition |
| User cần xem dashboard nhưng không sửa được datasource | Quyền Dashboard và Datasource khác nhau | Bình thường nếu chỉ có Dashboard View/Edit |
| Query PromQL trả series team khác | Datasource/tenant/LBAC chưa giới hạn | Rà soát policies, datasource khác có mở không |
| Loki Logs panel để lộ message nhạy cảm | Data source/backend + log pipeline | Phân quyền và redaction tại nguồn |
| Tempo exact trace lookup bị 403 | Datasource/tenant | Kiểm tra Query/Cloud credentials/backend |
| Tempo query No results | Sampling/retention/time/attributes hoặc tenant scope | Không suy đoán permission |
| Team A được Query nhưng Team B không | Datasource permission khác nhau | So team memberships và grants |
| Team A còn Query qua datasource thứ hai | Alternate datasource rộng hơn | Đánh giá tất cả nguồn tương đương |
| User có quyền ngoài dự kiến sau khi Move folder | Folder đích và quyền cha khác | Kiểm thử effective grants sau move |
| Dashboard share nội bộ không mở cho người nhận | Người nhận chưa có View | Cấp quyền đúng folder/dashboard, không tự công khai |
| External shared link hiển thị không cần login | External sharing được bật | Review, Pause/Revoke nếu không được duyệt |
| Snapshot vẫn lộ metric/series name | Snapshot chứa dữ liệu render | Xóa/revoke snapshot và xử lý sự cố theo quy trình |
| UI datasource chỉ có nút Test, không có Save | Provisioned/read-only datasource | Sửa source provisioning, không phải cấp thêm Admin |
| Alert vẫn evaluate khi Viewer không xem được panel | Alert identity/evaluation khác viewer | Kiểm tra rule policy và backend credentials |
| LBAC không có cho Tempo tự quản lý | Tính năng chỉ preview cho Cloud Traces theo docs | Dùng backend tenant policy phù hợp |
| Query chạy ở Admin nhưng không ở Viewer | Grants và token scope khác | So user context thay vì dùng Admin làm baseline |
| Viewer không thấy Explore nhưng vẫn có Query | Quyền UI khác Query action | Không coi ẩn Explore là biện pháp bảo vệ |
| Link có var-service=checkout nhưng trả Payments | Query selector không tham chiếu biến hoặc backend rộng | Kiểm tra query, LBAC và tenant |
| Truy vấn bị timeout sau đổi quyền | Query complexity/backend health | Phân biệt timeout với denied |
| Quyền sửa folder chưa đúng sau GitOps deploy | As-code grants khác UI defaults | Reconcile source-of-truth và effective permissions |

### Dấu hiệu đặc biệt cần điều tra ngay

Nếu bất kỳ người dùng/team nào nhìn thấy metrics/logs/traces **vượt phạm vi được phê duyệt**, đó là vấn đề **data authorization**, không chỉ dashboard cosmetic. Theo quy trình bảo mật nội bộ, cần hạn chế nguồn lộ, lưu bằng chứng tối thiểu được bảo vệ, thông báo owner/security và rà soát tất cả credentials/datasources tương đương.

## 26. Ma trận kiểm thử quyền ba lớp

Các tình huống dưới đây phải chạy trong **lab có hai tenants hoặc hai bộ dữ liệu canary giả lập**, không thử truy cập dữ liệu người khác khi chưa được phép.

| ID | Tình huống lab | Kết quả mong đợi |
|---|---|---|
| P01 | Viewer có folder View và datasource Query | Mở và truy vấn dashboard được nếu backend cho phép |
| P02 | Viewer không có View dashboard, datasource Query được cấp | Dashboard bị chặn; Query permission vẫn là vấn đề riêng |
| P03 | Viewer có dashboard View, datasource Query bị hạn chế | Dashboard mở, query panel từ datasource đó có thể 403 |
| P04 | Editor nhận Edit từ folder cha | Không hạ bằng rule View ở folder con |
| P05 | Viewer được team grant Edit dashboard cụ thể | Có thể Edit nếu không bị chính sách khác chặn |
| P06 | User có folder Admin nhưng datasource Query không có | Quản trị folder/dashboard không tự đọc datasource hạn chế |
| P07 | Admin organization | Quyền tổ chức rộng; không dùng làm account test hạn chế |
| P08 | Dashboard đổi từ datasource A sang B | Truy vấn cần Query grant cho B |
| P09 | Data source Query chỉ Checkout | Payments lab account bị từ chối Query theo chính sách |
| P10 | Data source Query rộng nhưng backend scoped Checkout | Chỉ có canary Checkout được trả về |
| P11 | Prometheus variable chọn checkout | Không coi điều này là data authorization |
| P12 | Query Prometheus từ nguồn LBAC được enforce | Series trả về đúng team policy |
| P13 | Loki canary hai namespaces | Không có log namespace ngoài scope nếu backend/LBAC đúng |
| P14 | Tempo Cloud Traces có policy supported | Chỉ kiểm thử nếu LBAC traces feature được bật và hỗ trợ |
| P15 | Tempo OSS self-hosted | Không giả định có LBAC traces preview |
| P16 | Internal link cho user không có View | Link không cấp quyền |
| P17 | External shared dashboard | Xác minh đúng tính năng/approval và phạm vi dữ liệu công khai |
| P18 | Snapshot demo | Xác minh snapshot chứa dữ liệu render và expiration |
| P19 | Folder UI vs folder as-code | Kiểm tra grants mặc định có thể khác |
| P20 | Provisioned datasource | Query permission và read-only UI là hai khái niệm khác nhau |
| P21 | Viewer không có Explore UI | Không suy ra datasource Query bị deny |
| P22 | Alert notification link đến dashboard restricted | Người nhận thiếu View không được tự cấp quyền |
| P23 | Viewer được thêm vào team khác | Đánh giá quyền hợp nhất và policy LBAC có áp dụng đúng |
| P24 | Một source dữ liệu có hai datasource UIDs | Mọi đường Query phải cùng đáp ứng mục tiêu bảo mật |

### Tiêu chí PASS

- Xác minh được **folder/dashboard effective grants** và **datasource Query authorization** bằng các dấu hiệu riêng.
- Không có người dùng nào xem dữ liệu canary ngoài phạm vi được duyệt.
- View dashboard không làm thay đổi Query grants ngoài kế hoạch.
- Internal links không cấp quyền; external sharing được kiểm soát như một cơ chế khác.
- Test có evidence nhưng không ghi secrets, tokens, raw logs nhạy cảm.

## 27. Bài thực hành: phân quyền hai team và ba datasource trong Grafana

**Bối cảnh:** Trong lab cô lập, tạo `checkout-lab` và `payments-lab` với dữ liệu canary không nhạy cảm, cùng Prometheus, Loki, Tempo hoặc nguồn tương thích. Có một account quản trị lab và hai tài khoản thử nghiệm đại diện cho các đội. Nếu lab chỉ dùng Grafana OSS, phần Datasource Permissions/LBAC sẽ được đánh dấu **NOT AVAILABLE**, thay bằng minh họa/kiểm tra backend tenant scope mà không giả định các UI features Enterprise.

### Pha A — Khảo sát và thiết kế

1. Ghi Grafana version và edition (OSS/Enterprise/Cloud).
2. Ghi organization, tenant, datasource UIDs và các roles đang có.
3. Xác nhận chỉ dùng dữ liệu canary hoặc bộ dữ liệu được phê duyệt.
4. Tạo bảng role/team: checkout-viewer, payments-viewer, oncall-editor, admin-lab.
5. Ghi mục tiêu: Checkout chỉ xem dashboard Checkout; Payments chỉ xem dashboard Payments.
6. Ghi riêng mục tiêu Query: ai được query datasource nào?
7. Ghi mục tiêu data scope: metrics/logs/traces canary nào được trả về?
8. Xác định backend tenant/token/LBAC có hỗ trợ cơ chế thực thi mục tiêu không.

### Pha B — Folder permissions

9. Trong Dashboards, tạo folder `Checkout Team` và `Payments Team` ở lab.
10. Không đặt hai folder dưới một folder cha cấp View/Edit rộng hơn mục tiêu test.
11. Xem permissions mặc định của mỗi folder vừa tạo.
12. Cấp View cho checkout-viewer trên Checkout Team.
13. Cấp View cho payments-viewer trên Payments Team.
14. Chỉ cấp Edit cho maintainer có trách nhiệm, tránh Editor grant toàn organization nếu không cần.
15. Mở login account checkout-viewer, xác nhận nhìn thấy folder Checkout.
16. Xác nhận không thấy hoặc không thể mở dashboard Payments theo thiết kế.
17. Kiểm tra effective grants và team membership nếu kết quả khác dự kiến.

### Pha C — Dashboard permissions

18. Tạo `Checkout | Service | Overview` trong folder Checkout Team.
19. Tạo `Payments | Service | Overview` trong folder Payments Team.
20. Đặt UID ổn định và ghi vào bảng lab.
21. Thử cấp thêm Edit cho một Viewer trên dashboard lab mà không có inherited grant mâu thuẫn.
22. Kiểm tra viewer có thể Edit nếu grant được áp dụng, nhưng không tự có quyền Datasource Edit.
23. Tạo tình huống một user đã có Edit ở folder cha; thử grant View thấp hơn trên dashboard để quan sát rule kế thừa, **không làm trên production**.
24. Ghi effective permission chứ không chỉ giá trị vừa chọn trong UI.

### Pha D — Data source Query permissions

25. Với Enterprise/Cloud có quyền phù hợp, vào Connections → Data sources.
26. Chọn datasource chứa canary Checkout; mở Permissions.
27. Xem grants Query/Edit/Admin hiện tại.
28. Theo lab plan, giới hạn Query cho checkout-viewer và role được duyệt.
29. Chọn datasource Payments, thực hiện tương tự cho payments-viewer.
30. Kiểm thử với hai test accounts qua dashboard/query path được cho phép.
31. Ghi rõ user nào được Query, user nào bị từ chối và error response.
32. Nếu không có feature, ghi **NOT AVAILABLE** và kiểm tra cách backend token/tenant thực thi scope thay thế.

### Pha E — Kiểm tra data-level isolation

33. Tạo một metric canary gắn label `team="checkout"` và một metric tương ứng cho Payments.
34. Nếu lab hỗ trợ LBAC, cấu hình theo tài liệu phù hợp và quyền duyệt.
35. Kiểm tra dữ liệu được trả về theo policy của mỗi team.
36. Tạo hai Loki log streams canary, không chứa dữ liệu cá nhân.
37. Kiểm tra Logs panel không trả streams ngoài scope được phê duyệt.
38. Nếu dùng Tempo, thử trace canary trong đúng tenant; không giả định self-hosted Tempo có LBAC.
39. Kiểm tra có datasource UID khác trỏ cùng backend nhưng có grants rộng hơn không.
40. Ghi bằng chứng kết quả mà không sao chép tokens hoặc raw sensitive data.

### Pha F — Chia sẻ và kiểm tra quyền

41. Copy internal dashboard link Checkout và mở bằng payments-viewer; xác minh link không tự cấp quyền.
42. Xác minh một account có dashboard View nhưng thiếu datasource Query gặp đúng lỗi panel query (nếu feature khả dụng).
43. Với quyền và approval rõ ràng, thử external share **chỉ trên dashboard canary**; quan sát nội dung công bố, rồi Revoke.
44. Tạo snapshot canary, xem nội dung được giữ trong snapshot và xóa sau khi thử.
45. Thử alert link tới một dashboard restricted nếu lab có alerting; người không đủ View không tự có quyền.

### Pha G — Nghiệm thu và bàn giao

46. Chạy ma trận P01–P24; ghi PASS/FAIL/NOT AVAILABLE.
47. Kiểm tra một user được cấp quyền từ nhiều nhóm, ghi effective grants.
48. Ghi lại thay đổi từ folder/dashboard/datasource và nguồn configuration.
49. Trả lab về trạng thái chính sách ban đầu theo hướng dẫn chủ sở hữu.
50. Viết kết luận: lớp nào bảo vệ navigation, lớp nào bảo vệ Query, lớp nào bảo vệ data scope.

### Bằng chứng cần nộp

| Hạng mục | Tiêu chí |
|---|---|
| Grafana edition/version | Đã ghi để giải thích feature availability |
| Folder ACL | Có sơ đồ quyền cha/con và effective grants |
| Dashboard ACL | Có View/Edit/Admin theo tài nguyên cụ thể |
| Datasource ACL | Có Query/Edit/Admin hoặc NOT AVAILABLE đúng edition |
| Backend isolation | Đã chứng minh canary scope với tenant/LBAC nếu hỗ trợ |
| Prometheus | Variable filter không bị hiểu nhầm là ACL |
| Loki | Log canary ngoài scope không bị lộ |
| Tempo | Trace canary đúng tenant, có phân biệt retention/permission |
| Internal share | Link không tự cấp quyền |
| External/snapshot | Chỉ dùng dữ liệu canary và thu hồi sau lab |
| Evidence | URL/UID/roles redacted, không chứa token/PII |
| Regression | Đã phục hồi lab và ghi các trường hợp NOT AVAILABLE |

## 28. Case study: một dashboard được bảo vệ nhưng metrics vẫn rộng

**Tình huống giả định:** Công ty chia sản phẩm thành Checkout và Payments. Đội Checkout chỉ được phép xem dữ liệu Checkout. Grafana có folder Payments Restricted và một Prometheus datasource chung `prometheus-prod` kết nối backend bằng token đọc toàn bộ metrics production.

### Hiện trạng

- Checkout Viewer không thấy folder Payments Restricted.
- Checkout Viewer vẫn được Query `prometheus-prod` theo chính sách datasource mặc định.
- Backend token của datasource có phạm vi production chung.
- Dashboard Checkout mặc định `service=checkout`, nhưng không có LBAC hoặc tenant restriction.

### Bài toán

Quản trị viên kết luận: “Không thấy Payments dashboard nên dữ liệu Payments đã được cách ly.” Kết luận này đúng hay sai?

**Sai.** Kết quả chỉ chứng minh folder/dashboard navigation được giới hạn; quyền Query Prometheus và data scope backend chưa được hạn chế tương ứng.

### Hướng xử lý

1. Giữ folder permissions để kiểm soát ai xem/chỉnh dashboards.
2. Đánh giá mọi datasource có thể đọc chung backend.
3. Tùy edition, cấu hình datasource Query restrictions cho các teams.
4. Chọn cơ chế backend tenant/token scope hoặc LBAC hỗ trợ để chỉ trả về dữ liệu team được duyệt.
5. Kiểm thử bằng hai bộ canary và account đại diện, không dùng production data của team khác.
6. Kiểm tra quyền của các dashboards, Explorer/UI, integrations và service accounts đã được cấp.
7. Ghi chính sách ở code/config source-of-truth và kiểm thử sau deploy.

### Kết luận bằng chứng

Chỉ khi **mọi đường Query được cấp phép** đáp ứng backend data scope và ACLs đúng, người quản trị mới có cơ sở xác nhận isolation. Nếu chưa có lớp data-level enforcement, phải ghi rõ **dashboard restricted, datasource data scope not verified**.

## 29. Câu hỏi tự đánh giá

1. Folder View khác Datasource Query ở điểm nào?
2. Dashboard Edit có tự cấp Datasource Edit không?
3. Vì sao giấu Payments dashboard chưa chắc ngăn đọc Payments metrics?
4. Người Viewer mặc định có thể Query datasource nào trong organization theo Grafana docs?
5. Viewer không có Explore UI có chứng minh không được Query không?
6. Folder permissions áp dụng cho những tài nguyên nào?
7. Quyền Edit từ folder cha có thể bị hạ thành View ở folder con không?
8. Vì sao một user có quyền trực tiếp Admin và qua team View vẫn có Admin hiệu lực?
9. Có thể dùng dashboard permission để giảm quyền Edit đã kế thừa không?
10. Query, Edit và Admin của datasource khác nhau ra sao?
11. Tính năng datasource Query/Edit/Admin granular được hỗ trợ ở editions nào theo docs hiện hành?
12. Vì sao PromQL label matcher không phải authorization?
13. Vì sao dashboard variable `environment` ẩn không phải security boundary?
14. Khi nào cần LBAC thay vì chỉ datasource Query permission?
15. LBAC Prometheus/Loki có điều kiện edition/backend nào?
16. Tempo LBAC có thể dùng với self-hosted Tempo OSS theo docs hiện hành không?
17. Tại sao một datasource token scoped giúp giảm phạm vi dữ liệu?
18. Vì sao hai datasources cùng trỏ backend, một nguồn toàn quyền, có thể phá thiết kế least privilege?
19. Người có folder Admin nhưng không có Datasource Query sẽ gặp gì?
20. “No data” khác 403 như thế nào?
21. Nếu Tempo không tìm thấy trace, những nguyên nhân phi-permission nào cần xem?
22. Link Share internally có tự cấp View hay Query không?
23. External shared dashboard khác internal link ra sao?
24. Vì sao snapshot vẫn có rủi ro dù queries không còn trong bản chia sẻ?
25. Provisioned datasource read-only có đồng nghĩa bị cấm Query không?
26. Service account triển khai dashboard có cần Datasource Admin không?
27. Nếu alert rule vẫn evaluate khi viewer mất Query, cần kiểm tra điều gì?
28. Khi user đổi team, cần rà soát permissions ở những lớp nào?
29. Khi đổi datasource UID trên panel, quyền nào có thể thay đổi?
30. Cần bằng chứng gì để xác nhận một team không thể đọc dữ liệu canary ngoài scope?

## 30. Checklist cuối: bảo vệ giao diện, truy vấn và dữ liệu

1. **Ghi rõ edition/version:** OSS khác Enterprise/Cloud về datasource permissions/RBAC/LBAC.
2. **Xác định security boundary:** team, organization, tenant và loại dữ liệu nhạy cảm.
3. **Thiết kế folders theo ownership:** không đặt nhánh restricted dưới parent có View/Edit quá rộng.
4. **Kiểm tra inheritance:** quyền từ parent không hạ được bằng grant thấp ở child.
5. **Tách folder và dashboard grants:** dashboard cá biệt cần quyền được cấp có chủ đích.
6. **Tính quyền hiệu lực:** xét basic role, team, folder, dashboard và RBAC scopes.
7. **Không dùng Viewer như bằng chứng bị cấm Query:** biết chính sách datasource mặc định.
8. **Datasource Query riêng:** ai có thể Query từng Prometheus/Loki/Tempo UID?
9. **Datasource Edit/Admin hạn chế:** chỉ cho người quản trị nguồn dữ liệu.
10. **Backend tenant/token scoped:** xác nhận credential không rộng hơn nhu cầu.
11. **LBAC theo backend hỗ trợ:** Prometheus/Loki có điều kiện; Tempo preview chỉ ở trường hợp hỗ trợ.
12. **Kiểm tra mọi datasource thay thế:** không để đường Query rộng hơn vô hiệu hóa policy.
13. **Không dùng variables/labels như ACL:** chúng thường chỉ chọn dữ liệu trong query hiện tại.
14. **Không đưa secrets/PII vào URL, fields, labels, logs hoặc screenshots.**
15. **Kiểm thử cả dashboard và query:** điều hướng được không; truy vấn được không; trả đúng data scope không?
16. **Dùng account lab khác Admin:** kiểm chứng Viewer/Editor/Team grants thật.
17. **Phân biệt No data, Query error và Forbidden:** xem Query inspector/response khi được phép.
18. **Link Share internally không cấp quyền:** người nhận vẫn phải được authorization.
19. **External share/snapshot cần duyệt riêng:** link công khai có thể tiết lộ dữ liệu render.
20. **Provisioned datasource read-only:** sửa từ code/source-of-truth, không cố mở quyền UI.
21. **Alerting có evaluation riêng:** không đánh đồng alert identity với người xem dashboard.
22. **Audit sau move/deploy:** folder inheritance và datasource UID có thể thay đổi quyền hiệu lực.
23. **Giới hạn blast radius khi đổi ACL:** thay một datasource chung có thể làm nhiều dashboards lỗi.
24. **Có rollback plan:** sao lưu policy và owner phê duyệt trước thay đổi trên production.
25. **Handover có chứng cứ:** matrix P01–P24, edition, scope, UID, grants và các trường hợp chưa xác minh.

**Ghi nhớ:** Quyền **folder** quản lý một nhánh tài nguyên; quyền **dashboard** kiểm soát việc xem/sửa một dashboard cụ thể; quyền **datasource Query** kiểm soát ai được gửi truy vấn qua nguồn dữ liệu; còn **LBAC/backend tenant authorization** mới có thể giới hạn dữ liệu được trả về trong datasource đã được phép, khi triển khai đúng và tính năng hỗ trợ. Với Grafana, việc ẩn dashboard không đồng nghĩa bảo vệ Prometheus/Loki/Tempo khỏi các query hợp lệ khác. Hãy kiểm thử cả giao diện, quyền Query và data scope bằng tài khoản, dữ liệu canary và chính sách thực.

### Tài liệu tham khảo chính thức

- [Grafana — Folder access control, inheritance and permissions](https://grafana.com/docs/grafana/latest/administration/roles-and-permissions/folder-access-control/).
- [Grafana — Manage dashboard permissions](https://grafana.com/docs/grafana/latest/administration/user-management/manage-dashboard-permissions/).
- [Grafana — Dashboard permissions](https://grafana.com/docs/grafana/latest/administration/roles-and-permissions/permissions/).
- [Grafana — Roles and permissions](https://grafana.com/docs/grafana/latest/administration/roles-and-permissions/).
- [Grafana — RBAC overview (Enterprise/Cloud)](https://grafana.com/docs/grafana/latest/administration/roles-and-permissions/access-control/).
- [Grafana — Data source management and Query/Edit/Admin permissions](https://grafana.com/docs/grafana/latest/administration/data-source-management/).
- [Grafana — Data sources and default query access](https://grafana.com/docs/grafana/latest/datasources/).
- [Grafana — Label-Based Access Control for data sources](https://grafana.com/docs/grafana/latest/administration/data-source-management/teamlbac/).
- [Grafana — Configure LBAC for Prometheus](https://grafana.com/docs/grafana/latest/administration/data-source-management/teamlbac/configure-teamlbac-for-prometheus/).
- [Grafana — Configure LBAC for Loki](https://grafana.com/docs/grafana/latest/administration/data-source-management/teamlbac/configure-teamlbac-for-loki/).
- [Grafana — Share dashboards and panels](https://grafana.com/docs/grafana/latest/visualizations/dashboards/share-dashboards-panels/).
- [Grafana — Externally shared dashboards](https://grafana.com/docs/grafana/latest/visualizations/dashboards/share-dashboards-panels/shared-dashboards/).
- [Grafana — Provisioning](https://grafana.com/docs/grafana/latest/administration/provisioning/).
- [Grafana — Grafana Alerting](https://grafana.com/docs/grafana/latest/alerting/).
- [Grafana Loki — LogQL](https://grafana.com/docs/loki/latest/query/log_queries/).
- [Grafana Tempo — TraceQL](https://grafana.com/docs/tempo/latest/traceql/).



