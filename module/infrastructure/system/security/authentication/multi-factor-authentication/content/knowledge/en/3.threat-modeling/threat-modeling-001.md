# Tài sản và bề mặt tấn công trong vòng đời MFA

Một hệ thống có thể yêu cầu xác thực đa yếu tố (Multi-Factor Authentication – **MFA**) tại trang đăng nhập nhưng vẫn bị chiếm tài khoản nếu kẻ tấn công đăng ký được thiết bị mới, lừa bộ phận hỗ trợ đặt lại yếu tố, chiếm phiên đăng nhập hoặc khai thác một đường truy cập không yêu cầu MFA. Vì vậy, khi xây dựng **mô hình đe dọa (threat model)** cho MFA, không thể chỉ hỏi “mã OTP có đủ mạnh không?”. Cần nhìn toàn bộ **vòng đời danh tính và các yếu tố xác thực**, từ lúc tạo tài khoản đến khi thu hồi quyền.

Bài thuộc chương **Mô hình đe dọa**, trong phạm vi **bảo mật hệ thống và xác thực đa yếu tố nói chung**, không gắn với ngôn ngữ lập trình, framework hay nhà cung cấp cụ thể. Trọng tâm là nhận diện **tài sản cần bảo vệ, bề mặt tấn công, ranh giới tin cậy, các con đường lạm dụng và biện pháp kiểm soát có thể xác minh**.

> **Luận điểm cốt lõi:** Độ mạnh thực tế của MFA không chỉ phụ thuộc vào bước đăng nhập. Nếu đăng ký, thay thế, khôi phục hoặc thu hồi yếu tố có mức bảo vệ thấp hơn, kẻ tấn công có thể chọn chính con đường yếu ấy.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Xác định những **tài sản bảo mật** của một hệ thống MFA, bao gồm danh tính, authenticator, bí mật, phiên, trạng thái liên kết và bằng chứng kiểm toán.
- Phân biệt **tài sản** với **điểm vào**, **bề mặt tấn công**, **ranh giới tin cậy** và **tình huống đe dọa**.
- Vẽ luồng dữ liệu cơ bản giữa người dùng, thiết bị, nhà cung cấp danh tính, dịch vụ, nhà cung cấp SMS/email và bộ phận hỗ trợ.
- Lập bảng mối đe dọa cho các giai đoạn **đăng ký, kích hoạt, đăng nhập, duy trì phiên, thêm/thay yếu tố, khôi phục, vô hiệu hóa và chấm dứt tài khoản**.
- Nhìn thấy các điểm yếu của SMS OTP, TOTP, push, WebAuthn/passkeys và các phương thức dự phòng theo đúng phạm vi tác dụng.
- Phân tích vai trò của **help desk, quản trị viên, identity provider (IdP), ứng dụng phụ thuộc và hệ thống đồng bộ credential**.
- Xếp hạng rủi ro, lựa chọn biện pháp kiểm soát và xác định cách kiểm tra chúng có hiệu lực.
- Lập một bản ghi threat model đủ cụ thể để được nhóm vận hành, bảo mật và sản phẩm cùng rà soát.

## 2. Năm khái niệm cần phân biệt

| Khái niệm | Câu hỏi trả lời | Ví dụ |
| --- | --- | --- |
| **Tài sản (asset)** | Điều gì cần được bảo vệ? | Khóa riêng của passkey, khả năng kiểm soát tài khoản, phiên đăng nhập |
| **Điểm vào (entry point)** | Kẻ tấn công có thể tương tác ở đâu? | Form login, API đăng ký yếu tố, cổng khôi phục tài khoản |
| **Bề mặt tấn công (attack surface)** | Tổng các điểm, kênh và quyền có thể bị lợi dụng là gì? | Web, mobile, SMS, email, help desk, API, thiết bị, IdP |
| **Ranh giới tin cậy (trust boundary)** | Dữ liệu/quyền đi qua miền kiểm soát nào? | Từ trình duyệt ngoài tổ chức vào hệ thống xác thực |
| **Kịch bản đe dọa (threat scenario)** | Ai có thể làm gì, nhằm tài sản nào, để gây hậu quả gì? | Kẻ tấn công có mật khẩu lừa đăng ký thiết bị OTP mới để chiếm tài khoản |

**Tài sản không chỉ là dữ liệu bí mật.** Trạng thái “thiết bị X được phép xác thực tài khoản Y” là tài sản về **tính toàn vẹn**. Khả năng chủ tài khoản khôi phục quyền truy cập hợp pháp là tài sản về **tính sẵn sàng**. Nhật ký đủ tin cậy để điều tra việc reset MFA là tài sản về **khả năng truy vết**.

Một lỗ hổng trong trang quản trị có thể gây hại ngay cả khi **không tiết lộ bất kỳ seed OTP nào**: chỉ cần thay đổi mối liên kết giữa tài khoản và authenticator là kẻ tấn công đã có thể thiết lập đường đăng nhập mới.

## 3. Xác định phạm vi trước khi lập threat model

Một bản threat model cần nêu rõ **hệ thống đang xem xét** và những gì nằm ngoài phạm vi.

**Ví dụ xuyên suốt:** một dịch vụ doanh nghiệp cho nhân viên đăng nhập thông qua nhà cung cấp danh tính tập trung (IdP). Người dùng có tài khoản, đăng nhập bằng mật khẩu và MFA hoặc passkey; bộ phận hỗ trợ có thể xử lý trường hợp mất thiết bị; các ứng dụng nội bộ tin vào kết quả đăng nhập. Dịch vụ có giao diện web, ứng dụng di động, API phiên và log kiểm toán.

Phạm vi tối thiểu cần ghi:

- **Danh tính:** người dùng cuối, người có quyền cao, nhân viên hỗ trợ, quản trị IdP, tài khoản dịch vụ.
- **Kênh truy cập:** web, mobile, máy dùng chung, thiết bị cá nhân, đăng nhập từ xa.
- **Phương thức:** mật khẩu + TOTP, push, khóa FIDO2/passkey; SMS/email nếu còn được sử dụng làm dự phòng.
- **Dịch vụ liên quan:** IdP, ứng dụng dựa vào IdP, SMS/email gateway, hệ thống thông báo, kho đồng bộ passkey, help desk, quản trị.
- **Tài nguyên hậu đăng nhập:** dữ liệu người dùng, tài khoản quản trị, tiền/quyền/đặc quyền cần step-up.
- **Vòng đời:** đăng ký tài khoản, thêm yếu tố, sử dụng, đổi thiết bị, khôi phục, xóa yếu tố, khóa/thu hồi tài khoản.

Ví dụ chỉ mang tính mô hình. **Không mặc định mọi hệ thống có cùng một IdP, có đồng bộ passkey hoặc có bộ phận hỗ trợ.** Khi áp dụng thực tế, phải thay sơ đồ bằng kiến trúc, vai trò và phương thức đang được sử dụng.

## 4. Danh mục tài sản cần bảo vệ

Đặt mã tài sản để có thể gắn từng rủi ro, kiểm soát và kết quả kiểm tra vào đúng đối tượng.

