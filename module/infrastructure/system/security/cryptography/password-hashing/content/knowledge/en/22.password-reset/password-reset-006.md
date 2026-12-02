# Thu hồi reset token: bảo đảm liên kết đặt lại mật khẩu không thể tái sử dụng

> **Chương:** Đặt lại mật khẩu
>
> **Học phần:** SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING — lưu và xác minh mật khẩu an toàn trước dò đoán ngoại tuyến; phân biệt password hashing với mã hóa thông thường; so sánh Argon2id, bcrypt, scrypt, PBKDF2; sử dụng salt, điều chỉnh chi phí và nâng cấp hash, đồng thời bảo vệ luồng xác thực.
>
> **Mục tiêu bài học:** Thiết kế cơ chế **thu hồi reset token** đúng lúc, ngăn sử dụng lại khi đã tiêu thụ hoặc hết hạn, xử lý nhiều yêu cầu đặt lại đồng thời, cập nhật mật khẩu mới và trạng thái token **trong một transaction**, đồng thời hiểu giới hạn của việc thu hồi phiên đăng nhập.

## 1. Reset token là gì và tại sao phải thu hồi?

Khi người dùng quên mật khẩu, hệ thống có thể gửi tới địa chỉ email hoặc kênh khôi phục đã xác minh một liên kết chứa **reset token**. Token đóng vai trò **bằng chứng có thời hạn để thực hiện một thao tác nhạy cảm**, không phải mật khẩu hiện tại và không phải phiên đăng nhập thông thường.

Token an toàn phải khó đoán, có thời hạn ngắn và bị giới hạn theo **đúng tài khoản và đúng mục đích**. Nếu một người khác có được reset token còn hiệu lực, họ có thể đặt mật khẩu mới mà không cần biết mật khẩu cũ. Vì vậy token phải được bảo vệ giống một **bearer secret**: ai cầm được nó có thể yêu cầu hành động trong phạm vi đã cấp.

**Thu hồi token** (*revocation*) là làm token **mất hiệu lực trước hoặc đúng thời điểm nó không còn được phép sử dụng**. Những thời điểm thường gặp:

1. **Sau khi đặt lại mật khẩu thành công:** token vừa dùng không thể dùng lần hai.
2. **Khi có yêu cầu thay thế hoặc hủy:** token cũ bị vô hiệu hóa theo chính sách đã chọn.
3. **Khi người dùng đổi/reset mật khẩu bằng cách khác:** các reset token cũ không còn quyền thay mật khẩu.
4. **Khi tài khoản bị khóa hoặc phát hiện sự cố:** có thể thu hồi những token còn hiệu lực như một biện pháp ứng phó.
5. **Khi hết hạn:** token tự mất hiệu lực theo quy tắc xác minh, dù chưa dọn khỏi database.

Hai khái niệm cần phân biệt: **hết hạn** được quyết định bằng thời gian hiện tại so với thời điểm hết hạn đã lưu, còn **thu hồi** có thể xảy ra chủ động trước thời hạn. Chỉ xóa token đã hết hạn bằng tác vụ chạy mỗi giờ **không đủ** bảo đảm hết hạn: mỗi lần xác minh phải tự kiểm tra điều kiện thời gian ngay tại điểm quyết định.

## 2. Vòng đời và trạng thái reset token

Một mô hình đơn giản cho reset token có các trạng thái:

~~~mermaid
stateDiagram-v2
    [*] --> Active: Cấp token ngẫu nhiên
    Active --> Consumed: Reset thành công (giao dịch nguyên tử)
    Active --> Revoked: Hủy / thay thế / sự cố
    Active --> Expired: Vượt expires_at
    Consumed --> [*]
    Revoked --> [*]
    Expired --> [*]
~~~

**Active** không có nghĩa token chắc chắn hợp lệ ở mọi thời điểm. Một token được chấp nhận chỉ khi tất cả điều kiện tại thời điểm xử lý đều đúng:

- Token có cấu trúc và độ dài được phép, digest khớp bản ghi do server lưu.
- Token gắn đúng **tài khoản**, đúng hành động **password_reset** và đúng ngữ cảnh được cấp.
- Thời gian hiện tại **trước** expires_at.
- Token **chưa consumed**, **chưa revoked**.
- Tài khoản vẫn ở trạng thái cho phép khôi phục theo chính sách.
- Token còn tương thích với **password revision/reset epoch** hiện tại nếu hệ thống dùng cơ chế này.
- Chưa có giao dịch khác hoàn thành thay đổi mật khẩu làm vô hiệu hóa nó.

| Trạng thái logic | Điều kiện minh họa | Có thể dùng để reset? |
| --- | --- | --- |
| Active | Chưa consumed/revoked, chưa hết hạn, revision đúng. | Có, nhưng vẫn phải vượt các kiểm tra toàn luồng. |
| Consumed | consumed_at có giá trị. | **Không.** |
| Revoked | revoked_at có giá trị. | **Không.** |
| Expired | expires_at không lớn hơn thời điểm kiểm tra. | **Không**, bất kể công việc dọn dẹp đã chạy hay chưa. |
| Stale revision | Tài khoản đã thay mật khẩu sau lúc token được cấp. | **Không**, dù các trường consumed/revoked còn trống. |

