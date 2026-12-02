# Kiểm thử quyền hiệu lực của nhiều vai trò và trường hợp bị từ chối

> **Chương: Phân quyền.** Trong **DEVOPS_BACKSTAGE**, một người dùng có thể là developer, owner của service, thành viên nhóm Platform hoặc auditor; backend plugin cũng có thể gọi API bằng danh tính service. Để bảo vệ Catalog, Software Templates, TechDocs và các thao tác DevOps, cần kiểm thử quyền hiệu lực trên từng tổ hợp **principal – vai trò – hành động – tài nguyên**. Bài này xây dựng ma trận kiểm thử, xác minh cả kết quả cho phép lẫn từ chối và kiểm tra các ranh giới nơi quyền có thể bị áp dụng sai.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích quyền hiệu lực được quyết định bởi principal, permission, resource, điều kiện và policy như thế nào.
2. Phân biệt role trong quy ước tổ chức với permission mà Backstage/plugin thực sự kiểm tra.
3. Xây dựng ma trận role–action–resource cho developer, owner, platform admin, auditor và service principal.
4. Kiểm thử các quyết định `ALLOW`, `DENY` và `CONDITIONAL`.
5. Viết unit test cho policy logic và integration test cho permission framework/plugin endpoint.
6. Kiểm tra trường hợp hợp lệ, không có quyền, danh tính không hợp lệ và điều kiện tài nguyên không thỏa.
7. Xác minh API backend thực thi quyền, kể cả khi người dùng gọi trực tiếp thay vì qua giao diện.
8. Phân biệt `401 Unauthorized`, `403 Forbidden` và lỗi hệ thống trong kết quả kiểm thử.
9. Duy trì regression tests khi thay đổi Group membership, role mapping, permission policy hoặc plugin.

## 2. “Quyền hiệu lực” nghĩa là gì?

Một người dùng đăng nhập thành công chưa chắc được phép thực hiện mọi hành động. Quyền hiệu lực là kết quả khi hệ thống đánh giá request cụ thể với danh tính, permission, tài nguyên và policy đang áp dụng.

Có thể mô hình hóa:

```text
Effective access =
  Principal
  + Permission / Action
  + Resource
  + Context / Conditions
  + Policy decision
```

Ví dụ:

- Principal: `user:default/alex`.
- Group/role: thành viên `group:default/payments-team`, vai trò Service Owner.
- Permission: cập nhật metadata của Component.
- Resource: `component:default/payments-service`.
- Context: owner của Component là `group:default/payments-team`.
- Kết quả: ALLOW nếu policy cho phép owner cập nhật loại thay đổi đó.

Nếu cùng người dùng gửi request cập nhật `component:default/customer-portal`, kết quả có thể là DENY vì Component thuộc nhóm khác. Vai trò không tự tạo quyền toàn cục; quyền phụ thuộc tài nguyên và hành động.

### 2.1 Authentication, identity, role và authorization

| Khái niệm | Câu hỏi | Ví dụ |
|---|---|---|
| Authentication | Người gọi đã được xác thực chưa? | Đăng nhập bằng OIDC |
| Identity | Người gọi là ai? | `user:default/alex` |
| Group membership | Người dùng thuộc nhóm nào? | `group:default/payments-team` |
| Role | Tổ chức gán trách nhiệm nào? | Developer, Service Owner, Auditor |
| Permission | Hành động nào đang được hỏi? | `catalog.entity.read` |
| Authorization | Chủ thể này có được làm hành động trên tài nguyên này không? | ALLOW/DENY/CONDITIONAL |

Backstage Permission Framework cung cấp cơ chế kiểm tra permission cho plugin. Cách tổ chức role có thể do policy tùy chỉnh, Group membership hoặc plugin RBAC bổ sung đảm nhiệm. Các tên Developer, Service Owner, Platform Admin và Auditor trong bài là **vai trò ví dụ của tổ chức**, không phải danh sách role mặc định được mọi Backstage instance tự tạo.

## 3. Permission Framework và ba loại quyết định

### 3.1 Permission được khai báo bởi plugin

Plugin định nghĩa các permission mà API của nó cần kiểm tra. Ví dụ trong Catalog có permission liên quan tới đọc, tạo và xóa entity hoặc location; Scaffolder có permission cho việc tạo/đọc/hủy task và truy cập template/step tùy phiên bản.

