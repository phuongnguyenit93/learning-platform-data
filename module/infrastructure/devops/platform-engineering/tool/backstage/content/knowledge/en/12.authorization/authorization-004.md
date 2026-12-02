# Thiết kế policy theo nhóm, quyền sở hữu hoặc thuộc tính tài nguyên

## Mục tiêu học tập

Sau bài học thuộc chương **Phân quyền** của **DEVOPS_BACKSTAGE**, bạn có thể:

1. Phân biệt permission, policy, decision, resource, rule và enforcement trong Backstage Permission Framework.
2. Thiết kế policy theo nhóm (RBAC), quyền sở hữu entity (ownership/ReBAC) và thuộc tính tài nguyên (ABAC).
3. Kết hợp Group membership, User identity và metadata Catalog để đưa ra quyết định nhất quán.
4. Chọn giữa quyết định ALLOW/DENY trực tiếp và CONDITIONAL theo loại permission.
5. Dùng Catalog conditions có sẵn hoặc tạo custom permission rule để kiểm tra System, annotation, label và thuộc tính nghiệp vụ.
6. Đảm bảo backend thực thi quyết định, frontend chỉ phản ánh trạng thái quyền và API không bị bỏ ngỏ.
7. Xây dựng ma trận kiểm thử cho owner, thành viên nhóm, quản trị viên, người ngoài phạm vi và tài nguyên có thuộc tính khác nhau.

## 1. Bài toán phân quyền trong developer portal

Trong **DEVOPS_BACKSTAGE**, Backstage kết hợp Software Catalog, Software Templates và TechDocs thành một cổng tự phục vụ cho lập trình viên. Portal có thể hiển thị hàng nghìn Component, API, System, Resource và tài liệu. Các nhóm sử dụng portal cũng có trách nhiệm khác nhau:

- Nhóm Payments quản lý dịch vụ thanh toán.
- Nhóm Platform quản lý template và hạ tầng dùng chung.
- Nhóm Security xem các entity có phân loại dữ liệu nhạy cảm.
- Platform Admin quản trị cấu hình và xử lý sự cố toàn portal.
- Một lập trình viên có thể xem nhiều dịch vụ, nhưng chỉ được thực hiện một số thao tác trên các dịch vụ mà nhóm mình sở hữu.

Nếu chỉ dùng một quyền chung cho tất cả người dùng, portal không thể bảo vệ các thao tác như xóa entity, quản lý template, chạy workflow đặc quyền hoặc xem tài nguyên giới hạn. Nếu viết kiểm tra quyền riêng lẻ ở từng route, logic dễ bị lệch nhau và khó kiểm toán.

Backstage cung cấp **Permission Framework** để chuẩn hóa việc này. Plugin định nghĩa những hành động có thể được bảo vệ; tổ chức viết policy trung tâm; backend plugin hỏi policy và thực thi quyết định. Policy có thể biểu diễn mô hình RBAC, ABAC, quyền sở hữu hoặc kết hợp chúng.

## 2. Permission Framework gồm những thành phần nào?

| Thành phần | Trả lời câu hỏi | Ví dụ |
| --- | --- | --- |
| Permission | Người dùng đang muốn thực hiện hành động nào? | catalog.entity.delete |
| Policy | Quy tắc tổ chức cho phép hành động trong trường hợp nào? | Chỉ owner hoặc Platform Admin được xóa entity |
| Subject / Identity | Ai đang thực hiện hành động? | user:default/mai và Group membership |
| Resource | Hành động tác động lên đối tượng nào? | Component payment-api |
| Rule | Cách kiểm tra một thuộc tính của resource là gì? | Entity thuộc System commerce |
| Condition | Rule đã được gắn tham số để tạo điều kiện cụ thể | isEntityOwner với claims của người gọi |
| Decision | Kết quả đánh giá policy | ALLOW, DENY hoặc CONDITIONAL |
| Enforcement | Thành phần nào chặn hoặc cho request đi tiếp? | Backend Catalog/Scaffolder plugin |

### 2.1. Permission do plugin định nghĩa

Permission có tên duy nhất và có thể mang thuộc tính mô tả hành động. Plugin sở hữu permission phải công bố permission đó và tích hợp kiểm tra vào backend. Ví dụ Catalog có các permission cho đọc, tạo, xóa hoặc refresh entity; Scaffolder có permission liên quan tới template, task và action.

Tên permission phải lấy từ package/API của plugin đang sử dụng. Tổ chức không thể bảo vệ một endpoint bằng cách chỉ tự đặt một chuỗi tên permission nếu backend plugin không gọi Permission Framework để kiểm tra chuỗi đó.

### 2.2. Policy quyết định, plugin thực thi

Hai trách nhiệm cần tách biệt:

1. **Decision:** policy nhận permission và identity của người gọi, sau đó trả về quyết định.
2. **Enforcement:** plugin backend áp dụng quyết định đó trước khi đọc dữ liệu hoặc thực hiện hành động.

Ví dụ, policy nói Mai không được xóa payment-api. Catalog backend phải từ chối request xóa entity đó. Nếu frontend chỉ ẩn nút Delete nhưng route backend không kiểm tra permission, người dùng vẫn có thể gọi API trực tiếp.