Dùng các cột thời gian rõ ràng có lợi hơn một cờ duy nhất như used=true: giúp phân biệt sử dụng thành công, thu hồi chủ động và hết hạn khi cần điều tra. Tuy vậy, **không để các trường mâu thuẫn**: giao dịch thành công nên đánh dấu token đang sử dụng là consumed và các token còn lại là revoked; một hàng đã consumed không cần tự chuyển thành revoked.

## 3. Tạo token đủ mạnh và lưu đúng cách

Token khôi phục không phải mật khẩu do con người chọn. Nó phải được sinh bằng **bộ tạo số ngẫu nhiên mật mã (CSPRNG)** với đủ entropy, ví dụ 32 byte ngẫu nhiên, tương đương **256 bit entropy** trước khi mã hóa URL-safe.

**Chỉ gửi token thô cho người dùng qua kênh khôi phục được phê duyệt**. Server nên lưu **digest** hoặc HMAC của token, thay vì lưu token thô trong bảng. Với một token thực sự ngẫu nhiên 256 bit, SHA-256 digest thường có thể dùng để tra cứu/xác minh; kẻ có digest không có cơ sở thực tế để đoán ngược token qua không gian 2^256 ứng viên nếu CSPRNG đúng.

Điều đó **không có nghĩa SHA-256 an toàn để lưu mật khẩu con người chọn**. Password hashing cần thuật toán chậm, có salt và chi phí CPU/bộ nhớ như Argon2id hoặc lựa chọn được phê duyệt. Token entropy cao và mật khẩu có thể dự đoán được có **mô hình tấn công khác nhau**.

~~~python
import hashlib
import secrets


def issue_token() -> tuple[str, bytes]:
    # 32 byte ngẫu nhiên có 256 bit entropy trước khi mã hóa.
    raw_token = secrets.token_urlsafe(32)
    token_digest = hashlib.sha256(raw_token.encode("ascii")).digest()
    return raw_token, token_digest


def digest_presented_token(raw_token: str) -> bytes:
    # Giới hạn kích thước trước khi tính digest; quy tắc ở đây
    # chỉ dành cho token_urlsafe(32) do dịch vụ phát hành.
    if (
        not isinstance(raw_token, str)
        or len(raw_token) > 128
        or not raw_token.isascii()
    ):
        raise ValueError("Invalid reset token format")
    return hashlib.sha256(raw_token.encode("ascii")).digest()
~~~

**Với token_urlsafe(32)**, chuỗi được tạo có chiều dài khoảng 43 ký tự, nhưng không nên giả định mọi hệ thống token dùng đúng định dạng này. Việc tạo và parse token phải dùng cùng một quy ước được tài liệu hóa; không tự lowercase, trim hoặc biến đổi token.

**Những điều không được làm:**

- Không dùng mã OTP ngắn hoặc số ngẫu nhiên thông thường làm bearer reset token dài hạn.
- Không lưu token thô trong database hoặc ghi token vào application log, access log, analytics, email tracking và hệ thống hỗ trợ khách hàng.
- Không đưa token vào URL của tài nguyên bên thứ ba có nguy cơ làm lộ qua Referer. Trang reset phải cấu hình **Referrer-Policy: no-referrer**, tài nguyên bên ngoài và cache hợp lý, và xử lý token trong kết nối HTTPS.
- Không trả raw token trong phản hồi API “quên mật khẩu” cho client chưa chứng minh quyền sở hữu kênh khôi phục.
- Không gửi hash mật khẩu hay pepper qua email khi gửi liên kết reset.
- Không dùng token đặt lại mật khẩu như access token để gọi các API khác; phạm vi quyền của nó phải **chỉ dành cho reset**.

Nếu ứng dụng dùng HMAC bí mật để tạo digest token thay SHA-256, phải lưu được thông tin phiên bản khóa cần thiết và giữ khóa ngoài database. Việc mất khóa có thể khiến token hiện hữu phải được cấp lại. Cần chọn kiến trúc nhất quán, không chuyển tùy tiện giữa hai cách lưu.

## 4. Thiết kế schema hỗ trợ thu hồi

Một bảng PostgreSQL minh họa:

~~~sql
CREATE TABLE password_reset_tokens (
    id UUID PRIMARY KEY,
    user_id UUID NOT NULL REFERENCES users(id),
    token_digest BYTEA NOT NULL UNIQUE,
    purpose TEXT NOT NULL DEFAULT 'password_reset'
        CHECK (purpose = 'password_reset'),
    issued_password_revision BIGINT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    expires_at TIMESTAMPTZ NOT NULL,
    consumed_at TIMESTAMPTZ NULL,
    revoked_at TIMESTAMPTZ NULL,
    CHECK (expires_at > created_at),
    CHECK (consumed_at IS NULL OR revoked_at IS NULL)
);

