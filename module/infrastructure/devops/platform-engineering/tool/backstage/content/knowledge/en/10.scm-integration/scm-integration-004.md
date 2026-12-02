# Lựa chọn token hoặc ứng dụng tích hợp với phạm vi quyền phù hợp

## 1. Mục tiêu bài học

Trong module **DEVOPS_BACKSTAGE**, Backstage kết hợp **Software Catalog**, metadata sở hữu, **Software Templates** và **TechDocs** thành trải nghiệm tự phục vụ cho lập trình viên. Để portal đọc repository, khám phá entity, hiển thị thông tin SCM hoặc tạo repository mới từ Software Templates, backend cần xác thực với hệ thống quản lý mã nguồn (SCM) như GitHub, GitLab hoặc Bitbucket.

Credential dùng cho SCM có thể là access token hoặc thông tin của một ứng dụng tích hợp. Chọn sai loại credential hoặc cấp quyền quá rộng có thể làm lộ mã nguồn, cho phép tạo/sửa repository ngoài phạm vi hoặc khiến portal ngừng hoạt động khi nhân viên sở hữu token rời tổ chức.

Bài học tập trung vào câu hỏi: **Nên dùng token hay ứng dụng tích hợp, và cấp quyền tối thiểu nào cho từng tác vụ?**

Sau bài này, người học có thể:

- Phân biệt Personal Access Token (PAT), token dự án/nhóm và GitHub App.
- Phân biệt SCM integration dùng cho backend với OAuth provider dùng để người dùng đăng nhập Backstage.
- Chọn credential dựa trên tác vụ đọc Catalog, khám phá tổ chức, tạo repository và publish code.
- Cấp quyền theo nguyên tắc least privilege, lưu secret an toàn và quản lý vòng đời credential.
- Cấu hình SCM integration ở mức minh họa và kiểm tra credential hoạt động đúng phạm vi.

## 2. Trước tiên: Backstage cần truy cập SCM để làm gì?

Không phải mọi tính năng đều cần cùng một quyền. Hãy xác định use case trước khi tạo token hoặc ứng dụng:

| Use case | Hành động của Backstage | Quyền thường cần |
| --- | --- | --- |
| Đọc `catalog-info.yaml` | Đọc file trong repository | Read repository contents/metadata |
| Catalog discovery | Liệt kê repository, đọc descriptor của nhiều dự án | Read contents và quyền đọc danh sách tổ chức/repository nếu provider yêu cầu |
| Hiển thị thông tin SCM | Đọc metadata repository, commit, pull request hoặc branch | Read-only quyền tương ứng với endpoint được plugin gọi |
| Software Templates | Tạo repository, ghi file và khởi tạo project | Repository creation, contents write và các quyền bổ sung theo template |
| Tạo pull request | Tạo branch/commit và pull request | Contents write, pull requests write |
| Tạo GitHub Actions workflow | Ghi file trong `.github/workflows/` | Workflows write ngoài quyền contents phù hợp |
| Đồng bộ User/Group | Đọc danh sách thành viên và team | Quyền đọc organization members/team theo provider |
| Người dùng đăng nhập bằng SCM | Xác thực người dùng và ánh xạ danh tính | OAuth/OIDC provider và cấu hình sign-in resolver |

Một token có quyền tạo repository không cần thiết cho tác vụ chỉ đọc Catalog. Ngược lại, token chỉ đọc không thể thực hiện bước publish của Software Templates. Tách use case giúp tránh cấp một credential quản trị cho mọi chức năng.

## 3. Phân biệt SCM integration và đăng nhập Backstage

Đây là hai cấu hình thường bị nhầm lẫn:

### SCM integration: backend truy cập hệ thống mã nguồn

SCM integration được khai báo trong cấu hình `integrations` ở root `app-config.yaml`. Nó cung cấp thông tin host và credential để các backend plugin hoặc module truy cập GitHub/GitLab/Bitbucket.

