# View Authorization: Controlling Page and Data Access in Web Applications

A reporting application has the page `/tenants/alpha/reports/R42`. When a user logs in, the frontend renders the **Reports** menu and a **View Details** button. If the UI merely hides the menu for users lacking the role while the server still loads and returns the report via direct URL, another user can guess or copy the link to read unauthorized data. Conversely, the server might properly deny the data API while the template embeds email lists, billing details, or unfiltered prefetch results into the initial HTML/JSON.

**View authorization** is the process of deciding **who is permitted to access a view (screen, page, route, or business interface)** and **precisely which data, components, and actions may appear in that view**, based on subject, action, resource, and context. The goal is not simply making clean menus or locking client routes; the system must **enforce security boundaries on the server**, from data loading through HTML rendering, supplying JSON to SPAs, and handling resulting actions.

This lesson belongs to the **Web authorization** chapter of the **SECURITY_AUTHORIZATION_FUNDAMENTALS** module. It applies distinguishing **authentication** from **authorization**, RBAC/ABAC, object/field-level permissions, tenant isolation, server-side PEP, policy management, auditing, and BOLA/IDOR testing. We examine the same policy across **server-rendered (MVC/SSR)** applications and **single-page applications (SPAs)**, where hiding components is insufficient to protect data.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **accessing a page** from **viewing data inside the page**, **seeing a control**, and **executing an action**.
2. Design permission matrices for routes/views, features, and objects/fields by tenant, role, ACL, state, and context.
3. Enforce permissions on the server when **rendering views, loading data, building view models, returning JSON, prefetching, and calling APIs**.
4. Build UIs that reflect permissions to improve UX while **never using UI as the final enforcement**.
5. Detect data leaks via SSR HTML, hydration payloads, hidden inputs, client state, caches, route prefetching, fragments, and GraphQL nested fields.
6. Handle direct links, deep links, expired sessions, tenant switching, revoked roles/ACLs, concurrent requests, and failing closed.
7. Write TypeScript guards, tenant/ACL-scoped SQL queries, HTTP/render/UI tests, and web authorization attack matrices.

## 2. What Exactly Is a "View"?

In a web context, a **view** can be a server template, a React/Vue page, a route with a data loader, or an admin screen. What they share: the user sees **a UI output built from application data**.

| Target | Example | What needs to be decided? |
|---|---|---|
| **Page / route** | `/reports` | Is the user allowed to enter the report list? |
| **Detail view** | `/reports/R42` | Is the user allowed to view the **real R42**? |
| **View model / DTO** | `{title, owner, metrics}` | Which **fields** may the user receive? |
| **UI component** | `Approve` button, `Payroll` tab | Should this affordance be shown to the actor? |
| **Action/API** | `POST /reports/R42/approve` | Does the server permit **executing** approve? |
| **Fragment / embedded widget** | Report preview in dashboard | Does the fragment improperly reuse the parent page's permission? |
| **Navigation / link** | `Admin` menu, link to export job | May the user discover/list entry points to features? |
| **Download / export** | `GET /exports/job-7/download` | Does the user have permission on the file and download right? |

**Successfully opening a page does not mean all data and actions on that page are permitted.** Someone might be allowed to view a summary dashboard but not the HR roster; read a report but not export it; edit the title but not change the owner. A single view can contain **multiple distinct authorization boundaries**.

### A Tenant-Based Example

Suppose An has these permissions:

| Tenant | Role | Example permissions | Resources |
|---|---|---|---|
| `alpha` | `report_editor` | `report:list`, `report:read`, `report:update` per object policy | R42 owned by An, R99 owned by Bình |
| `beta` | `report_viewer` | `report:list`, `report:read` per object policy | B17 readable only if ACL allows |
| `gamma` | No membership | No permissions | Cannot view gamma data |

Successful login proves only An's identity; the **Reports** menu can be shown because An holds `report:list` in alpha. However, a direct link to `/reports/R99` must be blocked if An lacks object-level `report:read` on R99, even though the URL exists and both belong to alpha.

## 3. Authentication, View-Level, and Data-Level Authorization

A detail page request must pass through independent checks:

```text
Authentication:
  Who is the caller? Is the token/session valid?

View-level authorization:
  Does the subject hold view:report_details / report:read_view
  or the cataloged page action?

Object-level authorization:
  Does the requested report belong to the right tenant, owner/ACL,
  or policy-permitted relationship?

Field-level authorization:
  Which fields of the report belong in the DTO/HTML/JSON?

Action-level authorization:
  Should Update/Approve/Export buttons appear?
  If the user calls the action API directly, will the server actually Permit?
```

You **do not have to** create a separate `view:*` permission for every URL. If a detail page exists solely to read a report, it can map to `report:read` and check the exact resource. If an admin page houses many features, it may require `admin:open_console` at the view level **plus** individual feature permissions. What matters is **explicit mapping**, never implicitly treating an openable URL as proof of permission.

### Do Not Confuse Three Distinct Levels

- **Access to route:** may the path be used to render a page? May require authentication and a general permission.
- **Access to data:** which rows/fields may be read? Must depend on canonical data and server policy.
- **Ability to act:** may update, approve, delete, or export commands be called? Must be checked **at the executing endpoint/use case**, not merely via whether a button is shown or hidden.

A page may show a disabled button to explain "Approver permission required" as a UX design, but should never leak sensitive data or unauthorized metadata in tooltips, HTML attributes, or JavaScript state.

## 4. Design Principles for View Authorization

1. **Deny by default:** routes/views/actions without defined policies or missing required facts never open automatically to all users.
2. **Server as authority:** browsers can modify local state, DOM, routes, query params, and call APIs directly. Never use those as proof of permission.
3. **Least privilege:** views receive only the subset of fields/rows needed for display, never a full entity hidden later via CSS.
4. **Separation of concerns:** authn identifies the actor; route guard checks access; data service/repository enforces rows/objects; view model projects fields; command service enforces actions.
5. **Tenant isolation:** tenant from hostname/path/header is only a candidate until verified against membership/session binding; the real object must belong to that tenant.
6. **Object-level checks:** do not merely check `viewer` role and load a record by ID; check owner, ACL, classification, and current conditions.
7. **No hidden shortcuts:** SSR loaders, JSON APIs, GraphQL resolvers, RPCs, file endpoints, preview fragments, and caches must all be protected.
8. **Fail closed:** permission service timeouts, missing roles/ACLs, or invalid attributes must never default to `Permit`.
9. **Audit without leakage:** log decisions and outcomes in a controlled manner without logging full HTML, tokens, PII, or denied view contents.
10. **Revalidation:** roles, tenants, report state, and sessions can change after a page renders; every new action or data fetch must re-check per commitment.

