# Permission theo operation: kiểm soát từng thao tác nghiệp vụ được phép thực hiện

Một người dùng đã đăng nhập có thể được **xem** một hóa đơn nhưng không được **duyệt**, **hủy**, **xuất** hoặc **hoàn tiền** cho hóa đơn đó. Nếu ứng dụng chỉ có permission chung `invoice:access`, người được xem có thể vô tình nhận cả những thao tác rủi ro cao. **Permission theo operation** tổ chức quyền theo từng thao tác có ý nghĩa nghiệp vụ để hệ thống phân biệt chính xác người dùng **được làm gì** với tài nguyên **nào**, trong **điều kiện nào**.

Ví dụ, `invoice:read`, `invoice:approve` và `invoice:refund` là ba operation khác nhau. Người có `invoice:read` không tự có hai permission còn lại; người có `invoice:approve` cũng chỉ được duyệt hóa đơn thỏa chính sách, như đúng tenant, đang chờ duyệt và không do chính họ tạo.

Bài **Permission theo operation** thuộc chương **Permission model** của module `SECURITY_AUTHORIZATION_FUNDAMENTALS`. Bài vận dụng mô hình **subject – action – resource – context**, phân biệt xác thực với quyết định phân quyền; kết hợp RBAC, ABAC, quyền đối tượng và tenant, thực thi ở server, quản lý policy, audit và kiểm thử lỗi truy cập.

> **Thuật ngữ:** Trong bài này, *operation* là một thao tác nghiệp vụ hoặc một hành vi được bảo vệ tại ranh giới ứng dụng, thường được ánh xạ thành một **action** trong yêu cầu authorization. Một hệ thống có thể gọi cùng khái niệm là *action*, *capability* hoặc *permission verb*. Không có cú pháp tên operation bắt buộc chung cho tất cả sản phẩm; cần định nghĩa hợp đồng rõ ràng ngay trong hệ thống đang xây dựng.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **operation**, **permission**, **role**, **endpoint** và quyết định **authorization**.
2. Phân rã nghiệp vụ thành các operation đủ chi tiết, theo nguyên tắc **least privilege**, tránh dùng một quyền quá rộng.
3. Ánh xạ route, GraphQL resolver, command, background job và thao tác hàng loạt tới operation cụ thể tại **server**.
4. Kiểm tra permission operation kết hợp với **role**, **tenant**, **quyền trên bản ghi**, **trạng thái tài nguyên** và **context**.
5. Triển khai ví dụ TypeScript và kiểm thử các tình huống vượt quyền, IDOR/BOLA, mass assignment, hành động mới, workflow và cache quyền lỗi thời.

## 2. Operation là gì? Tại sao không chỉ dùng `read/write`?

Operation mô tả **ý định của hành động** mà chủ thể muốn thực hiện đối với tài nguyên. Ví dụ trong phần mềm hóa đơn:

| Operation | Mục đích | Rủi ro đặc trưng |
| --- | --- | --- |
| `invoice:read` | Xem thông tin hóa đơn được phép | Lộ thông tin thương mại |
| `invoice:update-draft` | Sửa hóa đơn chưa phát hành | Sửa số tiền hoặc dữ liệu khách hàng |
| `invoice:submit` | Chuyển hóa đơn sang trạng thái chờ duyệt | Khởi động quy trình nghiệp vụ |
| `invoice:approve` | Phê duyệt hóa đơn | Tác động đến chi phí và nghĩa vụ thanh toán |
| `invoice:reject` | Từ chối hóa đơn đang chờ duyệt | Làm gián đoạn quy trình |
| `invoice:export` | Tạo bản xuất/tải dữ liệu | Tạo bản sao dễ phát tán |
| `invoice:refund` | Hoàn tiền cho khoản đã thanh toán | Rủi ro tài chính cao |
| `invoice:delete` | Xóa theo chính sách lưu trữ | Mất dữ liệu hoặc bằng chứng |

Nếu gom tất cả thành `invoice:write`, một nhân viên chỉ cần cập nhật bản nháp có thể được thực hiện cả `approve`, `refund` hoặc `delete`. Một permission cụ thể giúp **cấp quyền đúng nhiệm vụ**, **kiểm toán chính xác** và **áp điều kiện riêng** cho thao tác nhạy cảm.

### 2.1. Operation khác HTTP method

HTTP method mô tả cách sử dụng giao thức, **không phải quyết định quyền nghiệp vụ**:

| HTTP endpoint | Operation nghiệp vụ | Tại sao khác HTTP method? |
| --- | --- | --- |
| `GET /invoices/:id` | `invoice:read` | Đọc bản ghi cụ thể |
| `POST /invoices/search` | `invoice:search` | Dùng POST nhưng là truy vấn dữ liệu |
| `PATCH /invoices/:id/draft` | `invoice:update-draft` | Chỉ cho phép sửa bản nháp và các trường nhất định |
| `POST /invoices/:id/approve` | `invoice:approve` | POST diễn tả quyết định nghiệp vụ |
| `POST /invoices/:id/refund` | `invoice:refund` | Cũng POST nhưng có rủi ro và policy khác |
| `GET /exports/:id/download` | `invoice:export-download` | GET có thể đưa dữ liệu nhạy cảm ra ngoài hệ thống |

