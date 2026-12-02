# Vai trò của integrations trong đọc nguồn và xuất bản nội dung

> **Chương: Tích hợp SCM.** Trong **DEVOPS_BACKSTAGE**, Backstage kết nối với GitHub, GitLab, Bitbucket và Azure DevOps để đọc descriptor, lấy tài liệu, khám phá repository và xuất bản source code từ Software Templates. SCM integrations cung cấp cấu hình kết nối và cơ chế truy cập dùng chung cho nhiều plugin. Hiểu rõ vai trò của chúng giúp thiết kế luồng đọc/ghi an toàn, phân biệt credentials của backend với đăng nhập người dùng và tránh nhầm integration với plugin thực hiện nghiệp vụ.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích SCM integration cung cấp những gì cho Backstage và được cấu hình ở đâu.
2. Phân biệt integration, URL Reader, Catalog location/discovery provider, Scaffolder action và authentication provider.
3. Mô tả luồng Backstage đọc `catalog-info.yaml` hoặc source tree từ Git.
4. Sử dụng URL Reader trong backend plugin để đọc file, thư mục hoặc tìm file theo glob.
5. Giải thích cách Software Templates dùng integration và provider-specific action để tạo repository hoặc pull/merge request.
6. Mô tả TechDocs lấy source từ SCM và publish output sang storage như thế nào.
7. Tách quyền đọc và quyền ghi, quản lý token, GitHub App, host allowlist và secret.
8. Chẩn đoán lỗi credentials, URL, provider, publishing action, TechDocs generator và storage.

## 2. SCM integration giải quyết vấn đề gì?

Backstage thường cần truy cập repository từ nhiều tính năng khác nhau:

- **Software Catalog:** đọc `catalog-info.yaml` từ Git repository hoặc lấy metadata từ SCM provider.
- **Catalog Import:** cho người dùng nhập URL repository/descriptor và xem trước entity trước khi đăng ký.
- **Software Templates / Scaffolder:** lấy skeleton source, tạo repository mới, push code hoặc mở pull/merge request.
- **TechDocs:** tải source Markdown, `mkdocs.yml` và thư mục `docs/` để dựng tài liệu.
- **Backend plugin tùy biến:** đọc file cấu hình, manifest hoặc source tree từ Git provider.
- **SCM plugin:** hiển thị repository, pull request, commit hoặc thông tin liên quan đến source control.

Mỗi tính năng không nên tự viết một cơ chế xác thực Git riêng. SCM integration cung cấp cấu hình theo host và provider để các phần của Backstage có thể tái sử dụng.

Ví dụ GitHub integration:

```yaml
integrations:
  github:
    - host: github.com
      token: ${GITHUB_READ_TOKEN}
```

Integration nằm ở cấp gốc của `app-config.yaml`, vì nhiều core feature và plugin có thể sử dụng nó. Khóa con như `github`, `gitlab`, `bitbucketCloud`, `bitbucketServer` hoặc `azure` xác định provider; mỗi provider có cấu hình riêng.

**Integration không tự cài plugin, không tự khám phá mọi repository và không tự tạo repository.** Nó cung cấp thông tin kết nối, host matching, credentials hoặc khả năng đọc/ghi mà plugin/provider/action cụ thể sử dụng.

## 3. Phân biệt các thành phần trong luồng SCM

| Thành phần | Trách nhiệm | Ví dụ |
|---|---|---|
| SCM Integration | Khai báo provider/host và cách truy cập | `integrations.github` |
| URL Reader | Đọc file, cây thư mục hoặc tìm file trong SCM qua URL thân thiện | `urlReader.read(...)`, `readTree(...)`, `search(...)` |
| Catalog Location | Đăng ký một descriptor hoặc nguồn cụ thể cho Catalog đọc | `catalog.locations` |
| Discovery / Entity Provider | Tìm repository hoặc đồng bộ tập entity theo quy tắc | GitHub Discovery |
| Scaffolder Action | Thực hiện thao tác ghi hoặc xuất bản source | `publish:github`, `publish:gitlab` |
| Authentication Provider | Đăng nhập người dùng vào Backstage | `auth.providers.github` |
| SCM user auth | Xin quyền truy cập SCM theo danh tính người dùng khi frontend cần | `ScmAuthApi` |

