# Đảm bảo transaction khi đăng ký tài khoản

> **Chương:** Đăng ký tài khoản
>
> **Học phần:** SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING — lưu và xác minh mật khẩu an toàn trước dò đoán ngoại tuyến; phân biệt password hashing với mã hóa thông thường; hiểu Argon2id, bcrypt, scrypt, PBKDF2; sử dụng salt, điều chỉnh chi phí tính toán, nâng cấp hash và bảo vệ luồng đăng nhập.
>
> **Mục tiêu:** Biết thiết kế thao tác đăng ký để **tài khoản, thông tin xác thực và trạng thái xác minh** không bị lưu dở dang; xác định ranh giới transaction với phép hash tốn tài nguyên và việc gửi email; xử lý trùng đăng ký, lỗi đồng thời, retry và sự cố mà vẫn bảo vệ mật khẩu.

## 1. Vì sao đăng ký tài khoản cần transaction?

Đăng ký tài khoản không chỉ là câu lệnh thêm một dòng vào bảng người dùng. Với hệ thống xác thực dựa trên password hashing, một yêu cầu có thể cần:

1. Kiểm tra định dạng và chính sách mật khẩu, email hoặc định danh.
2. Tạo password hash an toàn bằng Argon2id hoặc thuật toán được phê duyệt.
3. Tạo bản ghi tài khoản với trạng thái **chờ xác minh**.
4. Ghi bản ghi thông tin xác thực liên kết với tài khoản.
5. Tạo token xác minh email và thời hạn sử dụng (nếu có).
6. Ghi sự kiện phục vụ gửi email xác minh, ghi audit hoặc tích hợp hệ thống khác.

Nếu một bước ghi thành công nhưng bước khác lỗi, database có thể xuất hiện **trạng thái không nhất quán**: có tài khoản nhưng thiếu password hash; có token nhưng không có tài khoản; có thông tin xác thực nhưng chưa ghi trạng thái đăng ký; hoặc trùng email giữa hai yêu cầu chạy song song.

**Database transaction** nhóm các thay đổi liên quan để chúng **commit cùng nhau hoặc rollback cùng nhau**. Khi các bảng cùng nằm trong một cơ sở dữ liệu có giao dịch, hệ thống có thể bảo đảm điều kiện: *một tài khoản mới chỉ được xem là đã tạo khi bản ghi tài khoản và các bản ghi xác thực bắt buộc đều được ghi thành công*.

Tuy nhiên, transaction của database **không tự bao trùm được email, SMS hoặc một dịch vụ bên ngoài**. Vì vậy cần phân biệt việc ghi dữ liệu atomically với việc phát hành thông báo ra ngoài.

## 2. Những bất biến phải giữ đúng

Trước khi viết mã, cần xác định các **bất biến** (*invariants*) — điều kiện phải đúng sau mọi lần commit.

| Bất biến | Ý nghĩa bảo mật/vận hành | Cơ chế bảo đảm |
| --- | --- | --- |
| Mỗi định danh đăng nhập hợp lệ có tối đa một tài khoản hoạt động trong phạm vi định danh đã chọn. | Tránh đăng ký trùng và tranh chấp quyền sở hữu. | UNIQUE constraint/index trên khóa định danh chuẩn hóa theo chính sách. |
| Tài khoản kiểu password có một bản ghi credential hợp lệ trước khi trở nên có thể đăng nhập. | Tránh user tồn tại nhưng đường xác thực bị thiếu. | Transaction, foreign key/UNIQUE, trạng thái pending và quy tắc kích hoạt. |
| Password hash được tạo bằng thuật toán phù hợp và salt riêng. | Chống dò đoán ngoại tuyến trên bản sao DB. | Thư viện Argon2id với tham số đã benchmark; không tự tạo SHA-256(password). |
| Token xác minh được gắn đúng tài khoản và có hạn. | Không thể dùng token không thuộc chủ thể hoặc đã hết hạn. | Khóa ngoại, digest token, expiry và cập nhật một lần có điều kiện. |
| Thư xác minh chỉ được lên lịch gửi khi dữ liệu đăng ký đã commit. | Tránh email dẫn tới tài khoản/token không tồn tại. | Transactional outbox hoặc cơ chế có tính chất tương đương. |
| Retry của cùng yêu cầu không tạo nhiều tài khoản. | Chịu được mất phản hồi HTTP, timeout, yêu cầu đồng thời. | UNIQUE constraint, idempotency key và quy trình giải quyết xung đột. |
| Lỗi trước commit không để lại dữ liệu dở dang. | Giữ trạng thái nhất quán. | Rollback transaction. |

