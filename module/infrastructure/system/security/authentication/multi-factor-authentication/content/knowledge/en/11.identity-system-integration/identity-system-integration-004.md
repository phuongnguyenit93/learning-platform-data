# MFA cho VPN, cổng truy cập và hệ thống dùng RADIUS

## 1. Bài toán: đưa MFA vào đường cấp quyền truy cập mạng

Một tổ chức có VPN cho nhân viên làm việc từ xa, cổng truy cập quản trị và một số thiết bị mạng xác thực qua **RADIUS**. Người dùng đã có mật khẩu hoặc chứng chỉ, nhưng tổ chức muốn yêu cầu **xác thực đa yếu tố (Multi-Factor Authentication — MFA)** trước khi cho phép truy cập tài nguyên quan trọng.

Trong ứng dụng web hiện đại, việc xác thực có thể diễn ra trực tiếp qua OpenID Connect (OIDC) với passkey. Với VPN hoặc thiết bị mạng truyền thống, đường đi thường khác: thiết bị nhận yêu cầu kết nối, chuyển thông tin tới máy chủ RADIUS, nhận quyết định rồi mới mở phiên mạng. Do đó, không thể chỉ “bật MFA ở Identity Provider (IdP)” và mặc định mọi đường VPN đều được bảo vệ.

Ví dụ, VPN giao tiếp với RADIUS để kiểm tra mật khẩu. Một tích hợp MFA thiếu chặt chẽ có thể trả về **`Access-Accept` ngay sau khi mật khẩu đúng**, rồi mới gửi thông báo push. Nếu push bị từ chối hoặc không đến, phiên mạng **đã được mở**: MFA không còn là điều kiện cấp quyền. Thiết kế đúng phải đảm bảo **quyết định cho phép cuối cùng** chỉ được đưa ra **sau khi các bằng chứng bắt buộc đã được xác minh**.

Bài thuộc chương **Tích hợp hệ thống định danh** của module `SECURITY_AUTHENTICATION_MULTI_FACTOR_AUTHENTICATION`, với mục tiêu **hiểu bản chất xác thực đa yếu tố và các yếu tố liên quan**. Đây là kiến thức **bảo mật xác thực tổng quát**, không phụ thuộc ngôn ngữ lập trình, sản phẩm VPN, firewall hay nhà cung cấp định danh cụ thể.

Sau bài học, bạn có thể:

1. Vẽ luồng **người dùng → VPN/cổng truy cập (NAS) → RADIUS/AAA → nguồn danh tính → MFA**.
2. Giải thích ý nghĩa của `Access-Request`, `Access-Challenge`, `Access-Accept`, `Access-Reject`, `State` và RADIUS accounting.
3. Phân biệt **PAP, CHAP/MS-CHAPv2, EAP**, phương thức OTP/push và đăng nhập liên kết bằng SAML/OIDC.
4. Chọn mô hình tích hợp thích hợp với khả năng của **VPN client, gateway, RADIUS server và IdP**.
5. Thực thi chính sách MFA **trước cấp quyền**, phân biệt bằng chứng đã xác minh với tín hiệu môi trường/thiết bị.
6. Xử lý timeout, request gửi lại, HA/failover, bảo mật đường RADIUS và quyết định **fail-closed**.
7. Bảo vệ vòng đời phiên VPN, quyền mạng, thu hồi truy cập và các đường recovery/bypass.
8. Thiết lập checklist triển khai, ma trận kiểm thử và quy trình xử lý sự cố ở mức kiến trúc.

> **Nguyên tắc chính:** MFA được coi là **đã thực thi** khi thành phần có quyền cấp truy cập chỉ cho qua sau khi **các yếu tố bắt buộc được verifier xác minh thành công**, có liên kết với đúng người dùng và lần kết nối. Một thông báo push được gửi đi, một mật khẩu đúng hay một phản hồi RADIUS không rõ ngữ nghĩa **chưa đủ**.

## 2. Các vai trò trong kiến trúc AAA

**AAA** là ba chức năng liên quan nhưng khác nhau:

- **Authentication (xác thực):** ai đang yêu cầu kết nối, đã chứng minh bằng chứng nào?
- **Authorization (ủy quyền):** người đó được dùng VPN, VLAN, nhóm, ứng dụng hoặc tài nguyên nào?
- **Accounting (ghi nhận sử dụng):** phiên truy cập bắt đầu, kết thúc, hoạt động trong bao lâu và dữ liệu vận hành liên quan.

| Thành phần | Vai trò | Ví dụ |
| --- | --- | --- |
| **Người dùng và thiết bị đầu cuối** | Khởi tạo kết nối, cung cấp bằng chứng | Laptop, VPN client, authenticator FIDO2/TOTP |
| **NAS (Network Access Server)** | Điểm kiểm soát truy cập, thường đóng vai **RADIUS client** | VPN concentrator, firewall, gateway, switch, cổng truy cập mạng |
| **RADIUS server** | Nhận thông điệp AAA từ NAS và trả quyết định | AAA server nội bộ hoặc dịch vụ được quản lý |
| **Primary identity store / verifier** | Xác minh danh tính hay bằng chứng yếu tố đầu | Directory, hệ thống tài khoản, IdP |
| **MFA service / verifier** | Kiểm tra yếu tố bổ sung hoặc authenticator đa yếu tố | TOTP verifier, push service, bộ xác minh khóa mật mã |
| **Policy engine** | Xác định phương thức, độ bảo đảm và quyền cần có | Chính sách theo nhóm, ứng dụng, độ nhạy cảm, rủi ro |
| **Session/accounting service** | Ghi và thu hồi phiên, đối chiếu quyền | VPN session table, RADIUS accounting, session store |

**RADIUS client không phải là người dùng cuối.** Nó là **NAS/gateway** giao tiếp với RADIUS server bằng giao thức RADIUS. Người dùng thường chỉ tương tác với VPN client hoặc cổng đăng nhập, còn NAS chuyển yêu cầu và thực thi `Accept/Reject`.

### 2.1. Ranh giới tin cậy quan trọng

```mermaid
flowchart LR
    U["Người dùng + authenticator"] -->|Đăng nhập/kết nối được bảo vệ| G["VPN / Portal / NAS"]
    G -->|RADIUS AAA| R["RADIUS server hoặc proxy"]
    R -->|Xác thực yếu tố đầu| I["Nguồn định danh / IdP"]
    R -->|Xác thực yếu tố bổ sung| M["MFA verifier"]
    R -->|Quyết định hợp lệ| G
    G -->|Chỉ sau chính sách đủ điều kiện| N["Mạng / Ứng dụng được bảo vệ"]
    G -. "Accounting / trạng thái phiên" .-> S["Hệ thống session và audit"]
```

Cần xem xét độc lập các ranh giới:

1. **Thiết bị đầu cuối ↔ NAS:** giao thức VPN, TLS, portal, xác thực máy chủ, bảo vệ credentials.
2. **NAS ↔ RADIUS:** danh sách clients được phép, shared secret/chứng chỉ, giao thức vận chuyển.
3. **RADIUS ↔ directory/IdP/MFA:** tài khoản được ánh xạ đúng, bằng chứng thực sự được kiểm tra.
4. **NAS ↔ mạng đích:** chỉ cấp quyền khi chính sách xác thực và ủy quyền đạt; phân đoạn truy cập phù hợp.
5. **Phiên ↔ hệ thống thu hồi:** không mặc định xóa authenticator sẽ ngắt ngay mọi phiên VPN.

Mọi đường cấp cùng quyền — **VPN chính, cổng quản trị, client di động, phương thức local, chế độ khẩn cấp và giao thức cũ** — phải được đưa vào cùng mô hình rủi ro.

## 3. RADIUS làm gì và không làm gì?

RADIUS là giao thức AAA; bản thân nó **không phải một phương thức MFA**. Nó chuyển yêu cầu và quyết định giữa NAS với RADIUS server, có thể chở thông tin của các giao thức xác thực khác tùy khả năng thiết bị.

| Thông điệp | Hướng logic | Ý nghĩa trong luồng truy cập |
| --- | --- | --- |
| `Access-Request` | NAS → RADIUS server | Đề nghị xác thực/ủy quyền một kết nối |
| `Access-Challenge` | RADIUS server → NAS | Yêu cầu NAS/client thực hiện thêm một bước challenge mà client hỗ trợ |
| `Access-Accept` | RADIUS server → NAS | Quyết định cho phép theo cấu hình/chính sách của server |
| `Access-Reject` | RADIUS server → NAS | Từ chối xác thực/truy cập |
| `Accounting-Request` và `Accounting-Response` | NAS ↔ accounting server | Ghi nhận phiên, lưu lượng, bắt đầu/kết thúc/cập nhật |

