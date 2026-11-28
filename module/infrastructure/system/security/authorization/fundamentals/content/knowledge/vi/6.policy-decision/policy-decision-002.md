# Deny decision: khi nào hệ thống phải từ chối cấp quyền?

Một người dùng đã đăng nhập thành công và có vai trò **Editor** trong tenant T-ALPHA. Người đó gọi API để sửa tài liệu D-201, nhưng tài liệu thuộc tenant T-BETA. Nếu hệ thống chỉ nhìn thấy permission **document:update** rồi cho phép sửa, nó đã bỏ qua ranh giới tenant. Quyết định đúng là **Deny** (từ chối), dù xác thực thành công và có một quy tắc khác cho phép chỉnh sửa.

**Deny decision** là kết quả của quá trình đánh giá chính sách authorization cho biết yêu cầu **không được phép thực hiện** trong phạm vi và ngữ cảnh đã xét. Quyết định này quan trọng trong việc kiểm soát hành động theo **subject – action – resource – context**, kết hợp RBAC/ABAC, quyền cấp đối tượng, cách ly tenant và thực thi chính sách ở server.

Bài thuộc chương **Policy decision** của module **SECURITY_AUTHORIZATION_FUNDAMENTALS**. Ta sẽ phân biệt **Deny do quy tắc cấm tường minh**, **Deny mặc định khi không có quyền cho phép**, tình huống **không có chính sách áp dụng**, và **lỗi không đánh giá được chính sách**. Sau đó, bài học minh họa cách gộp các quy tắc, chuyển kết quả thành phản hồi API, kiểm toán và kiểm thử quyết định từ chối.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích **Deny** trong authorization và phân biệt nó với thất bại **authentication**.
2. Phân biệt **explicit deny**, **default deny**, **NotApplicable** và **Indeterminate** trong mô hình quyết định nhiều trạng thái.
3. Giải thích vì sao **không có Permit hợp lệ thì không được thực thi hành động**, kể cả khi không tìm thấy quy tắc Deny tường minh.
4. Mô tả tác động của các chiến lược kết hợp chính sách như **deny-overrides**, **permit-overrides** và **first-applicable**.
5. Thiết kế quy tắc từ chối theo tenant, quyền cấp đối tượng, trạng thái tài nguyên và điều kiện ABAC.
6. Thực thi Deny tại server qua PEP/PDP, ngăn rò rỉ dữ liệu và chọn phản hồi HTTP phù hợp.
7. Kiểm thử xung đột chính sách, thiếu thuộc tính, thay đổi quyền, lỗi hệ thống và việc từ chối không gây tác dụng phụ.

## 2. Deny thuộc quyết định authorization, không phải authentication

Hãy tách hai câu hỏi:

- **Authentication (AuthN):** Ai đang gửi yêu cầu? Phiên, access token hoặc phương thức xác thực có hợp lệ không?
- **Authorization (AuthZ):** Chủ thể đã xác thực có được thực hiện **action** trên **resource** trong **context** hiện hành không?

Ví dụ, An dùng token hợp lệ để gọi **DELETE /api/documents/D-201**.

| Trường hợp | AuthN | AuthZ | Kết quả mong đợi |
|---|---|---|---|
| Token hết hạn | Không đạt | Chưa đủ danh tính để đánh giá quyền theo cách thông thường | Không thực thi; thường trả HTTP 401 |
| Token hợp lệ, không có quyền xóa | Đạt | Deny | Không xóa; thường trả HTTP 403 |
| Token hợp lệ, có quyền xóa nhưng D-201 thuộc tenant khác | Đạt | Deny theo phạm vi tenant | Không xóa; có thể trả 404 để che sự tồn tại của đối tượng |
| Token hợp lệ, có quyền và đúng tài liệu | Đạt | Permit nếu mọi điều kiện bắt buộc thỏa | Thực thi và trả kết quả theo API |

**Đăng nhập thành công không sinh ra một quyết định Permit.** Role hoặc permission là dữ liệu đầu vào của authorization; server vẫn phải xét hành động, tài nguyên cụ thể, tenant, owner, trạng thái và ngữ cảnh.

Deny cũng không đồng nghĩa với lỗi nghiệp vụ bất kỳ. Chẳng hạn, từ chối thanh toán vì số dư không đủ có thể là kiểm tra nghiệp vụ; trong khi từ chối do người gọi không được phép duyệt khoản thanh toán là authorization. Hai loại kiểm tra có thể cùng tồn tại và cần được sắp xếp để không lộ thông tin không được phép.

## 3. Bốn trạng thái hữu ích của quyết định policy

Một hàm kiểm tra quyền đơn giản thường trả **true/false**. Với hệ thống có nhiều chính sách, nhiều nguồn dữ liệu và nhiều điểm thực thi, mô hình sau giúp giải thích rõ hơn:

| Kết quả của một quy tắc hoặc PDP | Ý nghĩa | Cách xử lý ở điểm thực thi |
|---|---|---|
| **Permit** | Có chính sách áp dụng và cho phép yêu cầu theo các điều kiện đã xác định | Chỉ thực thi khi đây là **quyết định cuối cùng** được phép |
| **Deny** | Có chính sách áp dụng và từ chối yêu cầu | Chặn hành động |
| **NotApplicable** | Quy tắc đang xét không áp dụng cho yêu cầu này | Tiếp tục đánh giá hoặc kết hợp; không coi đây là Permit |
| **Indeterminate** | Không đánh giá được do thiếu dữ liệu, lỗi tra cứu, lỗi chính sách hoặc lỗi hệ thống | Không thực thi; xử lý theo chính sách lỗi và ghi nhận sự cố |

Đây là **mô hình minh họa** tương tự cách nhiều hệ thống policy biểu diễn kết quả; không phải mọi thư viện đều dùng đúng bốn tên hoặc cùng thuật toán kết hợp. Có hệ thống biểu diễn deny bằng boolean false, hệ thống khác phân biệt rõ lý do và khả năng quyết định.

**Điều quan trọng là phân biệt kết quả của một quy tắc với quyết định cuối cùng tại PEP.** Ví dụ:

- Quy tắc “chỉ người có role Reviewer mới duyệt hóa đơn” không áp dụng cho action **invoice:read** → **NotApplicable** đối với quy tắc duyệt.
- Quy tắc “cấm truy cập chéo tenant” phát hiện subject và resource khác tenant → **Deny** tường minh.
- Quy tắc “chủ sở hữu được đọc tài liệu” khớp owner và permission → **Permit**.
- Bộ máy policy không đọc được quan hệ chia sẻ do kho dữ liệu lỗi → **Indeterminate**, không tự suy đoán người gọi có quyền.

