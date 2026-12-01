# Các thành phần và luồng xác thực từ ứng dụng đến bộ xác minh MFA

**Xác thực đa yếu tố (Multi-Factor Authentication – MFA)** là quá trình kiểm tra danh tính bằng **ít nhất hai yếu tố thuộc các nhóm độc lập**: điều người dùng **biết**, vật người dùng **sở hữu** và đặc điểm người dùng **là**. Trong một hệ thống thực tế, MFA không chỉ là màn hình nhập mã sáu chữ số. Đằng sau màn hình đó có ứng dụng, phiên đăng nhập, dịch vụ định danh, chính sách bảo mật, bộ xác minh (*verifier*) và thiết bị hoặc phương thức xác thực (*authenticator*) của người dùng.

Chủ đề của bài thuộc phần **Nền tảng xác thực đa yếu tố**. Nội dung tập trung vào câu hỏi: **Một yêu cầu đăng nhập đi từ ứng dụng đến bộ xác minh MFA bằng cách nào, ai kiểm tra bằng chứng và ai có quyền quyết định cấp phiên truy cập?** Các sơ đồ và ví dụ sử dụng khái niệm bảo mật chung, không phụ thuộc ngôn ngữ lập trình, nền tảng di động hay framework ứng dụng.

Sau khi học, bạn có thể xác định đúng vai trò của từng thành phần, mô tả các luồng đăng ký và xác minh MFA, phân biệt phương thức TOTP, push và WebAuthn/FIDO2, đồng thời nhận diện các điểm có thể xảy ra chiếm đoạt phiên, giả mạo yêu cầu, replay hoặc vượt qua bước xác minh.

## 1. MFA là kiểm chứng các yếu tố, không phải đếm số màn hình

Ba nhóm yếu tố xác thực thường gặp:

| Nhóm yếu tố | Ý nghĩa | Ví dụ | Điểm cần hiểu |
| --- | --- | --- | --- |
| **Knowledge – Điều biết** | Người dùng chứng minh biết một bí mật. | Mật khẩu, PIN độc lập. | Hai mật khẩu vẫn thuộc **cùng một nhóm**, không tự thành MFA. |
| **Possession – Điều sở hữu** | Người dùng chứng minh kiểm soát một vật hoặc khóa xác thực. | Khóa bảo mật, ứng dụng giữ TOTP seed, thiết bị lưu khóa riêng. | Phải kiểm chứng khả năng sở hữu, không chỉ hỏi người dùng có điện thoại hay không. |
| **Inherence – Đặc điểm sinh trắc** | Người dùng chứng minh một đặc điểm vật lý/hành vi. | Vân tay, khuôn mặt khi được kiểm tra phù hợp. | Một mình sinh trắc không tự tạo hai yếu tố. |

Một số yếu tố còn được dùng trong **xác thực có ngữ cảnh** (*risk/context signals*), như IP, vị trí tương đối, thời gian hoặc thiết bị quen thuộc. Chúng hữu ích cho đánh giá rủi ro nhưng **không tự trở thành một yếu tố MFA độc lập**. Tương tự, nhập mật khẩu hai lần chỉ lặp lại cùng loại bằng chứng.

### Ví dụ phân loại

| Trải nghiệm | Là MFA không? | Lý do |
| --- | --- | --- |
| Mật khẩu + TOTP từ ứng dụng xác thực đã đăng ký | **Có thể là MFA** | Kết hợp knowledge với possession nếu việc chứng minh sở hữu token/seed được thiết kế và bảo vệ đúng. |
| Mật khẩu + một mật khẩu khác | **Không** | Cả hai là knowledge. |
| Mật khẩu + câu hỏi bí mật | **Không** | Câu hỏi bí mật cũng dựa vào knowledge, thường dễ bị suy đoán. |
| Khóa bảo mật FIDO2 có yêu cầu xác minh PIN/sinh trắc tại thiết bị | **Có thể là xác thực đa yếu tố bằng một authenticator** | Sở hữu khóa + xác minh người dùng tại authenticator; bảo đảm còn phụ thuộc chính sách, loại khóa và kết quả kiểm chứng. |
| Face ID hoặc vân tay dùng để mở một passkey | **Không chỉ là sinh trắc được gửi đến website** | Sinh trắc thường được kiểm tra **cục bộ** để mở quyền sử dụng khóa; website nhận bằng chứng mật mã. |
| Mật khẩu + email chứa liên kết khi email dùng chung cơ chế truy cập hoặc bị chiếm | **Không nên mặc định là hai yếu tố độc lập** | Độ độc lập và quyền kiểm soát hộp thư cần được đánh giá. |
| Mật khẩu + “thiết bị đã ghi nhớ” không cần kiểm tra lại | **Không mặc nhiên là MFA mới** | Đây có thể là chính sách miễn/giảm bước xác minh dựa trên phiên hoặc rủi ro. |

**MFA và “hai bước” không hoàn toàn đồng nghĩa.** Một quy trình có thể có nhiều bước nhưng vẫn chỉ kiểm tra knowledge. Ngược lại, một passkey được mở bằng thao tác xác minh người dùng cục bộ có thể thực hiện một lần tương tác nhưng đáp ứng yêu cầu đa yếu tố theo loại authenticator và chính sách phù hợp.

## 2. Các thành phần trong kiến trúc MFA

Hệ thống có thể đặt các thành phần trong cùng dịch vụ hoặc tách thành nhiều dịch vụ. Điều quan trọng là **vai trò và ranh giới tin cậy**, không phải tên sản phẩm.

| Thành phần | Vai trò chính | Điều không nên tự suy diễn |
| --- | --- | --- |
| **Người dùng / Subscriber** | Chủ tài khoản yêu cầu đăng nhập hoặc thực hiện hành động cần xác minh. | Việc người dùng thấy thông báo không chứng minh họ đã đồng ý một yêu cầu hợp lệ. |
| **Client / User agent** | Trình duyệt, ứng dụng di động hoặc client chuyển tương tác với dịch vụ. | Client không phải nguồn tin cậy tuyệt đối; dữ liệu từ client cần kiểm tra phía server. |
| **Ứng dụng / Relying Party (RP)** | Cung cấp tài nguyên, yêu cầu xác thực và quyết định cấp quyền ứng dụng dựa trên kết quả đáng tin cậy. | RP không nhất thiết trực tiếp biết seed TOTP hoặc khóa riêng của người dùng. |
| **Identity Provider (IdP) / Authentication Server** | Xác thực người dùng, áp chính sách, có thể điều phối các yếu tố và phát hành assertion/token cho RP. | IdP có thể tích hợp verifier trong cùng hệ thống; không bắt buộc là dịch vụ tách riêng. |
| **MFA Policy / Risk Engine** | Quyết định cần phương thức nào, mức bảo đảm nào và khi nào phải step-up. | Risk score không tự chứng minh danh tính hoặc thay cho verification. |
| **MFA Verifier** | Kiểm tra bằng chứng của authenticator: OTP, chữ ký mật mã, thử thách push được xác nhận theo quy tắc. | Không phải chỉ “so sánh mã”; một số phương thức đòi kiểm tra origin, challenge, khóa công khai và trạng thái thiết bị. |
| **Authenticator** | Thiết bị, phần mềm hoặc phần cứng tạo bằng chứng từ secret/khóa được bảo vệ. | Không đồng nghĩa với ứng dụng nhập mã. Thiết bị có thể xác minh người dùng cục bộ. |
| **Credential / Authenticator Registry** | Lưu liên kết tài khoản ↔ authenticator, khóa công khai, seed được bảo vệ, chính sách và metadata. | Không lưu khóa riêng FIDO/WebAuthn của người dùng trên RP/IdP. |
| **Session & Token Service** | Thiết lập, gia hạn, thu hồi và ràng buộc phiên sau khi xác thực thành công. | Kết quả một challenge không tự là quyền truy cập vô thời hạn. |
| **Audit / Monitoring** | Ghi sự kiện enrollment, verification, reset, thất bại và hoạt động bất thường. | Không nên lưu nguyên mã OTP, seed, mật khẩu hoặc raw assertion nhạy cảm trong log. |

