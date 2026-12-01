# Phân biệt SCM integration credential và auth provider đăng nhập

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt cấu hình **SCM integration** trong `integrations.*` với cấu hình **authentication provider** trong `auth.providers.*`.
- Giải thích credential của dịch vụ dùng để Backstage đọc/ghi repository khác với credential đại diện cho người dùng đang đăng nhập.
- Xác định khi nào cần GitHub/GitLab integration token, GitHub App, OAuth provider hoặc `ScmAuthApi`.
- Cấu hình đúng các luồng đọc Catalog metadata, import repository, publish Software Template và đăng nhập vào Backstage.
- Chẩn đoán lỗi theo đúng lớp: host mapping, token/permission của SCM, OAuth callback, sign-in resolver và user identity.
- Thiết kế quyền tối thiểu, quản lý secret và quy trình xoay vòng credential cho developer portal.

## 1. Vì sao hai loại credential thường bị nhầm?

Backstage có thể kết nối tới GitHub, GitLab, Bitbucket hoặc Azure DevOps để đọc mã nguồn, lấy tệp metadata, tạo repository mới, mở pull request hoặc hiển thị thông tin repository. Đồng thời, Backstage cũng có thể cho phép lập trình viên đăng nhập bằng chính tài khoản GitHub hoặc một nhà cung cấp danh tính khác.

Hai nhu cầu này có thể cùng dùng một hệ sinh thái SCM, nhưng chúng giải quyết hai câu hỏi khác nhau:

- **SCM integration:** Backstage cần credential nào để một plugin hoặc backend service truy cập một repository/organization trên hệ thống SCM?
- **Auth provider đăng nhập:** Người đang truy cập portal là ai, và Backstage sẽ ánh xạ danh tính bên ngoài đó thành User identity nào trong Backstage?

Ví dụ, portal đọc `catalog-info.yaml` từ một repository private. Backend cần credential có quyền đọc repository. Khi một kỹ sư mở portal, họ lại cần đăng nhập bằng tài khoản tổ chức và được ánh xạ thành `user:default/alex`. Token đọc repository không tự chứng minh người dùng là Alex; OAuth login của Alex cũng không tự cấp quyền cho mọi tác vụ backend đọc hoặc ghi repository.

**Cần phân biệt mục đích sử dụng, danh tính mà credential đại diện và nơi credential được tiêu thụ.** Một số cấu hình có thể dùng chung nền tảng hoặc cùng một ứng dụng OAuth/GitHub App, nhưng không vì thế mà hai luồng trở thành một.

## 2. Ba lớp truy cập cần nhận diện

Trong một Backstage portal có tích hợp SCM, thường gặp ba lớp:

| Lớp | Credential đại diện cho ai? | Mục đích | Nơi cấu hình/tiêu thụ điển hình |
| --- | --- | --- | --- |
| **Backend SCM integration credential** | Backstage service hoặc GitHub App installation | Đọc nội dung, discovery, publish hoặc thao tác SCM theo quyền đã cấp | `integrations.*`, backend integration/connection services |
| **Auth provider credential** | Ứng dụng Backstage khi thực hiện OAuth/OIDC flow với nhà cung cấp | Xác thực người dùng hoặc xin quyền truy cập tài nguyên bên thứ ba | `auth.providers.*`, Auth backend |
| **User-delegated SCM credential** | Người dùng đang đăng nhập | Thực hiện một số thao tác SCM thay mặt người dùng | `ScmAuthApi`, OAuth API và các plugin frontend như Repository Picker |

Một Backstage identity token lại là một loại token khác: nó xác định danh tính và ownership claims của người dùng **bên trong Backstage**. Không nên nhầm token này với access token dùng để gọi GitHub/GitLab.

~~~mermaid
flowchart TD
    Dev[Developer] -->|Đăng nhập OAuth| Auth[Backstage Auth Provider]
    Auth -->|Sign-in resolver| Identity[Backstage User Identity]
    Identity --> Portal[Backstage Portal]
    Portal -->|Backend service credential| SCM[GitHub / GitLab / Bitbucket]
    Portal -->|User-delegated credential qua ScmAuthApi| SCM
    Integration[SCM Integration Config] -->|Token / App installation| SCM
~~~

