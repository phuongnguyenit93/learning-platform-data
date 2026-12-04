# Kiểm thử danh tính giống nhau từ các issuer khác nhau

Một hệ thống multi-tenant có thể cho phép người dùng đăng nhập qua nhiều OpenID Provider (OP) hoặc Identity Provider (IdP). Ví dụ, tenant A dùng nhà cung cấp danh tính của doanh nghiệp A, tenant B dùng nhà cung cấp của doanh nghiệp B, còn một ứng dụng SaaS có thể hỗ trợ thêm đăng nhập bằng tài khoản cá nhân. Các issuer khác nhau có thể phát hành những claim trông giống nhau, chẳng hạn cùng giá trị `sub`, cùng email hoặc cùng tên hiển thị.

Sự giống nhau của claim không chứng minh hai danh tính là một. Trong OpenID Connect (OIDC), danh tính chủ thể được xác định trong phạm vi issuer. Vì vậy, cặp **issuer (`iss`) và subject (`sub`)** là khóa định danh cơ bản của một external identity. Hai issuer khác nhau có thể cùng phát hành `sub=user-123` cho hai người khác nhau; hệ thống phải giữ chúng thành hai danh tính riêng.

Kiểm thử cần xác nhận ứng dụng không gộp nhầm người dùng, không đưa một danh tính vào tenant sai và không cho token từ issuer này truy cập tài nguyên của tenant khác. Bài học trình bày cách xây dựng test matrix cho nhiều issuer, nhiều tenant và các tình huống trùng claim trong OAuth 2.0/OIDC.

Sau bài học, người học có thể:

- Giải thích vì sao `sub` không phải định danh toàn cục độc lập với issuer.
- Thiết kế khóa external identity từ cặp `iss` và `sub`.
- Phân biệt external identity, application account và tenant membership.
- Kiểm thử trường hợp nhiều issuer phát hành cùng `sub`, email hoặc tên hiển thị.
- Xác minh issuer, audience, nonce, chữ ký và tenant context trong luồng OIDC.
- Kiểm tra việc phân tách dữ liệu, quyền và phiên giữa các tenant.
- Thiết kế test âm cho issuer mix-up, account collision, JIT provisioning và account linking.
- Đọc kết quả kiểm thử để phát hiện lỗi gộp danh tính hoặc truy cập chéo tenant.

## 1. Vì sao cùng một subject không có nghĩa là cùng một người?

Trong ID token OIDC, `sub` là định danh chủ thể do issuer cấp. Giá trị này chỉ có ý nghĩa trong không gian định danh của issuer đó. Ví dụ:

~~~json
{
  "iss": "https://idp.alpha.example",
  "sub": "user-123",
  "aud": "saas-client",
  "email": "alex@example.net"
}
~~~

Một issuer khác có thể phát hành:

~~~json
{
  "iss": "https://login.beta.example",
  "sub": "user-123",
  "aud": "saas-client",
  "email": "alex@example.net"
}
~~~

Mặc dù `sub` và email giống nhau, hai ID token thuộc hai issuer khác nhau. Nếu ứng dụng dùng riêng `sub` hoặc email làm khóa tài khoản, nó có thể gắn nhầm danh tính, ghi đè hồ sơ hoặc cấp quyền vào tài khoản của người khác.

Khóa external identity nên dựa trên cặp:

~~~text
external_identity_key = (issuer, subject)
~~~

Trong cơ sở dữ liệu, có thể đặt ràng buộc duy nhất:

~~~sql
UNIQUE (issuer, subject)
~~~

Đây là định danh của external identity. Application account là đối tượng nội bộ có thể liên kết một hoặc nhiều external identity theo chính sách. Tenant membership là quan hệ xác định account hoặc identity được phép hoạt động trong tenant nào. Ba đối tượng này cần được mô hình hóa riêng để tránh việc trùng claim tự động kéo theo gộp tài khoản hoặc mở rộng quyền.

### 1.1. Issuer là một phần của định danh

`iss` xác định OpenID Provider phát hành ID token. Client phải so sánh issuer trong ID token với issuer đã được cấu hình và tin cậy cho giao dịch. Không được chấp nhận một issuer chỉ vì tên miền, email hoặc giao diện đăng nhập trông quen thuộc.

Issuer Identifier trong OIDC là một URL HTTPS được cấu hình theo metadata tin cậy. Khi xác minh, so sánh giá trị issuer chính xác theo giao thức; không tự chuẩn hóa bằng cách bỏ path, đổi chữ hoa/thường hoặc tùy tiện bỏ dấu slash cuối. Hai issuer có chuỗi khác nhau không được coi là một chỉ vì chúng có thể trỏ tới cùng hạ tầng.

