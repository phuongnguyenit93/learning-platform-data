# Sử dụng action xuất bản phù hợp với nhà cung cấp repository

## Mục tiêu học tập

Sau bài học thuộc chương **Quy trình Scaffolder** của **DEVOPS_BACKSTAGE**, bạn có thể:

1. Chọn đúng Scaffolder publish action theo GitHub, GitLab, Azure DevOps, Bitbucket Cloud hoặc Bitbucket Server/Data Center.
2. Phân biệt action tạo repository mới với action tạo Pull Request hoặc Merge Request trên repository đã tồn tại.
3. Cài đặt backend action module và cấu hình SCM integration tương ứng với host đích.
4. Dùng RepoUrlPicker để thu thập owner, workspace, project và repository theo đúng định dạng provider.
5. Chọn credential của backend integration hoặc token do người dùng đăng nhập cung cấp, đồng thời giới hạn quyền publish.
6. Truyền step output sang các bước tiếp theo, đặc biệt là đăng ký catalog-info.yaml vào Software Catalog.
7. Điều tra lỗi action không tồn tại, sai host, thiếu quyền, repository đã tồn tại hoặc Catalog không nhận descriptor.
8. Thiết kế template có thể tái sử dụng mà không trộn lẫn hành vi riêng của từng SCM provider.

## 1. Vì sao phải chọn đúng publish action?

Software Templates trong Backstage thường kết thúc bằng một bước xuất bản mã nguồn. Sau khi Scaffolder render skeleton vào task workspace, action publish khởi tạo Git repository hoặc gửi nội dung tới hệ thống quản lý mã nguồn (SCM). Các hệ thống này có API, cấu trúc namespace, cách xác thực và định dạng URL khác nhau.

Một tổ chức có thể dùng GitHub Enterprise cho dịch vụ sản phẩm, GitLab cho project theo subgroup, Azure DevOps cho repository theo organization/project, Bitbucket Cloud cho workspace SaaS hoặc Bitbucket Data Center cho hệ thống tự quản trong mạng nội bộ.

Mỗi nền tảng có action module riêng. Chọn sai action có thể khiến Scaffolder không phân tích được repoUrl, không tìm thấy integration hoặc gửi request tới API sai định dạng.

Trong bài này, **publish** có nghĩa là đưa nội dung trong workspace của task lên một repository đích. Cần phân biệt hai mục đích:

- **Tạo repository mới:** khởi tạo repository/project và push nội dung skeleton đã render. Dùng action như publish:github hoặc publish:gitlab.
- **Cập nhật repository đã có:** tạo branch và Pull Request/Merge Request để đề xuất thay đổi. Dùng action PR/MR tương ứng nếu provider hỗ trợ.

Không dùng action tạo repository mới cho tình huống chỉ cần cập nhật một repository đã tồn tại.

## 2. Chọn action theo SCM provider

Các module publish chính thức được Backstage cung cấp:

| Nhà cung cấp | Backend module | Action tạo repository mới | Action đề xuất thay đổi |
| --- | --- | --- | --- |
| GitHub / GitHub Enterprise | @backstage/plugin-scaffolder-backend-module-github | publish:github | publish:github:pull-request |
| GitLab / GitLab Self-Managed | @backstage/plugin-scaffolder-backend-module-gitlab | publish:gitlab | publish:gitlab:merge-request |
| Azure DevOps | @backstage/plugin-scaffolder-backend-module-azure | publish:azure | Kiểm tra module/action bổ sung hoặc workflow riêng |
| Bitbucket Cloud | @backstage/plugin-scaffolder-backend-module-bitbucket-cloud | publish:bitbucketCloud | publish:bitbucketCloud:pull-request |
| Bitbucket Server / Data Center | @backstage/plugin-scaffolder-backend-module-bitbucket-server | publish:bitbucketServer | publish:bitbucketServer:pull-request |

Một số module còn cung cấp action chuyên biệt khác như chạy pipeline, tạo issue, tạo webhook, tạo branch protection hoặc thao tác repository. Những action đó không thay thế publish action nếu mục tiêu là khởi tạo repository từ workspace.

Backstage cũng có module cho Gerrit và Gitea. Nếu tổ chức dùng các hệ thống này, hãy kiểm tra module tương ứng trong tài liệu Built-in Actions và danh sách action thực tế của backend.

### 2.1. Lưu ý tên action Bitbucket

Các phiên bản Backstage cũ có action chung publish:bitbucket. Action này đã được tách thành:

- publish:bitbucketCloud cho Bitbucket Cloud.
- publish:bitbucketServer cho Bitbucket Server/Data Center.

Khi tạo template mới, hãy dùng đúng action và integration riêng cho từng loại. Không dùng action cũ cho triển khai mới nếu module hiện tại đã cung cấp hai action thay thế.

### 2.2. Quy tắc chọn action

Trước khi viết template, xác định:

1. Repository nằm trên nền tảng nào?
2. Đích là cloud hay self-hosted?
3. Repository đã tồn tại hay sẽ được tạo mới?
4. Repository thuộc organization, workspace, project hoặc group nào?
5. Backstage backend đã cài module tương ứng chưa?
6. Credential nào được phép tạo repository ở phạm vi đó?
7. Sau khi publish, bước nào cần nhận repository URL hoặc ID?

Tên action là ID backend đã đăng ký, không phải chuỗi có thể tự thay theo tên provider. Action ID trong template phải khớp chính xác với action backend.

## 3. Luồng publish trong một Scaffolder workflow

~~~mermaid
flowchart TD
    T["Template entity"] --> F["Developer chọn SCM và nhập repoUrl"]
    F --> V["Validate parameters và quyền"]
    V --> FETCH["fetch:template<br/>Render skeleton vào workspace"]
    FETCH --> PUB["Provider-specific publish action"]
    PUB --> REPO["Repository mới trên SCM"]
    PUB --> OUT["Step outputs"]
    OUT --> REG["catalog:register"]
    REG --> CAT["Component trong Software Catalog"]
    OUT --> LINKS["Task output links"]
~~~

| Bước | Trách nhiệm |
| --- | --- |
| RepoUrlPicker | Chọn host, owner/workspace/project và repository |
| fetch:template | Render file mẫu vào workspace |
| publish action | Tạo repository và push nội dung workspace |
| Step output | Trả URL, ID hoặc metadata của repository |
| catalog:register | Đăng ký catalog-info.yaml để Catalog ingest |
| Template output | Hiển thị liên kết repository và Component |

Publish thành công không đồng nghĩa Component đã xuất hiện trong Catalog. Nếu muốn Catalog nhận diện dịch vụ mới, repository phải có descriptor hợp lệ và template phải đăng ký đúng đường dẫn.

## 4. Cài backend action module

Scaffolder backend và module của SCM phải được cài riêng. Chỉ cài integration trong app-config.yaml chưa đủ để action xuất hiện; ngược lại, chỉ cài module mà không cấu hình integration/credential cũng không thể publish.

### 4.1. Cài module theo provider

Chạy lệnh tương ứng từ thư mục gốc Backstage:

~~~bash
# GitHub
yarn --cwd packages/backend add @backstage/plugin-scaffolder-backend-module-github

# GitLab
yarn --cwd packages/backend add @backstage/plugin-scaffolder-backend-module-gitlab

# Azure DevOps
yarn --cwd packages/backend add @backstage/plugin-scaffolder-backend-module-azure

# Bitbucket Cloud
yarn --cwd packages/backend add @backstage/plugin-scaffolder-backend-module-bitbucket-cloud

# Bitbucket Server / Data Center
yarn --cwd packages/backend add @backstage/plugin-scaffolder-backend-module-bitbucket-server
~~~

Chỉ cài các module mà portal cần hỗ trợ. Nếu ứng dụng có nhiều SCM provider, mỗi module phải được đăng ký trong backend.

### 4.2. Đăng ký module trong backend

Ví dụ backend dùng hệ thống backend hiện đại:

~~~ts
import { createBackend } from '@backstage/backend-defaults';

const backend = createBackend();

backend.add(import('@backstage/plugin-catalog-backend'));
backend.add(
  import('@backstage/plugin-catalog-backend-module-scaffolder-entity-model'),
);
backend.add(import('@backstage/plugin-scaffolder-backend'));

// Đăng ký các action module mà portal thực sự sử dụng.
backend.add(import('@backstage/plugin-scaffolder-backend-module-github'));
backend.add(import('@backstage/plugin-scaffolder-backend-module-gitlab'));
backend.add(import('@backstage/plugin-scaffolder-backend-module-azure'));
backend.add(
  import('@backstage/plugin-scaffolder-backend-module-bitbucket-cloud'),
);
backend.add(
  import('@backstage/plugin-scaffolder-backend-module-bitbucket-server'),
);

backend.start();
~~~

Đây là ví dụ khi portal hỗ trợ cả năm loại SCM. Nếu chỉ dùng GitHub, chỉ cần module GitHub và các thành phần nền tảng liên quan.

### 4.3. Xác minh action đã được đăng ký

Sau khi backend khởi động, mở:

~~~text
/create/actions
~~~

Trang này liệt kê action thực tế đã được backend đăng ký cùng mô tả, input schema và ví dụ. Hãy tìm đúng action ID trước khi viết template.

Nếu action không xuất hiện:

- Kiểm tra package đã được thêm vào dependencies của packages/backend.
- Kiểm tra backend index đã import module.
- Kiểm tra log khởi động để tìm lỗi module.
- Kiểm tra package tương thích với phiên bản Backstage đang chạy.
- Khởi động lại backend sau khi thay dependencies hoặc cấu hình.

## 5. Cấu hình SCM integration và credential

Backstage integrations được khai báo ở cấp gốc app-config.yaml. Integration cung cấp thông tin kết nối và credential để backend đọc hoặc ghi dữ liệu trên SCM.

Ví dụ cấu hình:

~~~yaml
integrations:
  github:
    - host: github.com
      token: ${GITHUB_TOKEN}

  gitlab:
    - host: gitlab.com
      token: ${GITLAB_TOKEN}

  azure:
    - host: dev.azure.com
      credentials:
        - personalAccessToken: ${AZURE_TOKEN}

  bitbucketCloud:
    - username: ${BITBUCKET_USERNAME}
      token: ${BITBUCKET_TOKEN}

  bitbucketServer:
    - host: bitbucket.example.internal
      apiBaseUrl: https://bitbucket.example.internal/rest/api/1.0
      token: ${BITBUCKET_SERVER_TOKEN}
~~~

Đây là ví dụ cho các host phổ biến. Với GitHub Enterprise Server, GitLab Self-Managed hoặc Bitbucket Data Center, hãy khai báo đúng host/API base URL của hệ thống nội bộ.

### 5.1. GitHub

GitHub integration có thể dùng Personal Access Token hoặc GitHub App credential theo cấu hình được hỗ trợ. Trong môi trường doanh nghiệp, GitHub App thường giúp quản lý installation và quyền repository theo tổ chức.

~~~yaml
integrations:
  github:
    - host: github.com
      token: ${GITHUB_TOKEN}
~~~

Với GitHub Enterprise Server, host trong integration phải là hostname của instance. RepoUrlPicker và publish action cũng phải chọn đúng host đó.

### 5.2. GitLab

~~~yaml
integrations:
  gitlab:
    - host: gitlab.com
      token: ${GITLAB_TOKEN}
~~~

Với GitLab Self-Managed, thay host bằng domain nội bộ và cấu hình API endpoint nếu triển khai yêu cầu. Token cần quyền tạo project và ghi repository trong group đích. Quyền đọc repository không đủ để tạo project hoặc push code.

### 5.3. Azure DevOps

~~~yaml
integrations:
  azure:
    - host: dev.azure.com
      credentials:
        - personalAccessToken: ${AZURE_TOKEN}
~~~

Token cần quyền tạo repository và push code trong project đích. Tài khoản token cũng phải có quyền truy cập project. Nếu organization dùng Azure DevOps Server hoặc hostname khác, cấu hình host tương ứng.

### 5.4. Bitbucket Cloud

~~~yaml
integrations:
  bitbucketCloud:
    - username: ${BITBUCKET_USERNAME}
      token: ${BITBUCKET_TOKEN}
~~~

Trong cấu hình hiện hành, nên dùng API token. App Password là cơ chế cũ: Bitbucket ngừng cho tạo mới từ ngày 09/09/2025 và đã lên lịch loại bỏ ngày 09/06/2026. Không thiết kế cấu hình mới dựa trên App Password.

### 5.5. Bitbucket Server / Data Center

~~~yaml
integrations:
  bitbucketServer:
    - host: bitbucket.example.internal
      apiBaseUrl: https://bitbucket.example.internal/rest/api/1.0
      token: ${BITBUCKET_SERVER_TOKEN}
~~~

Có thể dùng Basic Authentication nếu chính sách và phiên bản tích hợp hỗ trợ, nhưng token thường dễ quản trị vòng đời hơn. Host trong RepoUrlPicker phải trùng hostname của instance đã cấu hình.

### 5.6. Bảo vệ secret

Không ghi token trực tiếp vào template.yaml hoặc repository template. Dùng biến môi trường, secret manager hoặc cơ chế credential của người dùng. Không truyền secret vào metadata Component, annotation, output link hay file skeleton.

Credential cần được cấp quyền tối thiểu cho đúng tổ chức/project/repository. Nếu action chỉ cần tạo repository và push source, không cấp thêm quyền quản trị organization hoặc xóa repository nếu không cần.

## 6. Chọn repository bằng RepoUrlPicker

RepoUrlPicker là custom field của Scaffolder giúp người dùng chọn host, owner/namespace, project/workspace và tên repository. Nó tạo repoUrl theo định dạng mà integration/action hiểu.

Ví dụ field GitHub:

~~~yaml
parameters:
  - title: Chọn nơi tạo repository
    required:
      - repoUrl
    properties:
      repoUrl:
        title: Repository đích
        type: string
        ui:field: RepoUrlPicker
        ui:options:
          allowedHosts:
            - github.com
          allowedOwners:
            - acme
