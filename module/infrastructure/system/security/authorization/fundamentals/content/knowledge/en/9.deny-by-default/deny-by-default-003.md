# Không phụ thuộc default framework: thiết kế Deny by Default chủ động

Một hệ thống quản lý tài liệu dùng framework web với bộ lọc đăng nhập tại một số endpoint. Lập trình viên thêm API `GET /api/documents/:id/export`, nghĩ rằng framework sẽ tự áp dụng kiểm tra quyền giống API `GET /api/documents/:id`. Thực tế, tuyến mới không được gắn bộ lọc authorization; người dùng chỉ cần đăng nhập đã tải được tài liệu ngoài phạm vi mình quản lý.

Lỗi xảy ra vì hệ thống **ngầm tin hành vi mặc định của framework**. Cơ chế bảo mật có thể phụ thuộc cách khai báo route, thứ tự middleware, module được gắn, annotation, plugin hoặc cấu hình từng môi trường. Chỉ cần một đường gọi bỏ qua những cơ chế đó, nguyên tắc phân quyền có thể mất hiệu lực.

**Deny by default (mặc định từ chối)** yêu cầu hệ thống chỉ thực hiện hành động khi có **quyết định ALLOW hợp lệ và được thực thi**. Để bảo đảm nguyên tắc này, cần thiết kế quy tắc và điểm thực thi tường minh; không giả định rằng framework đang dùng sẽ tự động bảo vệ toàn bộ ứng dụng.

Trong module authorization, cần phân biệt:

- **Authentication:** xác thực người gọi là ai.
- **Authorization:** người đó được làm *action* nào, trên *resource* nào, trong *context* nào.
- **Enforcement:** server kiểm tra kết quả và ngăn hành động khi không có đủ căn cứ cho phép.

Một framework có cơ chế yêu cầu đăng nhập mặc định vẫn có thể **không tự kiểm tra quyền trên đối tượng hoặc tenant**. Người dùng đã đăng nhập vẫn có thể xem tài liệu của người khác nếu API chỉ kiểm tra session.

## 1. “Default framework” là gì và vì sao không thể xem là chính sách bảo mật?

Một framework có thể cung cấp nhiều thiết lập mặc định: cho phép truy cập route nếu không gắn middleware, yêu cầu đăng nhập cho một nhóm route, trả lỗi khi annotation thiếu, tự động đăng ký controller hoặc tạo endpoint từ cấu hình.

Những hành vi đó **không đồng nghĩa với chính sách authorization của sản phẩm**.

| Điều có thể thay đổi | Rủi ro nếu tin vào mặc định | Cách thiết kế chủ động |
| --- | --- | --- |
| Route không gắn security middleware | Endpoint mới được truy cập ngoài ý muốn | Mọi API nhạy cảm đi qua một điểm thực thi bắt buộc |
| Thứ tự middleware/filter | Handler chạy trước hoặc nằm ngoài lớp kiểm tra | Quy định thứ tự, kiểm thử request thật và kiểm kê route |
| Decorator/annotation kế thừa | Controller hoặc method mới không được áp quy tắc như dự kiến | Khai báo action cụ thể và kiểm thử cả nhánh thừa kế |
| Framework/plugin tự đăng ký endpoint | Đường API mới không có policy | Kiểm kê endpoint; chỉ cho phép những route đã phân loại |
| Thiếu policy cho action mới | Hệ thống tự suy diễn hoặc bỏ qua | **Không có chính sách ALLOW ⇒ DENY** |
| Môi trường dev/test/prod khác nhau | Test pass vì security bị tắt hoặc dùng mock rộng quyền | Kiểm thử cấu hình triển khai thực tế |
| Nâng cấp phiên bản framework/plugin | Semantics route hoặc middleware đổi | Kiểm tra thay đổi hành vi và chạy security regression test |
| API ngoài HTTP truyền thống | GraphQL, WebSocket, job hoặc tải file bỏ qua bộ lọc REST | Kiểm soát trên **mọi điểm vào thực hiện action** |

**Điều cần xác minh từ framework cụ thể** là cách route, filter và security được cấu hình; đừng tự khẳng định tất cả framework đều “allow by default” hoặc đều “deny by default”. Bài học này không phụ thuộc một framework hay phiên bản nào: **chính sách sản phẩm phải tường minh và tự chứng minh được bằng kiểm thử**.

