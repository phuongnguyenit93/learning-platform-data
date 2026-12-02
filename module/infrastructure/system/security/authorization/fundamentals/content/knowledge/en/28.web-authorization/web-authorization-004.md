# View authorization: Kiểm soát quyền xem trang và dữ liệu trong ứng dụng web

Một ứng dụng quản lý báo cáo có trang `/tenants/alpha/reports/R42`. Khi người dùng đăng nhập, frontend hiển thị menu **Báo cáo** và nút **Xem chi tiết**. Nếu chỉ ẩn menu với người không đủ role mà server vẫn tải và trả báo cáo qua URL trực tiếp, một người dùng khác có thể đoán hoặc sao chép liên kết để đọc dữ liệu không được phép. Ở chiều ngược lại, server có thể từ chối API dữ liệu đúng cách nhưng template lại nhúng danh sách email, thông tin thanh toán hoặc kết quả prefetch không lọc vào HTML/JSON khởi tạo.

**View authorization** là quá trình quyết định **ai được truy cập một view (màn hình, trang, route hoặc giao diện nghiệp vụ)** và **chính xác dữ liệu, component, hành động nào được phép xuất hiện trong view đó**, dựa trên subject, action, resource và context. Mục tiêu không phải chỉ làm menu đẹp hay khóa route phía client; hệ thống phải **enforce các ranh giới bảo mật ở server**, từ lúc tải dữ liệu đến lúc dựng HTML, cung cấp JSON cho SPA và xử lý các action phát sinh.

Bài học thuộc chương **Web authorization** của module **SECURITY_AUTHORIZATION_FUNDAMENTALS**. Nội dung vận dụng phân biệt **authentication** với **authorization**, RBAC/ABAC, quyền trên đối tượng/trường dữ liệu, tenant isolation, server-side PEP, quản lý policy, kiểm toán và kiểm thử BOLA/IDOR. Chúng ta xem xét cùng một chính sách trong ứng dụng **server-rendered (MVC/SSR)** và **single-page application (SPA)**, nơi việc ẩn component không đủ bảo vệ dữ liệu.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **được truy cập trang** với **được xem dữ liệu trong trang**, **được thấy một control** và **được thực thi action**.
2. Thiết kế ma trận quyền cho route/view, tính năng và object/field theo tenant, role, ACL, trạng thái và context.
3. Thực thi quyền ở server khi **render view, load dữ liệu, tạo view model, trả JSON, prefetch và gọi API**.
4. Xây UI phản ánh permission để cải thiện trải nghiệm nhưng **không dùng UI làm enforcement cuối cùng**.
5. Nhận diện lộ dữ liệu từ SSR HTML, hydration payload, hidden inputs, client state, cache, route prefetch, fragment và GraphQL nested field.
6. Xử lý direct link, deep link, session hết hạn, tenant switching, role/ACL bị thu hồi, request chạy song song và fail closed.
7. Viết guard TypeScript, query SQL theo tenant/ACL, kiểm thử HTTP/render/UI và ma trận tấn công web authorization.

## 2. Chính xác “view” là gì?

Trong ngữ cảnh web, **view** có thể là template server, một trang React/Vue, route với data loader hoặc màn hình quản trị. Điểm chung: người dùng nhìn thấy **một kết quả giao diện được dựng từ dữ liệu ứng dụng**.

| Đối tượng | Ví dụ | Cần quyết định gì? |
|---|---|---|
| **Page / route** | `/reports` | User có được vào danh sách báo cáo không? |
| **Detail view** | `/reports/R42` | User có được xem **R42 thật** không? |
| **View model / DTO** | `{title, owner, metrics}` | User được nhận **những field** nào? |
| **UI component** | Nút `Approve`, tab `Payroll` | Có nên hiển thị affordance cho actor không? |
| **Action/API** | `POST /reports/R42/approve` | Server có cho phép **thực hiện** approve không? |
| **Fragment / embedded widget** | Report preview trong dashboard | Fragment có dùng lại permission của trang cha sai cách không? |
| **Navigation / link** | Menu `Admin`, đường dẫn tới job xuất file | User có được phát hiện/liệt kê lối vào chức năng không? |
| **Download / export** | `GET /exports/job-7/download` | User có quyền trên file và quyền tải không? |

**Trang được mở thành công không đồng nghĩa mọi dữ liệu và hành động trong trang đều được phép.** Một người có thể được xem dashboard tổng quan nhưng không được xem danh sách nhân sự; được đọc report nhưng không được export; được sửa title nhưng không có quyền thay owner. Trong một view có thể tồn tại **nhiều ranh giới authorization** khác nhau.

### Một ví dụ theo tenant

Giả sử An có các quyền:

| Tenant | Role | Quyền ví dụ | Tài nguyên |
|---|---|---|---|
| `alpha` | `report_editor` | `report:list`, `report:read`, `report:update` theo object policy | R42 thuộc An, R99 thuộc Bình |
| `beta` | `report_viewer` | `report:list`, `report:read` theo object policy | B17 chỉ đọc nếu ACL cho phép |
| `gamma` | Không có membership | Không có quyền | Không được xem dữ liệu gamma |

Đăng nhập thành công chỉ chứng minh identity An; menu **Báo cáo** có thể hiển thị vì An được `report:list` ở alpha. Nhưng direct link tới `/reports/R99` phải bị chặn nếu An không có object-level `report:read` trên R99, dù URL tồn tại và cả hai thuộc alpha.

## 3. Authentication, view-level và data-level authorization

Một request trang chi tiết cần đi qua các bước độc lập:

```text
Authentication:
  Ai là người gọi? Token/session hợp lệ không?

View-level authorization:
  Subject có permission view:report_details / report:read_view
  hoặc action trang theo catalog đã định nghĩa không?

Object-level authorization:
  Report được yêu cầu có thuộc đúng tenant, owner/ACL
  hoặc quan hệ được policy cho phép không?

Field-level authorization:
  Các trường nào của report được đưa vào DTO/HTML/JSON?

Action-level authorization:
  Nút Update/Approve/Export có hiện không?
  Nếu user tự gọi action API thì server có Permit thật không?
```

Bạn **không bắt buộc** phải tạo permission `view:*` riêng cho mọi URL. Nếu trang chi tiết chỉ phục vụ đọc báo cáo, có thể ánh xạ nó sang `report:read` và kiểm tra đúng resource. Nếu trang admin chứa nhiều chức năng, có thể cần permission `admin:open_console` ở cấp view **cộng** các permission của từng tính năng. Điều quan trọng là **ánh xạ rõ ràng**, không ngầm coi URL được mở là bằng chứng quyền.

### Đừng nhầm ba mức khác nhau

- **Access to route:** đường dẫn có được dùng để render một trang không? Có thể cần xác thực và permission chung.
- **Access to data:** được đọc những row/field nào? Phải phụ thuộc dữ liệu canonical và policy tại server.
- **Ability to act:** có được gọi command update, approve, delete hoặc export? Phải kiểm tra **tại endpoint/use case thực hiện**, không chỉ qua việc nút được hiện hay ẩn.

Một trang có thể hiển thị nút bị disable để giải thích “Cần quyền approver” theo thiết kế UX, nhưng không nên tiết lộ dữ liệu nhạy cảm hoặc metadata trái quyền trong tooltip, HTML attribute hoặc JavaScript state.

## 4. Nguyên tắc thiết kế view authorization

1. **Deny by default:** route/view/action chưa định nghĩa policy hoặc thiếu dữ kiện cần thiết không tự mở cho mọi user.
2. **Server as authority:** browser có thể sửa local state, DOM, route, query param và gửi API trực tiếp. Không dùng các dữ liệu đó làm bằng chứng quyền.
3. **Least privilege:** view nhận đúng tập field/row cần để hiển thị, không nhận một entity đầy đủ rồi dùng CSS ẩn phần cấm.
4. **Separation of concern:** authn nhận diện actor; route guard kiểm tra access; data service/repository enforce row/object; view model project field; command service enforce action.
5. **Tenant isolation:** tenant từ hostname/path/header chỉ là ứng viên cho tới khi xác minh membership/session binding; đối tượng thật phải thuộc đúng tenant.
6. **Object-level checks:** không chỉ kiểm role `viewer` rồi tải record bằng ID; kiểm owner, ACL, classification và điều kiện hiện hành.
7. **No hidden shortcuts:** SSR loader, JSON API, GraphQL resolver, RPC, file endpoint, preview fragment và cache đều phải bảo vệ.
8. **Fail closed:** permission service timeout, thiếu role/ACL hoặc attribute invalid không tạo `Permit` mặc định.
9. **Audit without leakage:** ghi decision và outcome có kiểm soát, không log toàn bộ HTML, token, PII hoặc nội dung view bị từ chối.
10. **Revalidation:** role, tenant, trạng thái report và session có thể đổi sau khi trang render; mọi action hoặc data fetch mới phải kiểm lại theo cam kết.

