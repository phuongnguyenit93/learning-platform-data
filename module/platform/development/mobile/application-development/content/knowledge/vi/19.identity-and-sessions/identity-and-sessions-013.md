# Kiểm thử đăng nhập khi người dùng hủy chọn passkey, đổi thiết bị hoặc chuyển sang phương thức dự phòng

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **đăng ký passkey (registration)**, **xác thực bằng passkey (authentication/assertion)** và **thiết lập phiên đăng nhập trên máy chủ**.
2. Mô tả đường đi của một yêu cầu WebAuthn, vai trò của challenge, credential ID, relying party (RP), origin, chữ ký, user presence (UP) và user verification (UV).
3. Thiết kế **trạng thái đăng nhập** để người dùng hủy chọn credential mà không tạo phiên, không mất khả năng thử lại và không bị đẩy vào vòng lặp hộp thoại.
4. Kiểm thử việc chuyển sang **thiết bị thử thứ hai**, ghi nhận passkey có khả dụng hay không, đồng thời cung cấp phương thức dự phòng an toàn khi cần.
5. Ngăn kết quả về trễ từ **luồng passkey đã bị thay thế** ghi đè phương thức đăng nhập mới hoặc phiên hiện hành.
6. Tạo và xác minh **challenge mới, chỉ dùng một lần** tại máy chủ; từ chối assertion gửi lại sau khi đã xử lý mà không mở thêm phiên.
7. So sánh **Android Credential Manager** và **Apple AuthenticationServices** theo cùng một bộ ca và bằng chứng nghiệm thu.
8. Phân biệt user cancel, no credential, OS/provider error, network timeout, verification failure và credential hết hạn/không hợp lệ.
9. Viết Kotlin/Swift ở đúng ranh giới: SDK hệ thống lấy kết quả credential, backend xác minh, session coordinator quyết định có áp kết quả cho luồng hiện hành.
10. Lập **sơ đồ tương tác, bảng trạng thái của từng ca**, cùng nhật ký tối thiểu chỉ có **mã ca, loại kết quả và thời gian**, không chứa dữ liệu xác thực.

**Phạm vi mô-đun:** Bài thuộc chương **Danh tính và phiên** của **MOBILE_APPLICATION_DEVELOPMENT**. Các kiến thức cũng áp dụng cho luồng ứng dụng Android/iOS có vòng đời màn hình, chuyển tác vụ, mạng chập chờn và login nhiều phương thức. Passkey là một lựa chọn AuthN; ứng dụng vẫn cần phân quyền tài nguyên sau đăng nhập.

**Tình huống thực hành được giao — mã dang-nhap-bang-passkey:** Dùng **tài khoản thử A** và **hai thiết bị thử**; chuẩn bị **máy chủ thử** có khả năng phát yêu cầu mới, xác minh phản hồi và đánh dấu yêu cầu đã dùng. Đối chiếu hai cột **Credential Manager** và **AuthenticationServices**. Năm ca là: **tạo passkey và đăng nhập thành công**, **hủy trong hộp thoại chọn tài khoản**, **đổi thiết bị**, **thay phương thức đăng nhập giữa chừng**, **gửi lại phản hồi đã được xử lý**. Kết quả nộp gồm **sơ đồ tương tác và bảng trạng thái từng ca**. Nhật ký chỉ lưu **mã ca, loại kết quả, thời gian**; **không lưu dữ liệu xác thực**.

## 1. Vì sao chỉ kiểm tra đăng nhập thành công là chưa đủ?

Một bài test happy path thường làm như sau:

~~~text
Mở ứng dụng
→ Chạm "Đăng nhập bằng passkey"
→ Chọn tài khoản
→ Xác nhận bằng hệ thống
→ Vào Dashboard
~~~

Luồng này chưa kiểm chứng:

- Người dùng bấm **Hủy** trong hộp thoại: app có vô tình tạo session không?
- Người dùng chưa có passkey trên thiết bị: app có đường dự phòng không?
- Passkey có trên thiết bị thứ nhất nhưng **không hiện ở thiết bị thứ hai**: app có giải thích được không?
- Trong lúc OS đang xử lý passkey, người dùng chọn **phương thức đăng nhập khác**: kết quả cũ có thể quay lại và thay phiên mới?
- Một assertion hợp lệ được gửi lại lần hai: server có **từ chối replay** hay cấp thêm session?
- Máy chủ xác minh thất bại nhưng UI đã mở Dashboard: app có vượt ranh giới AuthN không?
- Passkey được tạo thành công nhưng chưa đăng nhập: app có nhầm **registration success** với **authentication success**?

**Tiêu chí gốc:** Một phiên tài khoản A chỉ được mở **sau khi máy chủ xác minh thành công kết quả đăng nhập hiện hành**. UI, SDK hệ thống hay sinh trắc học cục bộ không được tự phát hành phiên thay máy chủ.

## 2. Passkey, WebAuthn và phiên là ba tầng khác nhau

| Tầng | Đối tượng làm việc | Vai trò |
| --- | --- | --- |
| **Passkey credential** | Bộ khóa, credential ID, user handle, provider/authenticator | Chứng minh quyền sử dụng khóa riêng với RP |
| **WebAuthn ceremony** | Challenge, options, client data, authenticator data, signature | Máy chủ kiểm tra một đăng ký hoặc assertion cụ thể |
| **Ứng dụng / session** | Account A, session ID/token, quyền dữ liệu, UI routing | Chỉ mở phiên sau quyết định AuthN của server |

Một passkey thường gắn với **RP ID** và có khóa riêng được quản lý bởi authenticator hoặc nhà cung cấp passkey. Máy chủ lưu khóa công khai/metadata cần thiết để kiểm chứng assertion; app không cần đọc khóa riêng.

### 2.1. Registration khác authentication

**Registration — tạo passkey:**

1. Máy chủ biết tài khoản thử A đã được chuẩn bị theo hợp đồng.
2. Máy chủ phát **creation options** với challenge mới và thông tin RP/user.
3. OS/provider tạo credential và trả **registration response**.
4. Máy chủ xác minh response, RP/origin/challenge và chính sách đăng ký.
5. Máy chủ liên kết credential với **tài khoản A**.

**Authentication — đăng nhập:**

1. Máy chủ phát **request options** với challenge mới.
2. OS/provider tìm credential phù hợp, yêu cầu user presence/verification nếu cần.
3. Provider trả **assertion**, có chữ ký tương ứng khóa riêng.
4. Máy chủ dùng khóa công khai đã đăng ký để xác minh assertion và challenge.
5. Máy chủ xác định account A và **phát session** nếu mọi kiểm tra đạt.

**Đừng suy:** tạo passkey xong nghĩa là có thể mở ngay một phiên đăng nhập mới. Trong thực tế, bước đăng ký có thể diễn ra bên trong một phiên thiết lập tài khoản đã tồn tại. Để kiểm thử yêu cầu của bài, hãy **đặt lại/đóng phiên thiết lập trước ca đăng nhập mới**, tránh nhầm session cũ với session vừa được cấp sau xác minh.

## 3. Những trường dữ liệu bảo mật cần hiểu, không đưa vào log

| Dữ liệu | Ý nghĩa | Nơi xử lý |
| --- | --- | --- |
| **Challenge** | Giá trị ngẫu nhiên mới gắn với một ceremony, có hạn dùng | Server phát, server so khớp |
| **Credential ID** | Tham chiếu credential đã đăng ký | Authenticator/provider và server |
| **Public key** | Xác minh signature; liên kết account | Server lưu |
| **Private key** | Tạo signature, không tiết lộ cho app/server | Authenticator/passkey provider |
| **clientDataJSON** | Chứa type, challenge, origin và dữ liệu client | Server xác minh |
| **authenticatorData** | Gồm RP ID hash, flags và thông tin authenticator | Server xác minh |
| **Signature** | Bằng chứng cryptographic của assertion | Server xác minh |
| **User handle** | Định danh opaque liên quan account theo WebAuthn | Server kiểm tra mapping |
| **Session token/cookie** | Credential truy cập ứng dụng sau AuthN | Server phát, client bảo vệ |

**Lưu ý dữ liệu:** Credential ID và challenge không phải password, nhưng đều là **dữ liệu xác thực/định danh kỹ thuật** không cần đưa vào nhật ký thực hành. Không lưu raw assertion, clientDataJSON, authenticatorData, signature, passkey metadata, token hay ảnh hộp thoại chứa tài khoản.

### 3.1. User presence và user verification

- **UP — User Presence:** có tín hiệu người dùng hiện diện với authenticator.
- **UV — User Verification:** authenticator đã kiểm tra người dùng bằng một phương thức được hỗ trợ, ví dụ PIN/sinh trắc học.

Không suy “Face ID thành công” đồng nghĩa server đã tạo session. Xác minh ở thiết bị là một **bước** của quá trình; máy chủ vẫn cần xác minh WebAuthn response.

## 4. Ranh giới tin cậy: không trao quyền cho callback hệ điều hành

~~~mermaid
sequenceDiagram
    actor U as Tài khoản thử A
    participant APP as Ứng dụng Android/iOS
    participant OS as Credential Manager / AuthenticationServices
    participant SERVER as Máy chủ thử
    U->>APP: Bấm Đăng nhập bằng passkey
    APP->>SERVER: Bắt đầu assertion flow
    SERVER-->>APP: Flow ID + challenge/options mới
    APP->>OS: Mở chọn credential với request options
    OS->>U: Chọn credential / xác minh tại thiết bị
    U-->>OS: Xác nhận
    OS-->>APP: Assertion response
    Note over APP: CHƯA có session
    APP->>SERVER: Gửi assertion + flow ID
    SERVER->>SERVER: Verify challenge, signature, origin, RP, flags
    SERVER->>SERVER: Mark challenge used theo cơ chế nguyên tử
    SERVER-->>APP: Verified account A + session result
    APP->>APP: Kiểm tra flow còn hiện hành
    APP-->>U: Mở phiên A
