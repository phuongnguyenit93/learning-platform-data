# Phân biệt chống phát lại, chống lừa đảo và bảo vệ thiết bị bị đánh cắp

## 1. Ba mối đe dọa, ba lớp phòng vệ khác nhau

Một hệ thống cho phép đăng nhập bằng **FIDO2/WebAuthn hoặc passkey** thường được mô tả là “an toàn hơn mật khẩu và OTP”. Nhưng phải hỏi: an toàn **trước kiểu tấn công nào**, nhờ cơ chế nào, và **còn thiếu điều gì**?

Hãy xét ba tình huống độc lập:

1. Một người thu được **phản hồi đăng nhập hợp lệ của hôm qua** và gửi lại nguyên văn hôm nay. Đây là **tấn công phát lại** (*replay*).
2. Một người dựng trang `https://login-example.com` để giả mạo `https://login.example.com`, dụ nạn nhân xác thực. Đây là **lừa đảo giả mạo dịch vụ** (*phishing/verifier impersonation*).
3. Một người nhặt được điện thoại hoặc khóa bảo mật của chủ tài khoản. Đây là **mất quyền kiểm soát thiết bị xác thực**, có thể dẫn tới **sử dụng trái phép authenticator**.

Ba tình huống có thể xảy ra riêng lẻ hoặc kết hợp; biện pháp ngăn tình huống này **không tự động** ngăn tình huống kia.

| Mối đe dọa | Câu hỏi cốt lõi | Cơ chế bảo vệ chính | Điều cơ chế đó **không** tự bảo đảm |
|---|---|---|---|
| **Replay** | Phản hồi xác thực cũ có dùng lại được? | Thử thách ngẫu nhiên mới (*challenge/nonce*), chữ ký mật mã, trạng thái thử thách chỉ dùng một lần | Không xác minh người đang cầm thiết bị là ai |
| **Phishing** | Trang giả có lấy được bằng chứng hợp lệ cho trang thật? | Khóa gắn với **RP ID**, kiểm tra **origin** và chữ ký phía máy chủ (*verifier-name binding*) | Không chặn mọi lừa đảo nghiệp vụ hoặc đánh cắp phiên sau đăng nhập |
| **Trộm thiết bị** | Người nhặt được điện thoại/khóa có dùng được passkey? | **User verification (UV)** bằng PIN/sinh trắc và bảo vệ khóa trên thiết bị; thu hồi credential khi mất | Không an toàn nếu PIN lộ, thiết bị đang bị chiếm hoặc khôi phục tài khoản quá yếu |

Bài thuộc chương **FIDO2, passkey và sinh trắc học** trong module `SECURITY_AUTHENTICATION_MULTI_FACTOR_AUTHENTICATION`, nhằm **hiểu bản chất xác thực đa yếu tố và các yếu tố liên quan**. Nội dung là **bảo mật chung**, không yêu cầu biết ngôn ngữ lập trình hoặc lựa chọn một sản phẩm cụ thể.

> **Ghi nhớ:** **Replay resistance** xác minh tính *mới* của lần đăng nhập; **phishing resistance** xác minh bằng chứng chỉ có hiệu lực với *đúng dịch vụ*; **bảo vệ thiết bị bị đánh cắp** xác minh người sử dụng authenticator *có được phép kích hoạt nó không*. Cả ba đều cần đi cùng quản lý phiên, quyền và khôi phục tài khoản.

## 2. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt replay, phishing giả mạo verifier, trộm authenticator và chiếm phiên.
2. Giải thích sơ đồ đăng ký và đăng nhập bằng khóa công khai trong FIDO2/WebAuthn.
3. Chỉ rõ vai trò của **challenge**, **chữ ký**, **credential ID**, **RP ID** và **origin**.
4. Hiểu vì sao một chữ ký đúng nhưng thuộc yêu cầu **đã kết thúc** vẫn phải bị từ chối.
5. Phân biệt **User Presence (UP)** với **User Verification (UV)**; biết khi nào chỉ “chạm khóa” chưa đủ.
6. Giải thích sinh trắc học nằm ở đâu trong passkey và vì sao máy chủ thường **không nhận dữ liệu vân tay/khuôn mặt**.
7. Đánh giá rủi ro của **passkey đồng bộ** và **passkey gắn thiết bị** khi mất máy hoặc tài khoản đồng bộ bị chiếm.
8. Xử lý các giới hạn về đánh cắp cookie, phần mềm độc hại, account recovery và SMS fallback.
9. Đề xuất chính sách cho tài khoản thông thường và tài khoản đặc quyền.
10. Thiết kế checklist kiểm thử ba nhóm phòng vệ mà không đánh đồng chúng.

## 3. Thuật ngữ nền tảng: FIDO2, WebAuthn, CTAP, passkey

| Thuật ngữ | Ý nghĩa thực tế |
|---|---|
| **FIDO2** | Hệ sinh thái xác thực khóa công khai, thường dựa trên **WebAuthn** và **CTAP** |
| **WebAuthn** | Chuẩn giao tiếp để website/ứng dụng (*Relying Party – RP*) đăng ký và xác thực credential khóa công khai |
| **CTAP** | Giao thức giao tiếp giữa máy khách và authenticator bên ngoài, chẳng hạn khóa bảo mật qua USB/NFC/Bluetooth |
| **Passkey** | Credential FIDO dựa trên khóa mật mã, dùng để đăng nhập không cần gõ mật khẩu theo trải nghiệm phù hợp |
| **Authenticator** | Thành phần lưu hoặc sử dụng khóa riêng và thực hiện yêu cầu xác thực; có thể nằm trong thiết bị hoặc là khóa rời |
| **Platform authenticator** | Authenticator gắn với nền tảng như điện thoại, laptop hoặc hệ thống bảo mật của thiết bị |
| **Roaming/cross-platform authenticator** | Authenticator dùng với nhiều thiết bị khách, ví dụ khóa bảo mật rời |
| **Relying Party (RP)** | Dịch vụ dựa vào kết quả WebAuthn để xác thực người dùng |
| **RP ID** | Định danh phạm vi của RP, thường là tên miền DNS được phép sử dụng credential |
| **Origin** | Nguồn gốc web gồm giao thức, host và cổng, chẳng hạn `https://login.example.com` |
| **User Presence (UP)** | Có tương tác hiện diện của người dùng, ví dụ chạm khóa |
| **User Verification (UV)** | Authenticator đã kiểm tra yếu tố kích hoạt như PIN hoặc sinh trắc theo cơ chế của nó |

**Không nhầm:** FIDO2 không có nghĩa mỗi lần đăng nhập đều dùng hai yếu tố; **passkey** không đồng nghĩa mọi khóa riêng đều được giữ vĩnh viễn trên một thiết bị; và **sinh trắc học** không phải thứ WebAuthn tự động gửi lên máy chủ.

Một authenticator mật mã có thể hoạt động theo chế độ **một yếu tố** (chỉ chứng minh sở hữu khóa) hoặc **nhiều yếu tố** (khóa cộng kiểm tra PIN/sinh trắc tại authenticator) tùy loại authenticator và chính sách của RP.

## 4. Mô hình khóa công khai: điểm khác với OTP

Khi đăng ký WebAuthn, authenticator tạo hoặc quản lý một **cặp khóa công khai–riêng** cho RP. Dịch vụ lưu **khóa công khai** và định danh credential tương ứng. Khi đăng nhập, authenticator dùng **khóa riêng** để tạo một chữ ký cho yêu cầu mới, còn RP dùng khóa công khai đã lưu để kiểm tra.