## 5. Ma trận view, role, action và đối tượng

Một sản phẩm có thể lập catalog như sau:

| View / route | Permission vào view | Điều kiện data | Action riêng trong view |
|---|---|---|---|
| `/reports` | `report:list` | Tenant + row filter owner/ACL, classification | `report:create` nếu có nút tạo |
| `/reports/:id` | `report:read` | Object-level `report:read` trên ID thật | `report:update`, `report:share` |
| `/reports/:id/edit` | `report:update` | Object update grant + status `draft` | Gửi PATCH vẫn phải recheck |
| `/reports/:id/history` | `report:history_read` | Revision/audit ACL và field policy | Không tự cấp export history |
| `/reports/:id/approval` | `report:approve` | Assigned approver, SoD, MFA | POST approve cần check riêng |
| `/admin/users` | `user:list` hoặc `admin:open_users` | Scope tenant + user directory ACL | `user_role:assign` riêng |
| `/exports/:jobId` | `export:status_read` | Job owner/tenant/ACL | `export:download` riêng |
| `/support/view-as/:user` | `support:impersonate` cho bước bắt đầu | Actor/target/ticket/tenant/TTL | Mọi view sau đó vẫn theo scope support |

Đây chỉ là **policy minh họa**, không phải chuẩn role bắt buộc. Với UI phức tạp, mỗi tab/widget có thể có permission riêng. Nếu menu quản trị hiển thị dựa trên một quyền rộng như `admin` nhưng từng trang không có guard, ứng dụng có thể có BFLA. Nếu trang được guard nhưng query trong đó bỏ kiểm tenant/ACL, có thể có BOLA/IDOR.

### Có cần kiểm tra trang edit trước khi tải form không?

Có: route edit cần chặn truy cập trái quyền, kể cả khi backend PATCH đã an toàn. Điều này tránh làm lộ thông tin chỉnh sửa, bản nháp hoặc metadata và giảm trải nghiệm gây hiểu nhầm. Nhưng **Permit khi render form không được dùng lại như Permit khi submit**: ownership, state, role hay MFA có thể đổi trong thời gian user đang mở form.

## 6. Luồng một request SSR/MVC được bảo vệ

```mermaid
sequenceDiagram
    autonumber
    participant U as Browser
    participant R as Web router / PEP
    participant I as Identity + Entitlement PIP
    participant S as View service / PEP
    participant D as PDP
    participant DB as Resource repository
    U->>R: GET /tenants/alpha/reports/R42
    R->>I: Xác thực session; kiểm tenant membership
    I-->>R: Verified subject + tenant context
    R->>S: Load report detail view bằng context đã xác minh
    S->>DB: Resolve R42 trong tenant alpha
    DB-->>S: Canonical report metadata
    S->>D: Authorize(report:read, R42, subject, context)
    D-->>S: Permit / Deny / Indeterminate
    alt Permit
        S->>S: Project DTO/field, tính UI capabilities
        S-->>R: Authorized view model
        R-->>U: HTML/SSR payload chỉ có dữ liệu cho phép
    else Không Permit
        S-->>R: Deny / unavailable, không chứa report data
        R-->>U: Redirect login / 403 / 404 / lỗi an toàn
    end
```

Trong mô hình SSR hoặc server templates, dữ liệu có thể nằm **ngay trong HTML trả về**. Vì vậy điều kiện authorization phải được xác minh **trước khi đưa bất kỳ dữ liệu nhạy cảm nào vào template**. Nếu API/loader trả entity đầy đủ rồi chỉ render trường cho phép, vẫn có nguy cơ entity bị serialize vào hydration data hoặc debug payload. Phải tạo **allowlisted view model** có đúng những field được phép trước khi serialize.

### Trình tự có thể khác tùy yêu cầu

Có hệ thống kiểm tra permission trang trước khi truy vấn resource để tiết kiệm tải; có hệ thống cần resolve metadata resource trước để PDP xét owner/ACL. Cả hai hợp lệ nếu **không xuất dữ liệu trái quyền**, mọi điều kiện cần đều được kiểm và không có fallback khi thiếu dữ kiện.

## 7. SSR, SPA và client routing: Điểm giống và khác

| Mô hình | Cách view được dựng | Điểm phải enforce ở server |
|---|---|---|
| **MVC/server template** | Server tạo HTML với data model | Controller/service lấy đúng dữ liệu và field đã authorize |
| **SSR (React, Vue, v.v.)** | Server dựng HTML, có thể kèm serialized state | Server loader/route + data policy; sanitize/projection hydration payload |
| **SPA/client-side router** | Browser dựng component; gọi API lấy JSON | Mọi data API/GraphQL/action endpoint; route guard client chỉ là UX |
| **Hybrid SSR + client navigation** | Trang đầu SSR, các lượt chuyển trang gọi loaders/prefetch | Cả SSR page và loader/data action; các luồng có cùng policy |
| **Static page + personalized API** | HTML công khai, dữ liệu cá nhân lấy sau | API dữ liệu phải authorize; static asset không nhúng bí mật |

Với SPA, người dùng có thể sửa `canViewReport=true` ở DevTools, nên client route guard **không thể là lớp bảo vệ cuối**. Nhưng vẫn hữu ích để điều hướng: chưa đăng nhập thì tới login; thiếu quyền hiển thị trang lỗi/empty state; khi role thay đổi thì ẩn chức năng không còn được dùng. Thay đổi UI không thay đổi quyền trên server.

### Một sai lầm phổ biến trong SSR

```ts
// SAI: server trả toàn bộ report cho client rồi UI tự giấu field.
const report = await db.reports.findById(req.params.id);
return renderPage("ReportDetail", {
  report,                 // có thể bị serialize vào HTML/hydration JSON
  canSeeSalary: false,    // chỉ ảnh hưởng render, không xóa dữ liệu
});
```

Sửa thành: lấy report trong tenant đúng, kiểm quyền object, **project những trường được phép ở server**, rồi mới truyền DTO an toàn vào template/rendering. Không dùng CSS `display:none`, hidden input, prop bị ẩn, JSON đặt trong `script` hoặc client bundle để chứa bí mật với kỳ vọng người dùng không nhìn thấy.

## 8. TypeScript: Kiểm tra quyền đọc view trên report cụ thể

Để minh họa, ta thiết kế một service trả DTO cho màn hình chi tiết report. Yêu cầu: user có `report:read` trong tenant; report ở đúng tenant, được owner/ACL reader/editor cho phép; report restricted chỉ được xem khi subject có clearance tương ứng. Trường dự toán tài chính `financeEstimateMinor` cần **permission riêng** `report:finance_read`.

### 8.1. Định nghĩa các nguồn dữ kiện đáng tin

```ts
type Permission =
  | "report:list"
  | "report:read"
  | "report:update"
  | "report:export"
  | "report:finance_read";

type SubjectFacts = Readonly<{
  id: string;
  active: boolean;
  memberTenantIds: readonly string[];
  permissionsByTenant: Readonly<Record<string, readonly Permission[]>>;
  clearance: "internal" | "restricted";
}>;

type VerifiedContext = Readonly<{
  subjectId: string;
  tenantId: string;       // từ server-side tenant resolution
  sessionValid: boolean;
  requestId: string;
  authorizationRevision: number;
}>;

type ReportRecord = Readonly<{
  id: string;
  tenantId: string;
  ownerId: string;
  readerIds: readonly string[];
  editorIds: readonly string[];
  title: string;
  status: "draft" | "published" | "locked";
  classification: "internal" | "restricted";
  financeEstimateMinor: number; // dữ liệu không tự được public
  version: number;
}>;

type Decision =
  | { effect: "Permit"; reason: string }
  | { effect: "Deny"; reason: string }
  | { effect: "Indeterminate"; reason: string };

type ReportDetailView = Readonly<{
  id: string;
  title: string;
  status: ReportRecord["status"];
  canUpdate: boolean;        // chỉ là hint cho UX
  canExport: boolean;        // không phải authorization token
  financeEstimateMinor?: number;
}>;

const deny = (reason: string): Decision => ({ effect: "Deny", reason });
const uncertain = (reason: string): Decision =>
  ({ effect: "Indeterminate", reason });
const permit = (): Decision => ({ effect: "Permit", reason: "object_read" });

function tenantPermissions(
  subject: SubjectFacts,
  tenantId: string,
): readonly Permission[] | null {
  const actions = subject.permissionsByTenant[tenantId];
  return Array.isArray(actions) ? actions : null;
}
```

**Giả định quan trọng:** `SubjectFacts` và `VerifiedContext` phải được tạo bởi authn/session/PIP đáng tin, còn `ReportRecord` lấy từ repository có tenant predicate. TypeScript chỉ kiểm tra kiểu khi phát triển, không tự validate JWT, membership, JSON hay nguồn ACL. Adapter production phải runtime-validate những dữ kiện cần thiết và kiểm tra revision/độ mới của quyền.

