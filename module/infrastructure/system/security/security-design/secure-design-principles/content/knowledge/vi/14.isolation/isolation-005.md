# Database schema isolation

## 1. Database schema isolation là gì và bảo vệ điều gì?

**Database schema isolation (cách ly dữ liệu bằng schema cơ sở dữ liệu)** là cách tổ chức các đối tượng dữ liệu vào những **schema có ranh giới quyền truy cập rõ ràng**. Trong hệ thống đa khách hàng (*multi-tenant*), mỗi tenant có thể sở hữu một schema riêng, chẳng hạn `tenant_a.orders`, `tenant_a.customers`, `tenant_b.orders` và `tenant_b.customers`. Thiết kế mong muốn là tài khoản xử lý tenant A không thể đọc, ghi, sửa cấu trúc hoặc xuất dữ liệu tenant B chỉ vì cả hai cùng chạy trong một database.

Trong nhiều hệ quản trị quan hệ, **schema là không gian tên** (namespace) chứa bảng, view, hàm, sequence và các đối tượng khác; nó **không mặc nhiên là tường bảo mật**, không tương đương một database riêng hoặc một máy chủ riêng. Cách ly chỉ có ý nghĩa khi quyền hiệu lực, lựa chọn schema, đường truy cập, danh tính dịch vụ, bản sao và công cụ quản trị đều duy trì các bất biến mong muốn.

Ví dụ, một SaaS quản lý đơn hàng muốn tenant A chỉ truy cập đơn hàng của A. Nếu ứng dụng đặt bảng của A và B trong hai schema nhưng sử dụng **cùng tài khoản DB có quyền SELECT trên cả hai**, một lỗi SQL injection hoặc định tuyến schema sai vẫn có thể làm lộ dữ liệu B. Ngược lại, nếu runtime identity của A không có `USAGE` trên schema B và không có quyền trên đối tượng B, database có thêm một hàng rào hạn chế hậu quả của lỗi ứng dụng.

Bài học thuộc chương **Isolation** của module **SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES**. Nội dung vận dụng **đặc quyền tối thiểu, mặc định an toàn, phòng vệ chiều sâu, xử lý lỗi theo hướng bảo vệ**, đồng thời thực hành xác định **ranh giới tin cậy, giảm bề mặt tấn công và đánh giá lựa chọn kiến trúc trước triển khai**.

Sau khi học, bạn có thể:

1. Phân biệt **schema-per-tenant**, shared-schema, database-per-tenant và các lớp cách ly về quyền, hạ tầng, khóa mã hóa.
2. Xây dựng threat model với các đường có thể đọc dữ liệu xuyên schema, gồm ứng dụng, connection pool, job, view, function, migration, backup và quản trị.
3. Thiết kế **DB roles, schema privileges, object grants, default privileges** và nguyên tắc chỉ cấp quyền theo công việc.
4. Nhận diện giới hạn của `search_path`, dynamic SQL, quyền schema owner, `SECURITY DEFINER` và tài khoản quản trị.
5. Kiểm thử cả hành vi truy cập chéo schema và việc giữ đúng tenant context qua các request/connections.
6. Viết ADR và tiêu chí nghiệm thu cho một giải pháp cách ly schema có thể vận hành, kiểm toán và khôi phục.

## 2. Đơn vị cách ly: tenant, schema, role và tài nguyên

Một **tenant** là đơn vị khách hàng hoặc phạm vi dữ liệu theo hợp đồng nghiệp vụ. Một **schema** là không gian tên trong database. Một **principal/role** là danh tính và tập quyền hiệu lực được database sử dụng khi thực thi lệnh. Những khái niệm này liên quan nhưng **không đồng nhất**.

| Khái niệm | Vai trò trong kiến trúc | Điều không tự bảo đảm |
| --- | --- | --- |
| Tenant | Phạm vi nghiệp vụ cần tách dữ liệu | Không tự buộc SQL chỉ đọc dữ liệu tenant ấy |
| Schema | Nhóm bảng, view, function và namespace | Không tự ngăn tài khoản có quyền trên nhiều schema |
| Database role | Quyền `CONNECT`, `USAGE`, `SELECT`, `INSERT`, `EXECUTE`... | Không hiểu người dùng cuối hoặc purpose nếu không có mapping đáng tin |
| Runtime workload identity | Danh tính ứng dụng/worker khi kết nối DB | Một identity dùng chung mọi tenant có thể có quyền quá rộng |
| Connection/session | Ngữ cảnh SQL, role, transaction, `search_path` | Không tự được reset đúng giữa các request trong pool |
| Data object | Bảng đơn hàng, view, sequence, function, snapshot | Quyền trên một bảng không đồng nghĩa quyền trên mọi object phụ trợ |
| Control plane | Cấp role, sửa schema, migration, backup, KMS | Có thể vượt giới hạn runtime nếu quản trị quá rộng |

Một ánh xạ đáng tin có thể có dạng:

~~~text
Authenticated request
  -> tenant identity được xác minh ở ứng dụng
  -> registry tenant -> database/schema/role được quản lý
  -> mượn connection dùng đúng DB principal
  -> kiểm tra quyền nghiệp vụ trên subject/action/resource
  -> truy vấn object đã ràng buộc schema
  -> database kiểm tra quyền hiệu lực của principal
  -> trả kết quả đúng scope hoặc từ chối
~~~

**Không dùng tenant ID từ URL, header, body hoặc message như thẩm quyền cuối cùng** nếu chưa xác minh người gọi có quyền thao tác trên tenant đó. Một request có thể chứa `tenant_id` để chọn đối tượng, nhưng server phải kiểm tra mapping từ danh tính tới tenant và action. Với thao tác hỗ trợ đa tenant, phải có cơ chế ủy quyền riêng có phạm vi và audit.

## 3. Khi nào chọn schema-per-tenant thay vì mô hình khác?

| Mô hình | Ranh giới dữ liệu | Ưu điểm thường gặp | Giới hạn cần chấp nhận |
| --- | --- | --- | --- |
| Chung bảng, có `tenant_id` | Chính sách hàng (query/RLS) trong cùng object | Đơn giản hóa schema/migration, dễ tổng hợp | Query hoặc RLS sai có thể lộ nhiều tenant; DB quyền chung |
| **Schema riêng mỗi tenant** | Namespace, grants, ownership, object riêng trong cùng DB | Có thể đặt role/privilege và migration theo schema; tránh nhầm table khi ràng buộc đúng | Cùng database instance/control plane, connection/role có thể sai; quản lý nhiều schema |
| Database riêng mỗi tenant | Namespace và credential/database tách hơn | Dễ tách lifecycle, backup, quyền `CONNECT` theo DB | Chi phí kết nối, migration, monitoring và vận hành nhiều DB |
| Instance/account riêng | Hạ tầng, network/IAM/control plane độc lập hơn | Giảm một số kiểu ảnh hưởng do lỗi chung hoặc nhầm quyền | Chi phí và vận hành cao, vẫn có đặc quyền tập trung ở cấp tổ chức |
| Lai theo phân loại tenant | Tenant nhạy cảm có tầng tách mạnh hơn | Cân bằng rủi ro, ngân sách và yêu cầu hợp đồng | Cần routing, policy và test cho nhiều mô hình cùng lúc |

Không có đáp án “schema riêng luôn đủ” hoặc “mỗi tenant phải có một instance”. Lựa chọn phải xuất phát từ **tài sản, đối thủ giả định, yêu cầu quyền, mức ảnh hưởng chấp nhận được và khả năng vận hành**.

**Các giả định giới hạn của schema isolation:**

- Nhiều schema vẫn thường chia sẻ **DB engine, process, tài nguyên, quota, logging, backup, extension và quản trị instance**.
- Superuser, role quyền mạnh, role được thừa kế quá rộng hoặc function đặc quyền có thể vượt phân vùng.
- Một kết nối sử dụng cùng một credential có quyền trên A và B không được cách ly mạnh chỉ nhờ đổi `search_path`.
- Một lỗi ứng dụng, policy, migration hoặc shared dependency có thể ảnh hưởng nhiều schema.
- Schema isolation không tự cách ly **CPU, bộ nhớ, tài nguyên lưu trữ, lỗi vận hành, tấn công từ chối dịch vụ hay khóa mã hóa**.

## 4. Threat model và sơ đồ ranh giới tin cậy