~~~mermaid
flowchart LR
    U["Người dùng"] --> C["Trình duyệt / ứng dụng khách"]
    C --> A["Authenticator<br/>giữ hoặc sử dụng khóa riêng"]
    C <-->|"HTTPS + thử thách"| R["Relying Party<br/>giữ khóa công khai"]
    A -->|"Chữ ký + dữ liệu xác thực"| C
    C -->|"Assertion"| R
    R --> V["Kiểm tra challenge, origin,<br/>RP ID, chữ ký, UP/UV"]
    V --> S["Cấp phiên nếu hợp lệ"]
~~~

Cách tiếp cận này khác mật khẩu hay TOTP theo hai điểm:

- RP **không cần giữ bí mật khóa riêng** của người dùng. Lộ cơ sở dữ liệu chứa khóa công khai đơn thuần không cho phép giả tạo chữ ký hợp lệ.
- Phản hồi được tạo cho **một thử thách và một RP cụ thể**, không phải một mã dùng chung có thể nhập lên bất kỳ trang nào.

**Tuy nhiên:** nếu cơ sở dữ liệu RP bị sửa trái phép (ví dụ kẻ gian thay khóa công khai đăng ký), hoặc nếu luồng **thêm credential mới** bị chiếm, ưu thế mật mã không bù được lỗi quản trị tài khoản. Hệ thống vẫn cần bảo vệ enrollment, quyền, nhật ký và phục hồi.

### Đăng ký và đăng nhập là hai nghi thức khác nhau

- **Registration:** gắn credential mới vào tài khoản; RP nhận khóa công khai và metadata thích hợp. Đây là thao tác nhạy cảm vì quyết định *ai có thể xác thực về sau*.
- **Authentication:** RP thử kiểm chứng một credential **đã được đăng ký**; chữ ký đúng chỉ chứng minh quyền kiểm soát khóa tương ứng, trong phạm vi chính sách đã đặt.

Một người có thể có **nhiều passkey/khóa** cho một tài khoản; đồng thời một passkey đồng bộ có thể dùng được trên nhiều thiết bị. Không suy luận số credential luôn bằng số thiết bị vật lý.

## 5. Luồng đăng nhập WebAuthn: các kiểm tra quan trọng

~~~mermaid
sequenceDiagram
    participant U as Người dùng
    participant B as Trình duyệt/khách
    participant R as Relying Party
    participant A as Authenticator
    U->>B: Yêu cầu đăng nhập
    B->>R: Bắt đầu xác thực
    R->>R: Tạo challenge ngẫu nhiên C1<br/>gắn với yêu cầu/phiên
    R-->>B: C1, RP ID, chính sách UV...
    B->>A: Yêu cầu sử dụng credential cho RP ID
    A->>U: Kiểm tra UP và/hoặc UV theo yêu cầu
    U->>A: Chạm khóa / PIN / sinh trắc
    A-->>B: Chữ ký và authenticatorData
    B->>R: Assertion + clientDataJSON
    R->>R: Kiểm tra C1, origin, RP ID,<br/>chữ ký, UP/UV và trạng thái
    R-->>B: Thành công / từ chối
~~~

Trong WebAuthn, authenticator ký dữ liệu gồm **authenticatorData** và **bản băm của clientDataJSON**; clientDataJSON chứa **challenge**, **origin** và loại nghi thức liên quan. RP không nên chỉ xem một field “success” do trình duyệt gửi lên.

Để chấp nhận một *authentication assertion*, RP cần kiểm tra ít nhất các phần thích hợp của chuẩn:

1. **Credential:** định danh credential được đăng ký cho tài khoản cần xác thực; khóa công khai lấy từ bản ghi tin cậy của RP.
2. **Type:** `clientDataJSON.type` phù hợp nghi thức đăng nhập (ví dụ `webauthn.get`).
3. **Challenge:** trùng thử thách ngẫu nhiên do RP phát cho yêu cầu này, chưa hết hạn, chưa bị hủy hoặc dùng lại.
4. **Origin:** thuộc tập origin mà RP **thật sự tin cậy**, không lấy một origin tùy ý do client khai báo làm chuẩn.
5. **RP ID:** `rpIdHash` trong dữ liệu authenticator khớp RP ID dự kiến.
6. **Cross-origin context:** nếu có iframe/nhúng đa origin, xác minh thêm `crossOrigin`, `topOrigin` theo chính sách và chuẩn.
7. **Signature:** chữ ký hợp lệ với khóa công khai của credential đó trên dữ liệu đã được định nghĩa.
8. **UP/UV:** kiểm tra cờ hiện diện, và kiểm tra **UV nếu chính sách yêu cầu**.
9. **State/risk:** xử lý challenge chỉ một lần, ghi audit, đánh giá các tín hiệu liên quan như sign counter hoặc backup state nếu có.
10. **Session:** chỉ cấp hoặc làm mới phiên sau khi toàn bộ kiểm tra thành công; không coi xác thực thành công là quyền được thực hiện mọi hành động.

