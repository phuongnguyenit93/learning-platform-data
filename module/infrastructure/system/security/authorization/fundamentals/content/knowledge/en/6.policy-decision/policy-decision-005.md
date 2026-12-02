# Policy conflict: Xử lý xung đột giữa các chính sách phân quyền

Trong hệ thống có nhiều vai trò, nhóm người dùng, tổ chức (tenant) và điều kiện truy cập, một yêu cầu có thể khớp **nhiều chính sách** cùng lúc. Chính sách theo vai trò cho phép đọc tài liệu, trong khi chính sách bảo mật dữ liệu lại cấm đọc chính tài liệu đó. **Policy conflict** (xung đột chính sách) là tình huống các quy tắc áp dụng cho cùng một yêu cầu đưa ra kết quả hoặc nghĩa vụ thực thi không tương thích. Hệ thống phải có quy tắc kết hợp rõ ràng để đưa ra **một quyết định cuối cùng** mà server có thể thực thi và kiểm toán.

Bài học thuộc chương **Policy decision** của module **SECURITY_AUTHORIZATION_FUNDAMENTALS**. Trọng tâm là quyết định cấp quyền từ **chủ thể (subject), hành động (action), tài nguyên (resource) và ngữ cảnh (context)**; phân biệt việc đã xác thực người dùng với việc họ được phép thực hiện hành động cụ thể. Các tình huống dưới đây kết hợp RBAC, ABAC, quyền ở cấp đối tượng và tenant, xử lý quyết định trên server, kiểm toán và kiểm thử lỗi truy cập.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Nhận diện khi nhiều chính sách cùng áp dụng và phân biệt **xung đột thực sự** với việc một chính sách không áp dụng.
2. Phân biệt quyết định trung gian `Allow`, `Deny`, `NotApplicable`, `Indeterminate` và quyết định cuối cùng tại điểm thực thi.
3. Chọn, mô tả và áp dụng nhất quán thuật toán kết hợp chính sách, đặc biệt là **deny-overrides** và **default deny**.
4. Thiết kế thứ tự ưu tiên cho ranh giới tenant, trạng thái tài khoản, vai trò, thuộc tính tài nguyên và ngoại lệ có kiểm soát.
5. Kiểm thử các trường hợp chính sách chồng lấn, lỗi đánh giá và nguy cơ cấp quyền trái phép (IDOR/BOLA, vượt tenant).

## 2. Xung đột phát sinh ở đâu?

Ví dụ: Alice đăng nhập hợp lệ, có vai trò `analyst` trong tenant `A`, đang yêu cầu hành động `report:read` với báo cáo `R-42` thuộc tenant `A`. Báo cáo được đánh dấu `restricted` và Alice không có mức cho phép dữ liệu tương ứng.

| Chính sách | Phạm vi và điều kiện | Kết quả cho yêu cầu |
|---|---|---|
| `P-RBAC-READ` | Vai trò `analyst` được đọc báo cáo thuộc tenant của mình | `Allow` |
| `P-CLASSIFICATION` | Báo cáo `restricted` chỉ được đọc khi có mức truy cập tương ứng | `Deny` |
| `P-TENANT` | Cấm truy cập tài nguyên ngoài tenant đã được xác minh | `NotApplicable` (vì cùng tenant) |

Nếu chỉ kiểm tra vai trò và dừng ở kết quả `Allow` đầu tiên, Alice sẽ đọc được dữ liệu mà chính sách phân loại yêu cầu phải bảo vệ. Đăng nhập thành công chỉ chứng minh danh tính theo cơ chế xác thực; **nó không giải quyết xung đột cấp quyền**.

Các dạng xung đột thường gặp:

- **RBAC với ABAC:** vai trò được phép thao tác nhưng thuộc tính của tài nguyên (mức độ nhạy cảm, trạng thái khóa, giờ làm việc) yêu cầu từ chối.
- **Quyền cấp đối tượng với quy tắc toàn hệ thống:** chủ sở hữu được phép sửa tài liệu nhưng tài liệu đã được chốt hoặc tài khoản đã bị vô hiệu hóa.
- **Quyền trong tenant với ranh giới tenant:** quyền quản trị ở tenant `A` không đồng nghĩa quyền thao tác với đối tượng của tenant `B`.
- **Chính sách kế thừa và ngoại lệ:** nhóm cha cho phép, nhóm con từ chối hoặc ngoại lệ cho một vai trò đặc biệt muốn thay đổi kết quả.
- **Nghĩa vụ (obligation) không tương thích:** hai chính sách cùng cho phép nhưng đặt ra cách xử lý mâu thuẫn, chẳng hạn một chính sách yêu cầu che trường nhạy cảm còn chính sách khác giả định trả về dữ liệu đầy đủ. Đây là xung đột ở phần thực thi, ngay cả khi cả hai cùng trả `Allow`.

Không phải hai quy tắc cùng khớp là xung đột: hai kết quả `Allow` có điều kiện tương thích vẫn có thể kết hợp; `NotApplicable` không phải một lời từ chối chủ động.

## 3. Bốn kết quả đánh giá và quyết định cuối

Trong một bộ đánh giá chính sách (Policy Decision Point, **PDP**), mỗi chính sách có thể trả một kết quả trung gian:

| Kết quả | Ý nghĩa | Điều cần tránh |
|---|---|---|
| `Allow` | Chính sách áp dụng và chấp thuận yêu cầu | Không xem một `Allow` đơn lẻ là quyết định chung trước khi xét các chính sách liên quan. |
| `Deny` | Chính sách áp dụng và **chủ động từ chối** | Không đánh đồng với `NotApplicable`. |
| `NotApplicable` | Điều kiện áp dụng không khớp, chính sách không đưa ra ý kiến | Không chuyển thành `Allow`. |
| `Indeterminate` | Không thể đánh giá đáng tin cậy do lỗi hoặc thiếu thông tin cần thiết | Không bỏ qua lỗi để cấp quyền. |

Sau khi kết hợp, **Policy Enforcement Point (PEP)** ở server nhận quyết định thực thi cuối: cho phép hoặc từ chối. Trong thiết kế bảo thủ của bài này, `Indeterminate` dẫn đến từ chối (**fail closed**), và nếu không có bất kỳ chính sách cấp quyền phù hợp nào thì cũng từ chối (**default deny**).

Ví dụ quan trọng: cùng tenant khiến `P-TENANT` trả `NotApplicable` ở trên không có nghĩa tài nguyên được phép truy cập. Nó chỉ có nghĩa điều kiện *cấm vượt tenant* không bị kích hoạt. Một chính sách khác vẫn phải cấp `Allow` hợp lệ.

Mô hình dòng quyết định:

```mermaid
flowchart TD
    A[Request: subject, action, resource, context] --> B[PEP xác minh ngữ cảnh tin cậy và gọi PDP]
    B --> C[Đánh giá các policy áp dụng]
    C --> D{Có Deny hoặc Indeterminate?}
    D -- Có --> E[Deny]
    D -- Không --> F{Có ít nhất một Allow?}
    F -- Có --> G[Allow]
    F -- Không --> E
    E --> H[PEP chặn hành động và ghi audit]
    G --> I[PEP thực thi nghĩa vụ bắt buộc rồi xử lý]
```

Sơ đồ diễn tả **quy tắc kết hợp được lựa chọn cho ví dụ**, không phải quy định rằng mọi sản phẩm PDP đều dùng cùng thuật toán.

## 4. Thuật toán kết hợp chính sách (policy combining algorithm)

Khi xây dựng hệ thống, phải xác định rõ thuật toán nào được áp dụng tại từng tập chính sách, được cấu hình ở đâu và có thể thay đổi theo phiên bản nào. Một số lựa chọn phổ biến:

| Thuật toán | Quy tắc chính | Khi nào phù hợp / rủi ro |
|---|---|---|
| **Deny-overrides** | Chỉ cần có từ chối tường minh thì kết quả chung là từ chối. Nếu không có từ chối hoặc lỗi, cần ít nhất một `Allow`. | Phù hợp nhiều API bảo vệ dữ liệu; một chính sách cấm sẽ chặn quyền cho phép rộng. |
| **Permit-overrides / allow-overrides** | Một kết quả cho phép có thể thắng các kết quả từ chối tùy ngữ nghĩa triển khai. | Chỉ dùng khi chủ đích đặc tả rõ; dễ gây lộ dữ liệu khi chính sách cho phép quá rộng. |
| **First-applicable** | Dùng kết quả của quy tắc áp dụng đầu tiên theo thứ tự đã định. | Hợp với danh sách quy tắc ưu tiên rõ ràng; đổi thứ tự có thể đổi quyền. |
| **Only-one-applicable** | Chỉ chấp nhận khi chính xác một chính sách áp dụng; nhiều chính sách cùng áp dụng tạo trường hợp cần xử lý riêng. | Hữu ích khi chủ đích thiết kế là các phạm vi không chồng lấn; cần chính sách an toàn cho lỗi hoặc sự mơ hồ. |
| **Most-specific / priority-based** | Quy tắc cụ thể hơn hoặc có độ ưu tiên cao hơn quyết định, theo tiêu chí được công bố. | Hợp với quyền kế thừa và ngoại lệ; phải định nghĩa mức độ cụ thể, thứ tự và giới hạn ngoại lệ. |

Các hệ thống dùng chuẩn như XACML có thể định nghĩa cách xử lý `Indeterminate` chi tiết hơn; tên thuật toán không tự bảo đảm fail closed. Cần đọc ngữ nghĩa của engine đang sử dụng và kiểm thử chính xác phiên bản triển khai.

### Deny-overrides khác default deny như thế nào?

- **Deny-overrides** trả lời câu hỏi *“Nếu vừa có quyền cho phép vừa có quy tắc từ chối thì bên nào thắng?”* — `Deny` thắng.
- **Default deny** trả lời câu hỏi *“Nếu không có quy tắc nào cấp quyền thì sao?”* — từ chối.
- **Fail closed** trả lời câu hỏi *“Nếu không đánh giá được chính sách cần thiết thì sao?”* — từ chối thay vì đoán là được phép.

Ba nguyên tắc giải quyết **ba tình huống khác nhau** và nên được định nghĩa riêng. Quy tắc `Allow` cho tất cả tài nguyên của tenant không thể tự vượt qua một `Deny` dành cho tài liệu nhạy cảm nếu đã chọn deny-overrides.

### Định nghĩa thứ tự ưu tiên và ngoại lệ

Một cách tổ chức dễ kiểm soát là:

1. **Bất biến bảo vệ:** đối tượng phải thuộc tenant hợp lệ; subject phải còn hiệu lực; phạm vi truy cập đã được server xác minh. Vi phạm tạo `Deny` bắt buộc.
2. **Cấm theo thuộc tính:** dữ liệu bị hạn chế, tài nguyên bị khóa, hành động bị cấm trong ngữ cảnh cụ thể tạo `Deny`.
3. **Cấp quyền:** vai trò (RBAC), quan hệ sở hữu, quyền trên đối tượng (ACL) hoặc điều kiện ABAC có thể tạo `Allow`.
4. **Mặc định:** nếu không có `Allow` hợp lệ, từ chối.

Trường hợp quản trị viên cần truy cập khẩn cấp (**break-glass**), hãy tạo chính sách ngoại lệ riêng với điều kiện minh bạch (ví dụ phiên truy cập khẩn cấp đã được phê duyệt, MFA, thời hạn ngắn, ghi audit), xác định **chính xác** quy tắc nào được miễn và những giới hạn nào vẫn bắt buộc. Không dùng một `Allow` toàn cục để vượt qua ranh giới tenant hoặc mọi quy tắc từ chối. Với deny-overrides, ngoại lệ phải được mô hình hóa **trong điều kiện của chính sách từ chối hoặc trong tầng kết hợp được thiết kế rõ ràng**; chỉ thêm một `Allow` không đủ để thắng `Deny` hiện hữu.

## 5. Ví dụ triển khai trên server bằng TypeScript

Đây là ví dụ nhỏ có thể đọc độc lập, dùng **deny-overrides + default deny + fail closed**. Mọi dữ liệu trong `subject`, quyền tenant và thuộc tính `resource` phải được truy xuất hoặc kiểm chứng ở server trước khi tạo yêu cầu đánh giá; không tin trực tiếp các giá trị do client tự khai báo.

