# Recovery factor: yếu tố khôi phục tài khoản và cách thiết kế an toàn

## 1. Recovery factor là gì?

**Recovery factor** (yếu tố hoặc phương tiện khôi phục) là bằng chứng, kênh hoặc cơ chế được hệ thống chấp nhận để **khôi phục quyền truy cập tài khoản** khi người dùng không còn sử dụng được một phương thức xác thực thông thường. Ví dụ: người dùng quên mật khẩu, mất thiết bị tạo mã MFA, làm mất khóa bảo mật hoặc không truy cập được ứng dụng xác thực.

Một recovery factor có thể là **mã dự phòng (backup/recovery code)** được cấp trước, **một authenticator khác đã đăng ký**, một **kênh email/điện thoại đã xác minh**, hoặc một **quy trình hỗ trợ/kiểm tra danh tính** có kiểm soát. Các phương án này **không có cùng mức bảo đảm**. Sở hữu một địa chỉ email đăng ký trước đó không tự động chứng minh một người có đủ quyền để thay thế mọi yếu tố xác thực mạnh của tài khoản.

Bài **“Recovery factor”** thuộc chương **Khôi phục tài khoản**, trong module **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING**. Module giúp lưu và xác minh mật khẩu trước nguy cơ dò đoán ngoại tuyến, phân biệt password hashing với mã hóa thông thường; so sánh Argon2id, bcrypt, scrypt, PBKDF2; thực hành salt, điều chỉnh chi phí, nâng cấp hash và bảo vệ luồng đăng nhập. Khôi phục tài khoản là mắt xích quan trọng: **password hashing mạnh không ngăn được kẻ tấn công nếu kênh recovery cho phép đặt lại mật khẩu hoặc bỏ MFA quá dễ dàng**.

### Kết quả học tập

Sau bài này, bạn có thể:

- Phân biệt **recovery factor**, **authentication factor**, **recovery channel** và **quy trình proofing**.
- Đánh giá điểm mạnh/yếu của backup code, authenticator dự phòng, email, SMS và hỗ trợ thủ công.
- Thiết kế vòng đời recovery factor: đăng ký, xác minh, lưu trữ, sử dụng một lần, thu hồi, thay thế và kiểm toán.
- Tạo mã recovery ngẫu nhiên đủ entropy, lưu dạng verifier thay vì plaintext và tiêu thụ **nguyên tử** để chặn replay.
- Thiết kế luồng quên mật khẩu, mất MFA và mất mọi yếu tố mà không tạo đường vòng yếu hơn đăng nhập thường.
- Kết hợp recovery với Argon2id/scrypt/bcrypt/PBKDF2, rate limit, thông báo bảo mật, quản lý phiên và ứng phó sự cố.

## 2. Phân biệt yếu tố xác thực và yếu tố khôi phục

Yếu tố xác thực thường được phân thành các nhóm như **điều người dùng biết** (mật khẩu), **điều người dùng sở hữu** (thiết bị/khóa bảo mật) và **đặc tính sinh trắc** trong một authenticator phù hợp. Còn recovery factor là thứ **được chính sách khôi phục của hệ thống chấp nhận để khôi phục hoặc thay thế các authenticator ấy**.

| Thuật ngữ | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Password (memorized secret)** | Bí mật người dùng biết để xác thực. | Mật khẩu được xác minh với Argon2id hash. |
| **Authenticator** | Phương tiện chứng minh quyền kiểm soát khi xác thực. | Passkey, khóa FIDO2, ứng dụng OTP. |
| **Recovery factor** | Bằng chứng hoặc phương tiện được dùng trong quy trình khôi phục. | Recovery code dùng một lần, authenticator dự phòng đã đăng ký. |
| **Recovery channel** | Kênh để gửi/chuyển yêu cầu hoặc bằng chứng khôi phục. | Hộp thư email, SMS, ứng dụng đã đăng nhập. |
| **Identity proofing / hỗ trợ thủ công** | Quy trình đánh giá thêm quyền sở hữu/danh tính khi thiếu yếu tố. | Quy trình hỗ trợ có xác minh nhiều tín hiệu và kiểm soát phê duyệt. |

Một kênh như email có thể hỗ trợ recovery, nhưng **không tự biến thành một authenticator chống phishing**. Tương tự, câu hỏi “thành phố sinh” có vẻ là thông tin chỉ chủ tài khoản biết, nhưng thường dễ đoán, dò tìm hoặc bị lộ và **không nên là bằng chứng duy nhất để khôi phục tài khoản nhạy cảm**.

### Recovery không nhất thiết đồng nghĩa reset mật khẩu

- **Quên mật khẩu:** người dùng còn kiểm soát một hoặc nhiều yếu tố khác; hệ thống cho phép thiết lập mật khẩu mới sau quy trình khôi phục hợp lệ.
- **Mất MFA:** người dùng biết mật khẩu nhưng không còn thiết bị MFA; cần **khôi phục/đăng ký lại authenticator**, không chỉ thay mật khẩu.
- **Mất cả mật khẩu lẫn MFA:** rủi ro cao hơn; không thể coi email hoặc thông tin công khai là tương đương với cả hai yếu tố đã mất.
- **Mất quyền truy cập email:** email không còn là kênh recovery hữu ích; cần một recovery factor khác đã dự phòng hoặc quy trình đã được đánh giá.

Với hệ thống có mức bảo đảm cao, quy trình khôi phục cần được xem xét như **thay đổi chứng thư/xác thực đặc quyền**, có thể yêu cầu nhiều bằng chứng độc lập, thời gian chờ hoặc kiểm duyệt thủ công.

## 3. Mô hình đe dọa: cửa hậu qua recovery

Giả sử ứng dụng đã lưu mật khẩu đúng chuẩn bằng Argon2id, salt 16 byte và work factor được benchmark; tài khoản yêu cầu MFA mỗi khi đăng nhập. Nếu nút “Mất MFA” chỉ yêu cầu câu trả lời cho một câu hỏi bảo mật dễ tra cứu, đối thủ có thể vượt qua MFA **mà không cần bẻ Argon2id hay lấy thiết bị xác thực**.

