# Thu hồi token cũ sau khi đổi mật khẩu

## 1. Vì sao đổi mật khẩu chưa đủ để bảo vệ tài khoản?

Trong chương **Đổi mật khẩu**, bài **“Thu hồi token cũ”** giải quyết một tình huống điển hình: người dùng nghi ngờ mật khẩu bị lộ, đã đổi sang mật khẩu mới, nhưng kẻ tấn công **vẫn đang đăng nhập trên một thiết bị khác**. Nếu hệ thống chỉ thay cột `password_hash`, những phiên đã xác thực trước đó có thể tiếp tục hợp lệ cho đến khi hết hạn.

Trong module **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING**, mục tiêu là lưu và xác minh mật khẩu an toàn trước dò đoán ngoại tuyến, phân biệt password hashing với mã hóa thông thường, so sánh **Argon2id, bcrypt, scrypt, PBKDF2**, dùng salt, điều chỉnh chi phí và nâng cấp hash, đồng thời bảo vệ luồng đăng nhập. Thu hồi token là **bước bảo vệ phiên** tiếp nối sau xác minh mật khẩu; nó không thay thế password hashing nhưng quyết định liệu đổi mật khẩu có chấm dứt quyền truy cập cũ hay không.

**Ý chính:** password hash được kiểm tra khi **đăng nhập hoặc xác minh lại**; một session cookie hoặc bearer token hợp lệ thường cho phép các request tiếp theo **không phải nhập lại mật khẩu**. Vì vậy, cập nhật password hash mới không tự động khiến mọi session/token cũ mất hiệu lực.

Sau bài học, bạn có thể:

- Phân biệt session ID, access token, refresh token, reset token và “remember-me” token theo khả năng thu hồi.
- Xác định chính sách **giữ phiên hiện tại** hay **đăng xuất tất cả thiết bị** sau đổi mật khẩu, reset hoặc nghi ngờ bị chiếm tài khoản.
- Thiết kế **credential/session version (auth epoch)** để làm mất hiệu lực token cũ khi password hash thay đổi.
- Giải thích giới hạn của **JWT access token tự xác minh** và vì sao JWT ngắn hạn vẫn có một khoảng thời gian rủi ro.
- Xử lý race condition, cache, hệ thống phân tán và lỗi giữa các kho dữ liệu.
- Viết pseudocode/SQL cho quy trình thay password hash, tăng phiên bản xác thực, thu hồi refresh token và phát hành phiên mới.
- Lập checklist và bộ kiểm thử nhằm xác nhận token cũ bị từ chối **thực tế ở API được bảo vệ**.

## 2. Những loại token nào có thể tồn tại?

Từ “token cũ” là một cách nói chung. Trước khi thiết kế thu hồi, phải kiểm kê những credential có thể cấp hoặc duy trì quyền truy cập:

| Loại credential | Công dụng thường gặp | Nguy cơ sau khi đổi mật khẩu | Cách vô hiệu hóa thường gặp |
|---|---|---|---|
| **Session ID / session cookie** | Trỏ đến phiên đăng nhập lưu phía server | Phiên cũ có thể tiếp tục gọi API | Xóa/đánh dấu revoked bản ghi session, tăng session epoch và kiểm tra tại middleware |
| **Access token có trạng thái** | Bearer token được tra cứu hoặc introspect ở server | Token còn sống có thể truy cập tài nguyên | Đánh dấu token revoked trong kho cấp phát/introspection |
| **JWT access token tự xác minh** | API xác minh chữ ký và các claim cục bộ | JWT hợp lệ vẫn được chấp nhận tới `exp` nếu không kiểm tra trạng thái server | Check auth epoch, denylist `jti`, introspection hoặc dùng TTL ngắn với cửa sổ còn lại được chấp nhận rõ |
| **Refresh token** | Xin access token mới mà không nhập lại mật khẩu | Có thể tạo vô hạn hoặc nhiều access token mới nếu còn hiệu lực | Thu hồi token family/grant, xóa hoặc chặn bản ghi; dùng rotation và reuse detection |
| **Remember-me / persistent login token** | Duy trì đăng nhập dài hạn giữa các phiên | Khôi phục lại phiên sau khi đã đổi password | Thu hồi grant/tokens dài hạn theo account/device |
| **Password-reset token** | Chứng minh quyền đặt lại mật khẩu trong thời gian ngắn | Link reset cũ có thể bị dùng lại | Single-use, expire, thu hồi các yêu cầu reset cũ và tiêu thụ token nguyên tử |
| **Magic link / email login token** | Đăng nhập bằng liên kết ngắn hạn | Link đang lưu có thể tạo phiên mới sau đổi password | Hủy token chưa dùng theo chính sách/rủi ro, hoặc ràng buộc với auth epoch |
| **Trusted-device / MFA remember token** | Ghi nhớ thiết bị hoặc bỏ qua một bước kiểm tra bổ sung | Có thể giúp duy trì độ tin cậy của thiết bị bị chiếm | Đánh giá thu hồi khi nghi ngờ xâm nhập; chính sách tách biệt khỏi session |
| **API key / personal access token** | Tự động hóa, tích hợp dịch vụ | Có thể tiếp tục truy cập bất kể người dùng đổi password | Chính sách thu hồi riêng, xem xét ảnh hưởng tích hợp; không tùy tiện làm hỏng hệ thống ngoài phạm vi |

**Không nên đồng nhất tất cả loại token.** Ví dụ một OAuth grant cho ứng dụng bên thứ ba có vòng đời và quyền sở hữu khác session web; password change có thể cần thu hồi nếu sự cố nghiêm trọng, nhưng không được ngầm giả định “đổi mật khẩu” luôn có nghĩa “thu hồi toàn bộ API key”. Chính sách phải xác định rõ những đối tượng bị ảnh hưởng, kể cả các phiên đăng nhập từ SSO/Identity Provider.

### 2.1. Thu hồi trên server khác xóa cookie ở trình duyệt

Gọi `deleteCookie("session")` chỉ yêu cầu **một trình duyệt** xóa giá trị cookie. Nếu kẻ tấn công đã sao chép session ID, việc xóa cookie tại thiết bị của nạn nhân **không làm bản sao token của kẻ tấn công trở nên vô hiệu**.

Thu hồi thật sự cần điểm kiểm soát phía **server**: bản ghi phiên/token đã bị đánh dấu không hợp lệ, hoặc middleware từ chối các credential có phiên bản cũ so với trạng thái tài khoản.

Ngược lại, **chỉ thu hồi trên server** mà không xóa/rotate cookie hiện tại có thể khiến UX khó hiểu và bỏ sót một số luồng nhận session mới. Hai thao tác phục vụ hai mục tiêu khác nhau và thường cần kết hợp.

### 2.2. Token được cấp ở nhiều tầng

Một hệ thống có thể có:

- Cookie của ứng dụng web.
- Refresh token tại auth service.
- Access JWT được microservice đọc trực tiếp.
- Phiên ở Identity Provider (IdP), ví dụ SSO/OIDC.
- Phiên ở các thiết bị di động đã offline.
- Token của một dịch vụ background hoặc dịch vụ bên thứ ba.

**Thu hồi trong một bảng DB không tự động thu hồi tại mọi tầng.** Cần sơ đồ luồng token và xác định **điểm quyết định chấp nhận** ở từng API.

## 3. Threat model: kẻ tấn công biết mật khẩu hay đã lấy được token?

### 3.1. Chỉ biết mật khẩu cũ

Nếu kẻ tấn công chỉ có mật khẩu cũ mà **chưa đăng nhập và chưa có session**, việc thay hash đúng cách và xác minh theo password KDF mới sẽ khiến mật khẩu cũ không còn hợp lệ tại bước login. Điều kiện là luồng đăng nhập thực sự dùng credential mới và không có fallback không an toàn.

Cần lưu password mới bằng **password KDF chuyên dụng** như Argon2id, scrypt, bcrypt hoặc PBKDF2 theo chính sách, với **salt ngẫu nhiên mới** và tham số được hiệu chỉnh. Không giữ password cũ ở một trường phụ, không lưu bản rõ hoặc mã hóa có thể đảo ngược.

### 3.2. Kẻ tấn công đã có session/refresh token

Nếu đối thủ đã đăng nhập trước khi password được đổi, session hoặc refresh token có thể vẫn được chấp nhận. Khi đó đổi hash **không đủ**. Cần thu hồi các quyền đã cấp và đóng đường dùng refresh token tạo phiên mới.

### 3.3. Kẻ tấn công kiểm soát email, thiết bị hoặc phiên hiện tại

Ngay cả khi token cũ bị thu hồi, đối thủ có thể:

- Dùng email bị chiếm để yêu cầu reset password lần nữa.
- Tạo session mới từ thiết bị đang nhiễm mã độc.
- Dùng recovery code/MFA bypass hoặc token tin cậy chưa bị thu hồi.
- Tái dùng API key, OAuth grant hoặc SSO session còn hiệu lực.

**Thu hồi token chỉ xử lý những credential mà hệ thống có khả năng quản lý.** Khi nghi ngờ account takeover, cần nâng mức bảo vệ: xác minh danh tính độc lập, rà soát phương thức khôi phục, MFA/passkey, khóa phiên, log bảo mật và xử lý sự cố.

## 4. Chính sách sau đổi mật khẩu: giữ phiên nào?

Không có chính sách duy nhất phù hợp mọi sản phẩm; cần phân biệt rõ **đổi mật khẩu khi đã đăng nhập** và **đặt lại mật khẩu sau khi mất quyền truy cập**.

| Tình huống | Chính sách điển hình cần cân nhắc | Lý do |
|---|---|---|
| Người dùng đã xác thực, đổi mật khẩu chủ động | Thu hồi **các phiên khác**; có thể giữ phiên hiện tại sau khi rotate token và xác minh lại | Hạn chế phiền toái nhưng ngăn thiết bị khác tiếp tục đăng nhập |
| Người dùng chọn “Đăng xuất mọi thiết bị” | Thu hồi tất cả phiên/refresh token; nếu giữ hoạt động ở thiết bị này phải tạo phiên mới an toàn theo chính sách | Hành vi rõ ràng, dễ truyền đạt |
| Reset mật khẩu qua quên mật khẩu | Thường ưu tiên thu hồi **toàn bộ phiên hiện hữu**, refresh/remember tokens và vô hiệu hóa các reset token chưa dùng | Quá trình reset có thể xuất phát từ thiết bị hoặc mật khẩu đã bị mất kiểm soát |
| Phát hiện/phản hồi account takeover | Thu hồi toàn bộ quyền truy cập thích hợp, xử lý SSO/grant và buộc step-up | Kẻ tấn công có thể đã sở hữu token hiện hữu |
| Tài khoản dịch vụ có API keys | Có kế hoạch rotation/revocation riêng theo mức độ sự cố | Thu hồi bừa bãi có thể gây ngừng hoạt động sản phẩm |

Với trường hợp **giữ phiên hiện tại**, không nên giữ nguyên session ID đã được cấp trước khi đổi mật khẩu mà không đánh giá nguy cơ session fixation/copy. Có thể **rotate session ID**, tạo một session mới mang auth epoch mới, và thu hồi session cũ.

Không cho phép một yêu cầu đổi mật khẩu xuất phát từ **session vừa bị thu hồi** tiếp tục cấp quyền chỉ vì request đã bắt đầu trước thời điểm đổi.

### 4.1. Step-up trước thao tác thay mật khẩu

Đổi mật khẩu là một **sensitive action**. Một session đăng nhập đã lâu có thể cần:

1. Nhập lại **mật khẩu hiện tại** qua verifier chuẩn, hoặc bằng chứng xác thực được chính sách chấp nhận.
2. MFA/reauthentication bổ sung nếu rủi ro cao, thiết bị lạ hoặc yêu cầu tổ chức.
3. Phòng chống CSRF cho endpoint dùng cookie, kiểm tra Origin và session.
4. Rate limiting/throttling cho các lần thử password hiện tại và request đổi password.
5. Kiểm tra password mới với chính sách độ mạnh/denylist và hạn chế lưu log.

Không lấy việc người dùng **biết session token** làm bằng chứng tuyệt đối rằng họ được phép đổi mật khẩu mà không cần xác minh bổ sung.

## 5. Quy trình an toàn: verify cũ → hash mới → thu hồi token

```mermaid
sequenceDiagram
    participant U as Người dùng
    participant API as Auth service
    participant DB as Credential DB
    participant KDF as Password library
    participant S as Session/Token store
    U->>API: Đổi mật khẩu (old, new)
    API->>API: Xác thực session, CSRF, rate limit, step-up
    API->>DB: Đọc hash, credential version, auth epoch
    DB-->>API: Snapshot credential hiện tại
    API->>KDF: Verify old password bằng salt/cost đã lưu
    KDF-->>API: Khớp
    API->>KDF: Hash new password, salt MỚI, cost hiện hành
    KDF-->>API: New password hash
    API->>DB: Transaction: compare version + update hash + tăng epoch
    DB-->>API: Commit thành công
    API->>S: Thu hồi phiên/refresh grants theo epoch
    S-->>API: Xác nhận hoặc xử lý retry bền vững
    API->>API: Rotate/tạo phiên mới nếu chính sách cho phép
    API-->>U: Thông báo thành công và trạng thái phiên
```

Sơ đồ mô tả **trình tự logic**, không có nghĩa cập nhật DB và token store ở hệ thống khác có thể được commit nguyên tử bằng một transaction SQL. Nếu session store ở Redis/IdP, phải có cơ chế phiên bản xác thực **được kiểm tra khi sử dụng token** và quy trình lan truyền/retry khi nhiều hệ thống khác nhau tham gia.