**Điểm then chốt:** `Access-Accept` chỉ cho biết RADIUS server đã **chấp nhận theo chính sách đang thực thi**. Nó không mặc nhiên mang bằng chứng chuẩn hóa rằng **người dùng vừa đạt AAL2, vừa dùng FIDO2 hay vừa hoàn thành hai yếu tố**. Khi NAS/RP phải quyết định dựa trên mức bảo đảm, cần **hợp đồng tin cậy và quy tắc ánh xạ cụ thể**, không suy từ tên gói tin.

### 3.1. Luồng đơn giản: xác thực trước khi mở VPN

```mermaid
sequenceDiagram
    participant U as Người dùng / VPN client
    participant G as VPN gateway (NAS)
    participant R as RADIUS server
    participant I as Primary verifier
    participant M as MFA verifier
    U->>G: Yêu cầu thiết lập VPN
    G->>R: Access-Request, context
    R->>I: Kiểm tra bằng chứng yếu tố đầu
    I-->>R: Kết quả
    alt Yếu tố đầu sai hoặc tài khoản không đủ quyền
        R-->>G: Access-Reject
        G-->>U: Từ chối truy cập
    else Yếu tố đầu hợp lệ và yêu cầu MFA
        R->>M: Xác thực yếu tố bổ sung gắn với login attempt
        M-->>R: Thành công hoặc thất bại
        alt MFA và policy đều đạt
            R-->>G: Access-Accept + quyền được phép
            G->>G: Tạo phiên VPN theo policy
            G-->>U: VPN được thiết lập
        else MFA bị từ chối/hết hạn/lỗi
            R-->>G: Access-Reject hoặc không cấp quyền
            G-->>U: Không mở phiên mạng được bảo vệ
        end
    end
```

Sơ đồ này là **luồng logic**: phương thức cụ thể có thể dùng `Access-Challenge`, push ngoài băng, chuỗi RADIUS proxy hoặc giao thức SSO trực tiếp. Điểm bất biến là **không cho truy cập trước khi MFA được xác minh nếu chính sách yêu cầu**.

### 3.2. `Access-Challenge` và thuộc tính `State`

Một số triển khai hỗ trợ RADIUS `Access-Challenge`: server yêu cầu thông tin tiếp theo, NAS hiển thị hoặc chuyển challenge cho người dùng, rồi gửi một `Access-Request` mới mang phản hồi.

```text
NAS                  RADIUS server                  Người dùng
 |--- Access-Request ------>|                           |
 |<-- Access-Challenge -----|                           |
 |    State + thông điệp    |                           |
 |------------------------- Hiển thị challenge -------->|
 |<------------------------ Nhận phản hồi ---------------|
 |--- Access-Request ------>|                           |
 |    State + phản hồi      |                           |
 |<-- Accept / Reject ------|                           |
```

Thuộc tính `State` do server đặt giúp liên kết **các vòng** của một giao dịch theo ngữ nghĩa RADIUS. Nó **không thay thế** yêu cầu ràng buộc challenge với **đúng tài khoản, NAS, mục đích, trạng thái sử dụng và thời hạn**. Không nên coi mọi chuỗi `State` do client gửi lại là hợp lệ mãi mãi.

**Không phải VPN client/NAS nào cũng hiển thị challenge được.** Một thiết bị chỉ hỗ trợ biểu mẫu username/password có thể không tương tác được với câu hỏi OTP thứ hai. Trước khi chọn giải pháp phải kiểm tra **cả phía client lẫn gateway**, không chỉ năng lực RADIUS server.

## 4. Các mô hình tích hợp MFA phổ biến

| Mô hình | Cách vận hành | Khi phù hợp | Giới hạn chủ yếu |
| --- | --- | --- | --- |
| **RADIUS server tích hợp MFA** | Cùng thành phần hoặc dịch vụ liên kết xác minh yếu tố đầu và yếu tố bổ sung | Hệ thống AAA có hỗ trợ MFA, policy và lưu trạng thái | Khả năng tích hợp, loại phương thức và quản lý lifecycle theo sản phẩm |
| **RADIUS proxy/MFA bridge** | NAS gửi RADIUS tới proxy; proxy xác minh chính qua backend và gọi MFA service trước khi trả quyết định | Gateway cũ chỉ hiểu RADIUS nhưng IdP/MFA ở hệ khác | Timeout, retransmission, mapping danh tính, giao thức PAP/CHAP, HA |
| **RADIUS challenge–response** | Server trả `Access-Challenge` để hỏi OTP hoặc bước khác | Client/NAS thực sự hỗ trợ multi-round challenge | UX và tương thích hạn chế, có thể phishable nếu dùng mã nhập tay |
| **Push ngoài băng (OOB)** | Sau khi kiểm tra yếu tố đầu, MFA verifier yêu cầu người dùng xác nhận trên thiết bị đã đăng ký | RADIUS client không có ô nhập OTP thứ hai nhưng chấp nhận đợi kết quả | MFA fatigue, chờ timeout, gắn kết đúng yêu cầu |
| **Portal/SSO qua SAML/OIDC** | VPN/portal chuyển người dùng tới IdP hỗ trợ MFA rồi tạo kết nối theo kết quả đã xác minh | Cổng web/VPN hiện đại có hỗ trợ liên kết định danh | Phải kiểm tra token/assertion, context/AAL và chống đường fallback yếu |
| **Chứng chỉ hoặc EAP với yếu tố cục bộ** | Xác thực mật mã trong giao thức mạng; có thể kết hợp PIN/UV hoặc yếu tố khác | Thiết bị quản lý, 802.1X/VPN hỗ trợ EAP và chính sách thiết bị | Chứng chỉ máy đơn lẻ không tự chứng minh người dùng đã MFA |

**Không có “mô hình tốt nhất” cho mọi VPN.** Ưu tiên phương thức **chống phishing** như WebAuthn/FIDO2 qua IdP khi khả thi, đặc biệt với truy cập đặc quyền. Với thiết bị chỉ hỗ trợ RADIUS legacy, có thể dùng MFA bridge phù hợp nhưng phải chấp nhận và quản lý rủi ro OTP/push, trạng thái phiên và giới hạn giao thức.

### 4.1. Nên dùng RADIUS hay SAML/OIDC trực tiếp?

- Nếu **VPN/portal hỗ trợ SAML/OIDC tốt**: xem xét tích hợp trực tiếp với IdP để tận dụng WebAuthn/passkey, chính sách assurance, reauthentication và quản lý phiên rõ hơn.
- Nếu **thiết bị chỉ hỗ trợ RADIUS**: cần RADIUS server/proxy thực thi MFA và chỉ gửi `Accept` sau khi hoàn thành đúng policy.
- Nếu **mạng dùng 802.1X/EAP**: đánh giá EAP method, danh tính máy/người dùng, certificate trust và mức assurance riêng; không tự ép ứng dụng web MFA vào gói EAP.
- Nếu **tài khoản máy-máy hoặc thiết bị không có người tương tác**: thiết kế workload/device authentication, phân quyền và chứng chỉ, **không tự coi đó là MFA cho con người**.

Lựa chọn nên dựa trên **khả năng thiết bị, threat model, mục tiêu AAL, trải nghiệm người dùng, điều kiện offline, tính sẵn sàng và khả năng giám sát**.

## 5. PAP, CHAP, MS-CHAPv2 và EAP: khả năng quyết định kiểu MFA

Thiết bị/NAS có thể dùng những phương thức khác nhau khi giao tiếp với RADIUS. Chúng **không hoán đổi tự do**; cách truyền dữ liệu xác thực quyết định proxy có thể xác minh và thêm bước MFA ra sao.

