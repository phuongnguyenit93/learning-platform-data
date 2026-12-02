# Trạng thái chưa xác thực, xác thực một phần và hoàn tất MFA

## 1. Vì sao phải quản lý trạng thái xác thực một cách tường minh?

Một dịch vụ có thể kiểm tra mật khẩu đúng, gửi thông báo xác thực đến điện thoại rồi chuyển người dùng sang trang nhập mã. Nếu ngay sau bước mật khẩu hệ thống đã cấp **session có quyền đầy đủ**, kẻ tấn công chỉ cần biết mật khẩu là có thể truy cập API, bỏ qua màn hình MFA hoặc tải dữ liệu trước khi người dùng nhập mã. Giao diện vẫn hiển thị *đang chờ xác thực*, nhưng **máy chủ đã coi người dùng như đăng nhập xong**.

Vì thế, MFA không chỉ là thêm một ô OTP hoặc nút Approve vào màn hình đăng nhập. Nó là **quy tắc chuyển trạng thái đáng tin cậy** giữa những mức xác thực khác nhau, được kiểm tra ở phía dịch vụ trên **mọi yêu cầu**.

Trong chương **Thiết kế luồng xác thực an toàn**, bài này tập trung vào ba trạng thái:

1. **Chưa xác thực** (*unauthenticated*): chưa có bằng chứng đủ tin cậy để cấp phiên người dùng.
2. **Xác thực một phần** (*partially authenticated / MFA pending*): một bước đã thành công, nhưng chính sách yêu cầu thêm bằng chứng; **chưa được hưởng quyền của phiên đã hoàn tất MFA**.
3. **Hoàn tất MFA** (*MFA-complete / authenticated at a required assurance level*): verifier đã xác minh **đúng tập yếu tố/giao thức được yêu cầu**, cấp phiên tương ứng với mức bảo đảm được xác nhận.

Bài học thuộc kiến thức **an ninh xác thực đa yếu tố nói chung**, không phụ thuộc ngôn ngữ lập trình, framework hoặc nhà cung cấp cụ thể. Sau bài, người học có thể thiết kế máy trạng thái, nêu điều kiện chuyển tiếp, bảo vệ session/challenge, phát hiện MFA bypass và lập kiểm thử âm tính cho từng đường truy cập.

## 2. Ba trạng thái chính và các quyền tương ứng

| Trạng thái | Điều đã được chứng minh | Hệ thống **được phép** làm | Hệ thống **chưa được phép** làm |
|---|---|---|---|
| **Chưa xác thực (`ANON`)** | Chưa chứng minh quyền kiểm soát tài khoản theo chính sách | Hiển thị đăng nhập, thông tin công khai, bắt đầu một giao dịch xác thực có giới hạn | Đọc hồ sơ riêng, cấp access token có quyền người dùng, gọi API bảo vệ |
| **Một phần (`MFA_PENDING`)** | Bước đầu thành công, ví dụ mật khẩu hợp lệ; chưa đủ mức xác thực đích | Chỉ cho phép xem/chọn phương thức MFA đã được đăng ký ở phạm vi tối thiểu, gửi/nhập thử thách, hủy hoặc xử lý lỗi | Vào dashboard riêng, truy cập dữ liệu, thay MFA, cập nhật email, lấy refresh token đủ quyền, thực thi nghiệp vụ |
| **Hoàn tất (`AUTHENTICATED`)** | Các yêu cầu xác thực cần thiết cho phiên đã được verifier kiểm tra thành công | Tạo phiên có mức bảo đảm cụ thể, truy cập tài nguyên **nếu được phân quyền** | Không tự được làm mọi việc; hành động nhạy cảm có thể yêu cầu xác thực lại hoặc step-up |

Tên trạng thái chỉ là **mô hình thiết kế**. Một triển khai có thể dùng tên khác hoặc có thêm trạng thái như `RECOVERY_PENDING`, `STEP_UP_PENDING`, `LOCKED`, `EXPIRED`. Không được suy rằng một trạng thái trung gian có quyền cao chỉ vì nó chứa `user_id` hoặc vì bước mật khẩu đã thành công.

**Phân biệt authentication với authorization:** `AUTHENTICATED` chứng minh người dùng đã xác thực ở mức nhất định; quyền xem dữ liệu, đổi cấu hình hay cấp quyền admin vẫn phải được kiểm tra **riêng**.

### 2.1. Mô hình chuyển trạng thái cơ bản

```mermaid
stateDiagram-v2
    [*] --> ANON
    ANON --> MFA_PENDING: Bước đầu thành công, cần MFA bổ sung
    ANON --> AUTHENTICATED: Authenticator đa yếu tố đủ mức trong một lần
    MFA_PENDING --> AUTHENTICATED: Thử thách thứ hai hợp lệ, chưa dùng, đúng phiên
    MFA_PENDING --> ANON: Hết hạn / hủy / quá lượt thử / đổi tài khoản
    AUTHENTICATED --> ANON: Logout / hết phiên / thu hồi
    AUTHENTICATED --> STEP_UP_PENDING: Hành động cần mức cao hơn hoặc xác thực lại
    STEP_UP_PENDING --> AUTHENTICATED: Step-up đạt yêu cầu cho hành động cụ thể
    STEP_UP_PENDING --> AUTHENTICATED: Hủy / hết hạn - giữ nguyên mức cũ nếu policy cho phép
```

Trong nhánh cuối, **hủy step-up không được nâng AAL**; phiên có thể trở lại mức cũ cho các tác vụ vốn được phép ở mức đó. Nếu phát hiện rủi ro cao hoặc phiên đã hết hạn, chính sách có thể **thu hồi toàn bộ phiên** thay vì quay lại.

### 2.2. Không phải MFA nào cũng đi qua `MFA_PENDING`

