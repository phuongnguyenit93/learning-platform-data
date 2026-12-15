# Screen-Based Permissions: Designing UI Permissions Without Forgetting Data Permissions

An invoice management application has screens for **Invoice List**, **Invoice Detail**, **Approve Invoice**, **Export Reports**, and **Member Management**. Accounting staff can open the list but cannot approve. Approvers see the **Approve** button for eligible invoices but cannot self-approve invoices they created. Tenant administrators can open the permission screen for their own tenant but cannot alter permissions for another tenant.

If an application merely hides menus or buttons as "screen-based authorization," users can still type URLs directly, use HTTP tools, or call APIs directly. Therefore, **screen-based permissions** are a way to represent permissions and control user experience, **not the sole security boundary**.

This lesson belongs to the **Permission model** chapter, module **SECURITY_AUTHORIZATION_FUNDAMENTALS**. It connects UI control with the **subject – action – resource – context** authorization model, RBAC, ABAC, object-level permissions, multi-tenancy, server-side enforcement, policy governance, auditing, and access testing.

## 1. Learning Objectives

After this lesson, you can:

1. Explain screen-based permissions and distinguish them from API access rights, action execution rights, and resource read/write permissions.
2. Distinguish **navigation visibility**, **route access**, **component/action visibility**, and **data authorization**.
3. Build a mapping from screen -> business action -> API/worker -> permission -> data scope.
4. Design display permissions by role (RBAC) without neglecting resource attributes (ABAC), ownership, sharing relationships, and tenants.
5. Implement frontend checks for navigation and proper state display while protecting the backend with mandatory authorization decisions.
6. Handle deep links, refreshes, SSR, multiple tabs, permission caching, revoked permissions, and PDP/role store unavailability.
7. Inspect REST/GraphQL/export/bulk/job paths to prevent access vulnerabilities even when the UI hides features.
8. Build a permission test matrix spanning menus and routes down to HTTP responses, actual data, and audit logs.

## 2. What Are Screen-Based Permissions?

**Screen-level permission** is a rule determining whether a subject is allowed to **see, access, or use a UI page or functional region**. A screen may be a page, tab, route, dashboard, module, or section of an application.

Common questions:

- Does the user see the **Invoices** item in the menu?
- When visiting URL **/app/invoices/approval**, is the user allowed to open the page?
- Can the user see the **Export**, **Approve**, or **Delete** button?
- Which rows and columns appear in the table on the page?
- Is the **Approve** button active for this specific invoice?
- If a role is revoked while the page is open, how does the app respond?

These questions are **not at the same level** and may require different policies. For instance, permission to open the **Invoice List** page does not mean reading every invoice in the tenant; permission to view details does not mean exporting all data.

### 2.1. From "Screen" to "Resource" in Authorization

In UI design, screens are often named by navigation capabilities: **invoices.list**, **invoices.detail**, **invoices.approval**, **reports.export**, **settings.members**. Yet the real resources requiring protection on the server may be:

| UI surface | Actual resource handled | Key action |
|---|---|---|
| Invoice list | InvoiceCollection | invoice:list |
| Invoice detail | Invoice I-500 | invoice:read |
| Approve button | Invoice I-500 | invoice:approve |
| Export CSV button | InvoiceCollection / ExportJob | invoice:export |
| Members screen | TenantMembershipCollection | member:list |
| Assign role button | RoleAssignment in tenant | role:assign:tenant |

**A screen is usually an "entry point" containing multiple actions**, not the business resource itself. Each action may require its own permission and return differently scoped data.

### 2.2. Why Not Turn Every Screen Into a Single Permission?

A permission like **screen:invoices:open** only answers the question of entering the screen. If that page contains **Approve**, **Delete**, and **Export** buttons, granting screen open access does not automatically grant those actions.

Conversely, a user with **invoice:read** permission might be served data via API for a mobile app or another workflow even if the web product does not display a specific route. The design must distinguish **business permissions** from **navigation capabilities of individual clients**.

## 3. Four Permission Layers on a Screen

A useful design separates permissions into four layers:

| Layer | Question | Example | Security boundary |
|---|---|---|---|
| **1. Menu/navigation** | Show the entry link? | Hide Reports menu | Primarily UX |
| **2. Route/screen access** | Allow viewing page and loading UI module? | Block route /app/settings/members | Navigation aid; server must protect data |
| **3. Action/component access** | Show/enable the feature button? | Hide or disable Approve button | UX aid; server must check the action |
| **4. Data/resource access** | Read/edit specific data? | Only see Invoices in same tenant and within permission | **Mandatory enforcement at server/trusted data source** |

~~~mermaid
flowchart TD
    A["Authenticated principal"] --> B["Menu: is screen visible?"]
    B --> C["Route: can access page?"]
    C --> D["Action: is button/tab visible?"]
    D --> E["PEP at API/Service"]
    E --> F{"Policy on action + resource + context"}
    F -- "Permit" --> G["Return data/execute operation within scope"]
    F -- "Deny/Indeterminate" --> H["Do not reveal or alter data"]
~~~

**Important:** A hidden button does not prove an API is secure. Conversely, an API with good authorization must still work safely even when the client has no menu at all, such as a CLI, mobile app, or background worker.

### 3.1. "Hide," "Disable," and "Deny" Are Different