Nếu cuối cùng không có quy tắc nào cho phép, hệ thống nên **từ chối theo mặc định**.

### 3.1. Explicit Deny và Deny by default

**Explicit deny (từ chối tường minh)** xảy ra khi một quy tắc cấm được kích hoạt, ví dụ:

> Từ chối đọc mọi tài liệu thuộc tenant khác, dù subject có role Editor hoặc Admin ở tenant hiện tại.

**Default deny (từ chối mặc định)** xảy ra khi không tìm được một **Permit phù hợp** theo cơ chế kết hợp đã chọn, ví dụ:

> Người dùng không có permission document:export; không có quy tắc nào cấp quyền export, nên yêu cầu bị chặn.

Cả hai đều dẫn đến **không được thực thi**, nhưng lý do và cách cấu hình khác nhau.

| Tình huống | Explicit deny? | Có Permit hợp lệ sau khi gộp policy? | Quyết định thực thi |
|---|---|---|---|
| Subject bị vô hiệu hóa | Có | Dù một rule khác trả Permit, rule cấm có thể thắng | Từ chối |
| Chủ thể có quyền đọc đơn mình, đọc đúng đơn của mình | Không | Có | Cho phép |
| Subject không có bất kỳ permission đọc nào | Không nhất thiết | Không | Từ chối mặc định |
| Rule chỉ áp dụng cho action write, yêu cầu là read | Không | Chưa xác định; phải xét các rule khác | Không lấy NotApplicable làm Permit |
| Lỗi lấy thông tin tenant từ policy service | Chưa xác định | Không thể tin cậy kết quả | Không thực thi; báo lỗi phù hợp |

**Đừng biến mọi trường hợp NotApplicable ở cấp rule thành Deny tường minh trước khi gộp**, vì như vậy một rule không liên quan cũng có thể chặn tất cả Permit của các rule khác dưới thuật toán deny-overrides. Thay vào đó, phân biệt **không áp dụng tại rule** với **không được phép tại điểm thực thi cuối cùng**.

## 4. Deny trong luồng quyết định của hệ thống

Một API được bảo vệ thường có các thành phần:

- **PEP (Policy Enforcement Point):** Điểm thực thi, chặn hoặc cho phép hành động, thường là API handler, service, gateway hoặc lớp thao tác dữ liệu.
- **PDP (Policy Decision Point):** Thành phần tính quyết định quyền từ policy, subject, action, resource và context; có thể là hàm trong service hoặc policy engine.
- **Nguồn policy và thuộc tính:** Quyền/vai trò, membership tenant, owner, quan hệ chia sẻ, trạng thái resource và phiên bản chính sách.
- **Audit:** Ghi dấu vết quyết định, lý do và ngữ cảnh cần thiết để kiểm tra.

~~~mermaid
flowchart TD
    A["Client gọi API cần quyền"] --> B{"Authentication hợp lệ?"}
    B -- "Không" --> C["401 / thử thách xác thực phù hợp"]
    B -- "Có" --> D["Tạo principal từ dữ liệu tin cậy"]
    D --> E["Xác định action, resource, tenant, context"]
    E --> F["PDP đánh giá và gộp policy"]
    F --> G{"Kết quả cuối cùng?"}
    G -- "Permit" --> H["PEP cho thực thi hành động"]
    G -- "Deny" --> I["PEP chặn: thường 403, có thể 404"]
    G -- "NotApplicable" --> J["PEP từ chối mặc định"]
    G -- "Indeterminate" --> K["PEP chặn và trả lỗi có kiểm soát"]
    H --> L["Đọc/ghi trong đúng phạm vi, ghi audit"]
    I --> M["Ghi audit từ chối phù hợp"]
    J --> M
    K --> M
~~~

Mục tiêu của PEP là bảo đảm một điều kiện bất biến:

> **Chỉ thực thi khi quyết định authorization cuối cùng là Permit hợp lệ.**

Nếu xử lý quyền trả về Deny, NotApplicable hoặc Indeterminate, yêu cầu không được đi tới đoạn mã đọc dữ liệu nhạy cảm hoặc thực hiện thay đổi. Trong API nhiều tầng, mỗi ranh giới có thể yêu cầu một PEP riêng; kiểm tra ở frontend chỉ để hỗ trợ trải nghiệm, không thể thay kiểm tra tại server.

## 5. Quy tắc kết hợp quyết định: khi Allow và Deny xung đột

Giả sử hệ thống có ba quy tắc với tài liệu D-101:

1. **Rule A:** Editor được chỉnh sửa document trong tenant của mình.
2. **Rule B:** Document đã được duyệt (approved) không được chỉnh sửa.
3. **Rule C:** Admin của tenant có quyền quản lý document.

Một Editor đồng thời là Admin của tenant cố sửa tài liệu đã approved. Nếu Rule A và C trả Permit nhưng Rule B trả Deny, hệ thống phải dùng **chiến lược kết hợp được đặc tả rõ**.

| Chiến lược | Ý tưởng | Tác động thường thấy | Lưu ý |
|---|---|---|---|
| **Deny-overrides** | Một Deny áp dụng có ưu tiên cao hơn Permit | Rule cấm tài liệu approved chặn quyền Editor/Admin | Phù hợp ràng buộc bảo mật bắt buộc; cần xử lý Indeterminate cẩn thận |
| **Permit-overrides** | Một Permit áp dụng có ưu tiên cao hơn Deny | Một nhánh Permit có thể vượt một nhánh cấm | Chỉ dùng khi ngữ nghĩa và ngoại lệ được thiết kế có chủ ý |
| **First-applicable** | Lấy kết quả của quy tắc áp dụng đầu tiên theo thứ tự | Nếu rule Admin đứng trước rule cấm thì có thể Permit | Thứ tự cấu hình trở thành phần nhạy cảm của chính sách |
| **Only-one-applicable** | Chỉ chấp nhận khi có đúng một quy tắc áp dụng | Nhiều rule khớp có thể dẫn tới lỗi/xung đột | Giúp phát hiện policy chồng lấn nếu được thiết kế theo hướng này |

Tên và chi tiết thuật toán phụ thuộc policy engine. Không nên suy đoán mọi thư viện áp dụng deny-overrides mặc định. Cần đọc và kiểm thử quy tắc kết hợp thực tế.

### 5.1. Deny-overrides không thay thế thiết kế policy

Deny-overrides giúp bảo toàn các ranh giới bắt buộc như **tenant**, **account bị khóa**, **resource bị hạn chế**. Nhưng nếu viết một rule “Deny khi thiếu role Reviewer” và áp dụng nó cho mọi action, rule này có thể vô tình chặn cả hành động đọc do các rule khác cho phép.

Cách mô hình hóa tốt hơn là:

- Rule chỉ đánh giá **đúng target/action** và trả **NotApplicable** khi không thuộc phạm vi.
- Những điều kiện không bao giờ được vượt qua, như cấm cross-tenant, trả **Deny** tường minh khi kích hoạt.
- Các grant rule trả **Permit** khi đáp ứng quyền; nếu không khớp, thường trả **NotApplicable**.
- Ở cấp cuối, nếu không có Permit hợp lệ, PEP **deny by default**.

### 5.2. Kết quả lỗi trong chiến lược kết hợp

Một engine nghiêm ngặt có thể phân biệt nhiều dạng Indeterminate tùy việc kết quả đáng lẽ có thể là Permit hay Deny. Ví dụ trong bài này chọn quy tắc bảo thủ:

1. Nếu có **explicit Deny** chắc chắn hợp lệ, quyết định Deny.
2. Nếu chưa có Deny nhưng có **Indeterminate**, không thể tin Permit khác là đủ an toàn → không thực thi.
3. Nếu không có lỗi hay Deny và có **Permit**, cho phép.
4. Nếu tất cả đều **NotApplicable**, từ chối mặc định.

Đây là **một lựa chọn thiết kế minh họa**, không phải triển khai đầy đủ mọi thuật toán chuẩn. Quy tắc quan trọng là **không nâng một lỗi đánh giá quyền thành quyền truy cập**.

## 6. Deny từ RBAC, ABAC, quyền cấp đối tượng và tenant

Deny có thể phát sinh từ nhiều nguồn khác nhau:

| Nguồn điều kiện | Ví dụ | Ý nghĩa |
|---|---|---|
| **RBAC** | User thiếu permission document:delete | Không có grant; từ chối mặc định nếu không có quyền khác |
| **Account/workload state** | Principal bị disabled/suspended | Explicit Deny theo điều kiện an toàn |
| **ABAC** | Tài liệu đã approved, action là edit | Explicit Deny do trạng thái resource |
| **Object-level authorization** | User chỉ được đọc document do mình sở hữu, nhưng document thuộc người khác | Không có Permit; có thể là Deny từ rule quyền sở hữu |
| **Tenant scope** | Principal T-ALPHA yêu cầu resource T-BETA | Explicit Deny và che phạm vi tenant theo chính sách |
| **Quan hệ** | Người dùng đã bị gỡ khỏi dự án hoặc nhóm được chia sẻ | Mất quan hệ grant; từ chối |
| **Ngữ cảnh bảo mật** | Thao tác nhạy cảm thiếu bước xác thực bổ sung theo policy | Từ chối cho đến khi đáp ứng điều kiện |
| **Tách biệt nhiệm vụ** | Người tạo đề nghị không được tự duyệt đề nghị của mình | Explicit Deny dù người đó có role Approver |

**Ví dụ hai điều kiện độc lập:** Admin T-ALPHA có permission **invoice:read:tenant** trong T-ALPHA nhưng cố đọc I-900 của T-BETA. Việc có permission là một tín hiệu Permit theo chức năng; ranh giới tenant vẫn phải Deny. Chỉ danh tính với quyền toàn hệ thống được cấp tường minh theo chính sách riêng mới có thể được xét cho trường hợp liên tenant.

**Ví dụ kết hợp ABAC:** An được sửa tài liệu do mình sở hữu, nhưng tài liệu ở trạng thái **approved**. Rule grant theo owner không vượt được rule Deny theo trạng thái nếu chính sách yêu cầu khóa sửa sau duyệt.

**Ví dụ SoD (separation of duties):** Người tạo hóa đơn có role Approver nhưng bị cấm duyệt chính hóa đơn của mình. Đây là rule Deny cụ thể trên quan hệ giữa principal và resource, ngăn lạm dụng quyền do xung đột lợi ích.

## 7. Thiết kế Deny rõ ràng: điều kiện, phạm vi, lý do

Một rule Deny tốt cần mô tả ít nhất:

- **Target:** Áp dụng cho loại resource/action nào? Ví dụ document:update, invoice:approve.
- **Điều kiện:** Dữ liệu nào kích hoạt Deny? Ví dụ khác tenant, trạng thái approved, owner trùng người duyệt.
- **Nguồn thuộc tính:** TenantId, role, trạng thái, owner và quan hệ được lấy từ đâu? Có đáng tin không?
- **Ưu tiên:** Deny có vượt các Permit khác hay không?
- **Mã lý do ổn định:** Ví dụ TENANT_MISMATCH, SUBJECT_DISABLED, DOCUMENT_LOCKED, SEGREGATION_OF_DUTIES.
- **Thông tin phản hồi:** Có thể công khai lý do cho caller không, hay chỉ ghi vào audit nội bộ?
- **Chủ sở hữu và phiên bản policy:** Ai phê duyệt thay đổi, test nào bảo vệ và cách rollback khi cần?

Không nên viết policy quá rộng như “Deny nếu không phải Admin” rồi áp dụng cho cả tác vụ đọc của người dùng thông thường. Rule cần đúng phạm vi action và resource; những yêu cầu không thuộc phạm vi nên trả NotApplicable ở cấp rule.

### 7.1. Deny trên tài nguyên con và quyền kế thừa

Nếu project cho phép thành viên đọc phần lớn tài liệu nhưng document D-SECRET có chính sách hạn chế, cần quy định **rule trên tài liệu có được chặn quyền thừa kế từ project không**.

~~~mermaid
flowchart TD
    T["Tenant T-ALPHA"] --> P["Project P-10: thành viên có quyền read"]
    P --> D1["Document D-101: internal"]
    P --> D2["Document D-SECRET: restricted"]
    D1 --> A["Permit nếu policy và membership thỏa"]
    D2 --> B["Deny nếu thiếu clearance phù hợp"]
~~~

Một grant ở cấp cha không mặc nhiên cho phép bỏ qua các Deny ở cấp con. Policy phải xác định cách kết hợp, đặc biệt với tài liệu mật, dữ liệu cá nhân hoặc workflow đã khóa.

## 8. Ví dụ TypeScript: explicit Deny, NotApplicable và default Deny

Ví dụ sau mô tả một API chỉ đọc tài liệu. Dữ liệu principal được tạo bởi middleware xác thực, còn tài liệu được lấy từ kho dữ liệu đáng tin cậy.

**Chính sách giả định:**

- Principal phải đang hoạt động; tài liệu phải cùng tenant và chưa bị khóa bởi chính sách truy cập.
- Với tài liệu **restricted**, cần có permission bổ sung **document:read:restricted**.
- Có thể Permit khi principal có **document:read:tenant**, hoặc có **document:read:own** và là owner.
- Không có Permit thì PEP từ chối mặc định.
- Nếu không đánh giá được policy, PEP không trả dữ liệu.