## 2. Deny by Default phải áp dụng ở nhiều tầng

Xét một quyết định:

```text
authorize(subject, action, resource, context) -> ALLOW | DENY
```

Dù API chỉ có hai kết quả trả về cho bước thực thi, bộ máy policy có thể có trạng thái nội bộ khác như `NotApplicable` (không có quy tắc áp dụng) hoặc `Indeterminate` (không đánh giá được). Chỉ **ALLOW/PERMIT cuối cùng hợp lệ** mới được tiếp tục.

| Tầng | Câu hỏi | Nguyên tắc từ chối |
| --- | --- | --- |
| **Định tuyến** | Endpoint/method nào được công bố? | Không có route hoặc route chưa được đăng ký theo cơ chế bảo vệ ⇒ không chạy handler nhạy cảm |
| **Xác thực** | Danh tính có đáng tin? | Không xác thực được ⇒ không coi người gọi là chủ thể có quyền |
| **Quyết định policy** | Subject có action này không? | Không tìm thấy quyền ALLOW, thiếu rule hoặc policy từ chối ⇒ DENY |
| **Quyền đối tượng** | Action được phép trên resource *cụ thể* không? | Sai ID, owner, sharing hoặc tenant ⇒ DENY |
| **Điều kiện ngữ cảnh** | Trạng thái, thời điểm, độ nhạy cảm có hợp lệ? | Không đạt điều kiện bắt buộc ⇒ DENY |
| **Thực thi** | PEP nhận và áp dụng được kết quả cùng nghĩa vụ không? | Chưa có ALLOW hoặc không thực hiện được nghĩa vụ bắt buộc ⇒ không thực thi |
| **Dữ liệu đi ra** | Response, export, log hoặc cache có lộ dữ liệu ngoài quyền không? | Chỉ phát dữ liệu đã được cấp phép và lọc đúng phạm vi |

Khái niệm **Policy Decision Point (PDP)** là nơi đưa ra quyết định. **Policy Enforcement Point (PEP)** là nơi buộc tuân thủ quyết định đó. Framework có thể hỗ trợ việc gắn PEP vào route nhưng **hệ thống phải đảm bảo PEP tồn tại tại đúng lối vào** và không có đường tắt đi vòng qua nó.

### Ba tình huống khác nhau nhưng cùng không được cho phép

1. **Explicit Deny:** chính sách cấm `document.export` cho tài liệu `restricted`.
2. **Implicit Deny:** không có rule nào cho phép `viewer` thực hiện `document.update`.
3. **Không thể đánh giá:** dịch vụ membership hoặc PDP không khả dụng, không biết người gọi có quyền hay không.

Trường hợp thứ ba cần **fail closed**: không thực hiện action. Có thể trả lỗi hệ thống phù hợp như `503`, thay vì luôn trả `403` và ghi nhầm rằng người dùng chắc chắn thiếu quyền. Điều quan trọng là **không chuyển lỗi thành ALLOW**.

## 3. Phân loại đường truy cập: public là ngoại lệ được định nghĩa

Deny by default **không có nghĩa cấm mọi API công khai**. Trang đăng nhập, tài liệu công khai hoặc kiểm tra sức khỏe cơ bản có thể cần truy cập không đăng nhập. Nhưng trạng thái public phải được **quyết định có chủ đích**, với phạm vi và dữ liệu giới hạn.

Ví dụ bảng khai báo route:

| Phương thức và đường dẫn | Phân loại | Policy |
| --- | --- | --- |
| `GET /public/help` | Public rõ ràng | Chỉ nội dung trợ giúp đã công bố |
| `POST /auth/login` | Public entrypoint | Kiểm soát đầu vào, rate limit và cơ chế xác thực |
| `GET /api/tenants/:tenantId/documents/:id` | Protected | `document.read` trên đúng ID và tenant |
| `PATCH /api/tenants/:tenantId/documents/:id` | Protected | `document.update` trên đúng ID và tenant |
| `POST /api/tenants/:tenantId/documents/:id/export` | Protected | `document.export` và chính sách dữ liệu |
| `POST /api/tenants/:tenantId/members/:id/role` | Protected, nhạy cảm cao | `member.role.change`, không tự nâng quyền |
| Route mới chưa phân loại | **Không được thực thi** | Yêu cầu khai báo public/protected trước khi mở |

