# Recovery code: mã khôi phục an toàn cho tài khoản

**Chương:** Khôi phục tài khoản  
**Chủ đề:** Recovery code  
**Phạm vi module:** `SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING` — lưu và xác minh mật khẩu an toàn trước nguy cơ dò đoán ngoại tuyến, phân biệt password hashing với mã hóa thường, so sánh Argon2id/bcrypt/scrypt/PBKDF2, dùng salt, điều chỉnh work factor, nâng cấp hash và bảo vệ luồng đăng nhập.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **recovery code**, **backup code của MFA**, reset-password token, OTP và mã xác nhận giao dịch.
2. Thiết kế **quyền hạn rõ ràng** cho recovery code: dùng thay yếu tố thứ hai khi mất thiết bị hay tham gia một quy trình khôi phục độc lập, chứ không tự ý bỏ qua mọi bước xác thực.
3. Sinh một tập mã từ **CSPRNG**, đánh giá entropy, biểu diễn cho người dùng và lưu verifier thay vì bản rõ.
4. Hiểu khi nào **SHA-256/HMAC-SHA256** là hợp lý với mã ngẫu nhiên có entropy cao, và vì sao mật khẩu người dùng vẫn phải dùng **Argon2id, scrypt, bcrypt hoặc PBKDF2**.
5. Thực hiện xác minh một lần với **atomic consume**, chống replay, đua tranh song song, thử đoán trực tuyến và dò đoán từ dữ liệu DB bị lộ.
6. Thiết kế phát hành, hiển thị, thu hồi, tái tạo, thông báo, ghi audit và kiểm thử recovery code trong vòng đời tài khoản.

## 1. Recovery code là gì?

**Recovery code** là một bí mật do hệ thống sinh ra và cung cấp trước cho người sở hữu tài khoản, để sử dụng trong **một kịch bản khôi phục được xác định** khi phương thức xác thực thông thường không còn khả dụng.

Ví dụ, người dùng bật TOTP/MFA trên điện thoại. Dịch vụ phát hành một số **backup recovery codes**. Nếu mất điện thoại, người dùng vẫn nhập đúng **mật khẩu** và một recovery code chưa dùng để thay cho bước TOTP, sau đó thực hiện quy trình đăng ký lại yếu tố MFA mới.

Một recovery code an toàn phải có những thuộc tính quan trọng:

- **Ngẫu nhiên và khó đoán:** sinh bằng bộ sinh ngẫu nhiên mật mã (CSPRNG), không dựa trên email, ngày sinh, timestamp hoặc số thứ tự dễ suy ra.
- **Phạm vi sử dụng rõ:** có thể là mã dự phòng MFA, mã khôi phục có bảo đảm cao hoặc bằng chứng trong một quy trình cụ thể; không mặc nhiên là mật khẩu tổng.
- **Một lần dùng:** sau khi được chấp nhận, mã đó không được dùng lại.
- **Được bảo vệ khi lưu và vận chuyển:** máy chủ lưu verifier, hạn chế lộ bản rõ; chỉ giao mã qua phiên và giao diện tin cậy.
- **Có thể thu hồi/tái tạo:** khi người dùng mất danh sách hoặc nghi ngờ lộ, phải có thủ tục thay thế và vô hiệu hóa tập mã cũ.
- **Có kiểm soát thử sai:** rate limit, giám sát và chống enumeration/replay.

Recovery code không phải cách để “giải mã password hash”. Mật khẩu vẫn phải được lưu bằng password KDF một chiều; khôi phục tài khoản là một **luồng xác thực và cấp lại quyền** riêng.

## 2. Đừng nhầm recovery code với các loại bí mật khác

| Bí mật | Ai tạo? | Công dụng thường gặp | Lưu ý về xác minh |
| --- | --- | --- | --- |
| **Mật khẩu người dùng** | Người dùng hoặc password manager | Yếu tố ghi nhớ để đăng nhập | Dùng Argon2id/scrypt/bcrypt/PBKDF2, salt riêng, work factor |
| **Mã dự phòng MFA (backup code)** | Hệ thống CSPRNG | Thay cho một yếu tố MFA bị mất sau khi đã qua bước bắt buộc khác | Mỗi mã một lần; không tự bỏ qua mật khẩu |
| **Recovery code cho quy trình khôi phục toàn diện** | Hệ thống CSPRNG | Một bằng chứng trong luồng khôi phục có chính sách riêng | Phải xác định mức tin cậy, phạm vi và chống chiếm tài khoản |
| **Reset-password token** | Hệ thống CSPRNG | Cho phép đặt mật khẩu mới qua một luồng có hạn | Thường ngắn hạn, một lần, liên kết mục đích/tài khoản |
| **TOTP/HOTP** | Thuật toán từ secret chia sẻ | Xác nhận yếu tố sở hữu qua mã thay đổi | Không đồng nghĩa recovery code in sẵn; cần chống replay |
| **OTP SMS/email** | Hệ thống/gateway | Xác nhận một thử thách nhất thời | Thường entropy thấp, cần hạn dùng và giới hạn thử |
| **API key / session token** | Hệ thống CSPRNG | Truy cập API/phiên đã cấp | Không dùng thay cho recovery code nếu phạm vi không cho phép |

Một tập backup code có thể gồm nhiều mã khác nhau, còn mỗi mã chỉ có quyền sử dụng **một lần**. Số lượng mã, độ dài và cách trình bày do sản phẩm lựa chọn, phải được đánh giá bảo mật và khả năng sử dụng.

### Hai mô hình quyền hạn không được đánh đồng

**Mô hình A — MFA recovery:** người dùng đã chứng minh yếu tố thứ nhất (ví dụ mật khẩu đúng), sau đó nhập một backup code để thay yếu tố thứ hai bị mất. Mô hình này không cho phép mã dự phòng đứng một mình để đăng nhập.

**Mô hình B — Account recovery:** người dùng có thể mất cả mật khẩu lẫn MFA. Nếu thiết kế một mã giúp khôi phục sâu hơn, phải đánh giá riêng khả năng chiếm tài khoản, bằng chứng bổ sung, thời gian chờ, thông báo qua kênh tin cậy và phạm vi của recovery session. **Không tự động biến code của mô hình A thành quyền cấp lại toàn bộ tài khoản trong mô hình B.**

## 3. Mô hình đe dọa cho recovery code

Thiết kế cần tính tới cả bên ngoài lẫn bên trong hệ thống.

| Tình huống | Nguy cơ | Lớp bảo vệ trọng tâm |
| --- | --- | --- |
| Kẻ tấn công đoán mã qua API | Thử hàng loạt mã sai đến khi trúng | Entropy đủ cao, rate limit đa chiều, giám sát |
| DB chứa verifier bị lộ | Thử mã offline trên thiết bị của đối phương | CSPRNG, mã đủ entropy, lưu digest/HMAC; bảo vệ DB |
| Kẻ tấn công có bản chụp màn hình hoặc tệp mã | Có thể sử dụng mã chưa tiêu thụ | Hướng dẫn lưu an toàn, thu hồi/tạo lại khi nghi lộ |
| Phishing giả trang khôi phục | Người dùng đưa code cho đối phương | Chống phishing, cảnh báo không chia sẻ, ràng buộc mục đích |
| Hai request dùng một mã đồng thời | Nếu kiểm tra rồi cập nhật riêng, cả hai có thể được chấp nhận | **Atomic consume**, khóa/ràng buộc transaction |
| Mã của tài khoản A được thử cho B | Cross-account authentication | Liên kết account và mục đích ở DB/digest, kiểm tra account |
| Máy chủ hoặc kho pepper bị chiếm | Verifier và khóa bí mật có thể bị lộ | Phân quyền, KMS/secret manager, audit, rotation |
| Người dùng mất cả thiết bị MFA và danh sách mã | Bị khóa khỏi tài khoản | Luồng recovery độc lập đã thẩm định, không bypass tùy tiện |
| Xác minh được mã nhưng phiên vẫn không an toàn | Kẻ tấn công giữ session/token cũ | Reauthentication, session version và thu hồi token |

