# Yêu cầu mật khẩu hiện tại

Trong một hệ thống cho phép đăng nhập bằng mật khẩu, **đổi mật khẩu khi đã đăng nhập** là thao tác nhạy cảm: nó thay đổi bí mật dùng để xác thực tài khoản ở những lần sau. Người đang giữ cookie hoặc access token hợp lệ **chưa chắc là chủ tài khoản hợp pháp**. Phiên có thể bị đánh cắp, thiết bị bị bỏ quên khi chưa khóa màn hình hoặc trình duyệt có thể bị người khác sử dụng. Bởi vậy, một thiết kế đổi mật khẩu thường yêu cầu người dùng **nhập lại mật khẩu hiện tại** (*current password*, *reauthentication*) ngay trước khi chấp nhận mật khẩu mới.

Bài **“Yêu cầu mật khẩu hiện tại”** thuộc chương **Đổi mật khẩu** của module `SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING`. Bài tập trung vào mục đích và giới hạn của bước xác minh mật khẩu cũ; cách tích hợp với **Argon2id, bcrypt, scrypt, PBKDF2**, salt và work factor; thiết kế luồng đổi an toàn trước đánh cắp phiên, đoán mật khẩu trực tuyến, lỗi database và các yêu cầu đổi đồng thời.

> **Nguyên tắc:** Với luồng **đổi mật khẩu thông thường của tài khoản đã có mật khẩu**, hãy xác minh mật khẩu hiện tại bằng **hash đã lưu** trước khi ghi mật khẩu mới. Nhưng **không được dùng yêu cầu này để chặn quy trình quên mật khẩu**: khi không biết mật khẩu cũ, người dùng cần một luồng **khôi phục tài khoản** độc lập, với bằng chứng và kiểm soát phù hợp.

## 1. Vì sao một phiên đăng nhập chưa đủ?

Một phiên đăng nhập là bằng chứng rằng **đã có một quá trình xác thực** tại một thời điểm trước đó. Nó không bảo đảm người gửi request hiện tại chính là người đã xác thực lúc ban đầu. Xét ba tình huống:

1. **Cookie phiên bị đánh cắp:** đối thủ dùng cookie của chủ tài khoản và mở trang cài đặt. Nếu đổi mật khẩu chỉ cần phiên hợp lệ, đối thủ có thể thay mật khẩu để khóa người dùng thật khỏi tài khoản.
2. **Thiết bị đã đăng nhập bị dùng chung:** người khác ngồi trước một trình duyệt đang mở, chưa có mật khẩu hệ điều hành hoặc biện pháp khóa màn hình phù hợp.
3. **Phiên tồn tại quá lâu:** người dùng đăng nhập từ nhiều ngày trước; mức độ tin cậy của một phiên cũ có thể thấp hơn mức cần thiết cho thay đổi thông tin xác thực.

Yêu cầu nhập lại mật khẩu hiện tại đặt thêm một **bằng chứng người gửi đang biết bí mật hiện tại**. Nó làm một số cuộc tấn công chiếm quyền thông qua phiên bị lộ khó hơn, nhưng không phải lớp bảo vệ tuyệt đối: mã độc đánh cắp bàn phím, trang phishing hoặc XSS có thể lấy thông tin được người dùng nhập; một đối thủ đã biết mật khẩu cũ vẫn có thể vượt qua bước này nếu thiếu các kiểm soát khác.

### 1.1. Phân biệt các luồng liên quan

| Luồng | Người dùng có biết mật khẩu hiện tại? | Cần xác minh điều gì trước khi thay đổi? |
| --- | --- | --- |
| **Đổi mật khẩu trong phần cài đặt tài khoản** | Thông thường **có** | Phiên/tài khoản hợp lệ; mật khẩu hiện tại hoặc bước xác thực lại mạnh theo chính sách; mật khẩu mới hợp lệ |
| **Quên mật khẩu** | Có thể **không** | Bằng chứng khôi phục từ kênh/thiết bị được phép, token một lần và kiểm soát rủi ro |
| **Đổi mật khẩu do quản trị viên hỗ trợ** | Không nhất thiết | Ủy quyền rõ ràng, quy trình đặc quyền, ghi nhận/audit, thường cấp cơ chế thiết lập mật khẩu mới thay vì biết mật khẩu cũ |
| **Đăng nhập bằng SSO hoặc passkey và chưa từng đặt mật khẩu nội bộ** | Không có “mật khẩu hiện tại” phù hợp | Xác thực lại bằng cơ chế của nhà cung cấp danh tính/passkey hoặc phương thức mạnh đã đăng ký |
| **Đổi mật khẩu theo chính sách bắt buộc sau sự cố** | Có thể có hoặc không | Quy trình đã xác định theo mức độ rủi ro; có thể đòi bước recovery/step-up bổ sung |

**Không đặt câu hỏi bảo mật yếu** hoặc chỉ yêu cầu ngày sinh, email hay mã số dễ đoán làm thay thế mặc định cho mật khẩu hiện tại. Nếu người dùng không biết mật khẩu hiện tại, phải chuyển sang quy trình khôi phục có đánh giá nguy cơ, chứ không âm thầm bỏ qua bước xác minh chỉ vì họ đã có session.

## 2. Mục tiêu bảo mật và những giới hạn của mật khẩu hiện tại

Yêu cầu mật khẩu hiện tại giúp:

- **Giảm nguy cơ đổi mật khẩu chỉ bằng cookie phiên bị lộ**.
- **Tăng bảo đảm xác thực ngay trước thao tác nhạy cảm** mà không phụ thuộc hoàn toàn vào thời gian đăng nhập lần đầu.
- **Phát hiện việc người dùng không còn nhớ bí mật hiện hành** và định hướng sang kênh khôi phục thay vì ghi đè thông tin xác thực tùy ý.
- **Tạo điểm áp dụng kiểm soát rủi ro** như xác thực đa yếu tố (*MFA*) bổ sung, kiểm tra thiết bị hoặc thông báo bảo mật.

Nó **không**:

- Bảo vệ đầy đủ khỏi **phishing**, mã độc/keylogger hay XSS đọc được trường mật khẩu.
- Thay thế **CSRF protection** cho request đổi mật khẩu dựa trên cookie.
- Thay thế việc dùng **Argon2id/scrypt/bcrypt/PBKDF2 với salt riêng** để lưu hash; dù có yêu cầu current password, hash yếu bị lộ vẫn có thể bị crack ngoại tuyến.
- Làm biến mất nhu cầu quản lý phiên, thông báo thay đổi, đặt lại mật khẩu và quy trình khôi phục tài khoản.
- Bảo đảm rằng **không thể chiếm tài khoản** nếu đối thủ đã biết cả mật khẩu và các yếu tố xác thực khác.

### 2.1. Rủi ro cần mô hình hóa

| Đối thủ hoặc điều kiện | Tác động tới đổi mật khẩu | Biện pháp bổ trợ |
| --- | --- | --- |
| Chỉ có cookie phiên | Có thể gửi request như người đã đăng nhập | Reauthentication, CSRF control, kiểm soát thời gian xác thực gần nhất |
| Biết mật khẩu nhưng không có MFA | Có thể thử đăng nhập/đổi nếu chiếm được phiên | MFA, kiểm soát đăng nhập, rate limit, thông báo |
| Có quyền chạy JavaScript qua XSS | Có thể đọc/truyền dữ liệu nhạy cảm hoặc thao tác như người dùng | Phòng XSS, CSP phù hợp, chống chèn mã và thiết kế session |
| Có database hash bị lộ | Có thể thử mật khẩu ngoại tuyến | Password KDF chuyên dụng, salt, work factor, xử lý sự cố |
| Truy cập được email khôi phục | Có thể lạm dụng luồng reset nếu không đủ kiểm soát | Token ngắn hạn, một lần, xác minh kênh và bước bổ sung tùy rủi ro |
| Lỗi DB hoặc race giữa các thao tác đổi | Có thể làm sai phiên bản credential hoặc trả kết quả mơ hồ | Transaction, cập nhật có điều kiện, audit và đối soát |

## 3. Luồng đổi mật khẩu đúng thứ tự

Một thiết kế cơ bản có ba trường nhận từ người dùng: **mật khẩu hiện tại**, **mật khẩu mới** và, nếu UI cần, **xác nhận mật khẩu mới**. Tuy nhiên server không nên tin vào việc frontend đã kiểm tra xong; tất cả điều kiện quan trọng vẫn phải được xác minh ở phía máy chủ.

```mermaid
flowchart TD
    A[Request đổi mật khẩu qua TLS] --> B[Kiểm tra session và CSRF]
    B --> C[Rate limit, kiểm tra kích thước đầu vào]
    C --> D[Đọc account và hash hiện hành]
    D --> E{Account có mật khẩu nội bộ?}
    E -->|Không| F[Đi tới luồng step-up/recovery phù hợp]
    E -->|Có| G[Verify mật khẩu hiện tại với hash đã lưu]
    G --> H{Khớp?}
    H -->|Không| I[Từ chối, không đổi credential]
    H -->|Lỗi hệ thống| J[Fail closed và báo lỗi dịch vụ an toàn]
    H -->|Có| K[Kiểm tra mật khẩu mới và chính sách MFA/rủi ro]
    K --> L[Băm mật khẩu mới, salt mới, cost hiện hành]
    L --> M[Cập nhật credential có điều kiện trong transaction]
    M --> N{Ghi thành công?}
    N -->|Không| O[Không tuyên bố đổi thành công, xử lý race/lỗi]
    N -->|Có| P[Thu hồi hoặc cập nhật phiên, gửi thông báo an toàn]
```

Thứ tự chi tiết có thể điều chỉnh để tránh công việc KDF không cần thiết. Ví dụ kiểm tra độ dài và định dạng request, rate limit và CSRF nên thực hiện **trước** các phép hash tốn CPU/RAM; cũng cần hạn chế việc gọi KDF khi input quá lớn. Nhưng server chỉ được **ghi hash mới** khi đã xác minh đủ điều kiện và trạng thái tài khoản hiện hành.

### 3.1. Các bất biến

\[
\begin{aligned}
\text{Không verify được current password}&\Rightarrow\text{không đổi credential};\\
\text{Verify current password sai}&\Rightarrow\text{không tạo bản ghi hash mới};\\
\text{New password được chấp nhận}&\Rightarrow\text{hash bằng salt mới và cost hiện hành};\\
\text{Credential đã thay đổi đồng thời}&\Rightarrow\text{không ghi đè bản ghi mới};\\
\text{Không chắc commit thành công}&\Rightarrow\text{không khẳng định đổi mật khẩu thành công}.
\end{aligned}
\]

Đây là **điều kiện thiết kế cần thực thi** ở application, repository, transaction và session layer, không tự động đúng chỉ vì có endpoint `PATCH /password`.

## 4. Xác minh mật khẩu hiện tại bằng hash đã lưu

Ứng dụng không nên có trường `current_password_plaintext` trong database. Với một hệ thống dùng Argon2id, luồng đúng là:

```text
Tạo tài khoản:
  current_password
      + salt_ngẫu_nhiên_1
      + Argon2id(m, t, p)
      -> encoded_hash_1
  database lưu encoded_hash_1

Đổi mật khẩu:
  current_password_vừa_nhập
      + encoded_hash_1 đã lưu
      -> thư viện verify -> MATCH hoặc MISMATCH

Nếu MATCH và các chính sách khác đạt:
  new_password
      + salt_ngẫu_nhiên_2
      + Argon2id(mới, t_mới, p_mới)
      -> encoded_hash_2
  database thay encoded_hash_1 bằng encoded_hash_2 có điều kiện
```

**Salt không phải bí mật**; việc có salt ngẫu nhiên riêng cho từng lần tạo hash làm hai hash của cùng mật khẩu thường khác nhau. Salt dùng để verify **là salt gắn với hash cũ**, không sinh salt mới rồi so sánh chuỗi hash bằng phép `==`.

### 4.1. Phân biệt lỗi mật khẩu và lỗi thực thi

