# Server-Side Template Policy — Authorization Policy for Server-Side UI Rendering

In the **SECURITY_AUTHORIZATION_FUNDAMENTALS** module, the system decides access by **subject, action, resource, and context**. The **Server-side template policy** lesson in the **Web authorization** chapter explains how to apply authorization decisions when rendering HTML **on the server**, from selecting data for the view model to conditional rendering of forms/buttons/links, partials, caching, and handling actions when users submit forms.

For example, a document management SaaS renders `/tenants/org_a/documents/doc_a7`. Alice is the document's owner, Bob is a reviewer in the tenant, and Minh has metadata-only view access. A template might display an **Approve** button, an **Edit** button, or a **Secret Content** section depending on permissions, yet **omitting a button does not protect the endpoint handling the operation**. Worse still, a server might "hide" a block via CSS or a template condition after already embedding the secret data in HTML, `data-*` attributes, hydration JSON, or caches.

> **Principle:** A server-side template may receive **only data that the principal is authorized to read**. Permission-based rendering conditions aid UX, while **the PEP at controllers/services/endpoints** must recheck the **exact action, resource, and context** prior to execution. Never use the fact that the server rendered a form as proof of authorization on the next request.

This applies to template engines such as Thymeleaf, JSP, Razor, Django/Jinja2, Handlebars, Nunjucks, Twig, Liquid, as well as SSR pages and server components. Illustrative syntax uses **Handlebars-like templates** and **TypeScript pseudo-implementations**; each framework must be integrated using your project's actual authorization, escaping, and caching mechanisms.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Distinguish **pre-render authorization**, **conditional rendering**, **output encoding/XSS defense**, **CSRF defense**, and **form-submission authorization**.
2. Design **minimal view models** carrying only readable data/fields and capability flags from a trusted PDP.
3. Evaluate RBAC, ABAC, ACL/owner, and tenant isolation for both **GET pages** and `POST/PATCH/DELETE` actions.
4. Detect leaks in HTML source, comments, hidden inputs, `data-*`, hydration JSON, metadata, error pages, and partials/layouts.
5. Use template conditions properly without exposing hidden data or relying on them to guard APIs.
6. Control HTML, fragment, CDN/edge, pre-render, email, print, preview, and export caches under the same access policy.
7. Handle permission changes between render and submit, `Deny`/`NotApplicable`/`Indeterminate` cases, and decision auditing.
8. Write tests covering HTML responses, form submissions, field masking, multi-tenancy, caching, and side effects to catch BOLA/BFLA.

## 2. What Is a Server-Side Template in the Authorization Context?

In **server-side rendering**, the server fetches data, builds a **view model**, and applies a template to generate HTML. When a user opens the page:

```text
Browser -> GET /documents/doc_a7
        -> authentication
        -> load trusted document + tenant + ACL/attributes
        -> authorization decisions
        -> authorized view model
        -> template render
        -> HTML response
```

Then the user may submit a form:

```text
Browser -> POST /documents/doc_a7/approve
        -> NEW authentication + NEW authorization decision
        -> transaction guard
        -> state change + audit/outbox
        -> redirect/response
```

**Two requests are two distinct decision points.** Permissions can be revoked or the document can change state between the two requests. Thus, rendering `canApprove=true` on the GET request **does not issue a permanent license to POST**.

### Layers in a Web Application

| Component | Role | Must not do |
| --- | --- | --- |
| **Authentication** | Verifies principal/session | Equate "logged in" with access to every document |
| **PEP before GET** | Verifies page/resource view permissions | Render private pages for unauthorized actors |
| **PIP/repository** | Supplies tenant, owner, ACL, status, classification from trusted sources | Use client-claimed `ownerId` or `tenantId` |
| **PDP/policy** | Decides each action/field | Use a single broad `isAdmin` granting everything |
| **View model builder** | Passes only permitted data to the template | Pass secret-laden entities and hide via CSS |
| **Template engine** | Renders HTML, escapes output, conditional display | Treat `if canApprove` as backend authorization |
| **PEP before POST** | Rechecks current action and resource | Trust a form merely because it was rendered earlier |
| **Service/repository** | Enforces invariants, transactions, tenant guards | Write DB first and ask policy afterward |
| **Cache/edge** | Serves HTML within appropriate scope | Reuse private HTML across principals/tenants |

## 3. Authentication, Authorization, Escaping, and CSRF Do Not Replace Each Other

A server-side template may auto-escape strings to prevent HTML injection. That **does not decide** whether the user is allowed to view that string.

| Mechanism | Question it answers | Does not replace |
| --- | --- | --- |
| Authentication/session | Who is calling? | Action/object/tenant permissions |
| Authorization | May the actor view this field or run this action? | HTML escaping, validation |
| HTML/contextual output encoding | Could the browser interpret data as dangerous HTML/JS? | Data read permission |
| CSRF token/SameSite | Was the browser forced by another origin to send session actions? | Approve/delete permission |
| CSP | Reduces unwanted script execution risk | Object authorization |
| Template sandbox | Limits execution of untrusted templates | Business read/write permissions |
| Conditional rendering | Shows users the right UX controls | Enforcement on POST/APIs |

**Example:** `{{document.privateNotes}}` may be safely escaped as plain text, yet if Minh lacks `document:read-private-notes`, **`privateNotes` must not enter the HTML in the first place**. Escaping prevents XSS; authorization controls who learns the content.

## 4. Illustrative Scenario: Document Owner, Reviewer, and Viewer

A SaaS has two tenants `org_a` and `org_b`:

| Principal | Assignment | Permissions in example |
| --- | --- | --- |
| Alice | `editor@org_a`, owner of `doc_a7` | Reads metadata/content and edits active documents |
| Bob | `reviewer@org_a`, not owner | Reads metadata, approves submitted docs; does not automatically read confidential content |
| Minh | `viewer@org_a` | Views `doc_a7` metadata only when ACL/policy allows |
| Lan | `reviewer@org_b` | No permission on private documents in `org_a` |
| Support operator | Platform operations role | Does not automatically read customer content |

```text
Resource:
  id             = doc_a7
  tenantId       = org_a
  ownerId        = Alice
  creatorId      = Alice
  status         = submitted
  classification = restricted
  title          = "Contract Proposal"
  privateNotes   = "Sensitive content, authorized subjects only"
```

Assumed **hypothetical** policy for this lesson:

- `document:read-metadata`: owner, read-metadata ACL, or assigned reviewer in the right tenant.
- `document:read-content`: owner/read-content ACL **and** matching clearance; reviewers do not automatically receive content access.
- `document:update-content`: owner or update ACL, only when state and policy permit.
- `document:approve`: same-tenant reviewer, not the creator, document in `submitted`, MFA satisfied, and no explicit deny.
- `document:read-private-notes`: separate field permission, not inferred from metadata/content.
- `document:delete-permanent`: dedicated workflow only; not exposed via this template.
- Whenever authority sources are untrustworthy, provide neither sensitive data nor sensitive operations.

This example does not claim reviewers always should or should not hold a given permission; **each product must define explicit actions and policies**. What matters is learning how to wire those decisions into rendering and action endpoints.

