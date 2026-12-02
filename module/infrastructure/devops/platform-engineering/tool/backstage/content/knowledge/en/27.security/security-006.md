# Cô lập quyền của Scaffolder với khả năng tạo repository hoặc tài nguyên

## 1. Mục tiêu bài học

Backstage Software Templates cho phép developer tạo repository, đăng ký Component vào Software Catalog, khởi tạo pipeline và triển khai hạ tầng từ một quy trình tự phục vụ. Scaffolder thực thi các action ở backend, nơi có thể được cấu hình credential của GitHub, GitLab, cloud provider hoặc Kubernetes. Vì vậy, một người dùng chỉ có quyền truy cập giao diện Developer Portal vẫn có thể kích hoạt thao tác có tác động lớn nếu policy và credential của Scaffolder được cấp quá rộng.

Bảo vệ Scaffolder cần kiểm soát nhiều lớp độc lập:

- Ai được phép tạo Scaffolder task.
- Ai được phép xem tham số, step và log của task.
- Ai được phép thực thi từng action cụ thể.
- Action được phép chạy với input và target nào.
- Credential của SCM/cloud/Kubernetes có thể thực hiện thao tác nào.
- Ai được phép đưa Template vào Catalog và thay đổi nội dung Template.
- Ai có thể xem, hủy hoặc retry task.
- Các thao tác tạo, sửa, xóa tài nguyên được ghi audit và có thể truy vết.

Bài học thuộc chương **Bảo mật** của module **DEVOPS_BACKSTAGE**. Module xây dựng cổng thông tin lập trình viên với Software Catalog, metadata sở hữu, Software Templates và TechDocs; các template giúp tạo service mới và tích hợp công cụ DevOps theo quy trình tự phục vụ. Sau bài này, bạn có thể:

- Mô tả ranh giới tin cậy của Scaffolder và các rủi ro khi action dùng credential có quyền cao.
- Bật và cấu hình Permission Framework cho Scaffolder.
- Phân biệt task permissions, action execution permissions và template parameter/step read permissions.
- Hạn chế người dùng tạo task, xem task, hủy task và retry task.
- Giới hạn action publish:github hoặc action tạo tài nguyên theo user, nhóm và input.
- Dùng RepoUrlPicker với allowedHosts, allowedOwners, allowedRepos.
- Dùng OAuth token của người chạy template thay cho integration token dùng chung khi phù hợp.
- Giới hạn nguồn Template được ingest vào Catalog.
- Tạo custom action kiểm tra allow-list cho project, namespace và môi trường.
- Áp dụng least privilege cho GitHub App, cloud role và Kubernetes service account.
- Kiểm thử policy, task, action và quyền ở hệ thống đích.
- Theo dõi audit events, task logs và các thao tác tạo/xóa tài nguyên.

## 2. Mô hình rủi ro của Scaffolder

### 2.1. Vì sao Scaffolder cần quyền riêng?

Scaffolder chạy template ở backend. Một template thường gồm các bước tải skeleton, render file, tạo repository, cấu hình branch protection, tạo pipeline, đăng ký entity hoặc triển khai tài nguyên. Những action này có thể sử dụng credential mà operator đã cấu hình trên backend.

Ví dụ, publish:github có thể dùng GitHub App hoặc integration token được cấp quyền trên cả một organization. Nếu mọi developer đều được chạy mọi template với credential đó, họ có thể tạo repository ở những vị trí mà tài khoản cá nhân không được phép tạo, hoặc kích hoạt các thao tác ngoài phạm vi công việc của mình.

Các tình huống rủi ro thường gặp:

- Người dùng bình thường chạy template tạo repository trong organization production.
- Template cho phép nhập project ID hoặc Kubernetes namespace tùy ý.
- Một step có action xóa repository hoặc xóa cloud resource nhưng không có policy giới hạn.
- Template lấy credential quyền cao từ integration cấu hình toàn cục.
- Người dùng có thể đưa Template YAML tùy ý vào Catalog và khiến backend chạy action do họ kiểm soát.
- Task logs hoặc output chứa token, secret hoặc thông tin triển khai.
- Người dùng xem hoặc hủy task của người khác.
- Template chạy lại step tạo tài nguyên sau khi retry, gây trùng hoặc tạo thêm tài nguyên.

### 2.2. Các lớp kiểm soát

| Lớp | Câu hỏi cần trả lời | Cơ chế |
| --- | --- | --- |
| Nguồn Template | Ai được phép định nghĩa code chạy trên backend? | Catalog locations, ingestion rules, review và ownership |
| Tạo task | Ai được phép bắt đầu template? | taskCreatePermission |
| Đọc tham số/step | Ai được phép xem nội dung hoặc step nhạy cảm? | templateParameterReadPermission, templateStepReadPermission và tags |
| Thực thi action | Ai được chạy action nào? | actionExecutePermission và action conditions |
| Input/target | Action được phép tác động lên repo/project/namespace nào? | Action conditions và server-side allow-list |
| Credential | Action có quyền gì ở hệ thống đích? | User OAuth, GitHub App, cloud IAM, Kubernetes RBAC |
| Task lifecycle | Ai được đọc, hủy hoặc retry task? | Task read/cancel/create permissions |
| Audit | Ai tạo, hủy, retry hoặc thực thi task? | Scaffolder audit events và log/trace |

Không lớp nào thay thế hoàn toàn lớp khác. Ví dụ, policy cho phép chạy publish:github không có nghĩa GitHub sẽ cho phép tạo repository; token gửi tới GitHub vẫn phải có quyền phù hợp. Ngược lại, một GitHub App có quyền tạo repository không có nghĩa mọi người dùng Backstage nên được phép sử dụng nó.

Luồng kiểm soát đi từ danh tính người dùng tới action, rồi mới tới credential và hệ thống đích:

```mermaid
flowchart TD
    U[Người dùng Backstage] --> T[taskCreatePermission]
    T --> S[Template từ nguồn tin cậy]
    S --> A[actionExecutePermission]
    A --> I[Kiểm tra input và target allow-list]
    I --> C[User OAuth hoặc service credential giới hạn quyền]
    C --> X[GitHub, Cloud hoặc Kubernetes]
    X --> L[Audit event và log]
```

