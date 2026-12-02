# Đánh giá user token hoặc cơ chế token theo edition và giao thức

## 1. Không có một loại token phù hợp cho mọi client

Nexus Repository hỗ trợ nhiều cách xác thực: tài khoản local, identity provider/realm bên ngoài, anonymous access theo policy, user token và token riêng cho từng giao thức. Một client có thể đăng nhập bằng username/password không có nghĩa client đó gửi được Bearer token; một registry dùng bearer challenge cũng không có nghĩa mọi token đều đặt trực tiếp vào header Authorization.

Bài học thuộc chương **Xác thực** của module vận hành Sonatype Nexus Repository. Mục tiêu là lựa chọn user token hoặc cơ chế token phù hợp với edition/license, phiên bản Nexus và khả năng package manager. Trước khi triển khai, cần trả lời:

1. Token đại diện một người dùng hay một workload automation độc lập?
2. Edition/license có cấp tính năng token cần dùng không?
3. Nexus version có hỗ trợ tính năng đó không?
4. Realm xác thực đã được kích hoạt chưa?
5. Client hỗ trợ HTTP Basic, Bearer hay flow riêng?
6. Token có role/privilege đủ dùng nhưng vẫn theo least privilege không?
7. Có quy trình expiration, rotation, revoke và audit không?

> **Nguyên tắc:** Chọn token theo danh tính cần đại diện và protocol mà client thực sự hỗ trợ. User Token thuận tiện khi cần thay credential của một user; Service Account Token phù hợp automation độc lập khi edition/version hỗ trợ. Token không tự cấp quyền repository: quyền hiệu lực vẫn do role/privilege quyết định.

## 2. Phân biệt authentication và authorization

Nexus xử lý hai câu hỏi khác nhau:

- **Authentication:** request đến từ danh tính nào? Ví dụ user local, LDAP/SAML user, service account hoặc anonymous.
- **Authorization:** danh tính đó được phép làm gì? Ví dụ browse, read, add, edit, delete component hoặc quản trị repository.

~~~mermaid
flowchart TD
  A["Client gửi request"] --> B["Authentication realm xác minh credential/token"]
  B -->|Không hợp lệ| U["401 Unauthorized"]
  B -->|Hợp lệ| C["Nexus xác định identity"]
  C --> D["Áp role và privileges"]
  D -->|Thiếu quyền| F["403 Forbidden hoặc access denied"]
  D -->|Đủ quyền| E["Repository/format xử lý request"]
~~~

Ví dụ, CI xác thực thành công nhưng vẫn bị từ chối push vì role chỉ có quyền đọc. Đổi sang token mới không sửa lỗi authorization nếu token vẫn gắn role cũ.

| Triệu chứng | Lớp cần điều tra |
|---|---|
| HTTP 401, invalid/expired token | Authentication, realm, credential format, expiry |
| HTTP 403, authenticated but forbidden | Role, privilege, repository scope, content selector |
| UI login được nhưng Maven/Docker lỗi | Client protocol, endpoint, realm, credential config |
| GET được nhưng upload bị từ chối | Write privilege, deployment policy, publish endpoint |
| Docker login thành công nhưng pull thất bại | Docker token challenge/realm, quyền content, anonymous/token policy |

## 3. Các cơ chế xác thực cần phân biệt

| Cơ chế | Danh tính được đại diện | Điểm mạnh | Giới hạn/cần xem xét |
|---|---|---|---|
| Local username/password | Tài khoản local Nexus | Dễ bắt đầu, tương thích nhiều client Basic | Là credential người dùng; cần bảo vệ và rotate |
| LDAP/SSO/SAML hoặc external realm | Danh tính trong identity provider | Quản lý onboarding/offboarding tập trung | Client CLI có thể không làm interactive SSO; cần cơ chế client token |
| User Token | Một user Nexus/external realm | Thay username/password bằng cặp token; hữu ích với build tool | Licensed entitlement; quyền theo user; cần cấu hình realm/expiry |
| Service Account Token | Automation identity gắn role | Không cần credential cá nhân; có tên, role và thời hạn | Mới từ Nexus 3.97.0; cần entitlement và Service Account Realm |
| Format-specific token/realm | Danh tính/token theo protocol | Tương thích flow Docker, npm, OCI, Terraform, Conan... | Cách lấy/gửi token khác nhau theo format |
| Anonymous access | Anonymous user/role | Phù hợp repository public/read-only có chủ đích | Không phù hợp publish; phải giới hạn nội dung |