~~~

**Bất biến:** SDK trả assertion chỉ có nghĩa client đã nhận **vật liệu cần máy chủ xác minh**, không phải đã xác thực thành công. Cách triển khai kiểu “hễ delegate trả credential thì vào Dashboard” là lỗi bảo mật.

## 5. Máy chủ thử cần quản lý challenge một lần

Máy chủ thử trong bài phải có ba khả năng được giao: **phát yêu cầu mới**, **xác minh phản hồi** và **đánh dấu yêu cầu đã dùng**.

Một mô hình state:

~~~mermaid
stateDiagram-v2
    [*] --> ISSUED: Phát challenge mới
    ISSUED --> VERIFYING: Nhận assertion thuộc flow
    VERIFYING --> USED: Xác minh hợp lệ và commit
    VERIFYING --> REJECTED: Không hợp lệ
    ISSUED --> INVALIDATED: Luồng bị thay thế/hủy
    ISSUED --> EXPIRED: Quá hạn
    USED --> REPLAY_REJECTED: Nhận lại phản hồi
    INVALIDATED --> REPLAY_REJECTED: Nhận phản hồi tới muộn
    EXPIRED --> REPLAY_REJECTED: Nhận phản hồi quá hạn
~~~

### 5.1. Server lưu gì cho một flow?

Có thể lưu **tạm trong test environment**, không xuất ra nhật ký bài tập:

~~~text
AuthAttempt:
    flowId
    challengeDigest hoặc challenge được bảo vệ trong storage
    expectedRpId
    expectedOriginPolicy
    accountHint nếu flow yêu cầu
    createdAt / expiresAt
    status: ISSUED | USED | INVALIDATED | EXPIRED | REJECTED
    method: PASSKEY
    sessionGeneration hoặc owner flow context
~~~

Challenge phải mới, khó đoán và có thời hạn. Dữ liệu lưu trong server-side test store có thể cần thiết để xác minh; điều đó **khác** với ghi credential/challenge vào nhật ký bài nộp.

### 5.2. Dấu USED phải được xác nhận an toàn trước replay

Mẫu **không an toàn**:

~~~text
if challenge.status == ISSUED:
    verifySignature()
    createSession()
    challenge.status = USED
~~~

Nếu hai request assertion giống nhau đến đồng thời, cả hai có thể đọc ISSUED, rồi cả hai cùng tạo session.

Một contract tốt hơn:

~~~text
1. Load flow theo flowId, xác minh thời hạn, method, RP, account.
2. Verify WebAuthn assertion theo chính sách.
3. Trong transaction/atomic compare-and-set:
     chỉ chuyển ISSUED → USED một lần;
     gắn kết quả verification với một session issuance duy nhất.
4. Nếu trạng thái không còn ISSUED:
     không tạo thêm session; trả lỗi replay/superseded/expired.
5. Chỉ trả session result khi commit của server thành công.
~~~

**Phạm vi một lần** là theo **challenge/authentication flow**, không phải theo passkey: cùng passkey có thể được dùng cho **lần đăng nhập mới với challenge mới**.

### 5.3. Sự cố server commit nhưng response mất

Nếu server đã đánh dấu challenge USED và tạo session nhưng response thất lạc, app có thể không có phiên dù server đã xử lý. **Không được** tạo thêm phiên bằng cách phát lại cùng assertion. Có thể cho người dùng chủ động **bắt đầu luồng mới với challenge mới** hoặc dùng giao thức recovery đã được thiết kế an toàn. Không tự “bỏ kiểm tra replay để cải thiện UX”.

## 6. Máy chủ xác minh gì trong registration?

Tạo passkey là một WebAuthn registration ceremony, không chỉ là API lưu public key do client gửi.

Server cần đối chiếu theo WebAuthn và chính sách thực tế:

1. Flow/challenge đăng ký **mới, đúng tài khoản A và chưa bị dùng**.
2. clientDataJSON có **type phù hợp với registration**, challenge và origin hợp lệ.
3. RP ID hash, flags và các yêu cầu về user presence/verification.
4. Credential public key, credential ID và các trường authenticator data hợp lệ.
5. Attestation nếu chính sách sản phẩm yêu cầu, không tự tuyên bố phải có attestation phần cứng cho mọi passkey.
6. Credential không bị liên kết sai hoặc chiếm đoạt account khác.
7. Có ràng buộc RP/app–domain đúng cấu hình.
8. Lưu credential mapping vào account A chỉ sau khi hoàn tất các kiểm tra.
9. Đánh dấu registration challenge used theo một thao tác đồng bộ có kiểm soát.

**Thực hành:** Sau khi tạo, kiểm tra **credential được lưu tại server** theo công cụ test được cấp quyền; không cần và không được xuất private key hoặc raw registration response ra báo cáo.

## 7. Máy chủ xác minh gì trong authentication?

Với assertion sign-in, backend thường cần:

- **type** trong clientDataJSON là ceremony authentication phù hợp.
- **challenge** trùng yêu cầu đang ISSUED và chưa hết hạn.
- **origin** thuộc danh sách origin được tin cậy, theo loại client/platform.
- **RP ID hash** trong authenticatorData đúng RP ID được mong đợi.
- **UP bit** hợp lệ; **UV bit** khi policy yêu cầu user verification.
- **signature** hợp lệ theo public key đã đăng ký cho credential đó.
- Credential ID và user handle được ánh xạ **đúng account A** theo chính sách.
- Credential/account không bị thu hồi, khóa hoặc vô hiệu hóa.
- Challenge được chuyển **ISSUED → USED một lần** trước hoặc nguyên tử cùng quyết định phát session.
- Auth flow vẫn hợp lệ, không phải flow cũ đã bị thay thế.
- Session phát hành gắn đúng account và thuộc tính cần thiết.

**Đặc biệt với synced passkeys:** signature counter có thể bằng **0 hoặc không tăng** tùy authenticator/provider. Không dùng quy tắc “counter phải tăng trong mọi trường hợp” như tiêu chí tuyệt đối. Hãy theo hướng dẫn WebAuthn và risk policy của backend.

### 7.1. Android native origin có thể khác web origin

Khi ứng dụng native dùng passkey, server phải biết **origin hợp lệ cho native app** theo cấu hình Android/provider và Digital Asset Links. Không hardcode chỉ một origin HTTPS nếu integration native cần dạng Android app origin được công bố trong tài liệu nền tảng. Không mở rộng origin allowlist tùy tiện để làm test pass.

### 7.2. iOS associated domain

Trên hệ Apple, native passkey cần cấu hình **Associated Domains** với dịch vụ **webcredentials** cho RP domain, cùng cấu hình phía website tương ứng. Việc hộp thoại hiển thị không thay backend kiểm chứng RP/origin.

## 8. Bất biến cần giữ trong mọi ca kiểm thử

| Bất biến | Điều kiện PASS |
| --- | --- |
| **I1. Session sau server verify** | Không mở session chỉ vì SDK trả credential |
| **I2. Đúng account** | Session kết thúc bằng account A trong ca thành công |
| **I3. Challenge mới** | Mỗi flow đăng nhập mới có một challenge mới |
| **I4. Challenge dùng một lần** | Replay không tạo thêm session |
| **I5. Cancel không phải login** | Đóng picker không tạo session mới |
| **I6. Chủ động thử lại** | Sau cancel người dùng tự bấm thử lại, không bị ép bật picker |
| **I7. Flow cũ không ghi đè** | Callback/response tới trễ bị loại khi flow đã superseded |
| **I8. Thiết bị thứ hai không được giả định sẵn passkey** | Ghi rõ khả dụng/không khả dụng; có fallback khi cần |
| **I9. Fallback có AuthN độc lập** | Không cấp session chỉ vì chọn phương thức khác |
| **I10. AuthN không thay AuthZ** | API nghiệp vụ vẫn kiểm tra quyền account A |
| **I11. Bảo mật log** | Chỉ mã ca, loại kết quả, thời gian |
| **I12. Dữ liệu test không trộn production** | Server/test account và credential được cô lập |

**Điều kiện chặn phát hành:** Vi phạm I1, I2, I4, I5 hoặc I7 thường là lỗi nghiêm trọng trong luồng danh tính; cần xử lý theo chính sách release gate của sản phẩm.

## 9. Chuẩn bị môi trường thực hành theo dữ kiện được giao

Chỉ cần các tài nguyên:

- **Tài khoản thử A** đã được chuẩn bị hợp lệ.
- **Hai thiết bị thử**, có thể đặt nhãn vận hành nội bộ **Thiết bị 1** và **Thiết bị 2**.
- **Máy chủ thử** có khả năng phát challenge mới, xác minh response và đánh dấu challenge đã dùng.
- Ứng dụng Android sử dụng **Credential Manager** khi chạy nhánh Android.
- Ứng dụng Apple sử dụng **AuthenticationServices** khi chạy nhánh iOS.
- Một **phương thức đăng nhập dự phòng hợp lệ theo chính sách** để thử khi cần; không mặc định một phương thức cụ thể nếu hệ thống chưa được cấu hình.

**Không bắt buộc** hai thiết bị phải cùng OS, cùng provider hoặc cùng tài khoản đồng bộ passkey. Mục đích là **quan sát được sự khác biệt khả dụng**, không ép cả hai có kết quả giống nhau.

### 9.1. Phân tách bằng chứng và dữ liệu nhạy cảm

Có thể ghi ở **bảng kiểm thủ công**:

- Ca nào đang thử;
- Platform nào;
- State mong đợi ở từng bước;
- UI có cho hủy, thử lại và dùng fallback không;
- Server có cấp session hay không theo tín hiệu kết quả **không tiết lộ credential**.

**Nhật ký thực hành** chỉ ghi:

~~~text
case_id | result_type | timestamp
~~~

Không ghi:

- Mã challenge hoặc flow ID thật;
- Passkey credential ID / public key / private key;
- WebAuthn response hay chữ ký;
- Access/refresh token/cookie;
- Số điện thoại/email tài khoản A;
- Ảnh hộp thoại chọn tài khoản có thông tin cá nhân;
- Payload request/response xác thực;
- Dữ liệu sinh trắc học hay PIN của thiết bị.

Ngay cả trong môi trường test, không lưu raw credential vào console, crash logs, analytics, tracing hoặc ảnh quay màn hình để nộp bài.

## 10. Tiền điều kiện Android: Credential Manager

Android Credential Manager có thể xử lý đăng ký và đăng nhập với passkeys trong một lớp giao diện credential hệ thống.

### 10.1. Kiểm tra trước khi chạy ca

1. Dự án có thư viện **AndroidX Credentials** tương thích với OS và integration được chọn.
2. Thiết bị có credential provider được hỗ trợ, đã cấu hình sử dụng passkey.
3. Backend có WebAuthn RP ID, challenge endpoint và credential storage.
4. Thiết lập **Digital Asset Links** liên kết domain với package name/signing certificate đúng build test.
5. Registration options/sign-in request options đúng JSON/schema và RP ID.
6. Ứng dụng có màn hình chưa đăng nhập, nút passkey, thông báo hủy và đường thử lại.
7. Có phương thức dự phòng đã được backend cấu hình, nếu test đòi hỏi.
8. Không giữ session cũ trong test đăng nhập mới.

**Một lỗi Digital Asset Links hoặc provider config có thể giống lỗi user cancel.** Phải phân biệt theo tình huống, exception và quan sát thực tế; không mặc định mọi cancellation-classified exception luôn do người dùng chạm Hủy.

### 10.2. Các nhánh kết quả nên phân biệt

- **Credential returned:** đã nhận registration response hoặc assertion JSON, **chưa phải session**.
- **Cancellation:** người dùng đóng/cancel prompt hoặc provider trả trạng thái không được chấp thuận.
- **NoCredential:** không có credential phù hợp/khả dụng.
- **Provider/config unsupported:** provider không được cấu hình, thiết bị/SDK không hỗ trợ hoặc lỗi cấu hình.
- **Transport/server verification failure:** SDK thành công nhưng server từ chối.
- **Stale/superseded flow:** kết quả không còn thuộc flow hiện hành.

## 11. Tiền điều kiện iOS: AuthenticationServices

Ở nhánh iOS, thường dùng **ASAuthorizationPlatformPublicKeyCredentialProvider** và **ASAuthorizationController**.

### 11.1. Kiểm tra trước khi chạy ca

1. RP ID của app và website nhất quán.
2. Associated Domains chứa cấu hình **webcredentials** phù hợp.
3. Apple App Site Association và entitlement được thiết lập theo hướng dẫn.
4. Controller được giữ sống qua callback, có delegate và presentation context provider.
5. Request registration hoặc assertion nhận **challenge từ server**, không tự phát sinh một challenge khác trên app.
6. Delegate phân biệt authorization thành công và lỗi/hủy.
7. Backend thực hiện xác minh WebAuthn, không tin delegate một mình.
8. Khi người dùng đổi phương thức, callback cũ không được ghi đè session hiện hành.

**Lưu ý:** iOS Simulator hữu ích để kiểm tra UI ở một số cấu hình, nhưng những yêu cầu về provider, passkey sync/cross-device và hành vi hệ thống nên được xác nhận trên **thiết bị thử thực**, theo tính năng OS hỗ trợ.

### 11.2. Kết quả của delegate

- **Registration credential:** phải gửi server để xác minh và lưu public key.
- **Assertion credential:** phải gửi server để xác minh và chỉ sau đó mới tạo session.
- **Authorization error/cancel:** không tạo session. Phân loại theo error code và tình huống.
- **Callback tới muộn:** phải kiểm tra flow generation trước khi áp kết quả.

## 12. Bảng đối chiếu hai cột theo yêu cầu thực hành

| **Credential Manager (Android)** | **AuthenticationServices (iOS)** |
| --- | --- |
| Dùng **CredentialManager** để tạo/lấy credential. | Dùng **ASAuthorizationPlatformPublicKeyCredentialProvider** để tạo request và **ASAuthorizationController** để thực hiện. |
| Tạo passkey: **CreatePublicKeyCredentialRequest** chứa registration options JSON từ server. | Tạo passkey: **createCredentialRegistrationRequest(challenge:name:userID:)** từ server options. |
| Đăng nhập: **GetPublicKeyCredentialOption** trong **GetCredentialRequest**. | Đăng nhập: **createCredentialAssertionRequest(challenge:)**. |
| Kết quả đăng nhập có thể là **PublicKeyCredential.authenticationResponseJson**. | Kết quả đăng nhập là **ASAuthorizationPlatformPublicKeyCredentialAssertion** và những trường WebAuthn của nó. |
| Xử lý **GetCredentialCancellationException** và nhóm lỗi provider; không tự tạo session. | Xử lý **ASAuthorizationControllerDelegate.didCompleteWithError**, trong đó có trường hợp canceled; không tự tạo session. |
| Phân biệt **NoCredentialException** với hủy khi người dùng chủ động đóng picker. | Phân biệt không có credential/không thể đưa ra lựa chọn với thao tác người dùng chủ động hủy, theo callback và UI. |
| Cấu hình **Digital Asset Links** giữa app và RP domain. | Cấu hình **Associated Domains/webcredentials**. |
| Thiết bị 2 có thể có passkey qua provider sync hoặc cơ chế cross-device theo khả năng thực tế. | Thiết bị 2 có thể có passkey qua provider/iCloud Keychain hoặc cơ chế tương ứng nếu đã cấu hình. |
| Sau hủy, app cho nút **Thử lại** hoặc **Phương thức khác**. | Sau hủy, app cho nút **Thử lại** hoặc **Phương thức khác**. |
| Kết quả SDK được gửi về server; chỉ server xác minh mới tạo session A. | Kết quả delegate được gửi về server; chỉ server xác minh mới tạo session A. |
| Luồng cũ phải bị loại khi user chọn phương thức khác hoặc generation đổi. | Luồng cũ phải bị loại khi user chọn phương thức khác hoặc scene/session thay đổi. |
| Không lưu credential JSON, token hoặc challenge trong nhật ký. | Không lưu assertion, signature, challenge, token trong nhật ký. |

**Hai cột này là đối chiếu khái niệm, không phải các class có thể thay thế 1:1.** Android và iOS có mô hình provider, callback, lifecycle và khả năng thiết bị khác nhau.

## 13. Ca cốt lõi 1 — Tạo passkey và đăng nhập thành công

**Tiền điều kiện:** tài khoản thử A có thể hoàn thành bước tạo passkey trên một trong hai nhánh platform; máy chủ thử phát và xác minh registration challenge mới. Khi đo phiên đăng nhập mới, bảo đảm không nhầm một session setup có từ trước.

### 13.1. Trình tự

1. App yêu cầu **registration options** cho A.
2. OS/provider tạo passkey và trả registration response.
3. Server xác minh registration rồi lưu credential cho A.
4. Kiểm tra app ở trạng thái **chưa có phiên đăng nhập mới** theo mục tiêu test.
5. Bắt đầu **một authentication flow mới** với challenge mới.
6. Người dùng chọn credential phù hợp và xác nhận.
7. App nhận assertion nhưng **chưa mở Dashboard**.
8. App gửi assertion của flow hiện hành đến server.
9. Server xác minh và đánh dấu challenge đã dùng.
10. Chỉ sau response xác minh thành công, client mới nhận session A và chuyển UI.

**PASS:** session A không tồn tại trước bước server verify thành công; sau đó đúng A được đăng nhập. **FAIL:** SDK callback tự mở session, server bỏ qua challenge/signature, hoặc session thuộc người khác.

### 13.2. Tách hai loại thành công

~~~text
Registration verified:
  "Passkey đã được tạo/đăng ký"
  != "đã đăng nhập bằng passkey"

Authentication verified:
  "Phiên A có thể được mở"
~~~

Nhiều ứng dụng thực hỗ trợ “create passkey while logged in”. Khi đó phải đặc biệt phân biệt **session cũ để đăng ký** với **session mới được cấp bởi passkey sign-in**.

## 14. Ca cốt lõi 2 — Hủy trong hộp thoại chọn tài khoản

**Mục tiêu:** người dùng chủ động hủy lựa chọn mà không bị coi là đăng nhập thành công hay lỗi hệ thống nghiêm trọng.

### 14.1. Trình tự

1. Bắt đầu authentication flow có challenge mới.
2. OS/provider hiện màn hình chọn credential/tài khoản.
3. Người dùng chọn **Hủy/Đóng** theo UI hệ thống.
4. SDK trả trạng thái cancellation phù hợp.
5. Coordinator kết thúc flow cũ, không đặt session mới.
6. App giữ màn hình chưa đăng nhập; có nút **Thử lại** và đường dự phòng.
7. Nếu user tự chọn Thử lại, app yêu cầu **challenge mới**, không tái dùng challenge cũ.

**PASS:** không có session mới; người dùng tự bấm được thử lại. **FAIL:** tự động bật lại prompt liên tục, chuyển sang Dashboard, đăng nhập bằng một account cũ hoặc xóa dữ liệu bản nháp không liên quan.

### 14.2. Hủy không phải NoCredential

- Người dùng **đã thấy hộp thoại và bấm Hủy** là hành vi user intent rõ.
- SDK báo cancellation-classified error trong trường hợp kỹ thuật/phân quyền provider cũng có thể xảy ra.
- Không có credential phù hợp là **NoCredential**, không nhất thiết user cancel.
- Lỗi Digital Asset Links/Associated Domains có thể khiến provider không trả kết quả; cần debug cấu hình.

**Không tự mở lại hộp thoại trên nhánh hủy.** Chỉ chạy lại khi có hành động chủ động hoặc flow sản phẩm được người dùng cho phép.

## 15. Ca cốt lõi 3 — Đổi thiết bị

