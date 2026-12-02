# Session invalidation

**Session invalidation** là quá trình làm cho một phiên đăng nhập hoặc credential token **không còn được chấp nhận** trước khi thời hạn tự nhiên của nó kết thúc. Trong hệ thống xác thực bằng mật khẩu, đây là bước cần thiết sau các sự kiện như đổi/đặt lại mật khẩu, nghi ngờ tài khoản bị chiếm, thu hồi MFA/passkey, khóa tài khoản hoặc thay đổi quyền. Mục tiêu là bảo đảm một người đã có session/token cũ không tiếp tục truy cập chỉ vì họ vẫn giữ cookie, access token hoặc refresh token hợp lệ về mặt chữ ký.

Bài thuộc chương **Account security** của module `SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING`. Module tập trung vào cách lưu và xác minh mật khẩu an toàn trước nguy cơ dò đoán ngoại tuyến, phân biệt password hashing một chiều với mã hóa thông thường, so sánh **Argon2id, bcrypt, scrypt, PBKDF2**, dùng salt riêng, điều chỉnh chi phí, nâng cấp hash và bảo vệ luồng đăng nhập. Password KDF bảo vệ **credential được lưu**; session invalidation bảo vệ **quyền truy cập đã được cấp**. Hai lớp này liên quan chặt chẽ nhưng giải quyết hai giai đoạn khác nhau của vòng đời tài khoản.

> **Nguyên tắc:** đổi password hash không tự động làm mọi session cũ biến mất. Ứng dụng cần một cơ chế thu hồi rõ ràng — server-side session state, credential/session epoch, refresh-token family revocation, denylist hoặc thời hạn token phù hợp — và mọi node phải kiểm tra trạng thái thu hồi với mức nhất quán tương ứng. Không cấp session từ một lần verify password đã trở nên lỗi thời do reset/disable xảy ra đồng thời.

## 1. Password hashing và session invalidation bảo vệ hai thứ khác nhau

Khi người dùng đăng ký hoặc đổi mật khẩu, server dùng password KDF để tạo password hash:

```text
Password người dùng
      |
      v
Argon2id / bcrypt / scrypt / PBKDF2
      + salt ngẫu nhiên riêng
      + cost parameters
      |
      v
Password hash lưu trong credential database
```

Khi đăng nhập thành công, hệ thống thường cấp **session cookie**, **opaque session ID**, **access token** hoặc **refresh token**. Những giá trị này đại diện cho quyền đã được xác thực và có thể tiếp tục được sử dụng sau khi request login kết thúc.

```mermaid
flowchart TD
    A["Nhập password"] --> B["Verify KDF với password record"]
    B -->|Sai/lỗi| C["Từ chối xác thực"]
    B -->|Đúng| D["Kiểm tra account, MFA và credential version"]
    D --> E["Tạo session / token"]
    E --> F["Request tiếp theo dùng session"]
    G["Password reset / account compromise"] --> H["Tăng credential epoch / revoke sessions"]
    H --> I["Session validation kiểm tra trạng thái mới"]
    I -->|Cũ hoặc bị revoke| J["Từ chối và yêu cầu xác thực lại"]
    I -->|Còn hợp lệ| K["Cho phép theo scope/assurance"]
```

**Password hash không phải session token.** Việc thay `password_hash` trong database không thể tự thu hồi một JWT tự chứa đã ký, cũng không xóa cookie đang nằm trong browser. Tương tự, xóa một session trong Redis không thay đổi password hash. Cần liên kết hai vòng đời bằng sự kiện và trạng thái thu hồi.

| Thành phần | Mục tiêu | Ví dụ |
| --- | --- | --- |
| Password KDF | Làm phép đoán password offline tốn kém | Argon2id, bcrypt, scrypt, PBKDF2 |
| Password record | Lưu verifier và metadata | Scheme, salt, cost, tag, text profile |
| Session | Duy trì trạng thái đăng nhập | Opaque session ID, server-side session |
| Access token | Mang quyền truy cập ngắn hạn | JWT hoặc token opaque |
| Refresh token | Xin access token mới | Rotating refresh token |
| Credential version/epoch | Nhận biết credential đã thay đổi | `credential_version=18` |
| Revocation state | Từ chối session/token đã thu hồi | Revoked session row, denylist, session family state |

## 2. Khi nào nên vô hiệu hóa session?

Không phải mọi thay đổi database đều cần đăng xuất toàn bộ thiết bị. Hãy xác định **sự kiện bảo mật**, phạm vi ảnh hưởng và cam kết thu hồi.

| Sự kiện | Phạm vi thu hồi thường được cân nhắc | Lý do |
| --- | --- | --- |
| Người dùng chủ động đổi mật khẩu và xác thực lại | Các session khác; có thể giữ session hiện tại theo policy | Credential cũ có thể đã được chia sẻ hoặc bị lộ |
| Password reset qua email/recovery | Thường thu hồi toàn bộ session cũ | Người reset có thể đang xử lý tài khoản bị chiếm |
| Phát hiện password bị lộ/credential stuffing | Toàn bộ session, refresh token; có thể buộc reset password | Kẻ tấn công có thể đã có phiên tồn tại |
| Tài khoản bị disable/suspend | Toàn bộ session và token có quyền truy cập | Trạng thái account không còn cho phép login |
| Thu hồi MFA/passkey hoặc recovery factor | Session có assurance phụ thuộc factor đó; thường đánh giá toàn bộ session | Một yếu tố đã bị xóa có thể làm giảm mức bảo đảm |
| Thay đổi email/điện thoại recovery | Session nhạy cảm và pending challenge theo policy | Kênh khôi phục tài khoản đã đổi |
| Đổi role/quyền quản trị | Session có scope/claims cũ | Token có thể còn quyền cao đã bị thu hồi |
| Logout trên một thiết bị | Session/family tương ứng | Người dùng muốn đóng một phiên cụ thể |
| Logout everywhere | Tất cả session thuộc tài khoản | Thu hồi toàn bộ trạng thái đăng nhập |
| Rehash cùng password sang cost mới | Thường **không cần** thu hồi mọi session | Cách lưu verifier đổi, bí mật password không đổi |

**Rehash không đồng nghĩa password change.** Nếu user đăng nhập đúng và ứng dụng chuyển bcrypt legacy sang Argon2id với salt mới, password thực tế vẫn như cũ. Việc tăng `password_record_version` để CAS không nhất thiết phải tăng `credential_version` dùng để thu hồi session.

### Chính sách cần được công bố rõ

Ứng dụng nên quyết định và diễn đạt rõ:

- Đổi mật khẩu có đăng xuất thiết bị khác không?
- Password reset có thu hồi cả session hiện tại không?
- Logout một thiết bị có thu hồi refresh-token family của thiết bị đó không?
- Logout everywhere có vô hiệu hóa JWT đã phát hành ngay hay khi token hết hạn?
- Session admin hoặc session đã xác minh MFA có chính sách khác không?

Không có một câu trả lời duy nhất cho mọi sản phẩm. Quan trọng là hành vi phải **nhất quán, có thể kiểm thử và không yếu đi âm thầm khi hệ thống phân tán**.

## 3. Các loại session và giới hạn thu hồi

### Opaque server-side session

Client giữ một ID ngẫu nhiên khó đoán. Server lưu session record ở database hoặc session store:

```text
Cookie: __Host-session=<random-session-secret>

Server-side store:
  session_id_hash
  account_id
  credential_version
  created_at / expires_at
  revoked_at
  auth_level / MFA state
  device metadata
```

Khi request đến, server tra cứu trạng thái session. Logout/revoke có thể đánh dấu record đã thu hồi hoặc xóa nó. Đây là cách dễ diễn đạt **thu hồi tập trung**, nhưng cần bảo vệ session store, xử lý cache và bảo đảm request không tiếp tục dùng session sau khi đã bị revoke.

### JWT access token tự chứa

JWT thường chứa claims như `sub`, `exp`, `iat`, `jti`, `scope`, `credential_version` và được ký. API có thể kiểm tra chữ ký và expiry mà không truy vấn DB. Điều này giúp giảm lookup nhưng **khó thu hồi tức thì** nếu token không tham chiếu trạng thái phía server.

### Refresh token

Refresh token thường sống lâu hơn access token và có khả năng phát hành token mới. Nếu refresh token bị đánh cắp, attacker có thể duy trì quyền truy cập sau khi access token ngắn hạn hết hạn. Vì vậy cần **rotation**, phát hiện reuse và revoke cả token family khi có dấu hiệu bị chiếm.

| Kiểu credential | Cách xác minh request | Cách thu hồi |
| --- | --- | --- |
| Opaque session ID | Tra session store | Revoke/delete session record |
| JWT access token không state | Kiểm chữ ký, issuer, audience, expiry | Khó thu hồi ngay; chờ hết hạn hoặc thêm denylist/version check |
| JWT có `jti` denylist | Kiểm chữ ký và trạng thái `jti` | Thêm `jti` vào denylist tới khi token hết hạn |
| JWT có credential epoch | So claim với epoch hiện hành | Tăng epoch và kiểm tra ở mỗi request hoặc thao tác nhạy cảm |
| Rotating refresh token | Kiểm hash token và family state | Revoke token/family, tăng refresh/session epoch |

**Chữ ký JWT chứng minh token được phát hành bởi issuer và chưa bị sửa; nó không chứng minh token chưa bị thu hồi.** Đó là lý do thiết kế stateless token vẫn cần quyết định rõ về revocation.

## 4. Credential version và session epoch

Một cách phổ biến để thu hồi nhiều session là lưu một số phiên bản ở cấp tài khoản:

- `credential_version`: tăng khi password hoặc yếu tố xác thực quan trọng thay đổi;
- `session_epoch`: tăng khi muốn vô hiệu hóa toàn bộ session thuộc epoch trước;
- `password_record_version`: tăng khi password hash record thay đổi, kể cả rehash không đổi password;
- `refresh_family_version`: quản lý vòng đời refresh token theo thiết bị hoặc token family.

Các tên này chỉ là một mô hình tham khảo; có thể gộp một số trường nếu semantics được định nghĩa rõ. **Không gộp tất cả vào một counter mà không phân biệt mục tiêu**, vì rehash kỹ thuật có thể vô tình đăng xuất mọi người dùng hoặc reset password lại không thu hồi session như dự kiến.

### Ví dụ

```text
Account:
  credential_version = 12
  session_epoch = 7

Session A:
  credential_version = 12
  session_epoch = 7

Session B:
  credential_version = 12
  session_epoch = 7

Password reset:
  credential_version = 13
  session_epoch = 8

Session A/B vẫn mang 12/7 -> bị từ chối theo policy.
Session mới sau xác thực đầy đủ mang 13/8.
```

Token hoặc session chỉ hợp lệ nếu version gắn trong nó còn phù hợp với **trạng thái hiện hành** và account vẫn được phép truy cập.

### Không dùng timestamp đơn thuần thay version

`password_changed_at` có thể hữu ích cho audit hoặc policy, nhưng so sánh timestamp dễ gặp vấn đề clock skew, độ chính xác, transaction order và nhiều node. Một counter tăng đơn điệu trong transaction thường rõ hơn để xác định một session được phát hành trước hay sau credential change. Nếu dùng epoch/timestamp, cần định nghĩa nguồn thời gian và tính nhất quán.

## 5. Thiết kế session store

Một bảng session có thể lưu:

| Trường | Mục đích |
| --- | --- |
| `session_id_hash` | Digest/HMAC của session secret để tìm record mà không lưu raw token |
| `account_id` | Chủ sở hữu session |
| `credential_version` | Version credential lúc phát hành |
| `session_epoch` | Epoch session lúc phát hành |
| `created_at`, `expires_at` | Vòng đời |
| `revoked_at`, `revocation_reason` | Trạng thái thu hồi |
| `auth_level` | Password-only, MFA, phishing-resistant MFA… |
| `mfa_factor_version` | Liên kết với trạng thái yếu tố xác thực |
| `device_label` | Nhãn hiển thị do user quản lý hoặc đã lọc |
| `last_seen_at` | Quản lý thiết bị/idle timeout |
| `token_family_id` | Liên kết refresh-token family nếu dùng rotation |

### Không lưu raw session secret nếu không cần

Opaque session ID nên được sinh bằng CSPRNG với entropy đủ lớn, gửi qua cookie bảo mật và **lưu bản băm/HMAC tra cứu** trong server-side store khi thiết kế cho phép. Nếu database session bị lộ, attacker không nên có ngay raw bearer token có thể replay.

Session secret là bearer credential: ai có nó có thể dùng phiên trong phạm vi quyền. Không ghi nó vào log, analytics, crash report, URL hoặc referrer. Với cookie web, cân nhắc `Secure`, `HttpOnly`, `SameSite`, prefix `__Host-`, không đặt `Domain` rộng không cần thiết và bảo vệ CSRF theo mô hình ứng dụng.

### SQL minh họa