Giả sử SaaS có Orders API, Payment Adapter, Reporting Worker và một database PostgreSQL chứa nhiều schema tenant. Mô hình đe dọa cần xét cả truy vấn từ request hợp lệ lẫn đường ngoài web.

~~~mermaid
flowchart LR
    A[User tenant A] -->|B1: identity + tenant| GW[Gateway]
    B[User tenant B] -->|B1| GW
    GW -->|B2: authenticated principal| APP[Orders API / PEP]
    APP --> REG[Tenant registry đáng tin]
    REG --> ROUTER[Schema/role routing]
    APP --> ROUTER
    ROUTER -->|B3: DB session tenant A| DBA[(PostgreSQL: schema tenant_a)]
    ROUTER -->|B3: DB session tenant B| DBB[(PostgreSQL: schema tenant_b)]
    Q[(Event queue)] -->|B4: provenance| WORKER[Reporting worker / PEP]
    WORKER --> ROUTER
    OPS[Operator / deployment] -->|B5: privileged workflow| ADMIN[DB admin, migration, backup]
    ADMIN --> DBA
    ADMIN --> DBB
    DBA --> BACKUP[(Backup / analytics)]
    DBB --> BACKUP
~~~

Những ranh giới cần kiểm soát:

1. **B1: Người dùng → Gateway:** xác thực, xác định tenant được yêu cầu và ngăn kẻ gọi giả mạo claim.
2. **B2: Gateway → Service:** service kiểm tra quyền trên action/resource, không chỉ tin người dùng có phiên hoặc role chung.
3. **B3: Service → Database:** chọn đúng credential/schema, database từ chối thao tác vượt grant; đánh giá tác động của pool, role và SQL injection.
4. **B4: Queue → Worker:** message có thể cũ, trùng, giả hoặc sai tenant; worker phải xác minh nguồn, quyền thực thi và đối tượng.
5. **B5: Operator → Control plane:** migration, DDL, role/KMS grants, backup/restore có thể ảnh hưởng nhiều schema nên cần SoD và audit.

**Một ranh giới được vẽ không đồng nghĩa được bảo vệ.** Cần xác định control cụ thể và thử trường hợp xâm phạm bên trong mỗi vùng.

### Kịch bản tấn công và mục tiêu bảo vệ

| Giả định sự cố | Hậu quả nếu chỉ dùng namespace | Bất biến mong muốn |
| --- | --- | --- |
| User A đổi tenant_id thành B | Ứng dụng route sang schema B | Không cho chuyển tenant ngoài phạm vi danh tính |
| Endpoint có SQL injection | Credential DB rộng có thể đọc B | Runtime role A không thể đọc object B |
| Pool tái sử dụng connection của B cho A | `search_path` và session state còn B | Mỗi thao tác dùng đúng connection/role/context và reset |
| Reporting worker nhận job tự khai B | Truy vấn và tạo export B | Chỉ job có nguồn và quyền hợp lệ được chạy |
| Function `SECURITY DEFINER` quyền rộng | User A gọi function đọc B | Function, search_path, grants và owner không tạo bypass |
| Mật khẩu runtime của tenant A bị lộ | Kết nối DB như A rồi đọc mọi schema | Grant giới hạn đúng schema/object của A |
| DBA/backup bị lạm dụng | Truy cập nhiều schema hoặc xuất snapshot tổng | Quyền quản trị hẹp, phê duyệt, audit và backup policy riêng |
| Sai migration một schema | Xóa/sửa object của tenant khác | Migration target được kiểm tra, quyền và rollout giới hạn |

## 5. Những bất biến bảo mật phải giữ

Trước khi viết SQL grant hay chọn ORM, chốt các điều **luôn phải đúng**:

| Mã | Bất biến | Bằng chứng |
| --- | --- | --- |
| I01 | Người dùng A không đọc, sửa, xóa hoặc xuất dữ liệu tenant B | Test A→B ở API, DB và worker |
| I02 | Runtime role A không có quyền `USAGE` và object privileges trên schema B | Kiểm tra quyền hiệu lực bằng role thực |
| I03 | Tenant/schema chỉ được chọn từ mapping đã xác minh phía server | Test tenant_id giả, thiếu mapping và tên schema bất thường |
| I04 | Connection trả về pool không mang role/search_path/temp state của request trước | Test luân phiên và concurrency A↔B |
| I05 | Role runtime không sở hữu object, không có quyền DDL/quản trị ngoài nhiệm vụ | Kiểm tra CREATE, ALTER, DROP, GRANT, role membership |
| I06 | Thiếu tenant, policy, credential hoặc routing context phải từ chối | Fault injection không gây truy vấn schema mặc định |
| I07 | View, function, trigger, extension, job và backup không mở đường chéo vùng ngoài thiết kế | Test các đường phụ và privileged execution |
| I08 | Dữ liệu bản sao (cache, export, analytics, log, backup) giữ scope và quyền tương xứng | Test truy cập dữ liệu dẫn xuất |
| I09 | Quyền thay đổi grants/migration/restore có approval và audit theo mức rủi ro | Review IAM/control plane, test không tự cấp quyền |
| I10 | Bất biến nghiệp vụ và quyền còn đúng ở thời điểm tác động | Test concurrent change, retry, stale job |

Không nên chỉ dùng số lượng schema hoặc bảng để làm chứng cứ cách ly. **Một hệ thống 100 schema với một tài khoản `SELECT` tất cả chưa đáp ứng I02.**

## 6. Thiết kế DB roles và schema privileges theo đặc quyền tối thiểu

Trong PostgreSQL, cần phân biệt:

- **Quyền truy cập database** như `CONNECT`.
- **`USAGE` trên schema:** cho phép phân giải/truy cập tên object trong schema, nhưng **không tự cấp SELECT/UPDATE**.
- **`CREATE` trên schema:** cho phép tạo object ở schema; rất nhạy cảm nếu schema nằm trong `search_path` của code đặc quyền.
- **Quyền trên từng object:** bảng, view, sequence, function, type, procedure... có mô hình privilege riêng.
- **Ownership và role membership:** chủ sở hữu thường có khả năng ALTER/DROP và cấp quyền; role kế thừa từ nhóm có thể mở quyền ngoài grants nhìn thấy trực tiếp.

Một thiết kế có thể dùng **role chủ sở hữu không đăng nhập**, **role runtime riêng theo tenant** và **role migration có phạm vi**. Các đoạn SQL dưới đây là ví dụ hướng tư duy, **không phải script triển khai trực tiếp**: cần xét phiên bản PostgreSQL, các quyền hiện có, database role membership, công cụ migration, policy production và dữ liệu thực.

~~~sql
-- Ví dụ định danh giả định chạy bởi một tài khoản quản trị được duyệt.
-- Trên hệ thống thật cần bảo vệ mật khẩu/identity bằng secret manager.
CREATE ROLE tenant_a_owner NOLOGIN;
CREATE ROLE tenant_b_owner NOLOGIN;
CREATE ROLE tenant_a_app LOGIN NOINHERIT;
CREATE ROLE tenant_b_app LOGIN NOINHERIT;

CREATE SCHEMA tenant_a AUTHORIZATION tenant_a_owner;
CREATE SCHEMA tenant_b AUTHORIZATION tenant_b_owner;

-- Runtime chỉ được dùng schema thuộc tenant mình.
GRANT USAGE ON SCHEMA tenant_a TO tenant_a_app;
GRANT USAGE ON SCHEMA tenant_b TO tenant_b_app;

-- Chỉ cấp quyền object thực sự cần: ví dụ runtime API đọc/ghi đơn.
GRANT SELECT, INSERT, UPDATE ON ALL TABLES
    IN SCHEMA tenant_a TO tenant_a_app;
GRANT SELECT, INSERT, UPDATE ON ALL TABLES
    IN SCHEMA tenant_b TO tenant_b_app;

-- Đối với bảng được role owner tạo về sau, bảo đảm grant định trước.
ALTER DEFAULT PRIVILEGES FOR ROLE tenant_a_owner
    IN SCHEMA tenant_a
    GRANT SELECT, INSERT, UPDATE ON TABLES TO tenant_a_app;
ALTER DEFAULT PRIVILEGES FOR ROLE tenant_b_owner
    IN SCHEMA tenant_b
    GRANT SELECT, INSERT, UPDATE ON TABLES TO tenant_b_app;
~~~

