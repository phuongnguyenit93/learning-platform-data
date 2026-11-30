# Step-up authentication: tăng mức xác thực khi thao tác có rủi ro

## 1. Bối cảnh: đã đăng nhập không có nghĩa mọi hành động đều được phép ngay

Một học viên đăng nhập vào nền tảng học tập bằng mật khẩu từ sáng. Đến chiều, người đó muốn xem bài học; đây có thể là hành động rủi ro thấp. Nhưng nếu cùng phiên ấy yêu cầu **đổi email khôi phục, tắt MFA, thay mật khẩu hoặc xuất dữ liệu nhạy cảm**, việc chỉ kiểm tra cookie phiên có thể chưa đủ.

Một ví dụ khác: người dùng đã hoàn tất MFA khi đăng nhập, nhưng 12 giờ sau phiên vẫn còn hiệu lực. Nếu kẻ tấn công chiếm được cookie, họ có thể lợi dụng phiên lâu đời để thực hiện thay đổi đặc quyền. Cơ chế **step-up authentication** yêu cầu xác thực lại **với độ mới hoặc mức bảo đảm cao hơn** ở thời điểm thực hiện hành động đáng quan tâm.

Step-up authentication (*xác thực tăng cường theo ngữ cảnh*) là việc yêu cầu **bằng chứng xác thực bổ sung hoặc mới hơn** khi rủi ro, loại thao tác hoặc chính sách cần mức tin cậy cao hơn mức hiện tại của phiên. Nó không có nghĩa “bắt nhập OTP cho mọi lần bấm nút”, và cũng không đồng nghĩa với việc chạy lại password hashing.

Bài **“Step-up authentication”** thuộc chương **MFA và password** của mô-đun **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING**. Trong toàn mô-đun, mật khẩu cần được lưu và xác minh bằng Argon2id, scrypt, bcrypt hoặc PBKDF2 với salt và work factor phù hợp nhằm chống dò đoán ngoại tuyến. Step-up bổ sung một lớp bảo vệ ở **luồng đăng nhập, phiên và thao tác nhạy cảm** khi mật khẩu đúng hoặc session hợp lệ vẫn chưa đủ chắc chắn.

Sau bài này, người học cần:

1. Phân biệt **đăng nhập ban đầu, MFA, reauthentication và step-up**.
2. Xác định khi nào cần tăng mức xác thực theo **hành động, độ mới, rủi ro và chính sách**.
3. Ưu tiên phương thức **chống phishing** như WebAuthn/passkey khi phù hợp, không đánh đồng mọi OTP với mức bảo đảm như nhau.
4. Thiết kế **step-up challenge** và **quyền thực hiện hành động có phạm vi/thời hạn rõ ràng**, chống dùng lại, đổi tham số hoặc dùng nhầm tài khoản.
5. Tích hợp rate limiting, bảo vệ session, khôi phục tài khoản và kiểm thử mà không tạo đường vòng bỏ MFA.

**Thông điệp chính:** cấp quyền cho một thao tác nhạy cảm phải phụ thuộc cả **đúng chủ thể, đúng quyền hạn, bằng chứng xác thực phù hợp, đủ mới và đúng hành động** — không chỉ vào một cờ `logged_in = true`.

## 2. Khác nhau giữa password verification, MFA, reauthentication và step-up

| Khái niệm | Trả lời câu hỏi gì? | Ví dụ |
| --- | --- | --- |
| **Password verification** | Mật khẩu ứng viên có đúng với hash đã lưu? | Thư viện Argon2id `verify(stored_hash, candidate)` |
| **MFA** | Có đủ bằng chứng từ các yếu tố khác nhau theo chính sách? | Mật khẩu + authenticator OTP hoặc khóa bảo mật |
| **Reauthentication** | Chủ thể của phiên còn có thể xác thực lại ngay bây giờ không? | Yêu cầu dùng lại passkey khi đổi mật khẩu |
| **Step-up authentication** | Mức và độ mới xác thực hiện tại có đủ cho hành động/rủi ro này không; nếu chưa, cần gì thêm? | Tài khoản đang xem nội dung bình thường nhưng phải xác thực tăng cường trước khi tắt MFA |
| **Authorization** | Tài khoản này có quyền thực hiện hành động trên tài nguyên đó không? | Người dùng A không được xuất dữ liệu của người dùng B dù A vừa step-up |

Step-up thường **bao gồm một lần reauthentication hoặc MFA challenge**, nhưng chính sách có thể yêu cầu một yếu tố có khả năng chống phishing, một authenticator độc lập, hoặc sự kết hợp phù hợp với loại tài khoản. Không thể kết luận “đã step-up” chỉ vì backend gọi lại hàm so hash.

### Ví dụ phân tách ba quyết định

```text
1. Authentication:
   User A đã đăng nhập, session vẫn hợp lệ?

2. Authorization:
   User A có quyền đổi email khôi phục của account A?

3. Step-up policy:
   Lần xác thực đủ mạnh gần nhất còn mới?
   Yếu tố đã dùng có đáp ứng chính sách của hành động này?
   Nếu chưa: thực hiện challenge và kiểm tra lại trước khi commit.
```

Không dùng step-up để vá lỗi authorization. Một phiên vừa xác thực bằng passkey **vẫn không có quyền** sửa tài khoản khác, nâng vai trò quản trị hoặc bỏ qua quy tắc phê duyệt.

## 3. Khi nào nên yêu cầu step-up?

Quyết định không nhất thiết dựa trên một điểm rủi ro duy nhất. Một số hành động có tính nhạy cảm **theo bản chất**; số khác chỉ cần step-up khi bối cảnh thay đổi đáng kể.