```ts
type Effect = "Allow" | "Deny" | "NotApplicable" | "Indeterminate";
type Action = "report:read" | "report:update";

type AccessRequest = {
  subject: {
    id: string;
    tenantId: string; // tenant đang hoạt động, đã xác minh tư cách thành viên
    active: boolean;
    roles: string[];
    clearance: "standard" | "restricted";
  };
  action: Action;
  resource: {
    id: string;
    tenantId: string; // lấy từ bản ghi tài nguyên ở server
    ownerId: string;
    classification: "public" | "restricted";
    locked: boolean;
  };
};

type Policy = {
  id: string;
  evaluate: (request: AccessRequest) => Effect;
};

const policies: Policy[] = [
  {
    id: "tenant-boundary",
    evaluate: ({ subject, resource }) =>
      subject.tenantId !== resource.tenantId ? "Deny" : "NotApplicable",
  },
  {
    id: "inactive-account",
    evaluate: ({ subject }) => (subject.active ? "NotApplicable" : "Deny"),
  },
  {
    id: "restricted-report",
    evaluate: ({ action, resource, subject }) =>
      action === "report:read" &&
      resource.classification === "restricted" &&
      subject.clearance !== "restricted"
        ? "Deny"
        : "NotApplicable",
  },
  {
    id: "locked-report",
    evaluate: ({ action, resource }) =>
      action === "report:update" && resource.locked ? "Deny" : "NotApplicable",
  },
  {
    id: "analyst-can-read",
    evaluate: ({ action, subject }) =>
      action === "report:read" && subject.roles.includes("analyst")
        ? "Allow"
        : "NotApplicable",
  },
  {
    id: "owner-can-update",
    evaluate: ({ action, subject, resource }) =>
      action === "report:update" && resource.ownerId === subject.id
        ? "Allow"
        : "NotApplicable",
  },
];

type FinalDecision = {
  allowed: boolean;
  reason: "explicit_deny" | "evaluation_error" | "grant" | "no_grant";
  matchedPolicyIds: string[];
};

function decide(request: AccessRequest, rules = policies): FinalDecision {
  const results = rules.map(({ id, evaluate }) => {
    try {
      return { id, effect: evaluate(request) };
    } catch {
      // Lỗi đánh giá không được biến thành NotApplicable/Allow.
      return { id, effect: "Indeterminate" as Effect };
    }
  });

  const matching = (effect: Effect) =>
    results.filter((r) => r.effect === effect).map((r) => r.id);

  const denies = matching("Deny");
  if (denies.length > 0) {
    return { allowed: false, reason: "explicit_deny", matchedPolicyIds: denies };
  }

  const errors = matching("Indeterminate");
  if (errors.length > 0) {
    return { allowed: false, reason: "evaluation_error", matchedPolicyIds: errors };
  }

  const grants = matching("Allow");
  if (grants.length > 0) {
    return { allowed: true, reason: "grant", matchedPolicyIds: grants };
  }

  return { allowed: false, reason: "no_grant", matchedPolicyIds: [] };
}
```

**Giải thích:**

- `tenant-boundary`, `inactive-account`, `restricted-report` và `locked-report` có thể từ chối dù một vai trò hoặc quan hệ sở hữu cho phép.
- Mỗi quy tắc trả `NotApplicable` khi yêu cầu ở ngoài phạm vi của nó. Điều này giảm nhầm lẫn giữa “chưa cấp quyền” và “chủ động cấm”.
- PDP đánh giá **toàn bộ** quy tắc trong ví dụ, rồi xét `Deny` trước, lỗi đánh giá tiếp theo và `Allow` sau cùng. Không xảy ra tình trạng quyền phụ thuộc thứ tự phần tử trong mảng.
- `matchedPolicyIds` hỗ trợ kiểm toán và giải thích nội bộ. Không trả nội dung điều kiện chính sách hay thông tin nhạy cảm trực tiếp cho client.
- Đây là mô hình học tập: triển khai thực tế còn cần xác thực schema đầu vào, lấy thuộc tính từ nguồn tin cậy, kiểm soát phiên bản chính sách, quản lý nghĩa vụ và tránh thay đổi tài nguyên giữa lúc kiểm tra với lúc ghi.

### Tích hợp vào API

