# Phân biệt quyết định policy và thực thi quyết định tại plugin trong Backstage

## 1. Mục tiêu và bối cảnh

Một Backstage portal có thể cho phép người dùng xem Software Catalog, tạo component bằng Software Templates, đăng ký repository, xem thông tin Kubernetes hoặc gọi API của các plugin nội bộ. Mỗi thao tác cần trả lời hai câu hỏi khác nhau: **người dùng có được phép thực hiện hành động này không?** và **điểm xử lý nào phải bảo đảm hành động bị chặn khi không được phép?**

Permission Framework của Backstage tách hai trách nhiệm:

- **Policy** nhận yêu cầu cấp quyền và đưa ra quyết định tập trung.
- **Plugin**, thường ở backend, nhận quyết định rồi thực thi nó tại route, service hoặc lớp truy cập dữ liệu.

Bài học thuộc chương **Phân quyền** của module `DEVOPS_BACKSTAGE`. Nội dung tập trung vào ranh giới giữa policy và plugin, cách luồng authorization hoạt động, ba dạng quyết định, kiểm tra tại backend và cách xử lý quyền theo từng resource.

Sau bài học, bạn có thể:

1. Phân biệt authentication, permission policy và enforcement.
2. Giải thích vai trò của plugin, permission backend và policy trong một request.
3. Phân biệt quyết định `ALLOW`, `DENY` và `CONDITIONAL`.
4. Biết plugin cần định nghĩa permission và thực thi kết quả tại backend như thế nào.
5. Dùng `authorize` cho quyền cơ bản và `authorizeConditional` cho quyền phụ thuộc resource.
6. Hiểu vì sao frontend ẩn nút hoặc route không thay thế kiểm tra ở backend.
7. Thiết kế chính sách theo RBAC/ABAC, ownership và group membership mà vẫn giữ logic dữ liệu trong plugin sở hữu resource.

## 2. Ba khái niệm: authentication, decision và enforcement

### 2.1. Authentication xác định ai đang gọi

Authentication trả lời **request đến từ danh tính nào?**. Trong Backstage, HTTP Auth service có thể trích xuất credentials từ request. Identity resolver và các dịch vụ liên quan cung cấp user identity cùng thông tin membership/ownership để policy sử dụng.

Ví dụ:

- Người dùng đăng nhập bằng tài khoản doanh nghiệp.
- Identity resolver ánh xạ tài khoản đó thành entity User trong Catalog.
- Group membership được đưa vào ownership claims để policy có thể xét quyền theo nhóm.
- Backend nhận credentials của request và chuyển chúng vào Permissions Service.

Authentication thành công chỉ xác nhận danh tính. Nó chưa chứng minh người dùng được phép xóa entity, tạo repository hay đọc một resource cụ thể.

### 2.2. Policy decision xác định hành động có được phép không

Permission Policy là hàm quyết định trung tâm. Framework gửi cho policy thông tin về permission được yêu cầu và user (nếu có). Policy có thể áp dụng RBAC, ABAC, quy tắc tùy chỉnh hoặc kết hợp dữ liệu từ hệ thống ngoài.

Ví dụ:

- Thành viên nhóm `payments-platform` được phép chỉnh sửa resource thuộc nhóm.
- Người không phải owner không được unregister Component.
- Chỉ nhóm platform-admin được phép tạo hoặc thay đổi một số loại entity.
- Người dùng chỉ được đọc các bản ghi mà họ sở hữu.

Policy không cần biết cách plugin lưu bản ghi trong PostgreSQL, cách API phân trang hoặc cách truy vấn database. Nó mô tả **điều kiện cấp quyền**.

### 2.3. Plugin enforcement bảo đảm quyết định được tuân thủ

Plugin sở hữu route và dữ liệu phải thực hiện quyết định. Plugin thường:

1. Trích xuất credentials của request.
2. Gửi permission tới Permissions Service.
3. Nhận kết quả từ permission backend/policy.
4. Chặn request nếu kết quả là DENY.
5. Nếu kết quả là CONDITIONAL, áp dụng điều kiện lên resource hoặc query.
6. Chỉ thực hiện nghiệp vụ khi quyền đã được kiểm tra phù hợp.

