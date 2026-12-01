# Kiểm thử policy với trường hợp cho phép, từ chối và điều kiện

> **Chương: Kiểm thử.** Trong **DEVOPS_BACKSTAGE**, permission policy có thể cho phép tạo deployment, từ chối thao tác của người không thuộc team Platform, hoặc trả về điều kiện để chỉ owner được trigger deployment trên resource của họ. Một bài test chỉ gọi PermissionPolicy.handle chưa chứng minh plugin đã bảo vệ API; một bài test chỉ gọi route với mock ALLOW cũng chưa chứng minh policy đưa ra quyết định đúng. Bài này xây dựng chiến lược kiểm thử từ policy, resource rules, Permission Framework đến backend route, với các trường hợp ALLOW, DENY và CONDITIONAL.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt policy decision với enforcement ở backend plugin.
2. Giải thích ý nghĩa của ALLOW, DENY và CONDITIONAL.
3. Hiểu dữ liệu mà PermissionPolicy.handle nhận và trả về.
4. Viết unit test cho policy theo user, group và permission.
5. Kiểm thử anonymous caller, permission không nhận diện và lỗi identity lookup.
6. Kiểm thử resource rule bằng apply và toQuery.
7. Kiểm tra conditional decision gắn đúng plugin và resource type.
8. Phân biệt PermissionsService.authorize với authorizeConditional.
9. Kiểm thử getResources, resource không tồn tại và thứ tự resource.
10. Dùng mockServices.permissions, mockCredentials và startTestBackend.
11. Kiểm thử route để chắc chắn DENY không tạo side effect.
12. Kiểm thử collection query để không lộ resource ngoài quyền.
13. Xây dựng integration test kiểm tra policy module thực sự được nạp.
14. Thiết kế ma trận kiểm thử và đưa các trường hợp bảo mật vào CI.

## 2. Ba quyết định và ý nghĩa của chúng

Backstage Permission Framework có ba kết quả policy chính:

| Kết quả | Ý nghĩa | Cách plugin xử lý |
|---|---|---|
| ALLOW | Policy cho phép hành động | Có thể tiếp tục nếu các kiểm tra nghiệp vụ khác cũng hợp lệ |
| DENY | Policy từ chối hành động | Chặn request; không thực hiện side effect |
| CONDITIONAL | Policy cho phép nếu điều kiện trên resource được thỏa mãn | Plugin phải áp dụng điều kiện trên resource hoặc chuyển thành filter truy vấn |

CONDITIONAL chỉ dùng với resource permission. Basic permission không gắn với resource cụ thể nên policy phải trả ALLOW hoặc DENY.

### 2.1 Policy decision không phải enforcement

Permission policy quyết định ai được phép làm gì. Backend plugin chịu trách nhiệm enforce kết quả đó tại route hoặc service thực thi hành động.

Ví dụ:

- Policy trả DENY cho deployment.trigger.
- Route gọi permissions.authorize.
- Permission service trả quyết định cuối cùng.
- Route ném NotAllowedError và không gọi deploymentService.trigger.

Nếu route bỏ qua kết quả, policy đúng vẫn không bảo vệ được hành động. Nếu route được test bằng mock ALLOW nhưng policy thực tế luôn trả ALLOW, test route đó cũng chưa chứng minh policy an toàn.

### 2.2 CONDITIONAL không có nghĩa là ALLOW toàn bộ

Giả sử policy trả điều kiện isDeploymentOwner(ownerRefs). Điều này có nghĩa resource chỉ được phép nếu ownerRef của nó thuộc danh sách owner claims của caller.

Plugin phải áp dụng rule lên resource thật hoặc chuyển condition thành database filter. Nếu handler nhận CONDITIONAL rồi trả toàn bộ danh sách, hệ thống có thể lộ dữ liệu.

## 3. Hiểu đúng contract của PermissionPolicy

PermissionPolicy có phương thức:

```ts
handle(
  request: PolicyQuery,
  user?: PolicyQueryUser,
): Promise<PolicyDecision>;
```

PolicyQuery chứa permission cần authorize. Nó không chứa resourceRef của một resource cụ thể. Resource loading và áp dụng rule thuộc trách nhiệm của plugin cùng Permission Framework.

PolicyQueryUser có thể không tồn tại, ví dụ anonymous principal. Trong API hiện hành, user context có credentials và info; info là trường deprecated. Khi cần user entity ref hoặc group ownership claims, ưu tiên dùng UserInfoService.getUserInfo(user.credentials) để lấy thông tin theo credentials.

### 3.1 Những điều policy cần kiểm tra

- Permission object có đúng là permission mà policy xử lý không?
- Caller có tồn tại không?
- User có thuộc group hoặc sở hữu entity cần thiết không?
- Permission là basic hay resource permission?
- Policy có trả conditional decision đúng resource type không?
- Permission không nhận diện được xử lý thế nào?
- Identity lookup lỗi thì hành vi có fail closed không?

### 3.2 Những điều policy không tự kiểm tra

Policy không tự tải resource từ database và không tự thực hiện mutation. Với conditional permission, policy chỉ mô tả điều kiện. Plugin phải đăng ký resource type, rules, getResources và enforce kết quả trong route.

## 4. Xây dựng ví dụ kiểm thử cho DEVOPS_BACKSTAGE

Dùng plugin deployment với hai permission:

- deployment.create: basic permission, chỉ nhóm group:default/platform-engineers được tạo deployment.
- deployment.trigger: resource permission, chỉ owner của deployment được trigger.

Resource có cấu trúc đơn giản:

```ts
export interface Deployment {
  id: string;
  entityRef: string;
  ownerRef: string;
  environment: 'development' | 'staging' | 'production';
}
```

Permission definitions được export từ package common:

```ts
import { createPermission } from '@backstage/plugin-permission-common';

export const DEPLOYMENT_RESOURCE_TYPE = 'deployment';

export const deploymentCreatePermission = createPermission({
  name: 'deployment.create',
  attributes: { action: 'create' },
});

export const deploymentTriggerPermission = createPermission({
  name: 'deployment.trigger',
  attributes: { action: 'update' },
  resourceType: DEPLOYMENT_RESOURCE_TYPE,
});
```

Ví dụ này dùng group ownership claims mà identity resolver đưa vào Backstage user context. Trong production, phải bảo đảm resolver tạo đúng user entity ref và ownership refs.

## 5. Viết policy có đủ ba nhánh ALLOW, DENY và CONDITIONAL

Rule owner nhận danh sách ownership refs của caller. Resource được phép nếu ownerRef của nó khớp một trong các refs đó.

### 5.1 Resource rule

```ts
import {
  createPermissionResourceRef,
  createPermissionRule,
} from '@backstage/plugin-permission-node';
import * as z from 'zod';

export const deploymentResourceRef =
  createPermissionResourceRef<
    Deployment,
    { ownerRefs: string[] }
  >().with({
    pluginId: 'deployment',
    resourceType: DEPLOYMENT_RESOURCE_TYPE,
  });

export const isDeploymentOwner = createPermissionRule({
  name: 'IS_DEPLOYMENT_OWNER',
  description: 'Allow owners of a deployment to trigger it',
  resourceRef: deploymentResourceRef,
  paramsSchema: z.object({
    ownerRefs: z.array(z.string()),
  }),
  apply(resource, { ownerRefs }) {
    return ownerRefs.includes(resource.ownerRef);
  },
  toQuery({ ownerRefs }) {
    return {
      property: 'ownerRef',
      values: ownerRefs,
    };
  },
});

export const deploymentRules = {
  isDeploymentOwner,
};
```

apply đánh giá một resource đã được tải. toQuery biểu diễn cùng điều kiện thành filter để data layer truy vấn. Hai cách đánh giá phải có logic tương đương.

### 5.2 Export condition helpers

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

Policy module sử dụng hai helper này để tạo conditional decision có đúng pluginId và resourceType.

### 5.3 Policy implementation

```ts
import type { UserInfoService } from '@backstage/backend-plugin-api';
import {
  AuthorizeResult,
  isPermission,
} from '@backstage/plugin-permission-common';
import type { PolicyDecision } from '@backstage/plugin-permission-common';
import type {
  PermissionPolicy,
  PolicyQuery,
  PolicyQueryUser,
} from '@backstage/plugin-permission-node';
import {
  deploymentCreatePermission,
  deploymentTriggerPermission,
} from '@internal/plugin-deployment-common';
import {
  createDeploymentConditionalDecision,
  deploymentConditions,
} from '@internal/plugin-deployment-backend';

const PLATFORM_GROUP = 'group:default/platform-engineers';

export class DeploymentPermissionPolicy implements PermissionPolicy {
  constructor(private readonly userInfo: UserInfoService) {}

  async handle(
    request: PolicyQuery,
    user?: PolicyQueryUser,
  ): Promise<PolicyDecision> {
    if (isPermission(request.permission, deploymentCreatePermission)) {
      if (!user) {
        return { result: AuthorizeResult.DENY };
      }

      const { ownershipEntityRefs } =
        await this.userInfo.getUserInfo(user.credentials);

      return {
        result: ownershipEntityRefs.includes(PLATFORM_GROUP)
          ? AuthorizeResult.ALLOW
          : AuthorizeResult.DENY,
      };
    }

    if (isPermission(request.permission, deploymentTriggerPermission)) {
      if (!user) {
        return { result: AuthorizeResult.DENY };
      }

      const { ownershipEntityRefs } =
        await this.userInfo.getUserInfo(user.credentials);

      return createDeploymentConditionalDecision(
        request.permission,
        deploymentConditions.isDeploymentOwner({
          ownerRefs: ownershipEntityRefs,
        }),
      );
    }

    return { result: AuthorizeResult.DENY };
  }
}
```

Trong ví dụ:

- deployment.create trả ALLOW cho Platform Engineers và DENY cho caller còn lại.
- deployment.trigger trả DENY nếu không có user; nếu có user thì trả CONDITIONAL.
- Permission không được policy nhận diện trả DENY.
- Nếu UserInfoService lỗi, policy không tự chuyển thành ALLOW.

### 5.4 Vì sao dùng isPermission?

isPermission vừa kiểm tra permission object, vừa giúp TypeScript thu hẹp kiểu permission. Điều này quan trọng khi gọi createDeploymentConditionalDecision, vì helper chỉ chấp nhận resource permission tương thích với resource type.

## 6. Lập test pyramid cho permission

Nên chia kiểm thử thành các lớp, mỗi lớp trả lời một câu hỏi khác nhau:

```mermaid
flowchart TD
  UNIT["Unit: PermissionPolicy.handle"] --> RULE["Unit: apply / toQuery"]
  RULE --> SERVICE["Framework: authorize / authorizeConditional"]
  SERVICE --> ROUTE["Backend route: side effect enforcement"]
  ROUTE --> FULL["Integration: permission backend + policy module"]
  FULL --> E2E["E2E: user identity and real portal flow"]
```

| Lớp test | Câu hỏi | Công cụ |
|---|---|---|
| Policy unit | Policy có trả đúng decision theo permission và user không? | Jest, mockCredentials, mockServices.userInfo |
| Rule unit | Rule có đúng với resource và query filter không? | Jest |
| Framework/service | Condition có được đánh giá đúng trên resource không? | Permission service hoặc Permission Framework test harness |
| Backend route | DENY có chặn side effect không? | startTestBackend, supertest, mockServices.permissions |
| Full integration | Policy module, permission registry và backend có được wiring đúng không? | Test backend tích hợp Permission Framework |
| E2E | User thật có thấy và thực hiện đúng thao tác trong portal không? | Browser E2E |

Không dùng một loại test để thay thế toàn bộ các lớp còn lại.

## 7. Unit test cho ALLOW và DENY

### 7.1 Chuẩn bị test user và policy

Dùng mockCredentials và mockServices.userInfo thay vì tự tạo credentials giả tùy ý:

```ts
import {
  mockCredentials,
  mockServices,
} from '@backstage/backend-test-utils';
import {
  AuthorizeResult,
} from '@backstage/plugin-permission-common';
import { createPermission } from '@backstage/plugin-permission-common';
import type {
  PolicyQuery,
  PolicyQueryUser,
} from '@backstage/plugin-permission-node';

const alexCredentials = mockCredentials.user();

const alexPolicyUser: PolicyQueryUser = {
  credentials: alexCredentials,
  info: {
    userEntityRef: 'user:default/alex',
    ownershipEntityRefs: [
      'user:default/alex',
      'group:default/platform-engineers',
    ],
  },
};

const platformUserInfo = mockServices.userInfo({
  userEntityRef: 'user:default/alex',
  ownershipEntityRefs: [
    'user:default/alex',
    'group:default/platform-engineers',
  ],
});

const platformPolicy = new DeploymentPermissionPolicy(platformUserInfo);
```

info trong fixture tồn tại để thỏa mãn kiểu PolicyQueryUser của một số phiên bản; policy ở ví dụ trên lấy ownership claims qua UserInfoService từ credentials. Kiểm tra kiểu hiện hành của package đang dùng nếu Backstage thay đổi contract này.

### 7.2 ALLOW cho Platform Engineer

```ts
it('allows Platform Engineers to create deployments', async () => {
  const request: PolicyQuery = {
    permission: deploymentCreatePermission,
  };

  await expect(
    platformPolicy.handle(request, alexPolicyUser),
  ).resolves.toEqual({
    result: AuthorizeResult.ALLOW,
  });
});
```

Test này chứng minh policy nhận đúng permission và đọc ownership claims của caller để cho phép thao tác.

### 7.3 DENY cho developer không thuộc Platform

```ts
it('denies deployment creation to users outside Platform', async () => {
  const userInfo = mockServices.userInfo({
    userEntityRef: 'user:default/sam',
    ownershipEntityRefs: ['user:default/sam'],
  });

  const policy = new DeploymentPermissionPolicy(userInfo);

  const user: PolicyQueryUser = {
    credentials: mockCredentials.user(),
    info: {
      userEntityRef: 'user:default/sam',
      ownershipEntityRefs: ['user:default/sam'],
    },
  };

  await expect(
    policy.handle(
      { permission: deploymentCreatePermission },
      user,
    ),
  ).resolves.toEqual({
    result: AuthorizeResult.DENY,
  });
});
```

### 7.4 DENY cho anonymous caller

```ts
it('denies deployment creation without a user identity', async () => {
  await expect(
    platformPolicy.handle(
      { permission: deploymentCreatePermission },
      undefined,
    ),
  ).resolves.toEqual({
    result: AuthorizeResult.DENY,
  });
});
```

Không giả định user luôn tồn tại. Policy phải có hành vi rõ ràng cho anonymous principal.

### 7.5 DENY cho permission không nhận diện

```ts
it('denies permissions that the policy does not handle', async () => {
  const unknownPermission = createPermission({
    name: 'deployment.admin',
    attributes: { action: 'update' },
  });

  await expect(
    platformPolicy.handle(
      { permission: unknownPermission },
      alexPolicyUser,
    ),
  ).resolves.toEqual({
    result: AuthorizeResult.DENY,
  });
});
```

Test unknown permission giúp phát hiện nhánh fallback ALLOW nguy hiểm. Khi plugin bổ sung permission mới, policy không nên vô tình mở quyền đó cho mọi caller.

## 8. Unit test cho CONDITIONAL

### 8.1 Kiểm tra policy tạo conditional decision

CONDITIONAL là kết quả của policy, chưa phải kết luận rằng caller được trigger một deployment cụ thể.

```ts
it('returns an owner condition for deployment trigger', async () => {
  const decision = await platformPolicy.handle(
    { permission: deploymentTriggerPermission },
    alexPolicyUser,
  );

  expect(decision).toMatchObject({
    result: AuthorizeResult.CONDITIONAL,
    pluginId: 'deployment',
    resourceType: DEPLOYMENT_RESOURCE_TYPE,
  });
});
```

