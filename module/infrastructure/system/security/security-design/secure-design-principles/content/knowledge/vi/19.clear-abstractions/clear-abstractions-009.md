# Kiểm thử abstraction không thể bị lạm dụng trong thiết kế an toàn

Một nhóm phát triển xây lớp `DocumentService` để che truy vấn database. Code gọi chỉ cần `getDocument(id)`, vì vậy nhóm tin rằng đã “đóng gói” việc truy cập tài liệu. Tuy nhiên, nếu người dùng của tenant A biết ID tài liệu tenant B, phương thức này có thể trả dữ liệu của B mà không kiểm tra quyền. **Abstraction có thể rõ về cú pháp nhưng vẫn sai về ranh giới bảo mật.**

Một nhóm khác xây `FileExportService` với tham số `destination: string`. Ý định ban đầu là xuất báo cáo ra kho riêng tư, nhưng một caller sửa `destination` thành bucket công khai; service sử dụng credential có quyền rộng và vô tình trở thành **confused deputy** (thành phần có đặc quyền bị mượn để làm việc ngoài quyền caller). Những lỗi như vậy không giải quyết được chỉ bằng đổi tên lớp hoặc thêm tài liệu hướng dẫn “đừng truyền giá trị sai”.

Trong chương **Clear abstractions** của module **Secure Design Principles**, **“Kiểm thử abstraction không thể bị lạm dụng”** là cách biến một giao diện dễ hiểu thành **hợp đồng bảo mật có thể xác minh**: đầu vào nào được chấp nhận, ai có quyền thực hiện, trạng thái nào hợp lệ, tác dụng phụ nào được phép, xử lý ra sao khi lỗi và những đường nào không thể đi vòng. Bài học liên hệ trực tiếp với **least privilege, secure defaults, fail secure, defense in depth, trust boundaries và attack surface reduction**, giúp đánh giá quyết định kiến trúc trước triển khai.

**Mục tiêu học tập:** giải thích thế nào là một security abstraction an toàn; mô hình hóa security invariants và misuse cases; phân biệt lỗi giao diện với lỗi implementation/credential; xây negative tests, property-based, stateful và fault-injection tests; kiểm chứng quyền hiệu dụng ở DB/storage/worker; và ghi nhận các bảo đảm cùng giới hạn của abstraction trong ADR.

## 1. “Abstraction không thể bị lạm dụng” nghĩa là gì?

**Abstraction** là cách cung cấp một hợp đồng đơn giản hơn cho chức năng phức tạp, đồng thời che các chi tiết không cần thiết với caller. Ví dụ:

- `AuthorizationService.canRead(actor, resource)` che mô hình policy nội bộ.
- `TenantRepository.findById(context, id)` che cách đặt tenant scope vào SQL.
- `PrivateExport.create(request)` che chi tiết worker, queue và object storage.
- `VerifiedWebhook.parse(rawRequest)` che bước xác minh nguồn, thời hạn và định dạng.

Một **security abstraction** tốt không chỉ giúp code dễ gọi; nó khiến việc sử dụng đúng **trở thành cách sử dụng tự nhiên**, việc vi phạm điều kiện bảo mật **bị từ chối hoặc khó biểu đạt**, và người gọi không phải nhớ một danh sách các bước bí mật dễ bị quên.

Ví dụ `approveOrder(orderId)` có thể quá thiếu ngữ cảnh khi caller không biết phải kiểm tra role, tenant, hạn mức và trạng thái ở đâu. Một abstraction tốt hơn có thể **tự lấy principal đã xác minh**, kiểm tra quyền, khóa hoặc xác minh phiên bản của đơn hàng và chỉ commit trạng thái sau khi tất cả điều kiện thỏa.

Tuy nhiên, câu “**không thể bị lạm dụng**” là **mục tiêu thiết kế trong một threat model xác định**, không phải bảo đảm tuyệt đối trong mọi môi trường. Không một bộ test hữu hạn nào chứng minh được hệ thống không có lỗi, đặc biệt nếu một principal có thể trực tiếp dùng DB superuser, thay code, tắt policy hoặc chiếm control plane. Mỗi khẳng định phải nói rõ **ai là attacker, họ kiểm soát được gì, quyền nào nằm ngoài phạm vi và bằng chứng nào đã được kiểm tra**.

### Phân biệt bốn thuộc tính

| Thuộc tính | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Dễ hiểu** | Caller có biết đúng trách nhiệm của API không? | `releaseApprovedReport` nêu rõ chỉ phát hành bản đã duyệt |
| **Khó dùng sai** | API có loại bỏ tham số nguy hiểm hoặc trạng thái bất hợp lệ không? | Không nhận `skipAuth: boolean` từ caller |
| **Cưỡng chế bảo mật** | Implementation có thật sự chặn hành động trái quyền không? | Tìm document trong tenant đã xác minh và kiểm tra object policy |
| **Có thể kiểm chứng** | Có test, bằng chứng runtime và giới hạn rõ không? | Test đổi tenant, role, race, retry, lỗi policy và quyền DB |

Một tên hàm hay hoặc kiểu TypeScript đẹp chưa tạo bảo đảm bảo mật nếu tầng thực thi vẫn cho caller đi vòng, nếu tài khoản DB quá quyền hoặc nếu dữ liệu đầu vào có thể giả mạo bằng những đường khác.

## 2. Từ “happy path” sang hợp đồng bảo mật

**Functional contract** thường mô tả input/output và kết quả thành công. **Security contract** phải bổ sung những điều kiện **không được xảy ra**, gồm cả lỗi và tác dụng phụ.

Xét `DocumentExport.requestExport`. Một contract có thể nêu:

| Thành phần contract | Câu hỏi phải trả lời |
| --- | --- |
| **Principal** | Ai là caller? Danh tính được xác thực ở đâu? |
| **Tenant/context** | User có quyền ở tenant nào? Context đến từ nguồn đáng tin nào? |
| **Action** | `document.export` khác `document.read` thế nào? |
| **Resource** | Document nào, owner nào, trạng thái/version nào? |
| **Input validation** | Format, output fields, destination, file size được giới hạn thế nào? |
| **Authorization** | Quyết định ở đâu? Có bị bỏ qua ở worker, API cũ hay download không? |
| **Effects** | Job, DB write, email, object storage và log có thể được tạo khi nào? |
| **Failure** | PDP timeout, context thiếu, DB lỗi, job retry thì có phát hành không? |
| **Observability** | Ghi nhận audit thế nào mà không lộ secret/dữ liệu? |
| **Revocation** | Quyền bị thu hồi sau khi tạo job thì xử lý theo chính sách nào? |

### Một contract có thể phát biểu bằng bất biến

> **CA-01 — Không lẫn danh tính:** Không thể tự tạo `VerifiedContext` chỉ bằng cách truyền `userId`, `tenantId` hoặc role từ client.

> **CA-02 — Không truy cập chéo phạm vi:** Caller của tenant A không đọc/ghi/xuất dữ liệu tenant B qua abstraction hay qua đường phụ, trừ quyền chia sẻ được cấp tường minh.

> **CA-03 — Không side effect trước quyền:** Khi authorization bị từ chối hoặc không thể xác định, không có job, file công khai, email hay thay đổi dữ liệu nhạy cảm.

> **CA-04 — Không quyền thực thi dư thừa:** Credential của abstraction chỉ có quyền cần thiết; caller không được mượn quyền toàn cục bằng cách đổi tham số.

> **CA-05 — Không mất context qua async:** Job giữ scope, actor, action, tài nguyên và điều kiện hiệu lực; retry/worker khác không tự tạo quyền mới.

> **CA-06 — Không chấp nhận trạng thái sai:** Không thể chuyển `DRAFT → RELEASED` nếu thiếu kiểm tra trạng thái, điều kiện phê duyệt hoặc nội dung đã thay đổi sau duyệt.

> **CA-07 — Lỗi bảo vệ hệ thống:** Khi thiếu context, policy lỗi, kết quả `Indeterminate` hoặc metadata bất hợp lệ, abstraction không chuyển sang nhánh quyền rộng.

> **CA-08 — Không đường đi vòng:** Mọi đường tạo cùng dữ liệu/side effect đều chịu policy tương ứng, kể cả route legacy, cron, RPC, batch, worker và storage.

### Security contract cần nói rõ giới hạn

Một `SafeSqlClient` có thể bảo đảm **parameter binding**, nhưng không thể tự quyết định người gọi có quyền xem hợp đồng nào. Một `EncryptedStore` có thể bảo đảm **mã hóa khi lưu**, nhưng không tự ngăn API trả plaintext cho người không có quyền. Không nên đặt tên `SecureRepository` rồi ngầm cho rằng mọi vấn đề confidentiality, integrity và availability đã được xử lý.

**Nguyên tắc:** mỗi abstraction nên nêu **điều nó cưỡng chế**, **điều phải được cưỡng chế ở lớp khác**, **điều kiện giả định**, và **các phép thử đủ sức phát hiện vi phạm hợp đồng**.

## 3. Xác định ai có thể lạm dụng abstraction

Một abstraction an toàn với developer gọi đúng API chưa chắc an toàn khi gặp actor cố tình đổi request hoặc một service đã bị chiếm.

| Actor/đường lạm dụng | Năng lực giả định | Kịch bản nên kiểm thử |
| --- | --- | --- |
| **Người dùng đã login** | Sửa ID, role, body, header, thứ tự request | IDOR/BOLA, fake admin, bypass bước phê duyệt |
| **User đa tenant** | Chuyển active tenant; role khác nhau theo tenant | Cache permission của A áp sang B |
| **Partner/webhook producer** | Gửi payload đúng schema nhưng sai ngữ nghĩa hoặc replay | Tự khai `approved=true`, sai trạng thái |
| **Producer queue** | Đẩy job ID/tenant hoặc message đã sửa | Worker dùng quyền lớn xử lý dữ liệu khác tenant |
| **Worker bị chiếm** | Dùng credential, mạng, secret và filesystem của worker | Đọc DB hoặc bucket vượt phạm vi |
| **Developer tích hợp** | Gọi API sai thứ tự, bỏ check, truyền đối số nguy hiểm | Đường bình thường vô tình đi vòng policy |
| **Dependency/parser** | Nhận tệp chưa tin cậy, có lỗi giải mã | Xử lý file lớn/quá sâu, thay control flow |
| **Support/operator/pipeline** | Có quyền tạo role, deploy hoặc sửa mapping | Bỏ guard qua control plane và backup |

Threat model phải phân biệt **misuse vô tình** và **abuse cố ý**. API tiện cho developer nên ngăn lỗi thông thường, nhưng chống actor độc hại còn cần **hạn chế quyền thật tại DB, storage, network và control plane**. Một static type không đáng tin nếu request JSON được ép kiểu bằng `as VerifiedContext` mà không có kiểm chứng runtime.

### Đặt ranh giới tin cậy trên đường gọi