CREATE INDEX idx_reset_tokens_user_active
    ON password_reset_tokens (user_id, expires_at)
    WHERE consumed_at IS NULL AND revoked_at IS NULL;
~~~

Giả định bảng **users** có password_revision tăng sau mỗi lần password bị thay hoặc rehash theo chính sách. Trường **issued_password_revision** ghi nhận revision tại lúc phát hành token. Khi user đổi/reset mật khẩu thành công, revision tăng sẽ khiến các token mang revision trước đó **trở nên lỗi thời**, kể cả nếu một đường code bỏ sót cập nhật revoked_at.

Bảng này là **mẫu schema**, chưa bao gồm đầy đủ retention, phân vùng dữ liệu, audit, giới hạn số token/user hoặc các chỉ số phục vụ quản trị. Tùy hệ thống có thể thay password_revision bằng **reset_epoch**, **credentials_changed_at** hoặc biến số phiên bảo mật khác; chỉ cần một cơ chế nhất quán và mọi đường thay mật khẩu phải cập nhật nó.

### Quy tắc đọc bản ghi hợp lệ

~~~sql
SELECT id, user_id, issued_password_revision
FROM password_reset_tokens
WHERE token_digest = :candidate_digest
  AND purpose = 'password_reset'
  AND consumed_at IS NULL
  AND revoked_at IS NULL
  AND expires_at > now();
~~~

Câu SELECT chỉ hỗ trợ **tra cứu sơ bộ**; nó **không đủ** để đảm bảo token chỉ dùng một lần. Hai request đồng thời có thể cùng nhìn thấy trạng thái active. Ở điểm commit thay đổi mật khẩu, phải kiểm tra lại điều kiện trong một **transaction có khóa/cập nhật nguyên tử**, không chỉ dựa vào kết quả SELECT trước đó.

**Cũng không lấy phép so sánh kiểu chuỗi == làm bộ xác thực token bí mật khi đã giải mã ra byte.** Khi so MAC hoặc digest bằng ứng dụng, dùng API timing-safe như hmac.compare_digest(). Với ví dụ bảng ở trên, khóa token_digest được tra cứu qua index, còn tính hợp lệ phải được bảo vệ bằng DB transaction và các ràng buộc trạng thái.

## 5. Thu hồi chính xác khi reset thành công

**Bất biến quan trọng nhất:** Không có trạng thái bền vững nào mà **mật khẩu đã đổi thành công nhưng token vừa dùng vẫn có thể dùng lại**, hoặc **token đã consumed trong khi mật khẩu chưa đổi**.

Vì vậy, việc cập nhật **password credential + token đã tiêu thụ + các token còn hiệu lực khác + revision/epoch** phải được ghi **trong cùng một transaction** nếu cùng nằm trong một database giao dịch.

Đây là điểm khác biệt giữa:

~~~text
SAI — nhiều thao tác không atomically:
    1. UPDATE users SET password_hash = new_hash
    2. COMMIT
    3. UPDATE password_reset_tokens SET consumed_at = now()
    # Tiến trình chết giữa 2 và 3 => token vẫn có thể dùng lại.
~~~

và:

~~~text
ĐÚNG VỀ NGUYÊN TẮC:
    BEGIN
        lock user
        kiểm tra token một lần nữa
        update credential + password revision
        mark token used
        revoke các token còn lại
        ghi outbox sự kiện
    COMMIT

    Một bước không đạt => ROLLBACK toàn bộ.
~~~

### Vì sao phải khóa theo tài khoản?

Đối thủ hoặc người dùng có thể có **hai token còn hiệu lực** cho cùng tài khoản. Nếu mỗi request chỉ khóa **hàng token của mình**, hai request có thể cùng thành công rồi thay mật khẩu của tài khoản lần lượt, dù cả hai được cấp trước cùng một thay đổi.

Khóa **hàng user trước** khi xác minh/cập nhật trạng thái reset giúp mọi luồng reset của cùng user đi qua một điểm tuần tự hóa. Sau khi request thứ nhất commit và tăng password_revision/thu hồi token, request thứ hai mới tiếp tục và phải thấy token của mình đã không còn hiệu lực.

Nếu dùng mô hình tối đa một token active/user, vẫn cần giải quyết tranh chấp giữa hai phiên reset, cấp token mới và đổi mật khẩu từ luồng khác. **Không có một luật “khóa token riêng” chung đủ cho mọi cuộc đua.**

## 6. Transaction mẫu: khóa user, tiêu thụ token và thay mật khẩu

Ví dụ sau giả định một database quan hệ chứa **users**, **password_credentials** và **password_reset_tokens**. Ứng dụng đã tạo password hash mới bằng Argon2id **trước khi mở transaction**; sử dụng phiên bản hash mới và salt ngẫu nhiên riêng.

