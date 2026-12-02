# Database access control: kiểm soát truy cập dữ liệu mật khẩu trong cơ sở dữ liệu

## 1. Vì sao password đã được hash vẫn cần phân quyền database?

Một hệ thống xác thực tốt không lưu mật khẩu dưới dạng plaintext hay mã hóa thuận nghịch để “giải mã lại”. Thay vào đó, nó lưu **password verifier** được tạo bằng password KDF như **Argon2id, bcrypt, scrypt hoặc PBKDF2** với salt riêng và work factor phù hợp. Tuy nhiên, **password hash không phải dữ liệu công khai**.

Nếu kẻ tấn công sao chép được verifier, họ có thể thử đoán mật khẩu **ngoại tuyến** trên hạ tầng của mình. Khi đó giới hạn đăng nhập, CAPTCHA, khóa phiên hay MFA của ứng dụng không trực tiếp giới hạn số ứng viên họ thử trên bản sao hash. Password KDF tăng chi phí cho mỗi lần đoán, nhưng **phân quyền database** giúp ngăn hoặc thu hẹp khả năng bị sao chép ngay từ đầu.

Ví dụ: dịch vụ hiển thị hồ sơ người dùng cần đọc tên hiển thị và ảnh đại diện, **không cần quyền `SELECT` cột `password_verifier`**. Một ứng dụng phân tích doanh thu cũng không cần truy cập bảng chứa reset-token digest, salt hoặc lịch sử credential. Nếu mọi service đều dùng cùng một tài khoản database có quyền `SELECT *`, việc một service không liên quan bị xâm nhập có thể dẫn tới lộ toàn bộ password verifier.

**Database access control** là tập hợp biện pháp định nghĩa **ai**, **thông qua thành phần nào**, **có thể đọc/sửa/xóa dữ liệu credential nào**, ở **môi trường nào**, và **cách kiểm chứng, giám sát, thu hồi quyền** đó. Trong module **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING**, kiểm soát này bổ trợ cho lưu hash bằng salt/cost, nâng cấp KDF và bảo vệ luồng đăng nhập.

> **Nguyên tắc cốt lõi:** Hãy coi bảng chứa password verifier là **dữ liệu xác thực nhạy cảm**. Chỉ dịch vụ xác thực được phê duyệt mới cần đọc verifier; chỉ những luồng đăng ký, đổi, đặt lại hoặc nâng cấp hash có quyền mới được sửa. Không dùng password hashing như lý do để cấp quyền database rộng rãi.

## 2. Phân biệt những loại dữ liệu nằm cạnh nhau

Một ứng dụng thường có nhiều loại thông tin gắn với tài khoản nhưng **không nên có cùng quyền truy cập**.

| Loại dữ liệu | Ví dụ | Mức độ nhạy cảm / mục tiêu truy cập |
| --- | --- | --- |
| **Thông tin hồ sơ** | Tên hiển thị, ngôn ngữ, avatar | Chỉ đọc/sửa theo quyền người dùng; thường không cần chạm bảng credential |
| **Định danh đăng nhập** | Email/username, account ID | Có rủi ro lộ danh sách tài khoản, cần quản lý và bảo vệ riêng |
| **Password verifier** | Chuỗi PHC Argon2id, bcrypt modular crypt, PBKDF2 metadata | Có thể bị dò đoán offline nếu lộ; chỉ cho phép luồng xác thực |
| **Salt và work factor** | Salt, Argon2id `m/t/p`, bcrypt cost, PBKDF2 iterations | Không phải secret riêng lẻ, nhưng thường đi cùng verifier nhạy cảm |
| **Trạng thái credential** | `credential_version`, disabled, required_reset | Quyết định quyền đăng nhập và thu hồi phiên, cần toàn vẹn cao |
| **Reset token digest / challenge** | Digest ngẫu nhiên của token, TTL, purpose, used_at | Bảo vệ cả quyền đọc và sửa, không để bị cấp hoặc sử dụng lại |
| **Phiên và refresh token** | Token digest, session ID, revocation state | Quyền truy cập trực tiếp nếu bị lộ hoặc sửa sai |
| **Pepper / khóa HMAC / khóa ký** | Bí mật ứng dụng hoặc KMS/HSM key | **Không lưu cùng bảng password hash**; dùng secret manager/HSM và quyền riêng |
| **Audit và log** | Event đổi mật khẩu, trạng thái xác minh, request ID | Tránh ghi plaintext, token, full hash hoặc request body |

### Vì sao salt không bí mật nhưng bảng credential vẫn cần được bảo vệ?

Salt **được phép lưu công khai cùng password verifier về mặt thiết kế mật mã**. Nhưng bảng chứa cả salt và derived hash là tập dữ liệu cho phép tấn công offline. Phân quyền chặt trên bảng không phải để “giấu salt cho an toàn”; nó nhằm **giảm khả năng lộ verifier**, ngăn giả mạo/ghi đè credential và hạn chế xâm phạm account.

**Không nhầm password verifier với mật khẩu plaintext.** Dù hash là dữ liệu nhạy cảm và cần bảo vệ, tổ chức không thể “giải mã hash” để khôi phục mật khẩu. Luồng quên mật khẩu phải **đặt lại bí mật** bằng cơ chế có thẩm quyền.

## 3. Mô hình đe dọa và ranh giới tin cậy

Các tình huống chính:

| Đe dọa | Đường truy cập có thể bị lạm dụng | Kiểm soát cần có |
| --- | --- | --- |
| **SQL injection ở service không liên quan** | Service profile có tài khoản DB được cấp quyền quá rộng | Tài khoản DB riêng, least privilege, truy vấn parameterized |
| **Rò credential kết nối database** | Password DB trong log, repo, env dump | Secret manager, scope, rotation, TLS và giới hạn network |
| **Ứng dụng xác thực bị xâm nhập** | Auth service hợp pháp có thể đọc nhiều verifier | Cô lập tiến trình, rate limit, giảm quyền, theo dõi truy xuất bất thường |
| **Insider hoặc vận hành viên có quyền cao** | Admin/superuser, SQL console, BI export | Phê duyệt, just-in-time access, audit, break-glass có kiểm soát |
| **Bản sao backup/snapshot bị lộ** | Object storage, volume snapshot, restore environment | IAM, mã hóa, retention, kiểm soát restore và kiểm kê bản sao |
| **Read replica / CDC / ETL** | Replication stream và data pipeline mang theo verifier | Tách phạm vi, filter dữ liệu, quyền theo mục đích |
| **Credential bị sửa trái phép** | Thay password verifier, auth version, reset token | Kiểm soát `UPDATE/INSERT/DELETE`, CAS, audit và toàn vẹn |
| **Lộ pepper cùng DB** | Pepper nằm trong DB/config cùng quyền đọc | Giữ pepper ngoài DB, quản lý khóa độc lập |
| **Thử hash vượt cost** | Record chứa tham số KDF bị sửa/hỏng | Allowlist format/cost trước verify, giới hạn RAM/CPU |

Không giả định rằng “nội bộ VPC” là đáng tin tuyệt đối. Một workload hoặc tài khoản máy bị xâm phạm có thể được dùng để kết nối tới database nếu **network và database role** không phân biệt quyền.

### Ba lớp kiểm soát không thay thế nhau

1. **Network/IAM:** ai được kết nối tới endpoint database, từ workload/môi trường nào?
2. **Database authorization:** sau khi kết nối, role có `SELECT/INSERT/UPDATE/DELETE/EXECUTE` trên đối tượng nào?
3. **Application authorization:** người dùng cuối có được phép thực hiện thao tác account tương ứng không?

Một dịch vụ có thể được phép kết nối nhưng **không** được đọc verifier; một tài khoản end-user có thể được phép thay password của mình nhưng **không** có login database riêng hoặc được quyền viết trực tiếp bảng credential.

## 4. Kiến trúc phân quyền trong hệ thống nhiều dịch vụ

~~~mermaid
flowchart LR
    U["Người dùng"] --> G["HTTPS Gateway"]
    G --> A["Identity / Authentication Service"]
    G --> P["Profile Service"]
    G --> B["Analytics Service"]
    A -->|"Role identity_runtime"| C["DB: credential tables"]
    P -->|"Role profile_runtime"| D["DB: profile tables"]
    B -->|"Dataset tổng hợp đã lọc"| E["Reporting store"]
    A --> S["Session / Token Service"]
    A --> K["KMS / Secret Manager nếu dùng pepper"]
    X["Migration pipeline được kiểm soát"] -->|"Role đặc quyền tạm thời"| C
    C -. "Không export full verifier" .-> E
