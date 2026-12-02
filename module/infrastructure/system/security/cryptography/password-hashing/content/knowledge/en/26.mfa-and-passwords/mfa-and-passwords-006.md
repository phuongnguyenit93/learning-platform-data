# Recovery khi mất factor

Một người dùng bật xác thực đa yếu tố (*multi-factor authentication*, MFA) bằng mật khẩu và ứng dụng tạo mã TOTP. Sau đó họ mất điện thoại, không còn mã TOTP để hoàn tất đăng nhập. Nếu máy chủ cho phép chỉ cần nhập đúng mật khẩu là **tắt MFA**, kẻ tấn công đã biết mật khẩu có thể dùng chính đường “khôi phục” để chiếm tài khoản. Nếu máy chủ khóa hoàn toàn mọi phương án dự phòng, người dùng hợp lệ có thể mất quyền truy cập vĩnh viễn. **Recovery khi mất factor** là cách cân bằng hai nguy cơ ấy bằng một quy trình khôi phục có chứng cứ, giới hạn quyền và kiểm toán được.

Bài thuộc chương **MFA và password**, module `SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING`. Module tập trung vào lưu/xác minh mật khẩu trước nguy cơ dò đoán ngoại tuyến, phân biệt password hashing với mã hóa thông thường, so sánh Argon2id, bcrypt, scrypt, PBKDF2, dùng salt, điều chỉnh work factor, nâng cấp hash và bảo vệ luồng đăng nhập. Trọng tâm của bài là **mất yếu tố xác thực, sử dụng yếu tố dự phòng hoặc recovery code, thay thế authenticator, bảo vệ password verifier và phiên đăng nhập, đồng thời ngăn đường khôi phục trở thành lỗ hổng vượt MFA**.

## 1. Hiểu đúng “factor” và “authenticator”

Ba loại yếu tố xác thực thường được mô tả như sau:

| Loại factor | Ý nghĩa | Ví dụ | Rủi ro nếu bị mất |
| --- | --- | --- | --- |
| **Knowledge — điều biết** | Thông tin người dùng biết | Mật khẩu, PIN | Có thể bị lộ, đoán, tái sử dụng hoặc phishing |
| **Possession — vật sở hữu** | Thiết bị hoặc vật mà người dùng kiểm soát | Security key, thiết bị chứa khóa passkey, ứng dụng TOTP | Thiết bị bị mất/hỏng, bản sao khóa có thể tồn tại tùy công nghệ |
| **Inherence — đặc điểm sinh học** | Đặc điểm thuộc người dùng | Vân tay, khuôn mặt dùng để mở khóa authenticator | Khó thay thế khi dữ liệu sinh trắc bị xâm phạm |

**Factor** là loại bằng chứng; **authenticator** là phương tiện cụ thể dùng chứng minh quyền kiểm soát. Một passkey thường sử dụng khóa mật mã được lưu trong authenticator và có thể yêu cầu PIN/sinh trắc tại thiết bị. Việc dùng vân tay để mở khóa thiết bị **không có nghĩa** website được nhận và lưu dấu vân tay.

Quan trọng hơn, không phải mọi cặp bí mật đều cấu thành hai yếu tố độc lập. **Mật khẩu + một câu hỏi bảo mật** thường vẫn chỉ là hai thông tin thuộc loại “điều biết”. Recovery code là một loại *lookup secret* do hệ thống cấp trước; cách nó được sử dụng và mức bảo đảm của luồng phục hồi phải được đánh giá theo chính sách, **không mặc định cứ có recovery code là đăng nhập đã đạt cùng AAL với security key**.

### Ba khái niệm dễ nhầm

| Khái niệm | Câu hỏi nó trả lời |
| --- | --- |
| **Authentication** | Người vừa đăng nhập có kiểm soát authenticator đã liên kết với tài khoản không? |
| **Authenticator recovery/replacement** | Có đủ quyền để thay yếu tố bị mất, vô hiệu hóa yếu tố cũ và gắn yếu tố mới không? |
| **Identity proofing** | Bằng chứng có hỗ trợ tuyên bố người này là ai, và danh tính đó có liên kết với tài khoản không? |

Người có giấy tờ tùy thân đúng tên hiển thị **không tự động** là chủ một tài khoản dùng bí danh; người nhận được email cũng **không nhất thiết** là chủ thể từng đăng ký yếu tố MFA. Bằng chứng dùng để phục hồi cần thực sự liên kết với **tài khoản cụ thể**, không chỉ giống một thuộc tính công khai.

## 2. Phân loại tình huống mất factor trước khi chọn luồng

Một số trạng thái nghe giống nhau nhưng mức rủi ro khác hẳn:

| Tình huống | Bằng chứng còn lại | Hướng phục hồi phù hợp |
| --- | --- | --- |
| Mất điện thoại TOTP nhưng còn **security key** đã đăng ký | Authenticator độc lập còn dùng được | Xác minh bằng key, thực hiện thay/đăng ký TOTP mới |
| Mất một security key nhưng còn passkey trên thiết bị khác | Một authenticator khác đã liên kết | Xác thực đủ mức, thu hồi key mất, đăng ký key dự phòng |
| Mất TOTP nhưng còn **recovery code** chưa dùng | Bí mật phục hồi được cấp trước | Dùng quy trình recovery có giới hạn, tiêu thụ code một lần |
| Quên mật khẩu nhưng vẫn còn MFA | Mật khẩu không còn; có một yếu tố khác | Luồng reset password có kiểm chứng quyền, không coi chỉ TOTP đủ mặc định |
| Biết mật khẩu nhưng **mất tất cả MFA** | Có first factor, không có second factor thường dùng | Recovery theo mức rủi ro, không tự tắt MFA chỉ vì password đúng |
| Không còn password, MFA, email hoặc recovery codes | Không còn bằng chứng đăng nhập thông thường | Escalation/identity proofing phù hợp nếu có liên kết; có thể không phục hồi được |
| Nghi authenticator **bị đánh cắp** chứ không chỉ thất lạc | Factor có thể thuộc quyền kiểm soát của kẻ khác | Ưu tiên thu hồi, bảo vệ session và kiểm tra hoạt động trái phép |
| Tài khoản dùng **passkey-only** | Không có password credential | Khôi phục bằng phương thức dành cho passkey, không tự tạo password để “đơn giản hóa” |

**Điểm quyết định:** factor bị hỏng khác factor bị kẻ tấn công kiểm soát. Nếu chỉ mất thiết bị mà vẫn còn một authenticator dự phòng, có thể thay factor nhanh hơn. Nếu có dấu hiệu chiếm quyền tài khoản, cần kiểm tra phiên, kênh recovery và những thay đổi gần đây trước khi cho gắn lại yếu tố mới.

## 3. Mô hình đe dọa: kẻ tấn công sẽ chọn đường recovery yếu nhất

Một tài khoản được lưu password bằng Argon2id tốt và bảo vệ bằng passkey vẫn có thể bị chiếm nếu bộ phận hỗ trợ cho phép “xóa MFA” qua một ảnh giấy tờ hoặc thông tin cá nhân dễ tìm. Recovery cần được xem là một phần **của chính bề mặt xác thực**, không phải một ngoại lệ nằm ngoài yêu cầu bảo mật.

