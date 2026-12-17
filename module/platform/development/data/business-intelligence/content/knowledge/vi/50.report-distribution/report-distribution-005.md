# Nhúng báo cáo vào ứng dụng và xác định cơ chế xác thực phù hợp

> **Chương:** Phân phối báo cáo  
> **Mô-đun:** BUSINESS_INTELLIGENCE — xây dựng hệ thống báo cáo phục vụ quyết định kinh doanh; chuẩn hóa chỉ số, lập mô hình dữ liệu, thiết kế bảng tính và bảng điều khiển, kiểm tra số liệu và tổ chức cập nhật báo cáo với Excel, Power BI, Tableau hoặc Looker.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt chia sẻ liên kết, nhúng báo cáo và tích hợp qua API.
- Phân biệt authentication (xác thực danh tính) với authorization (phân quyền).
- Chọn cách đăng nhập phù hợp cho nhân viên nội bộ, khách hàng B2B, đối tác và công chúng.
- Mô tả luồng SSO và luồng cấp token nhúng qua backend.
- Thiết kế quyền theo người dùng, tổ chức/tenant, vai trò và phạm vi dữ liệu.
- Áp dụng row-level security (RLS) hoặc user attributes để giới hạn dữ liệu.
- Nhận diện khác biệt giữa mô hình nhúng của Power BI, Tableau, Looker và Looker Studio.
- Bảo vệ secret, access token, embed token và thông tin định danh.
- Kiểm thử truy cập trái phép, hết hạn token, tenant isolation, drill và export.
- Lập checklist phát hành báo cáo nhúng an toàn.

## 2. Nhúng báo cáo là gì?

Nhúng báo cáo (embedded analytics) là đưa một báo cáo, dashboard hoặc visual vào giao diện của một ứng dụng khác. Người dùng có thể xem dữ liệu tại nơi họ đang làm việc mà không phải chuyển sang cổng BI riêng.

Ví dụ:

- Nhân viên bán hàng mở CRM và xem doanh thu cửa hàng mình.
- Đối tác đăng nhập portal và xem hiệu quả phân phối theo hợp đồng.
- Khách hàng doanh nghiệp mở trang quản trị và xem mức sử dụng dịch vụ.
- Quản lý vận hành mở ứng dụng và drill từ KPI đến dữ liệu chi tiết.

Nhúng báo cáo tạo trải nghiệm liền mạch nhưng cũng tạo thêm ranh giới bảo mật: ứng dụng chủ, nền tảng BI, nguồn dữ liệu và danh tính người dùng phải thống nhất về quyền.

### 2.1. Phân biệt ba cách phân phối

| Cách | Cách hoạt động | Phù hợp khi |
|---|---|---|
| **Chia sẻ liên kết** | Người dùng mở báo cáo tại nền tảng BI | Nhóm đã có tài khoản và dùng trực tiếp công cụ BI |
| **Nhúng (embed)** | Báo cáo hiển thị trong ứng dụng qua iframe hoặc SDK | Muốn người dùng làm việc trong ứng dụng hiện có |
| **Tích hợp API** | Ứng dụng gọi API để lấy dữ liệu, metadata hoặc điều khiển nội dung | Cần trải nghiệm tùy biến sâu hoặc xử lý riêng |

Iframe/SDK không tự tạo quyền truy cập. Người dùng vẫn phải được xác thực và chỉ được xem dữ liệu đã được cấp quyền.

### 2.2. Public embed và private embed

- **Public embed:** nội dung có thể được truy cập công khai theo cơ chế nền tảng. Chỉ dùng cho dữ liệu đã được duyệt để công bố rộng rãi.
- **Private/authenticated embed:** người xem phải có danh tính hoặc token hợp lệ và được cấp quyền.
- **Signed/token-based embed:** backend tạo URL hoặc token có chữ ký/thời hạn để mở nội dung theo danh tính và quyền cụ thể.

Không dùng public embed cho doanh thu, thông tin khách hàng, hiệu quả nhân viên, ngân sách hoặc dữ liệu hợp đồng. URL khó đoán, filter ẩn và nút không hiển thị không phải biện pháp bảo mật.

## 3. Authentication và Authorization

Hai khái niệm này giải quyết hai câu hỏi khác nhau:

- **Authentication (AuthN):** người đang truy cập là ai? Ví dụ đăng nhập qua Microsoft Entra ID hoặc Google Identity.
- **Authorization (AuthZ):** người đó được phép làm gì và xem dữ liệu nào? Ví dụ xem Sales của Store A nhưng không xem Store B.

Đăng nhập thành công không có nghĩa người dùng được quyền xem mọi báo cáo hoặc mọi dòng dữ liệu.

### 3.1. Các lớp quyền

| Lớp | Câu hỏi |
|---|---|
| Ứng dụng chủ | Người dùng có đăng nhập portal không? |
| Tổ chức/tenant | Người dùng thuộc công ty hoặc khách hàng nào? |
| Báo cáo | Người dùng có quyền mở report/dashboard này không? |
| Tính năng | Có được drill, export, download hoặc share không? |
| Dữ liệu | Được xem Region, Store, Customer hoặc Account nào? |
| Nguồn dữ liệu | Credential/service identity có quyền đọc đúng dataset không? |

