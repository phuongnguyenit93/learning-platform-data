# Audit truy cập bảng xác thực

Một ứng dụng lưu password verifier trong bảng `auth.password_credentials`. Kỹ sư vận hành phát hiện một tài khoản dịch vụ đã thực hiện hàng chục nghìn câu `SELECT` trên bảng này vào ban đêm. Người quản trị kiểm tra nhật ký đăng nhập của ứng dụng và không thấy dấu hiệu bất thường: không ai đăng nhập sai hàng loạt, không có yêu cầu reset password. Vấn đề là **nhật ký đăng nhập không nhất thiết quan sát được truy cập SQL trực tiếp**, nhất là khi truy cập được thực hiện qua tài khoản quản trị DB, công cụ backup, một service bị chiếm hoặc đường replication.

**Audit truy cập bảng xác thực** là việc ghi nhận, bảo vệ, giám sát và kiểm tra các hành động **đọc, tạo, thay đổi, xóa, xuất hoặc thay quyền truy cập** đối với dữ liệu dùng trong xác thực. Mục tiêu là trả lời được *ai đã truy cập, bằng quyền gì, vào lúc nào, qua đường nào, với mục đích gì, tác động lên phạm vi dữ liệu nào và có phù hợp chính sách không* — mà **không biến audit log thành một bản sao mới của mật khẩu, password hash, reset token hoặc bí mật MFA**.

Bài **“Audit truy cập bảng xác thực”** thuộc chương **Database**, module `SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING`. Module giúp hiểu cách lưu và xác minh mật khẩu an toàn trước dò đoán ngoại tuyến, phân biệt password hashing với mã hóa thông thường; so sánh Argon2id, bcrypt, scrypt, PBKDF2; thực hành salt, work factor, nâng cấp hash và bảo vệ luồng đăng nhập. Bài này nối các nguyên tắc đó với **kiểm toán truy cập verifier, phân quyền DB, quan sát thay đổi credential, phát hiện đọc hàng loạt và bảo vệ chính audit trail** trong hệ thống ứng dụng thực tế.

## 1. Phạm vi audit: dữ liệu nào là “bảng xác thực”?

Không nên chỉ audit một bảng tên `users`. Một ứng dụng có thể tách dữ liệu xác thực ra nhiều nơi:

| Nhóm dữ liệu | Ví dụ trường hoặc bảng | Vì sao nhạy cảm? |
| --- | --- | --- |
| **Password verifier** | `password_verifier` chứa chuỗi PHC Argon2id, bcrypt hash hoặc salt + PBKDF2/scrypt derived key | Bị sao chép có thể phục vụ **dò đoán ngoại tuyến** |
| **Chính sách/phiên bản credential** | `algorithm`, `input_policy`, `credential_version`, `password_changed_at` | Có thể bị sửa để gây hỏng verify, downgrade hoặc ghi đè credential |
| **Trạng thái tài khoản** | `disabled`, `password_change_required`, `security_event_version` | Nếu bị sửa có thể bỏ chặn account hoặc xóa cảnh báo |
| **MFA / authenticator binding** | WebAuthn credential metadata/public key, TOTP seed được bảo vệ | Thay binding có thể tạo đường đăng nhập trái phép; seed TOTP là bí mật |
| **Recovery và reset** | Digest token, token grant, thời hạn, `used_at`, recovery code verifier | Có thể bị dùng lại, tiêu thụ hoặc thay scope ngoài ý muốn |
| **Session / refresh token** | Opaque session ID digest, `auth_epoch`, revocation state | Bỏ chặn phiên cũ có thể duy trì truy cập sau reset |
| **Audit / approval / policy** | Sự kiện ai thay credential, lý do, phê duyệt break-glass | Có thể bị xóa/sửa để che hoạt động |
| **Bản sao gián tiếp** | Backup, snapshot, read replica, CDC stream, Redis verifier cache, data export | Có thể chứa cùng dữ liệu dù không đi qua bảng chính |

**Salt thường không cần giữ bí mật** nhưng khi lưu cùng derived hash trong một verifier, toàn bộ bản ghi vẫn là tài sản nhạy cảm. **Pepper**, nếu dùng, phải nằm ngoài cơ sở dữ liệu theo thiết kế được đánh giá; audit việc truy cập secret manager/HSM là một phần **bổ sung**, không phải lý do đưa pepper vào audit log.

### Tại sao truy cập password hash đáng được giám sát?

Một kẻ tấn công có thể không cần biết password ngay. Nếu lấy được các hash Argon2id, bcrypt, scrypt hoặc PBKDF2 của nhiều tài khoản, họ có thể thử ứng viên ở **máy của mình**; rate limiting của API đăng nhập không còn áp dụng cho hoạt động này. Salt khác nhau và work factor đúng sẽ tăng chi phí đoán, nhưng **không ngăn được hành vi sao chép bản ghi**.

Do đó audit cần hỗ trợ **phát hiện truy cập bất thường và điều tra đường rò rỉ**, song phải đi cùng các lớp ngăn chặn: least privilege, phân vùng mạng, kiểm soát backup/export và quản lý quyền quản trị DB.

## 2. Phân biệt audit ứng dụng, DB audit và audit hạ tầng

Ba loại nhật ký trả lời các câu hỏi khác nhau:

| Lớp | Quan sát được gì? | Không nhìn thấy đầy đủ điều gì? |
| --- | --- | --- |
| **Application authentication audit** | Login thành công/thất bại, password verify, đổi/reset, MFA, actor business, purpose và request ID | SQL trực tiếp của DBA, ETL, backup, dữ liệu sao chép ngoài app |
| **Database-native audit** | Session/DB principal, SQL `SELECT/INSERT/UPDATE/DELETE`, DDL, thay quyền, tùy công cụ | Người dùng cuối thực sự sau một DB pool account; các hàng **được trả về** trong từng query không luôn xác định đầy đủ |
| **Infrastructure/control-plane audit** | Tạo snapshot, export backup, mở network ACL, cấp quyền cloud IAM, truy cập secret, replication/CDC config | Một lần verify password bình thường trong application logic |

**Đừng đánh đồng “đã log user login” với “đã audit bảng password_credentials”.** Có thể không có login nào, nhưng một DBA vẫn dùng `COPY` hoặc một service account có quyền `SELECT` để đọc toàn bộ verifier.

Ngược lại, một DB audit có thể ghi được `SELECT` từ role `auth_app` nhưng **không biết chắc request đó do end user nào khởi tạo** nếu hàng nghìn user cùng đi qua một connection pool. Cần **tương quan nhiều nguồn**; không nâng metadata ứng dụng tự khai thành bằng chứng DB-native tuyệt đối.

## 3. Mô hình đe dọa: ai có thể tiếp cận credential?

| Đối tượng/đường truy cập | Tình huống | Tín hiệu audit cần có |
| --- | --- | --- |
| **Ứng dụng hợp lệ** | Login đọc một credential theo account ID | Service principal, route/purpose, account ref, kết quả truy vấn, trace |
| **Service bị xâm nhập** | Auth worker đọc/export hàng loạt verifier | Volume, rate, truy cập bất thường theo service và tenant |
| **Insider/developer** | Dùng SQL console với quyền rộng để `SELECT *` | Human principal, ticket/phê duyệt, thời gian, query class |
| **DBA/SRE đặc quyền** | Cấp quyền rộng hoặc tắt audit trước khi xuất dữ liệu | Privilege/DDL/config changes, break-glass event |
| **Công cụ backup/restore** | Snapshot credential database rời tài khoản cloud | Control-plane audit, người yêu cầu, nơi lưu, quyền tải |
| **Replication / CDC** | Connector stream bảng credential sang analytics | Subscription/publication changes, sink, số lượng dữ liệu |
| **Ứng dụng nội bộ khác** | Reporting service nhận nhầm quyền đọc verifier | GRANT/ACL drift, truy vấn trái mục đích |
| **Tác nhân đánh cắp token** | Dùng service credential hợp lệ để query | Bất thường về IP, workload identity, thời gian/khối lượng |
| **Kẻ thay dữ liệu** | Sửa verifier, algorithm/cost hoặc `auth_epoch` | UPDATE/DELETE, version, actor, nguyên nhân, số bản ghi |

Một người quản trị DB ở cấp rất cao có thể đồng thời có quyền **đọc dữ liệu và can thiệp logging**. Vì vậy thiết kế chỉ lưu audit trong cùng DB và cho superuser cùng quyền xóa **không cung cấp bằng chứng chống sửa đổi độc lập**. Cần gửi sự kiện ra hệ thống log có quyền quản trị tách biệt, retention và kiểm soát integrity.

## 4. Mục tiêu kiểm toán và câu hỏi điều tra

Để audit hữu ích, cần trả lời được:

1. **Ai:** DB principal, workload identity, con người được xác thực, phiên break-glass, nguồn quyền.
2. **Làm gì:** đọc verifier, thay password hash, thay trạng thái account, tạo/xóa backup, thay GRANT/ROLE, tắt audit.
3. **Trên dữ liệu nào:** hệ thống/tenant/bảng/nhóm trường và **phạm vi ảnh hưởng**, tránh chép nguyên hash vào log.
4. **Khi nào:** thời điểm server/DB ghi nhận, thời gian bắt đầu và kết thúc nếu có, event ID.
5. **Từ đâu:** service/host/region/connection identity, không tin IP client tự khai.
6. **Vì sao:** route nghiệp vụ, purpose code, ticket/approval được xác minh, thay đổi được cho phép hay không.
7. **Kết quả:** thành công, bị từ chối, rollback, số bản ghi ảnh hưởng hoặc ước lượng phạm vi.
8. **Có bất thường:** truy vấn hàng loạt, truy cập ngoài giờ, tăng quyền, nhiều failed attempts, dữ liệu gửi tới sink không được phép.
9. **Có đủ chứng cứ:** audit event đã đến sink tin cậy chưa, có mất message, clock skew hay log tampering không?

**Không phải truy vấn nào cũng xác định chính xác được danh sách row được trả về.** Ví dụ DB-native statement audit có thể ghi `SELECT ... FROM auth.password_credentials WHERE ...` nhưng không tự chứng minh người dùng ứng dụng nào nhận dữ liệu hoặc tất cả row nào thật sự tới client. Đừng tự tuyên bố “row-level SELECT audit” chỉ vì đã bật một plugin ghi SQL statement.

## 5. Các sự kiện tối thiểu nên audit

Một taxonomy có thể phân biệt:

| Event code nội bộ (ví dụ) | Trigger nghiệp vụ hoặc hạ tầng | Mức độ |
| --- | --- | --- |
| `CREDENTIAL_READ` | Application đọc verifier để xác minh password hoặc vận hành được phê duyệt | Bình thường khi đúng scope; theo dõi pattern |
| `CREDENTIAL_BULK_READ` | Query/export trả hoặc cố đọc số lượng verifier lớn | Cảnh báo cao |
| `CREDENTIAL_CREATED` | Tạo password verifier sau register/enrollment | Audit thay đổi |
| `CREDENTIAL_REHASHED` | Lazy rehash sau verify thành công để tăng Argon2id cost | Audit thay đổi storage; **không phải user đổi password** |
| `PASSWORD_CHANGED` | User thay password sau reauthentication hợp lệ | Event bảo mật có tác động session |
| `PASSWORD_RESET` | Reset sau recovery token/proof hợp lệ | Event bảo mật cao |
| `CREDENTIAL_DELETED` | Xóa credential hoặc account theo policy | Cần bằng chứng quyền |
| `ACCOUNT_SECURITY_STATE_CHANGED` | Thay `disabled`, forced-change, epoch | Cảnh báo theo loại trạng thái |
| `AUTHENTICATOR_BOUND/REMOVED` | Thêm/xóa TOTP, passkey, recovery method | Kiểm soát bước xác minh và phiên |
| `DB_PRIVILEGE_CHANGED` | `GRANT`, `REVOKE`, role membership | Cảnh báo cao |
| `DB_AUDIT_CONFIG_CHANGED` | Tắt/sửa cấu hình audit, retention, export | Cảnh báo đặc biệt |
| `BACKUP_EXPORTED` | Snapshot/export/downloading credential-bearing backup | Cảnh báo cao |
| `CDC_CONFIG_CHANGED` | Thay publication/subscription/consumer | Rủi ro sao chép lâu dài |
| `BREAK_GLASS_ACCESS` | Quyền truy cập khẩn cấp có thời hạn | Approval + giám sát riêng |

**Sự kiện mật khẩu nhập sai** là một authentication event hữu ích, nhưng **không tương đương** với truy cập SQL đọc verifier. Một lần login có thể tạo cả `CREDENTIAL_READ` và `PASSWORD_VERIFY_FAILED`; cần tránh log trùng không kiểm soát, và liên kết chúng bằng trace ID thay vì đặt password/hash vào log.

## 6. Kiến trúc thu thập audit nhiều lớp

```mermaid
flowchart TD
    U[Người dùng / Client] --> API[Auth API qua TLS]
    API --> ORCH[Authentication orchestration]
    ORCH --> KDF[Password KDF: Argon2id / legacy]
    ORCH --> DB[(Primary credential DB)]
    ORCH --> APP[App audit: purpose, account ref, outcome]
    DBA[DBA / SQL console / service khác] --> DB
    DB --> DBLOG[DB-native SQL/privilege audit]
    DB --> OUTBOX[Transactional outbox cho credential changes]
    CLOUD[Backup / Snapshot / IAM / CDC] --> INFRA[Control-plane audit]
    APP --> PIPE[Redaction + bounded log pipeline]
    DBLOG --> PIPE
    OUTBOX --> PIPE
    INFRA --> PIPE
    PIPE --> SINK[(Restricted immutable / append-only audit sink)]
    SINK --> DETECT[Detection, alerting, investigation]
```

Đường dữ liệu audit cần tách quyền **ghi sự kiện** và quyền **sửa/xóa lịch sử**. Một ứng dụng bình thường có thể gửi event, nhưng **không được phép xóa event sau khi một sự cố**. Đặt audit sink trong cùng DB với cùng quyền admin có thể giúp debug nhưng không tạo được rào cản chống xóa đáng tin.

**Không tạo đường chuyển dữ liệu mật khẩu vào audit.** Log pipeline phải lọc metadata, giới hạn fields cho phép và từ chối những payload như `password`, `password_verifier`, `otp`, `reset_token`, `pepper`.

## 7. Hạn chế đặc biệt: trigger SQL không audit được SELECT

Trong PostgreSQL, **trigger DML theo hàng** như `AFTER UPDATE` có thể thấy bản ghi `OLD` và `NEW` của dữ liệu được thay, nhưng **không kích hoạt cho câu SELECT thông thường**.

```text
SELECT password_verifier FROM auth.password_credentials WHERE account_id=...;
    -> Row-level INSERT/UPDATE/DELETE trigger: KHÔNG CHẠY

UPDATE auth.password_credentials SET verifier=... WHERE account_id=...;
    -> AFTER UPDATE trigger: CÓ THỂ CHẠY

DELETE FROM auth.password_credentials WHERE account_id=...;
    -> AFTER DELETE trigger: CÓ THỂ CHẠY
```

Vì vậy:

- Để audit **đọc SQL trực tiếp**, dùng tính năng logging/auditing DB được hỗ trợ (ví dụ extension **pgAudit** ở PostgreSQL nếu môi trường cho phép), proxy/DB access gateway, hoặc cơ chế nhà cung cấp cloud được phê duyệt.
- Để biết **user ứng dụng nào đã yêu cầu đọc** trong một luồng hợp lệ, ứng dụng cần audit event ở tầng orchestration với identity/purpose đã được xác thực.
- Để audit **thay đổi dữ liệu**, có thể dùng trigger có payload đã khử nhạy cảm hoặc outbox trong transaction nghiệp vụ.
- Để audit **backup/snapshot/replication**, cần log control-plane và quyền quản trị tương ứng; trigger bảng không nhận được những đường đọc này.

**Không được nói “đã có trigger audit mọi truy cập” nếu trigger chỉ ghi UPDATE/DELETE.** Việc hiểu phạm vi thiếu là quan trọng hơn số lượng log thu thập.

## 8. Identity trong audit: DB role khác người dùng cuối

Một web app thường dùng connection pool với role DB chung:

```text
End user 123 -> HTTPS -> auth-service Pod A -> DB role auth_runtime
End user 456 -> HTTPS -> auth-service Pod B -> DB role auth_runtime
DB audit log: principal auth_runtime cho cả hai.
```

DB-native audit xác định được **DB principal**, connection/session, host/application name tùy cấu hình. Nó **không tự chứng minh** end user là 123 hay 456. Ngược lại, application audit có thể ghi user ID đã resolve và request purpose nhưng nếu app bị chiếm, attacker có thể tạo metadata giả.

**Mô hình chứng cứ đa nguồn:**

| Thuộc tính | Nguồn đáng tin tương ứng | Hạn chế |
| --- | --- | --- |
| `db_principal` | DB server / IAM database authentication | Một role có thể dùng chung |
| `workload_identity` | Service mesh/identity provider/DB connection policy | Identity bị đánh cắp vẫn có thể dùng trái phép |
| `actor_user_id` | Authentication/session layer đã kiểm chứng | Không có khi login trước xác thực |
| `attempted_identifier_ref` | Lookup logic có giới hạn/privacy | Không đồng nghĩa người này sở hữu account |
| `request_id` / `trace_id` | Gateway/service tạo từ nguồn tin cậy | Có thể bị spoof nếu chấp nhận header client tùy ý |
| `purpose` | Server-side endpoint/flow policy | Chỉ là claim nếu không kiểm tra quyền thực |
| `approval_id` | Hệ thống quản lý quyền/ticket phê duyệt | Phải xác minh trạng thái approval, không chỉ nhận chuỗi |
| `db_session_id` / connection metadata | DB audit và connection telemetry | Có pooling, reuse, transaction boundary |

PostgreSQL có thể nhận `application_name` hoặc session parameter để hỗ trợ correlate, nhưng **giá trị do client kết nối khai báo có thể bị thay**. Không xem riêng `application_name='trusted-auth'` là chữ ký mật mã hoặc bằng chứng người dùng cuối.

## 9. Least privilege là biện pháp phòng ngừa trước audit

Audit **phát hiện và hỗ trợ điều tra**, không ngăn hoàn toàn người có quyền lấy dữ liệu. Trước khi bật nhiều log, phải giảm số principal có thể đọc/xuất verifier:

1. **Tách bảng credential khỏi dữ liệu profile**; reporting, search hoặc analytics không cần cột verifier.
2. **Tách role theo chức năng**: role đăng nhập chỉ đọc dữ liệu cần verify; role thay credential có quyền UPDATE được quản lý; account admin/backup dùng quyền riêng.
3. Không cho các ứng dụng dùng DB superuser/owner làm tài khoản runtime.
4. Cấp quyền theo **schema/table/column** và chỉ các chức năng cần thiết; kiểm tra cả function/procedure có `SECURITY DEFINER` và đường xem dữ liệu qua view.
5. Quản lý role membership, temporary elevation và break-glass có TTL/phê duyệt.
6. Giới hạn đường mạng, DB proxy, host và secret rotation; không cho developer mặc định chạy `SELECT *` trên production.
7. Dùng RLS/tenant isolation nếu phù hợp, nhưng hiểu rõ owner/superuser/`BYPASSRLS` và đường application service có thể vượt một số chính sách.
8. Review permission drift sau migration và theo chu kỳ, alert khi có `GRANT`/`ALTER ROLE` ngoài change window.

### PostgreSQL: minh họa quyền tối thiểu

```sql
-- SQL minh họa. DBA cần thiết kế role/schema thực tế và thử trên môi trường LAB.
CREATE SCHEMA IF NOT EXISTS auth;

CREATE TABLE auth.password_credentials (
    account_id BIGINT PRIMARY KEY,
    password_verifier TEXT NOT NULL,
    input_policy TEXT NOT NULL,
    credential_version BIGINT NOT NULL DEFAULT 1,
    password_changed_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- Tránh cho PUBLIC tự đọc schema/table nhạy cảm.
REVOKE ALL ON SCHEMA auth FROM PUBLIC;
REVOKE ALL ON TABLE auth.password_credentials FROM PUBLIC;

-- Các role NOLOGIN dùng làm nhóm quyền trong ví dụ.
CREATE ROLE auth_credential_reader NOLOGIN;
CREATE ROLE auth_credential_writer NOLOGIN;

GRANT USAGE ON SCHEMA auth TO auth_credential_reader;
GRANT USAGE ON SCHEMA auth TO auth_credential_writer;

-- Reader chỉ cần đọc một số cột để xác minh credential.
GRANT SELECT (
    account_id, password_verifier, input_policy, credential_version
) ON auth.password_credentials TO auth_credential_reader;

-- Writer có thể cần đọc version/hash và ghi cột được phép.
GRANT SELECT (
    account_id, password_verifier, input_policy, credential_version
) ON auth.password_credentials TO auth_credential_writer;
GRANT UPDATE (
    password_verifier, input_policy, credential_version,
    password_changed_at
) ON auth.password_credentials TO auth_credential_writer;

-- KHÔNG GRANT role này cho reporting/analytics/helpdesk mặc định.
-- Quyền INSERT/DELETE cho onboarding/cleanup cần vai trò hoặc stored
-- procedure riêng, có kiểm chứng authorization và audit.
```

