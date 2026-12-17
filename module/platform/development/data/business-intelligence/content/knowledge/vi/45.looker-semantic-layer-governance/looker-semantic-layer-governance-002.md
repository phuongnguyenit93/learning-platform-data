# Phân quyền theo vai trò, model và thư mục nội dung

## Mục tiêu học tập

Sau bài học này, người học có thể:

1. Giải thích ba lớp kiểm soát truy cập trong Looker: feature access, data access và content access.
2. Phân biệt permission set, model set và role; hiểu cách kết hợp chúng để cấp quyền cho user hoặc group.
3. Xây dựng nhóm quyền theo nhiệm vụ như người xem dashboard, analyst, LookML developer và content manager.
4. Cấu hình quyền truy cập model và hiểu giới hạn của model set.
5. Phân biệt quyền xem thư mục với quyền xem dữ liệu trong Look hoặc dashboard.
6. Thiết lập access level View và Manage Access, Edit cho thư mục và hiểu quy tắc kế thừa.
7. Kết hợp user attributes, access_filter và access_grant để giới hạn dữ liệu theo hàng, Explore hoặc field.
8. Kiểm tra quyền hiệu lực khi user nhận nhiều role qua nhiều group.
9. Thiết kế quy trình cấp, rà soát và thu hồi quyền cho lớp ngữ nghĩa Looker.

## 1. Vì sao cần phân quyền theo nhiều lớp?

Một tổ chức có thể có cùng một dashboard doanh thu nhưng nhiều nhóm sử dụng:

- Ban điều hành cần xem dashboard tổng hợp.
- Quản lý vùng chỉ được xem số liệu khu vực mình phụ trách.
- Analyst cần tự tạo truy vấn trong Explore.
- LookML developer cần sửa model và kiểm thử thay đổi.
- Nhóm quản trị nội dung cần sắp xếp thư mục và quản lý người được chia sẻ.

Nếu chỉ cấp quyền xem dashboard, người dùng có thể không truy vấn được dữ liệu cần thiết. Nếu chỉ cấp quyền vào model, họ vẫn có thể không nhìn thấy dashboard được lưu trong thư mục. Nếu cho phép xem thư mục, điều đó cũng không tự động cấp quyền truy cập dữ liệu của các tile.

Looker giải quyết các nhu cầu này bằng ba lớp quyền phối hợp:

1. **Feature access:** người dùng được phép thực hiện hành động nào trong Looker.
2. **Data access:** người dùng được phép truy cập model, Explore, field và hàng dữ liệu nào.
3. **Content access:** người dùng được xem, chỉnh sửa hoặc quản lý Looks, dashboards và folders nào.

Ba lớp phải được thiết kế cùng nhau. Một người chỉ xem dashboard cần quyền xem nội dung, quyền xem dashboard tương ứng và quyền truy cập dữ liệu của các model được dashboard sử dụng. Nếu thiếu một lớp, dashboard có thể không xuất hiện hoặc một số tile không chạy được.

Module **BUSINESS_INTELLIGENCE** hướng tới: **Xây dựng hệ thống báo cáo phục vụ quyết định kinh doanh. Chuẩn hóa chỉ số, lập mô hình dữ liệu, thiết kế bảng tính và bảng điều khiển, kiểm tra số liệu và tổ chức cập nhật báo cáo với Excel, Power BI, Tableau hoặc Looker.** Quản trị lớp ngữ nghĩa phải bảo đảm đúng người được dùng đúng model, đúng nội dung và đúng phạm vi dữ liệu.

~~~mermaid
flowchart TD
    U[User hoặc Group] --> R[Role]
    R --> P[Permission Set<br/>Được làm gì?]
    R --> M[Model Set<br/>Được dùng model nào?]
    U --> C[Content Access<br/>Được xem/sửa folder nào?]
    M --> D[Data controls<br/>access_filter / access_grant]
    P --> F[Feature access<br/>Explore / Develop / View]
    C --> O[Looks / Dashboards / Folders]
    F --> O
    D --> O
~~~

## 2. Ba lớp quyền trong Looker

| Lớp quyền | Câu hỏi cần trả lời | Cơ chế chính |
|---|---|---|
| Feature access | Người dùng có thể làm gì? | Permission sets trong role |
| Data access | Người dùng được truy cập model và dữ liệu nào? | Model sets, access filters, access grants, user attributes |
| Content access | Người dùng được thấy và quản lý nội dung nào? | Folder access levels |