```mermaid
flowchart TD
    A["Tài khoản có password KDF mạnh + MFA"] --> B["Quy trình đăng nhập thông thường"]
    A --> C["Quy trình recovery"]
    B --> D["Yêu cầu password và authenticator hợp lệ"]
    C --> E{"Recovery factor đủ tin cậy?"}
    E -- "Không" --> F["Nguy cơ: chiếm tài khoản qua đường vòng"]
    E -- "Có" --> G["Giới hạn và xác minh quyền thay thế yếu tố"]
    G --> H["Đổi mật khẩu hoặc đăng ký lại authenticator"]
    H --> I["Quản lý phiên, thông báo và audit"]
```

### Những kiểu tấn công thường gặp

| Tấn công | Điểm nhắm | Tình huống |
| --- | --- | --- |
| **Chiếm hộp thư email** | Link/OTP reset gửi qua email. | Kẻ tấn công truy cập email rồi yêu cầu đổi mật khẩu dịch vụ. |
| **SIM swap / chiếm số điện thoại** | OTP hoặc link qua SMS. | Số điện thoại bị chuyển sang SIM do đối thủ kiểm soát. |
| **Phishing** | Recovery link, backup code, OTP. | Website giả mạo xin “mã khôi phục” để chiếm tài khoản thật. |
| **Social engineering helpdesk** | Xác minh thủ công và thao tác gỡ MFA. | Đối thủ giả giọng/giấy tờ/thông tin nhân viên để thuyết phục hỗ trợ. |
| **Token replay** | Mã khôi phục không bị hủy khi sử dụng. | Mã từng bị lộ vẫn được tái sử dụng sau khi chủ tài khoản đã dùng. |
| **Brute force mã ngắn** | Recovery code entropy thấp, không rate limit. | Bot thử nhiều mã hoặc token cho cùng tài khoản. |
| **Account enumeration** | API thông báo tài khoản tồn tại hay không. | Đối thủ dùng biểu mẫu quên mật khẩu để xây danh sách tài khoản. |
| **Lạm dụng thay recovery factor** | Đổi email/điện thoại ngay trước reset. | Kẻ tấn công dùng phiên bị đánh cắp để chuyển recovery sang kênh mình kiểm soát. |

**Điểm cốt lõi:** một recovery factor yếu có thể quyết định **độ an toàn thực tế của cả tài khoản**, cho dù password KDF đang sử dụng rất mạnh.

## 4. Các lựa chọn recovery factor và mức tin cậy

| Phương án | Cách sử dụng | Lợi ích | Giới hạn phải đánh giá |
| --- | --- | --- | --- |
| **Recovery code ngẫu nhiên dùng một lần** | Người dùng giữ sẵn các mã được tạo khi cấu hình tài khoản/MFA. | Không phụ thuộc email/SMS lúc khôi phục; có thể kiểm tra quyền giữ bí mật. | Mất hoặc lộ mã có thể dẫn tới chiếm tài khoản; phải đủ entropy, một lần và có rate limit. |
| **Authenticator dự phòng đã đăng ký** | Dùng khóa bảo mật/passkey hoặc authenticator khác vẫn còn kiểm soát. | Có thể duy trì bảo đảm tốt hơn so với fallback email đơn giản. | Người dùng cần đăng ký trước; thiết bị dự phòng cũng có thể mất hoặc bị lộ. |
| **Email đã xác minh** | Gửi liên kết hoặc mã reset đến hộp thư đã ràng buộc với tài khoản. | Phổ biến và dễ dùng cho khôi phục mật khẩu. | Phụ thuộc an toàn của email; không đương nhiên đủ để gỡ MFA ở tài khoản bảo đảm cao. |
| **SMS / số điện thoại** | Gửi mã qua số đã đăng ký. | Phổ biến với người dùng không có authenticator khác. | Rủi ro SIM swap, chuyển số, lộ tin nhắn; thường có mức bảo đảm thấp hơn lựa chọn chống phishing. |
| **Ứng dụng/thiết bị đã đăng nhập** | Yêu cầu xác nhận trên một thiết bị tin cậy còn hoạt động. | Thuận lợi nếu thiết bị còn nằm trong quyền kiểm soát của người dùng. | Phiên đăng nhập có thể bị đánh cắp; cần xác thực lại và ràng buộc thiết bị đủ mạnh. |
| **Hỗ trợ thủ công / proofing** | Quy trình nhiều bước, đánh giá bằng chứng độc lập và phê duyệt. | Đường phục hồi khi không còn yếu tố dự phòng. | Chi phí lớn, nguy cơ social engineering và lộ dữ liệu cá nhân; cần giới hạn quyền hỗ trợ. |

**Không có bảng xếp hạng tuyệt đối** cho mọi hệ thống. Một passkey được đồng bộ sang nhiều thiết bị có thuộc tính phục hồi và rủi ro khác khóa phần cứng riêng; một email cá nhân có bảo vệ tốt khác hộp thư chia sẻ. Chính sách recovery phải xét **tài sản được bảo vệ, mức bảo đảm xác thực, đối tượng người dùng và kênh thực tế**.

### Nên chuẩn bị nhiều đường khôi phục độc lập

Khi người dùng vẫn còn quyền đăng nhập mạnh, hệ thống có thể khuyến khích họ:

1. Đăng ký **hơn một authenticator** khi công nghệ và chính sách cho phép.
2. Tạo và cất giữ **backup codes** an toàn, không lưu trong email nháp hoặc tài liệu công khai.
3. Kiểm tra và duy trì quyền kiểm soát kênh khôi phục đã xác minh.
4. Biết trước quy trình hỗ trợ/khôi phục khi mất thiết bị, tránh làm theo liên kết lạ do đối thủ gửi.

Không nên buộc mọi người chỉ có **một số điện thoại** làm điểm phục hồi duy nhất, vì mất SIM có thể khiến họ không thể lấy lại tài khoản hoặc tạo cơ hội SIM swap.

## 5. Vòng đời recovery factor

Một recovery factor không chỉ có trạng thái “có/không”; nó có **vòng đời**:

```mermaid
flowchart LR
    A["Đăng ký factor"] --> B["Xác minh quyền kiểm soát"]
    B --> C["Factor đang hoạt động"]
    C --> D["Sử dụng recovery"]
    D --> E["Tiêu thụ một lần / cập nhật trạng thái"]
    E --> F["Cấp factor mới hoặc kết thúc recovery"]
    C --> G["Thu hồi / thay thế"]
    G --> A
```

### Giai đoạn đăng ký