SQL chỉ minh họa phân quyền; **không đủ cho production**: account đã có quyền thông qua owner/role membership vẫn cần được kiểm tra; schema/table privilege phụ thuộc migration/ownership; không tự giả định `REVOKE ... FROM PUBLIC` thu hồi mọi quyền đã cấp riêng. Thiết kế thật cần inventory GRANT thực tế, quyền backup/replication, view/function, Row Level Security và enforcement application.

**Phân quyền chỉ theo column không bảo đảm độc lập tenant**. Nếu một reader được phép đọc `password_verifier` của mọi account, một app bị chiếm có thể SELECT hàng loạt. Cần thêm kiểm soát query shape, authorization, DB monitoring hoặc thiết kế tách tenant khi threat model yêu cầu.

## 10. PostgreSQL DB-native auditing: dùng đúng công cụ và giới hạn

Với PostgreSQL, **pgAudit** là một lựa chọn phổ biến để ghi session/object audit cho các lớp câu lệnh SQL. Đây là extension tùy môi trường; trên cloud managed database, khả năng cài/bật và các tham số có thể khác nhau. Luôn theo tài liệu phiên bản PostgreSQL/pgAudit thực tế và phê duyệt của DBA/security team.

Ví dụ cấu hình **minh họa**, không tự ý áp production:

```text
# Một số cài đặt pgAudit là cấu hình máy chủ hoặc yêu cầu preload/restart.
# Bật/tắt phải qua change control và kiểm tra quyền.

shared_preload_libraries = 'pgaudit'
pgaudit.log = 'read, write, ddl, role'
pgaudit.log_parameter = off

# Giới hạn log statements/params cần kiểm thử trên đúng phiên bản.
# "read" có thể sinh log rất lớn khi workload truy cập nhiều.
```

**Phân biệt:**

- pgAudit có thể ghi **lệnh/statement và object liên quan** theo cấu hình, giúp phát hiện `SELECT` trực tiếp ngoài ứng dụng.
- Không được hiểu rằng pgAudit tự ghi **danh sách chính xác mọi row được trả về**. Muốn biết record nào đã được ứng dụng đọc, cần audit ứng dụng/đường truy vấn cụ thể; trường hợp DB console cần điều tra câu lệnh và access logs.
- `pgaudit.log_parameter` và cấu hình log bind values phải được đánh giá kỹ; mật khẩu rõ, reset token hoặc password verifier mới có thể xuất hiện trong **SQL parameter của INSERT/UPDATE/login** nếu ghi thiếu kiểm soát.
- Ghi `SELECT *` có thể làm lộ **tên bảng, cấu trúc truy vấn, điều kiện WHERE và đôi khi literal nhạy cảm**. SQL audit log cũng là dữ liệu cần hạn chế quyền.
- Audit không bảo đảm phát hiện mọi đường đọc file vật lý/snapshot/replication. Kết hợp DB logs với hạ tầng và quản lý quyền.

### `log_statement` không thay thế một kế hoạch audit

PostgreSQL có các tùy chọn log SQL statement và truy vấn chậm. Chúng hữu ích cho vận hành nhưng **không nên bật vô điều kiện trên toàn cluster**: có thể log password/reset token được truyền dưới dạng literal/bind, tạo log rất lớn và thêm bề mặt lộ verifier. `pg_stat_statements` giúp thống kê query shape/hiệu năng, **không phải nhật ký truy cập đầy đủ theo từng user và từng bản ghi**.

**Cần làm:** thiết kế coverage theo đối tượng, nguyên tắc redact, retention, khả năng điều tra, phân quyền log sink và kiểm thử thực tế với SQL có secret **trước khi triển khai audit logging**.

## 11. Trigger UPDATE/DELETE: audit thay đổi nhưng tuyệt đối không sao chép hash

Trigger theo hàng hữu ích khi cần bằng chứng một password verifier bị thay, xóa hoặc cập nhật version. Thiết kế phải **ghi metadata thay đổi**, không chép `OLD.password_verifier` hoặc `NEW.password_verifier` vào bảng audit. Một bảng audit chứa cả hash cũ và hash mới có thể thành **kho dữ liệu cho tấn công dò đoán ngoại tuyến**, thậm chí giữ hash đã bị thu hồi lâu hơn bảng chính.

### SQL PostgreSQL minh họa

```sql
-- Mã học tập. Không chạy nguyên khối trên production nếu chưa review
-- role ownership, search_path, trigger privileges và retention.

CREATE SCHEMA IF NOT EXISTS audit;

CREATE TABLE audit.credential_mutations (
    id BIGSERIAL PRIMARY KEY,
    event_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
    table_name TEXT NOT NULL,
    operation TEXT NOT NULL,
    account_id BIGINT NOT NULL,
    db_session_principal TEXT NOT NULL,
    credential_version_before BIGINT,
    credential_version_after BIGINT,
    verifier_changed BOOLEAN NOT NULL,
    input_policy_changed BOOLEAN NOT NULL,
    transaction_id BIGINT NOT NULL
);

-- Hàm được tạo bởi role có quyền giới hạn, chỉ ghi audit schema
-- và không dùng SQL động. schema audit phải có ACL chặt.
CREATE OR REPLACE FUNCTION audit.log_credential_mutation()
RETURNS TRIGGER
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = pg_catalog, audit
AS $function$
BEGIN
    IF TG_OP = 'UPDATE' THEN
        INSERT INTO audit.credential_mutations (
            table_name, operation, account_id, db_session_principal,
            credential_version_before, credential_version_after,
            verifier_changed, input_policy_changed, transaction_id
        ) VALUES (
            TG_TABLE_SCHEMA || '.' || TG_TABLE_NAME,
            TG_OP,
            NEW.account_id,
            session_user,
            OLD.credential_version,
            NEW.credential_version,
            OLD.password_verifier IS DISTINCT FROM NEW.password_verifier,
            OLD.input_policy IS DISTINCT FROM NEW.input_policy,
            txid_current()
        );
        RETURN NEW;
    ELSIF TG_OP = 'DELETE' THEN
        INSERT INTO audit.credential_mutations (
            table_name, operation, account_id, db_session_principal,
            credential_version_before, credential_version_after,
            verifier_changed, input_policy_changed, transaction_id
        ) VALUES (
            TG_TABLE_SCHEMA || '.' || TG_TABLE_NAME,
            TG_OP,
            OLD.account_id,
            session_user,
            OLD.credential_version,
            NULL,
            TRUE,
            FALSE,
            txid_current()
        );
        RETURN OLD;
    END IF;
    RAISE EXCEPTION 'Unsupported operation for credential audit trigger';
END;
$function$;

CREATE TRIGGER audit_credential_update_delete
AFTER UPDATE OR DELETE ON auth.password_credentials
FOR EACH ROW EXECUTE FUNCTION audit.log_credential_mutation();
```

**Đây là ví dụ phạm vi hẹp:**

- Trigger trên **UPDATE/DELETE**, **không** ghi `SELECT` và chưa audit `INSERT`. Khi triển khai, cần bổ sung event tạo credential (ví dụ qua app/outbox hoặc trigger INSERT riêng), DDL, GRANT và quyền backup.
- `SECURITY DEFINER` cho phép function dùng quyền của owner. Đây là tính năng nhạy cảm: phải kiểm soát **owner, execute privilege, search_path, schema audit và mọi dependency**, không cho untrusted role sửa function/schema; không dùng dynamic SQL từ input.
- `session_user` là DB session principal, **không tự cho biết người dùng cuối**. Với connection pool, thường chỉ thấy role ứng dụng.
- `txid_current()` là định danh transaction hỗ trợ correlate, **không thay thế transaction audit log bất biến**.
- **Log trigger nằm trong cùng transaction**. Nếu UPDATE rollback, INSERT vào `audit.credential_mutations` cũng rollback. Cần DB-native statement/transaction logging hoặc một kênh độc lập khi muốn điều tra cả những **nỗ lực ghi thất bại**.
- Trigger không cần lưu `OLD.password_verifier`/`NEW.password_verifier` để biết có thay verifier. Field boolean `verifier_changed` và version trước/sau đủ cho nhiều câu hỏi điều tra.
- **Không log full SQL UPDATE với bind parameters** ở tầng khác nếu có thể chứa plaintext password, verifier mới hoặc reset token. Trigger an toàn không làm cho mọi logger xung quanh tự an toàn.

### Vì sao không lưu “hash cũ để forensic”?

Password hash cũ đã bị thay **không còn cần cho đăng nhập** nhưng vẫn là dữ liệu có thể bị crack; nhiều người dùng tái sử dụng password ở nơi khác. Lưu vô thời hạn mọi phiên bản PHC trong bảng audit làm tăng số verifier có thể bị lấy khi audit DB/backup bị xâm nhập. Nếu có yêu cầu giữ chứng cứ, cần **cơ sở pháp lý/chính sách rõ, mã hóa & phân quyền, retention ngắn phù hợp và review bảo mật**, không coi việc giữ toàn bộ hash cũ là cách audit mặc định.

## 12. Audit SELECT ở tầng ứng dụng: actor, purpose và phạm vi

Một truy vấn đọc verifier để kiểm tra mật khẩu là bình thường trong endpoint login, nhưng app cần có cách liên kết sự kiện với **request mục đích hợp lệ**, nhận biết những đọc bất thường hoặc một luồng support/analytics cố sử dụng lại repository.

Ví dụ Python **mô phỏng API**, các interface `repo`, `audit_sink`, `authorization` là giả định:

```python
from dataclasses import dataclass
from enum import Enum
from typing import Protocol


class CredentialReadPurpose(str, Enum):
    LOGIN_VERIFY = "login_verify"
    PASSWORD_CHANGE_VERIFY = "password_change_verify"
    PASSWORD_REHASH = "password_rehash"
    RECOVERY_FINALIZE = "recovery_finalize"


@dataclass(frozen=True)
class CredentialReadContext:
    tenant_id: str
    target_account_id: str
    workload_identity: str
    request_id: str
    purpose: CredentialReadPurpose
    # Không chứa password candidate, token, OTP hoặc verifier.


@dataclass(frozen=True)
class CredentialAuditEvent:
    event_type: str
    request_id: str
    tenant_id: str
    target_account_id: str
    workload_identity: str
    purpose: str
    outcome: str
    record_version: int | None


class CredentialAuditSink(Protocol):
    def emit(self, event: CredentialAuditEvent) -> None: ...


def read_verifier_for_authorized_purpose(
    context: CredentialReadContext,
    *,
    authorization,
    repo,
    audit_sink: CredentialAuditSink,
):
    # Quyền được kiểm tra tại server từ workload/purpose,
    # KHÔNG chỉ theo trường purpose do HTTP client tự khai.
    if not authorization.allows_credential_read(context):
        audit_sink.emit(CredentialAuditEvent(
            event_type="CREDENTIAL_READ",
            request_id=context.request_id,
            tenant_id=context.tenant_id,
            target_account_id=context.target_account_id,
            workload_identity=context.workload_identity,
            purpose=context.purpose.value,
            outcome="DENIED",
            record_version=None,
        ))
        raise PermissionError("credential read denied")

    try:
        # Repository chỉ lấy credential thuộc tenant/account được phép.
        # Giá trị trả về có verifier nhạy cảm: KHÔNG dump vào log.
        record = repo.read_credential(
            context.tenant_id, context.target_account_id
        )
    except Exception:
        audit_sink.emit(CredentialAuditEvent(
            event_type="CREDENTIAL_READ",
            request_id=context.request_id,
            tenant_id=context.tenant_id,
            target_account_id=context.target_account_id,
            workload_identity=context.workload_identity,
            purpose=context.purpose.value,
            outcome="ERROR",
            record_version=None,
        ))
        raise

    audit_sink.emit(CredentialAuditEvent(
        event_type="CREDENTIAL_READ",
        request_id=context.request_id,
        tenant_id=context.tenant_id,
        target_account_id=context.target_account_id,
        workload_identity=context.workload_identity,
        purpose=context.purpose.value,
        outcome="FOUND" if record is not None else "NOT_FOUND",
        record_version=(
            record.credential_version if record is not None else None
        ),
    ))
    return record
```

**Hạn chế của ví dụ:**

1. Đây là wrapper học tập, **không phải một endpoint đăng nhập hoàn chỉnh**. Authorization, rate limiting, KDF concurrency, MFA và session do tầng khác thực hiện.
2. Audit event **chỉ chứa metadata**, không có password, PHC verifier, salt, reset token, pepper, TOTP seed hoặc các khóa bí mật.
3. Dùng `FOUND/NOT_FOUND` trong **audit nội bộ**; response công khai chưa xác thực không được tiết lộ account tồn tại.
4. `purpose` phải do route/orchestration được phép đặt, **không lấy chuỗi bất kỳ từ client** làm quyền truy cập.
5. `request_id` được tạo/validate từ hệ thống tin cậy, không lấy nguyên giá trị header client rồi dùng làm bằng chứng không thể giả.
6. Nếu `audit_sink.emit()` lỗi, code sẽ có hành vi phụ thuộc implement. Production phải định nghĩa **audit availability policy**: có thể cần fail closed đối với privileged/bulk read; với login thường cần bounded queue, alert và kiểm soát mất log theo yêu cầu. Không tự xem mọi event đã được lưu thành công chỉ vì hàm trả về.
7. Truy vấn DB trực tiếp **không đi qua wrapper**. Chính vì vậy vẫn cần DB-native audit và quản lý quyền.
8. Các mã exception có thể chứa dữ liệu nhạy cảm từ driver. Không đưa `str(exc)` hoặc SQL bind parameters vào log ngoài khi chưa redact.

### Nên audit từng login bằng một sự kiện riêng?

Tùy lưu lượng và yêu cầu pháp lý/vận hành. Một hệ thống quy mô lớn có thể cần aggregate metrics cho password verify bình thường và audit theo sampling/các sự kiện nguy cơ, nhưng **không được dùng sampling để thay phần chứng cứ bắt buộc** cho privileged access, đọc hàng loạt hoặc thay đổi credential. Chính sách nên phân định rõ event nào **bắt buộc, lossless** và event nào có thể aggregate, với kiểm tra mất log rõ ràng.

## 13. Thiết kế schema audit event: lưu vừa đủ để điều tra

Một schema logic có thể dùng:

```json
{
  "schema_version": 1,
  "event_id": "random-opaque-event-id",
  "occurred_at": "2026-11-29T10:00:00Z",
  "received_at": "2026-11-29T10:00:01Z",
  "event_type": "CREDENTIAL_READ",
  "outcome": "AUTHORIZED",
  "actor_type": "SERVICE",
  "workload_identity": "auth-service",
  "db_principal": "auth_runtime",
  "tenant_ref": "opaque-tenant-ref",
  "target_account_ref": "opaque-account-ref",
  "request_id": "trusted-generated-request-id",
  "purpose": "LOGIN_VERIFY",
  "table": "auth.password_credentials",
  "operation": "SELECT",
  "record_count": 1,
  "credential_version": 12,
  "approval_ref": null
}
```

Đây là **ví dụ event metadata tổng hợp**, không phải một event thực hoặc định dạng chuẩn bắt buộc. Trong nhiều hệ thống, `target_account_ref` có thể được biểu diễn bằng identifier giả danh/HMAC với khóa quản lý riêng, giúp nhóm điều tra tương quan nhưng không lộ email/username cho hệ thống log rộng.

### Trường nên có

| Trường | Ý nghĩa | Lưu ý bảo mật |
| --- | --- | --- |
| `event_id` | Định danh event để dedup/idempotency | Sinh opaque, không dùng password/hash làm ID |
| `occurred_at`, `received_at` | Thời gian tại nguồn và lúc nhận | Có thể lệch vì clock/network, không dùng timestamp đơn lẻ thay ordering |
| `actor_type`/`workload_identity` | Phân biệt user, service, DBA, backup job | Phải lấy từ identity tin cậy |
| `db_principal` | Role kết nối DB | Có thể là role pool dùng chung |
| `purpose`, `request_id` | Liên kết đường nghiệp vụ và trace | Chỉ nhận purpose do server quyết định |
| `target_account_ref`/`tenant_ref` | Phạm vi truy cập | Giả danh/phân quyền, không log email nếu không cần |
| `table`/`operation` | Loại truy vấn hoặc thay đổi | Không đưa raw SQL literal chứa secret |
| `record_count` | Ước lượng/giá trị số bản ghi truy cập | Phân biệt estimated và actual, tránh suy đoán quá mức |
| `credential_version` | Kiểm tra CAS/stale read | Không cần toàn bộ verifier |
| `approval_ref` | Ticket/phiên break-glass | Cần xác minh approval status ngoài event |
| `outcome`/`error_code` | Authorized, denied, failed, committed, rolled back | Không log exception body nhạy cảm |

### Những trường không được đưa vào audit payload

**Không lưu**:

- Password rõ ở bất kỳ giai đoạn nào, kể cả sau `NFC` hoặc mã hóa Base64.
- Toàn bộ PHC hash Argon2id, bcrypt hash, PBKDF2/scrypt derived key hoặc backup chứa những dữ liệu này.
- Pepper/HSM key, secret JWT signing key, TOTP secret, WebAuthn private key.
- Raw reset token, recovery code, opaque session/refresh token đang có hiệu lực.
- SQL query string có literal password hoặc bound parameter chứa bí mật.
- Request body, Authorization header, Cookie header, stack trace có payload nhạy cảm.

**Salt không bí mật** nhưng thường không cần xuất sang audit log. Cặp salt+derived hash tạo thành verifier có thể phục vụ brute-force offline, nên **không vì salt công khai mà log cả verifier**.

## 14. Outbox, transaction và khác biệt giữa “attempted” với “committed”

Thay password verifier bằng Argon2id hash mới phải là một hành động transaction có kiểm tra quyền. Nếu audit event nói “password changed” trước khi DB commit, rồi transaction rollback, nhật ký có thể **khẳng định sai một thay đổi chưa xảy ra**.

Một mẫu:

```text
1. Validate grant/proof và password policy.
2. Hash password mới bằng Argon2id/scrypt/bcrypt/PBKDF2 thích hợp,
   tạo salt mới; KHÔNG giữ transaction DB dài qua phép KDF nếu tránh được.
3. BEGIN TRANSACTION:
     - kiểm tra account/credential_version/grant vẫn hợp lệ
     - UPDATE verifier + input_policy + credential_version
     - consume reset grant dùng một lần, thay trạng thái/epoch phù hợp
     - INSERT audit/outbox metadata, không lưu password/hash
   COMMIT
4. Worker gửi event outbox sang audit sink với retry, dedup.
5. Không công bố PASSWORD_CHANGED đã commit nếu transaction thất bại.
```

```mermaid
sequenceDiagram
    participant C as Client/Auth flow
    participant K as Password KDF
    participant DB as Credential DB
    participant O as Outbox publisher
    participant S as Protected audit sink
    C->>K: Hash password mới (không log plaintext)
    K-->>C: Verifier mới, salt/params trong PHC
    C->>DB: BEGIN + CAS verifier/version + consume grant
    C->>DB: INSERT outbox event (metadata only)
    DB-->>C: COMMIT success
    C-->>C: Đánh dấu thao tác đã commit
    O->>DB: Đọc outbox chưa gửi
    O->>S: Publish event_id (idempotent)
    S-->>O: Acknowledged
    O->>DB: Mark published
```

**Outbox cung cấp đường giao sự kiện có thể retry**, nhưng không tự biến audit sink thành bên tham gia transaction DB. Phải xử lý **duplicate** (event ID), **out-of-order** (version), **lag** và **publisher outage**; theo dõi tuổi event chưa publish. Một event đã ghi outbox nhưng chưa tới sink cần được báo là **pending**, không được tuyên bố đã có bản sao chống xóa độc lập.

### Audit cả nỗ lực bị từ chối hoặc rollback như thế nào?

Trigger/outbox cùng transaction sẽ rollback theo thay đổi thất bại. Nếu cần audit “DBA thử sửa verifier nhưng bị deny” hoặc “grant reset sai”, cần **DB-native audit / app security event pipeline riêng** để ghi nỗ lực, không dựa hoàn toàn vào trigger bên trong transaction rollback. Phân biệt:

| Event | Ý nghĩa |
| --- | --- |
| `CREDENTIAL_UPDATE_ATTEMPTED` | Có nỗ lực được quan sát, **chưa chắc commit** |
| `CREDENTIAL_UPDATE_DENIED` | Policy/authorization chặn |
| `CREDENTIAL_UPDATE_FAILED` | Lỗi DB/transaction hoặc dependency |
| `CREDENTIAL_REHASH_COMMITTED` | Verifier storage đã cập nhật thành công bằng CAS |
| `PASSWORD_CHANGE_COMMITTED` | Người dùng thực sự đổi bí mật qua flow đủ quyền |

Không tạo dashboard đếm mọi attempt như password change thành công. Một lazy rehash cùng mật khẩu cũ để nâng memory cost **không phải sự kiện đổi mật khẩu do người dùng**.