- **Hide:** Do not render a UI element. Appropriate when the user has no related tasks; not a security measure.
- **Disable:** Show the control as unclickable; may include a reason such as "only pending invoices can be approved." Avoid exposing reasons that leak sensitive information.
- **Route guard:** Display a 403 page or redirect appropriately. Does not replace API policies.
- **Server-side denial:** Return 403/404 or an appropriate error before execution, leaking no data and creating no side effects.

Depending on the product, there is no single standard dictating whether missing permissions should hide or disable UI elements. UX choices should be consistent, accessible, and avoid putting unauthorized data into the DOM, HTML source, or payloads.

## 4. Example: A Multi-Tenant SaaS Application

Suppose a SaaS has two tenants **T-ALPHA** and **T-BETA**. Roles are assigned per tenant:

| Principal | Role | Tenant | Task |
|---|---|---|---|
| An / U-17 | InvoiceViewer | T-ALPHA | View invoices within granted scope |
| Binh / U-29 | InvoiceApprover | T-ALPHA | View and approve eligible invoices |
| Chi / U-34 | InvoiceExporter | T-ALPHA | Export permitted invoice sets |
| Dung / U-70 | TenantRoleAdmin | T-BETA | Manage T-BETA member roles |

Simple permission definitions:

- **InvoiceViewer:** invoice:list, invoice:read.
- **InvoiceApprover:** invoice:list, invoice:read, invoice:approve.
- **InvoiceExporter:** invoice:list, invoice:read, invoice:export.
- **TenantRoleAdmin:** member:list, role:assign:tenant, role:revoke:tenant.

The application has screens **Invoices**, **Approval**, **Export Reports**, and **Member Management**.

| Screen | An Viewer | Binh Approver | Chi Exporter | Dung Admin T-BETA |
|---|---|---|---|---|
| Invoices in T-ALPHA | Yes | Yes | Yes | Not under current assignments |
| Approval in T-ALPHA | No | Yes | No | No |
| Export Reports in T-ALPHA | No | No | Yes | No |
| Member Management T-BETA | No | No | No | Yes |

This is only the **functional matrix by assignment**. Each invoice must still go through tenant, owner, status, sharing permission, and relevant ABAC checks. For instance, Binh can open the **Approval** screen, yet **cannot self-approve** an invoice created by Binh.

### 4.1. Same User Across Multiple Tenants

If Binh is also assigned Viewer in T-BETA, when switching active tenants:

- In **T-ALPHA**, Binh has approval rights per policy.
- In **T-BETA**, Binh can only view invoices under Viewer rights.
- **invoice:approve** from T-ALPHA must not bleed into T-BETA just because a token carries both assignments.

All navigation capabilities returned to the frontend must be computed for the **verified active tenant**, not an arbitrary tenantId sent by the client.

## 5. Designing Screen Permissions: Two Models

Two common design patterns exist. Choose intentionally rather than mixing uncontrollably.

### 5.1. Model A: Screens Derived from Business Permissions

Example:

| Screen ID | Condition to show route/menu |
|---|---|
| invoices.list | Has invoice:list |
| invoices.detail | Has invoice:read, yet still checks each invoice |
| invoices.approval | Has invoice:approve in current tenant |
| reports.export | Has invoice:export |
| settings.members | Has member:list |

Advantage: reduces duplication between UI configuration and business permissions; permission changes easily reflect on screen. Disadvantage: some screens combine many features with no single representative permission.

For composite pages, explicit **any-of** or **all-of** conditions can be defined:

- Page with View and Approve tabs: opens if user has **invoice:read or invoice:approve**.
- Dangerous configuration page: opens only if user has **policy:read and policy:manage:tenant** when business requires both.

Do not use an unchecked OR condition to broaden permissions on backend APIs.

### 5.2. Model B: Dedicated UI Permissions

Example:

- ui:invoices:open — Allows entering the invoices page.
- ui:billing-dashboard:open — Allows entering the dashboard.
- ui:tenant-settings:open — Allows entering the tenant settings page.

Advantage: decouples navigation intent from data operation permissions, useful for products with multiple clients or custom workflows. Disadvantage: easy to create two diverging sources of truth where a user can open a page but lacks permission to read its contents, or vice versa.

**Unbreakable rule:** **ui:invoices:open does not automatically grant invoice:read**; nor does it grant invoice:approve, export, or cross-tenant access.

If choosing Model B, document the relationship between screen-open permissions and actions/data. When granting UI permissions, check what state the product displays if a user lacks the corresponding business permission.

## 6. Screen -> Action -> API -> Resource Mapping Matrix

To avoid missing vulnerabilities, each screen should have a **permission map**.

| Screen/Component | Business action | API/execution path | Resource / scope | Mandatory PEP |
|---|---|---|---|---|
| Invoices / List table | invoice:list | GET /api/invoices | Permitted set of invoices | Query service must filter tenant/item |
| Invoices / View detail | invoice:read | GET /api/invoices/:id | Specific Invoice | Server checks object |
| Approval / Approve button | invoice:approve | POST /api/invoices/:id/approve | Pending Invoice | Handler + conditional update |
| Reports / Export button | invoice:export | POST /api/invoices/export | InvoiceCollection + ExportJob | Service and worker |
| Members / List | member:list | GET /api/tenants/:id/members | TenantMembershipCollection | Block cross-tenant |
| Members / Assign role | role:assign:tenant | POST /api/tenants/:id/roles | RoleAssignment | Check actor, target role, and tenant |

This table must be updated whenever adding new routes, GraphQL mutations, or workers. **Do not only check permissions on web routes**; every API executing an action must have a corresponding policy.

