# Thực hành: Xây dựng flow reset mật khẩu an toàn

Trong dự án này, bạn sẽ xây dựng một luồng đặt lại mật khẩu hoàn chỉnh cho ứng dụng web. Người dùng nhập email hoặc tên đăng nhập, nhận liên kết khôi phục qua kênh đã đăng ký, đặt mật khẩu mới và được thông báo khi thao tác hoàn tất. Hệ thống phải bảo vệ token reset, chống dò tìm tài khoản, giới hạn yêu cầu, lưu mật khẩu bằng password KDF phù hợp và thu hồi các phiên cũ theo chính sách.

Đây là bài thực hành tổng hợp của module password hashing. Bạn sẽ kết hợp việc sinh salt, chọn chi phí KDF, xác minh credential, nâng cấp verifier cũ và bảo vệ luồng đăng nhập. Phần triển khai dùng pseudocode và SQL theo hướng PostgreSQL để có thể chuyển sang framework hoặc ngôn ngữ mà dự án đang sử dụng.

## 1. Kết quả cần đạt

Sau khi hoàn thành, bạn có thể:

- Mô tả các trạng thái của một yêu cầu reset từ lúc tiếp nhận đến khi hoàn tất.
- Sinh token reset bằng CSPRNG, lưu digest và chỉ cho phép sử dụng một lần trong thời hạn quy định.
- Thiết kế API không tiết lộ tài khoản có tồn tại hay không.
- Áp dụng rate limit, CSRF protection và kiểm soát các kênh làm lộ token.
- Tạo password hash mới bằng Argon2id hoặc profile KDF được phê duyệt.
- Cập nhật mật khẩu và tiêu thụ token trong một giao dịch nhất quán.
- Thu hồi session/refresh token cũ và ghi audit event không chứa bí mật.
- Kiểm thử các trường hợp token sai, hết hạn, dùng lại, yêu cầu đồng thời và lỗi phụ thuộc.
- Đánh giá khả năng rehash verifier legacy sau lần xác minh thành công.

## 2. Bài toán và phạm vi

Giả sử ứng dụng có chức năng đăng nhập bằng username/email và mật khẩu. Một người dùng quên mật khẩu cần chứng minh quyền kiểm soát kênh khôi phục đã đăng ký trước khi đặt mật khẩu mới. Đội phát triển muốn triển khai tính năng mà không tạo ra một con đường chiếm tài khoản dễ bị lạm dụng.

### 2.1. Yêu cầu chức năng

1. Người dùng có thể gửi yêu cầu reset bằng định danh tài khoản.
2. Hệ thống phản hồi bằng thông báo chung, không xác nhận tài khoản có tồn tại.
3. Nếu yêu cầu hợp lệ và tài khoản đủ điều kiện, hệ thống gửi liên kết đến địa chỉ khôi phục đã xác minh.
4. Liên kết chứa token ngẫu nhiên có thời hạn và chỉ dùng được một lần.
5. Người dùng có thể nhập mật khẩu mới qua trang reset.
6. Sau khi đổi thành công, token được tiêu thụ, các token reset liên quan bị thu hồi và phiên cũ được xử lý theo chính sách.
7. Người dùng nhận thông báo về việc thay đổi mật khẩu.

### 2.2. Yêu cầu bảo mật

- Token reset được sinh từ CSPRNG, có entropy cao, gắn với đúng tài khoản và đúng mục đích.
- Cơ sở dữ liệu chỉ lưu digest token; token gốc chỉ tồn tại đủ lâu để tạo liên kết và gửi thông báo.
- Token có thời hạn ngắn theo chính sách rủi ro và không thể dùng lại.
- Yêu cầu reset không cho phép dò tìm tài khoản hoặc gây khóa tài khoản bằng cách gửi liên tục.
- Mật khẩu mới được lưu bằng KDF chuyên dụng, salt riêng và tham số đã benchmark.
- Không ghi password, token, reset URL hoặc verifier vào log, trace, analytics hay ticket.
- Việc tiêu thụ token và cập nhật credential có tính nguyên tử.
- Các thao tác nhạy cảm được ghi audit và có thể truy vết mà không tiết lộ bí mật.

### 2.3. Ngoài phạm vi

Bài lab không xây dựng hệ thống gửi email production, không thay thế quy trình xác minh danh tính của tổ chức và không tự chọn giá trị tham số KDF cho mọi môi trường. Hãy dùng mail sink hoặc hộp thư thử nghiệm, tài khoản giả lập và profile đã được duyệt.

## 3. Kiến trúc tổng thể

Các thành phần chính:

- **Web client:** hiển thị form quên mật khẩu, form nhập mật khẩu mới và thông báo kết quả.
- **Authentication API:** tiếp nhận yêu cầu, kiểm tra token, cập nhật credential và quản lý session.
- **Credential store:** lưu password verifier và version credential.
- **Reset token store:** lưu digest token, tài khoản, thời điểm hết hạn và trạng thái tiêu thụ.
- **Rate limiter:** giới hạn theo tài khoản đã chuẩn hóa, địa chỉ mạng và các tín hiệu phù hợp.
- **Notification worker:** gửi liên kết reset và thông báo sau khi đổi mật khẩu.
- **Audit/outbox:** ghi sự kiện bền vững để có thể điều tra và theo dõi.
- **KMS/Secrets service (nếu dùng pepper):** quản lý secret ngoài cơ sở dữ liệu credential.

```mermaid
flowchart TD
    A[Người dùng] --> B[Web client]
    B --> C[Authentication API]
    C --> D[Rate limiter]
    C --> E[Reset token store]
    C --> F[Credential store]
    C --> G[Audit outbox]
    G --> H[Audit pipeline]
    E --> I[Notification worker]
    I --> J[Mail provider]
    J --> A
    C --> K[Session service]
```

Luồng yêu cầu reset và luồng hoàn tất reset dùng chung Authentication API nhưng có quyền và trạng thái khác nhau. Notification worker chỉ cần nhận thông tin gửi thư trong thời gian ngắn; không được biến queue thành kho lưu token lâu dài. Audit pipeline nhận sự kiện đã khử dữ liệu nhạy cảm.

## 4. Mô hình dữ liệu

Thiết kế dưới đây là ví dụ để hiểu các ràng buộc. Điều chỉnh kiểu dữ liệu, tên bảng, index và cơ chế session theo hệ thống thực tế.

### 4.1. Bảng credential

```sql
CREATE TABLE account_credentials (
    account_id UUID PRIMARY KEY,
    password_hash TEXT NOT NULL,
    credential_version BIGINT NOT NULL DEFAULT 1,
    password_changed_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);
```

`password_hash` lưu định dạng verifier do thư viện KDF tạo, ví dụ PHC string của Argon2id. Verifier thường chứa thuật toán, tham số, salt và output hash. Không tự tạo chuỗi verifier bằng cách nối các trường tùy ý nếu thư viện đã cung cấp format chuẩn.

`credential_version` tăng mỗi khi mật khẩu hoặc trạng thái credential thay đổi. Nó hỗ trợ ngăn rehash cũ ghi đè mật khẩu mới khi có nhiều request đồng thời.

### 4.2. Bảng token reset

```sql
CREATE TABLE password_reset_tokens (
    id UUID PRIMARY KEY,
    account_id UUID NOT NULL REFERENCES account_credentials(account_id),
    token_digest BYTEA NOT NULL UNIQUE,
    purpose TEXT NOT NULL CHECK (purpose = 'password_reset'),
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    expires_at TIMESTAMPTZ NOT NULL,
    consumed_at TIMESTAMPTZ,
    revoked_at TIMESTAMPTZ,
    request_id UUID NOT NULL
);

CREATE INDEX password_reset_tokens_account_active_idx
    ON password_reset_tokens(account_id, expires_at)
    WHERE consumed_at IS NULL AND revoked_at IS NULL;
```

Không lưu token gốc trong bảng. `token_digest` là digest của token ngẫu nhiên có entropy cao. Bài lab dùng SHA-256 để tra cứu token; vì token được sinh ngẫu nhiên đủ mạnh, không có không gian mật khẩu dễ đoán như password do con người chọn. Nếu tổ chức dùng HMAC với secret riêng cho digest token, phải có thiết kế versioning và rotation tương ứng.

### 4.3. Bảng session

Một hệ thống có thể dùng bảng session, refresh token store hoặc `session_version` trên tài khoản. Dù dùng cách nào, cần có cơ chế để các phiên cũ mất hiệu lực sau reset. Với access token JWT đã phát hành, tăng version trong database chỉ có tác dụng nếu API kiểm tra version hoặc có cơ chế denylist/introspection; JWT hoàn toàn stateless không tự mất hiệu lực chỉ vì password đã đổi.

## 5. Thiết kế token reset

Token reset là bearer credential tạm thời: ai sở hữu token hợp lệ có thể đặt lại mật khẩu. Hãy bảo vệ nó như một bí mật xác thực.

### 5.1. Sinh token

Token nên được sinh bằng CSPRNG với entropy cao. Ví dụ 32 byte ngẫu nhiên tương đương 256 bit trước khi mã hóa Base64URL:

```text
random_bytes = CSPRNG(32 bytes)
token = BASE64URL_NO_PADDING(random_bytes)
token_digest = SHA256(random_bytes)
```