## 15. CAS, rehash và audit credential version

Một hệ thống nâng work factor hoặc chuyển từ bcrypt/PBKDF2 sang Argon2id có thể tạo verifier mới sau login đúng. Cần bảo đảm **audit phản ánh đúng** và không để rehash ghi đè password vừa đổi.

```text
T0: DB verifier H0, credential_version=7.
T1: Login đọc H0/v7, verify password -> MATCH.
T2: User reset password bằng recovery hợp lệ -> H2/v8 COMMIT.
T3: Login tính lazy rehash H1 (của password cũ).

SAI:
    UPDATE verifier=H1 WHERE account_id=A;
    -> Ghi đè H2 và khôi phục password cũ.

ĐÚNG:
    UPDATE verifier=H1 WHERE account_id=A
      AND credential_version=7 AND verifier=H0;
    -> 0 dòng, không commit H1.
```

SQL minh họa:

```sql
UPDATE auth.password_credentials
SET password_verifier = :new_phc,
    input_policy = :new_input_policy,
    credential_version = credential_version + 1
WHERE account_id = :account_id
  AND credential_version = :expected_version
  AND password_verifier = :old_phc
RETURNING credential_version;
```

**Trong audit:**

- CAS thành công → `CREDENTIAL_REHASH_COMMITTED`, ghi algorithm family/`cost_policy_id` nếu cần, `credential_version` trước/sau, **không ghi H0/H1**.
- CAS 0 dòng → `CREDENTIAL_REHASH_CONFLICT` (metric/event nội bộ), không khẳng định password đã đổi.
- Password reset H2 thành công → `PASSWORD_RESET_COMMITTED`; có thể tăng `auth_epoch` và thông báo theo policy.
- **Không sửa `password_changed_at` do lazy rehash**, không xóa cờ forced-change, không gửi email “mật khẩu đã đổi” chỉ vì cải tiến cách lưu.

Lưu ý về query logging: SQL có placeholder `:new_phc` an toàn trong tài liệu, nhưng **DB driver có thể ghi bind parameters** nếu cấu hình debug không đúng; khi đó chính chuỗi verifier mới có thể bị đưa vào log. Hãy kiểm thử logging với dữ liệu tổng hợp và tắt/redact parameter logging cho những đường credential nhạy cảm.

## 16. Bảo vệ integrity: audit không thể bị người đang bị audit xóa

Một bảng `audit_log` do cùng DBA sở hữu và có quyền `DELETE` giúp báo cáo nhưng **không đủ** để phát hiện DBA cố xóa dấu vết. Mô hình chống sửa đổi cần tách quyền:

| Lớp bảo vệ | Mục đích | Giới hạn |
| --- | --- | --- |
| **Append-only / WORM storage** | Hạn chế sửa/xóa event trong thời hạn retention | Cấu hình đặc quyền/retention phải được audit riêng |
| **Tách cloud account/project** | Người quản trị DB không tự xóa audit sink | IAM và trust chain vẫn có thể bị chiếm |
| **Ký số/HMAC sự kiện hoặc batch** | Phát hiện nội dung bị thay sau ký | Khóa ký/verification cần được bảo vệ và rotate |
| **Hash-chain batches** | Phát hiện thay đổi chuỗi event nếu có anchor đáng tin | Không tự ngăn xóa toàn bộ tail nếu không có anchor độc lập |
| **Sequence, event ID, count reconciliation** | Phát hiện mất/duplicate/out-of-order | Cần theo dõi gap và nguồn sự thật |
| **Monitoring audit pipeline** | Cảnh báo publisher/sink outage, backlog bất thường | Không tự khôi phục sự kiện chưa được ghi |
| **Separation of duties** | Người quản trị production không tự cho phép xóa log | Cần review định kỳ và đường break-glass |

**Hash chain không làm audit bất biến “bằng phép màu”.** Nếu attacker có cả quyền sửa log và khóa ký, hoặc xóa segment chưa được anchored ở nơi khác, vẫn có thể làm mất chứng cứ. Cần anchor/đối soát độc lập, quyền truy cập chặt và quy trình ứng phó.

### Quyền đọc log cũng cần bảo vệ

Audit event có thể chứa actor, account reference, IP, thời gian hoạt động, ticket và đường thao tác nhạy cảm. Dù không có password hash, log vẫn có **dữ liệu cá nhân và metadata có thể hỗ trợ reconnaissance**. Chỉ SOC/DB security/auditor được phân quyền mới nên xem các trường cần thiết; truy cập **chính log audit** cũng cần audit.

## 17. Phát hiện bất thường: phân tích hành vi thay vì chỉ lưu nhật ký

Ghi log mà không có người hoặc hệ thống xem xét phù hợp chỉ tạo một kho dữ liệu. Một lớp detection nên có các quy tắc theo mức độ rủi ro:

| Tín hiệu | Ví dụ | Bước điều tra |
| --- | --- | --- |
| **Bulk SELECT / export** | Một service đọc số credential tăng mạnh so với baseline | Kiểm tra deployment, export approval, query và scope |
| **Service sai mục đích** | Reporting role đòi đọc password verifier | Kiểm tra ACL drift và nguồn truy cập |
| **Ngoài thời gian thay đổi** | DBA đọc bảng credential ngoài maintenance window | Xác minh break-glass, ticket và xác thực DBA |
| **Nâng quyền rồi đọc** | `GRANT SELECT` theo sau bởi truy vấn bảng credential | Alert chuỗi hành động, review identity |
| **Audit cấu hình bị tắt** | Giảm scope pgAudit/đổi log sink | Cảnh báo khẩn cấp và bảo toàn chứng cứ |
| **Nhiều verifier bị UPDATE** | Hàng loạt credential đổi trong thời gian ngắn | Có migration được phê duyệt hay takeover? |
| **Verifier bị rollback/downgrade** | Argon2id trở thành SHA-256 nhanh hoặc cost thấp không giải thích được | Dừng luồng, điều tra release/insider |
| **Reset/forced-change bị gỡ** | Xóa security event flag trái policy | Kiểm tra grant/proof và credential version |
| **Snapshot/export bất thường** | Backup tải về tài khoản mới, region ngoài chính sách | Cloud IAM/control-plane investigation |
| **CDC sink mới** | Stream bảng auth tới project analytics | Kiểm tra dữ liệu rò rỉ và revoke connector |
| **Audit pipeline mất sự kiện** | Outbox lag tăng, sink ngắt, gap event ID | Cảnh báo hạ tầng, đối soát và khôi phục |

Một truy vấn bulk hợp lệ (backup, migration, incident response) **vẫn cần approval và dấu vết**, không nên loại khỏi audit chỉ vì nó là job của SRE. Đổi lại, không coi một truy vấn lớn là bằng chứng tấn công chắc chắn: cần baseline, lịch bảo trì, ticket và loại dữ liệu thực sự được truy cập.

### Đừng chỉ đếm SQL statements

```text
SELECT password_verifier FROM auth.password_credentials
WHERE account_id = :id;
-- Một truy vấn thường đọc 1 credential.

SELECT password_verifier FROM auth.password_credentials;
-- Một truy vấn có thể trả toàn bộ bảng.
```

Số câu lệnh bằng 1 ở cả hai tình huống, nhưng phạm vi rủi ro khác xa. Cần xem **query shape, row count nếu đo được, bytes exported, role, purpose, nguồn truy cập, thời điểm, tenant và historical baseline**. Một DB audit có thể không biết chính xác rows returned, nên không được tự gán `record_count=1` cho mọi statement chỉ vì một truy vấn thường nhật dùng lookup theo ID.

## 18. Những đường rò rỉ ngoài câu SELECT trực tiếp

Một hệ thống có thể audit tất cả `SELECT` ở primary nhưng vẫn để dữ liệu verifier rời hệ thống qua:

- **Backups và PITR archive:** bản sao chứa toàn bộ password verifier, có thể được tải trực tiếp từ object storage hoặc khôi phục sang staging thiếu bảo mật.
- **Snapshot/clone database:** một người có quyền control-plane có thể tạo bản sao mà không truy vấn bảng trong production.
- **Read replica:** service có thể đọc verifier từ replica với DB role khác; audit chỉ trên primary có thể không thấy câu SELECT đó.
- **Logical replication/CDC:** connector có thể phát mọi UPDATE/INSERT sang stream chứa full PHC.
- **ETL/analytics/materialized view:** pipeline vô tình kéo trường verifier vào data lake hoặc dashboard.
- **Redis/local cache:** cache credential phục vụ login có thể chứa hash đã bị thu hồi, được snapshot hoặc gửi tới node khác.
- **Debug và exception log:** query result object có thể bị serialize toàn bộ.
- **ORM lazy loading / SELECT \*:** code lấy cả bản ghi user, vô tình tải cột `password_verifier` cho nhiều service không cần biết.
- **Support tool/internal API:** endpoint quản trị trả raw user object với trường hash do thiếu serializer allowlist.

Audit đầy đủ cần kết hợp **data inventory, quyền truy cập và lineage**. Một truy vấn `SELECT *` từ một service bình thường cũng có thể làm lộ hash nếu object bị đưa vào log/analytics phía sau; vì vậy nên thiết kế **repository chỉ lấy những cột cần thiết** và serializer chủ động loại credential.

### Backup chứa hash: audit việc tạo, truy cập và khôi phục

Backup thường cần toàn bộ bản ghi để restore, nên không thể chỉ bỏ cột hash mà vẫn giả định khả năng recovery giống nhau. Cần mã hóa, quyền truy cập giới hạn, phân vùng tài khoản, retention theo chính sách và audit:

1. Ai tạo/lên lịch backup và cho phép export?
2. Ai tải hoặc sao chép snapshot sang project/region khác?
3. Có sao chép vào môi trường development hoặc vendor không?
4. Ai khôi phục dữ liệu, DB role nào có quyền đọc verifier sau restore?
5. Bản sao cũ có bị xóa đúng retention không?

**Không lấy production password verifier làm dữ liệu seed cho môi trường phát triển** khi có thể dùng dữ liệu tổng hợp. Nếu cần kiểm thử migration, dùng dataset đã được xử lý theo quy trình bảo mật được phê duyệt, tránh nhân bản PHC vào môi trường quyền rộng.

## 19. Quyền riêng tư, retention và tính hữu ích của log

Audit không phải lý do thu thập mọi thứ mãi mãi. Cần tối thiểu hóa dữ liệu:

| Câu hỏi | Hướng xử lý |
| --- | --- |
| Có cần email rõ không? | Thường dùng opaque account ID/giả danh; chỉ reveal theo quyền điều tra |
| Có cần IP client đầy đủ không? | Đánh giá mục tiêu security, giới hạn truy cập và retention |
| Có cần raw SQL statement không? | Ưu tiên query class/object/event fields; quản lý SQL logging chứa literal |
| Có cần lưu full password verifier không? | **Không** cho audit thông thường |
| Giữ bao lâu? | Theo chính sách/tính chất sự kiện và yêu cầu pháp lý áp dụng, không tự chọn vô hạn |
| Ai được tìm kiếm audit? | SOC/auditor theo need-to-know, có log truy cập |
| Khi điều tra xong có xóa mọi dữ liệu không? | Theo retention, hold và nghĩa vụ liên quan; không xóa tùy tiện chứng cứ đang giữ |
| Dữ liệu audit đa vùng? | Xem xét transfer, residency và access controls |

Thời hạn retention khác nhau theo quốc gia, ngành, loại sự kiện và chính sách tổ chức. **Không tự coi một mốc ngày ví dụ là yêu cầu pháp lý chung**. Phân loại log lỗi login đại trà, privileged SQL access, password reset đã commit và incident evidence để đặt retention/permission phù hợp.

**Redaction phải kiểm thử ở đầu vào log pipeline**, không chỉ dựa vào dashboard ẩn cột: một bản plaintext/password hash đã vào queue, broker hoặc backup thì dù UI không hiện, dữ liệu vẫn tồn tại.

## 20. Password hashing service và audit kết quả xác minh

Password hashing service có thể trả kết quả nội bộ như:

```text
MATCH
MISMATCH
INVALID_VERIFIER
UNSUPPORTED_ALGORITHM
COST_REJECTED
DEPENDENCY_ERROR
NEEDS_REHASH
```

Ứng dụng có thể audit **mã trạng thái** ở mức thích hợp nhưng **không log password candidate hoặc hash**. Cần phân biệt:

| Sự kiện | Có nên được nhìn thấy qua audit? | Lưu ý |
| --- | --- | --- |
| Verify đúng và tiếp tục MFA | Có event password step khi policy cần | **Không** được coi là full login success |
| Verify sai password | Có metric/risk event có giới hạn | Tránh account enumeration trong response |
| Verifier PHC malformed | Cảnh báo kỹ thuật nội bộ | Không fallback sang SHA-256 hoặc bỏ password |
| Argon2id `m` quá cao gây COST_REJECTED | Security/operational alert | Không log full PHC; kiểm tra tampering |
| Lazy rehash thành công | `CREDENTIAL_REHASHED`, version và policy | Không phải thay password |
| Password reset commit | `PASSWORD_RESET_COMMITTED` | Grant/proof một lần, đổi auth epoch theo policy |
| MFA hoàn tất | Event riêng cho authenticator | Không lưu OTP/TOTP seed hoặc WebAuthn challenge bí mật |
| Session cấp và sau đó thu hồi | Session audit/epoch event | Không log full session token |

**Audit không thay thế rate limiting.** Nếu DB verifier bị sao chép, attacker có thể thử password offline không chạm API. Nếu attacker spam login online, cần admission trước Argon2id/scrypt, memory/CPU budget, MFA và chống credential stuffing. Audit hỗ trợ cảnh báo nhưng không phải cơ chế chặn request thời gian thực.

## 21. Audit availability: khi pipeline log bị lỗi thì làm gì?

Một hệ thống bảo mật có thể gặp các lỗi: audit collector hết dung lượng, broker không nhận message, log sink không phản hồi, outbox backlog hoặc DB logging bị tắt sau một lần cấu hình sai. Không có một chiến lược fail mode giống nhau cho mọi đường truy cập.

| Đường nghiệp vụ | Cân nhắc khi audit unavailable |
| --- | --- |
| **Đăng nhập thông thường** | Có thể dùng bounded local buffering/transport retry theo policy, nhưng phải alert loss/gap; không được bỏ password/MFA |
| **Đọc verifier hàng loạt cho migration** | Thường nên **chặn hoặc hoãn** khi không chứng minh được approval và audit bắt buộc |
| **Truy cập DBA break-glass** | Cần kênh phê duyệt, audit độc lập và chế độ ghi nhận khẩn cấp; fail mode theo quy trình đã phê duyệt |
| **Đổi/reset password** | Cần commit credential + outbox metadata nguyên tử; không báo thành công khi DB transaction thất bại |
| **Thu hồi credential nghi bị chiếm** | Không nên giữ verifier bị lộ hoạt động chỉ vì sink log tạm lỗi; ưu tiên hạn chế rủi ro, bảo toàn event theo cơ chế đã thiết kế |
| **Export/backup chứa verifier** | Thường cần yêu cầu audit và approval nghiêm ngặt; không tiếp tục không kiểm soát |

### Mất log không được bị che đi

Một số lựa chọn quản trị:

1. Phân loại event **must-record** (thay quyền, xuất credential, break-glass, thay verifier, thay audit config) và event có thể aggregate/giới hạn theo policy.
2. Có **bounded retry/backpressure**, không tích lũy vô hạn request/secret trong RAM hoặc queue.
3. Ghi trạng thái pipeline `healthy/degraded/unavailable` và cảnh báo độc lập cho security team.
4. Đối soát số sự kiện ở source/outbox với sink, kiểm tra sequence/gap và thời gian publish.
5. Với quyền đặc biệt, yêu cầu **nhận audit acknowledgment** hoặc tạm từ chối nếu policy quy định, thay vì chỉ fire-and-forget.
6. Định nghĩa đường ứng phó khi mất một khoảng log: bảo toàn DB/control-plane evidence, hạn chế tài khoản liên quan và đánh giá quy mô mất chứng cứ.

**Không tạo `audit_event` chứa plaintext password chỉ để “đảm bảo không mất thông tin”.** Quy tắc giảm dữ liệu nhạy cảm vẫn áp dụng trong lúc sự cố.

## 22. Hệ thống phân tán: correlation, clock skew và thứ tự sự kiện

Một thao tác đổi password có thể trải qua gateway, auth service, password KDF worker, DB primary, outbox publisher, Redis invalidation worker và session service. Log ở các thành phần có **đồng hồ khác nhau** và có thể đến sink **không đúng thứ tự phát sinh**.

```mermaid
flowchart LR
    A[Gateway: request_id] --> B[Auth service: actor, purpose]
    B --> C[DB transaction: credential_version]
    C --> D[Outbox: event_id / committed change]
    D --> E[Audit sink / dedup / indexing]
    C --> F[Cache invalidation / session epoch]
    F --> E
    B --> E
    E --> G[Investigation theo event_id, version, request_id]
```

Một số nguyên tắc:

- `occurred_at` giúp quan sát, `received_at` hỗ trợ đo log lag; **không coi timestamp tự nó là thứ tự tuyệt đối** khi clock skew.
- `credential_version` tăng đơn điệu và DB transaction commit có thể chứng minh thứ tự thay đổi trên **một credential**, tốt hơn dựa vào timestamp mili giây.
- `event_id` dùng dedup vì outbox publisher có thể gửi lại event sau timeout; có thể có **at-least-once delivery**, không mặc định exactly-once toàn hệ thống.
- `request_id` liên kết API và DB session theo tracing; có thể thiếu với DBA query trực tiếp hoặc backup job.
- Khi cache invalidation đến trễ, **session/token epoch phải vẫn có cơ chế freshness phù hợp**; log “đã publish invalidate” không chứng minh mọi node đã bỏ cache.
- Khi incident response lấy audit từ nhiều nguồn, cần ghi **mức tin cậy** của từng sự kiện: DB committed, statement attempted, app claim, cloud action.

### Ví dụ: sự kiện đến không đúng thứ tự

```text
Credential version=20: PASSWORD_RESET_COMMITTED
Credential version=21: CREDENTIAL_REHASHED / UPDATE khác

Do mạng:
  sink nhận event v21 trước, rồi event v20 sau.

Investigation:
  KHÔNG kết luận v20 xảy ra sau v21 chỉ từ thứ tự sink insert.
  Dùng DB version + commit evidence và occurred/received timestamps.
```

**Đừng dùng event audit để “undo” password verifier** khi sự kiện đến chậm. Audit là bằng chứng; source of truth cho credential vẫn là DB authority và transaction, không phải message cuối cùng tới dashboard.

## 23. Runbook khi phát hiện đọc bảng xác thực bất thường

Khi phát hiện một DB principal đọc/verifier hàng loạt, cần vừa ngăn tiếp diễn vừa giữ chứng cứ.

### Giai đoạn 1 — Xác nhận và giới hạn truy cập

1. Xác định **DB principal, workload identity, thời điểm, nơi kết nối và phạm vi SQL** từ nguồn log đáng tin.
2. Kiểm tra **role membership/GRANT**, sự kiện elevation, ticket approval, thay đổi deployment và đường backup/CDC liên quan.
3. Nếu nghi đang bị khai thác, áp dụng quy trình **containment**: thu hồi/rotate service credential, hạn chế network/role, dừng export/connector theo chính sách incident response.
4. **Không xóa log, bảng audit hoặc crash dump** trước khi giữ chứng cứ cần thiết. Không đưa verifier vào ticket điều tra mở rộng.
5. Đối chiếu với IAM/control-plane logs để kiểm tra snapshot hoặc direct object-store access mà DB SELECT audit không thấy.

### Giai đoạn 2 — Đánh giá phạm vi và nguy cơ offline cracking

1. Phân biệt attacker **chỉ thấy tên cột/SQL statement** hay thực sự **có bản sao password verifier**.
2. Xác định thuật toán và cost theo metadata aggregate: Argon2id `m,t,p`, scrypt `N,r,p`, bcrypt cost, PBKDF2 PRF/iterations — **không cần công bố từng PHC trong incident channel**.
3. Ước lượng nhóm tài khoản ảnh hưởng và thời điểm hash được đọc, gồm tài khoản đặc quyền.
4. Xem xét liệu mật khẩu yếu hoặc đã lộ trong blocklist có khả năng bị đoán; đánh giá bảo vệ MFA và recovery.
5. Quyết định reset/step-up/revocation và thông báo dựa trên đánh giá rủi ro, nghĩa vụ áp dụng và bằng chứng, không chỉ từ việc salt lộ.

**Một bản sao DB verifier là nguy cơ dò đoán ngoại tuyến:** kẻ tấn công không cần thử API trực tiếp. Rate limiting và CAPTCHA không làm bản sao đó biến mất; việc sử dụng KDF tốt, salt riêng, work factor hợp lý, MFA và password khác sau compromise mới là những lớp liên quan.

### Giai đoạn 3 — Phục hồi và cải tiến