Sơ đồ thể hiện các luồng khái niệm. Một số plugin chỉ dùng credential backend; một số giao diện có thể yêu cầu quyền được ủy quyền từ người dùng; một provider OAuth có thể hỗ trợ cả sign-in và access delegation nếu được cấu hình phù hợp.

## 3. SCM integration: credential để Backstage đọc hoặc ghi dữ liệu SCM

SCM integrations được khai báo ở cấp gốc của `app-config.yaml`, dưới khóa `integrations`. Các package Backstage và plugin có thể dùng chúng để đọc hoặc xuất bản dữ liệu qua nhà cung cấp bên ngoài.

Ví dụ GitHub public hoặc private:

~~~yaml
integrations:
  github:
    - host: github.com
      token: ${GITHUB_TOKEN}
~~~

Đây là cấu hình cho **GitHub integration**, không phải cấu hình đăng nhập người dùng. Token được cấp cho backend để các thành phần có hỗ trợ GitHub integration sử dụng khi truy cập host phù hợp.

Với GitHub Enterprise:

~~~yaml
integrations:
  github:
    - host: ghe.example.net
      apiBaseUrl: https://ghe.example.net/api/v3
      rawBaseUrl: https://ghe.example.net/raw
      token: ${GHE_TOKEN}
~~~

Các trường `host`, `apiBaseUrl`, `rawBaseUrl` và `token` giúp Backstage nhận diện SCM host và cách truy cập API/raw content. Cần dùng URL chính xác theo cấu hình GitHub Enterprise của tổ chức.

### 3.1. Integration credential được dùng ở đâu?

Các ví dụ sử dụng phổ biến:

- **Catalog URL reader:** đọc `catalog-info.yaml` hoặc tệp descriptor từ repository private.
- **Catalog discovery/import:** tìm repository, lấy metadata và đăng ký entity theo quy trình import.
- **TechDocs:** đọc nội dung tài liệu từ SCM trong pipeline build hoặc publishing, tùy cấu hình.
- **Software Templates / Scaffolder:** tạo repository, đẩy nội dung khởi tạo, tạo pull request hoặc cấu hình repository theo action được dùng.
- **Plugin SCM/DevOps khác:** đọc commit, branch, pull request hoặc metadata repository nếu plugin tích hợp với provider đó.

Không phải mọi plugin đều tự động sử dụng mọi loại integration. Cần kiểm tra tài liệu và cơ chế credential mà plugin cụ thể hỗ trợ.

### 3.2. Chọn token hay GitHub App?

Với GitHub, Backstage hỗ trợ Personal Access Token (PAT) và GitHub App cho backend integration.

| Cách xác thực | Đặc điểm | Khi phù hợp |
| --- | --- | --- |
| PAT | Thiết lập nhanh, quyền phụ thuộc tài khoản/token và scope được cấp | Thử nghiệm hoặc một tích hợp nhỏ có phạm vi kiểm soát |
| GitHub App | Có installation, permission theo repository/organization, token cài đặt có vòng đời riêng | Tích hợp production cần quyền rõ ràng, quản lý theo tổ chức và giới hạn phạm vi |

GitHub App thường phù hợp hơn cho tích hợp backend quy mô tổ chức vì quyền có thể được giới hạn theo installation và repository. Backstage dùng thông tin App để lấy installation token; App credential tĩnh không phải installation token dùng trực tiếp cho mọi API call.

Ví dụ cấu hình App credential qua tệp include:

~~~yaml
integrations:
  github:
    - host: github.com
      apps:
        - $include: ./secrets/github-app-credentials.yaml
~~~

Tệp được include chứa dữ liệu nhạy cảm và không được commit vào version control. Có thể dùng secret manager hoặc biến môi trường để cấp các trường cần thiết. Không ghi private key, client secret hoặc token thật vào ví dụ, tài liệu hoặc log.

### 3.3. Phạm vi quyền của integration

Token cần đúng quyền cho tác vụ, không nên cấp quyền rộng chỉ để “cho chắc”.

Ví dụ:

- Đọc Component metadata từ repository private cần quyền đọc repository tương ứng.
- Đọc Users/Groups hoặc dữ liệu organization cần quyền đọc tổ chức phù hợp.
- Publish template có thể cần quyền ghi repository; nếu template tạo GitHub Actions workflow, có thể cần thêm quyền liên quan tới workflow.
- Tạo pull request hoặc cập nhật repository phải được cấp quyền ghi tương ứng.

Scope/permission chính xác phụ thuộc loại token, loại GitHub App/PAT, provider và action được sử dụng. Hãy dùng tài liệu của provider để xác định quyền tối thiểu.

## 4. Auth provider: xác thực người dùng và tạo Backstage identity

Authentication provider được khai báo dưới `auth.providers`. Với GitHub:

~~~yaml
auth:
  environment: production
  providers:
    github:
      production:
        clientId: ${AUTH_GITHUB_CLIENT_ID}
        clientSecret: ${AUTH_GITHUB_CLIENT_SECRET}
        signIn:
          resolvers:
            - resolver: userIdMatchingUserEntityAnnotation
~~~

Đây là cấu hình cho **GitHub authentication provider**. `clientId` và `clientSecret` được dùng trong OAuth flow; callback URL phải khớp cấu hình của ứng dụng OAuth/GitHub App tại phía GitHub. Giá trị `environment` chọn block cấu hình tương ứng.

Khi người dùng đăng nhập, luồng khái quát:

1. Frontend hiển thị lựa chọn đăng nhập GitHub.
2. Auth backend khởi tạo OAuth flow và chuyển người dùng tới GitHub.
3. GitHub xác thực người dùng, sau đó chuyển kết quả về callback của Backstage.
4. Auth provider xác minh phản hồi và trả profile/identity bên ngoài.
5. **Sign-in resolver** ánh xạ danh tính bên ngoài thành User identity trong Backstage.
6. Auth backend phát Backstage token; frontend sử dụng token đó khi gọi API Backstage.

~~~mermaid
sequenceDiagram
    participant U as Developer
    participant F as Backstage Frontend
    participant A as Auth Backend
    participant G as GitHub
    participant C as Software Catalog
    U->>F: Chọn Sign in with GitHub
    F->>A: Bắt đầu OAuth flow
    A->>G: Authorization request
    G->>U: Xác thực / đồng ý quyền
    U->>G: Hoàn tất
    G->>A: OAuth callback
    A->>A: Xác minh profile
    A->>C: Resolver tìm User (nếu dùng Catalog)
    C-->>A: User entity / ownership
    A-->>F: Backstage identity token
    F-->>U: Hiển thị portal
~~~

### 4.1. Sign-in resolver không phải SCM integration

Resolver quyết định danh tính bên ngoài tương ứng với user nào trong Backstage. Ví dụ, resolver có thể dùng GitHub user ID để tìm User entity có annotation tương ứng, hoặc dùng một thuộc tính profile phù hợp theo chính sách tổ chức.

Với resolver `userIdMatchingUserEntityAnnotation`, User entity cần có annotation `github.com/user-id` chứa GitHub user ID ổn định. Ví dụ minh họa:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: User
metadata:
  name: alex
  annotations:
    github.com/user-id: '1234567'
spec:
  profile:
    displayName: Alex
  memberOf:
    - team-platform
~~~

Giá trị `1234567` chỉ là ví dụ; cần lấy ID thật từ GitHub và bảo đảm annotation được quản lý từ nguồn dữ liệu tổ chức đáng tin cậy.

Backstage identity thường gồm:

- **User entity reference:** định danh người dùng trong Catalog, ví dụ `user:default/alex`.
- **Ownership references:** các entity mà người dùng được xem là sở hữu, ví dụ chính User và các Group họ thuộc về.

Backstage token xác định người dùng trong hệ sinh thái Backstage. Nó không phải token GitHub dùng để clone repository hoặc gọi GitHub REST API.

Với GitHub, resolver dựa trên immutable user ID thường an toàn hơn việc chỉ ghép username có thể thay đổi. Nếu dùng email, phải bảo đảm email được provider xác minh hoặc đến từ nguồn tổ chức đáng tin cậy; chỉ tìm được một User entity có email giống nhau chưa đủ để chứng minh người đăng nhập sở hữu email đó.

### 4.2. Auth provider có thể dùng cho access delegation mà không dùng sign-in

