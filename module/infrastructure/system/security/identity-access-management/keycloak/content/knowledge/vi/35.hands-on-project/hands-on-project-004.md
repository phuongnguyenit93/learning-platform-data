# Thiết kế role, group và kiểm tra quyền tối thiểu

Trong một hệ thống dùng Keycloak, đăng nhập thành công không có nghĩa người dùng được thực hiện mọi thao tác. Quyền cần được thiết kế từ nhu cầu nghiệp vụ, phân phối qua role và group, đưa vào token theo phạm vi client, rồi kiểm tra tại nơi dữ liệu được sử dụng.

Bài thực hành này xây dựng mô hình phân quyền cho hệ thống duyệt chi phí. Bạn sẽ tạo role và group, kiểm tra quyền hiệu lực, chạy một bộ kiểm thử chính sách độc lập với framework và chứng minh các trường hợp phải bị từ chối. Nội dung áp dụng cho hệ thống web và API nói chung, không phụ thuộc Java hoặc Spring Security.

## 1. Đề bài và sản phẩm đầu ra

Hệ thống có hai tenant `tenant-a` và `tenant-b`. Nhân viên tạo yêu cầu chi phí và đọc yêu cầu của chính mình. Người duyệt đọc các yêu cầu trong tenant được phân công và duyệt trong hạn mức. Kiểm toán viên xem nhật ký đã được giới hạn dữ liệu. Quyền xuất dữ liệu được cấp riêng khi có nhu cầu.

Các điều kiện bắt buộc:

- Người dùng không đọc dữ liệu tenant khác chỉ vì biết ID đối tượng.
- Người có quyền duyệt không được duyệt yêu cầu của chính mình.
- Quyền đọc không tự kéo theo quyền duyệt hoặc xuất dữ liệu.
- Người dùng không có role nghiệp vụ vẫn có thể xác thực, nhưng không được thao tác nghiệp vụ.
- Thiếu hoặc không hiểu một điều kiện phân quyền phải dẫn tới từ chối.
- Các tài khoản nghiệp vụ không được có quyền quản trị Keycloak.

Sản phẩm cần tạo gồm một bảng hành động và role, cấu trúc group, tài khoản kiểm thử, kết quả đánh giá token và bộ kiểm thử quyền. Không bắt đầu bằng việc tạo một role `admin` rồi thêm ngoại lệ dần về sau.

## 2. Xác định nơi ra quyết định quyền

```mermaid
flowchart LR
    A[Người dùng và group trong Keycloak] --> B[Role hiệu lực]
    B --> C[Role scope và mapper của client]
    C --> D[Access token]
    D --> E[API xác minh token]
    E --> F[Role đúng API]
    G[Dữ liệu tin cậy: tenant, chủ sở hữu, trạng thái, hạn mức] --> H[Chính sách nghiệp vụ]
    F --> H
    H --> I[Cho phép hoặc từ chối]
```

Keycloak quản lý danh tính và phân phối thông tin quyền. API chịu trách nhiệm quyết định quyền đối với tài nguyên cụ thể trong thiết kế của bài. Tạo một role ở Keycloak không tự bảo vệ endpoint; lập trình viên phải nối role đó với chính sách phía API.

Công thức cần hướng tới là:

```text
Được phép thao tác
  = token được xác minh và chấp nhận cho API
    AND danh tính nội bộ còn hoạt động
    AND có quyền nghiệp vụ cần thiết
    AND đúng tenant
    AND thỏa điều kiện của đối tượng và hành động
```

Ở đây role không chứa toàn bộ quyết định. Chẳng hạn, `expense-approve` cho biết người dùng có chức năng duyệt; nó không chứng minh yêu cầu thuộc tenant của người đó hoặc không phải do chính người đó tạo.

## 3. Thiết kế các quyền nhỏ và có ý nghĩa

Tạo realm `permission-lab` và client đại diện API tên `expense-api`. Các tên sau là client role của `expense-api`:

| Role | Hành động được mô tả | Điều kiện bổ sung tại API |
|---|---|---|
| `expense-create` | Tạo yêu cầu chi phí | Chủ sở hữu và tenant do máy chủ xác định |
| `expense-read-own` | Đọc yêu cầu của chính mình | Cùng tenant, đúng `sub` chủ sở hữu |
| `expense-read-tenant` | Đọc yêu cầu trong tenant | Không vượt qua tenant được phân công |
| `expense-approve` | Duyệt một yêu cầu | Cùng tenant, không tự duyệt, đúng trạng thái, trong hạn mức |
| `expense-audit` | Đọc sự kiện kiểm toán | Giới hạn tenant và trường dữ liệu trả về |
| `expense-export` | Xuất dữ liệu được cho phép | Giới hạn tenant, trường dữ liệu và điều kiện xuất |

`expense-audit` không đồng nghĩa được đọc mọi chi tiết yêu cầu chi phí. Endpoint kiểm toán phải có cấu trúc dữ liệu riêng và chỉ trả các trường đã được phép. Tương tự, quyền xuất dữ liệu không tự cho phép đọc mọi nguồn dữ liệu hoặc bỏ qua che dữ liệu nhạy cảm.

### 3.1. Khi nào dùng realm role, client role hoặc composite role?

- Client role phù hợp với quyền gắn với một API, giúp tránh nhầm quyền của các dịch vụ khác nhau.
- Realm role phù hợp khi có một khái niệm xuyên ứng dụng đã được quản trị rõ; nó không mặc nhiên được mọi API hiểu giống nhau.
- Composite role là một tập hợp role, tiện cấp quyền theo chức năng nhưng làm việc kiểm tra quyền hiệu lực phức tạp hơn.

Bài này dùng client role riêng và chưa tạo composite để việc kiểm chứng rõ ràng. Nếu sau này tạo composite `expense-reviewer`, chỉ nên gồm những quyền được phê duyệt, chẳng hạn `expense-read-tenant` và `expense-approve`. Không đưa `expense-export` vào chỉ vì “người duyệt có vẻ cần”.

Thay đổi thành phần composite có thể mở rộng quyền của nhiều người mà không chỉnh từng tài khoản. Vì vậy, việc thêm một role vào composite cũng là một thay đổi phân quyền cần được rà soát.

### 3.2. Không trộn quyền nghiệp vụ với quyền quản trị nền tảng

Không gán các role của client `realm-management` hoặc quyền quản trị ở `master` cho người duyệt chi phí. Role `expense-approve` chỉ có ý nghĩa ở API nghiệp vụ khi API kiểm tra nó. Tên `admin` hay `manager` tự nó không tạo ra hoặc giới hạn bất kỳ đặc quyền nào.

## 4. Thiết kế group theo quyền cần cấp

Tạo cấu trúc sau trong realm:

```text
/expense                        không gán role
  /employees                    create, read-own
  /reviewers                    read-tenant, approve
  /auditors                     audit
  /exporters                    export
```

Trong bảng trên, tên rút gọn lần lượt đại diện cho các client role `expense-*` tương ứng. Khi thao tác trên giao diện phải chọn role của đúng client `expense-api`.

| Group đầy đủ | Role mapping của group |
|---|---|
| `/expense/employees` | `expense-create`, `expense-read-own` |
| `/expense/reviewers` | `expense-read-tenant`, `expense-approve` |
| `/expense/auditors` | `expense-audit` |
| `/expense/exporters` | `expense-export` |

Không gán quyền cho group cha `/expense`. Thành viên group con có thể nhận quyền kế thừa từ group cha; nếu gán `expense-approve` cho cha, tất cả nhóm nghiệp vụ bên dưới có nguy cơ trở thành người duyệt.

### 4.1. Một người có thể ở nhiều group

Người duyệt cũng có thể là nhân viên được phép tạo yêu cầu. Khi ở cả `employees` và `reviewers`, người đó có hợp quyền của hai group. Keycloak không tự hiểu rằng một quyền trong group này phải bị quyền ở group khác phủ định.

Việc cấm tự duyệt là điều kiện động theo tài nguyên, được kiểm tra ở API. Không giải quyết điều kiện này bằng cách giả định người có quyền duyệt sẽ không bao giờ tạo yêu cầu.

### 4.2. Group không tự có thời hạn thành viên