~~~

Các tùy chọn quan trọng:

| Tùy chọn | Mục đích |
| --- | --- |
| allowedHosts | Giới hạn host được chọn; host phải có integration tương ứng |
| allowedOwners | Giới hạn owner, organization hoặc namespace theo provider |
| allowedOrganizations | Giới hạn organization ở provider hỗ trợ trường này |
| allowedProjects | Giới hạn project |
| allowedRepos | Giới hạn tên repository |
| requestUserCredentials | Yêu cầu credential SCM của người đang đăng nhập |
| repoLabel / repoDescription | Điều chỉnh nhãn và hướng dẫn cho trường repository |

RepoUrlPicker không tự cấp quyền tạo repository. Nó chỉ giúp nhập đúng đích đến và có thể lấy token người dùng nếu được cấu hình; quyền cuối cùng vẫn do SCM API và backend action kiểm tra.

### 6.1. Chọn host được hỗ trợ

~~~yaml
repoUrl:
  title: Repository đích
  type: string
  ui:field: RepoUrlPicker
  ui:options:
    allowedHosts:
      - github.com
      - gitlab.com
    allowedOwners:
      - acme
~~~

Chỉ đưa host vào allowedHosts khi integration đã cấu hình, backend action module đã cài, tổ chức cho phép publish tới host đó và credential có quyền phù hợp.

Với nhiều provider, RepoUrlPicker nhận diện loại host để hiển thị các trường phù hợp. Không nên cho phép host tùy ý chỉ vì action có thể nhận một chuỗi URL.

### 6.2. Giới hạn project/workspace/repository

Azure DevOps cần người dùng chọn organization, project và repository. Bitbucket Cloud cần workspace và repository; Bitbucket Server cần project/repository theo cấu trúc instance.

Có thể giới hạn bằng allowedProjects, allowedOwners hoặc allowedRepos tùy provider. Kiểm tra RepoUrlPicker docs để biết field nào được áp dụng cho loại SCM đang dùng.

### 6.3. Không tự nối chuỗi repoUrl

Hãy lấy giá trị từ RepoUrlPicker:

~~~yaml
repoUrl: ${{ parameters.repoUrl }}
~~~

Không tự nối query string vào repoUrl khi chưa hiểu parser của provider. Các URL có namespace lồng nhau hoặc owner/project ID có thể cần cách biểu diễn riêng. Tránh thêm tham số owner lần thứ hai nếu RepoUrlPicker đã đưa owner vào URL.

## 7. Chọn credential: backend integration hay user token?

Có hai mô hình thường gặp:

| Mô hình | Credential | Ai chịu trách nhiệm quyền? | Khi phù hợp |
| --- | --- | --- | --- |
| Backend integration | Token/service credential của Backstage | Tài khoản dịch vụ hoặc GitHub App của Platform | Repository được tạo theo quyền tập trung |
| User SCM credentials | OAuth/API token do người dùng đăng nhập cung cấp | Danh tính người chạy template | Cần ghi nhận quyền và audit theo từng developer |

### 7.1. Dùng credential của backend

Khi publish action không nhận token tường minh, module có thể lấy credential từ integration đã cấu hình. Repository được tạo dưới quyền của tài khoản dịch vụ hoặc ứng dụng Backstage.

Ưu điểm:

- Developer không phải cấp thêm token.
- Platform quản lý tập trung quyền tạo repository.
- Có thể chuẩn hóa owner, visibility và chính sách repository.
- Phù hợp với quy trình self-service do Platform kiểm soát.

Điểm cần quản lý:

- Service token trở thành credential có quyền ghi repository.
- Cần giới hạn organization/project mà token được phép truy cập.
- Audit trên SCM có thể ghi nhận service account thay vì người yêu cầu.
- Cần quy định ai được chạy template có thể tạo repository.

### 7.2. Yêu cầu token của người dùng

RepoUrlPicker có thể yêu cầu người dùng xác thực với SCM và lưu token vào secrets context:

~~~yaml
parameters:
  - title: Repository đích
    required:
      - repoUrl
    properties:
      repoUrl:
        title: Repository
        type: string
        ui:field: RepoUrlPicker
        ui:options:
          allowedHosts:
            - github.com
          requestUserCredentials:
            secretsKey: USER_OAUTH_TOKEN
            additionalScopes:
              github:
                - workflow
~~~

Sau đó truyền token cho publish action:

~~~yaml
steps:
  - id: publish
    name: Publish repository
    action: publish:github
    input:
      repoUrl: ${{ parameters.repoUrl }}
      token: ${{ secrets.USER_OAUTH_TOKEN }}
      defaultBranch: main
~~~

RepoUrlPicker lấy credential thông qua SCM auth API và lưu dưới key được khai báo ở secretsKey. Template tham chiếu token bằng secrets.USER_OAUTH_TOKEN. Token chỉ dùng trong ngữ cảnh thực thi action; không ghi nó vào file được sinh hoặc output.

Các provider có scope riêng. Ví dụ GitHub có thể cần quyền ghi repository và workflow nếu skeleton tạo GitHub Actions workflow. Chỉ yêu cầu scope bổ sung thật sự cần thiết.

### 7.3. Bắt buộc user credentials cho mutation actions

Nếu tổ chức muốn các SCM mutation action phải dùng credential do người dùng cung cấp, có thể bật:

~~~yaml
scaffolder:
  requireScmUserCredentials: true
~~~

Khi bật, các built-in mutation actions được hỗ trợ của GitHub, GitLab, Bitbucket Cloud, Bitbucket Server và Azure DevOps sẽ từ chối nếu không nhận token do user cung cấp.

Một số fetch actions cũng áp dụng yêu cầu credential cho GitHub/GitLab reads. Custom action hoặc SCM reader không hỗ trợ token người dùng không tự động chịu tác động của cấu hình này.

Lưu ý riêng: với GitLab, các input setUserAsOwner và ownerUsername của publish:gitlab không tương thích với requireScmUserCredentials vì chúng cần credential đặc quyền từ GitLab integration.

### 7.4. Chọn mô hình nào?

Dùng backend integration khi Platform cần sở hữu quy trình tạo repository tập trung. Dùng user token khi tổ chức yêu cầu hành động SCM được thực hiện theo quyền cá nhân. Có thể áp dụng chính sách khác nhau theo loại template, nhưng phải giải thích rõ ai sẽ là actor được ghi nhận trên SCM.

## 8. Publish lên GitHub

GitHub action module cung cấp publish:github để khởi tạo Git repository bằng nội dung workspace và publish lên GitHub. Module còn có action publish:github:pull-request và các action quản lý repository khác.

### 8.1. Cài module

~~~bash
yarn --cwd packages/backend add @backstage/plugin-scaffolder-backend-module-github
~~~

~~~ts
backend.add(import('@backstage/plugin-scaffolder-backend'));
backend.add(import('@backstage/plugin-scaffolder-backend-module-github'));
~~~

### 8.2. Template parameters

