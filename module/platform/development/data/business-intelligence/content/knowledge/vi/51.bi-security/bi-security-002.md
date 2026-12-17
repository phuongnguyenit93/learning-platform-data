# Thiết kế quyền theo vai trò và nguyên tắc quyền tối thiểu

## Mục tiêu học tập

Sau bài học này, người học có thể:

1. Phân biệt xác thực danh tính (authentication) và phân quyền truy cập (authorization).
2. Giải thích RBAC, nhóm người dùng, vai trò, quyền và phạm vi tài nguyên.
3. Áp dụng nguyên tắc quyền tối thiểu, mặc định từ chối và tách biệt nhiệm vụ.
4. Thiết kế ma trận quyền cho Viewer, Analyst, Report Author, Data Model Developer, Data Steward và BI Administrator.
5. Phân biệt quyền ở workspace/project/folder, model/dataset, row, column và nội dung báo cáo.
6. Thiết kế row-level security (RLS) và column-level security (CLS) theo thuộc tính người dùng.
7. Cấu hình quyền theo cách phù hợp với Power BI, Tableau, Looker, Excel, Google Sheets và data warehouse.
8. Kiểm soát export, download, chia sẻ, lịch gửi báo cáo, API và service account.
9. Kiểm thử quyền hiệu lực, quyền cộng dồn và khả năng truy cập ngoài phạm vi.
10. Tổ chức cấp quyền, rà soát định kỳ, thu hồi quyền và kiểm tra nhật ký truy cập.

## 1. Vì sao BI cần thiết kế quyền rõ ràng?

Một hệ thống báo cáo thường tập trung dữ liệu từ nhiều phòng ban. Cùng một mô hình bán hàng có thể chứa doanh thu, giá vốn, chiết khấu, thông tin khách hàng và hiệu suất của từng nhân viên. Người dùng cần dữ liệu để làm việc, nhưng không phải ai cũng cần xem mọi trường hoặc mọi khu vực.

Nếu cấp quyền quá rộng:

- Nhân viên có thể xem dữ liệu lương, biên lợi nhuận hoặc khách hàng ngoài phạm vi.
- Một người chỉ cần xem dashboard có thể được cấp khả năng sửa báo cáo hoặc mô hình.
- Người dùng có thể tải dữ liệu chi tiết về máy cá nhân và chia sẻ ngoài tổ chức.
- Tài khoản cũ vẫn truy cập được sau khi nhân sự chuyển phòng ban hoặc nghỉ việc.
- Một role được thiết kế hẹp vẫn có thể nhận thêm quyền rộng qua group khác.

Nếu cấp quyền quá chặt hoặc thiếu một lớp:

- Người dùng mở được dashboard nhưng tile không truy cập được model.
- Analyst thấy folder nhưng không có quyền Explore.
- Người quản lý không xem được vùng phụ trách do thiếu ánh xạ user-region.
- Báo cáo gửi theo lịch thất bại vì service account không còn quyền nguồn.

Mục tiêu là cho đúng người dùng đúng dữ liệu và đúng thao tác để hoàn thành công việc. Quyền phải được thiết kế từ nhu cầu nghiệp vụ, áp dụng nhất quán ở các lớp dữ liệu và báo cáo, sau đó được kiểm thử bằng cả tình huống được phép lẫn bị từ chối.

Module BUSINESS_INTELLIGENCE hướng tới: **Xây dựng hệ thống báo cáo phục vụ quyết định kinh doanh. Chuẩn hóa chỉ số, lập mô hình dữ liệu, thiết kế bảng tính và bảng điều khiển, kiểm tra số liệu và tổ chức cập nhật báo cáo với Excel, Power BI, Tableau hoặc Looker.** Bảo mật là một phần của thiết kế dữ liệu và quy trình phát hành báo cáo, không phải bước thêm vào sau khi dashboard đã hoàn thành.

## 2. Các khái niệm nền tảng

### 2.1. Authentication và Authorization

- **Authentication (xác thực):** xác nhận người đang đăng nhập là ai. Ví dụ: tài khoản tổ chức, SSO, MFA hoặc khóa bảo mật.
- **Authorization (phân quyền):** xác định danh tính đó được phép làm gì, trên tài nguyên nào và trong điều kiện nào.

Đăng nhập thành công không có nghĩa người dùng được xem tất cả báo cáo. SSO/MFA giúp bảo vệ danh tính; role, group, policy và quyền trên tài nguyên quyết định phạm vi truy cập.

### 2.2. User, group, role và permission

| Thành phần | Ý nghĩa | Ví dụ |
|---|---|---|
| User | Danh tính cá nhân hoặc tài khoản dịch vụ | analyst01@company.example |
| Group | Tập user có nhiệm vụ hoặc phạm vi chung | Sales-Regional-Managers |
| Permission | Một thao tác được phép | View dashboard, Explore, Edit model |
| Role | Tập permission gắn với phạm vi tài nguyên | Regional Analyst |
| Resource | Đối tượng được bảo vệ | Workspace, folder, model, dataset, table |
| Policy | Điều kiện xác định quyền hiệu lực | Region = vùng được gán cho user |

