# Quy tắc reuse trong chính sách mật khẩu

## 1. Reuse là gì và vì sao cần chính sách?

**Password reuse** là việc dùng lại một mật khẩu đã sử dụng trước đó, hoặc sử dụng cùng một mật khẩu cho nhiều tài khoản/dịch vụ. Trong chương **Chính sách mật khẩu** của module **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING**, bài này tập trung vào cách nhận diện và xử lý reuse mà **không lưu mật khẩu rõ**, không biến lịch sử mật khẩu thành kho dữ liệu dễ bị khai thác.

Mục tiêu chung của module là nắm cách lưu và xác minh mật khẩu trước nguy cơ **dò đoán ngoại tuyến**, phân biệt password hashing với mã hóa thông thường, so sánh Argon2id, bcrypt, scrypt, PBKDF2; thực hành salt, chi phí tính toán, nâng cấp hash và bảo vệ luồng đăng nhập. Quy tắc reuse bổ sung một lớp **chính sách vòng đời mật khẩu**: mật khẩu được lưu an toàn vẫn có thể gây rủi ro nếu đã từng bị lộ hoặc đã được dùng ở nhiều nơi.

Ví dụ:

- Người dùng có mật khẩu cũ `Demo-phrase-2025!`, đổi sang `Demo-phrase-2026!`, rồi muốn đổi về đúng `Demo-phrase-2025!`. Nếu tổ chức có chính sách không dùng lại **5 mật khẩu gần nhất**, hệ thống cần xác định mật khẩu mới **khớp một verifier lịch sử** hay không.
- Một người dùng chọn cùng một mật khẩu cho email cá nhân và tài khoản làm việc. Nếu dịch vụ email bị lộ, kẻ tấn công có thể thử cặp tên đăng nhập/mật khẩu đó vào ứng dụng khác (*credential stuffing*). **Máy chủ của ứng dụng làm việc không có quyền đọc mật khẩu ở dịch vụ email**, nên không thể chứng minh tính duy nhất xuyên dịch vụ chỉ bằng lịch sử nội bộ.
- Hai lần hash cùng một mật khẩu với salt ngẫu nhiên sẽ cho **chuỗi verifier khác nhau**. Vì vậy, câu lệnh `new_hash == old_hash` không phải phép kiểm tra reuse đáng tin.

> **Nguyên tắc trung tâm:** Để kiểm tra một mật khẩu mới có trùng mật khẩu cũ hay không, hãy dùng **API verify của password KDF trên bản hash cũ** với mật khẩu ứng viên, thay vì lưu mật khẩu rõ, bỏ salt hoặc tạo hash mới rồi so chuỗi.

### Kết quả học tập

Sau bài này, bạn có thể:

1. Phân biệt **reuse trong cùng tài khoản**, **reuse giữa tài khoản/dịch vụ**, và **mật khẩu có trong corpus bị lộ**.
2. Giải thích vì sao password hash có salt không thể được so sánh trực tiếp để xác định hai mật khẩu giống nhau.
3. Thiết kế **password history** có giới hạn, lưu trọn verifier kèm thuật toán/salt/cost và kiểm tra bằng KDF thích hợp.
4. Tích hợp quy tắc reuse vào **đổi mật khẩu**, **reset mật khẩu**, **tạo tài khoản** và xử lý sự cố thông tin xác thực.
5. Nhận diện trade-off giữa lịch sử, bảo mật dữ liệu, độ trễ KDF, Unicode, bcrypt legacy, giao dịch đồng thời và tài khoản bị khóa.
6. Viết và kiểm thử một policy không cho dùng lại mật khẩu cũ, đồng thời bảo vệ thông báo lỗi, audit và tính riêng tư.

## 2. Ba khái niệm thường bị gộp làm một

| Khái niệm | Ví dụ | Có thể xác minh bằng dữ liệu gì? | Kết luận nên có |
| --- | --- | --- | --- |
| **Reuse hiện tại** | Người dùng đổi mật khẩu thành **đúng mật khẩu đang dùng** | Current password verifier của tài khoản | Có thể từ chối và yêu cầu lựa chọn khác |
| **Reuse lịch sử trong cùng tài khoản** | Mật khẩu ứng viên trùng một mật khẩu đã từng dùng | Những password verifier trước đây được giữ theo chính sách | Có thể từ chối trong phạm vi lịch sử còn lưu |
| **Reuse xuyên dịch vụ/tài khoản** | Mật khẩu ngân hàng giống mật khẩu email | Không thể kiểm tra phổ quát chỉ bằng DB của một dịch vụ | Hướng dẫn dùng password manager và mật khẩu duy nhất cho mỗi dịch vụ |
| **Mật khẩu đã bị lộ** | Mật khẩu xuất hiện trong một tập dữ liệu rò rỉ công khai | Breached-password corpus / blocklist theo cơ chế riêng tư | Nên chặn khi chọn mật khẩu mới |
| **Mật khẩu giống nhau về mẫu** | `P@ss-2025` rồi `P@ss-2026` | Cần thông tin bổ sung; không suy chắc từ salted verifier | Tránh giải pháp dựa trên lưu mật khẩu rõ hoặc heuristic gây hại |

**Password history** giải quyết **một phần của bài toán reuse**: nó có thể chứng minh một ứng viên trùng password đã lưu trong lịch sử được giữ lại, nhưng **không chứng minh** ứng viên chưa từng được dùng trước đó nếu bản ghi đã hết retention, hoặc ứng viên chưa từng được dùng ở dịch vụ khác.

Tương tự, kiểm tra mật khẩu có nằm trong danh sách bị lộ chỉ cho biết **mật khẩu đó đã xuất hiện trong tập dữ liệu đang tra**. Một mật khẩu không nằm trong corpus vẫn có thể đã bị lộ nơi khác, dùng ở dịch vụ khác hoặc quá dễ đoán.

## 3. Quy tắc reuse tốt cần đạt mục tiêu nào?

Một chính sách hữu ích phải **giảm rủi ro** nhưng không ép người dùng vào hành vi tệ hơn như chọn mật khẩu ngắn, thêm số cuối hoặc ghi mật khẩu ra giấy vì bị bắt thay đổi liên tục.

### 3.1. Mục tiêu bảo mật

- Ngăn người dùng **đổi về mật khẩu hiện tại hoặc một số mật khẩu đã dùng gần đây**, nếu chính sách/threat model cần.
- Khi mật khẩu có khả năng bị lộ, yêu cầu **mật khẩu mới thực sự khác** và không thuộc blocklist mật khẩu bị xâm phạm.
- Tránh việc người dùng lách chính sách qua **đổi qua đổi lại nhiều lần** trong thời gian ngắn, nhưng không xây chu kỳ bắt đổi mật khẩu vô lý.
- Bảo đảm dữ liệu lịch sử **không dễ đoán ngoại tuyến hơn** dữ liệu password hash hiện tại chỉ vì thiết kế lưu trữ.
- Không tiết lộ mật khẩu cũ, vị trí trong lịch sử hoặc trạng thái tài khoản qua giao diện công khai.

### 3.2. Điều gì không nên bị xem là quy tắc bắt buộc?

Không có một số `N` mật khẩu lịch sử hay thời gian đổi mật khẩu áp dụng đúng cho mọi sản phẩm. Ví dụ tổ chức chọn **5 mật khẩu trước đó** là một **tham số chính sách minh họa**; việc dùng 5, 10, số khác hoặc không lưu password history phải dựa trên threat model, yêu cầu tổ chức, chi phí bảo vệ dữ liệu và trải nghiệm.