**Mã đủ ngẫu nhiên** và **mã được dùng đúng phạm vi** là hai yêu cầu khác nhau. Ngay cả mã có 128 bit entropy cũng nguy hiểm nếu server cho phép dùng nó để bỏ qua mọi xác minh khác, hoặc không vô hiệu hóa sau lần sử dụng đầu tiên.

## 4. Sinh mã bằng CSPRNG và tính entropy

Một recovery code tốt là mã được **máy sinh ngẫu nhiên**, không phải do người dùng tự chọn. Lấy số byte ngẫu nhiên từ CSPRNG của hệ điều hành, ví dụ `secrets.token_bytes()` trong Python hoặc `crypto.randomBytes()` của Node.js.

Entropy đo độ khó để đoán mã nếu đối phương không có thông tin về giá trị đã tạo. Với một chuỗi **16 byte ngẫu nhiên đều**, entropy lý tưởng là:

```text
16 byte × 8 bit/byte = 128 bit
Không gian lý tưởng: 2^128 khả năng
```

Một mã 128 bit được chọn đều từ CSPRNG có không gian đoán khổng lồ. Đây là **một lựa chọn thiết kế minh họa**, không phải tuyên bố mọi tiêu chuẩn đều bắt buộc recovery code phải đúng 128 bit. Phải đánh giá thêm số lần thử, phạm vi code và chính sách vận hành.

### Biểu diễn dễ nhập: base32

Có thể mã hóa 16 byte thành **26 ký tự Base32** (bỏ dấu `=` padding), ví dụ định dạng hiển thị giả:

```text
XXXXX-XXXXX-XXXXX-XXXXX-XXXXXX
```

Chuỗi 26 ký tự base32 không mang 130 bit độc lập từ nguồn gốc: với **16 byte đầu vào**, entropy vẫn là **128 bit**; hai bit dư của biểu diễn có ràng buộc canonical. Khi verify phải decode và kiểm tra canonical, không chấp nhận nhiều cách viết khác nhau cho cùng dãy byte ngoài quy tắc tách nhóm cho phép.

Một số alphabet base32 có các ký tự dễ nhìn nhầm (ví dụ `O` và `0`, `I` và `1` tùy alphabet). Thiết kế sản phẩm có thể chọn alphabet thân thiện hơn, nhưng phải thống nhất generator/parser và không giảm entropy một cách không tính toán. Ví dụ Python ở phần sau sử dụng **RFC 4648 Base32** đơn giản để minh họa.

### Không sinh mã bằng các cách sau

- `random.randint()`, `Math.random()` hoặc số từ đồng hồ không được thiết kế làm CSPRNG.
- Hash của username, email, user ID, timestamp hoặc địa chỉ IP.
- Số thứ tự từ 000001 đến 999999 rồi trình bày là “mã dự phòng”.
- Mật khẩu hiện tại hoặc một đoạn cắt từ hash mật khẩu.
- Cùng một mã dùng chung cho tất cả người dùng hoặc giữa nhiều môi trường.

Nếu định dạng chỉ gồm vài chữ số, không gian đoán rất nhỏ. Không thể giải quyết chỉ bằng câu “chúng tôi đã hash mã bằng SHA-256”. Hash nhanh không tạo thêm entropy cho bí mật ngắn.

## 5. Sinh bao nhiêu mã, hiển thị và lưu ở đâu?

Một sản phẩm có thể cấp một tập mã (ví dụ **8–10 mã**), mỗi mã sinh độc lập với đủ entropy. Con số này chỉ là ví dụ UX; thêm mã làm tăng số bí mật cần quản lý và số mục tiêu có thể bị lộ.

### Phát hành

1. Người dùng mở mục **Bảo mật / Mã khôi phục** trong phiên đã đăng nhập.
2. Yêu cầu **recent reauthentication hoặc step-up** thích hợp, không chỉ dựa vào cookie phiên cũ.
3. Server sinh mã bằng CSPRNG, tính verifier và lưu tập mã bằng transaction.
4. Giao diện tin cậy hiển thị mã **một lần** qua HTTPS; hạn chế cache, analytics và log.
5. Hướng dẫn lưu vào **password manager, bản in cất an toàn hoặc nơi ngoại tuyến** do người dùng kiểm soát.
6. Cho biết số mã chưa dùng và khả năng tái tạo sau khi xác thực lại; **không có nút “xem lại mã gốc”** nếu server chỉ lưu verifier.

### Điều nên nói với người dùng

> Đây là các mã dự phòng dùng một lần khi bạn mất phương thức MFA thông thường. Hãy lưu ở nơi an toàn, không gửi cho người khác và không nhập vào trang web không phải của dịch vụ. Mỗi mã chỉ có hiệu lực một lần. Nếu nghi ngờ mã đã bị lộ, hãy tạo bộ mã mới để vô hiệu hóa bộ cũ.

**Không gửi nguyên bộ mã tới email** theo mặc định nếu email là cùng kênh được dùng để khôi phục tài khoản: điều đó có thể làm mất tính độc lập của yếu tố bảo vệ. Nếu tổ chức thiết kế một phương thức phân phối khác, cần threat model, bảo vệ kênh và chính sách riêng.

### Những điểm kỹ thuật của màn hình hiển thị

- Dùng HTTPS, chính sách **Cache-Control: no-store** cho phản hồi chứa mã, hạn chế lưu qua service worker/cache.
- Không đưa mã vào URL, query string, fragment chia sẻ, analytics, crash report hoặc log HTTP.
- Tránh script bên thứ ba trên màn hình mã nhạy cảm; áp dụng CSP và giới hạn nguồn tài nguyên.
- Khi có nút copy/download, cảnh báo rủi ro clipboard, tệp tải xuống và đồng bộ cloud; không tự khẳng định những nơi đó luôn an toàn.
- Đảm bảo mã không bị lộ qua screenshot trong công cụ hỗ trợ/ghi màn hình hoặc qua push preview.
- Không hiện lại mã đã lưu trên server bằng cách giải mã, vì **server không nên giữ bản rõ lâu dài**.

## 6. Recovery code có cần dùng Argon2id như mật khẩu không?

Đây là câu hỏi quan trọng trong module password hashing.

**Mật khẩu người dùng** thường có entropy thấp và dự đoán được theo từ điển. Khi DB bị lộ, kẻ tấn công có thể thử ứng viên offline rất nhanh nếu server chỉ lưu `SHA256(password)`. Vì vậy password verifier cần password KDF như **Argon2id**, scrypt, bcrypt hoặc PBKDF2 với salt và work factor thích hợp.