~~~yaml
parameters:
  - title: Thông tin dịch vụ
    required:
      - name
      - owner
    properties:
      name:
        title: Tên dịch vụ
        type: string
        pattern: '^[a-z0-9]+(-[a-z0-9]+)*$'
      owner:
        title: Nhóm sở hữu
        type: string
        ui:field: OwnerPicker
        ui:options:
          catalogFilter:
            kind: Group
  - title: Repository GitHub
    required:
      - repoUrl
    properties:
      repoUrl:
        title: Repository đích
        type: string
        ui:field: RepoUrlPicker
        ui:options:
          allowedHosts:
            - github.com
          allowedOwners:
            - acme
~~~

### 8.3. Publish action

~~~yaml
steps:
  - id: fetch
    name: Render skeleton
    action: fetch:template
    input:
      url: ./template
      values:
        name: ${{ parameters.name }}
        owner: ${{ parameters.owner }}

  - id: publish
    name: Publish to GitHub
    action: publish:github
    input:
      repoUrl: ${{ parameters.repoUrl }}
      description: Service ${{ parameters.name }}
      defaultBranch: main
      repoVisibility: private
~~~

Các input thường dùng gồm repoUrl, description, defaultBranch, repoVisibility và token nếu template dùng credential người dùng. Một số phiên bản còn hỗ trợ metadata commit như gitCommitMessage, gitAuthorName và gitAuthorEmail. Kiểm tra schema của action thực tế trước khi dùng các input bổ sung.

Tài liệu Backstage hiện hành ghi nhận default branch của publish:github là main. Template vẫn nên khai báo rõ branch để tránh phụ thuộc vào default của phiên bản.

### 8.4. Output và đăng ký Catalog

Ví dụ output phổ biến của publish:github gồm URL repository và URL nội dung repository:

~~~yaml
  - id: register
    name: Register Component
    action: catalog:register
    input:
      repoContentsUrl: ${{ steps.publish.output.repoContentsUrl }}
      catalogInfoPath: /catalog-info.yaml

output:
  links:
    - title: GitHub repository
      url: ${{ steps.publish.output.remoteUrl }}
    - title: Component trong Catalog
      entityRef: ${{ steps.register.output.entityRef }}
      icon: catalog
~~~

remoteUrl dùng để mở repository; repoContentsUrl dùng cho bước đăng ký Catalog. Không tráo hai giá trị này.

### 8.5. GitHub Enterprise Server

~~~yaml
integrations:
  github:
    - host: github.example.internal
      token: ${GITHUB_ENTERPRISE_TOKEN}
~~~

Trong RepoUrlPicker, allowedHosts phải dùng github.example.internal. Backend phải cài GitHub action module và credential cần quyền ghi vào organization/repository tương ứng.

## 9. Publish lên GitLab

GitLab action module cung cấp publish:gitlab để tạo project/repository và đẩy nội dung workspace. Module còn có action Merge Request và các action hỗ trợ GitLab API.

### 9.1. Cài module và integration

~~~bash
yarn --cwd packages/backend add @backstage/plugin-scaffolder-backend-module-gitlab
~~~

~~~yaml
integrations:
  gitlab:
    - host: gitlab.com
      token: ${GITLAB_TOKEN}
~~~

~~~ts
backend.add(import('@backstage/plugin-scaffolder-backend'));
backend.add(import('@backstage/plugin-scaffolder-backend-module-gitlab'));
~~~

### 9.2. Chọn group và repository

~~~yaml
parameters:
  - title: Repository GitLab
    required:
      - repoUrl
    properties:
      repoUrl:
        title: Project location
        type: string
        ui:field: RepoUrlPicker
        ui:options:
          allowedHosts:
            - gitlab.com
          allowedOwners:
            - acme/platform
            - acme/payments
~~~

Với GitLab, owner có thể là group hoặc subgroup path. Token cần quyền tạo project trong namespace đã chọn. Nếu dùng GitLab Self-Managed, host phải khớp integration.

### 9.3. Publish action

~~~yaml
steps:
  - id: publish
    name: Publish to GitLab
    action: publish:gitlab
    input:
      repoUrl: ${{ parameters.repoUrl }}
      description: Service ${{ parameters.name }}
      defaultBranch: main
      sourcePath: .
~~~

Các input như repoUrl, description, defaultBranch và sourcePath được dùng theo schema của module. Token có thể lấy từ integration hoặc truyền qua secrets nếu template dùng user credentials.

GitLab action có thể trả output như remoteUrl, repoContentsUrl và projectId. projectId hữu ích khi các step tiếp theo cần tạo project variable, deploy token hoặc thao tác GitLab API.

### 9.4. Đăng ký Component

~~~yaml
  - id: register
    name: Register Component
    action: catalog:register
    input:
      repoContentsUrl: ${{ steps.publish.output.repoContentsUrl }}
      catalogInfoPath: /catalog-info.yaml
~~~

Nếu project đã tạo nhưng register thất bại, kiểm tra project tồn tại, descriptor đã được push, URL đọc được và đường dẫn catalogInfoPath chính xác trước khi retry.

### 9.5. Group lồng nhau và project owner

Không tự nối thêm query parameter owner vào repoUrl nếu RepoUrlPicker đã tạo owner. Với group/subgroup phức tạp, hãy kiểm tra giá trị repoUrl thực tế và action schema của phiên bản đang dùng. Nếu cần tạo group trước khi publish, dùng action GitLab tương ứng và truyền output group ID theo đúng ví dụ chính thức; tránh tạo query string trùng owner.

## 10. Publish lên Azure DevOps

Azure DevOps module cung cấp publish:azure để khởi tạo Git repository trong Azure DevOps và push nội dung workspace.

### 10.1. Cài module và integration

~~~bash
yarn --cwd packages/backend add @backstage/plugin-scaffolder-backend-module-azure
~~~

~~~yaml
integrations:
  azure:
    - host: dev.azure.com
      credentials:
        - personalAccessToken: ${AZURE_TOKEN}
~~~

~~~ts
backend.add(import('@backstage/plugin-scaffolder-backend'));
backend.add(import('@backstage/plugin-scaffolder-backend-module-azure'));
~~~

### 10.2. Định dạng repoUrl

Azure DevOps publish action dùng định dạng:

~~~text
dev.azure.com?organization=<organization>&project=<project>&repo=<repository>
~~~

Ví dụ:

~~~yaml
repoUrl: dev.azure.com?organization=acme&project=payments&repo=payment-api
~~~

Trong template thực tế, nên lấy giá trị từ RepoUrlPicker:

~~~yaml
repoUrl:
  title: Azure DevOps repository
  type: string
  ui:field: RepoUrlPicker
  ui:options:
    allowedHosts:
      - dev.azure.com
    allowedOrganizations:
      - acme
    allowedProjects:
      - payments
~~~

### 10.3. Publish action

~~~yaml
steps:
  - id: publish
    name: Publish to Azure DevOps
    action: publish:azure
    input:
      repoUrl: ${{ parameters.repoUrl }}
      description: Service ${{ parameters.name }}
      defaultBranch: main
      gitCommitMessage: Initial project setup
