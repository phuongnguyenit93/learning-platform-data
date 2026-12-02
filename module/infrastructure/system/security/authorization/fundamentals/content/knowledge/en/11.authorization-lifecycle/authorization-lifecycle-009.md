# Xóa policy cũ: kết thúc vòng đời chính sách phân quyền một cách an toàn

Giả sử hệ thống ban đầu có policy `invoice-approval-v1`: mọi người mang role `manager` trong tenant đều được duyệt hóa đơn. Sau khi phát hiện nguy cơ tự duyệt, nhóm bảo mật phát hành policy `invoice-approval-v2` với điều kiện bổ sung: không được duyệt hóa đơn mình tạo, phải đúng tenant và hóa đơn phải ở trạng thái `pending`. Nếu chỉ xóa file policy `v1` trong một repository mà không kiểm tra các API, PDP, cache và background worker vẫn dùng phiên bản cũ, một số yêu cầu có thể **tiếp tục được cấp quyền theo quy tắc lỗi thời**.

**Xóa policy cũ** là bước kết thúc vòng đời của một định nghĩa hoặc phiên bản policy, không phải thao tác đơn giản xóa file. Công việc đúng gồm tìm phụ thuộc, xác định chính sách thay thế, ngừng cấp quyết định từ bản cũ, xử lý dữ liệu/phiên bản còn tồn tại, xác minh và lưu vết. Mục tiêu là **không cho các quyền cũ tồn tại ngoài ý muốn** và không để lỗi thiếu policy biến thành `ALLOW`.

Bài học thuộc chương **Authorization lifecycle** của module `SECURITY_AUTHORIZATION_FUNDAMENTALS`. Ta sử dụng mô hình **subject – action – resource – context** để quản lý thay đổi chính sách RBAC/ABAC, quyền cấp đối tượng và tenant, thực thi tại server, kiểm toán và kiểm thử lỗi truy cập.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **ngừng sử dụng**, **ngừng hiệu lực** và **xóa** policy; phân biệt xóa policy với thu hồi grant của người dùng.
2. Lập danh mục nơi tham chiếu tới policy cũ: API, PDP, PEP, PAP, PIP, role/grant, tenant, cache, token, job và file đã xuất.
3. Thiết kế quy trình chuyển sang policy mới, chặn PDP lỗi thời và xác minh **không mở rộng quyền ngoài dự kiến**.
4. Xử lý rollback, thiếu policy, đồng bộ nhiều dịch vụ, dữ liệu audit và thu hồi quyền.
5. Thực hành một ví dụ TypeScript và viết test xác nhận policy cũ **không còn quyết định** sau thời điểm ngừng hiệu lực.

## 2. “Xóa policy” thực sự có nghĩa là gì?

Một policy là tập quy tắc định nghĩa **khi nào một chủ thể được hoặc không được thực hiện hành động trên tài nguyên trong ngữ cảnh nhất định**. Policy có thể tồn tại dưới dạng mã, tệp cấu hình, bản ghi database, bộ quy tắc của một engine hoặc gói được PAP phát hành tới PDP.

| Thao tác | Ý nghĩa | Điều gì vẫn có thể còn tồn tại? |
| --- | --- | --- |
| **Deprecate** – đánh dấu sắp bỏ | Không nên tạo tham chiếu mới; lên kế hoạch thay thế | Bản cũ có thể còn được đánh giá cho tới lúc chuyển đổi |
| **Retire/Deactivate** – ngừng hiệu lực | Bản policy cũ không còn được dùng để ra quyết định mới | Bản lưu lịch sử, tham chiếu trong audit hoặc artifact còn tồn tại |
| **Delete/Purge** – xóa khỏi kho vận hành | Loại bỏ nội dung policy cũ khỏi nguồn cấu hình hoạt động theo quy trình | Log/audit và bản lưu trữ hợp lệ có thể vẫn được giữ riêng |
| **Revoke grant** – thu hồi quyền đã cấp | Xóa/vô hiệu hóa permission, role binding hoặc grant cho chủ thể | Định nghĩa policy có thể vẫn được sử dụng cho người khác |

**Không đồng nhất việc xóa một policy với thu hồi mọi quyền mà nó từng cho phép.** Một user có thể được cấp cùng action qua **policy khác, role khác, group khác hoặc grant trực tiếp**. Ngược lại, xóa một policy đang có hiệu lực mà chưa chuyển cấu hình có thể khiến ứng dụng thiếu quyết định, gây gián đoạn hoặc xuất hiện đường xử lý lỗi nguy hiểm.

### 2.1. Phân biệt ba loại dữ liệu

```text
Policy definition  : Điều kiện nào cho phép invoice:approve?
Grant / role       : User Lan được gán role approver tại tenant T1?
Runtime decision   : Lan có được approve hóa đơn INV-42 tại thời điểm này?
```