**Recovery code 128 bit sinh ngẫu nhiên**, nếu được tạo và phân phối đúng, có entropy quá cao để đối phương thử hết ứng viên thực tế. Với loại bí mật máy sinh có entropy cao này, lưu **SHA-256 digest** của code có thể là một lựa chọn hợp lý, hoặc **HMAC-SHA256 với khóa ngoài DB** như lớp bảo vệ bổ sung. Không bắt buộc dùng Argon2id chỉ vì dữ liệu liên quan tới đăng nhập.

| Bí mật | Đặc tính nguồn | Cách lưu verifier nên cân nhắc |
| --- | --- | --- |
| Mật khẩu do con người chọn | Có cấu trúc, dễ có từ điển | **Argon2id** ưu tiên; scrypt/bcrypt/PBKDF2 khi phù hợp |
| Recovery code CSPRNG 128 bit | Ngẫu nhiên đều, không có từ điển nhỏ | SHA-256 digest hoặc HMAC-SHA256 có domain separation |
| Reset token CSPRNG đủ dài | Ngẫu nhiên cao, thời hạn ngắn | Digest/HMAC, TTL và dùng một lần |
| OTP ngắn 6–8 chữ số | Không gian ứng viên nhỏ | Không chỉ dựa vào hash nhanh; giới hạn lần thử/thời gian, cơ chế verifier phù hợp |
| Mã do người dùng tự đặt | Có thể yếu như password | Xem như mật khẩu, cần password KDF và chính sách phù hợp |

**Nhấn mạnh:** HMAC không tự làm bí mật yếu trở thành bí mật có entropy cao. Nếu chọn recovery code ngắn nhưng lại lưu SHA-256, một lần lộ DB có thể cho phép dò nhanh. HMAC với pepper ngoài DB tăng khả năng chống tấn công khi **chỉ DB bị lộ**, nhưng nếu pepper cũng bị lộ hoặc dịch vụ bị lạm dụng, không thể bù hoàn toàn cho mã quá ngắn.

### Mã ngẫu nhiên đủ dài và offline guessing

Giả sử mã là 16 byte ngẫu nhiên, được dùng một lần. Kẻ tấn công có bản sao DB cùng salt/metadata và digest nhưng không biết mã. Họ vẫn phải đoán trong không gian 128 bit. Bảo vệ của thiết kế dựa trước tiên vào **entropy** và quyền truy cập, không chỉ tốc độ hàm hash.

Nếu dùng HMAC-SHA256 với khóa pepper giữ **ngoài DB**, đối phương chỉ có DB sẽ không thể tính đúng verifier ứng với ứng viên nếu thiếu khóa. Dù vậy, phải có kế hoạch rotation, backup khóa an toàn, sự cố mất khóa và quyền truy cập tối thiểu. Đừng lưu pepper trong cùng bảng code.

## 7. Record lưu trên server nên trông thế nào?

Một bảng minh họa có thể gồm:

```text
recovery_code_records:
  id                     UUID / ID nội bộ
  account_id             tài khoản sở hữu
  set_version            phiên bản bộ mã
  purpose                "mfa-recovery"
  verifier_scheme        "hmac-sha256-v1"
  verifier_digest        32 byte
  pepper_key_id          ID khóa bảo vệ, không phải khóa
  created_at             timestamp UTC
  used_at                null hoặc timestamp UTC
  revoked_at             null hoặc timestamp UTC
```

Không lưu các trường `code_plaintext`, `display_code`, `last_6_chars` hoặc `full_code_for_email` như một cách dễ truy xuất mã gốc.

Một trường `pepper_key_id` cho phép nhận biết khóa HMAC nào đã dùng, nhưng **không** được để client hoặc record tự chọn đường truy cập secret tùy ý. Chỉ giải mã ID qua allowlist đã cấu hình. Nếu kho khóa không khả dụng, hệ thống phải **fail closed**, không được fallback sang SHA-256 không khóa rồi tiếp tục chấp nhận mã.

### Các ràng buộc nên có ở DB

- Chỉ những bản ghi thuộc đúng `account_id` và `purpose` mới có thể được xác minh.
- `verifier_digest` cần được lưu dạng **binary** hoặc encoded format nhất quán, không bị collation đổi hoa/thường.
- Có chỉ mục phù hợp theo `account_id`, `set_version` và trạng thái dùng/chưa dùng.
- Có cơ chế bảo đảm không tạo **hai mã trùng trong cùng tập**; nếu xảy ra do lỗi/va chạm cực hiếm, sinh lại.
- Các thời điểm `used_at`, `revoked_at` được ghi trong giao dịch có điều kiện, không dựa vào “đã đọc thấy chưa dùng” ở application cache.
- Các bảng audit và notification không lưu mã gốc.

Nếu không dùng HMAC mà chỉ dùng SHA-256 digest, có thể thiết kế theo `SHA256(domain || account_id || code_bytes)` với biểu diễn có phân định độ dài. Tuy nhiên việc thêm account ID **không thay cho** giới hạn truy cập theo tài khoản ở DB và kiểm tra quyền của luồng recovery.

## 8. Ví dụ Python: sinh, chuẩn hóa và tính verifier

Ví dụ dưới đây chọn 16 byte CSPRNG, mã hóa Base32, cho phép người dùng nhập dấu gạch nối/khoảng trắng ASCII khi gõ lại, rồi kiểm tra **canonical representation** trước khi tính HMAC. Code xử lý là mã học tập; trong production cần storage, transaction, rate limit, MFA và secret manager.

```python
import base64
import binascii
import hashlib
import hmac
import re
import secrets

CODE_BYTES = 16                    # 128 bit entropy từ CSPRNG
BASE32_LENGTH = 26                 # 16 byte -> 26 ký tự không padding
SCHEME = b"recovery-code:hmac-sha256:v1"
GROUPS = (5, 5, 5, 5, 6)          # 26 ký tự để dễ nhập

def new_recovery_code() -> tuple[str, bytes]:
    """Trả code hiển thị một lần và raw bytes để tạo verifier."""
    raw = secrets.token_bytes(CODE_BYTES)
    canonical = base64.b32encode(raw).decode("ascii").rstrip("=")
    assert len(canonical) == BASE32_LENGTH

    sections = []
    pos = 0
    for size in GROUPS:
        sections.append(canonical[pos:pos + size])
        pos += size
    return "-".join(sections), raw

def parse_recovery_code(presented: str) -> bytes:
    """Chấp nhận Base32 chuẩn, bỏ nhóm gạch nối/khoảng trắng ASCII."""
    if not isinstance(presented, str):
        raise ValueError("Invalid recovery code")
    if not (1 <= len(presented) <= 64):
        raise ValueError("Invalid recovery code length")
    if not presented.isascii():
        raise ValueError("Invalid recovery code alphabet")

    canonical = presented.replace("-", "").replace(" ", "").upper()
    if re.fullmatch(r"[A-Z2-7]{26}", canonical) is None:
        raise ValueError("Invalid recovery code format")

    # RFC 4648 Base32: 26 ký tự, thêm 6 '=' để đủ 32 ký tự.
    padded = canonical + "=" * 6
    try:
        raw = base64.b32decode(padded, casefold=False)
    except (binascii.Error, ValueError) as exc:
        raise ValueError("Invalid recovery code encoding") from exc

    # Ngăn nhiều chuỗi không chuẩn cùng giải mã thành một mã.
    if len(raw) != CODE_BYTES:
        raise ValueError("Invalid recovery code size")
    if base64.b32encode(raw).decode("ascii").rstrip("=") != canonical:
        raise ValueError("Non-canonical recovery code")
    return raw

def compute_verifier(
    raw_code: bytes,
    account_id: str,
    server_hmac_key: bytes,
) -> bytes:
    """Key phải tải từ secret manager, tuyệt đối không để trong DB."""
    if len(raw_code) != CODE_BYTES:
        raise ValueError("Invalid raw code size")
    account = account_id.encode("utf-8")
    if not (1 <= len(account) <= 65535):
        raise ValueError("Invalid account ID")

    # Length-prefix để phân định account ID; domain separator phân biệt
    # recovery code với các mục đích HMAC khác.
    message = (
        SCHEME
        + len(account).to_bytes(2, "big")
        + account
        + raw_code
    )
    return hmac.new(server_hmac_key, message, hashlib.sha256).digest()

def create_one_record(account_id: str, server_hmac_key: bytes):
    shown_once, raw = new_recovery_code()
    verifier = compute_verifier(raw, account_id, server_hmac_key)
    # Chỉ verifier + metadata được ghi bền vững vào DB.
    # shown_once được hiển thị qua UI bảo mật, không log/email.
    return shown_once, verifier

def candidate_verifier(
    account_id: str,
    entered_code: str,
    server_hmac_key: bytes,
) -> bytes:
    raw = parse_recovery_code(entered_code)
    return compute_verifier(raw, account_id, server_hmac_key)
```

