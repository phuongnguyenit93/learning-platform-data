# Đóng gói, triển khai staging và kiểm tra các luồng tự phục vụ

> **Chương:** Thực hành  
> **Học phần:** DEVOPS_BACKSTAGE — xây dựng cổng thông tin lập trình viên với Backstage, kết hợp Software Catalog, metadata sở hữu, Software Templates và TechDocs thành trải nghiệm tự phục vụ. Thực hành phát triển plugin, tích hợp công cụ DevOps, quản lý danh tính và triển khai portal an toàn.

## Mục tiêu thực hành

Bài thực hành đưa một Backstage Developer Portal từ source code lên staging, sau đó kiểm tra các hành trình tự phục vụ dưới góc nhìn của developer và platform team.

Sau khi hoàn thành, bạn có thể:

1. Xác định frontend, backend, plugin và dependency cần đóng gói.
2. Tạo artifact có thể truy vết từ commit đến image digest.
3. Tách cấu hình staging khỏi secret và cung cấp chúng an toàn cho runtime.
4. Triển khai portal lên Kubernetes hoặc nền tảng container tương đương.
5. Xác minh đăng nhập, ánh xạ User/Group và quyền truy cập.
6. Đăng ký Component với owner, System, API, Resource và liên kết TechDocs.
7. Chạy Software Template để tạo repository, publish mã nguồn và đăng ký entity.
8. Build, publish và đọc TechDocs từ staging.
9. Kiểm tra plugin tích hợp Git, CI/CD, Kubernetes hoặc công cụ chất lượng mã.
10. Kiểm thử cả luồng thành công, lỗi quyền, thiếu metadata, dependency unavailable và rollback.

## 1. Bài toán và phạm vi lab

Một tổ chức xây dựng Developer Portal để các nhóm sản phẩm tự tìm dịch vụ, xác định đội chịu trách nhiệm, tạo service mới theo chuẩn và đọc tài liệu vận hành tại một nơi.

Portal staging phải chứng minh được các luồng sau:

| Luồng | Kết quả mong đợi |
|---|---|
| Đăng nhập | Developer đăng nhập bằng identity provider đã cấu hình |
| Nhận diện người dùng | Identity được ánh xạ tới User entity và nhóm phù hợp |
| Software Catalog | Component hiển thị owner, lifecycle, system, repository và dependency |
| Software Template | Developer tạo repository mới từ mẫu đã phê duyệt |
| Catalog registration | Entity mới xuất hiện sau khi repository được publish |
| TechDocs | Tài liệu được build, publish và mở từ trang Component |
| Plugin tích hợp | Portal hiển thị dữ liệu DevOps trong phạm vi quyền |
| Phân quyền | Developer, owner và platform admin chỉ thao tác trong phạm vi được cấp |

Sử dụng Backstage app đã được khởi tạo và chạy được ở môi trường development. Bài tập chuẩn hóa cách build, cấu hình integrations, triển khai staging và xác minh hành vi đầu cuối.

**Không dùng production token, production repository hoặc dữ liệu người dùng thật trong lab.** Tạo project, repository, namespace và credentials riêng cho staging.

### 1.1. Kiến trúc mục tiêu

```mermaid
flowchart LR
    Dev[Developer] -->|HTTPS / SSO| Ingress[Ingress / Load Balancer]
    Ingress --> Portal[Backstage App + Backend]
    Portal --> Auth[Identity Provider]
    Portal --> Catalog[Software Catalog]
    Portal --> Scaffolder[Software Templates]
    Portal --> Docs[TechDocs]
    Portal --> Plugins[DevOps Plugins]
    Catalog --> Git[Git Repositories]
    Scaffolder --> Git
    Scaffolder --> CI[CI Pipeline]
    Docs --> Store[TechDocs Storage]
    Plugins --> K8s[Kubernetes / Delivery Tools]
    Portal --> Obs[Logs / Metrics / Traces]
```

Frontend cung cấp giao diện portal; backend xử lý API, catalog ingestion, scaffolder tasks, TechDocs, authentication và proxy/plugin services. Một số plugin cần cả package frontend lẫn backend hoặc module backend riêng.

### 1.2. Điều kiện chuẩn bị

- Backstage source repository và quyền truy cập repository staging.
- Node.js và package manager đúng phiên bản project pin.
- Container runtime và registry staging.
- Kubernetes namespace staging hoặc nền tảng container tương đương.
- DNS hostname và TLS certificate.
- Identity provider test, ví dụ GitHub OAuth/OIDC hoặc provider nội bộ.
- Git provider integration và repository mẫu.
- Object storage riêng cho TechDocs nếu dùng publisher từ xa.
- Tài khoản thử nghiệm với vai trò developer, owner và platform admin.
- Dashboard/logging cho backend, ingress và scaffolder tasks.

## 2. Khảo sát source và xác định artifact

Một Backstage app tạo từ app template thường có cấu trúc tương tự:

| Đường dẫn | Vai trò |
|---|---|
| packages/app | Frontend application và cấu hình UI |
| packages/backend | Backend entry point và backend plugin/module |
| plugins | Plugin nội bộ hoặc plugin được phát triển riêng |
| app-config.yaml | Cấu hình dùng chung |
| app-config.local.yaml | Cấu hình development cục bộ nếu project dùng |
| app-config.production.yaml | Cấu hình runtime production/staging theo quy ước repo |
| catalog-info.yaml | Metadata của portal hoặc component |
| yarn.lock | Khóa dependency tree |
| .yarnrc.yml | Package manager configuration trong Yarn Berry |
| Dockerfile | Định nghĩa image build/runtime |