```mermaid
flowchart TD
  SCM["GitHub / GitLab / Bitbucket / Azure DevOps"]
  CFG["SCM Integration<br/>app-config.yaml"]
  READER["URL Reader<br/>read / readTree / search"]
  CATALOG["Catalog location / Discovery"]
  SCAFF["Scaffolder action<br/>publish / pull request"]
  DOCS["TechDocs source preparation"]
  CUSTOM["Backend plugin tùy biến"]
  SCM --> CFG
  CFG --> READER
  READER --> CATALOG
  READER --> DOCS
  READER --> CUSTOM
  CFG --> SCAFF
  CATALOG --> ENTITY["Catalog entity"]
  SCAFF --> REPO["Repository / Pull Request"]
```

Có thể ghi nhớ theo hướng sau: integration là lớp kết nối; URL Reader là một dịch vụ đọc; Catalog provider/location quyết định dữ liệu nào được đưa vào Catalog; Scaffolder action thực hiện thao tác tạo hoặc xuất bản; auth provider xác thực người dùng.

## 4. Cấu hình SCM integrations

### 4.1 Cấu hình ở cấp gốc app-config.yaml

Ví dụ kết nối một số SCM phổ biến:

```yaml
integrations:
  github:
    - host: github.com
      token: ${GITHUB_READ_TOKEN}

  gitlab:
    - host: gitlab.com
      token: ${GITLAB_READ_TOKEN}

  bitbucketCloud:
    - username: ${BITBUCKET_USERNAME}
      appPassword: ${BITBUCKET_APP_PASSWORD}

  bitbucketServer:
    - host: bitbucket.example.com
      token: ${BITBUCKET_SERVER_READ_TOKEN}

  azure:
    - host: dev.azure.com
      token: ${AZURE_DEVOPS_READ_TOKEN}
```

Đây là cấu hình minh họa cho các host phổ biến. Với GitHub Enterprise, GitLab self-managed, Bitbucket Server/Data Center hoặc Azure DevOps Server, cần dùng hostname và phương thức xác thực đúng với hệ thống đang triển khai. Một số provider hỗ trợ nhiều dạng credentials hoặc cấu hình nâng cao; kiểm tra tài liệu provider thay vì sao chép một mẫu duy nhất cho mọi SCM.

Tên cấu hình Bitbucket Cloud và Bitbucket Server tách biệt. Không dùng lại khóa cũ `integrations.bitbucket` nếu phiên bản Backstage hiện tại yêu cầu `bitbucketCloud` hoặc `bitbucketServer`.

### 4.2 Quản lý credentials

Các placeholder trong ví dụ biểu diễn biến môi trường. Cấp giá trị ở backend runtime thông qua secret manager hoặc cơ chế quản lý secrets của nền tảng triển khai.

Nguyên tắc:

- Không commit token thật, app password, private key hoặc client secret vào Git.
- Không đặt credential backend trong cấu hình frontend được bundle xuống trình duyệt.
- Cấp quyền đọc repository cho chức năng đọc; chỉ cấp quyền ghi khi action cần tạo repository, commit hoặc pull/merge request.
- Tách credentials theo môi trường, tổ chức hoặc mục đích khi cần giới hạn phạm vi.
- Luân chuyển và thu hồi token khi người sở hữu rời tổ chức hoặc integration không còn được sử dụng.
- Không ghi header `Authorization`, token hoặc private key vào log.

Với GitHub, có thể dùng Personal Access Token hoặc GitHub App tùy mô hình quản trị. GitHub App thường cho phép giới hạn quyền theo organization/repository và tách installation rõ ràng. Với GitLab, Bitbucket và Azure DevOps, chọn token/service credential có scope tối thiểu theo tác vụ.

### 4.3 Một integration có thể phục vụ nhiều tính năng

Cùng một GitHub integration có thể được URL Reader dùng để tải file, Catalog dùng để đọc descriptor và một backend module khác dùng GitHub API. Tuy vậy, việc một tính năng hoạt động không chứng minh mọi tính năng khác đã được cấu hình:

- URL Reader đọc được file không chứng minh Scaffolder đã cài action `publish:github`.
- Scaffolder tạo được repository không chứng minh Catalog đã được cấu hình discovery.
- Catalog đọc được entity không chứng minh TechDocs generator và publisher đã hoạt động.
- Có `integrations.github` không chứng minh người dùng có thể đăng nhập bằng GitHub.

## 5. Luồng đọc source: URL Reader

### 5.1 URL Reader là gì?

URL Reader là backend service cung cấp cách đọc file, cây thư mục hoặc tìm file từ những hệ thống SCM mà Backstage hỗ trợ. Nó kết hợp URL thân thiện với trình duyệt và cách gọi API của provider để lấy nội dung, sử dụng integration tương ứng khi cần xác thực.

Ba thao tác chính:

| Phương thức | Mục đích | Ví dụ sử dụng |
|---|---|---|
| `read(url)` | Đọc một file | `catalog-info.yaml`, `README.md` |
| `readTree(url)` | Tải cây thư mục/repository hoặc thư mục con | Source docs, template skeleton |
| `search(urlPattern)` | Tìm file theo glob pattern | `**/catalog-info.yaml`, `**/*.md` |

URL Reader có thể trả về nội dung file và ETag khi provider hỗ trợ. ETag cho phép caller biết dữ liệu đã thay đổi hay chưa, giảm tải khi đọc lặp lại.

### 5.2 URL thân thiện thay vì raw URL

Với GitHub, URL Reader thường nhận URL có thể copy trực tiếp từ trình duyệt:

```text
https://github.com/acme/payments-service/blob/main/catalog-info.yaml
https://github.com/acme/payments-service/tree/main/docs
```

Không tự đổi URL thành `raw.githubusercontent.com` hoặc API URL nếu URL Reader của provider không hỗ trợ định dạng đó. URL Reader chuyển đổi URL thân thiện thành request phù hợp với API provider.

Các provider khác có cấu trúc URL riêng:

- GitLab có thể dùng đường dẫn `/-/blob/` hoặc `/-/tree/`.
- Bitbucket Cloud dùng cấu trúc `/src/<branch>/...`.
- Azure DevOps dùng URL repository/file theo organization và project.
- GitHub Enterprise hoặc SCM self-managed cần hostname đã khai báo trong integration.

Luôn dùng URL mà reader/provider tương ứng hỗ trợ.

### 5.3 Dùng URL Reader trong backend plugin

Trong backend system mới, plugin nhận `coreServices.urlReader` qua dependency injection:

```ts
import {
  coreServices,
  createBackendPlugin,
} from '@backstage/backend-plugin-api';

export const sourceInspector = createBackendPlugin({
  pluginId: 'source-inspector',

  register(env) {
    env.registerInit({
      deps: {
        urlReader: coreServices.urlReader,
      },

      async init({ urlReader }) {
        const file = await urlReader.read(
          'https://github.com/acme/payments-service/blob/main/catalog-info.yaml',
        );
        const contents = await file.buffer();

        const tree = await urlReader.readTree(
          'https://github.com/acme/payments-service/tree/main/docs',
        );

        // Xử lý contents và tree trong nghiệp vụ plugin.
      },
    });
  },
});
```

Đây là ví dụ minh họa điểm tích hợp; trong plugin thực tế, không nên tải repository ngay lúc backend khởi động. Hãy gọi reader theo request/job phù hợp, giới hạn kích thước dữ liệu, timeout và xử lý lỗi upstream.

Một số lưu ý:

- Kiểm tra hostname và nguồn URL được phép trước khi đọc.
- Chỉ đọc file cần thiết, tránh tải toàn bộ repository nếu một file đã đủ.
- Dùng ETag/cache khi dữ liệu được đọc lặp lại và provider hỗ trợ.
- Không tin nội dung repository như chỉ thị thực thi; parse và validate dữ liệu trước khi sử dụng.
- Ghi log URL đã loại bỏ thông tin nhạy cảm, loại lỗi và thời gian xử lý.

