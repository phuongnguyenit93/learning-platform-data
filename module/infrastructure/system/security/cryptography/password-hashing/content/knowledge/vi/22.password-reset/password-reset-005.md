# One-time use

Trong luồng **đặt lại mật khẩu** (*password reset*), người dùng có thể đã quên mật khẩu hiện tại. Máy chủ cần một bằng chứng khôi phục khác, thường là **đường dẫn chứa reset token** gửi tới một kênh đã đăng ký. Token này có quyền rất nhạy cảm: người giữ nó có thể thiết lập mật khẩu mới, nên **không được phép sử dụng lại sau khi đã hoàn tất một lần đặt lại**.

**One-time use** (chỉ dùng một lần) nghĩa là cùng một bằng chứng reset **chỉ có thể dẫn tới tối đa một lần thay đổi thông tin xác thực thành công**. Một request thứ hai, dù gửi đồng thời, được phát lại sau vài giây hay sau khi người dùng đã hoàn tất reset, không được cập nhật mật khẩu thêm lần nữa.

Bài **“One-time use”** thuộc chương **Đặt lại mật khẩu** của module `SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING`. Nội dung giải thích vòng đời token, tính nguyên tử khi tiêu thụ token, thiết kế lưu trữ, xử lý replay/race/timeout, kết hợp với Argon2id, bcrypt, scrypt, PBKDF2 và bảo vệ endpoint. Đây là bài về **an toàn của bằng chứng khôi phục và thao tác thay đổi mật khẩu**, không chỉ là cách tạo một chuỗi token ngẫu nhiên.

> **Nguyên tắc cốt lõi:** Token phải **khó đoán, có thời hạn, gắn với đúng tài khoản và mục đích, chỉ dùng được một lần**, và việc đánh dấu token đã dùng phải **nhất quán với việc ghi password hash mới**. Token còn hiệu lực không đồng nghĩa nó đã được xác thực đủ để sử dụng trong mọi ngữ cảnh.

## 1. One-time use giải quyết rủi ro gì?

Nếu một reset token vẫn dùng được sau lần đặt lại đầu tiên, ai đó đã giữ bản sao token có thể dùng lại để **đổi mật khẩu lần nữa**, ngay cả khi người dùng hợp pháp đã nghĩ rằng quá trình khôi phục kết thúc. Token có thể bị sao chép từ email, lịch sử trình duyệt, log truy cập, bộ nhớ clipboard hoặc một thiết bị bị lộ.

### 1.1. Kịch bản replay

```text
T0: Máy chủ phát hành token R cho tài khoản A
T1: Người dùng mở link, đặt mật khẩu mới P1 bằng R
T2: Hệ thống cập nhật password_hash(P1)
T3: Kẻ tấn công có bản sao R gửi yêu cầu đặt mật khẩu thành P2

HỆ THỐNG SAI:
  R vẫn hợp lệ đến khi hết hạn -> mật khẩu bị đổi thành P2

HỆ THỐNG ĐÚNG:
  R đã tiêu thụ khi commit thay đổi P1 -> yêu cầu T3 bị từ chối
```

**Hết hạn (*expiration*)** và **dùng một lần (*single-use*)** là hai điều kiện **độc lập**:

- Token **chưa hết hạn** vẫn phải bị từ chối nếu đã tiêu thụ.
- Token **chưa sử dụng** vẫn phải bị từ chối nếu đã hết hạn hoặc bị thu hồi.
- Token đã được mở trên trình duyệt **không tự động có nghĩa là đã sử dụng**: chỉ hành động được xác nhận và kiểm tra đầy đủ mới nên tiêu thụ token.
- Token hết hạn hoặc đã dùng **không được kích hoạt lại** chỉ bằng cách kéo dài `expires_at` hoặc đặt lại `used_at = NULL`.

### 1.2. Mô hình đe dọa

| Đối thủ/điều kiện | Điều họ có thể làm | Vai trò của one-time use |
| --- | --- | --- |
| Người đã xem bản sao link reset | Gửi lại token sau khi người dùng dùng xong | Token đã tiêu thụ sẽ không được chấp nhận nữa |
| Hai request cùng token gửi song song | Cùng tìm cách đổi mật khẩu | Chỉ **một giao dịch** được phép thành công |
| Link bị lưu trong log/analytics | Người có quyền đọc log có thể lấy token trước khi dùng | Single-use giúp hạn chế replay sau khi tiêu thụ nhưng **không cứu được token còn hiệu lực đã lộ** |
| Người đoán token bằng brute force | Thử hàng loạt token ứng viên | Cần **entropy cao, rate limiting, expiration**; one-time use không đủ |
| Người dùng làm mới trang/gửi lại form | Vô tình POST lại cùng token | Request sau không được đổi mật khẩu tiếp |
| Email security scanner mở link | Tự động thực hiện request GET | **GET không được tiêu thụ token**; cần hành động xác nhận tường minh |
| DB hoặc mạng gặp lỗi ở commit | Client không biết reset đã thành công chưa | Cần transaction, đối soát và phản hồi an toàn |

One-time use không thể tự bảo vệ nếu đối thủ **đánh cắp token trước khi chủ tài khoản sử dụng và dùng trước**. Do đó token phải được coi là **bearer credential** có quyền cao, cần giữ bí mật trong cả quá trình phát hành, vận chuyển, nhập lại và xóa bỏ.

## 2. Vòng đời của một reset token

Một mô hình đơn giản có các trạng thái:

| Trạng thái | Định nghĩa | Có thể hoàn tất reset? |
| --- | --- | --- |
| **ISSUED / ACTIVE** | Đã phát hành, chưa dùng, chưa bị thu hồi, còn thời hạn | Có, nếu mọi điều kiện khác hợp lệ |
| **CONSUMED** | Đã được dùng trong một transaction đặt lại mật khẩu thành công | **Không** |
| **EXPIRED** | Thời điểm hết hạn đã qua | **Không** |
| **REVOKED** | Đã bị hủy theo chính sách: reset mới, đổi mật khẩu, ứng phó sự cố... | **Không** |

`EXPIRED` đôi khi là **trạng thái suy ra** từ `expires_at` chứ không cần cập nhật hàng trong DB ngay khi đến giờ. Một số hệ thống thêm trạng thái `PENDING` cho nhiều bước xác minh, nhưng việc chuyển sang thành công vẫn phải có **điểm tiêu thụ nguyên tử**.

```mermaid
flowchart TD
    A[Phát hành token ngẫu nhiên] --> B[ACTIVE]
    B --> C{Yêu cầu đặt lại?}
    C -->|Không, hết hạn| D[EXPIRED]
    C -->|Thu hồi theo chính sách| E[REVOKED]
    C -->|Có, qua kiểm tra| F[Transaction tiêu thụ token và ghi hash mới]
    F -->|Commit thành công| G[CONSUMED]
    F -->|Rollback| H[Trở lại trạng thái trước transaction nếu còn hợp lệ]
    G --> I[Replay bị từ chối]
    D --> I
    E --> I
```

