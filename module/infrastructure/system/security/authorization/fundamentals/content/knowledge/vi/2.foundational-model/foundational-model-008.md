# Permit — Quyết định cho phép trong mô hình authorization

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích **Permit** là gì, khi nào một chính sách phân quyền có thể trả về Permit và tại sao đăng nhập thành công chưa đủ để được cấp quyền.
2. Xác định bốn thành phần đầu vào của một quyết định: **chủ thể (subject)**, **hành động (action)**, **tài nguyên (resource)** và **ngữ cảnh (context)**.
3. Phân biệt Permit với Deny, NotApplicable và Indeterminate; hiểu vì sao quyết định cuối cùng vẫn phải **từ chối theo mặc định**.
4. Minh họa cách RBAC, ABAC, quan hệ sở hữu đối tượng và phạm vi tenant cùng tác động đến một quyết định Permit.
5. Triển khai kiểm tra Permit tại server, xử lý các điều kiện đi kèm và kiểm thử các trường hợp được phép lẫn bị từ chối.

## 1. Permit có nghĩa là gì?

Trong mô hình **authorization (phân quyền)**, **Permit** nghĩa là một chính sách hoặc bộ máy đánh giá quyền đã xác định rằng một **chủ thể** được thực hiện một **hành động** trên một **tài nguyên** trong **ngữ cảnh** đang xét, theo các quy tắc liên quan.

Ví dụ: Minh, nhân viên thuộc doanh nghiệp A, gửi yêu cầu cập nhật tài liệu `D-17`. Hệ thống kiểm tra:

| Thành phần | Giá trị của yêu cầu |
| --- | --- |
| Subject | Minh (`user-12`), đã xác thực, thành viên còn hoạt động của tenant `T-A` |
| Action | `document.update` |
| Resource | Tài liệu `D-17`, chủ sở hữu là Minh, thuộc tenant `T-A` |
| Context | Tài liệu còn ở trạng thái `draft`; phiên đáp ứng yêu cầu xác thực bổ sung, nếu policy quy định |

Nếu chính sách nêu rõ **editor active chỉ được sửa tài liệu draft của chính mình trong tenant mà họ là thành viên**, và Minh có vai trò `editor`, thì kết quả đánh giá phù hợp là **Permit**.

Tuy nhiên, **Permit không phải “người dùng đã đăng nhập”, “có một role hợp lệ” hoặc “biết URL tài liệu”**. Đó là một **quyết định cho đúng yêu cầu cụ thể**. Cùng Minh có thể được Permit khi đọc `D-17`, nhưng bị Deny khi xóa nó; cũng có thể được Permit ở thời điểm tài liệu là `draft`, nhưng không còn được phép sửa sau khi tài liệu chuyển sang `approved`.

### Authentication và authorization

- **Authentication (xác thực):** xác định chủ thể đang gửi yêu cầu là ai, ví dụ kiểm tra phiên/token.
- **Authorization (phân quyền):** quyết định chủ thể ấy có được làm **việc cụ thể** trên **tài nguyên cụ thể** hay không.

Một token hợp lệ là dữ liệu đầu vào cho authorization, **không tự động tạo Permit**. Điều này đặc biệt quan trọng trong hệ thống nhiều tenant, nơi hai người đều đăng nhập thành công nhưng không được đọc dữ liệu của nhau.

## 2. Permit nằm ở đâu trong mô hình quyết định quyền?

Một kiến trúc phổ biến phân biệt các vai trò sau:

| Thành phần | Nhiệm vụ | Ví dụ |
| --- | --- | --- |
| **PEP — Policy Enforcement Point** | Chặn hoặc cho thao tác đi tiếp dựa trên quyết định; thực thi ràng buộc kèm theo | API handler, middleware đủ thông tin resource, service |
| **PDP — Policy Decision Point** | Đánh giá policy và trả về kết quả | Hàm `authorize(...)` hoặc policy engine |
| **PAP — Policy Administration Point** | Nơi định nghĩa, duyệt, quản lý phiên bản policy | Kho policy được quản trị và review |
| **PIP — Policy Information Point** | Cung cấp thuộc tính cần đánh giá | Membership, owner, tenant, trạng thái tài liệu |

