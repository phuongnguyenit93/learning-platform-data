# Nhà cung cấp danh tính gắn với tổ chức

Trong một nền tảng B2B, khách hàng thường muốn nhân viên dùng tài khoản doanh nghiệp để đăng nhập thay vì tạo mật khẩu mới cho từng dịch vụ. Keycloak có thể broker đăng nhập đến nhà cung cấp danh tính của khách hàng, sau đó đưa người dùng vào ngữ cảnh tổ chức phù hợp trong realm.

Liên kết **Identity Provider — IdP** với **Organization** nối hai loại cấu hình: nguồn xác thực bên ngoài và quan hệ thành viên của tổ chức. Đăng nhập thành công tại IdP, được thêm làm thành viên và được phép dùng một chức năng nghiệp vụ là ba kết quả khác nhau.

Bài học sử dụng mô hình của Keycloak 26.8.2, có khả năng dùng chung IdP giữa nhiều tổ chức. Đối chiếu phiên bản khi triển khai vì các bản cũ có giới hạn và vị trí cấu hình khác. Nội dung áp dụng đa nền tảng, không phụ thuộc Java hoặc Spring.

## 1. Ba lớp quan hệ cần giữ riêng

Giả sử ứng dụng `learning-platform` phục vụ tổ chức Acme. Nhân viên Acme đăng nhập qua một hệ thống OIDC của doanh nghiệp.

| Lớp | Câu hỏi | Ví dụ |
|---|---|---|
| Xác thực bên ngoài | Hệ thống nào xác nhận tài khoản? | IdP doanh nghiệp của Acme |
| Danh tính tại Keycloak | Tài khoản bên ngoài được liên kết với user nào trong realm? | User có subject `user-7c12` |
| Membership tổ chức | User thuộc organization nào, theo loại quan hệ nào? | Thành viên Acme, managed hoặc unmanaged |
| Phân quyền sản phẩm | User được làm gì trên tài nguyên của tenant? | Xem khóa học Acme, không quản trị Globex |

Một người có thể xác thực được tại IdP nhưng không được tự động gia nhập organization nếu cấu hình không cho phép. Một người là thành viên Acme cũng không tự có quyền quản trị mọi dữ liệu Acme.

Ở phía ứng dụng, token thông thường do Keycloak phát hành có issuer của realm Keycloak. Ứng dụng không mặc định nhận token của IdP bên ngoài thay cho access token Keycloak chỉ vì người dùng vừa đăng nhập qua IdP đó.

## 2. IdP tồn tại ở realm, liên kết tổ chức bổ sung ngữ cảnh

Trước hết, quản trị viên tạo cấu hình IdP tại realm. Với OIDC, cấu hình thường gồm issuer/discovery, client registration tại IdP ngoài, phương thức xác thực client, callback và cách ánh xạ thông tin. Với SAML, các ràng buộc metadata, chữ ký và định danh tương ứng cần được cấu hình đúng.

Sau đó IdP được liên kết với organization từ phần quản lý tổ chức. Theo mô hình Keycloak 26.8.2:

- Một organization có thể liên kết nhiều IdP.
- Một IdP có thể liên kết nhiều organization.
- Mỗi liên kết giữ cấu hình auto-membership và membership type riêng.