| Tình huống | Ý nghĩa nội bộ | Hành động phù hợp |
| --- | --- | --- |
| Mật khẩu cũ không khớp với hash hợp lệ | `CURRENT_PASSWORD_MISMATCH` | Từ chối đổi; áp dụng rate limit và phản hồi phù hợp |
| Hash hỏng hoặc bị cắt | `INVALID_STORED_HASH` | Không sửa hash từ đầu vào chưa xác minh; xử lý dữ liệu/khôi phục |
| Định dạng cũ chưa được hỗ trợ | `UNSUPPORTED_SCHEME` | Không fallback sang hash nhanh; migration hoặc recovery có kiểm soát |
| Lỗi KDF/không đủ RAM | `PASSWORD_VERIFY_ERROR` | Không đổi; đánh dấu sự cố dịch vụ |
| Database không khả dụng | `CREDENTIAL_STORE_UNAVAILABLE` | Không đoán trạng thái mật khẩu; xử lý lỗi, retry/đối soát an toàn |
| Mật khẩu cũ đúng nhưng policy mới không đạt | `NEW_PASSWORD_REJECTED` | Không ghi hash; giải thích yêu cầu mới ở mức phù hợp |
| Mật khẩu cũ đúng nhưng bị thay ở luồng khác | `CREDENTIAL_VERSION_CONFLICT` | Không ghi đè; yêu cầu xác thực lại bằng bản ghi hiện tại |

Không nên viết `except Exception: return "Mật khẩu hiện tại không đúng"`. Lỗi tài nguyên hoặc hash hỏng không chứng minh người dùng nhập sai. Tầng HTTP có thể hạn chế chi tiết để tránh lộ dữ liệu; tầng quan sát nội bộ vẫn cần mã lỗi chính xác.

## 5. Ví dụ Python: adapter kiểm tra current password với Argon2id

Ví dụ sử dụng `argon2-cffi` trong môi trường Python. Có thể cài bằng `python -m pip install argon2-cffi`. Tham số ở đây chỉ nhằm **minh họa API** và cần benchmark trên hạ tầng thực trước khi dùng cho hệ thống production.

```python
from enum import Enum, auto

from argon2 import PasswordHasher
from argon2.exceptions import (
    InvalidHashError,
    VerificationError,
    VerifyMismatchError,
)
from argon2.low_level import Type


class VerifyOutcome(Enum):
    MATCH = auto()
    MISMATCH = auto()
    INVALID_HASH = auto()
    ERROR = auto()


password_hasher = PasswordHasher(
    type=Type.ID,       # Argon2id
    memory_cost=65536,  # KiB; 64 MiB cho mỗi phép băm, minh họa
    time_cost=3,
    parallelism=1,
    salt_len=16,
)


def verify_current_password(
    current_password: str,
    encoded_hash: str,
) -> VerifyOutcome:
    if not isinstance(encoded_hash, str) or len(encoded_hash) > 512:
        return VerifyOutcome.INVALID_HASH

    # Chỉ là tiền kiểm tra cú pháp; phải bảo vệ tính toàn vẹn metadata
    # và giới hạn cost/format được phép TRƯỚC phép KDF tốn RAM.
    if not encoded_hash.startswith("$argon2id$"):
        return VerifyOutcome.INVALID_HASH

    try:
        password_hasher.verify(encoded_hash, current_password)
        return VerifyOutcome.MATCH
    except VerifyMismatchError:
        return VerifyOutcome.MISMATCH
    except InvalidHashError:
        return VerifyOutcome.INVALID_HASH
    except VerificationError:
        return VerifyOutcome.ERROR
    except (MemoryError, OSError):
        return VerifyOutcome.ERROR


def make_new_password_hash(new_password: str) -> str:
    # Thư viện tự tạo salt ngẫu nhiên mới mỗi lần.
    return password_hasher.hash(new_password)
```

**Thứ tự bắt ngoại lệ có ý nghĩa:** trong những phiên bản phổ biến của `argon2-cffi`, `VerifyMismatchError` là một dạng `VerificationError`. Bắt `VerificationError` trước sẽ nuốt nhánh mismatch và làm phân loại lỗi sai. Trong production nên pin phiên bản thư viện, kiểm thử contract của exception và có xử lý lỗi không lường trước ở ranh giới service/request để **không cấp phiên hoặc ghi credential**.

Hàm ví dụ dành cho chuỗi Argon2id. Nếu record cũ dùng **bcrypt, scrypt hoặc PBKDF2**, phải điều phối đến đúng verifier theo một danh sách scheme lịch sử **được phê duyệt**; không đổi tiền tố hash, không đoán algorithm từ số ký tự và không tự fallback sang MD5.

### 5.1. Vì sao không ghi mật khẩu cũ thành hash mới?

Khi đổi mật khẩu, có hai thao tác khác nhau:

- **Verify** mật khẩu cũ với hash đang lưu để chứng minh người dùng biết bí mật hiện tại.
- **Hash** mật khẩu mới để thay thế record sau khi kiểm tra đầy đủ.

Đừng lưu cả hai mật khẩu, đừng hash mật khẩu cũ rồi ghi lại thay vì new password, và đừng sửa tham số cost trong PHC string cũ để giả vờ nâng cấp. Mỗi lần **tạo hash mới** cần salt mới và công việc KDF theo chính sách.

## 6. Chính sách chấp nhận mật khẩu mới

Kiểm tra mật khẩu hiện tại là điều kiện để **cho phép thay đổi**, không phải tiêu chuẩn đánh giá **độ mạnh mật khẩu mới**. Một thiết kế tốt áp dụng chính sách mật khẩu độc lập:

1. **Độ dài và passphrase:** hỗ trợ mật khẩu dài, mật khẩu do password manager tạo và passphrase; không bắt người dùng thay đổi theo các quy tắc ký tự gây khó nhớ mà không có lợi ích tương xứng.
2. **Mật khẩu đã lộ:** kiểm tra với nguồn dữ liệu vi phạm/đánh giá an toàn phù hợp; tránh gửi mật khẩu bản rõ tới một dịch vụ bên ngoài mà không có thiết kế bảo mật được duyệt.
3. **Giới hạn kích thước hợp lý:** chặn request quá lớn trước KDF; không âm thầm cắt ngắn mật khẩu, đặc biệt với bcrypt và giới hạn byte của nhiều triển khai.
4. **Unicode nhất quán:** nếu áp dụng normalization, phải nhất quán giữa đăng ký, đăng nhập và đổi mật khẩu. Không tự ý `trim()` hay viết thường một mật khẩu mà người dùng không biết.
5. **Mật khẩu mới khác mật khẩu hiện tại:** có thể yêu cầu theo chính sách, nhưng kiểm tra bằng **API verify hash cũ với mật khẩu mới** hoặc cơ chế tương đương an toàn; không so sánh hash mới với hash cũ vì salt khác.
6. **Xác nhận mật khẩu mới:** nếu có trường `confirm_new_password`, kiểm tra ở server; khuyến khích người dùng dùng password manager và hỗ trợ paste.

