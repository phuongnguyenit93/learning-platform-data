# Kiểm tra permission tại nơi thực thi hành động

> **Chương: Plugin backend.** Trong **DEVOPS_BACKSTAGE**, backend plugin có thể cung cấp API để xem dữ liệu, tạo tài nguyên, kích hoạt pipeline hoặc triển khai service. Mỗi thao tác có tác động phải được kiểm tra quyền tại nơi backend thực thi nó. Việc ẩn nút trên giao diện, kiểm tra quyền ở route page hoặc xác thực người dùng khi đăng nhập chưa đủ để bảo vệ endpoint. Bài này hướng dẫn tích hợp Backstage Permission Framework vào backend route và service, phân biệt quyền cơ bản với quyền theo resource, xử lý quyết định có điều kiện, kiểm tra danh tính và kiểm thử đường đi thực tế của hành động.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt authentication, authorization, permission policy và enforcement.
2. Giải thích vì sao quyền phải được kiểm tra ở backend ngay trước side effect.
3. Phân biệt basic permission và resource permission.
4. Khai báo permission trong package dùng chung để frontend, backend và policy cùng sử dụng.
5. Đăng ký permission hoặc resource type với PermissionsRegistryService.
6. Lấy credentials và danh tính của caller bằng các core services.
7. Dùng PermissionsService.authorize cho thao tác cần quyết định ALLOW/DENY rõ ràng.
8. Dùng authorizeConditional để lọc danh sách theo điều kiện policy.
9. Định nghĩa resource rules có apply và toQuery.
10. Tạo custom policy theo nhóm, owner hoặc thuộc tính resource.
11. Kết hợp frontend permission checks với backend enforcement.
12. Bảo vệ API, Scaffolder action, worker và service-to-service operation.
13. Ghi audit, xử lý lỗi và kiểm thử cả đường gọi trực tiếp.
14. Tránh lỗi fail-open, confused deputy, race condition và lộ dữ liệu đa tenant.

## 2. Vì sao phải kiểm tra quyền tại nơi thực thi hành động?

Một hành động trong portal thường đi qua nhiều lớp:

1. Người dùng nhìn thấy button hoặc menu.
2. Frontend gửi request tới backend.
3. Backend xác thực caller.
4. Backend kiểm tra caller có quyền trên hành động và resource hay không.
5. Backend thực hiện nghiệp vụ hoặc gọi hệ thống ngoài.
6. Backend trả kết quả và ghi nhận audit.

Authorization phải được enforce ở bước 4, trước bước 5. Đây là ranh giới mà tại đó plugin có đủ thông tin về caller, permission, resource và tác động sắp xảy ra.

Ví dụ: service owner nhìn thấy nút “Deploy staging”. Frontend có thể ẩn nút với user không có quyền, nhưng người đó vẫn có thể gửi trực tiếp request POST tới backend bằng curl hoặc tự tạo HTTP request. Nếu backend không kiểm tra permission, request vẫn có thể kích hoạt deployment.

### 2.1 Decision và enforcement là hai trách nhiệm khác nhau

Backstage Permission Framework tách hai trách nhiệm:

| Thành phần | Trách nhiệm |
|---|---|
| Permission policy | Quyết định caller được phép hay bị từ chối |
| Plugin backend | Gửi yêu cầu authorization và thực thi quyết định |
| Frontend | Hiển thị hoặc ẩn UI phù hợp với quyết định để cải thiện trải nghiệm |
| API/service đích | Enforce authorization riêng nếu nó có ranh giới bảo mật độc lập |

Policy có thể dùng RBAC, ABAC, logic tùy chỉnh hoặc external authorization provider. Plugin backend vẫn phải thực thi kết quả. Policy trả về ALLOW mà handler không kiểm tra, hoặc handler bỏ qua CONDITIONAL, đều tạo lỗ hổng.

### 2.2 Các đường gọi đều phải đi qua cùng một điểm kiểm soát

Một backend action có thể được kích hoạt bởi:

- Button trong Backstage frontend.
- Request trực tiếp tới backend API.
- Một plugin khác gọi backend plugin.
- Scaffolder task hoặc custom action.
- Scheduler hoặc worker nền.
- Service-to-service integration.
- CLI hoặc automation bên ngoài.

Không nên giả định mọi request đều bắt nguồn từ giao diện hoặc mọi caller đều là người dùng đã đăng nhập. Backend phải xác định loại credentials thực tế và áp dụng policy phù hợp cho từng principal.

### 2.3 Phạm vi bài học trong DEVOPS_BACKSTAGE

Các ví dụ dùng plugin triển khai service. Một developer có thể xem deployment, còn thao tác trigger deployment chỉ được phép với resource thuộc phạm vi họ quản lý và môi trường được cấp quyền.

Bài học áp dụng tương tự cho retry workflow CI, tạo repository hoặc service từ template, approve/promote release, thay đổi cấu hình môi trường, xem log hoặc secret metadata, xóa resource và chạy action thay đổi trạng thái ở hệ thống bên ngoài.

## 3. Authentication và authorization

Hai khái niệm này trả lời hai câu hỏi khác nhau.

| Khái niệm | Câu hỏi | Ví dụ |
|---|---|---|
| Authentication | Request đến từ ai? | User user:default/alex đã đăng nhập bằng identity provider |
| Authorization | Người đó được làm gì trên resource nào? | Alex được trigger deployment payments-staging, nhưng không được deploy payments-production |