| Mã | Tài sản | Điều cần bảo vệ | Hệ quả khi bị xâm phạm |
| --- | --- | --- | --- |
| **A01** | Danh tính và quyền kiểm soát tài khoản | Tính xác thực, tính toàn vẹn | Chiếm tài khoản, mạo danh người dùng |
| **A02** | Thông tin xác thực sơ cấp | Mật khẩu/bản ghi xác minh và kênh xác thực | Đăng nhập trái phép hoặc mở đường cho MFA bypass |
| **A03** | Authenticator và bí mật đi kèm | Seed OTP, khóa riêng, khóa/thiết bị đã đăng ký | Kẻ khác tạo được bằng chứng xác thực |
| **A04** | Quan hệ tài khoản–authenticator | Danh sách yếu tố, trạng thái, chính sách UV và khóa liên kết | Thêm yếu tố của kẻ tấn công, vô hiệu hóa yếu tố thật |
| **A05** | Quy trình và phương tiện khôi phục | Mã khôi phục, kênh dự phòng, quyết định reset | Vượt qua MFA chính hoặc khóa chủ tài khoản |
| **A06** | Kênh OTP/push/thông báo | Tính đúng đích, tính toàn vẹn và khả dụng | Lừa chấp thuận, chặn thông báo, mất khả năng xác thực |
| **A07** | Phiên đăng nhập và token | Session cookie, refresh token, trạng thái xác thực | Chiếm phiên dù MFA đã thành công |
| **A08** | Cấu hình và chính sách xác thực | Yêu cầu MFA/UV, phương thức fallback, miễn trừ | Hạ mức xác thực hoặc mở đường bypass |
| **A09** | Quyền quản trị/hỗ trợ | Vai trò reset, cấp khóa, quản lý IdP | Lạm quyền và đặt lại yếu tố không hợp lệ |
| **A10** | Dữ liệu kiểm toán | Lịch sử đăng nhập, thay đổi MFA, log reset/revoke | Mất bằng chứng hoặc phát hiện sự cố muộn |
| **A11** | Hạ tầng tin cậy và tích hợp | IdP, ứng dụng phụ thuộc, nhà cung cấp SMS/email, tài khoản đồng bộ | Sự cố lan truyền qua ranh giới tổ chức |
| **A12** | Khả năng truy cập hợp pháp | Thiết bị dự phòng, quy trình hỗ trợ, tính sẵn sàng hệ thống | Chủ tài khoản bị khóa, gián đoạn vận hành |

### Đặt ưu tiên theo ba thuộc tính bảo mật

- **Bí mật (Confidentiality):** không lộ seed TOTP, mã khôi phục, khóa riêng, token phiên.
- **Toàn vẹn (Integrity):** không cho người không có thẩm quyền thay đổi yếu tố đã đăng ký, chính sách MFA hoặc quyền tài khoản.
- **Sẵn sàng (Availability):** người dùng hợp lệ vẫn có thể đăng nhập/khôi phục; hệ thống không bị chặn do mất thiết bị hay từ chối dịch vụ.

Đối với MFA, **tính toàn vẹn của trạng thái liên kết và quy trình khôi phục thường quan trọng tương đương việc giữ bí mật khóa**.

## 5. Ai có thể tạo ra đe dọa?

Mô hình cần xem **khả năng và vị trí tấn công**, không quy kết mọi lỗi cho “hacker bên ngoài”.

| Chủ thể/điểm xuất phát | Khả năng giả định | Rủi ro mẫu |
| --- | --- | --- |
| Kẻ lừa đảo từ xa | Gửi tin/phishing, sở hữu mật khẩu bị rò rỉ | Dụ người dùng nhập OTP, ép chấp thuận push |
| Người kiểm soát một số điện thoại/hộp thư | Nhận SMS/email gửi đến kênh đó | Lạm dụng OTP hoặc recovery |
| Người có phiên đăng nhập bị đánh cắp | Gửi yêu cầu với token còn hiệu lực | Thêm MFA mới, truy cập dữ liệu |
| Người nắm thiết bị bị mất/đánh cắp | Truy cập vật lý tùy mức khóa thiết bị | Thử dùng authenticator hoặc phiên đã mở |
| Mã độc trên endpoint | Quan sát/thao tác trong phiên người dùng | Lạm dụng quyền sau đăng nhập |
| Nhân viên hỗ trợ bị lừa hoặc lạm quyền | Có chức năng reset/khôi phục | Xóa yếu tố cũ, đăng ký yếu tố giả |
| Quản trị viên/đối tác tích hợp bị xâm phạm | Thay cấu hình, khóa API hoặc policy | Hạ yêu cầu MFA trên diện rộng |
| Người dùng hợp lệ thao tác sai | Mất khóa dự phòng, chấp thuận nhầm | Khóa tài khoản, chấp thuận truy cập lạ |

Không phải mọi đối tượng đều có mọi khả năng. **Ghi giả định cụ thể**: “kẻ tấn công biết mật khẩu nhưng chưa có yếu tố thứ hai” khác hoàn toàn “kẻ tấn công đã có phiên quản trị còn hiệu lực”. Biện pháp phòng vệ cần gắn với đúng năng lực giả định.

## 6. Luồng dữ liệu và ranh giới tin cậy

Mô hình đơn giản cho ví dụ doanh nghiệp:

```mermaid
flowchart LR
    U["Người dùng"] --> B["Trình duyệt / ứng dụng"]
    B -->|"Đăng nhập, thêm yếu tố, khôi phục"| IDP["Dịch vụ danh tính / IdP"]
    B <-->|"Yêu cầu WebAuthn / kết quả"| AUTH["Authenticator / passkey"]
    IDP <-->|"OTP / push"| CH["SMS, email, push provider"]
    IDP -->|"Assertion / token"| APP["Ứng dụng phụ thuộc"]
    APP -->|"Session"| B
    HD["Help desk / Admin"] -->|"Reset, revoke, policy"| IDP
    IDP --> LOG["Audit / monitoring"]
    APP --> LOG
```

Sơ đồ logic này **không thể hiện đầy đủ mọi kết nối thực tế**. Ví dụ, push có thể đi từ IdP qua nhà cung cấp thông báo tới thiết bị; passkey đồng bộ còn có một dịch vụ quản lý credential; ứng dụng liên kết danh tính có thể dùng SAML hoặc OpenID Connect.

### Các ranh giới cần đánh dấu

**TB1 – Thiết bị/người dùng ↔ dịch vụ xác thực.** Browser, mạng và thiết bị đầu cuối không cùng miền tin cậy với server. Cần xem origin, challenge, TLS, session, thiết bị đã bị chiếm quyền và hành vi người dùng.

**TB2 – Dịch vụ xác thực ↔ nhà cung cấp thông điệp.** SMS, email, push hoặc mạng viễn thông có độ tin cậy và cơ chế sở hữu kênh khác nhau. Không giả định số điện thoại hay email luôn thuộc chủ tài khoản.

**TB3 – Dịch vụ xác thực ↔ bộ phận hỗ trợ/quản trị.** Help desk có thể thay đổi trạng thái MFA với quyền cao; cần phê duyệt, hạn chế quyền, kiểm toán và bảo vệ danh tính nhân viên hỗ trợ.

**TB4 – IdP ↔ ứng dụng phụ thuộc.** Ứng dụng cần xác minh token/assertion, audience, issuer, thời hạn và mức xác thực theo yêu cầu; không tin mọi dữ liệu do client gửi.

**TB5 – Authenticator ↔ hệ sinh thái đồng bộ/khôi phục.** Với passkey đồng bộ, quản lý khóa phụ thuộc thêm tài khoản đồng bộ và quy trình phục hồi của nền tảng.

**TB6 – Dịch vụ ↔ hệ thống log/monitoring.** Log có thể tiết lộ metadata, nhưng cũng cần đủ tính toàn vẹn và khả dụng để điều tra; quyền xem log không nhất thiết bằng quyền reset MFA.

Một threat model không đánh dấu ranh giới tin cậy thường bỏ qua **những hệ thống thứ ba đang có khả năng ảnh hưởng đến việc chấp nhận danh tính**.

## 7. Bề mặt tấn công trải theo toàn bộ vòng đời

Để không chỉ tập trung vào form login, chia vòng đời thành những thời điểm có thay đổi quyền hoặc trạng thái.

| Giai đoạn | Điểm vào/luồng chính | Tài sản dễ bị ảnh hưởng |
| --- | --- | --- |
| 1. Cấp danh tính | Tạo account, invite, SSO provisioning | A01, A08 |
| 2. Đăng ký yếu tố | QR TOTP, khóa FIDO, thêm số điện thoại, bind thiết bị | A03, A04 |
| 3. Đăng nhập | Password, OTP, push, WebAuthn challenge | A01, A03, A06 |
| 4. Duy trì phiên | Cookie, refresh token, “remember this device” | A07 |
| 5. Thay đổi yếu tố | Thêm khóa, đổi điện thoại, xóa MFA, nâng/hạ policy | A04, A08 |
| 6. Khôi phục | Mã dự phòng, email/SMS, help desk, account recovery | A05, A09 |
| 7. Thu hồi | Revoke thiết bị, khóa tài khoản, logout, offboarding | A03, A04, A07 |
| 8. Kiểm toán/vận hành | Log, quản trị policy, cảnh báo, tích hợp bên thứ ba | A08, A10, A11, A12 |