~~~mermaid
sequenceDiagram
    participant U as User / Browser
    participant P as Plugin Backend
    participant F as Permission Framework
    participant C as Custom Policy
    U->>P: Gọi API hoặc thực hiện thao tác
    P->>F: Xin quyết định cho permission
    F->>C: Gửi permission + identity
    C-->>F: ALLOW / DENY / CONDITIONAL
    F-->>P: Trả decision
    P->>P: Enforce decision trên request/resource
    P-->>U: Kết quả hoặc từ chối
~~~

Permission Framework không tự động bảo vệ mọi route trong mọi plugin. Chỉ các plugin đã tích hợp permission mới có enforcement tương ứng. Khi triển khai, cần kiểm kê plugin, API và hành động quan trọng để biết chỗ nào đã được bảo vệ.

## 3. Ba mô hình policy thường dùng

RBAC, ownership và ABAC giải quyết các chiều khác nhau. Backstage không ép tổ chức chọn một mô hình duy nhất; policy có thể kết hợp chúng.

### 3.1. RBAC — quyền theo nhóm

RBAC (Role-Based Access Control) gán quyền cho vai trò, sau đó người dùng nhận vai trò qua membership trong Group.

Ví dụ:

| Group | Quyền nghiệp vụ |
| --- | --- |
| group:default/platform-admins | Quản trị các chức năng quản lý portal |
| group:default/payments | Quản lý các Component do Payments sở hữu |
| group:default/security-reviewers | Xem và kiểm tra tài nguyên có phân loại bảo mật |
| group:default/template-maintainers | Quản lý template được tổ chức phê duyệt |

Backstage thường biểu diễn Group membership trong User entity và ownership references của identity. Policy có thể kiểm tra Group reference trong danh sách này.

Ưu điểm của RBAC là dễ giải thích và quản trị theo team. Nhược điểm là một Group có thể quá rộng nếu quyền phụ thuộc từng entity hoặc thuộc tính dữ liệu.

### 3.2. Ownership — quyền theo quan hệ sở hữu

Ownership kiểm tra người dùng hoặc Group có phải owner của entity hay không.

Ví dụ entity:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: payment-api
  namespace: default
spec:
  type: service
  owner: group:default/payments
  system: commerce
~~~

Nếu identity của Mai có ownership reference group:default/payments, policy có thể cho phép Mai thực hiện thao tác dành cho owner trên payment-api.

Ownership hữu ích khi quyền thay đổi theo tài nguyên. Người thuộc Payments được quản lý Component của Payments; người thuộc Platform được quản lý Component của Platform.

### 3.3. ABAC — quyền theo thuộc tính tài nguyên

ABAC (Attribute-Based Access Control) dựa trên thuộc tính của subject, resource và đôi khi context.

Ví dụ:

- Chỉ Security Reviewers được đọc entity có annotation phân loại restricted.
- Người thuộc Platform được thay đổi template có nhãn managed-by: platform.
- Entity thuộc System commerce chỉ được quản lý bởi owner hoặc nhóm quản trị System.
- Entity có lifecycle production yêu cầu quyền cao hơn entity experimental.

Thuộc tính có thể nằm trong metadata, annotation, label, spec hoặc relation của Catalog entity. Cần xác định nguồn nào được phép thay đổi thuộc tính đó và ai chịu trách nhiệm xác thực giá trị.

### 3.4. So sánh nhanh

| Mô hình | Dữ liệu chính | Phù hợp với |
| --- | --- | --- |
| RBAC | Group/role membership | Quyền quản trị chung, quyền theo team |
| Ownership / ReBAC | Quan hệ User/Group với resource | Owner quản lý tài nguyên mình chịu trách nhiệm |
| ABAC | Thuộc tính subject/resource/context | Phân loại dữ liệu, System, lifecycle, nhãn nghiệp vụ |
| Hybrid | Kết hợp các nguồn trên | Portal doanh nghiệp có nhiều loại tài nguyên và mức nhạy cảm |

**Thiết kế thực tế thường là hybrid:** Group Platform Admin có quyền quản trị toàn cục; owner Group có quyền trên entity của họ; thuộc tính classification giới hạn ai được xem dữ liệu nhạy cảm.

## 4. Subject: lấy Group membership và ownership từ identity

Policy cần biết ai đang gọi request. Backstage truyền identity tới Permission Framework thông qua PolicyQueryUser. Trong policy module, UserInfoService có thể lấy ownershipEntityRefs từ credentials của người dùng.

Ví dụ ownership references:

~~~text
user:default/mai
group:default/payments
group:default/oncall
~~~

Danh sách này thường chứa User reference và Group membership được resolver cung cấp. Vì vậy, policy theo nhóm chỉ chính xác nếu luồng authentication đã ánh xạ người đăng nhập về User entity và đồng bộ membership đúng.

### 4.1. Chuẩn bị User và Group

User:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: User
metadata:
  namespace: default
  name: mai
spec:
  profile:
    displayName: Mai Nguyen
  memberOf:
    - group:default/payments
~~~

Group:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Group
metadata:
  namespace: default
  name: payments
spec:
  type: team
  profile:
    displayName: Payments Team
  children: []
  members:
    - user:default/mai
~~~

User resolver phải trả đúng entity reference; Org provider hoặc nguồn Catalog phải cập nhật membership. Nếu người dùng vừa chuyển nhóm nhưng token hoặc identity data vẫn chứa Group cũ, policy có thể đánh giá theo membership chưa được cập nhật.

