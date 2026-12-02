# Chính sách theo mức rủi ro: kết hợp mật khẩu, MFA và xác minh bổ sung

> **Chương:** MFA và password
>
> **Học phần:** SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING — nắm cách lưu và xác minh mật khẩu an toàn trước nguy cơ dò đoán ngoại tuyến; phân biệt password hashing với mã hóa thông thường; so sánh Argon2id, bcrypt, scrypt và PBKDF2; thực hành salt, điều chỉnh chi phí tính toán, nâng cấp hash và bảo vệ luồng đăng nhập.
>
> **Mục tiêu bài học:** Thiết kế chính sách xác thực **theo mức rủi ro** (*risk-based authentication/adaptive MFA*) dựa trên bối cảnh phiên, thiết bị, tín hiệu tấn công và mức nhạy cảm của hành động; phân biệt yêu cầu MFA thông thường, MFA kháng phishing, tái xác thực và chặn có kiểm soát; tránh tạo lỗ hổng tại các luồng đổi mật khẩu, reset và khôi phục tài khoản.

## 1. Vì sao chính sách MFA không nên chỉ có một luật cho tất cả?

Một luật đơn giản có thể là “đăng nhập bằng mật khẩu đúng thì luôn yêu cầu OTP”. Nó có lợi vì dễ hiểu và tạo lớp bảo vệ bổ sung, nhưng chưa giải quyết mọi tình huống.

Ví dụ:

- Người dùng đăng nhập trên thiết bị quen thuộc qua một phương thức xác thực mạnh đã đăng ký: yêu cầu OTP lặp lại quá thường xuyên có thể tăng ma sát mà không tăng đáng kể mức bảo đảm.
- Cùng người dùng đăng nhập từ môi trường lạ, giữa một đợt credential stuffing: chỉ dựa vào mật khẩu, kể cả mật khẩu đúng, có thể chưa đủ.
- Một session đã đăng nhập muốn **tắt MFA**, thêm thiết bị xác thực mới, thay email khôi phục hoặc đổi mật khẩu: mức rủi ro hành động cao hơn xem trang hồ sơ.
- Tài khoản quản trị hoặc chủ sở hữu tổ chức thực hiện lệnh có ảnh hưởng rộng: cần mức bảo đảm cao hơn tài khoản thông thường, ngay cả khi IP nhìn có vẻ quen.
- Một người dùng mất điện thoại và xin thay MFA qua hỗ trợ: đây là **luồng khôi phục**, không thể coi như một lần đăng nhập thiếu OTP rồi cấp quyền tắt MFA.

**Chính sách theo mức rủi ro** quyết định **biện pháp xác thực bổ sung phù hợp với từng ngữ cảnh**. Đầu vào có thể gồm mức nhạy cảm của tài khoản, hành động đang làm, sự bảo đảm của phiên hiện tại và các dấu hiệu bất thường; đầu ra là **cho phép, yêu cầu step-up, giữ để xác minh thêm hoặc từ chối**.

**Mục tiêu không phải tự động bỏ MFA khi “điểm rủi ro thấp”**, mà là bảo đảm một **mức xác thực tối thiểu cố định** cho từng loại tài khoản/hành động rồi bổ sung biện pháp khi phát hiện rủi ro cao hơn. Các yêu cầu bắt buộc theo hợp đồng, quy định hoặc chính sách doanh nghiệp không được hạ xuống chỉ vì risk score thấp.

## 2. Phân biệt password hashing, MFA, step-up và risk signal

Bốn thành phần này giải quyết những vấn đề khác nhau:

| Thành phần | Giúp chống điều gì? | Không giải quyết được điều gì? |
| --- | --- | --- |
| **Password hashing** | Tăng chi phí dò đoán **ngoại tuyến** khi hash/salt bị đánh cắp; verify mật khẩu mà không lưu bản rõ. | Không chặn việc dùng một mật khẩu đúng đã bị lộ qua API đăng nhập; không thay thế MFA. |
| **Rate limiting** | Giảm brute force/credential stuffing **trực tuyến**, bảo vệ CPU/RAM của password verifier. | Không chặn đối thủ đoán hash đã đánh cắp trên máy riêng. |
| **MFA** | Yêu cầu thêm bằng chứng ngoài việc biết mật khẩu; có thể giảm chiếm quyền khi mật khẩu lộ. | Không phải mọi MFA đều chống phishing, proxy ngược hoặc chiếm session. |
| **Risk-based policy** | Đánh giá bối cảnh để yêu cầu thêm kiểm soát hoặc chặn hành động nguy hiểm. | Không thay thế nền tảng password hashing mạnh hay chính sách bắt buộc. |
| **Step-up/re-authentication** | Yêu cầu xác thực lại ở mức phù hợp **trước một hành động nhạy cảm**. | Không tự đảm bảo quyền đối với tài nguyên hoặc tính nguyên tử của giao dịch. |

**Lưu mật khẩu vẫn phải an toàn dù ứng dụng có MFA.** Với bản ghi mới, dùng Argon2id khi phù hợp với môi trường triển khai; bcrypt, scrypt hoặc PBKDF2 có thể có vai trò theo ràng buộc. Mỗi lần tạo hash phải có **salt riêng**, thông số chi phí phù hợp; server xác minh qua API **verify** của thư viện. MFA không phải lý do giảm Argon2id cost, dùng SHA-1/SHA-256(password) hoặc bỏ qua bảo vệ password database.

Ngược lại, Argon2id tốt không làm mất nhu cầu MFA nếu đối thủ **đã biết mật khẩu thật** do phishing, reuse hoặc malware. Hai biện pháp bổ trợ nhau theo **mô hình đe dọa**, không thể thay thế lẫn nhau.

### MFA có phải lúc nào cũng cần mật khẩu?

Không. Một **passkey/WebAuthn** với đặc điểm phù hợp có thể hỗ trợ xác thực không mật khẩu, tùy cơ chế xác minh người dùng, chính sách tổ chức và assurance cần đạt. Không nên áp một quy tắc máy móc bắt người dùng nhập mật khẩu chỉ vì phương thức gọi là “MFA”.