**Lưu ý về `GROUPS`:** năm nhóm với độ dài 5–5–5–5–6 cho tổng 26 ký tự. Kẻ tấn công không được lợi về entropy nếu người dùng nhập mã có hay không có dấu nối, nhưng parser phải canonical hóa nhất quán và **không cho phép các ký tự trông giống nhau ngoài alphabet đã quy định**.

**Lưu ý HMAC:** `server_hmac_key` phải là khóa ngẫu nhiên được quản lý độc lập với DB và code deployment. `account_id` trong ví dụ là định danh đã được server xác thực/tra cứu, **không lấy tùy ý từ client để truy cập mã của tài khoản khác**.

### Ví dụ kiểm thử chức năng nhỏ

```python
fake_key = secrets.token_bytes(32)  # Chỉ là khóa GIẢ cho test.
account_id = "test-account-42"

display, raw = new_recovery_code()
recovered_raw = parse_recovery_code(display)
assert recovered_raw == raw

stored_digest = compute_verifier(raw, account_id, fake_key)
candidate_digest = candidate_verifier(account_id, display, fake_key)
assert hmac.compare_digest(stored_digest, candidate_digest)

# Cùng code nhưng khác account ID không cho cùng verifier HMAC.
other = compute_verifier(raw, "other-test-account", fake_key)
assert not hmac.compare_digest(stored_digest, other)
```

Mẫu này kiểm tra sinh/parse/HMAC. Nó **chưa bảo đảm dùng một lần**, chưa có DB transaction, rate limit, MFA, pepper rotation hoặc cơ chế phục hồi. Không đưa khóa giả, mã giả hoặc dump thử nghiệm vào hệ thống production.

## 9. Xác minh và tiêu thụ mã một lần

Bước nguy hiểm thường nằm ở **kiểm tra mã chưa dùng rồi cập nhật trạng thái**. Nếu tách thành hai thao tác không nguyên tử, hai request song song có thể cùng vượt qua bước xác minh.

### Cách làm sai: read rồi write không có điều kiện

```text
Request A: đọc mã X -> used_at = NULL
Request B: đọc mã X -> used_at = NULL
Request A: cho đăng nhập, sau đó đặt used_at
Request B: cho đăng nhập, sau đó đặt used_at
```

Một mã đáng lẽ chỉ dùng một lần đã được chấp nhận **hai lần**.

### Cách làm đúng: atomic consume

Sau khi xác định mã và tài khoản hợp lệ, thực hiện một thay đổi có điều kiện như:

```sql
-- Cú pháp RETURNING là ví dụ kiểu PostgreSQL.
UPDATE recovery_code_records
SET used_at = CURRENT_TIMESTAMP
WHERE account_id = :account_id
  AND purpose = 'mfa-recovery'
  AND set_version = :active_set_version
  AND verifier_digest = :candidate_digest
  AND used_at IS NULL
  AND revoked_at IS NULL
RETURNING id;
```

Chỉ khi **chính xác một dòng** được cập nhật, hệ thống mới coi mã đã được tiêu thụ thành công. Không được cấp phiên hoặc xác nhận recovery thành công khi không có dòng nào được cập nhật.

Cần có ràng buộc/transaction thích hợp để tránh phiên bản bộ mã thay đổi song song, đảm bảo chỉ mã thuộc **bộ đang hoạt động** mới được sử dụng. Câu SQL trên là minh họa, chưa xử lý mọi DB isolation và giao dịch liên quan tới cập nhật MFA/session.

### Có cần `compare_digest` khi lookup?

Nếu ứng dụng lấy một số digest đã lưu về bộ nhớ, nên dùng `hmac.compare_digest` khi so hai digest **cùng loại và cùng độ dài**. Nếu dùng truy vấn theo `verifier_digest` ở DB, việc so sánh của DB không có cam kết constant-time. Đối với code CSPRNG 128 bit và API đã được rate-limit, truy vấn theo digest là một thiết kế phổ biến; vẫn cần đánh giá timing/enumeration theo threat model.

**Không trả ra ngoài sự khác biệt “mã sai”, “mã đã dùng”, “mã thuộc tài khoản khác”.** Response nên có thông điệp chung; telemetry nội bộ có thể phân biệt để phát hiện hành vi lạm dụng, không log giá trị mã.

### Nếu mã bị tiêu thụ nhưng cấp phiên gặp lỗi?

Một mã đã đánh dấu dùng không nên **tự được làm mới** chỉ vì HTTP timeout hoặc bước tạo session gặp sự cố. Cần thiết kế transaction/flow state và retry/idempotency phù hợp để vừa tránh replay, vừa hạn chế khóa người dùng. Không chấp nhận lại mã một cách vô điều kiện; có thể hướng tới mã chưa dùng khác hoặc quy trình khôi phục an toàn.

## 10. Recovery code trong luồng MFA

Một luồng phổ biến:

```mermaid
flowchart TD
    A["Người dùng nhập username + mật khẩu"] --> B["Verify password KDF"]
    B --> C{"Mật khẩu đúng?"}
    C -->|Không| D["Từ chối chung + rate limit"]
    C -->|Có| E["Tạo phiên xác thực một phần, chưa cấp quyền đầy đủ"]
    E --> F{"Yếu tố MFA nào?"}
    F -->|Authenticator bình thường| G["Verify TOTP/passkey theo policy"]
    F -->|Recovery code| H["Giới hạn thử, parse code, tính verifier"]
    H --> I["Atomic consume theo account/purpose/active set"]
    I --> J{"Tiêu thụ thành công?"}
    J -->|Không| D
    J -->|Có| K["Ghi audit và xem xét step-up/đăng ký MFA mới"]
    G --> L{"MFA thành công?"}
    L -->|Không| D
    L -->|Có| M["Đủ điều kiện cấp phiên?"]
    K --> M
    M -->|Có| N["Cấp phiên theo chính sách và phiên bản credential"]
    M -->|Không| D
```