### 4.2. Membership trực tiếp và nhóm cha

Không nên giả định membership của Group cha luôn được đưa vào ownership references. Nếu policy dựa trên group:default/engineering, hãy bảo đảm identity thực sự có claim đó theo resolver/provider hiện tại hoặc triển khai logic kế thừa có chủ đích.

Một Group cha có thể là cấu trúc tổ chức; nó không tự động trở thành vai trò quản trị. Hãy quy định rõ Group nào cấp quyền và cách membership được tính.

### 4.3. Anonymous hoặc thiếu identity

Policy phải xử lý trường hợp không có user. Ví dụ, nếu user không tồn tại, ownership references nên được xem là danh sách rỗng. Đừng coi thiếu identity là quyền mặc định.

~~~ts
const ownershipEntityRefs = user
  ? (await this.userInfo.getUserInfo(user.credentials)).ownershipEntityRefs
  : [];
~~~

Với thao tác nhạy cảm, người dùng không xác thực phải bị từ chối. Những API công khai cần truy cập anonymous nên có permission và policy riêng, không suy diễn từ việc thiếu credentials.

## 5. Resource: xác định đối tượng và thuộc tính cần bảo vệ

Một permission có thể là hành động không gắn với tài nguyên cụ thể, hoặc hành động trên một resource.

| Loại | Ví dụ | Policy có thể làm gì? |
| --- | --- | --- |
| Basic permission | Tạo một entity mới | Quyết định trực tiếp theo Group/role |
| Resource permission | Xóa Component payment-api | Trả condition để Catalog đánh giá owner của entity |
| Resource permission | Đọc entity thuộc System commerce | Kiểm tra relation hoặc thuộc tính của entity |

### 5.1. Vì sao resource permission cần conditional decision?

Khi người dùng xin quyền xóa một entity, policy biết permission và identity nhưng không nhất thiết có toàn bộ entity để đánh giá spec.owner. Nếu policy phải tự tải mọi entity rồi lọc trong bộ nhớ, nó sẽ tạo coupling với schema và làm tăng chi phí.

Với CONDITIONAL, policy trả về điều kiện có tham số. Plugin sở hữu resource sẽ áp dụng điều kiện lên tài nguyên thực tế. Plugin có thể chuyển điều kiện thành database query/filter thay vì tải mọi entity rồi kiểm tra từng bản ghi.

Điều này giúp policy không phải hiểu toàn bộ cấu trúc dữ liệu của từng plugin.

### 5.2. Ba loại decision

| Decision | Ý nghĩa | Trường hợp |
| --- | --- | --- |
| ALLOW | Cho phép vô điều kiện | User thuộc nhóm Platform Admin được dùng một thao tác toàn cục |
| DENY | Từ chối vô điều kiện | Không có quyền tạo template |
| CONDITIONAL | Cho phép nếu resource thỏa condition | Entity phải do User/Group của người gọi sở hữu |

CONDITIONAL chỉ dùng được khi permission là resource permission và plugin có thể áp dụng điều kiện cho resource tương ứng. Permission tạo entity thường cần ALLOW hoặc DENY vì resource chưa tồn tại để đánh giá.

## 6. Xây dựng policy theo Group và ownership

Ví dụ sau minh họa hai quy tắc:

- Chỉ Group platform-admins được tạo Catalog entity.
- Khi xóa entity, Platform Admin được phép; người khác phải là owner của entity.
- Mọi permission khác bị từ chối trong ví dụ tối thiểu này.

~~~ts
import { UserInfoService } from '@backstage/backend-plugin-api';
import {
  AuthorizeResult,
  isPermission,
} from '@backstage/plugin-permission-common';
import {
  catalogConditions,
  createCatalogConditionalDecision,
} from '@backstage/plugin-catalog-backend/alpha';
import {
  catalogEntityCreatePermission,
  catalogEntityDeletePermission,
} from '@backstage/plugin-catalog-common/alpha';
import {
  PermissionPolicy,
  PolicyDecision,
  PolicyQuery,
  PolicyQueryUser,
} from '@backstage/plugin-permission-node';

const PLATFORM_ADMINS = 'group:default/platform-admins';

export class CustomPolicy implements PermissionPolicy {
  constructor(private readonly userInfo: UserInfoService) {}

  async handle(
    request: PolicyQuery,
    user?: PolicyQueryUser,
  ): Promise<PolicyDecision> {
    const ownershipEntityRefs = user
      ? (await this.userInfo.getUserInfo(user.credentials))
          .ownershipEntityRefs
      : [];

    const isPlatformAdmin =
      ownershipEntityRefs.includes(PLATFORM_ADMINS);

    if (isPermission(request.permission, catalogEntityCreatePermission)) {
      return {
        result: isPlatformAdmin
          ? AuthorizeResult.ALLOW
          : AuthorizeResult.DENY,
      };
    }

    if (isPermission(request.permission, catalogEntityDeletePermission)) {
      if (isPlatformAdmin) {
        return { result: AuthorizeResult.ALLOW };
      }

      return createCatalogConditionalDecision(
        request.permission,
        catalogConditions.isEntityOwner({
          claims: ownershipEntityRefs,
        }),
      );
    }

    // Chính sách mẫu dùng deny-by-default cho các permission chưa khai báo.
    return { result: AuthorizeResult.DENY };
  }
}
~~~