Đặc biệt, **không nên bắt người dùng đổi mật khẩu theo chu kỳ cố định khi không có bằng chứng mật khẩu đã bị xâm phạm**, trừ khi có ràng buộc đặc thù thực sự áp dụng. Hướng dẫn xác thực hiện đại ưu tiên mật khẩu/passphrase đủ dài, blocklist mật khẩu lộ, bảo vệ đăng nhập và **đổi mật khẩu khi có dấu hiệu compromise**, thay vì ép đổi định kỳ rồi khiến người dùng chọn các biến thể dễ đoán.

### 3.3. Password history không đồng nghĩa password rotation

**History rule:** “Khi một người dùng **đã cần đổi** mật khẩu, mật khẩu mới không được trùng với những mật khẩu gần đây theo chính sách.”

**Periodic rotation:** “Cứ sau 30/60/90 ngày phải đổi mật khẩu dù không có rủi ro.”

Đây là **hai quyết định độc lập**. Có thể có password history để bảo vệ quá trình reset sau sự cố mà **không** ép người dùng thay mật khẩu theo lịch. Đừng lấy lý do có history rồi suy ra phải có periodic rotation.

## 4. Vì sao không được so sánh hai password hash bằng chuỗi?

Giả sử tạo hai bản hash từ cùng mật khẩu `example-passphrase` với Argon2id:

```text
Password A: "example-passphrase"
salt_A:      random_bytes_A
hash_A:      Argon2id(password_A, salt_A, m/t/p)

Password B: "example-passphrase"
salt_B:      random_bytes_B
hash_B:      Argon2id(password_B, salt_B, m/t/p)

salt_A != salt_B  =>  hash_A thường != hash_B
```

Đây là đặc tính **mong muốn** của salt. Nếu hai tài khoản có cùng mật khẩu hoặc người dùng vô tình đặt lại một mật khẩu y hệt, các bản hash được sinh bằng salt khác nhau nên thường **không có chuỗi giống nhau**. Việc nhìn hai chuỗi `$argon2id$...` khác nhau không chứng minh mật khẩu khác nhau.

**Cách kiểm tra đúng:**

1. Lấy **mật khẩu ứng viên đang được người dùng nhập** trong một thao tác đổi/reset hợp lệ.
2. Đọc bản verifier của mật khẩu hiện tại và một số verifier lịch sử (nếu chính sách giữ).
3. Với **từng verifier**, dùng đúng thư viện password KDF để `verify(stored_hash, candidate)`; thư viện đọc salt và tham số trong verifier.
4. Nếu **bất kỳ** phép verify nào thành công, ứng viên **trùng mật khẩu đã dùng** trong tập lịch sử đang kiểm tra.
5. Nếu không trùng và vượt các kiểm tra khác, tạo **password hash mới với salt ngẫu nhiên mới**, cập nhật DB theo giao dịch có kiểm soát.

Không chuyển bản hash cũ thành bản hash mới chỉ bằng cách sửa số vòng, sửa `m/t/p`, thay prefix hoặc “băm tiếp hash”. Muốn tạo verifier của mật khẩu mới, phải hash chính **mật khẩu ứng viên** bằng policy hiện hành. Muốn chứng minh trùng mật khẩu cũ, dùng **verify theo thông số cũ**.

### 4.1. Ví dụ các định dạng lịch sử khác nhau

| Verifier đã lưu | Metadata phải đọc | Cách xác minh ứng viên | Lưu ý |
| --- | --- | --- | --- |
| Argon2id PHC string | Version, `m` (KiB), `t`, `p`, salt, digest | API `verify` Argon2id | Không áp cost mới vào hash cũ |
| bcrypt `$2b$...` | Prefix, cost, salt, digest | `bcrypt.checkpw` với byte đầu vào đúng chuẩn lịch sử | Legacy giới hạn **72 byte**, cần kiểm thử |
| scrypt | `N`, `r`, `p`, salt, derived key, encoding theo format | Verifier scrypt đúng thư viện | `N` và `log2(N)` là hai cách biểu diễn khác |
| PBKDF2-HMAC-SHA-256 | PRF, iterations, salt, derived key | Dẫn xuất đúng tham số rồi so bằng primitive an toàn | Không dùng iterations mặc định mới để verify bản cũ |

Với một history trộn nhiều thuật toán, phải có **registry verifier legacy được duyệt**; không tự đoán thuật toán chỉ từ độ dài chuỗi hoặc thử hàng loạt hàm hash nhanh. Nếu gặp verifier lỗi hoặc không hỗ trợ, không được âm thầm coi như “không trùng” rồi cho qua quy tắc; cần có chính sách fail-closed, hỗ trợ hoặc recovery phù hợp.

## 5. Lưu những gì trong password history?

Nếu tổ chức chọn lưu lịch sử, **đơn vị lưu trữ là verifier đã được hash an toàn**, không phải mật khẩu rõ và không phải mã hóa Base64 của mật khẩu. Có thể thiết kế đơn giản như:

```text
users
  id
  password_hash              <-- verifier hiện tại
  credential_version
  password_changed_at

password_history
  user_id
  sequence_no
  encoded_verifier           <-- verifier trước đây, gồm salt/cost/algorithm
  superseded_at
  policy_version
```

### 5.1. Schema SQL minh họa

```sql
CREATE TABLE users (
    id BIGINT PRIMARY KEY,
    password_hash TEXT NOT NULL,
    credential_version BIGINT NOT NULL DEFAULT 1,
    password_changed_at TIMESTAMP NOT NULL
);

CREATE TABLE password_history (
    user_id BIGINT NOT NULL,
    sequence_no BIGINT NOT NULL,
    encoded_verifier TEXT NOT NULL,
    superseded_at TIMESTAMP NOT NULL,
    policy_version VARCHAR(64) NOT NULL,
    PRIMARY KEY (user_id, sequence_no),
    FOREIGN KEY (user_id) REFERENCES users(id)
);
```

Đây là **schema tham khảo**, không phải migration chạy sẵn. Loại timestamp, khóa ngoại, index, transaction isolation, mã hóa lưu trữ và cách giữ lịch sử sẽ khác giữa các DB. Một ứng dụng có thể chọn bảng lịch sử riêng hoặc cấu trúc khác, nhưng phải giữ **thuật toán, salt, cost, digest** đủ để verify lại.

### 5.2. Quy tắc quản lý vòng đời history

- **Bản ghi hiện tại** luôn được kiểm tra cùng history; nếu chỉ kiểm tra 5 bản cũ mà bỏ current verifier, người dùng vẫn có thể gửi mật khẩu đang dùng làm “mật khẩu mới”.
- Nếu chọn `HISTORY_LIMIT = 5`, hãy ghi rõ đây là **5 verifier cũ cộng 1 verifier hiện tại** hay tổng cộng 5; tránh lệch một (*off-by-one*).
- Khi đổi thành công, đưa verifier cũ vào history, ghi verifier mới là current và **cắt lịch sử vượt giới hạn** theo cùng quy tắc giao dịch.
- Không giữ mọi mật khẩu cũ **vô thời hạn** nếu chính sách chỉ cần số lượng/retention giới hạn.
- Mỗi verifier lịch sử là dữ liệu nhạy cảm: nó có thể bị đánh cắp và bị thử offline. Dù đã hết hiệu lực tại hệ thống này, mật khẩu đó có thể **vẫn được người dùng tái sử dụng ở nơi khác**.
- Bảo vệ history bằng quyền đọc tối thiểu, mã hóa at rest khi phù hợp, sao lưu/retention rõ ràng, audit truy cập và không in verifier vào log.
- Không cung cấp endpoint cho người dùng hoặc quản trị viên xem **danh sách các mật khẩu cũ**; chỉ có thể thông báo một ứng viên không đạt chính sách.