| Phương thức | Tính chất khái quát | Tương thích với MFA | Lưu ý bảo mật |
| --- | --- | --- | --- |
| **PAP qua RADIUS** | NAS gửi thông tin mật khẩu theo cách RADIUS `User-Password` bảo vệ ở tầng giao thức | Nhiều proxy có thể triển khai xác minh password và OTP; vẫn cần kiểm tra thiết bị cụ thể | Cơ chế che giấu PAP của RADIUS truyền thống **không phải mã hóa đầu-cuối hiện đại**; cần bảo vệ đường vận chuyển |
| **CHAP** | Dựa trên challenge/response, không chuyển mật khẩu rõ cho RADIUS proxy theo cùng cách PAP | Một số giải pháp cần backend hoặc cách tích hợp riêng; không mặc định hỗ trợ proxy MFA | Không thể giả định proxy đọc được mật khẩu để tách OTP; cần xem cả xác minh và cơ chế tương thích |
| **MS-CHAPv2** | Cơ chế challenge–response cũ, thường gặp ở một số VPN/PPP | Tùy NAS, RADIUS server và MFA vendor | Có hạn chế bảo mật đã được biết; tránh coi nó là lựa chọn mạnh cho thiết kế mới |
| **EAP trong RADIUS** | Chở các thông điệp EAP giữa endpoint và EAP server qua NAS | Tùy loại EAP, hỗ trợ xác thực người dùng/thiết bị và một số kiến trúc đa yếu tố | Phải thẩm định **EAP method** thực tế, bảo vệ đường hầm và chứng chỉ |
| **SAML/OIDC ở VPN/portal** | Xác thực liên kết ngoài đường PAP/CHAP truyền thống | Tận dụng MFA và passkey ở IdP | Chỉ an toàn khi gateway kiểm tra assertion/token và khóa đường bypass |

### 5.1. PAP không đồng nghĩa “gửi mật khẩu an toàn”

Trong RADIUS cổ điển, thuộc tính `User-Password` dùng cơ chế **che giấu** liên quan shared secret và Request Authenticator, không phải giao thức TLS end-to-end tới verifier. Đường từ **thiết bị người dùng đến NAS** và từ **NAS đến RADIUS** phải được đánh giá **riêng**. Tránh đưa credential lên mạng không đáng tin khi chưa có bảo vệ thích hợp.

Khi có thể, bảo vệ kết nối NAS–RADIUS bằng **RADIUS over TLS (RadSec)** hoặc cơ chế bảo vệ hạ tầng tương đương theo triển khai hỗ trợ. TLS giữa NAS và RADIUS **không sửa được** lỗi client–NAS, kiểm tra sai mật khẩu hay đường VPN được mở trước MFA.

### 5.2. Vì sao không thể tùy ý nối mật khẩu và OTP?

Một số hệ thống legacy dùng ô nhập duy nhất và đề nghị người dùng nhập `password+OTP`. Giải pháp này có thể phụ thuộc cách proxy tách giá trị, định dạng, phương thức RADIUS và thiết bị; **không phải đặc tính chuẩn của RADIUS**.

Nhược điểm cần đánh giá:

- Nếu NAS dùng **CHAP/MS-CHAPv2**, thành phần trung gian có thể **không có chuỗi plaintext** để tách OTP.
- Người dùng khó phân biệt lỗi mật khẩu với lỗi OTP, dễ gửi lại thông tin hoặc nhầm định dạng.
- Mã OTP được nhập như văn bản nên có thể bị phishing/relay thời gian thực.
- Logging, chính sách độ dài/password manager và hành vi client có thể làm lộ hoặc biến đổi chuỗi.
- Việc ghép mã không tự bảo đảm **OTP chỉ dùng một lần** hoặc MFA đã được kiểm tra.

**Ưu tiên luồng tách bước và bằng chứng rõ ràng** khi sản phẩm hỗ trợ; nếu bắt buộc dùng cơ chế ghép, cần thử nghiệm đầy đủ toàn bộ chuỗi client–NAS–RADIUS–backend và coi đó là biện pháp tương thích, không phải kiến trúc mặc định.

### 5.3. EAP không tự đồng nghĩa xác thực người dùng đa yếu tố

Ví dụ, **EAP-TLS** có thể xác thực một client bằng chứng chỉ/khóa bí mật. Điều đó tạo bằng chứng mật mã về quyền dùng khóa; nếu khóa thuộc **thiết bị** thay vì cá nhân thì **không tự chứng minh người dùng** đã đăng nhập bằng MFA. Muốn tuyên bố mức bảo đảm đa yếu tố cần xác định khóa gắn với ai, có yếu tố kích hoạt như PIN/UV không, verifier kiểm tra gì và policy cho phép kết hợp ra sao.

Với các phương thức EAP dùng đường hầm, phải **xác minh chứng chỉ máy chủ và chính sách tin cậy** để giảm nguy cơ lừa thu credentials. Không dùng tên `EAP` làm bằng chứng thay cho đánh giá bảo mật phương thức cụ thể.

## 6. Chứng minh đủ MFA trước `Access-Accept`

Trước khi gửi `Access-Accept`, kiến trúc cần có một quyết định tương đương:

```text
subject = tài_khoản_đã_được_xác_định_đáng_tin
attempt = lần_kết_nối_VPN_đang_chờ
resource = nhóm_VPN_hoặc_cổng_truy_cập_đích

require tài_khoản_đang_hoạt_động_và_có_quyền
require primary_authentication_completed_if_required
require MFA_completed_according_to_assurance_policy
require MFA_result.gắn_với(subject, attempt, purpose)
require tất_cả_challenge_còn_hạn_chưa_bị_tiêu_thụ_trái_phép
require không_có_sự_kiện_thu_hồi_hoặc_chặn_bắt_buộc

if mọi_điều_kiện_đạt:
    trả Access-Accept + quyền mạng được phép
else:
    trả Access-Reject hoặc hoàn tất challenge an toàn
```

Giả mã này là **chính sách logic**, không phải một thuộc tính RADIUS chuẩn có tên `MFA_completed`. Thành phần tích hợp phải **xác minh kết quả MFA từ nguồn tin cậy**, không nhận một cờ “approved” không xác thực do NAS/client tự khai.

### 6.1. Phân biệt “gửi push” và “được phê duyệt”

Trạng thái push có thể là:

```text
CREATED -> DELIVERED -> PENDING -> APPROVED -> VERIFIED
                            |           |
                            +-> DENIED  +-> kiểm tra transaction binding
                            +-> EXPIRED
                            +-> CANCELED
```

Chỉ khi **approval hợp lệ** được liên kết đúng tài khoản, thiết bị đã đăng ký và lần kết nối VPN, verifier mới đánh dấu MFA thành công. `DELIVERED` hay `PENDING` **không phải thành công**.

Nếu người dùng nhấn từ chối, challenge hết hạn, backend lỗi hoặc không thể xác định kết quả, **không được tự chuyển sang `Access-Accept`** cho phiên cần MFA.

### 6.2. Quyền mạng trả về cũng phải phù hợp

`Access-Accept` có thể mang thuộc tính ủy quyền tùy NAS và chính sách — ví dụ nhóm, bộ lọc hoặc phân vùng truy cập. Những thuộc tính đó **không nên cho quyền rộng hơn** chỉ vì một proxy trả mã `Accept`. Gateway cần thực thi quyền của **đúng người dùng, đúng phiên và mức xác thực**.

Với truy cập đặc quyền, có thể yêu cầu authenticator chống phishing hoặc điều kiện quản trị bổ sung. Một tài khoản mới qua password+OTP không mặc nhiên được nâng thành nhóm quản trị chỉ vì RADIUS xác thực thành công.

## 7. TOTP và push trong VPN legacy: tính mới và xử lý timeout

### 7.1. TOTP trong một cuộc xác minh RADIUS

Nếu NAS có thể hỏi bước hai, người dùng nhập TOTP vào challenge riêng. MFA verifier cần:

1. Xác định **authenticator đã đăng ký với đúng tài khoản**.
2. Kiểm tra mã đúng trong cửa sổ thời gian cho phép.
3. **Không chấp nhận lại một mã đã được dùng** trong khoảng hiệu lực liên quan.
4. Giới hạn thử sai theo tài khoản/authenticator; không reset ngân sách bằng cách gửi `Access-Request` mới.
5. Gắn kết quả với **lần kết nối** hiện tại và policy VPN.
6. Chỉ cấp `Access-Accept` sau khi trạng thái xác minh đã được ghi nhận thành công.

**Rủi ro bổ sung:** TOTP là mã người dùng nhập được; nó không tự có ràng buộc mật mã với hostname/RP như WebAuthn. Giới hạn thử sai và cơ chế một lần không loại bỏ việc mã **bị chuyển tiếp thời gian thực**.

### 7.2. Push bất đồng bộ và ngân sách chờ

