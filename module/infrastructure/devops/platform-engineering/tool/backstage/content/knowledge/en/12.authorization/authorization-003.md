# Khai báo permission, loại tài nguyên và hành động

## Mục tiêu học tập

Sau bài học thuộc chương **Phân quyền**, bạn có thể:

1. Giải thích vai trò của permission, resource type, resource reference và action trong Backstage Permission Framework.
2. Phân biệt basic permission với resource permission và chọn loại phù hợp cho từng thao tác.
3. Khai báo permission bằng createPermission với tên ổn định, action rõ nghĩa và resource type phù hợp.
4. Đăng ký permission và resource type qua PermissionsRegistryService.
5. Mô tả cách policy trả về quyết định ALLOW, DENY hoặc CONDITIONAL.
6. Kết nối policy với backend enforcement và frontend UX mà không bỏ sót kiểm tra ở API.

Trong mô-đun **DEVOPS_BACKSTAGE**, Backstage kết hợp Software Catalog, Software Templates và các plugin DevOps thành trải nghiệm tự phục vụ. Các thao tác như đọc entity, tạo repository, chạy template, cập nhật cấu hình hoặc triển khai service đều cần được kiểm soát theo danh tính và phạm vi tài nguyên. Bài học này tập trung vào cách **khai báo permission, loại tài nguyên và hành động** để các plugin có thể hỏi policy một cách nhất quán.

## 1. Permission Framework giải quyết điều gì?

Authentication trả lời câu hỏi **người dùng là ai**. Authorization trả lời câu hỏi **người dùng đó được phép làm gì, trên tài nguyên nào và trong điều kiện nào**.

Backstage Permission Framework cung cấp một cơ chế chung để plugin khai báo các hành động cần bảo vệ, gửi yêu cầu tới policy tập trung và thực thi quyết định. Policy có thể được xây dựng theo RBAC, ABAC, quy tắc riêng hoặc kết nối hệ thống authorization bên ngoài.

Luồng tổng quát:

```mermaid
sequenceDiagram
  actor User as Người dùng
  participant UI as Backstage UI
  participant Plugin as Plugin Backend
  participant Perm as Permission Backend
  participant Policy as Permission Policy
  participant Data as Dịch vụ dữ liệu

  User->>UI: Thực hiện thao tác
  UI->>Plugin: Gửi API request
  Plugin->>Plugin: Xác định permission và resource
  Plugin->>Perm: Yêu cầu authorization
  Perm->>Policy: Gửi permission + user identity
  Policy-->>Perm: ALLOW / DENY / CONDITIONAL
  Perm-->>Plugin: Quyết định
  Plugin->>Plugin: Enforce quyết định
  Plugin->>Data: Thực hiện nếu được phép
  Data-->>Plugin: Kết quả
  Plugin-->>UI: Response
```

Ba vai trò cần phân biệt:

- **Plugin author** khai báo permission và tích hợp kiểm tra ở backend.
- **Policy author/integrator** quyết định người dùng nào được phép thực hiện hành động nào.
- **Plugin backend** thực thi quyết định trên request và dữ liệu thực tế.

Permission framework không tự suy ra quy tắc từ tên Group, owner hoặc route. Plugin phải khai báo permission và thực sự gọi cơ chế authorization tại điểm thực thi.

## 2. Bốn khái niệm cần phân biệt

| Khái niệm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Permission** | Một quyền có tên duy nhất biểu diễn hành động được yêu cầu | invoice.read, invoice.create |
| **Action** | Thuộc tính mô tả loại thao tác mà permission đại diện | read, create, update, delete, use |
| **Resource type** | Loại đối tượng mà resource permission áp dụng | invoice-record, catalog-entity |
| **Resource reference** | Định danh của một đối tượng cụ thể thuộc resource type | inv-2026-0042 |

Ví dụ: invoice.read là permission; read là action; invoice-record là resource type; inv-2026-0042 là resource reference của một hóa đơn cụ thể.

**Resource trong Permission Framework không đồng nghĩa với kind Resource của Software Catalog.** Permission resource là đối tượng mà một plugin muốn bảo vệ. Nó có thể là Catalog entity, bản ghi hóa đơn, một template, một deployment hoặc một tài nguyên nghiệp vụ riêng. Resource trong Catalog là một loại entity mô tả hạ tầng như database hoặc queue.

Một permission có thể không gắn với một resource cụ thể. Ví dụ, quyền tạo hóa đơn mới có thể được quyết định dựa trên danh tính và vai trò của người dùng mà chưa cần biết bản ghi hóa đơn nào sẽ được tạo. Trường hợp đó thường là **basic permission**.

## 3. Basic permission và resource permission

Backstage phân biệt hai loại permission theo việc quyết định có phụ thuộc vào một tài nguyên cụ thể hay không.

