# Phân tách tài khoản đọc, ghi, quản trị và tác vụ chuyển đổi dữ liệu

Trong module **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS**, ứng dụng Java truy cập nhiều mô hình NoSQL: MongoDB (document), Redis (key-value), Cassandra (wide-column) và Neo4j (graph). Mỗi hệ quản trị có mô hình **xác thực và phân quyền riêng**. Tuy nhiên, nguyên tắc thiết kế chung của chương **Bảo mật truy cập** là: **một thành phần chỉ nhận các quyền cần thiết để hoàn thành nhiệm vụ của chính nó**, không sử dụng cùng tài khoản quản trị cho HTTP API, worker ghi dữ liệu và công cụ chuyển đổi schema.

Giả sử một Java API chỉ cần hiển thị trạng thái đơn hàng. Nếu API kết nối MongoDB bằng tài khoản có quyền xóa collection, chỉnh sửa tài khoản, tạo index và thao tác mọi database, thì một lỗ hổng SQL/NoSQL injection, lỗi lập trình hay rò rỉ biến môi trường có thể biến một đường đọc thành sự cố phá hủy dữ liệu. Phân tách danh tính giúp giới hạn **blast radius** của mỗi lỗi. Nhưng nó **không tự thay thế** xác thực người dùng, kiểm tra tenant và điều kiện nghiệp vụ.

**Thông điệp chính:** *Phân quyền theo danh tính của workload, theo tài nguyên và theo hành động; dành quyền quản trị/chuyển đổi dữ liệu cho tiến trình riêng có thời hạn, có dấu vết và có quy trình phê duyệt. Không dùng một tài khoản “đọc/ghi/quản trị tất cả” để cho tiện.*

## Mục tiêu học tập

Sau bài này, người học có thể:

- Thiết kế **service identities** riêng cho đọc, ghi, quản trị, migration/backfill và các tác vụ đồng bộ dữ liệu.
- Lập **ma trận quyền** theo use case, database/collection/key pattern/table/graph và môi trường.
- Giải thích giới hạn của **MongoDB roles**, **Redis ACL**, **Cassandra role-based access control** và **Neo4j privileges**; không giả định các hệ cùng đơn vị cấp quyền.
- Cấu hình Java clients/pools, quản lý secret và TLS mà không chèn mật khẩu vào source code, Git, logs hoặc URL chia sẻ.
- Vận hành migration theo **expand → migrate/backfill → verify → contract**, tách credential khỏi application runtime.
- Viết **kiểm thử phủ định**: tài khoản đọc phải bị từ chối khi ghi; tài khoản ghi không được tạo user/drop schema; tài khoản migration hết quyền sau job.
- Xử lý lỗi quyền như một lỗi cấu hình/bảo mật cần điều tra, không tự fallback sang tài khoản admin.

Các lệnh quản trị trong bài **chỉ là ví dụ cho môi trường lab**, có placeholder không phải mật khẩu sử dụng thật; cú pháp, quyền và khả năng phân quyền chi tiết thay đổi theo phiên bản, edition và dịch vụ cloud. Trước khi áp dụng production phải xác nhận tài liệu chính thức, database version và cấu hình xác thực đang chạy. Không chạy thao tác phân quyền hay reset tài khoản trên môi trường chung khi chưa có phê duyệt.

## 1. Bắt đầu từ tài sản, rủi ro và ranh giới tin cậy

### 1.1. Một hệ thống Java có nhiều đường truy cập dữ liệu

~~~text
                           Human administrator
                                   |
                                   v
                              Admin console
                                   |
      HTTP requests                | time-bound operations
            |                      |
            v                      v
    API / BFF services       Schema migration job
       /          \\                |
  GET/read      commands           |
      |            |               |
      v            v               v
  READ identity WRITE identity  MIGRATION identity
      |            |               |
      +------------+---------------+
                   |
          NoSQL databases
  MongoDB / Redis / Cassandra / Neo4j
                   ^
                   |
          CDC / projector identity
                   ^
                   |
             Outbox / event log
~~~

Đây là sơ đồ **vai trò logic**, không nhất thiết mọi service phải giữ đồng thời một kết nối tới cả bốn kho. Một API chỉ đọc MongoDB không cần credential Neo4j. Một worker chuyển event MongoDB sang Neo4j thường cần **quyền đọc có giới hạn tại nguồn và quyền ghi có giới hạn tại đích**; không cần quyền quản trị hai hệ.

### 1.2. Những kiểu sự cố phải được giới hạn

| Rủi ro | Khi dùng tài khoản toàn quyền | Khi phân tách đúng |
| --- | --- | --- |
| API đọc bị khai thác | Attacker có thể xóa dữ liệu/đổi schema | Chỉ có quyền đọc trên tập tài nguyên được cấp |
| Bug trong worker ghi | Có thể tạo/drop user/index | Chỉ được ghi tại collection/table/graph đích |
| Credential CI bị lộ | Có thể truy cập toàn cluster vô hạn | Credential migration riêng, hết hiệu lực và phạm vi hẹp |
| Truy vấn nhầm tenant | Có thể đọc mọi tenant nếu role rộng | Tenant isolation mạnh hơn bằng resource scope, nhưng **vẫn phải có business authorization** |
| Worker CDC chạy sai | Có thể sửa nguồn và đích | Nguồn chỉ đọc/stream, đích chỉ write đúng projection |
| Lệnh backfill sai | Có thể phá toàn DB | Giới hạn table/collection và có guard/preview/rollback |
| Một secret bị lộ | Toàn bộ ứng dụng và admin bị ảnh hưởng | Chỉ những quyền gắn với principal bị lộ, có thể revoke riêng |

Mục tiêu không phải “không có bất kỳ credential nào có quyền cao”. Mục tiêu là **đưa quyền cao vào đúng tiến trình, đúng thời điểm, đúng tài nguyên, đúng người phê duyệt** và giữ runtime path thông thường không sở hữu chúng.

### 1.3. Ba lớp bảo vệ không được đánh đồng

1. **Identity của người dùng:** actor nào gọi HTTP API, có những role/claims nào?
2. **Identity của service:** Java process dùng credential nào kết nối tới MongoDB/Redis/Cassandra/Neo4j?
3. **Quy tắc dữ liệu:** actor có được xem Order O-101 của tenant A, sửa trường trạng thái, hay xóa liên kết graph này không?

Database role `read` thường chỉ biết service được phép thực hiện một loại lệnh trên một tài nguyên; nó **không tự biết** người dùng HTTP hiện tại có thuộc tenant A, có được hoàn tiền hoặc có bị khóa tài khoản không. Ngược lại, `@PreAuthorize` ở Java không bù cho một database credential có quyền `DROP DATABASE` bị lộ.

## 2. Phân tách danh tính theo workload thay vì chia sẻ superuser

Một hệ thống tối thiểu nên cân nhắc các identity sau:

| Danh tính logic | Công việc | Quyền tối đa kỳ vọng | Không nên có |
| --- | --- | --- | --- |
| `order-api-reader` | API lấy Order, tìm trạng thái | Đọc Order/projection cần thiết | Insert/update/delete, DDL, quản lý user |
| `order-command-writer` | Áp command đã được kiểm tra | Read cần thiết + insert/update giới hạn vào Order | Drop collection, create user, grant role, quản trị cluster |
| `order-history-consumer` | Ghi history/read model | Đọc stream/outbox được phép + ghi history đích | Quyền sửa Order gốc nếu chỉ là projector |
| `data-backfill-runner` | Di chuyển dữ liệu theo kế hoạch | Đọc nguồn và ghi đích theo job, có thể cần quyền metadata hẹp | Admin toàn cluster và credential tồn tại mãi |
| `schema-migrator` | Tạo index/table/constraint theo release | DDL scoped theo schema/collection/graph | Đọc secrets hoặc data ngoài phạm vi migration |
| `db-operator` | Backup, restore, monitor, rotation | Quyền tác vụ vận hành tương ứng | Dùng từ HTTP application |
| `security-admin` | Tạo account/role, cấp và thu hồi quyền | Quyền quản trị IAM/DB security | Truy cập luồng xử lý nghiệp vụ mặc định |
| `break-glass-admin` | Khôi phục khẩn cấp có kiểm soát | Quyền cao trong phiên ngắn | Credential thường trực trong pod/job |

Các tên là **mẫu đặt tên**, không phải built-in roles của bốn database. Một triển khai có thể tách thêm `inventory-reserver`, `fraud-readonly`, `audit-reader` hoặc `billing-writer` theo **phạm vi dữ liệu và nghiệp vụ khác nhau**. Không tạo quá nhiều tài khoản thiếu owner; mỗi tài khoản cần mục đích, người chịu trách nhiệm, vòng đời và chính sách thu hồi.

### 2.1. Tách theo ứng dụng, môi trường, loại tác vụ và tài nguyên

~~~text
prod/order-api-reader        ≠ staging/order-api-reader
prod/order-api-reader        ≠ prod/inventory-api-reader
prod/order-api-reader        ≠ prod/order-command-writer
prod/order-command-writer    ≠ prod/schema-migrator
human/alice                  ≠ service/order-api
~~~

Một secret dùng chung cho dev/staging/prod làm tăng blast radius; một credential shared giữa nhiều services làm mất khả năng truy nguồn log và khó revoke riêng. **Tên role** có thể dùng chung, nhưng **principal/credential** nên có ownership và lifecycle riêng.

### 2.2. Role và principal là hai khái niệm

**Role** mô tả một nhóm quyền. **Principal/account** là thực thể đã xác thực được gắn role đó. Có thể nhiều service accounts cùng thuộc một role đọc; nhờ vậy sửa policy có hệ thống. Nhưng không nên để mọi service dùng **chung một username/password**, vì log/audit không phân biệt được ai đã gửi command.

~~~text
role: commerce_order_reader
  - read orders within selected resource scope

principal: prod-orders-http-read
  -> commerce_order_reader

principal: prod-reconciliation-read
  -> commerce_order_reader

principal: prod-orders-command
  -> commerce_order_writer (separate role/secret)
~~~

### 2.3. Quyền thừa thường ẩn trong tiện ích

Một người phát triển có thể cấp `readWrite` hoặc `admin` vì ORM startup “tự tạo index”, driver “thực hiện metadata discovery”, health check “cần một command” hoặc integration test “thiếu permission”. Thay vì mở toàn quyền:

1. Xác định **lệnh thực sự bị từ chối**, tài nguyên và giai đoạn chạy.
2. Kiểm tra có thể chuyển việc tạo index/schema sang **migration job** hay không.
3. Kiểm tra driver cần quyền metadata/handshake nào theo phiên bản.
4. Cấp **đúng quyền hẹp** hoặc đổi cách health check, không tự chuyển runtime thành admin.
5. Thêm negative test để không bị “mở quyền lại” ở release sau.

## 3. Xây ma trận quyền dựa trên command và tài nguyên

Một bản thiết kế phân quyền phải mô tả **ai làm gì trên cái gì**. Ví dụ cho nghiệp vụ Order:

| Workload | Đọc Order | Ghi Order | Đọc event log | Ghi history/graph | Tạo index/schema | Tạo user/grant |
| --- | :---: | :---: | :---: | :---: | :---: | :---: |
| HTTP read service | ✓ | — | — | — | — | — |
| Order command service | ✓ | ✓ | — | — | — | — |
| CDC publisher | Theo yêu cầu | — | ✓ | — | — | — |
| History projector | — | — | ✓ | ✓ tại đích | — | — |
| Schema migration job | Theo migration | Có giới hạn nếu backfill | — | Có giới hạn | ✓ scoped | — |
| Database security admin | Không mặc định | Không mặc định | — | — | Theo nhiệm vụ | ✓ |
| Break-glass session | Theo incident | Theo incident | Theo incident | Theo incident | Theo incident | Theo incident |

Trong ma trận, dấu ✓ **không bao giờ** có nghĩa “mọi database, mọi collection, mọi key”. Phải cụ thể hóa tới:

- MongoDB: database, collection, action (`find`, `insert`, `update`, `remove`, `createIndex`...).
- Redis: username, commands/command categories, key patterns và channel patterns nếu dùng Pub/Sub.
- Cassandra: keyspace/table/role và resource permissions (ví dụ `SELECT`, `MODIFY`, `ALTER`).
- Neo4j: database, graph, label/relationship type/property và các privilege được edition/version hỗ trợ.

### 3.1. Ghi rõ quyền đọc cần cho quá trình ghi

Một writer thực tế có thể cần đọc phiên bản hiện tại, tra receipt idempotency, hoặc xem row tồn tại. Không bắt buộc writer phải **write-only tuyệt đối** nếu business flow yêu cầu read. Quy tắc là **chỉ cấp read phạm vi writer thật sự cần**; không biến writer thành reader toàn hệ.

### 3.2. Không gán quyền từ HTTP verb một cách máy móc

`GET /orders` có thể làm ghi audit, cache refresh hoặc rate-limit counter. `POST /search` có thể chỉ đọc. Database role nên dựa trên **thao tác thật sự chạy ở backend**, không dựa vào tên HTTP method. Tách audit/cache mutation sang adapter/worker phù hợp thay vì cấp toàn quyền Order DB cho endpoint tìm kiếm.

### 3.3. Rà ngược từ truy vấn đến quyền

~~~text
API route + trusted principal
      |
      v
Application command/query
      |
      v
DAO / driver method
      |
      v
Database resource + operation
      |
      v
Expected allow/deny
~~~

Một cách làm hiệu quả là duy trì **test-driven permission manifest** gồm expected allowed operations và expected denied operations. Sau mỗi migration hoặc đổi driver, chạy integration tests trên một môi trường cô lập với **chính principal production-like**, không dùng admin account cho test rồi suy luận read-only cũng hoạt động.

## 4. Lớp xác thực người dùng và lớp database authorization

### 4.1. Ví dụ bỏ lọt tenant

Sai:

~~~java
OrderDoc findOrder(String orderId) {
    return orders.find(eq("_id", orderId)).first();
}
~~~