Trong bài này, “primary authentication” nghĩa là người dùng đã hoàn thành **phương thức xác thực chính mà hệ thống chấp nhận** (mật khẩu hoặc một giải pháp passwordless phù hợp); **step-up** yêu cầu thêm mức bảo đảm trước hành động có rủi ro.

## 3. Xác định rủi ro từ nguồn dữ liệu nào?

Điểm rủi ro chỉ có ý nghĩa khi mỗi tín hiệu có **nguồn tin cậy, phạm vi áp dụng, thời gian hiệu lực và độ tin cậy** rõ ràng.

| Tín hiệu | Ví dụ sử dụng | Giới hạn/khả năng sai |
| --- | --- | --- |
| **Loại tài khoản** | Administrator, tài khoản thanh toán, chủ sở hữu tenant. | Vai trò là yêu cầu kiểm soát **tối thiểu**, không nên giảm theo IP quen. |
| **Hành động đang yêu cầu** | Đọc nội dung, đổi mật khẩu, tắt MFA, thêm authenticator, đổi kênh khôi phục. | Rủi ro khác nhau **ngay trong cùng một phiên**. |
| **Độ mới của xác thực** | Bao lâu kể từ lần user verification/MFA gần nhất? | Session còn sống không đồng nghĩa đã có recent step-up. |
| **Thiết bị hoặc khóa đã nhận biết** | Thiết bị từng dùng, passkey đã đăng ký. | Cookie/device ID có thể bị sao chép; fingerprint kém bền và có rủi ro riêng tư. |
| **IP/ASN và hành vi mạng** | Proxy ẩn danh, mạng có tốc độ thử cao, IP mới. | NAT/CGNAT/VPN có thể khiến nhiều người chung IP; IP không chứng minh danh tính. |
| **Vị trí tương đối/thời gian di chuyển** | Hai phiên có mẫu di chuyển đáng ngờ. | Geolocation theo IP có sai số; “impossible travel” dễ báo động giả vì VPN/di động. |
| **Velocity** | Nhiều tài khoản được thử từ một nguồn; một tài khoản bị thử từ nhiều nguồn. | Dễ bị ảnh hưởng bởi login từ mạng doanh nghiệp và botnet phân tán. |
| **Dấu hiệu credential compromise** | Hash/mật khẩu được xác nhận đã lộ, tín hiệu session bị chiếm. | Cần phân biệt tín hiệu đã xác minh và nghi ngờ; mức nghiêm trọng có thể buộc chặn. |
| **Thay đổi yếu tố gần đây** | Vừa đổi điện thoại, thêm passkey, thay email hoặc phương thức reset. | Thao tác hợp lệ cũng có thể xảy ra; cần xác minh bổ sung thay vì mặc định kết luận gian lận. |
| **Lịch sử xác thực thất bại** | OTP sai liên tiếp, push MFA bất thường, nhiều lần reset. | Đối thủ có thể cố tạo lỗi để khóa nhầm tài khoản nạn nhân. |

**Không dựa vào một IP “trông an toàn” để bỏ yếu tố bắt buộc.** IP nguồn phải được trích từ chuỗi **trusted proxy** đúng cấu hình, không nhận nguyên giá trị X-Forwarded-For do client tự khai. Thiết bị “đã nhớ” không phải một bằng chứng độc lập mạnh ngang với WebAuthn xác minh mật mã.

Các tín hiệu từ trình duyệt có thể bị thao túng. Tốt hơn nên sử dụng dữ liệu server-side như số lần thất bại, phiên được phát hành, ID authenticator đã đăng ký, thay đổi credential và các sự kiện đã được audit; dữ liệu từ bên ngoài cần kiểm tra độ tin cậy và hạn mức tuổi của dữ liệu.

### Rủi ro và quyền riêng tư

Địa chỉ IP, thiết bị, vị trí và hành vi có thể là dữ liệu cá nhân. Chính sách nên giới hạn **mục đích thu thập, thời hạn lưu, quyền xem và khả năng giải thích quyết định**. Không biến risk engine thành công cụ theo dõi liên tục vượt quá nhu cầu bảo vệ đăng nhập. Đặc biệt, không sử dụng quốc gia/vị trí hay đặc điểm nhân khẩu học làm quy tắc quyết định duy nhất và tuyệt đối nếu không có cơ sở bảo mật rõ ràng.

## 4. Thiết kế mức rủi ro và đầu ra chính sách

Một hệ thống có thể khởi đầu bằng bốn mức thay vì một mô hình điểm đen khó kiểm toán:

| Mức | Bối cảnh minh họa | Phản ứng có thể phù hợp |
| --- | --- | --- |
| **Thấp** | Phiên có xác thực phù hợp, không có tín hiệu tấn công, hành động đọc thông thường. | Cho phép theo quyền đã cấp và baseline authentication. |
| **Trung bình** | Thiết bị/mạng mới, vừa có một tín hiệu bất thường nhưng chưa xác nhận bị chiếm. | Yêu cầu step-up MFA phù hợp, theo dõi và hạn chế tốc độ. |
| **Cao** | Thao tác nhạy cảm (tắt MFA/thay recovery), tài khoản đặc quyền, nhiều tín hiệu bất thường đồng thời. | Bắt buộc recent re-auth và phương thức **kháng phishing** khi chính sách yêu cầu; có thể tạm giữ để xác minh độc lập. |
| **Nghiêm trọng** | Có bằng chứng session bị chiếm, automation abuse rõ, hoặc credential bị thao túng. | Chặn hành động nguy hiểm, revoke session, cảnh báo và mở luồng khôi phục được kiểm soát. |

Đây chỉ là **khung thiết kế**, không phải ngưỡng đánh giá được mọi tiêu chuẩn bắt buộc quy định. Doanh nghiệp phải định nghĩa “cao”, “nghiêm trọng” và bằng chứng xác nhận theo hệ thống/rủi ro thật.