Để tránh trường hợp “quên gắn guard” biến endpoint thành public, nên dùng **cơ chế đăng ký route có chủ đích**: nhóm public riêng, nhóm protected đăng ký qua helper bắt buộc khai báo action, và quy tắc kiểm tra inventory khi thêm API.

Một route không khớp có thể trả `404`. Nhưng **404 do không có route** khác với việc policy quyết định từ chối; nếu ai đó thêm route mới trước fallback mà không có PEP, chính fallback không còn bảo vệ được route ấy. Vì vậy cần kết hợp thiết kế đăng ký route với kiểm thử tất cả endpoint đã công bố.

### Không nhầm CORS, CSRF và authentication với authorization

- **CORS** điều chỉnh việc trình duyệt cho JavaScript ở origin khác đọc response; nó **không chứng minh người gọi có quyền trên resource**. Client ngoài trình duyệt vẫn có thể gửi request.
- **CSRF protection** ngăn một lớp request ngoài ý muốn dùng phiên của người dùng; nó **không quyết định** user đó được sửa tài liệu nào.
- **Authentication middleware** xác thực token/session; nó không mặc nhiên biết user có `document.export` đối với D-20 hay không.
- **Frontend route guard/ẩn nút** cải thiện trải nghiệm; request trực tiếp tới API vẫn phải được kiểm tra tại server.

Cả bốn cơ chế có thể cần thiết, nhưng chúng **không thay thế** kiểm tra authorization.

## 4. Ví dụ lỗi: tin route guard tự được áp dụng

Giả sử một framework cho phép khai báo route dưới dạng middleware:

```ts
// Ví dụ SAI về mặt thiết kế, tên hàm minh họa.
router.get("/api/documents/:id", authenticate, readDocument);

// Lập trình viên thêm route export nhưng quên guard.
// Nếu framework cho đăng ký route không kèm guard, endpoint bị mở:
router.post("/api/documents/:id/export", exportDocument);
```

Ngay cả khi có `authenticate` trên route export, handler vẫn có thể sai nếu chỉ dựa vào role toàn cục:

```ts
// VẪN SAI: authenticated editor không đồng nghĩa được export mọi tài liệu.
async function unsafeExport(req: Request) {
  const user = await authenticate(req);
  if (user.role !== "editor") return forbidden();

  const document = await documents.findById(req.params.id);
  return download(document); // Chưa kiểm tra action export, tenant và ID.
}
```

Hãy xét hai loại lỗi tách biệt:

- **Lỗi gắn enforcement:** handler không hề chạy qua PEP.
- **Lỗi chính sách:** PEP có chạy nhưng đánh giá chưa đủ subject/action/resource/context.

Deny by default yêu cầu xử lý **cả hai**, không thể chỉ sửa cấu hình framework.

### Bảo vệ đăng ký route bằng hợp đồng bắt buộc

Ví dụ dưới đây dùng **TypeScript pseudocode độc lập framework**. Ý tưởng chính là **tất cả protected route đều được đăng ký qua một API yêu cầu action hợp lệ**, thay vì mỗi handler tự nhớ thêm decorator.