Nếu chỉ cần xuất dữ liệu trong một khoảng thời gian, phải có người phê duyệt, thời điểm thu hồi và cơ chế thực thi việc gỡ thành viên. Tên group `temporary-exporters` hoặc một thuộc tính ghi ngày hết hạn không tự làm quyền biến mất.

### 4.3. Không cấp trực tiếp nếu quy trình đã dùng group

Trong bài, toàn bộ quyền nghiệp vụ đi qua group. Không gán thêm role trực tiếp cho một người để chữa lỗi mà không ghi nhận. Khi gỡ người đó khỏi group, role cấp trực tiếp có thể vẫn tồn tại và làm kết quả kiểm tra gây hiểu nhầm.

Nếu tổ chức cho phép ngoại lệ cấp trực tiếp, phải quản lý ngoại lệ như một nguồn quyền riêng có chủ sở hữu, lý do và thời hạn.

## 5. Tạo tài khoản và dữ liệu kiểm thử

Tạo các người dùng sau trong `permission-lab`; dùng mật khẩu riêng cho từng tài khoản lab:

| Người dùng | Group | Tenant trong dữ liệu tin cậy của API | Mục đích |
|---|---|---|---|
| `alice` | employees | tenant-a | Nhân viên thông thường |
| `bob` | employees | tenant-a | Người sở hữu yêu cầu khác |
| `carol` | employees, reviewers | tenant-a | Người duyệt đồng thời có thể tạo yêu cầu |
| `dave` | reviewers | tenant-b | Kiểm tra cách ly tenant |
| `erin` | auditors | tenant-a | Kiểm toán, không duyệt và không xuất |
| `frank` | Không có group nghiệp vụ | tenant-a | Kiểm tra xác thực thành công nhưng không có quyền |

Lấy `sub` của các người dùng thực khi tích hợp với API. Các giá trị như `sub-alice` trong mã kiểm thử bên dưới chỉ là định danh giả lập cho kiểm thử chính sách.

Tenant và hạn mức duyệt trong bài nằm ở dữ liệu nội bộ do API quản lý, ánh xạ theo `sub`. Không nhận `tenantId`, `approvalLimit` hay `roles` do trình duyệt gửi lên làm nguồn quyền.

Nếu dùng claim token cho tenant trong một hệ thống khác, cần bảo đảm nguồn claim và quyền chỉnh thuộc tính được kiểm soát. Một thuộc tính mà người dùng tự sửa được không thể tự động trở thành căn cứ phân quyền đáng tin.

Dữ liệu yêu cầu giả lập:

| ID | Tenant | Chủ sở hữu | Số tiền, đơn vị nhỏ nhất | Trạng thái |
|---|---|---|---:|---|
| E-101 | tenant-a | alice | 100000 | submitted |
| E-102 | tenant-a | bob | 200000 | submitted |
| E-103 | tenant-a | carol | 300000 | submitted |
| E-104 | tenant-a | bob | 200000 | approved |
| E-201 | tenant-b | dave | 100000 | submitted |

Trong ví dụ, số tiền là số nguyên theo đơn vị nhỏ nhất do ứng dụng quy định. Không dùng số thực biểu diễn tiền nếu chưa có thiết kế xử lý độ chính xác và tiền tệ.

## 6. Cấu hình client scope để giới hạn thông tin quyền

Tạo public client OpenID Connect `expense-web` để đại diện ứng dụng web kiểm thử. Dùng Authorization Code với PKCE `S256`; không truyền client secret vào trình duyệt. Đăng ký redirect URI và web origin chính xác theo ứng dụng dùng để đăng nhập.

Client `expense-api` là nơi định nghĩa client role và audience tài nguyên trong bài. Việc API xác minh JWT không đòi hỏi trình duyệt biết secret của client này.

Trong scope dành riêng của `expense-web`:

1. Tắt `Full Scope Allowed`.
2. Thêm role scope mapping cho đúng sáu client role của `expense-api` đã thiết kế.
3. Kiểm tra client scope `roles` hoặc mapper tương đương đưa client role vào access token.
4. Thêm mapper Audience đưa `expense-api` vào access token; không thêm nó vào ID token chỉ để gọi API.
5. Rà soát các client scope khác đang được gắn để phát hiện phạm vi rộng hơn ngoài dự kiến.

