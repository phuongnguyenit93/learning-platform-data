# MFA verification

## Mục tiêu học tập

Sau bài học này, bạn có thể:

- Giải thích xác minh MFA và phân biệt nó với đăng ký, khôi phục và quản lý authenticator.
- Nhận diện các nhóm yếu tố xác thực và đánh giá mức bảo đảm của từng phương thức.
- Mô tả cách hệ thống xác minh bằng chứng MFA ở phía máy chủ và áp dụng chính sách theo ngữ cảnh.
- Kiểm tra luồng SSO, OIDC, SAML, phiên đăng nhập và yêu cầu xác thực lại.
- Nhận diện đường vòng qua recovery, help desk, thiết bị tin cậy, API và tài khoản đặc quyền.
- Thiết kế kiểm thử MFA có phạm vi, dùng tài khoản và môi trường được phê duyệt.
- Theo dõi sự kiện MFA, xử lý ngoại lệ và duy trì vòng đời authenticator an toàn.

## 1. MFA verification là gì?

**MFA verification (xác minh xác thực đa yếu tố)** là quá trình hệ thống kiểm tra rằng người dùng đã cung cấp đủ bằng chứng từ ít nhất hai nhóm yếu tố xác thực độc lập theo chính sách được áp dụng trước khi cấp quyền truy cập hoặc cho phép một hành động nhạy cảm.

Ba nhóm yếu tố thường được sử dụng:

1. **Something you know:** thông tin người dùng biết, như mật khẩu hoặc PIN.
2. **Something you have:** vật hoặc thiết bị người dùng sở hữu, như security key, điện thoại có authenticator hoặc smart card.
3. **Something you are:** đặc điểm sinh trắc học, như vân tay hoặc khuôn mặt.

Hai mật khẩu khác nhau vẫn thuộc cùng nhóm yếu tố “biết”. Hai bước liên tiếp cũng không tự động là MFA nếu chúng không sử dụng hai nhóm yếu tố độc lập. Ví dụ, mật khẩu cộng với câu hỏi bảo mật thường vẫn chỉ dựa trên thông tin người dùng biết.

MFA verification không chỉ là hiển thị màn hình nhập mã. Hệ thống phải xác minh bằng chứng, liên kết kết quả với đúng danh tính và phiên đăng nhập, áp dụng chính sách phù hợp, rồi lưu trạng thái xác thực để các thành phần phía sau có thể kiểm tra một cách đáng tin cậy.

## 2. Phân biệt xác minh MFA với các hoạt động liên quan

MFA có nhiều giai đoạn trong vòng đời danh tính. Nếu chỉ kiểm tra lúc đăng nhập, tổ chức có thể bỏ sót những đường vòng ở bước đăng ký hoặc khôi phục.

| Hoạt động | Mục đích | Câu hỏi kiểm soát |
|---|---|---|
| Enrollment | Đăng ký authenticator mới cho tài khoản | Ai được phép thêm thiết bị và bằng chứng nào được yêu cầu? |
| Verification | Xác minh người dùng đã sử dụng đủ yếu tố | Máy chủ có xác minh đúng yếu tố và đúng tài khoản không? |
| Step-up authentication | Yêu cầu xác thực mạnh hơn cho hành động nhạy cảm | Khi nào cần xác thực lại và mức bảo đảm nào được yêu cầu? |
| Recovery | Khôi phục quyền truy cập khi mất authenticator | Quy trình khôi phục có yếu hơn MFA thông thường không? |
| Replacement | Thay thế thiết bị hoặc phương thức | Có xác minh danh tính và thu hồi thiết bị cũ không? |
| Revocation | Thu hồi authenticator hoặc phiên | Hệ thống có ngừng chấp nhận bằng chứng cũ không? |
| Audit | Ghi nhận sự kiện xác thực và thay đổi | Có thể xác định ai, lúc nào và phương thức nào được sử dụng không? |

Một quy trình MFA an toàn cần bảo vệ toàn bộ vòng đời. Nếu đăng nhập yêu cầu MFA mạnh nhưng help desk có thể tắt MFA chỉ bằng một câu trả lời dễ đoán, mức bảo vệ thực tế bị giới hạn bởi quy trình yếu nhất.

## 3. Các phương thức MFA và mức bảo đảm

Không phải mọi phương thức MFA đều có khả năng chống phishing như nhau. Việc lựa chọn cần dựa trên mức rủi ro, loại tài khoản, khả năng hỗ trợ và yêu cầu bảo đảm của hệ thống.

| Phương thức | Yếu tố thường dùng | Điểm mạnh | Hạn chế cần lưu ý |
|---|---|---|---|
| SMS OTP | Sở hữu số điện thoại và mã dùng một lần | Dễ triển khai, quen thuộc | Có rủi ro SIM swap, chuyển tiếp tin nhắn và phishing |
| Email OTP | Truy cập hộp thư và mã | Dễ dùng trong một số tình huống | Nếu email là kênh khôi phục chính, các yếu tố có thể không độc lập |
| TOTP authenticator | Thiết bị tạo mã và mã PIN/biometric mở thiết bị tùy cách triển khai | Không phụ thuộc mạng di động, phổ biến | Mã có thể bị phishing hoặc người dùng nhập vào trang giả |
| Push notification | Thiết bị đã đăng ký nhận yêu cầu xác nhận | Trải nghiệm thuận tiện | Có thể bị push fatigue hoặc người dùng chấp thuận nhầm |
| Number matching | Người dùng đối chiếu số hiển thị trong phiên đăng nhập | Giảm một số kiểu chấp thuận push vô thức | Không tự động chống phishing nếu không ràng buộc với origin |
| FIDO2/WebAuthn security key | Khóa sở hữu, thường kết hợp PIN hoặc biometric | Chống phishing theo cơ chế ràng buộc origin | Cần quản lý thiết bị, dự phòng và quy trình mất khóa |
| Smart card/certificate | Thẻ hoặc khóa riêng và PIN | Có thể phù hợp môi trường quản trị và doanh nghiệp | Cần quản lý cấp phát, gia hạn, thu hồi chứng thư |