**Bước sơ bộ:** parse token theo định dạng, tính digest; tra cứu tối thiểu để biết user_id cần khóa. Bước sơ bộ chỉ giúp định tuyến; **mọi kiểm tra quyền phải lặp lại trong transaction**.

~~~sql
-- 1. Tra cứu sơ bộ; KHÔNG được xem đây là xác minh cuối.
SELECT user_id
FROM password_reset_tokens
WHERE token_digest = :candidate_digest
  AND purpose = 'password_reset';
~~~

Sau khi đã có user_id và tạo hash mới:

~~~sql
BEGIN;

-- 2. Khóa user TRƯỚC khi khóa token để các đường reset
--    cùng dùng một thứ tự khóa nhất quán.
SELECT id, password_revision, status
FROM users
WHERE id = :user_id
FOR UPDATE;

-- 3. Chỉ tiếp tục nếu user hợp lệ và còn được phép reset.
--    Đọc/khóa chính token trong transaction.
SELECT id, issued_password_revision
FROM password_reset_tokens
WHERE token_digest = :candidate_digest
  AND user_id = :user_id
  AND purpose = 'password_reset'
  AND consumed_at IS NULL
  AND revoked_at IS NULL
  AND expires_at > now()
FOR UPDATE;

-- 4. Ứng dụng bắt buộc kiểm tra:
--    * SELECT tìm được đúng một user/token;
--    * user.status phù hợp chính sách khôi phục;
--    * token.issued_password_revision = user.password_revision.
--    Nếu bất kỳ điều kiện nào sai -> ROLLBACK.

-- 5. Chỉ sau khi các điều kiện trên đúng:
UPDATE password_credentials
SET scheme = 'argon2id',
    encoded_hash = :new_argon2id_phc,
    updated_at = now()
WHERE user_id = :user_id;

UPDATE users
SET password_revision = password_revision + 1,
    session_epoch = session_epoch + 1
WHERE id = :user_id
  AND password_revision = :old_password_revision;

-- 6. Đánh dấu token vừa dùng: chỉ một transaction được phép thành công.
UPDATE password_reset_tokens
SET consumed_at = now()
WHERE id = :token_id
  AND consumed_at IS NULL
  AND revoked_at IS NULL
  AND expires_at > now();

-- 7. Thu hồi các token chưa dùng còn lại của cùng user.
UPDATE password_reset_tokens
SET revoked_at = now()
WHERE user_id = :user_id
  AND id <> :token_id
  AND consumed_at IS NULL
  AND revoked_at IS NULL;

-- 8. Có thể INSERT outbox event password_reset_completed
--    với metadata tối thiểu, KHÔNG chứa password/hash/raw token.

COMMIT;
~~~

**Các câu SQL trên là đoạn hướng dẫn trình tự**, không phải script có thể chạy nguyên văn mà tự động an toàn. Tầng điều phối **bắt buộc** kiểm tra số hàng affected của các UPDATE quan trọng và chỉ COMMIT khi tất cả bất biến được giữ; nếu UPDATE credential/user/token không ảnh hưởng **đúng một hàng**, phải ROLLBACK. Cột **session_epoch** là ví dụ một trường tùy chọn mà tầng xác thực cần thực sự kiểm tra; nếu hệ thống không có, bỏ trường và triển khai chính sách thu hồi phiên bằng cơ chế khác.

**Lưu ý về thời gian hết hạn:** Trong PostgreSQL, now() gắn với thời điểm bắt đầu transaction. Với transaction rất ngắn như thiết kế trên, đó thường là ngữ nghĩa mong muốn. Nếu chính sách bắt buộc đánh giá theo thời gian đồng hồ tại chính thời điểm kiểm tra sau khi chờ khóa, dùng clock_timestamp() hoặc cơ chế thời gian được xác định rõ, và kiểm thử hành vi khi token hết hạn lúc đang xếp hàng. Không được vô tình cho phép kéo dài hiệu lực chỉ vì transaction bị giữ mở.

### Vì sao tính hash Argon2id trước transaction?

Argon2id là phép hashing **memory-hard**: ví dụ cấu hình m=64 MiB, t=3, p=1 có thể chiếm một vùng RAM đáng kể trong lúc tính toán. Không nên giữ hàng user bị khóa và giữ kết nối DB trong cả thời gian này.

Quy trình phù hợp:

1. Parse token, áp rate limit và tra cứu sơ bộ để tránh tính toán đắt tiền cho phần lớn token không tồn tại.
2. Validate mật khẩu mới, sinh salt ngẫu nhiên và tạo Argon2id hash **ngoài transaction**.
3. Mở transaction ngắn, **khóa user**, rồi **xác minh lại token** (đặc biệt trạng thái, expiry và revision).
4. Ghi password hash, tiêu thụ token, thu hồi token khác, tăng revision/session epoch và ghi outbox **cùng transaction**.
5. COMMIT. Chỉ sau commit mới báo đã đổi mật khẩu thành công.