Một **bất biến quan trọng**:

\[
\text{Số lần thay đổi mật khẩu thành công được ủy quyền bởi một token} \leq 1.
\]

Không đủ để ứng dụng gọi `SELECT token`, thấy `used_at IS NULL` rồi sau đó độc lập gọi `UPDATE password_hash`. Giữa hai lệnh có thể có một request khác thực hiện cùng việc. Hành động kiểm tra và **đánh dấu tiêu thụ** cần được bảo vệ bằng transaction/điều kiện cập nhật nguyên tử.

## 3. Sinh token thế nào để đủ khó đoán?

Đối với **reset link**, ưu tiên token ngẫu nhiên, không có cấu trúc suy đoán, được tạo từ **CSPRNG** (*cryptographically secure pseudorandom number generator*). Ví dụ một token **32 byte ngẫu nhiên** cung cấp 256 bit không gian ngẫu nhiên danh nghĩa trước khi mã hóa để gắn vào link.

\[
\text{Không gian giá trị của token 32 byte ngẫu nhiên}=2^{256}.
\]

Con số này là độ rộng không gian token, **không phải entropy mật khẩu của người dùng**. Chỉ cần xác định token là dãy byte ngẫu nhiên, không sinh từ email, tên người dùng, timestamp, bộ đếm hoặc đầu ra `random.random()`.

### 3.1. Python: sinh reset token và biểu diễn Base64url

```python
import base64
import secrets


def new_reset_token() -> tuple[str, bytes]:
    raw = secrets.token_bytes(32)
    encoded = base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")
    return encoded, raw


token_for_delivery, raw_bytes = new_reset_token()
assert len(raw_bytes) == 32
assert len(token_for_delivery) == 43  # 32 byte -> 43 ký tự không padding
```

`Base64url` chỉ **biểu diễn** token thành ký tự thuận tiện cho URL; không mã hóa bảo mật. **Không** dùng `token_for_delivery` trong log, analytics, trace, demo kết quả chạy hoặc biến URL được công khai. Giá trị token thật cần gửi **qua một kênh khôi phục được phép** và được dùng làm bằng chứng xác thực duy nhất trong thao tác reset.

### 3.2. So sánh reset link với mã OTP ngắn

| Loại bằng chứng | Đặc điểm | Yêu cầu bổ sung |
| --- | --- | --- |
| **Token reset ngẫu nhiên dài** | Không gian đoán rất lớn; thích hợp cho link | Giữ bí mật khi truyền, thời hạn ngắn, single-use, token hashing khi lưu |
| **Mã 6 chữ số** | Có khoảng một triệu khả năng; có thể bị thử trực tuyến | Giới hạn số lần thử nghiêm ngặt, gắn với tài khoản/thao tác, thời hạn ngắn, single-use; cân nhắc lưu bằng HMAC/thiết kế chống đoán ngoại tuyến |
| **Mã dựa trên timestamp/email** | Dễ dự đoán nếu thiếu bí mật và cấu trúc phù hợp | **Không dùng làm reset token** theo công thức tự chế |

Một mã OTP ngắn và một token reset 256 bit **không có mức bảo vệ tương đương**. Với mã ngắn, chỉ dựa vào `SHA256(code)` trong DB cũng có thể cho phép thử toàn bộ không gian nếu DB bị lộ; cần thiết kế bổ sung về bí mật máy chủ và giới hạn thử. Với token reset thực sự ngẫu nhiên và có entropy cao, việc lưu bản băm nhanh có thể phù hợp hơn nhiều, như phần tiếp theo.

## 4. Lưu reset token khác lưu mật khẩu

Một **mật khẩu do người dùng chọn** thường có entropy thấp, nên không được lưu bằng MD5/SHA-256 thuần mà cần **Argon2id, scrypt, bcrypt hoặc PBKDF2-HMAC** với salt và chi phí được cấu hình.

Một **reset token ngẫu nhiên 32 byte** lại có entropy rất cao. Trong mô hình này, có thể lưu **SHA-256 của token** (hoặc HMAC theo thiết kế của hệ thống) để tra cứu và so sánh, thay vì lưu token bản rõ. Nếu DB chỉ lộ digest, đối thủ vẫn phải tìm tiền ảnh của token ngẫu nhiên có không gian cực lớn.

**Phân biệt tuyệt đối:**

- `SHA256(user_password)` để lưu mật khẩu: **không phù hợp**, quá nhanh cho mật khẩu dễ đoán.
- `SHA256(random_256_bit_reset_token)` để lưu một **bearer token ngẫu nhiên cao entropy**: có thể phù hợp, vì rủi ro đoán token khác bản chất với đoán mật khẩu.
- `SHA256(six_digit_code)` khi mã chỉ có 6 chữ số: **không đủ nếu lộ DB mà không có kiểm soát bổ sung**.

### 4.1. Dùng digest làm khóa tra cứu

```python
import hashlib


def token_digest(raw: bytes) -> bytes:
    if len(raw) != 32:
        raise ValueError("Định dạng reset token không hợp lệ")
    return hashlib.sha256(raw).digest()


raw_secret = secrets.token_bytes(32)
digest_for_database = token_digest(raw_secret)

assert len(digest_for_database) == 32
```

Database có thể đặt unique index trên `token_digest`. Lúc người dùng gửi token, server giải mã theo format đã quy định, tính digest và tìm bản ghi tương ứng. Không cần lưu **token bản rõ** trong bảng token đang hoạt động.

Nếu hệ thống dùng HMAC để tra cứu thay vì SHA-256, khóa HMAC phải được giữ trong hệ thống quản lý bí mật phù hợp, không lưu cạnh token digest; phải có chiến lược xoay vòng và xử lý khi mất khóa. Không tự thêm pepper mà không có thiết kế vòng đời.

### 4.2. Lưu token dạng hash không cứu được mọi tình huống rò rỉ

Vì token là **bearer credential**, ai có **chuỗi token gốc** trước khi nó hết hạn hoặc được dùng có thể nộp yêu cầu reset. Hash token trong DB làm giảm rủi ro từ việc lộ **chỉ bảng token hash**, nhưng không bảo vệ trước log chứa URL token, email bị chiếm hoặc script trên trang reset đọc được URL.

Do đó cần cả **bí mật khi vận chuyển** và **one-time use**, không xem token hashing là biện pháp duy nhất.

## 5. Gắn token với đúng tài khoản, mục đích và thời hạn

Mỗi token cần có **scope** rõ ràng:

- **Mục đích:** chỉ dùng để `password_reset`, không được chấp nhận ở API xác minh email, đăng nhập, đổi số điện thoại hay cấp refresh token.
- **Tài khoản:** token gắn với một `account_id` cụ thể ở phía server; client không được tự thay account ID trong request để chọn tài khoản khác.
- **Thời hạn:** kiểm tra `expires_at` **tại thời điểm sử dụng**, không chỉ khi mở link.
- **Trạng thái:** chưa tiêu thụ, chưa thu hồi, thuộc chính sách hiện hành.
- **Phiên bản credential (nếu thiết kế):** gắn với trạng thái mật khẩu lúc phát hành, để một token cũ không thể được dùng sau khi mật khẩu đã thay đổi bằng một đường khác.

Với email khôi phục, thời hạn thường được chọn ngắn theo mức rủi ro và trải nghiệm người dùng; một khoảng như **15–60 phút chỉ là ví dụ để phân tích**, không phải con số bắt buộc cho mọi hệ thống. Chính sách phải xét thời gian gửi email, thiết bị và khả năng lạm dụng. Không cấp token có thời hạn vô hạn.

### 5.1. Có nên vô hiệu hóa token cũ khi yêu cầu token mới?

Có thể chọn chính sách **chỉ một token đang hoạt động cho một tài khoản**, hoặc cho phép nhiều token ngắn hạn trong một khoảng thời gian nếu phục vụ UX. Điều cần bất biến là:

1. **Mỗi token riêng lẻ chỉ có tối đa một lần dùng thành công**.
2. **Khi mật khẩu được đổi thành công**, nên vô hiệu hóa mọi token reset đang chờ liên quan đến trạng thái credential cũ.
3. Việc yêu cầu gửi thêm email **không được cho phép đối thủ vô hiệu hóa liên tục luồng khôi phục** của người dùng nếu không có kiểm soát lạm dụng.

Không có chính sách phát hành lại duy nhất phù hợp mọi sản phẩm; nhưng logic vô hiệu hóa token và tăng `credential_version` cần được định nghĩa, kiểm thử và phối hợp với giao dịch cập nhật mật khẩu.

## 6. Lược đồ database minh họa cho single-use

Một schema tối giản dạng PostgreSQL:

```sql
CREATE TABLE account_credentials (
    account_id          UUID PRIMARY KEY,
    password_hash       TEXT NOT NULL,
    credential_version  BIGINT NOT NULL DEFAULT 1,
    changed_at          TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE password_reset_tokens (
    reset_id                   UUID PRIMARY KEY,
    account_id                 UUID NOT NULL
                               REFERENCES account_credentials(account_id),
    token_digest               BYTEA NOT NULL UNIQUE,
    issued_credential_version  BIGINT NOT NULL,
    issued_at                  TIMESTAMPTZ NOT NULL,
    expires_at                 TIMESTAMPTZ NOT NULL,
    consumed_at                TIMESTAMPTZ,
    revoked_at                 TIMESTAMPTZ,
    purpose                    TEXT NOT NULL DEFAULT 'password_reset',

    CONSTRAINT reset_token_purpose_chk
        CHECK (purpose = 'password_reset'),
    CONSTRAINT reset_token_expiry_chk
        CHECK (expires_at > issued_at)
);

CREATE INDEX password_reset_tokens_account_idx
    ON password_reset_tokens (account_id);
```

Đây là **schema phục vụ học tập**, chưa chứa các yêu cầu quản trị tài khoản, lịch sử giao dịch, hạn mức tạo token, cleanup/retention, mã hóa dữ liệu nhạy cảm trong outbox hoặc đầy đủ cơ chế session revocation.

| Cột | Ý nghĩa khi xác minh |
| --- | --- |
| `token_digest` | Hash của token 32 byte ngẫu nhiên để tra cứu; không phải token gốc |
| `account_id` | Tài khoản duy nhất token có quyền đặt lại |
| `issued_credential_version` | Phiên bản password credential khi token được phát hành |
| `expires_at` | Mốc hết hạn bắt buộc kiểm tra ở server |
| `consumed_at` | Dấu ghi nhận token đã được tiêu thụ thành công |
| `revoked_at` | Dấu token bị hủy do chính sách hoặc đổi mật khẩu |
| `purpose` | Giới hạn mục đích; không cho dùng qua endpoint khác |

**Không** dùng flag `is_used` chỉ trong bộ nhớ application instance nếu hệ thống có nhiều worker: instance khác có thể nhìn thấy trạng thái cũ, và tiến trình restart làm mất thông tin. Trạng thái sử dụng phải nằm trong nguồn dữ liệu có bảo đảm nguyên tử và bền vững tương ứng với thay đổi credential.

## 7. Kiểm tra rồi đánh dấu đã dùng: lỗi race kinh điển

Đoạn pseudocode dưới đây **không an toàn**:

```text
token_record = db.find_reset_token(digest)
if token_record is not None and not token_record.used:
    db.update_password(account, new_hash)
    db.mark_token_used(token_record.id)
```

Hai request có thể xen kẽ:

```text
Request A                  Request B
---------                  ---------
SELECT token -> unused
                           SELECT token -> unused
UPDATE password = P_A
                           UPDATE password = P_B
UPDATE token.used = true
                           UPDATE token.used = true

Cả A và B có thể nghĩ mình thành công.
```

Kể cả khi `mark_token_used()` là cập nhật nguyên tử, **đặt nó sau UPDATE password** là quá muộn để ngăn hai request cùng đổi mật khẩu. Cần một **điểm giành quyền sử dụng** token được bảo vệ bởi DB, và tất cả cập nhật credential liên quan phải thuộc **cùng một transaction**.

### 7.1. Atomic consume trong PostgreSQL

Một giải pháp là dùng `UPDATE ... WHERE consumed_at IS NULL ... RETURNING`:

```sql
-- Thực hiện bên trong MỘT transaction.
UPDATE password_reset_tokens
SET consumed_at = CURRENT_TIMESTAMP
WHERE token_digest = :token_digest
  AND purpose = 'password_reset'
  AND consumed_at IS NULL
  AND revoked_at IS NULL
  AND expires_at > CURRENT_TIMESTAMP
RETURNING reset_id, account_id, issued_credential_version;
```

Nếu câu lệnh trả **đúng một hàng**, transaction đã giành quyền tiêu thụ token. Với hai transaction cố dùng cùng token, DB sẽ đồng bộ cập nhật hàng; chỉ một transaction có thể commit điều kiện “chưa dùng”. Nếu **không trả hàng**, token không hợp lệ, đã dùng, bị hủy hoặc hết hạn: **không được ghi mật khẩu mới**.

**Quan trọng:** Chỉ chạy câu lệnh này không đủ. Nó phải nằm trong **cùng transaction** với cập nhật credential, ghi các sự kiện bảo mật cần thiết và vô hiệu hóa token khác. Nếu phần ghi mật khẩu thất bại thì **ROLLBACK cả tiêu thụ token**, tránh trạng thái token đã mất mà mật khẩu chưa đổi.