Muốn xóa **policy definition**, cần đảm bảo các grant/binding tham chiếu được di chuyển hoặc vô hiệu hóa rõ ràng. Muốn thu hồi quyền của **một user**, phải sửa grant/membership tương ứng và kiểm tra các đường cấp quyền khác; không nhất thiết phải xóa policy của toàn hệ thống.

### 2.2. Không phải policy cũ nào cũng cần xóa vật lý ngay

Một hệ thống thường cần giữ bản policy từng có hiệu lực để điều tra: vì sao `INV-42` được duyệt vào một thời điểm, policy version nào đã áp dụng, ai phê duyệt thay đổi. Do đó nên **tách kho policy đang hoạt động** khỏi **kho lưu lịch sử chỉ đọc, được phân quyền chặt**. Dữ liệu lịch sử không được tự động tải lại thành policy đang có hiệu lực.

Thời gian lưu, loại bỏ bí mật và quy tắc xóa vật lý phụ thuộc chính sách lưu trữ/pháp lý của hệ thống; **không xóa audit để che một quyết định cũ**. Khi có yêu cầu xóa dữ liệu bắt buộc, xử lý audit/lịch sử theo chính sách dữ liệu tương ứng, không tự giả định phải giữ vô hạn.

## 3. Những nơi policy cũ có thể còn được sử dụng

Khi bắt đầu xóa policy `v1`, hãy lập danh sách phụ thuộc trước khi thay đổi. Một thay đổi ở PAP **không tự bảo đảm** mọi PEP đã ngừng dùng policy đó.

| Điểm phụ thuộc | Ví dụ | Rủi ro nếu bỏ sót |
| --- | --- | --- |
| **PAP / policy registry** | `invoice-approval-v1` còn đánh dấu active | PDP mới vẫn tải v1 |
| **PDP service / sidecar** | Pod cũ giữ policy snapshot v1 trong bộ nhớ | Một phần request vẫn được đánh giá bằng v1 |
| **PEP / route middleware** | Endpoint `/invoices/:id/approve` trỏ trực tiếp `policyId=v1` | Gọi route cũ vẫn nhận quyền cũ |
| **Role/group/grant** | `manager → invoice-approval-v1` hoặc tenant override | Quyền cũ tồn tại qua liên kết cấp quyền |
| **PIP / attribute cache** | Membership, trạng thái hóa đơn, ACL lỗi thời | Policy mới đúng nhưng dữ liệu đánh giá sai |
| **Decision cache** | `PERMIT` cho An duyệt hóa đơn được cache 10 phút | Permit cũ tiếp tục được phục vụ sau thu hồi |
| **Access token/session** | Claim role hoặc permission còn hạn | Quyền được suy ra từ thông tin cũ nếu server tin tuyệt đối |
| **Background job** | Job đã xếp hàng lưu `isAllowed=true` hoặc policy v1 | Duyệt hóa đơn sau thời điểm v1 ngừng hiệu lực |
| **Xuất dữ liệu/signed URL** | File export tạo dưới v1, link tải còn hạn | Tài nguyên dẫn xuất vẫn lộ dù policy hiện tại cấm |
| **Đường API thay thế** | Admin API, GraphQL, batch, download, service-to-service | Một đường bỏ qua cơ chế mới |

### 3.1. Sơ đồ phụ thuộc và đường thực thi

```mermaid
flowchart TD
    A[PAP / policy registry] --> B[PDP chính]
    A --> C[Local PDP / sidecar]
    D[Grant, role, tenant membership] --> B
    D --> C
    E[PIP: owner, trạng thái, MFA] --> B
    E --> C
    F[API PEP] --> B
    G[Background worker PEP] --> C
    B --> H[Decision cache]
    C --> H
    H --> I[Thực thi trên dữ liệu]
    J[Revocation và policy version fence] --> B
    J --> C
    J --> F
    J --> G
```

Sơ đồ là mô hình minh họa; thiết kế thực tế có thể khác. Khi thu hồi `v1`, **mọi đường cấp permit** (kể cả cache/worker) cần tôn trọng chính sách và phiên bản còn hiệu lực. Nếu một đường không thể kiểm chứng phiên bản hiện tại, đường đó phải **fail closed**, không chuyển sang policy cũ để tăng tính sẵn sàng.

## 4. Quy trình an toàn: chuẩn bị → chuyển đổi → ngừng hiệu lực → xóa

### Bước 1: Kiểm kê và xác định phạm vi xóa

Xác định `policyId`, `version` (nếu tách riêng), owner, tenant được áp dụng, action/resource chịu tác động, danh sách binding và các PEP/PDP đang tham chiếu. Cần trả lời:

- Đây là một **phiên bản cũ** của cùng policy hay **một policy độc lập** không còn cần thiết?
- Policy đang **cho phép**, **từ chối**, hay **giới hạn** hành động gì? Xóa rule `DENY` đôi khi còn nguy hiểm hơn xóa rule `PERMIT`.
- Policy nào thay thế? Nếu không có, **quy tắc deny by default** cho những action cần bảo vệ được áp dụng ở đâu?
- Có tenant nào dùng **override riêng** hoặc workflow/batch chưa được cập nhật không?
- Bản cũ đang được dùng ở đường online, cache, background job, signed URL hay các quyết định đang chờ thực thi không?

### Bước 2: Định nghĩa trạng thái mục tiêu và tính chất bảo mật

Trước khi xóa, viết rõ behavior mong đợi của phiên bản thay thế. Ví dụ:

```text
Policy v1: manager ở T1 có thể approve mọi hóa đơn T1

Policy v2: manager ở T1 chỉ có thể approve INV trong T1 khi
           INV.status = pending
           AND INV.createdBy != subject.id
           AND subject.accountActive = true

Action không có grant hoặc policy hợp lệ: DENY
```

Nếu v2 được thiết kế **thu hẹp quyền**, yêu cầu an toàn là không có yêu cầu mà v1/các cache cũ cho phép nhưng v2 cấm lại tiếp tục thực thi sau thời điểm cắt chuyển. Với policy nâng quyền theo chủ đích, phải có review/phê duyệt riêng; không coi thay đổi quyền là hệ quả tự động của xóa policy.

### Bước 3: Chuẩn bị bản thay thế và kiểm thử trước khi phát hành

Tạo/chỉnh policy mới trong PAP, validate schema/ngữ nghĩa, thuật toán kết hợp (ví dụ deny-overrides), điều kiện tenant và object, kiểm tra thuộc tính bắt buộc từ PIP. Kiểm thử cả case `ALLOW` và `DENY`:

- Role đúng nhưng hóa đơn do chính người duyệt tạo phải bị từ chối.
- Role đúng nhưng khác tenant phải bị từ chối.
- Hóa đơn đã thanh toán, bị hủy hoặc không `pending` phải bị từ chối.
- PIP timeout hoặc thiếu `createdBy` phải **không cấp permit**.
- Rule `DENY` cấm một hành động không được vô tình mất hiệu lực khi gỡ v1.

Có thể dùng **shadow evaluation**: đánh giá song song v1 và v2 trên dữ liệu được phép trong môi trường an toàn, **chỉ v2/v1 đang được chọn làm authoritative mới quyết định thực thi**. So sánh những request có quyết định khác nhau để xác nhận đây là thay đổi mong muốn. Không gửi dữ liệu nhạy cảm hoặc bản sao policy sang môi trường thử nghiệm thiếu kiểm soát.

### Bước 4: Di chuyển tham chiếu, cấp quyền và điểm thực thi

Migrate các binding trong PAP/role/grant, cấu hình PEP và từng tenant từ v1 sang policy mới một cách tường minh. Không tự chuyển mọi người dùng từ v1 sang nhóm quyền rộng hơn chỉ để “không bị lỗi”. Với những policy không có bản thay thế, hãy ngừng liên kết grant và xác nhận yêu cầu sẽ bị từ chối theo thiết kế.

```text
Trước: role manager, tenant T1 -> policy invoice-approval-v1
Sau  : role manager, tenant T1 -> policy invoice-approval-v2

PDP/PEP chưa chuyển đổi? -> Không được dùng permit của v1 sau cutover
```

Đối với cập nhật nhiều thành phần, cần xác định chiến lược cắt chuyển **không tạo khoảng trống mở quyền**. Ví dụ, phát hành v2 sẵn sàng trước, sau đó đổi con trỏ phiên bản authoritative bằng thao tác có điều kiện; các consumer phải xác minh được con trỏ hiện tại hoặc từ chối khi chưa cập nhật. Một khoảng thời gian tạm từ chối truy cập có thể chấp nhận được hơn là dùng lại chính sách cũ trái quy định.

### Bước 5: Ngừng hiệu lực và chặn phiên bản cũ

Đánh dấu policy v1 **retired** trong nguồn có thẩm quyền và cập nhật **policy version fence** hoặc cơ chế tương đương để PEP/PDP từ chối quyết định gắn v1. Vô hiệu hóa/invalidate permit cache, snapshot/sidecar cũ, phiên quyền hay cơ chế token phụ thuộc vào v1. Kiểm soát các node mất kết nối hoặc khởi động lại với bản snapshot cũ.