Không lấy issuer tùy ý từ query parameter, form, header hoặc nội dung callback để tự động tải discovery metadata. Tenant cần có danh sách issuer được quản trị trước hoặc một cơ chế onboarding issuer có xác minh và phê duyệt.

### 1.2. Subject có thể là public hoặc pairwise

OIDC hỗ trợ subject identifier theo hai dạng:

- **Public subject:** issuer có thể dùng cùng một subject identifier cho người dùng giữa nhiều client.
- **Pairwise subject:** issuer tạo subject khác nhau cho các client hoặc sector khác nhau để giảm khả năng liên kết hoạt động của người dùng giữa các ứng dụng.

Vì vậy:

- Cùng issuer và cùng `sub` là cùng external identity theo định danh OIDC.
- Cùng issuer nhưng `sub` khác nhau là các external identity khác nhau, trừ khi có cơ chế liên kết riêng được xác minh.
- Cùng người thật nhưng pairwise `sub` khác nhau không thể tự động nhận diện là một chỉ từ token.
- Cùng `sub` từ hai issuer khác nhau là hai external identity khác nhau.

Ứng dụng không nên tự suy luận quan hệ con người từ giá trị subject. Nếu sản phẩm cần liên kết nhiều external identity vào một application account, hãy dùng account linking với xác minh quyền kiểm soát cả tài khoản hiện tại và danh tính mới.

### 1.3. Email và tên hiển thị không phải khóa định danh

Email, preferred username, tên hiển thị và số điện thoại là thuộc tính hồ sơ. Chúng có thể thay đổi, được cấp lại, dùng chung hoặc mang semantics khác nhau giữa các issuer.

Ngay cả khi hai token đều có `email_verified=true`, điều đó chỉ thể hiện issuer tương ứng đã xác minh email theo chính sách của họ. Nó không chứng minh hai issuer cùng quản lý một danh tính duy nhất, cũng không chứng minh hai application account nên được hợp nhất.

Một hệ thống có thể dùng email làm tín hiệu gợi ý cho người dùng khi họ chủ động liên kết tài khoản, nhưng không dùng nó để tự động gộp danh tính hoặc bỏ qua xác minh.

## 2. Phân biệt external identity, application account và tenant membership

Thiết kế multi-tenant cần tách ba lớp dữ liệu:

| Đối tượng | Khóa hoặc quan hệ điển hình | Câu hỏi được trả lời |
|---|---|---|
| External identity | `(iss, sub)` | Issuer nào đã xác thực chủ thể nào? |
| Application account | `account_id` nội bộ | Người dùng có hồ sơ và dữ liệu nội bộ nào trong dịch vụ? |
| Tenant membership | `(tenant_id, account_id)` hoặc quan hệ tương đương | Account được tham gia và có quyền gì trong tenant này? |

Ví dụ, cùng một application account có thể được phép tham gia hai tenant nếu sản phẩm hỗ trợ mô hình đó. Một tenant cũng có thể cho phép nhiều external identity đăng nhập vào cùng account sau khi các identity được liên kết có xác minh.

Một mô hình dữ liệu minh họa:

~~~text
ExternalIdentity
  identity_id
  issuer
  subject
  created_at
  verified_at

ApplicationAccount
  account_id
  status
  profile_reference

AccountIdentityLink
  account_id
  identity_id
  linked_at
  link_method

TenantMembership
  tenant_id
  account_id
  status
  role
  joined_at
~~~

Các bảng có thể được triển khai khác nhau, nhưng ràng buộc và trách nhiệm cần rõ:

- Một cặp `(issuer, subject)` không được tạo ra hai bản ghi external identity ngoài chủ đích.
- Một external identity không được tự động chuyển sang account khác.
- Membership phải được kiểm tra độc lập với việc xác thực thành công.
- Role và quyền phải thuộc đúng tenant context.
- Nếu một account được tham gia nhiều tenant, dữ liệu và quyền của từng membership vẫn phải được phân tách.

Trong một số sản phẩm, external identity được phép đăng nhập vào nhiều tenant mà không cần tạo application account toàn cục; khi đó khóa quan hệ có thể bao gồm tenant. Dù chọn mô hình nào, không được bỏ `iss` khỏi định danh OIDC và không được dùng `sub` đơn lẻ để phân biệt người dùng giữa issuer.

## 3. Ràng buộc issuer với tenant

Tenant cần xác định những issuer nào được phép xác thực người dùng của mình. Đây là cấu hình tin cậy và cần được quản trị giống cấu hình bảo mật khác.

Ví dụ:

| Tenant | Issuer được phép | Chính sách |
|---|---|---|
| `tenant-alpha` | `https://idp.alpha.example` | Chỉ SSO của doanh nghiệp Alpha |
| `tenant-beta` | `https://login.beta.example` | SSO của doanh nghiệp Beta |
| `tenant-public` | `https://accounts.example.net` | Đăng nhập tài khoản cá nhân |