Người dùng chỉ nên thêm hoặc đổi recovery factor sau khi đã được **xác thực phù hợp**. Với thay đổi nhạy cảm (email khôi phục, số điện thoại, thiết bị MFA, backup codes), cân nhắc **reauthentication**, MFA/step-up, thông báo đến kênh cũ và độ trễ có kiểm soát theo rủi ro.

Ví dụ: không nên cho một phiên trình duyệt vừa bị đánh cắp thay email và **ngay lập tức** dùng email mới đó để gỡ toàn bộ MFA mà không qua lớp xác minh độc lập.

### Giai đoạn bảo quản

- **Recovery code**: chỉ hiển thị plaintext **một lần khi phát hành** qua phiên/kênh an toàn, khuyến khích người dùng lưu trong password manager hoặc nơi an toàn ngoại tuyến.
- **Email/điện thoại**: lưu định danh kênh và trạng thái xác minh; không coi “đã nhập địa chỉ” là “đã kiểm soát địa chỉ”.
- **Authenticator dự phòng**: lưu khóa công khai/metadata theo giao thức, không lưu private key phía server.
- **Pepper/secret của dịch vụ**: nếu dùng để bảo vệ digest recovery code, giữ **ngoài** database chứa code verifier, có kiểm soát xoay vòng và khôi phục.

### Giai đoạn sử dụng

Hệ thống kiểm tra mã/kênh, thời hạn, phạm vi quyền hạn và **tiêu thụ mã dùng một lần một cách nguyên tử**. Sau khi recovery được chấp nhận, chỉ cho thực hiện **hành động đã cấp quyền** như reset mật khẩu hoặc đăng ký lại một authenticator, không tự động mở toàn bộ chức năng tài khoản.

### Giai đoạn thu hồi và thay thế

Recovery code đã dùng, bị báo mất, nghi bị lộ hoặc được thay bằng bộ mã mới phải bị **thu hồi**. Việc tạo bộ recovery code mới thường nên vô hiệu hóa bộ cũ theo chính sách rõ ràng và thông báo bảo mật. Với email/điện thoại, việc thay đổi phải qua quy trình xác minh kênh mới và giảm rủi ro kênh cũ bị chiếm.

## 6. Recovery code khác mật khẩu như thế nào?

Hai loại đều là bí mật, nhưng có khác biệt rất quan trọng về entropy và cách lưu:

| Thuộc tính | Mật khẩu do con người chọn | Recovery code ngẫu nhiên |
| --- | --- | --- |
| Nguồn sinh | Do người dùng nghĩ ra hoặc password manager tạo. | **CSPRNG** phía hệ thống. |
| Độ đoán được | Có thể thấp, chứa từ phổ biến và thông tin cá nhân. | Được thiết kế có entropy cao, phân phối ngẫu nhiên. |
| Mục đích | Xác thực thường xuyên hoặc theo phiên. | Khôi phục ít khi sử dụng; thường chỉ một lần. |
| Lưu verifier | Dùng **password KDF có cost** như Argon2id/scrypt/bcrypt/PBKDF2 và salt riêng. | Có thể dùng **digest SHA-256 hoặc HMAC** nếu mã thực sự ngẫu nhiên đủ entropy; cần kiểm soát replay/rate limit. |
| Cách xác minh | Dùng salt và tham số KDF đã lưu. | Kiểm tra verifier đúng, scope, expiration và tiêu thụ nguyên tử. |

Với mã recovery được sinh từ **24 byte ngẫu nhiên (192 bit)**, công việc dò đoán brute force là ngoài khả năng thực tế nếu nguồn ngẫu nhiên an toàn, mã không rò rỉ và verifier được triển khai đúng. Vì vậy **HMAC-SHA256** có khóa phía server có thể là một lựa chọn phù hợp cho mã loại này; không nên sao chép lập luận đó sang **mật khẩu con người tự đặt**. Mật khẩu yếu vẫn bắt buộc dùng KDF chuyên dụng có work factor.

Không thiết kế recovery code bằng username, timestamp, `random.random()`, số tăng dần hoặc mã 6 chữ số không có giới hạn thử nghiêm ngặt. OTP ngắn có thể tồn tại trong một giao thức có giới hạn thời gian/số lần thử, nhưng không phải vật thay thế tương đương mã khôi phục dài cất giữ lâu dài.

### Định dạng recovery code

Mã cần vừa dễ sao chép vừa đủ entropy. Ví dụ:

```text
recovery_code = base64url(CSPRNG(24 bytes))
             = chuỗi 32 ký tự, không có dấu "="
```

Đây là **mô hình minh họa**. Base64url chỉ **mã hóa dạng text**, không tăng entropy và không phải encryption. Mã bí mật thực tế có thể kèm tiền tố nhận diện không bí mật hoặc nhóm ký tự cho dễ đọc, nhưng quy tắc chuẩn hóa dấu gạch/khoảng trắng phải được định nghĩa rõ và nhất quán ở cả lúc cấp lẫn lúc verify.

## 7. Ví dụ Python: tạo và kiểm tra recovery code

Đoạn mã sau minh họa **lõi xử lý bí mật** cho một bộ mã recovery ngẫu nhiên. Nó dùng `secrets` để tạo mã và **HMAC-SHA256** để lưu verifier. Khóa HMAC phải do hạ tầng secrets/KMS cung cấp và không được lưu chung bảng recovery codes.

```python
import base64
import hashlib
import hmac
import re
import secrets

# 24 byte ngẫu nhiên -> 32 ký tự Base64url không padding.
CODE_RE = re.compile(r"\A[A-Za-z0-9_-]{32}\Z")


def new_recovery_code() -> str:
    return secrets.token_urlsafe(24)


def recovery_code_digest(code: str, secret_key: bytes) -> bytes:
    # Kiểm tra định dạng trước khi thực hiện tra cứu.
    if type(code) is not str or CODE_RE.fullmatch(code) is None:
        raise ValueError("invalid_recovery_code_format")
    if type(secret_key) is not bytes or len(secret_key) < 32:
        raise ValueError("invalid_server_key_configuration")
    return hmac.new(
        secret_key,
        code.encode("ascii"),
        hashlib.sha256,
    ).digest()


def issue_recovery_codes(count: int, secret_key: bytes):
    if type(count) is not int or not 1 <= count <= 10:
        raise ValueError("invalid_code_count")
    # Trả plaintext chỉ để hiển thị MỘT LẦN cho người dùng đã xác thực.
    # DB lưu digest và metadata, không lưu các plaintext code.
    codes = [new_recovery_code() for _ in range(count)]
    digests = [recovery_code_digest(code, secret_key) for code in codes]
    return codes, digests


def digest_matches(code: str, stored_digest: bytes, secret_key: bytes) -> bool:
    if type(stored_digest) is not bytes or len(stored_digest) != 32:
        return False
    try:
        actual = recovery_code_digest(code, secret_key)
    except ValueError:
        return False
    return hmac.compare_digest(actual, stored_digest)


# Demo cục bộ: trong production, key phải đến từ secret manager,
# tồn tại ổn định giữa các lần restart và có key ID để quản lý rotation.
demo_key = secrets.token_bytes(32)
one_time_plaintexts, record_digests = issue_recovery_codes(2, demo_key)
assert digest_matches(one_time_plaintexts[0], record_digests[0], demo_key)
assert not digest_matches(one_time_plaintexts[1], record_digests[0], demo_key)
```

