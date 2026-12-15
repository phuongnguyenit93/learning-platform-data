# Thiết lập xác minh hai bước và bảo vệ tài khoản Atlassian trong Bitbucket Cloud

> **Chương:** Bảo mật  
> **Module:** `COLLABORATION_BITBUCKET` — học tổ chức cộng tác phát triển trên Bitbucket qua workspace, Git repository, phân quyền, branch, pull request, code review, merge checks, Bitbucket Pipelines, webhook, runner và các biện pháp bảo mật để quản lý thay đổi mã và phát hành theo nhóm.  
> **Phạm vi:** Tài khoản **Atlassian** dùng đăng nhập **Bitbucket Cloud**; xác minh hai bước (**two-step verification — 2SV**, thường được gọi MFA/2FA), security keys, authenticator apps, passkeys, recovery, managed accounts/SSO, Git SSH/API tokens, CI/CD và vận hành an toàn. Không dùng hướng dẫn Bitbucket Server/Data Center để áp dụng cho Bitbucket Cloud. Thao tác thay đổi bảo mật của tài khoản thật phải do chính chủ hoặc quản trị viên có thẩm quyền thực hiện.

Một thành viên nhóm được mời review pull request ở repository `payment-api`. Kẻ tấn công lấy được mật khẩu tài khoản Atlassian của người này qua một trang đăng nhập giả mạo. Nếu tài khoản chỉ dùng mật khẩu, kẻ tấn công có thể truy cập Git source, tạo token, chỉnh CI hoặc lợi dụng quyền người dùng để tác động tới quy trình phát hành. Nếu tài khoản bật **xác minh hai bước (2SV)** và quản lý phương thức khôi phục đúng cách, mật khẩu bị lộ **không tự đủ** để đăng nhập tương tác.

Tuy nhiên, 2SV không phải “lá chắn tuyệt đối”: một token API bị lộ, phiên đăng nhập bị đánh cắp, hoặc một phiên xác minh bị phishing vẫn có thể gây sự cố. Do đó bài này kết hợp **bảo vệ đăng nhập**, **quản trị khóa/credential Git**, **phân quyền Bitbucket**, **bảo vệ CI** và **quy trình khôi phục**.

**Thông điệp cốt lõi:** Bật 2SV bằng phương thức mạnh, giữ **emergency recovery key** an toàn, bảo vệ tài khoản email và thiết bị, dùng **SSH hoặc API token có scope phù hợp** cho Git/CI, và kiểm tra quyền/phiên/token định kỳ. Không chia sẻ mật khẩu, mã OTP, QR chứa khóa TOTP, recovery key, passkey hoặc private SSH key cho bất cứ ai.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích tài khoản Atlassian dùng để truy cập Bitbucket Cloud, và vì sao 2SV bảo vệ đăng nhập tương tác.
2. Phân biệt **mật khẩu**, **authenticator app (TOTP)**, **SMS**, **security key làm bước thứ hai**, **passkey để đăng nhập không mật khẩu**, **emergency recovery key** và **API token**.
3. Xác định phương thức xác minh nào chống phishing tốt hơn, phương thức nào có rủi ro do SIM swap hoặc nhập mã vào trang giả.
4. Truy cập đúng **Atlassian account Security settings**, bật 2SV, thiết lập authenticator/security key và lưu recovery key.
5. Thêm phương thức dự phòng, thay thiết bị xác minh và thu hồi phương thức đã mất hoặc nghi bị lộ.
6. Đăng nhập bằng 2SV và phân biệt lỗi mã hết hạn, lệch thời gian hoặc sai tài khoản trong authenticator.
7. Hiểu cách khôi phục tài khoản **managed** khác tài khoản **không được tổ chức quản lý**.
8. Phân biệt chính sách Atlassian organization, **SAML SSO/MFA tại identity provider** và 2SV do cá nhân thiết lập.
9. Nhận diện tài liệu Bitbucket Cloud cũ còn nhắc **app passwords** và **SSH-only**, đối chiếu thay đổi thực tế năm 2026.
10. Chọn **SSH key** hoặc **HTTPS với scoped API token/Git Credential Manager** cho Git clone/fetch/push.
11. Giải thích vì sao API tokens và SSH keys **không tự nhận prompt 2SV** trong mỗi Git/API operation, và phải quản lý như bí mật có quyền.
12. Rà soát account sessions, recovery options, token scopes/expiry, Git credentials và quyền repository.
13. Xây kế hoạch khi mất điện thoại, mất security key, token bị lộ, thiết bị nhiễm mã độc hoặc nhân sự nghỉ việc.
14. Thiết kế checklist bảo mật người dùng, quản trị viên workspace/organization và pipeline maintainers.

**Điều kiện:** Có tài khoản Atlassian hợp lệ truy cập Bitbucket Cloud. Không cần quyền repository Admin để bật 2SV cho **tài khoản cá nhân**. Để enforce 2SV cho managed accounts phải là **organization admin** có quyền trên Atlassian Administration. Bài lab chỉ quan sát settings hoặc dùng thiết bị sandbox của chính mình; không vô hiệu hóa 2SV của người khác.

## 2. Tài khoản Atlassian, workspace và repository là ba phạm vi khác nhau

```text
Atlassian account (identity: human.user@example.test)
     │
     ├── Sign-in: password / 2SV / passkey / SSO
     │
     ├── Git access: SSH key hoặc HTTPS API token
     │
     └── App/API tokens and active sessions
                        │
                        ▼
                 Bitbucket Cloud
                        │
           ┌────────────┴────────────┐
           ▼                         ▼
    Workspace commerce-team     Workspace research-team
           │                         │
      Project/Repository         Other repositories
           │
      Permissions/PR/CI/deploy
```

**Atlassian account** xác nhận *người đang đăng nhập là ai*. **Workspace/repository permissions** quyết định *người đó có quyền làm gì*. **2SV** làm khó kẻ khác dùng mật khẩu bị lộ để đăng nhập, nhưng **không tự giảm quyền Write/Admin** của tài khoản sau khi người đó đã đăng nhập hợp lệ.

### 2.1. Các lớp bảo vệ không thay thế nhau

| Lớp | Câu hỏi được giải quyết | Ví dụ |
| --- | --- | --- |
| Identity sign-in | Có phải đúng chủ tài khoản không? | Password + security key |
| Recovery | Mất phương thức chính có phục hồi được không? | Emergency recovery key |
| Account/session | Phiên/token nào còn hoạt động? | Token audit, sign out |
| Repository access | Có được Read/Write/Admin? | Repository permissions |
| Branch protection | Có được push/merge nhánh quan trọng? | Branch restrictions |
| Pull request review | Có đủ approvals/checks? | Merge checks |
| CI credentials | Pipeline dùng được bí mật nào? | Scoped API tokens, secure variables |
| Deployment protection | Ai deploy production? | Deployment permissions và IAM |

Người dùng đã bật 2SV vẫn không nên có repository Admin ở mọi dự án nếu không phục vụ công việc.

## 3. Xác minh hai bước (2SV) hoạt động ra sao?

Trong một luồng đăng nhập thông thường:

```text
1. Mở trang Atlassian thật
               │
               ▼
2. Nhập email + password
               │
               ▼
3. Yêu cầu yếu tố xác minh thứ hai
   ├── Hardware security key
   ├── Authenticator app / TOTP code
   └── SMS code nếu phương thức này được phép
               │
               ▼
4. Xác minh hợp lệ → Tạo phiên đăng nhập
               │
               ▼
5. Truy cập Bitbucket theo quyền của account
```

2SV giảm nguy cơ **chỉ từ mật khẩu bị lộ**. Kẻ tấn công có mật khẩu nhưng không có yếu tố thứ hai có thể bị chặn ở bước 3.

### 3.1. “Hai bước” không đồng nghĩa “hai mật khẩu”

- **Điều bạn biết:** mật khẩu.
- **Điều bạn sở hữu:** security key hoặc thiết bị có authenticator.
- **Khóa mật mã gắn thiết bị:** passkey/security key dùng cơ chế khóa công khai/riêng và xác nhận hiện diện người dùng, tùy cách sử dụng.
- **Mã dự phòng:** recovery key giúp lấy lại quyền truy cập khi mất yếu tố thứ hai; phải được bảo vệ cực kỳ chặt.

Chỉ yêu cầu người dùng nhập mật khẩu **hai lần** không tạo ra xác minh hai yếu tố.

### 3.2. Điều 2SV không tự giải quyết

2SV không tự ngăn:

- Phishing theo thời gian thực lấy mã OTP để nhập ngay.
- Kẻ tấn công đánh cắp cookie/session đang đăng nhập.
- API token/SSH private key đã bị lộ.
- Malware hoặc extension độc hại trên thiết bị.
- Lạm dụng quyền bởi người đăng nhập hợp lệ.
- Direct push vào nhánh chưa bảo vệ.
- Secrets lộ trong pipeline logs/artifacts.

Vì vậy vẫn cần bảo vệ thiết bị, email, token, network và repository policies.

## 4. Lựa chọn phương thức xác minh: so sánh thực tế