### Phân biệt IdP, authenticator và verifier

**Authenticator** là thứ người dùng kiểm soát: ví dụ ứng dụng sinh TOTP, khóa FIDO hoặc trình xác thực passkey trên thiết bị. **Verifier** là phía **kiểm tra bằng chứng** do authenticator tạo ra. **IdP** có thể sở hữu verifier, gọi một dịch vụ MFA ngoài hoặc tự tích hợp các chức năng đó.

Trong mô hình sử dụng dịch vụ định danh tập trung, ứng dụng RP thường **chỉ cần nhận kết quả xác thực đáng tin cậy** từ IdP và áp dụng chính sách truy cập. Nếu ứng dụng tự xây login và MFA, chức năng IdP/verifier/session có thể tồn tại ngay trong backend của ứng dụng. Sự khác biệt là **cách phân tách trách nhiệm**, không phải lúc nào cũng có ba máy chủ.

## 3. Sơ đồ tổng thể: từ ứng dụng tới bộ xác minh MFA

```mermaid
flowchart LR
    U["Người dùng"] --> C["Trình duyệt / Ứng dụng"]
    C --> RP["Ứng dụng RP"]
    RP --> IDP["IdP / Authentication Server"]
    IDP --> PE["Policy / Risk Engine"]
    PE --> VER["MFA Verifier"]
    VER <--> REG["Credential / Authenticator Registry"]
    C <--> AUTH["Authenticator của người dùng"]
    C --> IDP
    AUTH -. "OTP hoặc bằng chứng mật mã<br/>theo giao thức" .-> C
    VER --> IDP
    IDP -. "Kết quả/assertion đáng tin cậy" .-> RP
    RP --> SESS["Phiên ứng dụng và quyền truy cập"]
    IDP --> AUD["Audit / Security Monitoring"]
    RP --> AUD
```

Sơ đồ biểu diễn **luồng chức năng**, không phải tất cả các kết nối mạng bắt buộc. Ví dụ:

- Với **TOTP**, authenticator sinh mã trên thiết bị; người dùng nhập mã vào client, rồi client gửi qua kênh bảo vệ đến verifier.
- Với **WebAuthn/passkey**, trình duyệt và authenticator phối hợp tạo **chữ ký cho challenge**; verifier kiểm tra chữ ký và những ràng buộc RP ID/origin. Khóa riêng không được gửi tới verifier.
- Với **push approval**, verifier/IdP có thể gửi một thông báo qua dịch vụ push đến thiết bị, nhưng yêu cầu và phản hồi phải được ràng buộc với **giao dịch đăng nhập cụ thể**.

### Ba ranh giới tin cậy cơ bản

1. **Client ↔ RP/IdP:** mọi input và trạng thái client có thể bị giả mạo. Cần TLS, chống CSRF/replay theo giao thức và server-side validation.
2. **IdP ↔ Verifier / credential store:** chỉ dịch vụ được cấp quyền mới được kiểm tra/đọc dữ liệu authenticator; cần xác thực dịch vụ, phân quyền và audit.
3. **IdP ↔ RP:** RP phải xác minh kết quả, issuer/audience, chữ ký, thời hạn và yêu cầu mức xác thực; không tin một chuỗi “MFA passed” do client tự gửi.

Nếu IdP và verifier nằm chung tiến trình, ranh giới 2 vẫn tồn tại ở **quyền truy cập chức năng và dữ liệu**, dù không có HTTP request riêng.

## 4. Luồng 1 — Đăng ký yếu tố xác thực (*enrollment/binding*)

Trước khi mã TOTP hoặc passkey có thể được dùng, hệ thống phải **gắn authenticator vào đúng tài khoản**. Enrollment thường là một thao tác nhạy cảm hơn đăng nhập thông thường vì nếu kẻ tấn công đăng ký thiết bị của mình, chúng có thể kiểm soát các lần xác thực về sau.

### Các bước logic

1. Người dùng đăng nhập vào một **phiên đã đủ tin cậy** và yêu cầu thêm authenticator.
2. RP/IdP yêu cầu **xác thực lại hoặc step-up** nếu thao tác thêm phương thức có rủi ro cao.
3. Hệ thống tạo một **enrollment transaction** có định danh, thời hạn, account binding và trạng thái đang chờ.
4. Verifier chuẩn bị dữ liệu đăng ký phù hợp với loại authenticator.
5. Người dùng hoàn tất thao tác trên thiết bị hoặc ứng dụng xác thực.
6. Verifier kiểm tra **bằng chứng sở hữu authenticator mới**; không chỉ kiểm tra rằng QR hoặc màn hình đã được mở.
7. Hệ thống đánh dấu phương thức đã active cho đúng tài khoản, ghi audit và gửi thông báo qua kênh tin cậy.
8. Các phương thức phục hồi hoặc thiết bị dự phòng được thiết lập theo chính sách, không bỏ qua kiểm tra danh tính.

### Trường hợp TOTP

Verifier tạo một **shared secret** ngẫu nhiên và liên kết nó với tài khoản, phương thức, định danh credential và chính sách xác minh. Ứng dụng authenticator có thể nhập secret qua mã QR hoặc đường provisioning được bảo vệ. Một mã TOTP được sinh bởi ứng dụng phải được xác minh **trước khi kích hoạt** phương thức đó.

Các yêu cầu an toàn quan trọng:

- Dùng nguồn ngẫu nhiên mật mã phù hợp, không dùng chuỗi đoán được hoặc chia sẻ secret giữa tài khoản.
- Chỉ cho hiển thị/provision secret trong đúng phiên enrollment và tránh để nó lọt vào analytics, browser history, cache, log hoặc ảnh chụp ngoài ý muốn.
- Bảo vệ seed TOTP ở phía verifier bằng mã hóa lưu trữ, phân quyền dịch vụ và quản lý khóa phù hợp; cần secret để tính toán mã hợp lệ nên **không thể thay thế đơn giản bằng password hash một chiều** như với mật khẩu.
- Kiểm tra mã lần đầu để chứng minh authenticator thực sự đã được người dùng thiết lập.
- Giới hạn thời gian và số lần thử enrollment; hủy transaction không hoàn tất.

### Trường hợp WebAuthn/passkey

Verifier/RP tạo **challenge** ngẫu nhiên gắn với tài khoản và đúng RP ID/origin dự kiến. Client dùng giao thức WebAuthn để làm việc với authenticator. Authenticator tạo hoặc sử dụng cặp khóa và trả thông tin đăng ký gồm **khóa công khai** và những dữ liệu cần thiết để kiểm chứng.

Verifier xác nhận challenge, RP ID/origin và cấu trúc dữ liệu đăng ký theo tiêu chuẩn; khóa riêng được bảo vệ bởi authenticator hoặc cơ chế passkey được hỗ trợ. Tùy chính sách có thể kiểm tra thêm user verification, loại authenticator, attestation và các thuộc tính cần thiết. **Attestation không phải lúc nào cũng bắt buộc**; chính sách có thể khác giữa ứng dụng phổ thông và hệ thống yêu cầu độ bảo đảm cao.

Không thu thập hoặc gửi **ảnh vân tay/khuôn mặt** về backend chỉ để sử dụng WebAuthn. Việc xác minh sinh trắc, nếu được dùng để mở khóa authenticator, thường diễn ra **trên thiết bị**.