**Điểm vào có thể là một thao tác quản trị, không nhất thiết là URL công khai.** Việc một người có thể đổi số điện thoại khôi phục qua help desk cũng là một bề mặt tấn công. Tương tự, khả năng ứng dụng cũ chấp nhận đăng nhập không MFA là bề mặt bỏ qua chính sách, dù người dùng không nhìn thấy trong giao diện chính.

## 8. Giai đoạn cấp danh tính: nhầm tài khoản ngay từ đầu

Trước khi có MFA, hệ thống phải biết yếu tố sẽ được gắn vào **danh tính nào**.

### Kịch bản đe dọa

- Một lời mời đăng ký tài khoản được gửi nhầm hoặc có thể bị sử dụng bởi người không phải người nhận.
- Địa chỉ email được dùng làm khóa định danh nhưng chưa được xác minh quyền kiểm soát.
- Một tài khoản cũ được kích hoạt lại với email/số điện thoại đã chuyển sang chủ mới.
- Việc liên kết tài khoản từ SSO với tài khoản nội bộ dựa vào trường dễ thay đổi hoặc không đủ tin cậy.
- Tài khoản tạm thời được gán quyền trước khi hoàn tất chứng thực danh tính.

### Kiểm soát

Cần xác định **nguồn sự thật về danh tính**, quy tắc cấp mới/liên kết, xác minh kênh sở hữu và chính sách xử lý tài khoản cũ. Các thao tác liên kết phải tránh dùng duy nhất trường không ổn định làm bằng chứng. Khi tài khoản có quyền cao, có thể yêu cầu quy trình phê duyệt độc lập.

**Bằng chứng kiểm tra:** thử trường hợp invite hết hạn, email đã chuyển chủ, tài khoản trùng, tái cấp tài khoản và thay đổi thuộc tính liên kết. Kết quả cần chứng minh một người không thể vô tình hoặc cố ý gắn authenticator vào danh tính không thuộc quyền mình.

## 9. Giai đoạn đăng ký yếu tố: rủi ro chiếm quyền lâu dài

**Enrollment** là lúc một authenticator được liên kết với tài khoản. Nếu kẻ tấn công thêm thành công một yếu tố do họ kiểm soát, họ có thể tạo con đường đăng nhập lâu dài ngay cả khi người dùng sau đó thay mật khẩu.

### Những bề mặt cần xem

- Trang/API **“Thêm thiết bị”**, **“Thêm passkey”**, **“Thêm số điện thoại”**.
- QR/seed TOTP, secret cấp trong luồng thiết lập.
- WebAuthn registration challenge và việc lưu credential ID/public key.
- API chỉnh trạng thái verified/enabled của authenticator.
- Session hiện tại dùng để cho phép đăng ký.
- Luồng gửi thông báo khi thay đổi MFA.

### Mối đe dọa tiêu biểu

**T1 – Đăng ký trái phép:** kẻ tấn công có mật khẩu hoặc phiên còn hiệu lực đăng ký phương thức thứ hai mà không phải chứng minh quyền đối với một yếu tố hiện hữu.

**T2 – Đổi mục tiêu liên kết:** request hoặc thao tác quản trị liên kết authenticator với account khác do kiểm tra quyền/định danh kém.

**T3 – Lộ bí mật đăng ký:** QR TOTP/seed bị ghi vào log, screenshot, bản sao lưu không phù hợp hoặc chia sẻ qua kênh sai.

**T4 – Lặp yêu cầu cũ:** hệ thống chấp nhận thử thách hoặc kết quả đăng ký đã hết hạn/đã sử dụng.

### Kiểm soát và tiêu chí

- Yêu cầu **reauthentication/step-up** phù hợp trước khi thêm yếu tố, đặc biệt với tài khoản có đặc quyền.
- Dùng challenge mới, có giới hạn thời gian và gắn đúng phiên, tài khoản, mục đích.
- Với WebAuthn, xác minh **origin, RP ID, challenge, credential và yêu cầu user verification** theo chính sách.
- Xác minh authenticator vừa đăng ký thực sự có thể tạo bằng chứng hợp lệ trước khi kích hoạt.
- Không ghi seed hoặc mã khôi phục vào log; bảo vệ chúng theo lớp bí mật.
- Cảnh báo qua kênh hiện hữu khi thêm yếu tố; cung cấp cách hủy/điều tra.
- Áp dụng giới hạn và audit cho cả API lẫn giao diện quản trị.

**Câu hỏi kiểm thử:** một người chỉ có phiên đã xác thực từ lâu nhưng không có yếu tố hiện tại có thể tự thêm khóa mới không? Nếu có, đó là quyết định chính sách cần đánh giá và kiểm soát, không nên coi mặc nhiên là an toàn.

## 10. Tài sản đặc thù của từng loại authenticator

| Phương thức | Tài sản cốt lõi | Bề mặt tấn công cần xem |
| --- | --- | --- |
| **TOTP/HOTP** | Secret chung, trạng thái counter/time, liên kết tài khoản | QR đăng ký, lưu seed, chuyển app, verifier và giới hạn thử |
| **SMS OTP** | Quyền kiểm soát số, mã trong thời hạn, thông tin routing | SIM swap, chuyển số, tin nhắn hiển thị trên màn hình khóa, đổi số |
| **Email OTP/magic link** | Hộp thư, liên kết/mã, phiên email | Hộp thư bị chiếm, link chuyển tiếp, kênh recovery trùng |
| **Push** | Đăng ký thiết bị, token/kênh push, quyết định chấp thuận | MFA fatigue, phê duyệt nhầm, đổi thiết bị, giả ngữ cảnh |
| **FIDO2/passkey** | Khóa riêng, khóa công khai, credential ID, RP binding, UV policy | Enrollment, user verification, recovery/sync, thiết bị bị lạm dụng |
| **Khóa bảo mật vật lý** | Thiết bị, PIN/UV nếu có, trạng thái đăng ký | Mất khóa, dùng khóa không có UV khi policy đòi UV, quy trình dự phòng |
| **Mã khôi phục** | Bí mật dùng để khôi phục quyền | Phát hành, nơi lưu, dùng lại, chia sẻ, reset |
| **Xác thực bằng chứng thư** | Khóa riêng, chứng thư, CA và trạng thái thu hồi | Khóa xuất được, quản lý chứng thư, trust store, revocation |

### Một số khác biệt cần ghi đúng

**TOTP** không tự ràng buộc mã với origin của website; mã có thể bị lừa nhập vào trang giả rồi chuyển tiếp trong thời gian hợp lệ. **WebAuthn** được thiết kế ràng buộc chữ ký với ngữ cảnh RP/origin, giúp chống một lớp phishing thường gặp, nhưng chỉ khi client và verifier kiểm tra đúng.

**User presence (UP)** khác **user verification (UV)**. Việc chạm khóa không mặc nhiên chứng minh đã dùng PIN/sinh trắc. Một passkey có UV có thể đáp ứng yêu cầu đa yếu tố trong một thao tác, nhưng không phải mọi passkey/credential đều đáp ứng cùng một mức bảo đảm hoặc chính sách về khả năng xuất khóa.

**Một authenticator mạnh không sửa được kênh recovery yếu.** Phải xem thêm cách tạo, thay thế và thu hồi nó.

## 11. Giai đoạn đăng nhập: nơi kẻ tấn công thường thử trước

Các điểm vào gồm giao diện login, API xác minh mật khẩu, OTP verifier, yêu cầu push, WebAuthn assertion và các luồng SSO.

### Các mối đe dọa chính

- **Credential stuffing/password spraying:** thử thông tin đã lộ hoặc mật khẩu yếu với nhiều tài khoản.
- **Phishing thời gian thực:** thu thập mật khẩu và mã OTP rồi chuyển tiếp đến dịch vụ thật khi còn hiệu lực.
- **OTP guessing/replay:** lợi dụng mã ngắn, thiếu rate limit hoặc chấp nhận lại mã đã dùng.
- **Bypass qua phương thức dự phòng:** chọn con đường yếu hơn từ một trang/luồng khác.
- **Enumeration:** phản hồi API cho biết tài khoản hay yếu tố nào tồn tại theo cách không cần thiết.
- **Downgrade:** dịch vụ cho bỏ qua MFA khi upstream service hoặc thiết bị báo một điều kiện không được kiểm chứng.
- **Kết quả WebAuthn không được ràng buộc đúng:** verifier bỏ qua kiểm tra challenge, origin, RP ID hoặc flags theo chính sách.