### 6.1. One Screen Can Contain Multiple "Data Regions"

For example, the Invoice Detail page includes:

- Header: invoice code, status, customer name.
- Line Items tab.
- Internal Notes tab.
- Download Supporting Document button.
- Approve and Delete buttons.

Do not infer that a user with **invoice:read** can view internal notes, sensitive attachments, or perform approve/delete. Separate permissions like **invoice:read:internal_notes**, **invoice:attachment:download**, **invoice:approve**, **invoice:delete**, or field-level policies may be needed.

**The frontend should receive only fields already permitted by the server.** Do not send the entire JSON and hide a few fields via CSS, as the data is already inside the response/DOM.

## 7. Permission Verification Flow for a Screen

Reasonable flow when a user opens a screen:

~~~mermaid
sequenceDiagram
    participant U as User
    participant UI as Frontend
    participant API as Backend/PEP
    participant P as PDP/Policy
    participant DB as Database

    U->>UI: Open /app/invoices
    UI->>API: GET /api/me/capabilities (authenticated)
    API->>P: Compute capabilities in active tenant
    P-->>API: Scoped candidate permissions
    API-->>UI: Screens/actions to display
    UI->>UI: Render appropriate menus and routes
    UI->>API: GET /api/invoices
    API->>DB: Query with tenant and item policy
    DB-->>API: Permitted data
    API-->>UI: Filtered list + metadata
    U->>UI: Click Approve on I-500
    UI->>API: POST /api/invoices/I-500/approve
    API->>P: Check subject, approve, I-500, context
    P-->>API: Permit or Deny
    API-->>UI: Result after controlled execution
~~~

**Capabilities used by the UI are a server-computed hint**, not a **permanent authorization**. A subsequent API call must still evaluate current permissions of the subject, resource, and context.

Do not assume **/api/me/capabilities** pre-computes every per-object decision. With large numbers of invoices, per-invoice permissions are usually evaluated during queries or upon specific operations.

### 7.1. PEP, PDP, PAP, and PIP

- **PEP:** API handler, service, or database boundary blocking operations when unauthorized.
- **PDP:** Evaluates permissions given subject, action, resource, context.
- **PAP:** Manages and publishes policies/role definitions with review/versioning.
- **PIP:** Source of attributes such as membership, owner, status, tenant, classification.

These components may reside within a single application. Responsibilities must be clear: **the UI must not replace the PEP**, and whichever action the PDP returns Permit for, the PEP executes only that action within the decided scope.

## 8. Menu Configuration and Capability Examples

An illustrative menu configuration:

~~~yaml
screens:
  - id: invoices.list
    route: /app/invoices
    label: Invoices
    visibleIfAny:
      - invoice:list

  - id: invoices.approval
    route: /app/invoices/approval
    label: Approve Invoices
    visibleIfAll:
      - invoice:approve

  - id: reports.export
    route: /app/reports/export
    label: Export Reports
    visibleIfAll:
      - invoice:export

  - id: settings.members
    route: /app/settings/members
    label: Member Management
    visibleIfAll:
      - member:list
~~~

This is an **illustrative format for the UI**, not a default DSL of any specific library. **visibleIfAny/visibleIfAll** lists express navigation conditions. Item-level conditions such as "no self-approval" must be checked **when an actual invoice is present**, not packed into menu config.

### 8.1. Capability Response from Backend

Example of the server returning UI capabilities for U-29 in T-ALPHA:

~~~json
{
  "activeTenantId": "T-ALPHA",
  "capabilityVersion": "policy-v13",
  "screens": [
    "invoices.list",
    "invoices.approval"
  ],
  "actions": [
    "invoice:list",
    "invoice:read",
    "invoice:approve"
  ]
}
~~~

The response only helps the frontend decide which screens and actions to render. It does not contain the list of invoice IDs the user is allowed to approve, because decisions also depend on resource.createdBy, status, and tenant conditions.

**Never trust a capability object sent by the client in business APIs.** If a client sends **actions: ["invoice:approve"]** in the request body, that is not proof of permission.

## 9. TypeScript/React Frontend Example: Hiding Menus and Guarding Routes

Assume the UI receives the capability response from an authenticated API. Every action is re-checked by the server.

~~~tsx
type ScreenId =
  | "invoices.list"
  | "invoices.approval"
  | "reports.export"
  | "settings.members";

type ScreenCapabilities = {
  activeTenantId: string;
  capabilityVersion: string;
  screens: readonly ScreenId[];
  actions: readonly string[];
};

type MenuItem = {
  id: ScreenId;
  label: string;
  path: string;
};

const menu: readonly MenuItem[] = [
  { id: "invoices.list", label: "Invoices", path: "/app/invoices" },
  {
    id: "invoices.approval",
    label: "Approve Invoices",
    path: "/app/invoices/approval"
  },
  {
    id: "reports.export",
    label: "Export Reports",
    path: "/app/reports/export"
  },
  {
    id: "settings.members",
    label: "Members",
    path: "/app/settings/members"
  }
];

function canOpenScreen(
  capabilities: ScreenCapabilities,
  screen: ScreenId
): boolean {
  return capabilities.screens.includes(screen);
}

function Navigation({
  capabilities
}: {
  capabilities: ScreenCapabilities;
}) {
  return (
    <nav aria-label="Main navigation">
      {menu
        .filter((item) => canOpenScreen(capabilities, item.id))
        .map((item) => (
          <a key={item.id} href={item.path}>
            {item.label}
          </a>
        ))}
    </nav>
  );
}

