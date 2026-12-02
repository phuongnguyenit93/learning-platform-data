# Kiểm soát quyền chạy template, action và truy cập task

## 1. Mục tiêu bài học

Software Templates của Backstage giúp lập trình viên tạo service, repository và cấu hình ban đầu theo quy trình tự phục vụ. Một lần chạy template có thể tạo repository, ghi metadata vào Software Catalog, gọi API của Git provider, tạo tài nguyên cloud hoặc khởi chạy bước triển khai. Task còn lưu trạng thái, sự kiện và log của quá trình thực thi. Vì vậy, portal cần kiểm soát rõ **ai được chạy template, action nào được phép thực thi và ai được xem hoặc hủy task**.

Backstage cung cấp Permission Framework để các plugin khai báo quyền, backend gửi yêu cầu phân quyền và permission policy quyết định cho phép hay từ chối. Scaffolder tích hợp framework này với các permission dành riêng cho task, action, parameter và step.

Bài học thuộc chương **Phân quyền** của module **DEVOPS_BACKSTAGE**. Sau bài này, bạn có thể:

- Phân biệt authentication, authorization, permission, policy và enforcement.
- Bật Permission Framework và đăng ký permission policy.
- Kiểm soát quyền tạo task, đọc task/log và hủy task.
- Hạn chế action cụ thể hoặc input của action trong Software Template.
- Gắn permission tags cho parameter và step.
- Dùng conditional decision để giới hạn task theo người tạo hoặc thuộc tính resource.
- Kiểm tra quyền ở frontend và backend, đồng thời thiết kế kiểm thử cho các tình huống được phép/từ chối.

## 2. Vì sao phải kiểm soát template, action và task?

### 2.1. Một lần chạy template có thể tạo ra thay đổi thật

Một template có thể thực hiện nhiều bước:

- Lấy skeleton source code và render file.
- Tạo repository trên GitHub/GitLab.
- Ghi file cấu hình và catalog-info.yaml.
- Đăng ký Component vào Software Catalog.
- Tạo secret, cloud resource hoặc pipeline.
- Gọi action nội bộ để triển khai môi trường.

Nếu mọi người đều có thể chạy mọi template và mọi action, người dùng có thể tạo tài nguyên ngoài quy trình, ghi vào repository không thuộc phạm vi hoặc kích hoạt bước triển khai nhạy cảm.

### 2.2. Task có thể chứa thông tin cần giới hạn

Scaffolder tạo một task cho mỗi lần thực thi template. Task lưu trạng thái, kết quả từng step, sự kiện và log. Một số log có thể chứa đường dẫn repository, tên môi trường, thông tin lỗi hoặc dữ liệu đầu vào. Do đó, quyền chạy template và quyền đọc task cần được thiết kế riêng.

Ví dụ:

| Nhu cầu | Permission cần kiểm soát |
| --- | --- |
| Ai được khởi chạy template | `scaffolder.task.create` |
| Ai được xem task và log | `scaffolder.task.read` |
| Ai được hủy task đang chạy | `scaffolder.task.cancel` |
| Ai được chạy một action cụ thể | `scaffolder.action.execute` |
| Ai được xem parameter/step được gắn nhãn | `scaffolder.template.parameter.read`, `scaffolder.template.step.read` |
| Ai được gửi inline template dry run | Permission `templateDryRunPermission` tương ứng |

Tên permission và export cụ thể phụ thuộc phiên bản package. Các ví dụ ở bài sử dụng permission exports hiện hành từ Scaffolder common, trong đó một số API nằm dưới `/alpha`.

### 2.3. Mô hình quyết định và thực thi

```mermaid
flowchart TD
    U["Người dùng đăng nhập"]
    UI["Scaffolder UI / API request"]
    P["Permission Framework"]
    POL["Permission Policy"]
    D{"Decision"}
    PL["Scaffolder backend<br/>enforce permission"]
    AL["Thực hiện task/action"]
    DN["Từ chối request"]

    U --> UI --> P --> POL --> D
    D -->|"ALLOW / CONDITIONAL đạt"| PL
    D -->|"DENY / điều kiện không đạt"| DN
    PL --> AL
```