Giả sử principal của Java chỉ có quyền `find` trong collection `orders`, nó vẫn có thể đọc **Order của tenant khác** nếu query không bị scope và DB không có policy row-level phù hợp. Role đọc không phải chính sách tenant.

Đường đọc tối thiểu:

~~~java
OrderDoc findOrder(
        String authorizedTenantId, String orderId) {
    return orders.find(and(
        eq("tenantId", authorizedTenantId),
        eq("_id", orderId)
    )).first();
}
~~~

`authorizedTenantId` phải được xác định từ **security context đã xác thực** và policy của ứng dụng; không trực tiếp tin `X-Tenant-Id` do user tùy ý gửi. Việc bind parameters chống injection **không tự cấp quyền**.

### 4.2. Service identity không thay business approval

Một writer được DB cho phép `update` trên `orders` vẫn có thể thay nhầm `status` từ `CANCELLED` sang `PAID`. Database không tự hiểu state machine Order. Ứng dụng phải xác minh:

- Actor có quyền thực hiện action không?
- Order thuộc đúng tenant?
- Transition từ trạng thái cũ sang mới có hợp lệ?
- Version/precondition có bảo vệ cập nhật đồng thời không?
- Operation ID/idempotency có chống gửi lặp?
- Việc xác nhận giao dịch lấy bằng chứng từ **source-of-truth**, không từ Redis cache/search projection?

### 4.3. Quyền kiểm tra lại khi dữ liệu thay đổi

Đọc quyền một lần ở đầu HTTP request chưa đủ cho mọi workflow dài. Nếu ACL bị thu hồi hoặc object đổi owner, cần quy định lúc nào kiểm tra lại, token/policy freshness và transaction semantics. Với private data hoặc lệnh không thể đảo ngược, **fail-closed** khi không thể xác minh quyền theo threat model; không tự fallback sang credential admin để “đảm bảo uptime”.

## 5. Quy trình cấp quyền có kiểm soát

Một manifest logic giúp security admin review:

~~~yaml
identity: prod-order-command
ownerTeam: order-platform
environment: production
purpose: "Apply validated order state transitions"
expiresAt: null
authentication: "secret-manager-managed"
resources:
  - engine: mongodb
    database: commerce
    collection: orders
    actions: [find, insert, update]
  - engine: mongodb
    database: commerce
    collection: operation_receipts
    actions: [find, insert]
deniedExamples:
  - mongodb: "drop collection or database"
  - mongodb: "create role/user or grant privileges"
  - redis: "not required, no Redis credential issued"
reviewCadence: "quarterly"
~~~

Đây là **mẫu policy manifest minh họa**, không phải format được bốn DB tự nhận. `expiresAt: null` ở đây thể hiện identity sản xuất dài hạn với **secret rotation bắt buộc** và owner rõ ràng; với migration/break-glass nên có thời hạn ngắn. Các động từ permission là mục tiêu thiết kế, chưa chứng minh đúng nếu chưa kiểm tra role thực tế và negative tests.

### 5.1. Dòng đời service principal

~~~text
Ticket / approved change request
   -> define owner, resource and actions
   -> peer/security review
   -> provision identity + narrow roles
   -> store secret / workload identity
   -> test ALLOW and DENY
   -> deploy and monitor auth errors
   -> periodically review / rotate
   -> revoke when workload retired
~~~

**Tài khoản vô chủ** hoặc credential cấp rồi không bao giờ thu hồi là một dạng nợ bảo mật. Người quản trị cần inventory danh tính theo ứng dụng/môi trường/đội phụ trách, lần dùng cuối và ngày rotation, không chỉ tên database user.

### 5.2. Tài khoản con người và tài khoản máy khác nhau

Con người dùng tài khoản cá nhân thông qua SSO/MFA và hoạt động quản trị có audit; service dùng credential máy hoặc workload identity được cấp cho process. Không share tài khoản người quản trị để CI chạy migration; cũng không cấp một human account permanent superuser chỉ để hỗ trợ debug.

### 5.3. Ngăn privilege creep

Khi một ứng dụng báo `Unauthorized`, không nên “thêm role admin tạm để thử” rồi quên thu hồi. Quy trình là xác định quyền thiếu thật, chỉnh migration/health check/connection config hoặc bổ sung **action nhỏ nhất trên resource nhỏ nhất**, có expiry/review và negative tests xác nhận các quyền nguy hiểm vẫn bị từ chối.

## 6. MongoDB: phân quyền theo database, collection và privilege action

MongoDB có **users** (principal) gắn **roles**; mỗi role gồm quyền theo **resource** và **action**. Các built-in roles như `read`, `readWrite`, `dbAdmin`, `userAdmin`, `clusterMonitor` hay `root` có mức truy cập khác nhau. Chọn đúng role không có nghĩa mọi deployment đều cần custom role, nhưng với ứng dụng có yêu cầu giới hạn chặt chẽ, **custom role trên collection cụ thể** thường dễ chứng minh blast radius hơn một role rộng trên database.

### 6.1. Phân biệt `read` và `readWrite`

| Mục tiêu | Lựa chọn cần cân nhắc | Không nên hiểu |
| --- | --- | --- |
| Đọc một database được phép | Built-in `read` hoặc custom `find` | Có thể viết, tạo user hoặc đổi schema |
| CRUD một database | `readWrite` hoặc custom quyền theo collection | Writer nào cũng cần quyền xóa mọi collections |
| Tạo/sửa index, schema/collection metadata | Quyền DDL hoặc role quản trị DB hẹp | Runtime CRUD phải chạy bằng `dbAdmin` |
| Quản lý users/roles | User/role management privileges, tài khoản bảo mật riêng | `userAdmin` là quyền “nhỏ”, không nguy hiểm |
| Giám sát server | Quyền monitor hẹp | Monitoring agent cần `root` |

Chú ý: `userAdmin` hoặc quyền quản lý roles/users có thể **cho phép nâng quyền gián tiếp** bằng cấp role mới; không coi đó là một dạng reader. `dbAdmin` tập trung quản trị tài nguyên DB và metadata, không đồng nghĩa với tài khoản app; các quyền chính xác của built-in roles cần kiểm tra theo MongoDB/server/Atlas version.

### 6.2. Tạo role chỉ đọc một collection

Trong **mongosh tại môi trường lab** bằng account có quyền tạo role:

~~~javascript
use commerce

db.createRole({
  role: "orders_reader",
  privileges: [{
    resource: { db: "commerce", collection: "orders" },
    actions: ["find"]
  }],
  roles: []
});
~~~

Role này minh họa một backend reader chỉ được `find` trên `commerce.orders`. Một application có thể cần đọc `order_receipts` hoặc nhiều collections khác; khi đó cấp từng resource cụ thể theo use case, không cấp `find` cả cluster chỉ để tránh lỗi cấu hình.

**Kiểm thử phủ định bắt buộc:** với principal gắn role này, `find` đúng collection phải chạy; `insertOne`, `updateOne`, `deleteOne`, `createIndex` và `drop` phải bị từ chối. Một application startup cố tạo index bằng reader role là **dấu hiệu cần chuyển DDL sang migration**, không phải lý do cấp DDL cho reader.

### 6.3. Tạo role cho writer không có DDL

~~~javascript
use commerce

db.createRole({
  role: "orders_command_writer",
  privileges: [
    {
      resource: { db: "commerce", collection: "orders" },
      actions: ["find", "insert", "update"]
    },
    {
      resource: {
        db: "commerce", collection: "operation_receipts"
      },
      actions: ["find", "insert"]
    }
  ],
  roles: []
});
~~~

Ứng dụng writer có thể đọc Order để kiểm tra version và ghi receipt, nhưng **không** được `remove`, `dropCollection`, `createIndex`, `createUser` hay cấp roles. Nếu nghiệp vụ thực sự cần xóa một loại document, cân nhắc adapter/principal riêng có quyền `remove` đúng collection; không mở quyền xóa trên mọi collection.

**Một giới hạn quan trọng:** MongoDB privilege action `update` trên collection **không tự giới hạn field được sửa** hoặc state transitions. Nếu writer có quyền update Order, nó vẫn có thể sửa một số field không mong muốn trừ khi có tầng bảo vệ khác (validation/schema, domain policy, separate collections...). Phải bảo vệ **business invariant** bằng input validation, conditional updates/version và audit.

### 6.4. Principal độc lập cho reader và writer

Ví dụ cấp user cho role đã tạo bằng mongosh được quản trị an toàn:

~~~javascript
use commerce

// Chạy trong công cụ quản trị có secret nhập tương tác.
db.createUser({
  user: "svc_orders_read",
  pwd: passwordPrompt(),
  roles: [{ role: "orders_reader", db: "commerce" }]
});

db.createUser({
  user: "svc_orders_write",
  pwd: passwordPrompt(),
  roles: [{
    role: "orders_command_writer", db: "commerce"
  }]
});
~~~

`passwordPrompt()` là helper tương tác của mongosh; một môi trường provisioning tự động thường tích hợp secret manager/IAM thay vì chờ prompt. Không commit mật khẩu, không để password trong shell history; tránh dùng `pwd: "123456"` trong script. Nếu dùng Atlas, UI/API cấp database users và roles có khả năng hoặc giới hạn khác self-managed; phải map lại control plane thay vì giả định mọi `db.createRole` đều được phép trong mọi managed tier.

### 6.5. Migration MongoDB cần quyền khác CRUD

Một release có thể cần:

~~~text
Create index on orders(tenantId, orderId)
Add / change document validator
Backfill sourceVersion field in older Order documents
Verify counts, duplicates and query plans
~~~

Tác vụ tạo index cần quyền `createIndex` tương ứng, thay validator có thể cần `collMod`, backfill có thể cần `find/update` trên collection. Không cấp chúng vào `orders_command_writer` chỉ vì application deploy tự gọi `ensureIndex`. Tạo **migration identity** có permission scoped, chạy theo change ticket/maintenance window, revoke sau hoàn tất.

Nếu migration cần tạo collection mới, quyền đó khác với `createIndex` trên collection hiện có. Nếu cần `dropIndex`/`dropCollection` cho giai đoạn contract, xử lý như bước **nguy cơ cao** với backup/rollback và approval riêng.

### 6.6. Change streams và CDC cần đặc quyền được xác định riêng

Một consumer dùng MongoDB change streams có thể cần `find` và `changeStream` trên resource được theo dõi theo server/version. Không gán mặc định `root` cho CDC worker vì “stream không đọc được”. Xác định stream trên collection, database hay deployment; kiểm tra role/permissions tương ứng, resume tokens, độ trễ, quyền đọc nội dung event và phạm vi dữ liệu cần đồng bộ.

Đọc change stream từ MongoDB **không cấp quyền ghi** Redis, Cassandra hoặc Neo4j. Projector giữ **credential khác cho đích**, chỉ được cập nhật read model mà nó sở hữu.

### 6.7. MongoDB authorization không chứng minh tenant isolation

Nếu nhiều tenants cùng lưu trong một collection, reader role `find` trên collection có thể truy vấn tất cả documents; filter `tenantId` thuộc ứng dụng. Khi threat model đòi cách ly mạnh giữa tenant, cân nhắc database/collection separation, database-native controls, network isolation hoặc kiến trúc riêng thay vì chỉ dựa vào `tenantId` trong query. Mọi thay đổi cần được cân bằng với chi phí vận hành/schema migration.

## 7. Redis: ACL giới hạn lệnh, key patterns và channels

Redis ACL (từ Redis 6 trở đi, với tính năng chi tiết phụ thuộc phiên bản) hỗ trợ phân quyền theo **user**, **command/category** và **key pattern**; các phiên bản mới có thêm khả năng scope **Pub/Sub channel patterns**. Khác MongoDB, Redis không có table/schema để cấp `SELECT` trên một collection; phải chủ động thiết kế **key namespace** và những commands được phép.

### 7.1. Thiết kế namespace trước khi viết ACL

~~~text
commerce:orders:shop-a:O-101:summary
commerce:orders:shop-a:O-102:summary
commerce:orders:shop-b:O-201:summary

commerce:inventory:shop-a:SKU-42
commerce:sessions:shop-a:user-17
commerce:ops:checkpoint:worker-5
~~~

Một principal dành riêng cho Orders read path không cần `GET commerce:sessions:*` hay `DEL commerce:ops:*`. Tuy nhiên Redis key naming **không tự cung cấp authorization** nếu application tùy ý nhận tên key trực tiếp từ client. Query construction phải lấy tenant từ principal được kiểm tra.

### 7.2. ACL minh họa cho reader

Trong **redis-cli ở chế độ tương tác**, dùng credential admin chỉ trên lab:

~~~text
ACL SETUSER svc_orders_read reset on >REPLACE_WITH_RANDOM_SECRET ~commerce:orders:* +GET +MGET +PTTL +PING
~~~

Ý tưởng:

- `reset on` khởi tạo lại flags rồi bật user.
- `>...` đặt password mới (chỉ placeholder; dùng secret provisioning an toàn).
- `~commerce:orders:*` chỉ cho các keys khớp pattern ở những commands có key arguments.
- `+GET +MGET +PTTL +PING` chỉ mở những commands reader cần.

**Không dán nguyên dòng có `>` vào shell hệ điều hành** rồi cho rằng chắc chắn không bị xử lý như redirection; dùng interface/CLI tương thích và cơ chế cấp password không đưa secret vào history/log. Không dùng một secret trong ví dụ làm mật khẩu thật.

### 7.3. Writer Redis chỉ được những commands cần thiết

~~~text
ACL SETUSER svc_orders_cache_write reset on >REPLACE_WITH_ANOTHER_SECRET ~commerce:orders:* +GET +SET +DEL +EXPIRE +PTTL +PING
~~~

Ví dụ này cho phép ghi/xóa key trong namespace `commerce:orders:*`, **không** cho `FLUSHALL`, `CONFIG`, `ACL`, `SHUTDOWN` hay arbitrary admin commands. Nhưng `+SET` cho phép overwrite **mọi value trong namespace**; ACL không tự giới hạn writer chỉ được update trường status hoặc chỉ được áp version cao hơn. Thiết kế key scope nhỏ, use-case validation, CAS/Lua/transaction phù hợp và negative tests.