```sql
-- PSEUDOCODE DDL kiểu PostgreSQL, điều chỉnh theo schema/DB thật.
CREATE TABLE account_security_state (
    account_id          BIGINT PRIMARY KEY,
    credential_version  BIGINT NOT NULL DEFAULT 1,
    session_epoch       BIGINT NOT NULL DEFAULT 1,
    disabled_at         TIMESTAMPTZ NULL,
    updated_at           TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE auth_sessions (
    session_id_hash      BYTEA PRIMARY KEY,
    account_id           BIGINT NOT NULL,
    credential_version   BIGINT NOT NULL,
    session_epoch        BIGINT NOT NULL,
    auth_level           TEXT NOT NULL,
    token_family_id      UUID NULL,
    created_at           TIMESTAMPTZ NOT NULL DEFAULT now(),
    expires_at           TIMESTAMPTZ NOT NULL,
    revoked_at           TIMESTAMPTZ NULL,
    revocation_reason    TEXT NULL
);

CREATE INDEX auth_sessions_account_active
ON auth_sessions(account_id, expires_at)
WHERE revoked_at IS NULL;
```

Schema minh họa chưa bao gồm foreign key, partitioning, retention, tenant boundary, RLS hoặc cơ chế hash/HMAC session ID cụ thể. Trong hệ thống thật, cần index phù hợp với truy vấn session validation và bulk revoke, đồng thời dọn session hết hạn theo job có giới hạn.

## 6. Thu hồi toàn bộ session sau password reset

Một password reset thành công thường là sự kiện có tác động bảo mật cao. Một transaction có thể:

1. Tiêu thụ reset token một lần;
2. Ghi password hash mới theo current KDF policy;
3. Tăng `password_record_version`;
4. Tăng `credential_version` và/hoặc `session_epoch`;
5. Revoke refresh-token families hoặc đánh dấu session cũ không còn hợp lệ;
6. Ghi audit event;
7. Commit trước khi thông báo reset thành công.

### Transaction minh họa

```sql
-- PSEUDOCODE SQL. Password KDF chạy ở auth service trước transaction,
-- không gửi plaintext password vào database.
BEGIN;

UPDATE password_reset_tokens
SET consumed_at = now()
WHERE token_id = :token_id
  AND account_id = :account_id
  AND consumed_at IS NULL
  AND expires_at > now();

-- Ứng dụng phải xác nhận đúng một row được consume.

UPDATE account_credentials
SET password_hash = :new_encoded_hash,
    password_scheme = :new_scheme,
    hash_policy_id = :new_policy_id,
    password_record_version = password_record_version + 1
WHERE account_id = :account_id;

UPDATE account_security_state
SET credential_version = credential_version + 1,
    session_epoch = session_epoch + 1,
    updated_at = now()
WHERE account_id = :account_id
  AND disabled_at IS NULL;

INSERT INTO security_audit_events(
    account_id, event_type, created_at
)
VALUES (:account_id, 'PASSWORD_RESET_COMMITTED', now());

COMMIT;
```

Đây là **pseudocode transaction**, không phải câu SQL production hoàn chỉnh. Cần kiểm tra row count của token consume và các update, xử lý thứ tự khóa để tránh deadlock, xác minh quyền reset trước transaction, và đảm bảo mọi thay đổi credential nằm trong cùng consistency boundary. Nếu session store hoặc refresh token nằm ở hệ thống khác, cần outbox/transactional event hoặc một giao thức tương đương.

**Không gửi thông báo “đã đổi mật khẩu” trước khi transaction commit.** Nếu transaction thất bại, token không được xem là đã dùng thành công và không được phát trạng thái reset nửa vời.

### Có cần xóa từng session row?

Không nhất thiết nếu session validation luôn kiểm tra epoch/version. Có thể:

- Tăng `session_epoch`, làm tất cả session cũ không khớp;
- Đánh dấu/revoke từng session để hiển thị lịch sử thiết bị và phục vụ audit;
- Revoke refresh-token families và giữ access token ngắn hạn;
- Kết hợp epoch với cleanup bất đồng bộ.

Nếu chỉ tăng epoch nhưng session validation đọc cache/replica quá cũ, phiên vẫn có thể được chấp nhận. **Cơ chế kiểm tra epoch quan trọng hơn việc chỉ ghi một con số.**

## 7. Logout một thiết bị và logout everywhere

### Logout một thiết bị

Server xác định session hiện tại từ cookie/token, kiểm tra chủ sở hữu, rồi đánh dấu đúng session hoặc refresh family bị revoke. Không nhận `session_id` tùy ý từ client rồi xóa mà không kiểm tra ownership, nếu không người dùng có thể cố thu hồi phiên của người khác.

### Logout everywhere

Tăng session epoch/credential version ở nguồn có thẩm quyền hoặc revoke toàn bộ session của account. Nếu session store hỗ trợ bulk operation, cần kiểm tra transaction semantics và xử lý cache invalidation.

### Giao diện quản lý thiết bị

Có thể cho người dùng xem thiết bị, thời điểm tạo, lần hoạt động gần nhất, vị trí ước lượng và auth level. Tránh hiển thị fingerprint quá chi tiết hoặc IP đầy đủ nếu không cần. Mỗi hành động revoke phải được xác thực lại theo risk policy, đặc biệt với session admin.

```text
Logout this device:
  revoke(session_id_hash, owner=authenticated_account)

Logout all devices:
  increment(account.session_epoch)
  revoke all refresh token families
```

**Không nhầm xóa cookie phía browser với revoke server-side.** Xóa cookie chỉ làm trình duyệt hiện tại ngừng gửi token; một attacker đã sao chép cookie vẫn có thể dùng token cho tới khi server từ chối.

## 8. JWT: stateless token và bài toán thu hồi

JWT access token thường có chữ ký, `iss`, `aud`, `sub`, `iat`, `exp`, `jti` và có thể có `credential_version`/`session_epoch`.

```json
{
  "iss": "https://auth.example.test",
  "aud": "api.example.test",
  "sub": "account-123",
  "iat": 1790000000,
  "exp": 1790000900,
  "jti": "random-token-id",
  "credential_version": 14,
  "session_epoch": 9,
  "scope": ["profile:read"]
}
```

Claims chỉ là ví dụ. Token phải được ký bằng thuật toán được cấu hình cố định, kiểm tra issuer/audience/expiry và key rotation; **không chấp nhận thuật toán do token tự chọn** hoặc chỉ decode payload mà không verify chữ ký.

### Bốn chiến lược

| Chiến lược | Cách thu hồi | Đánh đổi |
| --- | --- | --- |
| Access token TTL ngắn | Chờ token hết hạn | Đơn giản, nhưng không tức thì |
| `jti` denylist | Thêm token cụ thể vào danh sách tới expiry | Lookup mỗi request hoặc qua cache; cần chống stale cache |
| Credential/session epoch | So claim với epoch hiện hành | Thu hồi hàng loạt; cần lookup/version cache có consistency phù hợp |
| Opaque token/introspection | Hỏi auth service/session store | Thu hồi tập trung, tăng phụ thuộc mạng và latency |