### 5.4 URL Reader trong Catalog

Khi đăng ký một location trỏ tới descriptor trong Git:

```yaml
catalog:
  locations:
    - type: url
      target: https://github.com/acme/payments-service/blob/main/catalog-info.yaml
      rules:
        - allow: [Component]
```

Catalog dùng cơ chế đọc URL/integration để lấy descriptor, sau đó xử lý entity theo pipeline. `catalog.locations` quyết định nguồn descriptor được đăng ký; integration giúp truy cập host/repository; Catalog processor mới validate và chuyển descriptor thành entity.

Nếu tổ chức có nhiều repository, có thể dùng SCM Discovery provider để tìm các repository phù hợp thay vì liệt kê location thủ công. Discovery provider và integration là hai thành phần riêng: provider quyết định quét đâu và tìm file nào, integration hỗ trợ truy cập SCM.

## 6. Luồng xuất bản source: Software Templates và Scaffolder

### 6.1 Integration không tự tạo repository

Software Template có thể lấy skeleton, thay thế tham số, tạo repository mới và mở pull/merge request. Để thực hiện thao tác ghi, backend cần:

1. SCM integration với credentials phù hợp.
2. Scaffolder backend đã được cài và đăng ký.
3. Provider-specific action module tương ứng.
4. Template khai báo action và input hợp lệ.
5. Quyền của người dùng và service credential được kiểm soát.

Ví dụ, muốn dùng action GitHub, cài module từ thư mục gốc Backstage:

```bash
yarn --cwd packages/backend add @backstage/plugin-scaffolder-backend-module-github
```

Đăng ký module trong backend:

```ts
import { createBackend } from '@backstage/backend-defaults';

const backend = createBackend();

backend.add(import('@backstage/plugin-scaffolder-backend'));
backend.add(import('@backstage/plugin-scaffolder-backend-module-github'));

// Các plugin/module backend khác...
backend.start();
```

Các SCM khác có action module riêng, ví dụ:

| SCM | Scaffolder action module |
|---|---|
| GitHub | `@backstage/plugin-scaffolder-backend-module-github` |
| GitLab | `@backstage/plugin-scaffolder-backend-module-gitlab` |
| Bitbucket Cloud | `@backstage/plugin-scaffolder-backend-module-bitbucket-cloud` |
| Bitbucket Server | `@backstage/plugin-scaffolder-backend-module-bitbucket-server` |
| Azure DevOps | `@backstage/plugin-scaffolder-backend-module-azure` |

Cài module tương ứng với SCM đang dùng. Có integration config mà thiếu action module thì template vẫn có thể báo `Unknown action ID`.

### 6.2 Ví dụ template xuất bản lên GitHub

Một template đơn giản có thể fetch skeleton rồi publish repository:

```yaml
apiVersion: scaffolder.backstage.io/v1beta3
kind: Template
metadata:
  name: node-service
  title: Node.js Service
spec:
  owner: group:default/platform-team
  type: service
  parameters:
    - title: Thông tin repository
      required:
        - name
      properties:
        name:
          title: Repository name
          type: string
          pattern: '^[a-z0-9-]+$'
  steps:
    - id: fetch
      name: Lấy skeleton
      action: fetch:template
      input:
        url: ./skeleton
        values:
          name: ${{ parameters.name }}

    - id: publish
      name: Tạo GitHub repository
      action: publish:github
      input:
        repoUrl: github.com?owner=acme&repo=${{ parameters.name }}
        defaultBranch: main
```

Đây là khung minh họa. Cấu hình thực tế có thể cần `description`, visibility, collaborators, topics, `sourcePath`, `targetPath`, commit message, Git author hoặc các input khác tùy action/version. Skeleton phải tồn tại trong cấu trúc template và template cần được đăng ký vào Catalog.

Luồng xử lý:

```mermaid
sequenceDiagram
  actor Dev as Lập trình viên
  participant UI as Scaffolder UI
  participant BE as Scaffolder backend
  participant SCM as Git provider
  Dev->>UI: Điền tham số
  UI->>BE: Submit template task
  BE->>BE: fetch:template
  BE->>SCM: publish:github
  SCM-->>BE: Repository URL
  BE-->>UI: Task output + log
  UI-->>Dev: Link repository
```