~~~ts
type Effect = "Permit" | "Deny" | "NotApplicable" | "Indeterminate";

type Decision = {
  effect: Effect;
  reason: string; // Mã lý do để audit, không nhất thiết trả về client
};

type Principal = {
  userId: string;
  activeTenantId: string; // Đã được server xác minh membership
  enabled: boolean;
  permissions: ReadonlySet<string>;
};

type Document = {
  id: string;
  tenantId: string;
  ownerId: string;
  title: string;
  visibility: "internal" | "restricted";
  blocked: boolean;
};

const result = (effect: Effect, reason: string): Decision => ({
  effect,
  reason,
});

function denyIfDisabled(s: Principal): Decision {
  return s.enabled
    ? result("NotApplicable", "SUBJECT_ACTIVE")
    : result("Deny", "SUBJECT_DISABLED");
}

function denyIfWrongTenant(s: Principal, d: Document): Decision {
  return s.activeTenantId === d.tenantId
    ? result("NotApplicable", "TENANT_MATCH")
    : result("Deny", "TENANT_MISMATCH");
}

function denyIfBlocked(d: Document): Decision {
  return d.blocked
    ? result("Deny", "DOCUMENT_BLOCKED")
    : result("NotApplicable", "DOCUMENT_NOT_BLOCKED");
}

function denyIfRestrictedWithoutPermission(
  s: Principal,
  d: Document
): Decision {
  if (
    d.visibility === "restricted" &&
    !s.permissions.has("document:read:restricted")
  ) {
    return result("Deny", "RESTRICTED_CLEARANCE_REQUIRED");
  }
  return result("NotApplicable", "NO_RESTRICTION_VIOLATION");
}

function permitTenantRead(s: Principal): Decision {
  return s.permissions.has("document:read:tenant")
    ? result("Permit", "TENANT_READ_GRANTED")
    : result("NotApplicable", "NO_TENANT_READ_GRANT");
}

function permitOwnerRead(s: Principal, d: Document): Decision {
  if (
    s.permissions.has("document:read:own") &&
    s.userId === d.ownerId
  ) {
    return result("Permit", "OWNER_READ_GRANTED");
  }
  return result("NotApplicable", "NO_OWNER_READ_GRANT");
}

function combineDenyOverrides(decisions: Decision[]): Decision {
  // Explicit Deny áp dụng sẽ thắng mọi Permit.
  const denied = decisions.find((d) => d.effect === "Deny");
  if (denied) return denied;

  // Không cho lỗi kiểm tra quyền trở thành Permit.
  const unknown = decisions.find((d) => d.effect === "Indeterminate");
  if (unknown) return unknown;

  const permitted = decisions.find((d) => d.effect === "Permit");
  if (permitted) return permitted;

  // Không có rule nào cấp quyền: Deny by default tại PEP.
  return result("NotApplicable", "NO_APPLICABLE_GRANT");
}

function decideDocumentRead(s: Principal, d: Document): Decision {
  try {
    return combineDenyOverrides([
      denyIfDisabled(s),
      denyIfWrongTenant(s, d),
      denyIfBlocked(d),
      denyIfRestrictedWithoutPermission(s, d),
      permitTenantRead(s),
      permitOwnerRead(s, d),
    ]);
  } catch {
    // Không tiết lộ lỗi nội bộ cho người gọi.
    return result("Indeterminate", "POLICY_EVALUATION_ERROR");
  }
}

app.get("/api/documents/:id", requireAuthentication, async (req, res) => {
  const subject = req.principal as Principal;

  // Ràng buộc tenant ngay từ truy vấn bằng principal đã xác minh.
  const doc = await documents.findByIdAndTenant(
    req.params.id,
    subject.activeTenantId
  );
  if (!doc) return res.sendStatus(404);

  const decision = decideDocumentRead(subject, doc);
  auditDecision({
    actorId: subject.userId,
    action: "document:read",
    documentId: doc.id,
    tenantId: doc.tenantId,
    effect: decision.effect,
    reason: decision.reason,
  });

  if (decision.effect === "Indeterminate") {
    // Chặn truy cập nhưng phân biệt lỗi hạ tầng để vận hành.
    return res.status(503).json({ code: "ACCESS_CHECK_UNAVAILABLE" });
  }

  if (decision.effect !== "Permit") {
    return res.status(403).json({ code: "ACCESS_DENIED" });
  }

  // Chỉ tiết lộ dữ liệu và trường được phép.
  return res.json({ id: doc.id, title: doc.title });
});
~~~

**Phạm vi đoạn mã:** Đây là minh họa về quyết định Deny, không phải middleware xác thực hay hệ thống xử lý lỗi/ghi audit hoàn chỉnh. Khi triển khai thật, cần xác thực nguồn và tính toàn vẹn của principal, kiểm tra membership tenant, giới hạn quyền trên response, bảo vệ audit và định nghĩa rõ chính sách lỗi khi database/policy service không sẵn sàng.

### 8.1. Cùng một Permit vẫn có thể bị Deny

Giả sử An có permission **document:read:tenant** và tài liệu D-101 thuộc tenant của An:

| Thuộc tính | Rule cấp quyền | Rule cấm | Quyết định |
|---|---|---|---|
| Document internal, An active | TENANT_READ_GRANTED (Permit) | Không có | Permit |
| Document restricted, An thiếu clearance | TENANT_READ_GRANTED (Permit) | RESTRICTED_CLEARANCE_REQUIRED (Deny) | Deny |
| An bị disabled | TENANT_READ_GRANTED (Permit) | SUBJECT_DISABLED (Deny) | Deny |
| Document blocked | TENANT_READ_GRANTED (Permit) | DOCUMENT_BLOCKED (Deny) | Deny |
| Document khác tenant | TENANT_READ_GRANTED (Permit) | TENANT_MISMATCH (Deny) | Deny |

Ví dụ API đã giới hạn truy vấn theo tenant nên trường hợp khác tenant thường dừng ở **404** trước khi gọi PDP. Hàm **decideDocumentRead** vẫn giữ kiểm tra tenant để không vô tình bỏ qua chính sách nếu được gọi từ một đường truy cập khác.

### 8.2. Đừng hiểu NotApplicable của rule là cấp quyền

Nếu An không có cả **document:read:tenant** lẫn **document:read:own**, hai rule grant trả NotApplicable. Không có explicit Deny nào khác cũng không giúp An được đọc: hàm gộp trả **NotApplicable / NO_APPLICABLE_GRANT**, PEP thấy kết quả khác Permit và từ chối.

Có thể chuyển trạng thái này thành **Deny** cuối cùng trong PDP, nhưng cần giữ được lý do **no matching grant** để audit và phân tích policy.

