# Test lỗi database: kiểm thử an toàn luồng password authentication khi database gặp sự cố

## 1. Vì sao lỗi database là một phần của kiểm thử password hashing?

Một người học gửi yêu cầu đăng nhập với mật khẩu đúng. Ứng dụng tra cứu credential thành công, xác minh bằng Argon2id thành công, nhưng database mất kết nối ngay trước khi ứng dụng kiểm tra phiên bản credential mới nhất. Nếu hệ thống vẫn cấp session dựa trên dữ liệu vừa đọc, password đã bị reset hoặc thu hồi có thể tiếp tục được chấp nhận.

Một tình huống khác xảy ra khi người dùng đặt lại mật khẩu. Server xác minh reset token, ghi password hash mới, nhưng kết nối bị ngắt khi commit. Client nhận lỗi và thử lại. Nếu server không biết transaction đã commit hay chưa, có thể tiêu thụ token hai lần, gửi thông báo lặp hoặc ghi đè một credential khác.

Database failure trong hệ thống password authentication có thể làm sai **tính toàn vẹn credential**, **tính nhất quán của trạng thái xác thực**, **khả năng thu hồi session** và **tính bí mật của password** nếu exception hoặc SQL parameters bị ghi log. Vì vậy, functional testing phải kiểm tra hành vi ở từng điểm lỗi, không chỉ xác nhận API trả HTTP 500.

Bài **“Test lỗi database”** thuộc chương **Kiểm thử chức năng** của mô-đun **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING**. Mô-đun tập trung vào lưu và xác minh mật khẩu an toàn trước nguy cơ dò đoán ngoại tuyến; phân biệt password hashing với mã hóa thông thường; so sánh Argon2id, bcrypt, scrypt và PBKDF2; thực hành salt, điều chỉnh work factor, nâng cấp hash và bảo vệ luồng đăng nhập.

Sau bài này, bạn có thể:

1. Phân loại lỗi kết nối, timeout, deadlock, serialization, constraint, replica lag và kết quả commit không rõ ràng.
2. Xác định transaction boundary hợp lý khi KDF tốn CPU/RAM.
3. Kiểm tra registration, login, password change/reset, rehash-on-login và session khi database lỗi.
4. Chứng minh hệ thống không cấp quyền khi không thể xác minh trạng thái credential hiện hành.
5. Kiểm thử race giữa rehash và password reset bằng compare-and-swap (CAS).
6. Thiết kế retry có giới hạn, idempotency và transactional outbox.
7. Kiểm tra log/telemetry không làm lộ password, verifier, token hoặc SQL bind values.

**Nguyên tắc chính:** khi database không cung cấp đủ bằng chứng để xác minh credential hoặc trạng thái thu hồi, hệ thống phải từ chối xác thực một cách có kiểm soát. Không dùng cache stale, bỏ pepper, bỏ MFA hoặc chấp nhận password chưa được verify để giữ availability.

## 2. Phạm vi lỗi database trong một luồng xác thực

Một request login thường thực hiện nhiều thao tác:

1. Tra cứu định danh account.
2. Đọc password verifier, scheme, input policy và credential version.
3. Verify password bằng KDF.
4. Có thể cập nhật verifier mới nếu cần rehash.
5. Kiểm tra trạng thái account, secret version, MFA và risk.
6. Tạo session/refresh token hoặc ghi trạng thái đăng nhập.
7. Ghi audit event.

Database có thể lỗi ở bất kỳ bước nào. Một lần verify KDF thành công **không đồng nghĩa** toàn bộ luồng đăng nhập đã hoàn tất. Tương tự, lỗi ghi rehash không tự động có nghĩa password sai; đó là một lỗi bảo trì credential cần được xử lý riêng.

| Thao tác | Dữ liệu quan trọng | Rủi ro nếu DB lỗi |
| --- | --- | --- |
| Account lookup | account ID, account state | Không biết account hoặc trạng thái hiện tại |
| Read verifier | PHC/MCF, salt, cost, input policy | Không thể verify đúng format lịch sử |
| Login version check | secret version, hash revision | Có thể chấp nhận password vừa bị thu hồi |
| Rehash update | verifier mới, revision, pepper key ID | Ghi đè password reset hoặc mất cập nhật |
| Registration | account identity, verifier | Tạo account trùng hoặc ghi dở |
| Password change | verifier mới, secret version | Hash mới và trạng thái đổi password không nhất quán |
| Password reset | token state, verifier, reset event | Token dùng hai lần hoặc password update không nguyên tử |
| Session/revocation | session, credential epoch | Session cũ sống lại hoặc cấp session stale |
| Audit/outbox | security event, delivery state | Mất dấu sự kiện hoặc phát event lặp |

## 3. Phân loại database failures

Kiểm thử cần nhận diện **loại lỗi và điểm phát sinh**, vì retry policy và trạng thái dữ liệu khác nhau.

| Loại lỗi | Ví dụ | Hành vi mong muốn |
| --- | --- | --- |
| Connection refused/unavailable | Database restart, network route lỗi | Không xác thực nếu không đọc được credential hiện hành |
| Connection pool exhausted | Tất cả connection đang bận | Admission/timeout có giới hạn; không tạo thêm hàng đợi vô hạn |
| Query timeout | Index thiếu, DB quá tải, lock chờ lâu | Hủy/đóng transaction phù hợp, trả lỗi tạm thời |
| Statement error | SQL sai, column thiếu sau migration | Không retry mù; alert lỗi triển khai |
| Deadlock | Hai transaction khóa row theo thứ tự khác nhau | Rollback transaction bị chọn; retry bounded nếu thao tác an toàn |
| Serialization failure | Snapshot isolation không thể serialize | Retry toàn transaction với giới hạn |
| Constraint violation | Unique account, foreign key, check constraint | Phân loại theo constraint; không lộ account tồn tại |
| Disk full/read-only | Không thể ghi credential hoặc audit | Không giả vờ update thành công |
| Failover/role change | Primary chuyển sang standby | Reconnect có kiểm soát; xác minh consistency trước khi cấp session |
| Replica lag | Replica chưa thấy password reset mới | Không dùng stale credential để cấp quyền |
| Connection dropped during commit | Client không biết transaction đã commit chưa | Xử lý kết quả ambiguous, không retry mù |
| Data corruption/malformed verifier | Hash bị cắt hoặc metadata sai | Fail closed, audit và recovery |
| Migration/schema mismatch | App ghi field chưa tồn tại | Rollout compatibility; không hạ bảo mật để fallback |

