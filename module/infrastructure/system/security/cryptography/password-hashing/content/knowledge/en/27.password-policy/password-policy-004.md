# Quy tắc expiration: khi nào mật khẩu cần hết hạn và phải thay đổi?

## 1. Mật khẩu có nhất thiết phải đổi sau mỗi 30, 60 hoặc 90 ngày?

Một ứng dụng yêu cầu người dùng **đổi mật khẩu sau mỗi 90 ngày**, bất kể có dấu hiệu rủi ro hay không. Để dễ nhớ, một số người đổi từ `Welcome2025!` thành `Welcome2026!`, hoặc viết mật khẩu mới lên giấy. Chính sách có vẻ nghiêm ngặt nhưng có thể tạo **mật khẩu dễ dự đoán hơn** và khiến người dùng mất thời gian khôi phục tài khoản mà không giải quyết các đường tấn công chủ yếu.

**Password expiration** là quy tắc đặt thời điểm hoặc điều kiện khiến mật khẩu hiện tại **không còn được chấp nhận để tiếp tục sử dụng bình thường**. Trong hệ thống hiện đại, không nên đánh đồng expiration với việc **bắt buộc luân chuyển mật khẩu định kỳ cho mọi người**.

Hướng dẫn NIST SP 800-63B về *memorized secrets* nhấn mạnh **không yêu cầu đổi mật khẩu định kỳ tùy ý**, nhưng phải **yêu cầu thay đổi nếu có bằng chứng mật khẩu bị xâm phạm**. Các tổ chức còn có thể chịu những quy định/hợp đồng riêng, cần nhận diện rõ ngoại lệ và nguồn yêu cầu thay vì mặc định “90 ngày là chuẩn bảo mật”.

Trong chương **Chính sách mật khẩu**, đề mục **“Quy tắc expiration”** của mô-đun **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING** được đặt trong bối cảnh toàn bộ vòng đời mật khẩu: dùng Argon2id, bcrypt, scrypt hoặc PBKDF2 với salt và chi phí tính toán phù hợp, chống dò đoán ngoại tuyến, xác minh ở đăng nhập, nâng cấp hash và bảo vệ account recovery.

Kết thúc bài, người học cần:

1. Phân biệt **độ tuổi mật khẩu**, **mật khẩu tạm thời**, **bằng chứng bị lộ**, **ngày nâng cấp hash**, **hạn dùng reset token** và **hạn phiên đăng nhập**.
2. Biết khi nào **không** nên buộc đổi mật khẩu theo lịch và khi nào **phải** yêu cầu đổi dựa trên sự cố.
3. Thiết kế quy trình ép đổi an toàn mà **không cấp phiên đầy đủ cho bí mật đã bị nghi ngờ**.
4. Kết hợp expiration với MFA, rate limiting, blocklist, cảnh báo và bảo vệ session.
5. Triển khai, kiểm thử và vận hành chính sách có thể giải thích, đo lường được, không làm người dùng vô tình bị khóa.

**Ý chính:** mật khẩu không “yếu dần” chỉ vì lịch đã qua 90 ngày; rủi ro phụ thuộc sức đoán của mật khẩu, mức bảo vệ password hash, khả năng mật khẩu bị lộ/tái sử dụng và hoạt động của tài khoản. Thời gian có thể là **một tín hiệu**, nhưng không nên tự động thay thế đánh giá rủi ro.

## 2. Phân biệt năm loại “hết hạn” dễ bị lẫn lộn

| Khái niệm | Đối tượng hết hạn | Điều cần làm khi đến hạn |
| --- | --- | --- |
| **Periodic password expiration** | Mật khẩu do người dùng nhớ sau một số ngày cố định | Không nên mặc định áp dụng cho mọi tài khoản chỉ vì thời gian |
| **Compromise-triggered password change** | Mật khẩu được xác định hoặc có bằng chứng đáng tin đã lộ/bị đoán | Buộc đổi qua kênh được xác minh, đánh giá các phiên và MFA |
| **Temporary credential expiration** | Mật khẩu tạm/thông tin truy cập do hệ thống hoặc quản trị cấp có phạm vi hạn chế | Hạn chế dùng, đổi thành mật khẩu cá nhân đủ mạnh theo chính sách, tránh tái sử dụng |
| **Reset/recovery token expiration** | Token ngẫu nhiên được cấp để reset mật khẩu hoặc phục hồi tài khoản | Token hết hạn/dùng một lần; **không** đồng nghĩa password hash hết hạn |
| **Session or reauthentication timeout** | Session, refresh token hoặc độ mới của lần xác thực | Đăng nhập hoặc step-up lại; **không bắt buộc** tạo mật khẩu mới chỉ vì cookie đã hết hạn |

Ngoài ra còn có **hash parameter aging**: một password hash được tạo cách đây lâu bằng bcrypt cost thấp, PBKDF2 iterations cũ hoặc thuật toán không còn khuyến nghị. Trường hợp này ưu tiên **verify hash cũ rồi rehash bằng thuật toán/cost mới sau khi người dùng đăng nhập đúng**; không nhất thiết phải buộc người dùng chọn mật khẩu khác chỉ vì metadata hash đã cũ.

**Pepper rotation** cũng khác expiration của mật khẩu: thay secret pepper yêu cầu kế hoạch riêng về phiên bản khóa, bộ xác minh tương thích và phương án reset khi cần. Không thể “đổi pepper trong hash cũ” bằng cách sửa vài byte metadata mà không có dữ liệu để tính lại.

### Ví dụ vòng đời

```text
T0: Người dùng đặt một passphrase mạnh.
    Server lưu Argon2id hash + salt riêng + m/t/p.

T0 + 9 tháng: Cost Argon2id của hệ thống được nâng lên.
    Đăng nhập đúng -> verify hash cũ -> rehash với salt/cost mới.
    Không nhất thiết phải chọn password mới.

T0 + 10 tháng: Có bằng chứng password của tài khoản đã bị lộ.
    Đánh dấu phải đổi mật khẩu, xác minh quyền truy cập,
    yêu cầu secret MỚI, xử lý session/refresh tokens.

T0 + 10 tháng + 1 ngày: Session hết hạn.
    Người dùng cần xác thực lại; không phải tự động đổi password thêm lần nữa.
```

## 3. Vì sao đổi mật khẩu định kỳ có thể gây phản tác dụng?

### 3.1. Người dùng thường chọn biến thể dễ dự đoán

