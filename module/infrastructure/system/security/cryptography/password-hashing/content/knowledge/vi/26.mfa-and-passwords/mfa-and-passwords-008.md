# Đánh giá assurance

**Assurance** trong xác thực là mức độ tin cậy mà hệ thống có thể đặt vào kết luận **“người đang thực hiện yêu cầu đã chứng minh quyền kiểm soát những yếu tố xác thực cần thiết”**. Đây không phải một cờ `mfa_enabled=true`, cũng không đơn giản là số màn hình người dùng đã đi qua. Assurance phụ thuộc vào **loại bằng chứng**, độ độc lập và khả năng chống tấn công của các yếu tố, cách ràng buộc chúng với tài khoản/phiên/yêu cầu cụ thể, thời điểm xác thực gần nhất, mức độ rủi ro và cả **đường khôi phục hoặc fallback**.

Bài thuộc chương **MFA và password** của module `SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING`. Trong phạm vi module, password hashing bằng **Argon2id, bcrypt, scrypt hoặc PBKDF2**, salt riêng và chi phí tính toán phù hợp làm giảm hiệu quả của **dò đoán mật khẩu ngoại tuyến khi database bị lộ**. Nhưng ngay cả khi password hash được lưu rất tốt, mật khẩu vẫn có thể bị phishing, tái sử dụng hoặc đánh cắp từ thiết bị. **MFA, passkey và chính sách assurance** bổ sung lớp bảo vệ cho việc xác thực **trực tuyến** và các hành động nhạy cảm. Password hashing là cơ chế dẫn xuất/kiểm tra một chiều, không phải mã hóa mật khẩu để giải mã về sau.

> **Câu hỏi chính:** ở thời điểm thực hiện một hành động, **bằng chứng xác thực nào đã được server xác minh, nó chống được những đe dọa nào, có còn đủ mới, và có con đường yếu hơn để đạt cùng quyền không?** Đó là cách đánh giá assurance có ích cho thiết kế hệ thống.

## 1. Assurance khác “đúng mật khẩu” như thế nào?

Hãy xét ba tình huống:

1. **A:** Người dùng nhập mật khẩu đúng. Server xác minh hash Argon2id và cấp quyền.
2. **B:** Người dùng nhập mật khẩu đúng, rồi nhập TOTP từ một ứng dụng xác thực riêng.
3. **C:** Người dùng đăng nhập bằng passkey dùng WebAuthn, kiểm tra đúng challenge, origin, RP ID, chữ ký và yêu cầu xác minh người dùng cục bộ (*user verification*).

Ba tình huống có bằng chứng khác nhau. A chứng minh người gửi **biết hoặc có được mật khẩu**; B có thể chứng minh thêm quyền kiểm soát một authenticator riêng; C có thể cung cấp bằng chứng mật mã gắn với tên miền dịch vụ và thiết bị/authenticator. Tuy nhiên, đánh giá C còn phụ thuộc **passkey được tạo/lưu/đồng bộ ra sao** và chính sách khôi phục, không thể suy ra mức bảo đảm cao nhất chỉ từ nhãn “passkey”.

| Thuộc tính | Câu hỏi kiểm tra | Vì sao quan trọng? |
| --- | --- | --- |
| **Số và loại yếu tố** | Đã kiểm chứng mấy loại bằng chứng thực sự độc lập? | Hai yêu cầu gửi qua cùng một kênh bị chiếm chưa chắc tạo MFA mạnh |
| **Kháng phishing** | Bằng chứng có ràng buộc với domain/RP và phiên xác thực không? | Mật khẩu/TOTP có thể bị chuyển tiếp qua trang giả |
| **Kháng replay** | Một bằng chứng đã dùng có thể phát lại được không? | Mã OTP, assertion hoặc token có thể bị chiếm trong luồng |
| **Chống dò đoán** | Có giới hạn thử, khóa, KDF và phát hiện lạm dụng không? | Chặn đoán trực tuyến và bảo vệ mật khẩu lưu trữ |
| **Sức mạnh authenticator** | Khóa được bảo vệ ra sao, có yêu cầu xác minh người dùng không? | Một thiết bị hoặc cloud account bị chiếm có thể làm yếu bằng chứng |
| **Độ mới** | Lần xác thực/step-up gần nhất là khi nào? | Một phiên cũ có thể không đủ cho giao dịch nhạy cảm |
| **Khôi phục và fallback** | Nếu mất yếu tố chính, có đường khác dễ lạm dụng không? | Con đường yếu nhất có thể cho phép chiếm tài khoản |
| **Quyền sau xác thực** | Bằng chứng đủ cho xem hồ sơ hay đủ để đổi MFA? | Assurance phải tương xứng với hành động |

**Assurance là kết quả đánh giá cả quy trình**, không phải thuộc tính duy nhất của một hash, ứng dụng MFA hay màn hình login.

## 2. Phân biệt authentication assurance với identity proofing và federation

Ba khái niệm dễ bị gộp thành một:

| Khái niệm | Điều được đánh giá | Ví dụ |
| --- | --- | --- |
| **Identity proofing assurance** | Mức tin cậy rằng danh tính thật đã được kiểm tra/gắn đúng với tài khoản | Quy trình đối chiếu giấy tờ hoặc nguồn tin cậy khi mở tài khoản |
| **Authentication assurance** | Mức tin cậy rằng người đang dùng phiên chứng minh quyền kiểm soát authenticator đã liên kết | Mật khẩu, OTP, WebAuthn/passkey, MFA và reauthentication |
| **Federation assurance** | Mức bảo đảm khi bằng chứng xác thực được truyền từ identity provider sang relying party | SAML/OIDC, chữ ký assertion, audience, issuer, lifetime, policy |

Trong bộ tài liệu NIST SP 800-63, các lĩnh vực này thường được thảo luận qua **IAL (Identity Assurance Level)**, **AAL (Authenticator Assurance Level)** và **FAL (Federation Assurance Level)**. Một tài khoản đăng nhập bằng hai yếu tố mạnh **không tự chứng minh** tên và giấy tờ thật của người dùng đã được xác minh. Tương tự, identity proofing chặt lúc đăng ký **không tự nâng assurance** cho phiên đang đăng nhập bằng một mật khẩu bị lộ.

**Ghi chú về chuẩn:** tên mức AAL và các nguyên tắc là khung tham chiếu hữu ích; khi cần tuyên bố tuân thủ tiêu chuẩn, phải đối chiếu **phiên bản NIST SP 800-63 đang áp dụng, yêu cầu cụ thể, phạm vi triển khai và bằng chứng kiểm định**. Không dùng bảng minh họa trong bài này như chứng nhận AAL cho một sản phẩm.

### Ba mức AAL ở mức khái niệm

