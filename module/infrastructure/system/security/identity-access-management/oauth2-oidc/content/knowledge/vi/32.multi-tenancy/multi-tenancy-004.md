# Định danh người dùng bằng issuer-subject

Trong module **SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC**, một ứng dụng có thể chấp nhận đăng nhập từ nhiều OpenID Provider (OP), chẳng hạn identity provider của từng tổ chức, một nhà cung cấp danh tính doanh nghiệp và một nhà cung cấp dành cho người dùng cá nhân. Ứng dụng cần một khóa định danh ổn định để biết lần đăng nhập hiện tại tương ứng với tài khoản nội bộ nào. Với OpenID Connect (OIDC), khóa này là **cặp issuer-subject (iss, sub)** trong ID token đã được xác minh.

Issuer (iss) cho biết issuer nào phát hành ID token; subject (sub) là định danh chủ thể do issuer cấp. Hai giá trị kết hợp xác định một subject trong phạm vi issuer đó. Không dùng riêng sub, email, username hoặc tên hiển thị làm khóa định danh toàn cục. Hai issuer khác nhau có thể cấp cùng một chuỗi sub cho hai người khác nhau; một người cũng có thể có email thay đổi hoặc trùng giữa các hệ thống.

Trong hệ thống đa tenant, cần tách ba khái niệm: **external identity** được nhận diện bằng (iss, sub); **internal user** là tài khoản nghiệp vụ của ứng dụng; **tenant membership** cho biết user được tham gia tổ chức nào và có quyền gì. Đăng nhập thành công xác nhận danh tính từ issuer, nhưng không tự động cấp quyền vào mọi tenant. Ứng dụng phải ánh xạ identity sang user nội bộ rồi kiểm tra membership và authorization policy riêng.

Chủ đề này nằm trong phạm vi bảo mật OAuth 2.0 cho ủy quyền và OpenID Connect cho xác thực, bao gồm authorization code, PKCE, scope, access token, ID token, xác minh token, phiên, consent, refresh và revocation trên web, mobile và dịch vụ. Đây là kiến thức giao thức và kiến trúc đa nền tảng; không phụ thuộc Java, Spring hoặc Spring Security.

## 1. Vì sao cần cặp issuer-subject?

Giả sử hai tổ chức dùng hai OP khác nhau:

| Issuer | Subject | Ý nghĩa |
|---|---|---|
| https://id.northwind.example | user-1042 | Một người dùng tại Northwind |
| https://login.contoso.example | user-1042 | Một người dùng khác tại Contoso |

Nếu ứng dụng chỉ lưu sub=user-1042, hai danh tính sẽ bị nhập làm một. Cặp (iss, sub) phân biệt được chúng.

OIDC định nghĩa sub là định danh subject do issuer cấp, có tính cục bộ trong phạm vi issuer và không được issuer tái sử dụng cho một subject khác. Do đó, khóa định danh bên ứng dụng cần kết hợp cả issuer và subject:

~~~text
external_identity_key = (issuer, subject)
~~~

Cặp này là định danh của OIDC subject đối với issuer và loại subject identifier mà client nhận được. Nó không phải mật khẩu, không phải email và cũng không tự biểu diễn quyền truy cập tenant.

## 2. Vai trò của claim iss và sub trong ID token

Một ID token là JWT theo profile OIDC. Payload minh họa:

~~~json
{
  "iss": "https://id.northwind.example",
  "sub": "00u8x7m2p4",
  "aud": "mobile-client-42",
  "exp": 1790000000,
  "iat": 1789996400,
  "nonce": "transaction-nonce"
}
~~~

- iss: issuer identifier của OP đã phát hành token.
- sub: subject identifier do issuer cấp.
- aud: audience, thường chứa client_id của OIDC client.
- exp: thời điểm token hết hạn.
- iat: thời điểm token được phát hành.
- nonce: giá trị liên kết ID token với authentication request khi client đã gửi nonce.

