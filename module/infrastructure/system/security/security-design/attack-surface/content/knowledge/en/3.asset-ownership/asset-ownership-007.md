# Database asset

Database là một tài sản quan trọng trong attack surface vì nó thường lưu trữ hoặc cung cấp dữ liệu cho các quy trình cốt lõi của tổ chức. Một database có thể chứa thông tin khách hàng, hồ sơ nhân viên, giao dịch, dữ liệu xác thực, cấu hình hệ thống hoặc dữ liệu vận hành. Nếu bị truy cập trái phép, dữ liệu có thể bị đọc, sửa, xóa hoặc dùng làm bàn đạp để tác động đến ứng dụng và dịch vụ khác.

Quản lý database như một tài sản bảo mật có nghĩa là biết database nào đang tồn tại, phục vụ mục đích gì, chứa loại dữ liệu nào, ai chịu trách nhiệm, được truy cập qua những đường nào, danh tính nào có quyền và nó phụ thuộc vào thành phần nào. Phạm vi này bao gồm database tự quản lý, dịch vụ database được quản lý trên cloud, data warehouse, database nhúng, cache có lưu dữ liệu, bản sao đọc, replica, snapshot, bản backup và các bản sao dữ liệu được tạo cho kiểm thử hoặc phân tích.

Chỉ ghi tên database hoặc địa chỉ máy chủ là chưa đủ. Cần liên kết database với ứng dụng sử dụng nó, danh tính truy cập, mạng, dữ liệu, cơ chế backup và chủ sở hữu. Những quan hệ đó giúp nhóm bảo mật đánh giá một database bị xâm nhập có thể ảnh hưởng đến hệ thống nào và chọn biện pháp gia cố phù hợp.

## 1. Database asset là gì?

Trong inventory, database asset là một đơn vị tài sản dữ liệu có định danh, chủ sở hữu, mục đích và ranh giới quản trị rõ ràng. Tùy kiến trúc, đơn vị đó có thể là một database logic, một instance, một cluster, một dịch vụ DBaaS hoặc một kho dữ liệu. Cần chọn cấp quản lý nhất quán để tránh vừa bỏ sót vừa tạo quá nhiều bản ghi trùng nhau.

Phân biệt một số đối tượng thường gặp:

- **Database service hoặc engine:** công nghệ và dịch vụ quản lý dữ liệu, chẳng hạn PostgreSQL, MySQL, SQL Server, Oracle, MongoDB, Redis hoặc dịch vụ database cloud.
- **Instance hoặc cluster:** tài nguyên triển khai có cấu hình, endpoint, mạng, phiên bản, danh tính và cơ chế vận hành riêng.
- **Database logic:** đơn vị dữ liệu có mục đích, schema, owner và quyền truy cập cụ thể bên trong instance hoặc cluster.
- **Schema, table, collection hoặc bucket dữ liệu:** cấu trúc lưu trữ chi tiết. Có thể được quản lý ở catalog hoặc data governance và liên kết về database asset cấp cao.
- **Replica và read replica:** bản sao phục vụ tính sẵn sàng hoặc đọc phân tải; có thể có endpoint, quyền và luồng dữ liệu riêng.
- **Backup, snapshot và bản export:** bản sao có thể chứa toàn bộ hoặc một phần dữ liệu gốc, do đó cũng cần được bảo vệ như tài sản dữ liệu.
- **Data warehouse, lakehouse và analytical store:** kho dữ liệu phục vụ phân tích, báo cáo hoặc huấn luyện mô hình; thường nhận dữ liệu từ nhiều hệ thống.
- **Cache và search index:** có thể lưu bản sao dữ liệu nhạy cảm hoặc token trong thời gian nhất định dù không được gọi là database chính.

Một cluster có thể chứa nhiều database logic với mức phân loại dữ liệu và owner khác nhau. Ngược lại, một database logic có thể được sao chép sang nhiều region hoặc môi trường. Inventory nên biểu diễn được quan hệ cha-con và các bản sao, đồng thời xác định rõ đâu là đơn vị chịu trách nhiệm cấu hình nền tảng, đâu là đơn vị chịu trách nhiệm nội dung dữ liệu.

## 2. Vì sao database cần được quản lý như tài sản trong attack surface?

Database thường nằm phía sau ứng dụng và không có giao diện công khai cho người dùng cuối, nhưng điều đó không làm nó tự động an toàn. Database có thể bị tiếp cận qua API, workload identity, mạng nội bộ, VPN, công cụ quản trị, pipeline, tài khoản nhà cung cấp hoặc một replica cấu hình sai.

Một số rủi ro thường bắt đầu từ những quan hệ ít được chú ý:

- Ứng dụng web bị xâm nhập và sử dụng quyền của service account để đọc dữ liệu vượt quá phạm vi cần thiết.
- Database được đánh dấu private nhưng có thể truy cập từ nhiều subnet hoặc workload không liên quan.
- Tài khoản quản trị dùng chung giữa môi trường phát triển và production.
- Snapshot hoặc bản backup được sao chép sang account khác nhưng không kế thừa chính sách bảo vệ phù hợp.
- Read replica có endpoint riêng, rule mạng rộng hoặc credential cũ vẫn còn hiệu lực.
- Pipeline migration có quyền DDL hoặc quyền quản trị cao hơn mức cần thiết và được kích hoạt từ quy trình build ít được bảo vệ.
- Dữ liệu production được sao chép sang môi trường thử nghiệm mà không che hoặc giảm định danh nhạy cảm.