**Trade-off quan trọng:** lưu nhiều verifier lịch sử làm tăng lượng vật liệu mật mã mà kẻ tấn công có thể lấy được nếu DB bị lộ. **Chính sách chống reuse phải cân bằng lợi ích kiểm tra với nguy cơ lưu trữ và chi phí vận hành**, không giả định “càng giữ nhiều hash càng an toàn”.

### 5.3. History có thể dùng KDF/cost đời cũ

Một tài khoản có thể hiện dùng Argon2id tốt, nhưng history vẫn chứa bcrypt cost thấp hoặc PBKDF2 ít vòng. Dù những mật khẩu đó không còn dùng ở hệ thống, chúng **vẫn là bề mặt dò đoán ngoại tuyến** nếu DB bị sao chép.

Khi thiết kế retention, cần đánh giá mức độ yếu của các verifier cũ. **Không tự sửa cost trong chuỗi** để “nâng cấp”; muốn rehash một mật khẩu cũ phải biết mật khẩu cũ, điều mà hệ thống không nên lưu. Nếu không thể nâng cấp an toàn, cân nhắc hạn chế thời gian lưu hoặc yêu cầu recovery theo quy định, không nới rộng lịch sử tùy tiện.

## 6. Quy trình đổi mật khẩu có kiểm tra reuse

Điểm cốt lõi là kiểm tra reuse khi **ứng dụng có một mật khẩu ứng viên mới** thông qua một luồng đã được xác thực. Đừng thiết kế endpoint công khai “mật khẩu này đã từng được dùng bởi user X chưa?” vì nó có thể lộ hành vi mật khẩu hoặc trở thành dịch vụ kiểm tra ứng viên cho kẻ tấn công.

```mermaid
flowchart TD
    A["Người dùng yêu cầu đổi mật khẩu"] --> B["Xác minh quyền đổi: session/re-auth/MFA hoặc reset token"]
    B --> C{"Được phép đổi?"}
    C -- "Không" --> D["Từ chối an toàn, audit không có password"]
    C -- "Có" --> E["Kiểm tra độ dài và blocklist mật khẩu bị lộ"]
    E --> F{"Ứng viên vượt chính sách chung?"}
    F -- "Không" --> G["Yêu cầu chọn mật khẩu khác; chưa consume reset token"]
    F -- "Có" --> H["Đọc current verifier + history + credential_version"]
    H --> I["Verify ứng viên với từng verifier đã lưu"]
    I --> J{"Ứng viên trùng bất kỳ verifier?"}
    J -- "Có" --> K["Từ chối reuse với thông báo chung"]
    J -- "Không" --> L["Tạo hash mới: KDF hiện hành + salt mới"]
    L --> M["Transaction/CAS: recheck version, update current/history, consume reset token, ghi outbox"]
    M --> N{"Commit thành công?"}
    N -- "Không" --> O["Reload và đánh giá lại, không ghi đè mù quáng"]
    N -- "Có" --> P["Thực thi ý định session/outbox đã commit"]
    P --> Q["Thông báo thay đổi và audit đúng trạng thái sau commit"]
```

Sơ đồ mô tả logic; trong triển khai thật, thao tác **consume reset token, thay current hash, cập nhật history, ghi ý định thu hồi phiên/thông báo** phải có ranh giới giao dịch và quy tắc khôi phục rõ ràng. Không coi việc gửi email thành công là bằng chứng DB đã đổi mật khẩu.

### 6.1. Khác nhau giữa đổi mật khẩu và reset mật khẩu

**Đổi mật khẩu khi đang đăng nhập:** người dùng thường đã có session; tùy chính sách có thể phải nhập mật khẩu hiện tại hoặc thực hiện reauthentication/MFA trước khi đổi. Kiểm tra reuse đối với **mật khẩu mới**, không gửi mật khẩu hiện tại đến dịch vụ ngoài để “kiểm tra”.

**Reset khi quên mật khẩu:** người dùng không cần nhớ mật khẩu cũ; họ chứng minh quyền qua **reset token một lần, TTL ngắn, kênh khôi phục và kiểm soát rủi ro**. Sau khi xác minh quyền reset, mật khẩu mới vẫn phải qua policy và password history. Nếu bị từ chối vì reuse, token reset **không nên bị tiêu thụ** trước khi thay đổi mật khẩu thành công; nhưng phải tiếp tục áp dụng hạn dùng và giới hạn số lần thử để tránh abuse.

**Sự cố compromise:** khi có dấu hiệu mật khẩu bị lộ, buộc đổi sang một mật khẩu khác và chặn mật khẩu trong breached corpus theo chính sách. Một hash lịch sử khớp không chứng minh mật khẩu cũ còn nằm trong vụ lộ mới; **không nên hạ thấp policy vì người dùng “không nhớ mật khẩu khác”**.

### 6.2. Không được ép đổi liên tục để “vượt lịch sử”

Nếu history chỉ giữ 5 bản, một người có thể cố đổi mật khẩu 6 lần để dùng lại một mật khẩu rất cũ. Hãy cân nhắc:

- Giới hạn số lần **thay đổi thông tin xác thực** bất thường theo flow/tài khoản để chống abuse.
- Phát hiện đổi qua đổi lại liên tục và đánh giá rủi ro, không khóa cứng nạn nhân vì request từ người khác.
- Ghi chính sách retention và cơ chế vượt qua có kiểm soát nếu có yêu cầu đặc thù.
- Quan trọng nhất: khuyến khích **mật khẩu duy nhất, mạnh và được quản lý**, không xây các chu kỳ ép thay đổi dễ đoán.

Không có thuật toán nào chứng minh “mật khẩu chưa từng được dùng trong suốt đời tài khoản” nếu hệ thống **không giữ toàn bộ lịch sử**, và giữ vô hạn thường không phải lựa chọn tối ưu.

## 7. Thực hành Python: kiểm tra reuse bằng Argon2id verifier

Ví dụ minh họa cho tài khoản có toàn bộ current/history ở dạng **Argon2id PHC string**, dùng thư viện `argon2-cffi`. Với bcrypt/PBKDF2/scrypt legacy, cần **verifier riêng được kiểm thử**, không thay bằng `PasswordHasher.verify` của Argon2id.

```bash
pip install argon2-cffi
```

```python
from dataclasses import dataclass
from argon2 import PasswordHasher
from argon2.exceptions import (
    InvalidHashError,
    VerificationError,
    VerifyMismatchError,
)
from argon2.low_level import Type

# Cấu hình HỌC TẬP; benchmark để quyết định cost production.
NEW_HASHER = PasswordHasher(
    type=Type.ID,
    memory_cost=65536,  # KiB = 64 MiB
    time_cost=3,
    parallelism=1,
    salt_len=16,
    hash_len=32,
)
HISTORY_LIMIT = 5  # Tối đa 5 verifier trước đây, ngoài current.


class PasswordHistoryUnavailable(Exception):
    """History thiếu/hỏng/không được hỗ trợ: không được tự cho qua."""


@dataclass(frozen=True)
class PasswordState:
    current_hash: str
    previous_hashes: tuple[str, ...]
    credential_version: int


def candidate_matches_stored_argon2id(candidate: str, encoded: str) -> bool:
    # Giả định lớp lưu trữ đã giới hạn format, phiên bản, m/t/p và
    # kích thước verifier để tránh KDF DoS do metadata hỏng.
    if not isinstance(encoded, str) or not encoded.startswith("$argon2id$"):
        raise PasswordHistoryUnavailable("unsupported_verifier")
    try:
        return bool(NEW_HASHER.verify(encoded, candidate))
    except VerifyMismatchError:
        return False
    except (InvalidHashError, VerificationError):
        # Không biến hash hỏng thành "không trùng" rồi chấp nhận.
        # Không ghi raw verifier/candidate vào log.
        raise PasswordHistoryUnavailable("invalid_verifier") from None


def is_reused_password(candidate: str, state: PasswordState) -> bool:
    if not isinstance(candidate, str):
        raise TypeError("Ứng viên phải là chuỗi")
    if len(state.previous_hashes) > HISTORY_LIMIT:
        raise PasswordHistoryUnavailable("history_over_limit")

    # Bao gồm current trước, sau đó các verifier lịch sử.
    all_hashes = (state.current_hash, *state.previous_hashes)
    for encoded in all_hashes:
        if candidate_matches_stored_argon2id(candidate, encoded):
            return True
    return False


def prepare_new_verifier(candidate: str, state: PasswordState) -> str:
    # Bước kiểm tra blocklist/độ dài/chính sách khác nằm phía trước.
    if is_reused_password(candidate, state):
        raise ValueError("password_reuse_denied")
    # Thư viện tạo salt mới; không dùng salt của verifier lịch sử.
    return NEW_HASHER.hash(candidate)
```