**Realm** là cơ chế Nexus dùng để xác định nguồn và cách xác thực danh tính. Realms có thể bật/tắt và sắp thứ tự trong phần Security trên self-hosted deployment. Không xóa tất cả active realms; tài liệu Sonatype cảnh báo có thể khóa cả administrator khỏi Nexus. Với Cloud, Sonatype quản lý realms.

## 4. User Token: token gắn với một người dùng

User Token tạo cặp credential hai phần cho một user để client dùng thay mật khẩu tài khoản. Nó hữu ích khi user được quản lý bởi LDAP/SSO nhưng công cụ build cần credential không tương tác để truy cập repository.

Tài liệu Sonatype hiện mô tả User Tokens trong các entitlement Nexus Repository Pro, Pro+, Enterprise Sonatype Cloud và self-hosted có license. Đây không phải feature mặc định của mọi Community instance.

### 4.1. Cách User Token hoạt động

User Token thường có hai phần:

- **Name code:** dùng làm username.
- **Pass code:** dùng làm password.

Với HTTP Basic, client gửi cặp name code/pass code. Nexus User Token Realm nhận diện credential và ánh xạ request tới danh tính user tương ứng. User vẫn có thể dùng credential tài khoản để đăng nhập UI tùy cấu hình; token được tạo để giảm việc lưu mật khẩu tài khoản trong file build/client.

### 4.2. Enable User Tokens và Require User Tokens

Trên self-hosted, quản trị viên cần privilege phù hợp để bật User Token trong Settings → Security/User Token. Khi enable, Nexus tự thêm và kích hoạt **User Token Realm**.

Có hai tùy chọn khác nhau:

1. **Enable User Tokens:** cho phép user tạo và sử dụng user token.
2. **Require User Tokens for Repository Authentication:** yêu cầu repository content requests dùng token thay cho username/password thường.

Tùy chọn thứ hai ảnh hưởng cả đọc và ghi artifact qua repository/group URL. Nó không thay đổi cách đăng nhập UI. Khi bật, Docker có tình huống dễ nhầm: thao tác login bằng credential thường có thể hoàn tất, nhưng các content request sau đó thất bại nếu không dùng token theo yêu cầu. Tính năng Require User Tokens cũng không tương thích với cấu hình Allow anonymous Docker pull.

### 4.3. Expiration của User Token

Tài liệu Sonatype ghi User Token Expiration được giới thiệu từ Nexus 3.69.0. Khi bật, thời hạn mặc định là 30 ngày và có thể cấu hình từ 1 đến 999 ngày. Một điểm cần chú ý khi bật trên instance đang chạy: expiry policy mới áp dụng cả token cũ; tuổi token được tính từ thời điểm token tạo, nên token cũ có thể hết hạn ngay khi bật policy.

Trước khi bật:

- Thống kê tuổi token hiện có và client đang sử dụng.
- Thông báo thời điểm cutover cho các đội.
- Chuẩn bị cách tạo token mới và cập nhật secrets.
- Chạy thử Maven, npm, Docker và client liên quan.
- Theo dõi 401 sau thay đổi.
- Có kế hoạch rollback setting nếu pipeline bị gián đoạn.

### 4.4. Tạo và sử dụng User Token

User cần privilege `nx-usertoken-current` để truy cập token của mình. Menu có thể khác giữa Nexus One UI và Classic UI, thường nằm trong Account Settings hoặc trang User Token của profile.