Đây là ví dụ tập trung vào hai Catalog permission. Trong portal thực tế, policy phải khai báo rõ các permission cần thiết cho Catalog read, refresh, Scaffolder, TechDocs và các plugin khác. Nếu để nhánh cuối luôn DENY, các hành động chưa được thêm vào policy sẽ bị từ chối.

### 6.1. Tại sao create và delete xử lý khác nhau?

- catalogEntityCreatePermission không có entity đích tại thời điểm kiểm tra. Policy quyết định trực tiếp theo membership của Platform Admin.
- catalogEntityDeletePermission tác động lên entity có sẵn. Policy có thể trả condition isEntityOwner, để Catalog kiểm tra entity có owner trùng với ownership references của người gọi hay không.

Không cố trả condition isEntityOwner cho thao tác tạo entity vì chưa có resource để áp dụng condition.

### 6.2. Policy theo Group cho nhiều hành động

Có thể mở rộng bằng cách định nghĩa danh sách Group theo quyền:

~~~ts
const GROUPS = {
  platformAdmins: 'group:default/platform-admins',
  templateMaintainers: 'group:default/template-maintainers',
  securityReviewers: 'group:default/security-reviewers',
} as const;

const hasGroup = (
  ownershipRefs: string[],
  groupRef: string,
) => ownershipRefs.includes(groupRef);
~~~

Sau đó map permission cụ thể tới Group tương ứng. Không nên viết quy tắc kiểu “mọi permission có chữ admin đều cho phép” vì tên permission không phải taxonomy vai trò đáng tin cậy.

Một bảng policy có thể bắt đầu như sau:

| Permission | Group/điều kiện |
| --- | --- |
| Tạo Catalog entity | platform-admins |
| Xóa entity | Owner hoặc platform-admins |
| Chỉnh sửa Software Template | template-maintainers |
| Xem entity phân loại restricted | security-reviewers hoặc owner được phê duyệt |
| Refresh entity | Owner hoặc platform-admins |

Tên permission cụ thể cần lấy từ package plugin và phiên bản đang dùng. Bảng là thiết kế nghiệp vụ, không phải danh sách permission có sẵn của mọi Backstage installation.

## 7. Dùng Catalog conditions cho thuộc tính tài nguyên

Catalog cung cấp các rule có thể dùng trong conditional decision. Các rule phổ biến:

| Rule | Tham số | Kiểm tra |
| --- | --- | --- |
| isEntityOwner | claims | Owner của entity có nằm trong ownership references không |
| hasAnnotation | annotation, value tùy chọn | Entity có annotation phù hợp không |
| hasLabel | label, value tùy chọn | Entity có label phù hợp không |
| hasMetadata | key, value tùy chọn | Metadata có key/value phù hợp không |
| hasSpec | key, value tùy chọn | Spec có key/value phù hợp không |
| isEntityKind | kinds | Entity có thuộc kind được chỉ định không |

Ví dụ chỉ cho phép đọc các entity có classification là public:

~~~ts
return createCatalogConditionalDecision(
  request.permission,
  catalogConditions.hasAnnotation({
    annotation: 'acme.org/data-classification',
    value: 'public',
  }),
);
~~~

Ví dụ chỉ cho phép truy cập entity có label acme.org/visibility: internal:

~~~ts
return createCatalogConditionalDecision(
  request.permission,
  catalogConditions.hasLabel({
    label: 'acme.org/visibility',
    value: 'internal',
  }),
);
~~~

Những điều kiện này được đánh giá trên entity bởi Catalog plugin. Policy chỉ định nghĩa điều kiện; Catalog chịu trách nhiệm áp dụng điều kiện lên dữ liệu.

### 7.1. Kết hợp ownership và thuộc tính

Một quy tắc nghiệp vụ có thể là:

- Owner được quản lý entity của họ.
- Security Reviewers được xem entity có classification restricted.
- Platform Admin được phép thực hiện thao tác quản trị toàn cục.

Đây là ba nhánh khác nhau. Cần xác định chính xác chúng được kết hợp bằng AND hay OR:

- **AND:** mọi điều kiện phải đúng, ví dụ owner và entity thuộc System commerce.
- **OR:** chỉ cần một điều kiện đúng, ví dụ owner hoặc Platform Admin.
- **NOT:** loại trừ một nhóm/resource cụ thể, ví dụ không cho phép thao tác trên entity đã đánh dấu frozen.

Permission criteria hỗ trợ biểu thức logic có cấu trúc như allOf, anyOf và not. Khi kết hợp, hãy kiểm tra bằng các trường hợp biên để bảo đảm không vô tình mở rộng quyền.

### 7.2. Metadata phải có nguồn đáng tin cậy

Nếu policy cho phép mọi entity có annotation classification: public được xem, người có thể sửa descriptor có thể tự thay annotation để mở quyền. Cần kiểm soát ai được sửa thuộc tính này:

- Dùng pull request review cho metadata nhạy cảm.
- Đồng bộ classification từ hệ thống có thẩm quyền.
- Dùng processor hoặc provider kiểm tra giá trị.
- Không cho phép người dùng tự gán owner/label đặc quyền mà không qua quy trình kiểm soát.

