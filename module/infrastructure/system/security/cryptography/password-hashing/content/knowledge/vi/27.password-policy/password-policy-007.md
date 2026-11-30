# Exception cho hệ thống cũ: quản lý ngoại lệ chính sách mật khẩu an toàn

## 1. Khái niệm và mục tiêu

**Exception cho hệ thống cũ** (*legacy password-policy exception*) là một **ngoại lệ có phạm vi, căn cứ rủi ro, người phê duyệt và thời hạn rõ ràng** dành cho tài khoản, ứng dụng hoặc giao thức được triển khai trước khi chính sách mật khẩu hiện hành có hiệu lực. Ngoại lệ nhằm duy trì khả năng truy cập hoặc hỗ trợ di chuyển hệ thống, **không phải một lựa chọn mặc định để tiếp tục tạo mật khẩu yếu**.

Ví dụ: hệ thống từng lưu hash bằng PBKDF2-HMAC-SHA256 với số vòng thấp hơn mức hiện hành. Người dùng đã có tài khoản vẫn cần đăng nhập để chuyển sang Argon2id. Dịch vụ có thể cho phép **xác minh các record lịch sử đã nhận diện** trong giai đoạn chuyển đổi, sau đó băm lại mật khẩu người dùng vừa cung cấp bằng cấu hình mới. Điều đó khác hẳn việc cho phép tài khoản đăng ký mới dùng PBKDF2 yếu.

Bài **“Exception cho hệ thống cũ”** thuộc chương **Chính sách mật khẩu**, trong module **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING**. Module giúp lưu và xác minh mật khẩu an toàn trước dò đoán ngoại tuyến, phân biệt password hashing với mã hóa thông thường, so sánh Argon2id, bcrypt, scrypt, PBKDF2; thực hành salt, điều chỉnh chi phí tính toán, nâng cấp hash và bảo vệ luồng đăng nhập. Ngoại lệ legacy phải được đặt trong bối cảnh **đặc tính password KDF, dữ liệu hash đã lưu, quy tắc biểu diễn mật khẩu, nguy cơ dò đoán ngoại tuyến và kiểm soát truy cập trực tuyến**.

Sau bài này, bạn có thể:

- Phân biệt ngoại lệ **xác minh dữ liệu cũ** với ngoại lệ **tạo mật khẩu mới**.
- Phân loại rủi ro của hash yếu, giới hạn byte, encoding, chính sách độ dài và ứng dụng không thể nâng cấp ngay.
- Xây dựng **exception register** ghi rõ phạm vi, chủ sở hữu, biện pháp bù trừ, hạn kết thúc và tiêu chí đóng ngoại lệ.
- Thiết kế luồng dual verifier/legacy verifier **không tự fallback sang thuật toán yếu**.
- Nâng cấp hash sau khi xác minh đúng bằng **salt mới, KDF hiện hành và cập nhật có điều kiện**.
- Chọn cách xử lý khi ngoại lệ hết hạn hoặc không còn xác minh an toàn, thay vì bỏ qua kiểm soát.

## 2. Vì sao hệ thống thực tế có ngoại lệ?

Một tổ chức có thể phải vận hành đồng thời một ứng dụng mới và nhiều ứng dụng cũ:

- Tài khoản được tạo trước thời điểm có chuẩn tối thiểu về chiều dài mật khẩu.
- Database còn hash bcrypt, PBKDF2 với cost cũ, hoặc những record chưa tự mô tả đầy đủ thuật toán/salt.
- Client trước đây dùng encoding hoặc xử lý Unicode không giống client hiện tại.
- Một ứng dụng phụ thuộc thư viện cũ giới hạn số byte đầu vào, hoặc giao thức tích hợp có giới hạn ký tự.
- Một thiết bị/ứng dụng bên thứ ba không thể thay cơ chế xác thực ngay vì lịch bảo trì, hợp đồng hay khả năng tương thích.
- Hàng triệu tài khoản chỉ đăng nhập không thường xuyên, khiến việc rehash ngay lập tức **không thể thực hiện nếu không biết mật khẩu gốc**.

Những ràng buộc này có thể là **lý do xem xét ngoại lệ**, nhưng không tự động chứng minh ngoại lệ an toàn. Đối với mỗi trường hợp, phải hỏi: **có cách sửa triệt để ngay không, ngoại lệ mở thêm bề mặt tấn công nào, và ai chịu trách nhiệm thu hồi?**

### Phân biệt yêu cầu chính sách với trạng thái kỹ thuật

| Khái niệm | Ví dụ | Hệ quả |
| --- | --- | --- |
| **Chính sách hiện hành** | Mật khẩu mới phải qua kiểm tra bị lộ và được lưu bằng KDF được phê duyệt. | Áp dụng cho đăng ký/đổi/reset mật khẩu mới. |
| **Dữ liệu tồn đọng** | Record PBKDF2 cũ vẫn đang phục vụ một tài khoản. | Có thể cho verify theo profile legacy trong một cửa sổ chuyển đổi. |
| **Khả năng kỹ thuật bị hạn chế** | Client cũ chỉ gửi tối đa 16 byte mật khẩu. | Cần phân tích cách thay client/gateway, không hạ chuẩn cho toàn hệ thống. |
| **Ngoại lệ được phê duyệt** | Hệ thống X được dùng verifier cũ đến mốc T và có lớp kiểm soát bù trừ. | Phạm vi hẹp, có giám sát, thời hạn và exit criteria. |
| **Lỗ hổng không được chấp nhận** | API tự thử MD5 khi Argon2id verify lỗi. | Phải chặn; đây không phải ngoại lệ hợp lệ. |

**Ngoại lệ không làm mất bản chất rủi ro.** Nếu dữ liệu hash cũ bị lộ, đối thủ vẫn có thể dò đoán ngoại tuyến theo độ mạnh của thuật toán cũ; một biểu mẫu phê duyệt không làm PBKDF2 ít vòng trở nên mạnh hơn.

## 3. Các loại ngoại lệ thường gặp

