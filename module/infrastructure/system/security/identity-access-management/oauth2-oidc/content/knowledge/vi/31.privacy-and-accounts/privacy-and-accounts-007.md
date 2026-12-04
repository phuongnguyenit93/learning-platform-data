# Email tái sử dụng và nguy cơ chiếm tài khoản

Địa chỉ email có thể thay đổi chủ sở hữu theo thời gian. Một mailbox công ty có thể được cấp lại cho nhân viên mới; nhà cung cấp email có thể cho phép đăng ký lại địa chỉ đã đóng; domain có thể hết hạn rồi được một tổ chức khác mua lại; alias hoặc hộp thư dùng chung có thể được nhiều người truy cập. Vì vậy, email là một thuộc tính liên hệ và có thể là một phương thức đăng nhập, nhưng không phải định danh tài khoản bền vững.

Trong OAuth 2.0 và OpenID Connect, ứng dụng không nên dùng email làm khóa chính để nhận diện người dùng liên kết. Với OIDC, định danh chủ thể là `sub` trong ID token đã được xác minh, kết hợp với issuer `iss`. Cặp `(iss, sub)` xác định một subject trong phạm vi issuer. Claim `email` có thể thay đổi hoặc được tái sử dụng; `email_verified=true` cho biết OP đã thực hiện bước xác minh quyền kiểm soát địa chỉ tại thời điểm xác minh, không bảo đảm người dùng hiện tại sẽ giữ địa chỉ đó mãi mãi.

Nếu ứng dụng tự động gộp tài khoản, chuyển quyền sở hữu hoặc cho khôi phục toàn bộ tài khoản chỉ dựa trên email trùng khớp, người nhận email mới có thể chiếm tài khoản và dữ liệu của chủ cũ. Thiết kế an toàn cần tách identity khỏi contact address, xác minh đúng OIDC issuer/subject, quản lý vòng đời email và yêu cầu bằng chứng bổ sung khi liên kết, khôi phục hoặc chuyển tài khoản.

Bài học thuộc module `SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC`. Module tập trung phân biệt OAuth 2.0 dùng cho ủy quyền với OpenID Connect dùng cho xác thực, tìm hiểu authorization code, PKCE, scope, access token và ID token, xác minh token, quản lý phiên, consent, refresh và thu hồi, phòng vệ trước tấn công, áp dụng cho web, mobile và dịch vụ. Nội dung áp dụng ở mức giao thức và kiến trúc bảo mật chung; bỏ qua nội dung chỉ riêng Java, Spring hoặc Spring Security.

## 1. Email không phải định danh tài khoản bền vững

Email thường được dùng để liên hệ, gửi thông báo, đăng nhập hoặc khôi phục mật khẩu. Các mục đích này không làm cho email trở thành một định danh ổn định của một con người.

Một địa chỉ email có thể:

- Được tổ chức cấp lại khi nhân viên cũ rời công ty.
- Được nhà cung cấp tái cấp sau khi tài khoản mailbox cũ bị đóng.
- Trỏ đến hộp thư dùng chung của nhóm hoặc bộ phận.
- Là alias chuyển tiếp đến một mailbox khác.
- Mất quyền kiểm soát khi domain hết hạn, DNS/mail routing thay đổi hoặc tổ chức chuyển nhà cung cấp.
- Thay đổi do người dùng đổi tên, đổi nhà cung cấp hoặc cập nhật địa chỉ liên hệ.
- Được quản trị viên tổ chức chuyển cho người mới mà không có sự tham gia của ứng dụng đang giữ dữ liệu tài khoản.

Ví dụ: An làm việc tại `an.nguyen@corp.example`. Khi An nghỉ việc, tổ chức vô hiệu hóa mailbox rồi cấp lại cùng địa chỉ cho Bình. Nếu ứng dụng dùng email làm khóa tài khoản và cho phép “đăng nhập bằng email” hoặc “quên mật khẩu” chỉ dựa vào quyền truy cập mailbox hiện tại, Bình có thể được xem là chủ tài khoản mà An đã tạo trước đây. Dữ liệu lịch sử, hóa đơn, tài liệu và quyền truy cập của An có thể bị chuyển sang Bình.

Điểm cần phân biệt:

| Thuộc tính | Câu hỏi nó trả lời | Có ổn định lâu dài không? |
|---|---|---|
| Email | Có thể gửi thư đến địa chỉ nào? | Không bảo đảm. |
| `email_verified` | OP đã xác minh quyền kiểm soát email theo quy trình của mình chưa? | Không bảo đảm quyền kiểm soát sẽ không đổi. |
| OIDC `sub` | Subject nào đang được issuer xác định? | Được issuer bảo đảm không tái gán trong phạm vi issuer theo OIDC. |
| OIDC `iss` | Issuer nào phát hành ID token? | Là một phần của trust context; phải xác minh chính xác. |
| Local account ID | Bản ghi tài khoản nội bộ nào đang được ứng dụng quản lý? | Nên ổn định và độc lập với email. |

## 2. Nguy cơ chiếm tài khoản khi email được tái sử dụng

Email tái sử dụng có thể tạo ra nhiều kiểu account takeover hoặc account confusion.

### 2.1 Khôi phục mật khẩu cho chủ sở hữu mailbox mới

Một ứng dụng lưu tài khoản của An với email `an.nguyen@corp.example`. An rời tổ chức và không còn truy cập mailbox. Tổ chức cấp lại địa chỉ cho Bình. Bình chọn “Quên mật khẩu”, nhận liên kết reset hợp lệ tại mailbox hiện tại và đổi mật khẩu tài khoản cũ của An.

Ứng dụng đã xác minh người nhận hiện tại kiểm soát mailbox, nhưng chưa xác minh người đó có quyền kế thừa dữ liệu và danh tính tài khoản của An. Quyền nhận email hiện tại không đồng nghĩa quyền sở hữu lịch sử tài khoản.

### 2.2 Tự động liên kết tài khoản OIDC bằng email

Người dùng có tài khoản nội bộ được tạo từ trước. Sau này họ đăng nhập qua một OIDC provider. Nếu ứng dụng tìm tài khoản theo `email` rồi tự động gắn OIDC identity vào bản ghi tìm thấy, một email đã được tái cấp có thể khiến identity của người mới bị liên kết với tài khoản của người cũ.

### 2.3 Ghi đè email và gộp nhầm tài khoản

Nếu hệ thống tự động cập nhật email của tài khoản mỗi lần nhận ID token, một claim email mới hoặc đã được tái sử dụng có thể ghi đè địa chỉ liên hệ của chủ cũ. Nếu hệ thống có unique constraint và logic “email trùng thì gộp”, hai người khác nhau có thể bị coi là cùng một tài khoản.

### 2.4 Quyền doanh nghiệp còn sót lại

Email công ty có thể được tái cấp trong khi ứng dụng chưa đồng bộ trạng thái nhân sự, chưa vô hiệu hóa tài khoản cũ hoặc chưa thu hồi phiên và refresh token. Người mới có thể truy cập tài nguyên của nhân viên cũ nếu ứng dụng ánh xạ email thay vì identity ổn định và không xử lý deprovisioning.

### 2.5 Domain hoặc mailbox bị chiếm quyền

Nếu một domain hết hạn hoặc mail routing bị chuyển sang bên khác, người kiểm soát domain/mailbox mới có thể nhận email reset, magic link hoặc thông báo chứa dữ liệu nhạy cảm. Domain ownership không chứng minh người mới là cùng một cá nhân đã sở hữu tài khoản trước đó.

## 3. Dùng `(iss, sub)` làm khóa liên kết OIDC

Trong OpenID Connect, `sub` (Subject Identifier) là định danh người dùng do OpenID Provider (OP) phát hành. OIDC Core quy định `sub` là định danh cục bộ, duy nhất và không được tái gán trong phạm vi issuer. Ứng dụng nên nhận diện một OIDC identity bằng cặp:

```text
federated_identity_key = (issuer, subject)
                    = (iss, sub)
```

Không dùng riêng `sub` toàn cục vì hai issuer khác nhau có thể phát hành cùng chuỗi `sub`. Cũng không dùng riêng email vì email có thể đổi hoặc được tái sử dụng.

Ví dụ bản ghi liên kết identity:

```json
{
  "local_account_id": "acct_7f31d2",
  "federated_identities": [
    {
      "issuer": "https://id.example.test",
      "subject": "00u81exampleSubject",
      "linked_at": "2026-12-04T09:00:00Z"
    }
  ],
  "contact_email": "an.nguyen@example.net",
  "contact_email_verified_at": "2026-11-20T08:30:00Z"
}
```