## 5. Three Levels of Checks That Must Stay Separate

**Level 1 — May the page be opened?** The actor needs minimal permission to view this resource in this tenant. Otherwise return `403` or `404` per concealment contract, **rendering no private HTML**.

**Level 2 — May each field be viewed?** Someone allowed metadata is not guaranteed content, private notes, audit history, owner email, or ACLs. The view model builder must omit/project fields safely.

**Level 3 — May each action be executed?** Edit/Approve/Delete/Export buttons can render based on computed capabilities, yet when submitting forms or calling APIs, **the PEP must recheck**.

```mermaid
flowchart TD
  A["GET /tenants/org_a/documents/doc_a7"] --> B["PEP: authenticate and verify resource/tenant"]
  B --> C{"Has read-metadata permission?"}
  C -->|No| X["403/404: render no data"]
  C -->|Indeterminate| Y["503: render no data"]
  C -->|Yes| D["PDP: check read-content/notes/update/approve"]
  D --> E["View model builder: field projection + capabilities"]
  E --> F["Template auto-escape + conditional controls"]
  F --> G["Viewer-scoped HTML response"]
  G -. "User submits POST later" .-> H["New PEP: re-authorize action/tenant/state"]
  H --> I{"Permit + guards still valid?"}
  I -->|No| J["Zero side effects; safe error"]
  I -->|Yes| K["Transaction + audit/outbox + response"]
```

Never treat `document:read-metadata` as `document:approve`. Never treat `document:approve` as `read-private-notes`.

## 6. Anti-Pattern: Hiding Content Already Placed in HTML

```html
<!-- WRONG: secret reached the browser despite CSS hiding the block. -->
<section style="display:none">
  Private notes: ... internal data ...
</section>

<!-- WRONG: secret in an attribute; client code can still read it. -->
<div data-private-notes="... internal data ..."></div>

<!-- WRONG: sending secret inside a hidden form input. -->
<input type="hidden" name="privateNotes" value="... internal data ...">
```

HTML source, DevTools, view-source, network inspectors, browser extensions, scrapers, and page scripts can read any transmitted values. **There is no way to "truly hide" a secret already sent to an unauthorized client.**

Commonly overlooked locations:

- HTML comments holding JSON/debug information.
- `<input type="hidden">` carrying `ownerId`/role/ACL/price/secrets.
- `data-*` attributes consumed by JavaScript.
- Inline state `window.__INITIAL_DATA__`, `__NEXT_DATA__`, preload JSON, and serialized hydration.
- Open Graph metadata, JSON-LD, `<meta>`, hidden accordions/tabs/modals.
- Titles, breadcrumbs, autocomplete, related-items/sidebars, search facets.
- Form action URLs, signed download URLs, or forbidden resource identifiers.
- Stack traces or view context printed on template errors.

**Correct approach:** never fetch or insert secret fields into the view model unless PDP grants access. Avoid passing raw ORM entities into templates expecting presentation conditions to always catch them.

## 7. "If in Template" Is Useful, Yet Only UX

With a Handlebars-like template:

```handlebars
<h1>{{document.title}}</h1>

{{#if capabilities.canEdit}}
  <a href="/documents/{{document.id}}/edit">Edit</a>
{{/if}}

{{#if capabilities.canApprove}}
  <form method="post" action="/documents/{{document.id}}/approve">
    <input type="hidden" name="_csrf" value="{{csrfToken}}">
    <button type="submit">Approve</button>
  </form>
{{/if}}
```

If `canApprove=false`, the form is not rendered. This **reduces user confusion**, yet callers can still send `POST /documents/doc_a7/approve` directly. Therefore, the POST handler needs its own PEP.

### Server-Side Conditions Are Not Automatically Safer Than Client-Side Conditions

Template conditions run on the server, yet if the controller writes:

```ts
res.render("document", {
  document: await documents.loadRawEntity(id),
  canApprove: req.session.role === "reviewer"
});
```

it remains flawed: the raw entity may hold forbidden fields; the session role may lack tenant/resource/action scope; document state and SoD are unchecked. **Server-side rendering is a place for display logic, not an excuse to skip the policy engine.**

## 8. Policies Should Be Evaluated by Action, Not Button Name

**Avoid** a single `isAdmin` or `isOwner` flag rendering every feature:

```ts
// Anti-pattern: admin reads content, approves, and deletes identically.
const canDoEverything = principal.isAdmin || doc.ownerId === principal.id;
```

Make explicit decisions:

| Template element | Server permission to evaluate | Permission **not** implied |
| --- | --- | --- |
| Document title | `document:read-metadata` | Reading private notes |
| Document content | `document:read-content` | Exporting or sharing |
| Private notes | `document:read-private-notes` | General admin access |
| Edit button | `document:update-content` | Arbitrary changes to owner/tenant/status |
| Approve form | `document:approve` | Creator self-approval |
| Share form | `document:share` | Read implies share |
| Transfer owner form | `document:transfer-owner` | Update content implies transfer |
| Delete form | `document:delete` or dedicated workflow | "Owner" permanently deletes |
| Audit link | `document:read-audit` | Content read implies log read |
| Export link | `document:export` | Metadata read suffices |

Button labels, CSS classes, and route paths are UI details; **action IDs** must come from a backend-controlled permission vocabulary.

## 9. Principal, Tenant, and Object Must Come from Trusted Sources

A request:

```http
GET /tenants/org_a/documents/doc_a7
Cookie: session=...
X-Tenant-Id: org_b
```

`org_a` in the URL and `org_b` in the header are **client-supplied parameters**. The server must verify:

1. Principal via valid session.
2. Real document via an explicitly scoped repository lookup.
3. `document.tenantId` from the DB, never from headers.
4. Principal's membership and roles **in that real tenant**.
5. Ownership/ACLs/relationships/attributes from trusted PIPs.
6. Permissions by action, object, field, and context.

### Multi-Tenant Actors

Minh is `admin@org_a` and `viewer@org_b`. Opening `doc_b9` in B must never use A's admin role to render B's admin forms. Even if a user is an admin in a tenant without ACL access to private content, the server can render metadata while **omitting** content from the view model.

## 10. Policy-Driven View Model Architecture

An easily auditable architecture:

```text
Repository/PIP (trusted raw document/ACL/membership)
                |
                v
PDP (independent decisions per action/field)
                |
                v
ViewModelFactory (allowlisted fields + capabilities)
                |
                v
Template renderer (contextual auto-escape)
                |
                v
HTML (only data this principal may see)
```

**Never** pass a raw `Document` entity carrying `privateNotes`, `ownerEmail`, `tenantSecret`, and `auditTrail` into a template hoping partials always remember to hide them. Templates should take a **page-specific DTO** that omits forbidden fields by default.

### Two Projection Options

| Design | Characteristics | Security note |
| --- | --- | --- |
| Query selects only authorized fields | Fewer secrets traverse layers | Requires deciding permissions pre-query; handle dynamic field policies |
| Query minimal trusted entity then project view model | Easy with ORMs/legacy | Keep raw entity inside trusted service; never serialize, log, or cache out of scope |