Ví dụ, Catalog backend đọc file descriptor trong repository; Scaffolder backend tạo repository và đẩy nội dung template lên SCM.

### Authentication provider: người dùng đăng nhập portal

Authentication provider nằm trong cấu hình `auth.providers`. Nó dùng OAuth/OIDC hoặc phương thức xác thực tương ứng để người dùng đăng nhập Backstage. Sau đăng nhập, sign-in resolver ánh xạ danh tính bên ngoài tới User entity trong Catalog.

~~~mermaid
flowchart LR
  User["Developer"] -->|"OAuth / OIDC"| Auth["Backstage Auth Provider"]
  Auth --> Session["Backstage user session"]
  Backend["Backstage Backend"] -->|"SCM integration credential"| SCM["GitHub / GitLab"]
  Catalog["Catalog Backend"] --> Backend
  Scaffolder["Scaffolder Backend"] --> Backend
  Session -. "xác định người dùng" .-> Catalog
~~~

PAT hoặc GitHub App credential dành cho backend không tự động là cơ chế đăng nhập người dùng. Tương tự, việc người dùng đăng nhập thành công bằng GitHub OAuth không có nghĩa backend đã có quyền đọc mọi repository của tổ chức.

## 4. Các lựa chọn credential

### 4.1. Personal Access Token (PAT)

PAT là token được tạo gắn với một tài khoản người dùng. Backstage sử dụng token đó để gọi API hoặc truy cập nội dung repository trong phạm vi quyền được cấp.

**Ưu điểm:**

- Dễ tạo và phù hợp cho thử nghiệm hoặc tích hợp nhỏ.
- Dễ cấu hình trong Backstage qua biến môi trường.
- Có thể giới hạn repository và quyền nếu nhà cung cấp hỗ trợ fine-grained token.

**Hạn chế:**

- Credential gắn với vòng đời tài khoản người dùng; khi tài khoản bị khóa, đổi quyền hoặc token bị thu hồi, tích hợp có thể ngừng hoạt động.
- Token có thể mang quyền rộng hơn nhu cầu, đặc biệt với loại token cổ điển.
- Khó quản trị khi nhiều plugin hoặc môi trường dùng chung một token.
- Token có thời hạn hoặc chính sách rotation; hết hạn mà không được cập nhật sẽ làm ingestion/publishing lỗi.

PAT phù hợp cho development, thử nghiệm hoặc tác vụ giới hạn khi chưa cần một ứng dụng máy-máy riêng. Với môi trường production, cần cân nhắc token thuộc tài khoản dịch vụ được quản lý hoặc cơ chế ứng dụng tích hợp của SCM.

### 4.2. Fine-grained PAT

Một số SCM cung cấp token có thể giới hạn theo:

- Chủ sở hữu hoặc tổ chức.
- Repository cụ thể được phép truy cập.
- Nhóm quyền đọc/ghi cho từng tài nguyên.
- Thời hạn hết hiệu lực.

Với GitHub, fine-grained PAT có thể giới hạn resource owner, repository được chọn và repository permissions như Contents hoặc Metadata. Đây thường là lựa chọn hẹp hơn classic PAT khi endpoint và plugin Backstage hỗ trợ.

Tuy vậy, không phải mọi API hoặc plugin đều hỗ trợ đầy đủ fine-grained PAT; một số thao tác organization hoặc endpoint đặc thù có thể yêu cầu quyền khác. Phải kiểm tra endpoint thực tế và tài liệu tích hợp của phiên bản đang dùng.

### 4.3. Classic PAT

Classic PAT thường cấp quyền thông qua các scope rộng như `repo`, `read:org`, `read:user`, `user:email` hoặc `workflow` trên GitHub. Scope `repo` có thể cho phép truy cập nhiều repository riêng tư mà tài khoản có quyền, nên cần thận trọng khi dùng cho một backend portal.

