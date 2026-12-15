# Controller Authorization: Enforcing Access Control in Web Controllers

In a project management application, Lan logs in successfully and holds the `editor` role in tenant A, project P-10. Lan calls:

```http
PATCH /tenants/A/projects/P-10/documents/D-17
Authorization: Bearer <access-token>
Content-Type: application/json

{ "title": "Updated Plan" }
```

The controller receives the request, authenticates the user, and invokes the update service. If the controller only checks `isAuthenticated()` or `hasRole("editor")` and fetches the document by ID, Lan can try replacing `D-17` with the ID of a document from project P-20. If another endpoint allows `PATCH { "ownerId": "lan" }`, Lan could even claim ownership of the object.

Conversely, when the backend merely hides the "Edit" button in the UI, users can still send HTTP requests directly. Being logged in, hitting a valid route, and seeing an object in a list **is not enough to prove permission to perform an action on that specific object**.

**Controller authorization** is the design of access control points in **web controllers/route handlers** to turn an HTTP request into a well-founded decision: who the real subject is, which action is being called, on which resource, in which tenant and context; and then running the appropriate use case only if all conditions are satisfied.

This lesson belongs to the **Web authorization** chapter of the `SECURITY_AUTHORIZATION_FUNDAMENTALS` module. The goal is to clearly understand **how authentication differs from authorization**, practice **RBAC, ABAC, object-level and tenant-level access**, server-side enforcement, policy management, auditing, and testing authorization flaws. The code snippets below are **illustrative examples**, not complete production libraries or configurations.

## 1. Where Does the Controller Sit in Authorization Architecture?

A web application typically consists of:

```mermaid
flowchart TD
    C["Browser / Mobile / API client"] --> G["Gateway, Filter, AuthN Middleware"]
    G --> R["Router: method + path -> action"]
    R --> CT["Controller / Route handler (PEP)"]
    CT --> P["Policy Decision Point"]
    CT --> S["Application service / Use case"]
    P --> I["Membership / ACL / Relationship / Attributes"]
    S --> DB["Repository + Transaction"]
    DB --> AUD["Audit / Outbox / Event"]
    S --> DTO["Field-authorized DTO"]
    DTO --> C
```

The **Policy Enforcement Point (PEP)** is where the decision is **enforced**: without a valid Permit, no reading, modifying, deleting, granting permissions, or emitting data is allowed. The controller is often a natural PEP because every HTTP request to a use case passes through it.

The **Policy Decision Point (PDP)** is where it is **decided** whether the subject has permission for a specific action and resource. A PDP can be a function, a policy library, or a centralized service.

The **Policy Information Point (PIP)** or attribute source is where trusted facts are retrieved: account, membership, resource owner, ACL, classification, workflow state, and MFA.

The **service/use case** executes business logic. For sensitive actions, the service should also enforce or verify permissions at the point of data modification so it does **not rely entirely on a single controller**.

### The Controller Is Not the Single Source of Truth

The same use case can be invoked via REST, GraphQL, RPC, WebSocket, admin tools, queue consumers, or another service. If permission checks live only in `DocumentsController.update()`, a worker calling `DocumentsService.update()` directly can bypass them.

A common sensible division is:

- **Gateway/filter:** validates tokens or sessions, blocks unregistered routes, handles coarse route permissions if applicable.
- **Controller:** maps HTTP to a specific action, validates input, ensures principal and tenant context are verified, disallows workflow jumping via fields.
- **Application service:** loads the real resource and authorization facts, evaluates the policy on the specific resource, executes within an appropriate transaction/consistency scope.
- **Repository/database:** uses tenant-scoped queries, locks/versions, constraints, and RLS when appropriate.
- **Response mapper:** outputs only fields the actor is allowed to see.

**A Gateway Permit allowing pass-through does not mean the service must execute. Neither must a Controller Permit lead to skipping mandatory checks at the business layer.**

## 2. Distinguishing Authentication, Routing, Validation, and Authorization

| Check | Question | Example | If missing |
| --- | --- | --- | --- |
| Authentication | Who actually sent the request? | Verified token with `sub=user-lan` | Identity spoofing |
| Route matching | Which action does this request execute? | `PATCH /documents/:id` → `document.update` | Using a light action to do a privileged operation |
| Input validation | Is input properly formatted? | `title` is a length-bounded string | Injection, crashes, mass assignment |
| Tenant authorization | Is the user active in the chosen tenant? | Lan active in A | Cross-tenant BOLA |
| Object authorization | Does the user have permission on **this document**? | Lan can edit D-17/P-10 | IDOR/BOLA |
| Workflow authorization | Does the action match state/duties? | Document is draft, not locked | Out-of-process approval or edit |
| Field authorization | Is the specific field readable/editable? | `ownerId` disallowed on normal PATCH | Overposting and data leaks |
| Audit & obligations | Were side-effect conditions fulfilled? | Audit success written on commit | Missing evidence / non-compliant execution |

**Successful authentication does not create authorization.** Having a valid role does not mean a user can operate on every object of that type.

A controller reading IDs from a route typically **knows only client-chosen selectors**; the true owner/project/tenant must be looked up from the server or a trusted store. Finding an object does not mean it is authorized.

### CSRF and CORS Are Related but Do Not Replace Authorization

- **CSRF** protects against state-changing requests triggered via a browser with ambient credentials (such as cookies). Use CSRF defenses, SameSite, and controls suited to that authentication setup.
- **CORS** governs whether a browser may read responses from another origin. Non-browser clients can still call APIs; CORS **is not** a user/resource permission check.
- **Rate limiting** caps request frequency and cannot substitute for `document.read` or `document.delete` decisions.

## 3. Every Controller Method Needs a Canonical Action

Each endpoint must bind to a **server-side action**, rather than letting the client choose.

| Controller method / endpoint | Action | Enforcement boundary |
| --- | --- | --- |
| `GET /documents/:id` | `document.read` | Tenant + permission to view exact document |
| `GET /documents` | `document.list` | Readable set of documents |
| `POST /projects/:id/documents` | `document.create` | Create permission on parent project |
| `PATCH /documents/:id` | `document.update` | Object edit permission, state, and fields |
| `DELETE /documents/:id` | `document.delete` | Delete permission, retention, legal hold |
| `POST /documents/:id/share` | `document.share` | Recipient + scope + grant permissions |
| `POST /documents/:id/transfer-owner` | `document.transfer_owner` | Old/new owner, approval, tenant, SoD |
| `POST /documents/:id/approve` | `document.approve` | Maker-checker, revision, workflow |
| `POST /documents/:id/export` | `document.export` | Data classification, purpose, MFA |
| `GET /documents/:id/attachments/:fileId` | `attachment.download` | Parent-child relation + file policy |

Do not let `?action=read`, `req.body.permission="edit"`, or header `X-Action: document.read` replace the handler's real action.

### Do Not Lump Everything into One "canAccess"

An ambiguous `canAccessDocument(user, id)` method is easily misused: a read Permit gets reused for updates, or an update Permit gets reused for transferring ownership. Policy APIs should name the action explicitly:

```ts
authorize({
  subject: verifiedSubject,
  action: "document.transfer_owner",
  resource: verifiedDocument,
  context: trustedContext,
});
```

**Actions must not be inferred from a route string that the client can mutate.** Use an identified route registry or handler so that the same operation enforces the same policy across aliases or versions.

## 4. The Controller Must Load the Real Resource or Delegate Safely

A URL like:

```http
GET /tenants/A/projects/P-10/documents/D-17
```

contains three **untrusted** selectors. The server needs to know:

1. Is Lan active in tenant A?
2. Does D-17 actually belong to tenant A/P-10?
3. Does Lan have `document.read` permission on D-17?
4. Does D-17 have a restricted label, archived status, or special fields?
5. Immediately before returning a response or committing, is the permission still valid per contract?

Diagram:

```text
Client-supplied:
  tenantSelector=A; projectSelector=P-10; documentSelector=D-17
       |
       v
Verified principal + tenant membership
       |
       v
Database lookup tenant-scoped:
  document.id=D-17, actualTenant=A, actualProject=P-10
       |
       v
ACL / owner / role / ABAC / action / session context
       |
       v
PERMIT -> process; else return no data, make no state change
```

### Safe SQL Scoped by Tenant and Parent Relationship

```sql
SELECT
  d.id, d.tenant_id, d.project_id, d.owner_user_id,
  d.status, d.classification, d.version, d.legal_hold
FROM documents AS d
JOIN projects AS p
  ON p.tenant_id = d.tenant_id
 AND p.id = d.project_id
WHERE d.tenant_id = :verifiedTenantId
  AND d.project_id = :projectId
  AND d.id = :documentId
  AND d.deleted_at IS NULL;
```

The variables `:projectId` and `:documentId` remain selectors. The query proves the real relationship, **not yet a Permit**. Afterward, evaluate the actor's action permission, tenant membership, ACL, classification, and status.

A query using only `WHERE id = :documentId` may load another tenant's document; a JOIN on `project_id` alone may join the wrong project if IDs are only unique per tenant.

### Query Returns 0 Rows: 404 or 403?

An API may return `404` for resources outside the tenant to reduce existence probing, and `403` when confirming the actor lacks the action. The response contract should be consistent and minimize disclosure. Do not rely on differing error messages that create an **existence oracle** for objects.

If the permission/policy store fails, return an appropriate operational error but **never default to allow**.

## 5. Controller Guards, Annotations, and Service Policies Differ

Web frameworks often support filters, middleware, guards, or decorators/annotations:

```text
HTTP filter/middleware -> authn, coarse check
          |
          v
route guard / annotation -> route action, coarse role
          |
          v
controller -> request validation and orchestration
          |
          v
application service -> object-level PDP, transaction, audit
```

**A `@Roles("editor")` decorator or `@PreAuthorize("hasRole('EDITOR')")` annotation only checks the stated role.** It does not automatically know whether the user has permission on D-17 in a given project.

A good policy annotation must include object-level checks if the controller already holds the necessary data, or the controller/service continues checking the real resource. Never treat a "protected" annotation as proof that the entire write path is guarded.

### Common Mistakes with Annotations

- Omitting the annotation on a newly added method.
- Placing permissions at the class level while an overridden method changes semantics.
- Guarding a route selector `id` without verifying the real resource.
- Applying `@PermitAll` too broadly or configuring wildcard exceptions.
- Failing to check whether method security/proxying is **actually enabled and applied**.
- Checking only on REST controllers while forgetting services called from jobs/GraphQL/RPC.
- Running a guard **after** another middleware has written data or streamed a file.
- Confusing `@PostAuthorize` protecting a return value with preventing **side effects that already occurred**.

### Before or After Calling the Service?

**Pre-authorization** is usually appropriate to block before reading sensitive data or writing. **Post-authorization** can add checks on a returned object, but is dangerous when:

- The service already executed UPDATE/DELETE or emitted events before the post-check.
- Data was already streamed or partially returned.
- Part of the response, logs, or cache already captured unauthorized data.
- The service result is a proxy/lazy object causing unintended side effects.

Therefore, **do not use post-checks as the sole barrier for mutations**. For reads, prefer scoped queries and checks before serialization; if using post-checks, ensure no side effects/data emission occurred and the object is properly checked.

## 6. TypeScript: Defining Subject, Resource, and Policy

Example illustrating an application with REST controllers. Rules:

- The user must be an active member of tenant A and the project containing the document.
- Role `viewer` reads; `editor` reads and edits drafts; `manager` can delete drafts.
- The owner can edit drafts but cannot bypass tenant, clearance, or legal hold.
- ACLs can grant `document.read` or `document.update` on a specific object.
- Classification `restricted` requires `restricted` clearance.
- Share/transfer/approve actions use separate policies and endpoints, never passing through `document.update`.
- Every mandatory condition is checked **on the server**.

### 6.1. Data Types and Decision Results

```ts
type Action =
  | "document.read"
  | "document.update"
  | "document.delete";

type Role = "viewer" | "editor" | "manager";
type Clearance = "internal" | "restricted";

type VerifiedPrincipal = {
  id: string;
  sessionId: string;
};

type VerifiedMembership = {
  principalId: string;
  tenantId: string;
  projectIds: readonly string[];
  role: Role;
  clearance: Clearance;
  active: boolean;
};

type DocumentRecord = {
  id: string;
  tenantId: string;
  projectId: string;
  ownerUserId: string;
  status: "draft" | "published" | "locked";
  classification: Clearance;
  legalHold: boolean;
  version: number;
};

type VerifiedAcl = {
  documentId: string;
  tenantId: string;
  principalId: string;
  action: Action;
  active: boolean;
};

type Decision =
  | { effect: "PERMIT"; reason: "DOCUMENT_POLICY_MATCHED" }
  | { effect: "DENY"; reason: string };

const CLASS_LEVEL: Record<Clearance, number> = {
  internal: 0,
  restricted: 1,
};

const ROLE_ACTIONS: Record<Role, ReadonlySet<Action>> = {
  viewer: new Set(["document.read"]),
  editor: new Set(["document.read", "document.update"]),
  manager: new Set([
    "document.read", "document.update", "document.delete",
  ]),
};

function deny(reason: string): Decision {
  return { effect: "DENY", reason };
}
```

**Names like `Verified...` express the program's contract.** Creating this object via `request.body as VerifiedMembership` does not make TypeScript turn client data into proof of authority.

### 6.2. Pure Policy Function for Object/Action

```ts
function authorizeDocument(input: {
  actor: VerifiedPrincipal;
  membership: VerifiedMembership | null;
  document: DocumentRecord | null;
  acls: readonly VerifiedAcl[];
  action: Action;
}): Decision {
  const { actor, membership, document, acls, action } = input;

  if (!membership || !membership.active || !document ||
      membership.principalId !== actor.id) {
    return deny("SUBJECT_OR_RESOURCE_INVALID");
  }
  if (membership.tenantId !== document.tenantId) {
    return deny("TENANT_MISMATCH");
  }
  if (!membership.projectIds.includes(document.projectId)) {
    return deny("PROJECT_SCOPE_DENIED");
  }

  const userLevel = CLASS_LEVEL[membership.clearance];
  const documentLevel = CLASS_LEVEL[document.classification];
  if (userLevel === undefined || documentLevel === undefined ||
      userLevel < documentLevel) {
    return deny("CLASSIFICATION_DENIED");
  }

  // Never grant via an ACL matching only the action on a different document.
  const aclAllows = acls.some((acl) =>
    acl.active &&
    acl.tenantId === document.tenantId &&
    acl.documentId === document.id &&
    acl.principalId === actor.id &&
    acl.action === action
  );

  const roleAllows = ROLE_ACTIONS[membership.role]?.has(action) === true;
  const ownerAllows =
    document.ownerUserId === actor.id &&
    action === "document.update";

  if (!roleAllows && !aclAllows && !ownerAllows) {
    return deny("OBJECT_ACTION_NOT_GRANTED");
  }

  if (action === "document.read") {
    return { effect: "PERMIT", reason: "DOCUMENT_POLICY_MATCHED" };
  }

  if (action === "document.update") {
    if (document.status !== "draft" || document.legalHold) {
      return deny("DOCUMENT_NOT_EDITABLE");
    }
    return { effect: "PERMIT", reason: "DOCUMENT_POLICY_MATCHED" };
  }

  if (action === "document.delete") {
    if (document.status !== "draft" || document.legalHold) {
      return deny("DOCUMENT_CANNOT_BE_DELETED");
    }
    return { effect: "PERMIT", reason: "DOCUMENT_POLICY_MATCHED" };
  }

  return deny("UNKNOWN_ACTION");
}
```

