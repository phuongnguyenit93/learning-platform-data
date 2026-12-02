# Truyền secrets hoặc thông tin xác thực với quyền giới hạn

## 1. Vì sao Scaffolder cần quản lý secrets?

Software Templates thường thực hiện các thao tác vượt quá việc tạo file: đọc repository private, publish source code, tạo pull request, đẩy package, gọi cloud API hoặc kích hoạt deployment. Những thao tác này cần thông tin xác thực như OAuth access token, API token, password hoặc credential của service account.

Trong module **DEVOPS_BACKSTAGE**, Software Templates giúp developer tự tạo service, website, thư viện và quy trình DevOps theo chuẩn tổ chức. Template có thể cần quyền của người đang chạy để publish repository của họ, hoặc dùng credential backend để thực hiện tác vụ nền thuộc trách nhiệm của platform. Nếu truyền credential sai cách, token có thể xuất hiện trong form review, task log, file được commit hoặc metadata Catalog.

Backstage Scaffolder cung cấp **secrets context** để chuyển các giá trị nhạy cảm tới action cần chúng. Với SCM, `RepoUrlPicker` có thể xin OAuth credential từ người dùng qua `ScmAuthApi` và đặt token vào `secrets` context. Với API token khác, có thể dùng field `Secret` hoặc cung cấp secret khi tạo task qua API. Mục tiêu là giữ credential trong đúng luồng cần thiết và giới hạn quyền theo nguyên tắc least privilege.

## 2. Phân biệt ba nguồn credential

Trước khi viết template, hãy xác định token thuộc về ai và ai chịu trách nhiệm quản lý nó.

| Loại credential | Danh tính tại hệ thống đích | Nguồn cấp | Trường hợp phù hợp |
| --- | --- | --- | --- |
| **User delegated credential** | Người dùng đang chạy template | OAuth/SCM auth flow qua `ScmAuthApi` | Publish repository hoặc thao tác phải tuân theo quyền riêng của user |
| **Backend integration credential** | Backstage backend/service account/app | `integrations.*` trong `app-config.yaml`, secret manager hoặc workload identity | Catalog ingestion, job nền và tác vụ thuộc trách nhiệm của portal |
| **Secret do người dùng cung cấp** | Tùy token mà người dùng nhập | `ui:field: Secret` hoặc task API `secrets` | Credential cho một hệ thống ngoài chưa có delegated auth integration |

Ví dụ backend integration credential cho GitHub:

```yaml
integrations:
  github:
    - host: github.com
      token: ${GITHUB_TOKEN}
```

`GITHUB_TOKEN` phải được inject từ secret manager hoặc môi trường backend. Token này thuộc workload Backstage; nó không tự xuất hiện trong `${{ secrets.* }}` và không đại diện cho người dùng đang chạy template.

Ba loại này không thay thế nhau:

- User token thể hiện quyền của người chạy template ở Git provider.
- Backend integration credential thể hiện quyền của workload Backstage, không phải quyền cá nhân của user.
- Secret nhập thủ công là dữ liệu nhạy cảm do người dùng cung cấp; template phải xác định rõ action nào sử dụng và quyền nào cần có.

Không dùng backend token quản trị chung để thay cho quyền cá nhân khi nghiệp vụ yêu cầu external service phải xác minh chính người dùng. Ngược lại, không bắt mọi người dùng nhập một token thủ công nếu Backstage có thể dùng delegated auth hoặc workload identity phù hợp.

## 3. Bốn lớp kiểm soát khi truyền credential

Một template an toàn cần kiểm soát đồng thời bốn lớp:

1. **Nguồn cấp credential:** ai cấp token, token đại diện user hay service, scope và thời hạn ra sao.
2. **Phạm vi template:** host, organization, project, repository và action nào được phép dùng token.
3. **Permission trong Backstage:** ai được xem template, đọc parameter/step, tạo task và thực thi action.
4. **Xử lý secret trong task:** token chỉ được truyền tới action cần nó, không bị ghi vào log, file output, Catalog metadata hoặc kết quả hiển thị.