Nên gán role cho group theo chức năng công việc, sau đó quản lý membership của group qua hệ thống danh tính của tổ chức. Gán quyền trực tiếp cho từng user chỉ nên dùng cho ngoại lệ có chủ sở hữu và thời hạn rõ ràng.

### 2.3. RBAC, ABAC và ACL

- **RBAC (Role-Based Access Control):** quyền được cấp thông qua vai trò. Ví dụ Sales Analyst được Explore mô hình Sales.
- **ABAC (Attribute-Based Access Control):** quyết định truy cập dựa trên thuộc tính của user, tài nguyên hoặc ngữ cảnh. Ví dụ user chỉ xem Region khớp với thuộc tính allowed_region.
- **ACL (Access Control List):** danh sách user/group và quyền được gắn trực tiếp với một tài nguyên, ví dụ folder có group A được View và group B được Edit.

Trong BI thường kết hợp cả ba:

- RBAC quyết định người dùng có khả năng nào.
- ABAC giới hạn dữ liệu theo vùng, phòng ban, khách hàng hoặc mức độ nhạy cảm.
- ACL quản lý ai được xem hoặc chỉnh sửa workspace, folder và nội dung cụ thể.

### 2.4. Scope của quyền

Một quyền luôn cần được hiểu cùng phạm vi:

1. **Environment:** development, test, production.
2. **Workspace/site/project:** không gian làm việc của nhóm.
3. **Folder/content:** dashboard, report, workbook, Look hoặc tài liệu.
4. **Model/dataset:** tập dữ liệu và mô hình ngữ nghĩa.
5. **Table/column:** bảng và trường dữ liệu.
6. **Row:** bản ghi thuộc vùng hoặc đối tượng được phép.
7. **Action:** view, query, edit, download, share, publish, administer.

Không suy ra quyền ở lớp này từ quyền ở lớp khác. Ví dụ, được View folder không tự động có quyền truy vấn mọi bảng được dashboard sử dụng.

## 3. Nguyên tắc thiết kế quyền

### 3.1. Least privilege — quyền tối thiểu

Chỉ cấp những quyền cần thiết để hoàn thành nhiệm vụ, trên phạm vi tài nguyên nhỏ nhất có thể.

Ví dụ:

- Người chỉ xem dashboard không cần quyền Explore hoặc sửa LookML.
- Analyst cần truy vấn Sales không cần truy cập Finance Payroll.
- Content Editor cần sửa dashboard trong folder được giao, không cần quản trị toàn instance.
- Service account gửi báo cáo theo lịch chỉ cần đọc model và gửi tới đích đã định, không cần quyền đăng nhập tương tác.

Quyền tối thiểu không có nghĩa là tạo hàng trăm role khó quản lý. Hãy gom nhiệm vụ tương đồng thành nhóm role có chủ sở hữu, mô tả rõ và dễ rà soát.

### 3.2. Default deny — mặc định từ chối

Khi chưa có quyền rõ ràng, mặc định không cho truy cập. Người dùng mới không nên tự động được xem mọi dashboard hoặc mọi dataset chỉ vì đã có tài khoản trong tổ chức.

Nếu một nhóm cần truy cập, cấp quyền có chủ đích và lưu lại lý do. Khi gỡ user khỏi group hoặc hết hạn ngoại lệ, quyền tương ứng phải mất đi.

### 3.3. Separation of duties — tách biệt nhiệm vụ

Không nên để một người tự tạo dữ liệu, tự phê duyệt logic KPI, tự cấp quyền production và tự xác nhận báo cáo của chính mình nếu quy trình có rủi ro cao.

Ví dụ phân tách:

- Data Engineer vận hành pipeline.
- Data Steward phê duyệt định nghĩa và chất lượng dữ liệu.
- BI Developer phát triển model/dashboard.
- Report Owner xác nhận nội dung nghiệp vụ.
- BI Administrator quản lý quyền và cấu hình nền tảng.

Với nhóm nhỏ, một người có thể kiêm nhiều vai trò, nhưng các thay đổi nhạy cảm cần review độc lập hoặc có log phê duyệt.

### 3.4. Need-to-know và defense in depth

- **Need-to-know:** chỉ cung cấp thông tin cần cho nhiệm vụ, không cấp quyền xem toàn bộ vì người dùng thuộc cùng phòng ban.
- **Defense in depth:** bảo vệ ở nhiều lớp: danh tính, warehouse, semantic model, BI platform, folder, export và endpoint.
- **No shared accounts:** không dùng chung tài khoản người thật để truy cập báo cáo; cần truy vết được ai đã thực hiện hành động.
- **Time-bound access:** quyền tạm thời có ngày hết hạn và người phê duyệt.
- **Auditability:** có thể xác định ai đã truy cập, thay đổi, tải hoặc chia sẻ dữ liệu.

### 3.5. Quyền đọc và quyền ghi phải tách rõ

Quyền xem dashboard không nên đi kèm quyền sửa nguồn hoặc model. Quyền chỉnh sửa workbook không đồng nghĩa với quyền thay đổi dữ liệu gốc. Quyền tạo query không đồng nghĩa với quyền publish vào production.

Tách ít nhất các thao tác:

- View / Read.
- Query / Explore.
- Create / Save content.
- Edit / Develop.
- Publish / Deploy.
- Share / Manage access.
- Download / Export.
- Administer.

## 4. Xác định tài sản và phân loại dữ liệu

