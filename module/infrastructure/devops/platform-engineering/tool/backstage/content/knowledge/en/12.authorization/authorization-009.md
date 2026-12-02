# Kiểm tra plugin đã thực thi quyền ở backend và giới hạn bảo vệ giao diện

## 1. Vì sao phải kiểm tra cả backend lẫn giao diện?

Trong module **DEVOPS_BACKSTAGE**, Backstage tập hợp Software Catalog, Software Templates, TechDocs và các công cụ DevOps vào một developer portal. Người dùng có thể xem thông tin dịch vụ, đăng ký entity, chạy template tạo repository, xem tài liệu hoặc gọi API của plugin. Mỗi hành động có thể cần một mức quyền khác nhau tùy người dùng, nhóm sở hữu và tài nguyên được truy cập.

Một giao diện ẩn nút **Create** hoặc không hiển thị trang **Catalog Import** chưa chứng minh thao tác đó được bảo vệ. Người dùng vẫn có thể gửi HTTP request trực tiếp tới backend bằng curl, Postman hoặc một script. Nếu route backend không kiểm tra quyền, request có thể thực hiện được dù nút đã bị ẩn.

Backstage Permission Framework tách hai trách nhiệm:

- **Policy quyết định:** một policy tập trung đánh giá user, permission và resource rồi trả về `ALLOW`, `DENY` hoặc `CONDITIONAL`.
- **Plugin thực thi:** backend plugin phải hỏi Permission Service và áp dụng quyết định trước khi đọc, tạo, sửa hoặc xóa dữ liệu.

Frontend có thể dùng permission decision để ẩn/hiện route, disable button hoặc giải thích vì sao người dùng không thể thao tác. Đây là lớp cải thiện trải nghiệm và giảm thao tác vô ích; backend vẫn phải bảo vệ mọi API có tác động.

Mục tiêu bài học:

- Phân biệt authentication, authorization và enforcement.
- Hiểu Permission, Policy, Resource, Rule, Condition và Conditional Decision.
- Khai báo basic/resource permissions cho plugin.
- Đăng ký permission bằng Permissions Registry.
- Thực thi quyền ở backend bằng `PermissionsService` và `HttpAuthService`.
- Áp dụng conditional decisions vào truy vấn dữ liệu.
- Dùng `usePermission` và `RequirePermission` để giới hạn giao diện.
- Kiểm tra route bằng request trực tiếp, không chỉ dựa vào UI.

## 2. Authentication, authorization và enforcement

Ba bước thường bị nhầm lẫn:

| Khái niệm | Câu hỏi | Ví dụ |
| --- | --- | --- |
| Authentication | Người gọi là ai? | Jane đăng nhập bằng OIDC và được ánh xạ thành `user:default/jane-doe` |
| Authorization | Người đó được phép làm gì? | Jane có được tạo Component trong Catalog không? |
| Enforcement | Quyết định được áp dụng ở đâu? | Catalog backend từ chối `POST /entities` khi policy trả DENY |

Authentication cung cấp principal và credentials. Authorization đánh giá permission của principal. Enforcement là bước route/service thực sự chặn hoặc cho phép hành động.

Trong Backstage Permission Framework:

1. Người dùng hoặc client gửi request tới plugin.
2. Backend plugin lấy credentials từ request bằng Http Auth Service.
3. Plugin gửi permission request tới Permission Service.
4. Permission backend chuyển yêu cầu tới policy đang hoạt động.
5. Policy trả quyết định.
6. Plugin thực thi hoặc từ chối hành động; với quyết định có điều kiện, plugin phải áp điều kiện lên resource/query.

~~~mermaid
sequenceDiagram
    participant U as User / Client
    participant UI as Backstage Frontend
    participant P as Plugin Backend
    participant H as HttpAuth
    participant PS as Permissions Service
    participant PB as Permission Backend
    participant POL as Permission Policy
    participant DB as Plugin Database
    U->>UI: Click Create / Open resource
    UI->>P: HTTP request
    P->>H: credentials(request)
    H-->>P: User/service credentials
    P->>PS: authorize(permission, credentials)
    PS->>PB: Permission query
    PB->>POL: handle(permission, user)
    POL-->>PB: ALLOW / DENY / CONDITIONAL
    PB-->>PS: Decision
    PS-->>P: Decision
    alt ALLOW
        P->>DB: Execute action
        DB-->>P: Result
        P-->>UI: 200 / 201
    else DENY
        P-->>UI: 403 NotAllowedError
    else CONDITIONAL
        P->>DB: Query with permission conditions
        DB-->>P: Authorized resources only
        P-->>UI: Filtered result
    end
