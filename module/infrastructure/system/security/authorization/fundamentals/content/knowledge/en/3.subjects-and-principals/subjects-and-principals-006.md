# Impersonated subject — Chủ thể được đại diện trong phân quyền

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích **impersonated subject** là gì và phân biệt **người thực sự thao tác (actor)** với **người mà hệ thống đang hành động thay (effective subject)**.
2. Phân biệt impersonation có kiểm soát với đăng nhập thông thường, ủy quyền (delegation) và hành vi giả mạo danh tính trái phép.
3. Mô tả cách xét quyền bằng **subject, action, resource, context** khi có phiên đại diện, kết hợp RBAC, ABAC, quyền đối tượng và tenant.
4. Thiết kế kiểm tra phía server để không vượt quyền của actor, của người được đại diện hoặc phạm vi phiên đại diện.
5. Thiết kế audit trail và kiểm thử chống giả mạo, leo thang đặc quyền, truy cập chéo tenant và thực thi thao tác nhạy cảm.

## 1. Impersonated subject là ai?

Trong authorization, **impersonated subject** là **danh tính đích được sử dụng làm chủ thể hiệu lực** khi một người hoặc dịch vụ khác thực hiện hành động thay cho danh tính đó. Tính năng này thường được gọi là *impersonation*, *act as* hoặc *switch user*.

Ví dụ trong ứng dụng hỗ trợ khách hàng nhiều doanh nghiệp:

- Nhân viên hỗ trợ **An** đăng nhập bằng tài khoản riêng, cần tái hiện lỗi hiển thị mà khách hàng **Bình** gặp phải.
- Hệ thống cho phép An mở **phiên đại diện cho Bình** trong thời gian giới hạn để xem những ticket Bình được phép xem.
- Khi đọc ticket `TK-42`, **actor** là An, nhưng **effective subject** được dùng để xét quyền đọc ticket có thể là Bình.
- Server vẫn phải giữ bằng chứng rằng **An là người thực sự yêu cầu**. Không được ghi nhận hành động như thể Bình tự đăng nhập và thao tác.

Điểm phân biệt cốt lõi: **impersonated subject không phải người đã chứng minh quyền sở hữu phiên đăng nhập hiện tại**. Đây là danh tính mà một actor đã xác thực được phép đại diện theo chính sách tường minh.

### Các khái niệm dễ nhầm

| Khái niệm | Ý nghĩa trong tình huống trên | Có thể dùng để cấp quyền gì? |
| --- | --- | --- |
| **Authenticated principal** | Danh tính có bằng chứng xác thực trong phiên hiện tại: **An** | Chứng minh ai thực sự kết nối, kiểm tra quyền bắt đầu/sử dụng impersonation |
| **Actor / original subject** | Bên thực sự khởi tạo thao tác: **An** | Kiểm tra có được thực hiện hành động *act as* hay không; gắn audit |
| **Impersonated / effective subject** | Danh tính mà thao tác được thực hiện thay: **Bình** | Kiểm tra quyền nghiệp vụ của Bình trên ticket |
| **Action** | `ticket.read` | Xác định chính xác thao tác đang xin phép |
| **Resource** | Ticket `TK-42` thuộc tenant `T-A` | Xác định đối tượng và phạm vi cần bảo vệ |
| **Context** | Phiên đại diện còn hạn, tenant khớp, yêu cầu có phê duyệt, mức xác thực bổ sung hợp lệ | Hạn chế thời điểm, mục đích, phạm vi và điều kiện cho phép |

Từ **principal** thường chỉ thực thể được xác thực, nhưng cách đặt tên ở từng thư viện và giao thức có thể khác. Một token truyền xuống dịch vụ có thể mang danh tính hiệu lực của Bình; vì vậy thiết kế phải **giữ riêng danh tính actor gốc** qua toàn bộ chuỗi dịch vụ, không dựa vào một trường `userId` mơ hồ để đoán ai thực sự thực hiện thao tác.

### Impersonation khác delegation thế nào?

