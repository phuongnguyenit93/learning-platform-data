# Batch function: phân quyền an toàn cho chức năng xử lý hàng loạt

Một nhân viên có quyền duyệt **một** hóa đơn được giao không có nghĩa được phép gửi danh sách một nghìn hóa đơn để duyệt hàng loạt. Tương tự, người có quyền chỉnh sửa tài liệu trong một dự án không được tự sử dụng chức năng **bulk delete** để xóa tài liệu của toàn tenant. Khi ứng dụng cung cấp batch API, import/export, mass update, job nền hay nhiều mutation trong một request, **phạm vi tác động của một lần gọi tăng lên**, và lỗi phân quyền có thể ảnh hưởng nhiều đối tượng cùng lúc.

**Batch function** trong authorization là chức năng thực hiện hoặc yêu cầu thực hiện **nhiều thao tác liên quan trong một request, giao dịch hoặc tác vụ nền**. Nó có thể nhận một tập ID, một bộ lọc, một danh sách lệnh hoặc một job chạy bất đồng bộ. Bảo vệ batch function đòi hỏi đồng thời:

1. Kiểm tra **subject có được gọi loại chức năng hàng loạt này không** (*function-level authorization*).
2. Kiểm tra **từng đối tượng, hành động và ranh giới dữ liệu thực sự bị tác động** (*object-level/attribute-level authorization*).
3. Thực thi đúng hợp đồng **all-or-nothing, partial success, retry, idempotency và audit**; không để một item bị từ chối vẫn bị xử lý.

Bài thuộc chương **Function-level** của module **SECURITY_AUTHORIZATION_FUNDAMENTALS**. Nội dung liên hệ đến mô hình **subject – action – resource – context**, RBAC, ABAC, tenant, server-side enforcement, policy management và kiểm thử các lỗ hổng truy cập.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Định nghĩa batch function và phân biệt nó với chức năng xử lý một đối tượng.
2. Phân biệt **BFLA** (Broken Function Level Authorization) với **BOLA** (Broken Object Level Authorization) trong thao tác hàng loạt.
3. Thiết kế permission riêng cho **batch invocation** và permission trên **từng item/action/resource** khi nghiệp vụ yêu cầu.
4. Xác định scope tenant, project, owner, status, giới hạn số lượng và các thuộc tính ABAC cần thiết.
5. Chọn **atomic all-or-nothing** hoặc **partial success** có hợp đồng rõ, không để dữ liệu bị sửa trái phép.
6. Xây dựng API batch an toàn bằng TypeScript và truy vấn SQL có điều kiện, xử lý TOCTOU và idempotency.
7. Bảo vệ queue/job, worker, GraphQL batching, import/export và các tài nguyên dẫn xuất.
8. Giải thích hành vi fail closed khi thiếu Permit, PDP/PIP unavailable hoặc role/cache lỗi thời.
9. Thiết kế audit, giới hạn tài nguyên và bộ kiểm thử gồm các ca quyền chức năng, quyền đối tượng và lỗi đồng thời.

## 2. Batch function là gì?

Một **single-object function** thường xử lý một resource, ví dụ:

~~~http
POST /api/invoices/I-101/approve HTTP/1.1
Authorization: Bearer <TEST_TOKEN>
~~~

Một **batch function** xử lý tập resource:

~~~http
POST /api/invoices/batch-approve HTTP/1.1
Authorization: Bearer <TEST_TOKEN>
Content-Type: application/json

{
  "invoiceIds": ["I-101", "I-102", "I-103"]
}
~~~

Cả hai đều liên quan đến hành động **invoice:approve**, nhưng batch có thêm câu hỏi: người này có được sử dụng chức năng duyệt nhiều hóa đơn không, số lượng tối đa là bao nhiêu, có cùng tenant không, có hóa đơn nào do chính họ tạo không, khi một mục bị cấm thì cả request phải xử lý ra sao?

Batch function không chỉ có endpoint chứa chữ **batch** hoặc **bulk**. Nó có thể là:

| Loại chức năng | Ví dụ | Tài nguyên chịu tác động |
|---|---|---|
| Batch theo danh sách ID | Duyệt 100 hóa đơn | Từng Invoice |
| Bulk theo filter | Đổi trạng thái mọi task của project P-10 | TaskCollection và từng Task |
| Import | Import 500 thành viên với role mới | TenantMembership và RoleAssignment |
| Export | Xuất CSV của nhiều khách hàng | DataCollection, ExportJob, File |
| Batch GraphQL | Gửi nhiều mutation trong một request | Các object do từng mutation nhắm đến |
| Async job | Yêu cầu worker xử lý nhiều invoice | Job, từng Invoice và dữ liệu dẫn xuất |
| Cleanup/admin | Xóa hàng loạt tài liệu cũ | DocumentCollection và từng Document |
| Bulk API nội bộ | Đồng bộ thông tin của nhiều account | Account/Principal và thuộc tính của chúng |

Batch làm tăng hiệu suất, giảm số lần gọi mạng và hỗ trợ workflow. Nhưng batch **không được làm giảm số kiểm tra quyền cần thiết**.

### 2.1. Batch không tự cho phép gộp mọi item vào một quyết định

Một request có ba ID không phải một resource đồng nhất nếu ba ID thuộc các tenant, owner, project hoặc trạng thái khác nhau. Có thể có một quyết định trên **collection** để cho phép gọi chức năng, nhưng còn cần kiểm tra khả năng thực thi **trên từng item** hoặc bằng một predicate dữ liệu tương đương đã được kiểm duyệt.

### 2.2. Một request nhiều lệnh khác một lệnh trên nhiều đối tượng

Hai mô hình cần phân biệt:

- **Homogeneous batch:** Một action áp dụng cho nhiều resource, như approve 100 invoice.
- **Heterogeneous batch:** Nhiều action khác nhau trong một request, như read D-101, update D-102 và delete D-103.

Với homogeneous batch, server có thể cố định action từ endpoint. Với heterogeneous batch, **từng operation cần policy và allowlist riêng**, không thể chỉ kiểm tra permission **batch:execute** rồi chấp nhận action tùy ý do client gửi.

## 3. BFLA và BOLA trong batch function

**Broken Function Level Authorization (BFLA)** xảy ra khi người gọi được sử dụng một chức năng mà họ không có thẩm quyền, ví dụ Viewer gọi endpoint dành riêng cho Admin để xóa hàng loạt tài liệu.

**Broken Object Level Authorization (BOLA)** xảy ra khi caller có thể được phép dùng chức năng nhưng xử lý **object không thuộc quyền**, ví dụ Approver hợp lệ duyệt một invoice của tenant khác bằng cách thêm ID vào batch.

| Lỗi | Câu hỏi bị bỏ qua | Ví dụ |
|---|---|---|
| **BFLA** | Caller có được chạy chức năng batch này không? | Viewer gọi POST /admin/bulk-delete |
| **BOLA** | Caller có được tác động item này không? | Editor T-ALPHA cập nhật Task T-BETA |
| **Property-level authorization** | Caller có được đọc/sửa thuộc tính này không? | Import thay trường role=GlobalAdmin trái phép |
| **Tenant boundary** | Quyền đã gán áp dụng tenant/project nào? | TenantAdmin A xóa membership tenant B |
| **Workflow/SoD** | Item có đáp ứng quy tắc nghiệp vụ? | Approver tự duyệt invoice do chính mình tạo |
| **TOCTOU** | Điều kiện còn đúng lúc thực thi không? | Invoice chuyển paid sau lúc kiểm tra pending |

Một API batch có thể mắc **nhiều lỗi cùng lúc**. Sửa BFLA bằng cách thêm kiểm tra role không giải quyết BOLA nếu handler vẫn dùng tất cả object ID từ request mà không lọc scope.

### 3.1. Không coi single endpoint an toàn thì batch endpoint cũng an toàn

Một API **POST /invoices/:id/approve** đã có PEP không có nghĩa **POST /invoices/batch-approve** được bảo vệ tự động. Batch endpoint có thể dùng repository hoặc service khác, bỏ qua policy evaluator của single endpoint, hoặc chạy qua worker có credential rộng hơn.

Cần kiểm thử cả hai đường, và nếu hợp đồng authorization giống nhau cho từng item, nên **tái sử dụng cùng policy/action ở tầng domain** thay vì sao chép điều kiện role rời rạc trong từng controller.

## 4. Mô hình subject – action – resource – context cho batch

Ví dụ U-17 gọi chức năng duyệt ba invoice:

| Thành phần | Thuộc tính cần xét | Giá trị minh họa |
|---|---|---|
| **Subject** | Identity, trạng thái, role assignments, tenant memberships | U-17, enabled, Approver ở T-ALPHA |
| **Batch action** | Loại chức năng được gọi | invoice:approve:batch |
| **Item action** | Thao tác áp dụng trên mỗi item | invoice:approve |
| **Collection resource** | Scope yêu cầu, số phần tử, loại resource | InvoiceCollection thuộc T-ALPHA, 3 IDs |
| **Item resource** | ID, tenant, owner/creator, trạng thái, version | I-101, T-ALPHA, pending, v7 |
| **Context** | Active tenant đã xác minh, thời điểm, policyVersion, hạn mức | T-ALPHA, production, max 100 |
| **Decision** | Permit/Deny/Indeterminate | Kết quả batch và từng item |
| **Enforcement** | Số item đã sửa, giao dịch, response, audit | 0 hoặc 3 tùy atomic policy |

Hai câu hỏi cần được giữ độc lập:

> **Có được gọi chức năng batch không?** — Kiểm tra quyền ở cấp function/collection.

> **Có được thực hiện hành động này trên mỗi item không?** — Kiểm tra quyền theo object, state, tenant và context.

Một số sản phẩm chỉ dùng permission **invoice:approve** và cho phép gọi cả single lẫn batch, nếu quyền batch không tạo rủi ro chức năng bổ sung. Nhưng quyết định ấy phải **được thiết kế có chủ đích**; không tự suy ra “có quyền trên một item thì có quyền xử lý mọi item” hoặc “có quyền batch thì bỏ qua từng item”.

## 5. Thiết kế permission ở cấp chức năng

Một danh mục permission có thể gồm:

| Permission | Ý nghĩa | Ranh giới |
|---|---|---|
| **invoice:read** | Đọc invoice cụ thể | Object + tenant + field |
| **invoice:approve** | Duyệt một invoice đủ điều kiện | Item-level policy |
| **invoice:approve:batch** | Gửi/thi hành yêu cầu duyệt nhiều invoice | Function-level scope + hạn mức |
| **invoice:export** | Xuất dữ liệu invoice | Collection + từng item/field |
| **member:import:tenant** | Nhập thành viên hàng loạt | Tenant membership + target role |
| **document:delete:batch** | Xóa nhiều document | Function-level + từng document |
| **job:submit** | Tạo một job được phép | Loại job và scope cụ thể |
| **job:read / job:download** | Theo dõi/tải kết quả job | Owner, tenant, output sensitivity |

Một role **InvoiceApprover** có thể có invoice:approve nhưng không có invoice:approve:batch. Một role **InvoiceBatchOperator** có thêm quyền batch trong **tenant được gán**, nhưng không được bỏ qua quy tắc không tự duyệt hoặc invoice.status.

### 5.1. Không dùng permission “batch:execute” vô điều kiện

Một permission quá rộng như **batch:execute** có thể vô tình cho caller gửi action **deleteUser**, **grantGlobalAdmin**, **exportAll**, **approveInvoice** tùy ý. Nếu cần một batch orchestration endpoint, phải có **allowlist operation** và kiểm tra từng action trên đúng loại resource, tenant và field.

### 5.2. Role assignment phải có scope

U-17 có role InvoiceBatchOperator tại **T-ALPHA** không đồng nghĩa họ có thể thao tác trên **T-BETA**. Frontend có thể hiển thị nút **Duyệt hàng loạt** khi ở T-ALPHA, nhưng backend vẫn phải xác minh tenant thực của mỗi invoice.

### 5.3. Attribute và quan hệ vẫn có hiệu lực

Quyền batch có thể chịu các điều kiện:

- Subject đang active, có tenant membership phù hợp.
- Số item không vượt giới hạn được phê duyệt.
- Mọi item thuộc tenant/project trong scope.
- Mọi item có trạng thái **pending**.
- Caller không là người tạo invoice.
- Invoice có amount không vượt ngưỡng duyệt của caller.
- Không có explicit Deny hoặc policy mới thu hồi quyền.

Role cấp chức năng chỉ là một phần của quyết định.

## 6. Dữ liệu giả để thực hành

Một SaaS có hai tenant T-ALPHA và T-BETA:

| Invoice | Tenant | Creator | Status | Amount | Version |
|---|---|---|---|---:|---:|
| **I-101** | T-ALPHA | U-29 | pending | 2.000 | 7 |
| **I-102** | T-ALPHA | U-17 | pending | 3.000 | 4 |
| **I-103** | T-ALPHA | U-29 | paid | 900 | 8 |
| **I-104** | T-ALPHA | U-29 | pending | 80.000 | 2 |
| **I-201** | T-BETA | U-34 | pending | 2.500 | 5 |

Principal:

- **U-17:** Approver và BatchOperator trong T-ALPHA, hạn mức duyệt dưới 10.000, không được tự duyệt.
- **U-29:** Viewer trong T-ALPHA, không có invoice:approve.
- **U-34:** Approver trong T-BETA.
- **billing-batch-worker:** Workload xử lý các job batch đã được xác minh; không tự được dùng làm tài khoản duyệt toàn cục.

Ma trận nhanh:

| Request của U-17 | Quyết định item | Lý do |
|---|---|---|
| Approve I-101 | Permit | Đúng tenant, creator khác, pending, amount hợp lệ |
| Approve I-102 | Deny | Tự duyệt |
| Approve I-103 | Deny | Đã paid |
| Approve I-104 | Deny | Vượt hạn mức |
| Approve I-201 | Deny | Khác tenant |
| Gọi batch-approve không có permission batch | Deny cấp function | Không được dùng chức năng, dù I-101 hợp lệ |

Batch gồm **I-101, I-102** phải xử lý thế nào? Câu trả lời phụ thuộc **atomic all-or-nothing** hay **partial success** và phải được quy định trước, không phát sinh ngẫu nhiên vì cách viết vòng lặp.

## 7. Quy tắc: quyết định batch và quyết định từng item

Có thể hình dung luồng:

~~~mermaid
flowchart TD
    A["Client gửi danh sách IDs hoặc filter"] --> B["PEP xác thực caller và validate request"]
    B --> C["PDP: quyền gọi batch function"]
    C --> D{"Permit cho batch?"}
    D -- "Không / lỗi" --> E["Chặn toàn bộ, không side effect"]
    D -- "Có" --> F["Resolve scope và danh sách item từ server"]
    F --> G["Đánh giá từng item bằng cùng policy item"]
    G --> H{"Chế độ thực thi?"}
    H -- "Atomic" --> I{"Tất cả item Permit và hợp lệ?"}
    I -- "Không" --> E
    I -- "Có" --> J["Transaction: cập nhật tất cả có điều kiện"]
    H -- "Partial" --> K["Chỉ xử lý từng item có Permit"]
    J --> L["Audit và kết quả không tiết lộ ngoài scope"]
    K --> L
~~~

**Bất biến bảo mật:** Không được có item nào bị đọc, sửa, xóa hoặc xuất ngoài quyền, kể cả khi yêu cầu chung có ít nhất một item hợp lệ.

### 7.1. Thứ tự kiểm tra

Một thứ tự hữu ích:

1. Xác thực caller và xác minh active tenant từ session/assignment.
2. Kiểm tra syntax, kích thước, action, ID format và idempotency key.
3. Kiểm tra **batch-level permission**, role scope, quota và context.
4. Resolve item từ nguồn tin cậy, không dùng owner/tenant do client cung cấp.
5. Kiểm tra mỗi item với **action tương ứng** và toàn bộ guardrail.
6. Chọn phương thức thực thi đúng hợp đồng atomic/partial.
7. Thực thi tại điểm ghi với điều kiện tenant/status/version, bảo vệ thay đổi đồng thời.
8. Ghi audit và trả response không tiết lộ dữ liệu ngoài scope.

Với hệ thống có thể tiết lộ sự tồn tại của ID qua lỗi, bước 3 nên thực hiện trước khi trả thông tin chi tiết về item.

### 7.2. Cho phép theo collection không có nghĩa mọi item đều được phép

Một user có permission **document:list** có thể nhìn được tập object đã lọc. Nó không tạo Permit **document:delete** trên từng object của collection. Tương tự, permission **invoice:approve:batch** chỉ cho sử dụng chức năng batch theo phạm vi đã định; mỗi invoice vẫn chịu rule approve riêng.

## 8. All-or-nothing và partial success

### 8.1. Atomic all-or-nothing

**Atomic** nghĩa là toàn bộ item hợp lệ và được phép thì tất cả thành công, nếu không **không item nào được thay đổi**.

Ví dụ U-17 gửi [I-101, I-102]. I-102 bị cấm vì tự duyệt. Với atomic mode, **I-101 cũng không được duyệt**.

Ưu điểm:

- Dễ hiểu khi nghiệp vụ yêu cầu trạng thái đồng nhất.
- Không xảy ra thành công một phần ngoài dự kiến.
- Thuận tiện để dùng transaction trên cùng một database.

Nhược điểm:

- Một item sai làm hỏng cả batch.
- Với batch quá lớn hoặc nhiều hệ thống, giao dịch có thể tốn tài nguyên hoặc khó thực hiện.
- Phải xử lý race và rollback thực sự, không chỉ trả status lỗi.

### 8.2. Partial success

**Partial success** cho phép xử lý các item có Permit và báo kết quả những item không thể xử lý theo hợp đồng.