### 2.1. Feature access

Feature access được điều khiển bằng các permission như:

- access_data: truy cập dữ liệu Looker được cấp.
- see_lookml_dashboards: xem LookML dashboards.
- see_looks: xem saved Looks.
- see_user_dashboards: xem dashboard do người dùng tạo.
- explore: mở Explore để tạo truy vấn, Looks và dashboards.
- develop: phát triển LookML.
- save_content, save_looks, save_dashboards: lưu hoặc chỉnh sửa nội dung theo các quyền phụ thuộc.
- manage_spaces: tạo, chỉnh sửa, di chuyển hoặc xóa folders.

Một số permission phụ thuộc permission khác. Ví dụ, see_looks cần access_data; see_user_dashboards phụ thuộc see_looks; explore cũng cần see_looks. Khi tạo permission set, giao diện Looker thể hiện quan hệ cha/con và không cho chọn permission con nếu thiếu quyền cha.

Danh sách permission và permission set mặc định có thể thay đổi theo phiên bản, tính năng được bật và cấu hình instance. Hãy kiểm tra Roles page của chính instance trước khi dùng một danh sách quyền làm mẫu.

### 2.2. Data access

Data access xác định model và dữ liệu người dùng có thể truy cập:

- Model set xác định tập LookML model mà role áp dụng.
- Model và LookML cấu trúc các Explore, joins, views, dimensions và measures được cung cấp.
- access_filter giới hạn các hàng dữ liệu theo user attribute.
- access_grant giới hạn quyền truy cập Explore, join, view hoặc field theo user attribute.
- User attributes có thể cung cấp giá trị vùng, phòng ban, khách hàng hoặc thông tin kết nối riêng cho user/group.

Model set là quyền ở cấp model. Nó không tự động giới hạn user chỉ xem một số hàng trong model và cũng không thay thế access_filter hoặc access_grant.

### 2.3. Content access

Content access gắn với folder và xác định ai có thể thấy hoặc quản lý nội dung được lưu trong đó.

Looker có hai access level chính:

- **View:** thấy folder, xem Looks và dashboards bên trong, có thể sao chép Looks và dashboards.
- **Manage Access, Edit:** có toàn bộ quyền View, đồng thời chỉnh sửa nội dung, quản lý người được cấp quyền, tạo subfolder, đổi tên, di chuyển hoặc xóa nội dung/folder.

Content access được quản lý riêng với feature access. Người dùng cần đồng thời có quyền phù hợp trong role và quyền phù hợp trên folder.

## 3. Permission Set, Model Set và Role

Đây là ba khái niệm trung tâm trong trang Admin → Users → Roles.

### 3.1. Permission Set: người dùng được làm gì?

Permission set là tập hợp một hoặc nhiều permission. Nó mô tả các hành động người dùng được thực hiện.

Ví dụ:

| Permission set mẫu | Quyền tiêu biểu | Mục đích |
|---|---|---|
| Dashboard Viewer | access_data, see_lookml_dashboards, see_looks, see_user_dashboards | Xem dashboard và Looks, không tự tạo truy vấn |
| Analyst | access_data, see_looks, see_user_dashboards, explore | Tự phân tích trong Explore |
| Content Editor | access_data, see_looks, see_user_dashboards, save_content, save_looks, save_dashboards | Tạo/sửa nội dung được phép |
| LookML Developer | access_data, see_lookml, develop, explore và các quyền phát triển cần thiết | Phát triển và kiểm thử LookML |

Đây là cấu hình định hướng, không phải các permission set mặc định bắt buộc. Hãy chọn đúng permission cần cho công việc và kiểm tra dependencies trước khi lưu.

Không cấp develop, manage_models, use_sql_runner, download_without_limit hoặc quyền quản trị chỉ vì người dùng cần xem dashboard. Những quyền này mở rộng khả năng thao tác hoặc phạm vi dữ liệu đáng kể.

### 3.2. Model Set: người dùng được dùng model nào?

Model set chứa một hoặc nhiều LookML model.

Ví dụ:

| Model set | Các model có thể chứa | Nhóm sử dụng |
|---|---|---|
| Sales Models | sales, sales_targets | Kinh doanh |
| Finance Models | finance_actuals, finance_budget | Tài chính |
| Operations Models | inventory, fulfillment | Vận hành |
| Executive Models | executive_summary | Ban điều hành |