Nếu hệ thống bắt thay mật khẩu liên tục, người dùng có thể đổi một chữ số, thêm ký tự hoặc tăng số tháng. Các biến thể như vậy có **mối tương quan mạnh** với mật khẩu cũ. Nếu kẻ tấn công biết một phiên bản, việc đoán phiên bản sau có thể rẻ hơn nhiều so với tìm một mật khẩu hoàn toàn mới.

Ép dùng mật khẩu khác mỗi kỳ cũng có thể làm tăng việc ghi mật khẩu ở nơi không an toàn, dùng lại giữa các dịch vụ hoặc cần hỗ trợ reset liên tục.

### 3.2. Không khắc phục được rò rỉ tại thời điểm đã xảy ra

Khi một mật khẩu bị phishing hôm nay, chính sách “đổi trong vòng 90 ngày” để lại một khoảng thời gian nguy hiểm. Cần **phát hiện, giới hạn và phản ứng khi có sự cố**, không đợi lịch.

Ngược lại, mật khẩu khó đoán, chưa có dấu hiệu bị lộ và được bảo vệ bằng Argon2id/scrypt/bcrypt/PBKDF2 với salt/cost phù hợp không tự động trở thành mật khẩu dễ đoán chỉ vì đã được dùng lâu.

### 3.3. Lịch đổi mật khẩu không thay thế các lớp bảo vệ khác

| Rủi ro | Biện pháp chính | Vì sao expiration theo lịch không đủ? |
| --- | --- | --- |
| Lộ database password hash | Password KDF chuyên dụng, salt riêng, work factor và mật khẩu khó đoán | Kẻ tấn công có thể đoán ngay từ dump cũ; đổi theo lịch sau đó không hồi tố bảo vệ |
| Credential stuffing | Mật khẩu riêng cho từng dịch vụ, MFA, rate limit, phát hiện hành vi bất thường | Kẻ tấn công có thể đăng nhập trước ngày bắt buộc đổi |
| Phishing mật khẩu | MFA chống phishing/passkey, nhận diện sự cố, phiên an toàn | Mật khẩu bị lấy vẫn hợp lệ cho đến khi đổi/thu hồi |
| Chiếm session cookie | Quản lý session, reauthentication/step-up, phát hiện và revoke | Đổi mật khẩu có thể không tự thu hồi cookie đã bị đánh cắp |
| Password reset token bị lộ | Token entropy cao, hạn ngắn, dùng một lần, chống leak URL/log | Đổi password định kỳ không làm reset link đã lộ trở nên an toàn |
| Mật khẩu tạm thời do admin cấp | Grant ngắn hạn, scope hẹp và đổi sau xác minh | Lịch 90 ngày là quá dài cho bí mật tạm thời |

**Kết luận:** chính sách mạnh tập trung vào **tạo mật khẩu đủ tốt, phát hiện lộ, đổi đúng thời điểm và bảo vệ phiên**, thay vì chỉ tăng số lần người dùng bị ép thay mật khẩu.

## 4. Những sự kiện nào nên kích hoạt thay đổi mật khẩu?

Không phải mọi tín hiệu bất thường đều chứng minh mật khẩu bị lộ. Chính sách cần phân biệt **bằng chứng xác định**, **nghi ngờ đáng kể** và **bất thường yếu**.

| Sự kiện | Mức chắc chắn | Phản ứng nên cân nhắc |
| --- | --- | --- |
| Người dùng xác nhận đã nhập mật khẩu vào trang phishing | Bằng chứng trực tiếp/đáng tin | Buộc đổi mật khẩu, bảo vệ session, rà soát MFA và thao tác gần đây |
| Password được xác nhận nằm trong vụ lộ dữ liệu liên quan, có căn cứ tài khoản | Tùy chất lượng nguồn | Chặn tiếp tục dùng secret đã lộ, yêu cầu đổi an toàn |
| Xác nhận chiếm tài khoản bằng mật khẩu | Cao | Khóa/giảm quyền phù hợp, điều tra, đặt lại mật khẩu và revoke phiên rủi ro |
| Hệ thống đã vô tình ghi mật khẩu rõ vào log/tracker | Cao với tập tài khoản bị ảnh hưởng | Xử lý sự cố dữ liệu, kiểm soát quyền truy cập log và buộc đổi tài khoản ảnh hưởng |
| Password xuất hiện trong danh sách mật khẩu phổ biến/đã lộ khi người dùng **tạo mới** | Tín hiệu mật khẩu không phù hợp | Từ chối mật khẩu mới và yêu cầu chọn giá trị khác |
| Nhiều lần đăng nhập sai từ một IP | Thấp–trung bình | Rate limit, giám sát, MFA step-up nếu cần; **chưa đủ** để buộc đổi ngay |
| Đăng nhập từ mạng/thiết bị mới | Có thể hợp lệ | Xác thực tăng cường theo rủi ro, không mặc định password đã lộ |
| Password hash sử dụng cost cũ nhưng không có bằng chứng lộ secret | Rủi ro kỹ thuật của verifier | Nâng cấp hash sau verify; có thể cần reset nếu thuật toán cũ phải ngừng hỗ trợ |
| Người dùng chủ động yêu cầu đổi | Ý định hợp lệ cần xác minh | Cho phép đổi sau xác thực/reauthentication phù hợp |
| Mật khẩu tạm thời được cấp lần đầu | Credential dùng trong giai đoạn chuyển tiếp | Bắt chọn mật khẩu cá nhân trước khi có quyền sử dụng đầy đủ |

### Bằng chứng “password trong breach” cần được diễn giải cẩn trọng

Việc **một chuỗi mật khẩu** xuất hiện trong danh sách đã lộ là lý do để **không chấp nhận chuỗi đó làm mật khẩu mới**. Tuy nhiên, không nên kết luận rằng **chính tài khoản này đã bị chiếm** chỉ từ việc người dùng chọn một mật khẩu phổ biến. Hành động phù hợp có thể là yêu cầu đổi sang mật khẩu không nằm trong blocklist, kết hợp kiểm tra session/rủi ro nếu có thêm tín hiệu.

Nếu phát hiện một tập tài khoản bị ảnh hưởng bởi sự cố database/đăng nhập, phải xác định phạm vi và mức tin cậy của thông tin, áp dụng ứng phó có kiểm soát, **không gửi hàng loạt cảnh báo “mật khẩu đã lộ” thiếu căn cứ**.

## 5. Xây chính sách dựa trên trạng thái thay vì chỉ so ngày