```mermaid
sequenceDiagram
    actor U as Người dùng
    participant C as Client
    participant IDP as IdP / Policy
    participant V as MFA Verifier
    participant A as Authenticator
    U->>C: Yêu cầu thêm phương thức
    C->>IDP: Enrollment request trong phiên hợp lệ
    IDP->>IDP: Kiểm tra xác thực lại/step-up
    IDP->>V: Tạo giao dịch đăng ký cho tài khoản
    V-->>C: Challenge / provisioning data có thời hạn
    C->>A: Thiết lập authenticator
    A-->>C: Bằng chứng/credential registration
    C->>V: Gửi bằng chứng đăng ký
    V->>V: Kiểm tra và liên kết credential
    V-->>IDP: Enrollment thành công/thất bại
    IDP-->>C: Xác nhận và thông báo bảo mật
```

Sơ đồ gộp các bước theo chức năng. Với WebAuthn, trình duyệt tương tác qua API chuẩn; với TOTP, người dùng nhập mã thử từ authenticator. **Không thiết kế một API đăng ký dùng chung bằng cách bỏ qua các ràng buộc riêng của từng phương thức.**

## 5. Luồng 2 — Đăng nhập có MFA (*authentication flow*)

Một lần đăng nhập có thể bắt đầu bằng mật khẩu, bằng một authenticator đa yếu tố hoặc bằng một phương thức khác được chính sách chấp nhận. Ví dụ điển hình sau sử dụng **mật khẩu + yếu tố thứ hai**, nhưng logic quản lý kết quả tương tự khi dùng một authenticator đa yếu tố được chính sách chấp nhận.

### Luồng chuẩn qua IdP

```mermaid
sequenceDiagram
    actor U as Người dùng
    participant C as Trình duyệt / App
    participant RP as Ứng dụng RP
    participant IDP as IdP / Auth Service
    participant P as Policy Engine
    participant V as MFA Verifier
    participant A as Authenticator
    U->>C: Mở tài nguyên cần đăng nhập
    C->>RP: Truy cập khi chưa có phiên
    RP-->>C: Chuyển tới luồng đăng nhập hợp lệ
    C->>IDP: Yêu cầu xác thực
    IDP->>IDP: Kiểm tra yếu tố đầu tiên
    IDP->>P: Đánh giá mức xác thực cần đạt
    P-->>IDP: Yêu cầu MFA / phương thức phù hợp
    IDP-->>C: Bắt đầu MFA challenge có thời hạn
    C->>A: Nhận bằng chứng từ authenticator
    A-->>C: OTP / WebAuthn assertion / approval
    C->>V: Gửi bằng chứng gắn với challenge
    V->>V: Kiểm tra account, challenge, replay, thời hạn
    V-->>IDP: Verification result
    IDP->>IDP: Hoàn tất phiên xác thực theo policy
    IDP-->>C: Assertion / kết quả giao thức hợp lệ
    C->>RP: Hoàn tất callback hợp lệ
    RP->>RP: Xác minh assertion và tạo phiên ứng dụng
    RP-->>C: Tài nguyên được cấp quyền
```

**Không tạo phiên đăng nhập đầy đủ chỉ sau khi mật khẩu đúng nếu chính sách còn yêu cầu MFA.** Nếu hệ thống cần một trạng thái trước MFA để lưu context, trạng thái này phải **giới hạn chặt quyền**, chỉ phục vụ hoàn thành challenge và không được phép truy cập tài nguyên nhạy cảm.

### Trạng thái server-side nên tồn tại trong luồng

| Trạng thái | Ý nghĩa | Quyền được phép |
| --- | --- | --- |
| `UNAUTHENTICATED` | Chưa đủ bằng chứng danh tính. | Chỉ thao tác công khai hoặc bắt đầu đăng nhập. |
| `PRIMARY_VERIFIED` | Yếu tố đầu được xác nhận, MFA còn chờ. | Chỉ tiếp tục/chấm dứt luồng xác thực; không cấp quyền nghiệp vụ. |
| `MFA_CHALLENGE_ISSUED` | Challenge được tạo cho đúng account và giao dịch. | Nộp bằng chứng, hủy hoặc xử lý theo timeout. |
| `MFA_VERIFIED` | Verifier xác nhận bằng chứng đúng và chưa dùng lại. | Cho IdP hoàn tất kết quả, không tự là giấy phép toàn hệ thống. |
| `AUTHENTICATED` | Chính sách xác thực đã đạt, phiên được thiết lập đúng. | Truy cập theo quyền ứng dụng và thời hạn phiên. |
| `EXPIRED / REVOKED / FAILED` | Giao dịch hết hạn, bị thu hồi hoặc không thành công. | Không thể hoàn tất dựa vào challenge cũ. |

Đây là **mô hình trạng thái logic**, không phải các giá trị tên chuẩn bắt buộc của NIST, OIDC hoặc một sản phẩm IdP. Triển khai có thể dùng tên khác nhưng phải giữ các bất biến an toàn.

## 6. Luồng 3 — TOTP: từ mã theo thời gian tới verifier

**Time-Based One-Time Password (TOTP)** được mô tả trong RFC 6238, xây trên cơ chế HOTP (RFC 4226). Authenticator và verifier cùng có một **secret** và tính mã theo bước thời gian; nhiều triển khai dùng bước khoảng **30 giây**, nhưng thuật toán, số chữ số và cửa sổ chấp nhận phải theo cấu hình đã thỏa thuận.

### Những thành phần tham gia

- Authenticator trên thiết bị sở hữu TOTP seed và thời gian tương đối chính xác.
- Client nhập mã người dùng nhìn thấy; mã đi qua TLS tới dịch vụ nhận xác thực.
- Verifier có thông tin seed của credential tương ứng, thuật toán, bước thời gian, cấu hình sai lệch đồng hồ cho phép và dữ liệu chống replay.

### Quy trình xác minh TOTP

1. IdP xác định **đúng tài khoản** đã qua bước trước hoặc xác định đúng authentication transaction.
2. Client gửi mã mà người dùng đã nhập, kèm context challenge/transaction hợp lệ.
3. Verifier lấy seed của credential thuộc tài khoản và sinh mã kỳ vọng trong **cửa sổ thời gian được chấp nhận**.
4. So sánh mã theo cách hạn chế rò rỉ thông tin thời gian, kiểm tra số lần thử và chống brute force.
5. Bảo đảm **một mã đã được chấp nhận không bị dùng lại trong cửa sổ còn hiệu lực**, theo chính sách chống replay.
6. Chỉ trả về **kết quả đã xác minh** gắn với account, transaction và thời điểm; không trả seed hoặc mã kỳ vọng cho client.

**Ví dụ khái niệm:**

```text
Account: account-42 (giá trị minh họa)
Credential: totp-device-1
Server time window: current ± allowed_skew
Submitted code: 6 chữ số từ người dùng
Verifier:
  - kiểm tra session/challenge hợp lệ
  - kiểm tra giới hạn số lần thử
  - so sánh với credential đã đăng ký
  - từ chối mã bị replay hoặc hết hạn
  - đánh dấu thử thách đã hoàn tất nếu đúng
```

Đây **không phải thuật toán đủ để triển khai production**. Khi xây hệ thống thật phải tuân thủ RFC về phép tính HOTP/TOTP, loại hash, đồng hồ, giới hạn thời gian, bảo vệ seed và chính sách phù hợp.

### Rủi ro và giới hạn TOTP