Phải kiểm soát mọi lớp liên quan. Chỉ ẩn menu hoặc nút Export ở giao diện không ngăn người dùng gọi API nếu backend không kiểm tra quyền.

### 3.2. SSO và các giao thức danh tính

Single Sign-On (SSO) cho phép người dùng đăng nhập qua Identity Provider (IdP) được tổ chức tin cậy rồi truy cập các ứng dụng liên kết.

- **OpenID Connect (OIDC):** lớp xác thực dựa trên OAuth 2.0, thường dùng ID token để truyền danh tính.
- **SAML 2.0:** giao thức trao đổi assertion xác thực, phổ biến trong môi trường doanh nghiệp.
- **OAuth 2.0:** khung ủy quyền cho ứng dụng truy cập tài nguyên; không tự đồng nghĩa với đăng nhập người dùng nếu thiếu lớp định danh như OIDC.

SSO giảm số lần đăng nhập, nhưng quyền trong BI vẫn cần được ánh xạ từ danh tính và nhóm/role sang quyền report, model và dữ liệu.

## 4. Chọn mô hình theo đối tượng người xem

| Đối tượng | Ví dụ | Mô hình thường phù hợp |
|---|---|---|
| Nhân viên nội bộ | Sales, Finance, Operations | SSO bằng tài khoản tổ chức; quyền theo nhóm và vai trò |
| Công ty con | Đơn vị thành viên | SSO liên kết/federation; quyền theo tổ chức |
| Khách hàng B2B | Người dùng portal của từng khách hàng | Backend xác thực ứng dụng, cấp token theo user/tenant |
| Đối tác | Nhà phân phối, đại lý | Danh tính đối tác và quyền theo hợp đồng |
| Công chúng | Báo cáo thống kê đã công khai | Public embed sau khi phê duyệt dữ liệu |

Không chọn public embed chỉ vì người xem bên ngoài không có tài khoản BI. Với dữ liệu riêng tư, hãy dùng mô hình nhúng có xác thực.

### 4.1. Câu hỏi quyết định

1. Người xem là nhân viên, khách hàng, đối tác hay công chúng?
2. Họ đã có tài khoản trong IdP nào?
3. Mỗi người có cần danh tính riêng để audit không?
4. Dữ liệu có phải tách theo tenant, Region hoặc Store không?
5. Người dùng có cần export, drill, download hoặc tạo nội dung mới không?
6. Ai chịu trách nhiệm cấp và thu hồi quyền?
7. License, capacity và giới hạn nền tảng đáp ứng mô hình đó không?

## 5. Kiến trúc nhúng an toàn

Với báo cáo riêng tư, backend của ứng dụng thường là nơi kiểm tra phiên đăng nhập và xin token nhúng từ nền tảng BI. Secret của nền tảng không được đặt trong JavaScript hoặc gửi trực tiếp đến trình duyệt.

### 5.1. Luồng tổng quát

~~~text
Người dùng
   |
   v
Ứng dụng / Portal
   |
   | 1. Đăng nhập qua IdP (OIDC/SAML)
   v
Identity Provider
   |
   | 2. Danh tính, nhóm và claims
   v
Backend của ứng dụng
   |
   | 3. Kiểm tra user, tenant, role, report và data scope
   | 4. Dùng server credential gọi dịch vụ BI
   v
Nền tảng BI / Embed service
   |
   | 5. Trả embed URL hoặc token ngắn hạn
   v
Backend
   |
   | 6. Trả cấu hình nhúng giới hạn cho phiên người dùng
   v
Trình duyệt / iframe / SDK
   |
   | 7. Tải báo cáo bằng token phù hợp
   v
Báo cáo + dữ liệu được phân quyền
~~~

Backend phải xác minh người dùng hiện tại trước khi cấp token. Không nhận tenant_id hoặc role từ trình duyệt rồi tin ngay; phải lấy từ session/claims đã xác thực và đối chiếu với dữ liệu quản trị của ứng dụng.

### 5.2. Vai trò của từng thành phần

- **IdP:** xác thực danh tính và phát hành assertion/token theo cấu hình.
- **Ứng dụng:** quản lý session, ánh xạ người dùng vào tenant và role.
- **Backend:** kiểm tra quyền, tạo token/URL nhúng, ghi audit.
- **Nền tảng BI:** xác thực embed, áp dụng quyền report/model và truy vấn dữ liệu.
- **Nguồn dữ liệu:** thực thi quyền đọc hoặc RLS ở tầng được thiết kế.

Nếu nền tảng hỗ trợ RLS ở model hoặc warehouse, hãy giữ quy tắc quan trọng ở tầng đó. Không chỉ dựa vào filter truyền từ giao diện.

### 5.3. Không để secret ở trình duyệt

Không đưa các thông tin sau vào JavaScript, HTML, URL công khai hoặc file cấu hình client:

- Client secret.
- Embed signing secret.
- Service principal password hoặc private key.
- Refresh token có quyền rộng.
- Credential truy cập warehouse.
- Token quản trị hoặc token không giới hạn report.

Backend dùng secret manager/kho credential được kiểm soát, tạo token ngắn hạn với scope tối thiểu rồi trả token nhúng cần thiết cho phiên hiện tại.

## 6. Thiết kế quyền theo tenant và vai trò

Trong ứng dụng B2B nhiều khách hàng, một tenant không được xem dữ liệu tenant khác. Điều này cần được kiểm tra ở ứng dụng, token, mô hình BI và nguồn dữ liệu.

### 6.1. Ví dụ ma trận quyền

Giả sử portal có hai khách hàng: Tenant A và Tenant B.

| Vai trò | Phạm vi | Quyền |
|---|---|---|
| Platform Admin | Theo nhiệm vụ quản trị được phê duyệt | Quản lý tenant/cấu hình; truy cập dữ liệu nghiệp vụ chỉ khi được cấp riêng |
| Tenant Admin | Một tenant | Xem báo cáo tenant, quản lý người dùng trong tenant |
| Store Manager | Một hoặc vài Store trong tenant | Xem Sales, Orders, Product của Store được giao |
| Analyst | Phạm vi được duyệt | Phân tích, drill và export theo policy |
| Read-only User | Phạm vi được giao | Chỉ xem, không chỉnh sửa hoặc chia sẻ |

Ví dụ:

- U01 thuộc Tenant A, role Store Manager, được xem Store A1 và A2.
- U02 thuộc Tenant A, role Analyst, được xem toàn bộ Store của Tenant A.
- U03 thuộc Tenant B, role Tenant Admin, chỉ xem dữ liệu Tenant B.

### 6.2. Quy tắc kiểm soát

Mỗi request cần xác định user ID đã xác thực, tenant ID được backend xác nhận, role hiện hành, report/model được phép truy cập, phạm vi dữ liệu và các hành động được phép.

Tenant ID do client gửi có thể dùng làm gợi ý điều hướng, nhưng backend phải đối chiếu với danh tính và quyền thực tế. Không dùng tham số URL để quyết định phạm vi dữ liệu.

### 6.3. Tránh nhầm tenant khi cấp token

Không tái sử dụng token của User A cho User B. Không cache embed token theo report đơn thuần nếu token gắn với danh tính, tenant hoặc RLS khác nhau.

Nếu cache cấu hình nhúng, cache key cần phân biệt user/tenant, report, role, data scope và thời hạn. Khi quyền thay đổi, cần cơ chế hết hạn hoặc thu hồi phiên/token phù hợp với nền tảng.

## 7. Row-Level Security và user attributes

RLS giới hạn các dòng dữ liệu mà người dùng có thể xem. Ví dụ Store Manager chỉ thấy dòng có Store ID thuộc danh sách được giao.

### 7.1. Ví dụ bảng quyền

| user_id | tenant_id | allowed_store |
|---|---|---|
| U01 | TA | A1 |
| U01 | TA | A2 |
| U02 | TA | ALL |
| U03 | TB | B1 |

Điều kiện logic minh họa:

~~~sql
SELECT s.*
FROM mart.sales AS s
JOIN security.user_store_access AS a
  ON a.tenant_id = s.tenant_id
 AND a.allowed_store = s.store_id
WHERE a.user_id = :authenticated_user_id;
~~~

Ví dụ trên áp dụng cho trường hợp mỗi dòng quyền gắn với một Store. Trường hợp ALL cần được xử lý bằng nhánh quyền rõ ràng hoặc bảng scope đã chuẩn hóa; không coi chuỗi ALL là Store ID thực.

### 7.2. RLS ở tầng tin cậy

Có thể áp dụng RLS ở warehouse/database policy, semantic model/BI model, embed token/identity context nếu nền tảng hỗ trợ, hoặc kết hợp nhiều tầng.

Filter ẩn trong dashboard không phải RLS. Người dùng có thể bỏ filter hoặc truy cập đường dẫn khác nếu dữ liệu không được bảo vệ ở tầng server/model.

### 7.3. Mặc định từ chối

- Không có mapping quyền: từ chối truy cập.
- Tenant không khớp: từ chối.
- User bị khóa hoặc hết hiệu lực: từ chối.
- Token thiếu claim bắt buộc: từ chối.
- Danh sách Store rỗng: không trả dữ liệu, không tự chuyển thành ALL.
- Role không được export: backend/nền tảng phải chặn export, không chỉ ẩn nút.

## 8. Chọn cơ chế xác thực cho Power BI

Power BI có hai mô hình nhúng phổ biến: **user owns data** và **app owns data**. Chọn theo đối tượng người xem và mô hình cấp phép.

### 8.1. User owns data

Phù hợp khi người xem là người dùng nội bộ đã có danh tính Microsoft Entra ID và được cấp quyền Power BI phù hợp.

Luồng khái quát:

1. Người dùng đăng nhập ứng dụng bằng Entra ID.
2. Ứng dụng dùng danh tính người dùng để lấy quyền truy cập Power BI theo mô hình đã cấu hình.
3. Báo cáo được nhúng trong ứng dụng.
4. Power BI áp dụng quyền của người dùng trên workspace, report, semantic model và RLS.

Ưu điểm là danh tính người dùng gắn trực tiếp với quyền và audit trong Power BI. Đổi lại, license/capacity và quản trị người dùng phải phù hợp mô hình triển khai.

### 8.2. App owns data

Thường phù hợp với ứng dụng phục vụ khách hàng/đối tác bên ngoài không có tài khoản Power BI riêng.

Luồng khái quát:

1. Người dùng đăng nhập portal.
2. Backend xác minh user và tenant.
3. Backend dùng service principal hoặc danh tính ứng dụng được cấu hình để gọi Power BI REST API.
4. Backend tạo embed token cho report/dataset và effective identity/RLS nếu cần.
5. Backend trả embed token và cấu hình cần thiết cho trình duyệt.
6. Trình duyệt dùng Power BI JavaScript SDK để nhúng báo cáo.

Embed token phải có thời hạn và phạm vi cần thiết. Service principal credential không được gửi tới browser. Mô hình này thường cần capacity phù hợp; license/capacity và tenant settings phải được kiểm tra theo điều kiện hiện hành của tổ chức.

### 8.3. Effective identity và RLS

Nếu nhiều khách hàng dùng chung semantic model, backend phải truyền identity/role phù hợp để RLS giới hạn dữ liệu. Không để client tự chọn effective username hoặc role tùy ý.

Kiểm tra user thuộc tenant nào, dataset có RLS role nào, effective identity lấy từ dữ liệu đã xác thực, token chỉ cấp report/dataset cần thiết và truy vấn thực tế chỉ trả dữ liệu trong tenant.

### 8.4. Chọn mô hình Power BI

| Tình huống | Mô hình thường phù hợp |
|---|---|
| Nhân viên công ty có tài khoản Entra ID/Power BI | User owns data |
| Portal SaaS cho khách hàng bên ngoài | App owns data |
| Báo cáo công khai, không nhạy cảm | Public publishing sau phê duyệt dữ liệu |
| Ứng dụng nội bộ cần tích hợp sâu | User owns data hoặc mô hình tổ chức đã được IT duyệt |

Tên tính năng, tenant settings, license và capacity có thể thay đổi. Xác nhận yêu cầu hiện hành trước khi triển khai.

## 9. Chọn cơ chế nhúng cho Tableau

Tableau hỗ trợ nhúng nội dung qua các phương thức như Embedding API và cơ chế xác thực được cấu hình trên Tableau Server/Cloud.

### 9.1. Người dùng đã đăng nhập Tableau

Nếu người dùng nội bộ có tài khoản Tableau, có thể dùng SSO/đăng nhập được tổ chức cấu hình. Quyền xem workbook, view, project và data source vẫn được kiểm tra theo danh tính đó.

Mô hình này phù hợp khi doanh nghiệp quản lý người dùng trong Tableau và muốn giữ audit theo user.

### 9.2. Connected Apps và JWT

Trong môi trường hỗ trợ Connected Apps/connected app embedding, ứng dụng có thể dùng JWT được ký ở backend để xác thực phiên nhúng theo cấu hình Tableau.

Nguyên tắc:

- Backend ký JWT bằng credential/secret được bảo vệ.
- Token chứa identity và claim cần thiết theo cấu hình.
- Token có thời hạn ngắn và scope tối thiểu.
- Server kiểm tra user, site, role và quyền nội dung.
- Không tạo JWT trong JavaScript bằng secret nhúng trong trang.

Tên claim, scope, cách ký và khả năng hỗ trợ phụ thuộc phiên bản/cấu hình Tableau. Dùng đúng tài liệu của môi trường đang triển khai.

### 9.3. Phân quyền dữ liệu

Quyền xem workbook không tự động đảm bảo mỗi người chỉ thấy đúng dòng dữ liệu. Dùng user filter, data policy/virtual connection hoặc cơ chế RLS tương ứng với phiên bản và kiến trúc Tableau.

Kiểm thử cả đường truy cập trực tiếp vào view, download data và export. Không dựa vào filter hiển thị trên dashboard làm ranh giới bảo mật.

### 9.4. Tableau Public

Tableau Public dành cho nội dung được phép công khai. Không dùng cho báo cáo nội bộ hoặc dữ liệu khách hàng/hợp đồng. Khi nội dung đã công khai, gỡ iframe khỏi portal không đủ để thu hồi dữ liệu đã được công bố.

## 10. Chọn cơ chế nhúng cho Looker

Looker có các mô hình như private embedding và signed embedding, tùy cách triển khai và cấu hình.

### 10.1. Private embedding

Private embed yêu cầu người xem có phiên đăng nhập và quyền phù hợp trong Looker. Có thể phù hợp với nhân viên nội bộ đã dùng Looker hoặc tổ chức có SSO.

Ứng dụng cần bảo đảm session và quyền trong Looker tương ứng với người dùng. Nhúng iframe không bỏ qua bước xác thực.

