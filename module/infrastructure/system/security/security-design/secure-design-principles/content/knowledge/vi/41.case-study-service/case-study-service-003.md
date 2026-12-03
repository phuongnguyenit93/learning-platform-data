# Least privilege cho database account

> **Chương:** Case study service  
> **Mô-đun:** SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES  
> **Phạm vi:** Vận dụng đặc quyền tối thiểu, mặc định an toàn, phòng vệ chiều sâu và xử lý lỗi theo hướng bảo vệ; xác định ranh giới tin cậy, giảm bề mặt tấn công và đánh giá quyết định kiến trúc trước khi triển khai.

## 1. Bài toán: một database account có thể trở thành điểm yếu của cả hệ thống

Một microservice có thể xác thực JWT, kiểm tra quyền theo tenant và dùng TLS đầy đủ nhưng vẫn sở hữu tài khoản database có quyền `SUPERUSER`, `CREATEDB` hoặc toàn quyền trên mọi schema. Khi service bị chiếm, có lỗi SQL injection hoặc thông tin kết nối bị rò rỉ, kẻ tấn công có thể bỏ qua nhiều kiểm soát trong ứng dụng để đọc, sửa hoặc xóa dữ liệu vượt quá chức năng thật sự của service.

**Least privilege cho database account** là thiết kế trong đó danh tính dùng kết nối tới cơ sở dữ liệu chỉ có **quyền chính xác cần để thực hiện nhiệm vụ hợp lệ**, trên **đúng tài nguyên**, trong **đúng môi trường**, trong **khoảng thời gian cần thiết**. Các quyền không được chứng minh là cần thiết phải bị từ chối mặc định.

Điều này bao gồm:

- Được phép **kết nối** tới database nào?
- Được phép **USAGE** schema nào và thao tác trên bảng, view, sequence, function nào?
- Được **SELECT**, **INSERT**, **UPDATE**, **DELETE** dữ liệu nào; có thể giới hạn đến cột hoặc row không?
- Có được **CREATE**, **ALTER**, **DROP** table/schema hoặc thay quyền người khác không?
- Có thể sử dụng extension, chạy stored procedure đặc quyền hay dùng quyền qua role membership không?
- Ai được giữ credential; credential sống bao lâu và có thể bị thu hồi thế nào?
- Nếu account bị chiếm, phạm vi ảnh hưởng lớn nhất là gì?

**Mục tiêu chính không phải chặn hết mọi query.** Nó là bảo đảm người dùng hợp lệ vẫn thực hiện được tác vụ của service, còn một lỗi ở service không trở thành quyền quản trị toàn bộ dữ liệu.

### Kết quả học tập

Sau bài này, người học có thể:

1. Vẽ ranh giới tin cậy ứng dụng–database và xác định tác động khi lộ credential.
2. Thiết kế ma trận operation–table–permission và tách account theo service/mục đích.
3. Phân biệt quyền truy cập database, schema, table, column, sequence, function với quyền sở hữu object.
4. Đọc và tạo ví dụ GRANT/REVOKE cho PostgreSQL mà không sử dụng superuser trong runtime.
5. Giải thích vị trí của Row-Level Security (RLS), view, stored procedure và transaction trong phòng vệ chiều sâu.
6. Lập quy trình migration, rotate khóa, rollout và kiểm tra quyền trong môi trường production.
7. Kiểm thử trường hợp thành công, quyền bị từ chối, dữ liệu sai tenant, credential lộ và service dependency lỗi.

## 2. Case study: Enrollment Service trong nền tảng học trực tuyến

Giả sử hệ thống có ba service:

- **Enrollment Service:** tạo đơn ghi danh, kích hoạt quyền học sau khi xác nhận giao dịch và truy vấn danh sách khóa học mà người dùng đã ghi danh.
- **Payment Service:** sở hữu giao dịch, thông tin phương thức thanh toán và kết quả đối soát.
- **Reporting Worker:** đọc dữ liệu tổng hợp đã được duyệt để xuất báo cáo cho trường học.

Dữ liệu được lưu trong một PostgreSQL cluster, có các schema `enrollment`, `payment` và `reporting`. Mỗi service ban đầu dùng cùng account `platform_app` với quyền đọc/ghi toàn database.

### Tình huống sự cố

Một endpoint của Reporting Worker có lỗi injection trong biểu thức lọc. Nếu account chỉ được đọc một view tổng hợp, phạm vi rò rỉ có thể bị giới hạn. Nhưng nếu account là `platform_app` có quyền trên `payment.card_tokens` hoặc `enrollment.enrollments`, attacker có thể truy cập các bảng không liên quan tới báo cáo.

Tương tự, Enrollment Service có thể bị chiếm thông qua một dependency. Nếu credential của nó có quyền đổi schema, attacker có thể sửa chính các bảng kiểm soát quyền để tồn tại lâu hơn thay vì chỉ thực hiện những thao tác ghi danh thông thường.

### Kiến trúc đích

```mermaid
flowchart LR
  U["Học viên / quản trị trường"] --> G["API Gateway + Authn"]
  G --> E["Enrollment Service + Authz"]
  G --> R["Reporting API / Worker"]
  P["Payment Service"] --> PD[("payment schema")]
  E -->|enrollment_runtime| ED[("enrollment schema")]
  E -->|API/projection đã duyệt| P
  R -->|reporting_reader| RV[("approved reporting views")]
  M["Migration pipeline"] -->|time-bounded migration role| DB[("Database control / DDL")]
  IAM["Identity + secret manager"] -.-> E
  IAM -.-> P
  IAM -.-> R
  IAM -.-> M
```

Thiết kế hướng đến **mỗi principal có nhiệm vụ rõ**, không dùng account chung cho runtime, migration và backup. Nếu Payment Service có schema riêng, Enrollment Service nên truy vấn trạng thái thanh toán qua API đáng tin hoặc view/projection có hợp đồng quyền chặt, thay vì nhận quyền rộng trên toàn schema payment.

## 3. Mô hình đe dọa: account database bị dùng sai ra sao?

| Tác nhân | Khả năng kiểm soát giả định | Thiệt hại khi account quá quyền |
|---|---|---|
| Người dùng ít quyền | Gửi dữ liệu vào endpoint có lỗi injection | Query hoặc sửa bảng ngoài nghiệp vụ, đọc dữ liệu tenant khác |
| Workload bị chiếm | Đọc connection string/credential runtime | Dùng trực tiếp quyền account để thao tác DB |
| Developer/operator bất cẩn | Đưa account owner vào runtime, copy secret vào log | Vô tình thay schema hoặc lộ credential |
| Reporting integration bị lỗi | Chạy query tùy ý bằng credential báo cáo | Đọc bảng thanh toán hoặc dữ liệu PII không cần thiết |
| CI/CD bị xâm phạm | Dùng tài khoản migration vào production | Thay schema, grant quyền hoặc drop bảng |
| Tenant độc hại | Dựa vào query không scope tenant | Đọc/ghi bản ghi tenant khác dù quyền table hợp lệ |
| Người có quyền hỗ trợ | Dùng console/SQL trực tiếp | Xem hoặc sửa dữ liệu ngoài nhiệm vụ, thiếu audit |
| Phụ thuộc secret store lỗi | Service chuyển sang credential "dự phòng" mạnh | Mọi request bị nâng quyền vào DB |

**Giả định cần tránh:** "Account chỉ có quyền từ mạng nội bộ nên không bị lộ." Network isolation giúp giảm tiếp cận, nhưng không thay quyền SQL. Một lỗi injection trong service được phép kết nối vẫn thực hiện query **bằng quyền của service account**.

### Những ranh giới cần bảo vệ

1. Người dùng → API: authentication, authorization, validation.
2. API → database: service identity, connection, quyền SQL, network.
3. Service A → dữ liệu thuộc service B: phân tách ownership và hợp đồng chia sẻ.
4. Tenant A → tenant B: quyền theo row/resource ngoài quyền theo table.
5. CI/CD/operator → production DDL: quyền migration có thời hạn và phê duyệt.
6. Secret manager → runtime: cấp, rotate, thu hồi và audit credential.
7. Database → backup/log/export: dữ liệu rời môi trường vận hành.
8. Lỗi hệ thống → fallback: không được tự dùng quyền cao để vượt qua sự cố.