Policy có thể nói “chỉ owner được cập nhật bản ghi”, nhưng chính plugin biết bản ghi nằm ở bảng nào và field owner tên gì. Vì vậy plugin phải chuyển điều kiện thành phép lọc hoặc phép kiểm tra trên dữ liệu thật.

## 3. Kiến trúc quyết định và thực thi

Luồng cơ bản:

```mermaid
sequenceDiagram
    actor U as Người dùng
    participant F as Frontend
    participant P as Plugin Backend
    participant H as HTTP Auth
    participant S as Permissions Service
    participant B as Permission Backend
    participant Q as Permission Policy
    participant D as Dữ liệu/Business Service

    U->>F: Thực hiện thao tác
    F->>P: Gửi HTTP request
    P->>H: Trích xuất credentials
    H-->>P: User credentials
    P->>S: authorize(permission, credentials)
    S->>B: Gửi yêu cầu quyết định
    B->>Q: handle(permission, user)
    Q-->>B: ALLOW / DENY / CONDITIONAL
    B-->>S: Policy decision
    S-->>P: Decision
    alt ALLOW
        P->>D: Thực hiện nghiệp vụ
        D-->>P: Kết quả
        P-->>F: Response thành công
    else DENY
        P-->>F: Từ chối request
    else CONDITIONAL
        P->>D: Áp dụng condition lên resource/query
        D-->>P: Kết quả đã lọc
        P-->>F: Response theo điều kiện
    end
```

Các vai trò có ranh giới rõ:

| Thành phần | Trách nhiệm | Không chịu trách nhiệm thay thành phần khác |
| --- | --- | --- |
| Authentication/HTTP Auth | Xác định credentials và principal của request | Không tự quyết định user có quyền trên từng resource |
| Permission Policy | Đưa ra ALLOW, DENY hoặc CONDITIONAL | Không trực tiếp thay đổi dữ liệu nghiệp vụ của plugin |
| Permission Backend/Framework | Nhận yêu cầu, gọi policy và trả decision | Không tự biết schema database riêng của mọi plugin |
| Plugin Backend | Enforce decision, áp dụng condition, gọi business service | Không tự bỏ qua policy vì frontend đã ẩn nút |
| Plugin Frontend | Ẩn/hiện/disable UI theo kết quả quyền | Không phải ranh giới bảo mật cho API |

### 3.1. Permission là hợp đồng giữa policy và plugin

Một permission đại diện cho một hành động trong Backstage. Permission có tên duy nhất, ví dụ `catalog.entity.delete`, `todo.list.create` hoặc `todo.list.update`. Plugin định nghĩa và công bố permission mà nó hỗ trợ; policy dùng những định nghĩa này để tạo quyết định.

Plugin nên đặt permission definition trong package dùng chung (`*-common`) nếu policy, backend và frontend cần tham chiếu cùng một định nghĩa. Cách tổ chức này giúp policy không phải phụ thuộc vào toàn bộ backend implementation của plugin.

### 3.2. Quyết định tập trung, dữ liệu thuộc plugin

Một policy có thể quản lý quy tắc chung cho nhiều plugin, nhưng không nên buộc policy phải hiểu mọi bảng dữ liệu hoặc cấu trúc resource nội bộ. Plugin công bố resource type và rules mà nó hiểu; policy kết hợp các rule đó thành condition. Khi nhận condition, plugin thực hiện phép lọc phù hợp với data source của mình.

Đây là điểm giúp Backstage mở rộng authorization mà không biến permission backend thành một business service khổng lồ.

## 4. Ba dạng policy decision

### 4.1. ALLOW — cho phép vô điều kiện

`ALLOW` cho biết yêu cầu được phép thực hiện mà không cần kiểm tra thêm thuộc tính resource. Ví dụ, user có quyền tạo một yêu cầu hỗ trợ hoặc truy cập một endpoint không gắn với resource cụ thể.

Với permission cơ bản, policy thường trả về:

```typescript
return { result: AuthorizeResult.ALLOW };
```

Plugin chỉ tiếp tục khi nhận đúng ALLOW.

### 4.2. DENY — từ chối vô điều kiện