Không chỉ kiểm tra result. Hãy kiểm tra pluginId và resourceType để phát hiện condition được tạo cho sai resource type.

### 8.2 Kiểm tra điều kiện được tạo từ ownership claims

Tạo thêm một policy user chỉ có quyền sở hữu một team khác. Policy phải tạo condition dựa trên claims trả về bởi UserInfoService, không lấy group từ một field do client tự gửi.

Có thể kiểm tra rule trực tiếp ở lớp tiếp theo. Không cần phụ thuộc vào cấu trúc nội bộ đã serialize của PermissionCriteria nếu contract công khai chỉ yêu cầu result, pluginId, resourceType và condition tương thích.

### 8.3 DENY khi không có user

```ts
it('does not create an empty owner condition for anonymous callers', async () => {
  const decision = await platformPolicy.handle(
    { permission: deploymentTriggerPermission },
    undefined,
  );

  expect(decision).toEqual({
    result: AuthorizeResult.DENY,
  });
});
```

Không tạo conditional rule với danh sách owner rỗng cho anonymous user rồi dựa vào data layer để đoán hành vi. Trả DENY ngay khi không có principal hợp lệ sẽ rõ ràng và dễ kiểm thử hơn.

## 9. Kiểm thử lỗi identity và fail-closed

Policy có thể cần gọi UserInfoService hoặc một dịch vụ membership bên ngoài. Nếu dịch vụ đó lỗi, test phải xác nhận policy không tự mở quyền.

```ts
it('does not allow when user information lookup fails', async () => {
  const userInfo = mockServices.userInfo.mock({
    getUserInfo: jest.fn().mockRejectedValue(
      new Error('identity service unavailable'),
    ),
  });

  const policy = new DeploymentPermissionPolicy(userInfo);

  await expect(
    policy.handle(
      { permission: deploymentCreatePermission },
      alexPolicyUser,
    ),
  ).rejects.toThrow('identity service unavailable');
});
```

Có thể chuẩn hóa lỗi theo convention của policy module, nhưng không được bắt lỗi rồi trả ALLOW để giữ hệ thống hoạt động.

Các trường hợp nên có test riêng:

- Credentials không phải user principal.
- UserInfo lookup timeout.
- User không còn trong Catalog hoặc group membership chưa đồng bộ.
- Ownership claims rỗng.
- Identity resolver trả claims sai namespace.
- User entity ref và ownership refs không nhất quán.

## 10. Kiểm thử resource rules bằng apply và toQuery

Rule là nơi điều kiện được đánh giá trên dữ liệu. Cần kiểm tra cả đường in-memory và đường database query.

### 10.1 Test apply cho owner và non-owner

```ts
describe('isDeploymentOwner rule', () => {
  const deployment: Deployment = {
    id: 'payments-staging',
    entityRef: 'component:default/payments-api',
    ownerRef: 'group:default/platform-engineers',
    environment: 'staging',
  };

  it('matches a resource owned by one of the caller claims', () => {
    expect(
      isDeploymentOwner.apply(deployment, {
        ownerRefs: [
          'user:default/alex',
          'group:default/platform-engineers',
        ],
      }),
    ).toBe(true);
  });

  it('rejects a resource outside the caller ownership claims', () => {
    expect(
      isDeploymentOwner.apply(deployment, {
        ownerRefs: ['user:default/sam'],
      }),
    ).toBe(false);
  });
});
```

### 10.2 Test toQuery

```ts
it('translates the owner condition into a database filter', () => {
  expect(
    isDeploymentOwner.toQuery({
      ownerRefs: [
        'user:default/alex',
        'group:default/platform-engineers',
      ],
    }),
  ).toEqual({
    property: 'ownerRef',
    values: [
      'user:default/alex',
      'group:default/platform-engineers',
    ],
  });
});
```

### 10.3 Kiểm tra tính tương đương

Với một tập fixture deployments, chạy cùng bộ owner refs qua:

1. apply trên từng deployment.
2. toQuery trong repository/data layer.
3. So sánh tập ID trả về từ hai cách.

Ví dụ, nếu apply chỉ cho phép deployment do Platform sở hữu, query filter phải trả đúng tập deployment đó. Nếu hai kết quả khác nhau, người dùng có thể thấy kết quả khác nhau tùy endpoint đang tải resource trực tiếp hay truy vấn database.

Các edge cases cần kiểm tra:

- ownerRefs rỗng.
- Resource không có ownerRef.
- Owner là user entity.
- Owner là group entity.
- Có nhiều ownership claims.
- Entity refs được canonicalize nhất quán.
- Resource thuộc tenant hoặc namespace khác.

## 11. Kiểm thử getResources và resource registration

Plugin đăng ký resource type qua permissionsRegistry.addResourceType. Framework dùng getResources để tải resource khi cần đánh giá conditional decision.

### 11.1 Kiểm tra thứ tự resource refs

Nếu request gồm ba refs, getResources phải trả ba phần tử đúng thứ tự. Resource không tồn tại phải có giá trị undefined ở đúng vị trí.

Tách callback tải resource thành helper để có thể kiểm thử thứ tự và lỗi not-found độc lập:

```ts
import { NotFoundError } from '@backstage/errors';

async function loadResourcesInOrder(
  resourceRefs: string[],
  getById: (ref: string) => Promise<Deployment>,
): Promise<Array<Deployment | undefined>> {
  return Promise.all(
    resourceRefs.map(async ref => {
      try {
        return await getById(ref);
      } catch (error) {
        if (error instanceof NotFoundError) {
          return undefined;
        }
        throw error;
      }
    }),
  );
}
```

```ts
it('loads resources in the same order as requested', async () => {
  const resourceRefs = [
    'payments-staging',
    'orders-staging',
    'missing-deployment',
  ];

  const getById = jest.fn()
    .mockResolvedValueOnce({ id: 'payments-staging' })
    .mockResolvedValueOnce({ id: 'orders-staging' })
    .mockRejectedValueOnce(new NotFoundError('Missing deployment'));

  const result = await loadResourcesInOrder(resourceRefs, getById);

  expect(result).toEqual([
    expect.objectContaining({ id: 'payments-staging' }),
    expect.objectContaining({ id: 'orders-staging' }),
    undefined,
  ]);
  expect(getById.mock.calls.map(([ref]) => ref)).toEqual(resourceRefs);
});
```

Chỉ chuyển lỗi not-found thành undefined. Không nuốt lỗi database, timeout hoặc lỗi hệ thống thành resource missing vì điều đó có thể làm sai kết quả authorization.

### 11.2 Kiểm tra resource type và rules được đăng ký

Trong plugin integration test, xác minh:

- Resource ref có pluginId đúng.
- resourceType trùng với permission definition.
- deploymentTriggerPermission được đăng ký.
- isDeploymentOwner nằm trong ruleset.
- getResources trả đúng dữ liệu cho framework.

Nếu đăng ký sai resource type, conditional decision có thể không được áp dụng bởi plugin mà bạn mong đợi.

## 12. Phân biệt authorize và authorizeConditional khi kiểm thử

Hai API này phục vụ hai tình huống khác nhau.

| API | Đầu vào | Kết quả | Dùng để test |
|---|---|---|---|
| authorize | Permission; resource permission có thể kèm resourceRef | Quyết định cuối cùng ALLOW/DENY | Một hành động trên một resource cụ thể |
| authorizeConditional | Resource permission cho truy vấn hoặc tập resource | ALLOW, DENY hoặc CONDITIONAL | Collection endpoint và database filtering |

### 12.1 authorize cho một resource

Khi gọi authorize với resourceRef, framework tải resource và đánh giá conditional rule để trả quyết định cuối cùng cho handler.

Test tối thiểu:

- Owner của payments-staging nhận ALLOW.
- Non-owner nhận DENY.
- Resource không tồn tại không được phép thực hiện mutation.
- Resource ở production vẫn tuân theo điều kiện môi trường riêng nếu policy yêu cầu.

### 12.2 authorizeConditional cho collection

Khi endpoint trả nhiều deployment, policy có thể trả CONDITIONAL. Handler phải chuyển condition thành filter cho data layer.

Test cần chứng minh:

- Caller nhận đúng condition.
- Query layer chỉ trả deployments phù hợp.
- totalItems phản ánh tập dữ liệu được phép.
- Pagination không bỏ qua hoặc đưa thêm resource ngoài quyền.
- Sorting không làm rò rỉ dữ liệu qua metadata hoặc count.
- Caller có ALLOW được xử lý theo đúng policy của endpoint.
- Caller có DENY không nhận danh sách.

Không test chỉ bằng cách kiểm tra decision.result === CONDITIONAL; phải kiểm tra dữ liệu cuối cùng mà API trả về.

## 13. Kiểm thử route với mockServices.permissions

@backstage/backend-test-utils cung cấp mockServices.permissions với các cách dùng khác nhau:

- mockServices.permissions({ result: 'ALLOW' }) hoặc DENY tạo functional mock trả một kết quả thống nhất.
- mockServices.permissions.mock({...}) tạo Jest mock để cấu hình từng lần gọi và kiểm tra interaction.
- mockServices.permissions.factory({...}) cung cấp service factory cho startTestBackend.

Dùng mock service để kiểm tra route enforcement. Lưu ý: mock permission service không chạy policy thật, vì vậy nó không thay thế policy unit tests.

### 13.1 DENY phải chặn side effect

Ví dụ test backend route:

```ts
import {
  mockCredentials,
  mockServices,
  startTestBackend,
} from '@backstage/backend-test-utils';
import { AuthorizeResult } from '@backstage/plugin-permission-common';
import request from 'supertest';

it('does not trigger a deployment when authorization denies', async () => {
  const permissions = mockServices.permissions.mock({
    authorize: jest.fn().mockResolvedValue([
      { result: AuthorizeResult.DENY },
    ]),
  });

  const deploymentService = createMockDeploymentService();

  const { server } = await startTestBackend({
    features: [
      deploymentPlugin(),
      permissions,
      mockServices.httpAuth.factory({
        defaultCredentials: mockCredentials.user(),
      }),
      testDeploymentServiceFactory(deploymentService),
    ],
  });

  const response = await request(server)
    .post('/api/deployment/deployments/payments-staging/trigger')
    .send({});

  expect(response.status).toBe(403);
  expect(deploymentService.trigger).not.toHaveBeenCalled();
});
```

createMockDeploymentService và testDeploymentServiceFactory đại diện cho test double/factory của service mà plugin đang dùng. Hãy thay chúng bằng service ref và factory thực tế trong package của bạn.

### 13.2 ALLOW mới được gọi service