Kết quả publish thường là URL repository và thông tin liên quan được action trả về. Muốn entity xuất hiện trong Catalog, workflow thường cần thêm action đăng ký entity hoặc quy trình discovery phù hợp. Tạo repository không tự đồng nghĩa entity đã được ingest.

### 6.3 Đọc và ghi cần quyền khác nhau

Một token chỉ đọc có thể đủ để Catalog lấy `catalog-info.yaml`, nhưng không đủ để tạo repository. Một token có quyền ghi rộng không nên được dùng cho tác vụ đọc thông thường.

| Tác vụ | Quyền thường cần |
|---|---|
| Đọc descriptor/repository | Read contents / repository read |
| Discovery repository | Read repository metadata và contents theo API provider |
| Tạo repository | Repository creation/write theo organization policy |
| Push skeleton/commit | Contents write |
| Mở pull/merge request | Pull/merge request write |
| Đọc PR/commit | Pull request/metadata read |

Scope chính xác phụ thuộc provider, token type, GitHub App installation, organization policy và action. Chỉ cấp quyền cần thiết cho action được sử dụng. Cân nhắc credentials theo environment hoặc service account riêng.

## 7. TechDocs: đọc source từ SCM và xuất bản nội dung

TechDocs sử dụng triết lý **Docs Like Code**: tài liệu nằm cùng repository với phần mềm, được review bằng pull request và dựng thành site tĩnh.

### 7.1 Source được chỉ ra bằng annotation

Trong `catalog-info.yaml`:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: payments-service
  annotations:
    backstage.io/techdocs-ref: dir:.
spec:
  type: service
  lifecycle: production
  owner: group:default/payments-team
```

`dir:.` thường có nghĩa tài liệu nằm cùng vị trí với `catalog-info.yaml`, trong đó `mkdocs.yml` là file cùng cấp và thư mục `docs/` chứa nội dung.

Cấu trúc:

```text
payments-service/
├── catalog-info.yaml
├── mkdocs.yml
└── docs/
    ├── index.md
    └── runbook.md
```

Nếu tài liệu nằm ở thư mục con, có thể dùng dạng `dir:./docs-site` khi thư mục đó chứa `mkdocs.yml` và `docs/`. Nếu tài liệu nằm ở một repository hoặc vị trí khác, annotation có thể dùng `url:` theo định dạng SCM provider mà TechDocs URL Reader hỗ trợ.

### 7.2 Luồng đọc và dựng TechDocs

```mermaid
flowchart TD
  ENTITY["Catalog entity<br/>techdocs-ref"] --> PREP["Prepare source"]
  SCM["Git repository"] --> READER["SCM integration + URL Reader"]
  READER --> PREP
  PREP --> GEN["TechDocs generator<br/>MkDocs + techdocs-core"]
  GEN --> STATIC["HTML / CSS / assets"]
  STATIC --> STORE["Publisher / object storage"]
  STORE --> BE["TechDocs backend"]
  BE --> FE["TechDocs Reader"]