- **AAL1:** có yêu cầu xác thực cơ bản; có thể dựa trên một yếu tố theo quy tắc mức này.
- **AAL2:** yêu cầu sự bảo đảm cao hơn qua cơ chế đa yếu tố phù hợp và các kiểm soát giao thức/phiên theo tiêu chuẩn áp dụng.
- **AAL3:** yêu cầu nghiêm ngặt hơn, tập trung vào authenticator mật mã, bảo vệ khóa và khả năng chống tấn công phù hợp; **không suy từ việc “đã bật MFA”**.

Trong các hệ thống phải đạt AAL cụ thể, sự khác biệt giữa **passkey đồng bộ** và **khóa phần cứng kiểm soát chặt, không cho xuất private key** có thể quan trọng. Độ mạnh của WebAuthn trước phishing không đồng nghĩa mọi cách lưu khóa thỏa cùng yêu cầu về quản lý khóa và bảo đảm thiết bị.

## 3. Đánh giá độc lập của các yếu tố xác thực

Các yếu tố thường được phân loại là:

1. **Something you know:** bí mật người dùng biết, như password hoặc PIN khi phù hợp mô hình.
2. **Something you have:** quyền kiểm soát authenticator, như khóa bảo mật FIDO2 hoặc thiết bị giữ khóa TOTP.
3. **Something you are:** đặc điểm sinh trắc, thường được dùng để mở khóa authenticator cục bộ, không nên coi mẫu sinh trắc là một password có thể thay mới.

Hai bước xác thực **không nhất thiết** là hai yếu tố. Nhập password hai lần, trả lời câu hỏi bảo mật dựa trên thông tin có thể tìm được, hoặc nhận một mã về **cùng email đã bị chiếm** có thể không tạo ra mức độc lập mong muốn.

### Ví dụ đánh giá tính độc lập

| Phương án | Yếu tố/bằng chứng | Hạn chế cần kiểm tra |
| --- | --- | --- |
| Password + nhập lại password | Một yếu tố kiến thức lặp lại | Không phải MFA |
| Password + câu hỏi “Tên trường tiểu học?” | Hai dữ liệu kiến thức, thường dễ tìm | Không mặc định là yếu tố độc lập an toàn |
| Password + TOTP trên authenticator riêng | Thường là kiến thức + quyền kiểm soát authenticator | Có thể bị phishing và mã chuyển tiếp theo thời gian thực |
| Password + SMS code | Có thể thêm quyền kiểm soát số/kênh nhận, nhưng phụ thuộc viễn thông | SIM swap, chuyển số, chặn SMS, malware; không mặc định là lựa chọn mạnh |
| Password + push “Approve” | Có thể là thêm authenticator nếu được thiết kế đúng | Push fatigue, bấm nhầm, challenge không ràng buộc rõ |
| Password + WebAuthn security key | Password + bằng chứng mật mã sở hữu authenticator | Phải verify challenge, origin, RP ID và thuộc tính yêu cầu |
| Passkey với local user verification | Bằng chứng mật mã và xác minh người dùng cục bộ | Assurance còn phụ thuộc khóa/thiết bị, đồng bộ và recovery |

**Tính độc lập thực tế** quan trọng hơn số bước: nếu một kẻ tấn công chiếm được **cùng thiết bị, trình duyệt, email hoặc tài khoản đồng bộ** và kiểm soát mọi bước, mức bảo vệ tổng thể có thể thấp hơn điều thiết kế dự kiến.

## 4. Phishing resistance là một thuộc tính assurance quan trọng

Một trang giả có thể thu password và TOTP rồi **chuyển tiếp theo thời gian thực** tới dịch vụ thật. Vì vậy, password + TOTP có thể là MFA, nhưng **không tự kháng phishing**.

Ngược lại, WebAuthn/FIDO2 thường tạo assertion được **ràng buộc mật mã với relying party (RP)**, thách thức phiên (*challenge*) và thông tin origin. Một tên miền giả không thể đơn giản sử dụng authenticator để tạo assertion có hiệu lực cho RP ID của tên miền thật nếu verifier kiểm tra giao thức đúng.

```text
Mật khẩu + TOTP qua trang giả:
  Người dùng --> trang giả --> password + OTP --> dịch vụ thật
                            (có thể relay)

WebAuthn / passkey:
  Authenticator tạo chữ ký theo challenge + RP
  Dịch vụ chỉ nhận assertion hợp lệ cho RP ID/origin được phép
  => Kháng kiểu relay/phishing nhằm đổi tên miền nhận bằng chứng
```

### Điều server WebAuthn phải kiểm tra

- **Challenge** do server sinh bằng CSPRNG, gắn với giao dịch/phiên, hết hạn và chỉ được chấp nhận theo quy tắc phù hợp.
- **Origin** và **RP ID hash** đúng với danh sách được phép, không lấy tùy ý từ client làm dữ liệu tin cậy.
- **Chữ ký** xác minh được bằng public key đã đăng ký và credential ID được phép dùng với account.
- **User presence** và **user verification** theo chính sách hành động; không mặc nhiên xem cờ UV là bắt buộc hoặc đã đạt nếu verifier không yêu cầu.
- **Credential state:** tài khoản, trạng thái khóa/thu hồi, đặc tính authenticator và tín hiệu clone nếu áp dụng. Signature counter có thể không hữu ích hoặc không tăng trên nhiều authenticator; không dựa vào counter như bằng chứng duy nhất.
- **Challenge và kết quả** gắn với đúng luồng đăng nhập/step-up để không chấp nhận assertion cho giao dịch khác.

**Phishing-resistant không có nghĩa chống mọi kiểu chiếm tài khoản.** Nếu endpoint đã bị mã độc kiểm soát, phiên bị đánh cắp, tài khoản đồng bộ passkey bị chiếm hoặc luồng recovery yếu, attacker vẫn có thể tìm đường khác. Khả năng kháng phishing của **authenticator** chỉ là một thành phần trong assurance **của dịch vụ**.

## 5. Đánh giá một số phương thức MFA trong thực tế

| Phương thức | Mức kháng phishing | Rủi ro và giả định cần đánh giá | Lưu ý vận hành |
| --- | --- | --- | --- |
| **Password đơn lẻ** | Không | Dò đoán, phishing, reuse, keylogger | KDF + salt tốt chỉ bảo vệ hash lưu trữ |
| **Password + TOTP** | Không có origin binding như WebAuthn | Mã bị relay; thiết bị cùng chứa password và TOTP | Giới hạn lượt thử, chống dùng lại trong cửa sổ khi phù hợp |
| **Password + SMS OTP** | Không | SIM swap, mất số, chặn tin nhắn, yếu tố viễn thông | Không dùng cho mọi mức rủi ro; có lựa chọn mạnh hơn |
| **Password + push** | Phụ thuộc giao thức; nhiều push thường không kháng phishing | Push fatigue/approval bombing, người dùng bấm nhầm | Number matching/ràng buộc giao dịch giúp giảm một số rủi ro nhưng không tự thành WebAuthn |
| **Passkey/WebAuthn với UV** | Thường có tính kháng phishing theo RP ID/origin | Đồng bộ khóa, bảo vệ account sync, fallback/recovery | Chính sách UV, quản lý credential, đăng ký/thu hồi |
| **Hardware security key/WebAuthn** | Kháng phishing theo giao thức | Trộm khóa vật lý, backup key, quản lý attestation/policy | Có thể hỗ trợ assurance cao khi bảo vệ khóa và các yêu cầu khác đạt |
| **Recovery code** | Không mặc định kháng phishing | Nếu lộ mã, có thể bỏ qua yếu tố bị mất | Dùng một lần, lưu hash thích hợp, bảo quản ngoại tuyến |