~~~

Điều đáng chú ý:

- **Identity service** được phép đọc verifier để xác minh và cập nhật khi tạo/đổi/reset/rehash. Quyền đó vẫn phải được giới hạn theo bảng/cột và hoạt động cần thiết.
- **Profile service** chỉ cần dữ liệu hồ sơ; API profile không nhận password verifier, kể cả trong response nội bộ.
- **Analytics service** nhận dữ liệu đã được lọc hoặc tổng hợp, không đọc bảng credential nguyên bản.
- **Migration role** có quyền thay schema/chuyển dữ liệu mạnh hơn runtime, nhưng **không được dùng làm credential kết nối thường ngày**.
- **KMS/secret manager** có quyền riêng so với DB; không để một DB-only compromise tự động làm lộ pepper.

Mỗi service dùng **một danh tính workload/database riêng** giúp giới hạn blast radius, dễ audit và xoay quyền. Nếu mọi service dùng chung tài khoản `postgres` hoặc database owner, phân tách service ở tầng mã nguồn gần như không có ý nghĩa khi kết nối DB bị lạm dụng.

## 5. Nguyên tắc quyền tối thiểu (*least privilege*)

**Least privilege** là cấp đúng **quyền cần thiết** cho một tác vụ, trong đúng **phạm vi**, **môi trường** và **thời hạn**.

| Chủ thể | Quyền có thể cần | Quyền không nên có theo mặc định |
| --- | --- | --- |
| **Auth runtime** | Đọc verifier/trạng thái; tạo hoặc cập nhật credential theo luồng đã bảo vệ | `DROP TABLE`, cấp quyền, đọc mọi bảng kinh doanh, superuser |
| **Registration/credential writer** nếu tách riêng | `INSERT` credential với scheme/cost đã phê duyệt | `DELETE` dữ liệu tài khoản khác, sửa schema |
| **Profile runtime** | `SELECT/UPDATE` cột profile có giới hạn | Đọc verifier, reset token, refresh token |
| **Notification worker** | Nhận account ID và event đã loại bỏ bí mật | Đọc plaintext password hoặc full hash |
| **Analytics/reporting** | Đọc view/dataset đã bỏ trường credential | Truy vấn trực tiếp bảng credential |
| **Schema migration** | DDL có kiểm soát, thay schema và quyền khi được phê duyệt | Được dùng làm runtime credential lâu dài |
| **DBA/SRE** | Vận hành theo nhiệm vụ và quyền tạm thời | Tài khoản superuser dùng cho mọi thao tác thường ngày |
| **Backup/restore job** | Quyền sao lưu/khôi phục theo thiết kế của DB/nhà cung cấp | Dùng dữ liệu backup để phân tích tùy tiện |
| **Support** | Tra trạng thái khôi phục đã được ủy quyền | Xem password verifier, token, pepper hoặc password |

**Không phải mọi endpoint của auth service đều cần cùng quyền.** Ở hệ thống có yêu cầu phân tách nghiêm ngặt, có thể tách read-only verifier service và credential writer service hoặc sử dụng stored procedure/function với phạm vi hẹp được thẩm định. Tuy nhiên tránh thiết kế quá phức tạp khiến nhiều bản sao password plaintext phải đi qua thêm service.

### Quyền theo đối tượng khác với quyền nghiệp vụ

Quyền `UPDATE(password_verifier)` ở DB cho biết service **có khả năng sửa cột**, không chứng minh mọi yêu cầu sửa **được người dùng cuối ủy quyền**. Backend vẫn phải xác thực/step-up, kiểm tra token reset dùng một lần, trạng thái account và điều kiện CAS.

## 6. Tách vai trò owner, runtime và migration

Một mẫu PostgreSQL phổ biến là tách:

- **Object owner**: sở hữu schema/tables, có quyền DDL; thường là role `NOLOGIN` dùng qua cơ chế nâng quyền có kiểm soát.
- **Runtime role**: có quyền đọc/ghi rất cụ thể, không sở hữu bảng và không là superuser.
- **Migration role**: chỉ được cấp quyền đủ cho lần thay đổi schema/permission đã phê duyệt.
- **Operational role**: phục vụ giám sát, backup hoặc điều tra, không mặc định được đọc toàn bộ credential.

**Ví dụ phân vai (pseudocode PostgreSQL):**

~~~sql
-- Chạy bằng tài khoản provisioning có thẩm quyền,
-- không thực thi từ application runtime.
CREATE ROLE identity_owner NOLOGIN;
CREATE ROLE identity_runtime NOLOGIN;
CREATE ROLE profile_runtime NOLOGIN;

-- Các LOGIN roles/workload identities được provision riêng,
-- không nhúng password DB trong source hoặc câu SQL ở tài liệu.
-- Admin gán quyền member phù hợp qua IaC/secret manager.
~~~

Một `NOLOGIN` role là **nhóm quyền**, không thể tự kết nối DB. Account thật kết nối có thể là role login **thuộc đúng nhóm quyền** hoặc danh tính dùng IAM authentication tùy DB provider. Người triển khai phải kiểm tra **role inheritance, membership và SET ROLE** của DB đang dùng, không suy rằng tên role là đủ.

**Không để role runtime sở hữu bảng.** Ở PostgreSQL, chủ sở hữu có quyền đặc biệt trên đối tượng; mô hình quyền cột không ngăn được các hành vi mà owner hoặc superuser vốn được phép thực hiện.

## 7. Ví dụ PostgreSQL: cấp quyền theo schema, bảng và cột

Giả sử có một schema `identity` với bảng `identity.credentials` chứa:

| Cột minh họa | Mục đích |
| --- | --- |
| `user_id` | Khóa liên kết tài khoản |
| `password_verifier` | Chuỗi verifier Argon2id/bcrypt/scrypt/PBKDF2 |
| `unicode_rule` | Quy tắc chuẩn hóa/encoding khi tạo verifier |
| `verifier_revision` | CAS khi rehash |
| `auth_version` | Thế hệ credential dùng cho session revocation |
| `credential_state` | ACTIVE, DISABLED, RESET_REQUIRED... |
| `updated_at` | Audit metadata |

Ví dụ **minh họa cú pháp** cấp quyền:

~~~sql
-- Chạy với owner/administrator được ủy quyền.
-- Kiểm tra các grant hiện có và inheritance trước khi áp dụng.

REVOKE ALL ON SCHEMA identity FROM PUBLIC;
REVOKE ALL ON TABLE identity.credentials FROM PUBLIC;

GRANT USAGE ON SCHEMA identity TO identity_runtime;

GRANT SELECT (
    user_id,
    password_verifier,
    unicode_rule,
    verifier_revision,
    auth_version,
    credential_state
) ON TABLE identity.credentials TO identity_runtime;

GRANT INSERT (
    user_id,
    password_verifier,
    unicode_rule,
    verifier_revision,
    auth_version,
    credential_state
) ON TABLE identity.credentials TO identity_runtime;

GRANT UPDATE (
    password_verifier,
    unicode_rule,
    verifier_revision,
    auth_version,
    credential_state,
    updated_at
) ON TABLE identity.credentials TO identity_runtime;

-- Không cấp SELECT/INSERT/UPDATE/DELETE cho profile_runtime
-- trên identity.credentials. Kiểm tra quyền kế thừa từ role khác.
~~~

Đây là **skeleton quyền**, không phải migration production sẵn chạy: chưa mô tả cấu trúc thực, default values, account ownership, quyền trên sequence, `RETURNING`, row filters hoặc transaction APIs. Quyền cột chỉ phát huy hiệu lực nếu role **không đồng thời có quyền bảng rộng hơn** qua grant, inheritance hoặc ownership.

### Tại sao cần `USAGE ON SCHEMA`?

Trong PostgreSQL, quyền trên schema và quyền trên table là **hai lớp khác nhau**. Có `SELECT` trên một bảng chưa chắc có thể tham chiếu đến bảng nếu role không có `USAGE` trên schema chứa nó.

### Có nên cấp `DELETE`?

Không mặc định. Nhiều luồng chỉ cần cập nhật trạng thái `DISABLED` hoặc thực hiện quy trình xóa có kiểm soát. Khi cần thực hiện xóa theo yêu cầu dữ liệu hoặc retention, có thể dùng **một job/role chuyên dụng**, kèm xác minh account, kiểm tra tham chiếu, audit và quy trình hoàn tác theo khả năng.

### Có nên cấp `SELECT *`?