### 2.3. Ranh giới tin cậy

Backstage xem người dùng nội bộ đã đăng nhập là người dùng có thể thao tác với dữ liệu và chức năng được cấp, nhưng không mặc định tin họ sẽ luôn bảo vệ tính bí mật và toàn vẹn dữ liệu. Operator chịu trách nhiệm bảo vệ cấu hình và secret; template author là người có thể đưa mã và action chạy trên backend.

Vì vậy:

- Template source phải được quản lý như code có khả năng kích hoạt thao tác backend.
- Template cần review trước khi được ingest vào Catalog.
- Plugin/action bên thứ ba phải được audit như dependency chạy trong backend.
- Credential dùng cho Scaffolder phải được giới hạn quyền.
- Không cho phép input người dùng điều khiển tùy ý URL, account, project, namespace hoặc thao tác xóa.
- Các hành động nhạy cảm phải được kiểm tra ở backend và hệ thống đích.

## 3. Bật Permission Framework

### 3.1. Kiểm tra backend có permission plugin và policy

Permission Framework nhận yêu cầu authorize từ plugin, chuyển yêu cầu đến policy của tổ chức và trả quyết định ALLOW, DENY hoặc CONDITIONAL. Plugin chịu trách nhiệm thực thi quyết định đó.

Trong New Backend System, backend cần permission plugin và một permission policy module. Ví dụ khởi tạo:

```ts
import { createBackend } from '@backstage/backend-defaults';

const backend = createBackend();

backend.add(import('@backstage/plugin-permission-backend'));
backend.add(
  import('@internal/backstage-plugin-permission-backend-module-custom'),
);

backend.add(import('@backstage/plugin-scaffolder-backend'));

backend.start();
```

Tên package permission policy module là ví dụ của package nội bộ được scaffold trong dự án. Hãy dùng đúng package do workspace tạo ra và xác nhận nó được thêm vào backend instance.

Backstage có thể đi kèm allow-all policy trong một số cấu hình khởi tạo. Khi dùng policy riêng, cần bỏ module allow-all để policy tùy chỉnh thực sự được áp dụng.

### 3.2. Bật permission trong cấu hình

Trong app-config.yaml:

```yaml
permission:
  enabled: true
```

Sau khi bật, xác minh request đến các plugin thực sự được gửi qua Permission Framework. Không chỉ kiểm tra frontend có ẩn button hay không; hãy thử gọi trực tiếp API tương ứng với một user không được phép.

### 3.3. Identity resolver và group membership

Policy có thể dựa vào user entity reference hoặc nhóm sở hữu của user. Để policy theo nhóm hoạt động đúng, sign-in resolver phải ánh xạ danh tính tới User entity trong Catalog và cung cấp membership claims cần thiết.

Ví dụ các nhóm dùng trong bài:

- group:default/platform-engineering: nhóm có quyền tạo task cho các template nền tảng.
- group:default/repository-creators: nhóm được phép tạo repository trong sandbox organization.
- group:default/platform-operators: nhóm được phép thực hiện thao tác vận hành có tác động cao.

Tên nhóm chỉ là ví dụ. Hãy dùng entity refs thực tế của tổ chức và bảo đảm dữ liệu User/Group được ingest từ nguồn đáng tin cậy.

### 3.4. Không để policy vô tình cho phép mọi thứ

Một policy có nhánh xử lý riêng cho Scaffolder vẫn cần quyết định rõ cho các permission còn lại. Nếu policy trả ALLOW cho mọi request không khớp, các permission mới được thêm trong tương lai có thể tự động được cho phép.

Có thể dùng policy hiện tại làm baseline, nhưng phải rà soát nhánh fallback và danh sách permission chưa xử lý. Với hệ thống yêu cầu deny-by-default, hãy trả DENY cho permission không được khai báo rõ và bổ sung các permission cần thiết của Catalog, TechDocs, Search, Auth và những plugin khác. Không sao chép một policy Scaffolder ngắn thành policy tổng của toàn Backstage mà không đánh giá tác động.

## 4. Phân biệt các Scaffolder permissions

### 4.1. Task create

taskCreatePermission kiểm soát việc tạo Scaffolder task. Đây là điểm kiểm soát đầu tiên khi người dùng bấm Create hoặc gọi endpoint tạo task trực tiếp.

Task creation permission không quyết định action nào bên trong task được phép chạy. Một người dùng được tạo task vẫn có thể bị từ chối một action cụ thể bởi actionExecutePermission.

### 4.2. Task read và task cancel

taskReadPermission kiểm soát quyền đọc task và dữ liệu liên quan như event/log. taskCancelPermission kiểm soát quyền hủy task đang chạy.

Có thể cho phép user đọc task do chính họ tạo, trong khi operator được đọc mọi task. Quyền đọc và quyền hủy là hai permission riêng. Không cấp quyền hủy chỉ vì user được phép xem log.

Trong các phiên bản Scaffolder hiện hành, task read/cancel được mô hình hóa như resource permissions với rule isTaskOwner. Các export và loại permission có thể thay đổi theo phiên bản plugin; hãy kiểm tra API của phiên bản Backstage đang cài.

### 4.3. Task retry

Retry có thể thực thi lại các bước và tạo side effect mới. Ở các phiên bản Scaffolder mới, retry yêu cầu taskReadPermission và taskCreatePermission; trước đây có phiên bản dùng task cancel trong flow retry. Khi nâng cấp, kiểm tra release notes và policy của đúng phiên bản.

Không cấp retry chỉ dựa vào quyền xem task. Với action tạo tài nguyên, hãy yêu cầu idempotency hoặc kiểm tra tài nguyên đã tồn tại trước khi thực thi lại.

### 4.4. Template parameter và step read

templateParameterReadPermission và templateStepReadPermission điều khiển người dùng có được xem parameter/step được đánh dấu hay không. Template có thể gắn tag vào một parameter hoặc step:

```yaml
parameters:
  - title: Thông tin cơ bản
    properties:
      name:
        title: Tên service
        type: string

  - title: Thông tin chỉ dành cho operator
    backstage:permissions:
      tags:
        - restricted
    properties:
      productionChangeReason:
        title: Lý do thay đổi production
        type: string

steps:
  - id: deployProduction
    name: Triển khai production
    action: deploy:production
    backstage:permissions:
      tags:
        - restricted
    input:
      serviceName: payments-api
```

Policy dùng scaffolderTemplateConditions.hasTag để quyết định ai được đọc phần mang tag restricted. Quyền read này bảo vệ việc hiển thị thông tin template. Nó không thay thế quyền thực thi action. Muốn ngăn một user chạy deploy:production, cần giới hạn action bằng actionExecutePermission.

### 4.5. Action execute

actionExecutePermission kiểm soát việc thực thi action. Đây là lớp quan trọng khi template có action tạo repository, xóa repository, tạo cloud resource hoặc triển khai workload.

Điều kiện có thể kiểm tra:

- Action ID, ví dụ publish:github hoặc github:repo:delete.
- Một thuộc tính trong input của action, ví dụ repoUrl, owner, projectId, namespace hoặc environment.
- Kết hợp nhiều điều kiện bằng allOf, anyOf và not.

Action permission được đánh giá ở backend. Người dùng không thể vượt qua policy chỉ bằng cách sửa form frontend hoặc gọi endpoint bằng một request tự tạo.

### 4.6. Inline template dry run

templateDryRunPermission kiểm soát ai được gửi inline template dry run. Direct dry-run request còn cần taskCreatePermission, và các action được chạy trong dry run vẫn cần actionExecutePermission.

Dry run không phải vùng tin cậy riêng để bỏ qua action permissions. Action có khả năng tạo side effect phải tự hỗ trợ dry-run an toàn hoặc không thực hiện thao tác thật khi chạy ở chế độ dry-run.

## 5. Giới hạn người được tạo, đọc và hủy task

### 5.1. Chỉ nhóm Platform Engineering được tạo task

Ví dụ policy fragment dùng UserInfoService để lấy ownershipEntityRefs của người dùng:

```ts
import { UserInfoService } from '@backstage/backend-plugin-api';
import {
  AuthorizeResult,
  isPermission,
} from '@backstage/plugin-permission-common';
import {
  PermissionPolicy,
  PolicyDecision,
  PolicyQuery,
  PolicyQueryUser,
} from '@backstage/plugin-permission-node';
import { taskCreatePermission } from '@backstage/plugin-scaffolder-common/alpha';

export class ScaffolderPolicy implements PermissionPolicy {
  constructor(private readonly userInfo: UserInfoService) {}

  async handle(
    request: PolicyQuery,
    user?: PolicyQueryUser,
  ): Promise<PolicyDecision> {
    if (isPermission(request.permission, taskCreatePermission)) {
      const ownershipRefs = user
        ? (await this.userInfo.getUserInfo(user.credentials)).ownershipEntityRefs
        : [];

      return {
        result: ownershipRefs.includes('group:default/platform-engineering')
          ? AuthorizeResult.ALLOW
          : AuthorizeResult.DENY,
      };
    }

    // Chuyển các permission khác cho policy tổng của tổ chức.
    return { result: AuthorizeResult.DENY };
  }
}
```

Đây là policy fragment minh họa nhánh taskCreatePermission. Khi đưa vào policy thật, phải tích hợp các permission khác mà tổ chức cần, ví dụ Catalog read, task read/cancel, TechDocs và permission của plugin nội bộ. Không dùng fallback DENY này như policy tổng nếu chưa bổ sung các permission hợp lệ.

### 5.2. Chỉ cho phép đọc task do chính mình tạo

taskReadPermission là resource permission. Có thể dùng rule isTaskOwner để Scaffolder backend lọc task theo createdBy:

```ts
import {
  createScaffolderTaskConditionalDecision,
  scaffolderTaskConditions,
} from '@backstage/plugin-scaffolder-backend/alpha';
import {
  taskReadPermission,
} from '@backstage/plugin-scaffolder-common/alpha';

if (isPermission(request.permission, taskReadPermission)) {
  return createScaffolderTaskConditionalDecision(
    request.permission,
    scaffolderTaskConditions.isTaskOwner({
      createdBy: user?.info.userEntityRef
        ? [user.info.userEntityRef]
        : [],
    }),
  );
}
```

Operator có thể được trả ALLOW trước nhánh điều kiện này để đọc mọi task. Khi policy trả conditional decision, plugin Scaffolder sẽ đánh giá điều kiện trên từng task thay vì policy tải tất cả task rồi lọc trong memory.

### 5.3. Chỉ cho phép hủy task của chính mình

Hủy task cũng cần rule owner riêng:

```ts
import {
  createScaffolderTaskConditionalDecision,
  scaffolderTaskConditions,
} from '@backstage/plugin-scaffolder-backend/alpha';
import {
  taskCancelPermission,
} from '@backstage/plugin-scaffolder-common/alpha';

if (isPermission(request.permission, taskCancelPermission)) {
  return createScaffolderTaskConditionalDecision(
    request.permission,
    scaffolderTaskConditions.isTaskOwner({
      createdBy: user?.info.userEntityRef
        ? [user.info.userEntityRef]
        : [],
    }),
  );
}
```

Có thể thêm nhánh operator được hủy task của mọi người. Hãy audit việc hủy vì task có thể đang tạo repository hoặc triển khai tài nguyên. Hủy task không đảm bảo tự động xóa side effect đã hoàn tất ở các step trước đó.

## 6. Giới hạn action tạo repository hoặc tài nguyên

### 6.1. Chặn action theo ID

Ví dụ, user không thuộc nhóm repository creators không được thực thi publish:github:

```ts
import { actionExecutePermission } from '@backstage/plugin-scaffolder-common/alpha';
import {
  createScaffolderActionConditionalDecision,
  scaffolderActionConditions,
} from '@backstage/plugin-scaffolder-backend/alpha';

if (isPermission(request.permission, actionExecutePermission)) {
  const ownershipRefs = user
    ? (await this.userInfo.getUserInfo(user.credentials)).ownershipEntityRefs
    : [];

  const canCreateRepository = ownershipRefs.includes(
    'group:default/repository-creators',
  );

  if (!canCreateRepository) {
    return createScaffolderActionConditionalDecision(
      request.permission,
      {
        not: scaffolderActionConditions.hasActionId({
          actionId: 'publish:github',
        }),
      },
    );
  }
}
```

Condition trên cho phép các action khác theo policy hiện có nhưng loại trừ publish:github đối với user không thuộc nhóm. Nếu tổ chức có nhiều action tạo/xóa tài nguyên, cần bổ sung từng action ID có rủi ro vào policy.

Action IDs của built-in modules có thể gồm publish:github, publish:gitlab, publish:bitbucket, action quản lý repository hoặc action do tổ chức tự viết. Hãy lấy danh sách action đã đăng ký từ trang /create/actions và audit từng action trước khi cấp quyền.

### 6.2. Giới hạn action theo input

Chỉ cho phép repository được tạo tại một target cụ thể. Ví dụ policy cho phép publish:github khi repoUrl bằng địa chỉ sandbox đã duyệt:

```ts
const allowedPublishCondition = {
  not: {
    allOf: [
      scaffolderActionConditions.hasActionId({
        actionId: 'publish:github',
      }),
      {
        not: scaffolderActionConditions.hasProperty({
          key: 'repoUrl',
          value: 'github.com?owner=platform-sandbox&repo=payments-api',
        }),
      },
    ],
  },
};

return createScaffolderActionConditionalDecision(
  request.permission,
  allowedPublishCondition,
);
```

Điều kiện này cho phép các action không phải publish:github; riêng publish:github chỉ được phép khi repoUrl khớp giá trị cụ thể. Đây là ví dụ exact match cho một repository. Nếu cần nhiều repository được phép, kết hợp nhiều condition theo anyOf hoặc tạo custom rule phù hợp với schema input của action.

Không nên giả định một chuỗi owner prefix là an toàn nếu policy chỉ so sánh giá trị chính xác. Nếu yêu cầu là cho phép mọi repository thuộc một organization, hãy tạo rule kiểm tra cấu trúc repoUrl sau khi parse và chuẩn hóa host/owner/repo, hoặc dùng custom action có server-side allow-list.

### 6.3. Giới hạn action xóa hoặc cập nhật tài nguyên

Action tạo và action xóa cần được phân loại riêng. Ví dụ:

| Action | Rủi ro | Kiểm soát đề xuất |
| --- | --- | --- |
| publish:github | Tạo repository | Chỉ nhóm được phép và target owner allow-list |
| github:repo:delete | Xóa repository | Operator hoặc approval riêng; giới hạn owner/repo |
| publish:gitlab | Tạo project | Giới hạn group/project namespace |
| deploy:development | Tạo deployment dev | Cho phép nhóm developer, namespace dev |
| deploy:production | Thay đổi production | Nhóm release/operator, kiểm tra change/approval |
| cloud:createResource | Tạo tài nguyên cloud | Project/account allow-list và IAM role giới hạn |
| cloud:deleteResource | Xóa tài nguyên cloud | Từ chối mặc định hoặc yêu cầu quy trình break-glass |

Đừng dùng một action tổng quát như resource:manage cho cả create, update và delete nếu mỗi thao tác có mức rủi ro khác nhau. Tách action ID theo năng lực cụ thể giúp policy dễ kiểm tra và audit.

### 6.4. Server-side allow-list trong custom action

Permission policy kiểm soát ai được gọi action. Custom action vẫn phải xác thực input trước khi gọi provider API:

- Parse và chuẩn hóa host, owner, repository hoặc resource ID.
- Kiểm tra target thuộc allow-list cấu hình ở backend.
- Không tin giá trị environment, project, account, subscription hoặc namespace do form gửi lên.
- Từ chối wildcard hoặc URL ngoài host được phép.
- Không cho phép input tùy ý chọn endpoint nội bộ.
- Phân biệt thao tác create/update/delete.
- Dùng idempotency key hoặc kiểm tra trạng thái trước khi retry.

Ví dụ, action triển khai Kubernetes chỉ chấp nhận namespace dev-* cho developer. Dù user sửa request thành namespace production, action phải từ chối ở backend trước khi gọi Kubernetes API.

## 7. Hạn chế quyền repository trong template

### 7.1. RepoUrlPicker giới hạn lựa chọn ở frontend

Template có thể dùng RepoUrlPicker để giúp người dùng chọn host, owner và repository được chấp nhận:

```yaml
parameters:
  - title: Chọn repository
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
          allowedOwners:
            - platform-sandbox
          allowedRepos:
            - payments-api
```

Các tùy chọn allowedHosts, allowedOwners và allowedRepos giúp form giới hạn lựa chọn và giảm lỗi nhập liệu. Chúng là cấu hình của field picker; không được dùng thay cho backend permission policy hoặc quyền GitHub.

### 7.2. Yêu cầu user OAuth token khi publish

Một cách giảm quyền của Scaffolder là dùng OAuth token của người chạy template thay cho integration token dùng chung có quyền cao. RepoUrlPicker có thể yêu cầu user credentials và đưa token vào template secrets:

```yaml
parameters:
  - title: Chọn repository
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
          allowedOwners:
            - platform-sandbox
          requestUserCredentials:
            secretsKey: USER_OAUTH_TOKEN
            additionalScopes:
              github:
                - workflow

steps:
  - id: publish
    name: Tạo repository
    action: publish:github
    input:
      repoUrl: github.com?owner=platform-sandbox&repo=payments-api
      description: Repository được tạo từ Developer Portal
      token: ${{ secrets.USER_OAUTH_TOKEN }}
```