| Đặc điểm | Basic permission | Resource permission |
| --- | --- | --- |
| Có resourceType? | Không | Có |
| Có thể gắn resourceRef cho từng đối tượng? | Không | Có |
| Quyết định dựa trên đặc điểm của tài nguyên? | Không | Có thể |
| Kết quả policy | ALLOW hoặc DENY | ALLOW, DENY hoặc CONDITIONAL |
| Ví dụ | Cho phép tạo service mới | Cho phép đọc hoặc sửa một service cụ thể |

### Basic permission

Basic permission phù hợp khi quyền không phụ thuộc vào một đối tượng đã tồn tại:

- Tạo một bản ghi mới.
- Mở một chức năng quản trị.
- Chạy một thao tác toàn cục.
- Truy cập một endpoint không đại diện cho một resource instance cụ thể.

Ví dụ invoice.create: policy có thể cho phép thành viên nhóm Billing tạo hóa đơn, bất kể ID của hóa đơn mới là gì.

### Resource permission

Resource permission phù hợp khi quyền phụ thuộc vào thuộc tính của tài nguyên:

- Chỉ owner mới được sửa một service.
- Chỉ nhóm được giao quản lý mới được đọc một bản ghi.
- Người dùng được xem những entity thuộc System mà họ phụ trách.
- Chỉ một nhóm được phép xóa deployment trong namespace nhất định.

Ví dụ invoice.update có thể được quyết định dựa trên owner, status hoặc tenantId của bản ghi hóa đơn. Policy không cần tự tải mọi bản ghi; plugin có thể cung cấp điều kiện để backend lọc dữ liệu hiệu quả.

Không nên gắn resourceType vào permission chỉ vì thao tác có tạo ra dữ liệu. Hãy hỏi liệu quyết định có cần kiểm tra đặc điểm của một resource cụ thể hay không.

## 4. Khai báo permission bằng createPermission

Permission nên được định nghĩa ở package dùng chung của plugin (ví dụ một package common) để backend, frontend và policy module có thể cùng import. Không nên buộc policy module phải import code nội bộ của backend plugin chỉ để lấy permission constant.

Ví dụ plugin quản lý hóa đơn:

```ts
// plugins/invoice-common/src/permissions.ts
import { createPermission } from '@backstage/plugin-permission-common';

export const INVOICE_RESOURCE_TYPE = 'invoice-record';

// Basic permission: tạo một hóa đơn mới.
export const invoiceCreatePermission = createPermission({
  name: 'invoice.create',
  attributes: { action: 'create' },
});

// Resource permissions: quyết định theo từng hóa đơn.
export const invoiceReadPermission = createPermission({
  name: 'invoice.read',
  attributes: { action: 'read' },
  resourceType: INVOICE_RESOURCE_TYPE,
});

export const invoiceUpdatePermission = createPermission({
  name: 'invoice.update',
  attributes: { action: 'update' },
  resourceType: INVOICE_RESOURCE_TYPE,
});

export const invoiceDeletePermission = createPermission({
  name: 'invoice.delete',
  attributes: { action: 'delete' },
  resourceType: INVOICE_RESOURCE_TYPE,
});

export const invoicePermissions = [
  invoiceCreatePermission,
  invoiceReadPermission,
  invoiceUpdatePermission,
  invoiceDeletePermission,
];
```

Trong ví dụ:

- name là định danh permission duy nhất; nên dùng quy ước tên có namespace plugin để tránh trùng.
- attributes.action mô tả hành động mà permission đại diện.
- resourceType cho biết permission áp dụng trên loại resource nào. Hằng số được export giúp tránh viết lệch chuỗi giữa permission, rule và registry.
- invoiceCreatePermission không có resourceType, vì lúc tạo chưa có hóa đơn cụ thể để kiểm tra.
- invoiceReadPermission, invoiceUpdatePermission và invoiceDeletePermission gắn với invoice-record, vì policy có thể cần xét từng hóa đơn.

Các action như read, create, update, delete và use là những giá trị thường gặp. Action là metadata mô tả permission; nó không tự bảo vệ endpoint và cũng không tự sinh ra quy tắc truy cập. Plugin phải gọi permission framework và enforce quyết định.

### Quy tắc đặt tên

1. Tên permission phải ổn định giữa các phiên bản plugin.
2. Dùng namespace theo plugin hoặc domain, ví dụ invoice.read, catalog.entity.delete.
3. Một permission nên đại diện cho một ý nghĩa hành động rõ ràng.
4. Tránh tên chung chung như admin, allowed hoặc access nếu không thể xác định chính xác hành động và phạm vi.
5. Không dùng tên permission làm nơi nhúng user, group hoặc resource ID; những dữ liệu đó thuộc identity, resource reference hoặc condition.

## 5. Chọn action phù hợp