Các nguyên tắc:

- **Không cấp full session trước bước MFA.** Phiên tạm chỉ có quyền thực hiện bước xác minh tiếp theo, bị ràng buộc account, mục đích, thời hạn và số lần thử.
- **Code chỉ thay bước được cho phép.** Nếu chính sách chỉ cho dùng sau mật khẩu đúng, không được cho mã đứng một mình.
- **Không dùng chung mã giữa hai tài khoản** hoặc giữa các mục đích như MFA recovery và password reset nếu chưa thiết kế tách biệt.
- **Dùng một lần** ngay cả khi mã được gửi lại trong nhiều request; thiết kế không dựa vào cache in-memory trên một instance.
- **Ghi audit** mỗi lần code được dùng thành công (mã sự kiện, account, thời gian, thiết bị/nguồn ở mức phù hợp); không ghi code gốc.
- **Xem xét cảnh báo bảo mật** qua kênh đã xác minh khi có sử dụng recovery code, đặc biệt nếu có nguy cơ chiếm quyền.
- Có quy trình hướng dẫn người dùng **đăng ký lại MFA**, tạo bộ mã mới và kiểm tra phiên nếu thiết bị cũ đã mất.

### Giảm mức bảo đảm khi dùng mã dự phòng

Phương thức khôi phục có thể có mức chống phishing hoặc chứng minh sở hữu yếu hơn phương thức MFA gốc. Tùy mô hình đe dọa, sau khi dùng recovery code có thể chỉ cấp **phiên giới hạn quyền** để đăng ký yếu tố MFA mới, yêu cầu thêm step-up cho hành động nhạy cảm, hoặc thông báo/chờ xử lý với tài khoản đặc quyền.

Không được nói rằng dùng recovery code luôn đạt **cùng mức bảo đảm** như phương thức MFA đã đăng ký trước đó. Phải đối chiếu chính sách bảo đảm xác thực của tổ chức và môi trường sử dụng.

## 11. Khi nào phải thu hồi và tái tạo bộ mã?

Người dùng nên có khả năng tạo lại mã khi:

- Mất bản in/tệp lưu mã hoặc không chắc đã giữ ở đâu.
- Nghi ngờ mã bị lộ qua ảnh chụp, đồng bộ không an toàn, email hoặc thiết bị bị chiếm.
- Đổi/thiết lập lại MFA theo chính sách có yêu cầu cấp mới.
- Sau một sự cố an ninh, hỗ trợ hoặc bộ phận bảo mật yêu cầu xoay vòng.
- Một số mã đã dùng hết và sản phẩm muốn phát hành bộ mới.

### Quy trình tái tạo an toàn

1. Yêu cầu **recent reauthentication/step-up** tương ứng rủi ro.
2. Sinh bộ mã mới từ CSPRNG, tạo verifier và ID phiên bản mới.
3. Trong một transaction, **vô hiệu hóa bộ cũ** và kích hoạt bộ mới theo một quy tắc nhất quán.
4. Hiển thị mã mới một lần, giúp người dùng lưu an toàn và thông báo rằng mã cũ đã hết hiệu lực.
5. Ghi audit và gửi **security notification** về việc tái tạo/thu hồi, không gửi mã gốc trong email.

Nếu UX yêu cầu xác nhận “đã lưu mã”, có thể dùng **trạng thái pending** cho bộ mới, chỉ kích hoạt sau khi người dùng xác nhận hoặc thử nhập một mã, với thời hạn và kiểm soát rõ ràng. Không được để bộ pending được chấp nhận như bộ active trước khi hoàn tất; cũng không giữ **hai bộ cùng hoạt động không giới hạn** chỉ để tiện.

### Thu hồi mã đang sử dụng song song

Giả sử request A đang xác minh một mã cũ, request B vừa tái tạo bộ mới. Atomic consume phải kiểm tra **active_set_version** tại thời điểm ghi để không cho A sử dụng mã đã thu hồi. Hệ thống cần transaction/version check đúng theo DB isolation, không chỉ dựa vào giá trị cache được đọc lúc bắt đầu.

## 12. Thông báo bảo mật khi recovery code được dùng hoặc tạo lại

Khi một recovery code được sử dụng hoặc một bộ mã được tái tạo, người dùng nên có tín hiệu phát hiện sự kiện bất thường qua kênh đã xác minh.

Ví dụ thông báo:

> **Tiêu đề:** Có hoạt động khôi phục bảo mật trên tài khoản
>
> Một mã khôi phục đã được sử dụng để tiếp tục quy trình xác thực của tài khoản lúc **10:20, ngày 29/11/2026 (GMT+7)**.
>
> Nếu bạn thực hiện thao tác này, hãy kiểm tra các phương thức MFA và lưu bộ mã dự phòng còn hiệu lực ở nơi an toàn.
>
> Nếu không phải bạn, hãy tự mở ứng dụng hoặc website chính thức, kiểm tra hoạt động bảo mật, thu hồi các phiên lạ và bắt đầu quy trình bảo vệ tài khoản.
>
> Chúng tôi không bao giờ yêu cầu bạn gửi recovery code, mật khẩu hoặc OTP qua email.

Đây là mẫu minh họa với thời điểm giả. **Không bao giờ chèn mã vừa sử dụng vào thông báo.** Nếu đặt nút “Không phải tôi”, nó không nên là liên kết tự động hoàn tác hoặc cấp quyền khôi phục chỉ với một lần nhấp không xác thực.

Sự kiện để gửi thông báo nên được phát hành **sau khi transaction tiêu thụ/tái tạo thành công** và có thể lưu bằng outbox để gửi retry. Phân biệt rõ “mã được sử dụng thành công”, “nỗ lực sai” và “mã được tái tạo” để không tạo cảnh báo giả hoặc spam.

## 13. Rate limit, chống enumeration và bảo vệ API

Recovery code được xác minh qua API là mục tiêu của **online guessing**. Bảo vệ không chỉ dựa trên entropy.

### Các lớp nên triển khai

- **Rate limit theo account, IP/nguồn, phiên tạm và hành vi**, tránh chỉ một chiều dễ bị lách.
- Giới hạn số lần thử trong một **recovery flow ngắn hạn**, có khả năng vô hiệu hóa phiên flow khi vi phạm và cho phép khởi tạo lại an toàn.
- Với tài khoản không tồn tại, trả thông điệp chung để không lộ enumeration; không gửi email tùy ý tới địa chỉ do kẻ tấn công nhập.
- Giới hạn kích thước request, kiểu dữ liệu, charset và số mã được thử trong một lần.
- Tách endpoint tạo/tái tạo/thu hồi code khỏi endpoint tiêu thụ code; **phát hành yêu cầu step-up** thích hợp.
- Áp dụng MFA/recovery policy vào mọi client web, mobile, API và đường hỗ trợ; không để một endpoint legacy bỏ qua bước kiểm soát.
- Giám sát số lần sai, số mã tiêu thụ, lần tạo lại và thiết bị/nguồn rủi ro; không log mã hoặc digest làm nhãn metric.
- Dùng TLS, cookie/session có `HttpOnly`, `Secure`, `SameSite` phù hợp; bảo vệ CSRF đối với các yêu cầu thay đổi trạng thái sử dụng cookie.
- Đánh giá tránh account-lock DoS: không cho đối phương dễ dàng khóa vĩnh viễn tài khoản người khác chỉ qua vài request sai.