### 8.3. Kiểm tra từng action và mỗi đường truy cập

Policy **document:read** không tự cấp **document:update**, **document:delete** hay **document:export**. Các API sửa, xóa, chia sẻ, export và bulk action cần policy tương ứng cho action của chúng, kể cả khi user đã vượt qua kiểm tra đọc.

Nếu document có thể được truy cập qua REST, GraphQL, tác vụ nền hoặc kho lưu trữ trực tiếp, các điểm truy cập đó phải được kiểm soát thống nhất. PEP ở frontend hoặc ở API danh sách không đủ để bảo vệ endpoint chi tiết.

## 9. HTTP 401, 403, 404 và lỗi không xác định quyền

Kết quả của PDP và mã HTTP **không phải ánh xạ một-một bắt buộc**. API còn có chính sách xác thực, chống lộ thông tin và xử lý lỗi.

| Tình huống | Quyết định bảo mật | Phản hồi API thường gặp |
|---|---|---|
| Không có hoặc token xác thực không hợp lệ với API cần danh tính | Chưa xác thực được | **401 Unauthorized** |
| Đã xác thực nhưng thiếu quyền, bị khóa hoặc policy Deny | Chặn thực thi | **403 Forbidden** |
| Resource không tồn tại hoặc nằm ngoài tenant/phạm vi được tiết lộ | Không trả thông tin resource | **404 Not Found** |
| Không có chính sách cấp quyền (default deny) | Chặn thực thi | Thường **403**, có thể **404** theo policy che tồn tại |
| PDP hoặc dữ liệu policy lỗi, không thể xác định quyền | Chặn thực thi; ghi sự cố | Có thể **503 Service Unavailable** hoặc **500**, tùy nguyên nhân và hợp đồng API |

Lưu ý:

- Tên mã **401 Unauthorized** dễ gây hiểu nhầm: mã này dùng khi cần xác thực hoặc thông tin xác thực không hợp lệ; phản hồi 401 theo chuẩn HTTP phải kèm thử thách xác thực thích hợp trong **WWW-Authenticate**.
- **403** diễn đạt từ chối yêu cầu; client có thể đã đăng nhập đúng nhưng thiếu quyền.
- Dùng **404** thay **403** cho resource riêng tư có thể hạn chế dò sự tồn tại của tài nguyên, miễn là hành vi phản hồi nhất quán; không để nội dung lỗi, thời gian xử lý hoặc metadata tiết lộ ID.
- **Indeterminate** do lỗi hạ tầng không nên bị âm thầm đổi thành Permit. Trả 503 trong khi vẫn chặn truy cập giúp client phân biệt lỗi tạm thời với quyền bị từ chối, nếu hợp đồng API cho phép.
- Một API có thể dùng phản hồi nghiệp vụ khác cho các trường hợp khác ngoài phạm vi authorization; điều bất biến vẫn là **không trả dữ liệu hoặc thay đổi tài nguyên khi chưa có Permit hợp lệ**.

Không đưa nguyên nhân nội bộ như “tài liệu D-201 thuộc T-BETA của khách hàng X” vào response của user T-ALPHA. Có thể ghi mã lý do chi tiết trong audit được bảo vệ, nhưng trả thông điệp chung ra ngoài.

## 10. Deny khi thiếu thuộc tính hoặc hệ thống policy gặp lỗi

Một lỗi nguy hiểm là “để ứng dụng tiếp tục hoạt động” bằng cách bỏ qua kiểm tra quyền khi policy service timeout. Cách đó biến sự cố availability thành lỗ hổng truy cập.

Một số trường hợp:

| Dữ kiện/lỗi | Quyết định an toàn | Điểm cần làm rõ |
|---|---|---|
| Không tải được role/membership mới nhất | Không cho phép nếu thiếu cơ sở quyền | Có cơ chế dự phòng được thiết kế hay không? |
| Không biết tenantId của resource | Không giả định same-tenant | Kiểm tra nguồn dữ liệu và báo lỗi phù hợp |
| Quan hệ share bị lỗi truy vấn | Không coi như “được chia sẻ” | Có thể dùng cache quyền còn hợp lệ theo chính sách rất rõ |
| PDP timeout | Chặn hành động cần policy | Log/metric để vận hành, phản hồi lỗi có kiểm soát |
| Policy cấu hình sai, parse lỗi | Chặn theo fail closed | Cần test/lint, kiểm duyệt và rollback chính sách |
| Resource chuyển trạng thái trong lúc xử lý | Đánh giá điều kiện tại thời điểm áp dụng | Sử dụng transaction/cập nhật có điều kiện khi ghi |

**Fail closed** nghĩa là khi không chắc chắn có quyền, hệ thống **không thực hiện hành động được bảo vệ**. Điều này không đồng nghĩa mọi sự cố phải trả HTTP 403. Cần phân biệt một Deny có chủ đích với lỗi policy để phát hiện sự cố vận hành và hỗ trợ retry đúng cách.

### 10.1. Quyền cũ trong cache

Cache quyết định Permit có thể trở nên không còn hợp lệ khi:

- Người dùng bị thu hồi quyền hoặc rời tenant.
- Chủ sở hữu tài liệu được chuyển cho người khác.
- Tài liệu chuyển sang trạng thái restricted/approved.
- Chính sách Deny mới có hiệu lực.
- Access token vẫn còn hiệu lực dù grant liên quan đã bị thu hồi.

Nếu cache kết quả AuthZ, khóa cache phải xét đủ **principal, action, resource, tenant/context, phiên bản hoặc TTL phù hợp**, đồng thời có chiến lược vô hiệu hóa. Một cached Permit không thể được tin nếu các điều kiện làm nên Permit đã thay đổi ngoài giới hạn rủi ro được chấp nhận.

Không cache quyết định dựa trên **URL đơn thuần** và dùng cho nhiều user/tenant. Deny cache cũng cần TTL và cơ chế cập nhật để tránh từ chối sai kéo dài khi người dùng vừa được cấp quyền.

### 10.2. TOCTOU: quyền tại thời điểm kiểm tra và thực thi

Một API kiểm tra “An là owner, tài liệu draft” rồi đợi xử lý lâu trước khi update. Trong thời gian đó, tài liệu có thể được chuyển owner hoặc approved. Quyết định Permit ban đầu không còn mô tả trạng thái tại thời điểm ghi.

Với hành động thay đổi dữ liệu, nên ràng buộc điều kiện quan trọng trong **transaction** hoặc câu lệnh ghi có điều kiện. Ví dụ:

~~~sql
-- Đã kiểm tra quyền chức năng document:update ở tầng ứng dụng.
-- Câu lệnh còn khóa các điều kiện object/tenant/status khi ghi.
UPDATE documents
SET title = :new_title,
    version = version + 1