Nếu role có permission explore và model set Sales Models, user có thể dùng Explore trong các model được phép theo role đó. User không tự động có quyền truy cập Finance Models nếu model này không thuộc model set của bất kỳ role nào họ nhận được.

Model set phải được gắn vào role mới có hiệu lực. Tạo model set nhưng không đưa vào role và không gán role cho user/group thì chưa cấp quyền cho ai.

### 3.3. Role: ghép quyền thao tác với phạm vi model

Một role kết hợp:

**Role = một Permission Set + một Model Set**

Role được gán cho user hoặc group. Nhờ đó có thể tái sử dụng cùng permission set cho nhiều model set, hoặc cùng model set cho nhiều nhóm có nhiệm vụ khác nhau.

Với Looker (Google Cloud core), cần phân biệt Looker application roles với Google Cloud IAM roles. Looker roles điều khiển feature access, data access và content access bên trong Looker; IAM roles quản lý các thao tác tài nguyên Looker trong Google Cloud console. Hai lớp này phối hợp nhưng không thay thế nhau.

Ví dụ:

| Role | Permission Set | Model Set | Đối tượng |
|---|---|---|---|
| Sales Viewer | Dashboard Viewer | Sales Models | Nhân viên kinh doanh chỉ xem |
| Sales Analyst | Analyst | Sales Models | Analyst kinh doanh |
| Finance Analyst | Analyst | Finance Models | Analyst tài chính |
| Sales LookML Developer | LookML Developer | Sales Models | Developer của model bán hàng |

### 3.4. Nhiều role được cộng dồn

Một user có thể nhận role trực tiếp và nhận thêm role qua một hoặc nhiều group. Looker kết hợp các role đó; user có toàn bộ quyền được cấp qua những role hiệu lực.

Ví dụ:

- Group Sales Viewer cấp quyền xem dashboard trên Sales Models.
- Group Finance Analyst cấp quyền xem và Explore trên Finance Models.
- User thuộc cả hai group.

Kết quả: user xem dashboard trên Sales và có thể Explore Finance. Quyền từ role này không ghi đè hoặc thu hẹp quyền từ role kia.

Vì vậy, thêm một role hẹp không thể thu hồi quyền rộng đã được cấp qua group khác. Trước khi kết luận user bị giới hạn, hãy kiểm tra toàn bộ group membership và role trực tiếp.

Một số permission là instance-wide. Nếu user nhận manage_models hoặc develop trong một role, tác động có thể rộng hơn model set thông thường. Đọc loại permission (Model Specific, Connection Specific hoặc Instance Wide) trước khi kết hợp role.

## 4. Nhóm người dùng và cách tổ chức role

Nên quản lý quyền theo group dựa trên chức năng công việc thay vì gán thủ công cho từng cá nhân.

Ví dụ nhóm:

- BI-Executives
- Sales-Managers
- Sales-Analysts
- Finance-Analysts
- LookML-Developers
- Content-Curators

Quy trình phổ biến:

1. Xác định nhóm người có cùng nhiệm vụ.
2. Tạo hoặc tái sử dụng group trong Admin → Users → Groups.
3. Tạo permission set cho hành động cần thiết.
4. Tạo model set cho dữ liệu/model cần truy cập.
5. Tạo role bằng cách ghép permission set và model set.
6. Gán group vào role.
7. Gán content access cho group tại folder liên quan.
8. Kiểm tra quyền hiệu lực bằng một user đại diện thuộc group.

Nếu một user có nhiệm vụ đặc biệt, có thể tạo group riêng chỉ chứa một người. Cách này vẫn giữ được mô hình quản trị theo group và dễ mở rộng sau này.

## 5. Phân biệt quyền model với giới hạn dữ liệu chi tiết

Model set giới hạn những model người dùng được dùng. Khi cần bảo vệ sâu hơn trong cùng một model, cần dùng các cơ chế khác.

### 5.1. Giới hạn hàng bằng access_filter

Ví dụ mỗi quản lý chỉ xem Region được gán trong user attribute allowed_region:

~~~lookml
explore: orders {
  access_filter: {
    field: orders.region
    user_attribute: allowed_region
  }
}
~~~

User attribute allowed_region được quản trị viên gán cho user hoặc group, ví dụ North hoặc South. Looker áp dụng điều kiện này vào truy vấn như một filter tự động.

Access filter phù hợp khi nhiều người dùng cùng một model nhưng chỉ được xem các hàng khác nhau. Không dùng dashboard filter thông thường để thay thế kiểm soát hàng dữ liệu.