```ts
type Action = "document.read" | "document.update" | "document.export";

type ProtectedRoute = {
  method: "GET" | "PATCH" | "POST";
  path: string;
  action: Action;
};

const documentRoutes: readonly ProtectedRoute[] = [
  {
    method: "GET",
    path: "/tenants/:tenantId/documents/:id",
    action: "document.read",
  },
  {
    method: "PATCH",
    path: "/tenants/:tenantId/documents/:id",
    action: "document.update",
  },
  {
    method: "POST",
    path: "/tenants/:tenantId/documents/:id/export",
    action: "document.export",
  },
];

// Pseudocode: SecureRouter và các helper là abstraction của ứng dụng.
for (const route of documentRoutes) {
  secureRouter.register(route.method, route.path, async (request) => {
    const principal = await authenticate(request);
    if (!principal) return unauthorized();

    // Path tenantId chỉ là lựa chọn từ client.
    const member = await loadVerifiedMembership(
      principal.id,
      request.params.tenantId,
    );
    if (!member || !member.active) return forbidden();

    // Nạp tài nguyên theo tenant đã được xác minh.
    const resource = await documents.findOne({
      id: request.params.id,
      tenantId: member.tenantId,
    });
    if (!resource) return notFound();

    let decision: Decision;
    try {
      const objectGrant = await loadVerifiedGrant(
        principal.id,
        resource.id,
        resource.tenantId,
      );
      decision = decide({
        member,
        action: route.action,
        resource,
        objectGrant,
      });
    } catch (error) {
      await reportPolicyEvaluationFailure(error);
      return serviceUnavailable(); // Fail closed.
    }

    if (decision !== "ALLOW") return forbidden();

    // Handler theo action chỉ chạy SAU khi đã ALLOW.
    return performAuthorizedAction(request, route.action, resource, member);
  });
}

// Route ngoài danh mục không được chạy handler nhạy cảm.
secureRouter.fallback(() => notFound());
```

Cần giữ **invariant kiến trúc**: các module API nhạy cảm chỉ được phép đăng ký qua `secureRouter`; phương thức đăng ký trực tiếp khác phải bị giới hạn bằng quy ước mã, review và kiểm tra tự động. `fallback()` chỉ giải quyết request **chưa khớp route**, không thể ngăn một lập trình viên vô tình thêm handler bypass ở router khác.

Trong hệ thống thật, `performAuthorizedAction` còn phải kiểm tra dữ liệu đầu vào, chỉ nhận các field được phép sửa, bảo vệ transaction/version khi ghi và thực hiện những nghĩa vụ bắt buộc như audit hoặc masking trước khi phát dữ liệu. Ví dụ pseudocode không thay thế triển khai cụ thể của một framework.

## 5. Policy tường minh: không có ALLOW thì DENY

Ngoài việc gắn PEP cho mọi route, bản thân bộ máy policy cũng phải có **quy tắc mặc định từ chối**.

Một ma trận quyền RBAC ví dụ:

| Action | viewer | editor | manager |
| --- | :---: | :---: | :---: |
| `document.read` | ✓ | ✓ | ✓ |
| `document.update` | — | ✓ | ✓ |
| `document.export` | — | — | ✓ |
| `document.share` | — | — | ✓ |

Đây là quyền cơ sở. Quyết định cuối cùng còn phải thỏa điều kiện:

- Subject có membership hợp lệ **trong tenant của resource**.
- Action là hành động **được nhận diện và đăng ký**.
- Chủ thể có quyền theo role đối với action.
- Subject có quyền **trên đối tượng cụ thể**, ví dụ ownership hoặc grant hợp lệ.
- Trạng thái và thuộc tính nhạy cảm của resource đáp ứng chính sách ABAC.
- Không tồn tại quy tắc cấm ưu tiên.
- Nếu bắt buộc phải mask hoặc audit, PEP có khả năng thực thi nghĩa vụ đó.

Đoạn TypeScript sau minh họa **chính sách thuần**, không dựa vào default của framework:

```ts
type Role = "viewer" | "editor" | "manager";
type Action =
  | "document.read"
  | "document.update"
  | "document.export"
  | "document.share";

type Member = {
  userId: string;
  tenantId: string;
  role: Role;
  active: boolean;
};

type Document = {
  id: string;
  tenantId: string;
  ownerId: string;
  state: "draft" | "locked" | "archived";
  classification: "internal" | "restricted";
};

type Grant = {
  documentId: string;
  userId: string;
  actions: ReadonlySet<Action>;
};

type Decision = "ALLOW" | "DENY";

const roleGrants: Record<Role, ReadonlySet<Action>> = {
  viewer: new Set(["document.read"]),
  editor: new Set(["document.read", "document.update"]),
  manager: new Set([
    "document.read",
    "document.update",
    "document.export",
    "document.share",
  ]),
};

const actions = new Set<string>([
  "document.read", "document.update",
  "document.export", "document.share",
]);

function decide(input: {
  member: Member | null;
  action: string;
  resource: Document | null;
  objectGrant: Grant | null;
}): Decision {
  const { member, action, resource, objectGrant } = input;

  // Không được tự coi action lạ hoặc thiếu thông tin là ALLOW.
  if (!member || !member.active || !resource) return "DENY";
  if (!actions.has(action)) return "DENY";
  if (member.tenantId !== resource.tenantId) return "DENY";

  // Kiểm tra quyền role ở runtime, không chỉ dựa vào TypeScript type.
  const roleActions = roleGrants[member.role];
  if (!roleActions?.has(action as Action)) return "DENY";

  const isOwner = resource.ownerId === member.userId;
  const isGranted =
    objectGrant?.documentId === resource.id &&
    objectGrant.userId === member.userId &&
    objectGrant.actions.has(action as Action);

  if (!isOwner && !isGranted) return "DENY";

  if (action === "document.update" && resource.state !== "draft") {
    return "DENY";
  }
  if (action === "document.export" &&
      resource.classification === "restricted") {
    return "DENY";
  }

  return "ALLOW";
}
```

Những điểm cần nhận ra:

1. Hàm trả `DENY` từ **nhánh không khớp mặc định**; không có câu lệnh `return "ALLOW"` cho action chưa biết.
2. Role phù hợp vẫn **không vượt qua tenant** hay quyền theo đối tượng.
3. Việc là owner không tự bỏ qua điều kiện trạng thái hoặc classification.
4. Action mới phải được bổ sung tường minh vào **danh sách action, ma trận và các tuyến thực thi**.
5. Các dữ liệu `member`, `resource` và `objectGrant` phải được xác minh từ server. Không nhận chúng trực tiếp từ JSON phía client.

Trong code minh họa, kiểu dữ liệu `string` cho `action` được dùng có chủ ý để cho thấy một giá trị lạ ở runtime vẫn bị DENY. Types của TypeScript **không xác thực dữ liệu ở runtime**.

### Không che giấu lỗi hệ thống bằng một nhánh cho phép

Giả sử PDP hoặc database báo lỗi mạng. Đây không phải lý do “cho qua để hệ thống không gián đoạn”.

```ts
// SAI: lỗi đánh giá quyền dẫn đến cấp quyền.
try {
  return await policy.evaluate(request);
} catch {
  return "ALLOW";
}
```

Cách phù hợp:

```ts
try {
  const decision = await policy.evaluate(request);
  if (decision !== "ALLOW") return forbidden();
  return executeProtectedAction();
} catch (error) {
  await reportPolicyEvaluationFailure(error);
  return serviceUnavailable(); // Không execute protected action.
}
```

Lỗi tải policy khác với việc policy trả `DENY` thực sự, vì vậy cần ghi nhận mã lý do và giám sát riêng. Nhưng cả hai đều không được dẫn đến thực thi hành động thiếu căn cứ cấp phép.

## 6. Những nơi framework guard thường bị bỏ sót

Hệ thống có thể bảo vệ tốt HTTP controller nhưng vẫn có nhiều đường khác để thực hiện cùng action.

| Đường vào | Ví dụ sai sót | Enforcement cần có |
| --- | --- | --- |
| REST controller | Quên decorator `@Authorize` khi thêm route | Guard bắt buộc, action mapping và object-level check |
| GraphQL resolver | Query đầu vào đã kiểm tra, nested resolver đọc thêm dữ liệu người khác | Đánh giá field/resource tại resolver hoặc lớp truy xuất |
| WebSocket event | Chỉ xác thực kết nối ban đầu, cho gọi mọi event | Kiểm tra action và resource trên từng event nhạy cảm |
| RPC/gRPC | Service nội bộ tin rằng “đã ở private network” là đủ | Xác thực actor và quyền action trên resource |
| Bulk API | Chỉ kiểm tra một ID đại diện cho cả lô | Đánh giá từng đối tượng hoặc điều kiện truy vấn có ràng buộc quyền |
| File/static storage | API chặn download nhưng object URL hoặc CDN còn công khai | Bảo vệ cấp URL và đường tải, giới hạn thời hạn và phạm vi |
| Background job/cron | Worker dùng service account có toàn quyền | Gắn actor/subject, tenant, action và quyền đã ủy quyền |
| Admin/support endpoint | Trang không hiển thị cho người thường nhưng API vẫn gọi được | Chính sách quản trị tường minh, scope, audit |
| Search/list/autocomplete | API chi tiết an toàn nhưng danh sách trả mọi record | Lọc theo tenant và quyền đối tượng **trong truy vấn** |
| Import/export/report | Dữ liệu được xuất qua luồng không gọi endpoint đọc thông thường | Policy riêng theo action export và tập resource thực |
| Cache hoặc snapshot | Payload quyền cao được dùng lại cho người quyền thấp | Cache key và kiểm tra quyền/phạm vi trước khi trả |
| Internal webhook | Tin header chứa `userId`, `role` hoặc `tenantId` tự khai | Xác thực nguồn, ràng buộc actor và quyền của tác vụ |