Ứng dụng chỉ được sử dụng iss và sub làm dữ liệu định danh sau khi xác minh ID token thành công. Giải mã Base64URL để đọc payload không xác minh chữ ký và không tạo ra danh tính đáng tin cậy.

## 3. Xác minh ID token trước khi tạo identity

Trước khi ánh xạ người dùng, OIDC client phải xác minh ID token theo OIDC Core và cấu hình issuer:

1. Kiểm tra chữ ký bằng khóa tin cậy của issuer và thuật toán được cho phép.
2. So sánh iss chính xác với issuer đã chọn cho transaction.
3. Kiểm tra aud chứa client_id của ứng dụng.
4. Kiểm tra azp khi quy tắc OIDC yêu cầu, đặc biệt khi có nhiều audience.
5. Kiểm tra exp, iat và các claim thời gian theo policy.
6. Kiểm tra nonce khớp với giá trị client đã lưu cho authentication request nếu request có nonce.
7. Áp dụng các kiểm tra bổ sung theo flow, chẳng hạn auth_time khi dùng max_age.

Chỉ sau khi tất cả kiểm tra bắt buộc thành công, ứng dụng mới dùng cặp (iss, sub) để tìm external identity. Nếu token sai issuer, audience hoặc nonce, phải từ chối đăng nhập; không thử ánh xạ bằng email như một đường dự phòng.

## 4. Không dùng email hoặc username làm khóa định danh

Email và username là thuộc tính hồ sơ, không phải khóa định danh OIDC bền vững:

- Người dùng có thể đổi email khi chuyển công ty hoặc đổi tên.
- Email có thể được tái cấp cho nhân viên mới sau khi nhân viên cũ rời tổ chức.
- Hai issuer có thể cấp cùng email cho hai danh tính khác nhau.
- Một issuer có thể không bảo đảm email đã xác minh hoặc duy nhất.
- Username có thể chỉ duy nhất trong một tenant hoặc một hệ thống.
- Claim email có thể không được cung cấp trong mọi flow hoặc scope.

Ngay cả khi claim email_verified=true, điều đó chỉ phản ánh trạng thái xác minh email theo issuer và policy của họ tại thời điểm phát hành. Nó không chứng minh hai tài khoản ở hai issuer là cùng một người và không đủ để tự động hợp nhất tài khoản nội bộ.

Có thể lưu email để hiển thị, liên hệ hoặc tìm kiếm theo policy. Tuy nhiên, khóa liên kết đăng nhập vẫn phải dựa trên issuer-subject hoặc một quy trình account linking đã xác minh.

## 5. Phân biệt external identity, internal user và tenant membership

Một mô hình đa tenant nên tách dữ liệu danh tính bên ngoài khỏi tài khoản và quyền nghiệp vụ:

| Thực thể | Mục đích | Ví dụ |
|---|---|---|
| External identity | Ghi nhận danh tính do OP cấp | iss=https://id.northwind.example, sub=00u8x7m2p4 |
| Internal user | Tài khoản người dùng trong ứng dụng | user_id=usr_8391 |
| Tenant | Tổ chức hoặc không gian dữ liệu | tenant_id=northwind |
| Tenant membership | Liên kết user với tenant và trạng thái/quyền | usr_8391 là member của northwind |
| Role/permission | Quyền nghiệp vụ trong phạm vi tenant | invoice-reader tại northwind |

Một internal user có thể liên kết với nhiều external identity nếu sản phẩm hỗ trợ nhiều phương thức đăng nhập. Một internal user cũng có thể là thành viên của nhiều tenant. Hai quan hệ này cần được quản lý độc lập.

Không lấy tenant_id từ sub hoặc suy ra tenant chỉ từ email domain. Tenant membership phải được cấp qua quy trình provisioning, invitation, federation mapping hoặc quản trị đã xác minh.