**Lưu ý quan trọng về phạm vi của code:**

- Ví dụ **chưa có database, TTL, giới hạn thử, factor scope, replay protection hay xác thực chủ thể**; không được dùng hàm `digest_matches` một mình để cho phép reset.
- `demo_key` chỉ có giá trị cho **minh họa trong một tiến trình**. Nếu sinh khóa mới mỗi lần khởi động production, các digest cũ sẽ **không xác minh được**. Cần khóa ổn định được quản lý ngoài DB, ID phiên bản khóa và quy trình rotation.
- Không `print`, log, trace hoặc gửi các plaintext codes đến analytics. Khi trả mã cho màn hình cấp phát, có kênh TLS, phiên đã xác thực phù hợp và cơ chế tránh cache/lưu lại giá trị bí mật.
- `HMAC-SHA256` ở đây dành cho **mã ngẫu nhiên entropy cao**, không phải thay thế password hashing cho mật khẩu do người dùng đặt.
- Nếu loại mã recovery đã sử dụng thuật toán khác, cần một record có phiên bản định dạng rõ ràng; không cố xác minh bằng HMAC mới khi record cũ còn verifier khác.

### Lưu record nào trong database?

Một schema minh họa theo PostgreSQL:

```sql
CREATE TABLE account_recovery_codes (
    code_id        UUID PRIMARY KEY,
    user_id        UUID NOT NULL,
    purpose        TEXT NOT NULL,
    key_id         TEXT NOT NULL,
    code_digest    BYTEA NOT NULL,
    created_at     TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    expires_at     TIMESTAMPTZ,
    consumed_at    TIMESTAMPTZ,
    revoked_at     TIMESTAMPTZ
);
```

Ứng dụng cần ràng buộc bảng với account, giới hạn giá trị `purpose`, quản lý `key_id` trong danh sách được phép và kiểm soát quyền DB. Tùy loại mã dự phòng, `expires_at` có thể không bắt buộc nhưng **mã phải dùng một lần, có khả năng thu hồi và có chính sách thay thế**. Reset token gửi qua email thường có TTL ngắn hơn các backup codes cất giữ lâu dài.

**Không lưu** `code` dạng rõ trong bảng, ngay cả khi cột được mã hóa at rest. Trên hệ thống có khóa HMAC, `code_digest` là verifier để tra cứu và sử dụng nguyên tử.

## 8. Single-use phải được thực thi nguyên tử, không chỉ kiểm tra bằng if

Một sai lầm phổ biến:

```text
Request A: SELECT code còn unused? -> Có
Request B: SELECT code còn unused? -> Có
Request A: reset MFA
Request B: reset MFA
Request A: UPDATE code thành consumed
Request B: UPDATE code thành consumed
```

Nếu chỉ kiểm tra trạng thái rồi cập nhật sau, **cùng một recovery code có thể được dùng hai lần** khi có request đồng thời.

Một mẫu SQL tiêu thụ nguyên tử:

```sql
-- Thực thi trong transaction sau khi đã xác định user_id,
-- purpose và key_id hợp lệ, đồng thời đã qua rate limit.
BEGIN;

UPDATE account_recovery_codes
SET consumed_at = CURRENT_TIMESTAMP
WHERE user_id = :user_id
  AND purpose = :purpose
  AND key_id = :key_id
  AND code_digest = :provided_digest
  AND consumed_at IS NULL
  AND revoked_at IS NULL
  AND (expires_at IS NULL OR expires_at > CURRENT_TIMESTAMP)
RETURNING code_id;

-- Chỉ khi trả về đúng một code_id mới được tiếp tục thao tác
-- recovery nằm trong cùng transaction hoặc quy trình ràng buộc.
-- Nếu 0 dòng: ROLLBACK và trả lỗi chung.

-- Ví dụ: thay đổi trạng thái factor/credential theo quyền được cấp.
-- Phải đảm bảo rollback khi thao tác tiếp theo thất bại.
COMMIT;
```

Đây là **mẫu logic**, không phải migration hoàn chỉnh. Cần ràng buộc duy nhất thích hợp để không có nhiều record cùng digest/purpose/key ID cho một user; chỉ cho phép **đúng một hàng** được tiêu thụ. Gắn việc thay đổi factor/mật khẩu với việc tiêu thụ code trong cùng transaction hoặc một workflow bền vững có trạng thái **không thể replay**. Nếu `UPDATE` thành công nhưng thao tác recovery thất bại rồi rollback, code không nên bị tiêu thụ lặng lẽ; nếu đã commit, retry phải dùng trạng thái/idempotency đúng thiết kế chứ không tái dùng code.

**Không có sự bảo đảm single-use** chỉ vì ứng dụng gọi `DELETE` một lúc nào đó sau khi đã cho phép reset. Khi có nhiều instance, điểm quyết định phải được đồng bộ qua DB hoặc kho trạng thái có primitive nguyên tử.

### Giới hạn thử và hành vi không khớp

- Giới hạn số lần thử mã theo **tài khoản, nguồn yêu cầu và tín hiệu rủi ro**; không chỉ kiểm tra regex.
- Không trả “mã thuộc tài khoản khác”, “mã đã dùng” hoặc “tài khoản không tồn tại” cho client không được xác thực.
- Không log mã do người dùng gửi, digest đầy đủ, body, query URL hoặc các biến cục bộ chứa token.
- Nếu kho dữ liệu/khóa HMAC lỗi, **fail closed** và ghi lỗi hạ tầng nội bộ; không coi là mã không khớp rồi thử một phương án yếu hơn.
- Sau khi dùng mã thành công, cân nhắc **hủy các mã còn lại và phát bộ mới** theo chính sách rủi ro; không tự in/gửi mã mới qua kênh không an toàn.

