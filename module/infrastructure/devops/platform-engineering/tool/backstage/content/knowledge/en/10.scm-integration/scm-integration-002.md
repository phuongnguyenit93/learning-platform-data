# Cấu hình GitHub, GitLab, Bitbucket hoặc Azure DevOps theo provider được chọn

## 1. SCM integration trong Backstage là gì?

SCM (Source Code Management) integration kết nối Backstage với hệ thống quản lý mã nguồn như **GitHub, GitLab, Bitbucket hoặc Azure DevOps**. Integration cho phép các thành phần của Backstage nhận biết URL repository, đọc file metadata, lấy nội dung tài liệu, truy cập API của nhà cung cấp và thực hiện một số thao tác Git cần thiết cho quy trình phát triển phần mềm.

Trong module **DEVOPS_BACKSTAGE**, SCM là một phần nền tảng của developer portal. Software Catalog đọc `catalog-info.yaml` từ repository; Software Templates tạo mã nguồn và publish repository mới; TechDocs lấy tài liệu từ source repository; các plugin DevOps hiển thị liên kết và thông tin dự án. Khi tích hợp SCM đúng, người phát triển có thể thực hiện nhiều công việc từ portal mà vẫn dùng repository làm nguồn quản lý mã nguồn.

Backstage hỗ trợ nhiều provider, nhưng **mỗi provider có cấu hình và kiểu credential riêng**. Tổ chức có thể chọn một provider làm nền tảng chính hoặc cấu hình nhiều provider nếu hệ thống thực tế đang dùng song song. Không cần khai báo cả bốn chỉ để hoàn thành một portal.

Một integration thường được cấu hình ở root `app-config.yaml`:

```yaml
integrations:
  github:
    - host: github.com
      token: ${GITHUB_TOKEN}
```

