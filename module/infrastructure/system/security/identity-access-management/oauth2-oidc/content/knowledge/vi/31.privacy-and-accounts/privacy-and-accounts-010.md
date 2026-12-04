# Ranh giới trách nhiệm giữa provider và ứng dụng

Trong OAuth 2.0 và OpenID Connect (OIDC), Identity Provider (IdP) hoặc OpenID Provider (OP) thường đảm nhiệm xác thực người dùng và phát hành thông tin danh tính; Authorization Server (AS) đánh giá quyền được cấp và phát hành token; ứng dụng relying party (RP) sử dụng kết quả đó để tạo trải nghiệm và quản lý tài khoản trong phạm vi sản phẩm. Một nhà cung cấp có thể đảm nhiệm cả vai trò OP và AS, nhưng trách nhiệm giao thức vẫn cần được phân biệt.

Ranh giới quan trọng là: **provider xác thực và phát hành những khẳng định/token thuộc phạm vi của provider; ứng dụng xác minh kết quả đó rồi chịu trách nhiệm về tài khoản nội bộ, quyền nghiệp vụ, dữ liệu và phiên của chính ứng dụng**. Provider không tự quyết định người dùng được xem đơn hàng nào trong ứng dụng; ứng dụng cũng không được tự suy đoán mật khẩu, MFA hoặc trạng thái xác thực của provider nếu không có bằng chứng theo giao thức.

## 1. Nhận diện các vai trò trong một tích hợp

Các thuật ngữ có thể được một sản phẩm gộp vào cùng một dịch vụ, nhưng chúng đại diện cho trách nhiệm khác nhau:

| Vai trò | Trách nhiệm chính | Ví dụ đầu ra hoặc trạng thái |
|---|---|---|
| Identity Provider (IdP) | Quản lý danh tính và phương thức xác thực người dùng; có thể hỗ trợ federation với nguồn danh tính khác. | Kết quả xác thực, thuộc tính danh tính, trạng thái tài khoản IdP. |
| OpenID Provider (OP) | Vai trò IdP trong OIDC; xử lý Authentication Request và phát hành ID token/UserInfo theo OIDC. | ID token, UserInfo claims, OP session. |
| Authorization Server (AS) | Xử lý authorization grant, client, scope/resource, consent và phát hành/thu hồi token. | Authorization code, access token, refresh token, introspection/revocation. |
| Relying Party (RP) / OAuth client | Khởi tạo luồng, xác minh phản hồi/token, ánh xạ danh tính và quản lý trải nghiệm ứng dụng. | Local account, local session, policy nghiệp vụ. |
| Resource Server (RS) | Bảo vệ API và kiểm tra access token theo hợp đồng. | Quyết định cho phép/từ chối request tới resource. |

Một nền tảng có thể vừa là OP vừa là AS; một ứng dụng backend có thể vừa là RP vừa là client gọi API. Dù triển khai gộp hay tách, không nên nhập nhằng trách nhiệm: xác thực danh tính, cấp quyền OAuth, phân quyền nghiệp vụ và quản lý dữ liệu là các quyết định khác nhau.

## 2. Provider chịu trách nhiệm về xác thực và danh tính được phát hành

Trong một luồng OIDC, provider thường chịu trách nhiệm:

- Xác minh người dùng theo các phương thức được cấu hình: mật khẩu, passkey, MFA, federated login hoặc phương thức khác.
- Quản lý credential và các yếu tố xác thực thuộc provider, gồm đăng ký, thay đổi, khôi phục và thu hồi.
- Áp dụng policy đăng nhập, phát hiện rủi ro và khóa/tạm ngưng tài khoản provider.
- Duy trì OP SSO session và thực hiện xác thực lại theo yêu cầu được hỗ trợ.
- Phát hành ID token và UserInfo claims theo OIDC, client registration, consent và policy phát hành claim.
- Công bố issuer, endpoint, JWKS và metadata cần thiết để RP xác minh kết quả.

Ứng dụng không được coi việc chuyển hướng đến provider là bằng chứng người dùng đã đăng nhập. RP phải xác minh authorization response, đổi code đúng cách và xác minh ID token: chữ ký, `iss`, `aud`, thời hạn, `nonce` nếu đã gửi và các claim bắt buộc theo flow/profile.