Tên tab và vị trí cấu hình có thể thay đổi theo phiên bản. Cần kiểm tra cấu hình hiệu lực và nội dung token, thay vì chỉ xác nhận đã bật một công tắc có tên đúng.

### 6.1. Role scope không cấp quyền mới cho người dùng

Người dùng có thể mang nhiều quyền trong realm. Client scope giới hạn phần quyền được đưa vào token cho một client. Nó không thay thế việc gán role cho người dùng hoặc group.

```text
Role hiệu lực của alice tại Keycloak:
  expense-create, expense-read-own

Role scope cho phép của expense-web:
  cả sáu role nghiệp vụ

Role nghiệp vụ trong access token của alice:
  expense-create, expense-read-own
```

Việc đưa `expense-approve` vào danh sách role scope không cấp quyền duyệt cho `alice`. Ngược lại, nếu `carol` có quyền duyệt nhưng scope không cho phép đưa quyền đó vào token, API có thể nhận token thiếu quyền và trả `403`.

### 6.2. OAuth scope và role không phải cùng một loại dữ liệu

Chuỗi `scope` có thể chứa `openid`, `profile`, `email` hoặc tên client scope. Nó không tự là danh sách đầy đủ các role nghiệp vụ. API trong bài đọc role từ:

```text
resource_access["expense-api"].roles
```

Không dùng `realm_access.roles` hoặc role của client khác thay thế chỉ vì có chuỗi trùng tên. API phải hiểu đúng namespace của quyền.

### 6.3. Claim mong đợi của người duyệt

Payload minh họa, không phải token để sử dụng trực tiếp:

```json
{
  "iss": "https://identity.example/realms/permission-lab",
  "aud": ["expense-api"],
  "sub": "subject-of-carol",
  "azp": "expense-web",
  "resource_access": {
    "expense-api": {
      "roles": [
        "expense-create",
        "expense-read-own",
        "expense-read-tenant",
        "expense-approve"
      ]
    }
  }
}
```

Không cần đưa toàn bộ đường dẫn group vào token để API dùng mô hình role này. Nếu cấu hình group mapper nhằm hiển thị hoặc phục vụ mục đích khác, cần xem xét dung lượng token và dữ liệu tổ chức bị lộ; group claim không tự động là chính sách truy cập tài nguyên.

## 7. Kiểm tra quyền hiệu lực tại Keycloak

Với từng người dùng, kiểm tra đủ các nguồn sau:

| Nguồn quyền | Câu hỏi cần trả lời |
|---|---|
| Role gán trực tiếp | Có ngoại lệ nào không đi qua group không? |
| Group membership | Có group ngoài thiết kế hoặc group cha cấp quyền không? |
| Composite role | Role con có mở rộng quyền ngoài bảng thiết kế không? |
| Default role | Người dùng mới có tự nhận role nghiệp vụ không? |
| Client scope | Token của client nhận những role nào? |
| Quyền quản trị | Có role nền tảng bị gán nhầm cho tài khoản nghiệp vụ không? |

Dùng chức năng đánh giá client scope của phiên bản đang chạy để chọn `expense-web` và từng người dùng, rồi xem các role hiệu lực và hình dạng token được tạo. Đây là bước kiểm tra mapping; bản xem trước không chứng minh một HTTP request thực đã đi qua xác minh chữ ký ở API.

Kết quả phải phù hợp:

- `alice` và `bob`: create, read-own.
- `carol`: create, read-own, read-tenant, approve.
- `dave`: read-tenant, approve.
- `erin`: audit.
- `frank`: không có client role nghiệp vụ của `expense-api`.

Không yêu cầu token hoàn toàn không có role khác trong mọi claim, vì realm có thể có role phục vụ tài khoản hoặc chức năng khác. Điều phải chứng minh là API chỉ đọc đúng quyền thuộc `expense-api`, và token không vô tình chứa đặc quyền ngoài phạm vi được phép.

## 8. Viết chính sách tài nguyên có thể kiểm thử độc lập