**Tiền điều kiện:** đã đăng ký passkey cho A trên **Thiết bị 1**. Dùng **Thiết bị 2** để kiểm tra khả năng truy cập passkey, không mặc định kết quả.

### 15.1. Ba khả năng cần phân biệt

1. **Passkey được đồng bộ:** nếu provider/account/configuration hỗ trợ và credential đã có, Thiết bị 2 có thể hiển thị passkey đó.
2. **Cross-device authentication:** platform/provider có thể cho dùng passkey của thiết bị khác qua cơ chế được hỗ trợ, thường có xác nhận ở thiết bị giữ passkey; không đồng nhất với passkey đã được copy sang Thiết bị 2.
3. **Không có passkey khả dụng:** do provider, tài khoản đồng bộ, thiết bị, key dạng device-bound, khả năng OS hoặc cài đặt. App phải cho **phương thức dự phòng** đã được hệ thống hỗ trợ.

**Không có nguyên tắc “cứ đổi thiết bị thì passkey phải hiện”.** Hãy ghi **thực tế quan sát**, không ghi “fail” chỉ vì thiết bị thứ hai không có credential nếu sản phẩm đã cho fallback phù hợp.

### 15.2. Khi fallback được sử dụng

- Người dùng chọn phương thức dự phòng hợp lệ.
- Phương thức đó phải có **bằng chứng xác thực riêng** tại server.
- Nếu server xác minh thành công, session A có thể được tạo.
- Không tái sử dụng assertion chưa hoàn tất hoặc challenge cũ của passkey.
- Không để thiếu credential khiến app tự chuyển thành **đã đăng nhập**.

**PASS:** kết quả có/không có passkey trên Thiết bị 2 được ghi rõ trong bảng trạng thái; đường fallback hoạt động khi cần; không có session chưa được xác minh.

## 16. Ca cốt lõi 4 — Thay phương thức đăng nhập giữa chừng

Ví dụ user mở passkey picker nhưng đổi sang phương thức dự phòng.

### 16.1. Tại sao đây là race condition?

~~~mermaid
sequenceDiagram
    actor U as User
    participant APP as UI / Flow coordinator
    participant OS as Passkey provider
    participant SERVER as Auth server
    U->>APP: Chọn passkey
    APP->>SERVER: Start flow F1
    SERVER-->>APP: Challenge F1
    APP->>OS: Mở passkey picker F1
    U->>APP: Chọn phương thức dự phòng
    APP->>APP: Supersede F1, generation tăng
    APP->>SERVER: Invalidate F1 khi khả dụng
    APP->>SERVER: Start fallback flow F2
    SERVER-->>APP: Challenge / điều kiện F2
    OS-->>APP: Assertion F1 về muộn
    APP->>APP: F1 không còn current → bỏ
    U->>APP: Hoàn thành phương thức dự phòng
    APP->>SERVER: Verify F2
    SERVER-->>APP: Verified F2 + session A
    APP-->>U: Chỉ áp session F2
~~~

**Không chỉ disable nút passkey.** Cần chống callback/server result đến muộn:

- **Client flow generation:** mỗi lần bắt đầu/chọn phương thức mới, cấp generation mới; callback phải mang context và so với generation hiện tại.
- **Server flow ID:** mỗi challenge gắn một flow/method; khi chuyển phương thức, invalidation/revocation theo contract và không cấp session từ flow cũ đã bị superseded.
- **Cancellation có hợp tác:** UI/provider có thể không dừng ngay; **bỏ kết quả cũ** là lớp phòng vệ độc lập.
- **Session storage:** thao tác ghi session vào kho credential phải **atomic và gắn flow hiện hành**.
- **Race server commit:** nếu server đã cấp session cho F1 sát lúc chuyển, client phải có chính sách từ chối áp kết quả F1 và revoke/cleanup phiên lỗi thời nếu cần.

### 16.2. Hai hướng đến cùng mục tiêu

**Hướng A — Fallback hoàn tất trước:** mọi callback F1 đến sau bị bỏ; chỉ dùng session F2.

**Hướng B — Assertion F1 tới trước nhưng server chưa xác minh:** đánh dấu F1 superseded; không gọi verify F1 hoặc server từ chối F1; fallback tiếp tục.

**PASS:** sau khi chọn phương thức khác, không có kết quả passkey cũ nào thay session đã chọn, không lộ account hoặc rơi vào màn hình sai.

## 17. Ca cốt lõi 5 — Gửi lại phản hồi đã được xử lý

Đây là test **replay** trong máy chủ thử đã cho phép phát request và đánh dấu used.

### 17.1. Trình tự kiểm thử an toàn

1. Dùng **test harness có quyền** tạo challenge mới và tiến hành một assertion hợp lệ.
2. Server verify và **đánh dấu challenge USED**.
3. Test harness gửi lại **cùng phản hồi đã xử lý** ở môi trường thử, không ghi response này vào log.
4. Server nhận ra challenge/flow không còn ISSUED.
5. Server **từ chối replay**, không tạo session bổ sung.
6. Một **lần đăng nhập mới hợp lệ** phải yêu cầu challenge mới, không tái dùng response cũ.

**PASS:** sau replay, số session mới được phát từ challenge đã dùng **không tăng**. **FAIL:** server phát session thứ hai, hoặc chỉ dựa vào signature hợp lệ mà bỏ qua one-time challenge state.

### 17.2. Replay khác retry mạng thông thường

Một assertion response không phải lệnh idempotent có thể phát lại vô hạn:

- Khi assertion đã được chấp nhận và challenge used, gửi lại phải bị từ chối hoặc xử lý theo một **recovery contract không phát thêm session**.
- Nếu response máy chủ của lần đầu bị mất, UX phù hợp có thể là **bắt đầu đăng nhập mới với challenge mới**.
- Không dùng cùng challenge cho nhiều lần đăng nhập mới.
- Không cần và **không được** lưu raw assertion trong báo cáo bài học.

## 18. Bảng năm ca: quan sát Credential Manager và AuthenticationServices

| Ca được giao | **Credential Manager** | **AuthenticationServices** |
| --- | --- | --- |
| **PK01 — Tạo passkey và đăng nhập** | Tạo credential qua CreatePublicKeyCredentialRequest, sau đó get assertion; kiểm tra app chỉ vào phiên A sau server verification. | Tạo registration request, rồi assertion request; delegate success không tự tạo session trước server verification. |
| **PK02 — Hủy chọn tài khoản** | Người dùng đóng picker; ứng dụng phân loại cancellation, không tạo session, cho chủ động thử lại. | Người dùng đóng authorization sheet; xử lý lỗi/cancel trong delegate, không tạo session và vẫn có nút thử lại. |
| **PK03 — Đổi thiết bị** | Ghi rõ passkey có trong provider trên Thiết bị 2 không; nếu không có, chuyển fallback phù hợp. | Ghi rõ passkey có qua nhà cung cấp/Apple ecosystem/cross-device không; nếu không, chuyển fallback phù hợp. |
| **PK04 — Thay phương thức giữa chừng** | Flow passkey F1 bị superseded; callback từ Credential Manager không ghi đè kết quả F2. | Controller/delegate F1 không được áp kết quả lên scene/session sau khi flow F2 được chọn. |
| **PK05 — Gửi lại response** | Test harness gửi lại assertion đã xử lý; server từ chối replay, không cấp thêm phiên. | Cùng kiểm tra ở server với assertion của nhánh iOS; API client không được coi callback là bảo đảm chống replay. |

**Những nhãn PK01–PK05 được dùng làm mã ca trong bài** để nộp bảng và nhật ký; chúng không thay đổi dữ kiện thực hành gốc. Khi chạy, điền **thực tế quan sát** cho từng platform; không tự đánh dấu thành công khi chưa thử.

## 19. Bảng state expected cho từng ca

| Ca | State ban đầu | Sự kiện quyết định | State sau cùng mong đợi | Session mới? |
| --- | --- | --- | --- | --- |
| **PK01** | SIGNED_OUT / NO_NEW_SESSION | Server xác minh đăng nhập cho A | AUTHENTICATED_A | **Có, chỉ sau server verify** |
| **PK02** | SIGNED_OUT | Hủy chọn credential | CANCELLED → SIGNED_OUT / READY_TO_RETRY | **Không** |
| **PK03** | SIGNED_OUT trên Thiết bị 2 | Passkey có hoặc không; fallback khi cần | AUTHENTICATED_A sau verify **hoặc** SIGNED_OUT nếu chưa hoàn tất | **Chỉ có nếu phương thức được server verify** |
| **PK04** | PASSKEY_PENDING_F1 | Chọn fallback F2 | F1_SUPERSEDED → F2_PENDING → AUTHENTICATED_A khi F2 verified, hoặc SIGNED_OUT | **Không do F1 về muộn** |
| **PK05** | CHALLENGE_USED | Gửi lại assertion cùng flow | REPLAY_REJECTED | **Không thêm** |

**Giải thích PK03:** kết quả trên Thiết bị 2 **phụ thuộc provider và cấu hình thực**, không thể ghi cứng “passkey có” hoặc “passkey không”. Bảng phải có dòng quan sát thực tế **available / unavailable / fallback_used**, nhưng chỉ trạng thái verify mới cho phép tạo session.

### 19.1. UI state khác server state

~~~text
ClientState:
    SIGNED_OUT
    REQUESTING_CHALLENGE
    CREDENTIAL_PICKER
    VERIFYING
    CANCELLED
    FALLBACK_OFFERED
    FALLBACK_VERIFYING
    AUTHENTICATED_A
    FLOW_SUPERSEDED
    FAILED

ServerAuthAttempt:
    ISSUED
    VERIFYING
    USED
    INVALIDATED
    EXPIRED
    REJECTED

Session:
    NOT_CREATED
    ACTIVE_A
    REVOKED
~~~

**Không đồng nhất** UI “Đang xác minh” với server “Đã xác minh”, hoặc picker closed với session expired. Đây là các hệ trạng thái riêng.

