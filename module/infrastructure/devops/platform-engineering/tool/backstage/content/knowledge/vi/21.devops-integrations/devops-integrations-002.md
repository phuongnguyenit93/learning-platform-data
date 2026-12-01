# Hiển thị build và pipeline qua plugin CI được lựa chọn

> **Chương: Tích hợp DevOps.** Trong **DEVOPS_BACKSTAGE**, trang entity của Software Catalog có thể hiển thị build và pipeline từ hệ thống CI mà team đang vận hành. Plugin CI kết nối entity với repository hoặc build definition, truy vấn trạng thái run, rồi trình bày lịch sử và chi tiết thực thi ngay trong Backstage. Bài này hướng dẫn chọn plugin phù hợp, cấu hình ví dụ GitHub Actions, so sánh với Azure Pipelines và Jenkins, đồng thời kiểm soát credential, annotation và quyền thao tác.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt CI provider, CI plugin frontend, backend integration và entity annotation.
2. Chọn plugin theo CI platform, chức năng cần hiển thị, mức độ duy trì và frontend system của Backstage.
3. Liên kết Component trong Catalog với repository hoặc build definition của CI.
4. Cấu hình GitHub OAuth và cài GitHub Actions plugin.
5. Thêm tab CI/CD hoặc GitHub Actions vào entity page ở frontend system cũ và mới.
6. Hiển thị workflow runs, trạng thái, branch, commit, jobs, steps và logs.
7. Cấu hình Azure Pipelines hoặc Jenkins theo annotation riêng của từng plugin.
8. Xử lý monorepo, nhiều repository và nhiều CI instance.
9. Bảo vệ OAuth credentials, API token và quyền retry workflow.
10. Kiểm chứng dữ liệu build được gắn đúng entity và chẩn đoán lỗi tích hợp.

## 2. Mô hình tích hợp CI trong Backstage

Một CI integration thường gồm bốn phần:

1. **CI provider:** GitHub Actions, Azure Pipelines, Jenkins hoặc một hệ thống build khác. Đây là nơi workflow thực sự chạy.
2. **Backstage plugin:** frontend component hiển thị thông tin build và backend module nếu plugin cần truy vấn provider qua server.
3. **Entity annotation:** metadata giúp plugin biết entity tương ứng với repository, project hoặc job nào ở CI provider.
4. **Credentials và access policy:** thông tin xác thực để plugin đọc build data hoặc thực hiện thao tác được hỗ trợ.

```mermaid
flowchart LR
  DEV["Developer"] --> PORTAL["Backstage Entity Page"]
  PORTAL --> PLUGIN["CI Plugin UI"]
  PLUGIN -->|Entity annotations| CATALOG["Software Catalog"]
  PLUGIN -->|Authenticated request| BACKEND["Backstage Backend / Auth Provider"]
  BACKEND -->|Provider API| CI["GitHub Actions / Azure Pipelines / Jenkins"]
  CI --> RUNS["Workflow runs, builds, jobs, logs"]
  RUNS --> BACKEND
  BACKEND --> PLUGIN
  CI -->|Status and commit| SCM["Source repository"]
```

Catalog lưu quan hệ giữa Component và repository/CI job. Plugin dùng metadata đó để tìm dữ liệu từ provider. CI provider vẫn là nguồn dữ liệu gốc của trạng thái run, log và kết quả build.

### 2.1 Những thông tin có thể hiển thị

Tùy plugin, entity page có thể hiển thị:

- Trạng thái build: success, failure, cancelled, queued hoặc running.
- Workflow/pipeline name và run number.
- Branch, commit SHA, commit message và người khởi chạy.
- Thời điểm bắt đầu, thời lượng và link tới CI provider.
- Các job thuộc một workflow run.
- Các step và log của job.
- Lịch sử nhiều lần chạy và phân trang.
- Thao tác retry hoặc mở run ở CI provider nếu plugin hỗ trợ.

Không phải plugin nào cũng cung cấp tất cả các trường trên. Hãy đọc feature list, limitations và release status của plugin trước khi thiết kế giao diện.