**Phân biệt rủi ro bối cảnh với mức tối thiểu theo hành động:**

- Thao tác **xem hồ sơ** có thể cần session đúng quyền, không cần step-up mới ở mỗi lần đọc.
- **Đổi mật khẩu** phải có tái xác thực theo chính sách, thường cần chứng minh mật khẩu hiện tại hoặc một phương thức mạnh được phê duyệt; không được chỉ dựa vào session cũ.
- **Tắt MFA, đổi kênh khôi phục, thêm authenticator mới** thường có floor cao vì đối thủ có thể dùng chúng để duy trì chiếm quyền.
- **Thay đổi quyền quản trị, tài chính, xuất dữ liệu nhạy cảm** có thể cần xác minh kháng phishing ngay cả khi môi trường đăng nhập quen thuộc.
- Khi risk engine **không có dữ liệu hoặc bị lỗi**, không mặc định xếp rủi ro thấp để bỏ step-up. Cần chính sách fail-safe theo loại hành động và khả năng phục hồi.

### Tách “đánh giá rủi ro” và “ra quyết định”

Risk score có thể là số 0–100, nhưng chính sách cuối cùng nên có đầu ra **rõ ràng, kiểm toán được**:

~~~text
evaluate(context) -> {
    risk_tier,
    action_sensitivity,
    required_assurance,
    decision,          # allow | step_up | hold | deny
    reason_codes,
    policy_version
}
~~~

Điểm rủi ro **không được nhận từ request body của client**. Cấu hình yêu cầu assurance và hành động được lưu tại backend, quản lý version và quyền thay đổi; các thay đổi chính sách cần được kiểm thử trước khi phát hành.

## 5. Chọn MFA nào theo mức bảo vệ cần thiết?

Không phải hai yếu tố nào cũng cho khả năng chống tấn công như nhau.

| Phương thức | Ưu điểm | Hạn chế và rủi ro |
| --- | --- | --- |
| **Passkey/FIDO2/WebAuthn** | Ràng buộc với origin/RP ID, dùng mật mã khóa công khai; có khả năng **chống phishing** khi triển khai/verify đúng. | Cần kiểm tra user presence/user verification phù hợp, quản lý thiết bị và recovery; không tự suy mọi cấu hình đều đạt cùng assurance. |
| **Khóa bảo mật vật lý WebAuthn** | Có thể có tính tách biệt phần cứng tốt và chống phishing theo origin. | Cần kế hoạch backup/lost key, enrollment an toàn, phù hợp UX. |
| **TOTP trong authenticator app** | Không phụ thuộc SMS; triển khai phổ biến. | **Không phishing-resistant**: người dùng vẫn có thể bị lừa nhập mã tại trang giả/proxy; cần chống replay/time drift. |
| **Push MFA** | Trải nghiệm đơn giản khi có ứng dụng đã gắn với user. | Nguy cơ **MFA fatigue/push bombing**; dùng number matching, ngữ cảnh yêu cầu và giới hạn số lần gửi. Không mặc định phishing-resistant. |
| **SMS/voice OTP** | Tiếp cận được nhiều người. | Rủi ro SIM swap, chuyển số, chặn SMS, phishing; **PSTN-based out-of-band** là phương thức bị hạn chế trong một số hồ sơ bảo đảm. Không dùng làm fallback tự động cho hành động rủi ro cao khi chính sách yêu cầu yếu tố mạnh hơn. |
| **Recovery code** | Hỗ trợ khi mất yếu tố chính, giảm khả năng bị khóa tài khoản. | Mã phải ngẫu nhiên đủ mạnh, cấp/lưu an toàn, dùng một lần; không coi recovery code giống một session toàn quyền. |

**Phishing resistance** không đồng nghĩa với “có hai bước”. Mã TOTP vẫn có thể bị chuyển tiếp tới trang thật bởi kẻ tấn công ở giữa. Với WebAuthn, trình xác minh phải thực sự **kiểm tra challenge, origin, RP ID, chữ ký và các cờ xác minh** theo yêu cầu; chỉ hiện nút “Passkey” trên UI không tạo ra bảo đảm mật mã.

Đối với thao tác có mức rủi ro cao, nên ưu tiên phương thức **kháng phishing**, nhất là tài khoản đặc quyền. Nếu người dùng chưa đăng ký phương thức đủ mạnh, không âm thầm **hạ xuống SMS** chỉ vì phương thức đó tiện hơn; cần quy trình enrollment/recovery có assurance tương đương hoặc áp dụng hold/review theo chính sách.

### Đổi/trả lại yếu tố xác thực là thao tác nhạy cảm

Một tài khoản có password và WebAuthn nhưng cho phép **xóa passkey chỉ bằng OTP gửi qua email đang bị chiếm** thực tế có thể bị hạ cấp bảo vệ. Những bước **thêm, thay, xóa hoặc reset MFA** phải có chính sách risk-based riêng và bảo vệ tối thiểu tương đương với quyền mà thao tác đó tạo ra.

## 6. Luồng quyết định risk-based trong xác thực

Lưu đồ dưới minh họa cách phối hợp MFA với password verification mà không giao quyền chọn chính sách cho client:

~~~mermaid
flowchart TD
    A["Yêu cầu đăng nhập hoặc thao tác nhạy cảm"] --> B["Kiểm tra HTTPS, session, quyền, rate limit"]
    B --> C["Xác thực primary bằng password verify hoặc passkey"]
    C --> D{"Primary hợp lệ?"}
    D -- "Không" --> E["Lỗi chung, không cấp quyền; ghi tín hiệu thất bại"]
    D -- "Có" --> F["Tải role, action, tín hiệu từ server và policy version"]
    F --> G["Risk engine + assurance floor"]
    G --> H{"Quyết định"}
    H -- "Nghiêm trọng" --> I["Chặn, cảnh báo và khôi phục có kiểm soát"]
    H -- "Cần re-auth" --> J["Yêu cầu xác minh lại còn mới"]
    H -- "Cần MFA" --> K["Step-up qua yếu tố được cho phép"]
    H -- "Đủ assurance" --> L["Kiểm tra quyền cuối và cho phép"]
    J --> M{"Step-up đạt yêu cầu?"}
    K --> M
    M -- "Không" --> N["Từ chối/hold; không downgrade"]
    M -- "Có" --> O["Gắn assurance với phiên và hành động/TTL"]
    O --> L