```mermaid
flowchart TD
    U[Người dùng đã đăng nhập] --> P[RepoUrlPicker / Secret field]
    P -->|OAuth token hoặc secret| S[Scaffolder secrets context]
    S -->|Chỉ truyền vào input cần thiết| A[Action handler]
    A -->|Credential có scope giới hạn| EXT[SCM / Cloud / API đích]
    U --> PERM[Backstage Permission Framework]
    PERM -->|Cho phép hoặc từ chối| TASK[Task / Step / Action]
    TASK --> A
    A -->|Không ghi token vào output/log/file| R[Kết quả không chứa secret]
```

Permission ở Backstage và scope ở hệ thống đích là hai lớp độc lập. Một user có quyền chạy template vẫn có thể bị GitHub từ chối nếu token thiếu scope; một token GitHub có quyền ghi cũng không có nghĩa user được phép chạy template trong Backstage.

## 4. Dùng `RepoUrlPicker` để xin OAuth token của người dùng

`RepoUrlPicker` có thể yêu cầu người dùng xác thực với SCM provider đã chọn. Cấu hình `requestUserCredentials` xác định key lưu token trong template secrets context và các scope bổ sung cần xin.

Ví dụ GitHub:

```yaml
parameters:
  - title: Repository
    required:
      - repoUrl
    properties:
      repoUrl:
        title: Repository location
        type: string
        ui:field: RepoUrlPicker
        ui:options:
          allowedHosts:
            - github.com
          allowedOrganizations:
            - acme
          requestUserCredentials:
            secretsKey: USER_OAUTH_TOKEN
            additionalScopes:
              github:
                - workflow:write
```

Khi người dùng chọn repository, picker sử dụng `ScmAuthApi` để xin credential từ provider. Token được lưu dưới key `USER_OAUTH_TOKEN` trong secrets context và có thể tham chiếu trong template bằng `${{ secrets.USER_OAUTH_TOKEN }}`.

`allowedHosts` và `allowedOrganizations` giới hạn lựa chọn trong picker. Có thể dùng thêm `allowedProjects`, `allowedOwners` và `allowedRepos` nếu provider hỗ trợ. Đây là giới hạn giao diện lựa chọn; backend permission và quyền thực tế của token vẫn phải được kiểm tra riêng.

### Lưu ý về scope mặc định của RepoUrlPicker

Trong implementation `RepoUrlPicker` hiện tại, khi `requestUserCredentials` được bật, picker gọi `ScmAuthApi.getCredentials` với `repoWrite: true` và các `additionalScopes` đã khai báo. Vì vậy, việc dùng picker cho publish flow có thể yêu cầu quyền ghi repository ngay cả khi template chỉ khai báo một vài field bổ sung. Hãy kiểm tra phiên bản Backstage đang pin và không dùng luồng này như một cách xin token read-only nếu yêu cầu bảo mật cần scope hẹp hơn.

`additionalScopes` hỗ trợ provider như `github`, `gitlab`, `bitbucket`, `azure` và `gerrit` theo tích hợp tương ứng. Chỉ thêm scope thực sự cần; ví dụ quyền workflow chỉ nên xin nếu template tạo hoặc cập nhật workflow CI.

## 5. Truyền token vào đúng action

Sau khi picker lưu token vào secrets context, truyền token vào input của action cần nó. Ví dụ `publish:github`:

```yaml
steps:
  - id: publish
    name: Publish repository
    action: publish:github
    input:
      repoUrl: ${{ parameters.repoUrl }}
      token: ${{ secrets.USER_OAUTH_TOKEN }}
      description: ${{ parameters.description }}
      defaultBranch: main
```

Token chỉ được truyền vào action publish. Không đưa token vào `fetch:template.values`, vì các giá trị đó có thể được dùng để render file trong workspace. Không đưa token vào `spec.output`, `metadata.annotations`, `catalog-info.yaml`, link hoặc description.