Khi từ chối mật khẩu mới do chính sách, không tiết lộ thông tin nhạy cảm về hash hiện tại, không lưu mật khẩu mới vào log và không thay đổi credential cũ. Xử lý `NEW_PASSWORD_REJECTED` tách biệt với `CURRENT_PASSWORD_MISMATCH` để hỗ trợ người dùng đúng vấn đề.

### 6.1. Phân biệt xác nhận mật khẩu mới với current password

`confirm_new_password` chỉ giúp phát hiện lỗi gõ **mật khẩu mới**; bất cứ ai có quyền thao tác UI cũng có thể điền hai ô giống nhau. Nó **không chứng minh** người thao tác biết mật khẩu hiện tại. Vì vậy không thay thế `current_password` bằng `confirm_new_password`.

### 6.2. Không dùng password history một cách tùy tiện

Một số tổ chức cấm dùng lại các mật khẩu gần đây. Nếu thật sự cần, lịch sử phải giữ **hash có salt và tham số riêng**, không lưu plaintext hay digest nhanh kiểu SHA-256/MD5. Cơ chế kiểm tra phải được thiết kế để không lộ/khôi phục mật khẩu cũ, đánh giá chi phí KDF bổ sung và tuân thủ chính sách quyền riêng tư/retention. Không mặc định tích lũy vô hạn lịch sử mật khẩu chỉ để có “thêm an toàn”.

## 7. Cập nhật database nguyên tử và chống race

Một lỗi quan trọng trong đổi mật khẩu là **TOCTOU** (*time-of-check to time-of-use*): server đã verify với hash tại thời điểm đọc nhưng đến lúc ghi thì tài khoản có thể đã đổi mật khẩu ở một request khác.

Ví dụ:

```text
T0: Request A đọc hash của mật khẩu X, credential_version = 7
T1: Request B đọc hash của mật khẩu X, credential_version = 7
T2: A verify X thành công, chuẩn bị thay bằng Y
T3: B verify X thành công, chuẩn bị thay bằng Z
T4: A UPDATE -> hash(Y), version = 8
T5: B UPDATE không kiểm tra version -> hash(Z), version = 8 hoặc 9

Hậu quả: Request B ghi đè kết quả của A dù B chỉ xác minh
        dựa trên trạng thái cũ.
```

**Giải pháp:** ghi bản ghi credential bằng **compare-and-swap** (CAS) hoặc cơ chế tương đương trong transaction, với điều kiện account/credential vẫn ở đúng phiên bản mà server đã đọc và xác minh.

### 7.1. SQL minh họa cập nhật có điều kiện

```sql
-- Pseudocode SQL kiểu PostgreSQL, tham số luôn được bind.
UPDATE account_credentials
SET password_hash = :new_encoded_hash,
    credential_version = credential_version + 1,
    password_changed_at = CURRENT_TIMESTAMP
WHERE account_id = :account_id
  AND credential_version = :expected_credential_version
  AND password_hash = :expected_old_encoded_hash
RETURNING credential_version;
```

Nếu kết quả cập nhật **0 hàng**, phải xem đó là **xung đột hoặc trạng thái account không còn thỏa điều kiện**. Không tự retry bằng cách đọc version mới rồi ghi `new_encoded_hash` mà **không xác minh lại mật khẩu hiện tại** theo record mới. Nếu một yêu cầu đổi đã đi trước, request còn lại phải được xác thực lại theo trạng thái hiện hành hoặc được xử lý bằng cơ chế đồng bộ hóa đã đánh giá.

Nếu dùng DB collation không phân biệt hoa/thường, hãy bảo đảm điều kiện CAS trên encoded hash dùng phép so sánh **chính xác byte/ký tự**; Base64 của hash phân biệt chữ hoa/thường. `credential_version` ở tầng DB cung cấp thêm khóa kiểm soát cạnh tranh hữu ích và có thể được dùng trong cơ chế thu hồi phiên.

### 7.2. Transaction và thời điểm tạo hash

Argon2id/scrypt có thể dùng hàng chục MiB RAM và mất đáng kể thời gian. Thông thường nên:

1. Đọc snapshot credential và verify mật khẩu cũ trong một luồng được giới hạn tải.
2. Kiểm tra chính sách mật khẩu mới, sau đó tạo hash mới **trước khi mở transaction ghi dài**.
3. Dùng transaction ngắn để kiểm tra điều kiện CAS, cập nhật credential, tăng version và ghi sự kiện outbox/audit phù hợp.
4. Chỉ công bố thành công khi đã có **bằng chứng commit** và mọi điều kiện nghiệp vụ được thỏa.

Nếu request timeout ngay sau khi gửi `COMMIT`, ứng dụng có thể **không biết chắc transaction đã được ghi hay chưa**. Không được vừa tuyên bố đổi mật khẩu thất bại chắc chắn vừa tự tạo thao tác ghi thay thế không có đối soát; xử lý trạng thái commit không rõ bằng mô hình operation ID/idempotency hoặc đối soát server-side theo quy trình an toàn, tránh rò tình trạng tài khoản.

### 7.3. Không đồng bộ side effect ngoài DB một cách mù quáng

Thay đổi credential có thể kéo theo thu hồi session, gửi email cảnh báo và ghi audit. Nếu email được gửi **trước commit**, người dùng có thể nhận thông báo “mật khẩu đã đổi” khi database thực tế đã rollback. Với các sự kiện bất đồng bộ, có thể ghi **outbox event trong cùng transaction**, rồi worker xử lý sau commit.