Authentication tạo ra danh tính/credentials đáng tin cậy. Authorization sử dụng danh tính đó cùng permission và resource để quyết định hành động.

Một access token hợp lệ không có nghĩa caller được phép thực hiện mọi operation. Tương tự, biết tên user hoặc gửi ownerRef trong JSON body không chứng minh request thật sự đến từ user đó.

### 3.1 Lấy credentials từ request

Trong backend plugin mới, dùng HttpAuthService để lấy credentials từ request:

```ts
const credentials = await httpAuth.credentials(req, {
  allow: ['user'],
});
```

allow: ['user'] giới hạn endpoint này chấp nhận user credentials. Nếu endpoint được thiết kế cho service principal, phải xác định loại credentials mà service được phép dùng và policy tương ứng. Không mở rộng loại principal chỉ để làm request hiện tại chạy được.

Không tự decode JWT hoặc đọc header Authorization để tự kết luận danh tính. Hãy dùng core auth services và identity services của Backstage.

### 3.2 Lấy user entity reference

Khi cần biết user entity ref để so sánh với owner hoặc group membership, dùng UserInfoService với credentials đã xác thực:

```ts
const userInfo = await userInfoService.getUserInfo(credentials);
const userEntityRef = userInfo.userEntityRef;
```

Không nhận userEntityRef từ body rồi dùng nó thay danh tính của caller. Client có thể thay body để mạo danh một user khác.

### 3.3 Group membership và identity resolver

Policy thường cần biết user thuộc team nào. Backstage Permission Framework dựa vào thông tin group membership được identity resolver cung cấp khi sign-in.

Nếu group membership không được đồng bộ hoặc resolver không tạo được thông tin cần thiết, policy theo team owner có thể cho kết quả sai. Trước khi triển khai RBAC/ABAC, xác minh identity provider, user entity, group entity và quan hệ membership đã được đồng bộ đúng.

## 4. Permission Framework hoạt động như thế nào?

Một permission có tên duy nhất và có thể mô tả loại action. Plugin khai báo permission mà nó hỗ trợ; integrator định nghĩa policy; backend plugin gửi request authorization và thực thi kết quả.

```mermaid
sequenceDiagram
  participant U as User / Client
  participant FE as Backstage Frontend
  participant API as Plugin Backend Route
  participant AUTH as HttpAuthService
  participant P as PermissionsService
  participant POL as Permission Policy
  participant S as Business Service
  U->>FE: Chọn Trigger Deployment
  FE->>API: POST /deployments/:id/trigger
  API->>AUTH: Lấy credentials
  AUTH-->>API: User credentials
  API->>P: authorize(permission, resourceRef)
  P->>POL: Đánh giá policy cho caller
  POL-->>P: ALLOW / DENY / CONDITIONAL
  P-->>API: Quyết định đã đánh giá
  alt ALLOW
    API->>S: Thực hiện trigger
    S-->>API: Operation ID
    API-->>FE: Accepted
  else DENY
    API-->>FE: 403 Not Allowed
  end
```

### 4.1 Permission policy

Policy là hàm nhận permission request và thông tin user, sau đó trả về một trong các quyết định:

- ALLOW: cho phép hành động.
- DENY: từ chối hành động.
- CONDITIONAL: cần kiểm tra điều kiện trên resource cụ thể.

Conditional decision chỉ phù hợp với resource permissions. Với basic permission, policy trả quyết định ALLOW hoặc DENY.

### 4.2 Plugin phải enforce kết quả

Permission Framework không tự động bảo vệ mọi route chỉ vì plugin đã cài permission backend. Backend route phải tích hợp permission service và kiểm tra quyết định trước khi gọi business service.

Một endpoint không được gắn permission check vẫn có thể hoạt động theo auth policy của backend. Vì vậy, cần inventory các route có side effect và xác minh từng route được bảo vệ.

### 4.3 Cấu hình permission backend

Một Backstage app cần cài và đăng ký permission backend cùng policy module phù hợp. Trong cấu hình ứng dụng, bật permission framework:

```yaml
permission:
  enabled: true
```

Kiểm tra backend entry point có permission backend và policy module mà tổ chức lựa chọn. Backstage Getting Started minh họa việc bỏ allow-all policy module khi muốn custom policy có hiệu lực.

Không để allow-all policy hoạt động trong khi kỳ vọng các rule custom sẽ bảo vệ production. Với policy do tổ chức tự viết, nên xử lý các permission không nhận diện theo nguyên tắc deny-by-default; chỉ mở các quyền đã được định nghĩa và chủ động xử lý.

## 5. Basic permission và resource permission

Chọn loại permission theo việc quyết định có phụ thuộc vào một resource cụ thể hay không.

| Loại | Dùng khi | Ví dụ |
|---|---|---|
| Basic permission | Quyền không thay đổi theo resource | deployment.create, template.create |
| Resource permission | Quyền phụ thuộc resource cụ thể | deployment.trigger, deployment.read, deployment.delete |

### 5.1 Basic permission

Ví dụ deployment.create: user có được phép tạo deployment mới hay không. Policy có thể cho phép nhóm Platform Engineers và từ chối nhóm khác.

Basic permission không có resourceType. Khi kiểm tra, dùng permissions.authorize với permission đó.

### 5.2 Resource permission

Ví dụ deployment.trigger: quyền phụ thuộc deployment cụ thể, owner, environment hoặc trạng thái resource.