Một permission thường có:

- Tên định danh, ví dụ `catalog.entity.read`.
- Loại permission: resource permission hoặc permission không gắn với một resource cụ thể.
- Resource type khi permission cần kiểm tra điều kiện theo entity.
- Metadata và rule hỗ trợ policy/permission integration.

Tên permission cụ thể phụ thuộc plugin và phiên bản. Hãy đọc danh sách permission mà plugin đang cài công bố; không tự đoán tên từ nhãn nút trên UI.

### 3.2 Permission policy quyết định

Policy nhận yêu cầu permission cùng thông tin principal rồi trả về một trong các kết quả:

| Kết quả | Ý nghĩa | Hành vi mong đợi |
|---|---|---|
| `ALLOW` | Request được phép | Plugin tiếp tục xử lý |
| `DENY` | Request không được phép | Plugin từ chối |
| `CONDITIONAL` | Cần đánh giá thêm điều kiện trên resource | Resource permission integration áp dụng condition trước khi trả dữ liệu |

`CONDITIONAL` không phải một dạng `ALLOW` rộng. Ví dụ policy có thể cho phép đọc các entity thuộc team của người dùng; Catalog cần áp dụng condition trên từng entity để chỉ trả các entity thỏa điều kiện.

Nếu plugin không hỗ trợ resource permission/conditional decision đúng cách, không được giả định condition sẽ tự được thực thi. Kiểm tra khả năng tích hợp của plugin và test kết quả trên resource thật.

### 3.3 Quy trình kiểm tra quyền

```mermaid
flowchart TD
  REQ["HTTP request / plugin call"] --> AUTH["Xác minh credentials"]
  AUTH --> ID["Xác định principal và identity"]
  ID --> PERM["Plugin yêu cầu permission"]
  PERM --> POLICY["Permission policy"]
  POLICY --> DEC{"Decision"}
  DEC -->|"ALLOW"| EXEC["Plugin xử lý request"]
  DEC -->|"DENY"| FORBID["Từ chối request"]
  DEC -->|"CONDITIONAL"| COND["Áp dụng condition trên resource"]
  COND --> FILTER["Chỉ xử lý resource thỏa điều kiện"]
  COND --> FORBID
```

Một kiểm thử chỉ gọi hàm policy là chưa đủ để chứng minh endpoint thực sự bảo vệ dữ liệu. Cần kiểm tra cả plugin gọi permission service, xử lý conditional decision và từ chối request tại backend.

## 4. Xây dựng mô hình vai trò cho DEVOPS_BACKSTAGE

Trước khi viết test, hãy thống nhất mỗi role có quyền gì. Bảng sau là mô hình mẫu; tổ chức cần ánh xạ nó vào Group, RBAC role hoặc custom policy đang triển khai.

| Vai trò ví dụ | Mục đích | Quyền điển hình |
|---|---|---|
| Developer | Phát triển và khám phá phần mềm | Đọc Catalog, xem Docs, tạo Scaffolder task được phép |
| Service Owner | Chịu trách nhiệm một hoặc nhiều entity | Quyền của Developer và cập nhật metadata/operation trên entity thuộc phạm vi |
| Platform Admin | Quản trị portal và nền tảng | Quản lý cấu hình/catalog location/template theo policy; quyền nhạy cảm cần audit |
| Auditor | Kiểm tra và thu thập bằng chứng | Đọc dữ liệu được phép, xem audit; không sửa hoặc deploy |
| Service Principal | Plugin/backend thực hiện công việc | Chỉ gọi API-to-API được policy cho phép |
| Anonymous/Unauthenticated | Chưa có danh tính hợp lệ | Chỉ truy cập endpoint công khai được cấu hình; từ chối dữ liệu riêng tư |

Một role có thể được ánh xạ tới Group:

- `group:default/developers`
- `group:default/payments-team`
- `group:default/platform-admins`
- `group:default/auditors`

Group membership phải đến từ nguồn danh tính có thẩm quyền hoặc quy trình quản trị đã xác định. Không tạo role bằng cách tin vào một chuỗi role do frontend tự gửi.

### 4.1 Ma trận hành động mẫu