| Cách tấn công | Đường lợi dụng | Phòng vệ |
| --- | --- | --- |
| **Mật khẩu đã lộ** | Xin tắt MFA bằng password đúng | Đòi thêm bằng chứng độc lập hoặc quy trình recovery đủ mạnh |
| **Social engineering helpdesk** | Tạo câu chuyện khẩn cấp, giả chủ tài khoản | Kịch bản kiểm tra chuẩn, phê duyệt theo rủi ro, không override tùy tiện |
| **SIM swap** | Chiếm số điện thoại để nhận SMS recovery | Không coi SMS là yếu tố phục hồi mạnh mặc định; kiểm tra thay đổi số |
| **Email takeover** | Chiếm mailbox để lấy reset link | Tách reset password và reset MFA, chú ý kênh vừa thay |
| **KBA / câu hỏi bảo mật** | Dùng ngày sinh, địa chỉ, tên trường học từ dữ liệu công khai | Không dùng KBA làm chứng cứ duy nhất để bỏ MFA |
| **Phishing recovery code** | Lừa người dùng nhập mã dự phòng | Chỉ dùng code trong luồng chính thức; rate limit và thông báo |
| **Chiếm session đang đăng nhập** | Thay email/MFA bằng cookie đánh cắp | Reauthentication/step-up cho hành động nhạy cảm |
| **Token replay / race** | Hai request đồng thời sử dụng một mã dự phòng | Tiêu thụ mã và thay factor trong giao dịch nguyên tử |
| **Insider** | Nhân viên tự reset hoặc gắn factor mới | Quyền tối thiểu, audit, kiểm soát hai người khi cần |
| **Denial of service** | Cố tình kích hoạt khóa hoặc spam recovery email | Giới hạn đa lớp, phản hồi chung, không khóa vĩnh viễn chỉ vì request nặc danh |

Một quy trình đúng phải làm rõ: **ai được yêu cầu**, **bằng chứng gì được chấp nhận**, **quyền tạm thời được cấp là gì**, **khi nào factor cũ bị thu hồi**, và **phương án xử lý nếu không chứng minh được quyền sở hữu**.

## 4. Chuẩn bị recovery ngay khi bật MFA

Thời điểm tốt nhất để chuẩn bị cho mất factor là **trước khi thiết bị bị mất**. Trong luồng bật MFA, sau khi người dùng đã chứng minh sở hữu factor mới, có thể đề nghị:

1. **Đăng ký ít nhất một authenticator dự phòng** nếu sản phẩm hỗ trợ: security key thứ hai, passkey trên thiết bị độc lập hoặc phương thức phù hợp với threat model.
2. **Cấp bộ recovery code ngẫu nhiên**, cho người dùng xem trong một lần có kiểm soát, hướng dẫn cất tại password manager hoặc vị trí bảo mật tách khỏi thiết bị duy nhất.
3. **Xác nhận người dùng hiểu cách dùng**, thời hạn/chính sách thay thế, số code còn và rằng một code chỉ sử dụng một lần.
4. **Không gửi recovery codes qua email/SMS theo mặc định** nếu điều đó tạo bản sao dễ bị đánh cắp; không ghi code vào analytics hoặc log.
5. **Kiểm thử người dùng có thể đăng nhập bằng yếu tố dự phòng**, không mặc định việc lưu một passkey có nghĩa nó được đồng bộ trên mọi thiết bị.
6. **Yêu cầu step-up khi xem/tạo lại bộ recovery codes**, vì một phiên bị đánh cắp không được tự cấp thêm bí mật phục hồi.

### Tại sao không nên giữ yếu tố dự phòng cùng nơi với yếu tố chính?

Nếu điện thoại vừa chứa ứng dụng TOTP, vừa lưu ảnh chụp tất cả recovery codes trong thư viện ảnh đồng bộ, việc mất/quyền truy cập thiết bị có thể làm mất cả hai. Nếu password manager và passkey đồng bộ thuộc cùng một tài khoản cloud, quy trình khôi phục cloud account trở thành một mắt xích trong threat model.

**Dự phòng có giá trị khi giảm điểm lỗi chung.** Không có phương án nào bảo đảm độc lập tuyệt đối; cần đánh giá khả năng bị mất cùng lúc, đồng bộ, phishing và quyền truy cập vào hệ sinh thái thiết bị.

## 5. Luồng phục hồi an toàn khi còn một yếu tố dự phòng

Với một tài khoản đã đăng ký yếu tố dự phòng đủ điều kiện:

```mermaid
flowchart TD
    A[Người dùng báo mất authenticator] --> B[Giới hạn nguồn, kiểm tra account và sự kiện rủi ro]
    B --> C{Còn factor dự phòng được liên kết?}
    C -->|Có| D[Thực hiện authentication/step-up bằng factor dự phòng]
    C -->|Không| E[Chuyển sang recovery case nâng cao]
    D --> F{Đạt policy cho thay factor?}
    F -->|Không| E
    F -->|Có| G[Cấp grant hạn chế: replace_authenticator]
    G --> H[Khởi tạo factor mới, xác minh possession của factor mới]
    H --> I[Transaction: bind mới, thu hồi factor mất, tiêu thụ grant]
    I --> J[Thu hồi phiên rủi ro, cập nhật auth epoch, audit]
    J --> K[Thông báo các kênh tin cậy và khuyến nghị factor dự phòng]
```

**Grant hạn chế** chỉ cho phép phục hồi factor đúng mục đích, trong thời gian ngắn, gắn với tài khoản/sự kiện. Nó **không phải session có đầy đủ quyền ứng dụng**. Việc frontend chuyển người dùng tới màn hình “khôi phục MFA” không đủ; backend và mọi API nhạy cảm phải thực thi scope/điều kiện tương ứng.

Với tài khoản có password + TOTP, nếu mật khẩu còn được biết và người dùng cung cấp **recovery code đã cấp trước**, đây có thể là một luồng dự phòng phù hợp theo policy; nhưng cần đánh giá liệu bằng chứng tổng thể đáp ứng yêu cầu assurance của tài khoản. Không mặc định hai chuỗi bí mật do người dùng biết là cùng mức bảo đảm với một authenticator chống phishing.

## 6. Recovery code là gì và phải có những thuộc tính nào?

**Recovery code** là một bí mật dự phòng được hệ thống phát cho người dùng trước sự cố. Nó thường được biểu diễn thành chuỗi người dùng có thể lưu và nhập lại. Điểm mạnh nằm ở **ngẫu nhiên đủ entropy, ràng buộc với tài khoản, chỉ dùng một lần và được bảo vệ khỏi rò rỉ**, không nằm ở việc mã trông phức tạp.

