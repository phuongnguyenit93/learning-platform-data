# Delegated subject: chủ thể được đại diện trong yêu cầu ủy quyền

Giả sử Lan đăng nhập vào một ứng dụng quản lý báo cáo và bấm **Xuất PDF**. Ứng dụng chuyển yêu cầu đến một dịch vụ tạo PDF. Dịch vụ này trực tiếp gọi API đọc báo cáo, nhưng người có quyền đối với báo cáo là **Lan**. Nếu API chỉ kiểm tra rằng “dịch vụ PDF đã đăng nhập” và cho dịch vụ đọc tất cả báo cáo, hệ thống có thể làm lộ dữ liệu của người dùng khác hoặc tenant khác.

Đây là bài toán **delegated subject**: một chủ thể được đại diện khi một chủ thể khác thực hiện hành động *thay mặt* họ. Trong mô hình phân quyền, cần biết **ai đang thực sự gọi**, **đang hành động thay mặt ai**, **được ủy quyền làm gì**, **trên tài nguyên nào** và **trong điều kiện nào**.

Tên gọi có thể khác giữa các nền tảng (delegated subject, represented user, on-behalf-of subject, effective subject). Bài này dùng **delegated subject** để chỉ danh tính được đại diện, còn **actor** để chỉ thực thể trực tiếp thực hiện lời gọi. Đây là quy ước để giải thích mô hình, không phải tên claim hay cấu trúc token bắt buộc của mọi hệ thống.

## 1. Phân biệt principal, subject, actor và delegated subject

**Authentication (xác thực)** chứng minh danh tính của thực thể gửi yêu cầu. **Authorization (phân quyền)** quyết định thực thể đó có được thực hiện một *action* trên một *resource* trong *context* hiện tại hay không.

| Thuật ngữ | Ý nghĩa trong tình huống xuất PDF | Câu hỏi cần trả lời |
| --- | --- | --- |
| **Principal** | Một danh tính mà hệ thống có thể xác thực, như Lan hoặc dịch vụ PDF | Hệ thống đã xác thực danh tính nào? |
| **Actor / calling principal** | Dịch vụ PDF đang gọi Reports API | Ai trực tiếp thực hiện lời gọi này? |
| **Delegated subject** | Lan, người được dịch vụ đại diện trong yêu cầu | Lời gọi đang nhân danh ai? |
| **Delegator** | Lan hoặc thành phần được phép cấp quyền đại diện thay Lan | Ai có thẩm quyền cấp ủy quyền? |
| **Delegate / grantee** | Dịch vụ PDF, bên nhận quyền thực hiện tác vụ có giới hạn | Ai được trao khả năng hành động? |
| **Resource** | Báo cáo R-17 thuộc tenant A | Đối tượng đang được truy cập là gì? |
| **Action** | `report.read` hoặc `report.export` | Hành động nghiệp vụ nào đang diễn ra? |
| **Context** | Tenant, thời hạn ủy quyền, trạng thái báo cáo, thời điểm, mức phân loại dữ liệu | Điều kiện nào quyết định quyền? |

**Subject** trong các hệ thống phân quyền có thể được hiểu là danh tính chính sách đang đánh giá. Ở yêu cầu thông thường, subject và actor có thể là cùng một người. Khi có ủy quyền, chính sách cần **cả danh tính người được đại diện lẫn danh tính actor**, không được nhập hai vai trò này thành một danh tính không rõ nguồn gốc.

Ví dụ:

```text
Người được đại diện (delegated subject): Lan, user-42, tenant-A
Người trực tiếp gọi (actor)           : pdf-service
Action                                : report.read
Resource                              : report R-17, tenant-A
Giới hạn ủy quyền                    : chỉ R-17, read, trong 5 phút
Kết quả                               : ALLOW hoặc DENY sau khi kiểm tra đủ điều kiện
```

Nếu Lan gọi API bằng chính phiên của mình, hệ thống không nhất thiết cần một bằng chứng ủy quyền riêng. Nếu dịch vụ PDF gọi thay Lan, cần cơ chế để Reports API nhận biết **mối quan hệ đại diện hợp lệ** và giới hạn của nó.