Trong triển khai thực tế, cần thống nhất cách chuẩn hóa token trước khi băm và xác minh. Nếu token được gửi dưới dạng Base64URL, decode thành đúng 32 byte rồi mới tính digest. Từ chối token sai alphabet, sai độ dài hoặc decode lỗi. Không tự dùng UUID thông thường, timestamp, số tăng dần hoặc `Math.random()` làm token reset.

### 5.2. Thời hạn và sử dụng một lần

Chọn thời hạn dựa trên threat model, độ nhạy của tài khoản và trải nghiệm người dùng. Bài lab có thể giả định token hết hạn sau 20 phút để kiểm thử; con số này chỉ là fixture minh họa và phải được thay bằng chính sách đã phê duyệt.

Token chỉ hợp lệ khi:

- Đúng tài khoản và đúng mục đích `password_reset`.
- Chưa hết hạn theo thời gian phía máy chủ.
- Chưa được tiêu thụ.
- Chưa bị thu hồi.
- Digest khớp chính xác.

Không tiêu thụ token khi người dùng chỉ mở trang GET. Email security scanner và link preview có thể tự truy cập liên kết trước người dùng. Chỉ đánh dấu token đã dùng trong thao tác POST hoàn tất reset, cùng giao dịch cập nhật mật khẩu.

### 5.3. Bảo vệ token trong URL và log

Liên kết email thường mang token trong query parameter hoặc path. Cả hai cách đều có thể xuất hiện trong access log, browser history, proxy log, analytics hoặc hệ thống quan sát. Nếu dùng query parameter, cần cấu hình redaction ở mọi lớp và không ghi request URL đầy đủ của endpoint reset. Trang reset nên đặt `Referrer-Policy: no-referrer`, tránh tải tài nguyên bên thứ ba và không gửi URL/token đến analytics.

Một phương án khác là đặt token trong fragment rồi dùng JavaScript gửi token bằng POST để đổi lấy trạng thái reset ngắn hạn; fragment không được gửi trong HTTP request đầu tiên. Cách này làm tăng độ phức tạp client và vẫn cần bảo vệ token khi script đọc nó. Chọn một thiết kế rõ ràng, kiểm thử kỹ và bảo đảm token không đi vào log.

Không đưa token vào tiêu đề email có thể bị lưu rộng, thông báo push hoặc ticket hỗ trợ. Email chỉ gửi liên kết khôi phục đến địa chỉ đã xác minh; không bao giờ gửi mật khẩu hiện tại hoặc mật khẩu mới.

## 6. API contract

Một API tối thiểu có thể gồm ba endpoint:

| Endpoint | Mục đích | Phản hồi chính |
|---|---|---|
| `POST /password/forgot` | Tiếp nhận yêu cầu reset | Thông báo chung, không tiết lộ tài khoản |
| `GET /password/reset` | Hiển thị trang nhập mật khẩu mới | Form; không tiêu thụ token |
| `POST /password/reset` | Xác minh token và cập nhật mật khẩu | Thành công hoặc lỗi liên kết chung |

Nếu hệ thống dùng endpoint kiểm tra token riêng, endpoint đó không được làm lộ trạng thái tài khoản và không được tiêu thụ token chỉ vì một GET. CSRF protection cần áp dụng cho POST theo mô hình session/cookie của ứng dụng. Token reset là một yếu tố bearer trong liên kết, nhưng không tự động thay thế CSRF protection cho các hành động khác của website.

## 7. Bước 1 — Xây dựng endpoint yêu cầu reset

### 7.1. Quy trình xử lý

1. Chuẩn hóa định danh theo đúng quy tắc đăng nhập hiện hành.
2. Áp dụng rate limit theo nhiều chiều: tài khoản/định danh đã chuẩn hóa, IP hoặc subnet phù hợp, thiết bị và tổng lưu lượng.
3. Tra cứu tài khoản bằng cơ chế không tạo khác biệt dễ quan sát.
4. Nếu tài khoản tồn tại và đủ điều kiện, sinh token, lưu digest và tạo yêu cầu gửi email.
5. Đưa thông báo vào hàng đợi bền vững theo chính sách; queue cần có kiểm soát truy cập và thời gian lưu ngắn.
6. Trả cùng một nội dung phản hồi cho tài khoản tồn tại và không tồn tại.

Ví dụ thông báo:

> Nếu thông tin phù hợp với tài khoản, hướng dẫn đặt lại mật khẩu sẽ được gửi đến kênh khôi phục đã đăng ký.

Không trả “email không tồn tại”, “tài khoản bị khóa” hoặc “đã gửi thành công” theo cách phân biệt tài khoản. Có thể dùng cùng status code và cấu trúc phản hồi. Xử lý gửi thư nên bất đồng bộ để giảm khác biệt thời gian giữa hai nhánh.

