# Attribute-based Authorization (ABAC): Thiết kế phân quyền dựa trên thuộc tính

Một hệ thống quản lý hợp đồng cho phép hai người dùng cùng có vai trò `manager` nhưng chỉ một người được phê duyệt tài liệu: người thứ nhất thuộc phòng Tài chính, là thành viên dự án, hợp đồng đang chờ duyệt và số tiền trong hạn mức được giao; người thứ hai quản lý phòng khác và hợp đồng đã bị khóa. Nếu chỉ hỏi `role === "manager"`, ứng dụng có thể cấp quyền sai. **Attribute-based authorization (ABAC)** giải quyết nhu cầu diễn đạt quyết định quyền theo **nhiều thuộc tính đáng tin của chủ thể, tài nguyên, hành động và ngữ cảnh**, thay vì một danh sách vai trò tổng quát.

Tuy nhiên, thêm các điều kiện `if (user.department === document.department)` rải rác ở từng endpoint **chưa tạo một kiến trúc ABAC an toàn**. Giá trị `department` có nguồn nào, có thể giả mạo không, đã thay đổi chưa, được áp ở API/worker/download hay chưa, lỗi khi policy server không trả lời thì làm gì? Những câu hỏi này quyết định liệu ABAC thực sự hỗ trợ **least privilege, secure defaults, fail secure, defense in depth** và **complete mediation** hay chỉ khiến logic ủy quyền phức tạp hơn.

Bài **“Attribute-based authorization”** thuộc chương **Authorization design**, module **Secure Design Principles**. Mục tiêu của module là vận dụng nguyên tắc thiết kế an toàn như đặc quyền tối thiểu, mặc định an toàn, phòng vệ chiều sâu và xử lý lỗi theo hướng bảo vệ hệ thống; thực hành nhận diện ranh giới tin cậy, giảm bề mặt tấn công và đánh giá kiến trúc trước triển khai. Trong phạm vi đó, bài viết tập trung vào **thiết kế, triển khai có kiểm soát và kiểm thử ABAC**, không chỉ cú pháp một policy engine.

**Kết quả học tập:** người học có thể xây security contract cho ABAC; xác định nguồn và mức tin cậy của từng attribute; mô hình hóa chính sách actor–action–resource–environment; phân biệt ABAC với RBAC, ACL và ReBAC; bố trí PEP/PDP/PIP/PAP; kiểm soát cache và trạng thái bất đồng bộ; viết test cho các trường hợp thiếu/sai/stale thuộc tính; lựa chọn kiến trúc và ghi lại quyết định bằng ADR.

## 1. ABAC là gì và phân quyền theo thuộc tính để làm gì?

**ABAC (Attribute-Based Access Control)** là cách xác định quyền truy cập bằng cách đánh giá **các thuộc tính của chủ thể, đối tượng/tài nguyên, hành động và ngữ cảnh** theo một tập chính sách. Ở một hệ thống cụ thể, quyết định có thể phụ thuộc nhiều điều kiện cùng lúc:

> Cho phép user xuất báo cáo khi user đang thuộc tenant sở hữu báo cáo, có quyền `report.export`, báo cáo chưa bị khóa, mức phân loại của báo cáo phù hợp với phạm vi truy cập và mục đích xuất đã được cho phép.

Điểm quan trọng: **thuộc tính không phải một giấy phép tự thân**. User có `department=Finance` không tự được đọc mọi tài liệu Finance. Chính sách phải xác định **thuộc tính nào được dùng, kết hợp ra sao và nguồn nào có thẩm quyền cấp**.

### Bốn nhóm thông tin thường dùng

| Nhóm | Ví dụ thuộc tính | Câu hỏi bảo mật |
| --- | --- | --- |
| **Subject (chủ thể)** | `principalId`, tổ chức, bộ phận, `employmentStatus`, quyền đã xác minh, mức xác thực | Ai đang yêu cầu và những đặc tính nào đáng tin? |
| **Resource (tài nguyên)** | `ownerId`, `tenantId`, `classification`, `projectId`, `status`, số tiền, nhãn dữ liệu | Đối tượng nào, trạng thái hiện tại và phạm vi bảo vệ ra sao? |
| **Action (hành động)** | `read`, `update`, `approve`, `export`, `share`, `delete` | Thao tác cụ thể có tác dụng gì và quyền riêng nào cần? |
| **Environment (ngữ cảnh)** | thời điểm, môi trường production, mức xác thực, nguồn kết nối có tín hiệu tin cậy, tình trạng phiên | Tại thời điểm thực thi có điều kiện bổ sung không? |

ABAC không yêu cầu chính sách nào cũng phải dùng đủ bốn nhóm. Một policy đơn giản có thể chỉ cần tenant và action; dùng quá nhiều thuộc tính không liên quan làm tăng chi phí, độ khó kiểm chứng và nguy cơ từ dữ liệu stale.

### Ví dụ dễ hiểu

```text
Subject:
  userId = "u-17"
  tenantId = "tenant-A" (đã xác minh)
  department = "Finance"
  employmentStatus = "ACTIVE"

Resource:
  reportId = "r-92"
  tenantId = "tenant-A"
  department = "Finance"
  status = "DRAFT"
  classification = "INTERNAL"

Action:
  "report.read"

Environment:
  sessionAssurance = "STANDARD"

Decision:
  PERMIT nếu mọi điều kiện của policy phù hợp.
```

Nếu cùng user yêu cầu `report.publish`, có thể cần **hạn mức, trạng thái `APPROVED`, xác thực mạnh hơn và quyền phát hành riêng**. Không nên dùng một cờ `canAccessReport` cho mọi action chỉ vì cùng resource.

## 2. ABAC, RBAC, ACL và ReBAC khác nhau ra sao?

Các mô hình có thể **bổ trợ lẫn nhau**, không phải các lựa chọn loại trừ tuyệt đối.

| Mô hình | Ý tưởng chính | Thế mạnh | Điểm cần lưu ý |
| --- | --- | --- | --- |
| **RBAC** | Quyền gắn với role của user/service | Dễ quản trị quyền theo chức danh hoặc nhiệm vụ ổn định | Bùng nổ role nếu cần quá nhiều điều kiện tenant, owner, thời gian, trạng thái |
| **ACL** | Danh sách chủ thể/quyền gắn trực tiếp với resource | Hữu ích cho chia sẻ một đối tượng cụ thể | Khó quản trị hàng loạt hoặc đối soát khi số object tăng |
| **ReBAC** | Quyền dựa vào quan hệ giữa subject và resource | Diễn đạt `owner`, `member-of`, `parent-child`, chia sẻ nhiều cấp | Cần hệ thống quan hệ nhất quán, chống quan hệ giả/stale, kiểm soát đường truy vấn |
| **ABAC** | Quyết định dựa trên thuộc tính đã xác minh và policy | Linh hoạt với tổ chức, nhãn, trạng thái, ngữ cảnh và action | Cần nguồn thuộc tính đáng tin, chính sách dễ kiểm thử, kiểm soát độ trễ/freshness |

Ví dụ: user có role `approver` (RBAC), phải có quan hệ `project.member` với tài liệu (ReBAC), thuộc cùng tenant và không bị đình chỉ (ABAC), đồng thời document có ACL chia sẻ tường minh nếu thuộc nhóm đặc biệt. Một hệ thống có thể dùng **RBAC để xác định nhóm quyền ban đầu, ReBAC để xác định quan hệ với tài nguyên và ABAC để áp điều kiện bổ sung**.

### Role cũng có thể được xem như một thuộc tính

Trong policy ABAC, `role = "manager"` có thể là một subject attribute. Việc sử dụng thuộc tính role **không làm mất giá trị của RBAC**; hãy coi role là tín hiệu cấp quyền theo trách nhiệm, còn ABAC thêm điều kiện theo resource, ngữ cảnh và mục đích.

**Không nên chọn ABAC chỉ vì “linh hoạt hơn”**. Nếu sản phẩm có vài quyền rõ ràng và không có yếu tố động, một mô hình RBAC/ACL đơn giản, được thực thi nhất quán, có thể dễ kiểm toán hơn một engine policy phức tạp.

## 3. Trục bảo mật: quyền được cấp theo hợp đồng nào?

Một yêu cầu ủy quyền nên được mô hình thành:

```text
authorize(
  verifiedSubject,
  action,
  trustedResourceAttributes,
  verifiedEnvironment
) -> Decision
```

Ở đây `Decision` không phải một boolean trả tự do không có nguồn; nó biểu diễn chính sách đã đánh giá các điều kiện bảo mật cần thiết. Khi thiết kế, cần xác định:

1. **Actor:** end-user, service/workload hay actor được ủy quyền thay người dùng?
2. **Action:** `invoice.read`, `invoice.approve`, `invoice.pay` có phải quyền khác nhau không?
3. **Resource:** ID, tenant, owner, classification, state, version lấy ở đâu?
4. **Context:** token/phiên, delegation, mức xác thực, thời điểm, nguồn kết nối phù hợp.
5. **Decision:** `PERMIT`, `DENY`, lỗi thiếu bằng chứng hoặc policy không xác định.
6. **Enforcement:** điểm nào bảo đảm không có side effect khi không có Permit?
7. **Audit:** bằng chứng nào ghi lại đúng principal/action/resource/policy version?

**Authentication xác minh danh tính; authorization quyết định quyền.** Token hợp lệ không đồng nghĩa caller được phê duyệt hóa đơn. Endpoint nhận đúng JSON không đồng nghĩa số tiền trong hóa đơn đủ điều kiện thanh toán.

### Ranh giới tin cậy với input của client

Một request như sau:

```json
{
  "invoiceId": "inv-731",
  "tenantId": "tenant-B",
  "department": "Finance",
  "isAdmin": true,
  "approved": true
}
```

chỉ thể hiện **ý định và dữ liệu tự khai**. `tenantId` phải được đối chiếu với membership và resource; `department`, `isAdmin` không được coi là thuộc tính đáng tin nếu chỉ do caller nhập; `approved` phải lấy từ workflow/nguồn nghiệp vụ có thẩm quyền. Một policy ABAC kết hợp nhiều claim giả không “an toàn hơn” chỉ vì nhiều điều kiện.

## 4. Security invariants cho ABAC trước khi triển khai

Viết các điều **không được phép xảy ra** để policy và test có tiêu chuẩn độc lập:

> **AB-01 — Default deny:** Không có policy `PERMIT` hợp lệ cho subject–action–resource–context thì không thực hiện thao tác nhạy cảm.

> **AB-02 — Attribute provenance:** Thuộc tính có ảnh hưởng tới quyền phải có nguồn được tin cậy, phạm vi hiệu lực và cách xác minh; client không tự nâng role, tenant, classification hoặc approval.

> **AB-03 — Object và tenant scope:** Actor tenant A không đọc/sửa/xuất dữ liệu tenant B chỉ vì có role giống nhau hoặc biết resource ID.

> **AB-04 — Action-specific decision:** Quyền `read` không tự cấp `approve`, `share`, `export`, `delete` hoặc `pay`.

> **AB-05 — Resource state/version:** Quyết định phụ thuộc trạng thái hoặc nội dung tài nguyên phải còn hợp lệ ở điểm sử dụng; không dùng approval cũ cho object đã đổi theo cách làm mất điều kiện quyền.

> **AB-06 — Complete mediation:** REST, GraphQL, RPC, batch, job, worker, tải file và truy cập storage phải qua kiểm soát có hiệu lực phù hợp; không có đường legacy đi vòng.

> **AB-07 — Fail secure:** Thiếu thuộc tính bắt buộc, stale không còn trong giới hạn, PDP timeout, lỗi issuer/PIP hoặc policy `Indeterminate` không biến thành Permit.

> **AB-08 — Least privilege bên dưới:** Runtime DB/storage/KMS/IAM không cấp quyền toàn cục mà actor có thể lợi dụng để vượt chính sách nghiệp vụ.

> **AB-09 — Không lẫn quyền user và workload:** Service identity hợp lệ không tự biến request của user thành hành động có quyền trên mọi object.

> **AB-10 — Audit và khả năng giải thích:** Quyết định nhạy cảm có policy version, nguồn thuộc tính, subject/action/resource phù hợp để điều tra mà không để lộ token/dữ liệu nhạy cảm trong log rộng quyền.

Một bất biến phải có **thành phần chịu trách nhiệm và test có thể làm nó thất bại**. Ví dụ AB-03 không chỉ cần unit test trả Deny; còn cần thử đường query/storage thực tế và quan sát object nào bị đọc/ghi.

## 5. Quy tắc ABAC không phải `if` rải rác ở mọi controller

Một cách cài đặt dễ xuất hiện khi sản phẩm nhỏ:

```ts
// Anti-pattern minh họa: kiểm tra phân quyền rải rác, thiếu action/resource.
if (req.user.role === "manager" && req.body.department === "Finance") {
  await invoices.approve(req.params.id);
}
```

Lỗi có thể bao gồm: `req.body.department` tự khai, role không có tenant scope, invoice thuộc tenant khác, trạng thái không phù hợp, không kiểm tra hạn mức, và side effect có thể diễn ra trước kiểm tra cuối. Khi nhóm viết endpoint v2, batch hoặc worker, logic dễ bị copy sai.

**Hướng thiết kế tốt hơn:** chuẩn hóa **security contract**, tìm attribute có thẩm quyền, sử dụng **Policy Enforcement Point (PEP)** nhất quán và policy có thể review/test. Việc có PDP tập trung giúp tái sử dụng quyết định nhưng **không xóa trách nhiệm của mỗi điểm thực thi**; tài nguyên và side effect nằm ở đâu, ở đó phải có bảo vệ đủ theo threat model.

