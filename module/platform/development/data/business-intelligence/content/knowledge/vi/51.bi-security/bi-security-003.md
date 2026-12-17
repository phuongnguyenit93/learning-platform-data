# Áp dụng bảo mật theo hàng, cột và đối tượng dữ liệu

Trong **Business Intelligence (BI)**, một dashboard có thể chứa dữ liệu doanh thu toàn công ty, giá vốn, thông tin khách hàng và kết quả của từng khu vực. Người quản lý North cần xem dữ liệu North; bộ phận tài chính cần xem giá vốn; nhân viên bán hàng có thể chỉ được xem tổng doanh thu và đơn hàng được giao phụ trách. Nếu chỉ dùng bộ lọc trên giao diện để ẩn dữ liệu, người dùng vẫn có thể mở truy vấn, export hoặc truy cập nguồn khác để xem phần dữ liệu không thuộc quyền của mình.

Bảo mật BI cần được áp dụng ở nhiều lớp:

- **Bảo mật theo hàng (Row-Level Security – RLS):** giới hạn những bản ghi mà người dùng được phép xem.
- **Bảo mật theo cột/trường (Column-Level Security – CLS/Field-Level Security):** giới hạn những trường hoặc thuộc tính dữ liệu người dùng được phép truy cập.
- **Bảo mật theo đối tượng (Object-Level Security – OLS):** kiểm soát quyền mở hoặc sử dụng workspace, project, model, dataset, data source, report, dashboard và nội dung liên quan.

Bài học thuộc chương **Bảo mật** của module **BUSINESS_INTELLIGENCE**. Trọng tâm là áp dụng bảo mật theo hàng, cột và đối tượng dữ liệu; thiết kế quyền theo vai trò và danh tính; kiểm tra đường truy cập qua dashboard, export và semantic model; đồng thời quản lý thay đổi quyền có kiểm soát.

Sau bài học, bạn có thể:

- Phân biệt RLS, bảo mật theo cột/trường và OLS.
- Thiết kế ma trận quyền theo vai trò và nguyên tắc quyền tối thiểu.
- Xây dựng quy tắc RLS động dựa trên danh tính và bảng phân quyền.
- Bảo vệ trường nhạy cảm bằng chính sách ở tầng dữ liệu hoặc semantic model.
- Phân biệt ẩn trường trên giao diện với kiểm soát truy cập thực sự.
- Cấu hình quyền đối tượng cho nội dung BI và nguồn dữ liệu.
- Nhận diện khác biệt triển khai giữa Power BI, Tableau, Looker và Looker Studio.
- Kiểm thử quyền truy cập trực tiếp, export, drill-down và trường hợp người dùng có nhiều vai trò.

## 1. Ba lớp bảo mật cần phối hợp

| Lớp bảo mật | Đối tượng được kiểm soát | Ví dụ |
|---|---|---|
| **RLS** | Hàng/bản ghi | Trưởng khu vực North chỉ xem giao dịch có Region = North. |
| **CLS/Field Security** | Cột/trường/thuộc tính | Nhân viên bán hàng không xem giá vốn, biên lợi nhuận hoặc email cá nhân. |
| **OLS** | Đối tượng BI và tài nguyên | Nhóm Sales được mở Sales Dashboard nhưng không được mở Finance Model. |

Ba lớp bổ sung cho nhau. Người dùng có thể có quyền mở dashboard nhưng chỉ xem một số hàng; có thể xem hàng doanh thu nhưng không được truy cập cột giá vốn; hoặc không có quyền mở hẳn một model tài chính.

### 1.1. Bảo mật theo hàng (RLS)

RLS giới hạn tập bản ghi theo danh tính, vai trò hoặc thuộc tính của người dùng. Ví dụ:

- Trưởng North xem các đơn hàng thuộc North.
- Trưởng South xem các đơn hàng thuộc South.
- Giám đốc kinh doanh xem tất cả khu vực.
- Nhân viên bán hàng chỉ xem các khách hàng được giao.

RLS phải được thực thi ở tầng có thẩm quyền: database, semantic model hoặc nền tảng BI có cơ chế bảo mật phù hợp. Bộ lọc tương tác trên dashboard không thay thế RLS.

### 1.2. Bảo mật theo cột/trường

Một số trường cần giới hạn riêng:

- Giá vốn và lợi nhuận gộp.
- Lương, thưởng và hoa hồng cá nhân.
- Email, số điện thoại hoặc thông tin định danh khách hàng.
- Giá mua, điều khoản hợp đồng hoặc chiết khấu đặc biệt.