Chỉ dùng classic PAT khi cần tương thích với chức năng chưa hỗ trợ fine-grained token hoặc khi tài liệu nhà cung cấp yêu cầu. Ghi rõ lý do, chủ sở hữu, phạm vi repository, thời hạn và kế hoạch thay thế.

### 4.4. Project/Group access token

GitLab cung cấp access token gắn với project hoặc group (tùy loại token và cấu hình instance). Đây có thể là lựa chọn phù hợp hơn token cá nhân cho automation:

- **Project access token:** giới hạn vào project cụ thể và role/scope được cấp.
- **Group access token:** dùng cho các project thuộc group; phạm vi rộng hơn project token.
- **Personal access token:** gắn với người dùng; cần quản lý vòng đời tài khoản và quyền cá nhân.

Chọn phạm vi nhỏ nhất đủ cho tác vụ. Token group không phải lúc nào cũng an toàn hơn project token; nếu portal chỉ cần đọc một repository, token ở phạm vi project thường dễ giới hạn hơn.

### 4.5. Ứng dụng tích hợp: GitHub App và ứng dụng tương đương

GitHub App là ứng dụng có danh tính riêng, được cài đặt vào tổ chức hoặc repository. Backstage có thể dùng thông tin ứng dụng để tạo installation access token khi cần gọi GitHub API.

Thông tin cấu hình thường gồm:

- App ID.
- Client ID và client secret (nếu luồng tích hợp cần).
- Private key để ký JWT/trao đổi token.
- Webhook secret nếu xử lý webhook.
- Installation và phạm vi repository/organization được cài đặt.

**Ưu điểm:**

- Có danh tính máy-máy, không phụ thuộc tài khoản của một nhân viên.
- Có thể giới hạn quyền theo loại tài nguyên và repository được cài đặt.
- Installation token có vòng đời ngắn và được cấp lại khi cần.
- Có thể tách ứng dụng đọc Catalog và ứng dụng publish nếu tổ chức muốn cô lập quyền.
- GitHub App thường có rate limit và mô hình quyền phù hợp cho tích hợp tổ chức hơn việc chia sẻ một PAT cá nhân.

**Hạn chế và lưu ý:**

- Cần tạo, cài đặt và quản trị ứng dụng trong tổ chức SCM.
- Phải xin phê duyệt quyền khi thay đổi permission của app theo quy trình nhà cung cấp.
- Cần bảo vệ private key và secret như credential cấp cao.
- Cấu hình Backstage và plugin phải hỗ trợ phương thức GitHub App tương ứng.
- Hướng dẫn GitHub App của Backstage tập trung vào repository thuộc tổ chức; cần kiểm tra caveat nếu làm việc với repository cá nhân hoặc GitHub Enterprise.

Với GitLab, mô hình tương tự có thể dùng project/group access token hoặc ứng dụng OAuth/integration tùy chức năng. Không giả định các khái niệm quyền và cách cấp token giữa GitHub và GitLab là giống nhau.

## 5. So sánh để lựa chọn

| Tiêu chí | PAT cá nhân | Fine-grained PAT / Project token | GitHub App / App integration |
| --- | --- | --- | --- |
| Danh tính | Người dùng | Người dùng hoặc project/group tùy SCM | Ứng dụng |
| Phạm vi | Có thể rộng tùy loại token | Có thể giới hạn repository/project và permission | Cài đặt theo organization/repository và permission |
| Vòng đời | Theo thời hạn/thu hồi của token và tài khoản | Theo token policy | App tồn tại lâu dài; installation token được cấp theo phiên |
| Quản trị | Đơn giản lúc đầu, khó mở rộng nếu dùng nhiều nơi | Dễ giới hạn hơn | Cần quy trình tạo/cài đặt/phê duyệt app |
| Phù hợp | Thử nghiệm, tác vụ nhỏ, giới hạn | Automation có phạm vi rõ | Tích hợp production cấp tổ chức |
| Rủi ro chính | Gắn với người dùng, scope rộng, token bị lộ | Scope hoặc phạm vi repository chọn quá rộng | Private key/app permissions/installation quản lý không chặt |