Tên file và script có thể khác giữa các Backstage release hoặc repo đã tùy biến. Đọc package manifests và dùng scripts thực sự có trong project; không sao chép mù lệnh từ repo khác.

### 2.1. Chốt phiên bản và dependency

Ghi vào release manifest:

- Git commit SHA.
- Node.js version.
- Yarn/package manager version.
- Backstage package versions.
- Lockfile checksum.
- Plugin và backend module được bật.
- Cấu hình staging revision.
- Build timestamp và CI run ID.

Các package Backstage nên được nâng cấp theo dependency set tương thích với framework đang dùng. Tránh trộn package frontend/backend ở những phiên bản không tương thích.

Ví dụ kiểm tra môi trường:

```bash
node --version
yarn --version
git rev-parse HEAD
git status --short
```

Nếu working tree có thay đổi chưa commit, ghi nhận chúng trước khi tạo artifact. Artifact staging phải được build từ một commit đã xác định để có thể tái tạo.

### 2.2. Kiểm tra backend plugin registration

Xác minh backend đã đăng ký module cần thiết:

- App backend để phục vụ frontend bundle.
- Catalog backend và entity providers.
- Scaffolder backend cùng các actions.
- TechDocs backend nếu portal dùng TechDocs API.
- Authentication backend/provider.
- Permission backend và policy nếu bật permission framework.
- Proxy backend nếu plugin gọi hệ thống DevOps qua proxy.
- Search backend nếu portal yêu cầu tìm kiếm tập trung.
- Backend module riêng của plugin Kubernetes, GitHub hoặc công cụ nội bộ.

Backstage backend system mới thường đăng ký module tại backend entry point; app cũ có thể dùng cấu hình plugin backend khác. Package có trong dependency chưa chứng minh module đã được đăng ký. Cần xác nhận backend khởi động và route/API tương ứng hoạt động.

### 2.3. Lập inventory plugin

Với mỗi plugin, ghi:
- Package frontend/backend và module đăng ký.
- Cấu hình bắt buộc.
- Secret cần thiết.
- Endpoint ngoài được gọi.
- Quyền tối thiểu cần cấp.
- Test case xác minh.
- Cách xử lý khi dependency unavailable.

Không bật plugin chưa có credentials hoặc chưa xác định owner chỉ để làm giao diện trông đầy đủ. Plugin cấu hình sai có thể làm backend lỗi, lộ thông tin hoặc khiến portal chậm.

## 3. Chuẩn bị cấu hình theo môi trường

Dùng file cấu hình chung cho giá trị không nhạy cảm, file staging cho hostname/integration cụ thể và environment variables hoặc secret manager cho credentials.

### 3.1. URL và CORS

Ví dụ cấu hình staging:

```yaml
app:
  title: Developer Portal - Staging
  baseUrl: https://backstage-staging.example.internal

backend:
  baseUrl: https://backstage-staging.example.internal
  listen:
    port: 7007
  cors:
    origin: https://backstage-staging.example.internal
    methods: [GET, HEAD, PATCH, POST, PUT, DELETE]
    credentials: true
```

Các URL phải khớp DNS, ingress và callback URL của identity provider. Không để localhost trong cấu hình staging. Chỉ bật CORS cho origin cần thiết; không dùng wildcard kết hợp credentials.

### 3.2. Authentication và identity resolution

Ví dụ dùng GitHub OAuth cho staging:

```yaml
auth:
  environment: staging
  providers:
    github:
      staging:
        clientId: ${AUTH_GITHUB_CLIENT_ID}
        clientSecret: ${AUTH_GITHUB_CLIENT_SECRET}
        signIn:
          resolvers:
            - resolver: usernameMatchingUserEntityName
```

Đây là cấu hình minh họa. Provider, callback URL và resolver phải khớp phiên bản Backstage, identity provider và quy tắc đặt tên User entity của tổ chức.

Resolver cần User entity tương ứng trong catalog. Ví dụ:

```yaml
apiVersion: backstage.io/v1alpha1
kind: User
metadata:
  name: developer-a
spec:
  profile:
    displayName: Developer A
    email: developer-a@example.internal
  memberOf:
    - platform-team
```

Group entity tương ứng:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Group
metadata:
  name: platform-team
spec:
  type: team
  children: []
  members:
    - developer-a
```

Đây là dữ liệu giả lập. Trong tổ chức, đồng bộ User/Group từ directory đã được phê duyệt và xác định owner cập nhật. Không tạo identity chỉ dựa trên display name; cần định danh ổn định, duy nhất.

**Kiểm tra bắt buộc:**
1. Người dùng chưa đăng nhập không truy cập được API yêu cầu xác thực.
2. User entity được resolver tìm thấy đúng.
3. Người dùng không bị ánh xạ nhầm khi email/username trùng hoặc đổi.
4. Group membership và owner relationship hiển thị đúng.
5. Callback URL chỉ dùng HTTPS staging và không trỏ về localhost.

Không bật resolver cho phép mọi người đăng nhập mà không có User entity trong catalog ở môi trường dùng chung.

### 3.3. Git provider integration

Ví dụ cấu hình GitHub integration:

```yaml
integrations:
  github:
    - host: github.com
      token: ${GITHUB_TOKEN}
```

Token chỉ là ví dụ cho staging. Ưu tiên GitHub App hoặc credential có scope tối thiểu, giới hạn organization/repository cần dùng. Scaffolder publish có thể cần quyền ghi; catalog ingestion thường chỉ cần quyền đọc metadata và nội dung.

Không đặt token trong YAML được commit. Cấp token qua secret manager/Kubernetes Secret, xoay vòng theo quy trình và không in giá trị secret vào log.

### 3.4. Catalog location và metadata

Catalog có thể ingest entity từ repository, URL hoặc provider. Chỉ thêm location thuộc tổ chức hoặc nguồn đã được duyệt.

Component entity mẫu:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: inventory-api
  description: API quản lý tồn kho
  annotations:
    github.com/project-slug: example-org/inventory-api
    backstage.io/techdocs-ref: dir:.
spec:
  type: service
  lifecycle: experimental
  owner: group:default/platform-team
  system: inventory
  dependsOn:
    - resource:default/inventory-db
```