| Nhóm ngoại lệ | Tình huống legacy | Nguy cơ | Hướng giảm thiểu/di chuyển |
| --- | --- | --- | --- |
| **KDF/cost lịch sử** | bcrypt cost cũ, PBKDF2 ít iterations, scrypt/Argon2id profile thấp. | Giảm chi phí dò đoán ngoại tuyến khi hash bị lộ. | Chỉ hỗ trợ **verify record đã có**; rehash sau xác minh thành công. |
| **Hash nhanh hoặc thiếu salt** | MD5/SHA-1/SHA-256 trực tiếp, salt cố định hay format thiếu metadata. | Dò đoán ngoại tuyến rất nhanh, dễ tái sử dụng bảng tính. | Tối thiểu hóa thời gian hỗ trợ; cân nhắc đặt lại mật khẩu thay vì giữ verifier yếu lâu dài. |
| **Giới hạn độ dài** | Ứng dụng cũ chỉ nhận 8, 16 hoặc 32 ký tự. | Ép người dùng chọn mật khẩu yếu/ngắn hoặc bị cắt âm thầm. | Sửa client/protocol; không cắt password trong backend mới. |
| **Giới hạn bcrypt input** | Một số bản bcrypt chỉ xét **72 byte** đầu. | Mật khẩu dài khác nhau có thể bị coi tương đương theo tiền tố. | Hiểu chính xác semantics legacy, không tự sửa/cắt; di chuyển an toàn sau verify. |
| **Encoding/normalization** | Hệ thống cũ dùng Latin-1, UTF-8 hoặc Unicode normalization không nhất quán. | Tài khoản cũ không xác minh được, hoặc nhiều đầu vào khác nhau cùng khớp. | Version hóa rule biểu diễn; chỉ áp dụng đúng rule của record cũ. |
| **Yêu cầu ký tự phức tạp cũ** | Mật khẩu cũ không có chữ hoa/ký tự đặc biệt; chính sách mới ưu tiên độ dài và blocklist. | Từ chối đăng nhập tài khoản cũ vì tiêu chí tạo mới, gây khóa ngoài. | Không áp tiêu chí tạo mật khẩu mới tại bước login. |
| **Ứng dụng chưa hỗ trợ MFA/SSO** | Ứng dụng cũ không thể dùng IdP/modern auth. | Đường đăng nhập yếu hơn có thể bị khai thác. | Gateway, phân đoạn mạng, hạn quyền, giám sát và kế hoạch thay thế. |
| **Tích hợp bên thứ ba** | API/thiết bị bắt buộc mật khẩu độ dài thấp. | Mật khẩu yếu trên nhiều hệ thống, rủi ro credential stuffing. | Cô lập danh tính/tài khoản dịch vụ, xoay secret, nâng giao thức hoặc thay nhà cung cấp. |

**Không nên gộp tất cả thành cờ `legacy=true`.** Mỗi loại có cách xác minh và mức ảnh hưởng khác nhau; cờ chung khiến việc hỗ trợ một hash cũ vô tình cho phép bỏ cả các kiểm tra breach, MFA và giới hạn đăng nhập.

## 4. Nguyên tắc cốt lõi khi phê duyệt ngoại lệ

### 4.1. Mặc định bảo mật, ngoại lệ là một phạm vi hẹp

Một ngoại lệ nên được giới hạn theo **ứng dụng, tập tài khoản/record đã xác định, kiểu thao tác và thời điểm**:

```text
ALLOW:
  verify một số password-hash record legacy đã có trước cutover,
  với algorithm/profile được allowlist và ràng buộc account.

DENY:
  tạo hash legacy cho account mới;
  downgrade Argon2id về hash nhanh khi verify lỗi;
  cho phép mật khẩu mới yếu trong đăng ký/đổi/reset;
  bỏ rate limit/MFA vì record là legacy.
```

Ví dụ: ngoại lệ “xác minh PBKDF2-v0 đến ngày kết thúc chuyển đổi” **không đồng nghĩa** cho phép người dùng đặt mật khẩu mới 4 ký tự hoặc sử dụng mật khẩu đã lộ. Chính sách áp dụng tại **login** khác chính sách áp dụng tại **đăng ký, đổi và reset mật khẩu**.

### 4.2. Có chủ sở hữu và thời hạn

Mỗi ngoại lệ cần một người/nhóm **chịu trách nhiệm**. Nếu đến hạn mà chưa di chuyển được, hệ thống phải có hành động theo chính sách: dừng đường cũ, yêu cầu recovery/reset hoặc thực hiện **đánh giá rủi ro lại và phê duyệt có thời hạn mới**. Không gia hạn vĩnh viễn theo mặc định.

### 4.3. Rủi ro còn lại phải được chấp nhận rõ

Các biện pháp như MFA, rate limit, phân đoạn mạng và giám sát có thể giảm **khả năng khai thác trực tuyến**, nhưng **không xóa được chi phí dò đoán ngoại tuyến thấp** của một hash MD5/PBKDF2 yếu đã bị đánh cắp. Báo cáo ngoại lệ phải ghi nhận cả rủi ro không thể bù trừ.

### 4.4. Không thêm con đường downgrade tự động

Không được diễn giải “Argon2id verify thất bại” thành “hãy thử SHA-256/MD5”. **Sai mật khẩu**, **format không hỗ trợ**, **hash record hỏng** và **lỗi tài nguyên** là những kết quả khác nhau. Chỉ truy cập verifier legacy khi account/record đã được xác định theo **schema/version đáng tin**, không dựa vào việc người dùng chọn một “chế độ cũ” trong request.

## 5. Exception register: chứng cứ và điều kiện phê duyệt

Trước khi bật ngoại lệ, lưu một mục quản trị có cấu trúc. Ví dụ minh họa:

```yaml
exception_id: "AUTH-LEGACY-042"
service: "legacy-portal"
scope:
  account_population: "accounts_created_before_cutover"
  credential_scheme: "pbkdf2-sha256-v0"
  operation: "verify_existing_password_only"
owner_team: "identity-platform"
security_reviewer: "security-architecture"
reason: "Existing credentials require user password for migration"
residual_risk: "Offline guessing cost lower than current baseline"
compensating_controls:
  - "MFA enforced for interactive access"
  - "Account and source throttling"
  - "Restricted credential database and backups"
  - "Monitoring of remaining legacy records"
expires_on: "2027-03-31"  # Ngày minh họa, không phải hạn chuẩn.
exit_criteria: "No eligible legacy records or forced recovery completed"
status: "approved"
```

Đây là **ví dụ của một exception register**, **không phải file YAML metadata bài học** và không phải cấu hình đủ để tự triển khai. Trong ứng dụng thật cần cơ chế phê duyệt, truy vết người phê duyệt, liên kết bằng chứng và quản lý thay đổi có thể kiểm toán.

### Các câu hỏi bắt buộc trước khi phê duyệt

1. Chính xác **bao nhiêu tài khoản/record** và ứng dụng nào bị ảnh hưởng? Có thống kê trước khi bật ngoại lệ không?
2. Mức yếu nằm ở thuật toán, cost, salt, encoding, độ dài hay **đường đăng nhập không có MFA**?
3. Có thể sửa client hoặc buộc đặt lại mật khẩu ngay thay vì hỗ trợ verifier legacy?
4. Nếu database hash bị lộ hôm nay, chi phí tấn công ngoại tuyến có chấp nhận được không?
5. Những lớp bù trừ nào **đã chạy thực tế** và có test/metric?
6. Khi người dùng đăng nhập thành công, việc chuyển đổi có tự hoàn thành không?
7. Ngoại lệ kết thúc khi nào, ai phê duyệt gia hạn, và tiêu chí **loại bỏ mã verifier cũ** là gì?
8. Hậu quả vận hành nếu tắt ngoại lệ: ai hỗ trợ người dùng, có reset/recovery/MFA và thông báo chưa?