| Cơ chế | Bản chất | Điểm cần kiểm tra |
| --- | --- | --- |
| Đăng nhập thông thường | An hành động với tư cách chính An | Chính sách dành cho An |
| **Impersonation được phê duyệt** | An được phép hành động *như Bình* trong một phạm vi nhất định | Quyền *act as* của An **và** quyền nghiệp vụ của Bình **và** phạm vi phiên |
| **Delegation / on-behalf-of** | Bình chủ động hoặc theo quy trình cho An/dịch vụ một tập quyền được ủy thác | Bằng chứng ủy quyền, scope, thời hạn và chính sách của cả các bên |
| Giả mạo trái phép | An tự nhận mình là Bình bằng cách sửa header/token/ID hoặc chiếm phiên | Phải bị từ chối; đây là lỗ hổng xác thực hoặc phân quyền |

Thuật ngữ trong thực tế có thể chồng lấn: một số nền tảng gọi luồng ủy quyền là impersonation hoặc ngược lại. Điều quan trọng là **mô hình niềm tin và điều kiện cấp quyền đã định nghĩa**, không chỉ tên API.

## 2. Vì sao hệ thống cần impersonated subject?

Các trường hợp hợp lý gồm:

- **Hỗ trợ kỹ thuật:** tái hiện trải nghiệm và kiểm tra lỗi quyền hiển thị cho người dùng.
- **Vận hành thay theo quy trình:** nhân viên có phê duyệt xử lý một thao tác giới hạn khi khách hàng không tự thực hiện được.
- **Quy trình quản trị có kiểm soát:** quản trị viên kiểm tra chính sách theo góc nhìn thành viên khác trong phạm vi tổ chức.
- **Dịch vụ hành động thay người dùng:** một job hoặc service dùng quyền đại diện có scope rõ ràng để thực hiện công việc đã được ủy thác.

Nhu cầu hỗ trợ không có nghĩa là mọi thao tác của tài khoản đích đều được phép. Ví dụ nhân viên hỗ trợ có thể được xem giao diện ticket của Bình nhưng **không** được đổi mật khẩu, bật API token, xóa dữ liệu, chuyển tiền, cấp quyền quản trị hoặc xem bí mật nhạy cảm chỉ vì đang ở chế độ *act as*.

Một cách thiết kế an toàn là **định nghĩa danh sách thao tác được phép trong phiên đại diện** và từ chối các hành động ngoài danh sách. Các hành động đặc quyền, đặc biệt những hành động không thể đảo ngược hoặc tạo thêm quyền, nên có chính sách riêng hoặc yêu cầu quy trình phê duyệt bổ sung.

## 3. Công thức ra quyết định khi có phiên đại diện

Với yêu cầu trực tiếp, hệ thống đánh giá:

~~~text
authorize(subject, action, resource, context) -> Permit / Deny
~~~

Với impersonation, ít nhất cần **hai lớp quyết định**, cộng với ranh giới của phiên:

~~~text
1. actor được phép impersonate target trong ngữ cảnh này?
2. target được phép thực hiện action trên resource này?
3. phiên impersonation cho phép action/resource/context này?

Permit cuối cùng = (1) AND (2) AND (3)
~~~

Điều kiện này là mô hình **giao quyền giao nhau (intersection)** phù hợp với luồng hỗ trợ có giới hạn. Một số sản phẩm có mô hình *delegated rights* khác, nhưng phải biểu diễn ngoại lệ đó thành policy được duyệt và kiểm thử riêng; không tự động lấy **hợp** hai tập quyền của An và Bình.

### Ví dụ cụ thể

Giả sử:

- **An** có role `support_agent` và membership `active` tại tenant `T-A`.
- **Bình** là người dùng `active` thuộc `T-A`, là owner của ticket `TK-42`.
- Có yêu cầu hỗ trợ `CASE-19` đã được phê duyệt; An đã hoàn tất xác thực bổ sung.
- Phiên đại diện cho Bình chỉ cho phép `ticket.read` đối với **ticket thường** trong `T-A`, còn hạn 15 phút.