Tài liệu chuẩn: [W3C WebAuthn Level 3 – Verifying an Authentication Assertion](https://www.w3.org/TR/webauthn-3/#sctn-verifying-assertion). Các bước trên tóm tắt để học, không thay thế quy trình xác minh đầy đủ của đặc tả và thư viện được kiểm thử.

## 6. Chống phát lại: tính mới của challenge và kết quả chỉ dùng một lần

**Replay** là gửi lại một thông điệp xác thực đã được chấp nhận trong quá khứ để mong được xác thực lần nữa.

### Tình huống

Ngày thứ Hai, RP phát challenge `C1`. Authenticator ký phản hồi chứa `C1` và đăng nhập thành công. Thứ Ba, một người sao chép nguyên phản hồi đó gửi lại.

Nếu RP của thứ Ba đang chờ challenge `C2` **khác C1**, chữ ký cho C1 dù hợp lệ về mật mã **không** đáp ứng yêu cầu mới. Đây là cốt lõi của **replay resistance**.

~~~mermaid
flowchart TD
    O["Assertion cũ<br/>chứa C1 + chữ ký hợp lệ"] --> V{"RP đang chờ gì?"}
    V -->|"C2 khác C1"| N["TỪ CHỐI:<br/>không khớp challenge"]
    V -->|"C1 còn tồn tại"| Q{"C1 đã tiêu thụ / hết hạn?"}
    Q -- Có --> N2["TỪ CHỐI:<br/>đã dùng hoặc hết hạn"]
    Q -- Không --> K["Tiếp tục kiểm tra các điều kiện khác"]
~~~

### Những điều kiện thực thi quan trọng

- **Sinh mới, không đoán được:** RP tạo challenge với entropy đủ cao từ nguồn ngẫu nhiên bảo mật; không dùng counter tuần tự dễ dự đoán hoặc một giá trị cố định.
- **Gắn với yêu cầu:** challenge được gắn với phiên và ngữ cảnh xác thực mà RP kỳ vọng, không chấp nhận response của phiên khác.
- **Có hạn dùng:** thử thách chỉ tồn tại một khoảng thời gian được định nghĩa cho nghi thức, sau đó hết hiệu lực.
- **Tiêu thụ nguyên tử:** khi một phản hồi đã được chấp nhận, trạng thái challenge chuyển thành **đã dùng** trước khi cấp thêm phiên/quyền; hai yêu cầu đồng thời không được cùng “thắng”.
- **Không cấp mới vô hạn:** khi tạo yêu cầu mới, hệ thống có chính sách giới hạn phát challenge và chống abuse; không coi việc có challenge mới là quyền truy cập.
- **Kiểm tra đầy đủ:** challenge chỉ là **một điều kiện**; origin, RP ID, signature, cờ UV/UP và credential vẫn phải đúng.

### Vì sao HTTPS chưa đủ?

HTTPS bảo vệ kênh truyền, nhưng **replay resistance của WebAuthn** đến từ challenge mới được bao gồm trong dữ liệu ký và được kiểm tra bởi RP. Nếu RP chấp nhận lại một phản hồi đã từng thành công, chỉ có HTTPS không sửa được lỗi trạng thái đó.

### Sign counter có phải bộ chống replay chính?

**Không.** WebAuthn có `signCount`; một số authenticator tăng bộ đếm sau mỗi lần dùng. Khi bộ đếm mới không tăng, đó có thể là **tín hiệu** credential bị sao chép, lỗi thiết bị hoặc race condition; **không phải bằng chứng chắc chắn** về một cuộc tấn công.

Nhiều passkey đồng bộ có signCount bằng **0** hoặc không cung cấp khả năng so tăng hữu ích giữa các thiết bị. RP **không được thay challenge freshness bằng signCount**, cũng không nên tự khóa toàn bộ passkey hợp lệ chỉ vì kỳ vọng sai rằng bộ đếm phải tăng mỗi lần đăng nhập.

## 7. Chống lừa đảo: RP ID và origin bảo vệ phạm vi sử dụng khóa

Giả sử dịch vụ thật ở:

- **Origin hợp lệ:** `https://login.example.com`.
- **RP ID:** `example.com` (nếu đây là phạm vi được RP lựa chọn và cho phép).
- **Trang giả:** `https://login-example.com`.

Tên miền trang giả có thể nhìn tương tự, nhưng **không nằm trong phạm vi RP ID** của dịch vụ thật. Trình duyệt/nền tảng kiểm soát quyền gọi credential theo RP ID, và authenticator cũng kiểm tra phạm vi credential. Nếu trang giả yêu cầu credential của `example.com`, luồng WebAuthn đúng chuẩn **không tạo phản hồi xác thực hợp lệ cho RP thật** từ origin không được phép.

Đây là **verifier-name binding**: bằng chứng mật mã gắn với định danh dịch vụ, không phải mã sáu chữ số mà người dùng có thể tự nhập nhầm vào trang lừa đảo.

### Vai trò của hai giá trị thường nhầm

| Giá trị | Nghĩa | Kiểm tra |
|---|---|---|
| **Origin** | Nguồn gốc trang/ứng dụng đang gọi xác thực; thường là scheme + hostname + port | RP đối chiếu với **allowlist tin cậy** |
| **RP ID** | Định danh miền mà credential được phép sử dụng; không bao gồm scheme/port | Browser/authenticator áp quy tắc phạm vi; RP kiểm tra `rpIdHash` |
| **Credential ID** | Tham chiếu tới một public-key credential đã đăng ký | RP tìm đúng khóa công khai và tài khoản liên quan |
| **Challenge** | Giá trị ngẫu nhiên mới cho yêu cầu hiện tại | RP kiểm tra freshness và một lần sử dụng |

Một RP ID có thể là một tên miền đăng ký được của các subdomain hợp lệ. Điều đó **không có nghĩa** RP phải chấp nhận assertion từ *mọi* subdomain: RP vẫn phải kiểm tra origin theo chính sách chính xác. Một subdomain bị chiếm hoặc cấu hình origin quá rộng có thể làm tăng rủi ro.

### Ba lớp phải phối hợp

1. **Trình duyệt/ứng dụng khách** kiểm soát nguồn gốc đang yêu cầu credential và phạm vi RP ID.
2. **Authenticator** sử dụng khóa trong phạm vi RP ID được gắn với credential.
3. **RP server** kiểm tra `origin`, `rpIdHash`, chữ ký và challenge; không bỏ qua việc này chỉ vì “trình duyệt đã xử lý”.

**Không chỉ tin phía client.** Một ứng dụng máy chủ triển khai WebAuthn sai – chẳng hạn chấp nhận mọi `origin` hoặc bỏ kiểm tra chữ ký – có thể làm mất lợi thế chống phishing dù giao diện hiển thị logo passkey.

## 8. Vì sao OTP và OOB vẫn khác WebAuthn trước phishing?

Ở OTP/TOTP/SMS, người dùng **đọc một mã rồi nhập thủ công**. Trang giả có thể nhận mã và chuyển tiếp gần như ngay lập tức sang trang thật trong cửa sổ hiệu lực. Thêm thiết bị thứ hai hoặc mã có hạn dùng ngắn không tự buộc mã vào **đúng tên miền**.

WebAuthn sử dụng khóa được chọn theo RP ID và chữ ký có dữ liệu ngữ cảnh do client lập ra, kết hợp kiểm tra origin/RP ID tại RP. Vì vậy, trang giả ở tên miền khác **không thể chỉ bằng cách lấy một mã do người dùng nhập mà tạo assertion cho tên miền thật**.

| Phương thức | Chống replay? | Chống phishing relay kiểu trang giả? | Điều kiện lưu ý |
|---|---|---|---|
| TOTP đúng chuẩn, verifier chống dùng lại | Có, nếu dùng một lần | **Không** | Trang giả có thể nhận mã mới và chuyển tiếp |
| SMS OTP có hạn dùng và trạng thái tiêu thụ | Có, nếu cấu hình đúng | **Không** | Thêm nguy cơ SIM swap/chiếm số |
| Push approval/number matching | Phụ thuộc thiết kế thử thách | **Không mặc nhiên** | Có thể bị điều hướng hoặc lừa người dùng duyệt |
| WebAuthn/FIDO2 được triển khai đúng | **Có** | **Có**, đối với giả mạo verifier/origin | RP phải kiểm tra origin, RP ID, signature và các điều kiện khác |
| Passkey trên nhiều thiết bị | **Có** | **Có**, khi đúng giao thức | Cần xem rủi ro đồng bộ khóa/khôi phục và UV |

Một phương thức **phishing-resistant** không có nghĩa người dùng sẽ không bao giờ bị lừa làm việc khác; nó có nghĩa **giao thức xác thực** hạn chế việc tiết lộ/chuyển bằng chứng hợp lệ cho verifier giả mạo mà không cần người dùng tự nhận diện trang giả.

## 9. Giới hạn của khả năng chống phishing

FIDO2/WebAuthn không phải một giải pháp chống mọi loại gian lận.

### 9.1. Cookie/phiên đã bị chiếm

Nếu malware lấy được **cookie phiên hợp lệ** *sau* khi người dùng đã đăng nhập bằng passkey, ứng dụng có thể tiếp tục chấp nhận phiên cho đến khi token bị thu hồi/hết hạn theo chính sách. WebAuthn không tự ngăn mọi hình thức sử dụng lại session cookie đã bị đánh cắp.

Cần bảo vệ endpoint, cookie và session, có cơ chế revoke và step-up cho tác vụ rủi ro cao.

### 9.2. Người dùng bị lừa thao tác **ngay trên website thật**

Kẻ gian có thể dụ người dùng đăng nhập vào **đúng trang thật** rồi tự thực hiện hành động không mong muốn, chẳng hạn gửi nhầm thông tin hoặc phê duyệt một giao dịch sai. Origin binding chỉ xác nhận **đúng dịch vụ**, không chứng minh người dùng hiểu và chấp thuận nội dung mọi hành động.

Cần phân quyền, hiển thị nội dung giao dịch rõ ràng, xác nhận độc lập khi rủi ro cao và giám sát bất thường.

### 9.3. Xâm nhập thiết bị hoặc ứng dụng trình duyệt

Một endpoint bị malware kiểm soát có thể chiếm phiên, thao tác giao diện, lạm dụng quyền của ứng dụng hoặc đánh cắp dữ liệu **sau khi xác thực**. Phishing-resistant MFA không thay thế bảo vệ hệ điều hành, quản lý thiết bị và an toàn ứng dụng.

### 9.4. Đường đăng nhập phụ yếu hơn

Nếu dịch vụ có passkey nhưng vẫn cho **reset bằng SMS hoặc email đã bị chiếm**, tấn công có thể đi qua đường khôi phục. Bảo mật tổng thể chỉ mạnh khi **đăng ký, thay passkey, recovery và quyền truy cập phụ** đều được kiểm soát.

## 10. Trộm thiết bị: yếu tố rủi ro hoàn toàn khác phishing

Đánh cắp điện thoại/khóa bảo mật khác với tạo một website giả. Trong trường hợp này, kẻ gian **có thể nắm giữ authenticator vật lý thật** hoặc một thiết bị có bản sao credential đồng bộ.

Các kịch bản cần tách:

| Tình huống | Rủi ro | Điều phải kiểm tra |
|---|---|---|
| Mất điện thoại **đang khóa** | Kẻ nhặt có thiết bị, nhưng chưa chắc kích hoạt được passkey | Khóa màn hình, UV, bảo vệ khóa, đường recovery |
| Mất điện thoại **đã mở khóa** | Có thể truy cập phiên mở, ứng dụng hoặc một số luồng passkey | RP có yêu cầu UV lại? Có phiên/token nào đang sống? |
| Trộm khóa bảo mật **chỉ yêu cầu chạm** | Người nhặt có thể có yếu tố sở hữu và chạm khóa | Có yêu cầu PIN/UV hoặc thêm yếu tố khác không? |
| Trộm khóa bảo mật **có UV bắt buộc** | Người nhặt cần vượt bước PIN/sinh trắc | PIN có bị lộ, quyền thử PIN có bị giới hạn không? |
| Mất một máy chứa passkey đồng bộ | Credential có thể còn ở các thiết bị hợp lệ khác | Bảo vệ tài khoản đồng bộ, kiểm kê bản sao, revoke credential |
| Tài khoản đồng bộ bị chiếm | Kẻ gian có thể tìm cách đưa passkey sang thiết bị do mình kiểm soát tùy cơ chế nhà cung cấp | Bảo mật sync fabric, khôi phục và đăng ký thiết bị mới |
| Chủ tài khoản bị lộ **PIN thiết bị** | UV bằng PIN có thể không còn bảo vệ đầy đủ | Thay PIN, khóa/thu hồi authenticator, bảo vệ phiên |
| Kẻ xấu chiếm phiên RP nhưng không có thiết bị | Có thể hành động bằng phiên hiện hữu | Session controls, step-up, revoke token |

**Không kết luận “mất điện thoại là mất passkey” hoặc “mất điện thoại không ảnh hưởng vì passkey chống phishing”.** Hãy đánh giá trạng thái thiết bị, phương thức UV, phiên đang hoạt động, khả năng đồng bộ và thu hồi.

## 11. User Presence (UP) khác User Verification (UV)

Đây là khác biệt quan trọng nhất khi đánh giá **thiết bị bị đánh cắp**.

### UP — Có hành động thể hiện sự hiện diện

Ví dụ chạm vào nút cảm ứng của khóa bảo mật. UP cho biết có tương tác thực tế với authenticator trong nghi thức. Nó **không chứng minh người chạm là chủ sở hữu hợp pháp**.

Một khóa FIDO2 cấu hình chỉ cần **chạm** có thể cung cấp xác thực khóa công khai chống phishing và replay, nhưng **người đang cầm khóa bị đánh cắp cũng có thể chạm** nếu không có lớp xác thực khác.

### UV — Có kiểm tra người sử dụng authenticator

Ví dụ:

- Nhập **PIN** của khóa bảo mật.
- Dùng **vân tay/khuôn mặt** qua bộ phận xác thực tại thiết bị.
- Dùng cơ chế user verification được authenticator hỗ trợ theo chính sách.

Khi RP yêu cầu `userVerification: required`, nó phải **xác minh cờ UV** trong dữ liệu authenticator được bảo vệ bởi chữ ký. Chỉ truyền yêu cầu phía client mà không kiểm tra kết quả ở máy chủ là **không đủ**.

| Tình huống | UP | UV | Nhận định |
|---|---|---|---|
| Chạm khóa USB không có bước PIN/sinh trắc | Có thể `true` | Có thể `false` | Chứng minh tương tác/kiểm soát khóa; chưa chứng minh người dùng đã được kiểm tra |
| Chạm khóa rồi nhập PIN đúng | `true` | `true` khi authenticator báo hợp lệ | Tăng bảo vệ nếu khóa bị lấy |
| Điện thoại xác minh sinh trắc đúng khi dùng passkey | `true` hoặc theo nghi thức | `true` khi hoàn tất đúng | Sinh trắc được dùng để kích hoạt khóa cục bộ |
| Máy đã mở khóa từ lâu, không có UV cho lần đăng nhập | Có thể có | Không được mặc định `true` | RP phải dựa vào tín hiệu UV thật, không suy đoán từ màn hình |
| WebAuthn server bỏ kiểm tra UV dù policy bắt buộc | Không chắc | Không được thực thi | Thất bại kiểm soát phía RP |

Một passkey có UV đáp ứng **mô hình sở hữu khóa + yếu tố kích hoạt** trong các điều kiện phù hợp. Nhưng mức bảo đảm cuối cùng còn phụ thuộc loại authenticator, lưu trữ khóa, quá trình gắn tài khoản, sync/recovery và yêu cầu của hệ thống.

## 12. Sinh trắc học trong FIDO2/passkey được dùng như thế nào?

**Sinh trắc học không phải một mật khẩu vân tay gửi qua Internet.** Trong luồng passkey điển hình:

1. Authenticator giữ hoặc có khả năng sử dụng **khóa riêng** tương ứng với credential.
2. Người dùng chạm cảm biến vân tay/khuôn mặt hoặc nhập PIN **trên thiết bị**.
3. Cơ chế cục bộ đánh giá việc kích hoạt được phép hay không.
4. Authenticator tạo chữ ký WebAuthn và đặt tín hiệu **UV** nếu đã xác minh người dùng thành công.
5. RP xác minh chữ ký và cờ UV, **không nhận ảnh khuôn mặt hoặc mẫu vân tay thô** qua giao thức WebAuthn.

### Vì sao điều này hữu ích khi mất thiết bị?

Người nhặt được điện thoại không tự có vân tay của chủ thiết bị. Nếu credential đòi UV và cơ chế chống đoán PIN được bảo vệ tốt, việc chỉ cầm thiết bị **thường chưa đủ** để xác thực.

Tuy nhiên, không tuyệt đối hóa:

- **PIN có thể bị nhìn trộm hoặc tiết lộ**; không phải mọi thiết bị đều có bảo vệ tương đương.
- Người dùng có thể đăng ký **nhiều khuôn mặt/vân tay** trên cùng thiết bị, cần kiểm soát ai có quyền thêm chúng.
- Cảm biến sinh trắc có tỷ lệ sai và có thể bị tấn công giả mạo tùy năng lực thiết bị.
- Một số thiết bị có các đường **fallback PIN** khi sinh trắc không hoạt động.
- Thiết bị đã bị chiếm ở mức hệ điều hành hoặc một ứng dụng có quyền cao có thể gây rủi ro khác ngoài nghi thức WebAuthn.
- **Khóa màn hình** đã mở trước đó không phải bằng chứng đủ để RP tự nhận định cờ UV.

Theo NIST, **đặc điểm sinh trắc không được xem là authenticator độc lập khi đứng một mình**; nó cần được kết hợp với một authenticator vật lý/khóa trong mô hình phù hợp. Cần đánh giá cả bảo vệ dữ liệu sinh trắc, khả năng tiếp cận và phương án PIN hợp lệ.

## 13. Passkey đồng bộ và passkey gắn thiết bị: đánh đổi khác nhau

FIDO Alliance phân biệt:

- **Device-bound passkey:** credential được giữ trên một authenticator, ví dụ một khóa bảo mật, **không được đồng bộ ra thiết bị khác** theo mô hình đó.
- **Synced passkey:** credential có thể được **đồng bộ/khôi phục** qua một cơ chế quản lý khóa (*sync fabric*) của nhà cung cấp, để dùng trên các thiết bị được ủy quyền.

Cả hai có thể cung cấp **chống replay và phishing** khi dùng WebAuthn đúng cách. Khác biệt lớn là **quản lý khóa, phục hồi, rủi ro bị sao chép/đưa sang thiết bị khác và mức bảo đảm**.

| Khía cạnh | Device-bound | Synced |
|---|---|---|
| Trải nghiệm mất thiết bị | Thường cần khóa dự phòng hoặc recovery | Có thể đăng nhập từ thiết bị đã đồng bộ khác |
| Khả năng xuất/chuyển khóa | Theo thiết kế không rời authenticator | Có cơ chế chuyển/khôi phục khóa trong hệ thống đồng bộ |
| Phạm vi cần bảo vệ | Thiết bị/khóa và PIN/UV | Thiết bị, PIN/UV, **tài khoản và cơ chế đồng bộ/khôi phục** |
| Khi một thiết bị bị lấy | Cần bảo vệ và thu hồi credential tương ứng | Cần xem bản sao, trạng thái sync, tài khoản sync và credential |
| Phù hợp với AAL3 theo NIST | Có thể, **nếu** đáp ứng toàn bộ yêu cầu về khóa không xuất được và phần cứng | **Không**: khóa đồng bộ có tính xuất được, không đáp ứng AAL3 |
| Khả năng chống phishing | Có nếu đúng WebAuthn | Có nếu đúng WebAuthn |
| Bảo vệ trước mất PIN/chiếm phiên | Không tự loại bỏ | Không tự loại bỏ |

**Không suy luận “synced passkey = kém an toàn cho mọi người”.** Đồng bộ giúp người dùng giảm phụ thuộc SMS recovery và tránh mất hết khả năng đăng nhập khi một thiết bị hỏng. Nhưng với tài khoản quyền cao hoặc yêu cầu bảo đảm rất cao, mô hình **device-bound, non-exportable** có thể phù hợp hơn.

### Trạng thái backup và bộ đếm trong WebAuthn

WebAuthn có các cờ:

- **BE – Backup Eligibility:** credential có thể được sao lưu/đồng bộ theo khả năng đã khai báo.
- **BS – Backup State:** credential đang ở trạng thái được sao lưu theo thông tin authenticator cung cấp.
- **signCount:** bộ đếm có thể hỗ trợ nhận biết một số bất thường nhưng không nhất thiết tăng trong passkey đồng bộ.

RP có thể dùng các tín hiệu này trong chính sách rủi ro, **nhưng không được xem chúng như bằng chứng duy nhất** về thiết bị cụ thể đang cầm khóa hoặc về việc credential chắc chắn không thể bị sao chép. Cũng không nên dùng signCount thay cho kiểm tra challenge.

## 14. Mức bảo đảm theo NIST: AAL2 và AAL3 không giống nhau

NIST SP 800-63B-4 phân biệt **Authentication Assurance Levels** theo yêu cầu bảo đảm.

**AAL2** yêu cầu xác thực đa yếu tố phù hợp, replay resistance và các điều kiện mật mã/phiên tương ứng. NIST mô tả **syncable WebAuthn authenticators** có thể phù hợp AAL2 khi đáp ứng các yêu cầu áp dụng, gồm **UV**; không phải chỉ thấy nhãn “passkey” là đủ tự kết luận.

**AAL3** có yêu cầu mạnh hơn: authenticator dùng khóa riêng **không xuất được (*non-exportable*)**, bảo vệ phần cứng, chống phishing và đáp ứng các điều kiện khác. **Synced passkeys không đáp ứng AAL3** theo NIST vì mô hình đồng bộ làm khóa có khả năng xuất/chuyển.

| Câu hỏi | Cách đánh giá |
|---|---|
| Có chữ ký WebAuthn hợp lệ? | Chưa đủ để xác nhận MFA; cần xem UV/yếu tố kết hợp |
| Cờ UV thực sự được xác minh? | Một phần quan trọng để xác nhận yếu tố kích hoạt |
| Khóa có thể đồng bộ/xuất? | Phù hợp một số mức bảo đảm, **không đủ** cho AAL3 |
| Authenticator có phần cứng bảo vệ khóa? | Quan trọng cho trường hợp yêu cầu khóa không xuất được |
| Đã kiểm tra origin/RP ID và chống replay? | Bắt buộc để nhận đúng lợi ích của WebAuthn |
| Đã bảo vệ enrollment/recovery và phiên? | Phải có để duy trì mức bảo đảm ngoài bước chữ ký |

Không áp dụng ngưỡng AAL của NIST như một “chứng nhận tự động” cho tất cả dịch vụ. Tổ chức phải chọn mức bảo đảm theo **rủi ro, yêu cầu và điều kiện triển khai thực tế**.

Nguồn: [NIST SP 800-63B-4 – Authentication Assurance Levels](https://pages.nist.gov/800-63-4/sp800-63b/aal/).

## 15. Đăng ký passkey mới là một sự kiện bảo mật nhạy cảm

Một kẻ tấn công không cần phá mật mã FIDO2 nếu có thể **đăng ký passkey của mình vào tài khoản người khác** qua một phiên đã chiếm hoặc đường recovery yếu.

Quy trình đăng ký/thêm credential nên:

1. Xác định tài khoản và danh tính phù hợp, đặc biệt ở lần đăng ký đầu tiên.
2. Với tài khoản đang hoạt động, yêu cầu **reauthentication/step-up** tương xứng khi thêm credential mới.
3. Xác minh `origin`, RP ID, challenge đăng ký và các điều kiện WebAuthn.
4. Chỉ nhận credential sau khi hoàn tất giao thức đăng ký và lưu khóa công khai/credential ID chính xác.
5. Thông báo việc thêm credential qua một **kênh đã xác minh trước**, không chỉ kênh vừa thay.
6. Ghi nhật ký thời điểm, loại credential, nguồn yêu cầu, chính sách đã áp dụng; không log khóa riêng, PIN, dữ liệu sinh trắc.
7. Cho người dùng kiểm kê, đặt nhãn và thu hồi các credential không còn sử dụng.

**Không dùng email nhận link đơn giản làm bằng chứng danh tính mạnh** khi cấp tài khoản đặc quyền; điều kiện bootstrap cần được thiết kế theo rủi ro.

## 16. Mất điện thoại/khóa: quy trình ứng phó an toàn

Khi một thiết bị dùng passkey bị mất, **đừng chỉ đổi mật khẩu**: tài khoản có thể không dùng mật khẩu và rủi ro có thể nằm ở credential, phiên, tài khoản đồng bộ hoặc kênh khôi phục.

### Với người dùng

1. Dùng **thiết bị và kênh đáng tin** để vào trang quản lý tài khoản, tránh link khẩn cấp trong tin nhắn lạ.
2. Báo mất thiết bị và **khóa thiết bị/định vị/xóa từ xa** nếu nhà sản xuất/nền tảng hỗ trợ; không giả định xóa từ xa có hiệu lực ngay khi thiết bị offline.
3. Kiểm tra danh sách **passkey/khóa bảo mật đã đăng ký** và thu hồi credential có nguy cơ. Với passkey đồng bộ, đánh giá liệu thu hồi credential có ảnh hưởng các thiết bị còn lại hay không.
4. Thu hồi **các phiên và token** đáng ngờ, kiểm tra thiết bị đăng nhập mới và hành động nhạy cảm gần thời điểm sự cố.
5. Bảo vệ **tài khoản đồng bộ** và kênh recovery nếu passkey của bạn được sync; kiểm tra thiết bị được ủy quyền.
6. Đăng ký passkey/khóa dự phòng mới bằng quy trình có xác minh, tránh phụ thuộc hoàn toàn vào SMS yếu.
7. Theo dõi thông báo, giao dịch và hoạt động bất thường; liên hệ dịch vụ tài chính/đơn vị liên quan khi cần.

### Với tổ chức/IdP

| Giai đoạn | Hành động |
|---|---|
| **Xác minh** | Người báo mất thiết bị là chủ danh tính hay người được ủy quyền? |
| **Khoanh vùng** | Credential nào, tài khoản nào, thiết bị nào, loại synced/device-bound? |
| **Ngăn chặn** | Revoke credential theo khả năng, khóa/tạm hạn chế truy cập, thu hồi phiên/token liên quan |
| **Kiểm tra** | Có login lạ, thêm credential mới, đổi phương thức recovery, quyền hoặc giao dịch? |
| **Khôi phục** | Cấp phương thức mới qua identity proofing/reauthentication phù hợp |
| **Hậu kiểm** | Thử credential đã thu hồi bị từ chối; các phiên cũ được xử lý theo chính sách |
| **Bài học** | Review quyền, alert, chính sách UV, sync, recovery và thời hạn phiên |

**Chú ý riêng với synced passkey:** nhiều thiết bị có thể dùng cùng một credential. RP đôi khi **không thể thu hồi chỉ một bản sao đã đồng bộ** mà vẫn giữ các bản sao cùng credential hoạt động. Khi rủi ro cao, có thể cần **thu hồi credential đó tại RP rồi đăng ký credential mới** và bảo vệ hệ thống đồng bộ; lựa chọn cụ thể phụ thuộc nền tảng.

## 17. Lỗi đường khôi phục: cách phá hỏng một thiết kế FIDO2 tốt

Giả sử nhân viên quản trị chỉ được đăng nhập bằng khóa bảo mật có PIN. Nhưng bộ phận hỗ trợ cho phép **bỏ khóa và đăng ký khóa mới** chỉ sau một cuộc gọi cung cấp ngày sinh và mã OTP gửi SMS.

Trong mô hình này, **đường recovery có thể yếu hơn đăng nhập bình thường**. Người tấn công sẽ không cần đánh cắp khóa hoặc tạo trang phishing lấy chữ ký; họ có thể nhắm vào thủ tục hỗ trợ.

### Chính sách recovery cần xét

- Có **khóa/passkey dự phòng** đã đăng ký từ trước không?
- Nếu tất cả thiết bị mất, **chứng minh danh tính** được thực hiện như thế nào, qua ai và kênh nào?
- Ai có quyền **xóa credential**, cấp quyền tạm, thêm authenticator; có cần phê duyệt kép cho quyền cao?
- Có **thông báo độc lập**, thời hạn sử dụng đường tạm và kiểm tra sự kiện bất thường không?
- Khi khôi phục, có **thu hồi credential nghi bị chiếm và phiên cũ** không?
- Có yêu cầu **MFA/UV tương đương** với mức rủi ro sau khi khôi phục không?

**Nguyên tắc:** recovery phải là một **quy trình xác thực và quản trị danh tính được kiểm soát**, không phải nút “bỏ qua MFA” vô điều kiện.

## 18. Tình huống thực tế A — Gửi lại chữ ký đăng nhập cũ

**Bối cảnh:** Dịch vụ dùng passkey. Một phản hồi WebAuthn cũ được thu lại từ môi trường kiểm thử. Người kiểm thử được cấp phép thử gửi lại nguyên dữ liệu ấy để xem máy chủ xử lý thế nào.

**Kết quả đúng:** RP đang chờ challenge mới, không chấp nhận phản hồi chứa challenge cũ. Nếu cùng một challenge vô tình vẫn đang active, trạng thái **đã dùng** phải ngăn lần xác thực thành công thứ hai.

**Bài học:** chữ ký “đúng về mật mã” **chưa đủ**. Cần đúng challenge và vòng đời thử thách. `signCount` không thay được cơ chế này.

## 19. Tình huống thực tế B — Trang giả trông giống hệ thống nhân sự

**Bối cảnh:** Nhân viên B được dẫn tới `https://hr-example.com` trong khi dịch vụ thật nằm ở `https://hr.example.com` và dùng RP ID `example.com`.

**Kết quả đúng:** trình duyệt/authenticator không tạo assertion hợp lệ cho RP thật từ origin giả; RP thật cũng từ chối origin lạ nếu có phản hồi được chuyển tới.

**Bài học:** phishing resistance của WebAuthn đến từ **phạm vi khóa và kiểm tra nguồn gốc**, không phải khả năng người dùng nhận diện bằng mắt. Nhưng nếu B bị lừa làm một hành động sai **trên trang thật**, kiểm soát khác vẫn cần tham gia.

## 20. Tình huống thực tế C — Nhặt được khóa bảo mật nhưng không biết PIN

**Bối cảnh:** Quản trị viên C làm mất khóa FIDO2 vật lý. RP yêu cầu user verification. Người nhặt được khóa có thể chạm nút nhưng không biết PIN.

**Nhận định:** việc sở hữu và chạm khóa **chưa đủ** nếu RP thực thi UV và authenticator chống đoán PIN phù hợp. Ngược lại, nếu RP chỉ yêu cầu UP, người nhặt khóa có thể có cơ hội dùng authenticator dù không biết chủ sở hữu là ai, nhất là khi tài khoản không đòi yếu tố bổ sung.

**Bài học:** **chống replay và chống phishing vẫn có thể hoạt động**, nhưng chúng không thay lớp kiểm tra người dùng khi khóa bị trộm.

## 21. Tình huống thực tế D — Mất điện thoại có passkey đồng bộ

**Bối cảnh:** Người dùng D mất điện thoại nhưng vẫn có passkey trên laptop đã đồng bộ; họ muốn tiếp tục đăng nhập.

**Mặt tích cực:** có thể không cần reset qua SMS, giảm nguy cơ khóa tài khoản.

**Rủi ro:** điện thoại mất có thể còn phiên mở; kẻ gian có thể biết PIN; tài khoản đồng bộ có thể bị tấn công. Nếu credential là loại đồng bộ, người dùng/RP cần hiểu việc thu hồi có thể ảnh hưởng **tất cả bản sao của credential**.

**Bài học:** **khả năng phục hồi** và **khả năng chống trộm thiết bị** phải được thiết kế cùng nhau, không xem đồng bộ khóa là tốt hoặc xấu tuyệt đối.

## 22. Tình huống thực tế E — Passkey an toàn, phiên web bị lấy

**Bối cảnh:** Người dùng E hoàn thành passkey có UV trên trang thật. Sau đó máy tính bị mã độc và cookie phiên của ứng dụng bị sao chép.

**Nguy cơ:** phiên có thể bị dùng lại mà không cần tạo WebAuthn assertion mới. Hệ thống có thể vẫn phản hồi rằng **MFA đã thành công** trước đó.

**Bài học:** bảo vệ phiên và thiết bị, token revocation và step-up cho thao tác nhạy cảm là các kiểm soát riêng. **Không dùng “có passkey” làm câu trả lời cho mọi dạng chiếm đoạt tài khoản**.

## 23. Kiểm thử âm tính và tiêu chí nghiệm thu

Các test sau chỉ được thực hiện với **tài khoản thử nghiệm và hệ thống có quyền kiểm thử**, không dùng credential hoặc thiết bị người khác.

| Trường hợp thử | Kỳ vọng |
|---|---|
| Assertion ký đúng nhưng chứa **challenge cũ** | Từ chối |
| Gửi lại assertion đã thành công | Từ chối, không tạo thêm phiên |
| Hai yêu cầu đồng thời cùng tiêu thụ một challenge | Tối đa một yêu cầu thành công |
| Đúng chữ ký nhưng sai **origin** | Từ chối |
| Đúng khóa nhưng sai **RP ID/rpIdHash** | Từ chối |
| `clientDataJSON.type` không phải loại nghi thức mong đợi | Từ chối |
| Sai credential ID/khóa công khai không gắn với tài khoản | Từ chối |
| Cấu hình cần UV nhưng assertion có `UV=false` | Từ chối |
| Chỉ UP bằng cách chạm khóa trong luồng buộc UV | Không đủ để hoàn tất |
| signCount bằng 0 ở credential đồng bộ hợp lệ | Không tự coi là replay nếu challenge và các kiểm tra khác đúng |
| Thiết bị/khóa bị báo mất và credential đã thu hồi | Không được đăng nhập mới bằng credential đó |
| Phiên cũ sau khi báo mất | Bị xử lý theo quy trình thu hồi/session policy đã định |
| Thêm passkey mới từ phiên rủi ro cao | Cần reauthentication/step-up và audit phù hợp |
| Recovery chỉ bằng SMS yếu trong tài khoản yêu cầu FIDO2 | Không được âm thầm hạ bảo đảm xác thực |
| RP nhận assertion từ subdomain không nằm trong allowlist | Từ chối nếu origin không được phê duyệt |
| Phiên web bị chiếm sau xác thực | Phải có kiểm soát riêng ngoài WebAuthn: detect, revoke, step-up |

**Ba tiêu chí trọng yếu:** (a) phản hồi **cũ** không thể đăng nhập; (b) **trang giả** không thể lấy bằng chứng hợp lệ cho RP thật; (c) **người giữ thiết bị bị mất** không được bỏ qua UV/chính sách và phải có đường thu hồi hiệu quả.

## 24. Ma trận chính sách theo mức rủi ro

| Nhóm sử dụng | Phương án xác thực đáng cân nhắc | Lớp kiểm soát bổ sung |
|---|---|---|
| Người dùng phổ thông | Passkey có UV và dự phòng phù hợp | Bảo vệ thiết bị, cập nhật OS, quản lý phiên |
| Nhân viên truy cập dữ liệu nhạy cảm | FIDO2/passkey có UV, đánh giá mức bảo đảm và đồng bộ | Step-up, kiểm tra quyền, cảnh báo thiết bị lạ |
| Quản trị viên đặc quyền | Khóa bảo mật **device-bound, non-exportable**, UV bắt buộc theo yêu cầu bảo đảm | PAM, cấp quyền đúng thời hạn, phê duyệt và giám sát |
| Tài khoản dùng ở thiết bị chung | Authenticator cá nhân hoặc mô hình tách danh tính phù hợp | Không để passkey/phiên ở tài khoản dùng chung |
| Người dùng có nhu cầu tiếp cận khác nhau | Cho phép PIN/sinh trắc/thiết bị phù hợp chính sách | Có lựa chọn phục hồi an toàn, không buộc dùng một loại cảm biến |
| Người dùng mất thiết bị | Credential dự phòng hoặc recovery được kiểm soát | Revoke thiết bị/credential, session và thông báo |
| Tài khoản khẩn cấp | Cơ chế truy cập khẩn cấp được quản trị riêng | Chủ sở hữu rõ, cảnh báo, thử định kỳ và không dùng hằng ngày |

**Không có chính sách “một kích thước cho mọi trường hợp”.** Hệ thống cần đánh giá tài sản, mức quyền, khả năng phục hồi, thiết bị được quản lý và rủi ro về khôi phục. Một passkey đồng bộ có thể rất phù hợp cho người dùng phổ thông; một credential gắn thiết bị có thể cần thiết khi mục tiêu là mức bảo đảm cao nhất.

## 25. Những ngộ nhận dễ dẫn tới thiết kế sai

| Nhận định | Đánh giá | Giải thích |
|---|---|---|
| “Chữ ký đúng là đủ đăng nhập, không cần challenge mới.” | **Sai** | Phải chống replay và kiểm tra trạng thái yêu cầu |
| “Sign counter là cơ chế chống replay chính.” | **Sai** | Challenge freshness và xác minh nghi thức mới là trọng tâm |
| “Khóa FIDO2 chống phishing vì mã dài hơn OTP.” | **Sai lý do** | Sức mạnh đến từ khóa công khai và ràng buộc với RP/origin |
| “Người dùng thấy trang giống website thật thì passkey sẽ chạy.” | **Không đúng chung** | Tên miền giả không tự dùng được credential của RP thật |
| “Dùng passkey thì không bao giờ bị đánh cắp phiên.” | **Sai** | Cookie/token sau xác thực vẫn cần bảo vệ |
| “Chạm khóa bảo mật xác minh đúng chủ sở hữu.” | **Sai** | Chạm là UP, không đồng nghĩa UV |
| “Mọi lần mở khóa màn hình đều tạo UV hợp lệ cho WebAuthn.” | **Sai** | RP phải kiểm tra UV trong assertion theo chính sách |
| “Sinh trắc phải gửi lên server để đối chiếu.” | **Sai trong luồng chuẩn** | Việc đối chiếu của passkey thông thường diễn ra cục bộ |
| “Mọi passkey chỉ tồn tại trên một máy.” | **Sai** | Có loại synced và device-bound |
| “Passkey đồng bộ tự động đạt AAL3.” | **Sai** | NIST AAL3 đòi khóa không xuất được và các điều kiện khác |
| “Mất một máy có passkey đồng bộ phải luôn mất tài khoản.” | **Sai** | Có thể có bản sao hợp lệ và recovery an toàn |
| “PIN bị lộ không ảnh hưởng vì WebAuthn chống phishing.” | **Sai** | Trộm thiết bị + PIN là mô hình đe dọa khác |
| “Xóa passkey trên điện thoại mất là mọi phiên web tự chết.” | **Sai** | Cần xử lý session/token riêng |
| “Phục hồi tài khoản bằng SMS không ảnh hưởng vì đăng nhập thường có FIDO2.” | **Sai** | Đường recovery yếu có thể vô hiệu hóa lợi ích phương thức mạnh |

## 26. Bài tập tự đánh giá

### Bài 1 — Phân loại ba mối đe dọa

Có ba log sự kiện: (A) nhận assertion cũ với challenge của hôm trước; (B) truy cập từ tên miền trông giống dịch vụ thật; (C) yêu cầu dùng khóa bảo mật bị mất.

**Yêu cầu:** chỉ rõ tình huống nào là replay, phishing, thiết bị bị đánh cắp; kiểm soát quyết định nào phải hoạt động ở mỗi trường hợp.

### Bài 2 — Replay và signCount

Một passkey đồng bộ có `signCount=0` ở mọi lần xác thực. RP sinh challenge mới mỗi lần, kiểm tra origin, RP ID, chữ ký và UV đầy đủ.

**Yêu cầu:** có được kết luận mọi lần đăng nhập là replay không? Giải thích vì sao signCount không thay được challenge.

### Bài 3 — Trang giả và phạm vi RP ID

Dịch vụ thật tại `https://login.example.com` có RP ID `example.com`. Một trang giả tại `https://login-example.com` cố yêu cầu passkey dùng cho RP thật.

**Yêu cầu:** giải thích các kiểm tra tại browser/authenticator và RP; vì sao chỉ kiểm tra chữ ký mà bỏ origin là sai.

### Bài 4 — Khóa bảo mật có UP nhưng không có UV

Một tài khoản admin cho phép đăng nhập bằng khóa chỉ cần chạm. Khóa bị mất.

**Yêu cầu:** xác định điều gì có thể vẫn an toàn trước replay/phishing, điều gì chưa an toàn trước trộm khóa, và sửa chính sách UV như thế nào.

### Bài 5 — Mất điện thoại đồng bộ

Điện thoại bị mất nhưng người dùng còn laptop chứa passkey đồng bộ. Tài khoản cloud lưu trữ passkey có dấu hiệu đăng nhập lạ.

**Yêu cầu:** đề xuất thứ tự bảo vệ cloud/sync account, thiết bị, credential RP, phiên/token và recovery; phân biệt việc thu hồi *một credential* với quản lý các *bản sao của nó*.

### Bài 6 — PIN và sinh trắc

Một người cho rằng “máy chủ không nhận vân tay nên sinh trắc không hề tham gia xác thực”.

**Yêu cầu:** giải thích vai trò kích hoạt khóa cục bộ, cờ UV và ý nghĩa của sở hữu authenticator cộng PIN/sinh trắc.

### Bài 7 — Cookie bị đánh cắp

Người dùng đăng nhập bằng passkey an toàn, sau đó trình duyệt bị chiếm cookie.

**Yêu cầu:** giải thích vì sao ba kiểm tra challenge/RP ID/UV có thể đã thành công nhưng sự cố vẫn xảy ra; đề xuất session controls.

### Bài 8 — Recovery qua SMS

Ứng dụng bắt buộc khóa FIDO2 có PIN cho nhân viên đặc quyền, nhưng bộ phận hỗ trợ có thể cấp lại credential bằng mã SMS.

**Yêu cầu:** mô tả điểm yếu vòng đời, đề xuất xác minh danh tính, phê duyệt, thông báo và thu hồi không làm giảm mức bảo đảm.

## 27. Câu hỏi ôn tập ngắn

1. Replay resistance, phishing resistance và thiết bị chống trộm giải quyết ba vấn đề gì?
2. Challenge được sinh ở đâu và dùng để làm gì?
3. Một chữ ký đúng nhưng challenge cũ có được chấp nhận không?
4. `origin` khác `RP ID` ở điểm nào?
5. Vì sao WebAuthn cần kiểm tra cả `rpIdHash` và `origin`?
6. Hai thiết bị trả cùng một mã OTP có mặc nhiên phishing-resistant không?
7. `UP=true` có chứng minh đúng chủ thiết bị không?
8. `UV=true` cho biết điều gì, và RP phải làm gì khi yêu cầu UV?
9. Dữ liệu sinh trắc thô có cần gửi đến RP trong WebAuthn không?
10. Synced passkey khác device-bound passkey ở đâu?
11. Vì sao synced passkey không phù hợp AAL3 theo NIST?
12. Vì sao signCount bằng 0 không tự chứng minh bị replay?
13. Phương thức chống phishing có tự bảo vệ session cookie bị trộm không?
14. Nếu kẻ xấu lấy cả khóa bảo mật và PIN, nguy cơ nào tăng?
15. Tại sao quy trình gắn credential mới là một mục tiêu tấn công quan trọng?
16. Khi mất điện thoại có passkey, chỉ cần xóa app có đủ không?
17. Khi nào cần thu hồi cả phiên/token sau sự cố?
18. Một QR dùng để xác thực bằng passkey có phải lúc nào cũng là bằng chứng chống phishing không?

**Gợi ý:** (1) tính mới/đúng dịch vụ/đúng người kích hoạt; (2) RP sinh ngẫu nhiên mới; (3) không; (4) origin gồm scheme/host/port, RP ID xác định phạm vi credential theo miền; (5) bảo vệ khóa và nguồn trang yêu cầu; (6) không; (7) không; (8) có kiểm tra người dùng cục bộ, RP phải xác minh cờ ký; (9) không; (10) có/không có cơ chế đồng bộ khóa; (11) không đáp ứng yêu cầu khóa không xuất được; (12) có credential đồng bộ không cung cấp counter tăng; (13) không; (14) người cầm khóa có thể vượt UV PIN; (15) có thể gắn khóa kẻ gian vào tài khoản; (16) không; (17) khi nghi có chiếm phiên/token, mất thiết bị hoặc thay credential nhạy cảm; (18) không, phụ thuộc giao thức/nguồn gốc và cách kiểm tra.

## 28. Kết luận

Ba khả năng bảo vệ cần được đánh giá **tách biệt**:

- **Chống phát lại:** WebAuthn dùng challenge ngẫu nhiên mới trong dữ liệu được ký, RP kiểm tra yêu cầu và chỉ chấp nhận một lần. Không lấy sign counter làm điều kiện duy nhất.
- **Chống lừa đảo giả mạo:** credential bị giới hạn bởi RP ID; RP xác minh origin, RP ID, chữ ký. Đây là lợi thế mật mã khác với việc nhập OTP thủ công trên một trang web.
- **Bảo vệ thiết bị bị đánh cắp:** cần **UV có hiệu lực** (PIN/sinh trắc hoặc cơ chế tương đương), bảo vệ khóa, bảo mật thiết bị/tài khoản đồng bộ, khả năng thu hồi credential và quy trình khôi phục đáng tin.

Tính chống phishing **không tự phòng ngừa** malware, cookie bị lấy, người dùng bị lừa duyệt hành động trên website thật hay helpdesk cấp lại passkey sai người. Một chương trình MFA đáng tin cậy phải kết hợp **nghi thức mật mã, thiết bị, phiên, quyền, vòng đời credential và recovery**.

## Tài liệu tham khảo chính thức

- [W3C – Web Authentication Level 3](https://www.w3.org/TR/webauthn-3/): thuật ngữ RP ID/origin, `clientDataJSON`, `authenticatorData`, `UP/UV`, `BE/BS`, `signCount` và quy trình xác minh assertion.
- [NIST SP 800-63B-4 – Authentication and Authenticator Management](https://pages.nist.gov/800-63-4/sp800-63b.html): chống phát lại, verifier-name binding, bảo vệ khóa và vòng đời authenticator.
- [NIST SP 800-63B-4 – Authentication Assurance Levels](https://pages.nist.gov/800-63-4/sp800-63b/aal/): yêu cầu AAL2/AAL3, UV, phishing resistance và non-exportable keys.
- [NIST SP 800-63B-4 – Authenticators](https://pages.nist.gov/800-63-4/sp800-63b/authenticators/): khóa xuất được/không xuất được, sinh trắc, bảo vệ khi mất thiết bị và đồng bộ.
- [FIDO Alliance – Passkeys](https://fidoalliance.org/passkeys/): phân biệt synced/device-bound passkeys, xác thực mật mã và xử lý sinh trắc tại thiết bị.
- [OWASP – Multifactor Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html): yếu tố MFA, bảo vệ thiết bị, khôi phục và thay đổi phương thức xác thực.