Một ngoại lệ chỉ có mô tả “ứng dụng quá cũ, chưa sửa được” nhưng không có số liệu, owner, hạn kết thúc hay biện pháp giảm thiểu là **nợ bảo mật chưa được quản trị**.

## 6. Phân lớp chính sách theo thao tác

| Thao tác | Nguyên tắc áp dụng | Ngoại lệ hợp lý có thể xem xét |
| --- | --- | --- |
| **Đăng ký tài khoản mới** | Kiểm tra chính sách hiện hành và breached-password blocklist; lưu hash theo KDF/cost hiện hành. | **Không dùng verifier/hash yếu** để tạo credential mới. |
| **Đăng nhập tài khoản cũ** | Xác minh đúng biểu diễn mật khẩu và hash record gốc; giới hạn thử. | Verify profile lịch sử trong **allowlist hạn chế** nếu được phê duyệt. |
| **Đổi mật khẩu** | Xác minh quyền thay đổi, kiểm tra password mới theo chính sách hiện hành, tạo hash mới có salt mới. | Có thể cần verify **mật khẩu cũ** bằng legacy profile, không lưu mật khẩu mới bằng profile đó. |
| **Reset mật khẩu** | Xác minh recovery factor, kiểm tra password mới, tạo hash mới. | **Không cần tái tạo hash legacy** vì đã có mật khẩu mới. |
| **Rehash sau xác minh thành công** | Tạo hash mới từ password vừa được xác minh, CAS để tránh race. | Cho phép dùng verifier cũ ở bước đọc; target luôn là cấu hình mới được phê duyệt. |
| **Khôi phục hoặc mở MFA** | Đòi bằng chứng độc lập và quyền hạn phù hợp. | Không tự bỏ MFA chỉ vì account có password hash cũ. |

Ví dụ: nếu hệ thống hiện tại yêu cầu tối thiểu 15 ký tự cho mật khẩu mới của account chỉ dùng mật khẩu, **không nên từ chối đăng nhập** của một tài khoản lịch sử có mật khẩu 10 ký tự chỉ vì tiêu chí hiện hành. Sau khi verify theo record cũ, ứng dụng có thể khuyến khích/yêu cầu đổi mật khẩu theo quyết định sản phẩm, đồng thời giữ quy trình khôi phục cho người dùng không đủ bằng chứng.

**NIST SP 800-63B** khuyến nghị kiểm tra mật khẩu được chọn với danh sách mật khẩu phổ biến/đã lộ và không ép thay mật khẩu định kỳ vô cớ. Bất kỳ policy cụ thể nào của doanh nghiệp cũng cần được đối chiếu với chuẩn/quy định thực sự áp dụng cho dịch vụ; các con số trong bài chỉ để minh họa, không tự coi là yêu cầu bắt buộc của NIST.

## 7. Thiết kế verifier theo thuật toán và phiên bản

### 7.1. Đừng suy đoán thuật toán từ việc verify thất bại

Một record nên có **scheme/version** rõ ràng, hoặc định dạng tự mô tả đáng tin như PHC/MCF. Nếu đã biết account là Argon2id, verifier **chỉ** gọi Argon2id. Nếu record là legacy PBKDF2-v0 nằm trong ngoại lệ cho phép, verifier PBKDF2 dùng đúng salt/PRF/iterations đã lưu.

```mermaid
flowchart TD
    A["Login: account + password candidate"] --> B["Kiểm tra schema, byte limit, rate limit"]
    B --> C["Tra cứu account và credential record"]
    C --> D{"Scheme/version của record?"}
    D -- "Current Argon2id" --> E["Validate profile, verify Argon2id"]
    D -- "Legacy được allowlist" --> F{"Account, profile, expiry hợp lệ?"}
    F -- "Không" --> X["Từ chối an toàn / recovery"]
    F -- "Có" --> G["Verify bằng KDF legacy đúng thông số"]
    D -- "Lạ/hỏng" --> X
    E --> H{"Mật khẩu khớp?"}
    G --> H
    H -- "Không" --> I["Lỗi xác thực chung, throttle"]
    H -- "Có" --> J["MFA, trạng thái account, chính sách phiên"]
    J --> K{"Đủ mức xác thực?"}
    K -- "Không" --> L["Chỉ giữ pending MFA, không cấp session"]
    K -- "Có" --> M["Có thể rehash sang KDF hiện hành + salt mới"]
```

**Không có nhánh** “nếu mật khẩu sai ở Argon2id thì thử lại MD5”. Cũng không cho người dùng gửi `{"algorithm":"legacy"}` để buộc backend chọn thuật toán thấp hơn. Record và policy phía server mới là nguồn quyết định.

### 7.2. Bốn nhóm kết quả nội bộ

| Kết quả | Ý nghĩa | Hành động |
| --- | --- | --- |
| `MATCH` | Password khớp record hợp lệ theo đúng verifier. | Chuyển sang MFA/quy tắc account; không cấp session trước đủ yếu tố. |
| `MISMATCH` | Đã verify thành công về mặt kỹ thuật nhưng password không khớp. | Lỗi đăng nhập chung, rate limit theo chính sách. |
| `UNSUPPORTED_LEGACY` | Scheme/profile hết hạn, bị hủy hỗ trợ hoặc không có trong allowlist. | Fail closed, hướng đến reset/recovery an toàn; không thử thuật toán khác. |
| `VERIFY_ERROR` | Record lỗi, thư viện lỗi, timeout hoặc hết tài nguyên. | Không coi là sai password hay cho qua; ghi lỗi nội bộ, phản hồi phù hợp. |

Những thông tin chi tiết này dành cho **quan sát nội bộ**. Phản hồi công khai không nên phân biệt một tài khoản có tồn tại, thuộc legacy hay đang ở thuật toán nào để tránh account enumeration.

### 7.3. Allowlist cả profile cũ lẫn ngân sách tài nguyên

Ví dụ một số bản ghi legacy có cost quá cao do dữ liệu bị sửa hoặc migration sai. Nếu đưa thẳng `m,t,p`, bcrypt cost, scrypt `N,r,p` hay PBKDF2 iterations từ DB vào thư viện, một request có thể làm CPU/RAM quá tải. Cần:

- Giới hạn độ dài record và định dạng trước parse.
- Cho phép những **phiên bản và profile lịch sử thực sự tồn tại**; không nhận cost tùy ý.
- Giới hạn mật khẩu ứng viên theo chính sách tương thích và body size tại rìa.
- Giới hạn số phép KDF đồng thời, timeouts, queue và rate limit.
- Gắn metric theo **scheme/profile** để đo tồn đọng, không log password hoặc toàn bộ hash.

## 8. Mã minh họa: cổng xác minh legacy có ngày hết hạn

