# Thiết lập discovery hoặc đồng bộ tổ chức bằng module tương ứng

## Mục tiêu học tập

Sau bài học thuộc chương **Tích hợp SCM**, bạn có thể:

1. Phân biệt repository discovery với organization sync trong Software Catalog.
2. Chọn đúng backend module cho GitHub, GitLab hoặc Azure DevOps.
3. Cấu hình SCM integration, entity provider, đường dẫn descriptor, bộ lọc và lịch quét.
4. Bổ sung webhook/event để cập nhật nhanh khi repository hoặc membership thay đổi.
5. Đồng bộ User/Group từ GitHub hoặc GitLab khi SCM là nguồn có thẩm quyền cho nhóm kỹ thuật.
6. Kiểm tra entity được phát hiện, xử lý lỗi xác thực, giới hạn API và xung đột nguồn dữ liệu.

Trong mô-đun **DEVOPS_BACKSTAGE**, Software Catalog cần đọc metadata phần mềm từ các hệ thống SCM và có thể dùng dữ liệu tổ chức của SCM để xây dựng quan hệ owner. Backstage cung cấp các module tích hợp theo từng nền tảng. Bài học này hướng dẫn cách chọn và cấu hình module phù hợp, đồng thời làm rõ hai luồng có mục đích khác nhau: **repository discovery** tìm descriptor phần mềm trong repository; **organization sync** đưa User và Group vào Catalog.

## 1. Repository discovery và organization sync

Hai tính năng có thể cùng sử dụng một hệ thống SCM nhưng tạo ra các loại entity khác nhau:

| Luồng | Đầu vào | Kết quả trong Catalog | Dùng khi |
| --- | --- | --- | --- |
| **Repository discovery** | Danh sách repository, branch và đường dẫn descriptor như `catalog-info.yaml` | Location được phát hiện; Catalog tiếp tục ingest và xử lý Component, API, Resource hoặc entity khác trong descriptor | Muốn tự động tìm phần mềm trong nhiều repository |
| **Organization sync** | Tổ chức, team, thành viên và cấu trúc nhóm trên SCM | Entity User, Group và relations về membership | SCM là nguồn quản lý team kỹ thuật và membership |

Ví dụ: GitHub Discovery tìm catalog-info.yaml trong các repository của tổ chức example-org. Catalog xử lý những descriptor được tìm thấy và tạo Component. GitHub Org Provider đọc organization/team membership và tạo User/Group. Một Component có thể khai báo spec.owner trỏ tới group:default/team-billing; relation ownership chỉ có ý nghĩa điều hướng đầy đủ khi Group tương ứng đã được đăng ký.

```mermaid
flowchart TB
  SCM["GitHub / GitLab / Azure DevOps"]
  DISC["Repository Discovery Provider"]
  LOC["Catalog Locations"]
  PROCESS["Catalog ingestion + processing"]
  SOFTWARE["Component / API / Resource / System"]
  ORG["Organization Provider"]
  PEOPLE["User / Group / membership"]
  PORTAL["Backstage Catalog UI"]
  SCM --> DISC
  DISC --> LOC
  LOC --> PROCESS
  PROCESS --> SOFTWARE
  SCM --> ORG
  ORG --> PEOPLE
  SOFTWARE --> PORTAL
  PEOPLE --> PORTAL
```

Không cần bật cả hai luồng nếu tổ chức chỉ có một nhu cầu. Nếu danh tính và membership được quản lý bởi Entra ID hoặc LDAP, hãy để nguồn đó làm chủ quản User/Group; không import thêm các team SCM có ý nghĩa khác vào cùng namespace như thể chúng là một nhóm tổ chức.

## 2. Chuẩn bị trước khi cài module

Trước khi cấu hình provider, hãy thống nhất:

- **Nguồn SCM:** GitHub.com, GitHub Enterprise, GitLab.com, GitLab self-managed hay Azure DevOps Services/Server.
- **Phạm vi discovery:** tổ chức, project, group, repository, branch và path được phép quét.
- **Descriptor convention:** tên file catalog-info.yaml hoặc tên khác, vị trí và branch chuẩn.
- **Credential:** GitHub App, token hoặc service identity có quyền tối thiểu cần thiết.
- **Provider ID:** định danh ổn định cho từng tập repository hoặc organization provider.
- **Lịch đồng bộ:** tần suất quét phù hợp với số repository, giới hạn API và yêu cầu độ mới.
- **Quy trình loại bỏ:** cách xử lý repository archive, xóa file descriptor, chuyển owner hoặc repository chuyển tổ chức.