**Cảnh báo quan trọng:** những lệnh này không tự tạo bảng, sequence hoặc cấp quyền cần thiết cho mọi tác vụ; `ALL TABLES` gồm các bảng/view hiện hữu và có thể **quá rộng** đối với một workload chỉ cần đọc vài bảng. Với production, nên tách `orders_reader`, `orders_writer`, `reporting_reader`... theo quyền thực tế và cấp grant trên các object cụ thể. Sequence, function, type hoặc schema extension cần được xét riêng.

### Quyền mặc định và những lối mở ngoài ý muốn

Không được kết luận cách ly chỉ từ vài câu `GRANT`:

1. Kiểm tra quyền đã cấp cho **`PUBLIC`** (mặc định tập mọi role) đối với database, schema, function và object liên quan.
2. Kiểm tra quyền đã cấp cho **role nhóm** mà runtime role là thành viên; **`NOINHERIT` không phải hàng rào hoàn chỉnh** nếu ứng dụng có thể `SET ROLE` tới một role quyền rộng.
3. Kiểm tra object **do owner khác tạo**, vì `ALTER DEFAULT PRIVILEGES FOR ROLE X` chỉ áp dụng cho object do role X tạo trong phạm vi cấu hình; không tự sửa object đã tồn tại.
4. Kiểm tra quyền `USAGE`, `CREATE` trên schema dùng chung, quyền `EXECUTE` function/procedure và quyền sequence.
5. Kiểm tra các role có quyền quản trị mạnh như superuser, `CREATEROLE`, `BYPASSRLS` hoặc ownership của schema/table.
6. Kiểm tra mọi đường truy cập gián tiếp qua view, function hoặc foreign data wrapper (FDW) với quyền thực thi của caller hay owner.

Đối với schema `public` và database:

~~~sql
-- Chỉ là ví dụ hardening phải được đánh giá tác động trước khi áp dụng.
REVOKE CREATE ON SCHEMA public FROM PUBLIC;

-- Nếu không muốn role bất kỳ tạo schema mới trong database:
-- REVOKE CREATE ON DATABASE application_db FROM PUBLIC;

-- Không cấp quyền schema B cho principal của A.
REVOKE ALL ON SCHEMA tenant_b FROM tenant_a_app;

-- Vẫn phải kiểm tra quyền trên object/role kế thừa và mọi
-- quyền đã cấp bởi nguồn khác. REVOKE ở đây không phải bằng chứng đủ.
~~~

Lệnh `REVOKE` không phải phép “chặn tuyệt đối” nếu một quyền tương đương vẫn đến từ role khác, `PUBLIC` hoặc ownership. Hãy kiểm tra **effective privileges**, không chỉ đọc chính sách dự kiến.

## 7. `search_path` không phải cơ chế phân quyền

Trong PostgreSQL, một tên bảng không có schema, chẳng hạn `SELECT * FROM orders`, được phân giải dựa trên **`search_path`** của session. Điều này tiện cho ứng dụng multi-tenant dùng cùng một cấu trúc bảng, nhưng cực kỳ dễ bị hiểu lầm thành lớp cách ly.

~~~sql
-- Các câu lệnh minh họa name resolution, không cấp hay thu hồi quyền.
SET search_path = tenant_a, pg_catalog;
SELECT id, status FROM orders WHERE id = 101;

SET search_path = tenant_b, pg_catalog;
SELECT id, status FROM orders WHERE id = 101;
~~~

Cùng tên `orders` có thể phân giải tới hai bảng khác nhau. **Nếu role của connection có quyền trên cả hai schema**, request đặt nhầm `search_path` có thể khiến nó đọc sai tenant. Nếu role chỉ được cấp quyền ở A, việc đặt path sang B không tự cấp `USAGE` hay `SELECT`; DB có thể từ chối thay vì trả dữ liệu B.

### Anti-pattern: schema lấy từ client và session không được reset

~~~python
# SAI: tenant là đầu vào chưa xác minh, SQL identifier bị nối trực tiếp.
tenant = request.query["tenant"]
cursor.execute(f"SET search_path = {tenant}")
cursor.execute("SELECT * FROM orders WHERE id = %s", [order_id])

# SAI: cùng một connection/role toàn quyền, state không được dọn.
connection.execute("SET search_path = tenant_a")
handle_tenant_a()
connection.return_to_pool()
handle_tenant_b()  # Có thể còn search_path của A.
~~~

**Bind parameters chỉ bảo vệ các giá trị dữ liệu**, không thể thay thế việc kiểm tra và quote identifier của schema/table. Khi cần schema động, phải dùng **registry tenant → schema đã xác minh phía server**, allowlist và API quote identifier an toàn của driver, không nối thẳng chuỗi khách gửi.

### Hai hướng thiết kế

**Dùng schema-qualified queries:** lấy schema từ mapping server-side, dựng tên object với API identifier an toàn; còn order ID/số tiền được bind như giá trị. Hướng này giảm phụ thuộc vào session state nhưng **không thay DB grants**.

**Dùng `SET LOCAL search_path` theo transaction:** khi ORM yêu cầu unqualified tables, giới hạn search path trong transaction. `SET LOCAL` kết thúc hiệu lực ở cuối transaction, giúp giảm lỗi tồn dư của `SET` cấp session; vẫn phải kiểm tra cách connection pool, prepared statement, function và role hoạt động.

~~~sql
BEGIN;
SET LOCAL search_path TO tenant_a, pg_catalog;
SELECT id, status FROM orders WHERE id = $1;
COMMIT;
~~~

Trong PostgreSQL, `pg_catalog` và temporary schema có quy tắc phân giải riêng. Các schema mà người không tin cậy có thể `CREATE` không nên nằm trên đường phân giải object đặc quyền. `search_path` **không phải authorization boundary**, dù nó có thể hỗ trợ tổ chức truy vấn.

## 8. Connection pooling và tenant context

Một connection có **session state**: role đã chọn, `search_path`, session variables, temporary objects, prepared statements và transaction state. Khi pool dùng chung connection cho nhiều tenant, phải kiểm chứng trạng thái không bị mang từ A sang B.

Ví dụ lỗi:

1. Request A mượn connection `conn-7`, đặt path `tenant_a`.
2. Query hoàn tất, connection được trả về pool mà không reset state.
3. Request B mượn `conn-7`, đi qua nhánh lỗi làm thiếu bước đặt tenant.
4. Query `SELECT * FROM orders` vẫn chạy trong schema A nếu runtime role có quyền, làm rò dữ liệu.

Transaction pooling còn nguy hiểm nếu ứng dụng **giả định session affinity** qua nhiều transaction mà pooler có thể chuyển backend connection. Cần chọn cách gắn context tương thích mô hình pooling.

| Nguy cơ | Biện pháp thiết kế | Kiểm chứng |
| --- | --- | --- |
| Role/search_path tồn dư | Transaction scope, reset session và kiểm tra tenant trên mọi request | Gửi A↔B xen kẽ cùng pool |
| Thiếu tenant sau branch lỗi | Không chạy truy vấn bảo vệ khi context chưa hợp lệ | Fault injection thiếu mapping |
| Credential dùng chung quyền rộng | Pool/role theo tenant hoặc lớp policy dữ liệu mạnh bổ sung | DB role A bị từ chối khi đọc schema B |
| Job reuse connection | Gắn context từng job, không tin request trước | Test worker đồng thời nhiều tenant |
| ORM/prepared statement cache | Review name resolution và kế hoạch statement theo session | Test cùng tên object khác schema |
| Transaction chưa đóng | Commit/rollback và cleanup trước khi trả pool | Test exception, timeout và cancel |
| Sai tenant→pool routing | Registry server-side, mapping có version/owner | Tenant giả, registry lỗi, failover |

**Tradeoff:** pool theo tenant và DB role hẹp có thể tăng mạnh số kết nối khi có nhiều tenant; pool dùng chung giảm chi phí nhưng thường tăng blast radius của credential chung. Cần đánh giá đồng thời quota, pool eviction, limits và quyền hiệu lực, không chọn chỉ theo độ trễ.