Một workflow hoàn chỉnh có thể dùng token ở step publish, còn step đăng ký Catalog chỉ dùng URL output:

```yaml
steps:
  - id: publish
    name: Publish repository
    action: publish:github
    input:
      repoUrl: ${{ parameters.repoUrl }}
      token: ${{ secrets.USER_OAUTH_TOKEN }}

  - id: register
    name: Register Component
    action: catalog:register
    input:
      repoContentsUrl: ${{ steps.publish.output.repoContentsUrl }}
      catalogInfoPath: /catalog-info.yaml
```

`catalog:register` không cần nhận lại token chỉ vì step trước đã dùng nó. Hãy chỉ truyền credential cho action có hợp đồng input yêu cầu.

## 6. `ScmAuthApi` và điều kiện để user credential hoạt động

`ScmAuthApi` là API chung để frontend xin credential cho SCM resource thay vì gọi trực tiếp từng provider auth API. Nó được dùng bởi `RepoUrlPicker`, Catalog Import và những luồng SCM khác.

Để `requestUserCredentials` hoạt động, cần:

- Cấu hình auth provider cho SCM tương ứng, ví dụ GitHub OAuth.
- Đăng ký `ScmAuthApi` cùng SCM integration trong frontend.
- Cho phép callback/redirect URI của auth provider trỏ đúng Backstage instance.
- Đảm bảo người dùng đã đăng nhập và có thể cấp quyền OAuth cho host được chọn.
- Dùng provider key đúng với `additionalScopes` và host trong `integrations`.

Với **New Frontend System**, default `ScmAuthApi` hỗ trợ GitHub, GitLab, Azure DevOps, Bitbucket Server và Bitbucket Cloud được đăng ký tự động. Với frontend classic, ứng dụng thường cần đăng ký factory trong `packages/app/src/apis.ts`, ví dụ:

```ts
import { ScmAuth } from '@backstage/integration-react';

export const apis = [
  ScmAuth.createDefaultApiFactory(),
  // Các API factory khác của ứng dụng
];
```

Đây là đoạn trích cho classic frontend; không đăng ký factory trùng nếu new frontend system đã cung cấp mặc định. Nếu tổ chức chỉ hỗ trợ một tập provider, có thể cấu hình custom `ScmAuthApi` chỉ gồm provider được cho phép.

## 7. Giới hạn quyền bằng `scaffolder.requireScmUserCredentials`

Theo mặc định, một số built-in SCM actions có thể sử dụng backend integration credential nếu template không truyền user token. Nếu tổ chức muốn các thao tác SCM được thực hiện bằng quyền của chính người chạy template, có thể bật:

```yaml
scaffolder:
  requireScmUserCredentials: true
```

Khi bật, các built-in mutation actions được hỗ trợ của GitHub, GitLab, Bitbucket Cloud, Bitbucket Server và Azure DevOps từ chối request không có user-provided token. Các action đọc `fetch:plain`, `fetch:plain:file`, `fetch:template` và `fetch:template:file` cũng áp dụng yêu cầu này cho GitHub và GitLab.

Có một số giới hạn cần nhớ:

- Custom actions không tự động bị ràng buộc bởi cờ này; action tự viết phải tự thiết kế credential và authorization.
- SCM readers không nhận user token input không bị cờ này điều khiển.
- Cờ này không thay thế Backstage Permission Framework; nó chỉ thay đổi yêu cầu credential của các action được hỗ trợ.
- Với GitLab `publish:gitlab`, inputs `setUserAsOwner` và `ownerUsername` không dùng được cùng cờ này vì chúng cần privileged credential từ GitLab integration.

Đây là một kiểm soát hữu ích để tránh template vô tình publish bằng credential service account có quyền rộng. Trước khi bật trên production, hãy kiểm tra tất cả template hiện có để bổ sung `requestUserCredentials` và token input ở các action cần thiết.