Ví dụ U-17 gửi [I-101, I-102]. Hệ thống có thể duyệt **I-101**, từ chối **I-102**; không được để việc thất bại ở I-102 làm backend tự bỏ qua kiểm tra quyền rồi cố xử lý tiếp.

Ưu điểm:

- Hữu ích cho import, xử lý dữ liệu hàng loạt độc lập.
- Không phải retry toàn bộ khi một item không hợp lệ.

Rủi ro:

- Response per-item có thể tiết lộ ID tồn tại ở tenant khác.
- Client cần hiểu trạng thái từng item và retry an toàn.
- Dễ xử lý sai khi item bị denied nhưng vẫn có side effect.
- Thứ tự thực hiện và phụ thuộc giữa item có thể ảnh hưởng kết quả.

### 8.3. Không chọn mode bằng cách tin client tuyệt đối

Nếu nghiệp vụ quy định **atomic**, client không thể chuyển sang **partial** chỉ bằng trường request **mode=partial** để vượt chính sách. Server phải giới hạn mode theo endpoint, tenant, operation và permission. Với thao tác rủi ro cao, không nên hỗ trợ mode khác nếu chưa được review.

### 8.4. Response không làm lộ dữ liệu ngoài quyền

Trong atomic mode, có thể trả lỗi chung như **BATCH_NOT_AUTHORIZED_OR_INVALID** mà không nói cụ thể “I-201 thuộc tenant B” hoặc “I-102 do U-17 tạo” nếu không được tiết lộ.

Trong partial mode, có thể trả kết quả cho từng ID mà caller đã gửi, với trạng thái chung **not_processed** cho item không được phép hoặc không tồn tại. Không trả owner, tenant, classification hoặc tên resource từ các item bị cấm.

## 9. Thiết kế API batch theo hợp đồng rõ ràng

Một request có giới hạn:

~~~http
POST /api/invoices/batch-approve HTTP/1.1
Authorization: Bearer <TEST_TOKEN_U17>
Idempotency-Key: <CLIENT_GENERATED_KEY>
Content-Type: application/json

{
  "invoiceIds": ["I-101", "I-102"]
}
~~~

Những tiêu chí cần thiết:

- Action cố định **invoice:approve:batch**; không nhận tên hàm server tùy ý từ client.
- Danh sách ID không rỗng, có giới hạn kích thước và tổng payload.
- Xác thực định dạng ID, số phần tử tối đa, quy tắc xử lý trùng ID.
- Active tenant do server xác minh; không tin tenantId body.
- Các thuộc tính quyết định quyền (creator, status, amount) lấy từ DB/PIP đáng tin.
- Có quota/rate limit phù hợp rủi ro và tài nguyên.
- Nếu yêu cầu có thể retry, dùng **idempotency key** ràng buộc với principal, scope, operation và request hash.
- Xử lý chính xác một request có nhiều item lỗi/khác tenant.
- Không chấp nhận “skipAuthorization=true”, “force=true” hoặc “dryRun=false” nếu caller không có permission đặc biệt đã định nghĩa rõ.

### 9.1. Chống trùng ID

Request **[I-101, I-101]** có thể gây đếm sai, tác động lặp hoặc tạo hai sự kiện nếu không có chuẩn xử lý.

Có thể:

1. **Reject duplicates** với lỗi validation; hoặc
2. **Deduplicate** có kiểm soát và phản hồi nói rõ quy tắc.

Với thao tác tài chính, lựa chọn reject duplicates thường dễ kiểm thử hơn. Không để duplicate ID tạo hai lần duyệt hoặc khiến row count của transaction bị đánh giá sai.

### 9.2. Giới hạn số lượng không phải authorization

Giới hạn tối đa 100 item/request giúp chống quá tải, nhưng không ngăn ID của tenant khác. Ngược lại, một batch chỉ có một ID vẫn cần kiểm tra đủ quyền. Rate limit và quota là lớp bảo vệ tài nguyên, không thay thế PEP.

### 9.3. Input không được chỉ định quyền cho chính nó

Không dùng JSON như:

~~~json
{
  "actorRole": "GlobalAdmin",
  "tenantId": "T-BETA",
  "invoiceIds": ["I-201"],
  "authorized": true
}
~~~

để làm bằng chứng caller có quyền. Role, tenant active, membership và target scope phải được xác minh bằng nguồn server tin cậy.

## 10. TypeScript: mô hình quyết định hai lớp

Ví dụ dưới minh họa một policy tách **batch permission** và **item permission**. Các con số và role là dữ liệu giả định cho bài học.

~~~ts
type Effect = "Permit" | "Deny" | "Indeterminate";

type Principal = {
  id: string;
  enabled: boolean;
  activeTenantId: string;
};

type Invoice = {
  id: string;
  tenantId: string;
  createdBy: string;
  status: "pending" | "approved" | "paid";
  amount: number;
  version: number;
};

type Decision = {
  effect: Effect;
  reasonCode: string;
  policyVersion: string;
};

function decision(effect: Effect, reasonCode: string): Decision {
  return { effect, reasonCode, policyVersion: "v13" };
}

async function canInvokeBatch(
  subject: Principal,
  count: number
): Promise<Decision> {
  if (!subject.enabled) return decision("Deny", "SUBJECT_DISABLED");
  if (count < 1 || count > 100) {
    return decision("Deny", "BATCH_SIZE_NOT_ALLOWED");
  }

  // Đọc permission/assignment thực từ nguồn tin cậy, đúng tenant.
  const allowed = await authz.hasPermission({
    subjectId: subject.id,
    tenantId: subject.activeTenantId,
    permission: "invoice:approve:batch"
  });
  return allowed
    ? decision("Permit", "BATCH_FUNCTION_ALLOWED")
    : decision("Deny", "NO_BATCH_PERMISSION");
}

async function canApproveItem(
  subject: Principal,
  invoice: Invoice
): Promise<Decision> {
  if (invoice.tenantId !== subject.activeTenantId) {
    return decision("Deny", "TENANT_MISMATCH");
  }
  if (invoice.status !== "pending") {
    return decision("Deny", "NOT_PENDING");
  }
  if (invoice.createdBy === subject.id) {
    return decision("Deny", "SELF_APPROVAL_FORBIDDEN");
  }

  const grant = await authz.getApproveGrant({
    subjectId: subject.id,
    tenantId: invoice.tenantId
  });
  if (!grant) return decision("Deny", "NO_ITEM_PERMISSION");
  if (invoice.amount > grant.maxAmount) {
    return decision("Deny", "LIMIT_EXCEEDED");
  }
  return decision("Permit", "ITEM_ALLOWED");
}
~~~

**Giới hạn:** Đây là logic minh họa. Trong sản phẩm thật, **authz** phải xác minh membership, policy version, trạng thái principal, các Deny ưu tiên và freshness của thuộc tính. Mỗi exception khi lấy role, membership hoặc invoice metadata phải được xử lý thành **không có Permit**, không được chuyển thành Allow. Giá trị amount phải có đơn vị/tiền tệ, tránh lỗi so sánh giữa các loại tiền.

### 10.1. Không chỉ kiểm tra một item đầu tiên

~~~ts
// SAI: Kiểm tra ID đầu tiên rồi xử lý toàn bộ mảng.
const first = await invoiceRepo.get(ids[0]);
if ((await canApproveItem(principal, first)).effect === "Permit") {
  await invoiceRepo.approveAll(ids);
}
~~~

Một batch có thể chứa I-101 hợp lệ rồi I-201 của tenant khác. Permit của I-101 không có hiệu lực với I-201.

### 10.2. Không dùng phép OR “chỉ cần một mục có quyền”

Nếu code dùng **some(isAuthorized)** để quyết định cho cả batch, một item được phép sẽ mở đường xử lý các item khác. Với atomic mode, yêu cầu mỗi item được Permit; với partial mode, chỉ thực thi trên tập item được Permit, không trên toàn bộ IDs.

## 11. TypeScript/Express: batch approval atomic

Ví dụ tiếp theo minh họa endpoint **all-or-nothing**. Giả định **requireAuthentication** tạo principal có active tenant đã được xác minh; **invoiceRepo**, **authorization** và **auditOutbox** là các giao diện do hệ thống triển khai.

Mục tiêu kỹ thuật:

- Không thực hiện UPDATE nếu batch-level permission hoặc bất kỳ item nào bị Deny.
- Không trả thông tin thuộc tenant khác qua kết quả.
- Sử dụng transaction và khóa/điều kiện trạng thái cho các item trong cùng database.
- Xử lý lỗi authorization, version conflict và lưu sự kiện audit.
- Tránh thực thi trùng khi retry bằng tầng idempotency được bổ sung theo contract.

~~~ts
type BatchApproveInput = { invoiceIds: string[] };
type BatchResult =
  | { kind: "approved"; count: number }
  | { kind: "blocked" }
  | { kind: "unavailable" }
  | { kind: "conflict" };