Action diễn tả ý định của thao tác, không phải vai trò người dùng. Cùng một action read có thể được cấp cho nhóm khác nhau tùy resource; một người có thể được phép read nhưng không được update.

| Action | Cách hiểu thường dùng | Ví dụ |
| --- | --- | --- |
| read | Xem hoặc lấy dữ liệu | Xem chi tiết invoice |
| create | Tạo đối tượng mới | Tạo invoice hoặc service |
| update | Thay đổi đối tượng hiện có | Sửa metadata service |
| delete | Xóa hoặc hủy đối tượng | Xóa một resource đã được phê duyệt |
| use | Sử dụng một capability hoặc tài nguyên | Chạy template hoặc dùng integration |

Đây là quy ước ngữ nghĩa để thiết kế permission. Plugin có thể định nghĩa permission cụ thể phù hợp với hành vi của nó. Chẳng hạn, thao tác deploy có thể được biểu diễn bằng permission deployment.execute hoặc một tên hành động riêng theo thiết kế plugin; điều quan trọng là tên và policy phải nhất quán.

### Tránh gộp nhiều hành động vào một permission

Nếu một permission invoice.manage vừa cho phép đọc, sửa, vừa xóa hóa đơn, policy sẽ khó thể hiện quyền tối thiểu. Khi có sự cố, cũng khó biết hành động nào đã được cấp. Nên tách permission theo hành vi cần bảo vệ, sau đó có thể nhóm chúng trong một policy hoặc role.

### Không nhầm action với role

read là action; team-billing là Group; billing-admin có thể là role/nhóm do tổ chức quy định. Policy kết hợp identity, group/role và permission để quyết định quyền. Permission definition không tự định nghĩa ai thuộc role nào.

## 6. Khai báo resource type và resource reference

Resource type là tên loại đối tượng được bảo vệ, không phải tên của một bản ghi cụ thể. Ví dụ invoice-record đại diện cho mọi hóa đơn mà plugin quản lý. Resource reference xác định một hóa đơn cụ thể, chẳng hạn inv-2026-0042.

Một resource type nên được định nghĩa khi:

- Plugin có tập đối tượng với cấu trúc và vòng đời rõ.
- Nhiều permission cần quyết định dựa trên cùng loại đối tượng.
- Policy cần kiểm tra thuộc tính của resource như owner, trạng thái, tenant hoặc namespace.
- Plugin có thể tải resource và áp dụng điều kiện một cách nhất quán.

Resource type không nên đổi tên tùy tiện sau khi plugin được sử dụng. Nó là một phần của hợp đồng giữa permission definition, registry, policy và backend.

### Khai báo resource reference có kiểu

Backend plugin có thể tạo resource reference để liên kết loại resource với dữ liệu nội bộ:

```ts
// plugins/invoice-backend/src/permissions/resourceRef.ts
import { createPermissionResourceRef } from '@backstage/plugin-permission-node';
import { INVOICE_RESOURCE_TYPE } from '@internal/invoice-common';
import type { Invoice } from '../service/InvoiceService';

export const invoiceResourceRef = createPermissionResourceRef<
  Invoice,
  { owner: string }
>().with({
  pluginId: 'invoice',
  resourceType: INVOICE_RESOURCE_TYPE,
});
```

pluginId xác định plugin sở hữu resource; resourceType phải trùng với giá trị dùng trong createPermission. TypeScript generic mô tả resource và cấu trúc filter mà backend có thể chuyển thành truy vấn dữ liệu.

## 7. Định nghĩa rule cho resource permission

Resource permission có thể cần policy quyết định dựa trên thuộc tính của từng đối tượng. Rule mô tả cách kiểm tra điều kiện đó.

Ví dụ, chỉ cho phép đọc hóa đơn khi người dùng là owner:

```ts
// plugins/invoice-backend/src/permissions/rules.ts
import { createConditionExports, createPermissionRule } from '@backstage/plugin-permission-node';
import * as z from 'zod';
import { invoiceResourceRef } from './resourceRef';
import type { Invoice } from '../service/InvoiceService';

export const isInvoiceOwnerRule = createPermissionRule({
  name: 'IS_INVOICE_OWNER',
  description: 'Cho phép nếu người dùng sở hữu hóa đơn',
  resourceRef: invoiceResourceRef,
  paramsSchema: z.object({
    ownerRefs: z.array(z.string()),
  }),
  apply: (invoice: Invoice, { ownerRefs }) => {
    return ownerRefs.includes(invoice.owner);
  },
  toQuery: ({ ownerRefs }) => ({
    property: 'owner',
    values: ownerRefs,
  }),
});

const { conditions, createConditionalDecision } = createConditionExports({
  resourceRef: invoiceResourceRef,
  rules: { isInvoiceOwner: isInvoiceOwnerRule },
});

export const invoiceConditions = conditions;
export const createInvoiceConditionalDecision = createConditionalDecision;
```