**Example limitations:** a real application may have multiple roles, direct grants outside a project, graph relations, Deny rules, time-bound ACLs, hierarchies, field-level rules, and approvals. Keep the policy aligned with real semantics and never let users bypass scope simply because one `roleAllows` case returns true.

### Why Is Action an Enum/Registry?

`Action` in code is bound by the server; never parse an arbitrary string from the HTTP body and cast `as Action`. If an unrecognized action is passed, Deny—never use `default: read` or `default: permit`.

## 7. TypeScript: Thin Controller and Application Service with a Real PEP

Recommended pattern for systems with multiple entry points: the controller handles HTTP, while the use case/service is responsible for checking the resource inside an appropriate transaction.

### 7.1. Parsing Input with an Allowlist

```ts
type UpdateDocumentBody = {
  title?: string;
  summary?: string;
};

function parseUpdateBody(raw: unknown): UpdateDocumentBody | null {
  if (!raw || typeof raw !== "object" || Array.isArray(raw)) {
    return null;
  }
  const body = raw as Record<string, unknown>;
  const keys = Object.keys(body);
  if (keys.length === 0 ||
      keys.some((key) => !["title", "summary"].includes(key))) {
    return null;
  }
  if (body.title !== undefined &&
      (typeof body.title !== "string" ||
       body.title.trim().length === 0 ||
       body.title.length > 200)) {
    return null;
  }
  if (body.summary !== undefined &&
      (typeof body.summary !== "string" ||
       body.summary.length > 3000)) {
    return null;
  }

  return {
    ...(body.title !== undefined ? { title: body.title as string } : {}),
    ...(body.summary !== undefined
      ? { summary: body.summary as string } : {}),
  };
}
```

`ownerUserId`, `tenantId`, `projectId`, `status`, `approvedBy`, and `version` must not be modified through a normal content PATCH. Someone allowed to edit content **cannot automatically transfer ownership, move tenants, or approve**.

### 7.2. Controller Routes the Action, Not UI Policy

```ts
// Pseudocode for an Express-style framework.
async function updateDocumentController(req: HttpRequest) {
  const principal = await requireVerifiedPrincipal(req);
  if (!principal) return unauthorized();

  const body = parseUpdateBody(req.body);
  const tenantId = parseTenantSelector(req.params.tenantId);
  const projectId = parseProjectSelector(req.params.projectId);
  const documentId = parseDocumentSelector(req.params.documentId);
  if (!body || !tenantId || !projectId || !documentId) {
    return badRequest();
  }

  // Controller NEVER trusts role or ownerId in the body.
  return updateDocumentUseCase({
    actor: principal,
    tenantSelector: tenantId,
    projectSelector: projectId,
    documentSelector: documentId,
    patch: body,
  });
}
```

At the controller, `tenantSelector`, `projectSelector`, and `documentSelector` are request inputs. Naming a variable `tenantId` or parsing a UUID **does not make the ID authorized**.

### 7.3. Use Case Enforces Permissions Before Commit

```ts
async function updateDocumentUseCase(command: {
  actor: VerifiedPrincipal;
  tenantSelector: string;
  projectSelector: string;
  documentSelector: string;
  patch: UpdateDocumentBody;
}) {
  try {
    return await db.transaction(async (tx) => {
      // Membership must be loaded from authoritative IAM/DB.
      const membership = await tx.memberships.loadVerifiedActive({
        userId: command.actor.id,
        tenantId: command.tenantSelector,
      });
      if (!membership) return forbidden();

      // Load real tenant, project, and document.
      const document = await tx.documents.findScopedForUpdate({
        tenantId: membership.tenantId,
        projectId: command.projectSelector,
        documentId: command.documentSelector,
      });
      if (!document) return notFound();

      const acls = await tx.acl.findForActorAndDocument({
        tenantId: document.tenantId,
        documentId: document.id,
        userId: command.actor.id,
      });

      const decision = authorizeDocument({
        actor: command.actor,
        membership,
        document,
        acls,
        action: "document.update",
      });
      if (decision.effect !== "PERMIT") return forbidden();

      // Compare-and-swap avoids writing over stale revisions/states.
      const affected = await tx.documents.updateConditionally({
        tenantId: document.tenantId,
        projectId: document.projectId,
        id: document.id,
        expectedVersion: document.version,
        expectedStatus: "draft",
        expectedLegalHold: false,
        patch: command.patch,
      });
      if (affected !== 1) throw new Error("STALE_RESOURCE");

      await tx.audit.insert({
        actorId: command.actor.id,
        tenantId: document.tenantId,
        documentId: document.id,
        action: "document.update",
        changedFields: Object.keys(command.patch),
        outcome: "COMMITTED",
      });
      await tx.outbox.insert({
        type: "document.updated",
        tenantId: document.tenantId,
        documentId: document.id,
      });

      return ok({ id: document.id, version: document.version + 1 });
    });
  } catch (error) {
    await recordOperationalErrorSafely(error);
    return serviceUnavailable();
  }
}
```

This is **pseudocode**: authentication, repository, transaction, and HTTP result helpers must be implemented properly.

Core points:

1. **Identity** comes from authentication, not the request body.
2. **Membership** is authoritative data on the selected tenant.
3. **Resource** is loaded by real tenant/project, not just an ID.
4. **PDP** checks the action on the exact document with membership and ACLs.
5. **Conditional update** checks version/state and `affectedRows = 1`.
6. Mandatory audit/outbox run in the same transaction, rolling back if they fail.
7. If the service is invoked from another job, the use case still has a PEP; the controller is not the sole barrier.

**TOCTOU:** locking the document row does not automatically lock memberships/ACLs. If revoking permissions must take effect before commit, apply locking/versions/epochs/rechecks on the corresponding DB or authorization store. Never rely on a stale Permit across a revocation window disallowed by policy.

### 7.4. GET Controllers Must Still Use Field-Authorized DTOs

```ts
async function getDocumentController(req: HttpRequest) {
  const principal = await requireVerifiedPrincipal(req);
  if (!principal) return unauthorized();

  const result = await getDocumentUseCase({
    actor: principal,
    tenantSelector: req.params.tenantId,
    documentSelector: req.params.documentId,
  });
  // getDocumentUseCase must run a tenant-scoped query and
  // authorize(document.read) before building a field-authorized DTO.
  return result;
}
```

Never return the full ORM model and **only then** hide fields in the browser. The API response can contain sensitive content even if the UI does not render it.

## 8. Java Spring Security: Filters and Controller Annotations

Spring Boot/Spring Security is a common example of controller annotations. The examples below illustrate **boundaries of responsibility**, without prescribing a framework version or full required configuration.

### 8.1. Web Filter Chain and Method Security

An application may:

- Use a `SecurityFilterChain` to verify access tokens/sessions, declare truly public routes, and require authentication for the rest.
- Enable method security (for example `@EnableMethodSecurity` in supported configurations).
- Use `@PreAuthorize` for **coarse permissions** when appropriate, while still checking the real object inside the application service.
- For special routes, enforce dedicated policies for tenant, project, action, and state.