Đây là điểm dễ nhầm: auth provider trong Backstage phục vụ hai mục đích:

1. **Sign-in và xác định danh tính người dùng.**
2. **Access delegation:** lấy quyền truy cập tài nguyên bên thứ ba thay mặt người dùng.

Theo mặc định, auth provider được cấu hình cho access delegation. Muốn dùng nó để đăng nhập, phải bật sign-in và cấu hình resolver. Vì vậy, sự hiện diện của `auth.providers.github` không tự động có nghĩa GitHub đang là phương thức đăng nhập của portal.

Một provider có thể được dùng để cấp quyền truy cập tới GitHub khi người dùng chọn repository, trong khi phương thức đăng nhập chính của Backstage lại là Azure, Okta hoặc một IdP khác.

## 5. `ScmAuthApi`: cầu nối giữa user auth và thao tác SCM

Ngoài backend integration credential, một số luồng frontend cần thực hiện thao tác SCM theo quyền của người dùng hiện tại. Ví dụ:

- Repository Picker trong Scaffolder cần liệt kê repository mà người dùng có thể truy cập.
- Catalog Import cho phép người dùng duyệt và chọn repository để import.
- Một plugin frontend cần lấy credential phù hợp cho SCM URL cụ thể.

Backstage cung cấp `ScmAuthApi` để yêu cầu credential SCM theo resource đang được truy cập. API này trừu tượng hóa khác biệt giữa GitHub, GitLab, Azure DevOps, Bitbucket Cloud và Bitbucket Server.

Ví dụ sử dụng:

~~~ts
const credentials = await scmAuthApi.getCredentials({
  url: 'https://github.com/acme/checkout-api',
});
~~~

Đây là minh họa cách yêu cầu credential cho một SCM URL. Có thể bổ sung `additionalScope.repoWrite` khi tác vụ cần quyền ghi repository; chỉ yêu cầu scope ghi khi thực sự cần. API cũng có các tùy chọn cho trường hợp đăng nhập tùy chọn hoặc mở popup OAuth trực tiếp.

### 5.1. `ScmAuthApi` dựa vào auth provider nào?

Một implementation của `ScmAuthApi` kết hợp OAuth APIs để lấy credential cho từng SCM. Ví dụ, có thể cấu hình GitHub OAuth API cho GitHub public và một API khác cho GitHub Enterprise host.

Ở New Frontend System, cấu hình mặc định có thể được đăng ký tự động cho các SCM provider phổ biến. Với ứng dụng legacy hoặc ứng dụng cần giới hạn/custom provider, có thể phải đăng ký `ScmAuthApi` factory tường minh. Hãy kiểm tra tài liệu theo frontend system và phiên bản Backstage của dự án.

Điều quan trọng:

- `integrations.github.token` là credential backend integration.
- `auth.providers.github` cấu hình OAuth provider.
- `ScmAuthApi` dùng auth API để lấy credential SCM theo user/resource khi plugin yêu cầu.

Ba khái niệm có thể phối hợp nhưng không thay thế cho nhau.

### 5.2. Khi nào dùng backend integration, khi nào dùng user delegation?

| Nhu cầu | Hướng credential thường phù hợp | Lý do |
| --- | --- | --- |
| Backend đọc `catalog-info.yaml` từ repository đã cấu hình | SCM integration | Tác vụ nền cần quyền của service |
| Backend discovery repository trong organization | SCM integration hoặc provider chuyên dụng | Tác vụ đồng bộ do Backstage service thực hiện |
| Người dùng chọn repository trong Repository Picker | `ScmAuthApi` và auth provider | Danh sách repository có thể phụ thuộc quyền của người dùng |
| Scaffolder tạo repository bằng integration account | SCM integration credential | Tác vụ tạo được thực hiện bằng danh tính service |
| Scaffolder tạo/publish thay mặt người dùng | User-delegated credential nếu action hỗ trợ | Quyền thao tác gắn với tài khoản người dùng |
| Người dùng đăng nhập vào Backstage | Auth provider + sign-in resolver | Cần tạo Backstage identity |

Không phải mọi action Scaffolder đều tự động dùng cùng một nguồn credential. Một số action dùng integration credentials; một số luồng dùng token được cấp qua `ScmAuthApi`; một số plugin có thể hỗ trợ nhiều cách. Hãy đọc yêu cầu credential của action cụ thể.