Mỗi key dưới `integrations` là cấu hình cho một nhà cung cấp. Các plugin/core feature dùng cấu hình này thông qua các integration API chung của Backstage. Tham khảo [tổng quan SCM integrations](https://backstage.io/docs/integrations/).

## 2. Phân biệt SCM integration, đăng nhập và quyền của người dùng

Ba cơ chế thường bị nhầm lẫn:

| Cơ chế | Cấu hình/vị trí | Mục đích |
| --- | --- | --- |
| **SCM integration** | `integrations.github`, `integrations.gitlab`, `integrations.bitbucketCloud`, `integrations.bitbucketServer`, `integrations.azure` | Giúp Backstage nhận diện provider/host, đọc repository và thực hiện thao tác được hỗ trợ bằng credential của integration |
| **User authentication** | `auth.providers` và sign-in resolver ở auth backend | Xác thực người dùng đăng nhập vào Backstage và ánh xạ danh tính bên ngoài thành Backstage user |
| **Delegated SCM authentication** | `ScmAuthApi` / `ScmIntegrationsApi` ở frontend | Xin credential phù hợp để một thao tác SCM thực hiện thay mặt người dùng khi tính năng hỗ trợ |

Ví dụ, `integrations.github.token` có thể cho phép backend đọc một repository private. Điều đó không tự cấu hình nút đăng nhập bằng GitHub. Ngược lại, cấu hình GitHub OAuth cho đăng nhập cũng không mặc nhiên cấp cho backend quyền đọc mọi repository hoặc publish mã nguồn.

Backstage dùng `ScmAuthApi` để xác thực SCM theo resource đang truy cập. API này được dùng bởi những tính năng như Scaffolder và Catalog Import. New Frontend System đăng ký mặc định các provider GitHub, GitLab, Azure DevOps, Bitbucket Server và Bitbucket Cloud; ứng dụng frontend classic có thể cần đăng ký API factory tương ứng. Xem [Authentication in Backstage](https://backstage.io/docs/auth/) và tài liệu [ScmAuthApi](https://backstage.io/api/stable/interfaces/_backstage_integration-react.ScmAuthApi.html).

Khi cấu hình đăng nhập, provider phải có sign-in resolver phù hợp để ánh xạ external identity tới user entity của Backstage. Không coi token đọc repository là danh tính người dùng và không dùng một credential quản trị chung cho mọi người.

## 3. Chuẩn bị cấu hình và credential

Trước khi cấu hình provider, xác định:

1. Provider đang dùng là GitHub, GitLab, Bitbucket Cloud, Bitbucket Server/Data Center hay Azure DevOps Services/Server.
2. Host chính xác, ví dụ `github.com`, `gitlab.com`, `bitbucket.org`, `bitbucket.corp.example` hoặc `dev.azure.com`.
3. Backstage cần quyền gì: chỉ đọc Catalog metadata, đọc organization/user, tạo repository, push commit hay mở pull/merge request.
4. Credential sẽ được cấp từ secret manager, biến môi trường hoặc managed identity nào.
5. Những package/backend module nào cần cài để hỗ trợ discovery hoặc publish repository.

Credential nên có quyền tối thiểu theo đúng chức năng. Nếu portal chỉ cần đọc `catalog-info.yaml`, không cấp quyền quản trị organization hoặc xóa repository. Nếu Software Templates cần tạo repository và workflow, cấp thêm đúng quyền ghi mà action tương ứng yêu cầu.

Không ghi token, app password, client secret hoặc private key trực tiếp vào file YAML được commit. Dùng placeholder biến môi trường hoặc secret mechanism của nền tảng triển khai, ví dụ `${GITHUB_TOKEN}`. Chỉ backend runtime được đọc secret; không đưa credential vào React component, frontend bundle, template parameter hoặc log.

## 4. Cấu hình GitHub và GitHub Enterprise

### GitHub.com

Đối với GitHub.com, cấu hình phổ biến là:

```yaml
integrations:
  github:
    - host: github.com
      token: ${GITHUB_TOKEN}
```

Backstage tự thêm public GitHub provider khi khởi động để hỗ trợ truy cập ẩn danh. Chỉ cần khai báo `github.com` khi muốn cung cấp token hoặc tùy chỉnh cấu hình provider. Khi có token, integration sử dụng token cho các request API/raw tương ứng.

Scope của token phụ thuộc mục đích:

| Mục đích | Quyền/scopes cần xem xét |
| --- | --- |
| Đọc Component metadata từ repository private | `repo` đối với PAT theo hướng dẫn GitHub integration |
| Đọc dữ liệu organization | `read:org`, `read:user`, `user:email` theo tính năng sử dụng |
| Publish repository bằng Software Templates | `repo`; thêm `workflow` nếu template tạo GitHub Actions workflow |

Với GitHub organization, Backstage cũng hỗ trợ GitHub App. GitHub App có authorization model rõ hơn và rate limit cao hơn trong nhiều tình huống. Khi vận hành production ở quy mô lớn, hãy đánh giá GitHub App thay cho một PAT dùng chung lâu dài. Chi tiết scope và GitHub App được mô tả trong [GitHub Locations](https://backstage.io/docs/integrations/github/locations/) và [GitHub Apps](https://backstage.io/docs/integrations/github/github-apps/).

### GitHub Enterprise Server

Nếu dùng GitHub Enterprise, khai báo host và các endpoint tương ứng:

```yaml
integrations:
  github:
    - host: github.corp.example
      apiBaseUrl: https://github.corp.example/api/v3
      rawBaseUrl: https://github.corp.example/raw
      token: ${GITHUB_ENTERPRISE_TOKEN}
```

`host` là hostname được dùng để so khớp repository URL. `apiBaseUrl` trỏ tới API v3; `rawBaseUrl` trỏ tới endpoint tải nội dung raw. Với GitHub Enterprise, cần khai báo ít nhất một trong hai URL này; nếu dùng token thì API base URL được ưu tiên. Endpoint thực tế tùy cách cài GitHub Enterprise của tổ chức, nên xác minh với quản trị GitHub trước khi triển khai.

Có thể khai báo nhiều entry dưới `github` nếu portal kết nối nhiều GitHub Enterprise host. Mỗi host cần token và endpoint đúng với instance tương ứng.

## 5. Cấu hình GitLab.com và GitLab self-managed

GitLab integration hỗ trợ GitLab.com và GitLab tự quản lý. Cấu hình GitLab.com cơ bản:

```yaml
integrations:
  gitlab:
    - host: gitlab.com
      token: ${GITLAB_TOKEN}
```

Với GitLab self-managed, khai báo host và API URL:

```yaml
integrations:
  gitlab:
    - host: gitlab.corp.example
      baseUrl: https://gitlab.corp.example
      apiBaseUrl: https://gitlab.corp.example/api/v4
      token: ${GITLAB_SELF_MANAGED_TOKEN}
```

`host` xác định GitLab instance; `apiBaseUrl` là URL API. Nếu không khai báo `baseUrl`, Backstage mặc định dùng `https://{host}`. GitLab.com public provider được thêm tự động; chỉ cần entry khi cần credential hoặc host riêng.

Tài liệu Backstage hiện nêu token GitLab integration cần các scope `api`, `read_repository` và `write_repository`. Tuy nhiên, nên rà soát tính năng thực tế và chính sách token của GitLab instance, tạo credential chuyên dụng với phạm vi project/group cần thiết và thời hạn phù hợp. Nếu chỉ đọc metadata, không cấp quyền quản trị hoặc quyền ghi không cần thiết. Khi có yêu cầu publish, kiểm tra quyền ghi cho action tương ứng.

GitLab integration được mô tả trong [GitLab Locations](https://backstage.io/docs/integrations/gitlab/locations/). Đối với GitLab tự quản lý, hãy kiểm tra URL API, TLS certificate, reverse proxy và network access từ backend.

## 6. Cấu hình Bitbucket Cloud

Bitbucket Cloud dùng key `bitbucketCloud`. Cách cấu hình được khuyến nghị trong tài liệu hiện tại là API token gắn với username/email của tài khoản:

```yaml
integrations:
  bitbucketCloud:
    - username: ${BITBUCKET_CLOUD_USERNAME}
      token: ${BITBUCKET_CLOUD_API_TOKEN}
```

`username` trong ví dụ API token là email của tài khoản Bitbucket Cloud. Tài liệu cũng mô tả các cách credential khác:

```yaml
# Cấu hình cũ dùng App Password
integrations:
  bitbucketCloud:
    - username: ${BITBUCKET_USERNAME}
      appPassword: ${BITBUCKET_APP_PASSWORD}
```

Hoặc dùng OAuth 2.0 client credentials:

```yaml
integrations:
  bitbucketCloud:
    - clientId: ${BITBUCKET_OAUTH_CLIENT_ID}
      clientSecret: ${BITBUCKET_OAUTH_CLIENT_SECRET}
```

Tài liệu Backstage hiện khuyến nghị API token; App Password là phương thức legacy. Một Atlassian Account API key không thay thế được các credential mà integration này hỗ trợ. Bitbucket Cloud public provider được thêm tự động, nên chỉ khai báo entry khi cần credential.

Bitbucket Cloud và Bitbucket Server là hai integration khác nhau. Dùng nhầm key `bitbucketServer` cho `bitbucket.org` hoặc `bitbucketCloud` cho một instance self-hosted sẽ khiến URL không được xử lý theo cấu hình mong đợi. Xem [Bitbucket Cloud Locations](https://backstage.io/docs/integrations/bitbucketCloud/locations/).

## 7. Cấu hình Bitbucket Server hoặc Data Center

Với Bitbucket Server/Data Center tự quản lý, dùng key `bitbucketServer`, host của instance và API base URL. Cách dùng personal access token:

```yaml
integrations:
  bitbucketServer:
    - host: bitbucket.corp.example
      apiBaseUrl: https://bitbucket.corp.example/rest/api/1.0
      token: ${BITBUCKET_SERVER_TOKEN}
```

Nếu instance sử dụng Basic Authentication, có thể cấu hình username/password:

```yaml
integrations:
  bitbucketServer:
    - host: bitbucket.corp.example
      apiBaseUrl: https://bitbucket.corp.example/rest/api/1.0
      username: ${BITBUCKET_SERVER_USERNAME}
      password: ${BITBUCKET_SERVER_PASSWORD}
```

Token có thể được dùng thay password theo cơ chế HTTP access token mà Bitbucket Server hỗ trợ. Chọn một phương thức xác thực phù hợp với phiên bản và chính sách của instance; không cấu hình đồng thời nhiều loại credential không cần thiết.

Đối với self-hosted instance, xác nhận `apiBaseUrl` đúng context path nếu Bitbucket được triển khai dưới đường dẫn khác root. Kiểm tra certificate nội bộ, proxy và quyền đọc repository từ user/token của integration. Tài liệu chính thức: [Bitbucket Server Locations](https://backstage.io/docs/integrations/bitbucketServer/locations/).

## 8. Cấu hình Azure DevOps Services và Azure DevOps Server

Azure DevOps integration sử dụng key `azure`. Với Azure DevOps Services, host phổ biến là `dev.azure.com`. Cơ chế credential hiện hỗ trợ service principal, certificate, managed identity và PAT trong những trường hợp còn phù hợp.

### Service principal với client secret

```yaml
integrations:
  azure:
    - host: dev.azure.com
      credentials:
        - clientId: ${AZURE_CLIENT_ID}
          clientSecret: ${AZURE_CLIENT_SECRET}
          tenantId: ${AZURE_TENANT_ID}
```

Service principal cần được cấp quyền truy cập organization/project/repository Azure DevOps tương ứng. `clientId`, `clientSecret` và `tenantId` lấy từ Entra ID app registration/service principal đã được cấp quyền.

### Managed identity

Nếu backend chạy trên Azure resource có managed identity, có thể tránh quản lý client secret. Ví dụ system-assigned managed identity:

```yaml
integrations:
  azure:
    - host: dev.azure.com
      credentials:
        - clientId: system-assigned
```

Với user-assigned managed identity, `clientId` là client ID của managed identity. Identity vẫn phải được cấp quyền trong Azure DevOps organization.

### Personal Access Token

PAT vẫn được hỗ trợ trong một số tình huống, ví dụ Azure DevOps Server hoặc môi trường chưa thể chuyển sang Entra credentials:

```yaml
integrations:
  azure:
    - host: dev.azure.com
      credentials:
        - organizations:
            - my-org
          personalAccessToken: ${AZURE_DEVOPS_PAT}
```

**Lưu ý về vòng đời PAT:** tài liệu Azure DevOps integration hiện đánh dấu PAT là deprecated đối với Azure DevOps Services (`dev.azure.com` và `*.visualstudio.com`). Microsoft thông báo global PAT sẽ bị retire ngày **27-01-2027**; organization-scoped PAT vẫn hoạt động, nhưng Entra ID service principal hoặc managed identity được khuyến nghị cho production. Backstage cũng có thể log cảnh báo khi cấu hình PAT trên Azure DevOps Services. PAT vẫn được hỗ trợ cho Azure DevOps Server on-premises.

Microsoft Entra credentials chỉ hoạt động với host `dev.azure.com`. Nếu đang dùng host legacy `*.visualstudio.com`, cần chuyển integration host và repository URLs sang `dev.azure.com` trước khi chuyển sang Entra credentials. Với nhiều Azure DevOps organization, có thể khai báo credential entries riêng và giới hạn bằng trường `organizations`.

Tài liệu chính thức và các ví dụ service principal, managed identity, PAT được cập nhật tại [Azure DevOps Locations](https://backstage.io/docs/integrations/azure/locations/).

## 9. Chọn provider và cấu hình nhiều host

Một tổ chức có thể dùng nhiều SCM provider, ví dụ GitHub cho sản phẩm mới, GitLab cho một số dự án nội bộ và Azure DevOps cho hệ thống legacy. Trong trường hợp đó, khai báo từng provider ở root `integrations`, nhưng mỗi entry cần host và credential chính xác.

Ví dụ rút gọn cho hai provider:

```yaml
integrations:
  github:
    - host: github.com
      token: ${GITHUB_TOKEN}

  gitlab:
    - host: gitlab.corp.example
      apiBaseUrl: https://gitlab.corp.example/api/v4
      token: ${GITLAB_TOKEN}
```

Không khai báo một token duy nhất dùng cho mọi host trừ khi provider và tổ chức có chủ đích hỗ trợ cách đó. Host mapping phải khớp URL repository được dùng trong `catalog.locations`, `catalog-info.yaml`, TechDocs và Software Templates.

Quyết định chọn provider nên dựa trên:

| Tiêu chí | Câu hỏi cần trả lời |
| --- | --- |
| Hệ thống đang vận hành | Source code hiện được lưu ở đâu? Có nhiều host/instance không? |
| Authentication | Provider hỗ trợ token, App, OAuth, service principal hay managed identity nào? |
| Catalog | Backstage cần đọc file từ repository, import thủ công hay tự động discovery organization? |
| Scaffolder | Template cần tạo repo, push code, tạo PR/MR hay cấu hình pipeline? |
| Governance | Ai sở hữu credential, ai được publish và cách thu hồi quyền ra sao? |
| Vận hành | Rate limit, proxy, TLS, audit và rotation được quản lý thế nào? |

Chỉ cấu hình provider mà tổ chức thực sự sử dụng. Cấu hình thừa làm tăng số credential cần bảo trì và bề mặt quyền truy cập.

## 10. Kết nối SCM với Software Catalog

SCM integration giúp Catalog đọc descriptor từ repository, nhưng **chỉ cấu hình integration chưa tự động đưa tất cả repository vào Catalog**. Cần chọn cách đăng ký hoặc discovery phù hợp.

### Static location hoặc đăng ký thủ công

Ví dụ location trỏ tới `catalog-info.yaml` trong GitHub:

```yaml
catalog:
  locations:
    - type: url
      target: https://github.com/acme/payments-api/blob/main/catalog-info.yaml
      rules:
        - allow: [Component]
```

URL cần đúng định dạng mà GitHub integration hỗ trợ. Backend dùng integration đã cấu hình để đọc nội dung; entity được ingest qua Catalog processing pipeline.

### Discovery theo organization

Với nhiều repository, có thể dùng discovery provider để tìm các file `catalog-info.yaml` theo organization/project. Ví dụ GitHub discovery cần cài `@backstage/plugin-catalog-backend-module-github`, thêm module vào backend và cấu hình `catalog.providers.github`. GitLab và các provider khác cũng có hướng dẫn discovery tương ứng.

Discovery provider là một thành phần riêng, không tự xuất hiện chỉ vì đã khai báo `integrations.github`. Cần cài đúng package/backend module và cấu hình schedule, organization, branch, repository filters, catalog path theo nguồn thực tế.

Khi dùng Catalog, nên giữ `catalog-info.yaml` cùng source code và để team sở hữu repository cập nhật metadata qua pull/merge request. Đây là cách duy trì source of truth và review thay đổi owner/lifecycle trong Git workflow thông thường.

## 11. Kết nối SCM với Software Templates và Scaffolder

Software Templates thường tạo project mới, ghi file sinh ra vào repository, publish repository và đăng ký entity vào Catalog. Để publish tới provider đã chọn, backend cần module action tương ứng.

Các action modules chính thức gồm:

| Provider | Scaffolder backend module |
| --- | --- |
| GitHub | `@backstage/plugin-scaffolder-backend-module-github` |
| GitLab | `@backstage/plugin-scaffolder-backend-module-gitlab` |
| Bitbucket Cloud | `@backstage/plugin-scaffolder-backend-module-bitbucket-cloud` |
| Bitbucket Server | `@backstage/plugin-scaffolder-backend-module-bitbucket-server` |
| Azure DevOps | `@backstage/plugin-scaffolder-backend-module-azure` |

Trong new backend system, sau khi cài package, đăng ký module vào backend entrypoint. Ví dụ với GitHub:

```ts
import { createBackend } from '@backstage/backend-defaults';

const backend = createBackend();

backend.add(import('@backstage/plugin-scaffolder-backend'));
backend.add(import('@backstage/plugin-scaffolder-backend-module-github'));

backend.start();
```

Chỉ thêm module của provider được dùng. Với GitLab, Bitbucket hoặc Azure DevOps, thay bằng package tương ứng trong bảng. Một số dự án legacy backend đăng ký actions qua cách khởi tạo khác; cần làm theo backend system và phiên bản thực tế của repository.

Trong Software Template, action publish tương ứng có thể là `publish:github`, `publish:gitlab`, action Bitbucket hoặc Azure DevOps được module cung cấp. Ví dụ GitHub:

```yaml
steps:
  - id: publish
    name: Publish repository
    action: publish:github
    input:
      repoUrl: github.com?owner=acme&repo=${{ parameters.name }}
      defaultBranch: main

  - id: register
    name: Register component
    action: catalog:register
    input:
      repoContentsUrl: ${{ steps.publish.output.repoContentsUrl }}
      catalogInfoPath: /catalog-info.yaml
```

Ví dụ này minh họa luồng GitHub; các field input và output phụ thuộc action/module version và quyền credential. Không copy nguyên `repoUrl` của GitHub sang provider khác. Hãy dùng action reference chính thức của module được cài.

Scaffolder cần credential phù hợp để publish. Tùy cấu hình, action có thể sử dụng integration credential của backend hoặc credential được ủy quyền từ người dùng. Nếu bật yêu cầu SCM user credentials cho các mutation action trong phiên bản Backstage hỗ trợ, cần chuẩn bị luồng lấy credential và thông báo rõ cho người dùng trước khi chạy template.

## 12. Frontend APIs cho SCM và Catalog Import

Frontend plugin thường cần hai khả năng:

- `ScmIntegrationsApi` để nhận biết URL thuộc provider nào và áp dụng cấu hình tương ứng.
- `ScmAuthApi` để yêu cầu credential phù hợp với SCM resource khi thao tác cần delegated user access.

Trong ứng dụng frontend classic, API factory mặc định có thể được đăng ký qua `ScmAuth.createDefaultApiFactory()` từ `@backstage/integration-react`. New Frontend System đăng ký mặc định các provider được hỗ trợ. Nếu tổ chức chỉ cho phép một tập provider cụ thể, có thể tạo custom `ScmAuthApi` chỉ chứa các provider đó theo tài liệu authentication.

Ví dụ import API helper trong app classic:

```ts
import {
  ScmAuth,
} from '@backstage/integration-react';

export const scmAuthApiFactory = ScmAuth.createDefaultApiFactory();
```

Đây chỉ là trích đoạn thể hiện API; vị trí đăng ký factory phụ thuộc cấu trúc `apis.ts` và frontend system của ứng dụng. Không đăng ký factory trùng với factory đã được new frontend system tự tạo.

Catalog Import dùng tích hợp SCM để nhận URL và đọc descriptor từ repository. Người dùng có thể chọn một repository hoặc đường dẫn metadata, nhưng backend vẫn cần quyền đọc repository và Catalog phải cho phép kind entity tương ứng. Đăng nhập thành công không bảo đảm user có quyền đọc mọi repository private.

## 13. Kiểm tra cấu hình và kết nối provider

Sau khi khai báo integration, kiểm tra theo từng lớp thay vì chỉ nhìn thấy cấu hình YAML:

1. **Config validation:** xác nhận key và cấu trúc đúng schema của provider trong phiên bản Backstage đang dùng.
2. **Credential presence:** xác nhận biến môi trường/secret được cấp cho backend mà không in giá trị ra log.
3. **Network and TLS:** backend truy cập được host, API endpoint, proxy và certificate của SCM.
4. **Read test:** thử đọc một repository và file `catalog-info.yaml` mà credential được phép truy cập.
5. **Catalog ingestion:** đăng ký location hoặc bật discovery provider; kiểm tra entity xuất hiện và không có ingestion error.
6. **Write test:** nếu có Software Templates, chạy template thử nghiệm để tạo repository/PR trong project sandbox.
7. **Permission test:** xác nhận người dùng không được cấp quyền không thể publish hoặc thao tác vượt phạm vi.
8. **Rotation test:** xoay vòng credential thử nghiệm, cập nhật secret và xác minh backend tiếp tục hoạt động.

Có thể dùng config checker của Backstage CLI nếu repository có script phù hợp:

```bash
yarn backstage-cli config:check --lax --strict \
  --config app-config.yaml \
  --config app-config.production.yaml
```

Đây là ví dụ theo CLI hiện tại; tham số và scripts cần phù hợp phiên bản được pin trong repository. Config checker xác minh cấu trúc và schema cấu hình, nhưng không thay thế kiểm tra credential, network, quyền repository hoặc hành động publish thực tế.

### Lỗi thường gặp

| Hiện tượng | Nguyên nhân có thể | Hướng xử lý |
| --- | --- | --- |
| URL repository không được nhận diện | Sai hostname hoặc provider key không khớp | Kiểm tra host trong URL và `integrations` |
| GitHub/GitLab trả `401` | Token thiếu, sai, hết hạn hoặc secret chưa được inject | Kiểm tra secret presence và credential rotation |
| Provider trả `403` | Token hợp lệ nhưng thiếu scope/project permission | Cấp đúng quyền tối thiểu cho tác vụ cần thiết |
| Repository private không đọc được | Backend chưa có integration credential hoặc URL sai dạng | Kiểm tra integration reader, host và URL format |
| Catalog không thấy entity | Chưa đăng ký location/discovery hoặc descriptor sai | Kiểm tra Catalog provider, location và ingestion errors |
| Scaffolder báo không có publish action | Chưa cài/đăng ký provider action module | Kiểm tra dependency và backend registration |
| Publish tạo repo được nhưng push thất bại | Credential thiếu quyền ghi hoặc branch policy chặn | Kiểm tra token scope, repository permission và branch rules |
| Frontend yêu cầu auth nhưng backend đọc được | Delegated user auth và backend integration token là hai cơ chế khác nhau | Kiểm tra ScmAuthApi và credential flow của action |
| Self-hosted provider lỗi TLS | CA nội bộ chưa được trust hoặc endpoint sai | Cấu hình trust store/proxy theo chuẩn triển khai |
| Rate limit | PAT hoặc app credential dùng chung cho quá nhiều request | Đánh giá GitHub App, credential theo workload và cache/schedule |

## 14. Bảo mật và vận hành SCM integrations

Credential SCM thường có thể đọc source code hoặc tạo repository, do đó cần quản lý như secret có ảnh hưởng tới chuỗi cung ứng phần mềm:

- Tạo credential riêng cho Backstage thay vì dùng token cá nhân của nhân viên.
- Cấp scope/project access nhỏ nhất đáp ứng Catalog read, org import hoặc Scaffolder publish.
- Ưu tiên GitHub App cho tổ chức GitHub lớn; ưu tiên Entra service principal/managed identity cho Azure DevOps Services production.
- Dùng secret manager hoặc workload identity; không commit token vào `app-config.yaml`, template YAML, `catalog-info.yaml` hay tài liệu.
- Tách credential read-only với credential có quyền ghi nếu kiến trúc cho phép.
- Giới hạn ai được thực thi Software Template tạo repository và ai được chỉnh sửa template publish action.
- Theo dõi audit log của SCM provider và Backstage; không ghi Authorization header, token hoặc private key vào application log.
- Có quy trình revoke/rotate khi nhân sự thay đổi, credential hết hạn hoặc phát hiện rò rỉ.
- Kiểm tra branch protection, repository visibility và quyền tạo workflow để template không thể phát hành mã nguồn vượt chính sách.
- Dùng sandbox project/organization để kiểm thử publish action trước khi cấp quyền production.

Đối với Azure DevOps Services, ưu tiên Entra ID credential vì PAT đang trong lộ trình loại bỏ; đối với Bitbucket Cloud, ưu tiên API token thay cho App Password legacy. Với mọi provider, credential hợp lệ không thay thế việc kiểm tra quyền của người dùng Backstage và policy của repository.

## 15. Bài thực hành tích hợp một SCM provider

Chọn đúng provider mà tổ chức đang dùng và thực hiện trong repository thử nghiệm:

1. Xác định host và loại dịch vụ: SaaS hay self-hosted; ghi lại API endpoint và repository URL mẫu.
2. Tạo credential dành riêng cho Backstage với quyền đọc repository thử nghiệm; chỉ cấp quyền ghi nếu cần kiểm thử Scaffolder.
3. Lưu credential trong secret manager hoặc môi trường chạy backend; khai báo placeholder tương ứng trong `app-config.yaml`.
4. Cấu hình đúng integration key và các trường provider-specific như `host`, `apiBaseUrl`, `rawBaseUrl`, `username` hoặc `credentials`.
5. Chạy config check và khởi động backend; xác nhận không có lỗi parse hoặc thiếu secret.
6. Thêm một `catalog-info.yaml` thử nghiệm vào Catalog bằng location/import; xác minh entity được ingest.
7. Nếu cần discovery, cài provider module tương ứng và cấu hình organization/project, path, filters và schedule.
8. Nếu cần publish, cài Scaffolder action module của provider, tạo template thử nghiệm và publish vào sandbox repository.
9. Kiểm tra frontend SCM APIs/credential flow nếu Catalog Import hoặc template yêu cầu delegated auth.
10. Thu hồi credential thử nghiệm, kiểm tra rotation và xác nhận log không chứa secret.

Ghi kết quả:

| Hạng mục | Giá trị cần ghi |
| --- | --- |
| Provider/host | ... |
| Integration key | ... |
| Authentication method | ... |
| Scope/quyền được cấp | ... |
| Catalog read test | PASS / FAIL |
| Discovery (nếu dùng) | PASS / FAIL / N/A |
| Scaffolder publish (nếu dùng) | PASS / FAIL / N/A |
| Credential rotation | PASS / FAIL |
| Secret exposure check | PASS / FAIL |

## 16. Checklist và tiêu chí hoàn thành

Trước khi đưa SCM integration vào production, hãy xác nhận:

- [ ] Đã chọn đúng provider và host; phân biệt Bitbucket Cloud với Bitbucket Server và Azure DevOps Services với Server.
- [ ] Cấu hình provider nằm dưới root `integrations` của `app-config.yaml` được backend nạp.
- [ ] Các trường provider-specific đúng schema và phiên bản Backstage hiện tại.
- [ ] Credential được cấp qua secret mechanism và không xuất hiện trong source, frontend bundle hoặc log.
- [ ] Token/app/identity có quyền tối thiểu cho Catalog read, organization import hoặc publish action tương ứng.
- [ ] SCM integration được phân biệt với auth provider sign-in và delegated user credentials.
- [ ] Catalog location/discovery được cấu hình riêng; không giả định integration tự ingest mọi repository.
- [ ] Scaffolder backend đã cài và đăng ký action module cho provider cần publish.
- [ ] Frontend `ScmAuthApi`/`ScmIntegrationsApi` được đăng ký phù hợp với frontend system.
- [ ] Có kiểm tra read, write, permission, TLS/network và credential rotation trong môi trường sandbox.
- [ ] Có quy trình audit, revoke và rotation credential.
- [ ] Với Azure DevOps Services, đã có kế hoạch chuyển khỏi PAT sang Entra credentials; với Bitbucket Cloud, ưu tiên API token thay App Password legacy.

Người học hoàn thành chủ đề **Tích hợp SCM — Cấu hình GitHub, GitLab, Bitbucket hoặc Azure DevOps theo provider được chọn** khi có thể chọn đúng provider, cấu hình credential và host, kết nối Catalog đọc repository, tích hợp Scaffolder publish action và phân biệt rõ quyền backend với danh tính người dùng. Đây là nền tảng để **DEVOPS_BACKSTAGE** kết nối source code, metadata sở hữu, Software Templates và TechDocs thành một quy trình tự phục vụ có kiểm soát.

## Tài liệu tham khảo

- [Backstage Integrations — Overview](https://backstage.io/docs/integrations/)
- [GitHub Locations](https://backstage.io/docs/integrations/github/locations/)
- [GitLab Locations](https://backstage.io/docs/integrations/gitlab/locations/)
- [Bitbucket Cloud Locations](https://backstage.io/docs/integrations/bitbucketCloud/locations/)
- [Bitbucket Server Locations](https://backstage.io/docs/integrations/bitbucketServer/locations/)
- [Azure DevOps Locations](https://backstage.io/docs/integrations/azure/locations/)
- [Authentication in Backstage](https://backstage.io/docs/auth/)
- [Software Template Built-in Actions](https://backstage.io/docs/features/software-templates/builtin-actions/)
- [Software Template Configuration](https://backstage.io/docs/next/features/software-templates/configuration/)
- [Software Catalog](https://backstage.io/docs/features/software-catalog/)