function ProtectedScreen({
  capabilities,
  screen,
  children
}: {
  capabilities: ScreenCapabilities | null;
  screen: ScreenId;
  children: React.ReactNode;
}) {
  // null: permissions not yet loaded. Do not show protected data.
  if (!capabilities) return <p>Checking permissions...</p>;
  if (!canOpenScreen(capabilities, screen)) {
    return <p>You do not have permission to open this screen.</p>;
  }
  return <>{children}</>;
}
~~~

**Point of the example:** The frontend uses the screen list from the backend to decide menus/routes. However, a user can still modify JavaScript, navigate manually, or call APIs. **Frontend checks only serve UX; they are not a mandatory authorization decision step for resources**.

### 9.1. Hiding the Approve Button by Capability and State

~~~tsx
type InvoicePreview = {
  id: string;
  status: "pending" | "approved" | "paid";
  canApprove: boolean; // Hint computed by backend for the current object
};

function InvoiceActions({
  invoice,
  onApprove
}: {
  invoice: InvoicePreview;
  onApprove: (id: string) => void;
}) {
  return (
    <section aria-label="Invoice actions">
      {invoice.canApprove ? (
        <button onClick={() => onApprove(invoice.id)}>
          Approve
        </button>
      ) : (
        <span>No approval action available</span>
      )}
    </section>
  );
}
~~~

In this example, **canApprove** is computed by the backend on the invoice when returning data, but it is only a **potentially stale hint**. When the user clicks the button, the **POST approve** API must re-evaluate permission, tenant, creator/status, and the latest rules; never trust a canApprove field sent from the client.

If the UI shows the button after a permission was revoked, the backend must still Deny. The frontend can refresh data/permissions and display an appropriate message.

### 9.2. Distinguishing Loading, Forbidden, and Error

Do not default **capabilities = []** before loading finishes and flash a fake 403 page. There are at least four states:

1. **Loading:** Verifying session/tenant and loading capabilities.
2. **Allowed:** Valid UI capability exists for active tenant.
3. **Forbidden:** Evaluated successfully and lacks permission to open the screen.
4. **Unavailable/Error:** Failed to fetch capabilities due to network or policy service error.

During Loading/Error, do not render sensitive content. On Error, allow retry or show a temporary page; **do not guess permissions**. Public features with separate policies can continue operating independently.

## 10. Backend Must Still Decide on Every API

Suppose U-29 is an Approver in T-ALPHA. Someone can bypass the route guard by issuing an HTTP request directly:

~~~http
POST /api/invoices/I-500/approve HTTP/1.1
Host: example.test
Content-Type: application/json

{"tenantId":"T-BETA","approvedBy":"U-29"}
~~~

If the backend trusts **tenantId/approvedBy** in the body and checks only UI capabilities, unauthorized access can occur. The server must obtain the authenticated principal, verified active tenant, and invoice from trusted data sources.

### 10.1. TypeScript/Express API Example (Illustrative)

~~~ts
type Principal = {
  userId: string;
  activeTenantId: string; // Server-verified membership
};

type Invoice = {
  id: string;
  tenantId: string;
  createdBy: string;
  status: "pending" | "approved" | "paid";
  version: number;
};

type Decision = {
  effect: "Permit" | "Deny" | "Indeterminate";
  reasonCode?: string;
};

app.post(
  "/api/invoices/:id/approve",
  requireAuthentication,
  async (req, res) => {
    const subject = req.principal as Principal;

    // Resource lookup is scoped by the verified tenant.
    const invoice: Invoice | null = await invoices.findMetadata({
      id: req.params.id,
      tenantId: subject.activeTenantId
    });
    if (!invoice) return res.sendStatus(404);

    let decision: Decision;
    try {
      decision = await authorization.decide({
        subject,
        action: "invoice:approve",
        resource: invoice,
        context: { activeTenantId: subject.activeTenantId }
      });
    } catch {
      return res.status(503).json({
        code: "AUTHORIZATION_UNAVAILABLE"
      });
    }

    if (decision.effect === "Indeterminate") {
      return res.status(503).json({
        code: "AUTHORIZATION_UNAVAILABLE"
      });
    }
    if (decision.effect !== "Permit") {
      return res.status(403).json({ code: "ACCESS_DENIED" });
    }

    // Conditional UPDATE prevents acting on stale resource state.
    const updated = await invoices.approvePending({
      id: invoice.id,
      tenantId: subject.activeTenantId,
      expectedVersion: invoice.version,
      requireDifferentCreatorFrom: subject.userId
    });

    if (!updated) {
      return res.status(409).json({ code: "INVOICE_CHANGED" });
    }
    return res.status(200).json({ id: invoice.id, status: "approved" });
  }
);
~~~

**Limitations:** This is a pedagogical structure, not a drop-in application. **authorization.decide** must evaluate permissions for the right tenant, status, and anti-self-approval rule; **invoices.approvePending** must be implemented via conditional queries or transactions. Auditing, input validation, anti-replay/idempotency, and constraints on attributes that may change between check and update must be added.

This code must still be safe when the client **never visits the UI page**. A Permit decision from the API must not depend on whether the Approve button is currently visible on screen.

### 10.2. List APIs: Filter Before Pagination

Having **invoice:list** permission does not by default allow viewing every invoice in the tenant. If a user may only view invoices they are responsible for, the server must construct a **visibility scope** from the principal and policy, then query within that scope.

