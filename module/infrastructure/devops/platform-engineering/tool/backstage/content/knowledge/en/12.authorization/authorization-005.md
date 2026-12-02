# Sử dụng allow, deny và conditional decisions

> **Học phần:** DEVOPS_BACKSTAGE  
> **Chương:** Phân quyền  
> **Mục tiêu:** Hiểu và sử dụng ba dạng quyết định của Backstage Permission Framework để kiểm soát hành động trên Software Catalog, Software Templates và các plugin DevOps. Bài học tập trung vào ý nghĩa của ALLOW, DENY, CONDITIONAL, cách plugin thực thi quyết định và cách kiểm thử để tránh lộ dữ liệu hoặc cho phép thao tác ngoài ý muốn.

## 1. Ba quyết định trong mô hình authorization

Backstage Permission Framework nhận yêu cầu phân quyền từ plugin, chuyển yêu cầu tới permission policy và trả quyết định để plugin thực thi. Policy xác định người dùng có được phép thực hiện hành động hay không; plugin backend chịu trách nhiệm áp dụng quyết định lên dữ liệu hoặc thao tác thật.

Có ba dạng kết quả quan trọng:

| Quyết định | Ý nghĩa | Khi nào dùng |
| --- | --- | --- |
| ALLOW | Cho phép hành động theo permission được hỏi | Policy đã đủ thông tin để xác định người dùng được phép |
| DENY | Từ chối hành động | Policy xác định người dùng không được phép hoặc không đáp ứng yêu cầu |
| CONDITIONAL | Giao điều kiện cho plugin sở hữu resource đánh giá trên từng resource | Quyền phụ thuộc thuộc tính của resource như owner, trạng thái hoặc nhãn |

CONDITIONAL không phải một lời cho phép hoàn tất. Nó là một quyết định có điều kiện: plugin phải áp dụng điều kiện lên resource trước khi trả dữ liệu hoặc thực hiện hành động.

Ví dụ, policy có thể chưa biết một component cụ thể thuộc Group nào khi nhận yêu cầu. Thay vì tải component vào policy để tự quyết định, policy trả điều kiện “chỉ cho phép nếu người dùng là owner”. Catalog plugin sẽ áp dụng điều kiện đó lên entity và chỉ trả về entity phù hợp.

~~~mermaid
flowchart TD
  Request["Request<br/>principal + permission"] --> Policy["Permission policy"]
  Policy --> Decision{"Policy decision"}
  Decision -->|"ALLOW"| Allow["Cho phép theo permission"]
  Decision -->|"DENY"| Deny["Từ chối"]
  Decision -->|"CONDITIONAL"| Condition["Rule + parameters"]
  Condition --> Plugin["Plugin sở hữu resource"]
  Plugin --> Evaluate{"Resource thỏa điều kiện?"}
  Evaluate -->|"Có"| ResourceAllow["Cho phép resource này"]
  Evaluate -->|"Không"| ResourceDeny["Ẩn hoặc từ chối resource"]
~~~

## 2. Hiểu đúng trách nhiệm: policy quyết định, plugin thực thi

Permission Framework tách hai trách nhiệm:

- **Decision:** policy trả lời yêu cầu dựa trên principal và permission.
- **Enforcement:** plugin backend bảo đảm dữ liệu hoặc thao tác thực tế tuân theo quyết định.

Ví dụ, policy trả DENY cho quyền xóa entity Catalog. Catalog backend phải kiểm tra quyền trước khi xóa entity. Nếu plugin chỉ hỏi policy nhưng vẫn thực hiện thao tác khi nhận DENY, chính sách không có tác dụng.

Ngược lại, policy trả CONDITIONAL cho quyền đọc entity chỉ có ý nghĩa khi Catalog plugin lọc entity theo điều kiện trước khi trả kết quả. Nếu backend trả toàn bộ entity rồi để frontend tự ẩn một số hàng, dữ liệu đã bị tiết lộ qua API.