## 6. Mô hình dữ liệu đề xuất

Một schema khái niệm:

~~~sql
CREATE TABLE external_identity (
  identity_id       VARCHAR(64) PRIMARY KEY,
  issuer            TEXT NOT NULL,
  subject           TEXT NOT NULL,
  internal_user_id  VARCHAR(64) NOT NULL,
  created_at        TIMESTAMP NOT NULL,
  last_login_at     TIMESTAMP,
  UNIQUE (issuer, subject)
);

CREATE TABLE tenant_membership (
  tenant_id         VARCHAR(64) NOT NULL,
  internal_user_id  VARCHAR(64) NOT NULL,
  status            VARCHAR(24) NOT NULL,
  created_at        TIMESTAMP NOT NULL,
  PRIMARY KEY (tenant_id, internal_user_id)
);
~~~

Điểm quan trọng là unique constraint trên (issuer, subject). Nó ngăn hai request đăng nhập đồng thời tạo hai mapping khác nhau cho cùng một external identity.

Trong hệ thống lớn, có thể thêm issuer registry, tenant-specific federation configuration, audit history và bảng role assignment. Không đưa access token hoặc refresh token vào bảng external identity như thể chúng là định danh. Token có vòng đời và mục đích khác với identity mapping.

## 7. Một issuer có thể phục vụ nhiều tenant

Một OP có thể xác thực người dùng thuộc nhiều tổ chức. Khi đó, cùng issuer có thể cấp subject khác nhau cho các user; ứng dụng cần xác định tenant membership sau khi nhận dạng user.

Ví dụ:

~~~text
Issuer: https://login.enterprise.example
Subject: 8f29a1
Internal user: usr-8391

Memberships:
- tenant-northwind: active
- tenant-contoso: invited
- tenant-fabrikam: revoked
~~~

Việc xác thực thành công chỉ tìm ra usr-8391. Ứng dụng vẫn phải kiểm tra tenant được yêu cầu có membership active hay không. Một membership revoked không được khôi phục chỉ vì người dùng đăng nhập lại thành công.

Nếu cùng một OP quản lý nhiều organization và token có claim organization/tenant, chỉ dùng claim đó khi issuer có hợp đồng tin cậy rõ, claim được xác minh và mapping đã được cấu hình. Không tin query parameter tenant_id do browser hoặc mobile client tự gửi.

## 8. Mỗi tenant có issuer riêng

Một mô hình khác là mỗi tổ chức có OP riêng:

~~~mermaid
flowchart TD
    U[Người dùng] --> C[OIDC client]
    C --> R{Chọn issuer đã cấu hình}
    R --> A[OP Northwind]
    R --> B[OP Contoso]
    A --> V[Validate ID token]
    B --> V
    V --> K[Lookup bằng cặp iss + sub]
    K --> M[Internal user]
    M --> T[Kiểm tra tenant membership]
    T --> P[Authorization policy]
~~~

Cặp (iss, sub) giúp phân biệt danh tính ngay cả khi các OP dùng cùng một subject string. Ứng dụng cần quản lý issuer registry, client registration, discovery metadata và khóa JWKS cho từng issuer.

Không chấp nhận một issuer bất kỳ do người dùng nhập rồi tự động tin cậy. Việc onboarding issuer mới cần xác minh domain/tổ chức, cấu hình redirect URI, client registration, policy và quy trình thu hồi.

## 9. Chọn issuer an toàn trong môi trường multi-issuer

Nếu ứng dụng hỗ trợ nhiều issuer, cần chọn issuer trước khi xác minh ID token bằng một nguồn tin cậy, ví dụ:

- Tenant đã được người dùng chọn trong ứng dụng và tenant đó đã có issuer mapping.
- Domain đăng nhập được tra cứu qua directory đã quản trị, chỉ dùng làm gợi ý định tuyến.
- Client/organization được cấu hình sẵn trong deployment.
- Một discovery/federation registry đã xác minh.