~~~

Theo schema module hiện hành, publish:azure hỗ trợ các input:

- repoUrl: organization, project và repository.
- description: mô tả repository.
- defaultBranch: branch mặc định; tài liệu module hiện tại ghi default là master, nên khai báo main nếu tổ chức dùng main.
- sourcePath: thư mục con trong workspace sẽ được publish; nếu bỏ qua, toàn bộ workspace được dùng.
- token: Personal Access Token nếu truyền riêng.
- gitCommitMessage, gitAuthorName, gitAuthorEmail: metadata commit.
- signCommit: ký commit nếu backend đã cấu hình khóa PGP phù hợp.

### 10.4. Output của Azure action

Module Azure hiện công bố các output:

| Output | Ý nghĩa |
| --- | --- |
| remoteUrl | URL repository |
| repoContentsUrl | URL web tới root repository |
| repositoryId | ID repository trong Azure DevOps |
| commitHash | Commit ban đầu được tạo |

Ví dụ đăng ký Component:

~~~yaml
  - id: register
    name: Register Component
    action: catalog:register
    input:
      repoContentsUrl: ${{ steps.publish.output.repoContentsUrl }}
      catalogInfoPath: /catalog-info.yaml

output:
  links:
    - title: Azure DevOps repository
      url: ${{ steps.publish.output.remoteUrl }}
    - title: Component trong Catalog
      entityRef: ${{ steps.register.output.entityRef }}
      icon: catalog
~~~

## 11. Publish lên Bitbucket Cloud

Bitbucket Cloud có action module riêng và integration key riêng. Không dùng module Server/Data Center cho bitbucket.org.

### 11.1. Cài module và integration

~~~bash
yarn --cwd packages/backend add @backstage/plugin-scaffolder-backend-module-bitbucket-cloud
~~~

~~~yaml
integrations:
  bitbucketCloud:
    - username: ${BITBUCKET_USERNAME}
      token: ${BITBUCKET_TOKEN}
~~~

~~~ts
backend.add(import('@backstage/plugin-scaffolder-backend'));
backend.add(
  import('@backstage/plugin-scaffolder-backend-module-bitbucket-cloud'),
);
~~~

Bitbucket Cloud integration hiện hỗ trợ API token, OAuth client credentials và các cơ chế tương thích. App Password là cơ chế cũ đã bị ngừng theo lộ trình của Atlassian; dùng API token cho cấu hình mới.

### 11.2. RepoUrlPicker

~~~yaml
parameters:
  - title: Repository Bitbucket Cloud
    required:
      - repoUrl
    properties:
      repoUrl:
        title: Repository
        type: string
        ui:field: RepoUrlPicker
        ui:options:
          allowedHosts:
            - bitbucket.org
          allowedOwners:
            - acme
~~~

RepoUrlPicker giúp chọn workspace và repository. Không tự tạo chuỗi repoUrl theo suy đoán; hãy dùng giá trị do picker trả về và kiểm tra action schema của module đang cài.

### 11.3. Publish action

~~~yaml
steps:
  - id: publish
    name: Publish to Bitbucket Cloud
    action: publish:bitbucketCloud
    input:
      repoUrl: ${{ parameters.repoUrl }}
~~~

Module Cloud còn có action tạo Pull Request và chạy Bitbucket Pipelines. Nếu template cần các thao tác đó, hãy kiểm tra /create/actions để xem input schema và quyền bổ sung.

Sau khi publish, đọc output của action theo schema backend đang chạy. Không giả định mọi action module có cùng tập output; dùng output được liệt kê trong /create/actions để nối với catalog:register hoặc task output.

## 12. Publish lên Bitbucket Server / Data Center

Bitbucket Server/Data Center dùng module và integration riêng. Host thường là domain nội bộ, ví dụ bitbucket.example.internal.

### 12.1. Cài module và integration

~~~bash
yarn --cwd packages/backend add @backstage/plugin-scaffolder-backend-module-bitbucket-server
~~~

~~~yaml
integrations:
  bitbucketServer:
    - host: bitbucket.example.internal
      apiBaseUrl: https://bitbucket.example.internal/rest/api/1.0
      token: ${BITBUCKET_SERVER_TOKEN}
~~~

~~~ts
backend.add(import('@backstage/plugin-scaffolder-backend'));
backend.add(
  import('@backstage/plugin-scaffolder-backend-module-bitbucket-server'),
);
~~~

### 12.2. Chọn project và repository

~~~yaml
parameters:
  - title: Repository nội bộ
    required:
      - repoUrl
    properties:
      repoUrl:
        title: Bitbucket Server repository
        type: string
        ui:field: RepoUrlPicker
        ui:options:
          allowedHosts:
            - bitbucket.example.internal
          allowedProjects:
            - PAY
            - PLAT
~~~

Host phải khớp cấu hình bitbucketServer integration. Project key và repository slug phải tồn tại hoặc được phép tạo theo quyền của token.

### 12.3. Publish action

~~~yaml
steps:
  - id: publish
    name: Publish to Bitbucket Server
    action: publish:bitbucketServer
    input:
      repoUrl: ${{ parameters.repoUrl }}
~~~

Module Server có action tạo Pull Request riêng. Hãy phân biệt Server/Data Center với Bitbucket Cloud khi chọn package, action ID và integration key.

## 13. Tạo repository mới hay cập nhật repository có sẵn?

Đây là quyết định quan trọng trước khi chọn action.

| Mục tiêu | Action điển hình | Hành vi |
| --- | --- | --- |
| Tạo repository GitHub mới | publish:github | Tạo repo và push nội dung workspace |
| Đề xuất thay đổi lên GitHub repo hiện có | publish:github:pull-request | Tạo branch và Pull Request |
| Tạo GitLab project mới | publish:gitlab | Tạo project và push nội dung |
| Đề xuất thay đổi lên GitLab project hiện có | publish:gitlab:merge-request | Tạo branch và Merge Request |
| Tạo Azure DevOps Git repo | publish:azure | Tạo repository và push nội dung |
| Tạo Bitbucket Cloud repo | publish:bitbucketCloud | Tạo repository và publish nội dung |
| Đề xuất thay đổi Bitbucket Cloud | publish:bitbucketCloud:pull-request | Tạo Pull Request |
| Tạo Bitbucket Server/Data Center repo | publish:bitbucketServer | Tạo repository và publish nội dung |
| Đề xuất thay đổi Bitbucket Server | publish:bitbucketServer:pull-request | Tạo Pull Request |

Tên action có thể thay đổi theo phiên bản/module. Luôn kiểm tra action registry của backend.

### 13.1. Tạo repository mới

Dùng publish action khi người dùng muốn tạo một repository độc lập từ skeleton. Action thường khởi tạo Git, tạo repository/project ở SCM và push workspace.

Sau khi action thành công, có thể dùng output để hiển thị liên kết repository, đăng ký catalog-info.yaml, lưu repository ID vào hệ thống quản lý nội bộ hoặc chạy bước cấu hình branch protection/CI nếu template yêu cầu.