### 7.4. Không dùng nhóm quyền `+@all` hoặc `allcommands` cho app

Các categories Redis như `@read`, `@write`, `@admin` có phạm vi theo bộ commands và phiên bản. Một nhóm rộng có thể vô tình mở các lệnh mới khi upgrade. Với workload nhạy cảm, **allowlist những commands cụ thể** dễ kiểm chứng hơn. Driver có thể cần thêm `HELLO`, `CLIENT SETINFO` hoặc lệnh handshake/topology phù hợp; nếu thiếu, kiểm tra request thực tế thay vì mở `+@all`.

### 7.5. EVAL/Lua, Pub/Sub và Redis Streams cần review riêng

- `EVAL`/`EVALSHA` chạy script có thể gọi nhiều commands; các lệnh và keys được truy cập vẫn cần chịu ràng buộc ACL, nhưng cấp scripting capability mở thêm bề mặt rủi ro và cần test kỹ.
- Redis Pub/Sub phân biệt quyền publish/subscribe và **channel patterns** ở những phiên bản hỗ trợ. Chỉ cấp `SUBSCRIBE`/`PUBLISH` và patterns cho channels mà service sở hữu.
- Redis Streams consumer có thể cần `XREADGROUP`, `XACK` hoặc `XAUTOCLAIM` trên stream/key scope tương ứng; không nhất thiết có quyền `XADD` hoặc `DEL`.
- Một connection đang dùng `MULTI/EXEC` hoặc một script truy cập nhiều keys cần xem mọi key nằm trong ACL patterns, Redis Cluster hash slot và tính atomicity của script.

Không đưa `EVAL`, `KEYS`, `FLUSHDB`, `ACL SETUSER` hay `CONFIG SET` vào “default allowed commands” của mọi Redis app chỉ vì một integration test đã chạy bằng default admin.

### 7.6. ACL, default user và chuyện chuyển đổi

Không tắt user mặc định hoặc đổi ACL trên Redis production đang phục vụ traffic nếu chưa biết mọi clients đã chuyển sang credentials mới. Một lộ trình:

1. Provision restricted users và secret riêng.
2. Kiểm tra allow/deny của ứng dụng trên test Redis tương thích.
3. Deploy clients dùng username/password mới, theo dõi auth failures.
4. Xác nhận tất cả services/scripts/monitoring đã chuyển.
5. Mới thu hồi shared/default account theo change window/rollback plan.

Trong Redis Cluster, cần bảo đảm ACL được quản lý/đồng bộ đúng các nodes theo topology và dịch vụ managed đang sử dụng. **Mất quyền** không nên khiến application tự quay về default user với đặc quyền cao.

### 7.7. Không dùng Redis ACL như hàng rào tài khoản ngân hàng

Một Java service được `+INCRBY` trên namespace nhất định có thể tăng counter nhiều lần nếu client retry sau timeout. **ACL chỉ quyết định có được gọi lệnh không; nó không chứng minh lệnh idempotent hay không vượt quota**. Với số dư, quyền truy cập và business state quan trọng, cần source of truth/conditional write và sổ operations ở đúng nơi có thẩm quyền.

## 8. Cassandra: roles và quyền trên keyspace/table

Apache Cassandra triển khai authorization bằng roles và permissions khi cluster được **cấu hình authenticator/authorizer tương ứng**. Nếu self-managed cluster tắt authentication/authorization, những câu lệnh `GRANT` không tự tạo bảo mật end-to-end; phải xác nhận server config, network/TLS, hệ quyền và quản trị của dịch vụ managed.

### 8.1. Một số quyền CQL thường dùng

| Permission | Mục đích ví dụ | Cảnh báo |
| --- | --- | --- |
| `SELECT` | Đọc row từ table được cấp | Không đồng nghĩa row-level tenant filter |
| `MODIFY` | INSERT/UPDATE/DELETE theo resource | Thường không tách “chỉ INSERT” khỏi DELETE theo một role cơ bản |
| `CREATE` | Tạo table hoặc resource theo phạm vi | Không cấp cho HTTP reader |
| `ALTER` | Thay schema/table | Chỉ migration process được phê duyệt |
| `DROP` | Xóa table/keyspace | Quyền nguy cơ cao, không dùng runtime |
| `AUTHORIZE` | Cấp quyền cho principals khác | Có thể dẫn tới mở rộng quyền, không cần cho app |
| `DESCRIBE` và role-management privileges | Kiểm tra metadata/roles theo version | Không đánh đồng với chỉ đọc dữ liệu |

Cassandra có khái niệm keyspace, table và role hierarchy. Một permission trên **keyspace** có thể bao phủ nhiều tables, còn trên table cụ thể có blast radius nhỏ hơn. Không cấp `ALL PERMISSIONS ON ALL KEYSPACES` để giải quyết lỗi thiếu `SELECT` trên một bảng.

### 8.2. Cấp reader role theo table

Trong **cqlsh test cluster**, bằng tài khoản có quyền tạo roles/GRANT:

~~~sql
CREATE ROLE IF NOT EXISTS svc_orders_read
WITH LOGIN = true
AND SUPERUSER = false
AND PASSWORD = 'REPLACE_VIA_SECRET_PROVISIONING';

GRANT SELECT ON TABLE commerce.orders_by_id
TO svc_orders_read;
~~~

Đây là ví dụ minh họa cú pháp, chứa **placeholder password**. Không lưu secret thật trong file CQL, log lệnh, terminal history hoặc source repository; production provisioning phải dùng phương thức quản lý secrets phù hợp. Test phải chứng minh user được `SELECT commerce.orders_by_id` nhưng bị từ chối `INSERT`, `TRUNCATE`, `ALTER` và `DROP` theo cấu hình thực.

### 8.3. Writer Cassandra và giới hạn `MODIFY`

~~~sql
CREATE ROLE IF NOT EXISTS svc_history_write
WITH LOGIN = true
AND SUPERUSER = false
AND PASSWORD = 'REPLACE_VIA_SECRET_PROVISIONING';

GRANT SELECT ON TABLE commerce.order_events_by_order
TO svc_history_write;

GRANT MODIFY ON TABLE commerce.order_events_by_order
TO svc_history_write;
~~~

Nếu writer chỉ cần insert event, Cassandra `MODIFY` trên table là một quyền **rộng hơn INSERT riêng** ở cấp lệnh SQL thông thường. Điều đó có thể bao gồm update/delete trên table. Giảm blast radius bằng **bảng chuyên dụng, role scope hẹp, event identity, validation, LWT/idempotency, audit và network controls**, không tuyên bố permission engine tự hiểu immutable event.

### 8.4. Schema migration trên Cassandra

~~~sql
-- Một migration role có thể cần quyền ALTER
-- đúng bảng để thêm column, tùy schema change.
GRANT ALTER ON TABLE commerce.order_events_by_order
TO svc_history_migrator;
~~~

Migration tạo table mới có thể cần quyền `CREATE` tại keyspace; migration xóa table cũ cần `DROP` với approval đặc biệt. Không cấp `AUTHORIZE` hoặc `SUPERUSER` cho migration nếu việc cần làm chỉ là thêm column/index. Cassandra DDL phối hợp schema propagation giữa nodes; migration phải kiểm tra schema agreement, compatibility, rollback/retry và thời gian chờ trước khi app đọc schema mới.

### 8.5. Consistency và security là hai bài toán

`LOCAL_QUORUM`, `ONE`, `SERIAL` hoặc `LOCAL_SERIAL` là các lựa chọn liên quan consistency/conditional writes, **không phải permission levels**. Một role `SELECT` không biết business invariant. Một LWT `IF NOT EXISTS` vẫn phải kiểm tra `[applied]`, và khi client mất ACK phải đối soát. Không dùng mức consistency để thay RBAC hoặc authorization của người dùng.

### 8.6. Phân vùng và row-level isolation

Nếu cả hai tenant cùng nằm trong `commerce.orders_by_id` với partition key `(tenant_id, order_id)`, một service account có `SELECT` trên table **không mặc nhiên bị giới hạn vào một tenant**. Phải áp tenant từ trusted principal, dùng prepared queries theo full partition key và negative tests. Khi cần cách ly mạnh, xem keyspace/cluster-per-tenant hoặc giải pháp policy riêng phù hợp; cân nhắc chi phí schema, repair, replication và vận hành.

### 8.7. CDC Cassandra không chỉ là `SELECT` trên table

Các mô hình Cassandra CDC có thể phát sinh filesystem CDC logs, connectors hoặc streaming pipelines cần quyền vận hành **khác CQL SELECT**. Tùy implementation, reader có thể cần quyền truy cập filesystem/agent/broker và network riêng. Không cấp `SUPERUSER` cho một container CDC để giải quyết vấn đề path permission. Thiết kế quyền CDC dựa trên nguồn event, topology và lifecycle cụ thể.

## 9. Neo4j: database access, graph privileges và tenant policy

Neo4j có roles và privileges cho databases/graphs; khả năng **fine-grained role-based access control** phụ thuộc edition, deployment và version. Các built-in roles/nhóm quyền được cung cấp theo sản phẩm không phải lựa chọn mặc định cho mọi service. Với graph chứa dữ liệu khách hàng, cần xem scope **database, labels, relationship types, properties** và **traversal** mà workload thực sự cần.

### 9.1. Thực thể graph và hai đường truy cập

~~~cypher
MATCH (o:Order {
  tenantId: $tenantId, orderId: $orderId
})
OPTIONAL MATCH (o)-[:ASSIGNED_TO]->(c:Courier)
RETURN o.orderId AS orderId,
       o.status AS status,
       c.courierId AS courierId;
~~~

Một service chỉ đọc Order/Courier relationships không cần tự tạo/xóa nodes. Một command service thực hiện `MERGE`, `CREATE` hoặc `DELETE relationship` cần phạm vi write **hẹp hơn** so với tài khoản có quyền tạo users, sửa database privileges hay xóa toàn graph.

### 9.2. Thiết kế roles theo privilege vocabulary

| Role logic | Quyền mục tiêu | Không cần |
| --- | --- | --- |
| `order_graph_reader` | Access DB, traverse/match/read properties cho Order, Courier và relationship cần thiết | Create/Delete/SET properties, quản lý users |
| `order_graph_writer` | Match/read cần thiết + create/delete loại relationship nghiệp vụ; set các properties được phép | DDL, user admin, graph-wide DELETE |
| `graph_schema_migrator` | Tạo/đổi constraints/indexes theo deployment | Quyền runtime toàn hệ sau migration |
| `graph_security_admin` | Thay users/roles và DB privileges | Làm connector mặc định của Java API |

Nếu edition không hỗ trợ quyền chi tiết theo label/property, đừng tuyên bố một role có thể chỉ sửa `ASSIGNED_TO` trong một graph chia sẻ. Hãy đánh giá **database isolation**, tách service boundaries, dùng một write gateway có domain authorization hoặc nâng edition/managed offering theo nhu cầu bảo mật.

### 9.3. Minh họa tạo role chỉ đọc với RBAC được hỗ trợ

Trên Neo4j edition/version hỗ trợ các graph privileges tương ứng, một workflow quản trị có thể gồm:

~~~cypher
// Ví dụ ý tưởng, kiểm tra cú pháp theo Neo4j version/edition.
CREATE ROLE order_graph_reader IF NOT EXISTS;

GRANT ACCESS ON DATABASE commerce
TO order_graph_reader;

GRANT MATCH {*} ON GRAPH commerce NODES Order
TO order_graph_reader;

GRANT MATCH {*} ON GRAPH commerce NODES Courier
TO order_graph_reader;
~~~

Truy vấn có relationship traversal còn cần các quyền đối với relationship types/properties theo version và query thực tế; **không mặc định chỉ hai lệnh trên đủ cho mọi query**. Cần kiểm tra `SHOW ROLE ... PRIVILEGES` và chạy test với **principal thực của service**. Các quyền có thể tương tác với role `PUBLIC` hoặc roles khác đã cấp; permission effective không chỉ là những lệnh `GRANT` trong một file riêng.

### 9.4. Quyền tạo relationship không đủ đảm bảo business policy

Một writer được DB phép `CREATE` relationship `ASSIGNED_TO` vẫn có thể tạo:

~~~text
Order tenant=shop-a ---ASSIGNED_TO---> Courier tenant=shop-b
~~~

nếu không có kiểm tra tenant ở cả hai endpoints. Đồng thời Neo4j có thể có **nhiều relationships cùng loại** giữa hai nodes; chỉ dùng `MERGE` không bảo vệ mọi invariant “mỗi Order tối đa một Courier”. Cần query scoped, version/CAS/locking protocol và kiểm thử concurrency. **RBAC bảo vệ loại thao tác**, business service bảo vệ **ý nghĩa của thao tác**.

### 9.5. Neo4j migration identity

Tạo uniqueness constraints/indexes, đổi model labels/relationships hoặc backfill graph là công việc riêng:

~~~cypher
CREATE CONSTRAINT order_key IF NOT EXISTS
FOR (o:Order)
REQUIRE (o.tenantId, o.orderId) IS UNIQUE;
~~~

Lệnh DDL này cần quyền schema phù hợp theo edition/version. Không cấp account HTTP read/write quyền tạo/drop constraints chỉ vì project deploy gọi DDL khi startup. Một migration job có thể cần graph write + schema privilege trong một thời gian ngắn, nhưng việc cấp và revoke phải thuộc **workflow phê duyệt độc lập**.

### 9.6. Neo4j user roles không thay thuộc tính dân sự của graph

Nếu application dùng một service credential đọc graph cho hàng nghìn HTTP users, database chỉ thấy **một service principal**. Những thứ như user có thuộc organization nào, đang bị block, được phép xem relationship nào phải được policy engine/app kiểm tra. Mọi query user-facing phải scope theo trusted tenant/actor; cache/projection lag có thể làm membership cũ vẫn được nhìn thấy và cần có revocation policy.