Các entity provider của SCM thường không được cài sẵn trong backend mới. Cần thêm package tương ứng và đăng ký module trong backend initialization. Những ví dụ bên dưới sử dụng backend system mới với backend.add(import(...)); nếu ứng dụng đang dùng backend legacy hoặc phiên bản khác, hãy đối chiếu cách đăng ký module của phiên bản đó.

## 3. GitHub repository discovery

GitHub Discovery quét organization hoặc GitHub App, tìm file descriptor theo catalogPath rồi đăng ký location cho Catalog xử lý. Tài liệu Backstage khuyến nghị discovery provider như một cách ingest entity thay cho việc duy trì static locations thủ công.

### Cài package và đăng ký backend module

Từ thư mục gốc ứng dụng Backstage:

```bash
yarn --cwd packages/backend add @backstage/plugin-catalog-backend-module-github
```

Trong packages/backend/src/index.ts:

```ts
backend.add(import('@backstage/plugin-catalog-backend'));
backend.add(import('@backstage/plugin-catalog-backend-module-github'));
```

### Cấu hình GitHub integration

Thêm credential ở root app-config.yaml hoặc file cấu hình riêng của môi trường:

```yaml
integrations:
  github:
    - host: github.com
      token: ${GITHUB_TOKEN}
```

GitHub Enterprise cần một entry riêng với host và các URL API/raw tương ứng với instance. Credential phải được cấp qua secret manager hoặc biến môi trường; không commit token vào repository.

GitHub Discovery hỗ trợ Personal Access Token hoặc GitHub App. Theo tài liệu Backstage, PAT cần ít nhất scope repo để đọc component; GitHub App cần quyền Contents: Read-only cho thao tác đọc descriptor. Với tổ chức production, GitHub App thường giúp giới hạn quyền theo repository và quản lý installation tốt hơn.

### Cấu hình discovery provider

Ví dụ quét repository có tên bất kỳ trong organization example-org, đọc descriptor ở root branch main:

```yaml
catalog:
  providers:
    github:
      engineering:
        organization: example-org
        catalogPath: /catalog-info.yaml
        filters:
          branch: main
          repository: '.*'
        schedule:
          frequency: { minutes: 30 }
          timeout: { minutes: 5 }
```

engineering là provider ID; hãy giữ ổn định ID này qua các lần triển khai. Các tùy chọn quan trọng:

| Trường | Ý nghĩa |
| --- | --- |
| organization | Organization cần quét; dùng app thay cho organization khi cấu hình discovery theo GitHub App |
| catalogPath | Đường dẫn descriptor trong repository; mặc định là /catalog-info.yaml, có thể dùng glob như /services/**/*.yaml |
| filters.branch | Branch được quét; nếu bỏ qua, provider dùng default branch của repository |
| filters.repository | Regex lọc tên repository |
| filters.topic.include / exclude | Lọc repository theo GitHub topics |
| filters.visibility | Lọc public, internal hoặc private |
| filters.allowArchived | Cho phép đưa repository archived vào discovery; mặc định không bao gồm |
| validateLocationsExist | Kiểm tra location có tồn tại trước khi phát; không kết hợp với wildcard catalogPath |
| schedule | Lịch quét và thời gian tối đa cho một lượt chạy |

Provider ID khác nhau cho phép cấu hình nhiều organization, host, branch hoặc path. Không nên tạo một provider quét toàn bộ mọi repository ngay từ đầu; hãy giới hạn bằng organization, repository regex, topic hoặc visibility để kiểm soát phạm vi.

### Giới hạn API và lịch quét

Mỗi lần discovery có thể tạo nhiều request tới GitHub; sau khi phát location, Catalog còn phải đọc descriptor để xử lý entity. GitHub có rate limit API, vì vậy tăng tần suất quét không phải lúc nào cũng làm dữ liệu mới nhanh hơn. Theo dõi rate limit và điều chỉnh schedule.frequency, timeout hoặc pageSizes.repositories khi gặp lỗi giới hạn truy vấn.

Nếu repository có nhiều descriptor, dùng catalogPath với glob có kiểm soát. Tránh glob quá rộng khiến provider tạo lượng lớn location không cần thiết. Khi dùng wildcard, không bật validateLocationsExist vì API có giới hạn đối với cách xác minh đường dẫn.