| Thuộc tính | Thiết kế nên có | Vì sao |
| --- | --- | --- |
| **Sinh bằng CSPRNG** | `secrets`, API random mật mã tương đương | Không đoán được từ thời gian, email hoặc ID |
| **Entropy đủ lớn** | Ví dụ minh họa **192 bit** với 24 byte ngẫu nhiên | Giảm khả năng thử đoán, kể cả khi bản ghi lưu trữ bị lộ |
| **Gắn account và purpose** | Chỉ dùng thay MFA cho một account | Không dùng nhầm mã email-verification cho MFA |
| **Dùng một lần** | Một mã chỉ được tiêu thụ qua giao dịch có kiểm tra | Ngăn replay và request song song |
| **Không lưu plaintext** | Lưu digest/HMAC có khóa tách DB khi phù hợp | Giảm hậu quả nếu DB chứa mã bị sao chép |
| **Không có đặc quyền chung** | Chỉ tạo grant phục hồi/đăng ký factor mới | Không biến một code thành token truy cập toàn hệ thống |
| **Rate limiting và chống enumeration** | Giới hạn theo nguồn, account/challenge và toàn hệ thống | Giảm brute force online và abuse |
| **Quản lý vòng đời** | Cấp lại có step-up, thu hồi bộ cũ, thông báo | Không duy trì vô hạn mã thất lạc |

Một bộ ví dụ gồm 8 code ngẫu nhiên dài, mỗi code chỉ dùng một lần. **Con số 8 và entropy 192 bit là lựa chọn minh họa**, không phải quy tắc thống nhất cho mọi hệ thống hay mức AAL. Ngưỡng production phụ thuộc chuẩn áp dụng, UX, mô hình đe dọa và khả năng lưu giữ an toàn.

### Khác password hashing ở đâu?

Mật khẩu do con người chọn thường **entropy thấp và có thể bị đoán từ từ điển**, nên verifier phải sử dụng Argon2id, scrypt, bcrypt hoặc PBKDF2-HMAC với salt và cost thích hợp. Recovery code do CSPRNG tạo ra có thể có entropy rất cao; với code loại này, lưu một **HMAC-SHA-256 có khóa máy chủ** hoặc digest phù hợp thường hiệu quả hơn việc chạy KDF memory-hard.

Điều đó **không** có nghĩa nên dùng SHA-256 một vòng để lưu mật khẩu. Ngược lại, với OTP sáu chữ số, không gian chỉ có một triệu khả năng; HMAC lưu trữ **không tự ngăn đoán online**, vì thế số lần thử, TTL và rate limiting là thiết yếu.

## 7. Python thực hành: phát và kiểm tra recovery code entropy cao

Ví dụ dưới dùng Python standard library để sinh mã ngẫu nhiên, tính HMAC và điều phối một thao tác gắn yếu tố mới có kiểm tra. Các hàm `repo` và `factor_service` là **interface minh họa**: phần cần bảo mật quan trọng nhất nằm trong transaction và cơ chế xác minh factor thật.

```python
import hashlib
import hmac
import re
import secrets
from dataclasses import dataclass


# 24 byte CSPRNG = 192 bit; token_urlsafe trả chuỗi ASCII dài 32 ký tự.
CODE_RANDOM_BYTES = 24
CODE_COUNT = 8  # Chỉ là chính sách LAB minh họa.
CODE_PATTERN = re.compile(r"[A-Za-z0-9_-]{32}\Z")


def make_code_digest(account_id: str, code: str, hmac_key: bytes) -> bytes:
    # Domain separation và account binding cho mục đích MFA recovery.
    message = (
        b"mfa-recovery-v1\x00"
        + account_id.encode("utf-8")
        + b"\x00"
        + code.encode("ascii")
    )
    return hmac.new(hmac_key, message, hashlib.sha256).digest()


@dataclass(frozen=True)
class IssuedCodes:
    # Hiển thị một lần qua kênh UI đã xác thực; KHÔNG log object này.
    plaintext_codes: tuple[str, ...]


def issue_codes(account_id: str, *, repo, hmac_key: bytes) -> IssuedCodes:
    # Caller đã phải thực hiện reauthentication/step-up phù hợp.
    codes = tuple(
        secrets.token_urlsafe(CODE_RANDOM_BYTES)
        for _ in range(CODE_COUNT)
    )
    digests = tuple(
        make_code_digest(account_id, code, hmac_key) for code in codes
    )
    # Repo transaction: thay bộ code cũ bằng bộ digest mới,
    # tăng recovery_code_set_version, audit và outbox.
    # Không ghi mã rõ hoặc gửi codes vào queue/email/log.
    repo.atomic_replace_code_digests(account_id, digests)
    return IssuedCodes(plaintext_codes=codes)


def complete_factor_recovery(
    account_id: str,
    submitted_code: str,
    pending_factor_id: str,
    *,
    repo,
    factor_service,
    limiter,
    hmac_key: bytes,
) -> bool:
    # account_id phải được lấy từ recovery case/account resolution
    # đáng tin; người dùng không tự quyết định quyền thay factor.
    if not limiter.allow_recovery_attempt(account_id):
        return False
    if not isinstance(submitted_code, str):
        return False
    if CODE_PATTERN.fullmatch(submitted_code) is None:
        return False

    # Factor mới cần được đăng ký dưới dạng pending và chứng minh
    # possession bằng challenge của chính loại authenticator đó.
    if not factor_service.pending_factor_proof_is_valid(
        account_id, pending_factor_id
    ):
        return False

    digest = make_code_digest(account_id, submitted_code, hmac_key)
    # Cực kỳ quan trọng: giao dịch phía server phải kiểm tra lại:
    # - digest thuộc account, chưa dùng, còn hiệu lực theo policy;
    # - pending factor có proof hợp lệ, chưa dùng/hết hạn, đúng account;
    # - sự kiện recovery, auth epoch và giới hạn thay factor còn đúng;
    # - tiêu thụ code và kích hoạt factor mới CÙNG transaction;
    # - thu hồi factor mất, tăng auth epoch, ghi audit/outbox.
    # Không cho phép code được dùng hai lần nếu concurrent requests.
    return repo.atomic_consume_code_and_activate_pending_factor(
        account_id=account_id,
        code_digest=digest,
        pending_factor_id=pending_factor_id,
    )
```

**Các điều phải kiểm tra khi chuyển mã thành production:**

- `hmac_key` phải lấy từ secret manager, quản lý rotation/key version; **không lưu cùng DB** chứa các digest. Một bản dump DB không được đi kèm mọi secret cần để giả lập verifier.
- `issue_codes()` chỉ được gọi sau khi đã có chứng cứ/step-up đủ quyền **để tái cấp recovery codes**; interface không tự thực thi kiểm tra này.
- `secrets.token_urlsafe(24)` tạo chuỗi 32 ký tự theo Base64URL không padding từ 24 byte ngẫu nhiên. Nếu thay số byte, phải cập nhật kiểm tra định dạng để không vô tình từ chối code vừa phát.
- `make_code_digest` gồm **domain separation** và account ID để tránh nhầm recovery code với loại token khác. Trong hệ thống thật, account ID phải có biểu diễn chuẩn và không thể tạo xung đột phân tách.
- `pending_factor_proof_is_valid` chỉ là kiểm tra trước để giảm công việc; **repo bắt buộc xác minh lại bằng chứng pending còn hiệu lực ngay lúc commit**. Không chấp nhận một giá trị `pending_factor_id` bất kỳ do client tự khai là factor đã được chứng minh.
- `atomic_consume_code_and_activate_pending_factor` là interface chưa được định nghĩa; một hàm chỉ đánh dấu code đã dùng rồi cập nhật factor ở hai transaction riêng **không đạt yêu cầu**.
- Không trả thông tin “code này đúng nhưng thuộc account khác”; phản hồi lỗi với bên ngoài cần đủ chung, dùng internal reason codes để vận hành.
- Nếu mã đã bị phishing/đánh cắp, entropy cao không giúp ngăn người có **mã thật** sử dụng; cần bảo vệ luồng, cảnh báo và xác thực bổ sung theo risk.