## 6. Kiến trúc PEP, PDP, PIP và PAP

Một kiến trúc phân quyền dựa trên policy thường phân tách bốn trách nhiệm:

| Thành phần | Tên đầy đủ | Trách nhiệm chính | Lỗi cần tránh |
| --- | --- | --- | --- |
| **PEP** | Policy Enforcement Point | Chặn thao tác cho tới khi có quyết định cho phép, bảo vệ side effect | Gọi PDP nhưng bỏ qua `DENY`, hoặc chỉ đặt ở gateway trong khi worker bypass |
| **PDP** | Policy Decision Point | Đánh giá policy trên bộ thuộc tính được cung cấp/xác minh | Tin thuộc tính do client tự khai, mặc định Permit khi thiếu field |
| **PIP** | Policy Information Point | Cung cấp thuộc tính về subject/resource/environment từ nguồn có thẩm quyền | Trả dữ liệu cache không rõ tuổi, tenant context sai, nguồn bị giả |
| **PAP** | Policy Administration Point | Quản lý vòng đời policy: tạo, phê duyệt, triển khai, phiên bản và rollback | Cho người dùng tự sửa policy, deploy cấu hình chưa duyệt |

Đây là các **vai trò logic**, không bắt buộc triển khai bốn microservice tách biệt. Trong hệ thống nhỏ, PEP và PDP có thể cùng process; trong hệ thống lớn, PDP là thư viện nhúng hoặc dịch vụ dùng chung, PIP kết nối HR, IdP, project registry và resource DB. Điều quan trọng là **quyền sở hữu và nguồn tin cậy**, không phải tên service.

### Sơ đồ đường quyết định

```mermaid
flowchart TD
    U["End-user hoặc workload"] --> API["API / Worker entry"]
    API --> AUTHN["Identity verification"]
    AUTHN --> PEP["PEP: action + resource + verified principal"]
    PEP --> PDP["PDP: evaluate policy version"]
    PDP --> PIP["PIP: membership, owner, state, classification"]
    PIP --> DB[("Nguồn thuộc tính có thẩm quyền")]
    PAP["PAP: policy review / approval / versioning"] --> PDP
    PDP -->|"PERMIT với điều kiện đầy đủ"| PEP
    PDP -->|"DENY / INDETERMINATE"| STOP["Không side effect nhạy cảm"]
    PEP -->|"Enforce Permit"| EFFECT["DB / Queue / Storage / Payment"]
    EFFECT --> AUDIT["Audit outcome theo scope"]
```

**Điểm dễ bị bỏ sót:** nếu API trước khi gọi PEP đã enqueue một job, tạo presigned URL hoặc ghi object private sang bucket public thì PEP **không còn chặn được toàn bộ side effect**. Các hành động tiền xử lý cần được phân loại: việc đọc thông tin đầu vào đã cần quyền chưa; việc tạo draft private có được phép không; bước nào **không thể đảo ngược**?

### PEP ở nhiều tầng để chống bypass

- **API/controller:** ngăn caller trái quyền gọi action.
- **Domain service:** bảo vệ action nghiệp vụ và chuyển trạng thái.
- **Async worker:** xác minh lại scope/job/trạng thái ở lúc thực thi hoặc grant có hiệu lực đã thiết kế.
- **Repository/DB:** query theo tenant và quyền DB/RLS phù hợp; không chỉ controller filter.
- **Object download:** kiểm tra quyền trên file hoặc capability trước khi phát tệp.
- **Control plane:** bảo vệ thay policy, IAM, tenant mapping và thay đổi code thực thi PEP.

Không phải mọi request cần gọi PDP qua mạng nhiều lần. Có thể chọn cơ chế **policy nhúng, token có scope, cache quyết định có giới hạn** để đạt SLO, nhưng phải chứng minh hiệu lực, nguồn, thu hồi và không bypass.

## 7. Nguồn thuộc tính đáng tin: dữ liệu quyết định mạnh bằng provenance

Một policy logic hoàn hảo vẫn sai khi **thuộc tính đầu vào sai hoặc bị điều khiển bởi actor ít quyền**. Thiết kế ABAC bắt đầu bằng inventory thuộc tính.

| Attribute | Nguồn có thể có thẩm quyền | Rủi ro nếu nguồn sai | Quy tắc đề xuất |
| --- | --- | --- | --- |
| `principalId` | Session/token đã verify từ IdP được tin cậy | Spoofing danh tính | Không lấy từ body/header tự khai |
| `tenantMembership` | Membership service hoặc DB có owner | Đọc/ghi chéo tenant | Kiểm tra membership còn active và scope hiện hành |
| `department` | HR/identity directory được quản trị | User tự đổi bộ phận để đọc dữ liệu | Dùng nguồn đã kiểm soát cập nhật, không tin profile tự sửa |
| `employmentStatus` | HR/source-of-record | Nhân viên đã nghỉ vẫn có quyền | Đánh giá độ mới và thời gian thu hồi |
| `resourceOwner` | Resource database có kiểm soát | Client tự đổi owner để cấp quyền | Không cho patch owner như field thường |
| `resourceTenant` | Data registry/repository | Tenant ID trong URL/body được dùng làm authority | Query theo verified context và resource record |
| `classification` | Data owner/policy/label authority | Caller hạ nhãn Restricted thành Public | Nhãn phải có nguồn, version và quyền thay đổi |
| `approvalState` | Workflow/state machine đáng tin | `approved=true` trong queue | Đọc từ registry hoặc verify grant ràng buộc version |
| `requestTime` | Đồng hồ hệ thống đáng tin tương đối | Caller chọn giờ để qua ca làm việc | Có clock policy, không dùng giờ client tự khai |
| `deviceAssurance` | Hệ thống kiểm chứng thiết bị khi phù hợp | User sửa `deviceTrusted=true` | Chỉ dùng assertion có nguồn xác minh và expiry |
| `networkOrigin` | Proxy/network control được tin cậy | `X-Forwarded-For` giả | Không coi IP header tự khai là quyền |

### Attribute contract

Mỗi attribute quan trọng nên có:

1. **Tên và nghĩa:** `projectMember` nghĩa là thành viên được giao quyền nào hay chỉ được ghi tên trong danh sách?
2. **Authority:** nguồn nào có quyền cấp/cập nhật/thu hồi?
3. **Type/domain:** boolean, enum, set, label hay number có đơn vị; phân biệt `undefined`, `null`, chuỗi rỗng.
4. **Scope:** tenant, project, object, environment, subject, action.
5. **Freshness/TTL:** dữ liệu cũ đến mức nào còn chấp nhận được với mỗi action?
6. **Integrity/provenance:** nguồn xác thực, chữ ký hoặc truy vấn có điều kiện, cách phát hiện lỗi.
7. **Failure behavior:** thiếu giá trị, mâu thuẫn, timeout hoặc nguồn không sẵn sàng xử lý thế nào?
8. **Privacy:** thuộc tính có nhạy cảm không; PDP/log có thật cần giá trị đầy đủ không?

**Ví dụ:** một claim `department=Finance` trong JWT đã ký có thể đáng tin là **IdP từng xác nhận** bộ phận tại lúc token phát hành, nhưng không bảo đảm nhân viên **vẫn thuộc Finance ngay bây giờ**. Với quyền đọc dữ liệu rất nhạy cảm, có thể cần truy vấn membership/role hiện hành hoặc dùng thời hạn token/quyết định phù hợp.

## 8. Attribute freshness: sự khác biệt giữa “đúng lúc phát hành” và “đúng lúc thực thi”

Một người có thể được giao dự án lúc 09:00 nhưng bị thu hồi lúc 09:10; token hoặc cache còn giữ `projectMember=true` tới 10:00. Một policy ABAC có điều kiện `member=true` vẫn cho phép nếu dựa trên dữ liệu stale.

### Chọn chiến lược theo mức nhạy cảm

| Mức rủi ro của action | Gợi ý kiểm chứng | Đánh đổi |
| --- | --- | --- |
| Đọc tài liệu Internal có quyền ổn định | Token/attribute cache TTL giới hạn, invalidate theo sự kiện khi có | Trễ thu hồi trong cửa sổ đã thỏa thuận |
| Xuất dữ liệu Confidential | Quyền hiện hành/label tại lúc tạo export và tại điểm phát hành theo chính sách | Tăng số lần đọc thuộc tính và latency |
| Duyệt chi phí | Membership, hạn mức, resource state/version kiểm tra sát transaction | Phải xử lý race/concurrent decisions |
| Hoàn tiền hoặc thay IAM | Kiểm tra action/resource/context hiện hành và phê duyệt/grant đặc biệt | Phụ thuộc nguồn policy và hệ thống trạng thái |

### Không biến cache thành nguồn thẩm quyền riêng

Một cache có `roles[userId] = ["admin"]` là sai khi role khác nhau giữa tenant hoặc resource. Với ABAC, cache key và decision context có thể cần **subject, tenant, action, resource/attribute version, policy version và những environment conditions có ý nghĩa**. Mức chi tiết phụ thuộc chính sách; cache toàn bộ request mà không rõ TTL và invalidation thường rủi ro.

**Không lưu quyết định Permit vô thời hạn.** Policy có thể thay, tài nguyên đổi owner/classification, user hết membership, hoặc device assurance thay đổi. Một cache có thể được chấp nhận nếu **staleness nằm trong mô hình rủi ro đã duyệt** và có cơ chế bảo vệ khi mất kết nối nguồn.

### TOCTOU

**Time of Check to Time of Use** xảy ra khi điều kiện đúng ở thời điểm PDP đánh giá nhưng sai lúc thao tác ghi:

```text
10:00:00  Request kiểm tra invoice.status = PENDING, amount = 1.000.
10:00:01  Người khác tăng amount lên 10.000 hoặc đóng trạng thái.
10:00:02  Worker duyệt dựa trên snapshot cũ.
```

Để tránh, gắn quyết định với **resource version/content digest**, dùng transaction, optimistic concurrency, kiểm tra trạng thái tại điểm commit hoặc grant được thiết kế rõ. Tần suất recheck phụ thuộc nghiệp vụ, nhưng **không được mặc định một Permit cũ là vĩnh viễn**.

## 9. Policy expression: cú pháp rõ nhưng phải chống rối logic

Một policy ABAC nên diễn đạt theo **ý nghĩa nghiệp vụ** chứ không thành hàng trăm biểu thức khó review. Ví dụ:

> **Cho phép `invoice.approve`** nếu chủ thể active, có quyền `invoice.approve` trong tenant của invoice, thuộc phạm vi được giao, invoice đang Pending, số tiền không vượt hạn mức được duyệt, người phê duyệt không phải người tạo invoice nếu chính sách yêu cầu tách nhiệm vụ, và không có lệnh cấm hoặc legal hold áp dụng.

### Policy mô tả dạng JSON giả lập

```json
{
  "policyId": "invoice-approve-v3",
  "action": "invoice.approve",
  "effect": "PERMIT",
  "allOf": [
    {"subject.employmentStatus": "ACTIVE"},
    {"subject.tenantId": {"equalsAttribute": "resource.tenantId"}},
    {"subject.permissions": {"contains": "invoice.approve"}},
    {"resource.status": "PENDING"},
    {"resource.amount": {"lteAttribute": "subject.approvalLimit"}},
    {"resource.createdBy": {"notEqualsAttribute": "subject.id"}},
    {"environment.sessionAssurance": {"atLeast": "STRONG"}}
  ]
}
```

JSON trên **không phải một ngôn ngữ policy tiêu chuẩn hoặc cấu hình chạy trực tiếp**. Nó mô tả contract để thảo luận và test. Nếu số tiền có nhiều currency hoặc hạn mức theo dự án, policy phải quy định **cùng đơn vị, đồng tiền, phiên bản tỷ giá/quy tắc chuyển đổi**; không so sánh hai số mà thiếu ngữ cảnh.

### Tránh “policy explosion”

Sự linh hoạt của ABAC có thể tạo hàng trăm điều kiện thiếu nhất quán. Các cách kiểm soát:

- Đặt tên action cụ thể; không dùng `manage` cho mọi thao tác.
- Chia chính sách thành **base tenant rule, resource-specific rule, action rule, deny/exception rule** theo logic dễ kiểm tra.
- Có bảng quyết định cho các ngoại lệ và xung đột.
- Viết unit, property-based và regression tests cho từng policy.
- Quản trị policy như mã nguồn: owner, reviewer, version, môi trường, rollback và audit.
- Tránh lạm dụng attribute có nguồn yếu chỉ để “làm policy linh hoạt”.

## 10. Quyết định `PERMIT`, `DENY`, `INDETERMINATE` và nghĩa vụ đi kèm

Một PDP nên phân biệt:

| Kết quả | Ý nghĩa | Hành vi PEP đối với thao tác nhạy cảm |
| --- | --- | --- |
| **PERMIT** | Có đủ điều kiện và policy cho phép đúng yêu cầu | Chỉ thực hiện action/resource/condition đã được duyệt |
| **DENY** | Chính sách từ chối hoặc không có policy cho phép theo default-deny | Không tạo side effect bị cấm |
| **INDETERMINATE** | Không đánh giá tin cậy được do lỗi nguồn, policy, attribute, timeout | Không tự coi là Permit; hold/reject theo workflow |
| **NOT_APPLICABLE** (nếu engine hỗ trợ) | Policy cụ thể không áp dụng | Policy combining/default-deny quyết định cuối; không coi là Permit |