### TTL ngắn không có nghĩa revoke ngay

Nếu access token sống 10 phút, sau password reset token cũ có thể còn dùng được tối đa gần 10 phút (tùy thời điểm phát hành), **nếu API chỉ kiểm chữ ký và expiry**. Với thao tác rủi ro cao, có thể cần epoch/revocation check hoặc opaque session.

### Denylist phải tồn tại ít nhất đến khi token hết hạn

Nếu lưu `jti` bị revoke rồi xóa denylist entry trước `exp`, JWT vẫn có thể được chấp nhận. TTL của denylist nên bao phủ **thời gian còn lại của token**, cộng phần clock skew/độ trễ cần thiết theo policy. Không cần giữ denylist vĩnh viễn nếu token đã hết hạn và không thể được dùng lại.

## 9. Refresh token rotation và phát hiện reuse

Refresh token thường sống lâu và có thể phát hành access token mới. Nên dùng **rotation**:

1. Client gửi refresh token hiện tại;
2. Server kiểm tra token hash, expiry, trạng thái family và binding;
3. Server đánh dấu token hiện tại đã dùng;
4. Sinh refresh token mới bằng CSPRNG;
5. Ghi token mới trong cùng transaction hoặc một giao thức nguyên tử;
6. Nếu token đã dùng lại, đánh giá là dấu hiệu token bị sao chép và **revoke cả family** theo policy.

```mermaid
flowchart TD
    A["Refresh token R1"] --> B["Verify digest + family state"]
    B --> C{"R1 active and unused?"}
    C -->|Yes| D["Atomically consume R1"]
    D --> E["Issue R2 + new access token"]
    C -->|No, already consumed| F["Possible reuse"]
    F --> G["Revoke token family / session epoch"]
    G --> H["Require fresh authentication"]
```

### Refresh token family

Mỗi token rotation có thể gắn `family_id`, `parent_token_id`, `consumed_at`, `expires_at`, `revoked_at`. Khi token cũ bị replay, server cần biết token đó thuộc family nào để thu hồi các token hậu duệ.

**Race condition:** hai request refresh cùng lúc có thể cùng đọc token là active. Phải dùng conditional update/CAS hoặc transaction với unique constraint để chỉ một request consume thành công. Nếu cả hai cùng phát token mới, hệ thống có thể tạo hai nhánh refresh khó thu hồi.

### Lưu refresh token dưới dạng digest

Refresh token có entropy cao do server sinh, nên có thể lưu digest/HMAC để tra cứu thay vì raw token. Không áp password KDF chậm như Argon2id cho token ngẫu nhiên entropy cao nếu không có lý do đặc biệt; dùng hash/HMAC phù hợp và quản lý key nếu HMAC. Điều này khác với password do con người chọn, vốn cần KDF chống đoán.

## 10. Race giữa password verification và session issuance

Một lỗi tinh vi là password đúng tại thời điểm verify nhưng credential đã thay trước khi session được tạo.

```text
t0 Login A đọc password record H_old, credential_version=8
t1 A verify password cũ thành công
t2 Reset B ghi H_new, credential_version=9, session_epoch=6
t3 A phát session chứa credential_version=8, session_epoch=5
t4 Nếu không kiểm tra version, session cũ có thể được chấp nhận
```

**Giải pháp:** verify KDF ngoài transaction dài, rồi recheck credential version/disabled state ở authoritative store trước khi phát hành session hoặc trạng thái password-verified. Chỉ phát hành session gắn với version hiện hành nếu record đã verify vẫn là record được chấp nhận.

Đây là một dạng **TOCTOU (time-of-check to time-of-use)**: trạng thái đúng tại lúc kiểm tra có thể đã thay đổi trước lúc dùng kết quả để cấp quyền. Recheck phải gắn với điểm phát hành session bằng transaction/consistency contract rõ; một lần đọc version rồi chờ lâu mới ký token vẫn để lại cửa sổ race.

### Pseudocode: verify và recheck

```python
# PSEUDOCODE: các repository/session functions là adapter ứng dụng.
async def password_login(account_id, candidate, deps):
    await deps.rate_limit.check_before_kdf(account_id)
    record = await deps.credentials.read_authoritative(account_id)
    if record is None or record.disabled:
        return deps.generic_auth_failure()

    deps.password_policy.validate_record_before_kdf(record)
    await deps.kdf_slots.acquire()
    try:
        matched = await deps.password_verifier.verify(candidate, record)
    finally:
        deps.kdf_slots.release()

    if not matched:
        return deps.generic_auth_failure()

    # Recheck ở nguồn có thẩm quyền sau KDF, trước khi tạo session.
    async with deps.credentials.short_transaction() as tx:
        current = await tx.read_security_state_for_update(account_id)
        if current.disabled:
            return deps.generic_auth_failure()
        if current.credential_version != record.credential_version:
            return deps.generic_auth_failure()
        if current.password_record_version != record.password_record_version:
            return deps.generic_auth_failure()

        # Chỉ tạo trạng thái password-step; MFA có thể còn bắt buộc.
        pending = await tx.create_pending_auth(
            account_id=account_id,
            credential_version=current.credential_version,
            session_epoch=current.session_epoch,
            auth_level="password_verified",
        )
    return deps.continue_mfa_or_policy(pending)
```

Đây là pseudocode, không phải endpoint hoàn chỉnh. Cần xác định transaction isolation/locking, session store ở cùng hay khác database, timeout, KDF resource control và cách cấp session sau MFA. Nếu một sự kiện reset xảy ra sau transaction này, session/revocation enforcement vẫn phải phát hiện version mới khi session được sử dụng hoặc khi nâng từ pending sang active.

**Không giữ row lock trong lúc Argon2id/scrypt chạy.** KDF có thể tốn RAM/CPU; giữ transaction dài làm tăng lock contention và có thể bị khai thác để DoS. Mô hình thường dùng là verify → transaction ngắn recheck version → cấp pending session → hoàn tất MFA → phát full session theo policy.

## 11. Rehash password có cần invalidate session không?

Không nên gộp mọi cập nhật password record thành password change.

| Sự kiện | `password_record_version` | `credential_version` / `session_epoch` |
| --- | --- | --- |
| Rehash bcrypt sang Argon2id sau verify đúng, password không đổi | Tăng | Thường giữ nguyên |
| Tăng cost Argon2id và tạo salt mới cho cùng password | Tăng | Thường giữ nguyên |
| User đổi password chủ động | Tăng | Tăng theo policy |
| Password reset qua recovery | Tăng | Thường tăng và revoke session cũ |
| Admin buộc reset vì compromise | Tăng | Tăng, revoke session/refresh families |
| Account bị disable | Có thể giữ nguyên hash | Tăng epoch/disable state, revoke |