~~~mermaid
sequenceDiagram
  participant User as Người dùng
  participant UI as Frontend
  participant Plugin as Plugin Backend
  participant Permission as Permission Backend
  participant Policy as Policy
  participant Data as Data Store

  User->>UI: Yêu cầu xem hoặc thay đổi resource
  UI->>Plugin: Gọi API
  Plugin->>Permission: authorize(permission, credentials)
  Permission->>Policy: Đánh giá policy
  Policy-->>Permission: ALLOW / DENY / CONDITIONAL
  Permission-->>Plugin: Decision
  alt ALLOW
    Plugin->>Data: Đọc hoặc thay đổi dữ liệu
    Data-->>Plugin: Kết quả
    Plugin-->>UI: Trả kết quả
  else DENY
    Plugin-->>UI: Từ chối truy cập
  else CONDITIONAL
    Plugin->>Data: Áp dụng rule/condition
    Data-->>Plugin: Chỉ resource thỏa điều kiện
    Plugin-->>UI: Trả dữ liệu đã lọc
  end
~~~

Permission Framework không tự bảo vệ mọi endpoint trong Backstage. Plugin cần khai báo permission và tích hợp enforcement tại các điểm cần bảo vệ. Endpoint của plugin chưa tích hợp permission check vẫn cần được xem xét riêng.

## 3. ALLOW: quyết định cho phép dứt khoát

ALLOW phù hợp khi policy đã đủ thông tin để cho phép hành động mà không cần kiểm tra thêm trên từng resource.

Ví dụ, tổ chức cho phép mọi nhân viên nội bộ đọc một danh mục service công khai nội bộ. Nếu policy đã xác định principal thuộc nhóm nhân viên hợp lệ, có thể trả ALLOW cho permission đọc danh mục đó.

Ví dụ policy đơn giản:

~~~typescript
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
    user?: PolicyQueryUser,
  ): Promise<PolicyDecision> {
    if (
      request.permission.name === 'catalog.entity.read' &&
      user
    ) {
      return { result: AuthorizeResult.ALLOW };
    }

    return { result: AuthorizeResult.DENY };
  }
}
~~~

Đây là ví dụ minh họa cách trả decision. Trong ứng dụng thật, không nên dùng điều kiện “có user là cho phép đọc mọi entity” nếu Catalog có dữ liệu giới hạn theo nhóm, môi trường hoặc phân loại. Cần kiểm tra loại permission, danh tính và chính sách dữ liệu thực tế.

### 3.1. ALLOW không có nghĩa là mọi hành động đều được phép

Một principal có thể được cho phép đọc nhưng bị từ chối cập nhật hoặc xóa. Ví dụ:

| Permission | Decision ví dụ |
| --- | --- |
| catalog.entity.read | ALLOW |
| catalog.entity.update | CONDITIONAL theo owner |
| catalog.entity.delete | DENY |
| scaffolder.task.create | ALLOW với template được duyệt |
| platform.deployment.production | DENY nếu thiếu release role |

Hãy tách permission theo hành động. Một quyết định cho phép đọc không được dùng lại để suy ra quyền ghi, xóa, chạy template hoặc deploy.

### 3.2. Tránh allow-by-default ngoài chủ đích

Một policy có thể viết:

~~~typescript
if (request.permission.name === 'catalog.entity.delete') {
  return { result: AuthorizeResult.DENY };
}

return { result: AuthorizeResult.ALLOW };
~~~

Đoạn code này chỉ chặn xóa entity; mọi permission khác đều được cho phép. Đây là mô hình **allow-by-default**. Nó hữu ích trong ví dụ học tập hoặc khi policy chủ ý chỉ hạn chế một hành động, nhưng có thể tạo lỗ hổng khi plugin mới bổ sung permission mà policy chưa biết.

Với các thao tác nhạy cảm, thường nên dùng allowlist permission và mặc định từ chối:

~~~typescript
const explicitlyAllowed = new Set([
  'catalog.entity.read',
  'catalog.entity.refresh',
]);

if (explicitlyAllowed.has(request.permission.name)) {
  return { result: AuthorizeResult.ALLOW };
}

return { result: AuthorizeResult.DENY };
~~~

Đây vẫn chỉ là ví dụ cơ bản. Policy thực tế cần xét principal, resource type, environment và các điều kiện nghiệp vụ. Khi thêm plugin hoặc nâng cấp Backstage, phải rà soát các permission mới để quyết định có cấp hay không.

## 4. DENY: từ chối dứt khoát