### 2.2 Build status không phải deployment health

Một pipeline thành công chỉ chứng minh các bước mà pipeline báo cáo đã hoàn thành. Nó không tự chứng minh workload đang healthy ở production.

Ví dụ:

- Build và unit test thành công nhưng deploy chưa chạy.
- Pipeline deploy thành công nhưng Pod crash sau đó.
- Build chạy trên branch feature, không phải phiên bản đang production.
- Workflow bị huỷ giữa chừng hoặc chỉ chạy một phần job.

Nếu cần health sau deploy, kết hợp CI plugin với Kubernetes, Argo CD, monitoring hoặc deployment plugin phù hợp. Không dùng một dấu tick CI để thay thế trạng thái vận hành runtime.

## 3. Chọn CI plugin phù hợp

Bắt đầu bằng cách xác định CI platform đang là nguồn sự thật của team. Chọn plugin có annotation khớp với mô hình repository/job và có package được duy trì cho phiên bản Backstage đang sử dụng.

| CI provider | Plugin tham khảo | Metadata liên kết entity | Đặc điểm cần biết |
|---|---|---|---|
| GitHub Actions | `@backstage-community/plugin-github-actions` | `github.com/project-slug: owner/repository` | Workflow runs, jobs, steps, logs, retry; dùng GitHub OAuth |
| Azure Pipelines | `@backstage-community/plugin-azure-devops` | `dev.azure.com/project-repo`, có thể thêm `dev.azure.com/build-definition` | Có backend integration; hỗ trợ pipeline builds và một số Azure Repos views |
| Jenkins | `@backstage-community/plugin-jenkins` và `@backstage-community/plugin-jenkins-backend` | `jenkins.io/job-full-name` | Frontend/backend tách riêng; plugin hiện được đánh dấu Alpha |
| CircleCI, Buildkite và GitLab CI | Tìm plugin phù hợp trong Backstage Plugin Directory | Phụ thuộc plugin | Kiểm tra package, annotation, provider auth, release và compatibility |

Plugin catalog và README của từng dự án có thể thay đổi. Không sao chép annotation của một provider sang provider khác; annotation là hợp đồng mà plugin cụ thể đọc để tìm build.

### 3.1 Checklist chọn plugin

Trước khi cài, xác minh:

- CI provider và cách tổ chức repository/project/job.
- Plugin hỗ trợ Backstage version đang chạy.
- Plugin hỗ trợ new frontend system, old frontend system hay cả hai.
- Có cần frontend package, backend package hoặc cả hai.
- Annotation chính xác và cách xử lý monorepo.
- Credential cần OAuth, PAT, service account hay API token.
- Plugin có permission framework, retry hoặc action ghi dữ liệu không.
- Plugin đang Stable, Beta, Alpha hay không còn được duy trì.
- Có hỗ trợ GitHub Enterprise, Azure DevOps Server hoặc Jenkins nhiều instance không.

Không cài đồng thời nhiều plugin chỉ để thử. Hãy chọn một provider làm nguồn chính cho entity, sau đó mở rộng khi có nhu cầu rõ ràng.

## 4. Ví dụ chính: hiển thị GitHub Actions

GitHub Actions plugin của Backstage Community hiển thị workflow runs cho repository được liên kết với entity. Plugin có thể trình bày dạng bảng hoặc card, mở chi tiết run, xem job/step logs và retry run.

Plugin hiện yêu cầu Backstage UI (BUI); BUI được tích hợp trong Backstage từ phiên bản 1.41.0. Hãy xác minh app của tổ chức đã bật UI layer tương ứng.

### 4.1 Tạo GitHub OAuth App

Trong GitHub Organization, tạo OAuth App cho Backstage và đặt Authorization callback URL theo backend URL:

```text
https://backstage.example.com/api/auth/github/handler/frame
```

Khi phát triển local, callback có thể dùng `http://localhost:7007/api/auth/github/handler/frame`. Trên production, thay bằng base URL thực của Backstage backend.