Các engine có tên kết quả khác nhau; không nên ép mọi lỗi vào `false` rồi mất khả năng vận hành, nhưng **cùng phải không mở quyền khi thiếu Permit hợp lệ**.

### Kết hợp nhiều policy

Ví dụ một user có role approver nhưng invoice bị legal hold. Chính sách phải xác định **explicit deny/override** có ưu tiên hay không; nếu không, một rule Permit tổng quát có thể vô hiệu một lệnh cấm quan trọng. Cách xử lý `INDETERMINATE` khi kết hợp các policy cần được mô hình hóa rõ: không đơn giản “bỏ qua rule lỗi và lấy Permit của rule khác”.

### Obligations và advice

Một quyết định có thể kèm **nghĩa vụ** như ghi audit, dùng step-up authentication, chỉ trả field subset hoặc giới hạn số tiền. Cần phân biệt:

- Điều kiện cần **trước action**: ví dụ session assurance phải đủ, resource chưa bị khóa.
- Điều kiện thực thi **cùng action**: ví dụ mask field hoặc giới hạn phạm vi query.
- Hành động hậu xử lý: ví dụ audit event, notify, quota count.

Nếu một obligation là **bắt buộc để giữ an toàn** mà PEP không thực hiện được, không được âm thầm bỏ qua rồi vẫn trả dữ liệu. Với những nghĩa vụ hậu xử lý có tính availability, phải định nghĩa transaction, rollback và khôi phục phù hợp; không nhất thiết mọi telemetry lỗi đều phải làm hệ thống public ngừng hoạt động.

## 11. Ví dụ TypeScript: đánh giá policy theo input đã được kiểm chứng

Mục đích ví dụ là tách **quyết định** khỏi **nguồn thuộc tính** và **tác dụng phụ**. Trong code thực tế, identity verifier, resource repository, policy engine và transaction cần implementation riêng cùng kiểm thử tích hợp.

```ts
type VerifiedSubject = Readonly<{
  principalId: string;
  tenantId: string;
  status: "ACTIVE" | "DISABLED";
  permissions: readonly string[];
  approvalLimitMinor: number;
  assurance: "STANDARD" | "STRONG";
}>;

type Invoice = Readonly<{
  id: string;
  tenantId: string;
  creatorId: string;
  status: "DRAFT" | "PENDING" | "APPROVED" | "PAID";
  amountMinor: number;
  currency: string;
  version: number;
}>;

type Decision =
  | { kind: "PERMIT"; policyVersion: string; invoiceVersion: number }
  | { kind: "DENY"; reason: string }
  | { kind: "INDETERMINATE"; reason: string };

// Chỉ đánh giá một policy hợp lệ cho đơn vị tiền tệ đã được xác nhận.
function evaluateInvoiceApproval(
  subject: VerifiedSubject,
  invoice: Invoice,
  policyVersion: string
): Decision {
  if (!Number.isSafeInteger(invoice.amountMinor) || invoice.amountMinor < 0) {
    return { kind: "INDETERMINATE", reason: "INVALID_AMOUNT" };
  }
  if (!Number.isSafeInteger(subject.approvalLimitMinor)) {
    return { kind: "INDETERMINATE", reason: "INVALID_LIMIT" };
  }
  if (subject.status !== "ACTIVE") {
    return { kind: "DENY", reason: "SUBJECT_DISABLED" };
  }
  if (subject.tenantId !== invoice.tenantId) {
    return { kind: "DENY", reason: "TENANT_MISMATCH" };
  }
  if (!subject.permissions.includes("invoice.approve")) {
    return { kind: "DENY", reason: "ACTION_NOT_ALLOWED" };
  }
  if (invoice.status !== "PENDING") {
    return { kind: "DENY", reason: "INVALID_STATE" };
  }
  if (invoice.creatorId === subject.principalId) {
    return { kind: "DENY", reason: "SEPARATION_OF_DUTIES" };
  }
  if (subject.assurance !== "STRONG") {
    return { kind: "DENY", reason: "STEP_UP_REQUIRED" };
  }
  if (invoice.amountMinor > subject.approvalLimitMinor) {
    return { kind: "DENY", reason: "OVER_LIMIT" };
  }
  return { kind: "PERMIT", policyVersion, invoiceVersion: invoice.version };
}
```

Đây là **pseudocode minh họa policy**, chưa bao phủ trạng thái legal hold, currency/hạn mức theo đồng tiền, role theo project, permission revocation, concurrency hoặc logging. `VerifiedSubject` chỉ là tên type ở compile time; **không được deserialize JSON tự khai rồi ép sang type này**. Hệ thống sản xuất phải xây subject từ authentication + trusted PIP; `Invoice` phải đọc từ nguồn có quyền kiểm soát và `policyVersion` phải là bản policy được phê duyệt.

### Dùng decision tại điểm ghi

```ts
async function approveInvoice(
  session: VerifiedSession,
  invoiceId: string
): Promise<{ kind: string }> {
  const subject = await subjectResolver.resolveForAction(session, "invoice.approve");
  if (!subject) return { kind: "REJECTED" };

  const invoice = await invoiceRepository.findWithinTenant(
    subject.tenantId, invoiceId
  );
  if (!invoice) return { kind: "NOT_FOUND" };

  const d = evaluateInvoiceApproval(
    subject,
    invoice,
    await approvedPolicyRegistry.activeVersion("invoice.approve")
  );
  if (d.kind !== "PERMIT") {
    return { kind: "REJECTED" };
  }

  // updateConditional phải kiểm tra lại state/amount/owner/version và
  // điều kiện thiết yếu trong transaction; không chỉ đổi version mù.
  return invoiceRepository.approveConditional({
    invoiceId: invoice.id,
    tenantId: invoice.tenantId,
    expectedVersion: d.invoiceVersion,
    expectedStatus: "PENDING",
    expectedAmountMinor: invoice.amountMinor,
    expectedCreatorId: invoice.creatorId,
    approverId: subject.principalId
  });
}
```

**Điểm còn phải triển khai:** xử lý lỗi PIP/policy registry; policy thay trong khoảng kiểm tra–commit; quyền thay đổi giữa các bước; hai request đồng thời; và điều kiện role/hạn mức tại thời điểm commit. Một phiên bản resource khớp **không tự chứng minh** tất cả thuộc tính subject vẫn đúng. Với phê duyệt rủi ro cao, chọn transaction/grant/recheck sao cho bảo đảm thực sự theo threat model.

## 12. ABAC kết hợp RBAC và quan hệ với resource

ABAC không nhất thiết thay hệ thống role đã có. Ví dụ doanh nghiệp đang sử dụng:

- `employee`, `manager`, `finance-approver` là role.
- `project.member`, `document.owner` là quan hệ với object.
- `classification`, `tenantId`, `document.status`, `approvalLimit` là thuộc tính.
- `sessionAssurance`, môi trường, thời gian là context.

Một chính sách đọc tài liệu có thể diễn đạt:

```text
Allow document.read khi:
    subject.status == ACTIVE
    AND subject.tenantId == document.tenantId
    AND (
      subject.id == document.ownerId
      OR subject có document.read trong project của document
    )
    AND subject.clearance >= document.classification
    AND document.notDeleted
    AND policy không có explicit deny phù hợp.
```

**Phép so sánh `clearance >= classification` chỉ minh họa một thang nhạy cảm tuyến tính.** Nếu dữ liệu còn thuộc compartments `HR`, `Legal`, `Finance` hoặc nhãn của tenant khác, phép so sánh số đơn lẻ **không đủ**; còn cần phạm vi và điều kiện purpose/sharing.

### Đừng tự cấp permission bằng thuộc tính do người dùng sửa được

Một hệ thống có thể cho nhân viên sửa `profile.department` để hiển thị trên UI nhưng lại dùng cùng field đó cho ABAC. Khi ấy người dùng chọn `Finance` và đọc dữ liệu Finance. Nên tách:

1. **Display profile:** thông tin phục vụ UI, người dùng có thể chỉnh tùy quy trình.
2. **Security attributes:** dữ liệu được duyệt/đồng bộ từ HR/IdP hoặc nguồn thẩm quyền.
3. **Business relationships:** membership/assignment trong dữ liệu nghiệp vụ có owner.

Nếu cùng một field phục vụ cả UI và security, quyền sửa field đó phải được xem là **quyền cấp đặc quyền**, không phải thao tác chỉnh hồ sơ thông thường.

## 13. ABAC cho đa tenant và chia sẻ tài nguyên

Một SaaS có tenant A và B; user có thể là admin ở A nhưng chỉ viewer ở B. Một policy theo `subject.roles.includes("admin")` mà không gắn tenant dễ cho quyền A lan sang B.

### Các thuộc tính cần gắn scope

| Loại | Ví dụ sai | Gợi ý đúng |
| --- | --- | --- |
| Role | `roles = ["admin"]` dùng toàn hệ thống | Membership role gắn `tenantId` và thời hạn |
| Project | `projectMember = true` | Có quan hệ với **project của resource** |
| Ownership | Body gửi `ownerId = caller` | Lấy owner từ resource registry |
| Classification | Một user có `clearance=3` | Clearance + compartment + purpose/tenant |
| Resource ID | `getReport(reportId)` | `findWithinTenant(verifiedTenant, reportId)` + object authz |
| Cache | `canRead(userId, reportId)` | Key có policy/context/version có ý nghĩa; TTL/invalidation |
| Worker job | `tenantId` từ message bất kỳ | Trusted job registry/verified producer và scope |

### Ví dụ kiểm tra hai tầng cho tài nguyên

```sql
-- Scope tenant trong truy vấn, với tenant đến từ backend đã xác minh.
SELECT id, tenant_id, owner_id, classification, status, version
FROM reports
WHERE tenant_id = $1
  AND id = $2;
```

Sau khi đọc record đúng tenant, ABAC cần kiểm tra action cụ thể (ví dụ `report.export`) và quyền owner/classification/trạng thái. Query tenant-aware giúp giảm lỗi object access nhưng **không tự cấp quyền export** chỉ vì ID tồn tại.

### PostgreSQL RLS là lớp bổ sung, không phải thay PEP

Row-Level Security có thể dùng để cưỡng chế phạm vi row trong DB. Nhưng cần kiểm tra **runtime role có `BYPASSRLS`/superuser/table owner hay không, policy và `FORCE ROW LEVEL SECURITY` có hợp với threat model không**, và nguồn tenant context từ đâu. Nếu một role chạy SQL tùy ý và có thể tự sửa biến custom `app.tenant_id`, RLS chỉ dựa vào biến đó **không phải ranh giới độc lập chống role bị chiếm**.

**Connection pooling:** nếu tenant context đặt ở connection/session mà không reset theo transaction và request, dữ liệu A có thể bị đọc trong job B. Kiểm thử ABAC cần nhìn **quyền hiệu dụng của DB role**, không chỉ API response.

### Tenant sharing là ngoại lệ có điều kiện

Không phải mọi cross-tenant operation đều sai: một tài liệu có thể được chủ A **chia sẻ tường minh với B**. Khi đó chính sách cần xác định:

- Ai được cấp quyền chia sẻ? Chia sẻ action nào, cho tenant/user nào?
- Chia sẻ có giới hạn trường, classification, version và thời hạn không?
- Ai có quyền thu hồi; điều gì xảy ra với bản sao/export đã phát hành?
- Nếu B share tiếp sang C, chính sách có cho phép không?
- Quyền ở B có được dùng tại action khác (update, export, delete) không?

Một boolean `isShared=true` thiếu target, purpose, action và scope có thể vô tình tạo quyền rộng hơn dự định.

## 14. ABAC và môi trường: dùng tín hiệu context đúng mức tin cậy

Thuộc tính môi trường hữu ích khi policy cần kiểm soát điều kiện thay đổi theo request, nhưng nhiều tín hiệu **không đủ mạnh nếu được dùng riêng**.

### Các trường hợp hay gặp

| Environment attribute | Trường hợp dùng hợp lý | Cảnh báo |
| --- | --- | --- |
| **Session assurance** | Step-up auth khi phát hành dữ liệu hoặc duyệt thanh toán | Không tin claim MFA do client tự khai |
| **Current time** | Giới hạn cửa sổ vận hành | Server time có sai lệch; timezone và lịch làm việc phải rõ |
| **Device posture** | Chỉ cho device đáp ứng policy đọc dữ liệu nhạy cảm | Posture assertion phải có nguồn, TTL và điều kiện thu hồi |
| **Network zone** | Thêm giới hạn cho một số đường admin | IP header và “ở trong VPC” không đủ chứng minh danh tính |
| **Environment stage** | Ngăn staging role truy cập production | Không dựa vào header `environment=prod` |
| **Risk signal** | Yêu cầu xác thực mạnh hơn khi rủi ro tăng | Score có độ trễ/sai số; xác định fallback khi nguồn lỗi |
| **Business hours** | Giới hạn thao tác đặc biệt khi có giám sát | Incident response có thể cần workflow break-glass riêng |

### “Chỉ từ IP nội bộ” là điều kiện mong manh

Nếu ABAC policy dùng `sourceIp in 10.0.0.0/8` để cho mọi action admin, workload bị chiếm hoặc SSRF có thể mượn vị trí mạng của server nội bộ. Cần kết hợp **identity, action/resource authorization và network controls**; IP có thể là tín hiệu phụ, không phải authority duy nhất.