## 9. Thiết kế ba luồng khôi phục thường gặp

### 9.1. Quên mật khẩu nhưng còn email hoặc recovery factor hợp lệ

```mermaid
flowchart TD
    A["Yêu cầu quên mật khẩu"] --> B["Phản hồi chung, không tiết lộ account"]
    B --> C["Áp dụng rate limit và đánh giá rủi ro"]
    C --> D["Gửi token ngẫu nhiên đến kênh đã xác minh nếu hợp lệ"]
    D --> E["Người dùng trình token"]
    E --> F{"Token hợp lệ, đúng purpose, chưa dùng, chưa hết hạn?"}
    F -- "Không" --> G["Từ chối chung và giám sát"]
    F -- "Có" --> H["Kiểm tra chính sách cần yếu tố bổ sung"]
    H --> I["Cho chọn mật khẩu mới"]
    I --> J["Hash bằng Argon2id hoặc KDF hiện hành với salt mới"]
    J --> K["Tiêu thụ token và cập nhật credential nguyên tử"]
    K --> L["Quản lý phiên, thông báo đổi mật khẩu"]
```

Lưu ý:

1. **Thông báo chung** khi gửi yêu cầu để tránh dò tài khoản; giới hạn số lần gửi để không spam email/SMS.
2. Token nên được sinh từ **CSPRNG**, có entropy cao, **ràng buộc tài khoản, mục đích, hạn sử dụng và trạng thái một lần**; chỉ gửi qua kênh đã được xác minh.
3. Không gửi **mật khẩu mới** qua email. Người dùng nhập mật khẩu mới qua website/app chính thức có TLS và chính sách chống phishing.
4. Password mới phải được kiểm tra theo chính sách rồi hash bằng **KDF hiện hành**, salt mới; **không sửa cost/salt của hash cũ**.
5. Sau commit, đánh giá thu hồi phiên/refresh token, thông báo đến kênh đã đăng ký và các yếu tố nguy cơ.

Link email có token trong URL là **bearer secret**. Token URL có thể rò qua browser history, referrer, proxy log, analytics hoặc third-party scripts. Nên giảm nguy cơ bằng HTTPS, `Referrer-Policy: no-referrer`, không nhúng nội dung bên thứ ba trên trang reset, không log URL đầy đủ và xử lý trao đổi token sang phiên reset hạn chế quyền. Không phụ thuộc vào việc “URL khó đoán” nếu token vẫn bị ghi log.

### 9.2. Người dùng nhớ mật khẩu nhưng mất thiết bị MFA

Đây không chỉ là `forgot-password`. Nếu hệ thống cho **một liên kết email đơn giản** gỡ MFA, kẻ tấn công chiếm mailbox có thể bỏ qua lớp bảo vệ MFA của tài khoản.

Một luồng hợp lý tùy mức bảo đảm:

- Đánh giá password hiện tại, trạng thái tài khoản và rủi ro, nhưng nhớ rằng **password đúng không tự thay thế được MFA đã mất**.
- Ưu tiên **authenticator dự phòng** hoặc **recovery code** đã đăng ký từ trước.
- Thực thi mã recovery một lần, giới hạn thử, kiểm tra scope cho hành động **đăng ký lại yếu tố**; có thể yêu cầu bước xác minh bổ sung nếu nguy cơ cao.
- Khi bổ sung authenticator mới, xác minh rằng người dùng **thực sự kiểm soát** authenticator mới trước khi liên kết.
- Thông báo thay đổi yếu tố đến các kênh đã tồn tại, cân nhắc khóa/chờ ngắn hoặc quy trình xét duyệt ở tài khoản đặc biệt.

Đừng tự động coi recovery code là **quyền vô hạn** để sửa email, đổi password, gỡ tất cả MFA và xuất dữ liệu nhạy cảm. Quyền của mã phải được xác định theo `purpose` và chính sách risk-based.

### 9.3. Mất cả password, email, MFA và backup codes

Khi không còn bằng chứng độc lập, hệ thống không thể “khôi phục an toàn tuyệt đối” chỉ từ những gì người dùng khai miệng. Cần một quy trình có thể:

- Yêu cầu thêm bằng chứng độc lập, kiểm soát thời gian chờ và kênh thông báo.
- Xác minh bằng quy trình identity proofing phù hợp mức nhạy cảm của tài khoản, tránh thu thập giấy tờ không cần thiết.
- Giới hạn nhân viên hỗ trợ có quyền reset authenticator; có thể dùng **phê duyệt kép**, audit và giới hạn rủi ro.
- Có đường từ chối và hỗ trợ chính thức khi không đủ bằng chứng. **Khả năng không khôi phục được** trong một số trường hợp là một đánh đổi cần mô tả trung thực.

Câu hỏi bảo mật từ dữ liệu công khai (tên thú cưng, ngày sinh, trường học) không phải phương án đủ mạnh để thay toàn bộ authenticator. Những thông tin này thường có thể bị thu thập qua mạng xã hội, dữ liệu rò rỉ hoặc social engineering.

## 10. Ràng buộc, thay thế và hủy recovery factor

### Khi thêm factor mới

Một bước thêm email, số điện thoại, passkey hoặc backup codes mới phải xét:

1. Phiên hiện tại có đủ mới và đủ mức bảo đảm không?
2. Có yêu cầu **reauthentication** hoặc authenticator khác để xác nhận quyền thay đổi không?
3. Kênh mới đã được **xác minh quyền kiểm soát** chưa?
4. Có cần thông báo đến **kênh cũ** và chờ/khóa thao tác nhạy cảm trong một khoảng không?
5. Có thể hoàn tác hoặc báo cáo hành vi đáng ngờ bằng đường chính thức mà không mở thêm cửa tấn công không?

### Sau khi thay password hoặc MFA thành công