Phần này tạo hai tệp JavaScript chạy bằng Node.js, không cần framework HTTP. Mục đích là kiểm thử chính sách nghiệp vụ một cách rõ ràng. Các principal trong kiểm thử là fixture, không phải bằng chứng đã xác minh JWT.

Tạo `policy.mjs`:

```javascript
const CLIENT = 'expense-api';

// Hàm này chỉ nhận claim sau khi middleware đã xác minh access token.
// record lấy từ kho danh tính nội bộ theo sub, không lấy từ request body.
export function principalFromVerifiedClaims(claims, record) {
  if (!record || record.active !== true || !claims.sub || !record.tenantId) {
    return null;
  }

  const raw = claims.resource_access?.[CLIENT]?.roles;
  const roles = Array.isArray(raw)
    ? raw.filter(role => typeof role === 'string')
    : [];

  return {
    subject: claims.sub,
    tenantId: record.tenantId,
    active: true,
    approvalLimitMinor: record.approvalLimitMinor ?? 0,
    roles: new Set(roles)
  };
}

export function can(principal, action, target) {
  if (!principal || principal.active !== true ||
      !principal.subject || !principal.tenantId ||
      !(principal.roles instanceof Set)) {
    return false;
  }

  // Cả tài nguyên đơn lẻ và collection đều phải có tenant đích tin cậy.
  if (!target || target.tenantId !== principal.tenantId) {
    return false;
  }

  const has = role => principal.roles.has(role);

  switch (action) {
    case 'create':
      return has('expense-create');

    case 'read':
      return has('expense-read-tenant') ||
        (has('expense-read-own') &&
         target.ownerSubject === principal.subject);

    case 'approve':
      return has('expense-approve') &&
        typeof target.ownerSubject === 'string' &&
        target.ownerSubject.length > 0 &&
        target.ownerSubject !== principal.subject &&
        target.status === 'submitted' &&
        Number.isSafeInteger(target.amountMinor) &&
        target.amountMinor >= 0 &&
        Number.isSafeInteger(principal.approvalLimitMinor) &&
        principal.approvalLimitMinor >= 0 &&
        target.amountMinor <= principal.approvalLimitMinor;

    case 'audit':
      return has('expense-audit');

    case 'export':
      return has('expense-export');

    default:
      return false;
  }
}
```

Các giới hạn cần hiểu trước khi tích hợp:

- `principalFromVerifiedClaims` không xác minh chữ ký. Không truyền dữ liệu từ thao tác decode JWT chưa xác minh vào hàm này.
- `record` phải được tra bằng đúng `sub` đã xác minh trong miền issuer được API tin cậy. Với nhiều issuer, khóa danh tính cần bao gồm cả issuer để tránh trùng `sub` giữa các miền.
- `target` phải lấy từ cơ sở dữ liệu hoặc do máy chủ xây dựng, không tin giá trị tenant hay chủ sở hữu do người gọi tự khai.
- Quyền `audit` và `export` chỉ cho phép hành động trên collection trong tenant; việc giới hạn trường dữ liệu và nội dung xuất vẫn phải thực hiện ở lớp truy vấn và biểu diễn dữ liệu.
- Phê duyệt còn cần được thực hiện nguyên tử với kiểm tra trạng thái để tránh hai request cùng duyệt trên dữ liệu cũ.

Quyết định được mặc định từ chối. Một action mới chưa có trong switch không được phép chỉ vì người dùng có nhiều role.

## 9. Chạy bộ kiểm thử chính sách

Tạo `policy.test.mjs` trong cùng thư mục:

```javascript
import assert from 'node:assert/strict';
import { can, principalFromVerifiedClaims } from './policy.mjs';

function makePrincipal(subject, tenantId, roles, limit = 0) {
  return principalFromVerifiedClaims({
    sub: subject,
    resource_access: { 'expense-api': { roles } }
  }, {
    active: true,
    tenantId,
    approvalLimitMinor: limit
  });
}

const alice = makePrincipal('sub-alice', 'tenant-a', [
  'expense-create', 'expense-read-own'
]);
const carol = makePrincipal('sub-carol', 'tenant-a', [
  'expense-create', 'expense-read-own',
  'expense-read-tenant', 'expense-approve'
], 500000);
const dave = makePrincipal('sub-dave', 'tenant-b', [
  'expense-read-tenant', 'expense-approve'
], 500000);
const erin = makePrincipal('sub-erin', 'tenant-a', ['expense-audit']);
const frank = makePrincipal('sub-frank', 'tenant-a', []);

const own = {
  id: 'E-101', tenantId: 'tenant-a', ownerSubject: 'sub-alice',
  amountMinor: 100000, status: 'submitted'
};
const colleague = {
  id: 'E-102', tenantId: 'tenant-a', ownerSubject: 'sub-bob',
  amountMinor: 200000, status: 'submitted'
};
const reviewerOwn = {
  id: 'E-103', tenantId: 'tenant-a', ownerSubject: 'sub-carol',
  amountMinor: 300000, status: 'submitted'
};
const otherTenant = {
  id: 'E-201', tenantId: 'tenant-b', ownerSubject: 'sub-dave',
  amountMinor: 100000, status: 'submitted'
};

const cases = [
  ['employee creates in own tenant', alice, 'create', { tenantId: 'tenant-a' }, true],
  ['employee reads own record', alice, 'read', own, true],
  ['employee cannot read colleague', alice, 'read', colleague, false],
  ['employee cannot approve', alice, 'approve', colleague, false],
  ['reviewer reads same tenant', carol, 'read', colleague, true],
  ['reviewer approves colleague', carol, 'approve', colleague, true],
  ['reviewer cannot approve own', carol, 'approve', reviewerOwn, false],
  ['reviewer cannot cross tenant', carol, 'read', otherTenant, false],
  ['other reviewer cannot cross tenant', dave, 'approve', colleague, false],
  ['reviewer cannot exceed limit', carol, 'approve', { ...colleague, amountMinor: 600000 }, false],
  ['reviewer cannot approve twice', carol, 'approve', { ...colleague, status: 'approved' }, false],
  ['reviewer cannot approve missing owner', carol, 'approve', { ...colleague, ownerSubject: undefined }, false],
  ['auditor reads audit collection', erin, 'audit', { tenantId: 'tenant-a' }, true],
  ['auditor cannot read business record', erin, 'read', colleague, false],
  ['auditor cannot export', erin, 'export', { tenantId: 'tenant-a' }, false],
  ['authenticated user without roles denied', frank, 'read', own, false],
  ['missing principal denied', null, 'read', own, false],
  ['disabled principal denied', { ...carol, active: false }, 'read', colleague, false],
  ['unknown action denied', carol, 'delete', colleague, false],
  ['missing target denied', carol, 'read', null, false]
];

for (const [name, principal, action, target, expected] of cases) {
  assert.equal(can(principal, action, target), expected, name);
}

// Một role trùng tên ở client khác không được chấp nhận.
const wrongNamespace = principalFromVerifiedClaims({
  sub: 'sub-frank',
  resource_access: {
    'other-api': { roles: ['expense-read-tenant', 'expense-approve'] }
  },
  realm_access: { roles: ['expense-read-tenant'] }
}, { active: true, tenantId: 'tenant-a' });
assert.equal(can(wrongNamespace, 'read', colleague), false);

// Có role nhưng thiếu danh tính nội bộ cũng phải bị từ chối.
assert.equal(principalFromVerifiedClaims({ sub: 'sub-frank' }, null), null);

console.log(`PASS: ${cases.length + 2} policy checks`);
```

Chạy:

```powershell
node policy.test.mjs
```

Nếu chạy đúng với mã trên, kết quả kỳ vọng là:

```text
PASS: 22 policy checks
```

Bộ kiểm thử này chứng minh hành vi của hàm chính sách với các fixture đã nêu. Nó không kiểm tra luồng đăng nhập, mapping thật trong Keycloak, xác minh JWT, endpoint HTTP hay kiểm soát truy vấn database. Các lớp đó cần kiểm tra riêng khi tích hợp.