## 8. SQL: chống replay bằng giao dịch nguyên tử

Một code không được coi là “single-use” nếu server chỉ kiểm tra `used=false` rồi cập nhật sau khi gắn factor. Hai request song song có thể cùng nhìn thấy trạng thái chưa dùng và đều hoàn tất.

### Mô hình bảng lưu digest

```sql
-- Ví dụ cú pháp PostgreSQL; giản lược những bảng khác.
CREATE TABLE mfa_recovery_codes (
    account_id BIGINT NOT NULL,
    code_digest BYTEA NOT NULL,
    issued_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    used_at TIMESTAMPTZ NULL,
    set_version BIGINT NOT NULL,
    PRIMARY KEY (account_id, code_digest)
);

-- Bảng pending authenticators và accounts nằm ở schema khác.
-- Không bao giờ có cột plaintext_recovery_code.
```

Đây là **ví dụ dữ liệu**, không phải schema đủ để tự xây WebAuthn/TOTP/MFA. Cần giới hạn số code, vòng đời phiên bản bộ mã, quyền đọc/ghi, cleanup và unique constraints phù hợp.

### Transaction mô tả thao tác phục hồi

```sql
-- MÃ GIẢ SQL trong transaction, không chạy nguyên văn mà bỏ comment.
BEGIN;

-- Chọn và khóa account, kiểm tra trạng thái/epoch.
SELECT auth_epoch
FROM accounts
WHERE id = :verified_account_id
FOR UPDATE;

-- Khóa bản ghi code; chỉ chấp nhận chưa được tiêu thụ.
SELECT used_at, set_version
FROM mfa_recovery_codes
WHERE account_id = :verified_account_id
  AND code_digest = :server_calculated_digest
FOR UPDATE;

-- Trong cùng transaction, kiểm tra:
-- + code chưa dùng, bộ mã đúng phiên bản;
-- + pending authenticator đã chứng minh possession, đúng account;
-- + recovery case/grant còn hạn và chưa tiêu thụ;
-- + giới hạn/sự kiện rủi ro/epoch còn hợp lệ.
-- Nếu bất kỳ kiểm tra nào không đạt: ROLLBACK.

UPDATE mfa_recovery_codes
SET used_at = CURRENT_TIMESTAMP
WHERE account_id = :verified_account_id
  AND code_digest = :server_calculated_digest
  AND used_at IS NULL;

-- Kích hoạt pending authenticator, thu hồi authenticator bị mất,
-- cập nhật accounts.auth_epoch và audit/outbox tại đây.
-- Phải kiểm tra số dòng mỗi UPDATE trước khi COMMIT.

COMMIT;
```

**Bất biến quan trọng:** code bị tiêu thụ, yếu tố mới được kích hoạt và trạng thái bảo mật liên quan **phải cùng thành công hoặc cùng rollback**. Khi DB commit nhưng response bị mất, retry phải thất bại vì code đã dùng; không được tự cấp thêm yếu tố hoặc tự hoàn tác bằng cách ghi đè credential.

Nếu cách thiết kế chọn **tiêu thụ code trước** để cấp một pending grant, cần có một transaction riêng khi dùng code, rồi grant có TTL ngắn, scope hạn chế và một lần sử dụng. Khi factor mới chưa đăng ký thành công và grant hết hạn, phải có cách xử lý an toàn; **không tự trả lại code đã tiêu thụ** như thể chưa từng được trình bày.

## 9. Thay factor không phải chỉ đổi một field trong DB

Hành động `replace_authenticator` cần kiểm soát nhiều yếu tố:

1. Xác minh **chứng cứ phục hồi** đúng account và đúng mục đích.
2. **Khởi tạo authenticator mới** theo giao thức riêng: TOTP seed mới hoặc WebAuthn credential mới; không coi một chuỗi client gửi lên là đã đăng ký.
3. **Kiểm tra possession của factor mới** trước khi kích hoạt: mã TOTP hợp lệ trên secret vừa cấp, hoặc kết quả registration challenge WebAuthn hợp lệ với RP/origin/challenge/user verification theo policy.
4. **Tiêu thụ bằng chứng recovery** và kích hoạt factor mới trong transaction/luồng có kiểm soát tương tranh.
5. **Vô hiệu hóa factor cũ bị mất hoặc bị nghi lộ** theo policy. Không xóa các yếu tố dự phòng khác khi chưa có căn cứ.
6. **Cập nhật session version/auth epoch**, xử lý các phiên không còn đáng tin và tạo audit/outbox.
7. **Thông báo kênh tin cậy**; cung cấp cơ chế báo cáo thay đổi không mong muốn và khuyến khích tạo factor/recovery code dự phòng mới.

```mermaid
flowchart LR
    A[Recovery code hoặc factor dự phòng đạt policy] --> B[Grant hạn chế]
    B --> C[Đăng ký factor mới ở trạng thái pending]
    C --> D[Challenge xác minh possession]
    D --> E{Chứng minh hợp lệ?}
    E -->|Không| F[Không kích hoạt]
    E -->|Có| G[Atomic commit code + factor + epoch]
    G --> H[Thu hồi factor mất và phiên rủi ro]
    H --> I[Audit, thông báo, tạo dự phòng mới]
```

Một phần backend có thể cần giữ **old authenticator** còn hiệu lực cho tới khi new authenticator đã chứng minh được quyền sở hữu và commit thành công, tránh làm người dùng mất cả hai khi thao tác dang dở. Nhưng nếu old authenticator đã xác nhận bị đánh cắp, policy có thể thu hồi ngay và chuyển tài khoản sang trạng thái hạn chế. Không có một thứ tự vô điều kiện phù hợp cho mọi threat model.

## 10. Mất ứng dụng TOTP: các lỗi thường gặp

TOTP (*Time-Based One-Time Password*) sử dụng **secret chung** giữa authenticator và server cùng thời gian để tạo mã ngắn. Khi người dùng mất điện thoại:

- **Không thể “tìm lại” mã TOTP từ password hash.** Password verifier và TOTP secret là hai loại credential khác nhau.
- Nếu người dùng còn TOTP trên một thiết bị thứ hai, một authenticator khác hoặc recovery code, hãy xác minh phương thức đó theo policy.
- Khi đăng ký lại TOTP, phải tạo **secret ngẫu nhiên mới**, chuyển đến thiết bị qua kênh bảo vệ, yêu cầu một mã TOTP đúng trước khi đánh dấu factor là active.
- Bảo vệ TOTP seed khi lưu: secret TOTP **phải có khả năng được sử dụng bởi cơ chế TOTP server**, nên lưu trữ/mã hóa và quyền truy cập khác với password verifier một chiều. Không dump seed vào log, backup không được kiểm soát hoặc QR code analytics.
- Không thay secret cũ trong DB chỉ vì người dùng gửi request “lost device”; phải xác minh quyền phục hồi trước.
- Mã TOTP thường có không gian nhỏ và phụ thuộc thời gian, cần giới hạn số lần thử, chống replay trong cửa sổ thời gian và đồng bộ clock phù hợp.