Lấy Client ID và Client Secret. Đưa chúng vào secret/environment store của môi trường triển khai, ví dụ:

```text
AUTH_GITHUB_CLIENT_ID
AUTH_GITHUB_CLIENT_SECRET
```

Không commit secret vào repository hoặc đưa secret vào `catalog-info.yaml`.

Cấu hình auth provider trong `app-config.yaml`:

```yaml
auth:
  providers:
    github:
      development:
        clientId: ${AUTH_GITHUB_CLIENT_ID}
        clientSecret: ${AUTH_GITHUB_CLIENT_SECRET}
```

Tên profile `development` là ví dụ cho cấu hình môi trường phát triển; cấu hình production phải dùng profile và callback URL tương ứng với deployment. Nếu Backstage đã dùng GitHub sign-in, provider có thể đã tồn tại. Nếu chưa, cài GitHub auth backend module theo tài liệu Auth Provider của Backstage và đăng ký module vào backend.

Tài khoản hoặc tổ chức sở hữu OAuth App quyết định repository nào app có thể truy cập. Hãy dùng organization app được tổ chức phê duyệt, kiểm tra chính sách OAuth của GitHub Organization và chỉ cấp quyền đọc cần thiết cho trải nghiệm hiển thị build.

### 4.2 Cài frontend plugin

Từ thư mục gốc Backstage:

```bash
yarn --cwd packages/app add @backstage-community/plugin-github-actions
```

Nếu GitHub provider chưa được cài ở backend:

```bash
yarn --cwd packages/backend add @backstage/plugin-auth-backend-module-github-provider
```

Đăng ký auth provider module trong backend nếu chưa có:

```ts
backend.add(
  import('@backstage/plugin-auth-backend-module-github-provider'),
);
```

Lệnh cài auth provider là phần bổ sung cho cấu hình GitHub authentication. Plugin GitHub Actions dùng OAuth provider để lấy quyền truy cập API; không đưa GitHub Client Secret vào frontend code.

### 4.3 Liên kết Component với GitHub repository

Trong `catalog-info.yaml` của Component, thêm annotation `github.com/project-slug` với giá trị `owner/repository`:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  namespace: default
  name: payments-service
  description: Payment processing service
  annotations:
    github.com/project-slug: acme/payments-service
spec:
  type: service
  lifecycle: production
  owner: group:default/payments-team
```

Giá trị `acme/payments-service` phải là đúng owner và repository trên GitHub. Annotation này liên kết entity với repository để plugin tìm workflow runs. Nó không phải GitHub token và không cấp quyền cho user.

Sau khi cập nhật descriptor, đảm bảo entity đã được đăng ký hoặc refresh trong Catalog. Kiểm tra annotation xuất hiện trong metadata của entity.

### 4.4 Thêm tab cho old frontend system

Với frontend system cũ, thêm component vào `EntityPage.tsx`:

```tsx
import {
  EntityGithubActionsContent,
  isGithubActionsAvailable,
} from '@backstage-community/plugin-github-actions';

const serviceEntityPage = (
  <EntityLayout>
    {/* Các tab khác */}
    <EntityLayout.Route
      path="/github-actions"
      title="GitHub Actions"
      if={isGithubActionsAvailable}
    >
      <EntityGithubActionsContent />
    </EntityLayout.Route>
  </EntityLayout>
);
```

`isGithubActionsAvailable` kiểm tra entity có annotation mà plugin cần hay không. Nhờ vậy tab chỉ xuất hiện cho entity đã được liên kết với repository.

Có thể hiển thị card view thay cho table view:

```tsx
<EntityGithubActionsContent view="cards" />
```

Dùng table view khi cần so sánh nhiều run; dùng card view khi muốn trình bày gọn và chọn branch nhanh.

### 4.5 Bật plugin trong new frontend system

Nếu Backstage app dùng new frontend system, import alpha export và thêm plugin vào `features`:

```tsx
import githubActionsPlugin from
  '@backstage-community/plugin-github-actions/alpha';