~~~

**Điểm thiết kế quan trọng:**

1. Thông tin rủi ro được tính từ **server-side context**. Client không quyết định “thiết bị tin cậy” chỉ bằng một trường boolean do mình gửi.
2. Primary verification phải được thực hiện đúng; với password, dùng thư viện Argon2id/bcrypt/scrypt/PBKDF2 theo **hash và salt/cost đã lưu**. Không được bỏ bước này do risk score thấp.
3. **Assurance floor** của tài khoản/hành động phải được áp dụng trước khi quyết định giảm ma sát theo bối cảnh.
4. Chỉ ghi trạng thái **MFA verified/recent step-up** sau khi chứng minh yếu tố chính xác, chống replay và gắn với user/session/challenge đúng.
5. Sau step-up vẫn phải **kiểm tra authorization** cho hành động. Đủ yếu tố xác thực không có nghĩa được quyền sửa mọi tài khoản hoặc nguồn tài nguyên.
6. Đối với hành động nhạy cảm, có thể ràng buộc kết quả step-up với **hành động, tài khoản đích, nonce hoặc transaction ID** thay vì dùng một cờ global vô thời hạn.

Một tài khoản quản trị đăng nhập qua passkey đã đạt yêu cầu xác thực mạnh có thể **không cần nhập mật khẩu lại** nếu policy chấp nhận phương thức đã dùng, nhưng phải kiểm tra tính **mới và phạm vi** của xác minh. Với password + TOTP, việc vừa nhập OTP không biến TOTP thành yếu tố kháng phishing.

## 7. Code thực hành: một policy engine đơn giản, có thể kiểm thử

Ví dụ Python sau **không thực hiện login, đọc IP hay xác minh MFA**. Nó chỉ nhận dữ liệu đã được **backend xác minh** và quyết định cần hành động gì. Phân loại rủi ro chỉ mang tính minh họa để thấy rõ cách **đặt assurance floor**, không phải điểm số chuẩn bắt buộc của tổ chức.

~~~python
from dataclasses import dataclass
from enum import Enum


class Action(str, Enum):
    VIEW_PROFILE = "view_profile"
    LOGIN_COMPLETE = "login_complete"
    CHANGE_PASSWORD = "change_password"
    ENROLL_AUTHENTICATOR = "enroll_authenticator"
    DISABLE_MFA = "disable_mfa"
    CHANGE_RECOVERY_CHANNEL = "change_recovery_channel"