## 2. Vì sao cần mô hình delegated subject?

Mô hình này thường xuất hiện khi hệ thống phân phối công việc cho nhiều thành phần:

- **Backend for Frontend (BFF)** gọi dịch vụ nghiệp vụ thay người dùng vừa đăng nhập.
- **Microservice A** gọi **microservice B** để hoàn thành thao tác do người dùng khởi tạo.
- **Tác vụ nền** tạo báo cáo, gửi thông báo hoặc xử lý tài liệu sau khi người dùng rời trang.
- **Ứng dụng tích hợp** được người dùng chấp thuận cho đọc hoặc cập nhật một phạm vi dữ liệu.
- **Trợ lý hoặc workflow tự động** thực hiện một tập action được cho phép thay tài khoản chủ sở hữu.

Các trường hợp đó có chung một nguy cơ: actor có thể sở hữu tài khoản dịch vụ với quyền kỹ thuật rộng, trong khi người được đại diện chỉ có quyền trên một tập tài nguyên nhỏ.

**Không được suy ra:** “actor đã được xác thực thành công” ⇒ “actor được làm mọi việc thay subject”. Xác thực dịch vụ chứng minh rằng lời gọi đến từ dịch vụ, không chứng minh dịch vụ được Lan ủy quyền, cũng không chứng minh Lan có quyền trên R-17.

### Sự khác biệt giữa quyền của người dùng và quyền của dịch vụ

Trong ví dụ, Reports API cần cân nhắc ít nhất ba lớp:

1. **Quyền gốc của Lan:** Lan có `report.read` trên R-17 theo RBAC/ABAC và quyền ở cấp đối tượng hay không?
2. **Phạm vi được giao:** Lan hoặc thành phần có thẩm quyền đã cho phép `pdf-service` đọc *R-17* để tạo PDF hay chưa, ủy quyền còn hiệu lực không?
3. **Quyền hoạt động của actor:** `pdf-service` có được phép sử dụng API hoặc cơ chế ủy quyền này hay không?

Một công thức tư duy:

```text
ALLOW khi:
  actor được xác thực và có quyền gọi luồng delegated
  AND có bằng chứng ủy quyền hợp lệ, đúng actor, action, resource và tenant
  AND delegated subject hiện có quyền với action trên resource
  AND mọi điều kiện nghiệp vụ/chính sách bắt buộc đều được đáp ứng
Ngược lại: DENY hoặc không thực thi khi thiếu dữ liệu đánh giá.
```

Không lấy **hợp (union)** quyền của actor và người dùng, vì như vậy một trong hai bên có thể vô tình mở rộng quyền cho bên kia. Đối với luồng đại diện có giới hạn, phạm vi hiệu lực phải nằm trong **giao của những quyền và điều kiện bắt buộc**.

## 3. Biểu diễn lời gọi có ủy quyền

Một yêu cầu thông thường có thể được mô hình hóa:

```text
authorize(subject, action, resource, context) -> ALLOW | DENY
```

Để không mất thông tin về bên thực hiện, có thể mở rộng ngữ cảnh cho lời gọi delegated:

```text
authorize(
  subject = Lan,
  action = "report.read",
  resource = R-17,
  context = {
    tenant: "tenant-A",
    actor: "pdf-service",
    delegation: grant-981,
    requestedAt: "...",
  }
) -> ALLOW | DENY
```

Một cách khác là thiết kế API chính sách nhận `actor` và `delegatedSubject` dưới dạng hai tham số riêng. Điều quyết định là **không mất nguồn gốc của hai danh tính** khi request đi qua gateway, service trung gian và worker.

Thông tin ủy quyền có thể nằm trong token được phát hành bởi bên đáng tin cậy, hoặc trong bản ghi ủy quyền phía server kèm định danh tham chiếu. Không mặc định rằng một trường `userId`, `onBehalfOf`, `X-User-Id` hay `tenantId` do client gửi là bằng chứng ủy quyền hợp lệ.