Không suy diễn `GET = luôn an toàn`, `POST = write` hay `PATCH = được làm mọi thay đổi`. Một HTTP endpoint cũng có thể thực hiện nhiều hành vi bên trong; cần nhận diện và bảo vệ **tất cả side effect** có tác động đến quyền hoặc dữ liệu.

### 2.2. Operation khác permission và role

- **Operation/action**: hành vi cụ thể, ví dụ `invoice:approve`.
- **Permission/grant**: khả năng thực hiện operation được cấp cho một subject hoặc role trong phạm vi xác định.
- **Role**: tập các permission thường dùng cho một chức năng công việc, ví dụ `approver` chứa `invoice:read` và `invoice:approve`.
- **Authorization decision**: kết luận `ALLOW` hoặc `DENY` cho **một yêu cầu cụ thể** dựa trên subject, operation, resource, context và policy.

Trong RBAC, role gắn permission, người dùng được gán role. Với ABAC, những thuộc tính như `invoice.createdBy`, `invoice.status` và thời gian xác thực MFA tiếp tục giới hạn việc dùng permission đó.

```mermaid
flowchart LR
    A[User Lan trong tenant T1] --> B[Role approver]
    B --> C[Permission invoice:read]
    B --> D[Permission invoice:approve]
    E[API approve] --> F[Operation invoice:approve]
    D --> G[PDP kiểm tra quyền và policy]
    F --> G
    H[Resource INV-42: tenant, creator, status] --> G
    I[Context: tài khoản, MFA, thời gian] --> G
    G --> J{ALLOW / DENY}
```

**Role chứa permission chỉ cho biết hành động có thể được xem xét; không tự chứng minh người dùng được làm hành động trên mọi bản ghi.**

## 3. Thiết kế danh mục operation đủ rõ

### 3.1. Dùng namespace theo tài nguyên và ý nghĩa nghiệp vụ

Một cách đặt tên nhất quán là `<resource>:<operation>`: `document:read`, `document:update`, `invoice:approve`, `member:invite`, `role:assign`. Với tên có dấu hai chấm, hãy định nghĩa rõ liệu `invoice:approve` là duyệt một bản ghi, duyệt hàng loạt hay chỉ khởi tạo yêu cầu duyệt.

Các nguyên tắc khi thiết kế:

1. **Một operation có ý nghĩa rõ:** người triển khai hiểu hành động nào được phép và hành động nào không thuộc phạm vi.
2. **Tách thao tác khác rủi ro:** `read` không kéo theo `export`, `edit` không kéo theo `publish`, `invite` không kéo theo `grant-admin`.
3. **Ổn định tên và ngữ nghĩa:** thay đổi ý nghĩa của operation đang được cấp rộng rãi cần review/migration như thay đổi policy.
4. **Từ chối action không được khai báo:** nếu xuất hiện `invoice:refund`, không tự cấp qua wildcard `invoice:*` cho role vốn chỉ cần duyệt.
5. **Mô tả phạm vi resource:** permission `invoice:approve` có thể áp lên hóa đơn của một tenant, một dự án hoặc một loại hóa đơn; phần phạm vi phải được biểu diễn/đánh giá rõ.

### 3.2. Ma trận role–operation minh họa

Giả sử ứng dụng xây dựng các role tối giản sau:

| Role | `read` | `update-draft` | `submit` | `approve` | `export` | `refund` |
| --- | --- | --- | --- | --- | --- | --- |
| `viewer` | Có | — | — | — | — | — |
| `author` | Có | Có | Có | — | — | — |
| `approver` | Có | — | — | Có | — | — |
| `reporter` | Có | — | — | — | Có | — |
| `refund_operator` | Có | — | — | — | — | Có |

Bảng trên **chỉ mô tả grant nền**; người được gán `approver` vẫn không được duyệt hóa đơn của chính mình nếu chính sách quy định phân tách nhiệm vụ (*separation of duties*). Người có `reporter` vẫn không được xuất hóa đơn thuộc tenant khác hoặc dữ liệu phân loại `restricted` nếu policy cấm.

### 3.3. Granularity: quá thô và quá vụn đều có giá

**Quá thô:** một quyền `invoice:manage` áp cho mọi thao tác khiến người chỉ cần sửa bản nháp có thể hoàn tiền. **Quá vụn:** định nghĩa hàng trăm permission gắn từng nút UI hoặc từng trường không có ý nghĩa nghiệp vụ khiến role khó quản lý và dễ bỏ sót điều kiện.

Một điểm cân bằng hợp lý là operation đại diện cho **một năng lực nghiệp vụ đáng cấp/thu hồi độc lập**. Ràng buộc riêng của tài liệu/hóa đơn (owner, dự án, trạng thái, tenant, loại dữ liệu) nên thuộc **policy ABAC hoặc ACL** thay vì tạo role `approver_INV_42` cho từng bản ghi. Khi thực sự cần cấp quyền cho đúng một bản ghi, có thể dùng **object-level grant** có phạm vi và thời hạn rõ ràng.

## 4. Permission theo operation trong mô hình subject–action–resource–context