Resource permission khai báo resourceType để framework biết permission này được kiểm tra trên loại resource nào. Khi gọi authorize, backend truyền thêm resourceRef để framework tải resource và đánh giá conditional rules.

### 5.3 Tách quyền theo hành động

Không gom mọi thao tác vào một permission chung như deployment.manage. Nên tách quyền đọc, trigger, promote và delete để policy có thể giới hạn rõ ràng:

- deployment.read
- deployment.trigger
- deployment.promote
- deployment.delete

Một user có thể được xem trạng thái deployment nhưng không được trigger hoặc promote. Việc tách permission giúp audit và policy dễ hiểu hơn.

## 6. Khai báo permission trong common package

Permission definitions nên được đặt trong package dùng chung để frontend, backend và policy module có thể import mà không phụ thuộc vào backend implementation.

Ví dụ plugins/deployment-common/src/permissions.ts:

```ts
import { createPermission } from '@backstage/plugin-permission-common';

export const DEPLOYMENT_RESOURCE_TYPE = 'deployment';

export const deploymentCreatePermission = createPermission({
  name: 'deployment.create',
  attributes: { action: 'create' },
});

export const deploymentReadPermission = createPermission({
  name: 'deployment.read',
  attributes: { action: 'read' },
  resourceType: DEPLOYMENT_RESOURCE_TYPE,
});

export const deploymentTriggerPermission = createPermission({
  name: 'deployment.trigger',
  attributes: { action: 'update' },
  resourceType: DEPLOYMENT_RESOURCE_TYPE,
});

export const deploymentPermissions = [
  deploymentCreatePermission,
  deploymentReadPermission,
  deploymentTriggerPermission,
];
```

Export permission definitions từ plugins/deployment-common/src/index.ts:

```ts
export * from './permissions';
```

Tên permission phải ổn định và duy nhất trong Backstage instance. resourceType cần được dùng nhất quán trong permission definition, resource ref và registry.

Không đặt permission definitions chỉ trong backend package. Policy module và frontend cần tham chiếu permission object mà không kéo theo code server-side.

## 7. Đăng ký basic permission và resource type

Backend plugin cần nhận permissions và permissionsRegistry core services.

Ví dụ cấu trúc khởi tạo plugin:

```ts
import {
  coreServices,
  createBackendPlugin,
} from '@backstage/backend-plugin-api';

export const deploymentPlugin = createBackendPlugin({
  pluginId: 'deployment',
  register(env) {
    env.registerInit({
      deps: {
        httpRouter: coreServices.httpRouter,
        httpAuth: coreServices.httpAuth,
        userInfo: coreServices.userInfo,
        permissions: coreServices.permissions,
        permissionsRegistry: coreServices.permissionsRegistry,
        deploymentService: deploymentServiceRef,
      },
      async init({
        httpRouter,
        httpAuth,
        userInfo,
        permissions,
        permissionsRegistry,
        deploymentService,
      }) {
        // Đăng ký permission và resource type tại đây.
      },
    });
  },
});
```

### 7.1 Đăng ký basic permission

Permission không gắn resource được đăng ký bằng addPermissions:

```ts
permissionsRegistry.addPermissions([
  deploymentCreatePermission,
]);
```

### 7.2 Đăng ký resource type

Resource permissions được đăng ký cùng resource ref, rules và hàm tải resource:

```ts
permissionsRegistry.addResourceType({
  resourceRef: deploymentResourceRef,
  permissions: [
    deploymentReadPermission,
    deploymentTriggerPermission,
  ],
  rules: Object.values(deploymentRules),
  getResources: async resourceRefs =>
    Promise.all(
      resourceRefs.map(ref => deploymentService.getById(ref)),
    ),
});
```

getResources phải trả resource theo đúng thứ tự các resourceRefs. Nếu resource không tồn tại, trả undefined cho vị trí tương ứng. Nếu data service báo lỗi not-found bằng exception, chỉ chuyển đúng lỗi not-found thành undefined; không nuốt lỗi database hoặc lỗi hệ thống khác. Framework dùng hàm này để đánh giá conditional decision trên resource thật.

Không đăng ký cùng một permission theo hai cách không nhất quán. Basic permissions dùng addPermissions; resource permissions được khai báo trong addResourceType.

## 8. Kiểm tra basic permission ngay trước khi thực thi

Ví dụ endpoint tạo deployment. Vì chưa có resource cụ thể trước khi tạo, dùng basic permission deployment.create.

```ts
import { NotAllowedError, InputError } from '@backstage/errors';
import { AuthorizeResult } from '@backstage/plugin-permission-common';

router.post('/deployments', async (req, res) => {
  const parsed = deploymentCreateSchema.safeParse(req.body);

  if (!parsed.success) {
    throw new InputError('Invalid deployment request');
  }

  const credentials = await httpAuth.credentials(req, {
    allow: ['user'],
  });

  const [decision] = await permissions.authorize(
    [{ permission: deploymentCreatePermission }],
    { credentials },
  );

  if (decision.result !== AuthorizeResult.ALLOW) {
    throw new NotAllowedError('You are not allowed to create deployments');
  }

  const result = await deploymentService.create(parsed.data, {
    credentials,
  });

  res.status(201).json(result);
});
```

Thứ tự xử lý có chủ đích:

1. Validate payload để loại input sai định dạng.
2. Lấy credentials của caller.
3. Xin quyết định authorization.
4. Từ chối nếu không có ALLOW.
5. Chỉ sau đó mới gọi service tạo deployment.