Xác minh:
- metadata.name duy nhất trong catalog.
- spec.owner trỏ tới User/Group entity có thật.
- system và dependency references tồn tại nếu được khai báo.
- Git repository slug chính xác.
- TechDocs reference trỏ tới thư mục chứa tài liệu.
- Entity được ingest từ nguồn tin cậy và có thể refresh.

Không cho phép mọi repository tự khai báo owner tùy ý mà không có quy tắc kiểm tra. Owner metadata là dữ liệu vận hành quan trọng: nó xác định ai chịu trách nhiệm và ai nhận thông báo.

## 4. Đóng gói Software Template cho luồng tự phục vụ

Software Template giúp developer tạo service theo tiêu chuẩn tổ chức. Trong lab, tạo template tối thiểu gồm:
1. Thu thập tên service, owner và repository đích.
2. Tạo skeleton từ template.
3. Ghi catalog metadata và tài liệu ban đầu.
4. Publish repository vào Git provider.
5. Đăng ký catalog entity.
6. Trả về liên kết repository và trang catalog.

### 4.1. Khai báo template

Ví dụ template.yaml:

```yaml
apiVersion: scaffolder.backstage.io/v1beta3
kind: Template
metadata:
  name: node-service-staging
  title: Tạo Node.js service
  description: Tạo service theo chuẩn platform team cho môi trường staging
spec:
  owner: group:default/platform-team
  type: service
  parameters:
    - title: Thông tin service
      required:
        - name
        - owner
        - repoUrl
      properties:
        name:
          title: Tên service
          type: string
          pattern: '^[a-z][a-z0-9-]{2,30}$'
        owner:
          title: Nhóm sở hữu
          type: string
          ui:field: OwnerPicker
          ui:options:
            catalogFilter:
              kind: Group
        repoUrl:
          title: Repository đích
          type: string
          ui:field: RepoUrlPicker
          ui:options:
            allowedHosts:
              - github.com
  steps:
    - id: fetch
      name: Tạo từ skeleton
      action: fetch:template
      input:
        url: ./skeleton
        values:
          name: ${{ parameters.name }}
          owner: ${{ parameters.owner }}
    - id: publish
      name: Publish repository
      action: publish:github
      input:
        repoUrl: ${{ parameters.repoUrl }}
        description: Service ${{ parameters.name }}
        defaultBranch: main
    - id: register
      name: Đăng ký Software Catalog
      action: catalog:register
      input:
        repoContentsUrl: ${{ steps.publish.output.repoContentsUrl }}
        catalogInfoPath: /catalog-info.yaml
  output:
    links:
      - title: Repository
        url: ${{ steps.publish.output.remoteUrl }}
      - title: Mở trong Software Catalog
        icon: catalog
        entityRef: ${{ steps.register.output.entityRef }}
```

Template giả định backend đã cài action publish:github và credentials GitHub hợp lệ. Nếu action thuộc module riêng, cần cài package và đăng ký module đó. Không giả định action tồn tại chỉ vì template YAML parse thành công.

### 4.2. Skeleton phải tạo metadata dùng được

Repository skeleton tối thiểu:

```text
skeleton/
  catalog-info.yaml
  README.md
  mkdocs.yml
  docs/
    index.md
  src/
    .gitkeep
```

Ví dụ catalog metadata trong skeleton:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: ${{ values.name }}
  description: Service được tạo từ Backstage Software Template
  annotations:
    backstage.io/techdocs-ref: dir:.
spec:
  type: service
  lifecycle: experimental
  owner: ${{ values.owner }}
```

Tên entity phải được normalize và kiểm tra uniqueness trước khi publish. Owner phải là entity reference hợp lệ. Không cho phép template tạo repository thiếu catalog-info.yaml hoặc owner rỗng.

### 4.3. Quyền của Scaffolder

Kiểm tra quyền ở giao diện và backend:
- Ai được xem template?
- Ai được thực thi template?
- Ai được chọn owner?
- Ai được publish vào organization/repository?
- Ai được tạo hoặc cập nhật catalog entity?
- Ai được dùng action có khả năng truy cập hệ thống bên ngoài?

Không cấp quyền admin cho mọi developer để làm template chạy được. Dùng GitHub App hoặc token staging có quyền tối thiểu, giới hạn organization/repository và audit mọi lần publish.

### 4.4. Kiểm thử lỗi template

Thử các trường hợp:
- Tên service không hợp lệ.
- Owner không tồn tại hoặc người dùng không có quyền chọn owner.
- Repository đã tồn tại.
- Git provider không truy cập được.
- Publish thành công nhưng catalog registration lỗi.
- Action timeout hoặc bị retry.
- Người dùng không có quyền chạy template.

Task log cần có reason rõ ràng nhưng không lộ token. Nếu publish thành công nhưng registration thất bại, hướng dẫn cách retry registration mà không tạo repository trùng.

## 5. Đóng gói TechDocs

TechDocs đặt tài liệu kỹ thuật cạnh service và API trong catalog. Bài thực hành phải chứng minh tài liệu được build, publish và đọc từ portal staging.

### 5.1. Cấu trúc tài liệu

Ví dụ repository:

```text
inventory-api/
  catalog-info.yaml
  mkdocs.yml
  docs/
    index.md
    architecture.md
    operations/
      runbook.md