- Tạo **password hash record mới** bằng Argon2id (hoặc KDF đã được phê duyệt) với salt ngẫu nhiên; không lưu plaintext.
- Theo chính sách, thu hồi những phiên khác, refresh token, phiên rủi ro hoặc khả năng đăng nhập thiết bị cũ.
- Vô hiệu hóa reset tokens đã dùng/còn treo; xử lý backup codes cũ nếu factor bị thay thế.
- Thông báo bảo mật qua kênh đã xác minh, **không gửi mật khẩu hoặc recovery code** trong email xác nhận.
- Ghi audit **mã sự kiện và metadata cần thiết**, không log secret, token, hash đầy đủ hay hình ảnh giấy tờ.

Không nên tự **mở sẵn một phiên đăng nhập đầy đủ** chỉ vì người dùng bấm link reset password: thay mật khẩu thành công và hoàn tất xác thực để cấp phiên là hai quyết định khác nhau. Nếu cần cho phép luồng đăng nhập tiếp, áp dụng chính sách MFA/rủi ro một cách nhất quán.

## 11. Recovery factor và bảo vệ hash mật khẩu

Hệ thống quản lý **hai loại verifier** khác nhau:

| Dữ liệu | Cách tạo/lưu | Cách kiểm tra |
| --- | --- | --- |
| Mật khẩu thông thường | `Argon2id(password, salt, m,t,p)` hoặc bcrypt/scrypt/PBKDF2 theo chính sách; lưu đủ metadata. | Verifier đọc salt/cost đã lưu; không tạo salt mới khi verify. |
| Recovery code ngẫu nhiên dài | Sinh bằng CSPRNG, lưu digest SHA-256/HMAC với scope, version, key ID, trạng thái một lần. | So verifier an toàn và **tiêu thụ nguyên tử** cùng thay đổi được phép. |
| Token reset email ngẫu nhiên | CSPRNG, verifier server-side, gắn account/purpose/TTL, trạng thái sử dụng. | Kiểm tra token/hạn/scope, rate limit và transaction. |
| Authenticator passkey/FIDO2 | Lưu khóa công khai và metadata theo chuẩn. | Kiểm tra chứng minh mật mã theo giao thức, không so password hash. |
| Mã OTP ngắn | Theo giao thức TOTP/HOTP hoặc cơ chế được thiết kế. | Giới hạn số lần thử, chống replay theo khả năng giao thức; không coi OTP ngắn là backup code dài. |

Việc **salt công khai** trong password hash record không có nghĩa secret của reset token hoặc recovery code cũng nên công khai. Khác biệt nằm ở **entropy và mục tiêu**: password thường do con người chọn và dễ đoán, nên cần password KDF tốn tài nguyên. Token ngẫu nhiên entropy cao cần được bảo vệ khỏi lộ trực tiếp, ràng buộc quyền hạn và tái sử dụng.

**Không hash một token reset đã cấp rồi gọi đó là password hash nâng cấp**, và không bao giờ dùng recovery code thay cho salt. Mỗi loại bí mật có quy tắc tạo, lưu, xác minh và thu hồi riêng.

## 12. Giới hạn thử, chống lạm dụng và chống dò tài khoản

Recovery endpoint là mục tiêu hấp dẫn vì có thể dẫn đến thay mật khẩu hoặc vô hiệu hóa MFA. Những kiểm soát thường cần:

- **Rate limit đa tín hiệu:** theo tài khoản nếu đã định danh, nguồn mạng, thiết bị, mã recovery/flow và hành vi; tránh tạo state vô hạn cho tên tài khoản không tồn tại.
- **Giới hạn tác vụ đồng thời** và kích thước body/chuỗi token trước khi tra cứu, so digest hay gọi KDF.
- **Câu trả lời công khai chung:** với yêu cầu “gửi link khôi phục”, không tiết lộ email/tài khoản có tồn tại hay không.
- **Không xác nhận trạng thái token cụ thể:** tránh phân biệt mã đúng của tài khoản khác, mã đã dùng hoặc mã của tài khoản tồn tại.
- **Kiểm soát số lần gửi thông báo:** ngăn email/SMS flooding và không lộ toàn bộ email/điện thoại trong response.
- **Chống CSRF và session fixation** ở các trang recovery dùng cookie; không dùng GET chứa token để tự thực hiện thao tác thay đổi trạng thái nguy hiểm.
- **Theo dõi bất thường:** nhiều yêu cầu reset, thay recovery factor, nhiều OTP sai, đăng nhập từ thiết bị mới hoặc truy cập bất thường sau phục hồi.
- **Giới hạn quyền token:** token cho đổi mật khẩu không được dùng để đổi email, gỡ MFA hoặc đọc dữ liệu tài khoản nếu chính sách không cấp quyền đó.

### Chống phá hoại người dùng qua recovery

Nếu người ngoài chỉ cần nhập email của nạn nhân rồi kích hoạt **khóa tài khoản**, **hủy MFA** hoặc **buộc log out mọi phiên**, chức năng khôi phục đang trở thành công cụ từ chối dịch vụ. Yêu cầu recovery chưa được xác minh không nên tạo các thay đổi nhạy cảm ngay; cần phân biệt “yêu cầu gửi mã” với “đã chứng minh quyền sở hữu và hoàn tất thay đổi”.

## 13. Logging và quan sát an toàn

Nên ghi lại **sự kiện và kết quả**, không ghi bí mật:

| Sự kiện | Dữ liệu có thể quan sát | Tránh lưu |
| --- | --- | --- |
| `recovery_requested` | Request ID, thời gian, loại flow, nhóm kết quả. | Raw email không cần thiết, reset token, request body. |
| `recovery_code_attempt` | Kết quả tổng hợp, rate limit bucket, mã lỗi nội bộ. | Recovery code dạng rõ hoặc digest đầy đủ. |
| `recovery_factor_changed` | Account ID đã bảo vệ, factor type, thời điểm, policy version. | Private key, mã OTP, token, dữ liệu giấy tờ không cần thiết. |
| `password_reset_completed` | Thời điểm, mã sự kiện, loại phiên bị thu hồi. | Mật khẩu mới, Argon2id PHC đầy đủ, pepper. |
| `recovery_abuse_detected` | Metric nhóm nguồn/số lượng, tín hiệu an toàn đã được phê duyệt. | URL đầy đủ chứa token, cookie, body hoặc secret. |

Hệ thống cần kiểm tra **gateway/WAF, middleware, framework validation, APM, error tracker, ORM và analytics**. Dù application không log recovery code, một access log ghi đầy đủ URL reset có thể làm lộ bearer token.