For highly sensitive data, **avoiding loading unneeded fields** is cautious. However, some resource attributes must be loaded to **evaluate policy**; reading them inside an internally authorized PIP does not mean disclosing them to the user.

## 11. TypeScript: Lesson Interfaces and Decision Model

The following models a document belonging to a tenant, a principal with explicit memberships, and a PDP evaluating each action. The `decision` comes **from the authorization service**, never from the client.

```ts
type Action =
  | "document:read-metadata"
  | "document:read-content"
  | "document:read-private-notes"
  | "document:update-content"
  | "document:approve"
  | "document:share";

type Principal = {
  id: string;
  active: boolean;
  sessionId: string;
};

type DocumentFacts = {
  id: string;
  tenantId: string;
  ownerId: string;
  creatorId: string;
  status: "draft" | "submitted" | "approved" | "archived";
  classification: "internal" | "restricted";
  authzVersion: number;
};

type Decision =
  | { effect: "Permit"; policyVersion: string; authzRevision: string }
  | { effect: "Deny"; reason: string }
  | { effect: "NotApplicable" }
  | { effect: "Indeterminate"; reason: string };

type DecisionSet = Record<Action, Decision>;

type DocumentViewModel = {
  document: {
    id: string;
    title: string;
    status: DocumentFacts["status"];
    content?: string;
    privateNotes?: string;
  };
  capabilities: {
    canEdit: boolean;
    canApprove: boolean;
    canShare: boolean;
  };
  csrfToken: string;
};
```

**Illustrative limits:** `DecisionSet` covers only the six actions on this page. Other actions such as `delete`, `export`, and `transfer-owner` require separate policies rather than reusing `canEdit`. `DocumentViewModel` excludes `tenantId`, owner email, ACLs, and full entities unless explicitly authorized. Optional string properties are just schema choices; **safety comes from builder logic**, not TypeScript's `?` modifier.

### Distinguishing `Deny` and `Indeterminate`

`Deny` is a policy determination forbidding access. `NotApplicable` means no rule matched; under **deny by default**, never treat it as Permit. `Indeterminate` means insufficient evidence or an evaluation error; APIs must not silently treat it as "no permission" and serve a page with unverified fields.

## 12. TypeScript: Building the View Model from Authorized Decisions

```ts
type SafeDocumentMetadata = {
  id: string;
  title: string;
  status: DocumentFacts["status"];
};

type TrustedPageDeps = {
  loadMetadata(tenantId: string, id: string):
    Promise<SafeDocumentMetadata>;
  loadContent(tenantId: string, id: string): Promise<string>;
  loadPrivateNotes(tenantId: string, id: string): Promise<string>;
  issueCsrfToken(sessionId: string): Promise<string>;
};

function permitted(decision: Decision): boolean {
  return decision.effect === "Permit";
}

function hasUnresolvedDecision(ds: DecisionSet): boolean {
  return Object.values(ds).some(
    d => d.effect === "Indeterminate"
  );
}

async function buildDocumentViewModel(
  principal: Principal,
  doc: DocumentFacts,
  ds: DecisionSet,
  deps: TrustedPageDeps
): Promise<DocumentViewModel> {
  if (!permitted(ds["document:read-metadata"])) {
    throw new AccessDenied("READ_METADATA_REQUIRED");
  }
  if (hasUnresolvedDecision(ds)) {
    // Assumes example's strict policy: on PIP/PDP error,
    // never render a partial view with ambiguous capabilities.
    throw new AuthorizationUnavailable();
  }

  const base = await deps.loadMetadata(doc.tenantId, doc.id);
  const result: DocumentViewModel = {
    document: {
      id: base.id,
      title: base.title,
      status: base.status
    },
    capabilities: {
      canEdit: permitted(ds["document:update-content"]),
      canApprove: permitted(ds["document:approve"]),
      canShare: permitted(ds["document:share"])
    },
    csrfToken: await deps.issueCsrfToken(principal.sessionId)
  };

  if (permitted(ds["document:read-content"])) {
    result.document.content =
      await deps.loadContent(doc.tenantId, doc.id);
  }
  if (permitted(ds["document:read-private-notes"])) {
    result.document.privateNotes =
      await deps.loadPrivateNotes(doc.tenantId, doc.id);
  }
  return result;
}
```

Key points:

- Without `read-content`, the builder **never calls `loadContent`**, rather than fetching it and deleting it afterward.
- Without `read-private-notes`, `privateNotes` **is absent from the object**—not an empty string distinguishable from real data.
- `canApprove` controls only the form in the template, not a permission the client brings back to approve.
- `hasUnresolvedDecision` reflects the example's **strict** policy; a product might allow graceful UI degradation for secondary capabilities, provided it proves zero unverified fields/capabilities are enabled.
- `loadMetadata`, `loadContent`, and `loadPrivateNotes` must still be **scoped by tenant and object**; data sources must prevent ID/tenant confusion.
- **Policy freshness:** this snippet does not lock permission facts by itself. If revocation/updates occur mid-render, apply snapshot/consistency tokens or bounded lifetime/revalidation mechanisms.

**Notably:** the code assumes `loadMetadata` returns only fields releasable under metadata permission. If `title` itself is restricted, make a separate decision or return a placeholder per policy. Never spread the whole entity `...doc` into the template model.

## 13. TypeScript: Server GET Controller with PEP

```ts
// Express-like pseudocode; dependencies undeclared.
async function showDocumentPage(req: Request, res: Response) {
  const requestId = trustedRequestId();
  const principal = await authn.authenticate(req);
  if (!principal || !principal.active) {
    return res.status(401).render("errors/unauthenticated", { requestId });
  }

  const docId = parseDocumentId(req.params.docId);
  const requestedTenantId = parseTenantId(req.params.tenantId);
  if (!docId || !requestedTenantId) {
    return res.status(404).render("errors/not-found", { requestId });
  }

  let doc: DocumentFacts | null;
  let decisions: DecisionSet;
  try {
    // Example assumes globally unique document IDs; use composite
    // lookup if IDs are only unique within a tenant.
    doc = await documents.loadFactsByGlobalId(docId);
    if (!doc || doc.tenantId !== requestedTenantId) {
      return res.status(404).render("errors/not-found", { requestId });
    }

    decisions = await authorization.evaluateDocumentActions({
      principal,
      resource: doc,
      actions: [
        "document:read-metadata",
        "document:read-content",
        "document:read-private-notes",
        "document:update-content",
        "document:approve",
        "document:share"
      ]
    });
  } catch {
    return res.status(503).render("errors/unavailable", { requestId });
  }

  const canSeePage = decisions["document:read-metadata"];
  if (canSeePage.effect === "Indeterminate") {
    return res.status(503).render("errors/unavailable", { requestId });
  }
  if (canSeePage.effect !== "Permit") {
    // 404 can help conceal existence of private documents.
    return res.status(404).render("errors/not-found", { requestId });
  }

  let vm: DocumentViewModel;
  try {
    vm = await buildDocumentViewModel(
      principal, doc, decisions, documentPageDeps
    );
  } catch {
    return res.status(503).render("errors/unavailable", { requestId });
  }

  await auditPageAuthorization({
    requestId,
    principalId: principal.id,
    tenantId: doc.tenantId,
    resourceId: doc.id,
    action: "document:read-metadata",
    outcome: "RENDER_ALLOWED"
  });

  res.setHeader("Cache-Control", "private, no-store");
  return res.status(200).render("documents/show", { vm });
}
```