Nếu chính sách yêu cầu **thu hồi phiên ngay lập tức**, outbox bất đồng bộ một mình có thể chưa đủ. Cần thiết kế lớp kiểm tra `credential_version`/session state hoặc cơ chế revocation được áp dụng khi xác minh yêu cầu tiếp theo, đồng thời hiểu rằng access token tự chứa đã phát hành có thể vẫn hiệu lực đến khi hết hạn nếu hệ thống không có kiểm tra revocation.

## 8. Mô hình service minh họa: phân loại trạng thái rõ ràng

Pseudocode sau kết hợp bước xác minh current password với thay đổi nguyên tử. Nó mô tả trách nhiệm của tầng nghiệp vụ và **không phải endpoint có thể copy chạy production ngay**.

```text
function change_password(authenticated_session, current_password, new_password):
    enforce_TLS_and_request_size_limits()
    enforce_CSRF_protection_if_cookie_authenticated()
    rate_limit_sensitive_action(authenticated_session, request_context)

    account_id = authenticated_session.server_verified_account_id
    if account_id is None:
        return UNAUTHENTICATED

    try:
        credential = repo.load_current_credential(account_id)
    except database_unavailable:
        internal_event("CREDENTIAL_STORE_UNAVAILABLE")
        return TEMPORARILY_UNAVAILABLE

    if credential is None or credential.scheme not in APPROVED_SCHEMES:
        internal_event("CREDENTIAL_UNAVAILABLE_OR_UNSUPPORTED")
        return SECURE_RECOVERY_REQUIRED

    result = verify_using_exact_scheme(
        credential.scheme,
        credential.encoded_hash,
        current_password
    )

    if result == MISMATCH:
        record_failed_current_password_attempt_safely()
        return INVALID_CURRENT_PASSWORD

    if result != MATCH:
        internal_event("CURRENT_PASSWORD_VERIFICATION_FAILURE")
        return TEMPORARILY_UNAVAILABLE

    if not additional_step_up_policy_satisfied(authenticated_session):
        return FURTHER_AUTH_REQUIRED

    if not password_policy_accepts(new_password):
        return NEW_PASSWORD_REJECTED

    if verify_new_password_against_current_hash(new_password, credential):
        return NEW_PASSWORD_MUST_DIFFER

    try:
        new_encoded_hash = current_password_hasher.hash(new_password)
    except kdf_resource_or_execution_error:
        internal_event("NEW_PASSWORD_HASH_FAILURE")
        return TEMPORARILY_UNAVAILABLE

    updated = repo.update_if_credential_unchanged(
        account_id,
        expected_version=credential.version,
        expected_hash=credential.encoded_hash,
        replacement_hash=new_encoded_hash,
        next_scheme=CURRENT_PASSWORD_SCHEME,
        append_audit_and_revocation_event=True
    )

    if updated == CONFLICT:
        return REAUTHENTICATION_REQUIRED
    if updated != COMMITTED:
        return TEMPORARILY_UNAVAILABLE_OR_RECONCILE

    enforce_session_revocation_policy()
    return PASSWORD_CHANGED
```

**Những điểm cần lưu ý khi chuyển thành code thật:**

- `verify_new_password_against_current_hash` là **một phép verify riêng** với mật khẩu mới để kiểm tra trùng mật khẩu cũ; có thể trả lỗi hệ thống, không chỉ Boolean. Nếu chính sách không yêu cầu cấm dùng lại mật khẩu, có thể bỏ bước này.
- `record_failed_current_password_attempt_safely` không được lưu mật khẩu; cần tránh cho đối thủ khóa tài khoản bằng cách gửi liên tục mật khẩu sai.
- `updated == COMMITTED` chỉ đúng khi transaction/DB đã xác nhận commit; nếu mất kết nối đúng lúc commit phải đưa vào đối soát.
- Khi cần MFA/reauthentication bổ sung, không cấp đặc quyền thay đổi trước khi bước đó hoàn tất.
- Việc thu hồi phiên phải được thiết kế đồng bộ với account/version; không phải mọi cookie, token hoặc mobile session tự động mất hiệu lực vì một cột hash thay đổi.

## 9. Bảo vệ endpoint khỏi brute force và lạm dụng

Trường `current_password` có thể trở thành một **điểm kiểm tra mật khẩu trực tuyến**. Nếu đối thủ giữ được phiên nhưng không biết mật khẩu, họ có thể thử nhiều ứng viên để đổi mật khẩu. Mỗi phép verify Argon2id lại tiêu tốn tài nguyên máy chủ.

### 9.1. Rate limiting theo tín hiệu phù hợp

Nên áp dụng rate limit và kiểm soát rủi ro dựa trên nhiều tín hiệu:

- Account và session đang thực hiện thao tác.
- Nguồn truy cập, đặc điểm thiết bị và hành vi bất thường.
- Số lần nhập current password sai theo một chính sách có giới hạn, tránh lockout dễ bị lạm dụng.
- Mức đồng thời các phép KDF, ngân sách RAM/CPU và hàng đợi tại instance.
- Mật độ đổi mật khẩu thành công, vì request thành công lặp lại cũng có thể là dấu hiệu phiên bị chiếm.

Không thể chống hoàn toàn **dò đoán ngoại tuyến** chỉ bằng rate limiting của endpoint; khi kẻ tấn công lấy được bản sao hash, họ không gọi API nữa. Cần lưu hash bằng Argon2id/scrypt hoặc KDF được duyệt với salt và chi phí phù hợp.

### 9.2. CSRF và request integrity

Với đăng nhập dựa trên cookie, endpoint đổi mật khẩu phải có bảo vệ **CSRF** thích hợp: token chống CSRF, kiểm tra Origin/Referer khi phù hợp, SameSite và các chính sách cookie bảo vệ phiên. **SameSite không phải biện pháp duy nhất** cho mọi tình huống và không thay thế kiểm tra server-side.

Đừng dựa vào việc frontend chỉ hiển thị form sau khi người dùng bấm nút. Quyết định nhạy cảm phải nằm ở server. Việc đổi mật khẩu nên dùng phương thức request/endpoint không bị kích hoạt bởi tải trang GET thông thường.