Inventory database giúp trả lời những câu hỏi có ý nghĩa đối với bảo mật: dữ liệu nào sẽ bị ảnh hưởng nếu tài khoản này bị chiếm? Endpoint nào có thể đến database? Danh tính nào có quyền đọc, ghi, tạo user hoặc thay đổi cấu hình? Bản sao dữ liệu đang nằm ở đâu? Ai có thể phê duyệt và thực hiện thay đổi?

## 3. Phân loại các nhóm database cần kiểm kê

Hãy kiểm kê theo chức năng lưu trữ và luồng dữ liệu, không chỉ theo sản phẩm hoặc nhà cung cấp.

| Nhóm | Ví dụ | Điểm cần chú ý trong inventory |
|---|---|---|
| Database giao dịch | PostgreSQL, MySQL, SQL Server, Oracle | Dữ liệu nghiệp vụ, quyền đọc/ghi, endpoint ứng dụng và khả năng khôi phục |
| NoSQL và document store | MongoDB, DynamoDB, document database | Quyền theo collection/item, access policy và endpoint API |
| Key-value và cache | Redis, Memcached, managed cache | Token, session, dữ liệu tạm có thể nhạy cảm; thời hạn lưu và network exposure |
| Data warehouse | BigQuery, Snowflake, Redshift, Synapse | Dữ liệu tổng hợp từ nhiều nguồn, chia sẻ dataset và quyền truy vấn |
| Data lake và lakehouse | Object storage, Delta/Iceberg tables | Bucket/container, catalog, file dữ liệu, quyền theo prefix và bản sao |
| Search và analytics index | Elasticsearch, OpenSearch, search service | Nội dung được lập chỉ mục, endpoint, snapshot và quyền truy vấn |
| Time-series và telemetry store | Metrics, logs, traces, time-series DB | Log có thể chứa thông tin định danh, token hoặc dữ liệu vận hành nhạy cảm |
| Database nhúng hoặc cục bộ | SQLite, file database, local app store | Bản sao trong thiết bị, file chia sẻ, quyền hệ điều hành và backup |
| Replica và bản sao | Read replica, cross-region replica, CDC target | Luồng sao chép, độ trễ, quyền độc lập và mức bảo vệ dữ liệu |
| Backup và snapshot | Full backup, incremental backup, export | Quyền khôi phục, mã hóa, retention, vị trí và khả năng truy cập |

Đối với mỗi nhóm, xác định cách thu thập tài sản. Cloud control plane có thể phát hiện instance và snapshot; database catalog có thể cho biết database logic và schema; data catalog có thể cung cấp phân loại và lineage; hệ thống backup có thể liệt kê recovery point. Một nguồn không nhất thiết bao phủ tất cả các lớp.

## 4. Thông tin cần có trong database inventory

Một bản ghi hữu ích nên có định danh ổn định, thông tin vận hành và các thuộc tính bảo mật. Không cần mọi trường cho mọi loại database, nhưng các trường quan trọng phải có giá trị hoặc trạng thái chưa xác định kèm người xử lý.

| Nhóm thông tin | Trường gợi ý | Câu hỏi được trả lời |
|---|---|---|
| Định danh | Asset ID, tên, engine, loại tài sản, resource ID | Đây là database nào và được nhận diện ra sao? |
| Phân cấp | Ứng dụng cha, instance/cluster, database logic, schema | Nó thuộc dịch vụ hoặc sản phẩm nào? |
| Vị trí | Cloud account/project, region, VPC/VNet, subnet, môi trường | Database nằm ở đâu và trong ranh giới nào? |
| Endpoint | Hostname, port, giao thức, private/public endpoint | Thành phần nào có thể kết nối đến nó? |
| Trách nhiệm | Business owner, data owner, technical owner, DBA/operations | Ai quyết định mục đích và ai vận hành? |
| Dữ liệu | Phân loại, chủ thể dữ liệu, loại bản ghi, retention | Database chứa dữ liệu gì và nhạy cảm đến đâu? |
| Danh tính và quyền | User, role, service account, workload identity, quyền hiệu lực | Ai có thể đọc, ghi, quản trị hoặc cấp quyền? |
| Kiểm soát | Encryption, key reference, TLS, audit log, backup policy | Các biện pháp bảo vệ nào đang áp dụng? |
| Quan hệ | Ứng dụng, job, replica, backup, ETL, nhà cung cấp | Dữ liệu đến từ đâu và đi đến đâu? |
| Vòng đời | Trạng thái, phiên bản, ngày tạo, ngày rà soát, ngày ngừng | Database còn cần thiết và được hỗ trợ không? |
| Nguồn và độ mới | Discovery source, observed_at, lần đồng bộ gần nhất | Thông tin đến từ đâu và có còn mới không? |

Ví dụ bản ghi database production:

```yaml
asset_id: db-orders-prod-primary
name: Orders Primary Database
asset_type: managed_relational_database
engine: PostgreSQL
engine_version: "16"
parent_service: commerce-platform
environment: production
location:
  cloud_account: commerce-prod
  region: ap-southeast-1
  network: commerce-private-vpc
endpoint:
  hostname: orders-db.internal.example
  port: 5432
  exposure: private
ownership:
  business_owner: commerce-product
  data_owner: commerce-data
  technical_owner: commerce-platform
  operations_team: database-operations
data:
  classification: confidential
  categories:
    - customer_order
    - transaction_reference
identity:
  application_role: orders-service-role
  admin_role: database-operations-admin
protection:
  encryption_at_rest: enabled
  tls_in_transit: required
  audit_logging: enabled
  backup_policy: production-db-standard
dependencies:
  - orders-api-prod
  - orders-worker-prod
  - orders-read-replica
lifecycle_status: active
discovery:
  source: cloud-database-inventory
  observed_at: 2026-11-28T09:00:00Z
```

Các giá trị trong ví dụ chỉ minh họa. Không đưa mật khẩu, connection string có credential, private key hoặc token vào inventory. Nếu cần tham chiếu bí mật, chỉ lưu ID hoặc đường dẫn đến secret manager có kiểm soát truy cập.

## 5. Xác định owner của database và dữ liệu

Database thường nằm giữa trách nhiệm của nhiều nhóm. Nhóm nền tảng quản lý dịch vụ, DBA vận hành engine, nhóm ứng dụng sử dụng dữ liệu và đơn vị nghiệp vụ quyết định mục đích xử lý. Nếu chỉ có một trường `owner`, trách nhiệm có thể bị hiểu sai hoặc bị bỏ trống khi có sự cố.

Nên phân biệt các vai trò:

- **Business owner:** chịu trách nhiệm về mục đích nghiệp vụ, mức độ quan trọng và quyết định tiếp tục sử dụng database.
- **Data owner:** xác định mục đích xử lý, phân loại, quyền sử dụng, chia sẻ và yêu cầu lưu giữ dữ liệu.
- **Technical owner:** chịu trách nhiệm về kiến trúc, tích hợp, cấu hình kỹ thuật và thay đổi ứng dụng.
- **Database/platform owner:** quản lý engine, instance, phiên bản, cấu hình nền tảng, khả năng sẵn sàng và năng lực.
- **DBA hoặc operations owner:** thực hiện vận hành, backup, restore, giám sát, vá lỗi và xử lý sự cố theo quy trình.
- **Security contact:** phối hợp đánh giá quyền, exposure, audit và xử lý phát hiện bảo mật.

Một người hoặc nhóm có thể đảm nhiệm nhiều vai trò, nhưng inventory cần chỉ rõ trách nhiệm nào đang được giao. Với database dùng chung, xác định owner cấp dịch vụ và owner dữ liệu cho từng miền dữ liệu. Nhà cung cấp DBaaS có thể chịu trách nhiệm cho hạ tầng vật lý hoặc một phần control plane; tổ chức vẫn phải quản lý cấu hình, danh tính, dữ liệu, endpoint và quyền sử dụng theo mô hình trách nhiệm chung của dịch vụ.

Owner cần được xác định trước khi database được đưa vào production. Khi chuyển ứng dụng, chuyển dữ liệu, thay nhà cung cấp hoặc thay nhóm vận hành, inventory phải được cập nhật. Database không có owner cần được đưa vào hàng đợi xác minh và có đầu mối tạm thời để xử lý rủi ro trong lúc chờ xác nhận.

## 6. Phân loại dữ liệu và mức độ quan trọng

Mức rủi ro của database phụ thuộc lớn vào dữ liệu mà nó lưu trữ hoặc có thể truy cập. Cần ghi nhận dữ liệu trực tiếp trong database và dữ liệu có thể xuất hiện trong log, cache, replica, export hoặc backup.

Các nhóm dữ liệu có thể gồm:

- Dữ liệu công khai, không gây ảnh hưởng đáng kể nếu bị lộ.
- Dữ liệu nội bộ về hoạt động, cấu hình hoặc quy trình của tổ chức.
- Dữ liệu khách hàng, nhân viên, đối tác hoặc dữ liệu kinh doanh mật.
- Dữ liệu cá nhân, tài chính, thanh toán, định danh hoặc dữ liệu chịu yêu cầu pháp lý đặc thù.
- Bí mật xác thực, token, password hash, khóa hoặc thông tin có thể giúp truy cập hệ thống khác.

Áp dụng hệ thống phân loại dữ liệu của tổ chức và ghi nguồn xác nhận. Không tự suy luận rằng một database ít nhạy cảm chỉ vì tên của nó có từ `cache`, `test` hoặc `analytics`. Nếu chưa rõ nội dung, hãy ghi `unclassified` hoặc `unknown`, xác định người xác minh và hạn hoàn thành.

Ngoài phân loại dữ liệu, đánh giá mức độ quan trọng của database đối với hoạt động. Xem xét tác động khi mất tính bí mật, tính toàn vẹn hoặc tính sẵn sàng; thời gian gián đoạn chấp nhận được; khả năng khôi phục; phụ thuộc của dịch vụ và nghĩa vụ với khách hàng. Database giao dịch chính có thể cần mức bảo vệ và phục hồi cao hơn kho dữ liệu phân tích có thể tái tạo, dù kho phân tích vẫn chứa dữ liệu nhạy cảm.