Nếu phát hiện token, recovery code hoặc plaintext mật khẩu xuất hiện trong log, hãy **ngăn tiếp tục rò rỉ, đánh giá nơi dữ liệu đã lan truyền và thu hồi/reset các bí mật bị ảnh hưởng** theo quy trình ứng phó. Xóa một dòng log hiện tại không đảm bảo bản sao ở hệ thống thu tập trung đã biến mất.

## 14. Sai lầm thường gặp

| Sai lầm | Rủi ro | Cách xử lý |
| --- | --- | --- |
| Coi biết email tài khoản là đủ để gỡ MFA. | Người chiếm mailbox có thể vượt toàn bộ MFA. | Chọn bằng chứng recovery tương ứng mức bảo đảm; ưu tiên factor dự phòng/backup code. |
| Dùng câu hỏi bảo mật có đáp án công khai làm yếu tố duy nhất. | Dễ bị tra cứu, đoán hoặc social engineering. | Tránh knowledge-based questions như đường duy nhất; dùng quy trình proofing phù hợp. |
| Tạo backup code từ timestamp hoặc số thứ tự. | Mã đoán được; brute force dễ dàng. | Sinh code bằng CSPRNG với entropy cao. |
| Lưu backup code dạng rõ. | Lộ DB cho phép chiếm tài khoản ngay. | Lưu verifier/digest phù hợp, không lưu plaintext. |
| Dùng SHA-256 nhanh cho **mật khẩu người dùng** vì recovery code dùng SHA-256. | Password yếu có thể bị dò ngoại tuyến rất nhanh. | Password bắt buộc dùng KDF chuyên dụng với salt và cost; token entropy cao là trường hợp khác. |
| Chỉ kiểm tra `used=false` rồi cập nhật sau reset. | Hai request đồng thời tái dùng cùng mã. | Tiêu thụ một lần **nguyên tử** trong transaction/workflow có kiểm soát. |
| Recovery token không gắn purpose hoặc user. | Token có thể bị dùng cho hành động/tài khoản khác. | Ràng buộc account, action, TTL và phiên bản; enforce ở server. |
| Gửi token trong URL rồi log query đầy đủ. | Token có thể bị lộ qua referrer, proxy, APM, history. | Giảm lộ URL, không log token, dùng referrer policy phù hợp. |
| Cho thay email mới rồi reset password ngay từ email đó. | Phiên bị chiếm có thể tiếp quản tài khoản qua kênh mới. | Reauthentication/step-up, xác minh kênh mới và các bước theo rủi ro. |
| Gửi password mới qua email sau reset. | Tạo bản sao mật khẩu rõ trong mailbox và log. | Người dùng tự đặt mật khẩu trên kết nối TLS; chỉ thông báo kết quả. |
| Gộp mọi lỗi thành `invalid code` trong log nội bộ. | Che dấu lỗi mất key, DB outage hoặc record hỏng. | Phân loại sự cố nội bộ nhưng response không tiết lộ thông tin nhạy cảm. |
| Không thu hồi phiên/token sau chiếm tài khoản. | Kẻ tấn công có thể tiếp tục truy cập bằng phiên cũ. | Đánh giá và thực thi session revocation theo mức rủi ro. |
| Khôi phục dựa duy nhất vào quyết định của một nhân viên hỗ trợ. | Dễ bị social engineering/insider abuse. | Giới hạn quyền, audit, xác minh độc lập và phê duyệt kép khi cần. |

## 15. Tình huống thực hành

**Tình huống A — Mất điện thoại nhưng vẫn nhớ mật khẩu.** Tài khoản yêu cầu TOTP, người dùng có recovery code đã lưu trong password manager.

*Phân tích:* Đúng quy trình là kiểm tra factor recovery thuộc tài khoản/purpose và chưa dùng, giới hạn thử, **tiêu thụ atomically**, rồi cho phép đăng ký lại authenticator theo chính sách. Không cần tắt MFA vĩnh viễn hay gửi mã cũ vào email.

**Tình huống B — Đối thủ chiếm hộp thư email.** Hắn sử dụng “Quên mật khẩu” rồi tiếp tục “Mất MFA” để thử thay toàn bộ yếu tố xác thực.

*Phân tích:* Email có thể đủ cho một số luồng reset mật khẩu theo chính sách nhưng **không mặc nhiên đủ** để gỡ MFA ở tài khoản có yêu cầu mạnh hơn. Cần recovery code, factor dự phòng hoặc proofing bổ sung, và thông báo bảo mật đến các kênh độc lập.

**Tình huống C — Hai request gửi cùng recovery code.** API thực hiện `SELECT consumed_at IS NULL` trước khi reset; hai request đều đọc được mã chưa dùng.

*Phân tích:* Dùng `UPDATE ... WHERE consumed_at IS NULL ... RETURNING` trong transaction; chỉ request tiêu thụ thành công mới được tiếp tục. Với thay đổi credential, cần transaction hoặc workflow bền vững để tiêu thụ code và đổi factor nhất quán.

**Tình huống D — Mã reset có 6 chữ số và không giới hạn thử.** Token có một triệu khả năng, bot gửi hàng chục nghìn yêu cầu qua nhiều IP.

*Phân tích:* Không thể coi mã ngắn như recovery code 192 bit. Cần sử dụng token entropy cao, TTL/scope/single-use hoặc, nếu giao thức OTP ngắn được cho phép, phải có giới hạn thử rất chặt và kiểm soát phân tán.

**Tình huống E — Ứng dụng log toàn bộ URL reset.** Người dùng bấm link có token trong query string; access log, analytics và referrer tải script bên thứ ba đều có thể thấy token.

*Phân tích:* Token reset là bearer secret. Không log URL đầy đủ, loại nội dung bên thứ ba khỏi trang reset, áp dụng `Referrer-Policy: no-referrer`, giảm vòng đời token và chuyển sang phiên reset hạn chế quyền khi phù hợp.

**Tình huống F — Người dùng mất mọi yếu tố và yêu cầu hỗ trợ mở khóa.** Nhân viên hỗ trợ dự định chỉ hỏi ngày sinh và thông tin thanh toán.

*Phân tích:* Những dữ liệu này có thể bị lộ hoặc lấy từ tài liệu khác, không nên coi là đủ bằng chứng để thay toàn bộ authenticator. Cần quy trình proofing đã được đánh giá cho loại tài khoản, giới hạn quyền hỗ trợ, audit và phê duyệt khi cần.