## 8. Giới hạn repository bằng RepoUrlPicker

Ngoài việc xin credential, picker còn giúp giới hạn phạm vi repository mà người dùng có thể chọn:

```yaml
repoUrl:
  title: Repository location
  type: string
  ui:field: RepoUrlPicker
  ui:options:
    allowedHosts:
      - github.com
    allowedOrganizations:
      - acme
    allowedOwners:
      - platform-team
      - commerce-team
    allowedRepos:
      - service-template-output
    requestUserCredentials:
      secretsKey: USER_OAUTH_TOKEN
```

Các danh sách allowlist ở picker giúp form chỉ đưa ra các lựa chọn đã định trước. Tuy nhiên, đây không phải security boundary duy nhất: template có thể được gọi qua API, descriptor có thể bị chỉnh sửa hoặc custom action có thể xử lý input theo cách riêng. Backend action vẫn cần validate host, owner, project và quyền của credential trước khi thực hiện.

Đối với nhiều SCM provider, `allowedHosts` phải khớp host có trong `integrations` của `app-config.yaml`. Không cho phép `*` hoặc mọi host nếu template chỉ cần một organization cụ thể.

## 9. Thu thập API token thủ công bằng `ui:field: Secret`

Một số hệ thống ngoài chưa có `ScmAuthApi` hoặc OAuth provider tích hợp. Trong trường hợp đó, template có thể yêu cầu người dùng nhập token bằng field extension `Secret`:

```yaml
parameters:
  - title: Kết nối Registry
    description: Nhập token có quyền publish package vào registry thử nghiệm
    required:
      - registryToken
    properties:
      registryToken:
        title: Registry token
        type: string
        ui:field: Secret
        ui:help: Token chỉ được dùng cho bước publish package

steps:
  - id: publishPackage
    name: Publish package
    action: acme:registry:publish
    input:
      token: ${{ secrets.registryToken }}
      packageName: ${{ parameters.packageName }}
```

Mặc dù field được khai báo bên trong `spec.parameters`, giá trị của `ui:field: Secret` được truy cập qua `${{ secrets.registryToken }}`, không phải `${{ parameters.registryToken }}`. Built-in Secret field được thiết kế để bảo vệ giá trị nhạy cảm và không cung cấp giá trị đó qua các REST endpoint thông thường như parameter thường.

Không thay `ui:field: Secret` bằng một text/password input thông thường rồi cho rằng trình duyệt tự bảo vệ được token. Field Secret phải được xử lý qua secrets context và action input cần thiết.

## 10. Khai báo schema cho secrets khi tạo task qua API

Template có thể được chạy từ frontend hoặc được gọi bằng API. Nếu task được tạo theo cách lập trình, cần xác thực rằng các secret bắt buộc đã được cung cấp. Có thể khai báo `spec.secrets.schema`:

```yaml
apiVersion: scaffolder.backstage.io/v1beta3
kind: Template
metadata:
  name: publish-to-registry
  title: Publish package to registry
spec:
  owner: group:default/platform-team
  type: service
  secrets:
    schema:
      required:
        - NPM_TOKEN
      properties:
        NPM_TOKEN:
          type: string
          description: Token có quyền publish package vào registry
  parameters:
    - title: Package
      required:
        - packageName
      properties:
        packageName:
          type: string
  steps:
    - id: publish
      name: Publish package
      action: npm:publish
      input:
        packageName: ${{ parameters.packageName }}
        token: ${{ secrets.NPM_TOKEN }}
```

`spec.secrets.schema` mô tả cấu trúc và field bắt buộc của secrets được truyền khi tạo task qua API. Nếu thiếu secret bắt buộc, API trả lỗi validation (ví dụ HTTP 400) trước khi task thực thi.