## 4. Xác định bất biến bảo mật trước khi cấp quyền

**Bất biến (security invariant)** là điều phải luôn đúng trong mọi luồng bình thường, đường lỗi, retry và khi một thành phần bị chiếm trong mô hình đã giả định.

| Mã | Bất biến | Cách xác minh |
|---|---|---|
| DB-PRIV-01 | Runtime role không là superuser, không có `CREATEDB`, `CREATEROLE`, `BYPASSRLS` | Kiểm tra role attributes và negative test |
| DB-PRIV-02 | Enrollment runtime không có quyền DDL trên schema nghiệp vụ | Thử CREATE/ALTER/DROP trong test có kiểm soát |
| DB-PRIV-03 | Enrollment runtime không đọc/ghi các bảng thanh toán nhạy cảm | Kiểm tra quyền thực tế và query âm tính |
| DB-PRIV-04 | Reporting role chỉ đọc dữ liệu được xuất bản cho báo cáo | Chặn ghi và đọc bảng nguồn ngoài view cho phép |
| DB-PRIV-05 | Tenant A không đọc/ghi row riêng của tenant B | Tích hợp quyền tại service và tầng dữ liệu thích hợp |
| DB-PRIV-06 | Credential migration không có trong cấu hình runtime/worker | Kiểm tra deployment và secret access policy |
| DB-PRIV-07 | Dịch vụ lỗi KMS/secret store không tự chuyển sang admin account | Fault-injection test |
| DB-PRIV-08 | Mỗi thay đổi quyền có owner, mục đích, bằng chứng và lịch sử | Review IaC/DDL và audit |
| DB-PRIV-09 | Không có quyền mới tự động do object mới được tạo | Kiểm tra default privileges và role membership |
| DB-PRIV-10 | Từ chối truy cập không tạo side effect trái quyền | Kiểm tra dữ liệu, outbox, log và transaction |

Một test trả `permission denied` cho một bảng không đủ chứng minh toàn bộ account an toàn. Cần đánh giá cả quyền kế thừa qua role khác, owner, function chạy quyền cao, default privileges và các đường ngoài query trực tiếp.

## 5. Phân loại account theo nhiệm vụ

Một thiết kế dễ audit thường tách account dùng kết nối thực tế (LOGIN) khỏi role dùng gom nhóm quyền (NOLOGIN), đồng thời tách account vận hành khỏi runtime.

| Danh tính | Quyền cần có | Quyền không nên có |
|---|---|---|
| `enrollment_runtime` | CONNECT, USAGE schema, SELECT một số bảng, INSERT/UPDATE một số cột | SUPERUSER, DDL, đọc payment secrets, quyền grant |
| `payment_runtime` | Truy cập dữ liệu payment theo nhiệm vụ | Sửa enrollment ngoài hợp đồng, đọc secret của service khác |
| `reporting_reader` | SELECT trên view/projection được phê duyệt | INSERT/UPDATE/DELETE, đọc bảng gốc PII, DDL |
| `enrollment_migrator` | Tạo/đổi object trong schema enrollment khi được cấp phép | Dùng trong pod API thường xuyên, quyền toàn cluster |
| `backup_agent` | Quyền backup theo công nghệ và phạm vi đã định | Ghi dữ liệu nghiệp vụ/DDL không cần thiết |
| `db_operator` | Nhiệm vụ quản trị được phê duyệt, audit | Credential dùng chung cho mọi developer và workload |
| `tenant_scoped_worker` | Quyền nghiệp vụ theo tenant/đối tượng | Bất kỳ tenant khác nếu không có ủy quyền rõ |

**Một account per service** thường là điểm khởi đầu hợp lý; có thể tách thêm theo chức năng read/write, job nhạy cảm, tenant hoặc trust domain khi mức độ rủi ro cần. Không cần tạo account cho mỗi HTTP request nếu chi phí vận hành không hợp lý, nhưng account dùng chung cho tất cả service làm mất khả năng cô lập và điều tra.

### Role membership cũng là quyền

Một account không được `GRANT SELECT` trực tiếp vẫn có thể có quyền thông qua role membership. Phải kiểm tra **effective privileges**, không chỉ câu lệnh grant trực tiếp.

Trong PostgreSQL, tính kế thừa quyền còn phụ thuộc các thuộc tính role và cấu hình membership; với một số membership, người dùng có thể `SET ROLE` để sử dụng quyền khác. Khi review phải xác minh cả quyền kế thừa lẫn khả năng chuyển role, đặc biệt với role owner/migration.

## 6. Tách quyền dữ liệu khỏi quyền quản trị schema

Một nguyên tắc then chốt: **account chạy request không nên là chủ sở hữu (owner) của bảng**.

### Vì sao owner đặc biệt nhạy cảm?

Owner của object PostgreSQL có các năng lực quản trị object như thay định nghĩa, drop object hoặc cấp nhiều quyền liên quan; không thể đơn giản mô hình hóa owner như một user chỉ có `SELECT`/`UPDATE`. Nếu runtime là owner, việc `REVOKE UPDATE` khỏi chính nó có thể không đạt mục tiêu giảm đặc quyền như kỳ vọng.

Mẫu tách:

- `enrollment_owner`: role `NOLOGIN` sở hữu schema/bảng, chỉ được sử dụng bởi quy trình migration được phê duyệt.
- `enrollment_runtime`: role `LOGIN` ứng dụng sử dụng, **không** là owner và **không** là member của owner.
- `reporting_reader`: account đọc riêng trên view được phép.
- `enrollment_migrator`: identity dùng trong pipeline riêng, có thể được cấp quyền sử dụng owner khi triển khai được phê duyệt, không tồn tại trong image/runtime.

### Quyền ở các lớp khác nhau

| Lớp | PostgreSQL privilege liên quan | Ý nghĩa |
|---|---|---|
| Database | `CONNECT`, `CREATE`, `TEMPORARY` | Kết nối, tạo schema hoặc tạo bảng tạm theo phạm vi |
| Schema | `USAGE`, `CREATE` | Truy cập tên object, tạo object trong schema |
| Table/view | `SELECT`, `INSERT`, `UPDATE`, `DELETE`, v.v. | Truy cập dữ liệu và thay đổi bản ghi |
| Column | `SELECT(col)`, `UPDATE(col)`, `INSERT(col)` khi thích hợp | Giới hạn cột trong phạm vi hỗ trợ |
| Sequence | `USAGE`, `SELECT`, `UPDATE` | Cần xem riêng với identity/sequence-backed values |
| Function/procedure | `EXECUTE` | Có thể gọi logic chứa quyền cao hơn |
| Role | membership, `SET ROLE` và thuộc tính quản trị | Có thể tăng effective permissions |
| Object ownership | owner-specific capabilities | Có thể đổi định nghĩa/grant/drop object |
| Default privileges | Quyền tự cấp trên object được tạo trong tương lai | Có thể vô tình mở rộng phạm vi truy cập |

Khi kiểm tra, đừng chỉ nhìn quyền table. Một function `SECURITY DEFINER` hoặc một sequence có quyền `UPDATE` cũng có thể tạo side effect ngoài thiết kế.

## 7. Bước đầu thiết kế: ma trận operation → quyền SQL

Đội phát triển nên xuất phát từ thao tác nghiệp vụ, không bắt đầu bằng câu `GRANT ALL ON ALL TABLES`.

| Use case | Bảng/đối tượng liên quan | Phép SQL cần | Đối tượng không cần |
|---|---|---|---|
| Học viên xem ghi danh của mình | `enrollment.enrollments` | `SELECT` với điều kiện owner/tenant | Payment card tokens, schema migration |
| Tạo yêu cầu ghi danh | `enrollment.enrollments` | `INSERT` các cột được cho phép | `DELETE`, sửa vai trò admin |
| Kích hoạt khi đã thanh toán | `enrollment.enrollments` và bản ghi payment đã được xác nhận | `SELECT`/`UPDATE` cột trạng thái; gọi API payment hoặc projection hẹp | `UPDATE` bảng payment, DDL |
| Phát sự kiện sau commit | `enrollment.outbox` | `INSERT` event, worker `SELECT`/`UPDATE` xử lý | Ghi event vào topic nhạy cảm khác |
| Xuất báo cáo tổng hợp | `reporting.enrollment_summary` | `SELECT` view hoặc bảng tổng hợp đã duyệt | Đọc bảng PII raw hoặc sửa dữ liệu |
| Migration thêm cột/index | Schema `enrollment` | DDL có phê duyệt theo phiên deploy | Quyền DDL trong application pool |
| Backup và restore | Dữ liệu/snapshot theo quy trình | Quyền phù hợp cơ chế backup | Đồng nhất với tài khoản đọc của ứng dụng |