### 7.2. Pseudocode

```text
POST /password/forgot(identifier):
    normalized = normalize_identifier_for_lookup(identifier)
    apply_rate_limits(normalized, request_network_context)

    account = find_recovery_eligible_account(normalized)

    if account exists:
        raw_token = secure_random_bytes(32)
        encoded_token = base64url(raw_token)
        digest = SHA256(raw_token)
        expires_at = server_now() + configured_reset_ttl

        persist_reset_token(
            account_id = account.id,
            token_digest = digest,
            purpose = "password_reset",
            expires_at = expires_at
        )

        enqueue_recovery_notification(account.verified_recovery_address,
                                      encoded_token)

    return generic_success_response()
```

Đây là pseudocode, không phải đoạn code có thể chạy nguyên trạng. `enqueue_recovery_notification` phải có cơ chế bảo vệ payload và không lưu token lâu hơn mức cần thiết. Nếu queue hoặc mail provider lỗi, hệ thống cần retry có giới hạn và phát cảnh báo; không ghi token vào log để chẩn đoán.

### 7.3. Rate limit và chống lạm dụng

Giới hạn theo IP đơn lẻ không đủ vì attacker có thể phân tán nguồn gửi. Giới hạn theo tài khoản đơn lẻ cũng có thể cho phép một người khác gây từ chối dịch vụ bằng cách liên tục yêu cầu reset cho nạn nhân. Cần kết hợp nhiều chiều, đặt ngưỡng theo lưu lượng bình thường và theo dõi false positive.

Không khóa tài khoản chỉ vì có nhiều yêu cầu reset. Việc khóa có thể trở thành công cụ DoS. Thay vào đó, giới hạn phát hành thông báo, áp dụng backoff, phát hiện bất thường và giữ phản hồi chung. Rate limiter cần dùng trạng thái chia sẻ giữa các instance để tránh mỗi máy chủ có quota riêng không nhất quán.

## 8. Bước 2 — Tạo và lưu token an toàn

Khi tạo token, ghi bản ghi token trong database với digest, account ID, purpose, thời điểm tạo/hết hạn và request ID. Token thô chỉ được chuyển đến notification worker để tạo liên kết và gửi email.

Nếu dùng transactional outbox, tạo bản ghi token và notification intent trong cùng giao dịch. Outbox cần mã hóa hoặc bảo vệ payload có token, giới hạn quyền đọc, không đưa payload vào log và xóa sau khi gửi hoặc hết thời hạn retry. Một phương án an toàn hơn là worker lấy token từ kho tạm có kiểm soát bằng một ID ngắn hạn, thay vì đưa token thô qua nhiều hệ thống.

Chính sách số token đồng thời cần cân bằng bảo mật và khả năng chống DoS. Không nhất thiết phải thu hồi mọi token cũ ngay khi có yêu cầu mới từ một nguồn chưa xác minh, vì attacker có thể liên tục làm vô hiệu liên kết của chủ tài khoản. Có thể cho phép một số lượng nhỏ token còn hiệu lực trong TTL, giới hạn số lần phát hành và thu hồi toàn bộ token còn lại sau khi một lần reset thành công. Chọn quy tắc cụ thể và kiểm thử hành vi khi có nhiều yêu cầu.

## 9. Bước 3 — Trang nhập mật khẩu mới

Trang reset chỉ cần nhận mật khẩu mới, xác nhận mật khẩu mới nếu sản phẩm yêu cầu và token theo thiết kế. Dùng `autocomplete="new-password"` để trình duyệt/password manager nhận biết đây là mật khẩu mới.

```html
<form method="post" action="/password/reset" autocomplete="on">
  <label for="new-password">Mật khẩu mới</label>
  <input
    id="new-password"
    name="new_password"
    type="password"
    autocomplete="new-password"
    required
  >

  <label for="confirm-password">Xác nhận mật khẩu mới</label>
  <input
    id="confirm-password"
    name="new_password_confirmation"
    type="password"
    autocomplete="new-password"
    required
  >

  <button type="submit">Lưu mật khẩu mới</button>
</form>
```

Giao diện phải cho phép paste và mật khẩu dài theo chính sách. Không bắt người dùng tạo mật khẩu theo một quy tắc thành phần tùy tiện chỉ để dễ kiểm tra. Nếu có nút hiện/ẩn mật khẩu, cần giữ nguyên giá trị và focus, không ghi giá trị ra telemetry. Xác nhận mật khẩu ở client chỉ cải thiện UX; backend vẫn phải kiểm tra chính sách và token.

## 10. Bước 4 — Hash mật khẩu mới

### 10.1. Chọn KDF