## 10. So sánh chính xác bốn kiểu phân quyền

| Đặc điểm | MongoDB | Redis | Cassandra | Neo4j |
| --- | --- | --- | --- | --- |
| Principal | User/database user | ACL user | CQL role có LOGIN | DB user/role |
| Cấp quyền phổ biến | Role + action/resource | Commands, keys, channels | Resource permissions keyspace/table/role | Database/graph/label/relationship/property theo edition |
| Đọc | `find` hoặc built-in `read` | `GET`, `MGET`... | `SELECT` | Graph `MATCH`/traversal/read |
| Ghi | `insert/update/remove` | `SET`, `DEL`, Lua commands... | `MODIFY` | Graph create/set/delete/write privileges |
| DDL | `createIndex`, `collMod`... | Không có schema SQL; admin commands riêng | `CREATE/ALTER/DROP` | Constraints/indexes/schema privileges |
| Quản trị identities | User/role management privileges | `ACL` commands | Role management/`AUTHORIZE` | User/role and DB management |
| Tenant row filtering | Không mặc định từ role collection | Key pattern không tự hiểu tenant | Table permission không tự lọc row | Label/graph privilege không tự hiểu mọi business tenant |
| Bảo vệ replay/counter | Cần idempotency/unique/CAS | Cần script/ledger nếu `INCR` | LWT/identity, không retry counter mù | MERGE/constraints/CAS/transaction |
| Điểm phải kiểm tra | MongoDB server vs Atlas roles | Redis version/Cluster ACL | Authenticator/authorizer và role caches | Edition/version và effective graph privileges |

**Kết luận của bảng:** “read account” hoặc “write account” là **thiết kế khái niệm**, không thể copy cùng một GRANT command sang bốn kho. Hãy diễn dịch **tập commands/tài nguyên cần thiết** sang policy engine của từng database, sau đó chứng minh bằng negative tests và kiểm tra hiệu lực của các roles thực tế.

## 11. Java clients: role separation phải có mặt ở tầng kết nối

Một codebase có nhiều DAO không đồng nghĩa quyền được tách, nếu **mọi DAO cùng dùng một `MongoClient`/Redis connection/Cassandra session/Neo4j Driver có quyền admin**. Hãy nhìn từ tiến trình, connection pool và thông tin đăng nhập:

~~~text
OrdersReadService (separate deployment)
  MongoClient -> svc_orders_read -> find orders

OrdersCommandService (separate deployment)
  MongoClient -> svc_orders_write -> find/insert/update orders

SchemaMigrationJob (short-lived)
  MongoClient -> svc_orders_migrate -> scoped DDL/backfill

DB/IAM Admin workflow
  privileged principal -> create/revoke roles; audited
~~~

**Phân tách ở process/deployment** là ranh giới mạnh hơn chỉ khai báo hai `MongoClient` trong cùng một JVM: nếu cùng process giữ cả read và write secrets, một Remote Code Execution trong process có thể truy cập **hợp** các quyền của nó. Dùng nhiều clients trong cùng JVM vẫn hữu ích cho code clarity và observability, nhưng không tuyên bố nó tương đương cô lập workloads bằng các service identities ở deployment độc lập.

### 11.1. Tạo MongoDB client từ secret được quản lý

~~~java
import com.mongodb.MongoClientSettings;
import com.mongodb.MongoCredential;
import com.mongodb.ConnectionString;
import com.mongodb.client.MongoClient;
import com.mongodb.client.MongoClients;

record DbCredentials(
    String username,
    String authenticationDatabase,
    char[] password
) {}

final class MongoClientFactory {
    MongoClient create(
            String endpointWithoutCredentials,
            DbCredentials credentials) {
        MongoCredential credential =
            MongoCredential.createCredential(
                credentials.username(),
                credentials.authenticationDatabase(),
                credentials.password()
            );
        MongoClientSettings settings =
            MongoClientSettings.builder()
                .applyConnectionString(
                    new ConnectionString(endpointWithoutCredentials))
                .credential(credential)
                .build();
        return MongoClients.create(settings);
    }
}
~~~

`endpointWithoutCredentials` là chuỗi kết nối được cấu hình bên ngoài source, ví dụ chỉ hostname/port/replica-set và tùy chọn TLS, **không kèm password**. `credentials` được load từ secret manager/workload identity ở startup. Trong môi trường thật cần xác thực server/TLS certificate, host allowlist, timeouts, pool size và rotation. Code chưa phải secret loader hoàn chỉnh; không log đối tượng `DbCredentials` vì có thể vô tình in password.

Một `MongoClient` nên được tái sử dụng theo vòng đời application, không tạo mỗi HTTP request; khi credential rotation/cutover, phải đóng **pool cũ** sau khi traffic đã dùng client mới, theo quy trình an toàn. Client có thể giữ connection đã xác thực lâu hơn vòng đời secret mới nếu không được đóng/recreate phù hợp.

### 11.2. Phân biệt read DAO và write DAO ở API Java

~~~java
import com.mongodb.client.MongoCollection;
import org.bson.Document;
import static com.mongodb.client.model.Filters.and;
import static com.mongodb.client.model.Filters.eq;

final class OrderReadDao {
    private final MongoCollection<Document> orders;

    OrderReadDao(MongoClient readClient) {
        this.orders = readClient.getDatabase("commerce")
            .getCollection("orders");
    }

    Document read(
            String authorizedTenantId, String orderId) {
        return orders.find(and(
            eq("tenantId", authorizedTenantId),
            eq("_id", orderId)
        )).first();
    }
}
~~~

~~~java
import com.mongodb.client.MongoCollection;
import com.mongodb.client.result.UpdateResult;
import org.bson.Document;
import static com.mongodb.client.model.Filters.and;
import static com.mongodb.client.model.Filters.eq;
import static com.mongodb.client.model.Updates.combine;
import static com.mongodb.client.model.Updates.inc;
import static com.mongodb.client.model.Updates.set;

final class OrderCommandDao {
    private final MongoCollection<Document> orders;

    OrderCommandDao(MongoClient writeClient) {
        this.orders = writeClient.getDatabase("commerce")
            .getCollection("orders");
    }

    boolean markReady(
            String authorizedTenantId, String orderId,
            long expectedVersion) {
        UpdateResult result = orders.updateOne(
            and(
                eq("tenantId", authorizedTenantId),
                eq("_id", orderId),
                eq("version", expectedVersion),
                eq("status", "NEW")
            ),
            combine(
                set("status", "READY"),
                inc("version", 1L)
            )
        );
        return result.getMatchedCount() == 1L;
    }
}
~~~

Ở ví dụ này:

- `OrderReadDao` chỉ được cấp read credential ở startup.
- `OrderCommandDao` nhận write credential của **command service**, không được dùng trong read-only deployment.
- Cả hai nhận `authorizedTenantId` từ security context đáng tin.
- Writer dùng **expectedVersion + expectedStatus** để chống lost update, nhưng khi match=0 cần phân loại **NotFound / VersionConflict / InvalidTransition** bằng đọc source phù hợp, không tự coi tất cả là NotFound.
- Một transaction nhiều documents hoặc idempotency key cần thiết kế thêm; CAS một document không tự tạo distributed transaction.

**Lưu ý Java:** hai lớp minh họa có thể được đặt trong modules/deployments riêng. Dù code được copy vào cùng tài liệu cho dễ học, production deployment đọc **không được** inject `writeClient` chỉ vì một class nằm trong classpath.

### 11.3. Không đưa credential vào connection string được ghi log

Sai:

~~~java
String uri = "mongodb://admin:secret@db.example:27017/";
logger.info("Connecting to {}", uri); // Lộ credential.
~~~

Đúng hơn: lấy secret ngoài repository, tránh serialize `MongoCredential`, mask/sanitize connection diagnostics và hạn chế visibility của môi trường runtime. `mongodb+srv`, TLS và MongoDB authentication database phải cấu hình theo deployment; nếu user được tạo trong `commerce` thì auth database tương ứng khác với user được tạo trong `admin`.

### 11.4. Cassandra Java Driver: không chia sẻ `CqlSession` của superuser

~~~java
import com.datastax.oss.driver.api.core.CqlSession;
import java.net.InetSocketAddress;

CqlSession readSession = CqlSession.builder()
    .addContactPoint(new InetSocketAddress(dbHost, 9042))
    .withLocalDatacenter(localDc)
    .withAuthCredentials(readUsername, readPassword)
    .build();

// Dùng session theo lifecycle ứng dụng và đóng khi shutdown.
// Authentication/authorization phải bật ở cluster.
~~~

`withAuthCredentials` là ví dụ theo Java Driver 4.x, chấp nhận Strings; đừng in secrets hoặc truyền thông tin này qua query parameters tùy ý. Cần TLS/driver config đúng môi trường. Một `CqlSession` reader không nên được dùng cho DDL; migration job tạo session riêng bằng migration principal. Mỗi session có resources/pools cần theo dõi, không tạo vô hạn vì muốn “mỗi request một identity”.

### 11.5. Lettuce Redis: mỗi principal có connection/auth scope riêng

~~~java
import io.lettuce.core.RedisClient;
import io.lettuce.core.RedisURI;
import io.lettuce.core.api.StatefulRedisConnection;

RedisURI uri = RedisURI.Builder.redis(redisHost, 6379)
    .withAuthentication(readUsername, readPassword)
    .withSsl(true)
    .build();

RedisClient client = RedisClient.create(uri);
StatefulRedisConnection<String, String> connection =
    client.connect();

// Chỉ tạo tại app startup, đóng connection/client khi shutdown.
~~~

Đây là ví dụ dành cho một Redis endpoint/TLS topology cụ thể; Cluster/Sentinel có client/config khác. Các phiên bản Lettuce hỗ trợ kiểu password khác nhau; xác minh overload API, authentication handshake và TLS server verification. Một connection được xác thực dưới Redis ACL user nào thì **mọi commands trên connection đó** chịu permission của user ấy; đổi DAO Java không làm connection chuyển role.

### 11.6. Neo4j Java Driver: tách pool theo credential

~~~java
import org.neo4j.driver.AuthTokens;
import org.neo4j.driver.Driver;
import org.neo4j.driver.GraphDatabase;

Driver readDriver = GraphDatabase.driver(
    neo4jUri,
    AuthTokens.basic(readUsername, readPassword)
);

// Service không nên tạo một Driver bằng admin rồi chia sẻ
// cho tất cả Sessions trong quá trình xử lý HTTP.
~~~

`Driver` thường là resource long-lived chứa connection pool; `Session` được tạo/đóng cho từng đơn vị công việc. Một `Session` không phải một “role override” nếu Driver vẫn dùng credential đọc/ghi rộng. Cần quản lý driver lifecycle, encrypted Bolt/TLS, database selection, routing/bookmarks và ngưỡng pool theo môi trường.

### 11.7. Không tự gộp quyền khi triển khai một service

Một process đọc MongoDB và ghi Redis projection hợp lý có thể sở hữu **hai identities khác nhau tại hai kho**. Nhưng **không** nên tự thêm MongoDB write principal chỉ để “khắc phục Redis cache miss”, cũng không cung cấp cùng credential quản trị Neo4j cho một service có nhu cầu query graph.

## 12. Quản lý secrets, chứng chỉ và network boundary

Phân tách accounts chỉ hữu ích nếu credentials có thể được cấp, truy cập và thu hồi **độc lập**. Những nguyên tắc tối thiểu:

- **Không hardcode** password, API key, private key hoặc tokens trong Java, Git, Docker image, YAML cấu hình đã commit hoặc log.
- Dùng **secret manager**/workload identity có audit và quyền truy cập theo service account. Nếu driver hỗ trợ cơ chế chứng thực khác password, đánh giá mTLS, cloud IAM, short-lived credentials theo deployment.
- Bật **TLS phù hợp** giữa service và database; xác minh server identity/certificate chain, không tắt hostname verification để “cho kết nối chạy”.
- Hạn chế **network reachability** tới database endpoints (VPC rules, firewall, mTLS/service mesh khi phù hợp). RBAC không thay network isolation.
- Không truyền credential qua HTTP request do người dùng gửi; database credentials thuộc deployment, không thuộc mỗi client request trừ khi kiến trúc cố ý có delegation an toàn.
- Tách secret production/staging/dev, tách read/write/migrate/admin.
- Redact URI, token, password và dữ liệu nhạy cảm trong exceptions, traces, support tickets, crash dumps.

### 12.1. Rotation không được làm rơi traffic

~~~text
T0: provision new secret / principal credentials
T1: deploy new app instances with new credentials
T2: verify health + read/write business probes and negative tests
T3: drain old connection pools and sessions
T4: revoke old credentials
T5: verify old credentials denied, watch auth-error metrics
~~~

Tùy database/secret manager, có thể đổi password cùng user hoặc tạo principal mới song song. **Không thu hồi credential cũ trước khi đảm bảo clients mới đã sẵn sàng**, trừ khi đang xử lý compromise khẩn cấp. Ngược lại, một bản deployment cũ còn giữ connections/secret đã bị revoke phải được ngắt/rotate theo cơ chế backend và runbook; không giả định thay secret ở Vault tự đóng mọi connection.

### 12.2. Secret rotation không phải permission review

Đổi mật khẩu cho tài khoản superuser hàng tuần vẫn để một HTTP API sở hữu quyền superuser. Cần thực hiện **hai việc độc lập**: giới hạn permission theo role/resource và thay credentials theo vòng đời. Mọi định danh tồn tại lâu nên có owner và lịch review quyền, dù secret tự rotate.

### 12.3. Logs và exception phải không tiết lộ mật khẩu

Sai:

~~~java
logger.error("Mongo URI={}, password={}, exception={}",
    rawMongoUri, credentials.password(), failure);
~~~

Đúng là log service identity **không kèm secret**, database logical name, command name đã được lọc, mã lỗi và correlation ID; lưu raw stack trace/chẩn đoán chỉ trong kênh hạn chế quyền. Với multi-tenant, không dùng user ID/operation ID làm high-cardinality metric label hoặc tiết lộ các giá trị nhạy cảm qua lỗi 403 trả khách.