`DENY` cho biết yêu cầu không được phép. Ví dụ, tổ chức cấm mọi người dùng unregister entity qua một policy, hoặc user không có vai trò phù hợp để thực hiện thao tác.

```typescript
return { result: AuthorizeResult.DENY };
```

Plugin cần dừng request và trả lỗi authorization phù hợp, thường dùng `NotAllowedError`. Không tiếp tục chạy business logic sau DENY.

### 4.3. CONDITIONAL — chỉ cho phép nếu điều kiện đúng

`CONDITIONAL` có nghĩa policy chưa thể đưa ra kết luận cho một resource cụ thể, nhưng có thể mô tả điều kiện cần thỏa mãn. Framework gửi điều kiện đó về plugin sở hữu resource để plugin đánh giá.

Ví dụ:

- Cho phép đọc Todo nếu `todo.author` trùng với User hiện tại.
- Cho phép thao tác Catalog entity nếu user là owner của entity.
- Cho phép truy cập Resource nếu entity thuộc một System mà nhóm người dùng quản lý.

Một condition được tạo từ **rule** cùng các tham số của rule. Ví dụ rule `isOwner` kết hợp với `userId` tạo thành điều kiện “resource phải có author bằng userId”.

Policy không tự đọc toàn bộ bản ghi để tính kết quả. Plugin biết resource thực tế và có thể:

- Áp dụng `apply(resource)` để kiểm tra một bản ghi.
- Chuyển condition thành query/filter để database chỉ trả các bản ghi được phép.

### 4.4. Khi nào dùng từng loại?

| Dạng permission | Decision phù hợp | API thường dùng ở plugin |
| --- | --- | --- |
| Hành động không gắn với resource cụ thể | ALLOW hoặc DENY | `permissions.authorize` |
| Hành động trên một resource có thể có điều kiện | ALLOW, DENY hoặc CONDITIONAL | `permissions.authorizeConditional` nếu plugin cần xử lý condition |
| Tạo resource chưa tồn tại | Thường cần ALLOW hoặc DENY | `permissions.authorize` |
| Liệt kê tập resource theo ownership/attribute | Có thể CONDITIONAL | `permissions.authorizeConditional` và lọc tại data source |

Condition không thể được áp dụng cho một resource chưa tồn tại. Ví dụ permission tạo Catalog entity không thể dựa vào owner của entity tương lai; policy cần đưa ra quyết định xác định.

## 5. Policy quyết định dựa trên danh tính và quy tắc

### 5.1. Policy nhận gì?

Policy implement interface `PermissionPolicy`. Hàm `handle` nhận `PolicyQuery` cùng `PolicyQueryUser` tùy trường hợp và trả về `PolicyDecision`.

`PolicyQuery` chứa permission được yêu cầu. `PolicyQueryUser` mang credentials để policy có thể tra cứu thông tin user. Nếu request là anonymous hoặc không có user context, policy phải xử lý trường hợp thiếu user rõ ràng.

Ví dụ policy đơn giản chặn thao tác unregister Catalog entity:

```typescript
import {
  AuthorizeResult,
  PolicyDecision,
} from '@backstage/plugin-permission-common';
import {
  PermissionPolicy,
  PolicyQuery,
  PolicyQueryUser,
} from '@backstage/plugin-permission-node';

export class CustomPolicy implements PermissionPolicy {
  async handle(
    request: PolicyQuery,
    _user?: PolicyQueryUser,
  ): Promise<PolicyDecision> {
    if (request.permission.name === 'catalog.entity.delete') {
      return { result: AuthorizeResult.DENY };
    }

    // Default-deny: chỉ permission được cho phép rõ ràng mới đi tiếp.
    return { result: AuthorizeResult.DENY };
  }
}
```

Ví dụ này thể hiện phần quyết định: permission xóa Catalog bị từ chối, và các permission chưa được xử lý cũng bị từ chối theo nguyên tắc default-deny. Nó không tự chặn API nếu plugin Catalog không tích hợp permission check. Policy production cần định nghĩa rõ các permission được phép và cách xử lý những permission chưa nhận diện.

### 5.2. Dùng group membership và ownership claims