### Cách giảm rủi ro

Giới hạn thử theo tài khoản/ngữ cảnh, cảnh báo bất thường và dùng thông báo lỗi không tiết lộ quá mức. Với OTP, enforce hạn sử dụng, tính một lần và kiểm soát nhập lại. Với WebAuthn, verifier phải kiểm tra **đầy đủ ngữ cảnh mật mã**, không chỉ “có chữ ký hợp lệ”. Không cho client tự quyết định rằng MFA đã hoàn thành qua một trường request không được bảo vệ.

**Bằng chứng:** các bài kiểm tra hợp lệ/không hợp lệ phải cho thấy không thể dùng lại mã/challenge, không thể dùng assertion cho RP khác, không thể bỏ qua MFA qua endpoint thay thế và không thể suy ra tài khoản hàng loạt chỉ từ phản hồi.

## 12. Push fatigue: yếu tố sở hữu vẫn có thể bị thao túng

Một thiết bị có ứng dụng xác thực không có nghĩa mọi lượt **Approve** đều do chủ tài khoản chủ động yêu cầu. Kẻ tấn công biết mật khẩu có thể liên tục kích hoạt push khiến người dùng mệt mỏi, bị nhầm hoặc bị lừa tin rằng đây là yêu cầu hỗ trợ hợp lệ.

**Tài sản bị đe dọa:** quyết định chấp thuận, tính chính xác của ngữ cảnh đăng nhập, uy tín kênh thông báo và quyền kiểm soát tài khoản.

**Kiểm soát ưu tiên:**

- Yêu cầu **number matching** hoặc xác nhận có ngữ cảnh, thay cho nút Approve chung chung khi phù hợp.
- Giới hạn tần suất yêu cầu và chống lặp.
- Hiển thị thông tin thiết bị/ứng dụng và cảnh báo rõ khi người dùng không khởi tạo đăng nhập.
- Hỗ trợ **Từ chối / Báo cáo bất thường**.
- Giám sát nhiều yêu cầu bị từ chối hoặc không phản hồi trong thời gian ngắn.
- Ưu tiên phương thức chống phishing cho tài khoản rủi ro cao.

Number matching **giảm nguy cơ chấp thuận vô thức**, nhưng không phải cùng mức bảo vệ với chữ ký WebAuthn ràng buộc RP. Người dùng vẫn có thể bị dẫn dắt trong một luồng phishing khác.

## 13. Giai đoạn duy trì phiên: MFA đã hoàn tất nhưng rủi ro còn

Sau khi xác thực, dịch vụ thường cấp cookie hoặc token phiên. Đây là **tài sản riêng** với OTP/passkey: kẻ tấn công có một phiên hợp lệ có thể không cần vượt MFA thêm lần nữa.

### Bề mặt tấn công của phiên

- Session cookies, access/refresh tokens, thiết bị đã nhớ.
- Thời hạn hiệu lực, timeout không hoạt động, gia hạn phiên.
- Khả năng token bị lấy từ thiết bị, log, URL, extension hoặc kênh không bảo mật.
- Trang/API **“nhớ thiết bị này”**, nơi lưu và cách thu hồi trạng thái tin cậy.
- Hành động nhạy cảm thực hiện **mà không yêu cầu xác thực lại**.
- Cơ chế logout và revoke khi người dùng mất thiết bị hoặc bị chiếm tài khoản.

### Các kiểm soát cần kiểm tra

- TLS, cookie flags như `Secure`, `HttpOnly`, `SameSite` khi thích hợp và phòng vệ XSS/CSRF.
- Thời hạn, chính sách gia hạn và phát hiện hành vi phiên bất thường.
- Thu hồi phiên/token trên tất cả thiết bị khi người dùng hoặc quản trị viên cần.
- Step-up trước khi thay email khôi phục, tắt MFA, thêm authenticator hoặc cấp đặc quyền cao.
- Khi hệ thống hỗ trợ, đánh giá sender-constrained/token binding hoặc cơ chế giảm khả năng dùng lại token ở thiết bị khác.
- Rà soát các luồng “remember device” để tránh biến một phiên cũ thành ngoại lệ MFA vĩnh viễn.

**Không nhầm xác thực với phân quyền.** MFA không chữa lỗi ứng dụng cho phép một tài khoản xem dữ liệu của người khác; kiểm soát truy cập phải hoạt động ở từng tài nguyên/hành động.

## 14. Thêm, đổi và xóa yếu tố: mọi thay đổi đều là thao tác nhạy cảm

Việc thay thiết bị hoặc đổi từ TOTP sang passkey là một **thay đổi trạng thái bảo mật**. Một luồng thay đổi không được bảo vệ có thể gây hiệu ứng tương tự như đưa khóa nhà cho người lạ.

| Thao tác | Bề mặt tấn công | Kiểm soát mong đợi |
| --- | --- | --- |
| Thêm passkey/khóa | Trang thêm thiết bị, session cũ | Step-up, challenge mới, cảnh báo độc lập |
| Đổi số điện thoại | Form cập nhật hồ sơ, SMS mới | Xác minh đổi số, tránh tin riêng số cũ/mới |
| Chuyển ứng dụng TOTP | QR/seed và công cụ chuyển thiết bị | Bảo vệ secret, xác minh thiết bị mới, thu hồi cũ |
| Xóa yếu tố cuối cùng | Nút “Remove”, API quản lý | Không hạ tài khoản về trạng thái không được phép |
| Đặt yếu tố làm mặc định | Thay preference hoặc policy | Không hạ bảo đảm của tài khoản qua thay đổi dễ dàng |
| Thêm thiết bị tin cậy | Session, cookie hoặc mã xác nhận | Giới hạn và hiển thị danh sách thiết bị có thể thu hồi |
| Xóa yếu tố sau khi mất thiết bị | Help desk, giao diện recovery | Kiểm tra sở hữu, log và thông báo sau thay đổi |

Một quy tắc hữu ích là **“thay yếu tố phải có bảo đảm ít nhất tương xứng với rủi ro mà yếu tố đó đang bảo vệ”**. Cách thực hiện có thể khác giữa tài khoản cá nhân và tài khoản quản trị, nhưng không nên cho phép người chỉ có một session cũ dễ dàng xóa mọi lớp bảo vệ mà không có kiểm tra bổ sung.

## 15. Khôi phục tài khoản: điểm dễ làm sụp đổ toàn bộ MFA

Trong thực tế, người dùng có thể mất điện thoại, quên PIN, hỏng khóa bảo mật hoặc không truy cập được tài khoản đồng bộ. **Recovery** phải bảo đảm tính sẵn sàng cho người dùng hợp lệ, đồng thời không trở thành “cửa hậu” cho kẻ tấn công.

### Những điểm vào cần liệt kê

- Liên kết **Quên mật khẩu / Không thể dùng MFA**.
- Mã khôi phục một lần.
- Email hoặc SMS dùng để xác thực yêu cầu reset.
- Quy trình hỗ trợ qua điện thoại, chat, ticket hoặc gặp trực tiếp.
- Chức năng quản trị **Reset MFA / Remove authenticator**.
- Quy trình chuyển từ tài khoản/thiết bị cũ sang tài khoản mới.
- Phương thức khẩn cấp cho tổ chức.

### Các kịch bản điển hình

**R1 – Social engineering help desk:** người gọi cung cấp dữ liệu cá nhân dễ tìm để yêu cầu xóa MFA.

**R2 – Recovery channel takeover:** hộp thư hoặc số điện thoại khôi phục đã bị chiếm, nên mã/đường dẫn được gửi tới người khác.

**R3 – Recovery code reuse:** mã đã dùng vẫn được chấp nhận hoặc được lưu ở nơi dễ đọc.

**R4 – Silent enrollment after reset:** sau reset, hệ thống cho thêm yếu tố mới mà không báo tới kênh còn tin cậy.

**R5 – Denial of recovery:** quy trình quá mong manh khiến người dùng hợp lệ không thể khôi phục, đặc biệt với người chỉ có một thiết bị.

### Những kiểm soát có giá trị