Một bài kiểm tra quyền tối thiểu phải có cả kết quả được phép và bị từ chối. Nếu chỉ thử `carol` duyệt thành công, bạn chưa chứng minh được cách ly tenant, cấm tự duyệt hoặc giới hạn xuất dữ liệu.

## 10. Nối chính sách vào API thật

Thứ tự xử lý một request cần rõ ràng:

```text
1. Đọc bearer token.
2. Xác minh chữ ký bằng khóa tin cậy của realm.
3. Kiểm tra thuật toán cho phép, issuer, audience và thời gian hiệu lực.
4. Tra danh tính nội bộ theo issuer và sub đã xác minh.
5. Tải tài nguyên qua truy vấn có giới hạn tenant thích hợp.
6. Gọi chính sách với principal và tài nguyên từ nguồn tin cậy.
7. Chỉ thực hiện thay đổi nếu được phép.
8. Ghi sự kiện cho phép hoặc từ chối với thông tin đủ điều tra.
```

API phải kiểm tra audience `expense-api` và không dùng ID token của `expense-web` làm bearer token. Role đúng không bù được cho token sai issuer hoặc audience.

Với yêu cầu tạo mới, API lấy tenant và chủ sở hữu từ principal. Nếu body chứa `ownerSubject` hoặc `tenantId`, phải bỏ qua hoặc từ chối theo hợp đồng API; không để người gọi tạo yêu cầu dưới danh tính người khác.

Với danh sách, áp dụng điều kiện ngay ở truy vấn. Ví dụ, người chỉ có `expense-read-own` phải nhận truy vấn bị giới hạn bởi cả tenant và chủ sở hữu, thay vì tải mọi dòng rồi kỳ vọng giao diện tự lọc.

Với duyệt, kiểm tra và cập nhật phải giữ được tính nhất quán. Một cách triển khai là cập nhật có điều kiện theo trạng thái `submitted`, tenant và phiên bản bản ghi trong cùng giao dịch. Nếu điều kiện không còn đúng, trả kết quả xung đột phù hợp; không vẫn ghi trạng thái `approved` dựa trên lần kiểm tra đã cũ.

### 10.1. Phân biệt phản hồi HTTP

| Tình huống | Phản hồi thường dùng |
|---|---|
| Không có token hoặc token không hợp lệ | 401 |
| Token hợp lệ nhưng không có quyền | 403 |
| Đối tượng ngoài phạm vi hoặc không tồn tại | Có thể dùng 404 theo chính sách chống lộ sự tồn tại |
| Trạng thái nghiệp vụ đã thay đổi trong lúc thao tác | 409 hoặc mã theo hợp đồng ứng dụng |

Chính sách đối với `403` và `404` phải nhất quán, đồng thời vẫn có log nội bộ đủ để phân biệt nguyên nhân. Không trả chi tiết dữ liệu tenant khác chỉ để giải thích vì sao request bị từ chối.

## 11. Kiểm tra thay đổi và thu hồi quyền

Thực hiện các thí nghiệm sau trên môi trường lab, mỗi lần ghi lại trạng thái trước và sau:

| Thay đổi | Kết quả cần quan sát |
|---|---|
| Gỡ carol khỏi reviewers | Token mới không còn read-tenant và approve |
| Chỉ xóa nút duyệt trên web | Không tạo ra bảo vệ nếu API chưa kiểm tra; phải kiểm tra trực tiếp API |
| Thêm role trực tiếp rồi gỡ group | Quyền trực tiếp có thể vẫn còn; phát hiện nguồn quyền dư thừa |
| Gán approve lên group cha expense | Các thành viên kế thừa có thể nhận quyền ngoài thiết kế |
| Thêm export vào composite được dùng rộng | Các thành viên có thể nhận quyền xuất mà không đổi tài khoản |
| Thêm người dùng vào exporters rồi gỡ | Token mới phản ánh thu hồi; kiểm tra cả quyền trực tiếp còn sót |
| Người dùng có role cùng tên ở other-api | Không được cấp quyền ở expense-api |

Sau mỗi thay đổi mapping, lấy access token mới hoặc dùng đánh giá mapping mới. JWT đã phát hành không tự thay nội dung khi group membership thay đổi. Một token cũ có thể tiếp tục mang role đã thu hồi cho đến khi hết hạn theo cách API xác minh và chính sách thu hồi thực tế.