**Điều kiện thành công:** hệ thống chỉ được khẳng định đã “đăng xuất mọi thiết bị” khi cơ chế kiểm tra token ở các dịch vụ được bảo vệ thực sự từ chối token cũ theo cam kết, hoặc phải nói rõ độ trễ/giới hạn còn lại.

### 5.1. Không dùng salt cũ khi tạo hash cho mật khẩu mới

Khi verify mật khẩu hiện tại, dùng **salt và tham số của stored hash**. Khi tạo hash cho mật khẩu mới, sinh **salt ngẫu nhiên mới** bằng CSPRNG và dùng work factor/thuật toán đang được phê duyệt.

Password hash mới được lưu dưới dạng chuỗi tự mô tả hoặc bản ghi có thuật toán, phiên bản, cost, salt và digest. Không chỉ `SHA256(new_password)`, không hash lại digest cũ và không ghi plaintext.

### 5.2. Không phát phiên mới trước khi trạng thái thu hồi được xác lập

Nếu client nhận “đổi mật khẩu thành công” trong khi DB đã thay hash nhưng hệ thống thu hồi session vẫn đang lỗi, có thể còn một khoảng thời gian token cũ được sử dụng. Thiết kế phải có **một ranh giới an toàn rõ ràng**, chẳng hạn middleware kiểm tra auth epoch hiện hành trước mọi yêu cầu được bảo vệ.

Nếu hệ thống không hỗ trợ bảo đảm thu hồi ngay, cần công bố mô hình nhất quán, xử lý lỗi/cảnh báo đúng và không khẳng định chắc chắn “mọi token cũ đã vô hiệu” trước khi việc này thực sự đúng.

## 6. Cách 1: thu hồi server-side session

Với session stateful, cookie chỉ chứa một session ID ngẫu nhiên đủ entropy; trạng thái phiên nằm ở một kho server.

Ví dụ schema logic:

```text
sessions (
    session_id_hash,
    user_id,
    auth_epoch_at_issue,
    created_at,
    expires_at,
    revoked_at,
    device_label
)
```

**Không cần lưu raw session ID** nếu có thể tra bằng hash an toàn phù hợp cho token có entropy cao. Trong schema minh họa, `session_id_hash` là khóa tra cứu cho token ngẫu nhiên, **không dùng password KDF** để băm token có entropy cao nếu kiến trúc không yêu cầu.

Thu hồi mọi session theo account có thể thực hiện bằng việc đánh dấu `revoked_at`, xóa các session hoặc tăng **auth epoch** để middleware từ chối mọi phiên có `auth_epoch_at_issue` cũ.

### 6.1. Xóa hay đánh dấu revoked?

- **Xóa:** giảm bản ghi còn hoạt động; có thể cần giữ audit event ngoài bảng session để phục vụ điều tra.
- **Đánh dấu revoked:** thuận tiện cho audit và kiểm soát truy cập, nhưng phải có job cleanup và thời hạn lưu hợp lý.
- **Auth epoch:** cho phép kiểm tra đồng loạt token cũ không cần cập nhật từng hàng, với điều kiện **mọi request đều đối chiếu epoch hiện hành**.

Có thể kết hợp các cơ chế: auth epoch là ranh giới từ chối tức thời ở middleware, còn job thu hồi/xóa session là bước dọn dữ liệu và hỗ trợ giao diện danh sách thiết bị.

### 6.2. Giữ lại phiên hiện tại như thế nào?

Một chính sách cho phép ở lại sau đổi mật khẩu có thể:

1. Tăng auth epoch để làm hết hiệu lực **mọi** phiên cũ.
2. Tạo **session ID mới** cho phiên vừa được xác minh lại, gắn auth epoch mới.
3. Trả cookie mới với thuộc tính bảo vệ và vô hiệu cookie cũ.
4. Không chấp nhận session ID cũ từ cả thiết bị hiện tại lẫn bản sao đã bị lấy cắp.

Cookie nên được thiết lập qua TLS và có `Secure`, `HttpOnly`, `SameSite` phù hợp; cần bảo vệ CSRF cho thao tác thay đổi trạng thái, kiểm soát domain/path và ngăn session fixation. `SameSite` là một lớp hỗ trợ, **không thay thế** mọi kiểm soát CSRF theo mô hình ứng dụng.

## 7. Cách 2: auth epoch / credential version

Một mô hình dễ kiểm chứng khi thu hồi hàng loạt là lưu **số phiên bản xác thực tăng đơn điệu** cho mỗi tài khoản.

```text
users (
    user_id,
    password_hash,
    credential_version,
    auth_epoch,
    ...
)
```

Khi tạo session/access token, gắn `auth_epoch_at_issue = users.auth_epoch`. Mỗi lần request được bảo vệ, middleware phải đối chiếu với **epoch hiện hành**:

```text
valid_session =
    signature_or_session_id_is_valid
    AND token_not_expired
    AND account_is_active
    AND token.auth_epoch_at_issue == current_account.auth_epoch
    AND token_not_individually_revoked_if_applicable
```

Khi đổi mật khẩu, tăng `auth_epoch` bằng một transaction nhất quán với thay `password_hash`. Tất cả token được cấp trước đó có epoch thấp hơn bị từ chối.

### 7.1. Dùng số nguyên tăng đơn điệu thay vì so timestamp

Một số thiết kế dùng `password_changed_at` rồi từ chối token có `iat < password_changed_at`. Cách này có thể hoạt động nếu được thiết kế cẩn thận, nhưng dễ vướng:

- Độ phân giải timestamp thấp (hai sự kiện trong cùng giây).
- Lệch đồng hồ giữa các node và giữa signer/consumer.
- Quy tắc làm tròn timestamp ở JWT hoặc DB.
- Trạng thái đồng thời khi hai lần đổi mật khẩu xảy ra gần nhau.

**Số nguyên auth epoch tăng đơn điệu** thường dễ kiểm tra hơn đối với yêu cầu vô hiệu hóa hàng loạt. Nếu dùng thời gian, phải đánh giá độ phân giải và clock skew, không dùng phép so sánh thời gian ngây thơ rồi tự cho là thu hồi tức thời.

### 7.2. Auth epoch cần được đọc ở đâu?

Đây là ràng buộc quyết định hiệu lực thu hồi:

- Nếu mọi API đọc epoch hiện hành từ kho tin cậy hoặc introspection, token cũ có thể bị từ chối sau khi thay đổi đã commit, trong giới hạn nhất quán của hệ thống.
- Nếu epoch bị **cache trong 5 phút**, một node có thể tiếp tục cho phép token cũ trong **thời gian cache chưa được làm mới**, trừ khi có cơ chế invalidation đáng tin.
- Nếu microservice chỉ xác minh chữ ký JWT mà **không hề kiểm tra epoch**, việc tăng epoch tại Auth service **không tác dụng** đối với microservice đó.

Cần xác định một **cam kết thời gian thu hồi** và thiết kế lookup/invalidation tương ứng. Không được gọi một kiến trúc “revoke immediate” nếu vẫn có cache stale không được kiểm soát.