### QR code TOTP có phải recovery code không?

**Không.** QR code lúc setup thường chứa provisioning URI có **TOTP seed**. Ai giữ bản sao QR code có thể tạo mã TOTP tương lai, nên đó là bí mật nguy hiểm nếu bị chụp ảnh/chia sẻ. Recovery code là một bí mật dự phòng khác, thường **dùng một lần**, có cách sinh/lưu/thu hồi riêng. Không khuyến khích người dùng lưu ảnh QR vào thư viện ảnh làm “backup” nếu điều đó làm lộ seed.

## 11. Mất passkey hoặc security key: chú ý vòng đời khóa

**Passkey/WebAuthn** thường dùng mật mã khóa công khai: server lưu **public key/credential metadata**; private key nằm trong authenticator hoặc được đồng bộ an toàn theo khả năng của hệ sinh thái. Không thể từ public key của server “tạo lại private key đã mất”.

Các trường hợp khác nhau:

| Tình huống | Hướng xử lý |
| --- | --- |
| Mất một security key nhưng còn key khác | Xác minh bằng key còn lại, loại bỏ key đã mất và đăng ký key mới |
| Mất điện thoại nhưng passkey được đồng bộ qua nhà cung cấp | Kiểm tra chính sách nhà cung cấp và khả năng khôi phục trên thiết bị mới; **không mặc định** đã có bản sao |
| Mất authenticator thiết bị duy nhất, không có bản sao/dự phòng | Cần quy trình recovery ngoài chính authenticator đó |
| Nhà cung cấp đồng bộ bị chiếm tài khoản | Đánh giá rủi ro trust boundary của tài khoản cloud và factor mới |
| Account passkey-only | Không ép tạo password hoặc dùng “quên mật khẩu” như một cơ chế mặc định |

Khi đăng ký passkey mới, backend phải thực hiện **WebAuthn registration ceremony** hợp lệ: challenge từ server, xác thực origin/RP ID, loại credential/thuộc tính, user verification theo chính sách, chứng cứ/metadata cần thiết. Recovery grant chỉ **cho phép bắt đầu ceremony**, không thay thế việc kiểm tra mật mã khi đăng ký.

### Đồng bộ passkey không tự động là “backup độc lập”

Một passkey có thể được đồng bộ sang nhiều thiết bị tùy khả năng của nhà cung cấp. Điều đó cải thiện khả năng phục hồi khi mất một thiết bị, nhưng có thể làm **tài khoản đồng bộ và cơ chế khôi phục của nhà cung cấp** trở thành phụ thuộc chung. Với tài khoản rủi ro cao, cân nhắc thêm authenticator do hệ sinh thái khác quản lý hoặc security key vật lý phù hợp với chính sách.

## 12. SMS, email và push notification trong recovery

Email và SMS có thể là thành phần của một luồng khôi phục, nhưng cần hiểu chính xác chúng chứng minh điều gì:

| Kênh | Điều có thể kiểm tra | Rủi ro |
| --- | --- | --- |
| **Email link** | Quyền kiểm soát mailbox tại thời điểm nhận | Mailbox bị chiếm, forward tự động, email đổi gần đây, phishing |
| **SMS OTP** | Khả năng nhận tin nhắn tại số điện thoại | SIM swap, chuyển số, malware, SS7/các rủi ro viễn thông |
| **Push trên thiết bị tin cậy** | Quyền phản hồi ở ứng dụng/thiết bị đã liên kết | Push fatigue, session/device bị chiếm, không phân biệt người nhấn |
| **Recovery code độc lập** | Người yêu cầu có bí mật dự phòng đã cấp trước | Bị lộ qua ảnh, note đồng bộ, phishing hoặc chia sẻ |

Không có quy tắc “email luôn đủ” hoặc “SMS tuyệt đối không thể dùng” cho mọi loại tài khoản; các phương thức phải được đánh giá theo **assurance level, threat model và dữ liệu đã liên kết trước**. Với tài khoản đặc quyền/nhạy cảm, chỉ một SMS vừa bị SIM swap là chứng cứ rất yếu để xóa mọi MFA.

**Không gửi OTP hoặc recovery code vào log/tracing.** Không để endpoint request reset email làm lộ account có tồn tại thông qua thông báo, HTTP response hoặc timing hiển nhiên. Rate limit cả bước **phát** mã và bước **kiểm tra** mã; kiểm soát spam người dùng.

## 13. Mất tất cả factor: identity proofing và hỗ trợ thủ công

Khi người dùng mất password, MFA, email, recovery codes và các thiết bị dự phòng, có thể **không còn bằng chứng thông thường để chứng minh quyền kiểm soát tài khoản**. Một số dịch vụ có thể thực hiện identity proofing bổ sung nếu đã có mối liên kết danh tính đáng tin từ thời điểm đăng ký; những dịch vụ khác, nhất là tài khoản bí danh, có thể **không thể phục hồi một cách an toàn**.

Một quy trình escalation có thể:

1. Mở **recovery case có ID** và phân loại thao tác: thay MFA, reset password, đổi email, hay toàn bộ.
2. Xác định tài khoản bằng nguồn server, kiểm tra trạng thái, thay đổi email/phone/factor gần đây và dấu hiệu takeover.
3. Kiểm tra những yếu tố dự phòng hoặc bằng chứng đã được liên kết **từ trước khi sự cố xảy ra**.
4. Nếu có căn cứ, sử dụng proofing theo policy để xác minh **người đang trình bày bằng chứng** và mối liên kết bằng chứng–account. Không tin một bức ảnh ID hoặc tên hiển thị là đủ.
5. Với account có quyền cao, áp dụng kiểm tra/phê duyệt độc lập, giới hạn quyền support và lưu audit.
6. Cấp **grant khôi phục scope hẹp, TTL ngắn và dùng một lần** nếu đủ điều kiện; dùng grant để đăng ký factor mới, không tự cấp full session.
7. Thu hồi factor/session bị nghi chiếm, thông báo qua kênh đáng tin và giám sát sau thay đổi.
8. Nếu **không đủ bằng chứng**, từ chối khôi phục và giải thích con đường hỗ trợ có thể dùng; **không hạ tiêu chuẩn chỉ để đóng ticket**.

```mermaid
flowchart TD
    A[Người dùng mất toàn bộ factor] --> B[Mở recovery case + phân tích rủi ro]
    B --> C[Tra các mối liên kết danh tính/factor đã có từ trước]
    C --> D{Có phương án proofing đủ tin cậy?}
    D -->|Không| E[Không phục hồi tùy tiện, hướng dẫn chính sách]
    D -->|Có| F[Kiểm tra evidence và quyền sở hữu account]
    F --> G{Đạt assurance yêu cầu?}
    G -->|Không| E
    G -->|Có| H[Grant thay authenticator giới hạn]
    H --> I[Đăng ký và xác minh factor mới]
    I --> J[Atomic commit, audit, revoke, notification]
```