~~~

Policy chịu trách nhiệm đưa ra quyết định; plugin chịu trách nhiệm thực thi quyết định đó. Nếu plugin không tích hợp Permission Framework hoặc route bỏ qua bước authorize, policy không tự động bảo vệ route ấy. <Link ref="turn355763view3" title="Backstage Permission concepts"/> mô tả rõ ranh giới giữa policy decision và plugin enforcement.

## 3. Permission Framework gồm những thành phần nào?

| Thành phần | Vai trò | Ví dụ |
| --- | --- | --- |
| Permission | Định danh hành động cần kiểm soát | `catalog.entity.create`, `todo.create` |
| Policy | Quyết định cho phép hay từ chối | Chỉ nhóm Platform được tạo entity |
| Principal/User | Chủ thể thực hiện hành động | User hoặc service |
| Resource | Đối tượng mà permission áp dụng | Catalog entity, Todo item |
| Rule | Điều kiện có thể đánh giá trên resource | User là owner của entity |
| Condition | Rule đã gắn tham số cụ thể | Entity có owner thuộc Group của user |
| Decision | Kết quả policy | ALLOW, DENY, CONDITIONAL |
| Permission Service | API backend plugin gọi để authorize | `coreServices.permissions` |
| Permissions Registry | Nơi plugin đăng ký permission/resource/rules | `coreServices.permissionsRegistry` |

Policy có thể triển khai theo RBAC (dựa trên vai trò/nhóm), ABAC (dựa trên thuộc tính), quan hệ sở hữu hoặc tích hợp với hệ thống authorization bên ngoài. Permission Framework không bắt buộc tổ chức dùng một mô hình duy nhất; plugin khai báo hành động, còn policy quyết định cách cấp quyền.

### 3.1. Basic permission

Basic permission áp dụng cho hành động không cần đánh giá một resource cụ thể. Ví dụ:

- `todo.create`: tạo một Todo mới.
- `catalog.entity.create`: tạo entity mới.
- `scaffolder.template.execute`: bắt đầu thực thi một template (tùy permission mà plugin cung cấp).

Kết quả là quyết định cuối cùng:

- `ALLOW`: được phép.
- `DENY`: bị từ chối.

Không cần trả conditional decision vì chưa có resource cụ thể để lọc.

### 3.2. Resource permission

Resource permission áp dụng khi quyền phụ thuộc vào một resource:

- Đọc một Catalog entity.
- Sửa một Todo do chính mình tạo.
- Xóa một cấu hình thuộc System mà user sở hữu.

Policy có thể trả:

- `ALLOW`: được phép trên mọi resource thuộc request.
- `DENY`: không được phép.
- `CONDITIONAL`: chỉ được phép trên những resource thỏa điều kiện.

Ví dụ, một user chỉ được đọc Todo do mình tạo. Policy không cần tải tất cả Todo rồi tự lọc; nó có thể trả condition `createdBy = currentUser`, để plugin chuyển thành database query.

### 3.3. Condition và rule

Rule định nghĩa cách kiểm tra resource và cách chuyển điều kiện sang truy vấn dữ liệu:

- `apply(resource, params)`: kiểm tra một resource đã có trong bộ nhớ.
- `toQuery(params)`: chuyển cùng điều kiện thành bộ lọc mà data layer/database có thể thực thi.

Hai hàm phải có kết quả logic tương đương. Nếu `apply` và `toQuery` khác nhau, cùng một user có thể nhìn thấy kết quả khác nhau tùy plugin kiểm tra từng object hay truy vấn hàng loạt.

## 4. Khai báo permission trong plugin

Nên đặt permission definitions trong package dùng chung, ví dụ `plugin-todo-common`, để backend, frontend và permission policy cùng import một định nghĩa. Không đặt permission chỉ trong package backend nếu frontend hoặc policy module cũng cần tham chiếu.

Ví dụ khai báo basic permission và resource permission:

~~~ts
// plugins/todo-common/src/permissions.ts
import { createPermission } from '@backstage/plugin-permission-common';

export const TODO_RESOURCE_TYPE = 'todo-item';

export const todoCreatePermission = createPermission({
  name: 'todo.create',
  attributes: { action: 'create' },
});

export const todoReadPermission = createPermission({
  name: 'todo.read',
  attributes: { action: 'read' },
  resourceType: TODO_RESOURCE_TYPE,
});

export const todoPermissions = [
  todoCreatePermission,
  todoReadPermission,
];
~~~

Các trường:

- `name` là tên duy nhất, có namespace theo plugin để tránh xung đột.
- `attributes.action` mô tả loại hành động như read, create, update hoặc delete.
- `resourceType` gắn permission với loại resource cụ thể. Basic permission không cần trường này.

Permission definitions là hợp đồng giữa plugin và policy. Khi đổi tên permission hoặc resource type, cần cập nhật backend, frontend, policy và cấu hình tích hợp tương ứng.

## 5. Đăng ký permission và resource type

Backend plugin đăng ký basic permissions qua `PermissionsRegistryService.addPermissions`. Với resource permission, plugin đăng ký resource type, permission, rules và cách tải resource.

Ví dụ resource Todo:

~~~ts
// plugins/todo-backend/src/service/rules.ts
import {
  createPermissionResourceRef,
  createPermissionRule,
} from '@backstage/plugin-permission-node';
import * as z from 'zod';
import { TODO_RESOURCE_TYPE } from '@internal/plugin-todo-common';
import type { TodoItem } from './services/TodoListService';

export const todoResourceRef = createPermissionResourceRef<
  TodoItem,
  { createdBy: string }
>().with({
  pluginId: 'todo',
  resourceType: TODO_RESOURCE_TYPE,
});

export const isCreator = createPermissionRule({
  name: 'IS_CREATOR',
  description: 'Allow if the todo was created by the current user',
  resourceRef: todoResourceRef,
  paramsSchema: z.object({
    userRef: z.string(),
  }),
  apply(todo, { userRef }) {
    return todo.createdBy === userRef;
  },
  toQuery({ userRef }) {
    return {
      property: 'createdBy',
      values: [userRef],
    };
  },
});

export const rules = { isCreator };
~~~

Rule `isCreator` biểu diễn điều kiện user hiện tại là người tạo Todo. `apply` kiểm tra object đã tải; `toQuery` cung cấp điều kiện để data layer lọc trực tiếp.

Plugin đăng ký resource type:

~~~ts
// plugins/todo-backend/src/plugin.ts
import {
  coreServices,
  createBackendPlugin,
} from '@backstage/backend-plugin-api';
import { todoCreatePermission, todoReadPermission } from
  '@internal/plugin-todo-common';
import { todoResourceRef, rules } from './service/rules';
import { todoListServiceRef } from './services/TodoListService';
import { createRouter } from './service/router';

export const todoPlugin = createBackendPlugin({
  pluginId: 'todo',
  register(env) {
    env.registerInit({
      deps: {
        permissions: coreServices.permissions,
        permissionsRegistry: coreServices.permissionsRegistry,
        httpAuth: coreServices.httpAuth,
        httpRouter: coreServices.httpRouter,
        todoList: todoListServiceRef,
      },
      async init({
        permissions,
        permissionsRegistry,
        httpAuth,
        httpRouter,
        todoList,
      }) {
        permissionsRegistry.addPermissions([
          todoCreatePermission,
        ]);

        permissionsRegistry.addResourceType({
          resourceRef: todoResourceRef,
          permissions: [todoReadPermission],
          rules: Object.values(rules),
          getResources: async resourceRefs =>
            Promise.all(
              resourceRefs.map(ref =>
                todoList.getTodo({ id: ref }).catch(() => undefined),
              ),
            ),
        });

        const router = await createRouter({
          permissions,
          httpAuth,
          todoList,
        });
        httpRouter.use(router);
      },
    });
  },
});
~~~

`getResources` cho phép framework tải resource khi cần đánh giá conditional decision trên một resource cụ thể. Với resource không tồn tại, trả `undefined`. Nếu plugin không hỗ trợ resource permissions, chỉ cần đăng ký basic permissions.

## 6. Enforce basic permission ở backend route