Không nên viết “SMS OTP vô dụng” hoặc “TOTP chắc chắn không an toàn”. Chúng có thể **tăng an toàn đáng kể so với password đơn lẻ** trước nhiều tình huống. Nhưng so với WebAuthn/passkey được triển khai đúng, chúng có **khả năng chống phishing và phụ thuộc kênh** khác nhau. Assurance phải được đánh giá **theo mô hình đe dọa**, không theo quảng cáo “MFA đã bật”.

### Push fatigue có thể phá vỡ hai bước xác thực

Khi một người đã biết password của nạn nhân, họ có thể gửi nhiều yêu cầu push tới thiết bị của nạn nhân. Người dùng bị làm phiền, nhầm lẫn hoặc bấm “Approve” để dừng thông báo. Mitigation gồm:

- Giới hạn số challenge, hủy challenge cũ, rate limit và phát hiện lạm dụng.
- Hiển thị ngữ cảnh rõ ràng, number matching hoặc transaction binding phù hợp.
- Cho phép báo “Tôi không yêu cầu đăng nhập” và khóa challenge bất thường.
- Ưu tiên authenticator kháng phishing cho tài khoản/hành động rủi ro cao.

**Không** xem number matching là bằng chứng mọi kiểu relay đã được loại bỏ: người dùng vẫn có thể bị lừa đọc/gửi số hoặc phê duyệt yêu cầu không hiểu rõ.

## 6. Password hashing bảo vệ assurance ở đâu, và không ở đâu?

Đối với tài khoản dùng mật khẩu, server **không nên lưu plaintext hoặc ciphertext có thể giải mã** chỉ để so khớp. Thay vào đó, lưu password hash với thuật toán chuyên dụng, salt ngẫu nhiên riêng từ CSPRNG và tham số chi phí được hiệu chỉnh.

| KDF | Chi phí chính | Đóng góp cho an toàn của mật khẩu | Không giải quyết |
| --- | --- | --- | --- |
| **Argon2id** | Bộ nhớ, pass, song song | Làm thử hash ngoại tuyến đắt hơn trong nhiều mô hình phần cứng | Phishing, session theft, chiếm email recovery |
| **scrypt** | RAM/tính toán theo `N, r, p` | Tăng chi phí thử ngoại tuyến có tính memory-hard | OTP bị relay, MFA fatigue |
| **bcrypt** | Cost CPU, salt | Tăng chi phí thử ngoại tuyến | Phishing; còn cần xét giới hạn đầu vào 72 byte |
| **PBKDF2-HMAC** | Số vòng PRF/HMAC | Tăng công việc cho mỗi ứng viên khi dùng salt/cost phù hợp | Không memory-hard như Argon2id, không chống credential stuffing |

Password hash **không phải một authenticator thứ hai**: dù database dùng Argon2id với cost lớn, người dùng đăng nhập chỉ bằng một password vẫn dùng **một yếu tố**. Không “cộng điểm assurance” như thể tăng `memory_cost` biến password thành MFA.

Tuy nhiên, **KDF yếu vẫn là vấn đề** trong đánh giá tổng thể. Nếu database lộ và mật khẩu dễ đoán, attacker có thể thu password nhanh hơn rồi thử credential stuffing hoặc tấn công các luồng recovery. Vì vậy cần **KDF mạnh + salt riêng + mật khẩu khó đoán, duy nhất + MFA/passkey + rate limiting**.

### Vì sao salt không phải yếu tố MFA?

Salt là **tham số công khai** được lưu cùng password hash để các bản ghi cùng password thường có hash khác nhau. Nó không phải bí mật người dùng đang nắm, không chứng minh sở hữu thiết bị và không cung cấp một lượt xác thực thứ hai. **Pepper** nếu có cũng là secret phía server để tăng bảo vệ hash; pepper không trở thành yếu tố MFA của người dùng.

## 7. “Mức bảo đảm của phiên” là gì?

Một người có thể đăng nhập lúc 08:00 bằng password + TOTP, rồi giữ phiên đến 17:00. Đến cuối ngày, hệ thống muốn cho phép họ **đổi email khôi phục** hoặc **xóa security key**. Câu hỏi không chỉ là “phiên còn hạn không?” mà là:

- Xác thực ban đầu gồm những bằng chứng nào, được **server** kiểm chứng ra sao?
- Có còn trong **cửa sổ độ mới** mà policy cho phép với hành động này không?
- Phiên có dấu hiệu rủi ro mới như thiết bị/địa điểm bất thường, token bị sao chép hoặc đổi authenticator?
- Trong thời gian đó có sự kiện **reset mật khẩu, mất MFA, đổi email recovery** khiến ngữ cảnh assurance cần hạ cấp hoặc xác thực lại không?

Có thể biểu diễn ngữ cảnh phiên ở mức logic:

```json
{
  "session_ref": "internal-session-ref",
  "subject_ref": "internal-account-ref",
  "auth_time": "2026-11-29T08:00:00Z",
  "methods_verified": ["password", "webauthn_uv"],
  "phishing_resistant_proof": true,
  "policy_version": "auth-policy-v4",
  "assurance_profile": "mfa_phishing_resistant",
  "session_state": "active"
}
```

Đây là **mẫu dữ liệu minh họa**, không phải chuẩn JSON bắt buộc và không phải token xác thực thật. Các trường `methods_verified`, `auth_time`, `phishing_resistant_proof` và `assurance_profile` chỉ được **server tạo từ sự kiện xác thực đã kiểm chứng**, không chấp nhận client tự gửi chúng để lấy quyền.

**Assurance của phiên có thể thay đổi theo thời gian.** Cần áp dụng reauthentication/step-up, expiry, rotation/thu hồi token và kiểm soát các sự kiện làm mất lòng tin. Không suy rằng một cookie còn hiệu lực luôn đủ bằng chứng để thao tác có rủi ro cao.

## 8. Step-up authentication: bảo đảm tương xứng hành động

**Step-up** là việc yêu cầu người dùng cung cấp bằng chứng mạnh hơn hoặc mới hơn **khi thực hiện hành động nhạy cảm**, thay vì luôn bắt buộc mọi hành động có cùng mức xác thực.