WHERE id = :document_id
  AND tenant_id = :authorized_tenant_id
  AND owner_id = :principal_user_id
  AND status = 'draft'
  AND version = :expected_version;
~~~

Nếu số hàng cập nhật bằng 0, không thông báo thành công; phải xử lý là điều kiện không còn thỏa, xung đột phiên bản hoặc không tìm thấy tài nguyên theo chính sách phản hồi. Nếu có grant cho Editor sửa tài liệu không phải owner, cần thiết kế một đường quyền tương ứng và giữ các điều kiện Deny bắt buộc.

## 11. Deny phải được áp dụng ở mọi điểm thực thi

Một rule Deny trong service không giúp ích nếu có đường đi vòng qua service đó. Những ví dụ cần xem xét:

- API detail đã chặn user khác owner, nhưng API list/search trả toàn bộ tài liệu.
- REST endpoint chặn xóa, nhưng GraphQL mutation khác thực hiện xóa mà không kiểm tra quyền.
- Backend chặn xuất CSV, nhưng worker dùng credential DB quá rộng và xuất trực tiếp từ một job không được xác minh.
- Giao diện ẩn nút duyệt nhưng HTTP request trực tiếp vẫn duyệt được hóa đơn.
- Tenant filter chỉ có trong một truy vấn; endpoint COUNT, export hoặc cache dùng dữ liệu đa tenant.

Các đường truy cập đọc/ghi phải có PEP hoặc kiểm soát tương đương và cùng ngữ nghĩa Deny. Với **collection**, cần lọc phần tử theo quyền trước khi trả dữ liệu, tính số lượng, phân trang, tạo facet, xuất file hoặc thực hiện bulk action.

**Quyền của workload** cũng phải được kiểm tra. Một service account có token hợp lệ không tự được phép xử lý mọi job hoặc mọi tenant. Các tác vụ chạy thay người dùng cần xác minh cả danh tính workload lẫn phạm vi job/ủy quyền đã được server kiểm soát.

## 12. Phản hồi Deny, audit và quyền riêng tư

Một hệ thống có thể cần giải thích quyết định Deny cho đội vận hành mà vẫn tránh tiết lộ thông tin cho caller.

**Thông tin audit nội bộ thường hữu ích:**

| Trường | Ví dụ | Mục đích |
|---|---|---|
| actorType, principalId | user, U-17 | Ai thực hiện yêu cầu |
| action | document:update | Hành động bị kiểm soát |
| resourceType, resourceId | Document, D-201 | Tài nguyên mục tiêu |
| tenantId | T-ALPHA | Phạm vi tenant đã xác minh |
| decision | Deny | Kết quả cuối |
| reasonCode | TENANT_MISMATCH | Giải thích quyết định nội bộ |
| policyId, policyVersion | doc-policy, v9 | Truy vết phiên bản chính sách |
| requestId, timestamp | req-4e7, thời điểm hệ thống | Liên kết truy vết và điều tra |

Ví dụ audit:

~~~json
{
  "actorType": "user",
  "principalId": "U-17",
  "action": "document:update",
  "resourceType": "Document",
  "resourceId": "D-201",
  "tenantId": "T-ALPHA",
  "decision": "Deny",
  "reasonCode": "TENANT_MISMATCH",
  "policyId": "document-policy",
  "policyVersion": "v9",
  "requestId": "req-4e7"
}
~~~

Ví dụ response cho caller:

~~~json
{
  "code": "ACCESS_DENIED",
  "message": "Bạn không có quyền thực hiện thao tác này."
}
~~~

Đối với các trường hợp phải che sự tồn tại tài nguyên, không nên vô tình cung cấp resourceId/tenant khác trong phần lý do công khai. Audit có thể lưu tham chiếu cần thiết nhưng phải giới hạn quyền truy cập, thời gian lưu trữ và nội dung. **Không ghi mật khẩu, access token, client secret, private key hoặc dữ liệu nhạy cảm không cần thiết** vào log.

### 12.1. Audit Deny không phải là biện pháp kiểm soát thay thế

Log “Deny” được ghi thành công nhưng server vẫn thực thi câu lệnh UPDATE thì hệ thống vẫn có lỗ hổng nghiêm trọng. Kiểm thử phải quan sát cả **decision, response, dữ liệu đã trả và tác dụng phụ thực tế**.

Trong hệ thống phân tán, audit có thể được gửi bất đồng bộ; cần cân nhắc độ tin cậy và bảo vệ sự kiện. Nếu một hoạt động bắt buộc phải có audit theo chính sách, hãy mô tả và triển khai rõ hành vi khi audit không sẵn sàng.

### 12.2. Theo dõi Deny bất thường

Metric Deny theo policy/action/tenant có thể chỉ ra:

- Thử dò ID hoặc truy cập hàng loạt tài nguyên khác owner.
- Client đang dùng role/permission lỗi thời.
- Thay đổi policy gây từ chối nhầm trên diện rộng.
- Service bị lỗi lấy membership tenant.
- Sự cố policy engine dẫn đến tăng Indeterminate.

Tuy nhiên, số Deny tăng không tự chứng minh có tấn công. Cần đối chiếu với thay đổi sản phẩm, chính sách, hoạt động người dùng và lỗi hệ thống.

## 13. Quản lý vòng đời của chính sách Deny

Rule Deny thường nhạy cảm vì có thể chặn nghiệp vụ hợp pháp hoặc, nếu bị bỏ sót, mở đường truy cập trái phép. Một quy trình thay đổi hợp lý gồm:

1. **Viết mục tiêu bảo vệ:** Tài nguyên, hành động, tenant và điều kiện nào cần bị chặn? Có ngoại lệ hợp lệ nào?
2. **Định nghĩa target/action rõ ràng:** Tránh rule bắt nhầm các API không liên quan.
3. **Chọn chiến lược kết hợp:** Thể hiện rõ rule Deny có ưu tiên trước grant nào, và hành vi khi NotApplicable/Indeterminate.
4. **Kiểm tra tác động:** Phân tích các role và đường truy cập đang dùng; lập bảng Permit/Deny trước/sau.
5. **Viết kiểm thử:** Bao gồm user hợp lệ, user vượt quyền, cùng tenant/khác tenant, trạng thái resource, xung đột policy và lỗi hệ thống.
6. **Triển khai có phiên bản:** Ghi policyId, version, người phê duyệt, thời điểm áp dụng và khả năng quay lại phiên bản an toàn.
7. **Theo dõi:** Xem tỷ lệ Deny, Indeterminate, phản hồi API và các hoạt động bị chặn để phát hiện sai lệch.

Tính “deny by default” nên được giữ trong quá trình chuyển phiên bản policy. Một policy mới thiếu rule cấp quyền không được biến thành “Permit all” để tránh gián đoạn.