Không thực hiện side effect trước permission check rồi mới kiểm tra quyền. Không trả về ALLOW mặc định khi permission service lỗi hoặc không có policy phù hợp.

## 9. Kiểm tra resource permission cho một hành động cụ thể

Khi trigger một deployment đã tồn tại, quyết định phụ thuộc resource đó. Backend truyền resourceRef vào authorize.

```ts
router.post('/deployments/:deploymentId/trigger', async (req, res) => {
  const credentials = await httpAuth.credentials(req, {
    allow: ['user'],
  });

  const deploymentId = req.params.deploymentId;

  const [decision] = await permissions.authorize(
    [{
      permission: deploymentTriggerPermission,
      resourceRef: deploymentId,
    }],
    { credentials },
  );

  if (decision.result !== AuthorizeResult.ALLOW) {
    throw new NotAllowedError(
      'You are not allowed to trigger this deployment',
    );
  }

  const user = await userInfo.getUserInfo(credentials);

  const result = await deploymentService.trigger(deploymentId, {
    requestedBy: user.userEntityRef,
  });

  res.status(202).json({
    operationId: result.operationId,
    status: 'accepted',
  });
});
```

Ở đây, resourceRef là định danh deployment mà permission framework dùng để tải resource qua getResources. Policy có thể trả CONDITIONAL; khi resource permission được gọi qua authorize cùng resourceRef, framework đánh giá điều kiện trên resource và trả kết quả definitive cho handler.

Chỉ khi kết quả là ALLOW, handler mới gọi deploymentService.trigger.

### 9.1 Không nhận caller identity từ request body

Không dùng payload sau để xác định người gọi:

```json
{
  "deploymentId": "payments-staging",
  "requestedBy": "user:default/platform-admin"
}
```

Client có thể tự sửa requestedBy. Backend phải suy ra principal từ credentials đã xác thực, sau đó dùng identity đó cho policy và audit.

### 9.2 Resource phải được kiểm tra đúng phạm vi

Nếu deployment thuộc tenant hoặc environment khác, policy phải dựa trên dữ liệu resource thật đã được backend tải. Không tin các trường owner, namespace, environment do client gửi để quyết định quyền.

Nếu resource không tồn tại, trả kết quả không tiết lộ thông tin nhạy cảm theo chính sách API của tổ chức. Không biến lỗi resource missing thành ALLOW.

## 10. Định nghĩa resource rule và conditional decision

Một resource permission có thể cần policy kiểu “chỉ owner của deployment mới được trigger”. Plugin cung cấp rule để policy mô tả điều kiện mà không cần biết cấu trúc database của plugin.

### 10.1 Khai báo resource reference

Ví dụ plugins/deployment-backend/src/service/rules.ts:

```ts
import {
  createPermissionResourceRef,
  createPermissionRule,
} from '@backstage/plugin-permission-node';
import * as z from 'zod';

export const deploymentResourceRef =
  createPermissionResourceRef<
    Deployment,
    { ownerRef: string }
  >().with({
    pluginId: 'deployment',
    resourceType: DEPLOYMENT_RESOURCE_TYPE,
  });
```

Deployment là kiểu resource của plugin. Kiểu filter ownerRef mô tả điều kiện mà data layer có thể chuyển thành truy vấn.

### 10.2 Định nghĩa rule

```ts
export const isDeploymentOwner = createPermissionRule({
  name: 'IS_DEPLOYMENT_OWNER',
  description: 'Allow only the owner of the deployment',
  resourceRef: deploymentResourceRef,
  paramsSchema: z.object({
    ownerRef: z.string(),
  }),
  apply(resource, { ownerRef }) {
    return resource.ownerRef === ownerRef;
  },
  toQuery({ ownerRef }) {
    return {
      property: 'ownerRef',
      values: [ownerRef],
    };
  },
});

export const deploymentRules = {
  isDeploymentOwner,
};
```

Hai phần của rule có vai trò khác nhau:

- apply kiểm tra một resource đã được tải trong bộ nhớ.
- toQuery chuyển cùng điều kiện thành filter để data layer có thể truy vấn hiệu quả.

Hai phần phải có logic tương đương. Nếu apply cho phép nhưng toQuery lọc ra kết quả khác, endpoint có thể trả dữ liệu khác nhau tùy cách truy vấn.

### 10.3 Export condition helpers

Để policy module của tổ chức có thể tạo conditional decision, export helpers:

```ts
import { createConditionExports } from '@backstage/plugin-permission-node';

const {
  conditions,
  createConditionalDecision,
} = createConditionExports({
  resourceRef: deploymentResourceRef,
  rules: deploymentRules,
});

export const deploymentConditions = conditions;
export const createDeploymentConditionalDecision =
  createConditionalDecision;
```

Re-export các helper này từ backend package hoặc package node phù hợp để policy module có thể import. Không buộc policy module phải phụ thuộc vào implementation nội bộ của data layer.

## 11. Viết policy theo owner hoặc group

Policy là nơi tổ chức quyết định ai được làm gì. Plugin định nghĩa permission và rules; policy module quyết định điều kiện nào sẽ áp dụng.

Ví dụ policy chỉ cho phép owner của deployment trigger:

```ts
import { UserInfoService } from '@backstage/backend-plugin-api';
import {
  AuthorizeResult,
  isPermission,
  PolicyDecision,
} from '@backstage/plugin-permission-common';
import {
  PermissionPolicy,
  PolicyQuery,
  PolicyQueryUser,
} from '@backstage/plugin-permission-node';

export class DeploymentPermissionPolicy implements PermissionPolicy {
  constructor(private readonly userInfo: UserInfoService) {}

  async handle(
    request: PolicyQuery,
    user?: PolicyQueryUser,
  ): Promise<PolicyDecision> {
    if (isPermission(request.permission, deploymentCreatePermission)) {
      return {
        result: user
          ? AuthorizeResult.ALLOW
          : AuthorizeResult.DENY,
      };
    }

    if (isPermission(request.permission, deploymentReadPermission)) {
      return {
        result: user
          ? AuthorizeResult.ALLOW
          : AuthorizeResult.DENY,
      };
    }

    if (isPermission(request.permission, deploymentTriggerPermission)) {
      if (!user) {
        return { result: AuthorizeResult.DENY };
      }

      const userEntityRef = (
        await this.userInfo.getUserInfo(user.credentials)
      ).userEntityRef;

      return createDeploymentConditionalDecision(
        request.permission,
        deploymentConditions.isDeploymentOwner({
          ownerRef: userEntityRef,
        }),
      );
    }

    return {
      result: AuthorizeResult.DENY,
    };
  }
}
```

Đây là policy minh họa: user đã xác thực được xem deployment, còn trigger chỉ dành cho owner. Nhánh create cũng đang cho phép mọi user đã xác thực để làm ví dụ dễ theo dõi; production nên giới hạn quyền create theo group hoặc policy của nền tảng. Trong tổ chức thực tế, policy có thể kiểm tra group membership, system ownership, environment, deployment window hoặc approval state.

### 11.1 Policy theo group

Nếu quyền thuộc một nhóm như group:default/platform-engineers, identity resolver cần cung cấp group membership đúng. Policy có thể kiểm tra group trước khi trả ALLOW cho basic permission hoặc tạo conditional decision cho resource permission.

Không nên hardcode danh sách user cá nhân trong policy nếu quyền thực tế được quản lý theo team. Dùng group entity và quy trình đồng bộ membership để việc thay đổi nhân sự không buộc phải sửa code.

### 11.2 Deny-by-default

Ví dụ policy trả DENY cho permission không nhận diện. Đây là cách tránh mở quyền mới ngoài dự kiến khi plugin bổ sung permission trong tương lai.

Nếu tổ chức cần một số permission mặc định mở, hãy liệt kê rõ từng permission và lý do. Không dùng nhánh default ALLOW cho toàn bộ permission nếu backend có endpoint thay đổi trạng thái hoặc dữ liệu nhạy cảm.

## 12. Dùng authorizeConditional để lọc danh sách resource

Với endpoint trả về danh sách deployment, không nên tải toàn bộ dữ liệu rồi lọc bằng vòng lặp trong bộ nhớ nếu database có thể áp dụng filter.

Dùng authorizeConditional để nhận conditional decision và chuyển điều kiện thành query:

```ts
import {
  createConditionTransformer,
} from '@backstage/plugin-permission-node';

const transformConditions = createConditionTransformer(
  permissionsRegistry.getPermissionRuleset(deploymentResourceRef),
);

router.get('/deployments', async (req, res) => {
  const credentials = await httpAuth.credentials(req, {
    allow: ['user'],
  });

  const [decision] = await permissions.authorizeConditional(
    [{ permission: deploymentReadPermission }],
    { credentials },
  );

  if (decision.result === AuthorizeResult.DENY) {
    throw new NotAllowedError();
  }

  const filter =
    decision.result === AuthorizeResult.CONDITIONAL
      ? transformConditions(decision.conditions)
      : undefined;

  const deployments = await deploymentService.list({ filter });

  res.json(deployments);
});
```

Ý nghĩa:

- DENY: từ chối toàn bộ request.
- CONDITIONAL: chuyển conditions thành filter và chỉ trả resource phù hợp.
- ALLOW: không cần filter theo policy này, trả danh sách trong phạm vi mà endpoint cho phép.

Data layer phải kết hợp điều kiện bằng logic tương đương với rule. Với dữ liệu phân trang, lọc tại query layer giúp pagination, count và sorting phản ánh đúng tập resource mà user được phép xem.

Không lấy toàn bộ danh sách rồi chỉ ẩn row ở frontend. Điều đó vẫn gửi dữ liệu không được phép tới browser.

## 13. Frontend permission check chỉ hỗ trợ trải nghiệm

Frontend có thể ẩn hoặc disable button để user biết trước họ có quyền thao tác hay không. Backstage cung cấp usePermission và RequirePermission từ @backstage/plugin-permission-react.

Ví dụ:

```tsx
import { usePermission } from '@backstage/plugin-permission-react';
import { deploymentTriggerPermission } from '@internal/plugin-deployment-common';

export function TriggerDeploymentButton({
  deploymentId,
  onTrigger,
}: {
  deploymentId: string;
  onTrigger: () => void;
}) {
  const {
    loading: permissionLoading,
    allowed,
  } = usePermission({
    permission: deploymentTriggerPermission,
    resourceRef: deploymentId,
  });

  if (permissionLoading) {
    return null;
  }

  return (
    <Button
      disabled={!allowed}
      onClick={onTrigger}
    >
      Trigger deployment
    </Button>
  );
}
```

Frontend check giúp giảm thao tác thất bại và ẩn chức năng không phù hợp. Backend vẫn phải gọi permission service trong handler thực thi. User có thể sửa JavaScript, gọi REST endpoint trực tiếp hoặc gửi request từ một client khác.