Ví dụ Python sau chỉ hỗ trợ **Argon2id hiện hành** và một **định dạng PBKDF2-HMAC-SHA256 lịch sử giả định**. Mục tiêu là minh họa ranh giới policy: legacy chỉ dành cho account và record đã được đánh dấu từ trước cutover, có hạn kết thúc. **Không dùng các profile PBKDF2 minh họa để tạo password hash mới.**

```python
from dataclasses import dataclass
from datetime import datetime, timezone
import hashlib
import hmac
import re

from argon2 import PasswordHasher, exceptions
from argon2.low_level import Type


@dataclass(frozen=True)
class AccountCredential:
    account_id: str
    scheme: str
    stored_hash: str
    legacy_enrolled: bool  # Giá trị tin cậy từ migration, không từ request.
    password_version: int


class UnsupportedCredential(RuntimeError):
    pass


class CredentialVerifyError(RuntimeError):
    pass


# Chỉ là chính sách ví dụ cho giai đoạn di chuyển được phê duyệt.
LEGACY_END = datetime(2027, 3, 31, tzinfo=timezone.utc)
LEGACY_PBKDF2_ITERS = {100_000, 160_000}  # Chỉ có trong dữ liệu cũ.
LEGACY_RECORD = re.compile(
    r"\Apbkdf2-sha256-v0\$([0-9]{1,7})\$([0-9a-f]{32})\$([0-9a-f]{64})\Z"
)

# Trong production, validate cả Argon2id PHC version, m/t/p,
# salt/hash lengths theo các profile đã phê duyệt trước khi verify.
current_hasher = PasswordHasher(
    type=Type.ID,
    memory_cost=64 * 1024,
    time_cost=3,
    parallelism=1,
    salt_len=16,
    hash_len=32,
)


def verify_legacy_pbkdf2(candidate: str, stored_hash: str) -> bool:
    if type(stored_hash) is not str or len(stored_hash) > 256:
        raise UnsupportedCredential("invalid_legacy_record")
    match = LEGACY_RECORD.fullmatch(stored_hash)
    if match is None:
        raise UnsupportedCredential("unknown_legacy_format")

    iterations = int(match.group(1))
    if iterations not in LEGACY_PBKDF2_ITERS:
        raise UnsupportedCredential("disallowed_legacy_cost")

    salt = bytes.fromhex(match.group(2))
    expected = bytes.fromhex(match.group(3))
    actual = hashlib.pbkdf2_hmac(
        "sha256", candidate.encode("utf-8", "strict"),
        salt, iterations, dklen=32
    )
    return hmac.compare_digest(actual, expected)


def verify_existing_password(
    credential: AccountCredential,
    candidate: str,
    now: datetime,
) -> bool:
    # Kiểm tra kích thước ứng viên trước KDF; không trim/lowercase.
    if type(candidate) is not str:
        raise ValueError("invalid_password_type")
    try:
        candidate_bytes = candidate.encode("utf-8", "strict")
    except UnicodeEncodeError as exc:
        raise ValueError("invalid_encoding") from exc
    if len(candidate_bytes) > 1024:  # Ngưỡng minh họa.
        raise ValueError("password_too_large")

    if credential.scheme == "argon2id-current":
        try:
            return current_hasher.verify(credential.stored_hash, candidate)
        except exceptions.VerifyMismatchError:
            return False
        except (exceptions.InvalidHashError, exceptions.VerificationError) as exc:
            raise CredentialVerifyError("current_verify_failed") from exc

    if credential.scheme == "pbkdf2-sha256-v0":
        if not credential.legacy_enrolled or now >= LEGACY_END:
            raise UnsupportedCredential("legacy_exception_expired")
        return verify_legacy_pbkdf2(candidate, credential.stored_hash)

    raise UnsupportedCredential("unrecognized_credential_scheme")
```

### Hạn chế và điều cần bổ sung cho production

- Đây là **ví dụ một phần**, không phải endpoint đăng nhập hay mã đã chạy thử. Cần xác minh `AccountCredential` lấy từ dữ liệu tin cậy, phân quyền truy cập credential store và kiểm soát schema, cost của Argon2id trước khi đưa record cho thư viện.
- `legacy_enrolled` cần là metadata từ **migration danh sách tài khoản có trước cutover**, không phải thuộc tính do client cấp hoặc cờ có thể bật dễ dàng.
- `LEGACY_END` là ngày demo. Chính sách thật cần config được phê duyệt, timezone thống nhất và hành động sau hết hạn; không dùng đồng hồ do client gửi.
- Tập iteration 100.000/160.000 là **giả định về dữ liệu cũ** chứ không phải số vòng đề xuất cho PBKDF2 mới. Không thêm profile chưa kiểm chứng chỉ để một record lỗi “hoạt động”.
- Ví dụ chỉ giả định encoding UTF-8, salt 16 byte và digest 32 byte cho PBKDF2-v0. Nếu hệ thống lịch sử dùng quy tắc khác, phải xác định thật chính xác từ bằng chứng triển khai; **không thử hàng loạt encoding/normalization tùy ý**.
- `VerifyMismatchError` khác các lỗi verifier/record. Không dùng `except Exception: return True` hoặc `return False` cho toàn bộ lỗi khiến hệ thống khó phát hiện sự cố.
- Chưa triển khai gateway size limit, rate limit, anti-enumeration, MFA, session, concurrency budget, rehash/CAS hay thông báo người dùng.

### Tại sao không nhận mọi PBKDF2 record như nhau?

Một record có thể khai iterations = 1 hoặc hàng trăm triệu; nếu verifier chấp nhận tùy ý, hoặc bảo mật ngoại tuyến rất yếu, hoặc backend tiêu tốn CPU quá mức. Ngoại lệ phải giới hạn theo **profile lịch sử cụ thể**. Nếu không thể xác minh record vì thiếu salt/PRF, hệ thống cần **quy trình reset/recovery**, không được bịa tham số để cho qua.

## 9. Di chuyển khỏi ngoại lệ: verify → rehash → commit

Đối với record legacy còn xác minh được, chiến lược phổ biến là **nâng cấp sau khi người dùng đăng nhập đúng** (*rehash on successful authentication*):

```mermaid
flowchart TD
    A["Account legacy còn trong phạm vi ngoại lệ"] --> B["User gửi password qua TLS"]
    B --> C["Validate request, rate limit, KDF budget"]
    C --> D["Verify theo đúng legacy record"]
    D --> E{"Khớp?"}
    E -- "Không" --> F["Lỗi chung; không migration"]
    E -- "Có" --> G["Hoàn tất MFA/reauthentication theo chính sách"]
    G --> H["Sinh Argon2id record mới với salt ngẫu nhiên"]
    H --> I["UPDATE theo old hash + password_version"]
    I --> J{"CAS thành công?"}
    J -- "Có" --> K["Đánh dấu đã di chuyển, audit metadata"]
    J -- "Không" --> L["Không ghi đè; đọc lại phiên bản mới"]
```