Mật khẩu rồi TOTP thường có hai bước. Ngược lại, một **multi-factor cryptographic authenticator** phù hợp, ví dụ WebAuthn với user verification đáp ứng chính sách, có thể hoàn thành bằng **một nghi thức xác thực**. Khi verifier đã kiểm tra đầy đủ challenge, origin/RP ID, chữ ký, yêu cầu user verification và các thuộc tính liên quan, hệ thống có thể chuyển từ `ANON` sang `AUTHENTICATED` trực tiếp. **Hai màn hình không phải điều kiện của hai yếu tố.**

## 3. Những dữ liệu cần lưu phía máy chủ cho trạng thái trung gian

Trạng thái `MFA_PENDING` cần đủ thông tin để xác minh thử thách nhưng **không trở thành phiên đăng nhập có quyền đầy đủ**. Một bản ghi tạm minh họa:

| Trường logic | Mục đích | Quy tắc an toàn |
|---|---|---|
| `login_attempt_id` | Định danh ngẫu nhiên một giao dịch đăng nhập | Khó đoán, không chứa username/secret trong giá trị, có hạn |
| `account_ref` | Liên hệ đến tài khoản đang xác thực | Chỉ đọc ở phía server; không tin account ID do client thay đổi |
| `completed_evidence` | Ghi bước nào đã qua, ví dụ mật khẩu | Chỉ verifier cập nhật sau khi kiểm tra thật, không nhận một cờ client |
| `required_assurance` | Mức/loại xác thực đích theo policy | Xác định ở server từ vai trò và giao dịch, không hạ theo lựa chọn UI |
| `challenge_id` / `authenticator_ref` | Gắn thử thách với **đúng authenticator, phiên và tài khoản** | Không cho tráo challenge giữa hai người hoặc hai tab |
| `created_at`, `expires_at` | Ngăn duy trì trạng thái nửa đăng nhập vô hạn | TTL ngắn, hết hạn thì vô hiệu hóa; thời lượng do threat model quyết định |
| `attempt_count` / trạng thái `consumed` | Chống đoán mã, replay và race | Giới hạn thử và cập nhật trạng thái một cách nhất quán, nguyên tử |

Đây là **schema khái niệm**, không phải chuẩn trường bắt buộc của NIST. Không lưu mật khẩu plaintext trong trạng thái tạm. OTP, secret TOTP, recovery code và token phiên đầy đủ không nên xuất hiện trong log hay trong URL chuyển hướng.

Nếu cần nhận diện người đang đăng nhập để hiển thị lựa chọn MFA, phải giữ thông tin ở mức **tối thiểu cần thiết**. Việc biết tên tài khoản tồn tại hoặc danh sách phương thức MFA có thể hữu ích cho kẻ tấn công; hạn chế lộ dữ liệu và bảo vệ chống dò tài khoản.

## 4. Luồng chuẩn: mật khẩu → thử thách MFA → phiên hoàn tất

```mermaid
sequenceDiagram
    participant U as Người dùng
    participant B as Trình duyệt/ứng dụng
    participant V as Verifier/dịch vụ
    participant A as Authenticator đã đăng ký
    U->>B: Nhập mật khẩu trên dịch vụ tin cậy
    B->>V: Bắt đầu đăng nhập qua kênh bảo vệ
    V->>V: Kiểm tra mật khẩu, rate limit, chính sách
    V-->>B: Chỉ cấp giao dịch MFA_PENDING có hạn
    B-->>U: Hiển thị phương thức MFA phù hợp
    U->>A: Lấy OTP hoặc xác nhận thử thách hợp lệ
    A-->>U: Đáp án/chứng cứ xác thực
    U->>B: Gửi đáp án qua đúng phiên đang chờ
    B->>V: Đáp án và tham chiếu thử thách
    V->>V: Xác thực đúng tài khoản/phiên, đủ mức, chống replay
    V->>V: Tiêu thụ thử thách; tạo session mới đủ mức
    V-->>B: Session AUTHENTICATED với cookie/token bảo vệ
    B-->>U: Cho truy cập trong phạm vi được phân quyền
```

Thực tế với push hay WebAuthn, lời đáp có thể đến trực tiếp từ authenticator tới dịch vụ hoặc được trình duyệt chuyển bằng giao thức phù hợp; sơ đồ diễn tả **nguyên tắc tin cậy**, không áp một đường vận chuyển mã cho mọi công nghệ.

### 4.1. Bước 1: chỉ nâng thành `MFA_PENDING` sau khi xác minh bước đầu

- Kiểm tra mật khẩu theo cơ chế lưu trữ/hash an toàn; chống thử tự động và lỗi suy đoán tài khoản.
- Chọn chính sách MFA **ở server**, dựa trên tài khoản, quyền, yêu cầu giao dịch, thiết bị và các quy tắc được phê duyệt.
- Nếu cần yếu tố tiếp theo, cấp **ticket/giao dịch tạm có scope hạn chế** chứ **không** cấp full access token, refresh token hoặc cookie mang quyền của phiên hoàn tất.
- Gắn ticket vào đúng lần đăng nhập, bảo vệ khỏi sử dụng lại, giới hạn thời gian và số lần thử; không đưa kết quả `password_ok` vào một trường do browser tự điều khiển.

### 4.2. Bước 2: thử thách phải gắn với giao dịch cụ thể

Ví dụ TOTP đã gắn với tài khoản A không được chấp nhận để hoàn tất `MFA_PENDING` của tài khoản B. Thử thách push của một tab không thể làm hoàn tất phiên của tab khác nếu không có cơ chế liên kết và chính sách rõ ràng. Với WebAuthn, verifier phải kiểm tra challenge, chữ ký, RP ID/origin và user verification theo mức bảo đảm được yêu cầu.