function parseBatchInput(input: unknown): BatchApproveInput | null {
  if (!input || typeof input !== "object") return null;
  const ids = (input as { invoiceIds?: unknown }).invoiceIds;
  if (!Array.isArray(ids) || ids.length === 0 || ids.length > 100) {
    return null;
  }
  if (!ids.every(x => typeof x === "string" &&
      /^I-[0-9]{1,12}$/.test(x))) return null;
  if (new Set(ids).size !== ids.length) return null;
  return { invoiceIds: ids };
}

app.post(
  "/api/invoices/batch-approve",
  requireAuthentication,
  async (req, res) => {
    const subject = req.principal as Principal;
    const input = parseBatchInput(req.body);
    if (!input) return res.status(422).json({ code: "INVALID_BATCH" });

    let batchDecision: Decision;
    try {
      batchDecision = await canInvokeBatch(
        subject, input.invoiceIds.length
      );
    } catch {
      return res.status(503).json({ code: "AUTHZ_UNAVAILABLE" });
    }
    if (batchDecision.effect === "Deny") {
      return res.status(403).json({ code: "BATCH_NOT_ALLOWED" });
    }
    if (batchDecision.effect !== "Permit") {
      return res.status(503).json({ code: "AUTHZ_UNAVAILABLE" });
    }

    let result: BatchResult;
    try {
      result = await db.transaction(async (tx): Promise<BatchResult> => {
        // Lock trong tenant của subject. Không lấy tenant từ body.
        const invoices: Invoice[] =
          await tx.invoices.lockByIdsWithinTenant({
            ids: input.invoiceIds,
            tenantId: subject.activeTenantId
          });

        // Thiếu bất kỳ ID nào (không tồn tại hoặc ngoài tenant)
        // thì chặn toàn bộ, không tiết lộ ID đích.
        if (invoices.length !== input.invoiceIds.length) {
          return { kind: "blocked" };
        }

        for (const invoice of invoices) {
          const d = await canApproveItem(subject, invoice);
          if (d.effect === "Deny") return { kind: "blocked" };
          if (d.effect !== "Permit") return { kind: "unavailable" };
        }

        // Repo thực thi UPDATE có điều kiện tenant/status/creator/version
        // trên chính những item đã lock và kiểm tra.
        const changed = await tx.invoices.approveIfStillEligible({
          ids: input.invoiceIds,
          tenantId: subject.activeTenantId,
          forbiddenCreatorId: subject.id
        });
        if (changed !== input.invoiceIds.length) {
          // Exception phải dẫn tới ROLLBACK toàn transaction.
          throw new Error("BATCH_CONFLICT");
        }

        await tx.auditOutbox.insert({
          action: "invoice:approve:batch",
          actorId: subject.id,
          tenantId: subject.activeTenantId,
          itemCount: changed,
          policyVersion: batchDecision.policyVersion
        });
        return { kind: "approved", count: changed };
      });
    } catch (error) {
      // Hệ thống thật phân loại conflict vs lỗi hạ tầng bằng typed error.
      return res.status(503).json({ code: "BATCH_NOT_COMPLETED" });
    }

    if (result.kind === "blocked") {
      return res.status(403).json({ code: "BATCH_NOT_ALLOWED" });
    }
    if (result.kind !== "approved") {
      return res.status(503).json({ code: "AUTHZ_UNAVAILABLE" });
    }
    return res.status(200).json({
      approvedCount: result.count
    });
  }
);
~~~

**Cảnh báo về tính triển khai:** Đây là ví dụ giảng giải, chưa có đủ logic production. Nó giả định **tx.invoices.lockByIdsWithinTenant** thực sự khóa các hàng, **approveIfStillEligible** có predicate tương thích với policy và **db.transaction** rollback khi exception. Repo phải kiểm tra chính xác điều kiện, không dùng câu lệnh UPDATE chỉ dựa trên ID. Nếu có ID trùng hoặc thiếu, parser đã từ chối/trừ count, nhưng vẫn cần đảm bảo query và row count không tạo lỗi logic.

**Một điểm quan trọng khác:** Hàm canApproveItem có thể gọi role/PIP từ xa **bên trong transaction**, gây khóa DB lâu và deadlock/timeout. Production nên thiết kế việc đánh giá quyền tại thời điểm phù hợp, giảm lời gọi mạng khi giữ khóa, dùng version fence/snapshot/conditional write hoặc policy evaluator cục bộ đã được kiểm duyệt. Mục tiêu là vừa không dùng dữ liệu quyền lỗi thời ngoài hợp đồng, vừa không giữ transaction quá lâu.

Trong ví dụ, nếu **bất kỳ item nào không được Permit**, transaction chưa UPDATE gì nên trả blocked/unavailable an toàn. Với lỗi ở UPDATE hoặc auditOutbox, transaction phải rollback toàn bộ. Ở production, cần typed errors và phân loại **409 Conflict** cho trạng thái thay đổi, **503** cho dependency, thay vì gộp mọi exception như minh họa.

### 11.1. Chính xác hóa trường hợp quyền bị thu hồi giữa check và write

Ngay cả transaction có row lock trên invoice cũng **không tự khóa role/membership** ở hệ thống IAM riêng. Nếu U-17 bị revoke trong khoảng giữa quyết định và ghi, cần contract về hiệu lực thu hồi, có thể dùng membership/version fence, transaction gắn nguồn quyền hoặc reauthorization gần điểm commit. Không thể coi một row lock invoice là đủ cho mọi nguồn thuộc tính.

### 11.2. Tránh response thành công nếu audit bắt buộc bị lỗi

Nếu nghiệp vụ yêu cầu audit ghi thành công trước commit, sử dụng transactional outbox trong cùng transaction là một cách phù hợp. Việc publish sự kiện ra hệ thống bên ngoài có thể diễn ra sau commit, kèm retry/idempotency. Không trả success nếu hệ thống đã quyết định **audit là điều kiện bắt buộc** mà việc ghi outbox thất bại.

## 12. SQL: cập nhật có điều kiện và atomicity

Trong PostgreSQL, một cách minh họa atomic batch:

~~~sql
BEGIN;

-- 1. Các ID đã validate, deduplicate và được bind parameter.
-- 2. Caller có permission batch, membership và item policy hợp lệ
--    theo cơ chế server trước khi đến bước ghi.
-- 3. Trong transaction, lock các hàng thuộc tenant đã xác minh.
SELECT id, tenant_id, created_by, status, amount, version
FROM invoices
WHERE id = ANY(:invoice_ids)
  AND tenant_id = :verified_tenant_id
ORDER BY id
FOR UPDATE;

-- Kiểm tra số hàng và policy trên tất cả invoice đã lock.
-- Nếu có một invoice thiếu hoặc Deny: ROLLBACK, KHÔNG UPDATE.

UPDATE invoices
SET status = 'approved',
    version = version + 1
WHERE id = ANY(:invoice_ids)
  AND tenant_id = :verified_tenant_id
  AND status = 'pending'
  AND created_by <> :verified_actor_id
RETURNING id;

-- Nếu số hàng RETURNING không bằng số ID mong đợi:
-- ROLLBACK, không COMMIT một phần.
-- Khi đủ hàng, ghi audit/outbox trong transaction rồi COMMIT.

COMMIT;
~~~

Đây là **phác thảo giao dịch có điều kiện**, không phải script có thể copy chạy nguyên khối. Các bước **kiểm tra kết quả SELECT và RETURNING rồi quyết định COMMIT/ROLLBACK** phải được hiện thực bằng code/SQL transaction thực tế. Ví dụ cũng chưa đưa điều kiện amount/clearance và role version vào UPDATE; những rule đó phải được bảo đảm qua policy evaluator, row locks và cơ chế đồng bộ quyền tương ứng. Nếu không thỏa được, không được coi query là bảo vệ hoàn chỉnh.

### 12.1. Không chuyển UPDATE thành thao tác lọc ngầm

Một câu lệnh:

~~~sql
UPDATE invoices
SET status = 'approved'
WHERE id = ANY(:invoice_ids)
  AND tenant_id = :verified_tenant_id;
~~~

có thể chỉ sửa subset do khác tenant rồi trả về thành công; điều đó **không** tự thỏa hợp đồng atomic all-or-nothing, chưa xét trạng thái pending và quy tắc không tự duyệt. Phải kiểm tra row count, policy, trạng thái và transaction.

### 12.2. Đọc/ghi qua một transaction không giải quyết mọi BOLA

Transaction giúp bảo vệ nhất quán dữ liệu trong database tương ứng. Nếu permission từ IAM, sharing từ relationship service và dữ liệu invoice từ Billing DB, các nguồn có thể thay đổi độc lập. Cần định nghĩa **consistency/freshness contract** và điểm thực thi thích hợp cho từng quyền.

## 13. Partial success: tránh xử lý nhầm và rò rỉ kết quả

Một API partial cần công bố rõ semantics, ví dụ:

~~~json
{
  "requestId": "batch-req-71",
  "processed": [
    { "clientItemKey": "1", "status": "approved" }
  ],
  "notProcessed": [
    { "clientItemKey": "2", "status": "not_processed" }
  ]
}
~~~

**clientItemKey** do client cung cấp để tương quan với item đã gửi, nhưng không phải bằng chứng quyền hay nguồn ID thực. Không trả tên, owner hoặc tenant của item bị Deny. Nếu endpoint có hợp đồng trả ID, chỉ trả đúng ID caller đã đưa vào; không bổ sung metadata không được phép.

### 13.1. Quy tắc partial an toàn

1. Chỉ cho partial mode khi chức năng và tenant policy cho phép.
2. Kiểm tra permission batch trước khi xử lý.
3. Kiểm tra authorization **từng item**, không suy từ item đầu.
4. Không chạy UPDATE đối với item Deny/Indeterminate.
5. Mỗi item có transaction hoặc update điều kiện phù hợp.
6. Ghi kết quả và audit theo từng item hoặc summary có bảo vệ.
7. Thiết kế retry/idempotency tránh xử lý lặp item đã thành công.
8. Không tiết lộ lý do chi tiết của item ngoài scope nếu caller không được biết.

### 13.2. Khi kết quả 207 Multi-Status có phù hợp?

HTTP 207 có nguồn gốc từ WebDAV và một số API dùng để mô tả nhiều kết quả. Một sản phẩm có thể dùng **200 hoặc 207** với body per-item theo hợp đồng rõ, nhưng không có quy tắc bắt buộc mọi partial batch phải dùng 207. Điều quan trọng hơn là **response nhất quán, máy đọc được và không lộ thông tin**, cộng với trạng thái ghi thực tế.

### 13.3. Không bỏ qua hiệu lực của việc lọc item

Nếu caller chỉ được xử lý 1 trong 100 item, hệ thống không được ngầm coi tổng request thành công với 100 item chỉ vì vòng lặp không báo lỗi. Response, audit và metric phải phản ánh **số item được xử lý thật**, tránh gây nhầm lẫn và retry nguy hiểm.

## 14. Batch theo filter: rủi ro lớn hơn mảng ID

Một chức năng bulk có thể nhận:

~~~json
{
  "operation": "archive",
  "filter": {
    "projectId": "P-10",
    "status": "completed"
  }
}
~~~

Khác với danh sách ID cố định, **filter định nghĩa tập item có thể đổi trong lúc xử lý**. Không được cho caller đặt filter **tenantId=T-BETA** để mở quyền nếu assignment chỉ ở T-ALPHA.

### 14.1. Scope trước khi chọn dữ liệu

Backend phải xây dựng query từ **scope được xác minh**, rồi áp dụng filter do client cung cấp trong tập đó:

~~~sql
SELECT t.id
FROM tasks AS t
WHERE t.tenant_id = :verified_tenant_id
  AND t.project_id = :verified_project_id
  AND t.status = 'completed'
  AND t.deleted_at IS NULL
ORDER BY t.id
LIMIT :validated_batch_limit;
~~~

Điều kiện **:verified_project_id** phải là project mà principal được quyền thao tác theo policy, không phải giá trị chưa xác minh từ client. Nếu user được phép nhiều project, cần join membership/relationship hoặc predicate tương đương.

### 14.2. Count, preview và dry run không được làm lộ dữ liệu

Một nút **Preview 4.500 items sẽ thay đổi** có thể tiết lộ số tài nguyên của tenant khác nếu count tính trên toàn database. Preview, count, filter facet và dry-run phải sử dụng **cùng visibility scope** với tác vụ thật.

Một dry-run không gây cập nhật vẫn có thể tiết lộ ID/metadata; nó cần authorization đọc/list tương ứng. Không coi dryRun=true là miễn kiểm tra quyền.

### 14.3. Snapshot vs live filter

Cần đặc tả:

- **Snapshot:** Tập item được chốt tại thời điểm tạo job, rồi revalidate quyền khi xử lý.
- **Live filter:** Worker chạy lại filter tại thời điểm thực thi, tập item có thể khác.

Không dùng snapshot cũ để bỏ qua việc quyền bị thu hồi; không dùng live filter mở rộng tập dữ liệu bất ngờ mà không có hợp đồng và hạn mức.

## 15. Batch GraphQL và API đa lệnh

GraphQL cho phép nhiều field/mutation hoặc sử dụng alias, nhưng **việc gộp request không tạo thêm quyền**.

~~~graphql
mutation {
  first: approveInvoice(id: "I-101") {
    id
    status
  }
  second: approveInvoice(id: "I-201") {
    id
    status
  }
}
~~~

Resolver cho **first** và **second** đều phải kiểm tra subject/action/resource/context cho chính invoice đó. Không chỉ kiểm tra permission trên GraphQL endpoint **POST /graphql**, vì endpoint đó có thể phục vụ nhiều chức năng với độ nhạy cảm khác nhau.

### 15.1. Multi-operation không đương nhiên atomic

GraphQL execution semantics, transaction boundaries và error handling phụ thuộc triển khai. Không tự suy rằng hai mutation trong một request sẽ cùng rollback khi một mutation bị Deny. Nếu sản phẩm hứa atomic, phải thực hiện bằng transaction/workflow có kiểm soát, không chỉ vì cả hai nằm trong cùng HTTP request.

### 15.2. DataLoader và cache

Nếu DataLoader hoặc cache toàn cục trả Invoice I-201 đã load cho principal khác mà không kiểm tra scope, một mutation hoặc query có thể bypass BOLA. Nên scope cache theo request/principal/tenant/version hoặc tái kiểm tra authorization khi dùng kết quả, nhất là với dữ liệu nhạy cảm.

### 15.3. REST batch và GraphQL phải cùng policy

Không để REST single approve có policy đầy đủ nhưng mutation GraphQL approveMany bỏ qua rule **self-approval**, tenant, status hoặc amount. Các đường truy cập nên dùng domain authorization service chung.

## 16. Async batch: job, queue và worker

Nhiều batch quá lớn để hoàn thành trong một HTTP request. API có thể tạo **BatchJob** và trả 202 Accepted, sau đó worker xử lý.

~~~mermaid
flowchart TD
    A["Client yêu cầu batch job"] --> B["API: AuthN và Batch AuthZ"]
    B --> C{"Permit tạo job?"}
    C -- "Không" --> Z["Từ chối, không enqueue"]
    C -- "Có" --> D["Lưu job, actor, tenant, scope, policyVersion"]
    D --> E["Queue / Worker identity"]
    E --> F["Worker xác minh job và quyền hiệu lực"]
    F --> G{"Có Permit phù hợp?"}
    G -- "Không / lỗi" --> H["Chặn hoặc pending_authz"]
    G -- "Có" --> I["Thực thi từng item trong scope"]
    I --> J["Kết quả job và audit"]
~~~

### 16.1. Phân quyền khi tạo job

**job:submit** không đồng nghĩa quyền chạy mọi loại job. API cần xác định operation, active tenant, filter/IDs và quyền chức năng tương ứng. Lưu actorId, loại action, policy version, idempotency key, scope và dữ liệu đầu vào đã được chuẩn hóa từ nguồn tin cậy.

Nếu chưa có Permit batch, không tạo job ở trạng thái **approved** rồi hy vọng worker sẽ tự sửa.

### 16.2. Phân quyền khi worker chạy

Worker có workload credential riêng và có thể có quyền SQL rộng để thao tác nhiều object. Nhưng credential ấy **không chứng minh job được cấp quyền nghiệp vụ**. Worker cần xác minh:

- Job do nguồn tin cậy tạo và chưa bị sửa.
- Actor hoặc delegation có quyền phù hợp theo hợp đồng lúc job chạy.
- Tenant/resource scope được ràng buộc đúng.
- Các item vẫn thỏa điều kiện trạng thái và policy.
- Quyền bị thu hồi hoặc policy mới có hiệu lực đã được xử lý.
- Job không chạy lặp gây side effect.

### 16.3. Quyền tại thời điểm submit hay execute?

Có hai chiến lược:

| Chiến lược | Ý nghĩa | Rủi ro/cách kiểm soát |
|---|---|---|
| **Reauthorize at execution** | Kiểm tra lại quyền và item khi worker bắt đầu/chạm dữ liệu | Phù hợp với quyền có thể bị thu hồi; cần PDP/PIP khả dụng |
| **Delegated authorization snapshot** | Lưu bằng chứng ủy quyền có scope, thời hạn và chính sách rõ | Có nguy cơ quyền bị thu hồi; phải có revoke/expiry và giới hạn phạm vi |

Không có lựa chọn đúng cho mọi tác vụ. Với delete, export PII hoặc cấp quyền admin, thường cần **ủy quyền hiện hành hoặc cơ chế delegate có thể thu hồi**. Không dùng token sống vô hạn để hợp thức hóa job chạy nhiều ngày sau.

### 16.4. Job status, result và download cũng cần quyền