Ưu tiên Argon2id cho hệ thống mới nếu nền tảng, thư viện và yêu cầu tuân thủ cho phép. Argon2id có các tham số chính là memory cost, time cost và parallelism. Cần benchmark trên phần cứng thực tế để chọn profile bảo đảm khả năng chống dò đoán ngoại tuyến và vẫn đáp ứng SLO.

| KDF | Khi nào có thể gặp | Điểm cần lưu ý |
|---|---|---|
| Argon2id | Lựa chọn ưu tiên cho nhiều hệ thống mới | Hiệu chỉnh memory/time/parallelism, kiểm soát RAM và concurrency |
| bcrypt | Hệ thống legacy hoặc thư viện tương thích | Kiểm tra giới hạn đầu vào theo byte của triển khai, cost và migration |
| scrypt | Hệ thống cần KDF memory-hard và hỗ trợ phù hợp | Quản lý N/r/p, max memory và concurrency |
| PBKDF2 | Ràng buộc tương thích hoặc yêu cầu mật mã cụ thể | Chọn PRF và iteration count theo baseline hiện hành; chủ yếu tốn CPU |

Không so sánh trực tiếp cost giữa các thuật toán. Profile cần được chọn từ benchmark có kiểm soát, đánh giá threat model và chính sách của tổ chức. Không tự dùng giá trị ví dụ trong tài liệu làm production setting.

### 10.2. Hash bằng thư viện

Pseudocode:

```text
function create_password_verifier(password):
    validate_password_policy(password)
    return approved_password_kdf.hash(password, current_profile)
```

Thư viện password hashing nên tự sinh salt ngẫu nhiên riêng và lưu metadata thuật toán/tham số trong verifier format. Không tự tạo salt cố định, không dùng salt chung cho mọi tài khoản và không thay KDF bằng SHA-256/MD5 nhanh. Nếu dùng pepper, phải áp dụng theo thiết kế được phê duyệt và quản lý secret ngoài database.

### 10.3. Chính sách mật khẩu

Backend cần kiểm tra độ dài và giới hạn input nhất quán, từ chối mật khẩu phổ biến hoặc đã bị lộ theo chính sách, cho phép password manager tạo chuỗi mạnh và không cắt chuỗi âm thầm. Quy tắc Unicode/normalization phải nhất quán giữa đăng ký, login, change và reset. Tránh thay đổi normalization cho credential cũ nếu chưa có kế hoạch tương thích.

## 11. Bước 5 — Xác minh và tiêu thụ token nguyên tử

Đây là bước quan trọng nhất của flow. Kiểm tra token rồi cập nhật mật khẩu ở các giao dịch tách rời có thể cho phép hai request đồng thời dùng cùng token hoặc làm token bị tiêu thụ dù cập nhật credential thất bại.

### 11.1. Giao dịch hoàn tất reset

Trình tự logic:

1. Decode và kiểm tra hình dạng token; tính digest từ raw token.
2. Bắt đầu transaction.
3. Tìm và khóa bản ghi token bằng digest.
4. Kiểm tra purpose, expiry, consumed và revoked.
5. Tạo password verifier mới theo profile hiện hành.
6. Cập nhật credential và tăng `credential_version`.
7. Đánh dấu token hiện tại đã consumed.
8. Thu hồi các reset token còn hiệu lực khác của tài khoản.
9. Tăng session version hoặc thu hồi session/refresh token theo thiết kế.
10. Thêm audit event vào outbox.
11. Commit transaction.
12. Sau commit, gửi thông báo bảo mật và chuyển event qua pipeline.

### 11.2. SQL minh họa

```sql
BEGIN;

SELECT id, account_id, expires_at, consumed_at, revoked_at
FROM password_reset_tokens
WHERE token_digest = :token_digest
  AND purpose = 'password_reset'
FOR UPDATE;

-- Ứng dụng kiểm tra bản ghi tồn tại, chưa hết hạn,
-- chưa consumed và chưa revoked trước khi tiếp tục.

UPDATE account_credentials
SET password_hash = :new_password_hash,
    credential_version = credential_version + 1,
    password_changed_at = CURRENT_TIMESTAMP,
    updated_at = CURRENT_TIMESTAMP
WHERE account_id = :account_id;

UPDATE password_reset_tokens
SET consumed_at = CURRENT_TIMESTAMP
WHERE id = :token_id
  AND consumed_at IS NULL
  AND revoked_at IS NULL;

UPDATE password_reset_tokens
SET revoked_at = CURRENT_TIMESTAMP
WHERE account_id = :account_id
  AND id <> :token_id
  AND consumed_at IS NULL
  AND revoked_at IS NULL;

INSERT INTO audit_outbox(event_type, payload, created_at)
VALUES ('password_reset.completed', :sanitized_audit_payload,
        CURRENT_TIMESTAMP);

COMMIT;
```