### 10.2. Signed embedding

Signed embedding cho phép backend tạo URL có chữ ký dựa trên secret của Looker và thuộc tính người dùng/phiên nhúng.

Thông tin cần xác định theo cấu hình gồm:

- External user ID.
- Nội dung được phép nhúng.
- Permission và model access.
- Group hoặc user attributes cần thiết.
- Filter/access filter phục vụ phạm vi dữ liệu.
- Thời hạn và nonce/chống phát lại theo cơ chế nền tảng.

Backend phải tạo chữ ký. Embed secret không được đưa xuống browser. Signed URL cần được bảo vệ khỏi log, analytics hoặc hệ thống ghi lại URL vì URL có thể cấp quyền trong thời hạn hiệu lực.

### 10.3. User attributes và access filters

Looker có thể dùng user attributes, access filters và model permissions để giới hạn dữ liệu theo người dùng. Ví dụ tenant attribute được gắn với điều kiện truy vấn tenant tương ứng.

Không lấy giá trị user attribute từ tham số client chưa xác minh. Backend hoặc cấu hình danh tính tin cậy phải gán giá trị đó.

### 10.4. Kiểm thử

- External user ID khác nhau phải tạo phiên khác nhau.
- Tenant A không thể xem Tenant B.
- User không có model access không thể truy vấn model đó.
- Signed URL hết hạn phải bị từ chối.
- Thay đổi quyền phải có hiệu lực theo chính sách session/token.
- Export và drill phải tuân theo quyền dữ liệu.

## 11. Chọn cơ chế nhúng cho Looker Studio

Looker Studio thường nhúng báo cáo qua iframe. Cần phân biệt quyền xem report với credential dùng để truy vấn data source.

### 11.1. Cấu hình cho phép nhúng

Chủ sở hữu báo cáo cần bật khả năng nhúng và dùng embed URL theo hướng dẫn của giao diện Looker Studio. Quyền truy cập báo cáo vẫn phải được cấu hình phù hợp.

Không phải mọi connector hoặc nguồn dữ liệu đều hỗ trợ cùng cách nhúng và xác thực. Kiểm tra connector, data credentials và chính sách chia sẻ trước khi phát hành.

### 11.2. Owner's credentials và Viewer's credentials

- **Owner's credentials:** truy vấn nguồn bằng credential của chủ sở hữu/credential được cấu hình. Người xem có thể xem dữ liệu qua báo cáo theo quyền chia sẻ report dù họ không có quyền trực tiếp tương ứng trên nguồn.
- **Viewer's credentials:** người xem cần có quyền truy cập nguồn bằng danh tính của chính họ.
- **Service account/credential dùng chung:** chỉ dùng nếu connector và cấu hình hỗ trợ; quyền phải ở mức tối thiểu.

Owner's credentials không tự động tạo RLS riêng cho từng người xem. Nếu báo cáo phục vụ nhiều khách hàng hoặc chứa dữ liệu nhạy cảm, phải thiết kế kiểm soát ở nguồn hoặc dùng mô hình riêng phù hợp; không dựa vào filter ẩn.

### 11.3. Khi nào nên dùng?

| Tình huống | Cân nhắc |
|---|---|
| Báo cáo nội bộ, nguồn cho phép viewer truy cập | Viewer's credentials hoặc SSO/connector phù hợp |
| Báo cáo nội bộ dùng nguồn do owner quản lý | Owner's credentials nếu quyền report và dữ liệu đã được duyệt |
| Báo cáo nhiều tenant | Chỉ triển khai sau khi có cơ chế tách dữ liệu được kiểm chứng |
| Báo cáo công khai | Chỉ dùng khi toàn bộ nội dung đã được duyệt công khai |

### 11.4. URL parameter và filter

Tham số URL hoặc filter control giúp mở báo cáo ở trạng thái nhất định, nhưng không phải cơ chế bảo mật. Người dùng có thể sửa tham số. Quyền dữ liệu phải được thực thi ở nguồn hoặc tầng BI tin cậy.

## 12. Ma trận lựa chọn cơ chế xác thực

| Mô hình | Đối tượng phù hợp | Danh tính | Kiểm soát dữ liệu |
|---|---|---|---|
| SSO user-based | Nhân viên nội bộ | User đăng nhập qua IdP | Quyền user/group và RLS |
| App owns data | Khách hàng/đối tác bên ngoài | Backend xác thực portal | Embed token + effective identity/RLS |
| Signed embed | Portal cần nhúng theo danh tính ngoài | Backend ký URL/token | User attributes, model permissions, access filters |
| Viewer credentials | Người xem có quyền nguồn | Danh tính người xem | Quyền tại data source |
| Owner credentials | Báo cáo dùng credential owner | Credential chủ sở hữu | Quyền chia sẻ report và kiểm soát nguồn |
| Public embed | Công chúng | Không yêu cầu danh tính riêng | Chỉ dữ liệu đã duyệt công khai |