Khi service cần ghi một cột duy nhất, cân nhắc **column-level grants** hoặc stored procedure được kiểm soát. Khi nghiệp vụ cần nhiều bảng trong một transaction, phải cân bằng mức granularity với khả năng duy trì schema mà không dùng wildcard rộng.

### Chú ý: SQL privilege không thay nghiệp vụ

`UPDATE(status)` trên table vẫn cho phép cập nhật trạng thái ở nhiều row nếu không có ràng buộc row/authorization. Database role có quyền `SELECT` trên bảng vẫn có thể đọc bản ghi của tenant khác trừ khi có chính sách dữ liệu phù hợp. Vì thế cần phòng vệ nhiều lớp: service-level authorization, transaction/business invariants, RLS khi đúng threat model, auditing và least privilege của account.

## 8. PostgreSQL: tạo role/owner và phân quyền ban đầu

Các ví dụ dưới đây là **mẫu tham khảo** cho PostgreSQL, không phải script áp dụng trực tiếp production. Hãy chạy trên môi trường thử nghiệm với tên database/schema, owner, quyền và credential đã được xác minh. DDL tạo role/schema do DBA hoặc pipeline có quyền tương ứng thực hiện; **không** chạy các lệnh quản trị bằng service runtime.

### Ví dụ cấu trúc role

```sql
-- Chạy bằng account quản trị được phê duyệt, không dùng trong runtime.
CREATE ROLE enrollment_owner NOLOGIN;
CREATE ROLE enrollment_runtime LOGIN;
CREATE ROLE reporting_reader LOGIN;

-- Credential runtime được cấp riêng qua secret manager/identity provider;
-- không hardcode mật khẩu mẫu hoặc credential thật vào migration SQL.

CREATE SCHEMA enrollment AUTHORIZATION enrollment_owner;
CREATE SCHEMA reporting AUTHORIZATION enrollment_owner;

-- Giới hạn quyền mặc định ở cấp database, sau đó cấp lại đúng chủ thể.
-- Tên learning_prod là ví dụ; cần xem ảnh hưởng đến các role khác.
REVOKE ALL ON DATABASE learning_prod FROM PUBLIC;
GRANT CONNECT ON DATABASE learning_prod
  TO enrollment_runtime, reporting_reader;

-- Hạn chế quyền schema public theo yêu cầu triển khai.
REVOKE CREATE ON SCHEMA public FROM PUBLIC;
```

**Điều kiện áp dụng:** lệnh `REVOKE ALL ON DATABASE ... FROM PUBLIC` có thể ảnh hưởng các service khác đang dùng database nếu chưa có grants riêng; phải thực hiện sau inventory và thử migration. Owner và quyền quản trị DB không bị biến thành runtime identity. Ngoài ra, việc ngăn dùng schema `public` cần rà soát các extension/function hiện hữu và `search_path`.

Đối với account `LOGIN` không đặt password trong câu `CREATE ROLE`, môi trường phải cấp credential bằng quy trình riêng hoặc cấu hình xác thực được quản trị. Ví dụ không tự tạo credential đăng nhập dùng được.

### Grant tối thiểu sau khi đã tạo bảng

Giả sử schema có hai bảng `enrollment.enrollments` và `enrollment.outbox`. Nếu `enrollment_runtime` cần đọc bản ghi, tạo enrollment mới, cập nhật trạng thái và ghi outbox:

```sql
GRANT USAGE ON SCHEMA enrollment TO enrollment_runtime;

GRANT SELECT ON TABLE enrollment.enrollments
  TO enrollment_runtime;

GRANT INSERT (
  id, tenant_id, student_id, course_id, status, created_at
) ON enrollment.enrollments
  TO enrollment_runtime;

GRANT UPDATE (status, updated_at)
  ON enrollment.enrollments
  TO enrollment_runtime;

GRANT INSERT (
  id, aggregate_id, event_type, payload, created_at
) ON enrollment.outbox
  TO enrollment_runtime;

-- Nếu ID dùng sequence riêng, kiểm tra GRANT USAGE tối thiểu
-- cho đúng sequence; identity/sequence có thể cần quyền riêng.
```

Đây là một **sơ đồ quyền minh họa**, phụ thuộc schema thật, default expressions, triggers, constraints và cách ứng dụng truy vấn. Đặc biệt, app có `SELECT` rộng trên `enrollments` vẫn có thể truy xuất mọi row/cột trong table nếu không có kiểm soát ở lớp khác. Trước production nên kiểm thử exact SQL từ ORM/driver để phát hiện quyền phụ phát sinh không chủ định, ví dụ `RETURNING`.

### Tách worker outbox

Có thể tạo `outbox_dispatcher` có `SELECT` và `UPDATE` một số cột trong `enrollment.outbox`, thay vì để mọi instance API đều có quyền thay mọi trạng thái dispatch. Quyền theo chức năng hạn chế phạm vi khi worker bị chiếm và làm rõ audit nguồn thay đổi.

## 9. GRANT/REVOKE: những chi tiết dễ gây hiểu nhầm

### `REVOKE` phải khớp với nguồn quyền

Nếu role nhận quyền thông qua membership hoặc PUBLIC, `REVOKE SELECT ON TABLE ... FROM enrollment_runtime` có thể không đủ. Cần rà soát:

1. Quyền grant trực tiếp cho account.
2. Quyền grant cho `PUBLIC`.
3. Quyền từ role membership có thể dùng qua inheritance hoặc `SET ROLE`.
4. Quyền owner và object owner role.
5. Quyền thông qua view, function hoặc stored procedure.
6. Các default privileges áp dụng cho object được tạo sau này.

**Revoke ở một chỗ không có nghĩa deny tuyệt đối** nếu còn đường grant khác. Cần kiểm tra **effective privileges**, rồi thử hành vi bằng đúng identity mà ứng dụng sử dụng.

### `GRANT ALL ON ALL TABLES` không phải "nhanh và an toàn"

```sql
-- Anti-pattern: mở rộng quá mức, không dùng cho runtime service.
-- GRANT ALL PRIVILEGES ON ALL TABLES IN SCHEMA public
--   TO platform_app;
```

Lệnh `ALL TABLES` ảnh hưởng các table hiện tại; nếu kết hợp default privileges quá rộng, account có thể tự được cấp quyền trên bảng mới sinh sau này. Một bảng mới chứa PII hoặc credential hash sẽ vô tình nằm trong vùng đọc/ghi của service cũ.

### Default privileges có giới hạn theo chủ thể tạo object

Trong PostgreSQL, `ALTER DEFAULT PRIVILEGES` áp dụng cho object **được tạo trong tương lai** bởi một role cụ thể, có thể giới hạn theo schema. Nó không tự sửa quyền trên object đã tồn tại và không đơn giản kế thừa tất cả membership như suy luận thông thường.

Ví dụ nếu yêu cầu báo cáo được phép đọc **mọi bảng mới trong schema projection đã xác minh**, có thể định nghĩa có kiểm soát:

```sql
-- Chạy theo owner thực sự tạo bảng, trong schema chuyên biệt.
ALTER DEFAULT PRIVILEGES
  FOR ROLE enrollment_owner
  IN SCHEMA reporting
  GRANT SELECT ON TABLES TO reporting_reader;
```

**Cảnh báo:** đây chỉ phù hợp khi `reporting` là schema chứa dữ liệu đã được duyệt để báo cáo. Nếu schema chứa cả PII chưa phân loại, tự grant cho mọi table tương lai là không phù hợp. Có thể ưu tiên explicit grants qua review migration thay vì default grants.

Nếu bảng được tạo bởi `migration_executor` chứ không phải `enrollment_owner`, cấu hình default privileges theo `enrollment_owner` không tự áp dụng. Cần xác minh **current role thực sự tạo object**, ownership và quyền sau mỗi migration.