Với tính năng **dry-run/shadow evaluation**, có thể tính thử quyết định của policy mới và so với policy hiện hành, nhưng **không để kết quả thử nghiệm tự cấp quyền**. Các trường hợp dự kiến thay đổi Permit → Deny hoặc Deny → Permit cần được người có trách nhiệm xem xét.

## 14. Những lỗi thiết kế Deny thường gặp

### Lỗi 1: Coi không có Deny nghĩa là Permit

~~~ts
// SAI: Không gặp rule cấm thì cho phép,
// dù không có rule nào cấp quyền hành động.
if (!matchesAnyDenyPolicy(request)) {
  return performSensitiveAction();
}
~~~

Cần yêu cầu một Permit hợp lệ sau khi đã đánh giá các chính sách liên quan, hoặc một policy rõ ràng cho phép hành động. Mặc định không đủ điều kiện thì từ chối.

### Lỗi 2: Cho Permit của role Admin vượt mọi ranh giới

~~~ts
// SAI: Role "admin" được áp dụng toàn hệ thống một cách vô điều kiện.
if (subject.role === "admin") return "Permit";
if (subject.tenantId !== resource.tenantId) return "Deny";
~~~

Đặc quyền admin thường có phạm vi **dự án/tenant**. Rule cấm truy cập chéo tenant và các điều kiện bắt buộc phải được bảo vệ bằng thứ tự hoặc cơ chế kết hợp rõ ràng.

### Lỗi 3: Bỏ qua lỗi policy service

~~~ts
// SAI: Fail open khi dịch vụ phân quyền không sẵn sàng.
try {
  return await policyService.check(subject, action, resource);
} catch {
  return true;
}
~~~

Khi không xác định được quyền, không thực thi hành động nhạy cảm. Chọn cách trả lỗi cho client và ghi log phù hợp để tránh làm hệ thống trông như user bị mất quyền lâu dài.

### Lỗi 4: Dựa vào role hoặc tenantId do client gửi

Client tự gửi **X-Role: admin**, **X-Tenant-ID: T-BETA** hoặc sửa **ownerId** trong payload. Những giá trị này không phải bằng chứng cấp quyền. Principal, membership, owner và trạng thái resource phải được xác minh từ nguồn tin cậy trước khi đánh giá policy.

### Lỗi 5: Deny trong UI nhưng không có ở server

Ẩn nút “Delete” có thể giúp giao diện rõ ràng, nhưng người dùng vẫn gửi request trực tiếp tới API. PEP cần ở nơi thực sự đọc hoặc thay đổi dữ liệu; client chỉ dùng kết quả quyền để điều chỉnh trải nghiệm.

### Lỗi 6: Thêm rule Deny không có target

Một quy tắc dành cho **invoice:approve** vô tình áp dụng với **invoice:read** hoặc toàn bộ resource vì thiếu target. Kết quả là nhiều hành động hợp lệ bị chặn. Phải phân biệt NotApplicable đúng nghĩa và Deny tường minh.

### Lỗi 7: Rò rỉ dữ liệu qua thông báo từ chối

Response “Bạn không thể đọc đơn 812 vì đơn thuộc khách hàng XYZ” có thể tiết lộ thông tin của đối tượng mà caller chưa được phép biết. Dùng phản hồi thống nhất, hạn chế chi tiết công khai và ghi thông tin cần thiết trong audit được bảo vệ.

### Lỗi 8: Quyết định Deny đúng nhưng tác dụng phụ vẫn xảy ra

API xóa tài liệu trước rồi mới kiểm tra quyền, hoặc kiểm tra xong nhưng vẫn enqueue job xuất dữ liệu trái phép. Kiểm tra phải diễn ra trước tác động và khi cần, được bảo vệ bằng transaction/điều kiện trạng thái hiện thời.

## 15. Ma trận kiểm thử Deny decision

Giả sử hệ thống có tài liệu D-101 (owner U-17, tenant T-ALPHA, internal), D-102 (owner U-29, T-ALPHA, restricted), D-201 (tenant T-BETA). Quyền của An/U-17 gồm **document:read:own**; quản trị viên T-ALPHA có **document:read:tenant**, nhưng không có quyền global. Một số ca thử cho phép điều chỉnh permission để kiểm tra tương tác policy.

| # | Tình huống | Kết quả kỳ vọng |
|---|---|---|
| 1 | Không có token gọi API yêu cầu xác thực | Không thực thi, thường trả 401 |
| 2 | Token hết hạn hoặc không hợp lệ | Không tạo principal tin cậy, không thực thi |
| 3 | An đọc D-101 mình sở hữu, internal | Permit |
| 4 | An đọc D-102 của U-29, không có quyền read:tenant/share | Default Deny do không có grant |
| 5 | User có role Editor nhưng không có permission read | Default Deny |
| 6 | Admin T-ALPHA đọc D-101 internal | Permit nếu policy cấp read:tenant |
| 7 | Admin T-ALPHA cố đọc D-201 thuộc T-BETA | Deny; có thể phản hồi 404 để che tồn tại |
| 8 | Admin T-ALPHA đọc D-102 restricted nhưng thiếu clearance | Explicit Deny thắng Permit từ read:tenant |
| 9 | Admin T-ALPHA có thêm quyền read:restricted | Permit nếu các điều kiện khác thỏa |
| 10 | Principal bị disabled nhưng vẫn còn role và permission | Explicit Deny |
| 11 | Document bị blocked, subject là owner | Explicit Deny thắng Permit theo ownership |
| 12 | Rule không liên quan action read | NotApplicable ở rule; không tự chặn Permit khác |
| 13 | Không rule nào áp dụng và không Permit | Deny by default ở PEP |
| 14 | Một rule Permit và một rule Deny cùng áp dụng | Deny theo thuật toán deny-overrides đã chọn |
| 15 | Nhiều rule Permit, không Deny hay lỗi | Permit theo cơ chế kết hợp đã đặc tả |
| 16 | Lỗi lấy thuộc tính cần thiết để quyết định quyền | Indeterminate, không thực thi |
| 17 | PDP timeout khi kiểm tra request nhạy cảm | Fail closed; phản hồi lỗi có kiểm soát |
| 18 | User mất quyền sau khi cache Permit được tạo | Cache không được tiếp tục cho phép ngoài hợp đồng hiệu lực đã thiết kế |
| 19 | Resource đổi trạng thái sau kiểm tra nhưng trước UPDATE | Ghi có điều kiện/transaction ngăn cập nhật trái phép |
| 20 | Client tự đặt tenantId/ownerId/role trong header hoặc body | Không ảnh hưởng principal/thuộc tính tin cậy |
| 21 | API detail Deny nhưng endpoint list/search trả resource | Test phải phát hiện rò rỉ qua collection |
| 22 | API export/bulk chứa một resource trái phép | Không xuất/thay đổi resource trái phép |
| 23 | GraphQL hoặc worker bỏ qua hàm kiểm tra quyền | Phát hiện và chặn ở ranh giới tương ứng |
| 24 | API trả Deny nhưng DB đã ghi thay đổi | Test thất bại; không được có tác dụng phụ |
| 25 | Deny trên resource thuộc tenant khác | Response không tiết lộ owner/tenant/nội dung ngoài phạm vi |
| 26 | Thay đổi phiên bản policy Deny | Test hồi quy xác nhận những case Permit/Deny kỳ vọng |
| 27 | Policy rule bị parse lỗi khi deploy | Không tạo lỗ hổng fail open; báo lỗi vận hành |
| 28 | Log audit sau một Deny | Có actor, action, resource, tenant, reason, policyVersion phù hợp, không lộ token |

