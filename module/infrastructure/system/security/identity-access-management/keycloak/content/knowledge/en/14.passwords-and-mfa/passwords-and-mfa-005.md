# Passkeys và yêu cầu với trình duyệt, thiết bị

Passkey cho phép người dùng đăng nhập bằng một credential khóa công khai, thường được mở khóa bằng PIN, mã khóa thiết bị hoặc sinh trắc học. Người dùng không phải nhập một mật khẩu của website vào mỗi lần đăng nhập, còn Keycloak kiểm tra bằng chứng mật mã thay vì nhận lại mật khẩu đó.

Để triển khai thành công, cần phối hợp Keycloak, origin/RP ID, trình duyệt, hệ điều hành và authenticator hoặc nhà cung cấp passkey. Việc một thiết bị có cảm biến vân tay hoặc một trình duyệt “hỗ trợ WebAuthn” chưa đủ để kết luận mọi trải nghiệm passkey đều hoạt động.

Bài học tập trung vào các yêu cầu kỹ thuật và cách kiểm thử khả năng tương thích, không phụ thuộc ngôn ngữ hay framework của ứng dụng tích hợp Keycloak.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích passkey dựa trên cặp khóa và WebAuthn như thế nào.
- Phân biệt passkey đồng bộ, passkey gắn thiết bị và cách sử dụng trên thiết bị khác.
- Xác định HTTPS, origin và RP ID đúng trong mô hình Keycloak tập trung.
- Kiểm tra các khả năng user verification, discoverable credential và giao diện trình duyệt.
- Chuẩn bị cấu hình đăng ký/đăng nhập passkey tại Keycloak.
- Thiết kế đăng ký bổ sung, thu hồi và khôi phục khi mất thiết bị.

## 2. Passkey hoạt động như thế nào?

### 2.1. Đăng ký credential

Trong một quy trình đăng ký đã xác minh user phù hợp:

1. Keycloak tạo yêu cầu đăng ký với challenge và các tham số chính sách.
2. Trình duyệt phối hợp với authenticator hoặc passkey provider.
3. Credential được tạo cho RP tương ứng.
4. Keycloak kiểm tra kết quả đăng ký và lưu public key cùng thông tin credential cần thiết.

### 2.2. Đăng nhập

Khi user dùng passkey:

1. Keycloak phát challenge mới.
2. Trình duyệt tìm hoặc cho người dùng chọn credential phù hợp.
3. Authenticator thực hiện các yêu cầu tương tác/xác minh người dùng.
4. Credential tạo assertion có chữ ký.
5. Keycloak kiểm tra challenge, origin, RP ID, chữ ký và các điều kiện cần thiết trước khi chấp nhận.

```mermaid
sequenceDiagram
    actor U as Người dùng
    participant B as Trình duyệt
    participant A as Authenticator hoặc passkey provider
    participant KC as Keycloak
    B->>KC: Bắt đầu xác thực
    KC-->>B: Challenge và yêu cầu WebAuthn
    B->>A: Tìm/chọn credential phù hợp RP
    A-->>U: Yêu cầu xác minh hoặc tương tác
    U->>A: PIN, sinh trắc học hoặc cơ chế được hỗ trợ
    A-->>B: Assertion có chữ ký
    B->>KC: Kết quả WebAuthn
    KC->>KC: Kiểm tra và quyết định xác thực
    KC-->>B: Tiếp tục flow và trả kết quả giao thức
```