Không đọc iss từ ID token chưa xác minh rồi dùng URL đó để tự động tải discovery document hoặc JWKS. Đây là vòng tin cậy sai và có thể mở ra SSRF hoặc issuer injection.

Sau khi chọn issuer từ allow-list, client lấy metadata/JWKS từ endpoint tin cậy, rồi xác minh claim iss trong ID token khớp chính xác issuer đã chọn. Với authorization response từ nhiều AS, có thể dùng issuer identification theo RFC 9207 khi được hỗ trợ hoặc redirect URI riêng cho từng issuer.

## 10. So khớp issuer chính xác

Issuer identifier là một giá trị định danh có ý nghĩa bảo mật. So sánh issuer phải theo giá trị đã cấu hình và quy tắc của OIDC, không tự ý chuẩn hóa để “giúp” hai chuỗi giống nhau.

Không tự động:

- Chuyển issuer thành chữ thường.
- Bỏ dấu / cuối URL.
- Đổi HTTP thành HTTPS hoặc ngược lại.
- Giải mã/encode lại path.
- Bỏ port hoặc thêm port mặc định.
- Theo redirect sang issuer khác rồi coi đó là cùng issuer.

Ví dụ, cấu hình mong đợi https://id.example.com/tenant-a thì claim iss phải khớp đúng issuer identifier đó. Một issuer khác chỉ khác path hoặc slash vẫn phải được xử lý như một giá trị khác, trừ khi cấu hình và metadata chuẩn xác định rõ.

## 11. Subject là opaque identifier

Ứng dụng phải coi sub là chuỗi định danh opaque do issuer cấp. Không phân tích cấu trúc nội bộ, không suy ra email, tenant hoặc loại người dùng từ tiền tố subject.

Không:

- Cắt hoặc trim subject trước khi lưu.
- Chuyển subject sang chữ thường.
- Ép subject thành số nếu issuer cấp chuỗi.
- Tách subject theo dấu gạch ngang hoặc ký tự đặc biệt.
- Tự tạo lại subject từ email hoặc username.
- So sánh subject giữa hai issuer mà bỏ qua issuer.

Lưu nguyên giá trị subject đã xác minh. Nếu cần hiển thị, ứng dụng có thể dùng profile claim phù hợp; không dùng subject làm tên hiển thị.

## 12. Public subject và pairwise subject

OIDC hỗ trợ hai loại subject identifier:

- **Public subject:** cùng một giá trị subject có thể được dùng cho các client của cùng issuer theo cấu hình của OP.
- **Pairwise subject:** OP tạo subject khác nhau theo sector để hạn chế các relying party liên kết hoạt động của cùng một người dùng.

Với pairwise subject, cùng một người dùng có thể nhận sub khác nhau ở hai client hoặc sector khác nhau. Điều này tăng quyền riêng tư nhưng có nghĩa ứng dụng không thể so sánh subject giữa các client để kết luận đó là cùng một người.

Nếu nhiều client cần chia sẻ cùng một pairwise subject, OP có thể dùng sector identifier theo OIDC. Việc thay đổi sector/client registration có thể làm thay đổi subject mà RP nhìn thấy; cần kế hoạch migration và account linking rõ ràng.

Dù public hay pairwise, ứng dụng vẫn dùng cặp (iss, sub) trong đúng client/sector context để nhận diện external identity.

## 13. UserInfo phải khớp subject trong ID token

OIDC UserInfo endpoint trả claims về End-User khi client gửi access token phù hợp. Nếu client dùng UserInfo để lấy profile, claim sub trong UserInfo response phải khớp chính xác sub của ID token đã xác minh.

Nếu không khớp, client phải không sử dụng response đó như hồ sơ của người dùng hiện tại. Sai khác có thể chỉ ra lỗi cấu hình, token bị tráo hoặc phản hồi không thuộc subject đang đăng nhập.