### Không biến recovery thành đường login yếu

Nếu người dùng có 10 recovery codes, kẻ tấn công có 10 mục tiêu thay vì một. Với code 128 bit, không gian vẫn cực lớn, nhưng nếu code chỉ vài chữ số, nguy cơ đoán tăng đáng kể. **Đừng rút ngắn mã vô tội vạ** để tiết kiệm thao tác nhập.

Nếu một tính năng hỗ trợ “gửi mã qua email để truy cập ngay” mà không đòi quyền kiểm soát độc lập nào khác, hãy phân loại nó thành **luồng xác thực/khôi phục mới** và đánh giá riêng. Không trộn nó với backup MFA codes mà không xem xét tác động đến mức bảo đảm xác thực.

## 14. Vì sao không gửi recovery code trong log, analytics hoặc bản sao lưu?

Recovery code là bí mật kiểu **bearer**: ai có mã có thể dùng quyền mà mã đó cho phép, cho tới khi mã bị dùng/thu hồi. Tính một lần không làm mã an toàn nếu bị lộ **trước lần sử dụng đầu tiên**.

Các nguồn lộ thường bị bỏ quên:

- Access log chứa URL query hoặc request body.
- Error logger, APM traces, crash report và session replay.
- Analytics của nút copy, tự động thu thập input form.
- Email hoặc tin nhắn từ đội hỗ trợ chứa mã.
- Screenshots, bản ghi video, clipboard manager, browser extensions.
- Backups hoặc export có lưu bản rõ mã vì một tác vụ hỗ trợ “hiển thị lại”.
- Kho khóa pepper và database được cấp quyền cho cùng nhiều nhân sự.

Nguyên tắc: **không ghi plaintext recovery code vào telemetry**, không cho support xem lại mã, và không dùng một bản backup plaintext mã như phương án khôi phục vận hành. Nếu người dùng mất danh sách, quy trình đúng là **tái tạo bộ mã mới sau khi xác minh đủ quyền**.

Giá trị HMAC/digest cũng nên được xem là dữ liệu xác thực nhạy cảm ở mức vận hành: nó không giống mã gốc nhưng không có lý do để chia sẻ rộng.

## 15. Lưu ý về pepper, rotation và sự cố khóa

Một thiết kế HMAC dùng server-side key có những lợi ích và chi phí:

| Vấn đề | Cách xử lý |
| --- | --- |
| Chỉ DB bị lộ, key chưa lộ | Đối phương khó tự kiểm tra ứng viên HMAC offline |
| Key bị lộ cùng DB | Bảo vệ còn lại là entropy cao của code, quyền hạn và cơ chế một lần |
| Key bị mất vĩnh viễn | Các mã phụ thuộc key không verify được; cần quy trình khôi phục/tái tạo |
| Key cần rotation | Dùng `pepper_key_id` và cho phép kiểm tra key cũ có kiểm soát trong giai đoạn chuyển đổi |
| Key nằm trong DB | Mất ranh giới bí mật; không đạt mục đích pepper |
| KMS không khả dụng | Fail closed, alert; không bỏ HMAC để so SHA-256 thay thế |
| Một account bị xâm phạm | Thu hồi các mã của account, không nhất thiết thay mọi khóa dùng chung nếu key không bị lộ |

Vì recovery codes được sinh từ CSPRNG, việc xoay vòng khóa có thể gắn với **tái tạo mã** thay vì cố chuyển digest cũ. Không thể đổi HMAC digest từ key A sang key B mà không có mã gốc hoặc một sơ đồ chuyển đổi được thiết kế riêng.

Nếu không dùng HMAC mà dùng SHA-256 digest của code đủ entropy, hệ thống không có dependency vào key rotation. Lựa chọn phụ thuộc mô hình đe dọa và độ phức tạp vận hành; không tự khẳng định mọi hệ thống phải có pepper.

## 16. Tương tác với password hashing và session management

Recovery code không thay cho password KDF:

- **Khi đổi/reset mật khẩu**, hãy tạo verifier mới bằng **Argon2id** hoặc KDF được phê duyệt, với salt ngẫu nhiên và tham số benchmark.
- **Khi đăng nhập bằng mật khẩu**, xác minh theo thuật toán đã lưu: Argon2id/bcrypt/scrypt/PBKDF2, theo quy tắc legacy và không fallback tùy tiện.
- **Khi dùng recovery code để hoàn tất MFA**, xác minh code bằng sơ đồ riêng, atomic consume và chỉ nâng mức phiên khi hoàn tất các điều kiện policy.
- **Khi cấp lại MFA sau mất thiết bị**, quản lý version của phương thức xác thực, thông báo và thu hồi phiên/token liên quan theo mức rủi ro.
- **Khi cần khôi phục cả mật khẩu**, không dùng một mã MFA backup như mật khẩu mới. Áp dụng luồng reset/recovery có điều kiện, token/thời hạn, thông báo và kiểm soát chiếm tài khoản riêng.

Một số bản ghi bcrypt cũ có thể từng **cắt mật khẩu trên 72 byte**. Nếu hệ thống cho phép dùng recovery code để đặt mật khẩu mới, nó vẫn phải áp dụng **password policy và KDF hiện hành**, không tạo lại bcrypt legacy hoặc hash một vòng SHA-256.

## 17. Kiến trúc dịch vụ và transactional consistency

Một kiến trúc có thể gồm:

```mermaid
sequenceDiagram
    participant U as Người dùng
    participant A as Auth API
    participant V as Recovery verifier
    participant D as Database
    participant N as Notification worker

    U->>A: Password đúng + recovery code dự phòng
    A->>A: Verify password KDF / kiểm tra recovery flow
    A->>V: Parse code và tính verifier
    V->>D: Atomic consume theo account/purpose/set
    D-->>V: 1 dòng được tiêu thụ hoặc 0 dòng
    V-->>A: Used once / rejected
    A->>D: Ghi event, kiểm tra credential/session version
    A-->>U: Hoàn tất MFA hoặc từ chối chung
    N->>D: Đọc event thông báo đã commit
    N-->>U: Thông báo bảo mật qua kênh đã xác minh
```

Các điểm cần thẩm định:

1. **Session tạm** chứng minh mật khẩu đúng phải có thời hạn, ràng buộc account và chống replay. Không đưa user ID tùy ý vào đường tiêu thụ code.
2. Tiêu thụ code cần cập nhật **nguyên tử**, và trạng thái full session chỉ có thể được cấp khi policy cho phép.
3. Nếu tạo phiên, đăng ký lại MFA và thu hồi yếu tố cũ là nhiều transaction/dịch vụ, cần **state machine** xác định rõ quyền hạn ở mỗi bước.
4. Ghi audit/outbox gắn với sự kiện thành công thực sự; worker gửi thông báo bất đồng bộ, không giữ DB transaction mở khi gọi email provider.
5. Nếu có bất kỳ thay đổi nào về quyền truy cập hoặc thiết bị MFA, phải xét **session revocation và credential/authenticator version** để không duy trì phiên của kẻ tấn công.