### Phân biệt với những cơ chế gần giống

| Mô hình | Ai thực hiện? | Quyền được xét theo ai? | Điểm cần lưu ý |
| --- | --- | --- | --- |
| **Truy cập trực tiếp** | Lan | Lan | Xác thực phiên của Lan, kiểm tra quyền trên resource |
| **Delegation / on-behalf-of** | Dịch vụ hoặc ứng dụng được giao | Quyền của Lan **và** giới hạn ủy quyền, điều kiện actor | Phải giữ quan hệ Lan → actor cùng phạm vi đã cho phép |
| **Service-to-service độc lập** | Dịch vụ đồng bộ hệ thống | Chính sách riêng cho danh tính dịch vụ | Không giả định có người dùng đứng sau |
| **Impersonation quản trị** | Nhân viên hỗ trợ hành động dưới danh nghĩa người khác | Theo chính sách impersonation đặc biệt | Cần ủy quyền rõ, giới hạn chặt và audit danh tính thật |
| **Ownership transfer** | Chủ sở hữu mới | Quyền theo chính sách sở hữu mới | Là thay đổi quan hệ sở hữu, không nhất thiết là delegation |

Delegation không đồng nghĩa với chuyển giao toàn bộ vai trò, mật khẩu hay danh tính. Một người có thể ủy quyền **đọc một báo cáo** mà không ủy quyền **xóa báo cáo, mời thành viên hoặc thay đổi role**.

## 4. Bằng chứng ủy quyền phải được giới hạn như thế nào?

Một cơ chế delegated subject an toàn nên trả lời được các câu hỏi sau:

| Ràng buộc | Ví dụ | Rủi ro nếu thiếu |
| --- | --- | --- |
| **Delegated subject** | `user-42` | Không biết hành động nhân danh ai |
| **Actor / recipient** | Chỉ `pdf-service` | Dịch vụ khác có thể sử dụng quyền được cấp |
| **Audience** (nơi tiếp nhận) | `reports-api` | Token dành cho API này bị dùng sai ở API khác |
| **Actions / scopes** | `report.read`, không có `report.share` | Quyền làm việc nhỏ biến thành quyền quản trị |
| **Resource** | Chỉ `report:R-17` | Quyền trên một báo cáo bị dùng để đọc báo cáo khác |
| **Tenant** | Chỉ `tenant-A` | Truy cập vượt ranh giới tenant |
| **Thời hạn** | Hiệu lực đến thời điểm xác định | Ủy quyền tồn tại lâu hơn nhu cầu |
| **Trạng thái cấp quyền** | Grant chưa bị thu hồi | Vẫn dùng được quyền sau khi người dùng hủy cấp |
| **Khả năng chuyển tiếp** | Không cho actor tự cấp quyền cho service thứ ba | Ủy quyền lan rộng qua nhiều dịch vụ |

Các giới hạn này cần được **server kiểm tra**, dựa trên bằng chứng đã xác minh. OAuth 2.0 và các kiểu trao đổi token *on-behalf-of* là những lựa chọn triển khai; một số hệ thống dùng token ngắn hạn, một số lưu grant và cấp mã tham chiếu. Dù dùng công nghệ nào, không được biến scope trong token thành quyền tuyệt đối vượt qua chính sách tài nguyên ở server.

Ví dụ, token cho phép `report.read` không chứng minh người dùng còn là thành viên tenant A. Membership có thể bị thu hồi sau lúc phát token. Nếu quyền thay đổi trong thời gian ủy quyền còn hiệu lực, chính sách cần quy định cách kiểm tra lại quyền hoặc thu hồi grant.

### Ánh xạ scope với action nghiệp vụ

Một hệ thống có thể dùng scope `reports:read` ở lớp OAuth và action `report.read` ở lớp nghiệp vụ. Hai thứ có liên quan nhưng **không thay thế nhau**:

- Scope cho biết *kênh được phép yêu cầu loại thao tác nào*.
- Authorization theo tài nguyên xác nhận *subject được làm action trên báo cáo cụ thể hay không*.

Nếu token có scope `reports:read`, Reports API vẫn phải Deny khi dữ liệu thuộc tenant khác hoặc subject không có quyền xem tài nguyên.

## 5. Luồng xử lý từ người dùng đến service nhận ủy quyền

Ví dụ tạo PDF từ báo cáo R-17:

```mermaid
sequenceDiagram
    actor U as Lan
    participant W as Ứng dụng
    participant I as Bộ cấp ủy quyền
    participant P as PDF Service (actor)
    participant R as Reports API
    U->>W: Yêu cầu tạo PDF cho R-17
    W->>I: Yêu cầu cấp quyền giới hạn cho pdf-service
    I-->>W: Bằng chứng ủy quyền có scope, resource, tenant, thời hạn
    W->>P: Gửi tác vụ + bằng chứng phù hợp
    P->>R: Gọi report.read cho R-17
    R->>R: Xác thực actor và kiểm tra bằng chứng ủy quyền
    R->>R: Kiểm tra quyền hiện tại của Lan trên R-17
    alt Mọi điều kiện hợp lệ
        R-->>P: Chỉ dữ liệu R-17 được phép đọc
        P-->>W: PDF hoàn chỉnh
        W-->>U: Trả kết quả
    else Thiếu quyền hoặc bằng chứng không hợp lệ
        R-->>P: Từ chối hoặc báo lỗi phù hợp
        P-->>W: Tác vụ không thể hoàn tất
    end
```

Để tránh nhầm lẫn, đây là **luồng logic**: ứng dụng có thể lấy token hoặc yêu cầu cấp quyền bằng cơ chế khác; không phải mọi thao tác của Lan đều phải hiển thị màn hình xin phép mới. Chỉ thành phần có thẩm quyền mới được phát hành bằng chứng delegation.

Tại Reports API, quy trình tối thiểu:

1. Xác thực danh tính **actor** đang gọi bằng cơ chế tin cậy giữa các service.
2. Xác minh bằng chứng delegation (chữ ký hoặc tra cứu server-side, issuer, audience, thời hạn, trạng thái, các trường cần thiết).
3. Đối chiếu actor thực với actor được chỉ định trong grant; đối chiếu action, resource và tenant của yêu cầu.
4. Nạp membership, vai trò, ownership và thuộc tính resource từ nguồn tin cậy, không tin giá trị do client tự khai.
5. Đánh giá quyền hiện tại của delegated subject theo RBAC, ABAC, quyền đối tượng và tenant.
6. Chỉ khi **ALLOW** mới đọc hoặc thay đổi dữ liệu; ghi audit với cả subject và actor.

Nếu bất kỳ bước bắt buộc nào không hoàn tất, hành động phải **không được thực thi**. Lỗi không truy xuất được chính sách có thể dẫn đến phản hồi lỗi dịch vụ; không nên khẳng định người dùng cố tình vượt quyền nếu nguyên nhân thực sự là hệ thống không đánh giá được.

## 6. Ví dụ quyết định quyền bằng TypeScript

Ví dụ sau tập trung vào logic authorization. Giả định các đối tượng đầu vào `actor` và `delegation` đã được xác minh ở lớp bảo mật, `membership`, `report` và trạng thái grant đã được tải từ phía server. **Không dùng type của TypeScript thay cho việc xác minh token hoặc kiểm tra dữ liệu lúc chạy**.