Ngay cả khi tạo job hợp lệ, **GET /jobs/:id**, **GET /jobs/:id/results** hoặc **download report** có thể bị BOLA nếu chỉ kiểm tra jobId. Phải kiểm tra actor/tenant, quyền xem job và quyền đọc file kết quả. Signed URL có thời hạn và phạm vi đúng, tránh link dùng chung không được kiểm soát.

## 17. Retry, idempotency và side effect

Batch API thường dễ bị retry do timeout mạng. Một caller có thể nhận 503 nhưng không biết job hoặc một phần item đã được xử lý chưa.

### 17.1. Idempotency key

Ví dụ key được ràng buộc với:

- Principal ID hoặc workload identity;
- Active tenant;
- Action/batch operation;
- Hash của payload chuẩn hóa;
- Khoảng thời gian hiệu lực và trạng thái hoàn tất.

Nếu cùng key nhưng payload khác, phải trả lỗi rõ ràng, không dùng kết quả cũ. Nếu cùng key và cùng payload, có thể trả lại kết quả đã ghi theo hợp đồng, thay vì thực thi lần hai.

### 17.2. Một key không thay thế permission check

Kẻ gọi có thể biết một idempotency key cũ. API phải bảo đảm key thuộc đúng principal, tenant và operation, và không tiết lộ kết quả job của user khác. Đồng thời cần quy định khi role đã bị thu hồi: có được xem lại kết quả cũ không, được tải file cũ không — đó là các quyết định authorization riêng.

### 17.3. Exactly-once là mục tiêu khó

Với message broker và worker, delivery có thể **at least once**. Thiết kế cần trạng thái job, idempotent operation, deduplication, lock hoặc unique constraint để tránh duyệt/xóa/chi trả lặp. Không tuyên bố “exactly once” nếu chưa có bảo đảm đầu cuối về transaction và side effect.

## 18. Những endpoint và thuộc tính nhạy cảm cần kiểm soát

| Function | Sai lầm thường gặp | Guardrail đề xuất |
|---|---|---|
| Bulk delete | Editor gọi deleteAll từ UI ẩn | Permission delete:batch, object checks, soft-delete/approval phù hợp |
| Batch approve | Approver duyệt luôn invoice tự tạo | SoD theo creator và trạng thái |
| Import users | Import gán role GlobalAdmin | Role target allowlist, tenant, approval |
| Mass update | Client sửa cả ownerId/tenantId | Field allowlist/property-level |
| Bulk export | Viewer export mọi hàng tenant | Collection visibility, export permission và field scope |
| Bulk change classification | Editor hạ confidentiality để đọc | Permission riêng và audit classification |
| Batch share | Dùng quyền share của một document cho nhiều object | Kiểm tra quan hệ từng document |
| Purge old records | Operator xóa dữ liệu chưa đủ điều kiện lưu trữ | Retention policy, approval và object status |
| Async report | JobId bị người khác đoán | Job/read/download authorization |
| Bulk internal API | Workload identity dùng thay quyền caller | Delegation/tenant/action scope rõ |

**Nguyên tắc:** Chức năng batch nhạy cảm cần permission riêng hoặc một chính sách có ý thức tương đương, chứ không được kế thừa ngầm từ quyền xem màn hình hay từ đường single API không tương thích.

## 19. Fail closed khi PDP/PIP hoặc nguồn dữ liệu lỗi

Một batch có thể đang xử lý thì PDP timeout hoặc PIP không trả đủ membership. Phải phân biệt:

| Tình huống | Hành vi |
|---|---|
| AuthN không hợp lệ | Chặn trước batch, thường 401 |
| Caller thiếu quyền batch | Deny cấp function, thường 403 |
| Caller được gọi batch, item không đủ quyền | Atomic: chặn toàn bộ; partial: không xử lý item đó |
| Item thuộc tenant khác | Không đọc/trả/ghi item, response không lộ metadata |
| PDP/PIP không thể quyết định | Không tự Allow; 503 hoặc giữ job pending_authz |
| Resource status/version đổi | Conflict hoặc từ chối cập nhật có điều kiện |
| Audit bắt buộc không ghi được | Tuân thủ hợp đồng fail-safe, không báo success giả |
| Cache Permit cũ sau revoke | Không sử dụng ngoài TTL/consistency contract |

**Fail closed** không bắt buộc mọi lỗi là 403. Đúng hơn là PEP **không thực thi item nào không có Permit hợp lệ**. Deny do policy, Indeterminate do thuộc tính và unavailable do hạ tầng nên có reason code/audit khác nhau.

### 19.1. Sự cố giữa batch partial

Nếu xử lý 30 item thành công rồi PDP lỗi trước item 31, hệ thống partial phải lưu rõ 30 item đã xử lý và không xử lý các item còn lại khi thiếu Permit. Không được trả “tất cả thành công” hoặc tiếp tục với cached Permit không còn hợp lệ.

Với atomic mode, nếu phụ thuộc lỗi trước commit thì toàn transaction phải rollback theo hợp đồng. Nếu batch trải trên nhiều dịch vụ không thể transaction xuyên hệ thống, cần workflow/saga hoặc cơ chế bù trừ được thiết kế, không tuyên bố atomic chỉ vì endpoint gọi một lần.

## 20. Tenant, scope và least privilege

Batch dễ làm khuếch đại quyền khi role có phạm vi rộng. Một role **TenantBulkOperator** nên được gán **ở tenant cụ thể**, không tự có quyền global.

Các kiểm soát:

1. Active tenant và subject membership lấy từ nguồn tin cậy.
2. Resource tenant/project được xác minh từ database.
3. Permission batch và item permission được đánh giá trong cùng scope.
4. Nếu batch chứa nhiều tenant, chỉ cho khi có **chức năng cross-tenant được phê duyệt rõ**, thường thuộc quản trị nền tảng và có kiểm toán tăng cường.
5. Worker dùng credential DB tối thiểu cho loại job, không dùng admin toàn quyền thường trực.
6. Quota, page size và concurrency phù hợp phạm vi resource.
7. Dữ liệu audit/report tách tenant, không để một batch lộ tổng số object tenant khác.

### 20.1. Tránh “gộp quyền” giữa tenant

Một principal có Approver ở T-ALPHA và Viewer ở T-BETA không thể ghép hai assignment thành Approver của T-BETA. Batch endpoint phải ràng buộc quyền với **tenant của từng invoice**, không chỉ kiểm tra rằng principal “có Approver ở đâu đó”.

### 20.2. Không tin filter từ client là toàn bộ scope

Một filter **projectId=P-10** có thể không thuộc tenant active của user. Backend phải xác minh projectId và tenant association; không chỉ gắn projectId vào query rồi tin rằng filter nhỏ là an toàn.

## 21. Audit và quan sát batch authorization

Một sự kiện audit batch cần liên kết giữa yêu cầu cấp chức năng và các item cụ thể.

| Trường | Ví dụ | Mục đích |
|---|---|---|
| requestId / jobId | req-batch-201 | Liên kết HTTP, worker, DB |
| actorId / workloadId | U-17 / billing-batch-worker | Ai yêu cầu và ai xử lý |
| batchAction | invoice:approve:batch | Quyền cấp chức năng |
| itemAction | invoice:approve | Quyền áp dụng từng object |
| verifiedTenantId | T-ALPHA | Scope đáng tin |
| requestedCount | 3 | Kích thước yêu cầu |
| approved/denied/unavailable counts | 1/1/1 | Tóm tắt quyết định |
| executionMode | atomic hoặc partial | Hợp đồng |
| executionOutcome | blocked/partial/completed | Side effect thực tế |
| policyVersion | v13 | Phiên bản thực tế đánh giá |
| idempotencyKeyHash | hash hoặc reference | Correlation không lộ secret |
| failureReason | NO_BATCH_PERMISSION | Chẩn đoán nội bộ |

Ví dụ audit một batch bị chặn toàn bộ:

~~~json
{
  "requestId": "req-batch-201",
  "actorId": "U-17",
  "batchAction": "invoice:approve:batch",
  "verifiedTenantId": "T-ALPHA",
  "requestedCount": 2,
  "executionMode": "atomic",
  "executionOutcome": "blocked",
  "reasonCode": "ITEM_NOT_AUTHORIZED",
  "affectedCount": 0,
  "policyVersion": "v13"
}
~~~

Không ghi access token, password, toàn bộ nội dung invoice hay dữ liệu cá nhân không cần thiết. Nếu cần audit item-level, lưu trong kho có kiểm soát truy cập và retention rõ.

### 21.1. Metric cần theo dõi

- Số request batch theo action/tenant/role scope.
- Tỷ lệ **batch-level Deny** so với **item-level Deny**.
- Số item yêu cầu, được xử lý, bị từ chối, lỗi và retry.
- Batch latency, transaction duration, lock wait và deadlock.
- Queue backlog, job age và retry/idempotency conflict.
- Tỷ lệ PDP/PIP timeout, policy version drift và stale permission.
- Tỷ lệ bulk action vượt quota hoặc kích thước tối đa.
- Số lần request chứa ID ngoài tenant hoặc thay đổi ID không hợp lệ.