Backstage hỗ trợ policy dựa trên User/Group. Identity resolver cần cung cấp group membership khi người dùng đăng nhập để policy có thể xét quyền theo nhóm thay vì cấu hình từng cá nhân.

Ví dụ policy dùng `UserInfoService` để lấy `ownershipEntityRefs`:

```typescript
const ownershipRefs = user
  ? (await userInfo.getUserInfo(user.credentials)).ownershipEntityRefs
  : [];
```

Các entity reference này có thể chứa User và Group mà người dùng sở hữu/tham gia theo mô hình identity của Backstage. Policy có thể dùng chúng khi tạo condition `isEntityOwner`.

Không tự suy luận membership chỉ từ tên hiển thị hoặc email. Hãy dựa trên identity resolver và entity reference chuẩn đã được cấu hình.

### 5.3. RBAC và ABAC là lựa chọn của policy

Permission Framework không ép tổ chức dùng duy nhất một mô hình:

- **RBAC:** quyết định theo vai trò hoặc nhóm, ví dụ `platform-admin`, `catalog-maintainer`.
- **ABAC:** quyết định theo thuộc tính user/resource/context, ví dụ owner, domain, environment hoặc mức phân loại.
- **Quy tắc kết hợp:** nhóm platform-admin có quyền rộng; nhóm service owner chỉ thao tác trên entity họ sở hữu; một số thao tác production yêu cầu thêm vai trò vận hành.

Framework cung cấp cơ chế permission và decision; tổ chức chịu trách nhiệm xác định semantics của role, thuộc tính và quy tắc ưu tiên.

## 6. Plugin định nghĩa permission và thực thi kết quả

### 6.1. Khai báo permission trong package dùng chung

Ví dụ plugin Todo có permission tạo, đọc và cập nhật bản ghi:

```typescript
import { createPermission } from '@backstage/plugin-permission-common';

export const TODO_RESOURCE_TYPE = 'todo-item';

export const todoCreatePermission = createPermission({
  name: 'todo.list.create',
  attributes: { action: 'create' },
});

export const todoReadPermission = createPermission({
  name: 'todo.list.read',
  attributes: { action: 'read' },
  resourceType: TODO_RESOURCE_TYPE,
});

export const todoUpdatePermission = createPermission({
  name: 'todo.list.update',
  attributes: { action: 'update' },
  resourceType: TODO_RESOURCE_TYPE,
});

export const todoPermissions = [
  todoCreatePermission,
  todoReadPermission,
  todoUpdatePermission,
];
```

`todoCreatePermission` không gắn với một resource đã tồn tại. `todoUpdatePermission` khai báo `resourceType` vì quyết định có thể phụ thuộc vào bản ghi Todo cụ thể. Resource type là tên do plugin định nghĩa; cần dùng nhất quán ở permission, rule và registry.

### 6.2. Đăng ký permission mà plugin hỗ trợ

Plugin backend công bố các permission qua Permissions Registry để framework biết plugin hỗ trợ những hành động và resource type nào. Trong backend system mới, plugin lấy registry từ core service rồi đăng ký:

```typescript
import { coreServices } from '@backstage/backend-plugin-api';

env.registerInit({
  deps: {
    permissionsRegistry: coreServices.permissionsRegistry,
  },
  async init({ permissionsRegistry }) {
    // Permission không gắn với resource đã tồn tại.
    permissionsRegistry.addPermissions([todoCreatePermission]);

    // Resource permission cần resource reference, rules và loader.
    permissionsRegistry.addResourceType({
      resourceRef: todoPermissionResourceRef,
      permissions: [todoReadPermission, todoUpdatePermission],
      rules: Object.values(todoRules),
      getResources: async resourceRefs =>
        Promise.all(resourceRefs.map(getTodo)),
    });
  },
});
```

Đối với resource permission, `addResourceType` liên kết permission với resource reference, các rules mà plugin hỗ trợ và hàm `getResources` để tải bản ghi theo `resourceRef`. Hàm `getTodo` và `todoRules` là ví dụ do plugin định nghĩa. Nếu plugin chỉ có basic permission, có thể chỉ cần `addPermissions`.