Để quyết định một thao tác, server cần đánh giá đầy đủ:

```text
authorize(subject, operation, resource, context) -> ALLOW | DENY

ALLOW chỉ khi:
    principal đã được xác thực và còn hiệu lực
    AND role/grant cho phép operation trong tenant của resource
    AND chủ thể có quyền trên đối tượng cụ thể
    AND trạng thái/thuộc tính của resource phù hợp operation
    AND các điều kiện ngữ cảnh bắt buộc đều đạt
```

### 4.1. Tenant là một phần của phạm vi, không phải một cờ ở client

Lan là `approver` trong `T1` và `viewer` trong `T2`. Lan không thể dùng quyền `invoice:approve` của `T1` để duyệt hóa đơn `T2`, kể cả URL trỏ chính xác ID hóa đơn. `tenantId` trong URL chỉ xác định **mục tiêu yêu cầu**; membership và tenant thực tế của tài nguyên phải được server xác minh.

### 4.2. Object-level authorization ngăn IDOR/BOLA

Một role có `document:update` không có nghĩa được sửa mọi `documentId`. Nếu chính sách chỉ cho chủ sở hữu sửa bản nháp, cần so sánh `resource.ownerId` với subject đã xác thực và kiểm tra trạng thái `draft`/`locked`. Không lấy `ownerId` do client gửi trong body làm sự thật.

### 4.3. Context và trạng thái có thể thay đổi quyết định

Cùng operation `invoice:approve`, cùng người duyệt, cùng bản ghi nhưng kết quả có thể khác theo thời điểm: hóa đơn chuyển từ `pending` sang `paid`; role bị thu hồi; hoặc phiên không còn đáp ứng yêu cầu xác thực tăng cường. Permission operation không thay thế việc kiểm tra trạng thái **ngay khi thực thi**.

| Subject / operation / resource | Context và điều kiện | Kết quả |
| --- | --- | --- |
| Lan là `approver` ở `T1`, duyệt `INV-42` của Bình ở `T1` | Hóa đơn `pending`, không bị khóa | **ALLOW** |
| Lan là `approver` ở `T1`, duyệt hóa đơn mình tạo | Vi phạm SoD | **DENY** |
| Lan là `approver` ở `T1`, duyệt `INV-42` của `T2` | Không có quyền approve tại `T2` | **DENY** |
| Lan là `approver` ở `T1`, duyệt hóa đơn `paid` | Sai trạng thái nghiệp vụ | **DENY** |
| Lan có `invoice:read`, yêu cầu `invoice:refund` | Thiếu permission operation nhạy cảm | **DENY** |
| Lan là `reporter`, export hóa đơn `restricted` | Chính sách phân loại dữ liệu cấm | **DENY** |

## 5. Ánh xạ operation ở điểm thực thi PEP

**Policy Enforcement Point (PEP)** ở API server, GraphQL resolver, message handler hoặc background worker phải xác định **operation cố định theo nghiệp vụ**, sau đó hỏi **Policy Decision Point (PDP)**. **Policy Information Point (PIP)** cung cấp role, membership, thuộc tính tài nguyên/ngữ cảnh; **Policy Administration Point (PAP)** quản lý bản policy có hiệu lực.

```mermaid
flowchart TD
    A[Client request] --> B[Authentication middleware]
    B --> C[PEP xác định operation từ endpoint/command]
    C --> D[PIP tải subject, tenant, resource, context]
    D --> E[PDP đánh giá policy RBAC + ABAC + object]
    F[PAP phát hành policy] --> E
    E --> G{Có ALLOW hợp lệ?}
    G -->|Không / lỗi| H[PEP chặn và audit]
    G -->|Có| I[PEP thực thi operation với phạm vi được cấp]
    I --> J[Audit và kiểm soát trạng thái]
```

### 5.1. Ánh xạ endpoint rõ ràng, không nhận operation từ request body

| Điểm gọi | Operation cần kiểm tra | Lưu ý |
| --- | --- | --- |
| `GET /invoices/:id` | `invoice:read` | Kiểm tra quyền trên từng hóa đơn |
| `PATCH /invoices/:id/draft` | `invoice:update-draft` | Chặn sửa các trường nhạy cảm ngoài allowlist |
| `POST /invoices/:id/submit` | `invoice:submit` | Kiểm tra chuyển trạng thái hợp lệ |
| `POST /invoices/:id/approve` | `invoice:approve` | SoD, đúng tenant, chỉ `pending` |
| `POST /invoices/:id/refund` | `invoice:refund` | Permission riêng, có thể yêu cầu MFA/phê duyệt bổ sung |
| `POST /invoices/export` | `invoice:export` | Kiểm tra tập hóa đơn xuất, không chỉ một boolean toàn tenant |
| `GET /exports/:id/download` | `invoice:export-download` | Quyền trên artifact, hiệu lực link/cache, quyền tải còn hợp lệ |

Nếu client gửi `{"operation":"invoice:read"}` đến endpoint `/approve`, server vẫn phải dùng **`invoice:approve`**. Cho phép client chọn operation ít nhạy cảm để vượt kiểm tra là lỗi ánh xạ nghiêm trọng.

### 5.2. Cùng operation có nhiều đường truy cập