Không nên dùng **câu hỏi bảo mật/KBA** (ngày sinh, trường học, tên thú cưng) làm chứng cứ duy nhất. Những câu trả lời có thể được biết từ dữ liệu công khai/rò rỉ. Helpdesk cũng không nên có một nút “reset MFA” có thể bấm dựa trên lời kể: quyền hỗ trợ cần giới hạn, có người kiểm tra/phê duyệt khi phù hợp và audit.

### Quyền riêng tư trong proofing

Nếu cần thu thập giấy tờ, ảnh/video hoặc dữ liệu nhạy cảm, phải xác định mục đích, nguồn căn cứ, thời hạn lưu, kiểm tra nhà cung cấp, phân quyền và khả năng xử lý sai sót. Không đưa ảnh ID vào bảng password verifier hoặc hệ thống log chung. Việc lưu một ảnh “để tiện lần sau” tạo rủi ro lộ dữ liệu lâu dài và có thể không giúp tăng bảo đảm khi không có liên kết với account.

## 14. Recovery tương tác thế nào với password hashing?

Mất MFA **không làm password verifier tự trở nên sai**. Mật khẩu và factor thứ hai có vòng đời khác nhau:

| Sự kiện | Password verifier | MFA/recovery state |
| --- | --- | --- |
| Mất điện thoại TOTP, password không bị lộ | Thường giữ nguyên verifier | Thu hồi/thay TOTP, tạo yếu tố dự phòng mới |
| Bị lộ password nhưng factor thứ hai còn an toàn | **Buộc đổi password mới** theo policy sự cố | Không tự tháo factor độc lập; kiểm tra session |
| Mất cả password và MFA | Đặt password mới qua recovery đủ quyền | Đồng thời tái gắn factor theo policy, không lẫn grant |
| Đăng nhập thành công cần nâng work factor | Có thể **rehash cùng password** sau verify đúng | Không tính là thay MFA hoặc thao tác recovery |
| Chuyển bcrypt/PBKDF2 legacy sang Argon2id | Verify hash cũ, tạo verifier mới khi có password hợp lệ hoặc reset | Không coi thay algorithm là bằng chứng khôi phục factor |

Nếu chính sách yêu cầu reset password trong recovery, hãy **hash trước khi lưu** bằng một password hasher uy tín như Argon2id hoặc scrypt; bcrypt/PBKDF2 có thể dùng khi cần tương thích/tuân thủ, với salt và cost phù hợp. Không dùng một vòng SHA-256 hay mã hóa hai chiều làm password verifier.

Người dùng không cần tiết lộ mật khẩu cũ để chứng minh việc mất TOTP. Nếu người phục hồi đã mất password, server **không thể giải mã hash** để trả lại mật khẩu cũ; phải đặt password mới qua grant phù hợp. Nhớ rằng **rate limiting online** và **password hashing chống offline guessing** giải quyết hai rủi ro khác nhau.

## 15. Session, token và trạng thái sau khi thay factor

Nếu vừa gắn factor mới mà các session bị chiếm vẫn còn hiệu lực, đối tượng có session cũ có thể tiếp tục truy cập hoặc gắn lại yếu tố trái phép. Vì vậy recovery phải xem xét:

- **Mức quyền của phiên recovery:** chỉ gọi endpoint phục hồi, không được truy cập tài sản hoặc thay đổi thông tin nhạy cảm khác.
- **Thu hồi session/token:** bao gồm refresh token, remember-me cookie, device trust và phiên cũ liên quan tới yếu tố bị mất.
- **Auth/session epoch:** tăng phiên bản khi thay authenticator, buộc backend từ chối token phiên bản cũ nếu có kiểm tra trạng thái.
- **JWT stateless:** nếu API không kiểm tra revocation/epoch và token chưa hết hạn, việc đổi MFA **không tự động** khiến token cũ mất hiệu lực ngay.
- **Thông báo:** báo qua các kênh đã liên kết tin cậy về yếu tố mới/bị loại bỏ và cung cấp cách báo cáo phục hồi không mong muốn.
- **Audit/outbox:** lưu bền vững sự kiện thay factor và nhiệm vụ thu hồi/notification để có thể retry khi dependency lỗi.

```text
Transaction commit:
    1. Consume recovery proof/grant
    2. Activate new authenticator, revoke lost authenticator
    3. Increment auth_epoch / factor_set_version
    4. Append audit / outbox event

After commit:
    5. Revoke relevant sessions/tokens (idempotent retry)
    6. Notify trusted channels
    7. Monitor recovery and login anomalies
```

Thứ tự này là mô hình tổng quát: nếu cần thu hồi phiên **ngay lập tức**, cơ chế kiểm tra `auth_epoch` phải thực sự có hiệu lực khi giao dịch commit, không chỉ trông chờ worker chạy sau. Không tuyên bố “đã đăng xuất mọi thiết bị” khi vẫn còn token mà hệ thống chấp nhận.

## 16. Chống enumeration, spam và từ chối dịch vụ

Một endpoint recovery có thể vô tình tiết lộ rằng một tài khoản tồn tại và đang dùng loại MFA nào:

```text
Email không tồn tại  -> "Không có tài khoản".
Email có TOTP        -> "Chúng tôi đã gửi link thay TOTP".
Email có passkey     -> "Bạn cần reset passkey".
```

Những phản hồi đó cung cấp thông tin cho tấn công nhắm mục tiêu. **Bước yêu cầu khôi phục trước xác thực** nên trả thông điệp đủ chung; chi tiết về factor chỉ hiển thị cho chủ thể đã đủ quyền xem.

Các lớp phòng vệ:

| Lớp | Mục tiêu |
| --- | --- |
| Rate limit theo IP/prefix đáng tin | Giảm request hàng loạt và spam challenge |
| Rate limit theo attempted identifier | Chặn nhắm một account từ nhiều IP, áp dụng cả account không tồn tại |
| Giới hạn theo recovery case/challenge | Không cho brute force OTP/recovery code hoặc sinh vô hạn mã |
| Giới hạn toàn dịch vụ và theo tenant | Bảo vệ email/SMS provider, DB, KDF và helpdesk |
| Semaphore/worker pool cho KDF | Tránh mất CPU/RAM khi recovery reset password |
| CSRF protection và anti-replay | Ngăn yêu cầu thay factor bị kích hoạt từ phiên khác/đường không mong muốn |
| Bot/risk detection | Phát hiện request phân tán, nhưng tránh targeted lockout cứng |

Với mã recovery ngẫu nhiên dài, xác suất đoán đúng rất nhỏ nếu sinh và giữ bí mật đúng; vẫn cần rate limit để giảm spam/abuse, ngăn lộ thông tin và bảo vệ cơ sở dữ liệu. **Không dùng CAPTCHA đơn lẻ** làm cơ chế bảo vệ duy nhất; nó không thay authentication, recovery proof hay kiểm soát tài nguyên.

**Không để bất kỳ ai chỉ biết email nạn nhân có thể tự khóa tài khoản vô hạn bằng cách nhấn “mất MFA”**. Việc đặt cờ trạng thái nghiêm trọng hoặc vô hiệu hóa factor nên dựa trên tín hiệu được phê duyệt, không chỉ từ request nặc danh.

## 17. Những lỗi triển khai phổ biến