**TOTP** (Time-based One-Time Password) tạo mã dựa trên bí mật được chia sẻ và thời gian. Máy chủ kiểm tra mã trong cửa sổ thời gian cho phép, đồng thời cần chống việc sử dụng lại mã trong cùng khoảng hiệu lực.

**FIDO2/WebAuthn** sử dụng cơ chế khóa công khai. Authenticator ký challenge gắn với ngữ cảnh website; trình duyệt và authenticator ràng buộc thông tin xác thực với relying party/origin. Cơ chế này giúp chống các trang phishing giả mạo domain hợp lệ tốt hơn mã OTP có thể bị người dùng nhập sang trang giả.

Không nên mô tả SMS, email, TOTP, push và security key là các phương thức có mức bảo vệ tương đương. Chính sách nên ưu tiên phương thức chống phishing cho tài khoản đặc quyền và tài sản có criticality cao khi nền tảng hỗ trợ.

## 4. Kiến trúc xác minh MFA

Một luồng xác minh điển hình có các thành phần:

- **User:** người yêu cầu truy cập.
- **Client:** trình duyệt, ứng dụng di động hoặc ứng dụng desktop.
- **Identity Provider (IdP):** hệ thống xác thực và quản lý danh tính.
- **Authenticator:** thiết bị hoặc phương thức tạo bằng chứng xác thực.
- **Relying Party (RP):** ứng dụng dựa vào kết quả xác thực để cấp quyền.
- **Policy engine:** nơi xác định mức xác thực cần thiết.
- **Audit service:** nơi ghi nhận sự kiện và kết quả.

~~~mermaid
sequenceDiagram
    participant U as User
    participant C as Client
    participant I as Identity Provider
    participant A as Authenticator
    participant R as Relying Party
    U->>C: Yêu cầu đăng nhập
    C->>I: Bắt đầu xác thực
    I->>U: Yêu cầu yếu tố thứ nhất
    U->>I: Cung cấp bằng chứng
    I->>A: Thử thách yếu tố tiếp theo
    A->>U: Yêu cầu xác nhận
    U->>A: Xác nhận bằng authenticator
    A->>I: Bằng chứng xác thực
    I->>I: Xác minh và áp dụng policy
    I->>R: Assertion hoặc token
    R->>R: Xác minh issuer, audience, chữ ký, thời hạn và mức xác thực
    R->>C: Cấp phiên theo quyền được phép
~~~

Sơ đồ mô tả luồng khái niệm. Trong triển khai thực tế, bước xác minh có thể nằm trong IdP, authenticator service hoặc thành phần xác thực chuyên dụng. Ứng dụng vẫn phải xác minh token/assertion theo giao thức và chính sách của mình.

### 4.1. Xác minh ở phía máy chủ

Client không được tự tuyên bố rằng MFA đã thành công chỉ bằng một biến giao diện, header hoặc trường request. Máy chủ hoặc IdP có thẩm quyền phải xác minh bằng chứng và phát hành kết quả có thể kiểm chứng.

Không tin các giá trị do client tự gửi như:

- **mfa=true**
- **verified=true**
- **X-MFA-Completed: yes**
- Trường JSON mô tả vai trò hoặc trạng thái MFA do người dùng kiểm soát.

Nếu gateway thêm header nội bộ sau khi xác thực, gateway phải loại bỏ hoặc ghi đè giá trị cùng tên do client gửi và backend chỉ tin nguồn gateway được xác thực theo kiến trúc.

### 4.2. Liên kết MFA với đúng danh tính

Bằng chứng MFA phải gắn với tài khoản và phiên đăng nhập đang xác thực. Không được sử dụng kết quả của một tài khoản để nâng mức xác thực cho tài khoản khác.

Với TOTP, máy chủ phải liên kết bí mật seed với đúng credential và tài khoản. Với WebAuthn, cần kiểm tra challenge, origin, relying party ID và chữ ký theo quy tắc giao thức.

### 4.3. Liên kết MFA với đúng phiên và hành động

Kết quả MFA cần được gắn với phiên hoặc token có thời hạn phù hợp. Nếu người dùng hoàn thành MFA trong một phiên, một phiên khác không được tự động kế thừa kết quả trừ khi kiến trúc SSO và policy cho phép rõ ràng.

Với thao tác nhạy cảm, có thể yêu cầu step-up authentication và kiểm tra độ mới của lần xác thực thay vì chỉ dựa vào một phiên đã tồn tại từ lâu.

## 5. Xác minh bằng chứng TOTP

TOTP tạo mã dùng một lần dựa trên bí mật chia sẻ giữa authenticator và máy chủ, kết hợp với bước thời gian.

Quy trình ở mức khái niệm:

1. Người dùng đăng ký authenticator bằng một bí mật riêng cho tài khoản.
2. Ứng dụng authenticator tạo mã dựa trên bí mật và thời gian hiện tại.
3. Người dùng nhập mã vào luồng xác thực.
4. Máy chủ tạo giá trị kỳ vọng cho cửa sổ thời gian cho phép.
5. Máy chủ so sánh mã nhận được theo cách an toàn.
6. Nếu hợp lệ, máy chủ ghi nhận kết quả, thời điểm và trạng thái sử dụng.
7. Hệ thống tiếp tục kiểm tra các điều kiện đăng nhập và policy.