Trước khi tạo role, lập danh mục dữ liệu và nội dung cần bảo vệ.

### 4.1. Phân loại dữ liệu

Một phân loại đơn giản:

| Mức | Ví dụ | Cách xử lý |
|---|---|---|
| Public nội bộ | KPI tổng hợp đã được phép chia sẻ toàn công ty | Nhân viên có thể xem theo chính sách |
| Internal | Doanh thu tổng hợp, mục tiêu bộ phận | Chỉ user/group có nhiệm vụ liên quan |
| Confidential | Biên lợi nhuận, chiết khấu, hiệu suất cá nhân | Hạn chế theo vai trò và phòng ban |
| Restricted | Lương, thông tin định danh khách hàng, dữ liệu tài chính nhạy cảm | Hạn chế rất hẹp, audit chặt, có thể cần masking hoặc CLS |

Tên mức phân loại phải theo chính sách dữ liệu của tổ chức. Bảng trên chỉ là ví dụ để thiết kế BI.

### 4.2. Lập danh mục tài sản

Với mỗi tài sản, ghi:

- Tên dataset/model/report/folder.
- Chủ sở hữu nghiệp vụ và chủ sở hữu kỹ thuật.
- Mục đích sử dụng.
- Mức phân loại dữ liệu.
- Các trường nhạy cảm.
- Nhóm người dùng được phép.
- Quy tắc row/column access.
- Chính sách download/export.
- Lịch rà soát và thời hạn lưu trữ.

Một dashboard có thể chứa tile từ nhiều model với mức nhạy cảm khác nhau. Phải rà soát từng model và từng trường, không chỉ phân loại theo tên dashboard.

## 5. Thiết kế ma trận vai trò BI

Vai trò mẫu dưới đây là cơ sở thảo luận. Tổ chức cần điều chỉnh theo nền tảng, giấy phép, quy trình phê duyệt và rủi ro thực tế.

| Vai trò | View report | Query/Explore | Create/Edit report | Develop model | Manage access | Admin platform |
|---|---:|---:|---:|---:|---:|---:|
| Executive Viewer | Có | Không | Không | Không | Không | Không |
| Business Analyst | Có | Có, trong model được giao | Có thể tạo nội dung cá nhân | Không | Không | Không |
| Report Author | Có | Có, trong model được giao | Có, trong folder được giao | Không | Hạn chế theo folder nếu cần | Không |
| Data Model Developer | Có | Có | Có ở môi trường phát triển | Có ở project được giao | Không mặc định | Không |
| Data Steward | Có | Theo nhiệm vụ | Review/approve nội dung dữ liệu | Có thể review thay đổi | Không mặc định | Không |
| BI Administrator | Theo nhiệm vụ | Theo nhiệm vụ | Theo nhiệm vụ | Theo nhiệm vụ | Có | Có |

Không nên cấp tất cả quyền trong một role “Power User”. Tách quyền phát triển model, quản lý nội dung và quản trị nền tảng giúp giảm rủi ro thay đổi ngoài ý muốn.

### 5.1. Ví dụ role và group

| Group | Role | Phạm vi dữ liệu | Phạm vi nội dung |
|---|---|---|---|
| BI-Executives | Executive Viewer | Executive model | Folder Executive |
| Sales-Analysts | Business Analyst | Sales model, Region được phép | Folder Sales-Analysis |
| Sales-Report-Authors | Report Author | Sales model | Folder Sales-Shared |
| BI-Developers | Data Model Developer | Project/model được giao | Development workspace |
| BI-Data-Stewards | Data Steward | Model theo domain | Khu vực review/quality |
| BI-Platform-Admins | BI Administrator | Theo phạm vi quản trị | Admin console và folder quản trị |

Một user có thể thuộc nhiều group. Vì thế, cần tính quyền hiệu lực từ tất cả group và role trực tiếp, không chỉ xem role được gán gần nhất.

## 6. Phân quyền theo từng lớp dữ liệu

### 6.1. Workspace, project và folder

Workspace hoặc project xác định ai có thể làm việc trong không gian đó. Folder xác định ai được thấy và chỉnh sửa nội dung cụ thể.

Thực hành:

- Tách Development, Test và Production.
- Giới hạn quyền publish vào Production.
- Chỉ Report Owner hoặc nhóm Author được sửa dashboard chính thức.
- Dùng folder riêng cho báo cáo nhạy cảm.
- Không cấp quyền quản lý folder cha quá rộng nếu folder con có dữ liệu hạn chế.
- Kiểm tra quyền kế thừa và quyền chia sẻ trực tiếp.

### 6.2. Model và dataset

Model/dataset access xác định người dùng được truy vấn dữ liệu nào. Một Analyst Sales có thể được Explore Sales model nhưng không được Explore Payroll model.

Không cấp quyền truy vấn trực tiếp warehouse cho tất cả người xem dashboard nếu semantic layer hoặc BI platform đã cung cấp lớp truy cập được quản trị. Khi cần cấp quyền trực tiếp, hãy giới hạn dataset/table và sử dụng danh tính riêng.

### 6.3. Row-level security (RLS)

RLS giới hạn các hàng mà người dùng có thể nhìn thấy dựa trên danh tính hoặc thuộc tính.

Ví dụ:

- Sales Manager North chỉ xem giao dịch Region = North.
- Sales Manager South chỉ xem Region = South.
- Regional Director xem các vùng được gán trong bảng ánh xạ.
- Account Manager chỉ xem khách hàng thuộc danh mục phụ trách.

Một bảng ánh xạ có thể gồm:

| User Principal | Region |
|---|---|
| north.manager@company.example | North |
| south.manager@company.example | South |
| director@company.example | North |
| director@company.example | South |

Không hard-code danh sách email vào nhiều dashboard. Dùng bảng mapping hoặc user attribute do quản trị viên kiểm soát, có quy trình cập nhật khi đổi nhân sự.

RLS phải được áp dụng tại lớp có thể thực thi quyền truy cập đáng tin cậy: warehouse, semantic model hoặc BI platform. Một filter người dùng có thể tự bỏ trên dashboard không phải là bảo mật.

### 6.4. Column-level security (CLS)

CLS giới hạn field nhạy cảm, ví dụ:

- Salary.
- Personal phone/email.
- Customer tax identifier.
- Gross margin hoặc discount rate.
- Bank account.

Các cách thực hiện:

- Không đưa field nhạy cảm vào model mà nhóm không cần.
- Tách view/model theo mục đích sử dụng.
- Dùng policy tag hoặc quyền truy cập cột ở warehouse.
- Dùng object-level/field-level security của nền tảng khi được hỗ trợ.
- Mask hoặc tokenize giá trị nếu người dùng cần phân tích mà không cần xem dữ liệu gốc.

Ẩn cột trong giao diện chỉ làm giao diện gọn hơn; không thay thế CLS nếu người dùng vẫn có thể truy vấn field qua API, query khác hoặc nguồn dữ liệu.

### 6.5. Aggregation và khả năng suy luận

Ẩn dữ liệu chi tiết chưa chắc ngăn được việc suy luận thông tin nhạy cảm từ số tổng hợp. Ví dụ một dashboard chỉ hiển thị tổng lương của một nhóm có đúng một nhân viên vẫn có thể tiết lộ lương người đó.

Khi dữ liệu nhạy cảm:

- Xác định kích thước nhóm tối thiểu trước khi hiển thị aggregate.
- Hạn chế filter quá chi tiết hoặc kết hợp nhiều dimension.
- Cân nhắc suppress nhóm nhỏ.
- Kiểm tra chênh lệch giữa hai lần truy vấn gần giống nhau có thể làm lộ một cá nhân.
- Đánh giá nguy cơ suy luận cùng Data Steward và chủ sở hữu dữ liệu.

## 7. Ví dụ RLS tại BigQuery

BigQuery hỗ trợ row access policy để giới hạn hàng theo principal được cấp quyền.

Ví dụ bảng mart.sales_fact có cột region:

~~~sql
CREATE ROW ACCESS POLICY north_region_policy
ON bi_prod.reporting.sales_fact
GRANT TO ("group:north-analysts@company.example")
FILTER USING (region = "North");
~~~

Một policy khác có thể cấp cho nhóm South với điều kiện Region tương ứng. Tên project/dataset/table và group email phải thay theo môi trường thật.

Lưu ý khi thiết kế:

- Người dùng cần quyền đọc bảng phù hợp; row access policy bổ sung điều kiện lọc hàng.
- Kiểm tra tất cả policy gắn với bảng và principal; không giả định policy hẹp có thể thu hẹp một quyền khác đang cho phép phạm vi rộng hơn.
- Không cấp quyền truy cập rộng qua group khác cho cùng user.
- Kiểm thử bằng danh tính thành viên thực tế của group.
- Nếu dùng view hoặc BI service account, kiểm tra danh tính thực sự thực thi query và cách quyền được truyền qua.
- Rà soát query cache, extract và bản sao dữ liệu; một bản sao đã được xuất trước khi policy thay đổi có thể vẫn tồn tại ngoài phạm vi kiểm soát của policy hiện tại.

RLS ở warehouse là lớp bảo vệ hữu ích vì được thực thi tại nguồn truy vấn. Tuy nhiên, không thay thế việc kiểm soát export, quyền truy cập bản sao và quy trình thu hồi file đã tải.

## 8. Áp dụng quyền theo công cụ BI

### 8.1. Power BI

Power BI có các lớp quyền khác nhau:

- Workspace roles: Admin, Member, Contributor và Viewer.
- Semantic model permissions: quyền đọc, build và các quyền liên quan theo cách chia sẻ.
- Row-level security (RLS): lọc hàng theo role và user/group.
- Object-level security (OLS): ẩn/bảo vệ bảng hoặc cột trong semantic model khi cấu hình phù hợp.
- Quyền app/report và quyền chia sẻ nội dung.

Ví dụ dynamic RLS:

1. Tạo bảng UserRegion với UserPrincipalName và Region; một user có thể có nhiều dòng nếu được phép xem nhiều vùng.
2. Tạo quan hệ một-nhiều từ dimension Region tới fact Sales theo khóa Region.
3. Đặt biểu thức RLS trên dimension Region để chỉ giữ vùng có ánh xạ tới user đang đăng nhập.

~~~dax
CONTAINS(
    UserRegion,
    UserRegion[UserPrincipalName], USERPRINCIPALNAME(),
    UserRegion[Region], Region[Region]
)
~~~