Không có một cơ chế phù hợp cho mọi nền tảng. Chọn theo danh tính người xem, độ nhạy cảm dữ liệu, yêu cầu audit, RLS, license/capacity và khả năng connector.

## 13. Bảo vệ token, session và iframe

### 13.1. Token ngắn hạn và phạm vi tối thiểu

- Dùng thời hạn token ngắn nhất đáp ứng trải nghiệm.
- Chỉ cấp quyền cho report, dataset, model hoặc thao tác cần thiết.
- Không cấp quyền admin cho phiên nhúng thông thường.
- Không tái sử dụng token giữa user/tenant nếu quyền khác nhau.
- Không ghi token đầy đủ vào log, analytics hoặc URL theo dõi.
- Có quy trình cấp mới và xử lý hết hạn.

### 13.2. Session và logout

Khi người dùng logout khỏi ứng dụng, cần xác định hành vi với phiên nhúng:

- Xóa session ứng dụng.
- Hủy hoặc để token nhúng hết hạn theo cơ chế nền tảng.
- Gỡ nội dung nhúng hoặc reload để tránh màn hình cũ còn hiển thị.
- Không cho phép nút Back mở lại dữ liệu nhạy cảm nếu session hết hiệu lực.
- Kiểm tra nhiều tab và nhiều tài khoản trên cùng trình duyệt.

Logout ứng dụng không phải lúc nào cũng tự động kết thúc session của IdP hoặc BI. Cần kiểm thử theo kiến trúc SSO và chính sách phiên.

### 13.3. Iframe và chính sách trình duyệt

- Chỉ dùng HTTPS.
- Cấu hình domain được phép nhúng theo khả năng nền tảng.
- Thiết lập Content Security Policy (CSP) phù hợp, đặc biệt frame-src ở ứng dụng chủ.
- Không vô hiệu hóa X-Frame-Options hoặc CSP bảo vệ toàn cục chỉ để iframe chạy.
- Kiểm tra SameSite cookie và hạn chế third-party cookies của trình duyệt.
- Tránh truyền PII hoặc secret trong query string.
- Kiểm soát postMessage nếu ứng dụng trao đổi sự kiện với iframe; xác minh origin và schema message.

Chính sách frame ở ứng dụng chủ và nền tảng BI là hai phía khác nhau. Cấu hình một phía không tự vượt qua chính sách của phía còn lại.

## 14. Quy trình triển khai nhúng báo cáo

1. **Xác định use case:** nội bộ, B2B, đối tác hay công khai.
2. **Phân loại dữ liệu:** công khai, nội bộ, mật, dữ liệu cá nhân hoặc hợp đồng.
3. **Chọn IdP và SSO:** xác định danh tính và cách ánh xạ user.
4. **Thiết kế role/tenant:** report, model, row scope và quyền export.
5. **Chọn mô hình embed:** user-based, app-based, signed, viewer credentials hoặc public.
6. **Thiết kế backend:** kiểm tra session, tạo token, ghi audit và xử lý token hết hạn.
7. **Cấu hình nền tảng BI:** quyền report, model, RLS, embed settings và capacity/license.
8. **Nhúng bằng iframe/SDK:** dùng URL/token được cấp qua backend.
9. **Kiểm thử bảo mật:** user đúng/sai, tenant chéo, token hết hạn, export và logout.
10. **Kiểm thử vận hành:** refresh, lỗi nguồn, thời gian tải và audit log.
11. **Phát hành theo nhóm nhỏ:** pilot với người dùng và tenant được chọn.
12. **Theo dõi và thu hồi:** theo dõi access, thay đổi role và chấm dứt quyền khi hợp đồng kết thúc.

## 15. Ví dụ thực hành: portal báo cáo cho hai khách hàng

Một doanh nghiệp cung cấp portal cho hai khách hàng TA và TB. Mỗi khách hàng có nhiều cửa hàng. Báo cáo Sales được nhúng trong trang quản trị.

### 15.1. Người dùng và quyền

| User | Tenant | Role | Store được xem |
|---|---|---|---|
| U01 | TA | Store Manager | A1, A2 |
| U02 | TA | Tenant Analyst | Tất cả Store của TA |
| U03 | TB | Tenant Admin | Tất cả Store của TB |

Dữ liệu:

| Tenant | Store | Sales |
|---|---|---:|
| TA | A1 | 100 |
| TA | A2 | 150 |
| TA | A3 | 80 |
| TB | B1 | 200 |
| TB | B2 | 120 |

Tổng TA = 330. Tổng TB = 320. Tổng toàn hệ thống = 650.

### 15.2. Luồng cấp quyền

1. U01 đăng nhập portal qua IdP.
2. Backend xác minh U01 thuộc TA và role Store Manager.
3. Backend tra quyền hiện hành, lấy allowed_store = [A1, A2].
4. Backend gọi nền tảng BI bằng credential server-side.
5. Backend tạo embed session/token với identity và phạm vi đã kiểm tra.
6. Người dùng mở báo cáo và chỉ thấy A1, A2.
7. Backend ghi audit gồm user, tenant, report, thời điểm và kết quả cấp token; không ghi token bí mật.