## 7. Xác định endpoint và đường truy cập

Endpoint database là một phần của attack surface. Cần xác định mọi cách kết nối, không chỉ hostname chính được ghi trong tài liệu triển khai.

Những đường truy cập thường gặp gồm:

- Kết nối từ ứng dụng qua private network hoặc service endpoint.
- Kết nối quản trị từ VPN, bastion host, privileged access workstation hoặc công cụ DBA.
- Kết nối từ workload, job định kỳ, worker, ETL, BI hoặc data science notebook.
- Kết nối từ CI/CD để chạy migration hoặc kiểm tra dữ liệu.
- Kết nối replication, change data capture (CDC), backup và restore.
- Kết nối cross-account, cross-region, private link hoặc peering.
- Kết nối của nhà cung cấp hỗ trợ hoặc dịch vụ giám sát bên ngoài.

Với từng đường truy cập, ghi nguồn, đích, giao thức, port, danh tính, mục đích và quyền cần thiết. Kiểm tra cấu hình mạng thực tế như firewall, security group, route, network ACL, private endpoint và DNS. Một endpoint được gọi là private vẫn có thể mở rộng đến nhiều mạng hoặc workload hơn dự kiến.

Sơ đồ đơn giản cho một database phục vụ ứng dụng:

```mermaid
flowchart LR
    U[Người dùng] --> A[API Gateway]
    A --> S[Orders API]
    S -->|Workload identity và quyền ứng dụng| D[(Orders Database)]
    W[Orders Worker] -->|Role riêng, quyền giới hạn| D
    O[DBA qua đường quản trị] -->|MFA và phiên truy cập đặc quyền| D
    D --> R[(Read Replica)]
    D --> B[(Backup Storage)]
    D --> L[Audit Log]
```

Mỗi mũi tên cần có owner, cơ chế xác thực, quyền và mục đích. Ví dụ, API có thể cần quyền đọc và ghi một số bảng nghiệp vụ; worker chỉ cần cập nhật trạng thái xử lý; DBA có quyền quản trị nhưng truy cập qua phiên đặc quyền có ghi nhận. Replica và backup có thể có endpoint hoặc quyền riêng nên phải được kiểm kê độc lập hoặc liên kết thành tài sản con.

## 8. Kiểm kê danh tính và quyền database

Danh tính là một phần quan trọng của database asset. Một database có thể được bảo vệ bởi firewall chặt nhưng vẫn có rủi ro nếu credential bị lộ hoặc role được cấp quyền quá rộng.

Inventory nên liên kết các nhóm danh tính sau:

- Tài khoản ứng dụng và workload identity dùng trong runtime.
- Tài khoản người dùng, DBA, operator và tài khoản hỗ trợ.
- Role phục vụ migration, backup, replication, monitoring và ETL.
- Danh tính cloud hoặc service principal có quyền thay đổi cấu hình database.
- Tài khoản khẩn cấp (break-glass) và tài khoản nhà cung cấp.

Với từng danh tính, cần biết owner, mục đích, phương thức xác thực, thời hạn credential, nguồn cấp quyền và quyền hiệu lực. Phân biệt quyền trong hệ thống IAM cloud với quyền ở tầng database engine. Một role cloud có thể tạo hoặc khôi phục database; một database role có thể đọc hoặc sửa bảng. Hai lớp quyền này cần được rà soát riêng và cùng nhau.

Áp dụng nguyên tắc quyền tối thiểu:

- Dùng role riêng cho từng ứng dụng hoặc workload có nhu cầu khác nhau.
- Chỉ cấp quyền trên database, schema, table hoặc hành động cần thiết.
- Tách quyền đọc, ghi, migration, quản trị và backup khi phù hợp.
- Hạn chế tài khoản dùng chung và quyền quản trị thường trực.
- Ưu tiên danh tính workload hoặc cơ chế credential ngắn hạn khi nền tảng hỗ trợ.
- Thu hồi tài khoản và quyền khi ứng dụng, nhân sự hoặc nhà cung cấp không còn cần truy cập.
- Rà soát role membership, grant, ownership và quyền kế thừa định kỳ.

Không lưu secret trong inventory hoặc ticket. Khi credential cần thay đổi, ghi nhận quy trình xoay vòng và tham chiếu đến secret manager. Việc đổi mật khẩu mà không kiểm tra connection pool, job và replica có thể gây gián đoạn; cần phối hợp với owner và có kế hoạch xác minh sau thay đổi.

## 9. Bảo vệ database và các bản sao dữ liệu

Kiểm soát database cần bao phủ cấu hình, truy cập, dữ liệu, vận hành và khả năng phục hồi. Các yêu cầu cụ thể phụ thuộc engine, nền tảng và phân loại dữ liệu.

**Giảm phơi lộ mạng.** Ưu tiên private endpoint hoặc mạng riêng cho database không cần truy cập Internet. Chỉ cho phép nguồn kết nối cần thiết; hạn chế đường quản trị; kiểm tra IPv4/IPv6, route, peering và rule kế thừa. Không coi việc đổi port mặc định là biện pháp bảo vệ chính.