Policy chỉ đáng tin khi dữ liệu nó dựa vào cũng đáng tin.

## 8. Tạo custom permission rule theo System

Giả sử tổ chức muốn cho phép thao tác trên mọi Component thuộc System commerce, bất kể owner là ai. Catalog condition có sẵn có thể chưa có rule đúng với thuộc tính quan hệ mà tổ chức cần. Khi đó có thể tạo custom permission rule.

Một rule có hai phần:

- apply: kiểm tra resource trong bộ nhớ.
- toQuery: chuyển condition thành filter mà plugin có thể thực thi hiệu quả.

Ví dụ rule kiểm tra entity có relation partOf tới System được chỉ định:

~~~ts
import type { Entity } from '@backstage/catalog-model';
import { catalogEntityPermissionResourceRef } from '@backstage/plugin-catalog-node/alpha';
import {
  createConditionFactory,
  createPermissionRule,
} from '@backstage/plugin-permission-node';
import * as z from 'zod';

export const isInSystemRule = createPermissionRule({
  name: 'IS_IN_SYSTEM',
  description: 'Checks whether an entity belongs to a system',
  resourceRef: catalogEntityPermissionResourceRef,
  paramsSchema: z.object({
    systemRef: z.string(),
  }),
  apply: (resource: Entity, { systemRef }) => {
    return (
      resource.relations?.some(
        relation =>
          relation.type === 'partOf' &&
          relation.targetRef === systemRef,
      ) ?? false
    );
  },
  toQuery: ({ systemRef }) => ({
    key: 'relations.partOf',
    values: [systemRef],
  }),
});

export const isInSystem = createConditionFactory(isInSystemRule);
~~~

Cần bảo đảm hai phần có cùng ngữ nghĩa:

- apply kiểm tra relation partOf với đúng entity reference.
- toQuery tạo filter tương đương để Catalog có thể truy vấn.

Nếu apply trả true nhưng toQuery lọc ra tập khác, người dùng có thể thấy kết quả list khác với hành động kiểm tra trên một entity cụ thể. Hãy kiểm thử cả hai đường đánh giá.

### 8.1. Dùng custom rule trong policy

Ví dụ policy cho phép entity thuộc System commerce:

~~~ts
import { isResourcePermission } from '@backstage/plugin-permission-common';
import {
  createCatalogConditionalDecision,
} from '@backstage/plugin-catalog-backend/alpha';
import { isInSystem } from '../permissionRules';

if (isResourcePermission(request.permission, 'catalog-entity')) {
  return createCatalogConditionalDecision(
    request.permission,
    isInSystem({
      systemRef: 'system:default/commerce',
    }),
  );
}
~~~

Đoạn này minh họa riêng nhánh điều kiện theo System. Nếu muốn owner hoặc System commerce, hãy kết hợp condition owner và isInSystem bằng anyOf trong PermissionCriteria. Nếu muốn owner và System, dùng allOf.

Không dùng isInSystem cho permission không có resource type catalog-entity. Hãy kiểm tra loại permission trước bằng isResourcePermission.

### 8.2. Đăng ký rule với Catalog

Custom rule phải được cung cấp cho plugin sở hữu resource. Trong các phiên bản hỗ trợ PermissionsRegistryService, có thể đăng ký rule qua backend module nhắm vào Catalog:

~~~ts
import {
  coreServices,
  createBackendModule,
} from '@backstage/backend-plugin-api';
import { isInSystemRule } from '@internal/backstage-plugin-permission-backend-module-custom';

export default createBackendModule({
  pluginId: 'catalog',
  moduleId: 'permission-rules',
  register(reg) {
    reg.registerInit({
      deps: {
        permissionsRegistry: coreServices.permissionsRegistry,
      },
      async init({ permissionsRegistry }) {
        permissionsRegistry.addPermissionRules([isInSystemRule]);
      },
    });
  },
});
~~~

Sau đó đăng ký module trong backend:

~~~ts
backend.add(import('@backstage/plugin-catalog-backend'));
backend.add(import('./extensions/catalogPermissionRules'));
~~~

PermissionsRegistryService là cơ chế mới và mức hỗ trợ phụ thuộc plugin/version. Nếu plugin vẫn dùng permission integration cũ không hỗ trợ registry extension, phải theo hướng dẫn tương thích của plugin đó; không giả định mọi plugin có thể nhận custom rule bằng cùng một cách.

## 9. Bật Permission Framework và cài policy module

### 9.1. Bật permission system

Trong app-config.yaml:

~~~yaml
permission:
  enabled: true
~~~

Backstage cung cấp Permission backend và policy mặc định cho phép tất cả request. Khi dùng custom policy, cần bỏ module allow-all khỏi backend để custom policy thực sự được sử dụng.

### 9.2. Tạo permission policy module

Từ thư mục gốc Backstage:

~~~bash
yarn new --select permission-policy-module
~~~

Chọn module ID, ví dụ custom. Scaffold tạo policy class và module wiring. Trong backend cần có Permission backend và custom policy module, ví dụ:

~~~ts
backend.add(import('@backstage/plugin-permission-backend'));
backend.add(
  import('@internal/backstage-plugin-permission-backend-module-custom'),
);
~~~

Nếu backend vẫn đăng ký:

~~~ts
backend.add(
  import('@backstage/plugin-permission-backend-module-allow-all-policy'),
);
~~~