Một bản ghi tài khoản có thể chứa trạng thái password lifecycle như:

| Trường | Ý nghĩa | Lưu ý |
| --- | --- | --- |
| `password_hash` | Password verifier Argon2id/bcrypt/scrypt/PBKDF2 | Salt/cost đi cùng hash hoặc metadata; không lưu mật khẩu rõ |
| `password_changed_at` | Lần tạo mật khẩu hiện tại | Lưu UTC từ server; không xem như salt |
| `must_change_password` | Có yêu cầu đổi trước khi tiếp tục | Trạng thái server, không nhận từ client |
| `change_reason` | `compromise`, `temporary`, `policy_exception`, `user_request`… | Không công khai chi tiết giúp liệt kê tài khoản |
| `credential_version` | Phiên bản để kiểm soát cập nhật đồng thời và session revocation | Tăng khi đổi secret; không dùng làm salt |
| `compromise_detected_at` | Mốc hệ thống đánh dấu sự cố | Phân quyền, truy vết và bảo vệ riêng tư |
| `last_strong_auth_at` | Thời điểm step-up/MFA đủ mạnh gần nhất | Không nhầm với thời gian refresh session |
| `password_policy_profile` | Chính sách áp dụng cho loại tài khoản | Có thể tồn tại ngoại lệ quy định/IdP |

**Không tự thêm cột ngày hết hạn cho mọi người dùng nếu sản phẩm không có yêu cầu thực tế.** Với một chính sách không buộc đổi định kỳ, `password_changed_at` vẫn có ích cho audit, trạng thái chuyển đổi và kiểm tra rủi ro, nhưng **không phải đồng hồ đếm ngược ép đổi**.

### 5.1. State machine

```mermaid
flowchart TD
    A["Mật khẩu hiện hành được xác minh"] --> B{"Có chỉ báo compromise / revoked?"}
    B -->|Có| C["Giới hạn truy cập và quy trình đổi/reset đã xác minh"]
    B -->|Không| D{"Là credential tạm thời hoặc có lệnh đổi hợp lệ?"}
    D -->|Có| E["Phiên hạn chế: chỉ đổi mật khẩu và bước an toàn cần thiết"]
    D -->|Không| F{"Có yêu cầu max_age cụ thể, đã đến hạn?"}
    F -->|Có| E
    F -->|Không| G["Hoàn tất MFA và chính sách đăng nhập"]
    E --> H["Kiểm tra mật khẩu mới; tạo hash/salt mới"]
    C --> H
    H --> I["Cập nhật nguyên tử + credential version"]
    I --> J["Thu hồi phiên/grant theo mức rủi ro, thông báo"]
    J --> G
```

Đây là sơ đồ **khái niệm**. Trường hợp có bằng chứng credential bị chiếm, **không được chỉ xác minh lại chính mật khẩu đã lộ rồi cấp ngay toàn quyền đổi bí mật**; phải xác định thêm bằng chứng khôi phục độc lập hoặc step-up phù hợp theo mức rủi ro.

### 5.2. Thứ tự kiểm tra là quan trọng

Một luồng đăng nhập có thể:

1. Kiểm tra kích thước request, rate limit và năng lực KDF.
2. Lấy bản ghi tài khoản và **verify mật khẩu bằng hash lịch sử**.
3. Đánh giá tình trạng account/credential, những tín hiệu compromise và yêu cầu MFA.
4. Nếu phải đổi mật khẩu, chỉ tạo **pre-auth/restricted flow** có đủ điều kiện xác minh quyền đổi, **không cấp full session**.
5. Sau khi đổi thành công và đáp ứng các bước MFA/reauthentication cần thiết, cấp phiên phù hợp.

Không nên để client chỉ cần sửa `password_expired=false` trong JSON là vượt qua bước hạn chế.

## 6. Khi có quy định buộc đổi định kỳ: quản lý ngoại lệ minh bạch

Một số tổ chức chịu yêu cầu hợp đồng, quy định nội bộ cũ hoặc điều kiện kiểm toán riêng. Nếu thật sự phải áp **maximum password age**, cần ghi:

- **Nguồn nghĩa vụ:** chính sách văn bản, tiêu chuẩn hoặc ràng buộc hợp đồng cụ thể; thời điểm áp dụng và người sở hữu.
- **Đối tượng:** người dùng nào, loại tài khoản nào, ứng dụng hay IdP nào có quyền cưỡng chế.
- **Ngưỡng:** số ngày và cách tính (UTC), xử lý thiếu dữ liệu thời gian hoặc di chuyển từ hệ thống cũ.
- **Grace period** nếu được phép: phạm vi quyền trong thời gian chờ và khi đã hết hạn.
- **Cơ chế thông báo:** không gửi mật khẩu/link nguy hiểm, tránh quấy rối và quá nhiều thông báo.
- **Hỗ trợ/khôi phục:** khi người dùng không thể hoàn tất MFA hoặc quên mật khẩu, tránh khóa tài khoản không hồi phục.
- **Đo hiệu quả:** số lần đổi, tỷ lệ hỗ trợ, password reuse, nguy cơ chiếm tài khoản; đánh giá lại ngoại lệ định kỳ.

Nếu yêu cầu thực tế là **vòng đời bí mật máy–máy (API keys, service credentials)**, không nên áp máy móc quy tắc ấy cho mật khẩu đăng nhập do con người nhớ. Khóa dịch vụ có khả năng luân chuyển tự động và đôi khi cần rotation theo quy trình quản lý secret riêng.

### 6.1. Tránh “đổi mật khẩu trong vòng 24 giờ hoặc khóa toàn bộ”

Khi gần ngày hết hạn, dịch vụ có thể nhắc trong phiên đăng nhập đã xác thực; khi hết hạn, đưa người dùng vào **luồng đổi mật khẩu hạn chế**, không cho phép truy cập dữ liệu nhạy cảm trước khi đáp ứng chính sách. Đường khôi phục cho người quên mật khẩu phải tiếp tục hoạt động, được chống account enumeration và rate limit.

**Không tạo tài khoản không thể khôi phục**: nếu đổi mật khẩu yêu cầu mật khẩu cũ nhưng người dùng quên, phải có đường reset đã xác minh phù hợp. Nếu MFA cũng mất, áp dụng account recovery riêng, không tự động hủy MFA để “giải quyết expiration”.

### 6.2. Không thay mật khẩu bằng quy tắc dự đoán được