Không. Truy vấn nên chọn **chính các cột cần thiết**, vì schema có thể được mở rộng sau này với reset token, pepper version, thông tin phục hồi hoặc credential khác. Một grant `SELECT ON TABLE` chung có thể khiến cột mới được đọc mặc định bởi service không cần nó.

## 8. Role PostgreSQL và quyền kế thừa: những bẫy vận hành

Một ứng dụng có thể nhận quyền từ **nhiều role**, không chỉ role được khai báo trong code. Ví dụ một login role thuộc nhóm `identity_runtime` lẫn một nhóm `read_all_data` thì việc grant cột hẹp cho `identity_runtime` **không vô hiệu** quyền đọc rộng hơn của role còn lại.

Những điều cần kiểm tra:

1. **Membership và inheritance** của login role thực tế đang kết nối.
2. Quyền trực tiếp **và quyền qua nhóm** trên schema, bảng, view, sequence và function.
3. **PUBLIC grants** và default privileges áp dụng khi tạo bảng mới.
4. Quyền **owner/superuser** hoặc các quyền đặc biệt bỏ qua kiểm soát.
5. Quyền `CREATE` trên schema, khả năng tạo function/view hoặc thay đường tìm kiếm `search_path`.
6. Các **SECURITY DEFINER functions** có thể chạy bằng quyền owner nếu dùng thiếu kiểm soát.
7. Khả năng `SET ROLE` sang role đặc quyền.
8. Quyền `CONNECT` trên database và chính sách nguồn kết nối.

**REVOKE** một grant không có nghĩa role mất quyền nếu nó vẫn có đường khác qua membership, object ownership hay function được cấp `EXECUTE`.

### Quyền mặc định đối với object mới

Khi migration tạo bảng, view hoặc function mới, phải rà soát **default privileges** và quyền kế thừa. Đừng kiểm tra chỉ bảng hiện tại rồi cho rằng các bảng credential mới tạo trong tương lai sẽ tự có phân quyền giống bảng cũ. Thiết kế infrastructure-as-code và migration pipeline nên có test quyền sau mỗi thay đổi schema.

## 9. Kiểm chứng quyền bằng vai trò thực, không chỉ đọc migration

Một bài test hữu ích phải kết nối dưới **chính login role/identity workload** mà service sử dụng.

Ví dụ PostgreSQL:

~~~sql
-- Chạy trong môi trường test có role/schema được provision.
-- has_column_privilege kiểm tra đặc quyền cho một cột.
SELECT
    has_column_privilege(
        'identity_runtime',
        'identity.credentials',
        'password_verifier',
        'SELECT'
    ) AS identity_can_read_verifier,
    has_column_privilege(
        'profile_runtime',
        'identity.credentials',
        'password_verifier',
        'SELECT'
    ) AS profile_can_read_verifier;

-- Kết quả mong đợi cho mô hình ví dụ:
-- identity_can_read_verifier = true
-- profile_can_read_verifier  = false
~~~

Trong thực tế, kiểm tra **login role thật**, không chỉ nhóm quyền `NOLOGIN`, và thử thao tác CRUD bị từ chối:

- Profile role chạy `SELECT password_verifier ...` → phải bị từ chối.
- Auth runtime chạy `DROP TABLE identity.credentials` → phải bị từ chối.
- Auth runtime truy vấn cột chưa được cấp → phải bị từ chối nếu không có grant rộng khác.
- Migration account không được dùng làm kết nối auth thường ngày.
- Kết nối từ môi trường dev/staging không được truy cập credential production.

Test cả **view và function**: một service bị chặn đọc bảng trực tiếp vẫn có thể nhìn dữ liệu nếu được cấp quyền tới view/function vô tình lộ verifier.

## 10. Column-level privileges không thay kiểm soát theo hàng

Cấp quyền `SELECT(password_verifier)` giới hạn **cột**, nhưng không mặc định giới hạn **những hàng** mà role có thể đọc. Nếu identity runtime được phép đọc toàn bộ bảng credential, một lỗ hổng trong chính dịch vụ đó vẫn có thể cho phép attacker trích xuất nhiều verifier.

Một số giải pháp tùy kiến trúc:

- Truy vấn theo account ID/định danh cần thiết thay vì tải cả bảng.
- Tách dữ liệu credential khỏi các bảng có nhiều consumer.
- Hạn chế truy cập DB chỉ từ workload xác thực, dùng network policy và authentication riêng.
- Áp dụng policy giám sát khối lượng đọc/đọc hàng loạt, audit và cảnh báo.
- Với sản phẩm đa tenant, xem xét **Row-Level Security (RLS)** như lớp bảo vệ bổ sung.

### RLS và các giới hạn cần hiểu

PostgreSQL RLS có thể hạn chế hàng dựa trên policy, nhưng **không phải phép màu**:

- Policy cần được bật và triển khai đúng cho bảng thật.
- Table owner, superuser hoặc role có đặc quyền đặc biệt như `BYPASSRLS` có thể không chịu cùng ràng buộc; cần hiểu `FORCE ROW LEVEL SECURITY` khi phù hợp.
- Nếu một kết nối ứng dụng có thể tùy ý đặt `app.tenant_id`, chỉ kiểm tra `current_setting('app.tenant_id')` **không chứng minh** tenant ID do nguồn đáng tin cung cấp.
- Pool connection phải reset đầy đủ context tenant; tránh rò context của request trước sang request sau.
- RLS không thay kiểm tra user authorization ở backend; client không được tự chọn tenant scope tùy ý.

Ở hệ thống identity tập trung, đôi khi auth service **cần** lookup credential xuyên tenant theo identifier hoặc biết tenant từ routing đáng tin. RLS phải dựa trên **mô hình dữ liệu và ranh giới tin cậy thực**, không áp một policy generic rồi khiến login/reset không hoạt động.

## 11. SQL injection: quyền tối thiểu là lớp hạn chế tác hại

SQL injection cho phép attacker tác động tới cú pháp truy vấn nếu ứng dụng xây SQL từ dữ liệu người dùng không an toàn.

**Phản ví dụ (không sử dụng):**

~~~python
# KHÔNG SỬ DỤNG: nối dữ liệu không tin cậy vào SQL.
sql = "SELECT * FROM identity.credentials WHERE email = '" + email + "'"
cursor.execute(sql)
~~~

**Hướng đúng:** dùng parameterized query và chỉ lấy cột cần thiết.

~~~python
# Pseudocode cho DB driver theo kiểu placeholder %s.
row = cursor.execute(
    """
    SELECT user_id, password_verifier, unicode_rule,
           verifier_revision, auth_version, credential_state
    FROM identity.credentials
    WHERE user_id = %s
    """,
    (user_id,),
).fetchone()
~~~

Ở các DB driver khác, cú pháp placeholder có thể là `$1`, `?` hoặc tên tham số. Quan trọng là **có parameter binding thật**, không string interpolation.

**Parameterized query không thay database access control.** Nếu ứng dụng có role đọc toàn bộ bảng, một lỗ hổng logic hoặc query injection khác vẫn có thể làm lộ verifier. Ngược lại, DB permissions cũng không sửa lỗi code injection: cần cả **query an toàn, validate/authorize và least privilege**.

### Tránh đưa credential vào exception/log

Lỗi SQL có thể làm phát sinh log chứa query, params hoặc request body. Không log plaintext password, derived key, full verifier, pepper, reset token hoặc session token chỉ để debug. Với SQL error, dùng **mã lỗi, request ID, tên thao tác và metric** đã kiểm soát độ nhạy.

## 12. Toàn vẹn dữ liệu: không chỉ ngăn đọc mà còn ngăn sửa

Attacker có quyền sửa verifier có thể thay password hash bằng verifier của **một password do chính attacker biết**, rồi đăng nhập hợp lệ với tài khoản nạn nhân. Do đó **`UPDATE` và `INSERT` trái phép** có thể gây chiếm tài khoản trực tiếp, không chỉ tăng rủi ro offline guessing.

| Thao tác | Rủi ro nếu không kiểm soát |
| --- | --- |
| `SELECT password_verifier` | Có thể trích xuất verifier để dò ngoại tuyến |
| `UPDATE password_verifier` | Có thể thay bí mật đăng nhập của tài khoản khác |
| `UPDATE auth_version` | Có thể ảnh hưởng đến hiệu lực token/session |
| `UPDATE credential_state` | Có thể bật lại account đã bị khóa |
| `INSERT credential` | Có thể tạo account/credential trái phép |
| `DELETE credential` | Có thể phá khả năng đăng nhập hoặc xóa dấu vết |
| `ALTER TABLE` | Có thể thay schema, trigger, policy hoặc constraint |
| `CREATE FUNCTION ... SECURITY DEFINER` | Có thể mở đường quyền gián tiếp nếu grant/search_path sai |