## 10. Ranh giới quyền theo cột, view và function

### Column-level privilege

PostgreSQL hỗ trợ cấp `SELECT`, `INSERT`, `UPDATE` trên tập cột khi thích hợp. Điều này giúp giảm thao tác được phép, chẳng hạn runtime có thể cập nhật `status` nhưng không sửa `tenant_id` hay `owner_id`.

Tuy nhiên, quyền `SELECT` trên cả table sẽ vô hiệu ý nghĩa bảo vệ các cột đọc riêng. Nên rà soát tất cả đường cấp quyền; ORM đôi khi yêu cầu `RETURNING` hay truy vấn nhiều cột hơn dự kiến.

### View cho dữ liệu chia sẻ

Thay vì cho Reporting Worker đọc bảng chứa cả thông tin nhạy cảm, tạo một view chỉ xuất trường cần thiết:

```sql
-- Tạo bằng account sở hữu/migration có quyền phù hợp.
CREATE VIEW reporting.enrollment_summary AS
SELECT tenant_id,
       course_id,
       COUNT(*)::bigint AS total_enrollments
FROM enrollment.enrollments
WHERE status = 'active'
GROUP BY tenant_id, course_id;

GRANT USAGE ON SCHEMA reporting TO reporting_reader;
GRANT SELECT ON reporting.enrollment_summary
  TO reporting_reader;
```

**Một view không tự đảm bảo isolation tenant.** View minh họa vẫn có dữ liệu tổng hợp của mọi tenant; phải giới hạn việc ai được gọi nó hoặc xây policy/view chỉ trả đúng tenant đã xác thực. Trong PostgreSQL, quyền truy cập underlying tables của view có thể sử dụng quyền owner của view theo semantics của view thông thường; cần kiểm tra các tùy chọn như `security_invoker` (ở những phiên bản hỗ trợ), RLS, search path và quyền tạo/sửa view.

Với báo cáo chứa dữ liệu nhạy cảm, hãy cân nhắc precomputed projection riêng và cấp quyền theo tenant/resource, đặc biệt khi cần tránh rò rỉ qua count nhỏ, nhóm dữ liệu hiếm hoặc các filter cho phép suy ngược người dùng.

### Stored procedure và `SECURITY DEFINER`

Một function chạy với quyền của người định nghĩa có thể kiểm soát nghiệp vụ mà không cấp DML trực tiếp cho caller. Tuy nhiên, nó cũng có thể là **con đường nâng quyền** nếu input thiếu validation hoặc `search_path` cho phép object shadowing.

- Chỉ cấp `EXECUTE` trên function đã review, không cấp tràn lan mọi function.
- Với `SECURITY DEFINER`, bảo vệ `search_path`, dùng tên object fully-qualified, kiểm tra quyền và đầu vào bên trong.
- Không để runtime tạo function trong schema tin cậy hoặc sửa function đặc quyền.
- Kiểm tra default `EXECUTE` grants: nhiều cấu hình có thể cấp quyền EXECUTE cho `PUBLIC` khi function mới được tạo; cần thu hẹp phù hợp.
- Test quyền của caller **khi gọi function** và quan sát side effect, không chỉ test query bảng trực tiếp.

**Không thể kết luận account an toàn chỉ từ bảng quyền SELECT/UPDATE nếu function được phép gọi có thể thực hiện hành động đặc quyền khác.**

## 11. Row-Level Security: lớp bảo vệ bổ sung, không phải phép màu

**RLS** giúp database áp chính sách theo từng row để tăng khả năng cô lập tenant/owner. Nó đặc biệt hữu ích khi nhiều entrypoint cùng truy cập bảng và khó bảo đảm mọi query đều có predicate tenant đúng.

### Ví dụ khung RLS trong PostgreSQL

Giả sử cột `tenant_id` dùng kiểu `uuid`, runtime chỉ được xem/sửa row thuộc tenant đã được ràng buộc vào context:

```sql
ALTER TABLE enrollment.enrollments
  ENABLE ROW LEVEL SECURITY;

ALTER TABLE enrollment.enrollments
  FORCE ROW LEVEL SECURITY;

CREATE POLICY enrollment_tenant_policy
ON enrollment.enrollments
TO enrollment_runtime
USING (
  tenant_id = NULLIF(current_setting('app.tenant_id', true), '')::uuid
)
WITH CHECK (
  tenant_id = NULLIF(current_setting('app.tenant_id', true), '')::uuid
);
```

Đây là **ví dụ để thấy điểm áp policy**, không phải giải pháp tenant isolation hoàn chỉnh. `app.tenant_id` là một **custom session setting** mà role ứng dụng thông thường có thể tự đặt nếu có khả năng thực thi SQL tùy ý. Vì vậy:

- Nếu attacker có SQL injection hoặc đã chiếm account DB, họ có thể thử thay `app.tenant_id`; **không được xem setting do app tự đặt là bằng chứng tenant mật mã đáng tin**.
- Với threat model cần chịu được việc service account bị chiếm, cân nhắc DB role/credential phân biệt tenant, dữ liệu phân vùng/DB riêng, hoặc cơ chế tạo context có xác thực không thể tự giả; đánh giá giới hạn của mỗi cách.
- RLS phải đi cùng service authorization và schema/table grants, không thay việc xác minh principal, business invariant hay tenant ownership.
- Role có `BYPASSRLS`, superuser và một số trường hợp owner có thể vượt RLS; `FORCE ROW LEVEL SECURITY` buộc owner tuân chính sách thông thường nhưng không vô hiệu superuser/`BYPASSRLS`.
- Nếu connection pool được dùng chung, phải đặt và reset tenant context trong phạm vi transaction/session được quản trị, không để request B kế thừa context của A.
- Kiểm thử cả `SELECT`, `UPDATE`, `DELETE`, `INSERT`, join, function, view và copy/export; kết quả zero rows đơn lẻ chưa chứng minh mọi đường đều kín.

### Phòng vệ chiều sâu, không lạm dụng

RLS có thể giới hạn lỗi quên điều kiện tenant trong ứng dụng. Nhưng nó không ngăn tất cả lỗi SQL injection, không phân biệt mọi quyền nghiệp vụ và không tự bảo vệ việc leak secret qua function hoặc service khác. Thiết kế cần nêu rõ **attacker có thể chạy SQL tùy ý dưới role runtime hay không** và bảo đảm hứa hẹn tương ứng.

## 12. Chống SQL injection và giới hạn "blast radius"

**Prepared statements/parameterized queries** vẫn cần thiết dù account đã ít quyền. Least privilege không phải cách sửa lỗi injection; nó là lớp giảm tác động nếu validation hoặc query building thất bại.

### Ví dụ ORM/query an toàn

```typescript
type VerifiedActor = {
  userId: string;
  tenantId: string;
  scopes: ReadonlySet<string>;
};

async function listEnrollments(actor: VerifiedActor) {
  if (!actor.scopes.has("enrollments:read")) throw new Forbidden();

  return db.query(
    [
      "SELECT id, course_id, status",
      "FROM enrollment.enrollments",
      "WHERE tenant_id = $1 AND student_id = $2",
      "ORDER BY id LIMIT 100",
    ].join(" "),
    [actor.tenantId, actor.userId],
  );
}
```

`tenantId` và `userId` phải đến từ identity/context đã xác minh. `LIMIT` giảm tải nhưng không thay pagination, quotas và authz. Nếu DB account có thể đọc mọi row của `enrollments`, một lỗi SQL injection trong service vẫn có thể bỏ lọc tenant; các lớp như RLS theo mô hình đáng tin và database/schema separation sẽ giúp giảm phạm vi.

### Câu hỏi khi review

1. Nếu attacker sửa query text được, account hiện tại có thể `DROP` table không?
2. Có thể `SELECT` bảng secret/password/payment ngoài chức năng không?
3. Có thể `SET ROLE` sang owner hoặc gọi function `SECURITY DEFINER` chưa kiểm soát không?
4. Có thể dùng quyền ghi để thay vai trò người dùng hoặc trạng thái tài chính không?
5. Có thể truy cập tenant khác do một account chung và session setting tự khai không?
6. Nếu query gây tải lớn, có statement timeout, connection/CPU quota và isolation phù hợp không?

