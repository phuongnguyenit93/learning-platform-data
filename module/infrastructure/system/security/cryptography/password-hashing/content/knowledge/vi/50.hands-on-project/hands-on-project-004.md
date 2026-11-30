# Xây flow đăng ký

Trong một ứng dụng có tài khoản, đăng ký là điểm đầu tiên người dùng giao mật khẩu cho hệ thống. Flow đăng ký cần tạo tài khoản hợp lệ, xác minh quyền kiểm soát địa chỉ email và lưu password verifier theo cách chống dò đoán ngoại tuyến. Nó cũng phải xử lý email đã tồn tại, mật khẩu không đạt chính sách, gửi email thất bại và request bị lạm dụng.

Bài thực hành này xây dựng flow đăng ký theo hướng server-side password hashing. Ta dùng Argon2id cho verifier mới, lưu metadata nhận diện profile, dùng email verification token ngẫu nhiên một lần và thiết kế phản hồi công khai không tiết lộ tài khoản đã tồn tại hay chưa. Mã nguồn và cấu hình là mẫu để học; trước khi dùng production, cần benchmark trên hạ tầng thực tế, hoàn thiện adapter và kiểm thử theo kiến trúc ứng dụng.

## Mục tiêu và sản phẩm bàn giao

Sau khi hoàn thành, bạn sẽ có:

- Endpoint nhận yêu cầu đăng ký và xác thực dữ liệu đầu vào.
- Hàm tạo password verifier bằng Argon2id với salt ngẫu nhiên riêng.
- Schema lưu tài khoản, verifier, trạng thái xác minh email và token xác minh.
- Quy trình gửi email xác minh có thể retry mà không lưu token rõ trong database.
- Endpoint xác minh email dùng token một lần và có thời hạn.
- Rate limit và giới hạn tài nguyên trước khi chạy KDF.
- Thông báo công khai nhất quán cho email mới và email đã được đăng ký.
- Bộ test cho mật khẩu, hash, trùng email, concurrency, token, lỗi và log.

**Phạm vi thực hành:** xây flow đăng ký cho tài khoản dùng email và mật khẩu cục bộ. Đăng nhập, MFA và reset mật khẩu có thể được xây ở bài tiếp theo; tuy vậy, schema và trạng thái tài khoản cần hỗ trợ các luồng đó về sau.

## Bối cảnh và yêu cầu

Giả sử bạn xây một ứng dụng quản lý công việc. Người dùng tạo tài khoản bằng email và mật khẩu. Sau khi đăng ký, họ nhận liên kết xác minh email. Tài khoản chỉ được kích hoạt khi token hợp lệ được sử dụng.

Các yêu cầu chức năng:

1. Người dùng gửi email và mật khẩu mới.
2. Server kiểm tra định dạng, chính sách mật khẩu và giới hạn request.
3. Server tạo password verifier bằng profile KDF hiện hành.
4. Server lưu tài khoản ở trạng thái pending_verification.
5. Server phát hành email verification token ngẫu nhiên, có hạn và dùng một lần.
6. Email được gửi qua worker/outbox; lỗi gửi có thể retry.
7. Người dùng mở liên kết và xác nhận yêu cầu.
8. Server kích hoạt tài khoản nếu token hợp lệ, chưa hết hạn và chưa được dùng.
9. Yêu cầu đăng ký trùng email nhận cùng phản hồi công khai với yêu cầu đăng ký mới.
10. Không lưu hoặc ghi log mật khẩu rõ, token rõ, password hash không cần thiết hay secret.

Các yêu cầu bảo mật:

- Dùng HTTPS/TLS cho mọi request và liên kết xác minh.
- Hash mật khẩu ở server bằng password KDF; không mã hóa mật khẩu để có thể giải mã lại.
- Mỗi verifier có salt ngẫu nhiên riêng.
- Không dùng SHA-256 đơn thuần làm password hash.
- Chỉ cho phép thuật toán và profile đã phê duyệt.
- Giới hạn kích thước request, tốc độ đăng ký và số phép KDF chạy đồng thời.
- Dùng unique constraint ở database để xử lý đăng ký đồng thời.
- Không tiết lộ email có tài khoản qua response.
- Token xác minh có entropy cao, hết hạn, dùng một lần và lưu dạng digest.
- Không cấp quyền sử dụng ứng dụng đầy đủ trước khi email được xác minh.

## Phân biệt password hashing với mã hóa

Mật khẩu người dùng là bí mật cần xác minh, không phải dữ liệu cần giải mã lại. Vì vậy, server dùng password hashing để tạo verifier một chiều. Khi người dùng đăng nhập, server chạy cùng quy trình KDF trên mật khẩu vừa nhập rồi kiểm tra kết quả với verifier đã lưu.

| Cơ chế | Có thể khôi phục đầu vào? | Dùng cho |
|---|---|---|
| Mã hóa đối xứng | Có, nếu có khóa giải mã | Dữ liệu cần đọc lại, ví dụ nội dung tài liệu |
| Hash mật mã nhanh như SHA-256 | Không | Integrity, fingerprint, một số token ngẫu nhiên có entropy cao |
| Password KDF như Argon2id | Không | Lưu và xác minh mật khẩu |
| Salt | Không phải cơ chế mã hóa hay secret | Làm verifier riêng biệt cho từng mật khẩu |
| Pepper | Secret bổ sung cho password hashing | Tăng lớp bảo vệ nếu được quản lý tách biệt khỏi database |