### 5.2. Giới hạn Explore, join, view hoặc field bằng access_grant

Access grant dùng user attribute và danh sách giá trị được phép để kiểm soát quyền truy cập cấu trúc LookML.

Ví dụ, chỉ phòng Finance và Executive được truy cập trường dữ liệu tài chính:

~~~lookml
access_grant: can_view_financial_data {
  user_attribute: department
  allowed_values: ["finance", "executive"]
}
~~~

Khai báo access grant trong model file. Trong view file, yêu cầu quyền đó tại field:

~~~lookml
view: orders {
  dimension: margin_amount {
    type: number
    sql: ${TABLE}.margin_amount ;;
    required_access_grants: [can_view_financial_data]
  }
}
~~~

Trong ví dụ, user attribute department phải có giá trị đúng là finance hoặc executive. User không có giá trị được phép sẽ không truy cập được field bị bảo vệ.

Có thể dùng required_access_grants ở cấp Explore, join, view hoặc field. Nếu nhiều access grant cùng được yêu cầu, user phải thỏa tất cả các điều kiện đó.

Lưu ý:

- User attribute dùng cho access grant không được để User Access = Edit; nên dùng None hoặc View.
- Giá trị allowed_values phải khớp chính xác với giá trị user attribute.
- Access grant là kiểm soát cấu trúc LookML; access_filter là giới hạn hàng dữ liệu. Hai cơ chế giải quyết hai bài toán khác nhau.

### 5.3. Không dùng hidden làm bảo mật

Tham số hidden trên field hoặc Explore chủ yếu làm giao diện gọn hơn:

- hidden field có thể bị ẩn khỏi field picker nhưng người dùng vẫn có thể truy cập qua nội dung hoặc liên kết đã lưu trong một số tình huống.
- hidden Explore bị ẩn khỏi menu nhưng nội dung đã lưu có thể vẫn tham chiếu Explore đó.

Muốn giới hạn quyền truy cập thực sự, dùng model set, permission, access_filter, access_grant hoặc quyền database phù hợp. Không coi hidden là cơ chế bảo vệ dữ liệu nhạy cảm.

### 5.4. Giới hạn database connection cho developer

LookML developer có thể sửa model nên không bị giới hạn giống người dùng chỉ chạy Explore. Khi cần hạn chế developer truy cập database connection nào, sử dụng project để gắn model với các connection được phép.

Giới hạn project cũng áp dụng cho SQL Runner, giúp developer không truy vấn các database connection bị cấm bằng công cụ đó. Kiểm tra kỹ ranh giới project: nếu developer có quyền xem một model thuộc project, họ có thể xem các model khác trong cùng project theo quy tắc dự án. Không chia model set nhỏ rồi mặc định rằng developer chỉ nhìn thấy một model nếu nhiều model dùng chung project có quyền truy cập.

## 6. Phân quyền thư mục nội dung

Looker lưu Looks và dashboards trong folders. Folder access xác định ai thấy hoặc quản lý nội dung đó.

### 6.1. View

User/group có View có thể:

- Thấy folder trong giao diện.
- Mở folder và xem danh sách Looks/dashboards.
- Mở nội dung nếu có đủ feature access và data access.
- Sao chép Looks và dashboards theo quyền View.

View không cấp quyền Explore, không cấp model access và không cấp quyền sửa nội dung.

### 6.2. Manage Access, Edit

User/group có Manage Access, Edit có quyền View và có thể:

- Sửa Looks và dashboards trong folder.
- Quản lý người/group được cấp quyền trên folder.
- Tạo subfolder.
- Đổi tên, di chuyển hoặc xóa folder.
- Di chuyển hoặc xóa Looks/dashboards.

Để quản lý folder, user còn cần các permission Looker phù hợp, ví dụ manage_spaces cho thao tác tạo, sửa, di chuyển hoặc xóa folder.

Trong giao diện Looker, Manage Access, Edit gộp khả năng sửa nội dung và quản lý quyền folder. Nếu muốn người dùng sửa nội dung nhưng không thay đổi quyền folder, cần xem xét cách quản trị bằng API-only service account theo hướng dẫn chính thức và quy trình kiểm soát riêng.

### 6.3. Kế thừa quyền từ folder cha

Quyền folder có quy tắc kế thừa quan trọng:

- Manage Access, Edit ở folder cha truyền xuống toàn bộ cây subfolder. Không thể thu hẹp quyền này ở folder con.
- View có thể bị gỡ ở cấp folder con để ẩn một nhánh nội dung khỏi nhóm người dùng.

Vì vậy, không cấp Manage Access, Edit ở folder cha cho nhóm quá rộng nếu cần bảo vệ một số folder con.

~~~mermaid
flowchart TD
    S[Shared] --> A[Sales]
    S --> B[Finance]
    A --> A1[Regional]
    A --> A2[Executive]
    B --> B1[Budget]
    B --> B2[Payroll]
    V[View ở Shared] -. kế thừa .-> A
    V -. kế thừa .-> B
    X[Remove View tại Payroll] -. chặn nhánh .-> B2
~~~

Ví dụ: toàn bộ nhân viên được View trên Shared; nhóm Payroll được cấp View hoặc Manage Access, Edit ở folder Payroll; những nhóm khác không được cấp View tại Payroll. Kiểm tra quyền kế thừa của folder cha trước khi thêm quyền tại folder con.

### 6.4. Kiểm tra cấu hình mặc định của Shared

Trong cấu hình mặc định được tài liệu Looker mô tả, group All Users có thể được gán Manage Access, Edit tại Shared và quyền này truyền xuống các subfolder.

Nếu tổ chức muốn hệ thống có giới hạn:

1. Kiểm tra access level hiện tại của All Users tại Shared.
2. Nếu chính sách yêu cầu, chuyển All Users sang View ở Shared.
3. Tại folder cần riêng tư, gỡ All Users khỏi danh sách quyền.
4. Thêm các group cụ thể với View hoặc Manage Access, Edit.
5. Kiểm tra kế thừa từ folder cha và thử bằng tài khoản đại diện.

Không giả định mọi instance đang dùng cấu hình mặc định; phải kiểm tra cấu hình thực tế trước khi thay đổi. Việc sửa Shared có thể ảnh hưởng tới toàn bộ người dùng và nội dung trong cây thư mục.

## 7. Quyền xem dashboard cần nhiều điều kiện cùng lúc

Để user xem được một dashboard hoặc Look, phải kiểm tra đồng thời:

| Thành phần | Với Look | Với user-defined dashboard | Với LookML dashboard |
|---|---|---|---|
| Folder access | View | View | Tùy vị trí nội dung và quyền truy cập tương ứng |
| Feature permission | access_data + see_looks | access_data + see_user_dashboards (phụ thuộc see_looks) | access_data + see_lookml_dashboards |
| Model access | Có quyền model chứa dữ liệu của Look | Có quyền các model dùng trong tiles | Có quyền các model dùng trong tiles |
| Data restrictions | access_filter/access_grant nếu có | access_filter/access_grant nếu có | access_filter/access_grant nếu có |

Nếu user thấy tên dashboard nhưng thiếu quyền dữ liệu:

- Look có thể mở nhưng truy vấn không chạy và không hiển thị dữ liệu.
- Dashboard có thể hiển thị tile trống hoặc lỗi với tile dùng model user không có quyền.
- Dashboard dùng nhiều model có thể chỉ hiển thị tile từ model được phép; tile khác báo lỗi.

Muốn xem dashboard không đồng nghĩa với được phép mở Explore và tự tạo truy vấn. Nếu user chỉ xem nội dung, không cấp explore trừ khi nhiệm vụ yêu cầu.

### 7.1. Tạo dashboard-only user

Một role chỉ xem dashboard thường cần:

1. Model set chỉ chứa model được dashboard sử dụng.
2. Permission set chỉ có quyền cần cho loại dashboard cần xem, ví dụ access_data và see_lookml_dashboards; nếu có user-defined dashboard thì thêm see_looks và see_user_dashboards.
3. Không cấp explore nếu người dùng không cần tự tạo truy vấn.
4. Cấp View ở folder chứa dashboard.
5. Kiểm tra mọi tile của dashboard có dùng model nằm trong model set.

Đây là mẫu role cần điều chỉnh theo loại dashboard và nội dung thực tế.

## 8. Ma trận vai trò mẫu cho nhóm BI

Bảng sau là gợi ý thiết kế, không phải bộ role mặc định của Looker:

| Vai trò | Permission set gợi ý | Model set | Content access |
|---|---|---|---|
| Executive Viewer | access_data, quyền xem đúng loại dashboard/Look | Executive Models | View ở folder Executive |
| Business Analyst | access_data, see_looks, see_user_dashboards, explore; thêm quyền lưu nếu cần | Model theo bộ phận | View; Manage Access, Edit chỉ ở folder được phép tạo/sửa nội dung |
| LookML Developer | access_data, see_lookml, develop và quyền phát triển cần thiết | Model/project được giao | View hoặc Manage Access, Edit theo nhu cầu quản lý nội dung |
| Content Curator | quyền xem và lưu nội dung, manage_spaces nếu quản lý folder | Chỉ model cần thiết cho nội dung | Manage Access, Edit ở folder phụ trách |
| Data Administrator | Quyền quản trị phù hợp với nhiệm vụ và kiểm soát thay đổi | Model set phù hợp với phạm vi quản trị | Quản lý folder theo trách nhiệm |

Không cấp Admin role cho Content Curator hoặc Business Analyst chỉ để họ sửa dashboard hay folder. Tách quyền quản trị LookML, quản trị nội dung và quản trị toàn instance.

## 9. Quy trình cấp quyền từ đầu đến cuối

### Bước 1: Lập danh mục tài nguyên

Ghi lại:

- Danh sách LookML models và project tương ứng.
- Các Explore, views và field nhạy cảm.
- Dashboard/Look quan trọng và folder đang lưu.
- Nhóm người dùng và nhiệm vụ của từng nhóm.
- Quy tắc phân vùng dữ liệu, ví dụ Region hoặc Department.

### Bước 2: Tạo group theo nhiệm vụ

Vào Admin → Users → Groups, tạo group có tên phản ánh công việc. Ưu tiên membership theo hệ thống quản lý danh tính nếu tổ chức đã tích hợp.

Tránh tạo nhiều group gần giống nhau nhưng không có chủ sở hữu hoặc tiêu chí thành viên rõ ràng.

### Bước 3: Tạo Model Set

Vào Admin → Users → Roles:

1. Mở phần Model Sets.
2. Tạo model set mới.
3. Chọn đúng các model cần cho nhiệm vụ.
4. Đặt tên mô tả rõ phạm vi.
5. Lưu và rà soát model set trước khi gắn vào role.

### Bước 4: Tạo Permission Set

1. Chọn Add Permission Set.
2. Đặt tên theo khả năng, ví dụ Sales Dashboard Viewer.
3. Chọn quyền cần thiết.
4. Kiểm tra các permission phụ thuộc.
5. Kiểm tra loại permission: model-specific, connection-specific hay instance-wide.
6. Lưu và ghi lại lý do cấp từng quyền nhạy cảm.

### Bước 5: Tạo Role

1. Chọn Add Role.
2. Đặt tên theo nhiệm vụ.
3. Chọn permission set.
4. Chọn model set.
5. Gán group hoặc user.
6. Kiểm tra role summary và các cảnh báo compatibility.
7. Lưu role.

Một số tổ hợp permission/model set có ràng buộc đặc biệt. Ví dụ develop và manage_models có thể yêu cầu All model set; manage_modelsets_restricted không tương thích với All model set. Đọc cảnh báo của giao diện trước khi xác nhận.

### Bước 6: Cấu hình Content Access

1. Mở Admin → Users → Content Access hoặc mở folder và chọn Manage Access.
2. Chọn folder.
3. Thêm group hoặc user.
4. Chọn View hoặc Manage Access, Edit.
5. Kiểm tra folder có kế thừa từ parent không.
6. Kiểm tra tác động tới subfolder.

### Bước 7: Thiết lập giới hạn dữ liệu

Nếu cần giới hạn theo hàng, cấu hình user attribute và access_filter. Nếu cần giới hạn Explore/join/view/field, cấu hình access_grant và required_access_grants. Nếu cần giới hạn kết nối database cho developer, kiểm tra project và connection.

### Bước 8: Kiểm thử quyền hiệu lực

Không chỉ kiểm tra role vừa tạo. Hãy kiểm tra user thực tế có thể nhận role từ nhiều group, role trực tiếp và user attribute override.

## 10. Ma trận kiểm thử quyền

Giả sử có:

- Group Sales Viewer: chỉ xem dashboard Sales.
- Group Sales Analyst: được Explore Sales.
- Group Finance Viewer: chỉ xem dashboard Finance.
- Folder Sales và Finance riêng biệt.
- Model Sales và Finance riêng biệt.