Cách này yêu cầu auth provider và ScmAuthApi tương ứng được cấu hình. Token được lưu trong template secrets theo secretsKey và được truyền cho action qua input token.

Lợi ích là GitHub áp dụng quyền của chính người dùng đang đăng nhập. Nếu người dùng không có quyền tạo repository ở organization đích, action sẽ bị GitHub từ chối. Hãy yêu cầu scope bổ sung ở mức tối thiểu; ví dụ workflow chỉ cần khi template thực sự tạo hoặc cập nhật workflow.

### 7.3. Khi nào dùng integration credential?

Có trường hợp template cần tạo repository tự động cho user không có quyền trực tiếp hoặc tổ chức muốn repository được sở hữu bởi một GitHub App. Khi đó có thể dùng integration credential ở backend, nhưng phải:

- Dùng GitHub App hoặc credential chuyên biệt có quyền tối thiểu.
- Chỉ cấp quyền trên organization/repository cần thiết.
- Không dùng token admin cá nhân làm credential dùng chung.
- Giới hạn action bằng policy và target allow-list.
- Theo dõi audit log của GitHub App và Backstage.
- Tách credential cho sandbox và production.
- Luân chuyển secret và rà soát quyền định kỳ.

Một credential có quyền tạo repository trên toàn organization sẽ biến Scaffolder thành một dịch vụ có quyền tạo repository trên toàn organization. Hãy chọn phạm vi tích hợp theo nhu cầu thực tế của template.

### 7.4. Không truyền credential qua parameter thường

Không yêu cầu người dùng nhập token vào trường text của form. Dùng template secrets hoặc cơ chế credential provider phù hợp. Không ghi token vào file được render, output của step, task log hoặc Catalog entity annotation.

## 8. Hạn chế nguồn Template được đưa vào Catalog

### 8.1. Template là mã chạy ở backend

Template YAML chứa danh sách action và input được backend thực thi. Người có quyền thay đổi Template có thể thay đổi hành vi mà Scaffolder thực hiện. Vì vậy, quyền thêm/sửa Template cần được quản lý như quyền thay đổi code pipeline.

Các nguồn Template nên được kiểm soát:

- Repository template do Platform Engineering sở hữu.
- Branch được bảo vệ và yêu cầu review.
- CODEOWNERS hoặc quy trình approval cho thay đổi Template.
- Static Catalog location hoặc provider chỉ đọc nguồn đáng tin.
- Không cho người dùng tùy ý đăng ký Template từ repository cá nhân.
- Không cho phép nguồn public hoặc branch không review cung cấp action production.

### 8.2. Giới hạn Catalog entity kinds

Catalog mặc định chỉ cho phép một số kind như Component, API và Location. Nếu thêm Template vào danh sách toàn cục, mọi location có thể đủ điều kiện ingest Template theo rules đó. Hãy giữ Template chỉ ở location đáng tin.

Ví dụ cấu hình chỉ cho phép Template từ một URL được quản lý:

```yaml
catalog:
  rules:
    - allow:
        - Component
        - API
        - Location

  locations:
    - type: url
      target: https://github.com/acme/platform-templates/blob/main/templates/service/template.yaml
      rules:
        - allow:
            - Template
```

Khi khai báo catalog.rules, danh sách này thay thế default rules; hãy giữ lại các kind mà hệ thống cần. Location rule ở ví dụ chỉ cấp quyền ingest Template cho nguồn được chỉ định. Hãy kiểm tra cả các discovery provider và location được tạo qua API để bảo đảm không có đường ingest không tin cậy khác.

### 8.3. Giới hạn quyền thay đổi Catalog locations

Nếu tổ chức chỉ dùng nguồn Catalog được cấu hình tĩnh hoặc provider tin cậy, có thể cân nhắc catalog.readonly: true để tắt API đăng ký và xóa location. Cấu hình này có thể ảnh hưởng các plugin cần đăng ký entity/location qua Catalog API; kiểm tra luồng import và registration trước khi bật.

Không cho phép đăng ký User hoặc Group tùy ý nếu Catalog đang là nguồn dữ liệu tổ chức. Template source và User/Group source nên được kiểm soát riêng.

## 9. Tạo policy cho Scaffolder action và task

### 9.1. Ví dụ policy action theo group

Ví dụ sau cho thấy cách giới hạn publish:github cho nhóm repository creators và kiểm tra repoUrl. Đây là nhánh xử lý Scaffolder trong policy hiện có:

```ts
import { UserInfoService } from '@backstage/backend-plugin-api';
import {
  AuthorizeResult,
  isPermission,
} from '@backstage/plugin-permission-common';
import {
  PermissionPolicy,
  PolicyDecision,
  PolicyQuery,
  PolicyQueryUser,
} from '@backstage/plugin-permission-node';
import { actionExecutePermission } from '@backstage/plugin-scaffolder-common/alpha';
import {
  createScaffolderActionConditionalDecision,
  scaffolderActionConditions,
} from '@backstage/plugin-scaffolder-backend/alpha';

export class ScaffolderActionPolicy implements PermissionPolicy {
  constructor(private readonly userInfo: UserInfoService) {}

  async handle(
    request: PolicyQuery,
    user?: PolicyQueryUser,
  ): Promise<PolicyDecision> {
    if (isPermission(request.permission, actionExecutePermission)) {
      const ownershipRefs = user
        ? (await this.userInfo.getUserInfo(user.credentials)).ownershipEntityRefs
        : [];

      const canCreateRepository = ownershipRefs.includes(
        'group:default/repository-creators',
      );

      if (!canCreateRepository) {
        return createScaffolderActionConditionalDecision(
          request.permission,
          {
            not: scaffolderActionConditions.hasActionId({
              actionId: 'publish:github',
            }),
          },
        );
      }

      return createScaffolderActionConditionalDecision(
        request.permission,
        {
          not: {
            allOf: [
              scaffolderActionConditions.hasActionId({
                actionId: 'publish:github',
              }),
              {
                not: scaffolderActionConditions.hasProperty({
                  key: 'repoUrl',
                  value: 'github.com?owner=platform-sandbox&repo=payments-api',
                }),
              },
            ],
          },
        },
      );
    }

    // Các permission khác do policy tổng của tổ chức xử lý.
    return { result: AuthorizeResult.DENY };
  }
}
```