Với basic permission, backend lấy credentials, gọi `permissions.authorize`, rồi chỉ thực hiện hành động nếu kết quả là `ALLOW`.

~~~ts
import {
  HttpAuthService,
  PermissionsService,
} from '@backstage/backend-plugin-api';
import { NotAllowedError } from '@backstage/errors';
import { AuthorizeResult } from '@backstage/plugin-permission-common';
import Router from 'express-promise-router';
import { todoCreatePermission } from '@internal/plugin-todo-common';
import { todoListServiceRef } from './services/TodoListService';

export async function createRouter({
  httpAuth,
  permissions,
  todoList,
}: {
  httpAuth: HttpAuthService;
  permissions: PermissionsService;
  todoList: typeof todoListServiceRef.T;
}) {
  const router = Router();

  router.post('/todos', async (req, res) => {
    const credentials = await httpAuth.credentials(req, {
      allow: ['user'],
    });

    const [decision] = await permissions.authorize(
      [{ permission: todoCreatePermission }],
      { credentials },
    );

    if (decision.result !== AuthorizeResult.ALLOW) {
      throw new NotAllowedError('You are not permitted to create todos');
    }

    const result = await todoList.createTodo(req.body, { credentials });
    res.status(201).json(result);
  });

  return router;
}
~~~

Thứ tự quan trọng:

1. Xác thực principal từ request.
2. Kiểm tra permission.
3. Validate/chuẩn hóa dữ liệu đầu vào theo schema của plugin.
4. Thực thi business operation.
5. Trả kết quả.

Trong code production, nên validate request body trước khi gọi service và không dùng dữ liệu user gửi lên để tự khẳng định họ là owner. Nếu permission bị DENY, ném `NotAllowedError` hoặc trả lỗi tương ứng trước khi tạo/sửa/xóa dữ liệu.

### 6.1. Không bỏ qua enforcement ở endpoint phụ

Một plugin có thể có nhiều đường dẫn thực hiện cùng một hành động:

| Endpoint | Permission cần kiểm tra |
| --- | --- |
| `POST /todos` | `todo.create` |
| `PUT /todos/:id` | Permission update trên Todo cụ thể |
| `DELETE /todos/:id` | Permission delete trên Todo cụ thể |
| `GET /todos` | Resource read và lọc theo condition |
| `GET /todos/:id` | Resource read trên Todo được yêu cầu |
| `POST /todos/import` | Permission import riêng nếu có hành động import |

Không bảo vệ `POST /todos` rồi bỏ quên route bulk import, endpoint admin hoặc route nội bộ khác có thể tạo cùng dữ liệu. Hãy liệt kê tất cả route và operation có thể đọc/ghi resource.

## 7. Enforce resource permission và conditional decision

Với resource permission, dùng `authorizeConditional`. Kết quả có thể là ALLOW, DENY hoặc CONDITIONAL.

Ví dụ endpoint liệt kê Todo:

~~~ts
router.get('/todos', async (req, res) => {
  const credentials = await httpAuth.credentials(req, {
    allow: ['user'],
  });

  const [decision] = await permissions.authorizeConditional(
    [{ permission: todoReadPermission }],
    { credentials },
  );

  if (decision.result === AuthorizeResult.DENY) {
    throw new NotAllowedError();
  }

  const todos = await todoList.listTodos(
    decision.result === AuthorizeResult.CONDITIONAL
      ? decision.conditions
      : undefined,
  );

  res.json(todos);
});
~~~

Ý nghĩa:

- **DENY:** từ chối request.
- **ALLOW:** policy cho phép đọc toàn bộ tập resource mà route quản lý; không cần filter theo permission condition.
- **CONDITIONAL:** plugin chuyển `decision.conditions` thành filter cho data layer để chỉ trả resource thỏa điều kiện.

Đừng xử lý CONDITIONAL bằng cách trả toàn bộ danh sách rồi ẩn một số item ở frontend. Backend phải lọc dữ liệu trước khi serialize response. Với dữ liệu lớn, nên chuyển condition thành SQL/query filter để không phải tải mọi bản ghi vào bộ nhớ.

### 7.1. Vì sao apply và toQuery phải tương đương?

Giả sử rule kiểm tra Todo có `createdBy` bằng User hiện tại:

- `apply(todo, params)` kiểm tra từng Todo.
- `toQuery(params)` tạo filter cho database.

