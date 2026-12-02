# Xử lý lỗi database

Đăng ký tài khoản không chỉ là nhận email, lấy mật khẩu rồi gọi một câu lệnh `INSERT`. Hệ thống phải **băm mật khẩu đúng cách**, lưu bản ghi nhất quán, xử lý xung đột khi nhiều yêu cầu cùng đăng ký, phân biệt lỗi dữ liệu với lỗi hạ tầng và tránh tiết lộ tài khoản có tồn tại hay không. Đặc biệt, khi một câu lệnh ghi bị timeout, ứng dụng không phải lúc nào cũng biết giao dịch **đã được commit hay chưa**.

Bài **“Xử lý lỗi database”** thuộc chương **Đăng ký tài khoản** của module `SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING`. Trọng tâm là thiết kế đường ghi tài khoản an toàn trước lỗi cơ sở dữ liệu, trong khi vẫn tuân thủ mục tiêu toàn module: lưu và xác minh mật khẩu bằng Argon2id hoặc password KDF phù hợp, sử dụng salt riêng, chọn chi phí tính toán theo tải, hỗ trợ nâng cấp hash và bảo vệ luồng đăng nhập.

> **Nguyên tắc:** Nếu không chắc bản ghi đăng ký đã được lưu chính xác và trạng thái tài khoản đã hợp lệ, hệ thống **không được tự coi đăng ký thành công hoặc cấp phiên đăng nhập**. Mọi lỗi cần được phân loại đủ chính xác trong nội bộ, nhưng phản hồi công khai phải hạn chế khả năng **liệt kê tài khoản** và không lộ thông tin nhạy cảm.

## 1. Một lượt đăng ký gồm những bước nào?

Một luồng đăng ký phổ biến cần thực hiện:

1. Nhận request qua **TLS**; giới hạn kích thước, kiểm tra định dạng và tốc độ gửi yêu cầu.
2. Chuẩn hóa định danh đăng nhập theo **chính sách sản phẩm đã xác định**; ví dụ quy tắc so sánh email phải nhất quán giữa đăng ký, đăng nhập và truy vấn DB.
3. Đánh giá mật khẩu theo chính sách: hỗ trợ mật khẩu/passphrase đủ dài, không âm thầm cắt ngắn, xem xét từ chối mật khẩu đã bị lộ nếu có cơ chế phù hợp.
4. Tạo **encoded password hash** bằng thư viện chuyên dụng, với salt ngẫu nhiên mới và work factor đã benchmark.
5. Ghi tài khoản ở trạng thái thích hợp (ví dụ `PENDING_VERIFICATION`) bằng một **giao dịch database**, dựa vào ràng buộc duy nhất thực sự ở DB.
6. Ghi nhận công việc xác minh email hoặc bước kích hoạt trong cùng ranh giới nhất quán khi cần; chỉ gửi tác vụ ra bên ngoài sau khi giao dịch đã commit.
7. Trả kết quả công khai phù hợp, đồng thời ghi metric/sự kiện kỹ thuật **không chứa mật khẩu, hash, token hoặc dữ liệu định danh không cần thiết**.

```mermaid
flowchart TD
    A[POST đăng ký qua TLS] --> B[Kiểm tra kích thước, cú pháp, limiter]
    B --> C[Chuẩn hóa login theo chính sách]
    C --> D[Argon2id hash mật khẩu với salt mới]
    D --> E[Bắt đầu giao dịch DB]
    E --> F[INSERT tài khoản PENDING]
    F --> G[INSERT sự kiện outbox nếu cần]
    G --> H{COMMIT thành công?}
    H -->|Có| I[Phản hồi tiếp nhận phù hợp]
    H -->|Không| J[Phân loại lỗi và trạng thái commit]
    J --> K[Rollback hoặc đối soát, không tự cấp phiên]
    I --> L[Worker xử lý sự kiện sau commit]
```

**Password hashing là phép một chiều, không phải mã hóa để giải ngược.** Database chỉ cần giữ **chuỗi hash tự mô tả** gồm thuật toán, tham số, salt và kết quả; không lưu mật khẩu bản rõ để “dùng lại khi ghi DB lỗi”. Với Argon2id, thư viện cấp cao thường sinh salt và mã hóa chuỗi PHC. Với scrypt/PBKDF2 dùng API cấp thấp, ứng dụng phải giữ đủ metadata và định dạng có phiên bản.

### 1.1. Điểm nào có thể thất bại?

| Bước | Ví dụ thất bại | Đây có phải lỗi database? | Nguyên tắc phản ứng |
| --- | --- | --- | --- |
| Kiểm tra request | Email sai định dạng, payload quá lớn | Không | Từ chối sớm, không thực hiện KDF nặng |
| Password hashing | Argon2id không cấp phát được bộ nhớ | Không, nhưng chặn đường ghi | Không ghi tài khoản với mật khẩu bản rõ/hash yếu |
| Lấy kết nối DB | Hết connection pool, database không khả dụng | Có | Trả lỗi dịch vụ phù hợp, giới hạn retry và tải |
| Ghi bản ghi | Trùng định danh, vi phạm constraint | Có | Phân loại constraint, không ghi đè tài khoản cũ |
| Thực thi transaction | Deadlock hoặc serialization failure | Có | Rollback và cân nhắc retry **toàn bộ transaction** |
| Commit | Timeout hoặc đứt kết nối tại thời điểm nhạy cảm | Có | **Đối soát**, không mặc định commit thất bại |
| Gửi email xác minh | Nhà cung cấp email lỗi sau khi commit | Không trực tiếp | Không rollback tùy ý bản ghi đã commit; dùng outbox/retry riêng |

## 2. Những loại lỗi database phải phân biệt

Không nên dùng một nhánh `except DatabaseError: return "Email đã tồn tại"`. Lỗi DB có nhiều nguồn khác nhau; một số là xung đột nghiệp vụ dự kiến, số khác báo hiệu sự cố dịch vụ hoặc lỗi lập trình.