Policy trên là ví dụ tập trung vào action execution. Trong dự án thật, cần tích hợp nhánh này vào policy tổng và giữ quyết định rõ cho taskCreatePermission, taskReadPermission, taskCancelPermission, các plugin khác và mọi permission được bật. Fallback DENY trong ví dụ không thay thế một policy tổng đã cấu hình đầy đủ.

### 9.2. Điều kiện action có thể kiểm tra input

scaffolderActionConditions có thể kết hợp hasActionId với hasProperty. Ví dụ, một user chỉ được publish repository cụ thể. Với nhiều target được phép, có thể kết hợp các điều kiện chính xác bằng anyOf.

Không nên giả định một chuỗi owner prefix là an toàn nếu policy chỉ so sánh giá trị chính xác. Nếu yêu cầu là cho phép mọi repository thuộc một organization, hãy tạo rule kiểm tra cấu trúc repoUrl sau khi parse và chuẩn hóa host/owner/repo, hoặc dùng custom action có server-side allow-list.

### 9.3. Policy cho task read/cancel

Ví dụ user chỉ đọc và hủy task do chính mình tạo:

```ts
import {
  taskReadPermission,
  taskCancelPermission,
} from '@backstage/plugin-scaffolder-common/alpha';
import {
  createScaffolderTaskConditionalDecision,
  scaffolderTaskConditions,
} from '@backstage/plugin-scaffolder-backend/alpha';

if (
  isPermission(request.permission, taskReadPermission) ||
  isPermission(request.permission, taskCancelPermission)
) {
  return createScaffolderTaskConditionalDecision(
    request.permission,
    scaffolderTaskConditions.isTaskOwner({
      createdBy: user?.info.userEntityRef
        ? [user.info.userEntityRef]
        : [],
    }),
  );
}
```

Operator có thể được xử lý bằng nhánh ALLOW riêng trước điều kiện owner. Không gộp task read và cancel thành một permission tự định nghĩa; dùng permission mà Scaffolder cung cấp để plugin thực thi đúng endpoint.

### 9.4. Policy cho template parameter/step tags

Ví dụ ẩn parameter và step có tag restricted đối với user không thuộc nhóm operator:

```ts
import {
  templateParameterReadPermission,
  templateStepReadPermission,
} from '@backstage/plugin-scaffolder-common/alpha';
import {
  createScaffolderTemplateConditionalDecision,
  scaffolderTemplateConditions,
} from '@backstage/plugin-scaffolder-backend/alpha';

if (
  isPermission(request.permission, templateParameterReadPermission) ||
  isPermission(request.permission, templateStepReadPermission)
) {
  const ownershipRefs = user
    ? (await this.userInfo.getUserInfo(user.credentials)).ownershipEntityRefs
    : [];

  const isOperator = ownershipRefs.includes(
    'group:default/platform-operators',
  );

  if (!isOperator) {
    return createScaffolderTemplateConditionalDecision(
      request.permission,
      {
        not: scaffolderTemplateConditions.hasTag({
          tag: 'restricted',
        }),
      },
    );
  }
}
```

Đoạn này giới hạn khả năng đọc nội dung có tag. Vẫn phải có action permission riêng để ngăn step thực thi và backend action phải kiểm tra quyền ở hệ thống đích.

## 10. Bảo vệ cloud, Kubernetes và tài nguyên khác

### 10.1. Cloud resources

Nếu template tạo cloud resource, không dùng credential có quyền Owner/Administrator trên toàn subscription hoặc organization. Tạo role/service account riêng cho Scaffolder theo từng môi trường:

- Development: chỉ tạo tài nguyên trong development project/account.
- Staging: chỉ triển khai vào staging project/account.
- Production: action riêng, role riêng, policy riêng và approval theo quy trình release.
- Delete: action riêng với quyền hẹp hơn nữa, có audit và cơ chế xác nhận.

Không cho người dùng nhập tùy ý subscriptionId, projectId, accountId, region hoặc endpoint. Backend action phải kiểm tra allow-list và credential phải bị giới hạn ở cloud IAM.

### 10.2. Kubernetes

Với action deploy Kubernetes:

- Dùng service account riêng cho Scaffolder.
- RBAC giới hạn namespace và verbs cần thiết.
- Không cấp cluster-admin chỉ để triển khai workload thông thường.
- Tách action deploy development và production.
- Kiểm tra namespace, resource kind, name và manifest ở backend.
- Giới hạn image registry và nguồn manifest.
- Không cho template tùy ý tạo ClusterRole, RoleBinding hoặc Secret có quyền cao.
- Theo dõi audit log của Kubernetes API server.

Một policy cho phép action deploy:kubernetes không giới hạn namespace. Action cần xác thực namespace ở backend và Kubernetes RBAC cần từ chối thao tác ngoài phạm vi service account.

### 10.3. Tài nguyên nội bộ

Nếu custom action tạo tài nguyên trong hệ thống nội bộ, hãy xác định contract rõ:

- Resource owner là user, group hay service.
- Người chạy template có quyền tạo resource đó không.
- Resource được tạo trong project/environment nào.
- Có cần approval hoặc change ticket không.
- Cách rollback hoặc cleanup khi task thất bại.
- Cách xử lý retry để không tạo duplicate resource.
- Ai được phép xóa hoặc cập nhật sau khi tạo.

## 11. Quản lý secret, log và task output

### 11.1. Giữ secret trong template secrets

Token lấy từ RepoUrlPicker hoặc credential provider nên được truyền qua secrets.NAME. Không đưa secret vào parameter thường, template output hoặc file source code.

### 11.2. Không ghi token vào log