Không tạo mật khẩu mới dạng `old_password + month`, không gửi mật khẩu tạm rõ trong email dài hạn, và không tự đặt mật khẩu mới từ username/ngày sinh. Người dùng phải chọn một bí mật độc lập, đủ mạnh; với credential tạm, dùng kênh phát hành an toàn và buộc thay trước khi có quyền đầy đủ.

## 7. Thực hành Python: quyết định chính sách expiration trên backend

Mã sau minh họa **bộ policy thuần**, không xử lý HTTP, password hashing, cơ sở dữ liệu hoặc xác minh danh tính. Mọi trường trạng thái là dữ liệu **đã được backend tin cậy ghi nhận**, không lấy trực tiếp từ request client.

```python
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from enum import Enum


class CredentialDecision(str, Enum):
    CONTINUE_AUTHENTICATION = "continue_authentication"
    REQUIRE_RESTRICTED_CHANGE = "require_restricted_change"
    REQUIRE_SECURE_RECOVERY = "require_secure_recovery"
    REVIEW_RISK = "review_risk"


@dataclass(frozen=True)
class PasswordCredentialState:
    password_changed_at: datetime
    is_temporary: bool
    must_change_password: bool
    confirmed_compromise: bool
    suspicious_activity: bool
    # None = không buộc hết hạn định kỳ. Chỉ đặt số ngày nếu có
    # chính sách ngoại lệ đã được phê duyệt.
    maximum_age_days: int | None = None


def credential_expiration_decision(
    state: PasswordCredentialState, now: datetime
) -> CredentialDecision:
    if now.utcoffset() is None:
        raise ValueError("now must be timezone-aware")
    if state.password_changed_at.utcoffset() is None:
        raise ValueError("password_changed_at must be timezone-aware")

    # Bằng chứng compromise cần quy trình khôi phục/reauth riêng.
    # Không cấp full session dựa vào mật khẩu có thể đã lộ.
    if state.confirmed_compromise:
        return CredentialDecision.REQUIRE_SECURE_RECOVERY

    if state.suspicious_activity:
        return CredentialDecision.REVIEW_RISK

    if state.is_temporary or state.must_change_password:
        return CredentialDecision.REQUIRE_RESTRICTED_CHANGE

    if state.maximum_age_days is None:
        return CredentialDecision.CONTINUE_AUTHENTICATION

    if state.maximum_age_days <= 0:
        raise ValueError("Invalid policy maximum_age_days")

    age = now - state.password_changed_at
    if age < timedelta(0):
        return CredentialDecision.REVIEW_RISK  # Kiểm tra đồng hồ/dữ liệu.
    if age >= timedelta(days=state.maximum_age_days):
        return CredentialDecision.REQUIRE_RESTRICTED_CHANGE

    return CredentialDecision.CONTINUE_AUTHENTICATION
```

Ví dụ:

```python
now = datetime.now(timezone.utc)

normal = PasswordCredentialState(
    password_changed_at=now - timedelta(days=400),
    is_temporary=False,
    must_change_password=False,
    confirmed_compromise=False,
    suspicious_activity=False,
    maximum_age_days=None,
)
assert credential_expiration_decision(
    normal, now
) == CredentialDecision.CONTINUE_AUTHENTICATION

mandatory_policy = PasswordCredentialState(
    password_changed_at=now - timedelta(days=91),
    is_temporary=False,
    must_change_password=False,
    confirmed_compromise=False,
    suspicious_activity=False,
    maximum_age_days=90,
)
assert credential_expiration_decision(
    mandatory_policy, now
) == CredentialDecision.REQUIRE_RESTRICTED_CHANGE

compromised = PasswordCredentialState(
    password_changed_at=now - timedelta(days=1),
    is_temporary=False,
    must_change_password=False,
    confirmed_compromise=True,
    suspicious_activity=False,
)
assert credential_expiration_decision(
    compromised, now
) == CredentialDecision.REQUIRE_SECURE_RECOVERY
```

**Đọc đúng ví dụ:** tài khoản `normal` có password 400 ngày tuổi nhưng **không bị buộc đổi** vì không có chỉ báo compromise và policy không đặt max age. Tài khoản `mandatory_policy` bị hạn chế do có yêu cầu ngoại lệ 90 ngày. `compromised` cần quy trình có kiểm chứng dù mật khẩu chỉ mới được đổi một ngày.

### 7.1. Những việc bộ policy chưa làm

- Không chứng minh người gọi là chủ tài khoản; password verify, MFA và account recovery cần lớp riêng.
- Không tự gửi email/hiển thị thông báo khác nhau cho account tồn tại/không tồn tại.
- Không cấp session hoặc quyền đổi mật khẩu. **Authorization** và thao tác dữ liệu thực hiện ở server riêng.
- Không sửa trạng thái tài khoản; cần transaction với version hoặc cập nhật có điều kiện.
- Không xác định một tín hiệu đáng ngờ có đủ là bằng chứng compromise; việc gắn cờ cần quy trình giám sát/ứng phó.
- Không tự nâng cấu hình KDF; phần đó thuộc password hashing và rehash sau verify.

## 8. Quy trình đổi mật khẩu bắt buộc mà không tạo đường bypass

Một chính sách expiration có thể bị lợi dụng nếu ứng dụng **cho mật khẩu đã bị nghi lộ** đổi sang mật khẩu mới mà không cần bằng chứng bổ sung nào. Kẻ tấn công biết mật khẩu có thể “đổi trước chủ tài khoản” rồi chiếm quyền.

### 8.1. Phân nhánh theo lý do đổi

| Lý do | Trước khi cho chọn mật khẩu mới | Sau khi đổi |
| --- | --- | --- |
| Credential tạm thời có kênh cấp đáng tin | Verify credential tạm và các điều kiện onboarding/MFA yêu cầu | Vô hiệu credential cũ, hoàn tất enrollment cần thiết |
| Max age theo chính sách ngoại lệ | Xác minh mật khẩu đang dùng; reauthentication/MFA theo mức rủi ro | Cập nhật hash/salt, ghi nhận thời điểm |
| Người dùng tự chọn đổi trong phiên | Reauthentication/step-up cho thao tác nhạy cảm | Thu hồi phiên rủi ro, thông báo |
| Mật khẩu có bằng chứng bị lộ | **Yêu cầu bằng chứng bổ sung hoặc recovery đáng tin**, không chỉ mật khẩu bị lộ | Đổi secret mới, thu hồi phiên, rà soát sự cố |
| Quên mật khẩu | Reset token có entropy cao, đúng tài khoản/mục đích, TTL và một lần | Hash mới, kiểm soát MFA/session |
| Mất MFA đồng thời | Quy trình MFA recovery riêng, có bằng chứng độc lập tương xứng | Không bỏ qua MFA chỉ vì password change thành công |