### 7.2. Chặn token phát hành trước lần đổi mật khẩu gần nhất

Sau khi giành quyền token, dùng `issued_credential_version` làm điều kiện cập nhật:

```sql
UPDATE account_credentials
SET password_hash = :new_encoded_password_hash,
    credential_version = credential_version + 1,
    changed_at = CURRENT_TIMESTAMP
WHERE account_id = :account_id
  AND credential_version = :issued_credential_version
RETURNING credential_version;
```

Nếu không có hàng nào được cập nhật, có thể mật khẩu/credential đã thay đổi sau khi token được phát hành hoặc tài khoản không còn thỏa điều kiện. Phải **ROLLBACK**, không bỏ điều kiện version và không ghi đè mật khẩu mới. Nếu thành công, vô hiệu hóa những token còn hoạt động cho account và ghi sự kiện outbox/audit phù hợp rồi mới `COMMIT`.

Đây là chiến lược **optimistic concurrency control**: token chỉ có quyền thay credential tại **phiên bản** mà nó được phát hành. Hệ thống khác có thể dùng version, epoch, nonce hủy token hoặc cơ chế tương đương; điều kiện phải được thực thi tại DB hoặc nguồn trạng thái tin cậy, không chỉ ở trình duyệt.

## 8. Một transaction đặt lại mật khẩu hoàn chỉnh

Pseudocode SQL theo thứ tự:

```text
Đầu vào đã được kiểm tra sơ bộ:
  supplied_token, new_password

1. Decode token đúng format (ví dụ Base64url), giới hạn kích thước.
2. Tính SHA-256(token raw) để truy vấn.
3. Kiểm tra/rate limit và chính sách mật khẩu mới.
4. Dẫn xuất new_encoded_password_hash với Argon2id,
   salt mới, work factor hiện hành; giới hạn KDF concurrency.
5. BEGIN TRANSACTION.
6. UPDATE token ... WHERE unused, unrevoked, unexpired RETURNING ...
   Nếu không có hàng: ROLLBACK, trả thất bại chung.
7. UPDATE account_credentials ... WHERE version = issued_version
   RETURNING ...; nếu 0 hàng: ROLLBACK.
8. UPDATE các token khác của account -> revoked_at nếu chưa dùng.
9. Ghi audit/outbox event phù hợp trong cùng transaction.
10. COMMIT thành công mới công bố reset hoàn tất.
11. Thực thi/chốt chính sách thu hồi phiên, gửi thông báo
    bảo mật sau commit; không đưa mật khẩu/hash vào email.
```

### 8.1. Vì sao tạo hash trước transaction?

Argon2id/scrypt có thể mất đáng kể thời gian và RAM. Tạo hash mới **trước transaction ghi ngắn** giúp giảm thời gian giữ khóa của DB. Đổi lại, nếu token đã hết hạn hoặc đã dùng, phép hash có thể đã tiêu tốn tài nguyên vô ích.

Có thể thêm một bước **preflight đọc token** (không tiêu thụ) trước khi hash để giảm công việc thừa, nhưng **không được dựa vào kết quả đọc đó** để quyết định ghi: tại bước transaction vẫn phải thực hiện `UPDATE ... WHERE unused ... RETURNING` nguyên tử. Chặn đoán token bằng limiter và kiểm soát nguồn truy cập trước khi KDF nặng.

### 8.2. Ví dụ Python ở tầng dịch vụ

Ví dụ sau dùng `argon2-cffi` và các hàm repository trừu tượng để làm rõ trình tự. Các hàm `repository.*` là **pseudocode interface**, không phải API thực của thư viện; transaction/retry/khóa và ánh xạ lỗi phải được hiện thực/test theo database cụ thể.

```python
import base64
import binascii
import hashlib
from enum import Enum, auto

from argon2 import PasswordHasher
from argon2.low_level import Type


class ResetOutcome(Enum):
    COMPLETED = auto()
    INVALID_OR_EXPIRED = auto()
    CREDENTIAL_CHANGED = auto()
    TEMPORARILY_UNAVAILABLE = auto()


hasher = PasswordHasher(
    type=Type.ID,
    memory_cost=65536,  # KiB = 64 MiB, CHỈ MINH HỌA
    time_cost=3,
    parallelism=1,
    salt_len=16,
)


def decode_reset_token(encoded: str) -> bytes:
    if not isinstance(encoded, str) or len(encoded) != 43:
        raise ValueError("Invalid reset token")
    if any(ch not in
           "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-_"
           for ch in encoded):
        raise ValueError("Invalid token alphabet")

    try:
        raw = base64.urlsafe_b64decode(encoded + "=")
    except (binascii.Error, ValueError) as exc:
        raise ValueError("Invalid token encoding") from exc
    if len(raw) != 32:
        raise ValueError("Invalid token length")
    # Yêu cầu canonical Base64url, tránh nhiều chuỗi cho cùng một token.
    if base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii") != encoded:
        raise ValueError("Noncanonical token")
    return raw


def reset_password_once(
    encoded_token: str, new_password: str, repository
) -> ResetOutcome:
    try:
        raw = decode_reset_token(encoded_token)
    except ValueError:
        return ResetOutcome.INVALID_OR_EXPIRED

    digest = hashlib.sha256(raw).digest()

    # Limiter, chống CSRF theo thiết kế, password policy và
    # admission control phải chạy trước KDF ở tầng HTTP/service.
    # Repository có thể preflight token nhằm tránh KDF vô ích,
    # nhưng transaction sau đó vẫn PHẢI kiểm tra nguyên tử.
    try:
        new_encoded_hash = hasher.hash(new_password)
    except (MemoryError, OSError):
        return ResetOutcome.TEMPORARILY_UNAVAILABLE

    try:
        with repository.transaction() as tx:
            # Atomic UPDATE ... WHERE unused/unexpired ... RETURNING
            token_record = tx.claim_unused_token(digest)
            if token_record is None:
                tx.rollback()
                return ResetOutcome.INVALID_OR_EXPIRED

            updated = tx.update_credential_if_version_matches(
                account_id=token_record.account_id,
                expected_version=token_record.issued_credential_version,
                new_encoded_hash=new_encoded_hash,
            )
            if not updated:
                tx.rollback()
                return ResetOutcome.CREDENTIAL_CHANGED

            tx.revoke_other_reset_tokens(
                account_id=token_record.account_id,
                excluding_reset_id=token_record.reset_id,
            )
            tx.append_password_reset_event(token_record.account_id)
            # Commit xảy ra khi context manager transaction kết thúc.

        return ResetOutcome.COMPLETED
    except Exception:
        # Ranh giới service: fail closed. Production phải log mã lỗi
        # an toàn và phân loại lỗi DB/commit không rõ riêng.
        return ResetOutcome.TEMPORARILY_UNAVAILABLE
```