**Một action phải có chính sách nhất quán dù nó được kích hoạt từ trình duyệt, SDK, queue hay service khác.** Không được coi đường gọi nội bộ là phép miễn authorization chỉ vì nó không đi qua middleware của web framework.

### API danh sách và dữ liệu dẫn xuất

Nếu một người có `document.read` trên D-10 nhưng không có quyền trên D-20, response của `GET /api/documents` phải chỉ chứa tập tài liệu người ấy được phép đọc. Không nên truy vấn tất cả rồi ẩn bằng frontend. Cần kiểm soát thêm số lượng, pagination, filter, tên file và metadata để tránh rò rỉ ngoài quyền.

Tương tự, một service được phép xem một báo cáo không đương nhiên được xuất hàng nghìn bản ghi hoặc nhận link tải file lâu dài. `document.read` và `document.export` cần được đánh giá riêng.

## 7. Framework đổi phiên bản hoặc cấu hình: cách giữ nguyên ranh giới quyền

Một thay đổi framework có thể làm thay đổi cách middleware gắn vào route, precedence giữa annotation, cách controller được đăng ký, hoặc cách plugin bảo mật diễn giải endpoint.

Vì thế, nâng cấp phải đi kèm việc **chứng minh lại những bất biến bảo mật**, không chỉ kiểm tra các trang chính vẫn hoạt động.

**Các bất biến có thể kiểm thử:**

- Route protected không thể chạy tới handler nếu chưa xác thực.
- Người đã xác thực nhưng thiếu policy ALLOW không thể chạy handler nhạy cảm.
- Route mới thiếu action mapping hoặc khai báo public được chấp thuận không được mở quyền.
- Mọi thao tác trên resource đều kiểm tra tenant và quyền đối tượng.
- Lỗi policy, membership hoặc obligation bắt buộc làm request **không thực thi**.
- Không một đường GraphQL, WebSocket, worker hoặc export nào làm lộ dữ liệu ngoài phạm vi.
- Môi trường production không bật cấu hình mock hoặc bypass của development.

**Không giả định** rằng một framework “secure by default” có thể thay thế kiểm thử đó. Một cơ chế bảo mật có thể bảo vệ rất tốt phần lớn route nhưng vẫn không tự hiểu quan hệ giữa tài khoản, dự án, tài liệu và tenant.

### Đối chiếu route inventory với chính sách

Một cách hữu ích là tạo inventory các endpoint thực tế mà ứng dụng đăng ký (dựa trên framework router) và so sánh với danh sách phân loại public/protected cùng action mapping:

```text
Registered endpoint                Classification  Action
GET  /public/help                  PUBLIC          -
GET  /api/documents/:id            PROTECTED       document.read
PATCH /api/documents/:id           PROTECTED       document.update
POST /api/documents/:id/export     PROTECTED       document.export
POST /api/members/:id/role         MISSING         <-- FAIL CI
```

Đối với endpoint mới bị thiếu phân loại, build hoặc kiểm tra CI nên **thất bại**, yêu cầu khai báo hành động và chính sách trước khi đưa vào vận hành. Chú ý method, wildcard, route alias, version prefix, route tạo động và route do plugin thêm để inventory không bỏ sót.

Không biến `PUBLIC` thành giá trị mặc định của bảng ánh xạ. Mỗi ngoại lệ public phải được xác nhận rằng **không tiết lộ hoặc thay đổi tài nguyên nhạy cảm**, ngay cả khi cho truy cập trước đăng nhập.