## 13. Tách tài khoản migration khỏi quyền runtime

**Migration** là những tác vụ thay đổi schema, index, constraint hoặc cấu trúc dữ liệu cần một lần trong release; **backfill** chuyển đổi các bản ghi cũ theo version. Hai loại công việc có thể cần quyền cao hơn HTTP API, nhưng không có lý do giữ các quyền ấy **trên app pod mãi mãi**.

### 13.1. Tình huống thực tế: thêm trường `sourceVersion`

Ứng dụng mới muốn Order document có:

~~~json
{
  "_id": "O-101",
  "tenantId": "shop-a",
  "status": "READY",
  "version": 7,
  "sourceVersion": 2
}
~~~

Trước đây Order chưa có `sourceVersion`. Một kế hoạch an toàn có thể:

1. **Expand:** deploy reader chấp nhận cả document cũ/mới, tạo index/validator theo thứ tự tương thích.
2. **Migrate/backfill:** đọc documents cũ theo cursor/batch có giới hạn, cập nhật trường mới bằng điều kiện version/schema thích hợp.
3. **Verify:** kiểm tra count, checksum/invariants, sample cross-tenant và performance; không chỉ kiểm tra job exit 0.
4. **Contract:** sau khi mọi version app đã đọc schema mới và dữ liệu được xác minh, loại bỏ fields/indexes cũ (nếu cần) bằng change riêng.

Mỗi giai đoạn có **quyền khác nhau**; create index/validator không nên là thao tác ngẫu nhiên do mọi app instance thực hiện khi startup.

### 13.2. Bảng tài khoản theo giai đoạn

| Giai đoạn | Identity | Quyền cần cân nhắc | Hết quyền khi nào? |
| --- | --- | --- | --- |
| App phiên bản cũ/mới | Runtime read/write | CRUD đúng collection/tables, không DDL | Trong suốt deployment |
| Expand schema | `schema-migrator` | Create index/table/constraint scoped | Ngay khi change hoàn tất |
| Backfill data | `data-backfill-runner` | Find source + update target scoped, có điều kiện | Khi checkpoint/verify xong |
| Verify | `migration-verifier` | Read/metadata/aggregate cần thiết | Khi sign-off xong |
| Contract/destructive change | `schema-contract-operator` | Drop index/column theo approval riêng | Sau khi thực thi và xác minh |

Không nhất thiết cần năm users cho một migration nhỏ; có thể cấp **role/credential có thời hạn theo phase** cho một job, nhưng phải chứng minh quyền cao **không rò sang application runtime** và có audit. Với migration có quyền `DROP`, nên cần phê duyệt độc lập và backup/rollback plan trước khi chạy.

### 13.3. Một backfill MongoDB có điều kiện, không overwrite mù

~~~java
import com.mongodb.client.MongoCollection;
import com.mongodb.client.result.UpdateResult;
import org.bson.Document;
import static com.mongodb.client.model.Filters.and;
import static com.mongodb.client.model.Filters.eq;
import static com.mongodb.client.model.Filters.exists;
import static com.mongodb.client.model.Updates.set;

void backfillOne(
        MongoCollection<Document> orders,
        String tenantId, String orderId) {

    UpdateResult changed = orders.updateOne(
        and(
            eq("tenantId", tenantId),
            eq("_id", orderId),
            exists("sourceVersion", false)
        ),
        set("sourceVersion", 2)
    );

    // matchedCount==0 có thể do record đã backfill,
    // Order không tồn tại, hoặc bị thay bởi writer khác.
    // Đối soát theo policy thay vì coi tất cả là lỗi.
}
~~~

Một lần chạy lại cùng input **không làm ghi đè trường đã backfill** vì có `exists(..., false)`. Đây chỉ là một ví dụ cho field mặc định; nếu backfill từ dữ liệu đang thay đổi và thay nhiều fields, cần nguồn version/CAS, lineage, cursor stable, retry, event ordering và kiểm tra business invariants. Tách quyền `update sourceVersion` ở cấp application không dễ enforce bằng một generic MongoDB `update` permission, nên phải có migration policy/validator/giám sát riêng.

### 13.4. Checkpoint phải bền và restart-safe

Nếu backfill quét 10 triệu documents:

~~~text
cursor nextKey -> batch size 500
  -> conditional updates
  -> compare counts / validate
  -> checkpoint progress
  -> next batch
~~~

Không dùng phân trang offset lớn hoặc chỉ lưu `lastIndex` trong memory: tài liệu có thể thay đổi hoặc job restart. Dùng keyset/resume position có thứ tự rõ và stable identity; nếu scan snapshot không đảm bảo, phải có reconciliation pass. Ghi progress sau khi dữ liệu target đạt hợp đồng; khi crash trước checkpoint, re-run batch với idempotent writes.

### 13.5. Migration DDL và quyền quá cao

Một migration chỉ cần tạo compound index trên `commerce.orders` không cần:

- `root` trên MongoDB cluster.
- `ACL SETUSER` trên Redis.
- `SUPERUSER` Cassandra.
- Quyền tạo Neo4j users hoặc drop mọi graph.

Không dùng một “universal migrator” kết nối admin tới cả bốn kho nếu mỗi change chỉ ảnh hưởng một store. Bằng việc tách identities per-store/per-change, một lỗi trong script Neo4j không có credential để xóa MongoDB.

### 13.6. Thu hồi quyền sau migration

Sau job thành công, phải **revoke** quyền migration trong secret manager/database, hủy temporary token, đóng sessions/pools và xác nhận thực tế các lệnh DDL bị từ chối khi dùng principal cũ. Chỉ tắt CI job mà credential vẫn tồn tại lâu dài **không phải** thu hồi quyền.

### 13.7. Rollback plan phải biết tác vụ nào không đảo ngược

Thêm index có thể rollback bằng drop index (có rủi ro ảnh hưởng query). Đổi format document hoặc xóa field cũ có thể không có inverse an toàn nếu data đã bị mất. Cần backup/restore rehearsal, checkpoint, schema compatibility, feature flags và phê duyệt destructive phases. Đừng cấp admin cho app để “rollback tự động” trong mọi trường hợp; rollback là một workflow có phạm vi và review riêng.

## 14. CDC, outbox và data transformation: tách reader của nguồn khỏi writer của đích

Luồng đồng bộ dữ liệu thường bao gồm **ít nhất hai ranh giới quyền**:

~~~text
Authoritative MongoDB
  |
  | read change stream / outbox only
  v
CDC / projector worker
  |        |       |
  |        |       +-- Redis write cache namespace only
  |        +---------- Cassandra MODIFY history table only
  +------------------- Neo4j CREATE/MERGE target graph scope only
~~~

Một projector **không cần quyền ghi MongoDB Order gốc**, chỉ vì nó cũng ghi tới Redis/Cassandra/Neo4j. Nếu một đích lỗi, worker có thể retry/redeliver event ở đích bằng stable operation ID, không được tạo lại một business command mới ở nguồn.

### 14.1. Ma trận credential của projector

| Source/target | Identity | Được làm | Không được làm |
| --- | --- | --- | --- |
| MongoDB source | `orders-outbox-reader` | Đọc outbox/change stream đã được cấp | Update Order, create users/indexes |
| Redis projection | `orders-cache-projector` | `SET/DEL/EXPIRE` trên namespace Order cache | `FLUSHALL`, sessions, keys tenant khác |
| Cassandra history | `orders-history-writer` | `MODIFY` history table, đọc receipt nếu cần | ALTER/DROP keyspace, ghi Order nguồn |
| Neo4j graph | `orders-graph-projector` | MERGE OrderView/relationships trong graph đích | USER/DB admin, graph không liên quan |
| Work ledger | `projection-progress-writer` | Claim/checkpoint scoped workload | Đổi quyết định business ở source |

Nếu mỗi target là một source-of-truth độc lập cho một miền khác, không tự gọi nó là projection; cần workflow/trust boundary riêng. Bảng ở đây giả định MongoDB authoritative Order và các kho còn lại phục vụ read models.

### 14.2. Phép biến đổi dữ liệu có thể là nguồn rò rỉ

Một ETL đọc toàn bộ Customer PII để tạo search index hoặc graph gợi ý có thể **sao chép dữ liệu nhạy cảm vào kho có ACL yếu hơn**. Không cấp `find` toàn bộ collection khi chỉ cần ID/status; dùng data minimization, projection whitelist, retention, masking và kiểm tra quyền ở target. **Đủ quyền kỹ thuật để đọc** không có nghĩa **được phép sử dụng dữ liệu cho mọi mục đích**.

### 14.3. Backfill và CDC chạy song song

Trong migration sống, backfill snapshot (version 10) có thể ghi đè event mới từ CDC (version 11) nếu target writer không có version guard. Dù cả hai identities chỉ được phép write đúng target, vẫn cần **monotonic source version/conditional apply** và reconciliation; RBAC không tự bảo vệ dữ liệu khỏi stale overwrites.

### 14.4. Tài khoản “read-only CDC” có thể rất nhạy cảm

Quyền đọc change stream/outbox có thể tiết lộ **toàn bộ thay đổi**, kể cả giá, PII, quyền truy cập. Cần giới hạn stream scope, filters và người có quyền xem output, log và retention. Một credential không thể ghi vẫn có rủi ro **exfiltration** lớn nếu được đọc dữ liệu bí mật.

## 15. Khởi động ứng dụng, kiểm tra sức khỏe và phân quyền tối thiểu

Một nguồn quyền vượt mức thường đến từ framework/ORM auto-configuration:

~~~text
Application startup
  |
  +-- ensure/create collection/index
  +-- inspect schema or list databases
  +-- ping database
  +-- warm cache or write test key
  +-- start CDC/change stream
~~~

Nếu runtime account chỉ đọc, một trong các bước **createIndex hoặc write health check** có thể bị deny. Không giải quyết bằng cách cấp `dbAdmin` cho tất cả applications. Thay vào đó:

1. Chuyển DDL/schema initialization sang **migration job** chạy trước rollout.
2. Thiết kế **read-only readiness check** đúng resource, hoặc quyền monitor hẹp nếu cần.
3. Tách warm-up/cache writes sang worker có credential write scoped.
4. Với health probe, tránh ghi/xóa dữ liệu production chỉ để “ping”.
5. Kiểm thử application boot với chính reader/writer role dự kiến; đừng chạy integration suite bằng admin rồi kết luận mọi role đều đúng.

### 15.1. Đừng dùng fallback sang quyền cao

Sai:

~~~java
try {
    return readClient.getDatabase("commerce") /* ... */;
} catch (SecurityException forbidden) {
    return adminClient.getDatabase("commerce") /* ... */;
}
~~~

Một permission denied không phải tín hiệu cho phép “thử admin”. Đây có thể là lỗi deploy, một hành vi truy cập trái policy hoặc compromise. **Fail safely**, trả mã lỗi phù hợp, log có cấu trúc, alert và yêu cầu người có quyền sửa cấu hình; không mở đường đặc quyền ngay trong request path.

### 15.2. Quản lý client pools khi chia tài khoản

Tách read/write identities có thể tạo **hai connection pools**, thay vì một. Cần tính số instances × pools × max connections để không gây quá tải database. Không tạo một MongoClient/CqlSession/Neo4j Driver hoặc Lettuce RedisClient **cho mỗi HTTP request** chỉ để bảo đảm mỗi request một session: principal service nên sống cùng workload, còn auth actor/tenant được truyền theo request và kiểm tra riêng.

### 15.3. Nếu service cần hai quyền thì sao?

Một workload thật sự có thể cần đọc nguồn và ghi đích, hoặc read/write trong cùng collection. Lựa chọn:

- Giữ **hai credentials khác stores** nếu hai phạm vi tin cậy khác nhau.
- Cấp **custom role kết hợp tối thiểu** trên đúng resource nếu một thao tác trong cùng DB cần cả find+update.
- Tách thành query/command processes khi yêu cầu blast-radius mạnh.
- Không gộp cả `read, write, DDL, user-admin` chỉ để tránh cấu hình nhiều pools.

## 16. Kiểm thử quyền: phải có cả trường hợp cho phép và bị từ chối

Một file policy viết “Reader không được ghi” chưa đủ. Muốn có bằng chứng, phải **đăng nhập bằng đúng principal bị hạn chế** và thử các thao tác được phép cũng như bị cấm trên môi trường kiểm thử. Nếu chỉ chạy các tests bằng database admin, bài kiểm tra RBAC không có giá trị.

### 16.1. Bảng kiểm thử tối thiểu theo principal

| Principal | Thao tác được phép | Thao tác phải bị từ chối |
| --- | --- | --- |
| MongoDB `svc_orders_read` | Find Order của collection cho phép | Insert/Update/Delete, createIndex, drop, createUser |
| MongoDB `svc_orders_write` | Find/Insert/Update Order và receipt theo role | Drop collection, quản lý users, write collection ngoài scope |
| Redis `svc_orders_read` | GET/MGET key `commerce:orders:*` | SET/DEL, GET sessions, ACL/CONFIG/FLUSHALL |
| Redis `svc_orders_cache_write` | SET/DEL trong namespace Order cache | FLUSHDB, key ngoài namespace, quản trị ACL |
| Cassandra `svc_orders_read` | SELECT table Order được cấp | MODIFY/DROP/ALTER, SELECT table nhạy cảm khác |
| Cassandra `svc_history_write` | SELECT/MODIFY đúng history table | ALTER/DROP, CREATE ROLE, MODIFY table khác |
| Neo4j `order_graph_reader` | MATCH những node/edge/properties được phép | CREATE/DELETE/SET PROPERTY, create user/constraint |
| Neo4j `order_graph_writer` | Mutation graph trong phạm vi role được cấp | Admin users/roles, DDL, graph khác |
| Migration principal | DDL/backfill đúng resource trong cửa sổ job | Các resource ngoài manifest, tiếp tục DDL sau revoke |