- **Phishing và proxy thời gian thực:** người dùng có thể bị lừa nhập mã vào trang giả, và kẻ tấn công chuyển mã hợp lệ ngay cho trang thật. TOTP **không phải phishing-resistant**.
- **Đánh cắp seed:** ai có seed có thể tạo mã tương lai; phải bảo vệ mã QR lúc enrollment và secret ở verifier.
- **Replay:** một mã hợp lệ trong khoảng thời gian ngắn vẫn có thể bị sử dụng lại nếu verifier không theo dõi.
- **Đồng hồ lệch:** có thể tạo lỗi cho người dùng hợp lệ; chỉ chấp nhận cửa sổ cần thiết, không mở rộng vô hạn để “giảm khiếu nại”.
- **Không độc lập tuyệt đối:** nếu điện thoại hoặc hệ thống quản lý mật khẩu chứa cả mật khẩu và seed bị chiếm, cả hai yếu tố có thể bị mất cùng lúc.

Không nên gửi toàn bộ seed TOTP, mã đang dùng, QR provisioning hoặc secret đã giải mã vào telemetry, log ứng dụng, email hay ticket hỗ trợ.

## 7. Luồng 4 — WebAuthn/FIDO2 và passkey: chứng minh bằng khóa mật mã

Với **WebAuthn**, verifier không cần chia sẻ một seed OTP với thiết bị. Thay vào đó, authenticator giữ **khóa riêng**, còn server lưu **khóa công khai và credential ID** đã liên kết với tài khoản. Khi đăng nhập, server phát challenge ngẫu nhiên và nhận một **assertion có chữ ký**.

```mermaid
sequenceDiagram
    actor U as Người dùng
    participant C as Trình duyệt / Ứng dụng
    participant V as WebAuthn Verifier
    participant A as Authenticator / Passkey
    U->>C: Chọn đăng nhập bằng passkey
    C->>V: Yêu cầu authentication options
    V-->>C: Challenge + RP ID + policy
    C->>A: WebAuthn get() theo origin hiện tại
    A->>A: Kiểm tra user presence / user verification
    A-->>C: Chữ ký và authenticator data
    C->>V: Assertion + credential ID + client data
    V->>V: Kiểm tra challenge, origin, RP ID hash
    V->>V: Kiểm tra chữ ký, flags, policy và replay
    V-->>C: Xác thực thành công hoặc thất bại
```

### Verifier cần kiểm tra những gì?

- **Challenge** thuộc đúng lần đăng nhập, còn thời hạn và chưa bị dùng trước đó.
- **Origin** mà client khai báo phải nằm trong tập origin hợp lệ của RP.
- **RP ID hash** trong authenticator data phải khớp RP ID được mong đợi.
- **Credential ID** phải được nhận diện và liên kết với đúng tài khoản (hoặc được xác định an toàn trong usernameless flow).
- **Chữ ký** phải hợp lệ theo khóa công khai đã lưu.
- **User Presence (UP)** và **User Verification (UV)** flags phải đáp ứng yêu cầu của chính sách; **UV không đồng nghĩa với việc server nhận raw dữ liệu sinh trắc**.
- **Authenticator metadata/counter** được đánh giá theo đặc tính authenticator. Không suy ra một bộ đếm không tăng luôn chứng minh gian lận vì có những loại passkey đồng bộ và authenticators quản lý counter khác nhau.
- Challenge được đóng, session chỉ được nâng mức sau khi kết quả kiểm chứng hợp lệ.

### Vì sao WebAuthn có khả năng chống phishing tốt hơn TOTP?

Chữ ký WebAuthn được ràng buộc với **RP ID và origin** được trình duyệt/authenticator xử lý. Một trang giả ở domain khác không thể đơn giản yêu cầu authenticator tạo assertion hợp lệ cho RP ID của trang thật rồi chuyển nguyên kết quả như một mã TOTP dùng chung. Đây là lý do FIDO2/WebAuthn thường được ưu tiên cho tình huống cần **phishing-resistant authentication**.

Dù vậy, hệ thống vẫn phải kiểm soát **session theft, malware, XSS, social engineering khi reset authenticator và recovery flow**. “Phishing-resistant” không đồng nghĩa “không thể bị tấn công”.

### Passkey có phải MFA không?

Không thể kết luận chỉ dựa trên từ “passkey”. Một passkey có thể là **single-factor cryptographic** hoặc **multi-factor cryptographic** theo loại authenticator, cơ chế bảo vệ khóa và việc **user verification** có được yêu cầu/kiểm tra đúng hay không. Một passkey sử dụng local PIN/biometric để kích hoạt khóa có thể thỏa mãn hai yếu tố trong một tương tác. Với môi trường bảo đảm cao, cần xem thêm ràng buộc thiết bị, khả năng đồng bộ khóa, attestation và chính sách AAL tương ứng.

## 8. Luồng 5 — Push approval và xác minh ngoài băng

Ở phương thức push, IdP/Verifier khởi tạo một yêu cầu đến ứng dụng xác thực trên thiết bị đã đăng ký. Người dùng được hỏi có đồng ý đăng nhập hay không.

Luồng cơ bản:

1. Một transaction đăng nhập hợp lệ được tạo trên server.
2. Verifier tạo **request ID/challenge** có thời hạn, liên kết với tài khoản, phiên và thiết bị đã đăng ký.
3. Dịch vụ push phát thông báo tới thiết bị. **Push delivery không phải bằng chứng xác thực**.
4. Ứng dụng trên thiết bị hiển thị thông tin cần thiết như dịch vụ, thiết bị yêu cầu, thời gian hoặc **number matching/transaction details**.
5. Người dùng xác nhận đúng yêu cầu; thiết bị/app phản hồi qua một kênh đã xác thực và bảo vệ.
6. Verifier kiểm tra chữ ký/credential hoặc bằng chứng được giao thức yêu cầu, tình trạng transaction, thời gian, replay và chính sách.
7. Server hoàn tất **chính request tương ứng**, không phải mọi request còn đang chờ của cùng tài khoản.

### Rủi ro của push fatigue

Nếu kẻ tấn công biết mật khẩu, họ có thể liên tục tạo nhiều yêu cầu push và hy vọng người dùng vô tình nhấn “Approve”. **Number matching**, hiển thị chi tiết thiết bị/dịch vụ, giới hạn số request và cảnh báo bất thường giúp giảm rủi ro. Tuy nhiên, **chúng không tự biến một luồng push thông thường thành phương thức chống phishing theo chuẩn mật mã**.

Nên có nút từ chối rõ ràng, giới hạn tần suất yêu cầu và kênh báo cáo “Tôi không đăng nhập”. Khi người dùng từ chối một yêu cầu đáng ngờ, hệ thống có thể tăng điểm rủi ro, dừng challenge liên quan, cảnh báo bảo mật và yêu cầu kiểm tra tài khoản.

### SMS/voice OTP có vị trí nào?

Mã qua SMS hoặc thoại vẫn được dùng trong một số dịch vụ vì phổ biến, nhưng có nguy cơ **SIM swap, chiếm số điện thoại, chuyển tiếp cuộc gọi, phishing và rủi ro mạng viễn thông**. Theo các hướng dẫn hiện đại, phương thức này có giới hạn và không nên là lựa chọn ưu tiên cho hệ thống rủi ro cao nếu có phương thức mạnh hơn như FIDO2/WebAuthn. Không coi việc sở hữu số điện thoại là bằng chứng vĩnh viễn sở hữu thiết bị.

## 9. Khi ứng dụng dùng IdP: kết quả MFA được truyền như thế nào?

Trong nhiều hệ thống, ứng dụng không tự xác minh OTP hoặc WebAuthn. **IdP thực hiện xác thực**, rồi ứng dụng nhận một kết quả theo giao thức liên kết định danh, chẳng hạn **OpenID Connect (OIDC)** hoặc SAML. Chọn giao thức đúng không biến ứng dụng thành IdP; nó chỉ quy định cách RP tin cậy kết quả.