Policy đưa ra quyết định; plugin/backend chịu trách nhiệm áp dụng quyết định đó. Giao diện có thể ẩn hoặc vô hiệu hóa nút khi người dùng không có quyền, nhưng request trực tiếp tới backend vẫn phải được kiểm tra. Ẩn nút trên frontend không thay thế enforcement.

## 3. Các thành phần của Permission Framework

### 3.1. Permission

Permission đại diện cho một hành động hoặc quyền truy cập mà plugin muốn bảo vệ. Ví dụ, Scaffolder định nghĩa quyền tạo task, đọc task, hủy task và thực thi action. Plugin khác cũng có thể khai báo quyền riêng cho dữ liệu hoặc thao tác của mình.

Permission thường có tên duy nhất và có thể mang thuộc tính mô tả resource/action. Plugin cần yêu cầu permission ở backend và thực thi kết quả trả về.

### 3.2. Permission policy

Permission policy là hàm trung tâm nhận request cùng thông tin người dùng, sau đó trả về một trong các quyết định:

| Decision | Ý nghĩa |
| --- | --- |
| `ALLOW` | Cho phép request |
| `DENY` | Từ chối request |
| `CONDITIONAL` | Cho phép nếu resource thỏa các điều kiện được mô tả |

Policy có thể triển khai RBAC (dựa trên vai trò/nhóm), ABAC (dựa trên thuộc tính), quy tắc tùy chỉnh hoặc tích hợp với hệ thống authorization bên ngoài. Backstage không buộc tổ chức phải dùng một mô hình phân quyền duy nhất.

### 3.3. Resource, rule và conditional decision

Một số permission áp dụng cho một resource cụ thể. Ví dụ, người dùng có thể đọc task của chính mình nhưng không được đọc task của người khác. Policy chưa biết dữ liệu task cụ thể khi nhận request, vì vậy nó trả về conditional decision chứa rule như `isTaskOwner`.

Plugin sở hữu resource sẽ đánh giá điều kiện trên từng task. Cách này cho phép backend lọc task list hoặc kiểm tra một task cụ thể mà không cần policy tự tải toàn bộ dữ liệu về để lọc.

### 3.4. Authentication và identity resolver là tiền đề

Permission policy cần biết người dùng là ai và, khi cần, họ thuộc Group nào. Vì vậy, Backstage phải có authentication và identity resolver phù hợp để cung cấp `userEntityRef` cùng thông tin membership/ownership. Nếu resolver không đưa group membership vào identity claims, policy dựa trên Group có thể không hoạt động như dự kiến.

### 3.5. Bật Permission Framework

Cấu hình bật framework trong app-config.yaml:

```yaml
permission:
  enabled: true
```

Backend cần đăng ký permission backend và policy module. Với backend system hiện hành, cấu trúc khái quát có thể giống:

```ts
backend.add(import('@backstage/plugin-permission-backend'));
backend.add(
  import('@internal/backstage-plugin-permission-backend-module-custom'),
);
```

Tên package nội bộ và cách scaffold module phụ thuộc cấu trúc workspace. Có thể tạo policy module bằng lệnh scaffold mà tài liệu Backstage hướng dẫn, sau đó đăng ký module vào backend.

Một số bản cài đặt mới có module allow-all policy để khởi đầu. Khi triển khai policy thực tế, phải bảo đảm policy allow-all mặc định không còn đứng trước hoặc thay thế policy kiểm soát. Nếu policy trả ALLOW cho mọi request, bật Permission Framework nhưng không có quy tắc giới hạn vẫn không bảo vệ được thao tác.

## 4. Kiểm soát tạo, đọc và hủy task

### 4.1. Ba quyền độc lập