### 3.1. Lỗi có thể retry và lỗi không nên retry mù

| Lỗi | Retry? | Điều kiện |
| --- | --- | --- |
| Connection acquisition timeout | Có thể | Có retry budget, jitter, request deadline |
| Deadlock victim | Có thể | Transaction đã rollback; retry toàn transaction có giới hạn |
| Serialization failure | Có thể | Transaction rollback và toàn bộ logic có thể chạy lại an toàn |
| Unique constraint violation | Không retry nguyên xi | Xử lý theo business rule/idempotency |
| Invalid SQL/schema | Không | Cần sửa migration/code |
| Authentication/permission denied ở DB | Không retry liên tục | Cần sửa quyền hoặc secret cấu hình |
| Commit acknowledgment mất | Không retry mù | Kết quả có thể đã commit; cần xác minh operation state |
| Malformed verifier | Không | Không biến thành fallback thuật toán yếu |
| Pepper/KMS unavailable | Không bypass | Khôi phục dependency; không bỏ pepper |

Retry có thể làm sự cố nặng hơn. Một timeout thường không chứng minh database chưa thực hiện câu lệnh. Với thao tác thay đổi credential, cần phân biệt **transaction chắc chắn rollback** và **commit outcome không rõ**.

## 4. Transaction boundary: không giữ transaction trong lúc chạy KDF

Argon2id/scrypt có thể cần nhiều RAM và CPU; bcrypt/PBKDF2 cũng có thể mất đáng kể thời gian. Giữ database transaction hoặc connection trong toàn bộ KDF làm tăng connection occupancy, lock duration và nguy cơ pool exhaustion.

### 4.1. Login flow gợi ý

1. Đọc credential record bằng query ngắn.
2. Lấy verifier và version cần thiết; giải phóng DB connection.
3. Kiểm tra scheme/cost bounds từ registry server.
4. Chạy KDF verify ngoài transaction DB.
5. Nếu password đúng, kiểm tra trạng thái/version hiện hành bằng một thao tác DB ngắn hoặc cơ chế consistency tương đương.
6. Rehash nếu cần bằng CAS transaction ngắn.
7. Chỉ cấp session khi secret version và account state vẫn hợp lệ.

Không giữ row lock trong lúc KDF chạy chỉ để ngăn password reset. Một request có thể mất hàng trăm mili giây hoặc lâu hơn; lock kéo dài làm các thao tác reset/change khác bị chặn và tạo deadlock.

### 4.2. Sơ đồ luồng login và database failure

~~~mermaid
flowchart TD
    A["POST /login"] --> B["Validate input và rate limit"]
    B --> C["Read credential bằng query ngắn"]
    C --> D{"DB read thành công?"}
    D -->|Không| E["Public service error; audit DB failure"]
    D -->|Có| F["Validate profile/cost bounds"]
    F --> G["KDF verify ngoài transaction"]
    G --> H{"Password đúng?"}
    H -->|Không| I["INVALID_CREDENTIALS"]
    H -->|Có| J["Kiểm tra account state và secret version"]
    J --> K{"DB/current version hợp lệ?"}
    K -->|Không hoặc không rõ| E
    K -->|Có| L["Rehash nếu cần, CAS transaction ngắn"]
    L --> M{"CAS/state hợp lệ?"}
    M -->|Không| N["Đọc lại state; không ghi đè reset"]
    M -->|Có hoặc không cần rehash| O["MFA/step-up và session policy"]
    O --> P["Cấp session"]
~~~

Sơ đồ là một mẫu kiến trúc. Một hệ thống có thể gắn session với credential epoch để kiểm tra ở middleware; bất biến cần giữ là **bằng chứng verify từ record cũ không được cấp quyền sau khi secret đã đổi hoặc bị thu hồi**.

### 4.3. Không dùng cache stale làm fallback đăng nhập

Nếu DB unavailable, cache có thể vẫn có verifier gần đây nhưng không biết password vừa được reset, account bị khóa hay credential bị compromise. Chỉ dùng cache nếu kiến trúc có **consistency/revocation guarantee** rõ ràng, chẳng hạn epoch đơn điệu ngoài DB và kiểm tra bắt buộc ở authorization path. Cache TTL ngắn tự nó không chứng minh an toàn.

Nếu không thể chứng minh credential và account state còn hiện hành, trả lỗi tạm thời. Không cấp session dựa trên bản ghi cache stale.

## 5. Test connection failures và connection pool exhaustion

### 5.1. Những điểm cần fault-inject

- Database không thể kết nối ngay từ đầu request.
- Connection pool đã đạt giới hạn.
- Connection bị reset sau khi query bắt đầu.
- Connection bị mất giữa read credential và version check.
- Primary failover trong lúc login.
- Database khôi phục nhưng connection pool vẫn giữ connection hỏng.

### 5.2. Kết quả chức năng cần xác nhận

- Không có session/refresh token được phát hành nếu credential hoặc state không thể xác minh.
- Không chuyển sang xác minh bằng hash cũ trong cache không có revocation guarantee.
- Không biến DB outage thành lỗi mật khẩu sai trong audit nội bộ.
- Public response không chứa hostname, database name, SQL, stack trace hoặc credentials.
- Retry có giới hạn và tuân theo request deadline.
- KDF không chạy trước khi admission/rate limit đã được áp dụng; khi DB read thất bại, không chạy KDF vô ích.
- Connection được trả về pool hoặc loại bỏ nếu đã hỏng; không giữ transaction mở.

### 5.3. Connection pool là tài nguyên có giới hạn

Giả sử mỗi instance có pool 20 connections và autoscaler tạo 30 instances. Database có thể nhận tối đa khoảng 600 connections từ application tier, chưa tính admin, migration, background jobs và monitoring. Tăng replicas mà không điều chỉnh pool có thể khiến DB sập trước KDF tier.

Test cần mô phỏng:

1. Pool hết connection.
2. Một nhóm query chậm giữ connection.
3. Request login bị timeout khi chờ pool.
4. Connection được thu hồi sau khi request bị hủy.
5. Sau khi DB phục hồi, pool tái kết nối và service trở lại trạng thái bình thường.

Không tăng pool size để che query chậm mà không đo giới hạn database.

## 6. Test query timeout, statement timeout và lock wait

Timeout có thể xảy ra khi đọc credential, kiểm tra version, ghi rehash hoặc tiêu thụ reset token.