| Hành động | Mức bảo đảm có thể chấp nhận theo policy ví dụ | Tại sao? |
| --- | --- | --- |
| Xem nội dung công khai | Không cần phiên | Không có thông tin tài khoản cần bảo vệ |
| Xem hồ sơ cá nhân không quá nhạy cảm | Phiên hợp lệ có xác thực phù hợp | Cần tránh lộ dữ liệu riêng |
| Xem dữ liệu tài chính/y tế hoặc tải dữ liệu lớn | Phiên đủ mới, MFA/step-up theo rủi ro | Tác động nếu phiên bị đánh cắp lớn |
| Đổi password từ phiên | Reauthentication đủ mới theo chính sách | Ngăn người chiếm phiên đổi credential dễ dàng |
| Thêm/xóa authenticator MFA/passkey | Bằng chứng mạnh/đúng kênh, có thể yêu cầu phishing-resistant | Thay đổi đường bảo vệ tương lai |
| Đổi email/số khôi phục | Step-up và kiểm tra rủi ro; thông báo kênh cũ khi phù hợp | Có thể mở đường chiếm quyền qua reset |
| Cấp quyền admin hoặc đổi cấu hình bảo mật | Bằng chứng bảo đảm cao, fresh và được audit | Phạm vi ảnh hưởng lớn |

**Bảng là ví dụ khung ra quyết định**, không phải quy định pháp lý. Chính sách cụ thể cần dựa vào tác động, mô hình đe dọa, thiết bị hỗ trợ và yêu cầu tổ chức.

### Step-up không có nghĩa chỉ hỏi lại mật khẩu

Nếu mật khẩu đã bị phishing và attacker có cookie phiên, việc hỏi lại **chính mật khẩu** có thể không chặn được. Một bước WebAuthn/passkey có kiểm tra user verification và ràng buộc RP/transaction phù hợp có thể cung cấp bằng chứng khác. Ngược lại, nếu hệ thống cấp đường “Không dùng được passkey? Nhận mã SMS để tiếp tục” ở cùng hành động nhạy cảm mà không đánh giá, **fallback có thể làm thấp assurance**.

### Độ mới của xác thực

Hệ thống có thể đặt thời hạn cho bằng chứng “fresh” theo hành động. Ví dụ, thao tác đổi MFA cần bằng chứng trong một cửa sổ ngắn hơn việc mở trang hồ sơ. Thời hạn **phải do policy định nghĩa** và tính từ sự kiện server đã xác minh, không chỉ từ lúc gia hạn cookie hoặc một timestamp do client tự báo.

## 9. Đừng nhầm assurance cao với “đã bật MFA”

Có những trạng thái cần phân biệt:

```text
ENROLLED:    Tài khoản đã đăng ký ít nhất một authenticator MFA.
AVAILABLE:   Authenticator có thể dùng ở luồng và môi trường hiện tại.
USED:        Một bằng chứng đã thực sự được trình trong lần xác thực này.
VERIFIED:    Server đã kiểm chứng bằng chứng đó theo đúng giao thức.
FRESH:       Sự kiện kiểm chứng còn trong cửa sổ được chính sách cho phép.
SUFFICIENT:  Bằng chứng + ngữ cảnh đáp ứng yêu cầu hành động hiện tại.
```

Một tài khoản có đăng ký security key không có nghĩa **phiên này đã dùng security key**; có thể người dùng đã đăng nhập bằng password + SMS. Nếu hệ thống dựa vào cờ `user.has_fido_key` để gắn `session.assurance="high"` mà không cần assertion WebAuthn thực sự, đó là **sai lầm phân quyền**.

Tương tự, xác minh MFA thành công ở phiên cũ không tự áp cho phiên mới; một “remember this device” cookie phải có **phạm vi, thời hạn, rủi ro và cơ chế thu hồi** rõ ràng.

## 10. Đánh giá assurance của quy trình khôi phục và fallback

**Đường yếu nhất có thể trở thành đường tấn công thuận tiện nhất.** Giả sử một tài khoản buộc đăng nhập bằng passkey, nhưng người nào biết ngày sinh và số điện thoại công khai có thể gọi hỗ trợ để “đổi email khôi phục”, rồi nhận link reset. Khi ấy, bất chấp passkey kháng phishing, kẻ tấn công có thể bỏ qua bằng một **luồng khôi phục yếu**.

| Đường vào | Bằng chứng | Nguy cơ cần kiểm soát |
| --- | --- | --- |
| Đăng nhập chính bằng passkey | Chữ ký WebAuthn gắn RP và challenge; UV theo policy | Key/device/sync account compromise, session theft |
| Fallback sang password + SMS | Password và quyền nhận tin nhắn | Phishing, SIM swap, reuse; có thể thấp hơn đường chính |
| Quên password qua email | Link reset entropy cao gửi tới mailbox | Mailbox compromise, link leakage, reset abuse |
| Mất MFA qua help desk | Xác minh danh tính thủ công và phê duyệt | Social engineering, insider abuse, thông tin dễ thu thập |
| Recovery code | Bí mật dự phòng do người dùng giữ | Mất cắp/sao chép code; phải dùng một lần và giới hạn |

### Nguyên tắc cho recovery assurance

1. **Đánh giá từng quyền thay đổi**, không gộp “reset password”, “gỡ MFA”, “đổi email recovery”, “thêm passkey” thành cùng một thao tác.
2. **Không tự xóa MFA khi password reset thành công.** Nếu mất MFA thật, cần quy trình recovery có bằng chứng/kiểm soát riêng.
3. Reset token phải là **bearer credential entropy cao**, có TTL, gắn account/purpose, **dùng một lần bằng transaction nguyên tử**, gửi qua kênh tin cậy và không log raw token.
4. Có **rate limiting, chống account enumeration, cảnh báo người dùng và thu hồi phiên/token** liên quan.
5. Các đường fallback cùng dẫn tới hành động rủi ro cao phải được đánh giá **tương xứng với assurance cần thiết**; không mặc nhiên cho một bước dễ bị chiếm thay mọi yếu tố mạnh hơn.
6. Hành động của support cần **phân tách quyền, audit phê duyệt, chống social engineering** và kênh thông báo độc lập khi phù hợp.

Mức assurance cần được đánh giá qua **toàn bộ vòng đời credential**, không chỉ ảnh chụp trang login lúc hệ thống hoạt động bình thường.

## 11. Assurance khi dùng passkey đồng bộ và khóa phần cứng

Một passkey có thể được:

- Giữ trong **authenticator/khóa bảo mật phần cứng** được quản lý chặt, khó hoặc không thể xuất private key theo thiết kế.
- **Đồng bộ** giữa thiết bị của người dùng thông qua một hệ sinh thái tài khoản và cơ chế bảo vệ của nhà cung cấp.
- Sử dụng trên thiết bị cá nhân, thiết bị chia sẻ hoặc môi trường có chính sách user verification khác nhau.

Các hình thức này đều có thể dùng WebAuthn và **kháng phishing theo RP ID/origin**, nhưng bảo đảm về **nơi lưu/khôi phục private key, khả năng export, bảo vệ account đồng bộ, quản lý thiết bị và tính liên tục quyền sở hữu** có thể khác.