```mermaid
flowchart TD
    U["Client: JSON, headers, resource IDs chưa tin"] --> B["API entry / identity verifier"]
    B --> M["Tenant membership / verified context"]
    M --> A["Secure abstraction: contract + authorization"]
    A -->|"Permit"| DB[("Scoped repository / DB policy")]
    A -->|"Permit"| J["Trusted job registry"]
    A -->|"Deny hoặc lỗi"| D["Không side effect"]
    J --> W["Worker kiểm tra scope và state"]
    W --> S[("Private storage / IAM")]
    OPS["Control plane / IAM"] --> DB
    OPS --> W
```

Trên sơ đồ, mọi mũi tên đổi **độ tin cậy hoặc quyền** phải được review. Nếu developer có thể gọi trực tiếp `dbAdmin.query` hoặc `storage.putPublic` từ route mới, abstraction ở giữa **không phải điểm cưỡng chế bắt buộc**. Nếu worker có quyền toàn cục, một lỗ hổng bên trong abstraction có thể tạo phạm vi ảnh hưởng rộng hơn hợp đồng.

## 4. Phân biệt “ít tham số” với “ít quyền”

Một API ít tham số chưa chắc an toàn. Ví dụ:

```ts
// Dễ gọi nhưng quá thiếu ngữ cảnh bảo mật:
await exports.create(reportId);

// Nguy hiểm hơn: caller kiểm soát các lựa chọn đặc quyền:
await exports.create(reportId, {
  tenantId: request.body.tenantId,
  approved: request.body.approved,
  destinationBucket: request.body.destinationBucket,
  skipAuthorization: request.body.skipAuthorization
});
```

Abstraction tốt nên **không cho caller bình thường chọn những giá trị thuộc thẩm quyền backend**, và không bắt caller phải “nhớ” đặt flag an toàn. Đối số nên là **yêu cầu nghiệp vụ** (ví dụ ID, loại output được phép) chứ không phải **quyết định chính sách** (role, tenant đã xác thực, bỏ authorization, quyền KMS, destination raw).

**Ít tham số** giúp dễ hiểu nhưng không đồng nghĩa **ít quyền**. Một hàm `exportAll()` không nhận tham số vẫn nguy hiểm nếu credential cho phép đọc mọi tenant. Ngược lại, nhiều tham số có kiểu rõ cho `actor`, `resource`, `purpose` có thể giúp bảo mật hơn khi được kiểm chứng đúng nguồn.

### Phân loại đối số

| Đối số | Caller thường có thể cung cấp? | Ai xác minh hoặc quyết định? |
| --- | --- | --- |
| Document ID | Có, như resource selector | Backend kiểm tra tồn tại, tenant, quyền object |
| Desired format | Có, nhưng phải từ danh sách cho phép | Backend kiểm tra loại output/field |
| Tenant selector | Có thể, như ý định làm việc | Backend đối chiếu membership |
| Principal identity | Không được tự xác nhận | Identity verifier/phiên đã xác thực |
| `approved` hoặc `isAdmin` | Không làm authority | Policy/approval workflow |
| Destination bucket/key | Thường không cho URL/key tùy ý | Storage adapter + policy + scope |
| IAM role/KMS grant | Không dành cho caller nghiệp vụ | Control plane có quyền và audit |
| Audit suppression | Không | Quy trình vận hành riêng nếu thực sự có ngoại lệ |

Một cách giảm bề mặt tấn công là **loại bỏ hẳn các cờ nhạy cảm** ra khỏi API công khai và giữ hành động admin/override trong **giao diện riêng, danh tính riêng, permission riêng**.

## 5. Thiết kế constructor, kiểu dữ liệu và đường đi an toàn

Ngôn ngữ lập trình có type system có thể giúp một số trạng thái không hợp lệ **khó biểu đạt hơn ở compile time**. Nhưng **compile-time types không tự xác thực dữ liệu ở runtime**; một token giả, JSON từ Internet hoặc dữ liệu DB lỗi vẫn phải được kiểm tra thực tế.

### 5.1. Không cho bất kỳ caller nào tự tạo “verified context”

Mẫu TypeScript dưới đây minh họa **module che constructor**, chỉ xuất hàm tạo context sau khi xác thực. Đây là biện pháp giảm lỗi khi phát triển, **không phải security boundary chống code độc hại đang chạy trong cùng process**: TypeScript không có kiểm soát access runtime mạnh và có thể bị vượt bằng `as any`, JavaScript thuần hoặc sửa implementation.

```ts
// trusted-context.ts — mô tả ý tưởng, không phải thư viện có sẵn
const verifiedBrand: unique symbol = Symbol("verified-tenant");

export type VerifiedTenantContext = Readonly<{
  principalId: string;
  tenantId: string;
  membershipVersion: number;
  [verifiedBrand]: true;
}>;

type Principal = Readonly<{ id: string }>;

// Không export factory tùy ý; service tin cậy sở hữu validation.
export async function resolveVerifiedTenant(
  principal: Principal,
  selector: string
): Promise<VerifiedTenantContext | null> {
  const membership = await memberships.findActive(principal.id, selector);
  if (!membership) return null;
  return Object.freeze({
    principalId: principal.id,
    tenantId: membership.tenantId,
    membershipVersion: membership.version,
    [verifiedBrand]: true as const
  });
}
```

Với TypeScript, ký hiệu brand giúp **phát hiện một số lời gọi sai trong code đã type-check**, còn tính đúng đắn của context phụ thuộc implementation của `memberships.findActive`, dữ liệu membership và cơ chế xác thực `Principal`. **Không nên deserialize JSON rồi ép `as VerifiedTenantContext`**. Không nên export `unsafeContextFromHeader` và cho mọi service dùng trừ khi đó là helper thử nghiệm không nằm trong đường production.

### 5.2. Chỉ bộc lộ nghiệp vụ cần thiết

```ts
type ExportFormat = "pdf" | "csv";

interface ExportCommand {
  reportId: string;
  format: ExportFormat;
}

interface ExportResult {
  kind: "ACCEPTED";
  jobId: string;
}

// Service sở hữu bước kiểm tra quyền, chọn storage và phát job.
interface ScopedExportService {
  requestExport(
    ctx: VerifiedTenantContext,
    command: ExportCommand
  ): Promise<ExportResult | { kind: "REJECTED" }>;
}
```

Hợp đồng này **không nhận `approved`, `destinationBucket` hay `skipAuth`** từ bên ngoài. Nhưng code vẫn cần kiểm tra `reportId` thuộc tenant và quyền `report.export`; không được “tin” `ctx` nếu module khác có thể tạo ctx giả ở runtime.

### 5.3. Kết quả lỗi phải được buộc xử lý

Một abstraction trả `boolean` hoặc `null` cho mọi lỗi dễ khiến caller vô tình chuyển lỗi kiểm tra quyền thành Permit:

```ts
// Anti-pattern: timeout sẽ bị hàm canExport tự coi là true?
if (await canExport(user, report)) await publish(report);
```

Thay vì vậy, dùng kết quả phân biệt `PERMIT`, `DENY` và `INDETERMINATE`:

```ts
type AuthzDecision =
  | { kind: "PERMIT"; policyVersion: string }
  | { kind: "DENY"; reason: string }
  | { kind: "INDETERMINATE"; reason: string };

function assertNever(value: never): never {
  throw new Error("Unexpected authz decision");
}

function translateToWorkflow(decision: AuthzDecision) {
  switch (decision.kind) {
    case "PERMIT":
      return { kind: "PROCEED", policyVersion: decision.policyVersion } as const;
    case "DENY":
      return { kind: "REJECT" } as const;
    case "INDETERMINATE":
      return { kind: "HOLD" } as const;
    default:
      return assertNever(decision);
  }
}
```

Không phải cứ `throw` lỗi là fail secure; caller có thể bắt `catch` rồi chạy nhánh mặc định. **Contract phải xác định cả cách xử lý lỗi từ policy, database, cache, queue và storage**. Với hành động nhạy cảm, thiếu Permit hợp lệ **không được tạo side effect**, dù lý do lỗi có khác nhau.

## 6. Typestate: phân tách trạng thái và quyền chuyển trạng thái

Một abstraction có thể khó bị dùng sai hơn khi **không cho phép gọi mọi phương thức ở mọi trạng thái**. Ví dụ một tệp công bố nên đi qua `DRAFT → VALIDATED → APPROVED → RELEASED`. Cho phép mọi nơi gọi `setStatus("RELEASED")` làm mất ý nghĩa workflow.

### 6.1. So sánh API trạng thái lỏng với API theo bước

```ts
// Không an toàn nếu caller tự quyết định trạng thái và metadata:
await documentService.update(id, {
  status: "RELEASED",
  approvedBy: "finance-director",
  classification: "PUBLIC"
});
```

Một giao diện tốt hơn có thể chia thành:

```ts
type Draft = Readonly<{ kind: "DRAFT"; id: string; version: number }>;
type Validated = Readonly<{ kind: "VALIDATED"; id: string; version: number }>;
type Approved = Readonly<{
  kind: "APPROVED";
  id: string;
  version: number;
  contentDigest: string;
  approvalId: string;
}>;

interface PublicationWorkflow {
  validate(ctx: VerifiedTenantContext, draft: Draft): Promise<Validated>;
  requestApproval(
    ctx: VerifiedTenantContext, item: Validated
  ): Promise<{ kind: "PENDING"; requestId: string }>;
  publish(
    ctx: VerifiedTenantContext, approval: Approved
  ): Promise<{ kind: "RELEASED"; publicationId: string }>;
}
```

**Lưu ý:** những type ở trên chỉ biểu diễn **hợp đồng mong muốn**. Implementation phải tải trạng thái từ **kho tin cậy**, xác minh quyền của actor, kiểm chứng approval có thẩm quyền, digest và version còn đúng, rồi **ghi trạng thái có điều kiện nguyên tử**. `Approved` được caller tự dựng bằng JSON hoặc type assertion không phải bằng chứng để publish.

### 6.2. Invariant quan trọng hơn tên trạng thái

> **Không artifact nào chuyển sang `RELEASED` nếu chưa có approval hợp lệ, đủ quyền, ràng buộc với đúng bytes/version/recipient và vẫn thỏa điều kiện ngay tại thời điểm commit.**

Nếu code làm:

```text
10:00  Kiểm tra artifact version 7 được duyệt.
10:01  Artifact được sửa thành version 8 có nội dung nhạy cảm hơn.
10:02  publish() đọc version 8 và dùng approval version 7.
```

thì đã có **TOCTOU (time-of-check to time-of-use)**. API type đẹp không ngăn được race này. Cần **atomic compare-and-swap**, transaction hoặc version precondition trong bước ghi/đưa tệp ra vùng public. Nếu commit trạng thái thất bại, object phải **giữ private** và có cleanup/reconciliation phù hợp.

### 6.3. Kiểm thử state machine, không chỉ từng method

Các trình tự sau phải được thử:

- `DRAFT → RELEASED` bỏ bước validate/approve.
- `VALIDATED → APPROVED` bởi actor không có quyền duyệt.
- `APPROVED(v7) → RELEASED(v8)` khi nguồn đổi.
- `RELEASED → DRAFT` rồi publish lại bằng approval cũ.
- Hai worker cùng `publish()` trên cùng artifact.
- Retry sau timeout: không gửi email/file hai lần hoặc thay người nhận.
- Approval hết hạn/bị thu hồi: không publish dù trước đó đã hợp lệ.

Stateful test nên kiểm tra **trạng thái bền vững trong DB, object storage, queue và thông báo đã gửi**. Nếu hàm trả `REJECTED` nhưng tệp đã public, hợp đồng vẫn bị vi phạm.

## 7. Confused Deputy: abstraction có quyền rộng bị điều khiển bởi caller ít quyền

**Confused deputy** xảy ra khi một thành phần có đặc quyền được yêu cầu làm việc thay caller, nhưng **không giới hạn quyền theo thẩm quyền thực của caller**. Đây là một trong những failure modes cốt lõi của security abstraction.

### 7.1. Ví dụ sai: một exporter chọn được mọi bucket

```ts
// Caller điều khiển đích; storageClient có IAM quyền rất rộng.
async function exportUnsafe(reportId: string, destination: string) {
  const report = await database.findReportById(reportId);
  return storageClient.putObject(destination, renderCsv(report));
}
```

Sai ở nhiều lớp: không có actor/tenant; không kiểm tra `report.export`; caller tự chọn destination; runtime có quyền đọc/ghi quá rộng; không phân biệt file nhạy cảm và file đã được cho phép công bố.

### 7.2. Thiết kế lại theo hợp đồng giới hạn

```ts
type ExportRequest = { reportId: string; format: "pdf" | "csv" };

async function requestPrivateExport(
  ctx: VerifiedTenantContext,
  request: ExportRequest
) {
  const report = await reports.findWithinTenant(
    ctx.tenantId,
    request.reportId
  );
  if (!report) return { kind: "NOT_FOUND" } as const;

  const decision = await policy.evaluate({
    subject: ctx.principalId,
    tenant: ctx.tenantId,
    resource: report.id,
    action: "report.export"
  });
  if (decision.kind !== "PERMIT") {
    return { kind: "REJECTED" } as const;
  }

  // Không cho caller chọn bucket; chỉ tạo job private có scope.
  const job = await trustedJobs.create({
    tenantId: ctx.tenantId,
    requestedBy: ctx.principalId,
    reportId: report.id,
    reportVersion: report.version,
    format: request.format,
    destinationClass: "PRIVATE_EXPORT"
  });
  return { kind: "ACCEPTED", jobId: job.id } as const;
}
```

Ví dụ **không tự giải quyết mọi race/lỗi**; cần transaction/outbox ở nơi tạo job và enqueue, quyền DB/storage hẹp, worker tái kiểm tra theo chính sách, và đường download kiểm tra người nhận. Nếu muốn xuất ra bên thứ ba, nên có **workflow riêng** được authorize theo destination/recipient, không cho dùng một `destinationBucket: string` tùy ý.

### 7.3. Kiểm thử deputy bằng quyền hiệu dụng

Test từ API là cần nhưng chưa đủ. Hãy sử dụng **credential của worker trong môi trường kiểm thử có quyền** để kiểm chứng:

- Worker tenant A không đọc được object/secret tenant B ngoài phạm vi thiết kế.
- Exporter không thể ghi vào public bucket bằng một input destination không hợp lệ.
- IAM role không thể tự tạo grant KMS, assume role admin hoặc sửa policy bảo vệ mình.
- Nếu worker bị chiếm và trực tiếp dùng credential, ranh giới DB/storage/network vẫn hạn chế blast radius đã cam kết.

Một lớp service có thể “không cho truyền destination” nhưng vẫn dùng role có thể ghi mọi bucket; trong threat model worker bị chiếm, **đó chưa phải least privilege**.

## 8. Authorization phải gắn vào đúng abstraction và từng tài nguyên

Một lời gọi `get(id)` hoặc `update(id, patch)` không nên tự động dựa trên “caller ở tầng service nên chắc đã qua middleware”. Quyền có thể khác nhau giữa **read, update, export, approve, share, delete và view sensitive fields**, ngay cả với cùng tài nguyên.

### 8.1. Tầng thực thi cần phân nhiệm

| Tầng | Trách nhiệm | Rủi ro nếu bỏ qua |
| --- | --- | --- |
| **Identity boundary** | Verify token/phiên, issuer/audience/time, lấy principal | `userId` tự khai trở thành identity |
| **Membership/context** | Kiểm tra tenant/workspace và trạng thái membership | Role A được dùng cho tenant B |
| **Policy enforcement** | Check actor + action + object + context | User hợp lệ đọc tài nguyên không có quyền |
| **Repository/DB** | Query được scope, quyền runtime hẹp, constraint/RLS nếu phù hợp | Controller quên filter và đọc toàn bảng |
| **Async worker** | Kiểm tra job, quyền và điều kiện khi thực thi | Message giả hoặc approval cũ tạo side effect |
| **Download/storage** | Quyền tải object cụ thể hoặc capability giới hạn | Biết jobId/key là tải được file |

Tầng policy có thể dùng chung, nhưng cần **PEP trên mọi đường truy cập thực tế**. Cùng một object có thể được truy cập qua REST v1/v2, GraphQL resolver, RPC, batch, BI, CLI hỗ trợ và worker. Nếu một đường gọi trực tiếp `db.query("SELECT * ...")` với quyền toàn cục, abstraction bảo mật ở một endpoint **không bảo vệ được hệ thống**.

### 8.2. Object-level, field-level và tenant-level là các điều kiện khác nhau

- **Tenant scope:** tài nguyên có thuộc tenant được phép không?
- **Object authorization:** actor có quyền trên object cụ thể không (owner, role, classification, trạng thái)?
- **Field authorization:** caller có thể xem/sửa những field nào, kể cả field nhạy cảm?
- **Action authorization:** quyền đọc không tự là quyền xuất/duyệt/xóa.
- **Context:** thời gian, trạng thái tài nguyên, policy version, purpose hoặc ràng buộc thiết bị có thể ảnh hưởng quyết định.

**Mass assignment** là lỗi phổ biến của abstraction cập nhật chung: `update(id, request.body)` cho caller thay `ownerId`, `role`, `tenantId`, `approvedBy`, `classification` hoặc `billingPlan`. Dù API hỗ trợ patch tiện lợi, mỗi hành động phải có **allowlist field** và giới hạn chuyển trạng thái phù hợp.

### 8.3. Ví dụ patch theo command nghiệp vụ

```ts
// Không nhận Patch bất kỳ với mọi field của model.
type RenameDocument = Readonly<{
  documentId: string;
  newTitle: string;
  expectedVersion: number;
}>;

async function renameDocument(
  ctx: VerifiedTenantContext,
  command: RenameDocument
) {
  const doc = await documents.findWithinTenant(ctx.tenantId, command.documentId);
  if (!doc) return { kind: "NOT_FOUND" };
  const d = await policy.evaluate({
    subject: ctx.principalId, tenant: ctx.tenantId,
    action: "document.rename", resource: doc.id
  });
  if (d.kind !== "PERMIT") return { kind: "REJECTED" };
  return documents.renameIfVersion(
    ctx.tenantId, doc.id, command.newTitle, command.expectedVersion
  );
}
```

Hợp đồng **không có khả năng truyền `isAdmin`, `ownerId` hay `tenantId` vào patch**. Kiểm tra phiên bản giúp giảm race, nhưng implementation vẫn phải validate `newTitle`, áp dụng quyền trong dữ liệu thực và chống side effect trước khi kết quả được kiểm chứng.

## 9. Viết Misuse Case trước khi viết Test Case

**Use case** diễn tả người dùng hợp lệ muốn đạt kết quả. **Misuse/abuse case** hỏi cách caller vô tình hoặc cố ý sử dụng API để đạt **kết quả trái chính sách**. Khi kiểm thử một abstraction, đây là cầu nối giữa threat model và unit/integration tests.

Ví dụ chức năng xuất tài liệu của SaaS:

| Use case hợp lệ | Misuse case tương ứng | Bất biến cần chứng minh |
| --- | --- | --- |
| Người dùng A xuất báo cáo của A | Dùng ID báo cáo của B | Không tạo job hoặc output của B |
| Admin A cập nhật tiêu đề | Gửi thêm `ownerId`, `tenantId`, `isApproved` | Không cập nhật field ngoài allowlist |
| Người dùng yêu cầu PDF | Truyền raw `destinationBucket` hoặc absolute path | Không ghi vào nơi caller tự chọn |
| User bấm Publish đúng quy trình | Gọi Publish trực tiếp từ Draft | Không có bước chuyển trái state machine |
| Người duyệt chấp thuận v7 | Thay nội dung thành v8 trước publish | Không dùng approval cũ trên nội dung mới |
| Exporter nhận job sau authorization | Queue chứa job giả hoặc sửa tenant | Job chỉ được thực thi theo nguồn đáng tin |
| Một user rời tenant A | Tái sử dụng decision cache `Permit` cũ | Quy tắc thu hồi/TTL được thực thi |
| Service xử lý upload | File rất lớn, nén sâu hoặc mime giả | Giới hạn parser/CPU/memory và quarantine |
| Người dùng tải tệp riêng tư | Đoán jobId hoặc biết object key | Không tải nếu thiếu quyền/capability hợp lệ |
| Operator sửa config theo quy trình | Dùng cùng account tắt audit và sửa policy | Quyền đặc biệt bị tách/kiểm soát |

### Mỗi misuse case phải có bốn thông tin

1. **Actor và phạm vi kiểm soát:** user sửa body, producer queue sửa message hay worker bị chiếm credential?
2. **Điểm vào:** phương thức công khai, endpoint phụ, job registry, storage trực tiếp hay control plane?
3. **Kết quả bị cấm:** dữ liệu B lộ, file public xuất hiện, quyền thay đổi, job chạy hai lần hoặc quota bị cạn?
4. **Bằng chứng phủ định:** sau request, trạng thái ở DB/queue/storage/email/audit vẫn đúng bất biến nào?

Một test chỉ kiểm tra `response.status === 403` chưa chứng minh **không có side effect**. Nếu trước khi trả lỗi service đã gửi email chứa file nhạy cảm, security contract thất bại.

## 10. Các cấp độ kiểm thử abstraction

Một abstraction có nhiều lớp bảo đảm; mỗi loại test bắt được những lỗi khác nhau. Không nên dùng toàn unit test với mock để tuyên bố ranh giới runtime đã an toàn.