| Hành động/bối cảnh | Nguy cơ | Chính sách có thể cân nhắc |
| --- | --- | --- |
| Xem nội dung học tập thông thường | Thấp | Phiên hợp lệ và authorization tương ứng |
| Xem thông tin cá nhân nhạy cảm hoặc xuất dữ liệu | Trung bình–cao | Yêu cầu MFA/reauthentication đủ mới tùy dữ liệu |
| Đổi mật khẩu | Cao | Xác thực lại đủ mạnh, xử lý phiên và thông báo |
| Thêm/xóa authenticator MFA hoặc passkey | Cao | Step-up mạnh; không cho chính phương thức vừa thêm tự chứng minh thao tác ban đầu |
| Tắt MFA hoặc thay recovery codes | Rất cao | Phương thức mạnh, mới, có thể cần kiểm tra bổ sung và thời gian chờ |
| Đổi email/số điện thoại khôi phục | Cao | Step-up và thông báo qua kênh tin cậy cũ khi phù hợp |
| Thêm người quản trị hoặc cấp quyền rộng | Cao | Step-up + authorization/approval riêng, ghi audit |
| Đăng nhập từ thiết bị mới, tín hiệu session theft | Phụ thuộc tín hiệu | Step-up có thể phù hợp; trường hợp rủi ro rất cao nên từ chối/điều tra |
| Phiên đã hoạt động nhiều giờ | Độ mới giảm | Thử lại bằng authenticator phù hợp trước thao tác nhạy cảm |

**Không nên lấy số phút trong ví dụ làm chuẩn bắt buộc.** Cửa sổ độ mới có thể khác nhau giữa xem hồ sơ, đổi mật khẩu và thao tác quản trị. Xác định theo threat model, yêu cầu nghiệp vụ, mức bảo đảm và khuyến nghị/chuẩn được áp dụng.

### 3.1. Các tín hiệu rủi ro thường hữu ích

- Thiết bị mới, phiên không có lịch sử tin cậy hoặc sự kiện bất thường ngay trước đó.
- Thay đổi IP/ASN/vùng địa lý không giải thích được bằng bối cảnh thông thường.
- Dấu hiệu credential stuffing, nhiều lần sai mật khẩu hoặc MFA, cookie/session bị nghi đánh cắp.
- Người dùng yêu cầu thay yếu tố khôi phục ngay sau đăng nhập từ thiết bị lạ.
- Mức độ nhạy cảm của tài nguyên, vai trò tài khoản và quyền của thao tác.
- Tuổi của lần xác thực mạnh nhất, không chỉ thời gian tạo cookie.

IP và GeoIP **không chứng minh được danh tính**: VPN, NAT, mạng công ty và nhà mạng di động có thể làm bối cảnh thay đổi hợp lệ. Step-up chỉ từ một tín hiệu yếu có thể tạo nhiều cảnh báo nhầm; với sự cố nghiêm trọng, step-up đơn lẻ cũng có thể **chưa đủ**.

## 4. Chọn phương thức step-up phù hợp với mức bảo đảm cần đạt

MFA không phải một nhãn bảo mật đồng nhất. Một challenge có thể bị phishing, chuyển tiếp hoặc chiếm kênh; phương thức mạnh hơn có thể ràng buộc việc xác thực với domain/challenge của dịch vụ.

| Phương thức | Ưu điểm | Điểm cần lưu ý cho step-up |
| --- | --- | --- |
| **WebAuthn/FIDO2/passkey** | Xác thực mật mã khóa công khai, ràng buộc với RP/origin; hỗ trợ chống phishing | Thư viện phải xác thực challenge, origin, RP ID, user presence/verification; mức bảo đảm còn tùy đặc tính authenticator và chính sách |
| **Khóa bảo mật phần cứng** | Có thể nâng mức bảo đảm, giảm phụ thuộc mật khẩu | Cần đăng ký sẵn và có phương án dự phòng; không mặc nhiên tương đương mọi AAL |
| **TOTP từ ứng dụng** | Phổ biến, không cần SMS | Mã có thể bị phishing/realtime relay; giới hạn thử, kiểm soát replay và secret |
| **Push notification** | Thuận tiện nếu có xác minh số/transaction | Nguy cơ *MFA fatigue*, phê duyệt nhầm; không dựa vào push “Approve” mơ hồ |
| **SMS/voice OTP** | Dễ triển khai trong một số sản phẩm | Phụ thuộc số điện thoại và mạng, có rủi ro SIM swap; không phải lựa chọn chống phishing mạnh |
| **Nhập lại mật khẩu** | Có thể tăng độ mới của yếu tố “biết” | Không tự tạo thêm một yếu tố độc lập, đặc biệt khi mật khẩu đã bị lộ |
| **Mã khôi phục dự phòng** | Giúp khi mất authenticator | Thường dành cho **recovery**, không mặc định là step-up bình thường |

### 4.1. Phishing-resistant không đồng nghĩa “có OTP”

Với TOTP, người dùng có thể bị lừa nhập mã trên trang giả và kẻ tấn công chuyển mã ngay sang trang thật. Với WebAuthn, thông điệp xác thực ràng buộc với relying party và challenge của trình duyệt; điều này giảm một lớp tấn công phishing phổ biến.

Tuy nhiên, **không phải mọi “passkey” đều tự động thỏa mọi yêu cầu MFA/AAL**. Phải xét liệu user verification có được yêu cầu/thực sự đạt, loại authenticator, chính sách tổ chức, khả năng đồng bộ và yêu cầu phần cứng. Khi dùng thuật ngữ mức bảo đảm **AAL** của NIST, cần đối chiếu đúng yêu cầu phiên bản chuẩn áp dụng, không gắn nhãn AAL2/AAL3 chỉ dựa trên tên thư viện.

### 4.2. Tránh biến challenge thành bước biểu diễn

Không được coi những trạng thái sau là bằng chứng step-up hợp lệ:

```text
client gửi {"mfa_completed": true}
client gửi {"auth_time": "2026-11-29T10:00:00Z"}
client gửi {"risk": "low"}
client gửi một OTP đúng định dạng nhưng chưa được kiểm tra bởi server
server thấy người dùng đã click "Confirm"
```