Provider có thể xác minh một địa chỉ email theo quy trình riêng và phát hành `email_verified=true`. Điều đó chỉ có nghĩa provider xác nhận email theo chính sách của họ; nó không tự chứng minh email là định danh ổn định, không đảm bảo email không đổi và không đủ để hợp nhất hai tài khoản nội bộ.

## 3. Ứng dụng chịu trách nhiệm về tài khoản nội bộ và phân quyền nghiệp vụ

Sau khi xác minh danh tính bên ngoài, ứng dụng quyết định cách tạo hoặc liên kết local account. Ứng dụng chịu trách nhiệm:

- Ánh xạ danh tính bên ngoài vào tài khoản nội bộ theo định danh ổn định.
- Quản lý profile, tùy chọn, dữ liệu nghiệp vụ và trạng thái tài khoản trong sản phẩm.
- Gán role, permission, tenant, ownership và các điều kiện authorization nghiệp vụ.
- Kiểm tra quyền trên từng API và tài nguyên, kể cả khi access token hợp lệ.
- Quản lý local session, timeout, logout và các bước xác thực lại mà sản phẩm yêu cầu.
- Xử lý account linking/unlinking, khóa tài khoản nội bộ, khôi phục quyền truy cập và xóa dữ liệu thuộc ứng dụng.

Provider xác nhận một chủ thể đã được xác thực; provider không tự cấp role `tenant_admin` trong hệ thống đơn hàng trừ khi hai bên có hợp đồng claim/policy cụ thể và ứng dụng chấp nhận nguồn đó. Ngay cả khi access token chứa `roles` hoặc `groups`, RS vẫn phải kiểm tra issuer, audience, token type, thời hạn, scope và các điều kiện nghiệp vụ như tenant hoặc quyền sở hữu tài nguyên.

Không dùng `scope` làm role nội bộ. Scope thường thể hiện phạm vi client được gọi API; role/permission thể hiện quyền của subject trong mô hình nghiệp vụ của ứng dụng. Một token có `orders.write` không tự cho phép sửa mọi đơn hàng.

## 4. Định danh bên ngoài: dùng cặp `(iss, sub)`

Trong OIDC, `sub` là định danh subject trong phạm vi issuer. Để định danh một tài khoản bên ngoài, ứng dụng nên dùng cặp `(iss, sub)` đã được xác minh, không chỉ dùng email, username hoặc tên hiển thị.

Ví dụ bản ghi liên kết:

```json
{
  "local_account_id": "acct-8341",
  "identity_issuer": "https://id.example.com",
  "identity_subject": "user-2481",
  "linked_at": "2026-12-04T10:00:00Z"
}
```

Các nguyên tắc quan trọng:

- `sub` chỉ có ý nghĩa trong issuer tương ứng; cùng một chuỗi `sub` từ hai issuer khác nhau là hai định danh khác nhau.
- `email`, `preferred_username` và tên hiển thị có thể thay đổi hoặc được tái sử dụng; không dùng chúng làm khóa liên kết duy nhất.
- `email_verified=true` không biến email thành khóa định danh vĩnh viễn.
- Provider có thể dùng pairwise subject identifier, khiến cùng một người nhận `sub` khác nhau ở các client/sector khác nhau. Ứng dụng không nên tự suy luận hai subject khác nhau là cùng một người.
- Khi provider đổi issuer, di chuyển tenant hoặc thay đổi chiến lược subject, cần một quy trình migration/linking được xác minh; không tự ghép theo email.

Nếu một người muốn liên kết thêm IdP, ứng dụng phải xác minh danh tính hiện tại và danh tính mới trong các giao dịch riêng, yêu cầu xác nhận rõ ràng và kiểm tra identity mới chưa gắn với tài khoản khác. Không tự động hợp nhất tài khoản chỉ vì hai token chứa cùng email.

## 5. Claim, UserInfo và nguyên tắc tối thiểu hóa dữ liệu

Provider chỉ nên phát hành claim cần thiết cho client/resource theo scope, consent và policy. Ứng dụng chỉ nên yêu cầu và lưu các claim thực sự cần cho tính năng.