Nếu `apply` cho phép owner nhưng `toQuery` lọc sai cột, kết quả trên trang chi tiết có thể khác kết quả trong danh sách. Hãy viết test cùng bộ dữ liệu cho cả hai đường đánh giá, gồm owner đúng, owner khác, resource không tồn tại và dữ liệu có giá trị null.

### 7.2. Không tự ý biến DENY thành ALLOW

Nếu policy backend lỗi, permission service không phản hồi hoặc condition không được hỗ trợ, plugin cần xử lý theo hướng an toàn. Không dùng catch-all như:

~~~ts
try {
  await permissions.authorize(...);
} catch {
  // Không làm như thế này:
  return performSensitiveAction();
}
~~~

Lỗi authorization không phải lý do để bỏ qua kiểm tra. Hãy để request thất bại, ghi log phù hợp mà không lộ dữ liệu nhạy cảm và trả lỗi có thể điều tra.

## 8. Frontend: ẩn hoặc disable thao tác bằng usePermission

Frontend có thể gọi permission backend để biết user hiện tại có được thực hiện một thao tác hay không. Hook `usePermission` trả về trạng thái loading và kết quả `allowed`.

~~~tsx
import { usePermission } from '@backstage/plugin-permission-react';
import { todoCreatePermission } from '@internal/plugin-todo-common';

function AddTodoButton({ onAdd }: { onAdd: () => void }) {
  const {
    loading,
    allowed,
  } = usePermission({
    permission: todoCreatePermission,
  });

  if (loading) {
    return null;
  }

  return (
    <Button
      disabled={!allowed}
      onClick={onAdd}
    >
      Create Todo
    </Button>
  );
}
~~~

Khi policy trả DENY, nút bị disable. Cách này giúp người dùng hiểu hành động hiện không khả dụng và tránh tạo request chắc chắn bị từ chối.

Có thể ẩn hẳn thành phần khi không được phép bằng `RequirePermission`:

~~~tsx
import { RequirePermission } from '@backstage/plugin-permission-react';
import { todoCreatePermission } from '@internal/plugin-todo-common';

function TodoActions() {
  return (
    <RequirePermission
      permission={todoCreatePermission}
      errorPage={<></>}
    >
      <AddTodoButton />
    </RequirePermission>
  );
}
~~~

### 8.1. Bảo vệ app-level route

Một số route cấp ứng dụng không thuộc riêng một plugin hoặc cần ẩn cả trang. Ví dụ, chỉ người được phép tạo entity mới nhìn thấy trang Catalog Import:

~~~tsx
import { RequirePermission } from '@backstage/plugin-permission-react';
import { catalogEntityCreatePermission } from
  '@backstage/plugin-catalog-common/alpha';

const routes = (
  <FlatRoutes>
    <Route
      path="/catalog-import"
      element={
        <RequirePermission
          permission={catalogEntityCreatePermission}
        >
          <CatalogImportPage />
        </RequirePermission>
      }
    />
  </FlatRoutes>
);
~~~

Permission import path có thể khác theo phiên bản plugin và API alpha/stable. Hãy dùng permission export do plugin cung cấp; không tự tạo permission có tên giống hệt rồi kỳ vọng backend sẽ nhận diện đó là cùng định nghĩa.

### 8.2. Frontend có thể làm gì?

| UI control | Cách dùng permission |
| --- | --- |
| Button Create/Delete | Disable hoặc hide khi DENY |
| Menu item | Chỉ hiển thị cho nhóm được phép |
| Route | Dùng `RequirePermission` để chặn render trang |
| Tab nhạy cảm | Không render tab khi user không có quyền |
| Form action | Hiển thị lý do hoặc hướng dẫn yêu cầu quyền |
| Danh sách resource | Hiển thị dữ liệu backend đã lọc theo condition |

Frontend không nên tự suy luận quyền chỉ từ Group name, email hoặc annotation rồi quyết định cho phép. Hãy hỏi Permission Framework để nhận policy decision nhất quán.

## 9. Kiểm tra plugin có thật sự enforce ở backend không?

Một plugin được bảo vệ đúng cần có bằng chứng ở cả phần định nghĩa, route và dữ liệu trả về.

### 9.1. Kiểm tra định nghĩa và đăng ký permission