```ts
it('triggers a deployment after authorization allows', async () => {
  const permissions = mockServices.permissions.mock({
    authorize: jest.fn().mockResolvedValue([
      { result: AuthorizeResult.ALLOW },
    ]),
  });

  const deploymentService = createMockDeploymentService();

  const { server } = await startTestBackend({
    features: [
      deploymentPlugin(),
      permissions,
      mockServices.httpAuth.factory({
        defaultCredentials: mockCredentials.user(),
      }),
      testDeploymentServiceFactory(deploymentService),
    ],
  });

  const response = await request(server)
    .post('/api/deployment/deployments/payments-staging/trigger')
    .send({});

  expect(response.status).toBe(202);
  expect(deploymentService.trigger).toHaveBeenCalledTimes(1);
});
```

### 13.3 Kiểm tra permission service được gọi đúng

Ngoài status code, hãy kiểm tra route yêu cầu đúng permission và resource ref:

```ts
expect(permissions.authorize).toHaveBeenCalledWith(
  [
    expect.objectContaining({
      permission: deploymentTriggerPermission,
      resourceRef: 'payments-staging',
    }),
  ],
  expect.objectContaining({
    credentials: expect.anything(),
  }),
);
```

Điều này giúp phát hiện route gọi nhầm permission, bỏ resource ref hoặc dùng credentials không đúng.

### 13.4 Test lỗi permission service

Nếu permissions.authorize throw/reject, route không được gọi deployment service. Kiểm tra lỗi được chuyển thành HTTP error phù hợp với error middleware của backend và không có side effect.

## 14. Kiểm thử collection endpoint và query filtering

Với endpoint GET /deployments, sử dụng authorizeConditional:

```ts
const ownerCondition = deploymentConditions.isDeploymentOwner({
  ownerRefs: ['group:default/platform-engineers'],
});

const permissions = mockServices.permissions.mock({
  authorizeConditional: jest.fn().mockResolvedValue([
    {
      result: AuthorizeResult.CONDITIONAL,
      pluginId: 'deployment',
      resourceType: DEPLOYMENT_RESOURCE_TYPE,
      conditions: ownerCondition,
    },
  ]),
});
```

Sau đó test route với data layer có fixture:

| Deployment | Owner | Có được trả cho Alex? |
|---|---|---|
| payments-staging | group:default/platform-engineers | Có |
| orders-staging | group:default/platform-engineers | Có |
| billing-production | group:default/billing | Không |
| search-staging | user:default/sam | Không |

Test không chỉ assert response có hai item. Hãy xác minh:

- Không có resource bị từ chối trong response.
- totalItems bằng số resource được phép.
- Các trang tiếp theo tiếp tục áp dụng cùng filter.
- Filter được kết hợp đúng với tenant/namespace constraints.
- Không có query branch nào bỏ qua filter khi filter rỗng hoặc malformed.

## 15. Full integration test cho policy module

Unit test policy không chứng minh permission backend đã nạp đúng policy module. Route test dùng mock permission service cũng không chứng minh policy production đang được dùng.

Cần có một integration test hoặc test backend harness nạp các thành phần thực:

1. Permission backend.
2. Custom permission policy module.
3. Deployment backend plugin.
4. Resource type và rules registration.
5. Identity resolver/test credentials.
6. Permission enabled trong test configuration.
7. Không cài allow-all policy module đồng thời với custom policy.

Sau khi backend khởi động:

- Gửi request bằng Platform Engineer identity và xác minh ALLOW.
- Gửi request bằng developer ngoài nhóm và xác minh DENY.
- Gửi request bằng owner và non-owner cho cùng deployment.
- Gọi collection endpoint và xác minh conditional filtering.
- Gọi permission không nhận diện và xác minh deny-by-default.

### 15.1 Test identity resolver và ownership claims

Policy theo group chỉ đúng khi sign-in resolver tạo ownership refs phù hợp. Tạo test identity có:

- User entity ref đúng.
- Group membership chính xác.
- User không thuộc group.
- Group membership bị thiếu.
- User đổi team hoặc bị remove khỏi group.

Không chỉ mock PolicyQueryUser.info rồi kết luận identity resolver production hoạt động. Integration test cần xác minh claims được tạo từ auth flow hoặc user info service thực tế của test environment.

## 16. Ma trận test bắt buộc

Dùng ma trận dưới đây làm baseline cho deployment.create và deployment.trigger.

| Caller | Permission | Resource | Kết quả policy/Framework | Side effect |
|---|---|---|---|---|
| Platform Engineer | create | Chưa có resource | ALLOW | Được tạo |
| Developer thường | create | Chưa có resource | DENY | Không tạo |
| Anonymous | create | Chưa có resource | DENY | Không tạo |
| Owner | trigger | Deployment staging của mình | CONDITIONAL → ALLOW | Được trigger |
| Non-owner | trigger | Deployment staging của team khác | CONDITIONAL → DENY | Không trigger |
| Anonymous | trigger | Bất kỳ deployment nào | DENY | Không trigger |
| Owner | trigger | Resource không tồn tại | DENY/Not Found theo contract | Không trigger |
| Caller bất kỳ | Permission không nhận diện | Bất kỳ | DENY | Không thực hiện |
| Owner | trigger | Permission service lỗi | Không có quyết định hợp lệ | Không trigger |
| Platform Engineer | list | Collection | CONDITIONAL + filter | Chỉ trả resource được phép |
| Developer thường | list | Collection | CONDITIONAL + filter | Chỉ trả resource được phép |