`local_account_id` là khóa nội bộ của ứng dụng; identity bên ngoài là một credential/federated identity được liên kết với tài khoản đó. Email là thuộc tính liên hệ tách biệt.

Trước khi dùng `iss` và `sub`, client phải xác minh ID token theo OIDC: chữ ký hoặc phương thức xác minh được tin cậy, issuer chính xác, audience, thời hạn, nonce khi áp dụng và các điều kiện liên quan. Không đọc payload JWT chưa xác minh rồi dùng `sub` hoặc `email` làm căn cứ liên kết.

### Public và pairwise subject identifier

OP có thể phát hành public subject hoặc pairwise subject tùy cấu hình. Pairwise subject giúp hạn chế việc các client khác nhau liên kết hoạt động của cùng một người dùng. Do đó, cùng một người có thể nhận `sub` khác nhau tại các client/sector khác nhau. Ứng dụng không nên tự suy ra hai subject khác nhau là cùng người chỉ vì email giống nhau; nếu cần liên kết qua nhiều client, phải dùng cơ chế được OP và hệ thống quản lý danh tính hỗ trợ rõ ràng.

Nếu chuyển sang issuer mới, `iss` có thể thay đổi và cặp `(iss, sub)` cũng thay đổi. Việc di chuyển identity cần quy trình migration/reauthentication được kiểm soát, không tự gộp dựa trên email.

## 4. `email` và `email_verified` có ý nghĩa gì?

OIDC có thể trả các claim `email` và `email_verified` khi client được cấp quyền nhận các claim tương ứng, thường thông qua scope `email` và UserInfo/ID Token theo profile.

- `email` là địa chỉ email mà OP gắn với End-User tại thời điểm phát hành claim.
- `email_verified` là boolean cho biết OP đã thực hiện các bước xác minh quyền kiểm soát địa chỉ email theo quy trình của mình.
- `email_verified=true` không phải định danh ổn định, không chứng minh quyền sở hữu tài khoản ứng dụng và không bảo đảm mailbox không bị tái cấp sau này.
- `email_verified=false` hoặc thiếu claim không được diễn giải thành email đã được xác minh.
- Ý nghĩa và độ mới của claim phụ thuộc OP, cách quản lý tài khoản và thời điểm xác minh.

Ví dụ claim:

```json
{
  "iss": "https://id.example.test",
  "sub": "00u81exampleSubject",
  "email": "an.nguyen@corp.example",
  "email_verified": true,
  "aud": "client-portal",
  "exp": 1796386800
}
```

Ứng dụng có thể dùng email đã xác minh để gửi thông báo hoặc hiển thị liên hệ. Không dùng claim đó làm bằng chứng duy nhất để:

- Gộp hai local account.
- Chuyển tài khoản từ một `sub` sang `sub` khác.
- Khôi phục dữ liệu hoặc quyền quản trị.
- Cấp lại vai trò doanh nghiệp.
- Bỏ qua bước xác thực tài khoản hiện hữu khi liên kết identity.

## 5. Không tự động liên kết tài khoản chỉ vì email trùng

Một mẫu triển khai nguy hiểm:

```text
onOidcLogin(idToken):
    claims = decode(idToken)  // không xác minh đầy đủ
    account = findAccountByEmail(claims.email)
    if account exists:
        attachIdentity(account, claims.iss, claims.sub)
        login(account)
```

Mẫu này vừa bỏ qua xác minh token, vừa coi email là khóa danh tính. Kể cả sau khi xác minh ID token đầy đủ và `email_verified=true`, tự động liên kết chỉ bằng email vẫn có thể sai khi email đã được tái cấp.

Quy tắc an toàn hơn:

1. Xác minh ID token theo OIDC.
2. Tìm federated identity bằng chính xác `(iss, sub)`.
3. Nếu đã liên kết, đăng nhập vào local account tương ứng theo policy.
4. Nếu chưa liên kết, không tự động gắn vào local account khác chỉ vì email trùng.
5. Nếu cần liên kết, yêu cầu người dùng chứng minh quyền truy cập tài khoản hiện hữu bằng một phiên đã xác thực hoặc cơ chế recovery đủ mạnh.
6. Xác minh identity mới trong cùng một luồng có xác nhận rõ ràng.
7. Kiểm tra xung đột, tenant, chính sách tổ chức và audit trước khi lưu liên kết.