**Giới hạn của ví dụ:** trong Python, `except Exception` ở ranh giới bên ngoài đang biểu thị **fail closed**, **không** biến lỗi thành “token sai” hoặc trả thành công. Mẫu code chưa giải quyết trường hợp **commit outcome unknown** khi DB có thể đã commit nhưng client không nhận ACK; trường hợp này cần trạng thái/đối soát riêng ở triển khai thật. Không chạy các API repository giả định mà chưa có implementation.

Không đưa `new_password`, `encoded_token`, `digest` hoặc `new_encoded_hash` vào exception trace hay log. Hệ thống thực còn phải giới hạn chiều dài mật khẩu, xử lý Unicode nhất quán và bảo đảm hash không bị thay đổi bởi database/ORM.

### 8.3. Mật khẩu mới được băm thế nào?

Đối với mật khẩu người dùng, **không** lưu SHA-256 thuần. Ưu tiên password hashing được duyệt và thư viện có API cấp cao:

| Thuật toán | Salt/work factor cần giữ | Lưu ý khi đặt lại |
| --- | --- | --- |
| **Argon2id** | Salt riêng, `m/t/p`, phiên bản/encoded PHC | Cân bằng RAM và độ trễ khi nhiều reset chạy đồng thời |
| **scrypt** | Salt riêng, `N/r/p`, độ dài đầu ra | Cần format lưu đủ metadata nếu dùng API raw |
| **bcrypt** | Salt và cost trong encoded hash | Chú ý giới hạn mật khẩu tính theo **byte** của nhiều triển khai |
| **PBKDF2-HMAC** | Salt, PRF, iterations, digest | Chọn số vòng theo chính sách hiện hành và benchmark |

Mỗi lần reset hoàn tất phải sinh **salt mới** khi tạo hash mật khẩu. Nếu người dùng đặt lại bằng **cùng mật khẩu cũ**, hash mới vẫn thường khác vì salt mới, nhưng chính sách có thể cần kiểm tra mật khẩu đã lộ, mật khẩu lịch sử hoặc cấm reuse theo cách được phê duyệt.

## 9. GET mở link không được tiêu thụ token

Một lỗi phổ biến là đánh dấu token đã dùng ngay khi trình duyệt mở URL:

```text
GET /reset?token=R  -> server marks R used
```

Luồng này gây vấn đề:

- **Email scanner** của tổ chức và dịch vụ bảo vệ link có thể truy cập URL trước người dùng.
- Tính năng **link preview** trong ứng dụng nhắn tin có thể mở link để kiểm tra.
- Trình duyệt có thể prefetch một số tài nguyên.
- Người dùng mở link trên điện thoại nhưng muốn hoàn tất form trên máy tính; token đã bị tiêu thụ trước khi họ chọn mật khẩu.

**Thiết kế đúng:**

```text
GET /reset?token=R
  -> hiển thị form/trạng thái phù hợp
  -> KHÔNG đổi mật khẩu và KHÔNG consume token

POST /reset
  body: token=R, new_password=...
  -> kiểm tra đầy đủ
  -> transaction tiêu thụ token + ghi hash mới
```

Có thể kiểm tra sơ bộ token khi mở form để hiển thị trải nghiệm phù hợp, nhưng không được phát sinh side effect tiêu thụ token chỉ từ GET. Đồng thời, tránh biến response “token hợp lệ/không hợp lệ” thành kênh dò token hay tiết lộ thông tin tài khoản không cần thiết.

### 9.1. Token trong URL có thể bị rò rỉ ở đâu?

Token được nhúng trong đường dẫn hoặc query string có thể xuất hiện trong:

- Access log của proxy, CDN, web server hoặc APM nếu ghi URL đầy đủ.
- Lịch sử trình duyệt, đồng bộ thiết bị, ảnh chụp màn hình hoặc clipboard.
- Header `Referer` khi trang reset tải tài nguyên bên ngoài hoặc điều hướng.
- Mã JavaScript/analytics/tracker của bên thứ ba được nhúng trên trang.
- Công cụ preview và hệ thống kiểm tra link tự động.

Giảm rủi ro bằng cách dùng **HTTPS**, không nhúng script/tracker không cần thiết vào trang reset, đặt **Referrer-Policy: no-referrer**, **Cache-Control: no-store** cho trang/response nhạy cảm, lọc query/path khỏi log và bảo vệ CSP/XSS. Có thể cân nhắc kiến trúc tiếp nhận token rồi chuyển tới URL sạch sau khi đã giữ giá trị ở kênh an toàn của trang, nhưng không ghi token vào persistent storage của trình duyệt hoặc telemetry.

Trình duyệt có thể vẫn giữ lịch sử URL ban đầu; **one-time use** giảm giá trị của token sau khi đã tiêu thụ, nhưng không loại bỏ trách nhiệm bảo mật URL token **trước khi dùng**.

## 10. Hết hạn, thu hồi và session sau reset

Một token được đánh dấu đã dùng chưa phải toàn bộ quy trình bảo vệ tài khoản. Sau khi ghi mật khẩu mới thành công, cần xem xét:

1. **Thu hồi mọi reset token khác** còn hiệu lực cho tài khoản, hoặc bảo đảm chúng không thể dùng vì `credential_version` đã tăng.
2. **Vô hiệu hóa phiên và refresh token cũ** theo chính sách, nhất là khi reset diễn ra do nghi ngờ chiếm tài khoản.
3. **Đánh giá các phương thức xác thực khác** nếu sự cố liên quan thiết bị hoặc kênh khôi phục; không tự xóa passkey/MFA một cách thiếu đánh giá.
4. **Gửi thông báo bảo mật** đến kênh đã xác minh sau commit: “Mật khẩu đã được đặt lại”. Không gửi mật khẩu mới.
5. **Ghi audit event an toàn**, không chứa reset token, password hash, URL đầy đủ hoặc bí mật khác.
6. **Xóa dữ liệu token đã dùng/hết hạn** theo chính sách lưu giữ; việc xóa phải không tái cho phép token cũ được phát hành lại.

**Đổi password hash trong DB không tự động thu hồi access token đã phát hành.** Với session server-side, có thể vô hiệu hóa phiên cũ. Với JWT tự chứa, token có thể tiếp tục hợp lệ cho đến hạn nếu backend không kiểm tra revocation/credential version; cần thiết kế thực thi chính sách session và khả năng thu hồi thực tế.

### 10.1. Reset token có thể dùng để đăng nhập luôn không?

Reset token là bằng chứng cho **mục đích đặt lại mật khẩu**, không mặc nhiên là vé cấp session. Một hệ thống có thể có chính sách đăng nhập sau reset, nhưng phải thiết kế mức xác thực, MFA/step-up và xử lý phiên phù hợp. Mặc định an toàn, **không cấp phiên đầy đủ chỉ vì token tồn tại**; chỉ cân nhắc sau khi reset hoàn tất và mọi điều kiện xác thực của sản phẩm được thỏa.