Chỉ backend/IdP tin cậy, sau khi **xác minh mật mã và chính sách**, mới được cập nhật trạng thái xác thực. Thời gian và phương thức xác thực phải có nguồn gốc rõ ràng, không dựa vào dữ liệu JSON do client tự khai.

## 5. Độ mới của xác thực (freshness) và trạng thái phiên

Một session có thể còn hiệu lực sau khi người dùng trải qua MFA vài giờ trước. Vì vậy cần tách:

1. **Session lifetime:** cookie/token còn sống tới khi nào?
2. **Authentication time:** lần xác thực gần nhất diễn ra khi nào?
3. **Authentication methods:** dùng mật khẩu, TOTP, passkey hay yếu tố nào?
4. **Assurance đạt được:** có đáp ứng chính sách của hành động này không?
5. **Step-up grant:** đã được cho phép làm đúng thao tác nào, trong bao lâu?

Một mô hình trạng thái nội bộ:

```text
session_id            = ngẫu nhiên, bí mật, quản lý ở server
subject_id            = account được xác minh
tenant_id             = tổ chức/vùng truy cập
auth_time             = thời gian backend xác thực
method_evidence       = đã kiểm chứng những loại authenticator nào
strong_auth_time      = lúc đạt mức đủ mạnh gần nhất
session_version       = phiên bản dùng cho thu hồi
risk_state            = tín hiệu/phiên bị nghi ngờ
```

**Không nên chỉ dùng `last_seen_at`** làm tuổi xác thực: mỗi request bình thường có thể cập nhật thời gian hoạt động và giữ phiên “trẻ” mãi dù người dùng không xác thực lại.

### 5.1. Fresh authentication không phải fresh session cookie

Tạo cookie mới sau mỗi request hoặc sau refresh token **không chứng minh** người dùng đã nhập lại mật khẩu hay dùng authenticator mới. Nguồn thời gian cần được lấy từ một **sự kiện xác thực đã được xác nhận**, không phải từ hành động gia hạn phiên.

Khi kết thúc step-up, có thể rotate session identifier hoặc sử dụng một elevation grant riêng. Dù chọn cách nào, phải chống session fixation, buộc grant với session và account hiện hành, có TTL ngắn và tránh nâng quyền vô thời hạn.

## 6. Kiến trúc: xác định hành động rồi step-up trước khi commit

Một lỗi thường gặp: frontend hỏi MFA, sau đó backend lưu cờ `mfa_ok = true` chung cho mọi hành động trong 30 phút. Nếu kẻ tấn công đổi request từ “xem dữ liệu” thành “xóa MFA”, cờ chung có thể cấp quá nhiều quyền.

Một thiết kế chặt hơn ràng buộc việc tăng cường với:

- **Chủ thể:** `subject_id`, tenant và session đang được kiểm tra.
- **Hành động:** ví dụ `change_recovery_email` hay `disable_mfa`.
- **Tài nguyên:** ID tài khoản/tài liệu/quyền được thao tác.
- **Dữ liệu đích:** ví dụ địa chỉ email mới hoặc cấu hình MFA cần thay.
- **Độ mới và phương thức:** xác thực nào đã được kiểm chứng, còn trong hạn không.
- **Số lần sử dụng:** quyền được tiêu thụ một lần hoặc theo policy chặt.

### 6.1. Sơ đồ luồng

```mermaid
flowchart TD
    A["Client yêu cầu thao tác nhạy cảm"] --> B["Backend kiểm tra session + authorization"]
    B --> C["Đánh giá rủi ro, loại action, độ mới và phương thức"]
    C --> D{"Bằng chứng đủ mạnh, còn mới?"}
    D -->|Không| E["Tạo step-up challenge giới hạn cho action/payload"]
    E --> F["User thực hiện WebAuthn/MFA phù hợp"]
    F --> G["Backend xác minh challenge, origin, proof, anti-replay"]
    G --> H{"Xác minh đạt policy?"}
    H -->|Không| I["Từ chối/giới hạn thử, không cấp quyền"]
    H -->|Có| J["Phát hành grant scope hẹp, TTL ngắn"]
    D -->|Có| K["Tiếp tục đánh giá quyền thực thi"]
    J --> K
    K --> L["Kiểm tra lại session, quyền, dữ liệu đích, trạng thái"]
    L --> M["Commit action + tiêu thụ grant nguyên tử"]
    M --> N["Audit, thông báo, thu hồi phiên khi cần"]
```

Sơ đồ tách **challenge** khỏi **thực hiện hành động**. Thành công ở bước challenge chỉ làm thay đổi **trạng thái xác thực**, không tự động bỏ qua authorization, kiểm soát dữ liệu đầu vào hoặc xác nhận giao dịch.

### 6.2. Bảo vệ khỏi TOCTOU và đổi tham số

*Time-of-check to time-of-use* (**TOCTOU**) xảy ra khi dữ liệu đã kiểm tra ở bước đầu khác dữ liệu dùng khi commit. Ví dụ:

```text
Step-up cho việc đổi email thành: hocvien@example.org
Kẻ tấn công sửa POST cuối thành: attacker@example.org
```

Nếu grant chỉ gắn `action="change_email"`, backend có thể chấp nhận dữ liệu đích không được người dùng chứng kiến. Với hành động nhạy cảm, ràng buộc grant vào **các tham số quan trọng đã chuẩn hóa**, phiên bản bản ghi và đối tượng được thay đổi. Trước commit, xác minh lại cùng dữ liệu và quyền hiện tại.

Với giao dịch tài chính hoặc các nghiệp vụ đòi hỏi chứng nhận nội dung cụ thể, việc **transaction authorization** có thể yêu cầu hiển thị/đồng ý chi tiết giao dịch, không được đồng nhất đơn thuần với “MFA vừa hoàn tất”.

## 7. Ví dụ Python: quyết định có cần step-up hay không

Đoạn mã này minh họa **bộ policy ở phía server**, không phải thư viện xác thực hoàn chỉnh. Thời điểm MFA và WebAuthn phải do backend ghi nhận **sau khi xác minh thực sự**, không lấy từ yêu cầu client.