| Phương thức | Bản chất | Ưu điểm | Rủi ro/giới hạn |
| --- | --- | --- | --- |
| **Security key** | Khóa phần cứng dùng trong quy trình 2SV | Chống phishing tốt, cần thiết bị thật | Mất/hỏng key, cần có backup |
| **Authenticator app** | Tạo mã TOTP ngắn hạn | Không phụ thuộc SMS hoặc sóng di động | Mã có thể bị phishing; mất thiết bị |
| **SMS** | Mã gửi qua số điện thoại | Dễ bắt đầu khi chưa có công cụ khác | SIM swap, social engineering, mất mạng |
| **Passkey** | Đăng nhập không mật khẩu bằng khóa gắn thiết bị/credential store | Phishing-resistant, thuận tiện | Không giống “security key làm 2SV”; tùy loại account/chính sách |
| **Emergency recovery key** | Mã khôi phục dự phòng, sử dụng một lần | Lấy lại tài khoản khi mất phương thức 2SV | Nếu bị lộ có thể vô hiệu hóa hàng rào khôi phục |
| **API token** | Credential cho Git/REST tự động | Scope được giới hạn, không cần OTP mỗi API call | Bị lộ là cấp quyền API trong phạm vi token |
| **SSH key** | Cặp khóa dùng xác thực Git SSH | Không cần gửi password mỗi lệnh Git | Private key bị lộ vẫn nguy hiểm |

**Khuyến nghị:** Với tài khoản có quyền quản trị hoặc phát hành, dùng **security key** làm phương thức chính nếu có thể, thêm một phương thức dự phòng riêng và bảo quản recovery key an toàn. Authenticator app là lựa chọn phổ biến khác. SMS chỉ nên là phương án hạn chế khi chưa thể dùng phương thức mạnh hơn.

## 5. Phân biệt security key cho 2SV và passkey

Hai cơ chế có thể cùng sử dụng thiết bị như YubiKey nhưng mục đích đăng nhập khác nhau.

### 5.1. Security key như bước xác minh thứ hai

Luồng tiêu biểu:

```text
Account email + password
        │
        ▼
Security key challenge
        │
        ▼
Touch / verify security key
        │
        ▼
Logged in
```

Ở đây security key **thay cho mã OTP ở bước thứ hai**.

### 5.2. Passkey cho passwordless sign-in

Luồng điển hình:

```text
Open Atlassian login
        │
        ▼
Select Passkey
        │
        ▼
Biometric / device PIN / hardware key confirmation
        │
        ▼
Signed in without typing account password
```

Theo Atlassian, passkeys là hình thức đăng nhập **không cần mật khẩu hoặc xác minh hai yếu tố riêng ở cùng luồng**. Điều này không có nghĩa passkeys là “bỏ qua an ninh”; chúng dựa trên mật mã khóa công khai và xác minh thiết bị, thường giảm phishing và password reuse.

### 5.3. Khả năng sử dụng passkeys tùy account

- Với account không được tổ chức quản lý, Atlassian Account Security settings có thể hiển thị **Passkeys → Create and manage passkeys**.
- Với **managed accounts**, organization admin có thể cho phép hoặc chặn passkeys trong authentication policy theo tài liệu Atlassian Administration; **mặc định bị chặn** theo hướng dẫn hiện hành.
- Nếu organization **enforce SSO**, passkey setting của Atlassian có thể không xuất hiện; thực hiện các phương thức đăng nhập được identity provider hỗ trợ.
- Không khẳng định mọi người dùng Bitbucket đều có nút passkey giống nhau.

**Quan trọng:** Việc sử dụng passkey để đăng nhập không đồng nghĩa một SSH key hoặc API token của Bitbucket biến thành passkey.

## 6. Chuẩn bị trước khi bật 2SV

### 6.1. Kiểm tra tài khoản và thiết bị

- [ ] Đã xác nhận đang dùng đúng Atlassian account (email và workspace).
- [ ] Tài khoản email khôi phục được bảo vệ bằng MFA riêng.
- [ ] Có mật khẩu mạnh, duy nhất, lưu trong password manager đáng tin cậy.
- [ ] Thiết bị xác minh (phone/security key) thuộc quyền kiểm soát của bạn.
- [ ] Có nơi an toàn để lưu **emergency recovery key**.
- [ ] Nếu dùng TOTP, giờ hệ thống của phone được đồng bộ tự động.
- [ ] Biết account thuộc loại managed hay unmanaged.
- [ ] Nếu cần, đã đăng ký phương thức dự phòng để không bị khóa ngoài khi mất một thiết bị.

### 6.2. Kiểm tra Git/CI trước thay đổi đăng nhập

Nếu tài khoản đang dùng:

- HTTPS clone/push với **account password** trong công cụ cũ;
- Git Credential Manager;
- SSH key local;
- CI/CD clone source hoặc gọi Bitbucket REST API;
- Atlassian API tokens hoặc token do tổ chức cấp;

hãy kiểm kê từng luồng. **2SV bảo vệ interactive login**, nhưng công cụ tự động cần **credential được hỗ trợ** như SSH hoặc API token/OAuth — không thể chờ nhập mã OTP từ người dùng trong mỗi lần build.

### 6.3. Không yêu cầu đổi mọi công cụ sang SSH một cách mù quáng

Một số trang Bitbucket Cloud 2SV lâu năm vẫn mô tả “chỉ dùng SSH” hoặc “app passwords”. Từ năm 2026, Bitbucket Cloud có hỗ trợ Git qua **HTTPS với scoped API tokens/Git Credential Manager**; app passwords cũ đã bị loại bỏ. Khi thiết kế mới, dùng hướng dẫn authentication hiện hành thay vì copy nguyên văn trang cũ.

## 7. Bật 2SV từ trang bảo mật tài khoản Atlassian hiện hành

Atlassian hướng dẫn truy cập trang:

```text
https://id.atlassian.com/manage-profile/security
```

### 7.1. Quy trình người dùng cá nhân

1. Mở địa chỉ Security bằng cách tự gõ hoặc từ trang Atlassian chính thức; không bấm link đáng ngờ trong email.
2. Đăng nhập đúng tài khoản Atlassian.
3. Chọn **Manage two-step verification**.
4. Khi được yêu cầu, nhập mật khẩu vào trang chính thức rồi chọn **Set up**.
5. Chọn một phương thức được hệ thống hiển thị, ưu tiên **Security key** hoặc **Authenticator app**.
6. Làm theo hướng dẫn để đăng ký và xác nhận phương thức.
7. Lưu **emergency recovery key** ở nơi an toàn, không lưu trên desktop hoặc trong repository.
8. Nếu được phép, thêm phương thức dự phòng thứ hai.
9. Đọc lại cài đặt và xác nhận 2SV hiển thị đã bật.
10. Kiểm tra lần đăng nhập tiếp theo bằng phương thức mới trên thiết bị bạn kiểm soát.

Atlassian có thể giữ bạn đăng nhập ở thiết bị hiện tại và **có thể đăng xuất ở các thiết bị khác** khi bật 2SV. Đừng coi việc browser còn đăng nhập là bằng chứng 2SV chưa bật.

### 7.2. Vì sao trang Settings ở Bitbucket có thể khác?

Trang **Bitbucket Personal settings → Two-step verification** còn được mô tả trong tài liệu Bitbucket Cloud cũ. Nhưng Atlassian Account Security là điểm chuẩn hiện đại cho **tài khoản đăng nhập**. Giao diện có thể thay đổi theo loại tài khoản/managed policy; nếu menu Bitbucket không giống screenshot, dùng trang account security và các hướng dẫn hiện hành.

### 7.3. Xác minh hoàn tất mà không tiết lộ bí mật

Bạn chỉ cần xác minh:

```text
Two-step verification: Enabled
Methods: Security key / Authenticator app (tùy loại)
Emergency recovery key: Stored securely (không tiết lộ nội dung)
```

Không gửi QR code, khóa bí mật TOTP, OTP hiện tại hoặc recovery key cho giảng viên, đồng nghiệp hoặc bộ phận hỗ trợ qua chat.

## 8. Thiết lập authenticator app: TOTP

Authenticator app dùng một **khóa bí mật** được đăng ký lúc setup để tạo mã một lần dựa trên thời gian. Các app thường được Atlassian nhắc tới gồm Google Authenticator, Authy và Duo.

### 8.1. Quy trình

1. Cài ứng dụng xác thực đáng tin cậy trên thiết bị được bảo vệ.
2. Trong **Manage two-step verification**, chọn **Enable authenticator app**.
3. Xem QR code do trang Atlassian chính thức hiển thị.
4. Quét QR bằng authenticator; không chụp màn hình rồi gửi lên dịch vụ khác.
5. Chọn mục Atlassian trong ứng dụng.
6. Nhập mã hiện tại theo hướng dẫn, xác minh thành công.
7. Kiểm tra 2SV enabled và lưu emergency recovery key.
8. Nếu đổi thiết bị, chuẩn bị lại các phương thức dự phòng trước khi xoá authenticator cũ.

### 8.2. TOTP hoạt động như thế nào?

```text
Secret seed (được chia sẻ khi setup)
            +
       Current time
            │
            ▼
      Temporary OTP
            │
     User enters code
            │
            ▼
    Atlassian verifies
```

Mã đổi sau một khoảng ngắn. Nếu **thời gian trên điện thoại bị sai**, mã có thể bị từ chối dù bạn đang nhìn đúng tài khoản.

### 8.3. Những lỗi thường gặp