**Không chỉ trông chờ số lượng pod báo đã cập nhật.** Node offline có thể quay lại hoặc một worker đang chạy có thể giữ config trong RAM. Nếu ranh giới hệ thống đòi hỏi thu hồi tức thì, cần kiểm tra phiên bản hợp lệ tại điểm quyết định/thực thi hoặc tại gateway đáng tin cậy, và chặn node không đáp ứng; một ACK rollout đơn thuần **không chứng minh** không còn đường thực thi v1.

### Bước 6: Quan sát, xác minh rồi mới xóa kho vận hành

Xác minh không có endpoint/job/PDP nào phát quyết định dựa trên v1, không còn binding active tới v1, cache/TTL đã xử lý và tất cả yêu cầu cần quyền vẫn được bảo vệ. Sau khi thỏa điều kiện kỹ thuật và quy trình phê duyệt, mới xóa/purge v1 khỏi **active policy store** hoặc artifact triển khai. Giữ dấu vết lịch sử theo chính sách lưu trữ riêng.

```mermaid
flowchart TD
    A[Kiểm kê và phân tích phụ thuộc] --> B[Soạn v2, test và review]
    B --> C[Migrate binding + PEP + PDP]
    C --> D[Cutover authoritative version]
    D --> E[Chặn quyết định v1, invalidate cache]
    E --> F{Đã xác minh mọi đường thực thi?}
    F -->|Chưa| G[Tiếp tục chặn node cũ và điều tra]
    G --> F
    F -->|Rồi| H[Retire/Purge v1 khỏi active store]
    H --> I[Lưu audit và giám sát hậu thay đổi]
```

## 5. Những bất biến cần bảo vệ trong lúc xóa

### 5.1. Không có policy hợp lệ thì không có permit

`NOT_APPLICABLE` (không policy áp dụng), `INDETERMINATE` (không đánh giá được), timeout, version mismatch hay dữ liệu PIP thiếu đều **không phải ALLOW**. PEP phải chặn request tới tài nguyên bảo vệ nếu không có `PERMIT` hợp lệ. Không viết nhánh xử lý như:

```ts
// SAI: không tìm thấy policy cũ lại chuyển thành cấp quyền.
const policy = await policyStore.findById("invoice-approval-v1");
if (!policy) return { effect: "ALLOW" };

// SAI: PDP gặp lỗi nhưng handler vẫn thực hiện.
try {
  await pdp.authorize(query);
} catch {
  logger.warn("policy not found");
}
await approveInvoice();
```

Thiết kế đúng chỉ thực thi `approveInvoice()` sau khi PEP nhận và kiểm tra **một quyết định cho phép từ policy còn hiệu lực**, mọi obligation bắt buộc đã đáp ứng và điều kiện ghi vẫn đúng.

### 5.2. Không vô tình gỡ rule DENY quan trọng

Nếu v1 có rule `DENY` cấm export tài liệu `restricted`, xóa v1 mà không đưa ràng buộc vào policy thay thế có thể làm một grant `document:export` khác trở nên quá rộng. Việc xóa cần phân tích **policy combining**: deny-overrides, permit-overrides, first-applicable hoặc tổ hợp điều kiện. Một rule không còn hiệu lực có thể làm thay đổi kết quả của nhiều rule khác.

### 5.3. Không “thừa kế” role của tenant khác

Grant `manager` trong `T1` không được tự áp dụng sang `T2` khi chuyển cấu hình từ policy cũ. `tenantId` phải lấy từ tài nguyên và membership đáng tin, không dùng giá trị route/body của client như bằng chứng quyền. Object-level authorization (owner, người tạo, quan hệ chia sẻ) vẫn là điều kiện phải đánh giá.

### 5.4. Không dùng quyết định cũ cho dữ liệu mới

Một `PERMIT` được tính lúc `t1` dựa trên `policy=v1`, `resource.status=pending` có thể đã lỗi thời tại `t2` khi policy v2 có hiệu lực hoặc trạng thái hóa đơn chuyển sang `paid`. Với thao tác ghi, cần transaction/conditional update/phiên bản bản ghi để chống **TOCTOU (time-of-check to time-of-use)**. Với job nền cần tái đánh giá tại thời điểm thực thi hoặc dùng bằng chứng ủy quyền còn hiệu lực theo chính sách hiện hành, không tin cờ `approved=true` trong payload cũ.

## 6. Ví dụ TypeScript: chặn xóa khi còn phụ thuộc và từ chối policy đã nghỉ

Ví dụ mô tả hai tầng: **control plane** (quản trị vòng đời policy) kiểm tra điều kiện trước khi đánh dấu retired; **data plane** (PEP) chỉ chấp nhận permit gắn đúng version còn hiệu lực. Các API/repository cụ thể là giao diện giả định do hệ thống triển khai; đây không phải công cụ xóa policy chạy độc lập.