### 15.3. Expected result

| Người dùng | Sales được thấy | Kết quả |
|---|---:|---|
| U01 | 250 | 100 + 150; không thấy A3 hoặc TB |
| U02 | 330 | Chỉ tổng TA |
| U03 | 320 | Chỉ tổng TB |
| Người chưa đăng nhập | Không truy cập | Từ chối |
| U01 sửa URL tenant thành TB | Không truy cập TB | Backend/RLS từ chối |

Nếu U01 tự sửa filter trên giao diện hoặc tham số URL, dữ liệu vẫn phải bị giới hạn ở A1 và A2. Nếu chỉ filter ở client, bài kiểm thử này sẽ thất bại.

### 15.4. Chọn mô hình

Nếu portal phục vụ khách hàng ngoài không có tài khoản BI, cân nhắc app-based hoặc signed embed mà nền tảng hỗ trợ. Backend xác thực portal và cấp token riêng cho user/tenant. Không dùng public embed và không chia sẻ một tài khoản BI chung cho tất cả khách hàng.

## 16. Kiểm thử bảo mật và nghiệm thu

Kiểm thử phải bao gồm đường truy cập trực tiếp, không chỉ thao tác qua giao diện portal.

### 16.1. Các nhóm test

- **Identity:** người dùng đã đăng nhập, chưa đăng nhập, bị khóa, token hết hạn.
- **Tenant isolation:** user TA không thể truy cập dữ liệu TB.
- **Role:** Store Manager không có quyền Tenant Admin.
- **Data scope:** danh sách Store được áp dụng ở chart, drill và export.
- **Token:** đúng audience/resource, scope và thời hạn.
- **Secret:** không xuất hiện trong source client, browser storage hoặc log.
- **Session:** logout, đổi tài khoản, nhiều tab và session timeout.
- **Embed:** domain allowlist, CSP, HTTPS và postMessage origin.
- **Export/share:** download, export, schedule và share tuân theo quyền.
- **Audit:** ghi nhận ai truy cập report nào và khi nào.

### 16.2. Bộ kiểm thử nghiệm thu

| Mã | Tình huống | Kết quả mong đợi |
|---|---|---|
| **AC-01** | User nội bộ đăng nhập qua SSO | Xác thực đúng danh tính |
| **AC-02** | User chưa đăng nhập mở private embed | Bị từ chối hoặc yêu cầu đăng nhập |
| **AC-03** | User bị khóa đăng nhập | Không cấp phiên nhúng mới |
| **AC-04** | User TA mở báo cáo TA | Truy cập đúng quyền |
| **AC-05** | User TA sửa tenant thành TB | Không xem được dữ liệu TB |
| **AC-06** | Store Manager mở Store ngoài phạm vi | Không trả dữ liệu |
| **AC-07** | Tenant Analyst mở báo cáo tenant | Xem đúng phạm vi tenant |
| **AC-08** | Token hết hạn | Không tiếp tục dùng phiên đã hết hạn |
| **AC-09** | Token sai audience/resource | Nền tảng từ chối |
| **AC-10** | Token có scope vượt quyền | Không được phát hành |
| **AC-11** | Client sửa tenant_id trong request | Backend kiểm tra và từ chối |
| **AC-12** | Client sửa filter URL | RLS vẫn bảo vệ dữ liệu |
| **AC-13** | User mở drill | Chi tiết giữ đúng data scope |
| **AC-14** | User export dữ liệu | Chỉ export phạm vi được cấp |
| **AC-15** | User không có quyền share | Không chia sẻ được report |
| **AC-16** | Backend credential bị thiếu/hết hạn | Không cấp token; ghi lỗi an toàn |
| **AC-17** | Kiểm tra source JavaScript | Không có client secret/embed secret |
| **AC-18** | Kiểm tra browser log | Không lộ token hoặc credential nhạy cảm |
| **AC-19** | Logout khỏi portal | Phiên nhúng được xử lý theo chính sách |
| **AC-20** | Đăng nhập tài khoản khác cùng trình duyệt | Không dùng nhầm session/token cũ |
| **AC-21** | Nhúng từ domain không được phép | Bị chặn theo cấu hình |
| **AC-22** | CSP/frame policy không hợp lệ | Báo lỗi; không tắt bảo vệ toàn cục |
| **AC-23** | postMessage từ origin lạ | Bị bỏ qua hoặc từ chối |
| **AC-24** | Owner credentials trên Looker Studio | Đánh giá nguy cơ lộ dữ liệu qua quyền report |
| **AC-25** | Viewer credentials | Người xem cần quyền nguồn tương ứng |
| **AC-26** | Power BI app owns data | Token tạo ở backend và effective identity đúng |
| **AC-27** | Tableau signed/connected app | JWT ký server-side và quyền đúng |
| **AC-28** | Looker signed embed | External user, model và access filter đúng |
| **AC-29** | Quyền user bị thu hồi | Phiên/token mới không còn quyền cũ |
| **AC-30** | Audit log | Có user, tenant, report, thời điểm và kết quả |