## 20. Mô hình state machine cho client

~~~mermaid
stateDiagram-v2
    [*] --> SIGNED_OUT
    SIGNED_OUT --> REQUESTING: Chọn passkey
    REQUESTING --> PICKER: Nhận challenge mới
    PICKER --> VERIFYING: Provider trả assertion
    VERIFYING --> AUTHENTICATED_A: Server verify + flow current
    PICKER --> CANCELLED: Người dùng hủy
    CANCELLED --> SIGNED_OUT: Có thể chủ động thử lại
    PICKER --> FALLBACK: Chọn phương thức khác
    REQUESTING --> FALLBACK: Chọn phương thức khác
    VERIFYING --> FALLBACK: Flow cũ superseded
    FALLBACK --> FALLBACK_VERIFYING: Bắt đầu fallback flow
    FALLBACK_VERIFYING --> AUTHENTICATED_A: Backend verify fallback
    FALLBACK_VERIFYING --> SIGNED_OUT: Hủy hoặc không đạt
    PICKER --> SIGNED_OUT: Không có credential / xử lý lỗi
    VERIFYING --> SIGNED_OUT: Server từ chối / hết hạn
~~~

**Đảm bảo chuyển state:** Mọi sự kiện bất đồng bộ phải mang **flow generation** hoặc request identity; reducer chỉ chấp nhận sự kiện thuộc flow hiện hành.

## 21. Kotlin/Android: đăng ký passkey chỉ lấy registration response

Ví dụ sử dụng AndroidX Credentials. Server cung cấp creation options JSON theo WebAuthn.

~~~kotlin
import android.content.Context
import androidx.credentials.CredentialManager
import androidx.credentials.CreatePublicKeyCredentialRequest
import androidx.credentials.CreatePublicKeyCredentialResponse
import androidx.credentials.exceptions.CreateCredentialCancellationException
import androidx.credentials.exceptions.CreateCredentialException
import kotlinx.coroutines.CancellationException

sealed interface RegistrationUiResult {
    data class ResponseJson(val value: String) : RegistrationUiResult
    data object Cancelled : RegistrationUiResult
    data class Failed(val category: String) : RegistrationUiResult
}

suspend fun requestPasskeyRegistration(
    context: Context,
    creationOptionsJson: String
): RegistrationUiResult {
    val manager = CredentialManager.create(context)

    return try {
        val result = manager.createCredential(
            context = context,
            request = CreatePublicKeyCredentialRequest(
                requestJson = creationOptionsJson
            )
        )

        when (result) {
            is CreatePublicKeyCredentialResponse ->
                RegistrationUiResult.ResponseJson(
                    result.registrationResponseJson
                )
            else -> RegistrationUiResult.Failed("UNEXPECTED_TYPE")
        }
    } catch (e: CreateCredentialCancellationException) {
        RegistrationUiResult.Cancelled
    } catch (e: CancellationException) {
        // Coroutine parent bị hủy: không chuyển thành lỗi UX.
        throw e
    } catch (e: CreateCredentialException) {
        RegistrationUiResult.Failed("PROVIDER_ERROR")
    }
}
~~~

**Quan trọng:**

- Hàm chỉ **thu registration response**.
- Server phải kiểm tra challenge/origin/RP/attestation theo chính sách rồi **gắn credential vào A**.
- Không gọi hàm tạo session chỉ vì kết quả là ResponseJson.
- Không log giá trị JSON của response.
- Các API/class và cách gọi thực tế phụ thuộc phiên bản AndroidX Credentials, provider và OS; xác minh theo dependency cụ thể của dự án.

## 22. Kotlin/Android: lấy assertion và phân loại hủy

~~~kotlin
import android.content.Context
import androidx.credentials.CredentialManager
import androidx.credentials.GetCredentialRequest
import androidx.credentials.GetPublicKeyCredentialOption
import androidx.credentials.PublicKeyCredential
import androidx.credentials.exceptions.GetCredentialCancellationException
import androidx.credentials.exceptions.GetCredentialException
import androidx.credentials.exceptions.NoCredentialException
import kotlinx.coroutines.CancellationException

sealed interface AssertionUiResult {
    data class ResponseJson(val value: String) : AssertionUiResult
    data object Cancelled : AssertionUiResult
    data object NotAvailable : AssertionUiResult
    data object UnexpectedCredential : AssertionUiResult
    data class Failed(val category: String) : AssertionUiResult
}

suspend fun requestPasskeyAssertion(
    context: Context,
    requestOptionsJson: String
): AssertionUiResult {
    val manager = CredentialManager.create(context)

    return try {
        val request = GetCredentialRequest(
            credentialOptions = listOf(
                GetPublicKeyCredentialOption(
                    requestJson = requestOptionsJson
                )
            )
        )
        val response = manager.getCredential(
            context = context,
            request = request
        )

        val credential = response.credential
        if (credential is PublicKeyCredential) {
            AssertionUiResult.ResponseJson(
                credential.authenticationResponseJson
            )
        } else {
            AssertionUiResult.UnexpectedCredential
        }
    } catch (e: GetCredentialCancellationException) {
        AssertionUiResult.Cancelled
    } catch (e: NoCredentialException) {
        AssertionUiResult.NotAvailable
    } catch (e: CancellationException) {
        throw e
    } catch (e: GetCredentialException) {
        AssertionUiResult.Failed("PROVIDER_ERROR")
    }
}
~~~

**Bảo mật:** Giá trị ResponseJson **chỉ** được chuyển tới lớp verify server cho **flow hiện hành**, không truyền vào analytics/log. Không có session mới ở đây.

**Cảnh báo ngữ nghĩa:** Android docs lưu ý một số lỗi cancellation-classified có thể là do provider hoặc ràng buộc cấu hình; test người dùng **thật sự chạm Hủy** và ghi trạng thái UI, không suy nguyên nhân chỉ từ một exception name.

### 22.1. Sau khi SDK trả assertion

~~~text
on AssertionUiResult.ResponseJson:
    if flow no longer current:
        discard and invalidate old flow
    else:
        send assertion to server for this flow ID

    if server verification fails:
        stay signed out

    if server verification succeeds AND flow still current:
        commit session A atomically
        navigate to authenticated UI
~~~

Việc kiểm tra **flow còn hiện hành** phải thực hiện **trước và sau** lời gọi verify có thể suspend.

## 23. iOS/Swift: tạo passkey bằng AuthenticationServices

Ví dụ dựng authorization controller để làm registration:

~~~swift
import AuthenticationServices
import Foundation

func makeRegistrationController(
    challenge: Data,
    userID: Data,
    name: String,
    relyingPartyID: String,
    delegate: ASAuthorizationControllerDelegate,
    presentationProvider:
        ASAuthorizationControllerPresentationContextProviding
) -> ASAuthorizationController {

    let provider =
        ASAuthorizationPlatformPublicKeyCredentialProvider(
            relyingPartyIdentifier: relyingPartyID
        )

    let request = provider.createCredentialRegistrationRequest(
        challenge: challenge,
        name: name,
        userID: userID
    )

    let controller = ASAuthorizationController(
        authorizationRequests: [request]
    )
    controller.delegate = delegate
    controller.presentationContextProvider = presentationProvider
    return controller
}
~~~

Caller giữ reference controller và gọi **performRequests()** trong ngữ cảnh UI phù hợp.

**Server vẫn phải verify registration response** từ delegate mới lưu passkey cho A. Không hiển thị “Đăng nhập thành công” chỉ từ registration callback.

### 23.1. Không đưa dữ liệu binary vào log

Registration response và client data phải đi tới backend theo encoding WebAuthn thích hợp, không chép dạng hex/base64 vào nhật ký; bản thân việc encode base64 **không làm dữ liệu thành an toàn để log**.

## 24. iOS/Swift: tạo assertion request, xử lý callback

~~~swift
import AuthenticationServices
import Foundation

func makeAssertionController(
    challenge: Data,
    relyingPartyID: String,
    delegate: ASAuthorizationControllerDelegate,
    presentationProvider:
        ASAuthorizationControllerPresentationContextProviding
) -> ASAuthorizationController {

    let provider =
        ASAuthorizationPlatformPublicKeyCredentialProvider(
            relyingPartyIdentifier: relyingPartyID
        )

    let request = provider.createCredentialAssertionRequest(
        challenge: challenge
    )

    let controller = ASAuthorizationController(
        authorizationRequests: [request]
    )
    controller.delegate = delegate
    controller.presentationContextProvider = presentationProvider
    return controller
}
~~~

Delegate sẽ được gọi khi có authorization hoặc lỗi.

~~~swift
import AuthenticationServices

// Pseudocode trong object đã conform ASAuthorizationControllerDelegate:
func authorizationController(
    controller: ASAuthorizationController,
    didCompleteWithAuthorization authorization: ASAuthorization
) {
    guard let assertion =
        authorization.credential
            as? ASAuthorizationPlatformPublicKeyCredentialAssertion
    else {
        // Không nhận đúng loại credential.
        return
    }

    // Đóng gói dữ liệu assertion để gửi backend verify.
    // Không log credentialID, rawClientDataJSON,
    // rawAuthenticatorData, signature hoặc userID.
    // Không tạo session chỉ vì delegate được gọi.
}

func authorizationController(
    controller: ASAuthorizationController,
    didCompleteWithError error: Error
) {
    // Phân loại hủy, thiếu credential, lỗi provider hoặc cấu hình.
    // Không tạo session.
    // Kiểm tra flow generation để không ghi đè luồng mới.
}
~~~

Đây là **mảnh code minh họa để ghép vào một class conform delegate**, không phải toàn bộ implementation độc lập. Controller/delegate và presentation anchor phải có owner rõ theo vòng đời của màn hình hoặc coordinator.

### 24.1. Hủy và đổi phương thức

Không mặc định OS sẽ dừng callback ngay khi user đổi phương thức. Khi chuyển sang fallback:

1. Đánh dấu passkey flow cũ **SUPERSEDED** ở coordinator.
2. Gửi invalidation tới server khi contract hỗ trợ.
3. Kết thúc/ẩn UI đang sở hữu theo API và phiên bản hệ điều hành.
4. Bỏ **mọi** callback cũ không khớp flow ID/generation.
5. Chỉ áp session từ **flow mới** sau xác minh.

## 25. Session coordinator: tránh callback cũ ghi đè phiên mới

Một mô hình có thể dùng cho cả Kotlin và Swift:

~~~text
state:
    currentGeneration: integer
    currentFlowId: opaque server-issued identifier
    selectedMethod: PASSKEY | FALLBACK
    session: NONE | AUTHENTICATED(account)

onStartPasskey():
    generation += 1
    request a NEW server challenge
    bind response to generation + flowId

onSelectFallback():
    generation += 1
    mark previous flow SUPERSEDED
    request server invalidation if supported
    start separate fallback flow

onPasskeyCredential(result, flowId, generation):
    if not current(flowId, generation, PASSKEY):
        discard
        return

    verified = await server.verify(result, flowId)

    if not current(flowId, generation, PASSKEY):
        discard server result
        revoke/cleanup obsolete issued session if needed
        return

    if verified for test account A:
        commit session only once
        navigate

onUserCancel():
    if flow current:
        mark CANCELLED
        remain signed out
        show Retry / Other methods
~~~

### 25.1. Race giữa server verify và client chuyển phương thức

**Chỉ kiểm tra generation ở UI không đủ** nếu server đã cấp token cho flow cũ:

- Tốt nhất server hỗ trợ **invalidate current attempt** và ràng buộc session issuance với flow state còn hiệu lực.
- Khi fallback được chọn, client không tự áp kết quả từ flow passkey cũ.
- Nếu response cũ mang token, không lưu nó; có thể gọi revoke/cleanup theo thiết kế.
- Nếu flow F1 đã xác minh trước khi server biết yêu cầu supersede, hệ thống cần **chính sách giải quyết race**: phiên nào được phép tồn tại, được áp và được revoke.
- Token hoặc session của F2 không bị ghi đè bởi F1 dưới bất kỳ thứ tự callback nào.

**Không tin hàm cancel() của một SDK là giải pháp duy nhất**. Cancellation có tính hợp tác; identity gating và server-side flow state mới tạo hàng rào chắc chắn.

## 26. Kết quả lỗi: phân biệt hủy, không có credential và timeout

| Loại kết quả | Ý nghĩa thực tế | UI nên làm |
| --- | --- | --- |
| **USER_CANCELLED** | Người dùng chủ động đóng picker | Giữ SIGNED_OUT, có Thử lại/Phương thức khác |
| **NO_CREDENTIAL** | Provider không có passkey phù hợp ở thiết bị/flow này | Đưa lựa chọn dự phòng, không coi là mật khẩu sai |
| **PROVIDER_UNAVAILABLE** | Thiết bị/provider/associated domain không hỗ trợ hoặc lỗi cấu hình | Thông báo phù hợp, hướng hỗ trợ kỹ thuật |
| **SERVER_REJECTED** | Challenge/signature/origin/RP/user handle không hợp lệ | Không có session, cho bắt đầu flow mới nếu phù hợp |
| **EXPIRED_CHALLENGE** | Quá hạn theo server | Bắt đầu challenge mới nếu user thử lại |
| **REPLAY_REJECTED** | Flow đã USED, response bị gửi lại | Không tạo thêm session |
| **FLOW_SUPERSEDED** | Người dùng đã chọn phương thức khác | Bỏ kết quả cũ, không làm gián đoạn flow mới |
| **NETWORK_UNKNOWN** | Không nhận xác nhận server, outcome chưa rõ | Không tự coi đã login; có đường retry an toàn |
| **VERIFIED_A** | Server xác minh cho tài khoản thử A | Có thể tạo session A nếu flow vẫn current |
| **FALLBACK_VERIFIED_A** | Server xác minh phương thức dự phòng cho A | Có thể tạo session A nếu F2 vẫn current |

### 26.1. Timeout không đồng nghĩa credential sai

- Provider có thể trả response nhưng mạng tới server bị mất.
- Server có thể xác minh xong nhưng session result không tới app.
- App không được mở session khi **chưa có kết quả verify mà nó chấp nhận**.
- Retry **cùng assertion đã USED** không phải cách đăng nhập lại: cần protocol recovery an toàn hoặc **challenge mới**.
- Không tự tạo nhiều authentication flows song song chỉ vì spinner chậm.

### 26.2. Tránh thông báo gây hiểu nhầm

Thông báo phù hợp:

- Hủy: “Đã hủy đăng nhập. Bạn có thể thử lại.”
- Không có passkey: “Không tìm thấy passkey phù hợp trên thiết bị này. Bạn có thể dùng phương thức khác.”
- Lỗi xác minh: “Chưa đăng nhập được. Hãy thử lại.”
- Mạng chậm: “Chưa xác minh được kết quả đăng nhập. Kiểm tra kết nối và thử lại.”
- Đang xác minh: “Đang xác minh với máy chủ.”

Không nói “Sai Face ID” chỉ vì backend từ chối chữ ký/challenge. Không để lộ email account A hoặc thông tin có thể giúp liệt kê tài khoản trong thông báo lỗi.

## 27. Thiết kế máy chủ thử và quan sát mà không lộ credential

Máy chủ thử cần có interface khái niệm:

~~~text
POST /test/auth/registration/options
  → phát registration challenge mới cho A

POST /test/auth/registration/verify
  → xác minh response, lưu credential cho A, mark used

POST /test/auth/assertion/options
  → phát authentication challenge mới

POST /test/auth/assertion/verify
  → verify assertion, consume challenge once, decide session

POST /test/auth/flow/invalidate
  → đánh dấu flow bị thay thế/hủy nếu được hỗ trợ

GET /test/auth/flow/status
  → chỉ trả enum kết quả, không trả raw challenge/credential
~~~

Các endpoint trên là **đề xuất để tổ chức môi trường thử**, không phải endpoint có thật của hệ thống nào. Cần thực hiện kiểm soát truy cập vào test harness, cô lập dữ liệu với production và có cơ chế reset trạng thái thử.

### 27.1. Vì sao không lưu response thử nghiệm vào nhật ký?

Để kiểm thử replay, test harness có thể cần **giữ một assertion trong bộ nhớ ngắn hạn** để gửi lại bằng một flow đã được xử lý. Điều đó **không cho phép** ghi assertion ra log, file bài nộp hoặc công cụ analytics. Sau khi ca kết thúc, hủy dữ liệu tạm theo chính sách test.

### 27.2. Chỉ quan sát outcome

Ví dụ test harness trả loại kết quả:

~~~text
REGISTRATION_VERIFIED
ASSERTION_VERIFIED
SESSION_ISSUED
USER_CANCELLED
NO_CREDENTIAL
FLOW_SUPERSEDED
REPLAY_REJECTED
NO_NEW_SESSION
~~~

Các enum này có thể xuất hiện ở bảng trạng thái và nhật ký **không kèm payload**. Đừng đưa credential ID, flow ID hoặc raw token vào một cột “ghi chú”.

## 28. Sơ đồ tương tác bắt buộc cho bài nộp

Người học có thể dùng sơ đồ dưới đây làm khung, sau đó đánh dấu điểm rẽ của **năm ca được giao** bằng trạng thái đã quan sát, không ghi bí mật.

~~~mermaid
sequenceDiagram
    actor U as Người thử với account A
    participant D as Thiết bị thử
    participant APP as App / Flow coordinator
    participant OS as Credential Manager / AuthenticationServices
    participant S as Máy chủ thử

    U->>APP: Chọn Đăng nhập bằng passkey
    APP->>S: Xin challenge mới
    S-->>APP: Request options
    APP->>OS: Bắt đầu chọn credential

    alt Người dùng hủy
        U->>OS: Hủy hộp thoại
        OS-->>APP: Cancel outcome
        APP-->>U: Signed out, tự chọn thử lại
    else Không có credential phù hợp
        OS-->>APP: NoCredential / unavailable
        APP-->>U: Có thể chọn phương thức dự phòng
    else Đổi phương thức trong lúc xử lý
        U->>APP: Chọn fallback
        APP->>S: Invalidate flow cũ khi khả dụng
        OS-->>APP: Callback cũ tới muộn
        APP->>APP: Discard vì generation cũ
        APP->>S: Xác minh flow mới khi hoàn tất
    else Passkey được chọn thành công
        OS-->>APP: Assertion
        APP->>S: Verify assertion
        S->>S: Verify và consume challenge
        S-->>APP: Verified session result cho A
        APP-->>U: Mở phiên A nếu flow current
    end

    Note over APP,S: Replay assertion đã USED → không có session mới
~~~

**Yêu cầu đầu ra:** Sơ đồ nên giúp người chấm thấy được **ranh giới OS callback → server verify → session**, đường Cancel, đường Fallback, và nơi kết quả trễ bị từ chối.

## 29. Bảng trạng thái nộp cho từng ca

Dùng một bảng **kết quả thực tế**, không tự đánh dấu PASS trước khi chạy.

| Mã ca | Điều kiện / thiết bị | State trước | State sau kỳ vọng | Outcome thực tế | Đạt? |
| --- | --- | --- | --- | --- | --- |
| **PK01** | Tạo passkey và đăng nhập; tài khoản A | Chưa có phiên đăng nhập mới | Session A chỉ sau server verify | Điền khi thử | Điền |
| **PK02** | Hủy trong hộp thoại chọn credential | SIGNED_OUT / PICKER_OPEN | SIGNED_OUT, có Retry | Điền khi thử | Điền |
| **PK03** | Đổi sang Thiết bị 2 | SIGNED_OUT | Có passkey thì verify; không có thì có fallback; không tự tạo session | Điền available/unavailable/fallback | Điền |
| **PK04** | Đổi passkey sang phương thức khác giữa chừng | F1_PASSKEY_PENDING | F1_SUPERSEDED; chỉ F2 có thể tạo session sau verify | Điền khi thử | Điền |
| **PK05** | Gửi lại assertion đã được xử lý | Challenge USED | REPLAY_REJECTED; không thêm session | Điền khi thử | Điền |