export const app = createApp({
  features: [
    // Các plugin khác
    githubActionsPlugin,
  ],
});
```

Không thêm đồng thời cả route old frontend và feature new frontend cho cùng một plugin. Chọn đúng cách wiring tương ứng với kiến trúc app hiện tại.

### 4.6 GitHub Enterprise hoặc GitHub tự host

Với GitHub Enterprise Server, cấu hình host và API base URL trong `app-config.yaml`:

```yaml
integrations:
  github:
    - host: github.example.com
      apiBaseUrl: https://github.example.com/api/v3
```

Giá trị `host` phải khớp host của source location và repository. `apiBaseUrl` phải trỏ tới API endpoint của GitHub Enterprise instance. Kiểm tra TLS certificate, DNS và network route từ Backstage backend tới GitHub Enterprise.

### 4.7 Dữ liệu xuất hiện trên entity page

Sau khi cài và liên kết entity, plugin có thể hiển thị:

- Danh sách workflow runs gần đây.
- Trạng thái và branch của từng run.
- Commit information và thời gian chạy.
- Chi tiết các jobs của run.
- Step logs để tìm nguyên nhân thất bại.
- Link mở run ở GitHub.
- Retry run nếu plugin version và credential cho phép.

Plugin GitHub Actions hiện có giới hạn được tài liệu ghi nhận là tối đa 100 apps cho một OAuth client/token pair. Nếu tổ chức có quy mô lớn, kiểm tra giới hạn này cùng với rate limits của GitHub API.

## 5. Tích hợp Azure Pipelines

Nếu CI chính là Azure DevOps, dùng plugin `@backstage-community/plugin-azure-devops`. Plugin hỗ trợ Azure Pipelines builds, Azure Repos pull requests, Git tags và README. Cần cấu hình Azure DevOps backend trước khi thêm frontend.

### 5.1 Liên kết entity với project/repository

Annotation cơ bản:

```yaml
metadata:
  annotations:
    dev.azure.com/project-repo: payments-platform/payments-service
```

Trong đó `payments-platform` là Team Project và `payments-service` là repository nằm trong Team Project đó.

Để xác định build definition cụ thể, đặc biệt khi monorepo có nhiều entity hoặc nhiều pipeline, thêm:

```yaml
metadata:
  annotations:
    dev.azure.com/project-repo: payments-platform/payments-service
    dev.azure.com/build-definition: payments-ci
```

Nếu pipeline nằm trong project khác với project chứa source repository, có thể cần annotation `dev.azure.com/project` để xác định project chứa build.

### 5.2 Cài frontend và hiển thị pipeline

Cài package:

```bash
yarn --cwd packages/app add @backstage-community/plugin-azure-devops
```

Thêm content component vào CI/CD section của entity page:

```tsx
import {
  EntityAzurePipelinesContent,
  isAzureDevOpsAvailable,
} from '@backstage-community/plugin-azure-devops';

const cicdContent = (
  <EntitySwitch>
    <EntitySwitch.Case if={isAzureDevOpsAvailable}>
      <EntityAzurePipelinesContent defaultLimit={25} />
    </EntitySwitch.Case>
  </EntitySwitch>
);
```

Plugin có các package backend riêng; cài và cấu hình backend theo README của đúng phiên bản. Với new frontend system, dùng alpha export được cung cấp bởi phiên bản plugin đã cài.

## 6. Tích hợp Jenkins

Jenkins phù hợp với tổ chức đang vận hành Jenkins controller và muốn hiển thị build theo từng Component. Community plugin hiện chia frontend và backend thành hai package và README đánh dấu plugin Alpha.

### 6.1 Cài backend

```bash
yarn --cwd packages/backend add @backstage-community/plugin-jenkins-backend
```

Đăng ký plugin trong backend:

```ts
backend.add(
  import('@backstage-community/plugin-jenkins-backend'),
);
```

Backend plugin tìm Jenkins instance và job tương ứng với entity, gọi Jenkins API rồi cung cấp dữ liệu cho frontend.

### 6.2 Cấu hình Jenkins credentials

Ví dụ một Jenkins instance:

```yaml
jenkins:
  baseUrl: https://jenkins.example.com
  username: backstage-bot
  apiKey: ${JENKINS_API_KEY}
  projectCountLimit: 50