## 8. Kiểm thử khả năng từ chối: thay đổi một biến mỗi lần

Các test thành công của vai trò admin **không đủ** để chứng minh deny by default. Cần có test âm tính (negative tests) và các tình huống cấu hình thiếu/sai.

Giả sử An là `editor` ở tenant A, có quyền cập nhật D-10 nhưng chỉ đọc D-20. Bình có role `editor` trong tenant B và sở hữu D-30.

| Ca kiểm thử | Yêu cầu hoặc thay đổi | Kết quả mong đợi |
| --- | --- | --- |
| 1 | An đọc D-10, đúng quyền | ALLOW nếu điều kiện khác hợp lệ |
| 2 | An cập nhật D-20 chỉ được share quyền đọc | DENY |
| 3 | An đọc D-30 của tenant B | DENY |
| 4 | Viewer A gọi `document.update` | DENY |
| 5 | Editor A gọi action mới `document.bulkDelete` chưa có policy | DENY |
| 6 | Thêm protected endpoint mới nhưng không khai báo action | Registration/CI thất bại hoặc runtime không thực thi handler |
| 7 | Người dùng không đăng nhập gọi protected route | Không chạy handler; thường là 401 |
| 8 | PDP trả `NotApplicable` | Không thực thi |
| 9 | PDP timeout hoặc thiếu dữ liệu membership | Không thực thi; phản hồi lỗi phù hợp |
| 10 | Policy trả `PERMIT` kèm nghĩa vụ mask chưa hỗ trợ | Không phát dữ liệu nguyên bản |
| 11 | An tự sửa `tenantId`, `role`, `ownerId` trong body/header | Không thay đổi quyền; kiểm tra server vẫn DENY khi cần |
| 12 | An gọi export qua GraphQL, WebSocket hoặc worker | Phải có quyền export riêng trên đúng resource |
| 13 | Batch có D-10 hợp lệ và D-20 trái quyền | Không cập nhật D-20, theo chính sách batch |
| 14 | Cache chứa bản ghi do manager xem | Editor không nhận dữ liệu ngoài quyền |
| 15 | Thay đổi thứ tự middleware trong môi trường test | Test an toàn phát hiện đường bypass |
| 16 | Nâng cấp framework/plugin | Inventory và negative tests tiếp tục đạt |
| 17 | Tắt mock bypass của test trong production | Request không được tự động ALLOW |
| 18 | Quyền bị thu hồi hoặc tài liệu đổi tenant trong lúc thao tác | Không commit hành động trái chính sách nhất quán đã chọn |

Các kiểm thử nên gọi **endpoint thật**, kiểm tra response, dữ liệu database và các tác động phụ, thay vì chỉ unit test hàm `decide`. Một hàm policy đúng không bảo vệ endpoint **quên gọi** hàm đó.

### Test cho thao tác cập nhật đồng thời

Với action `document.update`, cần xét tình huống:

1. Server xác minh An được sửa D-10.
2. Quản lý thu hồi quyền của An hoặc chuyển D-10 sang tenant khác.
3. Request của An cố cập nhật dựa trên dữ liệu cũ.

Nếu hệ thống yêu cầu quyền được kiểm tra đến thời điểm commit, phải có chiến lược phù hợp: transaction, khóa hoặc phiên bản của dữ liệu quyền và resource, hoặc đánh giá lại trước khi ghi. Chỉ bảo vệ lúc mở request chưa chắc đủ.

### Giám sát và audit

Theo dõi các dấu hiệu liên quan mất enforcement: nhiều request tới endpoint không được mapping, tỉ lệ `DENY` bất thường, policy service timeout, actor dùng sai tenant, hoặc thao tác nhạy cảm được thực hiện nhưng không có quyết định policy tương ứng.

Một sự kiện audit có thể ghi:

```json
{
  "actorId": "user-An",
  "tenantId": "tenant-A",
  "action": "document.update",
  "resourceType": "document",
  "resourceId": "D-20",
  "decision": "DENY",
  "reasonCode": "OBJECT_ACCESS_DENIED",
  "policyVersion": "documents-v3",
  "correlationId": "req-901"
}
```