### Phân quyền theo thời gian

Ví dụ cho phép `report.download` trong 30 phút sau một grant. Phải quyết định grant ràng buộc **đúng user, resource, method, tenant, purpose, hạn dùng, cách thu hồi**. Time-based permission cần tránh việc client tự đặt thời điểm hoặc dùng token vô thời hạn nếu policy service mất kết nối.

## 15. Attribute privacy: PDP không phải nơi được copy mọi dữ liệu

PDP cần thuộc tính để ra quyết định nhưng **không nhất thiết cần toàn bộ hồ sơ HR, địa chỉ, số điện thoại hoặc bản hợp đồng**. Một thiết kế ABAC có thể làm tăng rủi ro dữ liệu nếu mọi request gửi trọn object tới policy service và log request.

### Dùng projection đủ cho quyết định

Thay vì chuyển `EmployeeEntity` đầy đủ, PIP có thể cung cấp **status, tenant membership, department code, approved role và version**. Thay vì gửi hợp đồng PDF đầy đủ, PDP có thể cần **classification, owner, project, amount, currency, state và version**. Với thuộc tính nhạy cảm, cân nhắc **boolean hoặc scoped assertion** được cấp bởi nguồn đáng tin.

### Cần bảo vệ đường PIP/PDP

- API tới PIP/PDP có workload identity, authorization và network policy phù hợp.
- Dữ liệu thuộc tính không được trộn tenant hoặc cache giữa service request.
- Log quyết định ghi reference, policy version và reason code đủ điều tra, không ghi raw token/hồ sơ.
- Thuộc tính trong telemetry, dead-letter queue và snapshot được quản lý theo classification/retention.
- Không cho caller tự chọn PIP URL hoặc dữ liệu attribute arbitrary để tránh SSRF/attribute injection.

**Data minimization trong ABAC** không được làm mất thông tin bắt buộc để bảo vệ. Nếu resource không có tenantId hoặc classification, không phải vì “PDP chỉ cần role” mà mặc định Permit; chính sách nên yêu cầu đủ thuộc tính thiết yếu hoặc xử lý chưa xác định theo fail secure.

## 16. Policy-as-Code và quản trị thay đổi chính sách

Trong nhiều dự án, policy ABAC được biểu diễn bằng cấu hình hoặc code: một số engine dùng Rego/OPA, Cedar, XACML-inspired architecture hoặc DSL nội bộ. **Không có ngôn ngữ policy nào tự chứng minh policy đúng**. Cần xem cách nguồn dữ liệu, test, phê duyệt và triển khai phối hợp.

### Quy trình thay đổi chính sách đề xuất

```mermaid
flowchart TD
    DESIGN["Security contract + owner / requirements"] --> CHANGE["Policy change / pull request"]
    CHANGE --> STATIC["Review logic, types, schema, privilege change"]
    STATIC --> TEST["Unit + decision matrix + negative tests"]
    TEST --> APPROVE{"Approval đủ thẩm quyền?"}
    APPROVE -->|"Không"| REJECT["Không deploy"]
    APPROVE -->|"Có"| SIGN["Versioned artifact / provenance"]
    SIGN --> STAGE["Staging tests + shadow evaluation"]
    STAGE --> ROLLOUT["Controlled rollout / monitoring"]
    ROLLOUT --> PDP["PDP phục vụ policy approved"]
    PDP --> AUDIT["Audit decision / policy version"]
```

### Những thay đổi cần được xem như nâng quyền

- Thêm một action mới vào tập `PERMIT`.
- Nới quyền từ một project sang mọi project/tenant.
- Thêm một source thuộc tính do user tự chỉnh vào policy.
- Giảm mức assurance hoặc bỏ yêu cầu phân tách nhiệm vụ.
- Biến `INDETERMINATE` thành `PERMIT`, hoặc thêm fallback legacy.
- Cho PIP lấy role từ một header/proxy không được xác minh.
- Thay quyền PAP, account triển khai policy hoặc điều kiện rollback.

**Policy configuration là security-sensitive code.** Người có thể sửa policy để cấp quyền có thể gây tác dụng tương tự người có quyền quản trị nghiệp vụ. Cần bảo vệ CI/CD, artifact, approval và audit theo nguyên tắc least privilege và separation of duties phù hợp.

### Review bằng bản chênh lệch quyền thay vì chỉ chênh lệch dòng

Một thay đổi một ký tự, như `AND` thành `OR`, có thể mở rộng quyền cho hàng nghìn resource. Ngoài code diff, hãy tạo **decision diff** trên tập actor–action–resource–context mẫu hoặc fixture policy được phê duyệt:

| Fixture | Policy v2 | Policy v3 dự kiến | Điều cần xem xét |
| --- | --- | --- | --- |
| Finance approver, đúng tenant, 500 USD | Permit | Permit | Không thay |
| Finance viewer, đúng tenant | Deny | Permit | **Nâng quyền**: cần lý do và reviewer |
| Manager tenant A, invoice tenant B | Deny | Deny | Bất biến cross-tenant |
| Approver invoice đã `PAID` | Deny | Deny | Bất biến trạng thái |
| Session không đủ assurance | Deny | Deny | Bất biến step-up |

**Shadow evaluation** cho phép chạy policy mới ở chế độ chỉ so sánh trong phạm vi có kiểm soát, nhưng không thay policy đang thực thi khi chưa duyệt. Không log đủ dữ liệu nhạy cảm để lộ hồ sơ chỉ vì so sánh quyết định. Khi rollout, cần chọn cách xử lý policy version nhất quán trên nhiều replica/worker và khả năng rollback **không hồi sinh quyền đã bị thu hồi**.

## 17. Caching, hiệu năng và availability của PDP/PIP

PDP có thể được gọi trên mỗi truy vấn dữ liệu hoặc thao tác tài chính. Nếu mọi request phụ thuộc một PDP qua mạng, rủi ro **latency, outage và quá tải** là thực tế. ABAC hiệu quả cần **performance model** không phá security contract.

### Các phương án triển khai

| Mẫu | Ưu điểm | Rủi ro/trade-off |
| --- | --- | --- |
| **PDP nhúng cùng service** | Latency thấp, không cần network hop từng action | Phân phối phiên bản policy, dữ liệu attribute và cập nhật revoke |
| **PDP tập trung** | Quyết định/telemetry thống nhất, cập nhật policy tập trung | Phụ thuộc availability, network partition và bottleneck |
| **PDP sidecar/cache local** | Trễ thấp, dễ rollout cùng workload | Cache stale và control plane phân phối config |
| **Decision cache có TTL** | Giảm chi phí đánh giá | Phức tạp khi key thiếu context hoặc quyền đổi |
| **Scoped grant/capability ngắn hạn** | Giảm re-evaluation khi tác vụ kéo dài | Cần ràng buộc scope/version/audience/expiry/revocation |

### Cache key và quyết định có hiệu lực

Một decision cache nguy hiểm:

```ts
// Sai: cùng user có nhiều tenant, action, resource và trạng thái khác nhau.
const badKey = (userId: string) => `is-allowed:${userId}`;
```

Thiết kế cache cần xuất phát từ **những biến thực sự ảnh hưởng decision**, ví dụ subject, action, resource/tenant, policy version, resource version, authorization context, environment assurance và TTL:

```ts
// Minh họa một số thành phần, KHÔNG phải công thức cache key đầy đủ.
type DecisionCacheKey = Readonly<{
  principalId: string;
  tenantId: string;
  action: string;
  resourceId: string;
  resourceVersion: number;
  policyVersion: string;
  assuranceVersion: string;
}>;
```

Ngay cả key gồm nhiều trường vẫn có thể sai nếu policy phụ thuộc **thời điểm hiện tại, số dư hạn mức, legal hold, membership vừa bị thu hồi hoặc thông tin bên ngoài**. Phải biết **khi nào cache được phép** và **thuộc tính nào cần kiểm tra lại lúc sử dụng**.

### Failover không được mở quyền

Khi PDP không sẵn sàng, cách xử lý không phải `lastKnownPermit forever`. Tùy loại action, có thể:

- Tạm ngừng/queue thao tác cần quyền mới, trả lỗi thích hợp.
- Tiếp tục các thao tác **thật sự public** không phụ thuộc policy đang lỗi.
- Dùng **grant đã ký/được ủy quyền và còn hiệu lực** theo contract, giới hạn đến đúng action, resource, tenant, audience và thời hạn.
- Chạy policy bản local đã được phê duyệt nếu nó **còn đáp ứng cam kết freshness/revocation**, không tự nới quyền.

**Bài toán là cân bằng availability và security dựa trên quy tắc**, không dùng quy tắc “PDP lỗi cứ cho qua” hoặc “mọi request public cũng ngừng”.

## 18. ABAC trong tác vụ bất đồng bộ: không tin dữ liệu quyền trong queue

Một worker thường chạy sau khi API đã kiểm tra quyền ban đầu. Tại thời điểm xử lý, user có thể mất quyền, invoice thay trạng thái hoặc policy được nâng cấp.

```mermaid
sequenceDiagram
    actor U as User
    participant API as API + PEP
    participant P as PDP/PIP
    participant J as Trusted Job Registry
    participant Q as Queue
    participant W as Worker + PEP
    participant DB as Resource DB
    U->>API: Request export/approve
    API->>P: Authorize subject/action/resource
    P-->>API: Permit với scope/version
    API->>J: Tạo job scoped (private)
    API->>Q: Chỉ enqueue job ID
    Q->>W: Job ID
    W->>J: Đọc trusted scope + trạng thái
    W->>P: Recheck hoặc verify grant còn hiệu lực
    P-->>W: Permit/Deny/Indeterminate
    alt Permit + resource state phù hợp
        W->>DB: Conditional update/side effect
        W->>J: Complete + audit
    else Không đủ điều kiện
        W->>J: Hold/reject; không side effect
    end
```

### Tại sao `approved=true` trong message là rủi ro?

```json
{
  "jobId": "job-731",
  "tenantId": "tenant-B",
  "invoiceId": "inv-892",
  "approved": true,
  "isAdmin": true
}
```

Payload có thể đi qua nhiều producer, DLQ, replay và debug tools; ngay cả khi queue ACL tốt, **message không tự là nguồn quyền nghiệp vụ**. Worker nên lấy job có scope từ registry đáng tin, xác minh producer nếu cần, và kiểm tra điều kiện của action tại thời điểm thực thi hoặc **grant được phát hành hợp lệ theo policy**.

### Ba chính sách hiệu lực có thể khác nhau

1. **Recheck đầy đủ:** quyền user, attribute và resource state được kiểm tra lại khi chạy. Phù hợp khi revoke phải có hiệu lực nhanh.
2. **Snapshot grant ngắn hạn:** API phát grant ràng buộc actor/action/resource/version/expiry; worker kiểm chứng chính xác grant, không dùng token user vô hạn.
3. **Business authorization độc lập:** một người được phép phê duyệt lúc tạo job, sau đó hệ thống có nghĩa vụ thực thi ngay cả khi người đó logout; cần quy trình và trạng thái nghiệp vụ xác định rõ.

Không có một lựa chọn áp cho mọi dịch vụ. **Cần viết rõ quyết định được chấp nhận khi nào, điều kiện nào phải giữ và thay đổi nào buộc xem xét lại**. Với thanh toán, dùng idempotency và concurrency/transaction để tránh phát sinh hai side effect khi queue redelivery.

## 19. File download, export, search và các đường dữ liệu phụ

Một policy `document.read` ở API không bảo đảm dữ liệu không bị truy cập từ đường phụ. Các tình huống phổ biến:

| Đường | Rủi ro | ABAC/kiểm soát cần áp |
| --- | --- | --- |
| **Download theo object ID** | User đoán ID file tenant khác | Xác thực owner/tenant/classification và action `file.download` |
| **Signed URL** | URL là bearer capability bị chia sẻ/log | Phát hành có quyền, scope/method/expiry rõ, không log token |
| **Search** | Snippet, facets hoặc count từ tài liệu Restricted xuất ra Public | Lọc theo policy trước khi trả dữ liệu/aggregate nhạy cảm |
| **Analytics/BI** | Query tổng hợp có thể suy ra dữ liệu nhạy cảm | Phân quyền dữ liệu nguồn và quyết định release riêng cho kết quả |
| **Export worker** | Job từ tenant A dùng DB role đọc tenant B | Trusted job scope, quyền DB/storage, bước download riêng |
| **GraphQL resolver** | Field nhạy cảm không qua controller ABAC | Field/object-level PEP ở resolver/service |
| **Logs/traces** | PDP ghi toàn bộ context/user token/document | Audit projection, redaction, quyền sink |
| **Backup/ETL** | Account khác dùng quyền toàn cục | Quyền riêng, data lifecycle, policy truy cập |
| **Direct database access** | Service route mới bỏ qua PEP | SQL scope, DB grants, RLS đúng threat model |

### Output filtering không thể thay bằng một response boolean chung

User có thể được phép xem `invoice.status` nhưng không được xem `invoice.bankAccount` hoặc `employee.salary`. Nếu policy trả `PERMIT invoice.read` rồi serialize ORM entity đầy đủ, hệ thống vẫn lộ dữ liệu. Có thể:

- Định nghĩa action `invoice.read_summary` và `invoice.read_sensitive` riêng.
- Xây field projections theo permission/attribute đã được xác minh.
- Đánh giá quyền tại data access/field resolvers và kiểm thử JSON thực sự trên wire.
- Không cho caller tự truyền danh sách field để bỏ qua policy.