```

SCM integration giúp đọc source từ Git. TechDocs generator dựng Markdown thành file tĩnh. Publisher lưu output ở filesystem hoặc object storage theo cấu hình. TechDocs backend phục vụ nội dung cho frontend.

**SCM integration không phải TechDocs publisher.** Publisher có cấu hình riêng cho nơi lưu output, ví dụ local filesystem, Amazon S3, Google Cloud Storage hoặc Azure Blob Storage. Nếu dùng CI/CD để build tài liệu, pipeline cần quyền ghi vào storage; TechDocs backend thường chỉ cần quyền đọc.

### 7.3 Cách triển khai

- **Basic/local:** Backstage backend có thể tạo và lưu tài liệu trong môi trường local; phù hợp thử nghiệm hoặc development.
- **Recommended/CI:** CI trong repository dựng TechDocs, xuất bản site tĩnh lên cloud storage; Backstage chạy ở chế độ đọc output. Cách này phù hợp hơn khi cần mở rộng nhiều instance và nhiều repository.
- **External source:** nếu TechDocs source tách khỏi repository chứa entity descriptor, dùng annotation `url:` với URL tương ứng SCM provider và bảo đảm backend có quyền đọc.

Khi chuyển sang CI build, `techdocs.builder` được cấu hình theo chế độ external; publisher/storage phải được thiết lập riêng. Không giả định thêm SCM integration là đủ để TechDocs xuất bản tài liệu.

## 8. Authentication: đăng nhập người dùng khác với SCM integration

Có ba loại credential dễ bị nhầm:

| Loại | Mục đích | Vị trí điển hình |
|---|---|---|
| Backstage authentication | Đăng nhập người dùng vào portal | `auth.providers.*` |
| SCM integration credentials | Backend đọc/ghi SCM theo cấu hình service | `integrations.*` |
| User-delegated SCM auth | Người dùng cấp quyền SCM khi frontend cần hành động dưới danh tính của họ | `ScmAuthApi` |

Ví dụ cấu hình GitHub login:

```yaml
auth:
  environment: production
  providers:
    github:
      production:
        clientId: ${AUTH_GITHUB_CLIENT_ID}
        clientSecret: ${AUTH_GITHUB_CLIENT_SECRET}
```

Ví dụ SCM integration:

```yaml
integrations:
  github:
    - host: github.com
      token: ${GITHUB_READ_TOKEN}