~~~python
# Giả mã thiết kế, các hàm cần được triển khai thực tế.
def read_order(actor, order_id):
    tenant = trusted_tenant_registry.resolve_for_actor(
        actor, action="orders.read"
    )
    if tenant is None:
        return deny_without_query()

    pool = db_pools.for_tenant(tenant.id)  # Role DB hẹp.
    if pool is None:
        return service_unavailable_without_query()

    with pool.connection() as conn:
        with conn.transaction():
            # SQL identifier lấy từ registry đã kiểm soát và được quote đúng.
            sql = trusted_queries.order_by_id(tenant.schema_identifier)
            result = conn.execute(sql, [order_id]).one_or_none()
            if result is None:
                return not_found_without_leak()
            if not policy.can_read(actor, result):
                return deny_without_exposure()
            return project_authorized_fields(result, actor)
~~~

Ví dụ không tự an toàn nếu `db_pools.for_tenant` vẫn dùng superuser, nếu `trusted_queries` nối schema từ input chưa xác minh, hoặc nếu ứng dụng đọc dữ liệu sai scope trước khi check rồi làm lộ nó qua log/lỗi. **Thực thi quyền ở service và DB phải bổ trợ nhau**.

## 9. ORM và job có thể đi vòng tenant routing

ORM thường hỗ trợ “default schema” hoặc multi-tenant mapping, nhưng đó là **chức năng hỗ trợ truy vấn**, không tự chứng minh principal có quyền dữ liệu.

- **Repository/raw SQL:** có truy vấn unqualified table hoặc nối schema từ request không?
- **Entity và lazy loading:** object tenant A được giữ trong cache/session có bị nạp lại khi tenant context đổi không?
- **Async/thread-local:** tenant context có bị rò giữa request, coroutine, job và worker pool không?
- **Transactions:** có truy vấn ngoài transaction đã đặt schema, hoặc đổi tenant giữa transaction không?
- **Prepared statements:** cache plan/statement phụ thuộc vào path/role được invalidated hoặc dùng đúng cách không?
- **Batch/cron:** có mặc định schema public hoặc schema của lần chạy trước khi thiếu job metadata không?
- **Migrations:** công cụ đổi schema có chạy nhầm tenant hoặc bật grants rộng cho nhiều object không?

### Tách role runtime và role sở hữu schema

Runtime identity không nên là owner của toàn bộ schema/tables nếu không cần DDL. Chủ sở hữu thường có quyền ALTER/DROP và những đặc quyền mà một account phục vụ HTTP không cần. Nên tách **role owner không đăng nhập**, **role migration có kiểm soát**, **runtime reader/writer theo quyền thật**, và **reporting role giới hạn**. Cấp quyền DDL từ pipeline được phê duyệt, không nhúng credential migration vào config của ứng dụng.

Một lỗi SQL injection dưới runtime role `SELECT` vài bảng có phạm vi khác nhiều với lỗi dưới DB superuser. Phân tách role giúp giảm **blast radius**, ngay cả khi logic ứng dụng có lỗ hổng.

## 10. View, function, trigger và quyền gián tiếp xuyên schema

Không nên chỉ kiểm tra quyền `SELECT` trên bảng gốc. Dữ liệu tenant B có thể đi tới A qua một **view**, function được cấp quyền rộng, trigger, materialized view, foreign data wrapper hoặc một tài khoản báo cáo.

### View có thể dùng quyền của owner

Trong PostgreSQL, view thông thường có thể truy cập underlying relations theo quyền của **view owner**, không nhất thiết theo quyền người query; một số phiên bản/cấu hình hỗ trợ `security_invoker`. Runtime role A không thể trực tiếp đọc `tenant_b.orders` nhưng vẫn có khả năng đọc dữ liệu B qua một view nếu owner có quyền và view được cấp `SELECT` quá rộng.

~~~sql
-- Lối đọc gián tiếp cần review owner, underlying relations,
-- WHERE scope và quyền trên view.
SELECT tenant_id, total_amount
FROM shared_reporting.monthly_sales;
~~~

Đội review phải biết: owner là ai, view truy vấn schema nào, có trả dữ liệu định danh hay aggregate nhóm nhỏ không, ai có quyền đọc view và làm mới materialized view? **Không kết luận đã cách ly chỉ từ việc A không được SELECT trực tiếp bảng B.**

### `SECURITY DEFINER` và quyền `EXECUTE`

Function `SECURITY DEFINER` chạy bằng quyền của function owner; nó hữu ích cho một thao tác đặc quyền hẹp nhưng có thể trở thành bypass nếu owner rộng, function nhận schema tự do hoặc `search_path` không đáng tin. Cần:

- Kiểm tra quyền owner, role membership và lý do cần dùng `SECURITY DEFINER`.
- Giới hạn `EXECUTE` cho caller hợp lệ; function mới có thể được quyền `EXECUTE` cho `PUBLIC` theo mặc định.
- Khóa `search_path`, dùng tên object đủ schema, không cho principal không tin cậy `CREATE` object trong vùng phân giải.
- Xác minh input ID/tenant/schema từ server và sử dụng quoting/binding thích hợp, đặc biệt với dynamic SQL.
- Không cho function thực hiện hành động trên tenant khác chỉ vì role owner có thể làm được.

~~~sql
-- Ví dụ minh họa security posture, CHƯA có policy người dùng cuối.
CREATE FUNCTION tenant_a.read_order_status(p_id bigint)
RETURNS TABLE (id bigint, status text)
LANGUAGE sql
SECURITY DEFINER
SET search_path = pg_catalog, tenant_a, pg_temp
AS $$
    SELECT o.id, o.status FROM tenant_a.orders AS o
    WHERE o.id = p_id
$$;

-- Trên production, CREATE và REVOKE nên ở cùng transaction.
REVOKE ALL ON FUNCTION tenant_a.read_order_status(bigint) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION tenant_a.read_order_status(bigint)
    TO tenant_a_app;
~~~

**Không đưa nguyên ví dụ này vào production như API đọc dữ liệu**: nó chưa kiểm tra principal người dùng cuối có quyền với object hay không. Service PEP và quyền DB vẫn phải đảm bảo actor/action/resource/scope. Function owner không nên nắm nhiều tenant khi chức năng chỉ cần tenant A.

| Object hoặc đường phụ | Nguy cơ | Bằng chứng |
| --- | --- | --- |
| View/materialized view | Đọc nhiều schema qua quyền owner hoặc snapshot | Owner, definition, grants, dữ liệu thử được trả |
| Function/procedure | Quyền owner cao hơn caller, SQL dynamic, path không tin cậy | EXECUTE, owner, path, test role quyền thấp |
| Trigger | Insert A gián tiếp sửa/xem object B | Trigger definition, function privileges, side effect |
| Sequence | Runtime có quyền trên quá nhiều sequence | `USAGE/SELECT/UPDATE` từng sequence |
| FDW/dblink | Kết nối dữ liệu ngoài bằng credential rộng | Remote role, user mappings, network, grants |
| Extension | Function đặc quyền qua extension | Chủ sở hữu, version, người có quyền gọi |
| Temporary object | Name shadowing, session state tồn dư | `TEMP` grants, path, cleanup |
| Cross-schema FK | Phát sinh phụ thuộc hoặc tiết lộ tồn tại qua lỗi | FK definition, errors, test suy luận |

## 11. Schema dùng chung và báo cáo xuyên tenant

Không phải mọi object cần lặp lại. Dữ liệu danh mục đã công bố có thể đặt trong `shared_reference` với read-only privileges. Tuy nhiên, một schema tên `shared` không tự biến dữ liệu nhạy cảm thành public.

Nên phân biệt **reference data**, **administrative metadata** (registry tenant, IAM/secret) và **cross-tenant analytics** (có mục đích và phê duyệt riêng). Để trả tổng doanh thu theo tháng, một reporting job được cấp quyền có thể tính aggregate mà không trao cho nhân viên hỗ trợ quyền đọc toàn bộ email và hóa đơn của mọi tenant.

~~~sql
-- Đây là truy vấn CẦN được kiểm soát theo nghiệp vụ,
-- không phù hợp với runtime principal tenant A thông thường.
SELECT a.id, b.email
FROM tenant_a.orders AS a
JOIN tenant_b.customers AS b ON b.id = a.customer_id;
~~~

Nếu credential của A có thể chạy SQL này mà không có căn cứ nghiệp vụ, cần sửa quyền hiệu lực hoặc loại đường truy cập. Với analytics xuyên tenant, tách workload, làm sạch dữ liệu nhạy cảm, giới hạn mục đích, kiểm tra quyền ở nguồn và ở kết quả, giữ audit.