Rule có hai phần:

- apply kiểm tra điều kiện trên một resource đã được tải vào bộ nhớ.
- toQuery chuyển điều kiện thành filter để data layer có thể thực hiện truy vấn hiệu quả.

Hai phần phải có **cùng ngữ nghĩa**. Nếu apply cho phép một hóa đơn nhưng toQuery lọc bỏ nó (hoặc ngược lại), kết quả có thể khác nhau giữa endpoint trả một đối tượng và endpoint liệt kê nhiều đối tượng. Cấu trúc key trong ví dụ phụ thuộc data layer của plugin; plugin thật cần chuyển filter thành truy vấn tương ứng.

Rule có thể được kết hợp thành condition. Policy dùng condition để yêu cầu plugin đánh giá quyền trên resource thực tế, thay vì phải biết cấu trúc dữ liệu nội bộ của plugin.

## 8. Đăng ký basic permission và resource type

Permission definition cần được plugin đăng ký để framework biết plugin hỗ trợ quyền nào và loại resource nào. Với backend system hiện đại, plugin nhận coreServices.permissionsRegistry.

### Đăng ký basic permission

Basic permission không gắn resource type nên được đăng ký bằng addPermissions:

```ts
permissionsRegistry.addPermissions([
  invoiceCreatePermission,
]);
```

### Đăng ký resource type

Resource type được đăng ký cùng danh sách permission, rules và hàm tải resource:

```ts
permissionsRegistry.addResourceType({
  resourceRef: invoiceResourceRef,
  permissions: [
    invoiceReadPermission,
    invoiceUpdatePermission,
    invoiceDeletePermission,
  ],
  rules: [isInvoiceOwnerRule],
  getResources: async resourceRefs => {
    return Promise.all(
      resourceRefs.map(ref =>
        invoiceService.getById(ref),
      ),
    );
  },
});
```

getResources nhận danh sách resource reference và trả về resource tương ứng theo cùng thứ tự. Nếu một resource không tồn tại, service có thể trả undefined cho vị trí đó. Không được biến lỗi kết nối hoặc lỗi truy vấn thành undefined; chỉ biểu diễn là không tồn tại khi đã xác định đúng trường hợp đó.

Đoạn code trên minh họa phần đăng ký trong quá trình khởi tạo plugin; invoiceService là service nội bộ được inject từ backend plugin. Cách tạo invoiceResourceRef, đăng ký permission và cung cấp rule phải khớp cùng một resourceType.

### Kiểm tra các giá trị có khớp nhau

| Thành phần | Giá trị phải thống nhất |
| --- | --- |
| createPermission.resourceType | INVOICE_RESOURCE_TYPE |
| createPermissionResourceRef().with() | pluginId: invoice, resourceType: invoice-record |
| createPermissionRule.resourceRef | invoiceResourceRef |
| permissionsRegistry.addResourceType() | resourceRef: invoiceResourceRef |
| Request resourceRef | ID của hóa đơn cụ thể |

Nếu resource type không khớp, framework không thể liên kết permission, condition và resource adapter đúng cách.

## 9. Policy trả về quyết định nào?

Permission policy là nơi tập trung logic authorization. Policy nhận permission request và thông tin người dùng, sau đó trả một trong các loại quyết định:

| Kết quả | Ý nghĩa | Khi dùng |
| --- | --- | --- |
| AuthorizeResult.ALLOW | Cho phép hành động | Policy đủ dữ liệu để xác định được phép |
| AuthorizeResult.DENY | Từ chối hành động | Người dùng không đủ điều kiện |
| CONDITIONAL | Chuyển điều kiện cho plugin đánh giá trên resource | Quyết định phụ thuộc vào thuộc tính từng resource |

Ví dụ policy đơn giản:

```ts
import {
  AuthorizeResult,
  isPermission,
  type PolicyDecision,
} from '@backstage/plugin-permission-common';
import type { UserInfoService } from '@backstage/backend-plugin-api';
import { invoiceCreatePermission } from '@internal/invoice-common';
import type {
  PermissionPolicy,
  PolicyQuery,
  PolicyQueryUser,
} from '@backstage/plugin-permission-node';

export class InvoicePermissionPolicy implements PermissionPolicy {
  constructor(private readonly userInfo: UserInfoService) {}

  async handle(
    request: PolicyQuery,
    user?: PolicyQueryUser,
  ): Promise<PolicyDecision> {
    if (isPermission(request.permission, invoiceCreatePermission)) {
      const ownershipRefs = user
        ? (await this.userInfo.getUserInfo(user.credentials)).ownershipEntityRefs
        : [];
      const isBillingMember = ownershipRefs.includes('group:default/team-billing');
      return {
        result: isBillingMember
          ? AuthorizeResult.ALLOW
          : AuthorizeResult.DENY,
      };
    }

    return { result: AuthorizeResult.DENY };
  }
}
```