RADIUS request/response truyền thống có **timeout và retransmission**. Push có thể cần người dùng mở điện thoại và xác nhận, lâu hơn một chu kỳ request. Do đó:

- Xác định timeout của **VPN client, NAS, RADIUS proxy/server, MFA backend** cùng nhau.
- Chỉ dùng cách **giữ request chờ** nếu toàn bộ chuỗi hỗ trợ và có giới hạn tài nguyên thích hợp.
- Nếu dùng `Access-Challenge`/polling, phải quản lý **State, request binding, expiry và số vòng**; không tạo push mới mỗi lần poll.
- Khi hết thời hạn tổng của login attempt, hủy challenge còn chờ và **không cấp quyền muộn** từ push đã được chấp thuận sau khi phiên bị hủy.
- Hiển thị cho người dùng biết **yêu cầu VPN nào** đang được phê duyệt; có nút từ chối/báo bất thường.

Không có **một giá trị timeout phổ quát** cho mọi vendor. Chỉ tăng timeout lên rất dài có thể làm hết tài nguyên gateway, tăng độ trễ và khiến xử lý request gửi lại khó kiểm soát.

### 7.3. Retransmission không phải một lần đăng nhập mới

Một NAS có thể **gửi lại** `Access-Request` khi không nhận được phản hồi đúng hạn. Nếu mỗi gói gửi lại đều tạo **một push mới** hoặc reset trạng thái OTP, người dùng dễ bị spam và hệ thống có thể tạo các quyết định không nhất quán.

Thiết kế nên phân biệt:

- **Request gửi lại** thuộc cùng login attempt.
- **Một lần xác minh MFA mới** được khởi tạo hợp lệ.
- **Một request khác** từ thiết bị/nguồn khác dù có cùng username.

Không dựa duy nhất vào RADIUS Identifier (có không gian giá trị hạn chế và được tái sử dụng) để coi mọi request là duy nhất. Dùng ngữ cảnh NAS, mã yêu cầu/challenge và trạng thái server phù hợp; nếu dùng `State` thì phải kiểm tra tính toàn vẹn/ngữ nghĩa và thời hạn theo thiết kế.

**Kết quả thành công đã commit** có thể cần được trả lại cho **cùng transaction được ràng buộc**, nhưng không được cho một OTP hoặc push approval cũ tạo quyền truy cập **cho một kết nối khác**.

## 8. Xác thực chống phishing và mục tiêu assurance

Một số phương thức MFA có **hai loại yếu tố** nhưng vẫn dễ bị lừa đảo. Ví dụ **mật khẩu + TOTP** có thể là MFA khi hai bằng chứng độc lập được kiểm tra đúng; tuy nhiên kẻ lừa đảo thời gian thực có thể dụ người dùng nhập cả hai trên trang giả.

**WebAuthn/FIDO2** ràng buộc assertion với RP ID/origin/challenge theo giao thức, nên có khả năng chống các hình thức phishing chuyển tiếp bằng chứng tốt hơn. Với VPN hỗ trợ SAML/OIDC, tổ chức có thể dùng IdP xác minh passkey và trả về tuyên bố xác thực cho VPN gateway — **nếu gateway thực sự kiểm tra tuyên bố đó**.

| Phương thức/mô hình | Có thể đạt MFA? | Có chống phishing theo nghĩa giao thức? | Ghi chú |
| --- | --- | --- | --- |
| Mật khẩu + TOTP qua RADIUS | Có, nếu kiểm tra đúng hai loại yếu tố | **Không mặc định** | Chống đoán, single-use, không chống relay trực tiếp |
| Mật khẩu + push approval | Có thể, tùy authenticator và verifier | **Không mặc định** | Cần chống push fatigue, xác minh đúng yêu cầu |
| Chứng chỉ thiết bị đơn lẻ | Thường chứng minh kiểm soát khóa của thiết bị | Không tự là MFA người dùng | Cần tách device identity với user identity |
| WebAuthn/passkey có UV phù hợp qua IdP | Có thể là multi-factor cryptographic authentication | Có khi triển khai ràng buộc RP/origin đúng | Phải đánh giá UV, bảo vệ khóa, assurance, federation |
| Khóa mật mã chỉ cần chạm (UP), không UV | Có bằng chứng sở hữu/kiểm soát khóa | Có thể chống phishing theo giao thức | **Không tự là hai yếu tố** nếu không có yếu tố độc lập khác |

### 8.1. RADIUS không truyền “AAL2” một cách thần kỳ

**AAL (Authentication Assurance Level)** trong NIST phản ánh **toàn bộ phương thức và quy trình xác thực**. Một thông báo `Access-Accept` không tự xác nhận AAL2/AAL3. Nếu VPN cần phân biệt:

- Xác định nguồn tin cậy nào phát **authentication context**.
- Có hợp đồng rõ về các thuộc tính RADIUS/vendor-specific hoặc về **`amr/acr/auth_time`** ở lớp SSO, nếu dùng.
- Kiểm tra **ngữ nghĩa đã thỏa thuận** và chính sách gắn với từng nhóm VPN.
- Không coi một thuộc tính `Filter-Id=admins` là bằng chứng MFA hoặc AAL.
- Nếu thiếu bằng chứng assurance bắt buộc, **từ chối hoặc yêu cầu step-up**, không đoán.

**Tín hiệu rủi ro** như IP quen, quốc gia, device fingerprint, compliant-device flag có thể giúp quyết định kiểm tra thêm nhưng **không tự thay yếu tố** hoặc nâng assurance.

## 9. Bảo vệ kết nối RADIUS và thông tin đăng nhập

RADIUS truyền thống thường dùng UDP và **shared secret** giữa NAS với RADIUS server. Không nên coi điều đó tương đương một kết nối TLS hiện đại bảo vệ đầy đủ mọi trường dữ liệu.

### 9.1. Mô hình bảo vệ từng đoạn

```text
Thiết bị người dùng
   |  VPN tunnel / TLS / EAP method theo thiết kế
VPN / NAS
   |  RADIUS có xác thực peer, bảo vệ truyền tải phù hợp
RADIUS server / proxy
   |  Kết nối an toàn, có quyền tối thiểu
Directory / IdP / MFA verifier
```

Cần kiểm tra:

1. **NAS được nhận diện đáng tin:** chỉ các RADIUS clients được phép mới được gửi yêu cầu có hiệu lực; cấu hình client và shared secrets/chứng chỉ rõ ràng.
2. **Bảo vệ vận chuyển:** ưu tiên **RADIUS over TLS** (thường gọi RadSec) hoặc cơ chế bảo vệ đường kết nối tương đương theo thiết bị/kiến trúc.
3. **Xác thực server:** nếu dùng TLS/EAP, xác minh chứng chỉ, tên máy chủ, chuỗi tin cậy và chính sách chứng chỉ đúng.
4. **Bảo vệ toàn vẹn bản tin:** triển khai các yêu cầu kiểm tra và thuộc tính bảo vệ như **`Message-Authenticator`** theo giao thức/các hướng dẫn bảo mật hiện hành; không dựa vào shared secret yếu và IP allowlist như biện pháp duy nhất.
5. **Quản lý secrets:** shared secret phải đủ mạnh, riêng theo nhóm client khi thực tế hỗ trợ, lưu an toàn, cấp quyền tối thiểu và xoay vòng có kế hoạch.
6. **Phân vùng mạng:** RADIUS chỉ lắng nghe trên mạng/địa chỉ cần thiết, hạn chế đường tới backend và bảo vệ proxy chains.
7. **Không log credentials:** không ghi `User-Password`, OTP, seed, PIN, private key, recovery code hoặc session token ở dạng rõ.

**Lưu ý:** Một cơ chế xác thực/thành phần có tên “RADIUS” không đồng nghĩa mọi thuộc tính bản tin đều được mã hóa. Đánh giá kỹ **giao thức thực tế** và triển khai từng NAS/proxy, đặc biệt khi qua mạng không tin cậy.

### 9.2. RADIUS proxy chain là một chuỗi tin cậy

Nếu yêu cầu đi qua nhiều proxies:

- Mỗi hop phải được **xác thực và bảo vệ** theo yêu cầu.
- Giới hạn bên nào được thay các thuộc tính ảnh hưởng đến username, policy, NAS identity và authorization.
- Kiểm tra proxy có làm mất **`State`, `EAP-Message`, `Message-Authenticator`** hoặc các thuộc tính cần thiết không.
- Có quy tắc xử lý **realm routing**, tránh gửi credentials của tổ chức tới realm hoặc đối tác sai.
- Audit rõ **ai là bên ra quyết định cuối** và vì sao NAS được nhận `Accept`.