Illustrative SQL for a user reading only their own invoices in a tenant:

~~~sql
SELECT i.id, i.status, i.created_at, i.amount
FROM invoices AS i
WHERE i.tenant_id = :verified_tenant_id
  AND i.owner_id = :verified_user_id
  AND i.deleted_at IS NULL
ORDER BY i.created_at DESC, i.id DESC
LIMIT :page_size;
~~~

Both **:verified_tenant_id** and **:verified_user_id** must come from the verified principal or server context, not from spoofable query strings. If a role allows reading shared invoices, the real query must add properly scoped sharing relationships.

**COUNT, facets, search, autocomplete, export, and pagination** must also operate on the authorized set; do not compute **total** across the whole tenant and only filter items, as metadata can leak the existence of hidden resources.

## 11. Deep Links, Refreshes, and Server-Side Rendering

Users do not necessarily enter through the menu. They may:

- Type the URL **/app/invoices/approval** directly.
- Open an old bookmark.
- Receive a shared link from a colleague.
- Refresh the page they are viewing.
- Use multiple tabs with different active tenants.
- Hit an SSR route before client-side JavaScript runs.

**Route guards must handle all navigation paths**, yet remain strictly a presentation layer. Server-side APIs/data loaders must perform independent authorization.

### 11.1. Direct Navigation

If the user lacks permission to open the screen, the frontend router can show a **Forbidden** page or redirect to an area they are allowed to use. Never let a direct route load sensitive data and only hide it after receiving capabilities.

### 11.2. SSR and Hydration

With server-side rendering, avoid embedding private data in the initial HTML before checking permissions. Even if a React component hides part of the DOM after hydration, data already present in the HTML source or serialized JSON can still be read.

Data loaders or server components must check session/tenant/action/resource **before putting data into HTML**. If HTML caching is used, partition caches by identity/tenant or avoid caching private responses publicly.

### 11.3. Tabs and Switching Active Tenant

If a user switches from T-ALPHA to T-BETA in one tab, screen permissions must be refreshed. UI caches bound to T-ALPHA must not be used to enable the Approve button in T-BETA. The backend continues validating scope on every request regardless of which tenant the UI is displaying.

### 11.4. Code Splitting and Microfrontends

Route-based code splitting reduces payload size but **is not a security mechanism**. Users can download the JS bundle of a hidden screen, and JavaScript chunks should never contain secrets or private data. Microfrontends must also share action/scope contracts and backend checks; never assume another module already authorized correctly.

## 12. Designing Permissions with RBAC, ABAC, and Object-Level Rules

A **role** is a relatively stable bundle of permissions; dynamic conditions should be handled separately.

| Requirement | Appropriate representation | Example |
|---|---|---|
| Feature usability | RBAC permission | invoice:approve |
| Organizational boundary | Scoped role/tenant policy | Approver in T-ALPHA |
| Data state | ABAC | status = pending |
| Creator cannot self-approve | ABAC/SoD | subject.id != createdBy |
| Permission on a document | Object-level/ACL/ReBAC | owner, collaborator |
| Confidential data | ABAC/field policy | clearance >= classification |
| Report export worker | Workload identity + job scope | invoice:export on assigned job |

**Avoid role explosion:** Do not create roles like ApproverInvoice500 or EditorProject10User29 per record. Roles answer functionality; resource attributes and relationships answer **specific objects**.

### 12.1. A Screen May Be Openable Yet Have Zero Rows of Data

If a user has invoice:list permission but no invoices are readable, the page can render an empty list. **An empty list** does not itself indicate an authorization bug; it can be the accurate result of visibility scoping.

Conversely, if a user lacks invoice:list permission, the list endpoint can return 403 instead of `[]` to avoid confusion over functional permissions. This contract must be consistent between backend and UI.

### 12.2. Sensitive Data Fields

An Invoice Detail screen may have a section visible within the tenant and an internal notes section only for the security team. The UI needs to know when to display the tab, yet **the server must strip sensitive fields from the response** if the user lacks permission. Never return the full invoice and rely on CSS `hidden` in the frontend.

## 13. Bulk Operations, Exports, and Background Jobs

A screen has many buttons, but the consequences of their actions differ substantially.

### 13.1. Export Is a Separate Permission

**invoice:read** is not equivalent to **invoice:export**. A file may contain thousands of invoices, numerous columns, or processed data. Export APIs must check export permission, dataset visibility, and field-level policies; file-generating workers must verify job scope.

If permissions change while a job is queued, the system must specify re-authorization timing, exported data limits, download link expiration, and who may download the file. A valid worker token does not grant exporting all invoices.

### 13.2. Bulk Actions Check Each Item

If a client sends invoice IDs for bulk approval, the server must verify:

- Does the caller have bulk approve permission?
- Does each invoice belong to the tenant and permitted set?
- Is each invoice pending and not created by the caller?
- Is **atomic all-or-nothing** or **partial success** clearly defined?
- Could the response inadvertently reveal IDs existing in another tenant?

Never use the **invoices.approval** capability alone to accept arbitrary IDs from the client.

### 13.3. Background Jobs Are Another PEP

The job-creating API and the job-executing worker may run at different times. Both must be protected according to least-privilege workload identity, initiator permissions, tenant scope, permitted resource IDs, and revocation policies.

Hiding an Export button in the UI does not stop a job from being pushed directly onto the queue if the worker does not independently verify trusted sources.