Đối với một ứng dụng nhận password mới, việc DB role có quyền `UPDATE` **chỉ là năng lực kỹ thuật**. Trước khi gọi update, backend phải kiểm tra **quyền người dùng**, mật khẩu hiện tại hoặc step-up khi cần, token reset đúng purpose/TTL, policy denylist và giới hạn tốc độ.

### Hash mạnh không chống được quyền ghi trái phép

Một hash Argon2id với salt ngẫu nhiên và cost cao **không ngăn** tài khoản DB có quyền `UPDATE` thay nó bằng hash khác. Password KDF bảo vệ trước **dò đoán offline**, không phải cơ chế phê duyệt tác vụ sửa row. Cần cả **authorization và toàn vẹn transactional**.

## 13. Luồng register, login, change và reset: ai cần quyền nào?

| Luồng | Đọc DB | Ghi DB | Quy tắc bảo mật |
| --- | --- | --- | --- |
| **Registration** | Kiểm tra định danh/trạng thái có thẩm quyền | Tạo verifier từ mật khẩu mới với salt/cost hiện hành | Không ghi plaintext; enforce policy/denylist |
| **Login** | Đọc verifier, scheme, Unicode rule, state và version | Có thể cập nhật last login/rehash có điều kiện | Rate limit trước KDF; cấp session sau đủ auth |
| **Change password** | Xác nhận account/session, credential version | Ghi verifier mới và `auth_version` | Re-auth/step-up, CAS, revoke session theo policy |
| **Password reset** | Tra challenge/token digest, account/version | Tiêu thụ token một lần; ghi verifier và auth version | Token CSPRNG, TTL, purpose binding, transaction |
| **Opportunistic rehash** | Đọc verifier cũ và metadata | Thay verifier với salt/cost mới bằng CAS | Chỉ sau password match; không hồi sinh password cũ |
| **Disable/delete** | Kiểm tra trạng thái/quyền | Đổi state hoặc xóa theo quy trình chuyên biệt | Audit, retention, session revoke |
| **Analytics** | Chỉ dữ liệu tổng hợp/đã lọc | Không sửa credential | Không nhận password/hash/token |

Không để một endpoint debug, admin UI hoặc data pipeline có đường **ghi trực tiếp verifier** mà bỏ qua lifecycle policies. Mọi đường tạo bí mật mới phải dùng cùng **password policy và KDF writer**.

## 14. Mối liên hệ với password hashing, salt, cost và pepper

Tổ chức nên coi việc kiểm soát truy cập DB là lớp bổ sung cho các biện pháp mật mã:

| Cơ chế | Chống rủi ro nào? | Không giải quyết hoàn toàn điều gì? |
| --- | --- | --- |
| **Argon2id/bcrypt/scrypt/PBKDF2** | Tăng chi phí mỗi lần đoán offline | Không ngăn có người đọc/copy verifier hợp pháp |
| **Salt ngẫu nhiên riêng** | Ngăn các hash giống nhau do chung password, giảm lợi ích bảng tính sẵn | Không phải khóa bí mật, không thay DB access control |
| **Work factor có benchmark** | Tăng chi phí attacker theo tham số thiết kế | Có thể tăng tải server; không chống credential stuffing đã biết password |
| **Pepper quản lý ngoài DB (tùy chọn)** | Tăng khó khăn khi chỉ **DB** bị lộ mà pepper chưa lộ | Không tự bảo vệ nếu process/KMS và DB cùng bị chiếm |
| **DB least privilege** | Giảm service/người có thể đọc/sửa verifier | Không làm hash bị lộ trở nên không thể crack |
| **DB encryption at rest/TDE** | Bảo vệ một số tình huống mất thiết bị/storage vật lý | Không ngăn SQL `SELECT` hợp lệ qua role có quyền |
| **TLS tới DB** | Bảo vệ dữ liệu trong transit giữa ứng dụng và DB | Không ngăn query độc hại bằng credential hợp lệ |
| **Backup IAM/audit** | Giảm lộ qua bản sao và hỗ trợ phát hiện | Không thay bảo mật của live database |

### Pepper không nên được lưu ở đâu?

Nếu có pepper, không lưu nó trong cùng bảng credential, backup DB hoặc config nguồn có cùng tập người được truy cập. Một mô hình có thể dùng secret manager/HSM với quyền riêng của identity service. Cần ghi nhận **vòng đời key, rotation, availability và tác động nếu key bị mất/lộ**.

Không xem pepper là lý do bỏ salt hoặc password KDF, và không coi database encryption at rest là lý do cấp quyền `SELECT *` cho các service không cần verifier.

## 15. Kết nối DB: định danh workload, TLS và quản lý secret

Chặn đọc bảng credential bằng `GRANT/REVOKE` chỉ hữu ích nếu có thể tin vào **danh tính thực sự đang kết nối**. Không nên có một chuỗi kết nối DB chứa username/password quyền cao được dùng chung bởi auth, profile, cron job và analytics.

### Các yêu cầu nên kiểm soát

1. **Danh tính riêng cho từng service và môi trường:** production identity service không dùng chung credential với staging, profile hoặc data warehouse.
2. **Quyền tối thiểu:** credential kết nối chỉ là thành viên của role runtime phù hợp, không phải owner hoặc superuser.
3. **Lưu secret có kiểm soát:** credential lấy từ secret manager hoặc phương án workload identity/IAM được hỗ trợ, không đặt trong Git, Docker image, frontend bundle hoặc file log.
4. **TLS và xác thực máy chủ DB:** yêu cầu kênh bảo mật với xác minh chứng chỉ/server identity; không chỉ bật mã hóa nhưng bỏ qua kiểm tra máy chủ.
5. **Giới hạn network:** database chỉ chấp nhận kết nối từ subnet/workload được phê duyệt, cổng và security group phù hợp.
6. **Rotation:** có quy trình xoay DB credential/identity, đo tác động connection pool và cách ngừng dùng credential cũ.
7. **Giới hạn connection pool:** không cho dịch vụ bị lạm dụng tạo vô hạn kết nối, nhưng cũng không dùng pool shared thiếu isolation giữa tenant hoặc service.
8. **Audit danh tính:** lưu session/application identity và thời điểm đủ để điều tra; không log password DB.

### Vì sao chỉ TLS không đủ?

TLS giúp giảm nghe lén đường truyền, nhưng nếu ứng dụng sử dụng **tài khoản DB có quyền đọc mọi bảng**, TLS vẫn bảo vệ một kết nối **có thể gửi truy vấn không mong muốn bằng quyền hợp lệ**. Phải kết hợp network/TLS, DB authorization và application authorization.

### Connection pooling và role context

Nếu dùng `SET ROLE`, biến context tenant hoặc session-level settings trong pooled connection, cần bảo đảm context được **reset đúng khi trả connection vào pool**. Một request mới không được kế thừa role/tenant từ request trước. Với PostgreSQL, tùy kiến trúc có thể ưu tiên `SET LOCAL` trong transaction và xác minh behavior thực của pooler; không giả định mọi pooler hỗ trợ các thao tác session giống nhau.

## 16. Backup, snapshot và môi trường phục hồi cũng là một phần của phân quyền

Một bảng credential có phân quyền live database tốt vẫn có thể bị lộ nếu bản sao được đưa lên object storage với ACL rộng hoặc copy về máy thử nghiệm.

| Bản sao dữ liệu | Rủi ro | Kiểm soát cần đánh giá |
| --- | --- | --- |
| **Database backup** | Chứa verifier và trạng thái credential nguyên bản | IAM cấp quyền đọc/hủy, mã hóa, retention, audit |
| **Volume snapshot** | Có thể chứa dữ liệu DB ở mức storage | Giới hạn tạo/share/export snapshot, khóa mã hóa và quyền restore |
| **Bản restore ở staging/dev** | Nhân bản credential production vào môi trường kém bảo vệ hơn | Tránh đưa credential thật sang dev; dùng dữ liệu giả/synthetic |
| **Replica phục vụ DR** | Có cùng bảng credential | Network/IAM/DB roles tương đương mức nhạy cảm |
| **Bản xuất hỗ trợ điều tra** | File CSV/SQL dump bị chia sẻ qua ticket/chat | Giảm dữ liệu, giới hạn quyền, không đính kèm full verifier nếu không cần |
| **Bản lưu của vendor/managed DB** | Thao tác thông qua giao diện cloud và tài khoản IAM | Kiểm soát provider IAM, audit, retention, region và trách nhiệm chia sẻ |