**Bảo vệ dữ liệu khi truyền và khi lưu.** Yêu cầu TLS cho kết nối phù hợp, xác minh chứng thư và cấu hình mã hóa lưu trữ theo chính sách. Xác định ai quản lý khóa, quyền sử dụng khóa, quy trình xoay vòng và ảnh hưởng khi khóa bị thu hồi. Mã hóa không thay thế kiểm soát truy cập và phân quyền ở tầng dữ liệu.

**Bảo vệ tài khoản và cấu hình.** Tắt tài khoản mặc định hoặc không dùng, loại bỏ quyền dư thừa, cấu hình xác thực mạnh, cập nhật engine và extension được hỗ trợ, giới hạn giao diện quản trị và kiểm soát thay đổi cấu hình. Đánh giá cấu hình theo baseline được tổ chức phê duyệt.

**Bảo vệ audit và giám sát.** Ghi nhận đăng nhập, thay đổi quyền, thay đổi cấu hình, thao tác quản trị và truy cập dữ liệu quan trọng theo khả năng của engine. Chuyển log đến nơi được bảo vệ, đồng bộ thời gian và giới hạn dữ liệu nhạy cảm xuất hiện trong log. Xác định ai xem log và thời gian lưu giữ.

**Bảo vệ backup, snapshot và replica.** Áp dụng mã hóa, quyền truy cập riêng, retention, vùng lưu trữ và kiểm soát xóa. Hạn chế ai có thể tạo, tải xuống, chia sẻ hoặc khôi phục bản sao. Backup thường chứa dữ liệu tương đương database nguồn nên phải được phân loại và bảo vệ tương xứng. Kiểm thử restore định kỳ để biết bản backup thực sự sử dụng được.

**Bảo vệ môi trường ngoài production.** Nếu dữ liệu production được sao chép sang development, staging hoặc phân tích, cần có phê duyệt, giới hạn truy cập, che hoặc giả danh dữ liệu khi phù hợp và thời hạn xóa rõ ràng. Không giả định môi trường thử nghiệm ít rủi ro nếu chứa dữ liệu thật.

## 10. Quản lý replica, backup và luồng dữ liệu

Một database thường có nhiều bản sao để đảm bảo sẵn sàng, khôi phục, phân tích hoặc chia sẻ. Mỗi bản sao có thể tạo ra một điểm truy cập và rủi ro riêng.

| Bản sao hoặc luồng | Cần ghi nhận | Rủi ro cần xem xét |
|---|---|---|
| Read replica | Region, endpoint, quyền đọc, nguồn replication | Endpoint bị mở rộng, quyền hoặc dữ liệu khác với primary |
| Cross-region replica | Region nguồn/đích, encryption key, network path | Yêu cầu lưu trú dữ liệu, quyền liên vùng và độ trễ đồng bộ |
| Backup và snapshot | Vị trí, retention, encryption, owner, quyền restore/delete | Rò rỉ bản sao, xóa trái phép hoặc không khôi phục được |
| Export và data dump | Nơi lưu file, người tạo, thời hạn, kênh truyền | File rời khỏi cơ chế kiểm soát database gốc |
| CDC và streaming | Topic, queue, consumer, credential và schema | Dữ liệu được chuyển tiếp đến hệ thống có mức bảo vệ khác |
| ETL/ELT và BI | Job, service account, dataset đích và lịch chạy | Quyền đọc rộng, dữ liệu tồn tại lâu ở kho phân tích |
| Cache và search index | TTL, endpoint, quyền, cơ chế xóa và đồng bộ | Dữ liệu nhạy cảm tồn tại sau khi bản ghi gốc đã xóa |

Hãy vẽ luồng dữ liệu từ nguồn đến đích, gồm cả các bản sao trung gian. Khi dữ liệu bị sửa hoặc xóa theo yêu cầu, xác định cơ chế lan truyền đến replica, cache, search index, export và backup; chính sách lưu giữ có thể yêu cầu xử lý khác nhau cho từng loại bản sao. Không hứa rằng xóa bản ghi ở database chính sẽ tự động xóa mọi bản sao.

## 11. Phân tích đường tấn công liên quan đến database

Đường tấn công mô tả cách một tác nhân có thể đi từ điểm tiếp cận đến dữ liệu hoặc quyền có giá trị thông qua một chuỗi quan hệ. Với database, cần xem xét cả điểm vào ứng dụng, danh tính, mạng, quyền database và các bản sao dữ liệu.

Ví dụ một chuỗi giả định:

```mermaid
flowchart TD
    A[API có thể truy cập từ Internet] --> B[Lỗi kiểm soát quyền hoặc xử lý đầu vào]
    B --> C[Quyền của workload bị lạm dụng]
    C --> D[Database role có quyền đọc quá rộng]
    D --> E[(Database chứa dữ liệu nhạy cảm)]
    E --> F[Nguy cơ truy cập dữ liệu ngoài phạm vi]
```

Sơ đồ là giả thuyết để phân tích, không khẳng định một API cụ thể có thể truy cập database theo cách đó. Khi đánh giá môi trường thật, xác minh từng bước bằng cấu hình, quyền hiệu lực, log và kiểm thử được phê duyệt.