### 7.3. Khác nhau giữa credential version và auth epoch

Hai số có thể được thiết kế riêng:

- `credential_version`: thay khi cập nhật password hash, đổi mật khẩu hoặc thực hiện rehash, dùng cho **compare-and-swap**.
- `auth_epoch`: tăng khi muốn **vô hiệu hóa các phiên/token trước đó**, ví dụ đổi mật khẩu, reset, sự cố bảo mật hoặc logout-all.

**Không nhất thiết tăng auth epoch cho mọi rehash kỹ thuật.** Nếu chỉ nâng cost Argon2id sau một lần đăng nhập thành công, sản phẩm có thể muốn giữ các session hợp lệ thay vì buộc mọi thiết bị đăng nhập lại. Việc tách hai phiên bản giúp diễn đạt rõ chính sách.

Ngược lại, khi **người dùng đổi mật khẩu thực sự**, có thể tăng cả hai trong cùng transaction để bảo đảm credential mới không đi kèm phiên cũ còn quyền truy cập.

## 8. Cách 3: refresh token và token family

### 8.1. Tại sao phải thu hồi refresh token?

Trong nhiều ứng dụng mobile/web, access token chỉ sống trong thời gian ngắn; refresh token sống lâu hơn để lấy access token mới mà không cần nhập lại mật khẩu.

Nếu chỉ chặn access token tại một API nhưng **refresh token cũ vẫn có thể đổi lấy access token mới**, kẻ tấn công có thể khôi phục quyền truy cập sau khi token cũ hết hạn. Đây là một thất bại phổ biến khi triển khai “đăng xuất tất cả thiết bị”.

Sau password change theo chính sách thu hồi, refresh token/grant của các phiên bị ảnh hưởng phải bị vô hiệu, và **endpoint refresh** cũng phải kiểm tra auth epoch, revoke status, expiration và rotation state.

### 8.2. Refresh token rotation

**Rotation** là mô hình mỗi lần sử dụng refresh token hợp lệ, server cấp một refresh token mới và làm token cũ không còn dùng được. Nếu một refresh token đã bị thay thế được dùng lại, đó có thể là dấu hiệu token bị sao chép.

Tùy thiết kế, **reuse detection** có thể thu hồi cả token family hoặc grant và yêu cầu đăng nhập lại. Tuy nhiên cần quản lý race khi hai tab/app gửi refresh gần như đồng thời; không mọi reuse đều chứng minh có kẻ tấn công. Chính sách phải được kiểm thử với retry, network failure và ứng dụng có nhiều worker.

### 8.3. Thu hồi tại thời điểm đổi mật khẩu

Ví dụ:

```text
refresh_token_families (
    family_id,
    user_id,
    session_id,
    auth_epoch_at_issue,
    revoked_at,
    current_token_hash,
    expires_at
)
```

Khi password đổi, có thể tăng auth epoch khiến toàn bộ family cũ không thể được sử dụng, đồng thời đánh dấu revoked để tiện audit và dọn dữ liệu.

**Tránh lưu refresh token nguyên văn.** Token phải đủ entropy, dùng cơ chế lưu và tra cứu có kiểm soát, không đưa vào log hoặc query string. Với token bearer ngẫu nhiên, lưu hash token thay vì giá trị thô thường là lựa chọn thích hợp.

## 9. Cách 4: access JWT tự xác minh và giới hạn thu hồi

### 9.1. Vì sao JWT ký đúng vẫn có thể hợp lệ sau password change?

Một JWT access token thường có `sub`, `iat`, `exp` cùng các claim về audience, issuer và quyền, được ký bởi Authorization Server. Một resource server có thể xác minh chữ ký và thời hạn **hoàn toàn cục bộ**.

Nếu việc xác minh chỉ kiểm tra:

```text
signature_valid
AND exp_not_reached
AND issuer_and_audience_valid
```

thì resource server **không biết** tài khoản vừa đổi mật khẩu. JWT cũ có thể tiếp tục dùng tới `exp` nếu không bổ sung kiểm soát trạng thái.

Tăng `auth_epoch` trong DB **không làm chữ ký JWT thay đổi**. Tương tự, thu hồi refresh token không thể tự “xóa” một access JWT đã phát hành.

### 9.2. Các lựa chọn kỹ thuật

| Giải pháp | Khả năng từ chối access token cũ | Đánh đổi |
|---|---|---|
| **Epoch check trên mỗi request** | Có thể từ chối sau khi epoch mới được quan sát | Tăng DB/cache/introspection lookup; phụ thuộc tính nhất quán |
| **Denylist theo JWT `jti`** | Từ chối các token cụ thể khi resource server kiểm tra denylist | Cần lưu/lan truyền `jti`, TTL và đảm bảo mọi API kiểm tra |
| **Introspection/token gateway** | Quyết định trạng thái token tập trung | Chi phí network, độ sẵn sàng và caching |
| **Access token sống ngắn + thu hồi refresh** | Hạn chế thời gian token cũ còn dùng, **không vô hiệu ngay** access token đã cấp | Vẫn có cửa sổ rủi ro đến `exp` nếu không có state check |
| **Đổi signing key** | Có thể làm nhiều JWT cùng key không còn hợp lệ | Phạm vi ảnh hưởng rộng, không phù hợp để thu hồi riêng một tài khoản |

Nếu yêu cầu là **thu hồi ngay mọi quyền truy cập cũ**, không thể chỉ dựa vào JWT tự xác minh với TTL dài và không có kiểm tra trạng thái. Phải thêm cơ chế trạng thái được mọi resource server tuân thủ.

### 9.3. Claim và kiểm tra cơ bản vẫn bắt buộc

Ngay cả với auth epoch, resource server vẫn phải xác minh **thuật toán chữ ký được cho phép, chữ ký hợp lệ, issuer, audience, thời hạn, subject, quyền/scopes và các claim bắt buộc**. Không lấy `epoch` của JWT chưa được xác thực làm bằng chứng đáng tin.

Nếu có `jti` denylist, nên lưu đến khi token chắc chắn hết hạn (kèm skew cần thiết) rồi dọn; nếu dùng epoch, phải có cơ chế phát hiện tài khoản bị khóa/xóa và xử lý version invalid.

**Không log raw JWT**, kể cả vì mục đích debug; bearer token có thể cấp quyền khi bị sao chép.

## 10. Token reset mật khẩu và mã một lần

Một luồng quên mật khẩu thường phát **reset token** qua một kênh kiểm soát riêng, có TTL ngắn. Token này không phải session đăng nhập, nhưng có quyền thay đổi bí mật và cần được thu hồi đúng lúc.

### 10.1. Tính một lần và tiêu thụ nguyên tử

Khi reset token hợp lệ được sử dụng:

1. Kiểm tra phạm vi, thời hạn, trạng thái chưa dùng và các ràng buộc bảo mật.
2. Xác nhận người dùng theo quy trình recovery đã thiết kế.
3. Dùng password KDF tạo hash mới với salt mới.
4. **Đánh dấu reset token đã dùng trong cùng giao dịch nhất quán với đổi credential** nếu có thể.
5. Thu hồi các reset token, link recovery hoặc quyền đăng nhập liên quan theo chính sách.
6. Tăng auth epoch, thu hồi session/refresh token cũ và thông báo an ninh.

Nếu hai request cùng dùng một reset token, chỉ **một request** được phép thành công; cần transaction, conditional update/unique constraint hoặc cơ chế tương đương, không chỉ đọc `used=false` rồi cập nhật sau.

### 10.2. Không để reset token cũ sử dụng lại sau khi đổi mật khẩu

Một cơ chế hữu ích là gắn reset token với `reset_generation` hoặc `auth_epoch`. Khi password change/reset thành công, tăng generation và làm các token cũ không còn hợp lệ.

Tuy nhiên, nếu người dùng đã yêu cầu nhiều reset token song song, cần xác định rõ **tất cả token cũ** hay chỉ token đã dùng bị vô hiệu. Chính sách nên ưu tiên hạn chế đường tấn công và tránh cho link cũ quyền đổi mật khẩu lần nữa.

Các token hồi phục cần được lưu dưới dạng hash có kiểm soát, có expiration/single-use và rate limiting; không phải password hash cần kiểm tra bằng PBKDF2 nếu token ngẫu nhiên đủ entropy và dùng một cơ chế lưu token phù hợp.

## 11. SQL minh họa: đổi mật khẩu và tăng auth epoch

Giả sử password hash và auth epoch nằm trong cùng **credential database** có hỗ trợ transaction. Có thể mô hình hóa:

```sql
-- SCHEMA LOGIC MINH HỌA, KHÔNG CHẠY TRỰC TIẾP TRONG PRODUCTION.
CREATE TABLE account_credentials (
    user_id            BIGINT PRIMARY KEY,
    password_hash      TEXT NOT NULL,
    credential_version BIGINT NOT NULL,
    auth_epoch         BIGINT NOT NULL,
    updated_at         TIMESTAMP NOT NULL
);

CREATE TABLE refresh_token_families (
    family_id          BIGINT PRIMARY KEY,
    user_id            BIGINT NOT NULL,
    auth_epoch_at_issue BIGINT NOT NULL,
    revoked_at         TIMESTAMP NULL,
    expires_at         TIMESTAMP NOT NULL
);
```

Một ý tưởng transaction **đổi mật khẩu sau khi đã xác minh danh tính**, sử dụng version để bảo vệ cạnh tranh đồng thời:

```sql
BEGIN;

-- Password hash mới đã được tạo bằng password KDF + salt mới.
-- Chỉ chấp nhận nếu credential không thay từ lúc đọc/verify.
UPDATE account_credentials
SET password_hash = :new_hash,
    credential_version = credential_version + 1,
    auth_epoch = auth_epoch + 1,
    updated_at = CURRENT_TIMESTAMP
WHERE user_id = :user_id
  AND credential_version = :expected_version;

-- BẮT BUỘC kiểm tra số hàng được UPDATE = 1;
-- nếu 0: ROLLBACK rồi yêu cầu xác minh lại theo trạng thái mới.

-- Tùy schema, đánh dấu refresh grants cũ bị thu hồi.
UPDATE refresh_token_families
SET revoked_at = CURRENT_TIMESTAMP
WHERE user_id = :user_id
  AND revoked_at IS NULL;

COMMIT;
```

**Quan trọng:** đoạn SQL thể hiện logic transaction, nhưng **phải kiểm tra row count giữa hai lệnh**; không được commit một transaction khi cập nhật credential thất bại. Ngoài ra, ví dụ chưa mô tả hết cách khóa/concurrency, xử lý session tại kho khác hoặc thông báo người dùng.

### 11.1. Vì sao cập nhật có điều kiện?

Hai thao tác đổi mật khẩu có thể diễn ra gần nhau:

- Request A xác minh password cũ và tạo hash mới A.
- Request B cũng xác minh trước khi A commit, tạo hash mới B.
- Nếu không có kiểm tra `credential_version`, thao tác đến sau có thể ghi đè thao tác trước, dẫn đến trạng thái khó dự đoán.

Với điều kiện `WHERE credential_version = :expected_version`, chỉ một thao tác dựa trên cùng version có thể thành công; request còn lại phải xử lý **conflict** và xác minh lại theo chính sách. Việc tăng epoch phải gắn chặt với thao tác đổi credential thành công.

Không giữ transaction DB dài chỉ để chờ một phép Argon2id/scrypt tốn RAM/CPU chạy. Thường nên đọc snapshot/version, verify/hash ngoài transaction dài, sau đó dùng cập nhật có điều kiện trong transaction ngắn.

### 11.2. Rehash kỹ thuật khác user password change

Khi hệ thống nâng cost của hash **nhưng người dùng không đổi mật khẩu**, có thể chỉ tăng `credential_version` để bảo vệ cập nhật có điều kiện, **không tăng `auth_epoch`** nếu không có chính sách đăng xuất các session khác.

Ngược lại, đổi password do người dùng chủ động hoặc reset sau nghi ngờ xâm nhập thường cần tăng epoch và thu hồi quyền truy cập cũ theo chính sách đã công bố.

## 12. Pseudocode: xử lý đổi mật khẩu không tạo phiên cũ mới

Đây là pseudocode thiết kế, không phải một endpoint có thể sao chép trực tiếp vào production:

```text
change_password(session, current_password, new_password):
    assert request_over_TLS()
    assert csrf_protection_if_cookie_based()
    assert anti_abuse_and_rate_limits_pass()

    principal = authenticate_current_session(session)
    require_recent_reauthentication_or_step_up(principal)

    snapshot = credential_store.read_current(principal.user_id)

    if not password_verifier.verify(current_password, snapshot.password_hash):
        record_failed_reauthentication()
        return generic_failure()

    validate_new_password_policy(new_password)
    new_hash = approved_password_hasher.hash(new_password)
    # Thuật toán chuyên dụng + salt MỚI + cost hiện hành.

    result = credential_store.atomic_change_if_version_matches(
        user_id=principal.user_id,
        expected_version=snapshot.credential_version,
        new_password_hash=new_hash,
        increment_credential_version=True,
        increment_auth_epoch=True,
        revoke_refresh_families=True,
        record_durable_revocation_event=True
    )

    if result == CONFLICT:
        return require_reauthentication_again()
    if result != COMMITTED:
        return controlled_failure_without_claiming_revocation()

    # Mọi API được bảo vệ phải kiểm tra epoch mới hoặc tương đương.
    propagate_revocation_event_with_retry()

    if policy.keep_this_device_authenticated:
        new_session = create_new_session(
            user_id=principal.user_id,
            auth_epoch=result.new_auth_epoch
        )
        revoke_old_session_id(session)
        set_secure_new_cookie(new_session)
    else:
        revoke_current_session(session)
        clear_session_cookie()

    notify_user_of_password_change_without_secrets()
    return success_with_truthful_revocation_status()
```