`PermissionsRegistryService` là API của backend system mới. Một số plugin hoặc ứng dụng Backstage cũ vẫn dùng `createPermissionIntegrationRouter`; khi tích hợp, hãy kiểm tra phiên bản và API mà plugin hiện hỗ trợ, rồi làm theo đúng cơ chế của phiên bản đó.

### 6.3. Enforce permission cơ bản tại backend route

Ví dụ endpoint tạo Todo. Plugin trích xuất credentials, hỏi Permissions Service và chỉ gọi business service sau khi nhận ALLOW:

```typescript
import { NotAllowedError } from '@backstage/errors';
import { AuthorizeResult } from '@backstage/plugin-permission-common';

router.post('/todos', async (req, res) => {
  const credentials = await httpAuth.credentials(req, {
    allow: ['user'],
  });

  const [decision] = await permissions.authorize(
    [{ permission: todoCreatePermission }],
    { credentials },
  );

  if (decision.result !== AuthorizeResult.ALLOW) {
    throw new NotAllowedError('You are not allowed to create a todo');
  }

  const todo = await todoService.create({
    ...req.body,
    author: userEntityRef,
  });

  res.status(201).json(todo);
});
```

Đây là đoạn minh họa bên trong router đã được inject `httpAuth`, `permissions`, `todoService` và `userEntityRef`. Trong plugin thực tế, cần xác thực payload trước khi ghi dữ liệu và lấy author từ identity đã xác thực, không tin giá trị author do client gửi lên.

Điểm quyết định nằm ở vị trí gọi business service: thao tác ghi chỉ chạy sau khi permission trả ALLOW. Nếu policy trả DENY hoặc không có decision ALLOW, route dừng bằng lỗi authorization.

### 6.4. Enforce resource permission trên một bản ghi

Khi cập nhật một Todo cụ thể, plugin có thể gửi `resourceRef` cùng permission:

```typescript
const credentials = await httpAuth.credentials(req, {
  allow: ['user'],
});

const [decision] = await permissions.authorize(
  [{
    permission: todoUpdatePermission,
    resourceRef: todoId,
  }],
  { credentials },
);

if (decision.result !== AuthorizeResult.ALLOW) {
  throw new NotAllowedError('You are not allowed to update this todo');
}

await todoService.update(todoId, validatedChanges);
```

`resourceRef` giúp framework xác định bản ghi mà permission áp dụng. Policy không nhận nội dung bản ghi chỉ từ `resourceRef`; khi cần quyết định theo thuộc tính resource, policy trả CONDITIONAL và plugin phải hỗ trợ đánh giá condition.

Trong luồng `authorize` có `resourceRef`, framework có thể dùng `getResources` và rule đã đăng ký để đánh giá condition trên bản ghi rồi trả decision xác định cho route. Nếu plugin muốn tự xử lý condition — chẳng hạn chuyển điều kiện thành query để lọc danh sách lớn — hãy dùng `authorizeConditional`.

### 6.5. Enforce CONDITIONAL bằng query/filter

Với danh sách Todo, không nên tải tất cả bản ghi rồi mới lọc nếu data source có thể áp dụng điều kiện trực tiếp. Plugin có thể dùng `authorizeConditional`:

```typescript
const decision = (
  await permissions.authorizeConditional(
    [{ permission: todoReadPermission }],
    { credentials },
  )
)[0];

if (decision.result === AuthorizeResult.DENY) {
  throw new NotAllowedError('You are not allowed to read todos');
}

if (decision.result === AuthorizeResult.CONDITIONAL) {
  const filter = transformConditions(decision.conditions);
  res.json(await todoService.getAll({ filter }));
} else {
  res.json(await todoService.getAll());
}
```

`transformConditions` được tạo từ các permission rules mà plugin đã đăng ký, ví dụ:

```typescript
const transformConditions = createConditionTransformer(
  permissionsRegistry.getPermissionRuleset(todoPermissionResourceRef),
);
```

Trong ví dụ, `todoService.getAll` nhận filter và chuyển nó thành truy vấn database. Nếu policy trả CONDITIONAL, plugin chỉ trả về các bản ghi thỏa điều kiện. Nếu policy trả ALLOW, plugin có thể trả toàn bộ tập kết quả mà permission đó bao phủ; nếu DENY, plugin dừng request.