| Tài khoản thử | Kết quả cần kiểm tra |
|---|---|
| User chỉ thuộc Sales Viewer | Xem dashboard Sales; không Explore Sales; không xem Finance |
| User chỉ thuộc Sales Analyst | Explore Sales; chỉ xem folder Sales nếu có View |
| User thuộc Sales Viewer và Finance Viewer | Xem cả hai dashboard; không tự có Explore |
| User thuộc Sales Viewer và Sales Analyst | Có thể Explore Sales vì quyền được cộng dồn |
| User có View folder nhưng thiếu access_data/model access | Thấy nội dung nhưng dữ liệu không chạy hoặc tile trống |
| User có access_data/model access nhưng thiếu folder View | Không thấy nội dung trong folder |
| User thuộc Finance nhưng user attribute department không thỏa access_grant | Không truy cập được field/Explore bị bảo vệ |
| User có allowed_region = North | Chỉ thấy hàng North khi access_filter áp dụng đúng |

Kiểm thử cả đường dẫn trực tiếp tới Look/dashboard và thao tác từ folder. Nội dung có thể được chia sẻ qua nhiều vị trí, nên đừng chỉ dựa vào trang điều hướng mặc định.

## 11. Các lỗi phân quyền thường gặp

| Lỗi | Hệ quả | Cách xử lý |
|---|---|---|
| Chỉ cấp View folder và nghĩ rằng user sẽ xem được dữ liệu | Dashboard có thể không chạy | Bổ sung feature permission và model/data access phù hợp |
| Chỉ cấp model set nhưng không cấp folder View | User không thấy dashboard/Look đã lưu | Cấp content access ở folder tương ứng |
| Gán role hẹp nhưng user còn role rộng qua group khác | User vẫn có quyền rộng | Kiểm tra tất cả group membership và direct roles |
| Cấp Manage Access, Edit ở folder cha | Quyền chỉnh sửa truyền xuống subfolder | Chỉ cấp ở nhánh cần quản lý |
| All Users có Manage Access, Edit trên Shared ngoài ý muốn | Mọi người có thể sửa và quản lý nội dung trong cây Shared | Rà soát Shared và thiết kế hệ thống restricted nếu cần |
| Dùng hidden để bảo vệ field | Field có thể vẫn truy cập qua link hoặc nội dung đã lưu | Dùng model access hoặc access_grant |
| Dùng dashboard filter để giới hạn hàng nhạy cảm | Người dùng có thể truy vấn bằng Explore khác | Dùng access_filter hoặc bảo mật ở database |
| Dùng model set để giới hạn Region | Model set không lọc hàng trong cùng model | Dùng access_filter với user attribute |
| Cấp explore cho dashboard-only user | Người dùng có thể tự tạo truy vấn ngoài nhu cầu | Loại explore khỏi permission set |
| Không kiểm tra tile đa model | Một phần dashboard trống/lỗi | Cấp model access cho mọi model mà dashboard cần |
| Developer có model trong project rộng | Có thể xem các model khác cùng project | Rà soát project và connection boundary |
| User attribute dùng cho access_grant để Edit | Access grant không chấp nhận thuộc tính có thể tự sửa | Dùng User Access None hoặc View |

## 12. Bài thực hành: phân quyền cho Sales, Finance và Executive

Một tổ chức có ba nhóm:

- Sales: cần xem dashboard bán hàng; một số analyst được tự tạo truy vấn.
- Finance: cần xem báo cáo tài chính và trường biên lợi nhuận.
- Executive: cần xem dashboard tổng hợp từ Sales và Finance.

Các model:

- sales_model.
- finance_model.
- executive_model.

Các folder:

- Shared/Business/Sales.
- Shared/Business/Finance.
- Shared/Executive.

Yêu cầu bảo mật:

- Sales Viewer không được truy cập finance_model.
- Sales Analyst được Explore sales_model.
- Finance Viewer được xem finance dashboard; field margin chỉ dành cho department = finance hoặc executive.
- Executive Viewer xem dashboard tổng hợp dùng cả sales_model và finance_model nhưng không cần Explore.
- Mỗi Regional Manager trong Sales chỉ xem Region được gán.
- Content Curator được quản lý folder Sales nhưng không có quyền sửa LookML.

**Yêu cầu thực hiện:**