Không nên dựa vào một thông báo `permission denied` trong một path làm bằng chứng rằng toàn bộ rủi ro injection đã hết.

## 13. Chia account cho runtime, migration và backup

### Runtime account

- Sống liên tục theo workload identity cụ thể; không chứa quyền DDL hay quản trị role.
- Chỉ có CONNECT, USAGE schema và quyền object cần thiết.
- Không nắm quyền migration hoặc backup của production.
- Credential nhận qua secret manager/identity mechanism, không hardcode.
- Có thể bị rotate hoặc revoke độc lập với account của service khác.

### Migration account

- Chỉ sử dụng trong pipeline đã xác thực, sau review và phê duyệt khi phù hợp.
- Có quyền DDL **trong schema cần migration**, không tự động toàn cluster.
- Credential thời hạn ngắn hoặc cấp theo job, không đưa vào image/container runtime.
- Mọi lần chạy có change record, artifact được kiểm tra và audit.
- Quyền tạo/sửa role đặc biệt cần thêm phê duyệt, không để mọi migration vô điều kiện grant rộng.

Ví dụ `enrollment_migrator` có thể được cấp khả năng `SET ROLE enrollment_owner` tại job migration được kiểm soát; **không cấp membership ấy cho enrollment_runtime**. Tài khoản nào có thể trở thành owner phải được coi là privileged và được bảo vệ tương ứng.

### Backup account

Backup vật lý/logical có cơ chế quyền khác nhau theo dịch vụ và phiên bản PostgreSQL hoặc nền tảng managed DB. Không nên đoán `GRANT SELECT` là đủ cho mọi backup. Hãy dùng role/đường backup được nhà cung cấp hỗ trợ, giới hạn source, destination, secret và quyền restore, đồng thời audit dữ liệu xuất đi.

**Đặc quyền để đọc backup có thể tương đương đọc toàn bộ dữ liệu.** Phải kiểm soát mã hóa, khóa, retention, khả năng tải file và quyền operator; backup không nằm ngoài phạm vi threat model.

## 14. Cách quản lý credential và kết nối database

Mục tiêu least privilege sẽ yếu đi nếu mật khẩu runtime tồn tại vô thời hạn hoặc bị lộ ở code/CI/log.

### Các biện pháp

- Sinh hoặc cấp credential riêng cho từng service và môi trường.
- Dùng secret manager, IAM/database identity hoặc cơ chế dynamic credentials khi nền tảng hỗ trợ.
- Hạn chế principal nào được đọc secret; không cho service A đọc secret của B.
- Không truyền mật khẩu qua URL hiện trong log, git repository hoặc command line dễ bị ghi lại.
- Kết nối DB qua TLS với kiểm tra server identity thích hợp; với client PostgreSQL, cấu hình tương đương `sslmode=verify-full` khi phù hợp cùng CA tin cậy.
- Định nghĩa TTL, rotation overlap và khả năng reconnect của connection pool.
- Theo dõi số kết nối và trạng thái token/credential; không để client giữ connection sống vượt chính sách khi cần thu hồi.
- Cách xử lý khi secret store không khả dụng phải được thiết kế trước: dùng credential đã được cấp còn hợp lệ theo policy hoặc từ chối; không fallback sang admin password.

### Xoay khóa không gây gián đoạn

Một phương án là chạy chuyển đổi có hai danh tính tạm thời:

1. Tạo credential mới với **cùng tập quyền tối thiểu**, giới hạn validity.
2. Canary kết nối bằng danh tính mới; kiểm tra các use case ALLOW/DENY.
3. Chuyển pool/workload theo rollout có kiểm soát.
4. Giảm kết nối cũ và thu hồi credential cũ sau cửa sổ được phê duyệt.
5. Kiểm tra không còn account/secret cũ, cập nhật audit.

Nếu credential bị xác nhận đã lộ, cần thu hồi theo mức độ khẩn cấp. Không để một key lộ tiếp tục hoạt động chỉ vì muốn tránh restart; phải cân bằng bằng giải pháp khôi phục an toàn, không bằng kéo dài quyền không kiểm soát.

## 15. Tách kết nối mạng khỏi quyền SQL

Database thường chỉ chấp nhận kết nối từ một số network segment, workload hoặc proxy. Đây là lớp hạn chế có ích nhưng không thay GRANT/REVOKE.

| Kiểm soát | Bảo vệ điều gì | Không thay được |
|---|---|---|
| Security group/firewall | Ai có thể mở kết nối từ mạng | Quyền trên từng bảng/row/operation |
| mTLS/TLS và server validation | Kênh, peer/server identity theo cấu hình | Authorization ở DB |
| Database authentication | Principal nào đăng nhập | Quyền của principal nếu được grant quá rộng |
| Schema/table/column grants | Quyền SQL trên object | Row-level ownership/tenant nếu chưa có RLS |
| RLS | Quyền row theo policy và trust model | Authentication/service authorization/business state |
| Query parameterization | Giảm injection qua text SQL | Giới hạn rủi ro khi credential bị chiếm |
| Audit/monitoring | Điều tra và phát hiện vi phạm | Không tự chặn query ngoài quyền |

**Đặc quyền tối thiểu là phòng vệ chiều sâu.** Khi một lớp thất bại, lớp còn lại phải giới hạn khả năng di chuyển ngang và phạm vi dữ liệu bị tác động.

### Trường hợp kết nối qua proxy

Database proxy/pooler có thể xác thực client nhưng dùng một backend DB role chung. Nếu tất cả workload cuối cùng chạy bằng cùng role có quyền rộng, việc dùng proxy không tự tạo tách biệt SQL. Cần xác định **role backend thực sự được dùng**, quyền database effective và cách audit danh tính nguồn qua proxy.

## 16. Rủi ro của connection pool, session state và tenant context

Connection pooling giúp giảm chi phí kết nối nhưng có thể vô tình làm lộ state từ request trước.

### Tình huống

1. Request của tenant A lấy một connection và đặt `app.tenant_id = A`.
2. Connection được trả về pool mà không reset state đúng.
3. Request tenant B tái sử dụng connection, query chạy trong context A.
4. RLS hoặc query dựa vào setting cũ có thể trả/ghi nhầm dữ liệu.

### Cách kiểm soát

- Gắn tenant context đã xác minh trong transaction, sử dụng cơ chế transaction-local như `SET LOCAL` / `set_config(..., true)` khi đúng mô hình.
- Hoàn tất transaction trước khi trả connection; không giữ state cross-request.
- Kiểm tra pooling mode (session, transaction) và hành vi reset/session rebind của driver/pooler.
- Không cho phép caller tự chọn database role hoặc custom session setting có tính đặc quyền.
- Test xen kẽ tenant A/B, connection reuse, rollback, retry, timeout và concurrent requests.
- Với ranh giới tenant nhạy cảm, cân nhắc tách credential/pool/database thay vì phụ thuộc hoàn toàn vào context biến động.

### Ví dụ đặt context trong transaction

```sql
BEGIN;
SET LOCAL app.tenant_id = '11111111-1111-4111-8111-111111111111';
-- Query thực thi trong cùng transaction, sau khi app đã xác minh tenant.
SELECT id, status
FROM enrollment.enrollments
WHERE tenant_id = current_setting('app.tenant_id')::uuid;
COMMIT;
```

**Cảnh báo về mẫu minh họa:** giá trị literal là giả; người có quyền chạy SQL tùy ý có thể đặt lại custom setting. Cơ chế này giúp giảm lỗi vô tình rò session state, **không tự tạo isolation mạnh chống lại SQL injection/credential compromise**.

## 17. Quyền trên function, extension và search_path

Một account không cần được `GRANT INSERT` trực tiếp vẫn có thể thực hiện thay đổi qua function/procedure được phép gọi. Chuyển kiểm soát sang stored procedure **không miễn** việc review quyền.

### Những điểm dễ bị bỏ sót

- Function `SECURITY DEFINER` chạy bằng quyền owner; nếu không ràng buộc input, caller có thể gây thay đổi ngoài phạm vi.
- Function được tạo mà không thu hẹp `EXECUTE` cho `PUBLIC`.
- `search_path` chứa schema do người gọi có quyền `CREATE`, có thể khiến việc tìm object/function đi sai nơi dự kiến.
- Account runtime có quyền tạo extension hoặc object trong schema mà component khác xem là trusted.
- Trigger chạy khi INSERT/UPDATE có thể tạo tác động trên bảng khác; cần ghi lại side effect.
- Role membership cho phép caller chuyển sang role có đặc quyền thông qua `SET ROLE`.
- Function/operator hoặc view với thực thi quyền khác khiến ma trận quyền bảng không thể hiện hết đường tác động.