**Điều kiện pass của một negative test** là: kết nối tới database thật đã xác thực thành công, object/tài nguyên test tồn tại, câu lệnh bị từ chối **vì thiếu quyền**. Nếu backend down hoặc query sai cú pháp cũng ném exception, đó **không** chứng minh authorization đúng.

### 16.2. JUnit 5: MongoDB reader không thể ghi

~~~java
import com.mongodb.MongoException;
import com.mongodb.client.MongoClient;
import org.bson.Document;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class MongoRoleIntegrationTest {
    private MongoClient readOnlyClient; // Tạo bởi test harness.

    @Test
    void readerCanFindButCannotInsert() {
        var orders = readOnlyClient
            .getDatabase("commerce")
            .getCollection("orders");

        // Môi trường test có seeded Order và connection healthy.
        assertNotNull(orders.find(
            new Document("_id", "O-seeded")).first());

        MongoException denied = assertThrows(
            MongoException.class,
            () -> orders.insertOne(
                new Document("_id", "O-unauthorized-insert")
                    .append("tenantId", "shop-test"))
        );
        assertEquals(13, denied.getCode()); // Mongo Unauthorized.
    }
}
~~~

Mẫu test cần database **riêng cho integration** và role tương ứng; nếu `readOnlyClient` chưa được inject thì test không thể chạy. MongoDB error code `13` thường biểu thị `Unauthorized`; xác minh error mapping theo driver/server được pin. Test còn phải có trường hợp reader chạy `createIndex` và writer bị `drop`/`createUser` từ chối; chỉ kiểm tra `insertOne` chưa bao phủ toàn role.

### 16.3. Không để negative test phá dữ liệu thật nếu policy sai

Một anti-pattern nguy hiểm là chạy test:

~~~javascript
db.orders.drop();
// Expect "Unauthorized"; nếu role cấu hình sai,
// collection production thực sự bị xóa!
~~~

**Không chạy negative tests hủy dữ liệu trên production.** Dùng test container/database chuyên biệt, fixture names riêng và không dùng dữ liệu thật. Nếu một test “đáng ra bị từ chối” lại được cấp phép, nó có thể gây thay đổi thực tế; đó là lý do test nên có sandbox, backup, cleanup và guard môi trường.

### 16.4. Redis ACL: test command và key pattern

~~~text
AUTH svc_orders_read <test-secret>

GET commerce:orders:shop-test:O-101:summary
  -> OK / nil theo fixture

SET commerce:orders:shop-test:O-101:summary anything
  -> NOPERM

GET commerce:sessions:shop-test:user-1
  -> NOPERM

ACL SETUSER another_user on
  -> NOPERM
~~~

`<test-secret>` là placeholder cho **test secret**, không phải chuỗi dán trực tiếp vào CLI. Khi kiểm thử Redis, một command `GET` trả nil do key không tồn tại nhưng **không bị NOPERM** chứng minh command được cho phép, chứ chưa chứng minh dữ liệu đúng. Test negative phải xác nhận Redis trả lỗi **permission** chứ không phải connection timeout hay key miss.

Nếu version Redis/client cần `HELLO`/metadata commands, test chính handshake theo auth profile đã cấu hình. Không mở `+@all` để che một lỗi thực ra chỉ thiếu một command khởi tạo.

### 16.5. Cassandra authorization: test CQL ở table đúng và sai

~~~sql
-- Dưới role svc_orders_read ở test cluster:
SELECT * FROM commerce.orders_by_id
WHERE tenant_id = 'shop-test' AND order_id = 'O-101';

-- Phải bị từ chối khi role chỉ có SELECT:
INSERT INTO commerce.orders_by_id (
  tenant_id, order_id, status
) VALUES ('shop-test', 'O-denied', 'NEW');
~~~

Schema/table columns trong ví dụ phải khớp fixture CQL thật; nếu table thiếu columns, parser error không chứng minh role denied. Test cần xác minh lỗi authorization của Cassandra từ driver, đồng thời test `DROP`/`ALTER` bị từ chối và select ở table nhạy cảm khác bị deny.

### 16.6. Neo4j: kiểm tra graph privilege và role hiệu lực

Trên database test với edition cho phép, dùng principal reader:

~~~cypher
MATCH (o:Order {
  tenantId: $tenantId, orderId: $orderId
})
RETURN o.orderId AS id;
~~~

Sau đó thử mutation trên fixture riêng:

~~~cypher
MATCH (o:Order {
  tenantId: $tenantId, orderId: $orderId
})
SET o.status = 'MUTATED_WITHOUT_PERMISSION';
~~~

Kỳ vọng reader bị từ chối mutation vì **permission**, không phải chỉ trả 0 rows vì role không thấy node. Neo4j còn có graph filtering/visibility semantics có thể khiến một số queries thấy tập dữ liệu khác; phân biệt **permission-denied error** với “không quan sát thấy node”. Test riêng readers không được tạo user, drop database hoặc tạo constraint. Cần xem effective roles, inherited privileges và edition/version.

### 16.7. Hai bộ tests khác nhau: DB role và tenant ACL

Một reader có thể pass test “không thể ghi MongoDB” nhưng vẫn đọc Order của tenant khác vì có quyền `find` toàn collection. Bởi vậy:

| Bộ kiểm thử | Câu hỏi |
| --- | --- |
| **Database RBAC** | Principal có bị giới hạn vào các lệnh/tài nguyên không? |
| **Application authorization** | Actor A có bị chặn khi truy cập Order của actor/tenant B không? |
| **Concurrency/invariant** | Writer có bị chặn khi version/status sai hoặc replay operation ID không? |
| **Data minimization** | CDC/projector có mang PII sang target không được phép không? |

Không thay một bộ tests bằng bộ khác. Ví dụ reader DB có thể hoàn toàn read-only nhưng vẫn gây lộ hồ sơ bí mật nếu HTTP layer cho phép thay `tenantId` tùy ý.

## 17. Quyền bị từ chối là tín hiệu kỹ thuật và bảo mật cần phân loại

Các lỗi có bề ngoài tương tự nhưng hướng xử lý khác nhau:

| Tình huống | Nguyên nhân có thể | Ứng xử |
| --- | --- | --- |
| `401` ở HTTP API | User không xác thực được | Xử lý AuthN ở biên |
| `403` ở HTTP API | User không đủ quyền nghiệp vụ | Chặn action; không động tới DB role |
| MongoDB `Unauthorized` | Service principal không có action/resource | Kiểm tra manifest, không fallback admin |
| Redis `NOPERM` | Command/key/channel không được ACL cho phép | Sửa scope/command đúng nhu cầu và review |
| Cassandra Unauthorized | CQL role thiếu permission hoặc authorizer cache | Kiểm tra table/resource/permission và cluster config |
| Neo4j security forbidden | Graph/DB privilege bị chặn | Kiểm tra effective role/edition và query path |
| Network timeout | Chưa đến DB/auth service hoặc mất response | Không tự kết luận 403/404 |
| TLS certificate error | Không xác minh được server identity | Dừng kết nối; không tắt TLS verification để chữa nhanh |
| Credential expired/rotated | Client pool còn secret cũ | Rotate/reconnect theo runbook |
| Row không tìm thấy | Query thành công nhưng không có row | Có thể NotFound/projection lag, **không phải permission denial mặc định** |

### 17.1. Không map mọi database exception thành 404

Sai:

~~~java
try {
    return orderReader.read(tenantId, orderId);
} catch (Exception ignored) {
    return null; // Có thể che Unauthorized/timeout thành NotFound.
}
~~~

Đúng hơn là phân loại lỗi domain/hạ tầng:

~~~java
sealed interface ReadOutcome
    permits ReadOutcome.Found,
            ReadOutcome.NotFound,
            ReadOutcome.Unavailable {

    record Found(String orderId, String status)
        implements ReadOutcome {}
    record NotFound() implements ReadOutcome {}
    record Unavailable(String incidentCode)
        implements ReadOutcome {}
}
~~~

Trong application, **database permission denied** thường là lỗi triển khai/credential/configuration nghiêm trọng, được phân loại theo internal exception và alert; có thể trả một response hạ tầng an toàn (không rò chi tiết role) cho client. Không coi mọi `Unauthorized` từ DB là “người dùng HTTP bị cấm” vì backend không trực tiếp hiểu actor nếu nhiều HTTP users dùng chung principal service.

### 17.2. Lỗi cấu hình quyền không nên được tự retry vô hạn

Nếu token/secret/role thiếu quyền cố định, retry cùng lệnh hàng trăm lần chỉ tăng tải và che lỗi. Dừng, alert, kiểm tra provisioning/rotation. Với token hết hạn có cơ chế refresh hợp lệ, có thể thử refresh theo budget, **không nhảy sang admin principal**.

### 17.3. Deny-by-default khi nguồn xác thực không sẵn sàng

Nếu ứng dụng không xác nhận được user identity/tenant hoặc policy cho một thao tác nhạy cảm, không trả private data từ Redis cache hay Neo4j projection “vì backend chưa kịp phản hồi”. Thiết kế fail-closed hoặc một phương thức authorization được phép theo policy rõ; caching quyết định quyền cần TTL/revocation contract riêng, không dựa trên default allow.

## 18. Kiểm tra permission drift sau triển khai

Một role có thể bị mở rộng khi khắc phục sự cố, khi đổi driver, nâng cấp database hoặc copy setup từ staging. Cần so sánh **desired privilege manifest** với **effective privileges** định kỳ:

~~~text
Desired policy (reviewed)
           |
           v
 Provision + role assignment
           |
           v
   Inspect effective rights
           |
           +-- unexpected GRANT? -> alert/revoke via approval
           +-- expected DENY gone? -> test fails
           +-- missing necessary right? -> fix narrow policy
           |
           v
      Audit and attest
~~~

### 18.1. Các thay đổi phải có nguồn gốc

Ghi nhận ai tạo user, ai cấp role, ticket nào, resource nào được mở, thời điểm, lý do và hạn hết quyền. Một change cấp tạm quyền DDL phải có **expiry** và bằng chứng revoke, không chỉ ghi “sẽ thu hồi sau deploy” trong ticket.

### 18.2. Không chỉ quan sát role definition

Effective permissions có thể đến từ **nhiều roles**, inheritance, built-in roles, public/default access, policies ngoài database và network/IAM control plane. Một role reader được khai báo đúng nhưng principal còn gắn role admin khác thì **tổng quyền vẫn quá rộng**.

Ví dụ audit phải nhìn:

~~~text
principal=svc_orders_read
assignedRoles:
   - orders_reader           // expected
   - dbAdmin                 // unexpected, investigate

result: FAIL least-privilege review
~~~

Với Redis, kiểm tra ACL users và command/category/key patterns thực tế; với Cassandra, role inheritance/resource grants; với Neo4j, effective database/graph roles và privilege precedence theo edition.

### 18.3. Không biến policy scan thành chỗ chứa secrets

Manifest/audit report nên ghi **identifiers và permission sets**, không chụp nguyên password, tokens, connection strings có credentials hoặc raw event payload. Kết quả permission diff có thể chứa tên database, tenant hoặc services nhạy cảm; bảo vệ truy cập artifact và retention.

### 18.4. Test theo phiên bản server và driver

Khi upgrade MongoDB/Redis/Cassandra/Neo4j hoặc đổi Java driver:

1. Pin phiên bản trong staging.
2. Chạy positive/negative permission integration tests.
3. Kiểm tra commands startup/handshake mới có được yêu cầu không.
4. Kiểm tra role/category semantics thay đổi hay không.
5. Triển khai canary với principal bị hạn chế, quan sát 401/403/NOPERM/Unauthorized.
6. Chỉ mở quyền được chứng minh thật sự cần.

Không dùng “đổi version rồi nếu lỗi thì cấp admin tạm” làm kế hoạch migration.

## 19. Auditing và observability cho truy cập NoSQL

Audit quan trọng nhất khi có tài khoản khác nhau: có thể trả lời **principal nào thực hiện command nào, vào lúc nào, trên tài nguyên gì, được phép hay bị từ chối**. Những trường gợi ý:

~~~json
{
  "timestamp": "2026-11-29T10:15:00Z",
  "service": "orders-command",
  "environment": "production",
  "dbEngine": "mongodb",
  "dbPrincipal": "svc_orders_write",
  "operation": "update",
  "resource": "commerce.orders",
  "authDecision": "ALLOW",
  "result": "VERSION_CONFLICT",
  "traceId": "trace-redacted",
  "changeTicket": null
}
~~~

`authDecision=ALLOW` là việc database cho phép command; `result=VERSION_CONFLICT` là nghiệp vụ từ chối điều kiện update. Hai điều này không mâu thuẫn: **có quyền thực hiện lệnh** khác với **lệnh có đáp ứng invariant hay không**. Log không cần chứa raw Order payload, password, connection URI hoặc access tokens.

### 19.1. Sự kiện audit và metrics phải tách biệt

| Quan sát | Ví dụ | Phản ứng |
| --- | --- | --- |
| Role/user changes | Principal được thêm role admin | Change approval, alert nếu ngoài cửa sổ |
| Permission denied bất thường | Reader cố gọi `DROP`, `FLUSHALL` | Điều tra bug/compromise, không auto-elevate |
| Auth failures tăng | Credential hết hạn hoặc brute force | Rotation/runbook, rate limiting và cảnh báo |
| Secret reads ngoài giờ | Migration secret được đọc không có job | Security alert |
| Query nhầm namespace | Redis writer truy cập `sessions:*` | Chặn/điều tra tenant or key builder |
| DDL ngoài migration window | CreateIndex/ALTER/DROP | Block policy/alert nếu có |
| Network access trái đường | Pod đọc kết nối DB admin endpoint | Network policy/identity review |
| Excessive cross-tenant denied calls | HTTP actor thử nhiều tenants | Audit business authorization/enumeration |

### 19.2. Telemetry đề xuất

~~~text
db_auth_failed_total{engine,service,reasonClass}
db_permission_denied_total{engine,service,operationClass}
db_role_change_total{engine,changeType,environment}
db_secret_rotation_failure_total{service,engine}
db_admin_session_started_total{environment}
db_migration_credential_active_seconds{jobType}
db_unexpected_resource_access_total{service,engine}
db_connection_pool_in_use{service,engine,credentialClass}
~~~