**Lưu ý:** Một bản ghi pending có thể đã lưu password hash nhưng **chưa được đăng nhập** cho tới khi hoàn tất điều kiện xác minh email và các kiểm tra tài khoản. Điều kiện kích hoạt/đăng nhập phải được cưỡng chế ở backend, không chỉ ở giao diện.

## 3. Đặt ranh giới transaction ở đâu?

Một thiết kế sai thường mở transaction từ đầu request, rồi gọi Argon2id, gửi email và chờ các dịch vụ bên ngoài **trong transaction**. Điều đó giữ kết nối database và khóa dữ liệu lâu hơn cần thiết.

Đối với password hashing, chi phí CPU và RAM là **chủ ý bảo mật**: Argon2id có thể dùng hàng chục MiB RAM và mất thời gian đáng kể cho mỗi phép hash. Cần bảo vệ khả năng chống dò đoán ngoại tuyến nhưng không nên kéo dài transaction chỉ để chờ phép hash.

Luồng phù hợp cho nhiều kiến trúc:

~~~mermaid
flowchart TD
    A["Nhận yêu cầu đăng ký qua HTTPS"] --> B["Rate limit, giới hạn input, validate"]
    B --> C["Tạo Argon2id hash với salt ngẫu nhiên"]
    C --> D["Tạo token xác minh ngẫu nhiên + digest"]
    D --> E["BEGIN transaction DB"]
    E --> F["INSERT user trạng thái pending"]
    F --> G["INSERT password credential"]
    G --> H["INSERT verification token"]
    H --> I["INSERT outbox event"]
    I --> J{"Mọi ràng buộc và ghi đều thành công?"}
    J -- "Không" --> K["ROLLBACK; xử lý lỗi"]
    J -- "Có" --> L["COMMIT"]
    L --> M["Trả response trung tính"]
    L --> N["Worker đọc outbox và gửi email sau commit"]
~~~

**Nguyên tắc thực thi:**

- **Trước transaction:** validate đầu vào, giới hạn tốc độ, kiểm tra mật khẩu đã lộ/quá yếu nếu chính sách yêu cầu, hash mật khẩu và tạo token bằng CSPRNG. Không mở transaction trong thời gian chạy password hashing tốn tài nguyên.
- **Trong transaction:** chỉ ghi dữ liệu **cần nhất quán** và event outbox; dựa vào constraint để chống race. Giữ transaction ngắn.
- **Sau commit:** worker gửi email/SMS. Nếu gửi thất bại, retry theo chính sách mà **không rollback tài khoản đã commit**.
- **Khi lỗi:** rollback nếu transaction chưa commit. Nếu commit đã xảy ra nhưng HTTP response bị mất, retry phải nhận diện đã xử lý thay vì tạo thêm tài khoản.

Có hệ thống cần kiểm tra dữ liệu đã tồn tại trước khi chạy Argon2id để giảm chi phí. Việc kiểm tra sớm có thể giúp tối ưu, nhưng **không thay thế UNIQUE constraint** vì hai yêu cầu đồng thời có thể cùng nhìn thấy tài khoản chưa tồn tại. Hơn nữa, thông báo/đường chạy khác biệt có thể gây **account enumeration**.

## 4. Password hashing và tính nguyên tử của đăng ký

Password hash nên được tạo **trước lúc bắt đầu ghi transaction**, bằng thư viện đáng tin cậy. Ví dụ Python với thư viện argon2-cffi:

~~~python
from argon2 import PasswordHasher, Type

password_hasher = PasswordHasher(
    time_cost=3,
    memory_cost=65536,  # KiB = 64 MiB; cấu hình minh họa
    parallelism=1,
    salt_len=16,
    hash_len=32,
    type=Type.ID,
)

def create_registration_hash(password: str) -> str:
    # Mỗi lần hash sinh một salt mới; giá trị PHC chứa tham số và salt.
    return password_hasher.hash(password)
~~~