- Đăng ký phương thức dự phòng khi tài khoản còn ở trạng thái tin cậy.
- Mã khôi phục đủ khó đoán, giới hạn lần dùng, lưu/truyền an toàn và không bị tái sử dụng khi chính sách yêu cầu.
- Xác minh danh tính mạnh hơn thông tin công khai; help desk có quy trình kiểm chứng, giới hạn quyền và audit.
- Đối với tài khoản có đặc quyền, cân nhắc **phê duyệt tách biệt, thời gian chờ hoặc kiểm tra bổ sung**.
- Gửi thông báo ngoài kênh vừa bị thay đổi khi khả thi.
- Thu hồi phiên/yếu tố cũ không còn tin cậy, kiểm tra lại thiết bị mới.
- Cung cấp lựa chọn dự phòng có thể tiếp cận với người dùng hợp lệ.

**Chỉ có passkey chống phishing tại đăng nhập không làm toàn bộ tài khoản chống phishing nếu recovery cho phép trở về email/SMS với kiểm soát yếu.** Mô hình đe dọa phải xem **đường đi thực tế yếu nhất còn được phép**.

## 16. Passkey đồng bộ: thêm một miền tin cậy cần quản lý

Passkey dựa trên WebAuthn có thể được **đồng bộ giữa nhiều thiết bị** trong hệ sinh thái hỗ trợ hoặc **gắn với thiết bị/khóa vật lý**.

Với passkey đồng bộ, bản đồ tài sản cần bổ sung:

- Tài khoản và chính sách bảo mật của **dịch vụ đồng bộ credential**.
- Những thiết bị được phép nhận credential.
- Quy trình cấp thiết bị mới, phục hồi thiết bị và thay đổi tài khoản đồng bộ.
- Cơ chế bảo vệ khóa trong quá trình lưu trữ/đồng bộ.
- Khả năng nhân viên sử dụng tài khoản cá nhân hay tài khoản do tổ chức quản lý.

**Syncable không tự đồng nghĩa không an toàn.** Nó tăng tiện dụng và khả năng phục hồi; song nó thay đổi giả định về **khả năng xuất/di chuyển credential và đường khôi phục**. Nếu một chính sách yêu cầu khóa không xuất khỏi phần cứng xác định, không thể coi mọi passkey đồng bộ là tương đương device-bound authenticator.

### Câu hỏi threat modeling

1. Nếu tài khoản đồng bộ bị chiếm, kẻ tấn công có thể thêm thiết bị mới nhận credential không?
2. Thiết bị mới có cần xác minh người dùng và cơ chế bảo vệ bổ sung không?
3. Người dùng có nhìn thấy và thu hồi được các thiết bị/passkeys không còn tin cậy không?
4. Khi nhân viên nghỉ việc, tổ chức có quyền quản lý nguồn đồng bộ và revoke credential không?
5. Nếu chính sách yêu cầu phần cứng hoặc mức bảo đảm cao, hệ thống có khả năng **phân biệt và enforce** loại credential phù hợp không?

Không tự khẳng định dịch vụ RP luôn biết chính xác khóa đã được sao chép bao nhiêu lần; khả năng quan sát phụ thuộc cơ chế authenticator, metadata và chính sách nền tảng.

## 17. Thu hồi, khóa tài khoản và offboarding

Khi tài khoản bị nghi ngờ xâm phạm, nhân viên rời tổ chức hoặc thiết bị mất, **thao tác revoke không chỉ là xóa một dòng trong danh sách MFA**.

### Những thứ có thể phải thu hồi riêng

- Từng authenticator/credential ID hoặc seed TOTP đã đăng ký.
- Quyền dùng số điện thoại hoặc email khôi phục cũ.
- Session cookies, refresh tokens và trạng thái trusted device.
- Quyền trong IdP, ứng dụng phụ thuộc, quyền quản trị và access tokens.
- Quyền truy cập help desk hoặc tài khoản quản trị từng được cấp cho nhân viên.
- Những mật khẩu/secret khác đã có nguy cơ bị tiết lộ.

### Rủi ro đáng chú ý

**Thu hồi authenticator không mặc nhiên kết thúc phiên đã xác thực.** Nếu session token còn hiệu lực, người đang giữ phiên có thể tiếp tục truy cập đến khi hệ thống chấm dứt hoặc từ chối token.

**Thu hồi tại IdP không tự bảo đảm mọi ứng dụng phụ thuộc lập tức từ chối session riêng.** Cần hiểu chính sách session, token, logout và cơ chế đồng bộ thu hồi của từng hệ thống.

**Xóa authenticator trên server không giống xóa credential trên thiết bị hoặc tài khoản đồng bộ.** Điều quan trọng cho quyền truy cập là server không còn chấp nhận credential đã bị revoke; việc dọn dữ liệu phía thiết bị còn phục vụ bảo mật và quyền riêng tư.

**Tiêu chí hoàn tất:** kẻ sở hữu yếu tố cũ không thể bắt đầu phiên mới, các phiên/token liên quan được xử lý theo chính sách, các ứng dụng phụ thuộc không duy trì quyền trái phép, còn người dùng hợp lệ có đường truy cập mới phù hợp.

## 18. MFA qua IdP, SSO và ứng dụng phụ thuộc

Trong kiến trúc đăng nhập tập trung, một ứng dụng có thể không tự kiểm tra OTP hay WebAuthn. Nó dựa vào **kết quả xác thực từ IdP**. Khi ấy, bề mặt tấn công nằm cả ở **liên kết tin cậy** giữa hai hệ thống.

### Tài sản và thông tin cần bảo vệ

- Assertion/token và khóa/chứng thư dùng ký/xác minh.
- Thuộc tính danh tính được ánh xạ từ IdP sang ứng dụng.
- Thông tin về **mức xác thực** nếu ứng dụng yêu cầu MFA hoặc step-up.
- Session riêng mà ứng dụng tạo sau SSO.
- Quy tắc cho phép đăng nhập dự phòng hoặc tài khoản local.

### Câu hỏi cần đặt

- Ứng dụng có **xác minh token/assertion** đúng issuer, audience, chữ ký, thời hạn và các điều kiện liên quan không?
- Ứng dụng có phân biệt **“người dùng đã đăng nhập”** với **“người dùng vừa hoàn tất MFA đủ mạnh”** không?
- Có tài khoản local hoặc giao diện cũ vẫn cho vào mà không phải qua IdP không?
- Nếu IdP đặt lại MFA, ứng dụng có nhận được tín hiệu phù hợp để yêu cầu xác thực lại không?
- Khi quyền user bị thu hồi, session tại ứng dụng phụ thuộc tồn tại đến bao giờ?

**Không dùng một biến giao diện hoặc thuộc tính do client tự khai báo để coi MFA đã hoàn thành.** Ứng dụng cần dựa trên kết quả đã được ký/xác minh và chính sách từ nguồn tin cậy.

## 19. Bộ phận hỗ trợ và quản trị: bề mặt tấn công có đặc quyền

Người dùng cuối có thể cần nhiều yếu tố để đăng nhập, nhưng nhân viên hỗ trợ đôi khi có quyền **xóa hoặc đặt lại yếu tố của người khác**. Vì vậy, quyền của help desk là một tài sản an ninh trọng yếu.

### Nguy cơ

- Lừa người hỗ trợ qua điện thoại hoặc ticket.
- Sử dụng thông tin cá nhân công khai làm “bằng chứng” phục hồi.
- Người quản trị vô tình hoặc cố ý bỏ yêu cầu MFA cho một nhóm.
- Một tài khoản hỗ trợ bị chiếm rồi reset hàng loạt.
- Break-glass account không được kiểm soát trở thành đường đi thường xuyên.
- Thay đổi policy mà log không cho biết ai, khi nào và tại sao.

### Biện pháp kiểm soát

- **Least privilege:** chỉ cấp quyền reset trong phạm vi được ủy quyền; tách quyền xem và quyền thay đổi.
- **MFA chống phishing** cho tài khoản quản trị/hỗ trợ khi khả thi.
- **Phân tách nhiệm vụ** hoặc phê duyệt bổ sung đối với reset tài khoản đặc quyền.
- Checklist xác minh danh tính độc lập cho từng yêu cầu.
- Ghi lý do/ticket, actor, subject, thiết bị/yếu tố bị thay đổi và kết quả.
- Cảnh báo reset bất thường, đặc biệt reset hàng loạt hoặc ngoài giờ.
- Rà soát định kỳ các quyền break-glass và thử quy trình khẩn cấp trong phạm vi kiểm soát.