### 5.1. Đồng bộ thời gian

TOTP phụ thuộc vào thời gian. Đồng hồ máy chủ sai lệch có thể làm mã hợp lệ bị từ chối hoặc buộc hệ thống mở cửa sổ chấp nhận quá rộng.

Cần đồng bộ thời gian máy chủ bằng nguồn thời gian tin cậy, theo dõi độ lệch và đặt cửa sổ chấp nhận vừa đủ theo yêu cầu vận hành. Không mở rộng cửa sổ quá mức chỉ để khắc phục sự cố đồng hồ.

### 5.2. Chống replay

Mã TOTP có thể được sử dụng lại trong thời gian ngắn nếu hệ thống không có kiểm soát. Nên theo dõi bước thời gian hoặc trạng thái sử dụng để từ chối mã đã chấp nhận trước đó trong cùng chu kỳ.

Cần giới hạn số lần thử, áp dụng rate limit và phát hiện nhiều lần xác minh thất bại.

### 5.3. Bảo vệ seed

Seed TOTP là bí mật dài hạn của authenticator. Phải mã hóa khi lưu, giới hạn người và service được phép truy cập, không ghi seed vào log và không hiển thị lại sau khi hoàn tất enrollment.

Nếu seed bị lộ, cần thu hồi credential cũ và đăng ký lại bằng quy trình xác minh danh tính phù hợp.

## 6. Xác minh push notification

Push MFA gửi yêu cầu tới thiết bị đã đăng ký. Người dùng xem thông tin và chấp thuận hoặc từ chối.

Các thông tin cần hiển thị có thể gồm:

- Tên ứng dụng hoặc dịch vụ đang yêu cầu đăng nhập.
- Thời điểm yêu cầu.
- Vị trí hoặc thông tin thiết bị ở mức phù hợp.
- Số đối chiếu hoặc thông tin ràng buộc phiên khi được hỗ trợ.

### 6.1. Push fatigue

Kẻ tấn công có thể tạo nhiều yêu cầu push để khiến người dùng mệt mỏi và vô tình chấp thuận. Đây là kiểu lạm dụng thường gọi là MFA fatigue hoặc push bombing.

Biện pháp giảm thiểu:

- Number matching hoặc challenge rõ ràng.
- Giới hạn số yêu cầu push trong một khoảng thời gian.
- Tạm dừng hoặc tăng xác minh khi có nhiều lần từ chối.
- Hiển thị ngữ cảnh đăng nhập để người dùng nhận biết yêu cầu lạ.
- Gửi cảnh báo khi có chuỗi yêu cầu bất thường.
- Hướng dẫn người dùng từ chối và báo cáo yêu cầu không do mình khởi tạo.

Không nên mặc định một lần bấm Approve chứng minh người dùng chủ động đăng nhập nếu không có ngữ cảnh và tín hiệu bổ sung.

### 6.2. Number matching

Number matching yêu cầu người dùng nhập hoặc chọn số hiển thị trong phiên đăng nhập. Nó giảm nguy cơ chấp thuận push vô thức, nhưng không thay thế cơ chế chống phishing có ràng buộc origin như WebAuthn.

### 6.3. Kiểm tra trạng thái thiết bị

Push chỉ nên gửi tới thiết bị đã đăng ký và còn hiệu lực. Khi thiết bị bị mất, thay chủ sở hữu hoặc bị thu hồi, hệ thống cần ngừng gửi và không chấp nhận phản hồi từ credential đó.

## 7. Xác minh WebAuthn và security key

WebAuthn cho phép website xác thực người dùng bằng public-key credential gắn với relying party. Trong quá trình đăng nhập, máy chủ tạo challenge; authenticator ký dữ liệu liên quan; máy chủ xác minh phản hồi bằng public key đã đăng ký.

Các kiểm tra quan trọng gồm:

- Challenge đúng với phiên đang xác thực và chưa hết hạn.
- Challenge chưa được sử dụng lại.
- Origin đúng với website được phép.
- Relying Party ID hash phù hợp.
- Chữ ký hợp lệ với public key đã đăng ký.
- Credential ID thuộc đúng tài khoản.
- User presence và user verification đáp ứng policy.
- Các cờ và dữ liệu bổ sung được kiểm tra theo yêu cầu triển khai.

### 7.1. User presence và user verification

User presence cho biết người dùng đã tương tác với authenticator theo yêu cầu của giao thức. User verification có thể được thực hiện bằng PIN hoặc sinh trắc học trên authenticator.

Policy cần xác định có yêu cầu user verification hay không. Không nên giả định mọi security key hoặc mọi lần xác thực WebAuthn đều có cùng mức bảo đảm.

### 7.2. Attestation và quản lý thiết bị

Một số môi trường cần kiểm tra attestation để xác định loại authenticator hoặc đặc điểm thiết bị. Attestation có ảnh hưởng tới quyền riêng tư và khả năng tương thích; chỉ thu thập khi có mục đích và chính sách rõ ràng.

### 7.3. Credential nhiều thiết bị

Một người có thể đăng ký nhiều security key hoặc dùng passkey được đồng bộ theo nền tảng. Cần có inventory credential, khả năng thu hồi từng credential và quy trình xử lý khi mất thiết bị.

## 8. Xác minh MFA qua SSO và liên kết danh tính

Trong kiến trúc SSO, ứng dụng thường không tự xác minh OTP hoặc security key. Identity Provider xác thực người dùng rồi gửi assertion hoặc token cho ứng dụng.

Ứng dụng phải xác minh đúng giao thức và nguồn phát hành, không chỉ tin rằng người dùng đã đi qua trang đăng nhập.