| Yêu cầu của An trong phiên đại diện | Quyết định | Giải thích |
| --- | --- | --- |
| Đọc `TK-42` thuộc Bình, tenant `T-A`, phân loại thường | **Permit** | Actor hợp lệ, Bình được đọc và scope phiên cho phép |
| Sửa `TK-42` | **Deny** | Scope chỉ có `ticket.read` |
| Đọc `TK-99` thuộc tenant `T-B` | **Deny** | Vượt phạm vi tenant |
| Đọc `TK-77` của người khác mà Bình không được xem | **Deny** | Target không có quyền trên resource |
| Đọc ticket nhạy cảm của Bình | **Deny** | Loại tài nguyên nằm ngoài scope của phiên |
| Đọc `TK-42` sau khi phiên hết hạn | **Deny** | Ngữ cảnh không còn thỏa mãn |
| Thực hiện `user.role.grant` | **Deny** | Không nằm trong danh sách hành động cho phép |

Ngay cả khi An có quyền quản trị rộng, phiên “xem như Bình” vẫn cần được giới hạn theo chính sách của phiên. Ngược lại, nếu Bình có quyền xem một ticket nhưng An không được phép tạo phiên đại diện, cũng phải **Deny**.

### Không gộp hai danh tính vào một `userId`

Mô hình request hữu ích:

~~~json
{
  "authenticatedActorId": "user-an",
  "effectiveSubjectId": "user-binh",
  "impersonationSessionId": "imp-7f2",
  "tenantId": "T-A",
  "action": "ticket.read",
  "resourceId": "TK-42"
}
~~~

Đây là biểu diễn **ngữ cảnh nội bộ sau khi server đã xác minh**, **không phải** JSON mà client được phép tự khai để có quyền. Chỉ `resourceId` hoặc mã phiên opaque có thể đến từ request; các danh tính, scope và trạng thái phê duyệt phải được lấy từ phiên đăng nhập và kho tin cậy.

## 4. Vòng đời của một phiên impersonation an toàn

~~~mermaid
flowchart TD
    A["Actor đăng nhập bằng tài khoản thật"] --> B["Yêu cầu đại diện cho target"]
    B --> C["Kiểm tra role, tenant, lý do, phê duyệt và step-up"]
    C --> D{"Được phép khởi tạo?"}
    D -->|Không| E["Từ chối và ghi audit"]
    D -->|Có| F["Server tạo phiên ngắn hạn có scope rõ ràng"]
    F --> G["Actor gọi API kèm mã phiên"]
    G --> H["Server xác minh actor, target, TTL, thu hồi và scope"]
    H --> I["Resolve resource và kiểm tra quyền của effective subject"]
    I --> J{"Permit cuối cùng?"}
    J -->|Không| E
    J -->|Có| K["Thực thi action trong phạm vi cho phép"]
    K --> L["Audit actor + target + resource + kết quả"]
    L --> M["Kết thúc/hết hạn/thu hồi phiên"]
~~~

### Bước 1 — Bắt đầu phiên

Server xác thực **actor thực** và kiểm tra quyền tạo phiên đại diện. Một policy ví dụ có thể yêu cầu:

1. Actor là nhân viên hỗ trợ đang hoạt động tại **đúng tenant**.
2. Target tồn tại, đang hoạt động và thuộc tenant đã được phê duyệt.
3. Có ticket hỗ trợ gắn mục đích rõ ràng, trạng thái cho phép thao tác và phê duyệt thích hợp.
4. Actor vừa hoàn thành bước xác thực bổ sung nếu rủi ro yêu cầu.
5. Scope chỉ gồm `ticket.read`, tenant `T-A`, tài nguyên có phân loại thường; hết hạn ngắn.

Không nên triển khai `POST /impersonate?userId=...` theo kiểu ai đăng nhập cũng có thể chọn bất kỳ tài khoản nào. API khởi tạo phải kiểm tra *ai có quyền impersonate ai, để làm gì, trong phạm vi nào*.

### Bước 2 — Duy trì danh tính gốc

Server phát hành **phiên/credential đại diện riêng** hoặc lưu trạng thái phiên ở server, có liên kết bất biến đến actor, target, tenant, scope, thời điểm hết hạn và mã quy trình phê duyệt. Token nên được ký/xác minh, giới hạn đối tượng nhận (*audience*) và mục đích sử dụng; nếu dùng mã phiên opaque, trạng thái và thu hồi phải được kiểm tra từ kho tin cậy.

Không dùng mật khẩu của Bình, không chia sẻ access token đăng nhập thật của Bình, không sửa tùy tiện claim `sub` và bỏ mất actor gốc. Nếu hệ thống sử dụng luồng token exchange/on-behalf-of, cần bảo đảm các claim thể hiện được **cả actor lẫn effective subject** theo định dạng được hỗ trợ và ràng buộc scope đúng dịch vụ.