| Nhóm lỗi | Tín hiệu ví dụ | Hành động nội bộ | Có được ghi đè tài khoản? |
| --- | --- | --- | --- |
| **Trùng unique key** | PostgreSQL SQLSTATE `23505` (`unique_violation`) | Xác định **đúng constraint**; phản hồi theo chính sách chống enumeration | **Không** |
| **Vi phạm dữ liệu** | `NOT NULL`, `CHECK`, khóa ngoại không hợp lệ | Điều tra sai lệch schema/mapping hoặc validate | Không |
| **DB/connection không khả dụng** | Kết nối thất bại, pool timeout, mất mạng | Fail closed, cảnh báo vận hành, retry có giới hạn | Không |
| **Serialization failure** | PostgreSQL `40001` | Rollback và có thể retry toàn bộ đơn vị công việc | Không |
| **Deadlock** | PostgreSQL `40P01` | Rollback, xem thứ tự lock và retry giới hạn | Không |
| **Query/transaction timeout** | Không nhận phản hồi đúng hạn | Xác định giai đoạn lỗi; nếu commit có thể đã xảy ra thì đối soát | Không |
| **Hết dung lượng/quota** | Không thể mở rộng bảng hoặc WAL | Bảo vệ dịch vụ, cảnh báo, khôi phục tài nguyên | Không |
| **Schema/ORM không tương thích** | Cột password hash quá ngắn, migration thiếu | Sửa nguyên nhân, không hạ thuật toán để “cho vừa cột” | Không |

Các mã SQLSTATE trên là **ví dụ của PostgreSQL**, không phải mã chung cho MySQL, SQLite hay mọi driver. Khi dùng ORM hoặc thư viện khác, cần ánh xạ theo **hợp đồng API và mã lỗi có cấu trúc**, không dựa vào so khớp chuỗi tiếng Anh trong thông báo lỗi.

### 2.1. Một lỗi unique không phải lúc nào cũng là “email trùng”

Một bảng có thể có nhiều unique constraint: định danh đăng nhập, mã yêu cầu idempotency, ID tài khoản hoặc khóa của sự kiện outbox. Chỉ khi driver xác định **đúng constraint định danh đăng nhập** mới nên coi đó là tình huống trùng login. Vi phạm unique ở khóa khác có thể là lỗi dữ liệu hoặc một lần replay cần đối soát riêng.

### 2.2. Lỗi dữ liệu khác lỗi tạm thời

**Lỗi dữ liệu ổn định** như thiếu field bắt buộc hoặc sai phiên bản schema thường không tự hết sau vài mili giây. Retry vô hạn chỉ làm tăng tải DB. **Lỗi tạm thời** như deadlock, serialization conflict hoặc gián đoạn kết nối có thể hết sau khi retry, nhưng vẫn phải có giới hạn và cơ chế chống ghi trùng.

**Không coi tất cả lỗi 5xx là do người dùng.** Người đăng ký không nên bị bắt đặt mật khẩu mới chỉ vì DB tạm mất kết nối hoặc một transaction bị rollback.

## 3. Chống đăng ký trùng: DB constraint là nguồn bảo đảm cuối cùng

Một lỗi thiết kế phổ biến:

```text
Request A: SELECT email tồn tại? -> không
Request B: SELECT email tồn tại? -> không
Request A: INSERT tài khoản       -> thành công
Request B: INSERT tài khoản       -> cũng thử ghi
```

Hai request có thể đồng thời vượt qua câu lệnh kiểm tra `SELECT`. Nếu chỉ kiểm tra trước rồi tin rằng email duy nhất, hai tài khoản trùng có thể được tạo khi không có constraint. Nếu DB có **unique constraint**, chỉ một giao dịch được phép tạo bản ghi có cùng khóa đăng nhập.

**Thiết kế cần cả hai tầng:**

- **Kiểm tra ứng dụng** giúp phản hồi sớm và giảm công việc không cần thiết, nhưng chỉ là tối ưu; không bảo đảm tránh race.
- **Ràng buộc duy nhất trong database** bảo đảm tính nhất quán tại điểm ghi cuối cùng, kể cả khi nhiều instance ứng dụng cùng hoạt động.

Khi va chạm, transaction thất bại hoặc nhánh insert không tạo hàng mới theo cú pháp đã chọn. Ứng dụng **không được** tự thay hash của tài khoản cũ bằng hash của người mới gửi cùng email; điều đó có thể trở thành hành vi **chiếm tài khoản**.

### 3.1. Chuẩn hóa khóa đăng nhập phải có chính sách

Đối với email, các thay đổi như `trim` khoảng trắng thừa ở phần nhập liệu, xử lý case của domain hoặc quy tắc Unicode cần được quyết định nhất quán. **Không áp dụng mù quáng quy tắc riêng của một nhà cung cấp** (ví dụ xóa dấu chấm hay bỏ phần sau dấu cộng trong local-part) cho mọi email. Những biến đổi quá rộng có thể gộp các địa chỉ khác nhau vào một tài khoản.

Nên lưu một **`login_key` được xác định rõ** để tra cứu/đặt unique constraint và, nếu cần, địa chỉ liên hệ dùng để gửi email ở trường riêng. Chính sách chuẩn hóa phải nhất quán giữa tạo tài khoản, xác minh email, đăng nhập và khôi phục.

### 3.2. Trả lời thế nào khi định danh đã tồn tại?

Với luồng đăng ký dựa vào email, việc trả `409 Email đã đăng ký` cho bất kỳ ai nhập địa chỉ có thể trở thành **kênh liệt kê tài khoản**. Một thiết kế thường dùng phản hồi chung như:

> “Nếu yêu cầu phù hợp, chúng tôi sẽ gửi hướng dẫn tiếp theo qua địa chỉ đã cung cấp.”

Có thể dùng phản hồi **202 Accepted** hoặc màn hình tiếp nhận chung sau khi kiểm tra cú pháp cơ bản, không khẳng định email thực sự đã được tạo hay gửi. Hệ thống nội bộ vẫn phân biệt **tạo mới**, **trùng login**, **replay** và **lỗi DB** để giám sát. Nếu sản phẩm chọn thông báo cụ thể hơn, cần có đánh giá mô hình đe dọa và kiểm soát chống enumeration tương ứng.

## 4. Giao dịch và rollback: một tài khoản không được “tạo một nửa”

Trong nhiều sản phẩm, việc đăng ký gồm nhiều thao tác ghi:

- Tạo bản ghi tài khoản với encoded password hash.
- Ghi trạng thái `PENDING_VERIFICATION`.
- Tạo dữ liệu phục vụ bước xác minh hoặc bản ghi outbox cho tác vụ bất đồng bộ.
- Ghi các quan hệ/thuộc tính bắt buộc đã được thiết kế.