**Điều gì đã được chứng minh?** Với một ứng viên trong bộ nhớ, API `verify` của thư viện có thể kiểm tra xem nó khớp **bất kỳ** verifier đã lưu nào, ngay cả khi những verifier đó có salt và cost khác nhau nhưng đều là Argon2id được hỗ trợ.

**Điều gì chưa được triển khai?** Ví dụ chưa có DB, transaction, kiểm tra quyền đổi mật khẩu, rate limiter, metadata validator đầy đủ, breached-password policy, quản lý MFA/session hay audit pipeline. **Không chạy đoạn này như một API công khai**, và không dùng nó như bằng chứng kiểm tra được các hash bcrypt/PBKDF2/scrypt lịch sử.

### 7.1. Kiểm thử thuần cục bộ bằng mật khẩu giả

```python
current = NEW_HASHER.hash("demo-current-only-not-real")
old1 = NEW_HASHER.hash("demo-history-one-not-real")
old2 = NEW_HASHER.hash("demo-history-two-not-real")

state = PasswordState(
    current_hash=current,
    previous_hashes=(old1, old2),
    credential_version=7,
)

assert is_reused_password("demo-current-only-not-real", state)
assert is_reused_password("demo-history-one-not-real", state)
assert is_reused_password("demo-history-two-not-real", state)
assert not is_reused_password("completely-new-demo-only", state)

prepared = prepare_new_verifier("completely-new-demo-only", state)
assert prepared.startswith("$argon2id$")
assert candidate_matches_stored_argon2id("completely-new-demo-only", prepared)
```

Trong thực tế, test nên dùng mật khẩu **giả**, không in hash thật hoặc mật khẩu người dùng ra console/log. Lệnh tạo hash nhiều lần cố ý tốn CPU/RAM; đây cũng là lý do phải đặt **giới hạn số verifier được kiểm tra trong một request**.

### 7.2. Về hiệu năng: kiểm tra nhiều verifier tốn tài nguyên

Nếu chọn 5 bản cũ cộng bản hiện tại, một yêu cầu đổi mật khẩu có thể phải chạy tới **6 phép KDF verify**, sau đó thêm 1 phép KDF để tạo hash mới. Giả sử **thời gian minh họa** của mỗi verify là 80 ms trên môi trường thử nghiệm:

```text
1 verifier hiện tại + 5 verifier cũ = 6 phép kiểm chứng
6 × 80 ms = 480 ms cho phần verify, CHƯA tính tạo hash mới,
DB, kiểm tra blocklist, xử lý session và hàng đợi.
```

Đây là phép tính minh họa, **không phải benchmark phổ quát**. Với Argon2id, bộ nhớ của mỗi tác vụ quan trọng không kém thời gian; với bcrypt cost khác nhau hoặc PBKDF2 iterations khác nhau, độ trễ verify mỗi bản ghi cũng khác. Dùng **bounded concurrency, quota và giới hạn metadata cost**, tránh để người dùng chưa xác thực biến endpoint thành công cụ đốt CPU/RAM.

Một số thư viện có API kiểm tra trùng mật khẩu qua history riêng; nếu dùng, phải xác minh **contract bảo mật** và khả năng tương thích legacy thay vì mặc định mọi library đều làm đúng.

## 8. Giao dịch đồng thời và nhất quán lịch sử

Giả sử hai request đổi mật khẩu chạy song song:

1. A đọc current password hash và history ở `credential_version=7`.
2. B cũng đọc `version=7`; B đổi thành công và lưu `version=8`.
3. A dùng **snapshot cũ** kiểm tra reuse, rồi ghi đè bằng mật khẩu khác.

Nếu A ghi bất chấp version, history có thể mất bản ghi vừa được B tạo và A có thể **vượt qua chính sách reuse** đối với mật khẩu mới trong lần đổi của B.

### 8.1. Đọc snapshot để verify, cập nhật có điều kiện

Một cách tổ chức:

1. Kiểm tra quyền đổi/reset **trước** khi đọc history.
2. Đọc `current_hash`, `previous_hashes`, `credential_version` và dữ liệu chính sách cần thiết tại một snapshot nhất quán.
3. Thực hiện các phép KDF verify **ngoài transaction khóa DB dài** nếu kiến trúc cho phép, và tạo hash mới.
4. Bắt đầu transaction; **khóa bản ghi tài khoản hoặc CAS** theo `credential_version`; nếu version đã thay đổi thì **rollback**, tải lại history và kiểm tra reuse lại từ đầu.
5. Trong **cùng transaction**, chuyển hash cũ vào history, cập nhật current, tăng version, cắt history vượt giới hạn, đánh dấu reset token đã dùng nếu áp dụng và ghi outbox intent cần thiết.
6. Commit; chỉ sau commit mới báo “đổi mật khẩu thành công” và gửi thông báo.

```mermaid
sequenceDiagram
    participant U as Người dùng
    participant A as Auth service
    participant DB as Database
    U->>A: Đổi/reset mật khẩu
    Note over A: Xác minh quyền đổi trước
    A->>DB: Đọc current, history, version = 7
    DB-->>A: Snapshot phiên bản 7
    Note over A: Verify ứng viên với history; tạo hash mới
    A->>DB: Transaction: kiểm tra version = 7
    alt Version chưa đổi
        DB-->>A: Version hợp lệ
        A->>DB: Lưu hash cũ vào history + hash mới + version 8
        A->>DB: Consume reset token/outbox theo policy, commit
        DB-->>A: Commit OK
        A-->>U: Đổi mật khẩu thành công
    else Version đã đổi
        DB-->>A: Conflict, không commit
        Note over A: Reload và kiểm tra lại; không ghi đè mù quáng
        A-->>U: Thử lại an toàn / yêu cầu mới
    end
```

### 8.2. Mã giả transaction

```text
candidate_hash = prepare_new_verifier(new_password, snapshot)

BEGIN TRANSACTION
  SELECT credential_version, password_hash
  FROM users
  WHERE id = :user_id
  FOR UPDATE;

  if credential_version != snapshot.credential_version:
      ROLLBACK; reload_and_revalidate_history()

  INSERT INTO password_history(
      user_id, sequence_no, encoded_verifier, superseded_at, policy_version
  ) VALUES (
      :user_id, :next_seq, :old_current_hash, :now, :policy_version
  );

  UPDATE users
  SET password_hash = :candidate_hash,
      credential_version = credential_version + 1,
      password_changed_at = :now
  WHERE id = :user_id;

  DELETE old_history_rows_beyond_limit_for_user;
  CONSUME_RESET_TOKEN_IF_RESET_FLOW;
  ENQUEUE_SESSION_REVOCATION_AND_SECURITY_NOTIFICATION_IF_REQUIRED;
COMMIT
```