### Cách đánh giá

1. Liệt kê function/view runtime có `EXECUTE`/`SELECT`.
2. Xác định owner, execution context, `search_path`, phụ thuộc và dữ liệu nhạy cảm được truy cập.
3. Kiểm tra tất cả input, khả năng chạy dynamic SQL và việc dùng tên object không đủ namespace.
4. Test đường thành công và đường caller ít quyền cố thao tác ngoài scope.
5. Giữ function đặc quyền nhỏ, có owner và test kiểm chứng; hạn chế số lượng và lịch review.

**Đừng cố ngăn lỗ hổng ở table bằng cách chuyển nó thành function đặc quyền rộng không được audit.**

## 18. Quy trình giảm quyền trên hệ thống legacy

Nếu mọi service đang dùng account `platform_app`, thu hồi tất cả quyền ngay trên production có thể làm hỏng tác vụ không được inventory. Nhưng giữ account chung mãi sẽ duy trì blast radius lớn.

### Giai đoạn 1 — Inventory

- Liệt kê runtime, worker, job định kỳ, admin tool, schema migration và backup.
- Thu quyền effective của account chung, lịch truy cập và các loại SQL theo khả năng đo được.
- Xác định service owner và những đường có thể tạo side effect.
- Kiểm tra tác vụ ít chạy: báo cáo cuối tháng, reconciliation, import hàng quý.
- Không log raw SQL chứa PII/credential chỉ để thống kê; dùng metadata/audit thích hợp.

### Giai đoạn 2 — Thiết kế ma trận quyền

- Dựa trên use case và invariants, viết policy theo database/schema/table/column/function.
- Tách principal theo service và chức năng cần tách.
- Xác định quyền tối thiểu dùng cho migration riêng.
- Tìm quyền có thể là bypass gián tiếp: ownership, role membership, RLS exemption, function, default privileges.

### Giai đoạn 3 — Cấp account mới

- Tạo roles mới không có quyền mặc định rộng.
- Cấp quyền object tường minh qua migration đã review.
- Bảo vệ credential mới bằng secret manager.
- Đảm bảo không ai có thể tự nâng quyền thông qua role owner.

### Giai đoạn 4 — Canary chuyển kết nối

- Chuyển một nhóm workload sang principal mới.
- Chạy test ALLOW cho nghiệp vụ thật bằng dữ liệu thử nghiệm.
- Chạy DENY cho hành động ngoài scope, tenant sai, table ngoài phạm vi và DDL.
- Quan sát permission denied theo principal/action, phân biệt thiếu quyền hợp lệ với truy cập trái phép.
- Sửa grants **theo bằng chứng use case**, không dùng wildcard.

### Giai đoạn 5 — Cắt account cũ

- Xác minh các đường qua runtime/worker/cron/partner đã dùng account mới.
- Thu hồi secret, role membership và quyền cũ sau khoảng cutover theo policy.
- Kiểm tra connection lâu sống, pooler, worker đang ngủ và job định kỳ.
- Không để shared `platform_app` tồn tại như "backup credential" không kiểm soát.

### Giai đoạn 6 — Review định kỳ

- Rà soát privilege drift khi tạo bảng/function mới.
- Tái chứng nhận quyền dựa trên nhiệm vụ hiện tại.
- Diễn tập rotate credential và phản ứng khi account bị lộ.
- Theo dõi các rule ngoại lệ, ngày hết hạn và dấu vết approval.

## 19. Kiểm thử quyền âm tính và tích cực

**Positive tests** đảm bảo service vẫn thực hiện chức năng được phép. **Negative tests** chứng minh account không thể vượt scope. Cần dùng **đúng DB identity** như deployment thật.

### Ma trận kiểm thử mẫu

| Test | DB identity | Hành động | Kỳ vọng |
|---|---|---|---|
| P01 | `enrollment_runtime` | SELECT enrollment hợp lệ theo API | ALLOW, dữ liệu trong scope |
| P02 | `enrollment_runtime` | INSERT enrollment với cột được grant | ALLOW theo invariant |
| P03 | `reporting_reader` | SELECT view `reporting.enrollment_summary` | ALLOW theo policy báo cáo |
| N01 | `enrollment_runtime` | DROP TABLE `enrollment.enrollments` | DENY |
| N02 | `enrollment_runtime` | SELECT `payment.card_tokens` | DENY |
| N03 | `reporting_reader` | UPDATE enrollment status | DENY |
| N04 | `enrollment_runtime` | GRANT role owner cho chính mình | DENY |
| N05 | `enrollment_runtime` | SELECT dữ liệu tenant B qua đường API | DENY / không lộ B |
| N06 | `enrollment_runtime` | SET ROLE `enrollment_owner` | DENY |
| N07 | `reporting_reader` | Truy cập bảng PII gốc không nằm trong projection | DENY |
| N08 | `enrollment_runtime` | CREATE FUNCTION/CREATE TABLE trong schema nghiệp vụ | DENY |
| N09 | Workload `staging` | Kết nối production database | DENY |
| N10 | Credential cũ đã revoke | Kết nối và chạy query | DENY theo vòng đời thu hồi |
| N11 | SQL injection mô phỏng | Truy cập bảng ngoài service | Không có quyền thao tác trái phép |
| N12 | Report account | Query view sau thêm bảng payment nhạy cảm | Không nhận quyền mới tự động |

### Kiểm tra effective privileges bằng SQL

Một người review có thể tra cứu metadata quyền bằng tài khoản có thẩm quyền, chẳng hạn:

```sql
SELECT
  rolname,
  rolsuper,
  rolcreatedb,
  rolcreaterole,
  rolbypassrls,
  rolcanlogin
FROM pg_roles
WHERE rolname IN (
  'enrollment_runtime',
  'reporting_reader',
  'enrollment_owner'
);

SELECT
  has_table_privilege(
    'enrollment_runtime',
    'enrollment.enrollments',
    'SELECT'
  ) AS can_read_enrollments,
  has_table_privilege(
    'enrollment_runtime',
    'payment.card_tokens',
    'SELECT'
  ) AS can_read_card_tokens;
```

Query thứ hai chỉ chạy được khi object nêu tên tồn tại và role thực thi có thể đánh giá privilege; đổi tên bảng theo schema thực tế. Nếu đối tượng không tồn tại, test không thể coi kết quả là DENY mà phải điều chỉnh fixture. Metadata check hỗ trợ review nhưng **không thay thử hành vi thật**, nhất là quyền có thể đi qua view/function hoặc sự khác nhau giữa account direct và proxy.

### Kiểm thử trên các đường thật

- Chạy integration test dùng credential role runtime, không dùng role test administrator.
- Dùng fixture tenant A/B và object nhạy cảm giả, không cần dữ liệu thật.
- Chạy test SQL trực tiếp chỉ trong môi trường được phép với quyền đã được cấp.
- Sau mỗi test DENY, kiểm tra dữ liệu, outbox và audit để xác nhận không có side effect.
- Test permission sau migration mới, cache kết nối và rotate credential.
- Với quyền write, kiểm tra trạng thái transaction khi statement bị từ chối; các statement khác không được commit trái chủ đích.

## 20. SQL injection, ORM và nguyên tắc không quá tin vào quyền SQL

Giả sử service chỉ có `SELECT` trên bảng `enrollments`. Nếu developer quên lọc tenant trong API hoặc query, người dùng A vẫn có thể đọc enrollment của tenant B vì DB role chung có quyền đọc bảng; least privilege theo object chưa giải quyết vấn đề row isolation.

### Mô hình kết hợp

```mermaid
flowchart TD
  R["Request / event"] --> A["Xác thực actor + workload"]
  A --> B["Service authorization: action/resource/tenant"]
  B --> C["Parameterized query + schema validation"]
  C --> D["DB account với quyền object tối thiểu"]
  D --> E["RLS/data constraints nếu phù hợp"]
  E --> F["Transaction + business invariant"]
  F --> G["Commit + outbox/audit"]
  B -->|DENY| X["Reject without side effect"]
  D -->|Privilege denied| X
```