Nếu bước đầu ghi thành công nhưng bước sau thất bại và không dùng transaction, DB có thể chứa **tài khoản dở dang**: đã chiếm email nhưng thiếu bước xác minh, thiếu trạng thái hoặc thiếu thông tin bắt buộc.

### 4.1. Transaction bảo đảm những gì?

Một **giao dịch** cho phép nhiều thao tác DB liên quan được commit cùng nhau hoặc rollback cùng nhau trong phạm vi bảo đảm của hệ quản trị và cơ chế triển khai. Ví dụ:

```sql
BEGIN;

INSERT INTO accounts (
    account_id, login_key, contact_email, password_hash,
    registration_id, status
) VALUES (
    :account_id, :login_key, :contact_email, :encoded_hash,
    :registration_id, 'PENDING_VERIFICATION'
);

INSERT INTO registration_outbox (
    event_id, account_id, event_type
) VALUES (
    :event_id, :account_id, 'registration.created'
);

COMMIT;
```

Đây là **pseudocode SQL** dùng tham số có tên để giải thích luồng; cú pháp placeholder và cách bind thực tế tùy driver. Không nối chuỗi SQL từ email hoặc mật khẩu.

Nếu `INSERT` outbox thất bại trước commit, toàn bộ transaction phải rollback; không để account ở trạng thái không thể tiếp tục xác minh chỉ vì sự kiện bị mất. Nếu transaction commit thành công, **worker outbox** mới thực hiện gửi email theo quy trình riêng.

### 4.2. Transaction DB không bao trùm dịch vụ email

`COMMIT` ở database không tự động “commit” được một lời gọi HTTP tới nhà cung cấp email. Nếu gửi email **trước khi commit**, người nhận có thể nhận đường dẫn xác minh tài khoản chưa tồn tại. Nếu commit trước rồi gửi email trực tiếp và tiến trình chết giữa hai bước, tài khoản có thể được tạo nhưng email không được gửi.

**Transactional outbox** là một phương án: ghi **account + outbox event** trong cùng transaction; sau commit, worker đọc event, tạo/gửi nội dung xác minh theo thiết kế và đánh dấu đã xử lý. Worker cần chấp nhận việc **có thể xử lý lặp**, nên khâu phát hành token/email phải có chiến lược idempotency và quản lý retry.

Outbox **không bảo đảm gửi email đúng một lần** trong mọi tình huống. Token xác minh là bí mật ngắn hạn: không đặt vào log hoặc event payload không được bảo vệ; nếu phải lưu dữ liệu nhạy cảm, cần giới hạn quyền truy cập, thời hạn lưu và phương án bảo vệ tương ứng. Không có lý do đưa **mật khẩu hoặc encoded password hash** vào nội dung email/event.

### 4.3. Tạo hash trước hay trong transaction?

Tính Argon2id có thể tốn nhiều RAM và thời gian. Với một số luồng đăng ký, nên **kiểm tra request/limiter trước**, sau đó tạo hash **trước khi bắt đầu transaction ghi ngắn** để tránh giữ khóa DB trong thời gian KDF chạy.

Tuy nhiên, hash sớm làm phát sinh công việc CPU/RAM ngay cả cho yêu cầu sau này gặp xung đột unique. Phải benchmark, hạn chế số phép hashing đồng thời và cân nhắc kiểm tra rẻ tiền trước đó. **Không giảm độ mạnh hash theo tải** hoặc dùng SHA-256 thuần như đường dự phòng khi Argon2id hết RAM.

## 5. Lược đồ lưu trữ minh họa

Ví dụ dưới đây dùng PostgreSQL để biểu diễn ràng buộc. Đây là **lược đồ tối giản phục vụ học tập**, chưa gồm toàn bộ quản lý người dùng, xác minh email, chính sách retention hoặc audit thực tế.

```sql
CREATE TABLE accounts (
    account_id       UUID PRIMARY KEY,
    login_key        TEXT NOT NULL,
    contact_email    TEXT NOT NULL,
    password_hash    TEXT NOT NULL,
    registration_id  UUID NOT NULL,
    status           TEXT NOT NULL
                     CHECK (status IN ('PENDING_VERIFICATION', 'ACTIVE')),
    created_at       TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT accounts_login_key_uq UNIQUE (login_key),
    CONSTRAINT accounts_registration_id_uq UNIQUE (registration_id)
);

CREATE TABLE registration_outbox (
    event_id      UUID PRIMARY KEY,
    account_id    UUID NOT NULL REFERENCES accounts (account_id),
    event_type    TEXT NOT NULL,
    created_at    TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    processed_at  TIMESTAMPTZ
);
```

Điểm cần lưu ý:

1. `password_hash TEXT` phải đủ chứa **toàn bộ encoded hash** (ví dụ PHC Argon2id), không cắt chuỗi về 32 hoặc 60 ký tự theo một thuật toán cũ. Kiểu dữ liệu và giới hạn thực tế vẫn cần được xác nhận trong schema/ORM.
2. `login_key` chịu unique constraint; đừng dựa vào `SELECT` kiểm tra trước làm lớp bảo vệ cuối.
3. `registration_id` đại diện cho một **ý định đăng ký** trong thiết kế idempotency, không phải mã xác minh email hoặc token phiên.
4. Trạng thái `PENDING_VERIFICATION` không được tự coi là `ACTIVE` hoặc được cấp phiên đầy đủ trước khi hoàn tất xác minh/chính sách.
5. Outbox chỉ chứa tham chiếu đến account và loại sự kiện; luồng phát hành token xác minh phải có kiểm soát riêng.
6. Quyền DB của ứng dụng nên tuân thủ **least privilege**; quản trị schema/migration bằng tài khoản/tiến trình có quyền phù hợp, không cấp mọi quyền quản trị cho endpoint đăng ký.

## 6. Thực hành Python: phân loại lỗi khi ghi tài khoản

Ví dụ dùng `argon2-cffi` để băm mật khẩu và `psycopg` (psycopg 3) để làm việc với PostgreSQL. Có thể cài thư viện trong môi trường thử nghiệm:

```bash
python -m pip install argon2-cffi "psycopg[binary]"
```