Data source cần hỗ trợ biểu thức logic AND/OR/NOT nếu muốn chuyển các condition phức hợp thành query. Cách này giữ nguyên phân trang và tránh nạp toàn bộ dữ liệu vào bộ nhớ chỉ để kiểm tra quyền từng dòng.

### 6.6. Vì sao plugin phải sở hữu rule của resource?

Plugin hiểu cấu trúc dữ liệu của mình. Ví dụ Todo plugin biết field `author`, Catalog plugin biết entity owner và annotations, Kubernetes plugin biết cluster/resource tương ứng. Do đó plugin định nghĩa:

- Resource type và permission tương ứng.
- Rule cùng schema tham số.
- Hàm `apply(resource)` để đánh giá một resource.
- Hàm `toQuery(params)` để chuyển rule thành bộ lọc nếu hỗ trợ truy vấn.
- Hàm `getResources` để framework lấy resource khi cần đánh giá theo `resourceRef`.

Policy có thể sử dụng condition mà plugin xuất bản, nhưng không cần biết cách plugin triển khai database hoặc API nội bộ.

## 7. Frontend hiển thị quyền, backend bảo vệ dữ liệu

### 7.1. Ẩn hoặc disable giao diện

Plugin frontend có thể hỏi permission framework để ẩn nút, disable hành động hoặc chặn một route cấp ứng dụng. Ví dụ dùng `RequirePermission`:

```tsx
import { RequirePermission } from '@backstage/plugin-permission-react';
import { catalogEntityCreatePermission } from
  '@backstage/plugin-catalog-common/alpha';

<RequirePermission permission={catalogEntityCreatePermission}>
  <CatalogImportPage />
</RequirePermission>
```

Khi policy trả DENY cho permission tạo Catalog entity, người dùng không được hiển thị trang Catalog Import trong route này. Các plugin cũng có thể tự ẩn/disable phần tử giao diện theo kết quả permission.

### 7.2. Frontend không phải security boundary

Người dùng có thể gọi API trực tiếp bằng HTTP client, script hoặc một giao diện khác. Vì vậy:

- Ẩn nút Delete không ngăn request DELETE được gửi trực tiếp.
- Ẩn trang Catalog Import không tự bảo vệ endpoint tạo entity.
- Kiểm tra permission trong React không thay thế kiểm tra permission ở route backend.
- Backend cần kiểm tra lại quyền trên từng request, kể cả khi frontend đã kiểm tra trước đó.

Frontend authorization cải thiện trải nghiệm và tránh cho người dùng thử thao tác vốn bị từ chối. Backend enforcement mới là lớp bảo vệ dữ liệu và hành động thực tế.

### 7.3. Một permission có thể cần nhiều lần kiểm tra

Một luồng tạo phần mềm từ Software Template có thể thực hiện nhiều thao tác: chạy template, tạo repository, ghi file, tạo pull request và đăng ký entity vào Catalog. Mỗi plugin/action có thể yêu cầu permission riêng. Việc cho phép chạy template không mặc nhiên cấp quyền ghi vào mọi SCM repository hoặc đăng ký mọi entity.

Hãy kiểm tra từng điểm thực thi trong workflow và xác định permission của plugin/action tương ứng.

## 8. Bật và kết nối permission policy trong backend

### 8.1. Bật Permission Framework

Trong `app-config.yaml`, bật permission system:

```yaml
permission:
  enabled: true
```

Backend cần đăng ký permission backend và policy module. Ví dụ cấu trúc:

```typescript
backend.add(import('@backstage/plugin-permission-backend'));
backend.add(
  import('@internal/backstage-plugin-permission-backend-module-custom'),
);
```

Tên package policy module phụ thuộc tên module được tạo trong repository. Với scaffold mặc định, Backstage có thể thêm allow-all policy module:

```typescript
backend.add(
  import('@backstage/plugin-permission-backend-module-allow-all-policy'),
);
```