- Đang xem mã của một account Atlassian khác trong cùng app.
- Copy mã có dấu cách hoặc thêm ký tự không cần thiết.
- Mã đã hết hạn khi nhập.
- Đồng hồ hệ thống lệch.
- Quét một QR code cũ sau khi quy trình setup đã được tạo lại.
- Một phần mềm không đáng tin lưu hoặc đồng bộ seed TOTP ra ngoài.

**Không khắc phục bằng cách yêu cầu người dùng gửi mã OTP cho người khác.** Nếu cần hỗ trợ, chỉ yêu cầu mô tả lỗi, không thu thập mã.

## 9. Thiết lập hardware security key

Hardware security key là phương thức 2SV mạnh nhờ cơ chế xác minh gắn với website và thiết bị.

### 9.1. Các bước

1. Vào **https://id.atlassian.com/manage-profile/security**.
2. Mở **Manage two-step verification**.
3. Nếu được yêu cầu, nhập password để **Unlock settings**.
4. Chọn **Enable security key** hoặc **Register new key**.
5. Đặt tên có nghĩa như `primary-usb-key` (không ghi serial nhạy cảm).
6. Chọn **Register key**.
7. Làm theo hướng dẫn của browser/OS để kết nối, chạm hoặc xác nhận key.
8. Xác nhận tên key xuất hiện trong danh sách đã đăng ký.
9. Nếu có thể, thêm một key dự phòng **không để cùng túi với key chính**.
10. Lưu recovery key ở nơi an toàn, kiểm tra kế hoạch khi mất cả keys.

### 9.2. Khi nào security key đặc biệt hữu ích?

- Repository administrators.
- Workspace/organization admins.
- Release managers có quyền triển khai production.
- Người có quyền quản lý API tokens, OAuth consumers hoặc CI credentials.
- Tài khoản có khả năng tiếp cận mã nguồn, bí mật hoặc dữ liệu nhạy cảm.

### 9.3. Tránh nhầm ba loại “key”

| Tên | Dùng để làm gì? | Có thể thay thế nhau không? |
| --- | --- | --- |
| Hardware security key / FIDO key | Xác minh đăng nhập | Không phải Git SSH private key |
| SSH private key | Xác thực Git qua SSH | Không dùng làm 2SV cho Atlassian login |
| API token | Xác thực Git HTTPS / REST theo scope | Không yêu cầu nhập OTP mỗi API call |

Không bao giờ copy hardware key recovery material hoặc SSH private key vào Bitbucket repository.

## 10. SMS: lựa chọn hạn chế và rủi ro

Theo hướng dẫn Atlassian Account, **SMS chỉ có sẵn khi đang thiết lập phương thức 2SV đầu tiên**. Để chọn, giao diện có thể ghi **Limited security option → Get started with SMS**.

### 10.1. Vì sao yếu hơn?

- **SIM swap:** kẻ tấn công chiếm quyền số điện thoại.
- **Phishing:** mã SMS có thể bị nhập vào trang đăng nhập giả.
- **Mất sóng/roaming:** không nhận mã khi cần.
- **Số bị tái cấp phát:** thay đổi chủ số điện thoại có thể ảnh hưởng recovery.
- **Social engineering:** kẻ gian gọi điện yêu cầu đọc OTP.

Do đó Atlassian khuyến nghị dùng phương thức khác tốt hơn, chỉ chọn SMS nếu không có lựa chọn phù hợp.

### 10.2. Nếu đang dùng SMS

- Bảo vệ tài khoản nhà mạng bằng PIN hoặc chính sách tương ứng.
- Chuyển sang authenticator/security key khi có điều kiện.
- Không đưa số điện thoại và mã xác minh vào issue/PR comment.
- Thiết lập phương thức dự phòng được hỗ trợ.
- Khi mất quyền kiểm soát số, xử lý như sự cố account security.

## 11. Emergency recovery key: chìa khóa khôi phục cuối cùng

Atlassian Account hướng dẫn tạo **emergency recovery key** khi bật 2SV. Đây là phương án lấy lại quyền truy cập nếu không còn security key, điện thoại hoặc authenticator.

### 11.1. Một recovery key chỉ dùng được một lần

Theo Atlassian Account hiện hành:

1. Tới màn hình yêu cầu bước thứ hai.
2. Chọn **Use recovery key**.
3. Nhập emergency recovery key đã lưu.
4. Sau khi dùng hợp lệ, hệ thống cấp **recovery key mới** vì key cũ chỉ dùng một lần.
5. **Lưu key mới**, không tiếp tục dựa vào key cũ.

**Không nhầm với tài liệu Bitbucket cũ nói về một tập “6 recovery codes”.** Giao diện/tài khoản Atlassian hiện đại có quy trình emergency recovery key một lần và cấp key mới; hãy dùng hướng dẫn chính thức đang xuất hiện trên account của mình.

### 11.2. Lưu recovery key thế nào?

Nên:

- Ghi vào password manager được bảo vệ bằng phương thức mạnh, hoặc kho lưu trữ bảo mật được tổ chức chấp thuận.
- Cân nhắc bản in được cất ở nơi vật lý an toàn nếu phù hợp policy.
- Đảm bảo người có quyền sử dụng có thể truy cập trong trường hợp mất thiết bị chính.
- Kiểm soát sao chép, đồng bộ và khả năng người khác đọc.
- Khi nghi lộ, thay recovery key khi còn đăng nhập được.

Không:

- Commit vào Git, đưa vào `README.md`, `.env` hoặc `bitbucket-pipelines.yml`.
- Đưa vào ticket công khai, PR comment hoặc screenshot.
- Gửi qua email/chat thông thường cho người khác.
- Đặt trong build artifact, cache hoặc Jenkins logs.
- Lưu duy nhất trên đúng chiếc điện thoại đang dùng làm authenticator.

### 11.3. Tạo recovery key mới khi còn đăng nhập

Tại **Manage two-step verification → Create new emergency recovery key**, làm theo hướng dẫn rồi lưu key mới. Atlassian nêu rõ việc tạo key mới **thay thế key cũ**.

## 12. Đăng nhập khi đã bật 2SV

### 12.1. Với security key

```text
Email + password
     │
     ▼
Browser prompts for registered security key
     │
     ▼
Connect/touch/confirm key
     │
     ▼
Atlassian signs you in
```

Cần trình duyệt và thiết bị phù hợp. Nếu key không được nhận, thử browser hỗ trợ phiên bản mới, kiểm tra key đã đăng ký đúng account hay không và dùng backup/recovery khi cần.

### 12.2. Với authenticator hoặc SMS

```text
Email + password
     │
     ▼
Enter current code from registered method
     │
     ▼
Valid code → session created
```

Không coi mọi yêu cầu OTP bất ngờ là hợp lệ. Nếu một cuộc gọi nhờ đọc mã “để hỗ trợ đăng nhập”, **từ chối**. Chỉ nhập OTP vào trang đăng nhập chính thức bạn chủ động truy cập.

### 12.3. Với passkey

Passkey là một **sign-in method riêng**, thường không cần nhập password trước như 2SV truyền thống. Nếu account/organization cho phép, chọn **Passkey** ở trang login Atlassian và xác minh bằng biometric/PIN/security key theo hướng dẫn.

Không nhầm việc login bằng passkey với việc đã thêm một authenticator app dự phòng; kiểm tra riêng các phương thức recovery.

## 13. Managed account và unmanaged account

### 13.1. Unmanaged account

Tài khoản không được organization quản lý thường cho phép chủ tài khoản trực tiếp:

- Bật 2SV.
- Đăng ký security key/authenticator.
- Quản lý recovery key.
- Kiểm tra Passkeys nếu có.
- Khôi phục tài khoản theo luồng email và hỗ trợ Atlassian.

Owner phải chịu trách nhiệm chính về password, recovery email và phương thức dự phòng.

### 13.2. Managed account

Organization admin có thể xác nhận domain và quản lý danh tính người dùng theo **Atlassian Administration**. Với managed account, một số thiết lập được quyết định bằng **authentication policies**.

Tổ chức có thể:

- Yêu cầu 2SV.
- Định nghĩa password/session policies.
- Cho phép hoặc chặn third-party login/passkeys theo tính năng.
- Quản lý các điều kiện của API tokens trong phạm vi chính sách được hỗ trợ.
- Cấu hình SAML SSO nếu có gói/entitlement.
- Hỗ trợ reset 2SV theo quy trình xác minh danh tính.

**Quản lý tài khoản không đồng nghĩa được quyền yêu cầu người dùng gửi OTP/recovery key cho admin.** Admin sử dụng quy trình reset có audit và xác minh, không thu thập mật mã của người dùng.

### 13.3. Ma trận trách nhiệm

| Việc | Chủ tài khoản | Organization admin | Repository admin |
| --- | --- | --- | --- |
| Thiết lập phương thức 2SV cá nhân | Có | Hướng dẫn/chính sách | Không thay mặt |
| Lưu emergency recovery key | Chủ tài khoản | Không xin key | Không xin key |
| Bắt buộc 2SV cho managed users | Không | Có, trong policy | Không |
| Đặt MFA cho IdP khi SSO | Theo hướng dẫn IdP | IdP/identity admins | Không |
| Reset 2SV managed user | Yêu cầu hỗ trợ | Theo quy trình có thẩm quyền | Không tự thực hiện |
| Cấp Git repo Write/Admin | Theo workflow | Tùy org | Có nếu đủ quyền |
| Quản lý branch restrictions/merge checks | Không mặc nhiên | Tùy cấu hình | Có nếu đủ quyền |
| Rotate CI secrets/token | Owner liên quan | Hỗ trợ theo quyền | Repo/CI maintainers phù hợp |