Đây là **mã giả**, không phải SQL chạy trực tiếp: cách bảo đảm commit nguyên tử của bảng history và token phụ thuộc công nghệ. Nếu session store nằm ngoài DB, cần cơ chế **outbox/reconciliation** và không được khẳng định “mọi phiên đã thu hồi” trước khi hoàn tất.

**Không dùng `SELECT` rồi `UPDATE` không có khóa/version như một bảo đảm concurrency.** Đồng thời, không giữ khóa DB trong nhiều lần verify Argon2id tốn bộ nhớ/thời gian nếu có thể tránh; dùng snapshot + optimistic concurrency là một cách cân bằng.

## 9. Reuse xuyên dịch vụ: những giới hạn không được tự vượt qua

### 9.1. Tại sao ứng dụng không thể biết mật khẩu ở dịch vụ khác?

Trong thiết kế chuẩn, mỗi dịch vụ chỉ có password verifier của chính nó, được tạo bằng salt riêng. Hai dịch vụ **không có lý do hợp lệ để chia sẻ mật khẩu rõ hoặc danh sách mật khẩu của khách hàng** nhằm kiểm tra reuse. Một nhà cung cấp không thể “tra trực tiếp mật khẩu người dùng ở Gmail/ngân hàng” nếu không có quyền truy cập và hợp đồng dữ liệu — việc cố làm như vậy sẽ xâm phạm bảo mật.

Biện pháp giảm reuse xuyên dịch vụ hiệu quả hơn:

- Khuyến khích dùng **password manager** để tạo một mật khẩu ngẫu nhiên, khác nhau cho mỗi dịch vụ.
- Khuyến khích **passkeys** hoặc xác thực chống phishing khi khả thi.
- Chặn **mật khẩu nằm trong corpus bị lộ** bằng cơ chế hạn chế tiết lộ, không gửi mật khẩu rõ đến bên thứ ba.
- Hỗ trợ MFA, rate limiting và phát hiện credential stuffing để giảm hậu quả khi mật khẩu ở dịch vụ khác bị lộ.

### 9.2. Không xây “chỉ mục hash nhanh dùng chung” để dò trùng

Một ý tưởng dễ gây hại là lưu:

```text
account_A -> SHA256(password)
account_B -> SHA256(password)
```

hoặc dùng cùng một salt cố định cho mọi tài khoản rồi so hash. Cách này tạo **dấu vân tay mật khẩu có thể liên kết** giữa người dùng và có thể kiểm tra ứng viên ngoại tuyến rất nhanh nếu dữ liệu bị lộ. Dùng SHA-1/SHA-256 trực tiếp **không phải password storage an toàn**; **không tạo cột fingerprint nhanh công khai để áp dụng reuse policy**.

#### HMAC fingerprint có khóa — một trade-off chuyên sâu, không phải mặc định

Một tổ chức đôi khi cân nhắc dùng HMAC có **khóa bí mật server-side** làm chỉ mục để so sánh bằng nhau mà không lặp nhiều KDF. Biện pháp này có rủi ro và giới hạn:

1. Nếu **DB và khóa HMAC cùng bị lộ**, kẻ tấn công có thể thử mật khẩu ứng viên **rất nhanh**, làm mất lợi ích của KDF nếu fingerprint được giữ cạnh verifier.
2. Dấu vân tay ổn định có thể liên kết cùng một mật khẩu **giữa nhiều tài khoản** và tạo dữ liệu nhạy cảm mới.
3. Key rotation, lịch sử, xóa dữ liệu và phân quyền làm vận hành phức tạp.
4. Không được dùng fingerprint này **thay thế password KDF** làm cơ chế lưu hoặc verify mật khẩu.
5. Việc triển khai chỉ phù hợp khi đã có **đánh giá bảo mật riêng**, quản lý khóa tách khỏi DB, threat model rõ và chấp nhận rủi ro.

**Khuyến nghị cơ bản cho history trong cùng tài khoản:** giữ verifier KDF được bảo vệ, giới hạn số bản và dùng **API verify**. Không chọn giải pháp HMAC nhanh chỉ vì muốn tiết kiệm vài phép verify mà bỏ qua hậu quả khi lộ dữ liệu.

### 9.3. Breached-password lookup khác password history

**Breached-password lookup** có thể sử dụng corpus chứa hash của những mật khẩu từng lộ. Với một mô hình như HIBP Pwned Passwords, ứng dụng tính SHA-1 **cục bộ**, gửi **5 ký tự hex đầu** và so **35 ký tự cuối** với danh sách trả về. Đây là **tra cứu tập dữ liệu công khai**, không phải lưu verifier mật khẩu.

- Password history: kiểm tra **ứng viên trùng mật khẩu đã dùng trong cùng tài khoản** theo lịch sử còn lưu.
- Breached-password lookup: kiểm tra **ứng viên có trong tập dữ liệu mật khẩu đã lộ**.
- Hai kết quả có thể khác nhau; một mật khẩu từng dùng ở tài khoản này **có thể chưa có trong corpus**, và một mật khẩu có trong corpus **có thể chưa từng dùng ở tài khoản này**.

Không gửi mật khẩu, full SHA-1 hoặc history verifier sang một dịch vụ ngoài để nhờ so sánh.

## 10. Các tình huống legacy, Unicode và hành vi khác nhau giữa thư viện

### 10.1. bcrypt và giới hạn 72 byte

Nhiều triển khai bcrypt lịch sử chỉ xử lý **72 byte đầu** của mật khẩu, còn một số thư viện mới từ chối đầu vào dài hơn. Vì thế hai passphrase khác nhau sau byte 72 có thể từng được bcrypt legacy coi như tương đương.

Giả sử hai chuỗi Unicode giống nhau ở 72 byte đầu nhưng có phần hậu tố khác. Nếu verifier cũ đã được tạo bằng bcrypt có hành vi **cắt 72 byte**, `checkpw` trên thư viện/thời điểm cũ có thể cho kết quả khác với một triển khai bcrypt mới. Quy tắc reuse cần dựa vào **hành vi legacy thực sự được áp dụng khi tạo verifier**, không tự cắt byte hoặc chuyển đổi chuỗi trong runtime mới để “vá” tương thích.

Nếu migration có rủi ro không xác minh được lịch sử vì giới hạn đầu vào, phải có kế hoạch **hỗ trợ/kiểm thử/khôi phục** được kiểm soát. Với ứng dụng mới, dùng Argon2id phù hợp thường giúp xử lý passphrase dài thuận lợi hơn. Không giải quyết bằng cách cắt mọi mật khẩu mới về 72 byte.

### 10.2. Unicode, khoảng trắng và byte representation

Ví dụ:

```text
"mat khau"     khác "mat khau "
"Password"     khác "password"
hai chuỗi hiển thị giống nhau có thể có byte Unicode khác nhau
```

Quy tắc reuse thường là kiểm tra **cùng dữ liệu bí mật theo contract input đã chọn**. Nếu hệ thống lưu/verify theo UTF-8 nguyên văn thì không tự `trim()`, `lower()`, thay dấu hay chuẩn hóa theo một quy tắc mới chỉ trong bước kiểm tra history.