Không coi RequirePermission trên page route hoặc việc ẩn button là ranh giới bảo mật cho backend API.

## 14. Bảo vệ Scaffolder action và background task

Không phải mọi side effect đều nằm trong HTTP route do frontend gọi trực tiếp.

Ví dụ một Software Template có thể tạo repository, đăng ký entity, cấp resource hoặc trigger deploy. Một custom Scaffolder action có thể gọi hệ thống bên ngoài sau khi task bắt đầu chạy.

### 14.1 Phân biệt quyền bắt đầu task và quyền thực hiện side effect

Việc user được phép mở template hoặc tạo Scaffolder task không tự động có nghĩa mọi action trong task đều được phép thực hiện với mọi resource.

Với custom action có tác động, cần xác định:

- Ai là người yêu cầu task?
- Action chạy bằng user identity hay service identity?
- Resource nào sẽ bị thay đổi?
- Permission nào kiểm soát thao tác đó?
- Backend action có thể lấy được trusted caller context hay không?
- Nếu task chạy nền sau khi user rời portal, policy sẽ xử lý principal nào?

### 14.2 Không tin input do template truyền vào

Một template parameter như owner, environment, requestedBy hoặc project là input. Nó không phải bằng chứng authorization.

Action phải xác thực input, lấy caller identity từ context đáng tin cậy nếu có, kiểm tra permission với resource đích và chỉ sau đó mới gọi provider. Nếu action chạy bằng service credentials, policy phải giới hạn service principal theo phạm vi cụ thể.

### 14.3 Worker và scheduler

Job nền có thể không có user session. Không gán quyền của một user tùy ý cho worker bằng cách nhận user ref từ payload. Thiết kế một trong các cách:

- Ghi nhận actor đã yêu cầu action và lưu metadata audit đáng tin cậy.
- Dùng service principal có quyền tối thiểu cho đúng loại task.
- Kiểm tra trạng thái phê duyệt hoặc policy trước khi worker thực hiện side effect.
- Thu hồi hoặc hủy task nếu resource đã đổi trạng thái hoặc quyền không còn hợp lệ.

Đối với thao tác có rủi ro cao như production deployment, có thể cần kiểm tra lại điều kiện ngay trước thời điểm thực thi thực tế, kể cả khi task đã được tạo trước đó.

## 15. Quyền khi gọi hệ thống bên ngoài

Backstage permission chỉ kiểm soát quyết định trong Backstage. Nó không tự động cấp quyền tại GitHub, Jenkins, Kubernetes, Argo CD hoặc cloud provider.

Ví dụ Backstage cho phép user trigger deployment. Backend có thể dùng service account để gọi Argo CD. Khi đó cần kiểm soát hai lớp:

1. Backstage policy xác định user có được trigger deployment cụ thể không.
2. Argo CD token/service account chỉ được phép thao tác đúng application/environment cần thiết.

Nếu mọi user đều dùng chung một token quyền admin, plugin backend có thể trở thành confused deputy: user quyền thấp lợi dụng quyền rộng của backend để thực hiện thao tác vượt quá phạm vi được phép.

### 15.1 Dùng credential tối thiểu

- Tách service account theo integration hoặc môi trường.
- Chỉ cấp permission cần thiết cho operation.
- Giới hạn namespace, project, repository hoặc application.
- Không dùng credential production cho thao tác thử nghiệm.
- Rotate và revoke credential định kỳ.
- Không trả token hoặc upstream response chứa secret về frontend.

### 15.2 Authorization hai chiều

Backstage policy có thể cho phép, nhưng provider vẫn có thể từ chối vì credential hết hạn, policy thay đổi hoặc resource đã bị khóa. Backend phải xử lý lỗi upstream và không báo thành công khi operation chưa được chấp nhận.

Ngược lại, provider token có quyền rộng không thay thế Backstage policy. Backend phải kiểm tra caller trước khi dùng service credential.

## 16. Xử lý lỗi và trạng thái

Các kết quả cần được phân biệt rõ:

| Tình huống | Cách xử lý thường gặp |
|---|---|
| Không có hoặc credentials không hợp lệ | Authentication error, thường là HTTP 401 |
| Caller đã xác thực nhưng bị DENY | NotAllowedError, thường trả HTTP 403 |
| Resource không tồn tại | HTTP 404 theo chính sách endpoint |
| Payload sai | InputError, thường trả HTTP 400 |
| Permission service không khả dụng | Fail closed; không thực hiện side effect |
| Provider bên ngoài từ chối | Trả lỗi upstream phù hợp và ghi correlation ID |
| Operation được chấp nhận nhưng chạy nền | HTTP 202 và operation/task ID |
| Operation hoàn tất | Trả trạng thái cuối cùng từ service |

Không chuyển lỗi permission service thành ALLOW để giữ portal hoạt động. Với action có side effect, nếu không xác định được quyết định authorization thì không thực hiện action.

Tránh trả thông tin quá chi tiết về resource mà caller không được phép nhìn thấy. Ví dụ, policy có thể không tiết lộ một deployment production có tồn tại hay không.

## 17. Audit và chống race condition

Permission check diễn ra tại một thời điểm. Resource có thể thay đổi giữa lúc kiểm tra và lúc side effect bắt đầu.

Ví dụ:

1. User được phép trigger deployment vì đang là owner.
2. Owner của deployment được thay đổi.
3. Worker tiếp tục thực hiện trigger bằng trạng thái cũ.