Giá trị thời gian/bộ nhớ phải được **benchmark** theo lưu lượng, tải đồng thời và hạ tầng đích; không nên copy các tham số minh họa như một chuẩn bảo mật vĩnh viễn.

Chỉ lưu **encoded hash**, tuyệt đối không lưu mật khẩu bản rõ trong database, audit log, outbox, telemetry hay thông báo lỗi. Không mã hóa đối xứng mật khẩu để “có thể giải mã sau này”; password hashing là một chiều và luồng đăng nhập dùng API **verify** với salt/cost đã lưu.

| Sai lầm | Vấn đề | Cách làm đúng |
| --- | --- | --- |
| Hash bằng SHA-256 rồi lưu. | Hàm hash quá nhanh trước đoán mật khẩu ngoại tuyến. | Dùng Argon2id hoặc password hashing chuyên dụng có salt/cost. |
| Dùng một salt chung cho toàn hệ thống. | Hai người dùng chung mật khẩu có thể cho kết quả dễ liên hệ; giảm lợi ích của salt. | Để thư viện tạo salt riêng mỗi hash. |
| Gọi Argon2id trong transaction dài, chờ cả email. | Tăng thời gian giữ kết nối/khóa và nguy cơ quá tải. | Hash trước transaction, ghi atomically, gửi email sau commit. |
| Trả mật khẩu hoặc hash trong response. | Làm lộ bí mật hoặc dữ liệu xác thực. | Chỉ trả kết quả chung và ID/quy trình khi chính sách cho phép. |
| Nếu transaction lỗi thì fallback lưu password plaintext để “không mất đăng ký”. | Tạo lỗ hổng nghiêm trọng. | Rollback và trả lỗi có kiểm soát, không hạ cấp lưu trữ. |

Hash được tạo trước transaction mà transaction sau đó rollback **không tạo ra bản ghi dở dang**: dữ liệu hash chỉ ở bộ nhớ tạm của request, không còn được sử dụng. Có thể tốn một phép tính không cần thiết khi xảy ra trùng email; đó là đánh đổi cần kiểm soát bằng rate limiting và giới hạn số tác vụ hash đồng thời.

## 5. Schema minh họa: user, credential, verification token và outbox

Một cách tổ chức trong PostgreSQL có thể gồm các bảng và constraint dưới đây. Đây là **schema minh họa**, cần bổ sung chính sách retention, phân quyền và indexing phù hợp ứng dụng cụ thể.