DENY được dùng khi policy đã biết hành động không được phép. Ví dụ:

- Người dùng không có role release không được deploy production.
- Người dùng không được xóa entity nếu tổ chức cấm xóa trực tiếp.
- Tài khoản khách không được tạo repository nội bộ.
- Principal không xác thực hoặc không được ánh xạ không được thực hiện hành động cần danh tính.
- Permission chưa được policy nhận diện không được tự động cấp trong mô hình default-deny.

Ví dụ chặn quyền xóa entity Catalog:

~~~typescript
if (request.permission.name === 'catalog.entity.delete') {
  return {
    result: AuthorizeResult.DENY,
  };
}
~~~

Trong policy đầy đủ, nên dùng permission constant và helper type guard của package tương ứng nếu plugin cung cấp, thay vì phụ thuộc chuỗi tên permission viết tay. Điều này giúp kiểm tra kiểu và giảm lỗi khi permission được đổi tên hoặc package cập nhật.

### 4.1. DENY khác với lỗi hệ thống

Không nên biến mọi lỗi kỹ thuật thành ALLOW để giữ giao diện hoạt động. Cũng không nên nhầm một lỗi mạng tới permission backend với một quyết định DENY hợp lệ.

| Tình huống | Cách hiểu |
| --- | --- |
| Policy trả DENY | Quyết định từ chối có chủ đích |
| Permission backend timeout | Không nhận được quyết định; xử lý theo fail-safe của plugin/hệ thống |
| Không xác định được principal | Thiếu danh tính tin cậy; không tự suy ra quyền |
| Resource không tồn tại | Trả lỗi tài nguyên phù hợp; không dùng ALLOW để bỏ qua kiểm tra |
| Plugin chưa đăng ký permission | Lỗi tích hợp/cấu hình cần điều tra |

Đối với hành động có side effect như tạo repository, xóa entity, cấp secret hoặc deploy, khi không thể xác minh quyền thì không thực hiện hành động. Ghi log đủ để điều tra nhưng không ghi token hoặc dữ liệu nhạy cảm.

## 5. CONDITIONAL: quyết định dựa trên thuộc tính resource

Conditional decision được dùng khi policy cần plugin kiểm tra một điều kiện trên resource cụ thể.

Ví dụ:

- Chỉ cho phép sửa component nếu người dùng là owner.
- Chỉ cho phép đọc deployment nếu component thuộc nhóm được phép.
- Chỉ cho phép cập nhật bản ghi nếu người dùng là tác giả.
- Chỉ hiển thị entity có annotation phân loại phù hợp.
- Chỉ cho phép deploy khi resource thuộc môi trường staging.

Một conditional decision gồm:

1. **Permission:** hành động đang được yêu cầu.
2. **Rule:** phép kiểm tra trên resource, ví dụ isEntityOwner.
3. **Parameters:** dữ liệu để rule đánh giá, ví dụ danh sách ownership claims.
4. **Resource:** đối tượng mà plugin sở hữu và có thể kiểm tra.

Policy không nhất thiết phải tải resource hoặc biết cấu trúc dữ liệu riêng của plugin. Plugin nhận condition và áp dụng nó trên dữ liệu của mình.

### 5.1. Conditional không phải là approval workflow

Conditional decision không có nghĩa “đang chờ quản lý phê duyệt” hoặc “được phép nếu sau này ai đó đồng ý”. Nó là một điều kiện logic có thể đánh giá được ngay trên resource.

Nếu nghiệp vụ cần approval, ví dụ deployment production cần hai người phê duyệt, hãy mô hình hóa approval workflow riêng. Permission policy có thể kiểm tra trạng thái approval đã được lưu và xác thực, rồi trả ALLOW, DENY hoặc một conditional decision phù hợp.

### 5.2. Nhiều điều kiện

Một policy có thể kết hợp nhiều rule, ví dụ:

- Người dùng thuộc Group owner.
- Resource có lifecycle là production.
- Environment của request là staging.
- Entity không bị đánh dấu archived.

Kết quả chỉ được chấp nhận khi logic kết hợp điều kiện cho kết quả đúng. Hãy thiết kế rule và tổ hợp điều kiện rõ ràng, kiểm tra trường hợp thiếu dữ liệu và tránh dùng giá trị mặc định để vô tình cấp quyền.