### 8.2. Quyết định object-level cho view

```ts
function authorizeReportDetailView(
  subject: SubjectFacts,
  ctx: VerifiedContext,
  report: ReportRecord,
): Decision {
  if (!subject.id || !report.id || !report.ownerId ||
      !report.tenantId ||
      !Array.isArray(subject.memberTenantIds) ||
      !Array.isArray(report.readerIds) ||
      !Array.isArray(report.editorIds) ||
      !Number.isSafeInteger(report.version) || report.version < 0 ||
      (report.classification !== "internal" &&
       report.classification !== "restricted"))
    return uncertain("required_attributes_invalid");

  if (!ctx.sessionValid || !subject.active ||
      ctx.subjectId !== subject.id)
    return deny("identity_or_session_inactive");

  if (ctx.tenantId !== report.tenantId ||
      !subject.memberTenantIds.includes(ctx.tenantId))
    return deny("tenant_boundary");

  const permissions = tenantPermissions(subject, ctx.tenantId);
  if (!permissions) return uncertain("tenant_permissions_unavailable");
  if (!permissions.includes("report:read"))
    return deny("function_read_not_granted");

  const objectAccess =
    report.ownerId === subject.id ||
    report.readerIds.includes(subject.id) ||
    report.editorIds.includes(subject.id);
  if (!objectAccess) return deny("object_read_not_granted");

  if (report.classification === "restricted" &&
      subject.clearance !== "restricted")
    return deny("clearance_not_satisfied");

  return permit();
}
```

Quyết định `Permit` mới xác nhận user có thể xem **report đang được xét**. Nó chưa cho phép trả nguyên bản ghi database. Một target khác, dù cùng đường dẫn và chỉ khác ID, cần được resolve và kiểm quyền riêng. Với report thuộc tenant khác, phải dừng ở boundary và không cung cấp title, owner hoặc dữ liệu “để thông báo lỗi”.

### 8.3. Xây allowlisted view model

```ts
function projectReportDetailView(
  subject: SubjectFacts,
  ctx: VerifiedContext,
  report: ReportRecord,
): ReportDetailView {
  const decision = authorizeReportDetailView(subject, ctx, report);
  if (decision.effect !== "Permit")
    throw new Error("view_not_authorized");

  const permissions = tenantPermissions(subject, ctx.tenantId);
  // Khi đã Permit, permissions chắc chắn có dữ liệu trong policy mẫu.
  if (!permissions) throw new Error("permissions_unavailable");

  const canEditObject =
    report.ownerId === subject.id ||
    report.editorIds.includes(subject.id);

  const view: {
    id: string;
    title: string;
    status: ReportRecord["status"];
    canUpdate: boolean;
    canExport: boolean;
    financeEstimateMinor?: number;
  } = {
    id: report.id,
    title: report.title,
    status: report.status,
    canUpdate:
      permissions.includes("report:update") &&
      canEditObject && report.status === "draft",
    // Ví dụ: export cần permission riêng, kiểm tra bổ sung ở API export.
    canExport: permissions.includes("report:export"),
  };

  // Field-level allowlist: không bao giờ nhét nguyên entity vào DTO.
  if (permissions.includes("report:finance_read") &&
      subject.clearance === "restricted" &&
      Number.isSafeInteger(report.financeEstimateMinor)) {
    view.financeEstimateMinor = report.financeEstimateMinor;
  }
  return view;
}
```

Tập field xuất hiện trong HTML/JSON chỉ gồm `id`, `title`, `status`, capability hint và `financeEstimateMinor` **khi đủ quyền**. Những field khác trong record (như `ownerId`, ACL) không tự được serialize.

**Điểm cần lưu ý:**

- `canUpdate` và `canExport` là **gợi ý giao diện**, không phải một grant. Nếu user gọi PATCH/export bằng HTTP trực tiếp, service của action ấy vẫn phải kiểm toàn bộ quyền và object/status/context.
- Capability `canExport` chỉ cho phép **hiển thị affordance** dựa vào permission cơ bản. Export thực có thể cần MFA, hạn mức số bản ghi, field restrictions hoặc quyền trên job; do đó UI có thể hiển thị nút rồi server từ chối khi điều kiện chưa đủ.
- Đối với trường tài chính, một field có thể không được **đọc** dù report được phép đọc. Nếu field thiếu dữ kiện hoặc giá trị sai schema, không “tạm hiển thị để debug”.
- Trong sản phẩm thật, review mã phải bảo đảm permission/clearance đúng với chính sách trường. Không dùng một `report:read` rộng để mở tất cả dữ liệu nhạy cảm.
- Để tránh response chứa số liệu sai hoặc không hợp lệ, nên validate mọi attribute của record ở adapter trước khi tạo DTO, thay vì chờ `projectReportDetailView` kiểm một vài trường.

## 9. Service load view và route handler phía server

Một route có thể nhận `reportId`, nhưng **không tin** `subjectId`, `ownerId` hoặc `tenantId` trong body/query để cấp quyền.

```ts
interface SubjectPip {
  getSubject(subjectId: string): Promise<SubjectFacts | null>;
}

interface ReportRepository {
  findWithinTenant(
    id: string, tenantId: string,
  ): Promise<ReportRecord | null>;
}

type ViewResult =
  | { kind: "ok"; model: ReportDetailView }
  | { kind: "not_found_or_denied" }
  | { kind: "unavailable" };

function parseReportId(value: unknown): string | null {
  return typeof value === "string" &&
    /^R[0-9]{1,12}$/.test(value) ? value : null;
}

class ReportViewService {
  constructor(
    private readonly subjects: SubjectPip,
    private readonly reports: ReportRepository,
  ) {}

  async loadDetail(
    ctx: VerifiedContext,
    candidateReportId: unknown,
  ): Promise<ViewResult> {
    const id = parseReportId(candidateReportId);
    if (!id || !ctx.sessionValid || !ctx.subjectId || !ctx.tenantId)
      return { kind: "not_found_or_denied" };

    let subject: SubjectFacts | null;
    let report: ReportRecord | null;
    try {
      [subject, report] = await Promise.all([
        this.subjects.getSubject(ctx.subjectId),
        this.reports.findWithinTenant(id, ctx.tenantId),
      ]);
    } catch {
      return { kind: "unavailable" };
    }
    if (!subject || !report) return { kind: "not_found_or_denied" };

    const decision = authorizeReportDetailView(subject, ctx, report);
    await auditViewDecisionSafely({
      actorId: ctx.subjectId,
      tenantId: ctx.tenantId,
      reportId: report.id,
      action: "report:read",
      decision,
      requestId: ctx.requestId,
    });
    if (decision.effect === "Indeterminate")
      return { kind: "unavailable" };
    if (decision.effect !== "Permit")
      return { kind: "not_found_or_denied" };

    try {
      return {
        kind: "ok",
        model: projectReportDetailView(subject, ctx, report),
      };
    } catch {
      return { kind: "unavailable" };
    }
  }
}

// Pseudocode: framework tạo ctx từ session/token và membership verified.
async function reportDetailWebHandler(req: WebRequest) {
  const ctx = await requireVerifiedRequestContext(req);
  const result = await reportViewService.loadDetail(
    ctx, req.params.reportId,
  );
  if (result.kind === "not_found_or_denied")
    return renderGenericNotFoundOrDenied();
  if (result.kind === "unavailable")
    return renderSafeUnavailable();

  // render chỉ nhận model đã qua allowlist, không nhận DB record.
  return renderServerPage("ReportDetail", result.model, {
    cacheControl: "private, no-store",
  });
}
```

Ví dụ là pseudocode có các helper do ứng dụng định nghĩa; `auditViewDecisionSafely` phải có quy tắc về lỗi audit (nếu audit bắt buộc thì không được rò dữ liệu khi log thất bại). Điểm then chốt là **không có đường nào truyền `ReportRecord` thẳng tới template**. Trong phiên bản thật, khi cần ẩn sự tồn tại report, phải xét cả nội dung, header và timing/error message để hạn chế enumeration.

### Server render thành công rồi user thay role thì sao?

Một trang HTML đã được gửi không thể “thu hồi” khỏi trình duyệt. Nhưng mọi lần tải dữ liệu tiếp theo và thao tác mutation phải kiểm lại permission hiện hành. Với dữ liệu nhạy cảm, có thể dùng timeout ngắn, hạn chế cache và cơ chế cập nhật phiên; không nhầm “frontend đã ẩn nút” với việc quyền trên API đã bị thu hồi.

## 10. UI conditional rendering là trải nghiệm, không phải quyền

Trong SPA hoặc sau SSR, component có thể nhận `model.canUpdate`:

```tsx
// Đoạn JSX minh họa; model đã được server-side authorization
// và projection. UI không tự cấp quyền.
function ReportDetail({ model }: { model: ReportDetailView }) {
  return (
    <main>
      <h1>{model.title}</h1>
      <p>Trạng thái: {model.status}</p>
      {model.financeEstimateMinor !== undefined && (
        <p>Dự toán: {model.financeEstimateMinor}</p>
      )}
      {model.canUpdate && (
        <a href={"/reports/" + model.id + "/edit"}>Chỉnh sửa</a>
      )}
      {model.canExport && (
        <button type="button">Yêu cầu xuất báo cáo</button>
      )}
    </main>
  );
}
```

Điều kiện `model.canUpdate` có thể được browser sửa bởi DevTools; người dùng cũng có thể mở route edit trực tiếp hoặc gửi `PATCH`. Vì vậy hành động thật cần một **server command** `report:update` có authorization riêng. Nút xuất trong ví dụ chỉ minh họa hiển thị: khi gắn handler thực tế, handler gửi request đến export API đã kiểm `report:export`, owner/ACL, tenant và giới hạn file/field; không được coi sự có mặt của nút là xác nhận quyền.

### Tránh flash nội dung nhạy cảm khi chưa có kết quả quyền

Một SPA có thể ban đầu hiển thị dữ liệu cached từ tenant cũ rồi mới kiểm quyền, tạo **flash of unauthorized data**. Với view nhạy cảm, mặc định không render dữ liệu chưa được ràng buộc đúng actor/tenant/session và chỉ sử dụng cache có scope/độ mới phù hợp. Loading skeleton hoặc trang chờ không chứa dữ liệu thật là lựa chọn an toàn hơn việc render trước rồi ẩn sau.

## 11. SQL: View danh sách phải lọc đúng row trước khi phân trang

Với trang `GET /reports`, permission `report:list` cho phép **truy cập chức năng danh sách**, không đồng nghĩa user được xem mọi report. Để bảo vệ danh sách, cần lấy tập record thỏa **tenant, owner/ACL và classification**. Ví dụ một query cho người dùng có clearance `internal`, chỉ hiện report `internal`:

```sql
-- PEP đã xác minh subject, tenant và permission report:list.
SELECT r.id, r.title, r.status
FROM reports AS r
WHERE r.tenant_id = :verifiedTenantId
  AND r.classification = 'internal'
  AND (
    r.owner_id = :verifiedSubjectId
    OR EXISTS (
      SELECT 1
      FROM report_acl AS a
      WHERE a.tenant_id = r.tenant_id
        AND a.report_id = r.id
        AND a.subject_id = :verifiedSubjectId
        AND a.can_read = TRUE
    )
  )
ORDER BY r.id
LIMIT :validatedLimit OFFSET :validatedOffset;
```

Đây là policy **minh họa**; nếu clearance `restricted` và quyền của nhóm/assignment được chính sách cho phép, predicate sẽ khác. Tối ưu bằng SQL chỉ hợp lệ khi điều kiện tương đương với quyết định PDP thực tế; không được bỏ Deny, thời hạn ACL, phân loại field hay điều kiện context khác vì khó query.

### Đừng phân trang trước rồi mới lọc quyền

Ví dụ sai: query 100 report toàn tenant, `LIMIT 20`, sau đó lọc object authorization trong ứng dụng và trả 3 record. Cách này có thể dẫn đến:

- Pagination không nhất quán, trang rỗng dù vẫn có dữ liệu được phép ở phía sau.
- Tiết lộ số lượng/độ tồn tại gián tiếp qua count hoặc số trang.
- Tốn tài nguyên và có thể làm lộ dữ liệu thô ở log, cache, serializer nếu pipeline quên lọc.

Lý tưởng là **query chỉ trả những row được phép** trước khi sort/limit/count. Nếu policy cần gọi PDP riêng từng record, phải thiết kế pagination phù hợp với tập kết quả được phép và bảo đảm không xuất raw row; với dữ liệu lớn có thể cần materialized ACL index, query filter do policy engine cấp hoặc một mô hình truy vấn an toàn được kiểm chứng.

### Count, search và sort cũng mang thông tin

`GET /reports?status=confidential&sortBy=financeEstimateMinor` có thể làm lộ field bị cấm thông qua thứ tự, kết quả match hoặc số lượng, ngay cả khi field đó không xuất trong JSON. Do đó cần quyền riêng hoặc policy đối với **filter/sort/search/facet/count**, không chỉ policy của field trả về. Không nhận tên cột bất kỳ từ client để nội suy SQL; dùng danh sách cột cho phép đã map ở server.

### Hạn chế quyền database và RLS

Row-level security (RLS) có thể làm defense in depth cho tenant/object row. Trong hệ thống dùng connection pool, tenant context nếu truyền vào DB cần được đặt trên **transaction/connection đúng scope**, tránh reuse ngữ cảnh của request trước. RLS không tự quyết định page permission `report:list`, field-level hay việc user được export dữ liệu; service PEP vẫn cần các kiểm tra nghiệp vụ.

## 12. Deep link, nested view, widget và quyền của parent–child

Ẩn một link khỏi menu **không xóa route**. Một người có thể mở `/reports/R99` trực tiếp từ bookmark, lịch sử trình duyệt, một email cũ hoặc công cụ HTTP. Router phía server phải tiếp tục kiểm tra subject/action/resource, không dựa vào việc người dùng đã đi qua trang danh sách.

### Resource lồng nhau

```http
GET /projects/P7/reports/R42
GET /reports/R42/comments/C9
GET /reports/R42/attachments/A3
```

Một controller có thể kiểm Alice được xem project P7 rồi tải report R42 theo ID mà **không xác minh R42 thuộc P7**. Đó là lỗi object relationship. Hoặc kiểm report R42 nhưng tải attachment A3 thuộc report khác, làm lộ file.

```sql
SELECT r.id, r.tenant_id, r.project_id, r.owner_id, r.title
FROM reports AS r
JOIN projects AS p
  ON p.id = r.project_id
 AND p.tenant_id = r.tenant_id
WHERE p.id = :requestedProjectId
  AND r.id = :requestedReportId
  AND r.tenant_id = :verifiedTenantId;
```

Query trên chỉ **resolve quan hệ parent–child thật**; service vẫn cần kiểm permission `report:read` và object ACL của report, cùng quyền trên project nếu policy yêu cầu. Được xem project không tự được xem tất cả file/conversation bên dưới trừ khi policy nói rõ cơ chế kế thừa.

### Widget trên dashboard

Dashboard có thể kết hợp nhiều dữ liệu:

| Widget | Quyền cần xem xét |
|---|---|
| Thống kê report của nhóm | `report:summary_read`, tenant và giới hạn aggregate |
| Báo cáo gần đây | `report:list` + object-level từng row |
| Ngân sách dự kiến | `budget:read` + field/classification |
| Hoạt động quản trị | `audit:read` và audit scope |
| Tác vụ xuất file | `export:status_read` trên job/file cụ thể |

**Quyền vào dashboard không tự truyền cho widget.** Khi widget không được phép, server có thể trả một view model không chứa widget đó, hoặc một placeholder an toàn. Không gửi raw widget payload tới browser rồi chỉ ẩn bằng CSS; không trả label/tooltip phản ánh dữ liệu cấm.

### Template partial / reusable components

Một partial tên `ReportSummaryCard` có thể được dùng trên trang danh sách và trang admin. Nếu partial tự chạy query bằng service account hoặc assume mọi caller đã được authorize, nơi dùng mới có thể làm lộ dữ liệu. Ưu tiên **partial nhận view model đã được kiểm quyền**, không tự đọc resource tùy ý; nếu phải tự load, partial/service chịu trách nhiệm thực thi cùng policy.

## 13. SSR hydration, preload, prefetch và những đường rò rỉ vô hình

Một ứng dụng có thể trả HTML ban đầu với dữ liệu đã serialize vào JavaScript để frontend tiếp tục hoạt động. Dù thông tin không hiển thị trên màn hình, **người dùng vẫn có thể xem response HTML và network traffic**.

### 13.1. Hydration state phải được lọc

```html
<!-- SAI: số liệu nhạy cảm có trong HTML dù component không render. -->
<script id="initial-state" type="application/json">
{"report":{"id":"R42","title":"Summary","bankAccount":"123-PRIVATE"}}
</script>
```

Đặt `bankAccount` vào thẻ script, hidden input, HTML attribute `data-*` hoặc state của ứng dụng có cùng hậu quả: dữ liệu **đã rời khỏi server**. View authorization phải hoàn tất **trước khi tạo payload**, không chỉ trước bước React render. Ngoài authorization, khi serialize JSON/HTML cần encode/escape đúng cách để không tạo lỗi injection/XSS; encoding không thay quyền.

