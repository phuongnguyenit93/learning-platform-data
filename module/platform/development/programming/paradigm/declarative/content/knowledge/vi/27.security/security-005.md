# Quyền tối thiểu cho đọc dữ liệu, ghi dữ liệu và quản lý tài nguyên

Một chương trình khai báo có thể mô tả một query, một phép biến đổi, một tập luật hoặc trạng thái tài nguyên mong muốn. Nhưng khả năng diễn đạt một thao tác không đồng nghĩa với quyền được thực hiện thao tác đó. Engine cần xác định ai đang yêu cầu, tài nguyên nào bị tác động, hành động nào được phép và phạm vi dữ liệu nào được nhìn thấy.

Nguyên tắc quyền tối thiểu (least privilege) yêu cầu mỗi người dùng, service, connector và thành phần runtime chỉ nhận những quyền cần cho nhiệm vụ cụ thể, trong phạm vi và thời gian cần thiết. Một thành phần chỉ đọc báo cáo không cần quyền sửa bảng nguồn; một worker chỉ cập nhật trạng thái đơn hàng không cần quyền xóa schema; một controller quản lý một namespace không cần quyền quản trị toàn cluster.

Trong hệ thống khai báo, ranh giới này đặc biệt quan trọng vì một mô tả ngắn có thể kích hoạt nhiều thao tác bên dưới. Một câu query có thể đọc nhiều bảng; một DSL có thể gọi function; một desired-state document có thể khiến controller tạo, sửa hoặc xóa tài nguyên. Nếu chỉ kiểm tra quyền ở giao diện hoặc ở bước parse, engine có thể bị lợi dụng để truy cập dữ liệu ngoài phạm vi hoặc thực hiện side effect vượt quyền.

Bài học này xây dựng mô hình quyền cho đọc dữ liệu, ghi dữ liệu và quản lý tài nguyên; áp dụng vào SQL, Java Stream, logic/constraint, DSL và desired-state controller; đồng thời trình bày cách kiểm thử, audit và vận hành chính sách quyền.

## 1. Nguyên tắc quyền tối thiểu

Least privilege là cách cấp quyền theo nhu cầu thực tế thay vì cấp sẵn quyền rộng rồi trông chờ code chỉ dùng phần cần thiết.

Một chính sách quyền cần trả lời bốn câu hỏi:

1. **Principal:** Ai hoặc thành phần nào đang yêu cầu?
2. **Action:** Yêu cầu đọc, ghi, thực thi, tạo, sửa, xóa hay quản trị?
3. **Resource:** Tài nguyên cụ thể nào bị truy cập?
4. **Scope/condition:** Quyền áp dụng ở tenant, namespace, hàng, cột, thời gian hoặc điều kiện nào?

Ví dụ:

~~~text
principal: reporting-service
action: read
resource: reporting.orders
scope:
  columns: [order_id, created_at, total]
  tenant: tenant-42
  environment: production
~~~

Chính sách này cho phép service đọc một số cột của bảng báo cáo trong phạm vi tenant đã xác định. Nó không tự cấp quyền đọc toàn bộ schema, sửa đơn hàng hoặc tạo bảng.

### Các nguyên tắc cần giữ

- **Deny by default:** nếu không có quyền được cấp rõ ràng thì từ chối.
- **Grant cụ thể:** cấp theo action và resource, tránh wildcard rộng.
- **Scope hẹp:** giới hạn theo tenant, namespace, row, column hoặc project.
- **Tách nhiệm vụ:** đọc dữ liệu, ghi dữ liệu và quản trị có thể thuộc các principal khác nhau.
- **Quyền có thời hạn:** quyền tạm thời cần hết hạn hoặc được thu hồi sau công việc.
- **Không tin input từ client:** tenant, role hoặc resource scope phải được xác thực từ nguồn đáng tin.
- **Kiểm tra tại điểm thực thi:** authorization phải được áp dụng trước khi dữ liệu hoặc side effect được truy cập.
- **Có thể giải thích và audit:** quyết định allow/deny cần có policy version và lý do đủ để điều tra.

Quyền tối thiểu không có nghĩa là chia quyền thành hàng nghìn mảnh khó quản lý. Mục tiêu là tạo các role và policy có ranh giới rõ, dễ xem xét và dễ thu hồi.

## 2. Authentication và authorization

Hai khái niệm này giải quyết hai vấn đề khác nhau:

- **Authentication:** xác minh danh tính của principal.
- **Authorization:** quyết định principal đó được làm gì trên tài nguyên nào.

Đăng nhập thành công không có nghĩa người dùng được đọc mọi bảng. Một service có certificate hợp lệ vẫn chỉ được phép gọi những API mà identity của nó được cấp.

### Các loại principal

| Principal | Ví dụ | Quyền thường cần |
|---|---|---|
| Human user | Analyst, developer, operator | Đọc báo cáo, chạy query, quản trị trong phạm vi vai trò |
| Application identity | Backend API | Đọc/ghi dữ liệu nghiệp vụ qua service |
| Connector identity | Database connector | Đọc đúng schema/table cần thiết |
| Worker identity | Job hoặc stream processor | Đọc input, ghi output đã chỉ định |
| Controller identity | Desired-state reconciler | Đọc và cập nhật resource trong namespace được quản lý |
| Administrator | DBA hoặc platform operator | DDL, policy, role và resource administration |