Đây là tên metric **minh họa của ứng dụng/collector**, không mặc định được mọi database exporter hỗ trợ. Không đưa raw `orderId`, `userId`, token, connection URI hoặc hàng triệu principal IDs vào metric labels; với audit chi tiết, dùng log/tracing có giới hạn quyền và retention.

### 19.3. Không lưu đủ loại truy vấn chứa PII chỉ để tiện debug

MongoDB filters, Cassandra CQL bound values, Neo4j Cypher parameters và Redis key names có thể chứa thông tin nhạy cảm. Log query shape và normalized operation name; áp redaction/allowlist khi ghi parameter values. Công cụ profiler hoặc slow query logging phải được review quyền và retention, không để lộ secrets trong support channel.

### 19.4. Audit không phải thay transaction receipt

Một audit log ghi “worker đã gọi update” **không chứng minh DB commit**. Với các thao tác business quan trọng cần decision/operation ledger, transaction outcome và đối soát unknown commit. Audit phục vụ truy vết và điều tra; không dùng nó như một nguồn quyết định Order `PAID` nếu log có thể bị mất/ghi trễ.

## 20. Khi credential bị lộ: thu hồi đúng principal, không làm ngừng toàn hệ

Tình huống: secret của `orders-api-reader` lộ từ một log. Nếu hệ phân tách đúng, attacker có thể bị giới hạn vào **quyền đọc trên một tập collections/tables/keys/graphs**, thay vì tự có quyền xóa dữ liệu hoặc cấp superuser. Tuy nhiên **đọc trái phép vẫn có thể gây exfiltration nghiêm trọng**; phân tách quyền giảm blast radius chứ không biến lộ secret thành sự cố nhỏ.

### 20.1. Quy trình phản ứng theo thứ tự ưu tiên

~~~text
Credential exposure detected
          |
          v
  Validate incident scope
  (service principal, resources, time)
          |
          v
  Contain: block/revoke compromised identity
  and unauthorized network paths
          |
          v
  Provision replacement restricted identity
          |
          v
  Rotate applications / close old pools
          |
          v
  Verify old credential denied,
  new credential ALLOW/DENY tests pass
          |
          v
  Investigate reads/writes and data exposure
          |
          v
  Recover, document, prevent recurrence
~~~

Trong sự cố thật, **containment và availability** có thể cần phối hợp nhiều bước song song. Không trì hoãn revoke một secret đã bị attacker sử dụng chỉ để giữ service online. Cần quy trình canary/failover credentials từ trước để giảm downtime.

### 20.2. Đánh giá quyền hiệu lực tại thời điểm lộ

Phải xem:

- Principal trực tiếp được gán roles nào?
- Roles có inheritance/public/default privileges nào không?
- Credential có thể dùng từ mạng bên ngoài không, hay bị hạn chế bằng IP/VPC/mTLS?
- Đã có recent denied commands như `DROP`, `ACL`, `CREATE USER` không?
- Có read bulk, export hoặc query bất thường chứa PII/tenant khác không?
- Các kết nối/long-lived sessions có cần bị đóng cưỡng bức không?
- Có backup, connector hoặc secret copies ở CI, cron, support tickets không?

Chỉ đổi password trong secret manager không đủ nếu database user chưa đổi credential, các connection cũ còn sống, hoặc secret vẫn hiện trong logs/images.

### 20.3. Ví dụ: lộ quyền migration nguy hiểm hơn reader

Một migration account được quyền `ALTER` table/Cypher constraint hoặc `createIndex/collMod` trong một cửa sổ ngắn. Nếu bị lộ, nguy cơ bao gồm **schema phá hủy dữ liệu, thay đổi index/validation, business writes không được phép hoặc exfiltration từ backfill**. Vì vậy cần time-boxed credentials, approval, audit, isolated runner, network policy, secret injection chỉ ở job và revoke sau khi kết thúc.

### 20.4. Break-glass là đường truy cập ngoại lệ, không phải fallback

Một emergency access có thể cần `root`/`SUPERUSER` hoặc quyền cao tương đương, nhưng nên:

1. Yêu cầu xác thực mạnh, phê duyệt/just-in-time access phù hợp.
2. Có ticket/incident ID và thời hạn phiên rõ.
3. Ghi audit đầy đủ, theo dõi hoạt động và bảo vệ artifacts.
4. Không lưu credential break-glass trong code/pod environment của HTTP service.
5. Thu hồi sau khi xử lý và review những lệnh đã chạy.

Không lập trình “nếu reader bị deny thì dùng break-glass admin” trong Java request handler. Đó là đường vượt kiểm soát.

## 21. Những tình huống cần thiết kế bổ sung

### 21.1. Application dùng chung tài khoản cho nhiều tenants

Nếu Order API xử lý tenant A và B, nó có thể sử dụng một MongoDB principal có `find` trên chung collection. Vai trò DB **không tự tách tenants**, nên application policy bắt buộc scope query và kiểm tra ownership. Nếu yêu cầu cách ly cấp tenant được đưa vào threat model nghiêm ngặt, cần đánh giá:

- Database/keyspace/schema per tenant hoặc deployment riêng.
- Credential per tenant nếu số lượng và vận hành cho phép.
- Role/resource boundary của store có đủ hẹp không?
- Routing/connection pool chọn đúng tenant có an toàn không?
- Cross-tenant negative tests, backup/restore/migration đúng scope không?

Không dùng một Redis ACL key pattern kiểu `commerce:*` rồi cho rằng mọi business tenant đã được cô lập. Không để client tự gửi tên database/graph/collection rồi driver mở kết nối theo tên ấy mà bỏ authorization.

### 21.2. Query service cần đọc và đồng bộ cache

Một endpoint GET có thể muốn đặt cache sau khi đọc MongoDB. Nếu process chỉ có read credential MongoDB nhưng có write credential Redis cache, hãy giải thích rõ **tại sao cần Redis SET**, scope key và TTL. Không cấp quyền MongoDB update cho API chỉ vì nó cần ghi cache Redis. Một lỗi cache phải được phân loại; không thể làm Order đọc thất bại thành “MongoDB NotFound”.

### 21.3. Worker có thể phải xoá dữ liệu theo retention

Tác vụ xóa theo retention/legal request có thể cần `remove` ở MongoDB, `DEL` Redis, delete rows/tombstones Cassandra và delete relationships/nodes Neo4j. Đây là **privacy/lifecycle deletion workflow** riêng có approval, audit và xác định phạm vi từng kho:

~~~text
Approved deletion request
    -> check legal hold / retention
    -> authoritative deletion decision
    -> per-store deletion commands
    -> progress receipts and reconciliation
    -> verify no unauthorized resurrection after restore
~~~

Không cấp khả năng xóa hàng loạt cho HTTP reader hoặc general projector để tiện cleanup. Phải xác định bản sao cache, backup và audit retention theo chính sách; Cassandra tombstone/compaction, Redis TTL, MongoDB backups, Neo4j relationships có semantics khác nhau.

### 21.4. Admin tools và database GUI trên laptop

Một nhân viên điều tra production qua GUI/cqlsh/mongosh nên dùng **human identity** được phân quyền phù hợp, MFA/SSO/approval nếu hỗ trợ; không copy service secret production vào laptop. Sau điều tra, log phải cho biết **ai** đã đọc dữ liệu. Developer chỉ cần xem metadata hoặc query giải thích nên được cấp read/monitor hạn chế, không mặc định admin quyền xóa.

### 21.5. Backup/restore là quyền rất nhạy cảm

Đọc backup có thể cho phép truy cập **toàn bộ dữ liệu mà reader app thường không thể xem**; restore có thể ghi đè collection/cluster và phá business invariants. Backup operators cần principal/credentials, storage bucket/IAM và KMS riêng, có audit và encryption controls. Không coi backup là thao tác “read-only vô hại”.

### 21.6. Data migration có thể vượt quyền tenant dù không dùng admin

Một backfill runner có quyền đọc mọi documents của một collection có thể sao chép dữ liệu tenant A sang graph tenant B do bug mapping. Phân quyền DDL đúng vẫn không bảo đảm migration nghiệp vụ đúng. Cần tenant-aware data validation, sampling, source/target counts, version guards, checkpoint và **cross-tenant post-conditions**.

### 21.7. IAM/VPC không thay permission database

Cloud IAM chỉ cho workload mở TCP tới DB không tự giới hạn `DELETE`/`DROP` bên trong DB nếu server principal vẫn có quyền. Ngược lại, database chỉ cho phép `find` nhưng network mở public và secret dễ đoán vẫn là rủi ro exfil. Cần **defense in depth**: network, TLS, service identity, database role, application authorization và audit.

## 22. Ma trận triển khai một hệ thống NoSQL nhiều kho

Giả sử một nền tảng Order Java có những components:

| Component | Đầu vào/đầu ra | Principal DB cần | Không cần |
| --- | --- | --- | --- |
| `orders-query-api` | HTTP GET, MongoDB OrderView | MongoDB read; Redis cache read nếu dùng | MongoDB write, Redis admin, migration |
| `orders-command-api` | HTTP POST/PATCH, MongoDB Order mutation | MongoDB scoped find/insert/update + receipt | MongoDB userAdmin, drop, Neo4j admin |
| `event-dispatcher` | MongoDB outbox → event bus | MongoDB outbox read/change stream | MongoDB Order update hoặc schema DDL |
| `orders-redis-projector` | Event bus → Redis cache | Redis SET/DEL/EXPIRE namespace Order | Redis FLUSHALL/ACL/CONFIG |
| `orders-cassandra-projector` | Event bus → history table | Cassandra MODIFY/SELECT history scoped | Cassandra ALTER/DROP/CREATE ROLE |
| `orders-neo4j-projector` | Event bus → graph Order relation | Neo4j graph privileges đúng labels/types | Neo4j user admin và DB drop |
| `schema-migration-job` | Release schema/index change | Per-store DDL scoped, time-limited | Human admin shared secret; HTTP runtime |
| `backfill-runner` | Old data → new versioned representation | Read source + conditional write target | DDL/drop/user admin không thuộc job |
| `backup-operator` | Backup/restore theo runbook | Backup/restore + storage/KMS permissions | Embedded secrets trong application |
| `security-operator` | Provision/revoke identities | Identity/role management có audit | Business HTTP request path |

### 22.1. Cấp quyền từ manifest theo workload

Mỗi deployment manifest nên có:

~~~yaml
workload: orders-redis-projector
environment: production
principal: svc_orders_cache_write
databaseEngine: redis
purpose: "Apply Order projection events to cache"
allow:
  commands: [GET, SET, DEL, EXPIRE, PTTL, PING]
  keyPatterns:
    - "commerce:orders:*"
denyIntent:
  commands: [FLUSHALL, FLUSHDB, CONFIG, ACL, SHUTDOWN]
  keyPatterns:
    - "commerce:sessions:*"
    - "commerce:inventory:*"
requires:
  tls: true
  secretsFrom: workloadSecretManager
  sourceEventDeduplication: true
  observedAuthErrorsAlert: true
~~~

Đây là **mẫu policy cho security review**, không phải ACL syntax hay một file tool tự đọc trong bài. Việc không liệt kê command trong allowlist không thay việc kiểm tra **effective ACL**; test cần chứng minh những command nguy hiểm thật sự bị từ chối.

### 22.2. Khi nào dùng separate deploy thay vì chỉ separate DAO

- **Ranh giới dữ liệu nhạy cảm:** một process chỉ cần quyền đọc public data không nên giữ secret ghi private data.
- **Ranh giới lifecycle:** migration job sống vài phút không nên chạy thường trực như API.
- **Ranh giới sự cố:** worker CDC có thể bị input độc hại từ stream, nên không cùng process với admin credential.
- **Ranh giới trách nhiệm:** query team, command team, DBA và security team có owners/approvals khác nhau.
- **Ranh giới tải:** tách pools và credentials giúp điều tra/limit traffic, nhưng phải tránh số connections tổng vượt DB capacity.

Không tách process chỉ vì “microservices luôn tốt hơn”; hãy cân nhắc complexity, availability, network hops và operational overhead. Điều bắt buộc vẫn là **runtime không sở hữu quyền không cần thiết**.

### 22.3. Cross-store consistency vẫn cần cơ chế riêng

MongoDB Order đã commit nhưng Redis/Cassandra/Neo4j chưa đồng bộ là một bài toán projection lag, **không phải vấn đề chỉ cần cấp thêm quyền**. Cấp MongoDB write cho mọi projector để nó “tự sửa Order gốc” làm tăng rủi ro double-write. Thiết kế outbox, event IDs, idempotent consumers, version checks và reconciliation theo owner của từng miền.

## 23. Bài tập thực hành

### 23.1. Đề bài

Xây một hệ thống Java có bốn endpoints và hai background jobs:

~~~text
GET   /orders/{orderId}
PATCH /orders/{orderId}/status
GET   /orders/{orderId}/history
GET   /orders/{orderId}/courier

JOB-1: event projector MongoDB outbox -> Redis/Cassandra/Neo4j
JOB-2: release migration add sourceVersion/index
~~~

Mô hình dữ liệu:

- MongoDB `commerce.orders`: Order source-of-truth, `tenantId`, `orderId`, `status`, `version`.
- MongoDB `commerce.operation_receipts` và `outbox`: idempotency/đồng bộ.
- Redis `commerce:orders:<tenant>:<order>:summary`: cache.
- Cassandra `commerce.order_events_by_order`: history theo partition key.
- Neo4j `(:Order)-[:ASSIGNED_TO]->(:Courier)`: graph projection.

Yêu cầu người học thiết kế principal, role, credentials và luồng xử lý **không dùng chung admin account**.

### 23.2. Bài 1 — lập bảng quyền

Liệt kê từng backend call của 4 endpoints và 2 jobs, ánh xạ:

~~~text
HTTP route/job
   -> authenticated actor / service principal
   -> DAO/query/command
   -> database/collection/table/key/graph resource
   -> allowed actions
   -> denied actions
~~~

Đảm bảo `GET /orders/{id}` không có credential ghi MongoDB, còn migration không dùng secret app runtime. Nếu một HTTP service vừa read vừa write MongoDB, giải thích vì sao cần/không thể tách thành query/command deployments.

### 23.3. Bài 2 — MongoDB roles

1. Tạo `orders_reader` chỉ có `find` trên `commerce.orders`.
2. Tạo `orders_command_writer` có `find/insert/update` scoped collection và receipt.
3. Tạo migration role có `createIndex` trên Order collection, chỉ thêm quyền update khi backfill cần.
4. Tạo principals riêng, dùng credentials từ secret store trong integration tests.
5. Chạy tests: reader đọc thành công, reader ghi bị từ chối code Unauthorized, writer không drop collection, migrator chỉ chạy DDL trong scope.
6. Bỏ quyền migration rồi xác nhận createIndex tiếp theo bị từ chối; đừng thực hiện destructive tests trên production.

### 23.4. Bài 3 — Redis ACL

1. Định nghĩa key namespaces Order, Session, Inventory tách nhau.
2. Cấp user reader chỉ `GET/MGET/PTTL` trên `commerce:orders:*`.
3. Cấp writer `SET/DEL/EXPIRE` đúng namespace.
4. Test reader gọi SET → NOPERM, writer GET sessions → NOPERM.
5. Kiểm tra client handshake/health commands và không mở `+@all` vô cớ.
6. Tạo trường hợp cache miss/Redis outage và chứng minh không fallback admin; HTTP Order authority vẫn ở MongoDB.

### 23.5. Bài 4 — Cassandra roles

1. Bật đúng authenticator/authorizer cho test cluster.
2. Cấp `SELECT` table `orders_by_id` cho reader, `SELECT/MODIFY` trên `order_events_by_order` cho projector.
3. Chứng minh writer không `ALTER/DROP`; reader không `MODIFY`.
4. Thử query khác tenant với reader có table-level SELECT, giải thích vì sao cần trusted tenant scope trong Java.
5. Tạo LWT `IF NOT EXISTS` cùng `operationId`, phân biệt business idempotency với database role.

### 23.6. Bài 5 — Neo4j privileges

1. Kiểm tra Neo4j edition/version có hỗ trợ graph privileges cần thiết hay không.
2. Tạo role reader đọc `Order/Courier` theo scope, role writer tạo/đổi relationship theo mô hình.
3. Chạy negative tests: reader không SET property, không CREATE/DELETE edge, không tạo constraint/user.
4. Dùng source identity, tenant checks ở **cả hai endpoints** của relationship.
5. Tạo cuộc đua reassign hai Couriers và kiểm tra version/graph invariant; RBAC không tự xử lý concurrency.

### 23.7. Bài 6 — migration và thu hồi quyền

Lập kế hoạch:

~~~text
expand schema
  -> run backfill (checkpoint every N items)
  -> reconcile old/new versions
  -> verify counts and tenant scope
  -> deploy version that relies on new data
  -> contract old schema
  -> revoke migration credentials
~~~

Thử kill job giữa batch, restart và xác nhận không ghi trùng/ghi lùi dữ liệu. Kiểm tra quyền DDL bị từ chối **sau khi revoke**. Viết runbook rollback/backup, hạn chế quyền phá hủy và đánh giá ảnh hưởng của app version cũ đang chạy.

### 23.8. Bài 7 — sự cố lộ credential

Giả lập credential reader bị lộ trong một log test:

1. Xác định resource/action có thể bị lạm dụng.
2. Revoke/rotate identity tương ứng, không đổi tất cả principals theo cảm tính.
3. Đóng old connection pools, kiểm tra credentials cũ không dùng được.
4. Kiểm tra audit read activity, network sources và thời điểm.
5. Chứng minh runtime services không giữ migration/admin secret.
6. Viết báo cáo về blast radius được giới hạn và những rủi ro exfiltration còn lại.

### 23.9. Tiêu chí đánh giá

| Tiêu chí | Đạt khi |
| --- | --- |
| Separation of duties | Đọc/ghi/admin/migration có owner/principal riêng phù hợp |
| Least privilege | Role gắn đúng action và resource, không mặc định full cluster |
| Database-specific semantics | Không coi Redis ACL, Cassandra `MODIFY` và Neo4j graph privileges là một |
| Java clients | Dùng credential đúng process, pool lifecycle, không log secret |
| Business authorization | Tenant/ownership/state transition vẫn được kiểm tra ngoài DB RBAC |
| Migration control | DDL/backfill có approval, time window, checkpoint, revoke |
| CDC/projector | Nguồn read, đích write scoped, không có quyền sửa nguồn trái nhiệm vụ |
| Negative tests | Test denied **vì permission**, không vì timeout/schema error |
| Incident response | Có runbook rotate/revoke, verify old credentials denied |
| Auditing | Theo dõi role changes, DB authorization errors, không lộ PII/secret |
| Recovery | Có backup/reconciliation, không dùng admin fallback để sửa lỗi |

## 24. Những hiểu lầm cần tránh

### 24.1. “Đã có `@PreAuthorize`, database role không quan trọng”

Một bug code, lỗ hổng thư viện hoặc RCE có thể bỏ qua annotation và gọi thẳng driver bằng service credential. Nếu credential rộng, hậu quả lớn. **Cần cả application authorization và DB least privilege**.

### 24.2. “Read-only nghĩa là không có rủi ro”

Một reader có thể quét toàn bộ PII, API keys được lưu sai chỗ hoặc dữ liệu kinh doanh bí mật. Hạn chế resource scope, data minimization, network, audit, rate limiting và retention. Read-only **chỉ loại bỏ một nhóm khả năng ghi**, không loại nguy cơ exfiltration.

### 24.3. “Writer không cần đọc bất kỳ dữ liệu nào”

Nhiều writer cần kiểm tra version, receipt hoặc state hiện tại. Quyền `find` có thể chính đáng nếu hẹp; không ép một writer thành write-only rồi làm app khó kiểm soát concurrency. Điều sai là **cấp read trên mọi DB khi chỉ cần một collection**.

### 24.4. “Migration dùng admin, chạy xong là tự an toàn”

Nếu credential vẫn ở CI variables, Kubernetes Secret hay log, quyền cao còn tồn tại. Phải revoke/time-box và test old credential denied, đóng pools, lưu audit. Job đã kết thúc **không đồng nghĩa credential đã bị thu hồi**.

### 24.5. “Redis ACL key pattern đủ để cô lập tenant”

Key pattern giới hạn những keys client được phép truy cập theo prefix, nhưng nếu nhiều tenants trong cùng pattern, hoặc Java lấy tenant từ header tùy ý, cross-tenant leak vẫn có thể xảy ra. Hãy kết hợp key naming, principal scope, trusted tenant and business policy.

### 24.6. “Cassandra GRANT MODIFY nghĩa là chỉ INSERT”

`MODIFY` có thể bao phủ nhiều DML writes theo resource. Nếu cần bất biến immutable event, thiết kế table/conditional writes và domain controls; không tuyên bố Cassandra table role đã tự khóa mọi UPDATE/DELETE.

### 24.7. “Neo4j MERGE và role writer đảm bảo không có duplicate relationship”

Role chỉ xác nhận được phép mutate; `MERGE` một pattern không tự đảm bảo cardinality toàn graph nếu thay đích hoặc concurrent writers. Cần constraints phù hợp, locking/CAS/version và integrity tests.

### 24.8. “Cứ cấp admin khi framework startup lỗi”

Nếu ORM tự tạo schema/index hoặc health check cố write, cần chuyển thao tác sang deployment/migration hoặc chỉnh health check. Việc cấp admin cho runtime chỉ che kiến trúc không đúng separation of duties.

### 24.9. “Thêm hai clients trong cùng JVM là đã cô lập”

Hai clients/credentials có thể giúp code rõ ràng nhưng JVM bị compromise có thể truy cập cả hai secrets. Với boundary bảo mật mạnh cần tách process/deployment, secret access scopes, network và vận hành.

### 24.10. “GRANT là tất cả những gì cần cho security”

Role không tự cung cấp TLS, secure secrets, audit, backup encryption, threat detection, domain authorization, idempotency hay tenant ownership. Bảo mật truy cập là tổ hợp nhiều lớp — **mỗi lớp giải một loại lỗi khác nhau**.

## 25. Checklist code review và production readiness

- [ ] Không có account superuser/admin được truyền vào HTTP API runtime.
- [ ] Có danh tính riêng cho reader, writer, migration, operator và projector theo workload thực.
- [ ] Role được scope theo collection/key pattern/table/graph/commands, không theo thói quen “all permissions”.
- [ ] Principal có owner, env, lifecycle, audit và secret rotation policy.
- [ ] Không lưu credentials trong Git, image, logs, connection URIs chia sẻ hoặc ticket.
- [ ] TLS/network policies được cấu hình và server identity được xác minh.
- [ ] Tất cả query user-facing có trusted tenant/actor authorization; DB role không được coi là row-level ACL.
- [ ] Mutations nghiệp vụ có version/CAS/idempotency và source-of-truth boundaries rõ.
- [ ] Negative tests chứng minh read không write, write không DDL/user-admin, migration hết quyền sau job.
- [ ] Tests chạy với role restricted trên DB test thật; không chỉ dùng mocks hoặc admin.
- [ ] Không fallback thành admin nếu database trả Unauthorized/NOPERM.
- [ ] Migration/DDL/backfill có approval, rollback, checkpoint, verify và time-limited identity.
- [ ] CDC/projectors đọc nguồn và ghi đích bằng credentials khác nhau, không có quyền sửa source khi không cần.
- [ ] Audit ghi nhận identity/operation/resource nhưng không lộ password, secret hoặc raw PII.
- [ ] Có cảnh báo role changes bất thường, failed auth, permission denied và old credential usage.
- [ ] Rotation/revocation được kiểm thử kể cả session/pool cũ và các legacy clients.
- [ ] Backup/restore, human admin và break-glass có policy riêng, không dùng service credential.
- [ ] Sau driver/server upgrade, permission regression tests được chạy lại.

## 26. Tổng kết và tài liệu tham khảo

Một hệ thống Java sử dụng MongoDB, Redis, Cassandra và Neo4j không nên có **một credential toàn quyền cho mọi tác vụ**. Phân quyền cần được thiết kế theo **workload identity, resource scope và action**, sau đó kiểm tra bằng **cả thao tác được phép lẫn thao tác phải bị từ chối**.

Các nguyên tắc chốt:

1. **Reader** chỉ có quyền đọc trên dữ liệu cần thiết; một quyền `find/SELECT/GET/MATCH` không tự bảo đảm tenant authorization.
2. **Writer** có quyền đọc/ghi đúng resource và business command, không có đặc quyền quản trị. Domain state, version, idempotency và transaction vẫn phải được kiểm tra riêng.
3. **Admin/security operator** quản lý identities và hệ thống qua workflow có audit; không cung cấp credential đó cho HTTP runtime.
4. **Migration/backfill** có quyền cao hơn nhưng **có thời hạn và phê duyệt**, tách khỏi application deployment. Chạy expand–migrate–verify–contract và revoke quyền sau job.
5. **CDC/projector** giữ quyền đọc ở nguồn, quyền ghi ở đích; mỗi store có consistency/idempotency và failure semantics riêng.
6. **Java connection pools** phải được tạo bằng đúng credentials của workload, không log secrets và đóng/rotate đúng vòng đời.
7. **Negative tests, audit và incident runbooks** là bằng chứng quyền đã được thực thi, không chỉ là lời mô tả trong kiến trúc.

### Tham khảo kỹ thuật chính thức (đối chiếu theo phiên bản sản phẩm)

- [MongoDB — Role-Based Access Control](https://www.mongodb.com/docs/manual/core/authorization/): users, roles, resources và privilege actions.
- [MongoDB — Built-In Roles](https://www.mongodb.com/docs/manual/reference/built-in-roles/): `read`, `readWrite`, `dbAdmin`, `userAdmin` và các roles vận hành.
- [MongoDB — db.createRole](https://www.mongodb.com/docs/manual/reference/method/db.createRole/): custom roles và scope.
- [MongoDB — Change Streams](https://www.mongodb.com/docs/manual/changeStreams/): quyền truy cập, source events và cursor lifecycle.
- [Redis — Access Control Lists](https://redis.io/docs/latest/operate/oss_and_stack/management/security/acl/): users, commands và key/channel patterns.
- [Redis — Security](https://redis.io/docs/latest/operate/oss_and_stack/management/security/): authentication, network exposure, TLS và threat model.
- [Apache Cassandra — Security](https://cassandra.apache.org/doc/latest/cassandra/operating/security.html): authentication, authorization và bảo vệ cluster.
- [Apache Cassandra — CQL Roles and Permissions](https://cassandra.apache.org/doc/latest/cassandra/developing/cql/security.html): `CREATE ROLE`, `GRANT` và permission resources.
- [Neo4j — Operations Manual / Access Control](https://neo4j.com/docs/operations-manual/current/authentication-authorization/access-control/): RBAC, database và graph privileges.
- [Neo4j — Cypher Manual / Administration](https://neo4j.com/docs/cypher-manual/current/administration/): commands và scope quản trị.
- [Spring Security Reference](https://docs.spring.io/spring-security/reference/): authentication, authorization và method-level security cho Java.
- [OWASP — Principle of Least Privilege](https://owasp.org/www-community/controls/Least_Privilege_Principle): lý do và quy trình giảm quyền.

**Thông điệp cuối:** *Quyền đọc/ghi phục vụ ứng dụng; quyền quản trị và chuyển đổi dữ liệu phục vụ tác vụ được kiểm soát. Khi mỗi principal chỉ có thể làm đúng việc cần thiết, một lỗi Java, một credential bị lộ hoặc một migration chạy sai không còn mặc nhiên có quyền phá hủy toàn bộ dữ liệu NoSQL.*