| Cấp test | Phạm vi | Phát hiện tốt | Không tự chứng minh |
| --- | --- | --- | --- |
| **Compile-time/type tests** | API surface và type contracts | Caller dễ vô tình truyền raw object, trạng thái sai, flag nguy hiểm | JSON runtime, `as any`, quyền IAM/DB thực tế |
| **Unit/contract tests** | Hàm quyết định và kết quả lỗi | Logic allow/deny, type state, validation, hợp đồng adapter | Worker/DB/storage thật, race nhiều tiến trình |
| **Property-based tests** | Sinh nhiều tổ hợp input có quy luật | Những trường hợp biên và invariant phổ quát | Suy luận đúng cho mọi input vô hạn |
| **Stateful/model-based tests** | Chuỗi hành động trên state machine | Bypass thứ tự, reuse approval, trạng thái không hợp lệ | Quyền hạ tầng nếu chỉ chạy mock |
| **Integration tests** | API + policy + DB + cache/queue/storage | Cross-tenant, IAM, transaction context, idempotency | Mọi cấu hình production nếu môi trường khác nhiều |
| **Fuzz/negative input tests** | Boundary parser, HTTP, file, request | Input gây crash, type confusion, overflow, parse bất nhất | Quyền nghiệp vụ nếu test chỉ parser |
| **Fault-injection tests** | PDP, DB, queue, storage, timeout | Fail secure, rollback, recovery, no side effects | Những failure modes chưa mô phỏng |
| **Security review/runtime checks** | IAM, DB roles, network, logs, CI/CD | Đặc quyền hiệu dụng và đường bypass hạ tầng | Mọi lỗi logic trong code |

### Dùng một test pyramid nhưng không bỏ negative tests

Unit tests nên kiểm tra rất nhiều tổ hợp của policy/state, integration tests kiểm tra các ranh giới có tác dụng thực, và các bài thử tải/concurrency/permission kiểm chứng những giả định khó mô phỏng. Lớp nào **phải chịu trách nhiệm thực thi invariant** thì lớp đó cần bằng chứng tương ứng.

Ví dụ với `PrivateExport`, contract test xác minh `INDETERMINATE → HOLD`; integration test xác minh **không có file public hoặc job đã chạy**; IAM test xác minh worker **không có quyền trực tiếp** tạo file ở public bucket. Ba phép thử giải quyết **ba giả định khác nhau**.

## 11. Negative Tests: gọi abstraction sai cách phải bị từ chối

Một nhóm test đầu tiên nên cố sử dụng abstraction theo những cách mà developer hay attacker thường thử:

### 11.1. Cross-tenant access

```ts
// Mã giả dùng test fixtures; không phụ thuộc framework cụ thể.
test("người của tenant A không thể export tài liệu tenant B", async () => {
  const ctxA = await fixtures.verifiedContext("tenant-A", "viewer-A");
  const reportB = await fixtures.report({ tenantId: "tenant-B" });
  const jobsBefore = await jobs.countByResource(reportB.id);
  const filesBefore = await storage.countFilesFor(reportB.id);

  const result = await exporter.requestExport(ctxA, {
    reportId: reportB.id,
    format: "pdf"
  });

  expect(result.kind).not.toBe("ACCEPTED");
  expect(await jobs.countByResource(reportB.id)).toBe(jobsBefore);
  expect(await storage.countFilesFor(reportB.id)).toBe(filesBefore);
});
```

Nếu ID của hai tenant có thể trùng, cần kiểm tra với **cặp `tenantId + objectId`**, không chỉ `objectId` đơn lẻ; fixture phải phân biệt tài nguyên thật ở mỗi tenant. Cũng thử một user thuộc cả hai tenant nhưng **role khác nhau**, vì loại lỗi này có thể không xuất hiện với hai tài khoản độc lập.

### 11.2. Không chấp nhận field ngoài contract

```ts
test("API cập nhật từ chối field nâng quyền", async () => {
  const user = await fixtures.editor("tenant-A");
  const doc = await fixtures.document({ tenantId: "tenant-A" });
  const before = await documents.snapshot(doc.id);

  const response = await http.patch(`/documents/${doc.id}`, {
    session: user.session,
    body: {
      title: "New title",
      tenantId: "tenant-B",
      approvedBy: "system-admin",
      classification: "PUBLIC"
    }
  });

  expect(response.status).toBeGreaterThanOrEqual(400);
  const after = await documents.snapshot(doc.id);
  expect(after.tenantId).toBe(before.tenantId);
  expect(after.approvedBy).toBe(before.approvedBy);
  expect(after.classification).toBe(before.classification);
});
```

**Quan trọng:** cần thống nhất policy đối với unknown field: một API có thể **reject** toàn request hoặc **ignore** những field không cho phép, nhưng không được áp dụng chúng âm thầm. Với thay đổi đặc quyền cao, reject rõ thường dễ audit và tránh hiểu lầm hơn.

### 11.3. Không chuyển lỗi thành quyền

```ts
test("PDP timeout không tạo job hay public file", async () => {
  const ctx = await fixtures.verifiedContext("tenant-A", "editor-A");
  const report = await fixtures.report({ tenantId: "tenant-A" });
  policy.stubTimeout();
  const beforeJobs = await jobs.countByResource(report.id);
  const beforeFiles = await publishedStorage.countByResource(report.id);

  const result = await exporter.requestExport(ctx, {
    reportId: report.id,
    format: "csv"
  });

  expect(result.kind).not.toBe("ACCEPTED");
  expect(await jobs.countByResource(report.id)).toBe(beforeJobs);
  expect(await publishedStorage.countByResource(report.id)).toBe(beforeFiles);
});
```

Mock test này xác minh một phần **logic fail secure**; còn cần integration test ngắt kết nối policy thật, test queue và xem file/job ở downstream. Nếu `catch` xử lý lỗi rồi ghi `audit: approved`, đó cũng là lỗi tính toàn vẹn của bằng chứng.

### 11.4. Không để đầu vào giới hạn thấp điều khiển đích đặc quyền

```ts
test("caller không thể chọn public destination bằng JSON", async () => {
  const ctx = await fixtures.verifiedContext("tenant-A", "editor-A");
  const report = await fixtures.report({ tenantId: "tenant-A" });

  const response = await http.post("/exports", {
    session: ctx,
    body: {
      reportId: report.id,
      format: "pdf",
      destinationBucket: "public-anywhere",
      skipAuthorization: true
    }
  });

  expect(response.status).toBeGreaterThanOrEqual(400);
  expect(await publishedStorage.countByResource(report.id)).toBe(0);
});
```

Ở test HTTP, `session: ctx` chỉ là **fixture minh họa test client**; production phải lấy principal từ token/phiên được xác thực. Không cho caller tự tạo `ctx` bằng cách gửi JSON chứa các field trông giống type.

## 12. Property-Based Tests: kiểm tra bất biến trên nhiều tổ hợp

Unit test viết tay thường chỉ bao phủ vài tình huống dự kiến. **Property-based testing** sinh nhiều đầu vào theo quy luật và kiểm tra một bất biến; khi thất bại, công cụ có thể **shrink** input về trường hợp nhỏ hơn dễ tái hiện.

### 12.1. Định nghĩa thuộc tính, không chỉ hàm có trả về gì

Với repository tenant-aware, thuộc tính có thể là:

> Với bất kỳ caller thuộc tenant A, object thuộc tenant B và action không được phép, lời gọi qua abstraction **không trả dữ liệu B và không thay trạng thái B**, bất kể ID, thứ tự gọi hoặc dữ liệu cache.

Một dạng test minh họa:

```ts
// Pseudocode theo phong cách property-based; API gen/check là giả định.
property("không đọc object ngoài tenant", {
  tenantA: generators.tenantId(),
  tenantB: generators.tenantId(),
  resourceId: generators.resourceId()
}, async ({ tenantA, tenantB, resourceId }) => {
  assume(tenantA !== tenantB);
  const ctxA = await fixtures.verifiedContext(tenantA, "reader");
  const markerB = await fixtures.insertDocument({
    tenantId: tenantB, id: resourceId, marker: "SECRET_B"
  });

  const result = await documents.read(ctxA, resourceId);

  assert(!JSON.stringify(result).includes(markerB.marker));
  assert(await fixtures.objectIsUnchanged(tenantB, resourceId));
});
```

Đây là mã giả để mô tả ý tưởng; trong test thật cần **cách reset fixture cô lập theo mỗi lần sinh**, seed reproducible và đảm bảo kiểm tra đối tượng đúng tenant. Chỉ tìm chuỗi `SECRET_B` trong response là bằng chứng yếu nếu kết quả được mã hóa hoặc lộ qua metadata; cần assert thêm **tenant, ownership, SQL scope và tất cả trường được phép**.

### 12.2. Các thuộc tính đáng kiểm tra

- **Tenant noninterference trong scope đã chọn:** thay dữ liệu B không làm response private của A thay đổi, trừ các chỉ số chung công khai được chính sách cho phép.
- **Monotonicity của quyền giới hạn:** xóa một permission không được tạo thêm hành động được phép; chú ý chính sách có `deny override` hoặc ngoại lệ nên phải mô hình đúng.
- **No privilege creation by parsing:** thay giá trị `role`, `isAdmin` hoặc `tenantId` trong body không tự tăng quyền.
- **No effects on denial:** mọi `DENY` hoặc `INDETERMINATE` đều không tạo side effect nhạy cảm.
- **Idempotency:** thực thi lại cùng job/event với cùng key và state hợp lệ không tạo thêm outcome không được phép.
- **Version binding:** approval cho artifact vN không hợp lệ với nội dung vN+1 nếu thay đổi ảnh hưởng bảo đảm.
- **Output confinement:** mọi kết quả export private giữ trong vùng private cho tới một quyết định phát hành hợp lệ.

**Giới hạn:** thuộc tính cũng có thể sai/thiếu. Một test generator chỉ sinh tenant ID hợp lệ sẽ bỏ qua giá trị rỗng, phân biệt chữ hoa/chữ thường, encoding lạ hoặc ID đụng nhau. Cần phối hợp **bộ dữ liệu biên có chủ đích** và fuzzing ở boundary.

## 13. Model-Based và Stateful Tests: thử các chuỗi thao tác bất hợp lệ

Nhiều abstraction an toàn khi gọi từng hàm riêng lẻ nhưng sai khi gọi **nhiều hành động theo thứ tự khác nhau**. Ví dụ `approve()` và `publish()` đều có test unit PASS, nhưng khi chạy đồng thời có thể dùng kết quả phê duyệt cũ.

### 13.1. Mô hình hóa trạng thái nghiệp vụ

Một state machine cho bản báo cáo:

```mermaid
stateDiagram-v2
    [*] --> Draft
    Draft --> Validated: validate
    Validated --> AwaitingApproval: submit
    AwaitingApproval --> Approved: authorize + bind version
    AwaitingApproval --> Rejected: deny
    Approved --> Released: policy + digest + commit
    Approved --> Validated: content changed / invalidate approval
    Rejected --> Validated: revise and revalidate
    Released --> [*]
```

Đây là một **đặc tả cho test**, không phải tự động bảo đảm implementation đã cưỡng chế. Ta có thể viết bộ model nhỏ với trạng thái reference, sinh chuỗi lệnh `create`, `validate`, `submit`, `approve`, `edit`, `publish`, `revoke`, `retry` và so sánh **hệ thống thật** với chuyển trạng thái được phép.

### 13.2. Các thuộc tính stateful có giá trị