```python
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from enum import Enum


class Decision(str, Enum):
    ALLOW_TO_AUTHORIZATION_CHECK = "allow_to_authorization_check"
    REQUIRE_MFA = "require_mfa"
    REQUIRE_PHISHING_RESISTANT = "require_phishing_resistant"
    DENY_AND_REVIEW = "deny_and_review"


@dataclass(frozen=True)
class TrustedSessionEvidence:
    account_id: str
    session_active: bool
    mfa_verified_at: datetime | None
    phishing_resistant_verified_at: datetime | None
    risk_compromised: bool


SENSITIVE_ACTIONS = frozenset({
    "change_password",
    "change_recovery_email",
    "disable_mfa",
    "enroll_new_authenticator",
    "grant_admin_role",
})

MEDIUM_ACTIONS = frozenset({
    "export_personal_data",
    "view_billing_details",
})

ORDINARY_ACTIONS = frozenset({"view_learning_content"})


def recent(timestamp: datetime | None, now: datetime, minutes: int) -> bool:
    if timestamp is None or timestamp.utcoffset() is None:
        return False
    age = now - timestamp
    return timedelta(0) <= age <= timedelta(minutes=minutes)


def step_up_policy(
    action: str,
    evidence: TrustedSessionEvidence,
    now: datetime,
) -> Decision:
    # now được lấy từ clock backend, không lấy từ body request.
    if not evidence.session_active or evidence.risk_compromised:
        return Decision.DENY_AND_REVIEW

    if action in SENSITIVE_ACTIONS:
        if recent(evidence.phishing_resistant_verified_at, now, 5):
            return Decision.ALLOW_TO_AUTHORIZATION_CHECK
        return Decision.REQUIRE_PHISHING_RESISTANT

    if action in MEDIUM_ACTIONS:
        if recent(evidence.mfa_verified_at, now, 10):
            return Decision.ALLOW_TO_AUTHORIZATION_CHECK
        return Decision.REQUIRE_MFA

    if action in ORDINARY_ACTIONS:
        return Decision.ALLOW_TO_AUTHORIZATION_CHECK

    # Fail closed cho action chưa được policy định nghĩa.
    return Decision.DENY_AND_REVIEW
```

Ví dụ sử dụng:

```python
now = datetime.now(timezone.utc)

session = TrustedSessionEvidence(
    account_id="account-123",
    session_active=True,
    mfa_verified_at=now - timedelta(minutes=30),
    phishing_resistant_verified_at=None,
    risk_compromised=False,
)

assert step_up_policy(
    "view_learning_content", session, now
) == Decision.ALLOW_TO_AUTHORIZATION_CHECK

assert step_up_policy(
    "change_recovery_email", session, now
) == Decision.REQUIRE_PHISHING_RESISTANT

assert step_up_policy(
    "export_personal_data", session, now
) == Decision.REQUIRE_MFA
```

**Các giới hạn quan trọng của ví dụ:**

1. Ngưỡng **5 phút** và **10 phút** chỉ để minh họa, không phải chính sách chuẩn áp dụng cho mọi sản phẩm.
2. `ALLOW_TO_AUTHORIZATION_CHECK` không có nghĩa được thực hiện thao tác: backend **vẫn phải** kiểm tra quyền sở hữu đối tượng, role/tenant, session và dữ liệu đích ở thời điểm commit.
3. Mã không xác minh mật khẩu, TOTP hoặc WebAuthn; chỉ tin các **bằng chứng đã được backend xác minh** và đóng gói trong `TrustedSessionEvidence`.
4. Cờ `risk_compromised` là tín hiệu đã được đánh giá đáng tin; trong hệ thống thật có thể cần nhiều cấp rủi ro và hành động khác nhau.
5. Các hành động chưa được phân loại trả `DENY_AND_REVIEW` để tránh việc thêm endpoint mới mà quên policy.
6. Với tài khoản yêu cầu mức bảo đảm đặc biệt, cần thêm thông tin về **kiểu authenticator, user verification và chính sách áp dụng**. Dấu thời gian đơn lẻ không tự chứng minh một phương thức đạt AAL mong muốn.

## 8. Thực thi bằng step-up grant ngắn hạn và phạm vi hẹp

Để tránh cờ `recent_mfa = true` dùng vô hạn, backend có thể phát hành một **step-up grant** sau khi xác thực tăng cường thành công.

Một grant phía server có thể lưu:

| Trường | Mục đích |
| --- | --- |
| `grant_id` hoặc digest của token ngẫu nhiên | Tham chiếu quyền nâng mức; không lưu token bearer rõ nếu không cần |
| `subject_id`, `tenant_id`, `session_id` | Ràng buộc đúng người dùng và phiên |
| `action` | Chỉ định chính xác thao tác đã được chấp thuận |
| `resource_id` | Đối tượng được phép thao tác |
| `payload_digest` | Dấu vết của tham số quan trọng đã chuẩn hóa |
| `verified_method`, `verified_at` | Bằng chứng xác thực mạnh đã kiểm chứng và độ mới |
| `expires_at` | Quyền hết hạn nhanh theo policy |
| `used_at`, `revoked_at` | Chống replay, hỗ trợ thu hồi |
| `session_version`, `resource_version` | Phát hiện phiên bị thu hồi hoặc dữ liệu thay đổi sau khi step-up |

Grant phải được sinh/quản lý **ở backend tin cậy**. Nếu truyền dạng bearer token, dùng CSPRNG đủ mạnh và giữ bí mật như session credential; có thể chỉ lưu digest SHA-256/HMAC của token entropy cao theo threat model. Không đưa grant vào URL query nếu có nguy cơ log hoặc Referer. Không chấp nhận `scope`, `verified_method` hoặc `expires_at` do client tự khai.

### 8.1. Claim một lần trong giao dịch