1. Vá đường truy cập không hợp lệ, giảm quyền role, sửa query/export, rotate secret service hoặc pepper theo quy trình riêng nếu bị ảnh hưởng.
2. Kiểm chứng backup/replica/CDC/cache không còn đường sao chép verifier vượt phạm vi.
3. Giám sát truy cập bất thường sau containment; đối soát audit pipeline để không có gap không giải thích được.
4. Nếu yêu cầu đổi mật khẩu, dùng quy trình **reset đủ bằng chứng**, không gửi plaintext password mới qua email và không tự tắt MFA.
5. Phân biệt **storage rehash** với **đổi password thực**; rehash cùng password bị lộ không chấm dứt compromise.
6. Cập nhật review quyền, retention, alert thresholds, test concurrency và runbook, sau đó kiểm tra lại bằng tình huống mô phỏng.

## 24. Kiểm thử kỹ thuật: coverage, integrity và privacy

Các test nên dùng dữ liệu tổng hợp, môi trường có pgAudit/feature thực sự bật nếu kiểm tra DB-native auditing. **Không chạy thử bằng cách xuất password verifier của production**.

### Bộ kiểm thử gồm 40 tình huống

```text
01. Login hợp lệ đọc credential -> app audit đúng account/purpose.
02. Login sai password -> không ghi plaintext candidate, có mã lỗi.
03. Account không tồn tại -> API không lộ thông tin qua message/status.
04. Reader role SELECT đúng bảng/cột được cấp -> DB audit quan sát.
05. Reporting role SELECT password_verifier -> permission DENIED.
06. Helpdesk role không được SELECT hash -> bị từ chối.
07. Direct DBA SELECT không qua API -> DB-native audit ghi nhận.
08. Trigger UPDATE không ghi SELECT -> coverage test xác nhận.
09. UPDATE verifier -> trigger ghi metadata, KHÔNG ghi PHC cũ/mới.
10. DELETE credential -> audit metadata trước/sau theo chính sách.
11. INSERT credential -> app/outbox hoặc trigger INSERT riêng có event.
12. DML transaction ROLLBACK -> trigger audit cùng transaction rollback.
13. UPDATE bị từ chối -> DB/app attempt audit độc lập vẫn ghi được.
14. SQL bind chứa verifier mới -> DB logging không ghi full parameter.
15. SQL literal chứa password -> scanner/redaction hoặc coding policy chặn.
16. Grant SELECT cho role mới -> DB role audit + alert.
17. Revoke/grant role membership -> audit thay quyền và phê duyệt.
18. DBA tắt/cắt scope audit -> alert cấu hình từ nguồn độc lập.
19. App có nhiều end user dùng chung DB role -> correlation đúng giới hạn.
20. Spoof application_name/request_id -> không xem là identity authority.
21. Bulk SELECT một statement -> cảnh báo theo scope/query pattern.
22. Backup snapshot mới -> cloud control-plane event được liên kết.
23. Restore production backup vào staging -> approval/ACL/audit có hiệu lực.
24. Read replica SELECT trực tiếp -> phạm vi DB audit bao phủ replica.
25. CDC connector mới chứa credential -> alert và kiểm soát sink.
26. Redis verifier cache bị snapshot -> protection/retention được review.
27. Auth outbox commit -> event phát tới sink với event_id.
28. Outbox publisher gửi duplicate -> sink dedup/idempotent.
29. Event v12 đến sau v13 -> điều tra không đảo thứ tự credential change.
30. Outbox backlog/loss -> alert và đối soát số sự kiện.
31. Trigger log PHC bằng bug -> kiểm thử privacy thất bại, không deploy.
32. Lazy rehash thành công -> event REHASH, không phải CHANGE.
33. Rehash CAS 0 rows -> không báo thay password thành công.
34. Change/reset concurrent -> CAS không ghi đè verifier mới.
35. MFA bind/remove -> audit riêng, không log TOTP secret.
36. Pepper/HSM audit -> chỉ metadata access, không log key.
37. Audit sink unavailable -> policy fail mode và alert đúng.
38. DB superuser sửa audit table -> sink độc lập/đối soát có khả năng phát hiện.
39. Audit retention expiry -> xóa theo policy, không phá legal hold.
40. Incident drill -> xác định actor/scope/nguồn và phản ứng không lộ hash.
```

### Unit test minh họa: audit payload không chứa bí mật

```python
from dataclasses import asdict


FORBIDDEN_KEYS = {
    "password",
    "plaintext_password",
    "password_verifier",
    "phc",
    "derived_key",
    "reset_token",
    "recovery_code",
    "otp",
    "totp_secret",
    "pepper",
    "authorization_header",
}


def test_credential_read_event_is_metadata_only():
    event = CredentialAuditEvent(
        event_type="CREDENTIAL_READ",
        request_id="synthetic-request-id",
        tenant_id="test-tenant",
        target_account_id="test-account",
        workload_identity="auth-service-test",
        purpose="login_verify",
        outcome="FOUND",
        record_version=7,
    )
    payload = asdict(event)
    assert FORBIDDEN_KEYS.isdisjoint(payload.keys())
    assert "test-account" in payload.values()


def test_audit_does_not_include_verifier_bytes():
    fake_verifier = "$argon2id$v=19$m=65536,t=3,p=1$FAKE$FAKE"
    event_text = str(asdict(CredentialAuditEvent(
        event_type="CREDENTIAL_REHASHED",
        request_id="synthetic-request-id-2",
        tenant_id="test-tenant",
        target_account_id="test-account",
        workload_identity="auth-service-test",
        purpose="password_rehash",
        outcome="COMMITTED",
        record_version=8,
    )))
    assert fake_verifier not in event_text
```

**Giới hạn test trên:** assert theo tên field **không chứng minh mọi hệ thống log an toàn**. Một logger có thể ghi cả request body, SQL bind values hoặc exception ngoài cấu trúc event. Cần integration test thực tế với HTTP tracing, DB server logs, message broker, crash/error reporting và sink/backup. Test nên kiểm tra rằng *ngay cả khi request thất bại*, không xuất hiện plaintext hoặc toàn bộ verifier.

## 25. Tình huống thực tế

### Tình huống A — Chỉ có log đăng nhập, không có DB SELECT audit

Ứng dụng ghi mọi login thành công và thất bại nhưng developer có quyền `SELECT` trực tiếp trên `auth.password_credentials` qua SQL console.

**Phân tích:** application audit không nhìn thấy SQL ngoài ứng dụng. Cần giảm quyền trực tiếp, dùng DB-native audit và control-plane logs; người có quyền được cấp tạm phải có approval.

### Tình huống B — Trigger chép `OLD.password_verifier` vào audit

Mỗi lần user đổi password, trigger lưu lại toàn bộ verifier cũ và mới. Audit DB giữ dữ liệu 5 năm, nhiều nhóm có quyền xem.

**Phân tích:** đã tạo kho password hashes lịch sử có giá trị cho dò đoán offline. Thay bằng metadata `verifier_changed`, `credential_version` và loại sự kiện; xử lý bản sao hash đã tồn tại theo quy trình dọn dữ liệu nhạy cảm và retention.

### Tình huống C — pgAudit có log SQL nhưng không biết user cuối

DB log cho biết role `auth_runtime` đọc credential lúc 10:00, nhưng không thể xác định user 123 hay 456 đã khởi tạo request.

**Phân tích:** pool account là DB principal chung. Cần application audit có identity/purpose và trace correlation; không tự coi `application_name` hoặc parameter do client đặt là bằng chứng người dùng cuối.

### Tình huống D — Bật toàn bộ SQL parameter logging để audit

Tổ chức bật log mọi bind parameter, vô tình ghi password reset token và full Argon2id PHC vào log collector.

**Phân tích:** audit pipeline trở thành đường rò rỉ. Áp parameter redaction/logging scope theo đúng driver/DB version, cấm password literal trong SQL và kiểm thử log thực tế với dữ liệu giả trước rollout.

### Tình huống E — Một câu SELECT xuất hàng triệu verifier

Một tài khoản reporting vốn chỉ dùng để tổng hợp KPI đột nhiên chạy một `SELECT password_verifier FROM auth.password_credentials` không giới hạn.

**Phân tích:** số statement là 1 nhưng phạm vi rủi ro rất lớn. Cần least privilege, phát hiện bulk read dựa trên shape/scope và audit query trực tiếp; không đủ nếu chỉ đếm số lần login.

### Tình huống F — DBA tắt audit trước khi truy cập

DBA có quyền tắt extension/logging và xóa bảng audit trong cùng hệ thống.

**Phân tích:** hệ thống thiếu separation of duties. Cần audit cấu hình/quyền ở control-plane và sink không thuộc cùng quyền quản trị, bảo vệ integrity/retention, theo dõi gap và kiểm soát break-glass.

### Tình huống G — Backup rời cloud account nhưng DB SELECT log trống

Một snapshot DB được tạo và tải ra ngoài. Không có câu SELECT credential nào trong audit primary.

**Phân tích:** snapshot là đường sao chép ngoài statement SQL, không phải pgAudit bị lỗi. Cần cloud control-plane, object storage access và backup/restore audit; kiểm tra nơi dữ liệu clone được khôi phục.

### Tình huống H — Rehash tạo cảnh báo đổi password hàng loạt

Sau khi tăng Argon2id memory cost, hàng trăm nghìn user có lazy rehash. Dashboard thấy event `PASSWORD_CHANGED` và gửi hàng loạt email cảnh báo.

**Phân tích:** nhầm storage upgrade với password change. Event đúng phải là `CREDENTIAL_REHASHED`, metadata phiên bản/algorithm, không tự đổi `password_changed_at` hay xóa cờ compromise.

### Tình huống I — App audit nói “password đã đổi”, transaction rollback

Ứng dụng ghi event thành công trước khi CAS update credential. DB báo conflict; password cũ vẫn còn, nhưng audit hiển thị đã đổi.

**Phân tích:** cần phân biệt attempted và committed; commit thành công rồi publish từ outbox, không tự coi pre-commit log là bằng chứng DB state.

### Tình huống J — Nhập sai password bị ghi như đọc dữ liệu nhạy cảm thành công

Trong login, ứng dụng đọc verifier, chạy Argon2id và nhận mismatch. Audit ghi `PASSWORD_LOGIN_SUCCESS` chỉ vì câu SELECT có row.

**Phân tích:** đọc được một verifier ≠ xác minh password thành công ≠ hoàn tất MFA. Event taxonomy phải tách `CREDENTIAL_READ`, `PASSWORD_VERIFY_MATCH/MISMATCH` và `AUTH_SESSION_ISSUED`.

### Tình huống K — Audit sink lỗi nên mở quyền admin tạm