### 8.2. Một luồng minh họa

```mermaid
flowchart TD
    A["POST /login: user + candidate"] --> B["Rate limit và slot password KDF"]
    B --> C["Verify candidate bằng hash/salt/cost lịch sử"]
    C --> D{"Password khớp?"}
    D -->|Không| E["Lỗi chung, không cấp session"]
    D -->|Có| F["Đọc trạng thái credential và rủi ro"]
    F --> G{"Compromise được xác nhận?"}
    G -->|Có| H["Kênh khôi phục/step-up độc lập theo rủi ro"]
    G -->|Không| I{"Temporary/mandatory expiry?"}
    I -->|Có| J["Restricted change flow"]
    I -->|Không| K["Tiếp tục MFA/session policy; rehash nếu cần"]
    H --> L["Chọn password mới sau xác minh đủ điều kiện"]
    J --> L
    L --> M["Kiểm tra policy/blocklist cho password MỚI"]
    M --> N["Hash mới với salt ngẫu nhiên, cost hiện tại"]
    N --> O["Atomic update + credential_version"]
    O --> P["Revoke session/grants theo chính sách và thông báo"]
    P --> Q["Hoàn tất MFA và phát hành session thích hợp"]
```

**Restricted change flow** phải chỉ cho phép các endpoint cần cho đổi/khôi phục, không dùng như full session. Nó phải ràng buộc tài khoản, phiên giao dịch, mục đích, hạn sử dụng và chống CSRF khi dùng cookie. Không biến `must_change_password` thành “đã xác minh MFA”.

### 8.3. Password change phải dùng hash mới, salt mới

Khi có **mật khẩu mới**, tạo Argon2id hash mới (hoặc KDF phù hợp hệ thống) với salt độc lập. Không sửa cost hoặc salt trong hash cũ bằng tay, không lưu reversible encryption, không gửi lại mật khẩu cũ.

## 9. Ghi hash, đổi mật khẩu và thu hồi phiên an toàn

Một phiên bị đánh cắp có thể tiếp tục hoạt động **sau khi password đã đổi** nếu session/refresh token không bị xử lý. Do đó, expiration không nên kết thúc ở thao tác `UPDATE password_hash`.

### 9.1. Ví dụ tạo hash mới bằng Argon2id

```python
from argon2 import PasswordHasher

hasher = PasswordHasher(
    time_cost=3,
    memory_cost=65536,  # KiB: ví dụ; benchmark với tải sản xuất
    parallelism=1,
    salt_len=16,
    hash_len=32,
)


def make_new_password_hash(new_password: str) -> str:
    # Password policy/blocklist và validation đã chạy trước khi gọi.
    # Thư viện tạo salt CSPRNG mới ở mỗi lần hash().
    return hasher.hash(new_password)
```

Mã này chỉ biểu diễn **bước hashing**, không chứng minh người gọi được quyền đổi mật khẩu. Sau khi password hash mới được tạo, phải ghi nó **cùng** trạng thái vòng đời trong transaction thích hợp.

### 9.2. Cập nhật có điều kiện, chống ghi đè đồng thời

Giả sử request A đang rehash mật khẩu cũ sau login và request B vừa hoàn tất reset mật khẩu. Nếu A ghi đè hash của B sau đó, hệ thống có thể vô tình **đưa mật khẩu cũ quay lại**.

Ví dụ logic SQL:

```sql
-- Pseudocode; cú pháp phụ thuộc hệ quản trị CSDL.
BEGIN;

UPDATE accounts
SET password_hash = :new_hash,
    password_changed_at = :now,
    must_change_password = FALSE,
    change_reason = NULL,
    credential_version = credential_version + 1
WHERE account_id = :account_id
  AND credential_version = :expected_credential_version
  AND password_hash = :expected_old_hash
RETURNING credential_version;

-- Nếu không có hàng được cập nhật: ROLLBACK, xử lý xung đột.
-- Chỉ xóa trạng thái forced-change sau khi điều kiện policy,
-- quyền đổi mật khẩu và phép cập nhật đều được xác nhận hợp lệ.
-- Theo chính sách: ghi sự kiện thu hồi phiên/recovery grant
-- trong cùng transaction hoặc outbox đáng tin.

COMMIT;
```

Không áp nguyên đoạn SQL này cho mọi lần **rehash**: rehash vì nâng cost có thể **không thay đổi** thời điểm người dùng chọn mật khẩu, và không được tùy tiện xóa `must_change_password` hay `change_reason`. Nên tách hai thao tác:

- **Thay mật khẩu thật:** cập nhật `password_changed_at`, tăng `credential_version`, thay trạng thái và xử lý phiên theo chính sách.
- **Rehash cùng mật khẩu:** thay `password_hash`/metadata KDF và lưu `hash_updated_at` nếu cần; giữ nguyên `password_changed_at`, không tự xóa cờ compromise/expiry. Cập nhật có điều kiện theo hash/version để tránh race.

Đây là khác biệt quan trọng: “hash được tạo lại hôm nay” **không phải** “người dùng đã chọn mật khẩu mới hôm nay”.

### 9.3. Thu hồi phiên và thông báo

Sau thay mật khẩu do compromise, cân nhắc:

1. Vô hiệu hoặc thu hồi các phiên/refresh token bị nghi ngờ, xử lý `session_version` hoặc cơ chế revoke tương đương.
2. Tăng yêu cầu reauthentication/step-up đối với thay đổi email, MFA và recovery.
3. Thông báo qua kênh đã đăng ký và có cơ sở tin cậy, tránh gửi secret vào email.
4. Giám sát những lần đăng nhập mới, thao tác nhạy cảm và khả năng kẻ tấn công đã thêm authenticator/phương thức recovery.
5. Đặt quy trình khôi phục cho người dùng thật; không tự động xóa MFA chỉ để thuận tiện.

Với đổi mật khẩu do lịch ngoại lệ mà **không có dấu hiệu xâm nhập**, mức độ xử lý phiên có thể khác. Chính sách cần định nghĩa rõ ràng, không thu hồi tất cả phiên một cách khó dự đoán mà thiếu lý do, nhưng cũng không giữ mọi token sống vô hạn sau đổi mật khẩu.