**Mã hóa backup** là cần thiết theo threat model nhưng không thay **quản trị khóa giải mã**: người có thể lấy backup **và** có quyền dùng khóa vẫn có thể khôi phục nội dung.

### Đặt câu hỏi về vòng đời snapshot

- Ai có quyền tạo snapshot production?
- Ai có quyền chia sẻ snapshot sang project/account khác?
- Có bản snapshot nào **public hoặc cross-account** ngoài phạm vi cho phép không?
- Mọi bản restore có tự giữ lại database role và network policy an toàn không?
- Bao lâu backup bị xóa và quy trình xóa có bằng chứng không?
- Khi khôi phục một bản cũ, xử lý **session/revocation/password change đã xảy ra sau mốc backup** thế nào?

Điểm cuối đặc biệt quan trọng: khôi phục một database cũ có thể đưa **verifier trước khi người dùng đổi mật khẩu** hoặc trạng thái reset token cũ trở lại. Khôi phục sau thảm họa phải có **kịch bản hòa giải identity state**, không chỉ kiểm tra file backup đọc được.

## 17. Read replica, CDC và ETL: đường truy cập gián tiếp

Không phải mọi bên đọc credential đều trực tiếp kết nối tới primary database. Thông tin có thể đi qua:

- **Read replica** dùng cho báo cáo hoặc giảm tải.
- **Change Data Capture (CDC)** và replication stream.
- **ETL job** sao chép bảng sang data lake/data warehouse.
- **Search index**, debug dataset hoặc cache.
- **Export thủ công** của đội phân tích hoặc vận hành.

Nếu một CDC job nhận tất cả cột của bảng `identity.credentials` rồi đưa vào warehouse, quyền `REVOKE SELECT` trên primary database đối với analytics **không thể thu hồi dữ liệu đã được sao chép**.

### Thiết kế pipeline dữ liệu

| Mục đích | Dữ liệu nên chuyển | Dữ liệu tránh chuyển |
| --- | --- | --- |
| Báo cáo số tài khoản | Count theo trạng thái, khu vực/tenant ở mức được phép | Password verifier, token, pepper |
| Đo tiến độ nâng KDF | Scheme/cost bucket và số lượng aggregate | Full encoded hash hoặc derived key |
| Báo cáo đăng nhập | Số login thành công/thất bại, latency | Password input, request body |
| Gửi email xác nhận đổi mật khẩu | Account ID, event ID, thời gian | Mật khẩu cũ/mới, verifier, reset token thô |
| Phân tích sự cố | Metadata tối thiểu được phê duyệt, correlation ID | Bản xuất tràn lan toàn bộ bảng |

Nên **lọc từ nguồn**, không đợi dữ liệu đã sao chép sang warehouse rồi mới chạy job xóa cột nhạy cảm. Lọc ở tầng CDC có thể phụ thuộc công cụ và cấu hình replication; phải kiểm tra bằng end-to-end test.

### Read replica không mặc nhiên là “chỉ đọc dữ liệu không nhạy cảm”

Read-only chỉ nói về khả năng **ghi** vào replica, không có nghĩa dữ liệu trong replica không thể bị đánh cắp. Một replica chứa full password verifier vẫn cần **network, IAM, encryption, audit và database role** tương đương với dữ liệu credential ở primary.

## 18. Nâng cấp password hash: CAS và phân quyền cập nhật

Trong module password hashing, ứng dụng thường nâng work factor khi người dùng đăng nhập thành công. Ví dụ tài khoản còn bcrypt hoặc PBKDF2 cũ; sau khi verify password đúng, dịch vụ tạo verifier Argon2id mới với salt/cost hiện hành.

**Không thể nâng verifier đúng nghĩa chỉ bằng dữ liệu hash cũ.** Ứng dụng cần password hợp lệ vừa được người dùng cung cấp hoặc luồng đặt lại bí mật.

Một SQL update minh họa:

~~~sql
-- Điều kiện dùng phiên bản verifier và thế hệ credential đã đọc.
-- Phải chạy trong transaction phù hợp và kiểm tra row count.
UPDATE identity.credentials
SET password_verifier = :new_phc,
    unicode_rule = :new_unicode_rule,
    verifier_revision = verifier_revision + 1,
    updated_at = CURRENT_TIMESTAMP
WHERE user_id = :user_id
  AND verifier_revision = :observed_verifier_revision
  AND auth_version = :observed_auth_version
  AND credential_state = 'ACTIVE';
~~~

### Vì sao phải dùng compare-and-swap (CAS)?

~~~text
T0: Login đọc bcrypt verifier, verifier_revision=7.
T1: User reset password, ghi Argon2id verifier khác,
    verifier_revision=8, auth_version tăng.
T2: Login đã verify password cũ, định rehash để nâng cost.
T3: Nếu UPDATE không có điều kiện, mật khẩu CŨ có thể sống lại.
~~~

Điều kiện version bảo đảm chỉ cập nhật nếu record **chưa thay đổi** từ lúc đọc. Khi row count bằng 0, không được lặp UPDATE mù hay coi password cũ vẫn có quyền. Phải kiểm tra trạng thái hiện hành và nếu cần xác minh lại.

### Tách version để tránh đăng xuất không cần thiết

- **`verifier_revision`**: thay đổi khi hash/metadata được cập nhật, kể cả rehash cùng password.
- **`auth_version`**: thay đổi khi phải vô hiệu credential/session cũ, ví dụ password change/reset.

Chỉ rehash cost/thuật toán từ cùng password đã verify **thường không tự đòi thu hồi toàn bộ session**, tùy chính sách. Nhưng đổi/reset password là thay đổi quyền xác thực, cần thực thi session revocation/rotation theo thiết kế.

**Quyền DB `UPDATE(password_verifier)` không tự tạo CAS**; CAS là logic truy vấn và transaction phải được thực thi trong chính service.

## 19. Reset token, MFA và dữ liệu session cần tách phạm vi quyền

Một hệ thống có thể lưu reset challenges trong DB cạnh credential. Các bảng này thường cần chính sách **đọc/ghi khác nhau**:

| Thành phần | Quyền cần có | Nguy cơ nếu cấp quá rộng |
| --- | --- | --- |
| **Password reset request handler** | Tạo challenge/token digest và metadata có TTL/rate limit | Tạo vô hạn token, spam email, account enumeration |
| **Password reset completion handler** | Kiểm tra digest, purpose, expiry; tiêu thụ một lần và cập nhật credential | Dùng lại token hoặc đặt password cho account không thuộc token |
| **Email worker** | Đọc message/event được phép để gửi link | Không nên truy vấn mọi reset token hoặc password verifier |
| **MFA authenticator** | Đọc/chỉnh trạng thái MFA theo quyền | Không được mặc nhiên sửa password verifier |
| **Session service** | Cấp/kiểm tra/thu hồi session và refresh token | Không cần đọc password plaintext hoặc full verifier |
| **Support console** | Chỉ yêu cầu khởi tạo recovery có kiểm soát | Không được xem token còn hiệu lực hoặc tự đặt password bất kỳ |

### Token reset cần được bảo vệ như credential có quyền

Token reset ngẫu nhiên có entropy cao phải có **TTL, purpose binding, một lần sử dụng và giới hạn tốc độ**. Khi có thể, chỉ lưu **digest/metadata** của token chứ không lưu raw bearer token trong DB. Với token đủ entropy, một digest nhanh như SHA-256 có thể phù hợp cho **tra cứu token ngẫu nhiên**, nhưng **không được nhầm** với việc lưu **mật khẩu người dùng** bằng SHA-256 trực tiếp.

**Không đưa reset token vào query logs, analytics, email template debug hoặc APM.** Việc một service được đọc token digest cũng không có nghĩa nó phải được phép sửa token state hoặc auth_version.

### Transaction hoàn tất reset

Luồng reset cần kiểm tra challenge và cập nhật credential **cùng ranh giới transaction nguyên tử phù hợp**; token không thể được dùng lại khi hai request chạy đồng thời. Nếu session store nằm ngoài DB, cần thiết kế sự kiện revocation đáng tin cậy và xử lý trường hợp lỗi/timeout; không tuyên bố đã đăng xuất mọi phiên nếu thực tế chưa đạt.

## 20. Row-level và tenant isolation trong hệ thống đa khách hàng

Đối với SaaS đa tenant, một credential lookup có thể yêu cầu cả `tenant_id` và `user_id`. Nếu service chỉ tìm theo email không gắn tenant hoặc tenant routing, có thể tra nhầm bản ghi hoặc để lộ thông tin cross-tenant.