### 8.1. Với OpenID Connect

Khi nhận ID Token, relying party cần kiểm tra chữ ký, issuer, audience, thời hạn và các giá trị chống replay theo luồng tương ứng, chẳng hạn nonce. Khi cần đánh giá MFA, ứng dụng có thể sử dụng các claim như **acr**, **amr** hoặc **auth_time** theo hợp đồng và cách diễn giải của IdP.

- **acr** có thể mô tả lớp hoặc mức bảo đảm xác thực.
- **amr** có thể mô tả phương thức xác thực được sử dụng.
- **auth_time** cho biết thời điểm người dùng được xác thực.

Ý nghĩa cụ thể của claim phụ thuộc vào IdP và profile đã thống nhất. Không nên tự suy ra rằng một chuỗi trong **amr** luôn chứng minh MFA đạt yêu cầu nếu chưa có hợp đồng rõ ràng về cách IdP phát hành claim.

### 8.2. Với SAML

Ứng dụng nhận SAML assertion cần xác minh chữ ký, issuer, audience, recipient, thời hạn, điều kiện và trạng thái assertion. Nếu policy yêu cầu mức xác thực cụ thể, cần kiểm tra AuthnContext theo profile đã thống nhất với IdP.

Không tin thông tin MFA được truyền trong một thuộc tính tùy ý nếu chưa có thỏa thuận, kiểm soát chữ ký và cách diễn giải thống nhất.

### 8.3. Trust giữa IdP và ứng dụng

Tổ chức cần quản lý:

- Danh sách IdP được tin cậy.
- Metadata và khóa ký.
- Audience và redirect URI.
- Thời hạn token/assertion.
- Cách diễn giải mức xác thực.
- Quy trình đổi khóa và xử lý IdP bị xâm phạm.
- Hành vi khi claim MFA thiếu hoặc không đạt yêu cầu.

Nếu ứng dụng yêu cầu MFA mạnh nhưng IdP chỉ gửi thông tin xác thực cơ bản, ứng dụng cần từ chối hoặc yêu cầu step-up theo policy.

## 9. Step-up authentication và xác thực lại

Step-up authentication là yêu cầu mức xác thực cao hơn khi người dùng thực hiện hành động có rủi ro cao hoặc khi ngữ cảnh thay đổi.

Ví dụ:

- Thêm hoặc xóa authenticator.
- Thay đổi email hoặc số điện thoại khôi phục.
- Tạo API key hoặc cấp quyền quản trị.
- Xuất tập dữ liệu nhạy cảm.
- Thay đổi policy bảo mật.
- Thực hiện giao dịch có giá trị cao.
- Đăng nhập từ thiết bị hoặc vị trí bất thường.

### 9.1. Đánh giá độ mới của xác thực

Một phiên đã đăng nhập từ lâu không nhất thiết đủ điều kiện cho hành động nhạy cảm. Policy có thể yêu cầu lần xác thực gần đây trong một khoảng thời gian nhất định.

Cần xác định rõ:

- Hành động nào yêu cầu step-up.
- Mức bảo đảm nào được chấp nhận.
- Khoảng thời gian xác thực tối đa.
- Authenticator nào được phép.
- Hành vi khi người dùng không đáp ứng policy.

### 9.2. Liên kết challenge với hành động

Với hành động nhạy cảm, challenge nên gắn với phiên và ngữ cảnh giao dịch khi nền tảng hỗ trợ. Điều này giảm khả năng sử dụng một lần xác thực ở ngữ cảnh này để phê duyệt một hành động khác.

### 9.3. Không dùng step-up để che lỗi phân quyền

MFA xác minh danh tính và mức xác thực. Nó không thay thế authorization. Người dùng có MFA hợp lệ vẫn không được phép truy cập dữ liệu hoặc chức năng ngoài quyền.

## 10. Enrollment và thay đổi authenticator

Đăng ký authenticator là một điểm nhạy cảm vì kẻ tấn công có thể thêm thiết bị của mình vào tài khoản nếu quy trình không được bảo vệ.

Quy trình enrollment nên:

1. Yêu cầu người dùng đã xác thực với mức bảo đảm phù hợp.
2. Xác minh lại danh tính hoặc yêu cầu step-up khi thêm phương thức mới.
3. Tạo secret hoặc challenge duy nhất cho credential.
4. Liên kết credential với đúng tài khoản.
5. Xác nhận hoàn tất bằng phản hồi hợp lệ từ authenticator.
6. Gửi thông báo cho người dùng qua kênh đã đăng ký.
7. Ghi audit event và thời điểm.
8. Cung cấp khả năng xem và thu hồi credential đã đăng ký.

Không cho phép một request chỉ gửi tên thiết bị hoặc trạng thái **verified** tự đăng ký authenticator.

### 10.1. Thêm thiết bị mới

Khi thêm authenticator, cần ghi nhận loại, định danh credential, thời điểm đăng ký, người thực hiện và trạng thái. Không lưu bí mật seed hoặc private key ở dạng có thể đọc trực tiếp.

### 10.2. Xóa hoặc thay thế thiết bị

Xóa authenticator phải yêu cầu xác minh phù hợp. Nếu người dùng mất thiết bị, chuyển sang quy trình recovery đã được thiết kế riêng; không bỏ qua mọi bước xác minh chỉ vì thiết bị cũ không còn.

### 10.3. Thông báo thay đổi

Gửi thông báo khi có authenticator mới, thiết bị bị thu hồi, phương thức MFA thay đổi hoặc recovery được thực hiện. Thông báo cần có hướng dẫn báo cáo nếu người dùng không thực hiện hành động đó.