**Tình huống G — Recovery code được tạo lại nhưng key HMAC biến mất sau deploy.** Ứng dụng sinh một khóa ngẫu nhiên mới mỗi lần khởi động.

*Phân tích:* Digest cũ không còn xác minh được, dù người dùng vẫn giữ code đúng. Khóa service phải được quản lý ổn định qua secret manager/KMS, có phiên bản `key_id`, kế hoạch rotation và khả năng khôi phục. Không hard-code khóa trong repository hoặc lưu cùng database.

### Ma trận kiểm thử cần có

| Ca kiểm thử | Kết quả kỳ vọng |
| --- | --- |
| Recovery code hợp lệ chưa dùng, đúng account/purpose | Tiêu thụ đúng một lần và chỉ cấp quyền recovery đã định. |
| Dùng lại recovery code đã tiêu thụ | Từ chối, không có thay đổi credential. |
| Hai request đồng thời cùng code | Tối đa một request được dùng mã thành công. |
| Code sai định dạng, quá dài hoặc sai giá trị | Từ chối an toàn, không log mã, rate limit có hiệu lực. |
| Code đúng nhưng thuộc tài khoản khác | Không được dùng và không tiết lộ chủ sở hữu. |
| Token email hết hạn, bị thu hồi hoặc sai purpose | Không được phép reset. |
| Hỏng DB hoặc thiếu khóa HMAC | Fail closed; phân loại sự cố hạ tầng nội bộ. |
| Reset mật khẩu thành công | Mật khẩu mới được hash với salt/cost hiện hành, token không còn dùng được. |
| Reset MFA thành công | Authenticator mới thực sự được kiểm chứng, factor cũ xử lý theo policy. |
| Đổi email recovery từ một phiên rủi ro | Yêu cầu xác thực lại/step-up; không lập tức bypass MFA. |
| Gửi reset cho account không tồn tại | Không lộ sự tồn tại account và không tạo state không giới hạn. |
| Thử token canary trong môi trường test | Không xuất hiện ở log, trace, APM, analytics, referrer/hệ thống giám sát. |
| Yêu cầu recovery không được xác minh | Không tự khóa tài khoản, gỡ MFA hay thu hồi mọi phiên của nạn nhân. |

## 16. Checklist thiết kế recovery factor

- [ ] Phân biệt quên mật khẩu, mất MFA và mất toàn bộ yếu tố; **không dùng cùng một fallback yếu cho mọi tình huống**.
- [ ] Chọn phương án khôi phục phù hợp mức bảo đảm của tài khoản, ưu tiên factor dự phòng hoặc recovery code đã đăng ký khi thích hợp.
- [ ] Xác minh quyền kiểm soát kênh recovery lúc đăng ký, không chỉ lưu địa chỉ email/số điện thoại do người dùng khai.
- [ ] Bảo vệ bước thay thế factor bằng reauthentication/step-up và thông báo tới kênh đã tồn tại theo rủi ro.
- [ ] Sinh mã recovery và token reset bằng CSPRNG, đủ entropy và không dùng giá trị có thể dự đoán.
- [ ] Không lưu plaintext recovery code, reset token hoặc pepper trong database xác thực hay log.
- [ ] Dùng verifier phù hợp cho token ngẫu nhiên entropy cao, quản lý khóa/key ID nếu dùng HMAC.
- [ ] Ràng buộc token với tài khoản, mục đích, thời hạn (khi áp dụng), trạng thái dùng một lần và quyền hạn hẹp.
- [ ] Tiêu thụ mã **nguyên tử**, bảo vệ trước replay, request đồng thời và các lỗi DB giữa chừng.
- [ ] Áp dụng rate limit đa tín hiệu cho yêu cầu gửi reset, nhập code và thay recovery factor.
- [ ] Chống dò tài khoản, lộ token trong URL, query/access log, referrer, analytics và error tracker.
- [ ] Khi reset password, tạo password hash mới bằng Argon2id/scrypt/bcrypt/PBKDF2 theo policy, với salt mới; không gửi plaintext password qua email.
- [ ] Khi reset MFA, xác minh authenticator mới và áp dụng chính sách thu hồi factor cũ, không tự tắt MFA vĩnh viễn.
- [ ] Quản lý phiên/refresh token, thông báo bảo mật và audit metadata sau recovery thành công.
- [ ] Có phương án xử lý key rotation, mất recovery factor, lộ code và sự cố ở helpdesk.
- [ ] Kiểm thử replay, cạnh tranh đồng thời, account enumeration, SIM swap/social engineering và trạng thái không đủ bằng chứng.

## 17. Ghi nhớ

**Recovery factor là con đường khôi phục quyền truy cập**, không chỉ một chiếc nút “Quên mật khẩu”. Nó có thể là recovery code ngẫu nhiên dùng một lần, authenticator dự phòng, kênh liên lạc đã xác minh hoặc quy trình hỗ trợ được kiểm soát. Độ tin cậy của recovery factor quyết định liệu kẻ tấn công có thể **đi vòng qua mật khẩu mạnh và MFA** hay không.

Một thiết kế tốt cần **đăng ký factor an toàn, dùng bằng chứng đủ mạnh, giới hạn thử, ràng buộc purpose, tiêu thụ mã nguyên tử, thông báo thay đổi, thu hồi phiên phù hợp và không ghi log bí mật**. Password KDF với salt và work factor bảo vệ mật khẩu lưu trữ; recovery code/token ngẫu nhiên cần verifier và quản lý replay riêng. Kết hợp đúng cả hai mới bảo vệ được vòng đời tài khoản khi người dùng mất quyền truy cập.

### Tài liệu tham khảo

- NIST, [SP 800-63B: Digital Identity Guidelines](https://pages.nist.gov/800-63-4/sp800-63b.html) — authenticator, recovery codes, account recovery và yêu cầu bảo vệ bí mật xác thực.
- OWASP, [Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html) — token, TTL, single-use, thông báo chung và bảo vệ luồng reset.
- OWASP, [Multifactor Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html) — recovery codes, phương án phục hồi MFA và xử lý thay đổi yếu tố.
- OWASP, [Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html) — chống enumeration, rate limit, reauthentication và phiên.
- OWASP, [Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html) — password KDF Argon2id, bcrypt, scrypt, PBKDF2, salt và work factor.
- OWASP, [Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html) — không ghi bí mật và quản lý audit log.