- Permission có tên duy nhất và được export từ common package.
- Basic permission được đăng ký qua `addPermissions`.
- Resource permission có resource type, rules và cách tải resource.
- Permission backend được cài và policy mong muốn đang hoạt động.
- Plugin backend thực sự dùng `coreServices.permissions` và `coreServices.httpAuth`.

### 9.2. Kiểm tra từng backend route

Với từng route, trả lời:

1. Route yêu cầu loại principal nào: user, service hay cả hai?
2. Credentials được lấy bằng `httpAuth.credentials` hay đã được xác minh tương đương?
3. Permission nào được authorize?
4. DENY có dừng request trước khi truy cập dữ liệu hoặc thay đổi trạng thái không?
5. CONDITIONAL có được áp vào query/data layer không?
6. Có endpoint phụ, bulk route, websocket hoặc action path nào bỏ qua kiểm tra không?
7. Lỗi permission backend có dẫn đến fail closed không?

### 9.3. Kiểm tra trực tiếp API, bỏ qua giao diện

Ví dụ người dùng không có quyền tạo Todo:

~~~bash
curl -i -X POST \
  http://localhost:7007/api/todo/todos \
  -H "Authorization: Bearer <BACKSTAGE_USER_TOKEN>" \
  -H "Content-Type: application/json" \
  -d '{"title":"Unauthorized attempt"}'
~~~

Kết quả cần quan sát:

- Request phải bị từ chối theo policy, thường là HTTP 403.
- Database không có Todo mới.
- Audit/log ghi nhận thao tác bị từ chối theo cách không lộ token hoặc nội dung nhạy cảm.

Nếu chỉ UI ẩn nút nhưng curl vẫn tạo được Todo, backend chưa enforce quyền.

### 9.4. Kiểm tra conditional query

Tạo hai user và hai Todo:

| User | Todo | Kết quả mong đợi |
| --- | --- | --- |
| Jane | Todo của Jane | Jane đọc được |
| Jane | Todo của Alex | Jane không đọc được |
| Alex | Todo của Alex | Alex đọc được |
| Alex | Todo của Jane | Alex không đọc được |

Gọi trực tiếp `GET /todos` bằng token của từng user. Response chỉ chứa resource được phép; không được gửi toàn bộ dữ liệu rồi dựa vào frontend để lọc.

## 10. Cấu hình Permission Framework và policy

Backstage có permission backend và permission policy module. Cấu hình bật framework:

~~~yaml
permission:
  enabled: true
~~~

Trong backend, permission backend phải được cài:

~~~ts
backend.add(import('@backstage/plugin-permission-backend'));
~~~

Policy module quyết định cho phép/từ chối. Backstage có module allow-all phục vụ khởi tạo/thử nghiệm; nếu module này đang được cài, mọi permission có thể được cho phép theo policy đó. Khi triển khai policy riêng, cần thay allow-all bằng module policy của tổ chức và xác minh module đang hoạt động.

Ví dụ minh họa policy:

~~~ts
import {
  AuthorizeResult,
  isPermission,
} from '@backstage/plugin-permission-common';
import {
  PermissionPolicy,
} from '@backstage/plugin-permission-node';
import { todoCreatePermission } from
  '@internal/plugin-todo-common';

export class PlatformPermissionPolicy implements PermissionPolicy {
  async handle(request, user) {
    if (isPermission(request.permission, todoCreatePermission)) {
      const groups = user?.info.ownershipEntityRefs ?? [];
      const canCreate = groups.includes(
        'group:default/team-platform',
      );

      return {
        result: canCreate
          ? AuthorizeResult.ALLOW
          : AuthorizeResult.DENY,
      };
    }

    return { result: AuthorizeResult.DENY };
  }
}
~~~

Ví dụ trên chỉ minh họa RBAC theo ownership reference. Policy production cần xử lý đầy đủ các permission được cài, resource conditions, principal service và các hành động hệ thống. Không dùng một nhánh `ALLOW` chung cho mọi permission chưa biết; nếu không có quy tắc phù hợp, nên từ chối theo mặc định hoặc áp dụng quyết định đã được phê duyệt rõ ràng.

### 10.1. Policy không tự bảo vệ plugin chưa tích hợp