## 6. Đặt hai cấu hình cạnh nhau để không nhầm

Một ứng dụng có thể có cả hai block:

~~~yaml
# Credential backend để đọc/ghi dữ liệu SCM
integrations:
  github:
    - host: github.com
      token: ${GITHUB_INTEGRATION_TOKEN}

# OAuth provider để xác thực người dùng
auth:
  environment: production
  providers:
    github:
      production:
        clientId: ${AUTH_GITHUB_CLIENT_ID}
        clientSecret: ${AUTH_GITHUB_CLIENT_SECRET}
        signIn:
          resolvers:
            - resolver: userIdMatchingUserEntityAnnotation
~~~

Hai nhóm biến môi trường được đặt tên khác nhau có chủ đích:

- `GITHUB_INTEGRATION_TOKEN` đại diện credential mà backend dùng để truy cập GitHub theo cấu hình integration.
- `AUTH_GITHUB_CLIENT_ID` và `AUTH_GITHUB_CLIENT_SECRET` định danh OAuth client dùng trong auth flow.

Trong production, hãy cấp các secret này qua secret manager hoặc hệ thống quản lý secret của nền tảng triển khai. Không commit giá trị thật vào Git, không đưa token backend vào frontend config và không in chúng ra log.

### 6.1. Dùng GitHub App cho integration

GitHub App integration có thể được cấu hình riêng với App ID, Client ID, Client Secret, private key và các thông tin liên quan. Backstage dùng thông tin đó để lấy installation token phù hợp. Cấu hình App integration không thay thế sign-in resolver.

Một GitHub App cũng có thể được dùng trong cấu hình auth provider theo hướng dẫn của GitHub provider, nhưng phải phân biệt:

- App callback và OAuth flow phục vụ người dùng đăng nhập.
- App installation và repository permissions phục vụ backend integration.

Các quyền, callback URL và vòng đời token của hai luồng có mục đích khác nhau. Đừng sao chép một block cấu hình rồi giả định nó tự đáp ứng cả hai.

## 7. Ma trận chọn đúng credential theo tác vụ

| Tác vụ | `integrations.*` | `auth.providers.*` | `ScmAuthApi` |
| --- | --- | --- | --- |
| Đọc repository private trong backend | Thường cần | Không tự thay thế integration | Không nhất thiết |
| Đăng nhập portal bằng GitHub | Không | Cần | Không |
| Tạo Backstage User identity | Không | Cần provider + resolver | Không |
| Đọc repository theo quyền của người dùng trong UI | Có thể không đủ | Cần provider hỗ trợ delegation | Thường là lớp API dùng để lấy credential |
| Catalog import chọn repository | Backend integration cho đọc/import; UI có thể cần user delegation | Có thể cần provider delegation | Có thể được plugin sử dụng |
| Publish template bằng service credential | Thường cần | Không nhất thiết | Không nhất thiết |
| Publish template thay mặt người dùng | Tùy action | Cần provider hỗ trợ access delegation | Có thể được dùng |

Đây là ma trận định hướng, không phải hợp đồng cứng cho mọi plugin. Cần kiểm tra action, provider và phiên bản cụ thể.

## 8. Quy trình cấu hình tích hợp SCM và đăng nhập

### Bước 1 — Liệt kê tác vụ SCM

Viết rõ portal cần làm gì: đọc metadata, tìm repository, hiển thị branch/pull request, tạo repository, đẩy mã nguồn, tạo pull request hay đọc trạng thái CI. Tác vụ nào chạy nền, tác vụ nào cần quyền người dùng?

### Bước 2 — Chọn SCM integration

Khai báo host và thông tin endpoint cho GitHub/GitLab/Bitbucket/Azure DevOps trong `integrations.*`. Chọn PAT, GitHub App hoặc cơ chế credential được provider hỗ trợ. Xác định phạm vi organization/repository và permission tối thiểu.

### Bước 3 — Cấu hình auth provider

Chọn IdP hoặc provider dùng để xác thực người dùng. Khai báo `auth.providers.<provider>.<environment>`, callback URL và client credential theo tài liệu provider. Nếu dùng provider cho sign-in, cấu hình sign-in resolver để ánh xạ identity ngoài thành User identity trong Backstage.