### Những câu hỏi cần trả lời

1. Authenticator có bằng chứng **user verification (UV)** được server yêu cầu và kiểm tra không?
2. Khóa có phải **device-bound** hay có thể đồng bộ/khôi phục trên thiết bị khác? Điều đó ảnh hưởng policy assurance nào?
3. Hệ thống có thể biết nguồn gốc/authenticator class qua **attestation hoặc metadata** được kiểm tra không, hay chỉ **giả định** từ tên trình duyệt?
4. Người dùng có **backup authenticator** để không bị khóa tài khoản và tránh phải dùng recovery quá yếu không?
5. Nếu cloud account dùng để sync passkey bị chiếm, có cơ chế giám sát, thu hồi và notification nào?
6. Có hành động quan trọng nào đòi **credential cụ thể** hoặc mức bảo vệ khóa cao hơn phương thức thông thường không?

**Không nên khẳng định “mọi passkey đều đạt AAL3”** hoặc “passkey đồng bộ không an toàn”. Đánh giá phải xét yêu cầu cụ thể, đặc tính khóa và quy trình đăng ký/thu hồi/khôi phục, không dựa vào một nhãn sản phẩm.

## 12. Xác minh thực sự xảy ra trên server, không phải chỉ ở frontend

Một giao diện có thể hiển thị dấu tích “MFA thành công”, nhưng server không được dựa vào cờ frontend như `mfa_verified=true` hoặc `auth_level=2` do client gửi. Hệ thống cần state machine xác thực rõ:

```mermaid
flowchart TD
    A["Nhận yêu cầu đăng nhập"] --> B["Kiểm tra tốc độ và tính hợp lệ"]
    B --> C["Xác minh yếu tố ban đầu"]
    C -->|Sai| D["Lỗi xác thực chung, không lộ tài khoản"]
    C -->|Đúng| E["Tạo trạng thái xác thực tạm thời, giới hạn quyền"]
    E --> F{"Policy yêu cầu bằng chứng bổ sung?"}
    F -->|Có| G["Phát challenge gắn phiên/RP/mục đích"]
    G --> H["Server kiểm chứng bằng chứng bổ sung"]
    H -->|Sai/hết hạn| I["Không cấp quyền, giới hạn thử"]
    H -->|Đúng| J["Ghi nhận method/assurance đã VERIFIED"]
    F -->|Không| J
    J --> K{"Đủ assurance cho hành động?"}
    K -->|Không| L["Yêu cầu step-up hoặc từ chối"]
    K -->|Có| M["Cấp phiên/quyền đúng phạm vi"]
```

Một số nguyên tắc:

- Token phiên tạm cho MFA **không có quyền giống full session**; cần scope và TTL ngắn phù hợp.
- Challenge MFA/WebAuthn phải gắn với **đúng account, session, mục đích và thời hạn**, không thể lấy kết quả của challenge ở phiên khác.
- Không đánh dấu `mfa_verified` trước khi server kiểm chứng chữ ký/mã và cập nhật trạng thái một cách an toàn.
- Khi verification service hoặc kho MFA/KMS lỗi, phải **fail closed** với yêu cầu assurance chưa đạt; không tự bỏ qua bước MFA để “giữ login hoạt động”.
- Không phát lại hoặc sử dụng cùng một proof ngoài chính sách; với OTP/recovery code cần giới hạn số lượt thử, window và trạng thái sử dụng phù hợp.

**Thành công của password KDF chỉ là xác minh yếu tố password.** Việc tạo full session trước MFA rồi “đợi MFA sau” tạo đường vượt quyền nghiêm trọng.

## 13. Đánh giá assurance theo rủi ro thay vì chỉ đếm yếu tố

Một đánh giá có ích nên kết hợp **giá trị cần bảo vệ**, **năng lực đối tượng tấn công** và **độ tin cậy của bằng chứng**.

### Ma trận rủi ro minh họa

| Ngữ cảnh | Khả năng/tác động giả định | Chính sách assurance có thể cân nhắc | Giới hạn |
| --- | --- | --- | --- |
| Đọc trang công khai | Thấp | Không cần login | Không dùng auth nếu không cần |
| Người dùng truy cập hồ sơ cơ bản | Trung bình | Phiên xác thực, đánh giá rủi ro | Tùy dữ liệu riêng tư |
| Đăng nhập từ thiết bị mới, nguồn bất thường | Cao hơn bình thường | MFA, ưu tiên phishing-resistant; quan sát bổ sung | IP/location không phải bằng chứng tuyệt đối |
| Xuất dữ liệu nhạy cảm hàng loạt | Tác động cao | Step-up mới, quyền hạn rõ, audit | MFA không thay phân quyền |
| Đổi email/điện thoại recovery | Tác động cao và kéo dài | Bằng chứng đủ mạnh, thông báo và xem xét chờ | Tránh fallback thấp |
| Xóa MFA hoặc thay security key | Tác động rất cao | Strong step-up hoặc recovery có chính sách riêng | Không coi reset password là đủ |
| Truy cập console admin | Rủi ro tổ chức cao | Phishing-resistant MFA và kiểm soát thiết bị/phiên chặt | Phải có least privilege, review, audit |

Đây không phải bảng gán AAL pháp lý cho từng endpoint. Các tổ chức phải **định nghĩa nhu cầu assurance** dựa trên tác động tài chính, dữ liệu, quyền quản trị, quy định và rủi ro hoạt động.

### Đừng tự cộng điểm tùy ý

Một công thức kiểu:

```text
password = 1 điểm
TOTP = 1 điểm
SMS = 1 điểm
passkey = 3 điểm
=> tổng điểm >= 2 là "high assurance"
```

không chứng minh được độ độc lập, khả năng chống phishing hay bảo vệ khóa. Một kẻ tấn công chiếm cùng hộp thư hoặc thiết bị có thể vượt hai bước, và một đường khôi phục yếu có thể vô hiệu hóa nhiều lớp bảo vệ. Nếu dùng **risk score** cho phát hiện bất thường, phải phân biệt nó với **quyết định assurance** dựa trên bằng chứng và yêu cầu chính sách không được bỏ qua.

## 14. Mô hình chính sách: từ bằng chứng tới quyết định

Giả sử hệ thống có ba loại quyền do **chính sách nội bộ** định nghĩa:

- `basic`: phiên có xác thực hợp lệ, được dùng cho thao tác thường.
- `mfa`: phiên đã xác minh thêm authenticator độc lập phù hợp policy và còn mới.
- `phishing_resistant_fresh`: phiên có bằng chứng kháng phishing, được server kiểm tra, còn đủ mới cho hành động nhạy cảm.

Đây **không phải** mã thay thế cho các mức AAL của NIST. Tên profile chỉ dùng trong ví dụ kiến trúc.

### Mã giả Python: policy dựa trên bằng chứng đã được kiểm chứng