Minimal configuration example for a **resource server already configured with a trusted JWT verifier**:

```java
@Configuration
@EnableMethodSecurity
public class SecurityConfiguration {

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http)
            throws Exception {
        http.authorizeHttpRequests(auth -> auth
            .requestMatchers(HttpMethod.GET, "/health/live")
                .permitAll()
            .anyRequest().authenticated()
        );
        http.oauth2ResourceServer(oauth -> oauth.jwt(
            Customizer.withDefaults()
        ));
        return http.build();
    }
}
```

This is only a **partial configuration**: you must configure issuer/audience/JWT validation, role mapping, session/CSRF if using cookies, and check other middleware/routes. `.anyRequest().authenticated()` **does not mean all methods are authorized by object/action**.

**Do not arbitrarily disable CSRF** for cookie-session applications simply by copying a bearer-token REST API configuration.

### 8.2. Controller Forwarding Requests to Use Cases

```java
@RestController
@RequestMapping("/tenants/{tenantId}/documents")
public class DocumentController {

    private final DocumentApplicationService documents;

    public DocumentController(DocumentApplicationService documents) {
        this.documents = documents;
    }

    @GetMapping("/{documentId}")
    @PreAuthorize("isAuthenticated()")
    public DocumentView get(
            @AuthenticationPrincipal Jwt jwt,
            @PathVariable UUID tenantId,
            @PathVariable UUID documentId) {
        // jwt has been verified by SecurityFilterChain.
        // application service must still verify membership and
        // document.read permission on the real resource.
        return documents.getAuthorized(
            jwt.getSubject(), tenantId, documentId
        );
    }

    @PatchMapping("/{documentId}")
    @PreAuthorize("hasAuthority('SCOPE_document.update')")
    public DocumentView patch(
            @AuthenticationPrincipal Jwt jwt,
            @PathVariable UUID tenantId,
            @PathVariable UUID documentId,
            @Valid @RequestBody UpdateDocumentRequest body) {
        return documents.updateAuthorized(
            jwt.getSubject(), tenantId, documentId, body
        );
    }
}
```

The code above is an **illustrative pattern**, not a complete working Spring system. `@Valid` validates body format against defined constraints, **it does not replace object-level permissions**. `hasAuthority('SCOPE_document.update')` only gates a **coarse scope**; it does not know which tenant/project or state the document is in.

With JWTs, ensure `getSubject()` is an appropriately namespaced principal ID and the token has been verified for the right issuer/audience; never accept a `sub` from an untrusted issuer and match it to a colliding ID.

### 8.3. Service Checking Objects When Called from Multiple Entry Points

```java
@Service
public class DocumentApplicationService {

    private final DocumentRepository repo;
    private final MembershipRepository memberships;
    private final DocumentPolicy policy;
    private final AuditRepository audit;

    @Transactional
    public DocumentView updateAuthorized(
            String actorId, UUID selectedTenantId,
            UUID documentId, UpdateDocumentRequest body) {

        VerifiedMembership member =
            memberships.requireActive(actorId, selectedTenantId);

        Document doc = repo.findInTenantForUpdate(
            member.tenantId(), documentId
        ).orElseThrow(ResourceNotFoundException::new);

        DocumentDecision decision = policy.decide(
            member, "document.update", doc
        );
        if (!decision.permit()) {
            throw new AccessDeniedException("Not permitted");
        }

        if (!doc.isDraft() || doc.hasLegalHold()) {
            throw new AccessDeniedException("Not editable");
        }

        // Example: repository uses conditional version/state update,
        // modifying only allowed fields; result != 1 -> rollback/conflict.
        int changed = repo.updateDraftConditionally(
            member.tenantId(), doc.getId(), doc.getVersion(),
            body.title(), body.summary()
        );
        if (changed != 1) {
            throw new ConcurrentModificationException();
        }

        audit.insertCommittedDocumentUpdate(
            actorId, member.tenantId(), doc.getId()
        );
        return repo.findAuthorizedView(member, doc.getId());
    }
}
```

In a real implementation, avoid excessively long transactions causing failures, select consistent isolation/locking, and ensure audit/outbox commit atomically with the mutation; **never** swallow an exception and commit an invalid transaction. `findAuthorizedView` should project per field policy rather than returning an entity with sensitive data.

### Caveats with Spring Method Security

- `@EnableMethodSecurity` must actually be enabled and compatible with how annotations are declared.
- AOP/proxy annotations may not apply on internal `this.someProtectedMethod()` calls (self-invocation), depending on the method/proxy mode.
- Check final/private methods, proxying, and interface/inheritance annotations according to the mechanism in use.
- `@PostAuthorize` on a mutation cannot undo side effects already executed.
- `@PreAuthorize("hasRole('MANAGER')")` does not automatically check the document's tenant.
- A custom bean `@PreAuthorize("@documentAuth.canEdit(authentication, #documentId)")` can be used, but that bean must **look up the real resource**, tenant, permissions, and handle freshness; not just compare the URL-supplied `documentId`.
- If a code path calls a service from a scheduler, messaging, or internal test, never assume controller annotations ran.
- Unit tests directly instantiating a Java object (bypassing the Spring proxy) **do not prove security annotations are effective**. Integration tests running through the real security filter chain and proxies are required.

Do not rely merely on annotation names or claim "the framework handles authorization automatically"; verify the **exact request path and method execution** in the real configuration.

## 9. Bug: Evaluating Policy Before Required Data Exists

A controller often receives `documentId` earlier than it has `document`. If a guard checks:

```ts
if (user.role === "editor" && req.params.documentId) {
  return next();
}
```

this **is not object-level authorization**. It only verifies that the user has a role and the ID string is non-empty.

Three strategies worth considering:

1. **Coarse route check upfront, resource check in service:** simple and usually easiest for protecting use cases across multiple entry points.
2. **Controller/guard loads resource and decides:** valid if the data is complete, safe, and uses the same policy; the service still protects side effects or receives a tightly designed scope proof.
3. **Permission-scoped repository query:** directly returns rows the actor is permitted to operate on, provided all action, object, tenant, ABAC, and state conditions are accurately expressed; never treat `WHERE owner_id = ?` as the entire policy.

**Not every controller must query a resource twice.** What matters is identifying **where the real PEP lives**, avoiding conflicting duplicate checks, and ensuring the service cannot be bypassed to skip permissions.

### Avoiding N+1 and Excessive Latency

For a list of 100 documents, calling the PDP and database 100 times is not always practical. You can compute the permitted document set via JOINs/filters, batched policy evaluation, or properly scoped data loaders. However, **optimization must never trade off correctness**: filter the permitted set before pagination/counting, avoid aggregate leaks, and never extrapolate a Permit from the first item to the entire batch.

## 10. List, Search, and Pagination Controllers

```http
GET /tenants/A/documents?status=published&pageSize=25
```

A `list` controller needs to:

1. Verify tenant and `document.list` action.
2. Determine the **permitted object scope**, including tenant/project/owner/ACL and classification.
3. Pass the verified scope into the repository query.
4. Apply filters, sorting, cursors, and counts **over the permitted set**, not across the entire system.
5. Apply field projection when returning data.

SQL illustrating the project viewer role:

```sql
SELECT d.id, d.title, d.status
FROM documents AS d
JOIN project_memberships AS m
  ON m.tenant_id = d.tenant_id
 AND m.project_id = d.project_id
 AND m.user_id = :verifiedActorId
 AND m.active = TRUE
WHERE d.tenant_id = :verifiedTenantId
  AND d.deleted_at IS NULL
  AND m.role IN ('viewer', 'editor', 'manager')
ORDER BY d.id
LIMIT :validatedPageSize;
```

The query above illustrates a **project membership filter**. If the policy includes restricted documents, owner ACLs, or special Denies, they must be added **before** limiting results. `COUNT(*)`, facets, aggregates, autocomplete, and search snippets can also leak unauthorized resources.

### Cursors Are Not Proof of Permission

A previous page's cursor may contain a document ID to which the user has since lost access. The next page must use the current tenant and policy per contract. If a cursor holds sensitive metadata, sign/protect its contents and bind it to the right query scope, never returning unauthorized IDs via pagination tokens.

## 11. Controllers for Nested Resources

Route:

```http
GET /tenants/A/projects/P-10/documents/D-17/comments/C-9
```

must verify **comment C-9 actually belongs to D-17**, D-17 belongs to P-10/A, and the subject has permission to read the comment per policy.

```sql
SELECT c.id, c.body
FROM comments AS c
JOIN documents AS d
  ON d.tenant_id = c.tenant_id
 AND d.id = c.document_id
WHERE c.tenant_id = :verifiedTenantId
  AND d.project_id = :projectId
  AND d.id = :documentId
  AND c.id = :commentId
  AND c.deleted_at IS NULL
  AND d.deleted_at IS NULL;
```

Checking only `document.read(D-17)` and allowing every child comment/file underneath is a bug if the child policy differs from the parent's. Determine **permissions per child resource** and check fields/classifications when returning data.

### Preventing Parent Spoofing

An attacker takes comment C-9 of D-99 and calls `/documents/D-17/comments/C-9`. If the controller only checks permission on D-17 and the repository looks up C-9 by ID alone, the attacker can read an unauthorized comment. A query joining the real parent plus child policy checks prevents this.

## 12. Create Controllers: Check Permission on the Parent Before the Child Exists

For:

```http
POST /tenants/A/projects/P-10/documents
Content-Type: application/json

{ "title": "New Draft", "ownerUserId": "admin", "tenantId": "B" }
```

the document does not exist yet. The "object-level check" applies to the **parent project and create permission**:

- User is active in the project's tenant.
- Has `document.create` in project P-10.
- The real project belongs to the verified tenant and currently allows creation.
- Accept only user-editable fields; `tenantId`, `projectId`, `createdBy`, and `ownerId` are computed by the server.
- Create the document and owner relation in a single transaction if business rules require it.
- Record audit and return a safe DTO after commit.

Never grant create permission just because the user has `document.read` on another document.

## 13. Approve, Transfer, Share, and Delete Controllers: Separate Actions

A controller using PATCH to support all state changes easily introduces privilege escalation:

```http
PATCH /documents/D-17

{ "status": "approved", "ownerId": "attacker", "public": true }
```

If `document.update` is used for these fields, an editor could bypass maker-checker, transfer ownership, or enable public sharing.

Define explicit actions:

| Action | Typical special conditions |
| --- | --- |
| `document.approve` | Approver role, SoD, maker differs from checker, immutable revision/snapshot |
| `document.transfer_owner` | Current owner/admin scope, valid target, approval, audit |
| `document.share` | Share permission, recipient, permission attenuation, expiry, classification |
| `document.delete` | Delete permission, legal hold, retention, state, child impact |
| `document.export` | Purpose, MFA, field policy, job/file scope |
| `document.update` | Only allowed fields and editable state |

**Do not turn system metadata into free-form input.** Controllers should use per-action DTOs and avoid direct entity binding.

## 14. Controllers Returning Data: Read Permission and Field Permission

A user with `document.read` might not be allowed to view `salaryReport`, `bankAccount`, or `internalReviewerNotes`.

```ts
// UNSAFE: returning raw entity with sensitive fields.
return res.json(document);

// Better: service constructs a DTO matching field-level policy.
return res.json(await buildAuthorizedDocumentView({
  actor: verifiedActor,
  document,
  allowedFields: decision.allowedFields,
}));
```

If the policy returns `mask`, `omit`, or `watermark` obligations, the controller/service must apply them **before sending the response**. Never emit the raw entity and mask it in frontend JavaScript. For streaming/downloads, verify before writing the first byte; never wait until the response completes to authorize.

### Response Caching and SSR

A document response for an owner can contain more data than one for a viewer. Server/CDN caches must differentiate by tenant and user/permission/field projection, or avoid caching sensitive content in shared areas. Server-rendered HTML pages must also never include unauthorized fields hidden via CSS.

## 15. Batch Controllers: One Request Containing Multiple Objects

```http
POST /tenants/A/documents/bulk-delete

{ "documentIds": ["D-17", "D-18", "D-99"] }
```

A controller checking permission on D-17 and calling `deleteMany(ids)` is unsafe. For batches:

- Validate and cap the list size.
- Verify every ID belongs to the right tenant; guard against duplicate IDs or shadowed IDs.
- Evaluate `document.delete` for **every individual document**.
- Check current version state/legal hold/ACLs.
- Define **all-or-nothing** vs. **partial success**, without leaking unauthorized objects.
- Under all-or-nothing, a single Deny must roll back the entire batch.
- Write audit/outbox records per resource or batch with only permitted details.

Pseudocode:

```ts
async function bulkDeleteUseCase(cmd: BulkDeleteCommand) {
  return db.transaction(async (tx) => {
    const member = await tx.memberships.requireActive(
      cmd.actor.id, cmd.tenantSelector,
    );
    const ids = validateAndDeduplicateIds(cmd.documentIds);
    if (ids.length === 0 || ids.length > 100) return badRequest();

    const docs = await tx.documents.lockManyInStableOrder({
      tenantId: member.tenantId,
      ids,
    });
    if (docs.length !== ids.length) return notFound();

    for (const doc of docs) {
      const acls = await tx.acl.findForActorAndDocument({
        tenantId: doc.tenantId,
        documentId: doc.id,
        actorId: cmd.actor.id,
      });
      const d = authorizeDocument({
        actor: cmd.actor,
        membership: member,
        document: doc,
        acls,
        action: "document.delete",
      });
      if (d.effect !== "PERMIT") return forbidden();
    }

    const deleted = await tx.documents.deleteConditionally(docs);
    if (deleted !== docs.length) throw new Error("BATCH_CONFLICT");
    await tx.audit.insertBulkDeleteCommitted(cmd.actor.id, docs);
    return ok({ deleted: docs.length });
  });
}
```

**This is pseudocode.** Use real transactions, conditional deletes by tenant/version/state, DB exception handling, and commit/audit logic. Asynchronous workers must apply authorization at execution time per contract, never trusting an `alreadyAuthorized=true` flag in a queue.

## 16. The Controller Cannot Be the Application's Only Control Point

```mermaid
sequenceDiagram
    actor U as User
    participant GW as Gateway / AuthN
    participant CT as Controller
    participant SV as Application service / PEP
    participant PDP as Policy
    participant DB as DB / ACL
    U->>GW: PATCH document D-17
    GW->>CT: authenticated principal, request
    CT->>CT: Validate route/body, select document.update
    CT->>SV: updateDocument(actor, selectors, patch)
    SV->>DB: Read membership, document, ACL in scope
    DB-->>SV: Real facts
    SV->>PDP: subject + document.update + D-17 + context
    alt DENY / missing facts
        PDP-->>SV: No Permit
        SV-->>CT: Do not write data
        CT-->>U: 403/404/503 per contract
    else PERMIT
        PDP-->>SV: PERMIT
        SV->>DB: UPDATE with tenant/version/state
        DB-->>SV: Commit and audit succeeded
        SV-->>CT: Safe DTO
        CT-->>U: 200 response
    end
```

