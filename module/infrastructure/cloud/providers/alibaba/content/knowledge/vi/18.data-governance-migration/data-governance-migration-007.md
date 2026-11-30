# Data Management Service và quản lý quyền thao tác dữ liệu

Một kỹ sư được giao kiểm tra 20 đơn hàng bị lỗi trên **ApsaraDB RDS for MySQL**. Để điều tra, người đó cần **đọc một số trường** trong bảng `orders`, nhưng không cần quyền `UPDATE`, không nên tải toàn bộ dữ liệu khách hàng ra máy cá nhân và chắc chắn không cần root database. Nếu chỉ chia sẻ tên tài khoản cùng mật khẩu DB cho cả nhóm, doanh nghiệp khó trả lời các câu hỏi: *Ai đã đọc dữ liệu? Ai đã xuất file? Ai phê duyệt UPDATE? Quyền có tự hết hạn? Có cột nào chứa thông tin nhạy cảm phải che?*

**Alibaba Cloud Data Management (DMS)** là dịch vụ quản lý tập trung database, hỗ trợ người dùng truy cập, tra cứu, thay đổi schema/dữ liệu, xuất dữ liệu và kiểm toán theo quy trình. Trên cùng một hệ thống DMS, người quản trị có thể **phân quyền theo instance, database, table, row hoặc sensitive column**, gắn **người sở hữu dữ liệu**, phân biệt **Query / Change / Export**, thiết lập **ticket và approval flow**, cấu hình **security rules** để ngăn SQL nguy hiểm và điều tra **operation logs**. Tuy nhiên, phạm vi kiểm soát thay đổi theo **DMS control mode**, **Security Hosting**, **database engine** và các tính năng được bật.

Bài thuộc chương **Quản trị và di chuyển dữ liệu** của module **CLOUD_PROVIDERS_ALIBABA**. Module giúp người học xây dựng/vận hành ứng dụng Alibaba Cloud từ tài khoản, RAM, VPC, ECS, OSS và cơ sở dữ liệu tới container, serverless và tích hợp sự kiện, với yêu cầu an toàn, mở rộng, giám sát và kiểm soát chi phí. Các tình huống sẽ bám sát hệ thống **đơn hàng Spring Boot chạy trên ECS/SAE/ACK, backend RDS/PolarDB**, cùng đội phát triển, DBA, Data Owner, bảo mật, SRE và kiểm toán.

> **Mốc tham chiếu:** tài liệu DMS 5.0 chính thức cập nhật tới **29/11/2026**. Giao diện Compact/Normal, feature names, quota, edition và chính sách tính phí có thể khác theo tenant, region và product release. Các tài khoản, database names, SQL và ticket IDs trong bài đều **minh họa**. Không tự bật Security Hosting, đổi control mode, cấp/revoke quyền, thay security rules, chạy SQL ghi/xóa, xuất dữ liệu nhạy cảm hoặc chỉnh production chỉ để thực hành; các bước này cần quyền quản trị và change approval.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích DMS là gì, khác **RAM**, **native database privileges**, **VPC/whitelist**, **DTS** và **DBS** như thế nào.
2. Phân biệt ba **control modes**: Flexible Management, Stable Change và Security Collaboration.
3. Hiểu **Security Hosting** là một năng lực riêng, cho phép password-free access và quản lý quyền chi tiết; không mặc định đồng nghĩa Security Collaboration.
4. Nêu vai trò **DMS Administrator, Security Administrator, DBA, Regular User, resource owner** và cách ủy quyền đúng phạm vi.
5. Mô tả phạm vi instance/database/table/row/sensitive column, đồng thời phân biệt **Query / Change / Export** và metadata visibility.
6. Thiết kế access request ticket có **lý do, phạm vi, thời hạn, approver, least privilege và expiration**.
7. Giải thích quy trình **SQLConsole, security rules, SQL review, precheck, approval, data change ticket, execution, rollback và audit**.
8. Áp dụng **classification, masking, data export controls, watermark, operation audit, SQL audit** và retention theo mode.
9. Nhận diện rủi ro **RAM permission fallback, shared DB credentials, bypass DMS qua kết nối trực tiếp** và direct SQL result-set export.
10. Xây ma trận phân quyền cho dev/test/prod, on-call, auditor và external vendor.
11. Theo dõi **quyền sắp hết hạn, tickets quá hạn, lượng xuất dữ liệu, high-risk SQL và phí DMS control mode**.
12. Hoàn thành hai bài lab tabletop/Console read-only, không thay đổi production.

## 2. DMS nằm ở đâu trong kiến trúc dữ liệu?

~~~mermaid
flowchart TB
  U["Developer / DBA / Auditor / SRE"] --> ID["Alibaba Cloud account / RAM / SSO"]
  ID --> DMS["Data Management (DMS 5.0)"]
  DMS --> POLICY["DMS roles, permissions, hosting, security rules"]
  POLICY --> TICKET["Access request / SQL review / data change / export ticket"]
  POLICY --> CONSOLE["SQLConsole / secure managed access"]
  TICKET --> APPROVE["Owner / DBA / Security approval"]
  APPROVE --> EXEC["Authorized execution"]
  CONSOLE --> DB["RDS MySQL/PostgreSQL / PolarDB / MongoDB ..."]
  EXEC --> DB
  DB --> AUD["DMS operation audit / logs / data tracking"]
  DMS --> AUD
  APP["ECS / SAE / ACK / FC application"] -->|"Native driver & app identity"| DB
  AUD --> COMPL["Audit evidence, monitoring, incident response"]
~~~

**Một ranh giới quan trọng:** kết nối của ứng dụng Spring Boot bằng JDBC tới RDS **không nhất thiết đi qua DMS**. Chính sách DMS áp dụng cho đường truy cập được DMS/secure proxy kiểm soát; một user vẫn có thể đi qua **direct DB endpoint** bằng credential có quyền nếu network và database cho phép. Muốn cưỡng chế toàn hệ, phải quản lý đồng thời **RAM, DMS, DB native GRANTs, VPC/security groups, TLS, secrets và audit của database**.

### 2.1. Phân biệt DMS, DTS, DBS, DAS và RAM

| Thành phần | Chức năng | Không nên hiểu nhầm |
|---|---|---|
| **DMS (Data Management)** | Database access, permissions, SQLConsole, changes, tickets, audit, sensitive data | Không phải database engine hay hệ replication mặc định |
| **DTS (Data Transmission Service)** | Full/incremental migration, data sync/subscription theo sản phẩm | Không thay DMS trong request/approval/audit quy trình |
| **DBS / RDS Backup** | Backup, restore, disaster recovery theo engine | DMS rollback ticket không thay backup/PITR |
| **DAS** | Database diagnosis, slow SQL và performance/autonomy | Không tự cấp quyền Change trong DMS |
| **RAM** | Cloud identity, roles, API permissions, SSO integration | RAM policy không tự đồng nghĩa native SQL GRANT |
| **RDS/PolarDB** | Engine, SQL transactions, native permissions và durability | DMS cấp Query/Export không thay mọi database-level bảo vệ |
| **VPC/SG/whitelist** | Network reachability | Cho phép TCP không có nghĩa có permission trên dữ liệu |
| **ActionTrail** | Cloud control-plane operation history khi events được hỗ trợ | Không mặc định là log từng SELECT trên database |
| **SLS/CloudMonitor** | Logs/metrics/alerts theo integration | Không tự mang đủ DMS permission audit khi chưa cấu hình |

### 2.2. Đường quản lý tương ứng với trách nhiệm

- **Platform team:** tạo RDS/PolarDB, VPC, KMS, backup và IAM boundaries.
- **DMS administrator:** đăng ký instances, quản lý DMS tenant/users/roles, phối hợp rule sets và control modes.
- **DBA:** giám sát engine health, grants, schema/data changes, backup/restore và một số approval nodes.
- **Data Owner:** xác định ai có thể đọc/ghi/xuất một database hoặc table thuộc nghiệp vụ.
- **Security Officer:** phân loại PII, masking, risk policies, audit và kiểm soát ngoại lệ.
- **Developer:** xin Query trên bảng cần dùng, mở tickets thay đổi khi đủ quyền.
- **Auditor:** đọc bằng chứng, không có lý do mặc định để sở hữu quyền Change/Export.

Một quy trình tốt định danh **cá nhân thực hiện**, **resource liên quan**, **lý do nghiệp vụ**, **thời hạn** và **approver** cho mỗi thao tác đặc quyền.

## 3. Năm lớp cần qua để một thao tác SQL được phép

~~~mermaid
flowchart TD
  A["Người dùng muốn query/change/export"] --> B{"Cloud login / RAM / SSO được phép?"}
  B -->|"Không"| DENY["Deny + audit"]
  B -->|"Có"| C{"DMS user role + resource permission hợp lệ?"}
  C -->|"Không"| REQ["Request/grant ticket"]
  C -->|"Có"| D{"Security rules / approval / sensitive policy OK?"}
  D -->|"Không"| BLOCK["Block or route through approval"]
  D -->|"Có"| E{"Network + database native privileges đủ?"}
  E -->|"Không"| ERR["Connection/permission denied"]
  E -->|"Có"| F["Execute via controlled access path"]
  F --> AUD["Collect DMS + database evidence"]
~~~

Đây là **mô hình defense-in-depth**, không phải thứ tự nội bộ duy nhất của mọi phiên bản DMS. Tài liệu quyền DMS tháng 09/2026 ghi nhận DMS có thể **kiểm tra fine-grained permissions rồi tới RAM permissions** theo cấu hình; tổ chức phải hiểu **RAM permission verification fallback** để không nhầm đây là “deny-by-default” tuyệt đối.

### 3.1. Ví dụ phân tách các lớp

Một developer có RAM policy đăng nhập DMS, nhưng:

- Chưa được thêm làm user trong tenant → không có resource permission DMS.
- Có DMS `Query` trên table `orders` → được query trong SQLConsole theo chính sách.
- Không có `Change` → không được sử dụng nó như quyền UPDATE trực tiếp.
- Có `Change` nhưng security rule yêu cầu ticket → phải được precheck/approved.
- Dữ liệu `customer_phone` được xếp sensitive → cần thêm column permission đúng masking policy.
- Mất VPC whitelist/DB account grant → vẫn có thể gặp connection/permission denied.
- Dùng direct DB account có quyền quá rộng ngoài DMS → có thể **bypass luồng DMS**, phải khóa đường đó bằng network/credential controls.

**Từ chối ở một lớp không phải bằng chứng lớp khác đã an toàn.** Cấu hình mỗi lớp phải được kiểm tra riêng.

## 4. Ba control modes của DMS

Tài liệu DMS **Control modes (28/03/2026)** mô tả ba chế độ cho instance:

| Control mode | Trường hợp | Tính năng governance nổi bật | Billing tổng quan |
|---|---|---|---|
| **Flexible Management** | Cá nhân/dev đơn giản | SQLConsole, data/schema management cơ bản, có hạn mức tính năng | Miễn phí control mode |
| **Stable Change** | Đội cần thay đổi ổn định | Lock-free operations, SQL review, một số audit/operation capabilities | Trả phí theo SKU/time |
| **Security Collaboration** | Nhiều đội, production/compliance | Fine-grained controls, metadata access, customizable security rules/ticket approvals, DevOps workflows | Trả phí theo SKU/time |

**Feature matrix** quan trọng hơn “gói nào cao nhất”: một số tính năng như **row-level metadata access control, custom approval templates và security rules** chỉ hỗ trợ trong Security Collaboration, còn **Security Hosting** có thể được bật ở các mode khác và cấp fine-grained permissions theo điều kiện. Không gộp hai khái niệm thành một.

### 4.1. Sơ đồ khả năng

~~~mermaid
flowchart LR
  F["Flexible Management"] --> S["Stable Change"]
  S --> C["Security Collaboration"]
  F --> FEAT["Basic SQL/data management"]
  S --> SAFE["Stable SQL changes/SQL review"]
  C --> SEC["Custom rules + approvals + metadata/row controls"]
  H["Security Hosting (tính năng riêng)"] --> PW["Password-free logon + resource permissions"]
  PW -. "Không tự bật" .-> SEC
~~~

### 4.2. Tại sao không nâng mode theo cảm tính?

Chuyển sang Stable Change/Security Collaboration có thể phát sinh phí và thay đổi behavior. Trước khi upgrade control mode cần:

1. Xác minh quyền quản trị, budget và instance quota.
2. Đọc feature matrix của đúng mode hiện tại/đích.
3. Thử trên nonproduction nếu đổi behavior connection/security rules.
4. Lập kế hoạch security rules/ticket owners để không bị kẹt approvals.
5. Kiểm tra audit retention và governance requirements.
6. Theo dõi DMS Order Management/Billing sau thay đổi.