Không dùng email từ UserInfo để thay thế kiểm tra subject. UserInfo là nguồn profile theo OIDC, còn định danh subject vẫn phải được ràng buộc với ID token và issuer.

## 14. Access token không mặc nhiên là nguồn đăng nhập cho RP

Access token dành cho resource server; ID token dành cho OIDC client để xác nhận kết quả xác thực. Không nên dùng access token để tự tạo phiên đăng nhập giao diện bằng cách đọc claim sub mà bỏ qua OIDC ID token validation.

Một số access token có thể chứa sub, nhưng semantics phụ thuộc token profile và resource server. Với Client Credentials, subject có thể đại diện workload/client chứ không phải người dùng. API cần hiểu profile access token và kiểm tra authorization theo mục đích của mình.

Đối với login của người dùng vào RP, dùng ID token đã xác minh theo OIDC. Đối với API, dùng access token dành đúng audience. Không hoán đổi vai trò hai token.

## 15. Ánh xạ external identity sang internal user

Sau khi xác minh ID token, ứng dụng thực hiện lookup:

~~~text
issuer  = verified_id_token.iss
subject = verified_id_token.sub

identity = find_external_identity(issuer, subject)

if identity exists:
    user = load_internal_user(identity.internal_user_id)
else:
    start_account_provisioning_or_linking_policy()
~~~

Nếu đã có mapping, lấy internal user theo identity. Nếu chưa có mapping, ứng dụng phải áp dụng chính sách onboarding:

- Tạo user mới nếu tenant cho phép JIT provisioning và issuer được tin cậy.
- Yêu cầu invitation hoặc administrator approval.
- Yêu cầu account linking nếu người dùng đã có tài khoản nội bộ.
- Từ chối nếu issuer/tenant không được phép tự đăng ký.

Không tự động tạo quyền quản trị hoặc membership active chỉ vì issuer xác thực thành công. Provisioning và authorization là hai quyết định riêng.

## 16. Account linking an toàn

Account linking gắn thêm một external identity vào internal user hiện có. Ví dụ người dùng đang đăng nhập bằng tài khoản cá nhân muốn liên kết tài khoản doanh nghiệp.

Một quy trình an toàn:

1. Người dùng đã xác thực vào internal account hiện tại.
2. Ứng dụng yêu cầu xác thực lại nếu thao tác nhạy cảm hoặc phiên đã cũ.
3. Người dùng khởi tạo flow OIDC cho issuer thứ hai đã được cấu hình.
4. Ứng dụng dùng state, nonce và PKCE theo flow.
5. Xác minh ID token của issuer thứ hai đầy đủ.
6. Hiển thị issuer/organization và danh tính sẽ liên kết.
7. Người dùng xác nhận rõ ràng.
8. Tạo mapping (iss, sub) → internal_user_id trong transaction có unique constraint.
9. Ghi audit event về actor, user, issuer và thời điểm.
10. Nếu identity đã liên kết với user khác, dừng và xử lý qua quy trình recovery có xác minh.

Không cho phép người dùng chỉ nhập email hoặc subject để liên kết tài khoản. Cần chứng minh quyền kiểm soát cả internal account và external identity trong cùng một quy trình tin cậy.

## 17. Không tự động liên kết chỉ vì email giống nhau

Tình huống nguy hiểm: một người dùng đã có tài khoản local với email alex@example.com; sau đó đăng nhập qua issuer khác cũng trả về email này. Nếu hệ thống tự động nối hai danh tính, attacker có thể lợi dụng email bị tái cấp, alias hoặc cấu hình xác minh yếu để chiếm tài khoản.

Ngay cả khi hai email giống nhau và đều có email_verified=true, việc hợp nhất vẫn cần policy rõ ràng. Có thể yêu cầu người dùng đăng nhập vào tài khoản hiện hữu, xác thực lại bằng phương thức đã liên kết hoặc nhờ administrator xác minh theo quy trình tổ chức.

