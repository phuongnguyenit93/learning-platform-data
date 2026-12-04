# Dùng cặp issuer-subject để liên kết tài khoản

Khi người dùng đăng nhập bằng OpenID Connect (OIDC), OpenID Provider (OP) gửi cho client một ID Token chứa các claim mô tả kết quả xác thực. Hai claim quan trọng để nhận diện tài khoản bên ngoài là `iss` (issuer) và `sub` (subject). Client nên dùng **cặp giá trị `(iss, sub)`** làm định danh ổn định cho danh tính được OP cấp.

`sub` một mình không đủ để nhận diện toàn cục vì hai issuer khác nhau có thể phát hành cùng một giá trị subject cho hai người khác nhau. Ngược lại, email, tên hiển thị hoặc username có thể thay đổi, được tái sử dụng hoặc không duy nhất. Dùng cặp issuer-subject giúp ứng dụng liên kết đúng danh tính OIDC với tài khoản nội bộ, kể cả khi người dùng đăng nhập qua nhiều nhà cung cấp.

Trong module `SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC`, hiểu đúng cặp `iss` và `sub` là nền tảng cho quản lý danh tính, đăng nhập nhiều nhà cung cấp và liên kết tài khoản an toàn trên web, mobile và dịch vụ. Nội dung áp dụng chung cho OAuth 2.0/OIDC, không phụ thuộc Java, Spring hay framework cụ thể.

## 1. Issuer và subject có ý nghĩa gì?

- **Issuer (`iss`)** xác định OP đã phát hành ID Token. Giá trị này là issuer identifier được công bố trong OIDC Discovery và phải được so khớp chính xác.
- **Subject (`sub`)** là định danh người dùng do issuer cấp. Theo OIDC Core, subject phải là định danh cục bộ duy nhất trong phạm vi issuer, không được tái gán cho một người khác và chỉ chứa ký tự ASCII với độ dài tối đa 255 ký tự.

Ví dụ một ID Token đã được xác minh có thể chứa:

```json
{
  "iss": "https://identity.example.com",
  "sub": "00u8abc123xyz789",
  "aud": "web-client-42",
  "exp": 1796385600,
  "iat": 1796382000
}
```

Trong ví dụ, `https://identity.example.com` là issuer và `00u8abc123xyz789` là subject mà issuer đó gán cho người dùng. Ứng dụng nhận diện danh tính ngoài bằng cả hai giá trị:

```text
(iss, sub) = ("https://identity.example.com", "00u8abc123xyz789")
```

Nếu một OP khác phát hành token với `sub` cũng bằng `00u8abc123xyz789`, đó vẫn là một danh tính khác vì issuer khác nhau. Vì vậy, không lưu hoặc tra cứu `sub` như một khóa toàn cục độc lập.

### So khớp chính xác issuer

`iss` là một identifier, không phải một tên miền để ứng dụng tự chuẩn hóa. Client phải so sánh giá trị trong ID Token với issuer đã cấu hình và xác minh trước đó. Không tự bỏ dấu `/` cuối, đổi scheme, đổi host hoặc coi hai URL gần giống là một issuer.

Ví dụ, các giá trị sau là các issuer identifier khác nhau:

```text
https://identity.example.com
https://identity.example.com/
http://identity.example.com
https://login.example.com
```

Ứng dụng chỉ được chấp nhận issuer nằm trong cấu hình tin cậy. Không lấy `iss` từ token chưa xác minh để tự động truy cập discovery endpoint hoặc JWKS; phải thiết lập trust trước khi xác minh token.

## 2. Vì sao dùng cặp `(iss, sub)` thay cho email hoặc username?

Email và username là thuộc tính hồ sơ, không phải khóa định danh OIDC bền vững. Chúng có thể thay đổi, không được cung cấp, trùng nhau hoặc được tái sử dụng sau khi một tài khoản đóng. Một địa chỉ email cũng có thể xuất hiện ở nhiều issuer với chính sách xác minh khác nhau.

| Giá trị | Có phù hợp làm khóa định danh OIDC không? | Lý do |
| --- | --- | --- |
| `sub` | Chỉ khi kết hợp với `iss` | Subject duy nhất trong phạm vi issuer, không nhất thiết duy nhất giữa các issuer. |
| `(iss, sub)` | Có | Xác định subject trong không gian định danh của issuer đã phát hành. |
| `email` | Không | Có thể thay đổi, thiếu, trùng hoặc được tái sử dụng. |
| `preferred_username` | Không | Là tên hiển thị/đăng nhập theo chính sách OP, không bảo đảm duy nhất hay bất biến. |
| `name` | Không | Dữ liệu hồ sơ có thể thay đổi và nhiều người có thể trùng tên. |