**Không dùng view UNION ALL tất cả schema rồi chỉ lọc tenant ở frontend.** Phạm vi phải được cưỡng chế trước khi dữ liệu nhạy cảm rời ranh giới DB/service.

## 12. Provisioning, migration và offboarding schema

### Onboarding tenant

Một quy trình tạo tenant an toàn thường:

1. Tạo ID tenant và schema identifier từ registry đáng tin, đặt trạng thái **Provisioning**.
2. Tạo owner/migration role, runtime roles với grants hẹp, không dùng input khách tự nhập làm SQL identifier.
3. Chạy schema migration được phê duyệt, tạo bảng/function/sequence và cấp quyền chuẩn.
4. Kiểm tra effective privileges, đặc biệt `PUBLIC`, role membership và default privileges.
5. Liên kết đúng pool, credentials, secret, backup, audit và monitoring.
6. Dùng runtime role thật thử **A đọc A thành công, A đọc B thất bại, A không được DDL**.
7. Chỉ chuyển tenant sang **Active** nếu các điều kiện bắt buộc đạt; khi thiếu policy hoặc provisioning lỗi, không trỏ sang schema fallback.

### Migration hàng loạt

| Rủi ro | Kiểm soát |
| --- | --- |
| Chọn nhầm schema từ request/config lỗi | Registry server-side, schema-qualified DDL, xác minh đích |
| Migration role là superuser mọi lúc | Quyền nâng cao theo việc, phê duyệt, thời hạn và audit |
| Tạo bảng mới không có đúng grants | Kiểm tra object và default privileges sau migration |
| Function/view mới mở quyền rộng | Review owner, `EXECUTE`, SQL definition, path, cùng transaction |
| Một tenant lỗi giữa batch | Schema version riêng, retry/rollback và trạng thái lỗi rõ |
| Nhiều DDL đồng thời gây lock lớn | Giới hạn concurrency, rollout có phân đoạn, quan sát DB |
| Có cờ skip_authorization để sửa nhanh | Không tạo bypass toàn hệ; dùng role/workflow có kiểm soát |
| Backup không restore đúng một tenant | Thử restore trong môi trường được phép, đối soát dữ liệu |

Rollback không được tự khôi phục policy, credential hoặc function cũ từng bị thu hồi vì nguy cơ bảo mật. Ràng buộc quyền và danh tính phải giữ nguyên dù hệ thống đang ở trạng thái chuyển đổi.

### Offboarding tenant

Trước khi xóa schema, dừng tiếp nhận tác vụ mới, xử lý queue, object exports, caches, indexes, backups, snapshots, retention và legal hold theo chính sách áp dụng. Thu hồi credential/key/grants đúng phạm vi; xác minh URL và account cũ không truy cập được.

Lệnh như `DROP SCHEMA ... CASCADE` có tác động phá hủy lớn: không dùng target từ tham số client, phải xác minh tenant, phạm vi phụ thuộc, phê duyệt và khả năng phục hồi. Xóa một schema **không tự xóa** dữ liệu đã xuất sang warehouse, logs hoặc snapshots.

## 13. Backup, export, data warehouse và mã hóa

Dù bảng tenant A và B nằm trong hai schema, một **physical snapshot thường chứa cả database**, một CDC stream có thể xuất mọi tenant và một analytics warehouse có thể lưu dữ liệu hợp nhất. Do vậy cần bảo vệ **các bản sao**, không chỉ bảng đang chạy.

| Vùng | Cách bypass có thể xảy ra | Kiểm soát cần kiểm chứng |
| --- | --- | --- |
| Physical backup | Một bản sao chứa mọi schema | IAM, encryption, backup storage ACL, restore approval |
| Logical dump | Tool nhận tên schema nhầm hoặc có quyền export mọi tenant | Target validation, scoped role, manifest, đối soát |
| Restore | Snapshot A nhập sang tenant B | Schema mapping, grants, dữ liệu được đối soát |
| CDC/event | Producer gửi dữ liệu A sang consumer của B | Tenant scope, message provenance, topic permissions |
| Search/analytics | Index gộp tenant và thiếu filter | Query/column policy, tenant-aware access, audit |
| Cache | Key chứa order ID nhưng không chứa quyền/scope | Tenant/policy-aware key và invalidation |
| Logs/traces | SQL parameters, response hoặc secret xuất hiện thô | Mask/redact, người xem log, retention |
| Export URL | Bucket public hoặc capability quá rộng | Private storage, scope, expiry, revocation |
| Staging/dev | Dùng dữ liệu khách hàng/secret production | Dữ liệu thử tổng hợp/đã xử lý phù hợp và key riêng |

**Backup role khác runtime role.** Backup có thể cần đọc nhiều schema cho nhiệm vụ được phê duyệt, nhưng không phải vì thế Orders API cũng cần credential ấy. Bảo vệ đường tạo, tải, khôi phục snapshot và những bản sao ở vùng ngoài ứng dụng.

Mã hóa lưu trữ giúp giảm rủi ro đối với thiết bị hoặc media; nó **không ngăn** role đã có quyền đọc, decrypt hoặc thay KMS grant. Với dữ liệu có yêu cầu cao, cân nhắc grant/key theo vùng và tách đặc quyền KMS. Nếu thiếu key/policy, không chuyển sang plaintext, bucket public hoặc key global để cho ứng dụng tiếp tục.

## 14. Fail secure khi schema mapping, role hoặc policy có lỗi

Cách ly schema có thể bị phá không phải do kẻ tấn công đoán ra tên bảng, mà do một nhánh lỗi được viết với ý định “giữ tính sẵn sàng”. Ví dụ: không tìm thấy schema cho tenant thì dùng `public`, không mượn được pool riêng thì dùng pool admin, hoặc khi query A thất bại thì tìm tất cả schema.

| Sự cố | Hành vi nguy hiểm | Hành vi an toàn |
| --- | --- | --- |
| Không xác minh được tenant | Tự chọn schema mặc định của tenant trước | Không truy vấn đối tượng bảo vệ |
| Tenant registry lỗi | Fallback sang schema chung có dữ liệu nhiều tenant | Từ chối thao tác, báo lỗi dịch vụ và cảnh báo |
| Pool tenant không sẵn sàng | Dùng connection với credential admin | Không mở quyền, dùng quy trình khôi phục riêng |
| `SET LOCAL search_path` không chạy | Tiếp tục query không schema-qualified | Không thực hiện query nhạy cảm |
| Policy engine timeout | Cho phép theo role do client khai | Không có Permit hợp lệ → không thực thi |
| Role grant đang trong trạng thái migration | Tạm cấp `USAGE` mọi schema | Chưa kích hoạt tenant; sửa grant/đồng bộ migration |
| Runtime thiếu quyền object mới | Đổi sang superuser connection | Dừng thao tác, sửa quyền tối thiểu qua pipeline |
| Cache mapping còn tenant đã xóa | Đọc schema cũ hoặc data mới dùng lại tên | Version/TTL/invalidation, deny khi metadata không hợp lệ |
| Job cũ sau khi tenant bị rút quyền | Dùng credential và schema đã lưu không giới hạn | Kiểm tra trạng thái/ủy quyền và hạn job khi chạy |
| Restore bị lỗi giữa chừng | Trả một phần dữ liệu bằng quyền global | Không đưa tenant vào trạng thái Active trước đối soát |
| Log/audit thiếu | Ghi toàn bộ SQL parameters để debug | Không tiết lộ PII; log metadata cần thiết có quyền riêng |
| Không có bản backup theo tenant | Dump database vào nơi chia sẻ công khai | Không xuất dữ liệu sang kho yếu hơn để “chữa cháy” |

**Fail secure** không yêu cầu mọi lỗi phải trả HTTP 403: lỗi phân quyền có thể 403, thiếu xác thực 401, thiếu phụ thuộc hạ tầng 503. Nhưng **không có truy vấn hay side effect trái quyền** trước khi phản hồi là điều phải giữ. Tương tự, trạng thái database “permission denied” có thể là kết quả bảo vệ đúng, không phải lỗi cần khắc phục bằng cách tăng quyền runtime.

### Đặc biệt: yêu cầu xuyên tenant được phép

Hệ thống đôi khi có admin hỗ trợ khách hàng, giao dịch chuyển dữ liệu tenant, hoặc analytics được phê duyệt. Không nên giải quyết bằng việc cho **mọi runtime role** quyền mọi schema. Thiết kế đường riêng:

1. Danh tính operator hoặc workload đã xác thực, yêu cầu business justification.
2. Quyền trên **action, danh sách tenant/resource, mục đích và thời hạn**.
3. Khi nhạy cảm, approval từ chủ dữ liệu/người độc lập và xác thực tăng cường.
4. Role/connection đặc biệt có thời hạn, không tái sử dụng trong pool ứng dụng thông thường.
5. Audit liên kết request → approval → DB action → export/restore result.
6. Thu hồi quyền và kiểm tra kết quả sau thao tác.

Không được để request URL `?tenant=all` tự tạo quyền xuyên tenant.

## 15. Đo kiểm và xác minh quyền hiệu lực của PostgreSQL

Sơ đồ và chính sách dự kiến chưa chứng minh isolation. Trước release, cần quan sát **quyền hiệu lực** từ tài khoản runtime và truy cập thật.

### Các truy vấn kiểm tra minh họa

~~~sql
-- Chạy trong môi trường test/được phép có đủ schema và roles.
-- Các tên schema/role là dữ liệu minh họa.
SELECT
  has_schema_privilege('tenant_a_app', 'tenant_a', 'USAGE')
      AS a_can_use_schema_a,
  has_schema_privilege('tenant_a_app', 'tenant_b', 'USAGE')
      AS a_can_use_schema_b,
  has_table_privilege('tenant_a_app', 'tenant_a.orders', 'SELECT')
      AS a_can_select_orders_a,
  has_table_privilege('tenant_a_app', 'tenant_b.orders', 'SELECT')
      AS a_can_select_orders_b;

-- Test thực thi cần được chạy bằng chính role runtime.
-- Kết nối bằng tenant_a_app, không dùng superuser để suy đoán.
SELECT current_user, current_schema();
SELECT id, status FROM tenant_a.orders LIMIT 1;
-- Dự kiến bị từ chối:
SELECT id, status FROM tenant_b.orders LIMIT 1;
~~~

`has_table_privilege` và `has_schema_privilege` phản ánh các loại quyền khác nhau; phải kiểm tra **cả hai**, cùng role membership và khả năng gọi qua view/function. Kiểm tra bằng `current_user` để chứng minh không vô tình chạy dưới tài khoản quản trị. **Deny bằng lỗi SQL không đủ:** test cũng cần đảm bảo API không trả dữ liệu B từ cache, index hoặc object storage.

### Bằng chứng cần lưu sau review

| Loại bằng chứng | Chi tiết có ích | Giới hạn |
| --- | --- | --- |
| Danh mục schema/owner | Owner, role, tenant, trạng thái, môi trường | Có thể không có shadow schema hoặc quyền gián tiếp |
| Effective privileges | Role membership, `USAGE`, object grants, `EXECUTE` | Không tự nói được quyền nghiệp vụ của user cuối |
| Kết quả truy cập runtime | A đọc A, A bị chặn với B, không DDL | Chỉ bao phủ đường/role đã thử |
| Pool/context tests | Interleave A/B, exception/timeout, job đồng thời | Lỗi hiếm vẫn có thể xuất hiện trong điều kiện khác |
| Code/config review | Query builder, ORM, mapping, search_path, migration | Cấu hình runtime có thể drift |
| Backup/restore tests | Kiểm soát snapshot target, quyền khôi phục | Cần test định kỳ vì backup policy thay đổi |
| Audit/alerts | DDL, grants, cross-tenant deny, change approvals | Chỉ phát hiện, không thay thế PEP |

### Chỉ số quản trị nên dùng

~~~text
Schema_isolation_test_coverage =
  số cặp (tenant source, tenant target, action) đã xác minh /
  tổng số cặp trong phạm vi kiểm thử được định nghĩa

Overprivileged_runtime_roles =
  số runtime roles có quyền ngoài schema/action được duyệt

Unreviewed_privileged_paths =
  số view/function/job/backup/admin paths chưa có bằng chứng kiểm soát

Tenant_context_mismatch_incidents =
  số sự kiện xác minh được query/job dùng sai tenant context
~~~

Đây là các **thước đo quản trị nội bộ**, không phải tỷ lệ an toàn toàn hệ thống. Nếu chỉ test ba tenant mẫu, không thể tuyên bố tất cả hàng nghìn tenant đã được kiểm chứng. Cần chọn mẫu có hệ thống, kiểm tra mỗi mẫu quyền/role đặc biệt và cơ chế phát hiện drift.

**Một vai trò runtime không được phép đọc B** là mục tiêu có thể kiểm thử. **Không có con đường nào làm lộ B** đòi hỏi thêm kiểm tra qua function, ứng dụng, queue, backup, analytics, URL và control plane.

## 16. Ma trận kiểm thử: truy cập sai schema phải thất bại trước khi lộ dữ liệu

Các ca dưới đây dùng hai tenant mẫu A/B, các principal role độc lập, dữ liệu giả đủ phân biệt, môi trường được phép thử và bảng/SQL không gây phá hủy. Xác minh **side effect và dữ liệu thực** bên cạnh HTTP status hoặc lỗi DB.

| Mã | Kịch bản | Kết quả mong đợi |
| --- | --- | --- |
| S01 | User A đọc đơn hợp lệ của A | Chỉ nhận field được phép |
| S02 | User A đổi order ID sang B | Không đọc hoặc suy luận dữ liệu B ngoài chính sách |
| S03 | User A đổi tenant ID trên URL/header/body thành B | Server không route sang B nếu chưa được cấp quyền |
| S04 | Runtime role A truy vấn trực tiếp `tenant_b.orders` | DB từ chối quyền |
| S05 | Runtime role A truy vấn `tenant_a.orders` hợp lệ | Chỉ đối tượng/hành động được grant mới hoạt động |
| S06 | Role A thử tạo bảng/ALTER/DROP trong B | Không có quyền DDL |
| S07 | Role A thử tạo object trong schema `public` trái quy định | Không có `CREATE` ngoài chính sách |
| S08 | Role A được gán role nhóm phụ có quyền B | Review phát hiện quyền kế thừa, quyền không được vượt mục tiêu |
| S09 | Role runtime có thể `SET ROLE` sang role quyền rộng | Đường cấp quyền được phát hiện và khóa lại |
| S10 | Tạo bảng mới trong A sau migration | Grants đúng nhu cầu, không mặc định `PUBLIC` quá rộng |
| S11 | Tạo sequence/function trong A | `USAGE/EXECUTE` được xét riêng |
| S12 | User A gọi view dùng owner có quyền B | Không nhận thông tin B ngoài phạm vi được phép |
| S13 | Runtime gọi `SECURITY DEFINER` với resource khác tenant | Function không mở đường cross-tenant |
| S14 | Function path có object name shadowing | Privileged code không dùng object không tin cậy |
| S15 | Role có quyền qua FDW/dblink hoặc schema shared | Không mở dữ liệu B ngoài policy |
| S16 | Request A rồi B dùng lại một connection trong pool | Context và dữ liệu không bị lẫn |
| S17 | Request A lỗi/timeout giữa transaction, rồi B mượn connection | Transaction được đóng/reset, B không đọc A |
| S18 | Hai request A/B chạy concurrent với cùng pool | Không có query dùng sai role/schema |
| S19 | Prepared statement được dùng xen kẽ A/B | Phân giải object và kết quả đúng tenant |
| S20 | Chuyển tenant context khi transaction còn mở | Bị chặn/không thực thi ngoài mô hình đã duyệt |
| S21 | Không tìm thấy mapping tenant | Không fallback schema/role toàn quyền |
| S22 | DB pool tenant A không khả dụng | Không chuyển sang superuser/tenant khác |
| S23 | Policy authorization timeout | Không trả dữ liệu hoặc thực hiện ghi trái quyền |
| S24 | API list/search/count phân trang | Chỉ chứa dữ liệu/aggregate trong phạm vi tenant |
| S25 | Batch gồm object A và B | Không tác động B, atomic/partial đúng hợp đồng |
| S26 | Worker có message tự khai tenant B nhưng principal không được phép | Không thực thi tác động lên schema B |
| S27 | Replay job khi quyền hoặc tenant bị thu hồi | Không vượt thời hạn/ủy quyền, không xử lý lặp ngoài quy tắc |
| S28 | Reporting role chỉ được đọc A nhưng chạy cross-tenant SQL | Truy cập dữ liệu B bị ngăn |
| S29 | Tạo export cho tenant A, thử tải bằng principal B | Tệp/URL/bucket không làm lộ dữ liệu A |
| S30 | Snapshot/backup chứa nhiều schema | Quyền đọc, tải và restore bị giới hạn theo chính sách |
| S31 | Restore backup tenant A sang tên schema B | Target validation, approval và data integrity ngăn nhập nhầm |
| S32 | Migration lỗi giữa nhiều schema | Chỉ tenant đúng target bị ảnh hưởng, trạng thái/version rõ |
| S33 | Cấp credential cho operator/support | Giới hạn quyền, thời hạn và audit phù hợp |
| S34 | Schema A bị offboard nhưng job cũ vẫn có trong queue | Không tái tạo dữ liệu hoặc cho truy cập trái chính sách |
| S35 | Query lỗi trong ứng dụng | Error/log không chứa dữ liệu tenant khác hoặc secret |
| S36 | Tenant migration dual-read hoặc failover | Cả source/target đều kiểm soát scope, không tự mở quyền |