Nếu tổ chức có chính sách Unicode normalization được xác định và kiểm thử, phải áp dụng **nhất quán** ở giai đoạn tạo verifier, verify login, đổi/reset và kiểm tra reuse. Đổi quy tắc giữa chừng có thể làm người dùng không đăng nhập được hoặc gây nhập nhằng về “cùng mật khẩu”.

### 10.3. Từ chối mật khẩu “quá giống” mật khẩu cũ

Một số chính sách muốn cấm `MauKhau2025!` → `MauKhau2026!`. **Không thể tính edit distance của hai plaintext** khi server chỉ giữ các verifier salted, trừ khi yêu cầu người dùng cung cấp mật khẩu cũ trong một luồng phù hợp và đã được xác minh.

Không nên vì nhu cầu “cấm khác một ký tự” mà lưu mật khẩu rõ, bản phục hồi được mật khẩu hoặc dấu vết plaintext của mọi lịch sử. Heuristic bắt thay đổi theo mẫu còn có thể thúc đẩy người dùng chọn mật khẩu **dễ dự đoán**, không tăng an toàn thực chất. Ưu tiên kiểm tra chính xác password history, blocklist bị lộ và hướng dẫn dùng passphrase/password manager.

## 11. Tương tác với account lockout, rate limiting và reset token

Chính sách reuse có thể làm tăng số phép KDF, nên những endpoint liên quan cần được bảo vệ:

| Vấn đề | Rủi ro | Phòng vệ |
| --- | --- | --- |
| Nhiều lượt đổi mật khẩu tự động | Mỗi request cần kiểm tra 5–6 verifier tốn CPU/RAM | Xác minh quyền trước, rate limit, giới hạn KDF concurrency |
| Nhiều tài khoản có history dài | Latency, RAM tăng và ảnh hưởng SLO | Giới hạn `HISTORY_LIMIT`, benchmark theo p95/p99 |
| History có cost bất thường | Metadata bị lỗi/cố ý sửa gây DoS | Parser và cost bounds trước khi verify |
| Kẻ tấn công cố tình kích hoạt reset | Gây spam, khóa tài khoản hoặc tiêu thụ token | Cooldown, rate limit, một lần dùng/TTL, audit |
| Phân biệt lỗi “mật khẩu đã từng dùng” trên form công khai | Lộ thông tin lịch sử mật khẩu | Chỉ kiểm tra sau khi quyền đổi/reset đã được chứng minh |
| Lỗi đọc DB/history | Cho qua policy khi không có đủ dữ liệu | Fail closed hoặc recovery theo chính sách, không coi history lỗi là rỗng |
| Hai đổi mật khẩu song song | Mất history hoặc bỏ qua mật khẩu vừa dùng | Transaction, version/CAS và revalidate khi xung đột |

**Không nên khóa tài khoản chỉ vì có nhiều lần thử đổi mật khẩu không thành công** nếu người dùng không được xác minh có thể kích hoạt những lần thử đó. Thay vào đó, phân biệt request chưa xác thực với flow hợp lệ, áp dụng quota và tín hiệu rủi ro hợp lý, đồng thời tránh account enumeration.

### 11.1. Khi mật khẩu khớp lịch sử, phản hồi thế nào?

Một thông báo hướng người dùng có thể là:

```text
Mật khẩu mới không đáp ứng chính sách vì đã được sử dụng gần đây.
Vui lòng chọn một mật khẩu khác, duy nhất và đủ dài.

Bạn có thể sử dụng trình quản lý mật khẩu để tạo và lưu mật khẩu mới.
```

Thông báo trên chỉ phù hợp trong **flow đổi/reset đã chứng minh quyền**. Đừng liệt kê “trùng mật khẩu dùng cách đây 3 tháng” hoặc hiển thị một phần mật khẩu cũ. Không cung cấp API để ai cũng thử xem một chuỗi đã từng được dùng trên tài khoản của người khác hay chưa.

### 11.2. Audit và thông báo bảo mật

Audit có thể chứa:

```text
event_type   = auth.password.change_denied
reason_code  = reuse_policy
account_ref  = internal_authorized_reference
flow_id      = server_generated_flow_id
policy_ver   = password-policy-vN
```

**Không ghi:** mật khẩu ứng viên/cũ, encoded verifier, salt, pepper, HMAC fingerprint, full SHA-1 lookup, raw reset token hay cookie. Khi đổi mật khẩu thực sự commit thành công, phát sự kiện `auth.credentials.changed`, thực thi chính sách thu hồi phiên và gửi **cảnh báo sau commit** — không báo “mật khẩu đã đổi” khi chỉ mới từ chối vì reuse.

## 12. Kiểm thử quy tắc reuse end-to-end

### 12.1. Test chức năng

| Kịch bản | Kết quả mong đợi | Bất biến quan trọng |
| --- | --- | --- |
| Mật khẩu mới trùng **current** | Từ chối | Current hash/history không đổi |
| Mật khẩu mới trùng bản cũ **gần nhất** | Từ chối | Không sinh/mất history vì yêu cầu bị từ chối |
| Mật khẩu mới trùng bản cũ **cuối cùng trong phạm vi** | Từ chối | Không lệch `HISTORY_LIMIT` |
| Mật khẩu mới khác current và mọi history | Tiếp tục các policy khác, có thể commit | Tạo salt mới và update history atomically |
| Mật khẩu trùng bản **đã hết retention** | Có thể không phát hiện qua history | Không tuyên bố “chưa từng dùng trong lịch sử” |
| Mật khẩu mới thuộc breached corpus | Từ chối theo blocklist policy | Không được xem history không trùng là đủ |
| Legacy bcrypt/Argon2id/PBKDF2 xen kẽ | Registry verify đúng mỗi format | Không tự đổi cost hoặc bỏ bản legacy |
| Verifier lịch sử bị hỏng/không hỗ trợ | Xử lý lỗi an toàn, không tiếp tục âm thầm | Không coi hash hỏng là “không trùng” |
| Candidate Unicode hoặc có dấu cách | So theo byte/normalization contract | Không trim/casefold ngầm |
| bcrypt legacy với mật khẩu dài | Theo kết quả đã được kiểm chứng với legacy | Không cắt mới tùy tiện hoặc gây khóa hàng loạt |
| Reset token hợp lệ, ứng viên bị reuse | Yêu cầu nhập lại, còn TTL và quota | Token **không bị consume** trước commit |
| Hai request đổi cùng lúc | Chỉ ghi thay đổi hợp lệ theo version | Không mất lịch sử, không bỏ qua phiên bản mới |
| Lỗi DB trước commit | Không báo đổi thành công | Trạng thái current/history/token nhất quán |
| Session/email service lỗi sau commit | Outbox/reconciliation theo chính sách | Không làm sai kết quả DB và không log mật khẩu |
| API chưa xác thực thử kiểm tra reuse | Từ chối theo quyền, không lộ kết quả | Không trở thành oracle về mật khẩu người khác |
| 100 request đổi mật khẩu đồng thời | Được kiểm soát bằng quota/concurrency | Không cạn RAM/CPU và không ghi đè dữ liệu |

### 12.2. Test lịch sử theo thứ tự

Với `HISTORY_LIMIT=3` (giả định minh họa), đặt mật khẩu qua các lần:

```text
P1 -> P2 -> P3 -> P4

Current: P4
History được giữ: P3, P2, P1
Không thể chọn lại: P4, P3, P2, P1
```

Nếu tiếp tục đổi thành công sang `P5`, history sẽ là `P4, P3, P2` và `P1` đã hết phạm vi lưu. Hệ thống **không còn chứng cứ bằng history** rằng P1 đã từng được dùng. Nếu P1 là mật khẩu bị lộ, **breached-password blocklist** vẫn có thể từ chối độc lập.