Khi người dùng bắt đầu đăng nhập từ tenant Alpha, ứng dụng phải chọn issuer từ cấu hình của tenant Alpha. Callback phải tiếp tục gắn với cùng tenant và issuer đã chọn. Không được để người dùng sửa tham số `iss` hoặc tenant trong URL để thay đổi nguồn danh tính sau khi luồng đã bắt đầu.

### 3.1. Tenant context phải được lưu trong transaction

Một authorization transaction nên lưu tối thiểu:

- Tenant ID đã chọn.
- Issuer dự kiến.
- Client ID.
- Authorization endpoint và token endpoint lấy từ metadata tin cậy.
- Redirect URI đã đăng ký.
- State, nonce và PKCE verifier nếu dùng Authorization Code Flow.
- Thời điểm tạo, thời hạn và trạng thái pending/consumed.
- Mục đích giao dịch: login, link identity hoặc một thao tác khác.

Khi callback quay lại, client tra cứu transaction bằng state và lấy tenant/issuer từ transaction record. Không lấy tenant đích từ một query parameter có thể bị sửa và không để callback tự chọn token endpoint.

### 3.2. Kiểm tra issuer trước token exchange

Nếu một client hỗ trợ nhiều authorization server, cần giảm nguy cơ authorization server mix-up:

- Gắn issuer dự kiến với transaction ngay từ đầu.
- Dùng authorization response parameter `iss` theo RFC 9207 khi được hỗ trợ và kiểm tra chính xác.
- Có thể dùng redirect URI riêng cho từng issuer để tạo ranh giới rõ ràng.
- Chỉ gửi code tới token endpoint thuộc issuer đã chọn.
- Xác minh `iss` trong ID token sau token exchange trước khi tạo phiên.
- Không dựa duy nhất vào `iss` trong ID token nếu code đã bị gửi tới token endpoint sai trước đó.

Discovery metadata phải được lấy từ issuer đã cấu hình hoặc nguồn onboarding tin cậy. Kiểm tra trường `issuer` trong metadata khớp với issuer dự kiến. Không để callback hoặc một claim chưa xác minh quyết định URL discovery hay token endpoint.

### 3.3. Một issuer phục vụ nhiều tenant

Một doanh nghiệp hoặc SaaS có thể dùng một issuer chung cho nhiều tenant. Khi đó issuer không đủ để xác định tenant membership. Ứng dụng cần một quy tắc tenant riêng, ví dụ:

- Tenant được chọn trước và ràng buộc với transaction.
- Claim tenant do issuer phát hành theo một schema đã thỏa thuận và được xác minh.
- Membership được tra cứu từ kho dữ liệu có thẩm quyền sau khi xác thực.

Không tin `tenant_id` do client tự gửi trong request body hoặc header. Nếu issuer phát hành claim tenant, cần xác định rõ claim đó đại diện cho tenant nào, có thể chứa nhiều tenant không và có phải nguồn có thẩm quyền cho membership hiện tại hay không.

## 4. Luồng xác thực và quyết định membership

Xác thực người dùng thành công chỉ chứng minh issuer đã xác thực một subject. Nó không tự cấp membership hoặc quyền trong mọi tenant.

Một luồng login multi-tenant có thể diễn ra:

~~~mermaid
sequenceDiagram
    participant U as User
    participant APP as Multi-tenant application
    participant CFG as Tenant configuration
    participant OP as OpenID Provider
    participant DB as Identity and membership store

    U->>APP: Chọn tenant Alpha
    APP->>CFG: Lấy issuer được phép của Alpha
    CFG-->>APP: Issuer và OIDC metadata tin cậy
    APP->>APP: Tạo transaction gắn tenant, issuer, state, nonce, PKCE
    APP->>OP: Authorization request
    OP->>OP: Xác thực người dùng
    OP-->>APP: Callback code + state + issuer
    APP->>APP: Kiểm tra transaction và issuer
    APP->>OP: Token request + code_verifier
    OP-->>APP: ID token
    APP->>APP: Xác minh chữ ký, iss, aud, exp, nonce
    APP->>DB: Tra external identity bằng (iss, sub)
    DB-->>APP: Identity/account mapping
    APP->>DB: Kiểm tra membership của account trong tenant Alpha
    DB-->>APP: Membership và trạng thái
    APP->>APP: Tạo session với tenant context đã xác minh
~~~

Các quyết định cần tách biệt:

1. **Authentication:** ID token có hợp lệ và issuer có được tin cậy không?
2. **Identity resolution:** Cặp `(iss, sub)` ánh xạ tới external identity và application account nào?
3. **Tenant authorization:** Account có membership active trong tenant được chọn không?
4. **Resource authorization:** Account có quyền trên tài nguyên cụ thể trong tenant đó không?