Nếu email thay đổi, external identity vẫn có thể giữ nguyên (iss, sub). Vì vậy, email không nên là khóa để tìm và thay thế identity mapping.

## 18. Xử lý tenant context sau khi nhận diện user

Sau khi ánh xạ external identity sang internal user, ứng dụng mới xác định tenant context cho request:

1. Xác định tenant người dùng đang yêu cầu truy cập.
2. Kiểm tra tenant có tồn tại và đang active.
3. Tìm membership của internal user trong tenant.
4. Kiểm tra trạng thái membership: active, invited, suspended hoặc revoked.
5. Nạp role/permission trong phạm vi tenant.
6. Tạo application session hoặc authorization context gắn với tenant đã được chấp nhận.
7. Kiểm tra lại quyền trên từng resource/action tại API.

~~~mermaid
flowchart TD
    A[ID token đã xác minh] --> B[Đọc issuer và subject]
    B --> C[Lookup external identity]
    C --> D[Internal user]
    D --> E[Chọn tenant context]
    E --> F{Membership active?}
    F -- Không --> X[Từ chối tenant access]
    F -- Có --> G[Load role và policy]
    G --> H[Authorization trên resource/action]
    H --> I[Cho phép hoặc từ chối]
~~~

Không lấy tenant từ email domain như một quyết định cuối. Domain có thể dùng làm gợi ý định tuyến tới issuer hoặc organization, nhưng membership phải được kiểm tra từ dữ liệu tin cậy phía server.

## 19. Một user có nhiều tenant membership

Một internal user có thể làm việc cho nhiều tổ chức. Khi đăng nhập, ứng dụng có thể yêu cầu chọn tenant hoặc dùng tenant context đã được chọn trước đó.

Mỗi request cần gắn rõ tenant context và kiểm tra membership tương ứng. Không để client thay tenant_id trong URL hoặc header rồi truy cập dữ liệu mà không kiểm tra membership.

Khi user chuyển tenant:

- Tải membership và role của tenant mới.
- Hủy hoặc thay thế cache chứa tenant cũ.
- Không tái sử dụng authorization decision của tenant trước.
- Gắn tenant context vào audit và request tracing.
- Kiểm tra lại resource ownership và tenant boundary.
- Xử lý session/refresh policy nếu tenant switch làm thay đổi quyền.

External identity xác định người đăng nhập; membership quyết định user được tham gia tenant nào; authorization policy quyết định hành động nào được phép.

## 20. Khi issuer hoặc subject thay đổi

Issuer có thể được thay thế khi tổ chức chuyển identity provider, đổi domain hoặc hợp nhất hệ thống. Subject cũng có thể thay đổi do thay đổi pairwise sector hoặc migration ở phía OP.

Không tự động coi identity mới là cùng người dùng chỉ vì email giống identity cũ. Một migration có kiểm soát cần:

1. Xác minh issuer mới và cấu hình trust.
2. Xác thực người dùng bằng identity cũ nếu còn khả dụng hoặc dùng quy trình recovery có kiểm soát.
3. Xác thực identity mới qua OIDC flow riêng.
4. Xác nhận liên kết giữa hai identity.
5. Ghi mapping mới trong transaction và giữ audit history.
6. Xác định thời điểm vô hiệu hóa identity cũ.
7. Rà soát membership, role, session và token đã cấp.
8. Có kế hoạch rollback nếu mapping sai.

Không ghi đè issuer hoặc subject trên bản ghi cũ mà không lưu lịch sử và không xác minh quyền kiểm soát identity mới.

## 21. Xử lý issuer bị thu hồi hoặc tenant ngừng tin cậy

Nếu một tổ chức chấm dứt liên kết với OP, ứng dụng cần có khả năng ngừng chấp nhận issuer đó mà không làm nhầm lẫn các external identity khác.