## 14. Enforce 2SV bằng authentication policy

Atlassian Support mô tả **organization admin** có thể yêu cầu 2SV cho managed users trên Atlassian Cloud; không nhất thiết cần mua Guard Standard chỉ để đặt **Mandatory 2SV trong một policy**. Tuy nhiên, tạo **nhiều authentication policies** hoặc một số tính năng nâng cao có thể cần **Atlassian Guard Standard**.

### 14.1. Quy trình admin

1. Vào **admin.atlassian.com** và chọn organization đúng.
2. Chọn **Security → User security → Authentication policies**.
3. Chọn policy áp dụng cho managed accounts mục tiêu.
4. Chọn **Edit**.
5. Trong Settings, chọn **Mandatory for two-step verification**.
6. Lưu thay đổi.
7. Kiểm tra danh sách **Directory → Managed accounts**.
8. Lọc **Two-step verification → Not enabled** để tìm người chưa bật.
9. Gửi hướng dẫn nội bộ cho người dùng về enrollment/recovery.
10. Theo dõi những người chưa hoàn tất, không yêu cầu họ chuyển mã OTP cho admin.

### 14.2. Cẩn trọng trước khi enforce

- Admin phải tự bật bảo vệ tài khoản của mình và có recovery plan.
- Kiểm tra managed users có điện thoại/security key hợp lệ.
- Tổ chức nên có quy trình helpdesk khi mất thiết bị.
- Với nhiều policies, thử trước trên nhóm nhỏ phù hợp.
- Xác minh khả năng truy cập của tài khoản khẩn cấp hoặc identity quản trị.
- Kiểm tra tác động tới user sessions và các ứng dụng tích hợp.

Atlassian cho biết khi enforce, người dùng **không nhất thiết bị đăng xuất ngay**; việc đăng ký 2SV sẽ được yêu cầu khi họ đăng nhập lần tiếp theo.

## 15. SSO: đặt MFA ở identity provider, không ở sai lớp

### 15.1. SAML SSO thay đổi nơi quản trị xác minh

Nếu organization enforce **SAML single sign-on**:

```text
User opens Bitbucket
       │
       ▼
Atlassian redirects to organization IdP
       │
       ▼
IdP passwordless / MFA policy
       │
       ▼
Successful identity assertion
       │
       ▼
Atlassian / Bitbucket session
```

Theo Atlassian, khi **SSO được enforce**, 2SV phải được thiết lập tại **identity provider (IdP)** thay vì trong authentication policy của Atlassian.

Ví dụ IdP có thể là Microsoft Entra ID, Okta hoặc dịch vụ tương ứng theo cấu hình tổ chức. Không thể tự suy ra từ Bitbucket UI phương thức MFA mà IdP đang áp dụng.

### 15.2. Những câu hỏi admin phải trả lời

- Ai thuộc nhóm SSO? Có users ngoài IdP bị khóa không?
- IdP có bắt buộc phishing-resistant MFA cho admins không?
- Break-glass accounts được bảo vệ và kiểm toán thế nào?
- Khi nhân sự nghỉ việc, phiên Atlassian/IdP và tokens được xử lý ra sao?
- Session timeout và conditional access có tương ứng rủi ro không?
- Có tài khoản service tích hợp nào không nên đăng nhập tương tác không?

### 15.3. Không áp SSO lên người chưa nằm trong IdP

Atlassian cảnh báo nếu enforce SSO cho users chưa có tài khoản tương ứng ở IdP, họ **không đăng nhập được**. Phải kiểm tra nhóm thành viên, tạo policy hợp lệ cho ngoại lệ được duyệt và có kế hoạch rollback thay đổi policy.

## 16. Passkeys cho managed users: chính sách hiện hành

Trong Atlassian Administration:

```text
Security → User security → Authentication policies
        → Edit policy → Authentication method → Passkeys
```

Theo tài liệu quản trị hiện hành:

- Passkeys **mặc định bị chặn** cho managed users.
- Organization admin có thể **Allow passkeys** hoặc **Block passkeys** nếu tính năng áp dụng.
- Khi policy **enforce SSO**, setting passkey của Atlassian không hiển thị.
- Nếu admin chặn passkeys sau này, các phiên đăng nhập đang hoạt động không tự bị kết thúc; có thể cần **Reset sessions** theo quy trình chính thức.

Một trang hướng dẫn account riêng có thể mô tả passkeys chỉ dành cho unmanaged accounts. Vì sản phẩm và chính sách đã phát triển, hãy coi **UI thực tế và authentication policy hiện hành** là căn cứ cho managed accounts thay vì khẳng định cứng mọi tài khoản đều có hoặc đều không có tính năng.

## 17. Bitbucket Cloud 2SV và tài liệu cũ: tránh những hướng dẫn lỗi thời

Trang **Enable two-step verification** của Bitbucket Cloud được viết cho quy trình cũ từng nói:

- Dùng SSH để tương tác repository sau khi bật 2SV.
- Ứng dụng bên thứ ba dùng app password.
- Có nhiều recovery codes dùng theo cơ chế cũ.

Nhưng với mốc **15/12/2026**:

1. **App passwords mới không còn được tạo từ 09/09/2025.**
2. **App passwords còn lại đã bị vô hiệu hóa vào 09/06/2026.**
3. **Bitbucket Cloud API tokens có scopes** là phương án thay thế cho Git HTTPS/REST và tích hợp.
4. Git qua **SSH keys** vẫn được hỗ trợ.
5. **Git Credential Manager** là phương án khác để quản lý xác thực HTTPS.
6. Tài khoản Atlassian hiện hướng dẫn **emergency recovery key một lần** ở trang security.
7. Passkey và SSO có thể thay đổi luồng interactive login.

**Không thực hiện theo đoạn tài liệu cũ “tạo app password” trên năm 2026.** Khi các trang Atlassian khác nhau về hành vi, ưu tiên hướng dẫn **hiện hành đúng sản phẩm và phương thức xác thực**, không phỏng đoán.

## 18. Git qua SSH sau khi bật 2SV

SSH là cách thực tế để Git client truy cập Bitbucket Cloud mà không cần nhập mật khẩu và OTP cho mỗi lần fetch/push.

### 18.1. Hai phần của SSH key

```text
SSH public key  → Đăng ký vào Bitbucket Cloud account
SSH private key → Chỉ giữ trên máy của chủ account, có thể bảo vệ bằng passphrase
```

**Public key không phải bí mật. Private key là bí mật.** Không upload private key lên Bitbucket, không chụp ảnh hoặc đưa vào CI logs.

### 18.2. Kiểm tra cặp khóa trên máy cá nhân

Các lệnh dưới đây là ví dụ để người học **tự chạy trên máy của mình nếu cần**. Không chạy trong shared production runner; không ghi đè khóa đã tồn tại.

```bash
# Quan sát các public keys có sẵn nếu thư mục tồn tại.
ls -l ~/.ssh/*.pub

# Tạo một key mới với filename riêng; chỉ chạy sau khi xác minh không trùng.
ssh-keygen -t ed25519 -C "bitbucket-personal"
```

Khi tool hỏi đường dẫn, chọn tên file mới và passphrase mạnh. Tránh tạo key không passphrase trên laptop cá nhân nếu không có lý do/phương án bảo vệ khác.

### 18.3. Đăng ký đúng nơi

1. Vào Bitbucket Cloud → **Personal settings → SSH keys** hoặc vị trí hiện hành.
2. Chọn Add SSH key.
3. Dán **nội dung public key `.pub`**, không phải private key.
4. Đặt label để biết máy nào đang dùng.
5. Kiểm tra fingerprint và lưu theo policy.
6. Khi mất máy/nhân sự nghỉ việc, **thu hồi key tương ứng**.

### 18.4. Chọn clone URL SSH từ giao diện repo

Trong Repository → Clone, chọn SSH và sao chép URL hiện hành, dạng minh họa:

```text
git@bitbucket.org:commerce-team/payment-api.git
```

Với repository local:

```bash
git remote -v
git remote set-url origin git@bitbucket.org:commerce-team/payment-api.git
```

`git remote set-url` thay đổi cấu hình local; chỉ thực hiện sau khi chắc chắn đúng workspace/repo/remote. Không in `git remote -v` ra ticket/log công khai nếu URL hiện có chứa credential.

### 18.5. Kiểm tra Git SSH an toàn

```bash
ssh -T git@bitbucket.org
git ls-remote origin
```

Nếu thấy host-key prompt ở lần kết nối đầu, **xác minh fingerprint với tài liệu chính thức** thay vì nhập `yes` một cách máy móc. Không tắt `StrictHostKeyChecking` chỉ để hết lỗi.

## 19. Git HTTPS: dùng API token hoặc Git Credential Manager

Bật 2SV không có nghĩa HTTPS Git bị cấm. Bitbucket Cloud hiện hỗ trợ **scoped API tokens** với HTTPS và **Git Credential Manager (GCM)** theo hướng dẫn tương ứng.

### 19.1. Clone và nhập token tại prompt

Ví dụ an toàn hơn việc nhúng token vào URL:

```bash
git clone https://x-bitbucket-api-token-auth@bitbucket.org/commerce-team/payment-api.git
```