**Bảng này là artifact phân tích trạng thái**, không phải raw authentication log. Không chèn credential bytes, challenge values, token, email, provider account identifier hay response body. Trong cột thiết bị chỉ dùng nhãn **Thiết bị 1 / Thiết bị 2** theo đề bài.

### 29.1. Nhật ký theo đúng ba trường được yêu cầu

~~~csv
case_id,result_type,timestamp
PK01,<RESULT_ENUM>,<ISO8601_TIME>
PK02,<RESULT_ENUM>,<ISO8601_TIME>
PK03,<RESULT_ENUM>,<ISO8601_TIME>
PK04,<RESULT_ENUM>,<ISO8601_TIME>
PK05,<RESULT_ENUM>,<ISO8601_TIME>
~~~

Các dòng trên là **mẫu trống**, không phải kết quả thử thật. Chỉ thay các placeholder bằng loại kết quả và thời gian. **Không thêm cột** email, device ID, challenge, passkey ID, signature, token, payload hoặc screenshot.

### 29.2. Loại kết quả gợi ý

| Ca | Loại kết quả chấp nhận để ghi |
| --- | --- |
| PK01 | VERIFIED_A / SESSION_NOT_ISSUED / VERIFICATION_FAILED |
| PK02 | USER_CANCELLED_NO_SESSION / UNEXPECTED_SESSION |
| PK03 | PASSKEY_AVAILABLE / PASSKEY_UNAVAILABLE_FALLBACK_USED / NOT_AUTHENTICATED |
| PK04 | FALLBACK_VERIFIED_OLD_FLOW_IGNORED / OLD_FLOW_OVERWROTE_SESSION |
| PK05 | REPLAY_REJECTED_NO_NEW_SESSION / REPLAY_CREATED_SESSION |

Nếu cần một báo cáo chi tiết hơn, sử dụng **bảng trạng thái không chứa dữ liệu xác thực**; nhật ký máy vẫn chỉ có ba trường.

## 30. Thực hiện theo hai nền tảng mà không ép kết quả giống nhau

### 30.1. Android

- Bật chế độ thử, đảm bảo app chưa có session mới.
- Với PK01, đăng ký rồi gọi Credential Manager get flow.
- Với PK02, yêu cầu người dùng đóng picker, kiểm tra cancellation và Retry.
- Với PK03, dùng Thiết bị 2 và ghi nhận provider có/không credential.
- Với PK04, bắt đầu flow rồi đổi qua fallback; kiểm tra flow generation và late callback.
- Với PK05, dùng **test harness đã cấp quyền** để replay assertion trong server thử, không lưu assertion trong bài nộp.
- Xác minh lần cuối session A hoặc NO_NEW_SESSION theo từng ca.

### 30.2. iOS

- Kiểm tra Associated Domains và provider, reset session test.
- Với PK01, nhận registration result rồi assertion result qua delegate, kiểm chứng backend.
- Với PK02, đóng authorization sheet, kiểm tra state vẫn signed out và có Retry.
- Với PK03, mở trên Thiết bị 2, phân biệt synced/cross-device/không có credential và fallback.
- Với PK04, thử đổi phương thức khi controller cũ còn callback có thể tới.
- Với PK05, replay qua test harness đã cấp quyền, cùng tiêu chí server.
- Xác minh session A hoặc NO_NEW_SESSION, không dựa riêng vào UI sheet.

**Không giả định một loại error hoặc một cách hiển thị UI phải xuất hiện giống hệt trên mọi phiên bản OS**. Ghi kỳ vọng theo semantics và quan sát thực tế.

## 31. Bẫy kỹ thuật dễ gây lỗi kiểm thử

**1. Tạo session khi Credential Manager trả PublicKeyCredential.** Phải verify server.

**2. Tạo session khi ASAuthorizationController gọi didCompleteWithAuthorization.** Delegate result chưa xác minh WebAuthn.

**3. Nhầm passkey registration với sign-in.** Registration chỉ thiết lập credential mapping.

**4. Dùng cùng challenge cho nhiều lần đăng nhập.** Phá one-time semantics.

**5. Check challenge USED bằng phép đọc rồi ghi không nguyên tử.** Hai response đồng thời có thể tạo hai session.

**6. Chỉ dựa vào chữ ký mà bỏ kiểm tra origin/RP ID/challenge.** Một chữ ký không gắn đúng ceremony không đủ.

**7. Coi hủy picker là đăng nhập thất bại nghiêm trọng.** Nên giữ signed out và cho chủ động thử lại.

**8. Bật lại picker ngay sau khi user hủy.** Làm UX gây khó chịu, có thể thành vòng lặp.

**9. Coi NoCredential là user đã từ chối.** Cần phân loại provider và khả năng thiết bị.

**10. Khẳng định Thiết bị 2 chắc chắn có passkey.** Đồng bộ và cross-device phụ thuộc provider, OS, thiết lập và loại credential.

**11. Fallback nhận kết quả từ passkey flow cũ.** Cần flow ID/generation gating và server invalidation.

**12. Chỉ cancel coroutine rồi bỏ kiểm tra generation.** Callback có thể đã hoàn tất hoặc vẫn đến sau.

**13. Dùng assertion đã USED để retry đăng nhập mới.** Phải phát challenge mới hoặc recovery an toàn.

**14. Dùng token của account B để tiếp tục flow của A.** Session/account isolation bị phá.

**15. Chạy test khi đang có session cũ.** Không thể xác nhận session mới do passkey tạo.

**16. Coi Face ID hoặc xác nhận local là server AuthN.** Server còn phải verify signature/challenge.

**17. Kiểm tra signCount tăng trong mọi trường hợp.** Synced passkeys có behavior khác.

**18. Log raw assertion để phân tích replay.** Vi phạm yêu cầu bài và làm tăng rủi ro lộ credential material.

**19. Chỉ test trên simulator khi kiểm tra cross-device.** Nên dùng thiết bị thực và provider đúng cấu hình.

**20. Sau login nghĩ có thể xem mọi report.** Authorization vẫn được backend đánh giá theo tài nguyên.

## 32. Kiểm thử lỗi mạng, lifecycle và account isolation

Ngoài **năm ca cốt lõi**, người học cần hiểu những chiều rủi ro ảnh hưởng đến chúng. **Không cộng các tình huống sau thành ca mới bắt buộc**; dùng chúng để lý giải khi một ca thất bại.

### 32.1. Mạng chậm

Khi app đã nhận assertion, gửi lên server nhưng bị timeout:

- Không tự mở session.
- Không tự tái dùng challenge đã được server đánh dấu USED.
- Cho người dùng chủ động bắt đầu flow mới khi cần.
- Giữ trạng thái loading/unknown rõ ràng, không hiện thông báo “Sai passkey” nếu chưa biết nguyên nhân.

### 32.2. Android Activity và iOS scene thay đổi

- Android rotate/Activity recreation có thể ảnh hưởng owner của dialog và coroutine.
- iOS nhiều scene có thể có các login flows khác nhau.
- Callback phải về đúng **session coordinator** và state của request hiện hành.
- Không để result F1 từ scene cũ áp vào scene mới mà người dùng đã chọn F2.
- Nếu process bị kill, không khôi phục một callback OS cũ rồi tự cấp session; dùng server challenge mới khi cần.

### 32.3. Account switch

Nếu user đang chọn passkey A nhưng app đã chuyển sang account khác:

- Flow cũ phải supersede hoặc invalidate.
- Không áp account A lên session của người đang dùng tài khoản khác.
- Không render cached report của A ở phiên B.
- Session của fallback chỉ được áp sau verify server của flow hiện hành.

### 32.4. Ranh giới AuthN/AuthZ sau khi login

Ngay cả khi passkey xác minh account A hợp lệ:

- GET /reports/R-104 vẫn cần authorization.
- API phải kiểm tra tenant, project, action, status.
- Thiết bị có passkey không tạo quyền truy cập mới.
- Đăng nhập qua fallback cũng không cấp role cao hơn.

## 33. Trải nghiệm người dùng và khả năng tiếp cận

Một luồng passkey an toàn cần **dễ thoát**:

- Nút hủy/đóng trong UI của ứng dụng có nhãn rõ.
- Sau khi hộp thoại hệ thống đóng, focus quay về vùng đăng nhập hoặc thông báo có nghĩa.
- Không tự buộc mở picker lại khi user hủy.
- Có **Thử lại** và **Phương thức khác** mà TalkBack/VoiceOver có thể tìm và kích hoạt.
- Khi Thiết bị 2 không có credential, thông báo không đổ lỗi “Tài khoản không tồn tại” nếu chưa có bằng chứng.
- Dùng text/semantic status, không chỉ icon/màu.
- Với chữ lớn hoặc bàn phím mở, lựa chọn fallback vẫn nhìn thấy/cuộn tới.
- Thông báo đăng nhập chỉ phát khi **backend verification thành công**.
- Hạn chế nêu tên tài khoản/người dùng trong thông báo lỗi có thể bị xem trên Lock Screen.

**Không thu ảnh khuôn mặt/vân tay trong app để “kiểm thử passkey”.** Hệ điều hành/provider quản lý các yếu tố sinh trắc học; ứng dụng chỉ nhận kết quả giao thức theo quyền cho phép.

## 34. Tiêu chí chặn phát hành và mức độ ưu tiên