Không gộp một lần dùng code với một lần đổi mật khẩu thành cùng sự kiện `password.changed` nếu người dùng chỉ khôi phục MFA mà mật khẩu không thay đổi.

## 18. Checklist kiểm thử recovery code

| Kịch bản | Kết quả mong đợi |
| --- | --- |
| Sinh bộ mã mới | Mỗi mã từ CSPRNG, khác nhau và đúng độ dài/entropy đã thiết kế |
| Hiển thị lần đầu | Code chỉ ở giao diện đã xác minh; không có trong log, URL, analytics |
| Truy vấn DB sau khi phát hành | Chỉ có digest/HMAC và metadata, không có mã gốc |
| Cùng một code được nhập có/không dấu nối | Chuẩn hóa về cùng raw bytes theo quy tắc ASCII |
| Có ký tự Unicode giống chữ ASCII | Bị từ chối, không tự sửa bằng heuristic không kiểm soát |
| Base32 không canonical | Bị từ chối để tránh nhiều biểu diễn cùng mã |
| Mã đúng, account đúng, chưa dùng | Atomic consume thành công một lần |
| Mã đúng nhưng account khác | Không được chấp nhận |
| Mã đúng nhưng purpose khác | Không được chấp nhận |
| Mã đã dùng | Bị từ chối, không cấp phiên |
| Hai request đồng thời dùng một mã | **Chỉ một** request được phép tiêu thụ |
| Mã thuộc bộ cũ đã bị thu hồi | Không được chấp nhận |
| Mã thuộc bộ pending chưa kích hoạt | Không được chấp nhận |
| Người dùng nhập nhiều mã sai | Rate limit, flow expiration và alert hoạt động |
| Mất MFA nhưng password vẫn đúng | Recovery code chỉ hoàn tất bước theo policy, không bypass mật khẩu |
| Mất cả password và MFA | Không tự chấp nhận backup MFA code như quyền tổng |
| Tái tạo bộ mã khi thiếu recent step-up | Từ chối |
| Tái tạo thành công | Bộ cũ bị thu hồi nhất quán; bộ mới chỉ hiển thị một lần |
| KMS/pepper bị lỗi | Fail closed, cảnh báo; không fallback không khóa |
| Sai định dạng code quá dài | Từ chối sớm, không cấp phát/xử lý vô hạn |
| HTTP timeout sau tiêu thụ | Không tự cho mã dùng lại; xử lý flow state/retry an toàn |
| Hỗ trợ viên yêu cầu xem lại mã cũ | Không thể truy xuất bản rõ từ verifier; chỉ có thủ tục cấp mới |
| Code được dùng thành công | Audit/notification đúng loại sự kiện, không chứa mã |
| Session của thiết bị MFA bị mất/chiếm | Thực thi revocation/risk policy thích hợp |
| Đổi mật khẩu sau khôi phục | Tạo hash mới với KDF hiện hành, không dùng SHA-256 một vòng |
| Log/APM/backups | Không chứa mã thô hoặc server HMAC key |
| Tải đồng thời cao | Recovery API vẫn tuân thủ rate limit và consistency |

### Kiểm thử tình huống race đặc biệt

- **Consume vs consume:** hai request cùng dùng code X; chỉ một cập nhật `used_at` thành công.
- **Consume vs revoke:** một request dùng code cũ đồng thời tài khoản tạo bộ mới; kết quả phải nhất quán với active set tại thời điểm commit.
- **Consume vs đổi mật khẩu/thu hồi session:** không cấp full session từ credential snapshot đã bị vô hiệu hóa.
- **Issue vs issue:** hai yêu cầu tạo lại cùng lúc không được khiến hai tập mã đều active hoặc ghi đè sai version.
- **Worker notification retry:** không tạo lại mã và không làm hồi sinh mã đã bị tiêu thụ.

Các test phải dùng tài khoản/mã **giả**, không thu thập recovery code thật của người dùng.

## 19. Lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách sửa |
| --- | --- | --- |
| Mã lấy từ timestamp/email/user ID | Dễ dự đoán, bị thử đoán | Sinh từ CSPRNG |
| Mã 6 chữ số dùng độc lập để chiếm lại tài khoản | Không gian thử nhỏ, dễ brute force | Thiết kế luồng có bảo đảm phù hợp; mã ngẫu nhiên dài |
| Cho backup MFA code thay cả password | Vô tình hạ cấp chính sách xác thực | Ràng buộc mã vào bước/purpose được phép |
| Lưu recovery code bản rõ trong DB | Lộ DB là lộ ngay mã chưa dùng | Lưu verifier digest/HMAC |
| Dùng Argon2id cho mã cao entropy mà không giới hạn tải | Có thể tạo điểm CPU/RAM DoS không cần thiết | Dựa vào entropy, threat model và rate limit |
| Dùng SHA-256 cho mã người dùng tự chọn quá ngắn | Offline guessing rẻ | Coi như bí mật entropy thấp, dùng chính sách/KDF thích hợp |
| Không ràng buộc code với account/purpose | Code của A có thể dùng cho B hoặc tác vụ khác | Account-scoped verifier và query |
| Verify rồi mới đánh dấu dùng, không có transaction | Race cho phép replay | Atomic consume |
| Cho mã đã dùng trở lại khi request timeout | Có thể mở replay | Flow state/idempotency an toàn, không tái kích hoạt tùy tiện |
| Tái tạo mã nhưng không thu hồi bộ cũ | Tăng số bí mật hợp lệ | Versioning và revoke nguyên tử |
| Cho client tự chọn pepper key ID tùy ý | Mở truy vấn secret trái phép | Allowlist và phân quyền key |
| KMS lỗi thì bỏ HMAC để verify bằng SHA-256 | Tạo đường downgrade | Fail closed |
| Gửi cả bộ mã qua email | Có thể mất độc lập yếu tố và lộ bí mật | Hiển thị một lần, hướng dẫn lưu bảo mật |
| Support xem mã trong dashboard | Rủi ro nội bộ, log/ảnh chụp | Chỉ cấp lại sau kiểm tra quyền |
| Thông báo chứa mã vừa sử dụng | Rò secret không cần thiết | Chỉ thông báo sự kiện và cách xử lý |
| Không giới hạn thử sai | Có thể bị brute force và DoS | Rate limit đa chiều, flow expiry và telemetry |
| Tự coi recovery code là cùng mức MFA gốc | Hạ assurance không được phát hiện | Thiết kế chính sách phiên/step-up riêng |

## 20. Bài tập tình huống

Một ứng dụng đã dùng Argon2id để lưu mật khẩu. Người dùng bật TOTP và được cấp 10 recovery codes. Đội kỹ thuật đề xuất:

- **A:** tạo 10 mã ngẫu nhiên dài 8 chữ số, lưu SHA-256 của mỗi mã trong DB.
- **B:** tạo 10 mã từ 16 byte CSPRNG, trình bày Base32, lưu HMAC-SHA256 với khóa ngoài DB.
- **C:** cho phép nhập recovery code **không cần mật khẩu** để đăng nhập và đổi cả email lẫn MFA.
- **D:** dùng atomic consume, chỉ chấp nhận code sau khi password đúng, rồi giới hạn quyền đăng ký lại MFA theo policy.

### Câu hỏi 1. Phương án A yếu ở đâu?