Một truy vấn minh họa có ràng buộc tenant:

~~~sql
SELECT user_id, password_verifier, unicode_rule,
       verifier_revision, auth_version, credential_state
FROM identity.credentials
WHERE tenant_id = :trusted_tenant_id
  AND user_id = :user_id;
~~~

**`trusted_tenant_id` phải đến từ context đã được xác minh**, không phải một chuỗi client tự gửi rồi ứng dụng tin ngay.

### Các lựa chọn phân tách tenant

1. **App-level scoping**: mọi truy vấn có điều kiện tenant và được kiểm thử.
2. **PostgreSQL RLS**: chính sách hàng bổ sung trên DB, với nguồn tenant context đáng tin.
3. **Schema hoặc database riêng theo tenant**: tăng tách biệt nhưng phức tạp migrations, kết nối, vận hành và backup.
4. **Dịch vụ identity tập trung**: auth boundary định vị tenant/account rồi truy xuất credential, không để downstream đọc bảng.

RLS thường đáng xem xét nhưng **không thay xác thực người dùng**. Nếu ứng dụng bị chiếm quyền dùng role có thể đổi context tùy ý hoặc role có `BYPASSRLS`, RLS không bảo vệ khỏi mọi hoạt động của role đó. Cần kiểm tra cả user grants, row policies và connection pooling.

## 21. View, stored procedure và SECURITY DEFINER cần được thẩm định

Một biện pháp giảm quyền trực tiếp là cho application gọi **function** hoặc **stored procedure** thay vì thao tác bảng. Tuy nhiên code phía DB có thể tạo đường quyền không ngờ:

- Một view được chạy theo quyền owner có thể làm lộ cột mà caller không được đọc trực tiếp, tùy DB/version và thuộc tính view.
- Một function `SECURITY DEFINER` của PostgreSQL chạy với quyền người định nghĩa, có thể vượt phạm vi caller nếu không kiểm soát tham số và object resolution.
- `search_path` hoặc object name không được kiểm soát có thể làm function đặc quyền gọi nhầm object.
- Cấp `EXECUTE` cho `PUBLIC` lên function nhạy cảm có thể mở một đường truy cập không mong muốn.
- Log exception của stored procedure có thể vô tình ghi token, verifier hoặc input nhạy cảm.

### Khi nào dùng function đặc quyền?

Có thể phù hợp nếu một operation cần cập nhật có điều kiện và cần hạn chế quyền raw `UPDATE` của caller. Nhưng phải:

1. Thiết kế **chức năng hẹp**, input validation và authorization ở ranh giới phù hợp.
2. Dùng owner có quyền tối thiểu trong phạm vi function, không superuser.
3. Định nghĩa `search_path` an toàn và tham chiếu object rõ.
4. Kiểm soát `EXECUTE` cho đúng role, audit và unit/integration tests.
5. Kiểm chứng hành vi với cả request hợp lệ và sai quyền.

**Không dùng `SECURITY DEFINER` như cách bỏ qua bảo mật tiện lợi.** Một function đặc quyền rộng có thể làm mất toàn bộ lợi ích từ `REVOKE SELECT/UPDATE` trên bảng.

## 22. Audit và giám sát quyền truy cập database

Mục tiêu audit là biết **ai đã truy cập hoặc thay đổi dữ liệu nhạy cảm, khi nào và qua đường nào** mà không tạo thêm bản sao password verifier trong log.

| Dữ liệu audit hữu ích | Điều cần tránh |
| --- | --- |
| Database principal/workload identity | Password DB, pepper hoặc application token |
| Thời điểm, database, service, môi trường | Raw request body có password |
| Operation category như credential-read/write/reset | Full encoded hash, salt+derived key trích xuất hàng loạt |
| Số hàng đọc/sửa hoặc sự kiện khối lượng bất thường | Toàn bộ result set credential |
| Request ID, change ID hoặc audit correlation | URL chứa reset token |
| Verifier scheme/cost **ở mức tổng hợp** | Password bytes hoặc digest gắn account |
| Grant/revoke và role membership change | Secret kết nối DB trong command/log |

Các cảnh báo cần cân nhắc:

- Một service profile đột nhiên thử đọc `identity.credentials`.
- Identity runtime thực hiện truy vấn đọc hàng loạt vượt đặc điểm tải bình thường.
- Có role mới được cấp quyền `SELECT` hoặc `UPDATE` trên bảng credential.
- Có thay đổi `PUBLIC` grants, schema ownership hoặc `SECURITY DEFINER`.
- Một snapshot/backup production được export hoặc share ngoài phạm vi.
- CDC pipeline bắt đầu đưa password verifier vào data warehouse.
- Có nhiều `UPDATE(password_verifier)` không đi kèm sự kiện xác thực/change/reset hợp lệ.
- Credential records đổi scheme/cost bất thường.

**Audit log không phải nơi lưu verifier để đối soát.** Khi cần kiểm tra phân bố thuật toán/cost, thu thập **counter hoặc metadata tổng hợp**, giới hạn quyền truy cập.

### Audit chính xác đến đâu?

Không phải DB engine nào cũng sẵn có tính năng log mọi row được đọc với danh tính end-user. Nhiều hệ thống chỉ quan sát được SQL statement, DB role và một số metadata. Cần xác định giới hạn này và kết hợp **application audit event** đáng tin với DB audit, tránh tuyên bố có thể truy vết từng account nếu hệ thống chưa thu thập được bằng chứng đó.

## 23. Quản trị đặc quyền người vận hành và break-glass

DBA, SRE hoặc nhân viên hỗ trợ có thể cần xử lý incident, migration hoặc phục hồi khi hệ thống lỗi. Nhưng không nên dùng tài khoản superuser cho công việc hàng ngày.

| Trường hợp | Cách tiếp cận |
| --- | --- |
| Kiểm tra trạng thái dịch vụ | Dashboard/metric, không cần SELECT full credential |
| Khắc phục schema | Migration account được cấp quyền theo change đã phê duyệt |
| Điều tra account bị khóa | Công cụ support hiển thị trạng thái đã được ủy quyền, không lộ hash/token |
| Restore database | Job/role phục hồi chuyên dụng, có kiểm soát và kiểm thử dữ liệu sau restore |
| Phát hiện nghi ngờ lộ verifier | Incident access được phê duyệt, cô lập bằng chứng và scope |
| Khẩn cấp khi IAM/DB không hoạt động | Break-glass tạm thời với xác nhận, log và hậu kiểm |

**Break-glass** nên có:

- Danh tính riêng, MFA/step-up khi khả dụng.
- Approval hoặc quy trình kích hoạt khẩn cấp theo chính sách.
- Quyền tạm thời, phạm vi cụ thể, tự hết hạn/thu hồi.
- Audit và thông báo cho bên giám sát.
- Review sau sự cố và bảo vệ chứng cứ.

Đừng dùng một password DBA lâu dài chia sẻ trong nhóm/chat để “tiện xử lý”. Password database cũng là secret cần quản trị và rotation.

## 24. Tự động kiểm thử quyền database

Kiểm thử access control không chỉ đọc file migration SQL. Phải thực thi dưới **principal giống production** trong môi trường thử nghiệm.

| Test | Đối tượng | Kết quả mong đợi |
| --- | --- | --- |
| Auth đọc verifier của account test | Identity runtime | Được phép theo luồng xác minh |
| Profile đọc verifier | Profile runtime | **Bị từ chối** |
| Analytics đọc bảng credential | Reporting role | **Bị từ chối** |
| Auth xóa bảng hoặc thay schema | Identity runtime | **Bị từ chối** |
| Auth cập nhật đúng cột theo policy | Identity runtime | Được phép nếu thỏa transaction/authorization |
| Auth cố sửa cột không được grant | Identity runtime | **Bị từ chối** |
| Migration role thử quyền | Migration workflow | Chỉ có quyền theo quy trình phê duyệt |
| Role không mong đợi là member | Login principal thật | Không thừa quyền qua inheritance |
| View/function có quyền đọc lộ hash | Profile hoặc PUBLIC | **Không có đường rò** |
| Backup/snapshot export trái phạm vi | Cloud IAM principal không được phép | **Bị từ chối**, có audit |
| Replica/CDC sang analytics | Data pipeline | Không chứa verifier/token ngoài nhu cầu |
| Tenant khác | Tài khoản kiểm thử tenant A/B | Không truy cập cross-tenant trái quyền |
| Credential reset đồng thời | Auth transaction | Một token không được dùng lại, không ghi đè mù |
| Rehash cùng password-change | CAS transaction | Không làm sống lại password cũ |
| Revocation sau reset | Session/JWT store | Token cũ bị từ chối theo chính sách |