~~~sql
CREATE TABLE users (
    id UUID PRIMARY KEY,
    email_display TEXT NOT NULL,
    email_key TEXT NOT NULL UNIQUE,
    status TEXT NOT NULL CHECK (
        status IN ('pending_email', 'active', 'disabled')
    ),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE password_credentials (
    user_id UUID PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,
    scheme TEXT NOT NULL CHECK (scheme IN ('argon2id')),
    encoded_hash TEXT NOT NULL,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE email_verification_tokens (
    id UUID PRIMARY KEY,
    user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    token_digest BYTEA NOT NULL UNIQUE,
    expires_at TIMESTAMPTZ NOT NULL,
    consumed_at TIMESTAMPTZ NULL
);

CREATE TABLE outbox_events (
    id UUID PRIMARY KEY,
    event_type TEXT NOT NULL,
    aggregate_id UUID NOT NULL,
    payload_ciphertext BYTEA NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    delivered_at TIMESTAMPTZ NULL,
    attempt_count INTEGER NOT NULL DEFAULT 0
);
~~~

Giải thích:

- **email_key** là khóa duy nhất dùng theo **chính sách chuẩn hóa định danh của sản phẩm**. Không tự động giả định mọi phần địa chỉ email đều có thể lowercase hay loại bỏ dấu chấm giống nhau ở mọi nhà cung cấp. Chuẩn hóa phải nhất quán ở đăng ký, đăng nhập và cập nhật email.
- **password_credentials** có khóa chính là user_id để ngăn nhiều bản ghi credential password cho cùng tài khoản. Mọi đường chuyển trạng thái sang active phải kiểm tra credential cần thiết tồn tại.
- **token_digest** có thể là SHA-256 của token ngẫu nhiên **đủ entropy** (chẳng hạn 32 byte lấy từ CSPRNG). Token ngẫu nhiên khác mật khẩu con người: SHA-256 phù hợp cho việc tra cứu token entropy cao theo thiết kế này, nhưng **không dùng SHA-256 cho password hashing**.
- **outbox_events** nằm cùng database transaction với user/credential/token. Payload chứa đường dẫn/token xác minh phải được **mã hóa bằng cơ chế có xác thực (AEAD) với khóa quản lý ngoài DB**, hoặc được xử lý bằng kiến trúc tương đương không làm lộ raw token. Tránh lưu raw token trong log và outbox dạng rõ vì có thể tạo một đường chiếm quyền tài khoản khi DB bị đọc.
- UNIQUE, FOREIGN KEY, CHECK tạo hàng rào **ở database**; validate tại ứng dụng cần bổ sung nhưng không thay thế constraint.

**Giới hạn ranh giới bảo mật:** Dữ liệu đã commit vẫn cần bảo vệ bằng quyền DB, mã hóa backup, secret manager và audit truy cập. Transaction chỉ bảo đảm **tính nhất quán thao tác ghi**, không tự làm password hash khó bị dò đoán hoặc email/token bí mật hơn.

## 6. Transaction ghi dữ liệu: ví dụ SQL và Python pseudocode

Giả sử backend đã hoàn tất kiểm tra chính sách đăng ký, đã tạo:

- id của user, token ID, event ID ngẫu nhiên/UUID hợp lệ;
- password_hash bằng Argon2id, **không** phải password bản rõ;
- raw verification token ngẫu nhiên từ CSPRNG, cùng SHA-256 digest của token;
- encrypted_outbox_payload được mã hóa bảo mật bằng dịch vụ khóa ngoài database để worker giải mã và gửi thư.

Một transaction minh họa:

~~~sql
BEGIN;

INSERT INTO users (id, email_display, email_key, status)
VALUES (:user_id, :email_display, :email_key, 'pending_email');

INSERT INTO password_credentials (user_id, scheme, encoded_hash)
VALUES (:user_id, 'argon2id', :encoded_hash);

INSERT INTO email_verification_tokens
    (id, user_id, token_digest, expires_at)
VALUES
    (:token_id, :user_id, :token_digest, :expires_at);

INSERT INTO outbox_events
    (id, event_type, aggregate_id, payload_ciphertext)
VALUES
    (:event_id, 'registration_email_verification', :user_id,
     :encrypted_outbox_payload);

COMMIT;
~~~

Nếu **bất kỳ** INSERT nào lỗi, chương trình phải **ROLLBACK** toàn transaction. Với trình điều khiển database có transaction manager, hãy dùng cơ chế commit/rollback tự động thay vì cố tiếp tục sử dụng transaction đã bị lỗi.

**Pseudocode Python** mô tả thứ tự thao tác:

~~~python
def register_account(request, db, secret_service):
    enforce_rate_limit(request)
    email_key = canonicalize_email_per_product_policy(request.email)
    validate_registration_input(request)
    validate_password_policy(request.password)

    # Chưa mở DB transaction: Argon2id dùng CPU/RAM đáng kể.
    encoded_hash = password_hasher.hash(request.password)

    raw_token = secure_random_token_256_bits()
    token_digest = sha256(raw_token)
    encrypted_payload = secret_service.encrypt_for_outbox(
        recipient=request.email, verification_token=raw_token
    )

    user_id, token_id, event_id = secure_new_ids()

    try:
        with db.transaction() as tx:
            tx.insert_user(user_id, request.email, email_key, "pending_email")
            tx.insert_password_credential(user_id, "argon2id", encoded_hash)
            tx.insert_verification_token(token_id, user_id, token_digest)
            tx.insert_outbox_event(event_id, user_id, encrypted_payload)
            # Commit ở đây nếu tất cả câu lệnh hợp lệ.
    except UniqueConstraintViolation:
        return generic_registration_response()
    except TransientDatabaseError:
        # Không tự retry không giới hạn; xử lý theo idempotency policy.
        raise RegistrationTemporarilyUnavailable()

    return generic_registration_response()
~~~

Đây là **pseudocode minh họa**, không phải chương trình có thể chạy độc lập. Các tên như secure_random_token_256_bits, sha256, secret_service và db.transaction biểu diễn API cần được triển khai bởi thư viện/hạ tầng tin cậy.

**Điểm quan trọng:** Việc mã hóa payload và tạo hash diễn ra **trước transaction**, nhưng event outbox **chỉ được ghi khi transaction ghi user thành công**. Không có thao tác gửi email trực tiếp trong khối transaction.

### Tại sao không gửi email trong transaction?

Giả sử code gửi email trước, sau đó INSERT credential thất bại và ROLLBACK. Người dùng nhận một đường dẫn xác minh cho tài khoản/token không tồn tại. Hoặc SMTP gửi thành công nhưng server gặp timeout, ứng dụng retry và gửi nhiều email.

Ngược lại, nếu COMMIT rồi mới gọi SMTP trực tiếp, tiến trình có thể chết ở **khoảng giữa commit và gửi email**: tài khoản đã có nhưng không có thông tin để hệ thống biết phải gửi thông báo. **Transactional outbox** đóng khoảng trống này bằng cách ghi **ý định gửi** trong cùng transaction.

~~~text
BEGIN
  INSERT user pending
  INSERT password credential
  INSERT verification token
  INSERT outbox event
COMMIT

Sau COMMIT:
  Worker lấy outbox event -> gửi email -> ghi nhận trạng thái
~~~

**Outbox không bảo đảm email được gửi đúng một lần tuyệt đối.** Nếu worker đã gửi xong nhưng chết trước khi ghi delivered_at, lần chạy sau có thể gửi lại. Worker phải xử lý theo hướng **at-least-once**, có event ID, idempotency/deduplication khi nhà cung cấp hỗ trợ, hạn mức retry và giám sát. Token xác minh cần được thiết kế để **chỉ tiêu thụ một lần**, nên email trùng không tự biến thành quyền kích hoạt hai lần.

## 7. Chống đăng ký trùng và race condition

Hai request có thể đến cùng lúc từ cùng một email. Nếu backend chỉ:

~~~text
SELECT xem email đã tồn tại chưa
Nếu chưa có:
    INSERT user
~~~

thì cả hai request có thể cùng đọc trạng thái **chưa tồn tại** rồi đồng thời INSERT. **Kiểm tra trước** chỉ hữu ích cho trải nghiệm/hiệu năng; hàng rào cuối cùng là **UNIQUE constraint trên email_key** và xử lý lỗi constraint.

~~~mermaid
sequenceDiagram
    participant R1 as Request 1
    participant R2 as Request 2
    participant DB as Database

    R1->>DB: SELECT email_key (chưa thấy)
    R2->>DB: SELECT email_key (chưa thấy)
    R1->>DB: INSERT email_key
    R2->>DB: INSERT email_key
    DB-->>R1: COMMIT thành công
    DB-->>R2: UNIQUE violation / không thể commit
~~~

Trong thực tế, khóa/index có thể khiến request còn lại **chờ** transaction đầu tiên, rồi trả lỗi UNIQUE sau khi transaction đầu commit. Hành vi chính xác phụ thuộc DB và isolation; **không** dựa vào thứ tự cụ thể của hai thread.

Cần có hai tầng:

1. **Database invariant:** email_key UNIQUE; user ID và verification token ID có khóa chính; foreign key liên kết credential/token.
2. **API behavior:** bắt lỗi trùng để trả phản hồi trung tính, không tiết lộ tài khoản/email đã tồn tại nếu chính sách chống account enumeration yêu cầu. Nếu email đã được đăng ký, có thể hướng dẫn đăng nhập hoặc reset qua thông báo chung, nhưng không gửi dữ liệu nhạy cảm tới người không sở hữu email.

Không được **xóa tài khoản cũ** chỉ để một đăng ký mới dùng cùng email thành công, hoặc ghi đè password hash của tài khoản cũ trong đường đăng ký. Đó có thể trở thành lỗ hổng chiếm quyền tài khoản.

## 8. Idempotency và retry khi phản hồi HTTP bị mất

Tình huống khó: database **đã COMMIT thành công**, nhưng kết nối giữa server và client đứt trước khi client nhận phản hồi. Client retry cùng yêu cầu. Nếu backend coi retry như một đăng ký mới, có thể tạo token mới, gửi nhiều email hoặc báo lỗi khó hiểu.

Một cơ chế **idempotency key** cho request registration có thể giúp trả cùng trạng thái cho các lần gửi trùng:

- Client gửi một khóa ngẫu nhiên duy nhất cho **một thao tác đăng ký**, không tái sử dụng cho thao tác khác.
- Server lưu định danh khóa **theo phạm vi hợp lý** (ví dụ tenant/client và khóa), kèm fingerprint/HMAC của các thành phần không nhạy cảm và trạng thái/kết quả đã commit.
- Đặt UNIQUE trên khóa idempotency; ghi bản ghi idempotency hoặc trạng thái hoàn tất **trong cùng transaction** với user, credential và outbox.
- Khi retry, trả kết quả không chứa bí mật tương ứng nếu cùng request đã hoàn tất; nếu khóa trùng nhưng payload không tương thích, từ chối theo chính sách.
- Đặt TTL/lưu giữ phù hợp. Không lưu mật khẩu gốc để tính fingerprint, so sánh retry hoặc tái tạo response.

**Không cần phản hồi raw verification token trong API đăng ký.** Token được chuyển qua kênh xác minh theo thiết kế; idempotency chỉ cần phản ánh trạng thái đã nhận yêu cầu. Nếu tạo token mới sau khi retry, phải có chính sách giới hạn resend và vô hiệu hóa/ưu tiên token rõ ràng.

Idempotency key **không thay thế** UNIQUE email_key: hai client có thể gửi hai request với khóa khác nhau nhưng cùng email. Tương tự, UNIQUE email_key không tự bảo đảm cùng một request được xử lý theo ngữ nghĩa idempotent khi retry.

## 9. Isolation level và transaction ngắn

Các mức isolation như READ COMMITTED, REPEATABLE READ và SERIALIZABLE ảnh hưởng cách transaction quan sát dữ liệu đồng thời. Tuy nhiên, **một câu SELECT rồi INSERT trong transaction không tự đảm bảo định danh duy nhất** ở mọi mức isolation hoặc mọi database. Dùng UNIQUE constraint là cách trực tiếp và dễ kiểm chứng.

| Vấn đề | Biện pháp phù hợp |
| --- | --- |
| Hai request tạo cùng email_key | UNIQUE index + xử lý unique violation. |
| Kiểm tra tồn tại rồi tạo user | Có thể kiểm tra sớm, nhưng insert vẫn phải dựa vào constraint. |
| Deadlock, lỗi serialization hoặc mất kết nối trước commit | Rollback, retry có giới hạn với idempotency; không tự gửi email trước commit. |
| Transaction dài do password hashing | Hash/validate trước BEGIN, giữ transaction chỉ cho các ghi DB bắt buộc. |
| Cần cập nhật nhiều bảng ở cùng DB | Dùng một transaction và ràng buộc toàn vẹn. |
| Phụ thuộc dịch vụ bên ngoài | Outbox, retry hoặc saga; không giả định database transaction bao trùm dịch vụ ngoài. |

**Cảnh báo khi retry:** Nếu DB driver báo lỗi kết nối lúc COMMIT, ứng dụng đôi khi **không biết chắc commit đã thành công hay chưa**. Không mặc định rollback đã xảy ra. Retry phải dùng unique constraint/idempotency record để truy hồi trạng thái thay vì sinh thêm tài khoản.

Nếu kiến trúc dùng nhiều database hoặc một identity provider bên ngoài, không thể giả định transaction ACID của một DB sẽ bao trùm toàn bộ. Cần thiết kế **saga/compensating action** với trạng thái rõ và xử lý thất bại từng bước. Ví dụ nếu hệ thống thanh toán hoặc CRM chưa tạo hồ sơ, tài khoản có thể ở trạng thái onboarding_pending để retry/đối soát; không giả tạo một transaction xuyên dịch vụ nếu không có hạ tầng tương ứng.

## 10. Xác minh email: cập nhật nguyên tử và một lần sử dụng

Sau khi outbox worker gửi thư, người dùng mở liên kết có token. Backend phải xác minh token **thật**, còn hạn, chưa sử dụng, gắn đúng user; sau đó chuyển trạng thái user sang active.

Ví dụ token có 32 byte entropy từ CSPRNG. Có thể lưu SHA-256 digest của token để tránh lưu raw token trong bảng xác minh. Khi nhận token qua HTTPS, server tính digest ứng viên và tra cứu bản ghi theo chỉ mục. Đồng thời cần bảo vệ URL/log, hạn chế yêu cầu, dùng thời hạn hợp lý và ngăn sử dụng lại.

### Transaction xác minh minh họa

~~~sql
BEGIN;

-- Lấy và khóa token hợp lệ trong transaction.
SELECT id, user_id
FROM email_verification_tokens
WHERE token_digest = :candidate_digest
  AND consumed_at IS NULL
  AND expires_at > now()
FOR UPDATE;

-- Chỉ khi SELECT trả về đúng bản ghi hợp lệ:
UPDATE email_verification_tokens
SET consumed_at = now()
WHERE id = :token_id
  AND consumed_at IS NULL;

UPDATE users
SET status = 'active'
WHERE id = :user_id
  AND status = 'pending_email';

COMMIT;
~~~

Đoạn SQL trên **chỉ là mô tả các câu lệnh chính**. Code phải kiểm tra rằng SELECT thực sự tìm đúng token và số hàng UPDATE thỏa điều kiện; nếu không thì rollback/từ chối. Các thao tác điều kiện nên được tổ chức sao cho chỉ một request tiêu thụ token thành công; khóa hàng và transaction giúp điều phối những request đồng thời.

Không nên tự động kích hoạt mọi tài khoản khi chỉ có một token trùng/không rõ nguồn. Không kích hoạt user nếu không có credential bắt buộc, hoặc khi user đã bị khóa vì lý do khác. Mọi đường cập nhật trạng thái active đều phải áp dụng các điều kiện đó.

**Một lần sử dụng** không có nghĩa email chỉ được gửi một lần: cùng một thông báo có thể xuất hiện hai lần, nhưng hai lần nhấp token không được làm trái phép nhiều thao tác nhạy cảm.

## 11. Xử lý lỗi, rollback và quan sát vận hành

Các trường hợp cần được phân biệt:

| Sự cố | Trạng thái dữ liệu mong đợi | Hành động |
| --- | --- | --- |
| Argon2id lỗi do tài nguyên trước BEGIN | Chưa có thay đổi DB. | Trả lỗi có kiểm soát, cảnh báo/giới hạn tải, không hạ cấp thuật toán. |
| UNIQUE email_key vi phạm khi INSERT | Toàn transaction rollback. | Phản hồi đăng ký trung tính; không overwrite user cũ. |
| Ghi credential hoặc verification token lỗi | User/credential/token/outbox của transaction đều rollback. | Kiểm tra lỗi nội bộ, retry có giới hạn nếu phù hợp. |
| Ghi outbox lỗi | Transaction đăng ký rollback nếu outbox là điều kiện bắt buộc. | Không commit user mà thiếu ý định gửi xác minh. |
| Commit thành công nhưng client timeout | Dữ liệu đã có hoặc trạng thái chưa xác định với client. | Truy hồi bằng idempotency/unique key; không tạo trùng. |
| Email provider lỗi sau commit | User vẫn pending, outbox còn để retry. | Retry/backoff, giám sát, có luồng gửi lại khi token hết hạn. |
| Worker gửi email rồi chết trước khi đánh dấu delivered | Email có thể được gửi lại. | At-least-once, dedup khi được hỗ trợ, token dùng một lần. |
| Token hết hạn trước khi người dùng mở thư | User vẫn pending. | Yêu cầu tạo token mới theo luồng resend có rate limit. |
| Hai request xác minh cùng token | Tối đa một lần tiêu thụ hợp lệ. | Cập nhật trạng thái nguyên tử, xử lý lần sau như đã dùng. |

**Các metric nên theo dõi:** tỷ lệ đăng ký commit thành công, lỗi UNIQUE, rollback, deadlock/serialization retry, độ trễ Argon2id, RAM/CPU và số phép hash đồng thời, tồn đọng outbox, lỗi gửi email, tuổi event, tỷ lệ email xác minh thành công, token hết hạn và các yêu cầu resend.

Chỉ log **event ID, loại lỗi, mã trạng thái và thống kê tổng hợp** phù hợp; không log password, encoded password hash, raw verification token, đường dẫn chứa token hoặc khóa mã hóa/pepper. Phân quyền chặt cho bảng credential, token và outbox, vì lộ quyền đọc các bảng đó vẫn rất nguy hiểm.

## 12. Checklist và tình huống thực hành

Một hệ thống được giao bài toán: đăng ký bằng email và mật khẩu; tài khoản chỉ hoạt động sau xác minh email; dùng Argon2id lưu password hash; SMTP có thể bị chậm hoặc lỗi. Hai người có thể bấm đăng ký cùng lúc với một địa chỉ email.

**Thiết kế cần đạt:**

1. Mọi yêu cầu đi qua HTTPS/TLS, rate limit và validate; ứng dụng không âm thầm trim/biến đổi mật khẩu thành chuỗi khác.
2. Argon2id tạo hash với salt riêng **trước** khi mở transaction; giới hạn số phép hash chạy đồng thời theo ngân sách RAM.
3. Một DB transaction ngắn ghi **user pending + credential + verification token digest + encrypted outbox payload**; UNIQUE email_key và foreign key bảo đảm toàn vẹn.
4. Nếu bất kỳ ghi nào lỗi, rollback toàn bộ; hai request cùng email không tạo được hai tài khoản.
5. Worker gửi email sau commit với retry có kiểm soát; không kỳ vọng exactly-once delivery.
6. Link email dùng token entropy cao, hạn ngắn, một lần sử dụng; backend xác minh và kích hoạt bằng transaction, không cho pending login trước khi đủ điều kiện.
7. Khi client retry do timeout, idempotency và ràng buộc UNIQUE giúp tránh tạo trùng/nhầm trạng thái.
8. Khi login, dùng API **verify** của Argon2id với hash đã lưu; khi tham số cũ mới rehash sau xác minh, không tự so chuỗi hash với salt mới.
9. Duy trì bảo vệ phiên, MFA khi phù hợp, thông báo không tiết lộ tài khoản và log không chứa bí mật.

### Bảng kiểm thử tối thiểu

| Tình huống | Kết quả kỳ vọng |
| --- | --- |
| Dữ liệu hợp lệ, tất cả INSERT thành công | User ở pending_email, credential/token/outbox tồn tại sau commit. |
| INSERT credential lỗi | Không có user/token/outbox mồ côi. |
| INSERT outbox lỗi | Toàn transaction rollback theo chính sách đăng ký. |
| Hai request cùng email_key | Chỉ một transaction tạo được user; request còn lại được xử lý an toàn. |
| Commit thành công nhưng HTTP response thất lạc | Retry không tạo user thứ hai, không tự gửi vô hạn token mới. |
| SMTP chậm hoặc tạm ngưng | Transaction không bị giữ mở; outbox retry sau commit. |
| Worker gửi rồi crash | Có thể gửi trùng nhưng token vẫn dùng một lần. |
| Người dùng bấm token hợp lệ | Token được tiêu thụ atomically, user đủ điều kiện chuyển active. |
| Token hết hạn/đã dùng | Không được kích hoạt lại trái phép; có kênh resend hợp lệ. |
| Tài khoản còn pending thử đăng nhập | Bị xử lý theo chính sách, không cấp phiên active chỉ nhờ password đúng. |
| Nhiều request hash đồng thời | Không vượt ngân sách CPU/RAM nhờ giới hạn concurrency/rate limit. |
| Sai mật khẩu sau đăng ký | Verify thất bại, không rehash hoặc đổi credential. |

**Ghi nhớ:** Transaction trong đăng ký bảo đảm **các thay đổi database liên quan commit/rollback cùng nhau**. Password hashing Argon2id nên được thực hiện trước transaction để không giữ kết nối/khóa lâu; thao tác gửi email phải được xử lý **sau commit** qua transactional outbox hoặc cơ chế tin cậy tương đương. Kết hợp UNIQUE constraint, idempotency, token dùng một lần và giới hạn tải giúp đăng ký nhất quán ngay cả khi có race condition, retry hay lỗi hệ thống.

**Tài liệu tham khảo:** [OWASP Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html), [OWASP Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html), [OWASP Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html), [PostgreSQL — Transactions](https://www.postgresql.org/docs/current/tutorial-transactions.html), [RFC 9106 — Argon2 Memory-Hard Function](https://www.rfc-editor.org/rfc/rfc9106). Đối chiếu tài liệu chính thức của DB, thư viện password hashing và dịch vụ email khi triển khai thực tế.