### 9.3. Bảo vệ dữ liệu trong truyền và lưu trữ tạm

- Chỉ truyền current password và new password qua **TLS**; không đặt chúng vào URL, query string, redirect, analytics event hoặc localStorage.
- Không lưu `current_password` lâu hơn thời gian cần thiết trong service; tránh đưa nó vào queue, event, debug logs và crash report.
- Không in `new_encoded_hash` ra log. Dù không phải bản rõ, bản sao hash bị lộ vẫn có thể dùng để đoán mật khẩu ngoại tuyến.
- Nếu framework/monitoring tự chụp request body hoặc biến cục bộ, cấu hình **redaction từ nguồn** thay vì chỉ xóa vài dòng `logger.info`.
- Dùng parameter binding khi ghi DB; không nối chuỗi SQL bằng password hoặc account ID.

## 10. Xác thực lại gần thời điểm thao tác và MFA

Yêu cầu mật khẩu hiện tại là một phương án **reauthentication**. Các hệ thống có chính sách rủi ro cao có thể bổ sung MFA hoặc **step-up authentication** (nâng mức bảo đảm xác thực ngay trước thao tác).

| Tín hiệu/biện pháp | Vai trò | Điều cần thận trọng |
| --- | --- | --- |
| Current password | Chứng minh biết bí mật mật khẩu hiện hành | Không phòng được đối thủ đã biết mật khẩu |
| MFA với yếu tố đã đăng ký | Thêm bằng chứng khác ngoài mật khẩu | Kiểu yếu tố và cách recovery cần được đánh giá; tránh MFA fatigue |
| Recent authentication | Chỉ cho đổi trong cửa sổ ngắn sau một lần xác thực lại | Thời gian phải được **server xác nhận**; không tin timestamp client |
| Device/session risk | Nhận biết vị trí, thiết bị hoặc phiên bất thường | Không kết luận dựa hoàn toàn vào một tín hiệu dễ giả mạo |
| Email thông báo | Giúp chủ tài khoản phát hiện thay đổi trái phép | **Không** thay thế bước xác minh ngay trước khi đổi |
| Phê duyệt từ kênh độc lập | Có thể tăng an toàn khi rủi ro cao | Không gửi token qua kênh bị đối thủ kiểm soát rồi coi là yếu tố độc lập |

**MFA không tự động có nghĩa có thể bỏ yêu cầu current password trong mọi hệ thống.** Quyết định cho phép thay thế bằng một bước xác thực mạnh khác cần được định nghĩa như chính sách, dựa trên mô hình tài khoản, rủi ro của thao tác và khả năng khôi phục; đặc biệt đối với tài khoản passwordless hoặc liên kết nhà cung cấp danh tính, không nên hỏi một mật khẩu nội bộ không tồn tại.

### 10.1. Đừng chỉ tin “đã đăng nhập 5 phút trước”

Một session có thể bị đánh cắp ngay sau đăng nhập. Thời gian xác thực gần nhất là **tín hiệu**, không nhất thiết thay thế bằng chứng hiện tại. Nếu sản phẩm dùng chính sách “đã xác thực lại trong N phút”, thông tin này phải được quản lý phía server, gắn với account/session/loại thao tác, chống replay và không thể bị client tự sửa. Với thao tác rủi ro cao, có thể yêu cầu xác thực lại ngay cả khi session còn mới.

### 10.2. Tài khoản không có mật khẩu nội bộ

Nếu người dùng chỉ đăng nhập qua SSO hoặc passkey, trường `current_password` có thể không có ý nghĩa. Bắt họ nhập “mật khẩu hiện tại” dẫn tới UX sai và nguy cơ họ nhập mật khẩu nhà cung cấp danh tính vào ứng dụng không có quyền xử lý. Cần dùng luồng step-up của identity provider hoặc phương án reauthentication thích hợp và được hỗ trợ, rồi xác định có cho đặt mật khẩu nội bộ hay không theo chính sách sản phẩm.

## 11. Quên mật khẩu khác với đổi mật khẩu

Đây là điểm thiết yếu: yêu cầu current password **không được khiến chủ tài khoản bị khóa vĩnh viễn** nếu họ đã quên mật khẩu.

### 11.1. Đổi mật khẩu sau đăng nhập

Người dùng biết mật khẩu cũ, đang có session hợp lệ và muốn chọn mật khẩu mới. Ứng dụng xác minh current password (và yếu tố bổ sung nếu có), rồi hash mật khẩu mới với salt mới, lưu bằng CAS.

### 11.2. Đặt lại mật khẩu khi quên

Người dùng không biết mật khẩu cũ hoặc không thể đăng nhập. Hệ thống **không verify current password** mà dùng bằng chứng của **luồng khôi phục được thiết kế riêng**, chẳng hạn token reset khó đoán, tồn tại ngắn, dùng một lần, được gửi qua kênh đã đăng ký và được kiểm soát; với tài khoản nhạy cảm có thể cần biện pháp bổ sung.

Khi reset thành công:

1. Kiểm tra hiệu lực, mục tiêu và tính một-lần của bằng chứng reset theo cơ chế server-side.
2. Kiểm tra chính sách mật khẩu mới và tạo encoded hash với **salt mới**.
3. Cập nhật credential, vô hiệu hóa token reset và tăng credential version **nguyên tử** trong giao dịch/thiết kế nhất quán.
4. Thu hồi hoặc đánh giá lại các session hiện có theo chính sách; gửi thông báo tới kênh đã xác minh, không gửi mật khẩu mới.

Không được gửi mật khẩu cũ qua email, không lưu mật khẩu có thể giải mã chỉ để phục vụ “quên mật khẩu”, và không đổi hash khi token reset không hợp lệ. **Quên mật khẩu** và **đổi mật khẩu** nên có endpoint/quyền/telemetry riêng để không tạo đường vòng bỏ qua current password.

### 11.3. Vì sao “có quyền truy cập email” không tương đương current password?

Email reset là một phương thức chứng minh khả năng kiểm soát kênh đã đăng ký, không chứng minh người dùng biết mật khẩu cũ. Mức an toàn phụ thuộc bảo mật email, token, tính một lần, lifetime và các tín hiệu rủi ro khác. Thiết kế đúng thừa nhận đây là **đường khôi phục với threat model khác**, không giả vờ rằng nó đã xác minh current password.