Một hành vi có thể xuất hiện qua REST API, GraphQL mutation, giao diện quản trị và worker nội bộ. Nếu một đường sử dụng `invoice:approve` còn đường khác gọi thẳng repository mà không kiểm tra, user có thể vượt quyền. Hãy kiểm kê **mọi entry point** và dùng policy nhất quán, không coi request từ “mạng nội bộ” là bằng chứng đủ quyền.

### 5.3. Operation không tương đương quyền sửa mọi trường

`invoice:update-draft` có thể cho sửa `description` và `dueDate` nhưng không cho sửa `tenantId`, `createdBy`, `approvedBy`, `paidAt` hoặc `totalAmount` trong một số giai đoạn. Cần:

- **Allowlist trường** ứng dụng chấp nhận trong operation cụ thể.
- **Kiểm tra theo trường** nếu các field có yêu cầu khác nhau, ví dụ sửa `bankAccount` đòi quyền riêng.
- **Kiểm tra trạng thái chuyển đổi**, không nhận `status=paid` từ PATCH thông thường.
- **Ràng buộc database** và logic transactional nếu một field thay đổi làm đổi tính hợp lệ của policy.

Điều này ngăn **mass assignment**: một client gọi operation được phép nhưng thêm các trường ngoài quyền vào body để sửa dữ liệu nhạy cảm.

## 6. Thiết kế dữ liệu: catalog operation, role và grant

Ví dụ mô hình quan hệ (SQL minh họa):

```sql
CREATE TABLE operations (
  code VARCHAR(128) PRIMARY KEY,      -- invoice:approve, invoice:read...
  resource_type VARCHAR(64) NOT NULL, -- invoice
  description VARCHAR(255) NOT NULL
);

CREATE TABLE roles (
  id BIGINT PRIMARY KEY,
  code VARCHAR(64) NOT NULL UNIQUE
);

CREATE TABLE role_operations (
  role_id BIGINT NOT NULL REFERENCES roles(id),
  operation_code VARCHAR(128) NOT NULL REFERENCES operations(code),
  PRIMARY KEY (role_id, operation_code)
);

CREATE TABLE tenant_memberships (
  user_id VARCHAR(64) NOT NULL,
  tenant_id VARCHAR(64) NOT NULL,
  active BOOLEAN NOT NULL,
  PRIMARY KEY (user_id, tenant_id)
);

CREATE TABLE user_role_assignments (
  user_id VARCHAR(64) NOT NULL,
  tenant_id VARCHAR(64) NOT NULL,
  role_id BIGINT NOT NULL REFERENCES roles(id),
  active BOOLEAN NOT NULL,
  expires_at TIMESTAMP NULL,
  PRIMARY KEY (user_id, tenant_id, role_id),
  FOREIGN KEY (user_id, tenant_id)
    REFERENCES tenant_memberships(user_id, tenant_id)
);
```

Ở đây `role_operations` là quan hệ **role → permission theo operation**; còn `user_role_assignments` là quan hệ **user → role theo tenant**. Không nên dùng một role toàn cục để suy ra quyền trên tất cả tenant. Nếu role định nghĩa riêng theo tenant, schema cần thêm `tenant_id` cho role cùng khóa ngoại tương ứng, bảo đảm tenant này không sửa quyền của tenant khác.

Truy vấn cấp quyền nền có thể như sau:

```sql
SELECT EXISTS (
  SELECT 1
  FROM tenant_memberships AS tm
  JOIN user_role_assignments AS ura
    ON ura.user_id = tm.user_id AND ura.tenant_id = tm.tenant_id
  JOIN role_operations AS ro ON ro.role_id = ura.role_id
  WHERE tm.user_id = :authenticated_user_id
    AND tm.tenant_id = :resource_tenant_id
    AND tm.active = TRUE
    AND ura.active = TRUE
    AND (ura.expires_at IS NULL OR ura.expires_at > CURRENT_TIMESTAMP)
    AND ro.operation_code = :server_operation
) AS has_operation_permission;
```

Đây chỉ là **kiểm tra grant nền**. Phần `resource_tenant_id` phải là tenant của hóa đơn đã xác minh; `server_operation` phải đến từ mapping endpoint tin cậy, không lấy nguyên văn từ request body. Còn thiếu các điều kiện `createdBy`, `status`, `locked`, MFA hoặc policy `DENY` khác, nên **không được dùng riêng kết quả SQL này để thực hiện thao tác nhạy cảm**.

## 7. Ví dụ TypeScript: kiểm tra permission theo operation tại server

Ví dụ mô hình một số operation hóa đơn. Các role và membership là dữ liệu **server đã xác minh**; `invoice` được tải từ repository đáng tin cậy. Hàm chỉ trả `ALLOW` hoặc `DENY`, không tự sửa database. Đối với hệ thống lớn, đây có thể là logic trong PDP hoặc thư viện policy dùng chung.