Ngay cả khi permission backend đang hoạt động và policy trả DENY, một plugin route không gọi Permission Service vẫn có thể tiếp tục xử lý request nếu route không có cơ chế bảo vệ khác. Vì vậy, cần xác minh hai điều độc lập:

- Policy module đang trả đúng decision.
- Plugin backend thực sự gọi authorization và enforce decision.

## 11. Các tình huống trong DEVOPS_BACKSTAGE

### 11.1. Software Catalog

Ví dụ quyền:

- Đọc entity.
- Tạo entity hoặc đăng ký location.
- Sửa metadata.
- Xóa entity hoặc unregister location.

Catalog plugin có các permission riêng cho thao tác này. Hãy dùng permission export của đúng phiên bản Catalog plugin và kiểm tra backend route tương ứng đã enforce permission. Việc ẩn nút Import hoặc Delete trong UI không bảo vệ endpoint nếu backend route không kiểm tra.

### 11.2. Software Templates / Scaffolder

Một template có thể tạo repository, cấu hình CI/CD hoặc cấp tài nguyên. Chỉ kiểm tra quyền ở nút **Create** là chưa đủ. Cần xem xét quyền ở từng bước:

- Người dùng có được phép xem/chạy template không?
- Người dùng có được phép thực thi action cụ thể không?
- Backend action có kiểm tra permission/authorization và credential không?
- Hệ thống đích có kiểm tra quyền của token/service account không?

Template execution có thể bao gồm nhiều permission requests xuyên suốt workflow. Policy phải phù hợp với hành động thực tế, còn backend plugin/action phải enforce ở điểm thực thi.

### 11.3. TechDocs và tài liệu nội bộ

Nếu tài liệu có thông tin nhạy cảm, cần xác định plugin phục vụ tài liệu có hỗ trợ permission/resource authorization hay không. Việc ẩn tab TechDocs ở frontend không đủ nếu static content hoặc backend route vẫn truy cập công khai. Kiểm tra quyền ở nơi trả nội dung và storage/proxy phục vụ tài liệu.

### 11.4. Plugin DevOps nội bộ

Với plugin quản lý deployment:

| Hành động | Permission gợi ý |
| --- | --- |
| Xem deployment | `deployment.read` |
| Trigger deployment | `deployment.create` hoặc `deployment.trigger` |
| Hủy deployment | `deployment.cancel` |
| Xem secret metadata | `deployment.secret.read` |
| Thay đổi cấu hình production | `deployment.config.update` |

Tên permission trên là ví dụ do tổ chức tự định nghĩa. Resource permission có thể giới hạn theo environment, System, owner hoặc project. Các hành động production cần xác thực principal, permission, approval và quyền của hệ thống đích.

## 12. Lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân | Cách xử lý |
| --- | --- | --- |
| Nút bị ẩn nhưng API vẫn hoạt động | Chỉ kiểm tra quyền ở frontend | Thêm permission enforcement vào backend route |
| Permission luôn ALLOW | Allow-all policy vẫn đang được cài hoặc policy nhánh mặc định cho phép | Kiểm tra module policy và default branch |
| Permission luôn DENY | Permission chưa đăng ký, sai tên hoặc policy không nhận diện | Kiểm tra common package, registry và policy |
| Route không nhận user credentials | HttpAuth không cho phép principal phù hợp hoặc request thiếu token | Kiểm tra `httpAuth.credentials` và token |
| Resource list lộ dữ liệu người khác | Conditional decision không được áp vào query | Chuyển conditions xuống data layer |
| UI nhấp nháy nút trước khi biết quyền | Bỏ qua trạng thái `loading` | Không render hoặc disable tạm thời trong lúc kiểm tra |
| Một endpoint được bảo vệ, endpoint khác không | Chỉ kiểm tra một route | Lập inventory toàn bộ route/action và kiểm tra từng đường |
| Custom rule cho kết quả không nhất quán | `apply` và `toQuery` khác logic | Viết test dùng chung bộ case cho hai hàm |
| Permission backend lỗi nhưng thao tác vẫn chạy | Code catch lỗi rồi tiếp tục | Fail closed và không thực thi business operation |
| Policy thay đổi nhưng UI chưa cập nhật | Frontend cache permission hoặc session/identity cũ | Làm mới quyết định theo API/hook và kiểm tra session |
| User thuộc nhóm đúng nhưng vẫn bị DENY | Ownership references hoặc Group membership chưa cập nhật | Kiểm tra identity resolver, Catalog relations và token/user info |