Đoạn code tách **tạo hash** và **giao dịch ghi**; mọi tham số cost chỉ mang tính minh họa và cần benchmark trong hệ thống thực. Kết nối truyền vào giả định là kết nối được quản lý với ranh giới transaction rõ (ví dụ `autocommit=True` bên ngoài đơn vị công việc và dùng `conn.transaction()` để mở transaction tường minh). Nếu đã có transaction ngoài, hành vi savepoint/commit phải theo thiết kế của tầng repository.

### 6.1. Băm mật khẩu và giữ nguyên encoded hash

```python
from argon2 import PasswordHasher
from argon2.low_level import Type


hasher = PasswordHasher(
    type=Type.ID,
    memory_cost=65536,  # KiB = 64 MiB mỗi phép băm, chỉ minh họa
    time_cost=3,
    parallelism=1,
    salt_len=16,
)


def prepare_password_hash(password: str) -> str:
    # Không ghi password, kết quả hash hoặc biến cục bộ vào log.
    # Mỗi lần hash sẽ sinh salt riêng và trả encoded PHC string.
    return hasher.hash(password)
```

Không được thử lại thất bại hashing bằng cách tạo `MD5(password)`, `SHA256(password)` hoặc một cấu hình Argon2id yếu hơn. Nếu KDF không có tài nguyên để hoàn tất, **không ghi account** và báo lỗi khả dụng cho hệ thống vận hành. Nếu lỗi xảy ra do dữ liệu đầu vào không hợp lệ, phân biệt với lỗi tài nguyên ở tầng dịch vụ trước khi ghi DB.

### 6.2. Repository có trạng thái lỗi tường minh

```python
from enum import Enum, auto
from uuid import UUID, uuid4

import psycopg
from psycopg import errors


class StoreStatus(Enum):
    CREATED = auto()
    LOGIN_CONFLICT = auto()
    REPLAY_NEEDS_RECONCILIATION = auto()
    RETRYABLE_TRANSACTION = auto()
    COMMIT_OUTCOME_UNKNOWN = auto()
    STORAGE_FAILURE = auto()


def store_pending_registration(
    conn: psycopg.Connection,
    *,
    login_key: str,
    contact_email: str,
    encoded_hash: str,
    registration_id: UUID,
) -> StoreStatus:
    # Ví dụ giả định conn có ranh giới transaction riêng và rõ ràng.
    account_id = uuid4()
    event_id = uuid4()

    try:
        with conn.transaction():
            conn.execute(
                """
                INSERT INTO accounts (
                    account_id, login_key, contact_email,
                    password_hash, registration_id, status
                ) VALUES (%s, %s, %s, %s, %s, 'PENDING_VERIFICATION')
                """,
                (account_id, login_key, contact_email,
                 encoded_hash, registration_id),
            )
            conn.execute(
                """
                INSERT INTO registration_outbox (
                    event_id, account_id, event_type
                ) VALUES (%s, %s, 'registration.created')
                """,
                (event_id, account_id),
            )
        return StoreStatus.CREATED

    except errors.UniqueViolation as exc:
        # Phân loại bằng tên CONSTRAINT đã biết, không dựa vào
        # thông điệp lỗi tùy driver hoặc văn bản do DB trả về.
        constraint = getattr(exc.diag, "constraint_name", None)
        if constraint == "accounts_login_key_uq":
            return StoreStatus.LOGIN_CONFLICT
        if constraint == "accounts_registration_id_uq":
            return StoreStatus.REPLAY_NEEDS_RECONCILIATION
        return StoreStatus.STORAGE_FAILURE

    except (errors.SerializationFailure, errors.DeadlockDetected):
        # Có thể retry NGUYÊN transaction với số lần giới hạn.
        return StoreStatus.RETRYABLE_TRANSACTION

    except (psycopg.OperationalError, psycopg.InterfaceError):
        # Mất kết nối/timeout có thể xảy ra quanh COMMIT.
        # Không khẳng định transaction chưa được commit.
        return StoreStatus.COMMIT_OUTCOME_UNKNOWN

    except psycopg.DatabaseError:
        # Lỗi dữ liệu khác, schema hoặc DB; điều tra nội bộ.
        return StoreStatus.STORAGE_FAILURE
```

Mọi nhánh xử lý lỗi ở ví dụ chỉ trả **mã trạng thái an toàn**. Chúng **không tự log** chuỗi SQL có tham số, `password`, `encoded_hash` hay toàn bộ đối tượng exception. Tầng gọi phải tạo correlation ID riêng để giám sát. Vì đoạn code chỉ phân loại lỗi, nó chưa phải endpoint sản xuất hoàn chỉnh: vẫn cần chuẩn hóa `login_key`, validate `contact_email`, quản lý pool, retry, idempotency, khóa phiên và chính sách kích hoạt.

**Lưu ý về lỗi commit:** tên `COMMIT_OUTCOME_UNKNOWN` biểu diễn cách xử lý **bảo thủ** đối với lỗi kết nối. Không phải mọi lỗi `OperationalError` đều xảy ra sau khi gửi COMMIT; có lỗi xảy ra trước khi DB nhận bất kỳ lệnh nào. Nhưng nếu không có bằng chứng giao dịch chắc chắn đã rollback, tầng nghiệp vụ không nên đoán trạng thái chỉ dựa vào tên exception.

### 6.3. Ánh xạ kết quả lưu vào luồng đăng ký

```text
CREATED:
  Có bản ghi PENDING + outbox đã commit.
  Không mặc định cấp session ACTIVE.
  Trả thông báo tiếp nhận an toàn.

LOGIN_CONFLICT:
  Không thay đổi mật khẩu/hash của account hiện có.
  Dùng phản hồi chung để tránh liệt kê tài khoản.

REPLAY_NEEDS_RECONCILIATION:
  Đối soát registration_id và yêu cầu gốc; không tự
  xem đây là đăng ký mới hoặc trả thành công ngay.

RETRYABLE_TRANSACTION:
  Có thể retry toàn bộ đơn vị công việc với giới hạn;
  không gửi email và không tạo side effect ngoại vi trước commit.

COMMIT_OUTCOME_UNKNOWN:
  Không khẳng định đã ghi / chưa ghi.
  Đối soát bằng idempotency key hoặc trạng thái dữ liệu
  có thể xác minh; không thử INSERT với khóa mới mù quáng.

STORAGE_FAILURE:
  Không cấp phiên; ghi mã sự kiện/metric và điều tra.
```

## 7. Khi timeout xảy ra đúng lúc COMMIT