Với resource permission, hãy phân biệt kết quả policy ban đầu (CONDITIONAL) và quyết định cuối cùng sau khi framework áp dụng rule (ALLOW hoặc DENY).

## 17. Test các trường hợp biên và lỗi thường gặp

| Trường hợp | Điều cần xác minh |
|---|---|
| Unknown permission | Policy trả DENY |
| Anonymous caller | Không tạo owner condition rỗng rồi cho phép |
| UserInfoService lỗi | Không fallback ALLOW |
| Group claim thiếu | Policy từ chối hoặc trả condition không khớp resource |
| Resource không tồn tại | Không thực hiện side effect |
| Resource type sai | Framework không đánh giá nhầm rule |
| getResources sai thứ tự | Test phát hiện resource bị gán nhầm |
| apply khác toQuery | In-memory và database trả kết quả khác nhau |
| Collection pagination | Count và page chỉ tính resource được phép |
| Nhiều permission trong một request | Kết quả trả về giữ đúng thứ tự request |
| Permission service timeout | Route fail closed |
| Retry request | Không tạo side effect trùng nếu nghiệp vụ cần idempotency |
| User đổi owner/group | Quyết định phản ánh claims hiện hành theo policy cache/TTL |

### 17.1 Đừng nuốt lỗi resource loading

Trong getResources, có thể trả undefined khi resource không tồn tại. Chỉ chuyển lỗi not-found thành undefined; các lỗi database hoặc network khác phải được phát hiện. Nếu mọi exception đều biến thành undefined, test có thể nhầm outage thành một loạt resource không tồn tại.

### 17.2 Không dùng mock để test logic mà mock đã bỏ qua

- Mock permissions.authorize trả ALLOW chỉ kiểm tra route cho phép đi tiếp.
- Mock permissions.authorize trả DENY chỉ kiểm tra route chặn side effect.
- Hai test đó không kiểm tra PermissionPolicy.handle.
- Unit test policy không kiểm tra route có enforce decision hay không.
- Test rule không kiểm tra permission registry đã đăng ký rule.
- E2E UI không chứng minh direct API request bị từ chối.

Mỗi lớp test phải có assertion đúng với trách nhiệm của lớp đó.

## 18. Chẩn đoán test thất bại

| Hiện tượng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Policy luôn ALLOW | Có nhánh fallback ALLOW hoặc allow-all policy còn được nạp | Kiểm tra nhánh cuối và module đang cài |
| Policy luôn DENY | Permission object không khớp hoặc identity claims thiếu | Dùng isPermission, kiểm tra user info |
| Conditional decision không tạo được | Dùng basic permission hoặc sai resource type | Kiểm tra permission definition và type narrowing |
| Conditional không thành ALLOW cho owner | apply, owner refs hoặc resource owner không khớp | Kiểm tra canonical entity refs và fixture |
| Conditional không lọc collection | Handler bỏ qua conditions hoặc query adapter sai | Kiểm tra authorizeConditional và filter |
| Test route DENY nhưng service vẫn chạy | Handler gọi service trước khi authorize hoặc bỏ qua decision | Đặt permission check trước side effect |
| Test chỉ pass khi có frontend | Backend không enforce permission | Gọi route trực tiếp bằng HTTP test |
| Test integration không dùng custom policy | Policy module không được nạp hoặc allow-all module còn tồn tại | Kiểm tra backend features và cấu hình |
| Test flake theo thứ tự | Mock state dùng chung hoặc không reset | Tạo fixture mới mỗi test, reset mocks |
| Test gọi provider thật | Chưa mock HTTP integration | Dùng MSW và reject unhandled requests |
| Test pagination lộ item | Filter chỉ áp dụng cho page đầu hoặc count | Áp dụng filter trước pagination/count |

## 19. Quy trình chạy test trong CI

Một pipeline kiểm thử permission có thể chạy theo thứ tự:

1. Unit tests cho policy.
2. Unit tests cho rules.
3. Backend route tests với mock permission service.
4. Framework integration tests với permission backend và policy module thật.
5. Database tests cho toQuery, pagination và count.
6. E2E smoke tests cho user được phép và bị từ chối.

Ví dụ lệnh trong Backstage workspace:

```bash
yarn backstage-cli package test
yarn lint
yarn tsc
```

Lệnh cụ thể có thể thay đổi theo script và package manager của repository. Hãy chạy test trong package chứa policy/plugin, sau đó chạy test tích hợp ở workspace/backend phù hợp.

### 19.1 Test không được gọi hệ thống production

Nếu plugin có HTTP integration:

- Dùng MSW để intercept request thật của client.
- Khai báo mock response cho mọi request được phép.
- Bật chế độ fail test khi có request không được mock.
- Không dùng token production trong fixture.
- Không gọi deployment provider thật chỉ để test permission.

Backstage @backstage/backend-test-utils cung cấp registerMswTestHooks để thiết lập và dọn MSW hooks trong test lifecycle.

## 20. Bài thực hành: kiểm thử policy Trigger Deployment

### Bối cảnh

DEVOPS_BACKSTAGE có plugin deployment. Platform Engineer được tạo deployment. Service owner được trigger deployment staging cho resource mình sở hữu. Developer khác chỉ được xem deployment trong phạm vi team. Production deployment cần policy bổ sung.