### 6.1. Kiểm tra điều kiện nghỉ policy

```ts
type PolicyState = "DRAFT" | "ACTIVE" | "DEPRECATED" | "RETIRED";

type PolicyRecord = Readonly<{
  id: string;
  version: string;
  state: PolicyState;
  successorVersion: string | null;
}>;

type DependencyReport = Readonly<{
  activeRoleBindings: number;
  activeTenantOverrides: number;
  activePepRoutes: number;
  activePdpConsumers: number;
  pendingWorkerJobs: number;
  outstandingPermits: number;
  reportComplete: boolean;
}>;

type CutoverEvidence = Readonly<{
  authoritativeVersion: string;
  activeVersionFenceVerified: boolean;
  allKnownConsumersGated: boolean;
  revocationPropagationVerified: boolean;
  changeApproved: boolean;
}>;

type CheckResult =
  | { ok: true }
  | { ok: false; reasons: string[] };

function mayRetirePolicy(
  oldPolicy: PolicyRecord,
  dependencies: DependencyReport,
  evidence: CutoverEvidence,
): CheckResult {
  const reasons: string[] = [];

  if (oldPolicy.state !== "DEPRECATED") {
    reasons.push("POLICY_NOT_DEPRECATED");
  }
  if (!oldPolicy.successorVersion ||
      evidence.authoritativeVersion !== oldPolicy.successorVersion ||
      evidence.authoritativeVersion === oldPolicy.version) {
    reasons.push("SUCCESSOR_NOT_ACTIVE");
  }
  if (!evidence.changeApproved) reasons.push("CHANGE_NOT_APPROVED");
  if (!evidence.activeVersionFenceVerified ||
      !evidence.allKnownConsumersGated ||
      !evidence.revocationPropagationVerified) {
    reasons.push("OLD_CONSUMERS_NOT_SAFELY_BLOCKED");
  }
  if (!dependencies.reportComplete) reasons.push("DEPENDENCY_SCAN_INCOMPLETE");

  const dependencyCounts = [
    dependencies.activeRoleBindings,
    dependencies.activeTenantOverrides,
    dependencies.activePepRoutes,
    dependencies.activePdpConsumers,
    dependencies.pendingWorkerJobs,
    dependencies.outstandingPermits,
  ];
  if (dependencyCounts.some(n => !Number.isSafeInteger(n) || n < 0)) {
    reasons.push("INVALID_DEPENDENCY_COUNTS");
  } else if (dependencyCounts.some(n => n !== 0)) {
    reasons.push("ACTIVE_DEPENDENCIES_REMAIN");
  }

  return reasons.length > 0 ? { ok: false, reasons } : { ok: true };
}
```

Ví dụ: `activeRoleBindings=1` thì không thể ngừng hiệu lực an toàn theo workflow minh họa; cần chuyển hoặc vô hiệu hóa binding đó. `pendingWorkerJobs=1` phải được hủy, cập nhật hoặc đưa qua điểm tái kiểm tra quyền — **không được xóa policy và để job tự chạy không kiểm tra**.

**Giới hạn quan trọng:** `DependencyReport` và `CutoverEvidence` phải được **thu thập và kiểm chứng từ các nguồn điều khiển đáng tin**, không phải flag admin nhập tùy ý. Ngay cả `allKnownConsumersGated=true` cũng không bảo đảm phát hiện node không được kiểm kê. Triển khai production cần cơ chế version fence tại điểm thực thi và thay đổi trạng thái có điều kiện/transaction để tránh race trong lúc report được lập. Nếu policy cũ **không có successor** và chủ đích là loại bỏ hoàn toàn action, quy trình riêng phải chứng minh các đường gọi sẽ bị deny và dùng điều kiện phù hợp; hàm minh họa này cố ý yêu cầu successor để đơn giản hóa kịch bản migration.

### 6.2. PEP không nhận permit từ phiên bản cũ

```ts
type Effect = "PERMIT" | "DENY" | "INDETERMINATE";

type EvaluatedDecision = Readonly<{
  effect: Effect;
  policyId: string;
  policyVersion: string;
  subjectId: string;
  action: string;
  resourceId: string;
}>;

type VerifiedEnforcementContext = Readonly<{
  policyId: string;
  requiredVersion: string; // Từ source authoritative, không từ request.
  subjectId: string;
  action: string;
  resourceId: string;
}>;

function canEnforcePermit(
  decision: EvaluatedDecision | null,
  expected: VerifiedEnforcementContext,
): boolean {
  return decision !== null &&
    decision.effect === "PERMIT" &&
    decision.policyId === expected.policyId &&
    decision.policyVersion === expected.requiredVersion &&
    decision.subjectId === expected.subjectId &&
    decision.action === expected.action &&
    decision.resourceId === expected.resourceId;
}

// Cutover: invoice-approval-v2 đã là authoritative version.
const expected: VerifiedEnforcementContext = {
  policyId: "invoice-approval",
  requiredVersion: "v2",
  subjectId: "usr_lan",
  action: "invoice:approve",
  resourceId: "INV-42",
};

canEnforcePermit({
  effect: "PERMIT", policyId: "invoice-approval", policyVersion: "v1",
  subjectId: "usr_lan", action: "invoice:approve", resourceId: "INV-42",
}, expected);
// false: permit cũ không được dùng sau cutover.
```