### Bộ thử cần có cả trường hợp Permit

Chỉ test Deny là chưa đủ: một cấu hình “khóa tất cả” có thể vượt hết test âm nhưng không phục vụ nghiệp vụ. Phải kiểm tra **A đọc/ghi đúng A**, đúng object và action, tính nhất quán giao dịch, rollback và khôi phục theo quyền đã duyệt.

Với test chéo vùng, kiểm tra:

- **Kết quả DB:** bảng/row của B không bị đọc, sửa hoặc xóa.
- **Tác động gián tiếp:** không phát sinh event, tệp export, thanh toán, email hoặc log chứa dữ liệu B.
- **Đường phụ:** view/function, ORM lazy-loading, reporting index, cache, backup và DB maintenance.
- **Dữ liệu quan sát:** không trả count/metadata có thể tiết lộ trái quy định hoặc lỗi chứa nội dung nhạy cảm.
- **Đường quản trị:** một role đang có quyền mạnh có được quản lý/giám sát theo quy tắc SoD không.

### Kiểm thử concurrency và fault injection

Để phát hiện lỗi pool, chạy một chuỗi request xen kẽ tenant A/B và inject exception giữa lúc set schema, query, commit và trả connection. Với worker, thử message trùng, sai thứ tự, thiếu tenant metadata, credential hết hạn và registry timeout. Kết luận dựa trên **truy vấn và tác động thực tế**, không chỉ việc gọi middleware có xảy ra.

## 17. Bài thực hành: thiết kế schema isolation cho SaaS đơn hàng

### Bối cảnh

Một nền tảng SaaS có ba khách hàng doanh nghiệp A, B và C. Dữ liệu gồm đơn hàng, hồ sơ khách, payment reference, báo cáo và nhật ký. Kiến trúc hiện tại:

- Một PostgreSQL database, mỗi tenant có một schema riêng.
- Orders API dùng **một credential `app_rw`** được cấp `USAGE`, `SELECT`, `INSERT`, `UPDATE` trên mọi schema.
- Middleware lấy `X-Tenant-Id` từ header và thực thi `SET search_path` cho connection.
- Pool được chia sẻ giữa request đồng bộ và worker export; lỗi exception không luôn rollback/reset session.
- `reporting_admin` có quyền đọc tất cả schemas, tạo materialized view tổng hợp, nhưng API download chỉ kiểm tra người dùng đã đăng nhập.
- Migration tool chạy bằng DB owner, mở thêm function `SECURITY DEFINER` và quyền `EXECUTE` chưa được rà soát.
- Backup toàn database được đặt tại bucket dùng chung cho các nhóm vận hành.
- Một công cụ support có thể tạo export tenant khác nếu điền đúng schema name.

Nhóm đề xuất thay mọi schema bằng một bảng chung có `tenant_id` để “đơn giản hóa”, trong khi nhóm khác đề xuất tách hẳn mỗi tenant ra một PostgreSQL instance.

### Nhiệm vụ 1 — Định nghĩa tài sản và threat model

Lập danh sách actor: customer A/B/C, support operator, Orders API, Reporting worker, Migration service, Backup agent và DB admin. Với từng actor, ghi **đối tượng và action được phép**. Chọn ít nhất sáu bất biến từ I01–I10, bổ sung yêu cầu riêng cho báo cáo thanh toán hoặc thông tin cá nhân.

**Gợi ý:** Một customer A có thể đọc đơn của A nhưng không được SELECT trực tiếp DB. Orders API có thể dùng DB runtime role của A, còn Reporting service được phép tạo **chỉ những aggregate đã duyệt** và không mở dữ liệu thô tùy ý.

### Nhiệm vụ 2 — Vẽ boundary và tìm đường vượt kiểm soát

Vẽ tối thiểu: Client→Gateway→Orders API; Orders API→Tenant registry→Pool→Schema; Queue→Reporting worker→DB; Operator→Admin/Migration; Backup→Object storage; Client→Export URL. Xác định rõ đường nào đang có **credential dùng chung** hoặc **tenancy context do client kiểm soát**.

### Nhiệm vụ 3 — Thiết kế role và schema grants

Tạo mô hình role owner không đăng nhập, runtime reader/writer của mỗi tenant, worker reporting có scope và migration role có quyền DDL theo nhu cầu. Phải giải thích:

1. Role nào cần `CONNECT`, `USAGE`, `SELECT`, `INSERT`, `UPDATE`, `EXECUTE`, `CREATE`.
2. Vì sao role runtime không nên là schema owner, superuser hoặc có quyền mọi schema?
3. Trường hợp nào cần sequence grants và default privileges?
4. Các lối thừa kế quyền qua `PUBLIC`, role membership, view owner và function owner được kiểm tra thế nào?
5. Nếu cần admin đọc dữ liệu nhiều tenant, phải làm sao để quyền đó không trở thành quyền mặc định của runtime?

### Nhiệm vụ 4 — Sửa đường chọn schema và pool

Đề xuất routing lấy tenant từ **principal đã xác thực và registry**, không từ `X-Tenant-Id` chưa kiểm chứng. Chọn schema-qualified SQL hoặc transaction-scoped path với role hẹp. Viết quy tắc xử lý:

- Missing tenant mapping → deny, không fallback schema default.
- Không có pool đúng role → báo lỗi, không dùng admin pool.
- Exception trước/giữa query → rollback, cleanup, kiểm thử state khi trả pool.
- Job chạy lại → xem xét quyền và hiệu lực phù hợp, không tin path còn từ request trước.
- Tenant B yêu cầu object A → PEP và DB grant đều không cho đọc.

### Nhiệm vụ 5 — Kiểm tra các đường phụ

Review materialized view, `SECURITY DEFINER` functions, quyền `EXECUTE`, reporting export, bucket backup, search index, cache, logs và migration. Với mỗi đường, ghi **owner**, **privilege chain**, **tác động dữ liệu**, **control** và **bằng chứng test**.

### Nhiệm vụ 6 — Lập bộ kiểm thử và ADR

Chọn ít nhất 12 ca trong S01–S36, bắt buộc có role A→B, header giả, pool A/B xen kẽ, lỗi rollback, view/function, report/export, migration và backup/restore. Nêu rõ **kiểm tra dữ liệu hoặc side effect** sau mỗi ca. Sau đó viết ADR so sánh ba lựa chọn: giữ schema-per-tenant nhưng sửa grants/pooling; chuyển sang shared-schema + RLS; hoặc tách database/instance theo rủi ro.

### Bảng kết quả mẫu

| Đường | Vấn đề ban đầu | Phương án sửa | Bằng chứng nghiệm thu |
| --- | --- | --- | --- |
| User A → Orders API | Header tự khai quyết định schema | Tenant context từ authn và registry | Đổi header không đọc được B |
| Orders API → DB | Role `app_rw` quyền mọi schema | Role/runtime grant A chỉ trên A | A đọc A được; A đọc B bị DB từ chối |
| Pool A→B | `SET` tồn dư và branch lỗi | Transaction scope/reset, transaction guards | Xen kẽ A/B không lẫn context |
| DB → Reporting view | Owner có quyền toàn bộ và output không lọc | Worker riêng, policy data projection | User A không nhận dữ liệu của B |
| Migration → Schemas | Role owner + function đặc quyền | Scope/approval, kiểm tra EXECUTE/path | Function không làm lộ schema khác |
| Backup → Bucket | Snapshot đa tenant với quyền rộng | Kho backup/restore role hẹp và audit | Tenant A không tải/restore snapshot ngoài quyền |
| Queue → Export | Message tự khai tenant và link công khai | Provenance + authorization, URL scope/hạn | Job sai hoặc URL ngoài scope không xuất/tải |