## 6. Basic permission và resource permission

Backstage phân biệt permission cơ bản và permission gắn với resource.

| Loại | Đặc điểm | Decision phù hợp |
| --- | --- | --- |
| Basic permission | Không phụ thuộc vào một resource cụ thể | ALLOW hoặc DENY |
| Resource permission | Hành động trên resource cụ thể; quyền có thể phụ thuộc thuộc tính resource | ALLOW, DENY hoặc CONDITIONAL |

Ví dụ:

- Tạo một Scaffolder task có thể là basic permission vì task chưa tồn tại.
- Cập nhật một entity Catalog là resource permission vì policy cần xét entity cụ thể.
- Đọc một danh sách entity là resource permission dạng collection; plugin có thể áp dụng condition để lọc danh sách.
- Deploy một component cụ thể có thể là resource permission nếu policy xét owner, lifecycle hoặc environment của component.

Một permission được khai báo với resourceType để biểu thị nó được kiểm tra trong ngữ cảnh resource type tương ứng. Plugin phải đăng ký resource type và rule tương ứng để conditional decision có thể được thực thi.

## 7. Ví dụ Catalog: chỉ owner được unregister entity

Một ví dụ điển hình trong Backstage là giới hạn quyền unregister entity theo ownership. Policy lấy ownership claims của user rồi trả conditional decision để Catalog kiểm tra owner trên entity.

~~~typescript
import {
  AuthorizeResult,
  PolicyDecision,
  isResourcePermission,
} from '@backstage/plugin-permission-common';

import {
  catalogConditions,
  createCatalogConditionalDecision,
} from '@backstage/plugin-catalog-backend/alpha';

import {
  PermissionPolicy,
  PolicyQuery,
  PolicyQueryUser,
} from '@backstage/plugin-permission-node';

import { UserInfoService } from '@backstage/backend-plugin-api';

export class CustomPolicy implements PermissionPolicy {
  constructor(private readonly userInfo: UserInfoService) {}

  async handle(
    request: PolicyQuery,
    user?: PolicyQueryUser,
  ): Promise<PolicyDecision> {
    if (isResourcePermission(request.permission, 'catalog-entity')) {
      const ownershipEntityRefs = user
        ? (await this.userInfo.getUserInfo(user.credentials))
            .ownershipEntityRefs
        : [];

      return createCatalogConditionalDecision(
        request.permission,
        catalogConditions.isEntityOwner({
          claims: ownershipEntityRefs,
        }),
      );
    }

    return { result: AuthorizeResult.DENY };
  }
}
~~~

Ví dụ dựa trên Catalog condition exports hiện được tài liệu Backstage đặt trong alpha package. Kiểm tra API và package của phiên bản đang dùng trước khi áp dụng. Chính sách trên có chủ ý mặc định từ chối mọi permission không phải resource permission của Catalog; ứng dụng thật cần bổ sung các permission hợp lệ khác theo yêu cầu.

### 7.1. Điều gì xảy ra khi user không có ownership claims?

Ví dụ dùng mảng rỗng khi không có user hoặc không lấy được ownership claims. Khi đó điều kiện owner không khớp với entity, nên không cấp quyền theo ownership.

Đây là hành vi an toàn hơn việc coi thiếu danh tính là owner. Cần kiểm tra identity resolver và Group membership để bảo đảm ownership claims được tạo đúng.

### 7.2. Permission tạo entity không thể dùng cùng condition owner

Một entity chưa được tạo chưa có owner field để kiểm tra. Vì vậy, các permission tạo entity thường cần definitive decision. Có thể dựa trên principal, role, template allowlist hoặc giới hạn namespace/tổ chức để quyết định tạo entity.

Không cố tạo condition is owner cho resource chưa tồn tại. Hãy kiểm tra permission có resource type hay không và dùng decision tương ứng.

## 8. Plugin phải hỗ trợ conditional decision như thế nào?

Khi xây dựng backend plugin riêng, chỉ khai báo permission là chưa đủ. Plugin cần cung cấp các thành phần để framework biết resource là gì và đánh giá condition ra sao.

Các bước khái quát:

1. Khai báo permission bằng createPermission.
2. Với resource permission, khai báo resourceType.
3. Đăng ký permission trong PermissionsRegistryService.
4. Định nghĩa PermissionResourceRef cho resource type.
5. Định nghĩa rule bằng createPermissionRule.
6. Cung cấp apply để đánh giá một resource.
7. Cung cấp toQuery nếu muốn chuyển condition thành filter ở datastore.
8. Đăng ký getResources, danh sách permissions và rules với registry.
9. Export condition helpers để policy module có thể tạo conditional decision.
10. Gọi authorization trong backend route trước khi trả dữ liệu hoặc thực thi hành động.

Ví dụ rule owner cho một resource Todo:

~~~typescript
export const isOwner = createPermissionRule({
  name: 'IS_OWNER',
  description: 'Only the owner can update this resource',
  resourceRef: todoListPermissionResourceRef,
  paramsSchema: z.object({
    userId: z.string(),
  }),
  apply: (resource: Todo, { userId }) => {
    return resource.author === userId;
  },
  toQuery: ({ userId }) => ({
    property: 'author',
    values: [userId],
  }),
});
~~~

- apply đánh giá một resource cụ thể.
- toQuery biểu diễn điều kiện thành filter có thể áp dụng trong truy vấn.
- paramsSchema kiểm tra cấu trúc tham số của rule.
- resourceRef liên kết rule với plugin và resource type.

Không phải datastore nào cũng hỗ trợ cùng kiểu query. toQuery phải tương ứng với filter mà repository/data layer thực sự hiểu. Nếu không thể chuyển điều kiện thành query, plugin phải có cách lọc an toàn và không làm lộ dữ liệu qua pagination.

## 9. Authorize một resource và authorize một collection

Cách plugin gọi permission service phụ thuộc vào việc đang thao tác một resource cụ thể hay danh sách resource.

### 9.1. Một resource cụ thể

Ví dụ một route cập nhật Todo gửi resource reference để framework biết resource nào đang được kiểm tra:

~~~typescript
const decision = (
  await permissions.authorize(
    [
      {
        permission: todoListUpdatePermission,
        resourceRef: todoId,
      },
    ],
    { credentials },
  )
)[0];

if (decision.result !== AuthorizeResult.ALLOW) {
  throw new NotAllowedError('Unauthorized');
}

await todoList.update(todoId, input);
~~~

Ví dụ này minh họa một luồng mà resource type/rules đã được đăng ký và plugin cung cấp resource lookup. Trong triển khai thật, cần dùng đúng kiểu resource reference và cơ chế conditional evaluation của phiên bản Backstage. Không tự coi một conditional result là ALLOW nếu plugin chưa đánh giá rule.

### 9.2. Một collection hoặc danh sách phân trang

Với collection, plugin có thể gọi authorizeConditional để nhận condition rồi chuyển condition xuống data layer:

~~~typescript
const decision = (
  await permissions.authorizeConditional(
    [{ permission: todoListReadPermission }],
    { credentials },
  )
)[0];

if (decision.result === AuthorizeResult.DENY) {
  throw new NotAllowedError();
}

const result = await todoList.listTodos(
  decision.result === AuthorizeResult.CONDITIONAL
    ? decision.conditions
    : undefined,
);

res.json(result);
~~~

Trong ví dụ này:

- DENY: không trả danh sách.
- ALLOW: truy vấn theo phạm vi dữ liệu mà permission cho phép.
- CONDITIONAL: chuyển conditions thành filter để chỉ lấy resource thỏa điều kiện.

Tên hàm list và cách truyền filter là ví dụ của plugin. Data layer cần thực sự áp dụng filter; không được bỏ qua conditions.

### 9.3. Vì sao cần lọc trước khi phân trang?

Giả sử người dùng chỉ được xem 10 component thuộc Group của họ. Nếu backend lấy 20 component đầu tiên, phân trang rồi mới lọc ở bộ nhớ, người dùng có thể nhận ít hơn 10 kết quả dù còn component được phép ở trang tiếp theo. Metadata phân trang cũng có thể tiết lộ tổng số entity ngoài quyền.

Tốt nhất, plugin chuyển condition thành query filter ở datastore trước khi tính tổng số bản ghi, phân trang và trả kết quả. Đây là lý do toQuery quan trọng với collection lớn.