Token có thể bị thu hồi giữa bước 1 và bước 3; khi đó hash vừa tạo bị bỏ đi, **không ghi mật khẩu** và không coi request thành công. Đây là đánh đổi có chủ đích để giảm thời gian khóa database.

## 7. Mẫu Python điều phối: một transaction hoặc không có thay đổi

Đây là **pseudocode Python** để làm rõ trách nhiệm giữa lớp API, password hasher và database. Các hàm của repository/transaction chỉ có tên minh họa; người học cần thay bằng driver/framework và schema thực tế.

~~~python
from dataclasses import dataclass
import hashlib
import secrets

from argon2 import PasswordHasher, Type


@dataclass(frozen=True)
class ResetResult:
    changed: bool
    reason: str


argon = PasswordHasher(
    time_cost=3,
    memory_cost=65536,  # KiB = 64 MiB; cost cần benchmark
    parallelism=1,
    salt_len=16,
    hash_len=32,
    type=Type.ID,
)


def reset_password(raw_token: str, new_password: str, repo) -> ResetResult:
    # HTTPS, rate limiting, input validation và CSRF/Origin protection
    # theo thiết kế giao thức được thực hiện ở API boundary.

    if not isinstance(raw_token, str) or len(raw_token) > 128:
        return ResetResult(False, "invalid_or_expired")
    if not raw_token.isascii():
        return ResetResult(False, "invalid_or_expired")

    validate_new_password_policy(new_password)
    digest = hashlib.sha256(raw_token.encode("ascii")).digest()

    # Lookup chỉ dùng để định tuyến user lock, không cấp quyền reset.
    owner_id = repo.lookup_reset_token_owner(digest)
    if owner_id is None:
        return ResetResult(False, "invalid_or_expired")

    # Tốn CPU/RAM, phải hoàn thành trước khi mở DB transaction.
    # Mỗi lần hash tự sinh salt riêng.
    new_hash = argon.hash(new_password)

    with repo.transaction() as tx:
        user = tx.lock_user_for_update(owner_id)
        token = tx.lock_valid_reset_token_for_update(
            digest=digest,
            user_id=owner_id,
            purpose="password_reset",
        )
        # Phải kiểm tra expires_at ở thời điểm quyết định trong TX.
        if (
            user is None
            or token is None
            or not user.can_reset_password
            or token.issued_password_revision != user.password_revision
        ):
            tx.rollback()
            return ResetResult(False, "invalid_or_expired")

        # Các phương thức update phải kiểm tra affected_rows == 1.
        tx.replace_password_credential(user.id, "argon2id", new_hash)
        tx.bump_password_revision_and_session_epoch(user.id)
        tx.consume_reset_token(token.id)
        tx.revoke_other_reset_tokens(user.id, excluding_id=token.id)
        tx.insert_password_reset_outbox_event(user.id)

        # Transaction manager COMMIT tại đây, nếu không có lỗi.
    return ResetResult(True, "changed")
~~~

**Điều kiện để pseudocode an toàn khi hiện thực:**

- Mọi hàm ghi quan trọng trả số hàng cập nhật, hoặc tự ném lỗi nếu số hàng khác **1**; một thao tác lỗi phải khiến transaction **ROLLBACK**, không tiếp tục commit một phần.
- Mọi luồng thay mật khẩu khác (đổi mật khẩu khi đang đăng nhập, reset qua admin, phục hồi tài khoản) phải cùng tăng **password_revision/reset_epoch** hoặc thu hồi token tương ứng.
- Các đường reset phải thống nhất thứ tự khóa **user trước token** để tránh deadlock và điều kiện tranh chấp.
- Repo phải dùng transaction thật, không phải mỗi hàm update tự commit riêng; email không được gửi trong transaction.
- Cần xử lý lỗi commit mơ hồ (mất kết nối đúng lúc COMMIT) bằng cách tra cứu lại trạng thái an toàn; không khẳng định thất bại hoặc retry đổi mật khẩu tùy tiện.
- Không dùng giá trị raw_token, new_password hoặc new_hash làm nội dung log/audit/outbox. Chỉ trả trạng thái tối thiểu cho API.
- Nếu token không có trong DB, việc từ chối nhanh khác độ trễ token hợp lệ. Điều này không tự tạo cách đoán token 256 bit, nhưng cần rate limiting, đánh giá nguy cơ timing/oracle, tránh phân biệt tài khoản và không tuyên bố toàn bộ API constant-time.

Ví dụ **không** tự giải quyết bảo mật email, CSRF, MFA, xác thực kênh khôi phục hoặc session revocation khi dùng kho phiên ngoài DB. Chúng là những lớp kiểm soát độc lập phải được tích hợp.

## 8. Thu hồi các token khác và chính sách cấp lại

Một người dùng có thể yêu cầu reset nhiều lần. Tùy sản phẩm, có hai chính sách chính:

| Chính sách | Ưu điểm | Đánh đổi |
| --- | --- | --- |
| **Chỉ giữ token mới nhất** | Ít token còn hiệu lực; giao diện dễ giải thích. | Người khác có thể spam yêu cầu để liên kết cũ hết hiệu lực, gây phiền toái/DoS đối với người dùng. |
| **Cho phép nhiều token còn hiệu lực đến khi reset thành công** | Người dùng có thể dùng một email hợp lệ trước đó dù yêu cầu lại. | Có nhiều bearer token cùng hiệu lực; cần giới hạn số lượng, TTL và thu hồi tất cả sau khi có một reset thành công. |

Không có một chính sách đúng cho mọi hệ thống; lựa chọn phải nhất quán, bảo vệ chống lạm dụng và được diễn giải rõ trong UX. Dù chọn phương án nào, **một lần reset thành công phải làm mọi reset token đã cấp trước đó cho cùng tài khoản mất hiệu lực**.

### Cấp lại token có thay token cũ ngay không?

Nếu chọn **latest-only**, thao tác tạo token mới nên thu hồi các token cũ và ghi token mới trong **cùng transaction** theo khóa user. Tuy nhiên, khi một đối thủ chỉ biết email nạn nhân có thể liên tục yêu cầu cấp lại, mỗi yêu cầu sẽ vô hiệu hóa liên kết người dùng nhận trước đó. Cần chống lạm dụng bằng rate limiting, cooldown và UX gửi lại hợp lý.

Nếu chọn **multiple-live**, không cần thu hồi trên mỗi lần yêu cầu; nhưng cần giới hạn số token hoạt động, thời hạn ngắn, tránh gửi email không kiểm soát và **thu hồi toàn bộ** ngay sau reset thành công. Version/revision của credential là biện pháp bảo vệ bổ sung chống sai sót đường ghi.

### Khi người dùng đổi mật khẩu từ phiên đã xác thực

Giả sử người dùng đã vào tài khoản và đổi mật khẩu đúng cách trong lúc một reset link còn đang chờ:

~~~text
password_revision trước: 11
token đã cấp: issued_password_revision = 11

Người dùng đổi mật khẩu thành công:
password_revision sau: 12

Token cũ vẫn có expires_at trong tương lai,
nhưng issued_password_revision 11 != 12 => không còn hợp lệ.
~~~

Nên thu hồi rõ revoked_at cho token chưa dùng khi đổi mật khẩu, đồng thời tăng revision **cùng transaction** để bảo vệ cả khi logic dọn token bị chậm. Đây là cách tránh reset link cũ có thể thay lại mật khẩu mới.

## 9. Token thu hồi không đồng nghĩa phiên đăng nhập đã bị thu hồi

**Reset token** chỉ trao quyền đặt lại mật khẩu. **Session cookie**, **refresh token**, **access token JWT**, **API key** và **mật khẩu** là những loại credential khác nhau. Hủy reset token **không tự động hủy** phiên đang đăng nhập.

Sau khi reset thành công, thường cần một chính sách bổ sung:

1. **Vô hiệu hóa các phiên hiện hữu** theo rủi ro và quy định; nhiều hệ thống lựa chọn buộc đăng nhập lại trên tất cả thiết bị.
2. **Thu hồi refresh token** hoặc tăng session epoch để những client cũ không lấy access token mới.
3. Đối với JWT tự chứa, **chỉ thay password hash trong DB không làm JWT đã ký tự hết hiệu lực**. Cần token sống ngắn, kiểm tra trạng thái session/epoch hoặc hệ thống thu hồi token rõ ràng nếu yêu cầu hiệu lực ngay.
4. **Không tự động đăng nhập** sau reset nếu mô hình bảo mật yêu cầu người dùng đăng nhập lại; khuyến nghị chuyển về luồng đăng nhập chuẩn và đánh giá MFA.
5. Gửi thông báo bảo mật sau commit, không chứa token hay mật khẩu. Giám sát truy cập bất thường và hỗ trợ báo cáo thay đổi trái phép.

Một biến **session_epoch** tăng cùng transaction đổi mật khẩu chỉ hữu ích nếu các request authenticated **thực sự so sánh epoch** từ session/token với server-side state. Nếu session lưu ở bên thứ ba, worker đồng bộ qua outbox có thể tạo **khoảng trễ thu hồi**; không được tuyên bố đã đăng xuất ngay lập tức khi chỉ mới xếp hàng yêu cầu.

## 10. Expiry, cleanup, logging và khôi phục sự cố

### Hết hạn khác với xóa hàng dữ liệu

Chính sách nên xác định TTL token và thực thi tại **mỗi lần verify**. Một job cleanup có thể xóa hoặc lưu trữ bản ghi đã expired/consumed/revoked để giảm dữ liệu, nhưng **không được dùng việc hàng còn tồn tại trong database làm bằng chứng còn hiệu lực**.