### Bước 4 — Cấu hình user-delegated SCM access nếu cần

Nếu Repository Picker hoặc plugin cần truy cập SCM theo quyền người dùng, kiểm tra `ScmAuthApi` và provider API tương ứng. Đảm bảo frontend có provider API, auth backend đã đăng ký provider và scope đủ cho tác vụ.

### Bước 5 — Kiểm tra cấu hình và quyền

- Chạy `yarn backstage-cli config:check --strict`.
- Xác nhận host trong URL khớp cấu hình integration.
- Kiểm tra quyền đọc/ghi thực tế trên repository thử nghiệm.
- Kiểm tra OAuth callback, scope và resolver.
- Kiểm tra user được ánh xạ tới đúng Catalog entity và ownership claims.
- Thử tác vụ bằng tài khoản người dùng có quyền thấp nhất cần thiết.

### Bước 6 — Vận hành và xoay vòng credential

Theo dõi hạn PAT, GitHub App key, OAuth client secret và quyền cài đặt. Có người chịu trách nhiệm, quy trình thay thế secret, kiểm tra sau xoay vòng và thu hồi credential cũ. Không để token tồn tại vô thời hạn hoặc dùng chung một token cá nhân của nhân viên đã nghỉ việc.

## 9. Ví dụ end-to-end: đọc Catalog metadata và cho người dùng đăng nhập

Giả sử công ty Acme có GitHub Enterprise tại `ghe.acme.example`. Portal cần:

1. Đọc `catalog-info.yaml` từ repository private.
2. Cho kỹ sư đăng nhập bằng GitHub Enterprise.
3. Khi tạo dự án, cho phép chọn repository mà kỹ sư có quyền truy cập.

### 9.1. SCM integration cho backend

~~~yaml
integrations:
  github:
    - host: ghe.acme.example
      apiBaseUrl: https://ghe.acme.example/api/v3
      rawBaseUrl: https://ghe.acme.example/raw
      token: ${GHE_BACKSTAGE_READ_TOKEN}
~~~

Credential này được cấp quyền đọc repository cần import. Nếu Scaffolder cần ghi bằng service identity, hãy dùng credential/installation có quyền ghi được giới hạn riêng theo nhu cầu.

### 9.2. Auth provider cho đăng nhập

~~~yaml
auth:
  environment: production
  providers:
    github:
      production:
        enterpriseInstanceUrl: https://ghe.acme.example
        clientId: ${GHE_OAUTH_CLIENT_ID}
        clientSecret: ${GHE_OAUTH_CLIENT_SECRET}
        signIn:
          resolvers:
            - resolver: userIdMatchingUserEntityAnnotation
~~~

Callback URL trong cấu hình ứng dụng OAuth/GitHub App phải trỏ tới auth backend tương ứng. Cấu hình resolver cần khớp annotation định danh GitHub user trên User entity trong Catalog. Tên trường và resolver cụ thể phải được đối chiếu với tài liệu GitHub provider đang dùng.

### 9.3. User-delegated repository selection

Repository Picker cần credential của người dùng hiện tại. Frontend cần `ScmAuthApi` được cấu hình với GitHub Enterprise auth API tương ứng với host `ghe.acme.example`. Auth backend cần provider phù hợp và scope đủ để đọc danh sách repository mà người dùng được phép xem.

Nếu chỉ cấu hình `integrations.github.token`, Repository Picker không tự động biết tài khoản người dùng nào đang chọn repository. Nếu chỉ cấu hình OAuth sign-in, backend Catalog URL reader cũng không tự động có quyền đọc mọi repository private. Cần cấu hình đúng cả luồng mà tác vụ thực tế sử dụng.

## 10. Chẩn đoán lỗi theo triệu chứng