Nếu người dùng xác thực thành công nhưng không có membership, ứng dụng cần từ chối truy cập tenant hoặc đưa họ vào quy trình mời/onboarding đã được kiểm soát. Không tự tạo quyền quản trị hoặc membership chỉ vì issuer đã xác thực người dùng.

## 5. Test case: cùng sub từ hai issuer khác nhau

Đây là trường hợp trung tâm của bài học. Chuẩn bị hai issuer tin cậy trong môi trường kiểm thử:

- Issuer Alpha: `https://idp.alpha.example`.
- Issuer Beta: `https://login.beta.example`.

Cả hai trả về cùng `sub=user-123`, thậm chí cùng email. Kết quả mong đợi là hai external identity khác nhau.

### 5.1. Dữ liệu fixture

~~~json
[
  {
    "iss": "https://idp.alpha.example",
    "sub": "user-123",
    "aud": "saas-client",
    "email": "alex@example.net",
    "email_verified": true
  },
  {
    "iss": "https://login.beta.example",
    "sub": "user-123",
    "aud": "saas-client",
    "email": "alex@example.net",
    "email_verified": true
  }
]
~~~

Các fixture phải được ký bằng khóa kiểm thử riêng của từng issuer và được xác minh qua metadata/JWKS tương ứng. Không chỉ thay payload JWT rồi giải mã để mô phỏng kết quả thành công; bài test phải thực hiện đầy đủ kiểm tra chữ ký và issuer.

Kết quả dữ liệu mong đợi:

| Issuer | Subject | External identity |
|---|---|---|
| Alpha | `user-123` | `identity-alpha-123` |
| Beta | `user-123` | `identity-beta-123` |

Hai bản ghi phải tồn tại độc lập. Nếu database có unique constraint chỉ trên `sub`, test sẽ phát hiện collision hoặc ghi đè. Constraint phù hợp cho external identity toàn cục thường là cặp `(issuer, subject)`.

### 5.2. Các assertion bắt buộc

Sau khi xác thực hai token:

- Cả hai ID token được chấp nhận chỉ khi chữ ký, issuer, audience, thời hạn và nonce đều đúng.
- Hai token tạo hoặc tra cứu hai external identity khác nhau.
- Hồ sơ của Alpha không bị ghi đè bởi dữ liệu Beta và ngược lại.
- Login qua issuer Alpha không tự động tạo membership ở tenant Beta.
- Login qua issuer Beta không được kế thừa role của tenant Alpha.
- Cùng email không kích hoạt account merge hoặc account linking tự động.
- Audit record giữ đúng issuer và tenant context của từng giao dịch.

Nếu sản phẩm cho phép cùng một người liên kết hai external identity, test phải đi qua quy trình link riêng có xác minh application account hiện tại và cả hai danh tính theo chính sách. Việc hai fixture có cùng email hoặc `sub` không được thay thế quy trình này.

## 6. Test matrix cho các trường hợp trùng claim

Không chỉ kiểm thử một trường hợp cùng `sub`. Nên tạo ma trận để xác nhận hệ thống xử lý đúng mọi tổ hợp thường gặp.

| Trường hợp | Dữ liệu | Kết quả mong đợi |
|---|---|---|
| Cùng sub, issuer khác | Alpha/user-123 và Beta/user-123 | Hai external identity riêng |
| Cùng email, issuer khác | Alpha/a1 và Beta/b9, cùng email | Không tự động merge |
| Cùng tên hiển thị | Hai issuer, cùng display name | Không dùng tên để định danh |
| Cùng issuer, cùng sub | Hai lần login cùng issuer và subject | Cùng external identity |
| Cùng issuer, sub khác | Alpha/a1 và Alpha/a2 | Hai external identity |
| Cùng người, pairwise sub khác | Issuer phát hành subject khác theo sector/client | Không tự suy ra cùng người |
| Cùng external identity, tenant khác | Một `(iss, sub)` được phép tham gia nhiều tenant | Membership được kiểm tra riêng từng tenant |
| Issuer không thuộc tenant | Tenant Alpha nhận token từ Beta | Từ chối theo trust mapping |
| Token đúng issuer, sai audience | ID token dành cho client khác | Từ chối |
| Token sai nonce | Nonce thuộc transaction khác | Từ chối |
| Response issuer bị tráo | Callback issuer không khớp transaction | Từ chối trước token exchange khi có thể |
| Membership đã thu hồi | Identity hợp lệ nhưng tenant membership inactive | Từ chối tenant access |

Test matrix nên chạy ở nhiều tầng: unit test cho identity key và mapping; integration test cho OIDC callback, database và membership; end-to-end test cho tenant selection và luồng đăng nhập thực tế.