Scaffolder cung cấp các permission quan trọng:

- `taskCreatePermission`: cho phép tạo task mới, thường là kết quả của việc chạy Software Template.
- `taskReadPermission`: cho phép xem task, sự kiện và log liên quan.
- `taskCancelPermission`: cho phép hủy task đang chạy.

Không nên gộp ba quyền này thành một quyền “dùng Scaffolder”. Ví dụ, người dùng có thể được tạo và đọc task của mình nhưng không được hủy task production; một nhóm platform có thể được xem mọi task để hỗ trợ vận hành.

### 4.2. Ví dụ chính sách theo người tạo task

Giả sử tổ chức có hai người dùng:

- `alice` là platform administrator: được tạo task, đọc mọi task và hủy mọi task.
- `bob` là developer: được tạo task, chỉ đọc task do mình tạo và chỉ hủy task do mình tạo.
- Người dùng khác không được tạo hoặc hủy task; chính sách mẫu này cũng giới hạn việc đọc theo người tạo.

Ví dụ policy rút gọn:

```ts
import {
  taskCancelPermission,
  taskCreatePermission,
  taskReadPermission,
} from '@backstage/plugin-scaffolder-common/alpha';

import {
  AuthorizeResult,
  isPermission,
} from '@backstage/plugin-permission-common';

import type {
  PermissionPolicy,
  PolicyDecision,
  PolicyQuery,
  PolicyQueryUser,
} from '@backstage/plugin-permission-node';

import {
  createScaffolderTaskConditionalDecision,
  scaffolderTaskConditions,
} from '@backstage/plugin-scaffolder-backend/alpha';

export class ScaffolderPolicy implements PermissionPolicy {
  async handle(
    request: PolicyQuery,
    user?: PolicyQueryUser,
  ): Promise<PolicyDecision> {
    const userRef = user?.info.userEntityRef;

    if (isPermission(request.permission, taskCreatePermission)) {
      const allowed = [
        'user:default/alice',
        'user:default/bob',
      ].includes(userRef ?? '');

      return {
        result: allowed ? AuthorizeResult.ALLOW : AuthorizeResult.DENY,
      };
    }

    if (isPermission(request.permission, taskReadPermission)) {
      if (userRef === 'user:default/alice') {
        return { result: AuthorizeResult.ALLOW };
      }

      return createScaffolderTaskConditionalDecision(
        request.permission,
        scaffolderTaskConditions.isTaskOwner({
          createdBy: userRef ? [userRef] : [],
        }),
      );
    }

    if (isPermission(request.permission, taskCancelPermission)) {
      if (userRef === 'user:default/alice') {
        return { result: AuthorizeResult.ALLOW };
      }

      if (userRef === 'user:default/bob') {
        return createScaffolderTaskConditionalDecision(
          request.permission,
          scaffolderTaskConditions.isTaskOwner({
            createdBy: [userRef],
          }),
        );
      }

      return { result: AuthorizeResult.DENY };
    }

    // Tích hợp các permission khác của portal tại đây.
    return { result: AuthorizeResult.DENY };
  }
}
```

Đây là ví dụ tập trung vào Scaffolder. Nếu dùng policy này làm policy duy nhất cho portal, nhánh cuối sẽ từ chối các permission của Catalog và plugin khác; hãy bổ sung quy tắc cho các plugin cần thiết hoặc kết hợp policy theo kiến trúc của tổ chức.

### 4.3. `isTaskOwner` kiểm tra điều gì?

Rule `isTaskOwner` so sánh danh tính người dùng với thông tin người tạo task (`createdBy`). Nó không có nghĩa người đó là owner của Template, Component hay Group sở hữu service. Đây là quyền theo **người khởi chạy task**.

Ví dụ:

- `bob` tạo task T1 → `bob` được đọc T1 và có thể hủy T1 theo policy mẫu.
- `alice` là administrator → có thể đọc/hủy T1.
- `carol` là owner của Component được template tạo ra nhưng không khởi chạy T1 → không tự động được quyền đọc T1 theo rule này.