```ts
type Action = "report.read" | "report.export" | "report.share";
type Role = "viewer" | "analyst" | "owner";

type VerifiedActor = {
  serviceId: string;
  allowedToCallDelegatedReportsApi: boolean;
};

type VerifiedDelegation = {
  subjectUserId: string;
  actorServiceId: string;
  tenantId: string;
  audience: string;
  actions: ReadonlySet<Action>;
  reportIds: ReadonlySet<string>;
  expiresAtMs: number;
  grantId: string;
};

type Membership = {
  userId: string;
  tenantId: string;
  role: Role;
  active: boolean;
};

type Report = {
  id: string;
  tenantId: string;
  ownerId: string;
  state: "ready" | "archived";
  classification: "internal" | "restricted";
};

type Decision = { effect: "ALLOW" | "DENY"; reason: string };

const roleGrants: Record<Role, ReadonlySet<Action>> = {
  viewer: new Set(["report.read"]),
  analyst: new Set(["report.read", "report.export"]),
  owner: new Set(["report.read", "report.export", "report.share"]),
};

function deny(reason: string): Decision {
  return { effect: "DENY", reason };
}

function authorizeDelegatedReport(input: {
  actor: VerifiedActor;
  delegation: VerifiedDelegation;
  membership: Membership | null;
  report: Report | null;
  action: Action;
  nowMs: number;
  grantStillActive: boolean;
}): Decision {
  const {
    actor, delegation, membership, report, action,
    nowMs, grantStillActive,
  } = input;

  // Actor thực phải có quyền gọi đường delegated.
  if (!actor.allowedToCallDelegatedReportsApi) {
    return deny("ACTOR_NOT_PERMITTED");
  }
  if (actor.serviceId !== delegation.actorServiceId) {
    return deny("ACTOR_MISMATCH");
  }
  if (delegation.audience !== "reports-api") {
    return deny("WRONG_AUDIENCE");
  }
  if (nowMs >= delegation.expiresAtMs || !grantStillActive) {
    return deny("DELEGATION_EXPIRED_OR_REVOKED");
  }

  // Phạm vi delegate phải khớp cả action lẫn đối tượng.
  if (!delegation.actions.has(action)) {
    return deny("ACTION_OUTSIDE_DELEGATION");
  }
  if (!report || !delegation.reportIds.has(report.id)) {
    return deny("RESOURCE_OUTSIDE_DELEGATION");
  }
  if (report.tenantId !== delegation.tenantId) {
    return deny("TENANT_OUTSIDE_DELEGATION");
  }

  // Xét quyền hiện tại của user được đại diện trong chính tenant đó.
  if (
    !membership ||
    !membership.active ||
    membership.userId !== delegation.subjectUserId ||
    membership.tenantId !== report.tenantId
  ) {
    return deny("SUBJECT_MEMBERSHIP_INVALID");
  }
  if (!roleGrants[membership.role].has(action)) {
    return deny("SUBJECT_LACKS_ACTION");
  }

  // Chính sách bổ sung trên resource (ABAC và ownership).
  if (action === "report.export") {
    if (report.state !== "ready") return deny("REPORT_NOT_READY");
    if (report.classification === "restricted") {
      return deny("EXPORT_RESTRICTED");
    }
  }
  if (action === "report.share" && report.ownerId !== membership.userId) {
    return deny("ONLY_OWNER_MAY_SHARE");
  }

  return { effect: "ALLOW", reason: "DELEGATION_AND_POLICY_VALID" };
}
```

Ví dụ minh họa không tự xác minh chữ ký, khóa công khai, issuer, tình trạng thu hồi token, trạng thái tài khoản service hay hiệu lực chính sách xuyên suốt một giao dịch. Các kiểm tra đó thuộc lớp xác thực, quản lý grant, chính sách và thực thi. Một ứng dụng thực tế cũng phải hạn chế action lạ ở ranh giới API, thay vì tin giá trị ép kiểu từ request thành `Action`.

### Phân tích kết quả

Giả sử Lan là `analyst` đang active tại tenant A; R-17 thuộc A, là `internal` và ở trạng thái `ready`. Grant cho `pdf-service` chỉ có action `report.read` trên R-17 trong 5 phút.