### 6.1. Phân biệt các loại timeout

| Timeout | Ý nghĩa | Kiểm tra |
| --- | --- | --- |
| Pool acquisition | Không lấy được connection trong thời gian cho phép | Request bị từ chối/timeout trước khi query |
| Connect timeout | Không thiết lập được kết nối DB | Không chạy query hoặc KDF |
| Statement timeout | Query vượt thời gian thực thi | Transaction ở trạng thái lỗi/rollback theo DB |
| Lock timeout | Chờ row/table lock quá lâu | Không tiếp tục update credential khi lock chưa có |
| Idle-in-transaction timeout | Transaction bị bỏ mở | Cleanup và không giữ session/lock |
| Request deadline | Toàn request hết thời gian | Không cấp session sau deadline nếu state chưa xác nhận |

### 6.2. Kiểm thử trạng thái transaction sau timeout

Sau khi statement timeout:

- Kiểm tra transaction đã rollback hoặc được rollback rõ ràng trước khi tái sử dụng connection.
- Không chạy câu lệnh tiếp theo trên transaction đã aborted.
- Không giả định câu lệnh update đã thành công chỉ vì ứng dụng đã gửi query.
- Kiểm tra không còn row lock hoặc connection bị giữ bất thường.
- Xác nhận password verifier không bị ghi một phần.

Mỗi DB driver có hành vi khác nhau; test phải dùng driver/version production dự kiến, không chỉ mock exception.

## 7. Deadlock và serialization failure

### 7.1. Deadlock có thể xuất hiện ở đâu?

Một transaction reset password có thể khóa row reset token rồi khóa credential; một transaction khác khóa credential trước rồi cập nhật reset token. Nếu thứ tự lock khác nhau, hai transaction có thể chờ nhau.

Giảm rủi ro:

- Chuẩn hóa thứ tự truy cập/khóa các bảng.
- Giữ transaction ngắn.
- Không gọi KDF, KMS hoặc email provider bên trong transaction.
- Dùng index để tránh lock phạm vi lớn ngoài dự kiến.
- Có retry bounded cho deadlock victim sau khi transaction đã rollback.

### 7.2. Retry toàn transaction, không retry riêng câu lệnh

Serialization failure có nghĩa transaction không thể được xem như đã chạy thành công theo isolation level. Retry thường phải chạy lại **toàn bộ transaction logic** với dữ liệu mới. Không chỉ chạy lại câu lệnh cuối vì quyết định trước đó có thể đã dựa trên snapshot không còn hợp lệ.

Với password reset, token validity, account version và update verifier phải được đánh giá lại trong transaction retry. Không dùng kết quả cũ để bỏ qua kiểm tra one-time token.

### 7.3. Retry budget

~~~text
max_attempts = 2 hoặc 3
backoff = exponential + jitter
deadline = request deadline còn lại
retryable = deadlock victim / serialization failure / một số lỗi kết nối đã biết
non_retryable = invalid SQL / permission / constraint không được xử lý
ambiguous_commit = reconcile operation state, không retry mù
~~~

Các con số là ví dụ, phải benchmark và đặt theo SLO. Retry budget của một request phải tính cả retry ở driver, ORM, proxy và service layer; nhiều tầng cùng retry có thể nhân số lần truy vấn.

## 8. Constraint violations và race conditions

Database constraints là lớp bảo vệ tính toàn vẹn cuối cùng. Ứng dụng có thể kiểm tra trước nhưng vẫn phải xử lý race khi hai request đồng thời ghi cùng dữ liệu.

### 8.1. Registration trùng định danh

Hai request đăng ký cùng email có thể cùng vượt qua pre-check rồi cùng insert. Unique constraint chỉ cho một request thành công.

Kiểm thử cần xác nhận:

- Chỉ có một account được tạo.
- Request còn lại không tạo credential orphan.
- Password hash không bị ghi vào account khác.
- Public response tuân theo policy chống account enumeration.
- Audit ghi reason code nội bộ, không ghi password hoặc verifier.

Không dựa riêng vào SELECT trước INSERT để đảm bảo uniqueness.

### 8.2. Constraint failure không phải lỗi hệ thống chung

| Constraint | Ý nghĩa có thể gặp | Cách xử lý |
| --- | --- | --- |
| Unique login identifier | Account/identifier đã được dùng | Business response theo policy |
| Foreign key | Account/credential/reset token không còn hợp lệ | Rollback và kiểm tra race |
| Check constraint | Version/cost/field không hợp lệ | Đây thường là bug hoặc dữ liệu bất thường; alert |
| Not-null | Thiếu field bắt buộc | Lỗi code/schema; không retry |
| Unique idempotency key | Operation đã được xử lý hoặc đang xử lý | Tra cứu operation state |

Không bắt mọi IntegrityError rồi trả “email đã tồn tại”; làm vậy có thể che corruption hoặc lỗi constraint khác.

### 8.3. SQLSTATE/vendor code

Ứng dụng nên map lỗi theo mã SQLSTATE hoặc error code của driver/DB vendor, không phân tích chuỗi message tự do. Tên exception và code cụ thể thay đổi theo driver. Log chỉ ghi category/code đã allowlist; không ghi full SQL statement có bind values.

## 9. CAS: bảo vệ rehash khỏi password reset đồng thời

Một request login đọc verifier cũ và xác minh thành công. Trong lúc đó, request reset đổi password và tăng secret version. Nếu login request sau đó update chỉ theo account ID, hash cũ có thể ghi đè hash mới.

### 9.1. Race minh họa

~~~text
T1: Login A đọc verifier V1, secret_version=7, hash_revision=20.
T2: Login A verify password cũ thành công.
T3: Reset B ghi verifier V2, secret_version=8, hash_revision=21.
T4: Login A rehash password cũ và UPDATE theo account_id.
T5: Verifier V1-derived có thể ghi đè V2 nếu không có CAS.
~~~

### 9.2. Update có điều kiện

~~~sql
UPDATE password_credentials
SET verifier = :new_verifier,
    scheme_id = :new_scheme,
    input_policy_version = :new_input_policy,
    pepper_key_id = :new_pepper_key_id,
    hash_revision = hash_revision + 1,
    hash_updated_at = :now
WHERE account_id = :account_id
  AND verifier = :previous_verifier
  AND hash_revision = :observed_hash_revision
  AND password_secret_version = :observed_secret_version
  AND must_reset_password = FALSE