### 13.2. Route prefetch và preload

Các framework có thể tự tải dữ liệu cho link gần màn hình hoặc route tiếp theo. Ví dụ người dùng có quyền xem danh sách nhưng không có quyền xem chi tiết R99; một prefetch endpoint cho R99 không được trả entity vì “chưa ai mở trang”. **Prefetch là request đọc dữ liệu thật** và phải chịu cùng function/object/field policy như khi người dùng click.

Test cần xem Network tab trong browser, không chỉ HTML đã render. Preload HTTP, API batch, router data loader, speculative navigation hoặc cache từ session trước có thể chứa dữ liệu không xuất hiện ở UI.

### 13.3. Server-side streaming

SSR streaming có thể gửi shell HTML trước khi dữ liệu bên trong được kiểm. Điều đó có thể chấp nhận với shell **không chứa dữ liệu nhạy cảm**, nhưng không được stream một fragment dữ liệu khi PDP chưa trả Permit. Với rendering nhiều khu vực, từng boundary dữ liệu phải có quyết định tương ứng. Nếu check thất bại giữa stream, không thể “thu hồi” byte nhạy cảm đã gửi; kiểm tra trước mỗi phần nhạy cảm.

### 13.4. Server errors và debug payload

Stack trace, error page, serialized loader state, log object và developer overlay có thể chứa raw report hoặc session/role data. Trong production cần error handling không lộ dữ liệu; template 403/404 không được nhận raw entity để dựng lời giải thích. Một error boundary phía client không cứu được thông tin đã trả qua network.

## 14. Cache, tenant switching và response đến muộn

View authorization còn phải đúng khi **ngữ cảnh thay đổi theo thời gian**. Giả sử tab A đang ở tenant `alpha` và tải report R42, tab B chuyển user sang tenant `beta`; response R42 đến muộn và ghi đè màn hình beta. Backend có thể đã xử lý mỗi request đúng tenant ban đầu, nhưng UI lại trộn dữ liệu và tạo nguy cơ người dùng thao tác nhầm.

### Khóa cache phải có phạm vi

| Loại cache | Ràng buộc cần xem xét |
|---|---|
| **SSR HTML / reverse proxy / CDN** | Identity/session, tenant, authorization; tránh cache công khai trang cá nhân |
| **JSON/data loader** | Subject, tenant, canonical resource ID, field set, role/ACL revision |
| **Client query cache** | Subject, tenant, view/route, resource ID, filters, generation |
| **Authorization decision** | Subject, action, resource, tenant, policy revision, context, expiry |
| **Fragment/widget** | Phân vùng tenant/user/field permissions của widget |
| **Export job/file** | Job owner, tenant, file permission, TTL và trạng thái |

Đối với HTML/JSON nhạy cảm tùy người dùng, có thể dùng `Cache-Control: private, no-store` để **ngăn cache lưu response** trong những tình huống yêu cầu bảo vệ cao. Đây là chỉ dẫn cache cần kết hợp cấu hình proxy/CDN, không được coi chỉ một header là biện pháp đủ nếu origin vẫn có lỗi authorization hoặc tầng cache cố ý bỏ qua header. `Vary: Cookie` không thay thế việc tách cache an toàn, và có thể không phù hợp ở mọi hệ thống; hãy thiết kế chính sách cache cụ thể.

### Cập nhật UI an toàn khi đổi tenant/target

1. Đưa subject ID, verified tenant và resource ID vào khóa query/cache; không dùng một key `["report", id]` trong đa tenant khi ID có thể trùng.
2. Khi tenant hoặc impersonation target đổi, xóa/ẩn dữ liệu view hiện tại, selection, form nháp, pagination và widget riêng.
3. Đánh dấu context **generation/version** cho request; khi response đến, chỉ render nếu generation/tenant còn khớp. Hủy request là hữu ích nhưng **không đảm bảo** response cũ chưa được render.
4. Ngay cả khi UI còn dữ liệu cũ, server không được nhận `tenantId` hay `reportId` client đưa như authorization. Action phải xác minh lại trong context của **request đang gửi**.
5. Nếu session/permission bị thu hồi, response cũ đã tới browser có thể còn trên màn hình; việc xóa view và revalidate giúp UX/độ mới, còn bảo vệ thực tế nằm ở data/action API.

### Cache sau thay đổi ACL hoặc ownership

Nếu Alice chuyển ownership R42 cho Bob, một cached view model của Alice có thể chứa dữ liệu không còn được phép. Cần TTL/invalidation hoặc entitlement/resource revision đáp ứng **cam kết thu hồi**. Không dùng `Permit` cache từ trước việc thu hồi làm fallback khi PDP/PIP lỗi. Với quyền nhạy cảm, nên recheck tại request mới thay vì giữ HTML có dữ liệu lâu không kiểm soát.

## 15. View và action: Form, CSRF, double submit, thay đổi trạng thái

Trang edit có thể hiển thị form vì `canUpdate=true` lúc render. Trong thời gian user nhập dữ liệu, report có thể chuyển từ `draft` sang `locked`, owner đổi hoặc role `editor` bị thu hồi. Khi user submit:

```http
PATCH /api/reports/R42
Content-Type: application/json

{"title":"Bản điều chỉnh","version":8}
```

**Service phải kiểm quyền lại** tại thời điểm action:

- Actor/session còn hiệu lực, membership và permission `report:update` trong tenant đúng.
- R42 canonical thực vẫn thuộc tenant, subject còn là owner/ACL editor được phép.
- Status còn `draft`, version/record chưa bị thay trái kỳ vọng; payload chỉ gồm field được update.
- Với request cookie-based có state-changing effect, thực thi CSRF defense phù hợp với framework; chống CSRF **khác** kiểm authorization.
- Thao tác ghi theo conditional SQL/transaction để giảm race giữa check và commit.

```sql
UPDATE reports AS r
SET title = :validatedTitle,
    version = r.version + 1
WHERE r.id = :resolvedReportId
  AND r.tenant_id = :verifiedTenantId
  AND r.status = 'draft'
  AND r.version = :expectedVersion
  AND (
    r.owner_id = :verifiedSubjectId
    OR EXISTS (
      SELECT 1
      FROM report_acl AS a
      WHERE a.tenant_id = r.tenant_id
        AND a.report_id = r.id
        AND a.subject_id = :verifiedSubjectId
        AND a.can_update = TRUE
    )
  )
RETURNING r.id, r.version;
```

Đây là phần bảo vệ **object/state tại DB**; PEP vẫn cần kiểm permission `report:update`, session, tenant membership và các ABAC khác. Câu SQL không tự biết role hoặc MFA khi dữ liệu đó nằm ở dịch vụ khác. Nếu UPDATE trả 0 row, không được coi là thành công; có thể trả conflict hoặc lỗi deny phù hợp với hợp đồng không lộ tài nguyên.

### Hidden inputs và capability flags không phải bằng chứng quyền

```html
<!-- Dữ liệu này do browser kiểm soát và người dùng có thể sửa. -->
<input type="hidden" name="ownerId" value="alice">
<input type="hidden" name="canApprove" value="true">
<input type="hidden" name="tenantId" value="alpha">
```

Không dùng những field này để cấp quyền. Backend lấy owner từ record, tenant từ context đã xác minh và permission approve từ PIP/PDP; một hidden field hoặc nút bị disable không phải ranh giới. Nếu ứng dụng có signed form state hoặc anti-forgery token, chúng chỉ bảo vệ đúng mục đích được thiết kế, **không tự thay thế object/role permission**.

## 16. Lỗi phân quyền view, phản hồi và rò rỉ thông tin

Một quyết định authorization có thể kết thúc bằng **Permit**, **Deny**, **Indeterminate** hoặc yêu cầu **StepUp** theo hợp đồng PDP. Web handler không được xử lý những trạng thái này như một boolean mặc định true:

| Tình huống | Hành vi server hợp lý |
|---|---|
| Chưa đăng nhập, route bắt buộc authn | Chuyển tới login hoặc trả 401 theo hợp đồng; không tải dữ liệu nhạy cảm |
| Đã xác thực nhưng thiếu permission trang | Trả 403 hoặc trang không tiết lộ, không có dữ liệu protected |
| User biết ID resource ngoài ACL/tenant | Trả 404/403 an toàn theo policy, không tiết lộ owner hay title |
| Session hết hạn | Yêu cầu xác thực lại; không render cached private view trái scope |
| Tenant membership bị thu hồi | Không phục vụ tài nguyên tenant dù UI còn menu cũ |
| PDP/PIP unavailable, attribute bắt buộc thiếu | Fail closed, trả lỗi an toàn/unavailable, không fallback Permit |
| Đã Permit view nhưng field restricted | Trả view model **không chứa field**; không nhúng field trong payload khác |
| Đã Permit trang edit nhưng action bị Deny khi submit | Không có side effect; UI cập nhật lỗi/permission mới |
| Có step-up bắt buộc | Dẫn tới luồng xác minh thực, sau đó **đánh giá lại** quyền |
| Audit bắt buộc thất bại trước khi tiết lộ dữ liệu | Áp chính sách fail-closed hoặc cơ chế audit bền vững đã thiết kế |