### Vì sao phân biệt quan trọng?

Nếu một node rehash sau login mà tăng `credential_version`, tất cả session trên các thiết bị có thể bị đăng xuất dù người dùng không đổi password. Ngược lại, nếu password reset chỉ đổi `password_hash` nhưng không cập nhật epoch/revocation state, token cũ có thể vẫn được dùng.

**Mỗi event phải có semantics rõ.** Đừng đặt một trigger database kiểu “mọi UPDATE password_hash đều tăng session epoch” nếu hệ thống có rehash kỹ thuật và không muốn coi đó là đổi bí mật. Có thể dùng stored procedure/domain service để phân biệt `PASSWORD_CHANGED`, `PASSWORD_RESET`, `PASSWORD_REHASHED`.

## 12. MFA/passkey và session assurance

Session không chỉ đại diện cho “password đã đúng”; nó có thể đại diện cho **mức assurance** đạt được:

- Password-only;
- Password + TOTP;
- Password + phishing-resistant MFA/passkey;
- Step-up authentication vừa hoàn tất cho thao tác nhạy cảm.

Khi MFA factor bị xóa, passkey bị revoke hoặc recovery code bị dùng, các session được tạo dựa trên trạng thái factor cũ cần được đánh giá.

### Ví dụ factor version

Một session có thể lưu:

```text
credential_version = 12
session_epoch = 4
mfa_factor_version = 7
auth_level = "password+webauthn"
```

Khi người dùng thu hồi passkey, `mfa_factor_version` tăng. Một session cũ có thể vẫn được phép đọc nội dung thông thường nhưng **không được dùng để thực hiện thao tác yêu cầu passkey hiện hành**, tùy policy. Với sự cố compromise, có thể thu hồi toàn bộ session thay vì chỉ giảm assurance.

### Không tự động gỡ MFA sau password reset

Password reset và MFA recovery là hai quy trình khác nhau. Một reset token qua email không nên tự động xóa passkey/TOTP hoặc đặt MFA về trạng thái chưa bật. Nếu người dùng mất factor, cần recovery flow riêng với xác minh danh tính, giới hạn thử, token one-time và audit.

### Step-up authentication

Ngay cả khi session hiện tại còn hợp lệ, thao tác như đổi email recovery, thêm passkey, tạo API key, xuất dữ liệu hoặc thay quyền admin có thể yêu cầu **xác thực lại gần đây** hoặc MFA mạnh. Lưu `auth_time`, `auth_level`, factor version và `step_up_at` để policy đánh giá, không chỉ dựa vào việc cookie còn tồn tại.

## 13. Distributed cache, pub/sub và invalidation propagation

Nhiều hệ thống dùng Redis/cache để giảm lookup session hoặc publish sự kiện logout. Cần phân biệt **tín hiệu invalidation** với **nguồn sự thật về trạng thái thu hồi**.

```mermaid
flowchart TD
    A["Password reset transaction"] --> B["Update credential/session epoch in DB"]
    B --> C["Write outbox event in same transaction"]
    C --> D["Outbox publisher"]
    D --> E["Pub/Sub / event bus"]
    E --> F["Auth node A evicts cache"]
    E --> G["Auth node B evicts cache"]
    E --> H["API gateway evicts cache"]
    I["Request validation"] --> J["Check cache/version freshness"]
    J -->|Stale/unknown| K["Authoritative lookup or deny"]
    J -->|Current| L["Continue session validation"]
```

**Pub/sub có thể mất hoặc trễ event.** Nếu chỉ gửi một message `logout_everywhere` rồi tin mọi node đã nhận, một node partition có thể tiếp tục chấp nhận session. Cần:

- Lưu revocation epoch/version ở nguồn bền vững;
- Dùng outbox hoặc transactional event để tránh commit DB nhưng mất event;
- Cache có TTL/freshness bound phù hợp;
- Node reconnect phải đồng bộ version hiện hành trước khi nhận traffic nhạy cảm;
- Khi cache thiếu hoặc quá hạn, fallback về authoritative store hoặc fail closed theo policy;
- Có metric event lag, consumer lag, cache age và stale-session rejection.

### Cache invalidation không phải bằng chứng thu hồi

Một message đã publish không chứng minh mọi consumer đã xử lý. Một cache entry đã xóa ở node A không nói gì về node B. **Nguồn trạng thái có thẩm quyền và quy tắc kiểm tra ở mỗi request** mới quyết định token/session có còn hợp lệ hay không.

### Cache key theo account

Nếu cache epoch theo account, key có thể là `auth:epoch:{account_id}`. Cần tránh đưa PII vào key nếu không cần, có TTL và cơ chế refresh. Khi account chưa có cache entry, không mặc định epoch bằng 0 nếu trạng thái thật có thể lớn hơn; lấy từ authoritative source.

## 14. Outbox pattern để không mất sự kiện thu hồi

Một lỗi phổ biến:

1. Database commit password reset và tăng epoch;
2. Process crash trước khi publish `SESSION_REVOKED`;
3. Node khác không nhận được event;
4. Cache vẫn giữ epoch cũ.

**Transactional outbox** ghi sự kiện trong cùng transaction với thay đổi credential:

```sql
-- PSEUDOCODE: cùng transaction với password reset.
BEGIN;

UPDATE account_credentials
SET password_hash = :new_hash,
    password_record_version = password_record_version + 1
WHERE account_id = :account_id;

UPDATE account_security_state
SET credential_version = credential_version + 1,
    session_epoch = session_epoch + 1
WHERE account_id = :account_id;

INSERT INTO event_outbox(
    event_id, aggregate_id, event_type, payload, created_at
)
VALUES (
    :event_id, :account_id, 'ACCOUNT_SESSIONS_REVOKED',
    :minimal_payload, now()
);

COMMIT;
```

Publisher đọc outbox và phát event ít nhất một lần. Consumer phải **idempotent** vì event có thể được gửi lại. Không đưa password, encoded hash, raw token hoặc pepper vào payload; chỉ cần account reference, version/epoch, event ID và reason class.

**Outbox không tự bảo đảm thu hồi tức thì.** Nó bảo đảm event không bị mất giữa DB commit và publish trong điều kiện triển khai phù hợp; consumer lag vẫn tạo cửa sổ. Với thao tác nhạy cảm, request validator cần kiểm tra authoritative version hoặc dùng consistency contract khác.