| Tài nguyên / hành động | Developer | Owner của tài nguyên | Platform Admin | Auditor | Service |
|---|---:|---:|---:|---:|---:|
| Đọc Catalog entity nội bộ | ALLOW | ALLOW | ALLOW | ALLOW | Theo API scope |
| Cập nhật metadata entity | DENY | ALLOW trong phạm vi | ALLOW theo policy | DENY | Chỉ API chuyên biệt |
| Xóa entity/location | DENY | Thường DENY | ALLOW có kiểm soát | DENY | DENY mặc định |
| Xem TechDocs được phép | ALLOW | ALLOW | ALLOW | ALLOW | Theo API scope |
| Tạo Scaffolder task đã duyệt | ALLOW | ALLOW | ALLOW | DENY | Theo automation scope |
| Hủy task của người khác | DENY | DENY mặc định | Theo policy/audit | DENY | Chỉ task do service quản lý |
| Deploy dev/staging service thuộc phạm vi | Theo policy | ALLOW trong phạm vi | ALLOW theo policy | DENY | Theo workload scope |
| Deploy production | DENY mặc định | Cần approval/policy riêng | Cần approval/policy riêng | DENY | Chỉ pipeline được ủy quyền |

Không nhất thiết phải triển khai đúng bảng mẫu. Hãy xác định rõ các ngoại lệ, đặc biệt với quyền xóa, publish, thay đổi location và deploy production. Quyền admin cũng cần giới hạn theo nhiệm vụ và ghi audit.

### 4.2 Vai trò không thay thế resource ownership

Nếu Alex là thành viên `payments-team`, điều đó có thể khiến Alex có quyền trên `payments-service` khi policy đánh giá Group ownership. Nó không có nghĩa Alex sở hữu tất cả Component hoặc được deploy mọi môi trường.

Cần test riêng:

- Người dùng thuộc đúng Group owner.
- Người dùng thuộc Group khác.
- Người dùng thuộc nhiều Group.
- Người dùng không có Group membership.
- Group tồn tại nhưng dữ liệu membership chưa được đồng bộ.
- Group owner bị đổi hoặc không còn tồn tại.

## 5. Lập ma trận kiểm thử trước khi chạy

Một ma trận tốt bao phủ ít nhất bốn chiều:

1. **Principal:** user, service, anonymous hoặc identity không hợp lệ.
2. **Vai trò:** developer, owner, admin, auditor và nhóm không liên quan.
3. **Hành động:** read, create, update, delete, deploy, approve.
4. **Tài nguyên/context:** entity của chính team, entity của team khác, public/private, dev/staging/production.

Ví dụ các test case:

| ID | Principal / role | Action | Resource | Kết quả mong đợi |
|---|---|---|---|---|
| P01 | Developer / developers | Read | `payments-service` | ALLOW |
| P02 | Developer / developers | Update | `payments-service` | DENY |
| P03 | Owner / payments-team | Update | `payments-service` | ALLOW |
| P04 | Owner / payments-team | Update | `customer-portal` | DENY |
| P05 | Platform Admin | Delete | Test location | ALLOW theo policy và audit |
| P06 | Auditor | Read | Entity được kiểm toán | ALLOW |
| P07 | Auditor | Update | Entity bất kỳ | DENY |
| P08 | Anonymous | Read | Entity nội bộ | DENY |
| P09 | Service `delivery` | Read | Catalog API được cấp scope | Theo service policy |
| P10 | Service `delivery` | Delete | Catalog entity | DENY mặc định |
| P11 | User không thuộc Group | Deploy | Production service | DENY |
| P12 | Owner | Deploy | Dev environment của service | ALLOW nếu policy cho phép |
| P13 | Owner | Deploy | Production | DENY nếu thiếu approval |
| P14 | User bị disable/không resolve | Update | Entity | DENY |
| P15 | Developer | Read | Entity bị giới hạn bởi condition | Chỉ trả resource thỏa condition |

Đừng chỉ đếm số test. Mỗi permission quan trọng cần có ít nhất một trường hợp được phép và một trường hợp bị từ chối, cùng các ranh giới quan trọng như resource owner khác, namespace khác và principal type khác.

## 6. Chuẩn bị dữ liệu kiểm thử ổn định

Dùng fixture rõ ràng để test có thể lặp lại. Ví dụ:

| Fixture | Identity / ownership | Mục đích |
|---|---|---|
| `user:default/alex` | Member của `group:default/payments-team` | Developer/Owner |
| `user:default/sam` | Member của `group:default/customer-team` | Người dùng team khác |
| `user:default/pat` | Member của `group:default/platform-admins` | Platform Admin |
| `user:default/lee` | Member của `group:default/auditors` | Auditor |
| `user:default/guest` | Không có Group đặc quyền | User thông thường |
| Service `delivery` | Service principal của plugin Delivery | API-to-API |
| Anonymous | Không có credentials hợp lệ | Kiểm thử truy cập công khai |

Entity fixture:

- `component:default/payments-service`, owner `group:default/payments-team`.
- `component:default/customer-portal`, owner `group:default/customer-team`.
- `component:default/internal-tool`, visibility nội bộ hoặc condition riêng.
- Một Scaffolder template được phép và một template hạn chế.
- Một deployment resource thuộc dev và một resource production.

Không dùng dữ liệu production hoặc token thật trong test. Fixture nên có tên ổn định và được reset giữa các test để tránh phụ thuộc thứ tự chạy.

## 7. Unit test cho policy logic

### 7.1 Tách rule nghiệp vụ thành hàm có thể kiểm thử

Ví dụ policy đơn giản cho thao tác trên Component. Đoạn mã dưới đây mô tả rule mẫu của tổ chức, không phải policy mặc định của Backstage:

```ts
type Role =
  | 'developer'
  | 'service-owner'
  | 'platform-admin'
  | 'auditor';

type Action = 'read' | 'update' | 'delete' | 'deploy';

type Principal = {
  kind: 'user' | 'service' | 'anonymous';
  roles: Role[];
  ownershipEntityRefs: string[];
};

type Resource = {
  owner: string;
  environment?: 'dev' | 'staging' | 'production';
};

function canPerform(
  principal: Principal,
  action: Action,
  resource: Resource,
): boolean {
  if (principal.kind !== 'user') {
    return false;
  }

  const isAdmin = principal.roles.includes('platform-admin');
  const isOwner = principal.ownershipEntityRefs.includes(resource.owner);

  if (action === 'read') {
    return true;
  }

  if (action === 'update') {
    return isAdmin || isOwner;
  }

  if (action === 'delete') {
    return isAdmin;
  }

  if (action === 'deploy') {
    return (
      (isAdmin || isOwner) &&
      resource.environment !== 'production'
    );
  }

  return false;
}
```

Hàm mẫu thể hiện một số quyết định:

- Chỉ user principal được xét trong rule này; service cần policy riêng.
- User được đọc entity nội bộ trong ví dụ.
- Owner chỉ được update entity có owner ref nằm trong ownership refs.
- Delete giới hạn cho Platform Admin.
- Deploy production cần approval/policy khác, nên rule này từ chối.

Nếu ứng dụng dùng RBAC plugin, role có thể được giải quyết từ role assignment thay vì tự lưu trong trường roles. Nếu policy dựa trên Group ownership, fixture cần phản ánh đúng ownership refs mà identity/user info service cung cấp.

### 7.2 Kiểm thử theo bảng

Ví dụ với Jest:

```ts
import { describe, expect, it } from '@jest/globals';

const payments = {
  owner: 'group:default/payments-team',
  environment: 'dev' as const,
};

type Case = {
  name: string;
  principal: Principal;
  action: Action;
  resource?: Resource;
  expected: boolean;
};

const cases: Case[] = [
  {
    name: 'owner can update owned component',
    principal: {
      kind: 'user',
      roles: ['service-owner'],
      ownershipEntityRefs: ['group:default/payments-team'],
    },
    action: 'update',
    expected: true,
  },
  {
    name: 'developer cannot update component',
    principal: {
      kind: 'user',
      roles: ['developer'],
      ownershipEntityRefs: ['group:default/payments-team'],
    },
    action: 'update',
    expected: false,
  },
  {
    name: 'owner cannot update another team component',
    principal: {
      kind: 'user',
      roles: ['service-owner'],
      ownershipEntityRefs: ['group:default/payments-team'],
    },
    action: 'update',
    resource: { owner: 'group:default/customer-team' },
    expected: false,
  },
  {
    name: 'auditor cannot delete',
    principal: {
      kind: 'user',
      roles: ['auditor'],
      ownershipEntityRefs: [],
    },
    action: 'delete',
    expected: false,
  },
  {
    name: 'service principal cannot use user-only update rule',
    principal: {
      kind: 'service',
      roles: [],
      ownershipEntityRefs: [],
    },
    action: 'update',
    expected: false,
  },
];

describe('effective access rules', () => {
  it.each(cases)('$name', testCase => {
    const resource = testCase.resource ?? payments;

    expect(
      canPerform(
        testCase.principal,
        testCase.action,
        resource,
      ),
    ).toBe(testCase.expected);
  });
});
```