Mỗi test lưu user/role, tenant, report, token metadata không nhạy cảm, thao tác, expected result, actual result, bằng chứng và PASS/FAIL. Không lưu token nguyên vẹn trong hồ sơ kiểm thử.

## 17. Lỗi thường gặp và cách khắc phục

| Hiện tượng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Iframe trắng hoặc bị chặn | Chưa bật embed hoặc CSP/frame policy không khớp | Kiểm tra cài đặt hai phía |
| Đăng nhập portal nhưng BI yêu cầu đăng nhập lại | SSO chưa cấu hình hoặc cookie bị chặn | Kiểm tra flow SSO và browser cookie policy |
| Token embed bị từ chối | Hết hạn, sai audience, scope hoặc chữ ký | Kiểm tra backend issuance và cấu hình BI |
| Mọi khách hàng thấy cùng dữ liệu | Dùng tài khoản chung hoặc thiếu RLS | Ánh xạ identity/tenant và thực thi RLS |
| Sửa URL xem được tenant khác | Tin tham số client hoặc filter giao diện | Xác thực tenant ở backend và data layer |
| Owner credentials làm lộ dữ liệu | Credential owner rộng, report chia sẻ quá mức | Thu hẹp nguồn, tách dataset hoặc đổi mô hình |
| User mở report nhưng không thấy dữ liệu | Thiếu quyền model/source hoặc RLS loại hết dòng | Kiểm tra quyền từng tầng và user attributes |
| Export vượt phạm vi | Export không kế thừa đúng RLS/permission | Kiểm thử export và cấu hình server-side |
| Logout nhưng iframe vẫn hiển thị | Token/session còn hiệu lực hoặc nội dung đã tải | Xóa/reload iframe và áp dụng chính sách token |
| Token xuất hiện trong log | Ghi URL/request đầy đủ | Redact token và giới hạn quyền log |
| JWT ký ở browser | Secret đặt trong client | Chuyển việc ký token về backend |
| Quyền cũ còn hiệu lực sau khi đổi role | Token/session/cache quyền chưa hết hạn | Đặt TTL, thu hồi và làm mới quyền |
| RLS sai dù mở report được | Chỉ kiểm tra quyền mở report | Kiểm tra row scope bằng nhiều user/tenant |
| Public embed bị dùng cho dữ liệu nội bộ | Nhầm public link với private embed | Gỡ công khai, đánh giá dữ liệu đã lộ và chuyển private |

## 18. Checklist trước khi phát hành và ghi nhớ

### 18.1. Checklist

| Hạng mục | Điều kiện đạt |
|---|---|
| **Audience** | Xác định nội bộ, B2B, đối tác hay công chúng |
| **Data classification** | Phân loại mức nhạy cảm và quyền công bố |
| **Identity provider** | SSO/IdP được cấu hình và kiểm tra |
| **Authentication** | Danh tính người dùng được xác minh |
| **Authorization** | Quyền report, model, action và data scope rõ |
| **Tenant isolation** | Không thể truy cập chéo tenant |
| **RLS** | Thực thi ở tầng tin cậy, không dựa filter ẩn |
| **Embed model** | Chọn user-based, app-based, signed hoặc viewer/owner credentials |
| **Token** | Ngắn hạn, scope tối thiểu, audience đúng |
| **Secrets** | Chỉ lưu ở backend/secret manager |
| **Session/logout** | Có chính sách hết hạn, logout và đổi tài khoản |
| **Iframe/CSP** | HTTPS, domain và frame policy đúng |
| **Export/share** | Tuân thủ quyền dữ liệu |
| **Licensing/capacity** | Phù hợp mô hình và điều khoản nền tảng |
| **Audit** | Có log truy cập, cấp token và thay đổi quyền |
| **Acceptance tests** | Identity, tenant, RLS, token và export đạt PASS |

### 18.2. Ghi nhớ

Nhúng báo cáo không loại bỏ yêu cầu xác thực và phân quyền. Authentication xác định ai đang truy cập; authorization quyết định họ được mở report, dùng tính năng nào và xem dòng dữ liệu nào. SSO giúp dùng danh tính thống nhất, còn RLS hoặc user attributes bảo vệ phạm vi dữ liệu.

Với người dùng nội bộ, mô hình SSO user-based thường thuận tiện. Với portal khách hàng/đối tác, có thể cần app-based hoặc signed embed, trong đó backend xác thực người dùng và cấp token ngắn hạn theo tenant/role. Power BI, Tableau, Looker và Looker Studio có mô hình nhúng và yêu cầu cấp phép khác nhau; phải chọn theo đối tượng, connector, năng lực nền tảng và yêu cầu bảo mật.

Không đặt secret trong trình duyệt, không tin tenant/filter do client tự gửi và không dùng public embed cho dữ liệu riêng tư. Kiểm thử report, drill, export, logout, token expiry và truy cập chéo tenant trước khi phát hành.

**Chỉ phát hành báo cáo nhúng khi danh tính, quyền report, phạm vi dữ liệu, vòng đời token và audit đều được kiểm chứng trong ứng dụng thực tế.**