| Sai lầm | Hệ quả | Cách sửa |
| --- | --- | --- |
| Có password đúng thì bỏ MFA đã mất | Người biết password bị lộ có thể chiếm account | Yếu tố dự phòng/recovery độc lập hoặc proofing đủ mạnh |
| Cho helpdesk tự tắt MFA từ tên/ngày sinh | Social engineering/KBA bypass | Quy trình có bằng chứng liên kết, phân quyền, audit |
| Gửi recovery code toàn bộ qua email không bảo vệ | Mailbox bị chiếm có thể lấy mã | Cấp trước khi mất factor, hiển thị an toàn, lưu riêng |
| Lưu recovery code rõ trong DB/log | Bản sao DB/log thành credential trực tiếp | Lưu digest/HMAC, không log plaintext |
| Dùng mã sáu số không rate limit | Dễ thử đoán online | TTL, giới hạn số lần thử, chống replay |
| Code được đánh dấu used sau khi thay factor | Hai request có thể dùng cùng code | Atomic consume + activate/revoke factor |
| Không kiểm tra possession của factor mới | Attacker tự gắn authenticator tùy ý | Verify TOTP mới hoặc WebAuthn registration ceremony |
| Trả lại code đã dùng khi client retry | Có thể replay và bypass chính sách | Code one-time, retry theo trạng thái giao dịch |
| Dùng password hash để khôi phục TOTP seed | Sai chức năng mật mã | TOTP secret và password verifier được quản lý độc lập |
| Lưu ảnh QR TOTP như backup công khai | Lộ TOTP seed, đối tượng có thể sinh OTP | Quản lý seed như bí mật, dùng recovery code độc lập |
| Xem passkey sync chắc chắn có trên thiết bị mới | Người dùng vẫn có thể mất toàn bộ authenticator | Kiểm tra nhà cung cấp, thiết bị và dự phòng từ trước |
| Mọi ảnh giấy tờ đều đủ quyền tài khoản | Không xác định liên kết danh tính–account | Identity proofing có binding theo policy |
| Phục hồi xong giữ nguyên session/token rủi ro | Attacker vẫn truy cập sau thay MFA | Auth epoch, revoke và giám sát hiệu lực |
| Ghi cả token/recovery code vào outbox | Bí mật bị sao chép ở queue/log | Chỉ ghi event ID và metadata tối thiểu |
| Bắt người dùng đổi password mỗi khi mất TOTP | Tạo phiền toái không có căn cứ nếu password không lộ | Chỉ reset password khi risk/policy yêu cầu |
| Không có phương án khi mất mọi factor | Khóa người dùng hợp lệ hoặc support bỏ qua kiểm tra | Thiết kế recovery từ khi enrollment, quy trình escalation |

## 18. Tình huống áp dụng

### Tình huống A — Mất điện thoại, còn security key dự phòng

Người dùng nhập đúng mật khẩu, không có TOTP, nhưng còn security key đã đăng ký trước.

**Xử lý:** xác thực bằng key theo policy, cấp grant chỉ cho thay TOTP, tạo seed TOTP mới, kiểm tra mã trên thiết bị mới rồi thu hồi TOTP cũ. Không tự reset password nếu không có dấu hiệu lộ.

### Tình huống B — Kẻ tấn công có mật khẩu cũ

Mật khẩu xuất hiện trong một vụ rò rỉ; kẻ tấn công bấm “Tôi mất MFA” và nhập password đúng.

**Xử lý:** mật khẩu đã lộ không còn là bằng chứng độc lập đủ mạnh để tắt MFA. Yêu cầu recovery code/yếu tố khác đã liên kết hoặc recovery được phê duyệt; đồng thời buộc đổi password mới và đánh giá phiên bị xâm nhập.

### Tình huống C — Recovery code bị nhập hai lần song song

Hai request có cùng recovery code hợp lệ, mỗi request muốn gắn một authenticator khác nhau.

**Xử lý:** transaction khóa code và account; chỉ một giao dịch được tiêu thụ code/kích hoạt factor. Request còn lại phải fail closed, không last-writer-wins.

### Tình huống D — Mã TOTP mới chưa được kiểm tra

Ứng dụng đã gửi provisioning QR code cho điện thoại mới nhưng ngay lập tức xóa TOTP cũ và đánh dấu factor mới active.

**Xử lý:** để factor mới ở trạng thái pending, yêu cầu người dùng chứng minh đã đăng ký secret mới bằng mã TOTP phù hợp rồi mới commit thay thế.

### Tình huống E — Người dùng chỉ có passkey đồng bộ

Người dùng mất một điện thoại và hỏi liệu passkey có trên laptop không.

**Xử lý:** kiểm tra khả năng đồng bộ/thực tế đăng nhập bằng thiết bị còn lại; không khẳng định mọi passkey đều đồng bộ. Nếu đăng nhập được, có thể thêm một authenticator dự phòng và loại bỏ thiết bị mất.

### Tình huống F — Account bí danh mất mọi yếu tố

Chủ tài khoản diễn đàn không còn mật khẩu, email, TOTP hoặc recovery code, nhưng sẵn sàng gửi căn cước.

**Xử lý:** giấy tờ không tự chứng minh quyền account vì chưa có liên kết danh tính từ trước. Có thể không phục hồi được một cách an toàn; không tự nới quy trình do người dùng gặp khó khăn.

### Tình huống G — SMS vừa bị SIM swap

Số điện thoại dùng nhận OTP vừa được chuyển sang SIM khác, sau đó có request thay passkey và MFA.

**Xử lý:** SMS có rủi ro cao, nên yêu cầu nguồn bằng chứng độc lập, xem lịch sử kênh, cảnh báo và áp dụng quy trình khôi phục nâng cao.

### Tình huống H — Helpdesk bị gây áp lực xử lý khẩn

Người gọi nói đang họp quan trọng và muốn nhân viên bỏ qua tất cả kiểm tra để tắt MFA.

**Xử lý:** không cấp quyền chỉ dựa vào câu chuyện khẩn cấp. Tạo recovery case, đối chiếu chứng cứ theo policy, yêu cầu phê duyệt khi cần và ghi audit.

### Tình huống I — Session cũ vẫn hoạt động sau thay factor

Recovery code đã được tiêu thụ và security key mới đã đăng ký, nhưng refresh token trên thiết bị thất lạc vẫn dùng được.

**Xử lý:** xử lý phiên/token theo auth epoch và chính sách thu hồi, kiểm tra thực tế rằng API từ chối token cũ; theo dõi revocation lag.

### Tình huống J — Người dùng gửi ảnh tất cả recovery codes cho support

Người dùng chụp bộ mã dự phòng để nhờ hỗ trợ kiểm tra xem mã nào còn sử dụng được.

**Xử lý:** không yêu cầu gửi code rõ qua email/chat. Nếu có nguy cơ đã lộ, phải thu hồi/cấp lại bộ mã qua step-up hoặc recovery đủ quyền; support chỉ xem trạng thái số mã còn, không đọc plaintext.

### Tình huống K — Thay TOTP nhưng password verifier là bcrypt legacy

Hệ thống đổi TOTP cho người dùng đã được phục hồi, trong khi password verifier cũ còn dùng bcrypt.