### 13.2. Cập nhật repository hiện có

Nếu mục tiêu là cập nhật một repository đã tồn tại, hãy dùng action Pull Request/Merge Request tương ứng. Workflow thường cần repoUrl, branch mới, title/description cho PR/MR, sourcePath hoặc targetPath nếu chỉ cập nhật một thư mục và token có quyền tạo branch cùng Pull/Merge Request.

Không chạy publish action tạo repository mới với repoUrl đã tồn tại nếu action không được thiết kế để làm việc đó. Có thể nhận lỗi conflict hoặc repository already exists.

### 13.3. Khi provider không có action PR/MR tương ứng

Không phải mọi SCM module đều có cùng bộ action. Azure module tập trung vào publish:azure trong tài liệu action hiện hành. Nếu cần mở Pull Request cho Azure DevOps, hãy xác định module/action phù hợp hoặc xây dựng custom action theo API Azure DevOps. Không giả định action của GitHub/GitLab có thể dùng với Azure chỉ bằng cách đổi repoUrl.

## 14. Một Template hỗ trợ nhiều SCM provider

Một Template có thể hỗ trợ nhiều SCM provider, nhưng action ID phải được khai báo tĩnh. Không thể truyền chuỗi tùy ý vào trường action và kỳ vọng Scaffolder tự tải module tương ứng.

Có hai cách tổ chức:

### 14.1. Tách Template theo provider

Ví dụ Java Service — GitHub, Java Service — GitLab và Java Service — Azure DevOps.

Ưu điểm:

- Parameters chỉ chứa field của provider đó.
- Quyền và credential rõ ràng.
- Action steps đơn giản.
- Ít nhánh điều kiện và dễ kiểm thử.

Nhược điểm là có thể phải duy trì nhiều descriptor và skeleton giống nhau. Có thể dùng repository chung hoặc skeleton dùng lại để tránh sao chép nội dung.

### 14.2. Một Template với các nhánh có điều kiện

Có thể có parameter provider và các step publish riêng, mỗi step dùng if để chạy đúng provider. Mỗi nhánh cần có bước đăng ký Catalog và output tương ứng; không tham chiếu output của step đã bị skip.

Ví dụ ý tưởng:

~~~yaml
steps:
  - id: publishGithub
    if: ${{ parameters.provider === 'github' }}
    action: publish:github
    input:
      repoUrl: ${{ parameters.repoUrl }}

  - id: publishGitlab
    if: ${{ parameters.provider === 'gitlab' }}
    action: publish:gitlab
    input:
      repoUrl: ${{ parameters.repoUrl }}

  - id: publishAzure
    if: ${{ parameters.provider === 'azure' }}
    action: publish:azure
    input:
      repoUrl: ${{ parameters.repoUrl }}
~~~

Đây chỉ là phần publish minh họa. Để hoàn thiện workflow, cần thêm register step/output cho từng nhánh hoặc dùng một bước trung gian có logic rõ ràng để chọn output hợp lệ.

Nếu provider khác nhau nhiều về namespace, project, visibility, credential và quy trình phê duyệt, tách Template thường dễ vận hành hơn.

## 15. Nối output publish với Catalog và task output

Publish action thường trả dữ liệu cần cho step tiếp theo. Các output phổ biến có thể gồm remoteUrl, repoContentsUrl, repositoryId/projectId hoặc commitHash. Tên và tập output khác nhau theo action module. Kiểm tra schema của action đã cài thay vì dựa vào một output chung cho tất cả provider.

Ví dụ với action trả repoContentsUrl:

~~~yaml
steps:
  - id: publish
    action: publish:github
    input:
      repoUrl: ${{ parameters.repoUrl }}

  - id: register
    action: catalog:register
    input:
      repoContentsUrl: ${{ steps.publish.output.repoContentsUrl }}
      catalogInfoPath: /catalog-info.yaml

output:
  links:
    - title: Repository
      url: ${{ steps.publish.output.remoteUrl }}
    - title: Component
      entityRef: ${{ steps.register.output.entityRef }}
      icon: catalog
~~~

Không hardcode URL Component nếu register action đã trả entityRef. Entity reference có thể phụ thuộc namespace hoặc cách render catalog-info.yaml.

### 15.1. catalogInfoPath phải đúng với skeleton

Nếu skeleton đặt descriptor ở root:

~~~text
catalog-info.yaml
~~~

thì catalogInfoPath thường là:

~~~text
/catalog-info.yaml
~~~

Nếu descriptor nằm trong thư mục khác, phải dùng đường dẫn tương ứng. Publish thành công nhưng register sai path sẽ khiến Catalog không tìm thấy file.

### 15.2. Đăng ký trước hay sau publish?

Với repository mới, publish phải hoàn tất trước khi catalog:register đọc URL nội dung repository. Nếu register chạy trước khi file được push, Catalog có thể không truy cập được descriptor.

Sau register, Catalog vẫn cần thời gian xử lý location và entity. Task hoàn tất không đảm bảo UI Catalog đã hiển thị entity ngay lập tức.

## 16. Quyền repository, branch và commit metadata

### 16.1. Repository visibility

Một số publish action hỗ trợ cấu hình visibility như public, private hoặc internal. Không giả định tất cả provider có cùng giá trị hoặc cùng default.

Đối với GitHub, tài liệu action cho phép cấu hình repoVisibility. Nếu không chỉ rõ, module có default riêng; hãy đặt rõ giá trị theo chính sách tổ chức.

Với GitLab, Bitbucket và Azure DevOps, kiểm tra action schema và quyền của token. Visibility có thể phụ thuộc loại project, workspace hoặc policy của tổ chức.

### 16.2. Branch mặc định

Nên khai báo defaultBranch nếu action hỗ trợ. Đừng giả định mọi SCM dùng cùng branch mặc định:

- GitHub action hiện hành mặc định main.
- Azure publish action docs hiện tại ghi master nếu không truyền defaultBranch.
- Các provider khác có thể phụ thuộc default hoặc cấu hình của nền tảng.

Template của tổ chức nên thống nhất convention, ví dụ main, và truyền rõ vào action khi schema hỗ trợ.

### 16.3. Commit author và message

Một số action cho phép truyền gitCommitMessage, gitAuthorName và gitAuthorEmail. Backstage cũng có cấu hình scaffolder.defaultAuthor và scaffolder.defaultCommitMessage cho publishing defaults được hỗ trợ.

~~~yaml
scaffolder:
  defaultAuthor:
    name: Backstage Scaffolder
    email: scaffolder@example.com
  defaultCommitMessage: Initial service scaffold
~~~

Nếu cần commit được ghi nhận là do developer thực hiện, hãy dùng user credential và author metadata theo chính sách SCM. Không tự điền email của người dùng nếu chưa có nguồn profile đáng tin cậy.

## 17. Bảo mật credential và đích publish

Publish action có thể tạo repository, ghi source code và thay đổi cấu hình SCM. Vì vậy, cần kiểm soát cả credential và URL đích.

### 17.1. Giới hạn host và owner