### Bước 3 — Kiểm tra quyền cho từng request

Với mỗi request trong phiên:

- Xác minh principal đăng nhập vẫn chính là actor đã được cấp phiên.
- Kiểm tra phiên đại diện chưa hết hạn/chưa bị thu hồi và không đổi actor, target, tenant hoặc scope.
- Tải membership/trạng thái actor và target theo yêu cầu về tính cập nhật của chính sách.
- Resolve resource từ dữ liệu phía server; kiểm tra quan hệ owner và tenant thực.
- Đánh giá quyền nghiệp vụ của **effective subject** với action/resource/context.
- Đánh giá thêm scope của phiên và các điều kiện giới hạn riêng; **deny by default** nếu bất kỳ điều kiện bắt buộc nào thiếu.

**Không chỉ kiểm tra quyền ở lúc tạo phiên.** Quyền của Bình, trạng thái tenant, nội dung tài nguyên hoặc quyền của An có thể thay đổi trong khi phiên còn hạn.

### Bước 4 — Kết thúc và thu hồi

Người dùng phải có thao tác **Thoát chế độ đại diện** rõ ràng. Giao diện nên hiển thị trạng thái “Đang thao tác thay Bình”, actor thực và tenant liên quan, tránh thao tác nhầm. Server hỗ trợ kết thúc phiên chủ động, thu hồi khi đóng ticket/phê duyệt bị hủy hoặc actor/target mất quyền, và tự hết hạn theo TTL.

Việc chỉ đổi biểu tượng trên UI hoặc xóa trạng thái JavaScript **không đủ** để thu hồi một phiên còn hợp lệ tại server.

## 5. Ví dụ TypeScript: hai lớp authorization tại server

Đây là ví dụ giản lược cho sản phẩm hỗ trợ ticket. Policy cố ý **chỉ cho đọc ticket thường do target sở hữu**, với actor là support agent thuộc đúng tenant và phiên đã được phê duyệt. Các hàm truy cập database và xác minh phiên ở tầng HTTP được thể hiện sau.

~~~ts
type Actor = { id: string; authenticated: boolean };
type Target = { id: string; status: "active" | "disabled" };

type Membership = {
  userId: string;
  tenantId: string;
  role: "support_agent" | "member" | "admin";
  status: "active" | "suspended";
};

type Ticket = {
  id: string;
  tenantId: string;
  ownerId: string;
  classification: "normal" | "sensitive";
};

type ImpersonationSession = {
  id: string;
  actorId: string;
  targetId: string;
  tenantId: string;
  approvedCaseId: string;
  approved: boolean;
  revoked: boolean;
  expiresAtMs: number;
  allowedActions: readonly string[];
};

type Decision =
  | { effect: "Permit"; policy: string }
  | { effect: "Deny"; reason: string };

type ImpersonationRequest = {
  actor: Actor;
  target: Target;
  actorMembership: Membership | null;
  targetMembership: Membership | null;
  session: ImpersonationSession;
  action: string;
  resource: Ticket;
  nowMs: number; // Thời gian do server cung cấp.
};

function authorizeImpersonatedTicketRead(
  input: ImpersonationRequest
): Decision {
  const {
    actor, target, actorMembership, targetMembership,
    session, action, resource, nowMs
  } = input;
  const deny = (reason: string): Decision => ({ effect: "Deny", reason });

  // Lớp 1: actor có thể sử dụng phiên impersonation này?
  if (!actor.authenticated || actor.id !== session.actorId) {
    return deny("INVALID_ACTOR");
  }
  if (session.targetId !== target.id ||
      !session.approved || !session.approvedCaseId ||
      session.revoked || nowMs >= session.expiresAtMs) {
    return deny("INVALID_IMPERSONATION_SESSION");
  }
  if (!actorMembership ||
      actorMembership.userId !== actor.id ||
      actorMembership.tenantId !== session.tenantId ||
      actorMembership.status !== "active" ||
      actorMembership.role !== "support_agent") {
    return deny("ACTOR_CANNOT_IMPERSONATE");
  }

  // Lớp 2: phiên có cho phép đúng action/resource/tenant không?
  if (action !== "ticket.read" ||
      !session.allowedActions.includes(action)) {
    return deny("ACTION_OUT_OF_SCOPE");
  }
  if (resource.tenantId !== session.tenantId ||
      resource.classification !== "normal") {
    return deny("RESOURCE_OUT_OF_SCOPE");
  }

  // Lớp 3: effective subject có được đọc ticket này không?
  if (target.status !== "active" ||
      !targetMembership ||
      targetMembership.userId !== target.id ||
      targetMembership.tenantId !== resource.tenantId ||
      targetMembership.status !== "active") {
    return deny("TARGET_HAS_NO_ACCESS");
  }
  if (resource.ownerId !== target.id) {
    return deny("TARGET_NOT_OWNER");
  }

  return { effect: "Permit", policy: "support.impersonated-ticket-read.v1" };
}
~~~