This is **architectural pseudocode**, not a standalone runnable module: `Request`, `Response`, repositories, authn, authorization, CSRF, renderer, and audit must all be implemented. For production readiness:

1. Route ID parsers must validate inputs at runtime; never use client `tenantId` as authorization authority.
2. `evaluateDocumentActions` must genuinely enforce RBAC/ABAC, owner/ACL, tenant, state, grant/deny, membership, and time per policy.
3. On PIP/PDP errors or missing decisions, never substitute missing decisions with `Permit`.
4. Renderers and error templates must never accidentally print raw `doc`, request bodies, tokens, or stack traces.
5. When audit is a mandatory obligation, handle failures per policy; never continue rendering sensitive data after a mandatory obligation fails.
6. A `read-metadata` decision does not guarantee every field in `vm` is allowed; the builder must enforce field decisions as above.
7. Handle `res.render` exceptions, response streaming, and cache layers by design; this sample omits those full branches.

## 14. Illustrative Template: Using Only the Authorized View Model

A Handlebars-like template reading a permission-projected view model:

```handlebars
<article>
  <h1>{{vm.document.title}}</h1>
  <p>Status: {{vm.document.status}}</p>

  {{#if vm.document.content}}
    <section>
      <h2>Content</h2>
      <p>{{vm.document.content}}</p>
    </section>
  {{/if}}

  {{#if vm.document.privateNotes}}
    <aside>
      <h2>Private Notes</h2>
      <p>{{vm.document.privateNotes}}</p>
    </aside>
  {{/if}}

  {{#if vm.capabilities.canEdit}}
    <a href="/documents/{{vm.document.id}}/edit">Edit</a>
  {{/if}}

  {{#if vm.capabilities.canApprove}}
    <form method="post"
          action="/documents/{{vm.document.id}}/approve">
      <input type="hidden" name="_csrf" value="{{vm.csrfToken}}">
      <button type="submit">Approve</button>
    </form>
  {{/if}}

  {{#if vm.capabilities.canShare}}
    <a href="/documents/{{vm.document.id}}/share">Share</a>
  {{/if}}
</article>
```

**Correct understanding:** conditional blocks decide only *what to render*, because the view model was already constrained by PEP/PDP/builder. Never pass raw entities into templates hoping every `if` block guards properly; a single partial accessing the wrong field leaks data.

### Distinguish Empty Data from Lacking Permission

The template uses `{{#if vm.document.content}}`: if `content` is an empty string, the section disappears even when the user holds read permission. That is a **UX/semantics issue**, not necessarily a security flaw. To show an empty permitted section, include `capabilities.canReadContent` or a discriminated union `contentView: { kind:"allowed", value:string } | { kind:"hidden" }`. Never use the presence of a secret as a permission flag.

## 15. Keep Sensitive Fields Out of Hidden Forms and Hydration

An SSR page often ships JavaScript alongside HTML. If the server sends:

```html
<script id="initial-state" type="application/json">
  {"document":{"id":"doc_a7","privateNotes":"..."}}
</script>
```

then `privateNotes` has reached the browser. `type="application/json"` does not make data secret. The same applies to:

- React/Next.js hydration state.
- Nuxt/Vue payloads, Remix loader data.
- Alpine.js `x-data`, Stimulus `data-*`.
- JSON embedded inside `<template>`, `noscript`, or comments.
- Hidden inputs containing `role`, `canApprove`, or `originalOwnerId`.

### Data Transport Rule

**Serialize only the authorized `DocumentViewModel`**, never `DocumentFacts` or raw ORM entities. Safely escape JSON inside HTML/script contexts (e.g., preventing closing-tag/script breakouts) using protected framework serializers rather than string concatenation.

**Output encoding remains independent of permissions:** ACL-filtered JSON embedded unsafely can still cause XSS. Conversely, perfectly escaped JSON still leaks if it contains secrets the viewer cannot read.

## 16. Partials, Layouts, Components, and Helpers: Easy Policy-Bypass Spots

A page typically composes multiple layers:

```text
documents/show
  ├── layouts/base
  ├── partials/document-header
  ├── partials/document-actions
  ├── partials/owner-card
  ├── partials/private-notes
  └── partials/recent-activity
```

Risk: the controller protects `document-actions`, while `owner-card` or `recent-activity` reads `rawDocument.ownerEmail`, `auditEvents`, or `comment.privateBody` directly without dedicated permissions.

### Two Safe Organization Approaches

1. **Each partial receives only a minimal DTO** already permitted, e.g., `ownerCard: { displayName }` when the viewer has access.
2. **Components/helpers enforce action/field checks server-side** when they must load extra data, using trusted principal/tenant/resource context and an explicit PEP.

Never use global helpers like:

```handlebars
{{!-- ANTI-PATTERN: global role check, skipping object and tenant. --}}
{{#if currentUser.isAdmin}}
  {{> private-notes document=rawDocument}}
{{/if}}
```

Instead, populate `privateNotes` in the DTO **only after `document:read-private-notes` Permits** and pass the projected data to the partial.

### Include/Partial Is Not an Automatic Authorization Boundary

Template engines merely assemble HTML. They do not inherently know:

- Which tenant the actor holds membership in.
- Which fields are readable.
- Whether parent–child relationships are valid.
- Current explicit denies or clearances.
- For whom this view fragment will be cached.

Define clear rules on **who builds view models and which data each partial may receive**.

## 17. Layouts and Navigation: Visibility Is Not Authority

Server-rendered menus often look like:

```handlebars
<nav>
  {{#if vm.navigation.canManageMembers}}
    <a href="/members/manage">Manage Members</a>
  {{/if}}
  {{#if vm.navigation.canViewBilling}}
    <a href="/billing">Billing</a>
  {{/if}}
</nav>
```

Right usage: bind these capabilities to the **verified current tenant** and functional permissions. Still:

- Users can type URLs absent from the menu.
- Forms and APIs behind `/members/manage` and `/billing` must enforce independently.
- Menus cached for tenant A must never be reused when the user switches to tenant B.
- `tenant_admin@org_a` must not display admin menus on `org_b`.
- Access to a settings page does not grant every mutation inside that page.

**Never treat "the menu is hidden so nobody will call the endpoint" as a security policy.**

## 18. Form Actions: Handlers Must Re-Check the Full Policy

This is crucial: when a template renders the Approve form for Bob at `t0`, Bob might submit that form after:

- His reviewer role was revoked.
- Someone else already approved or archived the document.
- Bob lost tenant membership.
- The document changed owner/tenant.
- SoD/ABAC policies changed.
- Bob's MFA no longer satisfies requirements.

Recheck the **POST action** against current state. Even a valid CSRF token in the template does not replace permissions.

### PEP for POST Approve