Đây là ví dụ minh họa cho basic permission invoice.create; policy production cần xác định cách lấy ownership claims phù hợp với phiên bản Backstage và identity resolver đang dùng. Nhánh mặc định DENY thể hiện cách tiếp cận fail-closed: permission chưa được policy xử lý sẽ bị từ chối cho tới khi có quy tắc rõ ràng.

Với resource permission, policy có thể trả condition đã export từ backend plugin:

```ts
import type { UserInfoService } from '@backstage/backend-plugin-api';
import {
  AuthorizeResult,
  isResourcePermission,
  type PolicyDecision,
} from '@backstage/plugin-permission-common';
import type {
  PermissionPolicy,
  PolicyQuery,
  PolicyQueryUser,
} from '@backstage/plugin-permission-node';
import {
  invoiceConditions,
  createInvoiceConditionalDecision,
} from '@internal/invoice-backend';
import { INVOICE_RESOURCE_TYPE } from '@internal/invoice-common';

export class InvoiceResourcePolicy implements PermissionPolicy {
  constructor(private readonly userInfo: UserInfoService) {}

  async handle(
    request: PolicyQuery,
    user?: PolicyQueryUser,
  ): Promise<PolicyDecision> {
    if (isResourcePermission(request.permission, INVOICE_RESOURCE_TYPE)) {
      const ownershipRefs = user
        ? (await this.userInfo.getUserInfo(user.credentials)).ownershipEntityRefs
        : [];

      return createInvoiceConditionalDecision(
        request.permission,
        invoiceConditions.isInvoiceOwner({ ownerRefs: ownershipRefs }),
      );
    }

    return { result: AuthorizeResult.DENY };
  }
}
```

Đoạn code minh họa phần policy dành cho resource permission. Trong ứng dụng thực tế, cần kết hợp các permission/action cụ thể và các điều kiện bổ sung như trạng thái hóa đơn, tenant hoặc vai trò quản lý. Không nên áp dụng cùng một điều kiện owner cho mọi hành động nếu quyền đọc, sửa và xóa có yêu cầu khác nhau.

Hai class policy phía trên được tách riêng để làm rõ basic và resource permission. Trong ứng dụng thật, thường kết hợp các nhánh xử lý vào một PermissionPolicy duy nhất được đăng ký với Permission Backend.

Không nên sao chép ví dụ allow-all trong bước thử nghiệm Getting Started thành policy production. Backstage có thể được cấu hình với policy mặc định cho phép mọi request để kiểm tra tích hợp; cần thay thế bằng policy thật và bật Permission Framework theo cấu hình triển khai.

## 10. Conditional decision cho Catalog entity

Một ví dụ có sẵn trong Backstage là quyền xóa entity Catalog. Policy có thể cho phép người dùng xóa entity mà họ sở hữu. Catalog đã định nghĩa resource type catalog-entity và các rule như isEntityOwner.

Ví dụ policy:

```ts
import { UserInfoService } from '@backstage/backend-plugin-api';
import {
  AuthorizeResult,
  isPermission,
  type PolicyDecision,
} from '@backstage/plugin-permission-common';
import {
  catalogConditions,
  createCatalogConditionalDecision,
} from '@backstage/plugin-catalog-backend/alpha';
import { catalogEntityDeletePermission } from '@backstage/plugin-catalog-common/alpha';
import type {
  PermissionPolicy,
  PolicyQuery,
  PolicyQueryUser,
} from '@backstage/plugin-permission-node';

export class CatalogPolicy implements PermissionPolicy {
  constructor(private readonly userInfo: UserInfoService) {}

  async handle(
    request: PolicyQuery,
    user?: PolicyQueryUser,
  ): Promise<PolicyDecision> {
    if (isPermission(request.permission, catalogEntityDeletePermission)) {
      const ownershipRefs = user
        ? (await this.userInfo.getUserInfo(user.credentials))
            .ownershipEntityRefs
        : [];

      return createCatalogConditionalDecision(
        request.permission,
        catalogConditions.isEntityOwner({
          claims: ownershipRefs,
        }),
      );
    }

    return { result: AuthorizeResult.DENY };
  }
}
```

Policy không cần tự tải từng Catalog entity. Nó trả về condition isEntityOwner; Catalog backend biết cách áp dụng điều kiện lên entity. Cách này giúp policy tách khỏi cấu trúc dữ liệu của plugin và cho phép Catalog tối ưu việc lọc. Một số API của Catalog permission vẫn nằm dưới đường dẫn alpha; hãy kiểm tra trạng thái API theo phiên bản đang dùng.