Không tự suy rằng tất cả batch bị Deny là tấn công; nó có thể do UI gửi dữ liệu lỗi thời hoặc nghiệp vụ thay đổi. Kết hợp metric, audit và event để điều tra.

## 22. Các lỗi triển khai thường gặp

### Lỗi 1: Chỉ kiểm tra authentication

~~~ts
// SAI: Đăng nhập hợp lệ là đủ để chạy chức năng bulk.
app.post("/api/documents/bulk-delete", requireAuthentication,
  async (req, res) => {
    await documents.deleteMany(req.body.ids);
    res.sendStatus(204);
  }
);
~~~

Sửa bằng kiểm tra permission **document:delete:batch**, tenant và quyền delete từng object, rồi thực thi có điều kiện.

### Lỗi 2: Chỉ kiểm tra chức năng batch

User có invoice:approve:batch nhưng gửi cả hóa đơn tenant khác. Nếu handler chỉ kiểm tra quyền batch rồi update tất cả IDs, vẫn là BOLA.

### Lỗi 3: Chỉ kiểm tra item đầu tiên

Item đầu hợp lệ, các item sau bị cấm. Permission của item đầu không áp dụng cho những ID còn lại.

### Lỗi 4: Dùng “ít nhất một Permit” cho toàn batch

Hàm some() trên kết quả policy có thể biến một Permit thành quyền xử lý 99 item bị Deny. Atomic phải kiểm tra **tất cả**, partial chỉ xử lý subset được Permit.

### Lỗi 5: Batch action được chọn tùy ý

Một API nhận operationName và gọi hàm nội bộ theo tên từ input, chỉ kiểm tra một permission batch chung. Cần allowlist và policy riêng cho từng operation, không gọi trực tiếp các hàm quản trị tùy ý.

### Lỗi 6: Tin tenantId/roleId/ownerId do client gửi

Nhập role hàng loạt với targetRole=GlobalAdmin hay invoiceIds từ tenant khác có thể dẫn tới leo thang quyền. Source scope và role target phải được xác minh ở server.

### Lỗi 7: Báo atomic nhưng đã ghi một phần

Code dùng vòng lặp UPDATE rồi phát hiện item cuối bị Deny và trả 403. Những UPDATE trước đó vẫn đã commit. Cần transaction/rollback hoặc workflow theo semantics đã định.

### Lỗi 8: Partial response làm lộ object ngoài tenant

Response ghi “I-201 là hóa đơn của T-BETA do Chi tạo”. Caller không có quyền biết thông tin đó. Dùng status chung và không đưa metadata ngoài quyền.

### Lỗi 9: Worker tin job từ queue

Một kẻ có khả năng đưa job payload vào queue hoặc sửa jobId có thể khiến worker dùng service credential rộng để xử lý ID ngoài scope. Worker phải xác minh job, actor/delegation, tenant và item policy.

### Lỗi 10: Retry không idempotent

Client timeout và gửi lại, khiến một invoice được duyệt hoặc một khoản tiền được xử lý hai lần. Thiết kế idempotency cho action nghiệp vụ và job.

### Lỗi 11: Chỉ bảo vệ REST nhưng quên GraphQL/import/export

Một GraphQL mutation approveMany hoặc CSV import dùng service khác có thể bỏ qua policy. Map mọi entry point vào cùng domain authorization.

### Lỗi 12: Chỉ giới hạn page size mà không giới hạn quyền

maxItems=100 giúp chống quá tải nhưng 100 ID khác tenant vẫn phải Deny.

### Lỗi 13: Cache quyền theo batch ID đơn thuần

Cached Permit của U-17 trên [I-101] không được dùng cho U-29, action delete hoặc batch có thêm I-201. Key và TTL cần đầy đủ subject/action/scope/resource/policy version, có cơ chế revoke.

### Lỗi 14: Đổi policy mà quên job đang chờ

Một policy mới cấm xuất confidential nhưng job tạo trước đó vẫn chạy theo policy cũ. Cần contract reauthorization và policyVersion tối thiểu cho action nhạy cảm.

## 23. Ma trận kiểm thử batch function

Dùng fixtures U-17, U-29, U-34 và I-101/I-102/I-103/I-104/I-201 từ phần 6. Với atomic mode, mọi item phải được Permit và đủ điều kiện trước khi có bất kỳ UPDATE nào. Với partial mode, chỉ item được Permit được xử lý.

| # | Tình huống | Kết quả mong đợi |
|---|---|---|
| 1 | Caller chưa xác thực gửi batch approve | Chặn, không UPDATE |
| 2 | U-29 Viewer gọi batch approve | Deny cấp function |
| 3 | U-17 Approver single nhưng bị thu hồi quyền batch | Không gọi batch, single vẫn theo policy riêng |
| 4 | U-17 có quyền batch, gửi [I-101] | Permit khi item thỏa các điều kiện |
| 5 | U-17 gửi [I-101, I-102] ở atomic mode | Chặn toàn bộ do tự duyệt I-102 |
| 6 | U-17 gửi [I-101, I-201] atomic | Chặn toàn bộ do cross-tenant |
| 7 | U-17 gửi [I-101, I-103] atomic | Chặn toàn bộ do I-103 đã paid |
| 8 | U-17 gửi [I-101, I-104] atomic | Chặn toàn bộ do hạn mức amount |
| 9 | U-17 gửi [I-101, I-102] partial được cho phép | Chỉ I-101 được xử lý |
| 10 | U-17 gửi [I-101, I-201] partial | Không sửa I-201; không tiết lộ metadata |
| 11 | Không có một ID nào hợp lệ | Không side effect |
| 12 | Danh sách ID rỗng | Validation error, không xử lý |
| 13 | Danh sách > giới hạn đã duyệt | Reject hoặc cơ chế job riêng theo hợp đồng |
| 14 | ID không đúng định dạng | Validation error |
| 15 | ID bị lặp [I-101, I-101] | Reject/dedup đúng thiết kế, không xử lý hai lần |
| 16 | Body gửi tenantId=T-BETA | Không dùng để mở scope |
| 17 | Body gửi actorRole=Admin | Không nâng quyền |
| 18 | Body gửi force=true hoặc skipAuthorization=true | Không bỏ qua rule |
| 19 | User có Approver T-ALPHA và Viewer T-BETA | Không gộp thành Approver T-BETA |
| 20 | TenantAdmin A cố chạy admin bulk delete B | Deny |
| 21 | Request batch thiếu permission chức năng nhưng mỗi item có quyền | Deny cấp function theo model đã chọn |
| 22 | Caller có quyền batch nhưng thiếu quyền trên một item | Không xử lý item đó |
| 23 | Một item bị xóa trước khi lock trong atomic mode | Không tự thành công một phần |
| 24 | Một item chuyển pending → paid giữa check và update | Conditional write/transaction chặn |
| 25 | Role/membership bị thu hồi khi job đang chờ | Reauthorization theo contract |
| 26 | PDP timeout trước batch-level decision | Không enqueue/UPDATE |
| 27 | PDP timeout khi đang đánh giá item thứ hai | Atomic rollback hoặc partial dừng an toàn |
| 28 | PIP thiếu createdBy hoặc tenantId | Không tự Permit |
| 29 | PDP dùng policy version cũ có Permit rộng hơn | Minimum version/freshness policy phát hiện |
| 30 | Transaction gặp conflict sau một UPDATE | Rollback toàn bộ atomic batch |
| 31 | Audit outbox bắt buộc không ghi được | Không commit thành công nếu policy yêu cầu |
| 32 | SQL update chỉ theo ID bỏ tenant/status | Security test phát hiện |
| 33 | GraphQL approveMany bỏ qua domain policy | Test phát hiện bypass |
| 34 | GraphQL có hai mutation, một Deny | Không coi cả hai Permit; semantics transaction rõ |
| 35 | Worker nhận job giả tenant hoặc đổi IDs | Không xử lý ngoài job scope tin cậy |
| 36 | Export filter làm lộ dữ liệu tenant khác | Chặn/giới hạn trước truy vấn/xuất |
| 37 | Preview count gồm item không được xem | Không lộ số lượng ngoài scope |
| 38 | Job status/result xem bằng jobId của user khác | Deny object-level |
| 39 | Job download URL phát cho user không được phép | Không cấp URL, scope/expiry đúng |
| 40 | Retry cùng idempotency key và payload | Không chạy lại side effect |
| 41 | Cùng key nhưng payload khác | Conflict, không dùng kết quả cũ |
| 42 | Key của U-17 được U-29 gửi lại | Không lộ kết quả và không dùng chéo |
| 43 | Batch partial có 30 item thành công rồi PIP lỗi | Dừng item còn lại, ghi kết quả đã thực thi |
| 44 | Batch atomic trả 403 nhưng I-101 đã approved | FAIL: vi phạm atomicity |
| 45 | Batch trả 403 nhưng enqueue job đã được phê duyệt | FAIL: side effect trước quyền |
| 46 | Role batch bị revoke nhưng cache Permit còn | Không dùng ngoài hiệu lực revocation |
| 47 | Report-worker dùng credential DB rộng | Vẫn kiểm tra job, item scope và dữ liệu |
| 48 | Audit batch bị chặn | Ghi actor/action/count/mode/reason/version |
| 49 | List/search/export có query thiếu visibility predicate | Không lộ object ngoài scope |
| 50 | Import members cho phép target role=GlobalAdmin trái quyền | Chặn và không tạo assignment |