Đây là tình huống dễ tạo bug nghiêm trọng:

```text
Ứng dụng             Database
    |                    |
    | INSERT account     |
    |------------------->|
    | INSERT outbox      |
    |------------------->|
    | COMMIT             |
    |------------------->|
    |                    | ghi bền và commit thành công
    |   X mất kết nối    |
    |<-- không có ACK ---|
    |
    | Ứng dụng không biết kết quả cuối cùng
```

Nếu ứng dụng trả lỗi rồi **lập tức thử lại với một `registration_id` hoàn toàn mới**, nó có thể đụng unique email hoặc gây tác dụng phụ lặp. Nếu trả `CREATED` ngay khi mất kết nối thì cũng sai, vì transaction có thể chưa commit.

### 7.1. Idempotency key là gì?

**Idempotency key** là một định danh cho **cùng ý định đăng ký**, giúp một yêu cầu gửi lại không vô tình tạo thêm bản ghi hoặc kích hoạt side effect độc lập. Trong ví dụ schema, `registration_id` có ràng buộc unique để hỗ trợ đối soát.

Một thiết kế cần:

- Sinh khóa có độ ngẫu nhiên phù hợp (ví dụ UUID ngẫu nhiên) cho **một lần người dùng bắt đầu thao tác**, giữ nguyên khi client retry cùng thao tác.
- Giới hạn thời hạn lưu, phạm vi và số lần dùng theo chính sách; không để một khóa được tái sử dụng cho các danh tính hoặc payload không tương ứng.
- Không đưa **mật khẩu bản rõ** vào khóa, log, URL hoặc fingerprint request lưu lâu dài.
- Khi gặp unique trên `registration_id`, tra bản ghi bằng cơ chế có kiểm soát và xác nhận đó là **replay của đúng thao tác đã cho phép** trước khi phản hồi.
- Duy trì idempotency cho **outbox worker**, vì retry sau crash có thể xử lý cùng sự kiện nhiều lần.

**Không** tự coi “unique trên idempotency key” là bằng chứng đăng ký thành công của request hiện tại: có thể đó là khóa được gửi sai, trùng trong ngữ cảnh không phù hợp hoặc có bug ánh xạ. Đối soát phải tôn trọng ranh giới bảo mật và không tiết lộ account của người khác.

### 7.2. Retry khi nào là an toàn?

| Trường hợp | Có thể retry? | Điều kiện |
| --- | --- | --- |
| Validation thất bại | Không tự retry | Người gửi phải sửa dữ liệu |
| Unique login conflict | Không retry cùng dữ liệu như sự cố tạm thời | Trả phản hồi theo chính sách, không ghi đè account cũ |
| Serialization failure/deadlock đã rollback | Có thể | Retry **toàn transaction**, giới hạn số lần và backoff/jitter |
| DB chưa kết nối được | Có thể sau khi hồi phục | Giới hạn retry, không tạo vòng lặp hay tăng tải khi dịch vụ đang lỗi |
| Timeout kết quả COMMIT không rõ | **Không retry mù quáng** | Đối soát cùng idempotency key hoặc xác nhận trạng thái an toàn trước |
| Gửi email xác minh thất bại | Retry ở worker | Giới hạn, idempotency, không gửi mật khẩu và không tạo tài khoản mới |

Retry ở tầng client và tầng server cùng lúc có thể **nhân số lần gọi** lên rất nhanh. Cần quy định tầng nào sở hữu retry, giới hạn tổng số lần và tổng thời gian, tránh tình trạng mỗi layer retry ba lần biến thành hàng chục thao tác DB.

## 8. Trả lỗi cho người dùng mà không tiết lộ tài khoản

Người dùng cần biết họ phải làm gì tiếp theo, nhưng hệ thống không nên tiết lộ thông tin xác thực hoặc sự tồn tại của một email một cách không cần thiết.

| Tình huống nội bộ | Phản hồi công khai có thể áp dụng | Điều không được tiết lộ |
| --- | --- | --- |
| Request sai định dạng | `400`/`422` với hướng dẫn sửa dữ liệu không nhạy cảm | Không lộ chính sách nội bộ ngoài mức cần thiết |
| Tạo tài khoản thành công ở trạng thái pending | `202` + thông điệp tiếp nhận | Không trả password hash hoặc token |
| Login đã tồn tại | Có thể dùng **cùng phản hồi tiếp nhận** trong luồng email-based signup | Không nói “Email này đang có tài khoản” nếu có rủi ro enumeration |
| Rate limit | `429` + thông báo thử lại chung | Không đưa chi tiết về một tài khoản cụ thể |
| DB mất kết nối hoặc overload diện rộng | `503` + “Tạm thời không thể xử lý, vui lòng thử lại sau” | Không lộ host, tên bảng, query, stack trace |
| Kết quả commit chưa rõ | Phản hồi **không khẳng định đã tạo xong**, cung cấp cách kiểm tra qua kênh an toàn | Không tự công bố account hoặc retry khiến tạo trùng |
| Lỗi schema/constraint bất thường | Thông điệp dịch vụ không sẵn sàng hoặc hướng dẫn chung | Không phát nguyên văn exception, SQL hoặc dữ liệu DB |

**Lưu ý:** Nếu duplicate email nhận `202` còn account mới nhận `202`, sự khác biệt vẫn có thể lộ qua **độ trễ, email được gửi, rate limit hoặc nội dung khác**. Cần đánh giá toàn bộ luồng, không chỉ JSON trả về. Với hệ thống có đăng ký bằng username công khai, chính sách phản hồi có thể khác; lựa chọn phải dựa trên mô hình đe dọa thực tế.

### 8.1. Không tự gửi email “xác nhận tồn tại tài khoản”

Một yêu cầu đăng ký cho email đã tồn tại không nên tự làm thay đổi mật khẩu hoặc trạng thái account. Nếu có gửi hướng dẫn cho chủ địa chỉ, dùng luồng đã được đánh giá chống spam, quấy rối và lạm dụng; nội dung không chứa password hash hay mật khẩu bản rõ.

### 8.2. Khi nào được cấp phiên đăng nhập?

Việc **ghi thành công record pending** chưa đồng nghĩa người gửi đã chứng minh quyền kiểm soát email hoặc đã hoàn tất chính sách đăng ký. Không tự cấp session đầy đủ chỉ vì `INSERT` trả về OK. Nếu sản phẩm hỗ trợ đăng nhập ngay sau đăng ký, phải xác định rõ mức xác thực đã đạt và các quyền trước/sau xác minh email theo chính sách.

