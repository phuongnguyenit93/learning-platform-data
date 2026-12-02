# Đánh giá lựa chọn RBAC, ABAC hoặc hệ thống policy bên ngoài

## 1. Bài toán phân quyền trong developer portal

Một developer portal cần quyết định ai được xem, tạo, thay đổi hoặc xóa tài nguyên nào. Ví dụ, mọi developer có thể đọc Software Catalog; chỉ owner được cập nhật metadata của Component; Platform Team được chạy template tạo service; một nhóm vận hành được triển khai vào production; còn thao tác xóa namespace hoặc secret cần quyền đặc biệt.

Trong module **DEVOPS_BACKSTAGE**, Backstage kết nối Software Catalog, metadata sở hữu, Software Templates, TechDocs và các tích hợp DevOps. Những chức năng này có mức độ nhạy cảm khác nhau. Nếu chỉ kiểm tra người dùng đã đăng nhập, portal có thể vô tình cho phép mọi tài khoản thực hiện hành động vượt quyền. Cần có mô hình authorization xác định quyền theo người dùng, nhóm, hành động và tài nguyên.

Ba hướng thường được cân nhắc:

- **RBAC (Role-Based Access Control):** cấp quyền thông qua vai trò; người dùng hoặc nhóm được gán vào role, role chứa tập quyền.
- **ABAC (Attribute-Based Access Control):** quyết định dựa trên thuộc tính của subject, resource, action và context, ví dụ user thuộc Platform Team, Component thuộc System được quản lý, hành động là deploy và môi trường là staging.
- **External policy system:** dùng một hệ thống policy bên ngoài để quản lý hoặc ra quyết định tập trung, sau đó tích hợp với Backstage Permission Framework.

Đây không phải ba cơ chế loại trừ nhau. RBAC có thể là nền tảng cho quyền phổ thông; ABAC bổ sung điều kiện theo owner, system hoặc environment; external policy engine có thể thực thi kết hợp nhiều mô hình. Câu hỏi thiết kế là mô hình nào phù hợp với độ phức tạp, phạm vi quản trị, khả năng vận hành và mức độ rủi ro của tổ chức.

## 2. Backstage Permission Framework không áp đặt một mô hình duy nhất

Backstage cung cấp **Permission Framework** để các plugin khai báo permission và enforce quyết định; policy do đơn vị triển khai (integrator) lựa chọn. Framework không bắt buộc mọi tổ chức phải dùng RBAC hoặc ABAC.

Các thành phần chính:

| Thành phần | Trách nhiệm |
| --- | --- |
| Permission | Định danh một hành động cần được bảo vệ, ví dụ `catalog.entity.read` hoặc permission tạo template |
| Permission policy | Nhận permission request và danh tính Backstage, trả quyết định authorization |
| Resource | Đối tượng mà hành động tác động tới, ví dụ Catalog entity |
| Rule | Điều kiện do plugin sở hữu để đánh giá trên resource, ví dụ entity có owner thuộc danh sách claims |
| Conditional decision | Quyết định có điều kiện để plugin kiểm tra trên từng resource hoặc chuyển thành truy vấn hiệu quả |
| Enforcement point | Thường là backend plugin; chịu trách nhiệm thực thi quyết định và không trả dữ liệu nếu không được phép |

Luồng tổng quát:

```mermaid
flowchart LR
    U[User request] --> PEP[Plugin backend / PEP]
    PEP -->|Permission + user| PF[Backstage Permission Framework]
    PF --> POLICY[PermissionPolicy]
    POLICY --> DEC[ALLOW / DENY / CONDITIONAL]
    DEC --> PEP
    PEP -->|Enforce / filter resource| DATA[(Catalog / plugin data)]
    PEP --> RESP[Response]
```

**Policy quyết định; plugin enforce.** Một policy đúng nhưng plugin không gọi permission service hoặc không áp dụng conditional filter thì dữ liệu vẫn có thể bị lộ. Ẩn nút trên frontend chỉ cải thiện giao diện; backend endpoint vẫn phải kiểm tra quyền vì request có thể được gọi trực tiếp.