Khi mở token, lưu name code và pass code ngay. Không đưa nội dung token vào ticket, chat, source control hoặc log pipeline.

Ví dụ curl với placeholder:

~~~bash
curl --fail --show-error \
  --user "$NEXUS_USER_TOKEN_NAME:$NEXUS_USER_TOKEN_PASSCODE" \
  "https://nexus.example.org/repository/maven-public/"
~~~

Đây là HTTP Basic authentication. Phải dùng HTTPS; Base64 trong Basic chỉ là encoding, không phải encryption.

### 4.5. Lưu ý npm và User Token

Nexus User Token name code có thể chứa ký tự Base64. npm client giới hạn username chỉ gồm chữ thường và chữ số; vì vậy đặt name code trực tiếp ở vị trí username có thể khiến npm authentication thất bại.

Tài liệu Sonatype khuyến nghị đưa giá trị Base64 của cặp nameCode:passCode vào .npmrc theo cơ chế _auth, thay vì giả định username của token đáp ứng quy tắc npm. Không chuyển nhầm User Token sang cú pháp _authToken dành cho bearer token.

~~~ini
registry=https://nexus.example.org/repository/npm-group/
always-auth=true
//nexus.example.org/repository/npm-group/:_auth=BASE64_OF_NAMECODE_COLON_PASSCODE
~~~

Giá trị Base64 cần được tạo trong pipeline hoặc secret manager; không commit credential thật vào source control.

## 5. Service Account Token: danh tính dành cho automation

Service Account Token là token có tên, gắn với một role và thời hạn tùy chọn. Nó được thiết kế cho ứng dụng, automation tool và CI/CD để không phải dùng credential của một cá nhân.

Theo tài liệu Sonatype hiện hành, **Service Account Tokens mới từ Nexus Repository 3.97.0** và thuộc các entitlement Pro, Pro+, Enterprise Sonatype Cloud và self-hosted tương ứng. Nếu instance chưa đạt version hoặc license không có feature, cần kiểm tra ma trận sản phẩm thay vì coi menu vắng mặt là lỗi client.

### 5.1. Đặc điểm

- Mỗi token có tên và description.
- Token gắn với một role; quyền hiệu lực đến từ role đó.
- Khi tạo có thể chọn 30 ngày, 60 ngày, 90 ngày, 1 năm hoặc Never.
- Token hiển thị secret chỉ một lần khi tạo; không thể đọc lại giá trị sau này.
- Trang quản lý hiển thị tên, role, người tạo, thời hạn và lần sử dụng gần nhất.
- Token có thể revoke; sau revoke, token không còn xác thực được request.

Service Account Token phù hợp cho CI publisher, deployment puller, automation đọc metadata hoặc bot đồng bộ repository. Nên tạo token riêng theo job/service và role tối thiểu, thay vì một token dùng chung toàn pipeline.

### 5.2. Điều kiện bật trên self-hosted

Quản trị viên cần kích hoạt **Service Account Realm** trong Settings → Security → Realms. Trên self-hosted, đưa ServiceAccountRealm vào Active; tài liệu Sonatype ghi thay đổi có hiệu lực ngay và không cần restart. Trên Nexus Repository Cloud, realm đã được Sonatype kích hoạt.

Các privilege quản trị token:

| Privilege | Khả năng |
|---|---|
| `nx-sa-viewer` | Xem service accounts và tokens |
| `nx-sa-admin` | Tạo, xem và revoke tokens |
| `nx-roles-read` | Cần để UI hiển thị role có thể gán khi tạo token |

Quyền repository của token được quyết định bởi role gắn với token, không phải bởi việc người tạo token có quyền admin.

### 5.3. Tạo Service Account Token

1. Mở Settings → Security → Service Account Tokens.
2. Chọn Create Token.
3. Đặt tên theo workload, ví dụ `ci-billing-publisher`.
4. Chọn role tối thiểu cần thiết.
5. Chọn thời hạn.
6. Thêm description có owner, pipeline hoặc mục đích.
7. Tạo token và copy secret ngay vào secret manager.
8. Kiểm tra lần sử dụng đầu và quyền thực tế bằng client.