## 10. Liên hệ trực tiếp với Argon2id, bcrypt, scrypt, PBKDF2

Một lỗi quản trị phổ biến là dùng “expiration 90 ngày” để che giấu password hashing yếu. Hai vấn đề phải tách riêng.

| Thuật toán/cơ chế | Vai trò | Liên quan expiration |
| --- | --- | --- |
| **Argon2id** | Password hashing memory-hard; tham số `m,t,p` và salt riêng | Nâng cost khi cần qua verify/rehash, không tự bắt đổi password theo tuổi hash |
| **scrypt** | Password KDF memory-hard với `N,r,p`, salt | Giữ metadata lịch sử khi verify và nâng cấp cấu hình an toàn |
| **bcrypt** | Password hashing có cost, salt đi cùng hash; nhiều triển khai giới hạn 72 byte input | Migrating bcrypt cũ cần xử lý tương thích, không buộc đổi định kỳ như “phương án sửa hash” |
| **PBKDF2-HMAC-SHA256** | Password KDF với iterations và salt riêng | Tăng iterations hợp lý hoặc chuyển thuật toán theo kế hoạch, không sửa metadata không rehash |
| **Salt** | Phân tách bản ghi, ngăn áp dụng bảng hash tính sẵn chung | Sinh mới khi tạo password hash mới; không phải ngày hết hạn |
| **Pepper** | Secret tùy chọn ngoài database, thêm lớp bảo vệ khi giữ được bí mật | Có kế hoạch rotation/phiên bản riêng, không đồng nhất với password expiration |
| **Rate limiting + MFA** | Giảm thử trực tuyến/chiếm tài khoản | Dùng ngay cả khi mật khẩu chưa “hết hạn” |

### 10.1. Có thể nâng hash mà không đổi mật khẩu

Đăng nhập bằng mật khẩu ứng viên:

```text
stored_hash = bcrypt/Argon2id/PBKDF2/scrypt hash cũ

verify(candidate, stored_hash)  -> nếu đúng
new_hash = Argon2id.hash(candidate)  # salt và cost mới
conditional_update(old_hash, new_hash)
```

Không thể lấy một password hash đã lưu rồi “giải mã” mật khẩu gốc để tạo hash mới; cũng không thể tự sửa `iterations` hay `m/t/p` trong metadata và gọi đó là nâng cấp. Nếu không còn thuật toán legacy đủ tin cậy để verify, có thể cần **reset mật khẩu có xác minh** để bỏ định dạng cũ.

### 10.2. Password hashing không phải encryption

Nếu hệ thống có chức năng “gửi lại mật khẩu hiện tại khi hết hạn”, đó là dấu hiệu thiết kế không phù hợp: password hash **không thể giải mã** để trả mật khẩu cũ. Hãy cấp một **đường đặt lại an toàn**, dùng reset token entropy cao, đúng account/purpose, hạn ngắn, dùng một lần và tránh rò trong URL/log.

## 11. Trải nghiệm người dùng và thông báo expiration

Một chính sách gây khó chịu thường khuyến khích người dùng chọn mật khẩu yếu hoặc tìm cách né bảo mật. Vì thế UX là một phần của thiết kế an toàn.

### 11.1. Khi nào nên hiển thị thông báo?

- **Không có expiration định kỳ:** đừng hiện banner “mật khẩu đã cũ” chỉ vì đã qua một số ngày. Thay vào đó, cho người dùng thay mật khẩu chủ động và quản lý MFA/passkey.
- **Có nghĩa vụ max age:** nhắc sớm trong kênh đã xác thực, nêu thời điểm/điều kiện và hướng đổi an toàn; không dùng email có nút nhập mật khẩu trực tiếp ở website lạ.
- **Sự cố compromise:** thông báo đúng mức tin cậy của sự cố, yêu cầu đổi ngay theo luồng an toàn; có thể dùng kênh độc lập nếu email cũng bị nghi chiếm.
- **Credential tạm thời:** giải thích đây là bước kích hoạt, không phải đăng nhập bình thường; chỉ cấp quyền hạn chế trước khi đổi.

### 11.2. Tránh lộ tài khoản tồn tại

API `/password-expiration/status` hoặc `/password-reset/request` không nên tiết lộ **ngày hết hạn, trạng thái compromise hoặc account tồn tại** cho người chưa xác thực. Phản hồi bên ngoài nên chung; dữ liệu nhạy cảm chỉ hiển thị trong session được xác minh và đúng quyền.

Khác biệt thời gian giữa “tài khoản tồn tại và hash đã hết hạn” với “không có tài khoản” cũng cần xem xét cùng các biện pháp rate limiting, dummy verify hợp lý và giới hạn tải KDF.

### 11.3. Cho phép mật khẩu dài và password manager

Khi thực sự cần đổi mật khẩu, đừng ép người dùng thay sang chuỗi ngắn/dễ nhớ hoặc đặt quy tắc phức tạp tùy tiện gây cản trở password manager. Ưu tiên mật khẩu/passphrase đủ dài, ngăn các giá trị yếu/đã lộ, cho phép dán và autofill. Xử lý Unicode và dấu cách nhất quán; không tự ý `trim()`, xóa dấu hoặc chuyển chữ thường mật khẩu.

Đối với mật khẩu mới, kiểm tra giới hạn byte của thuật toán cụ thể (đặc biệt bcrypt legacy) và tránh cắt ngầm. Những kiểm tra áp cho **mật khẩu mới** không nên vô tình làm người dùng không thể verify mật khẩu cũ để bắt đầu quá trình chuyển đổi hợp lệ.

## 12. Giám sát: chính sách expiration có thật sự giảm rủi ro?

Đánh giá bằng số “mật khẩu đã được đổi” là thiếu. Cần đo **an toàn thực tế và hậu quả đối với người dùng**.