## 13. Checklist kiểm tra bảo vệ plugin

### Backend enforcement

- [ ] Liệt kê toàn bộ HTTP routes, actions, background jobs và operation có tác động.
- [ ] Xác định permission cho từng hành động.
- [ ] Lấy credentials từ HttpAuth Service.
- [ ] Gọi Permissions Service tại backend.
- [ ] DENY dừng xử lý trước khi truy cập dữ liệu/thay đổi trạng thái.
- [ ] CONDITIONAL được áp vào resource hoặc database query.
- [ ] Không có endpoint phụ hoặc bulk operation bỏ qua kiểm tra.
- [ ] Lỗi permission backend dẫn đến fail closed.
- [ ] Không tin user ID, owner hoặc Group do client tự gửi mà chưa xác minh.

### Frontend gating

- [ ] Dùng `usePermission` cho button/action cần kiểm soát.
- [ ] Dùng `RequirePermission` cho route hoặc phần giao diện cần ẩn.
- [ ] Xử lý trạng thái loading và error.
- [ ] Không dùng frontend visibility làm ranh giới bảo mật.
- [ ] Không nhúng secret hoặc quyết định quyền vào bundle frontend.

### Kiểm thử

- [ ] Test user được phép.
- [ ] Test user bị từ chối.
- [ ] Test service principal nếu endpoint hỗ trợ.
- [ ] Test request trực tiếp không qua UI.
- [ ] Test conditional read với dữ liệu của nhiều owner.
- [ ] Test quyền ở bulk API và background execution.
- [ ] Test khi policy backend không khả dụng.
- [ ] Kiểm tra log/audit không lộ token hoặc dữ liệu nhạy cảm.

## 14. Bài thực hành định hướng

Hãy xây một plugin `deployment` cho DEVOPS_BACKSTAGE, cho phép xem và trigger deployment:

1. Tạo package `deployment-common` và định nghĩa `deployment.read`, `deployment.trigger`.
2. Đăng ký basic permissions bằng `PermissionsRegistryService`.
3. Dùng `coreServices.httpAuth` và `coreServices.permissions` trong backend plugin.
4. Bảo vệ `GET /deployments` bằng resource permission và conditional decision theo System/owner.
5. Bảo vệ `POST /deployments/:id/trigger` bằng basic/resource permission phù hợp.
6. Áp dụng condition vào truy vấn database, bảo đảm không trả deployment của System khác.
7. Viết policy cho phép nhóm Platform trigger staging; chỉ nhóm Release Managers được trigger production.
8. Dùng `usePermission` để disable nút Trigger khi không được phép.
9. Dùng `RequirePermission` để giới hạn trang quản trị deployment.
10. Gọi API trực tiếp bằng token của user không có quyền và xác minh backend trả DENY.
11. Thử tắt permission backend hoặc làm policy lỗi trong môi trường test; xác minh thao tác không tiếp tục.
12. Kiểm tra audit log ghi principal, permission, resource và kết quả nhưng không ghi token.

**Kết quả mong đợi:** người học có thể kiểm tra một plugin Backstage có thực sự enforce quyền ở backend hay chỉ ẩn thao tác ở frontend; biết khai báo permission, tích hợp Permission Service, xử lý conditional decisions và xác minh bằng request trực tiếp.

## Tài liệu tham khảo

- [Backstage – Permissions Overview](https://backstage.io/docs/permissions/overview/)
- [Backstage – Permission Concepts](https://backstage.io/docs/permissions/concepts/)
- [Backstage – Getting Started with Permissions](https://backstage.io/docs/permissions/getting-started/)
- [Backstage – Integrating Plugins with the Permission Framework](https://backstage.io/docs/next/golden-path/plugins/integrations/permissions/)
- [Backstage – Permissions Service](https://backstage.io/docs/backend-system/core-services/permissions/)
- [Backstage – Frontend Integration](https://backstage.io/docs/permissions/frontend-integration/)
- [Backstage – Frontend Components with Authorization](https://backstage.io/docs/permissions/plugin-authors/05-frontend-authorization/)
- [Backstage – Defining Custom Permission Rules](https://backstage.io/docs/permissions/custom-rules/)