Với OTP, cần chống **đoán mã** và **dùng lại mã đã chấp nhận** trong thời gian còn hiệu lực. Với push, cần chống gửi yêu cầu dồn dập, giới hạn thời hạn, liên kết phản hồi với đúng phiên; number matching có thể giảm phê duyệt nhầm nhưng **không tự trở thành chống phishing**.

### 4.3. Bước 3: chỉ phát hành phiên đầy đủ khi mọi điều kiện đều đạt

Khi verifier đã kiểm tra thành công, hệ thống phải **đánh dấu thử thách đã dùng và chuyển trạng thái theo thao tác đủ nhất quán** để hai yêu cầu song song không cùng hoàn tất một challenge. Sau đó mới phát hành session/token ứng với mức bảo đảm đã chứng minh, ghi thời điểm xác thực và áp dụng giới hạn phiên.

Nếu bước MFA sai hoặc hết hạn, giữ trạng thái `MFA_PENDING` chỉ trong ngưỡng thử hợp lệ; nếu quá hạn/quá lần thử thì kết thúc giao dịch và yêu cầu bắt đầu lại. **Mã sai không được khiến hệ thống tự động chuyển sang `AUTHENTICATED` hoặc một phương thức yếu hơn.**

## 5. Bề mặt truy cập theo từng trạng thái: kiểm soát ở mọi đường vào

| Chức năng/đường truy cập | `ANON` | `MFA_PENDING` | `AUTHENTICATED` |
|---|:---:|:---:|:---:|
| Nội dung công khai | Cho phép | Cho phép | Cho phép |
| Bắt đầu đăng nhập / nhập thông tin MFA | Theo quy tắc bước đầu | Chỉ giao dịch MFA đang chờ | Theo quy tắc xác thực lại |
| Đăng xuất/hủy giao dịch tạm | Không cần hoặc bỏ trạng thái tạm | **Cho phép**, vô hiệu hóa thử thách | Cho phép, thu hồi phiên |
| Xem hồ sơ/đơn hàng riêng | Không | **Không** | Có nếu được phân quyền |
| API dữ liệu, GraphQL, download, xuất file | Không | **Không** | Có nếu có quyền và đủ AAL |
| Thêm/xóa MFA hoặc đổi email recovery | Không | **Không** | Chỉ sau reauth/step-up tương ứng |
| Cấp/thu hồi quyền quản trị | Không | **Không** | Chỉ khi có quyền, AAL và phê duyệt theo chính sách |
| Phát hành access/refresh token đủ quyền | Không | **Không** | Chỉ theo chính sách phiên/token |

**Một trang hiển thị 'Vui lòng hoàn tất MFA' không chứng minh hệ thống an toàn.** Nếu API cho tải dữ liệu bằng pre-auth cookie, lỗi bypass vẫn tồn tại. Chính sách truy cập phải được áp dụng tại **máy chủ ở mọi endpoint**: web, mobile, API, WebSocket, GraphQL, RPC, file download, legacy route và tác vụ chạy nền có sử dụng danh tính người dùng.

Quy tắc nên là **mặc định từ chối**: một đường truy cập chỉ được miễn kiểm tra MFA nếu nó thuộc danh sách cho phép ngắn dành cho `ANON` hoặc `MFA_PENDING`. Không triển khai bằng cách liệt kê một vài đường nhạy cảm rồi mặc định cho tất cả những đường còn lại đi qua.

## 6. Pseudocode chính sách: không tin cờ `mfa=true` từ client

Sơ đồ dưới đây là **mã giả độc lập công nghệ**, dùng để mô tả cách ra quyết định ở phía dịch vụ. Nó không phải mã chạy trong một framework cụ thể.

```text
function authorize(request, resource, action):
    context = validate_and_load_server_session(request)

    if is_explicitly_public(resource, action):
        return ALLOW_PUBLIC

    if is_authentication_flow_endpoint(resource, action):
        return allow_only_expected_transition(context, request)

    if context == null or context.state != AUTHENTICATED:
        return DENY_UNAUTHENTICATED

    if session_expired_or_revoked(context):
        return DENY_AND_REAUTHENTICATE

    if not permission_allows(context.account, resource, action):
        return DENY_FORBIDDEN

    required = policy_for(context.account, resource, action)
    if context.verified_aal < required.aal:
        return REQUIRE_STEP_UP
    if last_authentication_too_old(context, required.max_age):
        return REQUIRE_REAUTHENTICATION
    if required.transaction_approval and not valid_bound_approval(request):
        return REQUIRE_TRANSACTION_APPROVAL

    return ALLOW
```

`verified_aal` phải được suy ra từ **sự kiện xác thực thực sự đã kiểm chứng**, không phải giá trị người dùng tự gửi. Mã giả dùng so sánh thứ tự AAL để giải thích ý tưởng; khi triển khai thật, còn phải kiểm tra **đặc tính bắt buộc** như chống phishing, loại authenticator và các ràng buộc của từng chính sách. Không được coi 'AAL cao hơn' là giấy phép bỏ qua kiểm tra quyền hoặc phê duyệt nội dung.

**Phân biệt 401 và 403:** một client chưa có phiên hợp lệ thường được yêu cầu đăng nhập/xác thực lại; một client đã xác thực nhưng **thiếu quyền** phải bị từ chối. Tên HTTP status cụ thể phụ thuộc giao thức và thiết kế API, nhưng **không được phản hồi thiếu quyền bằng cách nâng trạng thái xác thực rồi cấp quyền tự động**.

## 7. Session tạm, session đầy đủ và chống session fixation

Một ứng dụng có thể cần cookie tạm trước khi xác thực (để nhớ ngôn ngữ, CSRF token hoặc liên kết một giao dịch đăng nhập). Điều đó **không sai** nếu cookie đó không cấp quyền người dùng.