| Dữ liệu | Provider thường quản lý/phát hành | Ứng dụng nên làm gì? |
|---|---|---|
| `iss`, `sub` | Issuer và subject identifier. | Xác minh và dùng `(iss, sub)` để ánh xạ identity. |
| `email`, `email_verified` | Email và trạng thái xác minh theo policy provider. | Chỉ lưu nếu sản phẩm cần; hiển thị nguồn/trạng thái và cho phép cập nhật theo quy trình. |
| `name`, `given_name`, `family_name`, `picture` | Thuộc tính profile được provider chia sẻ. | Chỉ lấy trường cần thiết; không coi là dữ liệu luôn mới hoặc bất biến. |
| `phone_number`, `address` | Dữ liệu cá nhân có thể nhạy cảm. | Chỉ yêu cầu khi có mục đích rõ; giới hạn truy cập và thời gian lưu. |
| `acr`, `amr`, `auth_time` | Ngữ cảnh/mức/phương thức/thời điểm xác thực nếu provider phát hành. | Đánh giá theo policy đã thỏa thuận; không tự diễn giải giá trị tùy chỉnh. |
| `roles`, `groups`, `tenant_id` tùy chỉnh | Claim riêng do provider hoặc hệ thống quản trị phát hành. | Chỉ dùng khi có hợp đồng ngữ nghĩa, nguồn dữ liệu, phạm vi và cập nhật rõ ràng. |

ID token được dành cho OIDC client và chứa claim theo mục đích xác thực. UserInfo endpoint trả claim cho subject tương ứng khi client gửi access token hợp lệ. Access token dành cho resource server; không nên dùng nó như hồ sơ người dùng hoặc tự parse token opaque.

Không lưu toàn bộ ID token hoặc UserInfo response như một bản sao hồ sơ không giới hạn. Cần xác định trường nào phải lưu, mục đích, thời gian lưu, nơi truy cập, cách cập nhật và cách xóa. Nếu chỉ cần định danh để đăng nhập, ứng dụng có thể chỉ cần `(iss, sub)` và một số thuộc tính tối thiểu.

## 6. Consent của provider khác với đồng ý và lựa chọn trong ứng dụng

Consent trong OAuth là quyết định cho phép client truy cập resource/scope theo grant. AS có thể hiển thị consent screen, áp dụng consent đã lưu trước đó hoặc dùng policy tổ chức. OIDC scope như `profile` và `email` yêu cầu nhóm claim; scope API như `orders.read` yêu cầu phạm vi truy cập API. Việc cấp scope phải được diễn giải theo hợp đồng giữa client, AS và RS.

Ứng dụng có thể cần người dùng đồng ý với điều khoản dịch vụ, chính sách quyền riêng tư, cookie, chia sẻ dữ liệu hoặc tùy chọn marketing. Đây là các lựa chọn ở cấp sản phẩm và pháp lý, không tự động tương đương OAuth consent. Ngược lại, người dùng đã bấm chấp thuận scope tại provider không có nghĩa họ đã đồng ý với mọi mục đích xử lý dữ liệu của ứng dụng.

| Quyết định | Ai chịu trách nhiệm? | Ví dụ |
|---|---|---|
| Cấp OAuth scope/resource | AS/provider theo grant, consent và policy. | Cho client đọc `orders.read`. |
| Phát hành OIDC claims | OP theo scope, consent, client và policy. | Chia sẻ `email` hoặc `profile`. |
| Điều khoản và thông báo quyền riêng tư của sản phẩm | Ứng dụng/tổ chức vận hành sản phẩm. | Thông báo mục đích lưu hồ sơ và lịch sử đơn hàng. |
| Quyền nghiệp vụ nội bộ | Ứng dụng/resource server. | Cho phép nhân viên xem đơn thuộc tenant của họ. |
| Thu hồi grant OAuth | AS/provider, theo endpoint và policy. | Ngăn refresh token tiếp tục cấp access token. |
| Xóa dữ liệu ứng dụng | Ứng dụng theo quy trình sản phẩm và nghĩa vụ áp dụng. | Xóa profile, lịch sử hoặc dữ liệu tài khoản theo yêu cầu hợp lệ. |

Ứng dụng phải mô tả rõ dữ liệu nào được nhận từ provider, dùng cho tính năng nào và có chia sẻ cho bên khác hay không. Không dùng consent OAuth cho một mục đích để suy ra consent cho mục đích khác.