RETURNING hash_revision, password_secret_version;
~~~

Nếu không có hàng được cập nhật, không retry bằng câu lệnh không điều kiện. Đọc lại trạng thái từ nguồn có consistency phù hợp; nếu password secret đã thay, kết quả verify trước đó không còn đủ để cấp session.

### 9.3. DB failure trong CAS

| Kết quả CAS | Diễn giải | Hành vi |
| --- | --- | --- |
| Một hàng cập nhật | Rehash đã ghi thành công | Tiếp tục kiểm tra account/MFA/session policy |
| Không hàng nào | Có concurrent update hoặc điều kiện không còn đúng | Đọc lại state; không ghi đè |
| Deadlock/serialization | Transaction bị rollback | Retry bounded nếu request deadline cho phép |
| Connection lost trước commit | Có thể rollback hoặc chưa rõ | Xác minh operation state |
| Commit acknowledgment mất | Có thể đã commit | Không lặp update mù; đọc revision/operation state |
| DB unavailable khi kiểm tra version | Không biết credential hiện hành | Không cấp session dựa trên snapshot cũ |

Rehash chỉ thay verifier, salt/cost và hash revision; không đổi password_changed_at hoặc password_secret_version nếu người dùng không đổi secret.

## 10. Password change/reset: cập nhật nguyên tử

Password change/reset phải cập nhật các trạng thái liên quan theo một transaction hoặc cơ chế nhất quán tương đương:

- Verifier mới với salt mới.
- Scheme/input policy/pepper key ID mới.
- password_secret_version tăng.
- hash_revision tăng.
- password_changed_at và hash_updated_at.
- Reset token được đánh dấu đã dùng hoặc bị thu hồi.
- Sự kiện bảo mật/outbox tương ứng.

### 10.1. Transaction mẫu

~~~sql
BEGIN;

-- Token phải còn hạn, đúng purpose và chưa được tiêu thụ.
UPDATE password_reset_tokens
SET used_at = :now
WHERE token_id = :token_id
  AND account_id = :account_id
  AND purpose = 'password_reset'
  AND used_at IS NULL
  AND revoked_at IS NULL
  AND expires_at > :now
RETURNING token_id;

-- Chỉ tiếp tục nếu đúng một token được tiêu thụ.
UPDATE password_credentials
SET verifier = :new_verifier,
    scheme_id = :scheme_id,
    input_policy_version = :input_policy,
    pepper_key_id = :pepper_key_id,
    password_secret_version = password_secret_version + 1,
    hash_revision = hash_revision + 1,
    password_changed_at = :now,
    hash_updated_at = :now,
    must_reset_password = FALSE
WHERE account_id = :account_id
  AND password_secret_version = :expected_secret_version
RETURNING password_secret_version;

-- Ghi outbox event trong cùng transaction.
INSERT INTO auth_outbox (event_id, event_type, account_id, created_at)
VALUES (:event_id, 'password.reset.completed', :account_id, :now);

COMMIT;
~~~

Đây là SQL minh họa; ứng dụng phải kiểm tra số hàng trả về ở **mọi bước**. Nếu token update hoặc credential update không trả đúng một hàng, rollback toàn transaction. Cần xác thực quyền sử dụng token và ràng buộc account/purpose trước khi commit.

### 10.2. KDF ở ngoài transaction

Hash password mới bằng KDF trước khi mở transaction, sau khi request đã vượt qua kiểm tra quyền và policy cần thiết. Việc này tránh giữ lock trong lúc KDF chạy. Tuy nhiên, transaction phải kiểm tra lại token và expected secret version; nếu trạng thái thay đổi trong lúc hash, rollback và bỏ verifier vừa tạo.

Không lưu plaintext password vào DB hoặc outbox. Nếu transaction rollback, verifier mới chưa được sử dụng và có thể bỏ; không cần queue password để thử lại sau.

### 10.3. Reset token đồng thời

Hai request cùng dùng một token phải không thể cùng tiêu thụ thành công. Conditional update với điều kiện used_at IS NULL và transaction giúp chỉ một request thắng. Request còn lại thấy 0 row hoặc conflict và trả public error trung lập.

Không dựa vào kiểm tra token ở cache rồi mới update DB không điều kiện. Cache có thể stale và hai request có thể cùng thấy token chưa dùng.

## 11. Ambiguous commit và idempotency

Đây là lỗi đặc biệt quan trọng: ứng dụng gửi COMMIT, database commit thành công, nhưng kết nối bị đứt trước khi client nhận được acknowledgment. Ứng dụng không thể kết luận transaction đã rollback.

### 11.1. Vì sao retry mù nguy hiểm?

Nếu client gửi lại password reset:

- Reset token có thể đã được dùng.
- Verifier mới có thể đã được lưu.
- password_secret_version có thể đã tăng.
- Outbox event có thể đã được tạo.
- Notification có thể đã được gửi hoặc đang chờ worker.

Retry mù có thể tạo event trùng, trả lỗi dù thao tác đã thành công hoặc ghi đè một lần đổi password mới hơn.

### 11.2. Operation ID/idempotency key

Với thao tác nhạy cảm, có thể dùng operation ID ngẫu nhiên, duy nhất và được ràng buộc với account/action. Lưu operation state trong cùng transaction:

~~~sql
CREATE TABLE auth_operations (
    operation_id UUID PRIMARY KEY,
    account_id UUID NOT NULL,
    operation_type TEXT NOT NULL,
    result_code TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL,
    completed_at TIMESTAMPTZ NULL
);
~~~

Schema chỉ minh họa. Không lưu password hoặc reset token rõ trong operation record. Nếu operation ID do client cung cấp, cần xác thực định dạng/entropy và ràng buộc nó với đúng account, action và request context.

Sau commit acknowledgment bị mất, server có thể đọc operation state bằng ID để biết thao tác đã hoàn tất hay chưa. Nếu không thể xác minh kết quả vì DB vẫn unavailable, trả trạng thái chưa xác định/tạm thời và không tự thực hiện lại mutation.

### 11.3. Không nhầm idempotency với cho phép dùng token nhiều lần

Idempotency cho phép cùng một operation được nhận diện và trả lại kết quả đã ghi; nó không có nghĩa reset token được tiêu thụ nhiều lần hoặc password change được áp dụng lại. One-time token vẫn chỉ có một lần chuyển trạng thái hợp lệ.

## 12. Transactional outbox và side effects