```

Dùng service account riêng với quyền đọc build/job cần thiết. API key lấy từ secret store hoặc environment variable. Không lưu API key trực tiếp trong source control.

Nếu có nhiều Jenkins controllers, cấu hình `jenkins.instances` với tên instance riêng và tham chiếu instance đó trong entity annotation. Kiểm tra `allowedBaseUrlOverrideRegex` nếu cho phép entity metadata override base URL; không cho phép URL tùy ý vì có thể tạo SSRF hoặc gửi credential tới host không tin cậy.

### 6.3 Liên kết entity với Jenkins job

```yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: payments-service
  annotations:
    jenkins.io/job-full-name: payments/payments-service
spec:
  type: service
  lifecycle: production
  owner: group:default/payments-team
```

`jenkins.io/job-full-name` là annotation hiện được README plugin khuyến nghị. Annotation cũ `jenkins.io/github-folder` được giữ tương thích nhưng đã được thay bằng key mới.

### 6.4 Cài frontend và hiển thị

```bash
yarn --cwd packages/app add @backstage-community/plugin-jenkins
```

Trong old frontend system, thêm `EntityJenkinsContent` vào CI/CD tab và `EntityLatestJenkinsRunCard` vào overview page:

```tsx
import {
  EntityJenkinsContent,
  EntityLatestJenkinsRunCard,
  isJenkinsAvailable,
} from '@backstage-community/plugin-jenkins';

const cicdTab = (
  <EntitySwitch>
    <EntitySwitch.Case if={isJenkinsAvailable}>
      <EntityJenkinsContent />
    </EntitySwitch.Case>
  </EntitySwitch>
);

const latestBuildCard = (
  <EntitySwitch>
    <EntitySwitch.Case if={isJenkinsAvailable}>
      <EntityLatestJenkinsRunCard
        branch="main,master"
        variant="gridItem"
      />
    </EntitySwitch.Case>
  </EntitySwitch>
);
```

Với new frontend system, dùng alpha export và extension tương ứng trong README của bản cài. Do plugin còn Alpha, cần đánh giá mức độ phù hợp với yêu cầu production và kiểm tra thay đổi API trước khi nâng cấp.

## 7. Monorepo và nhiều pipeline trên một entity

Một repository có thể chứa nhiều Component. Ví dụ:

```text
platform/
├── services/
│   ├── payments/
│   └── orders/
└── .github/
    └── workflows/
        ├── payments-ci.yml
        └── orders-ci.yml