```

Hai cấu hình có mục đích khác nhau. `auth.providers.github` xác thực người dùng vào Backstage. `integrations.github` cấu hình backend truy cập GitHub cho các tính năng cần đọc/ghi repository. Bật một cấu hình không tự bật cấu hình còn lại.

Một số luồng frontend như Catalog Import hoặc Scaffolder có thể cần `ScmAuthApi` để xin user token/consent truy cập SCM. Cơ chế này cũng khác service credential dùng ở backend. Tùy frontend system và phiên bản Backstage, API factory mặc định có thể hỗ trợ GitHub, GitLab, Azure DevOps và Bitbucket; kiểm tra tài liệu phiên bản trước khi tùy biến.

## 9. Thiết kế an toàn cho SCM integration

### 9.1 Giới hạn host và URL

Backend đọc URL do người dùng hoặc descriptor cung cấp cần kiểm tra nguồn được phép. Nếu URL Reader hoặc custom plugin có thể truy cập host tùy ý, kẻ tấn công có thể lợi dụng backend để truy cập dịch vụ nội bộ (SSRF).

- Chỉ cấu hình SCM host cần thiết.
- Áp dụng allowlist cho host, organization hoặc project khi nghiệp vụ cho phép.
- Không cho người dùng truyền URL tùy ý tới backend plugin nếu không có kiểm tra.
- Không follow redirect tới host không tin cậy khi xử lý URL nhạy cảm.
- Kiểm tra URL reader và provider có hỗ trợ đúng Git host self-managed hay không.

### 9.2 Phân quyền đọc/ghi

- Dùng credential read-only cho Catalog và tác vụ đọc source.
- Dùng credential ghi riêng cho Scaffolder action cần tạo repository/PR.
- Hạn chế GitHub App installation hoặc token vào đúng organization/repository.
- Bật branch protection, pull request review và policy repository.
- Kiểm soát ai được chạy template có hành động publish hoặc thay đổi source.
- Không dùng token cá nhân có quyền admin làm credential mặc định của portal.

### 9.3 Bảo vệ dữ liệu và audit

- Secret chỉ tồn tại ở backend runtime hoặc secret manager.
- Không đưa token vào template parameter, output, annotation hoặc Catalog metadata.
- Log provider, host, operation, status, thời gian và request/task ID; che credential.
- Theo dõi rate limit, số lần đọc, số repository và số lần publish.
- Có quy trình thu hồi token, rotate secret và kiểm tra quyền định kỳ.
- Phân biệt người khởi tạo task với service account thực hiện thao tác ghi.

## 10. Lỗi thường gặp và cách chẩn đoán

| Triệu chứng | Nguyên nhân có thể | Kiểm tra |
|---|---|---|
| Catalog không đọc được descriptor private | Integration thiếu token hoặc token không có quyền đọc | Host, credentials, repo permission và backend log |
| URL Reader báo unsupported URL | Dùng raw URL hoặc URL sai cấu trúc provider | Dùng URL thân thiện đúng provider |
| GitHub Enterprise không được nhận diện | Host chưa khai báo hoặc hostname sai | `integrations.github[].host` |
| GitLab self-managed lỗi xác thực | Sai host/token hoặc thiếu API permission | `integrations.gitlab`, scope và URL |
| Catalog Import không thể lấy repo của người dùng | Thiếu SCM user auth/consent hoặc frontend API chưa cấu hình | `ScmAuthApi`, OAuth flow và integration |
| Template báo `Unknown action ID` | Chưa cài/đăng ký action module | Backend action registry và module |
| Publish repository bị 401/403 | Credential thiếu quyền ghi hoặc sai organization | Scaffolder credentials, App installation, org policy |
| Publish thành công nhưng Catalog không có entity | Chưa đăng ký entity hoặc discovery chưa chạy | `catalog:register`, location hoặc discovery provider |
| TechDocs không lấy được source | Annotation sai hoặc backend không đọc SCM | `techdocs-ref`, URL Reader, repository access |
| TechDocs build thành công nhưng không hiển thị | Publisher/storage hoặc TechDocs backend sai | Bucket/path, storage credentials, entity ref |
| Rate limit tăng cao | Quét/đọc quá nhiều repository hoặc lịch quá dày | Discovery schedule, caching, token/App quota |
| Backend timeout khi đọc tree | Repository lớn hoặc provider API chậm | Kích thước archive, timeout, chỉ đọc subdirectory |

### 10.1 Quy trình debug theo luồng

1. **Kiểm tra host:** URL có thuộc host được khai báo trong integration không?
2. **Kiểm tra credential:** backend có nhận secret và token còn hiệu lực không?
3. **Kiểm tra quyền:** tác vụ cần read hay write? credential có đúng scope?
4. **Kiểm tra module:** Catalog provider, Scaffolder action module hoặc TechDocs backend đã được đăng ký chưa?
5. **Kiểm tra URL:** dùng đúng URL format mà URL Reader/provider hỗ trợ?
6. **Kiểm tra downstream:** repository có tồn tại, branch/path có đúng và SCM API có sẵn sàng?
7. **Kiểm tra kết quả:** Catalog processing, Scaffolder task log hoặc TechDocs publisher log có lỗi gì?

Không gửi token hoặc header xác thực trong ticket. Khi chia sẻ log, loại bỏ thông tin bí mật và dữ liệu người dùng không cần thiết.

## 11. Bài thực hành: một SCM integration phục vụ đọc và xuất bản

### Bối cảnh

DEVOPS_BACKSTAGE dùng GitHub làm SCM chính. Một Component có descriptor trong repository; người dùng có thể mở Catalog để xem entity và chạy Software Template để tạo service mới. Tài liệu TechDocs được build trong CI và lưu ở object storage.

### Phần A — Cấu hình đọc source

1. Khai báo `integrations.github` với host và credential chỉ đọc trong cấu hình backend.
2. Cấp secret từ environment/secret manager.
3. Đăng ký một Catalog location trỏ tới `catalog-info.yaml` hoặc cấu hình Discovery provider.
4. Xác minh Catalog backend đọc được descriptor và entity xuất hiện.
5. Nếu dùng backend plugin tùy biến, thử `coreServices.urlReader.read()` với một URL file hợp lệ.

### Phần B — Cấu hình xuất bản repository

1. Cài `@backstage/plugin-scaffolder-backend-module-github`.
2. Đăng ký module trong backend.
3. Cấu hình credential có quyền ghi phù hợp với organization sandbox.
4. Tạo Template có step `fetch:template` và `publish:github`.
5. Chạy task với repository name hợp lệ.
6. Kiểm tra task log, repository URL và quyền truy cập repository mới.
7. Bổ sung đăng ký Catalog hoặc Discovery để entity mới xuất hiện.

### Phần C — Cấu hình TechDocs

1. Đặt `catalog-info.yaml`, `mkdocs.yml` và `docs/` theo cấu trúc docs-like-code.
2. Thêm annotation `backstage.io/techdocs-ref: dir:.`.
3. Cấu hình CI dùng TechDocs CLI/container để dựng tài liệu.
4. Publish output tới object storage theo publisher đã cấu hình.
5. Cấu hình TechDocs backend đọc storage và mở tab Docs của Component.
6. Thay đổi một file Markdown, chạy CI lại và xác minh nội dung mới.

### Bảng kết quả cần xác minh

| Luồng | Thành phần chính | Bằng chứng |
|---|---|---|
| Đọc descriptor | SCM integration + URL Reader + Catalog | Entity xuất hiện, source location đúng |
| Tạo repository | Integration + Scaffolder action module | Task succeeded, repository được tạo |
| Đăng ký entity mới | Catalog register/discovery | Entity ref mới truy vấn được |
| Publish TechDocs | SCM source + CI generator + storage publisher | Trang Docs hiển thị bản mới |

### Tiêu chí hoàn thành

- Giải thích được vai trò của integration và URL Reader.
- Phân biệt được integration với Catalog provider, Scaffolder action và auth provider.
- Đọc được descriptor từ SCM bằng credential phù hợp.
- Template có thể tạo repository trong sandbox bằng action module đã đăng ký.
- TechDocs lấy đúng source và đọc được output đã publish.
- Credentials đọc/ghi được giới hạn và lưu ở backend.
- Có thể tìm lỗi theo đúng từng chặng của luồng.

### Câu hỏi tự kiểm tra

1. Vì sao `integrations.github` không tự tạo repository mới?
2. URL Reader khác Catalog Discovery provider như thế nào?
3. Vì sao URL thân thiện từ Git provider thường được ưu tiên hơn raw URL?
4. Tại sao template có `publish:github` nhưng backend thiếu action module sẽ thất bại?
5. `auth.providers.github` khác `integrations.github` ở mục đích nào?
6. SCM integration có thay thế TechDocs publisher không?
7. Tại sao nên tách credential đọc descriptor và credential tạo repository?
8. Nếu repository mới được publish nhưng chưa xuất hiện trong Catalog, cần kiểm tra bước nào?
9. Vì sao backend URL Reader cần giới hạn host và URL đầu vào?

## 12. Tài liệu tham khảo

- [Backstage — Integrations overview](https://backstage.io/docs/integrations/)
- [Backstage — URL Reader Service](https://backstage.io/docs/backend-system/core-services/url-reader/)
- [Backstage — GitHub integration](https://backstage.io/docs/integrations/github/)
- [Backstage — GitLab integration](https://backstage.io/docs/integrations/gitlab/)
- [Backstage — Bitbucket Cloud integration](https://backstage.io/docs/integrations/bitbucket-cloud/)
- [Backstage — Bitbucket Server integration](https://backstage.io/docs/integrations/bitbucket-server/)
- [Backstage — Azure DevOps integration](https://backstage.io/docs/integrations/azure/)
- [Backstage — Scaffolder built-in actions](https://backstage.io/docs/features/software-templates/builtin-actions/)
- [Backstage — TechDocs architecture](https://backstage.io/docs/features/techdocs/architecture/)
- [Backstage — TechDocs how-to guides](https://backstage.io/docs/features/techdocs/how-to-guides/)
- [Backstage — Authentication](https://backstage.io/docs/auth/)

> **Lưu ý phiên bản:** integration config, URL Reader, ScmAuthApi, action module và TechDocs deployment có thể khác theo phiên bản Backstage và SCM provider. Ví dụ trong bài minh họa các luồng phổ biến; hãy kiểm tra tài liệu của provider/phiên bản đang triển khai trước khi cấp quyền hoặc triển khai production. Bài này tập trung vào vai trò của integrations trong đọc nguồn và xuất bản nội dung; chưa thực hiện vòng Content QA chuyên môn.