Ví dụ tập trung vào rule function để test nhanh các tổ hợp. Trong code thực tế, hãy định nghĩa type fixture dùng chung và bổ sung cases cho role kết hợp, nhiều Group, môi trường production, resource thiếu owner và principal không xác định.

### 7.3 Những test case unit quan trọng

- Developer không được update/delete chỉ vì có quyền read.
- Owner chỉ được thao tác trên entity mà họ sở hữu.
- Owner của Group A không được thao tác trên entity của Group B.
- Auditor không được sửa dữ liệu.
- Admin có quyền quản trị theo đúng phạm vi, không tự động bypass mọi policy.
- Service principal không được sử dụng rule dành riêng cho user.
- Anonymous và identity không resolve đều bị từ chối với tài nguyên nội bộ.
- Production deployment bị từ chối nếu thiếu approval context.
- Resource không có owner không được mở quyền theo fallback quá rộng.

## 8. Kiểm thử PermissionPolicy và conditional decisions

Unit test hàm nghiệp vụ chưa chứng minh policy được nối đúng vào Backstage Permission Framework. Cần kiểm tra adapter/policy nhận đúng permission, principal và resource context.

### 8.1 Kiểm thử policy decision

Với Permission Framework, policy nhận permission request và user context, sau đó trả về một `PolicyDecision`. Các test nên xác minh:

- Permission name đúng được nhận diện.
- User principal được ánh xạ đúng identity và ownership refs.
- Service principal được phân biệt với user.
- Permission không được hỗ trợ bị DENY.
- Nhánh exception hoặc lỗi identity không làm policy vô tình ALLOW.
- Mỗi nhánh policy trả đúng ALLOW, DENY hoặc CONDITIONAL.

Có thể gọi trực tiếp `PermissionPolicy.handle(...)` trong unit test bằng fixture `PolicyQuery` và `PolicyQueryUser` theo type của phiên bản đang cài. Các type và helper nên import từ package permission tương ứng; tránh tự dựng object không đúng schema hoặc mock bỏ qua trường mà policy thực sự đọc.

### 8.2 Kiểm thử conditional permission

Ví dụ policy cho phép đọc entity nếu người dùng thuộc Group owner:

| Principal | Owner của entity | Condition | Kết quả trên resource |
|---|---|---|---|
| Alex thuộc payments-team | payments-team | Owner match | ALLOW |
| Alex thuộc payments-team | customer-team | Owner mismatch | DENY / bị lọc |
| Auditor | Entity được phép audit | Audit scope match | ALLOW |
| Guest | Entity nội bộ hạn chế | Không thỏa condition | DENY / bị lọc |

Test conditional cần đi qua resource permission integration của plugin. Nếu chỉ assert policy trả CONDITIONAL, bạn mới xác minh policy tạo condition; chưa xác minh Catalog hoặc plugin đích thực sự áp dụng condition lên entity.

### 8.3 Kiểm tra resource permission trên dữ liệu thật

Dùng fixture có nhiều entity owner khác nhau và gọi endpoint/plugin permission flow. Xác minh:

- Entity thuộc Group được phép có thể đọc.
- Entity thuộc Group khác không xuất hiện trong kết quả.
- Query filter/pagination không làm lộ entity bị giới hạn.
- Resource không có metadata owner được xử lý theo rule rõ ràng.
- Nếu điều kiện được áp dụng ở backend, gọi API trực tiếp vẫn không thể bỏ qua filter.

Conditional authorization đặc biệt quan trọng với API trả danh sách: test cả từng entity và tập kết quả, vì một response list có thể vô tình chứa resource ngoài phạm vi.