Khi Git yêu cầu mật khẩu, nhập **API token** được cấp đúng scope. Không nhập **mật khẩu tài khoản Atlassian** vào Git HTTPS password prompt trong cách dùng API token này.

Tài liệu Bitbucket cho phép dùng **Bitbucket username** thật hoặc username tĩnh `x-bitbucket-api-token-auth` / `x-token-auth` cho Git HTTPS API token. **Không nhầm với REST Basic**, nơi username phải là **email Atlassian** khi dùng user API token.

### 19.2. Những scopes hay gặp

| Tác vụ | API token scopes thường cần |
| --- | --- |
| Clone / fetch / pull Git | `read:repository:bitbucket` |
| Clone và push Git | `read:repository:bitbucket`, `write:repository:bitbucket` |
| Đọc PR qua REST | Scopes PR/repository theo API endpoint |
| Ghi build status | Scopes do endpoint Commit statuses yêu cầu |
| CI publish package | Package-specific read/write scopes và quyền linked repo |

**Không cấp mọi scope “để khỏi lỗi”.** Nếu token chỉ dùng clone, đừng cấp write repository, admin hoặc package publish.

### 19.3. Dùng GCM để quản lý HTTPS

Git Credential Manager có thể hỗ trợ Git HTTPS authentication để không phải dán token thủ công vào command line thường xuyên.

```text
Git CLI → HTTPS remote → Git Credential Manager
                                  │
                                  ▼
                           Supported auth flow
                                  │
                                  ▼
                             Bitbucket Cloud
```

GCM không thay thế 2SV trên interactive Atlassian login. Nó quản lý credential Git theo phương thức được hỗ trợ; cần quản trị thiết bị, OS keychain/credential store và quyền truy cập vào token tương ứng.

### 19.4. Không nhúng API token vào remote URL

Tránh:

```text
https://USERNAME:TOKEN@bitbucket.org/workspace/repo.git
```

vì token có thể lưu vào `.git/config`, shell history hoặc process arguments và bị lộ trong log. Dùng credential manager, SSH hoặc secret injection an toàn theo CI platform.

## 20. API token và 2SV: hai lớp kiểm soát khác nhau

Atlassian mô tả API token dùng cho scripts/REST hoặc Git, với **scopes**, có thể giới hạn theo workspace và có ngày hết hạn.

### 20.1. Tại sao API token không hỏi OTP?

```text
Interactive browser login:
  Password + second factor (hoặc passkey/SSO)

Git/REST machine access:
  Scoped token or SSH key, no interactive OTP prompt
```

Vì vậy **bật 2SV không làm token API đã bị lộ trở nên vô hại**. Kẻ khác có token hợp lệ vẫn có thể gọi API trong quyền token mà không cần nhập OTP.

### 20.2. Quy tắc quản trị API tokens

- Tạo một token **cho một mục đích cụ thể**, không dùng chung mọi công cụ.
- Chỉ cấp scopes cần thiết.
- Giới hạn workspace nếu tính năng cho phép.
- Đặt expiration ngắn phù hợp mức rủi ro.
- Gắn chủ sở hữu/ứng dụng sử dụng và lịch rotate.
- Lưu trong password manager/secret manager, không commit vào Git.
- Không chia sẻ token cá nhân qua chat/issue.
- Khi nghi lộ, **revoke token** rồi tạo token mới; không chỉ đổi password.
- Tách human account tokens với service identity được tổ chức phê duyệt.

### 20.3. Thời hạn token hiện hành

Theo Atlassian Account Support:

- Tokens mới được đặt hết hạn **một năm mặc định** từ 15/12/2024.
- Khi tạo có thể chọn từ **1 ngày đến 1 năm** tùy sản phẩm/loại.
- Atlassian đã áp hạn hết hạn cho nhiều tokens cũ, với mốc chuyển tiếp trong năm 2026.

Không mặc định token “không hết hạn”. Quản trị viên CI cần kế hoạch rotation trước ngày hết hạn để tránh đứt pipeline.

### 20.4. Một lưu ý về quản trị tokens trong Bitbucket

Atlassian Bitbucket Cloud docs nêu rằng một số restriction với **user API tokens** trong Atlassian Administration **không mở rộng tới việc tạo Bitbucket API tokens**; managed users vẫn có thể tạo token Bitbucket theo các điều kiện của sản phẩm.

Do đó, đừng kết luận “đã chặn tokens ở org policy nên mọi Bitbucket credential chắc chắn đã bị chặn”. Cần kiểm chứng **chính sách riêng của Bitbucket và quyền repo/token thực tế**, kết hợp audit/rotation.

## 21. Git credentials không thay thế quyền và branch protections

Một SSH key hoặc API token có thể xác thực thành công nhưng vẫn bị từ chối push `main` vì:

- Chỉ có Read repository.
- Token không có write scope.
- Branch restriction chặn direct push.
- Repository có chính sách chỉ merge qua PR.
- Workspace/account bị thu hồi quyền.

Đây là **hành vi bảo mật đúng**, không phải lý do để tắt 2SV hoặc bỏ branch restrictions.

### 21.1. Ví dụ chẩn đoán

| Tình huống | Kết luận đúng |
| --- | --- |
| Đăng nhập UI cần 2SV nhưng `git fetch` qua SSH không hỏi OTP | SSH là auth mechanism riêng, bình thường |
| `git push main` bị denied sau khi SSH xác thực thành công | Kiểm tra quyền và branch restrictions |
| HTTPS clone báo 401 | Token/username/scope hoặc credential manager sai |
| CI job không thấy repo | Service credential có thể thiếu Read hoặc đã expire |
| Một người có 2SV nhưng được quyền Admin toàn workspace | 2SV không làm quyền Admin biến mất |
| Commit build xanh | Không tự là được merge/deploy production |

## 22. Mất điện thoại hoặc security key: xử lý theo thứ tự

### 22.1. Nếu còn phương thức dự phòng

1. Thử security key thứ hai hoặc authenticator app còn dùng được.
2. Nếu không có, dùng **emergency recovery key** ở màn hình login theo hướng dẫn.
3. Khi dùng recovery key, lưu **key mới** được Atlassian cấp.
4. Đăng nhập và kiểm tra danh sách phương thức đã đăng ký.
5. Thu hồi phương thức gắn với thiết bị đã mất.
6. Đăng ký phương thức mới và backup hợp lệ.
7. Rà soát sessions, tokens và account activity nếu nghi thiết bị bị đánh cắp.

### 22.2. Nếu còn đăng nhập ở thiết bị khác

Nếu phiên khác vẫn hợp lệ:

- Truy cập Account Security bằng đường chính thức.
- Chọn **Manage two-step verification**.
- Nếu cần, dùng cơ chế xác minh còn hiệu lực.
- Tạo **new emergency recovery key** nếu nghi key cũ lộ.
- Đăng ký key/authenticator thay thế trước khi vô hiệu hóa phương thức cũ.

**Không giả định session đang mở sẽ cho phép xóa yếu tố thứ hai mà không cần xác minh lại.** Trang Security có thể yêu cầu password/khóa bổ sung.

### 22.3. Nếu không còn bất kỳ phương thức nào

- Dừng thử đoán OTP/recovery key nhiều lần.
- Kiểm tra bạn đang dùng đúng email và account.
- Xác định account managed hay unmanaged.
- Với unmanaged account: dùng luồng recovery chính thức Atlassian.
- Với managed account: liên hệ organization IT/helpdesk và làm quy trình xác minh danh tính.
- Không chấp nhận hướng dẫn “gửi recovery key cho admin” hoặc chuyển tài khoản qua trang lạ.

## 23. Unmanaged account: khôi phục qua email và thời gian chờ

Atlassian hướng dẫn khi mất 2SV methods và recovery key:

1. Mở màn hình recovery chính thức.
2. Chọn **Use recovery key?** nếu có thể.
3. Nếu không có, chọn **Can't find your recovery key?**.
4. Chọn **Send recovery email**.
5. Nhận email đầu tiên với thông tin quy trình.
6. Sau khoảng **24 giờ**, có thể nhận email thứ hai chứa **one-time link**.
7. Dùng link còn hiệu lực để quay lại thiết lập 2SV, theo hướng dẫn.
8. Nếu không nhận được email, liên hệ Atlassian Support qua kênh chính thức.

**Khoảng chờ 24 giờ là cơ chế bảo mật của luồng hỗ trợ hiện hành, không phải SLA tuyệt đối cho mọi tình huống.** Không hứa khôi phục ngay và không tìm “dịch vụ mở khóa 2FA” không chính thức.

### 23.1. Bảo vệ email khôi phục

Nếu kẻ tấn công chiếm mailbox, luồng reset có thể trở thành đường tấn công. Vì thế tài khoản email cũng cần:

- MFA/passkey mạnh.
- Password riêng.
- Device security.
- Kiểm soát forwarding rules và recovery methods.
- Kiểm tra sessions bất thường.

**Tài khoản Atlassian chỉ an toàn bằng khả năng bảo vệ các kênh khôi phục quan trọng của nó.**

## 24. Managed account: tổ chức hỗ trợ reset 2SV

Với tài khoản được organization quản lý, Atlassian mô tả một quy trình **organization admin** trong Atlassian Administration.

### 24.1. Quy trình có thẩm quyền