SQL trên là khung minh họa, cần bổ sung kiểm tra row count và rollback nếu bất kỳ điều kiện nào không đạt. Có thể dùng stored procedure hoặc transaction trong application layer. Cần khóa theo thứ tự nhất quán để tránh deadlock. Không được commit nếu token không hợp lệ hoặc thao tác consume không cập nhật đúng một bản ghi.

Nếu password KDF tốn tài nguyên và không muốn giữ transaction mở trong thời gian hash, có thể tính verifier sau khi đọc token candidate nhưng trước transaction cuối; tuy nhiên khi đó phải khóa/kiểm tra lại token và credential version trong transaction trước khi commit. Không được tin kết quả kiểm tra trước transaction nếu trạng thái token có thể thay đổi trong lúc hash.

### 11.3. Xử lý request đồng thời

Hai request có thể gửi cùng token gần như cùng lúc. Khóa hàng token hoặc atomic conditional update phải bảo đảm chỉ một request thành công. Request còn lại nhận kết quả thất bại chung. Không cho phép hai lần đổi mật khẩu cùng commit từ một token.

Nếu reset và login rehash chạy đồng thời, rehash phải dùng CAS theo credential version. Reset thành công tăng version; rehash cũ không thể ghi đè password hash vừa đặt. Đây là lý do `credential_version` phải được kiểm tra trong thao tác cập nhật.

## 12. Bước 6 — Thu hồi session và thông báo

Sau khi đổi mật khẩu, chính sách thường yêu cầu đăng xuất các phiên khác hoặc tất cả phiên hiện có. Cách thực hiện phụ thuộc kiến trúc:

- Với session lưu server-side: xóa hoặc revoke session của tài khoản trong transaction hoặc quy trình có thể retry.
- Với refresh token: revoke toàn bộ token family liên quan; yêu cầu xác thực lại.
- Với access JWT ngắn hạn: tăng session/credential version và kiểm tra version ở API, dùng introspection hoặc denylist khi cần thu hồi ngay. JWT stateless không tự bị thu hồi chỉ bằng cách đổi mật khẩu trong database.
- Với API key hoặc service credential: xử lý theo chính sách riêng; không mặc định reset mật khẩu người dùng sẽ thu hồi mọi credential máy móc.

Gửi thông báo đến địa chỉ đã xác minh sau khi transaction commit. Nội dung nên nêu thời điểm đổi mật khẩu và cách liên hệ hỗ trợ nếu người dùng không thực hiện thao tác. Không gửi password, token reset hoặc verifier. Email thông báo thất bại không nên rollback mật khẩu đã đổi; dùng outbox/retry và cảnh báo vận hành.

## 13. Bước 7 — Audit và quan sát vận hành

Audit event nên có các trường tối thiểu:

```json
{
  "event_id": "evt_example_001",
  "occurred_at": "2026-11-29T12:00:00Z",
  "action": "password_reset.completed",
  "subject_ref": "acct_example_42",
  "outcome": "success",
  "reason_code": "valid_single_use_token",
  "request_id": "req_example_81",
  "credential_policy_version": "password-policy-v3",
  "password_hash_scheme": "argon2id"
}
```

Đây là dữ liệu giả. Audit không được chứa password, token gốc, reset URL, token digest, salt, verifier đầy đủ hoặc pepper. `subject_ref` cần là định danh nội bộ hoặc giá trị giả danh theo chính sách. Không đưa email/IP đầy đủ vào mọi event nếu không cần thiết.

Metric hữu ích:

| Metric | Mục đích |
|---|---|
| `password_reset_requests_total` | Theo dõi tổng yêu cầu theo outcome tổng hợp |
| `password_reset_tokens_created_total` | Theo dõi token được tạo |
| `password_reset_tokens_rejected_total{reason}` | Theo dõi token sai, hết hạn, dùng lại hoặc bị thu hồi |
| `password_reset_completed_total` | Theo dõi reset thành công |
| `password_reset_delivery_failures_total` | Theo dõi lỗi gửi thông báo |
| `password_reset_rate_limited_total` | Theo dõi yêu cầu bị giới hạn |
| `password_kdf_duration_seconds` | Theo dõi thời gian hash/verify |
| `password_reset_outbox_lag_seconds` | Theo dõi độ trễ chuyển event/thông báo |

Metric label chỉ nên là environment, service, profile, outcome và reason code có cardinality thấp. Không dùng account ID, email, token hoặc request ID làm label.

## 14. Bước 8 — Xử lý lỗi và phản hồi người dùng