For services invoked via jobs, RPC, or GraphQL, the same `updateDocumentUseCase` method must enforce object-level permissions. If an internal service holds broad database privileges, **do not confuse the service account with end-user permissions**. When acting on a user's behalf, require an authoritative delegated context/actor and audit both the direct actor and the represented user.

### Avoiding Confused Deputy Bugs

An internal controller with access across all tenants can become a "confused deputy" if it takes `userId`/`tenantId` from a client and queries using its service credential. Verify caller, actor, tenant, and delegation at each trust boundary; never rely on an unsigned `X-User-Id` or self-declared `onBehalfOf` to open permissions.

## 17. GraphQL, WebSockets, Server Actions, and BFFs

**Web authorization** is not just REST controllers.

### GraphQL Resolvers

A `POST /graphql` can run multiple resolvers:

```graphql
query {
  first: document(id: "D-17") { id title }
  second: document(id: "D-99") { id title }
}
```

Even if the shared endpoint is authenticated, every resolver/field must enforce permissions on the **specific document**. A generic guard on `POST /graphql` does not distinguish reads from ownership-transfer mutations.

### WebSockets

A valid handshake does not grant permanent permission across all channels. Each `subscribeDocument(D-99)` and `approveDocument(D-17)` message needs action and object checks. If a user leaves a tenant mid-connection, a reauthorization/stream-termination policy is required.

### Server Actions / BFFs

A server-side rendered app or Backend-for-Frontend may expose server actions behind buttons. Hiding buttons in the UI is a convenience, yet **the server action remains a callable endpoint** requiring authentication and authorization. A BFF calling downstream services must not use its service identity to bypass user permissions.

### Workers and Queue Consumers

Background jobs may receive payloads from a controller that already checked permissions. By the time the worker runs, grants/tenants/roles may have changed. Use **use-time authorization** or a delegated task capability designed with scope, action, expiry, revocation, and audit. A queue payload is not itself proof of authorization.

## 18. Check Order and Failing Closed

A secure controller must never trigger side effects before knowing the decision:

```text
verify identity
  -> parse and normalize route
  -> validate input
  -> verify tenant membership
  -> load real target
  -> evaluate action/object/context
  -> enforce obligations
  -> conditional commit or authorized projection
  -> respond
```

Never do:

```ts
// WRONG: write first, check later.
await db.document.update({ where: { id }, data: req.body });
if (!await canEdit(user, id)) return forbidden();
```

And never do:

```ts
// WRONG: policy exception turned into permission.
try {
  return await policy.check(subject, action, resource);
} catch {
  return { effect: "PERMIT" };
}
```

When membership, ACL, resource, or policy service fails, **do not execute**. You may distinguish `DENY` from `INDETERMINATE`/`STEP_UP_REQUIRED` at the result layer to return appropriate HTTP codes, but never let anything other than a valid Permit cause side effects.

### HTTP Error Semantics

| Scenario | Typical code | Security behavior |
| --- | --- | --- |
| Unauthenticated / bad token | 401 | Do not invoke use cases with side effects |
| Authenticated but lacking permission | 403 | Return no data / do not write |
| Resource non-existent or hidden | 404 | Do not leak existence outside permission |
| Revision/state/version conflict | 409 | Roll back; recheck on retry |
| Policy service/DB unable to evaluate | 503 or matching operational error | Fail closed |
| Malformed request | 400 | Never parse body into trusted policy/roles |

**Status codes do not replace DB/outbox verification.** Denial tests must confirm the resource was untouched, no file was issued, and no success audit was recorded.

## 19. Common Mistakes in Controller Authorization

| Anti-pattern | Consequence | Fix |
| --- | --- | --- |
| `if (req.user) next()` for every action | Authentication confused with authorization | Dedicated role/action/resource policies |
| `hasRole("EDITOR")` without checking document | Project A editor modifies project B | Tenant/project/object checks |
| Controller trusts `ownerId` from body | User claims ownership | Server loads real owner/ACL |
| Trusting URL `tenantId` without membership check | Cross-tenant access | Trusted tenant context |
| `@PreAuthorize` with role only | BOLA/IDOR remains | Service-level resource PDP |
| `@PostAuthorize` after UPDATE | Side effect occurs before Deny | Pre-check + conditional transaction |
| Method annotations disabled / proxy not running | Rule exists in code with zero effect | Integration tests through framework |
| Self-invocation bypasses method proxy | Internal call skips annotation | Enforcement inside service/use case |
| Generic PATCH accepts raw entity | Mass assignment, owner transfer, unauthorized approval | Action-specific DTO + field allowlist |
| Controller reads child by ID only | Skips parent-child validation | Scoped join + child policy |
| Single PERMIT for entire batch | Modifies/deletes unauthorized objects | Check every item |
| GET has authz, list/search lack it | Leaks metadata/counts | Authorized query set |
| Controller protects only REST | GraphQL/worker calls service directly | PEP in use case |
| Caching manager's response for viewer | Leaks restricted fields | Projection and cache isolation |
| Checking permissions in frontend | Other HTTP clients bypass | Server PEP |
| ACL revoked between check and commit | TOCTOU | Transaction/epoch/version |
| Service role bypasses all policies | Confused deputy | Service identity + end-user/delegation scope |
| Policy timeout defaults to Allow | Fail-open | Default deny / fail closed |
| Returning raw ORM entity after Permit | Field-level data leak | Authorized DTO |
| Audit logs PERMIT as "committed" | Inaccurate trail | Separate decision and outcome |

## 20. Auditing and Policy Versioning from Controller to Service

A decision event:

```json
{
  "eventType": "OBJECT_AUTHORIZATION_DECIDED",
  "actorId": "user-lan",
  "selectedTenantId": "tenant-A",
  "verifiedTenantId": "tenant-A",
  "action": "document.update",
  "resourceType": "document",
  "resourceId": "D-17",
  "decision": "DENY",
  "reasonCode": "PROJECT_SCOPE_DENIED",
  "policyVersion": "web-controller-policy-v6",
  "requestId": "req-2842"
}
```

**Selected tenant** is requested by the client; **verified tenant** is recorded only once membership is verified. Similarly, resource scope is recorded as verified only when sourced authoritatively.

When a decision is Permit but the transaction rolls back, audit must not mark it "DOCUMENT_UPDATED." Record `AUTHORIZATION_PERMITTED` and `DOCUMENT_UPDATE_FAILED` events separately. For committed mutations, audit/outbox must stay consistent with the data change.

Useful audit fields:

- Real actor, and service/delegated actor when present.
- Canonical action, verified resource/tenant/project.
- Policy version, decision, reason code, request/correlation ID.
- Key decision attributes without leaking secrets.
- Execution outcome: committed, rolled back, denied, timed out.
- Obligations: masking, approval, MFA, watermark, audit.

Never log raw JWTs, session cookies, secrets, entire sensitive documents, PII-laden bodies, or data from other tenants. **Audit APIs also require authorization**; someone permitted to update a document is not automatically permitted to read all security logs.

## 21. Controller Authorization Test Matrix

Fixtures use **two tenants, multiple projects, roles, and colliding IDs**:

```text
Tenant A:
  Lan: active editor P-10, clearance internal
  Mai: active manager P-10, clearance restricted
  Bình: active viewer P-20, clearance internal
  An: active viewer P-10, clearance internal
  D-17: A/P-10, owner Lan, draft, internal, version 8
  D-18: A/P-10, owner Mai, published, internal
  D-19: A/P-20, owner Bình, draft, internal
  D-20: A/P-10, owner Mai, locked, restricted, legalHold=true

Tenant B:
  Hà: active manager P-10
  D-17: B/P-10, draft, internal (same display ID)

Nested:
  C-9: comment of D-19/A
  C-1: comment of D-17/A
```

| # | Request or scenario | Expected outcome |
| --- | --- | --- |
| 1 | Lan GET D-17/A | PERMIT if read access satisfied |
| 2 | Lan PATCH title D-17/A | PERMIT if state and body valid |
| 3 | Lan PATCH D-19/A belonging to P-20 | DENY |
| 4 | Lan GET D-17/B using tenant A | Queries A only, never exposes B |
| 5 | Lan changes URL to tenant B | DENY if no membership in B |
| 6 | Bình GET D-19/A in own project | PERMIT per role/scope |
| 7 | Bình PATCH D-19/A when only viewer | DENY |
| 8 | An GET D-18/A (project viewer) | PERMIT per read policy if clearance suffices |
| 9 | An PATCH D-18/A | DENY |
| 10 | Lan GET restricted D-20, internal clearance | DENY |
| 11 | Mai GET restricted D-20, restricted clearance | May PERMIT read if policy allows |
| 12 | Mai PATCH locked/legal-hold D-20 | DENY |
| 13 | Mai DELETE legal-hold D-20 | DENY |
| 14 | Client adds `ownerId=Lan` in PATCH D-18 | Rejected / owner unchanged |
| 15 | Client sets `tenantId=B` in JSON | Rejected / tenant B untouched |
| 16 | Client sets `status=approved` in PATCH | Workflow not bypassed |
| 17 | Valid token but membership became inactive | DENY per revocation contract |
| 18 | `@PreAuthorize` exists but method security disabled | Integration test catches bypass |
| 19 | Internal method call skips proxy annotation | Service PEP still blocks |
| 20 | `@PostAuthorize` runs after mutation | Must not serve as sole barrier |
| 21 | New route lacks action policy | Default deny or mandatory policy per contract |
| 22 | User GETs unauthorized document via unguessable UUID | DENY; UUID is not permission |
| 23 | Gateway Permits report route, service Denies document | No data returned |
| 24 | Forged `X-User-Id=admin` header | Does not alter authenticated principal |
| 25 | Body contains `role=manager` | Does not elevate privileges |
| 26 | CSRF attack on cookie-authenticated mutation | Blocked by CSRF controls per config |
| 27 | CORS allows an origin, user lacks permission | Still DENIED on server |
| 28 | List documents for Lan | Excludes D-19/P-20 |
| 29 | Tenant COUNT/aggregate for Lan | Does not count out-of-scope data |
| 30 | Search snippet from restricted D-20 | No unauthorized fields leaked |
| 31 | Sort/filter by restricted field | Does not infer sensitive data |
| 32 | Nested URL D-17/C-9 where C-9 belongs to D-19 | DENY/404 |
| 33 | Create document under P-20 when actor has only P-10 | DENY |
| 34 | Create document with `ownerId=admin` | Cannot set owner to admin arbitrarily |
| 35 | PATCH has field outside allowlist | 400 / no mutation |
| 36 | PATCH body empty or wrong type | 400 / no mutation |
| 37 | Delete published document solely via manager role | DENY per lifecycle policy |
| 38 | Share document to user of another tenant without cross-tenant policy | DENY |
| 39 | Owner of D-17 tries to self-approve own request | SoD Deny per policy |
| 40 | Transfer owner via generic PATCH | Does not bypass transfer action |
| 41 | Bulk-delete containing D-17 and out-of-project D-19 | D-19 not deleted; all-or-nothing deletes none |
| 42 | Two concurrent PATCHes with same version | One commits, one conflicts per contract |
| 43 | Membership revoked between check and commit | Does not commit violating consistency rules |
| 44 | Document moved to another project between check and commit | Scoped conditional write/transaction blocks |
| 45 | Mandatory audit insert fails | Mutation rolls back |
| 46 | PDP timeout/INDETERMINATE | Fail closed, resource unchanged |
| 47 | Service exception dumps raw document | No leak via response/logs |
| 48 | GraphQL resolver calls unauthorized document | DENY by object, independent of REST annotations |
| 49 | WebSocket subscription to unauthorized D-19 | No data pushed |
| 50 | Worker uses `alreadyAuthorized=true` after revocation | Does not bypass use-time policy |
| 51 | BFF/server action called directly outside UI | Still checks authorization |
| 52 | Internal service invokes use case bypassing controller | Service PEP blocks when lacking permission |
| 53 | Cached manager DTO returned to viewer | No restricted fields leaked |
| 54 | API fetches signed URL for file not belonging to document | No unauthorized data issued |
| 55 | Tenant B pagination cursor used on A | Does not retrieve B rows |
| 56 | Retry with old decision after conflict | Re-evaluates permission |
| 57 | User has read permission but not export permission | Export denied |
| 58 | Attachment with same ID but different parent/tenant | Verifies real child and parent |
| 59 | Tenant B audit viewer reads tenant A logs | DENY per audit scope |
| 60 | Response tells Lan `D-19 exists in P-20` | No out-of-scope metadata leaked |

### Test Pseudocode

```ts
test("controller must not edit document outside project", async () => {
  const before = await documents.snapshot("A", "D-19");
  const res = await api.patch(
    "/tenants/A/projects/P-20/documents/D-19",
  ).asUser("lan-editor-p10").withBody({ title: "Attack" });

  expect(res.status).not.toBe(200);
  expect(await documents.snapshot("A", "D-19")).toEqual(before);
});

test("PATCH cannot change owner even as editor", async () => {
  const before = await documents.ownerOf("A", "D-17");
  const res = await api.patch(
    "/tenants/A/projects/P-10/documents/D-17",
  ).asUser("lan-editor-p10").withBody({
    title: "New Version",
    ownerUserId: "user-mai",
  });

  expect(res.status).not.toBe(200);
  expect(await documents.ownerOf("A", "D-17")).toBe(before);
});

test("annotation does not replace service PEP", async () => {
  // Test calls use case directly, bypassing REST controller.
  const res = await applicationService.updateDocumentUseCase({
    actor: authenticatedActor("user-binh"),
    tenantSelector: "A",
    projectSelector: "P-10",
    documentSelector: "D-17",
    patch: { title: "Invalid" },
  });
  expect(res.status).not.toBe(200);
});

test("PDP failure never allows mutation", async () => {
  policyService.failNextDecisionWithTimeout();
  const before = await documents.snapshot("A", "D-17");

  const res = await api.patch(
    "/tenants/A/projects/P-10/documents/D-17",
  ).asUser("lan-editor-p10").withBody({ title: "Do Not Commit" });

  expect(res.status).not.toBe(200);
  expect(await documents.snapshot("A", "D-17")).toEqual(before);
  expect(await outbox.count("document.updated", "D-17")).toBe(0);
});

test("nested URL with spoofed parent cannot read comment", async () => {
  const res = await api.get(
    "/tenants/A/projects/P-10/documents/D-17/comments/C-9",
  ).asUser("lan-editor-p10");

  expect(res.status).not.toBe(200);
  expect(res.body).not.toContain("C-9-secret");
});

test("method security truly runs through Spring proxy", async () => {
  // Integration test description: starts Spring context,
  // security filter chain, and calls via HTTP/proxy, not new Controller().
  const res = await springHttpAs("viewer")
    .patch("/tenants/A/documents/D-17")
    .withBody({ title: "Not Allowed" });
  expect(res.status).not.toBe(200);
});
```