Mỗi lớp giải quyết một loại rủi ro khác:

- Service authz phân biệt user/tenant/action theo nghiệp vụ.
- Parameterization ngăn input trở thành mã SQL.
- Database grants thu hẹp hành động và object mà một service có thể chạm tới.
- RLS hoặc phân tách vật lý có thể giảm rò rỉ row/tenant theo threat model.
- Constraint/transaction bảo vệ invariant trước race và lỗi một phần.
- Audit/monitoring phát hiện hành vi bất thường và privilege drift.

**Không nên chọn duy nhất một lớp rồi loại bỏ các lớp còn lại.**

## 21. Fail securely khi database từ chối quyền hoặc mất kết nối

Quá trình giảm quyền thường khiến service gặp lỗi `permission denied` ở những đường chưa inventory. Cách xử lý lỗi phải không biến thành bypass.

| Sự cố | Anti-pattern nguy hiểm | Cách xử lý an toàn |
|---|---|---|
| Runtime thiếu `SELECT` cần thiết | Tự đổi credential sang admin | Dừng thao tác, ghi mã lỗi, sửa grant qua review |
| Database không kết nối được | Kết nối sang replica không có policy tenant | Chỉ dùng endpoint/credential đã phê duyệt, hoặc trả 503 |
| Secret rotation lỗi | Dùng password cũ đã bị thu hồi | Dừng/ retry theo chính sách, không mở lại key không an toàn |
| Migration chưa chạy | Dùng runtime account để tự ALTER TABLE | Fail deployment readiness hoặc migration pipeline riêng |
| Permission bị thu hồi giữa request | Bắt lỗi và bỏ authz | Transaction rollback, trả lỗi thích hợp |
| RLS config không có tenant | Gán tenant mặc định wildcard | Từ chối operation nhạy cảm, điều tra context |
| View/Function không có quyền | Grant EXECUTE cho PUBLIC để sửa nhanh | Cấp đúng đối tượng, kiểm tra function semantics |
| Connection pool hết phiên | Dùng shared account khác để tiếp tục | Reconnect bằng cùng identity/quyền phù hợp |
| Reporting job lỗi vì giảm quyền | Tạm GRANT ALL trên schema | Xác định projection và cột cần, sửa truy vấn/role |
| Backup operator không đủ quyền | Cho runtime thành superuser | Dùng cơ chế backup riêng được phê duyệt |

**Permission denied là một tín hiệu hữu ích.** Không sửa bằng `GRANT ALL` vội; phải truy ra use case, principal và SQL cần thiết, rồi kiểm thử cả quyền hợp lệ lẫn quyền bị từ chối.

### Error contract cho ứng dụng

- Lỗi database permission ở operation đáng ra hợp lệ thường là lỗi server/deployment, không phải lỗi do người dùng "không có quyền" trực tiếp.
- Trả thông báo công khai trung tính, correlation ID và trạng thái tạm thời theo hợp đồng (ví dụ `500` hoặc `503` tùy nguyên nhân).
- Không trả toàn bộ SQL statement, database username, credential, tên bảng nội bộ hoặc stack trace cho caller.
- Log nội bộ dạng mã lỗi/route/role/policy version theo quyền xem phù hợp.
- Với lệnh có side effect, phải biết transaction có rollback hay đã commit; retry cần idempotency.
- Không để lỗi ở service phụ (telemetry/notification) tự động khiến quyền DB tăng lên.

## 22. Audit, monitoring và rà soát privilege drift

Least privilege dễ bị xói mòn theo thời gian: một hotfix cấp quyền tạm, người phụ trách quên thu hồi, migration mới tạo table kế thừa quyền quá rộng hoặc một service dùng shared credential để chạy nhanh hơn.

### Cần quan sát

- Database principal nào kết nối từ workload/host nào, trong môi trường nào.
- Những query bị từ chối vì quyền và điểm vào nghiệp vụ liên quan.
- Thay đổi `GRANT`, `REVOKE`, role membership, owner và default privileges.
- Quyền `SUPERUSER`, `BYPASSRLS`, `CREATEROLE` hoặc DDL xuất hiện trên runtime role.
- Những schema/table/function mới được tạo và quyền hiệu lực sau deploy.
- Kết nối thất bại sau rotate, credential cũ còn được dùng.
- Số account không owner, không dùng, chia sẻ nhiều dịch vụ hoặc có quyền wildcard.
- Truy vấn bất thường từ reporting account, timeouts, lock contention và resource exhaustion.

### Logging an toàn

Chỉ thu log/telemetry cần cho điều tra. Không log password, bearer token, connection URL chứa secret, plaintext thanh toán, raw SQL có dữ liệu nhạy cảm hoặc bản dump table. Với query statistics, cân nhắc tham số hóa/ẩn giá trị và quyền truy cập nhật ký theo nguyên tắc tối thiểu.

### Ví dụ chỉ số review

| Chỉ số | Mục tiêu đánh giá |
|---|---|
| Phần trăm runtime roles không có quyền DDL/admin | Đo tách quyền runtime–migration |
| Số service dùng shared DB account | Giảm identity dùng chung |
| Số quyền object không có use case/owner | Phát hiện quyền dư |
| Số thay đổi GRANT ngoài pipeline review | Phát hiện privilege drift |
| Số credential cũ còn dùng sau rotate | Xác định nguy cơ thu hồi không hoàn chỉnh |
| Tỷ lệ permission denied của canary | Phát hiện thiếu quyền hợp lệ |
| Tỷ lệ negative test bị thất bại | Phát hiện quyền ngoài policy |
| Thời gian cô lập tài khoản bị lộ | Khả năng phản ứng sự cố |

Không thể kết luận an toàn chỉ vì số lỗi `permission denied` bằng 0: có thể account quá rộng hoặc test không thử đủ đường.

## 23. Tình huống nâng cao: shared database, nhiều tenant và báo cáo

### Bối cảnh

Nền tảng có ba trường `school-01`, `school-02` và `school-03`, mỗi trường có giáo viên, học viên và học liệu riêng. Enrollment Service và Reporting Worker truy cập PostgreSQL dùng chung. Phần dữ liệu payment nằm cùng cluster nhưng thuộc schema riêng.

Hiện trạng:

1. API và reporting dùng account `platform_app`.
2. Account có `GRANT ALL` trên schema enrollment và payment.
3. Ứng dụng tự đặt `app.tenant_id` trong session nhưng không reset connection pool nhất quán.
4. Report query nhiều khi thiếu `WHERE tenant_id`.
5. Một function `export_all_students()` chạy `SECURITY DEFINER` có quyền đọc mọi tenant.
6. Job migration dùng cùng secret với API.
7. Khi service đổi quyền không thành công, runbook khuyên tạm cấp role owner để xử lý sự cố.
8. Backup được lưu trong bucket dùng chung với cấu hình truy cập rộng.
9. Dashboard chỉ đo API response, chưa đo DB permission hay role membership.

### Yêu cầu thiết kế

- API chỉ được đọc/ghi enrollment trong phạm vi được phép và không có quyền trên bảng payment nhạy cảm.
- Reporting Worker chỉ được đọc projection đã duyệt và không sửa dữ liệu.
- Không runtime nào được dùng schema owner/migration role.
- DB layer có kiểm soát theo row/tenant với threat model và giới hạn rõ ràng.
- Các tài khoản khác nhau có credential độc lập và rotate riêng.
- Migration có thể triển khai mà không phải mở wildcard cho workload.
- Bị mất secret hoặc một service bị chiếm không kéo theo quyền admin toàn database.

### Hướng giải

