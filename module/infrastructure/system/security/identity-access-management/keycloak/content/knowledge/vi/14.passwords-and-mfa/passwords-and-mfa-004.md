# WebAuthn cho xác thực đa yếu tố hoặc không mật khẩu

WebAuthn cho phép người dùng chứng minh quyền sử dụng một credential khóa công khai thông qua authenticator như khóa bảo mật, nền tảng trên thiết bị hoặc nhà cung cấp passkey. Keycloak có thể dùng cơ chế này làm yếu tố bổ sung sau mật khẩu, hoặc làm phương thức đăng nhập không cần mật khẩu.

Hai cách dùng đó không có cùng yêu cầu. Một lần chạm khóa chỉ chứng minh sự hiện diện không tự tương đương một lần xác minh người dùng bằng PIN hay sinh trắc học. Việc không nhập mật khẩu cũng chưa đủ để kết luận lần xác thực đáp ứng MFA. Cần đánh giá authenticator, User Verification, flow và những đường dự phòng còn được phép.

Bài này giải thích cơ chế, lựa chọn policy và cách triển khai WebAuthn trong Keycloak ở cấp hệ thống, áp dụng cho ứng dụng dùng OIDC hoặc SAML ở mọi nền tảng.

## 1. Vai trò của Keycloak và ứng dụng

Trong một lần đăng nhập thông thường:

```text
Ứng dụng → chuyển người dùng tới Keycloak
Keycloak → điều phối WebAuthn với browser và authenticator
Keycloak → phát kết quả OIDC hoặc SAML cho ứng dụng
```

Keycloak là Relying Party của WebAuthn. Đồng thời, với ứng dụng dùng OIDC, Keycloak là OpenID Provider. Cùng chữ “RP” có thể được dùng ở các giao thức khác nhau, nên luôn nêu rõ đang nói về quan hệ nào.

Ứng dụng dùng Keycloak không nhất thiết phải tự gọi API WebAuthn hay lưu khóa công khai của người dùng. Nó tiếp tục tích hợp giao thức đăng nhập đã chọn và kiểm tra kết quả xác thực, quyền và phiên của mình.