Người dùng có thể được xem doanh thu theo sản phẩm nhưng không được xem giá vốn hoặc lợi nhuận. Không nên đưa trường nhạy cảm vào nguồn dữ liệu chia sẻ rộng rồi chỉ ẩn tên trường trên biểu đồ.

### 1.3. Bảo mật theo đối tượng (OLS)

OLS kiểm soát quyền truy cập tới các tài nguyên như:

- Workspace hoặc project.
- Semantic model, dataset hoặc data source.
- Explore/model set.
- Workbook, report, dashboard, Look hoặc view.
- Thư mục, nội dung đã lập lịch và chức năng export.

Một người có quyền xem dashboard chưa chắc có quyền sửa model hoặc tải dữ liệu chi tiết. Cần phân biệt quyền xem, khám phá, chỉnh sửa, chia sẻ, tải xuống và quản trị.

## 2. Nguyên tắc thiết kế quyền

Trước khi cấu hình trên công cụ, hãy xác định chính sách bảo mật ở cấp nghiệp vụ.

### 2.1. Quyền tối thiểu (Least Privilege)

Chỉ cấp quyền đủ để người dùng thực hiện công việc:

- Người xem báo cáo chỉ cần quyền đọc.
- Người tạo báo cáo cần quyền xây dựng nội dung trong phạm vi được duyệt.
- Người quản trị quyền cần được phân công riêng.
- Không cấp quyền quản trị workspace/project chỉ để người dùng có thể mở dashboard.

### 2.2. Mặc định từ chối (Default Deny)

Khi không xác định được danh tính, khu vực hoặc quyền hợp lệ, hệ thống nên từ chối truy cập dữ liệu bị bảo vệ. Không mặc định người dùng không có dòng trong bảng phân quyền là được xem toàn bộ dữ liệu.

### 2.3. Tách vai trò và phạm vi dữ liệu

Vai trò mô tả **người dùng được làm gì**; thuộc tính dữ liệu mô tả **người dùng được xem phần nào**.

Ví dụ:

- Role: `SalesViewer` cho phép đọc báo cáo bán hàng.
- Region entitlement: `North` giới hạn các hàng được xem.
- Field entitlement: `FinanceFields = false` không cho xem giá vốn.

Không nên tạo hàng trăm role chỉ để mã hóa từng khu vực nếu có thể dùng RLS động từ bảng phân quyền được quản lý.

### 2.4. Dùng danh tính đáng tin cậy

Ưu tiên danh tính đã được xác thực bởi nền tảng/IdP, chẳng hạn UPN hoặc email công việc chuẩn hóa. Không dùng một tham số URL do người dùng tự sửa làm căn cứ cấp quyền.

Nếu danh tính không khớp với bảng phân quyền:

- Không trả về dữ liệu được bảo vệ.
- Ghi nhận trường hợp thiếu entitlement.
- Chuyển yêu cầu cấp quyền qua chủ sở hữu dữ liệu.

### 2.5. Tách môi trường và tài khoản dịch vụ

Tài khoản dùng để nạp dữ liệu hoặc refresh semantic model không nên tự động được cấp quyền cho mọi người dùng cuối. Credential của nguồn và danh tính người xem có mục đích khác nhau; phải cấu hình rõ chế độ thực thi quyền khi truy vấn.

## 3. Tình huống thực hành: bảo vệ dữ liệu bán hàng

Toàn bộ tên, email và số liệu dưới đây là **giả định để học**. Đơn vị doanh thu là triệu VND.

Doanh nghiệp có bảng `Sales`:

| Order ID | Region | Sales Rep | Net Sales | Cost | Customer Email |
|---|---|---|---:|---:|---|
| O-101 | North | An | 120 | 80 | north-customer@example.test |
| O-102 | North | Bình | 90 | 55 | north-b@example.test |
| O-103 | South | Chi | 150 | 95 | south-c@example.test |
| O-104 | South | Dũng | 70 | 45 | south-d@example.test |
| O-105 | East | Hà | 110 | 72 | east-h@example.test |
| O-106 | East | Lan | 60 | 38 | east-l@example.test |

Bảng phân quyền `UserRegionAccess`:

| User Email | Region | Role |
|---|---|---|
| north.manager@example.test | North | RegionalManager |
| south.manager@example.test | South | RegionalManager |
| east.manager@example.test | East | RegionalManager |
| director@example.test | North | SalesDirector |
| director@example.test | South | SalesDirector |
| director@example.test | East | SalesDirector |

Chính sách trường:

| Trường | Sales Viewer | Regional Manager | Finance |
|---|---|---|---|
| Order ID | Có | Có | Có |
| Region | Có | Có | Có |
| Sales Rep | Có | Có | Có |
| Net Sales | Có | Có | Có |
| Cost | Không | Không | Có |
| Customer Email | Không | Không | Theo nhiệm vụ và quyền riêng tư |

Chính sách đối tượng:

| Đối tượng | Sales Viewer | Regional Manager | Finance |
|---|---|---|---|
| Sales Overview | Xem | Xem | Xem |
| Regional Performance | Không hoặc chỉ vùng được giao | Xem vùng được giao | Xem |
| Finance Margin Report | Không | Không | Xem |
| Semantic Model – Sales | Truy vấn qua báo cáo được cấp | Truy vấn qua báo cáo được cấp | Truy vấn theo quyền tài chính |
| Workspace/Project quản trị | Không | Không | Không mặc định |

Mục tiêu là một người quản lý vùng chỉ xem hàng thuộc vùng được giao, không thấy trường Cost và không mở được báo cáo tài chính.

## 4. Bảo mật theo hàng bằng bảng phân quyền

RLS động dùng một bảng ánh xạ danh tính sang phạm vi dữ liệu được phép. Khi nhân viên chuyển khu vực hoặc được giao thêm phạm vi, chủ sở hữu cập nhật bảng entitlement; không cần sửa thủ công từng biểu đồ.

### 4.1. Quy tắc logic

Với người dùng hiện tại:

1. Lấy danh tính đã xác thực.
2. Tìm các Region được cấp trong `UserRegionAccess`.
3. Chỉ cho phép hàng `Sales` có Region thuộc tập đó.
4. Nếu không có entitlement hợp lệ, không trả về hàng dữ liệu.

Ví dụ:

- `north.manager@example.test` được phép xem O-101 và O-102.
- `south.manager@example.test` được phép xem O-103 và O-104.
- `director@example.test` được phép xem cả sáu đơn.
- Danh tính không có trong bảng phân quyền không được xem đơn nào.

### 4.2. Ví dụ SQL tại tầng warehouse

Với BigQuery, có thể tạo authorized view hoặc áp dụng row access policy phù hợp. Ví dụ minh họa view dùng danh tính phiên truy vấn:

```sql
CREATE OR REPLACE VIEW analytics.sales_for_current_user AS
SELECT
  s.order_id,
  s.region,
  s.sales_rep,
  s.net_sales
FROM analytics.sales AS s
WHERE EXISTS (
  SELECT 1
  FROM security.user_region_access AS a
  WHERE LOWER(a.user_email) = LOWER(SESSION_USER())
    AND a.region = s.region
);
```

Trong ví dụ này, `SESSION_USER()` phải trả về danh tính người xem cuối cùng. Nếu BI kết nối bằng một service account dùng chung, hàm có thể trả về service account thay vì người đang mở dashboard. Khi đó không được giả định view tự nhận biết từng người xem; cần cấu hình cơ chế identity propagation/ủy quyền phù hợp hoặc thực thi RLS ở semantic model.

View chỉ bảo vệ được dữ liệu nếu người dùng không có đường truy cập trực tiếp không được kiểm soát tới bảng gốc. Kiểm tra quyền trên dataset, bảng, view và credential của connector.

### 4.3. Ví dụ DAX cho dynamic RLS trong Power BI

Giả sử model có bảng `Sales` và bảng entitlement `UserRegionAccess`, gồm `UserEmail` và `Region`. Có thể tạo role với bộ lọc trên bảng Sales:

```dax
VAR AllowedRegions =
    CALCULATETABLE(
        VALUES(UserRegionAccess[Region]),
        UserRegionAccess[UserEmail] = USERPRINCIPALNAME()
    )
RETURN
    Sales[Region] IN AllowedRegions
```

Công thức minh họa dùng danh tính người dùng Power BI để tìm danh sách Region được cấp. Nếu danh sách rỗng, không hàng Sales nào khớp.

Trong model thật, cần xác nhận:

- UPN trong `UserRegionAccess` trùng định dạng với `USERPRINCIPALNAME()`.
- Bảng entitlement được bảo vệ để người dùng không thể tự cấp quyền.
- Role được gán cho đúng người/nhóm.
- Các quan hệ và biểu thức DAX được kiểm thử bằng **View as** và tài khoản người dùng thực.