Ngay cả claim `email_verified: true` cũng không biến email thành khóa định danh lâu dài. Claim này cho biết issuer đã xác minh email theo chính sách của họ tại thời điểm phát hành; nó không bảo đảm email không đổi, không được tái sử dụng hoặc hai issuer có cùng cách xác minh.

Ứng dụng có thể dùng email để hiển thị, gửi thông báo hoặc gợi ý người dùng tìm tài khoản. Nhưng quyết định liên kết danh tính phải dựa trên bằng chứng xác thực và quy trình kiểm soát riêng, không tự động ghép tài khoản chỉ vì hai email giống nhau.

## 3. Public subject và pairwise subject

OIDC định nghĩa hai loại subject identifier phổ biến:

| Loại | Đặc điểm | Hệ quả cho ứng dụng |
| --- | --- | --- |
| **Public subject** | Cùng một subject được dùng cho các client của issuer theo phạm vi công bố. | Các client có thể nhận cùng `sub` cho cùng người dùng; việc chia sẻ identifier cần tuân thủ chính sách quyền riêng tư. |
| **Pairwise subject** | Issuer tạo subject khác nhau cho từng sector identifier. Các client trong cùng sector có thể dùng chung subject, còn client thuộc sector khác nhận giá trị khác. | Giảm khả năng các ứng dụng độc lập liên kết hoạt động của cùng một người dùng chỉ bằng subject. |

Với pairwise subject, cùng một người có thể nhận:

```text
Client A: (iss = https://id.example.com, sub = p-7f2a...)
Client B: (iss = https://id.example.com, sub = p-91bc...)
```

Hai subject có thể khác nhau dù cùng người dùng và cùng issuer. Đây là hành vi có chủ đích nhằm giảm khả năng theo dõi chéo giữa các ứng dụng. Client không được giả định rằng `sub` sẽ giống nhau giữa mọi client.

Sector identifier được xác định theo quy tắc OIDC, thường gắn với các redirect URI của client hoặc một sector identifier URI do OP hỗ trợ. Nếu nhiều client cùng thuộc một sector theo cấu hình OP, chúng có thể nhận cùng pairwise subject. Khi thay đổi domain, redirect URI hoặc cấu hình sector, cách OP tính subject có thể bị ảnh hưởng; cần đánh giá tác động trước khi triển khai.

### Ảnh hưởng khi liên kết nhiều client

Nếu một tổ chức vận hành web app và mobile app dưới hai client OIDC riêng, không nên mặc định chúng nhận cùng `sub`. Nếu ứng dụng cần cùng một tài khoản nội bộ trên cả hai nền tảng, cần một quy trình liên kết danh tính có xác minh hoặc một thiết kế sector phù hợp được OP hỗ trợ. Không suy ra hai subject thuộc cùng người chỉ dựa trên tên, email hoặc thời điểm đăng nhập.

## 4. Mô hình lưu danh tính bên ngoài

Ứng dụng nên tách tài khoản nội bộ khỏi danh tính do OP cấp. Tài khoản nội bộ có một ID do hệ thống tự quản lý; một tài khoản có thể liên kết một hoặc nhiều danh tính bên ngoài theo chính sách sản phẩm.

Ví dụ mô hình dữ liệu logic:

| Trường | Vai trò |
| --- | --- |
| `local_user_id` | ID nội bộ, không phụ thuộc nhà cung cấp đăng nhập. |
| `issuer` | Giá trị `iss` đã xác minh chính xác. |
| `subject` | Giá trị `sub` đã xác minh chính xác. |
| `linked_at` | Thời điểm danh tính được liên kết. |
| `last_authenticated_at` | Thời điểm danh tính này được xác thực gần nhất. |
| `status` | Trạng thái liên kết, ví dụ active hoặc revoked. |

Hệ thống cần ràng buộc duy nhất trên cặp `(issuer, subject)` để một danh tính ngoài không thể liên kết đồng thời với nhiều tài khoản nội bộ nếu chính sách không cho phép. Đồng thời, `local_user_id` có thể xuất hiện ở nhiều bản ghi nếu một người dùng chủ động liên kết nhiều OP.