Với action nhạy cảm, cân nhắc:

- Đọc resource và kiểm tra version/state trước khi mutate.
- Thực hiện authorization và update trong transaction hoặc cơ chế khóa phù hợp.
- Kiểm tra lại state ngay trước external side effect.
- Dùng idempotency key để tránh trigger trùng khi client retry.
- Hạn chế khoảng thời gian giữa authorize và side effect.
- Ghi lại actor, resource ref, permission, decision, timestamp và operation ID.

Audit record không nên chứa access token, API key, private key hoặc raw request body có dữ liệu nhạy cảm.

## 18. Kiểm thử permission tại điểm thực thi

Không chỉ kiểm tra frontend button có bị disable. Hãy gọi trực tiếp backend route để chứng minh authorization được enforce.

### 18.1 Ma trận kiểm thử cơ bản

| Caller | Resource | Permission | Kết quả mong đợi |
|---|---|---|---|
| Owner | Deployment staging của mình | trigger | ALLOW |
| Non-owner | Deployment staging của team khác | trigger | DENY |
| Platform engineer | Deployment trong phạm vi được giao | trigger | ALLOW theo policy |
| Developer | Deployment production ngoài phạm vi | trigger | DENY |
| Anonymous caller | Bất kỳ deployment nào | trigger | Authentication failure |
| Service principal không có scope | Deployment bất kỳ | trigger | DENY |
| Owner | Resource không tồn tại | trigger | Không thực thi; trả 404 hoặc lỗi tương ứng |
| Caller bất kỳ | Tạo deployment mới | create | Theo basic permission policy |

### 18.2 Kiểm thử bằng HTTP request trực tiếp

Dùng user token của môi trường test:

```bash
curl -i -X POST \
  "http://localhost:7007/api/deployment/deployments/payments-staging/trigger" \
  -H "Authorization: Bearer TEST_USER_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{}'
```

Lặp lại với token của owner, token của non-owner, token không có group membership, request không có token, resource ref không tồn tại, policy trả DENY và permission service không khả dụng.

Không dùng token production trong ví dụ hoặc ghi token thật vào shell history, issue hay log.

### 18.3 Kiểm thử unit/integration ở backend

Mock HttpAuthService và PermissionsService để kiểm tra handler:

- ALLOW: service được gọi đúng một lần.
- DENY: service không được gọi.
- Conditional decision cho resource: framework phải trả definitive result trước khi side effect chạy.
- Permission service throw error: handler không gọi service.
- Caller không hợp lệ: không thực hiện mutation.
- Retry request: idempotency logic ngăn side effect lặp ngoài ý muốn.

Kiểm tra audit được ghi cho cả thành công và từ chối, nhưng không chứa secret.

### 18.4 Kiểm thử policy và condition

Với custom rule:

- apply cho kết quả đúng với resource thật.
- toQuery tạo filter tương đương.
- getResources trả đúng thứ tự và undefined cho resource không tồn tại.
- Conditional decision chỉ được tạo cho resource permission.
- User không có identity hợp lệ không nhận điều kiện owner rỗng mà vô tình được phép.

## 19. Lỗi thường gặp và cách xử lý

| Hiện tượng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| UI ẩn button nhưng API vẫn thực thi | Backend route không kiểm tra permission | Thêm authorize ngay trước side effect |
| Policy trả DENY nhưng action vẫn chạy | Handler bỏ qua decision | Bắt buộc kiểm tra kết quả trước khi gọi service |
| Mọi user đều được phép | Allow-all policy còn hoạt động hoặc custom policy fallback ALLOW | Kiểm tra policy module và deny-by-default |
| Permission không được nhận diện | Chưa đăng ký với permissionsRegistry | Dùng addPermissions hoặc addResourceType đúng loại |
| Resource permission luôn DENY | Sai resource type, resourceRef hoặc getResources | Đối chiếu ID, resource ref và registry |
| Owner bị từ chối | Identity resolver/group membership hoặc owner ref không đồng nhất | Kiểm tra user entity ref và owner field |
| Danh sách trả cả resource ngoài quyền | Backend không áp dụng conditional filter | Dùng authorizeConditional và filter ở data layer |
| Danh sách trống dù policy cho phép | toQuery không khớp schema/filter của data layer | So sánh logic apply và toQuery |
| Permission service lỗi nhưng action vẫn chạy | Handler fail-open | Chặn side effect khi không có decision hợp lệ |
| User có thể giả mạo owner | Backend tin ownerRef hoặc requestedBy từ body | Lấy identity từ credentials và resource từ backend |
| Background task dùng nhầm quyền user | Không phân biệt user principal và service principal | Thiết kế actor context và service policy rõ ràng |
| Upstream chấp nhận action quá rộng | Shared token có quyền admin | Thu hẹp service account và kiểm tra Backstage policy |
| Retry gây nhiều deployment | Không có idempotency hoặc kiểm tra trạng thái | Dùng idempotency key và state transition guard |
| User truy cập URL trực tiếp được | Chỉ bảo vệ route/page ở frontend | Enforce permission ở backend handler |
| Audit thiếu thông tin | Chỉ log status mà không có actor/resource/operation ID | Ghi structured audit với dữ liệu không nhạy cảm |

## 20. Bài thực hành: bảo vệ thao tác Trigger Deployment

### Bối cảnh