```python
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone


@dataclass(frozen=True)
class VerifiedAuthContext:
    subject_ref: str
    session_ref: str
    methods: frozenset[str]           # Server-verified, không lấy từ JSON client.
    phishing_resistant: bool         # Được suy từ verifier/giao thức.
    authenticated_at: datetime       # UTC, phía server.
    credential_version: int


def may_change_recovery_email(
    ctx: VerifiedAuthContext,
    *,
    now: datetime,
    current_credential_version: int,
) -> bool:
    # Policy minh họa: không phải cách tính AAL hay bảo đảm tuân thủ.
    if ctx.credential_version != current_credential_version:
        return False

    if ctx.authenticated_at.tzinfo is None:
        return False
    age = now - ctx.authenticated_at
    if not (timedelta(0) <= age <= timedelta(minutes=10)):
        return False

    if not ctx.phishing_resistant:
        return False
    if "webauthn_uv" not in ctx.methods:
        return False

    return True


# Trong hệ thống thật, ctx chỉ được tạo từ sự kiện xác minh ở server.
# Hàm này không nhận ctx hay methods trực tiếp từ client chưa tin cậy.
```

**Những điều ví dụ cố tình chưa làm:**

1. Không xác minh WebAuthn — việc đó phải do **verifier chuyên dụng**, bao gồm challenge, origin, RP ID, chữ ký và cờ cần thiết.
2. Không kiểm tra trạng thái phiên, quyền sở hữu tài khoản, thiết bị, recovery hold hay risk signals; những điều đó thuộc service nghiệp vụ và policy engine.
3. Không khẳng định `authenticated_at` luôn là thời điểm step-up mới nhất: có thể cần **lưu riêng timestamp cho từng phương thức** và từng scope xác thực.
4. Không định nghĩa `phishing_resistant=true` chỉ vì client báo có passkey; đây phải là kết quả đáng tin từ server.
5. Không giải quyết transaction đồng thời giữa bước xác thực và lần đổi credential tiếp theo; thao tác thực thi phải kiểm tra **credential version và quyền hiện tại** tại thời điểm commit.

Một implementation thực tế nên có **policy version rõ ràng, audit quyết định, thử nghiệm các đường fallback và test phân quyền**. Không đưa `methods` hay `assurance_level` vào quyền của client như dữ liệu tự khai.

## 15. Federation/SSO: có MFA tại IdP chưa chắc relying party biết đúng

Khi ứng dụng dùng một identity provider (IdP) qua OIDC/SAML, hệ thống ứng dụng thường **không trực tiếp nhìn thấy** password, WebAuthn challenge hoặc bước MFA mà IdP đã thực hiện. Nó cần một assertion/token **được xác minh** và thông tin mức xác thực nếu giao thức/profile cung cấp.

Những điểm cần đánh giá:

- Token/assertion có chữ ký/khóa, issuer, audience, thời hạn, nonce/state và các ràng buộc cần thiết được kiểm tra đúng không?
- `auth_time` có phản ánh lần xác thực thực sự và còn đủ mới cho hành động nhạy cảm không?
- `amr` (*Authentication Methods References*) hoặc `acr` (*Authentication Context Class Reference*) có được IdP phát hành có ý nghĩa rõ ràng theo **thỏa thuận giữa các bên** không?
- Ứng dụng có **ánh xạ đúng** policy IdP sang profile assurance nội bộ, hay chỉ thấy chuỗi `"mfa"` rồi cấp mọi quyền?
- IdP có đường **recovery/fallback yếu** hoặc cho phép bỏ MFA theo chính sách mà relying party không biết không?
- Có cơ chế yêu cầu **step-up/reauthentication** với IdP và kiểm tra phản hồi thực sự đáp ứng yêu cầu không?

**`amr=["mfa"]` không tự chứng minh phishing resistance**, và `acr` là chuỗi có ngữ nghĩa theo profile/thỏa thuận; không suy assurance chỉ từ tên claim. IdP cần cung cấp bằng chứng và cam kết đủ cho policy ứng dụng.

Ứng dụng không được lấy `amr` từ một JSON do client tự gửi hay từ ID token chưa xác minh chữ ký và claim. Nếu không có thông tin đủ, cần **xử lý như chưa đạt yêu cầu** hoặc thực hiện bước xác thực tăng cường phù hợp, không tự gán assurance cao nhất.

## 16. Assurance, session và việc thu hồi sau sự cố

Ngay cả sau khi xác thực mạnh, một số sự kiện có thể làm giảm lòng tin vào phiên:

1. **Password reset hoặc password change:** có thể tăng `credential_version` và thu hồi các phiên cũ/refresh token theo chính sách.
2. **Authenticator MFA/passkey bị xóa hoặc thay:** phiên đang dựa vào phương thức đã bị thay có thể cần đánh giá lại.
3. **Đổi kênh khôi phục:** hành động có tác động lâu dài, nên có audit và thông báo qua kênh phù hợp.
4. **Tín hiệu chiếm phiên:** token bị đánh cắp, truy cập từ ngữ cảnh nguy hiểm hoặc thiết bị không còn tin cậy có thể cần revoke/reauthenticate.
5. **Phát hiện mật khẩu bị lộ:** đặt lại mật khẩu và đánh giá lại trạng thái phiên/thiết bị.
6. **IdP thay đổi trạng thái:** disabled user, revoked assertion, mất MFA hoặc logout có thể cần được phản ánh vào ứng dụng tùy kiến trúc federation.

Không có một chính sách “thu hồi mọi phiên trong mọi tình huống” phù hợp tất cả sản phẩm. Nhưng hệ thống cần biết **khi nào một xác minh cũ không còn đủ đảm bảo** và phải có công cụ invalidate/revoke/session rotation nhất quán.

### Audit assurance decision

Nên ghi lại:

```json
{
  "event_type": "AUTH_ASSURANCE_EVALUATED",
  "subject_ref": "internal-account-ref",
  "action": "change_recovery_email",
  "policy_version": "auth-policy-v4",
  "decision": "step_up_required",
  "verified_method_classes": ["password"],
  "phishing_resistant_proof": false,
  "session_ref": "safe-correlation-ref"
}
```

Không log **mật khẩu, hash đầy đủ, TOTP, raw reset token, recovery code, passkey private key, cookie hay access token**. Bản ghi audit chỉ cần kết luận và bằng chứng đã kiểm chứng **ở mức metadata**, với quyền truy cập, thời hạn lưu và khả năng chống chỉnh sửa phù hợp. Tránh log IP, định danh hoặc thiết bị chi tiết quá mức nếu không có mục đích và chính sách bảo vệ dữ liệu.

## 17. Kiểm thử assurance bằng threat scenario

Không chỉ kiểm thử `login_succeeds=true`. Cần thử **tấn công đi vòng policy** trong môi trường được phép:

| Tình huống | Điều hệ thống cần bảo đảm |
| --- | --- |
| Password đúng, chưa hoàn thành MFA | Không cấp **full session** hoặc quyền nhạy cảm |
| Password đúng, TOTP sai | Không tính là MFA; giới hạn thử và bảo vệ thông báo lỗi |
| Tài khoản có passkey nhưng phiên đăng nhập bằng password | Không gán `phishing_resistant=true` chỉ vì đã đăng ký passkey |
| Token tạm MFA bị dùng gọi API admin | Bị từ chối do scope/assurance không đủ |
| Client sửa JSON `mfa_verified=true` | Server bỏ qua dữ liệu tự khai; dựa vào trạng thái đã xác minh |
| WebAuthn assertion sai origin/RP ID/challenge | Bị từ chối, không đánh dấu verified |
| OTP/passkey challenge bị phát lại | Bị từ chối theo chính sách replay/expiry |
| MFA đã đăng ký nhưng authenticator bị thu hồi | Không chấp nhận proof từ credential bị revoke |
| Session 24 giờ trước gọi API đổi recovery email | Yêu cầu **fresh step-up** nếu policy quy định |
| Người dùng mất passkey và yêu cầu fallback bằng SMS | Không tự cấp quyền mạnh hơn con đường SMS có thể chứng minh |
| Password reset thành công nhưng MFA vẫn bật | Không tự bỏ yêu cầu MFA; đánh giá session/token |
| Support override gỡ MFA không có phê duyệt | Từ chối và audit |
| IdP gửi `acr/amr` thiếu hoặc không tin cậy | Không tự nâng assurance; kiểm tra nguồn/claim |
| KDF/Redis/rate limiter/MFA verifier bị lỗi | **Fail closed** với quyền cần assurance; xử lý availability theo chính sách |
| Hai lần đổi credential đồng thời | Version/transaction không cho ghi đè mất trạng thái và đánh dấu assurance sai |

### Thực hành kiểm thử cho người thiết kế

Chọn một hành động như “đổi email khôi phục” và tạo ma trận: **phương thức xác thực ban đầu × độ mới × nguồn thiết bị × trạng thái MFA × recovery flow**. Với mỗi tổ hợp, ghi **quyết định mong muốn**, ranh giới phiên tạm/full, mã audit và hành vi khi từ chối. Chỉ sau khi có ma trận và policy rõ mới nên viết code điều kiện cấp quyền.

Nếu bài toán liên quan nhiều nhà cung cấp SSO/passkey, cần thử cả **sự khác nhau giữa các client authenticator** và policy của từng IdP, không chỉ happy path trên một trình duyệt.

## 18. Tình huống thực hành: passkey mạnh, fallback yếu

**Bối cảnh:** một ứng dụng quản trị yêu cầu passkey để đăng nhập vào dashboard. Các passkey được xác minh qua WebAuthn, origin/RP ID đúng và có user verification. Nhóm phát triển gắn nhãn hệ thống là “high assurance”. Tuy nhiên, quy trình “Mất thiết bị?” cho phép:

1. Nhập email công ty.
2. Nhận mã SMS tới số điện thoại đã đăng ký từ lâu nhưng chưa được xác nhận lại.
3. Dùng mã SMS để xóa toàn bộ passkey, đặt mật khẩu mới và đăng nhập ngay với quyền admin.

Không có cảnh báo tới kênh cũ, không có thời gian chờ, không yêu cầu thêm bằng chứng hoặc phê duyệt, và audit chỉ ghi `login_success`.

### Phân tích theo assurance

**Câu hỏi 1 — Login chính có phishing-resistant không?** WebAuthn được triển khai đúng có tính kháng phishing theo RP ID/origin. Điều này là một thuộc tính **tích cực** của luồng chính.

**Câu hỏi 2 — Toàn bộ hệ thống đã high assurance chưa?** Chưa thể khẳng định. **Fallback bằng SMS** có nguy cơ SIM swap/chuyển hướng mã, nhưng lại được phép **gỡ mọi passkey và cấp quyền admin**. Đó là đường đủ yếu để vô hiệu hóa lợi ích của luồng chính trước một số đối thủ.

**Câu hỏi 3 — Có nên cấm mọi recovery?** Không nhất thiết. Không có phương án khôi phục có thể khiến người dùng mất tài khoản vĩnh viễn hoặc đội hỗ trợ tự tạo “cửa hậu” không chính thức. Cần thiết kế **recovery assurance tương xứng**, ví dụ backup security key, recovery code dùng một lần, xác minh tăng cường và phê duyệt có kiểm soát cho tài khoản admin.

**Câu hỏi 4 — Điều gì nên audit?** Request khôi phục, loại bằng chứng đã dùng, policy/approval, thay đổi passkey, đổi password, credential version, session revocation, thông báo và quyết định cấp quyền admin. Không log raw SMS code, reset token hoặc password.

### Thiết kế cải thiện

- **Tách quyền khôi phục:** quyền đặt lại password không tự động bao gồm xóa MFA/passkey hoặc cấp full admin session.
- **Cung cấp backup authenticator** khi đăng ký; hướng dẫn người dùng lưu trữ an toàn.
- **Recovery theo rủi ro:** với admin, có thể yêu cầu thủ tục ngoài băng, phê duyệt độc lập, thời gian chờ, thông báo cho chủ tài khoản và các biện pháp khác phù hợp chính sách.
- **Bằng chứng bước cuối:** sau recovery, không cấp toàn bộ quyền nhạy cảm nếu policy vẫn đòi một yếu tố kháng phishing; có thể cần đăng ký authenticator mới trong luồng giới hạn trước khi cấp admin.
- **Session control:** thu hồi phiên/refresh token phù hợp, vô hiệu hóa recovery challenge còn lại, áp dụng credential version.
- **Audit đầy đủ** bằng event có cấu trúc, lưu nhất quán với thay đổi credential quan trọng.

### Bài học từ tình huống

**Đường đăng nhập mạnh không tự làm cả tài khoản mạnh.** Assurance phải xét những đường mà kẻ tấn công có thể dùng để đạt **cùng quyền**, bao gồm recovery, fallback, thao tác của support và phiên đã tồn tại. Một đường thay đổi authenticator yếu có thể quan trọng hơn cả việc tăng chi phí password KDF.

## 19. Những ngộ nhận phổ biến

**“MFA đã bật thì mọi phiên đều là MFA.”** Sai. Phải có bằng chứng đã được sử dụng và **server xác minh** trong lần xác thực hoặc step-up phù hợp.

**“Hai màn hình nhập liệu là hai yếu tố.”** Sai. Nhập password hai lần hoặc hỏi thêm thông tin kiến thức dễ đoán không tạo ra yếu tố độc lập.

**“Password + TOTP hoàn toàn kháng phishing.”** Không. TOTP có thể bị chuyển tiếp theo thời gian thực; WebAuthn có RP binding theo giao thức là đặc tính khác.