Một proxy trung gian bị cấu hình sai có thể **bỏ qua MFA** dù RADIUS server phía sau được bảo vệ rất tốt.

## 10. High availability, timeout và quyết định khi MFA không sẵn sàng

Tích hợp MFA thường thêm phụ thuộc: gateway, RADIUS, directory, MFA service, đường mạng và thiết bị của người dùng. Một thiết kế chỉ hoạt động trong điều kiện lý tưởng sẽ dẫn tới sức ép **tắt MFA khi hệ thống gặp sự cố**.

### 10.1. Phân loại lỗi

| Lỗi | Ý nghĩa | Phản ứng thích hợp |
| --- | --- | --- |
| Mật khẩu/credential sai | Xác thực yếu tố đầu thất bại | Từ chối; giới hạn thử, không gửi push vô hạn |
| Người dùng từ chối push | Có phản hồi không chấp thuận | Từ chối, cảnh báo khi có dấu hiệu lạm dụng |
| OTP hết hạn/đã dùng | Bằng chứng không còn được phép | Từ chối, hướng dẫn thử mới an toàn |
| MFA service không phản hồi | Không xác định được kết quả MFA | Không coi đó là MFA thành công |
| RADIUS server không sẵn sàng | Không thể có quyết định AAA tin cậy | Thực thi chính sách mất kết nối; không mặc định `Accept` |
| Một node HA bị lỗi nhưng có node khỏe | Có thể chuyển sang nguồn xác minh khác | Đảm bảo **chung trạng thái thử/tiêu thụ** và cùng policy |
| Directory/IdP mất kết nối | Không xác minh được danh tính/mức bảo đảm | Fail-safe; fallback được phê duyệt nếu có, không hạ kiểm soát |

**Fail-closed** nghĩa là khi không xác minh được điều kiện bắt buộc, không cấp **quyền truy cập mới được bảo vệ**. Nó không có nghĩa phải tự động ngắt mọi phiên hiện hữu hoặc làm sập mọi dịch vụ trong mọi hoàn cảnh; việc xử lý phiên đang tồn tại, dịch vụ khẩn cấp và quyền có sẵn cần **chính sách riêng** theo rủi ro.

### 10.2. Vì sao “fail-open để khỏi mất kết nối” rất nguy hiểm?

Nếu gateway cấu hình “RADIUS hoặc MFA timeout → dùng password-only/local allow”, attacker có thể tận dụng điều kiện dịch vụ không sẵn sàng hoặc lỗi tích hợp để có đường vào yếu hơn chính sách công bố.

Nếu tổ chức bắt buộc có **break-glass** để duy trì vận hành:

- Định nghĩa rõ tài khoản, phạm vi tài nguyên, thời hạn và mục đích.
- Có kiểm soát mạnh khác phù hợp (ví dụ xác thực phần cứng, phê duyệt theo quy trình).
- Chặn truy cập rộng khi không cần thiết; ghi log và giám sát gần thời gian thực.
- Kiểm thử định kỳ, thu hồi ngoại lệ sau sự cố và rà soát độc lập.

Không biến tài khoản local “emergency” có password dùng chung thành một đường đăng nhập không MFA hằng ngày.

### 10.3. HA và đồng bộ trạng thái MFA

Hai RADIUS/MFA nodes có thể nhận cùng request do NAS gửi lại hoặc failover. Phải đồng bộ:

- **Attempt/challenge IDs**, thời hạn và trạng thái `PENDING/APPROVED/DENIED/EXPIRED`.
- **OTP single-use**, số lần thử sai và giới hạn gửi push/SMS.
- **Revocation**, enrollment/recovery và policy version.
- **Quyết định đã commit** với đúng lần truy cập; không cho một approval cũ hoàn tất request khác.

Nếu trạng thái chỉ nằm trong bộ nhớ một node và proxy chuyển request sang node khác, có thể bị **duplicate push**, replay OTP hoặc quyết định mâu thuẫn. HA không chỉ là có hai địa chỉ RADIUS — nó cần **ngữ nghĩa trạng thái nhất quán**.

## 11. Phiên VPN, quyền mạng, Accounting và ngắt kết nối

Sau `Access-Accept`, NAS mở một **phiên truy cập mạng**. Việc xác thực đã xong, nhưng bảo mật phiên vẫn phải được quản lý.

### 11.1. Authentication, Authorization, Accounting khác nhau

| Giai đoạn | Thành phần quyết định | Cần kiểm tra |
| --- | --- | --- |
| **Authentication** | Verifier/IdP/RADIUS | Người dùng đã đưa bằng chứng đúng mức, mới và có ngữ cảnh |
| **Authorization** | Policy engine và NAS | Được vào nhóm VPN nào, VLAN/resource nào, thời hạn nào |
| **Accounting** | NAS/accounting service | Session bắt đầu/kết thúc, thời gian, kiểm toán vận hành |
| **Session enforcement** | Gateway/firewall/RP | Token/phiên còn hợp lệ không, có bị thu hồi hay tăng quyền trái phép không |

RADIUS accounting như `Accounting-Start`, `Accounting-Stop` hoặc `Interim-Update` (tùy khả năng) giúp đối chiếu phiên và hỗ trợ điều tra. **Accounting-Start không phải bằng chứng MFA**; nó ghi nhận truy cập đã diễn ra, không tự bảo đảm verifier đã kiểm tra đủ yếu tố.

### 11.2. Session lifetime và reauthentication

- Thiết lập **idle timeout**, **absolute/session timeout** phù hợp với truy cập mạng.
- Áp quyền truy cập tối thiểu theo nhóm, thiết bị và tài nguyên; tránh VPN “vào là nhìn thấy tất cả”.
- Khi người dùng **nâng quyền**, có thể cần step-up ở IdP/portal hoặc tại lớp ứng dụng.
- Không dùng việc người dùng đã có VPN session từ sáng để chứng minh **MFA vừa xảy ra** khi thực hiện thao tác quản trị buổi chiều.
- Khi thay authenticator, phát hiện mất thiết bị hoặc thay đổi trạng thái tài khoản, đánh giá việc **ngắt phiên VPN hiện có**.

### 11.3. Dynamic Authorization / CoA và Disconnect

Một số NAS/RADIUS triển khai **Change of Authorization (CoA)** hoặc **Disconnect** theo cơ chế dynamic authorization (liên quan RFC 5176). Nó có thể cho phép cập nhật quyền hoặc ngắt phiên đang hoạt động **nếu thiết bị và hạ tầng hỗ trợ, được cấu hình và xác thực đúng**.

Tuy nhiên:

- Không mặc định mọi VPN gateway hỗ trợ CoA/Disconnect như nhau.
- Tín hiệu CoA phải được **xác thực và bảo vệ**, tránh để đối tượng không được phép thay quyền/ngắt phiên.
- Không coi “đã gửi Disconnect” là đủ: cần xác nhận **phiên thực tế đã kết thúc**, các kết nối/token khác có cần thu hồi không.
- Với ứng dụng phía sau VPN, **thu hồi VPN** không tự hủy tất cả web sessions đã cấp trước đó.

## 12. Những đường vòng MFA cần kiểm tra

| Đường truy cập thay thế | Rủi ro | Kiểm soát |
| --- | --- | --- |
| **Local account trên VPN/firewall** | Login không qua RADIUS/MFA | Hạn chế, quản lý riêng, chỉ dùng khẩn cấp có kiểm soát |
| **VPN protocol hoặc client cũ** | Dùng phương thức xác thực yếu không đi qua policy mới | Tắt/giới hạn luồng legacy, kiểm thử mọi client |
| **Portal quản trị trực tiếp** | Cổng web có đăng nhập riêng bỏ qua IdP | Bắt cùng assurance và phân quyền thích hợp |
| **Quản lý qua SSH/console** | Kênh admin không dùng cùng RADIUS policy | Áp xác thực/authorization phù hợp và bảo vệ thiết bị |
| **Fallback khi RADIUS timeout** | Tự `Accept` hoặc password-only | Fail-safe, fallback rõ ràng được phê duyệt |
| **Guest/contractor VLAN** | Tài khoản ít quyền nhưng có đường tới tài nguyên nhạy cảm | Phân đoạn mạng, kiểm tra tài nguyên sau NAS |
| **Recovery/reset MFA** | Thay yếu tố bằng email/SMS yếu | Quy trình recovery tương xứng, step-up, audit |
| **RADIUS proxy sai realm/route** | Yêu cầu không đi qua MFA verifier | Kiểm soát routing, allowlist clients, theo dõi kết quả |
| **Phiên VPN cũ sau khi tài khoản bị khóa** | Có thể tiếp tục truy cập | Session revocation, timeout, CoA/Disconnect khi có |