```

Ví dụ mkdocs.yml:

```yaml
site_name: Inventory API
nav:
  - Tổng quan: index.md
  - Kiến trúc: architecture.md
  - Vận hành:
      - Runbook: operations/runbook.md
plugins:
  - techdocs-core
```

Trong catalog entity, annotation backstage.io/techdocs-ref: dir:. chỉ ra tài liệu nằm cùng repository với entity. Nếu docs ở vị trí khác, cập nhật reference đúng theo layout.

### 5.2. Chọn chế độ build và publisher

Với staging dùng chung, cân nhắc build docs trong CI rồi publish vào object storage hoặc publisher được tổ chức hỗ trợ:

- **Local builder:** backend tạo tài liệu theo yêu cầu; phù hợp một số môi trường development nhưng cần kiểm soát tài nguyên và quyền chạy generator.
- **External builder:** CI hoặc pipeline riêng build và publish tài liệu; phù hợp khi muốn kiểm soát artifact, audit và tách tải build khỏi portal.
- **Publisher:** lưu kết quả TechDocs vào object storage hoặc backend storage được cấu hình.

Ví dụ minh họa publisher S3:

```yaml
techdocs:
  builder: external
  publisher:
    type: awsS3
    awsS3:
      bucketName: ${TECHDOCS_BUCKET}
      region: ${AWS_REGION}
```

Tên trường và credentials phụ thuộc publisher package cùng phiên bản Backstage. Dùng bucket/prefix riêng cho staging, giới hạn quyền ghi cho pipeline và quyền đọc cho portal. Không để pipeline staging ghi đè tài liệu production.

### 5.3. Kiểm tra TechDocs

1. Pipeline tìm đúng catalog entity và docs directory.
2. Generator build thành công, không thiếu navigation page.
3. Publisher upload artifact vào đúng bucket/prefix staging.
4. Catalog entity có TechDocs annotation đúng.
5. Trang Component mở được TechDocs.
6. Người không có quyền đọc repository/tài liệu nhạy cảm không nhận nội dung vượt phạm vi.
7. Build lỗi phải hiển thị trạng thái có thể điều tra; không hiển thị tài liệu cũ như thể vừa build thành công.

Không đưa secret, private key, access token hoặc dữ liệu khách hàng vào TechDocs. TechDocs không thay thế hệ thống quản lý tài liệu mật.

## 6. Tích hợp plugin DevOps trong staging

Chỉ bật plugin khi có owner, nguồn dữ liệu, auth và cách kiểm thử rõ ràng.

| Tích hợp | Mục đích | Kiểm tra staging |
|---|---|---|
| GitHub | Repository, pull request, ownership, source links | Repository đúng và user chỉ thấy nội dung được phép |
| CI/CD | Build/deploy status | Build ID và commit khớp Component |
| Kubernetes | Workloads, Pod, deployment health | Chỉ truy cập cluster staging và namespace cho phép |
| Argo CD | Application sync/health | Trạng thái khớp app staging |
| SonarQube/scanner | Chất lượng và security findings | Link đúng project, không lộ token |
| Search | Tìm Component, API, docs | Kết quả phản ánh entity đã ingest và quyền truy cập |

### 6.1. Backend proxy và secret

Nếu plugin gọi hệ thống ngoài qua backend proxy, cấu hình endpoint rõ ràng, kiểm soát host đích và credential. Không tạo proxy mở tới mọi URL do người dùng nhập; điều đó có thể tạo SSRF hoặc biến portal thành điểm truy cập nội bộ trái phép.

Nguyên tắc:
- Allowlist host và path cần thiết.
- Không cho browser đọc secret.
- Không log Authorization header.
- Timeout và retry có giới hạn.
- Phân biệt lỗi authentication, permission, network và service unavailable.
- Dùng credential read-only nếu plugin chỉ hiển thị dữ liệu.

### 6.2. Kubernetes plugin

Service account staging chỉ nên có quyền đọc resource cần hiển thị trong namespace được phép. Không dùng cluster-admin. Kiểm tra:
- Cluster locator trỏ đúng staging cluster.
- TLS verification bật và CA hợp lệ.
- Namespace allowlist đúng.
- Service account token được cấp qua secret manager.
- Không hiển thị workload production cho user staging nếu chưa được duyệt.

## 7. Permission framework và quyền tự phục vụ

Authentication trả lời “người dùng là ai”; authorization trả lời “người dùng được phép làm gì”. Hai lớp phải được kiểm thử riêng.

### 7.1. Vai trò trong lab

| Vai trò | Quyền mong đợi |
|---|---|
| Developer | Đăng nhập, xem catalog được phép, chạy template được cấp |
| Component owner | Quản lý metadata/tài liệu của component thuộc phạm vi phụ trách |
| Platform engineer | Quản lý template, integrations và chuẩn catalog |
| Portal admin | Quản trị cấu hình và quyền theo quy trình kiểm soát |

Vai trò chỉ là ví dụ. Ánh xạ thực tế nên dựa trên Group/ownership và permission policy của tổ chức, tránh hard-code username vào logic plugin.

### 7.2. Bật và kiểm thử permission

Khi dùng Backstage permission framework, xác minh:
- Permission backend và policy được đăng ký đúng.
- Plugin hỗ trợ permission framework cho hành động cần bảo vệ.
- Policy xử lý quyền mặc định theo hướng an toàn.
- Điều kiện owner được kiểm tra từ entity relationship đáng tin cậy.
- Action tạo repository, đăng ký entity hoặc truy cập dữ liệu nhạy cảm có authorization ở backend.
- UI ẩn nút không được xem là lớp bảo mật duy nhất.

Kiểm thử cùng một thao tác bằng developer không thuộc owner group và owner group. Backend phải từ chối request trái quyền ngay cả khi người dùng gọi API trực tiếp.

## 8. Build và kiểm tra chất lượng trước khi tạo image

Chạy các bước trong CI trên commit cố định:

```bash
yarn install --immutable
yarn tsc
yarn lint
yarn test
yarn build:backend
```

Đây là ví dụ cho repo dùng Yarn Berry và có các scripts tương ứng. Nếu package manager hoặc scripts khác, dùng lệnh được pin trong repository và ghi lại phiên bản thực tế. Không bỏ qua test chỉ vì frontend dev server chạy được.

Checklist build:
- Lockfile được dùng ở chế độ immutable.
- TypeScript và lint không có lỗi chặn release.
- Unit/contract tests của custom plugin pass.
- Backend khởi động trong cấu hình production/staging.
- Frontend bundle được phục vụ từ backend hoặc đúng hosting path.
- Không có secret trong source, public source map hoặc build log.
- Dependency và container image được scan theo policy.
- Image được gắn commit/release label và lưu bằng digest.

### 8.1. Docker image

Dùng Dockerfile được sinh/duy trì trong repository Backstage và xác minh nó đóng gói đúng backend bundle, workspace dependencies, static frontend assets và cấu hình cần thiết. Không chỉ copy một thư mục build nếu backend runtime còn phụ thuộc package workspace khác.

Ví dụ tạo image staging:

```bash
docker build \
  -f packages/backend/Dockerfile \
  -t registry.example.internal/platform/backstage:staging-<commit> \
  .