## 7. Kiểm thử xác minh ID token và issuer

Không thể kết luận hai identity khác nhau chỉ bằng cách so sánh payload. Mỗi ID token cần được xác minh theo OIDC trước khi dùng dữ liệu.

### 7.1. Chữ ký và JWKS

Với từng issuer:

- Lấy JWKS từ endpoint được công bố trong discovery metadata đã tin cậy.
- Kiểm tra metadata issuer khớp chính xác issuer dự kiến.
- Chọn khóa theo `kid` trong tập khóa tin cậy.
- Chỉ chấp nhận thuật toán được cấu hình cho issuer/client.
- Xác minh chữ ký ID token.
- Kiểm thử xoay vòng khóa và trường hợp `kid` không tồn tại.

Không tải JWKS từ URL tùy ý trong JWT header hoặc từ issuer do client tự truyền. Nếu Alpha và Beta dùng cùng một giá trị `kid`, điều đó không có nghĩa hai khóa giống nhau; khóa phải được lấy từ JWKS của đúng issuer.

### 7.2. Issuer, audience và nonce

Các test âm cần gồm:

- `iss` trong token khác issuer của transaction.
- `aud` không chứa client ID.
- `azp` không hợp lệ khi có nhiều audience theo quy tắc OIDC.
- `nonce` thiếu hoặc không khớp transaction.
- `exp` đã qua hoặc claim thời gian không hợp lệ.
- Chữ ký được tạo bởi khóa của issuer khác.
- Token được phát hành cho một client hoặc môi trường khác.

Một token do Beta ký không được chấp nhận trong transaction chỉ tin Alpha, dù Beta cũng là issuer hợp lệ cho một tenant khác. Tin cậy phải được đánh giá theo transaction và tenant context hiện tại, không chỉ theo danh sách issuer toàn hệ thống.

### 7.3. Issuer identifier phải được so sánh chính xác

Tạo test cho các giá trị gần giống:

- `https://idp.alpha.example`
- `https://idp.alpha.example/`
- `https://idp.alpha.example/tenant-a`
- `http://idp.alpha.example`
- `https://idp.alpha.example.attacker.invalid`

Chỉ giá trị đúng với issuer đã cấu hình mới được chấp nhận. Không dùng phép so sánh kiểu startsWith, contains hoặc bỏ qua scheme/path để xác định issuer.

## 8. Kiểm thử tenant isolation sau xác thực

Ngay cả khi external identity được định danh đúng, ứng dụng vẫn có thể rò dữ liệu nếu tenant context được lấy sai hoặc không áp dụng ở tầng API.

Ví dụ, account có membership trong Alpha nhưng không có membership trong Beta. Người dùng đăng nhập qua issuer Alpha rồi thay tenant ID trong request sang Beta. API không được chỉ dựa vào việc token hợp lệ để trả dữ liệu Beta.

Các kiểm tra cần thực hiện:

- Tenant context trong session được tạo từ transaction và membership đã xác minh.
- API xác định tenant từ context tin cậy hoặc định tuyến đã xác thực.
- Tenant ID trong request được so sánh với tenant context; không được dùng để ghi đè context.
- Truy vấn dữ liệu luôn giới hạn tenant theo chính sách.
- Cache key bao gồm tenant context khi dữ liệu phụ thuộc tenant.
- Background job, export, webhook và service-to-service request giữ đúng tenant context.
- Role được gắn với membership cụ thể, không gắn toàn cục vào external identity nếu quyền thực tế là tenant-scoped.

Một access token hợp lệ có thể dành cho API chung, nhưng điều đó không có nghĩa chủ thể có membership ở mọi tenant. Resource server phải kiểm tra tenant authorization và quyền trên tài nguyên theo dữ liệu có thẩm quyền.

## 9. JIT provisioning và xử lý identity chưa tồn tại

Một số hệ thống tạo application account hoặc tenant membership ngay lần đầu người dùng đăng nhập, gọi là Just-in-Time (JIT) provisioning. JIT tiện lợi nhưng có thể tạo account sai tenant nếu mapping issuer và tenant không chặt.

Trước khi tạo bản ghi mới, kiểm tra:

1. Issuer đã được tenant cho phép và metadata đã được xác minh.
2. ID token hợp lệ cho client hiện tại.
3. Cặp `(iss, sub)` chưa có external identity mapping.
4. Chính sách tenant cho phép JIT provisioning.
5. Email domain hoặc group claim, nếu được dùng, là tín hiệu theo hợp đồng issuer và đã được xác minh; không tự coi domain email là bằng chứng membership.
6. Vai trò mặc định là quyền tối thiểu, không tự cấp admin.
7. Ghi audit event về việc tạo identity, account và membership.