Ví dụ dữ liệu:

```json
{
  "local_user_id": "usr_8f31",
  "issuer": "https://identity.example.com",
  "subject": "00u8abc123xyz789",
  "linked_at": "2026-12-04T09:30:00Z",
  "status": "active"
}
```

Không ghi ID Token, access token hoặc refresh token vào bảng liên kết danh tính như thể chúng là định danh. Token có vòng đời và mục đích riêng; ứng dụng chỉ cần lưu các claim đã xác minh và thông tin liên kết tối thiểu cần thiết. Nếu cần lưu token để gọi API, quản lý chúng trong kho bí mật hoặc vùng lưu trữ được bảo vệ riêng.

## 5. Quy trình đăng nhập và tìm tài khoản bằng issuer-subject

Khi người dùng đăng nhập qua OIDC, ứng dụng cần hoàn tất xác minh token trước khi tìm hoặc tạo tài khoản nội bộ.

```mermaid
flowchart TD
    A[Người dùng chọn OP đã tin cậy] --> B[Thực hiện OIDC Authorization Code + PKCE]
    B --> C[Nhận token response]
    C --> D[Xác minh chữ ký và claim ID Token]
    D --> E{iss và sub hợp lệ?}
    E -->|Không| X[Từ chối đăng nhập]
    E -->|Có| F[Tìm external identity theo cặp iss + sub]
    F --> G{Đã liên kết?}
    G -->|Có| H[Tải local_user_id tương ứng]
    G -->|Chưa| I[Áp dụng chính sách đăng ký tài khoản]
    I --> J[Tạo tài khoản hoặc yêu cầu quy trình liên kết]
    H --> K[Tạo phiên ứng dụng]
    J --> K
```

Các bước cốt lõi:

1. Chọn OP từ cấu hình hoặc danh sách issuer tin cậy; không nhận issuer tùy ý từ token chưa xác minh.
2. Thực hiện OIDC Authorization Code Flow, thường kết hợp PKCE cho public client.
3. Xác minh ID Token: chữ ký, `iss`, `aud`, `exp`, `iat`, `nonce` và các điều kiện OIDC liên quan.
4. Lấy cặp `(iss, sub)` từ ID Token đã xác minh.
5. Tra cứu bản ghi external identity bằng cả issuer và subject.
6. Nếu đã có liên kết active, tải tài khoản nội bộ tương ứng và tạo phiên theo chính sách ứng dụng.
7. Nếu chưa có liên kết, áp dụng chính sách đăng ký mới hoặc yêu cầu quy trình liên kết tài khoản rõ ràng.

Trong OIDC, nếu client gọi UserInfo Endpoint, claim `sub` trong UserInfo Response phải khớp `sub` của ID Token đã xác minh. Nếu không khớp, client không được dùng các claim UserInfo đó để cập nhật hồ sơ của phiên hiện tại.

## 6. Liên kết hai tài khoản an toàn

Liên kết tài khoản (account linking) cho phép người dùng đăng nhập cùng một tài khoản nội bộ bằng nhiều danh tính, ví dụ một OP của doanh nghiệp và một OP cá nhân. Đây là thao tác nhạy cảm vì nếu kẻ tấn công liên kết danh tính của họ vào tài khoản nạn nhân, họ có thể duy trì quyền truy cập ngay cả sau khi nạn nhân đổi mật khẩu ở nhà cung cấp khác.

Một quy trình an toàn nên yêu cầu người dùng đã đăng nhập vào tài khoản nội bộ và chủ động bắt đầu thao tác liên kết:

1. **Xác minh phiên hiện tại:** yêu cầu phiên đang đăng nhập hợp lệ; với thao tác rủi ro cao, yêu cầu xác thực lại hoặc step-up authentication.
2. **Thông báo mục đích:** cho biết nhà cung cấp mới sẽ được liên kết và có thể dùng để đăng nhập tài khoản nội bộ.
3. **Tạo giao dịch OIDC riêng:** dùng state, nonce và PKCE mới; ràng buộc giao dịch với đúng local user và phiên đang đăng nhập.
4. **Xác thực danh tính mới:** chuyển người dùng đến OP thứ hai và hoàn tất OIDC flow.
5. **Xác minh đầy đủ ID Token:** kiểm tra issuer, chữ ký, audience, thời hạn, nonce và các claim bắt buộc.
6. **Kiểm tra xung đột:** tìm `(iss, sub)` đã được liên kết chưa. Nếu nó thuộc tài khoản nội bộ khác, dừng và yêu cầu quy trình xử lý có kiểm soát; không tự chuyển liên kết.
7. **Xác nhận và ghi liên kết:** hiển thị thông tin nhà cung cấp đã xác minh, yêu cầu xác nhận cuối cùng và lưu mapping một cách nguyên tử.
8. **Thông báo và kiểm toán:** thông báo cho chủ tài khoản qua kênh đã đăng ký và ghi nhận thời điểm, issuer, thao tác và kết quả mà không lưu token bí mật.

