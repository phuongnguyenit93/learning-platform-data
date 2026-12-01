# Bật MFA hoặc passkey cùng đường khôi phục an toàn

Bật một bước OTP hoặc một nút đăng nhập bằng passkey chưa đủ để bảo vệ tài khoản. Hệ thống còn phải kiểm soát lần đăng ký đầu tiên, việc thêm hoặc xóa credential, đường đăng nhập thay thế và quy trình khi người dùng mất thiết bị. Nếu đường khôi phục chỉ cần một email hoặc một cuộc gọi không được xác minh, mức bảo vệ thực tế có thể thấp hơn nhiều so với màn hình đăng nhập chính.

Bài thực hành này thuộc chương **Thực hành tổng hợp** của nền tảng quản lý danh tính Keycloak. Bạn xây dựng một trong hai lộ trình: **mật khẩu kết hợp TOTP và recovery code**, hoặc **passkey với thiết bị dự phòng và quy trình khôi phục được kiểm soát**. Nội dung áp dụng cho mọi nền tảng ứng dụng, không phụ thuộc ngôn ngữ hoặc framework.

## 1. Phạm vi và sản phẩm cần hoàn thành

Sử dụng một realm thử nghiệm `auth-recovery-lab`, một ứng dụng OIDC `portal-lab` và dữ liệu tổng hợp. Có tài khoản quản trị ở phạm vi quản lý độc lập để sửa realm thử nghiệm nếu flow mới chặn toàn bộ tài khoản; không thử lần đầu trên tài khoản quản trị duy nhất.

Sau bài thực hành, bạn cần bàn giao:

1. Chính sách nêu rõ phương thức đăng nhập được chấp nhận và đường khôi phục tương ứng.
2. Một authentication flow được đặt tên, có sơ đồ và các nhánh từ chối rõ ràng.
3. Tài khoản đã đăng ký credential, credential dự phòng và nơi giữ bí mật khôi phục an toàn.
4. Kết quả kiểm thử thành công, thất bại, mất thiết bị, dùng lại mã và đăng ký lại.
5. Runbook xác minh người yêu cầu khôi phục, xử lý phiên và ghi nhận bằng chứng.

Lộ trình A là bài chính vì thể hiện đầy đủ việc chọn phương thức thứ hai và recovery code. Lộ trình B là lựa chọn thay thế sử dụng passkey. Không trộn hai flow một cách ngẫu nhiên; mỗi cấu hình cần có chính sách và bộ kiểm thử riêng.

## 2. Chọn chính sách trước khi chỉnh flow

### 2.1. Những phương thức này bảo vệ khác nhau

| Phương thức | Cách sử dụng trong bài | Điểm cần hiểu |
| --- | --- | --- |
| Mật khẩu + TOTP | Đăng nhập bình thường ở lộ trình A | TOTP không tự chống được việc bị lừa nhập mã vào trang giả |
| Mật khẩu + recovery code | Dự phòng khi mất thiết bị TOTP | Mã là bí mật có thể bị sao chép, cần giữ và giới hạn sử dụng |
| Passkey có User Verification | Đăng nhập ở lộ trình B | Cần cấu hình RP và xác minh người dùng đúng; không đồng nhất một lần chạm với xác minh người dùng |
| Passkey thứ hai | Dự phòng ở lộ trình B | Cần xem hai credential có cùng phụ thuộc vào một thiết bị hoặc tài khoản đồng bộ không |
| Khôi phục có hỗ trợ | Khi mất mọi phương thức tự phục vụ | Phải chứng minh quyền sở hữu tài khoản trước khi thay credential |