Không nên dùng một tài khoản dùng chung cho người dùng, API, connector và controller. Khi tất cả cùng dùng một credential, audit khó xác định ai thực hiện thao tác và một thành phần bị xâm nhập có thể dùng toàn bộ quyền của các thành phần khác.

### Service identity riêng

Mỗi workload nên có identity riêng hoặc một identity theo nhóm có ranh giới rõ. Credential nên được cấp qua secret manager, workload identity hoặc cơ chế xác thực của nền tảng; tránh nhúng password/token vào source code, DSL, YAML hoặc plan cache.

Identity cần có lifecycle: tạo, rotate, thu hồi, phát hiện credential hết hạn và xử lý khi service bị xóa.

## 3. Mô hình authorization: principal, action và resource

Một quyết định authorization có thể được biểu diễn:

~~~text
authorize(principal, action, resource, context) -> allow | deny
~~~

Context có thể chứa tenant đã xác thực, môi trường, thời gian, request purpose, data classification và trạng thái phê duyệt.

### Action phải được phân biệt

Các action thường gặp:

- discover/list metadata.
- read/query/execute.
- insert/create data.
- update/patch.
- delete.
- execute function/procedure.
- create/alter/drop schema hoặc resource.
- grant/revoke permission.
- administer connection, secret, quota hoặc policy.

Không gộp tất cả thành quyền access. Có thể một principal được đọc bảng nhưng không được xem metadata nhạy cảm; được cập nhật một cột nhưng không được xóa record; được tạo job nhưng không được sửa cluster.

### Resource có nhiều cấp

Resource có thể là:

- Database, schema, table, view, column, row.
- Object storage bucket, folder, object.
- API, endpoint, method, record.
- Stream, topic, consumer group, partition.
- DSL function, module, package hoặc execution plan.
- Cluster, namespace, workload, secret, quota.

Policy cần nêu rõ kế thừa quyền từ cấp cha xuống cấp con. Một quyền trên database không nên vô tình cấp toàn bộ quyền DDL nếu mục tiêu chỉ là kết nối và đọc một schema.

## 4. RBAC, ABAC và quyền theo capability

### Role-Based Access Control (RBAC)

RBAC gán permission cho role, sau đó gán role cho principal.

Ví dụ:

~~~text
role: report_reader
  - read reporting.daily_sales
  - read reporting.region_summary

role: order_writer
  - read sales.orders
  - update sales.orders.status

role: schema_admin
  - create/alter/drop objects in staging
~~~

RBAC dễ quản lý khi các nhóm nhiệm vụ tương đối ổn định. Cần tránh tạo một role tổng hợp quá rộng chỉ để giải quyết nhanh một request.

### Attribute-Based Access Control (ABAC)

ABAC quyết định theo thuộc tính principal, resource và context:

~~~text
allow read if
  principal.department == resource.owner_department
  AND principal.clearance >= resource.classification
  AND context.environment == "production"
~~~

ABAC hữu ích cho tenant, data classification, region hoặc thời gian. Tuy nhiên, policy phức tạp cần được test kỹ và có công cụ giải thích quyết định.

### Capability-based access

Capability là một quyền cụ thể được trao qua handle/token giới hạn phạm vi. Ví dụ worker nhận handle chỉ đọc một object hoặc chỉ cập nhật một resource đã được controller cấp.

Capability giảm phụ thuộc vào quyền toàn cục, nhưng token phải khó đoán, có scope, expiration, audience và khả năng revoke phù hợp. Không ghi capability vào log hoặc đưa nó vào DSL source.

### Kết hợp mô hình

Một hệ thống có thể dùng RBAC để xác định nhóm nhiệm vụ, ABAC để giới hạn tenant/classification và capability để trao quyền tạm thời cho một operation. Dù chọn mô hình nào, policy vẫn cần deny-by-default và được áp dụng tại runtime.

## 5. Quyền đọc dữ liệu

Quyền đọc không chỉ là quyền SELECT trên một bảng. Một query có thể truy cập schema, metadata, view, function, sequence, external source và dữ liệu qua connector.

### Tách quyền khám phá metadata và đọc nội dung

Một analyst có thể cần xem tên view và schema để viết báo cáo nhưng không cần đọc bảng chứa thông tin định danh. Một service có thể cần biết schema để map field nhưng không cần quyền liệt kê toàn bộ database.

Hãy xác định riêng:

- Quyền list database/schema/table.
- Quyền xem column name, type và comment.
- Quyền đọc row data.
- Quyền đọc sensitive column.
- Quyền xem query history hoặc execution plan.
- Quyền gọi function có thể truy cập dữ liệu.

Metadata cũng có thể nhạy cảm: tên bảng, tên khách hàng, cấu trúc nội bộ và query history có thể tiết lộ thông tin.

### Column-level access