### 10.2. Email thông báo không thay thế single-use

Email chỉ giúp chủ tài khoản biết thay đổi và phản ứng nếu không phải họ thực hiện. Nếu token vẫn dùng lại được, kẻ tấn công có thể replay **trước khi người dùng đọc cảnh báo**. Việc tiêu thụ token nguyên tử phải xảy ra **trong logic ghi credential**, không dựa vào email hoặc job định kỳ làm sạch.

## 11. Mất kết nối đúng lúc commit: đã dùng hay chưa?

Giả sử application gửi `COMMIT` nhưng mất kết nối trước khi nhận ACK:

```text
Application                     Database
    |                               |
    | UPDATE token -> consumed      |
    | UPDATE credential -> new hash |
    | COMMIT                        |
    |------------------------------>|
    |                               | có thể đã commit
    |          X mất mạng           |
    |<-------- không có ACK --------|
    |
    +-- Không thể kết luận bằng cách nhìn riêng lỗi mạng
```

Ứng dụng **không được**:

- Khẳng định “đặt lại thành công” khi chưa có bằng chứng commit.
- Khẳng định “chưa đổi mật khẩu” rồi tự thử lại theo đường ghi không kiểm soát.
- Coi token đã dùng như một token mới và cho đặt mật khẩu lần hai.
- Tự tạo một phiên đăng nhập dựa vào kết quả không chắc chắn.

### 11.1. Phản hồi hợp lý khi kết quả chưa rõ

Một lựa chọn là trả thông báo chung rằng **không thể xác nhận trạng thái thay đổi**, đề nghị người dùng kiểm tra qua luồng an toàn (ví dụ thử đăng nhập bằng mật khẩu mới qua endpoint bình thường, hoặc khởi tạo yêu cầu reset mới). Ở phía server, sử dụng **operation ID/idempotency record** được thiết kế để đối soát kết quả commit mà không tiết lộ trạng thái account cho bất kỳ người nắm URL nào.

Không nên đơn giản làm cho cùng token **thành công thêm lần nữa** vì client không thấy phản hồi đầu tiên. Có thể thiết kế **idempotent response** cho cùng một operation sau khi kiểm tra kết quả cũ trong phạm vi an toàn, nhưng **không được thực thi thêm một lần đổi mật khẩu**. Phân biệt rõ **lặp lại phản hồi** với **lặp lại side effect**.

### 11.2. Transaction rollback phải thật sự rollback

Nếu đã đánh dấu `consumed_at` nhưng cập nhật `password_hash` thất bại trước commit, rollback phải đưa token về trạng thái chưa dùng (nếu vẫn chưa hết hạn/thu hồi). Nếu code commit việc tiêu thụ token riêng, rồi sau đó mới ghi credential và thao tác sau thất bại, người dùng có thể bị **mất token nhưng vẫn giữ mật khẩu cũ**. Vì vậy thay đổi token và credential phải ở trong một transaction nguyên tử hoặc một thiết kế có bảo đảm tương đương được kiểm toán.

## 12. Không để token trở thành công cụ tấn công DoS

Reset token thường được kiểm tra qua endpoint công khai. Dù token ngẫu nhiên 256 bit rất khó đoán, kẻ tấn công vẫn có thể:

- Gửi nhiều request tạo token để làm tràn hộp thư của người dùng.
- Gửi nhiều POST với token giả khiến server liên tục tính Argon2id cho mật khẩu mới.
- Gây nhiều transaction/đọc DB làm đầy connection pool.
- Đưa input rất lớn hoặc Base64 sai để tiêu tốn CPU/RAM, log và bộ nhớ.

Các kiểm soát cần có:

| Giai đoạn | Kiểm soát | Tại sao |
| --- | --- | --- |
| Yêu cầu email reset | Rate limit theo nhiều tín hiệu; phản hồi chung | Giảm spam và account enumeration |
| Giải mã token | Giới hạn độ dài và alphabet, validate canonical Base64url | Từ chối sớm input rác |
| Tra cứu token | Index theo digest, query có giới hạn, cùng một phản hồi thất bại chung | Tránh quét bảng và dò trạng thái |
| Kiểm tra mật khẩu mới | Giới hạn kích thước; kiểm tra policy trước KDF nặng | Tránh sử dụng tài nguyên vô ích |
| Tạo hash Argon2id/scrypt | Admission control và giới hạn đồng thời theo ngân sách RAM/CPU | Chống OOM/DoS |
| Transaction | Giao dịch ngắn, khóa đúng hàng, retry có giới hạn | Chống nghẽn và race |
| Audit/log | Không ghi token hoặc mật khẩu; label metric cardinality thấp | Tránh thêm đường rò rỉ và gánh nặng telemetry |

**Thực hành tối ưu:** có thể thực hiện preflight kiểm tra token hợp lệ trước khi hash mật khẩu mới, nhưng quyết định dùng token vẫn phải được xác nhận **nguyên tử trong transaction**. Preflight giúp hiệu năng; nó **không thay** atomic consume.

## 13. Phân biệt lỗi và phản hồi công khai

| Lỗi/tình huống nội bộ | Có đổi mật khẩu không? | Phản hồi công khai được cân nhắc |
| --- | --- | --- |
| Token không tồn tại | Không | Thông điệp chung “Liên kết không hợp lệ hoặc đã hết hạn” |
| Token hết hạn | Không | Cùng thông điệp chung; cho yêu cầu link mới |
| Token đã dùng | Không | Cùng thông điệp chung; không cho replay |
| Token bị thu hồi | Không | Cùng thông điệp chung |
| Credential version đã đổi | Không | Link không còn hiệu lực; khởi tạo reset mới |
| Mật khẩu mới không đạt chính sách | Không | Giải thích chính sách mật khẩu ở mức cần thiết, không lộ account/token |
| KDF không tạo được hash | Không | Lỗi dịch vụ tạm thời; cảnh báo vận hành |
| DB transaction rollback | Không | Lỗi dịch vụ phù hợp; có thể thử lại nếu token vẫn hợp lệ và chính sách cho phép |
| COMMIT outcome unknown | **Chưa xác định** | Không khẳng định thành công/thất bại; hướng dẫn kiểm tra an toàn |
| Reset đã commit thành công | Có **đúng một lần** | Thông báo hoàn tất và hướng dẫn đăng nhập theo chính sách |

Không phân biệt public message/token status quá chi tiết nếu nó giúp kẻ tấn công kiểm tra những token bị lộ hoặc suy đoán account. Sự khác nhau giữa “không tồn tại”, “đã dùng” và “hết hạn” vẫn có thể được ghi bằng **mã lỗi nội bộ** và metric bảo mật.

### 13.1. Account enumeration ở bước “quên mật khẩu”