Không lưu mật khẩu bằng mã hóa có thể giải mã được chỉ vì ứng dụng cần xác minh đăng nhập. Không lưu mật khẩu rõ sau khi đã tạo verifier. Nếu cần một bí mật để gọi dịch vụ khác, đó là service credential và cần được quản lý bằng secret manager, không dùng password hash thay thế.

## Chọn thuật toán và profile KDF

Trong bài thực hành, chọn Argon2id cho password verifier mới. Argon2id kết hợp chi phí thời gian và bộ nhớ, giúp tăng chi phí thử đoán ngoại tuyến. Tham số cần được chọn bằng benchmark trên CPU, RAM, container quota và mức đồng thời dự kiến của production.

| Thuật toán | Đặc điểm | Khi cân nhắc |
|---|---|---|
| Argon2id | KDF memory-hard, có tham số memory, time và parallelism | Lựa chọn phù hợp cho hệ thống mới khi thư viện và môi trường hỗ trợ |
| bcrypt | KDF lâu đời, cost tăng theo cấp số nhân; nhiều triển khai có giới hạn đầu vào 72 byte | Hệ thống legacy hoặc môi trường cần tương thích |
| scrypt | KDF memory-hard với N, r, p | Môi trường cần lựa chọn thay thế có khả năng dùng bộ nhớ |
| PBKDF2 | Lặp PRF nhiều vòng, được hỗ trợ rộng | Môi trường tương thích hoặc yêu cầu tiêu chuẩn cụ thể |

Không so sánh trực tiếp cost=12 của bcrypt với time_cost=3 của Argon2id hoặc iterations=600000 của PBKDF2. Các tham số không cùng thang đo. Mỗi profile phải có benchmark và quyết định phê duyệt riêng.

### Profile mẫu cho môi trường thực hành

Ví dụ dùng thư viện argon2-cffi trong Python:

~~~python
from argon2 import PasswordHasher, Type

password_hasher = PasswordHasher(
    time_cost=3,
    memory_cost=65536,  # KiB, khoảng 64 MiB cho mỗi phép hash
    parallelism=4,
    hash_len=32,
    salt_len=16,
    type=Type.ID,
)
~~~

Đây là profile khởi đầu cho lab, không phải con số bắt buộc cho mọi production. Benchmark với concurrency thực tế và giới hạn container trước khi phê duyệt. Nếu mỗi phép xác minh cần khoảng 64 MiB, 50 phép chạy đồng thời có thể cần xấp xỉ 3,2 GiB chỉ cho phần memory cost của KDF, chưa tính ứng dụng, runtime và các dịch vụ khác.

Thư viện tự sinh salt ngẫu nhiên khi gọi hash(). Không tạo một salt cố định cho mọi tài khoản, không tự ghép password với salt bằng quy tắc tùy tiện và không tự viết thuật toán KDF.

## Kiến trúc flow đăng ký

Các thành phần của bài thực hành:

- **Web/API:** nhận request, validate và trả response.
- **Rate limiter:** giới hạn request trước khi chạy KDF.
- **Password policy:** kiểm tra độ dài, encoding và mật khẩu phổ biến/bị lộ.
- **Password hasher:** tạo verifier Argon2id.
- **Database:** lưu account và token digest.
- **Outbox/worker:** gửi email xác minh sau khi transaction commit.
- **Email provider:** gửi liên kết tới địa chỉ người dùng cung cấp.

Sơ đồ luồng:

~~~mermaid
flowchart TD
    A[Client gửi email và mật khẩu] --> B[TLS, giới hạn body và rate limit]
    B --> C[Validate identifier và password policy]
    C --> D[Tạo Argon2id verifier với salt mới]
    D --> E[Transaction: tạo pending account]
    E --> F{Unique constraint}
    F -->|Email mới| G[Lưu token digest và outbox event]
    F -->|Email đã có| H[Không thay đổi account cũ]
    G --> I[Commit transaction]
    H --> I
    I --> J[Trả response công khai chung]
    G --> K[Worker gửi email xác minh]
    K --> L[Người dùng mở trang xác minh]
    L --> M[POST token để xác nhận]
    M --> N{Token hợp lệ, chưa hết hạn, chưa dùng?}
    N -->|Có| O[Đánh dấu token đã dùng và kích hoạt account]
    N -->|Không| P[Thông báo liên kết không còn hợp lệ]
~~~

Response chung giúp giảm rò rỉ sự tồn tại của tài khoản. Việc gửi email phải có giới hạn riêng để tránh kẻ tấn công dùng form đăng ký làm công cụ gửi thư hàng loạt.

## Thiết kế dữ liệu

Schema sau minh họa theo SQL tương thích gần với PostgreSQL. Có thể điều chỉnh kiểu UUID, timestamp và binary theo database đang dùng.