Theo tài liệu Backstage, permission framework cho phép policy được viết bằng code, dùng phương pháp như RBAC/ABAC hoặc tích hợp authorization provider bên ngoài. Xem [Permissions Overview](https://backstage.io/docs/permissions/overview/) và [Permission Concepts](https://backstage.io/docs/permissions/concepts/).

## 3. Những loại permission cần phân biệt

Trước khi chọn mô hình, cần phân loại hành động:

### Basic permission

Basic permission không phụ thuộc một resource cụ thể. Ví dụ:

- Cho phép mở một trang quản trị.
- Cho phép khởi tạo một loại Software Template.
- Cho phép đọc danh sách trạng thái deployment tổng hợp.

Policy thường trả kết quả dứt khoát `ALLOW` hoặc `DENY`.

### Resource permission

Resource permission gắn với một resource cụ thể. Ví dụ:

- Đọc `component:default/payments-api`.
- Xóa một Catalog entity.
- Xem thông tin chi tiết của một deployment.

Quyết định có thể phụ thuộc thuộc tính resource, ví dụ chỉ owner của Component được thay đổi metadata. Plugin có thể định nghĩa rules và trả conditional decision để backend áp dụng điều kiện trên resource.

### Action và resource không phải lúc nào cũng cùng một permission

Một quy trình như chạy Software Template có thể cần nhiều permission ở các bước khác nhau: tạo tác vụ, đọc template, publish repository và đăng ký entity. Chỉ kiểm tra một permission ở nút “Create” không đảm bảo mọi hành động backend sau đó đã được bảo vệ.

Khi thiết kế policy, hãy lập danh sách hành động thực tế và các endpoint thực thi. Không suy luận quyền từ tên trang UI hoặc chỉ từ route frontend.

## 4. RBAC: phân quyền theo vai trò

RBAC gom các permission thành **role**. User hoặc Group được gán role; người có role nhận các quyền mà role đó quy định.

Ví dụ mô hình role cho Backstage:

| Role | Quyền tiêu biểu | Nhóm/người dùng được gán |
| --- | --- | --- |
| `developer` | Đọc Catalog, xem TechDocs, tạo service theo template chuẩn | Developer |
| `service-owner` | Đọc và cập nhật metadata của Component mình sở hữu | Owner của service |
| `platform-engineer` | Quản lý template, tích hợp và cấu hình portal | Platform Team |
| `release-manager` | Chạy release workflow hoặc promote staging theo chính sách | Release Team |
| `security-auditor` | Đọc báo cáo tuân thủ và audit metadata | Security Team |
| `portal-admin` | Quản trị policy và cấu hình đặc quyền | Nhóm quản trị được chỉ định |

Ví dụ một quan hệ role đơn giản:

```text
user:default/alice  -> role:default/developer
group:default/platform-team -> role:default/platform-engineer

role:default/developer:
  - catalog.entity.read
  - scaffolder.template.parameter.read

role:default/platform-engineer:
  - catalog.entity.read
  - scaffolder.template.create
  - scaffolder.template.parameter.read
```

Đây là mô hình minh họa, không phải cú pháp cấu hình RBAC mặc định của Backstage core. Schema role, mapping permission và cách gán Group phụ thuộc plugin RBAC hoặc hệ thống role management được chọn.

### RBAC phù hợp khi nào?

- Tổ chức có nhóm chức năng tương đối ổn định.
- Phần lớn quyền có thể mô tả bằng một số role dễ hiểu.
- Cần quy trình cấp/thu hồi quyền có thể kiểm toán.
- Người quản trị muốn thay đổi quyền mà không sửa logic policy cho từng endpoint.

### Ưu điểm

- Dễ giải thích cho người dùng và quản trị viên.
- Dễ review role và mapping user/group.
- Có thể áp dụng nguyên tắc least privilege qua role nhỏ, tách nhiệm vụ.
- Phù hợp khi quyền chủ yếu gắn với chức năng công việc.

### Hạn chế

- Role explosion: số lượng role tăng mạnh khi phải biểu diễn mọi tổ hợp owner, project, environment và action.
- User có nhiều role có thể nhận quyền rộng ngoài dự kiến nếu cách hợp nhất role không được định nghĩa rõ.
- Quyền theo từng resource như “chỉ sửa Component do team sở hữu” thường cần condition hoặc ABAC bổ sung.
- Membership sai hoặc cũ trong Identity Provider/Catalog có thể cấp quyền sai cho cả nhóm.

## 5. RBAC trong hệ sinh thái Backstage

Backstage Permission Framework là framework policy-agnostic. Để quản lý role bằng giao diện và cấu hình, có thể xem xét plugin cộng đồng **RBAC** trong Backstage Community Plugins.

Package backend hiện được duy trì trong community plugins workspace:

```text
@backstage-community/plugin-rbac-backend
```

RBAC plugin tích hợp với Permission Framework và hỗ trợ quản lý role, policy mapping và conditional permission theo khả năng của plugin. Nó không phải một RBAC engine được bật tự động trong mọi Backstage installation. Cần cài package, đăng ký backend module, cấu hình policy administrators và xác định permission nào được plugin mục tiêu hỗ trợ.

Ví dụ new backend system, đăng ký RBAC backend:

```ts
import { createBackend } from '@backstage/backend-defaults';

const backend = createBackend();

backend.add(import('@backstage/plugin-permission-backend'));
backend.add(import('@backstage-community/plugin-rbac-backend'));

backend.start();
```

Khi dùng RBAC plugin, không đăng ký đồng thời allow-all policy module làm policy thực thi cuối cùng nếu mục tiêu là để RBAC kiểm soát quyết định. Hãy làm theo hướng dẫn cài đặt của đúng phiên bản community plugin.

RBAC plugin không tự làm cho mọi plugin bên thứ ba có authorization đầy đủ. Plugin cần khai báo permission và enforce chúng. Trước khi áp dụng, kiểm tra danh sách permission được plugin hỗ trợ, cách role được gán cho user/group và semantics khi một người có nhiều role.

Tham khảo [Backstage Community Plugins — RBAC](https://github.com/backstage/community-plugins/tree/main/workspaces/rbac).

## 6. ABAC: phân quyền theo thuộc tính

ABAC đánh giá quyết định dựa trên các thuộc tính liên quan tới request:

- **Subject attributes:** user identity, Group membership, department, clearance hoặc employment status.
- **Resource attributes:** owner, System, Domain, lifecycle, classification hoặc environment của resource.
- **Action attributes:** read, update, delete, publish, deploy hoặc approve.
- **Context attributes:** thời gian, network zone, mức độ rủi ro, ticket/change approval hoặc trạng thái hệ thống.

Ví dụ chính sách:

> Developer được đọc Component trong Catalog. Chỉ thành viên Group sở hữu Component mới được sửa metadata. Chỉ Release Manager được triển khai vào production, và chỉ khi có change approval hợp lệ.

Một biểu diễn logic đơn giản:

```text
ALLOW update(component)
WHEN user.groups CONTAINS component.owner

ALLOW deploy(service, environment)
WHEN user.roles CONTAINS "release-manager"
 AND environment.name != "production"

ALLOW deploy(service, environment)
WHEN user.roles CONTAINS "release-manager"
 AND environment.name == "production"
 AND change.approval == "approved"
```

Đây là pseudocode để giải thích thuộc tính; không phải policy language chạy trực tiếp trong Backstage.

### ABAC phù hợp khi nào?

- Quyền phụ thuộc owner, namespace, System, environment hoặc classification.
- Người dùng thuộc nhiều nhóm và resource có nhiều thuộc tính cần kết hợp.
- Cần policy chi tiết mà không muốn tạo role cho mọi tổ hợp thuộc tính.
- Quyết định phụ thuộc context hoặc trạng thái thay đổi theo thời gian.

### Ưu điểm

- Biểu diễn được quyền theo ngữ cảnh và resource cụ thể.
- Giảm nhu cầu tạo hàng loạt role cho từng project/team/environment.
- Phù hợp với ownership trong Software Catalog và quyền theo vòng đời service.
- Có thể kết hợp thuộc tính từ nhiều nguồn như Catalog, identity directory và change management.

### Hạn chế

- Policy phức tạp khó giải thích và kiểm thử hơn RBAC.
- Kết quả phụ thuộc chất lượng và độ mới của thuộc tính.
- Cần xác định nguồn tin cậy cho owner, Group membership, environment và approval.
- Có thể gây tải lớn nếu policy phải gọi nhiều hệ thống hoặc tải toàn bộ resource để đánh giá.

## 7. Áp dụng ABAC bằng rules và conditional decisions trong Backstage

Backstage Permission Framework hỗ trợ resource rules và conditional decisions. Plugin sở hữu resource định nghĩa rule vì plugin hiểu schema và cách truy vấn dữ liệu của nó. Policy có thể kết hợp rule đó với thuộc tính của user để tạo điều kiện.

Ví dụ: chỉ owner được đọc một Catalog entity. Catalog backend cung cấp condition liên quan tới ownership; policy lấy `ownershipEntityRefs` của user và trả conditional decision.

```ts
import {
  AuthorizeResult,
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

export class OwnershipPolicy implements PermissionPolicy {
  constructor(private readonly userInfo: UserInfoService) {}

  async handle(
    request: PolicyQuery,
    user?: PolicyQueryUser,
  ) {
    if (isResourcePermission(request.permission, 'catalog-entity')) {
      const ownershipRefs = user
        ? (await this.userInfo.getUserInfo(user.credentials)).ownershipEntityRefs
        : [];

      return createCatalogConditionalDecision(
        request.permission,
        catalogConditions.isEntityOwner({ claims: ownershipRefs }),
      );
    }

    return { result: AuthorizeResult.DENY };
  }
}
```

Đây là ví dụ tập trung vào cách biểu đạt ownership; cần hoàn thiện policy cho từng permission khác, inject `UserInfoService` theo backend module tương ứng và kiểm tra API `alpha` đúng phiên bản Backstage đang dùng. Không dùng đoạn code này như policy production hoàn chỉnh nếu chưa có các nhánh allow/deny cho toàn bộ permission của ứng dụng.

### Vì sao conditional decision quan trọng?

Giả sử Catalog có hàng chục nghìn entity. Nếu policy phải tải tất cả entity về memory để tìm những entity có owner là user hiện tại, chi phí và nguy cơ rò rỉ tăng cao. Conditional decision cho phép policy trả điều kiện theo rule của Catalog; Catalog backend hiểu schema của entity và có thể chuyển condition thành truy vấn/filter phù hợp.

Policy chỉ đưa ra điều kiện; plugin vẫn phải áp dụng condition đúng cách trước khi trả dữ liệu. Với plugin tự phát triển, cần định nghĩa resource reference, rule, condition exports và enforcement logic. Không tự coi mọi plugin đều hỗ trợ owner-based ABAC chỉ vì Catalog hỗ trợ.

## 8. External policy system: dùng policy engine tập trung

Khi tổ chức đã có một hệ thống policy tập trung hoặc yêu cầu quản trị vượt phạm vi Backstage, có thể tích hợp một **external Policy Decision Point (PDP)**. Backstage permission backend hoặc policy module đóng vai trò adapter/Policy Enforcement Point (PEP), gửi authorization request tới engine và chuyển kết quả về định dạng Permission Framework.

Một external policy system có thể là:

- OPA (Open Policy Agent) với policy Rego.
- Cedar hoặc một policy service dựa trên Cedar.
- Hệ thống authorization doanh nghiệp do tổ chức tự vận hành.
- Dịch vụ policy gắn với IAM, governance hoặc entitlement management.

Backstage core không tự cài sẵn một kết nối OPA/Cedar chung cho mọi tổ chức. Cần viết hoặc cài adapter phù hợp, ánh xạ identity, permission, resource attributes và decision format. Không chỉ khai báo URL engine là Backstage tự động chuyển sang dùng nó.

```mermaid
flowchart LR
    U[Backstage user] --> PL[Plugin backend / PEP]
    PL --> PB[Backstage Permission Backend]
    PB --> AD[Custom PermissionPolicy adapter]
    AD -->|Subject + action + resource + context| PDP[External policy engine]
    PDP -->|Permit / Deny / obligations| AD
    AD -->|Backstage decision| PB
    PB --> PL
    PL --> DATA[(Resource data)]
```

### Ưu điểm

- Chính sách có thể được dùng chung giữa Backstage, API gateway, CI/CD và các ứng dụng khác.
- Có thể tận dụng policy language, tooling, test, audit và governance đã được tổ chức chuẩn hóa.
- Tách vòng đời policy khỏi vòng đời triển khai Backstage.
- Phù hợp môi trường có nhiều ứng dụng cần quyết định quyền thống nhất.

### Hạn chế

- Tăng thêm thành phần vận hành: availability, network, latency, scaling và version compatibility.
- Cần adapter ánh xạ identity/attributes/permissions giữa hai hệ thống.
- External engine có thể trả policy result mà Backstage plugin không thể enforce trực tiếp, đặc biệt khi cần filter resource list.
- Phải định nghĩa hành vi khi engine timeout, unavailable hoặc trả response không hợp lệ.
- Policy debugging phân tán giữa Backstage, adapter và engine.

## 9. So sánh RBAC, ABAC và external policy system

| Tiêu chí | RBAC | ABAC | External policy system |
| --- | --- | --- | --- |
| Đơn vị quyết định | Role và permission mapping | Thuộc tính subject/resource/action/context | Policy được quản lý ngoài Backstage |
| Độ dễ hiểu | Cao khi số role nhỏ | Trung bình đến thấp nếu rule phức tạp | Phụ thuộc policy language và tooling |
| Quyền theo owner/resource | Cần condition hoặc role theo phạm vi | Tự nhiên, phù hợp | Có thể biểu diễn nếu engine nhận đủ attributes |
| Quyền theo environment/context | Có thể làm role riêng nhưng dễ tăng số role | Phù hợp | Phù hợp nếu external engine hỗ trợ |
| Quản trị | Role admin và membership | Data/policy owner và attribute governance | Policy platform team và engine operations |
| Hiệu năng | Thường dễ cache theo role/mapping | Phụ thuộc số thuộc tính và cách đánh giá | Thêm network hop và latency |
| Audit | Dễ audit gán role | Cần giải thích rule/attribute dẫn tới quyết định | Có thể tập trung audit nếu engine hỗ trợ |
| Rủi ro nổi bật | Role explosion, stale membership | Attribute sai/cũ, policy khó kiểm thử | Engine outage, mapping lỗi, adapter/enforcement sai |
| Phù hợp | Tổ chức vừa, quyền theo chức năng | Ownership/resource/context-driven access | Tổ chức có authorization platform dùng chung |

Không có lựa chọn thắng trong mọi tình huống. Một tổ chức nhỏ có thể bắt đầu với RBAC đơn giản và một số ownership conditions; một tổ chức có nhiều ứng dụng và yêu cầu audit tập trung có thể cần external PDP; một portal với quyền chủ yếu theo Catalog ownership có thể dùng ABAC/conditional rules trong Backstage mà không cần thêm engine ngoài.

## 10. Mô hình kết hợp: RBAC làm nền, ABAC làm điều kiện

Trong nhiều developer portal, mô hình kết hợp dễ quản trị hơn việc cố dùng một cơ chế cho mọi quyền:

- RBAC quyết định **nhóm chức năng nào được thực hiện loại hành động nào**.
- ABAC/conditions quyết định **hành động đó được thực hiện trên resource cụ thể nào**.
- External policy engine được dùng khi cần chia sẻ quyết định giữa nhiều ứng dụng hoặc enforce governance ở cấp doanh nghiệp.

Ví dụ quyền sửa Component:

```text
Step 1 — RBAC:
  user must have role service-maintainer

Step 2 — ABAC:
  component.spec.owner must match one of user's ownershipEntityRefs

Step 3 — Context:
  component.lifecycle must not be deprecated

Result:
  ALLOW only when all required conditions pass
```

Ví dụ quyền deploy:

```text
RBAC:
  user belongs to release-manager role

ABAC:
  target environment is staging OR
  (target environment is production AND service owner is approved)

External policy (optional):
  change ticket is approved and deployment window is open
```

Trong thiết kế thật, hãy xác định rõ semantics kết hợp điều kiện là **AND** hay **OR**. Ví dụ, nếu user thuộc hai role và mỗi role mang một condition, RBAC plugin có thể hợp nhất điều kiện theo semantics riêng của plugin; không giả định các điều kiện luôn được nối AND. Kiểm tra tài liệu và test của plugin đang dùng.

## 11. Quyết định dùng policy engine bên ngoài hay policy nội bộ

External policy engine phù hợp khi có ít nhất một nhu cầu rõ ràng:

- Nhiều ứng dụng ngoài Backstage cần cùng một bộ policy.
- Chính sách do một nhóm governance/security quản lý độc lập với nhóm portal.
- Có yêu cầu audit, versioning, approval, policy test và rollout tập trung.
- Cần kết hợp thuộc tính từ IAM, CMDB, ticket/change management hoặc risk engine.
- Tổ chức đã có nền tảng policy được vận hành ổn định.

Nếu chỉ cần kiểm soát vài hành động trong Catalog và Scaffolder, custom `PermissionPolicy` hoặc RBAC plugin có thể đơn giản hơn. Một engine mới tạo thêm dependency vận hành; nếu không có nhu cầu chia sẻ hoặc governance cụ thể, chi phí đó có thể lớn hơn lợi ích.

### Các câu hỏi kiến trúc

| Câu hỏi | Tác động tới quyết định |
| --- | --- |
| Có bao nhiêu ứng dụng cần cùng policy? | Một app có thể dùng policy nội bộ; nhiều app nghiêng về external PDP |
| Quyền có phụ thuộc owner và metadata resource? | Cần ABAC/conditional rules hoặc external engine nhận resource attributes |
| Ai là người thay đổi policy? | Platform team, security team hay delegated role admins |
| Policy cần hoạt động khi engine ngoài unavailable? | Phải định nghĩa fail-closed và khả năng degraded mode |
| Có cần explain/audit lý do deny? | Chọn engine/adapter có decision trace an toàn |
| Plugin đã hỗ trợ permission chưa? | Nếu chưa, phải tích hợp enforcement trước khi policy có hiệu lực |
| Có thể đồng bộ Group/attributes đáng tin cậy không? | Attribute quality quyết định chất lượng ABAC/RBAC |

## 12. Thiết kế adapter cho external PDP

Khi tích hợp OPA hoặc engine khác, adapter của Backstage nên thực hiện các bước:

1. Nhận `PolicyQuery` và user identity từ Permission Framework.
2. Chuẩn hóa subject thành entity reference và các ownership/group attributes đã được xác minh.
3. Ánh xạ permission thành action ổn định, ví dụ `catalog.entity.read`, `scaffolder.task.create`.
4. Lấy resource attributes cần thiết từ plugin/resource API theo nguyên tắc tối thiểu.
5. Gửi request có xác thực tới PDP qua network nội bộ/TLS.
6. Chuyển `permit` thành `ALLOW`, `deny` thành `DENY`, và kết quả điều kiện thành conditional decision tương thích với rule của plugin.
7. Ghi decision metadata an toàn để audit, không ghi token hoặc dữ liệu nhạy cảm.

Pseudocode adapter:

```ts
class ExternalPdpPolicy implements PermissionPolicy {
  constructor(private readonly pdp: PolicyDecisionClient) {}

  async handle(request: PolicyQuery, user?: PolicyQueryUser) {
    const subject = user
      ? await resolveVerifiedSubject(user)
      : { kind: 'anonymous' };

    const decision = await this.pdp.evaluate({
      subject,
      action: request.permission.name,
      resource: mapResourceAttributes(request.permission),
    });

    if (decision.effect === 'permit') {
      return { result: AuthorizeResult.ALLOW };
    }

    return { result: AuthorizeResult.DENY };
  }
}
```

Đây là pseudocode minh họa, không phải implementation có thể biên dịch trực tiếp: `resolveVerifiedSubject`, `mapResourceAttributes` và `PolicyDecisionClient` cần được triển khai theo engine, plugin và schema thực tế. Ví dụ chỉ ánh xạ permit/deny; nếu cần ABAC filter trên danh sách resource, adapter phải chuyển kết quả sang condition/rule tương thích hoặc thiết kế API truy vấn từng resource. Không thể trả một chuỗi điều kiện tùy ý rồi giả định plugin Backstage tự hiểu.

### Fail-closed và availability

Nếu PDP không phản hồi, timeout hoặc trả payload không hợp lệ, hành vi an toàn mặc định cho thao tác nhạy cảm là **deny**. Không chuyển sang allow-all để giữ portal hoạt động. Có thể phân loại endpoint đọc công khai với thao tác ghi/triển khai, nhưng mọi ngoại lệ cần được thiết kế và kiểm thử rõ.

Giảm rủi ro vận hành bằng:

- Timeout ngắn và retry có giới hạn; tránh retry vô hạn trong request người dùng.
- Circuit breaker và health monitoring cho PDP.
- Cache decision chỉ khi hiểu rõ TTL, policy version, identity changes và resource changes.
- Không cache kết quả allow lâu hơn vòng đời quyền hoặc thay đổi owner.
- Log decision ID, policy version, subject reference đã chuẩn hóa và permission name; hạn chế lưu attributes nhạy cảm.
- Đảm bảo PDP không thể bị gọi với URL tùy ý hoặc credential do user kiểm soát.

## 13. Identity và dữ liệu thuộc tính quyết định chất lượng policy

RBAC và ABAC đều phụ thuộc identity. Nếu sign-in resolver ánh xạ user sai hoặc Group membership cũ, policy có thể cấp quyền sai dù logic code đúng.

Backstage identity có thể cung cấp:

- `userEntityRef`: entity reference của người dùng đã đăng nhập.
- `ownershipEntityRefs`: User và các Group mà user thuộc về theo identity resolver.

Resource attributes có thể lấy từ Catalog, chẳng hạn `spec.owner`, `spec.system`, `metadata.namespace`, `metadata.tags` hoặc lifecycle. Context có thể đến từ deployment target, change ticket hoặc thông tin môi trường được backend xác minh.

Các nguyên tắc:

- Chọn nguồn chuẩn cho User/Group và đồng bộ membership theo SLA.
- Không tin thuộc tính do frontend gửi lên nếu backend có thể tra cứu từ nguồn đáng tin cậy.
- Không dùng display name làm khóa; dùng entity reference ổn định.
- Kiểm tra owner reference có thể phân giải tới Group/User thật.
- Khi user rời nhóm hoặc service đổi owner, cập nhật dữ liệu và invalidation/cache theo thời gian phù hợp.
- Không dùng `metadata.tags` do người dùng tự sửa làm thuộc tính bảo mật nếu không có governance/review.

## 14. Kiểm thử và quản trị policy

Một policy tốt cần được kiểm thử như code nghiệp vụ quan trọng. Bộ test tối thiểu nên có:

| Trường hợp | Kỳ vọng |
| --- | --- |
| User có role và resource đúng owner | Allow |
| User có role nhưng không phải owner | Deny hoặc conditional filter loại resource |
| User không có role | Deny |
| Group membership bị thiếu/cũ | Không cấp quyền dựa trên membership không xác minh |
| Resource không có owner | Deny hoặc xử lý theo ngoại lệ được phê duyệt |
| Policy engine timeout | Fail closed cho thao tác nhạy cảm |
| Permission không được policy nhận diện | Deny mặc định hoặc hành vi đã định nghĩa rõ |
| User có nhiều role | Kết quả hợp nhất đúng semantics và không vượt quyền |
| Owner thay đổi | Quyền cũ bị thu hồi theo SLA |
| Direct backend API request | Enforcement giống như khi gọi từ UI |

Ngoài unit test policy, cần integration test cho permission backend và plugin enforcement. Kiểm tra cả basic permission lẫn resource permission/conditional decision. Frontend `RequirePermission` hoặc UI hiding không thay thế backend test.

### Quản trị thay đổi

- Policy thay đổi cần review bởi data owner/security/platform theo phạm vi tác động.
- Lưu version policy, test result và lý do thay đổi.
- Có quy trình rollback và khôi phục quyền khi cấu hình sai.
- Định kỳ rà soát role không còn dùng, thành viên không còn thuộc nhóm và quyền đặc biệt.
- Theo dõi tỷ lệ deny, policy evaluation latency, PDP error và các request bị từ chối bất thường.
- Không log access token, private data hoặc toàn bộ resource payload để giải thích quyết định.

## 15. Lộ trình triển khai theo mức độ trưởng thành

Một lộ trình thực tế có thể đi từ đơn giản tới phức tạp:

**Giai đoạn 1 — Permission inventory:** liệt kê hành động, resource, endpoint và plugin; bật Permission Framework và đảm bảo plugin thực thi permission. Không mặc định mọi backend endpoint đã được bảo vệ.

**Giai đoạn 2 — RBAC nền tảng:** tạo một số role chức năng nhỏ như developer, service-owner, platform-engineer và portal-admin. Đồng bộ membership từ Group đáng tin cậy, kiểm tra role assignment và audit.

**Giai đoạn 3 — ABAC theo resource:** bổ sung conditions cho owner, System, lifecycle và environment. Dùng conditional decisions/rules do plugin sở hữu để lọc resource hiệu quả.

**Giai đoạn 4 — External PDP khi có nhu cầu:** tích hợp engine tập trung nếu nhiều ứng dụng cần cùng policy hoặc governance đòi hỏi. Xây adapter, timeout/fail-closed, decision audit và test đồng bộ.

**Giai đoạn 5 — Continuous governance:** rà soát quyền định kỳ, đo policy quality, xử lý stale attributes, kiểm tra thay đổi owner và kiểm toán quyền đặc biệt.

Không cần triển khai external policy engine ngay từ đầu. Hãy chỉ thêm thành phần khi có yêu cầu vận hành hoặc governance đủ rõ để biện minh cho chi phí.

## 16. Checklist và tiêu chí hoàn thành

Trước khi chọn và triển khai authorization model cho Backstage, hãy xác nhận:

- [ ] Đã lập danh sách permission theo hành động và resource, bao gồm các endpoint backend.
- [ ] Plugin thực sự enforce permission; không chỉ ẩn nút trên frontend.
- [ ] RBAC role được định nghĩa theo chức năng, có owner, quy trình cấp/thu hồi và review định kỳ.
- [ ] Đã đánh giá nguy cơ role explosion và semantics khi user có nhiều role.
- [ ] ABAC chỉ sử dụng attributes từ nguồn đáng tin cậy, có schema và freshness rõ ràng.
- [ ] Resource rules/conditional decisions được plugin hỗ trợ và áp dụng hiệu quả trên dữ liệu.
- [ ] Đã xác định source of truth cho User, Group, owner, System và environment.
- [ ] External PDP chỉ được chọn khi có nhu cầu policy dùng chung hoặc governance tập trung rõ ràng.
- [ ] Adapter external engine ánh xạ subject/action/resource chính xác và xử lý permit/deny/conditional tương thích.
- [ ] PDP timeout/unavailable/invalid response có fail-closed behavior cho thao tác nhạy cảm.
- [ ] Có unit/integration tests cho allow, deny, conditional, stale attributes, multiple roles và direct API access.
- [ ] Có audit, policy versioning, monitoring, rollback và quy trình review.
- [ ] Đã kiểm tra quyền nhạy cảm của Catalog, Scaffolder, SCM, CI/CD và cloud integrations.

Người học hoàn thành chủ đề **Phân quyền — Đánh giá lựa chọn RBAC, ABAC hoặc hệ thống policy bên ngoài** khi có thể giải thích Permission Framework của Backstage, so sánh ưu/nhược điểm của ba lựa chọn, thiết kế mô hình kết hợp RBAC và ABAC theo ownership/resource, và xác định khi nào cần external PDP. Mục tiêu là bảo vệ các luồng tự phục vụ của **DEVOPS_BACKSTAGE** theo nguyên tắc least privilege, có thể kiểm thử và kiểm toán.

## Tài liệu tham khảo

- [Backstage Permissions — Overview](https://backstage.io/docs/permissions/overview/)
- [Backstage Permissions — Concepts](https://backstage.io/docs/permissions/concepts/)
- [Backstage Permissions — Getting Started](https://backstage.io/docs/permissions/getting-started/)
- [Backstage Permissions — Writing a Policy](https://backstage.io/docs/permissions/writing-a-policy/)
- [Backstage Permissions — Frontend Integration](https://backstage.io/docs/permissions/frontend-integration/)
- [Backstage Community Plugins — RBAC](https://github.com/backstage/community-plugins/tree/main/workspaces/rbac)
- [Backstage PermissionPolicy API](https://backstage.io/api/stable/interfaces/_backstage_plugin-permission-node.index.PermissionPolicy.html)