Token name tối đa 128 ký tự, chỉ gồm chữ, số, dấu gạch ngang và underscore. Description tối đa 256 ký tự. Không đặt tên có chứa secret hoặc dữ liệu cá nhân.

## 6. Basic và Bearer: chọn theo client

Service Account Token có thể gửi theo hai cách:

- **Basic:** username là service account name; password là token sat.<value>.
- **Bearer:** header Authorization: Bearer sat.<value>.

Không phải format/client nào hỗ trợ cả hai. Tài liệu Sonatype cung cấp bảng theo standard client tools. Khi Bearer là No, cấu hình token qua Basic; khi Basic là No, client phải gửi Bearer theo cơ chế chuyên biệt.

### 6.1. Ma trận cho các format thường dùng

Bảng dưới đây là ma trận **Service Account Token** theo tài liệu Sonatype hiện hành. Cột mô tả khả năng standard client tool đối với SAT, không phải tuyên bố mọi authentication flow của giao thức chỉ dùng một phương thức.

| Format | Basic | Bearer | Cách triển khai thực tế |
|---|---:|---:|---|
| Docker | Có | Không | Dùng service account name/token làm Basic credential; Docker vẫn có bearer challenge/token exchange của registry |
| Maven | Có | Có | Basic trong server settings hoặc Authorization header |
| npm | Có | Có | _auth Basic hoặc _authToken Bearer |
| Raw | Có | Có | HTTP Basic hoặc Authorization Bearer |
| NuGet | Có | Không | Token dùng như password, không điền vào API-key field |
| PyPI | Có | Không | Dùng Basic theo client |
| OCI | Có | Không | Dùng Basic cho SAT; OCI Bearer Token Realm vẫn phục vụ OCI registry flow |
| Terraform | Không | Có | Chỉ Bearer qua credentials block |
| Go | Có | Có | Basic qua netrc; Bearer cần GOAUTH/client phù hợp |
| Cargo | Có | Có | Client cấu hình token theo scheme Basic/Bearer |
| Helm | Có | Không | Dùng Basic |
| Conan | Có | Không | Dùng Basic cho SAT; Conan có realm/protocol token riêng |
| Composer | Có | Có | Cấu hình auth.json theo hostname |
| Git LFS | Có | Có | netrc hoặc Authorization header |
| Swift | Có | Có | netrc với credential format phù hợp |
| Hugging Face | Có | Có | HF_TOKEN cho Bearer nếu client hỗ trợ |

**Đặc biệt với Docker:** cột Bearer No không có nghĩa Docker Registry protocol không dùng bearer token. Docker client thường nhận WWW-Authenticate challenge rồi lấy registry bearer token. Bảng SAT nói về cách client gửi *Service Account Token* để xác thực với Nexus; Docker Bearer Token Realm vẫn là realm cần thiết cho Docker repository.

### 6.2. Realm theo format

| Realm | Vai trò |
|---|---|
| Docker Bearer Token Realm (DockerToken) | Bắt buộc cho Docker client/container image manager và anonymous Docker pull |
| npm Bearer Token Realm (NpmToken) | Hỗ trợ npm bearer token và npm login/adduser |
| OCI Bearer Token Realm (OciBearerToken) | Cần cho OCI authentication |
| Terraform Realm (TerraformToken) | Xác thực token nhúng trong URL Terraform theo protocol |
| Ansible Galaxy Bearer Token Realm | Xác thực collections |
| Conan Bearer Token Realm | Hỗ trợ upload Conan và token do conan user sử dụng |
| User Token Realm | Xác thực user token |
| Service Account Realm | Xác thực service account token |

Realm cụ thể phải được bật theo hướng dẫn format. Không bật hoặc xóa realms tùy tiện để chữa lỗi 401; xác định flow trước rồi mới thay đổi.