DEVOPS_BACKSTAGE có plugin deployment hiển thị deployment của các Component. Team Platform yêu cầu service owner được trigger deployment staging cho resource họ sở hữu. Developer khác chỉ được xem trạng thái. Production deployment cần policy riêng và không nằm trong quyền mặc định.

### Phần A — Định nghĩa permission

1. Tạo deployment-common/src/permissions.ts.
2. Khai báo deployment.create, deployment.read và deployment.trigger.
3. Gắn resourceType cho quyền đọc và trigger.
4. Export permission definitions từ common package.

### Phần B — Đăng ký resource type

1. Tạo deploymentResourceRef.
2. Viết rule isDeploymentOwner.
3. Đăng ký deploymentTriggerPermission và rules qua addResourceType.
4. Cung cấp getResources để tải deployment theo resource ID.
5. Đăng ký basic permission deploymentCreatePermission bằng addPermissions.

### Phần C — Viết policy

1. Lấy userEntityRef từ UserInfoService.
2. Trả conditional decision cho deploymentTriggerPermission.
3. Chỉ cho phép owner của resource.
4. Trả DENY cho permission không được policy xử lý.
5. Xác minh group membership đã được resolve nếu policy cần quyền theo team.

### Phần D — Enforce tại route

1. Tạo endpoint POST /deployments/:deploymentId/trigger.
2. Lấy credentials bằng httpAuth.credentials.
3. Gọi permissions.authorize với permission và resourceRef.
4. Từ chối nếu kết quả không phải ALLOW.
5. Sau đó mới gọi deploymentService.trigger.
6. Lấy actor từ trusted credentials để ghi audit.
7. Trả operation ID và trạng thái accepted.

### Phần E — Frontend và kiểm thử

1. Dùng usePermission để disable button khi user không được phép.
2. Gọi API trực tiếp bằng token owner và non-owner.
3. Xác minh non-owner bị từ chối ở backend.
4. Thử thiếu token và token không hợp lệ.
5. Thử resource không tồn tại.
6. Giả lập permission service lỗi và xác minh không có deployment được trigger.
7. Kiểm tra audit log và idempotency khi gửi lại request.

### Tiêu chí hoàn thành

- Phân biệt authentication và authorization.
- Định nghĩa basic permission và resource permission đúng mục đích.
- Đăng ký permission/resource type với registry.
- Backend lấy credentials từ HttpAuthService.
- Backend kiểm tra permission trước khi side effect xảy ra.
- Resource permission dùng đúng resource ref.
- Conditional rule có apply và toQuery tương đương.
- Collection endpoint lọc dữ liệu ở data layer.
- Policy xử lý unknown permission theo deny-by-default.
- Frontend check chỉ cải thiện UX.
- Scaffolder/background task có actor/service identity rõ ràng.
- Provider credential có quyền tối thiểu.
- Có audit, idempotency và kiểm thử direct API.

### Câu hỏi tự kiểm tra

1. Vì sao authentication thành công chưa đủ để cho phép trigger deployment?
2. Vì sao ẩn button không bảo vệ được backend route?
3. Basic permission khác resource permission ở điểm nào?
4. Khi nào dùng authorize và khi nào dùng authorizeConditional?
5. resourceRef được dùng để làm gì?
6. Vì sao getResources phải trả đúng thứ tự resource refs?
7. apply và toQuery cần tương đương như thế nào?
8. Ai chịu trách nhiệm đưa ra policy decision và ai enforce?
9. Vì sao không được tin requestedBy từ request body?
10. Khi nào cần kiểm tra quyền lại trong background task?
11. Vì sao shared service token có thể tạo confused deputy?
12. Làm thế nào để kiểm thử chắc chắn rằng DENY không tạo side effect?

## 21. Tài liệu tham khảo

- [Backstage — Permissions Overview](https://backstage.io/docs/permissions/overview/)
- [Backstage — Permission Concepts](https://backstage.io/docs/permissions/concepts/)
- [Backstage — Getting Started with Permissions](https://backstage.io/docs/permissions/getting-started/)
- [Backstage — Writing a Permission Policy](https://backstage.io/docs/permissions/writing-a-policy/)
- [Backstage — Integrating with the Permission Framework](https://backstage.io/docs/next/golden-path/plugins/integrations/permissions/)
- [Backstage — Permissions Service](https://backstage.io/docs/backend-system/core-services/permissions/)
- [Backstage — Adding a Basic Permission Check](https://backstage.io/docs/permissions/plugin-authors/02-adding-a-basic-permission-check/)
- [Backstage — Adding a Resource Permission Check](https://backstage.io/docs/permissions/plugin-authors/03-adding-a-resource-permission-check/)
- [Backstage — Authorizing Access to Paginated Data](https://backstage.io/docs/permissions/plugin-authors/04-authorizing-access-to-paginated-data/)
- [Backstage — Frontend Components with Authorization](https://backstage.io/docs/permissions/plugin-authors/05-frontend-authorization/)
- [Backstage — usePermission API](https://backstage.io/api/stable/functions/_backstage_plugin-permission-react.usePermission.html)

> **Lưu ý phiên bản:** Permission Framework, core services và plugin permission integrations có thể thay đổi theo phiên bản Backstage. Đối chiếu API reference và tài liệu của đúng phiên bản package đang cài. Các ví dụ route và resource rules trong bài là mẫu để tổ chức theo use case deployment; cần thay kiểu resource, data layer và policy theo hệ thống thực tế. Bài này tập trung vào kiểm tra permission tại điểm thực thi; chưa thực hiện vòng Content QA chuyên môn.