### Không tự động liên kết chỉ vì email giống nhau

Một lỗi nghiêm trọng là tìm tài khoản nội bộ bằng email trong ID Token rồi tự gắn `(iss, sub)` mới vào tài khoản đó. Email có thể chưa được xác minh, được tái sử dụng, thuộc nhiều tenant hoặc được hai issuer quản lý theo các chính sách khác nhau.

Ngay cả khi `email_verified` là `true`, ứng dụng vẫn cần một bằng chứng liên kết rõ ràng. Cách an toàn là người dùng chứng minh quyền kiểm soát cả tài khoản nội bộ đang đăng nhập và danh tính mới trong cùng quy trình, sau đó xác nhận liên kết. Email chỉ nên được dùng để hiển thị hoặc hỗ trợ tìm tài khoản theo chính sách, không làm bằng chứng duy nhất để ghép tài khoản.

### Bảo vệ giao dịch liên kết

- Dùng state ngẫu nhiên, một lần và ràng buộc với local user/session đang đăng nhập để phòng CSRF và account-linking injection.
- Dùng nonce cho OIDC và xác minh nonce trong ID Token.
- Dùng PKCE cho Authorization Code Flow, đặc biệt với public client.
- Không cho tham số `return_to`, `user_id` hoặc issuer từ trình duyệt quyết định tài khoản đích nếu chưa được kiểm soát phía máy chủ.
- Dùng thao tác ghi có kiểm soát duy nhất để tránh hai yêu cầu đồng thời liên kết cùng một external identity vào hai local account.
- Yêu cầu xác thực lại trước khi thêm hoặc xóa phương thức đăng nhập quan trọng.

## 7. Xử lý xung đột và các tình huống đặc biệt

| Tình huống | Cách xử lý |
| --- | --- |
| `(iss, sub)` đã gắn với tài khoản hiện tại | Không tạo bản ghi trùng; hiển thị danh tính đã liên kết. |
| `(iss, sub)` đã thuộc tài khoản nội bộ khác | Từ chối liên kết trực tiếp; yêu cầu người dùng chứng minh quyền sở hữu cả hai tài khoản hoặc dùng quy trình hỗ trợ có kiểm soát. |
| Email giống nhau nhưng chưa có mapping | Không tự động ghép; yêu cầu đăng nhập và xác nhận liên kết. |
| `sub` giống nhưng `iss` khác | Xem là hai danh tính ngoài riêng biệt. |
| Cùng người nhưng pairwise `sub` khác giữa hai client | Không tự suy luận; dùng quy trình liên kết đã xác minh hoặc cấu hình sector được OP hỗ trợ. |
| Issuer thay đổi URL | Xem là thay đổi trust/migration; xác minh OP và ánh xạ danh tính bằng quy trình có kiểm soát. |
| UserInfo `sub` khác ID Token `sub` | Từ chối UserInfo Response cho phiên đó và ghi nhận lỗi xác minh. |
| Người dùng muốn hủy liên kết | Xác minh lại người dùng, kiểm tra còn phương thức đăng nhập khác và cập nhật trạng thái mapping an toàn. |

Nếu một local account chỉ có một danh tính ngoài làm phương thức đăng nhập duy nhất, việc hủy liên kết có thể khiến người dùng mất quyền truy cập. Trước khi cho phép unlink, ứng dụng nên yêu cầu thiết lập phương thức khôi phục hoặc đăng nhập thay thế, xác thực lại và thông báo kết quả.

## 8. Di chuyển issuer hoặc thay đổi nhà cung cấp danh tính

Khi tổ chức chuyển từ OP cũ sang OP mới, issuer và subject có thể đều thay đổi. Không nên giả định `sub` ở issuer mới sẽ bằng `sub` ở issuer cũ. Cũng không nên tự ghép hai tài khoản chỉ vì email giống nhau.