Custom action không được log toàn bộ input nếu input có token. Tránh serialize nguyên object ctx.input vào log. Chỉ log các trường đã được làm sạch như action ID, target host, owner, repo name và request ID.

### 11.3. Không xuất secret vào Catalog

Không ghi token, private key, cloud credential, connection string hoặc thông tin đăng nhập vào catalog-info.yaml, entity annotation hay metadata. Catalog metadata thường được hiển thị rộng trong portal và có thể được index bởi Search.

### 11.4. Giới hạn task log

Task log có thể chứa output từ action, lệnh shell hoặc hệ thống ngoài. Giới hạn quyền đọc task theo owner, operator hoặc nhóm support. Không coi task log là nơi lưu trữ secret hoặc bằng chứng duy nhất của thao tác production.

## 12. Audit và giám sát

### 12.1. Scaffolder audit events

Scaffolder backend phát audit events cho các thao tác:

| Nhóm | Event/actionType | Ý nghĩa |
| --- | --- | --- |
| Template | template-parameter-schema | Đọc parameter schema |
| Action | action-fetch | Liệt kê action được cài |
| Task | create | Tạo task |
| Task | list, get | Đọc danh sách hoặc chi tiết task |
| Task | cancel | Hủy task |
| Task | retry | Retry task |
| Task | stream, events | Đọc task logs/events |
| Task | dry-run | Chạy template dry run |
| Task | execute | Bắt đầu/kết thúc thực thi task thật |

Dùng audit event để trả lời: ai tạo task, task nào chạy action nào, task có bị hủy hoặc retry không và thời điểm thực thi. Kết hợp với audit log của GitHub/cloud/Kubernetes để xác định tài nguyên thực tế đã được tạo hoặc thay đổi.

### 12.2. Log và metric cần theo dõi

Theo dõi:

- Tỷ lệ task thành công/thất bại theo template.
- Action bị từ chối bởi permission policy.
- Số task đang chạy và thời gian chạy.
- Số lần retry/cancel.
- Số lần action tạo repository hoặc resource.
- Các target owner/project/namespace được sử dụng.
- Credential provider hoặc integration bị từ chối.
- Task chạy action production ngoài khung giờ hoặc quy trình thông thường.

Không ghi access token hoặc nội dung secret vào metric label, log field hay audit metadata.

## 13. Kiểm thử policy và action

### 13.1. Ma trận kiểm thử

| Người dùng | Task create | publish:github | Task read | Task cancel |
| --- | --- | --- | --- | --- |
| Developer thông thường | Theo policy tổ chức | Deny hoặc chỉ sandbox | Task của mình | Task của mình |
| Repository creator | Allow | Allow target sandbox được duyệt | Task của mình | Task của mình |
| Platform operator | Allow | Theo policy operator | Tất cả task nếu được cấp | Theo policy operator |
| User chưa đăng nhập | Deny | Deny | Deny | Deny |

Kiểm tra cả request từ frontend lẫn gọi trực tiếp backend API. Test một user có membership group hợp lệ và một user không có membership; test cả trường hợp user entity không tìm thấy hoặc ownership claims rỗng.

### 13.2. Test action conditions

Với action permission, xác minh:

- Action ID không được phép bị từ chối.
- Action ID được phép chạy đúng.
- repoUrl đúng allow-list được chấp nhận.
- repoUrl sai owner hoặc host bị từ chối.
- Input projectId, namespace, environment ngoài allow-list bị từ chối.
- Thay đổi input qua request trực tiếp không vượt policy.
- Action delete không được phép dù action create được phép.

### 13.3. Test credential của hệ thống đích

Không chỉ mock policy. Dùng test credential hoặc sandbox organization/project:

- GitHub token không có quyền tạo repo phải bị GitHub từ chối.
- User OAuth token chỉ tạo được repo trong phạm vi quyền của user.
- GitHub App không có quyền delete phải không xóa được repo.
- Kubernetes service account không có quyền ở namespace production phải nhận Forbidden.
- Cloud role không có quyền ở project khác phải bị IAM từ chối.

### 13.4. Test task và dry run

Kiểm tra:

- User không được tạo task bị từ chối ở endpoint task create.
- User không được chạy inline dry run bị từ chối bởi templateDryRunPermission.
- Dry run không bypass actionExecutePermission.
- User không đọc được task của người khác.
- User không hủy được task của người khác.
- Retry yêu cầu permission theo phiên bản Scaffolder đang dùng.
- Task log không lộ token hoặc secret.

## 14. Bài thực hành: giới hạn tạo repository cho Platform Sandbox

### Bối cảnh

Nhóm Platform Engineering cung cấp template tạo service mới. Developer có thể nhập tên service và owner, sau đó Scaffolder tạo repository GitHub, đăng ký entity vào Catalog và tạo pipeline. GitHub App hiện có quyền trên nhiều organization, gồm cả production.

Mục tiêu là cho phép nhóm repository-creators tạo repository trong platform-sandbox, trong khi developer khác có thể chạy các template không tạo repository và mọi người chỉ xem/hủy task theo quyền của mình.

### Các bước thực hiện