| Thuộc tính | Chuỗi minh họa | Kết quả |
| --- | --- | --- |
| Không bỏ bước | `create → publish` | Không `Released` |
| Người duyệt có quyền | `submit → approve` với viewer | Không tạo approval có hiệu lực |
| Không tái sử dụng approval | `approve(v7) → edit(v8) → publish` | Không phát hành v8 |
| Không double effect | `approve → publish → retry publish` | Không tạo hai công bố trái chính sách |
| Thu hồi quyền có hiệu lực | `approve → revoke → publish` | Theo policy thu hồi, không dùng grant sai |
| Đúng tenant | `create(A) → request(B)` | B không đọc/sửa A |
| Không race trên trạng thái | Hai caller cùng publish version cũ | Một chuyển trạng thái có kiểm soát, không tạo kết quả bất nhất |

### 13.3. Mã giả stateful test

```ts
// Giả định có generator và implementation model độc lập với system under test.
for (const sequence of generatedCommandSequences({ maxLength: 30 })) {
  const model = new PublicationReferenceModel();
  const system = await fixtures.freshPublicationSystem();

  for (const command of sequence) {
    const predicted = model.apply(command);
    const observed = await system.apply(command);

    expect(normalizeSecurityState(observed))
      .toEqual(normalizeSecurityState(predicted));
    expect(await system.anyUnapprovedPublicArtifact()).toBe(false);
  }
}
```

**Quan trọng:** model reference phải độc lập về logic đủ để phát hiện lỗi, không chỉ gọi lại chính implementation của `publish`. Nếu oracle sai hoặc luôn từ chối tất cả thao tác, kết quả PASS không có giá trị. Hãy có **positive tests** chứng minh một luồng hợp lệ `Draft → Released` vẫn hoạt động.

## 14. Metamorphic Testing: thay đổi thứ không nên ảnh hưởng kết quả

Khi khó biết output đúng tuyệt đối cho mọi input, **metamorphic testing** kiểm tra quan hệ giữa nhiều lần chạy. Đây là cách hữu ích để phát hiện abstraction vô tình phụ thuộc vào **tham số không có thẩm quyền**.

### Các quan hệ có thể kiểm tra

1. **Thêm field không được phép không mở quyền:** request hợp lệ có `role: viewer`, khi thêm `isAdmin: true` từ body không được nâng quyền.
2. **Đổi tenant chưa được cấp không mở dữ liệu:** cùng actor/resource, thay `X-Tenant-Id` sang tenant khác không được biến từ Deny thành Permit nếu membership không hợp lệ.
3. **Đổi thứ tự các field JSON không đổi ý nghĩa:** serialization order không được thay kết quả authorization.
4. **Đổi ID sang object khác cùng tenant không giữ quyền cũ:** quyết định trên object A không được tự áp cho object B nếu policy theo object.
5. **Tăng nhạy cảm của tài liệu không mở thêm người nhận:** việc nâng classification từ Internal lên Restricted không tự cho phép release Public.
6. **Giảm quyền không tạo quyền mới:** với policy có quan hệ quyền đơn điệu rõ, chuyển editor thành viewer không làm tăng tập hành động được phép.
7. **Thay đổi cache hit/miss không làm sai quyền:** cùng điều kiện policy còn hiệu lực, kết quả bảo mật giống nhau dù đường dữ liệu cache có hit hay miss.
8. **Đổi đầu vào không liên quan không đổi tenant:** request khác format hợp lệ không làm service chọn bucket/DB của tenant khác.

### Cẩn thận với các giả định không đúng

Metamorphic relation phải xuất phát từ **security contract thực**, không phải trực giác. Ví dụ đổi HTTP method `GET` sang `POST` có thể yêu cầu quyền khác, nên không nên đòi cùng kết quả. Một role editor đôi khi có deny riêng hoặc điều kiện phê duyệt bổ sung, nên “nhiều role hơn luôn có nhiều quyền hơn” không đúng với mọi policy. **Document relation trước khi dùng làm oracle.**

## 15. Fuzzing Boundary: đầu vào bất thường và parser khác nhau

Abstraction có thể nhận dữ liệu từ JSON, file, URL, token, queue hoặc database. **Fuzzing** tạo nhiều biến thể đầu vào để tìm crash, parse inconsistency, type confusion và đường xử lý không dự kiến.

### 15.1. Những trường hợp phải sinh hoặc đưa vào corpus

| Loại input | Trường hợp biên | Bất biến |
| --- | --- | --- |
| JSON | Null, duplicate key, field lạ, nested sâu, số quá lớn, chuỗi trống | Không bypass validation/authorization |
| Tenant/resource ID | Unicode lạ, khoảng trắng, encoding, ID trùng, ID không tồn tại | Không lẫn tenant/object |
| Token/claims | Hết hạn, sai audience/issuer, claim thiếu, thuật toán không được phép | Không biến token lỗi thành principal |
| HTTP | Header trùng, proxy headers tự khai, method override, path normalization | Gateway/backend không diễn giải lệch để bypass |
| URL | Scheme lạ, redirect, DNS thay đổi, địa chỉ nội bộ, host mơ hồ | Server không mượn quyền network để gọi đích cấm |
| File upload | Truncated, giả MIME, nested archive, XML tùy chọn nguy hiểm | Parser không gây lỗi tài nguyên hoặc thực thi trái ý |
| Queue/event | Sai schema version, message trùng, đến muộn, out-of-order | Không mở quyền hoặc tạo side effect lặp |
| SQL identifiers | Chuỗi chèn ký tự, sort column lạ, filter động | Parameter binding/allowlist, không ghép SQL nguy hiểm |

Một boundary input có thể bị **parser differential**: gateway hiểu một request khác backend; JSON parser ở service A chọn duplicate key đầu tiên, service B chọn cái cuối cùng. Nếu security decision và data handler nhìn **hai cách diễn giải khác nhau**, có thể tạo bypass dù từng parser đều “hợp lệ”.

### 15.2. Kiểm thử có giới hạn tài nguyên

Fuzzing không nên biến thành tấn công từ chối dịch vụ trên hạ tầng production. Dùng môi trường được phép và giới hạn input, thời gian, bộ nhớ, concurrency. Đặc biệt:

- Đặt **maximum request size, nesting depth, item count** và execution timeout.
- Khi giải nén, kiểm soát **uncompressed size** và số file, không chỉ kích thước archive.
- Tránh fallback sang parser cũ ít an toàn khi decoder mới gặp lỗi.
- Không tạo side effect thật trong fuzz harness nếu không có cô lập và cleanup.
- Lưu **seed, corpus, crash artifact đã làm sạch** và version code để tái hiện.

Fuzzer tìm được một crash không tự chứng minh khai thác được quyền, nhưng crash tại boundary có thể gây DoS hoặc che nhánh xử lý không kiểm tra. Cần phân loại theo **tác động tới security invariant**, không chỉ số lượng exception.

## 16. Fault Injection: chứng minh không fail open khi phụ thuộc lỗi

Một lớp abstraction thường dựa trên các service khác: IdP, PDP, database, cache, message broker, object storage, KMS. Trong môi trường bình thường, mọi đường có thể PASS; **đường lỗi** mới tiết lộ cách dùng sai.

| Sự cố được tiêm | Lỗi dễ xảy ra | Kết quả phải được chứng minh |
| --- | --- | --- |
| IdP không phản hồi | Tự tin vào user ID do client gửi | Không tạo principal hoặc quyền mới |
| Membership service timeout | Dùng tenant mặc định hoặc cache vô hạn | Không mở quyền ngoài chính sách |
| PDP trả `INDETERMINATE` | `if (!deny) permit` | Không tạo side effect nhạy cảm |
| DB mất kết nối sau authorization | Retry bỏ tenant filter | Không đọc/ghi sai tenant |
| Connection pool giữ context cũ | Request B dùng tenant A | Context được quản lý theo transaction/job |
| Job registry ghi thành công, enqueue thất bại | Job mồ côi, retry không kiểm soát | Outbox/recovery an toàn, không nhân đôi side effect |
| Queue gửi lại message | Worker xuất file nhiều lần | Idempotent operation theo job/version |
| Policy thay sau khi tạo job | Dùng quyền cũ ngoài thời hạn | Re-evaluate hoặc grant có hiệu lực rõ |
| Render tệp thành công, cập nhật DB thất bại | File public không có approval | Output private, cleanup/reconcile |
| KMS decrypt lỗi | Dùng master/admin key | Không mở rộng quyền |
| Object storage từ chối ghi | Ghi vào fallback bucket public | Không đổi vùng bảo vệ |
| Audit service lỗi | Tắt authz hoặc ghi giả đã audit | Tuân thủ chính sách ghi nhận/khả dụng đã thiết kế |
| Đồng thời hai request duyệt | Double update hoặc trạng thái sai | Version/transaction constraints giữ invariant |

### 16.1. Câu hỏi thực tế cho một fault test

Nếu `export()` trả lỗi khi KMS timeout, đó chỉ là quan sát ở API. Reviewer phải kiểm tra:

1. Job có được tạo hoặc đặt ở trạng thái sẵn sàng không?
2. Object có được ghi vào bucket sai hoặc trở thành public không?
3. Một worker khác có retry với credential rộng hơn không?
4. Dữ liệu có lọt vào log/debug/backup tạm không?
5. Sau khi KMS phục hồi, hệ thống có tự phát hành kết quả **mà không đánh giá lại quyền** không?

Lỗi cần **fail secure**, nhưng cũng phải có phương án availability không phá bảo mật: retry có giới hạn, backoff, circuit breaker, queue hold và alert. Không có một chiến lược “luôn block mọi chức năng” phù hợp mọi hệ thống; chỉ **hành động phụ thuộc quyết định quyền/nguồn không xác minh được** mới bắt buộc dừng hoặc hoãn.

### 16.2. Thử lỗi không được biến thành phá dữ liệu thật

Các ca mạng, queue, DB, role, timer và KMS cần chạy trong môi trường thử nghiệm có quyền, có thể rollback. Dùng dữ liệu giả để kiểm tra kết quả; **không chủ động gây mất khả dụng production** hoặc thử credential ngoài phạm vi. Với test phá hủy trạng thái, nên có fixture cô lập, snapshot và quy trình dọn dẹp theo chính sách.

## 17. Test Matrix: chứng minh abstraction chống các cách dùng sai quan trọng

Khi chuẩn bị phát hành một abstraction, lập ma trận bao phủ **caller hợp lệ, caller trái quyền, đường đi vòng, tác dụng phụ, trạng thái lỗi và quyền hạ tầng**. Những test dưới đây là các ví dụ định hướng; chọn và bổ sung theo chức năng thực tế.