Nếu policy áp dụng cho mọi permission có resource type catalog-entity, có thể dùng isResourcePermission(request.permission, 'catalog-entity') để thu hẹp kiểu permission. Tuy nhiên, không phải mọi Catalog permission đều là resource permission. Quyền tạo entity không thể kiểm tra ownership trên entity chưa tồn tại; trường hợp đó cần quyết định ALLOW hoặc DENY trực tiếp.

## 11. Enforce quyết định trong backend

Định nghĩa permission và policy chưa đủ. Plugin backend phải gọi Permission Service tại route hoặc service thực hiện thao tác.

### Với basic permission

Dùng permissions.authorize khi cần quyết định dứt khoát:

```ts
const credentials = await httpAuth.credentials(request, {
  allow: ['user'],
});

const [decision] = await permissions.authorize(
  [{ permission: invoiceCreatePermission }],
  { credentials },
);

if (decision.result !== AuthorizeResult.ALLOW) {
  throw new NotAllowedError('Bạn không được phép tạo hóa đơn');
}

const invoice = await invoiceService.create(input);
```

Plugin lấy credentials từ request, hỏi Permission Service, kiểm tra kết quả và chỉ thực hiện business operation khi được phép. Kiểm tra quyền nên diễn ra trước khi tạo side effect.

### Với resource permission và conditional decision

Khi endpoint liệt kê dữ liệu, policy có thể trả điều kiện cần được chuyển thành filter của data layer:

```ts
const credentials = await httpAuth.credentials(request, {
  allow: ['user'],
});

const [decision] = await permissions.authorizeConditional(
  [{ permission: invoiceReadPermission }],
  { credentials },
);

if (decision.result === AuthorizeResult.DENY) {
  throw new NotAllowedError('Bạn không được phép đọc hóa đơn');
}

const filter =
  decision.result === AuthorizeResult.CONDITIONAL
    ? decision.conditions
    : undefined;

const invoices = await invoiceService.list({ permissionFilter: filter });
response.json(invoices);
```

Ví dụ này minh họa endpoint liệt kê resource. invoiceService.list phải biết cách chuyển condition thành truy vấn dữ liệu; không được bỏ qua filter khi policy trả CONDITIONAL. Với một resource cụ thể, request authorization cần gắn resource reference đúng ID và plugin phải xử lý quyết định theo API phù hợp.

Không được lấy toàn bộ dữ liệu rồi trả về cho client trong khi chỉ ẩn một số dòng bằng frontend. Điều kiện phải được áp dụng ở backend/data layer trước khi dữ liệu được trả ra ngoài.

## 12. Frontend chỉ hỗ trợ trải nghiệm người dùng

Frontend có thể dùng permission để ẩn, hiện hoặc disable nút thao tác. Ví dụ, nút tạo invoice có thể được disable nếu người dùng không có invoiceCreatePermission.

```tsx
import { usePermission } from '@backstage/plugin-permission-react';
import { invoiceCreatePermission } from '@internal/invoice-common';

export function CreateInvoiceButton() {
  const { allowed, loading } = usePermission({
    permission: invoiceCreatePermission,
  });

  return (
    <Button disabled={loading || !allowed}>
      Tạo hóa đơn
    </Button>
  );
}
```

Với route cấp ứng dụng, có thể dùng RequirePermission để chặn người dùng không đủ quyền mở một trang. Với component hoặc hành động, usePermission giúp hiển thị trạng thái phù hợp.

Frontend authorization chỉ cải thiện trải nghiệm. Người dùng vẫn có thể gọi trực tiếp backend API hoặc sửa request bằng công cụ khác. Vì vậy backend route phải enforce cùng permission; không dựa vào việc ẩn nút để bảo vệ dữ liệu hoặc hành động.

## 13. Bật và cấu hình Permission Framework

Trong app-config.yaml, bật permission framework:

```yaml
permission:
  enabled: true
```

Backend cần đăng ký Permission Backend và policy module. Ví dụ với backend system mới:

```ts
backend.add(import('@backstage/plugin-permission-backend'));
backend.add(
  import('@internal/backstage-plugin-permission-backend-module-custom'),
);
```

Nếu scaffold ứng dụng đang đăng ký module allow-all để thử nghiệm, hãy thay nó bằng policy module của tổ chức trước khi triển khai. Kiểm tra packages/backend/src/index.ts để bảo đảm policy mong muốn thực sự được nạp.

Một số điểm cần xác minh:

- permission.enabled được bật trong môi trường cần enforce.
- Permission backend đã được đăng ký.
- Chỉ một policy có thẩm quyền được cấu hình theo thiết kế của ứng dụng.
- Plugin đã đăng ký các permission/resource type mà nó sử dụng.
- Backend route thực sự gọi Permission Service.
- Sign-in resolver cung cấp identity và ownership claims phù hợp.
- Frontend permission checks không thay thế backend checks.