Quan hệ này được mô tả trong [Managing identity providers của Keycloak 26.8.2](https://github.com/keycloak/keycloak/blob/26.8.2/docs/documentation/server_admin/topics/organizations/managing-identity-providers.adoc).

```mermaid
flowchart TB
    R[Realm learning-b2b] --> I[IdP corporate-oidc]
    R --> A[Organization Acme]
    R --> G[Organization Globex]
    I -->|Liên kết A: quy tắc membership A| A
    I -->|Liên kết G: quy tắc membership G| G
```

Một IdP dùng chung có một cấu hình kết nối ở mức realm. Đổi issuer, credential, endpoint hoặc cấu hình chung của provider có thể ảnh hưởng mọi tổ chức dùng nó. Đổi một thuộc tính của liên kết Acme không đồng nghĩa đã đổi liên kết Globex.

## 3. Phân biệt client của ứng dụng và client broker

Một hệ thống có thể đồng thời có hai quan hệ client:

```text
Ứng dụng -> Keycloak
Keycloak -> IdP bên ngoài
```

Ở quan hệ đầu, ứng dụng là client của Keycloak và có callback tại ứng dụng. Ở quan hệ sau, Keycloak đóng vai trò relying party/service provider đối với IdP bên ngoài và có callback broker tại Keycloak.

Với một IdP OIDC có alias `acme-oidc`, callback broker thường có dạng:

```text
https://identity.example.org/realms/learning-b2b/broker/acme-oidc/endpoint
```

Đây là ví dụ; dùng URL hiển thị trong cấu hình provider và hostname/context path công khai thật. Không đăng ký callback của ứng dụng ở IdP ngoài khi IdP đó cần trả kết quả về Keycloak.

Giữ credential broker tại backend Keycloak và hệ thống quản lý bí mật phù hợp. Browser hoặc ứng dụng public không cần nhận secret này. Khi chia sẻ IdP giữa tổ chức, xác định rõ ai được sửa credential hoặc đích mà credential sẽ được gửi đến.

## 4. Chọn auto-membership và vòng đời tài khoản

### 4.1. Auto-membership khác auto-redirect

Hai tùy chọn này thường bị nhầm:

| Cấu hình | Điều nó điều khiển |
|---|---|
| Auto redirect tại domain routing | Người dùng được đưa đến IdP nào trong luồng đăng nhập phù hợp |
| Auto membership trên liên kết IdP–organization | Người đã xác thực có được thêm membership tự động khi vượt qua các điều kiện không |

Có thể dùng IdP để thuận tiện đăng nhập nhưng không cho tự gia nhập tổ chức. Khi đó membership được quản lý bằng invitation hoặc thao tác quản trị phù hợp.

Ngược lại, bật auto-membership không có nghĩa mọi lần đăng nhập đều được tự chuyển hướng; nó là quyết định onboarding sau quá trình xác thực và các kiểm tra liên quan.

### 4.2. Managed và unmanaged

Với liên kết mới theo tài liệu 26.8.2, auto-membership mặc định được bật và membership type mặc định là **Unmanaged**. Không dựa vào mặc định để quyết định bảo mật; ghi giá trị mong muốn vào hồ sơ cấu hình của từng tổ chức.

- **Unmanaged:** tài khoản có thể tồn tại trong realm độc lập với membership tổ chức.
- **Managed:** vòng đời tài khoản bị ràng buộc với tổ chức; thao tác gỡ membership hoặc xóa tổ chức có ảnh hưởng đến tài khoản theo mô hình này.

Managed không có nghĩa người dùng được quyền quản trị. Đây là loại quan hệ vòng đời, không phải một role nghiệp vụ.

Trong mô hình IdP dùng chung, Keycloak giới hạn một organization nhận loại managed đối với một IdP và yêu cầu auto-membership cho quan hệ managed. Điều này tránh để nhiều tổ chức cùng nhận quyền sở hữu vòng đời tài khoản qua cùng provider.

Nếu người dùng cần cộng tác nhiều tổ chức, phải phân tích hậu quả khi một tổ chức kết thúc quan hệ. Không chọn managed chỉ vì muốn bắt buộc đăng nhập qua IdP; đó là hai yêu cầu khác nhau.

## 5. Domain routing giúp tìm đường đăng nhập

Trong mô hình phiên bản 26.8.2, lựa chọn IdP cho domain và auto-redirect nằm trên cấu hình domain của organization. Đây là lớp routing; thông tin kết nối IdP vẫn ở realm, còn auto-membership nằm trên liên kết.

Ví dụ:

| Organization | Domain | IdP được route tới | Auto redirect |
|---|---|---|---|
| Acme | `acme.example` | `corporate-oidc` | Bật |
| Globex | `globex.example` | `corporate-oidc` | Bật |

Hai organization có thể dùng cùng provider nhưng có domain và quy tắc liên kết riêng. Khi người dùng nhập địa chỉ email, identity-first login có thể xác định ngữ cảnh và lựa chọn đường xác thực phù hợp.

Địa chỉ người dùng vừa nhập chưa phải bằng chứng họ sở hữu mailbox. Gõ `alice@acme.example` có thể giúp hệ thống chọn IdP, nhưng không tự tạo danh tính Alice hay quyền vào Acme.

Cần quản lý quyền khai báo domain của tổ chức trong quy trình onboarding khách hàng. Một trường domain trong giao diện cấu hình không thay thế toàn bộ quy trình xác nhận bên nào được quyền dùng domain đó trong sản phẩm.

### 5.1. Provider được ẩn không đồng nghĩa bị vô hiệu hóa

Những tùy chọn hiển thị IdP trên trang đăng nhập phục vụ trải nghiệm và lựa chọn provider. Không coi việc ẩn một nút như một cơ chế từ chối mọi đường xác thực qua provider đó.

Tương tự, các tham số gợi ý như `kc_idp_hint` hoặc ngữ cảnh organization là dữ liệu lựa chọn luồng. Client không được tự quyết định membership chỉ bằng việc gửi tên provider hoặc tên tổ chức.

### 5.2. Liên kết không tự bắt buộc mọi người dùng đi qua IdP

Người dùng realm có credential local hoặc các đường đăng nhập khác có thể có hành vi khác với một tài khoản mới được broker. Nếu yêu cầu của khách hàng là chỉ chấp nhận xác thực qua IdP doanh nghiệp, cần thiết kế và kiểm chứng authentication flow cùng các đường thay thế.

Không kết luận yêu cầu đã được đáp ứng chỉ vì email matching hoạt động trong một lần thử đăng nhập mới. Cần xem cả tài khoản đã tồn tại, người dùng có mật khẩu, tài khoản liên kết nhiều IdP và những đường khôi phục hoặc liên kết tài khoản.

## 6. Từ xác thực đến membership: các cổng kiểm tra

Luồng khái quát:

```mermaid
sequenceDiagram
    participant U as Người dùng
    participant K as Keycloak
    participant I as IdP bên ngoài
    participant A as Ứng dụng
    U->>K: Bắt đầu đăng nhập trong ngữ cảnh ứng dụng/tổ chức
    K->>K: Xác định luồng và organization phù hợp
    K-->>U: Điều hướng đến IdP
    U->>I: Xác thực
    I-->>K: Kết quả xác thực theo giao thức
    K->>K: Xác minh response và xử lý liên kết user
    K->>K: Kiểm tra quy tắc onboarding, domain/email và membership
    K-->>A: Kết quả đăng nhập/token theo cấu hình
    A->>A: Xác minh token và quyền của tenant đích
```

Trong đường tự động onboarding, phải có cả provider được tin cậy, liên kết phù hợp và các điều kiện membership tương ứng. Khi có nhiều tổ chức dùng chung IdP, việc chọn được IdP chưa đủ để quyết định người dùng thuộc mọi tổ chức.

Tài liệu [Authenticating members](https://github.com/keycloak/keycloak/blob/26.8.2/docs/documentation/server_admin/topics/organizations/authenticating-members.adoc) mô tả việc xác định ngữ cảnh tổ chức, kiểm tra từng liên kết và domain gate.

### 6.1. Tổ chức có domain

Trong 26.8.2, đường auto-membership theo domain yêu cầu email phù hợp và đã được xác minh theo quy tắc provider/Keycloak. Nếu cần xác minh tại Keycloak, SMTP và các bước hoàn tất onboarding phải hoạt động.

Không bật Trust Email chỉ để bỏ qua một lỗi gửi email. Chỉ tin khi IdP thật sự thiết lập quyền sở hữu địa chỉ theo mô hình được chấp nhận. Một OIDC provider trả `email_verified=false` vẫn không thiết lập email đã xác minh chỉ nhờ bật Trust Email; email bị thay đổi trong bước review cũng cần được xử lý đúng.

[Hướng dẫn nâng cấp 26.8.2](https://www.keycloak.org/docs/26.8.2/upgrading/#_migrating_to_26_8_2) mô tả thay đổi kiểm tra email và lưu ý rằng membership đã tồn tại không tự được rà soát lại bởi thay đổi này.

### 6.2. Tổ chức không có domain

Tổ chức không khai báo domain không có hàng rào matching email domain tương ứng trong đường auto-membership. Khi tổ chức đó là ứng viên hợp lệ và auto-membership được bật, phạm vi tiếp nhận người dùng qua provider có thể rộng hơn nhiều.

Điều này có thể phù hợp cho một cộng đồng hoặc nhóm cộng tác không ràng buộc email doanh nghiệp. Nó không nên được dùng như cách khắc phục tạm thời cho domain routing bị cấu hình sai của một tenant cần cô lập.

Với IdP dùng chung, kiểm chứng riêng trường hợp organization không có domain, đặc biệt khi đăng nhập không xác định trước một organization. Không suy ra rằng đã dùng chung IdP thì tất cả đường onboarding đều có cùng giới hạn.

### 6.3. Invitation là một đường onboarding riêng

Lời mời xác định tổ chức đích và có quy tắc khác với auto-membership theo domain. Trong mô hình được tham chiếu, người dùng hoàn tất invitation được thêm theo loại unmanaged; không nên áp dụng máy móc kết luận của domain gate cho luồng này.

Vì vậy quyền mời thành viên, đích organization, địa chỉ nhận, thời hạn và vòng đời invitation đều cần được quản lý. Tắt auto-membership không đồng nghĩa đã vô hiệu hóa khả năng gia nhập bằng lời mời được cấp hợp lệ.

## 7. Account linking phải tránh nhầm người dùng

Khi người đã có tài khoản local đăng nhập lần đầu qua IdP, hệ thống có thể cần liên kết tài khoản ngoài với user hiện có. Đây là một thao tác nhạy cảm: liên kết sai có thể khiến một danh tính ngoài kiểm soát tài khoản của người khác.

Không tự động ghép mọi tài khoản chỉ vì email bằng nhau mà chưa có bằng chứng tin cậy và flow xác minh phù hợp. Cần xem ai có thể thay đổi email tại IdP, trạng thái email đã xác minh và những kiểm tra của first broker login flow.

Nên hiểu rõ sự khác nhau giữa:

```text
Provider alias / danh tính ngoài
    -> user realm đã liên kết
    -> membership tổ chức
    -> tenant và quyền của ứng dụng
```

Không dùng provider alias làm tenant ID duy nhất: một provider có thể dùng chung nhiều organization. Không dùng email làm khóa tài khoản vĩnh viễn nếu email có thể đổi hoặc được tái cấp.

Nếu thay client registration tại IdP ngoài, issuer hoặc quy tắc subject, cần xem tác động đến liên kết danh tính đã có. Người dùng nhìn thấy cùng email không bảo đảm provider vẫn trả cùng định danh ngoài theo giao thức.

## 8. Mapping claim và quyền phải giữ phạm vi tổ chức

IdP có thể gửi group, bộ phận hoặc thuộc tính được dùng để ánh xạ role/group trong Keycloak. Cần xác định nguồn nào có thẩm quyền với mỗi thuộc tính và điều gì xảy ra khi giá trị thay đổi hoặc biến mất.

Một mapper cấp role quản trị rộng từ claim bên ngoài có phạm vi ảnh hưởng lớn hơn việc thêm membership. Đừng xem cấu hình mapper là một thay đổi hiển thị hồ sơ đơn giản.

Trong mô hình shared IdP, một mapper hướng tới group của Acme phải xác định đúng tổ chức; không được vô tình áp dụng cùng quyền cho Globex chỉ vì cả hai dùng chung nguồn xác thực. Cần đối chiếu khả năng mapper và quyền group của phiên bản đang dùng.

Các chế độ đồng bộ như import hoặc force cũng có ảnh hưởng khác nhau đến dữ liệu đã có. Nếu một lần onboarding cần thử lại sau xác minh email, đừng mặc định mọi mapper chỉ chạy khi import sẽ tự chạy lại như lần đầu.

### 8.1. Claim tổ chức không thay việc kiểm tra API

Ứng dụng cần nhận access token đã được xác minh và kiểm tra ngữ cảnh tổ chức/tenant phù hợp. Nếu client yêu cầu scope organization và mapper được cấu hình, token có thể chứa thông tin tổ chức theo hợp đồng.

Ví dụ minh họa một phần dữ liệu đã được xác minh:

```json
{
  "organization": {
    "acme": {
      "id": "organization-id-acme"
    }
  }
}
```

Việc có ID và thuộc tính cụ thể tùy mapper; không coi cấu trúc ví dụ là output mặc định của mọi hệ thống.

API vẫn phải ánh xạ organization vào tenant nghiệp vụ, kiểm tra hành động và ràng buộc dữ liệu. Một token có membership Acme không cho phép đọc tài liệu Globex chỉ vì API cũng tin cùng realm.

## 9. Quy trình cấu hình một tổ chức doanh nghiệp

Quy trình tham khảo cho Acme:

1. **Xác định yêu cầu nguồn danh tính.** Provider nào có thẩm quyền, ai được onboard, email/group nào đáng tin và tài khoản có sống độc lập với tổ chức không.
2. **Tạo IdP ở realm.** Cấu hình giao thức, issuer/metadata, callback và credential phù hợp; kiểm tra xác thực response và claim.
3. **Tạo hoặc chọn organization.** Ghi mapping với tenant nghiệp vụ và các domain theo quy trình onboarding đã xác minh.
4. **Liên kết IdP.** Chọn auto-membership và managed/unmanaged có chủ đích cho liên kết này.
5. **Cấu hình domain routing.** Chọn IdP cho domain và quyết định auto-redirect; không trộn nó với auto-membership.
6. **Rà authentication flow.** Realm hoặc custom flow đang dùng phải có những bước tổ chức cần thiết; không chỉ bật tính năng rồi giả định flow cũ đã đủ.
7. **Kiểm soát liên kết tài khoản và mapper.** Xác định điều kiện ghép user, mapping group/role và sync mode.
8. **Thiết lập token và API.** Chọn dữ liệu organization cần đưa vào token và cách API thực thi tenant context.
9. **Kiểm chứng nhiều đường vào.** Tài khoản mới, tài khoản cũ, invitation, provider dùng chung và trường hợp thiếu email đã xác minh.

Đây là quy trình thiết kế, không phải một script áp dụng nguyên trạng cho mọi phiên bản. Những thao tác tạo liên kết và domain routing nên được tự động hóa bằng giao diện/API đúng hợp đồng phiên bản khi hệ thống có nhiều khách hàng.

## 10. Đổi, gỡ liên kết và vô hiệu hóa không có cùng phạm vi

| Thao tác | Phạm vi cần đánh giá |
|---|---|
| Sửa auto-membership của một liên kết | Hành vi auto-onboarding cho tổ chức đó; không mặc định sửa lại mọi membership cũ |
| Gỡ liên kết IdP khỏi một tổ chức | Bỏ quan hệ đó; provider realm và những liên kết tổ chức khác vẫn có thể tồn tại |
| Vô hiệu hóa hoặc xóa provider ở realm | Có thể ảnh hưởng mọi tổ chức và user dùng provider |
| Xóa membership | Hậu quả phụ thuộc loại managed/unmanaged và vòng đời tài khoản |
| Xóa organization | Ảnh hưởng thành viên và dữ liệu cấu hình liên quan, cần kế hoạch riêng |

Gỡ liên kết không nên được coi như thao tác thu hồi tức thời mọi phiên hoặc token đã cấp. Nếu mục tiêu là chặn người dùng khỏi dữ liệu một tenant, cần kiểm soát membership/quyền ứng dụng và cửa sổ token/cache tương ứng.

Khi provider được dùng chung, đổi credential hoặc endpoint phải có danh sách các tổ chức bị ảnh hưởng. Một lần sửa nhằm khắc phục Acme có thể làm Globex không đăng nhập được nếu sửa đối tượng realm chung.

Nếu gỡ liên kết rồi dùng provider cho một tổ chức khác, rà lại mapper và mapping group cũ. Không mặc định toàn bộ quyền đã cấp hoặc liên kết user cũ đều được tự xóa theo ý định mới.

## 11. Quan sát và xử lý sự cố theo lớp

Log và audit cần giúp nối được provider, user realm, organization và tenant nghiệp vụ, với giới hạn dữ liệu phù hợp. Không ghi token bên ngoài, client secret, cookie hoặc assertion đầy đủ vào log hỗ trợ.

| Dấu hiệu | Những điểm cần kiểm tra |
|---|---|
| Email matching nhưng không redirect | Domain routing, auto-redirect, flow đang bound, tài khoản có credential và trạng thái provider |
| IdP đăng nhập thành công nhưng không có membership | Auto-membership của đúng liên kết, organization đích, domain gate, email verification, bước onboarding |
| Membership được thêm vào tổ chức ngoài dự kiến | Shared IdP, organization không domain, invitation hoặc ngữ cảnh chưa được xác định đúng |
| Người dùng bị tạo mới thay vì liên kết tài khoản | Định danh ngoài, first broker login flow, điều kiện linking, thay đổi provider/client |
| Có membership nhưng API từ chối | Scope/mapper token, audience, tenant context, quyền hành động hoặc dữ liệu nguồn |
| Chỉ một số tổ chức lỗi sau đổi credential | Phạm vi provider chung, khác biệt flow, domain và cấu hình liên kết |
| Xác minh email xong nhưng onboarding chưa hoàn tất | Authentication session, lần thử lại qua đúng tài khoản IdP, thời hạn và sync mode liên quan |

Tách kết quả xác thực ngoài khỏi kết quả onboarding. “IdP trả thành công” không đủ kết luận người dùng đã được phép vào tổ chức.

## 12. Các tình huống cần kiểm chứng khi triển khai

- Người dùng mới có email đã xác minh và đúng domain vào đúng organization dự kiến.
- Email chưa xác minh hoặc email bị thay đổi trong profile review không được dùng như bằng chứng domain tùy ý.
- Một provider dùng chung cho Acme và Globex không làm user được thêm rộng ngoài quy tắc.
- Organization không domain có hành vi đã được phê duyệt, không vô tình trở thành lối gia nhập rộng.
- Auto-membership tắt vẫn cho hành vi đăng nhập phù hợp nhưng không tự thêm membership bằng đường đó.
- Invitation hoạt động theo ngữ cảnh và loại membership đã xác định.
- Tài khoản local tồn tại, tài khoản mới và user liên kết nhiều nguồn không bị ghép nhầm.
- Khác biệt managed/unmanaged được hiểu trước khi gỡ membership hoặc xóa tổ chức.
- Gỡ một liên kết không làm hỏng tổ chức khác dùng chung IdP; đổi provider realm có kế hoạch phạm vi riêng.
- Token và API giữ đúng tenant khi người dùng chuyển tổ chức hoặc membership bị thu hồi.

Một liên kết IdP–organization được thiết kế đầy đủ phải giải thích được nguồn xác thực, điều kiện gia nhập, chủ sở hữu vòng đời tài khoản và quyền sử dụng dữ liệu. Tách rõ bốn yếu tố này giúp cung cấp SSO doanh nghiệp mà vẫn giữ ranh giới giữa các tổ chức trong cùng realm.