Một quy trình vừa đủ an toàn phải **chống giả mạo yêu cầu và vẫn cho phép hỗ trợ người hợp lệ**. Không nên dựa vào “nhân viên sẽ nhận ra giọng nói” hoặc một thông tin mà nhiều người trong tổ chức có thể biết.

## 20. STRIDE như một bộ câu hỏi rà soát

**STRIDE** là một cách hệ thống hóa các loại đe dọa. Nó không thay việc hiểu nghiệp vụ, nhưng giúp nhóm kiểm tra nhiều hướng tấn công.

| Nhóm STRIDE | Câu hỏi áp dụng cho MFA | Ví dụ bề mặt |
| --- | --- | --- |
| **Spoofing – giả mạo** | Ai có thể giả làm user, thiết bị hoặc IdP? | Đăng nhập, đăng ký thiết bị, recovery |
| **Tampering – sửa đổi** | Ai có thể sửa liên kết MFA hoặc kết quả xác minh? | API thêm/xóa authenticator, cấu hình chính sách |
| **Repudiation – chối bỏ** | Có bằng chứng đủ tin cậy ai reset hoặc revoke không? | Help desk, activity log |
| **Information Disclosure – lộ thông tin** | Seed, token, recovery code hoặc metadata có bị lộ? | QR, log, backup, email |
| **Denial of Service – từ chối dịch vụ** | Người dùng có thể bị khóa do push spam hoặc mất thiết bị không? | Verifier, rate limit, recovery |
| **Elevation of Privilege – leo thang quyền** | Một phiên yếu có thể thêm MFA và chiếm quyền quản trị? | Step-up, admin override, SSO |

**Ví dụ một threat statement đầy đủ:**

> “Kẻ tấn công đã có session thường của nhân viên (điều kiện) có thể gọi chức năng thêm authenticator mà không cần step-up (điểm vào), làm thay đổi danh sách yếu tố của tài khoản (tài sản A04), từ đó duy trì quyền đăng nhập không được phép (tác động).”

Câu này cụ thể và kiểm thử được hơn “MFA có thể bị hack”. Nó dẫn trực tiếp tới câu hỏi kiểm tra: **chức năng thêm authenticator có yêu cầu xác thực lại đủ mạnh và ghi log hay không?**

## 21. Bản đồ threat → kiểm soát → bằng chứng

Bảng sau là **mẫu khởi đầu**, không thay kiểm tra môi trường thực tế.

| ID | Đe dọa | Tài sản | Kiểm soát ưu tiên | Bằng chứng cần thu |
| --- | --- | --- | --- | --- |
| T01 | Đăng ký yếu tố giả sau khi có mật khẩu | A01, A04 | Step-up, cảnh báo, challenge gắn tài khoản | Ca thử thêm yếu tố với phiên bảo đảm thấp bị từ chối |
| T02 | Seed TOTP lộ khi enrollment | A03 | Bảo vệ QR/seed, không ghi log, giới hạn quyền | Kiểm tra log và artifact không chứa secret |
| T03 | Phishing OTP thời gian thực | A01, A03 | Phương thức chống phishing, nhận diện rủi ro | Thử đăng nhập qua origin khác không sử dụng được WebAuthn |
| T04 | Push fatigue | A06, A01 | Number matching, rate limit, cảnh báo | Từ chối push lạ và giới hạn spam |
| T05 | Dùng lại OTP/challenge | A03, A01 | Chống replay, TTL, rate limit | Lần dùng lại đã chấp nhận trước đó bị từ chối |
| T06 | Chiếm session sau MFA | A07 | Cookie/token controls, revoke, step-up | Token bị revoke không còn được chấp nhận |
| T07 | Help desk reset thiếu xác minh | A05, A09 | Quy trình xác minh, phân quyền, approval | Thử yêu cầu reset không đủ bằng chứng bị từ chối |
| T08 | Tắt MFA qua API/ứng dụng cũ | A08, A01 | Policy nhất quán, không bypass | Kiểm thử tất cả kênh được phép |
| T09 | Credential đồng bộ sang thiết bị không tin cậy | A03, A11 | Bảo vệ sync account, quản lý thiết bị | Quy trình thêm/thu hồi thiết bị được kiểm soát |
| T10 | Revoke MFA nhưng còn session | A07, A04 | Thu hồi đồng bộ phiên/token | Kiểm thử sử dụng lại phiên cũ |
| T11 | SSO tin sai thông tin về MFA | A01, A08, A11 | Xác minh assertion và mức xác thực | Assertion không hợp lệ/bảo đảm thiếu bị từ chối |
| T12 | Sửa/xóa log reset | A10, A09 | Audit phân quyền, lưu tập trung, bảo vệ tính toàn vẹn | Có log cho mọi thao tác đặc quyền và cảnh báo sửa đổi |

Một bảng quản lý thực tế nên bổ sung **owner, mức độ, trạng thái, ngày xem xét, kiểm soát hiện có, kiểm soát còn thiếu và ngày kiểm thử lại**.

## 22. Đánh giá rủi ro theo tác động và khả năng xảy ra

Một thang **định tính** đơn giản có thể giúp ưu tiên mà không tạo cảm giác chính xác giả:

**Tác động (I):**
- **1 – Thấp:** ảnh hưởng hạn chế, khắc phục đơn giản.
- **2 – Trung bình:** chiếm một tài khoản thường, gián đoạn dịch vụ hoặc lộ một phần dữ liệu.
- **3 – Cao:** chiếm tài khoản đặc quyền, thay đổi MFA hàng loạt, mất dữ liệu nhạy cảm hoặc gián đoạn diện rộng.

**Khả năng xảy ra (L):**
- **1 – Thấp:** cần điều kiện khó đồng thời đáp ứng, đã có nhiều kiểm soát hiệu quả.
- **2 – Trung bình:** có kịch bản khả thi trong môi trường đang xét.
- **3 – Cao:** điểm vào dễ tiếp cận, ít rào cản và có dấu hiệu tấn công thực tế trong ngữ cảnh tương tự.

**Ưu tiên minh họa:** dùng cặp `(I,L)` và trạng thái kiểm soát, không chỉ lấy phép nhân làm “xác suất khoa học”. Ví dụ:

| Kịch bản | I | L | Nhận xét ưu tiên |
| --- | --- | --- | --- |
| Reset MFA quản trị chỉ dựa vào cuộc gọi | 3 | 3 | **Rất cao:** cần xử lý trước triển khai |
| Thiếu cảnh báo khi thêm passkey mới | 2–3 | 2 | Cao nếu phiên có thể bị đánh cắp |
| TOTP dùng lại một mã đã chấp nhận | 2 | 2 | Cần sửa verifier và giới hạn thử |
| Khóa dự phòng của một user thường bị mất | 1–2 | 2 | Ưu tiên theo khả năng recovery hợp pháp |

Các con số trên **chỉ là ví dụ lập kế hoạch**. Thang đo thực tế phụ thuộc loại dữ liệu, quyền tài khoản, số lượng người dùng, tần suất phơi nhiễm và năng lực phòng thủ.

### Phân biệt rủi ro vốn có và rủi ro còn lại

- **Inherent risk:** rủi ro nếu chưa tính những kiểm soát hiện có.
- **Existing controls:** các biện pháp thực sự đang hoạt động, không chỉ được ghi trong tài liệu.
- **Residual risk:** rủi ro sau khi đã xem hiệu quả kiểm soát.
- **Decision:** chấp nhận, giảm thiểu, tránh, chuyển giao một phần hoặc theo dõi theo quy trình tổ chức.

**“Đã bật MFA” chỉ là một kiểm soát trong danh sách, không phải kết luận rủi ro còn lại bằng không.**

## 23. Ví dụ thực hành: threat model cho cổng quản trị doanh nghiệp

Giả định một cổng quản trị dùng SSO. Người quản trị xác thực bằng passkey có user verification; nếu mất thiết bị thì gọi help desk để reset. Sau SSO, cổng phát session cookie có hiệu lực theo chính sách. Hệ thống có API quản lý thiết bị và nhật ký sự kiện.