```ts
type Operation =
  | "invoice:read"
  | "invoice:update-draft"
  | "invoice:submit"
  | "invoice:approve"
  | "invoice:export"
  | "invoice:refund";

type Role = "viewer" | "author" | "approver" | "reporter" | "refund_operator";

const ROLE_OPERATIONS: Readonly<Record<Role, readonly Operation[]>> = {
  viewer: ["invoice:read"],
  author: ["invoice:read", "invoice:update-draft", "invoice:submit"],
  approver: ["invoice:read", "invoice:approve"],
  reporter: ["invoice:read", "invoice:export"],
  refund_operator: ["invoice:read", "invoice:refund"],
};

type TenantMembership = Readonly<{
  tenantId: string;
  active: boolean;
  roles: readonly Role[];
}>;

type Subject = Readonly<{
  id: string;
  active: boolean;
  memberships: readonly TenantMembership[];
}>;

type Invoice = Readonly<{
  id: string;
  tenantId: string;
  createdBy: string;
  version: number; // Phiên bản bản ghi cho cập nhật có điều kiện.
  status: "draft" | "pending" | "approved" | "paid" | "cancelled";
  classification: "standard" | "restricted";
  locked: boolean;
}>;

type Context = Readonly<{
  nowMs: number;
  verifiedMfaAtMs: number | null;
}>;

type Decision =
  | { effect: "ALLOW" }
  | { effect: "DENY"; reason: string };

function authorizeInvoiceOperation(
  subject: Subject | null,
  operation: Operation,
  invoice: Invoice,
  context: Context,
): Decision {
  const deny = (reason: string): Decision => ({ effect: "DENY", reason });
  if (!subject || !subject.active) return deny("INVALID_SUBJECT");

  // Chỉ xét những role đang hiệu lực trong tenant thực của hóa đơn.
  const hasOperation = subject.memberships.some(m =>
    m.active && m.tenantId === invoice.tenantId &&
    m.roles.some(role => ROLE_OPERATIONS[role]?.includes(operation) === true)
  );
  if (!hasOperation) return deny("OPERATION_NOT_GRANTED_FOR_TENANT");

  // Quy tắc object và trạng thái phải được đánh giá sau grant nền.
  if (operation === "invoice:read") return { effect: "ALLOW" };

  if (operation === "invoice:update-draft" || operation === "invoice:submit") {
    if (invoice.createdBy !== subject.id) return deny("NOT_CREATOR");
    if (invoice.status !== "draft" || invoice.locked) {
      return deny("NOT_EDITABLE_DRAFT");
    }
    return { effect: "ALLOW" };
  }

  if (operation === "invoice:approve") {
    if (invoice.status !== "pending" || invoice.locked) {
      return deny("NOT_PENDING");
    }
    if (invoice.createdBy === subject.id) return deny("SELF_APPROVAL_FORBIDDEN");
    return { effect: "ALLOW" };
  }

  if (operation === "invoice:export") {
    if (invoice.classification === "restricted") return deny("RESTRICTED_EXPORT");
    if (!Number.isFinite(context.nowMs)) return deny("INVALID_TIME");
    const mfaAgeMs = context.verifiedMfaAtMs === null
      ? NaN : context.nowMs - context.verifiedMfaAtMs;
    if (!Number.isFinite(mfaAgeMs) || mfaAgeMs < 0 || mfaAgeMs > 10 * 60_000) {
      return deny("FRESH_MFA_REQUIRED");
    }
    return { effect: "ALLOW" };
  }

  if (operation === "invoice:refund") {
    if (invoice.status !== "paid") return deny("NOT_PAID");
    // Đây chỉ là điều kiện minh họa. Production cần kiểm tra hạn mức,
    // số tiền có thể hoàn, phương thức thanh toán và các phê duyệt khác.
    return { effect: "ALLOW" };
  }

  // Không đoán quyền cho operation mới hoặc action bất hợp lệ lúc runtime.
  return deny("UNKNOWN_OPERATION");
}
```

**Điểm cần ghi nhớ trong ví dụ:**

1. `ROLE_OPERATIONS` diễn tả role nào có permission **loại thao tác** nào, không cấp tự động quyền qua tenant khác.
2. `invoice:approve` bị từ chối nếu người duyệt là người tạo hóa đơn, dù người dùng có role `approver`.
3. `invoice:export` yêu cầu MFA mới và phân loại dữ liệu thích hợp, khác `invoice:read`.
4. `invoice:refund` là operation riêng; việc cho phép ở hàm mẫu **chưa đủ cho nghiệp vụ tài chính thật** vì còn hạn mức, trạng thái giao dịch, chống hoàn trùng và quy trình phê duyệt.
5. Kiểu `Operation` không bảo vệ dữ liệu runtime tự động. Hãy validate action và policy đầu vào từ router, queue hoặc mạng; type assertion ép chuỗi không hợp lệ thành `Operation` có thể phá giả định.

### 7.1. Ví dụ kết quả theo từng operation