### Ví dụ OIDC Authorization Code Flow

```mermaid
sequenceDiagram
    actor U as Người dùng
    participant B as Browser / Client
    participant RP as Relying Party
    participant IDP as OpenID Provider
    participant V as MFA Verifier
    U->>B: Mở ứng dụng
    B->>RP: Yêu cầu đăng nhập
    RP->>RP: Tạo state, nonce, PKCE tùy luồng
    RP-->>B: Redirect tới IdP
    B->>IDP: Authorization request qua TLS
    IDP->>V: Thực hiện MFA theo policy
    V-->>IDP: Kết quả đã xác minh
    IDP-->>B: Redirect về callback kèm authorization code
    B->>RP: Callback với code và state
    RP->>RP: Xác minh state / redirect binding
    RP->>IDP: Đổi code ở token endpoint theo giao thức
    IDP-->>RP: Tokens / ID token
    RP->>RP: Xác minh chữ ký, issuer, audience, time, nonce
    RP->>RP: Kiểm tra auth context / mức bảo đảm
    RP-->>B: Tạo session cookie an toàn
```

Đây là sơ đồ khái niệm của **một client phía server**. Với public clients/native apps, cách sử dụng PKCE và token storage có chi tiết khác; phải tuân thủ chuẩn giao thức và thư viện được bảo trì.

### RP cần tự kiểm tra gì?

- Xác minh **chữ ký ID token** theo khóa đáng tin cậy của IdP và thuật toán được phép.
- Kiểm tra **issuer (`iss`)**, **audience (`aud`)** và các mốc thời gian như `exp`; kiểm tra `nonce` khi được gửi và các điều kiện bắt buộc khác theo cấu hình OIDC.
- Kiểm tra `state` trong callback để bảo vệ luồng phản hồi, dùng PKCE theo yêu cầu hiện hành và bảo vệ authorization code khỏi bị đánh cắp hoặc thay thế.
- Ràng buộc callback/redirect URI với cấu hình đã đăng ký, dùng TLS và cơ chế bảo vệ session.
- Xem xét `acr`, `amr` và `auth_time` **nếu IdP có phát hành và RP được cấu hình tin cậy các claim này**. Không phải IdP nào cũng có cùng cách ánh xạ “MFA đã đạt”.
- Áp dụng **authorization** của ứng dụng sau khi đã xác thực: việc có MFA không tự cấp vai trò quản trị hoặc quyền truy cập một tài nguyên.

**Điểm cực kỳ quan trọng:** RP **không được tin** query parameter, header hoặc JSON do client tự gửi với nội dung `mfa_verified=true`. Trạng thái MFA phải đến từ **kết quả có thể xác minh ở phía server** và gắn với đúng người dùng, giao dịch, thời điểm, mức bảo đảm và mục đích yêu cầu.

## 10. Luồng 6 — Xác thực bổ sung cho hành động nhạy cảm (*step-up authentication*)

Một người dùng có thể đăng nhập hợp lệ từ trước nhưng cần xác thực lại khi thực hiện hành động rủi ro cao: đổi mật khẩu, thêm authenticator, chuyển tiền, xuất dữ liệu nhạy cảm hoặc thay đổi quyền truy cập.

### Ví dụ

Người dùng đã đăng nhập bằng mật khẩu trước đó hai giờ và muốn thay đổi phương thức phục hồi:

1. RP xác định hành động có **yêu cầu xác thực mới hơn hoặc mức bảo đảm cao hơn**.
2. RP bắt đầu một challenge hoặc yêu cầu IdP thực hiện step-up, đồng thời **giữ lại context giao dịch**.
3. IdP/Verifier kiểm tra bằng chứng MFA hợp lệ, đúng session và thời hạn.
4. RP xác minh kết quả step-up, kể cả `auth_time`/`acr` hoặc assertion tương đương khi phù hợp, trước khi thực hiện thao tác.
5. Kết quả step-up được **giới hạn phạm vi và thời gian** theo yêu cầu chính sách; không được tái sử dụng mãi cho các thao tác khác.

Một phương thức MFA được thực hiện ở lần đăng nhập đầu có thể đã đủ cho một số thao tác; nhưng với hành động rủi ro cao, chính sách có thể yêu cầu **fresh authentication** hoặc **transaction-specific approval**.

### Transaction binding là gì?

Nếu yêu cầu xác thực bổ sung cho một hành động có giá trị cụ thể, ví dụ thay đổi số tài khoản nhận tiền, challenge nên ràng buộc với **thông tin giao dịch đã được chuẩn hóa ở phía server**, không chỉ tài khoản người dùng.

Nếu người dùng xác nhận “đăng nhập vào ứng dụng” nhưng kẻ tấn công có thể đổi dữ liệu giao dịch sau xác nhận, đó là khoảng trống của **transaction binding**. Với hành động nhạy cảm, hiển thị chi tiết cần xác nhận và dùng cơ chế ký/xác thực đúng giao thức để chứng minh **người dùng đồng ý đúng thao tác**.

## 11. Thiết kế verifier: điều kiện bắt buộc để trả kết quả thành công

Một verifier an toàn không chỉ trả lời câu hỏi “mã có đúng không?”. Nó phải kiểm tra **đúng credential, đúng account, đúng giao dịch, đúng thời hạn và đúng chính sách**.

### Các kiểm tra tối thiểu

| Nhóm kiểm tra | Ví dụ |
| --- | --- |
| **Identity binding** | Credential/TOTP seed/khóa công khai thuộc đúng tài khoản được yêu cầu. |
| **Challenge binding** | Bằng chứng trả về thuộc đúng challenge/session/transaction còn hiệu lực. |
| **Freshness** | Challenge và kết quả không quá hạn; `auth_time` phù hợp yêu cầu step-up. |
| **Replay protection** | Challenge chỉ được hoàn thành một lần; TOTP được chống dùng lại trong cửa sổ được chấp nhận. |
| **Credential status** | Phương thức chưa bị revoke, chưa bị khóa và đạt chính sách của tổ chức. |
| **Rate limiting** | Giới hạn đoán mã, thử thất bại, gửi lại push, enumeration và abuse. |
| **Origin/RP binding** | Với WebAuthn kiểm tra origin, RP ID hash, chữ ký và flags. |
| **User verification policy** | Kiểm tra UP/UV hoặc cơ chế tương đương khi yêu cầu. |
| **Concurrency control** | Hai request đồng thời không được cùng “tiêu thụ” một challenge vốn chỉ dùng một lần. |
| **Audit** | Ghi success/failure, phương thức, thời điểm và account/transaction ID ở mức tối thiểu, không ghi secret. |

### Mô hình trạng thái của challenge

```mermaid
stateDiagram-v2
    [*] --> ISSUED
    ISSUED --> VERIFIED: Bằng chứng đúng, policy đạt
    ISSUED --> FAILED: Số lần thử vượt giới hạn
    ISSUED --> EXPIRED: Quá thời hạn
    ISSUED --> CANCELLED: Người dùng/IdP hủy
    VERIFIED --> CONSUMED: Hoàn tất đúng transaction
    FAILED --> [*]
    EXPIRED --> [*]
    CANCELLED --> [*]
    CONSUMED --> [*]
```

Đây là state machine **minh họa**, không phải giao thức chuẩn có các giá trị enum cố định. Khi triển khai thật, việc chuyển trạng thái phải có **tính nguyên tử** trên server để ngăn hai yêu cầu song song tái sử dụng cùng một bằng chứng.

### Pseudocode độc lập ngôn ngữ