Đăng xuất hoặc vô hiệu hóa người dùng tại Keycloak không bảo đảm mọi access token được kiểm tra chữ ký cục bộ bị từ chối tức thời. Trong mẫu chính sách, cờ `active` từ kho nội bộ cho phép API bổ sung kiểm tra trạng thái của chính nó, nhưng hiệu quả tức thời còn phụ thuộc cách tải hoặc cache bản ghi đó. Không được tuyên bố đã thu hồi tức thời nếu còn dùng dữ liệu cache cũ.

Cần xác định cửa sổ quyền còn hiệu lực chấp nhận được, thời gian sống token, cách kiểm tra trạng thái và cách xử lý phiên ở ứng dụng. Đây là phần của thiết kế quyền tối thiểu theo thời gian, không chỉ theo danh sách role.

## 12. Phân tách nhiệm vụ và phát hiện cấu hình xung đột

Role và group thường mang tính cộng dồn. Không có quy tắc tự động rằng `auditor` sẽ phủ định `reviewer`. Nếu tổ chức cấm một người vừa kiểm toán vừa duyệt, cần ngăn cấp đồng thời bằng quy trình provisioning, kiểm soát thay đổi hoặc chính sách riêng đã được thiết kế.

Việc phát hiện xung đột phải xem quyền hiệu lực đầy đủ, không chỉ token bị lọc theo một client scope. Một scope có thể làm role kiểm toán không xuất hiện trong token mà không xóa quyền đó khỏi danh tính ở Keycloak.

Có hai loại phân tách cần phân biệt:

- Phân tách tĩnh: cấm một người giữ đồng thời hai nhóm quyền trong cùng phạm vi.
- Phân tách động: người có thể giữ nhiều quyền nhưng không được thực hiện hai vai trò trên cùng giao dịch, như tự tạo rồi tự duyệt.

Bài thực hành thể hiện loại động bằng điều kiện `ownerSubject !== principal.subject`. Nếu có bước duyệt nhiều cấp, cần lưu người đã tạo và từng người đã duyệt trong dữ liệu giao dịch; một role `senior-approver` không tự thực thi sự độc lập giữa các bước.

## 13. Rà soát và bằng chứng hoàn thành

Lập một bảng kết quả thay vì chỉ chụp màn hình danh sách role:

| Bằng chứng | Nội dung tối thiểu |
|---|---|
| Thiết kế quyền | Role nào tương ứng với hành động nào, điều kiện nào nằm tại API |
| Mapping group | Group cha và con, role gán trực tiếp, quy tắc thành viên |
| Quyền người dùng | Quyền hiệu lực của từng tài khoản mẫu và nguồn tạo ra quyền |
| Token | Issuer, audience và hình dạng role đã lọc thông tin nhạy cảm |
| Kiểm thử chính sách | Ca cho phép, ca bị từ chối và kết quả chạy thực |
| Kiểm thử tích hợp | API thật từ chối token sai và hành động vượt quyền |
| Thu hồi | Quyền mới sau khi gỡ mapping và cách xử lý token cũ |

Các tiêu chí chấp nhận cuối cùng:

1. Không có tài khoản nghiệp vụ nào nhận quyền quản trị Keycloak ngoài thiết kế.
2. Người không có role không được tự nhận quyền mặc định.
3. Quyền từ client khác không được chấp nhận do trùng tên.
4. Người duyệt không vượt tenant, không tự duyệt và không vượt hạn mức.
5. Kiểm toán và xuất dữ liệu là các quyền riêng, không bị gộp ngầm vào vai trò quản lý.
6. Group cha, composite, default role và quyền cấp trực tiếp đều được rà soát.
7. Hành vi sau thu hồi đã được mô tả đúng với vòng đời token và cache.

Quyền tối thiểu được chứng minh bằng việc một người làm được đúng việc cần làm và bị chặn ở các ranh giới còn lại. Role và group là dữ liệu đầu vào cho quyết định đó; việc bảo vệ tài nguyên cụ thể vẫn phải được thực thi và kiểm thử ở API.