**Gợi ý lựa chọn:**

- Development cá nhân: dùng token giới hạn, lưu cục bộ và không commit.
- Catalog chỉ đọc trong một vài repository: ưu tiên GitHub App read-only hoặc fine-grained token được giới hạn repository nếu plugin hỗ trợ.
- Discovery nhiều repository và đồng bộ organization: ưu tiên app/integration có quyền đọc organization phù hợp.
- Software Templates tạo repository và pull request: dùng app/service identity có quyền ghi đúng các thao tác template thực sự cần.
- Production với nhiều team: tách credential theo môi trường và mục đích; tránh một PAT quản trị dùng cho mọi plugin.

## 6. Xác định quyền tối thiểu theo use case

Quyền phải được suy ra từ hành động cụ thể mà Backstage thực hiện. Bảng dưới đây là định hướng; tên quyền, scope và yêu cầu chính xác phụ thuộc SCM, plugin, endpoint và phiên bản.

### 6.1. GitHub

| Use case | GitHub App permissions thường cần | PAT scope/permission có thể cần |
| --- | --- | --- |
| Đọc descriptor trong repository | Repository Contents: Read; Metadata: Read | Fine-grained: Contents Read, Metadata Read trên repo được chọn; classic: `repo` |
| Khám phá repository của tổ chức | Contents: Read; Metadata: Read; thêm quyền organization phù hợp | Có thể cần `repo`, `read:org`, `read:user`, `user:email` tùy provider |
| Đồng bộ team/member | Organization Members: Read | `read:org`, `read:user`, `user:email` tùy tính năng |
| Tạo repository từ template | Repository creation permission hoặc quyền tương ứng được endpoint yêu cầu; Contents: Read/Write | Fine-grained quyền tạo repository/Contents; classic thường cần `repo` |
| Ghi file và tạo pull request | Contents: Read/Write; Pull requests: Read/Write | Quyền repository write phù hợp; classic `repo` |
| Ghi workflow vào `.github/workflows` | Workflows: Read/Write ngoài Contents | Classic PAT cần `workflow` cùng scope repository phù hợp |
| Quản lý Issues/Secrets/Variables/Environments | Chỉ thêm quyền tương ứng nếu template thực sự thao tác | Chỉ thêm scope/permission cần thiết cho endpoint được gọi |

Đối với GitHub App, quyền repository và organization được chọn ở phần cấu hình app. Nếu chỉ tạo repository, ưu tiên quyền **Repository creation** khi endpoint và flow hỗ trợ thay vì cấp Administration rộng hơn không cần thiết. Tài liệu Backstage về GitHub Apps mô tả một số quyền mặc định và quyền bổ sung theo use case; hãy đối chiếu plugin đang dùng.

### 6.2. GitLab

GitLab có các scope như:

- `read_api`: đọc API trong phạm vi token.
- `read_repository`: đọc repository.
- `write_repository`: đọc/ghi repository qua Git-over-HTTP.
- `api`: quyền API rộng hơn, cần cân nhắc kỹ.

Tài liệu Backstage GitLab Locations hiện mô tả token integration cần ít nhất `api`, `read_repository` và `write_repository` cho cấu hình/consumer được tài liệu đó hướng dẫn. Điều này có thể rộng hơn nhu cầu của một tác vụ đọc đơn thuần. Hãy xác định plugin/endpoint cụ thể, kiểm tra token type và scopes được hỗ trợ trên phiên bản Backstage/instance GitLab của bạn; không tự bỏ scope bắt buộc rồi giả định tích hợp vẫn hoạt động.

### 6.3. Nguyên tắc không cấp quyền theo suy đoán

Không cấp quyền chỉ vì “có thể cần sau này”. Hãy:

1. Liệt kê API/operation mà plugin hoặc template thực sự gọi.
2. Đối chiếu quyền tối thiểu từ tài liệu endpoint và plugin.
3. Tạo credential trong phạm vi nhỏ.
4. Kiểm tra thao tác đọc/ghi cần thiết.
5. Chỉ mở rộng quyền khi log/API response chứng minh thiếu permission.
6. Ghi lại lý do, người phê duyệt và ngày đánh giá lại.

## 7. Ví dụ cấu hình Backstage

### 7.1. GitHub integration với token

Ví dụ cấu hình root `app-config.yaml`:

~~~yaml
integrations:
  github:
    - host: github.com
      token: ${GITHUB_READ_TOKEN}
    - host: ghe.example.net
      apiBaseUrl: https://ghe.example.net/api/v3
      rawBaseUrl: https://ghe.example.net/raw
      token: ${GHE_READ_TOKEN}
~~~

Backstage dùng cấu hình này để truy cập GitHub hoặc GitHub Enterprise. Với public GitHub, một số provider có thể đọc nội dung public mà không cần token; thêm token giúp có quota/quyền đọc theo cấu hình. Với GitHub Enterprise, cần đặt đúng API/raw base URL theo instance.

### 7.2. GitHub integration với GitHub App

Ví dụ cấu hình:

~~~yaml
integrations:
  github:
    - host: github.com
      apps:
        - appId: ${GITHUB_APP_ID}
          clientId: ${GITHUB_APP_CLIENT_ID}
          clientSecret: ${GITHUB_APP_CLIENT_SECRET}
          privateKey: ${GITHUB_APP_PRIVATE_KEY}
~~~

Các biến môi trường phải được cấp từ secret manager hoặc cơ chế secret của runtime. Không lưu file credentials có private key trong Git. App cần được cài vào organization/repository và có permission tương ứng; chỉ tạo app chưa có nghĩa app đã được cài hoặc được cấp quyền trên repository.

### 7.3. GitLab integration với token

~~~yaml
integrations:
  gitlab:
    - host: gitlab.com
      token: ${GITLAB_READ_TOKEN}
    - host: gitlab.example.net
      apiBaseUrl: https://gitlab.example.net/api/v4
      token: ${GITLAB_INTERNAL_TOKEN}
~~~

Với GitLab self-managed, kiểm tra đúng hostname, API base URL và base URL của instance nếu plugin cần. Token phải có scope và role phù hợp với loại access token đã chọn.

### 7.4. Authentication provider là cấu hình riêng

Ví dụ cấu hình GitHub sign-in (chỉ minh họa cấu trúc, không phải SCM backend integration):

~~~yaml
auth:
  environment: production
  providers:
    github:
      production:
        clientId: ${AUTH_GITHUB_CLIENT_ID}
        clientSecret: ${AUTH_GITHUB_CLIENT_SECRET}
~~~

OAuth app/GitHub App cho sign-in có callback URL và resolver riêng. Không copy PAT backend vào `auth.providers`; không dùng OAuth client secret thay thế token đọc repository của backend.

## 8. Tách credential theo chức năng và môi trường

Một cấu trúc quản lý credential có thể như sau:

| Credential | Chủ đích | Quyền | Consumer |
| --- | --- | --- | --- |
| `GITHUB_CATALOG_READ` | Đọc descriptor và metadata | Read-only | Catalog backend/provider |
| `GITHUB_ORG_READ` | Đọc team/member | Organization read | GitHub Org provider |
| `GITHUB_SCAFFOLDER_WRITE` | Tạo repository và publish source | Write đúng thao tác template | Scaffolder backend |
| `AUTH_GITHUB_CLIENT_SECRET` | Đăng nhập người dùng | OAuth client credential | Auth backend |
| `GITLAB_CATALOG_READ` | Đọc source GitLab | Read-only nếu integration hỗ trợ | Catalog backend |

Các tên trên chỉ là tên biến môi trường gợi ý. Trong production, có thể dùng GitHub App riêng cho từng nhóm tác vụ thay vì nhiều PAT. Nếu một app chứa cả quyền read và write, hãy giới hạn installation repository và review quyền từng plugin.