### 403 hay 404?

Không có một response code duy nhất đúng cho mọi sản phẩm. `403` thường chỉ rõ người đã đăng nhập nhưng bị cấm; `404` có thể giảm tiết lộ sự tồn tại của object. Nếu chọn che giấu bằng 404, cần tránh response khác biệt về thông điệp, owner name, link gợi ý hoặc metadata vô tình tiết lộ bản ghi. Tuy vậy **khác biệt timing/hành vi hệ thống có thể vẫn tồn tại**; không tuyên bố chỉ đổi status code là giải quyết hoàn toàn enumeration.

### Redirect có thể gây lộ thông tin?

Một redirect như `/login?return=/reports/R42` có thể chứa định danh mà người xem log/referrer không nên biết. Với định danh nhạy cảm, chỉ dùng return URL nội bộ đã validate để tránh **open redirect**, tránh nhúng secret/token vào query string và chọn cơ chế lưu ý định điều hướng có kiểm soát. Một redirect tới trang lỗi không nên chứa dữ liệu của resource đã bị từ chối.

### Feature flags, bảo vệ UI và chính sách sản phẩm

Feature flag thường quyết định **tính năng đang bật** cho tenant/nhóm, không phải bằng chứng user được cấp quyền trên resource. Nếu `enableApprovalUi=true`, nút có thể xuất hiện nhưng `POST /approve` vẫn cần `report:approve`, MFA, object và workflow policy. Ngược lại, tắt UI bằng flag mà không khóa API có thể để lại một đường đặc quyền hoạt động. Khi triển khai hoặc thu hồi một tính năng, cần đồng bộ **feature availability** và **authorization** ở phía server.

### Không làm lộ cấu trúc quyền không cần thiết

Trả toàn bộ role/permission matrix, danh sách report ID bị Deny hoặc tên owner của object bí mật vào HTML có thể tiết lộ cấu trúc hệ thống. Client thường chỉ cần **capability hints cho view đã được cấp**, ví dụ `canUpdate=false`; chi tiết policy và reason code nhạy cảm dành cho audit có kiểm soát. Những capability hints cũng phải được tính bởi server, không lấy từ role tự khai.

## 17. Audit, policy lifecycle và rà soát thay đổi view

### Ghi sự kiện theo ranh giới bảo mật

View access tạo nhiều sự kiện khác nhau: yêu cầu route, quyết định quyền, data fetch, phản hồi đã gửi và action sau đó. Audit nên đủ để trả lời:

1. **Ai:** actor identity đã xác thực, tenant, session/revision; nếu dùng impersonation/delegation, ghi actor thực tế và principal/effective user riêng.
2. **Xem gì:** canonical view/action, resource type/ID, các nhóm field/row được phép nếu cần, policy version.
3. **Quyết định:** `Permit`/`Deny`/`Indeterminate` và reason code phù hợp; không log dữ liệu bị từ chối.
4. **Kết quả:** HTML/data response có được phục vụ thành công, cache hit có thuộc đúng scope, hay có lỗi khi dựng view?
5. **Hành động tiếp theo:** PATCH/approve/export là event riêng và cần decision/action audit riêng; một page view không chứng minh mutation được phép.

```json
{
  "eventType": "web.view_access",
  "requestId": "req-728",
  "actorId": "user:an",
  "tenantId": "alpha",
  "view": "reports.detail",
  "action": "report:read",
  "resourceType": "report",
  "resourceId": "R42",
  "policyVersion": "report-view-v4",
  "effect": "Permit",
  "outcome": "authorized_view_model_sent"
}
```

Không log toàn bộ HTML, hydration JSON, access token, cookie, số tài khoản, trường nhân sự hay CSV. Audit log chính nó cần RBAC/ABAC, tenant scoping, retention và bảo vệ chống sửa trái phép theo yêu cầu hệ thống.

### Thay đổi UI có thể đổi bề mặt truy cập

Thêm một widget “Thống kê lương”, một trang preview, field mới hoặc route alias có thể tạo **đường đọc dữ liệu mới**. Vì vậy mỗi thay đổi nên được review như thay đổi authorization:

- Route/widget/loader mới có action canonical nào?
- Dữ liệu lấy từ PIP/repository nào; có tenant/object/field policy chưa?
- Liệu nó có serialize dữ liệu vào HTML, cache, hydration, log hoặc prefetch?
- Có API cũ hoặc GraphQL resolver truy cập cùng dữ liệu mà policy yếu hơn?
- Khi role, ACL, policy version thay đổi, các view đang cache được xử lý thế nào?

Tính đúng đắn của menu không được dùng làm tiêu chí QA bảo mật duy nhất; cần test dữ liệu thực được gửi qua network.

## 18. Ma trận kiểm thử View authorization

Giả định: tenant `alpha` có R42 (owner An, `draft`, internal), R99 (owner Bình, private), R77 (owner An, `locked`), R88 (owner An, `restricted`); tenant `beta` có B17. An có role `report_editor` tại alpha, `report_viewer` tại beta nhưng không có object ACL trên B17. User Minh chỉ là viewer alpha, có quyền đọc R42 theo ACL nhưng không có `report:update` và `report:finance_read`. Trường `financeEstimateMinor` được bảo vệ riêng; có hai cách vào trang là SSR và SPA data loader.

| ID | Tình huống | Kết quả cần xác minh |
|---|---|---|
| V01 | An mở trực tiếp `/reports/R42` trong tenant alpha | HTML/JSON chỉ có dữ liệu và field được phép |
| V02 | User chưa xác thực mở detail view | Login/401 an toàn; không có dữ liệu protected |
| V03 | Minh viewer mở R42 được chia sẻ qua ACL | Được đọc nội dung cơ bản, không tự có quyền sửa |
| V04 | An mở R99 của Bình theo URL biết trước | 403/404, không lộ title/owner/record |
| V05 | An mở B17 trong context alpha hoặc beta khi thiếu ACL | Không truy cập được report dù biết ID |
| V06 | User gamma không có membership, gửi URL `/tenants/gamma/reports/:id` | Không xác lập tenant context bằng URL tùy ý |
| V07 | Client thêm `?role=admin&canRead=true` | Không làm thay đổi quyết định server |
| V08 | Menu Report bị ẩn, user gọi thẳng API list | API vẫn kiểm `report:list` và row scope |
| V09 | Menu Report hiển thị nhưng user click R99 trái quyền | Chi tiết vẫn bị từ chối object-level |
| V10 | An mở `/reports/R77/edit` khi report locked | Không render view edit như đang được phép; PATCH cũng từ chối |
| V11 | Minh sửa `model.canUpdate=true` trong DevTools | Không cấp `report:update` tại API |
| V12 | User chỉ có `report:read` gọi `POST /reports/R42/export` | Export action bị từ chối nếu không có `report:export` |
| V13 | Trang đã có nút update nhưng owner của R42 đổi trước submit | Service/SQL conditional update chặn side effect trái quyền |
| V14 | Report ở dạng restricted, An clearance internal | Không hiển thị view restricted |
| V15 | Minh đọc R42 không có `report:finance_read` | HTML, hydration JSON, data API đều không có financeEstimateMinor |
| V16 | User có field permission nhưng không có object read trên R99 | Không lấy field permission mở khóa object |
| V17 | Template truyền raw DB entity rồi CSS ẩn trường nhạy cảm | Test fail nếu field xuất trong response source/network |
| V18 | SSR hydration chứa raw finance field dù UI không render | Test fail; không serialize field trái quyền |
| V19 | SPA route prefetch R99 trước khi user click | Prefetch bị deny, không tải raw R99 |
| V20 | SSR streaming gửi fragment restricted trước khi PDP trả Permit | Test fail; fragment nhạy cảm không được gửi sớm |
| V21 | Route alias/version cũ `/v1/reports/R99` | Không bypass cùng policy object |
| V22 | Dashboard widget tự query R99 với service account | Widget phải kiểm subject/tenant/object; không rò dữ liệu |
| V23 | Parent project P7 hợp lệ nhưng report path không thuộc P7 | Không nhận sai parent–child authorization |
| V24 | Attachment ID của report khác được nhúng vào R42 view | Không trả attachment nếu quan hệ/permission sai |
| V25 | GraphQL nested report comments có ACL khác | Kiểm quyền object/field của resolver con |
| V26 | List chỉ cho 3 row nhưng SQL query lấy cả tenant và lọc sau LIMIT | Test pagination/count không rò metadata và đúng authorized rows |
| V27 | User sort/search/filter bằng field tài chính không có quyền | Không dùng field cấm gây inference ngoài policy |
| V28 | SSR HTML được cache công khai ở CDN rồi user khác mở cùng URL | Không trả HTML riêng tư của actor trước |
| V29 | Client cache key không có tenant, ID 42 tồn tại ở hai tenant | Không hiển thị record tenant cũ khi switch |
| V30 | Response của alpha đến sau khi UI đã chuyển beta | Không render response cũ vào view beta |
| V31 | Người dùng đổi impersonation target nhưng cache vẫn giữ R42 | Không trộn view model theo target/actor/session |
| V32 | Role/ACL của An bị thu hồi sau page render | Data fetch/action tiếp theo bị kiểm lại theo cam kết |
| V33 | PDP/PIP timeout khi render trang | Fail closed/unavailable, không render dữ liệu cached trái scope |
| V34 | Metadata owner/tenant/classification không có hoặc sai schema | Không dùng giá trị mặc định thuận lợi để Permit |
| V35 | Có `StepUpRequired` cho view nhạy cảm | Không hiển thị trước step-up, đánh giá lại sau khi xác minh |
| V36 | Form PATCH gửi `ownerId` hoặc `tenantId` client tự khai | Server không dùng field này làm căn cứ permission |
| V37 | HTML error/403 chứa raw report hoặc owner name | Không lộ nội dung trong lỗi/stack/debug payload |
| V38 | Redirect return URL chứa domain ngoài hoặc token | Chặn open redirect, không lộ secret trong query |
| V39 | File export được xem status nhưng link download thuộc user khác | Download API vẫn kiểm quyền riêng trên job/file |
| V40 | Request view trả Permit nhưng audit bắt buộc thất bại | Xử lý theo chính sách audit, không lặng lẽ lộ dữ liệu |
| V41 | Admin menu được bật bằng feature flag nhưng thiếu permission | Không gọi được chức năng admin server-side |
| V42 | Trang chuyển tenant xong nhưng một WebSocket subscription cũ còn sống | Subscription/sự kiện giữ đúng tenant/permission theo policy |
| V43 | Hidden input `canApprove=true` bị sửa ở browser | Không gọi approve nếu thiếu action/object/workflow permission |
| V44 | Role có permission xem list nhưng báo cáo private của Bob không được đọc | Query list, count và export không lộ report private |
| V45 | SSR và SPA loader dùng cùng resource nhưng áp policy khác nhau | Integration test phát hiện mismatch; không đường nào lộ dữ liệu |