### Bước A — Chọn tài sản trọng yếu

- **A01:** quyền kiểm soát tài khoản quản trị.
- **A04:** danh sách authenticator được phép.
- **A05:** khả năng reset/khôi phục.
- **A07:** phiên quản trị còn hiệu lực.
- **A09:** quyền của help desk.
- **A10:** bằng chứng các lần reset/đăng nhập.

### Bước B — Đánh dấu ba ranh giới nguy hiểm nhất

1. Người ngoài ↔ help desk: xác minh danh tính qua kênh có thể bị giả mạo.
2. Phiên người dùng ↔ API thêm passkey: session cũ có đủ bảo đảm để làm thao tác nhạy cảm không?
3. IdP ↔ cổng quản trị: session cũ tại ứng dụng có bị thu hồi khi IdP reset authenticator không?

### Bước C — Viết các kịch bản có thể kiểm thử

**S1:** Một người chỉ biết thông tin nhân sự công khai yêu cầu help desk reset MFA. **Điều kiện đạt:** yêu cầu không được chấp thuận nếu thiếu bằng chứng/phê duyệt theo chính sách, có log và cảnh báo.

**S2:** Người có session quản trị bị chiếm cố thêm một passkey mới. **Điều kiện đạt:** API yêu cầu step-up đủ mạnh, không dựa riêng vào quyền sở hữu cookie cũ.

**S3:** Authenticator của quản trị viên bị revoke, nhưng ứng dụng vẫn giữ session. **Điều kiện đạt:** chính sách thu hồi có xác định rõ session nào phải chấm dứt, thời điểm và chứng cứ kiểm thử.

**S4:** Một luồng login cũ không qua IdP vẫn tồn tại. **Điều kiện đạt:** mọi đường truy cập quản trị đều enforce chính sách xác thực tương ứng hoặc được gỡ bỏ/kiểm soát đặc biệt.

### Bước D — Ghi quyết định

| Hạng mục | Phát hiện giả định | Hành động ưu tiên |
| --- | --- | --- |
| Help desk reset | Thiếu xác minh độc lập | Thêm quy trình approval và audit |
| Thêm passkey | Chỉ cần session còn hiệu lực | Bắt buộc xác thực lại phù hợp |
| Revoke | IdP và ứng dụng chưa đồng bộ session | Thiết kế logout/revocation contract |
| API cũ | Có local login không MFA | Đóng đường bypass hoặc enforce policy |
| Audit | Không ghi ID người reset | Bổ sung event có actor/subject và reason |

Đây là **bài tập phân tích**, không phải kết quả kiểm thử của một hệ thống thật. Khi áp dụng, mỗi phát hiện cần gắn owner, ticket và dữ liệu quan sát thực tế.

## 24. Cách kiểm thử không gây thay đổi trái phép

Threat modeling có giá trị khi dẫn tới **validation** trong môi trường được ủy quyền. Những ca kiểm thử tiêu biểu:

| Nhóm | Ca thử | Kết quả mong đợi |
| --- | --- | --- |
| Enrollment | Thêm yếu tố khi phiên chưa đủ mức bảo đảm | Bị yêu cầu xác thực lại hoặc từ chối |
| Enrollment | Đăng ký credential cho tài khoản khác | Bị từ chối, có event phù hợp |
| OTP | Mã sai, hết hạn hoặc đã sử dụng | Không được chấp nhận |
| Push | Nhiều yêu cầu không do người dùng tạo | Có giới hạn/thông báo, không tự approve |
| WebAuthn | Challenge hết hạn, RP/origin không khớp, thiếu UV khi policy đòi UV | Verifier từ chối |
| Session | Sử dụng session sau khi revoke theo chính sách | Không còn được chấp nhận |
| Recovery | Help desk reset với bằng chứng không đủ | Không reset, ghi nhận yêu cầu |
| Recovery | Dùng lại mã khôi phục đã tiêu thụ | Bị từ chối |
| Change | Xóa yếu tố cuối cùng trái chính sách | Bị chặn hoặc chuyển sang quy trình an toàn |
| SSO | Assertion sai issuer/audience hoặc thiếu mức xác thực | Bị ứng dụng từ chối |
| Audit | Reset/thêm/xóa MFA | Ghi actor, subject, thời điểm, loại thay đổi và kết quả |
| Availability | Mất thiết bị chính và có phương án dự phòng hợp lệ | Khôi phục được mà không hạ thấp bảo đảm trái chính sách |

Những phép thử này phải dùng **tài khoản, thiết bị, log và dữ liệu thử nghiệm thuộc quyền kiểm soát**, theo quy trình phê duyệt của tổ chức. Không thử lừa hỗ trợ thật, chiếm kênh liên lạc, đánh cắp phiên hoặc thao tác trên tài khoản của người khác.

## 25. Nhật ký, phát hiện bất thường và quyền riêng tư

Các sự kiện nên quan sát được bao gồm:

- Đăng nhập thành công/thất bại; phương thức xác thực và mức bảo đảm liên quan.
- Đăng ký, xác minh, thêm, xóa và thay thế authenticator.
- Đổi email, số điện thoại, kênh khôi phục hoặc chính sách MFA.
- Yêu cầu recovery/reset, chủ thể yêu cầu, người phê duyệt và kết quả.
- Nhiều lần gửi push hoặc nhập OTP sai trong một khoảng ngắn.
- Thu hồi credential, token, session, khóa tài khoản hoặc offboarding.
- Thay đổi quyền help desk/admin và thay đổi chính sách IdP.

**Không lưu chính nội dung OTP, seed, recovery code, private key hoặc session token trong log.** Chỉ ghi metadata tối thiểu để truy vết, bảo vệ tính toàn vẹn và hạn chế quyền đọc.

### Những cảnh báo đáng ưu tiên

- Thêm yếu tố mới ngay sau đăng nhập bất thường.
- Reset MFA cho tài khoản có quyền cao ngoài quy trình thông thường.
- Hàng loạt yêu cầu push bị từ chối hoặc không phản hồi.
- Nhiều tài khoản được reset bởi một tài khoản hỗ trợ trong khoảng ngắn.
- Vô hiệu hóa MFA hoặc sửa fallback policy ở diện rộng.
- Phiên tiếp tục hoạt động bất thường sau khi credential bị revoke.

Tín hiệu IP, vị trí và thiết bị chỉ là **dấu hiệu hỗ trợ đánh giá**, không phải bằng chứng tuyệt đối về người thật. Các cơ chế theo dõi cũng phải tuân thủ quy định quyền riêng tư, retention và phân quyền tương ứng.

## 26. Bài tập tự đánh giá

### Câu 1 — Xác định tài sản

Một tài khoản có hai passkey. Kẻ tấn công không lấy được khóa riêng nhưng sửa được danh sách credential trên server để thêm khóa của mình.

**Hỏi:** Tài sản nào bị xâm phạm?

**Đáp án:** Chủ yếu là **tính toàn vẹn của quan hệ tài khoản–authenticator (A04)** và quyền kiểm soát danh tính (A01). Không cần lộ private key hiện có để gây chiếm tài khoản.

### Câu 2 — Ranh giới tin cậy

Một dịch vụ gửi SMS OTP qua nhà cung cấp viễn thông bên ngoài.

**Hỏi:** Điểm nào cần đưa vào threat model?

**Đáp án:** Ranh giới dịch vụ xác thực ↔ nhà cung cấp SMS ↔ thiết bị/người sở hữu số; phải xét việc đổi/chuyển số, kiểm soát kênh, độ tin cậy và hậu quả nếu số không còn thuộc chủ tài khoản.

### Câu 3 — Phương thức đăng nhập mạnh nhưng recovery yếu

Tài khoản dùng passkey với UV. Help desk có thể bỏ passkey khi người gọi biết tên và phòng ban.

**Hỏi:** Biện pháp ưu tiên?

**Đáp án:** Bảo vệ **recovery/admin reset** bằng xác minh độc lập, quyền tối thiểu, phê duyệt đối với tài khoản nhạy cảm, log và cảnh báo. Nâng cấp riêng passkey không chữa đường bypass này.

### Câu 4 — Thu hồi không đủ

Quản trị viên xóa TOTP của tài khoản bị chiếm; ứng dụng phụ thuộc vẫn chấp nhận session cookie cũ.