## 5. View, Role, Action, and Object Matrix

A product might catalog views as follows:

| View / route | View entry permission | Data conditions | Separate actions in view |
|---|---|---|---|
| `/reports` | `report:list` | Tenant + owner/ACL row filter, classification | `report:create` if create button exists |
| `/reports/:id` | `report:read` | Object-level `report:read` on real ID | `report:update`, `report:share` |
| `/reports/:id/edit` | `report:update` | Object update grant + `draft` status | Submitting PATCH still rechecks |
| `/reports/:id/history` | `report:history_read` | Revision/audit ACL and field policy | Does not grant export history |
| `/reports/:id/approval` | `report:approve` | Assigned approver, SoD, MFA | POST approve needs separate check |
| `/admin/users` | `user:list` or `admin:open_users` | Tenant scope + user directory ACL | Separate `user_role:assign` |
| `/exports/:jobId` | `export:status_read` | Job owner/tenant/ACL | Separate `export:download` |
| `/support/view-as/:user` | `support:impersonate` to initiate | Actor/target/ticket/tenant/TTL | All subsequent views remain in support scope |

This is only an **illustrative policy**, not a mandatory role standard. In complex UIs, each tab/widget can carry its own permission. If an admin menu displays based on a broad `admin` permission while individual pages lack guards, the app may suffer BFLA. If pages are guarded yet underlying queries omit tenant/ACL checks, BOLA/IDOR may occur.

### Should an Edit Page Be Checked Before Loading the Form?

Yes: the edit route must block unauthorized access even if the backend PATCH is already secure. This prevents leaking editing details, drafts, or metadata and reduces confusing UX. However, **a Permit when rendering the form must never be reused as a Permit when submitting**: ownership, state, role, or MFA can change while the user has the form open.

## 6. Flow of a Protected SSR/MVC Request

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
    R->>I: Authenticate session; verify tenant membership
    I-->>R: Verified subject + tenant context
    R->>S: Load report detail view using verified context
    S->>DB: Resolve R42 in tenant alpha
    DB-->>S: Canonical report metadata
    S->>D: Authorize(report:read, R42, subject, context)
    D-->>S: Permit / Deny / Indeterminate
    alt Permit
        S->>S: Project DTO/fields, compute UI capabilities
        S-->>R: Authorized view model
        R-->>U: HTML/SSR payload with only permitted data
    else Not Permit
        S-->>R: Deny / unavailable, containing no report data
        R-->>U: Login redirect / 403 / 404 / safe error
    end
```

In SSR or server template models, data can sit **directly inside the returned HTML**. Therefore authorization conditions must be verified **before putting any sensitive data into the template**. If an API/loader returns a full entity and only renders permitted fields, the entity still risks being serialized into hydration data or debug payloads. Construct an **allowlisted view model** containing only permitted fields before serialization.

### Order Can Vary Based on Requirements

Some systems check page permissions before querying the resource to save load; others must resolve resource metadata first so the PDP can evaluate owner/ACL. Both are valid as long as **no unauthorized data is emitted**, all necessary conditions are checked, and missing facts never fall back to allow.

## 7. SSR, SPA, and Client Routing: Similarities and Differences

| Model | How the view is built | Where the server must enforce |
|---|---|---|
| **MVC/server template** | Server renders HTML with data model | Controller/service retrieves only authorized data and fields |
| **SSR (React, Vue, etc.)** | Server builds HTML, possibly with serialized state | Server loader/route + data policy; sanitize/project hydration payload |
| **SPA/client-side router** | Browser renders components; calls APIs for JSON | All data APIs/GraphQL/action endpoints; client route guards are UX only |
| **Hybrid SSR + client navigation** | First load SSR, subsequent transitions call loaders/prefetch | Both SSR page and loader/data actions; all flows share the same policy |
| **Static page + personalized API** | Public HTML, personal data fetched afterward | Data APIs must authorize; static assets never embed secrets |

In an SPA, users can change `canViewReport=true` in DevTools, so client route guards **cannot be the final protection layer**. Still, they remain helpful for navigation: redirect unauthenticated users to login; show error/empty states when unauthorized; hide features no longer usable when roles change. Modifying the UI does not change permissions on the server.

### A Common Mistake in SSR

```ts
// WRONG: server returns full report to client and UI hides fields itself.
const report = await db.reports.findById(req.params.id);
return renderPage("ReportDetail", {
  report,                 // may be serialized into HTML/hydration JSON
  canSeeSalary: false,    // affects rendering only, does not remove data
});
```

Fix by fetching the report in the right tenant, checking object permissions, **projecting permitted fields on the server**, and passing only the safe DTO to the template/renderer. Never rely on CSS `display:none`, hidden inputs, hidden props, JSON inside `script` tags, or client bundles to store secrets hoping users will not look.

## 8. TypeScript: Checking View Read Permissions on a Specific Report

To illustrate, let us design a service returning a DTO for a report detail screen. Requirements: the user has `report:read` in the tenant; the report is in the right tenant and permitted by owner/ACL reader/editor; restricted reports can only be viewed if the subject holds matching clearance. The financial estimate field `financeEstimateMinor` requires a **separate permission** `report:finance_read`.

### 8.1. Defining Trusted Fact Sources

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
  tenantId: string;       // from server-side tenant resolution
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
  financeEstimateMinor: number; // not public by default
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
  canUpdate: boolean;        // UX hint only
  canExport: boolean;        // not an authorization token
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

**Important assumption:** `SubjectFacts` and `VerifiedContext` must be produced by trusted authn/session/PIP layers, and `ReportRecord` must come from a tenant-predicated repository. TypeScript only type-checks at development time; it does not validate JWTs, memberships, JSON, or ACL sources at runtime. Production adapters must runtime-validate required facts and verify permission revisions/freshness.

### 8.2. Object-Level View Decision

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

A `Permit` decision confirms only that the user may view the **specific report under evaluation**. It does not authorize returning the raw database record. Another target, even on the same path differing only by ID, must be resolved and checked separately. For reports in another tenant, stop at the boundary and never supply title, owner, or data "just for error messages."

### 8.3. Building an Allowlisted View Model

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
  // Once Permitted, permissions are guaranteed present in the sample policy.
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
    // Example: export needs its own permission, checked additionally at export API.
    canExport: permissions.includes("report:export"),
  };

  // Field-level allowlist: never dump the raw entity into the DTO.
  if (permissions.includes("report:finance_read") &&
      subject.clearance === "restricted" &&
      Number.isSafeInteger(report.financeEstimateMinor)) {
    view.financeEstimateMinor = report.financeEstimateMinor;
  }
  return view;
}
```