**Kiểm soát ở gateway là cần thiết nhưng không đủ cho mọi tài nguyên.** Ứng dụng nhạy cảm sau VPN vẫn cần xác thực/ủy quyền và step-up theo chính sách riêng; VPN không tự thay thế kiểm soát ở lớp ứng dụng.

## 13. Quy trình đăng ký yếu tố và khôi phục cho người dùng VPN

Nếu chỉ thêm bước MFA vào VPN mà không chuẩn bị **enrollment/recovery**, tổ chức sẽ phải tìm cách tắt chính sách khi người dùng đổi điện thoại hoặc mất khóa.

### 13.1. Đăng ký ban đầu

1. Xác định **tài khoản thuộc directory/IdP nào**, đã được cấp quyền sử dụng VPN chưa.
2. Xác minh người được quyền đăng ký yếu tố theo quy trình onboarding.
3. Ràng buộc authenticator mới với **đúng tài khoản** và xác minh quyền kiểm soát bằng chứng phù hợp.
4. Áp chính sách nhóm: người dùng phổ thông, quản trị, đối tác có thể có **assurance floor** khác nhau.
5. Kiểm thử đăng nhập VPN đầu tiên khi MFA đã hoạt động, không mở quyền rộng cho người chưa hoàn tất enrollment.
6. Chuẩn bị authenticator dự phòng hoặc recovery codes/quy trình hỗ trợ phù hợp.
7. Thông báo đăng ký và lưu audit không chứa OTP, seed hoặc private key.

### 13.2. Đổi điện thoại và mất khóa

- **Còn authenticator cũ:** reauthenticate với yếu tố hiện hữu → thêm/kiểm tra yếu tố mới → thu hồi yếu tố cũ → kiểm tra phiên đang dùng.
- **Mất một yếu tố nhưng còn dự phòng:** dùng phương thức dự phòng được phê duyệt, thu hồi phương thức bị mất và đăng ký thay thế.
- **Mất toàn bộ:** dùng quy trình account recovery có thẩm quyền, không chỉ dựa vào lời khai qua help desk hoặc biết tên tài khoản/số nhân viên.

**Quan trọng:** VPN có thể không cho người dùng truy cập hệ thống đăng ký MFA nếu họ chưa vượt MFA — tình huống “con gà và quả trứng”. Cần cung cấp **cổng enrollment/recovery giới hạn, được bảo vệ độc lập**, chỉ mở đúng chức năng thiết lập lại, không tự cấp VPN đầy đủ.

### 13.3. Help desk và ngoại lệ

Người hỗ trợ cần:

- Quy trình xác minh người yêu cầu thay phương thức, không dùng thông tin dễ tra cứu làm bằng chứng duy nhất.
- Quyền theo vai trò, phê duyệt bổ sung cho tài khoản nhạy cảm, hạn dùng cho ngoại lệ.
- Audit actor, thời điểm, phương thức thay đổi, liên kết phiên và lý do.
- Cảnh báo chủ tài khoản qua kênh đã đăng ký đáng tin.
- Cơ chế thu hồi phiên/tokens/credential nghi ngờ sau sự cố.

Một **kênh recovery yếu** có thể đánh bại lợi ích của VPN dùng MFA mạnh ở luồng chính.

## 14. Ba thiết kế tình huống để so sánh

### Tình huống A — VPN legacy chỉ có ô mật khẩu

**Hiện trạng:** NAS hỗ trợ RADIUS password-only, không có giao diện challenge bước hai. Tổ chức muốn thêm MFA.

**Hướng đánh giá:** Có thể dùng MFA bridge với push ngoài băng nếu thiết bị hỗ trợ chờ và policy bảo đảm `Accept` chỉ sau approval hợp lệ. Phải kiểm tra timeout, request gửi lại, MFA fatigue, trạng thái khi backend lỗi và đường fallback. Nếu có điều kiện, cân nhắc nâng cấp gateway để dùng SSO/phương thức chống phishing.

**Không nên:** cấu hình “nếu push timeout thì cho vào” hoặc chấp nhận một push approval không gắn với login attempt.

### Tình huống B — VPN hỗ trợ web SSO

**Hiện trạng:** VPN redirect tới IdP qua SAML/OIDC, người dùng dùng passkey đã đăng ký.

**Hướng đánh giá:** IdP kiểm tra WebAuthn/UV theo policy, VPN/SP/RP kiểm tra chữ ký assertion/token, issuer, audience, subject, thời hạn, request binding và ngữ cảnh assurance. Có chính sách session lifetime và logout/revocation phù hợp.

**Không nên:** coi việc redirect thành công hoặc nhận SSO token bất kỳ là đủ, bỏ kiểm tra mức assurance thực tế.

### Tình huống C — Quản trị viên vào mạng qua 802.1X với chứng chỉ thiết bị

**Hiện trạng:** Máy tính quản lý có client certificate; sau khi vào mạng nội bộ có đường tới hệ thống quản trị.

**Hướng đánh giá:** Chứng chỉ có thể xác thực **thiết bị**. Cần phân biệt với **người dùng đang vận hành**; áp user MFA/phishing-resistant authentication hoặc step-up ở cổng/hệ thống quản trị theo assurance yêu cầu. Phân đoạn mạng và quyền tối thiểu.

**Không nên:** coi “một máy có certificate tin cậy” là bằng chứng rằng mọi người sử dụng máy đều đã xác thực đa yếu tố.

## 15. Checklist thiết kế triển khai

### 15.1. Trước khi chọn giải pháp

- [ ] Liệt kê tất cả NAS/VPN/portal, client types, firmware và giao thức xác thực hiện có.
- [ ] Xác định phương thức thực tế: PAP, CHAP/MS-CHAPv2, EAP, SAML/OIDC; khả năng xử lý `Access-Challenge`.
- [ ] Vẽ luồng danh tính, realm routing, RADIUS proxy, MFA backend và nguồn quyết định cuối.
- [ ] Định nghĩa **assurance và quyền tối thiểu** cho từng nhóm VPN/tài nguyên.
- [ ] Kiểm tra các local accounts, break-glass, recovery và fallback đang tồn tại.

### 15.2. Trong cấu hình và tích hợp

- [ ] `Access-Accept` chỉ sau **MFA verified + authorization** đủ điều kiện.
- [ ] Các gói gửi lại/polling không tạo duplicate push hoặc tiêu thụ OTP hai lần.
- [ ] OTP có single-use, rate limit và đúng binding tài khoản/login attempt.
- [ ] Tất cả links NAS–RADIUS–backend được bảo vệ và xác thực phù hợp.
- [ ] NAS thực thi chính xác thuộc tính quyền mạng/truy cập đã được phê duyệt.
- [ ] Timeouts, failover, retry và tình trạng MFA backend lỗi có chính sách an toàn.
- [ ] Phiên, accounting, logout và thu hồi credential được xem là những vòng đời riêng.

### 15.3. Trước khi bật cho người dùng thực

- [ ] Pilot với nhiều loại client/OS, mạng yếu, đổi thiết bị và tình huống mất authenticator.
- [ ] Đào tạo người dùng **chỉ phê duyệt push do mình chủ động khởi tạo**.
- [ ] Có enrollment/recovery an toàn khi chưa kết nối được VPN.
- [ ] Có giám sát login thành công/thất bại, push spam, rate limit, lockout, timeout, failover.
- [ ] Có runbook rollback **không hạ bảo vệ** và quy trình break-glass được duyệt.
- [ ] Kiểm thử lại tất cả đường truy cập sau thay đổi policy hoặc firmware.

## 16. Ma trận kiểm thử tích hợp trong môi trường được phép

Chỉ thực hiện trên **lab/staging, tài khoản test và thiết bị được cho phép**, không spam người dùng thật, gửi SMS hàng loạt hoặc làm mất kết nối production.