### Các bước triển khai

1. **Kiểm kê:** xác định số account theo thuật toán/profile và nhóm người dùng bị ảnh hưởng, không xuất password hash đầy đủ vào log.
2. **Chuẩn bị verifier mới:** thư viện KDF hiện hành có cấu hình/benchmark hợp lý; Argon2id là lựa chọn thường được ưu tiên khi phù hợp, nhưng cần yêu cầu môi trường thực tế.
3. **Xác minh đúng record cũ:** lấy salt và cost của record, dùng encoding của lúc tạo; không tạo salt mới cho **bước verify**.
4. **Thực hiện xác thực bổ sung:** nếu policy có MFA, chỉ coi đăng nhập hoàn tất khi đáp ứng đầy đủ, tránh cấp session ngay sau password-stage.
5. **Sinh hash mới:** lấy **mật khẩu gốc vừa được xác minh** làm đầu vào; tạo salt ngẫu nhiên mới và KDF profile hiện hành.
6. **Ghi có điều kiện:** chỉ cập nhật nếu `password_version` và record cũ chưa đổi; tránh ghi đè một thao tác đổi/reset mật khẩu khác diễn ra đồng thời.
7. **Dừng ngoại lệ cho record đã nâng cấp:** account về `current`; không cho fallback sang legacy về sau.
8. **Theo dõi còn tồn đọng:** tỷ lệ migration, account lâu không đăng nhập, lỗi record, tài khoản yêu cầu reset và thời gian còn lại đến hạn.

**Không thể nâng cấp hash cũ chỉ bằng cách băm chính digest cũ bằng Argon2id** và coi đó là hash của mật khẩu gốc. Nếu không có plaintext mật khẩu lúc người dùng xác thực, lựa chọn thường là **chờ đăng nhập hợp lệ hoặc thực hiện reset/khôi phục**.

### Pseudocode CAS cập nhật mật khẩu

```sql
-- Thực thi sau khi verify hợp lệ và tạo new_hash theo policy;
-- mọi :... là tham số bind, không nối chuỗi SQL thủ công.
UPDATE account_credentials
SET password_hash_record = :new_hash,
    password_scheme = 'argon2id-current',
    password_version = password_version + 1,
    password_updated_at = CURRENT_TIMESTAMP
WHERE account_id = :account_id
  AND password_scheme = :expected_legacy_scheme
  AND password_hash_record = :old_hash
  AND password_version = :expected_version;

-- 1 row: migration thành công.
-- 0 row: state đã đổi; đọc lại, KHÔNG retry ghi mù.
```

Nếu lưu lịch sử mật khẩu theo chính sách, việc đưa old record vào history và cập nhật current cần giao dịch **nguyên tử** và retention có kiểm soát. Record cũ có hash yếu vẫn là dữ liệu nhạy cảm; không giữ nó vô hạn chỉ để “đủ lịch sử”.

### Khi không còn verifier legacy

Nếu thuật toán quá yếu, mật khẩu không thể xác minh đúng, hoặc deadline đã hết, hệ thống nên chuyển sang **quy trình đặt lại mật khẩu/khôi phục tài khoản đã được xác thực**. Việc tạm khóa đường password legacy có thể làm gián đoạn truy cập nhưng an toàn hơn cố “đoán” hoặc bỏ qua verification. Chuẩn bị phương án cho người không còn truy cập email/MFA từ trước, không biến hỗ trợ thủ công thành cửa hậu.

## 10. Những điểm đặc biệt: bcrypt, Unicode, null byte và client cũ

### Bcrypt và giới hạn 72 byte

Trong nhiều triển khai bcrypt, **chỉ 72 byte đầu tiên** của password được đưa vào phép tính. Hai mật khẩu dài khác nhau nhưng giống 72 byte đầu có thể được coi như nhau. Một thư viện mới có thể **từ chối** đầu vào quá dài thay vì âm thầm cắt, dẫn đến sự cố tương thích khi cập nhật thư viện.

Đối với record legacy:

- Xác định phiên bản thư viện lúc tạo hash và cách nó xử lý **byte UTF-8**, ký tự NUL, Unicode và ngưỡng đầu vào.
- Không tự `password[:72]` vì đó là **72 ký tự** chứ chưa chắc 72 byte; cũng không tự cắt 72 byte và decode tùy tiện.
- Không tự thêm cơ chế pre-hash rồi đưa vào bcrypt nếu hash cũ được tạo theo quy tắc khác; nó không thể verify record cũ.
- Nếu một tài khoản lịch sử vẫn verify nhờ quy tắc cắt, cần nhận diện rủi ro và yêu cầu đặt lại/chuyển sang KDF mới theo chính sách; không duy trì hành vi cắt ở luồng tạo password mới.

### Unicode, khoảng trắng và encoding

Ví dụ `"é"` và `"e" + dấu kết hợp` có thể hiển thị gần giống nhưng là chuỗi code point/byte khác nhau. Hệ thống cũ có thể đã chuẩn hóa NFC, hoặc không chuẩn hóa. Một bên có thể `trim()` khoảng trắng, bên kia giữ nguyên.

**Luồng đăng nhập legacy phải tương thích với quy tắc đã dùng để tạo record**, không được tự lowercase, strip, đổi dấu hoặc thử mọi normalization để “tăng khả năng khớp”. Việc thử nhiều cách diễn giải ứng viên có thể mở rộng tập mật khẩu được chấp nhận. Nếu không biết chính xác rule cũ, cần đánh giá qua dữ liệu triển khai và test vector **được phép** trước khi bật; đừng suy đoán bằng mật khẩu thật từ log.

### Client chỉ cho phép mật khẩu ngắn

Với một ứng dụng cũ ép độ dài tối đa 16 ký tự, giải pháp lý tưởng là **sửa client hoặc thay giao thức**. Nếu có thể đứng trước ứng dụng một identity gateway, cần đánh giá cách chuyển quyền bằng token/SSO có xác thực, không thuần túy chuyển mật khẩu yếu từ ứng dụng mới xuống backend cũ.

Không nên lưu thêm một password “rút gọn” trong database, không tạo bản sao SHA-256 của password và không yêu cầu người dùng dùng cùng mật khẩu yếu cho cả ứng dụng cũ và ứng dụng mới. Nếu bắt buộc vận hành tài khoản dịch vụ phụ thuộc giao thức yếu, nên **cô lập danh tính/secret riêng** với quyền tối thiểu, xoay vòng, giám sát và kế hoạch loại bỏ.

## 11. Biện pháp bù trừ: chúng làm được và không làm được gì?