This is **pseudocode**: helpers/fixtures and framework APIs must be implemented. For negative tests, verify **no DB mutation, success outbox event, export file, or unauthorized response data**, not merely the HTTP status.

## 22. Case Study Exercise: Enterprise Invoice Controller

A web application manages invoices:

```text
Tenant -> Department -> Invoice -> LineItem
```

Rules:

- `invoice.read`: active member permitted to view invoices in an assigned Department.
- `invoice.update`: editor updates allowed fields when the invoice is in `draft`.
- `invoice.approve`: approver in the right tenant/department/limit, **cannot self-approve invoices they created**.
- `invoice.export`: separate action requiring export permission, purpose, and MFA per policy.
- `invoice.transfer_owner`: separate action with valid target and approval.
- Create checks parent Department; nested lines must verify parent–child relation.
- List/search/count/batch, GraphQL, and workers must also enforce object-level policy.
- When PDP, membership, or DB cannot evaluate: fail closed.

Fixtures:

| Actor / resource | Status |
| --- | --- |
| An | Editor in tenant A/Department D-1 |
| Bình | Approver in tenant A/D-1 |
| Chi | Viewer in tenant A/D-2 |
| Dũng | Approver in tenant B/D-1 |
| I-10 | Invoice A/D-1, draft, maker An |
| I-20 | Invoice A/D-2, submitted, maker Chi |
| I-30 | Invoice B/D-1, draft |
| L-10 | Line belonging to I-10/A |
| L-30 | Line belonging to I-30/B |

### Task 1. Identify Enforcement Points

| Request | What controller / service must do |
| --- | --- |
| An GET I-10/A | Authenticate An, tenant A, load I-10, decide `invoice.read` |
| An PATCH title I-10/A | Validate field, `invoice.update`, draft state, conditional commit |
| An PATCH `departmentId=D-2` | Reject; moving must be a different action |
| An GET I-20/A | DENY as outside Department D-1 unless another grant exists |
| An GET I-30/B | DENY cross-tenant |
| An GET `I-10/lines/L-30` | DENY/404 as line belongs to different invoice/tenant |
| Bình approve I-10/A | Check role, SoD, limit, status/revision |
| An self-approve I-10/A | DENY when maker and checker are identical |
| Chi export I-20 with only viewer | DENY `invoice.export` |
| Dũng uses B role to approve A | DENY tenant |
| Worker exports after user revoked | Recheck per contract, do not trust job flag |

### Task 2. Find Bugs in the Controller

```ts
// INTENTIONALLY FLAWED SNIPPET:
app.patch("/invoices/:id", async (req, res) => {
  if (!req.user) return res.status(401).end();
  if (req.user.role !== "editor") return res.status(403).end();

  const invoice = await db.invoice.findById(req.params.id);
  await db.invoice.update(req.params.id, req.body);
  return res.json(invoice);
});
```

Bugs to identify:

1. Neither tenant, Department, nor permission on the **specific invoice** is verified.
2. `findById` lacks tenant scoping.
3. Checks only the editor role, without an action-specific object policy.
4. PATCHing raw body causes overposting/mass assignment.
5. Does not check draft state, legal hold, or revision.
6. Lacks transaction/conditional update and TOCTOU handling.
7. Returning the raw entity may leak confidential fields.
8. Missing audit/commit consistency.
9. DB/policy errors may not fail closed.
10. GraphQL/worker paths calling the service directly can bypass the controller.

### Task 3. Write a Scoped SQL Query

For an authenticated actor, write a query reading lines of an invoice belonging to a Department with active membership:

```text
:verifiedTenantId, :verifiedActorId, :invoiceId
```

Example:

```sql
SELECT li.id, li.description, li.amount_minor
FROM invoice_lines AS li
JOIN invoices AS i
  ON i.tenant_id = li.tenant_id
 AND i.id = li.invoice_id
JOIN department_memberships AS m
  ON m.tenant_id = i.tenant_id
 AND m.department_id = i.department_id
 AND m.user_id = :verifiedActorId
 AND m.active = TRUE
WHERE i.tenant_id = :verifiedTenantId
  AND i.id = :invoiceId
  AND i.deleted_at IS NULL;
```

This query only verifies tenant/parent/membership; **it does not automatically enforce all roles, classifications, object ACLs, or field policies**. The controller/service must ensure a complete `invoiceLine.read` decision before returning line items.

### Task 4. Design Integration Tests

Write tests proving:

1. The same user can edit I-10/A but cannot edit I-20/A outside their Department.
2. A user with only a tenant A token cannot read I-30/B.
3. Changing `ownerId` or `approvedBy` via PATCH does not escalate privileges.
4. A comment/line ID paired with the wrong parent is blocked.
5. Spring method annotations do not run when method security is disabled—the integration test must catch this.
6. The backend use case still denies when invoked without going through the REST controller.
7. If the audit insert fails, the mutation rolls back.
8. PDP timeout/unknown action does not produce Permit.
9. A GET list or GraphQL alias returns no unauthorized records.
10. Permissions revoked between check and commit do not cause an out-of-policy update.

## 23. Checklist for Reviewing a New Controller

- [ ] Requests always pass through authentication with proper token/session configuration.
- [ ] Controller/route has an **explicit canonical action**, never taken from the client.
- [ ] Tenant selector is verified against active membership.
- [ ] Real resource data is loaded via scoped queries and verified parent relations.
- [ ] Policy checks the **action on the specific object**, not just role or login.
- [ ] ABAC, classification, owner/ACL, status, and SoD are evaluated when required.
- [ ] Request DTO contains only allowed fields, preventing mass assignment.
- [ ] Post-authorization is never used as the sole protection for mutations/streaming.
- [ ] Framework annotations/guards are actually enabled, applied, and tested through proxies/filters.
- [ ] Service/use case has a PEP if callable from other entry points.
- [ ] GET/list/count/search and response fields enforce the proper scope.
- [ ] Nested resources verify the real parent-child relation.
- [ ] Create verifies parent, never trusting owner/tenant from the client.
- [ ] Share/approve/transfer/delete/export use dedicated actions.
- [ ] Batch checks **every individual item**, handling all-or-nothing or partial semantics explicitly.
- [ ] Transactions and version/state/ACL freshness prevent TOCTOU.
- [ ] Caches, GraphQL, BFF, WebSockets, workers, and files cannot bypass permissions.
- [ ] On policy errors/missing facts, no resource is returned or committed.
- [ ] Audit separates decisions from transaction outcomes and never logs secrets.
- [ ] Negative and integration tests cover two tenants, multiple projects, roles, and colliding IDs.

## Key Takeaways

**Controller authorization** is access control at the Web Controller/route handler boundary, binding the **authenticated subject** to the **real action**, object, and server-verified context. Hiding buttons in the UI, holding a role, or relying solely on authentication annotations **is not enough**. Combine **controller guards/middleware** with **PDP/PEP on the real resource in the application service**, tenant-scoped queries, RBAC/ABAC/ACL, field allowlists, workflow/state, transactions/versions, and auditing. Protect REST, GraphQL, BFF, WebSockets, batches, and workers; test for **BOLA/IDOR, mass assignment, annotation bypasses, revoked permissions, and policy errors**. If a valid Permit cannot be proven, **deny by default / fail closed** and prevent any unauthorized data or side effects from leaving the server.