1. Helpdesk xác minh danh tính người yêu cầu bằng quy trình tổ chức.
2. Admin mở **Security → User security → Authentication policies**.
3. Khi phù hợp, chuyển account vào policy nơi 2SV **optional** để hỗ trợ reset.
4. Vào **Directory → Managed accounts** và chọn account cần hỗ trợ.
5. Dùng **Reset two-step verification** theo hướng dẫn chính thức.
6. Yêu cầu người dùng thiết lập lại phương thức 2SV mới.
7. Đưa account trở lại policy gốc bắt buộc 2SV.
8. Kiểm tra quyền đăng nhập, session và audit records.
9. Rà soát sự cố có liên quan đến mất thiết bị/credential hay không.

**Đây là tác vụ admin được kiểm soát, không phải hướng dẫn cho người dùng tự bỏ qua 2SV của người khác.** Không chuyển cả nhóm thành optional chỉ để giúp một người; xác minh phạm vi tác động và cơ chế audit.

### 24.2. Trường hợp chưa thiết lập 2SV

Nếu policy đang bắt buộc nhưng user chưa thể đăng ký, Atlassian hướng dẫn có thể **tạm chuyển user sang policy optional** để họ đăng nhập/thiết lập, rồi đưa lại policy yêu cầu. Làm theo thẩm quyền, không dùng như ngoại lệ vĩnh viễn thiếu lý do.

## 25. Thay điện thoại, đổi thiết bị hoặc bảo trì phương thức

### 25.1. Trước khi đổi thiết bị

- Kiểm tra authenticator backup/export có được chính sách cho phép không.
- Có security key dự phòng hoặc recovery key đã lưu.
- Đăng ký phương thức mới trước khi xóa phương thức cũ nếu UI cho phép.
- Không sao chép TOTP seed qua ứng dụng không đáng tin.
- Kiểm tra thời gian thiết bị mới đồng bộ.
- Sau khi thành công, thu hồi device/key đã mất hoặc bàn giao.

### 25.2. Khi nghỉ việc/chuyển nhóm

Các biện pháp cần thực hiện bởi đúng owner:

| Tài sản | Hành động |
| --- | --- |
| Managed Atlassian account | Deprovision/disable theo IdP và organization process |
| Repository permissions | Thu hồi Read/Write/Admin không còn phù hợp |
| SSH keys | Xóa các public keys gắn thiết bị/identity không còn dùng |
| API tokens | Revoke/rotate credentials theo chủ sở hữu |
| CI/CD secrets | Rotate nếu từng có quyền truy cập hoặc quản lý |
| Deploy permissions | Thu hồi quyền môi trường nhạy cảm |
| Sessions | Reset/revoke sessions theo hỗ trợ/điều kiện sản phẩm |
| Recovery method | Không lưu recovery key chung cho nhóm không có thẩm quyền |

**Đổi password không phải là toàn bộ quy trình offboarding** nếu API tokens hoặc SSH keys vẫn còn hiệu lực theo từng cơ chế.

## 26. Phòng chống phishing nhắm vào Atlassian login

### 26.1. Một kịch bản tấn công

```text
Attacker sends fake "Bitbucket PR review requested" email
                │
                ▼
User clicks look-alike login page
                │
                ▼
User types password and TOTP
                │
                ▼
Attacker replays credentials/code immediately
                │
                ▼
Session compromised despite OTP
```

Security key/passkey được thiết kế để gắn xác minh với origin thật nên thường chống kiểu phishing này tốt hơn mã TOTP hoặc SMS.

### 26.2. Những dấu hiệu cần nghi ngờ

- Email yêu cầu đăng nhập gấp để tránh khóa repo trong vài phút.
- Domain giống `atlassian.com` hoặc `bitbucket.org` nhưng thêm ký tự, subdomain lạ.
- Trang yêu cầu gửi **recovery key/OTP** cho “security support”.
- Người khác nhắn bảo “chuyển mã để được cấp quyền PR”.
- Browser extension mới yêu cầu truy cập tất cả tab và clipboard.
- Một login prompt bất ngờ xuất hiện khi bạn không thực hiện đăng nhập.
- Tài khoản gửi thông báo có URL shortener hoặc file thực thi lạ.

### 26.3. Hành động khi nghi phishing

1. Không nhập mật khẩu/OTP vào trang lạ.
2. Tự mở URL Atlassian chính thức từ bookmark hoặc nhập bằng tay.
3. Báo security/IT qua kênh đã xác minh.
4. Nếu đã lộ password hoặc OTP, đổi password và điều tra sessions.
5. Nếu mất API token/SSH private key, thu hồi riêng credential tương ứng.
6. Kiểm tra Git, PRs, webhook/Pipelines và changes bất thường.
7. Nếu có nguy cơ production secrets lộ, kích hoạt incident response.

Không đưa người dùng tới website “kiểm tra 2FA” của bên thứ ba để xác minh recovery key.

## 27. Bảo vệ Bitbucket Pipelines, webhook và runner cùng 2SV

### 27.1. Vì sao 2SV chưa đủ cho CI?

Pipelines hoặc external Jenkins/Bamboo cần tự động:

```text
CI job
  ├── Read Git repository via SSH/token
  ├── Call Bitbucket REST API
  ├── Read package registry
  └── Deploy to test/staging/production
```

Job không thể mỗi lần `git fetch` lại yêu cầu một người cầm điện thoại nhập OTP. CI vì vậy dùng **non-interactive credentials**, và các credential này cần quản trị riêng.

### 27.2. Những thực hành cần có

- Lưu credentials trong secure variables/secret manager.
- Tạo tokens scope tối thiểu, expiry ngắn phù hợp.
- Không có production credentials trong PR từ fork hoặc nguồn chưa tin cậy.
- Tránh dùng token tài khoản admin cá nhân cho pipeline dài hạn.
- Có credential rotation không làm đứt build.
- Bảo vệ `bitbucket-pipelines.yml` và Jenkinsfile bằng PR review/branch restrictions.
- Giới hạn self-hosted runners có quyền mạng nội bộ.
- Không in secrets vào log hoặc artifact.
- Xác minh webhook signatures và events nếu integration hỗ trợ.
- Phân tách CI build status và deployment authorization.

### 27.3. Sự kiện cần kiểm tra sau khi account bị lộ

| Hạng mục | Ví dụ cần rà soát |
| --- | --- |
| Git history | Commit lạ, force push, branch deleted |
| PR activity | Approval lạ, merge không theo chính sách |
| Repository settings | Permissions, branch restrictions, merge checks |
| Pipelines | YAML sửa để đọc secrets hoặc chạy deploy |
| Webhooks | Destination URL mới không được duyệt |
| OAuth/Connected apps | App được cấp quyền bất thường |
| API tokens | Tokens mới hoặc cũ không còn cần |
| SSH keys | Public keys lạ |
| Deployment | Runs bất thường đến staging/production |

Lưu log/bằng chứng theo quy trình, không xóa ngay mọi dấu vết trước khi điều tra.

## 28. Tình huống xuyên suốt: bảo vệ nhóm Payment API

Nhóm `commerce-team` có:

- Developer thường xuyên review PR.
- Repository admin.
- Jenkins CI trên private network.
- Bitbucket Pipelines cho package/build.
- Release manager có quyền production.

### 28.1. Phân vùng quyền và phương thức

| Vai trò | Xác minh tương tác | Git/CI credential | Kiểm soát bổ sung |
| --- | --- | --- | --- |
| Developer | Authenticator/security key | SSH personal hoặc HTTPS scoped API token | Read/Write theo repo |
| Repository admin | Security key + backup | SSH personal; không dùng admin API token chung | Branch/permission audit |
| CI service identity | Non-interactive scoped token/SSH deploy key | Chỉ quyền cần để checkout/status | Secret store, isolation |
| Release manager | Security key/phishing-resistant method | Credential deployment riêng | Manual/approval và IAM |
| Organization admin | MFA mạnh hoặc IdP MFA | Admin tokens hạn chế tối đa | Auth policy, audit, emergency access |

### 28.2. Một ngày có sự cố

09:00 — Developer nhận email giả mạo Atlassian. Người đó nhập password nhưng không nhập OTP vì nhận ra domain sai.  
09:05 — Báo security, đổi mật khẩu ở trang chính thức.  
09:10 — Kiểm tra account recovery methods, token và SSH keys.  
09:20 — Team rà soát Bitbucket PR activity và token scopes.  
10:00 — Security xác nhận không có phiên đăng nhập mới trái phép trong phạm vi log kiểm tra được; tiếp tục theo dõi.

Nếu người đó **đã nhập cả OTP** hoặc mất thiết bị, phản ứng phải mạnh hơn: rà session, revoke tokens, kiểm tra Git/CI và kích hoạt quy trình incident phù hợp. Không tự kết luận không có sự cố chỉ vì đã đổi password.

### 28.3. Bài học

- 2SV là giảm rủi ro, không phải bảo đảm tuyệt đối.
- Security key chống phishing tốt hơn OTP trong nhiều tình huống.
- Email recovery và thiết bị đăng nhập đều là một phần của attack surface.
- API tokens/SSH keys cần quản trị riêng.
- Repo/branch/PR/deployment permissions quyết định phạm vi tổn thất nếu account bị chiếm.

## 29. Bài thực hành có kiểm soát

### Bài A — Nhận diện vùng cài đặt

Trên tài khoản sandbox hoặc account của chính bạn:

1. Truy cập `https://id.atlassian.com/manage-profile/security`.
2. Tìm **Manage two-step verification**.
3. Liệt kê phương thức mà giao diện thực tế cho phép.
4. Xác định có mục **Passkeys** không.
5. Không cần bật/tắt phương thức nếu tổ chức không cho phép.
6. Ghi lại **trạng thái enabled/disabled**, không chụp QR/recovery key.
7. Giải thích managed account/SSO có thể làm UI khác thế nào.

### Bài B — Thiết kế kế hoạch 2SV

Một repository admin chỉ dùng password. Hãy soạn kế hoạch:

- Cài phương thức chính security key hoặc authenticator.
- Đăng ký phương thức backup.
- Lưu emergency recovery key an toàn.
- Bảo vệ recovery email.
- Kiểm tra SSH/API token cho Git.
- Thử đăng nhập lại có kiểm soát.
- Rà sessions/tokens và lên lịch audit.

### Bài C — Phân loại credential

| Credential | Nơi sử dụng đúng |
| --- | --- |
| Atlassian account password | Interactive sign-in khi policy dùng mật khẩu |
| TOTP code | Bước xác minh bổ sung tại login thật |
| Hardware security key | Second factor hoặc passkey tùy flow |
| Emergency recovery key | Khôi phục khi mất phương thức 2SV |
| SSH private key | Git SSH client, lưu riêng tư trên máy |
| API token | Git HTTPS/REST theo scope |
| Bitbucket branch restriction | Bảo vệ quyền push/merge, **không** là credential |
| CI secret variable | Lưu credential cho công cụ tự động |

### Bài D — Đổi Git từ HTTPS sang SSH

Trong **repository sandbox**, quan sát `git remote -v`, dùng SSH URL được sao chép từ giao diện Clone, xác minh SSH host fingerprint và thử `git ls-remote origin`.

Không đổi remote của production repo hoặc đăng ký private key lên Bitbucket. Nếu chưa có SSH key, dùng một key có passphrase mạnh và tên riêng, đăng ký **public key**.

### Bài E — HTTPS với API token

Giả sử ứng dụng chỉ cần clone repository private:

1. Chọn token scope tối thiểu `read:repository:bitbucket`.
2. Không cấp `write:repository:bitbucket` nếu không push.
3. Cấu hình Git Credential Manager hoặc Git password prompt.
4. Không nhúng token vào URL.
5. Đặt ngày hết hạn/rotation.
6. Giải thích vì sao account password không phải API token.

### Bài F — Tình huống khôi phục

Một developer mất điện thoại chứa authenticator nhưng còn hardware security key.

- Nên thử đăng nhập bằng phương thức nào?
- Có cần dùng recovery key ngay không?
- Cần thu hồi phương thức nào?
- Khi recovery key được sử dụng, cần làm gì với key mới?
- Nếu cả hai phương thức không còn, quy trình managed/unmanaged khác gì?

### Bài G — Policy của tổ chức

Organization có 200 managed accounts, một nhóm chỉ dùng Atlassian login, nhóm khác enforce SAML SSO.

Hãy giải thích:

- Nhóm không SSO: admin enforce 2SV ở đâu?
- Nhóm SSO: MFA được enforce tại đâu?
- Vì sao cần pilot policy/multiple policies theo entitlement?
- Làm sao tìm accounts chưa bật 2SV?
- Vì sao không yêu cầu toàn bộ users gửi OTP cho IT?
- Khi user mất thiết bị, helpdesk phải xác minh gì trước reset?

### Bài H — Phản ứng token leak

Một scoped API token dùng bởi Jenkins xuất hiện trong log công khai. Account chủ token đã bật security key.

Trả lời:

1. Bật security key có khiến token bị lộ vô dụng không?
2. Cần revoke gì?
3. Cần rotate credentials trong Jenkins ở đâu?
4. Làm sao tìm requests/calls bất thường?
5. Vì sao cần xem scopes/expiry?
6. Làm sao tránh token xuất hiện trong log lần sau?

## 30. Troubleshooting

| Hiện tượng | Nguyên nhân có thể | Kiểm tra an toàn | Hướng xử lý |
| --- | --- | --- | --- |
| Không thấy **Manage two-step verification** | Account đang SSO/managed hoặc UI thay đổi | Account Security, org policy | Xem policy/hướng dẫn Atlassian |
| Không có tùy chọn Passkeys | Loại account/policy không cho phép | Managed/SSO status | Xem auth policy, không suy đoán |
| Authenticator code bị từ chối | Sai account, hết hạn, có dấu cách | App đúng account, đồng hồ | Nhập mã mới, đồng bộ thời gian |
| SMS không cho thêm làm phương thức thứ hai | SMS chỉ hỗ trợ ở bước đăng ký đầu | Account support docs | Chọn security key/authenticator |
| Security key không được nhận | Key chưa đăng ký, browser/OS không phù hợp | Thiết bị, browser mới nhất | Dùng backup, kiểm tra support |
| Mất điện thoại, còn security key | Vẫn có phương thức xác minh | Login bằng key | Xóa phone method, thêm thiết bị mới |
| Mất cả key và authenticator | Thiếu 2SV methods | Recovery key | Dùng luồng recovery chính thức |
| Recovery key đã dùng | Key chỉ một lần | Account Security | Lưu key mới được cấp |
| Không có recovery key, unmanaged account | Cần email-based recovery | Recovery flow | Dùng email chính thức; có thời gian chờ |
| Managed user không đăng nhập vì 2SV | Policy Mandatory và mất thiết bị | Organization admin/helpdesk | Reset theo policy/audit |
| Enforced SSO nhưng cấu hình 2SV ở Atlassian policy không khả dụng | MFA thuộc IdP | SSO policy | Thiết lập MFA tại IdP |
| `git fetch` SSH không hỏi OTP | SSH key là non-interactive auth | Remote protocol | Bình thường, bảo vệ private key |
| HTTPS Git báo 401 | Sai username/token hoặc token hết hạn | Git credential manager, scopes | Thay đúng API token |
| HTTPS Git clone dùng Atlassian email làm username bị lỗi | Git HTTPS API token có cách dùng username riêng | API token Git docs | Dùng Bitbucket username/static username |
| REST Basic dùng Bitbucket username bị 401 | REST Basic yêu cầu Atlassian email | API token REST docs | Dùng email Atlassian + scoped token |
| App password không còn hoạt động | Đã disabled từ 09/06/2026 | Tool config | Migrate API token/OAuth/SSH |
| CI stopped after 2SV | Script dùng account password | Jenkins/Pipelines auth config | Dùng scoped API token hoặc SSH |
| Token có scope đúng nhưng Git push bị denied | Thiếu repo Write/branch restriction | Repo ACL và branch policy | Không bypass; xin quyền hợp lệ |
| Account đã đổi password nhưng API calls còn chạy | Token/key có vòng đời riêng | Token/SSH inventory | Revoke/rotate credential liên quan |
| OTP nhập đúng nhưng login hiện cảnh báo | Phishing/session issue hoặc policy | URL, security alerts | Dừng, liên hệ security |
| Tài khoản có security key nhưng bị takeover | Session/token leak, endpoint compromise | Audit logs, token/sessions | Incident response, credential rotation |
| User mới không đăng nhập khi enforce SSO | Chưa ở IdP | IdP membership | Sửa provisioning/policy |
| Browser còn đăng nhập sau enforce 2SV | Sessions không nhất thiết bị reset ngay | Auth policy/status | Xác minh lần đăng nhập tiếp theo |
| Tài khoản không thấy Bitbucket repo | Quyền repo không được cấp | Workspace/repository ACL | Xử lý permissions, không đổi 2SV |
| CI green nhưng PR merge bị chặn | Merge checks/approvals khác | PR status | Đáp ứng policy, không tắt security |

### 30.1. Quy trình chẩn đoán theo tầng

1. **Tài khoản:** đúng Atlassian account/email không?
2. **Mô hình:** managed/unmanaged? SSO enforce?
3. **Phương thức:** password+2SV, security key, passkey hay IdP MFA?
4. **Thiết bị:** authenticator đúng tài khoản, đồng hồ đồng bộ?
5. **Recovery:** còn phương thức dự phòng/emergency key không?
6. **Git:** dùng SSH hay HTTPS? Username/token đúng phương thức?
7. **Token:** còn hạn, scopes đúng, account/repo permissions đủ?
8. **CI:** service identity và secrets được lưu đúng?
9. **Repository:** branch restriction/merge checks gây từ chối hợp lệ?
10. **Sự cố:** có dấu hiệu phishing/session/token leakage hay không?

Không “sửa” bằng cách tắt 2SV của toàn bộ tổ chức hoặc cấp quyền Admin bừa bãi.

## 31. Câu hỏi tự đánh giá