Keycloak công bố hỗ trợ WebAuthn và lưu ý kết quả còn phụ thuộc authenticator, browser và nền tảng người dùng. Xem [W3C Web Authentication trong Keycloak](https://www.keycloak.org/docs/latest/server_admin/#_webauthn).

## 2. Cơ chế khóa công khai thay cho secret dùng chung

Ở mức khái niệm, credential gồm một cặp khóa và dữ liệu nhận diện liên quan. Server giữ thông tin xác minh công khai; authenticator quản lý việc sử dụng khóa bí mật.

### Đăng ký credential

```mermaid
sequenceDiagram
    participant U as Người dùng đã được xác minh
    participant K as Keycloak
    participant B as Browser và nền tảng
    participant A as Authenticator
    K->>B: Yêu cầu đăng ký, challenge, RP và yêu cầu policy
    B->>A: Tạo credential cho RP
    A->>U: Yêu cầu đồng ý và UV nếu cần
    U->>A: Thao tác xác nhận hoặc xác minh cục bộ
    A-->>B: Dữ liệu credential và thông tin đăng ký
    B-->>K: Phản hồi đăng ký
    K->>K: Xác minh và gắn credential với đúng user
```

### Xác thực bằng credential đã đăng ký

Keycloak tạo challenge mới. Authenticator tạo phản hồi mật mã cho yêu cầu phù hợp; server kiểm tra phản hồi với khóa đã đăng ký cùng các điều kiện giao thức. Không gửi một mật khẩu tài khoản để server so khớp như cơ chế mật khẩu truyền thống.

Browser và server cùng tham gia bảo vệ phạm vi sử dụng credential. Challenge, origin, RP ID và các dữ kiện được xác minh giúp ràng buộc phản hồi với đúng ngữ cảnh. Xem [Web Authentication API](https://developer.mozilla.org/en-US/docs/Web/API/Web_Authentication_API).

Keycloak không nhận khóa bí mật để dùng đăng nhập thay người dùng. Tuy nhiên, không khẳng định mọi khóa đều “không bao giờ rời thiết bị vật lý”: passkey đồng bộ có mô hình khác credential gắn thiết bị.

## 3. User Presence và User Verification

| Khái niệm | Chứng minh điều gì? | Ví dụ |
|---|---|---|
| User Presence, UP | Có thao tác biểu thị người dùng hiện diện và tham gia | Chạm nút trên khóa |
| User Verification, UV | Authenticator thực hiện xác minh cục bộ người được phép dùng credential | PIN của authenticator, vân tay hoặc khuôn mặt theo khả năng thiết bị |

UP và UV là hai kết quả khác nhau trong WebAuthn. Chỉ có thao tác chạm không tự chứng minh đã nhập PIN hoặc dùng sinh trắc học. Xem [định nghĩa và cờ UP/UV trong WebAuthn Level 3](https://www.w3.org/TR/webauthn-3/).

PIN dùng để kích hoạt authenticator không phải mật khẩu của tài khoản Keycloak. Dữ liệu sinh trắc học được xử lý ở phía authenticator/nền tảng theo cơ chế hỗ trợ; Keycloak nhận kết quả giao thức, không nhận ảnh vân tay hay khuôn mặt để so khớp.

### Vì sao passwordless chưa chắc là MFA?

Một cơ chế mật mã chỉ chứng minh quyền sử dụng khóa có thể là một yếu tố. Khi việc sử dụng khóa yêu cầu thêm activation factor được xác minh, cơ chế có thể đáp ứng xác thực mật mã đa yếu tố theo chính sách tương ứng. NIST phân biệt rõ hai trường hợp này. Xem [Multi-Factor Cryptographic Authentication](https://pages.nist.gov/800-63-4/sp800-63b/authenticators/).

Vì vậy, cần kiểm tra policy yêu cầu UV và kết quả thực sự, thay vì suy luận MFA từ tên “passkey”, biểu tượng vân tay hoặc việc không xuất hiện ô mật khẩu.

Một authenticator cho phép nhiều người dùng chung PIN hay đăng ký nhiều khuôn mặt cũng cần được xem xét trong chính sách thiết bị. UV cho biết authenticator đã thực hiện cơ chế xác minh được hỗ trợ, không tự là quy trình xác minh danh tính pháp lý của người ngồi trước máy.

## 4. Ba trải nghiệm đăng nhập cần phân biệt

| Trải nghiệm | Người dùng cung cấp | Vai trò của WebAuthn |
|---|---|---|
| Mật khẩu và WebAuthn | Mật khẩu rồi credential WebAuthn | Yếu tố bổ sung |
| Passwordless có nhận diện user trước | Username hoặc bước nhận diện, rồi WebAuthn | Phương thức xác thực không dùng mật khẩu tài khoản |
| Loginless với credential có thể được tìm thấy | Chọn credential/account từ authenticator | Có thể không cần nhập username và mật khẩu |

Discoverable credential cho phép client/authenticator tìm credential phù hợp trong trải nghiệm không cung cấp danh sách credential theo user trước. Nó không có nghĩa công khai khóa bí mật hoặc cho mọi website liệt kê tài khoản.

Không dùng số màn hình để đếm số yếu tố. Một lần xác thực có thể dùng khóa cộng UV trong một hộp thoại; hai màn hình lại có thể chỉ là username rồi mật khẩu, chưa tạo thành MFA.

Với ứng dụng, cần thống nhất cách biểu diễn kết quả xác thực. Nếu dùng claim như ACR/AMR hoặc ngữ cảnh SAML, phải cấu hình và kiểm tra ý nghĩa thực tế. Không mặc định mọi bản Keycloak tự phát cùng một bộ claim cho mọi lần WebAuthn.

## 5. Passkey đồng bộ và credential gắn thiết bị

FIDO phân biệt passkey có thể đồng bộ giữa thiết bị và passkey gắn thiết bị. Với loại đồng bộ, nhà cung cấp passkey quản lý cơ chế bảo vệ và khả năng đưa credential sang các thiết bị được phép. Với loại gắn thiết bị, khóa bị giới hạn tại authenticator theo mô hình tương ứng. Xem [FIDO Alliance về passkeys](https://fidoalliance.org/passkeys/).

| Đặc tính cần đánh giá | Passkey đồng bộ | Credential gắn thiết bị |
|---|---|---|
| Dùng trên thiết bị mới | Phụ thuộc tài khoản và cơ chế đồng bộ của provider | Thường cần chính authenticator hoặc đăng ký credential khác |
| Khôi phục | Liên quan quy trình của provider đồng bộ | Liên quan credential dự phòng và quy trình của RP |
| Ranh giới tin cậy | Bao gồm cơ chế bảo vệ và khôi phục của provider | Bao gồm bảo vệ khóa tại thiết bị và quản lý thiết bị |
| Phù hợp chính sách nào | Cần đánh giá theo mức bảo đảm và trải nghiệm mục tiêu | Cần đánh giá yêu cầu kiểm soát thiết bị/khóa và khả năng dự phòng |

“Platform authenticator” và “khóa bảo mật rời” mô tả cách gắn/kết nối, không tự thay cho việc xác minh khóa có thể đồng bộ hay không. Tương tự, tên người dùng đặt cho credential không chứng minh mẫu thiết bị hoặc thuộc tính bảo vệ khóa.

Nếu tổ chức cần một lớp authenticator cụ thể, phải kiểm tra khả năng thực thi policy và dữ liệu được xác minh. Không chỉ hướng dẫn người dùng đặt nhãn “company-key” rồi coi là khóa được quản lý.

## 6. Các thành phần cấu hình trong Keycloak

Keycloak có phần policy và đường đăng ký/xác thực riêng cho cách dùng hai yếu tố và passwordless:

| Mục đích | Thành phần cần kiểm tra |
|---|---|
| WebAuthn làm yếu tố thứ hai | WebAuthn Policy, required action đăng ký WebAuthn, WebAuthn Authenticator trong flow |
| Passwordless/loginless | WebAuthn Passwordless Policy, required action đăng ký passwordless, execution hoặc trải nghiệm passkey tương ứng |

Policy quyết định yêu cầu đối với credential và thao tác; required action cho phép/đòi hỏi đăng ký; flow quyết định khi nào phương thức được thực thi. Bật một phần không tự hoàn tất hai phần còn lại. Xem [hướng dẫn WebAuthn và passwordless của Keycloak](https://www.keycloak.org/docs/latest/server_admin/).

Không mặc định một credential được đăng ký theo đường hai yếu tố sẽ tự được chuyển thành credential passwordless. Kiểm tra đúng loại credential đã lưu và đường authenticator đang sử dụng.

### Các câu hỏi khi chọn policy

| Trường quyết định | Câu hỏi kiến trúc |
|---|---|
| RP ID và tên RP | Credential thuộc phạm vi hostname nào, người dùng nhìn thấy tên gì? |
| User Verification Requirement | Có bắt buộc authenticator xác minh user không? |
| Discoverable Credential | Có cần trải nghiệm chọn tài khoản mà chưa nhập username không? |
| Authenticator Attachment | Có giới hạn cách sử dụng authenticator không? |
| Thuật toán chữ ký | Browser, authenticator và server có cùng hỗ trợ không? |
| Attestation và mẫu authenticator | Có cần xác minh một lớp thiết bị cụ thể không? |
| Timeout | Thời gian tương tác có phù hợp người dùng và thiết bị không? |

Chọn `preferred` không tương đương `required`. Nếu chính sách cần UV bắt buộc, phải diễn đạt thành yêu cầu bắt buộc và kiểm thử trường hợp authenticator không đáp ứng.

Không suy rộng việc đổi policy rằng mọi thuộc tính của credential đã đăng ký từ trước sẽ được tạo lại. Một số yêu cầu liên quan ceremony đăng ký; các yêu cầu lúc xác thực cần kiểm tra riêng trên credential hiện có.

## 7. RP ID, origin và hostname công khai

Giả sử nền tảng có:

```text
Ứng dụng:                 https://learn.example.com
Trang Keycloak công khai: https://sso.example.com
RP ID dự kiến:            sso.example.com
```

Trong kiến trúc này, thao tác WebAuthn thường xảy ra tại trang Keycloak, nên không lấy hostname của ứng dụng rồi thay vào RP ID theo thói quen.

RP ID là một định danh miền theo quy tắc WebAuthn, không phải URL đầy đủ. Các chuỗi sau không cùng loại:

```text
sso.example.com                         định danh miền
https://sso.example.com                 origin/URL tùy ngữ cảnh
https://sso.example.com/realms/employees URL có đường dẫn
```

Origin bao gồm scheme, host và port; browser và RP kiểm tra phạm vi tương ứng theo giao thức. Một public hostname ổn định giúp tránh việc đăng ký credential trên một miền rồi bất ngờ chuyển luồng xác thực sang miền khác.

### Khi có reverse proxy hoặc nhiều node

Các node cần cùng phục vụ đúng hostname công khai, policy và dữ liệu credential của realm. Không để một node sinh URL nội bộ hoặc nhận origin khác với thiết kế.

WebAuthn sử dụng secure context của browser; triển khai production cần HTTPS phù hợp. Ngoại lệ dành cho môi trường phát triển không phải cơ sở để vận hành qua một hostname HTTP tùy ý. Tham khảo [yêu cầu môi trường của Web Authentication API](https://developer.mozilla.org/en-US/docs/Web/API/Web_Authentication_API).

Nếu đổi miền, RP ID hoặc cách truy cập, lập kế hoạch chuyển đổi và đăng ký lại khi cần. Đổi một trường cấu hình không tự sửa phạm vi mà credential cũ đã được tạo cho nó.

## 8. Triển khai WebAuthn làm yếu tố thứ hai

Giả sử yêu cầu là mật khẩu cộng một phương thức WebAuthn cho nhóm quản trị.

Quy trình thiết kế nên bao gồm:

1. Chọn đối tượng bắt buộc và phạm vi client/realm liên quan.
2. Chuẩn bị WebAuthn Policy phù hợp với loại authenticator được phép.
3. Bật đường đăng ký và xác định khi nào yêu cầu người dùng đăng ký.
4. Đặt WebAuthn vào cấu trúc flow thực sự bảo đảm chính sách.
5. Xác nhận các phương án thay thế và recovery không làm yếu yêu cầu ngoài ý định.
6. Thử cả login mới, phiên SSO có sẵn và đường broker nếu được sử dụng.

Một cây ý tưởng:

```text
Xác thực chính                                REQUIRED
  phương thức chính phù hợp

Yếu tố bổ sung cho đối tượng áp dụng           REQUIRED hoặc CONDITIONAL
  điều kiện phạm vi nếu có
  WebAuthn Authenticator                      theo chính sách thiết kế
```

Cây này không phải cấu hình import. Requirement của các container và những nhánh khác phải được kiểm tra cùng nhau.

### Bẫy “chỉ hỏi nếu đã đăng ký”

Một conditional subflow có thể chỉ yêu cầu yếu tố thứ hai khi user đã có credential. Nếu người chưa đăng ký được bỏ qua, đây là MFA tự nguyện, chưa phải bắt buộc cho toàn nhóm.

Với đối tượng phải dùng MFA, cần đường enrollment được bảo vệ và hành vi rõ nếu chưa thể đăng ký. Một tài khoản có mật khẩu bị chiếm không nên được xem là đã chứng minh quyền sở hữu một authenticator cũ chỉ vì vừa đăng ký authenticator mới trong cùng phiên.

## 9. Triển khai passwordless và trải nghiệm passkey

Passwordless có thể bắt đầu từ một bước nhận diện username rồi mới yêu cầu WebAuthn. Loginless cần khả năng tìm/chọn credential tương ứng. Trong Keycloak, hai trải nghiệm này liên quan WebAuthn Passwordless Policy; cần kiểm tra UV và discoverable credential theo trường hợp sử dụng.

Các bản Keycloak có trải nghiệm passkey tích hợp với form mặc định, gồm conditional UI/autofill và cách mở hộp thoại chủ động. Khả năng hiển thị phụ thuộc browser và nền tảng; việc không thấy gợi ý autofill chưa chứng minh tài khoản không có credential.

Khi triển khai, ghi rõ:

```text
Người dùng đã được nhận diện trước chưa?
Có yêu cầu discoverable credential không?
UV có bắt buộc không?
Cách mở lựa chọn passkey thủ công là gì?
Nếu không có credential phù hợp, đường tiếp theo là gì?
Phương thức dự phòng có đáp ứng chính sách của client không?
```

Không mặc định “bật passkeys” có nghĩa mật khẩu đã bị vô hiệu hóa trên mọi đường. Một form vẫn có thể cung cấp mật khẩu, một client khác có flow riêng hoặc một đường cấp token khác chưa được thay đổi.

Nếu tổ chức muốn chuyển hẳn khỏi mật khẩu, cần kiểm kê login, reset, broker, required action, thiết bị cũ và hỗ trợ người dùng. Nếu chỉ muốn thêm lựa chọn passkey, mô tả đúng phạm vi để không tạo kỳ vọng rằng mọi phiên đều đã dùng phương thức chống phishing.

## 10. Attestation: xác minh thuộc tính authenticator, không chỉ một tên gọi

Attestation phục vụ việc cung cấp và kiểm tra thông tin liên quan authenticator tại lúc đăng ký. Có nhu cầu phổ thông không cần thu thập nhiều dữ kiện thiết bị; cũng có môi trường cần giới hạn loại authenticator được chấp nhận.

Nếu dùng allowlist mẫu thiết bị, cần hiểu dữ liệu như AAGUID và cách xác minh attestation. Một định danh tự có hoặc attestation không được tin cậy không tự chứng minh credential được tạo trên phần cứng đã được phê duyệt.

Quy trình chính sách phải làm rõ:

| Câu hỏi | Ý nghĩa |
|---|---|
| Cần thuộc tính gì? | Ví dụ yêu cầu lớp thiết bị phù hợp với chính sách tổ chức |
| Dữ liệu nào chứng minh? | Thông tin attestation có thể được xác minh |
| Tin cậy theo nguồn nào? | Chuỗi tin cậy và metadata được quản lý |
| Thiết bị không đáp ứng thì sao? | Từ chối hoặc chuyển hướng enrollment có chủ đích |
| Credential đã có xử lý thế nào? | Không giả định policy đăng ký mới tự đánh giá lại tất cả |

Không bật một yêu cầu attestation nghiêm ngặt mà chưa thử thiết bị mục tiêu. Một lỗi đăng ký hàng loạt có thể xuất phát từ việc authenticator/browser không cung cấp loại chứng minh được yêu cầu, không phải người dùng thao tác sai.

## 11. Bảo vệ enrollment, thêm credential và recovery

Đăng ký thêm một authenticator là hành động nhạy cảm: người kiểm soát phiên có thể cố gắn credential của họ vào tài khoản. Cần yêu cầu xác minh đủ mới và phù hợp trước khi cho thêm/xóa phương thức, đồng thời quan sát và thông báo các thay đổi quan trọng theo chính sách.

Một kế hoạch recovery nên được chuẩn bị trước khi bắt buộc WebAuthn:

- Đăng ký một phương án dự phòng phù hợp khi người dùng vẫn còn truy cập hợp lệ.
- Phân biệt hai credential độc lập với hai thiết bị chỉ cùng phụ thuộc một tài khoản đồng bộ.
- Có quy trình xác minh khi mất toàn bộ authenticator.
- Giới hạn và kiểm toán hành động hỗ trợ thay thế credential.
- Kiểm thử trường hợp recovery với tài khoản có quyền cao.

Recovery không nên trở thành đường dễ chiếm hơn phương thức chính. Chẳng hạn, một quy trình hỗ trợ chỉ dựa vào thông tin hồ sơ công khai có thể làm mất lợi ích của một flow đăng nhập mạnh.

### Xóa credential và kết thúc phiên là hai hành động

Xóa credential tại Keycloak ngăn nó được dùng theo trạng thái server tương ứng, nhưng không tự chứng minh các phiên và token đã cấp trước đó đều mất hiệu lực ngay. Logout lại không có nghĩa passkey đã bị xóa khỏi kho của người dùng.

Nếu nghi ngờ tài khoản bị chiếm và có authenticator lạ được thêm vào, việc chỉ đổi mật khẩu có thể chưa xử lý đủ. Cần rà soát credential, phiên, token và các thay đổi liên quan trong phạm vi sự cố.

Với passkey đồng bộ, phía người dùng và provider còn có trạng thái riêng. Keycloak quản lý việc chấp nhận credential tại RP; nó không mặc nhiên xóa mọi bản sao trong toàn bộ hệ sinh thái provider.

## 12. SSO, độ mới và kết quả ứng dụng chấp nhận

Sau khi đăng nhập bằng WebAuthn, Keycloak có thể tạo phiên SSO được dùng cho nhiều client. Một lần mở client tiếp theo có thể dùng lại phiên mà không thực hiện ceremony mới.

Nếu ứng dụng yêu cầu xác thực mạnh hoặc đủ mới cho một thao tác, cần chính sách step-up/độ mới và kiểm tra kết quả phù hợp. Việc token vừa được phát hành không tự chứng minh người dùng vừa dùng WebAuthn tại thời điểm đó.

Một bảng chính sách có thể phân biệt:

| Ngữ cảnh | Ví dụ yêu cầu |
|---|---|
| Đọc tài liệu thông thường | Dùng lại phiên còn hợp lệ theo chính sách chung |
| Thay credential hoặc recovery | Xác thực đủ mới, không chỉ phiên cũ chưa hết hạn |
| Xuất dữ liệu quản trị | Đạt mức bảo đảm và quyền tài nguyên được quy định |
| Đăng nhập qua IdP | Xác minh mức bảo đảm nguồn hoặc thực hiện bổ sung theo thiết kế |

Không lấy việc có khóa bảo mật đã đăng ký làm bằng chứng rằng lần SSO hiện tại đã dùng khóa đó. Phải phân biệt credential tồn tại, credential đã dùng và bằng chứng còn được chấp nhận.

## 13. Kiểm thử theo vòng đời, không chỉ một lần login thành công

Chuẩn bị realm/client thử nghiệm, các loại authenticator dự kiến và danh sách browser/nền tảng cụ thể. Ghi phiên bản, loại credential, policy và trạng thái phiên ban đầu.

| Ca kiểm thử | Điều cần xác nhận |
|---|---|
| Đăng ký thành công | Credential gắn đúng tài khoản và đúng loại trong Keycloak |
| Đăng ký bị hủy hoặc timeout | Không coi là hoàn thành hoặc tạo đường bỏ qua yêu cầu |
| Authenticator chỉ có UP khi UV bắt buộc | Không hoàn tất theo chính sách yêu cầu UV |
| Password + WebAuthn | Cả hai trách nhiệm của flow được đáp ứng |
| Passwordless có username | Không yêu cầu mật khẩu tài khoản trong đường đã chọn |
| Loginless | Discoverable credential và lựa chọn tài khoản hoạt động đúng |
| Không thấy conditional UI | Có đường chủ động phù hợp, không tự hạ chính sách |
| Khóa rời và authenticator nền tảng | Tương thích theo những loại được công bố hỗ trợ |
| Passkey đồng bộ trên thiết bị khác | Hành vi đúng chính sách đồng bộ và bảo đảm |
| Credential cũ sau đổi policy | Biết yêu cầu nào còn đáp ứng và yêu cầu nào cần enrollment lại |
| Có SSO từ phương thức khác | Không vượt qua yêu cầu riêng của client nhạy cảm |
| Xóa credential bị mất | Không thể dùng lại credential đó; trạng thái phiên được xử lý riêng |
| Đổi hostname/RP ID trong môi trường thử | Phát hiện ảnh hưởng trước khi thay miền công khai |
| Nhiều node | Policy, URL và dữ liệu xác thực nhất quán |
| Recovery và thêm credential mới | Không tạo đường chiếm tài khoản qua hỗ trợ/enrollment |

Đối với ứng dụng, kiểm tra token/assertion và quyền truy cập cuối cùng, không chỉ hộp thoại browser. Không ghi challenge response đầy đủ, token, PIN hay dữ liệu bí mật vào báo cáo dùng chung.

## 14. Chẩn đoán những lỗi phổ biến

| Triệu chứng | Hướng kiểm tra |
|---|---|
| Không xuất hiện WebAuthn | Flow/binding, loại credential, policy và hỗ trợ browser |
| Chỉ yêu cầu khi user đã đăng ký | Conditional subflow có đang dùng điều kiện user configured không? |
| Đăng ký được nhưng loginless không thấy | Có đúng loại passwordless và discoverable credential không? |
| Khóa chỉ chạm được nhưng bị từ chối | Policy có yêu cầu UV mà khóa chưa đáp ứng không? |
| Đăng ký lỗi sau đổi domain | RP ID, origin và hostname công khai có còn khớp không? |
| Một thiết bị hoạt động, thiết bị khác không | Nền tảng, provider, khả năng sync và cách mở UI |
| Không có gợi ý passkey autofill | Thử UI chủ động phù hợp; không suy credential đã bị xóa |
| Lỗi sau siết attestation | Khả năng cung cấp chứng minh và chuỗi tin cậy của thiết bị |
| Client quản trị không hỏi WebAuthn | Kiểm tra dùng lại SSO và mọi nhánh thành công |
| Xóa passkey nhưng API vẫn hoạt động | Phân biệt credential với session/token đã phát hành |

Một lỗi kiểu `NotAllowedError` của browser không tự cho biết người dùng chắc chắn thiếu credential. Hủy thao tác, timeout hoặc không đáp ứng điều kiện môi trường có thể cần được phân biệt bằng bằng chứng phù hợp. Tránh hướng dẫn người dùng xóa toàn bộ credential chỉ từ một tên lỗi chung.

## 15. Bài tập tình huống

Nền tảng bật passwordless cho nhóm quản trị. Policy để UV ở mức ưu tiên, flow còn một nhánh mật khẩu không có yếu tố bổ sung và credential dự phòng chưa được chuẩn bị. Một số người dùng chỉ chạm khóa mà không nhập PIN. Đội triển khai tuyên bố mọi phiên quản trị đã là MFA chống phishing.

Hãy phân tích các kết luận chưa có đủ bằng chứng.

Một lời giải phù hợp là passwordless không tự đồng nghĩa MFA; cần kiểm tra UV thực sự và chính sách authenticator. Một đường mật khẩu còn tồn tại cũng có thể tạo phiên không dùng WebAuthn. Việc chỉ thử tài khoản đã có credential chưa bao phủ enrollment và recovery.

Cần xác định mức bảo đảm yêu cầu, cấu hình UV/flow phù hợp, kiểm thử mọi đường thành công và chuẩn bị dự phòng trước khi áp dụng rộng. Cuối cùng, xác minh ứng dụng chỉ chấp nhận ngữ cảnh đáp ứng chính sách; không kết luận từ tên tính năng hay một biểu tượng khóa trên giao diện.