Nếu báo cáo chỉ cần order_id, created_at và total, connector chỉ nên được cấp các cột đó. Không cấp SELECT toàn bảng nếu có cột chứa email, địa chỉ hoặc token mà service không cần.

### Row-level access

Row-level security giới hạn record mà principal được đọc, ví dụ theo tenant hoặc vùng quản lý. Predicate phải dựa trên tenant/principal đã xác thực; không tin một tenant_id tùy ý do client gửi.

### Views và derived data

View có thể cung cấp một bề mặt đọc đã giới hạn cột và row. Cần kiểm tra security mode của view và quyền thực thi underlying object theo database cụ thể. Một view có quyền owner/definer có thể hoạt động với quyền của owner; nếu cấu hình sai, nó có thể trở thành đường vòng vượt quyền.

Stored procedure và function cũng cần quyền EXECUTE riêng. Đặc biệt, routine chạy với quyền definer có thể truy cập dữ liệu mà caller không được đọc trực tiếp. Giới hạn input, schema resolution, dynamic SQL và resource mà routine được phép dùng; tránh cho caller truyền tên object tùy ý vào routine đặc quyền.

### Không suy ra quyền từ việc query hợp lệ

Parser và type checker chỉ xác nhận cú pháp, tên và kiểu. Chúng không chứng minh principal có quyền đọc tất cả nguồn mà plan tham chiếu. Authorization cần chạy sau khi resource được resolve và trước khi executor mở connector.

## 6. Quyền ghi dữ liệu

Quyền ghi thường có tác động lớn hơn quyền đọc vì nó thay đổi trạng thái và có thể gây mất dữ liệu.

Hãy phân biệt:

- Insert record mới.
- Update field được phép.
- Delete record.
- Upsert/merge.
- Bulk load.
- Execute stored procedure hoặc function có side effect.
- Ghi output vào topic, file hoặc object storage.

### Giới hạn theo cột

Một service chỉ cập nhật status của order không cần quyền thay đổi customer_id, total hoặc created_at. Cấp update theo cột giúp giảm tác động nếu query hoặc service bị khai thác.

### Giới hạn theo hàng

Nếu service quản lý tenant-42, mọi write phải được ràng buộc vào tenant đó. Kiểm tra tenant trong application code là chưa đủ nếu query có thể bỏ qua predicate hoặc dùng connector khác. Dùng database policy/row-level security hoặc một data access layer có enforcement tập trung.

### Delete cần chính sách rõ

Quyền delete nên được tách khỏi update. Có thể yêu cầu soft delete, retention window, approval hoặc chỉ cho phép xóa trong staging. Một bulk delete không có predicate giới hạn có thể gây thiệt hại lớn.

### Transaction và atomicity

Authorization cần áp dụng cho toàn bộ thao tác trong transaction. Nếu một statement trong transaction bị từ chối, engine phải xử lý transaction theo contract và không để một phần side effect ngoài dự kiến.

Không giả định transaction database bao phủ HTTP API, file storage và message broker. Workflow đa hệ thống cần có idempotency, outbox/saga hoặc compensation phù hợp.

## 7. Quyền quản lý tài nguyên

Resource administration là nhóm quyền có thể thay đổi cấu trúc, khả năng truy cập hoặc chi phí vận hành của cả hệ thống.

Các thao tác cần được phân biệt:

- Create/alter/drop database, schema, table, view, index.
- Tạo/sửa/xóa stream, topic, consumer group.
- Tạo job, schedule hoặc pipeline.
- Thay đổi cluster, namespace, node pool hoặc workload.
- Quản lý connection, credential và secret.
- Cấp/thu hồi role và permission.
- Thay đổi quota, resource limit hoặc network policy.
- Sửa policy, admission rule hoặc controller configuration.

Một query writer không cần quyền DDL. Một pipeline deployer không cần quyền cấp role. Một controller chỉ quản lý resource trong namespace A không cần quyền xóa namespace B.

### Tách nhiệm vụ quản trị

| Vai trò | Nhiệm vụ | Quyền nên có |
|---|---|---|
| Data reader | Báo cáo, phân tích | SELECT trên view/bảng được chỉ định |
| Data writer | Cập nhật nghiệp vụ | INSERT/UPDATE cụ thể, không DDL |
| Job operator | Chạy job đã khai báo | Submit/cancel job trong project |
| Resource operator | Quản lý workload trong scope | Create/update/delete resource được chỉ định |
| Security administrator | Quản lý identity và policy | Grant/revoke, secret, policy |
| Database administrator | Schema và storage | DDL/maintenance theo phạm vi |

Trong môi trường nhỏ, một người có thể giữ nhiều role, nhưng việc kích hoạt quyền nhạy cảm nên có kiểm soát và audit.

## 8. Ví dụ phân quyền SQL

Ví dụ dưới đây minh họa PostgreSQL-style role grant. Cú pháp và chi tiết default privilege cần xác nhận theo phiên bản database đang sử dụng.

~~~sql
CREATE ROLE report_reader NOLOGIN;