```text
function verify_mfa(transaction_id, submitted_proof):
    txn = get_transaction(transaction_id)

    if txn is missing or txn.expired or txn.consumed:
        return DENIED

    if rate_limit_exceeded(txn.account, txn.source, txn.method):
        return DENIED

    credential = load_active_credential(txn.account, txn.credential_id)
    if credential is missing or method_not_allowed(txn.policy, credential):
        return DENIED

    result = method_specific_verify(
        credential,
        txn.challenge,
        txn.expected_origin_or_context,
        submitted_proof
    )

    if not result.valid:
        record_failure_without_sensitive_proof()
        return DENIED

    if not atomically_consume_transaction_and_proof(txn, result):
        return DENIED

    record_success_without_sensitive_proof()
    return VERIFIED_FOR_THIS_ACCOUNT_TRANSACTION_AND_POLICY
```

Mã trên chỉ minh họa **các lớp kiểm tra trách nhiệm**, không phải code sản phẩm có thể sao chép. Từng phương thức có chuẩn và cơ chế bảo vệ riêng; không viết bộ tạo/kiểm tra OTP hoặc parser WebAuthn tự chế khi đã có thư viện chuẩn được kiểm toán và bảo trì.

## 12. Phiên đăng nhập sau MFA: đừng nhầm xác thực và ủy quyền

Sau khi IdP hoặc verifier xác nhận MFA, ứng dụng vẫn cần xử lý **session management**:

- Tạo hoặc nâng cấp phiên ở phía server/qua token đã được xác minh; chống **session fixation** bằng cách luân chuyển định danh phiên theo thiết kế.
- Cookie cần chính sách **Secure**, **HttpOnly**, **SameSite** và phạm vi domain/path phù hợp; mọi kênh trao đổi dùng TLS.
- Đặt thời gian hết hạn và idle timeout phù hợp mức rủi ro; thực hiện reauthentication cho hành động cần mức mới.
- Khi người dùng logout, credential bị thu hồi hoặc phát hiện rủi ro, có quy trình **thu hồi hoặc hết hiệu lực phiên** và token theo khả năng giao thức.
- Không đưa access token, refresh token, seed OTP hoặc assertion nhạy cảm vào URL, analytics hoặc log.
- Kiểm tra phân quyền tài nguyên **sau** xác thực: MFA trả lời “người này được xác thực đến mức nào”, không trả lời “người này được làm mọi thứ”.

### Ví dụ phân biệt

| Tình huống | Kết luận đúng |
| --- | --- |
| Verifier trả kết quả MFA thành công | Chỉ có bằng chứng cho một account/transaction theo policy; RP vẫn cần nhận kết quả đáng tin cậy. |
| OIDC ID token có chữ ký hợp lệ | RP còn cần kiểm tra issuer, audience, time, nonce và mức xác thực nếu yêu cầu. |
| Người dùng đã xác thực MFA nhưng không có quyền quản trị | Phải từ chối tác vụ quản trị theo **authorization**. |
| Session token bị đánh cắp sau MFA | MFA không tự ngăn kẻ tấn công dùng session đã bị chiếm; cần bảo vệ và giám sát session. |
| “Remember this device” được bật | Có thể là chính sách giảm lần yêu cầu xác thực; không phải bằng chứng yếu tố mới cho mọi phiên. |

## 13. Thất bại, timeout và khôi phục tài khoản

### Những trường hợp lỗi phổ biến

| Sự cố | Phân loại | Hành vi an toàn |
| --- | --- | --- |
| Người dùng nhập TOTP sai | Verification failure | Trả thông báo tổng quát, rate limit, cho thử lại trong giới hạn. |
| Đồng hồ TOTP lệch | Time synchronization | Hướng dẫn đồng bộ thời gian; không mở rộng thời hạn vô hạn. |
| Challenge WebAuthn quá hạn | Freshness failure | Phát challenge mới, không tái sử dụng challenge cũ. |
| Người dùng bấm từ chối push | Explicit denial | Kết thúc request liên quan, có thể nâng cảnh báo rủi ro. |
| Thiết bị offline | Availability failure | Không mặc định chuyển sang phương thức yếu hơn; dùng recovery theo policy. |
| Mất điện thoại/authenticator | Recovery required | Xác minh lại danh tính, dùng yếu tố dự phòng/mã khôi phục theo quy trình an toàn. |
| Tài khoản không có thiết bị đã đăng ký | Enrollment/recovery state | Không tự bỏ MFA; dùng quy trình bootstrapping hoặc recovery được phê duyệt. |
| Nhiều MFA request đồng thời | Concurrency/race | Gắn kết từng request với challenge riêng và tiêu thụ nguyên tử. |
| Quá nhiều thử thất bại | Abuse/rate limit | Giới hạn, cảnh báo; thiết kế tránh việc khóa tài khoản dễ bị lạm dụng để gây DoS. |
| Đổi phương thức khi phiên bị chiếm | Account takeover risk | Yêu cầu reauthentication/step-up và gửi thông báo qua kênh tin cậy. |

### Recovery là một phần của kiến trúc xác thực

Người dùng có thể mất thiết bị, thay điện thoại hoặc mất quyền truy cập passkey. Nếu quy trình “Quên MFA” chỉ yêu cầu mật khẩu rồi cho đăng ký authenticator mới, kẻ tấn công biết mật khẩu có thể **vượt qua toàn bộ MFA** qua đường phục hồi.

Cần chuẩn bị:

1. **Yếu tố dự phòng** được đăng ký từ trước, ưu tiên phương thức đủ mạnh.
2. **Recovery codes** một lần dùng, được cấp và lưu an toàn; phía server nên bảo vệ chúng như secret và chống replay.
3. **Quy trình xác minh danh tính** phù hợp rủi ro khi người dùng không còn bất kỳ yếu tố nào.
4. **Thông báo khi thêm/xóa/reset authenticator** đến các kênh đã đăng ký mà người dùng còn kiểm soát.
5. **Giới hạn quyền thao tác hỗ trợ**, audit thao tác của helpdesk và cơ chế phê duyệt đối với tài khoản nhạy cảm.
6. **Thu hồi authenticator cũ và các phiên liên quan** theo chính sách sau khi xảy ra sự cố.

Không coi việc sở hữu email hoặc số điện thoại là xác minh danh tính đủ mạnh cho mọi tài khoản. Recovery có thể trở thành **đường tấn công yếu nhất** của cả hệ thống.

## 14. Chọn phương thức theo rủi ro và trải nghiệm

| Phương thức | Điểm mạnh | Rủi ro/hạn chế | Phù hợp để cân nhắc |
| --- | --- | --- | --- |
| **WebAuthn / security key / passkey** | Dựa trên mật mã khóa công khai, ràng buộc origin/RP ID, thuận tiện, có khả năng chống phishing. | Phải quản lý enrollment/recovery, loại authenticator, UV và thiết bị/sync policy. | Ưu tiên khi cần phishing resistance và trải nghiệm tốt. |
| **TOTP trong authenticator app** | Không lệ thuộc SMS, dùng offline trên thiết bị, triển khai rộng. | Có thể bị phishing thời gian thực; bảo vệ seed và chống replay rất quan trọng. | Phương án tăng bảo mật so với mật khẩu đơn lẻ khi chưa thể dùng WebAuthn. |
| **Push approval** | Trải nghiệm nhanh, có thể hiển thị context giao dịch. | Push fatigue, nhấn nhầm, phụ thuộc dịch vụ/thiết bị và cơ chế binding. | Môi trường có app đã đăng ký, có number matching và kiểm soát abuse. |
| **SMS/voice OTP** | Độ phủ người dùng cao. | SIM swap, chuyển số, phishing, rủi ro hạ tầng viễn thông. | Lựa chọn hạn chế/phương án dự phòng theo risk policy, không ưu tiên cho bảo đảm cao. |
| **Hardware OTP token** | Có thiết bị riêng, không cần smartphone. | Quản lý vòng đời, mất thiết bị và chống phishing/replay. | Môi trường cần thiết bị chuyên dụng hoặc chưa hỗ trợ passkey. |
| **Recovery code** | Khôi phục khi mất authenticator. | Có thể bị sao chép/đánh cắp; không phải yếu tố đăng nhập thường xuyên. | Dùng một lần, theo quy trình phục hồi chặt chẽ. |