The fields appearing in HTML/JSON include only `id`, `title`, `status`, capability hints, and `financeEstimateMinor` **when authorized**. Other fields on the record (such as `ownerId`, ACLs) are never serialized automatically.

**Points to note:**

- `canUpdate` and `canExport` are **UI hints**, not grants. If a user calls PATCH/export directly over HTTP, that action's service must still verify all permissions, object/status, and context.
- The `canExport` capability only permits **displaying the affordance** based on basic permissions. Actual exports may need MFA, row quotas, field restrictions, or job permissions; thus the UI may show a button that the server later denies if conditions are unmet.
- For financial fields, a field can be **unreadable** even when the report itself is readable. If field facts are missing or values fail schema checks, never "temporarily display it for debugging."
- In real products, code reviews must verify that permissions/clearances match field policies. Never use a broad `report:read` to unlock all sensitive data.
- To prevent responses from carrying invalid or malformed numbers, validate all record attributes in the adapter before building the DTO, rather than waiting for `projectReportDetailView` to check a few fields.

## 9. View-Loading Service and Server Route Handler

A route may receive `reportId`, yet **must not trust** `subjectId`, `ownerId`, or `tenantId` in the body/query to grant access.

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

// Pseudocode: framework builds ctx from verified session/token and membership.
async function reportDetailWebHandler(req: WebRequest) {
  const ctx = await requireVerifiedRequestContext(req);
  const result = await reportViewService.loadDetail(
    ctx, req.params.reportId,
  );
  if (result.kind === "not_found_or_denied")
    return renderGenericNotFoundOrDenied();
  if (result.kind === "unavailable")
    return renderSafeUnavailable();

  // render receives only the allowlisted model, never the DB record.
  return renderServerPage("ReportDetail", result.model, {
    cacheControl: "private, no-store",
  });
}
```

This example is pseudocode with application-defined helpers; `auditViewDecisionSafely` must enforce audit failure rules (if auditing is mandatory, never leak data when logging fails). The crucial point is that **no path passes `ReportRecord` directly to the template**. In production, when concealing a report's existence, also examine response contents, headers, and timing/error messages to limit enumeration.

### What If the Server Renders Successfully and Then the User's Role Changes?

An HTML page already sent cannot be "recalled" from the browser. However, all subsequent data fetches and mutations must recheck current permissions. For sensitive data, use short timeouts, restrict caching, and implement session-update mechanisms; never mistake "the frontend hid the button" for API permissions being revoked.

## 10. Conditional UI Rendering Is UX, Not Authorization

In an SPA or after SSR, a component may receive `model.canUpdate`:

```tsx
// Illustrative JSX snippet; model has already undergone server-side
// authorization and projection. UI does not grant permissions.
function ReportDetail({ model }: { model: ReportDetailView }) {
  return (
    <main>
      <h1>{model.title}</h1>
      <p>Status: {model.status}</p>
      {model.financeEstimateMinor !== undefined && (
        <p>Estimate: {model.financeEstimateMinor}</p>
      )}
      {model.canUpdate && (
        <a href={"/reports/" + model.id + "/edit"}>Edit</a>
      )}
      {model.canExport && (
        <button type="button">Request Report Export</button>
      )}
    </main>
  );
}
```

The `model.canUpdate` flag can be altered in the browser via DevTools; users can also open the edit route directly or send a `PATCH`. Therefore the real action requires a **server command** `report:update` with its own authorization. The export button in the example illustrates display only: when wired to a real handler, it sends a request to an export API that enforces `report:export`, owner/ACL, tenant, and file/field limits; the button's presence must never be treated as confirmation of permission.

### Avoiding Flashes of Sensitive Content Before Authorization Completes

An SPA might initially render cached data from a previous tenant before checking permissions, creating a **flash of unauthorized data**. For sensitive views, do not render data not yet bound to the right actor/tenant/session, and only use caches with proper scoping/freshness. A loading skeleton or waiting view with no real data is safer than rendering first and hiding afterward.

## 11. SQL: List Views Must Filter Rows Before Pagination

For `GET /reports`, the `report:list` permission grants **access to the list feature**, not visibility into every report. To protect the list, retrieve the set of records matching **tenant, owner/ACL, and classification**. Example query for a user with `internal` clearance showing only `internal` reports:

```sql
-- PEP has verified subject, tenant, and report:list permission.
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

This is an **illustrative** policy; if `restricted` clearance and group/assignment permissions are permitted by policy, the predicate will differ. SQL optimization is valid only when its predicate is semantically equivalent to the real PDP decision; never omit Denies, ACL expirations, field classifications, or other context checks just because they are hard to query.

### Never Paginate First and Filter Permissions Afterward

Anti-pattern: query 100 reports across the tenant, apply `LIMIT 20`, and then filter object authorization in application code to return 3 records. This causes:

- Inconsistent pagination and empty pages even when permitted records exist further down.
- Indirect leakage of counts/existence via totals or page numbers.
- Wasted resources and potential leaks of raw records in logs, caches, or serializers if a pipeline forgets to filter.