## 14. Time-Varying Permissions and Frontend Caching

User capabilities are **mutable** data. Causes include:

- User is assigned or revoked a role.
- Role definition adds/removes permissions.
- User leaves a tenant, project, or sharing group.
- Resource transitions from draft to approved.
- Admin updates Deny policies or new restrictions.
- Token expires, session is invalidated, or PDP becomes unavailable.

### 14.1. Do Not Treat UI Capabilities as Permanent

If the UI caches capabilities per user without tenant, the user might see features from a previous tenant. Caches must be scoped by **principal, active tenant, policy/permission version**, and an appropriate expiration.

Some strategies:

- Refresh capabilities on login and tenant switch.
- Re-fetch when navigating to sensitive routes or after encountering 403.
- Invalidate upon receiving role/policy change events.
- Use short TTLs matched to risk level; do not assume one global TTL is safe for all actions.
- For sensitive actions, the backend always re-evaluates prior to execution.

Even server-signed or server-issued capabilities can become stale. They assist the UI, never replacing authorization checks at execution time.

### 14.2. Response Pattern When Permissions Are Revoked

Suppose Binh has the Approve screen open when an administrator revokes his role. The frontend might still display the Approve button until the next refresh. When Binh clicks it:

1. The API evaluates current roles/permissions and returns **403**.
2. No invoice changes state.
3. The UI displays an appropriate notice, refreshes capabilities, and hides/disables the button.
4. The audit log records the denial decision and relevant policy version.

This is safe behavior even if the UI did not update instantaneously.

### 14.3. PDP Unavailable

If the server cannot compute capabilities due to a PIP/PDP failure, the frontend should show a temporary state rather than enabling all screens. Business APIs must **fail closed**: execute only with a valid Permit. Return 503 for inability to decide and 403 for true Deny; never conflate every error with a missing role.

## 15. 401, 403, 404, and UI States

| Situation | Suggested behavior | What to ensure |
|---|---|---|
| Not logged in, route requires session | Redirect to login; API usually 401 | Load no private data before AuthN |
| Logged in, lacks screen capability | Forbidden page or suitable redirect | API still checks action independently |
| Has screen, lacks permission on specific invoice | API 403 or 404 per policy | Do not leak owner/tenant/sensitive resource |
| Resource not found | 404 | Response does not disclose out-of-scope IDs |
| PDP/permission store error | UI error/retry; API may return 503 | Do not infer Permit from errors |
| Permission recently revoked | Refresh capabilities, disable action | No side effects after Deny |
| Permissions not yet loaded | Loading/skeleton | Do not flash sensitive data |

Choosing 404 over 403 to conceal resource existence must be applied consistently, including messages, metadata, and response timing where relevant. **Screen-level gating must not reveal why an out-of-tenant ID is hidden**.

### 15.1. Clear UX Without Leakage

A screen can display "You do not have permission to use this feature" instead of "Confidential document X belongs to tenant Y." For missing task permissions, the UI can point to an access request workflow, but grant requests must go through separate policy/approval processes, never self-modified roles from the client.

## 16. Governing Permissions and Policies for Screens

Screen permissions and business actions need a **governed source of truth**. If each frontend hardcodes a set of roles and each API checks arbitrary strings, role updates easily cause policy drift.

An appropriate governance lifecycle:

1. Product identifies a new use case and screen/feature.
2. Security/owner defines action, resource type, and tenant scope.
3. PAP or policy management system publishes permission/role definitions.
4. Frontend updates the screen map and tests navigation behavior.
5. Backend updates PEPs across endpoints, workers, exports, and data queries.
6. CI runs unit/integration/e2e tests for Permit/Deny and data isolation.
7. Review impact of Deny -> Permit and Permit -> Deny transitions.
8. Release with versioning, monitor policy drift and audit logs.
9. Retire legacy permissions and check caches or sessions holding stale permissions.

### 16.1. Screen-Based Permissions Can Create "Two Sources of Truth"

For instance, the frontend hardcodes **InvoiceApprover -> show Approve button**, while the backend renames the role to **BillingReviewer** or splits permissions. Legitimate users will not see the button even though the API would Permit them.

A better design has the backend return **capabilities by action/scope**, or the frontend uses a version-controlled permission catalog. Still, capability-based rendering is never the final authorization.

### 16.2. Auditing Two Types of Activity

- **Policy/role changes:** Who added screen-open permission or approve permission? What were the version, scope, and approver?
- **Runtime decisions:** Who called which action on which resource in which tenant; what were the Permit/Deny/Indeterminate result, policyVersion, and requestId?

There is no need to log every menu render unless required operationally; specifically never log tokens, cookies, secrets, or sensitive content. Important read/export/approval actions require audit trails matching auditing policy.

## 17. Common Pitfalls in Screen-Based Authorization

### Pitfall 1: Hiding the Menu Is Enough Security

A user does not see the "Member Management" menu item, yet calls the role assignment API directly and succeeds. **Fix:** The backend must verify permissions, tenant, and target roles.

### Pitfall 2: Guarding Only the Route

The router displays a Forbidden page, yet **GET /api/invoices** still returns data. **Fix:** Independent PEPs at the API and data/query layers.

### Pitfall 3: Using Roles Instead of Permissions/Actions

Code lets the Admin role open every screen, even if Admin is only in another tenant or does not need that feature. **Fix:** Check scoped permissions; roles are merely input data.

### Pitfall 4: Trusting Client-Sent Capabilities