## 15. Refresh-token family và logout everywhere

Nếu một tài khoản có nhiều thiết bị, mỗi thiết bị có thể có refresh-token family riêng:

```text
Account A
  session epoch = 9
  |
  +-- Device 1: family F1 -> R1 -> R2 -> R3
  +-- Device 2: family F2 -> R4 -> R5
  +-- Device 3: family F3 -> R6

Logout Device 2: revoke F2
Logout everywhere: increment epoch + revoke F1/F2/F3
```

### Revoke một family

Khi user chọn logout thiết bị cụ thể hoặc phát hiện refresh token family bị replay:

- Đánh dấu family `revoked_at`;
- Đánh dấu token hiện tại và hậu duệ không active;
- Không cho refresh token thuộc family đó phát access token mới;
- Cân nhắc revoke access token liên kết bằng `jti`/epoch hoặc chờ TTL ngắn theo policy;
- Ghi audit và thông báo người dùng nếu có dấu hiệu reuse.

### Phát hiện refresh token reuse

Nếu một refresh token đã `consumed_at` lại xuất hiện, có thể là attacker đang dùng bản sao token cũ. Tuy nhiên, retry mạng/client bug cũng có thể tạo duplicate request. Cần phân biệt idempotency/retry an toàn với reuse thật, ví dụ dùng request ID/rotation grace được thiết kế cẩn thận; không mở cửa sổ dài khiến token bị đánh cắp vẫn dùng được.

**Không chỉ xóa refresh token hiện tại** nếu family có token hậu duệ đã được phát. Hãy quản lý lineage/family state để revoke toàn bộ nhánh khi cần.

## 16. Session invalidation trong hệ thống đa vùng

Khi API phục vụ từ nhiều region, session epoch hoặc denylist có thể bị nhân bản trễ. Một password reset ở region A cần có hiệu lực khi token được dùng ở region B theo consistency contract.

| Thiết kế | Ưu điểm | Giới hạn |
| --- | --- | --- |
| Authoritative session store toàn cầu | Trạng thái tập trung | Latency/availability phụ thuộc đường mạng |
| Strongly consistent datastore/quorum | Có thể cung cấp version mới nhất theo semantics | Chi phí và độ phức tạp vận hành |
| Regional cache + pub/sub | Nhanh khi hoạt động bình thường | Event/replication lag có thể để session cũ sống |
| Access token TTL ngắn | Giảm thời gian tồn tại khi không có lookup | Không thu hồi ngay |
| Regional epoch với control plane | Có thể phân vùng theo account/region | Cần xử lý partition, failover và monotonic version |

### Quy tắc khi region mất kết nối

Nếu region B không thể kiểm tra trạng thái revocation hiện hành, tổ chức phải quyết định:

- Từ chối thao tác nhạy cảm cho tới khi xác minh được version;
- Chỉ cho phép truy cập scope thấp trong một thời hạn rất ngắn đã đánh giá;
- Hoặc dùng một cơ chế token/epoch khác có consistency guarantee được chấp thuận.

Không tự động **fail open** cho admin/API nhạy cảm chỉ để tăng availability. Nếu chấp nhận cửa sổ eventual consistency, phải ghi rõ phạm vi và thời hạn, có giám sát và thông báo phù hợp.

### Credential version cần đơn điệu

Khi failover hoặc restore database, epoch không nên lùi về giá trị cũ khiến token đã revoke trở lại hợp lệ. Có thể cần một **revocation watermark/epoch** được bảo vệ độc lập, hoặc cơ chế recovery/reconciliation. Không dựa duy nhất vào timestamp của từng node.

## 17. Cấp session sau login và sau MFA

Đăng nhập có nhiều bước:

```text
Password verified
    |
    v
Pending authentication state
    |
    +--> MFA challenge (nếu policy yêu cầu)
    |
    v
Recheck account/credential/session epoch
    |
    v
Issue full session / access + refresh token
```

Nếu cấp full session ngay sau password verify rồi yêu cầu MFA ở request kế tiếp, một client có thể truy cập API trước khi MFA hoàn tất nếu middleware không phân biệt scope. Hãy dùng **pending/partial session** chỉ có quyền thực hiện MFA/challenge, không có quyền truy cập dữ liệu người dùng.

Trước khi nâng pending session thành full session:

1. Kiểm tra challenge đã được tiêu thụ hợp lệ;
2. Kiểm tra MFA factor chưa bị revoke;
3. Kiểm tra account vẫn active;
4. Recheck credential/session epoch;
5. Tạo session/token mới với `auth_level`, `auth_time`, factor version;
6. Thu hồi pending session hoặc đánh dấu consumed nguyên tử.

**Không nâng một pending session cũ** sau khi account đã bị disable hoặc session epoch thay đổi.

## 18. Cookie, CSRF và session fixation

Session invalidation chỉ hiệu quả nếu token không dễ bị đánh cắp hoặc cố định trước đó.

### Cookie bảo mật

Với web session cookie, thường cân nhắc:

- `Secure`: chỉ gửi qua HTTPS;
- `HttpOnly`: JavaScript không đọc trực tiếp cookie;
- `SameSite=Lax` hoặc `Strict` tùy luồng điều hướng; `None` cần Secure và đánh giá CSRF;
- `Path=/` nếu cần toàn ứng dụng;
- Prefix `__Host-` khi đáp ứng yêu cầu (Secure, Path=/, không Domain);
- Không để session ID trong URL.

Cookie attributes **không thay thế CSRF protection**. Với request thay đổi trạng thái, dùng CSRF token/origin checks phù hợp kiến trúc, và không coi GET là thao tác thay đổi dữ liệu.

### Session fixation

Sau login hoặc step-up, server phải **rotate session ID** thay vì giữ một ID do client biết trước login. Khi đổi quyền/auth level, tạo session mới và vô hiệu session trước theo policy.

### Logout đúng cách

- Server revoke session/token state;
- Browser xóa cookie bằng đúng attributes/path/domain đã dùng;
- Không chỉ xóa UI/local storage;
- Có thể revoke refresh family và invalidate cache/epoch;
- Audit kết quả server-side, không log token.

## 19. Password reset, incident response và thông báo người dùng

Khi có sự cố tài khoản, session invalidation là một phần của incident response:

| Tín hiệu | Hành động có thể cần |
| --- | --- |
| Password hash dump bị lộ | Đánh giá offline cracking, reset password nhóm rủi ro, revoke session nếu nghi bị chiếm |
| Credential stuffing thành công | Revoke sessions/refresh families, buộc đổi password, tăng MFA/risk checks |
| Thiết bị bị mất | Revoke session/family thiết bị đó |
| Email/điện thoại recovery bị chiếm | Revoke session nhạy cảm, đổi recovery channel sau xác minh |
| MFA seed/passkey bị lộ hoặc mất kiểm soát | Revoke factor, tăng epoch/factor version, re-enroll an toàn |
| Admin account compromise | Revoke toàn bộ session/API tokens, rotate keys, review audit |
| Password reset token bị replay | Revoke token family/challenge, điều tra, đảm bảo one-time consume |

### Thông báo phải không tạo thêm lỗ hổng

Thông báo “mật khẩu của bạn vừa được đổi” giúp người dùng phát hiện sự kiện lạ, nhưng không gửi password, reset token hoặc thông tin quá chi tiết về session. Email/SMS là kênh thông báo, không phải bằng chứng duy nhất để cho phép revoke/recovery.

Khi user chọn “đăng xuất tất cả thiết bị”, cần cho biết có thể mất phiên trên thiết bị hiện tại và yêu cầu login/MFA lại. Đối với reset do compromise, có thể thu hồi toàn bộ session kể cả session hiện tại, sau đó yêu cầu xác thực lại.

## 20. Quan sát và audit session invalidation

Một hệ thống cần đo được **sự kiện thu hồi đã commit, được lan truyền và được thực thi**.

| Metric/event | Ý nghĩa | Không nên ghi |
| --- | --- | --- |
| `session_revoke_committed_total{reason}` | Số sự kiện revoke đã commit | Raw session token |
| `session_epoch_advanced_total` | Epoch tăng theo account event | Email/account ID làm label |
| `session_old_epoch_rejected_total` | Request bị từ chối vì epoch cũ | Cookie/JWT nguyên vẹn |
| `refresh_reuse_detected_total` | Refresh token đã dùng bị replay | Raw refresh token |
| `session_cache_age_seconds` | Tuổi dữ liệu epoch trong cache | PII không cần thiết |
| `revocation_event_lag_seconds` | Outbox/pubsub consumer lag | Token hoặc password |
| `credential_version_mismatch_total` | Session/token version không khớp | Password hash |
| `session_issue_after_reset_race_total` | Phát hiện issuance dùng version lỗi thời | Candidate password |
| `pending_auth_expired_total` | Pending MFA/auth state hết hạn | OTP |

### Audit event nên ghi

- `PASSWORD_RESET_COMMITTED`;
- `PASSWORD_CHANGED`;
- `PASSWORD_HASH_REHASHED` (không phải credential change);
- `SESSIONS_REVOKED`;
- `SESSION_REVOKED_DEVICE`;
- `REFRESH_TOKEN_REUSE_DETECTED`;
- `MFA_FACTOR_REVOKED`;
- `ACCOUNT_DISABLED`;
- `SESSION_OLD_EPOCH_REJECTED`.

Audit nên ghi account reference có kiểm soát, actor/source, event ID, timestamp từ nguồn tin cậy, version trước/sau và kết quả. **Không ghi plaintext password, encoded hash đầy đủ, session ID, refresh token, access token, OTP, reset token hoặc pepper**.

### Phân biệt commit với publish

Đừng log `SESSIONS_REVOKED` là thành công ngay khi bắt đầu publish event. Có thể có các trạng thái:

1. `revoke_requested`;
2. `credential_epoch_committed`;
3. `outbox_published`;
4. `consumer_acknowledged` hoặc cache refreshed;
5. `old_session_rejected_observed`.

Các trạng thái giúp đội vận hành biết DB đã đổi nhưng một consumer còn trễ hay request thực tế đã bị từ chối. Không đồng nhất “event gửi thành công” với “mọi node đã thu hồi xong”.

## 21. Tình huống thực hành: password reset thành công nhưng JWT cũ vẫn truy cập được

**Bối cảnh giả định:** một ứng dụng dùng Argon2id để lưu password, access JWT có TTL 60 phút, refresh token sống 30 ngày. Sau khi người dùng reset password, backend chỉ cập nhật `password_hash`; không tăng credential version, không revoke refresh family. API resource server chỉ kiểm tra chữ ký và `exp`.

Diễn biến:

1. Attacker có access JWT và refresh token của nạn nhân;
2. Nạn nhân reset password thành công, password hash mới được lưu;
3. JWT cũ vẫn có chữ ký hợp lệ và chưa hết hạn;
4. Attacker tiếp tục gọi API;
5. Khi JWT hết hạn, attacker dùng refresh token để lấy JWT mới.

### Chẩn đoán

| Dấu hiệu | Nguyên nhân |
| --- | --- |
| JWT cũ còn dùng được | API không kiểm tra epoch/denylist/session state |
| Refresh token vẫn cấp access token | Token family chưa bị revoke/rotate theo sự kiện reset |
| Password hash mới nhưng attacker vẫn truy cập | Password KDF và session lifecycle là hai lớp khác nhau |
| Logout chỉ xóa cookie của browser | Bản copy token của attacker vẫn tồn tại |
| Một số node còn chấp nhận JWT cũ lâu hơn | Cache/revocation propagation hoặc region lag |

### Kế hoạch khắc phục

**Bước 1:** trong transaction reset, ghi hash mới, tăng `credential_version`/`session_epoch`, consume reset token và ghi outbox event.

**Bước 2:** revoke refresh-token families; nếu dùng JWT denylist, thêm `jti` còn hạn hoặc áp epoch check.

**Bước 3:** API kiểm tra session/credential version với consistency phù hợp, ít nhất ở thao tác nhạy cảm; xác định TTL tối đa cho access token nếu dùng cache.

**Bước 4:** publish invalidation qua outbox/pubsub, đo consumer lag; node cache quá cũ phải authoritative lookup hoặc fail closed.

**Bước 5:** xử lý race giữa login đang verify và reset vừa commit; recheck version trước khi issue full session.

**Bước 6:** thông báo người dùng, review thiết bị/session, audit refresh reuse và yêu cầu MFA lại nếu risk policy cần.

### Câu hỏi thảo luận

1. Vì sao thay `password_hash` không làm JWT cũ tự mất hiệu lực?
2. Nếu access token TTL 60 phút nhưng refresh token 30 ngày chưa bị revoke, attacker có thể duy trì quyền như thế nào?
3. Dùng `credential_version` trong JWT có ích gì nếu API không tra version hiện hành?
4. Vì sao chỉ publish `logout_everywhere` qua pub/sub là chưa đủ?
5. Rehash cùng password sang Argon2id mới có cần tăng session epoch không?
6. Làm sao bảo đảm login vừa verify password cũ không phát session sau khi reset đã commit?

## 22. Ma trận kiểm thử và checklist

### Ma trận kiểm thử session invalidation