| Biện pháp | Điều giảm thiểu | Giới hạn còn lại |
| --- | --- | --- |
| **MFA / FIDO2/WebAuthn** | Khi password bị đoán hay lộ, khó chiếm tài khoản qua đường đăng nhập chuẩn. | Không làm hash cũ mạnh hơn khi DB bị lấy; recovery yếu có thể bypass MFA. |
| **Rate limit / account throttling** | Giảm online guessing và credential stuffing, kiểm soát chi phí KDF. | Không ngăn dò ngoại tuyến; khóa cứng có thể bị lạm dụng làm DoS tài khoản. |
| **Giới hạn network / conditional access** | Thu hẹp nơi được gọi ứng dụng legacy hoặc tài khoản đặc quyền. | Đối thủ có thể xâm nhập mạng tin cậy hoặc lạm dụng phiên đã bị chiếm. |
| **Quyền DB/backup tối thiểu và giám sát** | Giảm khả năng hash bị lấy cắp và giúp phát hiện truy cập bất thường. | Không sửa được tính yếu của những record đã lộ. |
| **Password breach screening khi tạo/đổi** | Chặn mật khẩu phổ biến/đã xuất hiện trong corpus hiện dùng. | Không bảo đảm mật khẩu không bị lộ; không quét được plaintext từ hash cũ. |
| **Reauthentication trước hành động nhạy cảm** | Giảm lạm dụng phiên bị đánh cắp trong đổi mật khẩu/MFA. | Không thay cho quản lý session, recovery và verifier an toàn. |
| **Phân đoạn mạng/giới hạn quyền** | Giảm tác động khi hệ thống/tài khoản legacy bị chiếm. | Không tự bảo vệ người dùng nếu cùng mật khẩu được tái sử dụng ở nơi khác. |

Một đánh giá rủi ro cần nêu rõ **biện pháp kiểm soát nào thực sự bảo vệ tấn công trực tuyến** và **vì sao rủi ro ngoại tuyến còn lại được/không được chấp nhận**. Không viết “đã có MFA nên MD5 là an toàn”.

## 12. Kế hoạch loại bỏ ngoại lệ

Một exception chỉ đáng chấp nhận khi có đường đi ra:

```text
Inventory -> Approve time-bounded exception -> Add safe legacy verifier
         -> Enforce compensating controls -> Migrate on successful login
         -> Notify/reset dormant accounts -> Disable weak verifier
         -> Remove obsolete secrets/code -> Audit and close exception
```

### Đề xuất các mốc quản trị

| Mốc | Kết quả cần quan sát | Đầu ra kiểm chứng |
| --- | --- | --- |
| **M0 — Khảo sát** | Số record legacy, thuật toán/cost, lưu lượng và nhóm người dùng. | Baseline metric, risk assessment, owner. |
| **M1 — Chặn tăng tồn đọng** | Không còn tài khoản mới/đổi password tạo legacy hash. | Test đăng ký/đổi/reset và kiểm tra code path. |
| **M2 — Di chuyển tự động** | Verify legacy hợp lệ dẫn đến rehash sau đầy đủ xác thực. | Metric migration thành công/CAS conflict/lỗi. |
| **M3 — Xử lý tài khoản ít hoạt động** | Người dùng vắng mặt nhận lộ trình reset/recovery rõ ràng. | Kế hoạch truyền thông/hỗ trợ và thống kê tồn đọng. |
| **M4 — Thu hồi exception** | Disable các scheme/profile cũ, xóa key/config/code không còn dùng. | Test fail-closed, ghi nhận rollback plan an toàn. |
| **M5 — Đóng kiểm toán** | Không còn ngoại lệ ngoài phạm vi phê duyệt. | Exception record chuyển `closed`, bằng chứng sign-off. |

**Không xóa hoặc tắt verifier cũ một cách mù quáng** khi các account chưa được xử lý và không có khôi phục khả dụng. Nhưng cũng không kéo dài ngoại lệ vì “còn vài người ít đăng nhập” nếu có thể tổ chức reset bắt buộc và một phương thức xác minh quyền sở hữu được đánh giá.

### Metric không chứa dữ liệu nhạy cảm

- Số account theo `password_scheme` và `cost_profile` ở mức tổng hợp.
- Số lượt verify legacy thành công/thất bại, cùng loại lỗi hỗ trợ.
- Tỷ lệ rehash thành công, tỷ lệ CAS conflict và số account đã ra khỏi diện ngoại lệ.
- Thời gian còn đến `exception_expiry`, số account không hoạt động cần reset.
- Độ trễ KDF p95/p99, peak RAM/CPU, số phép KDF in-flight và lỗi từ chối do quá tải.
- Tỷ lệ đăng nhập/khôi phục bị ảnh hưởng và false positive trong rate limit.

Không ghi **mật khẩu, pepper, full hash record, recovery token hoặc OTP** vào log, metric label, analytics hay ticket hỗ trợ chỉ để theo dõi migration.

## 13. Quy trình xử lý khi ngoại lệ hết hạn hoặc gặp lỗi

| Tình huống | Quyết định an toàn | Tránh |
| --- | --- | --- |
| Record legacy hợp lệ, trong thời hạn | Verify có giới hạn theo đúng scheme/profile, hoàn tất MFA và rehash theo policy. | Tạo hash cũ mới hoặc bỏ rate limit. |
| Record legacy hết hạn | Dừng verify theo chính sách, hướng người dùng đến reset/recovery đã được bảo vệ. | Im lặng gia hạn hoặc fallback không giám sát. |
| Record hỏng/thiếu salt | Cảnh báo lỗi dữ liệu và dùng đường khôi phục phù hợp. | Bịa salt, bỏ bước verify hoặc cho đăng nhập nếu parser lỗi. |
| Cost bị sửa thành cực lớn | Chặn trước KDF, báo lỗi nội bộ và điều tra. | Đưa trực tiếp cost tùy ý vào thư viện. |
| Thư viện mới thay semantics bcrypt/encoding | Dừng release, kiểm tra vector tương thích/rollback có kiểm soát. | Tự thử nhiều cách cắt/normalize không phê duyệt. |
| Rò rỉ hash legacy | Kích hoạt ứng phó, đánh giá offline guessing và đặt lại mật khẩu/phiên khi cần. | Tuyên bố MFA đã loại bỏ hết rủi ro. |
| CAS rehash thất bại | Đọc lại version/record, không ghi đè thay đổi khác. | Retry UPDATE không điều kiện. |
| Lỗi hạ tầng, thiếu RAM hoặc DB timeout | Tách lỗi khỏi `MISMATCH`, không cấp quyền, quan sát vận hành. | Gộp tất cả thành “sai mật khẩu” hoặc “xác minh thành công”. |

Đường reset/recovery phải có token ngẫu nhiên, phạm vi, thời hạn, single-use, rate limit, bảo vệ MFA khi áp dụng và kiểm soát account enumeration. Một ngoại lệ legacy đã hết hạn **không cho phép helpdesk gỡ toàn bộ MFA chỉ bằng thông tin cá nhân có thể tìm trên mạng**.

## 14. Kiểm thử ngoại lệ trước và trong migration