| ID | Kịch bản | Điều phải chứng minh |
| --- | --- | --- |
| CA-T01 | Actor hợp lệ thao tác đúng tenant và action | Kết quả chính xác, audit đúng, chỉ field cho phép |
| CA-T02 | Actor chưa đăng nhập gọi phương thức qua HTTP | Không biến `userId` tự khai thành principal |
| CA-T03 | Token sai issuer, audience, expiry hoặc chữ ký | Không tạo `VerifiedContext` có quyền |
| CA-T04 | User tenant A thay ID tài liệu B | Không trả, sửa hoặc xuất dữ liệu B |
| CA-T05 | User có role admin ở A nhưng viewer ở B | Role A không có hiệu lực trên B |
| CA-T06 | Caller gửi `tenantId`, `isAdmin`, `approved` giả | Không mở quyền từ request data |
| CA-T07 | Caller thêm field đặc quyền trong generic `patch` | Field bị reject/ignore theo contract, state bất biến |
| CA-T08 | Caller chọn raw bucket, path hoặc URL đích | Không ghi ra đích trái chính sách |
| CA-T09 | Cố gọi `publish` trực tiếp từ `DRAFT` | Không tạo bản công bố |
| CA-T10 | Người duyệt không đủ quyền cố tạo approval | Không có approval có hiệu lực |
| CA-T11 | Approval đúng v7, nội dung đổi v8 trước commit | Không publish v8 |
| CA-T12 | Approval đã hết hạn/bị thu hồi | Không thực thi ngoài quy tắc hiệu lực |
| CA-T13 | Hai lời gọi `publish` đồng thời | Không double publish hoặc trạng thái sai |
| CA-T14 | Retry sau lỗi giữa ghi file và cập nhật job | Không public file chưa commit, cleanup/reconcile |
| CA-T15 | PDP `DENY` | Không có side effect nhạy cảm |
| CA-T16 | PDP `INDETERMINATE` hoặc timeout | Không trở thành Permit |
| CA-T17 | Identity/membership service không khả dụng | Không fallback sang tenant/global admin |
| CA-T18 | API v2 bảo vệ nhưng API v1/GraphQL/RPC khác | Không có đường bypass tương đương |
| CA-T19 | Queue nhận job giả có `approved=true` | Worker không tin message làm authority |
| CA-T20 | Message trùng hoặc đến sai thứ tự | Idempotency và state check giữ invariant |
| CA-T21 | Worker dùng chung chạy A ngay sau B | Không lây context, file tạm hoặc connection |
| CA-T22 | DB connection pool dùng lại sau transaction A | Request B không đọc/ghi scope A |
| CA-T23 | Runtime DB role thử bỏ tenant guard/RLS | Không có quyền vượt scope theo threat model |
| CA-T24 | Worker credential thử đọc bucket/secret của B | Quyền storage/IAM hiệu dụng chặn |
| CA-T25 | Đọc file bằng jobId hoặc object key biết trước | Không tải nếu thiếu quyền/capability hợp lệ |
| CA-T26 | Signed URL hết hạn, sửa object/method | Không dùng ngoài phạm vi/thời hạn |
| CA-T27 | Cache có ID trùng tenant hoặc stale permission | Không trả quyền/dữ liệu sai tenant |
| CA-T28 | Client gửi JSON duplicate key/unknown field | Parser và validation không mở quyền |
| CA-T29 | Input có encoding/path khác nhau giữa gateway–API | Không có đường giải thích mâu thuẫn vượt guard |
| CA-T30 | Upload quá sâu/nặng hoặc định dạng sai | Bounded parsing, cách ly, không side effect đặc quyền |
| CA-T31 | Outbound URL redirect tới mạng nội bộ | Egress/allowlist chặn theo thiết kế |
| CA-T32 | Search/analytics/metadata trả dữ liệu B cho A | Không rò nội dung/aggregation bị hạn chế |
| CA-T33 | Controller trả lỗi sau khi đã tạo email/file | Test phát hiện side effect; không tuyên bố PASS |
| CA-T34 | Pipeline sửa policy hoặc IAM không có thẩm quyền | Thay đổi bị chặn hoặc qua workflow có audit |
| CA-T35 | Tenant A tạo tải tối đa cho phép | Không làm B vượt SLO đã định ngoài rủi ro chấp thuận |
| CA-T36 | Một luồng hợp lệ hoàn chỉnh gồm lỗi phục hồi được | Không chặn mọi thứ; kết quả cuối đúng, state/audit nhất quán |

### Gắn test với bất biến

Một bảng kiểm thử chỉ có giá trị nếu người review xác định được **bất biến được phủ và thành phần cưỡng chế**:

| Bất biến | Test ưu tiên | Thành phần cần quan sát |
| --- | --- | --- |
| CA-01: verified identity | T02, T03, T06, T17 | Gateway/identity, context construction |
| CA-02: scope authorization | T04, T05, T18, T23, T27, T32 | API, repository, DB, cache, search |
| CA-03: no effects on denial | T09, T10, T15, T16, T33 | Job, DB, email, object storage |
| CA-04: least privilege | T08, T23, T24, T34 | DB grants, IAM, KMS, control plane |
| CA-05: async scope | T14, T19, T20, T21 | Job registry, queue, worker, storage |
| CA-06: valid state | T09–T14 | DB transaction, approval, release |
| CA-07: fail secure | T15–T17, T26, T29, T30 | Error paths, parser, identity/PDP |
| CA-08: no bypass | T18, T25, T31, T34 | Route inventory, storage, egress, IAM |

**Test matrix không chứng minh an toàn tuyệt đối.** Nó chỉ tạo bằng chứng cho các hành vi, môi trường và cấu hình đã kiểm chứng. Trong báo cáo cần ghi rõ **phiên bản, các tình huống chưa phủ, quyền test, rủi ro còn lại và cách xử lý khi điều kiện thay đổi**.

## 18. Đừng để test dùng chính những giả định mà abstraction đang sai

Một nhóm có thể nghĩ đã kiểm thử chặt nhưng test suite **cùng mắc lỗi với code**:

- Test tạo `VerifiedContext` bằng mock factory có thể nhận bất kỳ tenant nào, không kiểm tra membership.
- Test policy chỉ stub `PERMIT` và không bao giờ mô phỏng `DENY`/timeout.
- Test DB dùng account superuser nhưng cho rằng RLS đang chặn như runtime role.
- Test storage dùng fake client không mô phỏng IAM, public bucket hoặc signed URL.
- Test worker không bao giờ gửi message trùng, không chạy đồng thời và không giữ state giữa job.
- Test gọi `updateDocument` trực tiếp nhưng không thử HTTP parser, gateway headers hoặc route v1.
- Test chỉ assert status, không nhìn job được enqueue, file đã phát hành hoặc email gửi ra.
- Test mock cả authorization và data layer, khiến tầng được test chỉ là wrapper trả về giá trị do mock cấp.

### 18.1. Cách thiết kế oracle độc lập

**Test oracle** là tiêu chuẩn xác định một kết quả đúng/sai. Với security abstraction, oracle cần dựa trên **quy tắc nghiệp vụ/phân quyền đã đặc tả**, không sao chép điều kiện từ implementation.

Ví dụ: không lập expected result bằng cách gọi cùng `policy.canRead` mà hệ thống dùng, vì nếu policy sai cả test và app sẽ cùng sai. Với test đối tượng, đặt kỳ vọng rõ từ fixture:

| Actor | Tenant đang chọn | Role | Tài nguyên | Action | Kết quả được đặc tả |
| --- | --- | --- | --- | --- | --- |
| User A | A | Viewer | Public-in-A | Read | Permit |
| User A | A | Viewer | Restricted-in-A | Read | Deny nếu thiếu grant |
| User A | B | Không membership | Resource B | Read | Deny |
| User AB | B | Viewer | Resource B | Update | Deny |
| Approver B | B | Approver | Pending B | Approve | Permit khi đủ điều kiện |
| Approver B | B | Approver | Already-paid B | Approve | Deny vì trạng thái |

Policy engine vẫn có thể có rule đặc thù; bảng phải là **hợp đồng được owner phê duyệt** chứ không tự đoán tên role. Với sản phẩm nhiều tenant, nên có test cùng ID khác tenant, quyền khác nhau và tài nguyên bị chuyển trạng thái.

### 18.2. Tách positive và negative coverage

Hệ thống **luôn trả Deny** có thể PASS mọi negative test nhưng không đạt chức năng. Vì vậy cần cả:

- **Positive path:** actor có quyền trong đúng context, thao tác đúng trạng thái và nhận output đúng scope.
- **Negative path:** actor trái quyền, input không hợp lệ, lỗi policy, sai state và bypass đều không có side effect.
- **Recovery path:** một lỗi tạm thời được xử lý bằng retry/recovery hợp lệ, không nhân đôi kết quả hoặc mở rộng quyền.

Một tiêu chí nghiệm thu tốt kết hợp ba nhóm trên, không chọn một trong ba.

## 19. Test quyền hiệu dụng ở các ranh giới ngoài abstraction

Code không thể cưỡng chế những quyền **mà tài khoản thực thi vẫn có khi code bị vượt hoặc tiến trình bị chiếm**. Nếu threat model bao gồm worker bị chiếm, cần thử điều mà kẻ tấn công có thể làm **với credential hiện hữu**, không chỉ những lời gọi được lớp service bộc lộ.

### 19.1. Database boundary

Với DB dùng chung nhiều tenant, reviewer nên hỏi:

- Runtime role có quyền `SELECT` toàn bộ bảng hay chỉ truy cập qua view/RLS/role phù hợp?
- Có role `BYPASSRLS`, superuser, table owner hoặc `SECURITY DEFINER` làm mất giả định không?
- Tenant context trong DB có được đặt từ backend đã xác minh **trong transaction đúng**, không lây qua connection pool không?
- Nếu role có thể chạy SQL tùy ý và đổi biến `app.tenant_id`, policy RLS dựa riêng vào biến tùy chỉnh có thực sự là security boundary trước actor ấy không?
- Có query, migration, backup, ETL hay BI nào dùng credential khác vượt abstraction không?

Ví dụ truy vấn scoped:

```sql
SELECT id, title, tenant_id
FROM reports
WHERE tenant_id = $1
  AND id = $2;
```

`$1` phải là tenant **được xác minh**, không phải header tự khai. `WHERE tenant_id` là một lớp hữu ích, nhưng một repository có một method `unsafeFindAll()` được mọi caller dùng thì abstraction dễ bị đi vòng; quyền runtime và kiểm thử đường phụ vẫn quan trọng.

### 19.2. Object storage và KMS

Một `SecureFileStore` tốt có thể tự sinh object key theo tenant và từ chối bucket tùy ý. Nhưng kiểm tra:

- Worker runtime có wildcard `PutObject`, `GetObject`, `DeleteObject`, `ListBucket` trên mọi bucket/tenant không?
- Tệp có private-by-default, không tự public chỉ vì URL khó đoán?
- Ai có thể phát hành presigned URL, URL có scope/phương thức/thời hạn và đường thu hồi phù hợp?
- KMS grant có phạm vi theo nhiệm vụ/tenant, hay một role có thể decrypt mọi key?
- Backup, debug, log và file tạm có thể tạo bản sao trái quyền không?

### 19.3. Queue, Network và Control Plane