Password reset thường cần phát sự kiện để:

- Thu hồi session/refresh token.
- Gửi email thông báo đổi mật khẩu.
- Ghi audit.
- Cập nhật cache/authorization epoch.

Nếu DB commit thành công nhưng publish message thất bại, các dịch vụ khác có thể không biết password đã đổi. Nếu publish trước commit rồi transaction rollback, event có thể báo một thay đổi chưa từng xảy ra.

Transactional outbox ghi event metadata trong cùng transaction với credential update; worker gửi sau commit. Consumer cần idempotent theo event ID vì message có thể được gửi lại.

**Không đưa password, verifier, reset token, OTP hoặc pepper vào payload outbox.** Chỉ đưa account reference, event ID, event type, version và timestamp cần thiết.

### 12.1. Outbox worker gặp database failure

- Nếu đọc outbox thất bại, không tự tạo event thay thế bằng dữ liệu phỏng đoán.
- Nếu publish thành công nhưng đánh dấu delivered thất bại, event có thể được gửi lại; consumer phải deduplicate.
- Nếu transaction đánh dấu delivered commit nhưng acknowledgment mất, đọc lại state theo event ID.
- Không xóa event ngay khi gửi nếu retention/audit policy cần giữ.

## 13. Database errors và public error messages

Client không nên nhận hostname, tên schema, SQL, stack trace, tên bảng credential hoặc raw driver exception.

| Internal reason | Public behavior thường phù hợp |
| --- | --- |
| Connection unavailable | HTTP 503 SERVICE_TEMPORARILY_UNAVAILABLE |
| Pool/queue capacity exhausted | HTTP 429 hoặc 503 theo API policy |
| Query timeout | Lỗi tạm thời, không nói password sai |
| Deadlock/serialization retry exhausted | Lỗi tạm thời |
| Malformed verifier | Response không tiết lộ account/format; audit nội bộ và recovery |
| Unique registration conflict | Response theo chính sách đăng ký chống enumeration |
| Reset token invalid/used/expired | Thông điệp chung “liên kết không hợp lệ hoặc đã hết hạn” |
| Ambiguous commit | Không khẳng định thất bại/thành công nếu chưa xác minh |

### 13.1. Không gộp mọi DB error thành wrong password

Nếu DB unavailable mà API trả lỗi INVALID_CREDENTIALS, người dùng có thể đổi password không cần thiết và support khó phân biệt outage. Audit nội bộ phải phân biệt db_unavailable, query_timeout, deadlock_retry_exhausted, ambiguous_commit và password_mismatch.

Ở pha chưa xác thực, không tiết lộ account tồn tại hoặc trạng thái credential. Public message có thể trung lập nhưng trạng thái tạm thời phải phản ánh khả năng dịch vụ xử lý request.

### 13.2. Không log dữ liệu xác thực

Không ghi:

- Password ứng viên, password mới, password confirmation.
- PHC/MCF verifier, salt+digest bundle hoặc hash lịch sử đầy đủ.
- Reset token, OTP/TOTP, recovery code, session cookie, Authorization header.
- Pepper, KMS credentials hoặc secret path chứa thông tin nhạy cảm.
- SQL bind values hoặc toàn bộ request body.

Log theo allowlist: request ID do server tạo, operation ID, event type, SQLSTATE/category, query name đã định danh, duration bucket, retry count, app version và kết quả transaction. Không dùng email hoặc account ID làm metrics label.

## 14. Retry policy và circuit breaker

### 14.1. Retry có giới hạn

Một retry policy cần:

- Chỉ retry các lỗi đã phân loại là transient.
- Giới hạn số lần và tổng thời gian.
- Exponential backoff có jitter.
- Tôn trọng request deadline.
- Không retry đồng thời ở mọi tầng mà không có budget chung.
- Không retry KDF chỉ vì DB query thất bại sau KDF.
- Không retry mutation khi commit outcome chưa rõ.

### 14.2. Circuit breaker

Khi DB liên tục lỗi, circuit breaker có thể tạm ngăn request mới gọi dependency để tránh tạo thêm connection storm. Trong trạng thái open/half-open:

- Login không được bypass database nếu cần kiểm tra credential/current version.
- Không xác minh bằng stale cache trừ khi consistency contract cho phép rõ ràng.
- Chỉ một lượng nhỏ probe được đi qua ở half-open.
- Circuit breaker không thay health monitoring hoặc database recovery.

### 14.3. Retry KDF và retry DB là hai việc khác nhau

Nếu password verify thành công nhưng rehash DB update deadlock, có thể retry **transaction CAS** sau rollback mà không cần chạy lại KDF. Giữ verifier mới trong memory của request trong thời gian retry có giới hạn; không ghi password vào queue. Nếu request deadline hết hoặc trạng thái credential không còn xác minh được, dừng và không cấp session stale.

## 15. Test database failures theo từng luồng nghiệp vụ

### 15.1. Login

- DB unavailable trước account lookup: không chạy KDF, không cấp session.
- DB timeout khi đọc credential: không dùng verifier cache stale.
- DB unavailable sau KDF verify nhưng trước current-version check: không cấp session nếu không có nguồn consistency khác đã được chứng minh.
- DB lỗi khi rehash: không ghi đè hash; quyết định cấp session chỉ sau khi trạng thái credential hiện hành được xác minh.
- Replica lag sau password reset: password cũ không được chấp nhận.

### 15.2. Registration

- DB unavailable trước insert: không tạo account/credential một phần.
- Unique conflict: chỉ một account được tạo; response tuân policy enumeration.
- Commit acknowledgment mất: reconcile bằng operation ID/unique identity; không tạo account thứ hai.
- Hash đã tạo nhưng transaction rollback: verifier không bị lưu vào account khác; không log password.

### 15.3. Password change/reset

- DB lỗi trước token consume: token vẫn chưa bị dùng.
- DB lỗi sau token update nhưng trước credential update: transaction rollback cả hai.
- DB lỗi sau credential update nhưng trước outbox insert: transaction rollback cả ba.
- Commit acknowledgment mất: kiểm tra operation state; không consume token lần nữa.
- Hai request reset cùng token: chỉ một request thành công.
- Password change cạnh tranh với rehash: rehash CAS không ghi đè password mới.

### 15.4. Session/revocation