1. 2SV bảo vệ người dùng Bitbucket Cloud khỏi rủi ro gì?
2. Vì sao 2SV không thay thế repository permissions?
3. Sự khác nhau giữa Atlassian account và Bitbucket workspace là gì?
4. Security key, authenticator app và SMS khác nhau ở đâu?
5. Vì sao security key thường chống phishing tốt hơn SMS/TOTP?
6. SMS có thể bị SIM swap như thế nào?
7. Vì sao passkey không phải chỉ là tên khác của TOTP?
8. Passkey và security key dùng làm bước hai khác nhau thế nào?
9. Trang chính thức quản lý 2SV của Atlassian account là URL nào?
10. Cần lưu gì ngay sau khi bật 2SV?
11. Emergency recovery key có dùng lại được không?
12. Sau khi dùng recovery key cần làm gì?
13. Nếu nghi recovery key lộ nhưng vẫn đăng nhập được, cần hành động gì?
14. Vì sao không gửi QR TOTP qua chat?
15. Khi mã TOTP bị từ chối, kiểm tra những nguyên nhân nào?
16. Mất phone nhưng còn security key thì xử lý thế nào?
17. Khi không còn 2SV method và recovery key, unmanaged account phục hồi bằng kênh nào?
18. Managed user cần liên hệ ai khi bị khóa do 2SV?
19. Organization admin enforce 2SV ở menu nào?
20. Multiple authentication policies có thể đòi hỏi entitlement gì?
21. Khi enforce SAML SSO, 2SV/MFA được cấu hình ở đâu?
22. Vì sao SSO có thể khóa user chưa có tài khoản trong IdP?
23. Passkeys có mặc định được phép cho managed users không?
24. Vì sao một phiên đăng nhập hiện tại có thể vẫn sống sau khi enforce 2SV?
25. App passwords Bitbucket đã bị disabled vào ngày nào?
26. Vì sao không tiếp tục làm theo hướng dẫn app password cũ?
27. Git SSH private key khác security key FIDO thế nào?
28. Git HTTPS có thể dùng API token sau khi bật 2SV không?
29. Git HTTPS API token username khác REST Basic API token username như thế nào?
30. Tác vụ Git clone thường cần scope API token nào?
31. Nếu chỉ fetch source có nên cấp write repo scope không?
32. Vì sao API token không hỏi OTP mỗi lần gọi API?
33. Đổi password có vô hiệu hóa mọi token/SSH key bị lộ không?
34. Tại sao không nhúng API token vào Git remote URL?
35. Git push denied có luôn liên quan tới 2SV không?
36. Sự khác nhau giữa Account Security policy và branch restrictions là gì?
37. Vì sao PR từ fork không nên được cấp production secrets?
38. Khi CI token lộ trong log, bước đầu cần làm gì?
39. Phòng chống phishing cần kết hợp 2SV với những biện pháp nào?
40. Một tài khoản admin mạnh cần những phương thức dự phòng nào?

**Tiêu chí đạt:** Người học xác định được chính xác luồng bật 2SV của Atlassian account, đăng ký được phương thức mạnh và recovery key theo hướng dẫn, phân biệt passkey/SSO/managed policy, giải thích vì sao Git và CI phải dùng SSH/API token, và lập được kế hoạch xử lý mất thiết bị/token leak mà không vô hiệu hóa bảo vệ bừa bãi.

## 32. Checklist thực hành bảo mật

### Chủ tài khoản

- [ ] Dùng mật khẩu duy nhất, đủ mạnh, quản lý qua password manager.
- [ ] Bật 2SV hoặc phương thức đăng nhập mạnh phù hợp với account policy.
- [ ] Ưu tiên hardware security key khi có thể.
- [ ] Có phương thức 2SV dự phòng; không để mọi phương thức trong một túi.
- [ ] Emergency recovery key được lưu an toàn, không chia sẻ.
- [ ] Email khôi phục được bảo vệ bằng MFA.
- [ ] Thiết bị, browser và authenticator app được cập nhật.
- [ ] Không nhập OTP/recovery key trên link được gửi qua tin nhắn lạ.
- [ ] Định kỳ rà active sessions, token, SSH keys và applications.
- [ ] Biết quy trình khi mất phone hoặc security key.

### Git và CI maintainers

- [ ] Mọi HTTPS Git integration đã bỏ app passwords cũ.
- [ ] Git clients dùng SSH hoặc API token/GCM được hỗ trợ.
- [ ] Token scopes đủ dùng, expiry và owner rõ ràng.
- [ ] SSH private keys được mã hóa/bảo vệ bằng passphrase khi phù hợp.
- [ ] Không có secrets trong URL remote, Git history, `.env` tracked hoặc logs.
- [ ] CI service identity tách khỏi human admin account khi được phép.
- [ ] CI credentials được rotated/revoked sau incident.
- [ ] PR từ fork không có production credentials.
- [ ] `bitbucket-pipelines.yml` và Jenkinsfile được review.
- [ ] Merge checks/branch restrictions/deployment permissions còn hiệu lực.

### Organization/workspace admins

- [ ] Biết accounts nào managed, policy nào áp dụng.
- [ ] Enforce 2SV cho managed users theo yêu cầu và entitlement.
- [ ] Với SAML SSO, MFA được quản trị tại IdP.
- [ ] Pilot policy changes và có helpdesk recovery process.
- [ ] Không thu thập OTP/recovery keys của người dùng.
- [ ] Rà những managed accounts chưa bật 2SV.
- [ ] Bảo vệ org admins bằng phương thức phishing-resistant khi có.
- [ ] Rà passkey policies và session reset behavior.
- [ ] Offboarding thu hồi repo roles, SSH keys, API tokens và sessions phù hợp.
- [ ] Có incident runbook cho phishing, lost device và token leak.

## 33. Tài liệu tham khảo chính thức

Các nguồn sau dành cho **Atlassian Account và Bitbucket Cloud**; các trang Bitbucket 2SV cũ có thể chứa hướng dẫn authentication đã lỗi thời và cần được đọc cùng tài liệu API tokens hiện hành.

- [Manage two-step verification for your Atlassian account — Atlassian Support](https://support.atlassian.com/atlassian-account/docs/manage-two-step-verification-for-your-atlassian-account/)
- [Login issues related to two-step verification — Atlassian Support](https://support.atlassian.com/atlassian-account/docs/login-issues-related-to-two-step-verification/)
- [Access your Atlassian account with a passkey — Atlassian Support](https://support.atlassian.com/atlassian-account/docs/access-your-atlassian-account-with-a-passkey/)
- [Manage API tokens for your Atlassian account — Atlassian Support](https://support.atlassian.com/atlassian-account/docs/manage-api-tokens-for-your-atlassian-account/)
- [Enforce two-step verification for managed accounts — Atlassian Support](https://support.atlassian.com/security-and-access-policies/docs/enforce-two-step-verification/)
- [Understand authentication policies — Atlassian Support](https://support.atlassian.com/security-and-access-policies/docs/understand-authentication-policies/)
- [Authentication policy settings for your organizations — Atlassian Support](https://support.atlassian.com/security-and-access-policies/docs/authentication-policy-settings-for-your-organizations/)
- [Manage passkey authentication for managed users — Atlassian Support](https://support.atlassian.com/security-and-access-policies/docs/manage-passkey-authentication/)
- [Bitbucket Cloud — API tokens](https://support.atlassian.com/bitbucket-cloud/docs/api-tokens/)
- [Bitbucket Cloud — Using API tokens for Git and APIs](https://support.atlassian.com/bitbucket-cloud/docs/using-api-tokens/)
- [Bitbucket Cloud — Configure SSH and two-step verification](https://support.atlassian.com/bitbucket-cloud/docs/configure-ssh-and-two-step-verification/)
- [Bitbucket Cloud — Set up SSH keys](https://support.atlassian.com/bitbucket-cloud/docs/set-up-personal-ssh-keys-on-linux/)
- [Bitbucket Cloud — Enable two-step verification (legacy details; verify against newer account docs)](https://support.atlassian.com/bitbucket-cloud/docs/enable-two-step-verification/)
- [Bitbucket Cloud — Revoke an app password (deprecation dates)](https://support.atlassian.com/bitbucket-cloud/docs/revoke-an-app-password/)
- [Bitbucket Cloud — REST Basic auth 401 troubleshooting](https://support.atlassian.com/bitbucket-cloud/kb/getting-401-http-error-while-authenticating-to-bitbucket-cloud-rest-apis/)
- [Bitbucket Cloud — Authentication error in Git HTTPS](https://support.atlassian.com/bitbucket-cloud/kb/authentication-error-remote-invalid-username-or-password/)
- [Bitbucket Cloud — Repository permissions](https://support.atlassian.com/bitbucket-cloud/docs/grant-repository-access-to-users-and-groups/)
- [Bitbucket Cloud — Branch permissions](https://support.atlassian.com/bitbucket-cloud/docs/use-branch-permissions/)
- [Bitbucket Cloud — Manage merge checks](https://support.atlassian.com/bitbucket-cloud/docs/suggest-or-require-checks-before-a-merge/)
- [Bitbucket Cloud — Variables and secrets in Pipelines](https://support.atlassian.com/bitbucket-cloud/docs/variables-and-secrets/)

**Ghi nhớ:** Bảo vệ Bitbucket Cloud bắt đầu từ **Atlassian account**: bật **2SV bằng security key hoặc authenticator**, lưu emergency recovery key an toàn, hiểu passkey/SSO và kế hoạch khi mất thiết bị. Vì **Git SSH, HTTPS API token và CI credentials không hỏi OTP trong mỗi thao tác**, phải bảo vệ và thu hồi chúng riêng. Đừng dùng app passwords đã bị vô hiệu hóa trong 2026. Tài khoản an toàn vẫn cần quyền repo tối thiểu, branch restrictions, PR review, merge checks, secrets hygiene và khả năng phát hiện/ứng phó sự cố.