Đây là một **ví dụ policy cụ thể**, không phải quy tắc chung rằng mọi hệ thống đều chỉ cho support xem ticket do target sở hữu. Nếu ứng dụng có cơ chế chia sẻ ticket, thay điều kiện owner bằng policy đọc ticket thực tế của target; vẫn phải giữ ranh giới actor và phiên đại diện.

### Handler resolve dữ liệu từ server

~~~ts
async function getTicketAsUser(request: Request, ticketId: string) {
  // Các hàm requireActor, db và response helpers là mã minh họa.
  const actor = await requireActor(request);
  const sessionId = await getImpersonationSessionId(request);
  const session = await db.findImpersonationSession(sessionId);
  if (!session) return forbidden();

  // Không cho client chỉ định hoặc tự thay actorId/targetId.
  if (session.actorId !== actor.id) return forbidden();

  const [target, actorMembership, targetMembership, resource] =
    await Promise.all([
      db.findUser(session.targetId),
      db.findMembership(actor.id, session.tenantId),
      db.findMembership(session.targetId, session.tenantId),
      db.findTicketById(ticketId)
    ]);

  if (!target || !resource) return notFound();

  const decision = authorizeImpersonatedTicketRead({
    actor: { id: actor.id, authenticated: true },
    target,
    actorMembership,
    targetMembership,
    session,
    action: "ticket.read",
    resource,
    nowMs: Date.now()
  });

  await recordAuthorizationAudit({
    actorId: actor.id,
    effectiveSubjectId: target.id,
    impersonationSessionId: session.id,
    tenantId: session.tenantId,
    action: "ticket.read",
    resourceId: resource.id,
    decision: decision.effect
  });

  if (decision.effect !== "Permit") return forbidden();
  return ok(toSafeTicketView(resource));
}
~~~

Trong sản phẩm thực, `db.findImpersonationSession` phải xác minh tính hợp lệ của credential/mã phiên; `requireActor` phải dùng danh tính từ cơ chế xác thực tin cậy. Các ràng buộc quan trọng như phê duyệt, step-up và scope nên được **xác minh khi tạo phiên** và kiểm tra lại khi sử dụng nếu chúng có thể bị thu hồi. Với hành động ghi, cần kiểm soát race condition (*time-of-check/time-of-use*) bằng transaction, version hoặc điều kiện cập nhật phù hợp. Không lấy `targetId` hoặc `actorRole` từ body làm cơ sở cấp quyền.

Ví dụ trả `forbidden()` để dễ đọc; triển khai có thể dùng `404` để tránh tiết lộ tài nguyên tồn tại. Dù chọn phản hồi nào, không đưa tên người sở hữu, tenant hoặc chi tiết policy nhạy cảm ra client khi bị từ chối.

## 6. Kiểm soát thêm cho dữ liệu, tenant và dịch vụ nền

### 6.1. Chặn truy cập ngang và chéo tenant

Trong ứng dụng multi-tenant, một actor là support của `T-A` không được đổi `targetId` sang người thuộc `T-B`. Tương tự, dù Bình được đại diện trong `T-A`, ID một ticket thuộc `T-B` cũng không được truy cập. Kiểm tra:

~~~text
actorMembership.tenantId == session.tenantId
targetMembership.tenantId == session.tenantId
resource.tenantId == session.tenantId
~~~