**“SMS OTP vô ích.”** Không phải lúc nào. Nó có thể tốt hơn password đơn lẻ trong nhiều bối cảnh nhưng chịu các rủi ro viễn thông và phishing; không mặc định phù hợp mọi mức assurance.

**“Mọi passkey đều đạt mức AAL cao nhất.”** Không. Cần đánh giá nơi lưu khóa, tính export/đồng bộ, user verification, yêu cầu chuẩn cụ thể và recovery.

**“Nếu user có security key thì cấp quyền mạnh dù phiên dùng SMS.”** Sai. Assurance áp cho **bằng chứng thực tế đã kiểm chứng của phiên**, không phải danh sách thiết bị đã đăng ký.

**“Tăng Argon2id memory cost là tăng yếu tố xác thực.”** Không. KDF bảo vệ password hash ngoại tuyến; nó không cung cấp một authenticator thứ hai cho người dùng.

**“Một email reset token có thể dùng để bỏ MFA vì đã đến đúng email.”** Không mặc định. Mailbox có thể bị chiếm; quyền thay MFA cần được đánh giá riêng theo rủi ro.

**“Chỉ cần reauthentication password ngay trước tác vụ là đủ.”** Không luôn đúng nếu password đã bị lộ. Các tác vụ nhạy cảm có thể cần proof mạnh hơn hoặc phishing-resistant.

**“Assertion của IdP có chữ mfa là đủ.”** Không. Phải xác minh token và hiểu ngữ nghĩa `amr/acr` theo profile, phương thức thực tế và policy IdP.

**“Phiên chưa hết hạn thì assurance luôn không đổi.”** Không. Credential reset, thay authenticator, rủi ro phiên và độ mới có thể đòi step-up hoặc thu hồi.

**“Nếu có risk score cao thì có thể bỏ qua kiểm tra WebAuthn.”** Không. Score là tín hiệu hỗ trợ quyết định, không thay bằng chứng mật mã hoặc điều kiện chính sách bắt buộc.

## 20. Checklist đánh giá assurance và câu hỏi tự kiểm tra

### Checklist kiến trúc

- [ ] Đã xác định **assurance cần thiết cho từng hành động**, không chỉ một nhãn “MFA enabled” toàn tài khoản?
- [ ] Phân biệt **IAL/identity proofing**, **AAL/authentication** và **FAL/federation** khi dùng tiêu chuẩn hoặc IdP?
- [ ] Liệt kê được yếu tố thực sự độc lập, giao thức xác minh và quyền kiểm soát authenticator?
- [ ] Đã xác định phương thức nào **phishing-resistant**, phương thức nào chỉ là OTP/push dễ relay?
- [ ] Với WebAuthn, server kiểm tra **challenge, origin, RP ID, chữ ký, UP/UV theo policy, credential/account binding**?
- [ ] Với passkey đồng bộ hoặc phần cứng, đã đánh giá bảo vệ khóa, khả năng export/khôi phục và yêu cầu assurance của hành động?
- [ ] Session chỉ có `methods_verified`/assurance do **server** cấp từ proof hợp lệ, không lấy từ client?
- [ ] Có **auth_time**, độ mới theo hành động, step-up và xử lý phiên tạm/full rõ ràng?
- [ ] Đã kiểm tra **mọi đường fallback, reset password, recovery code, gỡ MFA và support override** có thể đạt cùng quyền?
- [ ] Reset token có entropy CSPRNG cao, TTL, dùng một lần, gắn mục đích, không lộ log/URL bên thứ ba?
- [ ] Password hash dùng **Argon2id/scrypt/bcrypt/PBKDF2** với salt riêng và cost được benchmark; không lưu plaintext/ciphertext để so khớp?
- [ ] Login/MFA/recovery có rate limit, chống account enumeration, hạn chế KDF đồng thời và phát hiện lạm dụng?
- [ ] Có thu hồi/giảm assurance của phiên khi password reset, thay authenticator, thay kênh recovery hoặc có dấu hiệu chiếm phiên?
- [ ] Nếu dùng OIDC/SAML, đã xác minh token/assertion và ánh xạ `amr/acr/auth_time` theo thỏa thuận tin cậy?
- [ ] Có audit quyết định assurance, step-up, override và thay credential **không chứa password, token hay OTP**?
- [ ] Đã thử các nhánh lỗi, fallback, token tạm, race condition và tình huống phishing/chiếm email ở mức mô hình?

### Câu hỏi tự kiểm tra

1. Vì sao password hash Argon2id có salt riêng vẫn không biến đăng nhập bằng một password thành MFA?
2. Identity proofing assurance và authentication assurance trả lời hai câu hỏi khác nhau nào?
3. Hai màn hình yêu cầu nhập password và câu hỏi bảo mật có chắc tạo hai yếu tố độc lập không?
4. Tại sao password + TOTP có thể là MFA nhưng không có khả năng kháng phishing giống WebAuthn?
5. Những yếu tố nào của WebAuthn verifier tạo liên kết giữa bằng chứng, relying party và request hiện tại?
6. Vì sao không thể tự khẳng định mọi passkey đồng bộ hoặc mọi security key đều đạt cùng một AAL?
7. Một tài khoản có security key đăng ký nhưng phiên đăng nhập bằng SMS: assurance của phiên phải dựa vào đâu?
8. `auth_time` và `credential_version` giúp kiểm soát những rủi ro khác nhau nào khi step-up?
9. Nếu người dùng mất passkey, tại sao đường khôi phục yếu có thể làm giảm bảo đảm của cả hệ thống?
10. Có phải mọi lần đổi password đều được phép tự xóa MFA hoặc cấp phiên admin ngay không?
11. Khi một ứng dụng dùng IdP, `amr=["mfa"]` có tự chứng minh phiên đã kháng phishing không?
12. Tại sao cần giới hạn rate và concurrency KDF dù đã dùng MFA?
13. Điều gì phải xảy ra khi verifier MFA/KMS không sẵn sàng mà hành động bắt buộc cần MFA?
14. Bạn sẽ kiểm thử những trường hợp nào để bảo đảm session tạm không gọi được API nhạy cảm?
15. Trong ví dụ passkey mạnh nhưng fallback SMS có thể gỡ passkey, đâu là đường tấn công quyết định assurance thực tế?

**Ghi nhớ:** **đánh giá assurance là đánh giá bằng chứng xác thực đã thực sự được xác minh và toàn bộ những đường dẫn tới quyền truy cập**, không phải cộng điểm từ tên thuật toán hay cờ MFA. Password KDF với salt riêng giảm rủi ro dò đoán ngoại tuyến; MFA và passkey tăng lớp bảo vệ trước việc mật khẩu bị biết; các bước **phishing-resistant, fresh step-up, session binding, recovery mạnh, rate limiting và audit** giúp duy trì lòng tin trong vòng đời tài khoản. Muốn tuyên bố một mức AAL hoặc tuân thủ cụ thể, phải đối chiếu tiêu chuẩn, profile và bằng chứng triển khai thực tế, không suy từ nhãn sản phẩm.