**Độ mạnh không chỉ do tên công nghệ.** Một phương thức mạnh nhưng có enrollment/recovery quá dễ bị chiếm vẫn có thể dẫn đến bảo mật kém. Chọn phương thức phải tính đến **khả năng tiếp cận**, khả năng sử dụng cho người khuyết tật, người không có smartphone, người ở khu vực mạng yếu và chi phí vận hành.

## 15. Bảng kiểm thiết kế ranh giới và đường dữ liệu

Với một hệ thống MFA mới hoặc khi đánh giá hệ thống hiện có, hãy xác định:

| Câu hỏi | Lý do |
| --- | --- |
| RP có tự xác minh yếu tố hay ủy thác cho IdP? | Xác định nơi đặt verifier, khóa và trách nhiệm audit. |
| Client có gửi trạng thái `mfa_passed` do tự tạo không? | Tránh tin bằng chứng do client không đáng tin cậy cung cấp. |
| Challenge có account binding, transaction ID, expiry và one-time use không? | Chống cross-account, replay và race condition. |
| MFA result được truyền từ IdP tới RP bằng giao thức gì? | Bảo đảm issuer/audience/chữ ký/callback được kiểm chứng. |
| Credential/seed được lưu và phân quyền ở đâu? | Hạn chế ảnh hưởng khi hệ thống verifier bị xâm nhập. |
| Mã OTP hoặc push request có rate limit không? | Hạn chế brute force và push fatigue. |
| WebAuthn có kiểm origin, RP ID, UV và chữ ký không? | Không nhầm việc nhận assertion với việc đã xác minh hợp lệ. |
| Session chỉ được nâng mức sau MFA và đúng policy không? | Tránh bỏ qua bước MFA hoặc cấp quyền quá sớm. |
| Thao tác nhạy cảm có step-up/freshness/transaction binding không? | Ngăn sử dụng phiên cũ để thực hiện hành động có rủi ro cao. |
| Recovery có đủ mạnh như yêu cầu nghiệp vụ không? | Tránh kẻ tấn công đi vòng qua MFA. |
| Logs có chứa OTP, seed, mã recovery hoặc assertion nhạy cảm không? | Giảm rò rỉ trong hệ thống quan sát. |
| Có đường thu hồi thiết bị, credentials, phiên và cảnh báo không? | Giảm thiệt hại khi bị mất thiết bị hoặc phát hiện đăng nhập đáng ngờ. |

## 16. Bài tập tình huống: khoanh vùng lỗi trong luồng MFA

### Tình huống A — Password đúng, TOTP đúng nhưng phiên vẫn không được tạo

**Quan sát:** người dùng nhập đủ thông tin, verifier trả success, nhưng RP vẫn ở trang login.

**Phân tích theo ranh giới:**

- MFA verifier có xác nhận **đúng account và transaction** không?
- IdP có đánh dấu kết quả xác thực hoàn tất cho **cùng session** không?
- Nếu dùng OIDC, callback có `state` hợp lệ, authorization code đã đổi thành token đúng client chưa?
- RP có kiểm ID token, nonce và auth context thành công không?
- Session cookie có được tạo và gửi với domain/path/SameSite phù hợp không?

**Kết luận:** verifier success là điều kiện cần, **không đủ** để bảo đảm RP có phiên. Không giải quyết bằng cách bỏ qua kiểm tra token hoặc nới lỏng callback validation.

### Tình huống B — Người dùng không đăng nhập nhưng liên tục nhận push

**Quan sát:** nhiều thông báo Approve xuất hiện dù không có hành động đăng nhập.

**Phân tích:** có thể là kẻ tấn công đã biết bước xác thực đầu tiên và đang thử push fatigue, hoặc lỗi phiên/thiết bị khác. Người dùng nên **từ chối**, báo qua kênh chính thức; hệ thống giới hạn request, ghi nhận security event và có thể yêu cầu thay đổi credential bị lộ theo quy trình.

**Bài học:** push notification **không phải bằng chứng người dùng đã tạo request**; verifier chỉ nên tin bằng chứng được ràng buộc với giao dịch hợp lệ và hành động xác nhận có chủ đích.

### Tình huống C — Trang giả lấy mã TOTP và đăng nhập được

**Quan sát:** người dùng nhập TOTP trên domain giả, sau đó kẻ tấn công dùng mã ngay trên site thật.

**Phân tích:** TOTP kiểm tra possession của shared secret nhưng **không ràng buộc mã với origin của website**. TLS của site thật không bảo vệ người dùng nếu họ chủ động nhập mã vào site giả.

**Bài học:** cần giải pháp phishing-resistant như WebAuthn/FIDO2 và đào tạo người dùng, không kết luận “đã có MFA nên không thể bị phishing”.

### Tình huống D — Đăng nhập MFA thành công nhưng yêu cầu đổi authenticator bị từ chối

**Quan sát:** người dùng đăng nhập hợp lệ nhưng không thể thêm khóa mới.

**Phân tích:** policy có thể yêu cầu **fresh authentication** hoặc step-up cho thao tác thay đổi yếu tố. Đây là hành vi bảo vệ đúng, không nhất thiết là lỗi.

**Bài học:** xác thực thành công ở thời điểm trước không tự cấp mọi quyền thay đổi cơ chế bảo mật tài khoản.

### Tình huống E — Dùng đúng passkey nhưng WebAuthn báo lỗi origin

**Quan sát:** browser tạo assertion nhưng verifier từ chối.

**Phân tích:** kiểm tra chính xác RP ID, origin cho môi trường được đăng ký, reverse proxy, domain alias, TLS và dữ liệu challenge. **Không bỏ xác minh origin hoặc RP ID** để cho assertion “được chấp nhận”; đó là lớp chống phishing cốt lõi.

## 17. Kiểm thử chức năng và an toàn cho toàn luồng

Một bài kiểm thử MFA cần quan sát ít nhất bốn giai đoạn: **enrollment → authentication → step-up → recovery**. Mỗi giai đoạn phải được kiểm tra cả trường hợp thành công và thất bại.

| Kịch bản | Kỳ vọng an toàn |
| --- | --- |
| Đăng ký authenticator thành công | Phương thức được gắn với đúng tài khoản sau khi chứng minh sở hữu và đủ quyền thêm. |
| Enrollment hết hạn | QR/challenge cũ không thể dùng để đăng ký. |
| Đăng nhập chưa hoàn tất MFA | Không thể truy cập tài nguyên yêu cầu MFA. |
| TOTP đúng trong thời hạn | Được chấp nhận một lần cho đúng account/transaction nếu policy cho phép. |
| TOTP sai hoặc quá nhiều lần | Bị từ chối/rate-limit; không lộ seed hoặc thông tin tài khoản. |
| Gửi lại cùng một TOTP đã được chấp nhận | Bị từ chối theo replay policy trong cửa sổ còn hiệu lực. |
| WebAuthn assertion có chữ ký sai | Bị từ chối, không tạo session. |
| WebAuthn assertion có origin/RP ID sai | Bị từ chối, không bỏ qua ràng buộc. |
| Challenge đã hoàn tất bị gửi lại | Không thể hoàn tất lần hai. |
| Push bị từ chối | Không cho đăng nhập; ghi sự kiện an toàn phù hợp. |
| Callback OIDC bị đổi `state`/`nonce`/audience | RP từ chối callback/token không hợp lệ. |
| Session bị nâng quyền trước khi MFA | Test phải phát hiện và đánh fail. |
| Step-up hết thời gian chấp nhận | Yêu cầu xác thực mới cho hành động nhạy cảm. |
| Reset MFA bằng một yêu cầu không đủ xác minh | Bị chặn và ghi audit. |
| Thiết bị bị thu hồi | Không thể dùng credential cũ; session/token liên quan xử lý theo chính sách. |
| Người dùng có nhu cầu truy cập hỗ trợ | Có lựa chọn thay thế hợp lý mà không tự loại bỏ mức bảo vệ đã cam kết. |