Ba quan hệ phải dựa trên dữ liệu tin cậy. Đừng coi tenant trong URL hay tên tổ chức trên giao diện là chứng cứ.

Lỗi **Broken Object Level Authorization (BOLA/IDOR)** có thể xảy ra nếu server chỉ kiểm tra quyền mở phiên, sau đó chấp nhận mọi `ticketId`. Cần đánh giá quyền của target **trên từng đối tượng**.

### 6.2. Danh sách, tìm kiếm và xuất dữ liệu

Nếu một phiên impersonation cho phép `ticket.read`, API danh sách chỉ nên trả những ticket mà **target được đọc và phiên cho phép**. Áp bộ lọc quyền trước khi phân trang, đếm, tìm kiếm hoặc xuất dữ liệu. Ví dụ policy chỉ cho ticket thường do target sở hữu:

~~~sql
SELECT t.id, t.subject, t.status
FROM tickets AS t
WHERE t.tenant_id = :verified_session_tenant_id
  AND t.owner_id = :verified_target_user_id
  AND t.classification = 'normal'
ORDER BY t.created_at DESC
LIMIT :page_size OFFSET :offset;
~~~

Truy vấn chỉ minh họa điều kiện đối tượng; trước khi chạy, server vẫn phải xác nhận actor, target, phiên và action. Không nên dùng `WHERE tenant_id = :client_tenant_id` hoặc tải mọi ticket rồi lọc ở trình duyệt.

Với export hoặc job nền, phải xét rõ **ai là actor, target là ai, scope nào áp dụng và ai được tải kết quả**. Service account có quyền truy cập database rộng không được tự động bỏ qua ràng buộc phiên. Nếu job chạy sau khi phiên hết hạn, policy cần quy định dứt khoát có được tiếp tục hay hủy; với dữ liệu nhạy cảm nên tái đánh giá quyền tại thời điểm đọc/xuất.

### 6.3. Thao tác gây thay đổi hoặc nâng quyền

Các endpoint `user.changePassword`, `role.grant`, `apiKey.create`, `billing.refund` hoặc `document.share` cần policy riêng. Không suy ra quyền viết từ quyền đọc, cũng không cho phép actor dùng phiên đại diện để tự cấp quyền cho mình. Với hành động khó đảo ngược, có thể yêu cầu chủ tài khoản thực hiện trực tiếp hoặc một quy trình phê duyệt có dấu vết độc lập.

### 6.4. Caching và các phiên liên tiếp

Một kết quả Permit dành cho actor An đại diện Bình không được tái sử dụng cho actor khác, target khác hoặc tenant khác. Nếu có cache quyết định, khóa cache cần bao gồm các yếu tố ảnh hưởng đến policy (actor, target, action, resource, tenant, phiên, phiên bản/quyền) và có cơ chế hết hạn/thu hồi. Cũng phải xác định rõ khi nào các phiên đăng nhập thông thường, phiên impersonation và session của nhân viên hỗ trợ được hủy.

## 7. Audit: ghi ai thực sự làm gì thay ai

Audit trail là phần bắt buộc trong thiết kế thực tế vì impersonation khiến người dùng hiệu lực khác với người thực hiện hành động.

Một bản ghi phù hợp có thể chứa:

~~~json
{
  "event": "authorization.decision",
  "requestId": "req-4dd",
  "actorId": "user-an",
  "effectiveSubjectId": "user-binh",
  "impersonationSessionId": "imp-7f2",
  "tenantId": "T-A",
  "action": "ticket.read",
  "resourceType": "ticket",
  "resourceId": "TK-42",
  "decision": "Permit",
  "policyId": "support.impersonated-ticket-read.v1",
  "supportCaseId": "CASE-19",
  "time": "2026-11-28T10:00:00Z"
}
~~~

Mốc thời gian và ID chỉ mang tính minh họa. Tùy yêu cầu quản trị, hệ thống còn có thể ghi actor đã được xác thực theo phương thức nào, phiên do ai phê duyệt, thời điểm bắt đầu/kết thúc và lý do thu hồi. Không ghi access token, cookie, mật khẩu, mã OTP hay nội dung ticket nhạy cảm vào log.