GRANT CONNECT ON DATABASE analytics TO report_reader;
GRANT USAGE ON SCHEMA reporting TO report_reader;

GRANT SELECT (order_id, created_at, total)
ON TABLE reporting.orders
TO report_reader;
~~~

Role này có quyền đọc các cột được liệt kê. Nó không có quyền update hoặc drop table.

Một role writer riêng:

~~~sql
CREATE ROLE order_status_writer NOLOGIN;

GRANT CONNECT ON DATABASE sales TO order_status_writer;
GRANT USAGE ON SCHEMA sales TO order_status_writer;
GRANT SELECT (order_id, status, tenant_id)
ON TABLE sales.orders
TO order_status_writer;

GRANT UPDATE (status)
ON TABLE sales.orders
TO order_status_writer;
~~~

Đây mới là quyền theo cột. Nếu cần giới hạn row theo tenant, cần policy bổ sung và đảm bảo tenant context đến từ nguồn đáng tin.

### Không cấp quyền quản trị mặc định

Tránh grant ALL PRIVILEGES trên database/schema cho role ứng dụng chỉ để query chạy được. Không dùng superuser hoặc database owner làm credential runtime của service.

Kiểm tra quyền được kế thừa từ role membership, PUBLIC, default privileges, schema owner và function execution. Một grant hẹp ở một bảng không có ý nghĩa nếu principal nhận quyền rộng qua role khác.

## 9. Authorization trong query engine

Query engine thường có nhiều giai đoạn:

~~~mermaid
flowchart TD
    A[Request + authenticated principal] --> B[Parse DSL / SQL]
    B --> C[Resolve names and resources]
    C --> D[Build logical plan]
    D --> E[Authorize plan and scopes]
    E -->|Allowed| F[Optimize and plan]
    E -->|Denied| X[Reject with audit event]
    F --> G[Executor]
    G --> H[Connector authorization / data source]
    H --> I[Read or write data]
~~~

Authorization cần biết plan thực sự tham chiếu resource nào. Kiểm tra ở parser là quá sớm vì tên có thể chưa được resolve; chỉ kiểm tra trong connector là quá muộn nếu engine đã lộ metadata hoặc thực hiện side effect trước đó.

### Authorize toàn bộ plan

Engine cần duyệt tất cả source, sink, function và resource trong plan. Nếu một query join ba bảng mà principal chỉ được đọc hai bảng, toàn bộ query phải bị từ chối hoặc được rewrite theo policy rõ ràng.

Không được âm thầm bỏ nguồn bị cấm rồi trả kết quả thiếu mà không thông báo, vì điều đó có thể tạo ra kết quả sai và che giấu vi phạm quyền.

Optimizer có thể inline view, mở rộng function, pushdown predicate hoặc thay connector. Vì vậy, engine cần bảo đảm mọi rewrite giữ nguyên security scope và provenance của resource. Có thể kiểm tra lại physical plan sau tối ưu hoặc chỉ cho phép rewrite đã được chứng minh bảo toàn authorization. Việc authorize một logical plan rồi mặc nhiên tin mọi physical rewrite là chưa đủ.

### Re-check tại connector

Connector nên dùng service identity có quyền tối thiểu ở backend. Authorization của engine và permission của backend là hai lớp bổ sung:

- Engine kiểm tra quyền theo principal cuối cùng và policy của ứng dụng.
- Backend kiểm tra credential connector có quyền truy cập resource được yêu cầu.

Nếu connector dùng một tài khoản rất rộng, engine phải là reference monitor đáng tin cậy và mọi đường truy cập đều phải đi qua nó. Một endpoint phụ, debug console hoặc connector khác có thể vô tình bỏ qua enforcement.

## 10. Java Stream không tự tạo ranh giới bảo mật

Java Stream mô tả các phép biến đổi trên dữ liệu mà chương trình đã lấy được. filter, map và collect không thay thế authorization.

Ví dụ:

~~~java
List<OrderView> visibleOrders = orderRepository
    .findByTenantId(authenticatedTenantId)
    .stream()
    .map(order -> new OrderView(
        order.id(),
        order.createdAt(),
        order.total()
    ))
    .toList();
~~~

Trong ví dụ này:

- authenticatedTenantId phải lấy từ principal đã xác thực.
- Repository phải thực hiện tenant restriction ở data access boundary.
- OrderView chỉ chứa field mà caller được phép thấy.
- Query backend vẫn cần credential và policy giới hạn phù hợp.

### Filter ở memory không đủ

Không nên đọc toàn bộ bảng rồi filter tenant trong Stream. Dữ liệu ngoài phạm vi đã được đưa vào process, có thể xuất hiện trong heap dump, log, exception hoặc side channel.

Đẩy predicate xuống database có thể giảm dữ liệu đọc, nhưng authorization phải được enforce bởi backend hoặc data access layer đáng tin; predicate do client truyền không phải security boundary.

### Projection giảm dữ liệu nhạy cảm

Map entity sang DTO chỉ chứa field được phép là data minimization. Không trả toàn bộ entity rồi trông chờ UI ẩn cột. Cần đảm bảo serializer, debug output và exception không vô tình xuất thêm field.