Trình duyệt không gửi dữ liệu vân tay hoặc khuôn mặt cho Keycloak theo luồng xác thực này. Việc xác minh cục bộ do nền tảng/authenticator xử lý. Private key không được gửi cho Keycloak để đăng nhập; cách lưu trữ hoặc đồng bộ vật liệu khóa thuộc mô hình của passkey provider. [Tổng quan passkeys của FIDO Alliance](https://fidoalliance.org/passkeys/).

## 3. Hai nghĩa RP cần phân biệt trong kiến trúc Keycloak

Trong OIDC, ứng dụng học tập là Relying Party đối với Keycloak. Nhưng trong **WebAuthn**, Keycloak là RP trực tiếp thực hiện đăng ký và xác thực passkey.

Ví dụ:

```text
Ứng dụng: https://learn.example.test
Keycloak: https://sso.example.test
Realm: training
```

Khi người dùng được chuyển sang trang Keycloak để dùng passkey, WebAuthn diễn ra trong ngữ cảnh của `sso.example.test`, không phải mặc nhiên trong origin của ứng dụng học tập.

| Tầng | RP tương ứng |
| --- | --- |
| OIDC | Ứng dụng dùng Keycloak để đăng nhập |
| WebAuthn tại màn hình Keycloak | Keycloak kiểm tra credential của user |

Ứng dụng không cần tự viết một quy trình `navigator.credentials.get()` trên domain của mình để sử dụng passkey tại Keycloak. Nó tiếp tục dùng OIDC/SAML và để Keycloak xử lý phương thức xác thực.

## 4. Passkey đồng bộ và passkey gắn thiết bị

### 4.1. Synced passkey

Nhà cung cấp có thể sao lưu và làm credential khả dụng trên các thiết bị được liên kết theo mô hình của họ. Người dùng có thể dùng cùng passkey trên thiết bị mới khi môi trường và tài khoản provider đáp ứng điều kiện.

Không suy ra credential chỉ tồn tại trên chiếc điện thoại đã tạo nó. Cũng không suy ra mọi thiết bị hoặc mọi password manager tự đồng bộ chéo cho nhau.

### 4.2. Device-bound passkey

Credential được gắn với authenticator hoặc thiết bị theo mô hình không đồng bộ vật liệu khóa sang các thiết bị khác. Một khóa bảo mật có hỗ trợ phù hợp là một ví dụ có thể gặp.

Điều này tạo yêu cầu rõ hơn về dự phòng: mất authenticator có thể đồng nghĩa không còn dùng được credential đó, trừ khi đã có credential hoặc đường khôi phục khác.

### 4.3. So sánh theo yêu cầu vận hành

| Khía cạnh | Đồng bộ | Gắn thiết bị |
| --- | --- | --- |
| Nơi dùng credential | Có thể có trên nhiều thiết bị thuộc hệ sinh thái/provider phù hợp | Phụ thuộc authenticator giữ credential |
| Khôi phục | Có thể dựa thêm vào cơ chế khôi phục provider | Thường cần authenticator/credential dự phòng hoặc quy trình RP |
| Quản lý thiết bị | Cần xét tài khoản provider và những bản sao được đồng bộ | Cần quản lý thiết bị/khóa cụ thể |
| Phù hợp chính sách nào | Tùy yêu cầu khả năng sử dụng và đảm bảo | Tùy yêu cầu ràng buộc thiết bị và quản trị |

Mô hình đồng bộ và gắn thiết bị là thuộc tính của credential/provider, không đồng nghĩa với cách nó kết nối ở lần đăng nhập. Cả hai có thể được dùng trong những trải nghiệm same-device hoặc cross-device được hỗ trợ. [FIDO Alliance về các mô hình passkey](https://fidoalliance.org/passkeys/).

## 5. Yêu cầu HTTPS, origin và RP ID

### 5.1. Secure context

WebAuthn trên web cần môi trường bảo mật phù hợp. Production nên sử dụng HTTPS với chứng chỉ được trình duyệt tin cậy và hostname ổn định.

Một số ngữ cảnh phát triển như localhost có ngoại lệ được nền tảng xem là đáng tin cậy, nhưng không nên suy ra một địa chỉ IP hoặc một hostname HTTP nội bộ bất kỳ sẽ hoạt động tương tự.

Trong triển khai qua reverse proxy, cần bảo đảm URL công khai, scheme và hostname mà Keycloak sử dụng nhất quán với những gì trình duyệt nhìn thấy.

### 5.2. Origin và RP ID không phải cùng một chuỗi

Ví dụ:

```text
Origin: https://sso.example.test:8443
RP ID:  sso.example.test
```

Origin bao gồm scheme, host và port. RP ID là một định danh miền dùng để ràng buộc phạm vi credential, không chứa scheme, port hoặc đường dẫn realm.

Các chuỗi sau không phải RP ID đúng dạng chỉ vì chúng trông giống URL Keycloak:

```text
https://sso.example.test
sso.example.test:8443
sso.example.test/realms/training
```

WebAuthn có quy tắc về mối quan hệ miền giữa origin và RP ID; không được đặt tùy ý một miền không liên quan. Những cơ chế mở rộng cho origin liên quan cần hỗ trợ và thiết kế riêng, không phải lý do để bỏ qua kiểm tra origin. [WebAuthn của W3C](https://www.w3.org/TR/webauthn-3/).

### 5.3. RP ID trong Keycloak

Keycloak có trường **Relying Party ID** trong chính sách WebAuthn. Khi để trống, hành vi mặc định liên quan hostname của URL Keycloak; cần đọc cấu hình và phiên bản thực tế thay vì suy ra từ URL nội bộ container.

Một cấu hình minh họa:

```text
Public Keycloak URL: https://sso.example.test
WebAuthn RP ID: sso.example.test
```

Nếu có nhiều ứng dụng cùng dùng Keycloak tập trung, credential gắn với RP WebAuthn tại Keycloak. Nó không cần được đăng ký lại cho mỗi application domain chỉ vì các ứng dụng là những OIDC client khác nhau.

### 5.4. Thay domain là thay đổi quan trọng

Credential đã đăng ký bị ràng buộc với RP ID. Chuyển từ `sso-old.example.test` sang một RP ID khác không nên được xem là thay CNAME hoặc đổi giao diện đơn giản.

Cần thiết kế việc chuyển hostname/RP ID, duy trì khả năng đăng nhập và đăng ký lại khi cần. Không giả định đổi trường RP ID làm toàn bộ credential cũ tự sử dụng được ở miền mới.

Đường dẫn `/realms/tenant-a` và `/realms/tenant-b` không tạo ra hai RP ID chỉ bằng path. Đồng thời, credential và user mapping vẫn thuộc cấu hình realm của Keycloak; không suy ra passkey đăng ký ở một realm tự đăng nhập được ở realm khác.

## 6. Trình duyệt, hệ điều hành và authenticator đều phải phù hợp

Chuỗi thực tế có thể gồm:

```text
Phiên bản Keycloak và theme
→ trình duyệt
→ hệ điều hành
→ authenticator/passkey provider
→ phương thức kết nối hoặc đồng bộ
```

### 6.1. Hỗ trợ WebAuthn cơ bản chưa bảo đảm mọi tính năng

Một môi trường có thể hỗ trợ xác thực bằng security key nhưng chưa có cùng khả năng autofill, passkey đồng bộ hoặc cross-device như môi trường khác.

Cần phân biệt:

| Khả năng | Câu hỏi kiểm tra |
| --- | --- |
| WebAuthn API | Có thể bắt đầu đăng ký/xác thực credential không? |
| User-verifying platform authenticator | Có phương thức xác minh user trên nền tảng phù hợp không? |
| Discoverable credential | Có thể chọn credential mà không cần server liệt kê ID trước không? |
| Conditional UI | Có thể gợi ý passkey trong autofill không? |
| Modal UI | Có thể mở hộp thoại chọn phương thức/credential không? |
| Hybrid/cross-device | Có thể dùng passkey ở một thiết bị khác không? |
| Provider đồng bộ | Credential có khả dụng trên thiết bị hiện tại không? |

Khả năng thay đổi theo phiên bản browser/OS, provider bổ sung và chính sách doanh nghiệp. Dùng ma trận hỗ trợ hiện hành làm điểm xuất phát, rồi kiểm thử chính môi trường mục tiêu. [Ma trận thiết bị dành cho bên triển khai trên passkeys.dev](https://passkeys.dev/device-support/).

### 6.2. PIN hoặc mã khóa thiết bị có thể đủ cho user verification

Không bắt buộc mọi passkey đều cần cảm biến vân tay hoặc camera. Xác minh user có thể sử dụng PIN, mã khóa thiết bị hoặc cơ chế mà nền tảng hỗ trợ và chính sách RP chấp nhận.

Một máy không có cảm biến sinh trắc học vẫn có thể sử dụng passkey qua phương thức khác. Ngược lại, có cảm biến không bảo đảm nó đã được thiết lập hoặc được browser cho phép sử dụng cho WebAuthn.

### 6.3. Private browsing và môi trường nhúng

Cửa sổ riêng tư, webview, trình duyệt nhúng và remote desktop có thể có các giới hạn khác với trình duyệt thông thường. Không dùng việc đăng nhập thành công trên một máy để suy ra mọi webview đều hỗ trợ.

Với ứng dụng native, cần chọn luồng tích hợp danh tính và cơ chế trình duyệt hệ thống phù hợp. Không biến việc dùng webview không tương thích thành lý do bỏ kiểm tra xác thực.

## 7. User presence, user verification và discoverable credential

### 7.1. User presence không đồng nghĩa user verification

Một thao tác chạm vào khóa có thể chứng minh có người đang tương tác với authenticator, nhưng không nhất thiết chứng minh người đó đã được xác minh bằng PIN hoặc sinh trắc học.

**User Verification**, viết tắt UV, là thuộc tính cần được yêu cầu và kiểm tra khi chính sách đòi hỏi. Đừng suy ra “người dùng có bấm vào khóa” tương đương mọi yêu cầu xác thực mạnh.

### 7.2. Discoverable credential phục vụ trải nghiệm không cần nhập username trước

Credential có khả năng discoverable cho phép authenticator/provider tìm ra tài khoản phù hợp với RP để người dùng lựa chọn.

Điều này hữu ích cho trải nghiệm loginless: user không cần gõ username trước để server xác định danh sách credential.

Một khóa chỉ hỗ trợ FIDO/U2F kiểu cũ hoặc không có khả năng UV/discoverable phù hợp có thể không đáp ứng mục tiêu passwordless/loginless. Cần kiểm tra tính năng thực tế, không chỉ nhãn “security key”.

### 7.3. Cấu hình Keycloak cho passwordless

Trong **WebAuthn Passwordless Policy**, Keycloak có các chính sách liên quan như:

- User Verification Requirement.
- Discoverable Credential.
- Signature Algorithms.
- Authenticator Attachment.
- RP ID và những ràng buộc khác.

Tài liệu Keycloak mô tả UV và discoverable credential là những yêu cầu quan trọng cho loginless/passwordless. [Hướng dẫn WebAuthn passwordless và loginless của Keycloak](https://www.keycloak.org/docs/latest/server_admin/index.html#_webauthn_loginless).

Không thay các ràng buộc xuống mức dễ hơn chỉ để một thiết bị cũ đăng ký được khi điều đó làm mất yêu cầu bảo mật đã đặt ra.

## 8. Platform, cross-platform và cross-device không phải một trục

### 8.1. Platform authenticator

Authenticator gắn với nền tảng thiết bị đang sử dụng là một kiểu triển khai thường gặp. Browser có thể phối hợp với cơ chế xác minh của hệ điều hành hoặc provider được nền tảng hỗ trợ.

### 8.2. Cross-platform authenticator

Authenticator có thể được kết nối từ bên ngoài, chẳng hạn qua USB hoặc NFC khi thiết bị và browser hỗ trợ.

Chọn attachment `platform` không tự chứng minh credential là device-bound. Một credential của nền tảng có thể được provider đồng bộ. Ngược lại, một security key gắn thiết bị vẫn có thể dùng trên nhiều máy bằng cách mang khóa theo.

### 8.3. Cross-device authentication

Người dùng có thể mở trang Keycloak trên máy tính nhưng dùng passkey trên điện thoại để xác thực. Trải nghiệm thường gồm chọn thiết bị khác, quét mã QR và xác minh trên điện thoại.

Với luồng hybrid phổ biến, Bluetooth được dùng để xác minh tính gần nhau của hai thiết bị; còn khả năng kết nối và truyền thông cần theo yêu cầu triển khai của nền tảng. Không coi việc nhìn thấy hoặc gửi một ảnh QR là đủ để dùng passkey từ một vị trí tùy ý. [FIDO Alliance về cross-device authentication](https://fidoalliance.org/passkeys/).

Ví dụ môi trường Windows được Microsoft tài liệu hóa có yêu cầu Bluetooth và Internet trên cả máy Windows lẫn thiết bị di động cho các tình huống cross-device tương ứng. Mạng doanh nghiệp hoặc chính sách tắt Bluetooth có thể ảnh hưởng trải nghiệm này. [Yêu cầu passkey trên Windows](https://learn.microsoft.com/en-us/windows/security/identity-protection/passkeys/).

Không áp dụng yêu cầu Bluetooth cho mọi passkey: dùng passkey trên cùng thiết bị hoặc security key qua USB là những đường khác.

## 9. Chuẩn bị cấu hình passkey trong Keycloak

### 9.1. Kiểm tra phiên bản và vị trí cấu hình

Tính năng passkey và nơi đặt switch trong giao diện đã thay đổi giữa các bản Keycloak. Tài liệu hiện hành mô tả **Enable Passkeys** trong khu vực tùy chỉnh màn hình Login của realm, kèm đường tới WebAuthn Passwordless Policy; tài liệu bản cũ có thể đặt switch trong trang policy.

Cần làm theo tài liệu đúng bản đang chạy, đặc biệt khi có theme hoặc flow tùy chỉnh.

### 9.2. Bật đăng ký passwordless WebAuthn

Kiểm tra required action **WebAuthn Register Passwordless** được bật. Đây là biến thể passwordless, không mặc nhiên giống **WebAuthn Register** dùng cho ngữ cảnh yếu tố thứ hai.

User cần có một đường được xác minh phù hợp để đăng ký credential cho đúng tài khoản, chẳng hạn từ Account Console hoặc required action được tổ chức quản lý.

### 9.3. Kiểm tra policy và flow hiệu lực

Xác nhận:

```text
Realm và user mục tiêu
WebAuthn Passwordless Policy
RP ID và public origin
UV và discoverable credential
Thuật toán chữ ký tương thích
Authenticator attachment/attestation nếu có yêu cầu
Browser binding và client override
Theme có hỗ trợ giao diện cần dùng
```

Không giới hạn thuật toán hoặc loại authenticator theo phỏng đoán. Chính sách quá chặt có thể loại bỏ thiết bị hợp lệ; chính sách quá rộng có thể không đáp ứng yêu cầu đảm bảo của tổ chức.

Nếu bắt buộc device-bound hoặc một nhóm authenticator nhất định, cần sử dụng bằng chứng và khả năng kiểm soát được hỗ trợ ở phiên bản triển khai. Attachment hoặc việc thấy “vân tay” trên màn hình không đủ để chứng minh kiểu lưu trữ khóa.

### 9.4. Bật trải nghiệm passkey trên form

Sau khi cấu hình chính sách và required action, bật tích hợp passkey theo phiên bản. Thử cả user đã có credential và user chưa đăng ký.

Keycloak hỗ trợ tích hợp passkey trên các form đăng nhập mặc định qua autofill/conditional UI và modal UI. Những bản flow/theme cũ cần được kiểm tra để xác nhận chúng sử dụng các execution và giao diện tương thích. [Hướng dẫn passkeys của Keycloak](https://www.keycloak.org/docs/latest/server_admin/index.html#_passkeys).

## 10. Conditional UI và modal UI

### 10.1. Conditional UI/autofill

Trình duyệt có thể gợi ý tài khoản/passkey khi user tương tác với ô username phù hợp. Không có hộp thoại hiện ngay khi tải trang chưa chắc là lỗi: đó có thể là hành vi đúng của chế độ conditional.

### 10.2. Modal UI

Nút **Sign in with Passkey** có thể mở hộp thoại rõ ràng để user chọn credential, security key hoặc thiết bị khác theo những phương thức môi trường hỗ trợ.

Nếu autofill không hiển thị một credential, modal UI vẫn có thể cung cấp lựa chọn khác. Không kết luận “passkey bị mất” chỉ từ danh sách autofill trống.

### 10.3. Mediation là điều khiển tương tác, không phải chính sách phân quyền

Keycloak có cấu hình Passkey Mediation theo khả năng phiên bản. Nó ảnh hưởng cách trình duyệt mời user dùng passkey, không thay thế việc flow thực sự yêu cầu một mức xác thực hay API kiểm tra quyền.

Một hộp thoại có chữ “required” hoặc nút passkey nổi bật không chứng minh mọi nhánh đăng nhập khác đã bị vô hiệu hóa. Cần xem flow và chính sách tổng thể.

## 11. Đo khả năng trình duyệt mà không suy diễn quá mức

Đoạn JavaScript sau chỉ phục vụ chẩn đoán khả năng API tại origin đang kiểm tra:

```javascript
async function inspectPasskeyCapabilities() {
  const report = {
    secureContext: window.isSecureContext,
    webAuthnApi: typeof window.PublicKeyCredential !== 'undefined'
  };

  if (!report.webAuthnApi) return report;

  const Credential = window.PublicKeyCredential;

  try {
    report.platformUserVerificationAvailable =
      typeof Credential.isUserVerifyingPlatformAuthenticatorAvailable === 'function'
        ? await Credential.isUserVerifyingPlatformAuthenticatorAvailable()
        : null;
  } catch {
    report.platformUserVerificationAvailable = 'check-failed';
  }

  try {
    report.conditionalUiAvailable =
      typeof Credential.isConditionalMediationAvailable === 'function'
        ? await Credential.isConditionalMediationAvailable()
        : null;
  } catch {
    report.conditionalUiAvailable = 'check-failed';
  }

  return report;
}
```

Ý nghĩa và giới hạn:

| Kết quả | Có thể suy ra | Không thể suy ra |
| --- | --- | --- |
| WebAuthn API có mặt | Browser cung cấp API tương ứng | User đã có passkey cho realm này |
| Platform UV khả dụng | Có khả năng nền tảng phù hợp theo phép kiểm tra | Mọi policy Keycloak sẽ chấp nhận nó |
| Platform UV không khả dụng | Đường platform đó không sẵn sàng theo phép kiểm tra | Không thể dùng security key hoặc thiết bị khác |
| Conditional UI khả dụng | Browser công bố khả năng này | Autofill luôn có credential và luôn hiển thị |

Thực hiện chẩn đoán trong ngữ cảnh có liên quan đến trang Keycloak thực tế. Kết quả ở application origin khác không chứng minh toàn bộ cấu hình RP ID/origin của Keycloak đúng.

Không dùng phép kiểm tra khả năng client làm bằng chứng xác thực. Quyết định xác thực vẫn thuộc việc Keycloak kiểm tra registration/assertion.

## 12. Quy trình đăng ký và kiểm thử trải nghiệm

### 12.1. Đăng ký

1. Xác thực user qua một đường đáng tin cậy đã có.
2. Bắt đầu WebAuthn Register Passwordless cho đúng user.
3. Chọn nơi lưu passkey mà nền tảng cung cấp.
4. Hoàn tất UV/tương tác theo yêu cầu.
5. Đặt tên dễ nhận biết cho credential nếu giao diện cho phép.
6. Xác minh credential xuất hiện trong quản lý tài khoản.

Cần bảo vệ việc thêm passkey bằng chính sách tái xác thực và quản lý tài khoản phù hợp. Một kẻ đã chiếm được phiên không nên dễ dàng gắn credential mới rồi giữ quyền truy cập lâu dài.

### 12.2. Đăng nhập lại

Dùng ngữ cảnh trình duyệt thử phù hợp để không bị cookie SSO che khuất bước xác thực passkey. Thử cả đường autofill và nút modal.

Kiểm tra rằng user vào đúng tài khoản, đúng realm và đúng client. Một danh sách chọn tài khoản trên thiết bị không phải bằng chứng cuối cùng; cần kiểm tra kết quả xác thực tại Keycloak và ứng dụng.

### 12.3. Kiểm tra tác động với MFA và mức xác thực

Một passkey với UV phù hợp có thể được chính sách chấp nhận là đường xác thực mạnh. Tuy nhiên, việc có passkey không tự gán mọi mức ACR hoặc quyền nghiệp vụ.

Cây flow mặc định hoặc bản tùy chỉnh có thể bỏ qua một nhánh 2FA khi đã xác thực bằng passkey theo thiết kế. Cần xác định đó là hành vi mong muốn và kiểm tra các claim/mức mà ứng dụng dựa vào, thay vì đếm số màn hình OTP xuất hiện.

## 13. Mất thiết bị, đồng bộ và thu hồi

### 13.1. Chuẩn bị credential dự phòng

Trước khi yêu cầu người dùng bỏ hoàn toàn các đường cũ, tổ chức cần có cách xử lý mất thiết bị/provider. Có thể cho phép nhiều credential và quy trình khôi phục được kiểm soát theo chính sách.

Không biến đường khôi phục thành cách bỏ qua mọi yêu cầu bảo vệ. Việc xác minh đúng chủ tài khoản trước khi thêm lại passkey quan trọng ngang với luồng đăng nhập thường.

### 13.2. Xóa ở Keycloak và xóa ở provider là hai việc khác nhau

Xóa credential ở Keycloak làm mất bản ghi public credential được RP chấp nhận cho các lần xác thực mới tương ứng. Việc này không tự bảo đảm bản passkey đã biến mất khỏi mọi thiết bị hoặc provider.

Ngược lại, xóa bản passkey ở một thiết bị không nhất thiết xóa mọi bản đồng bộ hoặc bản ghi credential phía Keycloak. Cần kiểm tra chức năng thực tế của provider và Account Console.

### 13.3. Một credential đồng bộ có thể đại diện nhiều thiết bị

Nếu cùng credential được đồng bộ, thu hồi bản ghi đó ở RP có thể ảnh hưởng tất cả những bản sao dùng cùng credential, không chỉ chiếc điện thoại vừa bị mất.

Do đó, không đặt tên thao tác “đăng xuất riêng điện thoại” nếu thực tế đang xóa một passkey chung. Quản lý thiết bị ở provider, kết thúc phiên ở ứng dụng/Keycloak và thu hồi credential là những phạm vi khác nhau.

### 13.4. Thu hồi credential không tự thu hồi mọi phiên

Một user đã có phiên SSO hoặc access token trước đó có thể cần được xử lý riêng theo mục tiêu sự cố. Không coi việc xóa một passkey là bằng chứng mọi thiết bị đã mất quyền truy cập ngay.

## 14. Bảng chẩn đoán yêu cầu môi trường

| Hiện tượng | Các điểm nên kiểm tra |
| --- | --- |
| Không có nút passkey | Phiên bản, Enable Passkeys, flow hiệu lực và theme |
| Có nút nhưng API không chạy | Secure context, browser/webview và chính sách nền tảng |
| Browser báo lỗi bảo mật RP/origin | Public hostname, RP ID, scheme, proxy và domain thực tế |
| Đăng ký không thành công | UV, discoverable credential, thuật toán, attachment, attestation và khả năng authenticator |
| Autofill trống | Có credential cho đúng RP chưa, conditional UI và provider đang hoạt động |
| Cùng thiết bị dùng được, máy khác không | Đồng bộ/provider, trình duyệt/OS và cách dùng cross-device |
| QR không hoàn tất | Bluetooth/proximity, Internet và hỗ trợ hybrid của hai thiết bị |
| Security key cũ không dùng passwordless được | FIDO2, UV, discoverable credential và dung lượng/khả năng của khóa |
| Cửa sổ thường dùng được, private window lỗi | Giới hạn của browser/nền tảng và nguồn passkey trong chế độ riêng tư |
| Đổi domain xong credential cũ không dùng được | RP ID ràng buộc credential và kế hoạch chuyển đổi |

Các lỗi WebAuthn như `NotAllowedError` có thể bao gồm hủy, timeout hoặc những tình huống không hoàn tất khác. Không tự coi chúng là bằng chứng mật mã “người dùng từ chối” hay “không có passkey”.

`SecurityError`, `NotSupportedError` hoặc `InvalidStateError` có thể hỗ trợ khoanh vùng, nhưng cần đối chiếu thao tác đăng ký/xác thực, cấu hình và hành vi browser. Không giảm ràng buộc policy chỉ từ một tên lỗi chung.

## 15. Ma trận tương thích cần ghi theo khả năng

Đừng chỉ ghi “Chrome: có” hoặc “điện thoại: hỗ trợ”. Một báo cáo hữu ích có dạng:

| Trường | Nội dung cần ghi |
| --- | --- |
| Keycloak | Phiên bản, flow và theme |
| Trình duyệt | Tên, phiên bản, chế độ thường/riêng tư |
| Nền tảng | OS, phiên bản và chính sách quản trị liên quan |
| Provider/authenticator | Nơi lưu passkey hoặc loại security key |
| Credential | Passwordless, discoverable, UV và mô hình đồng bộ nếu đã xác minh |
| Cách sử dụng | Same-device, USB/NFC hoặc hybrid cross-device |
| Thao tác | Đăng ký, autofill login, modal login, tái xác thực |
| Kết quả | Thành công, lỗi và bước chưa đáp ứng |

Các ca quan trọng:

1. Đăng ký và đăng nhập trên cùng thiết bị.
2. Đăng nhập trên thiết bị khác có provider đồng bộ phù hợp.
3. Dùng điện thoại qua cross-device khi môi trường hỗ trợ.
4. Dùng security key đáp ứng policy.
5. Tắt phương tiện kết nối cần thiết trong ca cross-device và quan sát lỗi.
6. Hủy, timeout và không có credential phù hợp.
7. Thử user chưa có passkey.
8. Thử xóa credential và dùng lại.
9. Thử thêm credential dự phòng và quy trình khôi phục.
10. Thử sau thay đổi theme, flow hoặc nâng cấp browser/Keycloak.

## 16. Bài thực hành hoàn chỉnh

Trong realm thử nghiệm:

1. Ghi public Keycloak URL, origin thực tế và RP ID dự kiến.
2. Kiểm tra HTTPS và cấu hình proxy liên quan.
3. Bật WebAuthn Register Passwordless và cấu hình Passwordless Policy.
4. Bật tích hợp passkey theo bản Keycloak đang chạy.
5. Đăng ký passkey cho một user đã được xác minh.
6. Thử đăng nhập bằng modal và conditional UI nếu hỗ trợ.
7. Thử một môi trường khác hoặc một cách kết nối khác thuộc phạm vi triển khai.
8. Ghi rõ khả năng nào được xác minh, khả năng nào chưa hỗ trợ.
9. Thử credential dự phòng, thu hồi và hành vi phiên đang tồn tại.

Passkey giảm việc chia sẻ bí mật với website và ràng buộc xác thực với RP, nhưng triển khai vẫn cần quản lý phiên, thiết bị/provider và khôi phục tài khoản đúng chính sách. Một trải nghiệm đáng tin cậy bắt đầu từ ma trận khả năng đã kiểm chứng, hostname/RP ID ổn định và quy trình credential rõ ràng cho cả đăng ký, sử dụng và mất thiết bị.