```

Annotation của GitHub Actions `github.com/project-slug` xác định repository. Nếu nhiều entity cùng trỏ vào một repository, plugin có thể truy vấn workflow runs của cùng repository; annotation này không tự định danh một workflow file riêng cho từng Component.

Để tránh hiển thị sai ngữ cảnh:

- Thống nhất tên workflow theo service.
- Tổ chức workflow filter/branch convention rõ ràng.
- Kiểm tra dữ liệu plugin trả về với entity source location.
- Nếu cần phân biệt chính xác theo workflow path hoặc subdirectory, xác minh plugin có hỗ trợ filter đó hay cần custom integration.
- Không giả định một annotation repository có thể phân tách pipeline của nhiều Component.

Với Azure DevOps, plugin cung cấp annotation `dev.azure.com/build-definition` để chỉ rõ build definition cho entity. Với Jenkins, annotation job full name trỏ tới job/folder cụ thể.

### 7.1 Một entity có nhiều CI job

Nếu một Component có nhiều pipeline độc lập (build, security scan, release), chọn cách biểu diễn được plugin hỗ trợ:

- Dùng một plugin có thể gắn nhiều job/definition.
- Tách pipeline thành nhiều job mà plugin có thể nhóm trong một run.
- Tạo custom card hiển thị các link trạng thái nếu plugin không hỗ trợ nhiều job.
- Ghi metadata rõ ràng về pipeline chính và pipeline phụ.

Không tạo nhiều annotation cùng key trong YAML. Nếu plugin chỉ hỗ trợ một repository hoặc job ref, cần chọn một nguồn chính hoặc mở rộng plugin.

## 8. Credential, quyền truy cập và an toàn vận hành

CI plugin thường đọc dữ liệu nhạy cảm ở mức repository/build logs. Một số plugin còn cho phép retry run. Cấu hình quyền phải phù hợp với dữ liệu và thao tác mà portal cung cấp.

### 8.1 Quản lý credential

- Lưu OAuth Client Secret, Jenkins API key và Azure credentials trong secret store hoặc environment variable.
- Dùng service account riêng cho Backstage integration.
- Cấp quyền tối thiểu theo repository, project và operation.
- Ưu tiên credential có thể rotate và revoke.
- Không đặt token vào entity annotation, labels, template parameter công khai hoặc frontend bundle.
- Không ghi Authorization header hay token vào application logs.
- Tách credential development, staging và production.

GitHub OAuth App nên thuộc organization quản lý repository. Với Jenkins, dùng API key của bot account. Với Azure DevOps, dùng cơ chế auth được backend plugin hỗ trợ và chỉ cấp quyền đọc pipeline/repository cần thiết.

### 8.2 Quyền đọc build và quyền retry là hai việc khác nhau

Người dùng có thể được phép xem build history nhưng không được phép retry pipeline. Retry có thể kích hoạt workflow, tiêu tốn runner, triển khai hoặc thay đổi trạng thái hệ thống.

Nếu plugin có thao tác retry:

- Xác minh plugin permission framework có hỗ trợ operation đó hay không.
- Giới hạn quyền theo entity owner/team hoặc role phù hợp.
- Kiểm tra authorization ở backend trước khi gửi lệnh tới CI provider.
- Ghi audit actor, entity, workflow/run ID, thời điểm và kết quả.
- Giữ liên kết tới CI provider để người dùng xem log chi tiết khi cần.
- Không dựa vào việc ẩn nút ở frontend làm cơ chế bảo vệ duy nhất.

Với plugin chỉ hiển thị trạng thái, quyền xem vẫn cần xem xét vì log có thể chứa thông tin nội bộ. Hãy kiểm tra access control của provider và cách plugin phân phối dữ liệu qua backend/frontend.

### 8.3 Build logs và thông tin nhạy cảm

Build logs đôi khi chứa URL nội bộ, tên package, thông tin môi trường hoặc dữ liệu vô tình bị in ra. Hãy:

- Bật secret masking tại CI provider.
- Không để pipeline in env vars hoặc token.
- Kiểm tra quyền đọc logs ở provider.
- Không cache logs lâu hơn chính sách.
- Cân nhắc giới hạn plugin tab cho nhóm entity/user phù hợp.
- Dùng audit và retention policy của provider.

## 9. Kiểm chứng dữ liệu build trên entity page

Sau khi cài plugin, kiểm tra theo từng lớp:

1. **Catalog:** entity có annotation đúng, không sai owner/repository/project/job.
2. **Frontend:** plugin đã được cài và route/extension xuất hiện.
3. **Availability check:** `isGithubActionsAvailable`, `isAzureDevOpsAvailable` hoặc `isJenkinsAvailable` trả đúng theo annotation.
4. **Authentication:** OAuth/provider/backend credentials hoạt động.
5. **Provider access:** Backstage đọc được repository, job hoặc build definition.
6. **Build data:** workflow runs hiển thị đúng branch, commit, status và thời gian.
7. **Details:** mở một run, kiểm tra jobs, steps và logs.
8. **External link:** link mở đúng run trong provider.
9. **Permission:** người không có quyền không thể đọc dữ liệu bị giới hạn hoặc retry.
10. **Freshness:** trạng thái hiển thị đủ mới so với CI provider.

So sánh một run đang chạy, một run thành công và một run thất bại. Điều này giúp phát hiện lỗi mapping trạng thái hoặc sai repository sớm.

## 10. Lỗi thường gặp và cách xử lý

| Hiện tượng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Không thấy tab CI/CD | Chưa cài frontend plugin hoặc chưa thêm extension/route | Kiểm tra package và EntityPage/App features |
| Tab không xuất hiện với một entity | Annotation thiếu hoặc sai key | So sánh catalog-info.yaml với README plugin |
| GitHub Actions không có run | github.com/project-slug sai owner/repo hoặc OAuth không đọc được repo | Kiểm tra slug và organization OAuth approval |
| GitHub OAuth callback lỗi | Callback URL không khớp backend URL | Cập nhật callback URL chính xác cho môi trường |
| GitHub Enterprise không kết nối | Thiếu host/apiBaseUrl hoặc backend không có network | Cấu hình integration và kiểm tra DNS/TLS |
| Azure Pipelines không có build | Thiếu project-repo hoặc build definition không đúng | Kiểm tra Team Project, repo và annotation |
| Jenkins trả 401 | Username/API key sai hoặc bot không có quyền | Rotate key và cấp quyền đọc cần thiết |
| Jenkins không tìm thấy job | Job full name/folder path không chính xác | Dùng annotation jenkins.io/job-full-name đúng path |
| Entity monorepo hiển thị run của service khác | Plugin chỉ map ở repository level | Xác minh workflow filters hoặc dùng annotation/build definition riêng nếu được hỗ trợ |
| Build status cũ | Provider API rate limit, cache hoặc request lỗi | Kiểm tra backend logs, API quota và refresh |
| Run hiển thị nhưng không xem được log | Credential thiếu quyền đọc logs hoặc plugin không lấy được job details | Kiểm tra scope/permission ở provider |
| Retry thất bại | User/plugin không có quyền ghi hoặc provider từ chối | Kiểm tra retry permission và provider policy |
| Lỗi type/module khi build app | Package version không tương thích Backstage | Kiểm tra peer dependencies và release notes |
| New frontend system không hiện plugin | Chưa thêm feature hoặc sai alpha export | Theo đúng README của phiên bản plugin |
| Dùng sai annotation giữa các provider | Sao chép metadata của plugin khác | Kiểm tra key và schema annotation riêng từng plugin |

## 11. Bài thực hành: hiển thị Payments Service pipeline

### Bối cảnh

DEVOPS_BACKSTAGE có Component `payments-service` trong Catalog. Repository `acme/payments-service` dùng GitHub Actions để chạy test, build container và deploy staging. Mục tiêu là hiển thị trạng thái pipeline ngay trên entity page.

### Phần A — Liên kết Catalog

1. Mở `catalog-info.yaml` của Payments Service.
2. Thêm `github.com/project-slug: acme/payments-service`.
3. Đảm bảo entity có owner và system phù hợp.
4. Commit descriptor và refresh entity trong Catalog.
5. Mở metadata và xác minh annotation.

### Phần B — Cấu hình OAuth

1. Tạo GitHub OAuth App trong organization.
2. Đặt callback URL tới `/api/auth/github/handler/frame` của Backstage backend.
3. Lưu Client ID/Secret vào secret store.
4. Cấu hình GitHub auth provider.
5. Kiểm tra organization đã phê duyệt OAuth App và repository access.

### Phần C — Cài plugin và gắn UI

1. Cài `@backstage-community/plugin-github-actions`.
2. Nếu cần, cài và đăng ký GitHub auth provider backend module.
3. Thêm `EntityGithubActionsContent` vào entity page hoặc bật `githubActionsPlugin` trong new frontend system.
4. Kiểm tra availability condition.
5. Khởi động app và backend.

### Phần D — Xác minh workflow

1. Mở entity `payments-service`.
2. Mở tab GitHub Actions.
3. Xác minh run của repository đúng.
4. Mở một run thành công và xem job/step.
5. Mở một run thất bại và xem logs.
6. Mở link external để so sánh với GitHub.
7. Chỉ thử retry trên run test/staging khi user có quyền và quy trình cho phép.

### Phần E — Kiểm thử quyền và mapping

| Kịch bản | Kết quả mong đợi |
|---|---|
| Entity có slug đúng | Hiển thị workflow runs của repo tương ứng |
| Entity thiếu annotation | Tab không xuất hiện khi dùng availability check |
| OAuth không được cấp quyền repo | Plugin không đọc được dữ liệu của repository đó |
| Run thành công | Trạng thái success và link tới run đúng |
| Run thất bại | Có thể mở chi tiết jobs/steps/logs nếu credential cho phép |
| User không có quyền retry | Không được kích hoạt retry qua backend/provider |
| Hai entity dùng cùng repository slug | Có nguy cơ cùng thấy run của repository; cần thiết kế monorepo rõ |
| Đổi repository | Cập nhật annotation và xác minh dữ liệu mới |

### Tiêu chí hoàn thành

- Chọn được plugin phù hợp với CI provider hiện tại.
- Hiểu vai trò frontend, backend, annotation và credentials.
- Entity được liên kết với đúng repository hoặc build definition.
- Plugin hiển thị build status và run history.
- Có thể xem chi tiết run, job, step hoặc logs theo khả năng plugin.
- OAuth/API credentials được bảo vệ và có thể rotate.
- New/old frontend wiring được cấu hình đúng.
- Monorepo mapping không làm lẫn pipeline giữa các entity.
- Quyền đọc và retry được kiểm soát.
- Biết build status khác runtime deployment health.

### Câu hỏi tự kiểm tra

1. CI provider và Backstage CI plugin khác nhau như thế nào?
2. Vì sao entity annotation cần đúng repository/project/job?
3. `github.com/project-slug` biểu diễn giá trị gì?
4. GitHub Actions plugin cần OAuth App để làm gì?
5. Vì sao không đưa OAuth Client Secret vào frontend?
6. Azure Pipelines cần những annotation nào để xác định build definition?
7. `jenkins.io/job-full-name` dùng để tìm đối tượng nào?
8. Vì sao plugin Jenkins Alpha cần được đánh giá kỹ trước production?
9. Tại sao hai Component trong monorepo có thể thấy cùng workflow runs?
10. Build thành công có chứng minh service đang healthy không?
11. Vì sao quyền xem build logs khác quyền retry run?
12. Khi plugin không hiển thị run, cần kiểm tra những lớp nào?

## 12. Tài liệu tham khảo

- [Backstage Community — GitHub Actions Plugin](https://github.com/backstage/community-plugins/tree/main/workspaces/github/plugins/github-actions)
- [Backstage Community — Azure DevOps Plugin](https://github.com/backstage/community-plugins/tree/main/workspaces/azure-devops/plugins/azure-devops)
- [Backstage Community — Jenkins Plugin](https://github.com/backstage/community-plugins/tree/main/workspaces/jenkins/plugins/jenkins)
- [Backstage Community — Jenkins Backend Plugin](https://github.com/backstage/community-plugins/tree/main/workspaces/jenkins/plugins/jenkins-backend)
- [Backstage — Software Catalog Annotations](https://backstage.io/docs/features/software-catalog/well-known-annotations/)
- [Backstage — Auth Provider Configuration](https://backstage.io/docs/auth/)
- [Backstage — GitHub Auth Provider](https://backstage.io/docs/auth/github/provider/)
- [Backstage Plugin Directory — CI/CD](https://backstage.io/plugins/)

> **Lưu ý phiên bản:** Package, annotation, frontend export, backend module và permission behavior thay đổi theo release của từng plugin. GitHub Actions, Azure DevOps và Jenkins ví dụ ở đây dựa trên tài liệu Community Plugin hiện hành; Jenkins plugin được đánh dấu Alpha. Hãy đối chiếu README và peer dependencies của phiên bản đang cài trước khi nâng cấp. Bài này tập trung vào hiển thị build/pipeline; chưa thực hiện vòng Content QA chuyên môn.