Nếu cùng `sub` từ issuer khác đã tồn tại, không ghi đè bản ghi cũ. Hệ thống tạo external identity riêng hoặc từ chối theo chính sách nếu issuer không được tenant cho phép.

Với các yêu cầu JIT đồng thời, cần uniqueness constraint và thao tác ghi nguyên tử. Hai callback cùng lúc không được tạo hai application account ngoài ý muốn hoặc gắn identity vào hai tenant trái chính sách.

## 10. Account linking giữa các issuer

Có trường hợp một người thực sự muốn dùng hai issuer để truy cập cùng một application account, ví dụ tài khoản nội bộ và SSO doanh nghiệp. Đây là account linking có chủ đích, không phải kết quả tự động của việc claim giống nhau.

Một quy trình linking cần:

- Người dùng đang xác thực và kiểm soát application account đích.
- Yêu cầu reauthentication hoặc step-up cho thao tác nhạy cảm.
- Tạo link transaction riêng với state, nonce, PKCE và issuer dự kiến.
- Xác minh ID token từ issuer mới.
- Lấy external identity bằng cặp `(iss, sub)`.
- Kiểm tra identity chưa thuộc account khác.
- Hiển thị danh tính sắp liên kết và yêu cầu xác nhận.
- Ghi liên kết nguyên tử, audit và thông báo.
- Kiểm tra membership của account trong tenant khi đăng nhập sau này.

Không cho phép client gửi một `account_id` bất kỳ để tự gắn identity vào account đó. Account đích phải lấy từ phiên đã xác thực và transaction record phía server.

Nếu hai external identity được liên kết vào cùng account, quyền tenant vẫn cần được xác định theo membership và policy. Việc link identity Beta vào account đang có membership Alpha không tự động tạo membership Beta.

## 11. Những lỗi thường gặp

### Dùng sub làm khóa duy nhất

**Lỗi:** Database đặt unique constraint trên `sub` mà không bao gồm issuer.

**Rủi ro:** Hai issuer cùng phát hành `user-123` gây collision, ghi đè hoặc liên kết nhầm tài khoản.

**Cách sửa:** Định danh external identity bằng cặp `(iss, sub)`; kiểm thử hai issuer cùng subject.

### Dùng email làm khóa tài khoản

**Lỗi:** Tự động gộp identity khi email giống nhau hoặc email_verified là true.

**Rủi ro:** Email có thể được cấp lại, dùng chung hoặc mang semantics khác nhau giữa issuer.

**Cách sửa:** Dùng issuer/subject để định danh; account linking cần xác minh hai phía và xác nhận riêng.

### Chỉ kiểm tra issuer thuộc danh sách toàn cục

**Lỗi:** Bất kỳ issuer nào được hệ thống hỗ trợ cũng có thể đăng nhập vào mọi tenant.

**Rủi ro:** Người dùng tenant này có thể dùng issuer của tenant khác để vào nhầm không gian dữ liệu.

**Cách sửa:** Ràng buộc issuer với tenant hoặc policy rõ ràng; kiểm tra transaction và membership.

### Chấp nhận issuer bằng so sánh chuỗi lỏng

**Lỗi:** Dùng startsWith hoặc contains để so khớp issuer.

**Rủi ro:** Issuer giả có tên gần giống hoặc path khác có thể vượt qua kiểm tra.

**Cách sửa:** So sánh issuer chính xác theo cấu hình tin cậy và kiểm tra metadata issuer.

### Lấy tenant từ request

**Lỗi:** API tin `X-Tenant-Id` hoặc trường tenant trong body mà không đối chiếu session/membership.

**Rủi ro:** Người dùng sửa tenant ID để truy cập dữ liệu tenant khác.

**Cách sửa:** Dùng tenant context đã xác minh và kiểm tra membership, resource authorization ở server.

### Tự động tạo membership khi login thành công

**Lỗi:** Mọi identity xác thực thành công đều được tạo membership và role mặc định.

**Rủi ro:** Người dùng có thể được thêm vào tenant không thuộc họ hoặc nhận quyền cao ngoài ý muốn.

**Cách sửa:** JIT provisioning chỉ bật theo policy; xác minh tenant eligibility, đặt quyền tối thiểu và audit.

### Gộp pairwise subject theo email

**Lỗi:** Cùng email nhưng pairwise sub khác nhau được coi là cùng một external identity.

**Rủi ro:** Ứng dụng liên kết hoạt động giữa các client hoặc issuer mà không có bằng chứng.

**Cách sửa:** Giữ identity riêng; chỉ liên kết qua quy trình có xác minh và sự đồng ý rõ ràng.

### Không kiểm tra issuer khi đổi code

**Lỗi:** Client nhận callback từ issuer khác nhưng dùng token endpoint mặc định.