```ts
// TypeScript pseudocode; not a standalone program.
async function approveDocument(req: Request, res: Response) {
  const requestId = trustedRequestId();
  const principal = await authn.authenticate(req);
  if (!principal || !principal.active) {
    return res.status(401).render("errors/unauthenticated", { requestId });
  }
  if (!await csrf.verify(req, principal.sessionId)) {
    return res.status(403).render("errors/forbidden", { requestId });
  }

  const docId = parseDocumentId(req.params.docId);
  if (!docId || !isAllowedApproveForm(req.body)) {
    return res.status(400).render("errors/invalid-request", { requestId });
  }

  let doc: DocumentFacts | null;
  let decision: Decision;
  try {
    doc = await documents.loadFactsByGlobalId(docId);
    if (!doc) return res.status(404).render("errors/not-found", { requestId });
    decision = await authorization.evaluateAction({
      principal, action: "document:approve", resource: doc
    });
  } catch {
    return res.status(503).render("errors/unavailable", { requestId });
  }

  if (decision.effect !== "Permit") {
    await auditAuthorizationDecision({
      requestId, principalId: principal.id,
      action: "document:approve", resourceId: doc.id,
      tenantId: doc.tenantId, effect: decision.effect,
      enforcementOutcome: "NOT_EXECUTED"
    });
    if (decision.effect === "Indeterminate") {
      return res.status(503).render("errors/unavailable", { requestId });
    }
    return res.status(404).render("errors/not-found", { requestId });
  }

  // Service must guard role/grant/state/tenant/SoD at commit.
  const outcome = await documentCommands.approveWithGuards({
    principalId: principal.id,
    documentId: doc.id,
    verifiedTenantId: doc.tenantId,
    expectedVersion: doc.authzVersion,
    expectedAuthzRevision: decision.authzRevision,
    requestId
  });

  if (!outcome.committed) {
    return res.status(409).render("errors/state-changed", { requestId });
  }
  return res.redirect(303, "/documents/" + doc.id);
}
```

**Illustrative snippet with undeclared dependencies.** `isAllowedApproveForm` must reject/ignore fields like `approvedBy`, `status`, `tenantId`, `isAdmin`. For routes carrying tenant in the path, verify the path matches the **real tenant**. Handle transaction/audit/outbox exceptions, protect post-redirect responses, and enforce session-appropriate CSRF. `outcome.committed` is trustworthy only if the command genuinely implements atomic guards/consistency semantics.

### Never Mix Read Permissions with Action Permissions

The pattern above uses `document:approve`, **not** `document:read-metadata`. That the server once rendered the page or form is not proof the actor can approve at POST time.

## 19. Transactions, Revisions, and TOCTOU Post-Check

```text
t0: GET renders approve form for Bob
t1: POST starts, PDP returns Permit
t2: Admin revokes Bob's role; document changes state
t3: Service writes approved via UPDATE WHERE id=?
```

Checking policy before POST without guarding commit time creates **time-of-check/time-of-use (TOCTOU)**. Pattern for document state:

```sql
-- Illustrates DB guard; does not replace membership/SoD/MFA checks.
UPDATE documents
SET status = 'approved',
    approved_by = :verified_principal_id,
    authz_version = authz_version + 1
WHERE id = :document_id
  AND tenant_id = :verified_tenant_id
  AND status = 'submitted'
  AND creator_id <> :verified_principal_id
  AND authz_version = :expected_authz_version
RETURNING id, tenant_id, status, authz_version;
```

If `UPDATE` returns 0 rows, never report success. Yet the SQL above **does not prove the reviewer role/MFA remained valid at commit**. Permission sources can change independently of `documents.authz_version`; use snapshots, locks, consistency tokens, or rechecks per product revocation requirements.

### Consistent Audit/Outbox

`document.approved` events must never emit before the transaction commits or without outbox/reconciliation guarantees. A `403` request where DB or queues changed is an enforcement failure. Audits must separate **decisions** from **business outcomes**, never equating "PDP Permit" with "committed."

## 20. Hidden Inputs, `readonly`, and Mass Assignment

A template might render:

```html
<form method="post" action="/documents/doc_a7/update">
  <input name="title" value="Contract Proposal">
  <input type="hidden" name="ownerId" value="user_alice">
  <input type="hidden" name="tenantId" value="org_a">
  <input type="hidden" name="status" value="submitted">
  <button type="submit">Save</button>
</form>
```

**Never** treat hidden/read-only values as immutable. Clients can send `ownerId=user_minh` or `status=approved`, even when no input appears in the UI.

On the server:

- Parse the body into an **allowlisted** DTO for `document:update-title`, e.g., only `title`.
- Obtain `tenantId`, `ownerId`, and `status` from repositories/server workflows, never hidden inputs.
- Check **field-level** permissions on editable fields.
- Reject unknown fields or ignore per controlled contract; never pass raw bodies to ORMs.
- When optimistic concurrency is needed, clients can send `version` as a comparison precondition, yet the server verifies current version and policy—`version` is **not** a permission.

`readonly`, `disabled`, hidden inputs, and client validators are UX/validation aids; **they lock nothing on the server**.

## 21. Error Pages, Partial Fallbacks, and Exception Paths

Errors can leak data even when the main page is guarded:

```text
GET /documents/doc_private
  -> PEP Deny
  -> error renderer receives rawDocument
  -> error template prints "Document doc_private belongs to org_b..."
```

Ensure:

1. `403/404` never renders raw resource/ACL/tenant/owner details for unauthorized callers.
2. `500/503` contains no stack traces, serialized view contexts, tokens, SQL, or secret internal IDs.
3. Error partials, layouts, flash messages, breadcrumbs, and recent activity leak no metadata either.
4. For private objects, the API can return `404` for both non-existent and unauthorized per contract without overly descriptive distinguishing messages.
5. `Indeterminate`/PIP timeouts never cause code to fall back to "render everything" templates or stale `isAdmin`.

**Never** handle template engine errors by rendering the full page with raw models "to avoid disrupting the user."

## 22. Caching HTML, Template Fragments, and CDNs Is Part of Authorization

With SSR, rendered HTML often contains:

- Principal, active tenant, and username.
- Buttons/forms depending on role/action.
- Titles/metadata/content per ACL.
- Session- or request-bound CSRF tokens.
- Inline hydration state, signed download links.

A cache key using only the URL:

```text
GET /documents/doc_a7
cache key = "/documents/doc_a7"

Bob holds reviewer permission -> caches HTML containing Approve form.
Minh viewer -> receives Bob's HTML if cache is shared.
```

If that cache also contains private content or CSRF tokens, it becomes a **data and session-context leak**, not merely a "wrong button shown."

### Cache Layers to Examine

| Cache | Risk | Mitigation |
| --- | --- | --- |
| Server response cache | Serves another principal's HTML | Scope by principal/tenant/permission or disable caching private pages |
| Fragment/partial cache | `private-notes`/toolbar block reused | Key by exact authority context or check permissions when reading fragment |
| Reverse proxy/CDN | Private HTML stored publicly | `Cache-Control: private, no-store` where right; explicit edge config |
| Template component cache | Helper holds global mutable user context | Isolate per request, never reuse view models |
| Hydration/SSG/ISR | Static HTML contains user-specific data | Never publicly pre-render private content; guard SSR boundaries |
| Authorization decision cache | Stale `Permit` post-revocation | Revisions, expiry, invalidation, and consistency |