thì phải gỡ module allow-all khi chuyển sang policy riêng. Không để policy mặc định cho phép tất cả tiếp tục có hiệu lực ngoài ý muốn.

### 9.3. Identity resolver là prerequisite

Permission policy theo Group cần identity resolver cung cấp membership khi sign-in. Kiểm tra:

- Auth Provider xác thực người dùng.
- Sign-in resolver ánh xạ đúng User entity.
- User entity có membership đúng.
- Ownership references được phát ra đúng.
- UserInfoService trả dữ liệu như mong đợi.

Nếu identity thiếu Group membership, policy RBAC có thể từ chối người đáng lẽ được phép. Nếu membership sai hoặc stale, policy có thể mở quyền cho sai người.

## 10. Backend phải enforce permission

Ví dụ backend plugin sử dụng Permissions Service để kiểm tra basic permission trước khi thực hiện hành động:

~~~ts
import {
  coreServices,
  createBackendPlugin,
} from '@backstage/backend-plugin-api';
import { NotAllowedError } from '@backstage/errors';
import { AuthorizeResult } from '@backstage/plugin-permission-common';
import Router from 'express-promise-router';

export default createBackendPlugin({
  pluginId: 'example',
  register(env) {
    env.registerInit({
      deps: {
        permissions: coreServices.permissions,
        httpRouter: coreServices.httpRouter,
        httpAuth: coreServices.httpAuth,
      },
      async init({ permissions, httpRouter, httpAuth }) {
        const endpoints = Router();

        endpoints.post('/operation', async (request, response) => {
          const [decision] = await permissions.authorize(
            [{ permission: myCustomPermission }],
            {
              credentials: await httpAuth.credentials(request),
            },
          );

          if (decision.result !== AuthorizeResult.ALLOW) {
            throw new NotAllowedError(
              'You are not permitted to perform this action',
            );
          }

          // Thực hiện thao tác sau khi permission được cho phép.
          response.status(204).end();
        });

        httpRouter.use(endpoints);
      },
    });
  },
});
~~~

Đây là ví dụ basic permission: chỉ chấp nhận ALLOW. Nếu permission là resource permission và policy có thể trả CONDITIONAL, plugin cần dùng cơ chế conditional authorization phù hợp, áp dụng condition lên đúng resource và chỉ trả dữ liệu/hành động được phép. Không coi CONDITIONAL là ALLOW vô điều kiện.

### 10.1. Frontend chỉ hỗ trợ trải nghiệm

Frontend có thể dùng RequirePermission hoặc hook usePermission để ẩn/hiện route, nút hoặc nội dung:

~~~tsx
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
~~~

Cách này giúp người dùng không thấy thao tác họ không thể thực hiện. Tuy nhiên, frontend không phải ranh giới bảo mật. Backend vẫn phải kiểm tra permission trên request thật.

### 10.2. Các hành động nhiều bước

Một workflow có thể cần nhiều permission:

1. Người dùng tạo task Scaffolder.
2. Scaffolder đọc template.
3. Action tạo repository.
4. Action gọi API cấp namespace.
5. Catalog đăng ký entity mới.

Cho phép bước đầu không có nghĩa các bước sau tự động được phép. Mỗi plugin/action cần kiểm tra permission phù hợp và hệ thống đích vẫn cần authorization riêng.

## 11. Thiết kế policy cho tình huống DEVOPS_BACKSTAGE

Giả sử portal có các loại tài nguyên và người dùng sau:

| Đối tượng | Thuộc tính | Yêu cầu |
| --- | --- | --- |
| Component payment-api | owner = Payments, System = commerce | Payments được quản lý entity; Platform Admin có quyền quản trị |
| Component identity-service | owner = Platform, lifecycle = production | Platform quản lý; thao tác nhạy cảm cần reviewer |
| Template spring-service | label = platform-managed | Chỉ Template Maintainers được chỉnh sửa |
| Entity customer-data | annotation classification = restricted | Security Reviewers và owner được đọc |
| System commerce | nhiều Component/Resource | quyền quản lý phụ thuộc owner và vai trò quản trị |

### 11.1. Ma trận quyền đề xuất

| Hành động | Developer | Owner Group | Platform Admin | Security Reviewer |
| --- | --- | --- | --- | --- |
| Xem entity public | Cho phép | Cho phép | Cho phép | Cho phép |
| Xem entity restricted | Theo policy/được cấp | Cho phép theo phạm vi | Cho phép theo policy | Cho phép |
| Xóa entity | Từ chối | Chỉ entity mình sở hữu | Cho phép | Từ chối mặc định |
| Tạo Catalog entity | Từ chối hoặc qua workflow | Theo quy trình | Cho phép | Từ chối |
| Sửa platform template | Từ chối | Từ chối | Cho phép | Từ chối |
| Review metadata restricted | Từ chối | Theo phạm vi | Theo policy | Cho phép |

Đây là ma trận nghiệp vụ mẫu. Tổ chức phải xác định permission thực tế mà plugin hỗ trợ và các ngoại lệ cần có.

### 11.2. Đưa quy tắc thành policy

Có thể diễn đạt policy bằng các câu sau:

- Nếu permission là Catalog entity create, chỉ Platform Admin được phép.
- Nếu permission là Catalog entity delete, Platform Admin hoặc owner của entity được phép.
- Nếu permission là read trên entity có classification restricted, yêu cầu Security Reviewer hoặc owner được phê duyệt.
- Nếu permission liên quan tới sửa template có label platform-managed, yêu cầu Template Maintainers.
- Nếu không có quy tắc phù hợp, từ chối theo nguyên tắc least privilege.

Điều quan trọng là quy tắc phải xác định được subject, permission và resource. Không dùng một điều kiện mơ hồ như “người thuộc Engineering được làm mọi thứ”.

## 12. Kiểm thử policy theo ma trận

Policy cần kiểm thử cả decision và enforcement. Một số tình huống tối thiểu:

| Subject | Resource | Action | Kết quả mong đợi |
| --- | --- | --- | --- |
| Mai thuộc Payments | payment-api owner Payments | Delete | CONDITIONAL, entity được phép |
| Mai thuộc Payments | identity-service owner Platform | Delete | CONDITIONAL, entity bị từ chối |
| Platform Admin | identity-service | Delete | ALLOW |
| Developer không có Group | Catalog create | Create | DENY |
| Security Reviewer | Entity classification restricted | Read | Cho phép theo policy |
| Developer thường | Entity classification restricted | Read | Từ chối theo policy |
| Anonymous | Catalog delete | Delete | Từ chối |
| Mai sau khi rời Payments | payment-api owner Payments | Delete | Từ chối sau khi identity/membership được cập nhật |

### 12.1. Kiểm thử điều kiện và truy vấn

Với custom rule:

- Test apply với entity thuộc System và entity không thuộc System.
- Test toQuery tạo filter đúng.
- So sánh tập entity mà query trả về với kết quả apply.
- Test entity thiếu relation, thiếu annotation hoặc metadata không hợp lệ.
- Test entity reference có namespace rõ ràng.

### 12.2. Kiểm thử đường API trực tiếp

Không chỉ nhấn nút trong UI. Hãy gọi API trực tiếp bằng credentials của:

- Owner.
- Người không phải owner.
- Platform Admin.
- Anonymous hoặc token hết hạn.

Xác minh backend từ chối request không được phép, kể cả khi người dùng bỏ qua frontend hoặc tự tạo HTTP request.

### 12.3. Kiểm thử thay đổi membership

Khi người dùng chuyển Group, kiểm tra:

- Org provider đã đồng bộ User/Group chưa.
- User entity có membership mới chưa.
- Sign-in resolver và UserInfoService trả ownership references mới chưa.
- Token/session cũ có còn chứa Group trước đó không.
- Permission policy có dùng dữ liệu mới khi request được đánh giá không.

Quyền bị thu hồi phải được kiểm chứng sau khi thay đổi tổ chức, không chỉ sau lần đăng nhập đầu tiên.

## 13. Những sai lầm thường gặp

**Cho phép tất cả ở nhánh mặc định.** Policy mẫu của Backstage có thể bắt đầu với allow-all để kiểm tra wiring. Trong production, nhánh cuối ALLOW sẽ mở mọi permission chưa được xem xét. Dùng deny-by-default hoặc một allowlist có chủ đích.

**Nghĩ rằng ẩn nút là đủ.** Người dùng có thể gọi API trực tiếp. Backend plugin phải enforce decision.

**Dùng spec.owner như quyền thực thi ở hệ thống ngoài.** Owner trong Catalog là metadata quan hệ sở hữu. Nó không tự cấp quyền Git, cloud, Kubernetes hoặc CI/CD.

**Trả ALLOW cho resource permission mà chưa kiểm tra resource.** Nếu quyết định phụ thuộc owner, System hoặc classification, hãy dùng conditional decision để plugin đánh giá trên resource.

**Dùng conditional cho thao tác tạo resource.** Resource chưa tồn tại nên không thể đánh giá condition trên entity đích. Hãy quyết định trực tiếp dựa trên subject/context.

**Dùng membership kế thừa mà không xác định semantics.** Group cha không tự động là ownership claim trong mọi cấu hình. Kiểm tra resolver/provider và dữ liệu identity.

**Để người dùng tự sửa thuộc tính quyết định quyền.** Nếu mọi contributor có thể tự gắn annotation classification public hoặc tự đổi owner, policy có thể bị bypass qua dữ liệu nguồn. Phải kiểm soát quy trình thay đổi metadata.

**Tự tải toàn bộ resource trong policy.** Với danh sách lớn, việc đọc từng entity rồi lọc trong bộ nhớ vừa tốn tài nguyên vừa dễ sai. Conditional rule cho phép plugin chuyển điều kiện thành query.

**Bảo vệ không đồng đều giữa các plugin.** Permission Framework chỉ có tác dụng trên plugin đã tích hợp. Kiểm tra endpoint và action nào chưa có permission enforcement.

## 14. Checklist thiết kế policy production