Biểu thức trên là filter expression của role áp dụng cho bảng Region. Quan hệ một-nhiều từ Region sang Sales truyền phạm vi vùng được phép tới fact. Bảng UserRegion chỉ được dùng để tra cứu ánh xạ trong biểu thức; không cần bật quan hệ hai chiều chỉ để truyền filter từ bảng mapping.

Sau đó gán user hoặc security group vào role RLS trong Power BI Service. Dùng View as role trong Desktop và thử bằng user đại diện sau khi publish. Kiểm tra cả user có một vùng và user có nhiều vùng.

**Điểm cần nhớ:** RLS áp dụng cho người xem có quyền Viewer trong workspace hoặc người dùng có quyền đọc nội dung phù hợp. Workspace Admin, Member và Contributor có quyền chỉnh sửa thường không bị RLS giới hạn như Viewer. Không thêm người cần bị giới hạn dữ liệu vào workspace role có quyền edit; hãy cấp quyền xem qua app hoặc chia sẻ theo cách phù hợp và kiểm thử bằng danh tính thực tế.

OLS có thể bảo vệ tên/giá trị của bảng hoặc cột khỏi nhóm không được phép, nhưng phải thiết kế và kiểm tra cùng RLS. Ẩn field trong Fields pane không phải OLS.

### 8.2. Tableau

Tableau phân quyền thông qua site roles, project/workbook/data source permissions và group. Quyền hiệu lực phụ thuộc site role, permission rules, project và nội dung được chia sẻ.

Thực hành:

- Tạo group theo domain hoặc vùng.
- Gán site role phù hợp với nhiệm vụ.
- Dùng project permissions để quản lý workbook và data source.
- Dùng user filter hoặc data policy phù hợp để giới hạn dữ liệu theo user.
- Kiểm tra workbook tải xuống, download data, web edit và quyền publish.
- Thử bằng tài khoản thuộc nhiều group để phát hiện quyền được cấp rộng ngoài ý muốn.

User filter trong dashboard không nên chỉ dựa vào một filter control mà người dùng có thể thay đổi. Phải kiểm tra cách filter được áp dụng ở data source hoặc policy thực thi và quyền truy cập trực tiếp vào dữ liệu.

### 8.3. Looker

Looker kết hợp permission set, model set và role để quyết định user được làm gì và dùng model nào. Content access quản lý quyền View hoặc Manage Access, Edit đối với folder.

Các cơ chế bổ sung:

- access_filter giới hạn hàng dựa trên user attribute.
- access_grant giới hạn quyền truy cập Explore, join, view hoặc field.
- User attributes cung cấp thuộc tính như Region, Department hoặc Customer Group.
- Model set giới hạn model có thể truy cập; nó không tự thay thế row-level security.

Ví dụ:

~~~lookml
explore: orders {
  access_filter: {
    field: orders.region
    user_attribute: allowed_region
  }
}
~~~

Không dùng hidden để bảo vệ field. Kiểm tra role được cấp trực tiếp và qua group vì quyền của nhiều role có thể cộng dồn.

### 8.4. Excel và Google Sheets

Quyền file và quyền chỉnh sửa bảng tính cần được kiểm soát riêng:

- Chỉ chia sẻ workbook/spreadsheet với người cần truy cập.
- Dùng group tổ chức thay vì gửi link công khai.
- Hạn chế quyền Editor nếu người dùng chỉ cần xem.
- Dùng vùng dữ liệu hoặc file riêng khi nhóm người dùng có phạm vi dữ liệu khác nhau.
- Kiểm tra quyền của thư mục Drive/SharePoint cha và quyền link sharing.
- Quản lý bản sao được tải về và file đính kèm.

Protect Sheet, Protect Workbook hoặc khóa vùng ô trong Excel/Sheets chủ yếu giúp ngăn chỉnh sửa ngoài ý muốn. Chúng không thay thế quyền truy cập file hoặc bảo mật dữ liệu ở nguồn. Ẩn worksheet, cột hoặc dùng filter view không phải RLS.

Nếu người dùng chỉ được xem dữ liệu vùng North, không gửi một workbook chứa mọi vùng rồi trông chờ họ không bỏ filter. Hãy áp dụng RLS ở nguồn/BI model hoặc tạo tập dữ liệu đã lọc và quản lý quyền file của tập đó.

## 9. Kiểm soát export, download và chia sẻ

Quyền xem dashboard không nhất thiết bao gồm quyền tải dữ liệu chi tiết.

Phân biệt:

- View report.
- Export ảnh/PDF.
- Export dữ liệu tổng hợp.
- Download dữ liệu underlying/detail.
- Download workbook hoặc file nguồn.
- Copy, duplicate hoặc share report.
- Tạo subscription hoặc lịch gửi email.
- Truy cập qua API hoặc embedded analytics.

Đối với dữ liệu Confidential/Restricted:

1. Tắt hoặc giới hạn download nếu không có nhu cầu.
2. Chỉ cho export dữ liệu tổng hợp khi có thể.
3. Kiểm tra giới hạn số dòng và trường được export.
4. Hạn chế subscription gửi dữ liệu nhạy cảm qua email.
5. Không nhúng credential hoặc access token vào workbook, script hoặc URL.
6. Đặt thời hạn và nơi lưu cho file export.
7. Xác định người nhận và kênh chia sẻ được phép.
8. Kiểm tra quyền khi dùng embedded report hoặc service account.