## 9. Integration test: xác minh plugin thực thi permission

Integration test cần đưa request qua đúng các thành phần đang triển khai: auth, permission policy, plugin route và resource resolver.

### 9.1 Những gì cần kiểm tra

1. User credentials hợp lệ được nhận diện đúng.
2. Group membership và ownership refs được resolve như fixture.
3. Permission client/plugin yêu cầu đúng permission.
4. Policy được gọi và decision được áp dụng.
5. Route từ chối request nếu policy trả DENY.
6. Conditional permission được thực thi trên resource.
7. Response không chứa dữ liệu ngoài phạm vi.
8. Log/audit ghi principal, action, resource và kết quả mà không lộ token.

Nếu test harness hỗ trợ dựng backend với mock services, hãy thay auth/identity/permission dependency bằng fixture xác định. Nếu cần xác minh wiring thật, chạy backend test với permission policy và plugin module tương ứng thay vì mock chính permission service đang được kiểm tra.

### 9.2 Kiểm thử API trực tiếp

Không chỉ kiểm tra nút trên giao diện. Gọi trực tiếp API bằng credentials của từng fixture:

- Request có user credentials hợp lệ và được phép.
- Request có user credentials hợp lệ nhưng không có permission.
- Request có service credentials tới endpoint user-only.
- Request không có credentials.
- Request có token sai/hết hạn.
- Request có resource ref khác team hoặc khác namespace.

Một endpoint có thể ẩn nút Update với Developer nhưng nếu backend không kiểm tra quyền, Developer vẫn có thể gửi HTTP request trực tiếp. Đây là lỗi authorization cần được integration test phát hiện.

## 10. Negative testing: các trường hợp phải bị từ chối

Kiểm thử DENY phải là phần bắt buộc của bộ test, không phải vài test bổ sung sau khi ALLOW đã chạy.

### 10.1 Ma trận từ chối

| Trường hợp | Ví dụ | Kết quả mong đợi |
|---|---|---|
| Chưa đăng nhập | Không gửi credentials | 401 hoặc auth challenge theo cấu hình |
| Token sai/hết hạn | Bearer token không hợp lệ | 401 |
| User hợp lệ nhưng thiếu quyền | Developer gọi delete entity | 403 |
| Sai ownership | Payments owner update Customer entity | 403 |
| Sai Group membership | User đã rời Group và identity data đã cập nhật | DENY |
| Principal sai loại | Service gọi route chỉ nhận user | Từ chối |
| Permission không được định nghĩa/hỗ trợ | Request tới action không có policy | DENY |
| Condition không thỏa | Entity thuộc team khác | DENY hoặc không xuất hiện trong kết quả |
| Resource không tồn tại | Update entity ref không có | 404 hoặc kết quả phù hợp với API, không được tạo quyền giả |
| Input giả mạo | Frontend gửi owner/role tùy ý | Bỏ qua hoặc từ chối field không đáng tin |
| Approval thiếu | Owner deploy production không có approval | DENY |
| Policy dependency lỗi | Không lấy được identity/role | Fail closed với tài nguyên cần bảo vệ |

Mã HTTP cụ thể phụ thuộc middleware và API contract. Thông thường `401 Unauthorized` thể hiện thiếu hoặc credentials không hợp lệ; `403 Forbidden` thể hiện caller đã được xác thực nhưng không được phép. Một số API có thể trả `404` để không tiết lộ sự tồn tại của resource. Hãy kiểm tra đúng contract và không coi mọi lỗi đều là `403`.

### 10.2 Fail closed

Khi không thể xác định principal, Group membership, resource owner hoặc condition, policy cho tài nguyên riêng tư nên từ chối theo nguyên tắc fail closed.

Ví dụ tình huống:

- Identity provider tạm thời không trả membership.
- User entity không tồn tại trong Catalog.
- Permission policy không nhận diện permission.
- Resource resolver không lấy được entity.
- Condition evaluation thất bại.
- Dữ liệu owner bị thiếu hoặc sai định dạng.

Không dùng fallback “nếu lỗi thì cho phép” để giữ UI hoạt động. Nếu nghiệp vụ cần quyền truy cập trong lúc upstream lỗi, thiết kế một chế độ degraded có phạm vi hẹp, thời hạn và audit rõ ràng.