Tên package, module và cơ chế đăng ký có thể khác giữa backend legacy và backend system mới. Dùng đúng cách tích hợp của phiên bản ứng dụng.

## 14. Ma trận permission cho một developer portal

Ví dụ một portal có Catalog, Scaffolder và deployment plugin:

| Permission | Loại | Action | Quy tắc có thể áp dụng |
| --- | --- | --- | --- |
| catalog.entity.read | Resource: catalog-entity | read | Thành viên tổ chức được đọc entity trong phạm vi |
| catalog.entity.delete | Resource: catalog-entity | delete | Owner hoặc platform admin được unregister entity |
| scaffolder.template.execute | Có thể là basic hoặc resource tùy cách plugin định nghĩa | use | Chỉ nhóm được phép chạy template đã chọn |
| scaffolder.task.read | Resource nếu quyết định theo task cụ thể | read | Người tạo task hoặc operator được xem |
| invoice.create | Basic | create | Thành viên Team Billing được tạo hóa đơn |
| invoice.update | Resource: invoice-record | update | Owner hoặc nhóm quản lý được sửa hóa đơn |
| deployment.execute | Có thể là resource permission nếu phụ thuộc môi trường/service | use | Chỉ release manager được deploy production |

Đây là ma trận thiết kế minh họa, không phải danh sách permission mặc định có sẵn cho mọi plugin. Hãy dùng permission constant do plugin thực tế export; không tự đoán tên permission của plugin khác.

### Mô hình theo vai trò

| Nhóm người dùng | Catalog read | Tạo service | Cập nhật service sở hữu | Deploy production |
| --- | --- | --- | --- | --- |
| Developer | Cho phép theo policy | Theo golden path | Chỉ entity thuộc phạm vi sở hữu | Từ chối |
| Team Lead | Cho phép | Cho phép trong phạm vi nhóm | Entity thuộc nhóm | Theo quy trình phê duyệt |
| Platform Engineer | Cho phép | Quản lý template/nền tảng | Theo trách nhiệm nền tảng | Theo quyền vận hành |
| Release Manager | Cho phép | Theo policy | Theo phạm vi được giao | Cho phép theo policy |

Role là cách tổ chức policy. Permission vẫn là đơn vị kỹ thuật mà plugin yêu cầu khi thực hiện hành động. Một người có thể có nhiều vai trò và ownership references; policy cần định nghĩa rõ cách kết hợp chúng.

## 15. Những lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Chỉ khai báo permission nhưng không enforce ở backend | API vẫn thực hiện hành động | Gọi Permission Service trong route/service thực thi |
| Dùng basic permission cho hành động cần xét owner của từng resource | Không thể lọc quyền theo từng đối tượng | Chuyển thành resource permission và định nghĩa rule |
| Nhầm resourceType với resource ID | Permission bị gắn sai phạm vi | Dùng resourceType cho loại; resourceRef cho instance |
| Policy trả CONDITIONAL nhưng backend bỏ qua conditions | Dữ liệu ngoài phạm vi vẫn được trả về | Chuyển condition thành filter ở data layer |
| apply và toQuery khác ngữ nghĩa | Endpoint list và detail cho kết quả quyền khác nhau | Kiểm thử hai cách đánh giá trên cùng tập dữ liệu |
| Frontend chỉ ẩn nút | API có thể bị gọi trực tiếp | Enforce ở backend, frontend chỉ bổ sung UX |
| Policy mặc định ALLOW | Permission mới có thể được mở ngoài dự kiến | Thiết kế default DENY hoặc quy tắc rõ cho từng permission |
| Owner Catalog bị coi là quyền hệ thống | Metadata ownership bị dùng để cấp quyền quá rộng | Kiểm tra authorization ở backend và hệ thống đích |
| Đổi tên permission/resource type không có kế hoạch | Plugin, policy và registry không còn khớp | Quản lý như thay đổi hợp đồng, cập nhật đồng bộ và kiểm thử |

## 16. Quy trình thiết kế và kiểm tra

Khi thêm một hành động mới vào plugin:

1. Mô tả chính xác hành động cần bảo vệ.
2. Xác định quyết định có phụ thuộc vào một resource instance hay không.
3. Chọn basic permission hoặc resource permission.
4. Đặt tên permission và action ổn định.
5. Nếu là resource permission, xác định resourceType, resourceRef và các rule cần thiết.
6. Đăng ký permission/resource type qua PermissionsRegistryService.
7. Viết policy cho ALLOW, DENY và CONDITIONAL theo nhu cầu.
8. Enforce tại backend route và chuyển conditions vào data layer khi cần.
9. Bổ sung frontend checks để người dùng hiểu hành động có sẵn hay không.
10. Kiểm thử bằng nhiều identity, resource owner và trạng thái resource khác nhau.