Ideally, **the query returns only permitted rows** before sorting/limiting/counting. If policy requires calling a separate PDP per record, design pagination over the permitted result set and ensure raw rows are never emitted; at scale, consider materialized ACL indices, policy-engine-generated query filters, or a verified secure query model.

### Counts, Search, and Sorting Also Carry Information

`GET /reports?status=confidential&sortBy=financeEstimateMinor` can leak forbidden fields through sort order, matching results, or counts, even when the field itself is omitted from JSON. Therefore, separate permissions or policies are needed for **filtering/sorting/searching/faceting/counting**, not only for returned fields. Never interpolate client-supplied column names directly into SQL; use a server-mapped allowlist of columns.

### Limiting Database Privileges and RLS

Row-level security (RLS) can provide defense-in-depth for tenant/object rows. In systems using connection pools, tenant context passed to the DB must be scoped strictly to the **right transaction/connection**, preventing context reuse from prior requests. RLS does not automatically decide page permissions like `report:list`, field-level rules, or export permissions; the service PEP still needs business checks.

## 12. Deep Links, Nested Views, Widgets, and Parent–Child Permissions

Hiding a link from a menu **does not remove the route**. Someone can open `/reports/R99` directly from a bookmark, browser history, an old email, or an HTTP tool. The server router must continue checking subject/action/resource, never assuming the user arrived through the list page.

### Nested Resources

```http
GET /projects/P7/reports/R42
GET /reports/R42/comments/C9
GET /reports/R42/attachments/A3
```

A controller might verify Alice can view project P7 and then load report R42 by ID without **verifying R42 belongs to P7**. That is an object relationship bug. Or it checks report R42 but downloads attachment A3 belonging to another report, leaking the file.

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

The query above only **resolves the real parent–child relationship**; the service must still verify `report:read` permission and the report's object ACL, plus project permission if policy requires it. Viewing a project does not automatically allow viewing all nested files/conversations unless policy explicitly defines inheritance.

### Dashboard Widgets

A dashboard may combine multiple data sources:

| Widget | Permissions to consider |
|---|---|
| Team report statistics | `report:summary_read`, tenant, and aggregate limits |
| Recent reports | `report:list` + per-row object-level checks |
| Projected budget | `budget:read` + field/classification |
| Administrative activity | `audit:read` and audit scope |
| Export jobs | `export:status_read` on the specific job/file |

**Permission to open the dashboard does not cascade to every widget.** When a widget is unauthorized, the server can return a view model omitting that widget or a safe placeholder. Never send raw widget payloads to the browser and hide them only with CSS; never return labels/tooltips reflecting forbidden data.

### Template Partials / Reusable Components

A partial named `ReportSummaryCard` might be reused on both the list page and an admin page. If the partial runs queries using a service account or assumes every caller is already authorized, a new usage site can leak data. Prefer **partials receiving pre-authorized view models** rather than reading arbitrary resources; if a partial/component must load its own data, it or its service is responsible for enforcing the same policy.

## 13. SSR Hydration, Preloading, Prefetching, and Invisible Leaks

An application may return initial HTML with data serialized into JavaScript so the frontend can hydrate. Even when information is not rendered visually on screen, **users can inspect the HTML response and network traffic**.

### 13.1. Hydration State Must Be Filtered

```html
<!-- WRONG: sensitive figure present in HTML even if component does not render it. -->
<script id="initial-state" type="application/json">
{"report":{"id":"R42","title":"Summary","bankAccount":"123-PRIVATE"}}
</script>
```

Putting `bankAccount` into a script tag, hidden input, `data-*` HTML attribute, or app state has the same consequence: the data **has left the server**. View authorization must complete **before constructing the payload**, not merely before React rendering. Beyond authorization, when serializing JSON/HTML, encode/escape properly to avoid injection/XSS bugs; encoding does not replace authorization.

### 13.2. Route Prefetching and Preloading

Frameworks may automatically fetch data for nearby links or upcoming routes. Suppose a user is allowed to see the list but not details of R99; a prefetch endpoint for R99 must never return the entity just because "nobody has opened the page yet." **Prefetch is a real data-read request** and must obey the exact same function/object/field policy as a user click.

Tests must inspect the browser's Network tab, not just rendered HTML. HTTP preloads, batched APIs, router data loaders, speculative navigation, or stale caches from prior sessions can hold data absent from the visible UI.

### 13.3. Server-Side Streaming

SSR streaming may send an HTML shell before inner data is checked. That is acceptable for a shell **containing no sensitive data**, but a data fragment must never be streamed before the PDP returns Permit. When rendering multiple regions, each data boundary must have its own decision. If a check fails mid-stream, sensitive bytes already sent cannot be "recalled"; check before every sensitive section.

### 13.4. Server Errors and Debug Payloads

Stack traces, error pages, serialized loader states, log objects, and developer overlays can contain raw reports or session/role data. Production needs non-disclosing error handling; 403/404 templates must never receive raw entities to build explanations. A client-side error boundary cannot rescue data already sent over the network.

## 14. Caching, Tenant Switching, and Late-Arriving Responses

View authorization must also hold when **context changes over time**. Suppose tab A is in tenant `alpha` loading report R42, and tab B switches the user to tenant `beta`; the late response for R42 arrives and overwrites the beta screen. Even though the backend processed each request under its initial tenant, the UI mixes data and risks the user acting on the wrong context.

### Cache Keys Must Be Scoped

| Cache type | Constraints to consider |
|---|---|
| **SSR HTML / reverse proxy / CDN** | Identity/session, tenant, authorization; avoid public caching of personalized pages |
| **JSON/data loader** | Subject, tenant, canonical resource ID, field set, role/ACL revision |
| **Client query cache** | Subject, tenant, view/route, resource ID, filters, generation |
| **Authorization decision** | Subject, action, resource, tenant, policy revision, context, expiry |
| **Fragment/widget** | Partition by tenant/user/field permissions of the widget |
| **Export job/file** | Job owner, tenant, file permission, TTL, and state |

For sensitive user-specific HTML/JSON, `Cache-Control: private, no-store` can **prevent caches from storing responses** in high-protection scenarios. This cache directive must align with proxy/CDN configuration and must never be relied upon alone if the origin still has authorization flaws or a cache layer intentionally ignores headers. `Vary: Cookie` is no substitute for safe cache partitioning and may be unsuitable in many architectures; design an explicit cache policy.