| Thành phần | Trạng thái/chức năng | Bảo vệ bắt buộc về mặt thiết kế |
|---|---|---|
| **Pre-auth/pending ticket** | Tham chiếu giao dịch chưa hoàn thành MFA | Scope tối thiểu, khó đoán, TTL ngắn, giới hạn thử, gắn phiên/tài khoản và có thể hủy |
| **Authenticated session** | Tạo sau khi đạt yêu cầu xác thực | Session secret ngẫu nhiên, kênh bảo vệ, có hạn và có cơ chế thu hồi |
| **Step-up event/session state** | Ghi nhận xác thực lại/higher assurance cho phiên hiện có | Mức và thời điểm xác thực được verifier cấp; không do client tự sửa |

Theo hướng dẫn OWASP về quản lý phiên, **đổi session ID khi mức đặc quyền thay đổi**, đặc biệt sau đăng nhập thành công, giúp chống **session fixation**. Cách an toàn là cấp **định danh phiên mới** khi chuyển từ pre-auth hoặc MFA-pending sang full session, vô hiệu hóa ticket/challenge cũ và không dùng lại token tạm làm token đủ quyền.

Với web cookie, cân nhắc `Secure`, `HttpOnly`, `SameSite` phù hợp, `Path`/`Domain` được giới hạn, TLS toàn tuyến và bảo vệ CSRF cho các thao tác thay đổi trạng thái. Ví dụ một cookie tên `__Host-session` phải thỏa các điều kiện prefix tương ứng (có `Secure`, `Path=/`, không có `Domain`). Các biện pháp này **giảm rủi ro** nhưng không làm cookie miễn nhiễm với mã độc trên thiết bị hoặc session theft.

**Không** cho phép session ID qua URL/query, không ghi cookie/token vào log, không để client tự nâng quyền bằng việc sửa local storage, JSON hoặc claim chưa được xác thực. Nếu dùng token tự chứa, việc kiểm chứng chữ ký, hạn dùng, audience, issuer và thu hồi/phân quyền còn hiệu lực là thiết yếu; không coi một token có trường `mfa=true` do người dùng tự tạo là có giá trị.

### 7.1. Vì sao cần tách cookie/ticket tạm khỏi quyền đầy đủ?

Giả sử cùng một cookie được dùng cả khi chỉ xác minh mật khẩu và sau khi hoàn tất MFA. Nếu middleware chỉ kiểm tra **cookie tồn tại**, route `/account/export` sẽ coi người dùng đã đăng nhập dù đang `MFA_PENDING`. Phân tách quyền theo **server-side session state** và cấp/rotate session sau hoàn tất giúp giảm nguy cơ này. Trạng thái ở client có thể dùng để hiển thị giao diện, **không phải nguồn quyết định cấp quyền**.

## 8. Hết hạn, thử sai, hủy và mở nhiều phiên cùng lúc

Một state machine an toàn phải định nghĩa cả **đường thất bại**:

| Sự kiện | Chuyển trạng thái phù hợp | Hành động kèm theo |
|---|---|---|
| Mật khẩu sai | Giữ `ANON` | Giới hạn thử, thông báo lỗi không tiết lộ quá nhiều |
| Mật khẩu đúng, cần MFA | `ANON` → `MFA_PENDING` | Tạo ticket tạm và challenge đủ điều kiện |
| OTP sai | Giữ `MFA_PENDING` nếu còn trong ngưỡng | Tăng bộ đếm thử, không cấp quyền, cảnh báo khi bất thường |
| OTP/challenge hết hạn | `MFA_PENDING` → `ANON` hoặc yêu cầu bắt đầu thử thách mới theo policy | Vô hiệu hóa challenge cũ, giới hạn gửi lại |
| MFA thành công | `MFA_PENDING` → `AUTHENTICATED` | Tiêu thụ challenge, tạo session mới, ghi AAL/thời điểm |
| Người dùng hủy | `MFA_PENDING` → `ANON` | Xóa ticket tạm và challenge; không giữ quyền |
| Người dùng đổi tài khoản giữa chừng | Hủy giao dịch cũ, bắt đầu từ `ANON` | Không tái dùng OTP/challenge/ticket của tài khoản trước |
| Logout | `AUTHENTICATED` → `ANON` | Thu hồi session/tokens theo cơ chế áp dụng |
| Phiên bị thu hồi/hết hạn | `AUTHENTICATED` → `ANON` | Không tiếp tục dùng phiên chỉ vì cookie còn lưu |

**Race condition:** một OTP có thể được gửi song song hai lần tới hai bản sao verifier. Nếu cả hai request đọc trạng thái `unused` trước khi một request cập nhật, cả hai có thể được chấp nhận. Việc kiểm tra và đánh dấu `consumed` phải đủ **nguyên tử/nhất quán**; challenge không được tái sử dụng để tạo thêm phiên mới.

**Nhiều tab/nhiều thiết bị:** mỗi lần đăng nhập có `attempt_id` và challenge gắn phiên, account và authenticator. Khi người dùng mở hai tab, hệ thống phải có chính sách rõ **cho phép hai giao dịch độc lập hoặc hủy giao dịch cũ**; không để OTP của tài khoản A nâng trạng thái phiên của tài khoản B. Khả năng dùng một OTP TOTP trong một khoảng thời gian không có nghĩa verifier được phép **chấp nhận lại OTP đã dùng**.

## 9. MFA ở mức phiên, không chỉ ở mức tài khoản

Một cờ `user.mfa_enabled = true` chỉ mô tả người dùng **đã đăng ký** MFA; nó không chứng minh rằng **lần đăng nhập hiện tại** đã hoàn tất MFA. Tương tự, `password_verified = true` chỉ là bằng chứng một bước, không được suy ra mức bảo đảm đầy đủ.

NIST **SP 800-63B-4 (2025)** quy định phiên **nên kế thừa các đặc tính AAL** từ sự kiện xác thực tạo ra nó, có thể được xem ở mức thấp hơn nhưng **không được xem ở mức AAL cao hơn** sự kiện xác thực thực tế. Vì vậy, server nên biết **authenticator nào đã được kiểm chứng, loại yếu tố, mức AAL đạt được và thời điểm xác thực** trước khi cấp quyền.