Đây là ví dụ để phát hiện lỗi off-by-one, không phải chính sách “phải giữ đúng 3 bản”.

### 12.3. Test an toàn tài nguyên và privacy

- Giả lập một history dài bất thường, cost Argon2id `m` rất lớn, bcrypt cost không được duyệt hoặc PBKDF2 iterations vô lý; phải từ chối **trước** khi chạy KDF tốn tài nguyên.
- Kiểm tra nhiều pod/node cùng đổi mật khẩu cho một tài khoản; snapshot/version phải tạo **một lịch sử nhất quán**.
- Kiểm tra trường hợp provider breached-password lookup unavailable: không coi lỗi dịch vụ là mật khẩu không có trong corpus.
- Kiểm tra audit, access log, APM, queue/DLQ, test fixture và thông báo email; không nơi nào chứa plaintext password, encoded history verifier hoặc reset token.
- Đo **p50/p95/p99**, CPU/RAM và số KDF verify cho một lần đổi mật khẩu; chọn quota và giới hạn history dựa trên môi trường thật.
- Kiểm thử nhóm người dùng cần recovery vì không nhớ mật khẩu cũ, người dùng có passkey/SSO, và rollback khi chính sách thay đổi.

## 13. Những hiểu lầm thường gặp

| Hiểu lầm | Cách hiểu đúng |
| --- | --- |
| “Hai hash khác nhau nghĩa hai mật khẩu khác nhau.” | Salt ngẫu nhiên tạo hash khác dù mật khẩu giống; dùng `verify` trên verifier cũ. |
| “Để kiểm tra reuse thì lưu một bản plaintext của mật khẩu cũ.” | Không bao giờ lưu plaintext history; lưu verifier KDF có giới hạn nếu cần. |
| “Tính SHA-256 cho mọi password rồi so là nhanh và an toàn.” | Hash nhanh là fingerprint dễ thử offline, không thay password KDF. |
| “Lưu HMAC(password) có khóa thì hết mọi nguy cơ.” | Lộ DB và khóa làm thử ngoại tuyến rất nhanh; còn rủi ro liên kết giữa tài khoản. |
| “Password history tự phát hiện trùng mật khẩu với các dịch vụ khác.” | Không có quyền truy cập hoặc bằng chứng xuyên dịch vụ; dùng mật khẩu duy nhất/password manager. |
| “Cứ có history thì phải đổi mật khẩu mỗi 90 ngày.” | Không; quy tắc reuse khác hẳn ép rotation định kỳ không có căn cứ. |
| “Giữ mọi verifier cũ mãi mãi thì an toàn hơn.” | Tăng bề mặt mật khẩu có thể bị thử offline và chi phí lưu trữ/kiểm chứng. |
| “Chỉ kiểm tra 5 history, không cần current.” | Phải kiểm tra **cả current** để không cho dùng lại mật khẩu đang dùng. |
| “Verifer lỗi thì bỏ qua vì user không thể trùng.” | Không; lỗi dữ liệu không phải mismatch. Cần fail closed/recovery theo policy. |
| “Tăng cost của lịch sử bằng cách sửa số trong chuỗi hash.” | Không; chỉ tạo được hash mới từ mật khẩu tương ứng và salt mới. |
| “bcrypt luôn so khớp mọi byte của passphrase dài.” | Hành vi legacy có giới hạn 72 byte; cần kiểm chứng từng phiên bản. |
| “Không trùng history nghĩa mật khẩu an toàn.” | Vẫn cần blocklist mật khẩu lộ, kiểm soát độ dài, MFA và chống thử đoán. |
| “Đổi mật khẩu bị từ chối vẫn nên dùng hết reset token.” | Thường không consume token trước commit; vẫn phải áp TTL/quota. |
| “Chỉ cần đọc history một lần, không cần CAS.” | Hai thao tác đồng thời có thể ghi đè và bỏ qua history mới. |
| “Hiển thị vị trí mật khẩu cũ giúp UX.” | Có thể tiết lộ hành vi mật khẩu; dùng phản hồi chung trong flow đã xác minh. |
| “CAPTCHA và rate limit là đủ để chống reuse.” | Chúng cản bot trực tuyến; không thay chính sách lịch sử hoặc MFA/passkeys. |

## 14. Bài tập tình huống và lời giải

### Bài 1 — Hai salted hash khác nhau

**Đề:** Cùng mật khẩu được Argon2id hash hai lần với salt ngẫu nhiên khác nhau, cho hai PHC string không giống. Có thể kết luận mật khẩu khác nhau không?

**Lời giải:** **Không.** Salt khác làm digest khác; phải verify **ứng viên rõ do người dùng vừa cung cấp** với bản PHC cũ. Không so bằng `==` giữa hai hash mới/cũ.

### Bài 2 — Định nghĩa HISTORY_LIMIT

**Đề:** Policy nói “không dùng lại 5 mật khẩu trước đây”. DB giữ 5 verifier cũ. Hệ thống chỉ check 5 bản cũ và cho phép người dùng nhập lại mật khẩu đang dùng. Lỗi gì?

**Lời giải:** Bỏ quên **current verifier**. Cần kiểm tra current **cộng 5 lịch sử** hoặc mô tả chính sách thống nhất nếu tổng 5 bao gồm current. Kiểm thử trường hợp current và bản xa nhất trong phạm vi.

### Bài 3 — Reuse xuyên dịch vụ

**Đề:** Sản phẩm muốn kiểm tra xem mật khẩu mới có giống mật khẩu tại email cá nhân của khách hàng không và định yêu cầu họ cung cấp mật khẩu email. Có nên làm vậy?

**Lời giải:** **Không.** Ứng dụng không nên thu thập mật khẩu của dịch vụ khác. Khuyến khích password manager tạo mật khẩu riêng, MFA/passkeys và dùng breached-password blocklist theo phương pháp giảm tiết lộ.

### Bài 4 — Cột SHA-256 để tăng tốc

**Đề:** Để tránh 6 lần verify Argon2id, nhóm lưu `sha256(candidate_password)` trong một cột cho mọi user. Rủi ro?

**Lời giải:** Đây là một fingerprint **nhanh và không có salt riêng**, có thể bị thử ngoại tuyến và liên kết password trùng giữa tài khoản nếu lộ DB. Không dùng làm verifier hoặc chỉ mục reuse mặc định; benchmark và cân nhắc giới hạn history, quota/KDF concurrency thay vì đánh đổi bảo mật.

### Bài 5 — Force rotation định kỳ

**Đề:** Nhóm cho rằng có lịch sử mật khẩu thì nhất định phải ép đổi mỗi tháng. Đúng không?

**Lời giải:** Không. **History** chỉ kiểm soát lựa chọn khi đổi; **rotation** là quyết định tách biệt. Không nên ép đổi mật khẩu định kỳ tùy tiện khi không có bằng chứng compromise hoặc ràng buộc cụ thể, vì dễ thúc đẩy mẫu mật khẩu dự đoán được.

### Bài 6 — Hash bcrypt lịch sử

**Đề:** Current là Argon2id, history có bcrypt legacy. Dev chỉ chạy `argon2.verify` cho tất cả, gặp hash bcrypt thì coi là không trùng. Hậu quả?

**Lời giải:** Có thể **bỏ qua reuse** với mật khẩu cũ. Cần registry verifier đúng từng thuật toán/format, kiểm tra phiên bản và hành vi 72-byte legacy; nếu không hỗ trợ phải có chính sách xử lý an toàn, không coi lỗi là mismatch.

### Bài 7 — Concurrent password change