```sql
-- Pseudocode SQL minh họa (cú pháp tùy DB).
BEGIN;

UPDATE step_up_grants
SET used_at = :now
WHERE grant_id = :grant_id
  AND subject_id = :subject_id
  AND tenant_id = :tenant_id
  AND session_id = :session_id
  AND action = :expected_action
  AND resource_id = :expected_resource
  AND payload_digest = :expected_payload_digest
  AND expires_at > :now
  AND used_at IS NULL
  AND revoked_at IS NULL
RETURNING grant_id;

-- Nếu không có hàng: ROLLBACK và từ chối.
-- Nếu có: kiểm tra lại current authorization, session_version,
-- resource_version và mọi điều kiện nghiệp vụ trong transaction.
-- Sau đó thực hiện đúng thao tác đã được bảo vệ rồi COMMIT.

COMMIT;
```

Nếu chỉ `SELECT grant WHERE used_at IS NULL` rồi cập nhật ở bước riêng, hai request song song có thể cùng dùng một grant. Conditional update hoặc primitive transaction tương đương phải bảo đảm **tối đa một thao tác hợp lệ** cho grant dùng một lần.

Không nhất thiết mọi hành động đều dùng grant một lần. Ví dụ một phiên hỗ trợ xem nhóm dữ liệu trong thời gian ngắn có thể được policy cho phép nhiều lần, nhưng phải định nghĩa **phạm vi, độ mới, đối tượng và quyền** rõ ràng. Một khi đổi mật khẩu/MFA hoặc có dấu hiệu chiếm phiên, cần vô hiệu các elevation grant liên quan.

### 8.2. Chống CSRF, XSS và session fixation

Step-up không thay thế bảo vệ web:

- Nếu dùng cookie để mang session/grant, các endpoint thay đổi trạng thái phải có **CSRF protection** phù hợp (SameSite, token CSRF và kiểm tra origin theo thiết kế).
- XSS có thể gọi API thay người dùng và lợi dụng session đã step-up. Cần kiểm soát script, chống XSS, CSP phù hợp và tránh để grant lâu trong JavaScript storage.
- Xoay ID phiên hoặc cấp elevation grant ràng buộc chặt để tránh **session fixation** và nâng quyền nhầm giữa các tab/người dùng.
- Không tự động dùng thành công step-up trên tài khoản A để cho phép thao tác với tài khoản B, kể cả khi trình duyệt đổi tài khoản ngay sau đó.

## 9. Step-up qua IdP/SSO và API: không tin dữ liệu tự công bố

Trong hệ thống có **OpenID Connect (OIDC)**, ứng dụng có thể dựa vào IdP để thực hiện xác thực tăng cường. Các khái niệm thường gặp:

| Khái niệm | Ý nghĩa | Lưu ý |
| --- | --- | --- |
| `auth_time` | Thời điểm xác thực được IdP khẳng định | Khác với thời điểm token được cấp mới; phải verify token trước khi tin |
| `acr` | Ngữ cảnh/lớp xác thực được IdP công bố | Ý nghĩa phụ thuộc hợp đồng chính sách giữa RP và IdP; không tự suy AAL chỉ từ chuỗi |
| `amr` | Các phương thức xác thực được IdP công bố | Không đủ để kết luận mức bảo đảm nếu thiếu quy tắc IdP và thông tin kết hợp |
| `max_age` | Yêu cầu giới hạn độ cũ của xác thực khi khởi tạo luồng OIDC | RP cần xác minh kết quả thực tế (ví dụ `auth_time`) theo policy |
| `acr_values` | Gợi ý/yêu cầu ngữ cảnh xác thực mong muốn | Không tự chứng minh IdP đã đáp ứng; cần kiểm tra claims được bảo đảm |

Ví dụ khái niệm:

```text
Ứng dụng yêu cầu IdP xác thực mới/đạt ngữ cảnh phù hợp.
IdP thực hiện chính sách xác thực của họ.
Ứng dụng nhận response và:
  - validate issuer, audience, signature, nonce/state, expiry;
  - kiểm tra auth_time/acr/amr theo hợp đồng với IdP;
  - gắn kết kết quả với đúng phiên và yêu cầu step-up;
  - kiểm tra lại authorization trước khi commit thao tác.
```

Chỉ yêu cầu `prompt=login` hoặc nhận access token mới **không tự bảo đảm** người dùng đã hoàn tất MFA mạnh hơn. Đặc biệt, nếu ứng dụng có refresh token, việc làm mới token không chứng minh có một lần xác thực người dùng mới.

Với OAuth 2.0, **RFC 9470** mô tả cơ chế step-up authentication challenge để tài nguyên thông báo yêu cầu tăng mức xác thực phù hợp. Việc áp dụng phụ thuộc hỗ trợ của authorization server/client và chính sách hệ thống; không tự nghĩ ra chuỗi `acr` rồi coi là tiêu chuẩn phổ quát.

### 9.1. Microservice và kiểm tra tại điểm thực thi

Frontend hoặc API gateway có thể hiển thị challenge, nhưng **service sở hữu dữ liệu nhạy cảm** phải xác minh bằng chứng, grant và quyền trước khi commit. Không đặt toàn bộ kiểm tra ở UI, không cho phép gọi trực tiếp endpoint nội bộ để bỏ qua step-up. Nếu giao quyền xác nhận từ gateway sang backend, dùng cơ chế truyền thuộc tính đã được xác thực và kiểm soát ranh giới tin cậy.

## 10. Step-up gắn với password hashing như thế nào?

Password hashing và step-up xử lý **những rủi ro khác nhau**.