**Không kiểm thử an toàn bằng cách dùng tài khoản hoặc hệ thống người khác khi chưa được cấp quyền.** Dùng tài khoản lab, verifier staging và các credential thử nghiệm không có quyền tới dữ liệu thật.

### Chỉ số vận hành nên theo dõi

- Tỷ lệ enrollment thành công/thất bại theo phương thức.
- Tỷ lệ MFA success/failure và lỗi do thiết bị hoặc đồng bộ thời gian.
- Tần suất push bị từ chối, số request/đơn vị thời gian và dấu hiệu fatigue.
- Số yêu cầu recovery/reset, thời gian xử lý và bất thường của helpdesk.
- Phần trăm người dùng có phương thức phishing-resistant hoặc yếu tố dự phòng.
- Độ trễ verifier/IdP và tỷ lệ timeout, nhưng không hy sinh replay/rate limiting để giảm latency.
- Số lượng phiên bị thu hồi và cảnh báo đăng nhập đáng ngờ.

Các log nên tránh lưu OTP, TOTP seed, private key, recovery code hoặc thông tin sinh trắc thô. Chỉ ghi metadata tối thiểu phục vụ an toàn, có quyền truy cập và thời hạn lưu rõ ràng.

## 18. Các ngộ nhận phổ biến

**“MFA chính là gửi OTP bằng SMS.”** Sai. SMS OTP chỉ là một phương thức, với các hạn chế riêng. MFA là yêu cầu về **nhóm yếu tố và bằng chứng được kiểm tra**.

**“Ứng dụng RP phải lưu seed TOTP của mọi người dùng.”** Không nhất thiết. Trong mô hình IdP tập trung, verifier ở IdP có thể quản lý dữ liệu credential và RP chỉ nhận kết quả đã xác minh.

**“Authenticator và verifier là một thứ.”** Sai. Authenticator tạo bằng chứng, verifier kiểm chứng bằng chứng theo context và policy. Chúng có thể thuộc cùng sản phẩm nhưng vai trò khác nhau.

**“Nhập đúng OTP thì có quyền truy cập bất kỳ API nào.”** Sai. Cần có phiên xác thực hợp lệ, kiểm tra transaction và **phân quyền tài nguyên** riêng.

**“Có WebAuthn thì không cần kiểm tra origin hay challenge.”** Sai. Đó là các kiểm tra cốt lõi bảo vệ khỏi replay, phishing và assertion không thuộc yêu cầu đang xử lý.

**“Sinh trắc trong passkey được gửi về server để so khớp.”** Thường sai. Với FIDO/WebAuthn, xác minh sinh trắc/PIN thường diễn ra trên thiết bị để mở sử dụng khóa; server kiểm chứng assertion mật mã.

**“Push number matching chắc chắn chống phishing.”** Sai. Nó giảm một số rủi ro của push fatigue/chấp nhận nhầm nhưng không tự có ràng buộc mật mã theo origin giống WebAuthn.

**“Mã khôi phục là lối tắt không cần bảo vệ.”** Sai. Recovery là đường nhạy cảm nhất; cần dùng một lần, bảo vệ, audit và xác minh danh tính tương ứng.

**“MFA chống được mọi việc đánh cắp session.”** Sai. Kẻ tấn công có thể chiếm session đã xác thực; cần session security, reauthentication và giám sát.

## 19. Checklist nghiệm thu kiến thức

- [ ] Giải thích được ba nhóm yếu tố knowledge, possession và inherence, đồng thời phân biệt hai bước với đa yếu tố.
- [ ] Xác định được người dùng, client, RP, IdP, policy engine, MFA verifier và authenticator trong một sơ đồ hệ thống.
- [ ] Nêu được **nơi bằng chứng được tạo** và **nơi bằng chứng được xác minh** cho TOTP, push và WebAuthn.
- [ ] Phân biệt enrollment/authenticator binding, đăng nhập thông thường, step-up và recovery.
- [ ] Hiểu challenge có thời hạn, ràng buộc account/session/transaction và chống replay.
- [ ] Hiểu sổ đăng ký credential ghi nhận liên kết tài khoản với authenticator; với WebAuthn, server lưu khóa công khai chứ không giữ khóa riêng.
- [ ] Phân biệt OTP có thể bị phishing với WebAuthn có origin/RP binding.
- [ ] Biết rằng push delivery hoặc SMS delivery không tự chứng minh người dùng đã chấp thuận.
- [ ] Hiểu RP phải xác minh assertion/token từ IdP; không tin cờ `mfa_verified` do client gửi.
- [ ] Phân biệt authentication và authorization; MFA đạt không tự trao vai trò quản trị.
- [ ] Biết kiểm tra `state`, `nonce`, issuer, audience và thời hạn trong luồng OIDC phù hợp.
- [ ] Có thể mô tả chính sách freshness và transaction binding cho thao tác rủi ro cao.
- [ ] Biết các nguy cơ replay, brute force, credential theft, session theft, push fatigue và recovery bypass.
- [ ] Đề xuất được rate limiting, audit, thu hồi credential/phiên và phương án khôi phục phù hợp.
- [ ] Không lưu OTP, seed, private key, recovery code hoặc dữ liệu sinh trắc thô vào log thông thường.
- [ ] Có thể mô tả luồng MFA bằng thuật ngữ bảo mật **không phụ thuộc một ngôn ngữ lập trình**.

**Kết luận:** Luồng MFA an toàn bắt đầu từ **ứng dụng yêu cầu một mức xác thực**, đi qua **IdP/chính sách**, được **verifier kiểm tra bằng chứng của authenticator** và kết thúc bằng **kết quả đáng tin cậy gắn với đúng người dùng, phiên, thời điểm và mục đích**. Bảo mật không nằm ở việc có thêm một ô nhập mã, mà ở ranh giới tin cậy, cách liên kết credential, chống replay, quyền phiên và quy trình recovery. Hiểu rõ các thành phần này giúp thiết kế và đánh giá MFA cho website, ứng dụng di động, tài khoản nội bộ và hệ thống truy cập nói chung.

### Tài liệu tham khảo tiêu chuẩn và hướng dẫn

- [NIST SP 800-63B – Digital Identity Guidelines: Authentication and Authenticator Management](https://pages.nist.gov/800-63-4/sp800-63b.html)
- [W3C – Web Authentication (WebAuthn)](https://www.w3.org/TR/webauthn-3/)
- [FIDO Alliance – Passkeys](https://fidoalliance.org/passkeys/)
- [RFC 6238 – TOTP: Time-Based One-Time Password Algorithm](https://www.rfc-editor.org/rfc/rfc6238)
- [RFC 4226 – HOTP: HMAC-Based One-Time Password Algorithm](https://www.rfc-editor.org/rfc/rfc4226)
- [OpenID Connect Core 1.0 – Authentication and ID Tokens](https://openid.net/specs/openid-connect-core-1_0.html)
- [RFC 9700 – Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700)
- [OWASP – Multifactor Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html)