| Mã | Tình huống | Kết quả mong đợi |
| --- | --- | --- |
| **A1** | Mật khẩu sai, yếu tố MFA chưa bắt đầu | `Access-Reject`; không spam push |
| **A2** | Mật khẩu đúng, MFA thành công đúng login attempt | `Access-Accept` và chỉ cấp quyền phù hợp |
| **A3** | Mật khẩu đúng, người dùng từ chối push | `Access-Reject` / không mở VPN |
| **A4** | Push chưa phản hồi nhưng RADIUS timeout | Không có `Accept` do timeout |
| **A5** | Push được chấp thuận **sau khi login attempt đã hết hạn** | Approval cũ không mở phiên VPN mới |
| **A6** | OTP đúng nhưng đã tiêu thụ trước | Không chấp nhận lại ở phiên khác |
| **A7** | Hai RADIUS requests gửi lại cho cùng login attempt | Không tạo hai push/phiên trái phép |
| **A8** | Client/NAS không hỗ trợ `Access-Challenge` | Từ chối hoặc dùng luồng đã được thiết kế, không tự bỏ MFA |
| **A9** | Khác biệt PAP vs CHAP/MS-CHAPv2 trên gateway test | Chỉ bật tích hợp mà toàn chuỗi thực sự hỗ trợ |
| **A10** | EAP client dùng chứng chỉ thiết bị | Đánh giá device auth tách khỏi user MFA, không gắn nhãn sai |
| **P1** | User thuộc nhóm thường, group policy hợp lệ | Cấp đúng VLAN/nhóm/quyền hạn |
| **P2** | User chưa đạt assurance yêu cầu admin VPN | Không được vào nhóm đặc quyền dù primary auth đúng |
| **P3** | Truy cập qua local account/portal/legacy client | Không có đường bypass không được duyệt |
| **F1** | MFA backend không sẵn sàng | Fail-safe, không tự password-only `Accept` |
| **F2** | RADIUS primary lỗi, failover sang secondary | Kết quả đúng, trạng thái MFA/OTP nhất quán |
| **F3** | NAS gửi lại request trong khi backend chậm | Một lần xác thực logic, không tràn push |
| **F4** | Shared secret/certificate/client identity sai | RADIUS từ chối hoặc không tin yêu cầu |
| **F5** | Proxy làm sai `State` hoặc routing realm | Không cho xác thực/ủy quyền sai ngữ cảnh |
| **S1** | Phiên VPN đang hoạt động, credential bị thu hồi | Thực thi chính sách ngắt phiên/re-auth; không chỉ xóa khỏi UI |
| **S2** | CoA/Disconnect được gửi tới NAS test | Chỉ lệnh hợp lệ được thực thi; xác minh phiên thực đã đổi/ngắt |
| **S3** | Có Accounting-Start/Stop | Ghi nhận đúng phiên nhưng không dùng accounting làm chứng cứ MFA |
| **R1** | Mất thiết bị, dùng recovery được duyệt | Chỉ cấp quyền enrollment/recovery cần thiết, không tự mở VPN rộng |
| **R2** | Người dùng gửi nhiều push liên tiếp | Rate limit/giám sát MFA fatigue; không ép nạn nhân phê duyệt |
| **R3** | Thay yếu tố qua API/cổng hỗ trợ | Cần reauthentication/approval theo policy, audit và thông báo |

### 16.1. Bằng chứng cần lưu

Không chỉ xem thông báo “VPN connected”. Mỗi ca cần có:

- Kết quả **RADIUS Access-Accept/Reject/Challenge** và mã request có thể đối chiếu an toàn.
- Trạng thái **primary auth, MFA challenge, approval, timeouts** và policy version.
- Định danh **NAS, nguồn xác minh, realm** và nhóm/quyền thực tế được cấp.
- Kết quả session/accounting và hành vi sau thu hồi.
- Thời gian/latency để kiểm tra retry, HA, xử lý bất đồng bộ.

Không đưa **mật khẩu, OTP, seed, QR provisioning, private key, shared secret RADIUS, session cookie hay refresh token** vào log hoặc tài liệu chia sẻ. Với thông tin người dùng, dùng mã tham chiếu cần thiết và thời hạn lưu phù hợp.

## 17. Khắc phục sự cố theo triệu chứng

| Triệu chứng | Kiểm tra trước | Không nên làm |
| --- | --- | --- |
| Mật khẩu đúng nhưng VPN từ chối | Policy group, phương thức RADIUS, IdP mapping, MFA result, timeout | Tắt MFA để thử trên production |
| Push đến nhiều lần cho một login | RADIUS retransmission, timeout, idempotency, pending challenges | Tăng số push vô hạn |
| Người dùng chấp thuận nhưng VPN timeout | Timeout của NAS/proxy/MFA, challenge expiry, request binding | Cấu hình accept dù MFA chưa được xác minh |
| Không hiển thị ô OTP thứ hai | Khả năng `Access-Challenge` của client/NAS, kiểu PAP/CHAP | Tự nối OTP vào password mà không kiểm thử |
| Người dùng nhận `Access-Accept` nhưng vào sai VLAN/nhóm | RADIUS attributes, NAS authorization, policy, realm | Tin rằng `Accept` bảo đảm phân quyền đúng |
| User đã bị khóa ở IdP vẫn giữ VPN | Session lifetime, Disconnect/CoA, đồng bộ revocation | Giả định khóa tài khoản tự ngắt VPN ngay |
| Một node failover làm OTP dùng lại được | Kho trạng thái MFA, cơ chế replication, reuse detection | Chỉ dựa vào bộ nhớ của từng node |
| Thiết bị EAP-TLS vào được mạng nhưng app vẫn đòi MFA | Device certificate vs user authentication, policy của ứng dụng | Xem yêu cầu MFA ứng dụng là lỗi cấu hình |
| Nhiều cảnh báo `invalid Message-Authenticator`/client | Keys/chứng chỉ, RADIUS security config, proxy attributes | Bỏ kiểm tra toàn vẹn để “thông mạng” |

### 17.1. Quy trình điều tra

1. Xác định **đúng người dùng test, NAS, loại client, thời điểm, realm và login attempt**.
2. Kiểm tra loại RADIUS auth và **đường đi thực** qua proxies.
3. Đối chiếu primary verifier, MFA verifier, request binding và policy.
4. Kiểm tra `Accept/Reject/Challenge`, timeouts, retries và quyền mạng sau kết nối.
5. Nếu liên quan phiên cũ, đối chiếu accounting, session table và cơ chế revocation.
6. Chỉ thay đổi cấu hình trong phạm vi được phép, kiểm thử hồi quy cả **các đường bypass**.

Khi nghi tài khoản đã bị chiếm, cần **thu hồi phiên và authenticator liên quan**, điều tra quyền đã dùng, không chỉ đặt lại mật khẩu.

## 18. Bài tập tình huống

### Bài tập 1 — “MFA đang đợi” nhưng VPN đã mở

Gateway trả thông báo đã kết nối ngay khi password hợp lệ, sau đó mới có push trên điện thoại. Hãy chỉ ra lỗi ranh giới tin cậy và cách bố trí `Access-Accept` đúng.

### Bài tập 2 — Một ô mật khẩu, ba kiểu giao thức

VPN client chỉ có username/password; NAS có thể cấu hình PAP hoặc MS-CHAPv2. Một nhà cung cấp yêu cầu “nối mã OTP vào mật khẩu”. Hãy nêu ít nhất bốn câu hỏi kiểm thử tương thích và bảo mật trước khi chấp nhận giải pháp.

### Bài tập 3 — Push timeout và gửi lại

NAS timeout sau 15 giây; người dùng thường phản hồi sau 20 giây. Một lần kết nối gây ra ba thông báo push. Hãy thiết kế trạng thái challenge, retry, timeout tổng và quyết định khi approval đến trễ.

### Bài tập 4 — Hai RADIUS nodes, một mã TOTP

Trong lab, NAS gửi lại yêu cầu sang node dự phòng. Cả hai nodes dùng cùng seed nhưng lưu trạng thái tiêu thụ TOTP riêng, đều trả `Access-Accept`. Hãy chỉ ra lỗi single-use và cách giữ nguồn trạng thái có thẩm quyền.

### Bài tập 5 — VPN dùng chứng chỉ máy

Một laptop doanh nghiệp xác thực EAP-TLS bằng client certificate rồi vào mạng. Quản trị viên kết luận “đã có MFA vì dùng chứng chỉ”. Hãy phân biệt device authentication và user authentication, đề xuất bảo vệ cho thao tác quản trị nhạy cảm.