- DB lỗi khi ghi session: không trả success nếu session không được tạo theo contract.
- DB lỗi khi revoke session sau password reset: không mở lại session cũ; dùng epoch/revocation mechanism đáng tin.
- Outbox publish lặp: consumer deduplicate theo event ID.
- Session store unavailable: không fallback sang session không được xác minh.

## 16. Fault injection và test harness

Functional tests cần chạy với database engine/driver gần production. Mock có thể xác minh mapping exception, nhưng không tái tạo đầy đủ lock, isolation, commit ambiguity, failover hoặc pool behavior.

### 16.1. Các điểm tiêm lỗi

| Điểm | Cách mô phỏng | Điều cần quan sát |
| --- | --- | --- |
| Trước connect | Chặn route/port hoặc tắt DB test | Không có query/KDF/session |
| Pool acquisition | Chiếm hết connection test | Timeout có giới hạn, pool không rò |
| Trước query | Proxy trả lỗi kết nối | Transaction cleanup |
| Trong query | Statement delay/kill connection | Timeout/rollback |
| Sau read trước KDF | Ngắt DB rồi chạy test flow | Không dùng stale state để cấp session |
| Sau verify trước CAS | Inject DB unavailable | Không ghi hash và không cấp session stale |
| Sau UPDATE trước COMMIT | Kill connection/rollback transaction | Mutation không tồn tại nếu rollback được xác nhận |
| Trong COMMIT acknowledgment | Proxy drop response | Kết quả ambiguous được reconcile |
| Trong outbox publish | Broker unavailable | Outbox còn pending, không mất event |
| Sau publish trước mark delivered | Worker crash | Duplicate event được consumer xử lý idempotent |
| Replica lag | Delay replication | Stale credential bị phát hiện |
| Failover | Promote standby trong test | Reconnect và consistency được xác minh |

Không dùng fault injection trên production khi chưa có kế hoạch, phạm vi và quyền phù hợp. Dùng database riêng, account synthetic và giới hạn tải.

### 16.2. Kiểm tra transaction rollback

Với test password reset, tạo fixture account và token synthetic. Tiêm lỗi sau từng câu lệnh trong transaction rồi kiểm tra:

1. Verifier cũ vẫn nguyên nếu transaction rollback.
2. Secret version không tăng một phần.
3. Reset token không bị đánh dấu dùng nếu password update không commit.
4. Outbox event không tồn tại nếu credential transaction rollback.
5. Không có email/webhook thật được gửi.

### 16.3. Kiểm tra log và response

Đưa các marker giả vào password, token và test verifier, sau đó xác nhận marker không xuất hiện trong:

- HTTP body/header.
- Application log.
- Database query log.
- APM/tracing span.
- Metrics label.
- Error reporting và dead-letter queue.

Chỉ dùng secret giả. Không dùng password người dùng hoặc hash production làm marker.

## 17. Ví dụ Python: transaction và error mapping

Ví dụ dưới đây là pseudocode theo phong cách DB-API. Tên exception cụ thể cần map theo driver (psycopg, asyncpg, SQLAlchemy hoặc driver khác). Không nên copy nguyên class names giữa các thư viện.

### 17.1. Map DB errors sang category nội bộ

~~~python
from enum import Enum


class DbFailure(Enum):
    UNAVAILABLE = "db_unavailable"
    POOL_EXHAUSTED = "db_pool_exhausted"
    QUERY_TIMEOUT = "db_query_timeout"
    DEADLOCK = "db_deadlock"
    SERIALIZATION = "db_serialization_failure"
    CONSTRAINT = "db_constraint_violation"
    PERMISSION = "db_permission_denied"
    AMBIGUOUS_COMMIT = "db_ambiguous_commit"
    UNKNOWN = "db_unknown_error"


def classify_db_error(exc) -> DbFailure:
    # Pseudocode: production phải dùng SQLSTATE/vendor code
    # và loại exception đã được driver xác định.
    sqlstate = getattr(exc, "sqlstate", None)
    if sqlstate in {"40001"}:
        return DbFailure.SERIALIZATION
    if sqlstate in {"40P01"}:
        return DbFailure.DEADLOCK
    if sqlstate and sqlstate.startswith("23"):
        return DbFailure.CONSTRAINT
    if sqlstate in {"42501"}:
        return DbFailure.PERMISSION
    if isinstance(exc, TimeoutError):
        return DbFailure.QUERY_TIMEOUT
    return DbFailure.UNKNOWN
~~~

Đây là mapping minh họa cho một họ SQLSTATE phổ biến; cần kiểm tra tài liệu DB vendor/driver thực tế. Không phân loại bằng cách tìm từ “timeout” trong chuỗi exception vì message có thể thay đổi theo locale/version.

### 17.2. Transaction ngắn cho CAS rehash

~~~python
def persist_rehash(conn, *, account_id, previous_hash,
                   observed_revision, observed_secret_version,
                   new_hash, new_scheme, now):
    # KDF đã chạy xong trước khi gọi hàm này.
    # Transaction chỉ giữ trong thời gian update ngắn.
    try:
        with conn.transaction():
            row = conn.execute(
                """
                UPDATE password_credentials
                SET verifier = %s,
                    scheme_id = %s,
                    hash_revision = hash_revision + 1,
                    hash_updated_at = %s
                WHERE account_id = %s
                  AND verifier = %s
                  AND hash_revision = %s
                  AND password_secret_version = %s
                  AND must_reset_password = FALSE
                RETURNING hash_revision, password_secret_version
                """,
                (
                    new_hash,
                    new_scheme,
                    now,
                    account_id,
                    previous_hash,
                    observed_revision,
                    observed_secret_version,
                ),
            ).fetchone()
            return row
    except Exception:
        # Caller phân loại exception theo driver.
        # Không log SQL parameters, previous_hash hoặc new_hash.
        raise
~~~

Ví dụ minh họa transaction context manager; API thật của connection/driver có thể khác. previous_hash và new_hash là dữ liệu nhạy cảm: chỉ dùng trong process có quyền, không đưa vào log hoặc exception. Nếu row là None, CAS không thành công; caller phải đọc lại trạng thái và không cấp session dựa trên credential cũ.

### 17.3. Public error mapping

~~~python
from dataclasses import dataclass


@dataclass(frozen=True)
class PublicError:
    status: int
    code: str
    message: str


DB_TEMPORARY = PublicError(
    503,
    "SERVICE_TEMPORARILY_UNAVAILABLE",
    "Dịch vụ tạm thời không thể xử lý yêu cầu. Vui lòng thử lại sau.",
)