## 6. Quy trình liên kết identity an toàn

Liên kết một OIDC identity mới với local account là thao tác bảo mật nhạy cảm. Nên yêu cầu bằng chứng về cả tài khoản hiện hữu và identity mới.

### Quy trình khuyến nghị

1. Người dùng đăng nhập vào local account hiện tại bằng phiên hợp lệ.
2. Với thao tác rủi ro cao, yêu cầu reauthentication hoặc step-up bằng phương thức đã đăng ký trước đó.
3. Người dùng chọn “Liên kết tài khoản đăng nhập” và xem rõ issuer/provider sẽ được thêm.
4. Ứng dụng khởi tạo OIDC Authorization Code Flow với `state`, PKCE và `nonce` phù hợp.
5. Callback được ràng buộc với phiên đang đăng nhập; không chấp nhận callback không có transaction.
6. Xác minh ID token đầy đủ và lấy `(iss, sub)`.
7. Kiểm tra identity này chưa được liên kết với local account khác.
8. Nếu email trùng với email của local account, coi đó là thông tin tham khảo; vẫn cần bằng chứng liên kết tài khoản hiện hữu.
9. Hiển thị xác nhận rõ ràng về provider/identity sắp liên kết và hậu quả khi dùng để đăng nhập.
10. Ghi liên kết trong transaction, audit actor, thời điểm, issuer, subject và kết quả.
11. Thông báo qua kênh liên hệ hiện có của tài khoản, nếu policy cho phép.

```mermaid
sequenceDiagram
    actor U as Người dùng
    participant App as Ứng dụng
    participant AS as OIDC Provider
    U->>App: Đăng nhập local account hiện tại
    App->>U: Yêu cầu reauthentication/step-up nếu cần
    U->>App: Chọn liên kết provider mới
    App->>App: Tạo state, PKCE, nonce gắn với session
    App-->>U: Redirect đến OIDC Provider
    U->>AS: Xác thực tài khoản provider
    AS-->>U: Callback authorization response
    U->>App: Gửi callback
    App->>App: Kiểm tra transaction và xác minh ID token
    App->>App: Lấy (iss, sub), kiểm tra xung đột
    App->>U: Xác nhận identity sẽ liên kết
    U->>App: Đồng ý liên kết
    App->>App: Ghi liên kết + audit atomically
    App-->>U: Hoàn tất và thông báo
```

Không cho phép callback OIDC mới tự chọn local account đích bằng cách gửi `account_id` trong query/body. Local account đích phải lấy từ phiên đã xác thực và transaction server-side.

## 7. Email tái sử dụng trong hệ thống doanh nghiệp

Email công ty là trường hợp có rủi ro rõ rệt vì tổ chức kiểm soát vòng đời mailbox và nhân sự. Khi nhân viên nghỉ việc, các hệ thống liên quan cần phối hợp:

- IdP/Directory vô hiệu hóa danh tính nhân viên cũ theo quy trình offboarding.
- Ứng dụng nhận sự kiện deprovisioning phù hợp (ví dụ SCIM) và disable local account hoặc quyền doanh nghiệp.
- Thu hồi session, refresh token/grant và credential của nhân viên cũ theo policy.
- Giữ audit/history gắn với local account ID và subject cũ; không chuyển dữ liệu sang người được cấp lại email.
- Khi nhân viên mới được cấp cùng email, tạo hoặc liên kết identity mới theo `(iss, sub)` và quy trình onboarding riêng.
- Không tự động khôi phục quyền, nhóm, tài liệu hoặc vai trò của nhân viên cũ cho mailbox owner mới.

Deprovisioning cần được xử lý như một sự kiện vòng đời danh tính, không chỉ là thay đổi email. Nếu tổ chức dùng SCIM, kiểm tra trạng thái người dùng và việc disable/delete theo semantics đã thỏa thuận; không coi việc email biến mất khỏi IdP là bằng chứng duy nhất tài khoản đã bị thu hồi.

## 8. Thiết kế email change an toàn

Khi người dùng đổi email trong ứng dụng:

1. Yêu cầu phiên hợp lệ; với tài khoản nhạy cảm, yêu cầu reauthentication/step-up.
2. Lưu địa chỉ mới ở trạng thái pending, chưa dùng làm địa chỉ đăng nhập/recovery chính.
3. Gửi xác minh đến địa chỉ mới và chỉ hoàn tất sau khi người dùng chứng minh quyền kiểm soát.
4. Thông báo đến địa chỉ cũ theo policy để phát hiện thay đổi trái phép, nhưng không gửi dữ liệu nhạy cảm hoặc link có thể chiếm quyền đến mailbox có thể đã mất quyền kiểm soát.
5. Khi hoàn tất, cập nhật email và `verified_at` trong transaction.
6. Đánh giá việc revoke session, refresh token hoặc yêu cầu xác thực lại cho các phiên khác.
7. Ghi audit event và cung cấp quy trình khôi phục nếu người dùng không còn truy cập địa chỉ cũ.

Không thay đổi `sub` hoặc local account ID khi email thay đổi. Email change chỉ cập nhật thuộc tính liên hệ/đăng nhập theo policy, không tạo ra một identity mới.

Nếu email được đồng bộ từ IdP, cần xác định nguồn dữ liệu nào có quyền ghi. Không để một claim email bất ngờ ghi đè email local đã được xác minh hoặc dùng trong quy trình recovery mà không có policy đồng bộ rõ ràng.

## 9. Khôi phục tài khoản khi mailbox đã được tái cấp

Email reset password chỉ chứng minh người nhận hiện tại kiểm soát mailbox nhận thư. Nó không chứng minh người đó là chủ thể đã tạo tài khoản hoặc có quyền nhận dữ liệu của chủ cũ.

Với tài khoản có dữ liệu hoặc quyền nhạy cảm, recovery nên dựa trên nhiều bằng chứng phù hợp:

- Passkey hoặc authenticator đã đăng ký trước đó.
- Recovery code được cấp và lưu từ trước.
- Thiết bị/phiên tin cậy đã được ràng buộc với tài khoản.
- Xác minh qua kênh độc lập đã đăng ký trước đó.
- Quy trình hỗ trợ có kiểm tra danh tính và bằng chứng bổ sung theo mức rủi ro.
- Với tài khoản doanh nghiệp, xác nhận từ quản trị viên/IdP theo quy trình offboarding/onboarding có audit.

Không dùng email mới được tái cấp làm cách duy nhất để vượt qua mọi yếu tố recovery. Với tài khoản consumer, quy trình recovery phải cân bằng khả năng tiếp cận và nguy cơ chiếm tài khoản; với tài khoản tổ chức, quyền cấp lại mailbox không được tự động cấp quyền dữ liệu cũ.

### Phân biệt các bằng chứng

| Bằng chứng | Điều có thể chứng minh | Điều không tự chứng minh |
|---|---|---|
| Nhận được email hiện tại | Người nhận hiện tại có thể đọc mailbox | Là cùng cá nhân từng tạo tài khoản. |
| `email_verified=true` | OP đã xác minh quyền kiểm soát email theo quy trình tại thời điểm xác minh | Email không bị tái cấp hoặc quyền kiểm soát không thay đổi. |
| Passkey/authenticator đã đăng ký | Người dùng có thể chứng minh sở hữu authenticator gắn với tài khoản | Mọi hành động đều hợp pháp; vẫn cần policy và kiểm tra rủi ro. |
| OIDC `(iss, sub)` đã liên kết | Issuer xác định cùng subject đã liên kết trước đó | Người có email trùng là cùng subject. |
| Xác nhận từ quản trị viên tổ chức | Quy trình tổ chức đã phê duyệt hành động theo thẩm quyền | Không cần kiểm tra audit, tenant hoặc phạm vi dữ liệu. |

## 10. Quy tắc chuẩn hóa và so sánh email

Email normalization cần được thiết kế thận trọng. Không áp dụng quy tắc của một nhà cung cấp cho tất cả domain.