## 7. Ví dụ cấu hình Service Account Token theo client

Các ví dụ dùng token giả và hostname minh họa. Production lấy secret từ secret store, không commit vào file cấu hình.

### 7.1. Maven Basic

Trong ~/.m2/settings.xml, đặt server ID trùng repository ID mà Maven sử dụng:

~~~xml
<settings>
  <servers>
    <server>
      <id>nexus</id>
      <username>ci-billing-publisher</username>
      <password>sat.REPLACE_WITH_SECRET</password>
    </server>
  </servers>
</settings>
~~~

Maven dùng username/password theo Basic. Bảo vệ settings file. Với Maven Bearer, cấu hình Authorization header; **không điền đồng thời username/password trong server entry** vì Maven có thể fallback sang credential đó và che khuất việc Bearer token bị từ chối.

~~~xml
<server>
  <id>nexus</id>
  <configuration>
    <httpHeaders>
      <property>
        <name>Authorization</name>
        <value>Bearer sat.REPLACE_WITH_SECRET</value>
      </property>
    </httpHeaders>
  </configuration>
</server>
~~~

### 7.2. npm Bearer

~~~ini
registry=https://nexus.example.org/repository/npm-group/
//nexus.example.org/repository/npm-group/:_authToken=sat.REPLACE_WITH_SECRET
~~~

npm Basic dùng _auth chứa Base64 của cặp service-account-name:sat.<value>. Không đặt SAT vào NuGet API key hay nhầm User Token pair với SAT.

### 7.3. Docker Basic credential

~~~bash
printf '%s' "$NEXUS_SERVICE_ACCOUNT_TOKEN" |
  docker login registry.example.org:18443 \
    --username "$NEXUS_SERVICE_ACCOUNT_NAME" \
    --password-stdin
~~~

Docker Registry vẫn thực hiện challenge/token exchange của giao thức. Xác minh Docker Bearer Token Realm, hostname/connector, quyền pull/push và credential store.

### 7.4. Raw với curl

~~~bash
curl --fail --show-error \
  --user "$NEXUS_SERVICE_ACCOUNT_NAME:$NEXUS_SERVICE_ACCOUNT_TOKEN" \
  "https://nexus.example.org/repository/raw-releases/release/manifest.json"
~~~

Dùng Basic nếu client hỗ trợ username/password. Nếu dùng Bearer, đặt header Authorization đúng cú pháp. Không bật curl verbose trên runner lưu log công khai vì header có thể chứa token.

### 7.5. Terraform: Bearer là bắt buộc với SAT

Terraform và OpenTofu dùng credentials block trong ~/.terraformrc hoặc terraform.rc trên Windows:

~~~hcl
credentials "nexus.example.org" {
  token = "sat.REPLACE_WITH_SECRET"
}
~~~

Theo ma trận SAT hiện hành, Terraform không dùng Basic username/password. Không nhúng token vào URL module/provider hoặc commit credentials file. Cấp file cấu hình qua secret manager và bảo vệ quyền đọc.

### 7.6. Go

Go dùng Basic qua netrc với GOAUTH=netrc. Bearer yêu cầu Go 1.24 trở lên và helper qua GOAUTH để in URL prefix cùng Authorization header tương ứng. Header chỉ được gửi qua HTTPS; nếu dùng HTTP, Go có thể không gửi credential và request trả 401.

## 8. Đánh giá entitlement và phiên bản

| Cơ chế | Phạm vi theo tài liệu Sonatype | Điều kiện chính |
|---|---|---|
| Username/password local | Local realm có theo feature matrix | Local realm active, user tồn tại, role/privilege |
| LDAP/external realm | Theo deployment model và edition | Identity provider, realm và role mapping |
| SAML/OAuth2 | Có điều kiện theo edition | IdP cấu hình và client flow phù hợp |
| User Tokens | Licensed entitlement như Pro/Pro+/Enterprise Cloud/self-hosted | Enable User Token và User Token Realm |
| Service Account Tokens | Pro/Pro+/Enterprise Cloud và self-hosted entitlement tương ứng | Nexus 3.97.0+, Service Account Realm active |
| Format-specific realms | Theo giao thức/format | Realm và client config riêng |