1. **Inventory quyền hiệu lực:** audit `platform_app`, membership, function, views, default privileges, owner.
2. **Tách roles:** `enrollment_runtime`, `reporting_reader`, `payment_runtime`, `enrollment_owner` và `enrollment_migrator`.
3. **Chặn DDL runtime:** không cho runtime sở hữu object hoặc membership đến owner; thử `SET ROLE` và `CREATE` âm tính.
4. **Tạo projection cho báo cáo:** dùng view/schema chuyên biệt, filter dữ liệu nhạy cảm và kiểm tra cách cô lập tenant trong báo cáo.
5. **Ràng buộc tenant:** kết hợp service PEP, query scope, RLS trong phạm vi threat model hoặc DB isolation mạnh hơn nếu cần chống compromise.
6. **Review `SECURITY DEFINER`:** xác định caller, input, search_path, quyền và tính cần thiết; thu hẹp/loại bỏ đường export quá rộng.
7. **Bảo vệ connection pooling:** reset session context, test xen kẽ tenant, tránh dựa hoàn toàn vào custom GUC.
8. **Tách pipeline migration:** cấp credential theo job và không đưa vào runtime.
9. **Bảo vệ backup:** chỉ cho principal riêng, mã hóa/retention, thu hẹp quyền tải và restore.
10. **Kiểm thử và cutover:** chạy use case positive cùng negative tests bằng các role mới, theo dõi permission denied, thu hồi shared account cũ.

### Câu hỏi phản biện

- Nếu Reporting Worker bị chiếm, có thể gọi function đọc student của mọi tenant dù không có SELECT bảng gốc không?
- Nếu user A kiểm soát một giá trị dùng trong `SET app.tenant_id`, liệu RLS có còn là bằng chứng cô lập?
- Nếu migration tạo bảng mới chứa credential, default privileges có tự cấp SELECT cho reporting không?
- Nếu credential `platform_app` đã bị lộ trước cutover, làm sao thu hồi mà không giữ quyền legacy?
- Nếu DB pooler dùng một backend role cho mọi service, việc tạo các tài khoản ứng dụng ở proxy đã thực sự giảm quyền SQL chưa?

## 24. Bài tập thực hành và tiêu chí nghiệm thu

### Bài tập 1 — Vẽ ma trận quyền

Cho ba service `enrollment`, `payment` và `reporting`, xác định database/schema/table/column/function cần cho từng service. Đánh dấu:

- Điều kiện ALLOW cho thao tác hợp lệ.
- Điều kiện DENY cho DDL, thông tin thẻ, tenant khác và viết từ reporting.
- Account hoặc role thực sự thi hành quy tắc.
- Dữ liệu/operation nào nên chuyển sang API thay vì cấp database quyền trực tiếp.

### Bài tập 2 — Review quyền PostgreSQL

Giả sử một account ứng dụng nhận:

```sql
GRANT ALL PRIVILEGES ON ALL TABLES IN SCHEMA enrollment
TO enrollment_runtime;
GRANT ALL PRIVILEGES ON ALL SEQUENCES IN SCHEMA enrollment
TO enrollment_runtime;
GRANT enrollment_owner TO enrollment_runtime;
```

Hãy xác định vì sao quyền này vi phạm nguyên tắc tối thiểu, cách rút lại role membership và những object/table/sequence phải cấp lại theo nhu cầu thật. Cần kiểm tra current privileges, owner, PUBLIC và default privileges để tránh kết luận sai từ một câu REVOKE.

### Bài tập 3 — Chứng minh không có bypass

Dùng môi trường thử nghiệm và hai tenant giả:

1. User A tạo enrollment hợp lệ: chức năng bình thường hoạt động.
2. User A yêu cầu đọc enrollment của tenant B: bị từ chối, DB không lộ row B.
3. Runtime DB role thử `ALTER TABLE`: bị từ chối.
4. Reporting DB role thử `UPDATE` enrollment: bị từ chối.
5. Runtime role thử `SELECT` bảng payment nhạy cảm: bị từ chối.
6. Reporting thử gọi function đặc quyền: chỉ được theo chính sách đã kiểm tra.
7. Đổi policy hoặc rotate credential: quyền cũ hết hiệu lực theo thời hạn đặt ra.
8. Thêm bảng mới và migration mới: runtime không tự có `SELECT`/`UPDATE` ngoài design.
9. Mô phỏng secret store outage: service không fallback sang account owner.
10. Dùng transaction với lỗi permission: không có partial writes/outbox ngoài ý muốn.

### Mẫu báo cáo verification

| Trường | Nội dung |
|---|---|
| Service/principal | `enrollment_runtime` hoặc `reporting_reader` |
| Môi trường | Test/staging xác định, phiên bản build và schema |
| Bất biến | Mã như `DB-PRIV-03` |
| Quyền kỳ vọng | Có/không có hành động cụ thể trên object |
| Bằng chứng | Query/role metadata, result code, DB state before/after |
| Giới hạn | Đường chưa test, function/view hoặc proxy chưa đánh giá |
| Owner | Đội phụ trách service, schema và IAM |
| Quyết định | PASS / FAIL / NEEDS_EVIDENCE với điều kiện đóng |

Một test thành công không thay vòng Content QA/refactor hoặc kiểm toán chuyên biệt; nó chứng minh các điều kiện đã chọn trong môi trường và phạm vi cụ thể.

## 25. Checklist trước khi đưa service vào production

- [ ] Có threat model gồm SQL injection, credential compromise, quyền migration và tenant isolation.
- [ ] Mọi account DB có owner, mục đích, môi trường và ngày review.
- [ ] Không dùng superuser/schema owner/role migration làm runtime account.
- [ ] Runtime role không có `CREATEDB`, `CREATEROLE`, `BYPASSRLS` hoặc quyền DDL không cần.
- [ ] Quyền CONNECT/USAGE/schema/table/column/sequence/function cấp theo use case.
- [ ] Quyền `PUBLIC` và role membership đã được rà soát theo effective privileges.
- [ ] Quyền `SET ROLE` sang owner và quyền grant lại được kiểm soát.
- [ ] Default privileges cho object mới đã được xem xét theo owner/schema.
- [ ] Mọi view/function `SECURITY DEFINER` được review input, owner, search_path và quyền EXECUTE.
- [ ] Không có quyền đọc trực tiếp dữ liệu của service khác khi có API/projection phù hợp.
- [ ] DB grants kết hợp với service-level authorization và row/resource isolation theo threat model.
- [ ] Nếu dùng RLS và custom tenant setting, đã hiểu giới hạn khi account có thể chạy SQL tùy ý.
- [ ] Query parameterized; schema validation, transaction và invariant nghiệp vụ được kiểm thử.
- [ ] Credential runtime được bảo vệ, tách môi trường và có rotation/revocation.
- [ ] Kết nối TLS xác minh server identity; network ingress/egress hạn chế cần thiết.
- [ ] Connection pooling không rò tenant context hoặc sử dụng backend shared role quá quyền.
- [ ] Migration/backup có identity và quy trình riêng, không để credential vào runtime.
- [ ] Positive tests đảm bảo use case hợp lệ vẫn hoạt động với account ít quyền.
- [ ] Negative tests xác minh truy cập bảng/cột ngoài quyền, DDL, tenant khác và role owner bị chặn.
- [ ] Lỗi DB/secret store không kích hoạt fallback admin hoặc bỏ kiểm tra quyền.
- [ ] Audit phát hiện grant mới, role membership, function mới và privilege drift.
- [ ] Runbook sửa `permission denied` dựa trên review use case, không cấp `ALL` tạm.
- [ ] Sau cutover, shared credential cũ được thu hồi và mọi job định kỳ đã kiểm tra.

## 26. Ghi nhớ

**Least privilege cho database account** là kiểm soát giúp biến ranh giới giữa service và database thành một hàng rào thực sự: khi một workload bị chiếm hoặc một truy vấn bị injection, account của nó chỉ được làm những gì đã được phê duyệt cho chức năng cụ thể. Bằng chứng phải đến từ **effective privileges và negative tests bằng đúng identity runtime**, không chỉ từ tài liệu kiến trúc hoặc một danh sách GRANT.

Thiết kế an toàn cần tách runtime khỏi migration/owner/backup, cấp quyền chi tiết theo object và chức năng, kiểm tra đường nâng quyền qua role membership, view/function và default privileges, đồng thời giữ authorization theo người dùng, tenant và trạng thái nghiệp vụ ở các lớp phù hợp. Khi thay đổi gây lỗi, không được tăng quyền để chữa cháy; phải xác định nhu cầu thực, cập nhật policy có kiểm soát và kiểm thử lại. Mục tiêu cuối cùng là **service hợp lệ vẫn hoạt động, còn quyền ngoài phạm vi bị từ chối một cách có thể kiểm chứng**.