## 10. Áp dụng decisions trong Backstage

| Tính năng | Ví dụ ALLOW | Ví dụ DENY | Ví dụ CONDITIONAL |
| --- | --- | --- | --- |
| Software Catalog | Cho đọc metadata nội bộ | Cấm unregister entity | Chỉ xem entity do Group của user sở hữu |
| Software Templates | Cho chạy template tạo project dev | Cấm template tạo cluster production | Chỉ chạy template cho namespace/team được phép |
| TechDocs | Cho đọc docs nội bộ | Chặn docs nhạy cảm | Chỉ đọc docs của entity thuộc domain được cấp |
| CI/CD plugin | Cho xem pipeline | Cấm deploy production | Chỉ deploy service thuộc team và environment phù hợp |
| Kubernetes plugin | Cho xem cluster status | Cấm xóa namespace | Chỉ thao tác resource trong namespace được cấp |

Bảng này là ví dụ thiết kế. Các plugin chỉ được bảo vệ khi chúng khai báo permission và thực thi permission check. Không suy luận rằng bật Permission Framework sẽ tự động áp dụng quyền cho mọi plugin.

### 10.1. Software Templates có thể yêu cầu nhiều permission

Một lần chạy template có thể gồm nhiều hành động:

- Đọc template.
- Tạo Scaffolder task.
- Đọc skeleton từ repository.
- Tạo repository hoặc pull request.
- Gọi action nội bộ hoặc hệ thống cloud.
- Ghi thông tin vào Catalog.

Một decision ALLOW cho việc tạo task không đồng nghĩa mọi action trong template đều được phép. Plugin/action có thể cần permission riêng và phải kiểm tra tại thời điểm thực thi.

### 10.2. TechDocs và plugin đọc dữ liệu

Nếu policy giới hạn entity hoặc tài liệu theo owner/domain, plugin cần bảo đảm cả API metadata và nội dung tài liệu tuân theo chính sách. Chỉ ẩn liên kết TechDocs ở frontend là chưa đủ nếu endpoint nội dung vẫn có thể được gọi trực tiếp.

## 11. Bật Permission Framework và kiểm tra policy thực sự được dùng

Trong cấu hình Backstage, cần bật permission framework theo cấu hình của phiên bản:

~~~yaml
permission:
  enabled: true
~~~

Backend cần đăng ký permission backend và policy module tương ứng. Các ứng dụng khởi tạo từ template có thể đang đăng ký allow-all policy mặc định. Khi đưa custom policy vào sử dụng, kiểm tra backend registration để custom policy thực sự thay thế allow-all policy.

Ví dụ cấu trúc backend hiện đại:

~~~typescript
backend.add(import('@backstage/plugin-permission-backend'));
backend.add(
  import('@internal/backstage-plugin-permission-backend-module-custom'),
);
~~~

Tên package và cách đăng ký module phụ thuộc workspace. Đối chiếu scaffold và tài liệu phiên bản hiện tại.

Một checklist cấu hình:

- Permission backend được đăng ký.
- Custom policy module được đăng ký.
- Allow-all policy mặc định không còn ghi đè policy mong muốn.
- permission.enabled được bật theo hướng dẫn triển khai.
- Identity resolver cung cấp User/Group claims phù hợp.
- Plugin khai báo permission và tích hợp enforcement.
- Policy có nhánh xử lý permission chưa biết.
- Có kiểm thử cả ALLOW, DENY và CONDITIONAL.

**Lưu ý:** Permission framework không tự bảo vệ các endpoint của plugin chưa tích hợp. Cần kiểm tra plugin nào đã hỗ trợ permission và plugin nào còn phải bổ sung enforcement.

## 12. Kiểm thử decision và enforcement

Một policy cần được kiểm thử từ cả hai phía: decision trả về và hành vi thực tế của plugin.

### 12.1. Ma trận kiểm thử cơ bản