## 11. Recovery và các đường vòng MFA

Recovery thường là phần yếu nhất nếu được thiết kế chỉ để giảm yêu cầu hỗ trợ. Kẻ tấn công có thể nhắm vào email, số điện thoại, help desk hoặc mã dự phòng thay vì tấn công phương thức MFA chính.

### 11.1. Recovery code

Recovery code là mã dự phòng được cấp trước để người dùng khôi phục quyền truy cập khi mất authenticator.

Yêu cầu kiểm soát:

- Mã có entropy phù hợp và không thể đoán dễ dàng.
- Chỉ hiển thị khi cấp phát và hướng dẫn lưu trữ an toàn.
- Mỗi mã chỉ dùng một lần.
- Lưu trạng thái theo cách bảo vệ bí mật.
- Có giới hạn thử và cảnh báo khi sử dụng.
- Cấp bộ mã mới phải vô hiệu hóa bộ cũ theo chính sách.

### 11.2. Help desk recovery

Nhân viên hỗ trợ không nên tắt MFA chỉ dựa vào thông tin dễ thu thập như tên, ngày sinh hoặc câu trả lời công khai.

Quy trình cần có:

- Xác minh danh tính bằng nhiều tín hiệu phù hợp.
- Phân tách người yêu cầu và người phê duyệt khi rủi ro cao.
- Ghi nhận ticket, lý do và bằng chứng.
- Giới hạn thời gian của ngoại lệ.
- Thông báo cho chủ tài khoản.
- Rà soát sau recovery và thu hồi quyền tạm thời.

### 11.3. Email và số điện thoại khôi phục

Nếu email hoặc số điện thoại có thể dùng để reset mật khẩu và tắt MFA, chúng trở thành đường vòng quan trọng. Cần bảo vệ tài khoản email, thay đổi thông tin khôi phục và quá trình xác minh số điện thoại với mức phù hợp.

### 11.4. Trusted device và remember MFA

Tùy chọn ghi nhớ thiết bị có thể giảm ma sát nhưng cũng kéo dài thời gian không cần step-up. Cần xác định thời hạn, cơ chế ràng buộc thiết bị, khả năng thu hồi và điều kiện vô hiệu hóa khi có tín hiệu rủi ro.

Không coi cookie “remember this device” do client tự kiểm soát là bằng chứng xác thực độc lập.

## 12. MFA trong API, mobile app và workload identity

### 12.1. API dành cho người dùng

API sử dụng token của người dùng cần nhận biết mức xác thực và thời điểm xác thực khi policy yêu cầu. Backend phải kiểm tra claim hoặc trạng thái được phát hành bởi IdP tin cậy; không tin trường MFA do client gửi.

Với hành động nhạy cảm, API có thể yêu cầu token có mức xác thực cao hơn hoặc yêu cầu luồng step-up phù hợp.

### 12.2. Mobile app

Mobile app cần dùng luồng đăng nhập chuẩn và bảo vệ token trong vùng lưu trữ phù hợp của nền tảng. Không tự xây dựng MFA bằng cách chỉ hiển thị màn hình nhập mã mà không có xác minh ở backend.

Deep link, notification và recovery trên mobile cần được kiểm tra để tránh mở luồng xác thực sai ứng dụng hoặc sai phiên.

### 12.3. Service account và workload identity

MFA thường được thiết kế cho người dùng con người. Không nên yêu cầu một service account tự nhập OTP tương tác như người dùng.

Đối với máy và workload, dùng cơ chế xác thực phù hợp như workload identity, chứng thư máy, khóa được quản lý, short-lived credential hoặc cơ chế federation có kiểm soát. Tách danh tính máy khỏi tài khoản người dùng, giới hạn quyền và theo dõi vòng đời credential.

### 12.4. Tài khoản đặc quyền và break-glass

Tài khoản quản trị cần phương thức MFA có mức bảo đảm cao, nhiều authenticator dự phòng được kiểm soát và quy trình khẩn cấp được giám sát. Break-glass account cần được bảo vệ, kiểm tra định kỳ và tạo cảnh báo mỗi khi sử dụng.

## 13. Rủi ro và kiểu tấn công liên quan tới MFA

| Rủi ro | Cách xảy ra | Kiểm soát trọng tâm |
|---|---|---|
| Phishing OTP | Người dùng nhập mã vào trang giả | Ưu tiên FIDO2/WebAuthn, đào tạo và phát hiện đăng nhập bất thường |
| SIM swap | Kẻ tấn công chiếm số điện thoại | Không dựa vào SMS cho tài khoản rủi ro cao; xác minh thay đổi SIM/kênh |
| Push fatigue | Người dùng chấp thuận yêu cầu liên tục | Number matching, rate limit, cảnh báo và hướng dẫn từ chối |
| MFA bypass | Một route hoặc API không áp dụng policy | Enforcement tập trung và kiểm thử mọi luồng |
| Recovery abuse | Help desk hoặc email khôi phục bị lạm dụng | Xác minh nhiều tín hiệu, phê duyệt và audit |
| Session theft | Token hoặc cookie bị đánh cắp sau MFA | Bảo vệ phiên, thu hồi, step-up và phát hiện bất thường |
| Enrollment takeover | Kẻ tấn công thêm authenticator của mình | Step-up, thông báo và xác minh enrollment |
| Replay | Bằng chứng hoặc mã đã dùng được phát lại | Challenge duy nhất, thời hạn và trạng thái chống replay |
| Token claim tampering | Client sửa hoặc giả mạo trạng thái MFA | Xác minh chữ ký, issuer, audience và claim theo giao thức |
| Help desk social engineering | Nhân viên hỗ trợ bị thao túng | Quy trình xác minh, phân tách nhiệm vụ và ghi nhận |