| Dữ liệu | Không đủ để quyết định | Bằng chứng cần có |
|---|---|---|
| `mfa_enabled` trên hồ sơ | Không chứng minh phiên hiện tại đã qua MFA | Sự kiện verifier đã kiểm chứng trên chính phiên |
| `mfa_method = totp` | Không chứng minh OTP đã hợp lệ hay chưa dùng | Kết quả kiểm tra TOTP + chống replay/gắn tài khoản |
| `trusted_device = true` ở trình duyệt | Có thể bị giả hoặc mất thiết bị | Cơ chế nhận diện/đánh giá theo chính sách, không thay yếu tố tùy tiện |
| JWT có `aal=2` | Không đủ nếu token giả/đã hết hạn/sai audience | Chữ ký và nguồn phát hành tin cậy, context xác thực đúng, hạn, thu hồi và quyền |

Khi chuyển từ đăng nhập thông thường sang hành động nhạy cảm, áp dụng **reauthentication** hoặc **step-up** theo thời điểm và yêu cầu của giao dịch. Nếu người dùng chỉ được AAL1 và thao tác cần AAL2, không thể chỉ thay trường `aal` trong session mà không thực hiện một sự kiện xác thực mới đáp ứng mức đích.

## 10. Step-up: xác thực lại nhưng không đánh mất ranh giới quyền

Ví dụ tài khoản đang ở phiên `AUTHENTICATED` đủ mức để xem danh sách hóa đơn. Khi người dùng muốn **đổi tài khoản nhận thanh toán**, dịch vụ yêu cầu xác thực lại bằng phương thức mạnh hơn và xác nhận đúng nội dung.

```mermaid
flowchart TD
  A[Phiên đã đăng nhập ở mức hiện có] --> B[Yêu cầu thao tác nhạy cảm]
  B --> C{Có quyền và đủ AAL/độ mới không?}
  C -->|Không có quyền| D[Từ chối - step-up không cấp quyền]
  C -->|Đủ| E[Kiểm tra phê duyệt nội dung nếu cần]
  C -->|Thiếu AAL hoặc quá cũ| F[STEP_UP_PENDING cho đúng giao dịch]
  F --> G{Xác thực bổ sung thành công?}
  G -->|Không| H[Không thực thi thao tác, giữ/hủy phiên cũ theo policy]
  G -->|Có| E
  E --> I{Nội dung giao dịch còn khớp và được phép?}
  I -->|Không| D
  I -->|Có| J[Thực thi và ghi audit]
```

**Step-up là chuyển trạng thái bảo đảm, không phải cơ chế cấp quyền.** Người dùng không được xem dữ liệu admin chỉ vì nhập đúng OTP sau khi đã bị từ chối do thiếu quyền. Đối với một hành động giá trị cao, kiểm tra phiên đủ mới, đúng AAL, đúng quyền và **ràng buộc phê duyệt với nội dung giao dịch**; nếu nội dung bị thay sau khi xác nhận, yêu cầu phê duyệt lại.

Một `STEP_UP_PENDING` mới có thể tồn tại **bên cạnh phiên ở mức cũ** cho những hành động được phép, nhưng tuyệt đối không tự nâng toàn phiên trước khi kiểm chứng. Khi giao dịch đang chờ bị hủy hoặc hết hạn, không hoàn tất hành động nhạy cảm. Với rủi ro đặc biệt cao, chính sách có thể buộc kết thúc toàn bộ phiên và xác thực lại từ đầu.

## 11. Đăng nhập liên kết (SSO) và token: đừng nhận sai mức MFA

Trong môi trường SSO, **IdP** thực hiện xác thực, còn ứng dụng tiếp nhận (**Relying Party — RP**) cần biết sự kiện xác thực có đạt yêu cầu của tài nguyên hay không. Không nên coi `SSO success` hoặc `email_verified` là bằng chứng đủ MFA.

Khi dùng giao thức liên kết phù hợp, RP phải xác minh assertion/token theo quy chuẩn, bao gồm **chữ ký/nguồn phát hành, audience, thời hạn, `state`/`nonce`/bảo vệ replay khi áp dụng và authentication context**. Ví dụ trong OpenID Connect, các trường như `acr`, `amr`, `auth_time` có thể truyền thông tin về xác thực, nhưng ý nghĩa của chúng **phải được thống nhất và ánh xạ theo chính sách**; không được tùy tiện coi chuỗi `amr=["mfa"]` do client gửi là chứng cứ AAL3.

Với OAuth/OIDC, **một access token có quyền API không đồng nghĩa ID token chứng minh MFA**, và một ID token cũng không phải lý do cho phép một hành động thiếu phân quyền. RP cần đảm bảo chỉ phát hành session đủ quyền sau khi có bằng chứng xác thực phù hợp, không để tài khoản liên kết mới hoặc login qua kênh cũ bỏ qua điều kiện MFA.

**SSO và session timeout:** phiên IdP và phiên RP có thể hết hạn khác nhau. Khi một hành động yêu cầu xác thực lại gần thời điểm thực hiện, RP phải có cơ chế yêu cầu/chứng minh **độ mới của sự kiện xác thực**, không chỉ điều hướng sang IdP rồi nhận về một assertion từ phiên SSO cũ mà không tái xác thực.

## 12. Recovery không phải bước 'hoàn tất MFA' tự động

Mất điện thoại hoặc khóa bảo mật có thể khiến một giao dịch `MFA_PENDING` không thể hoàn tất. Khi không còn authenticator đủ mức, người dùng cần **quy trình account recovery riêng**, không phải một nút **bỏ qua MFA** để đổi `MFA_PENDING` thành `AUTHENTICATED`.