**Đề:** Hai thao tác đổi mật khẩu đọc cùng current hash rồi cùng cập nhật bảng current/history. Một request ghi đè request kia. Sửa thế nào?

**Lời giải:** Đọc snapshot/version, verify ngoài transaction dài nếu phù hợp, cập nhật current/history/phiên bản **nguyên tử** qua lock/CAS. Nếu version đã thay đổi, rollback và đánh giá lại history mới; không ghi đè mù quáng.

### Bài 8 — Reset bị từ chối vì reuse

**Đề:** Người dùng mở reset link hợp lệ, nhập mật khẩu nằm trong history. Hệ thống từ chối nhưng đánh dấu token đã dùng. Có đúng không?

**Lời giải:** Không hợp lý trong nhiều thiết kế. Chỉ consume token reset khi **thay đổi mật khẩu thành công** trong transaction; khi ứng viên không đạt policy cho nhập lại trong TTL và quota. Cần bảo vệ token khỏi thử nhiều lần có chủ ý.

### Bài 9 — Thời gian kiểm tra lịch sử

**Đề:** Có 1 verifier hiện tại và 5 verifier cũ, mỗi lần verify trung bình 80 ms trong một phép đo minh họa. Phần verify tối đa khoảng bao lâu nếu làm tuần tự?

**Lời giải:** `(1 + 5) × 80 ms = 480 ms`, **chưa tính** tạo hash mới, blocklist, DB và MFA. Đây chỉ là ước lượng minh họa; benchmark p95/p99, CPU/RAM và giới hạn concurrency trên hệ thống thật.

### Bài 10 — Chứng cứ phạm vi history

**Đề:** Policy giữ 3 hash trước đây, đã chuyển P1→P2→P3→P4→P5, giờ P1 không còn trong DB. Hệ thống có được trả “P1 chưa từng được dùng” không?

**Lời giải:** Không. Chỉ có thể nói **không tìm thấy trong lịch sử còn giữ**. Đó không phải bằng chứng rằng P1 chưa từng được dùng hoặc chưa lộ. Breached-password blocklist, chính sách chiều dài và MFA vẫn là các lớp độc lập.

### Bài 11 — Password history sau DB breach

**Đề:** Tài khoản hiện dùng Argon2id cost cao nhưng history có PBKDF2 ít vòng và bcrypt cost thấp. Vì history không còn dùng để login, có thể để nguyên mãi không?

**Lời giải:** Không nên mặc định như vậy. Nếu bị lấy cắp, các verifier cũ **vẫn có thể bị dò ngoại tuyến** và mật khẩu đó có thể dùng ở nơi khác. Cần retention giới hạn, bảo vệ DB/backup và chính sách di trú/loại bỏ history yếu; không thể tăng cost chỉ bằng sửa metadata.

### Bài 12 — Unicode và khoảng trắng

**Đề:** Mật khẩu mới có dấu cách ở cuối; ứng dụng login lưu/verify nguyên byte nhưng history-check lại gọi `strip()`. Vấn đề gì?

**Lời giải:** Hai bước đang đánh giá **hai chuỗi khác nhau**, tạo sai lệch reuse và có thể khiến người dùng khó hiểu. Dùng một contract xử lý mật khẩu nhất quán; không trim/lowercase/chuẩn hóa ngầm khi policy không yêu cầu.

## 15. Checklist triển khai và tiêu chí hoàn thành

- [ ] Đã xác định rõ phạm vi chính sách reuse: **current**, bao nhiêu verifier cũ, thời hạn lưu và lý do lựa chọn.
- [ ] Không nhầm reuse trong cùng tài khoản với reuse xuyên dịch vụ hoặc kiểm tra mật khẩu nằm trong corpus bị lộ.
- [ ] Không lưu plaintext, SHA-1/SHA-256 nhanh hoặc Base64 của mật khẩu làm history.
- [ ] History dùng **encoded verifier** đầy đủ thuật toán, version, cost, salt và digest, có quyền truy cập tối thiểu.
- [ ] Kiểm tra ứng viên bằng **password KDF verify** theo từng verifier đã lưu, không so chuỗi hash mới/cũ.
- [ ] Có registry đã kiểm thử cho Argon2id, bcrypt, scrypt, PBKDF2 legacy; xác định đúng giới hạn bcrypt 72 byte.
- [ ] History sai/hỏng hoặc verifier không được hỗ trợ **không bị diễn giải như mismatch**.
- [ ] Đã giới hạn số bản history và số lần KDF verify, kiểm soát m/t/p/iterations/cost, CPU/RAM và concurrency.
- [ ] Đã cân bằng rủi ro lưu hash lịch sử với lợi ích chống reuse; có retention, xóa dữ liệu và kiểm soát backup.
- [ ] Đã kiểm tra quyền đổi/reset (session/re-auth/MFA/reset token), tránh endpoint công khai lộ lịch sử mật khẩu.
- [ ] Khi đổi/reset thành công, history/current/version/token/outbox được cập nhật theo transaction hoặc quy trình khôi phục được duyệt.
- [ ] Có **CAS/version recheck** để không bỏ qua history khi hai request đổi mật khẩu đồng thời.
- [ ] Không consume reset token hoặc báo đổi mật khẩu thành công khi ứng viên bị từ chối/transaction thất bại.
- [ ] Có kiểm tra riêng về mật khẩu bị lộ, độ dài/khả năng đoán, hướng dẫn password manager và MFA/passkeys.
- [ ] Không áp đặt periodic rotation chỉ vì có password history, trừ khi có ràng buộc thực sự.
- [ ] Unicode/UTF-8 normalization được xử lý nhất quán ở login, history verify, đổi và reset.
- [ ] Không đưa password, hash, fingerprint, token, salt/pepper vào log, audit, metrics, exception, email hoặc trace.
- [ ] Có test reuse current/history cuối phạm vi, legacy, lỗi history, concurrent update, reset, provider outage và tải cao.
- [ ] Đã đo p50/p95/p99 cùng CPU/RAM để tránh tạo điểm DoS ở endpoint đổi/reset mật khẩu.

**Tiêu chí hoàn thành:** Bạn giải thích được vì sao **quy tắc reuse** là một chính sách vòng đời mật khẩu chứ không phải thuật toán hash, dùng **verifier có salt để kiểm tra ứng viên với từng mật khẩu lịch sử**, không lưu plaintext/fingerprint nhanh và không ép rotation vô lý; đồng thời thiết kế được cập nhật current/history an toàn trước lỗi, tấn công trực tuyến, di trú thuật toán và giao dịch đồng thời.

### Tài liệu tham khảo

- [NIST SP 800-63B — Authentication and Lifecycle Management](https://pages.nist.gov/800-63-4/sp800-63b.html): hướng dẫn về mật khẩu do người dùng chọn, blocklist và thay đổi khi có dấu hiệu compromise.
- [OWASP Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html): thay đổi mật khẩu, reauthentication, chống account enumeration và bảo vệ phiên.
- [OWASP Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html): Argon2id, bcrypt, scrypt, PBKDF2, salt, cost, pepper và nâng cấp hash.
- [OWASP Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html): token reset, giới hạn dùng một lần, TTL và đổi mật khẩu an toàn.
- [OWASP Credential Stuffing Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Credential_Stuffing_Prevention_Cheat_Sheet.html): bảo vệ khi mật khẩu bị tái sử dụng hoặc lộ ở dịch vụ khác.
- [argon2-cffi documentation](https://argon2-cffi.readthedocs.io/): `PasswordHasher.verify`, cấu hình Argon2id, salt và cost.
- [Python bcrypt (pyca/bcrypt)](https://github.com/pyca/bcrypt): hành vi phiên bản bcrypt và giới hạn đầu vào.