## 11. Quyền trong logic engine và constraint solver

Fact, rule và constraint có thể chứa thông tin nhạy cảm. Một user có thể được phép chạy rule trên một tập fact nhưng không được xem toàn bộ fact hoặc model nội bộ.

### Tách quyền đọc fact và thực thi rule

Một principal có thể:

- Được evaluate rule trên một namespace fact.
- Không được enumerate toàn bộ fact.
- Chỉ được xem kết quả đã được aggregate hoặc redact.
- Không được sửa rule production.
- Không được nạp fact từ nguồn khác.

### Rule có thể tạo side effect

Nếu rule engine hỗ trợ action như gửi message, gọi API hoặc cập nhật record, quyền evaluate và quyền thực thi action cần tách biệt. Một rule không nên tự nhận quyền cao hơn principal khởi chạy nó.

### Constraint model và kết quả

Model có thể tiết lộ dữ liệu nhân sự, lịch vận hành hoặc giới hạn tài nguyên. Cần giới hạn:

- Ai được xem biến/domain/constraint.
- Ai được submit instance.
- Ai được đọc solution witness.
- Ai được enumerate tất cả nghiệm.
- Ai được sửa model hoặc solver configuration.

Việc enumerate nhiều nghiệm có thể tiêu tốn CPU/memory và làm lộ thông tin qua tập nghiệm. Authorization và resource budget cần được áp dụng cả cho thao tác này.

## 12. Bảo mật DSL và function

DSL có thể cung cấp một tập từ vựng hạn chế để người dùng mô tả query hoặc desired state. Nhưng DSL không tự an toàn chỉ vì nó không phải ngôn ngữ lập trình tổng quát.

### Allowlist function và operator

Chỉ expose function cần thiết:

- Hàm thuần tính toán.
- Hàm đọc dữ liệu từ source đã được authorize.
- Hàm ghi dữ liệu chỉ khi principal có write permission.
- Hàm quản trị chỉ trong môi trường/role được phép.

Không cho DSL gọi tùy ý reflection, filesystem, shell, class loading hoặc network nếu không có use case và sandbox phù hợp.

### Kiểm tra quyền sau name resolution

Function name phải được resolve thành function identity có owner, capability và resource dependency rõ. Không quyết định quyền dựa trên chuỗi tên do client gửi.

### SQL/DSL injection

Không nối chuỗi input để tạo SQL hoặc DSL expression. Dùng parameter binding cho value và allowlist/AST construction cho identifier hoặc operator động.

~~~java
String sql = "SELECT order_id, total FROM sales.orders "
    + "WHERE tenant_id = ? AND status = ?";

PreparedStatement statement = connection.prepareStatement(sql);
statement.setString(1, authenticatedTenantId);
statement.setString(2, requestedStatus);
~~~

Parameter binding bảo vệ value khỏi bị diễn giải thành cú pháp. Nó không tự authorize tenant hoặc đảm bảo status hợp lệ; hai việc đó cần policy và validation riêng.

### Không để optimizer vượt quyền

Rewrite, predicate pushdown, view expansion và function inlining phải giữ authorization semantics. Optimizer không được thay một nguồn đã authorize bằng nguồn khác rộng hơn hoặc bỏ row-level predicate.

## 13. Connector và service identity

Mỗi connector nên dùng identity riêng cho từng loại workload hoặc scope:

- Read-only reporting connector.
- Order writer connector.
- Metadata/catalog connector.
- Object storage reader/writer.
- Message consumer/producer.

Không dùng một credential toàn quyền cho mọi connector chỉ vì việc cấu hình đơn giản hơn.

### Credential handling

- Lấy secret từ secret manager hoặc workload identity.
- Không đặt secret trong DSL, query text, plan, log hoặc benchmark artifact.
- Hạn chế người và service có thể đọc secret.
- Rotate và revoke theo lifecycle.
- Dùng TLS và xác thực server khi protocol hỗ trợ.
- Giới hạn audience và scope của token.

### Connector capability khác permission

Capability cho biết connector hỗ trợ operation nào; permission cho biết principal được thực hiện operation nào. Một connector hỗ trợ DELETE không có nghĩa mọi query được phép DELETE.

Planner cần kiểm tra cả hai:

1. Operation có được backend hỗ trợ không?
2. Principal có quyền thực hiện operation trên resource đó không?

## 14. Desired-state controller và quyền reconcile

Desired-state controller so sánh desired state với observed state rồi gọi API để tạo, sửa hoặc xóa resource. Quyền của controller thường rộng hơn quyền của người gửi manifest, vì controller thực hiện thay mặt người gửi.

### Scope theo namespace/resource

Một controller quản lý deployment trong namespace team-a có thể cần:

- List/watch deployment, service và config trong namespace đó.
- Create/update/patch resource thuộc allowlist.
- Đọc secret cụ thể nếu workload cần.
- Cập nhật status subresource của resource do controller sở hữu.

Nó không mặc định cần:

- Xóa namespace.
- Đọc mọi secret trong cluster.
- Tạo cluster role.
- Thay đổi admission policy.
- Quản lý workload ở namespace khác.