**Gợi ý:** Mỗi mã 8 chữ số chỉ có không gian tối đa (10^8), nhỏ hơn rất nhiều so với 128 bit. SHA-256 không làm tăng entropy; khi DB bị lộ, ứng viên có thể được thử offline rất nhanh. Rate limit online cũng không sửa được điểm yếu khi verifier bị lộ.

### Câu hỏi 2. Vì sao B tốt hơn A nhưng vẫn chưa đủ một mình?

**Gợi ý:** CSPRNG 128 bit làm mã khó đoán, HMAC với khóa ngoài DB giúp tăng phòng vệ khi chỉ DB lộ. Nhưng vẫn phải có dùng một lần, quyền hạn phù hợp, không lộ mã trên client, chống phishing, rate limit và chính sách recovery.

### Câu hỏi 3. C tạo rủi ro gì?

**Gợi ý:** Một backup code vốn dùng thay **yếu tố thứ hai** bị nâng thành quyền truy cập toàn bộ tài khoản, đổi email và MFA. Đây là đường account takeover nếu mã bị lấy cắp; cần phân loại và thiết kế lại luồng recovery/step-up.

### Câu hỏi 4. Nếu hai request gửi cùng code đồng thời, dùng `SELECT` rồi `UPDATE` riêng có đủ không?

**Gợi ý:** Không. Cả hai có thể đọc `used_at IS NULL` trước khi một request ghi. Phải consume nguyên tử trong transaction và chỉ chấp nhận nếu đúng một hàng được cập nhật.

### Câu hỏi 5. Khi người dùng tái tạo bộ mã, tại sao không thể gửi lại mã cũ qua email?

**Gợi ý:** Server nên chỉ lưu digest/HMAC, không có bản rõ để “xem lại”. Gửi qua email còn tạo bề mặt lộ và làm yếu mô hình độc lập yếu tố; hãy cấp bộ mới sau step-up và thu hồi bộ cũ.

### Câu hỏi 6. Nếu pepper bị lộ nhưng mã có đủ 128 bit entropy thì điều gì xảy ra?

**Gợi ý:** Mất lớp HMAC key protection; mã ngẫu nhiên vẫn có không gian đoán khổng lồ. Tuy vậy cần đánh giá sự cố, bảo vệ key, thu hồi mã nếu có khả năng mã gốc cũng lộ, và không dựa vào entropy để bỏ qua một lần dùng.

### Câu hỏi 7. Sau khi dùng code để hoàn tất MFA, có phải gửi email “Mật khẩu đã thay đổi” không?

**Gợi ý:** Không nếu mật khẩu không đổi. Thông báo nên nói rõ **recovery code đã được sử dụng** hoặc **MFA đã được tái thiết lập**, tránh cảnh báo sai.

## 21. Câu hỏi tự kiểm tra

**1. Recovery code có giống mật khẩu không?**  
Không nhất thiết. Recovery code được hệ thống sinh ngẫu nhiên cho một mục đích khôi phục cụ thể, còn mật khẩu do người dùng chọn thường có entropy thấp hơn. Quyền sử dụng của recovery code phải được giới hạn rõ.

**2. Backup code của MFA có được phép đứng một mình để đăng nhập không?**  
Không mặc nhiên. Trong mô hình MFA backup thông thường, nó thay yếu tố thứ hai **sau khi yếu tố thứ nhất được xác minh**. Luồng recovery độc lập phải có chính sách riêng.

**3. Vì sao 16 byte CSPRNG đủ khác biệt với mã 8 chữ số?**  
16 byte ngẫu nhiên có 128 bit entropy lý tưởng, còn 8 chữ số có tối đa khoảng 26,6 bit; không gian đoán nhỏ hơn rất nhiều.

**4. Vì sao có thể dùng SHA-256/HMAC cho code ngẫu nhiên dài mà không dùng SHA-256 một vòng cho mật khẩu người dùng?**  
Mã ngẫu nhiên có entropy cao; mật khẩu con người có từ điển ứng viên dễ đoán và cần password KDF tăng chi phí mỗi phép thử.

**5. Có cần lưu plaintext code để verify về sau không?**  
Không. Lưu digest/HMAC và metadata; khi nhập code thì tính lại verifier và đối chiếu.

**6. Dùng một lần được bảo đảm bằng cách nào?**  
Bằng cập nhật trạng thái tiêu thụ **nguyên tử có điều kiện**, không chỉ kiểm tra tại application memory.

**7. Mã đã dùng nhưng client timeout có được chấp nhận lại không?**  
Không mặc nhiên. Cần flow state/retry an toàn; không tự mở lại mã đã tiêu thụ vì nguy cơ replay.

**8. Người dùng nghi lộ bộ mã nên làm gì?**  
Qua phiên/kênh tin cậy, thực hiện step-up phù hợp, tạo bộ mới và thu hồi bộ cũ; kiểm tra hoạt động bảo mật.

**9. Có nên lưu pepper trong cùng bảng recovery codes không?**  
Không. Nếu dùng HMAC key, quản lý ngoài DB với quyền truy cập và vòng đời riêng.

**10. Recovery code có thay thế rate limit và MFA policy không?**  
Không. Mã vẫn cần kiểm soát online guessing, ràng buộc mục đích, chống enumeration, audit và bảo vệ phiên.

## Ghi nhớ cốt lõi

**Recovery code là bí mật máy sinh để khôi phục một khả năng xác thực được xác định, không phải vé vượt qua mọi lớp bảo vệ.** Hãy dùng CSPRNG đủ entropy, hiển thị một lần, hướng dẫn người dùng lưu an toàn và chỉ lưu verifier (digest/HMAC) ở server. Xác minh phải kiểm tra **account, purpose, active set, chính sách flow** rồi **tiêu thụ nguyên tử** để chống replay. Khi tái tạo, thu hồi bộ cũ và thông báo sự kiện không lộ mã. Password hashing với Argon2id/scrypt/bcrypt/PBKDF2 vẫn dùng cho **mật khẩu người dùng**; không nhầm nhu cầu hash mật khẩu entropy thấp với mã ngẫu nhiên cao. Bao quanh luồng khôi phục bằng rate limit, step-up, chống phishing, quản lý phiên và audit.

## Tài liệu tham khảo

- [OWASP Multifactor Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html) — MFA, backup/recovery codes và bảo vệ khi thay đổi phương thức xác thực.
- [OWASP Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html) — token khôi phục, thời hạn, dùng một lần và chống lạm dụng.
- [OWASP Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html) — rate limit, tái xác thực và phòng chống account enumeration.
- [OWASP Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html) — salt, pepper, Argon2id, bcrypt, scrypt, PBKDF2 và chuyển đổi hash.
- [NIST SP 800-63B — Authentication and Authenticator Management](https://pages.nist.gov/800-63-4/sp800-63b.html) — quản lý yếu tố xác thực, recovery và mức bảo đảm.
- [Python secrets documentation](https://docs.python.org/3/library/secrets.html) — số ngẫu nhiên dùng cho bí mật bảo mật.
- [Python base64 documentation](https://docs.python.org/3/library/base64.html) — mã hóa/giải mã RFC 4648 Base32.
- [Python hmac documentation](https://docs.python.org/3/library/hmac.html) — HMAC và `compare_digest`.
- [RFC 9106 — Argon2 Memory-Hard Function](https://www.rfc-editor.org/rfc/rfc9106) — password KDF memory-hard để phân biệt với mã ngẫu nhiên.