| Thành phần | Giúp giải quyết | Không giải quyết |
| --- | --- | --- |
| **Argon2id/scrypt** | Tăng chi phí CPU/RAM khi thử password hash ngoại tuyến | Không tự ngăn session cookie bị chiếm |
| **bcrypt/PBKDF2** | Password hashing với cost và salt phù hợp trong môi trường cần thiết | Không tự xác nhận hành động nhạy cảm mới được chủ tài khoản chấp thuận |
| **Salt riêng** | Giảm reuse bảng hash tính sẵn và lộ trùng mật khẩu | Không tự tăng độ mới của session |
| **Step-up** | Yêu cầu bằng chứng mới/mạnh hơn trước thao tác rủi ro | Không thể thay KDF khi database bị lộ |
| **Rate limit/MFA** | Giảm đoán mật khẩu trực tuyến và xác thực trái phép | Không tự sửa authorization sai tài nguyên |
| **Session management** | Bảo vệ cookie, vòng đời và thu hồi phiên | Không thay thế xác thực mạnh theo hành động |

### 10.1. Nếu step-up yêu cầu nhập lại mật khẩu

Ứng dụng phải lấy **mật khẩu ứng viên** rồi dùng API password hashing `verify()` với hash đã lưu, không giải mã hash hoặc tự băm SHA-256 một lần để so. Tham số salt/cost lịch sử nằm trong verifier hoặc metadata tương ứng. Nếu mật khẩu đã cũ và cần rehash, chỉ tạo hash mới với salt/cost hiện tại **sau khi verify thành công**, cập nhật có điều kiện.

Việc bắt người dùng nhập lại **cùng mật khẩu** thường tăng độ mới cho yếu tố biết, nhưng **không tạo yếu tố độc lập** nếu mật khẩu đã bị phishing hoặc lộ. Với thao tác tắt MFA/đổi thông tin khôi phục, chính sách có thể yêu cầu thêm một authenticator đáng tin cậy hoặc quy trình khôi phục có kiểm soát.

### 10.2. Chi phí KDF khi step-up

Nếu mọi thao tác nhạy cảm lại yêu cầu password verify, bot hoặc kẻ có phiên bị đánh cắp có thể gây tải Argon2id/scrypt. Cần:

- Giới hạn số phép KDF đồng thời và hạn mức theo account/session/nguồn.
- Giới hạn độ dài mật khẩu đầu vào, không cho client chọn cost.
- Theo dõi CPU/RAM, p95/p99 và yêu cầu verify lặp lại.
- Không giảm cost một cách âm thầm lúc quá tải; thay bằng điều tiết và backpressure.
- Phân biệt lỗi sai mật khẩu, hết hạn challenge và sự cố KMS/IdP; không tự động bypass nếu dịch vụ xác thực bổ sung lỗi.

## 11. Những lỗi thiết kế step-up thường gặp

| Lỗi | Vì sao rủi ro | Cách phòng tránh |
| --- | --- | --- |
| `if session.logged_in: allow_disable_mfa()` | Bỏ qua mức bảo đảm/độ mới của phiên | Policy step-up riêng trước hành động nhạy cảm |
| Tin `"mfa_ok": true` do client gửi | Client có thể tự giả lập | Chỉ dùng kết quả server/IdP đã xác minh |
| Xác thực một lần rồi đặt `is_elevated=true` vĩnh viễn | Quyền tăng mức không hết hạn | TTL ngắn, phạm vi hẹp, ràng buộc phiên |
| Challenge cho hành động A, dùng grant cho hành động B | Bị lợi dụng đổi đích/TOCTOU | Bind action/resource/payload; kiểm tra lại ở commit |
| Cho tài khoản A dùng grant ở tài khoản B | Cross-account escalation | Bind subject/tenant/session, kiểm tra quyền |
| MFA thành công nhưng skip authorization | Vẫn có thể sửa dữ liệu của người khác | Authorization độc lập ở service sở hữu dữ liệu |
| Dùng lại OTP/recovery grant nhiều lần | Replay và tăng quyền trái phép | Single-use/anti-replay, update atomic khi phù hợp |
| Push “Approve” không có thông tin | MFA fatigue, phê duyệt nhầm | Number matching, bối cảnh rõ và phương thức chống phishing khi cần |
| Step-up chỉ ở frontend | API trực tiếp bypass | Kiểm tra bắt buộc tại backend |
| Thất bại KMS/IdP thì bỏ MFA | Mở đường bypass lúc hạ tầng lỗi | Từ chối/khôi phục có kiểm soát, không tự hạ chính sách |
| Reset password đồng thời xóa MFA | Recovery trở thành đường vòng | Quy trình thay MFA độc lập, có kiểm tra phù hợp |
| Token mới nhưng `auth_time` vẫn cũ | Lẫn token freshness với authentication freshness | Kiểm tra đúng thời gian xác thực và claims |
| Quá nhiều challenge cho thao tác vô hại | Mệt mỏi, người dùng tìm cách né | Risk-based policy có đo false positive |

## 12. Trường hợp khôi phục khi mất yếu tố MFA

Người dùng muốn tắt TOTP vì đã mất điện thoại. Có thể còn mật khẩu nhưng không có yếu tố bổ sung. **Không được chỉ vì không thể hoàn thành step-up mà cung cấp nút “Bỏ qua MFA” vô điều kiện.**

Quy trình phù hợp cần có **đường khôi phục được thiết kế trước**:

1. Ưu tiên authenticator khác hoặc passkey/khóa dự phòng đã đăng ký.
2. Nếu có recovery code đủ entropy, kiểm tra mục đích, tài khoản và tiêu thụ **một lần** theo policy.
3. Nếu mất mọi bằng chứng, dùng thủ tục phục hồi có mức xác minh tương xứng, có thể cần kiểm tra thủ công và kênh tin cậy độc lập.
4. Cấp **recovery grant scope hẹp** để đăng ký authenticator mới, **không cấp session ứng dụng đầy đủ**.
5. Yêu cầu chứng minh kiểm soát authenticator mới, lưu audit, thông báo và xem xét thu hồi phiên rủi ro.

Mã OTP sáu chữ số không tương đương recovery code 128–256 bit được sinh bằng CSPRNG. Đừng lấy `SHA256(OTP_sau_chu_so)` rồi nghĩ nó đã có 256 bit entropy. Đồng thời, **mất mật khẩu** và **mất MFA** là hai vấn đề khác nhau; reset mật khẩu không mặc nhiên xác nhận quyền tắt MFA.