PEP gửi đến PDP thông tin `subject + action + resource + context`; PDP đánh giá chính sách và có thể trả **Permit**. PEP chỉ thực hiện thao tác khi có **kết quả cho phép cuối cùng hợp lệ** và các điều kiện bắt buộc đi kèm đã được đáp ứng.

~~~mermaid
flowchart TD
    A["Client gửi request"] --> B["Server xác thực chủ thể"]
    B --> C["PEP xác định action và resource thật"]
    C --> D["PIP nạp owner, tenant, membership, trạng thái"]
    D --> E["PDP đánh giá policy"]
    E --> F{"Quyết định cuối cùng = Permit?"}
    F -->|Không| G["PEP từ chối, ghi nhận kết quả phù hợp"]
    F -->|Có| H{"Đáp ứng obligations bắt buộc?"}
    H -->|Không| G
    H -->|Có| I["PEP thực thi thao tác trong phạm vi được phép"]
    I --> J["Trả kết quả được phép và ghi audit"]
~~~

**Permit là kết quả đánh giá quyền; HTTP 200/201 hay việc cập nhật thành công là kết quả xử lý nghiệp vụ.** Một request đã được Permit vẫn có thể thất bại do lỗi dữ liệu, xung đột phiên bản, thiếu tài nguyên hoặc vấn đề vận hành. Ngược lại, trả HTTP 200 không chứng minh hệ thống đã kiểm tra quyền đúng.

### Bốn trạng thái quyết định thường gặp

Một số policy engine, ví dụ mô hình theo XACML, phân biệt bốn loại kết quả:

| Kết quả | Ý nghĩa | Cách xử lý an toàn tại PEP |
| --- | --- | --- |
| **Permit** | Chính sách phù hợp cho phép yêu cầu | Có thể thực thi sau khi xử lý mọi nghĩa vụ bắt buộc |
| **Deny** | Chính sách phù hợp từ chối yêu cầu | Không thực thi thao tác |
| **NotApplicable** | Không có quy tắc đang xét nào áp dụng cho yêu cầu | Không coi là được phép; từ chối nếu không có Permit cuối cùng |
| **Indeterminate** | Không thể đánh giá đáng tin cậy vì thiếu thuộc tính, lỗi policy hoặc lỗi hạ tầng | Từ chối theo hướng *fail closed* và ghi nhận lỗi phù hợp |

Không phải thư viện nào cũng dùng đủ bốn tên trên. Nhiều ứng dụng tự viết chỉ trả boolean `true/false`. Dù API biểu diễn thế nào, quy tắc an toàn vẫn là **chỉ cho phép khi có quyết định Permit rõ ràng, hợp lệ và đầy đủ**.

## 3. Điều kiện để đưa ra một Permit đúng

### 3.1. Chứng minh subject có quyền

Subject có thể là người dùng, dịch vụ nội bộ hoặc job nền. Thuộc tính như `userId`, membership, role và trạng thái tài khoản phải đến từ nguồn đáng tin cậy. Với RBAC, policy có thể cho `editor` quyền gọi hành động `document.update`. Nhưng chỉ có role `editor` chưa đủ nếu hệ thống còn áp dụng quyền theo đối tượng hoặc tenant.

Ví dụ:

- Minh là `editor` trong `T-A`: có thể đủ điều kiện **xét tiếp** hành động sửa.
- Lan là `viewer` trong `T-A`: không được Permit cho hành động sửa.
- Hoa là `editor` trong `T-B`: không được sửa tài liệu thuộc `T-A` chỉ vì có cùng tên role.
- Minh từng là `editor` nhưng membership đã `suspended`: không được Permit dù phiên đăng nhập chưa hết hạn.

Role chỉ mang ý nghĩa trong **phạm vi áp dụng của role đó**.

### 3.2. Xác định đúng action

Các hành động có rủi ro khác nhau nên có mã quyền riêng:

| Action | Tác dụng | Lưu ý |
| --- | --- | --- |
| `document.read` | Xem nội dung | Khác với xem metadata hoặc tên tài liệu |
| `document.update` | Thay đổi nội dung | Có thể phụ thuộc owner và trạng thái `draft` |
| `document.delete` | Xóa tài liệu | Có thể dành cho chủ sở hữu hoặc quản trị viên có phạm vi phù hợp |
| `document.share` | Cấp quyền cho người khác | Có nguy cơ leo thang đặc quyền |
| `attachment.download` | Tải tệp | Không tự động suy ra từ `document.read` nếu dữ liệu nhạy cảm |
| `export.create` và `export.download` | Xuất và lấy dữ liệu | Cần kiểm tra cả phạm vi dữ liệu và quyền nhận kết quả |