```ts
const lan: Subject = {
  id: "usr_lan", active: true,
  memberships: [
    { tenantId: "T1", active: true, roles: ["approver"] },
    { tenantId: "T2", active: true, roles: ["viewer"] },
  ],
};

const inv: Invoice = {
  id: "INV-42", tenantId: "T1", createdBy: "usr_binh",
  version: 3, status: "pending", classification: "standard", locked: false,
};
const ctx: Context = { nowMs: Date.now(), verifiedMfaAtMs: null };

authorizeInvoiceOperation(lan, "invoice:read", inv, ctx);
// { effect: "ALLOW" }: approver ở T1 có quyền đọc nền.

authorizeInvoiceOperation(lan, "invoice:approve", inv, ctx);
// { effect: "ALLOW" }: đúng tenant, pending, không tự duyệt.

authorizeInvoiceOperation(lan, "invoice:refund", inv, ctx);
// { effect: "DENY", reason: "OPERATION_NOT_GRANTED_FOR_TENANT" }.

authorizeInvoiceOperation(lan, "invoice:approve", { ...inv, tenantId: "T2" }, ctx);
// { effect: "DENY", reason: "OPERATION_NOT_GRANTED_FOR_TENANT" }.

authorizeInvoiceOperation(lan, "invoice:approve", { ...inv, createdBy: "usr_lan" }, ctx);
// { effect: "DENY", reason: "SELF_APPROVAL_FORBIDDEN" }.
```

Trong ví dụ, `invoice:read` áp cho mọi hóa đơn trong tenant mà role `approver` được cấp. Nếu sản phẩm cần hóa đơn private hoặc giới hạn theo dự án, **phải bổ sung object-level rule** (owner/ACL/project relation) trước khi cho `read`, `export` hay `refund`. Không dùng ví dụ tối giản này làm policy hoàn chỉnh khi dữ liệu yêu cầu bảo vệ chi tiết hơn.

### 7.2. Ánh xạ tại API handler

```ts
// Pseudocode: authentication, invoices, audit và transaction do app cung cấp.
app.post("/tenants/:tenantId/invoices/:id/approve", requireAuth,
  async (req, res) => {
    const subject = await directory.loadVerifiedSubject(req.auth.userId);
    const invoice = await invoices.findWithinTenant(req.params.tenantId, req.params.id);
    if (!invoice) return res.sendStatus(404);

    const decision = authorizeInvoiceOperation(
      subject,
      "invoice:approve", // Cố định theo endpoint; không lấy từ req.body.
      invoice,
      { nowMs: Date.now(), verifiedMfaAtMs: req.auth.verifiedMfaAtMs },
    );
    auditAuthorization(req.auth.userId, invoice.id, "invoice:approve", decision);
    if (decision.effect !== "ALLOW") return res.sendStatus(403);

    // Ghi có điều kiện theo tenant, status=pending và version để ngăn TOCTOU.
    const updated = await invoices.approveConditionally({
      invoiceId: invoice.id,
      tenantId: invoice.tenantId,
      expectedStatus: "pending",
      expectedVersion: invoice.version,
      approverId: req.auth.userId,
    });
    if (!updated) return res.sendStatus(409);
    return res.json(updated);
  });
```

**Đây là mã giả tích hợp**, không phải ứng dụng chạy độc lập: thuộc tính `version` trên `Invoice` và repository phải phản ánh cùng cơ chế optimistic concurrency của database thực tế. Điều kiện ghi còn phải ngăn tự duyệt khi `createdBy` đổi hoặc bảo đảm trạng thái/người tạo bất biến trong transaction. Nếu PIP/PDP không truy vấn được dữ liệu để quyết định, API phải **fail closed**, không mặc định cho phép.

## 8. Operation phức hợp, hàng loạt và tác vụ chạy nền

### 8.1. Workflow có nhiều operation không thể thay bằng một quyền duy nhất

Một quy trình có thể gồm:

```text
invoice:read → invoice:approve → payment:execute → invoice:export
```

Nếu một người có `invoice:approve`, họ **không tự có** `payment:execute`. Mỗi operation phát sinh ở bước nào phải được kiểm tra tại bước đó theo chủ thể thực thi (người dùng hoặc service account), tài nguyên và policy tương ứng. Có thể yêu cầu các bước do **hai người khác nhau** thực hiện để giữ SoD.

Tùy kiến trúc, service có thể được cấp quyền có phạm vi để hoàn thành bước tiếp theo, nhưng không được truyền một cờ `authorized=true` vô thời hạn trong event/queue thay cho chứng cứ có kiểm soát. Mọi ủy quyền chuyển tiếp cần ràng buộc action, resource, tenant, thời hạn và danh tính dịch vụ.

### 8.2. Bulk operation: permission hành động không thay thế quyền trên từng ID

Giả sử `POST /invoices/bulk-approve` nhận 20 hóa đơn, trong đó một hóa đơn thuộc tenant khác hoặc do chính user tạo. Chỉ kiểm tra `hasPermission(invoice:approve)` một lần ở đầu là **không đủ**. Cần kiểm tra phạm vi/điều kiện từng hóa đơn:

```text
1. Xác thực subject và xác định operation invoice:approve.
2. Lấy từng hóa đơn từ nguồn tin cậy, chỉ truy vấn trong phạm vi tenant được phép.
3. Với MỖI hóa đơn: kiểm tra grant operation + owner/creator + status + policy.
4. Nếu mode nguyên tử: thiếu quyền ở bất cứ item nào => từ chối cả lô.
5. Nếu mode thành công từng phần: chỉ thực hiện item hợp lệ, không lộ
   chi tiết dữ liệu của item bị cấm; ghi kết quả an toàn theo từng ID.
6. Kiểm soát concurrency, audit và giới hạn số lượng/tần suất.
```