| Principal | Permission | Resource | Decision mong đợi | Kết quả thực thi |
| --- | --- | --- | --- | --- |
| User nội bộ | catalog.entity.read | Entity công khai | ALLOW | Trả entity |
| User ngoài owner group | catalog.entity.delete | Component Payments | DENY | Không xóa |
| Thành viên owner group | catalog.entity.delete | Component Payments | CONDITIONAL | Catalog kiểm tra owner rồi mới cho xóa |
| User không có identity | Permission owner-based | Component bất kỳ | CONDITIONAL với claims rỗng hoặc DENY theo policy | Không được cấp quyền do thiếu danh tính |
| Developer | deployment.production | payments-api | DENY | Không gọi CI/CD |
| Release manager | deployment.production | payments-api | ALLOW khi đủ điều kiện | Cho phép theo workflow |
| User | Permission chưa được policy nhận diện | Resource bất kỳ | DENY theo default-deny | Không thực thi |

### 12.2. Test các đường gọi API trực tiếp

- Gọi API khi UI đã ẩn nút thao tác.
- Gọi API bằng user không thuộc owner group.
- Gọi API với entity reference thuộc nhóm khác.
- Gọi API khi thiếu identity hoặc session hết hạn.
- Gọi API với resource không tồn tại.
- Gọi API khi permission backend timeout.
- Gọi API qua pagination để kiểm tra filter không làm lộ entity.

Kết quả phải giống nhau dù request đến từ nút UI, curl, script hoặc một client khác.

### 12.3. Test condition và query translation

Nếu plugin dùng toQuery, kiểm tra:

- Query chỉ trả resource thỏa rule.
- Tổng số bản ghi phản ánh tập dữ liệu được phép.
- Offset/limit không bỏ sót resource được phép.
- Filter được kết hợp đúng với filter nghiệp vụ.
- Condition rỗng hoặc tham số sai không tạo query mở rộng quyền.
- Query planner và index vẫn đáp ứng tải thực tế.

## 13. Những sai lầm phổ biến

| Sai lầm | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Coi CONDITIONAL là ALLOW | Plugin có thể trả toàn bộ dữ liệu | Bắt buộc áp dụng condition trên resource |
| Chỉ kiểm tra permission ở frontend | API trực tiếp vẫn thực hiện được thao tác | Enforce ở backend |
| Policy mặc định ALLOW mọi permission chưa biết | Plugin mới có thể vô tình được cấp quyền | Default-deny cho action nhạy cảm |
| Dùng condition cho permission không có resource | Không có đối tượng để đánh giá | Dùng definitive decision |
| Policy tự tải mọi resource | Tăng coupling và tải lớn | Trả condition để plugin sở hữu resource đánh giá |
| Lọc collection sau pagination | Sai tổng số, thiếu kết quả và có thể rò rỉ metadata | Dịch condition thành datastore query |
| Quên đăng ký resource type/rules | Conditional decision không được đánh giá đúng | Đăng ký resource reference, rules và getResources |
| Không kiểm tra permission backend timeout | Hành vi có thể không nhất quán | Thiết kế fail-safe và kiểm thử lỗi dịch vụ |
| Cho phép khi thiếu user claims | Anonymous hoặc user lỗi ánh xạ có thể được cấp quyền | Xử lý claims rỗng theo default-deny |
| Nghĩ framework tự bảo vệ mọi plugin | Endpoint chưa tích hợp vẫn mở | Inventory plugin và xác minh enforcement |

## 14. Bài thực hành: chỉ owner được xóa entity Catalog

### Mục tiêu

Thiết lập policy để chỉ người có ownership claim phù hợp mới được unregister entity. Các permission khác được xử lý theo quy tắc rõ ràng của bài lab.

### Bước 1 — Kiểm tra identity và owner

- Tạo Group Payments và User thành viên.
- Đảm bảo sign-in resolver ánh xạ đúng User entity.
- Đảm bảo UserInfoService trả ownership claims chứa User/Group phù hợp.
- Tạo Component payments-api có owner là Group Payments.

### Bước 2 — Cấu hình Permission Framework

- Bật permission framework.
- Đăng ký permission backend.
- Đăng ký custom permission policy module.
- Kiểm tra allow-all policy mặc định không còn được sử dụng thay custom policy.
- Xác nhận Catalog plugin có tích hợp permission check.

### Bước 3 — Tạo policy