## 5. Security Hosting khác Security Collaboration thế nào?

### 5.1. Security Hosting

Theo **Security Hosting FAQ (24/07/2026)**, tính năng này cho phép DMS quản lý truy cập tập trung và **password-free database logon** đối với người dùng đã được DMS cấp đúng quyền, tránh việc mỗi người tự giữ tài khoản/mật khẩu DB. Khi **tắt Hosting**, permission requests trên instance thường chỉ ở mức **Instance-Login**; khi **bật**, DMS có thể quản lý instance/database/table/row/sensitive-column permissions theo điều kiện.

**Security Hosting không có nghĩa DB không cần tài khoản kỹ thuật ở phía DMS.** DMS vẫn phải có database credentials/connection setup đủ quyền được quản trị trong quá trình đăng ký/hosting. “Password-free” nói về **trải nghiệm người dùng cuối truy cập qua DMS**, không phải SQL engine tự bỏ xác thực.

### 5.2. Security Collaboration

Là **control mode**, cung cấp:

- Custom **security rules** (DSL/checkpoints).
- Quy trình phê duyệt tùy chỉnh.
- Schema design and standardized changes.
- SQL review dựa security rules và ngưỡng risk.
- Metadata access control và row-level governance theo feature matrix.
- Operation audit retention dài hơn theo tài liệu so sánh.

### 5.3. Khác biệt điển hình

| Năng lực | Security Hosting (không nhất thiết Collaboration) | Security Collaboration |
|---|---|---|
| Password-free logon | Có | Có |
| Resource-level permissions | Có khi hosting và sản phẩm hỗ trợ | Có |
| Table schema design workflow | Không tự có chỉ nhờ Hosting | Có theo tính năng |
| Custom security rules/DSL | Không chỉ từ Hosting | Có |
| Custom approval process | Không chỉ từ Hosting | Có |
| Metadata access control | Phụ thuộc control mode | Có theo matrix |
| Sensitive column control | Cần **Sensitive Data Protection** riêng | Cần feature/entitlement phù hợp |
| SQL review | Có thể đưa gợi ý tùy mode | Rule-based mandatory fixes có thể enforce |
| Audit retention | Phụ thuộc control mode | Matrix 2026 ghi đến ba năm cho operation logs |

**Không tuyên bố “bật hosting là có 3 năm audit hoặc custom approval”.** Nếu yêu cầu compliance dài hạn, đối chiếu đúng mode/entitlement và record retention.

## 6. DMS tenant, system role và resource role

DMS quản lý users trong một **tenant**; account AliCloud/RAM/SSO là **identity đầu vào**, còn DMS user/role quyết định quyền trong DMS. Tài liệu **Manage Users (07/08/2026)** cho biết cần giữ ít nhất **một administrator đang hoạt động** trong tenant; đừng revoke người cuối cùng.

### 6.1. System roles

| System role | Nhiệm vụ điển hình |
|---|---|
| **Administrator** | Quản lý DMS tenant, users/roles, instance registration và global settings |
| **DBA** | Quản lý instances/databases và hỗ trợ approvals, grants theo ownership |
| **Security Administrator** | Sensitive data policies, audit/security controls theo điều kiện |
| **Regular User** | Xin quyền, SQLConsole và tickets theo permissions đã được duyệt |
| **Schema Read-only** | Đọc metadata theo scope được hỗ trợ, không tự có Query/Change/Export trên data |

**Không coi RAM AdministratorAccess là mô hình DMS least privilege.** Tài liệu DMS users mô tả cơ chế khởi tạo vai trò Admin trong một số lần đăng nhập đầu tiên với RAM user có AdministratorAccess; đây là lý do nên **kiểm toán admin role assignments** và không cấp cloud-wide admin chỉ để truy cập database.

### 6.2. Resource roles

| Resource role | Scope | Khả năng đáng chú ý |
|---|---|---|
| **DBA của instance** | Instance | Quản lý database/table permissions, truy cập data trừ sensitive field được kiểm soát, tham gia approval |
| **Instance Owner** | Một instance | Quản lý quyền instance trong phạm vi ownership |
| **Database Owner** | Một database | Grant/revoke trên database và bảng thuộc database, tham gia owner approval |
| **Table Owner** | Một table | Grant/revoke table permissions và quản trị sở hữu bảng theo điều kiện |

**DBA, instance owner, database owner, table owner** là resource roles được DMS định nghĩa. Theo tài liệu 03/2026, **một instance có một DBA** và **một table có tối đa ba owners** trong mô hình tài nguyên tương ứng. Tránh cài đặt “mọi developer là DBA” để giảm thời gian xin quyền.

### 6.3. Ownership không tự cho xem mọi PII

Một owner có thể được phép query dữ liệu thuộc phạm vi sở hữu, nhưng **sensitive columns/rows được đặt access controls** vẫn cần chính sách/permission thích hợp. Nên phân vai:

- **Resource owner:** business purpose và người được phép đọc bảng.
- **Security owner:** phê duyệt truy cập cleartext PII theo classification.
- **DBA:** rủi ro SQL/locks/schema/durability.
- **Auditor:** kiểm tra evidence, tránh can thiệp dữ liệu.

Đó là **separation of duties**, không phải một vai trò sở hữu toàn bộ dữ liệu.

## 7. Phạm vi phân quyền: instance → database → table → row/column

### 7.1. Các lớp resource scope

~~~mermaid
flowchart TB
  I["DMS Instance: rds-orders-prod"] --> D1["Database: orders"]
  I --> D2["Database: catalog"]
  D1 --> T1["Table: orders"]
  D1 --> T2["Table: payments"]
  T1 --> ROW["Row permissions: tenant/customer subset"]
  T1 --> COL["Sensitive column: phone/email"]
  I --> PERF["Instance performance permissions"]
  T2 --> OBJ["Programmable objects / routines"]
~~~

Tài liệu DMS **Permissions (02/09/2026)** nêu:

| Resource category | Scope và ví dụ |
|---|---|
| **Instance Login** | Login vào instance khi Security Hosting chưa bật |
| **Instance Performance** | Xem chỉ số hiệu năng instance |
| **Instance Data** | Query/Export/Change trong instance trừ sensitive rows/columns có restriction |
| **Database Data** | Các thao tác đối với database `orders` |
| **Table Data** | Chỉ bảng `orders.order_items` thay vì mọi bảng |
| **Row Permission** | Hạn chế rows theo điều kiện và feature hỗ trợ; yêu cầu parent permissions |
| **Sensitive Column** | Kiểm soát Query/Export/Change với các trường như `customer_phone` |
| **Programmable Objects** | Access stored routines/functions/procedures theo loại engine |
| **Resource Owner** | Có thể cấp/revoke quyền cho những người khác trong scope sở hữu |
| **Metadata Visibility** | Người không có quyền có thể không nhìn thấy resource khi access control bật |

**Row/column permissions chỉ hoạt động khi feature, database engine và hosting/mode hỗ trợ.** Không lấy table-level permission của một instance với security hosting disabled rồi giả định có row filtering toàn diện.

### 7.2. Ví dụ ma trận tài nguyên

| User | Resource | Query | Change | Export | Thời hạn |
|---|---|---|---|---|---|
| `order-qa` | Test `orders.order_items` | Có | Không | Không | 14 ngày |
| `order-dev` | Prod `orders.order_status` | Có | Không | Không | 2 giờ incident |
| `order-deploy` | Prod schema migration | Không dùng Query thường | Ticket + approval | Không | Theo change window |
| `finance-analyst` | Prod masked billing view | Có (masked) | Không | Ticket có approval | 30 ngày |
| `security-auditor` | Operation audit | Theo log scope | Không | Theo policy audit | 7 ngày |
| `platform-admin` | DMS tenant configuration | Không cần SELECT PII | Admin config theo thay đổi | Không mặc định | Standing privilege tối thiểu |

**Least privilege:** cấp đúng bảng/cột, đúng động từ, đúng thời hạn, đúng context. Không cấp Query ở entire instance khi thực tế chỉ cần 20 order IDs trong bảng nhỏ.

## 8. Query, Change và Export: ba quyền rất khác nhau

### 8.1. Query

**Query permission** cho phép chạy SQL queries trong **SQLConsole** trên resource phù hợp. Nó không tự cấp khả năng UPDATE hay xuất nguyên database. Tuy nhiên một query có thể trả về PII nếu sensitive feature chưa bật hoặc fields chưa được phân loại, và **result set export** có một ngoại lệ quan trọng.

### 8.2. Change

**Change permission** cho phép chạy change statements trên SQLConsole theo **các rule có hiệu lực**, cũng như submit data change/schema synchronization tickets. **Có Change không đồng nghĩa được bypass approval**: security rules có thể chặn DELETE hoặc yêu cầu precheck/ticket cho DML/DDL.

### 8.3. Export

**Export permission** là quyền **submit data export ticket**. Theo tài liệu Permissions 09/2026, **Export permission không bắt buộc cho thao tác xuất SQL result set từ SQLConsole**; đây là một ngoại lệ phải hiểu và quản trị riêng.

**Hệ quả bảo mật:** nếu chính sách chỉ từ chối Export mà cho phép Query, tổ chức **không nên suy ra mọi cách lấy dữ liệu ra ngoài đã bị chặn**. Trong Security Collaboration, cấu hình **SQLConsole security rule cho phép/cấm result-set export**, giới hạn rows, sensitivity masking, audit, network/DLP; nên thử dưới tài khoản nonadmin.

| Mục đích | Permission chính | Bảo vệ bổ sung |
|---|---|---|
| `SELECT id,status FROM orders` | Query | Column/row permissions, result limits |
| UPDATE đơn lỗi | Change | Ticket + SQL review + backup + DBA approval |
| Xuất CSV cho kiểm toán | Export ticket theo workflow | Masking, watermark, file retention, data owner approval |
| Tải result set 3.000 rows từ SQLConsole | Query + SQLConsole policy | Không dựa vào Export permission là chốt duy nhất |
| Xem RDS CPU/locks | Instance Performance | Không cần cấp Query data |
| Xem tên bảng/schemas | Metadata visibility | Không nên đồng nghĩa có SELECT rows |

### 8.4. Table Query + Column sensitive restriction

Một người có `Query` trên `orders` nhưng **không có quyền đọc nguyên bản `customer_phone`** phải nhìn thấy dữ liệu che/được từ chối theo chính sách Sensitive Data Protection; không vì Query table mà có quyền cleartext sensitive column. **Masking policy** có thể khác giữa SQLConsole và direct JDBC, vì vậy kiểm tra từng đường truy cập.

## 9. Metadata access control: ngăn lộ sự tồn tại của tài nguyên

Một người không có quyền truy cập bảng `executive_payroll` đôi khi **không nên thấy tên bảng**, dù không đọc rows. DMS Metadata Access Control có thể hạn chế:

- **Instance access control:** user không được phép có thể không tìm thấy/không request instance.
- **Database access control:** chỉ users có quyền mới tra cứu DB; user không đủ quyền có thể không gửi request xin DB bị kiểm soát.
- **User access control:** user bị giới hạn chỉ nhìn thấy các resources đã được cấp, không tự request thêm.

Tài liệu Permissions 2026 nêu cần **Security Collaboration** và lựa chọn cấu hình access control phù hợp. Điều này đặc biệt quan trọng ở tenant có tài nguyên HR/finance và production tách biệt.

**Không nhầm “không nhìn thấy tên bảng” với mã hóa data**. Nếu DB credentials/direct network vẫn mở, metadata restriction ở DMS không thay thế native database privilege và bảo vệ network.

### 9.1. Rủi ro RAM permission verification

DMS mô tả một đường kiểm tra **fine-grained DMS permissions trước rồi tới RAM user permissions**. Nếu tổ chức có RAM users với quyền rộng, có thể phát sinh hành vi ngoài dự tính của ma trận DMS.

Để cưỡng chế quản trị qua DMS, tài liệu 09/2026 mô tả tùy chọn **tắt RAM permission verification trong DMS** và bật **metadata access control** đối với instance Security Collaboration. Đây là **thay đổi cấu hình bảo mật cấp tenant**, không phải thao tác developer tự bật/tắt. Cần Security/DBA phê duyệt, đối chiếu tác động tới existing users/automation và kiểm thử negative cases trước rollout.

## 10. Đăng ký một instance RDS vào DMS

DMS phải biết instance, engine, endpoint và credentials cần thiết trước khi quản lý. Tài liệu **Register a cloud database instance (27/08/2026)** yêu cầu:

- Engine/type được DMS hỗ trợ.
- Người đăng ký có DMS system role **Administrator hoặc DBA**.
- **Không dùng public endpoint để đăng ký cloud database instance Alibaba Cloud** theo hướng dẫn dành cho nguồn cloud.
- Dùng **dedicated database account cho DMS**, tránh reuse account của app/người khác.
- Database account phải đủ quyền để thực hiện **những chức năng thực sự dùng**, không tự tạo shared SUPER credential cho mọi môi trường.
- IP whitelist hoặc network path phải cho phép **DMS service** kết nối instance; một số flow Console có thể hỗ trợ thêm IP tự động.
- Chọn **control mode**, kết nối, tag, business environment, DBA/owner và **Security Hosting** theo policy.

### 10.1. Quy trình registration (operator có quyền, không thực thi trong bài)

1. Xác nhận đúng Alibaba Cloud account, region, instance ID, engine và environment.
2. Trên **DMS 5.0 → Data Assets → Instances → New**, chọn cloud instance tương ứng.
3. Kiểm tra endpoint private/region, VPC/whitelist, TLS và account scope.
4. Chọn control mode **theo yêu cầu governance**; không chọn Security Collaboration chỉ vì tên “secure”.
5. Gắn DBA, instance owner, business environment, resource group/team.
6. Chọn Security Hosting khi đã có policy password-free/centralized access.
7. Test connection bằng console và kiểm tra khả năng đọc metadata.
8. Xem DMS user/permission assignments mặc định trước khi phổ biến.
9. Ghi asset inventory, responsible owner, connection/role/secret rotation runbook.

**Không dán mật khẩu DB vào ticket/chat.** Nếu Console yêu cầu credentials trong connection setup, chỉ operator có quyền nhập theo cơ chế bảo mật chính thức. Không nên tạo account `root`/`admin` dùng chung giữa DMS và Spring Boot app.

### 10.2. Cross-account/hybrid

DMS có thể đăng ký instances ở tài khoản khác hoặc nguồn tự quản theo **cross-account permissions/network/gateway** được hỗ trợ; không mặc định chỉ có RDS trong account hiện tại. Với on-premise/third-party databases, **Database Gateway** có thể tránh phơi public endpoint và hỗ trợ SSL theo tài liệu.

Dù được đăng ký tập trung, mỗi nguồn vẫn cần **database-native credentials/grants, network, compliance, data residency và audit** theo chính sách của chủ sở hữu.

## 11. Vòng đời một yêu cầu xin quyền

~~~mermaid
sequenceDiagram
    participant Dev as Developer
    participant DMS as DMS Permission Center
    participant Owner as Resource Owner / DBA
    participant Sec as Security Officer (nếu cần)
    participant DB as Managed database
    Dev->>DMS: Apply Query on orders.order_items for 2 hours
    DMS->>DMS: Validate resource, validity, policy
    DMS->>Owner: Approval request
    Owner-->>DMS: Approve with business justification
    opt Sensitive columns/extra risk
      DMS->>Sec: Extra approval
      Sec-->>DMS: Approve/deny
    end
    DMS-->>Dev: Grant for limited validity window
    Dev->>DMS: SQLConsole read-only query
    DMS->>DB: Controlled access
    DB-->>DMS: Authorized/masked result
    DMS-->>Dev: Result + audit record
    Note over DMS: Expire/revoke access when time is up
~~~

### 11.1. Người dùng Regular User làm gì?

Theo **Manage Permissions (22/07/2026)**:

1. Đăng nhập DMS 5.0 bằng account/RAM/SSO được phép.
2. Vào **Permission Center → Permission Tickets** hoặc mục **Permissions** tùy Compact/Normal UI.
3. Chọn **Access apply** và đúng loại permission: instance, database, table, row hoặc sensitive column tùy Security Hosting.
4. Tìm resource đúng scope. Wildcard search có thể dùng `%` theo hướng dẫn, nhưng user bị metadata access control có thể không thấy resource.
5. Chọn **Query / Export / Change**, thời hạn hiệu lực và lý do nghiệp vụ.
6. Submit ticket; chờ owner/DBA hoặc approval template của Security Collaboration.
7. Chỉ sau trạng thái **Approved/Granted** mới truy cập trong scope hợp lệ.
8. Hết nhiệm vụ, **Release permission** sớm hoặc chờ expiry; không mặc định giữ standing access.

Nếu user có **User Access Control** ngăn tự request quyền mới, cần owner/admin theo quy trình; không workaround bằng RAM admin role hay DB shared account.

### 11.2. Mẫu nội dung ticket (học tập)

~~~yaml
# Ví dụ logic dành cho review; KHÔNG phải schema API của DMS.
request_id: "DEMO-ACCESS-2026-1129"
requester: "dev-orders-oncall"
environment: "production"
resource:
  instance: "rds-orders-prod"
  database: "orders"
  table: "order_items"
requested_operation: "QUERY"
sensitive_columns: []
reason: "Điều tra trạng thái 20 order IDs bị timeout"
time_window_utc:
  start: "2026-11-29T09:00:00Z"
  end: "2026-11-29T11:00:00Z"
approver_roles: ["DatabaseOwner", "DBA"]
evidence: "INC-DEMO-4242"
data_handling: "Không export; không xem PII"
~~~

**Đây không phải payload OpenAPI DMS chính thức.** Mục đích là buộc ticket thể hiện **who/what/why/how long** để reviewer đánh giá, không phải dạy cách tự động cấp quyền qua một API chưa kiểm chứng.

### 11.3. Default approvers khác nhau theo mode

- **Security Collaboration:** approval flow theo **security rules và approval templates** đã cấu hình.
- **Non-Security Collaboration + Hosting disabled:** theo tài liệu, default approver có thể là **DBA** instance cho login permission.
- **Non-Security Collaboration + Hosting enabled:** default thường là **resource owner**; nếu chưa có owner thì **DBA**.

Không tự đoán “mọi Query request luôn do DBA duyệt” khi doanh nghiệp đã gắn owner hay custom approval chain.

## 12. Grant, revoke, expire và ownership

Quản trị quyền không dừng ở nút **Approve**. Cần có đầy đủ vòng đời:

| Giai đoạn | Yêu cầu | Bằng chứng |
|---|---|---|
| Request | Resource, operation, reason, validity | Ticket ID |
| Approval | Owner/DBA/Security theo risk | Approval history |
| Grant | DMS cấp đúng scope | Permission entry và expiry |
| Use | SQLConsole/changes trong thời hạn | Operation audit |
| Review | Kiểm tra có dùng quá phạm vi không | Audit review |
| Revoke | Chủ động thu hồi khi hoàn tất | Revoke record |
| Expire | Auto-revoke nếu thời hạn kết thúc theo mode | Expiry/status |
| Offboarding | User nghỉ/đổi team | User disabled, tất cả grants reviewed |

### 12.1. Đừng chỉ disable user rồi bỏ quên tickets

Một user rời đội có thể còn:

- DMS resource ownership/permissions.
- Pending access/change/export tickets.
- Database native account riêng và saved credentials.
- RAM policies, API AccessKeys hoặc SSO group assignments.
- Notebook/BI/DTS workflows đang sử dụng credential của user.

Offboarding cần phối hợp **HR/IdP, RAM, DMS admin, DBAs và app owners**, đồng thời chuyển **resource ownership** để approval chain không bị tắc.

### 12.2. Break-glass access

Khi production incident nghiêm trọng:

- Tài khoản khẩn cấp phải **mang danh tính người dùng**, có MFA/SSO và audit.
- Quyền rộng chỉ cấp **trong khoảng thời gian rất ngắn**, với incident ticket và người xác nhận.
- Sau xử lý, revoke, rotate relevant secrets nếu cần và review toàn bộ commands.
- **Không xóa audit logs** hoặc mượn shared root DB account để né ticket.
- Cần thử quy trình trong diễn tập, không tạo quyền khẩn cấp lần đầu lúc outage.

## 13. Thiết kế policy matrix: quyền theo vai trò và môi trường

| Persona | DEV | STAGING | PROD |
|---|---|---|---|
| Developer thường | Query/Change data giả theo policy | Query masked; Change ticket | Query bảng cụ thể JIT; Change qua ticket |
| Developer on-call | Được debug có lịch sử | Query + precheck | Query 1–2 giờ theo incident, không Export |
| DBA | Quản trị instance, schema và backup | Change theo change control | DBA role + high-risk approvals/backup gates |
| Security Officer | Xem classification/masking | Review PII pipeline | Approve sensitive/export, operation audit |
| Data Analyst | Mocked/aggregated data | Masked analytics | Masked view Query; export qua ticket |
| External vendor | Dữ liệu giả, expiry | Quyền tối thiểu, tài khoản tách biệt | Mặc định không truy cập; ngoại lệ duyệt nhiều tầng |
| Auditor | Read-only compliance artifacts | Read-only logs | Audit reports, không UPDATE/DELETE |
| CI/CD service | Deploy schema theo pipeline nonprod | Managed migrations | Least-privilege change automation và signed release approvals |

### 13.1. Một ví dụ quyết định cụ thể

- **`order-dev`** cần điều tra một bug: Query `orders.order_status` trong 2 giờ, không cấp table `payments`.
- **`dba-prod`** cần chạy migration `ALTER TABLE`: Change ticket phải có backup/lock plan và approval.
- **`finance-analyst`** cần báo cáo: chỉ Query masked/aggregated view, nếu xuất file phải Data Export ticket riêng.
- **`security-auditor`** cần điều tra ai đọc PII: được xem DMS sensitive data audit, không cấp SELECT cleartext trên bảng khách hàng.

Khi role matrix có những ngoại lệ, phải viết **lý do, duration, data classification và compensating controls**, không biến ngoại lệ thành quyền đứng vĩnh viễn.

## 14. SQLConsole: truy vấn an toàn không chỉ là có quyền Query

### 14.1. Lệnh read-only trong database lab

~~~sql
-- MySQL trên orders_lab. Chỉ dùng dữ liệu giả, không phải production.
SELECT VERSION() AS engine_version;
SELECT DATABASE() AS current_db;

-- Đường query minh họa. Bảng orders_lab.order_status phải có trong LAB.
SELECT order_id, status, updated_at
FROM orders_lab.order_status
WHERE order_id IN (1001, 1002, 1003)
ORDER BY order_id
LIMIT 20;
~~~

**Chỉ dùng lệnh SELECT/EXPLAIN đơn giản trên bảng lab khi có quyền.** Nếu bảng thật chứa PII và `SELECT *`, việc DMS cấp Query không có nghĩa operator được phép tải/ghi hình result set. Không bật `SELECT INTO OUTFILE` hoặc dùng stored function có side effect trong bài read-only.

### 14.2. Query có thể gây sự cố dù không sửa dữ liệu

- Full table scans trên bảng hàng tỷ rows có thể gây CPU/IO pressure.
- Một JOIN thiếu điều kiện gây Cartesian product và out-of-memory.
- `SELECT ... FOR UPDATE` có thể **giữ locks** nếu thực thi trong transaction.
- View/udf/stored procedure có thể thực hiện logic khác SELECT thông thường.
- Query xuất nhiều rows có thể tiêu hao network và lộ PII.
- Một DMS user nhìn masked result không có nghĩa service account đọc cùng bảng trực tiếp cũng bị mask.

**Best practice:** dùng predicates theo indexed columns, LIMIT phù hợp, EXPLAIN (không ANALYZE trên production khi không được phép), timeouts và query guardrails. Trên SQLConsole cần cấu hình security rules **loại SQL được phép**, row count limits và result-set export controls theo mode.

### 14.3. Đối chiếu quyền hiệu lực

Khi một SQL `SELECT` bị từ chối, cần tách lỗi:

1. **DMS permission:** Query resource chưa được cấp/hết hạn.
2. **Metadata access:** không tìm thấy instance/table.
3. **Sensitive column:** bảng có quyền nhưng column vẫn masked/denied.
4. **Native DB grant:** account backend không có SELECT.
5. **Network/TLS:** kết nối DMS→RDS thất bại.
6. **Security rule:** SQLConsole block do policy.
7. **SQL syntax/engine:** query sai schema, phiên bản hoặc hạn mức.

Không xử lý mọi `Access denied` bằng cách cấp root DB hay RAM AdministratorAccess.

## 15. Security rules, approval nodes và templates

Trong **Security Collaboration mode**, DMS dùng **security rule sets** và **DSL/checkpoints** để quy định operations trực tiếp, phải duyệt hoặc cấm. Theo **Security Rules 2026**, có ba tầng:

- **Approval node:** ai duyệt — DBA, Owner, Admin hoặc custom approvers.
- **Approval template:** thứ tự duyệt — ví dụ `Owner → DBA → Admin`.
- **Security rule:** một điều kiện (SQL type, environment, risk, row count, export size...) chọn hành động và template.

~~~mermaid
flowchart TD
  REQ["SQL query/change/export"] --> RULE["Security rule checkpoint"]
  RULE --> RISK{"Risk level / SQL type / data sensitivity"}
  RISK -->|"Low permitted"| PASS["Execute within current policy"]
  RISK -->|"Approval required"| TEMPLATE["Owner → DBA → Security/Admin"]
  RISK -->|"Forbidden"| DENY["Deny + explain reason"]
  TEMPLATE --> CHECK["Precheck & authorization"]
  CHECK --> EXEC["Authorized scheduled execution"]
  PASS --> AUD["DMS operation audit"]
  EXEC --> AUD
  DENY --> AUD
~~~

### 15.1. Rule sets ở đâu?

DMS 5.0 thường có đường **Security and Specifications / Security and disaster recovery (DBS) → Security Rules**, với giao diện Compact/Normal khác nhau. Người quản trị chọn **rule set phù hợp engine và môi trường**, sau đó gắn vào instance. Theo tài liệu, **một instance gắn một security rule set** trong một số workflow; hãy xác nhận scope vì không thể mặc định một bộ approval riêng cho từng database trong cùng instance.

### 15.2. Các control points đáng dùng

| Checkpoint | Ví dụ policy |
|---|---|
| SQLConsole Query | LIMIT/row threshold, result export, SQL types |
| SQLConsole DML | Không cho trực tiếp UPDATE/DELETE trên production |
| Schema design/DDL | Không DROP TABLE hoặc ALTER bảng lớn thiếu change ticket |
| Data change | Risk tier theo SQL, affected rows, transaction và rollback |
| Export | Approval khác nhau theo số rows và sensitivity |
| Permission request | Database/Table/PII approvals theo owner, security |
| Sensitive field | Masking, column-level permission, hạn chế plaintext |
| Environment | DEV cho phép thao tác lab; PROD bắt buộc approval |

### 15.3. Chính sách mẫu dạng bảng (không phải DSL chạy thật)

~~~yaml
# Policy minh họa cho review; KHÔNG phải cú pháp DMS Security Rule DSL.
environment: production
sqlconsole:
  allow_query: true
  direct_change: false
  result_set_export: false
data_change:
  DML:
    require_ticket: true
    require_precheck: true
    approval: ["Owner", "DBA"]
    require_rollback_plan: true
  high_risk:
    examples: ["DELETE without WHERE", "TRUNCATE", "DROP TABLE"]
    approval: ["Owner", "DBA", "Security"]
data_export:
  sensitive_columns: "deny unless explicit permission and approval"
  require_business_reason: true
  log_and_watermark: true
access:
  default_ttl_hours: 2
  resource_scope: "table / specified columns"
~~~

**Không copy YAML này vào DSL editor.** DMS security rules có cú pháp/hành động DSL riêng và rule mới có thể **Disabled theo mặc định** cho đến khi administrator bật. Muốn enforce, dùng editor/precheck chính thức trên test instance và xác minh rule thực thi; **rule tồn tại nhưng chưa Enable không bảo vệ hệ thống**.

## 16. SQL Review: phát hiện rủi ro trước khi thành sự cố

DMS **SQL Review** hỗ trợ engine/control modes được công bố và so statement với quy định SQL của rule set. Tài liệu **SQL Review 2026** mô tả các mức kết quả như **Must Improve**; loại SQL/engine và rule mode có thể thay đổi.

### 16.1. Các lỗi đáng chặn

- `DELETE FROM orders` thiếu `WHERE` trong production.
- `UPDATE payments SET status='PAID'` không có điều kiện.
- `ALTER TABLE` trên bảng lớn thiếu kiểm soát lock và rollback.
- SQL dùng `SELECT *` vào bảng chứa PII không đúng scope.
- Index mới trùng/lãng phí, primary key thiếu nếu schema policy bắt buộc.
- SQL có implicit cast làm index không được dùng.
- DML ảnh hưởng nhiều rows hơn giới hạn ticket cho phép.
- Query dùng wildcard trên bảng chứa dữ liệu tài chính mà không có business justification.

### 16.2. SQL review không chứng minh an toàn hoàn toàn

Precheck có thể xác minh **syntax, SQL type, estimated affected rows và security rules** nhưng không thay:

- **DB transaction correctness** hay business constraints.
- Review về **data masking/PII**.
- Query plan trên dataset production.
- Lock/replication lag trong thời điểm thực thi.
- Backup restore khả dụng.
- Idempotent retries nếu operation timeout.
- Change window và on-call readiness.

Một statement đã được approval vẫn có thể sai nếu `WHERE` target nhầm tenant hoặc data đang thay đổi; cần người chịu trách nhiệm kiểm chứng ảnh hưởng.

## 17. Data Change Ticket: thay đổi có thể đảo ngược khi được chuẩn bị

Theo tài liệu **Standard Data Change (23/09/2026)**, DMS hỗ trợ ticket để chạy `INSERT`, `UPDATE`, `DELETE` hoặc `TRUNCATE` theo điều kiện, có thể thực thi ngay hoặc đặt lịch; precheck/approval tùy mode/rule. Với một số `UPDATE/DELETE`, DMS có thể tạo backup/rollback statements.

~~~mermaid
sequenceDiagram
  participant Dev as Developer
  participant DMS as DMS Change Ticket
  participant Owner as Data Owner
  participant DBA as DBA
  participant DB as RDS / PolarDB
  Dev->>DMS: Proposed SQL + scope + expected rows + rollback
  DMS->>DMS: Precheck rules / SQL risk / permissions
  DMS->>Owner: Business approval
  Owner-->>DMS: Approve
  DMS->>DBA: Technical approval
  DBA-->>DMS: Approve with window
  DMS->>DB: Execute within change window
  DB-->>DMS: Affected rows / status
  DMS-->>Dev: Ticket execution result + audit
~~~

### 17.1. Một ví dụ chuẩn bị thay đổi (chỉ đọc SQL)

Giả sử cần sửa một order trong lab. Trước khi submit DML, người vận hành chạy câu SELECT **để nhìn scope**:

~~~sql
-- Read-only precheck cho bảng ORDERS_LAB được phép đọc.
SELECT order_id, status, version
FROM orders_lab.order_status
WHERE order_id = 1001
  AND status = 'PENDING'
LIMIT 2;

-- Không chạy UPDATE ở đây. Statement ghi phải nằm trong ticket được duyệt.
~~~

Mẫu change ticket nên chứa:

- Incident/business case, environment/InstanceId/table.
- Idempotency & exact business key, expected affected rows (ví dụ **1**).
- Precheck SELECT và plan statement (không gửi secret/PII).
- Backup/PITR/rollback SQL **được xác minh ở staging**.
- Lock contention, connection behavior và downstream replication impact.
- Approval chain, thực thi lúc nào, ai giám sát.
- Sau khi chạy: affected rows, audit ID, business checks, error budget.
- Khi sai: cách dừng, rollback/roll-forward và post-mortem.

**“DMS tự sinh rollback” không có nghĩa rollback luôn an toàn.** `TRUNCATE` hoặc destructive DDL có thể không đảo được bằng một SQL; và ngay cả với `UPDATE/DELETE`, dữ liệu khác đã thay đổi sau ticket có thể khiến rollback cũ ghi đè trạng thái hợp lệ. Phải kiểm tra transaction isolation, concurrent writers và giá trị nghiệp vụ trước restore.

### 17.2. DMS Data Tracking không phải backup

Với **MySQL có binlog**, DMS Data Tracking có thể truy vết DML trong phạm vi retention của binary logs và tạo SQL hỗ trợ rebuild/rollback theo mode. Tài liệu **Data Tracking (27/08/2026)** nhấn mạnh:

- Cần **MySQL 5.6+ và binlog bật** theo engine được hỗ trợ.
- Không track **DDL** như DML.
- Truy vết phụ thuộc **binlog retention**; ngoài window thì không thể tìm.
- Flexible Management bị giới hạn, Stable Change/Security Collaboration có khả năng rộng hơn.
- Không thay RDS/DBS **backup/PITR** và restore rehearsal.

Nếu database transaction làm sai hàng triệu rows, chỉ có ticket backup text nhưng không có snapshot/PITR/restore plan thì rủi ro vẫn lớn.

## 18. Data Export: kiểm soát dữ liệu ra khỏi hệ thống

Xuất dữ liệu là điểm giao nhau giữa **quyền truy cập**, **mục đích sử dụng**, **data sensitivity**, **retention**, **audit** và **khả năng gửi ra bên ngoài**. Một user chỉ cần kiểm tra 20 đơn lỗi không nên có quyền tải toàn bộ bảng 50 triệu customers.

### 18.1. Phân biệt ba hành vi export

| Hoạt động | Đường đi | Điều cần kiểm soát |
|---|---|---|
| **SQLConsole result-set export** | Query kết quả trong SQLConsole rồi xuất | **DMS Export permission không phải điều kiện bắt buộc** theo docs; cần SQLConsole rule riêng |
| **SQL result-set export ticket** | Submit ticket để xuất tập kết quả SQL | Approval/risk/row limit/sensitivity tùy control mode |
| **Database/table export ticket** | Xuất toàn bảng, database hoặc schema | Export permission, approval template, dữ liệu PII, format, retention |

Theo tài liệu **Export Data 2026**, SQLConsole có giới hạn số rows hiển thị/xuất ở một số giao diện; nếu cần dữ liệu lớn phải dùng **SQL result set export ticket**. Không tự suy ra một giá trị row limit áp cho mọi edition/version. Cần thử đúng SQLConsole mode và cấu hình rule.

### 18.2. Export policy cần gồm gì?

- **Purpose limitation:** chỉ xuất dữ liệu phục vụ một case được phê duyệt.
- **Data minimization:** lọc rows/cột, không `SELECT *` vì nhanh.
- **Classification:** PII, tài chính, nội bộ, công khai được phân loại rõ.
- **Masking:** mặc định xuất dạng masked với cột sensitive.
- **Approval chain:** Data Owner + Security khi vượt ngưỡng hoặc cleartext.
- **Watermark:** watermark khi khả dụng nhằm truy dấu nguồn dữ liệu rò rỉ.
- **File encryption:** mã hóa khi lưu/tải/trao đổi file.
- **Retention and deletion:** thời gian tồn tại file, vị trí lưu, chủ sở hữu.
- **Audit:** ticket ID, file name, operator, số rows/bytes, thời điểm.
- **Transfer boundary:** không tải dữ liệu thật lên notebook cá nhân, chat, repo công khai.

### 18.3. Luồng export có approval

~~~mermaid
sequenceDiagram
  participant A as Analyst
  participant D as DMS Data Export Ticket
  participant O as Data Owner
  participant S as Security Officer
  participant DB as Database
  A->>D: Query scope + purpose + output format
  D->>D: Validate Export + sensitivity/row policies
  D->>O: Approve business need
  O-->>D: Approve
  opt Sensitive/large export
    D->>S: Security approval
    S-->>D: Approve masked/watermarked export
  end
  D->>DB: Authorized SQL/file export task
  DB-->>D: Bounded result
  D-->>A: Controlled download
  D->>D: Record ticket/operator/action
~~~

**Không mặc định mọi Data Export Ticket luôn cần đúng hai approvers.** Approval template do Security Collaboration rule set định nghĩa, trong mode khác có defaults; nếu sai cấu hình, quy trình có thể tự bỏ qua bước duyệt.

### 18.4. Watermark khác masking

- **Masking:** che dữ liệu (ví dụ điện thoại `09****123`) để người dùng không biết giá trị đầy đủ.
- **Data watermark:** gắn thông tin truy dấu vào dữ liệu theo cơ chế hỗ trợ; phù hợp khi cần điều tra nguồn rò rỉ.
- **File watermark:** nhãn nhìn thấy trên file, không đảm bảo làm dữ liệu vô danh.
- **Encryption:** bảo vệ data at rest/in transit khi có đúng keys/permissions, không thay quyền cho xem cleartext.

Một export có watermark **vẫn có thể làm lộ PII** nếu người nhận không được phép. Dùng đồng thời **masking + approval + encryption + retention + logging** thay vì chọn một biện pháp duy nhất.

## 19. Sensitive Data Protection: phân loại và masking cột nhạy cảm

Theo DMS **Field Sensitivity Level (28/03/2026)** và **Manage Sensitive Data (28/08/2026)**, DMS hỗ trợ các mức:

| Security level | Ý nghĩa thông dụng | Hiển thị khi thiếu quyền phù hợp |
|---|---|---|
| **Low** | Dữ liệu nội bộ ít nhạy cảm | Thường plaintext theo policy |
| **Medium** | Dữ liệu nhạy cảm | Masked/ciphertext theo rule |
| **High** | Dữ liệu mật/PII rủi ro cao | Masked/ciphertext, cần explicit permission |

Ví dụ cho hệ orders:

| Field | Phân loại đề xuất của doanh nghiệp | Truy cập |
|---|---|---|
| `order_id` | Low/Internal | Query theo scope |
| `order_status` | Low/Internal | Query theo scope |
| `customer_name` | Medium | Mask hoặc dùng test data |
| `customer_phone` | High | Không cleartext nếu không có approval riêng |
| `delivery_address` | High | Chỉ process fulfillment cần xem |
| `payment_token` | High / Restricted | Không xuất; chỉ service identity xử lý |
| `card_number` | Không nên lưu dạng plaintext | Tuân thủ PCI/security architecture, tokenization |

Đây là **classification policy đề xuất**, không phải DMS tự gắn mức High cho mọi cột có tên như trên. Tài liệu cho thấy Security Collaboration có thể mặc định gán **Low** cho field chưa phân loại; do đó phải **scan/đánh dấu cột nhạy cảm** trước khi tin rằng masking đã bật.

### 19.1. Điều kiện bật masking

1. DMS instance có tính năng **Sensitive Data Protection** được bật và entitlement phù hợp.
2. Field đã được scan/nhận diện hoặc classify theo rule.
3. Cấp quyền Query/Export/Change trên **parent database/table** theo scope.
4. Cấp **sensitive column permission** nếu người dùng cần truy cập, kèm kiểu hiển thị.
5. Chọn **masked/semi-masked/plaintext** theo nghiệp vụ, thời hạn và approver.
6. Kiểm tra actual result trong SQLConsole bằng test user không phải Admin.
7. Kiểm tra direct JDBC/BI/secure proxy path riêng; DMS masking **không tự áp lên kết nối không qua DMS**.

### 19.2. Semi-masking và plaintext

Ví dụ giá trị số điện thoại `0901234567`:

~~~text
Source of truth (trong bảng DB):    0901234567
SQLConsole for allowed support:     090****567
SQLConsole for unauthorized role:   **********
Approved restricted workflow:       0901234567
~~~

Đây là **đầu ra giả lập**, format masking thực tế do thuật toán và policy cấu hình. Chỉ người có nhu cầu được xét duyệt mới nhận plaintext; Data Owner/DBA không có quyền mặc định bỏ qua mọi sensitive restrictions.

### 19.3. Masking không thay data encryption và DLP

DMS data masking algorithms có thể có hiệu lực khi **query trên SQLConsole, xuất dữ liệu qua ticket hoặc qua secure access proxy** theo điều kiện sản phẩm. Nhưng:

- Ứng dụng Spring Boot truy cập trực tiếp RDS qua JDBC không nhất thiết bị DMS masking.
- User dùng native DB credential ngoài DMS có thể lấy raw value nếu native GRANT cho phép.
- Backup/CDC/DTS pipeline có thể đưa raw PII sang downstream nếu không có data governance ở nơi nhận.
- Logs và exports đã tải về không tự xóa khi revoke DMS permission.
- Khóa mã hóa KMS không thể thay row/column authorization cho người đã decrypt hợp lệ.

Vì vậy phải bảo vệ **native DB access, VPC/security group, secrets, TLS, key management, classification, DLP và retention** cùng lúc.

## 20. Row-level permissions và bảo vệ dữ liệu đa tenant

Giả sử ứng dụng SaaS có bảng `orders` chứa dữ liệu của nhiều doanh nghiệp. Một nhân viên hỗ trợ tenant A chỉ nên xem các rows thuộc `tenant_id='A'`, không phải toàn bảng.

### 20.1. Scope của row permissions

DMS mô tả row-level permission management với **Security Hosting + mode/tính năng phù hợp**, và user cần quyền parent database/table trước khi xin quyền row. Nhưng **cú pháp biểu thức row-level và engine support** không phổ quát; phải tra tài liệu và test với đúng RDS/PolarDB/engine.

**Không coi DMS row permissions là chính sách row-level security bắt buộc của mọi ứng dụng.** Với multi-tenant SaaS, app phải có **authorization riêng**, và có thể dùng native **PostgreSQL Row-Level Security** hoặc schema isolation theo thiết kế.

### 20.2. Ma trận an toàn cho tenant A/B

| User/Service | DMS scope | Application/native controls |
|---|---|---|
| Support A | Query bảng orders, giới hạn rows tenant A nếu feature hỗ trợ | App authorization/role, native DB rules |
| Support B | Query tenant B | Không dùng account của A |
| BI finance | Aggregated/masked views | Data minimization, export tickets |
| Orders service | DB role đủ CRUD theo domain | Tenant scoping enforced by app/data layer |
| Data migration bot | Temporary Change ticket | Transaction/backup/validation |

**Một SQL query thiếu WHERE tenant** không được phép trở thành đường rò rỉ cross-tenant chỉ vì người phát triển “đã quen filter”. Ràng buộc cần nằm ở tầng không dễ bị bỏ qua, có negative tests và audit.

## 21. Database native privileges và trách nhiệm kết nối ngoài DMS

DMS có quyền quản trị riêng, nhưng SQL engine vẫn dùng **database users/roles/grants**. Các thành phần này không thể thay thế nhau.

### 21.1. Ba tài khoản khác nhau

| Identity | Ví dụ | Phạm vi |
|---|---|---|
| **DMS user** | RAM/SSO user `dev-hoa` | Truy cập DMS, role và permission tickets |
| **DMS backend DB account** | Account chuyên dụng do DBA quản lý để DMS đăng ký instance | Native database privileges cho thao tác DMS được phép |
| **Application DB account** | Spring Boot `orders_service` | CRUD nghiệp vụ qua JDBC từ ECS/SAE/ACK |

**Đừng dùng chung một high-privilege DB account cho cả DMS, ứng dụng và automation.** Nếu tất cả dùng chung, native SQL audit chỉ nhìn thấy account chung, khó xác định đúng operator và tăng blast radius khi credential lộ.

### 21.2. MySQL kiểm toán grants (môi trường lab)

~~~sql
-- MySQL: chỉ dùng trên database LAB được cho phép đọc metadata.
SELECT CURRENT_USER() AS authenticated_account;
SELECT USER() AS connection_identity;
SHOW GRANTS FOR CURRENT_USER();

-- Không dùng GRANT, REVOKE hoặc CREATE USER trong bài read-only.
~~~

Tài liệu DMS có thể hỗ trợ **Manage database accounts** cho MySQL, PostgreSQL, MongoDB và một số managed engines theo compatibility matrix, nhưng đây là **tính năng khác** với DMS Query/Change/Export permissions. Quản trị native database accounts cũng cần DBA review, không cho regular users tự tạo SQL users trên production.

### 21.3. Direct DB connectivity là một đường bypass

~~~mermaid
flowchart TB
  ADMIN["DMS user"] --> DMS["DMS + policies + audit"]
  DMS --> DB["RDS / PolarDB production"]
  APP["Spring Boot / Batch jobs"] -->|"JDBC native credential"| DB
  BAD["Unapproved laptop with DB password"] -. "Potential bypass if network open" .-> DB
  DB --> NATIVE["Native grants / VPC / TLS / engine audit"]
  DMS --> DMSAUD["DMS operation logs"]
  NATIVE --> DBSITE["DB engine / network security telemetry"]
~~~

**Thiết kế bảo vệ:** giới hạn DB public access, chỉ whitelist VPC/bastion/proxy được phép, tách DB accounts có quyền tối thiểu, tránh AccessKey/DB password dài hạn, bật engine-level audit theo chính sách, rotation secrets và monitoring bất thường. Không tuyên bố DMS operation audit ghi được mọi SQL gửi qua mọi client ngoài DMS.

## 22. DMS audit: biết ai truy cập cái gì, trong bao lâu

### 22.1. Operation logs và audit scope

Theo tài liệu DMS 2026, Operation Audit có thể lưu:

- Permission apply/grant/release/revoke events.
- SQLConsole operations theo phạm vi audit mode.
- Data change/export tickets, execution statuses và actor.
- Nhận diện thao tác liên quan sensitive fields qua Sensitive Data Audit nếu feature bật.
- Approval history, source IP, feature, target database và ticket/task number theo loại event.

**Không giả định mọi thao tác đều được lưu**: tài liệu Manage Permissions nêu một ngoại lệ cho **metadata access control changes** trong một số operation logs. Ngoài ra, thao tác trực tiếp ngoài DMS cần **DB-native audit** hoặc log nguồn tương ứng.

### 22.2. Retention phụ thuộc control mode

Theo **Control Modes** và **Security Hosting FAQ 2026**:

| Mode/context | Thời hạn operation audit được mô tả |
|---|---|
| **Flexible Management (basic)** | Xem log trong **24 giờ gần nhất** theo tài liệu |
| **Stable Change** | Tài liệu feature matrix ghi **tối đa 3 năm** |
| **Security Collaboration** | Tài liệu feature matrix ghi **tối đa 3 năm** |
| **Sensitive Data Audit** | Tùy feature/entitlement và loại event; đối chiếu riêng |
| **ActionTrail / DB engine logs** | Theo service và policy retention riêng |

**Ba năm trong bảng là phạm vi DMS operation audit do tài liệu 2026 mô tả**, không có nghĩa mọi RDS slow query log, binlog, OS log hay ActionTrail event tự lưu ba năm. Để đáp ứng audit 7 năm, cần xác minh export/archival theo giải pháp tuân thủ được phép; không giả định Console cung cấp tự động.

### 22.3. Truy vết sự kiện nghi ngờ

Giả sử database chứa PII bị export lúc 10:42. Tìm trong DMS theo:

1. **Time window UTC + timezone** và account/instance.
2. **User identity** (DMS account/RAM/SSO), role, source IP.
3. **Ticket ID**, approval nodes, request reason và SQL/operation type.
4. **Data categories** và sensitive fields/rows được query/export.
5. **Result set/export file size**, watermark và nơi download (nếu log ghi).
6. **Permission grant/expiry** đang hiệu lực tại thời điểm đó.
7. **Cross-check native DB/audit/VPC logs** nếu nghi direct access.
8. **Escalate incident**, không tự xóa/đổi log hay tải dữ liệu mẫu vượt quyền.

### 22.4. Sensitive Data Audit

Tài liệu **Sensitive Data Audit (28/03/2026)** mô tả log entries liên quan các thao tác:

- SQLConsole query hoặc data change trên sensitive data.
- SQL result set export.
- Database export.
- Regular data change.

Log có thể mang operator, feature, event time, database, IP và ticket/task. Không lấy “Sensitive Data Audit không có hit” làm bằng chứng không ai truy cập PII nếu **sensitive classification chưa được cấu hình**, data path nằm ngoài DMS hoặc log retention/feature không hỗ trợ.

## 23. Approval workflow chống xung đột trách nhiệm

Một quy trình hiệu quả không phải bắt 6 người duyệt mọi SELECT; cần **phân tầng risk theo thao tác và dữ liệu**.

| Risk tier | Ví dụ | Approval mẫu |
|---|---|---|
| **Low** | Query một bảng lab không PII | Owner hoặc auto theo policy |
| **Medium** | Query masked prod trong hai giờ | Data Owner |
| **High** | Export cột PII số lượng lớn | Owner → Security → DBA |
| **Critical** | Delete data prod hoặc DROP table quan trọng | DBA + Owner + change board, backup/restore plan |
| **Emergency** | Break-glass khi sự cố nghiêm trọng | Incident commander + retrospective review |

Đây là **mô hình đề xuất**, không phải approval default của mọi tenant DMS. Trong Security Collaboration, có thể cấu hình approvers bằng **approval nodes/templates**. Default approver theo mode/owner phải kiểm chứng trên instance cụ thể.

### 23.1. Mẫu Owner → DBA

- **Owner:** thao tác có hợp lý về nghiệp vụ? Dữ liệu đúng scope/PII classification chưa?
- **DBA:** query plan, locks, replication lag, affected rows, rollback, backup readiness?
- **Security:** raw data export, cross-region transfer, DLP, retention có được phép?
- **Requester:** sau approve chỉ chạy đúng SQL/parameters được duyệt trong change window.
- **Auditor:** kiểm tra bằng chứng và ngoại lệ sau triển khai.