The API accepts **canApprove=true** or role=Approver in the body and allows an UPDATE. **Fix:** Compute decisions from trusted principal, policy, and resource on the server.

### Pitfall 5: Returning All Data and Hiding with CSS

Sensitive fields remain visible in network responses, SSR HTML, or devtools state. **Fix:** Server filters items, columns, and fields prior to returning.

### Pitfall 6: Forgetting Deep Links and Refreshes

Menus are hidden, but entering the URL directly renders data before permissions are checked. **Fix:** Route loaders maintain loading/forbidden states, and the server checks permissions before serving data.

### Pitfall 7: Mixing Permissions Across Tenants

A user is Approver in T-ALPHA and Viewer in T-BETA, yet the UI still displays Approve when switching to T-BETA. **Fix:** Bind capabilities to the verified active tenant, refresh on tenant switch; API still enforces.

### Pitfall 8: Role Permissions Ignoring Object and State

Approvers see the button on invoices they created themselves or already-paid invoices. **Fix:** Provide per-item hints and enforce server decisions at approval time.

### Pitfall 9: Safe List API, Unsafe COUNT/Export

The list filters records, yet totals, facets, and CSV exports expose other tenants' data. **Fix:** Apply identical or stricter scoping across all access paths.

### Pitfall 10: Cached Permissions Causing False Permits

A role is revoked, yet UI and API continue using stale permissions beyond the allowed window. **Fix:** Cache invalidation/versioning, backend re-authorization, and tracking revocation latency.

### Pitfall 11: Equating UI Screen Access with Database Permissions

Being able to open the invoices screen does not mean the database role or user can SQL SELECT every row. **Fix:** Separate UI capabilities, business policies, and database privileges/RLS.

### Pitfall 12: Skipping Authorization on Workers

A user lacks the Export button yet triggers the worker with a crafted job ID. **Fix:** Workers verify workload identity, job provenance, tenant, and data scope.

## 18. Screen-Based Permission Test Matrix

Test data includes two tenants T-ALPHA/T-BETA, An Viewer, Binh Approver, Chi Exporter, and Dung TenantRoleAdmin. Invoices are I-101 (T-ALPHA, pending, created by another), I-102 (T-ALPHA, pending, created by Binh), I-103 (T-ALPHA, paid), and I-201 (T-BETA, pending).

| # | Scenario | Expected |
|---|---|---|
| 1 | Unauthenticated user accesses invoice screen | UI redirects to AuthN; API returns no data |
| 2 | Viewer T-ALPHA opens invoice list | Menu/route may display |
| 3 | Viewer T-ALPHA opens Approval screen | No capability, UI blocks |
| 4 | Viewer calls POST approve directly | Backend Denies, no UPDATE |
| 5 | Approver T-ALPHA opens Approval screen | UI allows entry per capability |
| 6 | Approver approves eligible I-101 | Permit when policy and status hold |
| 7 | Binh tries to approve self-created I-102 | Denied even though Approval screen is open |
| 8 | Binh tries to approve already-paid I-103 | Denied due to state |
| 9 | Binh tries to approve I-201 in T-BETA | Cannot cross tenant, no side effects |
| 10 | Chi Exporter sees export feature | Visible per T-ALPHA role policy |
| 11 | An Viewer calls export API directly | 403, no file generated |
| 12 | Exporter sends filter for invoices outside tenant | No unauthorized resources exported |
| 13 | Dung Admin T-BETA opens T-BETA members screen | Openable per permission |
| 14 | Dung tries to assign roles in T-ALPHA | Denied |
| 15 | Dung tries to assign GlobalAdmin | Denied unless special approved policy exists |
| 16 | User edits actions in capability JSON | No effect on API authorization |
| 17 | User spoofs header X-Role: Approver | Backend ignores spoofing |
| 18 | User enters deep link to forbidden route | UI blocks, API leaks no data |
| 19 | Reload/refresh route with private data | No SSR/data flash before authorization check |
| 20 | Menu hidden, but client downloads screen's JS chunk | Chunk contains no secrets/private data |
| 21 | User switches T-ALPHA to T-BETA | Capabilities refreshed, no permission mixing |
| 22 | User opens two tabs for different tenants | API still checks each request's exact tenant |
| 23 | Approver's role revoked while page is open | API Denies, UI updates capabilities |
| 24 | Role definition changes permissions | Menus/actions reflect new version on update |
| 25 | PDP or role store unavailable | Sensitive screens/actions not auto-enabled |
| 26 | GET list includes documents user cannot read | Returns only items within visibility scope |
| 27 | COUNT/facet/search with filters | Discloses no out-of-scope figures |
| 28 | UI hides confidential fields | API also omits unauthorized fields |
| 29 | GraphQL mutation calls action bypassing REST route | Same policy enforced |
| 30 | Worker processes export job without valid Permit | No data file created |
| 31 | Bulk approve contains one T-BETA ID | Unauthorized ID is not modified |
| 32 | Approve button shown due to stale hint while invoice is paid | API still Denies/Conflicts per contract |
| 33 | UI shows 403 because capabilities haven't finished loading | Test catches conflating loading with forbidden |
| 34 | API returns 403 yet DB was UPDATED | Test fails; must have zero side effects |
| 35 | Audit role grant/revocation | Captures actor, target, role, scope, timestamp |
| 36 | Audit denied cross-tenant approve | Captures internal decision/reason, leaks no data to caller |

### 18.1. Two-Way Testing