### Ma trận kiểm thử tối thiểu

| Người dùng | Resource | Hành động | Kết quả mong đợi |
| --- | --- | --- | --- |
| Owner | Invoice thuộc mình | read | ALLOW |
| Owner | Invoice thuộc mình | update | ALLOW |
| Developer khác | Invoice của người khác | read | DENY hoặc bị lọc khỏi danh sách |
| Developer khác | Invoice của người khác | update | DENY |
| Billing member | Tạo invoice mới | create | ALLOW |
| Người chưa đăng nhập | Invoice riêng tư | read | DENY |
| Release Manager | Production deployment | use | ALLOW theo policy |
| Developer | Production deployment | use | DENY |

Kiểm thử cả trường hợp API được gọi trực tiếp, không chỉ nhấn nút trên giao diện. Với resource permission, kiểm tra cả detail endpoint và list endpoint để xác nhận condition được áp dụng đúng.

## 17. Bài thực hành

**Bối cảnh:** nhóm Billing xây dựng plugin quản lý hóa đơn trong Backstage. Thành viên Team Billing được tạo hóa đơn; chỉ owner hoặc người được ủy quyền mới được đọc/sửa hóa đơn; thao tác xóa cần quyền riêng.

**Yêu cầu:**

1. Khai báo invoice.create dưới dạng basic permission.
2. Khai báo invoice.read, invoice.update, invoice.delete với resource type invoice-record.
3. Tạo invoiceResourceRef và rule isInvoiceOwner.
4. Đăng ký basic permission bằng addPermissions và resource type bằng addResourceType.
5. Viết policy quyết định invoice.create dựa trên membership Team Billing và trả conditional decision cho resource permissions.
6. Tích hợp permissions.authorize hoặc authorizeConditional vào backend route tương ứng.
7. Dùng usePermission để disable nút tạo hóa đơn khi người dùng không đủ quyền.
8. Viết ma trận kiểm thử cho owner, non-owner, Billing member và anonymous user.

**Tiêu chí hoàn thành:** permission name, action, resource type và resource reference nhất quán; policy có quyết định rõ ràng; backend enforce mọi thao tác; điều kiện được áp dụng trước khi trả dữ liệu; frontend phản ánh quyền mà backend thực thi.

## 18. Câu hỏi tự kiểm tra

1. Permission khác action ở điểm nào?
2. Khi nào nên chọn basic permission thay vì resource permission?
3. resourceType khác resourceRef như thế nào?
4. Vì sao invoice.create thường có thể là basic permission?
5. CONDITIONAL có nghĩa plugin backend phải làm gì tiếp theo?
6. Vì sao apply và toQuery phải có cùng ngữ nghĩa?
7. Vì sao ẩn nút ở frontend không đủ để bảo vệ API?
8. Permission definition có tự tạo ra quyền cho một Group không?

**Gợi ý:** permission là quyền có tên; action mô tả thao tác; basic permission không phụ thuộc resource instance; resource permission gắn với loại tài nguyên và có thể xét từng instance; resourceType là loại còn resourceRef là ID cụ thể; CONDITIONAL yêu cầu plugin áp dụng condition; frontend chỉ cải thiện UX; policy quyết định quyền dựa trên identity và quy tắc.

## Tài liệu tham khảo

- [Backstage – Permissions Overview](https://backstage.io/docs/permissions/overview/) — kiến trúc Permission Framework và luồng authorization.
- [Backstage – Permission Concepts](https://backstage.io/docs/permissions/concepts/) — permission, policy, resource, rule và conditional decision.
- [Backstage – Getting Started](https://backstage.io/docs/permissions/getting-started/) — bật framework và scaffold permission policy.
- [Backstage – Writing a Permission Policy](https://backstage.io/docs/permissions/writing-a-policy/) — policy, ownership condition và resource type.
- [Backstage – Defining Custom Permission Rules](https://backstage.io/docs/permissions/custom-rules/) — tạo rule và condition cho resource.
- [Backstage – Permissions Service](https://backstage.io/docs/backend-system/core-services/permissions/) — dùng Permission Service trong backend plugin.
- [Backstage – Frontend Integration](https://backstage.io/docs/permissions/frontend-integration/) — bảo vệ route và UI bằng permission.
- [Backstage – Plugin Permission Integration](https://backstage.io/docs/next/golden-path/plugins/integrations/permissions/) — basic/resource permission, registry, rule và backend enforcement; cần kiểm tra phiên bản hỗ trợ.

Ví dụ trong bài là khung thiết kế để học tập. Permission constants, package export, API alpha và cách đăng ký resource type cần được đối chiếu với phiên bản Backstage cùng plugin thực tế trước khi triển khai.