## 7. Phiên provider và phiên ứng dụng là hai vòng đời riêng

OP có thể duy trì SSO session bằng cookie của provider. RP thường tạo local session riêng sau khi xác minh kết quả OIDC. Hai phiên có thể hết hạn hoặc bị thu hồi ở thời điểm khác nhau.

Ứng dụng chịu trách nhiệm local session:

- Tạo session sau khi xác minh kết quả xác thực và ánh xạ tài khoản nội bộ.
- Tạo lại session ID sau đăng nhập hoặc thay đổi mức đặc quyền để giảm session fixation.
- Cấu hình idle timeout, absolute timeout, cookie `Secure`, `HttpOnly`, `SameSite` và scope host/path phù hợp.
- Kết thúc phiên phía server khi logout, khóa tài khoản nội bộ hoặc phát hiện rủi ro.
- Không coi refresh token thành công là bằng chứng người dùng vừa tương tác hoặc vừa xác thực lại.

Provider chịu trách nhiệm OP session và khả năng phát hiện/đóng phiên theo các cơ chế hỗ trợ như RP-Initiated Logout, Front-Channel Logout hoặc Back-Channel Logout. Ứng dụng cần kiểm tra metadata/client registration và xử lý logout event đúng cách; không giả định mọi provider hỗ trợ tất cả cơ chế.

Logout cục bộ không nhất thiết kết thúc OP SSO session. Logout OP cũng không tự động thu hồi mọi access token đã phát hành hoặc xóa dữ liệu local account. Nếu cần thu hồi token/grant, ứng dụng phải gọi cơ chế revocation được hỗ trợ; nếu cần xóa dữ liệu, phải thực hiện quy trình riêng.

## 8. Account lifecycle: tạo, liên kết, khóa và xóa

Vòng đời tài khoản có ít nhất hai lớp: tài khoản tại provider và tài khoản trong ứng dụng. Chúng có thể có quan hệ một-nhiều hoặc một-một theo thiết kế, nhưng không nên mặc định hai bên luôn được tạo, khóa hoặc xóa đồng thời.

| Sự kiện | Provider thường chịu trách nhiệm | Ứng dụng cần xử lý |
|---|---|---|
| Đăng ký danh tính mới | Tạo và xác minh identity theo policy provider. | Tạo local account khi người dùng hoàn tất quy trình onboarding và policy cho phép. |
| Đổi mật khẩu/passkey/MFA | Quản lý credential và yếu tố xác thực của provider. | Không lưu credential provider; có thể yêu cầu xác thực lại theo policy ứng dụng. |
| Khóa tài khoản provider | Ngăn hoặc giới hạn xác thực tại provider. | Phát hiện khi token/session không còn hợp lệ; áp dụng trạng thái local theo hợp đồng và rủi ro. |
| Khóa tài khoản ứng dụng | Không nhất thiết biết hoặc có quyền thay đổi trạng thái local. | Từ chối đăng nhập/authorization trong sản phẩm, kết thúc local session và ghi audit. |
| Liên kết IdP thứ hai | Xác thực danh tính bên ngoài và phát hành kết quả OIDC. | Xác minh `(iss, sub)`, yêu cầu xác nhận và lưu mapping an toàn. |
| Gỡ liên kết IdP | Có thể thu hồi grant/consent liên quan nếu được yêu cầu. | Xác minh người dùng còn phương thức truy cập/khôi phục khác trước khi gỡ. |
| Xóa tài khoản provider | Xóa/ẩn danh identity theo quy trình provider. | Không giả định local account và dữ liệu ứng dụng tự bị xóa; xử lý theo chính sách riêng. |
| Xóa tài khoản ứng dụng | Không nhất thiết xóa identity tại provider. | Xóa/ẩn danh dữ liệu thuộc ứng dụng, thu hồi phiên/grant liên quan khi cần và xác nhận kết quả. |

Việc xóa tài khoản ở một bên không tự động xóa tài khoản bên kia. Giao diện phải nói rõ người dùng đang xóa tài khoản ứng dụng, gỡ một phương thức đăng nhập hay yêu cầu xóa danh tính tại provider. Không dùng từ “xóa tài khoản” cho các thao tác có kết quả khác nhau.

## 9. Trạng thái khóa, thu hồi và đồng bộ sự kiện