Lưu ý quan trọng của Power BI: RLS được áp dụng cho người dùng có vai trò **Viewer** trong workspace hoặc người tiêu thụ nội dung qua quyền phù hợp. Các vai trò workspace **Admin, Member và Contributor** có quyền chỉnh sửa/quản trị và không bị giới hạn bởi RLS như Viewer. Không đưa người cần RLS vào các vai trò workspace có quyền chỉnh sửa. Khi một người thuộc nhiều role RLS, quyền hàng được kết hợp theo hướng cộng (union); kiểm tra các nhóm role chồng lấn để tránh mở rộng phạm vi ngoài ý muốn.

## 5. Bảo mật theo cột/trường

Bảo mật theo cột quyết định người dùng có được truy cập một trường dữ liệu hay không. Đây là kiểm soát khác với việc ẩn trường khỏi field picker hoặc không đưa trường vào một biểu đồ.

### 5.1. Phân loại trường theo độ nhạy cảm

| Phân loại | Ví dụ | Cách bảo vệ gợi ý |
|---|---|---|
| **Public/Internal** | Tháng, mã khu vực, số đơn tổng hợp | Cho phép theo quyền báo cáo thông thường. |
| **Confidential** | Doanh thu theo khách hàng, giá vốn, chiết khấu | Chỉ cấp cho vai trò nghiệp vụ phù hợp. |
| **Restricted/Personal** | Email, số điện thoại, thông tin cá nhân, lương | Giới hạn chặt, masking hoặc truy cập theo nhiệm vụ. |

Tên phân loại phải theo chính sách dữ liệu của tổ chức. Không mặc định mọi trường khách hàng đều có thể chia sẻ trong báo cáo nội bộ.

### 5.2. Ví dụ view chỉ công bố trường được phép

Nếu nhóm Sales Viewer chỉ cần thông tin bán hàng cơ bản, có thể tạo view riêng:

```sql
CREATE OR REPLACE VIEW analytics.sales_public AS
SELECT
  order_id,
  order_date,
  region,
  sales_rep,
  net_sales
FROM analytics.sales;
```

View này không chứa `cost` hoặc `customer_email`. Cấp quyền đọc view cho nhóm Sales Viewer và không cấp quyền đọc bảng gốc. Nếu người dùng vẫn truy cập được bảng gốc, việc tạo view không đủ để bảo vệ cột nhạy cảm.

### 5.3. Masking khi cần dùng dữ liệu nhưng không cần giá trị đầy đủ

Trong một số tình huống, người dùng cần nhận diện khách hàng ở mức hạn chế nhưng không cần email đầy đủ. Có thể dùng chính sách masking ở database hoặc tầng được quản trị:

```sql
CASE
  WHEN can_view_customer_email THEN customer_email
  ELSE CONCAT('***@', SPLIT(customer_email, '@')[SAFE_OFFSET(1)])
END AS customer_email_display
```

Đây chỉ là ví dụ biểu diễn. Quyền `can_view_customer_email` phải đến từ danh tính/quyền đã xác thực, không phải một trường do người xem tự chỉnh sửa. Masking ở view không thay thế quyền truy cập cột gốc nếu người dùng vẫn đọc được bảng nguồn.

### 5.4. Ẩn trường không phải là bảo mật

Các thao tác sau thường chỉ ảnh hưởng giao diện hoặc trải nghiệm:

- Ẩn field trong danh sách trường.
- Không đặt cột vào biểu đồ.
- Đổi tên trường để người dùng khó nhận ra.
- Tạo filter mặc định để che một số giá trị.

Nếu truy vấn, API, export hoặc nguồn dữ liệu vẫn trả trường đó, dữ liệu chưa được bảo vệ. Hãy dùng quyền cột/trường thực sự ở database hoặc semantic model có hỗ trợ, rồi kiểm tra mọi đường truy cập.

## 6. Bảo mật theo đối tượng và quyền nội dung

OLS kiểm soát người dùng được phép mở, truy vấn, sửa hoặc chia sẻ đối tượng nào.

### 6.1. Ma trận quyền đối tượng

Một ma trận đơn giản có thể dùng các quyền:

| Quyền | Ý nghĩa |
|---|---|
| View | Mở và xem nội dung. |
| Explore/Query | Tương tác, truy vấn dữ liệu trong phạm vi cho phép. |
| Download/Export | Tải dữ liệu hoặc tệp. |
| Edit | Thay đổi báo cáo, workbook hoặc model trong phạm vi được cấp. |
| Share | Chia sẻ nội dung cho người khác. |
| Admin/Manage | Quản lý quyền, kết nối, cấu hình và vòng đời đối tượng. |

Không cấp tất cả quyền chỉ vì người dùng cần mở báo cáo.