docker push registry.example.internal/platform/backstage:staging-<commit>
docker inspect registry.example.internal/platform/backstage:staging-<commit>
```

Tag có commit giúp truy vết, nhưng deployment nên pin image digest để tránh tag mutable trỏ sang artifact khác. Ghi digest trong release manifest.

### 8.2. Release manifest

```yaml
release:
  application: backstage
  environment: staging
  git_commit: "<commit-sha>"
  image: "registry.example.internal/platform/backstage@sha256:<digest>"
  config_revision: "staging-config-v3"
  techdocs_revision: "<docs-build-id>"
  built_at: "<UTC timestamp>"
  ci_run: "<pipeline-run-id>"
```

Các giá trị trong ngoặc nhọn là placeholder cần thay bằng dữ liệu build thực tế. Không dùng ví dụ này như manifest deploy trực tiếp.

## 9. Triển khai lên Kubernetes staging

### 9.1. Namespace và cấu hình

Tạo namespace staging riêng. Tách:
- ConfigMap cho cấu hình không nhạy cảm.
- Secret hoặc external secret integration cho credentials.
- Service account riêng cho Backstage.
- Network policy/egress policy nếu cluster áp dụng.
- Ingress hostname và TLS.
- Resource requests/limits.
- Persistent storage chỉ khi backend/plugin thực sự cần; không dùng filesystem container làm nơi lưu dữ liệu bền vững.

Ví dụ Deployment rút gọn:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: backstage
  namespace: backstage-staging
spec:
  replicas: 2
  selector:
    matchLabels:
      app: backstage
  template:
    metadata:
      labels:
        app: backstage
    spec:
      serviceAccountName: backstage-staging
      containers:
        - name: backstage
          image: registry.example.internal/platform/backstage@sha256:<digest>
          ports:
            - name: http
              containerPort: 7007
          envFrom:
            - configMapRef:
                name: backstage-staging-env
            - secretRef:
                name: backstage-staging-secrets
          readinessProbe:
            httpGet:
              path: /healthcheck
              port: http
            initialDelaySeconds: 20
            periodSeconds: 10
          livenessProbe:
            httpGet:
              path: /healthcheck
              port: http
            initialDelaySeconds: 40
            periodSeconds: 20
          resources:
            requests:
              cpu: 250m
              memory: 512Mi
            limits:
              cpu: "1"
              memory: 2Gi
          securityContext:
            allowPrivilegeEscalation: false
            runAsNonRoot: true
```

Đây là skeleton minh họa. Health endpoint phụ thuộc backend/version và cách app đăng ký root HTTP router; xác minh route thực tế trước khi áp dụng. Nếu readiness và liveness dùng chung endpoint, cân nhắc tách mức kiểm tra để dependency ngoài lỗi tạm thời không gây restart loop. Chọn CPU/memory từ load test staging, không coi số ví dụ là sizing production.

Service nội bộ:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: backstage
  namespace: backstage-staging
spec:
  selector:
    app: backstage
  ports:
    - name: http
      port: 80
      targetPort: http