def public_error_for_db_failure(reason: DbFailure) -> PublicError:
    # Không trả SQLSTATE, table, host, driver message hoặc stack trace.
    return DB_TEMPORARY
~~~

Trong thực tế, có thể dùng 429 cho admission/rate limit và 503 cho dependency outage. Không dùng cùng một public error để làm mất thông tin nội bộ: audit phải ghi category DB đã phân loại.

## 18. Bộ kiểm thử chức năng database failure

| ID | Kịch bản | Kết quả kỳ vọng |
| --- | --- | --- |
| DBF-01 | Database unavailable trước account lookup | Không chạy KDF, không cấp session |
| DBF-02 | Connection pool exhausted | Timeout bounded, không tạo queue vô hạn |
| DBF-03 | Connection reset khi query credential | Không dùng record thiếu/partial |
| DBF-04 | Query credential timeout | Không xác thực bằng cache stale |
| DBF-05 | DB unavailable sau verify trước version check | Không cấp session nếu chưa chứng minh state hiện hành |
| DBF-06 | Password mismatch khi DB hoạt động | Public invalid credentials, audit mismatch |
| DBF-07 | Verifier malformed | Fail closed, audit corruption, không fallback yếu |
| DBF-08 | KDF cost metadata ngoài allowlist | Không chạy KDF |
| DBF-09 | Deadlock trong CAS rehash | Rollback và retry bounded nếu còn deadline |
| DBF-10 | Serialization failure trong reset | Retry toàn transaction, token semantics giữ nguyên |
| DBF-11 | Unique conflict khi registration đồng thời | Chỉ một account/credential được tạo |
| DBF-12 | Foreign key conflict khi account bị xóa đồng thời | Không tạo credential orphan |
| DBF-13 | Check constraint failure | Không retry mù; alert nội bộ |
| DBF-14 | Password reset token update thành công nhưng credential update lỗi | Toàn transaction rollback |
| DBF-15 | Credential update thành công nhưng outbox insert lỗi | Toàn transaction rollback |
| DBF-16 | Connection mất trước COMMIT | Transaction outcome được xác minh |
| DBF-17 | Commit thành công nhưng acknowledgment mất | Không retry mutation mù; reconcile operation ID |
| DBF-18 | Hai request tiêu thụ cùng reset token | Chỉ một request thành công |
| DBF-19 | Reset token hết hạn trong lúc transaction chờ lock | Token không được tiêu thụ |
| DBF-20 | Rehash chạy đồng thời password reset | CAS không ghi đè verifier mới |
| DBF-21 | CAS update trả 0 row | Đọc lại state; không cấp session stale |
| DBF-22 | DB unavailable khi kiểm tra secret version | Fail closed theo consistency policy |
| DBF-23 | Replica lag sau password change | Password cũ không được chấp nhận |
| DBF-24 | Primary failover trong login | Reconnect và kiểm tra credential hiện hành |
| DBF-25 | Pool tái sử dụng connection đã aborted | Connection được rollback/loại khỏi pool |
| DBF-26 | DB disk full/read-only khi ghi password | Không báo thành công, không tạo session sai |
| DBF-27 | Outbox publish lỗi sau credential commit | Event vẫn pending để xử lý lại |
| DBF-28 | Outbox publish thành công nhưng mark delivered lỗi | Duplicate event được consumer deduplicate |
| DBF-29 | DB lỗi khi ghi session | Không trả session token không có state tương ứng |
| DBF-30 | DB lỗi khi revoke session | Không làm session cũ sống lại; epoch/revocation path được áp dụng |
| DBF-31 | Driver exception chứa SQL bind values | Không rò trong log/response |
| DBF-32 | SQL injection payload ở định danh | Parameterized query, không đổi cấu trúc SQL |
| DBF-33 | Database unavailable trong password reset request | Không khẳng định email đã gửi hoặc token đã tạo |
| DBF-34 | Retry nhiều tầng cùng lúc | Tổng retry nằm trong budget |
| DBF-35 | Request timeout khi đang chờ KDF slot | KDF không bắt đầu hoặc slot được giữ đến khi native work kết thúc |
| DBF-36 | KMS/pepper lỗi đồng thời DB recovery | Không bỏ pepper hoặc cấp login |
| DBF-37 | MFA chưa hoàn tất khi DB session write lỗi | Không cấp full session |
| DBF-38 | Log/trace/metrics trong mọi fault case | Không có password, verifier, pepper, OTP hoặc token |
| DBF-39 | Restore DB snapshot cũ | Credential/session/reset revocation sau backup được replay |
| DBF-40 | DB phục hồi sau outage | Pool, circuit breaker và login flow phục hồi không cần downgrade KDF |

### 18.1. Kiểm tra bất biến dữ liệu

Sau mỗi fault injection, kiểm tra các bất biến:

- Một account không có hai password credential hiện hành trái mô hình.
- Reset token đã dùng không thể dùng lại.
- Password secret version chỉ tăng khi secret thật sự thay đổi.
- Hash revision tăng khi verifier được cập nhật.
- Rehash không sửa password changed timestamp.
- Password reset và credential update cùng commit hoặc cùng rollback.
- Không có session được tạo từ credential version cũ.
- Không có outbox event giả cho transaction đã rollback.
- Không có plaintext password/verifier/token trong log hoặc test artifacts.

## 19. Case study: database rớt kết nối ngay sau khi verify password

Một hệ thống đang dùng Argon2id. Người dùng nhập password đúng. Auth service đọc verifier từ primary, giải phóng connection và chạy verify thành công. Ngay sau đó, database failover; request không thể kiểm tra password secret version hiện tại.

### 19.1. Cách xử lý sai

~~~python
# PHẢN VÍ DỤ — không dùng.
if hasher.verify(stored_hash, candidate_password):
    try:
        check_current_secret_version(account_id)
    except DatabaseError:
        pass  # DB đang lỗi, cứ cho đăng nhập
    return create_session(account_id)
~~~

Cách này cho phép kết quả verify trên một snapshot cũ trở thành bằng chứng đủ để cấp session. Nếu password vừa bị reset/thu hồi, password cũ có thể được chấp nhận.

### 19.2. Hành vi đúng