| Tình huống | Hành vi backend | Phản hồi giao diện |
|---|---|---|
| Tài khoản không tồn tại | Không gửi thư; ghi nhận event nội bộ tối thiểu | Thông báo chung như nhánh hợp lệ |
| Tài khoản tồn tại | Tạo token và enqueue thông báo | Cùng thông báo chung |
| Vượt rate limit | Không phát hành thêm token; áp dụng backoff | Thông báo chung hoặc giới hạn theo chính sách mà không tiết lộ tài khoản |
| Token sai định dạng | Từ chối trước khi truy vấn/KDF | Liên kết không hợp lệ hoặc đã hết hạn |
| Token hết hạn/đã dùng | Từ chối, ghi reason code | Hướng dẫn yêu cầu liên kết mới |
| Password policy không đạt | Không tiêu thụ token | Hiển thị quy tắc cần đáp ứng, giữ form theo chính sách |
| KDF hoặc database lỗi | Rollback transaction; cảnh báo vận hành | Thông báo thử lại sau, không lộ chi tiết nội bộ |
| Gửi email thất bại | Retry có giới hạn, cảnh báo; không log token | Vẫn giữ phản hồi chung khi nhận request |
| Audit pipeline tạm lỗi | Giữ event trong outbox và retry | Không tiết lộ lỗi hạ tầng |

Không trả stack trace, tên bảng, thông tin tài khoản hoặc trạng thái token chi tiết cho client. Các reason code chi tiết chỉ dành cho hệ thống nội bộ có phân quyền.

## 15. Kế hoạch kiểm thử

Kiểm thử cả nghiệp vụ, bảo mật, concurrency, khả năng phục hồi và trải nghiệm người dùng. Dùng tài khoản, email, password và token giả lập trong môi trường được phép.

| ID | Ca kiểm thử | Kết quả mong đợi |
|---|---|---|
| T01 | Yêu cầu reset cho tài khoản tồn tại | Phản hồi chung; token digest được lưu; email được enqueue |
| T02 | Yêu cầu reset cho tài khoản không tồn tại | Phản hồi giống T01 về nội dung và cấu trúc |
| T03 | So sánh thời gian hai nhánh | Không có chênh lệch dễ khai thác; xử lý bất đồng bộ phù hợp |
| T04 | Vượt rate limit theo account/IP | Không phát hành vô hạn token; không khóa tài khoản |
| T05 | Token ngẫu nhiên hợp lệ | Có thể mở form và hoàn tất một lần |
| T06 | Token sai alphabet hoặc decode lỗi | Bị từ chối trước khi tra cứu token |
| T07 | Token hết hạn | Không cập nhật credential |
| T08 | Token đã consumed | Không thể dùng lần hai |
| T09 | Token bị revoked | Không thể dùng |
| T10 | Hai POST đồng thời cùng token | Tối đa một request thành công |
| T11 | Reset và rehash-on-login đồng thời | Rehash cũ không ghi đè credential mới |
| T12 | Password mới không đạt policy | Token vẫn còn hiệu lực theo chính sách retry |
| T13 | Lỗi khi tính KDF | Không consume token hoặc commit credential dở dang |
| T14 | Lỗi database giữa transaction | Rollback toàn bộ thay đổi liên quan |
| T15 | Email provider lỗi sau commit | Mật khẩu vẫn được đổi; thông báo được retry |
| T16 | Audit sink tạm ngừng | Outbox giữ event và chuyển tiếp sau |
| T17 | Reset thành công | Session/refresh token cũ bị xử lý theo chính sách |
| T18 | Kiểm tra log, trace, analytics | Không có password, token, reset URL, hash hoặc salt |
| T19 | Password manager | Trường mới có `autocomplete="new-password"`, cho phép paste |
| T20 | Mật khẩu Unicode và dài | Xử lý nhất quán, không cắt chuỗi ngoài chính sách |
| T21 | KDF profile legacy | Verify theo metadata; rehash khi thành công nếu cần |
| T22 | Parser nhận tham số KDF quá lớn | Từ chối trước khi cấp phát tài nguyên lớn |
| T23 | Link scanner mở GET | Token không bị tiêu thụ |
| T24 | Nhiều yêu cầu reset liên tục | Hành vi rate limit và token concurrency theo policy |

### 15.1. Kiểm thử property và invariant

Ngoài các ca cụ thể, hãy kiểm tra các invariant:

- Một token không thể tạo ra hai lần reset thành công.
- Token không hợp lệ hoặc hết hạn không làm thay đổi credential.
- Mỗi reset thành công làm tăng credential version.
- Password hash mới luôn theo profile hiện hành.
- Reset không thể bị một rehash cũ ghi đè.
- Audit event không chứa secret.
- Mọi token còn hiệu lực sau một reset thành công đều bị xử lý theo chính sách đã định.
- GET hoặc link preview không tiêu thụ token.