### Ví dụ ý tưởng integration test

~~~text
Arrange:
  - Tạo database thử với migration và grants thực.
  - Tạo account giả có password verifier Argon2id.
  - Tạo hai danh tính DB: identity_runtime và profile_runtime.

Assert:
  - identity_runtime SELECT đúng các cột được cho phép.
  - profile_runtime SELECT password_verifier bị từ chối.
  - identity_runtime DROP TABLE bị từ chối.
  - verify password bằng hash/salt/cost của record thành công.
  - login khi DB không khả dụng => không cấp session.
  - reset/change song song => CAS không ghi đè credential mới.

Teardown:
  - Chỉ xóa database/dữ liệu thử trong môi trường được phép.
  - Không copy credential production để tạo fixture.
~~~

**Không chạy bài thử dưới superuser rồi kết luận role runtime được phân quyền đúng.** Superuser/owner thường có năng lực không đại diện cho application login principal.

## 25. Database quyền hẹp không thay password KDF đúng cách

Một kết luận sai thường gặp là: “Bảng credential chỉ auth service được đọc, nên có thể lưu SHA-256(password) để nhanh hơn.”

Điều đó sai vì:

- Auth service, backup hoặc vận hành vẫn có thể bị lộ.
- Lỗi phân quyền và cấu hình có thể xuất hiện sau này.
- Khi một bản sao hash bị lấy ra, attacker thử ngoại tuyến không chịu rate limit của dịch vụ.
- Một lần SHA-256 trực tiếp là quá nhanh đối với mục đích lưu mật khẩu.

Khi xử lý password verifier, vẫn phải:

1. Chọn **Argon2id** khi phù hợp, hoặc KDF được tổ chức phê duyệt như scrypt/bcrypt/PBKDF2.
2. Sinh **salt ngẫu nhiên riêng** cho mỗi verifier mới.
3. Lưu đầy đủ scheme, version, salt, cost và derived key trong format phù hợp.
4. Chọn cost qua hướng dẫn hiện hành và **benchmark trên hạ tầng thực**.
5. Giới hạn password input và **KDF concurrency**; rate limit trước KDF.
6. Không log plaintext/encoded verifier đầy đủ hoặc đưa password vào queue.
7. Nâng cost/thuật toán sau verify thành công và cập nhật bằng CAS.

**Least privilege giảm khả năng lộ; KDF giảm thiệt hại nếu verifier vẫn bị lộ.** Hai lớp bổ sung cho nhau.

## 26. Ứng phó sự cố: khi bảng password verifier bị sao chép hoặc sửa

### Trường hợp A: phát hiện một role bị lạm dụng để đọc verifier

1. **Ngăn đường truy cập tiếp tục**: khóa/rotate credential kết nối, cô lập workload, thu hồi grant hoặc session bị ảnh hưởng theo kế hoạch.
2. **Khoanh vùng dữ liệu**: có bao nhiêu record bị đọc/export, scheme/cost/salt nào đang lưu, có backup/replica/CDC bị ảnh hưởng không?
3. **Đánh giá khả năng dò đoán offline**: yếu tố KDF, count và loại mật khẩu bị ảnh hưởng; không tuyên bố hash đã bảo vệ tuyệt đối.
4. **Đánh giá đổi/reset mật khẩu**, MFA, giám sát credential stuffing và nghĩa vụ thông báo theo chính sách/pháp luật áp dụng.
5. **Kiểm tra các hệ thống liên quan**: secret manager/pepper, session/token store và những quyền attacker có thể đã dùng.
6. **Khắc phục nguyên nhân**: thừa grant, membership, SQL injection, network exposure hoặc pipeline export.
7. **Bổ sung regression tests và audit** để lỗi không tái diễn.

### Trường hợp B: phát hiện verifier hoặc auth_version bị thay trái phép

Đây có thể là **sự cố integrity/account takeover**:

- Xác định những account có credential bị sửa, so với audit/change event tin cậy.
- Thu hồi session/token có nguy cơ, buộc khôi phục credential qua quy trình an toàn.
- Không khôi phục bừa password cũ nếu có bằng chứng nó đã bị lộ.
- Đánh giá reset token, MFA factor và kênh khôi phục khác.
- Kiểm tra bảng/cấu hình IAM để đóng đường ghi trái phép.

**Không chỉ tăng work factor để xử lý password plaintext đã lộ.** Nếu attacker biết bí mật người dùng, việc rehash cùng password không vô hiệu hóa nó. Cần **đổi bí mật** và xử lý phiên, MFA và dấu hiệu chiếm tài khoản.

### Chú ý thu hồi bản sao đã xuất

Thu hồi quyền `SELECT` trên primary DB không xóa dữ liệu đã rò ra ở backup, file export hoặc hệ thống người khác. Cần điều tra **đường lan truyền, replica, collector và quyền tải bản sao** theo playbook sự cố.

## 27. Case study: Profile Service dùng nhầm tài khoản DB của Identity Service

**Bối cảnh giả định:** Một sản phẩm có ba service:

- `identity-api`: đăng ký, login, đổi/reset mật khẩu; dùng Argon2id PHC và salt riêng.
- `profile-api`: tên, avatar, địa chỉ liên hệ.
- `analytics-worker`: tổng hợp số người dùng và sự kiện.

Các service đang cùng kết nối DB bằng role `app_admin` có `SELECT/UPDATE` trên mọi bảng. Có một lỗi truy vấn không an toàn trong profile-api. Attacker khai thác lỗi đó để sao chép bảng `credentials`, dù profile-api **không có logic đăng nhập**.

### Vì sao chỉ “hash bằng Argon2id” chưa đủ?

Argon2id khiến quá trình thử đoán offline khó hơn, nhưng attacker đã có bản sao verifier. Nếu có một số mật khẩu yếu hoặc trùng dữ liệu rò rỉ, rủi ro vẫn đáng kể. Điểm sai của kiến trúc là **service hồ sơ có quyền đọc dữ liệu nó không cần**.

### Kế hoạch sửa

1. **Inventory:** liệt kê workload, SQL role, membership, bảng/cột cần dùng và các view/function gián tiếp.
2. **Cấp principal riêng:** `identity_runtime`, `profile_runtime` và role reporting được phân tách theo môi trường.
3. **Chuyển quyền:** profile chỉ được đọc/sửa cột profile, không có grant tới bảng credential.
4. **Quản trị migration:** schema owner/migration role tách khỏi runtime, không dùng `app_admin` cho request người dùng.
5. **Kiểm thử thực:** kết nối bằng profile role và xác nhận `SELECT password_verifier` bị từ chối; auth vẫn hash/verify đúng.
6. **Sửa code:** query parameterized, application authorization, không ghi password/verifier vào log.
7. **Khóa bản sao:** kiểm tra replica, CDC, analytics và backup; loại full verifier khỏi các pipeline không cần.
8. **Xác định và phản ứng dữ liệu đã lộ:** điều tra quyền attacker đã dùng, phạm vi export, MFA/password reset theo rủi ro.
9. **Rollout:** thay credential connection theo giai đoạn, theo dõi lỗi permission, test rollback không tái dùng role đặc quyền.
10. **Duy trì:** quyền là mã cấu hình được review, tự động test và có owner.

**Tiêu chí thành công:** Profile service không thể đọc/sửa password verifier qua table/view/function; chỉ identity workload được cấp quyền hẹp; backup và pipeline không sao chép dữ liệu credential không cần thiết; và luồng login/change/reset tiếp tục hoạt động với KDF/transaction đúng.

## 28. Những sai lầm thường gặp

**“Hash không phải plaintext nên cứ cho analytics đọc.”** Sai. Verifier vẫn có thể bị dùng để dò mật khẩu offline.

**“DB được mã hóa at rest nghĩa là mọi user có quyền SELECT đều không xem được dữ liệu.”** Sai. DB giải mã cho truy vấn hợp lệ; TDE không thay quyền SQL.

**“Chỉ cần GRANT SELECT, quyền UPDATE không nguy hiểm nếu mật khẩu đã hash.”** Sai. Một role được sửa verifier có thể thay bằng hash của mật khẩu attacker biết.

**“Có quyền bảng hẹp là đủ, không cần xem role membership.”** Sai. Quyền kế thừa/owner/view/function có thể mở đường rộng hơn.

**“Mọi microservice dùng cùng DB user cho dễ vận hành.”** Nguy hiểm. Một service bị chiếm có thể ảnh hưởng dữ liệu của các service khác.