### Tách quyền spec và status

Một controller có thể được phép cập nhật status nhưng không được sửa spec của resource do người dùng quản lý. Ngược lại, một deployment operator có thể sửa một số field spec nhưng không được thay đổi owner hoặc security context tùy ý.

### Field ownership

Khi nhiều controller cùng quản lý một object, cần xác định field ownership và conflict policy. Nếu controller ghi đè field do security controller quản lý, nó có thể vô hiệu hóa policy dù chỉ có quyền patch resource.

### Delete và finalizer

Delete resource có thể kích hoạt cascade hoặc cleanup. Quyền delete nên được giới hạn theo owner/reference và namespace. Finalizer phải có logic idempotent, timeout và audit; không để một controller có thể giữ tài nguyên vô hạn hoặc xóa dữ liệu ngoài phạm vi.

## 15. Confused deputy và quyền ủy quyền

Confused deputy xảy ra khi một service có quyền cao bị người gọi ít quyền hơn lợi dụng để thực hiện thao tác thay họ.

Ví dụ:

- API nhận tenant_id từ request rồi dùng service credential đọc tenant đó.
- DSL user yêu cầu function truy cập file mà connector identity có thể đọc.
- Controller dùng quyền cluster-wide để tạo resource từ manifest không được kiểm tra.
- Job runner nhận URL do người dùng cung cấp rồi dùng network identity nội bộ gọi endpoint nhạy cảm.

### Cách phòng tránh

- Gắn authenticated principal và scope vào execution context.
- Không lấy tenant hoặc owner từ input chưa xác thực.
- Authorize từng resource sau resolution.
- Giới hạn connector identity.
- Không cho user truyền tùy ý credential hoặc connection name.
- Ràng buộc delegation token với audience, resource và action.
- Ghi lại cả caller và service identity trong audit.

### Preserve caller identity

Nếu API gọi engine thay mặt người dùng, engine cần biết caller thực và service identity. Chỉ nhìn service account sẽ làm mất context để áp dụng row/tenant policy.

## 16. Multi-tenant isolation

Tenant isolation cần được thực hiện xuyên suốt:

- Authentication xác định tenant membership.
- Authorization giới hạn resource và action.
- Query plan giữ tenant scope.
- Connector không cho truy cập ngoài scope.
- Cache key bao gồm tenant và authorization context.
- Logs/metrics không làm lộ dữ liệu tenant khác.
- Background job giữ đúng tenant khi retry hoặc replay.

### Không tin tenant_id từ query

Nếu người dùng có thể tự viết tenant_id trong query, họ có thể đổi giá trị để đọc tenant khác. Tenant scope phải được bind từ authenticated context hoặc enforce bởi database policy.

### Cache isolation

Result cache hoặc plan cache có thể tạo rò rỉ nếu key không xét tenant, role, row policy hoặc data classification. Plan có thể được tái sử dụng khi query shape giống nhau nhưng quyền nhìn thấy dữ liệu khác nhau; engine phải đảm bảo authorization được áp dụng cho mỗi request hoặc cache key mang đầy đủ security context.

### Background execution

Job chạy sau khi người dùng rời phiên cần có policy về quyền tại thời điểm submit và thời điểm execute. Có thể snapshot authorization hoặc re-check khi chạy; lựa chọn phải rõ và có audit.

## 17. Resource limits là một phần của bảo mật

Một query read-only vẫn có thể làm cạn CPU, memory, connection pool hoặc storage. Least privilege cần đi cùng quota và execution budget.

Các giới hạn thường gặp:

- Query timeout và deadline.
- CPU/memory budget.
- Maximum rows/bytes scanned.
- Maximum result size.
- Maximum concurrent query/job.
- Rate limit theo principal/tenant.
- Solver time/memory limit.
- Maximum rule recursion hoặc evaluation steps.
- Maximum resource count và reconcile rate.
- API call budget và retry budget.

### Phân biệt permission và quota

Permission trả lời “được làm gì”; quota trả lời “được tiêu tốn bao nhiêu tài nguyên”. Principal có quyền chạy query vẫn cần budget để ngăn một query gây denial of service.

### Timeout không thay thế cancellation

Khi timeout, executor cần truyền cancellation xuống operator và connector, đóng resource và xử lý transaction. Nếu chỉ trả lỗi cho client nhưng query tiếp tục chạy nền, tài nguyên vẫn bị tiêu thụ.

## 18. Policy enforcement và TOCTOU

TOCTOU (time-of-check to time-of-use) xảy ra khi quyền hoặc trạng thái resource thay đổi giữa lúc kiểm tra và lúc thực hiện.

Ví dụ:

1. Engine kiểm tra user được update order.
2. Role bị revoke hoặc order chuyển sang tenant khác.
3. Executor thực hiện write bằng context cũ.

### Giảm rủi ro

- Thực hiện authorization gần điểm truy cập dữ liệu.
- Dùng transaction/snapshot khi cần nhất quán.
- Truyền policy version hoặc authorization context.
- Re-check trước thao tác nhạy cảm dài hạn.
- Backend cũng enforce permission.
- Giới hạn thời gian sống của job và token.