Khi sử dụng custom policy, cần bỏ module allow-all khỏi backend registration để policy tùy chỉnh thực sự được dùng. Nếu để allow-all policy hoạt động, các yêu cầu mà nó xử lý sẽ được cho phép bất kể logic mong muốn của custom policy.

### 8.2. Xác minh policy đang có hiệu lực

Quy trình cấu hình cơ bản:

1. Bật `permission.enabled`.
2. Đăng ký `@backstage/plugin-permission-backend`.
3. Đăng ký custom permission policy module.
4. Bỏ allow-all policy module nếu custom policy thay thế nó.
5. Đảm bảo plugin đã đăng ký permission và backend route thực hiện authorization.
6. Kiểm tra identity resolver cung cấp user/group membership phù hợp.
7. Khởi động backend và thử một permission có kết quả ALLOW, sau đó thử DENY.

Permission Framework được bật không có nghĩa mọi endpoint tự động được bảo vệ. Plugin phải tích hợp permission checks cho các hành động và resource của chính nó. Nếu một plugin không thực hiện enforcement, policy không thể tự chặn route không gửi yêu cầu authorization.

## 9. Các lỗi thiết kế thường gặp

| Hiện tượng | Nguyên nhân | Cách xử lý |
| --- | --- | --- |
| Policy trả DENY nhưng API vẫn thực hiện hành động | Plugin route không gọi Permissions Service hoặc không kiểm tra kết quả | Thêm enforcement ở backend trước business logic |
| UI ẩn nút nhưng API vẫn truy cập được | Chỉ bảo vệ frontend | Kiểm tra mọi route backend có thể thực hiện cùng hành động |
| Custom policy không có hiệu lực | Allow-all policy module vẫn được đăng ký hoặc custom module chưa được nạp | Kiểm tra backend registration và policy wiring |
| Người dùng hợp lệ bị từ chối theo owner | Identity resolver không cung cấp Group membership/ownership claims đúng | Kiểm tra user entity reference và ownership claims |
| Policy trả CONDITIONAL nhưng danh sách vẫn lộ mọi bản ghi | Plugin bỏ qua condition trong decision | Áp dụng condition lên resource hoặc query trước khi trả dữ liệu |
| Dùng `authorize` cho truy vấn danh sách lớn rồi lọc trong bộ nhớ | Nạp toàn bộ dữ liệu trước khi kiểm tra quyền | Dùng `authorizeConditional` và chuyển condition thành query/filter |
| Condition không được đánh giá | Plugin chưa đăng ký resource type/rules/getResources phù hợp | Đăng ký permission registry và rule cho resource type |
| Permission create dùng condition dựa trên owner tương lai | Resource chưa tồn tại để đánh giá condition | Dùng quyết định ALLOW/DENY xác định cho thao tác tạo |
| Policy mặc định cho phép mọi permission không nhận diện | Nhánh fallback ALLOW không có chủ đích | Thiết kế ma trận quyền và default decision rõ ràng |
| Policy phụ thuộc schema database của nhiều plugin | Đưa business data logic vào policy trung tâm | Để plugin sở hữu resource định nghĩa rule và thực thi query |

## 10. Quy trình thiết kế và kiểm thử end-to-end

Khi thêm authorization cho một plugin DevOps, hãy thực hiện theo trình tự:

1. **Liệt kê hành động:** tạo, đọc, cập nhật, xóa, publish, unregister hoặc chạy workflow.
2. **Định nghĩa permission:** đặt tên ổn định, mô tả action và resource type nếu quyền phụ thuộc resource.
3. **Đăng ký permission:** công bố permission và resource rules qua Permissions Registry.
4. **Viết policy:** quyết định theo user, group, ownership và thuộc tính resource; xử lý cả anonymous user.
5. **Thêm enforcement:** route/backend gọi Permissions Service trước khi thực hiện nghiệp vụ.
6. **Xử lý conditional:** áp dụng condition lên bản ghi hoặc chuyển thành database query.
7. **Bổ sung frontend integration:** ẩn/disable hành động hoặc route để cải thiện trải nghiệm.
8. **Kiểm thử API trực tiếp:** gọi endpoint bằng user được phép và user bị từ chối, không chỉ click qua UI.
9. **Kiểm thử resource boundary:** thử owner, non-owner, group member, anonymous và resource không tồn tại.
10. **Kiểm tra log và lỗi:** xác nhận DENY không làm thay đổi dữ liệu và CONDITIONAL không trả dữ liệu ngoài phạm vi.