Nếu xóa vĩnh viễn hàng token trước khi hết thời gian cần điều tra, có thể mất khả năng đối soát sự cố. Nếu giữ quá lâu, lượng thông tin trong database/backup tăng. Cần có chính sách retention, kiểm soát quyền và đối soát phù hợp yêu cầu riêng.

### Log chỉ metadata không bí mật

Có thể ghi tổng hợp các sự kiện: token issued, token consumed, token revoked, expired, invalid attempt, reset completed, revision changed, session revocation queued/applied. **Không** ghi:

- Raw reset token, URL hoàn chỉnh có token, query string chứa token.
- Mật khẩu cũ, mật khẩu mới, pepper hoặc HMAC key.
- Encoded password hash, token digest nguyên vẹn hoặc message payload nhạy cảm.
- Nội dung xác minh danh tính hay email một cách không cần thiết.

Các chỉ số có ích: số token còn active theo tuổi, số token bị tiêu thụ, tỷ lệ invalid/expired, số resend, số cố gắng dùng token đã consumed, số CAS/transaction conflict, độ trễ Argon2id và hàng đợi thu hồi phiên.

### Lỗi hệ thống và commit mơ hồ

Nếu password update và token consumed nằm trong cùng transaction, lỗi trước COMMIT phải rollback cả hai. Tuy nhiên, **mất kết nối đúng lúc commit** có thể khiến ứng dụng không biết chắc DB đã commit hay chưa. Khi đó không được gửi thông báo “reset thất bại” rồi tự động thực hiện lại thay đổi trên giả định token còn hiệu lực.

Có thể tra cứu trạng thái bằng event ID và kết quả đã commit, rồi hướng người dùng đăng nhập bằng mật khẩu mới hoặc yêu cầu lại reset nếu cần, tùy chính sách. Trong mọi trường hợp, token đã consumed không được tái sử dụng.

## 11. Những lỗi thường gặp khi thu hồi reset token

| Sai lầm | Vì sao nguy hiểm? | Cách làm đúng |
| --- | --- | --- |
| Chỉ xóa token trên giao diện sau khi reset. | Client có thể giữ URL hoặc mở lại từ trình duyệt khác. | Server phải lưu trạng thái consumed/revoked và kiểm tra mỗi lần. |
| Kiểm tra token trước transaction rồi thay password mà không kiểm tra lại. | Hai request có thể đồng thời thấy token active. | Khóa/cập nhật token nguyên tử trong transaction thay password. |
| Đổi password, commit rồi mới đánh dấu used. | Tiến trình có thể chết giữa hai bước, để token tái sử dụng. | Password update + token consume + revoke khác phải atomically. |
| Chỉ khóa từng token, không bảo vệ user khi có nhiều token. | Hai token khác nhau có thể cùng reset tài khoản. | Khóa user theo thứ tự thống nhất; tăng revision/epoch. |
| Chỉ chạy cron xóa token expired mỗi giờ. | Token quá hạn có thể vẫn sử dụng trước khi cron chạy. | Kiểm tra expires_at ở mọi lần xác minh. |
| Xóa một token khi đổi mật khẩu nhưng bỏ các token còn lại. | Liên kết reset cũ khác vẫn thay mật khẩu được. | Thu hồi toàn bộ token trước đó và/hoặc kiểm tra credential revision. |
| Lưu token thô để dễ tìm kiếm. | Lộ DB có thể đồng nghĩa lộ quyền reset. | Lưu digest/HMAC của token entropy cao; bảo vệ token ngoài DB. |
| Dùng SHA-256 để hash mật khẩu vì đã dùng nó cho token. | Mật khẩu con người có entropy thấp, dễ đoán ngoại tuyến. | Hash mật khẩu bằng Argon2id/scrypt hoặc thuật toán được phê duyệt. |
| Gửi token trong access log, analytics, email tracking. | Token rò qua hệ thống phụ không được bảo vệ như credential. | Redact URL/query, Referrer-Policy, không ghi token. |
| Cho token reset hoạt động như session đăng nhập. | Mở rộng đặc quyền của bearer secret. | Token chỉ cho phép thao tác reset đã giới hạn. |
| Chỉ thu hồi reset token và tuyên bố “đã đăng xuất mọi nơi”. | Session/JWT/refresh token là credential riêng. | Thực thi/giám sát session revocation theo kiến trúc. |
| Dùng xác thực thành công để bỏ qua kiểm tra account status. | Tài khoản bị khóa vẫn có thể đổi credential ngoài ý muốn. | Kiểm tra policy trạng thái user trong transaction. |

## 12. Tình huống thực tế: hai liên kết và hai thiết bị

Người dùng nhận hai email reset, tạo token **A** và **B**, cả hai còn hạn. Trên thiết bị thứ nhất, người dùng dùng A đặt mật khẩu mới. Gần như đồng thời, trên thiết bị thứ hai, một phiên thử dùng B.