Provider có thể khóa danh tính, kết thúc OP session hoặc thu hồi grant. Ứng dụng có thể khóa local account, gỡ role hoặc kết thúc local session. Để phối hợp, hai bên cần xác định sự kiện nào được gửi, độ trễ chấp nhận được và cách xử lý khi không nhận được sự kiện.

Một số cơ chế có thể dùng:

- **Token introspection:** RS hỏi AS token còn active không, thường hữu ích với opaque token hoặc yêu cầu kiểm tra trạng thái trực tuyến.
- **Token revocation:** client gửi token đến revocation endpoint theo RFC 7009; kết quả và phạm vi thu hồi phụ thuộc AS.
- **Back-Channel Logout:** OP gửi Logout Token đã ký đến endpoint RP để kết thúc local session liên quan.
- **Front-Channel Logout/Session Management:** cơ chế qua browser/iframe, có thể chịu giới hạn cookie bên thứ ba và chính sách trình duyệt.
- **Event/webhook riêng:** provider và ứng dụng có thể trao đổi account status event nếu có hợp đồng bảo mật riêng; phải xác minh chữ ký, nguồn, timestamp, replay và idempotency.
- **Reauthentication/step-up:** ứng dụng yêu cầu xác thực lại khi cần mức hoặc độ mới xác thực cao hơn, dựa trên OIDC parameters/claims được hỗ trợ.

Không phải mọi sự kiện thay đổi mật khẩu đều bắt buộc kết thúc tất cả OP session; không phải mọi logout đều thu hồi access token ngay. Ứng dụng phải biết provider thực sự cam kết điều gì. Nếu thao tác có rủi ro cao, không nên chỉ dựa vào một claim cũ trong JWT dài hạn; có thể cần introspection, policy lookup hoặc xác thực lại.

## 10. Quyền riêng tư và luồng dữ liệu giữa provider với ứng dụng

Provider và ứng dụng có thể nhìn thấy các phần khác nhau của hoạt động người dùng:

- Provider thường biết client nào yêu cầu đăng nhập, thời điểm xác thực, phương thức/assurance được dùng, consent và một số thông tin thiết bị/rủi ro theo chính sách của provider.
- Ứng dụng thường biết hành động nghiệp vụ, dữ liệu sản phẩm, lịch sử sử dụng, local profile và quyền trong tenant.
- Provider không mặc nhiên cần biết mọi hành động nghiệp vụ sau khi cấp token.
- Ứng dụng không mặc nhiên cần nhận toàn bộ hồ sơ, credential hoặc lịch sử xác thực của provider.

Nguyên tắc thiết kế:

1. **Data minimization:** chỉ yêu cầu scope và claim cần cho tính năng; không xin `profile`, `email`, `phone` hoặc `address` nếu không có mục đích cụ thể.
2. **Purpose limitation:** nêu rõ dữ liệu được dùng cho đăng nhập, liên hệ, cá nhân hóa hay nghiệp vụ; không tái sử dụng ngoài mục đích đã thông báo.
3. **Retention:** xác định thời gian lưu claim/profile, log đăng nhập và mapping tài khoản; xóa hoặc ẩn danh khi không còn cần theo chính sách và nghĩa vụ áp dụng.
4. **Access control:** giới hạn nhân sự và dịch vụ có thể đọc dữ liệu identity; audit truy cập dữ liệu nhạy cảm.
5. **Transparency:** giải thích provider chia sẻ trường nào và ứng dụng lưu/xử lý trường nào; cung cấp cách cập nhật, unlink hoặc yêu cầu xóa.
6. **Separation:** không gửi password, MFA secret, recovery code hoặc refresh token của provider đến ứng dụng nếu giao thức không yêu cầu và thiết kế không cho phép.

Vai trò pháp lý như data controller, processor hoặc joint controller phụ thuộc mục đích, cách quyết định xử lý, hợp đồng và luật áp dụng; OAuth/OIDC không tự xác định vai trò pháp lý này. Các bên cần thỏa thuận trách nhiệm dữ liệu, xử lý yêu cầu của chủ thể dữ liệu, thông báo sự cố và thời hạn lưu trữ.

## 11. Mô hình tương tác và ví dụ trách nhiệm end-to-end

Một luồng đăng nhập và sử dụng ứng dụng có thể diễn ra như sau:

```mermaid
sequenceDiagram
    participant U as User
    participant RP as Application / RP
    participant OP as Identity Provider / OP / AS
    participant API as Resource Server
    U->>RP: Chọn đăng nhập
    RP->>RP: Tạo state, nonce, PKCE verifier
    RP-->>U: Redirect Authorization Request
    U->>OP: Authentication Request
    OP->>OP: Xác thực, áp dụng MFA/policy và consent
    OP-->>U: Redirect với authorization code
    U->>RP: Callback code + state
    RP->>RP: Kiểm tra state và đổi code bằng PKCE
    RP->>OP: Token request
    OP-->>RP: ID token và access token
    RP->>RP: Xác minh ID token, ánh xạ (iss, sub), tạo local session
    RP->>API: Request với access token
    API->>API: Xác minh token và policy nghiệp vụ
    API-->>RP: Resource response
    RP-->>U: Trải nghiệm ứng dụng
```

Phân công trong luồng:

- RP tạo state/nonce/PKCE và bảo vệ giao dịch callback.
- OP xác thực người dùng, áp dụng policy/consent và phát hành code/token.
- RP xác minh ID token, ánh xạ identity và quyết định có tạo local account/session hay không.
- RS xác minh access token theo issuer/audience/scope và áp dụng policy tài nguyên.
- Ứng dụng chịu trách nhiệm lưu dữ liệu nghiệp vụ, role, permission và xử lý yêu cầu xóa dữ liệu local.
- Provider chịu trách nhiệm credential, OP session và các sự kiện/token thuộc phạm vi provider đã cam kết.

## 12. Checklist thỏa thuận trách nhiệm và vận hành

Trước khi tích hợp provider vào sản phẩm, hãy thống nhất:

1. Provider đang đóng vai IdP, OP, AS hay kết hợp các vai trò nào?
2. Issuer, client ID, redirect URI, JWKS, token endpoint, UserInfo, revocation và logout endpoint được lấy từ nguồn metadata nào?
3. Phương thức xác thực/MFA, `acr`, `amr`, `auth_time` và account recovery nào được provider bảo đảm? Ứng dụng cần step-up ở tình huống nào?
4. Claim nào được phát hành, theo scope/consent nào, có pairwise subject không và claim có thể thay đổi ra sao?
5. Ứng dụng dùng `(iss, sub)` thế nào để ánh xạ local account; account linking yêu cầu xác minh và consent nào?
6. OAuth consent, consent chia sẻ claim, điều khoản sản phẩm và lựa chọn marketing được phân biệt ra sao?
7. Role/permission/tenant nào do ứng dụng quản lý; claim provider nào chỉ là đầu vào cho policy?
8. OP session, RP local session, access token, refresh token và grant có timeout/thu hồi khác nhau thế nào?
9. Provider gửi logout/account status event nào; cách xác minh, retry, replay protection và xử lý khi mất event ra sao?
10. Khi khóa/xóa tài khoản provider, ứng dụng khóa/xóa local account và dữ liệu nào? Khi xóa ứng dụng, provider có cần được thông báo không?
11. Ai xử lý yêu cầu truy cập, sửa, xóa hoặc xuất dữ liệu; thời hạn và bằng chứng hoàn tất là gì?
12. Log nào được chia sẻ giữa hai bên; có loại bỏ token, secret, credential và dữ liệu cá nhân không cần thiết không?
13. Ai chịu trách nhiệm incident response, thu hồi client credential, xoay khóa, thông báo người dùng và điều tra audit?
14. Có kiểm thử token sai issuer/audience, claim thiếu, subject pairwise, email thay đổi, account linking, logout trễ và deletion không?

Provider và ứng dụng cần phối hợp nhưng không thể thay thế trách nhiệm của nhau. Provider xác thực và phát hành claim/token theo hợp đồng; ứng dụng xác minh kết quả, quản lý local account, quyền nghiệp vụ, phiên và dữ liệu sản phẩm. Khi ranh giới này được ghi rõ trong kiến trúc, client registration, consent, vận hành và quy trình hỗ trợ người dùng, hệ thống tránh được việc cấp quyền sai, hợp nhất nhầm tài khoản hoặc xử lý dữ liệu vượt quá mục đích cần thiết.