## 11. Kiểm thử role thay đổi theo thời gian

Quyền hiệu lực không chỉ phụ thuộc policy code. Nó còn phụ thuộc identity data và thay đổi tổ chức.

Các kịch bản regression:

1. Alex được thêm vào payments-team; xác minh quyền owner bắt đầu có hiệu lực sau khi identity/catalog sync.
2. Alex bị xóa khỏi payments-team; xác minh quyền liên quan bị thu hồi theo thời gian đồng bộ và cache policy.
3. Service chuyển owner từ platform-team sang payments-team; quyền của nhóm cũ và nhóm mới được đánh giá lại.
4. Người dùng đồng thời thuộc developers và auditors; xác định rõ quyền tổng hợp và deny precedence.
5. Admin bị gỡ role; xác minh không còn quyền admin sau khi cache/identity refresh.
6. Group đổi namespace hoặc entity ref; kiểm tra các permission rule đang tham chiếu Group.
7. Service principal được rotate hoặc đổi plugin identity; xác minh allowlist service-to-service không bị mở rộng ngoài ý muốn.

Định nghĩa thời gian chấp nhận được để thu hồi quyền (revocation latency). Nếu Group membership cache hoặc identity sync chạy định kỳ, cần test khoảng thời gian từ lúc thay đổi nguồn đến lúc quyền có hiệu lực mới.

## 12. Phân biệt UI test và security test

| Loại test | Có thể chứng minh | Không thể chứng minh một mình |
|---|---|---|
| UI/component test | Nút/route hiển thị theo permission API | Backend thật từ chối request trái phép |
| Policy unit test | Rule cho input cụ thể trả đúng decision | Plugin route có gọi permission service |
| Permission integration test | Policy, permission client và plugin phối hợp | Mọi hệ thống ngoài đã chuyển quyền đúng |
| API negative test | Backend từ chối request trực tiếp | UI có hiển thị đúng trạng thái |
| End-to-end test | Luồng người dùng qua portal và backend | Mọi tổ hợp role/resource nếu không có ma trận |

UI có thể dùng permission API để ẩn nút hoặc hiển thị thông báo. Đây là cải thiện trải nghiệm; ranh giới bảo mật vẫn là backend endpoint và hệ thống đích.

## 13. Audit và bằng chứng kiểm thử

Một bộ test tốt cần để lại bằng chứng đủ để reviewer hiểu ai được làm gì và vì sao.

Log/audit nên ghi các trường cần thiết:

- Request/correlation ID.
- Principal type và principal ref (nếu có).
- Permission/action được yêu cầu.
- Resource/entity ref hoặc định danh đã được che theo chính sách.
- Decision: ALLOW, DENY hoặc CONDITIONAL.
- Lý do/mã policy phù hợp, không ghi dữ liệu nhạy cảm.
- Thời điểm và plugin/endpoint thực thi.

Không ghi bearer token, cookie, API key hoặc payload chứa secret. Hạn chế PII; chỉ ghi user/entity identifier cần thiết cho audit theo chính sách lưu trữ.

Báo cáo kiểm thử có thể tổng hợp:

| Chỉ số | Ý nghĩa |
|---|---|
| Permission coverage | Tỷ lệ permission quan trọng có test |
| Role/action coverage | Tỷ lệ tổ hợp role–action đã được kiểm thử |
| Negative case coverage | Tỷ lệ trường hợp từ chối đã được xác minh |
| Conditional coverage | Tỷ lệ condition có test thỏa và không thỏa |
| Endpoint enforcement | Tỷ lệ endpoint nhạy cảm có test gọi trực tiếp |
| Revocation coverage | Các kịch bản thu hồi quyền đã được kiểm thử |

Đừng dùng một con số coverage duy nhất để kết luận an toàn. Một permission có 100% dòng code coverage nhưng thiếu test cho owner của team khác vẫn có thể có lỗi phân quyền.

## 14. Bài thực hành: kiểm thử quyền Catalog và deployment

### Bối cảnh

Portal có bốn nhóm người dùng: Developers, Payments Team, Platform Admins và Auditors. Catalog chứa payments-service và customer-portal. Plugin Delivery cung cấp thao tác deploy dev/staging/production.