Nếu nghiệp vụ cần cho phép owner của Component hoặc thành viên Group xem task, cần định nghĩa điều kiện phù hợp với metadata đó và kiểm tra identity claims. Không thay `createdBy` bằng `spec.owner` nếu hai loại trách nhiệm không tương đương.

### 4.4. Retry task

Retry là thao tác có thể khởi tạo lại công việc và tạo tác động bên ngoài. Theo thay đổi ở Backstage v1.41.0, retry task yêu cầu cả quyền đọc task và tạo task; quyền hủy task không còn được dùng thay cho quyền tạo. Kiểm tra changelog và package version của dự án trước khi áp dụng policy vì các permission task đang được chuyển sang resource permission trong API `/alpha`.

## 5. Giới hạn parameter và step trong template

### 5.1. Gắn tag vào phần cần bảo vệ

Template có thể đánh dấu parameter group hoặc step bằng thuộc tính `backstage:permissions`:

```yaml
apiVersion: scaffolder.backstage.io/v1beta3
kind: Template
metadata:
  name: deploy-service
spec:
  type: service
  parameters:
    - title: Thông tin cơ bản
      properties:
        name:
          title: Tên service
          type: string

    - title: Cấu hình production
      properties:
        deploymentTarget:
          title: Môi trường đích
          type: string
      backstage:permissions:
        tags:
          - production

  steps:
    - id: create-repository
      name: Tạo repository
      action: publish:github
      input:
        repoUrl: github.com?owner=acme&repo=demo

    - id: deploy-production
      name: Triển khai production
      action: deploy:production
      input:
        service: demo
      backstage:permissions:
        tags:
          - production
```

Trong ví dụ, parameter group cấu hình production và step triển khai production được gắn tag `production`. Policy có thể dùng `templateParameterReadPermission` và `templateStepReadPermission` để giới hạn ai được đọc phần được gắn tag.

Tag chỉ là nhãn để policy đánh giá; nó không tự tạo ra quy tắc cho phép/từ chối. Policy phải trả conditional decision sử dụng rule tương ứng.

### 5.2. Policy cho parameter và step có tag

Ví dụ dưới đây không cho `bob` đọc parameter/step mang tag `secret`:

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
  if (user?.info.userEntityRef === 'user:default/bob') {
    return createScaffolderTemplateConditionalDecision(
      request.permission,
      {
        not: scaffolderTemplateConditions.hasTag({ tag: 'secret' }),
      },
    );
  }
}
```

Trong điều kiện này, `bob` được đọc parameter/step không có tag `secret`; phần có tag đó bị giới hạn. Các user khác sẽ tuân theo nhánh policy còn lại. Hãy thiết kế nhánh mặc định có chủ đích thay vì vô tình mở toàn bộ nội dung nhạy cảm.

### 5.3. Đọc parameter/step khác với thực thi action

Quyền đọc parameter/step kiểm soát việc hiển thị hoặc truy cập nội dung template tương ứng. Nó không thay thế `actionExecutePermission`. Nếu step có action tạo repository hoặc triển khai production, hãy bảo vệ cả action execution. Đồng thời, không đưa mật khẩu, token hoặc secret thật vào parameter/step input hay log chỉ vì đã gắn permission tag.

## 6. Kiểm soát action được phép thực thi

### 6.1. `actionExecutePermission`

Scaffolder có permission `actionExecutePermission` để policy giới hạn action cụ thể. Điều này hữu ích khi template chứa các action có tác động khác nhau, ví dụ:

- `debug:log`: ghi log phục vụ kiểm tra.
- `publish:github`: tạo hoặc cập nhật repository trên GitHub.
- Action nội bộ triển khai service hoặc tạo cloud resource.
- Action quản lý DNS, secret, cluster hoặc môi trường production.

Không nên cấp quyền thực thi mọi action chỉ vì người dùng được phép chạy template. Mỗi action cần được xem xét theo tác động và dữ liệu đầu vào.

### 6.2. Giới hạn theo action ID

Ví dụ minh họa: không cho `bob` thực thi action `publish:github`:

```ts
import { actionExecutePermission } from '@backstage/plugin-scaffolder-common/alpha';