## 13. Kiểm thử chức năng, bảo mật và trải nghiệm

Một bài test “MFA nhập đúng thì hiện màn hình thành công” chưa đủ. Cần kiểm tra **điều kiện quyết định, ranh giới phiên, giao dịch, tình huống cạnh tranh và khả năng phục hồi**.

| ID | Tình huống | Kết quả kỳ vọng |
| --- | --- | --- |
| SU-01 | Phiên hợp lệ xem nội dung thông thường | Được qua tầng step-up nhưng vẫn kiểm tra authorization |
| SU-02 | Phiên chỉ xác thực mật khẩu yêu cầu tắt MFA | Phải xác thực tăng cường/khôi phục theo policy |
| SU-03 | Phiên có MFA nhưng bằng chứng quá cũ | Challenge lại trước hành động nhạy cảm |
| SU-04 | Authenticator chống phishing vừa được xác minh đúng | Có thể đạt điều kiện freshness tương ứng, vẫn kiểm tra authorization |
| SU-05 | Client tự gửi `mfa_completed=true` | Không được tin, không nâng trạng thái |
| SU-06 | Client sửa `auth_time`/`acr` trong body | Không tác dụng; chỉ tin bằng chứng server/IdP đã verify |
| SU-07 | Grant cấp để đổi email A, POST cuối đổi thành email B | Bị từ chối do payload mismatch |
| SU-08 | Grant tài khoản A được dùng trên tài khoản B | Không thể thực thi |
| SU-09 | Grant đã hết hạn/thu hồi | Không thực hiện hành động |
| SU-10 | Hai request cùng tiêu một grant một lần | Tối đa một thao tác commit thành công |
| SU-11 | Mật khẩu đúng nhưng quyền trên tài nguyên không có | Authorization từ chối sau step-up |
| SU-12 | MFA đúng nhưng session bị thu hồi giữa challenge và commit | Không thực hiện hành động |
| SU-13 | IdP trả token mới nhưng `auth_time` không thay đổi | Không suy ra xác thực mới nếu policy yêu cầu freshness |
| SU-14 | WebAuthn sai challenge, origin hoặc RP ID | Backend từ chối; không nâng mức |
| SU-15 | Người dùng mất TOTP nhưng còn passkey dự phòng | Khôi phục theo chính sách, không tự vô hiệu toàn bộ MFA |
| SU-16 | Người dùng mất toàn bộ authenticator | Quy trình recovery riêng, không có bypass tự động |
| SU-17 | Dùng cookie bị đánh cắp để đổi mật khẩu | Step-up mới hạn chế rủi ro, nhưng cần đánh giá XSS/session theft |
| SU-18 | KMS hoặc IdP không khả dụng | Không fail-open bước MFA; phản hồi an toàn và giám sát |
| SU-19 | Bot gửi nhiều challenge/OTP sai | Rate limit, quota và anti-replay có hiệu lực |
| SU-20 | Rehash sau xác minh mật khẩu đúng trong step-up | Salt/cost mới, update có điều kiện, không ghi đè password change đồng thời |
| SU-21 | Đổi tenant hoặc đăng nhập tài khoản khác giữa các bước | Grant cũ không còn hợp lệ cho ngữ cảnh mới |
| SU-22 | Người dùng bình thường bị hỏi MFA quá nhiều | Metrics phản ánh user friction, có đường UX phù hợp mà không hạ an toàn |

### Các test cho hàm policy minh họa

```python
def test_step_up_freshness_and_risk():
    now = datetime.now(timezone.utc)
    verified = TrustedSessionEvidence(
        account_id="u1",
        session_active=True,
        mfa_verified_at=now - timedelta(minutes=2),
        phishing_resistant_verified_at=now - timedelta(minutes=2),
        risk_compromised=False,
    )
    assert step_up_policy(
        "disable_mfa", verified, now
    ) == Decision.ALLOW_TO_AUTHORIZATION_CHECK

    compromised = TrustedSessionEvidence(
        account_id="u1",
        session_active=True,
        mfa_verified_at=now,
        phishing_resistant_verified_at=now,
        risk_compromised=True,
    )
    assert step_up_policy(
        "disable_mfa", compromised, now
    ) == Decision.DENY_AND_REVIEW

    assert step_up_policy(
        "unknown_sensitive_action", verified, now
    ) == Decision.DENY_AND_REVIEW
```

Đoạn test chứng minh vài nhánh policy hoạt động theo thiết kế, **không chứng minh WebAuthn/OTP được xác thực đúng**. Cần integration test với thư viện authenticator/IdP, DB, concurrency, logout, session revocation và các ranh giới quyền.

### Theo dõi chất lượng khi triển khai

- Tỷ lệ hành động nhạy cảm yêu cầu challenge và hoàn tất thành công.
- Số challenge bị từ chối/timeout, tỷ lệ retry, lỗi người dùng bỏ dở.
- Lượng request bị ngăn vì grant sai account/action/expiry/replay.
- Tỷ lệ nghi account takeover hoặc thay đổi MFA bất thường sau step-up.
- Ảnh hưởng tới người dùng không có thiết bị dự phòng, phương pháp hỗ trợ hợp lệ và dương tính giả.
- Tải CPU/RAM của password verification, độ trễ IdP/WebAuthn và số yêu cầu KDF đồng thời.

Audit log chỉ nên chứa ID sự kiện, account/action/method/decision và ngữ cảnh tối thiểu; **không chứa mật khẩu, TOTP seed, mã OTP, recovery code, pepper, reset token hoặc cookie**.

## 14. Case study: thay email khôi phục sau khi đăng nhập

Một nền tảng có ba trạng thái:

**Tài khoản A:** đăng nhập bằng password + TOTP cách đây 3 giờ, vẫn có session hợp lệ.