### 6.2. Ví dụ tổ chức nội dung

| Đối tượng | Nhóm được xem | Nhóm được sửa |
|---|---|---|
| Sales Dashboard | Sales, Regional Managers, Executives | BI Report Owners |
| Finance Dashboard | Finance, CFO | Finance BI Owners |
| HR Compensation Report | HR được ủy quyền, lãnh đạo được duyệt | HR Data/BI Owners |
| Certified Sales Model | Nhóm BI và người dùng được cấp quyền truy vấn | BI Model Owners |
| Security Entitlement Table | Data Security Administrators | Data Security Administrators |

Bảng entitlement là dữ liệu nhạy cảm: người dùng không được tự sửa dòng phân quyền của mình.

### 6.3. Quyền ở thư mục và quyền kế thừa

Nhiều nền tảng có quyền ở cấp project, workspace, folder hoặc nội dung. Cần kiểm tra:

- Quyền được kế thừa từ thư mục cha hay không.
- Một nội dung có thể được chia sẻ trực tiếp ngoài nhóm hay không.
- Quyền export/download có tách khỏi quyền view không.
- Người dùng có thể tạo bản sao hoặc tải dữ liệu nguồn không.
- Tài khoản service hoặc embed có dùng quyền của người xem hay quyền của chủ sở hữu.

Không cho rằng di chuyển dashboard vào thư mục riêng tự động thu hồi mọi liên kết chia sẻ trước đó. Cần kiểm tra quyền trực tiếp và quyền kế thừa.

## 7. Áp dụng trong các nền tảng BI

Tên chức năng và mức hỗ trợ phụ thuộc phiên bản, license, cấu hình tenant/site và cách kết nối dữ liệu. Cần kiểm tra tài liệu phiên bản đang dùng trước khi triển khai chính thức.

### 7.1. Power BI

- **RLS:** tạo role trong semantic model, dùng bộ lọc tĩnh hoặc động dựa trên `USERPRINCIPALNAME()`.
- **OLS:** có thể bảo vệ bảng/cột trong semantic model dạng tabular bằng metadata bảo mật; việc cấu hình thường cần công cụ/model metadata phù hợp và quy trình triển khai được quản trị.
- **Object permissions:** quản lý quyền workspace, app, report, semantic model và chia sẻ nội dung.
- **Kiểm tra:** dùng View as role, tài khoản thử nghiệm và quyền Viewer; không đưa người cần RLS vào Admin/Member/Contributor.

Ẩn cột trong Model view hoặc report không đồng nghĩa với OLS. Nếu cột nhạy cảm cần được bảo vệ, kiểm tra metadata bảo mật và thử truy vấn trực tiếp qua các giao diện được cấp.

### 7.2. Tableau

- **RLS:** có thể dùng user filters, data source filters, entitlement table hoặc data policies trong virtual connection tùy kiến trúc.
- **Object permissions:** quản lý project, workbook, view, data source và quyền xem/chỉnh sửa/tải dữ liệu.
- **Cột nhạy cảm:** dùng kiểm soát ở database hoặc lớp dữ liệu được quản trị; không coi Hide Field là bảo mật.
- **Kiểm tra:** thử đăng nhập theo từng nhóm, mở view trực tiếp, tải summary/full data và truy vấn qua published data source.

Nếu dùng extract hoặc credential nhúng, xác nhận chính sách hàng được áp dụng trong ngữ cảnh người xem. Không giả định user filter trên một workbook bảo vệ mọi workbook khác dùng cùng nguồn.

### 7.3. Looker

- **RLS:** dùng user attributes và `access_filter` trong Explore để áp dụng điều kiện theo người dùng.
- **Field/Explore access:** dùng access grants và `required_access_grants` ở những đối tượng được hỗ trợ để giới hạn truy cập vào Explore, view hoặc field.
- **Object permissions:** quản lý role, permission set, model set, folder và quyền nội dung.
- **Kiểm tra:** thử user attribute có giá trị, thiếu giá trị và nhiều giá trị; xác nhận field nhạy cảm không truy cập được bằng Explore hoặc query khác.

Ví dụ `access_filter`:

```lookml
explore: sales {
  access_filter: {
    field: sales.region
    user_attribute: allowed_region
  }
}
```

Ví dụ field cần grant:

```lookml
access_grant: can_view_cost {
  user_attribute: can_view_cost
  allowed_values: ["yes"]
}

view: sales {
  dimension: cost {
    type: number
    sql: ${TABLE}.cost ;;
    required_access_grants: [can_view_cost]
  }
}
```