### Ma trận kiểm thử mẫu

| Tình huống | Policy decision mong đợi | Kết quả backend mong đợi |
| --- | --- | --- |
| Thành viên owner group cập nhật resource thuộc nhóm | CONDITIONAL với điều kiện owner/group phù hợp | Chỉ cập nhật resource thỏa điều kiện |
| User ngoài nhóm cập nhật cùng resource | CONDITIONAL nhưng điều kiện không khớp, hoặc DENY | Request bị từ chối, dữ liệu không đổi |
| User đọc danh sách resource | CONDITIONAL | Chỉ trả các resource được phép |
| User tạo resource mới với quyền hợp lệ | ALLOW | Tạo thành công |
| User không có quyền tạo resource | DENY | Không tạo bản ghi |
| Anonymous gọi endpoint chỉ dành cho user | Authentication/authorization bị từ chối | Không thực hiện nghiệp vụ |
| Gọi API trực tiếp khi frontend ẩn nút | Decision vẫn được kiểm tra ở backend | Không thể vượt qua enforcement |

## 11. Bài tập thực hành

Nhóm `DEVOPS_BACKSTAGE` có plugin quản lý yêu cầu tạo môi trường Kubernetes. Một yêu cầu có owner, namespace, cluster và trạng thái. Quy tắc:

- Thành viên nhóm platform có thể tạo yêu cầu.
- Chỉ owner hoặc thành viên nhóm vận hành được cập nhật yêu cầu.
- Người dùng chỉ được đọc các yêu cầu thuộc nhóm của mình.
- Chỉ platform-admin được xóa yêu cầu đã hoàn tất.

Hãy:

1. Đề xuất permission cho create, read, update và delete.
2. Xác định permission nào là basic và permission nào gắn resource type.
3. Viết ma trận policy theo group/owner.
4. Chỉ ra quyết định nào có thể là CONDITIONAL.
5. Mô tả cách plugin backend kiểm tra permission trước khi gọi Kubernetes provisioning service.
6. Mô tả cách plugin lọc danh sách request bằng condition thay vì trả toàn bộ dữ liệu.
7. Chỉ ra các thành phần frontend nên ẩn/disable và giải thích vì sao backend vẫn cần enforce.
8. Thiết kế ít nhất bốn test case gồm owner, non-owner, platform-admin và anonymous.

**Tiêu chí hoàn thành:** phân biệt đúng nơi ra quyết định và nơi thực thi, permission có resource type hợp lý, policy không phụ thuộc schema dữ liệu nội bộ, plugin kiểm tra ALLOW/DENY/CONDITIONAL đúng cách và API không tiết lộ dữ liệu ngoài quyền.

## Tài liệu tham khảo chính thức

- [Backstage – Permission Framework Concepts](https://backstage.io/docs/permissions/concepts/)
- [Backstage – Permission Framework Overview](https://backstage.io/docs/permissions/overview/)
- [Backstage – Getting Started with Permissions](https://backstage.io/docs/permissions/getting-started/)
- [Backstage – Writing a Permission Policy](https://backstage.io/docs/permissions/writing-a-policy/)
- [Backstage – Permissions Service](https://backstage.io/docs/backend-system/core-services/permissions/)
- [Backstage – Permissions Registry Service](https://backstage.io/docs/next/backend-system/core-services/permissions-registry/)
- [Backstage – Defining Custom Permission Rules](https://backstage.io/docs/permissions/custom-rules/)
- [Backstage – Plugin Author Tutorial: Resource Permission Check](https://backstage.io/docs/next/permissions/plugin-authors/03-adding-a-resource-permission-check/)
- [Backstage – Plugin Author Tutorial: Authorizing Paginated Data](https://backstage.io/docs/next/permissions/plugin-authors/04-authorizing-access-to-paginated-data/)
- [Backstage – Frontend Integration](https://backstage.io/docs/permissions/frontend-integration/)