## 12. Nên làm gì với các phiên đăng nhập sau khi đổi mật khẩu?

Đổi mật khẩu thành công làm thay đổi bí mật dùng để xác thực. Tùy mức rủi ro và chính sách, hệ thống có thể:

- **Thu hồi các phiên khác**, giữ lại phiên vừa dùng để đổi nếu đã xác thực lại đủ mạnh.
- **Thu hồi tất cả phiên**, buộc đăng nhập lại với mật khẩu mới hoặc passkey/MFA phù hợp.
- **Tăng `credential_version`** và kiểm tra phiên/token theo phiên bản khi xử lý request để không tiếp tục chấp nhận thông tin xác thực từ trước.
- Thu hồi refresh token, reset token còn hiệu lực hoặc credential liên quan theo chính sách; cân nhắc những API token/sessions đặc quyền.
- Gửi thông báo thay đổi đến địa chỉ/kênh đã xác minh, kèm đường dẫn xử lý “Tôi không thực hiện thao tác này” theo cách chống lạm dụng.

**Đổi hash trong DB không tự động vô hiệu hóa session đã phát hành.** Với JWT tự chứa còn hạn và không có cơ chế kiểm tra revocation trên backend, access token có thể tiếp tục được chấp nhận cho tới khi hết hạn. Vì vậy cần thiết kế session lifecycle và mức thu hồi phù hợp, không chỉ gọi `UPDATE password_hash`.

### 12.1. Thời điểm gửi thông báo

Nên gửi thông báo bảo mật **sau khi DB xác nhận thay đổi đã commit**. Nếu email được gửi trước transaction rồi DB rollback, người dùng nhận thông báo sai. Có thể dùng transactional outbox để bảo đảm sự kiện thay đổi được ghi cùng credential trong DB; worker xử lý sau commit và phải chịu được việc retry/ gửi trùng trong giới hạn đã thiết kế. Không bao giờ đưa mật khẩu hoặc hash vào email.

## 13. Lỗi thường gặp và cách tránh

| Lỗi | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Chỉ kiểm tra cookie/session, không yêu cầu xác thực lại | Phiên bị lộ có thể cho phép thay mật khẩu | Verify current password hoặc step-up tương đương theo chính sách |
| Dùng `confirm_new_password` thay current password | Không chứng minh biết bí mật hiện tại | Phân biệt hai trường và mục tiêu kiểm tra |
| Hash current password với salt mới rồi so chuỗi | Kết quả thường không trùng dù mật khẩu đúng | Dùng `verify` với encoded hash đã lưu |
| Lưu mật khẩu cũ bản rõ để đối chiếu | Rò rỉ toàn bộ bí mật khi DB/log bị lộ | Chỉ lưu password hash chuyên dụng |
| Mật khẩu mới được hash bằng MD5/SHA-256 khi hệ thống quá tải | Tạo bản ghi yếu, dễ bị crack ngoại tuyến | Fail closed; giới hạn tải/worker, không downgrade KDF |
| Bắt mọi exception thành “current password sai” | Che DB/KDF failure, gây lockout sai | Tách mismatch và lỗi thực thi nội bộ |
| Chấp nhận bất kỳ scheme legacy khi verify lỗi | Mở đường downgrade/logic khó kiểm soát | Allowlist scheme và migration có thời hạn |
| Cập nhật hash không kiểm tra version | Request đồng thời ghi đè mật khẩu mới | Compare-and-swap, transaction và kiểm tra trạng thái |
| Không thu hồi phiên sau đổi | Cookie/token bị lộ vẫn có thể hoạt động | Thiết kế revocation và credential version |
| Bắt current password trong luồng “quên mật khẩu” | Chủ tài khoản không thể tự khôi phục | Dùng luồng reset với bằng chứng độc lập |
| Log `current_password`/`new_password` hoặc hash | Tạo nơi lộ bí mật không cần tấn công KDF | Redaction toàn bộ pipeline log/APM |
| Chỉ kiểm tra CSRF ở frontend | Request giả mạo có thể vượt UI | Bảo vệ CSRF và ranh giới session phía server |

## 14. Kiểm thử hành vi và tình huống thực tế

Để đánh giá đầy đủ, không chỉ test “mật khẩu cũ đúng → đổi thành công”. Cần test lỗi và cạnh tranh tài nguyên.

### 14.1. Ma trận kiểm thử

| Kịch bản | Kết quả mong đợi | Không được xảy ra |
| --- | --- | --- |
| Session hợp lệ, current password đúng, new password hợp lệ | Hash mới, salt mới, commit và session policy được áp dụng | Lưu plaintext hoặc cấp phiên vượt quyền |
| Current password sai | Từ chối, giữ nguyên hash/version | Tạo new hash hoặc tăng version |
| Hash đang lưu bị hỏng | Báo lỗi xác minh nội bộ, không đổi | Coi là mismatch bình thường rồi tự sửa hash |
| DB không đọc được credential | Fail closed, trả lỗi dịch vụ an toàn | Dùng dữ liệu cache cũ để ghi đè |
| KDF hết RAM/không chạy được | Không thay đổi account, báo KDF failure | Fallback SHA-256 |
| Hai thao tác đổi đồng thời cùng đọc version | Chỉ một CAS update thành công | Request sau ghi đè request trước |
| Mật khẩu mới trùng mật khẩu cũ | Xử lý theo chính sách xác định | Chỉ so encoded hash (salt khác) rồi kết luận sai |
| Client gửi request thiếu CSRF token | Từ chối theo chính sách CSRF | Đổi mật khẩu vì có cookie |
| Đổi thành công nhưng worker email lỗi | Credential vẫn nhất quán; outbox/retry phù hợp | Rollback mật khẩu từ email side effect |
| Token/session cũ sau đổi | Thu hồi theo chính sách và kiểm tra khả năng thực thi | Mặc định mọi JWT đã vô hiệu dù không có revocation |
| Người dùng quên mật khẩu cũ | Chuyển sang reset/recovery phù hợp | Tự bỏ qua xác thực hoặc khóa người dùng vô thời hạn |
| Account passwordless/SSO | Step-up đúng nhà cung cấp/biện pháp | Bắt người dùng nhập mật khẩu nội bộ không tồn tại |