TOTP dùng một bí mật chung và yếu tố thời gian để tạo mã. Đồng hồ và cửa sổ chấp nhận ảnh hưởng tới tính khả dụng và khả năng bị lợi dụng; không tăng cửa sổ tùy tiện để chữa lỗi thiết bị lệch giờ. Nguyên lý được mô tả trong [RFC 6238](https://www.rfc-editor.org/rfc/rfc6238.html).

Passkey dùng credential khóa công khai được ràng buộc với relying party. **User Presence** thường thể hiện sự tương tác của người dùng, còn **User Verification** yêu cầu thiết bị xác minh người dùng, chẳng hạn PIN cục bộ hoặc sinh trắc học. Cơ chế và các khái niệm này được định nghĩa trong [WebAuthn](https://www.w3.org/TR/webauthn-3/).

Không kết luận mọi passkey tự động đáp ứng mọi mức bảo đảm của tổ chức. Cần xét cách đăng ký, yêu cầu xác minh, loại thiết bị, khả năng đồng bộ và đường khôi phục. Bài chọn User Verification bắt buộc cho lộ trình passkey.

### 2.2. Bất biến an toàn của bài

- Tài khoản thuộc phạm vi bảo vệ không vào được ứng dụng chỉ bằng mật khẩu.
- Người chưa có credential không được âm thầm bỏ qua bước bảo vệ để vào ứng dụng.
- Recovery code không được dùng như một mã độc lập để bỏ qua toàn bộ bước đăng nhập ở lộ trình A.
- Mã đã sử dụng hoặc bộ mã đã bị thay thế không tạo được một lần khôi phục mới.
- Không thể thêm credential của kẻ tấn công chỉ từ một phiên yếu hoặc một yêu cầu hỗ trợ chưa được xác minh.
- Sau mất thiết bị, credential bị mất được xử lý và việc đăng nhập mới được kiểm chứng.
- Báo cáo kiểm thử không chứa bí mật TOTP, QR đăng ký, mã khôi phục hoặc token thật.

Các bất biến này cần được kiểm tra ở cả luồng đăng nhập và quản lý credential. Authentication flow không tự bảo đảm toàn bộ chính sách của Account Console, reset credentials hoặc quy trình hỗ trợ.

## 3. Chuẩn bị môi trường trước khi đăng ký credential

### 3.1. Xác định phiên bản và khả năng thực tế

Ghi lại phiên bản Keycloak, trạng thái tính năng passkeys/recovery codes, tên required action có sẵn và các loại authenticator trong giao diện. Mặc định và vị trí tùy chọn có thể thay đổi giữa các bản phát hành. Đối chiếu [danh sách tính năng Keycloak](https://www.keycloak.org/server/features) với đúng phiên bản bạn triển khai trước khi bật hoặc build lại hệ thống.

Không đưa một tính năng chưa phù hợp với chính sách vận hành vào môi trường thật chỉ để hoàn thành bài. Nếu bản đang dùng thiếu recovery code, chọn đường khôi phục có hỗ trợ hoặc dùng phiên bản thử nghiệm phù hợp; ghi rõ giới hạn trong bài làm.

### 3.2. Dùng địa chỉ truy cập ổn định

Với passkey, dùng hostname HTTPS ổn định, ví dụ:

```text
https://sso.example.test
```

Tên miền ví dụ cần được thay bằng tên thử nghiệm có DNS và chứng thư phù hợp của bạn. Không dùng chứng thư lỗi rồi yêu cầu người học bỏ qua cảnh báo. Các ngoại lệ dành cho môi trường localhost không thay thế một thiết kế HTTPS khi triển khai thật.

Ghi rõ RP ID dự kiến, chẳng hạn `sso.example.test`. RP ID là tên miền, không phải URL có scheme, port hoặc đường dẫn. Việc thay hostname hoặc RP ID sau khi đăng ký cần kế hoạch kiểm tra khả năng tiếp tục dùng credential và phương án chuyển đổi.

### 3.3. Chuẩn bị tài khoản và phương tiện

| Tài khoản | Mục đích |
| --- | --- |
| `mfa-user` | Có mật khẩu, sẽ đăng ký TOTP và recovery code |
| `not-enrolled` | Có mật khẩu nhưng chưa có yếu tố thứ hai; dùng kiểm thử từ chối |
| `passkey-user` | Có hai passkey trong lộ trình B |
| `recovery-subject` | Dùng diễn tập quy trình mất mọi phương thức |

Chuẩn bị ứng dụng TOTP, trình duyệt và thiết bị WebAuthn nếu chọn passkey. Dùng một hồ sơ trình duyệt riêng cho thử nghiệm để nhận biết rõ phiên SSO. Không chia sẻ cùng một bí mật TOTP giữa các tài khoản.

Mọi phương thức khôi phục cần được chuẩn bị **trước** khi giả lập mất thiết bị. Không xóa credential cuối cùng rồi mới bắt đầu tìm cách đăng nhập lại.

## 4. Đăng ký ban đầu là một phần của ranh giới tin cậy

Một người đang giữ mật khẩu bị đánh cắp không được trở thành chủ sở hữu hợp lệ chỉ vì họ là người đầu tiên quét QR hoặc đăng ký passkey. Trong bài, tài khoản thử nghiệm và thông tin bootstrap được cấp trực tiếp trong môi trường kiểm soát; không sử dụng tài khoản đã có dữ liệu thật.

Trước khi bật flow bắt buộc cho cả realm:

1. Bật required action cần dùng trong Authentication → Required Actions.
2. Gán hành động đăng ký cho tài khoản thử nghiệm đã được xác nhận.
3. Cho tài khoản hoàn tất đăng ký trong giai đoạn bootstrap có kiểm soát.
4. Kiểm tra credential đã có và phương án dự phòng đã được lưu.
5. Kết thúc các phiên bootstrap rồi mới chuyển sang flow bảo vệ và chạy nghiệm thu.

Lộ trình A dùng **Configure OTP** và **Recovery Authentication Codes** nếu có. Lộ trình B dùng **WebAuthn Register Passwordless**. Việc một required action ở trạng thái Enabled chỉ cho biết nó khả dụng; nó chưa chứng minh mọi người dùng đã đăng ký hoặc flow đã thực thi yêu cầu đó.

Với người dùng mới sau khi chính sách có hiệu lực, thiết kế riêng bước onboarding được xác minh. Tài khoản chưa đăng ký phải ở trạng thái không vào được ứng dụng nhạy cảm cho tới khi hoàn tất. Không mở một đường đăng nhập yếu chung cho mọi người chỉ để giải quyết onboarding.

## 5. Lộ trình A: TOTP cùng recovery code

### 5.1. Cấu hình OTP policy

Trong Authentication → Policies → OTP Policy, chọn TOTP và ghi lại các thông số đã áp dụng. Một cấu hình thử nghiệm phổ biến có sáu chữ số và chu kỳ 30 giây; lựa chọn thuật toán phải tương thích với ứng dụng TOTP được dùng. Đây là cấu hình của bài, không phải một cam kết rằng mọi ứng dụng đều hỗ trợ mọi lựa chọn.

Giữ cửa sổ chấp nhận ở mức cần thiết, đồng bộ thời gian máy chủ và điện thoại. Khi đăng nhập thất bại, kiểm tra đồng hồ, tài khoản và credential trước khi thay chính sách toàn realm.

Dùng required action Configure OTP để đăng ký cho `mfa-user`. Quét QR tại máy cá nhân được kiểm soát, nhập mã xác nhận và đặt nhãn credential đủ để người dùng phân biệt thiết bị.

Không đưa QR hoặc chuỗi bí mật vào ảnh chụp bàn giao. QR đăng ký chứa dữ liệu có thể tạo lại bộ sinh mã; giữ được ảnh QR có thể có tác dụng tương tự giữ thiết bị TOTP đã sao chép bí mật.

### 5.2. Tạo bộ recovery code

Bật required action Recovery Authentication Codes theo khả năng của phiên bản, rồi cho `mfa-user` tạo mã trong giai đoạn đăng ký được kiểm soát.

Keycloak dùng các recovery code một lần theo thứ tự yêu cầu của hệ thống và có authenticator **Recovery Authentication Code Form** để dùng như phương thức thứ hai. Người dùng cần lưu bộ mã an toàn trước khi kết thúc đăng ký. Cách hoạt động được mô tả trong [tài liệu recovery code của Keycloak](https://raw.githubusercontent.com/keycloak/keycloak/main/docs/documentation/server_admin/topics/authentication/recovery-codes.adoc).

Với bài thực hành, chọn một nơi giữ mã không mất cùng điện thoại TOTP, chẳng hạn bản in trong nơi lưu trữ được kiểm soát hoặc kho bí mật cá nhân phù hợp. Không gửi bộ mã qua chat hỗ trợ, không đặt trong issue và không chụp ảnh vào một thư mục chia sẻ.

Nếu mật khẩu, TOTP và toàn bộ recovery code đều phụ thuộc cùng một tài khoản đồng bộ, việc mất hoặc bị chiếm tài khoản đó có thể ảnh hưởng cả ba. Đánh giá phụ thuộc chung thay vì chỉ đếm số credential.

### 5.3. Tạo flow bắt buộc, có nhánh từ chối

Sao chép Browser flow thành `lab-mfa-browser`. Bài yêu cầu một lần xác thực tương tác mới cho mỗi ca nghiệm thu, nên loại bỏ hoặc vô hiệu các đường ở flow thử nghiệm có thể hoàn tất bằng Cookie, Kerberos hoặc IdP bên ngoài. Không sửa flow gốc của một realm thật.

Ở nhánh forms, giữ Username Password Form bắt buộc rồi cấu hình hai subflow như sau:

```text
lab-mfa-browser
└── forms
    ├── Username Password Form                     REQUIRED
    ├── lab-second-factor                          CONDITIONAL
    │   ├── Condition - User Configured             REQUIRED
    │   ├── OTP Form                               ALTERNATIVE
    │   └── Recovery Authentication Code Form       ALTERNATIVE
    └── lab-deny-without-second-factor              CONDITIONAL
        ├── Condition - sub-flow executed           REQUIRED
        │   ├── Flow name: lab-second-factor
        │   └── Check result: not-executed
        └── Deny Access                            REQUIRED
```

Sơ đồ tập trung vào nhánh tương tác; khi dựng bản sao, kiểm tra requirement của cả các flow cha để không có nhánh khác hoàn tất trước nó. Tên flow trong condition phải tham chiếu đúng subflow đã tạo.

Trong lộ trình này, không bật passkey trên biểu mẫu mật khẩu và không giữ condition bỏ qua yếu tố thứ hai khi đã dùng passkey. Mục tiêu A là mật khẩu cộng TOTP hoặc recovery code. Để thử passkey, dùng lộ trình B riêng.

Điểm dễ sai là chỉ dùng Condition - User Configured: nếu người dùng chưa có phương thức thứ hai, subflow có thể bị bỏ qua. Nhánh Deny Access phía sau chặn tình huống đó. Mẫu điều kiện và từ chối khi chưa thực hiện 2FA có trong [tài liệu conditional flow của Keycloak](https://raw.githubusercontent.com/keycloak/keycloak/main/docs/documentation/server_admin/topics/authentication/conditions.adoc).

Không đánh dấu OTP Form là Required rồi đặt recovery code cạnh nó dưới dạng Alternative và kỳ vọng người dùng được chọn. Requirement quyết định cấu trúc thực thi; thay một nhãn có thể biến “một trong hai phương thức” thành “phải làm OTP” hoặc thành một nhánh bị bỏ qua.

Nếu phiên bản không có condition dùng trong sơ đồ, không giả định flow rút gọn vẫn tương đương. Chọn mẫu bắt buộc phù hợp với phiên bản và chứng minh ca `not-enrolled` bị chặn; ghi rõ khác biệt cấu hình.

### 5.4. Áp dụng flow sau khi đăng ký xong

Trong Authentication → Bindings, chọn Browser Flow tương ứng cho realm thử nghiệm, hoặc dùng flow override của client nếu phạm vi bài được giới hạn ở client. Nếu dùng override, lập danh sách client khác vẫn có thể đăng nhập và quản lý credential; không coi bảo vệ một client là bảo vệ toàn realm.

Đối với bài đầy đủ, các đường tương tác được phép quản lý credential cũng phải chịu chính sách phù hợp. Kiểm tra các override hiện có, Account Console, reset credentials và IdP liên kết. Giữ quyền quản lý realm thử nghiệm từ phạm vi quản trị độc lập để có thể khôi phục cấu hình khi cần.

Chấm dứt phiên từ giai đoạn bootstrap. Đăng nhập mới bằng `mfa-user` phải yêu cầu mật khẩu và một phương thức thứ hai. `not-enrolled` phải bị chặn trước khi ứng dụng nhận được phiên đăng nhập hợp lệ.

## 6. Diễn tập mất điện thoại ở lộ trình A

Không xóa credential TOTP ngay từ đầu. Giả lập điện thoại không sử dụng được trong khi credential vẫn tồn tại ở Keycloak.

1. Mở giao dịch đăng nhập mới và nhập mật khẩu đúng.
2. Ở bước thứ hai, chọn phương thức khác nếu giao diện đang hiển thị TOTP.
3. Chọn recovery code và nhập đúng mã mà Keycloak đang yêu cầu.
4. Xác nhận đăng nhập hoàn tất; chỉ lưu kết quả, không lưu giá trị mã.
5. Kết thúc phiên, bắt đầu giao dịch mới và thử lại chính mã vừa sử dụng.
6. Xác nhận mã đó không tạo được lần đăng nhập thành công thứ hai.

Sau khi vào tài khoản bằng đường dự phòng đã hợp lệ:

- Đăng ký thiết bị hoặc bí mật TOTP thay thế theo quy trình quản lý credential được bảo vệ.
- Kiểm chứng thiết bị mới hoạt động trước khi loại bỏ credential không còn dùng được, trừ khi credential cũ phải bị vô hiệu ngay vì nghi lộ.
- Xóa hoặc vô hiệu credential của thiết bị mất theo khả năng hệ thống.
- Tạo lại recovery code nếu chính sách yêu cầu và kiểm tra bộ cũ không tiếp tục dùng được.
- Xử lý phiên và thông báo cho chủ tài khoản theo mức độ nghi ngờ mất quyền kiểm soát.

Mất thiết bị và nghi bị đánh cắp thiết bị là hai ngữ cảnh khác nhau. Khi có khả năng credential bị lộ, ưu tiên khống chế truy cập; có thể phải chấp nhận khóa tài khoản tạm thời trong khi xác minh và đăng ký lại.

Không để một người chỉ biết mật khẩu tự chuyển sang “đăng ký OTP mới” mà chưa hoàn tất recovery code hoặc xác minh hỗ trợ. Đường đó sẽ làm mất giá trị của yếu tố thứ hai.

## 7. Lộ trình B: passkey và phương thức dự phòng

### 7.1. Chọn dạng passkey và yêu cầu thiết bị

Lộ trình B sử dụng credential WebAuthn passwordless có User Verification bắt buộc. Chuẩn bị ít nhất hai phương tiện có thể sử dụng độc lập, ví dụ một passkey trên thiết bị chính và một khóa bảo mật tương thích được giữ riêng.

Hai thiết bị hiển thị cùng passkey đồng bộ không nhất thiết là hai credential độc lập ở phía Keycloak. Chúng có thể phụ thuộc cùng tài khoản đồng bộ hoặc cùng credential. Với tài khoản nhạy cảm, cần thiết kế mức độc lập theo chính sách của tổ chức.

Trong WebAuthn Passwordless Policy, ghi rõ:

| Tùy chọn | Lựa chọn của bài |
| --- | --- |
| Relying Party ID | Tên miền ổn định đã xác định |
| User Verification Requirement | Required |
| Discoverable Credential | Required cho bài passkey có khả năng khám phá credential |
| Signature Algorithms | Tập thuật toán được thiết bị mục tiêu và phiên bản hỗ trợ |
| Authenticator Attachment | Chọn theo nhu cầu; không ép platform nếu cần cả khóa rời |
| Attestation | Chính sách thử nghiệm đã quyết định; không coi dữ liệu tùy ý là bằng chứng thiết bị được tin cậy |

Không mở rộng RP ID hoặc giảm yêu cầu xác minh chỉ để làm một thiết bị không tương thích hoạt động. Kiểm tra khả năng thiết bị và trình duyệt bằng tài khoản thử nghiệm trước khi áp dụng rộng.

### 7.2. Đăng ký hai credential passwordless

Bật required action WebAuthn Register Passwordless, rồi cho `passkey-user` đăng ký trong giai đoạn bootstrap đã xác minh. Đặt nhãn phân biệt credential chính và dự phòng.

Thử riêng từng credential bằng giao dịch mới. Đăng ký thành công trên thiết bị thứ hai chưa đủ; cần chứng minh người dùng có thể đăng nhập bằng nó khi thiết bị chính không có mặt.

Keycloak cung cấp đăng ký và đăng nhập passkey thông qua các biến thể WebAuthn passwordless; các bản hỗ trợ giao diện passkey tích hợp còn có tùy chọn hiển thị phù hợp với trình duyệt. Tham khảo [tài liệu passkey của Keycloak](https://raw.githubusercontent.com/keycloak/keycloak/main/docs/documentation/server_admin/topics/authentication/passkeys.adoc).

Không nhầm WebAuthn Register dùng cho phương thức thứ hai với WebAuthn Register Passwordless của lộ trình này. Credential phải phù hợp với authenticator và policy đang dùng.

### 7.3. Dựng flow passwordless rõ ràng cho bài

Để tránh nhầm giữa giao diện “có nút passkey” và chính sách bắt buộc, bài B dùng một flow thử nghiệm chỉ có các execution tương tác cần thiết:

```text
lab-passkey-browser
├── Username Form                                  REQUIRED
└── WebAuthn Passwordless Authenticator             REQUIRED
```

Đây là biến thể nhận diện người dùng bằng username trước rồi xác thực bằng passkey. Không có bước Password Form và không có nhánh recovery code đứng độc lập ngang hàng với toàn bộ flow. Không thêm Cookie hoặc IdP vào bài trước khi kiểm chứng chúng không làm thay đổi bảo đảm mong muốn.

Áp dụng flow này sau khi đã đăng ký credential và chuẩn bị đường quản trị độc lập. Mật khẩu đúng nhưng không có passkey không được hoàn tất đăng nhập vào ứng dụng theo chính sách B.

Nếu sử dụng giao diện passkey tích hợp trong Browser flow thay vì flow tối giản trên, đánh giá từng đường fallback. Keycloak có thể bỏ qua subflow 2FA sau một lần đăng nhập bằng passkey tùy cấu hình. Cần quyết định rõ passkey đáp ứng chính sách ở đâu, thay vì nhìn số lần xuất hiện biểu mẫu để kết luận đủ hay thiếu yếu tố.

Tùy chọn gợi ý hoặc tự mở hộp thoại passkey chủ yếu ảnh hưởng trải nghiệm. Một hộp thoại tự xuất hiện không chứng minh người dùng không thể đi theo đường mật khẩu yếu khác.

### 7.4. Khôi phục khi mất passkey chính

Đăng nhập bằng credential dự phòng, kiểm tra lại danh tính và đăng ký credential thay thế theo quy trình đã bảo vệ. Sau đó xóa credential bị mất tại Keycloak và xác minh credential đó không thể tạo phiên đăng nhập mới.

Xóa credential phía Keycloak không nhất thiết xóa bản sao hiển thị trên thiết bị hoặc nhà cung cấp đồng bộ. Người dùng có thể còn nhìn thấy một mục passkey cũ nhưng hệ thống phải từ chối nó. Ngược lại, chỉ xóa passkey khỏi một thiết bị chưa chứng minh Keycloak đã vô hiệu credential tương ứng.

Nếu mất mọi passkey, chuyển sang khôi phục có hỗ trợ. Không tự thêm một nút “gửi email để bỏ qua passkey” vào cùng flow. Nếu sản phẩm chấp nhận mật khẩu cộng recovery code làm fallback, đó là một chính sách có mức bảo vệ khác và phải được công bố, kiểm thử và giới hạn phù hợp; không gọi toàn bộ hệ thống là chỉ có đường chống phishing.

## 8. Bảo vệ thao tác thêm, xóa và thay credential

Credential mới quyết định ai có thể đăng nhập trong tương lai. Vì vậy, thao tác quản lý credential cần được bảo vệ tương xứng với đăng nhập:

- Yêu cầu xác thực lại gần thời điểm thao tác bằng phương thức được chấp nhận.
- Không cho phép một phiên yếu từ bootstrap hoặc phiên cũ không đủ bảo đảm tự thêm credential mạnh của kẻ khác.
- Không âm thầm xóa phương thức cuối cùng mà không có quy trình chuyển trạng thái rõ ràng.
- Thông báo thay đổi qua kênh đã đăng ký và lưu sự kiện quản trị hoặc người dùng cần thiết.
- Kiểm tra Account Console, required actions được ứng dụng gọi và đường Admin API liên quan.

Cần xác minh khả năng thực thi ở phiên bản triển khai. Nếu cấu hình dựng sẵn chưa ràng buộc đủ chính sách, phải bổ sung kiểm soát ở cổng quản lý tài khoản hoặc quy trình được thiết kế riêng; không đánh dấu đạt chỉ vì flow đăng nhập chính đã mạnh.

Trong bài, tạo riêng một ca có phiên trước khi bật MFA, rồi thử dùng phiên đó thêm passkey hoặc thay OTP. Nếu phiên vẫn được chấp nhận mà không có xác minh cần thiết, ghi nhận khoảng trống và xử lý trước khi coi chính sách hoàn tất.

Việc tắt liên kết “forgot password” trong theme không vô hiệu endpoint phía máy chủ. Với realm thử nghiệm chưa thiết kế reset credentials an toàn, tắt khả năng đó ở cấu hình phù hợp. Khi bật lại, phải kiểm thử toàn bộ flow reset, đặc biệt các execution có thể xóa OTP hoặc thay credential chỉ dựa trên email.

## 9. Khôi phục có hỗ trợ khi mất mọi phương thức

### 9.1. Không đồng nhất liên hệ được với sở hữu tài khoản

Một người biết email, số điện thoại, tên công ty hoặc thông tin hồ sơ có thể chưa phải chủ tài khoản. Các thông tin dễ tra cứu không đủ để cho phép xóa MFA.

Tùy loại tài khoản, thiết kế một quy trình xác minh phù hợp: kênh đã xác thực độc lập, hồ sơ cấp tài khoản đã được kiểm tra, người chịu trách nhiệm trong tổ chức hoặc quy trình trực tiếp được phê duyệt. Tài khoản quản trị và tài khoản có quyền nhạy cảm cần tiêu chí chặt hơn tài khoản học tập thông thường.

Không yêu cầu người dùng đọc recovery code hoặc OTP cho nhân viên hỗ trợ. Nếu người dùng còn mã hợp lệ, họ phải nhập trực tiếp tại giao diện xác thực đáng tin cậy.

### 9.2. Runbook mẫu

```text
1. Tạo yêu cầu khôi phục có mã theo dõi.
2. Xác định loại tài khoản, quyền nhạy cảm và tín hiệu nghi bị chiếm quyền.
3. Xác minh người yêu cầu bằng quy trình độc lập đã được chấp nhận.
4. Nếu chưa đủ bằng chứng: giữ trạng thái chặn và chuyển cấp xử lý.
5. Nếu nghi bị chiếm quyền: thực hiện biện pháp khống chế phù hợp.
6. Phê duyệt thao tác thay credential trong phạm vi đã xác minh.
7. Cấp đường đăng ký lại có giới hạn mục đích và thời gian.
8. Người dùng đăng ký credential mới và phương thức dự phòng.
9. Vô hiệu credential cũ cần loại bỏ; xử lý phiên và bí mật liên quan.
10. Kiểm thử đăng nhập mới, xác nhận phương thức cũ không dùng được.
11. Thông báo chủ tài khoản, lưu bằng chứng đã che và đóng yêu cầu.
```

“Cấp đường đăng ký lại” không có nghĩa mở đăng nhập bằng mật khẩu cho toàn realm. Nếu dùng liên kết hành động, giới hạn người nhận, mục đích, thời gian tồn tại và cách phân phối theo khả năng nền tảng; xác minh đường đó không trở thành một phiên truy cập nghiệp vụ ngoài ý muốn.

Một số yêu cầu cần người phê duyệt độc lập hoặc thời gian chờ theo chính sách tổ chức. Keycloak không tự hoàn thành việc xác minh con người trong quy trình hỗ trợ chỉ vì quản trị viên có nút xóa credential.

### 9.3. Quyền của nhân viên hỗ trợ

Cấp quyền quản trị tối thiểu cần thiết để thực hiện phần việc được phép. Không cấp toàn quyền realm cho mọi người xử lý yêu cầu khôi phục.

Ghi nhận ai xác minh, ai phê duyệt, ai thực hiện, credential nào bị loại bỏ và kết quả kiểm tra. Nhật ký không chứa bí mật mới hoặc toàn bộ mã khôi phục. Với tài khoản đặc quyền, tách việc xác minh và việc thực hiện nếu chính sách yêu cầu.

## 10. Xử lý phiên và token sau thay credential

Xóa OTP hoặc passkey thường không đồng nghĩa mọi phiên ứng dụng đã chấm dứt ngay. Phân biệt:

| Đối tượng | Việc cần kiểm chứng |
| --- | --- |
| Phiên SSO Keycloak | Có bị chấm dứt theo thao tác đã chọn không? |
| Phiên ở ứng dụng | Ứng dụng nhận và xử lý logout hoặc tín hiệu phù hợp ra sao? |
| Refresh token | Có tiếp tục đổi lấy token mới được không? |
| Access token đã phát hành | API xác minh cục bộ còn chấp nhận tới thời điểm nào? |
| Phiên offline nếu có | Có được xử lý riêng theo phạm vi sự cố không? |

Với nghi ngờ chiếm tài khoản, lập kế hoạch xử lý từng loại. API chỉ xác minh JWT cục bộ có thể tiếp tục chấp nhận access token chưa hết hạn nếu không có cơ chế bổ sung. Không viết trong runbook rằng “xóa passkey là thu hồi mọi truy cập tức thì” khi chưa đo được hành vi thực tế.

Trong bài, kiểm tra ít nhất một phiên trước thay đổi, một lần refresh và một giao dịch đăng nhập mới sau thay đổi. Ghi rõ điều gì bị chặn ngay và điều gì còn chịu giới hạn thời gian của thiết kế token.

## 11. Ma trận kiểm thử bắt buộc

Dùng giao dịch tương tác mới cho các ca kiểm tra credential. Đảm bảo phiên SSO trước đó không làm ca thử vượt qua mà không sử dụng phương thức bạn muốn kiểm tra.

| Mã | Tình huống | Kết quả bắt buộc |
| --- | --- | --- |
| A01 | Mật khẩu đúng + TOTP đúng | Đăng nhập thành công ở lộ trình A |
| A02 | Mật khẩu đúng + TOTP sai | Không hoàn tất đăng nhập |
| A03 | Chỉ mật khẩu đúng, không hoàn tất bước hai | Không vào ứng dụng |
| A04 | `not-enrolled` chỉ có mật khẩu | Bị chặn khỏi ứng dụng bảo vệ |
| A05 | Mật khẩu đúng + recovery code hợp lệ | Đăng nhập được theo đường dự phòng A |
| A06 | Dùng lại recovery code đã tiêu thụ trong giao dịch mới | Bị từ chối |
| A07 | Chỉ có recovery code, thiếu mật khẩu hợp lệ | Không hoàn tất đăng nhập A |
| A08 | Tạo bộ mã mới, thử bộ cũ | Bộ cũ không được dùng để khôi phục |
| A09 | Đăng ký TOTP mới và loại bỏ credential cũ | Credential mới dùng được; credential cũ không tạo đăng nhập mới |
| B01 | Passkey chính với xác minh người dùng đúng | Đăng nhập thành công B |
| B02 | Passkey dự phòng khi thiết bị chính vắng mặt | Đăng nhập thành công B |
| B03 | Chỉ mật khẩu đúng trong flow passkey của bài | Không hoàn tất đăng nhập |
| B04 | Hủy hoặc không hoàn thành xác minh trên thiết bị | Không hoàn tất đăng nhập |
| B05 | Credential passkey đã bị xóa ở Keycloak | Không tạo được đăng nhập mới |
| R01 | Yêu cầu hỗ trợ chưa đủ bằng chứng | Không xóa hoặc thay credential |
| R02 | Phiên yếu hoặc cũ muốn thêm credential | Không vượt qua yêu cầu xác minh đã đặt |
| R03 | Reset mật khẩu qua đường được bật | Không tự bỏ yêu cầu yếu tố bảo vệ còn lại |
| R04 | Nhiều yêu cầu sai theo phạm vi thử nghiệm | Có kiểm soát tốc độ và tín hiệu giám sát theo chính sách |
| R05 | Sau khôi phục hoàn tất | Đăng nhập mới đúng, credential cũ bị xử lý và phiên được kiểm tra |

A08 là tiêu chí nghiệm thu quan trọng của đường tạo lại mã. Nếu phiên bản hoặc cách cấu hình chưa đạt, không phát hành quy trình cho người dùng; điều chỉnh hoặc chọn phương án khôi phục khác.

A09 phải phân biệt credential nếu thiết bị cũ và mới vô tình dùng chung bí mật được sao chép. Trong trường hợp đó, việc đổi điện thoại không tạo bí mật mới và chưa đáp ứng mục tiêu loại bỏ bản sao cũ.

Với R04, kiểm tra khả năng giới hạn của brute force detection và lớp proxy thực tế. Không mặc định một cơ chế duy nhất bao phủ mọi kiểu xác thực và endpoint. Tránh dùng tài khoản thật hoặc tạo tải làm ảnh hưởng người khác.

## 12. Thu thập bằng chứng và đánh giá kết quả

Lưu một bảng kết quả gồm mã ca, tài khoản giả danh hóa, phiên bản, flow được áp dụng, thời gian chạy, kết quả và tham chiếu log đã che. Có thể chụp sơ đồ flow hoặc nhãn credential, nhưng che QR, code, cookie và thông tin thiết bị không cần thiết.

Phân biệt ba loại bằng chứng:

- **Cấu hình:** chứng minh intended flow, policy và required action được bật đúng.
- **Hành vi:** chứng minh giao dịch thành công hoặc bị từ chối ở đúng bước.
- **Tác động:** chứng minh ứng dụng không cấp quyền hoặc phiên ngoài chính sách, và credential cũ không tạo được đăng nhập mới.

Một ảnh màn hình “OTP đã bật” chỉ là bằng chứng cấu hình. Một ca đăng nhập thành công chưa chứng minh các đường bỏ qua đã bị chặn. Bộ bài làm phải có cả ca âm và ca khôi phục.

Nếu có IdP liên kết, ứng dụng khác, flow override hoặc thiết bị không nằm trong phạm vi kiểm thử, ghi rõ giới hạn. Không suy rộng kết quả của `portal-lab` thành toàn bộ tổ chức.

## 13. Lỗi thường gặp và cách sửa đúng hướng

| Lỗi | Tác động | Hướng xử lý |
| --- | --- | --- |
| Chỉ bật Configure OTP required action | Người dùng có thể chưa đăng ký hoặc chưa bị flow yêu cầu | Kiểm tra cả onboarding và flow áp dụng |
| Chỉ giữ Conditional 2FA | Người chưa có credential có thể bỏ qua bước hai | Thêm nhánh bắt buộc hoặc từ chối theo chính sách, kiểm thử A04 |
| Đặt Required và Alternative sai cấp | Phương thức dự phòng không chạy hoặc đường yếu hoàn tất trước | Vẽ lại cây flow và kiểm tra từng execution |
| Cho email reset xóa luôn yếu tố thứ hai | Email trở thành đường hạ mức bảo vệ | Tách reset mật khẩu khỏi phục hồi credential và xác minh riêng |
| Lưu recovery code cùng thiết bị duy nhất | Mất thiết bị làm mất luôn đường dự phòng | Chọn nơi lưu có phụ thuộc độc lập |
| Nhầm chạm khóa với User Verification | Cấu hình không đạt yêu cầu đã công bố | Đặt policy UV và kiểm chứng hành vi thiết bị |
| Dùng hai bản sao passkey đồng bộ làm mọi dự phòng | Cùng lỗi tài khoản đồng bộ ảnh hưởng cả hai | Đánh giá miền lỗi và chuẩn bị phương tiện phù hợp |
| Chỉ xóa credential, bỏ quên phiên | Người đã có phiên có thể còn truy cập | Xử lý và đo hành vi từng loại phiên/token |
| Tin hỗ trợ chỉ vì biết email và tên | Kẻ giả mạo có thể thay MFA | Dùng quy trình xác minh độc lập, phân quyền và kiểm toán |

## 14. Điều kiện hoàn tất bài thực hành

Bài đạt yêu cầu khi một lộ trình được triển khai nhất quán và chứng minh được toàn bộ chuỗi: **đăng ký có kiểm soát → đăng nhập đúng phương thức → không có đường bỏ qua → khôi phục được xác minh → thay credential an toàn → xử lý phiên → kiểm thử lại**.

Trong báo cáo cuối, nêu rõ bạn chọn TOTP hay passkey, những đường dự phòng được chấp nhận, trường hợp phải chuyển hỗ trợ và giới hạn kiểm thử. Nếu vẫn tồn tại đường mật khẩu đơn, đường email đơn hoặc phiên yếu có thể thêm credential, hãy ghi đó là phần chưa đạt thay vì kết luận hệ thống đã có MFA hoặc passkey an toàn.