1. Ghi nhận password verification đã thành công trong memory của request, không ghi password vào log.
2. Thử kiểm tra state/version bằng nguồn consistency đã được thiết kế.
3. Nếu DB không thể cung cấp state và không có epoch/revocation service độc lập đủ tin cậy, dừng login.
4. Trả thông báo tạm thời, không nói “password sai”.
5. Audit credential_state_unavailable hoặc category tương ứng.
6. Không tạo session, refresh token hoặc pre-auth grant có quyền vượt policy.
7. Khi DB phục hồi, người dùng có thể thử lại; request cũ không được tiếp tục tự động cấp session.

### 19.3. Câu hỏi phân tích

1. Vì sao password verify thành công không đủ để cấp session nếu database lỗi trước version check?
2. Vì sao KDF nên chạy ngoài DB transaction?
3. Khác biệt giữa deadlock victim và ambiguous commit là gì?
4. Tại sao serialization failure cần retry toàn transaction?
5. Vì sao unique constraint vẫn cần dù đã có pre-check account?
6. CAS bảo vệ rehash khỏi password reset như thế nào?
7. Reset token consume và verifier update phải có quan hệ transaction ra sao?
8. Vì sao không nên retry password reset mù sau khi mất commit acknowledgment?
9. Transactional outbox giải quyết lỗi publish event nào?
10. Khi DB unavailable, điều kiện nào cho phép dùng credential cache một cách an toàn?

## 20. Runbook và checklist phát hành

### 20.1. Runbook ngắn khi DB lỗi trong auth

1. Xác định phạm vi: login, registration, reset, rehash, session hay outbox.
2. Phân loại lỗi bằng SQLSTATE/vendor code, pool/connection/query/commit stage; không đọc raw secret.
3. Dừng retry không giới hạn và bảo vệ DB bằng pool cap, deadline, circuit breaker.
4. Không dùng stale cache hoặc bỏ pepper/MFA để giữ login availability.
5. Kiểm tra transaction outcome; với ambiguous commit, tra operation ID/state trước khi retry.
6. Kiểm tra credential version, CAS conflict và reset token state.
7. Đối chiếu session/revocation/epoch và outbox delivery.
8. Kiểm tra log/trace/query logs không chứa password, verifier hoặc token.
9. Chạy synthetic smoke tests sau khi DB phục hồi.
10. Mở lại luồng theo từng bước, theo dõi retry, pool wait, login latency và auth errors.

### 20.2. Checklist

- [ ] Có test connection unavailable, pool exhaustion, query timeout và failover.
- [ ] KDF chạy ngoài DB transaction; không giữ connection trong thời gian verify.
- [ ] Không cấp session khi không thể xác minh credential/current secret version theo consistency policy.
- [ ] Không fallback sang cache stale không có revocation guarantee.
- [ ] DB errors được phân loại nội bộ; public response không lộ SQL/host/schema/stack trace.
- [ ] Retry chỉ áp dụng cho lỗi transient đã xác định, có budget, jitter và deadline.
- [ ] Deadlock/serialization retry chạy lại toàn transaction sau rollback.
- [ ] Ambiguous commit được reconcile bằng operation state/idempotency; không retry mutation mù.
- [ ] Registration uniqueness được bảo vệ bằng DB constraint và race tests.
- [ ] Rehash update dùng CAS theo verifier/revision/secret version.
- [ ] Password reset token consume và verifier update có transaction atomic.
- [ ] Password secret version chỉ tăng khi secret thay đổi; hash revision tăng khi verifier thay đổi.
- [ ] Outbox event được ghi cùng transaction; consumer xử lý duplicate idempotently.
- [ ] Không gửi password/token/pepper vào queue, outbox, SQL logs hoặc telemetry.
- [ ] Session/revocation và credential epoch không bị rollback hoặc stale read.
- [ ] DB recovery không làm sống lại reset token, recovery code hoặc session đã thu hồi.
- [ ] Test chạy trên DB engine/driver gần production, có fault injection ở từng transaction boundary.
- [ ] Dùng account/password/hash synthetic; không xuất credential người dùng thật.
- [ ] Metrics/logs không dùng email, password, verifier, token hoặc request ID làm label.
- [ ] Có runbook, SLO, alert và smoke test sau khi dependency phục hồi.

**Điểm cần nhớ:** kiểm thử lỗi database trong password authentication phải chứng minh hệ thống giữ được **tính toàn vẹn credential và tính nhất quán của bằng chứng đăng nhập** qua mọi lỗi kết nối, timeout, deadlock, constraint và commit ambiguity. Chạy KDF ngoài transaction; dùng CAS cho rehash; đổi/reset password và tiêu thụ token nguyên tử; retry có giới hạn; reconcile operation khi kết quả commit chưa rõ. Khi không thể xác minh credential hiện hành, fail closed và trả lỗi tạm thời. Không dùng cache stale, không bỏ pepper/MFA, không log secret và không để database recovery hồi sinh password, reset token hoặc session đã bị thu hồi.

### Tài liệu tham khảo

- OWASP, [Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html) — KDF, salt, work factor, pepper và rehash.
- OWASP, [Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html) — xác thực, session, rate limiting và reauthentication.
- OWASP, [Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html) — reset token, one-time use và password recovery.
- OWASP, [Transaction Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Transaction_Authorization_Cheat_Sheet.html) — xác minh quyền và trạng thái giao dịch nhạy cảm.
- OWASP, [Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html) — dữ liệu không được log, event logging và log protection.
- PostgreSQL, [Explicit Locking](https://www.postgresql.org/docs/current/explicit-locking.html) — row/table locks và deadlocks.
- PostgreSQL, [Transaction Isolation](https://www.postgresql.org/docs/current/transaction-iso.html) — serialization failures và isolation levels.
- PostgreSQL, [Error Codes](https://www.postgresql.org/docs/current/errcodes-appendix.html) — SQLSTATE và phân loại lỗi.
- PostgreSQL, [Transactions](https://www.postgresql.org/docs/current/tutorial-transactions.html) — commit, rollback và transaction boundaries.
- PostgreSQL, [INSERT / ON CONFLICT](https://www.postgresql.org/docs/current/sql-insert.html) — unique conflict và thao tác nguyên tử.
- Python, [PEP 249 — Python Database API Specification](https://peps.python.org/pep-0249/) — DB-API exceptions và transaction behavior.
- Google SRE, [Addressing Cascading Failures](https://sre.google/sre-book/addressing-cascading-failures/) — retry storm, overload và dependency failure.
- NIST, [SP 800-63B — Authentication and Authenticator Management](https://pages.nist.gov/800-63-4/sp800-63b.html) — bảo vệ credential và xác thực.