- Domain của email không phân biệt hoa thường theo DNS; lưu dạng chuẩn hóa phù hợp.
- Việc local-part có phân biệt hoa thường về mặt giao thức và hành vi provider có thể khác nhau; không tự ý xóa dấu chấm hoặc phần `+tag` cho mọi domain.
- Gmail-style dot/plus normalization là quy tắc riêng của provider; không áp dụng cho domain doanh nghiệp hoặc nhà cung cấp khác.
- Không tự gộp `user+tag@example.com` với `user@example.com` nếu chưa có policy xác minh domain/provider.
- Lưu email gốc để hiển thị/liên hệ và giá trị canonical theo policy riêng nếu cần tìm kiếm/unique constraint.
- Không dùng normalization để biến hai địa chỉ có thể thuộc hai mailbox khác nhau thành cùng identity.
- Với email thay đổi, ghi nhận lịch sử và thời điểm xác minh; không ghi đè dấu vết cũ nếu audit/recovery cần.

Unique constraint trên email có thể hữu ích cho trải nghiệm đăng nhập, nhưng không nên là cơ chế identity linking. Nếu hai local account có email trùng do dữ liệu lịch sử hoặc migration, xử lý xung đột bằng quy trình có kiểm soát thay vì tự gộp.

## 11. Tài khoản dùng chung, alias và hộp thư nhóm

Một email có thể được nhiều người truy cập. Ví dụ `support@company.example`, `finance@company.example` hoặc mailing list. Nếu dùng địa chỉ nhóm làm danh tính đăng nhập cá nhân, ứng dụng không thể biết ai thực hiện hành động.

Đối với thao tác cần trách nhiệm cá nhân:

- Yêu cầu identity cá nhân từ IdP, không dùng mailbox nhóm làm `sub`.
- Ghi actor cá nhân và client/workload riêng trong audit.
- Nếu cần thông báo đến nhóm, dùng email nhóm như contact/distribution address, không dùng làm credential identity.
- Tránh recovery hoặc MFA qua mailbox nhiều người cùng truy cập.
- Với service account, dùng workload identity/credential riêng và vòng đời quản trị rõ ràng.

## 12. Không chuyển quyền tài khoản khi issuer hoặc subject thay đổi

Một số tình huống khiến identity federated thay đổi:

- Tổ chức chuyển từ IdP cũ sang IdP mới.
- Người dùng bị xóa rồi tạo lại tại IdP.
- OP thay đổi subject type hoặc sector identifier làm pairwise subject thay đổi.
- Ứng dụng chuyển client registration hoặc issuer.
- Người dùng đổi email nhưng subject vẫn giữ nguyên.

Không suy ra identity mới là người cũ chỉ từ email. Quy trình migration nên có:

1. Xác thực tài khoản local hiện hữu bằng identity đã liên kết trước đó hoặc recovery đủ mạnh.
2. Xác thực identity mới tại issuer mới.
3. Xác nhận rõ việc chuyển/liên kết.
4. Kiểm tra identity mới chưa thuộc local account khác.
5. Ghi audit mapping cũ/mới, issuer, subject và người thực hiện.
6. Thu hồi identity cũ hoặc giữ trong trạng thái migration theo policy.
7. Kiểm tra tenant, role, consent và session sau migration.

Với pairwise subject, nếu ứng dụng cần nhận diện cùng người dùng qua nhiều client, phải thiết kế với OP và privacy requirements; không cố tái tạo global identifier bằng cách hash email.

## 13. Rủi ro account pre-hijacking và liên kết sai

Account pre-hijacking có thể xảy ra khi kẻ tấn công tạo trước một tài khoản bằng email của nạn nhân hoặc gắn một identity do mình kiểm soát, rồi chờ nạn nhân xác minh email/đăng nhập. Nếu ứng dụng tự động gộp identity hoặc không yêu cầu xác nhận khi liên kết, kẻ tấn công có thể giữ một phương thức truy cập vào tài khoản sau khi nạn nhân hoàn tất onboarding.

Ví dụ:

1. Kẻ tấn công tạo local account với email của nạn nhân bằng một phương thức yếu.
2. Kẻ tấn công liên kết OIDC identity của họ vào local account đó.
3. Nạn nhân sau này đăng nhập bằng email đã xác minh hoặc IdP doanh nghiệp.
4. Ứng dụng tự động gộp theo email và giữ lại identity do kẻ tấn công kiểm soát.

Biện pháp:

- Không cho tài khoản chưa xác minh email truy cập tính năng nhạy cảm hoặc liên kết identity.
- Không tự động liên kết federated identity theo email trùng.
- Yêu cầu xác thực tài khoản hiện hữu trước khi thêm phương thức đăng nhập mới.
- Thông báo khi identity mới được liên kết và cho phép thu hồi qua kênh đáng tin cậy.
- Kiểm tra các identity đang gắn với local account trước khi migration hoặc account merge.
- Có quy trình xử lý tài khoản trùng và account recovery được audit.

## 14. Bảo vệ session và token khi thay đổi email/identity

Email change, identity linking, unlinking hoặc recovery là các thao tác có thể thay đổi đường đăng nhập. Sau thao tác:

- Xem xét rotate session ID của phiên hiện tại.
- Thu hồi hoặc yêu cầu xác thực lại các phiên khác theo mức rủi ro.
- Đánh giá refresh token/grant và token family; revoke nếu phát hiện compromise.
- Thông báo sự kiện đến kênh liên hệ hiện có và kênh mới theo policy.
- Không gửi token hoặc recovery secret trong email thông báo.
- Lưu audit event với actor, identity cũ/mới, thời gian và kết quả; không ghi raw token.
- Có cơ chế rollback/incident response nếu identity bị liên kết sai.

Không mặc định mọi email change cần revoke mọi phiên; policy phụ thuộc rủi ro. Tuy nhiên, liên kết một identity đăng nhập mới hoặc khôi phục tài khoản sau khi mailbox đổi chủ thường cần kiểm soát mạnh hơn việc cập nhật địa chỉ nhận bản tin.

## 15. Ví dụ quyết định đăng nhập bằng OIDC

```text
onOidcCallback(response, browserTransaction):
    tx = validateAndConsumeTransaction(response.state, browserTransaction)
    if tx is invalid:
        reject()

    idToken = validateIdToken(response.id_token, expectedIssuer=tx.issuer)
    if idToken is invalid:
        reject()

    federatedKey = (idToken.iss, idToken.sub)
    identity = findFederatedIdentity(federatedKey)

    if identity exists:
        account = loadLocalAccount(identity.localAccountId)
        if account.disabled:
            reject()
        createSessionFor(account)
        return success

    // Email chỉ là thuộc tính tham khảo, không phải khóa identity.
    candidate = findPotentialAccountByContactEmail(idToken.email)
    if candidate exists:
        doNotAutoLink(candidate, federatedKey)
        requireExistingAccountProofAndExplicitLinking(candidate)
        return linkingFlow

    account = createNewLocalAccount(policyForNewUser(idToken))
    attachFederatedIdentity(account, federatedKey)
    createSessionFor(account)
    return success
```

Pseudocode minh họa quy tắc quyết định. Ứng dụng thực tế cần xử lý tenant, account status, email verification policy, duplicate identity, consent và audit. Không tạo account mới nếu provider/tenant policy yêu cầu invitation hoặc provisioning trước.

## 16. Checklist triển khai

- [ ] Dùng local account ID độc lập với email.
- [ ] Dùng cặp `(iss, sub)` đã xác minh làm khóa federated identity.
- [ ] Xác minh ID token đầy đủ trước khi dùng bất kỳ claim nào.
- [ ] Không dùng riêng `sub` nếu có nhiều issuer.
- [ ] Không dùng `email` hoặc `email_verified` làm bằng chứng duy nhất để gộp/liên kết tài khoản.
- [ ] Không tự động ghi đè email local từ claim IdP nếu chưa có sync policy rõ ràng.
- [ ] Liên kết identity yêu cầu phiên tài khoản hiện hữu và xác thực identity mới.
- [ ] Có kiểm tra xung đột nếu `(iss, sub)` đã gắn với local account khác.
- [ ] Email change cần verify địa chỉ mới và audit; giữ lịch sử theo policy.
- [ ] Recovery không dựa duy nhất vào mailbox có thể đã được tái cấp.
- [ ] Offboarding/deprovisioning vô hiệu hóa tài khoản cũ, session, refresh token và quyền liên quan.
- [ ] Không chuyển dữ liệu/role của nhân viên cũ cho người mới nhận lại email.
- [ ] Có quy trình migration khi issuer/subject thay đổi; không match tự động bằng email.
- [ ] Xử lý alias, shared mailbox và normalization theo domain/provider cụ thể.
- [ ] Thông báo và audit khi identity được link/unlink hoặc recovery thành công.
- [ ] Có kiểm thử account takeover, account pre-hijacking, mailbox reuse và duplicate email.