### 23.1. Kiểm thử cấp chức năng và cấp item riêng

Cần có ít nhất ba nhóm test:

**Nhóm A – function-level:** Ai có quyền gọi endpoint batch? Role/scope/method/action có đúng không? Viewer có gọi được admin function không? Permission batch có bị bỏ qua ở GraphQL hoặc worker không?

**Nhóm B – object-level:** Trong batch hợp lệ, item nào thuộc tenant khác, owner khác, đã paid hoặc bị chia sẻ/permission thu hồi? Có item nào bị thực thi trái quyền không?

**Nhóm C – execution semantics:** Khi item lỗi giữa chừng, hệ thống có rollback đúng atomic không, partial có chỉ xử lý subset được Permit không, retry có gây trùng không, audit/response có phản ánh sự thật không?

### 23.2. Ví dụ kiểm thử tích hợp

~~~ts
describe("Batch invoice approval authorization", () => {
  it("blocks viewer from invoking batch function", async () => {
    const before = await db.getInvoiceStatus("I-101");
    const res = await request(app)
      .post("/api/invoices/batch-approve")
      .set("Authorization", "Bearer TEST_TOKEN_U29")
      .send({ invoiceIds: ["I-101"] });

    expect(res.status).toBe(403);
    expect(await db.getInvoiceStatus("I-101")).toBe(before);
  });

  it("rolls back entire atomic batch when one item is forbidden", async () => {
    const before101 = await db.getInvoiceStatus("I-101");
    const before102 = await db.getInvoiceStatus("I-102");

    const res = await request(app)
      .post("/api/invoices/batch-approve")
      .set("Authorization", "Bearer TEST_TOKEN_U17")
      .send({ invoiceIds: ["I-101", "I-102"] });

    expect(res.status).toBe(403);
    expect(await db.getInvoiceStatus("I-101")).toBe(before101);
    expect(await db.getInvoiceStatus("I-102")).toBe(before102);
  });

  it("does not approve a cross-tenant item", async () => {
    const before = await db.getInvoiceStatus("I-201");
    const res = await request(app)
      .post("/api/invoices/batch-approve")
      .set("Authorization", "Bearer TEST_TOKEN_U17")
      .send({ invoiceIds: ["I-101", "I-201"] });

    expect([403, 404]).toContain(res.status);
    expect(await db.getInvoiceStatus("I-201")).toBe(before);
  });
});
~~~

**TEST_TOKEN_U17/U29** là placeholders cho fixture test được phép; test runner phải dùng session/credential test. Nên kiểm tra thêm **I-101 không đổi** trong ca atomic cross-tenant, và đảm bảo worker/queue không có job đã được tạo trái phép.

## 24. Tình huống thực hành: import và bulk role assignment

Một ứng dụng SaaS cho TenantRoleManager của T-ALPHA import danh sách thành viên và role từ CSV. File chứa:

~~~text
userId,tenantId,role
U-91,T-ALPHA,Viewer
U-92,T-ALPHA,Editor
U-93,T-BETA,TenantAdmin
U-94,T-ALPHA,GlobalAdmin
~~~

Backend chỉ kiểm tra người gọi có role **TenantRoleManager**, sau đó dùng service account tạo mọi assignment.

**Câu hỏi:**

1. Đây là BFLA, BOLA hay property-level authorization nếu API chấp nhận cả bốn dòng?
2. Permission batch và item nào phải có?
3. Những thuộc tính nào phải lấy từ nguồn server thay vì CSV?
4. Khi gặp U-93 và U-94, nên xử lý atomic và partial thế nào?
5. Nếu import chạy trong worker sau 30 phút, cần kiểm tra gì?
6. Audit cần ghi gì để giải thích hành động?
7. Đề xuất ít nhất năm test âm tính để ngăn leo thang quyền.

### Gợi ý đáp án

**1. Nhiều lớp:** Nếu caller không có quyền import mà vẫn gọi được là BFLA. Nếu role manager T-ALPHA gán role cho user/tenant B là BOLA hoặc sai scope. Nếu tự cấp GlobalAdmin qua trường CSV là lỗi authorization ở thuộc tính role target và chức năng cấp quyền.

**2. Permissions:** **member:import:tenant** cho chức năng; **role:assign:tenant** cho từng assignment, kèm kiểm tra role target thuộc allowlist và người nhận có membership hợp lệ. Nếu cần role đặc quyền, dùng workflow phê duyệt riêng.

**3. Dữ liệu tin cậy:** Actor identity và tenant scope phải được server xác minh. CSV chỉ là yêu cầu nhập; tenantId, target role, membership và giới hạn người nhận đều phải được kiểm chứng.

**4. Atomic/partial:** Atomic mode chặn toàn bộ nếu có dòng sai. Partial mode có thể xử lý hai dòng hợp lệ U-91/U-92, không tạo assignment của U-93/U-94; response không lộ dữ liệu tenant B.

**5. Worker:** Xác minh job source, tenant scope, permission hiện hành hoặc delegation có thời hạn, policy version, idempotency và quyền của workload.

**6. Audit:** Actor, jobId, action, tenant, số dòng, role target, thành công/từ chối, reasonCode, policy version và người duyệt nếu có, bảo vệ PII.

**7. Test:** Viewer gọi import, CSV tenant B, GlobalAdmin target, actor tự nâng quyền, role vừa revoke, user không phải member, partial leak, duplicate job retry, policy service timeout.

## 25. Checklist bảo vệ batch function

- [ ] Batch function được định danh bằng action/permission rõ ràng, không dựa vào tên URL hay UI.
- [ ] Caller phải có quyền sử dụng chức năng batch trong tenant/scope phù hợp.
- [ ] Mọi item có quyết định authorization riêng hoặc predicate dữ liệu được chứng minh tương đương.
- [ ] Role RBAC kết hợp owner, project, tenant, status, classification và rule ABAC khi cần.
- [ ] Client không tự tạo quyền bằng tenantId, role, force, allow hoặc tên hàm.
- [ ] Input có giới hạn kích thước, định dạng ID, số phần tử, duplicate và quota.
- [ ] Batch-by-filter tạo tập item từ scope đáng tin trước khi áp filter của client.
- [ ] All-or-nothing/partial success được định nghĩa rõ, không tự đổi mode.
- [ ] Atomic có transaction/rollback thực sự; partial không thao tác item Deny.
- [ ] Response và preview không tiết lộ ID/owner/tenant ngoài quyền.
- [ ] SQL UPDATE/DELETE ràng buộc tenant, status, owner/relation và version khi phù hợp.
- [ ] Không có side effect trước khi có Permit phù hợp, kể cả enqueue job.
- [ ] TOCTOU, attribute freshness, revoke và policy version drift được xử lý.
- [ ] PDP/PIP unavailable không làm batch fail open.
- [ ] REST, GraphQL, import, export, bulk, background worker dùng cùng domain policy.
- [ ] Worker xác minh job source, actor/delegation, workload identity và scope.
- [ ] Job status, result và download được phân quyền riêng theo object.
- [ ] Có idempotency khi retry và xử lý message delivery trùng.
- [ ] Audit có actor/action/tenant/mode/item counts/decision/policyVersion và correlation IDs.
- [ ] Kiểm thử BFLA, BOLA, property-level, cross-tenant, mixed batch và xung đột transaction.
- [ ] Kiểm tra DB, queue, output file và audit sau Deny, không chỉ HTTP status.
- [ ] Trước khi phát hành, review policy và permission change ảnh hưởng tới hàng loạt item.

## Ghi nhớ

**Batch function làm tăng phạm vi và tác động của một lần gọi, nên authorization phải diễn ra ở cả cấp chức năng lẫn cấp từng đối tượng.** Một user có quyền thao tác một invoice chưa chắc có quyền chạy batch, và một người được gọi batch cũng không tự được thao tác mọi invoice. Thiết kế đúng cần **subject – action – resource – context**, scoped RBAC, ABAC/SoD theo item, lựa chọn rõ **atomic hoặc partial**, kiểm tra ở server và tại điểm ghi, idempotency cho retry, bảo vệ worker/job và audit. Khi thiếu Permit hợp lệ cho chức năng hoặc item, PEP không được thực hiện hành động trái quyền; đặc biệt cần kiểm tra cross-tenant, side effect và batch chạy qua nhiều đường API.