Một permission `invoice:bulk-approve` **nếu được định nghĩa riêng** có thể bảo vệ quyền khởi tạo thao tác hàng loạt, nhưng vẫn không được bỏ qua kiểm tra `invoice:approve` trên từng đối tượng nếu chính sách nghiệp vụ yêu cầu.

### 8.3. Operation ở background job và tài nguyên dẫn xuất

Job tạo report/export có thể hoàn thành sau khi người dùng đã mất quyền. Worker cần áp dụng policy theo thời điểm thực thi hoặc bằng chứng ủy quyền có scope/expiry rõ ràng, chứ không dựa vào `canExport=true` do client hoặc request trước đó cung cấp. File export, thumbnail, cache, search index và signed URL là **derived resources** cũng cần mô hình quyền đọc/tải phù hợp.

### 8.4. Đừng nhầm permission operation với việc client được lựa chọn workflow

Nếu client gửi JSON với `operation: "invoice:approve"` tới một endpoint generic, server phải duy trì **danh sách operation cho phép ở endpoint đó** và dùng policy/dispatcher được kiểm soát. Người dùng không được gọi action bất kỳ chỉ vì ứng dụng có một bảng operation. Đặc biệt, việc truyền tên method từ client vào dynamic invocation (ví dụ `service[req.body.operation]`) dễ tạo đường gọi chức năng ngoài dự kiến nếu không được allowlist và kiểm soát quyền đầy đủ.

## 9. Quản trị vòng đời operation và permission

Operation mới thường xuất hiện khi sản phẩm thêm tính năng. Nếu role dùng wildcard như `invoice:*`, thêm `invoice:refund` có thể **tự mở quyền hoàn tiền** cho những người trước đây chỉ cần đọc/sửa. Do đó:

1. **Đăng ký operation trong catalog**, mô tả tài nguyên, side effect, độ nhạy cảm và điểm thực thi.
2. **Mặc định không gán operation mới cho role**, trừ khi được đánh giá/phê duyệt rõ ràng.
3. **Rà soát role–operation mapping**, nhất là role được cấp cho nhiều tenant/user.
4. **Ràng buộc ABAC và SoD** cho các thao tác nhạy cảm: owner, trạng thái, hạn mức, MFA, thiết bị, vùng dữ liệu.
5. **Phiên bản hóa policy**, thử nghiệm regression và triển khai có kiểm soát.
6. **Thu hồi khi không còn cần thiết**, xử lý token, cache và phiên role/grant theo yêu cầu cập nhật quyền.
7. **Xóa operation cũ có lộ trình**: loại mapping/entry point, cập nhật consumer rồi mới retire định nghĩa; thiếu operation phải từ chối, không chuyển thành quyền chung.

Một thay đổi có vẻ nhỏ như đổi `invoice:update-draft` thành `invoice:update` có thể làm ranh giới cập nhật bị nới rộng. Hãy coi thay đổi ý nghĩa của operation giống như thay đổi policy, không chỉ đổi tên kỹ thuật.

## 10. Audit và giám sát quyết định theo operation

Audit nên ghi **operation nghiệp vụ** thay vì chỉ phương thức HTTP. Hai request `POST` có thể là `invoice:search` hoặc `invoice:refund` với rủi ro hoàn toàn khác nhau.

```json
{
  "requestId": "req_640",
  "subjectId": "usr_lan",
  "tenantId": "T1",
  "operation": "invoice:approve",
  "resourceType": "invoice",
  "resourceId": "INV-42",
  "roleMatched": "approver",
  "grantMatched": true,
  "decision": "DENY",
  "reason": "SELF_APPROVAL_FORBIDDEN",
  "policyVersion": "invoice-operations-v3"
}
```

Trong ví dụ, role có permission operation nhưng bị từ chối bởi **policy cấp đối tượng/SoD**. `grantMatched=true` không đồng nghĩa `decision=ALLOW`. Nếu role không khớp, không tự ghi `roleMatched` giả. Tránh ghi access token, thông tin thanh toán, nội dung bí mật hoặc dữ liệu cá nhân không cần thiết; audit phải có phân quyền và retention hợp lý.

Các tín hiệu vận hành hữu ích gồm: tần suất operation nhạy cảm theo role/tenant; số yêu cầu bị từ chối vì sai tenant/owner; số lần gọi operation chưa đăng ký; số permit tăng bất thường sau khi thêm role mapping; chênh lệch giữa kết quả PDP và thao tác PEP thực tế; lỗi do cache quyền cũ hoặc rule còn thiếu.

## 11. Ma trận kiểm thử permission theo operation

Kiểm thử không chỉ kiểm tra bảng role–permission mà cả **mapping operation → entry point → policy → dữ liệu thực**:

| Ca kiểm thử | Điều kiện | Kỳ vọng |
| --- | --- | --- |
| Đọc hợp lệ | `viewer` ở T1 gọi `invoice:read` của T1 | **ALLOW** nếu object rule đạt |
| Xem không được duyệt | `viewer` gọi `invoice:approve` | **DENY** |
| Author sửa bản nháp | `author` sửa hóa đơn draft của mình | **ALLOW** |
| Author sửa hóa đơn đã duyệt | Có `update-draft` nhưng status `approved` | **DENY** |
| Approver duyệt hợp lệ | Role approver, pending, khác creator, đúng tenant | **ALLOW** |
| Tự duyệt | Approver chính là creator | **DENY** |
| Sai tenant | Approver T1 muốn duyệt hóa đơn T2 | **DENY** |
| Tài khoản inactive | Có role nhưng user bị vô hiệu | **DENY** |
| Refund khi chỉ có read | Viewer/author gọi `invoice:refund` | **DENY** |
| Refund sai trạng thái | Refund operator gọi refund trên hóa đơn draft | **DENY** |
| Export restricted | Reporter có export nhưng invoice restricted | **DENY** |
| MFA không đạt | Reporter export nhưng thiếu/thời điểm MFA quá cũ | **DENY** |
| POST nhưng chỉ đọc | `POST /invoices/search` có operation search rõ ràng | Không suy ra có quyền write hoặc approve |
| Giả operation client | Client gửi `operation=invoice:read` tới route approve | Server vẫn kiểm tra `invoice:approve` |
| Action mới | Thêm `invoice:refund` chưa gán role | **DENY** mặc định |
| Bỏ qua HTTP UI | Gọi API trực tiếp khi UI ẩn nút Duyệt | Không vượt PEP |
| GraphQL/worker khác REST | Cùng operation qua entry point khác | Áp policy nhất quán |
| PATCH field trái phép | Payload update có `tenantId`, `approvedBy`, `paidAt` | Trường trái quyền không thay đổi |
| Bulk-approve trộn tenant | Danh sách có item ngoài tenant | Item trái quyền không được duyệt |
| Bulk-approve tự duyệt | Một item do actor tạo | Từ chối item/cả lô theo policy |
| Role bị thu hồi | Token/cache cũ vẫn chứa role | Không dùng permit trái hiệu lực thu hồi |
| PIP/PDP timeout | Không lấy được membership hoặc policy | **Fail closed**, không thao tác |
| TOCTOU | Trạng thái đổi giữa check và commit | Conditional update/transaction ngăn kết quả sai |
| Export đã tạo | Tải file qua URL/download riêng | Kiểm tra quyền artifact và hiệu lực theo chính sách |

Nên dùng **unit test** để kiểm tra danh mục operation, role mapping và hàm authorization với đầu vào cố định; **integration test** để thực sự gọi endpoint, GraphQL, worker, repository và storage; **negative test** để xác nhận không có dữ liệu đọc/ghi trái quyền khi API trả lỗi. Khi thêm một operation, test ít nhất một role **được cấp** và một role **không được cấp**, kèm điều kiện tenant và đối tượng.

### Bài tập tình huống

Trong tenant `T1`, Lan được gán role `approver` với `invoice:read` và `invoice:approve`. Bình có role `author` với `invoice:read`, `invoice:update-draft`, `invoice:submit`. Hóa đơn `A` do Bình tạo, thuộc `T1`, đang `pending`; hóa đơn `B` do Lan tạo, thuộc `T1`, đang `pending`; hóa đơn `C` thuộc `T2`, đang `pending`. Không ai có permission `invoice:refund`.

**Câu hỏi:** Lan có thể (1) duyệt `A`, (2) duyệt `B`, (3) duyệt `C`, (4) hoàn tiền `A` hay không? Bình có thể (5) sửa `A` sau khi nó đã `pending` không?

**Đáp án:** (1) **ALLOW**: có permission operation, đúng tenant, `pending`, không phải người tạo. (2) **DENY**: vi phạm quy tắc không tự duyệt. (3) **DENY**: role của `T1` không áp dụng tại `T2`. (4) **DENY**: không có `invoice:refund` và hóa đơn chưa ở trạng thái `paid`. (5) **DENY**: `invoice:update-draft` chỉ cho sửa khi hóa đơn còn `draft`, không phải khi đang `pending`. Các quyết định này minh họa rằng **permission theo operation là điều kiện cần nhưng không phải điều kiện đủ**.

## 12. Ghi nhớ

- **Permission theo operation** chia quyền theo thao tác nghiệp vụ có ý nghĩa rõ ràng, như `read`, `approve`, `refund`, `export`, thay vì một quyền `manage` quá rộng.
- **Operation khác HTTP method và role**: server ánh xạ từng endpoint/job/command vào action cố định; role chỉ cấp permission nền.
- **Authorization phải xét subject, operation, resource, context**, bao gồm tenant, object-level, trạng thái nghiệp vụ, SoD và điều kiện ABAC/MFA.
- **Operation mới mặc định không được cấp quyền**; thay đổi role mapping hoặc ý nghĩa operation phải được review, version và kiểm thử hồi quy.
- **Workflow/bulk/background job cần kiểm tra tại từng điểm thực thi**, không dùng một boolean chung để cho phép tất cả ID hoặc các bước nghiệp vụ khác.
- **Audit và test cả quyết định lẫn hành động thực tế** giúp phát hiện IDOR/BOLA, giả operation, mass assignment, tenant mismatch, cache lỗi thời và những đường API bỏ qua PEP.