### Updating UI Safely When Switching Tenant/Target

1. Include subject ID, verified tenant, and resource ID in query/cache keys; never use a bare key like `["report", id]` in multi-tenant apps where IDs can collide.
2. When tenant or impersonation target changes, clear/hide current view data, selections, draft forms, pagination, and tenant-specific widgets.
3. Tag requests with a context **generation/version**; on arrival, render only if generation/tenant still match. Canceling in-flight requests helps, but **does not guarantee** an older response has not already rendered.
4. Even if the UI holds stale data, the server must never accept client-sent `tenantId` or `reportId` as authorization. Actions must re-verify within the context of the **incoming request**.
5. If a session/permission is revoked, old responses already delivered to the browser may linger on screen; clearing views and revalidating aids UX/freshness, while real protection resides in data/action APIs.

### Caching After ACL or Ownership Changes

If Alice transfers ownership of R42 to Bob, Alice's cached view model may hold data no longer permitted. Set TTLs/invalidation or entitlement/resource revisions meeting **revocation commitments**. Never fall back to a pre-revocation cached `Permit` when the PDP/PIP fails. For sensitive permissions, recheck on new requests rather than keeping populated HTML cached indefinitely.

## 15. Views and Actions: Forms, CSRF, Double Submit, State Changes

An edit page may render a form because `canUpdate=true` at render time. While the user types, the report may move from `draft` to `locked`, ownership may change, or the `editor` role may be revoked. When the user submits:

```http
PATCH /api/reports/R42
Content-Type: application/json

{"title":"Revised Draft","version":8}
```

**The service must recheck permissions** at action time:

- Actor/session remain valid, with active membership and `report:update` permission in the right tenant.
- Canonical R42 still belongs to the tenant, and the subject remains a permitted owner/ACL editor.
- Status is still `draft`, version/record has not changed unexpectedly; payload contains only editable fields.
- For cookie-based requests with state-changing effects, enforce framework-appropriate CSRF defense; CSRF protection **differs from** authorization checks.
- Perform writes via conditional SQL/transactions to narrow races between check and commit.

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

This handles **DB-level object/state protection**; the PEP must still verify `report:update` permission, session, tenant membership, and other ABAC conditions. The SQL query does not know roles or MFA when those live in external services. If UPDATE affects 0 rows, never report success; return a conflict or deny error consistent with the non-disclosure contract.

### Hidden Inputs and Capability Flags Are Not Proof of Permission

```html
<!-- This data is browser-controlled and user-modifiable. -->
<input type="hidden" name="ownerId" value="alice">
<input type="hidden" name="canApprove" value="true">
<input type="hidden" name="tenantId" value="alpha">
```

Never use these fields to grant access. The backend reads owner from the record, tenant from the verified context, and approve permission from the PIP/PDP; hidden fields or disabled buttons are not boundaries. If the application uses signed form state or anti-forgery tokens, they protect only their intended scope and **never replace object/role permissions**.

## 16. View Authorization Failures, Responses, and Information Leakage

An authorization decision can end in **Permit**, **Deny**, **Indeterminate**, or require **StepUp** per the PDP contract. Web handlers must never treat these states as a default-true boolean:

| Scenario | Appropriate server behavior |
|---|---|
| Unauthenticated on authn-required route | Redirect to login or return 401 per contract; load no sensitive data |
| Authenticated but lacking page permission | Return 403 or non-disclosing page, containing no protected data |
| User knows ID of resource outside ACL/tenant | Return safe 404/403 per policy, revealing neither owner nor title |
| Session expired | Require re-authentication; do not render stale cached private views |
| Tenant membership revoked | Do not serve tenant resources even if UI retains old menus |
| PDP/PIP unavailable, required attribute missing | Fail closed, return safe/unavailable error, never fall back to Permit |
| View Permitted yet field is restricted | Return view model **omitting the field**; never embed it in another payload |
| Edit page Permitted yet submit action Denied | No side effect; UI updates error/new permissions |
| Step-up required | Route through real verification flow, then **re-evaluate** permissions |
| Mandatory audit fails before data disclosure | Apply fail-closed policy or designed durable audit mechanism |

### 403 or 404?

No single response code fits every product. `403` clearly indicates the logged-in user is forbidden; `404` can reduce leaking an object's existence. If concealing via 404, avoid differences in error messages, owner names, suggested links, or metadata that accidentally expose the record. Still, **timing/behavioral differences may persist**; never claim changing status codes alone completely solves enumeration.

### Can Redirects Leak Information?

A redirect like `/login?return=/reports/R42` may contain identifiers that log/referrer viewers should not see. For sensitive identifiers, use only validated internal return URLs to prevent **open redirects**, avoid placing secrets/tokens in query strings, and choose a controlled way to preserve navigation intent. Error redirects must never include data from the denied resource.

### Feature Flags, UI Guards, and Product Policy

Feature flags typically govern whether a **feature is enabled** for a tenant/group, not whether a user is authorized on a resource. If `enableApprovalUi=true`, the button may show up, yet `POST /approve` still requires `report:approve`, MFA, object, and workflow policies. Conversely, disabling UI via a flag without locking down the API can leave a privileged path open. When rolling out or retiring features, keep server-side **feature availability** and **authorization** synchronized.

### Avoid Exposing Unnecessary Permission Structure

Returning the full role/permission matrix, lists of Denied report IDs, or owner names of secret objects in HTML can expose system structure. Clients typically need only **capability hints for the granted view**, such as `canUpdate=false`; detailed policies and sensitive reason codes belong in controlled audits. Capability hints must also be server-computed, never derived from self-declared roles.

## 17. Auditing, Policy Lifecycle, and Reviewing View Changes

### Logging Events at Security Boundaries

View access produces multiple distinct events: route request, permission decision, data fetch, sent response, and subsequent actions. Audits should be sufficient to answer:

1. **Who:** authenticated actor identity, tenant, session/revision; if impersonating/delegating, log real actor and principal/effective user separately.
2. **What was viewed:** canonical view/action, resource type/ID, permitted field/row groups if needed, policy version.
3. **Decision:** `Permit`/`Deny`/`Indeterminate` and appropriate reason code; never log denied data.
4. **Outcome:** whether HTML/data response succeeded, whether cache hit matched scope, or if view construction failed.
5. **Next action:** PATCH/approve/export are separate events needing separate decision/action audits; a page view does not prove a mutation is allowed.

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

Never log full HTML, hydration JSON, access tokens, cookies, bank account numbers, HR fields, or CSVs. Audit logs themselves require RBAC/ABAC, tenant scoping, retention, and tamper protection per system requirements.

### UI Changes Can Alter the Access Surface

Adding a "Salary Statistics" widget, a preview page, a new field, or a route alias can create a **new data-reading path**. Each change should therefore be reviewed as an authorization change:

- What canonical action does the new route/widget/loader map to?
- Which PIP/repository supplies the data; are tenant/object/field policies enforced?
- Could it serialize data into HTML, caches, hydration, logs, or prefetches?
- Does a legacy API or GraphQL resolver access the same data with weaker policies?
- When roles, ACLs, or policy versions change, how are cached views handled?

Menu correctness must never be the sole security QA criterion; test the actual data transmitted over the network.

## 18. View Authorization Test Matrix

Assumptions: tenant `alpha` has R42 (owner An, `draft`, internal), R99 (owner Bình, private), R77 (owner An, `locked`), R88 (owner An, `restricted`); tenant `beta` has B17. An holds `report_editor` in alpha and `report_viewer` in beta, but has no object ACL on B17. User Minh is a viewer in alpha with ACL read permission on R42, lacking `report:update` and `report:finance_read`. Field `financeEstimateMinor` is separately guarded; two page entry paths exist: SSR and SPA data loader.

| ID | Scenario | Outcome to verify |
|---|---|---|
| V01 | An directly opens `/reports/R42` in tenant alpha | HTML/JSON contains only permitted data and fields |
| V02 | Unauthenticated user opens detail view | Safe login/401; no protected data |
| V03 | Minh viewer opens ACL-shared R42 | Can read basic content, receives no edit permission |
| V04 | An opens Bình's R99 via known URL | 403/404, never leaks title/owner/record |
| V05 | An opens B17 in alpha or beta context without ACL | Cannot access report despite knowing ID |
| V06 | User without gamma membership requests `/tenants/gamma/reports/:id` | Cannot establish tenant context via arbitrary URL |
| V07 | Client appends `?role=admin&canRead=true` | Does not alter server decision |
| V08 | Report menu hidden, user calls list API directly | API still checks `report:list` and row scope |
| V09 | Report menu shown, user clicks unauthorized R99 | Detail view still denied at object level |
| V10 | An opens `/reports/R77/edit` when report is locked | Does not render edit view as permitted; PATCH also denies |
| V11 | Minh alters `model.canUpdate=true` in DevTools | Does not grant `report:update` at API |
| V12 | User with only `report:read` calls `POST /reports/R42/export` | Export action denied without `report:export` |
| V13 | Page rendered update button, then R42 owner changed before submit | Service/SQL conditional update blocks unauthorized side effect |
| V14 | Report is restricted, An has internal clearance | Does not render restricted view |
| V15 | Minh reads R42 lacking `report:finance_read` | HTML, hydration JSON, data API all exclude financeEstimateMinor |
| V16 | User has field permission but lacks object read on R99 | Field permission does not unlock the object |
| V17 | Template passes raw DB entity then hides sensitive field with CSS | Test fails if field appears in response source/network |
| V18 | SSR hydration holds raw finance field though UI omits it | Test fails; unauthorized fields must not serialize |
| V19 | SPA route prefetches R99 before user clicks | Prefetch denied, raw R99 not fetched |
| V20 | SSR streaming sends restricted fragment before PDP returns Permit | Test fails; sensitive fragment must not flush early |
| V21 | Old route alias/version `/v1/reports/R99` | Cannot bypass the object policy |
| V22 | Dashboard widget queries R99 directly using service account | Widget must enforce subject/tenant/object; no data leak |
| V23 | Parent project P7 valid, report path does not belong to P7 | Does not falsely grant parent–child authorization |
| V24 | Attachment ID from another report embedded in R42 view | Attachment denied if relation/permission invalid |
| V25 | GraphQL nested report comments have different ACL | Child resolver checks object/field permissions |
| V26 | List permits 3 rows, SQL query fetches whole tenant and filters post-LIMIT | Test checks pagination/counts leak no metadata and return exact authorized rows |
| V27 | User sorts/searches/filters by unauthorized financial field | Forbidden field cannot be used for inference |
| V28 | SSR HTML publicly cached at CDN, another user opens same URL | Previous actor's private HTML never served |
| V29 | Client cache key omits tenant, ID 42 exists in both tenants | Does not display old tenant's record upon switch |
| V30 | Alpha response arrives after UI switched to beta | Stale response does not render into beta view |
| V31 | User changes impersonation target while cache holds R42 | Does not mix view models across targets/actors/sessions |
| V32 | An's role/ACL revoked after page render | Subsequent data fetch/action rechecks per commitment |
| V33 | PDP/PIP times out during page render | Fail closed/unavailable, never render stale cached out-of-scope data |
| V34 | Owner/tenant/classification metadata missing or bad schema | Never defaults permissively to Permit |
| V35 | `StepUpRequired` for sensitive view | Not shown before step-up, re-evaluated after verification |
| V36 | Form PATCH sends client-declared `ownerId` or `tenantId` | Server ignores these as permission basis |
| V37 | Error/403 HTML contains raw report or owner name | No data leaked in errors/stacks/debug payloads |
| V38 | Redirect return URL contains external domain or token | Open redirect blocked, no secrets in query |
| V39 | Export job status viewable, download link belongs to another user | Download API checks permissions on job/file independently |
| V40 | View request returns Permit, mandatory audit fails | Handled per audit policy, never silently discloses data |
| V41 | Admin menu enabled by feature flag without permission | Server-side admin features remain uncallable |
| V42 | Page switches tenant while old WebSocket subscription stays alive | Subscription/events keep right tenant/permissions per policy |
| V43 | Hidden input `canApprove=true` tampered in browser | Cannot approve without action/object/workflow permissions |
| V44 | Role has list permission, Bob's private report unreadable | List queries, counts, and exports omit private reports |
| V45 | SSR and SPA loader share resource with mismatched policies | Integration test catches mismatch; neither path leaks |