Tách credential giúp:

- Thu hồi quyền publish mà không làm dừng Catalog read-only.
- Rotation một token mà không phải thay đổi tất cả plugin.
- Xác định credential nào gây lỗi khi integration bị từ chối.
- Kiểm toán ai/ứng dụng nào đã truy cập hoặc thay đổi repository.
- Giới hạn tác động khi secret bị lộ.

Không nhất thiết phải tạo một token cho mỗi plugin nếu nhà cung cấp và kiến trúc hỗ trợ một app có quyền được giới hạn tốt. Mục tiêu là **tách theo ranh giới quyền và rủi ro**, không tạo quá nhiều secret khó quản trị.

## 9. Lưu trữ, rotation và thu hồi secret

### 9.1. Lưu secret an toàn

- Dùng secret manager, Kubernetes Secret được mã hóa/quản lý đúng cách hoặc secret store của nền tảng triển khai.
- Dùng biến môi trường để tham chiếu secret trong cấu hình Backstage.
- Giới hạn ai có quyền đọc secret trong CI/CD và runtime.
- Không commit token, private key, client secret hoặc file credential vào repository.
- Không in secret vào log, error message, trace hoặc artifact build.
- Tách secret development, staging và production.

Ví dụ `.env.example` chỉ ghi tên biến, không ghi giá trị:

~~~dotenv
GITHUB_READ_TOKEN=
GITHUB_APP_ID=
GITHUB_APP_CLIENT_ID=
GITHUB_APP_CLIENT_SECRET=
GITHUB_APP_PRIVATE_KEY=
AUTH_GITHUB_CLIENT_ID=
AUTH_GITHUB_CLIENT_SECRET=
~~~

File `.env` thật phải được ignore và không đưa vào Git. Với môi trường production, ưu tiên cấp biến từ secret manager thay vì sao chép file thủ công.

### 9.2. Rotation

Quy trình rotation nên có:

1. Tạo credential mới với quyền tương đương hoặc hẹp hơn.
2. Cập nhật secret trong secret manager.
3. Triển khai/reload backend theo cách hệ thống hỗ trợ.
4. Kiểm tra các tác vụ đọc, discovery và publish cần thiết.
5. Thu hồi credential cũ sau khi xác nhận không còn consumer dùng nó.
6. Cập nhật inventory, owner và thời điểm rotation tiếp theo.

Không thu hồi credential cũ trước khi biết mọi instance đã dùng credential mới, trừ khi cần ứng phó sự cố bảo mật.

### 9.3. Thu hồi khi lộ secret

Nếu token/private key bị commit hoặc lộ qua log:

- Thu hồi token hoặc rotate key ngay theo quy trình sự cố.
- Kiểm tra audit log của SCM để xác định hoạt động bất thường.
- Cập nhật secret ở mọi môi trường/consumer.
- Xử lý lịch sử Git và artifact theo chính sách tổ chức; xóa file ở commit mới không xóa secret khỏi lịch sử.
- Đánh giá quyền đã cấp và thu hẹp lại.

## 10. Kiểm tra credential và troubleshooting

Trước khi bật integration production, kiểm tra từng thao tác cần thiết bằng credential tương ứng:

| Kiểm tra | Kết quả mong đợi |
| --- | --- |
| Đọc repository được chọn | Backend đọc được file descriptor |
| Liệt kê organization/repository (nếu discovery dùng) | Chỉ thấy phạm vi được cấp |
| Đọc Group/member (nếu dùng Org provider) | Provider lấy được dữ liệu tổ chức cần thiết |
| Tạo repository (nếu template cần) | Chỉ tạo trong owner/organization đã cho phép |
| Ghi source và workflow | Ghi được đúng file cần thiết, không thao tác repo ngoài phạm vi |
| Tạo pull request | Chỉ tạo PR theo luồng template đã thiết kế |
| Token hết hạn/thu hồi | Hệ thống báo lỗi rõ, không làm lộ credential |