MFA làm giảm rủi ro chiếm tài khoản nhưng không loại bỏ mọi rủi ro. Phishing proxy có thể đánh cắp phiên sau khi người dùng hoàn tất xác thực; malware trên thiết bị có thể chiếm token; quyền quá rộng vẫn có thể bị lạm dụng bởi người dùng hợp lệ.

## 14. Kiểm thử MFA có kiểm soát

Kiểm thử cần xác định liệu policy có được thực thi nhất quán trên các đường đăng nhập, recovery, enrollment, API và hành động nhạy cảm.

### 14.1. Chuẩn bị phạm vi

Trước khi kiểm thử, xác nhận:

- IdP, ứng dụng, tenant và môi trường được phép.
- Tài khoản thử nghiệm và vai trò.
- Phương thức MFA được cấu hình.
- Các luồng được phép kiểm tra.
- Thời gian, giới hạn thử và điều kiện dừng.
- Người liên hệ khi có ảnh hưởng bất thường.
- Dữ liệu thử nghiệm và cách lưu bằng chứng.

Không kiểm thử bằng tài khoản thật của người khác, không thử mã hoặc mật khẩu hàng loạt và không tạo yêu cầu push ngoài kế hoạch.

### 14.2. Ma trận kiểm thử

| Tình huống | Kết quả mong đợi |
|---|---|
| Đăng nhập chỉ có mật khẩu khi policy yêu cầu MFA | Không cấp phiên có mức bảo đảm cao |
| Cung cấp yếu tố thứ hai hợp lệ | Xác thực thành công và gắn đúng tài khoản |
| OTP sai hoặc hết hạn | Từ chối và ghi nhận sự kiện |
| Sử dụng lại OTP đã chấp nhận | Từ chối theo chính sách chống replay |
| Push bị từ chối | Không hoàn tất xác thực |
| Push lặp bất thường | Giới hạn hoặc cảnh báo |
| Challenge WebAuthn sai origin | Từ chối |
| Token thiếu claim MFA bắt buộc | Ứng dụng từ chối hoặc yêu cầu step-up |
| Assertion sai issuer/audience/chữ ký | Từ chối |
| Thêm authenticator mới | Yêu cầu xác minh phù hợp và ghi audit |
| Thu hồi authenticator | Credential bị thu hồi không còn được chấp nhận |
| Recovery code đã dùng | Không thể dùng lại |
| Tài khoản bị thu hồi quyền | Phiên và token bị xử lý theo policy |
| Hành động nhạy cảm sau thời gian dài | Yêu cầu xác thực lại nếu policy quy định |
| Service account gọi API | Dùng cơ chế workload/service identity được thiết kế, không giả lập MFA người dùng |

### 14.3. Kiểm tra mọi đường vào

Rà soát cả:

- Web login và mobile login.
- SSO và direct login nếu cùng tồn tại.
- API token issuance và refresh.
- Password reset và account recovery.
- Enrollment, replacement và removal.
- Support/help desk workflow.
- Legacy endpoint và phiên bản ứng dụng cũ.
- Tài khoản đặc quyền và break-glass.

Một ứng dụng có thể có luồng đăng nhập chính được bảo vệ tốt nhưng một endpoint cũ hoặc quy trình recovery vẫn cho phép truy cập mà không đáp ứng policy.

### 14.4. Kiểm tra sau thay đổi

Sau khi sửa policy, cần xác minh cả trường hợp được phép và trường hợp phải bị từ chối. Ghi lại phiên bản cấu hình, tài khoản thử, thời điểm, kết quả và người xác nhận.

## 15. Log, giám sát và phản ứng

Sự kiện MFA cần được ghi nhận để phát hiện lạm dụng và hỗ trợ điều tra. Log phải đủ ngữ cảnh nhưng không lưu bí mật xác thực.

### 15.1. Sự kiện cần ghi nhận

- MFA challenge được tạo.
- Xác minh thành công hoặc thất bại.
- Phương thức xác thực được sử dụng.
- Authenticator được đăng ký, thay đổi hoặc thu hồi.
- Recovery code được cấp hoặc sử dụng.
- Recovery qua help desk.
- Push bị từ chối hoặc lặp bất thường.
- Thay đổi số điện thoại/email khôi phục.
- Step-up được yêu cầu và kết quả.
- Break-glass account được sử dụng.
- Policy MFA hoặc cấu hình IdP thay đổi.

### 15.2. Trường log hữu ích

- User ID hoặc subject đã được định danh.
- Application/client ID.
- Session ID hoặc correlation ID.
- Authenticator type và credential reference không tiết lộ secret.
- Kết quả, lý do từ chối và thời điểm.
- IP, thiết bị hoặc ngữ cảnh ở mức phù hợp.
- Policy/version được áp dụng.
- Actor và approver khi có recovery hoặc thay đổi.

Không ghi OTP, TOTP seed, private key, recovery code đầy đủ, mật khẩu hoặc token. Hạn chế dữ liệu vị trí và thiết bị theo chính sách riêng tư.

### 15.3. Tín hiệu cần cảnh báo

- Nhiều MFA failure hoặc push request trong thời gian ngắn.
- Đăng ký authenticator mới ngay sau recovery.
- Thay đổi kênh khôi phục và đăng nhập từ bối cảnh bất thường.
- MFA bị tắt hoặc policy bị nới lỏng.
- Tài khoản đặc quyền dùng phương thức yếu hơn policy.
- Token được phát hành với claim xác thực thấp hơn yêu cầu.
- Break-glass account được sử dụng ngoài kế hoạch.
- Nhiều tài khoản bị nhắm tới cùng lúc.