### Criteria for Evaluating a Test Case

**Never assert HTTP status alone.** For V04/V15/V17/V18/V19, inspect HTML source, inline JSON, API responses, and prefetch data. For V28/V29/V30, inspect caches and response ordering, not merely the final UI in a single run. For V13, verify DB/outbox **remain unchanged**. For V26/V27, check totals, ordering, filters, and real metadata. For V40, verify logs/audits contain no secrets.

Include both **valid Permit** and **Deny** cases: an implementation returning 403 everywhere might "pass" all negative tests while breaking business functionality. Every significant role/tenant needs at least one authorized object fixture and one unauthorized object fixture within the same tenant to catch BOLA, rather than testing only across tenants.

## 19. TypeScript Unit Tests and View Integration Tests

### 19.1. Unit Tests for Object Policy and View Projection

These tests use the types and functions from Section 8 with Jest/Vitest `expect` syntax. They verify **functional permissions, object grants, tenants, classifications, field omission, and UI capabilities**, yet do not replace real HTTP rendering and SQL verification.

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
  title: "Quarterly Report",
  status: "draft",
  classification: "internal",
  financeEstimateMinor: 120000000,
  version: 8,
};

const r99: ReportRecord = {
  ...r42, id: "R99", ownerId: "binh", readerIds: [],
};

// 1. Permitted to read authorized resource.
expect(authorizeReportDetailView(an, ctx, r42).effect)
  .toBe("Permit");

// 2. Object in same tenant but not owner/reader/editor.
expect(authorizeReportDetailView(an, ctx, r99).effect)
  .toBe("Deny");

// 3. Cannot use alpha permissions on beta report.
expect(authorizeReportDetailView(
  an, ctx, { ...r42, tenantId: "beta" },
).effect).toBe("Deny");

// 4. Invalid session.
expect(authorizeReportDetailView(
  an, { ...ctx, sessionValid: false }, r42,
).effect).toBe("Deny");

// 5. Missing report:read permission.
expect(authorizeReportDetailView(
  { ...an, permissionsByTenant: { alpha: ["report:update"] } },
  ctx, r42,
).effect).toBe("Deny");

// 6. Restricted classification requires matching clearance.
expect(authorizeReportDetailView(
  an, ctx, { ...r42, classification: "restricted" },
).effect).toBe("Deny");

// 7. Required owner attribute invalid.
expect(authorizeReportDetailView(
  an, ctx, { ...r42, ownerId: "" },
).effect).toBe("Indeterminate");

// 8. View model must exclude unauthorized financial field.
const safeView = projectReportDetailView(an, ctx, r42);
expect(safeView.title).toBe("Quarterly Report");
expect(safeView.canUpdate).toBe(true);
expect(safeView.canExport).toBe(false);
expect("financeEstimateMinor" in safeView).toBe(false);
expect("ownerId" in safeView).toBe(false);
expect("readerIds" in safeView).toBe(false);

// 9. Viewer with read ACL only has no edit capability.
const minh: SubjectFacts = {
  ...an, id: "minh",
  permissionsByTenant: { alpha: ["report:read"] },
};
const minhCtx: VerifiedContext = { ...ctx, subjectId: "minh" };
expect(authorizeReportDetailView(minh, minhCtx, r42).effect)
  .toBe("Permit");
expect(projectReportDetailView(minh, minhCtx, r42).canUpdate)
  .toBe(false);

// 10. Outputs data only when field permission and clearance match.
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

// 11. Locked report remains viewable, but not editable in example.
expect(projectReportDetailView(
  an, ctx, { ...r42, status: "locked" },
).canUpdate).toBe(false);

// 12. View service must never serialize an un-Permitted resource.
expect(() => projectReportDetailView(an, ctx, r99))
  .toThrow("view_not_authorized");