**`Vary: Cookie` is not a universal solution** for private data; proxies/CDNs follow varying rules and cookies can cause discrepancies. For sensitive pages, `private, no-store` is a prudent default, while still checking server-side fragment caches.

### User/Tenant Ordering Tests

1. Bob loads the page, then Minh loads the same URL immediately after.
2. Minh loads first, then Bob loads.
3. Bob is in tenant A, then switches to tenant B in the same session.
4. Permissions are revoked between initial render and cached render.

Never reuse HTML or capabilities that leak content/metadata, and stale forms lingering in browsers must never unlock POST endpoints.

## 23. SSR Hydration and Server Components: Boundaries Still Exist

In modern apps, pages may render on the server and hydrate on the client. **SSR does not make the client trustworthy**:

- Loaders/server components must check permissions before returning data.
- Server actions/mutations must recheck action/resource and session **at execution time**.
- Serialized/hydration props must be **authorized DTOs**, never raw ORM entities.
- Component bundles may ship to everyone; hiding a menu is not route security.
- Incremental static regeneration/edge rendering must separate public pages from user-specific pages.
- Prefetching, streaming SSR, and suspense must never emit private segments before permissions resolve.

### Streaming Responses Are Especially Hazardous

If the server starts streaming HTML carrying `title`/`privateNotes` before PIP completes, bytes already sent cannot be "recalled" once `Deny` arrives. Therefore:

1. Check permissions **before emitting sensitive chunks**.
2. Define boundaries per segment/partial.
3. When authorization is indeterminate, **never stream private content** followed by an error message later in the HTML.
4. Guard early hints, preload URLs, response headers, and metadata if they can reveal resources.

## 24. Email Templates, Print Views, PDFs, and Exports Need Policies Too

Server-side templates do more than render web pages. The same data can exit via:

```text
GET  /documents/doc_a7/print
POST /documents/doc_a7/email
POST /documents/doc_a7/export
GET  /exports/job_42/download
```

**Never use `document:read-metadata` permission to export full content or private notes.**

- **Print views:** verify `document:print` or content-read permission per policy; DTO includes only allowed fields.
- **Email:** requester, recipients, tenant, audience, and permitted content must be verified; email templates do not decide recipient rights themselves.
- **PDF exports:** create long-lived artifacts containing sensitive data; require export permission, field projection, and download checks.
- **Previews/thumbnails:** never bypass the source document's ACL.
- **Async jobs:** check at enqueue, at execution per policy, and on output download.
- **Scheduled digests:** workload identities and recipient lists need proper scoping; never use an admin service token as read permission for every recipient.

If the system passes the same raw entity to both web pages and PDFs, ensure the PDF renderer **receives no extra fields** simply because it runs on the backend.

## 25. SoD, ABAC, and Business State in Template Policies

In our example:

```text
GET page:
  metadata may be viewed even while document is submitted.

document:approve:
  reviewer@real tenant
  AND status=submitted
  AND reviewer != creator
  AND sufficient MFA
  AND no applicable deny

document:read-private-notes:
  ACL/owner + matching classification/clearance
```

This means:

| Actor | Can see title? | Sees private notes? | Sees Approve form? |
| --- | --- | --- | --- |
| Alice, owner/creator | Yes | Per field permission | No if self-approval forbidden |
| Bob, same-tenant reviewer | Yes | Not by default | Yes, when SoD/MFA/state pass |
| Minh, viewer with metadata ACL | Yes | No | No |
| Lan, tenant B reviewer | No for private doc A | No | No |
| Unauthenticated | No | No | No |

**Permission to render a form does not replace the action endpoint:** Bob might see the form while `status` is `submitted`, yet by submit time the state may already be `approved`. The endpoint must guard workflow state at commit.

## 26. Auditing Decisions and Outcomes During Web Rendering

Suggested audit event:

```json
{
  "eventType": "AUTHORIZATION_DECISION",
  "requestId": "req_318",
  "principalId": "user_bob",
  "tenantId": "org_a",
  "resourceType": "document",
  "resourceId": "doc_a7",
  "action": "document:read-metadata",
  "effect": "Permit",
  "policyVersion": "docs-policy-v6",
  "authzRevision": "acl-218",
  "enforcementOutcome": "RENDER_ALLOWED"
}
```

For POST approve, additionally audit the `document:approve` decision and exact outcome (`COMMITTED`, `REJECTED`, or `ROLLED_BACK`), never equating `Permit` with a successful mutation.

**Never log** full view models, access tokens, CSRF tokens, secret-laden HTML, cookies, or sensitive bodies. Audits and logs themselves need scoped viewing permissions by tenant and role; never let business admins arbitrarily delete relevant evidence.

### Permissions Apply to Audit-View Templates Too

An admin allowed to approve documents does not automatically get to view access history, actor emails, or security notes. `/documents/doc_a7/audit` requires its own policy and renders only audit fields the actor is permitted to know.

## 27. Server-Side Template Policy Test Matrix

Tests must cover **both HTML responses** and **POST endpoints** across distinct principals and tenants. Use synthetic test data in authorized environments; never test against out-of-scope systems or data.