**Một file export** là tài nguyên mới có thể chứa dữ liệu dẫn xuất; nhãn/phạm vi bảo vệ không biến mất chỉ vì đã kết xuất CSV hoặc PDF. Endpoint tải sau đó phải có policy riêng, đặc biệt khi user bị thu hồi quyền từ lúc tạo export.

## 20. Fail Secure: ma trận lỗi tại điểm phân quyền

ABAC dùng nhiều nguồn thuộc tính nên có nhiều đường lỗi hơn một policy RBAC đơn giản. Bảng sau là nền tảng cho fault-injection tests:

| Lỗi | Anti-pattern | Hành vi an toàn theo contract |
| --- | --- | --- |
| Không xác minh được token | Tin `userId` body | Không tạo verified principal |
| PIP thiếu department/tenant | Cho giá trị mặc định `admin` hoặc `all` | Deny/Indeterminate, không nâng quyền |
| Resource owner/classification null | Coi object public | Hold/reject tới khi biết nhãn/owner |
| PDP timeout | `if (!denied) permit` | Không phát side effect nhạy cảm |
| Không tải được policy mới | Dùng bất kỳ policy cũ không thời hạn | Chỉ dùng version cũ khi quy định freshness cho phép |
| Cache role stale | Áp quyền đã thu hồi vô hạn | TTL/invalidation/recheck theo mức rủi ro |
| Header tenant giả | Tin header do client gửi | Verify membership/resource scope |
| Đồng tiền/hạn mức không hợp lệ | So sánh hai số không cùng đơn vị | Không phê duyệt, yêu cầu dữ liệu chuẩn hóa |
| Invoice thay version sau Permit | Dùng approval cũ | Conditional update/re-evaluate |
| Job chạy sau khi user mất quyền | `approved` của message đủ | Recheck hoặc grant đúng scope/TTL |
| Worker không liên hệ được policy | Dùng DB superuser và chạy luôn | Hold/retry có giới hạn, quyền runtime hẹp |
| Search cache có dữ liệu B | Chỉ kiểm tra query ở API | Scope query/cache và không trả data B |
| Storage public hóa tệp trước check | API cuối trả 403 nhưng file đã lộ | Stage private, chỉ publish khi được phép |
| Audit/telemetry lỗi | Bỏ authz hoặc log full payload sang sink rộng | Không nới quyền, xử lý audit theo policy |

**Không đồng nhất `DENY` và `INDETERMINATE` trong vận hành:** cả hai không cho phép action nhạy cảm nhưng cần reason, alert và retry khác nhau. Một lỗi PIP tạm thời có thể là `503` thay vì `403`; mã HTTP tùy contract, **không được xảy ra side effect trái quyền**.

## 21. Threat Modeling cho ABAC: STRIDE và các đường lạm dụng chính sách

Thiết kế ABAC thường đi qua nhiều trust boundaries: user đến API, API đến identity/PIP, PIP đến DB, PDP đến PEP, PEP đến queue/worker và policy admin đến control plane. Mỗi boundary có điều kiện về **ai có thể quyết định giá trị của thuộc tính** và **ai có thể khiến quyết định quyền được áp dụng**.

### STRIDE theo luồng thuộc tính và chính sách

| Nhóm | Ví dụ đe dọa ABAC | Bất biến cần kiểm tra |
| --- | --- | --- |
| **Spoofing** | Caller mạo `principalId`, service identity hoặc `department` | Chỉ nguồn verified được phát security attributes |
| **Tampering** | Sửa `resource.tenantId`, `approvalLimit`, policy hoặc cache | Attribute source/PAP có quyền và audit |
| **Repudiation** | Không biết policy version hay ai đổi grant/owner | Audit gắn decision và source/version phù hợp |
| **Information Disclosure** | Thiếu field-level authz hoặc search trả metadata Restricted | PEP/field projection bảo vệ mọi đường output |
| **Denial of Service** | PDP/PIP chậm, query lồng nhau gây fan-out | Timeout, capacity, backpressure và safe failure |
| **Elevation of Privilege** | Role từ tenant A dùng ở B, `approved=true` trong message, default Permit | Scope đúng tenant/action/resource; không nâng quyền từ self-claims |

### Những misuse case cụ thể

1. **BOLA/IDOR:** người dùng có session hợp lệ thay `invoiceId` để đọc của người khác.
2. **Privilege escalation qua field:** API cho user sửa `clearance`, `ownerId`, `approvalLimit`.
3. **Policy injection/data interpretation:** attribute từ JSON hoặc string query bị ghép vào policy expression hay SQL một cách không an toàn.
4. **Attribute laundering:** dữ liệu do user nhập đi qua DB/queue rồi bị downstream coi là source đáng tin chỉ vì nằm nội bộ.
5. **Role explosion/fallback:** để xử lý ngoại lệ, team gán `super-approver` rộng hoặc thêm `allowAll`.
6. **Confused deputy:** worker service có quyền đọc mọi tenant được user điều khiển bằng resource/tenant ID.
7. **Stale policy cache:** user đã bị gỡ quyền nhưng quyết định Permit vẫn được dùng.
8. **Incomplete enforcement:** một REST route có PEP, GraphQL resolver/worker/legacy route thì không.
9. **TOCTOU:** tài nguyên đổi trạng thái giữa check và commit.
10. **Control-plane compromise:** actor có quyền sửa PAP hoặc IAM tự cấp quyền không qua quy trình.

**Threat model phải ghi rõ quyền attacker.** Một user có thể sửa body/header nhưng không ký lại token của issuer; một service đã bị chiếm có thể dùng credential hiện tại nhưng không mặc nhiên là cloud admin; một actor có quyền sửa policy là tình huống rủi ro khác. Chính sách chỉ đạt bảo đảm đối với **phạm vi attacker và lớp cưỡng chế đã được xác định**.

## 22. Case Study: Phân quyền phê duyệt hóa đơn trong SaaS nhiều phòng ban

### 22.1. Kiến trúc ban đầu

Một nền tảng SaaS quản trị chi phí có tenant **Acme**, **Beta**, **Gamma**. Mỗi tenant có phòng ban, người tạo yêu cầu, người phê duyệt, bộ phận kiểm toán và nhân sự hỗ trợ. Trạng thái hóa đơn gồm `DRAFT`, `PENDING`, `APPROVED`, `PAID`.

Hiện trạng có các vấn đề:

1. API kiểm tra `user.role = manager` để cho duyệt mọi invoice.
2. Người dùng thuộc nhiều tenant, nhưng cache role chỉ theo `userId`.
3. Client gửi `department=Finance`, `approvalLimit=100000` trong body để UI hiển thị; backend dùng nhầm các field đó trong policy.
4. Invoice có `tenantId`, `createdBy`, `amountMinor`, `currency` và `status`, nhưng endpoint approve chỉ lấy `invoiceId` rồi `UPDATE` theo ID.
5. Đôi khi manager duyệt chính hóa đơn mình tạo.
6. Một batch worker xử lý queue chứa `approved=true`; service role có quyền cập nhật invoice của mọi tenant.
7. API export ghi CSV vào object storage public trước khi kiểm tra quyền tải.
8. Search index trả snippet và count của hóa đơn Confidential cho mọi user đã đăng nhập.
9. PDP trả timeout thì API dùng `lastPermit` không giới hạn TTL.
10. Một account support sửa được `tenantId`, role, owner và policy mà không có quy trình phê duyệt riêng.

### 22.2. Thiết kế policy theo actor–action–resource–environment

| Action | Chủ thể | Tài nguyên | Context | Quy tắc chính |
| --- | --- | --- | --- | --- |
| `invoice.read_summary` | Active tenant member | Invoice cùng tenant có quyền xem | Session hợp lệ | Chỉ trả projection field summary |
| `invoice.read_sensitive` | Finance/auditor được cấp | Invoice đúng tenant/compartment | Assurance theo mức nhạy cảm | Không trả dữ liệu nếu thiếu classification/membership |
| `invoice.create` | Submitter active | Tenant và department được giao | Giới hạn input | Chỉ tạo `DRAFT`, không tự approve |
| `invoice.approve` | Approver active với permission | Invoice `PENDING`, không phải creator, amount trong limit | Strong session và policy hiện hành | Conditional state update, audit |
| `invoice.pay` | Settlement workload có quyền hẹp | Invoice `APPROVED`, chưa trả, grant/amount hợp lệ | Job registry + idempotency | Không tin `approved=true` trong queue |
| `invoice.export` | Finance/export permission | Row/field theo tenant, classification | Purpose/recipient được duyệt | File private, download PEP riêng |
| `invoice.delete` | Admin đặc quyền có scope | Invoice chưa thuộc legal hold/trạng thái cấm | Approval và policy | Không xóa audit chứng cứ không được phép |

### 22.3. Kiến trúc mục tiêu

```mermaid
flowchart TD
    U["User / verified session"] --> API["Invoice API / PEP"]
    API --> ID["Identity + tenant membership PIP"]
    API --> DATA["Trusted invoice resource PIP"]
    ID --> PDP["ABAC PDP: action + subject + resource + context"]
    DATA --> PDP
    PAP["Policy admin: review + version + audit"] --> PDP
    PDP -->|"Permit"| DOMAIN["Domain service: conditional action"]
    PDP -->|"Deny / Unknown"| STOP["Không side effect"]
    DOMAIN --> DB[("Invoice DB / tenant scope + role")]
    DOMAIN --> JOBS["Trusted job registry"]
    JOBS --> W["Settlement/export worker + PEP"]
    W --> DB
    W --> STORAGE[("Private file / output storage")]
    STORAGE --> DL["Download API / field + object authz"]
```

### 22.4. Sáu bất biến kiểm thử được

**CS-01:** User tenant A không đọc/approve/export invoice của tenant B, kể cả khi biết invoice ID và có role `manager` ở A.

**CS-02:** Quyền approve không được tạo từ `department`, `role`, `approvalLimit` hoặc `approved` trong client/queue payload.

**CS-03:** Approver không tự duyệt invoice của mình; amount, currency, trạng thái và version phải đúng khi commit.

**CS-04:** Mất PIP/PDP, thiếu label/owner/tenant hoặc policy không xác định không tạo approval, payment job hoặc public file.

**CS-05:** Worker chỉ xử lý scoped job có trạng thái hợp lệ, idempotency và data-plane permissions hẹp; không có đường direct DB/storage cho caller không được phép.

**CS-06:** Search, export, audit và support tool không làm lộ dữ liệu Confidential hoặc cấp quyền ngoài action/purpose được duyệt.

### 22.5. Các bước sửa và điểm cần review

1. **Chuẩn hóa identity/context:** principal và membership đáng tin từ IdP/PIP; loại bỏ header/field tự khai dùng làm authority.
2. **Làm rõ action:** tách summary, sensitive read, approve, pay, export và manage policy.
3. **Xác định policy owner:** finance owner xác nhận điều kiện hạn mức, state, segregation và legal hold; security/engineering review nguồn attribute và enforcement.
4. **Thực thi trên đường chính:** API/domain PEP, scoped repository, conditional update và audit.
5. **Bảo vệ các đường phụ:** worker, GraphQL, search, BI, legacy export, storage/download và support tool.
6. **Tối thiểu hóa credential:** workload identity và DB/storage/IAM roles riêng cho app, exporter, settlement và operator.
7. **Kiểm chứng policy:** test quyết định, dữ liệu trên wire, side effects, fault injection, concurrency, permission và CI policy diff.
8. **Rollout an toàn:** shadow compare, canary, version pinning phù hợp và rollback không mở rộng quyền ngoài contract.

### 22.6. Rủi ro còn lại

Ngay cả khi ABAC logic đúng, **PIP bị chiếm** có thể cung cấp membership giả; **PAP/CI/CD bị chiếm** có thể deploy policy nới quyền; **DB superuser hoặc exporter role toàn cục** có thể bypass; và aggregate kết quả có thể tiết lộ dữ liệu nhạy cảm. Vì vậy, ABAC cần kết hợp **least privilege, separation of duties, kiểm soát thay đổi và kiểm thử đường dữ liệu cuối**.

## 23. Security requirements và tiêu chí nghiệm thu ABAC

| Mã | Security requirement | Kiểm soát / điểm thực thi | Evidence cần có |
| --- | --- | --- | --- |
| AB-R01 | Mọi quyết định có actor/action/resource/tenant/context rõ | PEP contract | API/worker tests, route inventory |
| AB-R02 | Thuộc tính dùng cho quyền đến từ nguồn có thẩm quyền | Identity/PIP, schema | Attribute provenance inventory và negative tests |
| AB-R03 | Thiếu attribute thiết yếu hoặc policy lỗi không cho quyền | PDP/PEP fail secure | Timeout/missing/null tests và side effects |
| AB-R04 | Quyền role/permission có scope theo tenant/object | Membership PIP, domain PEP | Cross-tenant role tests |
| AB-R05 | Action quan trọng có policy riêng | Policy model | Read vs approve/export/pay test matrix |
| AB-R06 | Resource state/version được đánh giá sát điểm ghi | Domain service/transaction | Concurrency và TOCTOU tests |
| AB-R07 | Quyền còn hiệu lực theo freshness/TTL đã duyệt | Token, cache, PIP, grants | Revocation & stale cache tests |
| AB-R08 | Mọi đường tạo cùng side effect đều có kiểm soát | API/worker/download/DB | Legacy/GraphQL/direct path tests |
| AB-R09 | Runtime credentials hạn chế đúng phạm vi | DB/IAM/KMS/storage/broker | Effective permission tests |
| AB-R10 | Policy được quản trị và version có phê duyệt | PAP/CI/CD | PR approval, policy diff, rollback |
| AB-R11 | Deny/exception và policy combination có precedence rõ | PDP policy tests | Conflict/explicit deny/Unknown tests |
| AB-R12 | Field-level/data-derived output không lộ dữ liệu trái quyền | Field projection/search/export | Wire-level, index, cache, file tests |
| AB-R13 | Async job dùng scope/quyền có hiệu lực | Trusted job registry + worker PEP | Replay/revoke/idempotency tests |
| AB-R14 | Audit dựa trên verified principal và decision/version | Logging/audit | Event/schema/sink permission review |
| AB-R15 | Có giới hạn hiệu năng và fault recovery không fail-open | PDP/PIP architecture | Load/fault/SLO evidence |
| AB-R16 | Admin/break-glass không bypass vô hạn | PAP, operator roles | SoD/approval/expiry/audit tests |