Khi người dùng nhập email để yêu cầu link, không nên trả “email này chưa đăng ký” cho mọi người lạ nếu làm lộ dữ liệu account. Một phản hồi chung:

> “Nếu địa chỉ này có thể nhận hướng dẫn khôi phục, chúng tôi sẽ gửi email tiếp theo.”

Đừng chỉ kiểm tra nội dung text: độ trễ, mã HTTP, lượng email hoặc hình thức rate limiting cũng có thể lộ khác biệt. Đồng thời, không phát hành token cho account không đủ điều kiện theo chính sách xác thực của hệ thống.

## 14. Những lỗi thiết kế one-time use thường gặp

| Lỗi | Hậu quả | Hướng sửa |
| --- | --- | --- |
| Token có entropy thấp hoặc tạo từ timestamp/email | Có thể đoán hoặc thử hàng loạt | CSPRNG, token dài ngẫu nhiên, limiter |
| Lưu token bản rõ trong DB | Lộ DB có thể cho phép đặt lại tài khoản trực tiếp | Lưu digest/HMAC của token ngẫu nhiên cao entropy; bảo vệ kênh gửi |
| Coi `expires_at` là đủ, không có `consumed_at` | Token dùng lại được trước khi hết hạn | Trạng thái consumed và kiểm tra nguyên tử |
| `SELECT unused` rồi `UPDATE` riêng lẻ | Hai request có thể cùng thành công | Atomic `UPDATE ... RETURNING` trong transaction |
| Đánh dấu used sau khi đổi mật khẩu | Race có thể cho nhiều lần ghi | Giành quyền token trước cập nhật, cùng transaction |
| Tiêu thụ khi mở link GET | Scanner/preview có thể làm token mất hiệu lực | Chỉ tiêu thụ khi POST hoàn tất thay đổi |
| Tiêu thụ token commit riêng rồi mới ghi hash | Token mất dù thay mật khẩu thất bại | Một transaction cho consume + credential |
| Không ràng buộc account/purpose | Token bị dùng cho đối tượng/chức năng khác | Gắn account và purpose ở server |
| Không vô hiệu hóa token cũ khi đổi mật khẩu | Link cũ vẫn có thể còn tác dụng | Credential version/thu hồi token còn lại |
| Đổi mật khẩu nhưng không thu hồi phiên theo chính sách | Session cũ vẫn sử dụng được | Version/revocation và quản lý refresh/access token |
| Lưu password reset token bằng password KDF cực nặng mà không cần thiết | Lookup khó tối ưu; dễ tạo tải thừa | Với token ngẫu nhiên cao entropy, dùng digest tra cứu phù hợp |
| Lưu password bằng SHA-256 vì reset token cũng dùng SHA-256 | Mật khẩu con người dễ bị crack ngoại tuyến | Password KDF Argon2id/scrypt/bcrypt/PBKDF2 với salt và cost |
| Log URL token, password, hash hoặc OTP | Tạo nhiều bản sao bí mật | Redact đường dẫn/parameter, không thu thập bí mật |
| Mất ACK commit rồi dùng token lần nữa để đặt mật khẩu khác | Phá one-time semantics | Đối soát operation; không lặp side effect |

## 15. Ma trận kiểm thử single-use

Không chỉ kiểm thử một yêu cầu reset bình thường. Cần tạo **các trường hợp đồng thời và fault injection** để xác nhận một token thật sự chỉ dùng một lần.

| Kịch bản | Kỳ vọng |
| --- | --- |
| Token hợp lệ, mật khẩu mới đạt policy | Một giao dịch commit; hash mới với salt mới; token `CONSUMED` |
| Gửi lại token sau commit | Không đổi password hash/credential version lần hai |
| Hai POST cùng token gần như đồng thời | Chỉ **một** transaction được ghi thành công; request kia thất bại an toàn |
| Hai token khác nhau cùng account và cùng credential version | Chỉ một thay đổi credential thành công; token còn lại bị vô hiệu |
| GET từ email scanner rồi POST từ người dùng | GET không consume; POST hợp lệ vẫn có thể thành công |
| Token hết hạn đúng thời điểm POST | Predicate kiểm tra thời gian server trong thao tác claim; không cho dùng sau hạn theo chính sách |
| Token bị thu hồi trước POST | Không claim được, không cập nhật password |
| Token đúng nhưng password mới bị từ chối | Không tiêu thụ token nếu việc đặt lại chưa hoàn tất |
| Update password thất bại sau khi claim token | Rollback cả token và credential |
| Mất kết nối trước khi gửi COMMIT | Không công bố thành công; transaction được rollback hoặc đối soát theo trạng thái biết được |
| Mất ACK sau COMMIT | Trạng thái không rõ ở client; không thực hiện lại side effect |
| Token dạng Base64url sai/không canonical/độ dài lớn | Từ chối trước KDF/DB nặng |
| Database trả hash credential quá dài hoặc bị cắt | Phát hiện lỗi lưu/verify; không ghi mật khẩu bằng hash yếu |
| KDF không cấp phát được RAM | Fail closed, không thay hash bằng SHA-256 thuần |
| Reset thành công nhưng worker email không chạy | Credential đã commit; outbox retry có kiểm soát |
| Session cũ sau reset | Thực thi chính sách revocation/credential version thực tế, không chỉ trên giấy |

### 15.1. Bài test race bằng pseudocode

```text
GIVEN token R đang ACTIVE, account có credential_version = 9
AND có hai mật khẩu mới P1, P2 hợp lệ
WHEN hai transaction cùng thực hiện atomic claim(R)
THEN đúng một transaction được phép commit
AND token R là CONSUMED đúng một lần
AND credential_version tăng đúng một lần
AND hash được lưu ứng với một trong P1/P2, không bị ghi thêm
AND request thất bại không được phát session hoặc thông báo thành công
```

Không cần dùng mật khẩu thật để kiểm thử. Có thể điều phối hai worker trong môi trường integration test với barrier nhằm khiến hai request đi tới điểm claim gần đồng thời; kiểm tra trạng thái DB sau commit/rollback thay vì chỉ xem HTTP status.

### 15.2. Bài test lỗi giao dịch

```text
GIVEN token R ACTIVE
WHEN transaction claim(R) rồi UPDATE credential gặp lỗi
THEN transaction ROLLBACK
AND password_hash giữ nguyên
AND token R không được đánh dấu CONSUMED bởi transaction thất bại
AND không gửi email "mật khẩu đã đổi"
AND service phát metric lỗi DB không chứa token/password
```

Khi lỗi xảy ra quanh `COMMIT`, kết quả có thể chưa xác định: test phải xác nhận đường **đối soát hoặc phản hồi không chắc chắn**, không áp đặt giả định mọi timeout đều rollback.

## 16. Bài tập tình huống

### Tình huống A: token có thời hạn 30 phút