Khi log sink không phản hồi, một tool nội bộ tự bỏ bước approval và audit để DBA “không bị gián đoạn”.

**Phân tích:** chính sách fail-open làm mất kiểm soát đúng lúc khó điều tra. Với truy cập đặc quyền, nên có kênh khẩn cấp được phê duyệt, audit độc lập và hạn mức; không mặc định bỏ cơ chế kiểm chứng quyền.

### Tình huống L — Sự kiện đến sai thứ tự giữa các region

Event `PASSWORD_RESET_COMMITTED` (v8) tới audit sink sau event `CREDENTIAL_REHASHED` (v9) vì network lag. Dashboard kết luận reset xảy ra sau rehash.

**Phân tích:** thứ tự nhận event không phải thứ tự commit. Dùng credential version, DB evidence và trường `occurred_at/received_at` để điều tra; không dùng event chậm để ghi đè state hiện tại.

### Tình huống M — Nhân viên hỗ trợ được đọc password verifier

Một chức năng hỗ trợ “kiểm tra password” trả về cả PHC hash cho helpdesk. Nhân viên không hề cần dữ liệu đó để xác minh account.

**Phân tích:** vi phạm nguyên tắc least privilege. Thay bằng workflow recovery/identity proofing không để support xem verifier, loại bỏ trường nhạy cảm khỏi API và kiểm tra các client/log đã lưu.

## 26. Các sai lầm phổ biến và cách khắc phục

| Sai lầm | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Chỉ audit login của ứng dụng | Bỏ qua SQL console, backup, CDC | DB-native và control-plane audit |
| Dùng row trigger để tuyên bố audit SELECT | Không ghi truy cập đọc | pgAudit/DB audit phù hợp và app read audit |
| Ghi full PHC/hash vào bảng audit | Thêm kho verifier dễ bị đánh cắp | Chỉ ghi metadata/version/outcome |
| Bật log mọi SQL parameter | Có thể lộ password, verifier, reset token | Bảo vệ/redact parameter logging |
| Dùng DB role admin chung cho mọi service | Không có least privilege, khó quy trách nhiệm | Tách workload identity/role và quyền |
| Tin client-provided `actor_id`/`purpose` | Có thể giả mạo audit attribution | Identity/purpose phải được server xác minh |
| Dựa vào `application_name` như identity mạnh | Session parameter có thể bị tự đặt | Tương quan workload IAM/DB logs |
| Không audit backup/snapshot | Bỏ qua đường sao chép toàn bộ DB | Control-plane/object storage access audit |
| Chỉ đếm số SELECT | Một truy vấn bulk bị đánh giá thấp | Query shape/bytes/rows/baseline |
| Giữ hash cũ mãi để forensic | Gia tăng dữ liệu crack offline | Dùng metadata và retention tối thiểu |
| Cùng DB admin quản lý log và dữ liệu | Có thể xóa lịch sử | Sink tách quyền, retention/integrity |
| Trigger log rollback như đã commit | Sai hiện trạng nếu không phân biệt | Event attempted vs committed |
| Outbox thành công nhưng chưa publish đã báo log immutable | Tưởng có chứng cứ ngoài DB | Monitor backlog/ack và sink |
| Event duplicate/out-of-order gây double action | Sai thống kê hoặc phục hồi sai | Event ID/dedup/versioning |
| Rehash được ghi là password change | Sai audit, thông báo và policy | Event `CREDENTIAL_REHASHED` riêng |
| Mật khẩu rõ lộ chỉ tăng work factor | Password vẫn bị biết | Thay password thật, MFA và session review |
| Tắt audit vì hiệu năng | Mất detection và forensic | Tuning scope, storage/volume planning |
| Audit pipeline lỗi thì bỏ auth kiểm tra | Fail-open nghiêm trọng | Degraded mode có kiểm soát, không bypass |
| Không kiểm thử quyền restore | Clone production có thể bị đọc | ACL và audit cả bản sao |
| Không kiểm tra truy cập vào audit log | Dữ liệu cá nhân bị khai thác | Phân quyền/retention/audit người xem |

## 27. Bảng kiểm trước production

| Câu hỏi | Tiêu chí đạt |
| --- | --- |
| Đã inventory bảng, cột và bản sao credential chưa? | Có DB/replica/backup/CDC/cache/secret scope |
| Có phân biệt password verifier với plaintext password không? | Không log plaintext và không coi PHC vô hại |
| Có tách app audit và DB-native SELECT audit không? | Không dựa vào trigger cho SELECT |
| Có kiểm soát DB roles và quyền SQL trực tiếp không? | Least privilege, no runtime superuser |
| Có quản lý truy cập DBA/break-glass không? | Approval, TTL, audit độc lập |
| Có phân quyền theo tenant/role/cột khi phù hợp không? | Không để reporting đọc verifier |
| Có audit GRANT/REVOKE/DDL/config audit không? | Thay quyền/tắt audit gây alert |
| Có audit backup/snapshot/download/restore không? | Control-plane access có dấu vết |
| Có audit replication/CDC sink không? | Không copy PHC sang nơi không được phép |
| Có tránh log PHC/hash/pepper/token trong SQL/app/tracing không? | Test end-to-end redaction đạt |
| Có log actor/purpose/outcome đáng tin không? | Context từ authentication/workload identity |
| Có phân biệt FOUND với password MATCH và MFA success không? | Event taxonomy rõ ràng |
| Có phân biệt attempted, denied, rolled back, committed không? | Dashboard không báo sai DB state |
| Có outbox metadata trong transaction thay credential không? | CAS + event nhất quán |
| Có dedup, ordering và monitor outbox lag không? | Không coi message delay là log đã mất |
| Có dùng CAS/version cho lazy rehash không? | Không ghi đè reset/change mới |
| Có sink audit với quyền tách biệt không? | DBA không tự xóa toàn bộ chứng cứ |
| Có retention/WORM/integrity theo threat model không? | Chống sửa đổi và tuân thủ policy |
| Có privacy/access control cho audit viewer không? | Pseudonymization, need-to-know |
| Có cảnh báo bulk read/privilege change/audit disable không? | Runbook và responder rõ |
| Có tài liệu fail mode khi sink/DB lỗi không? | Không fail-open hoặc bỏ MFA |
| Có kiểm thử đường clone/backup/replica không? | Coverage ngoài primary query log |
| Có diễn tập sự cố lộ verifier không? | Phân biệt offline cracking với online abuse |
| Có test concurrency, rollback và log gap không? | Phân biệt attempted với committed |

## 28. Ghi nhớ

- **Audit truy cập bảng xác thực không chỉ là log đăng nhập.** Cần kết hợp application audit, DB-native audit và control-plane audit để quan sát cả SQL trực tiếp, thay đổi verifier, quyền truy cập, backup và CDC.
- **Password verifier là dữ liệu nhạy cảm**: Argon2id, bcrypt, scrypt, PBKDF2 với salt/work factor đúng làm tăng chi phí dò đoán nhưng không ngăn sao chép hash. **Không lưu full hash trong audit log**.
- **Trigger DML không audit SELECT.** Trigger UPDATE/DELETE chỉ nên ghi metadata/version, còn đọc trực tiếp cần DB-native auditing và tương quan với context ứng dụng; công cụ statement audit không tự biết danh sách row được trả về.
- **Tối thiểu quyền trước, audit sau.** Tách DB role, workload identity, quyền DBA/backup và tenant; kiểm soát cả reporting, view, replica, export và secret manager.
- **Audit event phải chính xác về ngữ nghĩa**: credential read ≠ password MATCH ≠ MFA hoàn tất ≠ cấp session; lazy rehash ≠ user đổi password; attempted ≠ committed.
- **Bảo vệ chứng cứ khỏi người có quyền trên nguồn dữ liệu** bằng sink có quyền tách biệt, retention/integrity, outbox reconciliation và alert khi logging thay đổi; không phóng đại bảo đảm của hash chain hoặc pub/sub.
- **Outbox trong transaction hỗ trợ bằng chứng thay đổi đã commit**, nhưng sự kiện thất bại/được từ chối cần nguồn độc lập; pipeline bất đồng bộ có thể trễ hoặc duplicate.
- **Khi nghi lộ verifier**, điều tra phạm vi, algorithm/cost, backup/CDC, quyền và audit gap; đánh giá password reset, MFA/session thu hồi theo bằng chứng. Rehash password đã lộ không làm nó bí mật trở lại.

### Tài liệu tham khảo

- [OWASP — Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): thiết kế security events, dữ liệu không nên log, đồng bộ thời gian, bảo vệ integrity, monitoring.
- [OWASP — Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html): salt, pepper, Argon2id/scrypt/bcrypt/PBKDF2, work factor và rủi ro verifier bị lộ.
- [OWASP — Database Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Database_Security_Cheat_Sheet.html): phân quyền DB, kết nối, bảo vệ database credentials và kiểm soát truy cập.
- [OWASP — Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html): password verification, MFA, account enumeration, reauthentication và bảo vệ login.
- [OWASP — Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html): bảo vệ pepper/keys và vòng đời bí mật.
- [NIST SP 800-63B — Authentication and Authenticator Management](https://pages.nist.gov/800-63-4/sp800-63b.html): password verifier, authentication lifecycle và quản lý authenticator.
- [PostgreSQL — CREATE TRIGGER](https://www.postgresql.org/docs/current/sql-createtrigger.html): trigger DML và phạm vi sự kiện trong PostgreSQL.
- [PostgreSQL — PL/pgSQL Trigger Functions](https://www.postgresql.org/docs/current/plpgsql-trigger.html): `NEW`, `OLD`, `TG_OP` và ngữ nghĩa trigger.
- [PostgreSQL — Database Roles](https://www.postgresql.org/docs/current/user-manag.html): role, quyền và quản lý principal.
- [PostgreSQL — GRANT](https://www.postgresql.org/docs/current/sql-grant.html): quyền truy cập schema/table/column và role.
- [PostgreSQL — Function Security](https://www.postgresql.org/docs/current/sql-createfunction.html): `SECURITY DEFINER` và lưu ý bảo vệ function.
- [pgAudit — PostgreSQL Audit Extension](https://github.com/pgaudit/pgaudit): session/object auditing, các nhóm statement và cấu hình.
- [PostgreSQL — Transaction Isolation](https://www.postgresql.org/docs/current/transaction-iso.html): transaction, snapshot, isolation và lưu ý concurrency.
- [RFC 9106 — Argon2 Memory-Hard Function](https://www.rfc-editor.org/rfc/rfc9106): Argon2id và tham số chi phí bộ nhớ/thời gian.
- [RFC 7914 — scrypt](https://www.rfc-editor.org/rfc/rfc7914): memory-hard scrypt, salt và tham số `N,r,p`.