**Rủi ro:** Authorization server mix-up có thể làm lộ code hoặc gắn nhầm danh tính.

**Cách sửa:** Lưu issuer và token endpoint trong transaction; xác minh response issuer trước token exchange, sau đó xác minh ID token.

### Không kiểm tra membership sau xác thực

**Lỗi:** ID token hợp lệ được coi là đủ để truy cập tenant.

**Rủi ro:** Người dùng xác thực thành công nhưng không có quyền trong tenant vẫn truy cập dữ liệu.

**Cách sửa:** Tách authentication khỏi tenant authorization; kiểm tra membership active và resource policy.

## 12. Checklist và bộ test gợi ý

Trước khi phát hành tính năng nhiều issuer và nhiều tenant, hãy xác nhận:

| Nhóm | Điều cần kiểm tra |
|---|---|
| Identity key | Dùng `(iss, sub)`, có unique constraint phù hợp |
| Issuer trust | Mỗi tenant chỉ chấp nhận issuer được cấu hình |
| Discovery | Metadata issuer và JWKS đến từ nguồn tin cậy |
| ID token | Chữ ký, iss, aud, exp, nonce và azp được kiểm tra |
| Transaction | State, nonce, PKCE, tenant và issuer gắn với từng giao dịch |
| Identity mapping | Cùng sub từ issuer khác tạo identity riêng |
| Email | Không tự động merge hoặc link theo email |
| Membership | Login không tự cấp membership hoặc role |
| JIT | Có policy, uniqueness và quyền tối thiểu |
| Linking | Xác minh account hiện tại, identity mới và account đích |
| Tenant isolation | Session, API, query, cache và background job giữ tenant context |
| Audit | Ghi issuer, tenant và kết quả mà không lưu token |

Các test case có thể tổ chức theo nhóm sau:

1. Alpha và Beta phát hành cùng `sub`; xác nhận hai identity khác nhau.
2. Alpha và Beta phát hành cùng email, kể cả `email_verified=true`; xác nhận không tự merge.
3. Cùng issuer và sub đăng nhập nhiều lần; xác nhận tra đúng identity đã tồn tại.
4. Cùng issuer nhưng sub khác; xác nhận tạo identity riêng.
5. Token có issuer gần giống nhưng không chính xác; xác nhận từ chối.
6. Token được ký bởi khóa Beta nhưng transaction tin Alpha; xác nhận từ chối.
7. Token có audience hoặc nonce sai; xác nhận từ chối.
8. Tenant Alpha nhận callback từ issuer chỉ được cấu hình cho Beta; xác nhận từ chối.
9. Identity hợp lệ nhưng không có membership; xác nhận không tạo phiên tenant.
10. Membership Alpha active nhưng Beta inactive; xác nhận chỉ truy cập Alpha.
11. Người dùng sửa tenant ID trong request; xác nhận API không đổi tenant context.
12. Hai JIT request đồng thời cho cùng `(iss, sub)`; xác nhận không tạo mapping trùng.
13. Hai account cùng yêu cầu link một identity; xác nhận chỉ một giao dịch thành công.
14. Identity đã liên kết với account khác; xác nhận không tự chuyển.
15. Cache hoặc background job không mang tenant context; xác nhận không rò dữ liệu chéo tenant.

### 12.1. Ví dụ pseudo-test

~~~text
test_same_subject_from_different_issuers_creates_distinct_identities:

    alphaToken = issueIdToken(
        issuer = "https://idp.alpha.example",
        subject = "user-123",
        audience = "saas-client"
    )

    betaToken = issueIdToken(
        issuer = "https://login.beta.example",
        subject = "user-123",
        audience = "saas-client"
    )

    alphaIdentity = authenticateAndResolve(alphaToken, tenantAlpha)
    betaIdentity = authenticateAndResolve(betaToken, tenantBeta)

    assert alphaIdentity.issuer != betaIdentity.issuer
    assert alphaIdentity.subject == betaIdentity.subject
    assert alphaIdentity.identityId != betaIdentity.identityId

    assert lookupIdentity(
        "https://idp.alpha.example",
        "user-123"
    ) == alphaIdentity

    assert lookupIdentity(
        "https://login.beta.example",
        "user-123"
    ) == betaIdentity

    assert noAutomaticAccountMerge(alphaIdentity, betaIdentity)
    assert tenantMembershipIsCheckedSeparately()
~~~

Pseudo-test chỉ minh họa ý định kiểm thử. Bộ test thực tế cần dùng ID token được ký bởi khóa kiểm thử của từng issuer, chạy qua token validation thật và xác nhận trạng thái database/membership sau xử lý.

## 13. Tình huống thực tế