- [ ] Liệt kê permission thực tế do từng plugin cung cấp.
- [ ] Xác định Group/role có thẩm quyền và owner của từng resource.
- [ ] Chuẩn hóa User/Group entity references và identity resolver.
- [ ] Xác định thuộc tính resource dùng trong policy và nguồn dữ liệu có thẩm quyền.
- [ ] Phân loại basic permission và resource permission.
- [ ] Dùng ALLOW/DENY cho quyền không gắn resource.
- [ ] Dùng CONDITIONAL cho quyền phụ thuộc resource và plugin có hỗ trợ.
- [ ] Kết hợp allOf, anyOf, not đúng ngữ nghĩa nghiệp vụ.
- [ ] Bảo đảm custom rule có apply và toQuery tương đương.
- [ ] Đăng ký custom rules với plugin sở hữu resource.
- [ ] Bật Permission Framework và thay allow-all policy bằng custom policy.
- [ ] Dùng deny-by-default hoặc allowlist có review.
- [ ] Enforce ở backend; frontend chỉ cải thiện UX.
- [ ] Kiểm tra quyền trên API trực tiếp.
- [ ] Kiểm thử anonymous, thiếu Group, Group stale, owner đổi và resource metadata sai.
- [ ] Không dùng Catalog ownership thay IAM/RBAC của SCM, cloud, Kubernetes hoặc CI/CD.
- [ ] Có log/audit cho quyết định và thay đổi policy.
- [ ] Review policy khi thêm plugin, permission hoặc resource attribute mới.

## 15. Bài tập thực hành

Một tổ chức có ba Group:

- platform-admins: quản trị portal.
- payments: phát triển và sở hữu các Component thanh toán.
- security-reviewers: xem xét dữ liệu nhạy cảm.

Catalog có:

- payment-api, owner là Payments, System là commerce.
- customer-data, owner là Payments, annotation acme.org/data-classification: restricted.
- spring-service, Template có label acme.org/managed-by: platform.

Hãy thiết kế policy cho các yêu cầu:

1. Chỉ Platform Admin được tạo và xóa Location.
2. Payments được xóa Component mà họ sở hữu.
3. Platform Admin được xóa mọi Component.
4. Security Reviewers và owner được đọc customer-data.
5. Chỉ Template Maintainers hoặc Platform Admin được sửa template spring-service.
6. Anonymous không được thực hiện thao tác quản trị.
7. Người dùng không thể có quyền chỉ bằng cách tự sửa annotation trong repository.

Hãy chỉ ra permission nào là basic, permission nào là resource; rule nào có thể dùng sẵn và rule nào cần tự tạo; backend nào enforce; cách test owner, reviewer, admin và người ngoài nhóm.

**Gợi ý đối chiếu:**

- Dùng definitive decision cho các thao tác không có resource đích tại thời điểm kiểm tra.
- Dùng Catalog conditional decision với isEntityOwner cho Component ownership.
- Dùng hasAnnotation hoặc custom rule cho classification.
- Dùng Group membership trong ownership references để nhận diện Platform Admin và Security Reviewers.
- Kiểm soát annotation classification qua quy trình review hoặc nguồn có thẩm quyền.
- Kiểm tra permission ở backend và gọi API trực tiếp bằng từng loại identity.
- Quyền deploy hoặc đọc dữ liệu thực tế vẫn cần được enforce ở hệ thống đích.

## 16. Ghi nhớ

- Permission mô tả hành động; policy quyết định; plugin backend enforce.
- RBAC dùng Group membership, ownership dùng quan hệ User/Group với resource, ABAC dùng thuộc tính của subject/resource/context.
- Backstage có ba loại decision: ALLOW, DENY và CONDITIONAL.
- Resource permission có thể trả conditional decision để plugin áp dụng rule trên entity.
- Catalog hỗ trợ conditions như isEntityOwner, hasAnnotation, hasLabel, hasMetadata, hasSpec và isEntityKind.
- Custom rule cần định nghĩa cả kiểm tra resource (apply) và filter tương ứng (toQuery).
- Permission tạo resource thường cần quyết định trực tiếp vì resource chưa tồn tại.
- Identity resolver phải cung cấp Group membership chính xác để policy theo nhóm và ownership hoạt động.
- Frontend permission check chỉ hỗ trợ giao diện; backend và hệ thống đích vẫn phải thực thi quyền.
- Dùng deny-by-default, kiểm soát metadata có ảnh hưởng tới quyền và kiểm thử API trực tiếp.

## Tài liệu tham khảo

1. [Backstage — Permission Framework Overview](https://backstage.io/docs/permissions/overview/) — kiến trúc tổng thể, policy, plugin và enforcement.
2. [Backstage — Permission Concepts](https://backstage.io/docs/permissions/concepts/) — permission, policy, resource, rule và conditional decision.
3. [Backstage — Getting Started](https://backstage.io/docs/permissions/getting-started/) — bật framework, identity resolver và tạo policy module.
4. [Backstage — Writing a Permission Policy](https://backstage.io/docs/permissions/writing-a-policy/) — ALLOW, DENY, CONDITIONAL, ownership và resource type.
5. [Backstage — Defining Custom Permission Rules](https://backstage.io/docs/permissions/custom-rules/) — createPermissionRule, apply, toQuery và PermissionsRegistryService.
6. [Backstage — Frontend Integration](https://backstage.io/docs/permissions/frontend-integration/) — RequirePermission và kiểm soát giao diện.
7. [Backstage — Permissions Service](https://backstage.io/docs/backend-system/core-services/permissions/) — cách backend plugin gọi Permission Framework.
8. [Backstage — Sign-in Identities and Resolvers](https://backstage.io/docs/auth/identity-resolver/) — identity và ownership references được tạo khi đăng nhập.