Một số tình huống khác cần kiểm tra:

- Tài khoản quản trị bị chiếm và có thể tạo user mới, thay đổi audit hoặc export dữ liệu.
- Pipeline migration bị lạm dụng để chạy thay đổi schema hoặc truy cập dữ liệu production.
- Máy chủ ứng dụng bị xâm nhập và sử dụng credential của connection pool.
- Backup storage có policy rộng, cho phép danh tính ngoài nhóm database tải bản sao.
- Replica hoặc analytics store có quyền truy cập yếu hơn database chính nhưng chứa cùng dữ liệu.
- Tài khoản nhà cung cấp có quyền truy cập từ xa mà không có giới hạn thời gian hoặc giám sát phù hợp.

Với mỗi đường dẫn, ghi rõ bước đã xác minh, bước còn giả định, điều kiện tiên quyết, quyền cần có, dữ liệu đích và biện pháp có thể cắt đường dẫn. Ưu tiên giảm quyền và loại bỏ quan hệ không cần thiết ở những điểm có thể làm giảm nhiều đường tấn công cùng lúc.

## 12. Rà soát và kiểm thử database có phạm vi

Kiểm thử database cần có phạm vi, tài khoản, thời gian và giới hạn rõ ràng. Mục tiêu có thể là xác minh exposure, kiểm tra quyền, đánh giá cấu hình, rà soát backup hoặc xác nhận khả năng khôi phục.

Một kế hoạch kiểm thử nên xác định:

- Database, instance, cluster, endpoint, replica và môi trường nằm trong phạm vi.
- Tài khoản thử nghiệm, role được cấp và loại thao tác được phép.
- Dữ liệu thử nghiệm hoặc bản ghi không nhạy cảm dùng để xác minh.
- Giới hạn kết nối, truy vấn, tải, thời gian và cửa sổ kiểm thử.
- Các thao tác bị loại trừ như xóa dữ liệu, thay đổi schema production, failover hoặc restore ghi đè.
- Người liên hệ, điều kiện dừng, phương án khôi phục và cách báo cáo phát hiện.

Các hoạt động rà soát thường gồm:

1. Đối chiếu inventory với cloud control plane, database catalog, DNS và hệ thống backup.
2. Kiểm tra endpoint, firewall, route, private access và nguồn kết nối thực tế.
3. Rà soát user, role, grant, tài khoản không hoạt động và quyền quản trị.
4. Xác minh TLS, mã hóa lưu trữ, quản lý khóa, audit log và phiên bản engine.
5. Kiểm tra quyền backup, snapshot, replica, export và khả năng restore.
6. Dùng tài khoản thử nghiệm để xác minh quyền đọc/ghi theo đúng phạm vi được phê duyệt.
7. Xác minh lại sau khắc phục và cập nhật inventory cùng bằng chứng.

Tránh chạy truy vấn nặng hoặc quét có cường độ cao trên production khi chưa đánh giá tác động. Không dùng dữ liệu cá nhân hoặc bí mật thật làm bằng chứng nếu có thể chứng minh bằng dữ liệu thử nghiệm. Báo cáo nên ghi tài sản, cấu hình hoặc quyền liên quan, tác động, bằng chứng tối thiểu, owner và thời hạn khắc phục.

## 13. Vòng đời và thay đổi của database asset

Database có thể được tạo cùng ứng dụng, mở rộng khi tải tăng, di chuyển sang dịch vụ managed, tách thành nhiều database hoặc ngừng khi sản phẩm kết thúc. Inventory cần theo dõi những thay đổi này để tránh tài sản mồ côi.

| Giai đoạn | Việc cần làm | Cập nhật inventory |
|---|---|---|
| Thiết kế | Xác định mục đích, dữ liệu, phân loại, owner, engine và phụ thuộc | Bản ghi dự kiến, đánh giá rủi ro và owner |
| Provisioning | Ghi resource ID, endpoint, network, encryption, IAM và cấu hình | Bản ghi hoạt động cùng nguồn phát hiện |
| Vận hành | Theo dõi phiên bản, quyền, dữ liệu, backup, replica và log | Trạng thái và quan hệ được cập nhật |
| Thay đổi/migration | Đánh giá luồng dữ liệu, downtime, quyền và rollback | Lịch sử thay đổi, nguồn/đích và owner |
| Tách hoặc hợp nhất | Xác định database mới, dữ liệu chuyển, quyền và phụ thuộc | Quan hệ thay thế, bản sao và trạng thái tài sản cũ |
| Ngừng sử dụng | Xác nhận phụ thuộc, retention, export, backup, endpoint và credential | Trạng thái retired cùng bằng chứng xử lý |

Không xóa bản ghi inventory ngay khi instance bị xóa. Trước đó cần xác nhận dữ liệu và backup đã được xử lý theo chính sách, endpoint đã đóng, DNS đã cập nhật, credential và role đã thu hồi, job/replication đã dừng và ứng dụng không còn phụ thuộc. Lưu lịch sử tối thiểu để phục vụ điều tra và kiểm toán theo quy định của tổ chức.