| Chỉ số | Câu hỏi cần trả lời |
| --- | --- |
| Số forced change do compromise đã xác nhận | Có sự cố nào đang được xử lý, quy mô ảnh hưởng bao nhiêu? |
| Tỷ lệ hoàn tất đổi mật khẩu | Người dùng có thể khôi phục quyền truy cập an toàn không? |
| Tỷ lệ phải gọi support/account recovery | Chính sách có gây lockout hoặc lạm dụng hỗ trợ? |
| Tỷ lệ mật khẩu mới bị blocklist từ chối | Người dùng có đang chọn biến thể yếu hoặc mật khẩu phổ biến? |
| Số lần rehash do cấu hình KDF cũ | Các hash legacy có đang được nâng cấp mà không cần ép đổi vô ích? |
| Số phiên bị thu hồi, cảnh báo login bất thường | Quy trình xử lý compromise có ngăn sử dụng phiên bị chiếm? |
| CPU/RAM và p95/p99 của hash/verify | Đợt forced change có gây quá tải KDF không? |
| Tỷ lệ MFA/step-up thất bại khi đổi | Có tạo đường bỏ qua MFA hoặc khóa nhầm người dùng? |
| Phản hồi người dùng, tỷ lệ password reuse | Chính sách có khuyến khích hành vi làm giảm an toàn? |

### 12.1. Audit log nên có gì?

Có thể ghi `account_id` nội bộ, `event_id`, timestamp UTC, loại hành động, lý do change được phân loại, quyết định policy, actor/service, credential version trước/sau, trạng thái phiên/grant bị thu hồi và kết quả.

**Không ghi mật khẩu cũ/mới, salt riêng lẻ nếu không cần, password hash đầy đủ, pepper, reset token, MFA OTP hoặc session cookie**. Dữ liệu sự cố và dấu hiệu compromise có thể nhạy cảm; phân quyền, thời hạn lưu, mã hóa và cơ chế xóa phải được định nghĩa.

## 13. Bộ kiểm thử expiration và xử lý đồng thời

| ID | Trường hợp | Kết quả kỳ vọng |
| --- | --- | --- |
| EX-01 | Mật khẩu mạnh 400 ngày tuổi, không có compromise, không có max age | Không tự buộc đổi theo ngày |
| EX-02 | Có max age được phê duyệt 90 ngày, mật khẩu 91 ngày | Chuyển restricted change flow |
| EX-03 | Credential tạm thời được phát hành | Phải hoàn tất đổi theo điều kiện onboarding trước full session |
| EX-04 | Mật khẩu mới 1 ngày nhưng đã xác nhận bị lộ | Yêu cầu xử lý compromise, không đợi 90 ngày |
| EX-05 | Chỉ có vài lần đăng nhập sai, chưa có bằng chứng lộ | Rate limit/đánh giá rủi ro; không buộc đổi vô căn cứ |
| EX-06 | Đăng nhập đúng, hash bcrypt cost cũ | Verify rồi rehash (nếu policy yêu cầu), không thay `password_changed_at` |
| EX-07 | Đổi mật khẩu do compromise | Hash mới/salt mới, tăng credential version, xử lý phiên |
| EX-08 | Có phiên đã bị chiếm khi password thay | Revoke session/refresh token theo rủi ro |
| EX-09 | Hai request đổi mật khẩu đồng thời | Cập nhật có điều kiện, không ghi đè secret mới |
| EX-10 | Rehash cũ chạy đồng thời với reset mật khẩu | Không phục hồi hash/password cũ sau reset |
| EX-11 | Reset mật khẩu thành công nhưng MFA vẫn bật | MFA không tự bị gỡ |
| EX-12 | Người dùng quên mật khẩu khi đã hết hạn | Có reset/recovery hợp lệ, không gửi lại mật khẩu cũ |
| EX-13 | Client tự gửi `must_change_password=false` | Server bỏ qua trường không đáng tin |
| EX-14 | Tài khoản chưa tồn tại được hỏi ngày hết hạn | Không rò tồn tại qua body/status hoặc timing rõ rệt |
| EX-15 | Đồng hồ ghi ngày đổi mật khẩu nằm trong tương lai | Không tự cấp full session theo dữ liệu lỗi; ghi điều tra |
| EX-16 | Password lịch sử chứa Unicode/dấu cách | Verify bằng quy tắc lịch sử, không normalize khác gây lockout |
| EX-17 | Bot gây nhiều lần verify trong chiến dịch forced change | Rate limit/quota CPU-RAM có hiệu lực |
| EX-18 | IdP/SSO quản lý mật khẩu | Ứng dụng tôn trọng ranh giới trách nhiệm IdP, không tạo bypass cục bộ |
| EX-19 | Thông báo đổi mật khẩu gửi đến email nghi bị chiếm | Không xem email đơn độc là bằng chứng phục hồi đầy đủ |
| EX-20 | Policy max age được tháo bỏ có kiểm soát | Người dùng không bị ép đổi vô lý; trạng thái compromise vẫn được giữ |
| EX-21 | Sau forced change, người dùng thử mật khẩu cũ | Verify thất bại với password hash mới |
| EX-22 | Token reset đã hết hạn/đã dùng | Không được đổi mật khẩu dù đúng user ID |

### Test cho logic policy

```python
def test_expiration_policy():
    now = datetime.now(timezone.utc)

    base = dict(
        password_changed_at=now - timedelta(days=365),
        is_temporary=False,
        must_change_password=False,
        confirmed_compromise=False,
        suspicious_activity=False,
    )
    assert credential_expiration_decision(
        PasswordCredentialState(**base), now
    ) == CredentialDecision.CONTINUE_AUTHENTICATION

    assert credential_expiration_decision(
        PasswordCredentialState(**base, maximum_age_days=90), now
    ) == CredentialDecision.REQUIRE_RESTRICTED_CHANGE

    compromised = dict(base)
    compromised["confirmed_compromise"] = True
    assert credential_expiration_decision(
        PasswordCredentialState(**compromised), now
    ) == CredentialDecision.REQUIRE_SECURE_RECOVERY

    future_dated = dict(base)
    future_dated["password_changed_at"] = now + timedelta(days=1)
    future_dated["maximum_age_days"] = 90
    assert credential_expiration_decision(
        PasswordCredentialState(**future_dated), now
    ) == CredentialDecision.REVIEW_RISK
```

Đây là kiểm thử một **policy function** và không phải bằng chứng hệ thống đổi mật khẩu an toàn. Integration test còn phải bao gồm verify KDF lịch sử, quyền đổi, MFA, reset token, race, session revocation, sự cố IdP/KMS, account enumeration và rollback transaction.

## 14. Case study: từ “đổi 90 ngày” sang chính sách dựa trên rủi ro

Một nền tảng học tập đang thực hiện:

```text
Nếu password_changed_at quá 90 ngày:
    từ chối toàn bộ đăng nhập, yêu cầu người dùng gọi support.
Nếu người dùng gọi support:
    hỏi tên, email, ngày sinh rồi cấp mật khẩu tạm qua email.
Nếu hash bcrypt/PBKDF2 cũ:
    chỉ đổi metadata thành tham số mới, không tính lại.
Sau thay mật khẩu:
    mọi session cũ vẫn còn sống.
```

Các lỗi chính:

1. **90 ngày cho mọi tài khoản** không được chứng minh là đem lại lợi ích trong mô hình đe dọa; có thể khuyến khích chọn biến thể dễ đoán.
2. **Support dùng thông tin cá nhân dễ biết** làm bằng chứng duy nhất để cấp quyền đổi mật khẩu — dễ bị social engineering.
3. **Sửa metadata hash không rehash** làm verifier sai hoặc làm mất đồng nhất tính bảo mật; nâng cost cần có mật khẩu đã được verify hoặc reset.
4. **Giữ session cũ** có thể để kẻ chiếm session tiếp tục truy cập.
5. Từ chối toàn bộ quyền mà **không có luồng đổi/recovery đã xác minh** có thể khóa người dùng thật.

### Phương án cải tiến

- Ngừng ép đổi theo lịch **trừ khi có nghĩa vụ được xác định**, thay bằng mật khẩu mạnh, blocklist, MFA, rate limiting và phát hiện dấu hiệu compromise.
- Với mật khẩu tạm hoặc có bằng chứng bị lộ, yêu cầu đổi **đúng lúc**, dùng restricted flow và kiểm chứng người yêu cầu theo mức rủi ro.
- Cho phép người dùng chủ động đổi/khôi phục qua kênh an toàn; không giải mã hash, không dùng thông tin dễ tra cứu làm chứng cứ duy nhất.
- Nâng cấp bcrypt/PBKDF2/scrypt/Argon2id cost bằng **rehash sau verify**, không thay ngày mật khẩu chỉ vì hash mới.
- Sau đổi do compromise, xử lý session/refresh token, MFA, recovery và audit; bảo vệ các thao tác nhạy cảm bằng step-up.

### Bài tập thảo luận

1. Vì sao tăng tần suất bắt đổi mật khẩu không nhất thiết tăng an toàn?
2. Khi nào một mật khẩu 1 ngày tuổi vẫn cần bị buộc đổi?
3. Vì sao hash có cost thấp không đồng nghĩa mật khẩu phải đổi ngay theo lịch?
4. Nếu password hash mới được tạo hôm nay do nâng cost, trường `password_changed_at` có nên cập nhật không?
5. Khi một tài khoản bị nghi chiếm, tại sao chỉ nhập lại password cũ có thể chưa đủ để đổi?
6. Cần làm gì với session bị đánh cắp và recovery grant sau forced change?
7. Đâu là khác biệt giữa password expiration, reset token TTL, session timeout và pepper rotation?
8. Nếu phải áp max age theo hợp đồng, cần thiết kế đường phục hồi nào để tránh lockout DoS?

## 15. Checklist triển khai và kết luận

- [ ] Không ép đổi mật khẩu định kỳ tùy ý khi không có căn cứ/chính sách bắt buộc.
- [ ] Có cơ chế **buộc đổi khi có bằng chứng compromise** và phân loại rõ tín hiệu nghi ngờ.
- [ ] Mật khẩu tạm được xử lý bằng luồng hạn chế, không trao ngay toàn quyền.
- [ ] Không lẫn password age, hash cost age, session timeout, reset token TTL và pepper rotation.
- [ ] Password policy cho mật khẩu mới ưu tiên độ dài, blocklist, password manager, Unicode nhất quán.
- [ ] Password hashing dùng Argon2id/scrypt/bcrypt/PBKDF2, salt riêng và work factor được benchmark.
- [ ] Rehash sau verify thành công có thể diễn ra **không đổi mật khẩu**, không reset ngày chọn secret hoặc xóa compromise flag.
- [ ] Forced change do compromise có yêu cầu xác minh quyền độc lập phù hợp, không chỉ dựa vào mật khẩu có thể đã lộ.
- [ ] Restricted change/recovery không phải full session và không tạo bypass MFA.
- [ ] Password change cập nhật hash + trạng thái + credential version trong transaction có bảo vệ race.
- [ ] Xử lý session/refresh token/recovery grants và thông báo theo mức rủi ro.
- [ ] API không lộ account tồn tại, tình trạng expiration hoặc compromise cho người chưa xác thực.
- [ ] Có rate limiting, quota password KDF, chống abuse và quan sát lỗi vận hành.
- [ ] Đo false positive, khôi phục tài khoản, hành vi chọn mật khẩu và tác động của chính sách.
- [ ] Kiểm thử tình huống compromise, reset, step-up, concurrent rehash, lỗi đồng hồ và SSO.

**Điểm cần nhớ:** **expiration không phải cứ 90 ngày là đổi mật khẩu**. Với mật khẩu người dùng, ưu tiên **không cưỡng chế đổi định kỳ tùy ý**; yêu cầu thay ngay khi có bằng chứng xâm phạm, xử lý credential tạm hoặc nghĩa vụ cụ thể có kiểm soát. Đổi thật phải tạo password hash mới với salt/cost phù hợp, bảo vệ quyền đổi, phiên và MFA. Nâng cấp tham số Argon2id/bcrypt/scrypt/PBKDF2 là một thao tác **rehash khác với đổi mật khẩu**, không nên buộc người dùng đổi password chỉ vì hash đã cũ.

### Tài liệu tham khảo

- NIST, [SP 800-63B — Authentication and Authenticator Management](https://pages.nist.gov/800-63-4/sp800-63b.html) — chính sách memorized secrets, thay đổi khi bị compromise, xác thực và quản lý phiên (đối chiếu phiên bản áp dụng).
- OWASP, [Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html) — quản lý xác thực, reauthentication và hạn chế lạm dụng.
- OWASP, [Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html) — Argon2id, bcrypt, scrypt, PBKDF2, salt, work factor, pepper và nâng cấp hash.
- OWASP, [Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html) — reset token, chống liệt kê tài khoản và khôi phục an toàn.
- OWASP, [Multifactor Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html) — thay đổi yếu tố xác thực, phục hồi và step-up.
- OWASP, [Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html) — session lifecycle, thu hồi và xác thực lại.
- MITRE, [CWE-307 — Improper Restriction of Excessive Authentication Attempts](https://cwe.mitre.org/data/definitions/307.html) — rủi ro đăng nhập thử nhiều lần.