Tên view/field và cú pháp cần phù hợp LookML model thực tế. Không dùng `hidden: yes` thay cho `required_access_grants`; hidden chủ yếu ẩn trường trong giao diện, không phải kiểm soát truy cập dữ liệu.

### 7.4. Looker Studio

Looker Studio có quyền chia sẻ report và data source, cùng các lựa chọn credential ảnh hưởng đến danh tính dùng để truy cập dữ liệu. Tuy nhiên, không nên giả định mọi kết nối và loại tài khoản đều có RLS/CLS tích hợp như một semantic model chuyên dụng.

- **OLS:** quản lý người xem/editor của report và data source; xem xét quyền chia sẻ và quyền sở hữu.
- **RLS:** ưu tiên thực thi tại database/warehouse bằng row access policy hoặc view có identity propagation đáng tin cậy. Chỉ dùng lọc theo email trong báo cáo khi đã xác minh cơ chế nhận dạng và không có đường truy cập vòng qua.
- **CLS:** bảo vệ ở database hoặc tạo nguồn dữ liệu riêng chỉ chứa các trường được phép. Ẩn cột trong chart/report không đủ.
- **Credential:** phân biệt Owner's credentials và Viewer's credentials; xác nhận danh tính nào thực sự được dùng khi truy vấn nguồn.

## 8. Kiểm thử quyền theo ma trận truy cập

Không chỉ kiểm thử người dùng có quyền. Phải kiểm thử cả người dùng không có quyền, quyền chồng lấn và các đường truy cập phụ.

### 8.1. Ma trận test mẫu

| Người dùng thử | RLS mong đợi | Trường Cost | Finance Report |
|---|---|---|---|
| north.manager@example.test | Chỉ North | Không thấy/không truy vấn được | Từ chối |
| south.manager@example.test | Chỉ South | Không thấy/không truy vấn được | Từ chối |
| director@example.test | North, South, East | Theo role được duyệt | Tùy chính sách, ví dụ từ chối |
| finance@example.test | Phạm vi tài chính được duyệt | Được phép | Cho phép |
| unknown.user@example.test | Không có hàng | Từ chối | Từ chối |

Danh tính và quyền trong bảng chỉ là dữ liệu giả định. Tổ chức cần thay bằng nhóm và tài khoản kiểm thử được phê duyệt.

### 8.2. Các đường truy cập phải kiểm tra

- Mở dashboard/report qua link trực tiếp.
- Mở semantic model, Explore hoặc published data source.
- Dùng filter, drill-down, drill-through và cross-filter.
- Export PDF, CSV, Excel hoặc underlying data.
- Dùng Analyze in Excel, API hoặc kết nối trực tiếp nếu được cấp.
- Mở nội dung được chia sẻ qua folder/project khác.
- Truy vấn qua tài khoản embed/service nếu kiến trúc có sử dụng.
- Kiểm tra sau khi người dùng bị gỡ khỏi nhóm hoặc chuyển khu vực.

Một chính sách chỉ được coi là đạt khi mọi đường truy cập trong phạm vi kiểm soát đều tuân thủ cùng quy tắc.

### 8.3. Kiểm tra trường hợp biên

- Danh tính không có trong bảng entitlement.
- Danh tính viết hoa/thường khác nhau.
- Một người được cấp hai khu vực.
- Người dùng thuộc hai nhóm có quyền khác nhau.
- Entitlement bị hết hiệu lực hoặc bị thu hồi.
- Khu vực mới được thêm nhưng chưa có mapping.
- Bảng phân quyền bị rỗng hoặc refresh thất bại.
- Người dùng có quyền sửa nội dung nhưng không có quyền xem dữ liệu nhạy cảm.

Với trường hợp không xác định hoặc lỗi bảng phân quyền, mặc định từ chối phần dữ liệu được bảo vệ và ghi nhận lỗi. Không mở toàn bộ dữ liệu để dashboard tiếp tục hoạt động.

## 9. Vòng đời cấp, đổi và thu hồi quyền

Quyền dữ liệu thay đổi khi nhân viên gia nhập, chuyển nhóm, đổi khu vực, thay nhiệm vụ hoặc rời tổ chức.

Quy trình đề xuất:

1. Người quản lý hoặc chủ sở hữu dữ liệu gửi yêu cầu có lý do và phạm vi.
2. Data Owner/Metric Owner phê duyệt quyền dữ liệu cần thiết.
3. Quản trị viên cấp nhóm/role và entitlement theo nguyên tắc quyền tối thiểu.
4. Người dùng xác nhận có thể truy cập đúng nội dung.
5. Ghi log người yêu cầu, người duyệt, người cấp, thời điểm và phạm vi.
6. Rà soát quyền định kỳ và khi thay đổi vị trí.
7. Thu hồi quyền khi hết nhiệm vụ hoặc tài khoản bị vô hiệu hóa.