**“Network nằm trong VPC nên không cần DB authorization.”** Sai. Một workload nội bộ bị xâm nhập vẫn có thể truy cập DB bằng credential sẵn có.

**“RLS thay thế mọi kiểm tra tenant của backend.”** Sai. Phải kiểm soát nguồn tenant context, owner/BYPASSRLS, pooling và quyền người dùng cuối.

**“Có parameterized query nên không cần least privilege.”** Sai. Parameter binding giảm SQL injection, nhưng không giới hạn quyền của code đã được ủy quyền.

**“Một bản read replica không đáng lo vì không sửa được dữ liệu.”** Sai. Replica vẫn có thể chứa toàn bộ password verifier để sao chép.

**“Backup đã mã hóa là có thể upload công khai.”** Sai. IAM, quyền giải mã, retention và khả năng share vẫn phải được kiểm soát.

**“Chỉ cần REVOKE SELECT trên primary là dữ liệu biến mất khỏi warehouse.”** Sai. Bản sao đã export không bị thu hồi tự động.

**“Pepper đặt trong DB cùng hash thì vẫn là defense in depth.”** Điều đó làm mất lợi ích tách ranh giới của pepper trong tình huống lộ DB-only.

**“Có thể cập nhật hash trực tiếp từ admin console mà không qua password policy.”** Sai. Mọi đường tạo/đổi credential cần quyền và KDF writer thống nhất.

**“CAS chỉ phục vụ hiệu năng.”** Sai. CAS tránh hồi sinh mật khẩu cũ khi login rehash cạnh tranh với reset.

**“Rehash xong thì tự động tất cả session cũ bị thu hồi.”** Sai. Thu hồi session/token cần cơ chế riêng.

**“Chạy test với superuser là đủ chứng minh phân quyền runtime.”** Sai. Phải test đúng principal và grants thực.

**“DBA cần toàn quyền vĩnh viễn cho mọi tác vụ.”** Không nên mặc định; nên có hoạt động thường ngày quyền hẹp và break-glass được kiểm soát.

**“Một khi hash đã bị lộ, tăng Argon2id cost sẽ làm attacker không biết mật khẩu nữa.”** Sai nếu plaintext đã được đoán/lộ; cần đổi bí mật và ứng phó sự cố.

## 29. Checklist triển khai Database access control

- [ ] Phân loại dữ liệu profile, credential verifier, reset challenge, token, pepper và audit; ghi độ nhạy rõ.
- [ ] Xác định **ai thực sự cần đọc password verifier**; không grant cho profile/analytics/notification.
- [ ] Dùng principal/role riêng theo service và môi trường; không chia sẻ superuser hoặc schema owner cho runtime.
- [ ] Tách schema owner, migration, runtime và break-glass privilege.
- [ ] Chỉ cấp quyền schema/bảng/cột cần thiết; kiểm tra quyền `PUBLIC`, membership và default privileges.
- [ ] Không để view/function/`SECURITY DEFINER` mở đường đọc/sửa credential ngoài policy.
- [ ] Có test dưới **login role thật**, không chỉ nhóm quyền hoặc superuser.
- [ ] Dùng query parameterized, application authorization và tenant context đáng tin.
- [ ] Nếu có RLS, kiểm tra owner/BYPASSRLS, pooled connection và dữ liệu cross-tenant.
- [ ] Giới hạn network, dùng DB TLS có xác minh server identity và secret/workload identity được quản trị.
- [ ] Có quy trình rotate DB credentials và kiểm soát quyền debug/console của nhân viên.
- [ ] Bảo vệ backup/restore, snapshot, replica và IAM; không đưa credential thật sang dev tùy tiện.
- [ ] Lọc password verifier, token, reset digest khỏi CDC, ETL, analytics và reporting không cần chúng.
- [ ] Không lưu password plaintext, pepper hoặc reset token thô trong bảng credential hay log.
- [ ] Password hashing dùng Argon2id/scrypt/bcrypt/PBKDF2 được phê duyệt, salt riêng và work factor đã benchmark.
- [ ] Lưu đầy đủ scheme, version, cost, salt và Unicode policy để verify record cũ.
- [ ] Giới hạn format/cost khi đọc verifier và rate limit trước KDF để giảm DoS.
- [ ] Khi rehash, chỉ tính từ password hợp lệ vừa verify và dùng CAS trên verifier/auth version.
- [ ] Đổi/reset password có transaction, token một lần, session revocation và xử lý lỗi đáng tin.
- [ ] Audit role changes, read/export bất thường và credential writes, nhưng **không log full verifier/password/token**.
- [ ] Có cảnh báo khi quyền truy cập mới được cấp hoặc bản sao credential xuất hiện ngoài phạm vi.
- [ ] Có playbook khi credential table bị đọc/sửa trái phép, gồm khôi phục, revoke và thông báo phù hợp.
- [ ] Kiểm tra lại quyền sau migration, nâng DB version, thay service và thay data pipeline.

## 30. Câu hỏi tự kiểm tra

1. **Tại sao password hash đã có salt và Argon2id vẫn phải giới hạn người đọc DB?** Vì hash bị sao chép vẫn cho phép thử đoán offline; KDF chỉ tăng chi phí.
2. **Dịch vụ profile có cần `SELECT password_verifier` không?** Thông thường không; nó chỉ cần trường profile được ủy quyền.
3. **Khác biệt giữa quyền DB và quyền nghiệp vụ là gì?** Quyền DB cho phép role thực hiện thao tác trên object; backend vẫn phải xác minh người dùng có quyền yêu cầu thao tác.
4. **Vì sao không dùng superuser làm tài khoản kết nối cho auth runtime?** Nó có đặc quyền quá rộng; xâm nhập service có thể ảnh hưởng mọi dữ liệu/schema.
5. **Tại sao `REVOKE SELECT` không đủ nếu role còn thuộc nhóm `read_all`?** Vì quyền có thể được kế thừa qua nhóm khác.
6. **Nếu attacker chỉ có `UPDATE password_verifier` nhưng không đọc password gốc, họ có thể làm gì?** Có thể ghi verifier của password attacker biết và chiếm account nếu không có kiểm soát bổ sung.
7. **Database encryption at rest có ngăn SQL SELECT hợp lệ không?** Không; DB thường trả plaintext dữ liệu logic cho role được phép.
8. **Vì sao backup và read replica cần bảo vệ như primary credential DB?** Chúng có thể chứa cùng các password verifier nhạy cảm.
9. **Tại sao CDC/ETL cần lọc dữ liệu từ nguồn?** Để verifier không bị nhân bản vào warehouse hoặc hệ thống có quyền rộng hơn.
10. **RLS có tự bảo vệ được nếu role có thể tùy ý đặt tenant context?** Không; tenant context phải đáng tin và role đặc quyền có thể bypass tùy cấu hình.
11. **CAS trong rehash giải quyết vấn đề gì?** Ngăn request login chậm ghi đè password vừa đổi/reset.
12. **Rehash password có tự buộc mọi session logout không?** Không mặc định; session revocation cần auth version hoặc cơ chế riêng.
13. **Pepper nên lưu cùng DB verifier hay ngoài DB?** Nếu dùng pepper, nên quản lý tách ngoài DB với quyền, key lifecycle và rotation riêng.
14. **Làm sao xác minh profile role thật sự không đọc được verifier?** Test kết nối bằng đúng login principal/nhóm quyền thực, thử SELECT và kiểm tra cả view/function/inheritance.
15. **SQL injection được giải quyết chỉ bằng least privilege không?** Không; phải dùng parameter binding, authorization, validation và phân quyền cùng nhau.
16. **Nếu database hash bị trích xuất, tăng cost sau đó có vô hiệu hóa password plaintext đã bị attacker biết không?** Không; cần đổi bí mật và ứng phó với session/MFA/compromise.

**Ghi nhớ:** **Database access control** bảo vệ password verifier bằng **phân tách service và đặc quyền tối thiểu**, hạn chế cả quyền **đọc lẫn sửa**, và kiểm soát các bản sao qua **backup, replica, CDC và log**. Password hash dùng **Argon2id, bcrypt, scrypt hoặc PBKDF2 với salt và cost phù hợp** vẫn là dữ liệu nhạy cảm vì có thể bị dò offline khi lộ. Hãy tách owner/migration/runtime, dùng SQL parameterized, kiểm thử grant thật, quản lý secret kết nối, thiết kế CAS cho nâng cấp hash và có audit/ứng phó sự cố. **Mật mã đúng, phân quyền đúng và luồng xác thực đúng phải hoạt động cùng nhau**.