Các ca thử nên kiểm tra ít nhất **kết quả PDP, mã HTTP, nội dung response, sự thay đổi trong DB, file/export/job phát sinh và audit**. Chỉ so sánh mã HTTP sẽ bỏ sót lỗi “Deny nhưng vẫn thực thi”.

### 15.1. Mẫu test theo quyết định

~~~text
principal             action           resource    condition                expected
U-17                  document:read    D-101       owner, same tenant       Permit
U-17                  document:read    D-102       not owner, no grant      Deny (default)
admin-T-ALPHA         document:read    D-201       cross tenant            Deny
admin-T-ALPHA         document:read    D-102       restricted, no clear.   Deny (explicit)
disabled-admin        document:read    D-101       disabled                 Deny (explicit)
U-17                  document:delete  D-101       read permission only     Deny
unknown-policy-data   document:read    D-101       attribute lookup fails   Indeterminate -> block
~~~

Khi kiểm thử hàm rule, kỳ vọng có thể là **NotApplicable**. Khi kiểm thử API tích hợp, kỳ vọng bên ngoài thường là **không truy cập được** sau khi PEP gộp quyết định; không nên trộn lẫn hai tầng trong assertion.

## 16. Bài tập tình huống

Một sản phẩm nhiều tenant định nghĩa các rule:

- **R1:** Cho phép user có role Manager đọc mọi hóa đơn trong tenant được chọn.
- **R2:** Từ chối đọc hóa đơn nếu invoice.tenantId khác tenant đã được xác minh của principal.
- **R3:** Từ chối đọc hóa đơn mật khi subject không có clearance.
- **R4:** Cho phép chủ hóa đơn đọc hóa đơn của mình.

Hệ thống đang áp dụng **first-applicable** với thứ tự R1 → R2 → R3 → R4. Một user Manager T-ALPHA gọi đọc hóa đơn mật ở T-BETA; R1 trả Permit ngay và không đánh giá R2/R3.

**Câu hỏi:**

1. Tại sao quyết định Permit này không phù hợp với mục tiêu cách ly tenant?
2. Chỉ thay thứ tự R2/R3 đứng trước R1 đã đủ bảo đảm cho mọi policy tương lai chưa?
3. Deny-overrides có tác dụng gì trong tình huống này, và còn yêu cầu gì khác?
4. Nếu rule R2 không đọc được tenantId của hóa đơn, hệ thống nên xử lý ra sao?
5. Nên trả thông tin gì cho client và lưu thông tin gì trong audit?

**Gợi ý đáp án:**

1. R1 cấp quyền theo role mà bỏ qua phạm vi tenant và điều kiện mật; quyết định cuối cùng cho phép đọc resource ngoài phạm vi.
2. Đổi thứ tự có thể khắc phục trường hợp cụ thể, nhưng vẫn phụ thuộc rule mới và cấu hình sau này. Cần đặc tả ranh giới bất biến và kiểm thử khi sửa policy.
3. Deny-overrides bảo đảm các rule cấm áp dụng thắng các rule Permit. Tuy vậy, rule cấm cần được đánh giá đúng target, dùng dữ liệu tin cậy, và lỗi không được chuyển thành Permit.
4. Trả Indeterminate hoặc quyết định lỗi tương đương và **không thực thi**; ghi log, metric và báo lỗi phù hợp.
5. Client nhận thông điệp không tiết lộ tenant/tài liệu ngoài phạm vi (403 hoặc 404 theo policy). Audit nội bộ có principal, action, resource, tenant, reason và policyVersion khi phù hợp.

## 17. Checklist triển khai Deny decision

- [ ] Tách rõ AuthN (xác thực) và AuthZ (quyết định quyền).
- [ ] Xác định subject, action, resource và context từ nguồn đáng tin cậy.
- [ ] Từ chối mặc định khi không có Permit hợp lệ.
- [ ] Quy định khi nào dùng explicit Deny; rule có target/action/resource rõ ràng.
- [ ] Phân biệt NotApplicable và Indeterminate với Deny ở từng rule.
- [ ] Chọn và kiểm thử thuật toán kết hợp chính sách.
- [ ] Bảo vệ ranh giới tenant, owner, quan hệ và ABAC dù subject có role cao.
- [ ] PEP chỉ thực thi hành động khi quyết định cuối cùng là Permit.
- [ ] Không fail open khi policy engine hoặc thuộc tính quan trọng gặp lỗi.
- [ ] Tính đến quyền bị thu hồi, cache cũ và thay đổi đồng thời khi ghi dữ liệu.
- [ ] Bảo vệ list/search/count/export/bulk và các đường truy cập phụ.
- [ ] Trả HTTP nhất quán, không làm lộ sự tồn tại hoặc thông tin resource.
- [ ] Ghi audit có reason/policyVersion nhưng không ghi credential hoặc dữ liệu mật.
- [ ] Test quyết định và kiểm tra **không có tác dụng phụ** khi Deny.
- [ ] Có quản lý phiên bản, review và kiểm thử hồi quy khi đổi policy.

## Ghi nhớ

**Deny decision** bảo đảm yêu cầu không được phép **không thể tác động lên tài nguyên**. Một rule có thể trả **explicit Deny**, một rule khác có thể **NotApplicable**, và hệ thống có thể gặp **Indeterminate** khi thiếu dữ liệu. Ở điểm thực thi, **chỉ kết quả cuối cùng Permit hợp lệ mới mở đường cho hành động**; các trường hợp khác phải bị chặn theo chính sách đã xác định. Với RBAC, ABAC, quyền cấp đối tượng và multi-tenant, cần gộp policy minh bạch, thực thi ở server, phản hồi không rò rỉ, audit được và kiểm thử cả quyết định lẫn dữ liệu thực tế.