class RiskTier(str, Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


@dataclass(frozen=True)
class Context:
    # Tất cả giá trị bên dưới phải do backend xác định.
    action: Action
    primary_verified: bool
    baseline_mfa_required: bool
    fresh_reauth_verified: bool
    recent_mfa_verified: bool
    recent_phishing_resistant_verified: bool
    privileged_account: bool
    new_unrecognized_device: bool
    unusual_network: bool
    active_attack_detected: bool
    session_confirmed_compromised: bool


@dataclass(frozen=True)
class Decision:
    risk: RiskTier
    outcome: str
    reason: str


SENSITIVE_ACTIONS = {
    Action.CHANGE_PASSWORD,
    Action.ENROLL_AUTHENTICATOR,
    Action.DISABLE_MFA,
    Action.CHANGE_RECOVERY_CHANNEL,
}
HIGH_FLOOR_ACTIONS = {
    Action.DISABLE_MFA,
    Action.CHANGE_RECOVERY_CHANNEL,
}


def assess_risk(ctx: Context) -> RiskTier:
    if ctx.session_confirmed_compromised or ctx.active_attack_detected:
        return RiskTier.CRITICAL
    if ctx.privileged_account or ctx.action in HIGH_FLOOR_ACTIONS:
        return RiskTier.HIGH
    if ctx.new_unrecognized_device and ctx.unusual_network:
        return RiskTier.HIGH
    if ctx.new_unrecognized_device or ctx.unusual_network:
        return RiskTier.MEDIUM
    return RiskTier.LOW


def decide(ctx: Context) -> Decision:
    risk = assess_risk(ctx)

    # Không dùng điểm rủi ro để bỏ qua primary authentication.
    if risk == RiskTier.CRITICAL:
        return Decision(risk, "block_and_review", "confirmed_attack")

    if not ctx.primary_verified:
        return Decision(risk, "require_primary", "primary_missing")

    # Đổi password, thêm/xóa yếu tố, đổi recovery cần recent re-auth,
    # kể cả khi IP/thiết bị quen thuộc.
    if ctx.action in SENSITIVE_ACTIONS and not ctx.fresh_reauth_verified:
        return Decision(risk, "require_fresh_reauth", "sensitive_action")

    # Khi policy yêu cầu chống phishing, không fallback sang OTP yếu.
    if risk == RiskTier.HIGH:
        if not ctx.recent_phishing_resistant_verified:
            return Decision(
                risk, "require_phishing_resistant", "high_risk_assurance"
            )
        return Decision(risk, "allow", "strong_assurance_met")

    # MFA bắt buộc của tài khoản/hợp đồng không biến mất
    # chỉ vì risk engine đánh giá bối cảnh là low.
    if ctx.baseline_mfa_required and not (
        ctx.recent_mfa_verified
        or ctx.recent_phishing_resistant_verified
    ):
        return Decision(risk, "require_mfa", "baseline_assurance")

    if risk == RiskTier.MEDIUM and not (
        ctx.recent_mfa_verified
        or ctx.recent_phishing_resistant_verified
    ):
        return Decision(risk, "require_mfa", "medium_risk_assurance")

    return Decision(risk, "allow", "baseline_and_policy_met")
~~~

**Giải thích phạm vi:**

- **fresh_reauth_verified** có thể đến từ một bước xác thực lại theo cơ chế đủ assurance của tổ chức; nó **không đơn giản** là “đã đăng nhập hôm qua”.
- **baseline_mfa_required** thể hiện yêu cầu MFA tối thiểu đã xác định từ chính sách đáng tin cậy; dù rủi ro bối cảnh thấp, thiếu MFA thì không được cho phép.
- **recent_phishing_resistant_verified** chỉ được đặt khi backend đã thực sự verify WebAuthn/FIDO2 với chính sách phù hợp, không do client tự khai.
- **recent_mfa_verified** thể hiện một yếu tố/luồng MFA hợp lệ theo chính sách; nó không khẳng định MFA đó chống phishing.
- **risk cao** trong ví dụ áp dụng một yêu cầu kháng phishing; tổ chức chưa có khả năng này phải có đường enrollment/recovery kiểm soát, **không tự động dùng SMS làm fallback**.
- **Action.CHANGE_PASSWORD** chỉ minh họa quyết định về assurance. Bước thực thi vẫn phải có **quy trình xác minh mật khẩu hiện tại khi chính sách yêu cầu, đánh giá mật khẩu mới, tạo hash mới với salt mới và cập nhật DB atomically**.
- **Action.DISABLE_MFA** không được thực thi chỉ vì hàm trả allow: lớp quyền và nghiệp vụ phải xác nhận chính user, trạng thái yếu tố và các ràng buộc bổ sung.
- Nếu user **chưa có** authenticator kháng phishing và risk rất cao, kết quả yêu cầu phương thức mạnh phải dẫn tới hold/recovery hoặc enrollment theo chính sách, **không tạo vòng lặp bắt người dùng chứng minh một yếu tố chưa từng có**.

### Kiểm thử quyết định

~~~python
baseline = Context(
    action=Action.LOGIN_COMPLETE,
    primary_verified=True,
    baseline_mfa_required=False,
    fresh_reauth_verified=False,
    recent_mfa_verified=False,
    recent_phishing_resistant_verified=False,
    privileged_account=False,
    new_unrecognized_device=False,
    unusual_network=False,
    active_attack_detected=False,
    session_confirmed_compromised=False,
)

assert decide(baseline).outcome == "allow"

baseline_with_mfa = Context(
    **{
        **vars(baseline),
        "baseline_mfa_required": True,
    }
)
assert decide(baseline_with_mfa).outcome == "require_mfa"

new_network_device = Context(
    **{
        **vars(baseline),
        "new_unrecognized_device": True,
        "unusual_network": True,
    }
)
assert decide(new_network_device).outcome == "require_phishing_resistant"

disable_mfa = Context(
    **{
        **vars(baseline),
        "action": Action.DISABLE_MFA,
    }
)
assert decide(disable_mfa).outcome == "require_fresh_reauth"

attacked = Context(
    **{
        **vars(baseline),
        "session_confirmed_compromised": True,
    }
)
assert decide(attacked).outcome == "block_and_review"

approved_strong_stepup = Context(
    **{
        **vars(disable_mfa),
        "fresh_reauth_verified": True,
        "recent_phishing_resistant_verified": True,
    }
)
assert decide(approved_strong_stepup).outcome == "allow"
~~~

Ví dụ dùng **dataclass và Enum** để diễn đạt policy rõ ràng. Đây là **bài thực hành logic**; không chứng minh đã chạy kiểm thử trong bước viết nội dung. Hệ thống production còn cần: chống chỉnh sửa trạng thái từ client, versioning policy, timeout, xử lý phiên đồng thời, key enrollment, audit, rate limit, xác minh risk signal thực tế và kiểm thử luồng xác thực đầy đủ.

### Khi nào không nên tin cậy vào model chấm điểm?

Một model có thể trả “risk=low” dù telemetry thiếu vì sự cố. Vì vậy engine nên lưu cả **độ đầy đủ và tính tin cậy của tín hiệu**; nếu không đánh giá được tín hiệu quan trọng, dùng baseline nghiêm ngặt hoặc yêu cầu kiểm tra mạnh hơn đối với hành động nhạy cảm, chứ không coi **không có dữ liệu là không có rủi ro**.

## 8. Gắn step-up với phiên và hành động cần bảo vệ

Sau khi hoàn thành MFA, lưu một cờ toàn cục như “mfa=true” trong nhiều ngày có thể tạo đường đi tắt cho các thao tác nhạy cảm khác. Cần phân biệt **đã từng xác minh** với **mức bảo đảm hiện hành cho hành động này**.

Một bản ghi assurance có thể chứa:

~~~text
session_id
subject_user_id
authenticator_type
phishing_resistant_verified
authentication_time
step_up_time
assurance_scope         # ví dụ: change_recovery_channel
bound_action_nonce      # nếu có yêu cầu binding giao dịch
assurance_expires_at
authenticator_id_or_key_reference
policy_version
~~~

**Những thuộc tính này phải được cấp/kiểm tra ở server**, không dựa vào localStorage hoặc query string mà client tự sửa. Không đặt token phiên hay secret authenticator vào log.

Ví dụ chính sách: một bước WebAuthn hợp lệ có thể được chấp nhận cho **thao tác tắt MFA cụ thể trong vài phút**, nhưng không tự động cho phép thay cả email khôi phục ở phiên khác sau nhiều giờ. Con số thời hạn là quyết định của tổ chức, không có một thời gian duy nhất phù hợp mọi thao tác.

### Kiểm tra lại ngay trước commit

Một yêu cầu thay đổi kênh recovery có thể mất thời gian xử lý. Trong lúc đó tài khoản bị khóa, authenticator bị thu hồi hoặc một thao tác khác vừa đổi credential. Bước thực thi phải **kiểm tra lại authorization, trạng thái credential và revision** trong transaction hoặc cơ chế cập nhật có điều kiện thích hợp; không dựa mãi vào quyết định rủi ro cũ.

~~~mermaid
sequenceDiagram
    participant Client
    participant API
    participant Auth as Authenticator
    participant DB as Credential DB

    Client->>API: Yêu cầu thay kênh recovery
    API->>API: Check policy và risk (server-side)
    API-->>Client: Yêu cầu step-up WebAuthn
    Client->>Auth: Xác minh user và ký challenge
    Auth-->>API: Assertion cho challenge/origin/RP ID
    API->>API: Verify assertion, ràng buộc action và TTL
    API->>DB: BEGIN; kiểm tra revision/quyền còn hợp lệ
    DB-->>API: State phù hợp hoặc conflict
    API->>DB: UPDATE có điều kiện + audit/outbox; COMMIT
    API-->>Client: Kết quả hoặc yêu cầu xác minh lại
~~~

Sơ đồ chỉ thể hiện ý tưởng **điều phối**; thực tế WebAuthn phải tuân thủ giao thức challenge/session, RP ID, origin, credential public key, user verification và những điều kiện bảo mật khác của thư viện/giao thức.

## 9. Chính sách riêng cho đăng ký, đổi và reset mật khẩu

Một lỗi thường gặp là chỉ thiết kế risk-based policy cho **POST /login**, còn những luồng thay đổi credential lại yếu hơn.

| Luồng | Điểm rủi ro quan trọng | Chính sách nên có |
| --- | --- | --- |
| **Đăng ký** | Tự động hóa, lạm dụng email/OTP, tạo hàng loạt tài khoản. | Rate limit, xác minh kênh liên lạc phù hợp, password policy và hash an toàn. |
| **Đăng nhập** | IP/thiết bị lạ, credential stuffing, dấu hiệu session bị chiếm. | Primary verify đúng; MFA/step-up tăng dần theo rủi ro và baseline. |
| **Đổi mật khẩu trong phiên** | Cookie/session bị đánh cắp, credential cũ còn hợp lệ? | Fresh re-auth, bảo vệ CSRF, chính sách MFA; hash mật khẩu mới với salt mới, CAS/transaction. |
| **Quên mật khẩu/reset token** | Email hoặc SMS bị chiếm, yêu cầu dồn dập, token bị rò. | Token CSPRNG có hạn, một lần dùng, rate limit, trạng thái revision, revoke reset token sau thành công. |
| **Khôi phục mất MFA** | Bị lừa bởi hỗ trợ khách hàng, kênh khôi phục bị chiếm. | Identity proofing đáng tin, phê duyệt dựa trên rủi ro/maker-checker với tài khoản nhạy cảm. |
| **Thêm/xóa authenticator** | Kẻ chiếm session thêm MFA của mình hoặc vô hiệu MFA của nạn nhân. | Recent strong authentication, thông báo kênh cũ, giới hạn phiên và audit. |
| **Thay email/số điện thoại recovery** | Đối thủ chuyển hướng mọi reset token sau đó. | Xác minh trên kênh cũ/kênh mới theo chính sách, step-up mạnh, xem xét hold/cooldown. |
| **Thu hồi phiên** | Mất thiết bị, tài khoản bị chiếm, thay mật khẩu. | Revoke refresh token, kiểm tra session epoch/denylist khi cần; JWT tự chứa không tự mất hiệu lực. |

### Giảm rủi ro không phải bỏ bảo vệ mật khẩu

Giả sử policy đánh giá đăng nhập từ thiết bị quen thuộc là **low risk**. Phần backend vẫn phải:

- Đọc đúng scheme và hash đã lưu.
- Gọi thư viện verify Argon2id/bcrypt/scrypt/PBKDF2 với salt và cost tương ứng.
- Áp dụng rate limiting và ngân sách CPU/RAM.
- Kiểm tra account status, quyền và yêu cầu MFA tối thiểu của tài khoản.
- Chỉ tạo session sau khi các điều kiện thành công.

Không được “đăng nhập nhanh” bằng cách so SHA-256(password), bỏ password check khi IP quen hoặc giảm cost của hash đã lưu. Mức rủi ro chỉ điều chỉnh **yêu cầu xác thực bổ sung**, không thay đổi phép xác minh mật khẩu phải làm đúng.

## 10. Cơ chế chống bypass và downgrade MFA

Một kẻ tấn công không cần đánh bại WebAuthn nếu có đường **khôi phục, fallback hoặc enrollment** yếu hơn để thay nó.

Những điểm phải rà soát:

1. **Fallback yếu:** màn hình yêu cầu passkey nhưng nút “Dùng email/SMS để bỏ qua” vẫn cho toàn quyền mà không có bước recovery tương đương.
2. **Nhớ thiết bị vô hạn:** cookie “trusted device” bị đánh cắp hoặc không hết hạn có thể bỏ MFA mãi mãi.
3. **Enrollment không đủ xác minh:** kẻ đã có session có thể thêm authenticator của mình rồi dùng nó làm yếu tố mạnh.
4. **MFA fatigue:** người dùng bị gửi push dồn dập và bấm duyệt vì mệt; cần number matching, thông tin ngữ cảnh và giới hạn yêu cầu.
5. **Replay OTP:** chấp nhận lại cùng mã TOTP trong một time step sau khi đã dùng; cần kiểm soát chấp nhận lại theo authenticator và chính sách.
6. **Thay session:** step-up đã hoàn tất trên session A nhưng được áp dụng nhầm cho session B hoặc một hành động khác.
7. **Token reset dùng như session:** bearer reset token được cấp quyền đổi email, tắt MFA hoặc xem dữ liệu thay vì chỉ đặt mật khẩu.
8. **Risk score client-controlled:** client khai trusted=true, country=local hoặc MFA-verified=true để bỏ kiểm tra.
9. **Policy drift:** hai instance dùng hai policy version khác nhau và có thể tạo đường truy cập kém an toàn.
10. **Fail-open khi risk provider hỏng:** gọi risk service lỗi nhưng API cho phép hành động nhạy cảm không cần step-up.

**Quy tắc nền:** mọi đường thay đổi trạng thái credential phải có một **hợp đồng assurance** đã định nghĩa. Nếu mất phương thức kháng phishing, dùng luồng recovery được kiểm chứng; không tự cấp đường vòng mạnh tương đương chỉ dựa vào khả năng nhận email.

## 11. Triển khai và vận hành chính sách theo mức rủi ro

Một policy tốt trên giấy có thể gây khóa nhầm nhiều người dùng hoặc trở nên vô dụng nếu triển khai thiếu giám sát. Nên rollout từng bước:

1. **Inventory:** liệt kê phương thức đăng nhập hiện có, thiết bị, tài khoản đặc quyền và các thao tác nhạy cảm; kiểm tra khả năng hỗ trợ passkeys/WebAuthn và kênh recovery.
2. **Định nghĩa baseline:** xác định yêu cầu tối thiểu cho từng vai trò/hành động, không thay đổi theo risk score. Bảo đảm password hashing hiện tại dùng salt/work factor phù hợp.
3. **Quan sát tín hiệu:** đo risk signal và trường hợp nhầm lẫn trong chế độ **shadow/monitor** trước khi tự động chặn diện rộng.
4. **Thiết lập policy version:** rule set có chủ sở hữu, review, thay đổi qua quy trình, có khả năng rollback an toàn.
5. **Bật step-up theo phạm vi:** ưu tiên thao tác rủi ro cao và tài khoản đặc quyền; bảo đảm recovery khả dụng cho người không còn phương thức mạnh.
6. **Kiểm soát tải:** rate limit theo IP/account, giới hạn phép KDF đồng thời và số challenge/OTP/push gửi ra; đánh giá năng lực theo giờ cao điểm.
7. **Theo dõi rủi ro và UX:** tỷ lệ MFA thành công, tỷ lệ bỏ cuộc, số trường hợp bị chặn nhầm, bước khôi phục hợp lệ, tỉ lệ chiếm quyền phát hiện được.
8. **Diễn tập:** risk provider lỗi, thiết bị bị đánh cắp, session compromise, thay recovery channel, lỗi webhook/outbox và nhiều yêu cầu đồng thời.

### Metric và audit

| Nhóm | Số liệu gợi ý | Mục đích |
| --- | --- | --- |
| Risk classification | Phân phối risk tier, số tín hiệu thiếu/stale, policy version. | Tìm trường hợp rủi ro bị hạ vì không có telemetry. |
| MFA friction | Step-up rate, successful challenge, abandonment, recovery attempts. | Cân bằng trải nghiệm và yêu cầu assurance. |
| Attack signals | Failed password attempts, credential stuffing, MFA fatigue, revoked sessions. | Biết policy có nhận ra tấn công hay không. |
| False positives | Người dùng hợp lệ bị hold/deny, tỷ lệ khiếu nại, tác động đến người dùng VPN/NAT. | Điều chỉnh ngưỡng và giảm bất công. |
| Auth resources | Argon2id verify p95/p99, CPU, RAM, KDF queue, rate limit 429. | Giữ hệ thống hoạt động dù bị lạm dụng. |
| Credential changes | Thêm/xóa MFA, đổi password/recovery, reset token consumed, privilege changes. | Phát hiện đường bypass và hỗ trợ điều tra. |

Audit nên lưu **decision, reason code, policy version, account/action ID có kiểm soát, assurance đã đạt, thời điểm và event ID**. Không log password, pepper, OTP, raw recovery token, WebAuthn private key, secret TOTP hoặc toàn bộ fingerprint không cần thiết. Các log chứa IP/thiết bị phải có quyền truy cập và retention thích hợp.

**Không tối ưu chỉ cho một metric** như giảm số lần yêu cầu MFA. Giảm friction bằng việc cho phép hành động nguy hiểm không xác minh lại là lỗi bảo mật, không phải cải tiến UX.

## 12. Ma trận kiểm thử chính sách

| Kịch bản | Mức/điều kiện minh họa | Kết quả kỳ vọng |
| --- | --- | --- |
| Đăng nhập thông thường, primary hợp lệ, không có anomaly | Low, baseline đủ. | Tiếp tục theo chính sách tối thiểu của tài khoản, không bỏ quyền kiểm tra session. |
| Cùng user trên thiết bị mới | Medium. | Có thể yêu cầu MFA, không tự tin cookie “trusted”. |
| Thiết bị mới và mạng bất thường đồng thời | High. | Step-up assurance mạnh theo policy; không hạ xuống SMS khi yêu cầu kháng phishing. |
| Admin trên thiết bị quen thuộc | High floor theo vai trò. | Duy trì phương thức MFA mạnh bắt buộc dù risk signal thấp. |
| Thao tác tắt MFA với session cũ | High floor + thiếu fresh re-auth. | Không cho phép trước khi xác minh mới đạt yêu cầu. |
| Vừa có WebAuthn step-up đúng action/session | Assurance cao, còn TTL. | Cho phép nếu authorization và trạng thái user còn hợp lệ. |
| WebAuthn challenge từ origin không hợp lệ | Không chứng minh được yếu tố. | Từ chối, không gắn cờ recent phishing-resistant. |
| TOTP bị phát lại trong cùng bước thời gian đã dùng | OTP replay. | Từ chối theo quy tắc chống replay; không tăng assurance. |
| Push bị gửi liên tục và người dùng không chủ động yêu cầu | MFA fatigue. | Rate limit, hiển thị ngữ cảnh và phát hiện bất thường; không tự approve. |
| Cấp thêm MFA sau khi chỉ chiếm session cookie | Hành động nhạy cảm. | Bắt buộc recent re-auth/step-up, chống ghi đè authenticator. |
| Reset password bằng token đã consumed/expired | Không có quyền reset. | Từ chối, không tạo hash mới có hiệu lực. |
| Người dùng mất passkey và không còn yếu tố mạnh | Recovery. | Luồng recovery đã được phê duyệt; không fallback yếu vô điều kiện. |
| Risk service timeout hoặc telemetry không đủ | Unknown confidence. | Áp floor; hành động nhạy cảm hold/step-up, không fail-open tùy tiện. |
| Nhiều request từ một botnet, mỗi IP ít lần | Per-IP limit khó phát hiện. | Per-account/global/risk signals hạn chế brute force và quá tải KDF. |
| Session đã bị xác nhận chiếm quyền | Critical. | Block, revoke/incident response và recovery theo chính sách. |
| Hai yêu cầu thay recovery channel đồng thời | State/revision có thể khác. | Kiểm tra lại bằng CAS/transaction; không dùng approval cũ vô thời hạn. |
| Một instance chạy policy version cũ | Không nhất quán triển khai. | Có cơ chế phát hiện và rollout/rollback an toàn, không cho phép đường yếu. |
| Tài khoản mật khẩu cũ dùng bcrypt/PBKDF2 | Legacy hash cần verify đúng. | Dùng đúng verifier/salt/cost; rehash nâng cấp theo chính sách mà không bỏ MFA. |

### Tình huống tổng hợp

Một nhân viên thường đăng nhập từ máy tính văn phòng bằng mật khẩu và TOTP. Hôm nay có nhiều lần thử đăng nhập sai từ các IP khác nhau; sau đó xuất hiện một phiên đăng nhập đúng mật khẩu từ thiết bị chưa nhận biết và mạng bất thường. Phiên này muốn **tắt MFA** và đổi email khôi phục.

**Quy trình đúng về nguyên tắc:**

1. Trước hết, backend verify mật khẩu đúng bằng thuật toán password hashing được lưu (Argon2id hoặc legacy verifier phù hợp), có rate limit và giới hạn KDF concurrency.
2. Risk engine phát hiện sự kết hợp **thiết bị mới + mạng bất thường + nhiều lần thử sai**. Chính sách có thể nâng risk tier lên high/critical tùy độ tin cậy và mức độ tấn công.
3. Không cấp quyền tắt MFA hoặc thay recovery channel chỉ dựa vào mật khẩu đúng. Hành động nhạy cảm yêu cầu recent step-up mạnh; nếu xác nhận session bị chiếm thì chặn và phản ứng sự cố.
4. TOTP nếu chính sách yêu cầu **phishing-resistant** thì không đủ để thay thế WebAuthn. Nếu user chưa có yếu tố phù hợp, chuyển sang enrollment/recovery kiểm soát thay vì tự động gửi OTP SMS rồi tắt MFA.
5. Sau bước xác minh hợp lệ, server **kiểm tra lại account state/revision/authorization** trước khi commit thay đổi; ghi audit và gửi thông báo qua kênh còn tin cậy.
6. Nếu người dùng đổi mật khẩu hoặc reset thành công, tạo hash mới với salt/work factor đúng, thu hồi session/reset token theo chính sách; không đánh đồng đổi mật khẩu với tự động hủy toàn bộ token khác nếu chưa có cơ chế tương ứng.

### Checklist cuối bài

1. Có **assurance floor** cho vai trò và hành động, không thể bị risk score thấp ghi đè.
2. Risk signals có nguồn tin cậy, thời gian hiệu lực, xử lý missing data và giới hạn quyền riêng tư.
3. Phân biệt **TOTP, push, SMS** với **WebAuthn/FIDO2 kháng phishing**; không coi mọi MFA ngang nhau.
4. Primary authentication và password verification **không bị bỏ qua** bởi “thiết bị tin cậy”.
5. Mật khẩu được lưu bằng **Argon2id hoặc thuật toán password hashing chuyên dụng**, salt riêng, chi phí được benchmark; MFA không thay thế bảo vệ hash.
6. Login, đổi mật khẩu, tắt/thêm MFA, thay recovery, reset và admin action đều có policy riêng theo độ nhạy cảm.
7. Step-up được gắn với user/session/hành động, có TTL và được xác minh server-side; chống replay/fatigue.
8. Không có fallback yếu tự động để vượt yêu cầu MFA mạnh; recovery có chứng cứ và phê duyệt thích hợp.
9. Có rate limiting theo IP/account, global KDF concurrency limit, xử lý error/timeout không fail-open ở thao tác nhạy cảm.
10. Sau xác thực bổ sung vẫn kiểm tra **authorization và trạng thái credential mới nhất**, cập nhật nguyên tử khi thay đổi thông tin bảo mật.
11. Chính sách có version/audit, rollout có giám sát false positives, test path bypass và khả năng phục hồi.
12. Không ghi bí mật vào telemetry; có retention và quyền truy cập cho IP, thiết bị và dấu hiệu rủi ro.

**Ghi nhớ:** Chính sách MFA theo mức rủi ro là **cách điều chỉnh yêu cầu xác thực theo tình huống**, không phải một nút cho phép giảm an toàn khi risk score thấp. Giữ **ngưỡng bảo vệ tối thiểu theo vai trò/hành động**, tăng mức xác minh khi tín hiệu bất thường, ưu tiên xác thực kháng phishing cho hành động nhạy cảm, bảo vệ các đường fallback/recovery, và duy trì password hashing có salt/work factor đủ mạnh để chống dò đoán ngoại tuyến.

**Tài liệu tham khảo:** [OWASP Multifactor Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html), [OWASP Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html), [OWASP Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html), [OWASP Credential Stuffing Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Credential_Stuffing_Prevention_Cheat_Sheet.html), [NIST SP 800-63B — Authentication and Authenticator Management](https://pages.nist.gov/800-63-4/sp800-63b.html), [W3C Web Authentication (WebAuthn)](https://www.w3.org/TR/webauthn-3/). Khi triển khai cần đối chiếu yêu cầu bảo đảm, phiên bản giao thức và chính sách thực tế của tổ chức.