Một nền tảng SaaS phục vụ nhiều doanh nghiệp. Tenant Alpha đăng nhập qua issuer của công ty Alpha, còn tenant Beta dùng issuer của công ty Beta. Hai hệ thống IdP tình cờ cùng cấp `sub=employee-42` và cùng email cho hai nhân viên khác nhau.

Phiên bản đầu của ứng dụng dùng `sub` làm unique key. Khi nhân viên Beta đăng nhập, bản ghi của Alpha bị tìm thấy và hệ thống dùng nhầm application account. Người dùng có thể nhìn thấy hồ sơ hoặc dữ liệu thuộc tenant khác.

Nhóm sửa thiết kế:

- Định danh external identity bằng `(iss, sub)`.
- Ràng buộc issuer được phép theo tenant.
- Lưu tenant và issuer trong transaction trước redirect.
- Xác minh issuer, audience, nonce và chữ ký ID token.
- Tách external identity khỏi application account và tenant membership.
- Chỉ tạo membership theo invitation hoặc JIT policy đã xác minh.
- Kiểm tra tenant context ở API và truy vấn dữ liệu.
- Thêm test cho cùng sub, cùng email, issuer sai, membership bị thu hồi và callback mix-up.

Sau thay đổi, hai nhân viên có external identity riêng dù claim giống nhau. Mỗi người chỉ truy cập tenant có membership active. Nếu một người thực sự cần dùng cả hai danh tính trên cùng application account, họ phải hoàn tất account linking có xác minh và xác nhận; ứng dụng không tự suy luận từ email.

## 14. Tự kiểm tra

**Tình huống 1:** Hai issuer khác nhau cùng phát hành `sub=user-123`. Ứng dụng có nên tra một người dùng toàn cục bằng sub không?

Không. Subject chỉ có ý nghĩa trong phạm vi issuer. Dùng cặp `(iss, sub)` để định danh external identity.

**Tình huống 2:** Hai ID token từ hai issuer có cùng email và đều có `email_verified=true`. Có thể tự động merge application account không?

Không. Claim email không chứng minh hai external identity thuộc cùng một account. Cần account linking có xác minh cả tài khoản hiện tại và identity mới.

**Tình huống 3:** Người dùng xác thực thành công với issuer được hệ thống hỗ trợ, nhưng issuer đó không nằm trong allowlist của tenant đang chọn. Có tạo phiên tenant không?

Không. Issuer phải được phép trong tenant context của transaction. Danh sách issuer toàn cục không tự cấp quyền cho mọi tenant.

**Tình huống 4:** Một identity đã xác thực hợp lệ và có application account, nhưng membership trong tenant đã bị thu hồi. Có thể truy cập dữ liệu tenant không?

Không. Authentication và tenant authorization là hai quyết định riêng. Membership inactive phải dẫn tới từ chối truy cập tenant.

**Tình huống 5:** Cùng một người dùng có pairwise subject khác nhau ở hai client của cùng issuer. Ứng dụng có thể kết luận hai subject thuộc cùng người không?

Không chỉ từ các subject. Pairwise identifier được thiết kế để hạn chế liên kết giữa client. Cần một cơ chế correlation hoặc account linking được issuer và ứng dụng hỗ trợ, có xác minh phù hợp.

**Tình huống 6:** Callback của tenant Alpha chứa code nhưng response issuer là Beta. Client nên làm gì?

Từ chối giao dịch trước khi gửi code tới token endpoint nếu issuer response không khớp transaction. Không thay tenant hoặc token endpoint dựa trên callback không tin cậy.

**Tình huống 7:** Một API nhận access token hợp lệ nhưng request có `X-Tenant-Id` do client tự đổi sang tenant khác. API có nên dùng giá trị header này không?

Không. API phải dùng tenant context đã xác minh và kiểm tra membership/resource authorization. Header do client gửi không thể ghi đè context tin cậy.

## 15. Nguyên tắc cần ghi nhớ

- Trong OIDC, external identity được định danh bằng cặp issuer và subject (`iss`, `sub`).
- Cùng `sub`, email hoặc tên hiển thị từ hai issuer khác nhau không chứng minh cùng một người.
- Application account và tenant membership là các lớp riêng với external identity.
- Tenant phải có policy xác định issuer nào được phép xác thực người dùng.
- Lưu issuer và tenant trong transaction; xác minh response issuer trước token exchange khi hỗ trợ nhiều authorization server.
- Xác minh chữ ký, issuer, audience, nonce và thời hạn ID token trước khi dùng claim.
- Login thành công không tự tạo membership hoặc cấp role cho mọi tenant.
- JIT provisioning cần policy, uniqueness, kiểm tra eligibility và quyền tối thiểu.
- Account linking giữa issuer cần xác minh hai phía và xác nhận rõ ràng; không tự động merge theo email.
- Kiểm tra tenant membership và resource authorization ở server trên mọi request.