### 9.1. Tránh cấp quyền trực tiếp không kiểm soát

Ưu tiên cấp qua nhóm được quản lý thay vì thêm email thủ công vào từng dashboard. Quyền trực tiếp dễ bị bỏ quên khi nhân viên chuyển vai trò.

### 9.2. Tách người tạo nội dung và người xem

Người tạo báo cáo có thể cần quyền truy cập rộng trong môi trường phát triển. Không vì vậy mà cấp quyền tương tự trong môi trường sản xuất. Tách nhóm phát triển, kiểm thử và người tiêu thụ; giới hạn khả năng chia sẻ nội dung ra ngoài tổ chức.

### 9.3. Rà soát định kỳ

Một lần rà soát nên kiểm tra:

- Tài khoản không còn hoạt động.
- Thành viên nhóm có quyền cao.
- Người dùng có nhiều role chồng lấn.
- Entitlement không còn phù hợp với đơn vị hiện tại.
- Dashboard hoặc data source được chia sẻ công khai/ra ngoài.
- Credential và tài khoản dịch vụ không còn sử dụng.

## 10. Lỗi thường gặp và cách xử lý

| Dấu hiệu | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Người dùng đổi filter để xem vùng khác | Chỉ dùng filter giao diện, chưa có RLS. | Thực thi RLS ở nguồn hoặc semantic model. |
| Người xem không thấy hàng nào | UPN/email không khớp entitlement hoặc role chưa gán. | Kiểm tra danh tính chuẩn hóa và bảng quyền; giữ default deny. |
| Người dùng vẫn xem được Cost | Chỉ ẩn cột hoặc không đưa vào chart. | Áp dụng CLS/OLS thực sự hoặc nguồn view không chứa trường nhạy cảm. |
| Viewer mở được Finance Report | Quyền folder/project hoặc share trực tiếp quá rộng. | Kiểm tra quyền kế thừa, chia sẻ trực tiếp và nhóm người dùng. |
| RLS không áp dụng trong Power BI | Người dùng có workspace Admin/Member/Contributor. | Chuyển người tiêu thụ sang quyền Viewer hoặc app phù hợp. |
| Quyền tăng khi thêm nhóm | Người dùng thuộc nhiều RLS role có quyền cộng dồn. | Kiểm tra giao nhóm và thiết kế role/entitlement. |
| Export chứa dữ liệu ngoài phạm vi | Quyền export hoặc nguồn dữ liệu không tuân thủ chính sách. | Kiểm thử export/underlying data và khóa đường truy cập gốc. |
| Tableau view an toàn nhưng data source khác bị lộ | User filter chỉ áp dụng ở một workbook/view. | Áp dụng policy ở nguồn dùng chung và kiểm tra mọi workbook. |
| Looker field chỉ bị hidden | Nhầm hidden với field access control. | Dùng access grant/required_access_grants phù hợp. |
| Looker Studio dùng credential chủ sở hữu | Truy vấn nguồn không mang danh tính viewer như dự kiến. | Kiểm tra credential mode và thực thi quyền tại nguồn. |
| Nhân viên cũ vẫn truy cập được | Quyền không được thu hồi đồng bộ. | Đồng bộ IdP, nhóm, quyền nội dung và kiểm tra offboarding. |

## 11. Bài tập thực hành

Một doanh nghiệp có bảng Sales với các trường Order ID, Region, Sales Rep, Net Sales, Cost và Customer Email. Chính sách giả định:

- Regional Manager chỉ xem hàng thuộc Region được cấp.
- Sales Viewer được xem Order ID, Region, Sales Rep và Net Sales.
- Cost chỉ dành cho Finance.
- Customer Email chỉ dành cho người có nhiệm vụ và được phê duyệt.
- Finance Report chỉ dành cho nhóm Finance.
- Người không có entitlement không được xem hàng dữ liệu.

Bảng UserRegionAccess có các dòng:

| User Email | Region |
|---|---|
| north.manager@example.test | North |
| south.manager@example.test | South |
| director@example.test | North |
| director@example.test | South |
| director@example.test | East |

Tự giải trước khi xem đáp án:

1. Phân loại từng yêu cầu thành RLS, column/field security hoặc OLS.
2. Xác định các đơn mà north.manager@example.test được xem.
3. Xác định các khu vực director@example.test được xem.
4. Nêu hành vi mong đợi cho unknown.user@example.test.
5. Giải thích vì sao ẩn trường Cost khỏi biểu đồ chưa đủ bảo mật.
6. Viết logic SQL hoặc DAX để lọc hàng theo danh tính.
7. Nêu rủi ro khi cấp Power BI workspace Member cho người cần bị giới hạn RLS.
8. Nêu các đường truy cập phụ cần kiểm tra ngoài dashboard.
9. Đề xuất quy trình khi trưởng North chuyển sang South.
10. Chọn cách bảo vệ Customer Email khi người dùng chỉ cần nhận diện một phần.

### Đáp án tự đối chiếu

1. Region theo người dùng là RLS; Cost/Customer Email là column/field security; Finance Report và workspace/model là OLS.
2. North Manager xem O-101 và O-102.
3. Director được xem North, South và East theo ba entitlement đã cấp.
4. Không có entitlement nên không xem được hàng; quyền mở report cũng phải được kiểm tra riêng.
5. Người dùng có thể truy vấn hoặc export trường từ nguồn khác nếu cột không bị bảo vệ ở tầng dữ liệu/semantic model.
6. Lấy danh tính đã xác thực, tra bảng UserRegionAccess rồi chỉ trả hàng có Region thuộc danh sách được cấp. Ví dụ DAX có thể dùng USERPRINCIPALNAME() như mục 4.3.
7. Workspace Member có quyền chỉnh sửa/quản trị và không chịu RLS như Viewer; người dùng có thể truy cập dữ liệu rộng hơn dự kiến.
8. Kiểm tra semantic model/Explore, data source, drill-through, export, API, Analyze in Excel và đường truy cập trực tiếp tới warehouse.
9. Thu hồi entitlement North, cấp South sau phê duyệt, kiểm tra role, thử bằng tài khoản người dùng và lưu audit log.
10. Dùng masking hoặc view chỉ trả dạng đã che, đồng thời bảo đảm người dùng không có quyền đọc cột gốc.

## 12. Checklist trước khi công bố dữ liệu BI

| Hạng mục | Tiêu chí nghiệm thu |
|---|---|
| **Danh tính** | Dùng danh tính xác thực đáng tin cậy; định dạng email/UPN được chuẩn hóa. |
| **RLS** | Quy tắc theo hàng được thực thi ở nguồn hoặc semantic model, không dựa riêng vào filter giao diện. |
| **Entitlement** | Bảng quyền có chủ sở hữu, quy trình phê duyệt, ngày hiệu lực và cơ chế thu hồi. |
| **Default deny** | Người dùng không có quyền hoặc lỗi entitlement không được xem dữ liệu bảo vệ. |
| **Column security** | Trường nhạy cảm được bảo vệ thật sự; hidden field không được coi là security. |
| **Masking** | Giá trị che được tạo từ quyền đã xác thực; không lộ đường truy cập cột gốc. |
| **OLS** | Quyền report, dashboard, model, data source, folder và workspace được rà soát. |
| **Export** | CSV/Excel/PDF, underlying data, API và drill-through tuân thủ cùng chính sách. |
| **Credential** | Xác định rõ quyền của viewer, owner và service account khi truy vấn nguồn. |
| **Role chồng lấn** | Kiểm tra quyền cộng dồn, nhóm kế thừa và quyền quản trị ngoài ý muốn. |
| **Kiểm thử** | Có tài khoản được phép, bị từ chối, nhiều entitlement và entitlement bị thu hồi. |
| **Audit** | Lưu người yêu cầu, người duyệt, người cấp, thời điểm và thay đổi quyền. |
| **Offboarding** | Quyền được thu hồi khi người dùng đổi vai trò hoặc rời tổ chức. |
| **Bàn giao** | Có chủ sở hữu chính sách, lịch rà soát và quy trình xử lý sự cố truy cập. |

**Ghi nhớ:** RLS giới hạn bản ghi; bảo mật theo cột/trường giới hạn thuộc tính; OLS giới hạn nội dung và tài nguyên BI. Hãy thiết kế theo danh tính đáng tin cậy, quyền tối thiểu và mặc định từ chối. Ẩn một trường hoặc đặt filter trên dashboard không đủ để bảo vệ dữ liệu. Kiểm thử cả dashboard, semantic model, nguồn dữ liệu, export và quyền quản trị; lưu dấu vết cấp/đổi/thu hồi quyền để bảo đảm chính sách tiếp tục đúng khi tổ chức thay đổi.