1. Kiểm tra Scaffolder backend và permission plugin đã được cài.
2. Bật permission.enabled.
3. Thay allow-all policy bằng custom permission policy của tổ chức.
4. Xác minh sign-in resolver ánh xạ user vào Catalog và group membership.
5. Tạo hoặc xác minh nhóm platform-engineering, repository-creators và platform-operators từ nguồn tổ chức đáng tin cậy.
6. Giới hạn nguồn Template trong Catalog bằng static location hoặc provider đã review.
7. Không cho phép người dùng tùy ý ingest Template từ repository cá nhân.
8. Tạo template service với RepoUrlPicker.
9. Đặt allowedHosts: [github.com] và allowedOwners: [platform-sandbox].
10. Cấu hình requestUserCredentials để nhận OAuth token của người dùng nếu mô hình SCM hỗ trợ.
11. Truyền token qua template secrets vào publish:github.
12. Cấu hình taskCreatePermission cho nhóm Platform Engineering.
13. Cấu hình actionExecutePermission để chỉ repository-creators được chạy publish:github.
14. Hạn chế repoUrl tới target được phép bằng action conditions hoặc custom server-side validation.
15. Cấu hình task read/cancel để user chỉ truy cập task của mình, operator có quyền rộng hơn theo nhu cầu.
16. Thêm tag restricted cho parameter/step cần giới hạn đọc.
17. Tạo policy cho templateParameterReadPermission và templateStepReadPermission.
18. Kiểm tra task dry run vẫn áp dụng action permissions.
19. Thử chạy template bằng user thường, repository creator và operator.
20. Thử sửa request body trực tiếp để đổi owner hoặc repository; xác minh backend policy từ chối.
21. Thử dùng token không có quyền ở GitHub để xác minh SCM từ chối.
22. Kiểm tra task log, audit event và GitHub audit log.
23. Kiểm tra một template có action delete; xác minh chỉ nhóm được phê duyệt mới thực hiện được.
24. Viết test policy cho allow/deny và test integration với sandbox repository.
25. Ghi lại quyền GitHub App, user OAuth scopes, permission matrix và quy trình review template.

### Tiêu chí hoàn thành

- Permission Framework được bật và policy thực sự được áp dụng.
- Chỉ nhóm được chỉ định có thể tạo task nhạy cảm.
- publish:github bị giới hạn theo group và target.
- RepoUrlPicker giúp người dùng chọn host/owner/repo hợp lệ.
- Backend action/policy kiểm tra input độc lập với frontend.
- GitHub token có quyền tối thiểu hoặc là user OAuth token phù hợp.
- Template chỉ được ingest từ nguồn đáng tin.
- Task read/cancel/retry có policy riêng.
- Dry run không bypass action authorization.
- Cloud/Kubernetes action có allow-list và IAM/RBAC riêng.
- Secret không xuất hiện trong task log, output hoặc Catalog metadata.
- Audit events có thể truy vết task và thao tác resource.
- Unit/integration tests bao phủ cả allow và deny.
- Có quy trình review, rollback và xử lý task thất bại.

### Câu hỏi tự kiểm tra

1. Vì sao người dùng đăng nhập Backstage không nên mặc định được chạy mọi Scaffolder action?
2. taskCreatePermission khác actionExecutePermission như thế nào?
3. Vì sao templateStepReadPermission không thay thế action execution permission?
4. taskReadPermission và taskCancelPermission có thể có policy khác nhau như thế nào?
5. Vì sao dry run vẫn phải áp dụng action permissions?
6. RepoUrlPicker.allowedOwners có đủ để bảo vệ repository không?
7. Khi nào nên dùng user OAuth token thay integration credential?
8. Vì sao GitHub App token cần least privilege?
9. Làm thế nào để hạn chế Template source được ingest vào Catalog?
10. Vì sao action custom phải kiểm tra project/namespace ở backend?
11. Vì sao quyền tạo resource và quyền xóa resource cần tách riêng?
12. Audit events nào giúp truy vết task creation, retry và execution?
13. Vì sao task log không nên chứa credential?
14. Làm thế nào để test policy khi người dùng sửa request body trực tiếp?

## 15. Nguyên tắc cô lập quyền của Scaffolder

- Bật Permission Framework và thay allow-all policy bằng policy được kiểm soát.
- Xác định rõ task create, task read, task cancel, task retry và action execution permissions.
- Dùng actionExecutePermission để giới hạn action theo ID và input.
- Dùng parameter/step tags để giới hạn việc đọc thông tin nhạy cảm.
- Không xem UI filter hoặc RepoUrlPicker là ranh giới bảo mật.
- Chỉ ingest Template từ nguồn được review và tin cậy.
- Dùng user OAuth token khi cần áp dụng quyền thật của người tạo repository.
- Nếu dùng integration credential, giới hạn organization/repository và scope.
- Tách action create, update, delete và production deployment.
- Kiểm tra project, account, namespace và environment ở backend action.
- Dùng cloud IAM và Kubernetes RBAC để giới hạn quyền thực tế.
- Giữ secret trong template secrets và secret manager; không log hoặc ghi vào Catalog.
- Giới hạn task log, task cancellation và retry theo owner/role.
- Ghi audit events và đối chiếu với audit log của hệ thống đích.
- Kiểm thử cả permission policy, action input và credential của hệ thống đích.

## Tài liệu tham khảo

- [Backstage — Authorizing Scaffolder Tasks, Parameters, Steps, and Actions](https://backstage.io/docs/features/software-templates/authorizing-scaffolder-template-details/): task, action, parameter và step permissions.
- [Backstage — Threat Model](https://backstage.io/docs/next/overview/threat-model/): rủi ro Scaffolder có quyền cao, Template ingestion và delegated user credentials.
- [Backstage — Permission Framework Getting Started](https://backstage.io/docs/permissions/getting-started/): bật permission và cài custom policy.
- [Backstage — Writing a Permission Policy](https://backstage.io/docs/permissions/writing-a-policy/): policy, user ownership refs và conditional decisions.
- [Backstage — Permission Concepts](https://backstage.io/docs/permissions/concepts/): permission, policy, resource, rule và enforcement.
- [Backstage — Writing Templates](https://backstage.io/docs/next/features/software-templates/writing-templates/): RepoUrlPicker, allowed hosts/owners và user OAuth token.
- [Backstage — Adding Templates](https://backstage.io/docs/features/software-templates/adding-templates/): đưa Template vào Software Catalog.
- [Backstage — Catalog Configuration](https://backstage.io/docs/features/software-catalog/configuration/): Catalog rules, static locations và readonly mode.
- [Backstage — Builtin Scaffolder Actions](https://backstage.io/docs/features/software-templates/builtin-actions/): action modules và publish actions.
- [Backstage — Scaffolder Audit Events](https://backstage.io/docs/features/software-templates/audit-events/): task, action và execution audit events.
- [Backstage — Software Templates API](https://backstage.io/docs/features/software-templates/api/scaffolder/): task API và Bearer authentication.