Hàm trên **chỉ minh họa kiểm tra tương thích phiên bản/ngữ cảnh**; tự nó **không đủ để chứng minh permit là hợp lệ**. PEP thật còn phải xác thực nguồn quyết định PDP, tính toàn vẹn, đối tượng/tenant, thời hạn, membership/ACL hiện hành, nghĩa vụ bắt buộc và các ràng buộc liên quan. `requiredVersion` cần do hệ thống có thẩm quyền cung cấp, tránh cache lỗi thời hoặc bị client giả mạo. Nếu không lấy được phiên bản đang có hiệu lực, PEP phải **fail closed** đối với tài nguyên bảo vệ.

### 6.3. Cập nhật trạng thái phải có kiểm soát đồng thời

Với kho policy, không nên dùng logic:

```text
1. Đọc số dependency bằng 0.
2. Chờ một thời gian.
3. DELETE policy.
```

Giữa bước 1 và 3 có thể xuất hiện một binding mới hoặc worker tải phiên bản cũ. Cần **khóa thay đổi theo policy epoch**, đánh dấu deprecation để chặn tạo tham chiếu mới, kiểm tra lại với bản ghi/version được khóa hoặc transaction, sau đó retire/purge theo hợp đồng nhất quán. Nếu hệ thống phân tán không hỗ trợ transaction chung, dùng trạng thái/epoch có thẩm quyền, cơ chế đồng bộ và **PEP fail closed** trên consumer chưa cập nhật.

## 7. Version, rollout, cache và token: những rủi ro còn sót

### 7.1. Nhiều PDP đang chạy phiên bản khác nhau

Trong triển khai rolling update, PDP A có `v2` trong khi PDP B còn `v1`. Nếu cả hai đều có thể cấp permit mà không kiểm tra version fence, người gọi có thể gặp kết quả khác nhau theo load balancer hoặc cố gọi đường cũ.

Giải pháp: policy version/epoch được phát hành đáng tin cậy; PDP/PEP kiểm tra phiên bản có thẩm quyền và **không dùng bản cũ cho yêu cầu vượt thời điểm cutover**. Theo dõi phân phối policy và chặn/loại khỏi lưu lượng các consumer không đáp ứng yêu cầu. Một cờ `deployed=true` không đủ nếu runtime còn giữ snapshot cũ.

### 7.2. Decision cache và PIP cache

Key của decision cache có thể phải phân biệt subject, action, resource, tenant, policy version và các thuộc tính ngữ cảnh ảnh hưởng tới kết quả. Khi xóa policy, invalidate cache hoặc đảm bảo TTL và version fence làm **permit cũ không được sử dụng**. Cache của PIP về role, membership, owner, trạng thái tài nguyên cũng cần cập nhật tương ứng.

Không tái sử dụng permit cache của `invoice-approval-v1` trong khi PDP v2 không khả dụng với lý do “kết quả gần đây vẫn là ALLOW”. Nếu không chắc về trạng thái thu hồi, quyết định phù hợp là **không thực thi**.

### 7.3. Token và phiên đăng nhập

Một access token hoặc session có thể còn hiệu lực xác thực dù permission/role trong đó đã lỗi thời. Authentication hợp lệ không thay thế việc xác minh quyền tại điểm thực thi. Nếu hệ thống dùng claim quyền trong token, cần chiến lược token TTL, thu hồi, lookup bổ sung hoặc policy epoch phù hợp với thời gian thu hồi yêu cầu. Thay policy không nhất thiết phải đăng xuất toàn bộ người dùng, nhưng **không được cho token cũ tiếp tục khôi phục quyền đã thu hồi**.

### 7.4. Job nền và tài nguyên dẫn xuất

Ví dụ user gửi lệnh `invoice:approve` trước cutover nhưng job chạy sau cutover. Worker phải quyết định liệu yêu cầu còn hợp lệ theo v2, có được grandfathering có kiểm soát hay phải hủy. Nếu có ngoại lệ grandfathering, nó cần **policy rõ ràng với phạm vi/thời hạn**, không phải tự động chạy mọi job cũ. File export và signed URL từng cấp theo policy cũ cần có chiến lược expiry/revoke phù hợp; xóa policy không tự xóa bản sao dữ liệu.