Không nên tạo một quyền mơ hồ như `document.manage` rồi ngầm hiểu nó bao gồm mọi hành động nếu nghiệp vụ đòi hỏi các ranh giới khác nhau.

### 3.3. Resolve đúng resource, owner và tenant

**Resource phải được server xác định từ dữ liệu đáng tin cậy.** Client có thể gửi `documentId` hoặc `tenantId` để chỉ đối tượng muốn thao tác, nhưng không được tự quyết định chủ sở hữu và tenant của đối tượng đó.

Ví dụ `PATCH /tenants/T-A/documents/D-17` không được Permit chỉ vì URL chứa `T-A`. Server phải tải `D-17` từ database, kiểm tra nó **thực sự** thuộc tenant nào và người yêu cầu có membership hợp lệ tại tenant đó không.

Nếu chính sách cho phép editor sửa tài liệu của chính mình, server cần so sánh `document.ownerId` với subject đã xác thực, thay vì tin vào trường `ownerId` trong body request. ID khó đoán hay UUID không thay thế kiểm soát quyền cấp đối tượng; nếu ID bị lộ hoặc đoán được, authorization vẫn phải ngăn truy cập trái phép.

### 3.4. Xét context tại thời điểm quyết định

ABAC bổ sung các thuộc tính của subject, resource, action hoặc môi trường. Ví dụ:

- `document.status === "draft"` mới cho phép cập nhật;
- `document.classification === "restricted"` yêu cầu người đọc là owner hoặc nhóm được chỉ định;
- một thao tác nhạy cảm chỉ được Permit khi mức xác thực bổ sung đạt yêu cầu;
- thời điểm hoặc trạng thái phê duyệt có thể hạn chế việc thực thi;
- policy dùng trạng thái membership **hiện tại**, không dùng một quyền cũ đã bị thu hồi.

Chỉ thêm điều kiện khi có **quy tắc nghiệp vụ rõ ràng**. Không nên tự suy ra “IP nội bộ thì luôn Permit”, “admin có mọi quyền trên mọi tenant” hoặc “đã được đọc thì được tải mọi tệp”.

## 4. Permit từ một rule và Permit cuối cùng

Trong hệ thống có nhiều policy, một rule trả Permit chưa chắc làm cho **toàn bộ yêu cầu** được cho phép.

Giả sử có hai rule:

1. `R1`: editor của tenant được phép cập nhật tài liệu.
2. `R2`: tài liệu đã `approved` bị cấm cập nhật.

Minh có role editor và tài liệu đã approved. `R1` có thể trả Permit, còn `R2` trả Deny. Kết quả cuối cùng phụ thuộc **thuật toán kết hợp policy** đã được lựa chọn:

| Cách kết hợp | Nguyên tắc giản lược | Khi cần chú ý |
| --- | --- | --- |
| **Deny-overrides** | Deny áp dụng sẽ thắng Permit áp dụng, với điều kiện xử lý lỗi/Indeterminate theo định nghĩa engine | Phù hợp khi có rào chắn cấm rõ ràng như chéo tenant, trạng thái khóa |
| **Permit-overrides** | Permit áp dụng có thể thắng Deny theo quy tắc của engine | Dễ nguy hiểm nếu policy cấp quyền quá rộng; cần thiết kế chặt |
| **First-applicable** | Dùng quyết định của rule đầu tiên phù hợp | Thứ tự rule trở thành một phần của chính sách |
| **Only-one-applicable** | Chỉ một policy được phép áp dụng; nhiều policy cùng áp dụng có thể tạo lỗi | Cần phân định phạm vi rõ ràng |

Tên và ngữ nghĩa chính xác, đặc biệt cách xử lý `Indeterminate`, có thể khác giữa các policy engine. Trong ví dụ này, nếu dùng deny-overrides và `R2` trả Deny, **kết quả cuối cùng là Deny** dù `R1` trả Permit.