1. Tạo các group theo nhiệm vụ.
2. Tạo model sets Sales, Finance và Executive.
3. Đề xuất permission sets tối thiểu cho từng nhóm.
4. Tạo role bằng cách kết hợp permission set và model set.
5. Cấu hình folder access cho từng group.
6. Đề xuất user attribute department và allowed_region.
7. Viết access_grant cho field margin và access_filter cho Region.
8. Kiểm tra tác động khi một user thuộc đồng thời Sales Viewer và Sales Analyst.
9. Kiểm tra dashboard Executive có tile từ hai model.
10. Lập ma trận kiểm thử để xác nhận user không xem được model, field hoặc folder ngoài phạm vi.

### Gợi ý tự đối chiếu

- Sales Viewer: quyền xem dashboard và model Sales, không có explore.
- Sales Analyst: có explore trên Sales Models.
- Finance Viewer: có quyền xem Finance dashboard và model Finance; field margin cần access_grant.
- Executive Viewer: model set gồm Sales và Finance hoặc model tổng hợp phù hợp; permission set chỉ xem dashboard.
- Regional Manager: access_filter dựa trên allowed_region.
- Content Curator: folder Manage Access, Edit trên Sales; không cần develop.
- User thuộc cả Sales Viewer và Sales Analyst sẽ có quyền Explore Sales do role được cộng dồn.
- Executive dashboard dùng hai model thì user phải có quyền dữ liệu trên cả hai model để tất cả tile chạy.

## 13. Checklist trước khi phát hành quyền

### Role và model

- [ ] Permission set chỉ chứa quyền cần thiết cho nhiệm vụ.
- [ ] Model set chỉ chứa model cần thiết.
- [ ] Role ghép đúng permission set và model set.
- [ ] Đã kiểm tra permission dependencies và loại permission.
- [ ] Đã rà soát role trực tiếp và role qua group.
- [ ] Không có role rộng ngoài dự kiến.
- [ ] Project/connection boundary phù hợp với developer.

### Data access

- [ ] Row-level restrictions dùng access_filter khi cần.
- [ ] Field/Explore restrictions dùng access_grant hoặc model phù hợp.
- [ ] User attributes có giá trị đúng và không cho user tự sửa nếu dùng cho bảo mật.
- [ ] Không dùng hidden hoặc dashboard filter làm cơ chế bảo mật.
- [ ] Đã kiểm tra join, model và dashboard đa model.

### Content access

- [ ] User/group có View đúng folder.
- [ ] Chỉ nhóm quản lý nội dung có Manage Access, Edit.
- [ ] Đã kiểm tra quyền kế thừa từ folder cha.
- [ ] Đã rà soát All Users ở Shared.
- [ ] Không cấp Manage Access, Edit ở folder cha nếu cần hạn chế folder con.

### Kiểm thử và vận hành

- [ ] Đã thử bằng user đại diện cho từng group.
- [ ] Đã thử user thuộc nhiều group và có direct role.
- [ ] Dashboard và Looks chạy được với đúng model access.
- [ ] User không thể truy vấn field/row ngoài phạm vi.
- [ ] Có chủ sở hữu role, model set, permission set và folder.
- [ ] Có lịch rà soát quyền định kỳ và quy trình thu hồi khi đổi vị trí/nghỉ việc.

## Ghi nhớ

**Role quyết định người dùng được làm gì trên những model nào; content access quyết định họ thấy hoặc quản lý folder nào.** Model set không thay thế row-level security; folder View không cấp data access; dashboard permission không tự cấp quyền Explore. Quyền từ nhiều role được cộng dồn, nên luôn kiểm tra group membership và direct roles. Dùng access_filter cho giới hạn hàng, access_grant cho Explore/join/view/field, và cấu hình folder access theo nguyên tắc chỉ cấp đủ quyền cần thiết trước khi bàn giao lớp ngữ nghĩa Looker của BUSINESS_INTELLIGENCE.

## Tài liệu tham khảo

- [Looker documentation — Access control and permission management](https://cloud.google.com/looker/docs/access-control-and-permission-management)
- [Looker documentation — Admin settings: Roles](https://cloud.google.com/looker/docs/admin-panel-users-roles)
- [Looker documentation — Organizing and managing access to content](https://cloud.google.com/looker/docs/organizing-spaces)
- [Looker documentation — Designing and configuring a system of access levels](https://cloud.google.com/looker/docs/access-levels)
- [Looker documentation — access_grant parameter](https://cloud.google.com/looker/docs/reference/param-model-access-grant)
- [Looker documentation — Admin settings: User attributes](https://cloud.google.com/looker/docs/admin-panel-users-user-attributes)