Phải phân biệt **“Bình tự xem ticket”** và **“An xem ticket thay Bình”** trong cả audit, điều tra sự cố và khi cần giải trình với khách hàng. Nếu tất cả sự kiện đều ghi `userId=Bình`, hệ thống sẽ mất khả năng truy vết hành vi của nhân viên hỗ trợ.

Audit cần bao phủ cả: yêu cầu tạo phiên **được phép/bị từ chối**, sử dụng phiên để đọc/ghi, lỗi đánh giá policy, kết thúc và thu hồi. Log nên có bảo vệ tính toàn vẹn, kiểm soát quyền truy cập và thời hạn lưu trữ phù hợp với yêu cầu tổ chức.

## 8. Các lỗi bảo mật thường gặp

| Lỗi | Hậu quả | Cách phòng tránh |
| --- | --- | --- |
| Cho client truyền `X-User-Id` rồi tin đó là chủ thể | Mạo danh tùy ý, có thể đọc dữ liệu người khác | Chỉ tin thông tin xác thực và phiên do server xác minh |
| Chỉ kiểm tra role support khi **bắt đầu** impersonation | Quyền đã thu hồi vẫn tiếp tục dùng trong phiên | Kiểm tra trạng thái phiên và thuộc tính cần thiết mỗi request |
| Bỏ qua quyền của target trên resource | Actor nhìn thấy cả dữ liệu mà target không được xem | Kết hợp kiểm tra *act as*, quyền target và scope phiên |
| Dùng quyền actor **hoặc** quyền target | Leo thang đặc quyền nhờ lấy hợp hai tập quyền | Dùng policy kết hợp chặt, có quy tắc ưu tiên và mặc định từ chối |
| Tin `tenantId`/`ownerId` do client gửi | Vượt ranh giới tenant và sở hữu | Resolve resource, membership và quan hệ từ server |
| Cho mọi hành động trong phiên | Đổi mật khẩu, tạo key, cấp quyền hoặc xóa dữ liệu | Danh sách action cho phép và hạn chế thao tác nhạy cảm |
| Không lưu actor gốc trong token/log | Không thể xác định ai thực hiện thao tác | Ghi actor và effective subject riêng xuyên suốt các dịch vụ |
| Dùng phiên không giới hạn thời gian hoặc không thu hồi | Lạm dụng quyền khi mục đích hỗ trợ đã kết thúc | TTL ngắn, thu hồi, giới hạn phiên và kiểm tra khi dùng |
| Ẩn nút UI nhưng API không kiểm tra | Có thể gọi trực tiếp API để vượt giới hạn | Enforcement bắt buộc tại server cho mọi endpoint |
| Chuyển quyền đại diện vô kiểm soát sang job/webhook | Tiếp tục xử lý sau khi phiên hết hạn hoặc mất phạm vi | Ràng buộc scope và chính sách cho từng tác vụ nền |

**Confused deputy** cũng là một rủi ro đáng chú ý: dịch vụ có quyền kỹ thuật rộng bị lừa sử dụng quyền của mình theo yêu cầu của actor không có thẩm quyền. Ví dụ dịch vụ export có khả năng đọc mọi tenant nhưng nhận `targetId` tùy ý và bỏ qua phiên đại diện. Cách xử lý là kiểm tra quyền ở ranh giới nghiệp vụ, gắn đúng nguồn gốc actor và scope vào lệnh, và không dùng quyền kỹ thuật của dịch vụ thay cho quyết định authorization.

## 9. Bài tập tình huống và kiểm thử

Xét hệ thống ticket có ba tenant `T-A`, `T-B` và `T-C`.

**Dữ liệu:**

- An là support agent `active` của `T-A`.
- Bình là thành viên `active` của `T-A`, sở hữu ticket `TK-1` (normal) và `TK-2` (sensitive).
- Chi là thành viên `active` của `T-A`, sở hữu `TK-3` (normal).
- Dung là thành viên `active` của `T-B`, sở hữu `TK-4` (normal).
- An có phiên đại diện Bình `IMP-1`: đã được phê duyệt, chỉ cho `ticket.read` đối với tài nguyên normal tại `T-A`, chưa hết hạn.