Audit giúp điều tra nhưng **không thay thế chặn request**. Không ghi mật khẩu, token, toàn bộ nội dung tài liệu hoặc dữ liệu riêng tư không cần thiết. Trong chính sách nhạy cảm, có thể cần audit là nghĩa vụ bắt buộc; khi không hoàn thành nghĩa vụ đó, PEP phải xử lý theo hợp đồng fail closed.

## 9. Bài tập tình huống: endpoint mới không đi qua guard

Ứng dụng quản lý khách hàng có ba role tại mỗi tenant:

- `viewer` được `customer.read` trên khách hàng đã được phân công.
- `sales` được `customer.read` và `customer.update` trên khách hàng đã được phân công.
- `manager` có thêm `customer.export` trên tập khách hàng thuộc nhóm quản lý.
- Mỗi tenant tách biệt. Không role nào ở tenant A tự có quyền trên tenant B.

Hai endpoint cũ được bảo vệ bằng middleware, trong đó `requireCustomerAction` là PEP nạp khách hàng, kiểm tra membership, tenant và quyền đối tượng từ server:

```ts
router.get("/customers/:id", requireLogin,
  requireCustomerAction("customer.read"), readCustomer);
router.patch("/customers/:id", requireLogin,
  requireCustomerAction("customer.update"), updateCustomer);
```

Một lập trình viên thêm route:

```ts
router.get("/exports/customers", exportAllCustomers);
```

Trong `exportAllCustomers`, code truy vấn bảng khách hàng theo `tenantId` do client gửi và trả CSV.

**Yêu cầu:**

1. Chỉ ra **ít nhất ba lỗ hổng** trong luồng export mới.
2. Nếu manager tenant A gọi export dữ liệu tenant B, server phải xử lý thế nào?
3. Thiết kế một cơ chế buộc tất cả route mới phải khai báo `PUBLIC` hoặc `PROTECTED + action`.
4. Đưa ra ba kiểm thử âm tính để ngăn lỗi xuất hiện trở lại.

### Gợi ý đáp án

**Ba lỗ hổng chính:** route export không gắn enforcement; không kiểm tra `customer.export` và phạm vi khách hàng theo nhóm; tin `tenantId` do client cung cấp. Nếu chỉ thêm `requireLogin` vẫn chưa đủ, vì người đã đăng nhập có thể export dữ liệu ngoài quyền.

**Manager tenant A yêu cầu tenant B:** **DENY hoặc không tiết lộ tài nguyên** vì không có membership/phạm vi hợp lệ ở B. Không thực thi truy vấn export theo tenant chỉ do client tự chọn.

**Cơ chế thiết kế:** tách danh mục route public đã duyệt; buộc protected route đăng ký qua wrapper cần action; PEP nạp membership và resource từ server; inventory toàn bộ route phải khớp với danh mục trong CI; mọi action thiếu policy ALLOW phải bị chặn.

**Ba test gợi ý:**
- Viewer A gọi export trên khách hàng của mình: **DENY** vì thiếu action export.
- Manager A gửi `tenantId=B`: **DENY**, không có bản CSV hoặc metadata B.
- Đăng ký route export khác mà không khai báo action/PEP: **CI hoặc route registration thất bại**, hoặc handler không được phép chạy.

Có thể kiểm thử thêm policy timeout, request trực tiếp qua SDK, query danh sách và bản xuất gồm khách hàng ngoài nhóm.

## Ghi nhớ

**Không phụ thuộc default framework** nghĩa là ứng dụng **chủ động thiết kế và kiểm chứng Deny by Default** từ đăng ký route đến kiểm tra policy và thực thi trên tài nguyên cụ thể. Framework có thể hỗ trợ middleware, annotation hay filter, nhưng sản phẩm phải bảo đảm mọi action nhạy cảm đều có điểm thực thi, policy không khớp không tạo ALLOW, và sự cố đánh giá quyền không làm mở truy cập. Cần kiểm tra đầy đủ subject–action–resource–context, tenant và quyền đối tượng, bảo vệ mọi API/worker/export, kiểm kê route và chạy negative tests mỗi khi thêm tính năng hoặc nâng cấp framework.