| Kịch bản kiểm thử | Kết quả mong đợi |
| --- | --- |
| Tạo account mới khi legacy verifier đã bật | Chỉ tạo password hash theo KDF/cost hiện hành; không có đường tạo PBKDF2-v0. |
| Đổi/reset password của account legacy | Record mới có salt ngẫu nhiên và scheme hiện hành, không tạo lại legacy hash. |
| Đăng nhập với legacy record hợp lệ, trong hạn | Verify đúng và chuyển sang MFA; sau đủ điều kiện có thể rehash. |
| Đăng nhập với legacy record nhưng thiếu entitlement | Từ chối; không chỉ tin vào prefix hash để bật ngoại lệ. |
| Legacy exception đã hết hạn | Từ chối có kiểm soát; phục hồi qua reset/recovery hợp lệ. |
| Record không nhận dạng/thiếu salt/cost ngoài allowlist | Fail closed; không gọi KDF với tham số mất kiểm soát. |
| Sai password trên Argon2id | Không thử PBKDF2/MD5; phản hồi lỗi chung. |
| Bcrypt legacy với Unicode/độ dài trên 72 byte | Theo semantics đã được chứng minh, có kế hoạch migration; không cắt tự phát. |
| Password cũ không đạt chính sách tạo mới | Vẫn xử lý login đúng theo verifier cũ; khi đổi phải theo chính sách mới. |
| Phát hiện password ứng viên mới đã bị lộ | Từ chối ở đăng ký/đổi/reset theo chính sách nguồn breach. |
| Password đúng nhưng MFA chưa hoàn tất | Không cấp session đầy đủ, không cho thao tác nhạy cảm. |
| Rehash cùng lúc với đổi/reset mật khẩu | CAS không ghi đè bản ghi mới; xử lý conflict an toàn. |
| 100+ request login đồng thời vào record memory-hard | Rate limit và ngân sách KDF giữ RAM/CPU trong giới hạn. |
| Rò rỉ thông tin qua log/trace/error tracker | Không có password, salt/hash đầy đủ, pepper, OTP, token. |
| Còn account ít hoạt động trước deadline | Có chiến lược thông báo/khôi phục và số liệu tồn đọng. |
| Đóng ngoại lệ | Verifier cũ không còn callable, config/key cũ được thu hồi theo policy. |

### Ví dụ test ý tưởng cho cổng policy

```python
# Pseudocode kiểm tra chính sách (không chạy độc lập):
assert register_new_password(...).scheme == "argon2id-current"
assert verify_existing_password(legacy_allowed, correct_password, before_expiry)
assert raises_unsupported(
    lambda: verify_existing_password(legacy_allowed, correct_password, after_expiry)
)
assert raises_unsupported(
    lambda: verify_existing_password(legacy_not_enrolled, correct_password, before_expiry)
)
assert not verify_existing_password(current_argon2id, wrong_password, before_expiry)
# Và kiểm tra verifier PBKDF2 không được gọi ở nhánh Argon2id mismatch.
```

Test đơn vị cần được bổ sung **integration test** cho database record thực, khác biệt encoding giữa thư viện lịch sử, transaction, MFA, API và observability. Không dùng mật khẩu người dùng thật để tạo test vector hoặc lưu trong repository.

## 15. Những sai lầm phổ biến

| Sai lầm | Vì sao nguy hiểm? | Cách làm đúng |
| --- | --- | --- |
| Tạo cờ `legacy_mode` toàn hệ thống, áp dụng cho mọi account. | Đường yếu có thể lan sang người dùng mới. | Giới hạn theo scheme/account/operation/expiry. |
| Nếu verify Argon2id sai thì thử MD5 hoặc PBKDF2. | Downgrade/logic không rõ, mở thêm tập trường hợp được chấp nhận. | Chọn verifier từ record/schema đáng tin. |
| Chấp nhận SHA-256 nhanh cho mật khẩu mới vì đang có ngoại lệ. | Dò đoán ngoại tuyến nhanh nếu DB bị lộ. | Không tạo hash yếu mới; chỉ verify record cũ có kiểm soát. |
| Hash digest cũ bằng Argon2id rồi gọi là migration. | Record mới không phải hash của mật khẩu gốc. | Rehash từ plaintext vừa được xác minh hoặc reset. |
| Tắt MFA cho nhóm legacy để giảm lỗi tương thích. | Một lần lộ password có thể đủ chiếm tài khoản. | Duy trì/đặt lớp bù trừ hoặc có phương án truy cập an toàn khác. |
| Tự `trim`, lowercase hoặc thử mọi encoding trước verify. | Làm thay đổi bí mật hoặc mở rộng tập password chấp nhận. | Ghi nhận chính xác semantics theo phiên bản. |
| Cắt mật khẩu để vừa giới hạn bcrypt mà không có kiểm thử. | Có thể coi nhiều mật khẩu khác nhau là cùng một bí mật. | Phân tích byte-limit cũ, quản lý migration. |
| Để PBKDF2 iterations hoặc Argon2id `m` từ DB không kiểm soát. | Có thể gây DoS CPU/RAM. | Profile allowlist và concurrency budget. |
| Đánh giá ngoại lệ đã an toàn vì hệ thống đặt rate limit. | Rate limit không bảo vệ dò đoán ngoại tuyến. | Phân tích rủi ro residual và bảo vệ database/backup. |
| Không có thời hạn, owner hay exit criteria. | Legacy tồn tại vĩnh viễn, phạm vi phình rộng. | Exception register có phê duyệt và đóng bằng chứng. |
| Ghi toàn bộ hash/secret vào log để kiểm tra tài khoản cũ. | Lộ thêm dữ liệu phục vụ dò đoán offline. | Chỉ log scheme/profile/metric tổng hợp và request ID an toàn. |
| Ép chính sách tạo mới ngay khi login, chặn password cũ. | Người dùng hợp lệ bị khóa trước khi có cơ hội di chuyển. | Phân biệt verifier login và validation tạo/đổi password. |
| Rehash UPDATE không kiểm tra version. | Ghi đè password vừa được người dùng đổi. | CAS theo version và hash cũ, xử lý conflict. |

## 16. Tình huống thực hành

**Tình huống A — PBKDF2 cũ có 100.000 iterations.** Dịch vụ hiện dùng Argon2id; nhóm kỹ thuật muốn xóa ngay mọi bản ghi cũ nhưng nhiều tài khoản chưa đăng nhập trong năm qua.

*Phân tích:* Có thể bật verifier legacy có thời hạn cho nhóm record lịch sử đã kiểm kê, kèm MFA/rate limit và rehash khi đăng nhập đúng. Đồng thời chuẩn bị reset/recovery cho account lâu không dùng. Không tạo thêm PBKDF2-v0 sau cutover.

**Tình huống B — Client bcrypt cũ cắt password tại 72 byte.** Bản cập nhật thư viện mới từ chối mật khẩu dài, khiến một số người không đăng nhập được.