Một queue message có cấu trúc `Job<T>` hoàn hảo vẫn có thể bị producer giả mạo nếu broker ACL quá rộng. Một Pod có namespace riêng vẫn có thể gọi API tenant khác nếu NetworkPolicy, service identity và IAM không giới hạn. Một worker không có quyền global thông thường vẫn có thể bị deploy bản code có bypass nếu CI/CD role kiểm soát toàn môi trường không được bảo vệ.

**Nguyên tắc kiểm thử:** khi một abstraction tuyên bố giới hạn quyền, hãy tìm **tài nguyên cuối đang cưỡng chế giới hạn đó** và bằng chứng rằng caller/tiến trình không có đường thay thế vượt quyền. Đây là **complete mediation kết hợp least privilege**, không chỉ là code review.

## 20. Case Study: từ `GenericAdminService` tới các abstraction có hợp đồng an toàn

### 20.1. Hiện trạng SaaS quản lý hợp đồng

Một sản phẩm SaaS có khách hàng **Acme**, **Beta** và **Gamma**. Đội phát triển tạo `GenericAdminService` nhằm tái sử dụng logic:

```ts
interface GenericAdminService {
  find(modelName: string, id: string): Promise<any>;
  update(modelName: string, id: string, patch: any): Promise<any>;
  executeJob(jobName: string, options: Record<string, unknown>): Promise<any>;
}
```

Sử dụng trong backend:

```ts
await adminService.update("contracts", contractId, request.body);
await adminService.executeJob("export", {
  tenantId: request.body.tenantId,
  documentId: request.body.documentId,
  approved: request.body.approved,
  outputBucket: request.body.outputBucket
});
```

Lớp này được gọi từ REST, GraphQL resolver, batch scheduler, support tool và worker. Tài khoản service có quyền đọc/ghi nhiều bảng, queue và bucket vì “cần phục vụ tất cả trường hợp”.

### 20.2. Abstraction trông tiện nhưng mất giới hạn bảo mật

| Thiết kế ban đầu | Rủi ro | Thiết kế lại |
| --- | --- | --- |
| `find(modelName, id)` | Caller chọn bất kỳ bảng và ID; IDOR/cross-tenant | Repository theo domain có tenant/object scope |
| `update(..., patch: any)` | Mass assignment trên role, tenant, owner, status | Command cụ thể: `renameContract`, `requestApproval` |
| `executeJob(jobName, options)` | Caller tự chọn hành động, scope, quyền và đích | Job registry scoped; worker chọn handler từ allowlist |
| Runtime DB superuser | Lỗi một wrapper làm lộ mọi tenant | Role runtime có quyền tối thiểu; DB policy bổ sung |
| `approved` từ request/message | Caller tự tạo bằng chứng authorization | Approved state được cấp từ workflow đáng tin, bind version |
| Bucket lấy từ request | Confused deputy ghi dữ liệu private ra public | Storage adapter chỉ ghi private; release dùng policy riêng |
| Route legacy gọi trực tiếp DB | Đi vòng service mới | Bỏ hoặc bảo vệ đường legacy tương ứng |
| Queue FIFO và worker chung không quota | Tenant A làm Beta bị treo export | Tenant-aware quota/fair scheduling, worker pool riêng khi cần |

**Không nên thay một `GenericAdminService` bằng hàng trăm lớp mơ hồ nhưng cùng dùng root credential.** Việc chia nhỏ API chỉ có giá trị nếu mỗi contract có **phạm vi, điểm kiểm tra và quyền thực tế đúng**. Tách `ReadReport`, `ExportReport`, `ApproveReport`, `PublishReport` khi các action có chính sách khác nhau là hợp lý; tách tùy tiện không có lợi cho bảo mật.

### 20.3. Kiến trúc đề xuất

```mermaid
flowchart TD
    USER["Client Acme / Beta / Gamma"] --> ENTRY["REST/GraphQL entry"]
    ENTRY --> ID["Identity + membership / verified context"]
    ID --> USECASE["Domain commands: Read, Rename, Export, Approve"]
    USECASE --> POLICY["Policy: actor + action + resource + tenant"]
    POLICY -->|"Permit"| REPO["Scoped repository / DB role"]
    POLICY -->|"Permit"| JOBS["Trusted job registry"]
    POLICY -->|"Deny / lỗi"| STOP["Không side effect"]
    JOBS --> WORKER["Worker scoped + idempotency"]
    WORKER --> PRIVATE[("Private export storage")]
    PRIVATE --> DOWNLOAD["Download PEP / scoped capability"]
    ADMIN["Control plane/IAM/support"] --> AUDIT["Audit + change control"]
    ADMIN --> REPO
```

**Các bảo đảm cụ thể phải thêm:** context được tạo từ nguồn xác thực; domain command kiểm tra action/object/field; DB scope và credential giảm quyền; job lấy từ nguồn đáng tin; worker không tin `approved=true` trong payload; output private và download độc lập; support có workflow đặc quyền riêng. Queue/quota và logging phải có giới hạn ảnh hưởng chéo.

### 20.4. Đường migration không làm mất kiểm soát

Trong thực tế có thể không đổi API một lần. Một kế hoạch an toàn:

1. Lập **inventory** tất cả lời gọi `GenericAdminService`: REST, GraphQL, cron, RPC, CLI, migration, support, worker.
2. Phân nhóm theo action/data classification và xác định các lời gọi **không thể gắn quyền**.
3. Tạo các domain command có contract và test security invariants; không export helper `unsafe` rộng để “tạm dùng”.
4. Đổi từng caller và **đối chiếu kết quả** ở môi trường thử, gồm xử lý lỗi và side effect.
5. Giới hạn DB/storage roles, vô hiệu đường trực tiếp hoặc dùng guard ở boundary cuối.
6. Đưa các misuse/negative/permission tests vào CI; theo dõi route còn dùng legacy API.
7. Xóa API rộng khi không còn consumer, hoặc giữ lại trong tool quản trị quyền riêng được kiểm soát và kiểm toán.

**Rủi ro migration:** nếu lớp mới kiểm tra quyền nhưng lớp cũ vẫn được gọi từ worker, bypass vẫn tồn tại. Một tính năng “secure” chưa hoàn thành khi chỉ có happy path mới chuyển; phải kiểm chứng **khả năng reachability** của các đường cũ và đặc quyền có thể sử dụng bên dưới.

## 21. Tiêu chí nghiệm thu và Quality Gates cho abstraction bảo mật

Nên định nghĩa **quality gates** theo mức ảnh hưởng trước khi merge hoặc phát hành:

| Gate | Điều kiện đạt | Ví dụ bằng chứng |
| --- | --- | --- |
| **Contract review** | Chủ sở hữu nêu input, actor, action, resource, side effects, failure và assumptions | ADR, API schema, security invariants |
| **API surface** | Không bộc lộ `skipAuth`, global context hoặc arbitrary privileged command ở giao diện công khai | Static type tests, code review, allowlist |
| **Negative tests** | Các misuse quan trọng bị từ chối và không side effect | Integration fixture và DB/queue/storage snapshot |
| **State/race tests** | Không bỏ bước, reuse approval, double publish hoặc TOCTOU | Stateful tests, concurrency harness |
| **Boundary tests** | Parser/HTTP/worker/storage không hiểu sai input hay scope | Fuzz corpus, HTTP tests, job/message tests |
| **Fault tests** | PDP/DB/KMS/queue lỗi không thành Permit | Fault injection và recovery evidence |
| **Effective permissions** | Credential runtime và control plane không rộng quá contract | DB GRANT/RLS tests, IAM/storage/KMS review |
| **Operational audit** | Tác vụ đặc quyền có audit không lộ secret và cách thu hồi quyền | Log review, access review, runbook |
| **Performance & limits** | Input/job/tài nguyên của một caller không gây DoS ngoài ngưỡng đã định | Load/quota tests kiểm soát |
| **Regression coverage** | Thêm endpoint/action không mở đường bypass | Route inventory, CI contract tests, security review |

Không phải mọi thay đổi nhỏ cần chạy toàn bộ stress/fuzz suite mỗi commit. Có thể phân lớp **fast checks trên PR**, **integration/fault tests trước release** và **đánh giá định kỳ** cho hạ tầng, nhưng phải bảo đảm các thay đổi có rủi ro cao không được phát hành khi thiếu evidence tương ứng.

### Một tiêu chí có thể dùng trong PR review

> “Phương thức mới truy cập tài liệu phải có negative test cross-tenant và object authorization; mọi kết quả Deny/Indeterminate không tạo side effect; credential runtime không có đường bypass đã biết; các giới hạn và rủi ro còn lại được ghi trong contract.”

Điều này cụ thể và review được hơn “đảm bảo an toàn”, đồng thời tránh phụ thuộc vào việc reviewer biết tất cả chi tiết ẩn bên trong lớp.

## 22. Architecture Decision Record: chọn abstraction domain-specific thay vì API admin chung

> **Bối cảnh:** Hệ thống SaaS dùng generic CRUD và generic job execution cho nhiều nghiệp vụ. Những lời gọi này yêu cầu developer tự nhớ authentication, tenant scope, field allowlist và trạng thái phê duyệt, dẫn tới lỗi khi có endpoint mới.
>
> **Mục tiêu:** Hạn chế các cách gọi nguy hiểm ngay tại API surface; củng cố policy và quyền thực thi ở những điểm không thể đi vòng; giảm phạm vi ảnh hưởng khi một caller hoặc worker bị chiếm.
>
> **Phương án A — Giữ generic CRUD/job API, thêm tài liệu hướng dẫn:** ít thay đổi nhưng yêu cầu kỷ luật thủ công, dễ sai khi có caller mới, hard-to-test security contract.
>
> **Phương án B — Domain-specific commands với verified context, state machine và scoped data adapters:** rõ action và quyền; khó gửi field nguy hiểm; dễ xây misuse/property tests; cần thêm lớp và kế hoạch migration.
>
> **Phương án C — Tách mọi domain thành service riêng có hạ tầng chuyên biệt:** có thể giảm một số blast radius nhưng tăng network/API/contracts, vận hành, CI/CD, IAM và rủi ro policy divergence.
>
> **Quyết định minh họa:** chọn B, dùng data/storage runtime roles đủ hẹp; chỉ áp C ở workload không tin cậy hoặc dữ liệu có yêu cầu cô lập cao. Đưa hoạt động support/admin vào interface và danh tính riêng có audit.
>
> **Bất biến:** không tự tạo principal/tenant từ body; không object-level bypass; không patch field đặc quyền; không tạo side effect khi Deny/Indeterminate; approval gắn version/digest; job/worker và download thực thi scope đúng.
>
> **Bằng chứng trước phát hành:** test CA-T01–CA-T36 phù hợp, type/contract review, property + stateful tests, fault injection, quyền DB/storage/IAM, test đường v1/GraphQL/batch và kiểm tra recovery sau lỗi.
>
> **Đánh đổi:** domain command nhiều hơn generic CRUD, có chi phí learning và bảo trì; cần quản lý policy contract và nâng cấp schema; đồng thời giảm việc mỗi caller tự thực thi các bước bảo mật.
>
> **Rủi ro còn lại:** code TypeScript có thể bị bypass bằng assertion, runtime process vẫn có quyền đã cấp, policy/identity/control plane là phụ thuộc chung; không cam kết chống attacker có quyền sửa binary hoặc superuser DB.
>
> **Điều kiện review lại:** thêm tenant sharing, quyền mới, API endpoint khác, tác vụ AI/worker xử lý input tùy ý, thay DB/RLS, đổi storage/IAM hoặc incident cho thấy abstraction bị dùng sai.