### Tiêu chí đánh giá một ca kiểm thử

**Không chỉ kiểm HTTP status.** Với V04/V15/V17/V18/V19 phải kiểm HTML source, inline JSON, response API và dữ liệu prefetch. Với V28/V29/V30 phải kiểm cache và thứ tự phản hồi, không chỉ UI cuối cùng trong một lần chạy. Với V13 kiểm tra DB/outbox **không đổi**. Với V26/V27 kiểm tra tổng số, thứ tự, filter và metadata thật. Với V40 kiểm tra log/audit không chứa secret.

Cần có cả ca **Permit hợp lệ** và ca **Deny**: một implementation luôn trả 403 có thể “đạt” toàn bộ test âm tính nhưng không đáp ứng nghiệp vụ. Mỗi role/tenant quan trọng cần ít nhất một fixture authorized object và một fixture unauthorized object trong cùng tenant để phát hiện BOLA, không chỉ thử khác tenant.

## 19. Unit test TypeScript và integration test cho view

### 19.1. Unit test của object policy và view projection

Các test sử dụng kiểu và hàm ở mục 8, cùng cú pháp `expect` của Jest/Vitest. Chúng kiểm tra **permission chức năng, object grant, tenant, classification, field omission và capability UI** nhưng không thay thế việc kiểm tra HTTP render và SQL thật.

```ts
const ctx: VerifiedContext = {
  subjectId: "an",
  tenantId: "alpha",
  sessionValid: true,
  requestId: "req-728",
  authorizationRevision: 8,
};

const an: SubjectFacts = {
  id: "an",
  active: true,
  memberTenantIds: ["alpha", "beta"],
  permissionsByTenant: {
    alpha: ["report:list", "report:read", "report:update"],
    beta: ["report:list", "report:read"],
  },
  clearance: "internal",
};

const r42: ReportRecord = {
  id: "R42",
  tenantId: "alpha",
  ownerId: "an",
  readerIds: ["minh"],
  editorIds: [],
  title: "Báo cáo quý",
  status: "draft",
  classification: "internal",
  financeEstimateMinor: 120000000,
  version: 8,
};

const r99: ReportRecord = {
  ...r42, id: "R99", ownerId: "binh", readerIds: [],
};

// 1. Được phép đọc đúng resource.
expect(authorizeReportDetailView(an, ctx, r42).effect)
  .toBe("Permit");

// 2. Object cùng tenant nhưng không phải owner/reader/editor.
expect(authorizeReportDetailView(an, ctx, r99).effect)
  .toBe("Deny");

// 3. Không được dùng quyền alpha với report beta.
expect(authorizeReportDetailView(
  an, ctx, { ...r42, tenantId: "beta" },
).effect).toBe("Deny");

// 4. Session không hợp lệ.
expect(authorizeReportDetailView(
  an, { ...ctx, sessionValid: false }, r42,
).effect).toBe("Deny");

// 5. Không có permission report:read.
expect(authorizeReportDetailView(
  { ...an, permissionsByTenant: { alpha: ["report:update"] } },
  ctx, r42,
).effect).toBe("Deny");

// 6. Classification restricted yêu cầu clearance riêng.
expect(authorizeReportDetailView(
  an, ctx, { ...r42, classification: "restricted" },
).effect).toBe("Deny");

// 7. Dữ liệu owner bắt buộc không hợp lệ.
expect(authorizeReportDetailView(
  an, ctx, { ...r42, ownerId: "" },
).effect).toBe("Indeterminate");

// 8. Dữ liệu view phải không chứa field tài chính trái quyền.
const safeView = projectReportDetailView(an, ctx, r42);
expect(safeView.title).toBe("Báo cáo quý");
expect(safeView.canUpdate).toBe(true);
expect(safeView.canExport).toBe(false);
expect("financeEstimateMinor" in safeView).toBe(false);
expect("ownerId" in safeView).toBe(false);
expect("readerIds" in safeView).toBe(false);

// 9. Viewer chỉ có ACL đọc, không có capability sửa.
const minh: SubjectFacts = {
  ...an, id: "minh",
  permissionsByTenant: { alpha: ["report:read"] },
};
const minhCtx: VerifiedContext = { ...ctx, subjectId: "minh" };
expect(authorizeReportDetailView(minh, minhCtx, r42).effect)
  .toBe("Permit");
expect(projectReportDetailView(minh, minhCtx, r42).canUpdate)
  .toBe(false);

// 10. Có field permission và clearance phù hợp mới xuất dữ liệu.
const financeReader: SubjectFacts = {
  ...an,
  clearance: "restricted",
  permissionsByTenant: {
    alpha: ["report:read", "report:finance_read"],
  },
};
const authorizedFinanceView = projectReportDetailView(
  financeReader, ctx, r42,
);
expect(authorizedFinanceView.financeEstimateMinor)
  .toBe(120000000);

// 11. Report locked vẫn có thể xem, nhưng không được sửa trong ví dụ.
expect(projectReportDetailView(
  an, ctx, { ...r42, status: "locked" },
).canUpdate).toBe(false);

// 12. View service không được serialize resource chưa Permit.
expect(() => projectReportDetailView(an, ctx, r99))
  .toThrow("view_not_authorized");
```

### 19.2. Kiểm tra view HTTP/SSR thực tế

Unit test chưa chứng minh template hoặc SSR runtime chỉ nhận `ReportDetailView`. Một bài kiểm tra end-to-end nên:

1. Tạo hai user **An** và **Bình** trong cùng tenant alpha, cùng một user ở beta, nhiều report owner/ACL khác nhau.
2. Với An, gọi `GET /reports/R42` và `GET /reports/R99`; assert status và đọc **toàn bộ HTML source** để phát hiện title, owner, finance field hoặc hidden script của R99.
3. Gọi data-loader/JSON endpoint mà browser sử dụng cho cùng route; assert response body có **đúng field được phép** và không chứa raw entity.
4. Dùng trình duyệt kiểm tra **Network** khi hover/prefetch link R99, khi điều hướng client, khi reload SSR và khi render widget dashboard.
5. Chuyển tenant alpha→beta trong lúc request alpha còn bay; kiểm tra response cũ không cập nhật màn hình beta; cache key được tách đúng user/tenant.
6. Dùng browser DevTools sửa `canUpdate` hoặc hidden `ownerId`, gửi PATCH trực tiếp; assert DB không đổi nếu actor/permission/object không còn hợp lệ.
7. Đặt report locked, thu hồi role, thu hồi ACL, cho PDP timeout; kiểm tra HTML/API/job/file không lộ dữ liệu hoặc tạo side effect ngoài chính sách.
8. Kiểm tra response header cache, behavior của reverse proxy/CDN và quyền của các user khác khi tải cùng URL.