Các bước có thể gồm:

- Đánh dấu issuer integration disabled.
- Từ chối các authentication transaction mới từ issuer.
- Kết thúc application session theo policy.
- Thu hồi refresh token/grant liên quan nếu hệ thống quản lý được.
- Vô hiệu hóa membership của tenant nếu quan hệ tổ chức kết thúc.
- Giữ audit và identity mapping theo retention policy.
- Thực hiện account recovery hoặc migration nếu người dùng cần chuyển sang issuer mới.

Việc một issuer bị vô hiệu hóa không đồng nghĩa phải xóa internal user hoặc mọi membership của họ ở tenant khác. Phạm vi tác động cần dựa trên quan hệ identity và policy cụ thể.

## 22. Bảo vệ identity mapping và audit

Bảng ánh xạ (iss, sub) là dữ liệu bảo mật quan trọng. Nếu attacker sửa mapping, họ có thể gắn external identity của mình vào internal account của người khác.

Kiểm soát:

- Chỉ service có quyền chuyên biệt được tạo/xóa identity mapping.
- Dùng unique constraint và transaction để tránh race condition.
- Ghi audit cho link, unlink, issuer migration và account recovery.
- Yêu cầu re-authentication hoặc approval cho thao tác nhạy cảm.
- Không cho client trực tiếp ghi internal_user_id, issuer hoặc subject.
- Mã hóa hoặc giới hạn quyền đọc dữ liệu định danh theo privacy policy.
- Có quy trình phát hiện mapping trùng hoặc thay đổi bất thường.
- Không ghi token thô vào audit.

Audit event nên có internal user reference, issuer alias, subject reference đã được bảo vệ, actor thực hiện thao tác, thời điểm và kết quả. Hạn chế phát tán subject identifier vào log công khai vì nó có thể liên kết hoạt động của người dùng trong phạm vi issuer/client.

## 23. Các lỗi định danh thường gặp

| Lỗi | Hậu quả | Kiểm soát |
|---|---|---|
| Dùng riêng sub | Trùng subject giữa các issuer | Khóa bằng (iss, sub) |
| Dùng email làm primary key | Chiếm tài khoản khi email đổi/tái cấp | Email là profile attribute; dùng account linking có xác minh |
| Tin iss chưa xác minh để discovery | Issuer injection hoặc SSRF | Chọn issuer từ allow-list trước |
| Chuẩn hóa issuer tùy tiện | Gộp nhầm hai issuer | So khớp chính xác issuer identifier |
| Chuyển subject thành chữ thường | Hai subject khác nhau bị gộp | Lưu subject opaque nguyên vẹn |
| Tự động link theo email | Account takeover | Chứng minh quyền kiểm soát cả hai identity |
| Dùng access token làm ID token | Nhầm audience và semantics | Xác minh ID token cho RP; access token cho RS |
| Coi login thành công là tenant access | Truy cập tenant trái phép | Kiểm tra membership và authorization riêng |
| Bỏ qua pairwise subject | Không liên kết được client/sector đúng cách | Quản lý identity theo issuer và sector context |
| Không có unique constraint | Race condition tạo mapping trùng | Transaction và unique index |

## 24. Bộ kiểm thử cho multi-issuer identity

Các ca kiểm thử nên bao gồm:

| Tình huống | Kết quả mong đợi |
|---|---|
| Hai issuer cấp cùng chuỗi sub | Tạo hai external identity riêng |
| Cùng iss và sub đăng nhập lại | Ánh xạ về cùng internal user |
| Email thay đổi nhưng cặp issuer-subject giữ nguyên | Vẫn nhận diện đúng user |
| Email giống nhau ở hai issuer | Không tự động hợp nhất |
| ID token sai iss | Từ chối đăng nhập |
| ID token sai aud hoặc nonce | Từ chối đăng nhập |
| Subject có khác biệt hoa/thường | Không tự chuẩn hóa để gộp |
| Issuer không nằm trong allow-list | Từ chối trước khi tin metadata/token |
| User đăng nhập hợp lệ nhưng membership revoked | Không được vào tenant |
| Hai request cùng tạo identity mapping | Unique constraint chỉ cho một mapping |
| Pairwise subject khác giữa hai sector | Không giả định là cùng subject |
| Account linking tới identity đã gắn user khác | Dừng và yêu cầu recovery có xác minh |
| Issuer cũ bị disable | Không nhận authentication mới từ issuer đó |