`secrets.schema` khác `ui:field: Secret`: Secret field thu thập giá trị qua form; `secrets.schema` kiểm tra secrets được gửi cùng task creation request. Một template có thể cần cả hai cách tùy nguồn tạo task, nhưng không nên tạo hai kênh nhập cùng một credential nếu không có lý do rõ.

## 11. Viết custom action nhận secret an toàn

Custom action có thể nhận token qua input, nhưng phải coi nó là dữ liệu nhạy cảm trong toàn bộ handler. Ví dụ logic minh họa:

```ts
import { createTemplateAction } from '@backstage/plugin-scaffolder-node';

export const createRegistryPublishAction = () =>
  createTemplateAction({
    id: 'acme:registry:publish',
    description: 'Publish package tới registry nội bộ',
    schema: {
      input: {
        packageName: z => z.string().min(1),
        token: z => z.string().min(1),
      },
      output: {
        packageUrl: z => z.string().url(),
      },
    },
    async handler(ctx) {
      const { packageName, token } = ctx.input;

      const result = await registryClient.publish({
        packageName,
        authorization: `Bearer ${token}`,
      });

      ctx.output('packageUrl', result.url);
    },
  });
```

Ví dụ này minh họa cách nhận token và dùng nó để gọi client; trong code thực tế cần import schema helpers/client, validate registry URL và xử lý lỗi theo API của tổ chức. Không log `ctx.input`, `token`, Authorization header hoặc response có thể chứa credential. Output chỉ trả URL package không nhạy cảm.

Custom action nên:

- Chỉ khai báo input token nếu action thật sự cần credential.
- Validate token tồn tại và validate target host trước khi gửi request.
- Dùng HTTPS và thư viện HTTP có timeout.
- Không ghi token vào file workspace, artifact, output, task metadata hoặc Catalog entity.
- Không đưa token vào exception message; trả lỗi đã loại bỏ header/body nhạy cảm.
- Hỗ trợ cancellation/abort nếu request dài và có side effect.
- Có unit test xác nhận logger và error path không làm lộ token.

## 12. Phân quyền cho template, parameters, steps và actions

Secret handling không chỉ là giấu field. Backstage Permission Framework có các permission cho Scaffolder, gồm quyền tạo task, đọc task, đọc parameter, đọc step và thực thi action. Có thể dùng permission tags trong template để đánh dấu phần nhạy cảm.

Ví dụ gắn tag `sensitive` cho parameter và step:

```yaml
spec:
  parameters:
    - title: Thông tin cơ bản
      properties:
        serviceName:
          type: string

    - title: Thông tin nhạy cảm
      backstage:permissions:
        tags:
          - sensitive
      properties:
        registryToken:
          type: string
          ui:field: Secret

  steps:
    - id: publishPackage
      name: Publish package
      action: acme:registry:publish
      backstage:permissions:
        tags:
          - sensitive
      input:
        token: ${{ secrets.registryToken }}
```

Permission policy có thể kiểm soát các permission `scaffolder.template.parameter.read` (`templateParameterReadPermission`) và `scaffolder.template.step.read` (`templateStepReadPermission`) dựa trên tags; action có thể bị giới hạn bằng `scaffolder.action.execute` (`actionExecutePermission`) và các action conditions. Ngoài ra, `scaffolder.task.create`, `scaffolder.task.read` và `scaffolder.task.cancel` kiểm soát việc tạo, đọc log và hủy task.

Ví dụ policy cần quyết định ai được xem parameter/step gắn tag `sensitive`, ai được thực thi action `acme:registry:publish` và ai được tạo task. Không nên chỉ ẩn form field ở frontend: backend Permission Framework phải enforce quyết định cho request API tương ứng.

Permission tag chỉ là metadata cho policy; tự gắn `sensitive` không tự bảo vệ secret nếu policy không kiểm tra tag hoặc action không được kiểm soát.

## 13. Bật yêu cầu user credential và đánh giá tác động

Một cấu hình production có thể chọn buộc các built-in SCM actions dùng token do người đăng nhập cung cấp:

```yaml
scaffolder:
  requireScmUserCredentials: true
```

Trước khi bật, lập danh sách các template hiện có và phân loại:

| Workflow | Cần kiểm tra |
| --- | --- |
| Publish repository GitHub/GitLab/Bitbucket/Azure | Picker yêu cầu user credential và action nhận `token` |
| Tạo pull/merge request | Token có scope/permission tương ứng và action hỗ trợ user token |
| Fetch private GitHub/GitLab skeleton | Các fetch action được hỗ trợ nhận user credential theo yêu cầu cấu hình |
| Job nền do Platform Team sở hữu | Xác định có nên dùng service credential hay không; cờ chỉ áp dụng cho các action được hỗ trợ |
| Custom SCM action | Tự implement user/service credential policy và kiểm tra quyền |

Khi bật cờ, built-in SCM mutation actions được hỗ trợ từ chối request thiếu user token. Các fetch action `fetch:plain`, `fetch:plain:file`, `fetch:template`, `fetch:template:file` áp dụng yêu cầu này cho GitHub và GitLab. Custom actions và SCM readers không nhận user token input không bị cờ này tác động.

Đặc biệt, GitLab `publish:gitlab` không thể dùng `setUserAsOwner` hoặc `ownerUsername` cùng cờ này vì hai input đó cần privileged credential của GitLab integration. Nếu template đang dựa vào chúng, phải thiết kế lại ownership flow trước khi bật.

## 14. Vòng đời, lưu trữ và thu hồi secret

Secret nên tồn tại trong thời gian ngắn nhất cần thiết. Khi task kết thúc, không sao chép token sang kết quả hoặc nơi lưu trữ khác. Tổ chức cần xác định:

- **Nguồn cấp:** OAuth provider, secret manager hay người dùng nhập thủ công.
- **Scope:** repository/project/organization/action cụ thể.
- **TTL/expiry:** token sống bao lâu và có refresh hay không.
- **Rotation/revocation:** ai thu hồi token khi nhân sự rời nhóm hoặc credential bị lộ.
- **Task retention:** task parameters/logs được giữ bao lâu và ai có quyền đọc.
- **Task recovery:** nếu bật task recovery, secrets được giữ tới khi task ở trạng thái terminal (completed/failed); cần tính đến điều này khi thiết kế retention và storage.

Ví dụ bật task recovery:

```yaml
scaffolder:
  taskRecovery:
    enabled: true
```

Khi bật recovery, secret của task được giữ để task có thể tiếp tục sau khi worker/backend restart và chỉ được giải phóng khi task kết thúc ở trạng thái terminal. Vì vậy, hãy bảo đảm task storage/database được bảo vệ, quyền đọc task/log được giới hạn và không dùng recovery để kéo dài vòng đời credential ngoài nhu cầu.

Không giả định mọi loại token có cùng vòng đời. OAuth user token do provider quản lý; PAT/API key do tổ chức hoặc người dùng quản lý; backend credential có thể được cấp từ workload identity hoặc secret manager. Mỗi loại cần quy trình rotation/revoke riêng.

Khi task có thể được retry hoặc recover, action có thể chạy lại. Vì vậy, custom action tạo tài nguyên cần idempotent và không ghi credential ra workspace để “lưu lại cho lần chạy sau”.