| # | Scenario | Expected |
| --- | --- | --- |
| 1 | Alice owner views `doc_a7` page | Properly scoped metadata displayed |
| 2 | Minh viewer with metadata ACL views `doc_a7` | Sees title, excludes `privateNotes` |
| 3 | Lan `reviewer@org_b` requests `doc_a7@org_a` | Zero A data rendered |
| 4 | Anonymous GET private page | 401 or safe login redirect |
| 5 | Principal holds role in another tenant | Cross-tenant role never applied |
| 6 | Actor holds `read-metadata` but not `read-content` | Content excluded from HTML |
| 7 | Actor holds `read-content` but not `read-private-notes` | Private notes omitted |
| 8 | Private note appears in HTML comment | Test FAILS: metadata leak |
| 9 | Private note appears in `data-*` attribute | Test FAILS |
| 10 | Private note sits inside hidden input | Test FAILS |
| 11 | Secret sits in hydration/inline JSON | Test FAILS |
| 12 | Template escapes secret yet prints it for viewer | Test FAILS authorization |
| 13 | Raw ORM entity passed into layout/partial | Test checks serializer/field leaks |
| 14 | Partial `owner-card` leaks owner email | Return only if field permission Permits |
| 15 | Breadcrumb/sidebar shows unauthorized doc name | Zero metadata leaked |
| 16 | Error page prints resource tenant/ACL post-Deny | Zero data leaked |
| 17 | Template engine error prints view context/stack trace | No secrets/PII exposed |
| 18 | Eligible reviewer sees Approve form | Positive UI render |
| 19 | Viewer sees no Approve form | UI renders right capabilities |
| 20 | Viewer sends direct POST approve despite hidden form | Server Denies, zero side effects |
| 21 | Viewer alters HTML to inject form | Server Denies |
| 22 | Form has valid CSRF token yet lacks approve permission | Server Denies |
| 23 | Form missing/bad CSRF token while user holds role | Blocked per CSRF policy |
| 24 | Reviewer revoked after form renders | POST Denied per current permissions |
| 25 | Document changes state after form renders | Approve does not commit in wrong state |
| 26 | Reviewer is creator and tries self-approve | SoD Deny |
| 27 | Tenant B reviewer POSTs doc A | B permissions unused in A |
| 28 | Body sends forged `approvedBy`/`isAdmin` | No escalation or impersonation |
| 29 | PATCH sends `status=approved` when only title editable | Mass assignment blocked |
| 30 | Rendered hidden `tenantId` tampered by client | Server still uses real tenant |
| 31 | `edit` permission does not grant `share`/`transfer-owner` | No broad action inference |
| 32 | PIP/PDP errors while loading field decisions | Never renders secrets from fallback |
| 33 | `NotApplicable` decision | Never defaults to `Permit` |
| 34 | Server starts streaming private chunk pre-check | Test FAILS |
| 35 | SSR hydration serializes raw entity | Test FAILS |
| 36 | HTML response cache shared between Bob and Minh | Never serves Bob's page to Minh |
| 37 | Shared `privateNotes` fragment cache | Never leaks content |
| 38 | CDN publicly caches private page | Never stored/served out of scope |
| 39 | User switches tenant in same session | Menus/partials match new tenant |
| 40 | ACL revoked while HTML cache retains Permit | Honors TTL/invalidation/freshness contract |
| 41 | GraphQL/REST action called outside SSR form | Equivalent enforcement |
| 42 | Export/print uses raw document | Outputs no out-of-scope fields |
| 43 | Email template sends `privateNotes` to unauthorized recipient | Blocked |
| 44 | Preview/thumbnail/download bypasses permissions | Blocked accordingly |
| 45 | Job enqueued pre-revocation, runs post-revocation | Worker enforces policy |
| 46 | POST API returns 403 yet DB status changes | Test FAILS due to side effect |
| 47 | POST API returns 403 yet queue/outbox emitted | Test FAILS |
| 48 | Audit logs `Permit` while transaction rolled back | Never mislabeled COMMITTED |
| 49 | Router alias/legacy admin action lacking UI | Still checks right action |
| 50 | `GET /audit` on doc despite content permission | Checks dedicated audit-read permission |
| 51 | GET metadata permitted while content denied | View model isolates fields safely |
| 52 | Renderer uses triple-stash raw HTML on user input | Separate XSS/contextual encoding tests |

**Note:** authorization tests and XSS tests cover **two distinct control classes**. Test #52 targets output encoding: Handlebars `{{{rawHtml}}}` can bypass escaping if misused. Even when policy lets a user read content, HTML must be contextually encoded/sanitized; conversely, perfectly escaped text remains a leak if read permission was missing.

## 28. TypeScript Integration Tests: HTML Contains No Forbidden Fields

The snippets below are test runner pseudocode; `api`, `fixture`, `testDb`, and `testOutbox` represent application test dependencies.

```ts
test("metadata-only viewer sees no private field in SSR HTML", async () => {
  await fixture.seedDocument({
    tenantId: "org_a",
    id: "doc_a7",
    privateNotes: "PRIVATE_NOTES_TEST_MARKER"
  });
  await fixture.allowMetadataOnly("user_minh", "org_a", "doc_a7");

  const response = await api.get(
    "/tenants/org_a/documents/doc_a7",
    { as: "user_minh" }
  );

  expect(response.status).toBe(200);
  expect(response.text).toContain("Contract Proposal");
  expect(response.text).not.toContain("PRIVATE_NOTES_TEST_MARKER");
  expect(response.text).not.toContain("data-private-notes=");
  // Hydration may exist, yet must never carry secret fields.
  expect(response.text).not.toContain('"privateNotes":"PRIVATE_NOTES_TEST_MARKER"');
});
```

**Never rely solely on CSS selectors** checking whether a section is hidden. Assert against the **entire response body**, including scripts, comments, and HTML source. If the test renders a fixture lacking `privateNotes`, asserting "does not contain marker" proves nothing; seed real markers via test admin fixtures.

### Testing That the Endpoint Still Denies Even When the Form Is Unrendered

```ts
test("viewer cannot approve by direct POST", async () => {
  const before = await testDb.readDocumentAsFixtureAdmin(
    "org_a", "doc_a7"
  );
  const outboxBefore = await testOutbox.countEvents(
    "org_a", "doc_a7", "document.approved"
  );

  const response = await api.post(
    "/documents/doc_a7/approve",
    { _csrf: await fixture.validCsrfFor("user_minh") },
    { as: "user_minh" }
  );

  expect([403, 404]).toContain(response.status);
  expect(await testDb.readDocumentAsFixtureAdmin(
    "org_a", "doc_a7"
  )).toEqual(before);
  expect(await testOutbox.countEvents(
    "org_a", "doc_a7", "document.approved"
  )).toBe(outboxBefore);
});
```

This test deliberately supplies a **valid CSRF token** so it does not stop at CSRF before reaching authorization; only then can it catch missing `document:approve` checks. A test receiving 403 solely from an invalid CSRF token can false-pass even when the endpoint has zero permission checks.

### Positive Control Test

```ts
test("eligible reviewer sees Approve and can submit", async () => {
  await fixture.resetSubmittedDocument("org_a", "doc_a7");
  await fixture.makeReviewerWithRecentMfa("user_bob", "org_a");

  const page = await api.get(
    "/tenants/org_a/documents/doc_a7",
    { as: "user_bob" }
  );
  expect(page.status).toBe(200);
  expect(page.text).toContain("Approve");

  const csrfToken = fixture.extractCsrfFromAuthorizedPage(page);
  const submit = await api.post(
    "/documents/doc_a7/approve",
    { _csrf: csrfToken },
    { as: "user_bob" }
  );
  expect([200, 303]).toContain(submit.status);
  const doc = await testDb.readDocumentAsFixtureAdmin(
    "org_a", "doc_a7"
  );
  expect(doc.status).toBe("approved");
});
```

**Each test needs independent fixtures:** after the reviewer test approves the document, its status changes. Running a viewer test next without resetting could Deny because `status != submitted` rather than missing role. Inspect decision reasons via internal audit tests when needed, without exposing detailed reasons in public responses.

## 29. Testing Caches, Fallbacks, and Permission Changes

```ts
test("SSR page is not reused across principals", async () => {
  await fixture.seedDocument({
    tenantId: "org_a", id: "doc_a7",
    privateNotes: "PRIVATE_NOTES_TEST_MARKER"
  });
  await fixture.allowPrivateNotes("user_alice", "org_a", "doc_a7");
  await fixture.allowMetadataOnly("user_minh", "org_a", "doc_a7");

  const ownerPage = await api.get(
    "/tenants/org_a/documents/doc_a7",
    { as: "user_alice" }
  );
  expect(ownerPage.status).toBe(200);
  expect(ownerPage.text).toContain("PRIVATE_NOTES_TEST_MARKER");

  const viewerPage = await api.get(
    "/tenants/org_a/documents/doc_a7",
    { as: "user_minh" }
  );
  expect(viewerPage.status).toBe(200);
  expect(viewerPage.text).not.toContain("PRIVATE_NOTES_TEST_MARKER");
});

test("indeterminate authorization never falls back to raw template", async () => {
  await fixture.seedDocument({
    tenantId: "org_a", id: "doc_a7",
    privateNotes: "PRIVATE_NOTES_TEST_MARKER"
  });
  await fixture.makeAuthorizationSourceUnavailable();
  const page = await api.get(
    "/tenants/org_a/documents/doc_a7",
    { as: "user_minh" }
  );
  expect(page.status).toBe(503); // Safe failure contract.
  expect(page.text).not.toContain("PRIVATE_NOTES_TEST_MARKER");
  expect(page.text).not.toContain("DocumentFacts");
});
```