PEP đặt tại server, gần thao tác dữ liệu được bảo vệ:

```ts
// Giả mã handler; các hàm phụ thuộc framework và tầng dữ liệu cụ thể.
async function updateReport(req: Request, reportId: string) {
  const subject = await loadAuthenticatedSubject(req); // identity + tenant membership
  const report = await loadReportById(reportId);        // thuộc tính thật từ DB
  if (!report) return responseNotFound();

  const decision = decide({
    subject,
    action: "report:update",
    resource: report,
  });

  await writeAuthorizationAudit({ subject, reportId, decision });
  if (!decision.allowed) return responseForbidden();

  // Kiểm tra/ghi nhất quán trong giao dịch nếu trạng thái report có thể đổi.
  return persistReportUpdate(req, report);
}
```

`Request`, các hàm `loadAuthenticatedSubject`, `loadReportById` và `response...` ở đây là giao diện minh họa, không phải đoạn có thể chạy độc lập. Với endpoint cập nhật, ràng buộc về phiên bản/khóa tài nguyên nên được xác nhận ngay khi ghi (ví dụ trong transaction) để tránh **TOCTOU**: tài nguyên đổi trạng thái thành `locked` sau khi đã được kiểm tra. Với tài nguyên nhạy cảm hoặc nhiều tenant, truy vấn dữ liệu nên ràng buộc quyền tenant đã được xác minh và phân biệt cẩn thận `403`/`404` để hạn chế lộ sự tồn tại của đối tượng.

## 6. Phân tích kết quả trên các trường hợp cụ thể

Giả sử tài nguyên là báo cáo trong tenant `A`, và các chính sách của đoạn mã ở trên được áp dụng:

| Tình huống | Quy tắc tạo `Allow` | Quy tắc tạo `Deny` | Kết quả cuối |
|---|---|---|---|
| Alice: tenant `A`, `analyst`, đọc báo cáo `public` | `analyst-can-read` | Không | **Allow** |
| Alice: tenant `A`, `analyst`, đọc báo cáo `restricted`, clearance `standard` | `analyst-can-read` | `restricted-report` | **Deny** |
| Bob: tenant `B`, `analyst`, đọc báo cáo tenant `A` | `analyst-can-read` | `tenant-boundary` | **Deny** |
| Carol: tenant `A`, chủ báo cáo, sửa khi `locked = true` | `owner-can-update` | `locked-report` | **Deny** |
| Dave: tenant `A`, tài khoản `active = false`, sở hữu báo cáo muốn sửa | `owner-can-update` | `inactive-account` | **Deny** |
| Erin: tenant `A`, tài khoản hợp lệ, không có vai trò hoặc quyền phù hợp | Không | Không | **Deny** vì `no_grant` |
| PDP đọc thuộc tính chính sách bị lỗi, một quy tắc khác cho phép | Có thể có `Allow` | Có `Indeterminate` | **Deny** vì `evaluation_error`, nếu không có `Deny` tường minh |

Ở ví dụ Bob, việc `analyst-can-read` trả `Allow` không làm mất ranh giới tenant. Mỗi chính sách chỉ phát biểu về phạm vi của chính nó; **quy tắc kết hợp** mới quyết định liệu quyền đó có đủ để thực thi hay không.

## 7. Những bẫy thiết kế cần nhận diện

### 7.1. “Allow đầu tiên là xong”

```ts
// Sai nếu yêu cầu áp dụng deny-overrides:
for (const policy of policies) {
  if (policy.evaluate(request) === "Allow") return true;
}
```

Đoạn này bỏ qua `Deny` xuất hiện phía sau và biến thứ tự khai báo thành một quyền ưu tiên ngoài ý muốn. Nếu hệ thống cố ý dùng **first-applicable**, thứ tự phải được tài liệu hóa, cố định và kiểm thử; không được vô tình có hành vi đó trong hệ thống cam kết deny-overrides.

### 7.2. Biến lỗi thuộc tính thành quyền truy cập

Nếu không tải được nhãn phân loại tài liệu và mặc định gán `public`, chính sách `restricted-report` sẽ không chặn được yêu cầu. Dữ liệu thiếu hoặc lỗi từ nguồn thuộc tính (Policy Information Point, **PIP**) cần được coi là không đủ căn cứ để cấp quyền. Cần phân biệt **“không khớp điều kiện”** với **“không xác định được điều kiện”**.