Với job chạy lâu, cần quy định permission được snapshot tại submit hay đánh giá lại ở từng bước. Không để hành vi phụ thuộc ngẫu nhiên vào cache role.

## 19. Audit và quan sát quyết định quyền

Audit event nên trả lời:

- Ai yêu cầu?
- Service nào thực thi?
- Action nào được yêu cầu?
- Resource/scope nào bị tác động?
- Quyết định allow/deny từ policy version nào?
- Lý do hoặc rule nào quyết định?
- Request/job/trace ID nào liên quan?
- Kết quả và số lượng record/resource bị ảnh hưởng?

### Không ghi dữ liệu nhạy cảm vào audit

Không ghi password, token, secret, full query literal hoặc row payload nhạy cảm nếu không cần. Có thể ghi query fingerprint, resource identifier đã chuẩn hóa và policy decision metadata.

### Audit read và write

Read access cũng cần audit khi dữ liệu nhạy cảm hoặc yêu cầu compliance. Write, delete, grant/revoke và resource administration thường cần mức audit chi tiết hơn.

### Phân biệt audit và application log

Application log phục vụ debug; audit log là bằng chứng về hành động và quyết định. Audit cần integrity, retention và access policy riêng. Người có quyền sửa ứng dụng không nên tự do xóa audit trail của chính mình.

## 20. Kiểm thử chính sách quyền

Security test không chỉ xác nhận người có quyền được truy cập. Cần kiểm tra người không có quyền bị từ chối trong mọi đường đi.

### Authorization matrix

Tạo ma trận principal × action × resource:

| Principal | Read orders | Update status | Delete orders | Alter schema |
|---|---:|---:|---:|---:|
| report_reader | Allow | Deny | Deny | Deny |
| order_writer | Allow scoped | Allow scoped | Deny | Deny |
| job_operator | Scoped | Scoped | Deny | Deny |
| schema_admin | Theo nhiệm vụ | Theo nhiệm vụ | Theo nhiệm vụ | Scoped |

“Scoped” phải được cụ thể hóa bằng tenant/schema/environment trong test. Không để nhãn này trở thành allow toàn cục.

### Negative tests

- Đọc bảng ngoài allowlist.
- Đọc cột nhạy cảm.
- Đọc tenant khác.
- Update cột không được cấp.
- Delete không có scope.
- Gọi function có side effect khi chỉ có quyền read.
- Tạo resource ngoài namespace.
- Đọc secret ngoài phạm vi.
- Dùng role đã revoke.
- Dùng token hết hạn hoặc sai audience.

### Test bypass

Thử các đường truy cập khác nhau:

- Query trực tiếp và query qua view.
- Query qua DSL và query qua API.
- Connector chính và connector phụ.
- Synchronous request và background job.
- Sequential và parallel execution.
- Cache hit và cache miss.
- Explain và explain analyze.

Mọi đường truy cập tới resource cần cùng enforcement contract.

### Test policy change

Kiểm tra role revoke, policy update, tenant transfer và resource ownership change. Xác định thời điểm thay đổi có hiệu lực và cache nào cần invalidate.

## 21. Ví dụ policy cho DSL engine

Giả sử DSL có thể đọc bảng, aggregate dữ liệu và ghi kết quả vào một sink.

~~~text
query "daily-revenue"
  from reporting.orders
  where created_at >= parameter.start
  group by region
  select region, sum(total)
  into reporting.daily_revenue
~~~

Trước khi execute, engine cần kiểm tra:

1. Principal được phép chạy query trong project này không?
2. Có quyền đọc source reporting.orders không?
3. Có quyền đọc các cột created_at, region và total không?
4. Tenant/row scope đã được áp dụng chưa?
5. Có quyền ghi sink reporting.daily_revenue không?
6. Có quyền ghi các cột sink tương ứng không?
7. Có quota cho scan, memory, output và concurrency không?
8. Connector identities có đúng scope không?

Nếu principal chỉ có quyền đọc, engine phải từ chối sink write trước khi bắt đầu side effect. Nếu chỉ được ghi vào staging, không được thay sink thành production qua parameter hoặc alias không được authorize.

## 22. Quản lý quyền theo vòng đời

Quyền cần được quản lý từ lúc tạo principal đến khi workload kết thúc:

1. Tạo identity riêng cho workload.
2. Gán role/policy tối thiểu.
3. Cấp credential qua kênh bảo mật.
4. Kiểm tra quyền bằng policy tests.
5. Theo dõi usage và denied attempts.
6. Review quyền định kỳ và khi nhiệm vụ thay đổi.
7. Rotate secret và token.
8. Thu hồi role/credential khi service hoặc user không còn cần.
9. Xác nhận job, cache và session cũ không tiếp tục dùng quyền đã thu hồi ngoài policy.

### Just-in-time privilege

Một số thao tác quản trị chỉ cần quyền cao trong thời gian ngắn. Có thể dùng quyền tạm thời có approval, expiration và audit. Không giữ tài khoản admin luôn hoạt động trong runtime.