Đừng quyết định chỉ bằng tên edition. Kiểm tra **license/entitlement thực tế**, Nexus version, deployment model (Cloud hay self-hosted), feature matrix và realm list.

### 8.1. Checklist preflight

- Xác định Nexus version và build.
- Kiểm tra edition/license hiện tại.
- Xác định token cần đại diện user hay workload.
- Xác nhận User Tokens hoặc Service Account Tokens có trong entitlement.
- Kiểm tra realm cần thiết đã active.
- Tra Basic/Bearer support cho format và standard client.
- Kiểm tra client version tối thiểu nếu dùng Bearer/helper đặc thù.
- Xác minh role có quyền read/write đúng repository.
- Kiểm tra reverse proxy không làm mất Authorization header và không log secret.
- Chuẩn bị expiry/rotation/revoke và thử bằng token lab.

## 9. Rotation, expiration và revoke

Token là credential có thể bị lộ. Mỗi token cần owner, purpose, role, expiry, nơi lưu secret và cách revoke.

### 9.1. Rotation có overlap

1. Tạo token mới với role tương đương và thời hạn phù hợp.
2. Cập nhật secret store/pipeline variable.
3. Smoke test đọc và ghi đúng repository.
4. Xác nhận job dùng token mới qua last-used/audit evidence.
5. Thu hồi token cũ.
6. Theo dõi 401/403 và job phụ thuộc sau revoke.

Không revoke token cũ trước khi xác nhận consumer nhận credential mới, trừ khi xử lý token bị lộ cần containment tức thì.

### 9.2. Service Account Token lifecycle

SAT có expiration options và trang quản lý hiển thị Last Used. Sonatype ghi audit event khi token được tạo, revoke hoặc xóa bởi expiration cleanup. Task cleanup token hết hạn mặc định chạy hàng ngày; token Never expire không thuộc cleanup đó.

Ưu tiên token có thời hạn. Chỉ dùng Never khi có lý do vận hành, owner và review định kỳ.

### 9.3. User Token lifecycle

User Token expiration có thể cấu hình trong User Token settings. Nếu bật trên deployment hiện hữu, cần đánh giá token cũ vì expiry tính từ ngày tạo. Token có thể được reset/recreate theo quy trình được hỗ trợ. User Token API cho phép administrator tạo, xem metadata, liệt kê hoặc xóa token theo user/realm.

### 9.4. Thu hồi token bị lộ

1. Xác định token/user/service account và quyền hiện tại.
2. Revoke/reset bằng UI hoặc API được hỗ trợ.
3. Xóa token khỏi CI secret store, runner cache và credential stores theo policy.
4. Kiểm tra audit log, request log và Last Used.
5. Tạo token mới với role tối thiểu nếu workload còn cần.
6. Xem xét rotation credential liên quan nếu token được tái sử dụng sai phạm vi.

Xóa token khỏi pipeline variable không thu hồi token ở Nexus; credential vẫn dùng được tới khi revoke/expire.

## 10. REST API quản lý token

User Token API và Service Account Token API khác nhau:

| API | Mục tiêu |
|---|---|
| User Token API | Tạo/đọc metadata/list/delete token gắn user và realm |
| Service Account Token API | Tạo/list/view/revoke token gắn role |

Ví dụ đường dẫn User Token API:

~~~http
POST /service/rest/v1/security/users/{userId}/{realm}/user-token
GET  /service/rest/v1/security/users/{userId}/{realm}/user-token
DELETE /service/rest/v1/security/users/{userId}/{realm}/user-token
~~~

Endpoint gốc của Service Account Token API:

~~~text
/v1/security/service-account-tokens
~~~