**Tài khoản B:** đăng nhập bằng passkey gần đây và backend đã xác minh challenge, RP ID, origin cùng yêu cầu user verification theo chính sách.

**Tài khoản C:** đang có session hợp lệ nhưng vừa xuất hiện tín hiệu cookie bị đánh cắp.

Cả ba gửi yêu cầu đổi email khôi phục.

### Đánh giá

**A:** session còn sống không làm xác thực TOTP từ ba giờ trước trở thành “vừa mới”. Với chính sách yêu cầu step-up mới, cần challenge phù hợp. Nếu chỉ nhập lại mật khẩu, hệ thống vẫn có thể thiếu yếu tố độc lập.

**B:** bằng chứng có thể đáp ứng điều kiện độ mới và phương thức nếu passkey thực sự đạt yêu cầu của dịch vụ. Tuy nhiên vẫn phải kiểm tra đúng tài khoản, quyền, email mới và ràng buộc grant trước commit.

**C:** dù có thể có MFA từng được xác minh, dấu hiệu session theft đáng tin có thể khiến hệ thống **từ chối hoặc chuyển quy trình bảo vệ/điều tra**, thay vì luôn cho step-up đơn giản rồi làm tiếp.

### Bài tập thảo luận

1. Vì sao `session_expires_at` chưa đủ để đánh giá tuổi xác thực?
2. “MFA vừa xong” khác “step-up có thể dùng cho mọi thao tác” ở đâu?
3. Grant cho `change_recovery_email` nên ràng buộc những trường nào?
4. Nếu hai POST đổi email cạnh tranh dùng chung grant, database nên đảm bảo điều gì?
5. Vì sao tài khoản B vẫn cần authorization dù vừa dùng passkey?
6. Khi IdP trả ID token mới sau refresh, tại sao phải kiểm tra `auth_time`?
7. Nếu người dùng mất hết yếu tố MFA, tại sao reset mật khẩu không tự cho phép xóa MFA?
8. Nếu Argon2id đã dùng salt/work factor mạnh, vì sao vẫn cần step-up trước đổi email?

## 15. Checklist triển khai và kết luận

- [ ] Phân loại hành động cần step-up theo mức nhạy cảm và bối cảnh rủi ro.
- [ ] Phân biệt authentication, authorization, MFA, reauthentication và step-up trong policy.
- [ ] Độ mới được tính từ sự kiện **xác thực đã kiểm chứng**, không phải lần refresh cookie/token.
- [ ] Phương thức step-up đáp ứng yêu cầu thực tế; ưu tiên chống phishing khi cần, không coi OTP/SMS như nhau.
- [ ] Thông tin `auth_time/acr/amr` từ IdP được **xác thực và ánh xạ theo chính sách**, không tin body client.
- [ ] Backend/service dữ liệu kiểm tra step-up và authorization tại **điểm thực thi**, không chỉ frontend.
- [ ] Grant scope hẹp, TTL ngắn, bind subject/tenant/session/action/resource/payload và có anti-replay.
- [ ] Kiểm tra lại quyền và tham số trước commit; claim grant dùng một lần bằng transaction/nguyên tử.
- [ ] Ngăn TOCTOU, CSRF, XSS, session fixation và cross-account/tenant escalation.
- [ ] Khi mật khẩu được yêu cầu lại, verify đúng Argon2id/scrypt/bcrypt/PBKDF2 với salt/cost đã lưu; không giải mã hash.
- [ ] Rehash chỉ sau verify thành công, dùng salt/cost hiện tại và cập nhật có điều kiện.
- [ ] Có rate limit, giới hạn CPU/RAM KDF và chính sách khi MFA/IdP/KMS không khả dụng.
- [ ] Recovery khi mất MFA là luồng riêng có kiểm soát, không tự bỏ qua yếu tố còn thiếu.
- [ ] Có audit/log tối thiểu, thông báo nhạy cảm, thu hồi grant/session và theo dõi false positive.
- [ ] Có test permission, freshness, replay, race condition, transaction binding và IdP integration.

**Điểm cần nhớ:** **step-up authentication** yêu cầu bằng chứng **phù hợp, đủ mới và gắn đúng hành động** trước thao tác có rủi ro. Nó không phải một cờ MFA chung hay phép thay thế authorization; cần thực thi ở backend, ràng buộc scope/phiên/tài nguyên, tiêu thụ quyền đúng cách và bảo vệ đường khôi phục. Step-up bổ sung cho **password hashing an toàn với salt, work factor**, MFA mạnh, rate limiting và quản lý session trong hệ thống đăng nhập hoàn chỉnh.

### Tài liệu tham khảo

- OWASP, [Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html) — reauthentication, adaptive/risk-based authentication và bảo vệ thao tác nhạy cảm.
- OWASP, [Multifactor Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html) — MFA, thay đổi authenticator, phục hồi và kiểm soát rủi ro.
- OWASP, [Transaction Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Transaction_Authorization_Cheat_Sheet.html) — ràng buộc thao tác và chống thay đổi dữ liệu sau khi phê duyệt.
- OWASP, [Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html) — phiên, cookie, gia hạn và bảo vệ nâng quyền.
- NIST, [SP 800-63B — Authentication and Authenticator Management](https://pages.nist.gov/800-63-4/sp800-63b.html) — xác thực lại, mức bảo đảm và quản lý authenticator.
- IETF, [RFC 9470 — OAuth 2.0 Step Up Authentication Challenge Protocol](https://www.rfc-editor.org/rfc/rfc9470.html) — yêu cầu tăng mức xác thực trong hệ sinh thái OAuth 2.0.
- OpenID Foundation, [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html) — `auth_time`, `acr`, `amr`, `max_age` và các tham số xác thực.
- W3C, [Web Authentication (WebAuthn)](https://www.w3.org/TR/webauthn-3/) — xác thực khóa công khai, challenge, origin và relying party.
- OWASP, [Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html) — Argon2id, scrypt, bcrypt, PBKDF2, salt, pepper và work factor.