### Bảng lỗi thường gặp

| Lỗi | Nguyên nhân có thể | Hướng xử lý |
| --- | --- | --- |
| HTTP 401 Unauthorized | Token sai, hết hạn, bị thu hồi hoặc secret không được inject | Kiểm tra secret manager, thời hạn và credential đang được backend dùng |
| HTTP 403 Forbidden | Thiếu scope/permission, app chưa cài hoặc SSO chưa được authorize | Đối chiếu endpoint permissions và trạng thái installation/organization approval |
| HTTP 404 với repository private | Credential không có quyền hoặc URL/host sai | Kiểm tra repo access, base URL và quyền đọc |
| Rate limit | Token dùng chung quá nhiều hoặc provider quét quá rộng | Dùng app/credential phù hợp, cache, giảm tần suất discovery |
| Catalog không đọc được descriptor | SCM integration không khớp host hoặc credential không được dùng cho host đó | Kiểm tra host, apiBaseUrl/rawBaseUrl và config integration |
| Template tạo repo thất bại | Thiếu quyền tạo repository/contents/workflow/PR | Kiểm tra đúng action và permission tối thiểu cần thiết |
| GitHub App không thấy repository | App chưa được install vào organization/repo hoặc installation scope thiếu repo | Cài app và chọn đúng repository access |
| GitLab API trả lỗi scope | Token thiếu scope hoặc role không đủ | Kiểm tra token type, scope, membership và endpoint |
| Login hoạt động nhưng Catalog integration lỗi | Chỉ cấu hình auth provider, chưa cấu hình SCM integration | Thiết lập riêng `integrations` cho backend |

Không giải quyết lỗi 403 bằng cách cấp quyền Admin toàn tổ chức ngay lập tức. Xác định endpoint, permission được yêu cầu và consumer trước; chỉ mở rộng đúng quyền thiếu.

## 11. Quy trình lựa chọn credential cho DEVOPS_BACKSTAGE

Một quy trình triển khai có thể áp dụng:

1. **Liệt kê consumer:** Catalog, GitHub Org provider, Scaffolder, TechDocs publisher và các plugin SCM khác.
2. **Liệt kê operation:** đọc file, đọc metadata, list repository, đọc team, tạo repo, ghi file, tạo PR hoặc workflow.
3. **Chọn loại credential:** GitHub App cho tích hợp tổ chức dài hạn; fine-grained/project token cho tác vụ giới hạn nếu plugin hỗ trợ; PAT cá nhân chỉ dùng có kiểm soát.
4. **Xác định phạm vi:** chọn organization/repository, permission và thời hạn tối thiểu.
5. **Cấp và lưu secret:** secret manager/runtime injection; không commit.
6. **Kiểm tra:** chạy từng use case cần thiết với credential đã chọn.
7. **Theo dõi:** audit log, expiry, rate limit, lỗi 401/403 và quyền đã cấp.
8. **Review định kỳ:** thu hồi quyền không còn cần, rotate secret và cập nhật inventory.

~~~mermaid
flowchart TD
  UseCase["Xác định use case SCM"]
  Ops["Liệt kê API/operation"]
  Choose["Chọn token hoặc app"]
  Scope["Giới hạn repo, scope và permission"]
  Secret["Lưu credential trong secret manager"]
  Verify["Kiểm tra read/write theo tác vụ"]
  Monitor["Audit, expiry, rate limit"]
  Review["Review và rotation định kỳ"]
  UseCase --> Ops --> Choose --> Scope --> Secret --> Verify --> Monitor --> Review
  Review --> Scope
~~~

## 12. Bài tập thực hành

**Tình huống:** Developer Platform có ba nhu cầu:

- Catalog đọc `catalog-info.yaml` từ 200 repository trong GitHub organization.
- GitHub Org provider đồng bộ User và Group từ tổ chức.
- Software Templates tạo repository mới, ghi source code và file GitHub Actions workflow.