## 9. Database và công việc hashing cùng cạnh tranh tài nguyên

Argon2id/scrypt được thiết kế để khiến việc dò đoán mật khẩu ngoại tuyến tốn tính toán và bộ nhớ. Khi đăng ký, chính máy chủ cũng phải trả chi phí đó. Nếu client gửi liên tục yêu cầu đăng ký giả, hệ thống có thể vừa **đốt RAM/CPU ở KDF**, vừa **làm đầy connection pool/transaction log**.

Các kiểm soát quan trọng:

1. **Giới hạn request trước hash** dựa vào nhiều tín hiệu phù hợp; kiểm tra kích thước và định dạng trước khi thực hiện công việc đắt.
2. **Giới hạn số phép hash chạy đồng thời** ở cấp instance và service; bảo vệ RAM, CPU và độ trễ của đăng nhập thật.
3. **Giao dịch ngắn**, không giữ khóa DB trong khi tính một password KDF tốn bộ nhớ nếu kiến trúc không yêu cầu.
4. **Connection pool có giới hạn** cùng deadline: khi pool đã đầy, không tạo vô hạn kết nối hoặc retry liên tục.
5. **Theo dõi tải và lỗi DB/KDF riêng**, không quy tất cả cho “người dùng nhập sai”.
6. **Dọn tài khoản pending không hoàn tất** theo chính sách có kiểm soát, tránh việc dữ liệu rác chiếm login key lâu dài hoặc trở thành đường chiếm danh tính.

Ví dụ tính ngân sách: nếu một phép Argon2id cần khoảng **64 MiB RAM làm việc** và có **16 phép hash đồng thời**, riêng bộ nhớ làm việc lý tưởng đã là:

\[
16 \times 64\ \text{MiB} = 1024\ \text{MiB} = 1\ \text{GiB}.
\]

Con số thực tế còn có overhead runtime, các worker, DB client và bộ đệm. Đây là **ước lượng tài nguyên**, không phải lời khuyên chọn `memory_cost` cố định; tham số phải được benchmark trên hạ tầng và khối lượng tải thực.

**Không** giải quyết hết RAM bằng cách ghi `SHA256(password)` vào DB khi Argon2id thất bại. Điều đó tạo ra tài khoản có hash yếu đúng lúc hệ thống bị tấn công hoặc quá tải. Nếu không thể tạo hash đáp ứng chính sách, phải từ chối/hoãn xử lý an toàn.

## 10. Bảo vệ dữ liệu nhạy cảm khi database gặp lỗi

Môi trường phát triển thường bật SQL logging hoặc in toàn bộ request để tìm lỗi. Đối với đăng ký, đây là một trong những con đường **lộ mật khẩu bản rõ và encoded hash** nguy hiểm nhất.

**Không ghi vào log hoặc telemetry:**

- Mật khẩu hoặc passphrase trong request body; kể cả khi bị đặt nhãn `password_confirmation`.
- Encoded password hash, salt kèm hash, pepper hoặc khóa bí mật.
- Token xác minh email, token đặt lại mật khẩu, session cookie.
- Chuỗi SQL đã nội suy tham số hoặc đối tượng exception/trace chứa request data.
- Bản export DB hoặc bản ghi đầy đủ của tài khoản khi chỉ cần chẩn đoán một constraint.

**Có thể ghi các trường đã kiểm soát:**

```json
{
  "event": "account_registration_write",
  "outcome": "STORAGE_FAILURE",
  "reason_code": "DB_CONSTRAINT_UNEXPECTED",
  "component": "accounts_repository",
  "correlation_id": "request-example-052",
  "latency_ms": 182
}
```

Mẫu trên là dữ liệu **giả**, chỉ chứa mã lỗi và số đo vận hành. Nếu cần liên hệ account trong điều tra, dùng cơ chế định danh nội bộ đã giới hạn quyền thay vì đặt email/username thành label metric công khai hoặc ghi mật khẩu để so sánh.

### 10.1. Đừng log nguyên đối tượng database exception

Một số driver hoặc cấu hình APM có thể kèm câu lệnh SQL, tham số truy vấn hoặc giá trị trường khi ném lỗi. Việc gọi `logger.exception(...)` mà không kiểm soát nội dung thu thập có thể đưa hash vào nhật ký. Nên ghi **mã SQLSTATE/constraint name được lọc theo allowlist**, correlation ID và thông tin thành phần, đồng thời cấu hình redaction ở nguồn.

### 10.2. Database bảo mật vẫn phải có backup và quyền hạn phù hợp

Ngay cả khi đã dùng Argon2id với salt và tham số tốt, bảng hash bị đánh cắp vẫn cho phép **offline guessing**. Cần hạn chế truy cập DB, bảo vệ backup, dùng tài khoản dịch vụ quyền tối thiểu và tránh sao chép bản ghi hash vào hệ thống analytics không cần thiết.

## 11. Quan sát vận hành và xử lý sự cố

Một lỗi DB có thể ảnh hưởng toàn hệ thống hoặc chỉ một nhóm account bị dữ liệu không nhất quán. Cần có số liệu phân biệt thay vì chỉ thấy “tỷ lệ đăng ký thất bại tăng”.

| Chỉ số/nhóm sự kiện | Dùng để phát hiện | Phản ứng kỹ thuật |
| --- | --- | --- |
| Unique conflict theo **constraint được phép** | Đăng ký lặp, race giữa request, khả năng lạm dụng | Đánh giá lượng request và chính sách phản hồi |
| DB connection/pool timeout | Quá tải, cấu hình pool, DB không sẵn sàng | Điều chỉnh admission, cảnh báo và năng lực phục vụ |
| Serialization failure / deadlock | Transaction cạnh tranh hoặc thứ tự lock chưa tối ưu | Rà soát transaction, bounded retry |
| Commit outcome unknown | Lỗi mạng/giao tiếp đúng lúc commit | Kích hoạt đối soát/idempotency, không ghi trùng |
| Lỗi schema/migration | Cột thiếu, hash bị cắt, constraint thay đổi | Dừng rollout khi cần, sửa schema và khôi phục dữ liệu |
| Outbox lag, failed deliveries | Account pending nhưng email xác minh chậm | Retry worker, giám sát backlog và trạng thái |
| Password KDF error/OOM | Work factor quá nặng hoặc bị lạm dụng | Giới hạn hashing concurrency, benchmark, tăng độ bền |
| Tỷ lệ pending quá lâu | Spam đăng ký hoặc email không được xác minh | Cleanup/retention và chống lạm dụng |