| Yêu cầu | Kết quả | Nguyên nhân |
| --- | --- | --- |
| `pdf-service` đọc R-17 khi grant còn hiệu lực | **ALLOW** | Actor đúng, action đúng, report đúng và Lan có quyền |
| `pdf-service` xuất R-17 với cùng grant | **DENY** | `report.export` ngoài phạm vi đã cấp, dù role Lan có thể export |
| `pdf-service` đọc R-18 cũng thuộc A | **DENY** | Grant chỉ cho R-17 |
| `pdf-service` đọc R-99 thuộc B | **DENY** | Vượt tenant và resource |
| Dịch vụ khác dùng grant của `pdf-service` | **DENY** | Actor không khớp |
| `pdf-service` đọc R-17 sau khi grant bị thu hồi | **DENY** | Grant không còn hiệu lực |
| `pdf-service` đọc R-17 sau khi Lan bị xóa membership A | **DENY** | Lan không còn quyền gốc |

Việc Lan có `report.export` **không** làm grant `report.read` mở rộng thành `report.export`. Ngược lại, nếu grant ghi `report.export` nhưng Lan không có quyền export trên R-17, kết quả cũng phải là Deny.

## 7. Multi-hop delegation và các tác vụ chạy nền

Một yêu cầu có thể đi qua nhiều bước:

```text
Lan -> Web App -> BFF -> Reports Service -> Export Worker
```

Nếu mỗi service chỉ gắn một header `X-User-Id: user-42` rồi chuyển tiếp, service sau không thể biết header có được cấp bởi nguồn tin cậy hay đã bị thay đổi. Ngoài ra, mỗi service có thể vô tình truyền tiếp một token có phạm vi rộng cho thành phần không cần sử dụng.

Những nguyên tắc cần áp dụng:

- **Không tự động truyền mọi quyền qua chuỗi service.** Mỗi hop phải được phép gọi service đích theo đúng action và phạm vi; token hoặc grant phải được phát hành/trao đổi phù hợp với audience đích.
- **Giảm quyền khi chuyển tiếp.** Nếu dịch vụ Reports cần đọc R-17 để tạo PDF, Export Worker không nên nhận quyền sửa dự án hoặc đọc mọi báo cáo.
- **Giữ dấu vết chuỗi actor.** Audit cần biết Lan đã khởi tạo, BFF đã chuyển việc, Export Worker đã thực hiện. Không được thay thế hoàn toàn danh tính actor bằng danh tính Lan.
- **Quy định rõ ủy quyền chuyển tiếp.** Một actor được ủy quyền không mặc nhiên có quyền tiếp tục cấp quyền cho actor khác.

### Khi job chạy sau vài giờ

Tác vụ nền tạo ra khó khăn về thời gian: Lan có thể bị thu hồi membership, báo cáo bị chuyển tenant, hoặc grant hết hạn trong lúc job còn chờ.

Đối với tác vụ nhạy cảm, có thể lưu **job ID, người khởi tạo, actor dự kiến, resource, action và tham chiếu đến grant**; đến lúc chạy thì lấy bằng chứng phù hợp và **đánh giá lại những quyền cần còn hiệu lực**. Tránh lưu access token dài hạn trong queue, log hoặc nội dung job mà nhiều hệ thống có thể đọc.

Nếu sản phẩm cho phép “đã chấp thuận tác vụ thì vẫn hoàn tất sau khi người dùng rời hệ thống”, đó phải là chính sách nghiệp vụ **được thiết kế rõ**, với giới hạn quyền, thời hạn, cơ chế thu hồi và log. Không coi job là tài khoản hệ thống có toàn quyền để vượt ranh giới tenant.

Khi thao tác kéo dài, cân nhắc kiểm tra lại quyền trước thời điểm đọc dữ liệu hoặc ghi kết quả. Đối với thuộc tính dễ đổi như owner, tenant hay trạng thái báo cáo, dùng giao dịch hoặc điều kiện cập nhật để tránh việc dữ liệu thay đổi sau lần kiểm tra quyền ban đầu.

## 8. Những lỗi bảo mật thường gặp