Các thao tác SAT có quyền riêng cho read, create và delete/revoke. API schema thay đổi theo phiên bản; xem API Reference của đúng instance. Secret thường chỉ trả về lúc tạo; không giả định API có thể đọc lại token plaintext.

## 11. Troubleshooting theo format

| Triệu chứng | Nguyên nhân cần kiểm tra |
|---|---|
| User Token không được chấp nhận | Feature chưa bật, User Token Realm chưa active, token expired hoặc sai name/pass code |
| 401 “Content access is protected by token” | Require User Tokens bật nhưng client gửi username/password thường |
| Docker login thành công nhưng pull fail | Content request cần user token; Docker realm/anonymous policy hoặc role chưa đúng |
| npm 401 với User Token | Username token có ký tự ngoài quy tắc npm; .npmrc dùng sai _auth/_authToken |
| SAT menu không có | Version dưới 3.97.0 hoặc license/entitlement không phù hợp |
| SAT bị 401 | ServiceAccountRealm chưa active, token expired/revoked hoặc scheme sai |
| SAT bị 403 | Role gắn token thiếu repository privilege |
| Terraform auth thất bại | Client dùng Basic trong khi SAT cần Bearer credentials block |
| Maven Bearer bị từ chối | Server entry có username/password khiến fallback hoặc header mất qua proxy |
| Docker SAT auth lỗi | Dùng SAT Bearer trực tiếp trong khi Docker standard client cần Basic credential theo SAT matrix |
| NuGet push/restore lỗi | Đặt SAT vào API key field thay vì password/Basic credential |
| Một format hỗ trợ Basic nhưng không Bearer | Standard client không gửi Bearer; dùng Basic theo matrix |
| 401 sau khi bật expiry | Token cũ đã quá tuổi policy mới |
| 401 sau rotation | Runner còn cache credential cũ hoặc secret chưa cập nhật |
| 403 sau đổi role | Role/token privilege thiếu read/add/edit phù hợp |

### 11.1. Quy trình điều tra 401/403

1. Lưu status, endpoint, HTTP method, thời gian và client version; loại Authorization header khỏi evidence.
2. Xác định client dùng User Token, SAT, format-specific token hay plain credential.
3. Kiểm tra Nexus version và license/feature availability.
4. Kiểm tra realm cần thiết có active không.
5. Kiểm tra client gửi Basic hay Bearer theo ma trận format.
6. Kiểm tra expiration, revoke status và secret rotation.
7. Kiểm tra role/privilege của user hoặc service account.
8. Kiểm tra repository endpoint, group/member access và content selector.
9. Kiểm tra reverse proxy có giữ Authorization/challenge đúng không.
10. Dùng credential test mới với read-only endpoint; chỉ thử publish trên repository lab.

## 12. Bài thực hành: chọn token theo edition và protocol

### Bài A — Đánh giá entitlement

1. Ghi Nexus version, edition và deployment model.
2. Kiểm tra User Token feature có được cấp phép.
3. Kiểm tra Service Account Token có sẵn không; nếu cần, xác minh version 3.97.0+.
4. Ghi realms active và realm cần cho format.
5. Kết luận cơ chế nào khả dụng.

### Bài B — So sánh identity

Tạo hai workload lab: một thao tác developer cần đại diện user LDAP/SSO; một CI job publish image/package cần danh tính automation. Đề xuất User Token cho trường hợp đầu khi client cần token gắn user; SAT cho automation khi entitlement/version hỗ trợ. So sánh lifecycle, role, expiry và audit.

### Bài C — Ma trận protocol

Với Maven, npm, Docker, Raw và Terraform:

1. Ghi Basic/Bearer support của SAT theo tài liệu Sonatype.
2. Cấu hình client bằng đúng phương thức.
3. Thử read endpoint.
4. Thử write vào hosted lab nếu role được cấp.
5. Thử sai scheme và ghi nhận response.
6. Giải thích vì sao Docker bearer exchange khác SAT Bearer support.