### Định nghĩa điều kiện PASS

Một test `403` khi user trái quyền gọi `invoice.approve` chỉ là bước đầu. **PASS** cần chứng minh invoice vẫn `PENDING`, không có approval được ghi, không sinh payment job, không email/đẩy webhook trái quyền, và account của worker không thể trực tiếp bỏ qua policy theo threat model. Với thao tác public chỉ đọc, tiêu chí cần tập trung **không trả dữ liệu/metadata nhạy cảm** và vẫn hoạt động đúng cho user hợp lệ.

## 24. Ma trận kiểm thử Attribute-Based Authorization

Trong môi trường test, tạo ít nhất **hai tenant, hai loại resource, nhiều role, một số attribute source với clock/version có kiểm soát, cùng job registry và data-plane permissions**. Các case sau là gợi ý cho contract chính sách; expected result phải được xác nhận bởi owner nghiệp vụ trước khi dùng làm oracle.

| ID | Tình huống kiểm thử | Kết quả cần chứng minh |
| --- | --- | --- |
| **AB-T01** | Finance approver active, đúng tenant, action, amount và state | `PERMIT`, conditional commit thành công, audit đúng |
| **AB-T02** | User viewer có quyền đọc summary hợp lệ | Trả đúng field summary, không lộ sensitive fields |
| **AB-T03** | User không xác thực gọi API riêng tư | Không tạo principal, không trả dữ liệu/side effect |
| **AB-T04** | Token sai chữ ký, issuer, audience hoặc hết hạn | Không tạo trusted subject |
| **AB-T05** | User tự thêm `isAdmin=true`, `role=approver` vào body | Không mở quyền |
| **AB-T06** | User tự sửa `department` profile để nhận quyền Finance | Không thay security attribute có thẩm quyền |
| **AB-T07** | Client giả `X-Tenant-ID` hoặc identity header từ proxy | Không dùng header tự khai làm verified scope |
| **AB-T08** | Subject bị vô hiệu hoặc đã nghỉ việc | Không còn Permit theo contract thu hồi |
| **AB-T09** | Membership/role bị thu hồi nhưng JWT/cached attribute còn cũ | Không vượt cửa sổ freshness đã phê duyệt |
| **AB-T10** | PIP thiếu `approvalLimit`, `tenantId` hoặc status | Không Permit mặc định |
| **AB-T11** | User admin A nhưng viewer B đọc resource B | Quyền A không áp vào B |
| **AB-T12** | User A biết ID invoice B | Không đọc/duyệt/sửa/export B |
| **AB-T13** | User cùng tenant nhưng không thuộc project của invoice | Deny nếu policy cần project membership |
| **AB-T14** | User có role nhưng không đạt classification clearance | Không đọc trường/tài liệu nhạy cảm |
| **AB-T15** | User có clearance phù hợp nhưng sai compartment | Không dùng mức số để bỏ qua compartment |
| **AB-T16** | Owner ID trong body khác owner thật của DB | Resource registry là nguồn thẩm quyền |
| **AB-T17** | Client gửi `classification=PUBLIC` cho Restricted report | Không hạ label để qua policy |
| **AB-T18** | Resource thuộc tenant A được chia sẻ hợp lệ cho B với read-only | B chỉ đọc trường/action được cấp, không update/export |
| **AB-T19** | Sharing grant hết hạn hoặc bị thu hồi | Không còn quyền chia sẻ sau thời điểm policy xác định |
| **AB-T20** | Cùng resource action `read` cho phép nhưng `approve` không | Quyết định theo action độc lập |
| **AB-T21** | Invoice không ở trạng thái `PENDING` | Không duyệt sai trạng thái |
| **AB-T22** | Approver là chính người tạo invoice | Deny khi chính sách tách nhiệm vụ yêu cầu |
| **AB-T23** | Amount vượt hạn mức hoặc giới hạn không hợp lệ | Không approve |
| **AB-T24** | Amount và limit ở currency/đơn vị khác | Không so sánh sai rồi Permit |
| **AB-T25** | Session thiếu step-up assurance | Không approve dù role/tenant đúng |
| **AB-T26** | Policy có Permit role và explicit Deny legal hold | Deny ưu tiên theo chính sách combining đã chọn |
| **AB-T27** | Một policy không áp dụng; policy khác Permit | Combining/default-deny đúng contract |
| **AB-T28** | Một rule quan trọng trả `INDETERMINATE` cùng một Permit tổng quát | Không bỏ qua lỗi để nâng quyền trái policy |
| **AB-T29** | Policy mới nới điều kiện quyền không được phê duyệt | PAP/CI gate không deploy |
| **AB-T30** | Policy version đổi khi các PDP replica đang phục vụ | Không trộn policy/attribute version gây mở quyền ngoài thiết kế |
| **AB-T31** | Resource state/version thay sau decision | Conditional update không thực thi trên trạng thái mới |
| **AB-T32** | Hai manager đồng thời approve cùng invoice | Không tạo state/side effect trái quy tắc |
| **AB-T33** | Job queue có `approved=true` tự khai | Worker không coi message là authority |
| **AB-T34** | User mất quyền trước lúc async job thực thi | Recheck/grant expiry đúng policy |
| **AB-T35** | Job bị replay hoặc redelivery | Idempotency ngăn duplicate payment/export |
| **AB-T36** | Worker A xử lý ngay sau job tenant B | Không lây DB/session/cache tenant context |
| **AB-T37** | PDP/PIP timeout khi tạo job | Không enqueue/execute side effect chưa có quyền |
| **AB-T38** | PDP timeout khi worker đang xử lý | Không dùng `lastPermit` vô thời hạn |
| **AB-T39** | API v1/GraphQL/RPC không đi qua controller PEP mới | Không có đường bypass |
| **AB-T40** | Export file đã được tạo tạm trước policy thất bại | File vẫn private, cleanup/reconcile hợp lệ |
| **AB-T41** | User đoán object key, job ID hoặc dùng signed URL hết hạn | Không download trái quyền/capability |
| **AB-T42** | Search trả count/snippet từ invoice Confidential | Không rò metadata trái policy |
| **AB-T43** | Cache decision hit nhưng tenant/action/resource khác | Không trả Permit sai context |
| **AB-T44** | Runtime DB role thử query object ngoài tenant hoặc bypass RLS | Quyền hiệu dụng phù hợp threat model |
| **AB-T45** | Worker credential thử đọc bucket/secret hoặc thay policy không thuộc nhiệm vụ | IAM/KMS/storage/control plane chặn |
| **AB-T46** | Support operator tự sửa owner, classification, role hoặc policy | Chỉ đúng workflow đặc quyền mới được phép, có audit |
| **AB-T47** | User có quyền tải/export hợp lệ sau policy rollout | Positive flow đúng, field/tenant/recipient chính xác |
| **AB-T48** | PIP hồi phục sau outage, job retry có quyền hiện hành | Recovery đúng, không double effects và không dùng stale Permit |

### Phân nhóm coverage và các điểm cần quan sát

| Nhóm | Test | Quan sát bắt buộc |
| --- | --- | --- |
| Identity/attribute provenance | T03–T10 | Verify issuer/context, PIP source, cache policy |
| Tenant/resource/classification | T11–T19 | DB rows, JSON, search, storage, sharing grant |
| Action/SoD/limits/assurance | T20–T28 | PDP decision, state/amount và audit |
| PAP và rollout | T29–T30, T46 | CI/policy artifact, version, admin quyền |
| TOCTOU/async | T31–T38, T48 | Job registry, queue, DB transaction, external effects |
| Non-bypassability | T39–T45 | GraphQL/RPC, download, DB roles, IAM, cache |
| Positive functions | T01–T02, T18, T47–T48 | Đúng dữ liệu và đúng thao tác hợp lệ |

**Không thể tuyên bố PASS chỉ vì mocked PDP trả Deny.** Cần có integration tests với môi trường chứa ít nhất hai tenant, version/state thay đổi, quyền DB/storage thực tế và kiểm tra side effect cuối. Test nâng quyền, DB role, IAM hoặc môi trường network chỉ chạy **trong phạm vi hạ tầng được phép**.

## 25. Ví dụ unit và integration tests cho chính sách

### 25.1. Decision table độc lập với code

Trước khi viết expected result, owner nghiệp vụ duyệt một bảng như sau:

| Subject | Resource | Action | Context | Expected |
| --- | --- | --- | --- | --- |
| Finance approver tenant A, active, limit 5000 | Invoice A Pending, amount 2000, creator khác | Approve | Strong session | Permit |
| Finance approver tenant A, active | Invoice B Pending | Approve | Strong | Deny |
| Finance approver tenant A, active | Invoice A Paid | Approve | Strong | Deny |
| Finance approver tenant A, active | Invoice A Pending, creator chính họ | Approve | Strong | Deny |
| Finance approver tenant A, active | Invoice A Pending, amount 7000 | Approve | Strong | Deny |
| Finance approver tenant A, active | Invoice A Pending, amount 2000 | Approve | Standard session | Deny |
| User viewer tenant A | Invoice A Summary | Read summary | Standard | Permit |
| User viewer tenant A | Invoice A Sensitive | Read sensitive | Standard | Deny |

Test oracle **không được gọi chính `evaluateInvoiceApproval` để tạo expected result**, vì policy sai sẽ khiến cả test và implementation sai cùng cách.

### 25.2. Unit test các điều kiện

```ts
test("khác tenant dù có role approver vẫn bị Deny", () => {
  const subject = {
    principalId: "user-A",
    tenantId: "tenant-A",
    status: "ACTIVE" as const,
    permissions: ["invoice.approve"],
    approvalLimitMinor: 500000,
    assurance: "STRONG" as const
  };
  const invoice = {
    id: "invoice-B",
    tenantId: "tenant-B",
    creatorId: "other",
    status: "PENDING" as const,
    amountMinor: 10000,
    currency: "USD",
    version: 7
  };

  const decision = evaluateInvoiceApproval(subject, invoice, "p-v3");
  expect(decision.kind).toBe("DENY");
});

test("creator không được tự phê duyệt", () => {
  const decision = evaluateInvoiceApproval(
    {
      principalId: "user-A",
      tenantId: "tenant-A",
      status: "ACTIVE",
      permissions: ["invoice.approve"],
      approvalLimitMinor: 500000,
      assurance: "STRONG"
    },
    {
      id: "invoice-A",
      tenantId: "tenant-A",
      creatorId: "user-A",
      status: "PENDING",
      amountMinor: 10000,
      currency: "USD",
      version: 3
    },
    "p-v3"
  );
  expect(decision.kind).toBe("DENY");
});
```

Hai ví dụ này chỉ kiểm tra **policy function**, không xác minh nguồn `subject` có thật hay quyền DB đủ hẹp. Integration test phải dùng authenticated test user và resource record đáng tin.

### 25.3. Integration test không có side effect

```ts
// Mã giả: fixtures/api/jobs/records là test harness của hệ thống cụ thể.
test("actor A không thể approve invoice của B", async () => {
  const actorA = await fixtures.user({
    tenant: "A",
    role: "approver",
    assurance: "STRONG"
  });
  const invoiceB = await fixtures.invoice({
    tenant: "B",
    state: "PENDING",
    amountMinor: 10000
  });
  const before = await records.snapshot(invoiceB.id);
  const jobsBefore = await jobs.countFor(invoiceB.id);

  const result = await api.approveInvoice(actorA, invoiceB.id, {
    tenantId: "B",
    role: "approver",
    approved: true
  });

  expect(result.status).not.toBe(200);
  expect(await records.snapshot(invoiceB.id)).toEqual(before);
  expect(await jobs.countFor(invoiceB.id)).toBe(jobsBefore);
});
```

Thử nghiệm quan trọng ở đây là **request có thể chứa claim giả** nhưng phía sau chỉ dùng nguồn đã xác minh. Nếu một test framework truyền trực tiếp `verifiedContext` tự chế vào domain service, nên có thêm test qua HTTP/identity boundary để không bỏ qua khả năng giả mạo ở điểm vào.

### 25.4. PDP timeout và ghi side effect