Dùng RepoUrlPicker với allowedHosts và allowedOwners/allowedProjects. Không cho phép người dùng nhập URL tùy ý nếu action có thể gửi credential tới host đó.

~~~yaml
repoUrl:
  type: string
  ui:field: RepoUrlPicker
  ui:options:
    allowedHosts:
      - github.com
    allowedOwners:
      - acme
~~~

Backend integration cũng phải giới hạn host đáng tin cậy. UI restriction không thay thế kiểm tra của backend hoặc SCM API.

### 17.2. Dùng quyền tối thiểu

Credential của mỗi provider cần quyền tạo repository/project và push source trong phạm vi dự kiến. Không cấp quyền organization admin nếu chỉ cần tạo repository.

Nếu template tạo thêm webhook, deploy key, repository secret, branch protection hoặc pipeline, những thao tác đó có thể cần quyền bổ sung. Chỉ cấp scope cần thiết cho action được dùng.

### 17.3. Không để lộ token

- Không đưa token vào parameters thông thường.
- Không ghi token vào file skeleton.
- Không in token trong debug:log.
- Không trả token qua output.
- Dùng secrets context hoặc backend environment secrets.
- Không commit file cấu hình chứa credential thật.

Các secret được truyền qua secrets context chỉ nên được action cần thiết sử dụng. Action tùy chỉnh phải tránh ghi secret vào log và checkpoint state.

### 17.4. Quyền chạy Template và audit

Không phải người dùng nào xem được Template cũng nên chạy mọi publish workflow. Dùng Scaffolder permissions để kiểm soát template/task/step/action theo chính sách của tổ chức.

Quyết định ai được tạo repository public, ai được tạo repository trong organization production, ai được truyền token và ai được chạy template có quyền deploy. Theo dõi audit event và SCM activity để truy vết người yêu cầu cùng credential thực sự đã dùng.

## 18. Troubleshooting theo từng lớp

| Triệu chứng | Lớp cần kiểm tra | Nguyên nhân thường gặp |
| --- | --- | --- |
| Action không xuất hiện trong /create/actions | Backend module | Package chưa cài hoặc module chưa đăng ký |
| Unknown action: publish:... | Template/backend | Action ID sai hoặc module không được nạp |
| Repository picker không hiện host | Integration/frontend | Host chưa có integration hoặc không nằm trong allowedHosts |
| Incomplete repository location | RepoUrlPicker | Thiếu owner/workspace/project/repo hoặc URL format sai |
| Authentication failed | Credential | Token hết hạn, sai host hoặc không đúng loại credential |
| Permission denied khi tạo repo | SCM authorization | Token thiếu quyền tạo repository/project hoặc push code |
| Repository already exists | Publish action | Đang dùng action tạo mới với repository đã tồn tại |
| Wrong namespace/group | RepoUrlPicker/repoUrl | Owner path hoặc project/workspace không đúng |
| GitLab project không tạo trong subgroup | GitLab namespace | Namespace path, group ID hoặc owner parameter không khớp |
| Azure repository không đúng project | Azure repoUrl | Organization/project/repo query fields sai |
| Bitbucket Cloud không xác thực | Integration | Dùng App Password cũ hoặc token/username không khớp |
| Push thành công nhưng Component không xuất hiện | Catalog registration | catalog-info.yaml thiếu, sai path hoặc Catalog processing lỗi |
| Task output không có link | Step outputs | Action output name khác với biểu thức template |
| Retry lỗi do repo tồn tại | Workflow state | Lần chạy trước đã tạo repository nhưng task thất bại ở step sau |

### 18.1. Action không tồn tại

Kiểm tra /create/actions và backend logs. So sánh action ID trong Template với ID thực tế, đặc biệt các tên Bitbucket Cloud/Server đã tách.

### 18.2. Repository picker báo URL không đầy đủ

Đảm bảo RepoUrlPicker đang dùng đúng host type và có đủ trường theo provider. Với Azure, cần chọn organization, project và repository. Với Bitbucket Cloud, cần workspace và repository. Với Bitbucket Server, cần project và repository.

Không tự nối thêm query string nếu picker đã tạo các trường đó. Nếu cần URL mặc định, hãy dùng định dạng mà picker/parser của đúng provider hỗ trợ.

### 18.3. Credential hợp lệ nhưng thiếu quyền

Một token có thể đọc repository nhưng không có quyền tạo repository hoặc push. Kiểm tra permission ở cấp organization, group, project và repository; xác minh token scope hoặc GitHub App installation permissions.

Nếu bật requireScmUserCredentials, xác nhận template đã yêu cầu token người dùng và publish action nhận đúng secrets key.

### 18.4. Repository được tạo nhưng Catalog register thất bại

Đây là lỗi nhiều bước. Không chạy lại ngay vì repository có thể đã tồn tại. Hãy kiểm tra:

1. Repository có được tạo không?
2. Commit đầu tiên có chứa catalog-info.yaml không?
3. Branch được publish có đúng branch mà URL output trỏ tới không?
4. repoContentsUrl có đúng host và path không?
5. catalogInfoPath có đúng vị trí file không?
6. Backend Catalog có quyền đọc repository không?
7. Location có bị Catalog rules từ chối hoặc processing error không?

Sau khi xử lý, có thể refresh/register lại location theo quy trình Catalog. Không xóa repository đã tạo chỉ để làm task chạy lại nếu không có lý do rõ ràng.

## 19. Quy trình kiểm thử trước production

### Bước 1 — Xác định provider và loại workflow

Ghi rõ SCM host, cloud/self-hosted, repository mới hay repository hiện có, namespace/project và branch convention.

### Bước 2 — Kiểm tra backend

- Scaffolder backend đã được cài.
- Provider action module đã được cài và đăng ký.
- Action ID xuất hiện trong /create/actions.
- Package version tương thích với Backstage app.

### Bước 3 — Kiểm tra integration và credential

- Host integration trùng host người dùng chọn.
- Credential còn hiệu lực.
- Credential có quyền tạo repository và push.
- Secret được nạp từ environment/secret manager.
- Nếu yêu cầu user token, RepoUrlPicker có requestUserCredentials và action nhận secrets đúng key.

### Bước 4 — Kiểm tra RepoUrlPicker

- allowedHosts chỉ gồm host được phép.
- Owner/workspace/project được giới hạn phù hợp.
- Repository name tuân theo quy ước.
- repoUrl được tạo đúng format provider.

### Bước 5 — Chạy thử trên repository sandbox

Dùng organization/project thử nghiệm và visibility riêng tư. Xem từng step trong Scaffolder task log. Không thử lần đầu bằng token production có quyền rộng.

### Bước 6 — Xác minh repository

Mở SCM trực tiếp và kiểm tra repository/project tồn tại, owner/workspace/project đúng, branch mặc định đúng, commit ban đầu có source code và descriptor, visibility và permission đúng chính sách.

### Bước 7 — Xác minh Catalog

Đọc catalog-info.yaml từ repository, kiểm tra entity name, owner, system, type và lifecycle. Sau đó tìm Component trong Catalog và xác nhận task output link đúng.

### Bước 8 — Thử lỗi và retry