### Bài tập 6 — RADIUS proxy và realm routing

Một số tài khoản có domain suffix được định tuyến qua proxy A có MFA; suffix khác đi tới server B chỉ kiểm mật khẩu. Hãy xác định đường bypass, cách chuẩn hóa chính sách và bằng chứng kiểm thử cần thu.

### Bài tập 7 — Fail-open khi backend lỗi

Khi MFA service không phản hồi, firewall sử dụng local password-only fallback cho nhân viên. Phân tích rủi ro, đưa ra chính sách fail-safe và thiết kế break-glass có giới hạn.

### Bài tập 8 — Thu hồi tài khoản nhưng VPN vẫn còn

IdP thu hồi tài khoản, nhưng phiên VPN cũ không ngắt, và người dùng vẫn truy cập tài nguyên. Hãy giải thích vì sao việc thu hồi credential không tự chấm dứt phiên; đề xuất kiểm tra NAS session, accounting, CoA/Disconnect và quyền ứng dụng.

### Câu hỏi tự đánh giá

1. NAS là gì, và vì sao NAS được gọi là RADIUS client?
2. Phân biệt Authentication, Authorization và Accounting.
3. `Access-Accept` có tự xác nhận người dùng đã đạt AAL2 không?
4. `Access-Challenge` và `State` hỗ trợ gì trong một luồng nhiều bước?
5. Vì sao không phải client VPN nào cũng nhập được OTP trong bước hai?
6. Tại sao cơ chế ghép password + OTP có vấn đề với một số luồng CHAP/MS-CHAPv2?
7. Mật khẩu + push có tự chống phishing không?
8. Vì sao RADIUS server trả `Accept` khi push còn `PENDING` là lỗi?
9. Chống duplicate push khi NAS retransmit cần quản lý điều gì?
10. Khác nhau giữa chứng chỉ thiết bị và MFA của người dùng?
11. Fail-closed có đồng nghĩa luôn ngắt mọi phiên hiện hữu không?
12. Vì sao thu hồi authenticator không tự thu hồi tất cả phiên VPN/RP?

## 19. Gợi ý đáp án và tiêu chí đánh giá

**Bài 1:** `Access-Accept` đã mở quyền khi MFA chưa hoàn tất. Thiết kế đúng đợi verifier xác minh **đúng yếu tố, đúng tài khoản, đúng login attempt** rồi mới gửi quyết định allow; nếu từ chối/timeout thì không cấp quyền.

**Bài 2:** Kiểm tra kiểu RADIUS thật, khả năng proxy nhìn thấy chuỗi cần tách, độ dài/định dạng hỗ trợ, bảo vệ credentials, xử lý mã sai, chống replay, timeout và phương thức recovery. Không coi `password+OTP` là tính năng chung của giao thức.

**Bài 3:** Một logical login attempt chỉ tạo số push được policy cho phép; request gửi lại phải gắn với challenge đang chờ, hết hạn tổng và idempotency. Approval đến sau khi attempt hết hạn không được mở phiên mới.

**Bài 4:** Hai nodes độc lập cùng chấp nhận một OTP vi phạm single-use. Cần trạng thái tiêu thụ nguyên tử, dùng chung có mức nhất quán/độ bền phù hợp trước khi gửi `Accept`.

**Bài 5:** Certificate có thể chứng minh thiết bị giữ khóa. Muốn nói người dùng đã MFA phải có bằng chứng người dùng và yếu tố độc lập hoặc authenticator đa yếu tố được kiểm tra đúng. Giữ phân đoạn mạng và step-up ở ứng dụng quản trị.

**Bài 6:** Realm route B cấp cùng quyền mà bỏ MFA là đường bypass. Cần chính sách nhất quán tại mọi đường, kiểm tra deny/allow thực tế và log theo NAS, realm, backend, factor.

**Bài 7:** Fallback password-only tạo lối truy cập yếu khi backend bị lỗi. Fail-safe cho truy cập mới; break-glass phải có phạm vi, thời hạn, giám sát và kiểm soát riêng được phê duyệt.

**Bài 8:** Credential phục vụ **xác thực lúc đăng nhập**; phiên VPN đã được NAS cấp trước đó là đối tượng riêng. Cần chính sách timeout, thu hồi hoặc disconnect có xác nhận, accounting để đối chiếu; các ứng dụng vẫn có thể giữ web session riêng.

**Tiêu chí một bài làm đạt yêu cầu:** phải xác định **điểm thực thi quyền ở NAS**, nguồn quyết định MFA đáng tin, **phương thức/giao thức thực tế**, cách xử lý timeout/retry/HA, trạng thái phiên sau `Accept` và cách chặn **đường đăng nhập yếu hơn**. Không chỉ nêu “cài một RADIUS MFA plugin” mà bỏ qua toàn bộ các điều kiện trên.

## 20. Tổng kết

Tích hợp MFA vào **VPN, cổng truy cập và hệ thống RADIUS** là bài toán kết nối **xác thực người dùng, ủy quyền truy cập và quản trị phiên** qua nhiều thành phần. RADIUS truyền quyết định AAA, còn MFA phải được verifier kiểm tra thực sự. **`Access-Accept` chỉ nên mở quyền khi chính sách yêu cầu đã được đáp ứng**, không phải khi mới gửi OTP/push hoặc sau khi kiểm tra duy nhất mật khẩu.

Chọn giải pháp dựa trên khả năng **PAP/CHAP/EAP, RADIUS challenge, push, SAML/OIDC và IdP** của thiết bị. Bảo vệ đường RADIUS, shared secrets/chứng chỉ, realm routing, trạng thái chống replay, retry/timeout và failover. Khi IdP hoặc MFA service lỗi, không được tự hạ sang một đường đăng nhập yếu mà không có chính sách được phê duyệt. Sau đăng nhập, **Accounting, session lifetime, CoA/Disconnect và authorization tại ứng dụng** vẫn cần được quản lý độc lập.

Hệ thống đáng tin không chỉ có màn hình MFA: nó giữ được chuỗi **đúng danh tính → đúng yếu tố và mức bảo đảm → đúng quyết định tại NAS → đúng quyền mạng → đúng vòng đời phiên và thu hồi**.

### Tài liệu tham khảo

- [RFC 2865 — Remote Authentication Dial In User Service (RADIUS)](https://www.rfc-editor.org/rfc/rfc2865): `Access-Request`, `Access-Accept`, `Access-Reject`, `Access-Challenge`, `State` và thuộc tính RADIUS.
- [RFC 2866 — RADIUS Accounting](https://www.rfc-editor.org/rfc/rfc2866): Accounting-Request/Response và vòng đời ghi nhận sử dụng.
- [RFC 2869 — RADIUS Extensions](https://www.rfc-editor.org/rfc/rfc2869): mở rộng, thuộc tính `Message-Authenticator` và các thành phần liên quan.
- [RFC 3579 — RADIUS Support for EAP](https://www.rfc-editor.org/rfc/rfc3579): cách chở EAP trong RADIUS, `EAP-Message` và kiểm tra liên quan.
- [RFC 6614 — Transport Layer Security (TLS) Encryption for RADIUS](https://www.rfc-editor.org/rfc/rfc6614): RADIUS over TLS và bảo vệ liên kết.
- [RFC 5176 — Dynamic Authorization Extensions to RADIUS](https://www.rfc-editor.org/rfc/rfc5176): CoA và Disconnect.
- [RFC 6238 — TOTP](https://www.rfc-editor.org/rfc/rfc6238): mã theo thời gian, xác minh và yêu cầu không chấp nhận lại mã đã sử dụng.
- [NIST SP 800-63B-4 — Authentication and Authenticator Management](https://pages.nist.gov/800-63-4/sp800-63b.html): MFA, phishing resistance, authenticator, session và mức bảo đảm.
- [NIST SP 800-63B-4 — Authentication Assurance Levels](https://pages.nist.gov/800-63-4/sp800-63b/aal/): các yêu cầu AAL theo loại xác thực.
- [NIST SP 800-63C-4 — Federation and Assertions](https://pages.nist.gov/800-63-4/sp800-63c.html): mô hình IdP/RP và assurance trong liên kết định danh.
- [OWASP — Multifactor Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html): lựa chọn MFA, push fatigue, fallback và recovery.
- [OWASP — Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html): quản trị xác thực, giới hạn thử và xác thực lại.
- [OWASP — Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html): vòng đời phiên, timeout và revocation.