Các thay đổi cần theo dõi gồm tạo endpoint mới, đổi public/private exposure, thêm user hoặc role đặc quyền, đổi encryption key, tắt audit, thay đổi retention, tạo snapshot, thêm replica, thay engine version và cấp quyền cross-account. Với Infrastructure as Code, đưa cấu hình database vào review và kiểm tra policy trước khi triển khai; với thay đổi thủ công, thu thập sự kiện audit từ nền tảng.

## 14. Tự động hóa discovery và giám sát

Inventory database cần kết hợp nhiều nguồn để phát hiện cả tài nguyên nền tảng lẫn nội dung logic. Một luồng tổng quát có thể như sau:

```mermaid
flowchart TD
    A[Cloud control plane] --> C[Thu thập database resources]
    B[Database catalog] --> D[Thu thập database và role metadata]
    E[Backup và data catalog] --> F[Thu thập bản sao và phân loại dữ liệu]
    C --> G[Chuẩn hóa và đối chiếu định danh]
    D --> G
    F --> G
    G --> H[Inventory database]
    H --> I[Liên kết owner, endpoint, identity và dependency]
    I --> J[Đánh giá rủi ro và phát cảnh báo]
    J --> K[Owner xác minh và khắc phục]
    K --> H
```

Các sự kiện nên theo dõi:

- Database, instance, cluster, endpoint, replica hoặc snapshot mới được tạo.
- Thay đổi exposure, firewall, route, DNS hoặc private endpoint.
- User, role, grant, service account hoặc trust relationship được thêm hay thay đổi.
- Audit log bị tắt, retention thay đổi hoặc encryption/key policy bị sửa.
- Backup thất bại, backup bị xóa, restore bất thường hoặc snapshot được chia sẻ.
- Engine hoặc extension hết hỗ trợ, cấu hình baseline bị drift.
- Owner thay đổi, tài sản mất kết nối với nguồn inventory hoặc không được rà soát đúng hạn.

Quyền của bộ thu thập inventory nên chỉ đọc và giới hạn trong phạm vi cần thiết. Nếu một nguồn không truy cập được, ghi trạng thái đồng bộ thất bại và thời điểm lỗi; không kết luận database đã bị xóa. Dùng quy tắc đối soát và xác minh owner trước khi đổi trạng thái hoặc loại bỏ bản ghi.

## 15. Ưu tiên rủi ro và chỉ số quản lý

Khi có nhiều database, ưu tiên theo khả năng tiếp cận, loại dữ liệu, quyền hiệu lực, mức quan trọng và khả năng phát hiện/khôi phục.

Những trường hợp thường cần xử lý sớm:

- Database chứa dữ liệu nhạy cảm có endpoint Internet hoặc nguồn truy cập rộng ngoài dự kiến.
- Tài khoản ứng dụng có quyền quản trị hoặc đọc toàn bộ database dù chỉ cần một số bảng.
- Database production không có owner hoặc chưa xác định được data classification.
- Backup, snapshot hoặc replica chứa dữ liệu nhạy cảm nhưng có policy truy cập không rõ ràng.
- Tài khoản đặc quyền không có MFA, credential sống lâu hoặc không có owner.
- Engine hết hỗ trợ, audit không hoạt động hoặc backup chưa từng được kiểm thử restore.
- Database thử nghiệm chứa dữ liệu production mà không có biện pháp giảm định danh và giới hạn truy cập.

Không nên xếp hạng chỉ dựa trên tên engine, số lượng bảng hoặc điểm của một lỗ hổng riêng lẻ. Hãy xem xét đường tấn công thực tế và hậu quả nếu dữ liệu bị lộ, sửa hoặc mất.

Các chỉ số có thể theo dõi:

| Chỉ số | Ý nghĩa |
|---|---|
| Tỷ lệ database có owner hợp lệ | Đo mức độ rõ ràng của trách nhiệm |
| Tỷ lệ database có phân loại dữ liệu | Đo khả năng đánh giá tác động |
| Tỷ lệ endpoint có exposure được xác minh | Đo khả năng hiểu bề mặt truy cập |
| Tỷ lệ database có quyền được rà soát | Đo mức độ kiểm soát danh tính |
| Tỷ lệ backup có restore test thành công | Đo khả năng phục hồi thực tế |
| Số database/backup có quyền public hoặc ngoài phạm vi | Theo dõi phơi lộ không mong muốn |
| Số tài khoản đặc quyền không owner hoặc quá hạn rà soát | Theo dõi rủi ro danh tính |
| Thời gian xử lý phát hiện nghiêm trọng | Đo hiệu quả khắc phục |
| Tỷ lệ database được đồng bộ inventory đúng hạn | Đo độ mới của danh mục |

Mỗi chỉ số cần định nghĩa rõ phạm vi, mẫu số, chu kỳ và nguồn dữ liệu. Ví dụ, tỷ lệ backup có restore test cần tính theo chính sách và nhóm backup có yêu cầu khôi phục; một bản backup chưa đến lịch kiểm thử không nên bị coi là thất bại nếu chưa có tiêu chí phù hợp.

## 16. Ví dụ thực hành: rà soát database đơn hàng trên cloud