### 7.3. Nhầm vai trò quản trị với quyền toàn cục

Vai trò `tenant_admin` của tenant `A` không có ý nghĩa tự động với đối tượng tenant `B`. Hãy giới hạn quyết định theo cặp `(subject.tenantId, resource.tenantId)` lấy từ nguồn đáng tin cậy; nếu ứng dụng cho phép một người dùng thuộc nhiều tenant, tenant hiện hoạt phải được xác minh và ràng buộc nhất quán với yêu cầu.

### 7.4. Ngoại lệ âm thầm phá các quy tắc bảo vệ

Một ACL cấp `Allow` trên đối tượng có thể chồng lên `Deny` do trạng thái tài khoản hoặc tính nhạy cảm của dữ liệu. Thiết kế “quyền cụ thể luôn thắng” có thể vô tình bỏ qua quy tắc an toàn toàn hệ thống. Ngoại lệ phải chỉ rõ điều kiện miễn, phạm vi được miễn, người/phương thức phê duyệt và dấu vết kiểm toán.

### 7.5. Chỉ chặn giao diện

Ẩn nút “Sửa báo cáo” trên giao diện không giải quyết xung đột nếu API vẫn cho phép gọi trực tiếp bằng ID của báo cáo khác. PEP phải được thực thi ở đường đi truy cập dữ liệu trên server cho **từng hành động và đối tượng**. Điều này đặc biệt quan trọng để phòng IDOR/BOLA.

### 7.6. Điều kiện bổ sung không được thực thi

Nếu một chính sách cấp quyền kèm nghĩa vụ như “phải xác nhận MFA” hoặc “phải che trường nhạy cảm”, không thể coi `Allow` là hoàn tất trước khi PEP thực hiện nghĩa vụ bắt buộc. Khi các nghĩa vụ xung đột hoặc không thể thực thi, chọn từ chối hoặc cơ chế giải quyết được đặc tả và kiểm thử; không tự ý bỏ nghĩa vụ bảo vệ.

## 8. Kiểm thử policy conflict có hệ thống

Thiết kế bộ kiểm thử theo **cặp quy tắc chồng lấn** và theo các ranh giới truy cập, thay vì chỉ thử từng vai trò riêng lẻ.

| Nhóm kiểm thử | Yêu cầu cần có | Kết quả mong đợi với thuật toán bài học |
|---|---|---|
| Cho phép đơn lẻ | Vai trò hợp lệ, cùng tenant, không bị hạn chế | `Allow` |
| Cho phép + từ chối | `analyst` đọc `restricted` nhưng thiếu clearance | `Deny` |
| Quyền đối tượng + từ chối | Chủ sở hữu cập nhật báo cáo bị khóa | `Deny` |
| Vượt tenant | Người có vai trò hợp lệ nhưng tài nguyên thuộc tenant khác | `Deny` |
| Không chính sách cấp quyền | Chủ thể hợp lệ nhưng không có quyền thao tác | `Deny` |
| Tài khoản bị vô hiệu hóa | ACL hoặc vai trò có quyền nhưng `active = false` | `Deny` |
| Lỗi đánh giá chính sách | Một quy tắc ném exception, quy tắc khác `Allow` | `Deny` |
| Chính sách đổi thứ tự | Hoán đổi thứ tự quy tắc trong deny-overrides | Quyết định **không đổi** |
| Chính sách thay phiên bản | Thay quy tắc/chính sách theo phiên bản mới | Các thay đổi quyền phải được phát hiện bằng regression test |

Ví dụ kiểm thử có thể biểu diễn bằng các khẳng định:

```ts
// Các fixture tạo AccessRequest đúng schema đã định nghĩa bên trên.
expect(decide(aliceReadsRestricted()).allowed).toBe(false);
expect(decide(bobReadsAnotherTenant()).allowed).toBe(false);
expect(decide(carolUpdatesLockedReport()).allowed).toBe(false);
expect(decide(aliceReadsPublic()).allowed).toBe(true);
expect(decide(aliceReadsRestricted(), [...policies].reverse()).allowed).toBe(false);
expect(decide(aliceReadsPublic(), [
  ...policies,
  { id: "broken-policy", evaluate: () => { throw new Error("PIP offline"); } },
]).allowed).toBe(false);
```