| Triệu chứng | Lớp cần kiểm tra trước | Câu hỏi điều tra |
| --- | --- | --- |
| Catalog không đọc được file từ repository private | `integrations.*` | Host có khớp URL? Token/App có quyền đọc repo? URL raw/API đúng? |
| Catalog discovery không tìm thấy repository | Integration/discovery provider | Token có quyền organization? Provider có lọc org/repo? Host mapping đúng? |
| Người dùng không đăng nhập được | `auth.providers.*` và auth backend | Callback, client ID/secret, provider module và `signIn` config có đúng? |
| Đăng nhập thành công nhưng không resolve identity | Sign-in resolver và Catalog User | User entity có tồn tại? Annotation/user ID có khớp? Resolver có dùng đúng thuộc tính? |
| Repository Picker không liệt kê repo | `ScmAuthApi` và user delegation | Frontend API factory/provider có host phù hợp? OAuth scope có đủ? |
| Scaffolder tạo repository thất bại | Credential của action cụ thể | Action dùng integration token hay user token? Có quyền tạo repo/branch/workflow? |
| Đọc được repo public nhưng không đọc được repo private | Integration credential | Token có được gắn đúng host? Permission có bao phủ repository? |
| GitHub API rate limit hoặc 403 | Token/App permissions | Token hết hạn? App đã được cài vào org/repo? Permission và quota có phù hợp? |
| GitHub Enterprise không kết nối được | Host/API/raw URL | `host`, `apiBaseUrl`, `rawBaseUrl`, TLS và DNS có đúng? |

Không nên sửa `auth.providers` khi lỗi thực tế là backend không có quyền đọc repository. Tương tự, tăng quyền cho integration token không sửa được lỗi callback hoặc resolver của đăng nhập.

## 11. Bảo mật và quản trị credential

SCM integration credential có thể có quyền đọc hoặc ghi nhiều repository. Nếu bị lộ, tác động có thể lớn hơn một tài khoản người dùng thông thường. Auth client secret cũng là bí mật quan trọng vì có thể ảnh hưởng tới OAuth flow.

Các nguyên tắc nên áp dụng:

1. **Tách credential theo mục đích:** đọc Catalog, publish template và đăng nhập không nhất thiết dùng cùng một secret.
2. **Least privilege:** chỉ cấp quyền cho organization/repository và thao tác cần thiết.
3. **Dùng GitHub App khi phù hợp:** ưu tiên installation và permission theo repository cho backend automation.
4. **Lưu secret ngoài repository:** dùng secret manager, môi trường triển khai hoặc file mount được bảo vệ.
5. **Không đưa secret ra frontend:** frontend chỉ nhận cấu hình được đánh dấu frontend-visible; không công khai PAT, private key hoặc client secret.
6. **Xoay vòng và thu hồi:** đặt lịch hết hạn, giám sát credential sắp hết hạn và thu hồi ngay credential bị lộ.
7. **Kiểm tra resolver cẩn thận:** resolver là một phần của quyết định ai được phép đăng nhập và họ mang identity/ownership nào.
8. **Tránh nhiều resolver không cần thiết:** cấu hình nhiều resolver cho cùng provider có thể làm tăng nguy cơ ánh xạ sai tài khoản hoặc account hijacking.
9. **Không nhầm authentication với authorization:** đăng nhập thành công không tự động cấp quyền publish, deploy hay đọc mọi repository.

Backstage Auth bảo vệ các API và identity theo cấu hình của backend. Quyền thực tế tới SCM vẫn do provider SCM quyết định dựa trên credential, installation và permission tương ứng.

## 12. Các nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
| --- | --- |
| `integrations.github.token` là token đăng nhập GitHub của người dùng | Đây là credential của backend integration |
| Có `auth.providers.github` là portal tự động cho phép GitHub sign-in | Muốn sign-in phải cấu hình frontend sign-in page và sign-in resolver |
| OAuth login thành công thì Catalog backend đọc được mọi repo private | Backend cần integration credential hoặc cơ chế credential được action hỗ trợ |
| Backstage identity token có thể dùng trực tiếp gọi GitHub API | Đây là token nhận diện người dùng trong Backstage, không phải SCM access token |
| `ScmAuthApi` và `ScmIntegrationsApi` là một API | Một API lấy credential theo SCM resource; API còn lại cung cấp thông tin tích hợp/host và cấu hình provider |
| Tất cả Scaffolder action đều dùng cùng một token | Nguồn credential phụ thuộc action và cách cấu hình |
| Dùng chung một PAT cho mọi plugin sẽ dễ vận hành hơn | Làm tăng blast radius và khó truy vết quyền |
| Có User entity trong Catalog nghĩa là người đó có quyền GitHub | Catalog identity và SCM permission là hai hệ thống quyền khác nhau |
| Đổi OAuth client secret sẽ tự đổi token integration | Hai luồng có vòng đời credential khác nhau; phải xoay đúng secret |