| Đường đi | Cách xử lý đúng |
|---|---|
| Còn authenticator khác **đã đăng ký** và đủ mức | Dùng như một phương thức xác thực thay thế theo policy |
| Mất toàn bộ authenticator đủ mức | Bắt đầu quy trình recovery có xác minh phù hợp IAL/AAL, sau đó gắn lại authenticator |
| Đang nhập mã recovery | Theo quy trình recovery và trạng thái **`RECOVERY_PENDING`** riêng, không mặc nhiên xem là OTP MFA thường |
| Helpdesk muốn gỡ MFA | Xác minh quyền người hỗ trợ, người yêu cầu, sự kiện, phê duyệt/ghi audit; không chỉ tin email hoặc caller ID |
| Phát hiện đăng ký authenticator lạ | Từ chối/thu hồi binding không hợp lệ, xem xét phiên đã cấp và báo chủ tài khoản |

Theo **NIST SP 800-63B-4**, việc thêm authenticator và account recovery có quy tắc độc lập về xác minh/ thông báo. Một email link dùng để phục hồi tài khoản **không tự biến email thành yếu tố MFA của phiên đăng nhập**. Sau khi khôi phục phải bảo vệ binding mới, thu hồi yếu tố có nguy cơ bị lộ và xử lý session cũ theo chính sách.

## 13. Kiểm soát phiên, trình duyệt và API để chặn bypass

Các lớp bảo vệ cần kết hợp:

| Lớp | Kiểm soát đề xuất | Ngăn lỗi gì? |
|---|---|---|
| **Session** | Session secret ngẫu nhiên, `Secure`/`HttpOnly`/`SameSite`, rotate khi xác thực/đổi đặc quyền, TTL và revoke | Session fixation, tái dùng cookie tạm, phiên vô hạn |
| **MFA challenge** | Gắn đúng account/session, giới hạn thời gian/thử, consume một lần | Đoán mã, replay, ghép nhầm thử thách |
| **CSRF và điều hướng** | CSRF token hoặc cơ chế tương đương cho yêu cầu thay đổi trạng thái, xác minh origin khi phù hợp, kiểm soát redirect URL | Kẻ khác kích hoạt flow/hành động thay người dùng |
| **Authorization** | Deny by default, kiểm tra quyền ở API và mỗi giao dịch | Route ẩn UI nhưng vẫn gọi được |
| **Login/rate limit** | Giới hạn thử mật khẩu, OTP, push, recovery; giám sát lạm dụng | Brute force và MFA fatigue |
| **Audit** | Ghi sự kiện, nguyên nhân từ chối, account/attempt IDs đã bảo vệ | Không phát hiện bypass hoặc tranh chấp truy cập |
| **Logout/incident** | Vô hiệu hóa session/challenge/tokens phù hợp, phát hiện đổi factor | Session còn sống sau thu hồi hoặc rò credential |

**CSRF không biến thành MFA** và MFA không thay CSRF: một phiên có quyền đầy đủ vẫn có thể bị trình duyệt gửi yêu cầu thay đổi dữ liệu nếu ứng dụng thiếu kiểm soát nguồn yêu cầu. Với token bearer, cần bảo vệ chỗ lưu và cơ chế truyền; với cookie, phải xem CSRF và SameSite. Cùng nguyên tắc trạng thái áp dụng cho web, mobile và API.

### 13.1. Tránh phản hồi tiết lộ quá nhiều

Giao diện có thể cần hiển thị *yêu cầu MFA đang chờ*, nhưng không nên cho người chưa xác thực tra cứu toàn bộ số điện thoại, thiết bị, email recovery, vai trò hoặc dữ liệu hồ sơ của tài khoản. Thông báo sai mật khẩu, sai OTP và yêu cầu phục hồi nên theo chính sách chống **liệt kê tài khoản**. Không ghi OTP/seed, mật khẩu, session cookie hoặc challenge secret vào log hỗ trợ.

## 14. Ba tình huống minh họa và cách sửa

### Tình huống A — Truy cập API được dù giao diện đang chờ mã OTP

Sau khi nhập đúng mật khẩu, người dùng bị đưa tới `/mfa/verify`. Tuy nhiên, một lời gọi API đọc dữ liệu vẫn trả về kết quả, vì API chỉ kiểm tra cookie có chứa `user_id`.

**Nguyên nhân:** cookie tạm được dùng như session đủ quyền; thiếu kiểm tra trạng thái MFA tại API. **Sửa:** tách hoặc giới hạn session tạm, buộc API chỉ chấp nhận session `AUTHENTICATED` đủ AAL và được phân quyền, rotate session khi hoàn tất MFA; bổ sung kiểm thử API gọi trực tiếp không qua giao diện.

### Tình huống B — Dùng mã OTP của tài khoản B để hoàn tất tài khoản A

Kẻ tấn công có giao dịch `MFA_PENDING` của tài khoản A, đồng thời kiểm soát OTP của tài khoản B. API xác thực OTP chỉ nhận `code` và một trường tài khoản client gửi nên chấp nhận sai.

**Nguyên nhân:** challenge không gắn chặt với account và phiên đang chờ. **Sửa:** verifier đọc account/authenticator từ bản ghi server-side của giao dịch A, không nhận thay từ client; kiểm tra đúng yếu tố, còn hạn/chưa dùng và cập nhật nguyên tử. Mã của B không được nâng quyền của A.

### Tình huống C — Hai tab, một lời đáp MFA, hai phiên được phát hành

Hai tab cùng chờ mã. Hệ thống nhận cùng một OTP hai lần đồng thời qua hai máy chủ và phát hành hai phiên vì cả hai đều thấy challenge chưa được dùng.