Khi cấp quyền export, phải kiểm tra cả đường đi khác: API, download underlying data, copy report, email schedule và quyền truy cập trực tiếp warehouse. Một nút Export bị ẩn không bảo đảm người dùng không thể lấy dữ liệu qua nguồn khác.

## 10. Danh tính dịch vụ và credentials

Service account hoặc tài khoản tự động có thể được dùng để refresh dữ liệu, gửi báo cáo hoặc chạy pipeline. Đây là danh tính kỹ thuật, không phải tài khoản cá nhân.

Nguyên tắc:

- Mỗi integration quan trọng có danh tính riêng.
- Chỉ cấp quyền đọc hoặc ghi đúng dataset/bucket/API cần thiết.
- Không dùng tài khoản admin chung cho mọi pipeline.
- Lưu secret trong secret manager hoặc cơ chế quản lý credential được tổ chức phê duyệt.
- Không đưa mật khẩu, token hoặc private key vào source code, workbook hay file cấu hình chia sẻ.
- Có chủ sở hữu, mục đích, ngày tạo, ngày hết hạn và quy trình rotate/revoke.
- Theo dõi hoạt động của service account như một danh tính riêng.

Phân biệt credentials của data source với người xem report. Nếu report dùng owner credentials hoặc service account, query có thể chạy bằng quyền của danh tính đó. Người xem có thể thấy dữ liệu mà họ không có quyền trực tiếp ở nguồn nếu data source được chia sẻ rộng. Do đó, phải kiểm tra chính sách chia sẻ và row-level restriction ở lớp phù hợp, không mặc định rằng quyền nguồn của từng người xem luôn được áp dụng.

## 11. Quy trình cấp quyền từ yêu cầu đến thu hồi

### 11.1. Tiếp nhận yêu cầu

Mỗi yêu cầu cấp quyền cần có:

- Người yêu cầu và quản lý phê duyệt.
- Người dùng hoặc group nhận quyền.
- Report/model/dataset cần truy cập.
- Mục đích nghiệp vụ.
- Thao tác cần thiết: view, query, edit, export hay admin.
- Phạm vi dữ liệu: toàn công ty, vùng, phòng ban hoặc khách hàng.
- Thời hạn nếu là quyền tạm thời.

### 11.2. Đánh giá và cấp quyền

1. Xác minh danh tính và tình trạng nhân sự.
2. Chọn group/role có sẵn phù hợp nhất.
3. Kiểm tra các role user đã có để tránh cộng dồn quyền rộng.
4. Xác định model, folder và phạm vi row/column.
5. Cấp quyền ở lớp thấp nhất có thể đáp ứng yêu cầu.
6. Ghi lại người phê duyệt, lý do và thời hạn.
7. Kiểm thử bằng user đại diện.

### 11.3. Thay đổi quyền

Khi nhân sự chuyển bộ phận:

- Gỡ group cũ.
- Thêm group mới sau phê duyệt.
- Kiểm tra user attributes như Region/Department.
- Rà soát quyền trực tiếp và các role còn lại.
- Kiểm thử lại dashboard và dữ liệu được phép.

Không chỉ thêm quyền mới rồi giữ nguyên tất cả quyền cũ. Điều đó thường tạo quyền tích lũy vượt quá nhu cầu công việc.

### 11.4. Thu hồi quyền

Khi user nghỉ việc hoặc integration không còn sử dụng:

- Vô hiệu hóa tài khoản theo quy trình IAM.
- Gỡ membership và direct role.
- Thu hồi token, key, credential và session theo chính sách.
- Chuyển quyền sở hữu report/workbook hoặc schedule cho owner mới.
- Rà soát file đã chia sẻ và export có thể còn tồn tại.
- Giữ audit log theo thời hạn lưu trữ.

## 12. Rà soát quyền và audit

### 12.1. Rà soát định kỳ

Lịch tham khảo:

| Nhóm quyền | Tần suất gợi ý | Nội dung |
|---|---|---|
| Admin và developer production | Hàng tháng hoặc theo thay đổi | Xác nhận nhiệm vụ và quyền đặc biệt |
| Data Restricted | Hàng tháng/quý tùy rủi ro | Xác nhận người xem, export và group |
| Business Viewer/Analyst | Hàng quý | Kiểm tra membership và phạm vi model |
| Service account | Hàng quý và khi rotate | Owner, scope, secret, lịch chạy |
| Folder/report sharing | Hàng quý | Link sharing, direct grants, owner và nội dung mồ côi |

Tần suất chính thức cần theo chính sách bảo mật và mức độ nhạy cảm của tổ chức.

### 12.2. Nhật ký cần theo dõi

- Đăng nhập thành công/thất bại.
- Thay đổi group membership và role.
- Thay đổi permission trên workspace, model, dataset hoặc folder.
- Truy vấn dữ liệu nhạy cảm.
- Export/download và subscription.
- Thay đổi RLS/CLS hoặc user attributes.
- Tạo/sửa/xóa service account, token và credential.
- Thay đổi report/model được publish lên production.