### 14.2. Tình huống A: cookie bị chiếm

Kẻ tấn công có cookie từ trình duyệt đã đăng nhập nhưng **không biết mật khẩu hiện tại**. Hệ thống chỉ yêu cầu `new_password` để đổi mật khẩu.

**Phân tích:** Cookie đủ để chiếm quyền thay đổi credential. Cần bước reauthentication, CSRF protection, rate limit và chính sách quản lý phiên. Yêu cầu current password giảm nguy cơ này, dù không phòng được trường hợp đối thủ cũng đánh cắp mật khẩu.

### 14.3. Tình huống B: salt làm hai hash khác nhau

Người dùng nhập đúng current password. Code lại gọi `hash(current_password)` để tạo chuỗi mới, rồi so bằng `==` với hash đã lưu và luôn kết luận sai.

**Phân tích:** Mỗi lần hash sinh salt mới, nên không thể so hai chuỗi như vậy. Phải gọi `verify(stored_hash, current_password)`, để thư viện dùng salt và tham số đi kèm hash cũ.

### 14.4. Tình huống C: hai tab cùng đổi mật khẩu

Tab A và tab B cùng tải hash version 4, cùng xác minh mật khẩu X. Tab A đổi thành Y trước; tab B đổi thành Z sau khi chỉ dựa trên kết quả verify cũ.

**Phân tích:** Nếu ghi `UPDATE` không có điều kiện, Z có thể ghi đè Y. Cần CAS theo `credential_version` và/hoặc encoded hash; khi conflict, tab B không được bỏ qua bước xác minh trạng thái mới.

### 14.5. Tình huống D: hash bị hỏng trong database

Khi đọc hash, dịch vụ gặp PHC string Argon2id bị cắt do cột lưu quá ngắn. Người dùng nhập current password nhưng verifier báo format không hợp lệ.

**Phân tích:** Đây là **lỗi dữ liệu**, không chứng minh current password sai. Không cấp quyền đổi, không tạo hash từ đầu vào chưa xác minh; báo mã lỗi an toàn ở nội bộ, xử lý schema/khôi phục qua kênh phù hợp.

### 14.6. Tình huống E: bị ép xác minh mật khẩu sau khi quên

Người dùng mất mật khẩu nhưng vẫn còn một phiên trình duyệt. Ứng dụng yêu cầu biết current password mới cho đổi, nhưng lại không cung cấp reset/recovery.

**Phân tích:** Thiếu đường khôi phục hợp lệ. Không nên bỏ qua current password chỉ vì đang có phiên, nhưng phải hỗ trợ luồng quên mật khẩu độc lập với bằng chứng reset phù hợp và giới hạn rủi ro.

### 14.7. Tình huống F: đổi mật khẩu nhưng token cũ còn hiệu lực

Người dùng đổi mật khẩu thành công; ứng dụng ghi hash mới nhưng không quản lý các refresh token và session đã phát hành. Kẻ tấn công đang giữ token cũ vẫn thực hiện API được.

**Phân tích:** Đổi hash không kéo theo thu hồi phiên tự động. Cần chính sách session invalidation, token revocation hoặc kiểm tra credential version phù hợp, đồng thời tránh tuyên bố rằng mọi token đã bị thu hồi khi chưa có cơ chế thực hiện.

## 15. Checklist code review: yêu cầu mật khẩu hiện tại

- [ ] Phân biệt **đổi mật khẩu** (có current password) với **quên mật khẩu/reset** và tài khoản passwordless/SSO.
- [ ] Endpoint kiểm tra session server-side, TLS, CSRF, giới hạn kích thước request và rate limiting trước công việc KDF đắt.
- [ ] Current password được xác minh bằng **hash đang lưu**, salt và tham số của chính bản ghi đó.
- [ ] Có lớp adapter xác minh đúng scheme Argon2id/bcrypt/scrypt/PBKDF2; legacy chỉ trong allowlist có chính sách di trú.
- [ ] Phân biệt mismatch với hash invalid, KDF error, DB outage; **fail closed** khi không verify được.
- [ ] Mật khẩu mới được kiểm tra độ dài, tính hợp lệ và rủi ro đã lộ theo chính sách, không ép quy tắc yếu hoặc cắt ngắn âm thầm.
- [ ] New password được hash bằng thuật toán KDF đã duyệt, salt mới và work factor được benchmark; không fallback sang hash nhanh.
- [ ] Không dùng `confirm_new_password` thay bằng chứng current password.
- [ ] Dùng transaction ngắn và CAS/credential version để không ghi đè lần đổi mật khẩu song song.
- [ ] Chỉ trả thành công khi DB commit rõ; commit outcome unknown được đối soát an toàn.
- [ ] MFA/step-up và thời gian xác thực gần nhất được thực thi phía server phù hợp với mức độ nhạy cảm.
- [ ] Có chính sách thu hồi session/refresh token và thông báo an toàn sau commit; biết giới hạn của JWT tự chứa.
- [ ] Không log mật khẩu cũ, mật khẩu mới, encoded hash, token, pepper hay request body; dùng event code an toàn.
- [ ] Có test sai/đúng, lỗi hash, KDF OOM, DB timeout, concurrent change, CSRF, session theft, reset flow và passwordless.

**Kết luận:** Yêu cầu **mật khẩu hiện tại** khi đổi mật khẩu là lớp bảo vệ quan trọng trước rủi ro người khác đang nắm một phiên đăng nhập hợp lệ. Nhưng an toàn thực tế phụ thuộc vào **xác minh bằng password hash đã lưu**, không giải ngược hay so hash mới; **lưu mật khẩu mới với salt và work factor phù hợp**, cập nhật credential nguyên tử, quản lý session và hỗ trợ đường khôi phục tách biệt. Khi không thể xác minh hoặc kết quả ghi không chắc chắn, hãy **không thay credential và không tuyên bố thành công**, đồng thời phân loại lỗi phục vụ vận hành mà không lộ thông tin nhạy cảm.