### Phần A — Chuẩn bị role và tài nguyên

1. Tạo fixture user cho mỗi vai trò và một service principal.
2. Tạo Group membership rõ ràng.
3. Tạo hai Component có owner khác nhau.
4. Tạo resource deployment ở dev, staging và production.
5. Xác định permission/action mà Catalog và Delivery plugin thực sự công bố.
6. Ghi lại policy và điều kiện hiện hành.

### Phần B — Kiểm thử quyền cho phép

1. Developer đọc Catalog entity được phép.
2. Payments Owner cập nhật metadata của payments-service.
3. Auditor đọc dữ liệu trong phạm vi audit.
4. Platform Admin thực hiện thao tác quản trị sandbox có audit.
5. Owner deploy payments-service lên dev nếu policy cho phép.
6. Service principal gọi endpoint nội bộ được cấp scope.

### Phần C — Kiểm thử từ chối

1. Developer thử cập nhật và xóa payments-service.
2. Payments Owner thử cập nhật customer-portal.
3. Auditor thử tạo Scaffolder task hoặc deploy.
4. Service principal thử gọi endpoint user-only.
5. Anonymous gọi API entity nội bộ.
6. Owner thử deploy production khi thiếu approval.
7. Gửi request trực tiếp tới backend dù UI đã ẩn nút.
8. Giả mạo Group/role trong request body và xác minh backend bỏ qua dữ liệu đó.

### Phần D — Kiểm thử thay đổi identity

1. Xóa Alex khỏi payments-team trong fixture.
2. Chạy lại request update payments-service.
3. Xác minh quyền bị thu hồi sau khi identity data được cập nhật.
4. Chuyển owner của Component sang customer-team.
5. Kiểm tra owner cũ và owner mới.
6. Ghi nhận độ trễ đồng bộ/caching nếu có.

### Tiêu chí hoàn thành

- Có ma trận principal–role–action–resource rõ ràng.
- Mỗi permission quan trọng có cả ALLOW và DENY test.
- Conditional decision được kiểm tra trên resource thật.
- Endpoint nhạy cảm được gọi trực tiếp bằng principal không có quyền.
- Service principal không được sử dụng nhầm rule dành cho user.
- Role/group changes có regression tests và thời gian thu hồi quyền được xác định.
- Test evidence có request ID, principal, action, resource và decision.
- Không có token hoặc secret trong fixture/log.

### Câu hỏi tự kiểm tra

1. Vì sao đăng nhập thành công chưa chứng minh request được phép?
2. Role và permission khác nhau như thế nào?
3. Khi nào một permission trả về CONDITIONAL?
4. Vì sao cần test owner của entity khác team?
5. Tại sao UI ẩn nút Delete không đủ để chứng minh backend an toàn?
6. Khác nhau giữa 401 và 403 trong negative test?
7. Vì sao service principal cần ma trận kiểm thử riêng?
8. Khi Group membership thay đổi, vì sao cần test revocation latency?
9. Nếu policy không resolve được resource owner, nên xử lý ra sao?
10. Làm thế nào để kiểm tra condition được áp dụng trên toàn bộ kết quả list?

## 15. Tài liệu tham khảo

- [Backstage — Permission Framework](https://backstage.io/docs/permissions/overview/)
- [Backstage — Permission Concepts](https://backstage.io/docs/permissions/concepts/)
- [Backstage — Writing a Permission Policy](https://backstage.io/docs/permissions/writing-a-policy/)
- [Backstage — Permission Integration](https://backstage.io/docs/permissions/plugin-authors/05-adding-a-new-resource-type/)
- [Backstage — Conditional Permissions](https://backstage.io/docs/permissions/plugin-authors/06-conditional-permissions/)
- [Backstage — Testing Permission Policies](https://backstage.io/docs/permissions/writing-a-policy/)

> **Lưu ý phiên bản:** permission names, policy types, resource rules và test utilities phụ thuộc phiên bản Backstage và plugin đang cài. Các role trong bài là ví dụ thiết kế cho DEVOPS_BACKSTAGE; cần ánh xạ tới Group/RBAC/custom policy thực tế. Bài này tập trung vào thiết kế và kiểm thử quyền hiệu lực; chưa thực hiện vòng Content QA chuyên môn.