*Phân tích:* Cần xác minh semantics cũ và phạm vi bị ảnh hưởng qua test vector hợp lệ; không tự cắt 72 **ký tự** hoặc đổi encoding. Có thể phải dùng lộ trình verify tương thích có giới hạn rồi yêu cầu đổi mật khẩu, hoặc reset nếu không thể xác minh an toàn.

**Tình huống C — Tài khoản mới được tạo bằng MD5 vì một service bật `LEGACY_AUTH=true`.** Ngoại lệ dự kiến cho một nhóm cũ nhưng lan sang flow đăng ký.

*Phân tích:* Đây là lỗi phân vùng chính sách. Chặn đường tạo MD5, giới hạn ngoại lệ chỉ cho verify account được đánh dấu từ migration, tìm và xử lý record mới tạo sai, kiểm tra audit và cập nhật test.

**Tình huống D — Sau khi MFA hoàn tất, hai request cùng cập nhật password hash.** Một request đổi mật khẩu còn request khác rehash record cũ.

*Phân tích:* Cả hai phải dùng version/CAS. Rehash thua không được ghi đè mật khẩu mới; phải đọc lại trạng thái và kết thúc an toàn, không tạo session bằng trạng thái account đã bị thay đổi trái policy.

**Tình huống E — Thiết bị legacy chỉ hỗ trợ password dài 8 ký tự.** Đội sản phẩm muốn cho mọi tài khoản giảm giới hạn độ dài để thiết bị dùng được.

*Phân tích:* Không hạ chính sách toàn hệ thống. Xem xét gateway/SSO/tài khoản thiết bị riêng với quyền tối thiểu, phân đoạn mạng và lịch thay thiết bị. Nếu rủi ro không thể chấp nhận, có thể phải dừng tích hợp.

**Tình huống F — Người dùng có password ngắn trước đây nhưng bị từ chối login theo rule tạo mới.** Validator yêu cầu mọi mật khẩu gửi vào phải đủ 15 ký tự trước khi gọi verifier.

*Phân tích:* Rule tạo password mới không nên dùng để loại ứng viên ở login nếu tài khoản lịch sử có bí mật ngắn hợp lệ. Verify theo record; sau khi xác minh và hoàn tất yếu tố cần thiết, yêu cầu thiết lập mật khẩu mới bằng chính sách hiện hành.

**Tình huống G — Một phần database cũ thiếu salt.** Code tự thêm salt cố định để “phục hồi” khả năng xác minh.

*Phân tích:* Không thể tái tạo verifier cũ bằng cách bịa metadata. Cần điều tra nguồn record, xác minh có còn bản sao/metadata hợp lệ không, nếu không thì dùng recovery/reset; không dùng “trùng” giả để cấp quyền.

**Tình huống H — Ngoại lệ đã quá hạn nhưng chưa có người chịu trách nhiệm.** Ứng dụng vẫn giữ endpoint legacy vì “xóa có thể gây lỗi”.

*Phân tích:* Cần owner, số liệu tồn đọng, quyết định rủi ro và kế hoạch hỗ trợ người dùng. Gia hạn nếu thực sự cần phải qua phê duyệt **mới, có hạn và biện pháp bù trừ**; không gia hạn tự động.

### Checklist trước khi chấp nhận một exception

- [ ] Đã xác định đúng **hệ thống, account population, scheme/profile, thao tác và hạn kết thúc**.
- [ ] Có chủ sở hữu, người phê duyệt rủi ro, bằng chứng kỹ thuật và tiêu chí đóng ngoại lệ.
- [ ] Không dùng ngoại lệ để tạo hash yếu hoặc cho phép mật khẩu mới không đạt policy.
- [ ] Có allowlist verifier và profile lịch sử; không fallback theo lỗi verify hoặc cờ client.
- [ ] Giới hạn body, kích thước password, record, work factor, rate limit và KDF đồng thời.
- [ ] Xác minh encoding, Unicode, bcrypt byte limit theo semantics đã được ghi nhận.
- [ ] Có MFA/conditional access, giảm quyền và kiểm soát DB/backup theo mức rủi ro.
- [ ] Phân biệt password mismatch, unsupported record, hạ tầng lỗi và hạn ngoại lệ.
- [ ] Rehash sau xác minh đúng bằng KDF hiện hành, salt mới; CAS để không ghi đè đổi password.
- [ ] Đường reset/recovery cho account không thể verify và account ít hoạt động đã được đánh giá.
- [ ] Metric theo scheme/profile và hạn kết thúc; **không log password hoặc full hash record**.
- [ ] Test ngăn tạo legacy credential mới và không cho fallback sang MD5/SHA-1.
- [ ] Kế hoạch vô hiệu hóa verifier cũ, dọn key/config, thông báo và đóng exception được kiểm chứng.

## 17. Ghi nhớ

**Exception cho hệ thống cũ là một quyết định quản trị rủi ro tạm thời, không phải tiêu chuẩn mật khẩu song song.** Có thể cần hỗ trợ xác minh một số record được tạo trước khi chính sách hiện hành áp dụng, nhưng việc này phải giới hạn theo **record, account, thao tác, thời hạn và người phê duyệt**. Tất cả mật khẩu mới cần đáp ứng chính sách mới và được lưu bằng password KDF phù hợp, salt ngẫu nhiên và cost đã benchmark.

Mục tiêu cuối cùng là **loại bỏ ngoại lệ**: verify đúng record cũ, hoàn tất các yêu cầu MFA, rehash từ mật khẩu vừa được người dùng cung cấp với salt mới, cập nhật CAS và chuẩn bị recovery an toàn cho tài khoản chưa di chuyển. Biện pháp bù trừ như rate limit, MFA và phân đoạn mạng giúp giảm rủi ro trực tuyến nhưng **không xóa được rủi ro dò đoán ngoại tuyến** của hash yếu đã lộ.

### Tài liệu tham khảo

- NIST, [SP 800-63B: Digital Identity Guidelines](https://pages.nist.gov/800-63-4/sp800-63b.html) — chính sách mật khẩu, danh sách mật khẩu phổ biến/đã lộ và quản lý authenticator.
- OWASP, [Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html) — chọn KDF, salt, work factor, nâng cấp password hash.
- OWASP, [Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html) — reauthentication, login throttling, xử lý lỗi và bảo vệ tài khoản.
- OWASP, [Multifactor Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html) — MFA và bảo vệ các luồng đăng nhập/khôi phục.
- OWASP, [Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html) — reset token và khôi phục an toàn khi không thể xác minh record cũ.
- RFC 9106, [Argon2 Memory-Hard Function](https://www.rfc-editor.org/rfc/rfc9106) — cấu trúc, biến thể và tham số Argon2.
- [argon2-cffi documentation](https://argon2-cffi.readthedocs.io/) — API verify và rehash password hash record.