**Nếu chỉ kiểm tra token riêng lẻ**: hai request có thể đều vượt qua kiểm tra “token unused”, rồi lần reset sau ghi đè mật khẩu lần trước.

**Thiết kế an toàn** thực hiện như sau:

1. Cả hai request được rate limit, kiểm tra token và chuẩn bị password hash Argon2id với salt riêng.
2. Request A khóa hàng user trước, xác minh lại token A trong transaction, cập nhật password hash, tăng password_revision, đánh dấu A consumed và B revoked, sau đó commit.
3. Request B phải chờ khóa user. Khi tiếp tục, token B đã revoked **hoặc** issued_password_revision không còn khớp. B bị từ chối; hash đã chuẩn bị không được lưu.
4. Sau reset thành công, cơ chế thu hồi phiên theo chính sách được thực thi; thông báo bảo mật được gửi sau commit.
5. Nếu người dùng nhấp lại liên kết A, server nhận biết token đã consumed và **không** thực hiện thay mật khẩu một lần nữa.

### Ma trận kiểm thử

| Trường hợp | Kết quả mong đợi |
| --- | --- |
| Token đúng, chưa dùng, chưa hết hạn, revision khớp | Được dùng để đặt mật khẩu mới **tối đa một lần**. |
| Token sai định dạng hoặc không tồn tại | Không đổi mật khẩu, thông báo ngoài trung tính. |
| Token đã consumed | Không thể reset lần nữa, kể cả cùng mật khẩu. |
| Token bị revoked | Không thể reset dù expires_at còn trong tương lai. |
| Token đã hết hạn nhưng cron chưa dọn | Bị từ chối ngay khi kiểm tra expiry. |
| Hai request sử dụng **cùng token** đồng thời | Tối đa một transaction thành công. |
| Hai request sử dụng **hai token cùng user** đồng thời | Tối đa một reset từ revision cũ thành công. |
| Đổi mật khẩu trong phiên trước khi dùng reset link | Reset link cũ không còn hiệu lực. |
| Password hash thành công nhưng DB transaction rollback | Mật khẩu cũ và token vẫn theo trạng thái trước giao dịch. |
| Password commit thành công nhưng response bị mất | Token đã consumed, không thể dùng lại; hệ thống xử lý kết quả mơ hồ an toàn. |
| Email reset được gửi trùng | Cùng bearer token vẫn chỉ dùng được một lần. |
| Thu hồi reset token thành công nhưng session chưa thu hồi | Không được tuyên bố đã đăng xuất mọi phiên; theo dõi session epoch/revoke. |
| Có nhiều lần request reset liên tiếp | Rate limiting và chính sách latest-only/multiple-live được tuân thủ. |

### Checklist trước khi đưa vào production

- Token có **entropy cao từ CSPRNG**, giới hạn mục đích, tài khoản và TTL ngắn.
- Database lưu **digest/HMAC token**, không giữ raw bearer token và không log URL chứa nó.
- Xác minh trạng thái **chưa dùng, chưa thu hồi, chưa hết hạn, revision hợp lệ** tại điểm xử lý trong transaction.
- Password mới được hash bằng **Argon2id với salt mới**, m/t/p đã benchmark; không lưu mật khẩu bản rõ.
- Cập nhật password, consumed token, revoked token khác và password_revision/session_epoch **cùng một DB transaction**.
- Mọi đường đổi/reset mật khẩu cập nhật revision/epoch nhất quán; khóa user trước token để xử lý race.
- Có rate limiting, giới hạn chiều dài input, giới hạn hash concurrency và thông báo lỗi không lộ tài khoản.
- Hệ thống phân biệt **reset token revocation** với **session/refresh-token revocation** và bảo đảm chính sách phiên sau reset.
- TTL được kiểm tra khi sử dụng, không phụ thuộc cleanup job; token dùng một lần và bị thu hồi trước hạn khi cần.
- Có kiểm thử concurrent reset, email resend, rollback, commit mơ hồ và lộ token/log.

**Ghi nhớ:** Thu hồi reset token không chỉ là xóa một liên kết trên giao diện hay chờ cron xóa database. Một reset an toàn phải khiến token **không thể dùng lại**, vô hiệu hóa các liên kết cũ khác và ghi password hash mới **atomically** với trạng thái token. **Khóa theo user + password revision/epoch** giúp ngăn hai token khác nhau cùng đổi mật khẩu; việc thu hồi session còn cần cơ chế riêng ở tầng quản lý phiên.

**Tài liệu tham khảo:** [OWASP Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html), [OWASP Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html), [OWASP Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html), [NIST SP 800-63B](https://pages.nist.gov/800-63-4/sp800-63b.html), [PostgreSQL Transaction Isolation](https://www.postgresql.org/docs/current/transaction-iso.html) và [RFC 9106 — Argon2 Memory-Hard Function](https://www.rfc-editor.org/rfc/rfc9106). Khi triển khai cần đối chiếu chính sách bảo mật, schema và phiên bản thư viện thực tế.