Để test race, tạo một request đầu tiên tải view hợp lệ, sau đó chuyển owner trước khi gửi PATCH. Kỳ vọng view có thể vẫn hiện nút cũ trong tab đang mở, nhưng **PATCH bị từ chối hoặc conflict**, database/outbox không có cập nhật trái quyền. Đây là cách kiểm chứng khác biệt giữa **UI capability tại thời điểm render** và **authorization tại thời điểm hành động**.

### 19.3. Test coverage theo entry point, không theo một URL duy nhất

Một màn hình chi tiết có thể được lấy qua SSR route, SPA loader, mobile/web JSON API, GraphQL, preview thumbnail và PDF export. Nếu chỉ test HTML route, các đường dữ liệu còn lại vẫn có thể lọt BOLA. Nên lập bảng gồm:

| Data source / entry point | PEP cần kiểm | Assertion trọng tâm |
|---|---|---|
| SSR `GET /reports/:id` | Authn + tenant + object + field | HTML/hydration đúng scope |
| JSON `GET /api/reports/:id` | Function + object + field | Body không chứa record/field trái quyền |
| List `GET /api/reports` | `report:list` + row filter | Count, pagination và rows đúng |
| GraphQL `report(id)` | Resolver object + nested field | Không lộ nested object/field |
| Widget `GET /dashboard/report-preview` | Scope subject/tenant của widget | Không tin đã vào dashboard là đủ |
| Prefetch/data loader | Cùng policy với route đích | Không tải dữ liệu bị cấm vào cache |
| Export/download | Permission export/file, tenant, object/field | File không chứa dữ liệu vượt quyền |
| Command PATCH/approve | Permission action + conditional write | Deny không side effect |

## 20. Bài tập tình huống: Một dashboard bị lộ dữ liệu dù nút đã ẩn

Ứng dụng SaaS phục vụ hai tenant `north` và `south`. Người dùng Mai là `editor` ở north và `viewer` ở south. Các report:

| Report | Tenant | Owner | Classification | Trạng thái |
|---|---|---|---|---|
| `N-101` | north | Mai | internal | draft |
| `N-102` | north | Nam | internal | draft |
| `N-103` | north | Mai | restricted | locked |
| `S-201` | south | Mai | internal | draft |

Mai chưa có clearance restricted. Nam không chia sẻ N-102 cho Mai. Ứng dụng có:

```http
GET   /tenants/:tenantId/reports/:reportId
GET   /api/reports/:reportId
GET   /api/reports?status=...
PATCH /api/reports/:reportId
POST  /api/reports/:reportId/export
```

Frontend ẩn menu báo cáo nếu thiếu `report:list` và ẩn nút sửa nếu thiếu `report:update`. Nhưng SSR loader lấy:

```ts
// Cố ý có lỗi để phân tích.
async function loadReportPage(req: WebRequest) {
  const report = await db.reports.findById(req.params.reportId);
  return {
    report, // entity đầy đủ
    canUpdate: req.user.roles.includes("editor"),
  };
}
```

Ngoài ra, app cache kết quả view theo `["report", reportId]`, và khi switching tenant, những request đang chạy không được gắn generation.

**Yêu cầu phân tích:**

1. Chỉ ra khác biệt giữa **permission trang**, **object-level của report**, **field-level**, **action update/export** và **tenant context** trong ví dụ.
2. Nếu Mai thử N-101, N-102, N-103, S-201 ở tenant north và south, server phải xem xét điều kiện gì trước khi tạo HTML? Những report nào có thể đọc theo chính sách giả định?
3. Vì sao `findById` không có tenant predicate và `roles.includes("editor")` toàn cục là nguy hiểm?
4. Nếu template không render `financeEstimateMinor` nhưng SSR state chứa raw `report`, có bị rò rỉ hay không? Hãy nêu cách kiểm tra HTML source/Network.
5. Đề xuất chữ ký `ReportViewService.loadDetail(ctx, reportId)` với context đã xác minh, truy vấn đúng tenant và một DTO allowlist.
6. Thiết kế cách cache key, TTL/invalidation và generation để không dùng nhầm report giữa north/south hoặc sau khi owner/role đổi.
7. Nếu Mai mở form N-101, sau đó report bị chuyển owner rồi Mai bấm Save, API PATCH và SQL cần kiểm lại những điều kiện nào?
8. Liệt kê những test cho route trực tiếp, prefetch, GraphQL/widget, list/count, download, tenant switching, role revoke, 403/404 và PIP timeout.
9. Giải thích vì sao sửa UI bằng cách thêm `disabled` vào nút Update không phải là bản vá authorization.

**Gợi ý:** N-101 là trường hợp có thể Permit đọc/sửa nếu action/permission và context còn hợp lệ; N-102 thiếu object grant; N-103 yêu cầu clearance restricted nên Deny; S-201 thuộc south và Mai chỉ có viewer tại south — có thể đọc khi permission và object policy cho phép nhưng không được sửa. HTML/hydration phải dùng DTO đã được lọc, không chứa raw entity. Việc chuyển tenant phải phân vùng cache và chặn response cũ ghi vào màn hình mới. Mỗi action API được authorize lại, không tin capability do UI gửi.

## 21. Checklist triển khai và ghi nhớ

Khi đưa một view hoặc route web mới vào production:

1. **Biết chính xác view phục vụ action gì:** route, data loader, widget, tab, nested resource, API và command phát sinh đều có policy rõ.
2. **Không nhầm đăng nhập với quyền xem:** authentication xác định actor, còn authorization quyết định xem trang/dữ liệu nào.
3. **Server chịu trách nhiệm:** UI route guard, menu và nút chỉ giúp UX; SSR, API, GraphQL, service PEP và repository phải thực thi quyền.
4. **Tenant và object thật được xác minh:** không tin ID, owner, role, tenant hoặc `canView` từ browser; query có tenant/ACL rõ.
5. **Field-level projection trước khi serialize:** chỉ đưa DTO đã được cấp quyền vào template/SSR/JSON/hydration, không dùng CSS ẩn bí mật.
6. **List/count/search/sort đúng scope:** filter những row/field được phép trước khi phân trang và tính aggregate khi policy đòi hỏi.
7. **Widget, nested view, prefetch có PEP:** quyền vào parent/dashboard không tự mở mọi fragment hoặc child.
8. **Action kiểm lại ở server:** edit/approve/export/download là permission riêng, không dùng `canUpdate` cũ của UI thay quyết định; mutation dùng conditional write.
9. **Cache không trộn subject/tenant:** HTML/JSON/cache/CDN có scope và TTL; client reset khi tenant/target đổi và bỏ response generation cũ.
10. **Fail closed nếu thiếu dữ kiện:** session/role/ACL/PDP lỗi không tạo `Permit`, response lỗi không chứa report/metadata trái quyền.
11. **Chú ý ranh giới trình duyệt:** CSRF cho mutation cookie-based, URL/redirect an toàn, HTML escaping và không để dữ liệu nhạy cảm trong hidden inputs.
12. **Audit hai bước:** quyết định truy cập view và kết quả gửi dữ liệu, rồi audit action riêng; không log token hoặc raw data.
13. **Kiểm thử tất cả các đường tải view:** SSR, SPA loader, JSON API, GraphQL, widget, prefetch, export và route alias với cả case Permit và Deny.
14. **Kiểm tra dữ liệu thực:** đọc HTML source/network, pagination/count, cache và DB side effects; không chỉ nhìn màn hình hay mã HTTP.
15. **Rà soát khi thêm field hoặc widget:** thay đổi schema, role/permission, chủ sở hữu hoặc feature flag có thể tạo đường lộ dữ liệu mới.

**Ghi nhớ:** **View authorization không phải chỉ ẩn hay hiện một component.** Một view an toàn chỉ được render khi actor có quyền vào chức năng và quyền trên **đúng tài nguyên, tenant và ngữ cảnh**, đồng thời mọi row/field trong HTML, hydration, JSON, widget và prefetch đều được lọc **ở server trước khi gửi**. Capability của UI chỉ phản ánh quyền tại thời điểm dựng trang, không thay thế kiểm tra của action API. Kết hợp PEP/PDP/PIP, default deny, DTO allowlist, data scoping, cache isolation và kiểm thử các đường truy cập trực tiếp giúp ngăn BOLA/IDOR lẫn rò rỉ dữ liệu web.