## 17. Ma trận kiểm thử

| Tình huống | Kết quả mong đợi |
|---|---|
| Cùng `(iss, sub)` đăng nhập lần sau, ID token hợp lệ | Tìm đúng federated identity và local account đã liên kết. |
| Hai issuer phát hành cùng chuỗi `sub` | Không gộp vì `iss` khác nhau. |
| Email trùng nhưng `sub` khác | Không tự động gộp hoặc chuyển quyền. |
| `email_verified=true` nhưng email đã được tổ chức tái cấp | Không coi đây là bằng chứng người mới là chủ local account cũ. |
| `email_verified` thiếu hoặc false | Không dùng email làm địa chỉ đã xác minh; áp dụng policy xác minh phù hợp. |
| ID token sai chữ ký/issuer/audience/nonce | Từ chối callback; không tạo/liên kết tài khoản. |
| Identity mới đã liên kết với local account khác | Từ chối liên kết; yêu cầu quy trình recovery/migration có kiểm soát. |
| Người dùng liên kết IdP mới khi đang đăng nhập tài khoản hiện hữu | Yêu cầu xác thực/step-up và xác nhận rõ ràng; ghi audit. |
| Email công ty được cấp lại cho nhân viên mới | Tạo identity mới theo `(iss, sub)`; không kế thừa dữ liệu/role của nhân viên cũ. |
| Nhân viên cũ bị deprovision | Disable tài khoản cũ và revoke session/token theo policy. |
| Người dùng đổi email | Cập nhật contact email sau xác minh; local account ID và OIDC subject không đổi. |
| Mailbox nhóm được dùng làm email | Không coi mailbox đó là danh tính cá nhân; áp dụng policy account type phù hợp. |
| Email alias có dấu `+` hoặc dấu chấm | Không tự chuẩn hóa theo quy tắc của provider khác. |
| Recovery bằng email mới tái cấp | Yêu cầu bằng chứng độc lập bổ sung với tài khoản nhạy cảm. |
| IdP migration làm issuer hoặc subject đổi | Chỉ liên kết sau quy trình migration xác thực và audit. |
| Hai request đồng thời liên kết cùng identity | Transaction/unique constraint bảo đảm một liên kết hợp lệ; không ghi đè âm thầm. |

## 18. Ghi nhớ

Email là thuộc tính liên hệ có thể thay đổi hoặc được tái sử dụng; quyền nhận mailbox hiện tại không chứng minh người nhận là chủ thể đã tạo tài khoản trước đây. Với OIDC, dùng `(iss, sub)` từ ID token đã xác minh để nhận diện federated identity; giữ local account ID độc lập với email. `email_verified=true` chỉ phản ánh quy trình xác minh quyền kiểm soát email của OP tại thời điểm xác minh, không bảo đảm quyền kiểm soát lâu dài và không đủ để tự động gộp tài khoản. Không tự động liên kết identity mới chỉ vì email trùng. Yêu cầu người dùng xác thực tài khoản hiện hữu, xác thực identity mới, kiểm tra xung đột và xác nhận rõ ràng. Khi email đổi hoặc nhân viên rời tổ chức, xử lý lifecycle, deprovisioning, session/token revocation và audit; không chuyển dữ liệu hoặc quyền của chủ cũ cho người được cấp lại email. Recovery tài khoản nhạy cảm cần bằng chứng độc lập với mailbox có thể đã đổi chủ.

## Tài liệu chuẩn tham khảo

- OpenID Connect Core 1.0 — Claims, `sub`, `email`, `email_verified` và ID Token Validation.
- RFC 7519 — *JSON Web Token (JWT)*, claim semantics cơ bản; việc xác minh ID token vẫn theo OpenID Connect Core.
- RFC 7643 — *System for Cross-domain Identity Management: Core Schema* (SCIM user lifecycle attributes).
- RFC 7644 — *System for Cross-domain Identity Management: Protocol* (provisioning/deprovisioning operations).
- RFC 9700 — *Best Current Practice for OAuth 2.0 Security*.
- OWASP Cheat Sheet Series — Authentication, Forgot Password, Account Recovery và Session Management.
- NIST SP 800-63B — Digital Identity Guidelines: Authentication and Authenticator Management.