## 8. Rollback khi policy mới gây sự cố

Giả sử policy v2 đã cấm tự duyệt hóa đơn nhưng làm nhầm khiến các manager hợp lệ cũng không duyệt được. Khôi phục v1 chỉ vì muốn hệ thống chạy trở lại có thể **tái mở quyền tự duyệt đã chủ động đóng**.

Thay vì fallback vô điều kiện, cần:

1. Phân biệt lỗi cấu hình, lỗi thuộc tính PIP và thay đổi policy có chủ đích.
2. Chọn phương án sửa v2, phát hành v3 hoặc rollback **sau đánh giá tác động lên quyền**, được chủ sở hữu phê duyệt.
3. Xác định các bất biến bảo mật không được bỏ: tenant, chống tự duyệt, object-level, deny rule trọng yếu.
4. Tạm từ chối thao tác nhạy cảm nếu chưa có phương án bảo vệ đầy đủ; truyền thông sự cố theo hợp đồng dịch vụ.
5. Kiểm chứng mọi PDP/PEP sử dụng phiên bản được phép và không còn permit cache từ phiên bản bị thu hồi.

**Rollback là thay đổi policy có thẩm quyền**, không phải mở cổng sau cho bản cũ. Bản lịch sử có thể phục vụ so sánh/khôi phục có kiểm soát, nhưng không được tự động chuyển lại thành `ACTIVE` khi một service khởi động lại.

## 9. Audit và chứng cứ xóa policy cũ

Việc ngừng/xóa policy là thao tác quản trị nhạy cảm. Nên ghi rõ **ai làm, tại sao, thay policy nào, phạm vi nào, bằng chứng đã kiểm tra và kết quả triển khai**. Ví dụ sự kiện audit control plane:

```json
{
  "event": "policy.retired",
  "policyId": "invoice-approval",
  "oldVersion": "v1",
  "authoritativeVersion": "v2",
  "affectedTenants": ["T1"],
  "changeTicket": "SEC-1842",
  "approvedBy": "security-owner",
  "dependencyScan": "PASS",
  "versionFence": "ENFORCED",
  "actorId": "usr_release_admin"
}
```

Ở data plane, log quyết định nên có `requestId`, subject, action, resource/tenant, `policyId`, version, effect, lý do, kết quả thực thi và mã lỗi. Tránh ghi token, cookie, khóa bí mật hoặc nội dung tài liệu nhạy cảm; log cần được bảo vệ khỏi sửa/xóa trái phép và có thời gian lưu phù hợp.

Các tín hiệu vận hành cần theo dõi sau cutover: số quyết định từ policy v1 (**mục tiêu không còn được thực thi**), số client/PDP chưa nhận policy mới, cache hit trên version cũ, tỷ lệ `INDETERMINATE`/deny bất thường, job chưa chuyển đổi và số case truy cập xuyên tenant/bỏ qua kiểm tra object-level. Một quyết định v1 còn được ghi nhận sau cutover là tín hiệu cần điều tra, **không có nghĩa chỉ cần xóa thêm file là xong**.

## 10. Ma trận kiểm thử trước và sau khi xóa

Để kiểm tra kỹ thuật, dùng unit test policy, integration test API/PEP/PDP/PIP, kiểm thử triển khai và fault injection. Cần so sánh behavior **trước, trong và sau** cutover, cả request đang xử lý dở.

| Ca kiểm thử | Điều kiện | Kết quả mong đợi sau cutover |
| --- | --- | --- |
| Manager hợp lệ | Cùng tenant, khác người tạo, hóa đơn `pending` | **PERMIT** theo v2 |
| Tự duyệt hóa đơn | Manager là `createdBy` | **DENY** |
| Hóa đơn đã thanh toán | Manager có role đúng nhưng trạng thái `paid` | **DENY** |
| Cross-tenant | Manager ở `T1` yêu cầu hóa đơn `T2` | **DENY** |
| Membership bị thu hồi | Phiên còn hợp lệ, membership đã inactive | **DENY** |
| Thiếu dữ liệu owner | PIP không trả `createdBy` | Không cấp permit; lỗi/`INDETERMINATE` |
| Policy v1 vẫn trong cache | Truy vấn trước đây từng được `PERMIT` theo v1 | Không thực thi permit v1 |
| PDP replica còn v1 | Request bị route tới replica lỗi thời | Chặn hoặc cập nhật, không dùng v1 để cấp quyền |
| Endpoint hardcode v1 | Một API chưa migrate binding | Integration test phát hiện, không được bypass |
| Tenant override còn trỏ v1 | Tenant riêng có cấu hình cũ | Không cắt chuyển thành công khi chưa xử lý |
| Job xếp hàng trước cutover | Worker chạy sau khi v2 active | Tái kiểm tra quyền theo hợp đồng mới |
| Policy không tìm thấy | PDP không tải được v1 hoặc v2 | **Fail closed**, không mặc định cho phép |
| Rule DENY cũ bị loại bỏ | Policy thay thế bỏ nhầm điều kiện cấm | Test regression phát hiện và chặn release |
| Bản rollback cũ | Một service khởi động lại và nạp v1 | v1 không tự trở lại active |
| Race khi purge | Binding mới được tạo sau dependency scan | Chặn tạo binding, retry scan hoặc dừng purge |
| Signed URL/file export cũ | Artifact vẫn còn sau khi xóa policy | Tuân thủ chính sách hiệu lực/expiry/revoke được định nghĩa |
| Action mới không có policy | `invoice:bulk-approve` chưa khai báo | **DENY** theo mặc định |
| Audit của v1 | Tra cứu sự kiện quyết định xảy ra trước cutover | Vẫn có chứng cứ truy vết theo retention |