| Test case | Kỳ vọng |
| --- | --- |
| Login thành công, session active | Request được phép theo scope/auth level |
| Logout một thiết bị | Session đó bị từ chối; thiết bị khác theo policy vẫn active |
| Logout everywhere | Session epoch tăng; mọi session cũ bị từ chối |
| Password reset | Password hash mới commit và session/refresh policy được áp dụng |
| Password change | Phạm vi revoke đúng chính sách đã công bố |
| Rehash bcrypt → Argon2id, password không đổi | Password record version tăng; không vô tình revoke mọi session nếu policy không yêu cầu |
| Password reset cạnh login đang KDF | Login recheck version và không issue session từ record cũ |
| Account disabled | Session/token không còn được chấp nhận |
| MFA/passkey revoke | Session assurance phụ thuộc factor bị giảm/revoke theo policy |
| Refresh token rotation | Token cũ được consume, token mới phát hành nguyên tử |
| Refresh token reuse | Family bị revoke hoặc xử lý theo policy chống replay |
| Hai refresh request đồng thời | Chỉ một consume/rotation thắng; không tạo nhánh token không kiểm soát |
| JWT `jti` bị revoke | Resource server từ chối tới khi token hết hạn |
| JWT epoch cũ | Bị từ chối khi credential/session epoch đã tăng |
| Cache không nhận pub/sub event | Validator phát hiện cache stale hoặc fallback authoritative |
| Region partition | Không fail open cho thao tác nhạy cảm khi không xác minh được revocation |
| Password reset và rehash cùng lúc | CAS không ghi đè password hash mới |
| Reset token replay | Chỉ một request consume thành công |
| Pending MFA session hết hạn | Không thể nâng lên full session |
| Session fixation | Session ID được rotate sau login/step-up |
| Cookie bị xóa ở client nhưng server chưa revoke | Test chứng minh token copy vẫn có thể dùng, rồi xác nhận server-side revoke giải quyết |
| KMS/DB/session store outage | Degraded policy được áp dụng; không bypass bảo mật |
| Audit/metrics | Không chứa password, raw token, OTP, reset secret hoặc pepper |

### Checklist triển khai

- [ ] Đã tách rõ password hash, opaque session, access token, refresh token và credential version?
- [ ] Có chính sách xác định sự kiện nào revoke một session, một token family hay toàn bộ account?
- [ ] Password reset/change cập nhật password record và revocation state theo transaction/consistency contract?
- [ ] Rehash kỹ thuật cùng password không vô tình bị coi là password change?
- [ ] Có `credential_version`/`session_epoch` hoặc server-side session revocation phù hợp?
- [ ] Opaque session ID/refresh token có entropy cao, được bảo vệ ở client, lưu digest khi phù hợp và không xuất hiện trong log?
- [ ] Cookie có Secure/HttpOnly/SameSite và CSRF protection phù hợp?
- [ ] Session ID được rotate sau login/step-up để chống session fixation?
- [ ] JWT kiểm tra chữ ký, issuer, audience, expiry; chiến lược revoke được mô tả rõ?
- [ ] Denylist tồn tại tới expiry; epoch check đọc nguồn đủ mới?
- [ ] Refresh token có rotation, family lineage, atomic consume và reuse detection?
- [ ] Recheck credential version sau KDF và trước khi issue full session?
- [ ] MFA pending state không có quyền truy cập API như full session?
- [ ] Thu hồi MFA/passkey và recovery token được xử lý nguyên tử, có audit?
- [ ] Outbox/pubsub có idempotency, lag monitoring và fallback khi cache stale?
- [ ] Multi-region partition/failover không làm epoch lùi hoặc session đã revoke sống lại?
- [ ] Rate limiting/admission control chạy trước KDF và không phụ thuộc counter stale?
- [ ] Audit/metrics không chứa password, hash đầy đủ, cookie, access/refresh token, OTP hoặc pepper?
- [ ] Đã kiểm thử race reset/login, refresh reuse, logout everywhere, cache miss, DB/KMS outage và JWT còn hạn?
- [ ] Người dùng hiểu rõ logout một thiết bị, logout everywhere và reset password có tác động gì?

### Câu hỏi tự kiểm tra

1. Password KDF và session invalidation bảo vệ hai giai đoạn nào của vòng đời tài khoản?
2. Vì sao đổi password hash không tự thu hồi JWT tự chứa?
3. Khác nhau giữa `password_record_version`, `credential_version` và `session_epoch` là gì?
4. Khi nào rehash kỹ thuật không nên đăng xuất toàn bộ thiết bị?
5. Opaque session ID có lợi gì khi cần revoke ngay?
6. Vì sao JWT TTL ngắn chỉ giới hạn cửa sổ rủi ro chứ không thu hồi tức thì?
7. `jti` denylist phải giữ entry trong bao lâu?
8. Refresh-token rotation ngăn replay thế nào và vì sao cần token family?
9. Hai request refresh cùng lúc có thể tạo race gì nếu không consume nguyên tử?
10. Tại sao cần recheck credential version sau khi Argon2id verify hoàn tất?
11. Vì sao không nên giữ DB row lock trong lúc chạy KDF memory-hard?
12. Outbox pattern giải quyết lỗi nào giữa DB commit và publish revocation event?
13. Pub/sub mất event có thể làm session cũ tiếp tục hoạt động ra sao?
14. Khi region mất kết nối với authoritative session store, thao tác nào nên fail closed?
15. Vì sao pending MFA session không được có scope giống full session?
16. Logout chỉ xóa cookie trên browser có thu hồi bản copy cookie của attacker không?
17. Sau khi MFA factor bị thu hồi, những session nào cần đánh giá lại assurance?
18. Vì sao audit nên phân biệt revoke requested, committed, propagated và observed?
19. Rate limiting có thay thế session invalidation sau password reset không?
20. Hãy thiết kế luồng logout everywhere cho hệ thống dùng JWT access token và rotating refresh token.

**Ghi nhớ:** password hashing bằng **Argon2id, bcrypt, scrypt hoặc PBKDF2** bảo vệ password record trước dò đoán ngoại tuyến; **session invalidation** làm cho quyền đã cấp không còn được sử dụng sau khi credential hoặc trạng thái tài khoản thay đổi. Hãy định nghĩa rõ sự kiện và phạm vi revoke, phân biệt rehash với password change, dùng session store/credential epoch/refresh-token family phù hợp, recheck version trước khi cấp phiên, xử lý cache và đa vùng theo consistency contract, và kiểm thử race condition. Kết hợp cookie an toàn, MFA/passkey, rate limiting, audit và quy trình recovery để bảo vệ toàn bộ vòng đời tài khoản.