**Nguyên nhân:** thiếu cơ chế chống replay và đồng bộ trạng thái tiêu thụ thử thách. **Sửa:** giao dịch riêng hoặc quy tắc một phiên chờ có kiểm soát; kiểm tra/đánh dấu đã dùng nguyên tử, không để OTP được dùng lại và giới hạn việc tạo session đầy đủ.

## 15. Ma trận kiểm thử an toàn cho cả đường thành công và thất bại

Các kiểm thử này dùng **tài khoản thử nghiệm và môi trường được cấp phép**, không đụng tài khoản người thật:

| Kiểm thử | Trạng thái đầu | Kết quả cần đạt |
|---|---|---|
| Gọi API cá nhân khi chưa đăng nhập | `ANON` | Từ chối, không tiết lộ dữ liệu |
| Mật khẩu đúng nhưng chưa nhập OTP | `MFA_PENDING` | API riêng và refresh token đủ quyền bị từ chối |
| Thử truy cập deep link/download/WebSocket trực tiếp | `MFA_PENDING` | Không vượt qua cổng kiểm soát MFA |
| Dùng OTP của tài khoản B cho A | `MFA_PENDING` của A | Từ chối, không chuyển nhầm chủ thể |
| Thay `user_id`, `mfa=true`, `aal=3` ở client | `MFA_PENDING` | Không đổi trạng thái thật ở server |
| Replay OTP hoặc dùng lại challenge đã chấp nhận | `MFA_PENDING` / đã dùng | Từ chối các lần dùng sau |
| Gửi đồng thời hai lời đáp MFA hợp lệ cùng challenge | `MFA_PENDING` | Chỉ một chuyển trạng thái/thành công hợp lệ theo policy |
| Giao dịch pending hết hạn/hủy | `MFA_PENDING` | Không thể tiếp tục bằng ticket cũ |
| Đổi tài khoản ở tab khác khi MFA đang chờ | `MFA_PENDING` | Không trộn account và thử thách |
| MFA thành công | `MFA_PENDING` | Cấp/rotate session mới, ghi AAL thật, thu hồi ticket tạm |
| Phiên AAL1 gọi thao tác yêu cầu AAL2 | `AUTHENTICATED` AAL1 | Yêu cầu step-up; không thực thi sớm |
| Người không có quyền hoàn tất step-up | `AUTHENTICATED` | Vẫn từ chối vì thiếu authorization |
| SSO trả assertion cũ không đủ độ mới/AAL | Phụ thuộc SSO | Không cấp mức cao hơn sự kiện xác thực đã có |
| Đổi email/recovery trong lúc pending | `MFA_PENDING` | Từ chối, yêu cầu xác thực đầy đủ và reauth theo policy |
| Logout/hết hạn/thu hồi session | `AUTHENTICATED` | Token/cookie cũ không còn quyền truy cập |

Không chỉ thử UI bằng trình duyệt. Cần **gửi request trực tiếp** tới API/luồng giao thức trong lab, kiểm thử lỗi 401/403 theo thiết kế, trạng thái đồng thời, tải lại trang, back button và cache. Đặc biệt xác minh **phân quyền lại** ở thời điểm thực thi giao dịch, không chỉ lúc hiện nút.

## 16. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Nguyên tắc sửa |
|---|---|---|
| Đặt `logged_in=true` sau khi mật khẩu đúng | MFA bypass khi truy cập tài nguyên không qua màn hình OTP | Chỉ cấp session đủ quyền sau khi đáp ứng policy MFA |
| Cho `MFA_PENDING` dùng refresh token/access token đầy đủ | Ứng dụng hoặc attacker gọi API bảo vệ | Token tạm scope hẹp, không phải quyền phiên người dùng |
| Chỉ kiểm tra MFA ở frontend | API/legacy/mobile route bỏ qua MFA | Enforce server-side, deny by default |
| Đọc account ID từ request OTP mà không bind | Dùng mã của tài khoản/phiên khác | Gắn challenge server-side theo account/attempt/authenticator |
| Không rotate session khi chuyển mức | Session fixation/tái sử dụng định danh cũ | Phát hành session secret mới, vô hiệu hóa ticket tạm |
| Coi `mfa_enabled` như 'đã qua MFA' | Nâng AAL trái phép cho phiên chỉ có mật khẩu | Lưu bằng chứng/sự kiện xác thực **trên phiên** |
| Không chống replay/race | OTP có thể hoàn thành nhiều phiên | Tiêu thụ challenge nguyên tử và giới hạn yêu cầu |
| Hủy step-up rồi vẫn thực thi hành động | Bypass mức bảo đảm của giao dịch | Hủy/hết hạn phải để hành động nhạy cảm chưa thực hiện |
| Recovery qua email tự bật session MFA đầy đủ | Kẻ chiếm email bypass authenticator | Recovery riêng, xác minh và gắn lại authenticator |
| Tin claim `amr` từ client hoặc bỏ kiểm tra assertion | Giả mạo SSO/mức AAL | Xác minh IdP, token, context và độ mới |

## 17. Bài tập tự đánh giá

### Bài 1 — Thiết kế ranh giới trạng thái

Một web app kiểm tra mật khẩu xong tạo cookie `session_id` rồi hiện form OTP. API `/profile` chỉ kiểm tra cookie tồn tại. Hãy chỉ ra lỗi và thay đổi tối thiểu trong **session state, route policy và thời điểm cấp cookie đầy đủ**.

**Đáp án định hướng:** cần session/ticket `MFA_PENDING` không có quyền hồ sơ; API phải kiểm tra `AUTHENTICATED` và quyền; khi OTP đúng mới rotate/cấp session mới đủ mức.

### Bài 2 — OTP của phiên nào?

Người dùng mở hai tab đăng nhập tài khoản A và B. Một mã TOTP của B được gửi tới endpoint MFA đang chờ cho A. Những dữ liệu nào phải được kiểm tra ở server để chặn việc mã của B hoàn tất A?