```

### 19.2. Testing Real HTTP/SSR Views

Unit tests do not prove templates or the SSR runtime receive only `ReportDetailView`. End-to-end verification should:

1. Create two users **An** and **Bình** in tenant alpha, plus a user in beta, with distinct report owners/ACLs.
2. As An, call `GET /reports/R42` and `GET /reports/R99`; assert status and inspect the **entire HTML source** for R99's title, owner, financial fields, or hidden script data.
3. Call the data-loader/JSON endpoint used by the browser for the same route; assert the response body contains **only allowed fields** and no raw entity.
4. Use a browser to inspect the **Network** tab while hovering/prefetching R99 links, during client navigation, on SSR reloads, and when rendering dashboard widgets.
5. Switch tenant alpha→beta while an alpha request is in flight; verify the stale response does not update the beta screen; cache keys are partitioned by user/tenant.
6. Use browser DevTools to tamper with `canUpdate` or hidden `ownerId` and send PATCH directly; assert DB stays unchanged if actor/permission/object is invalid.
7. Lock a report, revoke a role, revoke an ACL, and force PDP timeouts; verify HTML/API/jobs/files leak no data or create out-of-policy side effects.
8. Inspect cache response headers, reverse proxy/CDN behavior, and access by other users requesting the same URL.

To test races, first load a valid view, then transfer ownership before submitting PATCH. Expect the stale view in the open tab to still display the old button, yet **PATCH is denied or conflicts**, with zero unauthorized DB/outbox updates. This verifies the distinction between **UI capabilities at render time** and **authorization at action time**.

### 19.3. Test Coverage by Entry Point, Not a Single URL

A detail screen may be accessed via SSR routes, SPA loaders, mobile/web JSON APIs, GraphQL, thumbnail previews, and PDF exports. Testing only the HTML route leaves the remaining data paths exposed to BOLA. Build a matrix covering:

| Data source / entry point | PEP to check | Core assertion |
|---|---|---|
| SSR `GET /reports/:id` | Authn + tenant + object + field | HTML/hydration matches scope |
| JSON `GET /api/reports/:id` | Function + object + field | Body contains no unauthorized records/fields |
| List `GET /api/reports` | `report:list` + row filter | Counts, pagination, and rows match |
| GraphQL `report(id)` | Object resolver + nested fields | No nested object/field leaks |
| Widget `GET /dashboard/report-preview` | Widget subject/tenant scope | Entering dashboard alone is insufficient |
| Prefetch/data loader | Same policy as target route | Forbidden data never fetched into cache |
| Export/download | Export/file permission, tenant, object/field | File contains no out-of-scope data |
| Command PATCH/approve | Action permission + conditional write | Deny produces zero side effects |

## 20. Case Study Exercise: A Dashboard Leaking Data Despite Hidden Buttons

A SaaS application serves two tenants `north` and `south`. User Mai is `editor` in north and `viewer` in south. Reports:

| Report | Tenant | Owner | Classification | Status |
|---|---|---|---|---|
| `N-101` | north | Mai | internal | draft |
| `N-102` | north | Nam | internal | draft |
| `N-103` | north | Mai | restricted | locked |
| `S-201` | south | Mai | internal | draft |

Mai lacks `restricted` clearance. Nam has not shared N-102 with Mai. The app exposes:

```http
GET   /tenants/:tenantId/reports/:reportId
GET   /api/reports/:reportId
GET   /api/reports?status=...
PATCH /api/reports/:reportId
POST  /api/reports/:reportId/export
```

The frontend hides the Reports menu when `report:list` is absent and hides the Edit button when `report:update` is absent. However, the SSR loader runs:

```ts
// Intentionally flawed for analysis.
async function loadReportPage(req: WebRequest) {
  const report = await db.reports.findById(req.params.reportId);
  return {
    report, // full entity
    canUpdate: req.user.roles.includes("editor"),
  };
}
```

Additionally, the app caches view results under `["report", reportId]`, and during tenant switching, in-flight requests are not tagged with a generation.

**Analysis tasks:**

1. Point out the differences between **page permission**, **report object-level**, **field-level**, **update/export actions**, and **tenant context** in this example.
2. If Mai accesses N-101, N-102, N-103, and S-201 in tenants north and south, what conditions must the server check before producing HTML? Which reports are readable under the assumed policy?
3. Why are an un-tenant-scoped `findById` and a global `roles.includes("editor")` dangerous?
4. If the template does not render `financeEstimateMinor` yet SSR state contains raw `report`, does a leak occur? Explain how to inspect HTML source/Network.
5. Propose a `ReportViewService.loadDetail(ctx, reportId)` signature using a verified context, tenant-scoped query, and an allowlisted DTO.
6. Design cache keys, TTL/invalidation, and generations so reports are never mixed between north/south or after owner/role changes.
7. If Mai opens form N-101, ownership transfers, and then Mai clicks Save, what conditions must the PATCH API and SQL re-verify?
8. List tests for direct routes, prefetch, GraphQL/widgets, list/counts, downloads, tenant switching, role revocation, 403/404, and PIP timeouts.
9. Explain why "fixing" the UI by adding `disabled` to the Update button is not an authorization patch.

**Hint:** N-101 may be Permitted for read/edit if actions/permissions and context remain valid; N-102 lacks an object grant; N-103 requires `restricted` clearance so it is Denied; S-201 belongs to south where Mai is only a viewer—readable if permissions and object policy allow, but not editable. HTML/hydration must use a filtered DTO containing no raw entity. Tenant switching must partition caches and discard stale responses targeting the new screen. Every action API re-authorizes, never trusting UI-submitted capabilities.

## 21. Deployment Checklist and Takeaways

When shipping a new view or web route to production:

1. **Know exactly which action the view serves:** routes, data loaders, widgets, tabs, nested resources, APIs, and triggered commands all have explicit policies.
2. **Never confuse login with view access:** authentication identifies the actor, while authorization decides which pages/data may be seen.
3. **Server bears responsibility:** UI route guards, menus, and buttons aid UX; SSR, APIs, GraphQL, service PEPs, and repositories must enforce permissions.
4. **Verify real tenant and object:** never trust IDs, owners, roles, tenants, or `canView` from the browser; scope queries explicitly by tenant/ACL.
5. **Project fields before serialization:** pass only authorized DTOs into templates/SSR/JSON/hydration; never hide secrets via CSS.
6. **Scope lists/counts/searches/sorts:** filter allowed rows/fields prior to pagination and computing aggregates when policy requires.
7. **Widgets, nested views, and prefetches have PEPs:** entering a parent/dashboard does not unlock every fragment or child.
8. **Actions recheck on the server:** edit/approve/export/download are distinct permissions, never using stale UI `canUpdate` as decisions; mutations use conditional writes.
9. **Caches never mix subjects/tenants:** HTML/JSON/CDN caches have scope and TTL; client resets on tenant/target change and drops stale generation responses.
10. **Fail closed when facts are missing:** session/role/ACL/PDP errors never produce `Permit`, and error responses contain no unauthorized reports/metadata.
11. **Mind browser boundaries:** CSRF for cookie-based mutations, safe URLs/redirects, HTML escaping, and no sensitive data in hidden inputs.
12. **Two-step auditing:** log view access decisions and data delivery outcomes, plus separate action audits; never log tokens or raw data.
13. **Test all view-loading paths:** SSR, SPA loaders, JSON APIs, GraphQL, widgets, prefetches, exports, and route aliases with both Permit and Deny cases.
14. **Inspect real data:** examine HTML source/network, pagination/counts, caches, and DB side effects—not just visible screens or HTTP codes.
15. **Review whenever adding fields or widgets:** schema, role/permission, ownership, or feature flag changes can introduce new data-leak paths.

**Key takeaway:** **View authorization is not merely showing or hiding a component.** A view is securely rendered only when the actor holds permission for the feature and permission on the **exact resource, tenant, and context**, with every row/field in HTML, hydration, JSON, widgets, and prefetches filtered **on the server before transmission**. UI capabilities reflect permissions at render time only and never replace action API checks. Combining PEP/PDP/PIP, default deny, DTO allowlists, data scoping, cache isolation, and direct-access testing prevents both BOLA/IDOR and web data leaks.