Ngoài kiểm thử unit, cần kiểm thử tích hợp với nhiều OP, nhiều tenant, account linking, session switching và quy trình thu hồi issuer.

## 25. Checklist triển khai issuer-subject trong hệ thống đa tenant

- [ ] Xác minh ID token đầy đủ trước khi sử dụng claim định danh.
- [ ] Dùng cặp (iss, sub) làm external identity key.
- [ ] So khớp issuer chính xác với issuer đã cấu hình.
- [ ] Lưu subject nguyên vẹn như opaque string.
- [ ] Không dùng email, username hoặc display name làm khóa định danh.
- [ ] Không dùng claim iss chưa xác minh để tự động discovery issuer/JWKS.
- [ ] Multi-issuer có allow-list, metadata và JWKS trust riêng.
- [ ] Có unique constraint cho cặp issuer-subject.
- [ ] Tách external identity, internal user, tenant và tenant membership.
- [ ] Không tự động cấp membership hoặc role chỉ vì login thành công.
- [ ] Account linking chứng minh quyền kiểm soát cả identity hiện tại và identity mới.
- [ ] Không tự động merge theo email dù email đã verified.
- [ ] Hiểu public và pairwise subject cùng sector identifier.
- [ ] Kiểm tra UserInfo sub khớp ID token sub.
- [ ] Phân biệt ID token cho OIDC client với access token cho resource server.
- [ ] Tenant context và authorization được kiểm tra ở server trên từng request.
- [ ] Có quy trình migration issuer/subject, unlink và revoke.
- [ ] Bảo vệ identity mapping bằng transaction, audit và quyền truy cập hạn chế.
- [ ] Có negative tests cho issuer sai, subject trùng, membership revoked và account linking conflict.

## 26. Những điểm cần ghi nhớ

- OIDC nhận diện End-User bằng cặp (iss, sub), không phải chỉ bằng sub.
- iss xác định nguồn phát hành; sub là định danh opaque do issuer cấp.
- Chỉ dùng claim sau khi ID token đã được xác minh chữ ký, issuer, audience, thời hạn và nonce theo yêu cầu.
- Email/username là thuộc tính hồ sơ có thể thay đổi; không dùng làm primary identity key.
- External identity, internal user và tenant membership là ba thực thể khác nhau.
- Login thành công không tự động cấp tenant membership hoặc quyền API.
- Multi-issuer cần issuer allow-list và metadata/JWKS trust riêng; không discovery từ issuer chưa xác minh.
- Pairwise subject có thể khác giữa client/sector; không so sánh subject ngoài đúng context.
- Account linking cần chứng minh quyền kiểm soát cả hai identity, không chỉ so email.
- Access token dành cho resource server; ID token dành cho OIDC client.
- Mapping issuer-subject là dữ liệu nhạy cảm và cần unique constraint, audit, transaction cùng quy trình migration.

Khi xây dựng đăng nhập đa tenant, hãy nhận diện người dùng bằng cặp issuer-subject đã xác minh, ánh xạ cặp đó sang internal user bằng một quan hệ duy nhất và kiểm tra tenant membership riêng. Cách tách lớp này tránh gộp nhầm người dùng giữa các issuer, giữ được liên kết khi email thay đổi và ngăn một lần đăng nhập hợp lệ trở thành quyền truy cập tenant ngoài phạm vi.