**Yêu cầu:**

1. Đề xuất credential cho từng use case: PAT, fine-grained PAT hay GitHub App.
2. Liệt kê permission tối thiểu cần kiểm tra cho đọc repository, đọc organization members, tạo repository, ghi contents, tạo PR và workflow.
3. Xác định phần quyền nào có thể dùng chung và phần nào nên tách riêng.
4. Viết cấu hình minh họa cho GitHub integration bằng biến môi trường.
5. Phân biệt cấu hình `integrations.github` với `auth.providers.github`.
6. Thiết kế nơi lưu secret, lịch rotation và người chịu trách nhiệm.
7. Mô tả cách xử lý khi GitHub App trả 403 do chưa được cài vào organization.
8. Nêu cách giảm quyền sau khi template không còn cần tạo workflow hoặc repository.

**Tiêu chí hoàn thành:** Mỗi credential có owner, use case, phạm vi repository/organization, permission, nơi lưu, thời hạn và quy trình thu hồi. Credential đọc Catalog không có quyền ghi; quyền publish chỉ được cấp cho tác vụ template cần thiết.

## 13. Checklist trước khi đưa SCM integration vào production

- [ ] Đã phân biệt SCM backend integration và authentication provider.
- [ ] Đã liệt kê mọi plugin/consumer và operation thực tế.
- [ ] Đã chọn token/app phù hợp với vòng đời và phạm vi tổ chức.
- [ ] Đã giới hạn repository/organization và permission.
- [ ] Đã kiểm tra endpoint cần thiết thay vì cấp quyền theo suy đoán.
- [ ] Đã tách quyền đọc Catalog, đọc organization và publish khi cần.
- [ ] GitHub App đã được cài vào đúng organization/repository.
- [ ] GitLab token có scope/role tương thích với provider và instance.
- [ ] Credential được lưu trong secret manager/runtime, không nằm trong Git.
- [ ] Có owner, expiration, rotation và revocation plan.
- [ ] Đã kiểm tra 401/403, rate limit, host/base URL và quyền truy cập.
- [ ] Có audit log và lịch review quyền định kỳ.

## 14. Ghi nhớ

Lựa chọn credential bắt đầu từ **tác vụ mà Backstage cần thực hiện**. Token có thể đơn giản nhưng thường gắn với người dùng hoặc mang scope rộng; fine-grained/project token giúp thu hẹp phạm vi nếu được hỗ trợ; ứng dụng tích hợp như GitHub App cung cấp danh tính máy-máy và permission theo repository/organization. Hãy tách SCM integration khỏi đăng nhập người dùng, cấp quyền tối thiểu, bảo vệ secret và quản lý rotation. Với DEVOPS_BACKSTAGE, cách làm này giúp Catalog đọc dữ liệu ổn định trong khi Software Templates chỉ có quyền ghi đúng những gì quy trình tự phục vụ yêu cầu.

## Tài liệu tham khảo

- [Backstage — Integrations](https://backstage.io/docs/integrations/)
- [Backstage — GitHub Locations](https://backstage.io/docs/integrations/github/locations/)
- [Backstage — GitHub Apps](https://backstage.io/docs/integrations/github/github-apps/)
- [Backstage — GitHub Organizational Data](https://backstage.io/docs/integrations/github/org/)
- [Backstage — GitLab Locations](https://backstage.io/docs/integrations/gitlab/locations/)
- [Backstage — GitHub Authentication Provider](https://backstage.io/docs/auth/github/provider/)
- [GitHub — Choosing permissions for a GitHub App](https://docs.github.com/en/apps/creating-github-apps/registering-a-github-app/choosing-permissions-for-a-github-app)
- [GitHub — Fine-grained personal access token permissions](https://docs.github.com/en/rest/authentication/permissions-required-for-fine-grained-personal-access-tokens)
- [GitLab — Access token scopes](https://docs.gitlab.com/security/tokens/access_token_scopes/)