### 23.2. Không tự duyệt change của chính mình

Trong production nên tránh một user vừa:

1. Xin Change trên bảng sensitive.
2. Là Data Owner tự duyệt.
3. Là DBA thực thi.
4. Có quyền xóa audit.

Cần separation-of-duties theo quy định công ty, unique identities và audit. DMS có thể cấu hình approval chain; hệ thống quản trị doanh nghiệp cần thiết kế tránh việc một người nắm mọi quyền.

### 23.3. Thay đổi do CI/CD

Schema migrations từ CI/CD có thể chạy qua DMS tickets/automation **nếu sản phẩm và tổ chức hỗ trợ**, hoặc qua pipeline có change approval và DB service role. Không tự kết luận mọi script Flyway/Liquibase đều đi qua DMS; nếu app trực tiếp kết nối RDS thì vẫn cần native DB grants, controlled secrets, approvals, provenance và audit.

## 24. JIT access, time-bounded grants và giảm standing privileges

### 24.1. Vì sao quyền đứng vĩnh viễn nguy hiểm?

Một nhân viên on-call mỗi tháng chỉ điều tra ba incident nhưng được Query toàn bộ production 365 ngày có thể trở thành nguồn rủi ro nếu account bị chiếm. DMS cho phép **validity period** và expiry với những loại permission/hosting/mode được hỗ trợ; quyền có thể tự bị thu hồi sau mốc hết hạn.

**Just-in-time (JIT) access**:

1. Không có standing production data rights khi không làm nhiệm vụ.
2. Mở ticket xin scope tối thiểu theo incident/change.
3. Owner/DBA duyệt trong đúng thời hạn.
4. DMS grant cho phép query/ticket.
5. Sau nhiệm vụ, revoke sớm, đối chiếu audit và đóng ticket.

### 24.2. Giới hạn time window không thay query scope

Một quyền `Change` toàn instance 15 phút vẫn có thể phá rất nhiều dữ liệu. Cần kết hợp **scope bảng/cột, SQL rules, row thresholds, approval, backup và query review**; expiry chỉ giảm **thời gian phơi bày**, không thay các kiểm soát khác.

### 24.3. Permission review cadence

| Tần suất | Kiểm tra |
|---|---|
| Mỗi ngày | Expired access chưa revoke, orphaned tickets, high-risk SQL executions |
| Mỗi tuần | Standing prod Query/Change/Export grants và unusual export |
| Mỗi tháng | Users chuyển team, unused permissions, Owner/DBA assignments |
| Mỗi quý | SSO/RAM/DMS parity, native DB accounts, masking và metadata visibility |
| Sau sự cố | Temporary escalation grants, all related audit events và restore plans |

Không đặt automation tự động **thu hồi quyền ứng dụng đang dùng** mà không xác minh dependency; xác định rõ user permissions và machine identities để tránh outage.

## 25. Giải quyết xung đột quyền RAM và DMS

### 25.1. “Tôi có RAM AdministratorAccess mà vẫn không sửa được bảng”

Nguyên nhân có thể là:

- RAM permission xác thực tài khoản/cho gọi cloud API, nhưng DMS **system role/resource permission** vẫn thiếu.
- Security Hosting chưa bật hoặc instance đã bật metadata access control.
- DMS security rule yêu cầu Change ticket/approval.
- Native DB account thiếu UPDATE/ALTER.
- Sensitive row/column permission thiếu.
- Instance network/whitelist và password-free setup không khớp.

**Không dùng thử bằng cách mở public IP và tạo root DB account.** Nhờ admin/DBA điều tra từng lớp.

### 25.2. “DMS nói không có Query, nhưng RAM user vẫn làm được”

Tài liệu **Permissions (02/09/2026)** ghi nhận DMS kiểm tra fine-grained permissions rồi RAM verification theo cấu hình. Nếu user có RAM permissions rộng, hành vi có thể lệch ma trận DMS mong muốn. Hướng xử lý:

1. Xác minh đường truy cập là **DMS SQLConsole/secure proxy** hay JDBC trực tiếp.
2. Kiểm tra DMS control mode, security hosting, metadata access và permission entries.
3. Kiểm tra RAM policy của user, tránh wildcard admin.
4. Security team đánh giá **RAM permission verification** setting theo tài liệu.
5. Test positive/negative cases với **hai tài khoản khác nhau** trên lab.
6. Thu hẹp permissions ở RAM và DMS; không chỉnh global setting production chưa duyệt.

### 25.3. “Tôi không tìm thấy database để xin quyền”

Có thể:

- Metadata access control ẩn instance/database.
- User Access Control chặn submit permission request.
- Database chưa được register/sync dictionary.
- User ở sai DMS tenant/account/region.
- Search scope/instance status bị filter.
- User bị disable hoặc expired.

Mở ticket cho **resource owner/DMS Admin**, không mượn tài khoản khác để tra tên resource bị bảo vệ.

## 26. Sự cố thực tế và quy trình phản ứng

### 26.1. Tình huống A — Query production trả cột PII dưới dạng cleartext

1. Dừng chia sẻ kết quả, không copy PII vào chat/ticket.
2. Ghi nhận identity, time, instance, SQL operation ID và scope.
3. Kiểm tra Sensitive Data Protection có bật không, cột được classify mức nào, masking algorithm hiệu lực trên đường này.
4. Kiểm tra column-level permissions và TTL của user.
5. Kiểm tra Query path là DMS SQLConsole hay direct JDBC.
6. Security Owner đánh giá data exposure và yêu cầu remediation.
7. Sửa classification/masking/permissions theo **change approval**, test với user không quyền.
8. Lưu audit evidence an toàn và thực hiện incident report theo compliance.

### 26.2. Tình huống B — Developer đã được Query nhưng export 1 triệu rows

Nếu export qua **SQLConsole result set**, DMS **Export permission có thể không phải cổng chặn**. Điều tra SQLConsole export rules, row limits, sensitive policies, data audit; nếu export qua ticket, kiểm tra approval template và data watermark. Không chỉ thu hồi Export permission rồi coi sự cố được giải quyết.

### 26.3. Tình huống C — UPDATE bị duyệt nhưng ảnh hưởng 200.000 rows

- Nếu phát hiện trong precheck: **No-Go**, sửa WHERE, benchmark plan và scope, review lại.
- Nếu đã execute: freeze dependent writes nếu cần, lập incident ticket và DBA kiểm tra backup/rollback evidence.
- DMS rollback ticket có thể hữu ích khi SQL/data state phù hợp, nhưng transaction khác có thể đã thay đổi rows sau đó.
- Cần **RDS PITR/restore drill** cho những trường hợp rollback SQL không khôi phục được trạng thái đúng.
- Không thực thi mass UPDATE “đảo lại” trên production dựa vào phỏng đoán.

### 26.4. Tình huống D — DMS ticket Approved nhưng operation vẫn bị deny

Những nguyên nhân thường gặp:

- Ticket chỉ cho **Query**, user đang submit **Change**.
- Scope instance/database/table không khớp target.
- Validity window đã hết.
- Một sensitive column/row yêu cầu quyền riêng.
- Security rule SQLConsole khác rule ticket.
- DB backend account hoặc network không đủ quyền.
- Ticket được duyệt nhưng execution stage còn scheduled/pending.
- SQL/engine không hỗ trợ statement hoặc bị lock/time out.

Điều tra audit và error details; không chỉnh lại approval rule để “bỏ qua kiểm soát” khi chưa rõ nguyên nhân.

## 27. Observability và báo cáo quản trị quyền

### 27.1. Dashboard governance cần những chỉ số gì?

| KPI | Ý nghĩa | Cách dùng |
|---|---|---|
| **Active standing prod grants** | Quyền dài hạn có nguy cơ lớn | Giảm theo owner và environment |
| **Expiring grants within 7 days** | Lên kế hoạch thu hồi/gia hạn | Không gia hạn tự động vô thời hạn |
| **JIT permission usage ratio** | Bao nhiêu access theo thời hạn | Phân biệt incident và thường xuyên |
| **Permission tickets: pending SLA** | Approval bottlenecks | Owner/DBA coverage và escalation |
| **High-risk SQL attempts blocked** | Control effectiveness | Test rule, điều tra intent |
| **High-risk SQL executed** | Những thao tác thực sự đã chạy | Change review và postcheck |
| **Sensitive plaintext views** | Nhu cầu hoặc rò rỉ PII | Alert theo unusual users/times |
| **Data export size/rows/user** | Data exfiltration indicator | Review watermark/retention |
| **Failed native logons** | Credential/network drift hoặc dò quyền | Kiểm tra DMS whitelist/TLS |
| **Operations without ticket correlation** | Bypass/rogue changes | Native DB audit cross-check |
| **Unused owners/permissions** | Access creep | Quarterly recertification |
| **Cost per DMS control mode** | FinOps | Xác định idle billable instances |

**Một số KPI không được DMS cung cấp sẵn** như dashboard mặc định; cần tổng hợp logs/reports qua các API/exports có quyền, theo khả năng và retention của tenant. Không bịa có một API cung cấp tất cả counters.

### 27.2. Cách chuẩn hóa audit event

Một bản ghi audit nội bộ có thể chuẩn hóa:

~~~json
{
  "schema": "example-audit-v1",
  "timestampUtc": "2026-11-29T10:42:11Z",
  "principal": "dms-user-support-demo",
  "instance": "rds-orders-prod",
  "resource": "orders.order_items",
  "action": "Query",
  "decision": "Allowed",
  "ticketId": "DEMO-ACCESS-4242",
  "sqlFingerprint": "SELECT order_id,status FROM ... WHERE ...",
  "rowCount": 20,
  "containsSensitiveData": false,
  "source": "DMS SQLConsole"
}
~~~

**Đây là JSON minh họa**, không phải schema log chuẩn hoặc kết quả thực từ DMS. Khi trích xuất audit thật, dùng các fields có sẵn và bảo vệ IP/username/database names theo nội quy; **không log SQL raw nếu có literal secrets/PII**.

### 27.3. Alert workflow

- **P0:** Export PII không được phép, role admin tăng đột ngột, thao tác trên payroll không có ticket.
- **P1:** High-risk DML bị chặn nhiều lần, abnormal large exports.
- **P2:** Permission expiry không đúng kỳ vọng, audit feed thiếu, masking regression.
- **P3:** Stale owner, orphaned users và invoice anomaly.

Alert có thể đến hệ giám sát/SLS/CloudMonitor/IM theo kiến trúc, nhưng phải phân tích **false positives** và quyền người nhận để không lộ dữ liệu nhạy cảm trong thông báo.

## 28. Chi phí DMS và FinOps

DMS **không chỉ có một SKU**; phí có thể tách **control mode**, **Sensitive Data Protection**, Data+AI và tính năng khác. Theo tài liệu **Billable Items (24/08/2026)**:

| Product/mode | Đơn giá tham khảo 2026 | Ghi chú |
|---|---:|---|
| **Flexible Management** | Miễn phí control mode | Giới hạn tính năng/audit |
| **Stable Change pay-as-you-go** | **USD 1/instance/day** | Theo số instances và duration đã mua |
| **Security Collaboration pay-as-you-go** | **USD 2/instance/day** | Custom governance/audit |
| **Sensitive Data Protection pay-as-you-go** | **USD 1,56/instance/day** | SKU riêng, có thể dùng với các modes khác |
| **Security Hosting** | Miễn phí theo FAQ 2026 | Không thay phí control mode/feature khác |
| **Subscription** | Bảng giá theo quota gói | Không dùng trực tiếp đơn giá paygo cho subscription |

**Các giá trên là snapshot công bố, không phải báo giá cho account**, chưa gồm taxes, credits, backend RDS/PolarDB, SLS hoặc các tài nguyên liên quan. DMS tài liệu 2026 mô tả pay-as-you-go/subscription **không hoán đổi deduction trực tiếp** giữa products có billing methods khác nhau; khi muốn đổi cần đọc unsubscription/re-purchase policy.

### 28.1. Ví dụ dự toán đơn giản

Doanh nghiệp quản lý:

- **8 instances** dùng Security Collaboration trong **30 ngày**.
- **3 instances** trong số đó cần thêm Sensitive Data Protection.
- Giả định tất cả dùng **pay-as-you-go**, không có discount/credit/tax.

\[
C_{\mathrm{collab}}=8\times30\times2=480\ \mathrm{USD}
\]

\[
C_{\mathrm{sensitive}}=3\times30\times1.56=140.40\ \mathrm{USD}
\]

\[
C_{\mathrm{DMS\ estimate}}=\boxed{620.40\ \mathrm{USD}}
\]