**Default deny** là điểm chốt: nếu không có policy nào đưa ra Permit cuối cùng hoặc không đủ thông tin để đánh giá an toàn, PEP từ chối. Tránh viết logic kiểu “không tìm thấy Deny thì cho qua”; **vắng lệnh cấm không đồng nghĩa có quyền**.

### Permit có điều kiện/obligations

Một policy engine có thể trả Permit **kèm nghĩa vụ bắt buộc** (*obligations*), chẳng hạn:

- chỉ trả về những trường dữ liệu đã được phép xem;
- che thông tin nhạy cảm trước khi gửi response;
- yêu cầu xác thực bổ sung trước thao tác đặc quyền;
- ghi dấu kiểm toán đặc biệt theo chính sách.

Nếu PEP không thực hiện được nghĩa vụ bắt buộc, **không được tiếp tục xử lý như thể Permit đã đủ**. Cần phân biệt nghĩa vụ phải thực thi với hướng dẫn mang tính khuyến nghị (*advice*) nếu engine hỗ trợ khái niệm này. Nghĩa vụ “lọc bỏ trường lương” phải được thực hiện **trước khi** dữ liệu rời server; ghi log sau khi đã trả lộ dữ liệu không khắc phục được lỗi.

## 5. Ví dụ thực hành: đánh giá Permit trên server

Xét một hệ thống quản lý tài liệu nhiều tenant với chính sách:

1. Chỉ user đã xác thực và đang là thành viên `active` của tenant chứa tài liệu mới có thể được Permit.
2. Mọi `viewer`, `editor`, `admin` active có thể đọc tài liệu `normal` trong tenant.
3. Tài liệu `restricted` chỉ chủ sở hữu được đọc, bất kể role (theo giả định nghiệp vụ của ví dụ).
4. Chỉ `editor` active được sửa tài liệu do chính mình sở hữu khi tài liệu là `draft` và ngữ cảnh xác thực bổ sung đã đạt yêu cầu.
5. Các hành động và trường hợp khác bị Deny. Không có ngoại lệ “admin mặc định có mọi quyền”.

### Tách việc đánh giá quyền khỏi xử lý nghiệp vụ

Ví dụ TypeScript dưới đây minh họa một hàm quyết định **thuần túy**: đầu vào là dữ liệu đã được server xác minh/resolve. Không dùng role hay `ownerId` do client tự khai.

~~~ts
type Action = "document.read" | "document.update";
type Role = "viewer" | "editor" | "admin";

type Subject = {
  id: string;
  authenticated: boolean;
};

type Membership = {
  tenantId: string;
  role: Role;
  status: "active" | "suspended";
};

type Document = {
  id: string;
  tenantId: string;
  ownerId: string;
  classification: "normal" | "restricted";
  status: "draft" | "approved";
};

type AuthzContext = {
  stepUpSatisfied: boolean;
};

type Decision =
  | { effect: "Permit"; policyId: string }
  | { effect: "Deny"; reason: string };

type Input = {
  subject: Subject;
  action: Action;
  resource: Document;
  membership: Membership | null;
  context: AuthzContext;
};

function decideDocumentPermission(input: Input): Decision {
  const { subject, action, resource, membership, context } = input;

  if (!subject.authenticated) {
    return { effect: "Deny", reason: "UNAUTHENTICATED" };
  }

  if (!membership || membership.status !== "active") {
    return { effect: "Deny", reason: "NO_ACTIVE_MEMBERSHIP" };
  }

  // Phạm vi tenant đến từ resource đã tra trên server.
  if (membership.tenantId !== resource.tenantId) {
    return { effect: "Deny", reason: "CROSS_TENANT" };
  }

  if (action === "document.read") {
    const isRestricted = resource.classification === "restricted";
    if (isRestricted && resource.ownerId !== subject.id) {
      return { effect: "Deny", reason: "RESTRICTED_DOCUMENT" };
    }
    return { effect: "Permit", policyId: "document.read.v1" };
  }

  if (action === "document.update") {
    const canEdit =
      membership.role === "editor" &&
      resource.ownerId === subject.id &&
      resource.status === "draft" &&
      context.stepUpSatisfied;

    return canEdit
      ? { effect: "Permit", policyId: "document.update.v1" }
      : { effect: "Deny", reason: "UPDATE_CONDITIONS_NOT_MET" };
  }

  // Phòng thủ cho mọi nhánh chưa được định nghĩa.
  return { effect: "Deny", reason: "UNSUPPORTED_ACTION" };
}
~~~