### Phần A — Chuẩn bị fixtures

1. Tạo Platform Engineer user có group ownership claim.
2. Tạo Developer user không thuộc Platform.
3. Tạo deployment staging do Platform group sở hữu.
4. Tạo deployment do team khác sở hữu.
5. Tạo fixture resource không tồn tại.
6. Tạo fixture permission không nhận diện.

### Phần B — Policy unit tests

1. Test deployment.create trả ALLOW cho Platform Engineer.
2. Test deployment.create trả DENY cho Developer.
3. Test anonymous caller nhận DENY.
4. Test deployment.trigger trả CONDITIONAL cho user hợp lệ.
5. Test conditional decision có đúng plugin ID và resource type.
6. Test unknown permission nhận DENY.
7. Test UserInfoService lỗi không fallback ALLOW.

### Phần C — Resource rule tests

1. Test apply trả true cho owner.
2. Test apply trả false cho non-owner.
3. Test toQuery tạo filter tương ứng.
4. Test nhiều owner refs.
5. Test owner refs rỗng.
6. So sánh kết quả in-memory và database query trên cùng fixture.

### Phần D — Framework và route tests

1. Đăng ký resource type và rules.
2. Test authorize cho owner và non-owner trên cùng resource.
3. Test resource không tồn tại.
4. Test authorizeConditional cho collection.
5. Test filter loại bỏ resource ngoài quyền.
6. Dùng mockServices.permissions để kiểm tra route DENY không gọi trigger.
7. Dùng mockServices.permissions để kiểm tra route ALLOW gọi trigger đúng một lần.
8. Test permission service lỗi không tạo side effect.

### Phần E — Integration tests

1. Nạp permission backend và custom policy module.
2. Bật permission.enabled.
3. Xác minh allow-all policy không được nạp.
4. Gửi request bằng Platform Engineer identity.
5. Gửi request bằng Developer identity.
6. Gửi request bằng owner và non-owner.
7. Kiểm tra direct API request, không phụ thuộc frontend.
8. Chạy toàn bộ test trong CI.

### Tiêu chí hoàn thành

- Policy unit tests bao phủ ALLOW, DENY, CONDITIONAL.
- Anonymous và unknown permission được xử lý rõ ràng.
- Identity lookup failure không làm mở quyền.
- Resource rule apply và toQuery tương đương.
- Conditional decision có đúng plugin ID/resource type.
- getResources giữ đúng thứ tự và xử lý not-found chính xác.
- authorize trả quyết định cuối cùng cho resource cụ thể.
- authorizeConditional được áp dụng thành filter cho collection.
- DENY không tạo side effect.
- Route tests gọi API trực tiếp.
- Full integration test xác minh policy module thật đang hoạt động.
- CI chạy test với mock provider, không gọi production.

### Câu hỏi tự kiểm tra

1. ALLOW, DENY và CONDITIONAL khác nhau thế nào?
2. Vì sao CONDITIONAL không đồng nghĩa với ALLOW toàn bộ?
3. PolicyQuery có chứa resourceRef không?
4. Khi nào policy được phép trả CONDITIONAL?
5. Vì sao dùng isPermission trước khi tạo conditional decision?
6. Policy unit test cần mock UserInfoService như thế nào?
7. Vì sao phải test anonymous caller và unknown permission?
8. apply và toQuery phải tương đương ra sao?
9. Khi nào dùng authorize và khi nào dùng authorizeConditional?
10. Vì sao mock permissions.authorize không chứng minh policy thực tế đúng?
11. Làm sao chứng minh DENY không tạo side effect?
12. Cần kiểm tra gì để chắc chắn custom policy module được nạp trong backend?

## 21. Tài liệu tham khảo

- [Backstage — Permission Concepts](https://backstage.io/docs/permissions/concepts/)
- [Backstage — Writing a Permission Policy](https://backstage.io/docs/permissions/writing-a-policy/)
- [Backstage — Getting Started with Permissions](https://backstage.io/docs/permissions/getting-started/)
- [Backstage — PermissionPolicy API](https://backstage.io/api/stable/interfaces/_backstage_plugin-permission-node.index.PermissionPolicy.html)
- [Backstage — PolicyQueryUser API](https://backstage.io/api/next/types/_backstage_plugin-permission-node.index.PolicyQueryUser.html)
- [Backstage — Permissions Service](https://backstage.io/docs/backend-system/core-services/permissions/)
- [Backstage — Integrating with the Permission Framework](https://backstage.io/docs/next/golden-path/plugins/integrations/permissions/)
- [Backstage — Testing Backend Plugins and Modules](https://backstage.io/docs/backend-system/building-plugins-and-modules/testing/)
- [Backstage — mockServices API](https://backstage.io/api/stable/interfaces/_backstage_backend-test-utils.index.MockServices.html)
- [Backstage — Authorizing Access to Paginated Data](https://backstage.io/docs/permissions/plugin-authors/04-authorizing-access-to-paginated-data/)

> **Lưu ý phiên bản:** PolicyQueryUser, Permission Framework và @backstage/backend-test-utils có thể thay đổi theo release. Đối chiếu package version đang cài, đặc biệt với các trường deprecated và các API được export từ subpath /alpha. Bài này tập trung vào thiết kế và kiểm thử policy; chưa thực hiện vòng Content QA chuyên môn.