| Mức | Ví dụ |
| --- | --- |
| **Chặn phát hành** | Phiên được mở trước server verify; replay tạo thêm session; callback cũ ghi đè session mới; user cancel nhưng tạo session |
| **Cao** | Không có đường fallback trên thiết bị không có passkey trong sản phẩm yêu cầu fallback; đăng nhập nhầm account |
| **Cao** | Máy chủ không kiểm tra origin/RP ID/challenge hoặc không đánh dấu one-time an toàn |
| **Trung bình** | Hủy xong không thể chủ động thử lại, nhưng không rò quyền |
| **Trung bình** | UX nhầm NoCredential với lỗi mạng, khiến người dùng không biết cách xử lý |
| **Thấp** | Nhãn phụ/spacing chưa tối ưu nhưng mọi đường thao tác thiết yếu vẫn truy cập được |

**Không đánh giá bảo mật chỉ bằng “Dashboard có hiện không”.** Cần tín hiệu server verification và trạng thái session tương ứng. Một ứng dụng có thể không hiện Dashboard nhưng backend đã tạo **session phụ** cho replay — đây vẫn là lỗi cần kiểm tra.

## 35. Bài tập thực hành theo mã dang-nhap-bang-passkey

### 35.1. Đề bài nguyên tắc

Dùng **tài khoản thử A và hai thiết bị thử**; máy chủ thử **phát challenge mới, xác minh phản hồi và đánh dấu challenge đã dùng**. Đặt **Credential Manager** và **AuthenticationServices** cạnh nhau khi quan sát.

Thực hiện đúng **năm ca**:

1. Tạo passkey và đăng nhập thành công.
2. Hủy trong hộp thoại chọn tài khoản.
3. Đổi thiết bị.
4. Thay phương thức đăng nhập giữa chừng.
5. Gửi lại phản hồi đã được xử lý trong bộ thử.

**Nộp:** sơ đồ tương tác và **bảng trạng thái theo từng ca**. Nhật ký chỉ chứa **mã ca, loại kết quả, thời gian**. **Không ghi dữ liệu xác thực** vào nhật ký hoặc bài nộp.

### 35.2. Nhiệm vụ phân tích

- Nêu chính xác thời điểm **session A** được phép xuất hiện ở PK01.
- Với PK02, chứng minh no-new-session và chỉ user chủ động bấm Retry mới sinh challenge mới.
- Với PK03, phân biệt **passkey không khả dụng** với **đăng nhập thất bại**, nêu cách chuyển fallback.
- Với PK04, vẽ sự kiện F1 đến muộn sau khi F2 được chọn và điểm cần check generation.
- Với PK05, chứng minh máy chủ đã USED challenge và replay không tạo session thứ hai.
- Với từng platform, ghi loại kết quả **không chứa credential** và bảng state thực tế.
- Giải thích vì sao một login passkey thành công **không thay API resource authorization**.

### 35.3. Mẫu trình bày kết quả

~~~text
Bài: dang-nhap-bang-passkey

A. Sơ đồ:
   - App → OS/provider → Server verify → session
   - Nhánh cancel, device switch, fallback/supersede, replay reject

B. Bảng trạng thái:
   - Mã PK01..PK05
   - State trước / state sau
   - Outcome Android/iOS (không có auth data)
   - Kết luận đạt/chưa đạt

C. Nhật ký:
   case_id, result_type, timestamp
   (không thêm dữ liệu nào khác)
~~~

### 35.4. Gợi ý tự đối chiếu

<details>
<summary>Chỉ mở sau khi tự hoàn thành</summary>

**PK01:** registration và assertion là hai ceremony; session A chỉ xuất hiện sau khi server verify assertion cho flow hiện hành.

**PK02:** hủy không tạo session; app vẫn SignedOut, cho Retry/Other methods theo lựa chọn người dùng.

**PK03:** không mặc định passkey đồng bộ; ghi có/không có trên Thiết bị 2; fallback được server xác minh riêng.

**PK04:** F1 superseded và generation đổi; callback F1 về trễ bị bỏ, F2 không bị ghi đè. Khi có race ở server issuance, cần policy invalidation/revocation.

**PK05:** challenge/flow đã USED; replay phải bị reject, không tạo session mới. Nếu lần đầu đã được xử lý nhưng response mất, mở flow mới an toàn thay vì tái sử dụng assertion.

**Nhật ký:** chỉ mã ca, loại kết quả, thời gian; không chứa raw challenge, response, token, credential ID hay thông tin tài khoản.

</details>

## 36. Checklist cho bài và cho dự án thực tế

- [ ] Có **đúng tài khoản thử A**, **hai thiết bị thử** và **máy chủ thử** phát/verify/mark-used.
- [ ] Có đủ năm ca cốt lõi, không tự cộng các ca khác vào dữ kiện thực hành.
- [ ] Có hai cột đối chiếu Credential Manager và AuthenticationServices.
- [ ] Registration và authentication được phân biệt.
- [ ] App không tạo session mới chỉ từ SDK registration/authorization callback.
- [ ] Server kiểm tra clientData type, challenge, origin, RP ID hash và signature.
- [ ] User presence/user verification đúng policy.
- [ ] Credential được ánh xạ đúng account, không tự suy từ email trên UI.
- [ ] Challenge có entropy, thời hạn và được đánh dấu USED theo cơ chế nguyên tử.
- [ ] Replay sau USED không phát thêm session.
- [ ] Android Digital Asset Links và provider đã cấu hình đúng.
- [ ] iOS Associated Domains/webcredentials đã cấu hình đúng.
- [ ] Hủy picker không tạo session, không tự bật prompt lại.
- [ ] NoCredential được phân biệt với user cancel và provider error.
- [ ] Thiết bị 2 được kiểm tra thực tế, không giả định luôn có passkey.
- [ ] Fallback được xác minh server bằng bằng chứng riêng.
- [ ] Chuyển phương thức làm supersede luồng cũ.
- [ ] Flow generation và server flow state ngăn callback tới muộn.
- [ ] Session storage gắn đúng flow/account/scene hiện hành.
- [ ] Timeout/connection loss không được coi là login thành công.
- [ ] Không dùng assertion USED cho lần đăng nhập mới.
- [ ] Có sơ đồ tương tác kèm nhánh cancellation/fallback/replay.
- [ ] Bảng trạng thái cho **từng ca** có expected và actual, không bịa kết quả.
- [ ] Nhật ký **chỉ** có case ID, result type và timestamp.
- [ ] Không log challenge, signature, credential ID, clientDataJSON hoặc tokens.
- [ ] Không ghi dữ liệu sinh trắc học hoặc ảnh tài khoản chọn trong bài.
- [ ] Có test trên thiết bị phù hợp với provider, không suy từ simulator.
- [ ] Có test account/session isolation, không để kết quả cũ thay phiên mới.
- [ ] Sau đăng nhập, backend vẫn thực thi AuthZ khi truy cập API nghiệp vụ.
- [ ] Lỗi có mức độ nghiêm trọng và release gate rõ.

## Tài liệu tham khảo

Tài liệu tham khảo dùng để đối chiếu khi triển khai; API/behavior có thể thay đổi theo OS, SDK và credential provider.

1. [W3C Web Authentication Level 3 — WebAuthn](https://www.w3.org/TR/webauthn-3/) — registration, assertion, RP ID, origin, challenge, UP/UV, signature và counter.
2. [Android Developers — Passkeys](https://developer.android.com/identity/passkeys) — tổng quan tích hợp.
3. [Android Developers — Create a passkey](https://developer.android.com/identity/passkeys/create-passkeys) — CreatePublicKeyCredentialRequest.
4. [Android Developers — Sign in with a passkey](https://developer.android.com/identity/passkeys/sign-in-passkey) — flow đăng nhập bằng Credential Manager.
5. [Android Developers — Choose a passkey implementation](https://developer.android.com/identity/passkeys/architecture) — Credential Manager, app/domain association và native auth architecture.
6. [Android Developers — Credential Manager troubleshooting](https://developer.android.com/identity/sign-in/credential-manager-troubleshooting-guide) — cancellation, no credential, provider errors.
7. [Android Developers — Credential Manager prerequisites](https://developer.android.com/identity/credential-manager/prerequisites) — Digital Asset Links.
8. [Android Developers — Credential Manager API](https://developer.android.com/reference/androidx/credentials/CredentialManager).
9. [Apple Developer — Supporting passkeys](https://developer.apple.com/documentation/authenticationservices/supporting-passkeys/) — registration/assertion với ASAuthorizationController.
10. [Apple Developer — AuthenticationServices](https://developer.apple.com/documentation/authenticationservices).
11. [Apple Developer — ASAuthorizationController](https://developer.apple.com/documentation/authenticationservices/asauthorizationcontroller).
12. [Apple Developer — ASAuthorizationPlatformPublicKeyCredentialProvider](https://developer.apple.com/documentation/authenticationservices/asauthorizationplatformpublickeycredentialprovider).
13. [Apple Developer — Supporting Associated Domains](https://developer.apple.com/documentation/xcode/supporting-associated-domains).
14. [Passkeys.dev — Device support](https://passkeys.dev/device-support/) — khả năng provider, sync và cross-device có thể khác theo OS.
15. [Passkeys.dev — Terminology](https://passkeys.dev/docs/reference/terms/) — synced/device-bound passkey, cross-device authentication.
16. [FIDO Alliance — Passkeys](https://fidoalliance.org/passkeys/).
17. [OWASP Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html).
18. [OWASP Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html).

**Ghi nhớ:** Credential Manager và AuthenticationServices chỉ là **đường yêu cầu passkey từ hệ thống**; **máy chủ** mới xác minh challenge, origin, RP ID và chữ ký trước khi cấp phiên. Người dùng hủy thì vẫn chưa đăng nhập, đổi thiết bị thì phải kiểm tra passkey có thật hay không và có fallback khi cần, đổi phương thức thì flow cũ không được giành quyền, và replay assertion đã dùng **không thể tạo session thêm lần nữa**. Kết quả học tập phải được chứng minh bằng **sơ đồ, bảng trạng thái của năm ca và nhật ký tối thiểu ba trường không chứa dữ liệu xác thực**.