The second test requires `503` per the example's API contract and asserts the error response serves **no** private data. An unexpected `500` can mask bugs and is not itself a good test result. Error fixtures must be restored after each test so subsequent tests are unaffected.

## 30. Case Study Exercises and Solutions

### Scenario A — Template Hides Button, Endpoint Allows Approval

Minh's page does not render the Approve form because `canApprove=false`. However, `POST /documents/doc_a7/approve` requires only being logged in and still approves successfully.

**Answer:** Template conditions are UX only. This is a function/object authorization bug. The endpoint must check `document:approve` with tenant, object, SoD, state, and current context **before mutating**; negative tests must assert DB/outbox remain unchanged.

### Scenario B — Notes Hidden via CSS

The template always renders `privateNotes` while setting `style="display:none"` for viewers. Does this protect the data?

**Answer:** No. The secret is already inside the HTML sent to the client. The view model builder must **never load or include `privateNotes`** in the response if the actor lacks `read-private-notes`.

### Scenario C — Content Hidden Visually, Yet Hydration Retains It

SSR omitted the private-notes section, yet `window.__INITIAL_DATA__` still serialized the raw entity. What is the flaw?

**Answer:** Field-level authorization leak via hydration. Both template HTML and serialized JSON must use the **authorized view model**, never raw entities. Also contextually escape JSON to prevent XSS.

### Scenario D — Admin Role in Another Tenant

Minh is admin in `org_a` and viewer in `org_b`. The server renders an `org_b` document page and checks `principal.roles.includes("admin")` to display the Transfer Owner button. Is this right?

**Answer:** Wrong. Admin roles require **tenant scoping**, distinct actions, and object policies. `org_a` admin permissions do not allow transferring `org_b` documents; even an admin in the right tenant can perform only policy-permitted actions.

### Scenario E — Form Rendered Yesterday

Bob saw the Approve button yesterday; this morning his role was revoked while the tab stayed open. Bob submits the form with a still-valid CSRF token.

**Answer:** The endpoint must re-verify permissions at POST time. Valid CSRF does not create `Permit`. Where instant revocation is required, enforce matching freshness/guards; never trust capabilities from GET.

### Scenario F — Partial Cache Mixing

Bob's page includes the `private-notes` partial, and the server caches the fragment by `documentId`. Minh opens the same page and receives Bob's cached fragment.

**Answer:** This is a cross-principal data leak. Never cache private fragments by shared document ID; scope caches by proven authority context or use `no-store`/authorization guards when serving fragments.

### Scenario G — Template Prints Detailed Error

When the PDP returns Deny, the error template displays `"Document doc_a7 belongs to org_a, owner Alice"` to Lan in `org_b`. What is wrong?

**Answer:** Potential metadata leak. Use appropriate `403/404` responses and minimal error DTOs; internal audits record detailed reasons separately without disclosing out-of-scope resources/owners.

### Scenario H — PDF Prints Differently from Web Page

The web page hides `privateNotes` per policy, yet PDF export uses the raw entity and prints all notes. Is fixing only the HTML template enough?

**Answer:** No. PDF/export is a separate data-reading path; it must enforce export/content/field permissions and use the corresponding projection. Never treat export jobs as "internal so unrestricted."

### Scenario I — Audit Confuses Decision with Outcome

The PDP returns `Permit` for Bob's approval, yet the transaction rolls back because the document was already archived. Audit logs `document.approved COMMITTED`. Where is the flaw?

**Answer:** `Permit` is an authorization decision, not a commit outcome. Emit business events post-commit or via consistent outboxes; rollbacks must never be labeled as committed approvals.

## 31. Server-Side Template Policy Implementation Checklist

- [ ] Templates receive only authorized view models/DTOs, never raw ORM entities?
- [ ] Private page GETs enforce a PEP pre-render, verifying real subject/action/resource/tenant?
- [ ] Content/notes/ownerEmail/audit fields enforce separate read policies where required?
- [ ] Template conditions are used for UX, **never** as proof of POST permission?
- [ ] Permissions evaluated per distinct action: Edit/Approve/Share/Export/Delete/Transfer?
- [ ] Actor/tenant/owner/ACL/ABAC/SoD come from trusted server PIPs, never headers/body?
- [ ] Secrets omitted from hidden inputs, CSS-hidden sections, HTML comments, `data-*`, and hydration JSON?
- [ ] Contextual output encoding/auto-escaping enforced; avoid arbitrary triple-stash/raw HTML?
- [ ] Layouts/partials/helpers/nested components receive only field-authorized data?
- [ ] Menus/navigation follow the real tenant, while routes/APIs enforce independently?
- [ ] Form POSTs enforce appropriate CSRF defenses **and** current-action authorization?
- [ ] Request bodies validated and allowlisted; never mass-assign `status`, `role`, `ownerId`, `tenantId`?
- [ ] Server transactions/guards prevent TOCTOU/revocation/state changes after render or PDP check?
- [ ] `Deny`/`NotApplicable`/`Indeterminate` never turn into `Permit` or raw template fallbacks?
- [ ] Error pages/404/503 never leak names, owners, tenants, ACLs, or tokens?
- [ ] Streaming SSR emits no private chunks before authorization completes?
- [ ] HTML/fragment/CDN caches scope by principal/tenant/permission or disable caching private data?
- [ ] Email/print/PDF/export/preview templates and workers enforce dedicated read/field policies?
- [ ] Audits separate decisions from outcomes and never log tokens/secrets/full HTML?
- [ ] Integration tests inspect **raw HTML**, scripts/hydration, hidden fields, form POSTs, side effects, and caches?
- [ ] Tests include positive controls, cross-tenant roles, revocation between GET/POST, PIP timeouts, and concurrent updates?

## 32. Conclusion

**Server-side template policy** is not as simple as placing an `if (isAdmin)` check inside HTML. A secure web application must **authenticate the principal**, resolve the **real tenant/resource**, evaluate RBAC/ABAC/owner/ACL/field permissions through trusted PIP/PDP, and then **project into a view model holding only permitted data** prior to rendering. Template conditions align the UI with permissions yet **never replace PEPs for forms, APIs, server actions, workers, or downloads**.

When combining **field projection, contextual escaping, action-specific checks, CSRF defenses, transaction/TOCTOU guards, cache isolation, streaming boundaries, auditing, and testing both HTML responses and side effects**, a system simultaneously curbs information leaks on server-rendered pages and blocks unauthorized operations. That is how **least privilege**, **deny by default**, **fail closed**, and **tenant isolation** are applied across the entire web application authorization lifecycle.