Tài liệu: [GitHub Discovery](https://backstage.io/docs/integrations/github/discovery/).

## 4. GitLab repository discovery

GitLab Discovery dùng entity provider để quét GitLab instance, group hoặc subgroup và tìm file descriptor. Provider không được cài mặc định trong backend.

### Cài package và đăng ký module

```bash
yarn --cwd packages/backend add @backstage/plugin-catalog-backend-module-gitlab
```

Trong packages/backend/src/index.ts:

```ts
backend.add(import('@backstage/plugin-catalog-backend'));
backend.add(import('@backstage/plugin-catalog-backend-module-gitlab'));
```

### Cấu hình GitLab integration

```yaml
integrations:
  gitlab:
    - host: gitlab.com
      token: ${GITLAB_TOKEN}
```

Với GitLab self-managed, thay host bằng hostname của instance; có thể cần khai báo apiBaseUrl nếu endpoint API không theo mặc định. Tài liệu GitLab Locations hiện mô tả token integration với các scope api, read_repository và write_repository; hãy đối chiếu yêu cầu của phiên bản đang dùng và tách credential đọc/ghi theo khả năng của các workflow thay vì dùng một token rộng quyền cho mọi tác vụ.

### Cấu hình provider

Ví dụ chỉ quét group platform/services, branch main, file catalog-info.yaml:

```yaml
catalog:
  providers:
    gitlab:
      platformServices:
        host: gitlab.com
        group: platform/services
        branch: main
        entityFilename: catalog-info.yaml
        skipForkedRepos: true
        includeArchivedRepos: false
        projectPattern: '[\s\S]*'
        excludeRepos:
          - platform/services/sandbox
        schedule:
          frequency: { minutes: 30 }
          timeout: { minutes: 5 }
```

platformServices là provider ID. Các trường thường dùng:

- host: phải khớp host đã khai báo dưới integrations.gitlab.
- group: group/subgroup được quét; nếu bỏ qua, provider có thể quét phạm vi rộng của instance. Nên giới hạn group khi có thể.
- branch: branch được dùng để tìm descriptor; fallbackBranch hỗ trợ trường hợp không có default branch được cấu hình.
- entityFilename: tên file cần tìm, mặc định là catalog-info.yaml.
- skipForkedRepos và includeArchivedRepos: kiểm soát repository fork hoặc archived.
- groupPattern, projectPattern, excludeRepos: lọc group và project.
- useSearch: dùng Group Search API để tìm file; tài liệu hiện hành nêu tính năng này cần GitLab Premium hoặc Ultimate.
- schedule: cần cấu hình cho provider theo scheduler của Backstage.

GitLab Discovery có thể nhận webhook push để cập nhật theo sự kiện. Khi chưa cấu hình Events, provider vẫn có thể chạy theo lịch; thay đổi sẽ xuất hiện sau lượt quét tiếp theo.

Tài liệu: [GitLab Discovery](https://backstage.io/docs/integrations/gitlab/discovery/) và [GitLab Locations](https://backstage.io/docs/integrations/gitlab/locations/).

## 5. Azure DevOps repository discovery

Azure DevOps Discovery tìm descriptor trong các repository thuộc organization/project. Provider dựa trên **Code Search** của Azure DevOps, vì vậy tính năng này cần được bật và lập chỉ mục trước khi discovery hoạt động.

### Kiểm tra điều kiện tiên quyết

- Với Azure DevOps Services, kiểm tra Code Search extension trong Organization Settings.
- Với Azure DevOps Server, kiểm tra extension trong Collection Settings.
- Nếu chưa có, cài Code Search từ Visual Studio Marketplace.
- Nếu chỉ định branch, bảo đảm branch đã nằm trong danh sách Searchable branches của repository; sau khi thêm branch, cần chờ chỉ mục hoàn tất.

### Cài package và đăng ký module

```bash
yarn --cwd packages/backend add @backstage/plugin-catalog-backend-module-azure
```

Trong packages/backend/src/index.ts:

```ts
backend.add(import('@backstage/plugin-catalog-backend'));
backend.add(import('@backstage/plugin-catalog-backend-module-azure'));
```

### Cấu hình Azure integration

Với Azure DevOps Services, Backstage hỗ trợ PAT, service principal và managed identity. Ví dụ PAT:

```yaml
integrations:
  azure:
    - host: dev.azure.com
      credentials:
        - personalAccessToken: ${AZURE_DEVOPS_TOKEN}
```

Nếu chạy trên Azure resource hỗ trợ Managed Identity, cân nhắc dùng workload identity thay cho secret dài hạn. Service principal/managed identity chỉ phù hợp với Azure DevOps organization được hỗ trợ bởi Microsoft Entra ID; Azure DevOps Server on-premises cần phương thức xác thực khác theo tài liệu tích hợp.

### Cấu hình discovery provider

```yaml
catalog:
  providers:
    azureDevOps:
      billingServices:
        organization: example-org
        project: Billing
        repository: service-*
        path: /catalog-info.yaml
        schedule:
          frequency: { minutes: 30 }
          timeout: { minutes: 5 }
```

Các trường chính:

| Trường | Ý nghĩa |
| --- | --- |
| organization | Organization slug hoặc collection |
| project | Project cần tìm; hỗ trợ wildcard * |
| repository | Repository name hoặc pattern; nếu bỏ qua có thể tìm toàn bộ repository |
| path | Đường dẫn descriptor; mặc định /catalog-info.yaml, hỗ trợ pattern |
| branch | Branch cần tìm; phải được thêm vào Searchable branches |
| host | Dùng cho Azure DevOps Server hoặc domain legacy; mặc định cloud là dev.azure.com |
| schedule | Lịch quét; nên đặt rõ để kiểm soát tải |

Provider ID billingServices nhận diện dataset được quản lý. Giữ ID ổn định khi đổi bộ lọc hoặc lịch quét.

Tài liệu: [Azure DevOps Discovery](https://backstage.io/docs/integrations/azure/discovery/) và [Azure DevOps Locations](https://backstage.io/docs/integrations/azure/locations/).

## 6. Đồng bộ organization data từ GitHub

Nếu GitHub là nguồn có thẩm quyền cho team kỹ thuật và membership, dùng GitHub Org provider để tạo User/Group entities.

### Cài module

```bash
yarn --cwd packages/backend add @backstage/plugin-catalog-backend-module-github-org
```

Trong packages/backend/src/index.ts:

```ts
backend.add(import('@backstage/plugin-catalog-backend'));
backend.add(import('@backstage/plugin-catalog-backend-module-github-org'));
```

### Cấu hình

```yaml
catalog:
  providers:
    githubOrg:
      - id: githubEngineering
        githubUrl: https://github.com
        orgs:
          - example-org
        schedule:
          initialDelay: { seconds: 30 }
          frequency: { hours: 1 }
          timeout: { minutes: 50 }
```

Provider ID githubEngineering phải ổn định. Thay đổi ID có thể khiến entity cũ bị orphan hoặc phát sinh xung đột nguồn. Khi chỉ có một organization, Group entities được tạo trong namespace default; khi cấu hình nhiều organization, namespace Group có thể dùng tên organization.

Provider tạo User và Group, nhưng **không cung cấp đăng nhập**. Vẫn cần cấu hình Auth provider và sign-in resolver riêng để liên kết tài khoản đăng nhập với User entity. Quyền GitHub App/PAT phải đủ đọc organization, teams và membership. GitHub App có thể hỗ trợ đồng bộ theo event khi EventsService nhận webhook organization, team, membership và installation.

Tài liệu: [GitHub Organizational Data](https://backstage.io/docs/integrations/github/org/).

## 7. Đồng bộ organization data từ GitLab

GitLab có organization provider để nhập User và Group từ GitLab instance. Cấu hình và package cần được đối chiếu với phiên bản Backstage đang dùng; tài liệu GitLab Org hiện hành được công bố ở nhánh Next, vì vậy không nên sao chép nguyên cấu hình nếu release đang triển khai chưa hỗ trợ cùng schema.

Ở những phiên bản có GitLab Org provider, các package liên quan gồm:

```bash
yarn --cwd packages/backend add @backstage/plugin-catalog-backend-module-gitlab @backstage/plugin-catalog-backend-module-gitlab-org
```

Module provider tổ chức được đăng ký trong backend:

```ts
backend.add(import('@backstage/plugin-catalog-backend'));
backend.add(import('@backstage/plugin-catalog-backend-module-gitlab-org'));
```

Ví dụ cấu hình provider theo group:

```yaml
catalog:
  providers:
    gitlab:
      engineeringTeams:
        host: gitlab.com
        orgEnabled: true
        group: example-org/engineering
        relations:
          - INHERITED
          - DESCENDANTS
        schedule:
          frequency: { minutes: 30 }
          timeout: { minutes: 5 }
```

GitLab Org provider cần GitLab integration có token; tài liệu hiện hành nêu scope read_api. Với GitLab.com, khi bật orgEnabled: true, trường group là bắt buộc để giới hạn cây group được import. relations có thể chọn:

- INHERITED: đưa thành viên từ group cha vào group con theo mô hình membership của GitLab.
- DESCENDANTS: tính thành viên từ subgroup vào group cha.
- SHARED_FROM_GROUPS: tính thành viên của group được mời/chia sẻ vào group hiện tại.

Chỉ bật các quan hệ phù hợp với cách tổ chức muốn thể hiện trong Catalog. Không tự suy diễn quyền GitLab từ relation membership trong Catalog.

Tài liệu: [GitLab Organizational Data](https://backstage.io/docs/next/integrations/gitlab/org/).

## 8. Cập nhật theo lịch và theo webhook

Discovery provider và organization provider thường hỗ trợ lịch đồng bộ. Một số provider còn nhận event để cập nhật nhanh hơn khi repository, team hoặc membership thay đổi.

| Provider | Event thường dùng | Mục đích |
| --- | --- | --- |
| GitHub Discovery | push, repository | Descriptor thay đổi, repository được tạo/đổi/xóa/chuyển |
| GitHub Org | organization, team, membership, installation | Tổ chức hoặc membership thay đổi |
| GitLab Discovery | push | Descriptor trong repository thay đổi |
| GitLab Org | group_create, group_destroy, group_rename, user_create, user_destroy, user_add_to_group, user_remove_from_group | Group/User và membership thay đổi |

### Ví dụ Events cho GitHub

Cài event backend và router:

```bash
yarn --cwd packages/backend add @backstage/plugin-events-backend @backstage/plugin-events-backend-module-github
```

Đăng ký trong backend:

```ts
backend.add(import('@backstage/plugin-events-backend'));
backend.add(import('@backstage/plugin-events-backend-module-github'));
```

Cấu hình endpoint HTTP và webhook secret:

```yaml
events:
  http:
    topics:
      - github
  modules:
    github:
      webhookSecret: ${GITHUB_WEBHOOK_SECRET}
```

Trong GitHub, cấu hình webhook gửi đến:

```text
https://backstage.example.com/api/events/http/github
```

Đăng ký event push và repository cho discovery. Nếu dùng organization provider, thêm event organization, team và membership. Webhook secret phải khớp với GITHUB_WEBHOOK_SECRET; kiểm tra Recent Deliveries sau khi lưu để xác nhận Backstage nhận được event.

### Ví dụ Events cho GitLab

GitLab Discovery nhận topic gitlab.push; GitLab Org provider có các topic thay đổi group/user/membership. Cài @backstage/plugin-events-backend và @backstage/plugin-events-backend-module-gitlab, sau đó cấu hình webhook secret:

```yaml
events:
  http:
    topics:
      - gitlab
  modules:
    gitlab:
      webhookSecret: ${GITLAB_WEBHOOK_SECRET}
```

Endpoint HTTP:

```text
https://backstage.example.com/api/events/http/gitlab
```

Với discovery, webhook cần phát push. Với organization sync, cấu hình system hook cho các event group/user/membership tương ứng. GitLab event router cần được bật để phân loại event tổng quát thành các topic chi tiết mà provider tiêu thụ. Chi tiết module/router có thể thay đổi theo phiên bản; đối chiếu tài liệu GitLab Events của release đang chạy.

Webhook/event là tối ưu độ mới, không thay thế việc cấu hình provider và lịch đồng bộ dự phòng. Nếu sự kiện bị mất hoặc endpoint tạm thời không truy cập được, lịch quét tiếp theo vẫn cần có khả năng khôi phục trạng thái.

## 9. Quy tắc bảo mật và quản trị nguồn

1. **Credential tối thiểu:** chỉ cấp quyền đọc repository/organization cần thiết; tách credential ghi của Scaffolder khỏi credential discovery khi có thể.
2. **Giữ secret ở backend:** token SCM, webhook secret và client secret chỉ được cấp qua secret manager hoặc biến môi trường.
3. **Giới hạn phạm vi:** không quét mọi repository nếu chỉ cần một nhóm dự án; loại repository sandbox, fork hoặc archived theo chính sách.
4. **Provider ID ổn định:** không đổi ID tùy tiện; ID gắn với nguồn quản lý entity và có thể ảnh hưởng orphaning.
5. **Một nguồn có thẩm quyền cho mỗi entity:** không để nhiều provider cùng phát một entity ref User/Group hoặc Component.
6. **Kiểm soát location:** discovery chỉ nên tin những SCM organization/project và branch đã được phê duyệt. Không cho phép repository bất kỳ đưa nội dung tùy ý vào Catalog nếu không có chính sách kiểm soát.
7. **Theo dõi rate limit:** điều chỉnh lịch, page size và phạm vi quét dựa trên số lượng repository và phản hồi API.
8. **Xử lý xóa an toàn:** phân biệt repository bị xóa thật với API timeout, thiếu quyền hoặc một lần scan thất bại. Không coi kết quả rỗng do lỗi truy cập là yêu cầu xóa toàn bộ entity.
9. **Không nhầm membership với authorization:** User thuộc Group trong Catalog không mặc nhiên có quyền ghi repository, chạy deployment hoặc đọc secret.

## 10. Kiểm tra kết quả sau khi cấu hình

Sau khi backend khởi động lại, hãy kiểm tra theo thứ tự:

### Kiểm tra SCM integration

- Backend đọc được cấu hình integrations.github, integrations.gitlab hoặc integrations.azure.
- Credential hợp lệ và có thể đọc organization/project/repository mục tiêu.
- Với GitHub Enterprise hoặc GitLab self-managed, host và API base URL khớp instance.
- Log không lộ token hoặc webhook secret.

### Kiểm tra provider

- Module đã được cài và đăng ký trong backend.
- Provider ID xuất hiện trong log/scheduler với lần chạy thành công.
- Phạm vi organization, group, project, repository, branch và path đúng.
- Lượt chạy không bị rate limit, timeout hoặc thiếu permission.
- Provider không tạo location trùng hoặc quét nhầm repository ngoài phạm vi.

### Kiểm tra Catalog entity

Với repository discovery:

1. Mở Catalog và tìm Component dự kiến.
2. Kiểm tra entity ref, owner, lifecycle, repository annotation và TechDocs reference.
3. Xác nhận descriptor trong branch/path đã cấu hình.
4. Kiểm tra processing errors nếu location có nhưng entity không xuất hiện.

Với organization sync:

1. Truy vấn User/Group bằng Catalog API.
2. Kiểm tra spec.profile, spec.memberOf, spec.parent, spec.children hoặc spec.members tùy provider.
3. Xác nhận relations trỏ tới entity ref tồn tại.
4. Kiểm tra provider không tạo entity trùng từ nguồn khác.
5. Thử sign-in resolver riêng nếu muốn liên kết đăng nhập; provider tổ chức không tự cấu hình authentication.

## 11. Xử lý lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Provider không xuất hiện sau khi cấu hình | Chưa cài package hoặc chưa đăng ký backend module | Kiểm tra dependency và backend initialization |
| GitHub discovery không tìm thấy descriptor | Sai organization, branch, catalogPath hoặc quyền Contents | Kiểm tra filters, branch mặc định, file path và GitHub App/PAT permissions |
| GitLab discovery không thấy project | Token/host/group sai, project pattern loại bỏ repository | Kiểm tra integration, group path, entityFilename, projectPattern và excludeRepos |
| Azure discovery không tìm thấy file | Code Search chưa bật hoặc branch chưa searchable | Cài/bật Code Search, thêm branch vào Searchable branches và chờ index |
| Provider chạy chậm hoặc bị throttling | Quét quá rộng hoặc lịch quá dày | Thu hẹp phạm vi, điều chỉnh schedule/page size và credential phù hợp |
| GitHub Org có User nhưng không có Group | Quyền đọc teams hoặc cấu hình organization chưa đúng | Kiểm tra GitHub App/PAT permissions và organization slug |
| GitLab Org import sai membership | Quan hệ inherited/descendants/shared chưa được cấu hình đúng | Rà soát relations và mô hình group/subgroup |
| Webhook nhận 401/không có event | Secret, endpoint, event type hoặc event router sai | Kiểm tra webhook delivery, secret, Events module và topic routing |
| Entity cũ vẫn còn sau khi repo biến mất | Provider chưa chạy lại hoặc nguồn khác vẫn phát entity | Kiểm tra provider ownership, lần chạy gần nhất và các location trùng |

## 12. Bài thực hành

**Bối cảnh:** công ty có GitHub Organization example-org với nhiều repository chứa catalog-info.yaml. Một số repository có Component; nhóm kỹ thuật và membership được quản lý trực tiếp trong GitHub. Backstage cần tự động phát hiện phần mềm và hiển thị owner.

**Yêu cầu:**

1. Cài @backstage/plugin-catalog-backend-module-github và đăng ký GitHub discovery provider.
2. Cấu hình integrations.github bằng GitHub App hoặc PAT có quyền đọc phù hợp.
3. Thiết lập provider ID, organization, catalogPath, branch, repository filter và schedule.
4. Cài GitHub Org provider, cấu hình organization và lịch đồng bộ User/Group.
5. Bổ sung webhook/event cho push, repository và membership nếu cần cập nhật nhanh.
6. Kiểm tra một Component, một User và một Group trong Catalog; xác nhận relation owner và membership.
7. Thử loại một repository khỏi phạm vi và mô tả cách kiểm tra entity được quản lý bởi provider.
8. Đề xuất cách tách quyền đọc discovery khỏi quyền ghi repository của Scaffolder.

**Tiêu chí hoàn thành:** repository discovery tạo location và entity đúng; organization provider tạo User/Group đúng; owner ref trỏ tới Group tồn tại; lịch quét có giới hạn; webhook được xác thực; lỗi rate limit hoặc timeout không làm mất hàng loạt entity.

## 13. Câu hỏi tự kiểm tra

1. Repository discovery khác organization sync ở đầu vào và loại entity được tạo như thế nào?
2. Vì sao GitHub Discovery và GitHub Org provider là hai package riêng?
3. catalogPath và filters.branch ảnh hưởng đến phạm vi GitHub discovery ra sao?
4. Vì sao GitLab Discovery cần cấu hình schedule và group scope?
5. Điều kiện Code Search ảnh hưởng thế nào tới Azure DevOps discovery?
6. Vì sao provider ID cần ổn định qua các lần triển khai?
7. Webhook thay thế hay bổ sung cho lịch đồng bộ?
8. Vì sao User/Group xuất hiện trong Catalog không đồng nghĩa người dùng đã đăng nhập được?

**Gợi ý:** discovery tìm descriptor và phát location; organization sync tạo User/Group; module discovery và org sync có trách nhiệm riêng; path/branch/filter quyết định repository được quét; Azure cần Code Search và searchable branch; provider ID gắn với nguồn quản lý entity; webhook giúp cập nhật nhanh còn schedule là cơ chế đồng bộ dự phòng; authentication và sign-in resolver là luồng riêng.

## Tài liệu tham khảo

- [Backstage – Integrations Overview](https://backstage.io/docs/integrations/) — cấu hình tích hợp SCM ở root app-config.yaml.
- [Backstage – GitHub Discovery](https://backstage.io/docs/integrations/github/discovery/) — provider, filter, schedule, GitHub App/PAT và webhook.
- [Backstage – GitHub Organizational Data](https://backstage.io/docs/integrations/github/org/) — đồng bộ User/Group từ GitHub Organization.
- [Backstage – GitLab Discovery](https://backstage.io/docs/integrations/gitlab/discovery/) — GitLab provider, group/project filter và webhook.
- [Backstage – GitLab Locations](https://backstage.io/docs/integrations/gitlab/locations/) — cấu hình host, API URL và token.
- [Backstage – GitLab Organizational Data](https://backstage.io/docs/next/integrations/gitlab/org/) — provider User/Group, membership và event topics; cần kiểm tra phiên bản hỗ trợ.
- [Backstage – Azure DevOps Discovery](https://backstage.io/docs/integrations/azure/discovery/) — Code Search, provider config và branch indexing.
- [Backstage – Azure DevOps Locations](https://backstage.io/docs/integrations/azure/locations/) — xác thực bằng PAT, service principal và managed identity.

Ví dụ trong bài là cấu hình tham khảo. Package, schema provider, permission và event support có thể thay đổi theo phiên bản Backstage; hãy đối chiếu tài liệu đúng release cùng chính sách SCM của tổ chức trước khi triển khai.