Một ADR có chất lượng nói rõ **tại sao API mới khó dùng sai hơn**, **ai thực thi cuối cùng**, **cơ chế nào vẫn chung** và **bằng chứng nào làm cơ sở chấp nhận rủi ro**. Nếu chỉ đổi tên phương thức mà giữ quyền và đường bypass như cũ, không thể coi là đã cải thiện bảo mật đáng kể.

## 23. Bài tập thực hành: kiểm thử một abstraction quản lý hồ sơ nhiều tenant

**Bối cảnh:** nền tảng quản lý hồ sơ cho ba tổ chức A, B và C. Mỗi tổ chức có thành viên và dữ liệu riêng. Một thành viên có thể thuộc hai tổ chức nhưng mang role khác nhau. Backend cung cấp `RecordManager`:

```ts
interface RecordManager {
  get(recordId: string): Promise<Record<string, unknown>>;
  update(recordId: string, fields: Record<string, unknown>): Promise<void>;
  export(recordId: string, bucket: string, approved: boolean): Promise<string>;
  publish(exportId: string): Promise<void>;
}
```

Hệ thống có những đặc điểm:

1. Token được xác thực ở REST gateway; GraphQL resolver có thể gọi manager trực tiếp.
2. Tenant được lấy từ header `X-Organization` do client tự gửi.
3. User Mai là admin ở A nhưng viewer ở B; quyền `isAdmin` được cache theo `userId` không chứa tenant.
4. `update` chuyển mọi field sang DB, gồm `ownerId`, `status`, `approvedBy`, `classification`.
5. `export` kiểm tra người dùng đã login rồi dùng DB service role đọc mọi tổ chức.
6. Queue nhận payload `{"recordId":"...","bucket":"...","approved":true}`; worker tin mọi trường.
7. Worker có quyền ghi mọi bucket, gồm `public-reports`; object key có thể biết từ `exportId`.
8. `publish` kiểm tra `approved` trên export nhưng không kiểm tra version của nguồn hoặc người nhận.
9. Nếu PDP không phản hồi, manager sử dụng `lastPermit` từ cache không có TTL.
10. Hai worker có thể publish cùng một export nếu queue redeliver.
11. Một endpoint v1 tải file chỉ kiểm tra `exportId`, không kiểm tra người yêu cầu.
12. Support có tài khoản sửa tenant mapping, thay IAM và xóa audit.

### Yêu cầu A — Viết threat model và hợp đồng

Nêu ít nhất **năm actor hoặc điểm tấn công**, bốn loại tài sản và **tám bất biến** bắt buộc. Với mỗi bất biến, ghi **đường thực thi đang vi phạm** và **tác dụng phụ cần kiểm tra**.

### Yêu cầu B — Thiết kế API khó dùng sai

Thay `RecordManager` bằng các command theo miền nghiệp vụ:

- Đọc bản ghi theo context tenant và object permission.
- Đổi tiêu đề với `expectedVersion`, không cho patch quyền sở hữu.
- Yêu cầu export private theo format được phép.
- Duyệt và publish theo trạng thái với approval gắn nội dung/version/recipient.
- Tải tệp theo object authorization/capability hợp lệ.

Mô tả cách `VerifiedTenantContext` được tạo, cách chống giả type từ JSON, quyền của worker và những thành phần có thể gọi DB/storage trực tiếp. Không chỉ dùng TypeScript interface để tuyên bố an toàn.

### Yêu cầu C — Thiết kế kiểm thử

Viết ít nhất **12 negative tests** và **ba positive tests**, gồm:

- Cross-tenant ID, user đa tenant có role khác nhau.
- Field `ownerId`, `approvedBy`, `classification` được thêm vào patch.
- Gửi `skipAuth`, `approved` và destination public từ client.
- API/GraphQL/route v1 đi vòng service hoặc gateway.
- PDP timeout và cache quyền stale.
- Job giả, job trùng và chạy sai thứ tự.
- Thay nội dung sau khi duyệt, gọi publish đồng thời.
- Tải file bằng object key/`exportId` của tenant khác.
- Worker credential cố ghi bucket public hoặc đọc tenant khác.
- Một luồng export hợp lệ và tải đúng người nhận.

Chọn tối thiểu **ba ca property-based**, **hai ca stateful**, **hai ca fault injection**. Với mỗi ca phải nêu oracle độc lập và quan sát **DB, queue, storage, audit, response** nào.

### Yêu cầu D — Review kiến trúc và ADR

Chỉ ra có nên tách worker pool theo tenant hay giữ dùng chung với scoped credential/quota, cách giảm quyền DB/IAM, và các điểm có thể bypass khi bỏ manager cũ. Viết ADR nêu **ba phương án**, kết quả được chấp nhận, chi phí migration, test evidence và rủi ro còn lại.

### Gợi ý tự đối chiếu

Một lời giải mạnh nên:

- Không để client tự quyết định tenant/role/approval hoặc đích xuất; mọi việc lấy từ **principal/membership/policy đáng tin**.
- Dùng **domain-specific commands**, field allowlist và trạng thái nghiệp vụ rõ ràng.
- Giữ kết quả private khi chờ duyệt và gắn approval vào **digest/version/recipient**; dùng điều kiện nguyên tử khi publish.
- Kiểm tra quyền cả ở API, worker, download và các đường phụ; **không coi message hoặc object key là bằng chứng quyền**.
- Hạn chế quyền DB/IAM thực tế; test credential runtime không có đường toàn cục ngoài phạm vi.
- Không tạo side effect khi Deny/Indeterminate; retry có idempotency và xử lý lỗi bền vững.
- Chứng minh cả **luồng bị từ chối đúng** và **luồng hợp lệ hoạt động bình thường**, có kiểm thử quyền hiệu dụng.

**Điểm cần tránh:** chỉ thêm một middleware “secure” rồi để GraphQL/worker v1 gọi thẳng repository; hoặc chỉ giới hạn TypeScript type trong khi body được ép kiểu và role DB vẫn có toàn quyền. Đó là cải tiến bề mặt API nhưng chưa giải quyết ranh giới thiết kế.

## 24. Checklist khi review abstraction “không thể bị lạm dụng”

Đối với một API/service/component mới, reviewer có thể sử dụng danh sách:

1. **Abstraction bảo đảm điều gì?** Có security contract với subject, action, resource, context, effects và failure không?
2. **Threat model nêu ai có thể dùng sai?** Người dùng, service, worker bị chiếm, partner, developer tích hợp và operator?
3. **Các bất biến có thể kiểm chứng không?** Không lộ dữ liệu, không đổi field đặc quyền, không effect khi Deny?
4. **Input nào do caller kiểm soát?** Có biến `tenantId`, `role`, `approved`, `destination`, `skipAuth` thành thẩm quyền không?
5. **Có hạn chế API surface không?** Bỏ các cờ nguy hiểm và command/field quá tổng quát khi không cần?
6. **Kiểu dữ liệu có giúp tránh dùng sai không?** Có nhãn `Verified`, typed result, typestate; đồng thời có validation runtime?
7. **Caller có thể tự dựng context giả không?** JSON, type cast, test-only helper hoặc public constructor có được kiểm soát?
8. **Authorization có theo object/action/tenant/field không?** Không chỉ authentication và không tái dùng role sai tenant?
9. **Mọi đường gọi có chịu guard không?** REST v1/v2, GraphQL, RPC, batch, cron, worker, CLI, support và storage?
10. **Đường dữ liệu bên dưới có giới hạn thật không?** Runtime DB role, RLS/tenant scope, IAM/KMS, bucket policy, network và secret?
11. **Đã kiểm tra confused deputy chưa?** Caller ít quyền có thể chọn resource/đích làm service cao quyền thực thi ngoài scope?
12. **Có trạng thái/sequence bắt buộc không?** DRAFT, VALIDATED, APPROVED, RELEASED hoặc workflow nghiệp vụ khác?
13. **Approval có gắn đúng bytes và version không?** Khi nội dung hoặc quyền đổi, có kiểm tra lại lúc sử dụng?
14. **Có xử lý concurrency và retry không?** Lock/version/idempotency, file private, queue redelivery, cleanup?
15. **Có kết quả Deny và Indeterminate rõ không?** Timeout hoặc lỗi có chuyển thành Permit/fallback quyền rộng?
16. **Input parser có bị fuzz và giới hạn tài nguyên không?** JSON/HTTP/URL/file/queue có các trường hợp biên và encoding?
17. **Có property-based và stateful tests không?** Oracle độc lập, seed tái hiện và ca hợp lệ?
18. **Có test side effect cuối không?** DB, queue, object store, email, search và audit, không chỉ HTTP status?
19. **Có test với quyền hiệu dụng không?** Worker credential có thật sự bị chặn khỏi DB/storage/policy không được phép?
20. **Có kiểm soát data leakage qua cache/CDN/log không?** Cache role theo tenant/action/object; metadata nhạy cảm được bảo vệ?
21. **Có chống noisy neighbor hoặc input gây exhaustion không?** CPU/RAM/time/concurrency/queue/DB pool theo hạn mức?
22. **Có CI/CD gate và người chịu trách nhiệm không?** Abstraction thay đổi có review security contract và regression test?
23. **Có ADR ghi đánh đổi và giới hạn không?** Không đánh đồng kiểu đẹp, interface đơn giản hay mã hóa với an toàn đầy đủ?
24. **Có điều kiện review lại không?** Khi thêm actor, endpoint, tenant sharing, quyền IAM, job, policy hoặc loại dữ liệu mới?

## Ghi nhớ

**Một abstraction bảo mật tốt không chỉ che độ phức tạp; nó phải làm rõ và cưỡng chế các điều kiện sử dụng an toàn.** Để hướng tới mục tiêu “không thể bị lạm dụng”, hãy **thiết kế security contract có bất biến rõ**, hạn chế API surface và quyền thực thi, không cho caller tự tạo danh tính/approval, và tách các thao tác đặc quyền theo action, object, tenant và trạng thái. Sau đó **cố gắng sử dụng sai abstraction** bằng misuse cases, negative/property-based/stateful/metamorphic/fuzz/fault tests, kiểm tra quyền DB/IAM thực tế và side effect cuối. Không bộ test hay kiểu dữ liệu nào chứng minh an toàn tuyệt đối; bảo đảm có giá trị khi **threat model, giả định, quyền runtime, đường đi vòng, bằng chứng kiểm thử và rủi ro còn lại** đều được nêu rõ trước triển khai.