Hàm trên cố ý trả hai kết quả `Permit/Deny` cho một tập action đã biết. Một policy engine tổng quát có thể phân biệt thêm `NotApplicable` và `Indeterminate`; PEP phải quy đổi những kết quả không phải Permit cuối cùng thành từ chối an toàn. Trong sản phẩm thực tế, mã `reason` là thông tin phục vụ audit/nội bộ, không nhất thiết trả nguyên văn cho client.

### Gọi policy ở API handler

~~~ts
async function updateDocument(request: Request, documentId: string) {
  // requireAuthenticatedSubject, repository, response helpers là mã minh họa.
  const subject = await requireAuthenticatedSubject(request);
  const document = await repository.findDocumentById(documentId);
  if (!document) return notFound();

  const membership = await repository.findMembership(
    subject.id,
    document.tenantId
  );
  const context = await trustedAuthorizationContext(request, subject);

  const decision = decideDocumentPermission({
    subject: { id: subject.id, authenticated: true },
    action: "document.update",
    resource: document,
    membership,
    context
  });

  await auditAuthorization({
    subjectId: subject.id,
    action: "document.update",
    resourceId: document.id,
    tenantId: document.tenantId,
    decision: decision.effect
  });

  if (decision.effect !== "Permit") return forbidden();

  // Vẫn phải xác thực và giới hạn dữ liệu cập nhật từ body.
  const changes = validateAllowedDocumentChanges(request);

  // Ràng buộc owner, tenant và trạng thái ngay trong thao tác ghi.
  const result = await repository.updateOwnedDraft({
    documentId: document.id,
    tenantId: document.tenantId,
    ownerId: subject.id,
    changes
  });

  if (!result) return conflictOrNotFound();
  return ok(result);
}
~~~

Trong code thật, quá trình lấy membership và resource có thể cần transaction, version check hoặc đánh giá lại thuộc tính quan trọng tại thời điểm ghi. Chẳng hạn owner hoặc trạng thái tài liệu có thể thay đổi **sau** quyết định Permit nhưng **trước** lệnh update; nếu chỉ kiểm tra trước rồi ghi không kèm điều kiện sẽ xuất hiện lỗi *time-of-check/time-of-use* (TOCTOU). Các lệnh như `updateOwnedDraft` phải ràng buộc thuộc tính trong thao tác ghi, và nếu quyền membership có thể bị thu hồi đồng thời thì thiết kế cần cơ chế nhất quán tương ứng.

Tương tự, nếu có signed URL để tải tệp, PEP phải kiểm tra quyền `attachment.download` đối với tệp và tài liệu thật **trước khi phát hành URL**. Không ký tùy tiện đường dẫn do client gửi.

## 6. Ma trận trường hợp Permit và Deny

Giả sử:

- Minh là `editor` active trong `T-A` và đã hoàn thành xác thực bổ sung;
- Lan là `viewer` active trong `T-A`;
- Hoa là `editor` active trong `T-B`;
- `D-1`: tenant `T-A`, owner Minh, normal, draft;
- `D-2`: tenant `T-A`, owner Lan, restricted, draft;
- `D-3`: tenant `T-B`, owner Hoa, normal, draft;
- `D-4`: tenant `T-A`, owner Minh, normal, approved.

| Yêu cầu | Kết quả | Vì sao |
| --- | --- | --- |
| Minh đọc `D-1` | **Permit** | Thành viên active đúng tenant, tài liệu normal |
| Lan đọc `D-1` | **Permit** | Viewer được đọc tài liệu normal trong tenant |
| Minh sửa `D-1` | **Permit** | Editor, chủ sở hữu, draft, đáp ứng xác thực bổ sung |
| Minh đọc `D-2` | **Deny** | Restricted, Minh không phải owner |
| Lan đọc `D-2` | **Permit** | Chủ của tài liệu restricted và cùng tenant |
| Lan sửa `D-2` | **Deny** | Viewer không có quyền cập nhật |
| Minh sửa `D-4` | **Deny** | Tài liệu đã approved |
| Hoa đọc `D-1` | **Deny** | Membership chỉ ở tenant khác |
| Minh sửa `D-1` khi `stepUpSatisfied=false` | **Deny** | Chưa đáp ứng điều kiện xác thực bổ sung |
| Minh sửa `D-1` sau khi membership thành `suspended` | **Deny** | Tư cách thành viên không còn active |