### 11.1. Một runbook đơn giản khi lỗi tăng

1. Xác định **mức độ ảnh hưởng**: chỉ một định danh, một instance, hay mọi đăng ký? Có sự cố login hoặc reset liên quan?
2. Đọc **mã lỗi có cấu trúc**, xem constraint, transaction phase, pool và metrics; không thu thập mật khẩu/hash thật để tái hiện.
3. Với lỗi hạ tầng diện rộng, **giới hạn tải** trước khi retry hàng loạt. Kiểm tra độ sẵn sàng của DB và transaction latency.
4. Với lỗi schema/unique bất thường, đối chiếu migration và chính sách normalization, không tự sửa dữ liệu account của người dùng khác.
5. Với commit không rõ, **đối soát an toàn theo idempotency key** trước khi quyết định tiếp tục hay thử lại.
6. Đảm bảo mọi hành động khôi phục không làm lộ mật khẩu, không tạo hash yếu và không tự kích hoạt account pending.
7. Sau sự cố, bổ sung test hồi quy và kiểm tra rằng phản hồi công khai không để lộ trạng thái tài khoản hoặc chi tiết hạ tầng.

## 12. Kiểm thử lỗi database trong đăng ký

Chỉ thử một lần đăng ký thành công không đủ. Cần test cả **race**, **transaction rollback**, **timeout**, **idempotency** và **không lộ dữ liệu**.

| Kịch bản | Điều cần xác minh | Điều không được xảy ra |
| --- | --- | --- |
| Đăng ký mới bình thường | Hash theo chính sách, account pending và outbox commit cùng nhau | Lưu mật khẩu bản rõ, cấp phiên active quá sớm |
| Hai request cùng `login_key` | Unique constraint chỉ cho phép một bản ghi | Hai account trùng hoặc ghi đè password hash |
| `INSERT accounts` thành công, `INSERT outbox` lỗi | Transaction rollback cả hai thao tác | Account “nửa chừng” không có đường hoàn tất |
| Unique violation ở registration ID | Trạng thái replay/đối soát riêng | Quy mọi lỗi unique thành email trùng |
| Serialization failure hoặc deadlock | Retry có giới hạn và trạng thái dữ liệu nhất quán | Retry vô hạn, gửi hai email trước commit |
| Mất kết nối sau khi server nhận `COMMIT` | Kết quả đánh dấu unknown, đối soát trước retry | Coi chắc chắn fail hoặc success |
| Cột encoded hash bị cắt | Phát hiện lỗi schema/serialization trước hoặc sau ghi | Cấp phiên cho account hash hỏng |
| KDF phát sinh lỗi bộ nhớ | Không ghi bản ghi/hash yếu | Fallback sang MD5/SHA-256 |
| DB outage trên toàn hệ thống | Trả lỗi dịch vụ an toàn, có metrics/alert | Giả vờ tạo tài khoản thành công |
| Duplicate email và email mới | Phản hồi không tạo kênh enumeration ngoài dự kiến | Trả chi tiết tồn tại account/tình trạng mật khẩu |
| Worker gửi email hai lần vì retry | Token/luồng kích hoạt chịu được retry theo thiết kế | Tạo thêm tài khoản hoặc lộ token trong log |
| Request chứa ký tự đặc biệt/Unicode | Parameter binding và normalization theo chính sách | SQL injection, đổi định danh ngoài ý muốn |

### 12.1. Fault injection ở đúng ranh giới

Trong môi trường test, thay repository bằng test double để lần lượt phát sinh `UniqueViolation`, `SerializationFailure`, `OperationalError`, timeout và lỗi ghi outbox. Kiểm thử các trường hợp:

```text
GIVEN DB báo unique login
WHEN client đăng ký
THEN không ghi đè tài khoản cũ
AND chỉ phát phản hồi công khai phù hợp
AND internal event phân loại đúng constraint

GIVEN DB mất kết nối quanh COMMIT
WHEN client retry cùng registration_id
THEN hệ thống đối soát hoặc xử lý idempotent
AND không tạo thêm tài khoản
AND không tuyên bố thành công nếu chưa có bằng chứng

GIVEN Argon2id không thể tạo hash
WHEN client đăng ký
THEN không INSERT mật khẩu bản rõ hoặc hash nhanh dự phòng
AND metric KDF_FAILURE được phát sinh an toàn
```

Không cần cố gây OOM thật trên production để kiểm thử; dùng mock ở tầng KDF và load test trên hạ tầng kiểm soát. Trước khi chạy test đồng thời, xác định rõ điều kiện kết thúc, dữ liệu giả và cleanup.

### 12.2. Kiểm tra tính nhất quán bằng bất biến

Một bộ bất biến hữu ích cho review:

\[
\begin{aligned}
&\text{Số account cùng login\_key} \leq 1,\\
&\text{Account mới được commit}\Rightarrow\text{hash hợp lệ theo scheme được phép},\\
&\text{Account PENDING}\not\Rightarrow\text{đã được cấp mọi quyền},\\
&\text{Không xác nhận kết quả commit}\Rightarrow\text{phải đối soát trước retry nguy hiểm}.
\end{aligned}
\]

Đây là **bất biến thiết kế** cần thực thi bằng schema, transaction, kiểm thử và chính sách xác thực; không phải những mệnh đề tự động đúng chỉ vì ứng dụng có hàm `register()`.

## 13. Bài tập tình huống

### Tình huống A: kiểm tra tồn tại rồi mới ghi

Hai request đăng ký cùng email. Cả hai đều nhận `SELECT` trả “chưa tồn tại”, sau đó cùng chạy Argon2id và gọi `INSERT`. Hệ thống chỉ có kiểm tra trùng ở tầng ứng dụng.

**Phân tích:** Đây là lỗi *check-then-act race*. Thêm unique constraint ở DB cho `login_key` là biện pháp bảo đảm cuối. Lỗi unique phải được bắt riêng, không ghi đè hash của account cũ hoặc tạo tài khoản thứ hai.