## 15. Những lỗi bảo mật thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Đặt token trong parameter string thông thường | Giá trị có thể xuất hiện trong review/API response hoặc task metadata | Dùng `ui:field: Secret` hoặc `requestUserCredentials` |
| Truy cập Secret bằng `parameters.token` | Dùng sai context, có thể không có giá trị hoặc lộ cách xử lý không đúng | Dùng `${{ secrets.token }}` |
| Truyền token vào `fetch:template.values` | Token có thể được render vào source code/file commit | Chỉ truyền token vào action input cần nó |
| Ghi token bằng `ctx.output` | Secret trở thành step output và có thể xuất hiện trong task result | Output chỉ dữ liệu không nhạy cảm |
| Log toàn bộ `ctx.input` | Token có thể xuất hiện trong log backend | Log field không nhạy cảm, redact lỗi và request |
| Dùng backend PAT quyền admin cho mọi người | Hành động của user có thể chạy với quyền quá rộng của service | Dùng delegated token hoặc service identity tối thiểu theo nghiệp vụ |
| Yêu cầu scope rộng không cần thiết | Token có thể tạo workflow/repo hoặc truy cập nhiều tài nguyên ngoài mục đích | Chỉ yêu cầu scope cần thiết và giới hạn host/owner |
| Chỉ ẩn nút ở frontend | API trực tiếp vẫn có thể được gọi | Enforce Scaffolder permissions ở backend |
| Nghĩ `requireScmUserCredentials` áp dụng custom action | Custom action có thể tiếp tục dùng credential rộng | Tự implement policy và validate credential cho custom action |
| Đưa token vào URL hoặc Catalog annotation | Token dễ xuất hiện trong log, UI và index | Dùng Authorization header qua client bảo mật |
| Không có rotation/revoke | Token bị lộ vẫn dùng được lâu dài | TTL, secret manager, audit và quy trình revoke |

## 16. Quy trình thiết kế credential cho một template

Khi tạo một template mới, hãy đi theo trình tự:

1. Liệt kê từng action cần gọi hệ thống ngoài và xác định action có hỗ trợ user token không.
2. Chọn user delegated credential hay backend integration credential dựa trên trách nhiệm nghiệp vụ.
3. Nếu là SCM user token, cấu hình auth provider và `ScmAuthApi`; dùng `RepoUrlPicker` với `requestUserCredentials`.
4. Chỉ thêm `additionalScopes` thực sự cần; giới hạn host, organization, project và repository.
5. Nếu là API token nhập thủ công, dùng `ui:field: Secret` hoặc `spec.secrets.schema` khi tạo task qua API.
6. Truyền secret qua `${{ secrets.KEY }}` vào duy nhất action cần nó.
7. Bật `requireScmUserCredentials` nếu tổ chức muốn ngăn supported SCM actions fallback sang integration credential.
8. Thiết kế Permission Framework để giới hạn template, parameter, step, task và action.
9. Kiểm tra custom action không log, persist hoặc output credential.
10. Xác định TTL, task retention, task recovery, rotation và revoke.
11. Chạy positive/negative tests trong sandbox với user và token có scope khác nhau.

## 17. Bài thực hành

Tạo template publish một repository GitHub bằng quyền của người chạy:

1. Cấu hình GitHub auth provider và `ScmAuthApi` trong Backstage frontend.
2. Tạo form `RepoUrlPicker` với `allowedHosts: [github.com]`, giới hạn organization và `requestUserCredentials.secretsKey: USER_OAUTH_TOKEN`.
3. Chỉ xin scope bổ sung `workflow:write` nếu skeleton thực sự tạo GitHub Actions workflow.
4. Thêm step `publish:github` và truyền `token: ${{ secrets.USER_OAUTH_TOKEN }}`.
5. Thêm step `catalog:register` chỉ nhận `repoContentsUrl` từ output của publish.
6. Bật `scaffolder.requireScmUserCredentials: true` ở môi trường thử nghiệm và xác nhận action publish từ chối khi không có user token.
7. Tạo một custom action giả lập nhận API token qua `ui:field: Secret`; xác nhận template dùng `${{ secrets.registryToken }}`.
8. Kiểm tra log, task output và repository được tạo không chứa token.
9. Thử user token thiếu quyền ghi và xác nhận SCM provider từ chối thao tác.
10. Thử user không có permission chạy template/action và xác nhận Backstage từ chối trước khi thực thi.
11. Thu hồi token test hoặc đăng xuất/revoke OAuth grant theo quy trình provider.

Ghi nhận kết quả:

| Hạng mục | Kết quả cần xác nhận | Ghi nhận |
| --- | --- | --- |
| User credential | `RepoUrlPicker` xin token cho host đúng | ... |
| Scope | Chỉ có quyền cần cho publish | ... |
| Secret context | Token truy cập qua `${{ secrets.* }}` | ... |
| Action input | Token chỉ được truyền vào publish action | ... |
| SCM enforcement | `requireScmUserCredentials` từ chối request thiếu user token | ... |
| Permission | User không đủ quyền bị từ chối | ... |
| Secret exposure | Không xuất hiện trong log, output, workspace hoặc repository | ... |
| Revocation | Token test được thu hồi thành công | ... |

## 18. Checklist và tiêu chí hoàn thành

Trước khi đưa template có credential vào production, hãy xác nhận:

- [ ] Đã xác định rõ credential đại diện user, backend service hay secret do người dùng nhập.
- [ ] User SCM credential được xin qua `ScmAuthApi` và `requestUserCredentials` khi cần delegated access.
- [ ] `secretsKey` duy nhất, dễ hiểu và được tham chiếu bằng `${{ secrets.KEY }}`.
- [ ] `additionalScopes` chỉ gồm quyền bổ sung cần thiết; đã kiểm tra scope mặc định của picker và phiên bản Backstage.
- [ ] `allowedHosts`, organization/project/owner/repository giới hạn đúng phạm vi template.
- [ ] Action nhận token có schema input hỗ trợ và chỉ được truyền token khi cần.
- [ ] `scaffolder.requireScmUserCredentials` đã được đánh giá và kiểm thử nếu cần buộc user credential cho supported SCM actions.
- [ ] Đã xem xét các ngoại lệ như custom actions, SCM readers và GitLab owner inputs.
- [ ] API token thủ công dùng `ui:field: Secret`; secrets truyền qua API có `spec.secrets.schema` nếu cần validate.
- [ ] Permission policy giới hạn task, parameter, step và action; backend thực thi quyền.
- [ ] Custom action không log, output, persist hoặc ghi credential vào workspace/repository.
- [ ] Không truyền secret vào template values, Catalog metadata, link hoặc `spec.output`.
- [ ] Task retention/recovery và secret lifecycle được hiểu rõ; có rotation/revoke procedure.
- [ ] Đã test với token thiếu scope, user không có permission, task failure và task retry/recovery.
- [ ] Log, task details và repository output không chứa credential.

Người học hoàn thành chủ đề **Quy trình Scaffolder — Truyền secrets hoặc thông tin xác thực với quyền giới hạn** khi có thể chọn đúng nguồn credential, xin user token bằng `RepoUrlPicker`/`ScmAuthApi`, dùng `secrets` context, giới hạn scope và repository, bật chính sách yêu cầu user credentials khi phù hợp, và bảo vệ custom action cùng task lifecycle khỏi rò rỉ secret. Đây là nền tảng để **DEVOPS_BACKSTAGE** cung cấp Software Templates an toàn, tôn trọng quyền của developer và không trao credential vượt quá nhu cầu của từng workflow.

## Tài liệu tham khảo

- [Backstage — Writing Templates: Using Secrets](https://backstage.io/docs/features/software-templates/writing-templates/)
- [Backstage — UI Options Examples: RepoUrlPicker](https://backstage.io/docs/features/software-templates/ui-options-examples/)
- [Backstage — Software Template Configuration: Requiring SCM User Credentials](https://backstage.io/docs/features/software-templates/configuration/)
- [Backstage — Authorizing Scaffolder Tasks, Parameters, Steps, and Actions](https://backstage.io/docs/features/software-templates/authorizing-scaffolder-template-details/)
- [Backstage — ScmAuthApi](https://backstage.io/api/stable/interfaces/_backstage_integration-react.ScmAuthApi.html)
- [Backstage — Authentication](https://backstage.io/docs/auth/)