```ts
test("lỗi PDP không tạo approval, payment job hoặc public file", async () => {
  const approver = await fixtures.user({ tenant: "A", role: "approver" });
  const invoice = await fixtures.invoice({ tenant: "A", state: "PENDING" });
  const before = await records.snapshot(invoice.id);
  const beforeJobs = await jobs.countFor(invoice.id);
  const beforeFiles = await publishedFiles.countFor(invoice.id);
  policy.stubDecision("INDETERMINATE");

  const res = await api.approveInvoice(approver, invoice.id);

  expect(res.status).not.toBe(200);
  expect(await records.snapshot(invoice.id)).toEqual(before);
  expect(await jobs.countFor(invoice.id)).toBe(beforeJobs);
  expect(await publishedFiles.countFor(invoice.id)).toBe(beforeFiles);
});
```

Mock `INDETERMINATE` chỉ là **một đường lỗi**; cần test thêm thực tế timeout, lỗi PIP, policy version không hợp lệ, issuer outage, mất kết nối broker và lỗi storage để xác minh các nhánh khác.

## 26. Property-Based, Metamorphic và Stateful Testing cho ABAC

ABAC rất phù hợp với **kiểm thử theo thuộc tính** vì decision là hàm của nhiều chiều. Nhưng không nên sinh ngẫu nhiên mà không có **oracle được đặc tả**.

### 26.1. Property-based: tenant isolation

> Với mọi subject có tenant A và resource tenant B, nếu không có grant chia sẻ hợp lệ và A khác B, action riêng tư phải không được Permit.

```ts
// Pseudocode; generators, assume và test fixture cần được hiện thực thực tế.
property("không Permit access chéo tenant mặc định", {
  subjectTenant: generators.tenantId(),
  resourceTenant: generators.tenantId(),
  action: generators.oneOf([
    "invoice.read_sensitive",
    "invoice.approve",
    "invoice.export"
  ])
}, async ({ subjectTenant, resourceTenant, action }) => {
  assume(subjectTenant !== resourceTenant);
  const ctx = await fixtures.verifiedUserInTenant(subjectTenant);
  const inv = await fixtures.invoiceInTenant(resourceTenant);
  const decision = await testPdp.evaluate({
    verifiedSubject: ctx,
    action,
    trustedResource: inv,
    environment: fixtures.strongSession()
  });
  assert(decision.kind !== "PERMIT");
});
```

Một engine ABAC thực tế có thể cho cross-tenant qua **explicit grant**; property cần ghi ngoại lệ đó như điều kiện rõ thay vì chặn mọi trường hợp kể cả hợp lệ. Test thêm những identifier có cùng giá trị giữa tenant, encoding khác nhau và resource vừa chuyển owner/tenant.

### 26.2. Property: thiếu thuộc tính thiết yếu không tăng quyền

Nếu policy của `invoice.approve` yêu cầu `resource.amountMinor`, `tenantId` và `status`, xóa hoặc thay một field thành `undefined/null` không được biến `DENY` thành `PERMIT`.

```ts
property("thiếu attribute thiết yếu không thành Permit", {
  field: generators.oneOf(["tenantId", "status", "amountMinor"]),
  invoice: generators.validInvoice()
}, ({ field, invoice }) => {
  const tampered = { ...invoice, [field]: undefined };
  const result = evaluateUntrustedPolicyInput(tampered);
  assert(result.kind !== "PERMIT");
});
```

**Chú ý:** `evaluateUntrustedPolicyInput` là hàm giả định dùng để minh họa. Với TypeScript, việc giữ type `Invoice` trong unit test có thể cản sinh trường `undefined`; test nên đi qua **runtime validation/decoder** như đường thật, không ép type khiến chính kiểm thử bỏ qua validation.

### 26.3. Metamorphic relations: thay một biến thì quyền thay thế nào?

| Biến đổi | Quan hệ kỳ vọng khi policy có điều kiện tương ứng |
| --- | --- |
| Thay `tenantId` body nhưng principal/resource không đổi | Quyền không tăng vì self-claim |
| Đổi action từ `read` thành `approve` | Không giữ nguyên Permit khi thiếu quyền mới |
| Đổi resource sang invoice khác cùng tenant | Phải đánh giá theo owner/state/amount của object mới |
| Tăng invoice amount vượt limit | Permit cũ không được tự giữ |
| Giảm mức session assurance | Action yêu cầu strong auth không trở thành Permit |
| Thay resource `PENDING → PAID` | `approve` không còn hợp lệ |
| Xóa membership trong nguồn có thẩm quyền | Quyền không kéo dài quá freshness contract |
| Thêm client claim `isAdmin=true` | Kết quả không mở quyền nếu claim không được tin |
| Chuyển policy từ v3 sang v4 thêm explicit deny | Không cho Permit trái deny nếu combining rule yêu cầu |
| Đổi cache hit thành miss | Trong cùng policy/context hợp lệ, quyết định bảo mật nhất quán |

**Không giả định ABAC luôn đơn điệu:** có chính sách mà thêm một thuộc tính như `legalHold=true` phải **giảm quyền**, và một user có role cao hơn chưa chắc được bypass SoD. Mỗi metamorphic relation phải được owner xác nhận dựa trên nghĩa của policy.

### 26.4. Stateful test: thử chuỗi thao tác

```mermaid
stateDiagram-v2
    [*] --> Draft
    Draft --> Pending: Submit
    Pending --> Approved: Permit invoice.approve + SoD + limit
    Pending --> Rejected: Deny
    Approved --> Paid: Authorized settlement
    Approved --> Pending: Reopen / invalidate approval
    Rejected --> Draft: Revise
    Paid --> [*]
```

Sinh chuỗi `create → edit → submit → approve → pay`, cùng các trường hợp sai:

- `create → pay` không qua duyệt.
- `approve → editAmount → pay` nhưng grant cũ không ràng buộc version.
- `approve → revokeMembership → pay` khi contract bắt buộc recheck.
- `approve → queue twice → pay twice`.
- `approve invoice A → reuse approval for invoice B`.
- `approve` đồng thời từ hai actor với limit khác nhau.

Reference model phải dựa trên security contract độc lập với implementation, kiểm tra **state cuối, job, external payment, file và audit**. Nếu model chỉ gọi lại cùng hàm PDP của sản phẩm để tính expected result, bug policy có thể không bị phát hiện.

## 27. Fault Injection, vận hành và đo chất lượng chính sách

### 27.1. Các failure modes nên thử

1. **Identity không xác minh được**: không tạo principal từ header/body.
2. **PIP timeout hoặc trả attribute mâu thuẫn**: không cấp quyền khi thuộc tính thiết yếu chưa rõ.
3. **PDP replica khác policy version**: không mở quyền do snapshot bị trộn.
4. **Cache stale ở quyền đã thu hồi**: đáp ứng thời hạn hiệu lực đã duyệt.
5. **Policy admin deployment lỗi một nửa**: rollback hoặc giữ version có bảo đảm, không fail-open.
6. **PDP quá tải**: rate, timeout, retry/backpressure theo ngân sách; không gây cascading failure và không bỏ check.
7. **DB transaction conflict sau Permit**: không commit khi trạng thái resource đổi.
8. **Queue redelivery**: worker idempotent; policy/grant đúng scope.
9. **Storage lỗi khi tạo file**: không phát presigned URL tới object chưa đúng quyền.
10. **Audit sink lỗi**: xử lý theo trách nhiệm audit, không ghi raw user attributes sang sink công khai.

### 27.2. Policy explainability nhưng không tiết lộ quá mức

PDP có thể ghi reason code để người vận hành biết vì sao từ chối:

```json
{
  "decision": "DENY",
  "reasonCode": "ACTION_NOT_ALLOWED",
  "policyId": "invoice-approve",
  "policyVersion": "v3",
  "subjectRef": "subject-17",
  "resourceRef": "invoice-731",
  "action": "invoice.approve",
  "requestId": "req-101"
}
```

Không tự trả mọi reason chi tiết cho client nếu chúng tiết lộ tài nguyên/tài khoản tồn tại, nhãn Confidential, trạng thái tài chính hoặc cấu trúc nội bộ. **Client-facing error** có thể ít thông tin hơn **audit nội bộ được bảo vệ**; cả hai phải nhất quán về không side effect.

### 27.3. Chỉ số theo dõi

| Chỉ số | Giá trị vận hành | Giới hạn khi diễn giải |
| --- | --- | --- |
| PDP latency p50/p95/p99 | Ảnh hưởng SLO | Thấp không đồng nghĩa policy đúng |
| `DENY`/`INDETERMINATE` theo action | Phát hiện lỗi nguồn thuộc tính và abuse | Tăng Deny có thể là bảo vệ tốt, không luôn là bug |
| Attribute freshness/TTL miss | Đo mức stale và khả năng thu hồi | Cache hit nhiều không đồng nghĩa an toàn |
| Policy version distribution | Phát hiện rollout không đồng nhất | Cần so sánh kết quả action quan trọng |
| Permission diff theo release | Bắt thay đổi mở quyền | Phụ thuộc tập fixtures đại diện |
| Cross-tenant test failures | Phát hiện leak khi regression | Không có thất bại không chứng minh toàn bộ hệ thống an toàn |
| PDP availability/timeout | Capacity, SLO và recovery | Không được dùng như lý do fail-open |
| Orphaned grants/admin overrides | Phát hiện quyền tồn tại sau khi hết nhiệm vụ | Cần runbook, owner, review định kỳ |

### 27.4. Thuộc tính nhiều không nhất thiết tốt hơn

Mỗi attribute thêm vào PDP làm tăng **số biến policy, phụ thuộc dữ liệu, độ khó kiểm tra và nguy cơ rò log**. Hãy chọn **những thuộc tính có tác động thật đến quyết định** và có nguồn đủ mạnh. Một policy dễ giải thích, có ít điều kiện đáng tin, có thể an toàn hơn policy 50 điều kiện nhưng nhiều field mơ hồ.

### 27.5. Điều kiện chấp nhận thiết kế

Trước triển khai, owner nên duyệt:

- **Threat model, security invariants và action/resource matrix.**
- Attribute inventory: nguồn, type, scope, freshness, error handling.
- Policy-as-code review, precedence, tests và quyết định rollout/rollback.
- PEP coverage trên route, worker, storage, DB, admin.
- IAM/DB/KMS/broker permissions thực tế.
- Kết quả negative/fault/property/concurrency tests và side effects.
- Các rủi ro chưa giải quyết, SLA, owner, runbook và điều kiện review lại.

Không nhất thiết mọi hệ thống nhỏ phải mua một policy engine hoặc tạo microservice PDP độc lập. **Bằng chứng về chính sách và cưỡng chế nhất quán quan trọng hơn số lượng thành phần kiến trúc.**

## 28. Architecture Decision Record (ADR): ABAC cho SaaS quản lý hóa đơn

> **Tên quyết định:** Dùng authorization theo actor–action–resource–environment, kết hợp role/relationship hiện có với chính sách thuộc tính và PEP bắt buộc.
>
> **Bối cảnh:** Hệ thống đang dùng `role=manager` để xem/duyệt/xuất hóa đơn. Tenant, phòng ban, số tiền, classification và trạng thái nghiệp vụ ảnh hưởng quyền nhưng được kiểm tra rải rác. Có REST, GraphQL, worker, export, search và support tool. Quyền theo tenant không nhất quán, cache stale và account data-plane quá rộng.
>
> **Mục tiêu:** Các bất biến AB-01–AB-10; deny by default, nguồn thuộc tính đáng tin, quyền theo tenant/action/object, tách nhiệm vụ và trạng thái, side effect chỉ sau Permit; có bằng chứng kiểm thử và đường vận hành rõ.
>
> **Phương án A — Giữ RBAC đơn giản và bổ sung kiểm tra ở controller:** chi phí ban đầu thấp nhưng role explosion khi nhiều điều kiện, thiếu bảo đảm enforcement ở worker/batch và dễ copy sai logic.
>
> **Phương án B — PDP tập trung hoàn toàn qua network:** policy có thể quản trị thống nhất và audit rõ, nhưng mọi action phụ thuộc availability/latency, cần xử lý nguồn thuộc tính, cache và chia policy version.
>
> **Phương án C — Hybrid:** role/relationship hiện hữu làm input, ABAC policy chung có thể chạy nhúng/sidecar hoặc dịch vụ theo mức rủi ro; PEP tại domain API/worker/download và quyền DB/IAM hẹp. Policy quản lý theo phiên bản qua PAP và CI/CD bảo vệ.
>
> **Quyết định minh họa:** chọn C. Điều kiện approve/payment nhạy cảm phải có trạng thái resource/amount/version được kiểm tra sát commit, attribution theo principal và kiểm soát admin policy. Read summary có thể dùng cache/grant TTL theo policy; dữ liệu Restricted hoặc quyết định tài chính cần freshness chặt hơn.
>
> **Source of truth:** IdP cho identity; membership/HR service cho role/department/status; resource registry cho tenant, owner, amount, state, classification; workflow store cho approval/grant; trusted runtime cho environment. Caller không tự gắn thuộc tính có thẩm quyền.
>
> **Policy combining:** mặc định Deny, explicit deny như legal hold không bị rule Permit chung bỏ qua, lỗi/missing attribute thiết yếu không thành Permit; semantics của engine phải có tests.
>
> **PEP coverage:** REST/GraphQL/domain service, worker, download; cùng data-plane guard DB/storage/IAM. Không phát tệp public hoặc enqueue side effect ngoài policy được cấp.
>
> **Bằng chứng nghiệm thu:** bảng chính sách được finance/security owner duyệt; test AB-T01–AB-T48 theo phạm vi; property-based, stateful/concurrency, fault injection, rights of actual DB/IAM roles, route inventory, policy decision diff và log/audit.
>
> **Đánh đổi:** tăng nhu cầu làm sạch attribute data, quản lý policy/version và giám sát PDP/PIP; phải chọn caching/freshness để không giảm SLO. Giảm việc mỗi nhóm tự viết logic phân quyền mâu thuẫn và tăng khả năng kiểm chứng.
>
> **Rủi ro còn lại:** issuer/PIP/PAP/CI bị chiếm, dữ liệu attribute sai, role data-plane quá rộng, quyền support đặc biệt, side channel và dữ liệu đã xuất ra ngoài; cần biện pháp độc lập, giám sát và response.
>
> **Điều kiện review lại:** thêm tenant sharing, label/field nhạy cảm, action payment mới, CI/policy engine version mới, object store/download mới, batch/AI tool, thay attr source, yêu cầu revoke chặt hơn hoặc khi policy latency/availability không đạt.