```

Ingress cần:
- HTTPS và certificate hợp lệ.
- Host khớp app.baseUrl và backend.baseUrl.
- Callback path của auth provider được route đúng.
- Request body size/timeout đủ cho scaffolder task.
- Forwarded headers và trusted proxy được cấu hình đúng.
- Không expose backend admin/debug endpoint ra internet.

### 9.2. Kiểm tra rollout

Ví dụ lệnh quan sát:

```bash
kubectl -n backstage-staging get deploy,pods,svc,ingress
kubectl -n backstage-staging rollout status deployment/backstage --timeout=5m
kubectl -n backstage-staging describe deployment/backstage
kubectl -n backstage-staging logs deployment/backstage --tail=200
```

Xác minh:
1. Desired replicas và available replicas khớp.
2. Pod không restart liên tục hoặc Pending.
3. Backend log không có lỗi config schema, missing secret hoặc plugin initialization.
4. Service có endpoint Ready.
5. Ingress có hostname và TLS đúng.
6. Portal tải frontend bundle và gọi backend API thành công.
7. Callback đăng nhập trả về đúng hostname staging.

### 9.3. Quan sát staging

Thu thập:
- Request rate, 4xx/5xx, latency p50/p95/p99.
- Backend CPU/memory, restart và process health.
- Catalog refresh duration và ingestion errors.
- Scaffolder task duration, failure và retry.
- TechDocs build/publish failures.
- Plugin API latency và dependency errors.
- Authentication failures và permission denials.
- Ingress TLS/5xx và upstream timeout.

Không log token, cookie, authorization header, private key hoặc thông tin cá nhân không cần thiết. Dùng release ID để liên kết logs, traces và CI run.

## 10. Kiểm thử các luồng tự phục vụ đầu cuối

Thực hiện từng test bằng tài khoản developer staging. Ghi thời gian, kết quả, entity reference, task ID và evidence.

### 10.1. Luồng A — Đăng nhập và định danh

1. Mở hostname staging qua HTTPS.
2. Đăng nhập bằng tài khoản thử nghiệm.
3. Kiểm tra User entity được resolve.
4. Mở profile và xác minh tên/nhóm.
5. Đăng xuất rồi thử truy cập route/API được bảo vệ.
6. Dùng tài khoản chưa nằm trong catalog để xác minh policy xử lý đúng.

**PASS khi:** login hoàn tất, identity map đúng một User entity, group membership chính xác và request không có quyền bị từ chối ở backend.

### 10.2. Luồng B — Software Catalog và ownership

1. Import hoặc ingest repository có catalog-info.yaml.
2. Mở Component trong catalog.
3. Kiểm tra owner, lifecycle, system, repository annotation và dependency.
4. Mở trang owner/group và xác minh quan hệ.
5. Sửa metadata có chủ đích trong repository staging rồi refresh catalog.
6. Kiểm tra lỗi khi owner reference không tồn tại hoặc entity name bị trùng.

**PASS khi:** entity xuất hiện, metadata và relationships đúng, lỗi ingest có reason rõ ràng và owner không bị tự gán sai.

### 10.3. Luồng C — Software Template

1. Đăng nhập bằng developer test.
2. Chọn template node-service-staging.
3. Nhập service name hợp lệ, owner hợp lệ và repository staging mới.
4. Xem lại input trước khi submit.
5. Chạy template và theo dõi task log.
6. Xác minh repository được tạo với skeleton và catalog-info.yaml.
7. Xác minh entity mới được đăng ký vào Software Catalog.
8. Mở output link tới repository và Component.
9. Chạy lại với repository trùng để xác minh lỗi được xử lý an toàn.

**PASS khi:** template tạo đúng repository, owner và metadata; task log không lộ credential; catalog registration hoàn tất hoặc có cách retry rõ ràng.

### 10.4. Luồng D — TechDocs

1. Mở Component mới tạo.
2. Mở tab TechDocs.
3. Xác minh navigation và các trang tài liệu.
4. Thay đổi một trang trong repo staging và chạy pipeline docs.
5. Xác minh docs revision mới được publish.
6. Kiểm tra khi build lỗi: trạng thái lỗi hiển thị đúng và tài liệu cũ không bị nhầm là bản mới.

**PASS khi:** đúng entity mở đúng docs artifact, build revision có thể truy vết và nội dung không chứa secret.

### 10.5. Luồng E — Plugin tích hợp

Với mỗi plugin đã bật:
1. Mở Component hoặc trang plugin.
2. Xác minh repository/project/cluster/application đúng môi trường staging.
3. Kiểm tra dữ liệu cập nhật và liên kết nguồn.
4. Thử bằng user không đủ quyền.
5. Làm dependency test unavailable để xác minh lỗi hiển thị rõ ràng.
6. Kiểm tra browser network và backend logs để bảo đảm secret không bị gửi xuống frontend.

**PASS khi:** plugin đọc đúng dữ liệu, tuân thủ permission và lỗi dependency không làm sập toàn portal.

### 10.6. Ma trận kiểm thử tổng hợp

| ID | Vai trò | Hành động | Kết quả mong đợi |
|---|---|---|---|
| ST-01 | Developer | Login | Identity được resolve |
| ST-02 | Developer | Mở Component | Owner và metadata đúng |
| ST-03 | Developer | Chạy template hợp lệ | Repository được tạo |
| ST-04 | Developer | Chạy template với owner không hợp lệ | Validation/authorization từ chối |
| ST-05 | Developer | Publish repository trùng | Task fail có kiểm soát, không ghi đè |
| ST-06 | Developer | Mở TechDocs | Đúng docs revision |
| ST-07 | Component owner | Xem component thuộc nhóm | Được phép theo policy |
| ST-08 | Developer ngoài nhóm | Thử thao tác owner-only | Backend từ chối |
| ST-09 | Platform engineer | Quản lý template staging | Được phép theo policy |
| ST-10 | Developer | Xem plugin Kubernetes | Chỉ thấy cluster/namespace được cấp |
| ST-11 | Developer | Gọi API không có session | Unauthorized/forbidden phù hợp |
| ST-12 | Platform engineer | Dependency plugin unavailable | Portal vẫn hoạt động, có thông báo lỗi |
| ST-13 | Operator | Kiểm tra task log | Không chứa secret |
| ST-14 | Operator | Deploy image mới lỗi | Có thể rollback về digest trước |

## 11. Kiểm tra bảo mật trước khi cho developer dùng staging

Backstage portal có thể nắm quyền tạo repository, đọc metadata và truy cập công cụ vận hành. Kiểm thử bảo mật phải bao phủ frontend, backend, integrations và actions.

### 11.1. Secret management

- Secret không commit vào Git hoặc đưa vào image layer.
- Runtime nhận secret qua secret manager/external secret hoặc Kubernetes Secret được bảo vệ.
- Token có scope và thời hạn phù hợp.
- Không trả secret trong API response, scaffolder output hoặc logs.
- Có quy trình revoke/rotate và xác minh sau rotate.

### 11.2. Network và proxy

- Chỉ allowlist upstream cần thiết.
- Chặn URL tùy ý từ người dùng để tránh SSRF.
- Kiểm tra TLS certificate của upstream.
- Không tắt TLS verification để staging chạy.
- Hạn chế egress từ backend.
- Giới hạn timeout và response size.

### 11.3. Authorization

- Bảo vệ API ở backend; UI visibility không thay authorization.
- Kiểm tra owner-based access bằng catalog relationships.
- Scaffolder actions có tác dụng phụ cần policy và audit.
- Kubernetes service account chỉ có quyền read-only tối thiểu trong namespace cần hiển thị.
- Tách admin role khỏi developer role.
- Ghi lại ai chạy template, publish repository và thay đổi metadata.

### 11.4. Hardening container

- Chạy bằng non-root user.
- Không chạy privileged.
- Pin image digest.
- Quét image và dependency.
- Giới hạn CPU/memory và filesystem write.
- Cập nhật base image theo quy trình.
- Không mở port/debug interface không cần thiết.
- Bảo đảm pod/service account không tự động nhận token nếu không dùng.

## 12. Rollback và phục hồi staging

### 12.1. Trigger rollback

Rollback hoặc pause release khi:
- Backend không khởi động do config/plugin error.
- Login callback hoặc identity resolution lỗi diện rộng.
- Catalog refresh hoặc scaffolder task gây lỗi không kiểm soát.
- Permission policy mở quyền ngoài dự kiến.
- Plugin integration làm lộ dữ liệu hoặc gọi sai môi trường.
- Error rate/latency vượt ngưỡng staging đã đặt.
- Image không khớp digest được phê duyệt.

Lỗi permission hoặc lộ secret cần dừng luồng liên quan ngay, revoke credential nếu cần và ghi incident.

### 12.2. Quy trình rollback

1. Dừng promotion hoặc traffic test.
2. Ghi release ID, image digest, config revision và thời điểm.
3. Đưa Deployment về image digest trước.
4. Khôi phục ConfigMap/Secret reference theo release manifest.
5. Chờ Pod Ready và kiểm tra login, catalog API, scaffolder API, TechDocs.
6. Xác minh integration không còn dùng credential hoặc endpoint của bản lỗi.
7. Kiểm tra repository đã tạo và task đang chạy.
8. Ghi lại nguyên nhân, tác động và quyết định xử lý dữ liệu.

Ví dụ rollback bằng manifest đã version hóa:

```bash
kubectl -n backstage-staging apply -f releases/backstage-staging-previous.yaml
kubectl -n backstage-staging rollout status deployment/backstage --timeout=5m
kubectl -n backstage-staging get pods -l app=backstage
```

Không chỉ đổi image nếu release còn thay đổi cấu hình, permission policy, plugin registrations hoặc external resources. Software Template có thể đã tạo repository; rollback portal không tự xóa repository đó. Chỉ cleanup tài nguyên được tạo trong lab sau khi kiểm tra owner và retention policy.

### 12.3. Roll-forward và dữ liệu đã tạo

Một số hành động không thể rollback bằng cách đổi image:
- Repository đã được publish.
- Catalog entity đã được đăng ký.
- TechDocs artifact đã được upload.
- Secret đã bị lộ hoặc credential đã bị revoke.
- CI pipeline đã chạy hoặc deployment đã được kích hoạt.

Cần hành động bù trừ riêng: archive repository test, gỡ catalog location không còn hợp lệ, publish docs revision sửa lỗi, rotate credential hoặc chạy pipeline sửa trạng thái. Không tự xóa repository hoặc dữ liệu dùng chung để làm sạch một lần test.

## 13. Checklist nghiệm thu staging

### Artifact và deployment
- [ ] Build xuất phát từ commit đã xác định.
- [ ] Lockfile và package manager được pin.
- [ ] Tests, typecheck, lint và build đạt.
- [ ] Image scan đạt policy và được pin bằng digest.
- [ ] Config staging tách biệt, không còn localhost.
- [ ] Secret không nằm trong source/image/log.
- [ ] Deployment, Service, Ingress, TLS và health checks hoạt động.
- [ ] Logs/metrics/traces có release ID.

### Identity và Catalog
- [ ] Login provider và callback URL đúng staging.
- [ ] User/Group identity resolution chính xác.
- [ ] Component có owner hợp lệ.
- [ ] System/API/Resource relationships được resolve.
- [ ] Catalog refresh và lỗi ingestion được quan sát.
- [ ] Repository source đáng tin cậy và có quy tắc allowlist.

### Self-service và docs
- [ ] Software Template validate input.
- [ ] Publish repository thành công với quyền tối thiểu.
- [ ] Catalog registration thành công.
- [ ] Retry/error path không tạo repository trùng hoặc ghi đè.
- [ ] TechDocs build và publish đúng storage staging.
- [ ] Trang Component mở đúng docs revision.

### Plugins và security
- [ ] Plugin backend/frontend được đăng ký đủ.
- [ ] Integration chỉ truy cập hệ thống staging được cấp.
- [ ] Permission được kiểm tra ở backend.
- [ ] Kubernetes plugin không dùng cluster-admin.
- [ ] Proxy allowlist và TLS verification hoạt động.
- [ ] Không có secret trong browser network/log.

### Vận hành
- [ ] Có dashboard và alert cho backend/integrations.
- [ ] Có owner và contact cho từng integration.
- [ ] Có release manifest và rollback artifact.
- [ ] Đã diễn tập rollback image + config.
- [ ] Đã xử lý tác động phụ của template/TechDocs.
- [ ] Có biên bản test với PASS/FAIL, evidence và người xác nhận.

## 14. Deliverables của bài thực hành

Nộp một staging handoff bundle gồm:

| Deliverable | Nội dung |
|---|---|
| Source revision | Commit SHA, lockfile và plugin list |
| Build evidence | CI run, test/typecheck/lint/build output |
| Image identity | Registry path và immutable digest |
| Runtime config inventory | Config keys, secret reference và owner; không ghi secret value |
| Deployment evidence | Namespace, Deployment, Service, Ingress, rollout status |
| Identity test | Login và User/Group resolution result |
| Catalog test | Entity refs, owner relationship và ingestion result |
| Template test | Task ID, repository URL và registered entityRef |
| TechDocs test | Build ID, publisher location/prefix và docs URL |
| Plugin test | Plugin, upstream, permission và result |
| Security evidence | Scan, RBAC review, secret check và authorization tests |
| Rollback evidence | Digest/config revision trước và sau, thời gian phục hồi |
| Open issues | Lỗi còn lại, mức độ, owner và deadline |

Không đính kèm token, private key, cookie, access header hoặc dữ liệu cá nhân vào bundle.

## 15. Tiêu chí hoàn thành

Bài thực hành đạt khi một developer staging có thể:

1. Đăng nhập và được ánh xạ đúng identity.
2. Tìm Component và xác định được owner.
3. Chạy Software Template với input hợp lệ.
4. Nhận repository mới được publish và catalog entity được đăng ký.
5. Mở TechDocs của Component.
6. Xem thông tin từ plugin tích hợp trong phạm vi được cấp.
7. Bị từ chối khi thử hành động vượt quyền.
8. Hoàn tất hành trình mà không cần platform engineer thao tác thủ công thay cho từng bước thông thường.

Platform team phải chứng minh:
- Artifact và cấu hình có thể tái tạo.
- Secret và quyền tích hợp được giới hạn.
- Backend/ingress có health và observability.
- Lỗi dependency được thể hiện rõ, không làm portal mất kiểm soát.
- Rollback image/config và xử lý tác động phụ đã được diễn tập.

Một portal chỉ hiển thị danh sách plugin chưa phải trải nghiệm self-service hoàn chỉnh. Luồng chỉ thành công khi developer hoàn tất tác vụ từ đầu đến cuối, metadata và ownership chính xác, tài liệu truy cập được và mọi hành động đều được kiểm soát quyền.

## 16. Câu hỏi tự kiểm tra

**Câu 1.** Vì sao phải pin image bằng digest thay vì chỉ dùng tag staging?

*Gợi ý trả lời:* Tag có thể được cập nhật để trỏ sang image khác. Digest xác định chính xác artifact đã kiểm thử và cho phép truy vết/rollback.

**Câu 2.** Vì sao User entity trong catalog quan trọng với authentication resolver?

*Gợi ý trả lời:* Resolver ánh xạ danh tính từ provider sang identity nội bộ. Nếu User/Group không tồn tại hoặc naming không khớp, người dùng có thể không đăng nhập được hoặc bị ánh xạ sai.

**Câu 3.** Một Software Template publish repository thành công nhưng catalog:register thất bại. Cần xử lý thế nào?

*Gợi ý trả lời:* Ghi nhận repository đã được tạo, giữ task evidence, kiểm tra catalog location và retry registration theo cách idempotent; không chạy lại toàn bộ template để tạo repository trùng.

**Câu 4.** Vì sao không nên cấp cluster-admin cho Kubernetes plugin?

*Gợi ý trả lời:* Plugin thường chỉ cần đọc một tập resource. Cluster-admin mở quyền thay đổi/xóa tài nguyên và làm tăng tác động nếu token hoặc backend bị xâm phạm.

**Câu 5.** TechDocs build thành công trên máy developer nhưng staging không hiển thị tài liệu. Cần kiểm tra những lớp nào?

*Gợi ý trả lời:* Catalog annotation/reference, CI generator, publisher configuration, storage prefix/permissions, backend TechDocs plugin và entity refresh.

**Câu 6.** Vì sao ẩn nút thao tác trong UI không đủ để bảo vệ quyền?

*Gợi ý trả lời:* Người dùng có thể gọi API trực tiếp. Authorization phải được thực thi ở backend cho từng action/resource.

**Câu 7.** Rollback portal có xóa repository do template tạo không?

*Gợi ý trả lời:* Không. Repository là tác động bên ngoài độc lập; cần quy trình bù trừ và phê duyệt riêng.

**Câu 8.** Khi nào staging đủ điều kiện để chuyển sang production readiness review?

*Gợi ý trả lời:* Khi các luồng identity, catalog, template, docs và plugin pass; artifact/config có thể truy vết; security/permission đạt; rollback đã diễn tập và các open issue có owner cùng mức độ rõ ràng.

## Kết luận

Triển khai Backstage staging là kiểm chứng một sản phẩm nội bộ có khả năng tự phục vụ, không chỉ là khởi chạy một container. Hãy đóng gói source theo commit cố định, pin image digest, tách cấu hình và secret, triển khai với health check cùng observability, rồi xác minh các luồng đăng nhập, ownership, catalog, template, TechDocs và plugin tích hợp.

Khi developer có thể tạo repository, đăng ký service, đọc tài liệu và truy cập đúng công cụ với quyền phù hợp, portal mới chứng minh được giá trị self-service. Lưu evidence, kiểm tra lỗi và diễn tập rollback cả image lẫn cấu hình trước khi đề xuất đưa portal sang production.