Cố ý thử token thiếu quyền, repo đã tồn tại, sai path hoặc register thất bại trong môi trường sandbox. Ghi lại side effect đã xảy ra trước lỗi và xác định cách retry an toàn.

## 20. Thiết kế chuẩn publish cho DEVOPS_BACKSTAGE

Với portal doanh nghiệp, Platform team nên công bố một quy ước SCM rõ ràng:

| Quy ước | Giá trị mẫu |
| --- | --- |
| SCM mặc định | GitHub Enterprise hoặc GitLab theo tổ chức |
| Repository owner | Organization/group đã phê duyệt |
| Repository naming | Chữ thường, kebab-case |
| Default branch | main nếu provider/action hỗ trợ |
| Visibility | private/internal theo policy |
| Commit author | Service account hoặc user token theo audit policy |
| Catalog descriptor | /catalog-info.yaml |
| Component owner | Group do người dùng chọn từ Catalog |
| Template owner | Group Platform |
| Publish credentials | Service integration hoặc user token theo loại workflow |
| Repository creation | Chỉ qua template được phê duyệt |
| Existing repository updates | PR/MR workflow riêng |

Không nên cung cấp quá nhiều lựa chọn SCM nếu tổ chức không vận hành credential, permissions và support cho các provider đó. Một danh sách ngắn với quy ước rõ ràng giúp developer chọn đúng nơi lưu source code và giảm lỗi.

## 21. Bài tập thực hành

Team Platform cần cung cấp một Template Java Service cho hai nhóm Payments và Identity. Tổ chức có GitHub Enterprise và Azure DevOps. Mỗi lần tạo service phải render skeleton vào workspace, tạo repository trên provider người dùng chọn, đặt branch mặc định là main, push catalog-info.yaml với owner do người dùng chọn, đăng ký Component vào Software Catalog và trả link repository cùng Component.

Hãy thiết kế:

1. Backend module cần cài cho GitHub và Azure DevOps.
2. Integration config và credential tối thiểu cho từng SCM.
3. RepoUrlPicker parameters với allowedHosts/allowedOwners/allowedProjects.
4. Hai publish step có điều kiện theo provider, dùng action ID tĩnh.
5. Cách nối output repoContentsUrl tới catalog:register cho từng nhánh.
6. Cách chọn backend integration token hoặc user token.
7. Cách xử lý nếu repository đã được tạo nhưng register thất bại.
8. Các kiểm thử với token thiếu quyền, sai project, sai branch và repository tồn tại.
9. Cách xác minh Component cuối cùng trong Catalog.
10. Vì sao không thể dùng publish:github cho Azure DevOps chỉ bằng cách đổi repoUrl.

**Gợi ý đối chiếu:**

- GitHub dùng @backstage/plugin-scaffolder-backend-module-github và action publish:github.
- Azure DevOps dùng @backstage/plugin-scaffolder-backend-module-azure và action publish:azure.
- Azure repoUrl chứa organization, project và repo.
- Mỗi provider có step publish riêng; action ID không phải biểu thức động.
- Mỗi nhánh publish cần register step tương ứng hoặc một cơ chế hợp nhất output đã được kiểm tra.
- Dùng main tường minh thay vì dựa vào default khác nhau giữa provider.
- repoContentsUrl là đầu vào cho catalog:register; remoteUrl là link repository.
- Nếu publish đã tạo repo, kiểm tra repository và descriptor trước khi retry.

## 22. Ghi nhớ

- Chọn publish action theo đúng SCM provider và loại triển khai cloud/self-hosted.
- GitHub dùng publish:github; GitLab dùng publish:gitlab; Azure DevOps dùng publish:azure.
- Bitbucket Cloud và Bitbucket Server/Data Center có module/action riêng: publish:bitbucketCloud và publish:bitbucketServer.
- Action publish tạo repository mới; action Pull Request/Merge Request dùng để đề xuất thay đổi trên repository hiện có.
- RepoUrlPicker tạo repoUrl theo provider và nên giới hạn allowedHosts, owner, project và repository.
- Backend action module và SCM integration đều phải được cấu hình.
- Chọn rõ backend integration credential hay user SCM credential; không để token xuất hiện trong parameters, source code hoặc output.
- requireScmUserCredentials có thể buộc built-in SCM mutation actions dùng token do người dùng cung cấp.
- Output remoteUrl dùng để mở repository; repoContentsUrl thường được truyền sang catalog:register.
- Không giả định output/input giống nhau giữa các provider; kiểm tra /create/actions.
- Publish thành công không đảm bảo Catalog register thành công; xác minh descriptor và Catalog processing.
- Khi task lỗi sau publish, kiểm tra side effect đã xảy ra trước khi retry.

## Tài liệu tham khảo

1. [Backstage — Built-in Actions](https://backstage.io/docs/features/software-templates/builtin-actions/) — danh sách action modules, cách cài backend module và trang /create/actions.
2. [Backstage — Writing Templates](https://backstage.io/docs/features/software-templates/writing-templates/) — RepoUrlPicker, parameters, step inputs, action outputs và user SCM credentials.
3. [Backstage — Software Template Configuration](https://backstage.io/docs/features/software-templates/configuration/) — publishing defaults, default environment, secrets và requireScmUserCredentials.
4. [Backstage — GitHub Scaffolder Module](https://backstage.io/api/next/modules/_backstage_plugin-scaffolder-backend-module-github.html) — publish:github, Pull Request và các GitHub actions.
5. [Backstage — GitLab Scaffolder Module](https://backstage.io/api/next/modules/_backstage_plugin-scaffolder-backend-module-gitlab.html) — publish:gitlab, Merge Request và các GitLab actions.
6. [Backstage — Azure DevOps Scaffolder Module](https://backstage.io/api/next/modules/_backstage_plugin-scaffolder-backend-module-azure.html) — publish:azure, repoUrl format, inputs và outputs.
7. [Backstage — Bitbucket Cloud Scaffolder Module](https://backstage.io/api/next/modules/_backstage_plugin-scaffolder-backend-module-bitbucket-cloud.html) — publish:bitbucketCloud và Bitbucket Pipelines action.
8. [Backstage — Bitbucket Server Scaffolder Module](https://backstage.io/api/next/modules/_backstage_plugin-scaffolder-backend-module-bitbucket-server.html) — publish:bitbucketServer và Pull Request action.
9. [Backstage — Integrations](https://backstage.io/docs/integrations/) — cấu hình credential và host của các SCM provider.
10. [Backstage — RepoUrlPicker Options](https://backstage.io/docs/features/software-templates/ui-options-examples/) — allowedHosts, allowedOwners, allowedProjects, allowedRepos và requestUserCredentials.
11. [Backstage — Bitbucket Cloud Integration](https://backstage.io/docs/integrations/bitbucketCloud/locations/) — API token, App Password cũ và OAuth credentials.
12. [Backstage — Azure DevOps Publish Action](https://backstage.io/api/next/modules/_backstage_plugin-scaffolder-backend-module-azure.html) — branch mặc định, sourcePath và commit metadata.