| Lỗi thiết kế | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Tin `onBehalfOfUserId` từ JSON request | Client chỉ định bất kỳ người dùng nào để bị đại diện | Suy subject từ bằng chứng đã được server xác minh |
| Chỉ xác thực token của service | Service có thể đọc toàn bộ tenant bằng quyền kỹ thuật | Kiểm tra cả subject, grant, action, resource và context |
| Tin scope là toàn bộ quyết định | Đọc tài nguyên mà subject không còn có quyền | Kiểm tra quyền đối tượng, tenant và điều kiện mới nhất |
| Dùng token không giới hạn audience | Token gửi nhầm sang API khác vẫn được chấp nhận | Kiểm tra audience đúng dịch vụ nhận |
| Không gắn grant với actor | Actor khác có thể tái sử dụng ủy quyền | Ràng buộc actor, xác thực actor thực và hạn chế phát tán token |
| Grant chỉ định tenant nhưng truy vấn không lọc tenant | IDOR/BOLA: đọc dữ liệu tenant khác | Truy vấn theo tenant và kiểm tra resource thực |
| Dùng role hoặc tenant do client khai báo | Giả mạo membership hoặc quyền | Đọc membership từ kho tin cậy |
| Dùng lại grant sau khi bị thu hồi | Quyền vẫn có hiệu lực ngoài ý muốn | Kiểm tra trạng thái, thời hạn, cơ chế thu hồi phù hợp |
| Cho ủy quyền đi qua nhiều service không giới hạn | Quyền bị mở rộng qua các hop | Yêu cầu ủy quyền chuyển tiếp rõ, giảm phạm vi mỗi hop |
| Job chạy với tài khoản toàn quyền | Các tác vụ nền vượt chính sách người dùng | Gắn task với subject, action, resource và kiểm tra lại quyền |
| Audit chỉ có user hoặc chỉ có service | Không biết ai thực sự đã thao tác | Ghi cả subject, actor và chuỗi ủy quyền khi cần |

Lưu ý phân biệt **delegation** với **impersonation**. Việc kỹ thuật viên hỗ trợ “đăng nhập như khách hàng” có thể làm mất dấu danh tính thật nếu chỉ ghi username khách hàng. Hệ thống hỗ trợ nên thể hiện rõ ai là actor, đang đại diện cho ai, được phép làm action nào và vì sao được cấp quyền, kèm quy trình phê duyệt và kiểm toán thích hợp.

## 9. Kiểm toán và quản lý grant

Mỗi lần đánh giá delegated subject nên có khả năng giải thích được quyết định **ALLOW/DENY** mà không ghi thông tin bí mật. Một bản ghi audit có thể gồm:

```json
{
  "actorId": "pdf-service",
  "delegatedSubjectId": "user-42",
  "tenantId": "tenant-A",
  "action": "report.read",
  "resourceType": "report",
  "resourceId": "R-17",
  "delegationGrantId": "grant-981",
  "decision": "ALLOW",
  "reasonCode": "DELEGATION_AND_POLICY_VALID",
  "correlationId": "req-784"
}
```

Ngoài các trường trên, hệ thống có thể lưu thời điểm, phiên bản policy và các actor trung gian theo nhu cầu điều tra. **Không ghi bearer token, mật khẩu, khóa bí mật hoặc nội dung dữ liệu nhạy cảm** vào log. Lý do chi tiết nên phục vụ kiểm toán ở server; phản hồi client không cần tiết lộ sự tồn tại của tài nguyên ngoài quyền.

Grant cũng có vòng đời: được cấp, sử dụng, hết hạn, thu hồi. Hệ thống nên xác định ai được cấp hoặc thu hồi grant, thay đổi quyền nào làm grant mất hiệu lực, cách phát hiện sử dụng bất thường và phạm vi dữ liệu audit được giữ lại.

### Các bài kiểm thử thiết yếu