Một hệ thống phát hành token ngẫu nhiên và cho dùng trong 30 phút nhưng không lưu trạng thái đã dùng. Người dùng đặt mật khẩu mới ở phút thứ 5.

**Câu hỏi:** kẻ tấn công có bản sao token thử lại ở phút thứ 8 thì sao?

**Phân tích:** Nếu chỉ kiểm tra expiration, token vẫn được chấp nhận và có thể đổi mật khẩu lần nữa. Cần **consumed state** và cập nhật nguyên tử với password hash. Thời hạn 30 phút không tự tạo one-time semantics.

### Tình huống B: email scanner mở link trước

Người dùng nhận email nhưng hệ thống bảo mật email tự gửi `GET /reset?token=...` để kiểm tra link. Backend đánh dấu token đã dùng trong GET.

**Phân tích:** Người dùng bị mất quyền khôi phục dù chưa chọn mật khẩu mới. GET chỉ nên hiển thị trang hoặc kiểm tra sơ bộ; **chỉ POST hoàn tất reset** mới consume token.

### Tình huống C: dùng SHA-256 cho token có đúng không?

Một kỹ sư nhận xét “Không bao giờ dùng SHA-256 để lưu bí mật”, nên muốn dùng Argon2id cho cả token reset ngẫu nhiên 256 bit và mật khẩu do người dùng chọn.

**Phân tích:** Hai loại dữ liệu có **entropy và mô hình tấn công khác nhau**. Mật khẩu thường cần password KDF đắt. Token reset 256 bit ngẫu nhiên có thể lưu bằng SHA-256 digest để lookup, miễn là token gốc vẫn bí mật, TTL/single-use được kiểm soát và không sử dụng cấu trúc dễ đoán. Điều này **không** hợp thức hóa việc lưu mật khẩu bằng SHA-256 thuần.

### Tình huống D: SELECT rồi UPDATE

Hai request đồng thời cùng thấy `used_at IS NULL` trước khi cập nhật. Mỗi request đặt một mật khẩu khác nhau và đều báo thành công.

**Phân tích:** Đây là lỗi race do bước kiểm tra tách khỏi thao tác ghi. Dùng atomic `UPDATE ... WHERE unused ... RETURNING` và cập nhật credential **trong cùng transaction**. Kiểm thử với hai worker cùng lúc.

### Tình huống E: một token dùng sau khi mật khẩu đã đổi ở nơi khác

Token R được phát hành khi `credential_version=4`. Sau đó người dùng đổi mật khẩu trong phần cài đặt, phiên bản tăng thành 5, nhưng R chưa hết hạn.

**Phân tích:** R không nên được phép ghi đè mật khẩu mới. Kiểm tra version tại transaction reset; vì không còn là 4, cập nhật CAS thất bại và rollback. Có thể thu hồi token còn lại ngay khi đổi mật khẩu để rõ trạng thái.

### Tình huống F: gửi hai email xác nhận do retry

Giao dịch reset đã commit, nhưng worker gửi email thông báo lỗi mạng rồi retry. Người dùng nhận hai thông báo “Mật khẩu đã được đặt lại”.

**Phân tích:** Đây có thể là **side effect thông báo trùng**, không chứng minh credential đã được cập nhật hai lần. Outbox worker cần idempotency/thời hạn retry và theo dõi trạng thái gửi; **single-use token** vẫn phải được bảo đảm ở transaction thay đổi mật khẩu.

### Tình huống G: link lộ qua analytics

Trang reset nhúng script analytics bên thứ ba và gửi URL hiện tại (chứa token) làm thuộc tính `page_location`. Token bị lộ trước khi chủ tài khoản gửi POST.

**Phân tích:** One-time use không chặn người đã lấy token dùng **trước** chủ tài khoản. Phải không đưa token vào analytics/Referer/log, hạn chế script bên thứ ba, dùng HTTPS và chính sách trình duyệt phù hợp.

## 17. Checklist triển khai one-time use

- [ ] Token reset được sinh bằng **CSPRNG**, có entropy cao (ví dụ 32 byte ngẫu nhiên), không tạo từ email/timestamp/counter.
- [ ] Token gắn với **account, purpose, expiration và trạng thái** ở phía server.
- [ ] Với token dài ngẫu nhiên, chỉ lưu **digest/HMAC phù hợp** ở DB; token bản rõ không nằm trong log, URL telemetry hoặc backup không cần thiết.
- [ ] Phân biệt hash token ngẫu nhiên (có thể dùng SHA-256) với **password hash của người dùng** (cần KDF và salt/work factor).
- [ ] **GET mở link không consume** token; POST thay đổi mật khẩu mới là bước xác nhận.
- [ ] Áp dụng **atomic claim** (ví dụ `UPDATE ... WHERE unused ... RETURNING`) thay vì `SELECT` rồi update tách rời.
- [ ] Tiêu thụ token, cập nhật hash mật khẩu, tăng version và ghi audit/outbox trong **một transaction**.
- [ ] Mật khẩu mới luôn được hash bằng Argon2id/scrypt/bcrypt/PBKDF2 được duyệt, **salt mới** và cost theo chính sách.
- [ ] Không dùng token đã dùng/hết hạn/thu hồi; token phát hành trước thay đổi credential phải bị chặn bằng version hoặc chính sách tương đương.
- [ ] Không cấp session hoặc tuyên bố thành công khi transaction thất bại hay kết quả commit chưa chắc chắn.
- [ ] Có kiểm soát rate/size/concurrency trước công việc KDF để tránh brute force và DoS; limit request email reset để tránh spam.
- [ ] Trang reset tránh third-party tracker, loại token khỏi log/Referer, dùng HTTPS, `Referrer-Policy: no-referrer` và `Cache-Control: no-store`.
- [ ] Sau reset, xử lý các token còn lại, session/refresh token, thông báo bảo mật và log audit theo chính sách.
- [ ] Có bài test replay tuần tự, hai POST đồng thời, rollback, commit-unknown, scanner GET và token hết hạn đúng thời điểm.
- [ ] Phản hồi công khai cho token không tồn tại/đã dùng/hết hạn không lộ chi tiết không cần thiết, trong khi metric nội bộ phân loại được sự cố.

**Kết luận:** *One-time use* không chỉ là đặt trường `used = true` sau khi người dùng nhấn nút. Đó là một **bảo đảm nguyên tử**: cùng một bằng chứng khôi phục chỉ được phép tạo ra **một lần thay đổi mật khẩu thành công**, bất kể replay, race, timeout hay worker retry. Hãy kết hợp token ngẫu nhiên khó đoán, TTL, scope, lưu digest an toàn, transaction tiêu thụ token và cập nhật credential, Argon2id hoặc KDF phù hợp cho **mật khẩu mới**, thu hồi phiên và giám sát không rò bí mật để bảo vệ toàn bộ luồng đặt lại mật khẩu.