Điểm quan trọng: **cùng một subject có thể nhận Permit hoặc Deny tùy action, resource và context**. Việc được Permit đối với `D-1` không tạo quyền tự động đối với `D-2`, `D-3`, mọi tệp liên quan hoặc mọi phiên bản tương lai của `D-1`.

## 7. Những lỗi thiết kế thường biến Permit thành lỗ hổng

### 7.1. Chỉ xét role mà bỏ resource

~~~ts
// Sai: mọi editor đều được sửa mọi documentId nếu đã đăng nhập.
if (user.role === "editor") {
  return repository.update(documentId, changes);
}
~~~

Đây là lỗi phổ biến dẫn đến **Broken Object Level Authorization (BOLA/IDOR)**. Chỉ thay `documentId` thành ID tài liệu người khác là đủ để đi vòng qua ranh giới owner/tenant nếu backend không kiểm tra. Cần resolve tài liệu và xác minh quyền trên chính đối tượng đó.

### 7.2. Tin phạm vi do client cung cấp

~~~ts
// Sai: tenantId lấy từ body, không chứng minh resource thuộc tenant đó.
const { tenantId, documentId } = await request.json();
if (session.tenantId === tenantId) {
  return repository.getDocument(documentId);
}
~~~

Đoạn code so sánh hai giá trị không bảo đảm `documentId` thực sự thuộc `tenantId`. Một client độc hại có thể giữ tenant của mình và đổi ID sang tài liệu thuộc tenant khác. Phải kiểm tra tenant của bản ghi **từ database**.

### 7.3. Coi NotApplicable hoặc lỗi là Permit

~~~ts
// Sai: "không thấy Deny" không tương đương có Permit.
if (decision.effect !== "Deny") {
  executeSensitiveAction();
}

// Đúng về mặt điều kiện chặn: chỉ một Permit cuối cùng mới được đi tiếp.
if (decision.effect === "Permit") {
  executeSensitiveAction();
}
~~~

Ví dụ thứ hai giả định quyết định đã được engine kết hợp đầy đủ và mọi nghĩa vụ bắt buộc đã được thực thi. Nếu đánh giá policy timeout, thiếu membership, phát sinh exception hoặc không tìm thấy rule phù hợp, server phải từ chối (*fail closed*) thay vì đi vào nhánh mặc định cho phép.

### 7.4. Permit trên route chi tiết nhưng bỏ lọt list và export

Kiểm tra `GET /documents/:id` chưa đủ nếu `GET /documents` trả toàn bộ danh sách, `/documents/search` tìm cả tài liệu restricted hoặc job xuất CSV chạy với quyền kỹ thuật rộng. Với tập hợp tài nguyên, truy vấn phải **lọc theo phạm vi được phép trước phân trang/đếm/tổng hợp**. Với export, cần kiểm tra quyền lúc tạo job, đúng tập dữ liệu được kết xuất, và quyền nhận kết quả theo quy tắc khi tải.

### 7.5. Permit tại giao diện hoặc dùng lại quyết định quá lâu

Ẩn nút “Sửa” trong giao diện chỉ cải thiện trải nghiệm người dùng. Client vẫn có thể tự gọi API; **PEP trên server** phải thực thi quyết định. Kết quả Permit được lưu cache cần gắn với subject, action, resource, tenant, policy/version và thuộc tính có ảnh hưởng; khi quyền hoặc trạng thái thay đổi phải có quy tắc hết hạn/vô hiệu hóa thích hợp. Tránh tái sử dụng Permit của người A cho người B chỉ vì cùng route.

## 8. Kiểm thử quyết định Permit

Đừng chỉ viết test “editor gọi API thành công”. Kiểm thử phải xác nhận cả **ca Permit đúng** lẫn **ca không được Permit** theo từng chiều của quyết định:

| Nhóm kiểm thử | Ca nên có | Kỳ vọng |
| --- | --- | --- |
| Subject / RBAC | editor active; viewer; membership suspended; service account thiếu quyền | Chỉ role/membership hợp lệ được Permit |
| Action | read, update, delete, share, download | Permit cho đúng hành động được định nghĩa |
| Resource / ownership | đối tượng của mình, của người khác, không tồn tại | Không cấp quyền khi resource không thuộc phạm vi |
| Tenant | cùng tenant, chéo tenant, cố ý sửa `tenantId` trong URL/body | Không truy cập chéo tenant |
| Context / ABAC | draft→approved, step-up đạt/không đạt, owner thay đổi | Quyết định thay đổi phù hợp theo ngữ cảnh |
| Policy evaluation | NotApplicable, policy lỗi, PIP không trả dữ liệu, timeout | Fail closed; không phát sinh thao tác |
| Policy combination | Một rule Permit, một rule Deny | Kết quả đúng thuật toán kết hợp đã công bố |
| Obligations | Mask trường thành công/thất bại; audit bắt buộc lỗi | Không trả dữ liệu nếu nghĩa vụ bắt buộc chưa được thực hiện |
| Đường phụ | List, search, GraphQL, bulk update, file download, export | Không mở rộng phạm vi vượt Permit |
| Thay đổi đồng thời | Quyền bị thu hồi hoặc tài liệu đổi trạng thái sát lúc ghi | Không cập nhật vượt ràng buộc đã áp dụng |

Có thể tạo bảng test với các trường `subjectId`, `action`, `resourceId`, `tenantId`, `context`, `expectedEffect` và xác minh cả kết quả HTTP lẫn **ảnh hưởng thật lên dữ liệu**. Ví dụ khi trả `403`, bản ghi không được sửa; khi từ chối export, không tạo tệp chứa dữ liệu trái quyền. Với ca đúng, kiểm tra chỉ có những trường và bản ghi nằm trong phạm vi được phép được trả về.

### Bài tập suy luận

Một hệ thống quản lý hồ sơ có hai policy:

- `P1`: role `manager` của tenant được đọc hồ sơ trong tenant.
- `P2`: hồ sơ gắn nhãn `secret` chỉ owner được đọc.

An có role manager ở `T-A`. Hồ sơ `F-8` thuộc `T-A`, owner là Bình và gắn nhãn `secret`. Câu hỏi:

1. Nếu `P1` trả Permit còn `P2` trả Deny, thuật toán **deny-overrides** trả kết quả cuối cùng nào?
2. Nếu engine chỉ tìm thấy `P1` vì thiếu dữ liệu `classification`, có nên cấp quyền ngay không?
3. Nếu An có thể tải `F-8` qua API export dù API đọc chi tiết từ chối, lỗi nằm ở đâu?
4. Nếu sau này An được chia sẻ quyền đọc riêng `F-8`, cần biểu diễn ngoại lệ thế nào để không vô tình cho An đọc mọi hồ sơ secret?

**Đáp án gợi ý:**

1. **Deny** thắng Permit theo deny-overrides trong trường hợp hai kết quả rule đã được xác định.
2. **Không.** Nếu thuộc tính bắt buộc thiếu khiến policy không thể đánh giá đáng tin cậy thì phải từ chối và ghi nhận lỗi, thay vì mặc định cho phép.
3. PEP/policy cho đường export không thực thi cùng ranh giới resource; cần lọc phạm vi khi tạo kết quả và kiểm tra quyền tải.
4. Tạo một quan hệ cấp quyền tường minh, có phạm vi đúng **subject–action–resource**, thời hạn và điều kiện cần thiết; cập nhật logic policy ở đúng thứ tự và kiểm thử tương tác giữa các rule. Không đổi một ngoại lệ cấp đối tượng thành quyền blanket trên tenant.

## 9. Ghi nhớ

**Permit là quyết định cho phép có điều kiện trên một yêu cầu cụ thể**, được rút ra từ subject, action, resource, context và policy áp dụng. Nó không đồng nghĩa với authentication thành công, role “đủ cao” hoặc việc client hiển thị nút thao tác. Một Permit từ một rule có thể bị policy khác phủ định; chỉ **Permit cuối cùng, hợp lệ, với mọi nghĩa vụ bắt buộc được thực thi** mới cho phép PEP tiếp tục. Khi thiếu chứng cứ quyền, policy không áp dụng hoặc đánh giá thất bại, hệ thống phải **deny by default** và thực thi ranh giới trên server ở cả API trực tiếp, danh sách, export và tải tệp.