| Ca kiểm thử | Expected | Điều kiện cần xác minh |
| --- | --- | --- |
| An qua `IMP-1` đọc `TK-1` | **Permit** | Actor hợp lệ, target sở hữu, scope và tenant phù hợp |
| An qua `IMP-1` đọc `TK-2` | **Deny** | Ticket sensitive nằm ngoài scope |
| An qua `IMP-1` đọc `TK-3` | **Deny** | Bình không sở hữu ticket |
| An qua `IMP-1` đọc `TK-4` | **Deny** | Cross-tenant |
| An qua `IMP-1` sửa `TK-1` | **Deny** | Scope thiếu `ticket.update` |
| An đổi `targetId` trên request thành Chi | **Deny** | Actor không thể thay target đã gắn với phiên |
| Người khác dùng mã `IMP-1` để đọc `TK-1` | **Deny** | Actor không khớp phiên |
| An đọc `TK-1` sau khi `IMP-1` hết hạn | **Deny** | TTL không hợp lệ |
| An đọc `TK-1` sau khi membership support bị suspended | **Deny** | Quyền actor không còn hiệu lực |
| An đọc `TK-1` sau khi Bình bị disabled | **Deny** | Target không còn hợp lệ |
| An đọc `TK-1` sau khi `IMP-1` bị revoked | **Deny** | Phiên không còn hợp lệ |

**Câu hỏi thực hành:**

1. Nếu API đọc chi tiết chặn `TK-3` nhưng API danh sách vẫn trả `TK-3`, lớp nào đã thiếu kiểm soát?
2. Nếu chỉ có trường `userId=Bình` trong audit, đội an ninh có xác định được ai thực sự đọc `TK-1` không? Cần bổ sung gì?
3. Nếu một service nội bộ nhận `X-Effective-User: Bình` từ client và tự dùng quyền database của mình để truy vấn, lỗ hổng nằm ở đâu?
4. Nếu muốn cho An xem một ticket của Chi do Chi chia sẻ hợp lệ cho Bình, nên sửa thiết kế thế nào?
5. Nếu quyền của Bình bị thu hồi trong khi job export đang chạy, hệ thống nên đưa ra quyết định gì và kiểm tra tại thời điểm nào?

**Gợi ý đáp án:**

1. Điểm thực thi quyền của **list/search** chưa áp dụng cùng điều kiện resource; phải lọc theo phạm vi được phép trước phân trang, đếm và trả kết quả.
2. Không. Cần ghi rõ **actorId=An**, **effectiveSubjectId=Bình**, mã phiên và thông tin action/resource/decision.
3. Client đã được phép điều khiển danh tính hiệu lực mà không có credential và policy đáng tin; đây có thể dẫn đến impersonation trái phép và confused deputy.
4. Định nghĩa quyền đọc target trên cơ sở **owner hoặc quan hệ chia sẻ thực** trong tenant; vẫn cần phiên impersonation hợp lệ và scope cho ticket đó.
5. Cần chính sách rõ ràng về thu hồi giữa chừng: thường không tiếp tục đọc/xuất dữ liệu vượt quyền hiện tại; kiểm tra tại bước truy xuất dữ liệu và trước khi phát hành kết quả, dùng cơ chế đồng bộ thích hợp cho tác vụ dài.

Trong kiểm thử tự động, ngoài việc so sánh `Permit/Deny`, hãy kiểm tra **ảnh hưởng thực tế**: request bị từ chối không đọc/ghi dữ liệu ngoài quyền; export không chứa ticket bị cấm; audit có đủ **actor và effective subject**; phiên hết hạn không được tái sử dụng. Kiểm tra cả gọi API trực tiếp không qua giao diện.

## 10. Ghi nhớ

**Impersonated subject là danh tính được đại diện, không phải bằng chứng người đó tự thao tác.** Một yêu cầu impersonation an toàn phải giữ riêng **actor thật** và **effective subject**, đồng thời trả lời ba câu hỏi: **actor được phép đại diện ai**, **target được phép làm gì với resource**, và **phiên đại diện đang cho phép phạm vi nào**. Quyết định quyền ở server, tenant và quyền cấp đối tượng, thời hạn/thu hồi, audit và kiểm thử phải áp dụng cho mọi đường truy cập. Chỉ một **Permit cuối cùng rõ ràng** mới cho phép thực thi; trường hợp thiếu dữ liệu hoặc kiểm tra thất bại phải **deny by default**.