Cảnh báo cần có mức độ, owner tiếp nhận và playbook xử lý. Không nên tạo cảnh báo chỉ dựa trên một tín hiệu đơn lẻ nếu có thể dẫn tới quá nhiều false positive.

## 16. Quản lý ngoại lệ và chính sách MFA

Một số người dùng hoặc hệ thống có thể không hỗ trợ phương thức MFA tiêu chuẩn. Ngoại lệ cần có cơ sở, người phê duyệt, thời hạn và biện pháp bù trừ.

Hồ sơ ngoại lệ nên ghi:

- Danh tính hoặc nhóm được áp dụng.
- Ứng dụng và hành động bị ảnh hưởng.
- Lý do kỹ thuật hoặc nghiệp vụ.
- Phương thức thay thế.
- Biện pháp giám sát và giới hạn quyền.
- Người chấp nhận rủi ro.
- Ngày hiệu lực và ngày hết hạn.
- Điều kiện đóng ngoại lệ.

Không để ngoại lệ vô thời hạn. Cần rà soát khi nền tảng hỗ trợ phương thức mạnh hơn hoặc khi điều kiện nghiệp vụ thay đổi.

### 16.1. Chính sách theo mức rủi ro

Có thể yêu cầu mức xác thực khác nhau cho:

- Người dùng thông thường.
- Nhân viên có quyền truy cập dữ liệu nhạy cảm.
- Quản trị viên hệ thống.
- Người phê duyệt giao dịch.
- Tài khoản khẩn cấp.
- Truy cập từ thiết bị không được quản lý hoặc bối cảnh bất thường.

Mức yêu cầu cần dựa trên criticality, exposure và hậu quả nếu tài khoản bị chiếm. Không nên chỉ dựa vào địa chỉ IP hoặc vị trí địa lý làm tín hiệu duy nhất.

## 17. Ví dụ thực tế: xác minh MFA cho tài khoản quản trị cloud

Một tổ chức dùng IdP trung tâm cho nhân viên và quản trị viên cloud. Chính sách yêu cầu tài khoản quản trị sử dụng MFA chống phishing. Một số ứng dụng nhận token từ IdP và cấp quyền dựa trên vai trò.

Quy trình đánh giá:

1. **Lập bản đồ:** xác định IdP, cloud console, ứng dụng liên kết, nhóm quản trị và tài khoản break-glass.
2. **Xác định policy:** ghi rõ phương thức MFA được chấp nhận, mức assurance và thời gian xác thực tối đa cho thao tác quản trị.
3. **Kiểm tra IdP:** xác minh enrollment, challenge, WebAuthn và quy trình thu hồi credential.
4. **Kiểm tra federation:** xác minh ứng dụng kiểm tra chữ ký, issuer, audience, thời hạn và claim xác thực theo hợp đồng.
5. **Kiểm tra step-up:** dùng tài khoản test để xác nhận thay đổi IAM hoặc tạo credential yêu cầu xác thực mới theo policy.
6. **Kiểm tra recovery:** xác minh help desk và recovery code có kiểm soát, audit và thông báo.
7. **Kiểm tra ngoại lệ:** rà soát tài khoản chưa đáp ứng phương thức chống phishing và thời hạn xử lý.
8. **Kiểm tra giám sát:** xác nhận log có sự kiện MFA, enrollment, recovery và break-glass.
9. **Báo cáo:** ghi các luồng đạt, không đạt, ngoại lệ, owner và thời hạn khắc phục.

Kết quả mong muốn là mọi đường cấp quyền quản trị đều dựa trên bằng chứng xác thực đã được IdP tin cậy xác minh và ứng dụng kiểm tra đúng policy.

## 18. Bản ghi inventory cho MFA

MFA cũng là một phần của identity attack surface. Nên duy trì inventory về phương thức, policy, ứng dụng và trạng thái credential mà không lưu bí mật xác thực.

| Trường | Nội dung |
|---|---|
| Identity ID | Định danh tài khoản hoặc nhóm |
| Application | Ứng dụng và môi trường |
| Authentication policy | Policy MFA đang áp dụng |
| Required assurance | Mức bảo đảm cần thiết |
| Allowed methods | Phương thức được chấp nhận |
| Enrolled methods | Loại authenticator đã đăng ký |
| Recovery options | Cách khôi phục được phép |
| Step-up rules | Hành động yêu cầu xác thực lại |
| Federation source | IdP hoặc nguồn assertion |
| Exception | Ngoại lệ và thời hạn |
| Last review | Ngày rà soát |
| Owner | Chủ sở hữu nghiệp vụ và kỹ thuật |
| Evidence | Tham chiếu policy, log hoặc kết quả test |

Ví dụ dữ liệu minh họa:

~~~yaml
identity_group: cloud-administrators
application: cloud-management-console
environment: production
authentication_policy:
  required: true
  phishing_resistant: true
  max_authentication_age: 10m
allowed_methods:
  - webauthn
  - fido2_security_key
recovery:
  helpdesk_approval: required
  recovery_codes: single_use
step_up_actions:
  - iam_role_change
  - credential_creation
federation:
  provider: enterprise-idp
  required_claims:
    - issuer
    - audience
    - authentication_context
exception:
  active: false
owner: cloud-security
review_date: "2027-05-01"
~~~

Các giá trị chỉ mang tính minh họa. Policy thực tế cần được chủ sở hữu và bộ phận quản lý danh tính phê duyệt. Không lưu OTP seed, private key, recovery code hoặc token trong inventory.

## 19. Những sai lầm thường gặp

**Coi hai bước là hai yếu tố:** hai mật khẩu hoặc mật khẩu cộng câu hỏi bảo mật không tạo thành hai nhóm yếu tố độc lập.