**Xử lý:** phục hồi MFA không đòi sửa password hash. Khi người dùng đăng nhập đúng hoặc thay password, có thể migrate verifier sang Argon2id theo policy bằng rehash đúng cách; không thay prefix bcrypt thành Argon2id.

## 19. Bảng kiểm kiến trúc và kiểm thử

| Câu hỏi | Dấu hiệu đạt |
| --- | --- |
| Có phân biệt mất một factor, mất mọi factor và nghi bị chiếm không? | Quy trình/level bảo đảm không trộn lẫn |
| Có authenticator dự phòng hoặc recovery codes cấp lúc enrollment không? | Người dùng được hướng dẫn lưu an toàn, thử phục hồi trước sự cố |
| Recovery code đủ entropy, sinh CSPRNG không? | Không dùng email, timestamp hay PRNG thường |
| Có lưu HMAC/digest thay vì plaintext không? | HMAC key tách DB, không log mã rõ |
| Code có account/purpose binding và single-use không? | Không dùng một code nhiều account/chức năng |
| Có giới hạn request trước KDF và OTP check không? | Rate limit nguồn, identifier, challenge và toàn dịch vụ |
| Có kiểm tra proof/step-up độc lập với password có thể đã lộ không? | Không cho password một mình tắt MFA |
| Có xác minh factor mới trước khi kích hoạt không? | TOTP challenge hoặc WebAuthn registration hợp lệ |
| Có transaction/CAS tránh race hai yêu cầu không? | Một recovery code chỉ được commit một lần |
| Có trạng thái pending và TTL/grant hạn chế không? | Không cấp full session trước recovery hoàn tất |
| Có thu hồi yếu tố mất và phiên/token rủi ro không? | Auth epoch/session version hoặc cơ chế revoke thực sự |
| Có xử lý tài khoản passkey-only không? | Không buộc tạo password giả |
| Có khôi phục cấp cao khi mất mọi yếu tố không? | Proofing/binding được kiểm tra; có thể từ chối khi thiếu chứng cứ |
| Có phân quyền helpdesk và audit không? | Không admin override không kiểm toán |
| Có bảo vệ ảnh ID/TOTP seed/QR/recovery code không? | Quyền tối thiểu, TTL/retention theo chính sách |
| Có chống enumeration khi yêu cầu reset trước xác thực không? | Response đủ chung, không lộ MFA type |
| Có tách đổi password và thay factor không? | Password verifier không bị sửa chỉ do mất TOTP |
| Có kiểm thử tính nhất quán đa node/DB/session store không? | Không accept session cũ hoặc replay code |

### Bộ kiểm thử gợi ý

```text
01. Mất TOTP, còn security key hợp lệ            -> cho phép grant thay factor theo policy
02. Password đúng, không có factor/recovery      -> không được tự tắt MFA
03. Recovery code đúng, chưa dùng                -> có thể tiếp tục quy trình hạn chế
04. Recovery code sai                            -> từ chối chung; tăng limiter
05. Recovery code đã dùng                        -> từ chối; không replay
06. Hai request dùng cùng code đồng thời         -> chỉ một transaction commit
07. Code thuộc account/purpose khác             -> từ chối
08. Code có ký tự rác/quá dài                     -> từ chối trước DB/KDF tốn tài nguyên
09. Cấp lại recovery codes                      -> revoke bộ cũ, hiển thị một lần
10. TOTP mới chưa chứng minh possession          -> không kích hoạt factor
11. Pending WebAuthn thiếu challenge/origin      -> không đăng ký
12. Mất factor nhưng password còn an toàn        -> không tự ép đổi password
13. Password bị lộ và MFA cũng mất               -> recovery/đổi mật khẩu đủ bằng chứng
14. Mất tất cả factor, account không có binding  -> không tự tin ảnh ID là đủ
15. Helpdesk không có phê duyệt                  -> không được tắt MFA
16. SMS/địa chỉ email vừa thay                  -> kiểm tra tín hiệu risk, step-up
17. Recovery session truy cập API thường        -> từ chối do scope hạn chế
18. Token phiên cũ sau thay authenticator        -> kiểm tra revoke/epoch
19. Redis/secret manager lỗi                     -> không fail-open
20. Log, telemetry và outbox                     -> không chứa secret/code/seed
21. Account passkey-only                         -> không tạo password do recovery
22. Nhiều request recovery gây KDF spike         -> concurrency và rate limit có tác dụng
23. DB commit thất bại                           -> code/factor cùng rollback
24. DB commit thành công, response bị mất        -> retry không dùng lại code
```

## 20. Ghi nhớ

- **Recovery khi mất factor là một phần của hệ thống MFA**, không phải ngoại lệ có thể bỏ qua xác thực. Mật khẩu đúng chưa chắc đủ quyền tắt MFA, nhất là khi mật khẩu có thể đã lộ.
- **Phân biệt mất một authenticator với mất toàn bộ bằng chứng**, và mất thiết bị với thiết bị bị đánh cắp. Chọn cách phục hồi theo rủi ro, authenticator dự phòng, recovery code hoặc proofing có liên kết account.
- **Chuẩn bị yếu tố dự phòng và recovery codes ngay lúc enrollment.** Code phải ngẫu nhiên đủ entropy, không lưu plaintext, gắn account/mục đích, giới hạn số lần thử và dùng một lần.
- **Đăng ký factor mới phải kiểm tra possession**; khởi tạo TOTP seed hay nhận WebAuthn credential ID chưa có nghĩa đã chứng minh người dùng kiểm soát factor.
- **Tiêu thụ bằng chứng phục hồi và kích hoạt factor nguyên tử**, chống replay/race. Cấp grant scope hẹp, TTL ngắn; không cấp session toàn quyền trước khi hoàn tất.
- **MFA và password có vòng đời riêng.** Thay TOTP không tự đổi password verifier; nếu reset password thì dùng password KDF như Argon2id/scrypt/bcrypt/PBKDF2 với salt mới và tham số phù hợp.
- **Bảo vệ hậu phục hồi:** thu hồi yếu tố mất và phiên/token rủi ro, giới hạn helpdesk, thông báo và giám sát; không xem việc đổi factor là tự động thu hồi JWT stateless.

### Tài liệu tham khảo

- [NIST SP 800-63B-4 — Authentication and Authenticator Management](https://pages.nist.gov/800-63-4/sp800-63b.html): loại authenticator, recovery, lookup secrets, binding, AAL và quản lý vòng đời xác thực.
- [NIST SP 800-63A-4 — Identity Proofing and Enrollment](https://pages.nist.gov/800-63-4/sp800-63a.html): identity assurance, liên kết bằng chứng và proofing khi cần khôi phục.
- [OWASP — Multifactor Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html): phục hồi MFA bị mất, recovery codes, thay factor và social engineering.
- [OWASP — Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html): xác thực lại, thông báo lỗi chung, phòng online guessing và bảo vệ luồng đăng nhập.
- [OWASP — Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html): token khôi phục, giới hạn tần suất, chống enumeration, TTL và single-use.
- [W3C — Web Authentication Level 3](https://www.w3.org/TR/webauthn-3/): mô hình credential công khai/bí mật, đăng ký authenticator và kiểm tra challenge/origin/RP.
- [OWASP — Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html): lưu password verifier bằng Argon2id/scrypt/bcrypt/PBKDF2, salt, work factor và rehash.