- Nhận permission request và principal.
- Dùng isResourcePermission để xác định resource type catalog-entity.
- Lấy ownershipEntityRefs từ UserInfoService.
- Tạo conditional decision với Catalog condition isEntityOwner.
- Với permission không nằm trong phạm vi bài lab, trả decision theo allowlist/default-deny đã chọn.

### Bước 4 — Kiểm thử

1. Thành viên Payments mở payments-api và thử unregister.
2. User ngoài Payments thử unregister cùng entity.
3. User không có ownership claims thử unregister.
4. User thử unregister một entity thuộc nhóm khác.
5. Gọi API trực tiếp để xác minh backend enforcement.

### Kết quả mong đợi

| Người dùng | Entity | Kết quả |
| --- | --- | --- |
| Thành viên Payments có ownership claim | payments-api | Được phép sau khi Catalog đánh giá condition |
| User ngoài Payments | payments-api | Bị từ chối |
| User không có claims | payments-api | Bị từ chối |
| Thành viên Payments | Component của nhóm khác | Bị từ chối |
| Anonymous | Entity bất kỳ | Không được cấp quyền owner-based |

### Tiêu chí hoàn thành

- Policy trả đúng decision cho từng permission.
- Conditional decision chứa rule và parameters phù hợp.
- Catalog backend thực sự áp dụng rule trên entity.
- UI và API trực tiếp có cùng kết quả.
- User ngoài owner không đọc/xóa được resource ngoài phạm vi policy.
- Collection query không làm lộ entity hoặc tổng số bản ghi ngoài quyền.

## 15. Checklist trước khi đưa policy vào production

- [ ] Phân loại rõ basic permission và resource permission.
- [ ] Mỗi permission có tên, action và resource type phù hợp.
- [ ] Policy xử lý rõ ALLOW, DENY và CONDITIONAL.
- [ ] Permission chưa biết được xử lý theo default-deny khi phù hợp.
- [ ] Không coi CONDITIONAL là quyền đã được cấp.
- [ ] Plugin backend thực thi decision tại mọi endpoint cần bảo vệ.
- [ ] Resource permission có resource reference và rules được đăng ký.
- [ ] Rule có apply đúng và toQuery tương ứng datastore khi cần.
- [ ] Collection được lọc trước pagination và tính tổng.
- [ ] Principal và ownership claims đến từ identity đáng tin cậy.
- [ ] Anonymous hoặc thiếu claims không nhận quyền owner-based.
- [ ] Permission backend và custom policy module được đăng ký đúng.
- [ ] Allow-all policy mặc định không ghi đè policy dự kiến.
- [ ] Đã kiểm thử API trực tiếp, lỗi permission backend và resource không tồn tại.
- [ ] Có audit log cho principal, permission, resource, decision và request ID.
- [ ] Log không chứa token, cookie hoặc secret.

## Tài liệu tham khảo

- [Backstage — Permission Concepts](https://backstage.io/docs/permissions/concepts/): permission, policy, resource, rule, conditional decision và decision/enforcement.
- [Backstage — Permission Overview](https://backstage.io/docs/permissions/overview/): kiến trúc và luồng hoạt động Permission Framework.
- [Backstage — Getting Started](https://backstage.io/docs/permissions/getting-started/): bật framework, đăng ký policy module và kiểm tra allow-all policy.
- [Backstage — Writing a Permission Policy](https://backstage.io/docs/permissions/writing-a-policy/): ALLOW, DENY, conditional decision và Catalog owner conditions.
- [Backstage — Adding a Resource Permission Check](https://backstage.io/docs/permissions/plugin-authors/03-adding-a-resource-permission-check/): resource type, permission rules, resource registry và conditional enforcement.
- [Backstage — Authorizing Access to Paginated Data](https://backstage.io/docs/permissions/plugin-authors/04-authorizing-access-to-paginated-data/): chuyển condition thành query filter khi phân trang.
- [Backstage — Frontend Integration](https://backstage.io/docs/permissions/frontend/): dùng permission ở frontend để điều chỉnh trải nghiệm giao diện.

> **Lưu ý phiên bản:** API permission, resource registry, condition exports và Catalog alpha package có thể thay đổi giữa các phiên bản Backstage. Ví dụ code minh họa theo tài liệu Permission Framework hiện hành; hãy đối chiếu package, type và backend wiring của phiên bản được repository khóa trước khi áp dụng.