### Break-glass access

Emergency access cần quy trình riêng: lý do, thời hạn, người phê duyệt, audit và review sau sự cố. Không biến break-glass thành role dùng hằng ngày.

## 23. Anti-pattern thường gặp

**Dùng superuser cho ứng dụng.** Một lỗi query có thể gây thay đổi toàn hệ thống. Tạo service role riêng và cấp quyền hẹp.

**Dùng chung credential cho mọi connector.** Khó audit và tăng blast radius. Tách identity theo source và workload.

**Filter tenant sau khi đọc dữ liệu.** Dữ liệu ngoài scope đã vào process. Enforce ở data source và authorization boundary.

**Tin tenant_id hoặc role do client gửi.** Client có thể sửa input. Lấy context từ authenticated principal.

**Cấp quyền DDL cho query writer.** Một query injection có thể phá schema. Tách data write và resource administration.

**Dùng UI ẩn nút làm authorization.** API vẫn có thể bị gọi trực tiếp. Enforce ở server/engine/connector.

**Cho function DSL truy cập tùy ý.** DSL trở thành đường gọi filesystem/network/secret. Allowlist function và capability.

**Cache không xét tenant/policy.** Có thể trả dữ liệu của principal khác. Gắn security context vào cache strategy và re-authorize.

**Không audit read nhạy cảm.** Khó điều tra data exposure. Ghi audit metadata có kiểm soát.

**Timeout chỉ trả lỗi cho client.** Operation nền vẫn chạy. Truyền cancellation và cleanup.

**Policy có wildcard rộng.** Khó nhận ra quyền kế thừa. Review effective permissions và role membership.

## 24. Quy trình thiết kế least privilege

Khi đưa một declarative workload vào môi trường thật:

1. Liệt kê principal: user, API, worker, connector, controller.
2. Liệt kê resource: source, sink, function, secret, compute và metadata.
3. Liệt kê action riêng: discover, read, write, execute, administer.
4. Xác định scope theo tenant, row, column, namespace và environment.
5. Tạo role nhỏ theo nhiệm vụ và tách quyền quản trị.
6. Thiết kế enforcement ở engine và backend.
7. Bind identity/scope từ nguồn đáng tin vào execution context.
8. Kiểm tra query plan, function và connector không vượt scope.
9. Thêm quota, timeout, cancellation và audit.
10. Viết allow/deny tests và thử các đường bypass.
11. Kiểm tra quyền kế thừa, cache và job chạy nền.
12. Review, rotate và revoke theo vòng đời.

## 25. Checklist trước khi triển khai

- Mỗi workload có service identity riêng.
- Authentication tách khỏi authorization.
- Default là deny.
- Read, write, execute và administer được tách rõ.
- Quyền đọc giới hạn theo schema/table/column/row khi cần.
- Quyền ghi giới hạn theo action, column, row và tenant.
- Quyền DDL, grant, secret và cluster administration thuộc role riêng.
- DSL function và connector được allowlist.
- Query plan được authorize sau khi resolve resource.
- Backend credential cũng có quyền tối thiểu.
- Tenant scope không lấy từ input chưa xác thực.
- Cache và background job xét security context.
- Resource quota, timeout và cancellation được áp dụng.
- Audit ghi principal, action, resource, decision và policy version.
- Negative tests kiểm tra mọi đường bypass quan trọng.
- Quyền có review, expiration, rotation và revoke.

## 26. Tự kiểm tra mức độ hiểu

1. Least privilege khác với chỉ ẩn chức năng trên UI như thế nào?
2. Vì sao authentication thành công không đồng nghĩa được đọc mọi bảng?
3. Phân biệt RBAC, ABAC và capability-based access.
4. Vì sao metadata và query history cũng có thể nhạy cảm?
5. Làm sao giới hạn quyền đọc theo cột và theo tenant?
6. Vì sao quyền UPDATE nên tách khỏi DELETE và DDL?
7. Java Stream filter trong memory có phải security boundary không?
8. Vì sao function trong DSL cần capability riêng?
9. Confused deputy có thể xảy ra giữa API và connector như thế nào?
10. Controller reconcile trong namespace có cần cluster-admin không?
11. Cache plan/result cần xét authorization context ra sao?
12. Phân biệt permission, quota và execution budget.
13. TOCTOU ảnh hưởng job chạy dài như thế nào?
14. Cần audit những thông tin nào mà không làm lộ secret?
15. Negative test nào chứng minh một principal không thể vượt tenant scope?

Quyền tối thiểu cần được áp dụng xuyên suốt từ principal, query/DSL plan, executor đến connector và resource controller. Tách quyền đọc, ghi và quản trị; giới hạn theo resource và scope; kiểm tra tại điểm thực thi; đồng thời kiểm thử cả trường hợp bị từ chối. Khi mỗi workload chỉ có đúng quyền cần thiết, một lỗi trong query, rule hoặc controller sẽ có phạm vi tác động nhỏ hơn và hệ thống dễ audit, thu hồi cũng như vận hành an toàn hơn.