import {
  createScaffolderActionConditionalDecision,
  scaffolderActionConditions,
} from '@backstage/plugin-scaffolder-backend/alpha';

if (isPermission(request.permission, actionExecutePermission)) {
  if (user?.info.userEntityRef === 'user:default/bob') {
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

Policy trên minh họa cách chặn một action ID cho một user. Hãy thay `publish:github` bằng ID action thực tế trong Backstage instance và viết nhánh mặc định theo chính sách của tổ chức.

### 6.3. Giới hạn input của action

Có thể kết hợp nhiều rule để giới hạn cả action ID và thuộc tính input. Ví dụ, policy có thể từ chối action `debug:log` khi input `message` có một giá trị nhất định:

```ts
if (isPermission(request.permission, actionExecutePermission)) {
  if (user?.info.userEntityRef === 'user:default/bob') {
    return createScaffolderActionConditionalDecision(
      request.permission,
      {
        not: {
          allOf: [
            scaffolderActionConditions.hasActionId({
              actionId: 'debug:log',
            }),
            scaffolderActionConditions.hasProperty({
              key: 'message',
              value: 'not-this!',
            }),
          ],
        },
      },
    );
  }
}
```

Điều kiện có thể kết hợp `allOf`, `anyOf`, `not`, action ID và input property theo rule mà Scaffolder cung cấp. Với action tùy chỉnh, xác minh input schema và các trường nhạy cảm; không dùng rule đơn giản để thay thế kiểm tra dữ liệu đầu vào trong chính action.

### 6.4. Kiểm soát inline dry run

Permission `templateDryRunPermission` kiểm soát ai được gửi inline Software Template dry run. Nó áp dụng cho endpoint `/v2/dry-run` và backend action `scaffolder:dry-run-template`. Request trực tiếp tới endpoint còn cần `taskCreatePermission`, và từng action được thực thi trong dry run vẫn cần được xét qua `actionExecutePermission`.

Dry run không phải lý do để bỏ qua kiểm tra action. Template preview có thể thực hiện một số thao tác mô phỏng hoặc gọi action theo cách được provider hỗ trợ; hãy giữ policy action nhất quán giữa dry run và task thực tế.

## 7. Kết hợp quyền theo một quy trình template

Một lần chạy template có thể yêu cầu nhiều permission khác nhau:

```mermaid
flowchart TD
    A["Người dùng mở template"]
    B["Đọc parameter và step"]
    C["Gửi yêu cầu chạy template"]
    D["taskCreatePermission"]
    E["Kiểm tra action từng step"]
    F["actionExecutePermission"]
    G["Tạo task và chạy"]
    H["Đọc task / logs"]
    I["taskReadPermission"]
    J["Hủy task nếu cần"]
    K["taskCancelPermission"]

    A --> B --> C --> D --> E --> F --> G --> H --> I
    G --> J --> K
```

Ví dụ luồng của developer:

1. Mở template được phép sử dụng.
2. Đọc các parameter/step không bị policy giới hạn.
3. Gửi request tạo task.
4. Policy kiểm tra `taskCreatePermission`.
5. Backend kiểm tra `actionExecutePermission` cho từng action.
6. Task được tạo và thực thi.
7. Developer xem task/log nếu `taskReadPermission` cho phép.
8. Developer hủy task nếu `taskCancelPermission` cho phép.

Có quyền tạo task không có nghĩa được đọc mọi task. Có quyền đọc task không có nghĩa được hủy task. Có quyền chạy template không có nghĩa được chạy mọi action mà template có thể gọi.

## 8. Giới hạn nguồn template và bảo vệ dữ liệu

### 8.1. Chỉ ingest template từ nguồn tin cậy

Permission cho action và step nên kết hợp với quản lý nguồn template. Chỉ đưa template từ repository/đường dẫn đã được review vào Catalog; giới hạn quyền sửa template và quy trình phê duyệt thay đổi. Nếu người dùng có thể tự đăng ký template không kiểm soát, họ có thể đưa một định nghĩa template chứa action ngoài quy trình đã phê duyệt.

### 8.2. Không dùng permission tag thay cho secret management

Tag `secret` có thể giới hạn việc đọc parameter/step, nhưng không biến giá trị bí mật thành dữ liệu an toàn. Hãy:

- Lấy secret từ secret manager hoặc credential backend theo cơ chế được hỗ trợ.
- Truyền credential qua context an toàn của action.
- Không in secret ra task log hoặc error message.
- Không lưu token thật trong template YAML hoặc repository.
- Giới hạn quyền xem task/log vì log có thể chứa dữ liệu đầu vào và lỗi.

### 8.3. Bảo vệ action tùy chỉnh

Action có side effect cần tự xác thực input và xử lý quyền đúng cách. Ví dụ action triển khai production nên kiểm tra target, project, namespace và environment theo allowlist. Không chỉ dựa vào việc template UI ẩn step hoặc action không xuất hiện trong danh sách.

Nếu action gọi hệ thống ngoài, quyền thực tế còn phụ thuộc credential mà backend sử dụng và policy ở hệ thống đích. Permission Backstage kiểm soát request trong portal; nó không tự thay thế IAM/RBAC của Git provider, cloud, Kubernetes hay CI/CD.

## 9. Frontend và backend enforcement

### 9.1. Frontend hiển thị trải nghiệm theo permission

Frontend có thể hỏi permission trước khi hiển thị route hoặc thao tác. Ví dụ dùng `RequirePermission` để giới hạn route:

```tsx
import { RequirePermission } from '@backstage/plugin-permission-react';
import { catalogEntityCreatePermission } from '@backstage/plugin-catalog-common/alpha';

<Route
  path="/catalog-import"
  element={
    <RequirePermission permission={catalogEntityCreatePermission}>
      <CatalogImportPage />
    </RequirePermission>
  }
/>
```

Ví dụ dùng Catalog permission để minh họa cơ chế frontend. Với Scaffolder, plugin cũng có thể dùng permission tương ứng để ẩn hoặc disable chức năng. Tuy nhiên, backend vẫn phải kiểm tra mọi request có tác động.

### 9.2. Backend mới là nơi thực thi quyết định

Backend plugin yêu cầu permission từ permission backend và thực thi kết quả. Nếu policy từ chối, backend không được tiếp tục xử lý request. Với resource permission, plugin phải áp dụng condition trên từng resource hoặc dùng điều kiện để lọc danh sách.

Không chỉ kiểm tra permission trong React component. Người dùng có thể gọi endpoint trực tiếp bằng HTTP client; nếu backend không enforce thì UI ẩn nút vẫn không ngăn được hành động.

### 9.3. Plugin cần tích hợp Permission Framework

Không phải mọi plugin/action tùy chỉnh đều tự động được bảo vệ chỉ vì Permission Framework đã bật. Plugin phải khai báo permission và backend phải yêu cầu/enforce permission đó. Với plugin tự phát triển, hãy định nghĩa permission, kiểm tra tại backend route/action và cung cấp frontend feedback tương ứng.

## 10. Kiểm thử policy và troubleshooting

### 10.1. Ma trận kiểm thử

Dùng ít nhất ba persona: platform administrator, developer và user không có quyền.

| Thao tác | Platform admin | Developer | User khác |
| --- | --- | --- | --- |
| Tạo task | Allow | Allow theo policy | Deny |
| Đọc task do chính mình tạo | Allow | Allow | Theo policy |
| Đọc task của người khác | Allow | Deny | Deny |
| Hủy task của mình | Allow | Allow | Deny |
| Hủy task của người khác | Allow | Deny | Deny |
| Thực thi action production | Allow nếu policy cho phép | Theo action policy | Deny nếu không có quyền |
| Đọc parameter/step gắn tag secret | Theo policy | Deny nếu không được cấp | Theo policy |

Ma trận là ví dụ để kiểm thử, không phải quyền mặc định của Backstage.

### 10.2. Kiểm tra theo từng lớp

1. Xác nhận `permission.enabled: true`.
2. Xác nhận permission backend và custom policy module đã được đăng ký.
3. Kiểm tra allow-all policy mặc định có còn được bật hay không.
4. Kiểm tra authentication và identity resolver trả đúng `userEntityRef`/Group membership.
5. Kiểm tra permission name có đúng với package version không.
6. Kiểm tra policy có nhánh cho permission cần bảo vệ không.
7. Kiểm tra conditional decision dùng đúng resource rule.
8. Kiểm tra backend plugin thực sự yêu cầu và enforce permission.
9. Kiểm tra frontend phản ánh quyết định để người dùng hiểu vì sao thao tác bị ẩn hoặc từ chối.

### 10.3. Lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Ai cũng chạy được template | Policy allow-all còn hoạt động hoặc `taskCreatePermission` chưa được enforce | Kiểm tra permission backend và policy module |
| Người dùng không đọc được task của mình | `userEntityRef` khác `createdBy` hoặc resolver không nhất quán | Kiểm tra identity và task metadata |
| Developer xem được task nhưng không hủy được | `taskReadPermission` được cho phép, `taskCancelPermission` bị từ chối | Thiết kế hai permission riêng theo yêu cầu |
| Action nhạy cảm vẫn chạy | `actionExecutePermission` chưa được kiểm tra hoặc action plugin không tích hợp | Kiểm tra action permission và backend enforcement |
| Tag secret không có tác dụng | Policy chưa xử lý template parameter/step read permission | Kiểm tra tag, permission name và condition |
| Policy trả conditional nhưng danh sách task vẫn lộ | Plugin chưa lọc resource theo condition hoặc version không tương thích | Kiểm tra plugin version và rule registration |
| Permission TypeScript không compile | API export `/alpha` thay đổi theo phiên bản | Đối chiếu package version và changelog |
| Retry task bị từ chối | Thiếu `taskCreatePermission` hoặc `taskReadPermission` | Kiểm tra quyền retry theo phiên bản hiện hành |
| UI ẩn nút nhưng API vẫn cho phép | Chỉ kiểm tra frontend, backend không enforce | Thêm permission check ở backend |

### 10.4. Lưu ý phiên bản

Một số permission của Scaffolder và các factory tạo conditional decision được export từ đường dẫn `/alpha`. Đây là API có thể thay đổi. Trong Backstage v1.41.0, `scaffolder.task.read` và `scaffolder.task.cancel` được chuyển thành resource permissions trong API `/alpha`; retry task cũng thay đổi yêu cầu permission. Luôn đối chiếu changelog và package versions của workspace trước khi sao chép code vào production.

## 11. Bài thực hành: bảo vệ template triển khai production

### Bối cảnh

Nhóm platform cung cấp template tạo service và template triển khai production. Developer được tạo task và đọc task của mình. Chỉ platform administrator được đọc/hủy mọi task và chạy action triển khai production.

### Các bước thực hiện

1. Bật `permission.enabled: true`.
2. Đăng ký permission backend và custom permission policy module.
3. Xác nhận identity resolver cung cấp User entity reference và Group membership.
4. Khai báo policy cho `taskCreatePermission`, `taskReadPermission` và `taskCancelPermission`.
5. Dùng `isTaskOwner` để giới hạn đọc/hủy task theo người tạo.
6. Gắn tag `production` vào parameter group và step triển khai production.
7. Cấu hình `templateParameterReadPermission` và `templateStepReadPermission` để chỉ platform administrator đọc nội dung gắn tag.
8. Cấu hình `actionExecutePermission` để chỉ platform administrator thực thi action triển khai production.
9. Giới hạn nguồn template vào repository được review và kiểm tra các action có side effect.
10. Thử chạy template bằng admin, developer và user không có quyền.
11. Kiểm tra task list, task detail, log và thao tác cancel bằng từng persona.
12. Gọi backend API trực tiếp trong môi trường kiểm thử để xác nhận enforcement không phụ thuộc vào việc ẩn nút UI.
13. Kiểm tra log không chứa secret và ghi lại các kết quả allow/deny.

### Tiêu chí hoàn thành

- Permission Framework được bật và custom policy được đăng ký.
- Developer chỉ tạo task theo phạm vi được cho phép.
- Developer chỉ đọc/hủy task do mình tạo.
- Platform administrator có quyền hỗ trợ task theo chính sách.
- Action triển khai production bị giới hạn bởi action permission.
- Parameter/step nhạy cảm được gắn tag và bảo vệ bằng policy.
- Backend từ chối request trái phép kể cả khi gọi trực tiếp.
- Không có secret thật trong template, input hoặc log.
- Các permission được kiểm thử riêng, không gộp tạo/đọc/hủy thành một quyền.

### Câu hỏi tự kiểm tra

1. Permission policy và backend enforcement khác nhau như thế nào?
2. Vì sao `taskCreatePermission`, `taskReadPermission` và `taskCancelPermission` cần được xử lý riêng?
3. `isTaskOwner` dựa vào thông tin nào để xác định quyền đọc task?
4. `actionExecutePermission` kiểm soát bước nào trong template?
5. `backstage:permissions` tags có tác dụng gì đối với parameter và step?
6. Vì sao gắn tag `secret` không thay thế secret manager?
7. Vì sao ẩn nút trên frontend không đủ để bảo vệ action?
8. Vì sao cần kiểm tra phiên bản khi dùng permission exports từ `/alpha`?

## 12. Nguyên tắc kiểm soát template, action và task

- Bật Permission Framework và thay policy allow-all bằng policy có quy tắc rõ ràng.
- Phân biệt quyền tạo task, đọc task/log và hủy task.
- Dùng resource conditions để giới hạn task theo người tạo hoặc thuộc tính resource.
- Dùng `actionExecutePermission` để kiểm soát từng action và input có tác động.
- Dùng permission tags cho parameter/step cần giới hạn đọc.
- Hạn chế nguồn template và review template/action trước khi đưa vào Catalog.
- Enforce permission ở backend; dùng frontend để cải thiện trải nghiệm.
- Không lưu secret trong template hoặc task log.
- Kiểm thử allow/deny bằng nhiều persona và gọi backend trực tiếp.
- Kiểm tra changelog khi sử dụng API permission `/alpha`.

## Tài liệu tham khảo

- [Backstage — Permission Framework Overview](https://backstage.io/docs/permissions/overview/): kiến trúc permission, policy và enforcement.
- [Backstage — Permission Concepts](https://backstage.io/docs/permissions/concepts/): permission, resource, rule và conditional decision.
- [Backstage — Getting Started with Permissions](https://backstage.io/docs/permissions/getting-started/): bật framework và đăng ký policy.
- [Backstage — Writing a Permission Policy](https://backstage.io/docs/permissions/writing-a-policy/): policy, ownership claims và conditional decision.
- [Backstage — Authorizing Scaffolder Tasks, Parameters, Steps, and Actions](https://backstage.io/docs/features/software-templates/authorizing-scaffolder-template-details/): kiểm soát template, action và task.
- [Backstage — v1.41.0 Changelog](https://backstage.io/docs/releases/v1.41.0-changelog/): thay đổi task read/cancel permissions và retry.