**Đáp án:** `attempt_id` gắn với A, authenticator đã đăng ký cho A, challenge/OTP còn hạn và chưa dùng, trạng thái pending đúng giao dịch. Không dùng trường account tùy ý từ client làm nguồn tin cậy.

### Bài 3 — WebAuthn một bước có phải đi qua `MFA_PENDING`?

Một lần xác thực WebAuthn với user verification được verifier kiểm tra đầy đủ theo chính sách có thể chuyển thẳng từ `ANON` tới `AUTHENTICATED` không? Vì sao?

**Đáp án:** có thể, nếu đó là multi-factor authenticator và mọi yêu cầu AAL/giao thức đều đáp ứng. MFA không được định nghĩa bởi số màn hình hay bắt buộc nhập mật khẩu trước.

### Bài 4 — Khi step-up thất bại

Người dùng đã đăng nhập để xem hóa đơn, bắt đầu đổi tài khoản nhận thanh toán nhưng hủy bước xác thực lại. Ứng dụng nên xử lý quyền xem hóa đơn và yêu cầu đổi tài khoản thế nào?

**Đáp án:** không thực thi đổi tài khoản; phiên cũ có thể tiếp tục xem hóa đơn nếu còn hợp lệ và chính sách cho phép. Không nâng AAL, không lưu phê duyệt giả; rủi ro cao có thể buộc kết thúc toàn bộ phiên.

### Bài 5 — SSO và độ mới xác thực

Ứng dụng yêu cầu xác thực lại ngay trước thao tác quản trị. IdP trả về phiên SSO đã được tạo từ nhiều giờ trước. Vì sao chỉ nhận `SSO success` chưa chắc đủ?

**Đáp án:** RP cần kiểm tra AAL/authentication context và thời điểm xác thực thực sự, yêu cầu IdP tái xác thực khi cần; token/assertion phải hợp lệ, đúng issuer/audience và không bị replay.

### Bài 6 — Kịch bản race và bypass ở API

Thiết kế năm phép thử âm tính để đánh giá ứng dụng có `MFA_PENDING`, trong đó phải có truy cập API riêng, replay OTP, gửi hai lời đáp song song, sửa trạng thái phía client và yêu cầu recovery. Giải thích điều kiện nào buộc tất cả thử nghiệm thất bại.

**Đáp án định hướng:** mặc định từ chối quyền riêng trước khi MFA hoàn tất; server-side state không đổi bằng client; challenge đúng account và tiêu thụ nguyên tử; recovery phải theo quy trình riêng; chỉ phiên đủ AAL/quyền mới có thể truy cập tài nguyên.

## 18. Checklist thiết kế và triển khai luồng MFA an toàn

- [ ] Tài liệu hóa trạng thái `ANON`, `MFA_PENDING`, `AUTHENTICATED`, `STEP_UP_PENDING`, hết hạn và hủy.
- [ ] Trước khi đủ MFA, không cấp session/access/refresh token với quyền người dùng đầy đủ.
- [ ] Mỗi thử thách gắn **đúng tài khoản, giao dịch, authenticator và phiên**, có TTL và giới hạn thử.
- [ ] Các kết quả OTP/push/WebAuthn được verifier kiểm chứng đầy đủ và chống replay/race.
- [ ] Sau hoàn tất MFA, cấp/rotate session secret, vô hiệu hóa ticket tạm, ghi AAL và thời điểm xác thực.
- [ ] Bảo vệ session bằng TLS, cookie/token an toàn, CSRF và cơ chế thu hồi phù hợp.
- [ ] Mọi endpoint gồm API, mobile, download, GraphQL, WebSocket và luồng cũ đều enforce trạng thái + quyền ở server.
- [ ] `mfa_enabled`, `logged_in`, `aal`, `amr` ở client không tự quyết định xác thực hoặc quyền.
- [ ] Step-up chỉ nâng bảo đảm sau khi hoàn tất, và **không cấp thêm authorization** nếu thiếu quyền.
- [ ] SSO kiểm tra assertion/token và authentication context/độ mới, không tin redirect thành công là đủ MFA.
- [ ] Logout, hết hạn, đổi tài khoản, quá lượt thử và recovery có chuyển trạng thái an toàn, không đi tắt vào full session.
- [ ] Có test âm tính, test race, kiểm tra đường API trực tiếp, theo dõi sự kiện nhưng không ghi bí mật vào log.
- [ ] Chính sách dùng phương thức phù hợp AAL và threat model, bao gồm chống phishing khi cần.

## Tài liệu tham khảo chính thức

- [NIST SP 800-63B-4 — Authentication and Authenticator Management (2025)](https://pages.nist.gov/800-63-4/sp800-63b.html): yêu cầu về authenticator, verifier, AAL và session.
- [NIST SP 800-63B-4 — Session Management](https://pages.nist.gov/800-63-4/sp800-63b/session/): tạo/duy trì/thu hồi session, giới hạn AAL của session và reauthentication.
- [NIST SP 800-63B-4 — Authentication Assurance Levels](https://pages.nist.gov/800-63-4/sp800-63b/aal/): điều kiện xác thực AAL1/2/3, phishing resistance và timeout.
- [OWASP — Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html): session fixation, rotate session ID, cookie/token và logout.
- [OWASP — Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html): xác thực lại, phản hồi lỗi, giới hạn thử và quản lý đăng nhập.
- [OWASP — Multifactor Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html): MFA bypass, phương thức và luồng fallback/recovery.
- [OWASP — Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html): deny by default, kiểm tra quyền theo từng request.
- [OWASP — Cross-Site Request Forgery Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html): bảo vệ các hành động thay đổi trạng thái dưới session cookie.
- [OpenID Connect Core](https://openid.net/specs/openid-connect-core-1_0.html): ID token, `acr`, `amr`, `auth_time` và độ tin cậy assertion trong SSO.