Quy trình migration nên:

- Xác minh và phê duyệt issuer mới trước khi nhận token.
- Yêu cầu người dùng đăng nhập bằng danh tính cũ và danh tính mới, hoặc sử dụng quy trình migration có bằng chứng đáng tin cậy từ hai nhà cung cấp.
- Tạo mapping rõ ràng từ `(old_iss, old_sub)` sang `(new_iss, new_sub)` sau khi xác minh quyền kiểm soát.
- Lưu lịch sử thay đổi để kiểm toán và có khả năng điều tra khi phát sinh tranh chấp.
- Xác định thời điểm ngừng chấp nhận issuer cũ, xử lý phiên/token còn hiệu lực và thông báo người dùng.

Issuer identifier thay đổi là thay đổi cấu hình trust, không phải thao tác đổi chuỗi đơn giản trong cơ sở dữ liệu. Cần phân biệt việc OP đổi domain, đổi tenant, thay subject format và chuyển hẳn sang nhà cung cấp mới.

## 9. Ví dụ: một người dùng liên kết hai nhà cung cấp đăng nhập

Một người dùng có tài khoản nội bộ `usr_8f31` trong ứng dụng quản lý công việc. Ban đầu họ đăng nhập bằng OP của công ty:

```text
Issuer:  https://login.company.example
Subject: emp-10482
Local:   usr_8f31
```

Sau đó người dùng muốn thêm OP cá nhân để có phương thức đăng nhập dự phòng. Họ đăng nhập vào `usr_8f31`, chọn “Liên kết tài khoản”, xác thực tại OP cá nhân và xác nhận. ID Token mới sau khi xác minh có:

```text
Issuer:  https://accounts.personal.example
Subject: user-7c91a
Local:   usr_8f31
```

Hệ thống lưu hai external identity riêng cùng trỏ đến một local account:

| Issuer | Subject | Local user |
| --- | --- | --- |
| `https://login.company.example` | `emp-10482` | `usr_8f31` |
| `https://accounts.personal.example` | `user-7c91a` | `usr_8f31` |

Khi người dùng đăng nhập lần sau, ứng dụng xác minh ID Token, lấy đúng cặp issuer-subject và tra cứu mapping. Nếu đăng nhập qua OP công ty, mapping đầu tiên được dùng; nếu đăng nhập qua OP cá nhân, mapping thứ hai được dùng. Email hoặc tên hiển thị có thể khác nhau mà vẫn xác định đúng cùng local account vì mapping dựa trên danh tính đã xác minh.

## 10. Checklist triển khai

- [ ] Chỉ xử lý `iss` và `sub` sau khi ID Token đã được xác minh.
- [ ] Dùng cặp `(iss, sub)` làm khóa external identity; không dùng riêng `sub`, email hoặc username.
- [ ] So khớp `iss` chính xác với issuer đã cấu hình tin cậy.
- [ ] Bảo đảm mapping `(issuer, subject)` có ràng buộc duy nhất trong kho danh tính.
- [ ] Hiểu sự khác nhau giữa public và pairwise subject; không giả định cùng `sub` giữa các client.
- [ ] Nếu gọi UserInfo, xác minh `sub` của UserInfo khớp `sub` trong ID Token.
- [ ] Chỉ liên kết tài khoản khi người dùng đã xác thực vào tài khoản đích và xác minh danh tính mới.
- [ ] Không tự động ghép tài khoản chỉ vì email giống nhau, kể cả khi có `email_verified`.
- [ ] Dùng state, nonce, PKCE và kiểm tra phiên cho giao dịch liên kết.
- [ ] Xử lý xung đột khi external identity đã thuộc local account khác.
- [ ] Ghi audit event và thông báo khi thêm/hủy liên kết; không ghi token vào log.
- [ ] Có quy trình unlink và migration issuer an toàn, tránh khóa người dùng khỏi tài khoản.

Cặp `(iss, sub)` xác định một danh tính OIDC trong phạm vi issuer. Khi lưu cặp này tách biệt khỏi tài khoản nội bộ, ứng dụng có thể hỗ trợ nhiều nhà cung cấp đăng nhập mà không phụ thuộc email hoặc tên người dùng. Việc liên kết chỉ nên diễn ra sau khi xác minh cả phiên tài khoản đích lẫn danh tính mới, có kiểm soát xung đột và lưu vết đầy đủ.