Đây chỉ là **giá DMS features theo mô hình giả định**; còn RDS instance compute/storage, backup/PITR, query network, data export storage/log retention, staffing và các sản phẩm khác. Với số lượng instances lớn hoặc usage dài hạn, so với **subscription plans/quota tiers** sẽ có kết quả khác.

### 28.2. Kiểm soát bill sau migration/onboarding

- Xem **DMS Order Management** theo control mode, instance count, period, product.
- Kiểm tra instance đã **Disabled/Abnormal** nhưng vẫn nằm trong quota tính tiền theo tài liệu pricing.
- Khi xóa DMS record, xác nhận **Delete** thực sự và consequences đối với audit/ownership.
- Đừng vì tối ưu phí mà hạ production từ Security Collaboration về Flexible nếu mất compliance controls.
- Tag instances/team, xác định chargeback cost center, kiểm tra paid Sensitive Data Protection còn cần trên những instances nào.
- So giá subscription/paygo theo **cùng horizon**, cộng nhân lực/ops và rủi ro dữ liệu.

### 28.3. TCO của quản trị dữ liệu

**Total Cost of Ownership (TCO)** không chỉ là khoản DMS trên hóa đơn: 

\[
TCO_{\mathrm{data\ governance}}=C_{\mathrm{DMS\ licensing}}+C_{\mathrm{DB\ native\ resources}}+C_{\mathrm{audit\ storage}}+C_{\mathrm{operations}}+C_{\mathrm{risk\ remediation}}
\]

Một policy không có audit/approval có thể rẻ hơn lúc mua, nhưng sự cố xuất dữ liệu trái phép hoặc UPDATE sai có thể khiến **chi phí điều tra và khôi phục** lớn hơn nhiều. Ngược lại, gắn Security Collaboration cho mọi sandbox không có nhu cầu thực cũng gây lãng phí. Tối ưu theo **risk classification, scope hệ thống, thời hạn và evidence phải lưu**, rồi so cùng một mức bảo vệ để không lấy phương án thiếu kiểm soát làm chuẩn giá.

## 29. Lab 1 — Thiết kế quyền DMS cho hệ thống đơn hàng

**Mục tiêu:** thiết kế permission matrix, approval path và time limits. Đây là bài **tabletop**, không tạo users hoặc cấp quyền thật.

### Bối cảnh

- `rds-orders-prod` có database `orders` và các bảng `orders`, `order_items`, `payments`, `customers`.
- `rds-orders-test` chứa test data không PII.
- Team có developer, support on-call, DBA, Security, finance analyst, auditor.
- Production yêu cầu 2 người duyệt mọi Change; cột `phone`, `address`, `payment_token` nhạy cảm.
- On-call cần điều tra 20 order IDs trong 2 giờ.
- Finance cần doanh thu aggregate theo ngày, không cần danh sách khách hàng.

### Phần A — Điền ma trận

| Persona | Resource | Quyền yêu cầu | Sensitive columns | Thời hạn | Approver |
|---|---|---|---|---|---|
| Developer | TEST `orders.order_items` | Query/Change | Không chứa PII | 7 ngày | Test Owner |
| Support on-call | PROD `orders.order_status` | Query | Masked | 2 giờ | Owner/DBA theo policy |
| Finance | PROD masked aggregate view | Query | Không cleartext | 30 ngày | Data Owner |
| DBA migration | PROD schema | Change qua ticket | N/A | Change window | Owner/DBA + change board |
| External vendor | TEST masked data | Query có thời hạn | Masked | 1 ngày | Security + Owner |
| Auditor | DMS audit reports | Audit view | Không raw PII | 7 ngày | Security |

Nhiệm vụ: chỉ ra tại sao **Instance-level Query** không phù hợp với on-call; tại sao **Export** không nên gắn cho finance nếu chỉ dashboard; khi nào cần explicit sensitive-column permission.

### Phần B — Trường hợp đặc biệt

1. Developer có `Query` nhưng tải được SQL result set: kiểm soát nào còn thiếu?
2. User có RAM Admin mà DMS Query denied: phải kiểm tra những lớp nào?
3. Finance analyst thấy bảng `payments` trên search dù không có quyền: metadata access control có giải quyết không?
4. Support đã hết hạn ticket 2 giờ nhưng native DB credential vẫn hoạt động: xử lý offboarding/secret/network thế nào?
5. Owner bị nghỉ việc, các ticket pending không ai duyệt: cần chuyển ownership ra sao?

### Tiêu chí đạt

- Chỉ rõ **DMS permission + DB native grant + network**.
- Không bỏ quên **query result set export loophole**.
- Thể hiện **Sensitive Data Protection và masking** đúng scope.
- Có expiry, revocation, owner và audit plan.
- Không yêu cầu RAM AdministratorAccess hoặc shared DB root để thao tác.

## 30. Lab 2 — Tabletop duyệt thay đổi SQL nguy cơ cao

**Mục tiêu:** thiết kế một Data Change ticket có đầy đủ điều kiện phòng lỗi, không thực thi DML.

### Bối cảnh

Một đơn hàng `order_id=1001` đang ở `PENDING` nhưng đã hoàn tất thanh toán. Cần sửa trạng thái sang `PAID` sau khi Payment Service và ledger xác minh. DBA đề xuất SQL Update.

### 30.1. Câu SELECT precheck an toàn

~~~sql
-- Chỉ được chạy trên môi trường LAB có bảng giả và quyền Query.
SELECT order_id, status, version, updated_at
FROM orders_lab.order_status
WHERE order_id = 1001
  AND status = 'PENDING'
LIMIT 2;
~~~

**Không thực hiện UPDATE từ bài học**. Với production, update còn cần xác minh liên kết payment transaction, lịch sử order events, concurrency/version và idempotency; một lệnh đổi status không thể thay quyết định nghiệp vụ đã được phê duyệt.

### 30.2. Mẫu change request

~~~yaml
# Mẫu review, KHÔNG phải payload API hay DMS security DSL chính thức.
ticket_type: "DATA_CHANGE"
business_case: "Sửa trạng thái order demo sau xác nhận payment"
target:
  environment: "STAGING"
  database: "orders_lab"
  table: "order_status"
expected_rows: 1
sql_review: "Required"
precheck: "SELECT by order_id/status/version"
transaction_policy: "Use approved DML transaction if supported"
roll_back_plan: "Capture prior row version and validated reverse action"
approval_chain:
  - "Data Owner"
  - "DBA"
execution_window_utc:
  start: "2026-11-29T11:00:00Z"
  end: "2026-11-29T11:15:00Z"
postcheck:
  - "affected_rows == 1"
  - "version increment / business invariant"
  - "payment ledger reconciliation"
  - "API p95/error rate within SLO"
~~~

### 30.3. Điều kiện Go/No-Go

| Check | Go nếu | No-Go nếu |
|---|---|---|
| Business validation | Ledger và order state khớp | Chưa biết payment thực sự thành công |
| SQL scope | Target đúng 1 order/tenant | WHERE thiếu/affected rows sai |
| Approval | Owner và DBA đã duyệt | Requester tự bypass approval |
| Backup/rollback | Phục hồi tested trên staging | Không có backup/PITR hoặc transaction rủi ro |
| Change window | Đúng giờ, on-call/monitoring ready | Đang có incident hoặc deployment xung đột |
| Post-check | DB + app invariants đúng | HTTP 500/error budget vượt |
| Audit | Ticket, actor, SQL fingerprint, evidence đủ | Không có traceability |

Nếu SQL UPDATE thực tế trả **affected_rows=0** (người khác đã sửa hoặc row không còn `PENDING`), không tự chạy lại với WHERE rộng hơn; dừng và đối chiếu business state.

## 31. Lab 3 — Điều tra quyền và audit theo giả lập

Một kiểm toán viên nhận thông tin:

~~~json
{
  "incident": "DEMO-PII-EXPORT",
  "eventTimeUtc": "2026-11-29T10:42:11Z",
  "user": "support-temp",
  "access": {
    "resource": "orders.customers",
    "permission": "Query",
    "validUntilUtc": "2026-11-29T11:00:00Z"
  },
  "observed": {
    "channel": "SQLConsole",
    "operation": "ResultSetExport",
    "rows": 2500,
    "containsPII": true
  }
}
~~~

Đây là **dữ liệu giả**, không phải DMS log chính thức. Hãy lập danh sách kiểm tra:

1. Query permission có hiệu lực tại thời điểm event?
2. Vì sao không có Export permission nhưng result set vẫn được tải?
3. SQLConsole security rule có cho result-set export không?
4. Cột PII được classify/mask chưa? Có sensitive-column grant không?
5. Có watermark hoặc download artifact audit không?
6. Ai duyệt access, là Owner hay DBA?
7. Có direct DB access ngoài DMS không?
8. Có cần revoke quyền, reset password, khóa endpoint hoặc gửi security incident?
9. Operation audit retention mode có đủ chứa mốc cần điều tra?
10. Có cách ngăn tái diễn mà không làm hỏng luồng support hợp lệ?

**Kết quả mong đợi:** timeline chính xác, nguyên nhân có bằng chứng, containment và remediation, không tự kết luận “DMS bị bypass” chỉ vì thiếu Export permission.

## 32. Troubleshooting theo triệu chứng

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Không đăng nhập DMS | RAM/SSO tenant mismatch hoặc user chưa register | Account, tenant, SSO, role |
| Không thấy instance | Metadata access control, tenant, instance chưa register | Owner/Admin và instance list |
| Không xin được quyền mới | User Access Control ngăn request | Permission policy và owner workflow |
| Chỉ có Instance-Login | Security Hosting disabled | Hosting status/control mode |
| Đã bật Hosting nhưng vẫn hỏi password | Hosting/connection chưa đúng hoặc user chưa có quyền | Connection status, dedicated DB account |
| Query permission granted nhưng SELECT denied | Sensitive column, native DB grant, expired TTL, rules | Ticket, role, DB error, SQL type |
| Change ticket approved nhưng không execute | Scheduled window, precheck fail, runtime/native SQL error | Ticket stage và execution logs |
| SQLConsole SELECT bị block | Security rules, row limit hoặc query risk | Rule checkpoint và explain |
| Export permission denied nhưng user tải result CSV | SQLConsole result set export khác Export ticket | SQLConsole export rule |
| DBA không thấy sensitive plaintext | Cột được xếp Medium/High và cần explicit privilege | Classification/column permissions |
| DMS masking đúng nhưng JDBC app đọc raw | App kết nối native DB ngoài DMS | Endpoint, native grants, app security |
| Row restrictions không hoạt động | Mode/hosting/engine không hỗ trợ | Feature matrix và permission scope |
| Permission quá hạn vẫn có thao tác | Native DB account ngoài DMS; credential cache; audit delay | Path, grants, host roles |
| RAM user thao tác ngoài kỳ vọng DMS | RAM verification fallback hoặc direct RDS access | RAM policies/DMS settings/network |
| Approval chờ vô hạn | Owner nghỉ/không gán; template sai | Owners, approver nodes, SLA |
| DMS SQL Review không có mandatory fix | Control mode/rule set chưa đúng hoặc rule Disabled | Review feature và rule enable |
| Data export file có raw PII | Masking feature không bật, wrong algorithm, approved plaintext | Ticket, field controls, watermarks |
| Operation logs chỉ thấy một ngày | Flexible Management/basic mode | Control mode/retention matrix |
| Missing SQL audit event | Đường thao tác ngoài DMS, event type unsupported, retention | Native DB audit, DMS logs |
| DMS không kết nối RDS | VPC/whitelist/SSL/DB account hoặc endpoint | DMS IP ranges, TLS, native grants |
| Billing DMS tăng sau onboarding | Stable/Security Collaboration instances + Sensitive Protection | DMS Order Management |
| Không có rollback cho DDL | Data Tracking chỉ track DML/feature constraints | RDS backup/PITR và restore drill |

**Luồng điều tra nhanh:** (1) identity & tenant → (2) instance/hosting/mode → (3) resource scope/TTL → (4) sensitive columns/metadata → (5) security rule & ticket state → (6) native DB permission/network → (7) audit/billing. Đừng sửa policy tenant-wide khi chưa biết điểm chặn thật.

## 33. Những ngộ nhận phổ biến