### Tình huống B: commit thành công nhưng client mất kết nối

Ứng dụng gửi `COMMIT`, DB commit thành công nhưng thông báo ACK bị mất. Client nhận lỗi mạng và tạo một `registration_id` mới để thử lại.

**Phân tích:** Client không biết chắc kết quả commit. Tạo khóa mới có thể dẫn đến xung đột hoặc tác dụng phụ lặp. Cần giữ cùng idempotency key cho cùng thao tác, đối soát trạng thái dưới quyền phù hợp, rồi mới quyết định phản hồi hoặc retry.

### Tình huống C: lưu bcrypt trước, chuyển sang Argon2id

Ứng dụng cũ có cột `VARCHAR(60)` cho hash bcrypt. Bản mới tạo Argon2id PHC string dài hơn và database từ chối insert hoặc tự cắt chuỗi.

**Phân tích:** Đây là lỗi schema, không phải lý do giảm work factor hoặc lưu SHA-256. Cần nâng dung lượng cột cho các format được hỗ trợ, kiểm thử round-trip và chỉ mở rollout sau khi xác minh không mất dữ liệu.

### Tình huống D: gửi email trước rồi transaction rollback

Hệ thống gửi email xác minh ngay khi request đến; sau đó DB trả `23505` vì email đã tồn tại. Người dùng nhận email có link xác minh tới một registration không tồn tại.

**Phân tích:** Side effect ngoài DB đã xảy ra trước commit. Dùng transactional outbox hoặc cơ chế có kiểm soát để chỉ kích hoạt gửi sau khi dữ liệu chính đã commit. Không gửi token xác minh trong log hoặc nguồn event không được bảo vệ.

### Tình huống E: fallback hash khi KDF thiếu RAM

Khi Argon2id hết bộ nhớ dưới tải, một lập trình viên đề xuất lưu `SHA256(password)` cho các tài khoản mới để giữ đăng ký hoạt động.

**Phân tích:** Không được làm vậy. SHA-256 thuần không phù hợp lưu mật khẩu và tạo ra lớp account yếu không nhất quán. Từ chối/hoãn request, giới hạn số phép hashing và khắc phục ngân sách tài nguyên là hướng đúng.

### Tình huống F: log SQL với tham số

Khi transaction lỗi, middleware ghi câu lệnh `INSERT` cùng mọi tham số bind để debug. Một trường chứa encoded hash; ở tầng request, log còn giữ mật khẩu gốc.

**Phân tích:** Dữ liệu nhạy cảm đã bị sao chép sang hệ thống log, làm tăng bề mặt lộ thông tin. Cần loại bỏ mật khẩu từ nguồn, lọc tham số truy vấn, chỉ giữ mã lỗi/constraint/correlation ID và rà soát quyền truy cập, thời hạn lưu nhật ký.

### Tình huống G: retry deadlock không giới hạn

Database thường xuyên phát sinh deadlock. Mỗi instance retry ngay lập tức cho đến khi thành công, không có giới hạn số lần hoặc tổng thời gian.

**Phân tích:** Retry storm làm tình trạng cạnh tranh tài nguyên nghiêm trọng hơn. Nên kiểm tra thứ tự lock, rút ngắn transaction, giới hạn retry toàn giao dịch với backoff/jitter và có đường trả lỗi dịch vụ phù hợp nếu vẫn thất bại.

## 14. Checklist code review cho đăng ký tài khoản

- [ ] Request được validate và rate limit trước khi dùng Argon2id/scrypt hoặc KDF tốn tài nguyên.
- [ ] Chỉ lưu **encoded password hash**, không lưu mật khẩu bản rõ hoặc hash nhanh dự phòng.
- [ ] Mỗi hash mới có salt ngẫu nhiên riêng và tham số chi phí được chọn theo benchmark.
- [ ] Cột DB lưu nguyên định dạng hash tự mô tả, không cắt chuỗi hoặc thay đổi hoa/thường.
- [ ] `login_key` được chuẩn hóa nhất quán và có unique constraint ở DB, không chỉ kiểm tra `SELECT`.
- [ ] Không bao giờ ghi đè tài khoản/mật khẩu cũ khi gặp unique conflict.
- [ ] Phân biệt unique login, replay idempotency, data constraint, transient transaction failure và commit không rõ kết quả.
- [ ] Mọi thao tác ghi phụ thuộc nhau được gộp trong transaction; outbox cho công việc sau commit nếu cần.
- [ ] Retry có giới hạn, không tạo side effect ngoài DB trước commit và có bước đối soát khi commit outcome unknown.
- [ ] Phản hồi đăng ký không tiết lộ account tồn tại, thuật toán hash hay thông tin DB ngoài nhu cầu sản phẩm.
- [ ] Tài khoản `PENDING_VERIFICATION` không được coi là đã xác minh hoặc tự cấp phiên đầy đủ.
- [ ] SQL dùng parameter binding và tài khoản DB có quyền tối thiểu.
- [ ] Không log password, encoded hash, pepper, token, tham số SQL nhạy cảm hay full exception chứa dữ liệu.
- [ ] Có metric theo mã lỗi cố định, correlation ID, cảnh báo pool/DB outage, transaction conflict, KDF OOM và outbox backlog.
- [ ] Có test đồng thời, rollback, idempotency, commit không rõ, schema mismatch, lỗi KDF và luồng email.
- [ ] Có quy trình cleanup account pending, xử lý sự cố và bảo vệ DB/backup để giảm rủi ro hash bị đánh cắp.

**Kết luận:** Trong đăng ký tài khoản, **xử lý lỗi database** là bài toán về **nhất quán, cạnh tranh, retry an toàn và quyền riêng tư**, không chỉ là một câu lệnh `try/except`. Password hashing bằng Argon2id/scrypt/bcrypt/PBKDF2 với salt và work factor phù hợp bảo vệ mật khẩu khi dữ liệu bị lấy cắp; còn unique constraint, transaction, idempotency, outbox, logging an toàn và kiểm soát tải giúp tài khoản được tạo đúng và không làm lộ bí mật khi hệ thống gặp lỗi. Nếu database chưa xác nhận kết quả hoặc thao tác không thể hoàn tất an toàn, hãy từ chối/hoãn xử lý có kiểm soát thay vì tạo bản ghi yếu, ghi đè account cũ hoặc tuyên bố thành công không có căn cứ.