**Coi mọi phương thức MFA tương đương:** SMS, email, TOTP, push và WebAuthn có mức chống phishing khác nhau.

**Chỉ kiểm tra màn hình đăng nhập:** enrollment, recovery, reset, API, SSO và session có thể tạo đường vòng.

**Tin trạng thái MFA do client gửi:** kết quả phải được xác minh và phát hành bởi thành phần tin cậy phía máy chủ.

**Không kiểm tra claim từ IdP:** ứng dụng cần xác minh token/assertion và cách diễn giải mức xác thực theo hợp đồng.

**Cho phép recovery quá dễ:** help desk hoặc email yếu có thể vô hiệu hóa lợi ích của MFA mạnh.

**Không thu hồi thiết bị cũ:** authenticator đã mất hoặc bị thay thế vẫn có thể được sử dụng nếu credential chưa bị thu hồi.

**Không chống push fatigue:** thông báo lặp có thể khiến người dùng chấp thuận nhầm.

**Dùng MFA thay cho phân quyền:** người dùng đã xác thực vẫn chỉ được thực hiện hành động trong quyền được cấp.

**Bỏ qua service account:** danh tính máy cần cơ chế xác thực riêng và quản lý credential theo vòng đời.

**Không ghi log hoặc ghi log cả bí mật:** thiếu sự kiện làm khó điều tra; ghi OTP, seed hoặc token lại tạo thêm rủi ro.

## 20. Checklist rà soát MFA verification

- [ ] Đã xác định ứng dụng, IdP, tenant và tài khoản trong phạm vi.
- [ ] Chính sách nêu rõ nhóm người dùng và hành động cần MFA.
- [ ] Hai yếu tố thuộc các nhóm độc lập theo thiết kế.
- [ ] Phương thức được chọn phù hợp mức rủi ro và yêu cầu chống phishing.
- [ ] Bằng chứng MFA được xác minh ở phía máy chủ.
- [ ] Kết quả được liên kết với đúng tài khoản, phiên và challenge.
- [ ] OTP có thời hạn, giới hạn thử và chống replay.
- [ ] Push có biện pháp giảm MFA fatigue.
- [ ] WebAuthn kiểm tra challenge, origin, RP ID và chữ ký.
- [ ] SSO token/assertion được kiểm tra issuer, audience, chữ ký và thời hạn.
- [ ] Claim MFA được diễn giải theo hợp đồng với IdP.
- [ ] Enrollment, replacement và revocation có xác minh và audit.
- [ ] Recovery code dùng một lần và được bảo vệ.
- [ ] Help desk recovery có xác minh, phê duyệt và thời hạn.
- [ ] Step-up áp dụng cho thao tác nhạy cảm và kiểm tra độ mới.
- [ ] API không tin header hoặc trường MFA do client tự khai báo.
- [ ] Workload identity có cơ chế xác thực máy phù hợp.
- [ ] Ngoại lệ có owner, biện pháp bù trừ và ngày hết hạn.
- [ ] Log không chứa OTP, seed, private key, recovery code hoặc token.
- [ ] Có cảnh báo và quy trình xử lý các sự kiện bất thường.
- [ ] Kiểm thử bao phủ login, SSO, recovery, enrollment, API và phiên.
- [ ] Kết quả được xác minh sau khi thay đổi policy.

## 21. Kết luận

MFA verification là một kiểm soát trọng yếu trong identity attack surface. Hệ thống phải xác minh bằng chứng từ các yếu tố độc lập, liên kết kết quả với đúng danh tính và phiên, đồng thời áp dụng policy nhất quán trên đăng nhập, SSO, API và hành động nhạy cảm.

Mức bảo vệ thực tế phụ thuộc vào toàn bộ vòng đời: enrollment, verification, step-up, recovery, replacement, revocation và monitoring. Ưu tiên phương thức chống phishing cho tài khoản có quyền cao, bảo vệ các đường recovery, xác minh assertion từ IdP và không tin trạng thái MFA do client tự khai báo. Kiểm thử có phạm vi và audit đầy đủ giúp tổ chức xác định điểm yếu, quản lý ngoại lệ và duy trì mức bảo đảm phù hợp.

## Thuật ngữ cần nhớ

- **MFA:** xác thực đa yếu tố bằng ít nhất hai nhóm yếu tố độc lập.
- **Authenticator:** thiết bị hoặc phương thức tạo bằng chứng xác thực.
- **TOTP:** mã dùng một lần được tạo từ bí mật chia sẻ và thời gian.
- **FIDO2/WebAuthn:** cơ chế xác thực khóa công khai có ràng buộc với relying party/origin.
- **Phishing-resistant authentication:** xác thực có cơ chế chống việc dùng thông tin xác thực trên website giả mạo.
- **Step-up authentication:** yêu cầu mức xác thực cao hơn cho hành động hoặc ngữ cảnh rủi ro.
- **Identity Provider (IdP):** hệ thống xác thực và phát hành assertion/token cho ứng dụng.
- **Relying Party (RP):** ứng dụng dựa vào kết quả xác thực từ IdP hoặc authenticator.
- **Recovery code:** mã dự phòng dùng để khôi phục quyền truy cập.
- **MFA fatigue:** lạm dụng yêu cầu push lặp lại để khiến người dùng chấp thuận nhầm.
- **Replay attack:** phát lại bằng chứng hoặc thông điệp đã được sử dụng.
- **Authentication assurance:** mức độ tin cậy của quá trình xác minh danh tính.
- **Break-glass account:** tài khoản khẩn cấp được kiểm soát và giám sát đặc biệt.