Các hành vi bắt buộc cần được hoàn thiện trong sản phẩm thật:

- KDF verify/hash phải được giới hạn CPU/RAM, số tác vụ đồng thời và timeout/backpressure.
- Mọi đường dùng token phải tôn trọng `auth_epoch` đã commit, nếu không lời gọi “revoke refresh family” không đủ.
- Nếu token store là hệ thống độc lập, cần **outbox và cơ chế retry bền vững** hoặc kiến trúc kiểm tra state trên từng request; không coi `propagate_revocation_event_with_retry()` là transaction phân tán thần kỳ.
- Nếu kẻ tấn công đã chiếm **session đang đổi mật khẩu**, cần step-up phù hợp và tùy chính sách thu hồi toàn bộ, không vô tình cho phép họ tự tạo phiên mới.
- Thông báo bảo mật chỉ nên nói những gì đã được bảo đảm: nếu access JWT cũ có cửa sổ hiệu lực tới `exp`, phải có sự nhất quán giữa lời thông báo và mô hình kỹ thuật.

## 13. Hệ thống phân tán: vì sao thu hồi “ngay lập tức” khó?

Một hệ thống nhiều service có thể lưu:

- Password hash/epoch ở PostgreSQL.
- Session ở Redis.
- Refresh grant ở một Authorization Server.
- JWT ở thiết bị và API Gateway.
- Cache epoch tại nhiều microservice.

Khi đổi password, **không thể giả định** một transaction SQL tự lan tới các thành phần còn lại.

### 13.1. Mẫu thiết kế state-check là ranh giới kiểm soát

Một phương án là coi **epoch trong kho dữ liệu nguồn** là điểm ra quyết định. Mọi access/refresh phải kiểm tra epoch trước khi chấp nhận, thông qua DB, cache có invalidation đáng tin hoặc introspection.

**Đánh đổi:** tăng thời gian tra cứu và phụ thuộc độ sẵn sàng của kho. Phải xác định xử lý khi kho epoch không sẵn sàng; nếu yêu cầu bảo mật là thu hồi chặt, việc cho phép theo cache cũ trong thời gian không xác định có thể phá cam kết an toàn.

### 13.2. Transactional outbox

Nếu cần phát sự kiện `CredentialChanged`/ `RevokeSessions` tới các thành phần khác, có thể ghi **bản ghi outbox trong cùng transaction** cập nhật password hash và epoch. Một worker đáng tin cậy sẽ gửi sự kiện tới message bus và retry khi thất bại.

```mermaid
flowchart TD
    A["Đổi password đã xác minh"]
    B["DB transaction: hash mới + epoch mới + outbox"]
    C{"Commit thành công?"}
    D["Không thông báo hoàn thành; xử lý lỗi"]
    E["Epoch mới là state chính thức"]
    F["Outbox worker publish sự kiện"]
    G["Session/refresh stores thu hồi idempotent"]
    H["API check epoch hoặc trạng thái đã cập nhật"]
    A --> B --> C
    C -- "Không" --> D
    C -- "Có" --> E --> F --> G
    E --> H
    G --> H
```

Outbox giúp **không đánh mất ý định thu hồi khi publish bị lỗi**. Nhưng sự kiện phát sau commit có thể đến trễ; **outbox một mình không bảo đảm token cũ bị từ chối tức thời** ở một resource server chỉ đọc cache cũ.

Cần idempotency: xử lý lại cùng một sự kiện không được làm epoch tăng vô hạn hoặc mở lại grant. Sự kiện nên chứa version và danh tính cần thiết ở mức tối thiểu, không chứa mật khẩu hay hash.

### 13.3. Race giữa login, refresh và password change

Giả sử:

1. Refresh request đọc auth epoch = 8.
2. Password change tăng epoch lên 9 và commit.
3. Refresh request phát token dựa trên epoch 8.

Nếu resource server kiểm tra epoch hiện hành, token epoch 8 sẽ bị từ chối ngay khi kiểm tra thấy 9. Nếu resource server chỉ verify chữ ký, token mới vừa được phát **vẫn có thể hợp lệ**.

Cần thiết kế refresh issuance đồng bộ với thay đổi credential, ví dụ kiểm tra epoch ngay trước khi commit grant/token trong một transaction phù hợp hoặc chấp nhận rằng **token epoch cũ sẽ bị từ chối ở điểm sử dụng**. Không dựa vào một lần đọc epoch ở đầu request rồi coi trạng thái bất biến.

### 13.4. In-flight request sau khi đổi mật khẩu

Một API request đã được xác thực **trước** khi epoch tăng có thể đang thực thi thao tác dài. Thu hồi token thường ngăn **các lần kiểm tra xác thực mới**; nó không tự động hủy công việc đã bắt đầu hoặc đảo ngược một giao dịch đã hoàn tất.

Với thao tác đặc biệt nhạy cảm như chuyển tiền, đổi email, thay MFA hoặc thêm khóa API, cân nhắc **kiểm tra lại trạng thái phiên/epoch ngay trước hành động không thể đảo ngược** và quản lý transaction/authorization phù hợp.

Đừng tuyên bố “mọi request đang chạy bị hủy ngay” nếu hệ thống không có khả năng đó.

## 14. Trải nghiệm người dùng và thông báo bảo mật

### 14.1. Thông báo rõ phạm vi thu hồi

Người dùng cần biết liệu hệ thống:

- Đã đăng xuất mọi thiết bị khác hay chưa.
- Có giữ phiên hiện tại bằng một session **mới** hay không.
- Những ứng dụng/tích hợp nào không bị ảnh hưởng.
- Có cần đăng nhập lại trên mobile/desktop không.
- Có cảnh báo hoặc thao tác tiếp theo nếu nghi ngờ bị xâm nhập không.

Không cung cấp thông báo “thành công hoàn toàn” khi hệ thống chưa bảo đảm các access token cũ đã bị từ chối. Khi tồn tại cửa sổ TTL do kiến trúc JWT, cần phản ánh đúng cam kết an ninh và ưu tiên cải thiện nếu yêu cầu sản phẩm đòi thu hồi nhanh.

### 14.2. Thông báo qua kênh độc lập

Sau đổi mật khẩu, nên gửi thông báo bảo mật tới kênh được quản lý, **không chứa password, reset token hoặc session ID**. Nếu người dùng **không tự thực hiện** thay đổi, thông báo cần hướng dẫn bước xử lý sự cố và liên hệ hỗ trợ qua đường chính thức.

Không dùng đường thông báo để vô tình tiết lộ dữ liệu cá nhân qua địa chỉ chưa xác minh. Không tự động gửi credential mới trong email hay SMS.

### 14.3. Giữ khả năng phục hồi tài khoản

Thu hồi toàn bộ session mà không có một đường login/recovery an toàn có thể khiến người dùng bị khóa trong tình huống mạng lỗi hoặc MFA bị mất. Khi thiết kế, cần có:

- Quy trình re-login/recovery tin cậy và đủ xác thực.
- Cơ chế hỗ trợ người dùng bị mất thiết bị hoặc quyền truy cập MFA.
- Rate limit và kiểm soát chống account takeover trong luồng hỗ trợ.
- Kế hoạch xử lý sự cố khi token store, email hoặc IdP chưa đồng bộ.

**Không nới lỏng xác minh danh tính chỉ để giảm tỷ lệ lỗi sau thu hồi.**

## 15. Kiểm thử: thế nào là thu hồi thành công?

Cần kiểm thử không chỉ việc DB có `revoked_at`, mà là **hành vi xác thực thực tế** ở các endpoint dùng token.

| Kịch bản thử với tài khoản/credential giả lập | Kết quả mong đợi |
|---|---|
| Đổi password hợp lệ từ thiết bị A | Hash mới được tạo bằng salt mới; auth epoch tăng theo chính sách |
| Đăng nhập lại với password cũ | Bị từ chối sau commit; không có fallback |
| Đăng nhập với password mới | Thành công nếu account/MFA/policy hợp lệ |
| Dùng session ID cũ từ thiết bị B | Bị từ chối tại middleware theo chính sách |
| Dùng session ID cũ của chính A | Bị từ chối sau khi rotate, nếu hệ thống tạo phiên mới |
| Dùng refresh token cũ | Không xin được access token mới |
| Dùng access JWT cũ | Bị từ chối nếu yêu cầu immediate state-check; nếu TTL-only, xác minh chính xác cửa sổ còn hiệu lực theo cam kết |
| Gửi lại reset token đã dùng | Bị từ chối; token dùng một lần |
| Dùng hai reset request đồng thời với cùng token | Tối đa một yêu cầu thành công |
| Hai password-change request cùng version | Tối đa một cập nhật thành công; request còn lại conflict |
| Refresh token race với password change | Không thể dùng grant cũ để duy trì quyền sau thời điểm thu hồi được cam kết |
| Redis/session service không sẵn sàng | Không được “mở” quyền cho token epoch cũ do fallback thiếu an toàn |
| Một API pod cache epoch cũ | Kiểm tra giới hạn propagation; không tuyên bố immediate nếu còn stale cache |
| Account bị vô hiệu hóa sau password change | Token hiện hành không được vượt qua trạng thái account |
| User chọn giữ phiên A | A có session ID mới; phiên A cũ và thiết bị B không còn hiệu lực |
| User chọn logout all | Không giữ session A cũ; bước login tiếp theo cần xác thực |
| Rehash KDF tự động không đổi password | Không tăng auth epoch ngoài chủ đích, tránh logout hàng loạt không cần thiết |
| Đổi password khi có session do IdP cấp | Xác nhận chính sách IdP/SSO và phần nào app có thể thu hồi |

### 15.1. Kiểm thử tính nhất quán khi lỗi

Cần chủ động tạo lỗi **trong môi trường được cấp phép**:

1. Lỗi KDF hash sau khi verify mật khẩu cũ.
2. DB transaction fail trước commit.
3. DB commit thành công nhưng Redis/session-store không nhận sự kiện.
4. Outbox message gửi hai lần hoặc đến không theo thứ tự.
5. Kết nối client đứt sau commit nhưng trước khi nhận response.
6. Retry password change khi client không biết lần đầu đã thành công chưa.
7. Thay password cùng lúc một request login hoặc refresh đang chạy.

Đối với mọi trường hợp, hệ thống phải có **trạng thái nguồn đáng tin**, không cấp phiên từ thông tin cũ ngoài chính sách, và không vô tình khôi phục quyền truy cập của token đã thu hồi.

### 15.2. Metrics và audit cần thiết

- `password_change_success`, `password_change_conflict`, lỗi policy/reauth.
- `session_revocation_count` và số lượng session bị thu hồi.
- `refresh_revocation_count`, refresh token reuse detection.
- `stale_epoch_rejection` và số request token cũ bị từ chối.
- `revocation_event_lag`, outbox backlog và số lần retry.
- Độ trễ password KDF, login và refresh, CPU/RAM usage, KDF queue.
- Số sự cố reauthentication và khôi phục tài khoản.

Audit event cần ghi người thực hiện (theo danh tính nội bộ), thời điểm, phương thức xác thực, phạm vi thu hồi và kết quả **mà không chứa password, raw token, password hash hay OTP**. Kiểm soát quyền đọc audit và thời hạn lưu.

## 16. Tình huống thực hành: đổi password nhưng JWT cũ còn vào API

Một ứng dụng dùng:

- Argon2id để hash mật khẩu.
- Access JWT có thời hạn **30 phút**.
- Refresh token có thời hạn **30 ngày** và được lưu trong DB.
- Resource server tự verify chữ ký JWT, không tra DB hay kiểm tra `auth_epoch`.
- Khi người dùng đổi password, code chỉ cập nhật `password_hash`.

Một người dùng mất điện thoại, nghi người khác đã sao chép access JWT và refresh token, nên đổi mật khẩu trên laptop.

### 16.1. Phân tích

**Thứ nhất**, mật khẩu cũ không còn qua được login nếu hash đã đổi và verifier đúng.

**Thứ hai**, access JWT bị sao chép **vẫn có thể được resource server chấp nhận tới lúc `exp`**, vì chữ ký và hạn dùng không thay đổi. Nếu refresh token chưa bị thu hồi, đối thủ còn có thể tạo access token mới trong thời gian dài.

**Thứ ba**, việc đổi salt hoặc tăng cost Argon2id **không ảnh hưởng** đến session/JWT đã phát hành. Password hashing và quản lý phiên là hai lớp tách biệt.

### 16.2. Đề xuất xử lý

1. Thêm **auth epoch** trong dữ liệu tài khoản và gắn với token/session.
2. Khi đổi password có xác thực/step-up, cập nhật hash mới và tăng epoch nguyên tử.
3. Thu hồi refresh token family/grant cũ và kiểm tra epoch tại **refresh endpoint**.
4. Tại resource server, bổ sung state check/denylist/introspection theo yêu cầu thu hồi; không chỉ verify chữ ký.
5. Dùng access TTL ngắn như một **biện pháp giảm cửa sổ rủi ro**, không coi đó là thu hồi tức thời.
6. Nếu người dùng giữ phiên laptop, rotate session/token theo epoch mới; không dùng lại giá trị cũ.
7. Đảm bảo tất cả API và microservice thực hiện kiểm tra thống nhất; thử token cũ từ thiết bị B.
8. Theo dõi propagation, cache lag và lỗi hệ thống phân tán; bổ sung outbox nếu thu hồi ở store ngoài DB.

**Bài học:** thông báo “Đã đổi mật khẩu và đăng xuất mọi thiết bị” chỉ đáng tin nếu mỗi điểm xác minh token **thực sự từ chối** những token cũ trong phạm vi thời gian đã cam kết.

## 17. Các sai lầm phổ biến