| Ngộ nhận | Thực tế |
|---|---|
| “Có RAM AdministratorAccess thì DMS Query/Change chắc chắn không bị kiểm soát.” | RAM, DMS roles, rules và DB native privileges là các lớp khác nhau. |
| “Security Hosting giống Security Collaboration.” | Hosting là tính năng đăng nhập/quản lý quyền; Collaboration là control mode có rules/approvals. |
| “Bật Hosting là DMS không cần DB account kỹ thuật.” | Password-free cho end users, backend connection vẫn cần quản lý. |
| “Flexible Management mặc định có row-level enterprise controls.” | Phụ thuộc mode/hosting/feature matrix. |
| “Owner của database luôn xem được mọi PII.” | Sensitive field restrictions có thể yêu cầu quyền riêng. |
| “Query permission cho phép UPDATE.” | Query/Change là quyền khác nhau. |
| “Có Change permission thì không cần phê duyệt.” | Security rules có thể bắt ticket/approval hoặc block. |
| “Export permission bị deny nghĩa không thể xuất dữ liệu từ SQLConsole.” | Result-set export có ngoại lệ, cần rule riêng. |
| “Masked trong DMS nghĩa JDBC direct cũng bị mask.” | Masking áp qua những access paths được hỗ trợ, không mặc định toàn DB. |
| “Metadata access control thay DB-level GRANT.” | Nó kiểm soát khả năng thấy/search resources trong DMS, không thay native grants. |
| “Approved ticket bảo đảm SQL luôn đúng.” | Cần precheck, business tests, affected rows và rollback. |
| “DMS rollback ticket thay backup.” | Không bảo vệ mọi DDL/truncation/corruption; cần PITR/restore. |
| “Data Tracking có lịch sử mọi SQL mãi mãi.” | Giới hạn DML, engine, binlog retention và mode. |
| “Mọi role admin trong RAM tự động là DMS admin vĩnh viễn.” | Cần kiểm tra tenant roles/auto-initialization và quản trị cụ thể. |
| “Audit log của DMS luôn ghi mọi JDBC statement.” | Direct DB clients thường cần native audit. |
| “DMS logs mặc định giữ ba năm mọi mode.” | Flexible khác paid modes, event types/retention riêng. |
| “Data watermark làm file xuất ra không chứa PII.” | Watermark truy dấu; masking/encryption khác nhau. |
| “Bật security rule mới là nó tự enforce.” | Rule có thể mặc định Disabled; phải kiểm tra enabled và precheck. |
| “Phân quyền table đã đủ cho multi-tenant SaaS.” | Cần row/tenant scoping trong app/native rules và negative tests. |
| “Tắt user trong DMS cũng vô hiệu mọi DB credentials khác.” | Native DB accounts và API keys cần offboarding riêng. |
| “Cho on-call Change toàn instance 15 phút là least privilege.” | Thời gian ngắn không thay giới hạn scope/SQL rules. |
| “DMS free vì Security Hosting free.” | Control mode và Sensitive Data Protection có SKU tính phí. |
| “Mất quyền Query sau khi ticket expire thì file CSV đã tải tự bị xóa.” | Revoke không thu hồi bản sao ngoài DMS; cần data lifecycle controls. |
| “Có 2 approvals nghĩa thay đổi không thể gây sự cố.” | Approval giảm rủi ro nhưng không thay business correctness và monitoring. |

## 34. Câu hỏi tự đánh giá

1. Data Management (DMS) làm gì, khác DTS, DBS và DAS ở điểm nào?
2. Vì sao DMS Query không thay database-native SELECT GRANT và VPC whitelist?
3. Ba control modes của DMS là gì? Khi nào chọn Security Collaboration?
4. Security Hosting khác Security Collaboration ra sao?
5. Khi Security Hosting tắt, quyền thao tác được xin thường chỉ ở mức nào?
6. Vì sao password-free logon trong DMS không nghĩa database engine bỏ authentication?
7. DMS Administrator khác DBA và Data Owner như thế nào?
8. Instance Owner, Database Owner và Table Owner có thể grant/revoke những gì?
9. Vì sao resource ownership không tự cho phép xem plaintext mọi sensitive column?
10. Query, Change, Export có semantics khác nhau thế nào?
11. Vì sao user không có Export permission vẫn có thể xuất SQL result set từ SQLConsole?
12. Metadata access control bảo vệ điều gì và áp dụng theo mode nào?
13. Khi quyền DMS bị từ chối nhưng RAM user vẫn có hành vi ngoài dự kiến, kiểm tra lớp nào?
14. Cần các thông tin nào trong một permission ticket chuẩn JIT?
15. Approval default ở Security Collaboration khác non-Security Collaboration ra sao?
16. Vì sao phải gắn resource owners trước khi áp approval template Owner→DBA?
17. Cách dùng time-limited permission để điều tra một production incident?
18. Tại sao Query SQL chỉ đọc cũng có thể ảnh hưởng performance/bảo mật?
19. SQL Review và security rules khác nhau trong mục đích nào?
20. Một rule mới đã tạo nhưng Disabled thì liệu có chặn SQL?
21. Data Change Ticket đi qua những giai đoạn nào trước khi thực thi?
22. Những trường hợp nào không thể dựa vào DMS rollback SQL để phục hồi?
23. Data Tracking phụ thuộc MySQL binlog retention như thế nào?
24. Có thể dùng Sensitive Data Protection khi chưa bật hoặc chưa classify column không?
25. Phân biệt Low/Medium/High classification và mức hiển thị masked/plaintext.
26. DMS masking có tự áp lên ứng dụng Spring Boot JDBC direct không?
27. Row permissions có đủ để bảo vệ multi-tenant SaaS khi app có native credential rộng không?
28. Vì sao cần tách DMS backend DB account và application DB account?
29. So sánh Operation Audit retention Flexible với Security Collaboration theo docs 2026.
30. Sensitive Data Audit có thể cho biết những metadata nào về export?
31. Data watermark và encryption giải quyết những nguy cơ gì khác nhau?
32. Với một UPDATE dự kiến 1 row nhưng precheck ra 200.000, Go hay No-Go?
33. User chuyển nhóm nhưng còn DMS owner và native DB grants: cần offboarding thế nào?
34. Nếu một company cần 8 instances Collaboration + 3 Sensitive Protection trong 30 ngày theo giá giả định, phí DMS feature ước tính bao nhiêu?
35. Vì sao cần security/FinOps review trước thay control mode production?
36. Khi nào DMS access request bị chặn dù user biết tên database?
37. Audit thấy 2.500 rows PII bị tải qua SQLConsole: cần kiểm tra những đường kiểm soát nào?
38. Làm sao chứng minh một policy đã được enforce bằng positive và negative tests?
39. Khi 3 năm retention DMS chưa đủ compliance, phải kiểm tra giải pháp archival nào?
40. Một proposal ghi “mọi developer có Query/Change production để tiện làm việc” có đáp ứng least privilege không?

## 35. Tài liệu Alibaba Cloud chính thức

Các nguồn dưới đây đã được đối chiếu từ tài liệu DMS 5.0 được công bố/cập nhật trong **năm 2026**. Trước production, kiểm tra **region, tenant, instance mode, Security Hosting, edition, feature availability và giao diện Console hiện hành**; bảng trong bài không phải giấy phép triển khai cấu hình.

1. [DMS — Control modes](https://www.alibabacloud.com/help/en/dms/product-overview/control-modes): Flexible Management, Stable Change, Security Collaboration và feature/billing matrix.
2. [DMS — Permissions](https://www.alibabacloud.com/help/en/dms/permissions/): resource-level Query/Change/Export, row/sensitive/metadata và RAM verification, 02/09/2026.
3. [DMS — Manage permissions](https://www.alibabacloud.com/help/en/dms/manage-permissions): ticket requests, validity, owner/DBA approvals, 22/07/2026.
4. [DMS — Manage permissions (getting started)](https://www.alibabacloud.com/help/en/dms/getting-started/manage-permissions-2): operation/owner/metadata permission categories.
5. [DMS — Security Hosting FAQ](https://www.alibabacloud.com/help/en/dms/support/security-hosting-faq): hosting vs Security Collaboration, password-free, expiration, 24/07/2026.
6. [DMS — DMS administrator](https://www.alibabacloud.com/help/en/dms/product-overview/dms-administrator): tenant admin responsibilities, 22/09/2026.
7. [DMS — User management](https://www.alibabacloud.com/help/en/dms/manage-users): users, role assignments, admin account minimum, 07/08/2026.
8. [DMS — Resource roles](https://www.alibabacloud.com/help/en/dms/product-overview/resource-roles): DBA, Instance/Database/Table Owner.
9. [DMS — Data Owner](https://www.alibabacloud.com/help/en/dms/product-overview/data-owner): grant/revoke và approval nodes.
10. [DMS — Metadata access control](https://www.alibabacloud.com/help/en/dms/getting-started/access-control): ngăn xem resource không có quyền.
11. [DMS — Register cloud database instance](https://www.alibabacloud.com/help/en/dms/getting-started/register-an-apsaradb-instance): supported types, private endpoint, dedicated DB account, 27/08/2026.
12. [DMS — Manage database accounts](https://www.alibabacloud.com/help/en/dms/manage-user-permissions-on-mysql-databases): native MySQL/PostgreSQL/MongoDB grants, 02/09/2026.
13. [DMS — Security rules management](https://www.alibabacloud.com/help/en/dms/manage-security-rules): rule sets, checkpoints, DSL, enablement, 02/06/2026.
14. [DMS — Security rules and approvals](https://www.alibabacloud.com/help/en/dms/product-overview/security-rules): nodes/templates, SQLConsole, export/change rules, 28/03/2026.
15. [DMS — SQL Review](https://www.alibabacloud.com/help/en/dms/sql-review): SQL risk and mandatory improvements.
16. [DMS — Regular data change](https://www.alibabacloud.com/help/en/dms/getting-started/change-data): precheck, approval, execution, rollback principles.
17. [DMS — Standard data change](https://www.alibabacloud.com/help/en/dms/change-regular-data): data change tickets, approval and rollback, 23/09/2026.
18. [DMS — Data Tracking](https://www.alibabacloud.com/help/en/dms/data-tracking): binlog-based MySQL DML analysis and retention, 27/08/2026.
19. [DMS — Data export security rules](https://www.alibabacloud.com/help/en/dms/data-export-1): risk/row/sensitive approvals, 20/06/2026.
20. [DMS — Export data](https://www.alibabacloud.com/help/en/dms/export-data-1): database and SQL result set ticket flows, watermark, formats.
21. [DMS — Field sensitivity levels](https://www.alibabacloud.com/help/en/dms/product-overview/field-security-level): Low/Medium/High, masked fields.
22. [DMS — Manage sensitive data](https://www.alibabacloud.com/help/en/dms/manage-sensitive-data): column classification/permissions/masking, 28/08/2026.
23. [DMS — Masking algorithms](https://www.alibabacloud.com/help/en/dms/create-a-data-masking-algorithm): masking via DMS SQLConsole/export/secure proxy.
24. [DMS — Sensitive data audit](https://www.alibabacloud.com/help/en/dms/audit-sensitive-data): operator/operation/task auditing.
25. [DMS — Ticket management](https://www.alibabacloud.com/help/en/dms/ticket-management-1): create/view/close requests.
26. [DMS — Global configuration](https://www.alibabacloud.com/help/en/dms/configuration-management): SQL/data change policy, forced rollback statements and configuration.
27. [DMS — Billable items & pricing](https://www.alibabacloud.com/help/en/dms/product-overview/pricing): control modes, Sensitive Data Protection, quota/subscription/paygo; 24/08/2026.
28. [DMS — Log on to a database](https://www.alibabacloud.com/help/en/dms/log-on-to-a-database-instance): authentication, security hosting, network/SSL troubleshooting.
29. [DMS — DMS policies](https://www.alibabacloud.com/help/en/dms/permission-policy): policy và permission templates (canary trong 2026), không giả định GA ở mọi account.
30. [DMS — Register cross-account instance](https://www.alibabacloud.com/help/en/dms/register-a-database-instance-that-is-owned-by-another-alibaba-cloud-account): centralized cross-account management.

**Kết luận:** **DMS không thay RAM, database GRANTs hay mạng**; nó bổ sung lớp **quản trị truy cập và thao tác dữ liệu tập trung**. Muốn vận hành an toàn phải phân biệt **Security Hosting vs Security Collaboration**, phân quyền đúng **resource + động từ Query/Change/Export + thời hạn**, dùng **owner/DBA/security approval**, bật **masking/row/metadata controls** khi thực sự hỗ trợ, ngăn **SQLConsole result-set export ngoài chính sách**, và kiểm tra **DMS audit lẫn native database audit**. Kết quả cuối cùng phải là hệ mà mỗi query, export hoặc thay đổi production đều có **người chịu trách nhiệm, mục đích, phạm vi, evidence và phương án ứng phó**, không chỉ là một danh sách tài khoản có quyền.