Một nhóm bảo mật rà soát dịch vụ đơn hàng và phát hiện inventory chỉ có database primary. Khi đối chiếu cloud control plane và hệ thống backup, nhóm tìm thấy thêm read replica ở region khác, snapshot tự động và một export được dùng cho báo cáo. Các tài sản này chứa dữ liệu đơn hàng tương tự primary nhưng chưa có owner và phân loại riêng.

Nhóm tiếp tục kiểm tra quan hệ truy cập. API sử dụng một database role có quyền đọc/ghi nhiều schema; worker dùng chung credential; pipeline migration có role quản trị; nhóm báo cáo đọc từ replica. Snapshot được lưu trong một account backup riêng và có quyền restore cho một nhóm vận hành rộng hơn.

| Phát hiện | Ý nghĩa đối với attack surface | Hướng xử lý |
|---|---|---|
| Replica chưa có bản ghi inventory | Có endpoint và dữ liệu bản sao chưa được theo dõi | Tạo bản ghi con, ghi region, owner, endpoint và quyền |
| Snapshot nằm ở account backup | Dữ liệu production tồn tại ngoài account chính | Xác minh encryption, key, retention và quyền restore/delete |
| API và worker dùng chung role | Khó giới hạn tác động nếu một workload bị xâm nhập | Tách role theo chức năng và cấp quyền tối thiểu |
| Pipeline migration có quyền quản trị | Quy trình build có thể tác động trực tiếp database | Giới hạn người kích hoạt, phê duyệt và thời gian cấp quyền |
| Export báo cáo thiếu owner | Không rõ dữ liệu còn cần thiết hay thời hạn lưu | Xác minh data owner, mục đích và lịch xóa |

Sau khi owner xác nhận, nhóm tách role cho API và worker, giới hạn quyền migration theo phiên triển khai, bổ sung owner và phân loại cho replica/snapshot/export, rà soát quyền account backup và kiểm thử restore. Inventory được cập nhật với các quan hệ nguồn-đích để lần sau có thể nhận ra một bản sao mới hoặc một thay đổi quyền ngoài dự kiến.

## 17. Sai lầm thường gặp

- **Chỉ kiểm kê database primary:** bỏ sót replica, snapshot, backup, export, cache và kho phân tích.
- **Coi database private là an toàn:** bỏ qua các workload, VPN, peering và danh tính có thể truy cập từ bên trong.
- **Chỉ quản lý quyền ở cloud IAM:** không rà soát user, role, grant và quyền kế thừa trong database engine.
- **Dùng chung tài khoản ứng dụng:** làm tăng phạm vi ảnh hưởng và khó truy vết hành động.
- **Không phân loại dữ liệu:** không thể đánh giá đúng tác động của việc truy cập hoặc rò rỉ.
- **Không kiểm tra backup:** có thể có bản sao không mã hóa, không owner hoặc không thể restore.
- **Coi replica là bản sao vô hại:** replica có endpoint và quyền riêng, đồng thời có thể chứa dữ liệu đầy đủ.
- **Sao chép dữ liệu production sang test tùy tiện:** mở rộng nơi lưu dữ liệu nhạy cảm và người có thể truy cập.
- **Không cập nhật inventory sau migration hoặc decommission:** để lại endpoint, credential, export và phụ thuộc mồ côi.

## 18. Checklist quản lý database asset

- [ ] Đã kiểm kê database service, instance, cluster, database logic và các kho dữ liệu liên quan.
- [ ] Đã tìm replica, backup, snapshot, export, cache, search index và data warehouse có chứa bản sao dữ liệu.
- [ ] Mỗi tài sản quan trọng có định danh, vị trí, môi trường, engine/version và trạng thái vòng đời.
- [ ] Business owner, data owner, technical owner và operations owner đã được xác định.
- [ ] Dữ liệu đã được phân loại và mức độ quan trọng được xác nhận.
- [ ] Endpoint, port, giao thức, exposure và nguồn kết nối đã được ghi nhận.
- [ ] Danh tính và quyền ở cả lớp cloud IAM lẫn database engine đã được rà soát.
- [ ] Quyền ứng dụng, worker, migration, backup và quản trị được tách theo nhu cầu.
- [ ] TLS, encryption at rest, key management, audit log và baseline cấu hình đã được kiểm tra.
- [ ] Backup có owner, retention, quyền truy cập và bằng chứng kiểm thử restore.
- [ ] Luồng dữ liệu, replica, CDC, ETL và bản sao ngoài production đã được lập bản đồ.
- [ ] Kiểm thử database có phạm vi, tài khoản, giới hạn và điều kiện dừng rõ ràng.
- [ ] Thay đổi endpoint, IAM, backup, encryption và engine được giám sát.
- [ ] Quy trình ngừng database thu hồi endpoint, credential, quyền và xử lý dữ liệu/bản sao.

Quản lý database asset hiệu quả đòi hỏi nhìn database cùng dữ liệu, danh tính, endpoint, bản sao và quan hệ phụ thuộc của nó. Khi inventory phản ánh được các thành phần đó và gắn với owner chịu trách nhiệm, tổ chức có thể ưu tiên bảo vệ đúng dữ liệu, giới hạn đường truy cập và phát hiện sớm những thay đổi làm tăng attack surface.