### 10.1. Kiểm thử bất biến không dùng policy đã nghỉ

```text
Với mỗi request r thực thi sau thời điểm cutover:
  nếu r là thao tác được bảo vệ:
    PEP phải dùng policy version đang có hiệu lực
    và mọi thuộc tính bắt buộc còn hiệu lực;
    nếu không => không thực thi.

Với mỗi decision d từ PDP:
  nếu d.policyVersion thuộc tập RETIRED:
    PEP không được dùng d để cho phép thao tác.
```

Đừng chỉ kiểm tra mã HTTP. Với request bị từ chối hoặc lỗi, phải xác minh **không có hóa đơn bị duyệt, không có dữ liệu riêng tư được trả, không có file nhạy cảm được xuất**. Một handler có thể ghi DB trước rồi mới trả `403`, và đó vẫn là lỗ hổng thực thi.

### Bài tập tình huống

Hệ thống có policy `access-v1` cho role `editor` xem tất cả tài liệu trong tenant. Policy `access-v2` chỉ cho phép xem tài liệu được chia sẻ hoặc do chính user sở hữu. Đến 14:00, `v2` được công bố chính thức. Tại 14:05, một API còn dùng cache permit `v1`, một job nền giữ `policyVersion=v1`, và một bản policy v1 nằm trong kho lịch sử.

**Câu hỏi:** Có thể xóa file v1 khỏi kho active ngay lúc 14:05 không? Ba nơi dùng/vẫn giữ v1 cần xử lý ra sao? Nếu v2 gây lỗi, có nên tự fallback về v1?

**Đáp án:** Chưa nên coi việc xóa đã hoàn thành khi vẫn còn API/job có thể thực thi theo v1. API phải **không dùng permit cache v1**, cần chặn hoặc cập nhật đường thực thi. Job phải được tái đánh giá theo policy hiện hành hoặc xử lý theo một ủy quyền chuyển tiếp đã được chính sách phê duyệt; không tự dùng flag cũ. Bản lưu **lịch sử chỉ đọc** có thể được giữ theo retention nhưng không được tải lại thành policy active. Khi v2 lỗi, phải **fail closed** với thao tác nhạy cảm và sửa/phát hành bản mới hoặc rollback có phê duyệt; tự trở lại v1 có thể mở quyền đọc tài liệu không còn được phép.

## 11. Ghi nhớ

- **Xóa policy cũ là bước cuối của một chu trình** kiểm kê → kiểm thử/thay thế → migrate → cutover → chặn bản cũ → xác minh → purge, không chỉ xóa tệp cấu hình.
- **Policy definition khác role/grant và runtime decision**: xóa một policy không mặc định thu hồi mọi quyền hoặc làm biến mất kết quả `PERMIT` đã cache.
- Chú ý **PEP/PDP/PAP/PIP, tenant override, API, background job, token, cache và signed URL**; mọi đường thực thi nhạy cảm đều phải dùng policy và thuộc tính đáng tin cậy còn hiệu lực.
- **Policy bị thiếu, sai version hoặc không đánh giá được phải fail closed**. Không dùng cached permit hoặc last-known-good để tái mở quyền đã bị thu hồi.
- **Rollback** cần đánh giá lại ranh giới bảo mật; **audit/lịch sử** có thể được giữ có kiểm soát nhưng không được âm thầm hồi sinh policy retired.
- Kiểm thử cả **kết quả quyết định lẫn thao tác thực sự đã xảy ra**; phải phát hiện IDOR/BOLA, sai tenant, race condition, rule `DENY` bị mất và các consumer còn giữ phiên bản cũ.