Log nên có actor, action, resource, timestamp, outcome và nguồn truy cập khi nền tảng cung cấp. Đảm bảo log được bảo vệ khỏi việc sửa/xóa bởi người bị giám sát.

### 12.3. Phát hiện bất thường

Ví dụ tín hiệu cần điều tra:

- User xem dữ liệu từ nhiều vùng ngoài nhiệm vụ.
- Một tài khoản tải khối lượng lớn bất thường.
- Service account đăng nhập tương tác.
- Quyền admin được cấp ngoài change request.
- Một report Restricted được chia sẻ bằng link công khai.
- Query vào field nhạy cảm ngoài giờ hoặc từ ngữ cảnh bất thường.

Một tín hiệu không tự động chứng minh có sự cố. Cần đối chiếu nhiệm vụ, lịch công việc và phê duyệt trước khi kết luận.

## 13. Ma trận kiểm thử quyền

Giả sử có các nhóm:

- Sales North: chỉ xem dữ liệu Region North.
- Sales South: chỉ xem dữ liệu Region South.
- Sales Analyst: được Explore Sales trong phạm vi được cấp.
- Finance: xem model Finance và field biên lợi nhuận.
- Executive: xem KPI tổng hợp, không xem chi tiết lương.
- BI Developer: phát triển model ở Development, không tự publish Production.

| Tài khoản kiểm thử | Thao tác | Kết quả mong đợi |
|---|---|---|
| User Sales North | Xem dashboard Sales | Chỉ thấy North |
| User Sales North | Thay filter Region = South | Không lấy được dữ liệu South |
| User Sales North | Truy cập URL/query trực tiếp tới model ngoài quyền | Bị từ chối |
| User Sales South | Xem dashboard Sales | Chỉ thấy South |
| User thuộc cả North và một group toàn vùng | Xem Sales | Phải phát hiện quyền rộng cộng dồn và xử lý trước phát hành |
| Executive | Xem dashboard KPI | Xem tổng hợp được phép |
| Executive | Truy vấn field Salary | Bị từ chối hoặc field được bảo vệ |
| Finance | Xem margin | Được phép |
| Sales Analyst | Explore Sales | Được phép trong model/phạm vi đã cấp |
| Sales Analyst | Sửa LookML production | Bị từ chối |
| BI Developer | Sửa model Development | Được phép |
| BI Developer | Publish Production không qua phê duyệt | Bị từ chối |
| Viewer | Export underlying data nhạy cảm | Bị từ chối nếu policy không cho |
| User bị gỡ khỏi group | Mở report sau thu hồi | Không còn quyền |
| Service account refresh | Đọc bảng được giao | Thành công |
| Service account refresh | Đọc bảng Payroll ngoài scope | Bị từ chối |

### 13.1. Kiểm thử âm là bắt buộc

Không chỉ kiểm tra user hợp lệ nhìn thấy dữ liệu. Phải thử cả trường hợp user cố truy cập ngoài phạm vi:

- Thay filter control.
- Mở link trực tiếp.
- Dùng Explore hoặc query khác.
- Export dữ liệu underlying.
- Dùng tài khoản thuộc nhiều group.
- Mở report qua email subscription hoặc embedded link.
- Truy cập sau khi quyền bị thu hồi.

Nếu một user chỉ bị giới hạn bởi filter trên giao diện, họ có thể truy cập cùng nguồn qua đường khác. Hãy kiểm tra policy ở lớp thực thi.

## 14. Xử lý sự cố phân quyền

### 14.1. Người dùng hợp lệ không xem được report

Kiểm tra theo thứ tự:

1. Tài khoản đã xác thực đúng identity provider chưa?
2. User có thuộc group/role cần thiết không?
3. Role có permission view phù hợp không?
4. Model set/dataset access có chứa nguồn report dùng không?
5. Folder/report có ACL cho user/group không?
6. Credentials của data source đang dùng danh tính nào?
7. User attribute có giá trị đúng không?
8. Có policy RLS/CLS loại bỏ dữ liệu không?
9. Có lỗi license, capacity hoặc connection không?

### 14.2. Người dùng thấy dữ liệu ngoài phạm vi

1. Hạn chế hoặc thu hồi quyền gây lộ dữ liệu theo quy trình incident.
2. Xác định dữ liệu, user, report, khoảng thời gian và đường truy cập.
3. Kiểm tra role cộng dồn, group membership và direct grants.
4. Kiểm tra RLS/CLS, service account, owner credentials, extract và file export.
5. Lưu log và bằng chứng.
6. Đánh giá file đã tải hoặc chia sẻ cần thu hồi/xóa theo chính sách.
7. Sửa policy và chạy lại negative tests.
8. Báo cáo người phụ trách bảo mật và Data Owner theo quy trình nội bộ.

Không chỉ ẩn dashboard hoặc xóa link nếu bản sao dữ liệu đã được export. Cần xác định toàn bộ nơi dữ liệu có thể đã đi tới.

## 15. Bài thực hành: thiết kế quyền cho hệ thống báo cáo bán hàng

Một công ty có các nhóm Sales North, Sales South, Finance, Executive và BI Developers. Hệ thống có:

- Model Sales chứa Order ID, Customer ID, Region, Revenue, Cost, Profit.
- Model Finance chứa Budget, Actual, Margin và Payroll.
- Dashboard Sales theo Region.
- Dashboard Executive hiển thị KPI tổng hợp.
- Folder Finance có báo cáo nhạy cảm.
- Bảng UserRegion ánh xạ người dùng với vùng được phép.

Yêu cầu:

1. Phân loại các trường dữ liệu theo mức độ nhạy cảm.
2. Thiết kế group và role cho từng nhóm.
3. Lập ma trận permission: View, Explore, Edit, Develop, Publish, Export, Manage Access và Admin.
4. Xác định lớp thực thi RLS cho Region.
5. Xác định field cần CLS hoặc masking.
6. Đặt quyền folder cho dashboard Sales, Executive và Finance.
7. Quy định ai được publish model/report Production.
8. Thiết kế quyền cho service account refresh.
9. Viết ít nhất tám positive/negative test cases.
10. Đề xuất quy trình rà soát khi một Sales Manager chuyển từ North sang South.

### Gợi ý tự đối chiếu

- Sales North và Sales South có quyền xem cùng loại dashboard nhưng RLS khác nhau.
- Filter Region trên giao diện không đủ để bảo vệ dữ liệu.
- Finance có thể xem Margin theo nhiệm vụ; Sales không mặc định có quyền Finance model.
- Executive chỉ nhận KPI đã được duyệt, không tự động xem Payroll.
- BI Developer phát triển ở Development; Production cần quy trình review/publish.
- Service account chỉ cần đọc nguồn và refresh đích được giao.
- Khi Sales Manager chuyển vùng, gỡ group North, cập nhật UserRegion/attribute, thêm group South và chạy lại test truy cập chéo.
- Nếu user còn một group toàn vùng, quyền có thể vẫn rộng; phải rà soát toàn bộ membership và policy.

## 16. Checklist trước khi phát hành quyền

### Danh tính và vai trò

- [ ] User/group được quản lý qua danh tính tổ chức.
- [ ] Có SSO/MFA theo chính sách áp dụng.
- [ ] Role phản ánh nhiệm vụ, có owner và mô tả.
- [ ] Permission chỉ ở mức cần thiết.
- [ ] Không có tài khoản dùng chung.
- [ ] Quyền đặc biệt có phê duyệt và thời hạn.

### Dữ liệu và nội dung

- [ ] Dataset/model được phân loại và có owner.
- [ ] Workspace/project/folder có quyền phù hợp.
- [ ] RLS được thực thi ở lớp đáng tin cậy.
- [ ] CLS/masking được áp dụng cho trường nhạy cảm.
- [ ] Không dùng hidden/filter control/protect sheet làm bảo mật.
- [ ] Quyền cộng dồn qua nhiều group đã được kiểm tra.
- [ ] Export, download, subscription, API và embedded access đã được rà soát.

### Vận hành và audit

- [ ] Service account có scope tối thiểu và owner rõ.
- [ ] Secret được quản lý an toàn và có lịch rotate.
- [ ] Có quy trình onboarding, transfer và offboarding.
- [ ] Có lịch recertification quyền.
- [ ] Log truy cập và thay đổi quyền được lưu.
- [ ] Positive và negative tests đều PASS.
- [ ] Có quy trình phản ứng khi phát hiện truy cập ngoài phạm vi.

## Ghi nhớ

**Role trả lời người dùng được làm gì; scope trả lời họ được làm trên tài nguyên nào; RLS/CLS trả lời họ được thấy hàng và cột nào.** Hãy mặc định từ chối, cấp quyền tối thiểu theo group, tách nhiệm vụ phát triển và quản trị, kiểm soát export/chia sẻ, và kiểm thử cả đường truy cập trực tiếp lẫn quyền cộng dồn. Bảo mật BI chỉ đáng tin khi danh tính, warehouse, semantic model, nội dung báo cáo và vòng đời quyền cùng được quản trị.

## Tài liệu tham khảo

- [NIST SP 800-53 Rev. 5 — AC-6 Least Privilege](https://csrc.nist.gov/pubs/sp/800/53/r5/upd1/final)
- [NIST — Role Based Access Control](https://csrc.nist.gov/projects/role-based-access-control)
- [Microsoft Learn — Row-level security (RLS) with Power BI](https://learn.microsoft.com/power-bi/enterprise/service-admin-rls)
- [Microsoft Learn — Object-level security (OLS)](https://learn.microsoft.com/power-bi/enterprise/service-admin-ols)
- [Microsoft Learn — Roles in workspaces in Power BI](https://learn.microsoft.com/power-bi/collaborate-share/service-roles-new-workspaces)
- [Tableau Help — Permissions](https://help.tableau.com/current/online/en-us/permissions.htm)
- [Google Cloud — Looker access control and permission management](https://cloud.google.com/looker/docs/access-control-and-permission-management)
- [Google Cloud — BigQuery row-level security](https://cloud.google.com/bigquery/docs/row-level-security-intro)
- [Google Cloud — Column-level security](https://cloud.google.com/bigquery/docs/column-level-security-intro)
- [Microsoft Support — Protection and security in Excel](https://support.microsoft.com/office/protection-and-security-in-excel-7e365a4d-0b4b-4d3e-8e9a-7f6e9c4f9f6c)