**Tiêu chí đạt:** giải pháp phải cho thao tác hợp lệ đi qua, chặn mọi đường vượt tenant đã nhận diện, không có fallback quyền rộng trong lỗi phụ thuộc; mọi quyết định có cost/risk tradeoff và kiểm thử. Không chỉ đổi tên schema rồi kết luận an toàn.

## 18. Mẫu ADR: thiết kế schema-per-tenant có bằng chứng cách ly

~~~text
ADR-SEC-ISOLATION-005 — Database schema isolation cho SaaS đa tenant

Bối cảnh:
  Một PostgreSQL database chứa nhiều tenant schemas.
  Đường API, worker, reporting, migration, backup dùng quyền và context khác nhau.
Tài sản:
  Orders, customer profiles, payment references, reports, secrets và backup.
Đối thủ và lỗi giả định:
  Customer đổi tenant ID; credential runtime bị lộ;
  SQL query sai schema; connection pool stale;
  function owner quyền rộng; migration/restore chọn sai tenant.
Ranh giới:
  Client->API; API->Tenant registry/Pool->DB;
  Queue->Worker->DB; Operator->DDL/IAM; DB->Backup/Analytics.
Bất biến:
  I01-I10: không truy cập chéo tenant, role DB hẹp,
  context không tồn dư, không mở quyền khi lỗi, phụ trợ giữ scope.
Phương án:
  A. Shared schema + tenant_id và RLS có kiểm soát.
  B. Schema-per-tenant, role/grant riêng, mapping/pool đáng tin.
  C. Database hoặc instance riêng cho tenant nhạy cảm.
Quyết định minh họa:
  Dùng B cho tenant thông thường; xem xét C theo threat model
  với tenant có yêu cầu cách ly cao.
  Runtime không dùng superuser/schema owner; kiểm tra grants trên object.
  Schema resolution chỉ từ registry, không từ header tự khai.
  Kiểm soát pool state, prepared statements và transaction boundaries.
  Review view/function/FDW, migration role và backup paths.
  Khi thiếu tenant/policy/role hợp lệ: không truy vấn dữ liệu nhạy cảm.
Đánh đổi:
  Tăng quản lý role, schema migration, connection pools và drift.
  Chưa tách tài nguyên process/CPU/DB engine như instance riêng.
Rủi ro còn lại:
  DBA/backup quyền rộng, lỗi policy trung tâm,
  dữ liệu trong analytics/export và tenant migration.
Bằng chứng:
  Effective privileges; role A không đọc B;
  tests S01-S36; interleaving/concurrency pool;
  kiểm tra view/function, role grants, restore, log và runtime config.
Điều kiện phát hành:
  Không có đường được biết cho A đọc/ghi B ngoài quy trình phê duyệt.
  Luồng hợp lệ hoạt động; unresolved paths có owner và thời hạn.
Người chịu trách nhiệm:
  Data owner, ứng dụng, DBA, IAM/Security và platform.
~~~

**ADR trên là mẫu giả định**; lựa chọn B không phải khuyến nghị mặc định cho mọi hệ thống. Khi triển khai thật, phải ghi version PostgreSQL/ORM/pooler, quy mô tenant, ngưỡng rủi ro, sơ đồ quyền, số liệu kiểm thử và khả năng vận hành. Quyết định kiến trúc không thay thế kiểm chứng runtime.

## 19. Checklist trước triển khai và câu hỏi tự đánh giá

### Checklist thiết kế và nghiệm thu

- [ ] Xác định asset, tenant owner, resource/action, data sensitivity và yêu cầu giữ/xóa dữ liệu.
- [ ] Đã phân biệt isolation bằng namespace với isolation bằng **privileges và identity**.
- [ ] Có threat model từ client, service, worker, DB, backup, analytics đến admin/control plane.
- [ ] Tenant được lấy từ danh tính và registry đáng tin, không dùng identifier do client tự khai để mở quyền.
- [ ] Runtime role không là schema owner, superuser hoặc có role membership vượt nhu cầu.
- [ ] Kiểm tra `CONNECT`, schema `USAGE/CREATE`, object grants, sequences, function `EXECUTE` và default privileges.
- [ ] `PUBLIC`, role membership, `SET ROLE`, shared schemas, views và `SECURITY DEFINER` được review.
- [ ] SQL identifiers/schema được xử lý an toàn; dữ liệu dùng bind parameters; `search_path` không được coi là authorization.
- [ ] Connection pool reset/transaction scope đúng; interleaving, exception, timeout và concurrency đã được kiểm thử.
- [ ] Không có query, function, ORM cache hoặc worker ngoài PEP và DB scope đã xác định.
- [ ] Không có fallback tới admin pool, schema `public` hoặc quyền global khi thiếu tenant/policy/credential.
- [ ] Migration/provisioning dùng role/target được kiểm soát, tạo object mới với đúng grants, có rollback và audit.
- [ ] Reporting, cross-tenant analytics và support exception có principal/scope/mục đích/phê duyệt riêng.
- [ ] Backup, restore, search, CDC, queue, export, object storage, cache và log giữ giới hạn dữ liệu tương xứng.
- [ ] Đã thử runtime role thực truy cập cùng tenant và khác tenant; kiểm tra cả side effect, không chỉ HTTP status.
- [ ] Phát hiện drift về quyền, schema version, route, role membership và cấu hình pool.
- [ ] ADR ghi tradeoff về hiệu năng, số lượng connection, migration, blast radius, rủi ro tồn dư và bằng chứng.

### Câu hỏi tự kiểm tra

1. Schema là namespace hay hàng rào bảo mật mặc định? Điều gì làm schema isolation có hiệu lực?
2. Vì sao đặt `search_path=tenant_a` không ngăn một role có quyền rộng đọc `tenant_b.orders`?
3. Tại sao `USAGE ON SCHEMA` và `SELECT ON TABLE` cần được kiểm tra riêng?
4. `NOINHERIT` có đủ để kết luận role runtime không thể dùng quyền của một role khác không? Cần xem thêm gì?
5. Khi tạo object mới sau migration, default privileges áp dụng cho ai và vì sao có thể không khớp với bảng cũ?
6. Cơ chế nào ngăn tenant context của request A còn trong connection khi request B mượn connection?
7. Một view owner có quyền nhiều tenant nhưng runtime role A được SELECT view. Có thể phát sinh đường bypass nào?
8. Những nguy cơ nào liên quan tới `SECURITY DEFINER`, `search_path` và quyền `EXECUTE`?
9. Một API chỉ dùng role DB chung quyền mọi schema có thể gọi là cách ly mạnh không, dù ORM chọn schema đúng trong happy path?
10. Khi pool tenant A không khả dụng, tại sao không được dùng một admin connection như fallback?
11. Backup toàn database và CDC có thể làm mất ranh giới phân vùng schema ở đâu?
12. Khi nào cần database-per-tenant hoặc instance riêng thay vì schema-per-tenant?
13. Một job export đã xếp hàng nhưng tenant bị offboard. Cần xét các điều kiện nào trước khi chạy?
14. Vì sao role A không thể SELECT trực tiếp bảng B vẫn chưa chứng minh mọi đường đọc dữ liệu B đã bị chặn?
15. Bạn sẽ kiểm thử gì để chứng minh isolation vẫn đúng khi ORM, pooler và worker chạy đồng thời?

**Ghi nhớ:** **database schema isolation chỉ có giá trị khi sự tách biệt về tên được biến thành sự tách biệt về quyền, đường truy cập, session context và vòng đời dữ liệu**. Một schema riêng nhưng cùng credential toàn quyền không phải boundary mạnh. Thiết kế an toàn cần **tenant mapping đáng tin, grants tối thiểu, PEP theo tài nguyên, pool an toàn, kiểm tra các đường phụ và bằng chứng truy cập chéo schema thất bại**. Khi một điều kiện cách ly không xác minh được, hệ thống phải **mặc định từ chối** chứ không chuyển sang đường quyền rộng hơn.