~~~sql
CREATE TABLE accounts (
    id UUID PRIMARY KEY,
    email_original TEXT NOT NULL,
    email_normalized TEXT NOT NULL,
    password_verifier TEXT NOT NULL,
    password_scheme TEXT NOT NULL,
    status TEXT NOT NULL,
    email_verified_at TIMESTAMPTZ NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT accounts_status_check
        CHECK (status IN ('pending_verification', 'active', 'disabled')),
    CONSTRAINT accounts_scheme_check
        CHECK (password_scheme IN ('argon2id_v1'))
);

CREATE UNIQUE INDEX accounts_email_normalized_uq
    ON accounts (email_normalized);

CREATE TABLE email_verification_tokens (
    id UUID PRIMARY KEY,
    account_id UUID NOT NULL REFERENCES accounts(id),
    token_digest BYTEA NOT NULL UNIQUE,
    expires_at TIMESTAMPTZ NOT NULL,
    used_at TIMESTAMPTZ NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE email_outbox (
    id UUID PRIMARY KEY,
    event_type TEXT NOT NULL,
    account_id UUID NOT NULL REFERENCES accounts(id),
    payload_ciphertext BYTEA NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    delivered_at TIMESTAMPTZ NULL,
    attempts INTEGER NOT NULL DEFAULT 0
);
~~~

Một số điểm cần chú ý:

- password_verifier lưu PHC string Argon2id; không lưu password rõ.
- password_scheme giúp ứng dụng biết chính xác verifier thuộc profile nào. Nếu PHC string đã đủ định danh thuật toán, field này vẫn hữu ích cho policy và thống kê.
- email_normalized là khóa dùng để so sánh và bảo đảm uniqueness. Cần xác định quy tắc canonicalization nhất quán. Domain email không phân biệt hoa/thường; cách xử lý local-part cần theo chính sách sản phẩm và provider, không tùy tiện áp dụng quy tắc dấu chấm hoặc dấu cộng của một nhà cung cấp cho mọi địa chỉ.
- email_original giữ địa chỉ người dùng nhập để hiển thị hoặc gửi thư theo policy.
- Token chỉ lưu digest; token rõ chỉ tồn tại đủ lâu để worker gửi email.
- payload_ciphertext là payload outbox được mã hóa bằng khóa quản lý riêng, có thể chứa token để worker gửi. Dùng authenticated encryption, giới hạn quyền giải mã và xóa payload sau khi gửi hoặc hết hạn. Không lưu token rõ trong outbox.
- Unique index ở database là lớp bảo vệ cuối cùng khi hai request cùng đăng ký một email.

Không đưa email, password, verifier hoặc token vào tên metric hay log. Nếu cần tra cứu tài khoản trong log, dùng account ID hoặc mã giả danh theo policy và kiểm soát quyền truy cập.

## Chính sách mật khẩu

Một policy thực hành có thể yêu cầu:

- Mật khẩu tối thiểu 15 ký tự cho tài khoản chỉ dùng một yếu tố, hoặc theo yêu cầu xác thực đã được phê duyệt.
- Cho phép mật khẩu dài; đặt giới hạn trên đủ lớn để bảo vệ tài nguyên và tương thích với thư viện.
- Chấp nhận khoảng trắng và Unicode hợp lệ.
- Không tự trim, đổi chữ hoa/thường hoặc chuẩn hóa mật khẩu nếu không có policy nhất quán được áp dụng cả khi tạo và xác minh.
- Không bắt buộc quy tắc thành phần tùy tiện như phải có chữ hoa, số và ký tự đặc biệt nếu không có yêu cầu phù hợp.
- Từ chối mật khẩu phổ biến, dễ đoán hoặc xuất hiện trong danh sách mật khẩu bị lộ.
- Hỗ trợ password manager, paste và autofill.

Trong Python, len(password) đếm code point, còn len(password.encode("utf-8")) đếm byte. Hãy xác định rõ policy kiểm tra theo đơn vị nào. Giới hạn byte cũng cần được kiểm tra trước khi đưa chuỗi vào KDF để tránh request cực lớn làm tiêu tốn bộ nhớ.

Không ghi lại mật khẩu đã nhập trong validation error hoặc telemetry. Nếu kiểm tra mật khẩu bị lộ qua dịch vụ bên ngoài, dùng cơ chế giảm tiết lộ dữ liệu như k-anonymity hoặc một nguồn kiểm tra được phê duyệt; không gửi mật khẩu rõ tới API bên thứ ba.

## Bước 1: cài đặt và kiểm tra password hasher

Tạo môi trường Python riêng cho project và cài dependency cần thiết:

~~~bash
python -m venv .venv
# Activate the virtual environment for your shell.
python -m pip install argon2-cffi
~~~

Tạo module passwords.py:

~~~python
from argon2 import PasswordHasher, Type
from argon2.exceptions import (
    InvalidHashError,
    VerificationError,
    VerifyMismatchError,
)

password_hasher = PasswordHasher(
    time_cost=3,
    memory_cost=65536,
    parallelism=4,
    hash_len=32,
    salt_len=16,
    type=Type.ID,
)


def validate_password(password: str) -> None:
    if not isinstance(password, str):
        raise ValueError("Password must be text.")

    if len(password) < 15:
        raise ValueError("Password does not meet the minimum length.")

    try:
        encoded = password.encode("utf-8")
    except UnicodeEncodeError as exc:
        raise ValueError("Password contains invalid Unicode.") from exc

    if len(encoded) > 1024:
        raise ValueError("Password exceeds the supported input size.")

    # Add an approved common/compromised-password check here.
    # Never log or transmit the password to an unapproved service.


def hash_password(password: str) -> str:
    validate_password(password)
    return password_hasher.hash(password)


def verify_password(password: str, verifier: str) -> bool:
    try:
        return password_hasher.verify(verifier, password)
    except VerifyMismatchError:
        return False
    except (InvalidHashError, VerificationError):
        # Treat a malformed verifier or KDF failure as an internal
        # verification error at the service boundary, not as success.
        raise


def needs_rehash(verifier: str) -> bool:
    return password_hasher.check_needs_rehash(verifier)
~~~

Lưu ý:

- PasswordHasher.hash() sinh salt mới tự động.
- verify() kiểm tra mật khẩu với verifier có sẵn.
- VerifyMismatchError có nghĩa mật khẩu không khớp.
- InvalidHashError hoặc lỗi KDF có nghĩa hệ thống không thể xác minh verifier; không được coi chúng là đăng nhập thành công.
- needs_rehash() hữu ích khi profile được nâng cấp. Với flow đăng ký mới, mọi verifier phải được tạo theo profile hiện hành.
- Trong ứng dụng thực, không dùng thông báo exception trực tiếp làm response cho client.

Policy độ dài 15 ký tự và giới hạn 1024 byte ở đây là cấu hình ví dụ cho lab. Cần thống nhất policy, test password manager, Unicode và giới hạn đầu vào trước khi phát hành.

### Test nhanh hasher

~~~python
from passwords import hash_password, verify_password

password = "correct horse battery staple 2026"
verifier = hash_password(password)

assert verifier.startswith("$argon2id$")
assert verify_password(password, verifier)
assert not verify_password("wrong password", verifier)

print("Hashing and verification checks passed.")
~~~

Không in verifier production hoặc mật khẩu vào log. Trong lab, có thể in verifier giả lập để quan sát PHC string; không làm điều này với dữ liệu thật.

## Bước 2: chuẩn hóa identifier

Identifier cần một quy tắc canonicalization duy nhất được dùng khi đăng ký, đăng nhập, đổi email và khôi phục tài khoản.

Ví dụ khái niệm:

~~~python
def normalize_email(email: str) -> str:
    value = email.strip()

    # Validate the address with the application's chosen email parser.
    # Normalize the domain according to DNS/email rules.
    # Apply a documented local-part policy consistently.
    return canonicalize_email_for_this_product(value)
~~~

Đây là pseudocode vì cách canonicalize email phụ thuộc sản phẩm và thư viện. Không tự xóa dấu chấm hoặc phần +tag cho mọi domain; đó là hành vi riêng của một số nhà cung cấp. Nếu sản phẩm chọn so sánh email không phân biệt hoa/thường, phải ghi rõ policy và áp dụng nhất quán.

Không trim hoặc normalize password giống cách xử lý email. Mật khẩu là chuỗi bí mật; thay đổi ký tự đầu vào có thể khiến người dùng không thể đăng nhập bằng đúng chuỗi đã chọn.

## Bước 3: tạo token xác minh email

Token xác minh không phải mật khẩu do người dùng chọn. Nó phải được sinh ngẫu nhiên bằng CSPRNG, có entropy cao, giới hạn thời gian và chỉ sử dụng một lần.

~~~python
import hashlib
import secrets


def create_verification_token() -> tuple[str, bytes]:
    raw_token = secrets.token_urlsafe(32)
    token_digest = hashlib.sha256(raw_token.encode("ascii")).digest()
    return raw_token, token_digest
~~~

SHA-256 phù hợp để lưu digest của token ngẫu nhiên có entropy cao. Điều này khác với việc dùng SHA-256 để lưu mật khẩu do người dùng chọn: mật khẩu có entropy thấp và cần password KDF chậm; token ngẫu nhiên 256-bit không có cùng rủi ro dò đoán từ điển.

Database chỉ lưu token_digest. Token rõ được đưa vào email qua payload outbox đã mã hóa, với quyền truy cập giới hạn và thời hạn ngắn. Không log URL có token, không đưa token vào analytics và không gửi qua kênh hỗ trợ.

Một liên kết xác minh nên:

- Dùng HTTPS.
- Có thời hạn, ví dụ 30 phút hoặc theo policy.
- Gắn với đúng account và mục đích xác minh email.
- Dùng một lần.
- Không cấp quyền đăng nhập chỉ vì GET link được mở.
- Không tải tài nguyên bên thứ ba có thể nhận URL chứa token.
- Dùng Referrer-Policy: no-referrer và cấu hình proxy/access log để loại bỏ hoặc che token.
- Xác nhận hành động qua POST sau khi người dùng mở trang.

Email scanner có thể tự động mở link. Vì vậy, GET chỉ hiển thị trang xác nhận; POST mới tiêu thụ token và kích hoạt tài khoản. Có thể dùng URL fragment để tránh gửi token trong HTTP request ban đầu, nhưng vẫn phải bảo vệ token trong browser history và xử lý bằng JavaScript an toàn.

## Bước 4: xử lý yêu cầu đăng ký

Flow service có thể biểu diễn bằng pseudocode sau:

~~~text
register(request):
    enforce_request_size_limit()
    enforce_registration_rate_limit(request.source)
    validate_request_shape(request)

    email = normalize_email(request.email)
    validate_password(request.password)
    check_password_blocklist(request.password)

    verifier = argon2id_hash(request.password)

    token = generate_random_verification_token()
    token_digest = SHA256(token)

    try:
        begin transaction

        account = insert account(
            email_original = request.email,
            email_normalized = email,
            password_verifier = verifier,
            password_scheme = "argon2id_v1",
            status = "pending_verification"
        )

        insert verification token(
            account_id = account.id,
            token_digest = token_digest,
            expires_at = now + token_ttl
        )

        insert encrypted email outbox event(
            account_id = account.id,
            encrypted_payload = encrypt_for_mail_worker(token)
        )

        commit transaction

    catch unique_email_conflict:
        rollback transaction
        discard verifier and token

    return generic_registration_response
~~~

Thứ tự quan trọng:

1. Giới hạn body và rate limit trước khi chạy KDF.
2. Validate định dạng và policy trước khi cấp phát tài nguyên KDF.
3. Tạo hash trước thao tác insert để nhánh email mới và email đã tồn tại có chi phí KDF gần tương đương.
4. Dùng unique constraint ở database để xử lý race condition.
5. Lưu account, token digest và outbox event trong cùng transaction.
6. Nếu email đã tồn tại, không ghi đè mật khẩu hoặc trạng thái account cũ.
7. Trả phản hồi chung bất kể insert thành công hay gặp unique conflict.

Việc hash trước insert có nghĩa request trùng email vẫn tiêu tốn một phép KDF. Rate limit, challenge theo rủi ro và giới hạn concurrency giúp ngăn kẻ tấn công lạm dụng chi phí đó. Không dùng truy vấn kiểm tra email tồn tại rồi trả lỗi sớm nếu mục tiêu là tránh timing-based enumeration.

Chỉ bắt lỗi unique constraint cụ thể của email_normalized. Không bắt mọi lỗi database rồi giả vờ request thành công; lỗi database, lỗi transaction hoặc lỗi mã hóa payload cần được xử lý và cảnh báo riêng.

### Response công khai

Ví dụ response:

~~~http
HTTP/1.1 202 Accepted
Content-Type: application/json
~~~

~~~json
{
  "code": "REGISTRATION_REQUEST_ACCEPTED",
  "message": "Nếu địa chỉ email có thể dùng để đăng ký, chúng tôi sẽ gửi hướng dẫn xác minh.",
  "request_id": "req-8f2a4c"
}
~~~

Cùng status, cấu trúc và message được dùng cho email mới và email đã tồn tại. Không trả EMAIL_ALREADY_EXISTS, account_id, trạng thái xác minh hoặc trạng thái account.

Với lỗi định dạng email hoặc mật khẩu không đạt policy, có thể trả lỗi validation cụ thể vì đây là dữ liệu người dùng cần sửa. Nhưng không được để response validation tiết lộ việc identifier có tồn tại trong database.

## Bước 5: gửi email bằng outbox

Không gửi email trong khi transaction database chưa commit. Nếu gửi trước rồi transaction rollback, người dùng nhận link không có account. Nếu commit trước rồi gửi trực tiếp nhưng email provider timeout, account có thể tồn tại mà email chưa được gửi.

Outbox giải quyết bài toán này:

1. Transaction tạo account đồng thời tạo outbox event.
2. Worker đọc event chưa gửi.
3. Worker giải mã payload bằng quyền được cấp trong secret manager/KMS.
4. Worker gửi email qua provider.
5. Worker đánh dấu event đã gửi và xóa payload chứa token rõ.
6. Nếu provider lỗi tạm thời, worker retry theo backoff và giới hạn số lần.
7. Nếu token hết hạn trước khi gửi thành công, tạo token mới qua quy trình resend được rate limit.

Outbox payload chứa token phải được mã hóa authenticated encryption và chỉ worker gửi email được phép giải mã. Không đưa token vào log retry hoặc dead-letter queue ở dạng rõ. Dead-letter queue cần cùng chính sách mã hóa, retention và quyền truy cập.

Nội dung email nên ngắn, nói rõ yêu cầu xác minh và domain chính thức:

~~~text
Chủ đề: Xác minh địa chỉ email

Bạn vừa yêu cầu tạo tài khoản.
Mở liên kết dưới đây để xác minh địa chỉ email:

[Liên kết xác minh]

Liên kết có thời hạn và chỉ sử dụng một lần.
Nếu bạn không thực hiện yêu cầu này, hãy bỏ qua email.
~~~

Không gửi password hoặc password hash trong email. Không dùng link rút gọn của bên thứ ba cho token xác minh.

## Bước 6: xác minh email và kích hoạt account

Khi người dùng mở email link:

- GET hiển thị trang xác nhận và không đánh dấu token đã dùng.
- Client gửi token qua POST body sau khi người dùng xác nhận.
- Server tính SHA-256 digest của token nhận được.
- Database tìm token chưa dùng, chưa hết hạn và thuộc đúng mục đích.
- Transaction đánh dấu token đã dùng và account thành active.
- Nếu không có bản ghi phù hợp, hiển thị lỗi chung về liên kết không còn hợp lệ.

Pseudo-code:

~~~text
verify_email(raw_token):
    digest = SHA256(raw_token)

    begin transaction

    token_record = atomically_claim_token(
        digest = digest,
        used_at IS NULL,
        expires_at > now
    )

    if token_record does not exist:
        rollback
        return invalid_or_expired_link

    updated_rows = update account
       set status = "active",
           email_verified_at = now
     where id = token_record.account_id
       and status = "pending_verification"

    if updated_rows != 1:
        rollback
        return invalid_or_expired_link

    commit

    return email_verified
~~~

Đảm bảo việc claim token là atomic. Có thể dùng câu lệnh UPDATE với điều kiện used_at IS NULL và expires_at > NOW() rồi RETURNING account_id để chỉ một request thành công tiêu thụ token. Nếu hai request xác minh đến cùng lúc, request thứ hai phải thất bại sau khi request đầu tiên commit.

Không kích hoạt account nếu token đã dùng, hết hạn, không đúng mục đích hoặc account đã bị disable. Nếu trạng thái account không còn phù hợp, xử lý theo policy thay vì ghi đè trạng thái hiện tại.

### Resend verification

Endpoint resend cần:

- Dùng response chung, không tiết lộ account tồn tại.
- Rate limit theo nguồn và theo account ở server.
- Giới hạn số email trong một cửa sổ thời gian.
- Vô hiệu hóa token cũ hoặc chỉ giữ một token đang hoạt động theo policy.
- Tạo token mới có thời hạn.
- Không thay đổi password verifier.
- Không gửi email nếu account đã active, nhưng response công khai vẫn chung.

Không cho phép một request tạo vô hạn email hoặc token. Các lần resend cần có audit event và metric tổng hợp.

## Bước 7: bảo vệ endpoint đăng ký khỏi lạm dụng

Argon2id tốn tài nguyên có chủ đích. Nếu endpoint đăng ký cho phép request không giới hạn, kẻ tấn công có thể làm cạn CPU hoặc RAM chỉ bằng cách yêu cầu tạo nhiều account.

Các lớp bảo vệ:

| Lớp | Kiểm soát | Mục đích |
|---|---|---|
| Gateway | TLS, giới hạn body, request rate, connection limit | Chặn request quá lớn hoặc burst trước khi vào ứng dụng |
| Application | Validate schema, email và password size | Loại dữ liệu không hợp lệ trước KDF |
| Rate limiter | Theo IP/network, identifier giả danh hóa và hành vi | Giảm tự động hóa và email abuse |
| KDF worker | Giới hạn số phép hash đồng thời | Bảo vệ RAM và CPU |
| Queue | Giới hạn độ sâu và thời gian chờ | Tránh backlog vô hạn |
| Email provider | Quota, suppression, retry và bounce handling | Tránh spam và bảo vệ sender reputation |
| Abuse detection | Challenge theo rủi ro, phát hiện burst | Giảm đăng ký tự động |

Không chỉ giới hạn theo IP vì bot có thể phân tán qua nhiều nguồn. Cũng không khóa cứng email dựa trên một số lần thử cố định nếu kẻ tấn công có thể dùng hành vi đó để ngăn chủ tài khoản đăng ký. Kết hợp nhiều tín hiệu và có cơ chế hỗ trợ phù hợp.

Giới hạn KDF đồng thời phải dựa trên benchmark. Nếu mỗi phép hash cần khoảng 64 MiB và ứng dụng dành 1 GiB cho KDF, không thể cho phép 100 phép hash cùng chạy. Cần chừa bộ nhớ cho runtime, database pool, cache và các request khác. Khi queue đầy, trả phản hồi tạm thời phù hợp và không tiếp tục tạo task vô hạn.

## Bước 8: bảo vệ dữ liệu và log

Các dữ liệu nhạy cảm trong flow:

| Dữ liệu | Lưu ở đâu | Có được ghi log? |
|---|---|---|
| Password rõ | Chỉ trong bộ nhớ trong thời gian xử lý request | Không |
| Password verifier | Database, có kiểm soát truy cập và mã hóa ổ đĩa/backup theo policy | Không ghi toàn bộ vào log |
| Salt | Nằm trong verifier/metadata | Không cần log riêng |
| Pepper nếu có | Secret manager/KMS/HSM, tách khỏi database | Không |
| Verification token rõ | Bộ nhớ và payload email đã mã hóa, thời gian ngắn | Không |
| Token digest | Database | Chỉ log ID/sự kiện, không cần log digest |
| Email | Database và email provider | Hạn chế; ưu tiên pseudonymous reference |
| Request ID | Response và log | Có, nếu không chứa dữ liệu cá nhân |

Không log request body của endpoint đăng ký. Tắt capture body trong APM/tracing cho route này. Không đưa password vào exception, metric label, URL, crash report hoặc analytics.

Dùng audit event có mã ổn định như registration_requested, registration_created, email_verification_sent, email_verification_failed, email_verified và registration_rate_limited. Ghi account ID hoặc reference giả danh hóa theo policy; không ghi password, verifier hoặc token.

## Bước 9: kiểm thử flow

Một project chỉ hoàn thành khi chứng minh được cả đường thành công, lỗi và hành vi đồng thời.

### Ma trận kiểm thử chức năng

| Ca kiểm thử | Dữ liệu/tình huống | Kỳ vọng |
|---|---|---|
| Đăng ký hợp lệ | Email mới, mật khẩu đạt policy | Tạo pending account, verifier Argon2id và outbox event |
| Hash có salt riêng | Tạo hai account với cùng mật khẩu | Verifier khác nhau do salt ngẫu nhiên |
| Password sai policy | Quá ngắn hoặc vượt giới hạn byte | Lỗi validation, không tạo account |
| Password Unicode | Có dấu tiếng Việt và ký tự ngoài ASCII | Hash và xác minh giữ nguyên chuỗi theo policy |
| Email không hợp lệ | Định dạng sai | Lỗi validation phù hợp |
| Email đã tồn tại | Gửi lại cùng identifier | Không ghi đè account, response công khai chung |
| Hai request đồng thời | Cùng email gửi gần như cùng lúc | Chỉ một account được tạo nhờ unique constraint |
| Outbox retry | Email provider tạm lỗi | Event retry có kiểm soát, token không lộ trong log |
| Token hợp lệ | POST token trước hạn | Token dùng một lần, account chuyển active |
| Token hết hạn | POST sau thời hạn | Không kích hoạt account |
| Token đã dùng | POST lần thứ hai | Từ chối |
| Hai request dùng cùng token | Xác minh đồng thời | Chỉ một request claim token thành công |
| Token ngẫu nhiên sai | Token không tồn tại | Phản hồi liên kết không hợp lệ |
| Rate limit | Burst đăng ký | Chặn trước KDF theo policy |
| KDF quá tải | Worker/queue đạt giới hạn | Từ chối hoặc retry an toàn, không OOM |
| DB lỗi | Transaction không commit | Không gửi email có link không hợp lệ |
| Log audit | Gửi request có mật khẩu/token giả lập | Không thấy password, verifier hoặc token rõ |

### Kiểm tra tính nhất quán phản hồi

Gửi hai request hợp lệ về cấu trúc:

- Request A dùng email chưa có trong database.
- Request B dùng email đã đăng ký.

So sánh status code, schema response, message, header và redirect. Response công khai phải tương đương. Nếu có chênh lệch timing ổn định, điều tra xem nó đến từ lookup, KDF, transaction hay email enqueue. Không dùng một phép đo duy nhất để kết luận timing an toàn; cần đo nhiều lần trong môi trường kiểm thử có kiểm soát.

### Kiểm tra verifier

- Verifier mới phải nhận diện là Argon2id.
- Mỗi account có salt riêng.
- Password đúng có thể xác minh.
- Password sai không thể xác minh.
- Password rõ không xuất hiện trong database.
- Verifier không bị trả về response API.
- Không có nhánh fallback tạo SHA-256 khi KDF lỗi.
- Tham số verifier được parse và giới hạn theo allowlist.

## Bước 10: tiêu chí nghiệm thu

Project được coi là hoàn thành khi:

1. Form/API đăng ký nhận và validate email, password theo policy.
2. Mọi password mới được hash ở server bằng Argon2id profile được phê duyệt.
3. Salt được sinh ngẫu nhiên riêng cho mỗi verifier.
4. Database có unique constraint cho identifier đã canonicalize.
5. Account mới ở trạng thái pending cho tới khi xác minh email.
6. Token xác minh ngẫu nhiên, có thời hạn, dùng một lần và database chỉ lưu digest.
7. Email được gửi qua outbox/worker có retry và bảo vệ payload.
8. Response công khai không tiết lộ email đã tồn tại.
9. Rate limit và giới hạn KDF concurrency hoạt động trước khi hệ thống quá tải.
10. Không có password, verifier hoặc token rõ trong log/telemetry.
11. Các test duplicate, concurrent insert, token expiry/replay và failure đều pass.
12. Có README mô tả chạy local, biến cấu hình không nhạy cảm, migration schema và cách chạy test.

## Bài tập mở rộng

Sau khi flow cơ bản hoạt động, thực hiện các phần mở rộng:

- Thêm check_needs_rehash() để xác định verifier cần nâng cấp khi profile thay đổi.
- Thêm pepper lấy từ secret manager, chỉ lưu pepper_id trong metadata và xây quy trình rotation.
- Thêm resend verification với rate limit và vô hiệu hóa token cũ.
- Thêm password blocklist và kiểm tra mật khẩu bị lộ qua nguồn đã được phê duyệt.
- Thêm dashboard số đăng ký, tỷ lệ xác minh email, KDF latency, queue depth và rate-limit events.
- Thêm integration test cho hai request đăng ký cùng email chạy đồng thời.
- Thêm challenge theo rủi ro cho burst đăng ký.
- Thêm quy trình xóa account pending quá hạn theo retention policy.

Khi bổ sung pepper, cần nhớ rằng pepper là secret và phải được quản lý tách khỏi database. Khi thay pepper, hash cũ không thể được chuyển đổi chỉ bằng cách thay giá trị secret; cần mật khẩu gốc ở lần xác minh thành công hoặc reset mật khẩu.

## Lỗi thường gặp và cách khắc phục

| Lỗi | Hậu quả | Cách sửa |
|---|---|---|
| Dùng SHA-256 trực tiếp cho password | Dò đoán ngoại tuyến rất nhanh | Dùng Argon2id/bcrypt/scrypt/PBKDF2 theo profile được benchmark |
| Dùng cùng salt cho mọi tài khoản | Các mật khẩu giống nhau tạo verifier giống nhau | Sinh salt ngẫu nhiên riêng cho mỗi hash |
| Mã hóa password để giải mã khi login | Tạo khả năng khôi phục plaintext nếu khóa lộ | Dùng password KDF một chiều |
| Hash ở frontend rồi gửi digest | Digest trở thành bí mật tương đương password và có thể replay | Gửi password qua TLS tới server; hash ở server |
| Chặn paste hoặc password manager | Khuyến khích mật khẩu yếu và gây khó cho người dùng | Hỗ trợ paste/autofill |
| Trả EMAIL_ALREADY_EXISTS | Account enumeration | Dùng response công khai chung |
| Kiểm tra email tồn tại rồi mới chạy KDF và trả sớm | Có thể tạo timing signal | Thiết kế đường xử lý tương đương và rate limit |
| Không có unique constraint | Hai request đồng thời tạo duplicate | Unique index và xử lý conflict |
| Gửi email trước khi commit account | Email có thể chứa token không gắn với account | Dùng transaction và outbox |
| Lưu token rõ trong database | Token database leak có thể cho phép xác minh account | Lưu digest token, mã hóa payload gửi mail |
| GET link tự kích hoạt account | Email scanner có thể tiêu thụ token | GET hiển thị trang; POST mới xác nhận |
| KDF concurrency không giới hạn | Cạn RAM/CPU | Semaphore, worker pool và queue có giới hạn |
| Log request body | Lộ password và token | Tắt body capture cho endpoint nhạy cảm |

## Checklist bàn giao

- [ ] Policy password được định nghĩa và có test cho Unicode/độ dài.
- [ ] Argon2id profile đã benchmark trên môi trường gần production.
- [ ] Hàm hash dùng salt ngẫu nhiên riêng và lưu PHC string.
- [ ] Không lưu password rõ hoặc mã hóa có thể giải mã.
- [ ] Email canonicalization nhất quán và được ghi nhận.
- [ ] Unique constraint bảo vệ email đã chuẩn hóa.
- [ ] Transaction tạo account, token digest và outbox event nguyên tử.
- [ ] Token ngẫu nhiên, hết hạn, dùng một lần và chỉ lưu digest.
- [ ] GET link không tiêu thụ token; POST xác nhận mới kích hoạt account.
- [ ] Response không tiết lộ tài khoản đã tồn tại.
- [ ] Rate limit chạy trước KDF và email provider có quota.
- [ ] KDF concurrency và queue có giới hạn.
- [ ] Log/APM/analytics không thu password, verifier hoặc token.
- [ ] Có test duplicate, race condition, token replay/expiry và provider failure.
- [ ] Tài khoản pending không được cấp quyền đầy đủ trước email verification.
- [ ] README, schema migration và hướng dẫn chạy test đã được bàn giao.

## Tự kiểm tra

**1. Vì sao flow đăng ký cần password KDF thay vì mã hóa mật khẩu?**

Vì ứng dụng chỉ cần xác minh mật khẩu khi người dùng quay lại, không cần khôi phục mật khẩu gốc. Password KDF tạo verifier một chiều và làm chậm thử đoán ngoại tuyến nếu database bị lộ.

**2. Vì sao mỗi account cần salt riêng?**

Salt riêng khiến cùng một mật khẩu tạo ra verifier khác nhau, ngăn việc nhận diện trực tiếp tài khoản dùng chung mật khẩu và làm giảm hiệu quả bảng tra cứu có sẵn.

**3. Vì sao phải có unique constraint dù ứng dụng đã kiểm tra email trước khi insert?**

Hai request có thể kiểm tra cùng lúc và đều thấy email chưa tồn tại. Unique constraint ở database là lớp bảo vệ cuối cùng để chỉ một account được tạo.

**4. Vì sao response đăng ký không nên nói email đã tồn tại?**

Thông báo đó cho phép người gửi request thu thập danh sách tài khoản. Response chung giảm khả năng account enumeration; email verification và resend cần có rate limit riêng.

**5. Vì sao token xác minh có thể lưu bằng SHA-256 trong khi password không nên?**

Token được sinh ngẫu nhiên với entropy cao, không phải bí mật do con người chọn và có thể đoán bằng từ điển. Password có entropy thấp hơn nên cần KDF chậm như Argon2id.

**6. Vì sao GET link xác minh không nên tự kích hoạt account?**

Email scanner có thể tự mở link để kiểm tra an toàn. GET chỉ nên hiển thị trang xác nhận; POST sau hành động người dùng mới tiêu thụ token.

**7. Nếu Argon2id gây quá tải ở giờ cao điểm, có nên hạ tham số ngay không?**

Không nên thay đổi profile trong sự cố mà chưa đánh giá tác động bảo mật. Trước tiên kiểm soát rate, concurrency và queue, kiểm tra benchmark, sau đó thay đổi tham số qua quy trình phê duyệt và rollout có kiểm soát.