## 16. Checklist bảo mật trước khi hoàn thành

- [ ] Token được sinh bằng CSPRNG với entropy cao và có đúng mục đích.
- [ ] Chỉ lưu digest token; token thô không xuất hiện trong database log, app log hoặc trace.
- [ ] Token có TTL được phê duyệt, trạng thái consumed/revoked và kiểm tra phía server.
- [ ] GET không tiêu thụ token; POST dùng token một lần và chống request đồng thời.
- [ ] Phản hồi forgot password không tiết lộ tài khoản tồn tại hay không.
- [ ] Rate limit đa chiều, không khóa tài khoản chỉ vì yêu cầu reset.
- [ ] Reset URL được redaction; trang có `Referrer-Policy: no-referrer` và không tải analytics bên thứ ba.
- [ ] Form dùng `autocomplete="new-password"`, hỗ trợ paste và password manager.
- [ ] Password mới được hash bằng KDF chuyên dụng với salt riêng và profile đã benchmark.
- [ ] Password hash, salt, pepper và token không được ghi vào audit/telemetry.
- [ ] Token consume, credential update, session version và audit outbox có tính nhất quán.
- [ ] Session/refresh token cũ được revoke hoặc yêu cầu xác thực lại theo kiến trúc.
- [ ] Notification sau reset không chứa bí mật và có retry sau commit.
- [ ] Parser verifier legacy giới hạn tham số trước khi chạy KDF.
- [ ] Có test token hết hạn, dùng lại, race, rollback, mail failure và log redaction.
- [ ] Có dashboard và cảnh báo cho reset volume, KDF latency, rate limit, delivery failure và outbox lag.

## 17. Sản phẩm bàn giao

Khi kết thúc lab, nhóm cần bàn giao:

1. Sơ đồ kiến trúc và sequence flow của forgot/reset.
2. Schema credential và reset token cùng index/constraint.
3. API contract cho ba endpoint chính.
4. Pseudocode hoặc implementation của token generation, digest lookup, KDF hash/verify và transaction reset.
5. Cấu hình rate limit, token TTL, password policy và KDF profile đã được phê duyệt cho môi trường lab.
6. Chính sách session/refresh token invalidation.
7. Audit event schema và dashboard metric.
8. Test report bao gồm concurrency, failure injection và kiểm tra secret leakage.
9. Runbook vận hành, rollback và xử lý sự cố.
10. Bảng các giả định, giới hạn và quyết định còn cần owner phê duyệt.

## 18. Tiêu chí nghiệm thu

Lab được xem là hoàn thành khi:

- Người dùng có thể yêu cầu reset và nhận liên kết trong môi trường thử nghiệm.
- Phản hồi không tiết lộ tài khoản có tồn tại.
- Token ngẫu nhiên có digest-at-rest, TTL, purpose và single-use enforcement.
- Token không bị tiêu thụ khi GET hoặc link scanner truy cập.
- Password mới được lưu bằng profile KDF đã phê duyệt; salt được sinh riêng.
- Hai request cùng token không thể cùng thành công.
- Reset không bị rehash cũ ghi đè.
- Session cũ được xử lý đúng chính sách.
- Audit event và notification không làm lộ bí mật.
- Bộ kiểm thử quan trọng chạy đạt và có bằng chứng.
- Nhóm có thể giải thích các quyết định về token, KDF, rate limit, session và rollback.

## 19. Câu hỏi tự đánh giá

1. Vì sao token reset cần entropy cao và chỉ lưu digest trong database?
2. Vì sao SHA-256 có thể dùng để digest token ngẫu nhiên nhưng không phù hợp để lưu password verifier?
3. Tại sao phản hồi forgot password cần giống nhau với tài khoản tồn tại và không tồn tại?
4. Vì sao không nên tiêu thụ token khi trình duyệt chỉ mở trang GET?
5. Điều gì có thể xảy ra nếu hai request cùng sử dụng một token đồng thời?
6. Vì sao cập nhật password hash và consumed state cần cùng transaction?
7. Khi nào cần rehash verifier cũ và vì sao chỉ thực hiện sau verify thành công?
8. Tại sao reset mật khẩu không tự động thu hồi JWT stateless đã phát hành?
9. Những lớp nào có thể ghi lộ token từ reset URL?
10. Các metric nào giúp phân biệt KDF chậm với queue hoặc mail provider chậm?

Khi hoàn thành dự án, bạn đã xây được một flow reset có thể giải thích, kiểm thử và vận hành. Luồng này kết nối đúng trách nhiệm của frontend, authentication API, password KDF, token store, session service và audit pipeline; mỗi thành phần đều có giới hạn rõ ràng và bằng chứng để xác minh hành vi.