Do not test only that **the user cannot see the button**. For every sensitive action, test both sides:

1. **Frontend:** Are menus, routes, tabs, buttons, and loading/error states correct?
2. **Backend:** Send direct HTTP requests as the same principal even when the UI has no button; does the API actually Deny with zero side effects?

For resource-level permissions, run additional tests varying owner, state, tenant, missing attributes, and mid-flight policy changes.

~~~text
principal      screen              action             target         expected
Viewer T-A     invoices.list       invoice:list       T-ALPHA        Allowed within scope
Viewer T-A     invoices.approval   invoice:approve    I-101          Deny
Approver T-A   invoices.approval   invoice:approve    I-101          Permit if eligible
Approver T-A   invoices.approval   invoice:approve    I-102 self     Deny
Approver T-A   invoices.approval   invoice:approve    I-201 T-BETA   Deny
Exporter T-A   reports.export      invoice:export     T-ALPHA set    Permit within scope
Admin T-B      settings.members    role:assign        T-ALPHA        Deny
~~~

These expectations belong to the hypothetical policy; in a real product, substitute approved permissions and data limits.

## 19. Scenario Exercise

A multi-tenant SaaS defines roles:

- Viewer: invoice:list, invoice:read.
- Approver: Viewer + invoice:approve.
- Exporter: Viewer + invoice:export.
- TenantAdmin: member:list, role:assign:tenant.

The frontend has code similar to:

~~~ts
function showApprove(user: { roles: string[] }) {
  return user.roles.includes("Approver");
}

if (showApprove(currentUser)) {
  renderApproveButton();
}
~~~

The backend currently handles **POST /api/invoices/:id/approve** by checking token expiration, then updating the invoice. It does not check permissions, tenant, status, or creator.

**Requirements:**

1. Point out at least six bugs or risks in this design.
2. Design a permission map for menus and APIs.
3. Describe the proper check steps when an Approver in T-ALPHA approves an invoice.
4. Propose how to update the UI if the role is revoked while the user has the page open.
5. Write at least five tests, covering direct HTTP, cross-tenant, and self-approval.
6. Explain why hiding a button does not replace authorization, even if roles come from a signed JWT.

### Suggested Solution

1. Risks: checking roles without tenant scope; no backend action check; no invoice tenant check; no status check; no self-approval ban; direct HTTP calls bypass UI; missing audit; stale data/roles.
2. Approve menu relies on **invoice:approve** capability in active tenant. Approve API enforces **invoice:approve** policy on the specific Invoice. List/export/role management screens have separate permissions.
3. Authenticate principal, verify tenant membership, fetch invoice in the right tenant from DB, evaluate role permission, check pending status, creator != subject, and all Deny rules, only then perform conditional UPDATE and record audit.
4. Re-fetch capabilities upon detecting policy/role version changes or receiving 403; hide/disable button. Backend always denies the action post-revocation per effectiveness contract.
5. Test Viewer calling approve directly must return 403; Approver self-approving must Deny; Approver T-ALPHA approving T-BETA invoice must Deny/404; paid invoice must be blocked; when PDP is unavailable no UPDATE occurs; export must not produce out-of-scope files.
6. A valid token authenticates claims within issuer/expiry bounds, not current business permissions on a resource. Clients can bypass the UI, and roles/capabilities may have been revoked.

## 20. Screen-Based Permission Implementation Checklist

- [ ] Identify screens, tabs, buttons, and corresponding business actions.
- [ ] Clearly distinguish navigation/route visibility from business actions and data authorization.
- [ ] Maintain a permission map from screen -> API/worker -> resource -> scope.
- [ ] Scope RBAC roles explicitly to tenant/project, never trusting client-declared roles.
- [ ] Check object-level permissions/ABAC for owner, state, classification, and relationships as needed.
- [ ] Enforce every sensitive action on the backend even when the frontend hides buttons or guards routes.
- [ ] Filter data on the server before sending, including fields, list/count/search, and export.
- [ ] Ensure direct URLs, refreshes, SSR, and GraphQL do not bypass policies.
- [ ] Compute capability APIs on the server, use strictly as UX hints, bound to exact tenant/version.
- [ ] Distinguish Loading, Forbidden, Unavailable, and Allowed in UI; do not flash sensitive data.
- [ ] Treat per-item action buttons solely as hints; backend still re-authorizes at execution.
- [ ] Enforce appropriate permission checks in workers, export jobs, and bulk actions.
- [ ] Refresh caches, sessions, and capabilities on tenant, role, or policy changes.
- [ ] On PDP/PIP errors or missing Permit, PEP fails closed with zero side effects.
- [ ] Use 401/403/404/503 consistently, without leaking out-of-scope data.
- [ ] Govern roles/policies with review/versioning/auditing; restrict administrators' scope too.
- [ ] Test both UX and direct APIs, same-tenant/cross-tenant, self-approval, and revocation.
- [ ] Verify every Deny case via data state and logs, not merely HTTP status codes.

## Key Takeaways

**Screen-based permissions help users see the right features, but do not protect resources on their own.** A sound design separates **menu visibility**, **route access**, **action availability**, and **data authorization**, clearly mapping screen–permission–API–resource. The frontend only uses capabilities for navigation and display; **the server must decide Permit/Deny by subject, action, resource, and context** across every access path. Combine tenant-scoped RBAC with ABAC/object-level permissions, fail closed when decisions are missing, audit, and run direct HTTP tests so hiding UI elements never masks authorization flaws.