| Sai lầm | Hậu quả | Cách khắc phục |
|---|---|---|
| “Đổi password hash tự động logout mọi phiên” | Session/access token cũ vẫn truy cập được | Revocation state/epoch và middleware kiểm tra |
| Chỉ xóa cookie trên thiết bị hiện tại | Bản sao cookie ở thiết bị khác vẫn hợp lệ | Thu hồi token phía server |
| Chỉ thu hồi access token mà không thu hồi refresh token | Refresh token có thể tạo token mới | Revoke family/grant và kiểm tra trạng thái refresh |
| Chỉ thu hồi refresh, bỏ qua access JWT dài hạn | JWT cũ còn dùng tới `exp` | State-check, denylist/introspection hoặc chấp nhận TTL rõ |
| Tăng auth epoch nhưng API không đối chiếu | Thay đổi DB không có tác dụng với bearer JWT | Bắt buộc check epoch tại mọi resource server |
| Cache epoch vô thời hạn | Token cũ được chấp nhận lâu hơn cam kết | Cache invalidation và TTL có giới hạn |
| Gộp đổi password và rehash cost với chính sách logout | Rehash ngầm làm mọi thiết bị bị đăng xuất | Tách credential version và auth epoch |
| Dùng timestamp độ phân giải thấp để revoke | Race, xử lý sai khi `iat` cùng giây | Monotonic auth epoch hoặc thiết kế thời gian chuẩn |
| Phát token mới trước khi transaction thành công | Token không khớp trạng thái chính thức, rối rollback | Gắn phát hành với commit và version |
| Chỉ dùng outbox mà hứa revoke immediate | Sự kiện còn nằm trong queue, API vẫn nhận token | State-check ở ranh giới tài nguyên |
| Tự động đăng xuất mà không có recovery | Khó phục hồi khi mất MFA/thiết bị | Quy trình recovery an toàn |
| Không thử logout trên nhiều service | Một microservice bỏ qua epoch | Kiểm thử end-to-end từng ranh giới |
| Log raw refresh/access token để debug | Token bị sao chép có thể bị lạm dụng | Log ID/metadata an toàn, redaction |
| Không xử lý token reset cũ | Link cũ vẫn có thể đổi mật khẩu lần nữa | One-time reset và invalidate generation |
| Bỏ qua in-flight request | Hành động nhạy cảm vẫn có thể hoàn tất sau revoke | Recheck authorization khi cần trước commit |

## 18. Checklist triển khai và câu hỏi tự kiểm tra

**Checklist:**

- [ ] Có sơ đồ các loại credential: session, access, refresh, remember-me, reset, magic link, API key/grant.
- [ ] Đã xác định chính sách cho đổi password chủ động, reset, logout-all và account takeover.
- [ ] Đổi password là sensitive action, có reauthentication/step-up, CSRF protection và rate limiting.
- [ ] Password mới được lưu bằng password KDF được phê duyệt, **salt mới**, cost theo chính sách.
- [ ] Cập nhật hash và tăng auth epoch nhất quán trong transaction; có conditional version check.
- [ ] Session server-side bị thu hồi hoặc từ chối dựa trên epoch; session ID cũ không được tái sử dụng.
- [ ] Refresh token family/grant cũ bị thu hồi, rotation/reuse detection hoạt động theo chính sách.
- [ ] JWT access token cũ không vượt qua điểm xác minh nếu yêu cầu thu hồi tức thời; mọi resource server có state check/denylist hoặc phương án tương đương.
- [ ] Reset token là single-use và các link cũ được vô hiệu hóa theo chính sách.
- [ ] Caching và event propagation có độ trễ được kiểm soát; outbox có retry/idempotency nếu cần.
- [ ] Lỗi DB/Redis/IdP không dẫn đến tự động chấp nhận token đã thu hồi.
- [ ] In-flight request và cạnh tranh login/refresh/password change đã được kiểm thử.
- [ ] Có cách giữ phiên hiện tại bằng **token mới** khi chính sách cho phép; không giữ session ID cũ.
- [ ] Có thông báo thay đổi bảo mật và recovery phù hợp nhưng không tiết lộ password/token.
- [ ] Audit/metrics theo dõi số token bị từ chối, độ trễ revoke, conflict và lỗi hệ thống.
- [ ] Không log plaintext password, hash nguyên vẹn, bearer token, OTP hoặc reset token.
- [ ] Có kiểm thử tích hợp từ nhiều thiết bị, nhiều API và qua môi trường phân tán.

**Câu hỏi tự kiểm tra:**

1. Vì sao đổi password hash trong DB không tự động làm một session cookie cũ hết hiệu lực?
2. Xóa cookie ở browser khác gì thu hồi session tại server?
3. Khi nào nên giữ phiên hiện tại, và tại sao cần rotate session ID sau password change?
4. `auth_epoch` giúp vô hiệu hóa token cũ thế nào? Mọi API phải làm gì để cơ chế có hiệu lực?
5. Vì sao chỉ thu hồi refresh token không đồng nghĩa access JWT đang lưu đã lập tức vô hiệu?
6. Nếu JWT được chấp nhận chỉ dựa trên chữ ký và `exp`, đổi password ở Auth service có ảnh hưởng gì ngay đến JWT đó?
7. Một cache epoch 5 phút gây nguy cơ gì khi hệ thống hứa “logout all immediately”?
8. Sự khác nhau giữa `credential_version` dùng cho rehash CAS và `auth_epoch` dùng cho logout là gì?
9. Vì sao số nguyên tăng đơn điệu có thể an toàn hơn so timestamp `password_changed_at` độ phân giải giây?
10. Transactional outbox giúp điều gì và **không bảo đảm** điều gì?
11. Nếu refresh request bắt đầu trước password change và phát token sau commit, cần xử lý race như thế nào?
12. Vì sao reset token phải được tiêu thụ nguyên tử và các link reset cũ có thể cần bị thu hồi?
13. Trong trường hợp nghi ngờ account takeover, những grant/token nào ngoài phiên web phải được rà soát?
14. Tại sao một thao tác nhạy cảm đang chạy có thể cần kiểm tra epoch lại trước khi commit?
15. Khi nào phải thông báo người dùng rằng một access token có thể còn hiệu lực trong cửa sổ TTL thay vì hứa đã thu hồi tức thì?
16. Vì sao tăng cost Argon2id cho cùng mật khẩu không thay thế việc thu hồi token hoặc đổi mật khẩu đã bị lộ?

**Ghi nhớ:** đổi mật khẩu an toàn gồm **hai mục tiêu độc lập nhưng liên quan**: (1) mật khẩu cũ không vượt qua bước password verification, nhờ tạo hash mới bằng salt/cost phù hợp; và (2) các **quyền truy cập đã cấp trước đó** không còn được chấp nhận theo chính sách, nhờ thu hồi session/refresh/reset token và kiểm tra trạng thái của access token. Chỉ một câu lệnh cập nhật `password_hash` hoặc một lần xóa cookie không thể thay thế toàn bộ công việc này.