**Hỏi:** Vì sao “đã revoke MFA” chưa đủ?

**Đáp án:** Vì **session (A07)** là tài sản riêng với authenticator (A03/A04). Cần xử lý session/token và chính sách logout giữa IdP với ứng dụng.

### Câu 5 — Passkey đồng bộ

Một tổ chức cho phép passkey đồng bộ vào tài khoản cá nhân của nhân viên.

**Hỏi:** Bổ sung những gì vào mô hình?

**Đáp án:** Tài khoản đồng bộ, quy trình thêm thiết bị/khôi phục, quyền quản lý thiết bị, offboarding và khả năng thu hồi credential; phân biệt yêu cầu về khóa xuất được/không xuất được với khả năng chống phishing.

### Câu 6 — Trọng tâm kiểm thử

Một kỹ sư đề xuất chỉ kiểm tra “đăng nhập sai OTP bị từ chối” rồi tuyên bố MFA an toàn.

**Hỏi:** Thiếu những giai đoạn nào?

**Đáp án:** Ít nhất còn enrollment, thay/xóa yếu tố, recovery/help desk, session, SSO/fallback, revoke, logging và khả năng truy cập hợp pháp khi mất thiết bị. Một ca OTP sai không đại diện cho toàn bộ vòng đời.

## 27. Mẫu phiếu threat model để nhóm cùng sử dụng

Có thể ghi mỗi đe dọa trên một dòng:

| Trường | Nội dung cần điền |
| --- | --- |
| **ID và tên** | Ví dụ `MFA-T07 – Help desk reset sai người` |
| **Tài sản** | A01, A04, A05, A09 |
| **Vòng đời** | Khôi phục/yếu tố bị thay thế |
| **Điểm vào** | Help desk, ticket, API reset |
| **Ranh giới** | Người gọi bên ngoài → nhân viên có quyền |
| **Khả năng kẻ tấn công** | Có thông tin nhân sự công khai, không có yếu tố MFA |
| **Kịch bản** | Yêu cầu xóa authenticator của người khác |
| **Tác động** | Chiếm tài khoản hoặc chủ tài khoản bị khóa |
| **Kiểm soát hiện tại** | Ví dụ quy trình xác minh + approval |
| **Khoảng trống** | Ví dụ chưa audit người phê duyệt |
| **I/L và ưu tiên** | Chọn theo ngữ cảnh tổ chức |
| **Owner** | Nhóm chịu trách nhiệm |
| **Kiểm thử** | Ca thử từ chối reset không đủ bằng chứng |
| **Trạng thái/định kỳ rà soát** | Mở/đang xử lý/đã kiểm chứng, ngày kiểm lại |

**Không điền “đã kiểm chứng” chỉ vì một chính sách được viết ra.** Cần có bằng chứng cấu hình, kết quả test hoặc bản ghi vận hành tương ứng. Nếu chưa biết một điểm vào có tồn tại không, ghi **chưa xác minh** và giao người chịu trách nhiệm xác nhận.

## 28. Checklist trước khi chốt mô hình đe dọa MFA

- [ ] Có phạm vi, kiến trúc, loại tài khoản và phương thức xác thực cụ thể.
- [ ] Có danh mục tài sản bao gồm bí mật, trạng thái liên kết, phiên, recovery và audit.
- [ ] Có điểm vào ở web/mobile/API, help desk, IdP, SMS/email, thiết bị và đồng bộ passkey.
- [ ] Có ranh giới tin cậy giữa user, authenticator, verifier, bên thứ ba và ứng dụng phụ thuộc.
- [ ] Đã xét cả **cấp tài khoản/đăng ký yếu tố**, không chỉ form login.
- [ ] Đã đánh giá TOTP/SMS/push/WebAuthn theo đúng đặc tính và giới hạn của mỗi cơ chế.
- [ ] Có kiểm soát chống replay, giới hạn thử và cảnh báo cho các phương thức phù hợp.
- [ ] Nếu dùng WebAuthn, verifier kiểm tra challenge, origin, RP ID, chữ ký và UV/UP theo policy.
- [ ] Đã kiểm tra thao tác thêm, đổi, xóa yếu tố và trusted device có yêu cầu step-up thích hợp.
- [ ] Đã kiểm tra **help desk reset**, recovery code và các kênh fallback.
- [ ] Đã tính tới đồng bộ passkey, di chuyển thiết bị và thu hồi sau offboarding.
- [ ] Đã kiểm tra session/token sau khi xóa yếu tố hoặc khóa tài khoản.
- [ ] Đã kiểm tra đường đăng nhập cũ, local account và ứng dụng SSO không bypass MFA.
- [ ] Quyền quản trị/hỗ trợ tuân thủ least privilege và có kiểm toán.
- [ ] Có log cho sự kiện trọng yếu nhưng không để lộ OTP, seed, recovery code hoặc token.
- [ ] Có kế hoạch cho người dùng mất thiết bị và khả năng tiếp cận phù hợp.
- [ ] Đã đánh giá rủi ro với giả định rõ, có owner, biện pháp xử lý và tiêu chí kiểm thử.
- [ ] Bản mô hình được rà lại khi thêm phương thức mới, thay IdP, đổi recovery hoặc phát sinh sự cố.

## Ghi nhớ

- **MFA là một vòng đời bảo mật**, không chỉ màn hình nhập yếu tố thứ hai.
- **Tài sản quan trọng** gồm khóa/bí mật, liên kết tài khoản–authenticator, phiên, quyền quản trị, recovery và bằng chứng kiểm toán.
- **Bề mặt tấn công** xuất hiện ở enrollment, login, session, thay thiết bị, reset, revoke, SSO và help desk.
- **Ranh giới tin cậy** quyết định nơi nào cần xác minh độc lập: user ↔ dịch vụ, dịch vụ ↔ bên thứ ba, IdP ↔ ứng dụng, help desk ↔ tài khoản.
- **Phương thức chống phishing như WebAuthn không tự bảo vệ recovery hay phiên bị đánh cắp.**
- **Thu hồi yếu tố không luôn đồng nghĩa thu hồi phiên**, và khóa không thể xuất không tự ngăn việc lạm dụng một phiên hợp lệ.
- Threat model hữu ích khi mỗi kịch bản có đủ **tài sản, điều kiện, điểm vào, tác động, kiểm soát, bằng chứng và người chịu trách nhiệm**.

### Tài liệu tham khảo

- [NIST SP 800-63B – Authentication and Authenticator Management](https://pages.nist.gov/800-63-4/sp800-63b.html): vòng đời authenticator, xác thực, khôi phục, mức bảo đảm và các giới hạn kỹ thuật.
- [OWASP – Multifactor Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html): lựa chọn yếu tố, rủi ro phishing, enrollment và recovery.
- [OWASP – Threat Modeling Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Threat_Modeling_Cheat_Sheet.html): phương pháp xác định tài sản, luồng dữ liệu, ranh giới và threat scenarios.
- [OWASP – Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html): đăng nhập, kiểm soát thử sai và xác thực lại.
- [OWASP – Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html): bảo vệ cookie/token, thời hạn và thu hồi phiên.
- [W3C – Web Authentication (WebAuthn)](https://www.w3.org/TR/webauthn-3/): challenge, RP ID, origin, user presence, user verification và xác minh chữ ký.
- [FIDO Alliance – Passkeys](https://fidoalliance.org/passkeys/): nguyên tắc passkeys và những mô hình lưu/đồng bộ credential.
- [IETF RFC 6238 – Time-Based One-Time Password Algorithm](https://www.rfc-editor.org/rfc/rfc6238): đặc điểm TOTP và giới hạn thời gian.
- [IETF RFC 4226 – HMAC-Based One-Time Password Algorithm](https://www.rfc-editor.org/rfc/rfc4226): đặc điểm HOTP và xác minh bộ đếm.

> **Phạm vi sử dụng:** Các bảng và kịch bản là ví dụ học thuật để xây dựng mô hình đe dọa trong phạm vi được ủy quyền. Khi áp dụng cho một hệ thống thật, cần thay giả định bằng kiến trúc/threat intelligence phù hợp, kiểm tra phiên bản tiêu chuẩn có hiệu lực và đánh giá các yêu cầu pháp lý hoặc tổ chức liên quan.