| Test | Thay đổi một yếu tố | Kỳ vọng |
| --- | --- | --- |
| 1 | Actor đúng, subject có quyền, grant hợp lệ và đúng R-17 | **ALLOW** |
| 2 | Thay actor thành service khác | **DENY** |
| 3 | Thay resource thành R-18 ngoài grant | **DENY** |
| 4 | Thay tenant của resource sang B | **DENY** |
| 5 | Thay action `report.read` thành `report.export` ngoài scope | **DENY** |
| 6 | Thu hồi membership của subject | **DENY** |
| 7 | Grant hết hạn hoặc bị thu hồi | **DENY** |
| 8 | Subject vẫn có role nhưng resource bị phân loại `restricted` và action là export | **DENY** theo policy |
| 9 | Không lấy được trạng thái grant do lỗi hệ thống | **Không thực thi**, phản hồi lỗi phù hợp |
| 10 | Gọi API trực tiếp bằng header `X-User-Id` giả | **DENY** nếu không có bằng chứng hợp lệ |
| 11 | Gọi qua BFF, worker, API bulk hoặc đường tải file | **Cùng chính sách** cho cùng action và resource |

Nên kiểm thử **điểm vào thật của server**, không chỉ hàm `authorizeDelegatedReport`. Cần xác nhận khi Deny, service không gửi dữ liệu, không tạo file chứa dữ liệu bị cấm, không phát sự kiện làm việc tiếp và không ghi thay đổi một phần ngoài quyền.

## 10. Bài tập tình huống

Ứng dụng doanh nghiệp có tenant A và B. Minh là `editor` của tenant A, được xem và sửa tài liệu D-10 thuộc A nhưng **không có quyền xóa**. Minh cấp cho `summarizer-service` quyền `document.read` trên **D-10** để tạo bản tóm tắt trong 10 phút.

Hãy xác định actor, delegated subject, action, resource và quyết định trong từng yêu cầu:

| Tình huống | Quyết định và giải thích |
| --- | --- |
| `summarizer-service` đọc D-10 trong thời hạn | **ALLOW** nếu Minh còn quyền đọc và các điều kiện khác hợp lệ |
| `summarizer-service` sửa D-10 | **DENY**: Minh có quyền sửa nhưng grant chỉ có `document.read` |
| `summarizer-service` đọc D-11 cũng thuộc A | **DENY**: ngoài phạm vi tài nguyên của grant |
| `summarizer-service` đọc D-20 thuộc B | **DENY**: ngoài grant và sai tenant |
| `summarizer-service` xóa D-10 | **DENY**: ngoài grant và Minh cũng không có quyền xóa |
| Service khác dùng lại grant của `summarizer-service` | **DENY**: actor không khớp |
| Job bắt đầu khi grant còn hạn nhưng thực thi sau 15 phút | **Không thực thi** nếu không có bằng chứng ủy quyền mới, hợp lệ |
| Minh bị thu hồi membership A trước khi job đọc D-10 | **DENY** theo chính sách yêu cầu quyền hiện tại của Minh |

**Câu hỏi mở:** Nếu `summarizer-service` cần gọi thêm `search-service` để đọc từng đoạn của D-10, cần cấp quyền thế nào?

Hướng xử lý: xác định actor mới và audience mới; chỉ cho phép action đọc các đoạn cần thiết thuộc D-10, trong tenant A và thời hạn ngắn; xác minh quyền chuyển tiếp nếu có; giữ thông tin Minh là delegated subject và ghi audit chuỗi xử lý. Không chuyển toàn bộ token có quyền rộng hay chấp nhận `userId` tự khai qua header.

## Ghi nhớ

**Delegated subject** giúp mô hình hóa quyền khi một thực thể thực hiện công việc **thay mặt** một thực thể khác. Quyết định authorization phải xét **đồng thời** danh tính actor đã xác thực, người được đại diện, bằng chứng và phạm vi ủy quyền, action, resource, tenant và context. Chỉ cấp `ALLOW` khi mọi điều kiện cần thiết đều hợp lệ; nếu thiếu hoặc không xác minh được thì không thực thi. Thực thi tại server, giới hạn quyền tối thiểu, quản lý vòng đời grant và audit cả actor lẫn delegated subject là những biện pháp thiết yếu để tránh vượt quyền khi ủy quyền qua API, microservice và tác vụ nền.