Các fixture và `expect` minh họa ý tưởng kiểm thử, không phải một bộ test đầy đủ đã khai báo. Với hệ thống thật, cần thêm kiểm thử thay đổi tenant trong phiên, resource không tồn tại, chính sách kế thừa, xử lý đồng thời, tính nhất quán giữa các API và ngữ cảnh (MFA, thời gian, mạng, trạng thái tài khoản).

Trong đánh giá bảo mật, có thể tạo **ma trận subject × action × resource × context** và chọn các tổ hợp ranh giới: vừa được cấp quyền vai trò nhưng sai tenant; vừa là chủ sở hữu nhưng bị khóa; vừa được ACL cho phép nhưng tài khoản hết hiệu lực. Những tổ hợp này thường bộc lộ lỗi mà kiểm thử “người dùng có quyền thì được” không phát hiện.

## 9. Vận hành, kiểm toán và quản lý chính sách

Một quyết định từ chối đúng nhưng khó giải thích vẫn gây khó khăn khi hỗ trợ và điều tra. Vì vậy, hệ thống nên lưu **bản ghi audit có cấu trúc** gồm thời điểm, mã request/correlation ID, danh tính chủ thể hoặc mã định danh nội bộ, tenant, hành động, ID tài nguyên, phiên bản tập chính sách, kết quả cuối và ID các quy tắc liên quan. Không ghi dữ liệu nhạy cảm, token, nội dung tài liệu hoặc toàn bộ thuộc tính không cần thiết.

Cần quản lý chính sách theo quy trình có kiểm soát: người chịu trách nhiệm, lịch sử phiên bản, review khi thay đổi ưu tiên/ngoại lệ, kiểm thử hồi quy và cơ chế triển khai hoặc hoàn tác. Nếu nhiều dịch vụ cùng tham gia cấp quyền, phải làm rõ PDP nào là nguồn quyết định và cách đồng bộ phiên bản để tránh mỗi dịch vụ hiểu xung đột theo một cách.

Khi theo dõi production, chú ý tỷ lệ `evaluation_error`, thay đổi bất thường của số lần từ chối, số lần kích hoạt break-glass và những cặp quy tắc `Allow`/`Deny` thường xuyên xung đột. Những tín hiệu đó giúp phát hiện sai cấu hình, nguồn thuộc tính không ổn định và quyền đã cấp quá rộng.

## 10. Tổng kết và tự kiểm tra

Một hệ thống phân quyền có thể đồng thời có **nhiều cơ sở để cho phép** và **nhiều lý do phải từ chối**. Quyết định đúng phụ thuộc vào việc đánh giá đủ chính sách áp dụng, phân biệt `Deny` với `NotApplicable`, xử lý lỗi an toàn và kết hợp kết quả theo thuật toán đã công bố. Với mô hình deny-overrides trong bài: `Deny` thắng `Allow`; lỗi đánh giá dẫn đến từ chối; không có `Allow` cũng từ chối. Quyết định phải được thực thi ở server trên đúng tài nguyên và tenant, có dấu vết audit và bộ test cho các trường hợp chồng lấn.

**Câu hỏi tự kiểm tra:**

1. Một người có vai trò `editor` nhưng tài liệu đã bị khóa. Vì sao `Allow` từ RBAC không đủ để cho sửa tài liệu?
2. Với `NotApplicable` từ tất cả các chính sách, quyết định cuối cùng phải là gì trong thiết kế default deny?
3. Một ứng dụng dùng deny-overrides nhưng trả `Allow` ngay khi gặp chính sách cho phép đầu tiên. Sai lệch cụ thể nằm ở đâu?
4. Có thể biểu diễn truy cập khẩn cấp thế nào để không vô tình bỏ qua giới hạn tenant bắt buộc?
5. Bạn sẽ chọn những bộ dữ liệu kiểm thử nào để chứng minh API không mắc lỗi vượt tenant và lỗi đánh giá chính sách dẫn đến cấp quyền?