### Bài D — Rotation và revoke

1. Tạo token lab có expiry.
2. Đưa token vào secret store thử nghiệm.
3. Xác thực client và ghi audit/Last Used.
4. Tạo token mới, cập nhật CI.
5. Xác minh job mới chạy.
6. Revoke token cũ và xác nhận request cũ trả 401.
7. Xác nhận token mới vẫn hoạt động.

### Tiêu chí PASS

| Tiêu chí | Bằng chứng |
|---|---|
| Edition/version | Ghi được feature khả dụng |
| Identity | Chọn user hay service identity có lý do |
| Realm | Realm cần thiết active |
| Protocol | Basic/Bearer phù hợp standard client |
| Authorization | Role đúng read/write scope |
| Client | Maven/npm/Docker/Raw/Terraform test theo format |
| Lifecycle | Expiry, rotation, revoke được thử |
| Security | Secret không xuất hiện trong source/log |
| Audit | Tìm được hoạt động token hoặc request |

## 13. Câu hỏi tự kiểm tra

1. **Authentication và authorization khác nhau gì?** Một bên xác minh danh tính, bên kia kiểm tra quyền.
2. **User Token đại diện cho ai?** Một Nexus user/external user.
3. **Service Account Token đại diện cho ai?** Một automation identity gắn role.
4. **SAT được giới thiệu từ Nexus version nào?** 3.97.0 theo tài liệu hiện hành.
5. **SAT có ở mọi Community instance không?** Không; phụ thuộc entitlement.
6. **User Token là feature miễn phí cho mọi edition không?** Không; cần licensed entitlement.
7. **SAT dùng Basic và Bearer cho mọi format không?** Không; phụ thuộc standard client của từng format.
8. **Docker SAT dùng scheme nào theo bảng client?** Basic; Docker protocol vẫn có bearer challenge/token exchange riêng.
9. **Terraform SAT dùng scheme nào?** Bearer qua credentials block; không dùng username/password.
10. **Maven Bearer config cần lưu ý gì?** Không kèm username/password nếu muốn tránh fallback.
11. **Vì sao npm có thể lỗi với User Token?** Username token có thể chứa ký tự npm không chấp nhận.
12. **Require User Tokens ảnh hưởng gì?** Repository content read/write phải dùng token, không chỉ đăng nhập UI.
13. **Token mới vẫn 403 vì sao?** Role/privilege có thể thiếu.
14. **Token bị lộ nên làm gì?** Revoke/reset ở Nexus, cập nhật secrets và điều tra audit.
15. **Có nên dùng một token cho mọi pipeline?** Không; tách theo workload/role/owner và thời hạn.

## Tài liệu tham khảo chính thức

- [Authentication](https://help.sonatype.com/en/authentication.html): phương thức authentication và realm.
- [Realms](https://help.sonatype.com/en/realms.html): active realm, thứ tự ưu tiên và realm theo format.
- [User Tokens](https://help.sonatype.com/en/user-tokens.html): bật User Token, Require User Tokens, expiry, tạo và dùng token.
- [User Tokens API](https://help.sonatype.com/en/user-tokens-api.html): quản lý token gắn user/realm.
- [Service Account Tokens](https://help.sonatype.com/en/service-account-tokens.html): entitlement, Nexus 3.97.0, role, expiry, Basic/Bearer, ma trận format và lifecycle.
- [API Reference](https://help.sonatype.com/en/api-reference.html): xác minh schema/endpoint theo phiên bản.
- [401 Content access is protected by token](https://support.sonatype.com/hc/en-us/articles/360049469534-401-Content-access-is-protected-by-token-when-accessing-repositories): chẩn đoán yêu cầu User Token cho repository content.

*Tên token, hostname, role và credential trong ví dụ là giả định. Feature availability, realm và protocol support có thể khác theo Nexus version, edition, deployment model và client version. Xác minh license, active realms và hành vi standard client trước khi thay đổi production authentication.*