## 13. Bài tập thực hành

### Bài tập A — Phân loại credential

Một Backstage portal có các biến:

~~~text
GITHUB_INTEGRATION_TOKEN
AUTH_GITHUB_CLIENT_ID
AUTH_GITHUB_CLIENT_SECRET
GHE_APP_PRIVATE_KEY
~~~

Yêu cầu:

1. Phân loại biến nào thuộc SCM integration, biến nào thuộc OAuth/auth provider.
2. Giải thích vì sao GitHub App private key không phải Backstage user identity token.
3. Nêu biến nào có thể được dùng để lấy repository content từ backend.
4. Nêu vì sao không nên đưa bất kỳ token/private key nào vào frontend bundle.

### Bài tập B — Chẩn đoán lỗi Catalog import

Người dùng đăng nhập Backstage bằng Azure AD. Họ mở Catalog Import, nhập URL một GitHub private repository nhưng không tải được `catalog-info.yaml`.

Yêu cầu:

1. Vì sao không nên bắt đầu bằng cách thay đổi Azure AD sign-in resolver?
2. Kiểm tra `integrations.github` những trường nào?
3. Nếu UI cần duyệt repository theo quyền của người dùng, cần kiểm tra thêm API nào?
4. Phân biệt credential dùng để backend đọc URL với credential mà Repository Picker yêu cầu.

### Bài tập C — Thiết kế sign-in resolver

Tổ chức dùng GitHub Enterprise để đăng nhập. Catalog có User entity và annotation chứa GitHub user ID.

Yêu cầu:

1. Mô tả OAuth callback và vai trò của auth backend.
2. Chọn resolver phù hợp dựa trên immutable user ID.
3. Giải thích Backstage identity token chứa thông tin gì.
4. Nêu rủi ro nếu chỉ ghép email chưa xác minh để tìm User entity.

### Bài tập D — Phân quyền publish template

Software Template tạo repository và workflow. Nhóm nền tảng cân nhắc dùng integration PAT hoặc token người dùng.

Yêu cầu:

1. Xác định action nào cần quyền đọc, quyền tạo repository và quyền ghi workflow.
2. So sánh service credential với user-delegated credential.
3. Đề xuất cách dùng GitHub App và giới hạn repository installation.
4. Nêu cách xoay vòng credential mà không làm gián đoạn các template đang hoạt động.

## 14. Ghi nhớ

`integrations.*` mô tả cách Backstage kết nối với SCM để đọc hoặc xuất bản dữ liệu; `auth.providers.*` mô tả cách Backstage thực hiện OAuth/OIDC với một nhà cung cấp danh tính hoặc xin quyền truy cập bên thứ ba. Khi dùng provider cho đăng nhập, cần cấu hình sign-in resolver để tạo Backstage user identity. Khi plugin cần credential SCM theo quyền người dùng, `ScmAuthApi` là lớp trừu tượng hóa phù hợp.

Trước khi xử lý lỗi, hãy xác định **tác vụ đang thất bại, credential đại diện cho ai và thành phần nào tiêu thụ credential đó**. Phân tách đúng các luồng giúp Catalog đọc repository ổn định, Software Templates publish an toàn và người dùng đăng nhập với identity/ownership chính xác.

## Tài liệu chính thức để đối chiếu

- [Integrations Overview](https://backstage.io/docs/integrations/)
- [GitHub Locations and Integration Configuration](https://backstage.io/docs/integrations/github/locations/)
- [GitHub Apps](https://backstage.io/docs/integrations/github/github-apps/)
- [Authentication in Backstage](https://backstage.io/docs/auth/)
- [GitHub Authentication Provider](https://backstage.io/docs/auth/github/provider/)
- [Sign-in Identities and Resolvers](https://backstage.io/docs/auth/identity-resolver/)
- [ScmAuthApi API Reference](https://backstage.io/api/stable/interfaces/_backstage_integration-react.ScmAuthApi.html)