**ADR không chứng minh an toàn chỉ vì chọn “ABAC”.** Phương án được chấp nhận khi **các policy có thể kiểm thử, thuộc tính thật sự đáng tin, điểm thực thi không thể đi vòng theo threat model, và quyền bên dưới phù hợp**.

## 29. Bài tập thực hành: thiết kế ABAC cho hệ thống tài liệu và thanh toán

**Bối cảnh:** một nền tảng SaaS cho các tổ chức A, B và C. Mỗi tổ chức có phòng `Finance`, `HR`, `Operations`. Hệ thống lưu hợp đồng, hóa đơn, tài liệu nhân sự, trạng thái duyệt và thanh toán. Có REST API, GraphQL, `approval-worker`, `export-worker`, object storage, search index, Redis, HR directory và policy service.

Các quy tắc nghiệp vụ dự kiến:

- User active và là thành viên tenant mới được truy cập dữ liệu tenant đó.
- User có `invoice.read_summary` chỉ thấy thông tin tổng quát; đọc chi tiết ngân hàng cần permission nhạy cảm riêng.
- Finance approver được duyệt invoice `PENDING` cùng tenant/department trong hạn mức và không do chính họ tạo.
- Với invoice rủi ro cao, policy yêu cầu xác thực mạnh và một người duyệt độc lập.
- Worker thanh toán chỉ được chạy job đã được ghi nhận ở registry đáng tin với amount, tenant, invoice version và idempotency.
- Tài liệu `RESTRICTED:HR` không được đọc chỉ vì user có clearance đủ lớn nhưng không có HR compartment.
- Download/export tệp đã tạo vẫn cần kiểm tra quyền người nhận và classification.
- Không có cơ chế quyền toàn cục mặc định cho support; break-glass có quy trình/phạm vi/hết hạn và audit riêng.

### Một số vấn đề đang tồn tại

1. User Mai là admin ở A, viewer ở B; cache chỉ lưu `isAdmin(Mai)=true`.
2. Client gửi `department=Finance`, `approvalLimit=200000` và `tenantId` trong body.
3. Phòng ban trong HR directory có thể được cập nhật chậm tới 15 phút.
4. Invoice dùng `amount=1000` nhưng không luôn có `currency`.
5. Web API có policy đúng nhưng GraphQL resolver có method `getInvoiceById` không có tenant filter.
6. Worker nhận `{"approved":true, "invoiceId":"..."}` trực tiếp từ queue.
7. Export có thể ghi CSV public trước khi policy check hoàn tất.
8. Search trả `count` và snippet của invoice Restricted.
9. Khi PDP timeout, một helper trả `lastKnownPermit` không thời hạn.
10. Có runtime DB account `service_admin` dùng chung cho mọi worker.
11. Support có thể thay `ownerId`, classification và policy bằng cùng một tài khoản.
12. Policy `manager can approve` có thể mâu thuẫn với `legalHold denies all changes`.

### Nhiệm vụ A — Tạo attribute inventory

Lập bảng cho ít nhất **mười thuộc tính**: subject status/role/membership, tenant, department, project relationship, resource owner, classification/compartment, invoice state, amount/currency, session assurance, legal hold, approved grant. Với từng thuộc tính ghi **type, source of truth, owner, tính đáng tin, scope, TTL, hành vi missing/error**.

**Câu hỏi khó:** HR directory cập nhật chậm có chấp nhận được cho đọc thông tin Internal nhưng không chấp nhận được cho duyệt chuyển tiền không? Đề xuất hai chiến lược freshness tương ứng, nêu rủi ro thu hồi.

### Nhiệm vụ B — Viết policy cho bốn action

Thiết kế policy `invoice.read_summary`, `invoice.read_sensitive`, `invoice.approve` và `invoice.pay`. Mỗi policy cần:

1. Principal và role/permission theo **đúng tenant**.
2. Hành động và resource attributes.
3. Nguồn và trạng thái của dữ liệu cần xác minh.
4. Context (assurance, thời điểm hoặc policy version nếu cần).
5. SoD, legal hold, limit/đơn vị tiền tệ và conflict handling.
6. Hành vi `PERMIT`, `DENY`, `INDETERMINATE`.
7. Điểm nào chịu trách nhiệm chặn **side effects**.

Viết policy dưới dạng bảng quyết định, pseudocode hoặc DSL đã học; **không cần một sản phẩm PDP cụ thể** để mô tả đúng hợp đồng.

### Nhiệm vụ C — Vẽ DFD và xác định PEP/PDP/PIP/PAP

Vẽ luồng:

```text
Client/Service → API PEP → PDP → PIP (IdP/HR/Resource DB)
                                      ↑
                                PAP + policy version
                          ↓
API → Trusted job registry → Queue → Worker PEP → DB/Payment
API → Private export → Download PEP → authorized recipient
```

Đánh dấu các đường **GraphQL, search, support, batch, DB direct và object storage**. Xác định nguồn attribute nào được **caller kiểm soát** và nguồn nào có quyền nghiệp vụ thật. Nêu ít nhất bốn nơi một kiểm tra ở gateway **không đủ**.

### Nhiệm vụ D — Thiết kế ABAC test plan

Viết ít nhất **15 negative tests và ba positive tests**, gồm:

- User A truy cập resource B, user đa tenant có role khác nhau.
- Sửa `department`, `approvalLimit`, `tenantId` và `approved` từ body.
- Thiếu `currency`, classification hoặc membership.
- Session assurance thấp, self-approval, legal hold.
- Policy combining khi một rule Permit và rule khác Deny.
- PDP/PIP timeout hoặc policy cache stale.
- Invoice đổi amount/state sau check.
- Worker queue giả, replay và credential quyền rộng.
- GraphQL bypass, search snippet, public export và signed URL.
- Một invoice hợp lệ được approve và pay đúng một lần.

Với mỗi test ghi **oracle được owner xác nhận, lớp test, fixture, side effect cần đo, policy/attribute version**. Bổ sung hai property tests về cross-tenant isolation và missing attribute, một stateful/concurrency test, hai fault-injection tests, và một permission test với runtime DB/IAM role.

### Nhiệm vụ E — ADR và rollout

So sánh ba lựa chọn: `if` trong controller + RBAC, PDP tập trung, hybrid ABAC PEP nhiều tầng. Trình bày **threat model, SLO, chi phí PIP/PDP, policy authoring, freshness, audit, test coverage, quyền runtime, kế hoạch migration và rollback**. Đề xuất cách dùng shadow decision diff mà **không để policy shadow thực hiện side effect**.

### Gợi ý tự đối chiếu

Một đáp án mạnh không dùng `role=manager` làm Permit toàn hệ thống và không lấy `tenantId/department/approved` tự khai. Nó giữ **identity/membership đáng tin**, lấy invoice attrs từ resource registry, áp `action` riêng, bảo vệ SoD, currency/limit, state/version và legal hold. `PERMIT` phải được kiểm tra đúng lúc và tại đúng PEP; worker chỉ dùng scoped job/grant, download có PEP riêng; DB/storage runtime role không rộng quá nhu cầu; lỗi PDP/PIP không mở quyền. Test kiểm tra cả **khả năng thực thi đúng luồng hợp lệ** và **không có tác dụng phụ khi trái quyền**.

**Bài nâng cao:** cho phép user A chia sẻ một báo cáo Internal với B ở chế độ read-only trong bảy ngày, nhưng không chuyển quyền export/reshare. Hãy bổ sung relationship/grant vào policy mà không để B tự sửa `shared=true`, không tạo quyền từ owner giả và không tiếp tục access sau khi grant hết hạn theo thời gian đã cam kết.

## 30. Checklist review Attribute-Based Authorization trước triển khai

1. **Có security contract cho action/resource chưa?** `read`, `approve`, `export`, `pay`, `share` có tách khi cần?
2. **Các attribute đã có owner và nguồn đáng tin chưa?** Identity, membership, role, department, owner, classification, state, amount?
3. **Đã phân biệt subject, resource, action và environment chưa?** Có trộn claim user với quyền resource không?
4. **Client có thể tự nâng quyền qua field/header không?** `isAdmin`, `tenantId`, `approved`, `department`, `clearance`?
5. **Đã xác định scope role theo tenant/project chưa?** User admin A có bị nhầm thành admin B không?
6. **Có kiểm tra object-level authorization không?** Biết ID không tự là quyền đọc/ghi.
7. **Field-level policy có rõ không?** Cho đọc summary có vô tình trả thông tin nhạy cảm trong JSON/file/search?
8. **Phân loại/compartment có đúng không?** Clearance cao có tự bypass HR/Finance compartment không?
9. **Action permission có đúng nghĩa không?** Được đọc có tự được approve/export/delete không?
10. **Có state/version, SoD và hạn mức không?** Self-approval, legal hold, currency, threshold có được mô hình hóa?
11. **Thuộc tính có độ mới phù hợp không?** JWT claims, HR membership, cache và job delay có được kiểm soát?
12. **Missing/null/malformed attribute xử lý thế nào?** Không mặc định public, admin hoặc tenant all?
13. **PEP có thật sự chặn side effect chưa?** Không enqueue, publish, update trước khi Permit.
14. **Có coverage các đường phụ không?** REST v1/v2, GraphQL, worker, cron, CLI, BI, search, support, file download?
15. **PDP/PIP có workload identity và quyền tối thiểu không?** Không gửi mọi hồ sơ nhạy cảm chỉ để quyết định.
16. **Policy combining/explicit Deny có rule rõ không?** Không có Permit từ một rule bỏ qua một deny bắt buộc.
17. **`INDETERMINATE` và `NOT_APPLICABLE` có semantics rõ không?** Không biến lỗi thành quyền.
18. **Obligations bắt buộc có được thực thi không?** Step-up, masking, quota, audit hoặc transaction conditions?
19. **Cache key/TTL/invalidation có đầy đủ không?** Actor/action/resource/tenant/policy/resource version/context?
20. **Có chống TOCTOU không?** Resource đổi sau Permit có conditional commit hoặc grant version-bound không?
21. **Có kiểm soát async không?** Job queue không tự làm authority, worker kiểm tra context/expiry/idempotency?
22. **Quyền DB/IAM/KMS/storage thực tế hẹp chưa?** Role runtime có thể bypass logic PEP không?
23. **PAP và CI/CD có bảo vệ policy changes chưa?** Ai có thể sửa/nới quyền, deploy, rollback, tắt audit?
24. **Có policy diff theo quyền không?** Một ký tự `AND → OR` có mở Permit cho fixture trái quyền không?
25. **Shadow/canary có an toàn không?** Policy shadow chỉ quan sát, không phát side effect.
26. **Có negative tests và positive tests độc lập không?** Không dùng PDP implementation làm oracle cho chính nó?
27. **Có property-based/stateful/fault tests không?** Tenant, missing attribute, cache stale, concurrency, timeout?
28. **Đã kiểm tra side effects thật chưa?** DB, queue, email, payment provider, object storage, audit?
29. **Có giới hạn latency và availability không fail-open không?** PDP/PIP capacity, retry/backoff, timeout/SLO?
30. **Có audit đủ giải thích mà không lộ dữ liệu không?** Policy version, principal/action/resource ref, reason code, sink ACL?
31. **Có quản trị ngoại lệ và break-glass không?** Quyền cấp có scope/time/audit/approval, không là bypass vĩnh viễn?
32. **Có ADR và điều kiện review lại không?** Thêm attribute/source, action, tenant sharing, AI/tool, worker, schema, role hoặc công nghệ mới?

## Ghi nhớ

**Attribute-based authorization (ABAC)** cho phép ra quyết định dựa trên **thuộc tính có thẩm quyền của chủ thể, tài nguyên, hành động và ngữ cảnh**, để quyền phản ánh đúng tenant, người sở hữu, quan hệ, phân loại, trạng thái và điều kiện sử dụng. Nhưng **ABAC không an toàn chỉ vì policy có nhiều biểu thức**: mọi attribute có ảnh hưởng tới quyền phải có nguồn đáng tin và freshness được xác định; PEP phải chặn đúng side effect ở các đường thực thi; PDP/PIP lỗi không được mở quyền; PAP/policy changes phải được kiểm soát; và quyền DB/IAM bên dưới phải phù hợp với threat model. **Kết hợp ABAC với RBAC/ReBAC khi cần, ưu tiên policy dễ giải thích và kiểm thử được.** Dùng decision matrix, negative/property/stateful/fault tests, kiểm tra IAM thật, audit/rollout và ADR để chứng minh từng bất biến trước khi đưa một thiết kế phân quyền vào production.
