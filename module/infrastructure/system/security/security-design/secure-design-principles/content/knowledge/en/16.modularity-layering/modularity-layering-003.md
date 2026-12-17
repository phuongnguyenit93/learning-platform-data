# Responsibility Boundaries Between Layers

Suppose a document management platform has a **share document with colleagues** feature. The UI displays the *Share* button only to the owner. The API Gateway validates the access token. The application service writes the share permission to the database, and then a worker emails the recipient.

A developer adds an internal endpoint for bulk processing and calls the permission-writing repository directly without going through the application service. Another worker reuses that repository. Meanwhile, file attachments have object storage URLs accessible directly without going through the API. The system has all "the layers" on its diagram, yet **there is no longer a single consistent enforcement point** preventing unauthorized users from sharing or downloading documents.

This problem stems from **unclear responsibility boundaries between layers**: which layer authenticates identity, which decides permissions, which preserves business invariants, which scopes data, and which ensures other execution paths cannot bypass mandatory controls?

In the **Modularity and layering** chapter, delineating responsibilities keeps components **small, clearly contracted, and independently testable**, while still working together to form a multi-layered security design. This is part of *Secure Design Principles*: applying **least privilege, secure defaults, defense in depth, fail-secure error handling**, identifying **trust boundaries**, reducing **attack surface**, and evaluating architecture prior to deployment.

> **Guiding principle:** each layer carries protective responsibilities matching the information and authority it holds; **no layer may use another layer's existence as a default excuse to skip mandatory checks**.

## 1. Layer, Module, and Trust Boundary Are Three Different Concepts

### 1.1. Layer: Grouping Responsibilities by Role

A **layer** is a way of organizing system parts by responsibility, such as:

- Presentation/API: receiving and presenting requests/responses.
- Application/use case: orchestrating a business task and checking permissions for that task.
- Domain: protecting core business rules and invariants.
- Data access/persistence: storing and querying data with scoping and storage constraints.
- Infrastructure/integration: managing networks, brokers, secrets, databases, providers, and integration gateways.

Distributed systems also include edge, identity providers, workers, data platforms, and control planes. **There is no single canonical list of layers**; what matters is that the organization defines contracts and holds ownership for each decision.

### 1.2. Module: Unit of Encapsulation and Change

A **module** groups related functionality behind a clear API/contract and may be deployed in one process or multiple processes.

For instance, `DocumentSharing` is a business module that may contain `ShareDocumentUseCase`, `SharingPolicy`, domain entities, and storage interfaces. It does not necessarily require a dedicated microservice.

A good module has boundaries clear enough to:

- Limit external components from depending on internal details.
- Test the module's behavior and security conditions.
- Swap implementations without breaking the contract.
- Distinguish who may **invoke** a capability from who may **modify** that capability's internal state.

### 1.3. Trust Boundary: Where Trust Level Changes

A **trust boundary** is where data, identity, or commands cross from one trust context into another and must be re-verified as required.

Examples:

- Browser → public API.
- Gateway → internal service.
- Service → message queue → worker.
- Application workload → database or secret manager.
- Development CI → production deployment pipeline.

**A logical layer does not automatically create a trust boundary.** Two classes in the same process may both run under a single full-privilege DB credential. Conversely, two workloads in the same application layer belonging to different tenants or environments may need separate IAM, network, and data boundaries.

| Property | Layer | Module | Trust boundary |
| --- | --- | --- | --- |
| Primary purpose | Separate technical responsibilities | Encapsulate capability and contract | Distinguish where information/authority must be verified |
| Example | Application, domain, persistence | DocumentSharing | Untrusted client → backend |
| Always separate processes? | No | No | No, but must have appropriate enforcement |
| Automatically creates security boundary? | No | No | Only when backed by real enforcement mechanisms |
| Review question | Which layer does this belong to? | Who owns changes/state? | Who can bypass controls and using which privileges? |

## 2. Why Do Clear Responsibility Boundaries Help Security?

Clear boundaries do more than keep code "clean"—they reduce the following classes of flaws.

### 2.1. Avoiding Vulnerabilities from Ambiguous Ownership

If the gateway assumes the service checked permissions, and the service assumes the gateway did enough, the result can be **neither checks resource-level permissions**. Conversely, if three places maintain unmanaged, differing rules, teams easily introduce exception branches and inconsistent behavior.

The fix is stating explicitly **who owns the primary responsibility, who enforces, and who acts as a complementary layer**, rather than relying on a vague "there is security middleware."

### 2.2. Reducing Bypass Paths During Architectural Changes

When a module has an explicit use-case API, an HTTP controller, worker, or CLI can **call the same protective contract**. If a repository directly exposes `setOwner`, `addAdmin`, or `deleteAll` to every internal caller, new paths can bypass policy.

### 2.3. Limiting Scope When One Layer Is Compromised

If a service holds only the database permissions it needs, compromising that service does not automatically grant permission to edit IAM configurations or read another service's data. This is the synergy of **modularity, least privilege, and compartmentalization**.

### 2.4. Clarifying and Testing Security Assumptions

A module can publish a contract:

> `shareDocument(actor, documentId, recipientId)` creates a grant only when actor has permission to share document, recipient is valid, and document is not restricted from sharing.

This contract can be tested from multiple entry channels without depending on whether the controller hides a UI button.

## 3. Per-Layer Security Responsibility Map

The table below is a **reference model**, not a rigid mandate that every product must have this exact number of layers.

| Layer / component | Primary security responsibility | Should not assume it solved alone |
| --- | --- | --- |
| **UI / client** | Present permissions for UX, form validation, avoid unnecessary data exposure, client-side session hygiene | Client-side checks are **not** trustworthy authorization |
| **Edge / Gateway** | TLS, traffic limits, size limits, routing, optional preliminary token verification | Does not know per-object permissions and business states |
| **Identity / Authn** | Verify principal, issuer/audience/expiry, session/credential lifecycle | Valid principal is not permitted every action |
| **Application / Use case** | Orchestrate request, apply policy for **actor + action + resource + context**, restrict tasks created | Does not replace all domain invariants, DB permissions, or checks on other paths |
| **Domain** | Business invariants, valid state transitions, business scope/content rules | Does not know tokens, IPs, HTTP headers, or trust sources unless passed via proper contract |
| **Persistence / Data** | Query scoping, transactions, constraints, DB roles, RLS where appropriate | Does not infer all user policies from a single SQL query |
| **Infrastructure / Integration** | Workload identity, TLS/mTLS channels, broker ACLs, IAM, secrets, storage, providers | Internal connectivity or valid message does not prove business authorization |
| **Worker / Async entrypoint** | Verify job type, origin, scope, permission at execution time; handle replay | Do not trust merely because request once passed through the API |
| **Observability / Audit** | Record decisions, changes, errors; avoid leaking secrets; detect drift | Logs do not block unauthorized actions before they happen |
| **Control plane / CI/CD** | Permissions to alter deployments, roles, policies, and secrets; protect release path | Runtime layers cannot protect if low-privilege actors can edit security policies |

A sensitive operation typically passes through **multiple enforcement points with different roles**. This is not wasteful duplication if each layer blocks an attack path the others cannot see.

## 4. End-to-End Example: Sharing a Document in Multi-Tenant SaaS

Suppose a system has:

- Tenant A, Tenant B.
- Document `D1` belonging to Tenant A, owned by User A.
- User B is a colleague in Tenant A.
- User C belongs to Tenant B.
- Rule: only someone with `document.share` permission on `D1` may create a grant; documents classified `RESTRICTED` cannot be shared via this feature; grants bind the exact recipient, action, document, and expiration when required by policy.

The feature has these processing paths:

1. User clicks *Share* in the UI.
2. API receives `POST /documents/:id/shares`.
3. Backend verifies identity and evaluates permission on `D1`.
4. Domain confirms state and classification permit grant creation.
5. Database writes grant and audit within a transaction.
6. Worker sends notification from the committed event.
7. Recipient downloads document via API or intentionally issued capability link.

### Layer and Access Path Diagram

```mermaid
flowchart TD
    UI[UI / Client] --> GW[Edge / Gateway]
    GW --> API[API Controller]
    API --> UC[Application: ShareDocumentUseCase]
    UC --> PDP[Policy: actor + action + document]
    UC --> DOM[Domain: canShare / grant invariants]
    UC --> REPO[Repository interface]
    REPO --> DB[(DB: constraints / tenant scope)]
    UC --> OUT[(Transactional outbox)]
    OUT --> Q[Broker]
    Q --> W[Notification worker]
    W --> N[Email provider]
    UI --> DL[Download API]
    DL --> DP[Authorization for document.read]
    DP --> ST[(Private object storage)]
```

There is no direct arrow from UI to database. However, **omitting an arrow on a diagram is not enough**: check IAM, direct storage paths, CLI, workers, GraphQL, caches, and other services that could write grants.

## 5. Presentation Layer: Helpful UX, Never the Permission Decider

The UI can hide the *Share* button for unauthorized users, show why an operation is locked, check expiration, or validate inputs to help users avoid mistakes.

**The UI is never the final permission decider** because:

- Users can make direct HTTP requests without using the UI.
- JavaScript code and client state can be altered.
- Mobile apps or older clients may not share the same UI logic.
- Users can modify `tenantId`, `ownerId`, `isAdmin` in payloads.
- Permission and document states can change after the UI loads data.

Flawed design example:

```ts
// Flawed if server relies on UI to determine permissions.
if (currentUser.role === "admin") {
  showButton("share-document");
}

// Server then merely persists request:
await grantRepository.insert(request.body);
```

Properly, **the server always enforces permissions** when handling an action. UI is purely an experience layer. If the UI needs capabilities to show/hide controls, the server can supply a scoped display capability set; that display set **does not replace** checks when executing requests.

### Explicit Request Contract

For example, the API only lets the client propose recipient and requested permission:

```json
{
  "recipientId": "user_B",
  "permission": "document.read",
  "expiresAt": "2026-12-31T12:00:00Z"
}
```

Never allow clients to supply **authoritative** attributes such as `ownerId`, `tenantVerified`, `approvedBy`, or `policyAllow`. Those values must come from trusted backend sources.

## 6. Edge and Gateway: Protecting the Front Door, Not Owning All Business Logic

The Gateway can handle:

1. Terminating TLS or forwarding TLS per architecture.
2. Blocking invalid connection types, methods, or payloads at a coarse level.
3. Enforcing rate limits, request sizes, timeouts, and certain abuse patterns.
4. Verifying access tokens at an appropriate level or forwarding requests to authentication components.
5. Routing to permitted services and protecting admin paths with network policies where needed.

However, if the gateway only knows the user's token has role `viewer`, it typically **does not know which tenant D1 belongs to, its classification state, or whether the recipient is allowed to receive the share**.

### Anti-Pattern: Believing a Valid JWT Means Full Permission

```text
Gateway:
  JWT signature valid -> forward request

Service:
  "Gateway already authed it" -> grant document.share on any documentId
```

This confuses **authentication** with **resource authorization**.

### Never Trust Unprotected Identity Headers

If the gateway attaches an `X-Authenticated-User` header for the backend, ensure clients cannot send that header themselves to impersonate someone. Typically, **strip/overwrite client-sent headers with that name**, restrict backend connection sources, and authenticate inter-component identities.

Even then, the service should verify the **trust contract** of received information and permission to execute the action. Paths bypassing the gateway, such as message queues or internal APIs, may have different identities and require separate enforcement.

## 7. Identity Layer: Verifying Who, Not Deciding Every Action

The identity layer supplies a **verified principal** and attributes from trusted sources—such as user ID, workload identity, session ID, tenant memberships, or token scopes.

A contract should state this explicitly:

```ts
type VerifiedPrincipal = {
  id: string;
  kind: "user" | "workload";
  verified: true;
  memberships: ReadonlyArray<{ tenantId: string; role: string }>;
  tokenAudience?: string;
};

type TrustedRequestContext = {
  principal: VerifiedPrincipal;
  requestId: string;
  receivedAt: Date;
};
```

These are **illustrative types**; they do not make requests trustworthy if code can construct `verified: true` from body/headers. Restrict where `VerifiedPrincipal` can be constructed in the codebase and use real verification at the entry point.

Token verification must validate properties appropriate to the token and system: allowed signatures/algorithms, issuer, audience, expiration, key configuration, and session/revocation state per the model. Never confuse a validly signed token issued for another audience with a token meant for this service.

### Boundary Between Identity and Business Permissions

**Identity layer answers:** "who is the caller, and which attributes are verified?"

**Application policy answers:** "does this caller have `document.share` permission on `D1` for recipient B in the current state?"

Separating these two responsibilities prevents a **global admin role** from being treated as unlimited authority over every tenant or data type.

## 8. Application Layer: Owning Use Cases and Enforcement Points

The **application/use-case layer** is the right place to orchestrate business-level actions:

- Obtain the verified principal.
- Identify the action and target resource.
- Load resource metadata from an authoritative source within proper scope.
- Invoke policy to check object-level authorization.
- Coordinate domain rules, repository transactions, audit/outbox.
- Control initiated side effects and resulting states.
- Determine how errors are reported to entry points without leaking unnecessary details.

A use-case contract must not accept `isAuthorized: true` from a controller or worker. It must be able to **protect permission invariants itself** using trusted components.

### TypeScript Pseudocode for Document Sharing Use Case

```ts
type ShareDocumentCommand = {
  documentId: string;
  recipientId: string;
  permission: "document.read";
  expiresAt: Date | null;
};

class ShareDocumentUseCase {
  constructor(
    private readonly transactions: TransactionManager,
    private readonly policy: SharingPolicy
  ) {}

  async execute(
    context: TrustedRequestContext,
    command: ShareDocumentCommand
  ): Promise<{ shareId: string }> {
    const actor = context.principal;

    return this.transactions.run(async (tx) => {
      // Metadata must come from authoritative DB, never from body.
      const doc = await tx.documents.findForUpdate(command.documentId);
      if (!doc) throw new ResourceUnavailable();

      const recipient = await tx.users.find(command.recipientId);
      if (!recipient) throw new InvalidRecipient();

      const decision = await this.policy.evaluate({
        actor,
        action: "document.share",
        document: doc,
        recipient,
        permission: command.permission,
        expiresAt: command.expiresAt
      });
      if (decision !== "ALLOW") throw new AccessDenied();

      // Domain enforces state/classification rules.
      const grant = DocumentSharing.createGrant({
        document: doc,
        recipient,
        permission: command.permission,
        expiresAt: command.expiresAt,
        createdBy: actor.id
      });

      await tx.shares.insertUnique(grant);
      await tx.audit.append({
        actorId: actor.id,
        action: "document.share",
        resourceId: doc.id,
        decision: "ALLOW",
        requestId: context.requestId
      });
      await tx.outbox.append({
        type: "DocumentShared",
        shareId: grant.id,
        documentId: doc.id
      });
      return { shareId: grant.id };
    });
  }
}
```

**Limitations of this example:** this is pseudocode illustrating responsibility boundaries, not a complete implementation. Error handling for transactions, recipient permissions, sensitive data policies, anti-spam, idempotency, and runtime context propagation must be designed. If policy must call an external service or permissions can be revoked concurrently, consistency at write time must be addressed.

### Why Must Use Cases Enforce Instead of Middleware Alone?

Middleware can verify authentication and coarse permissions like `documents.write`, but **permission to share D1 with user B** depends on D1's state, actor, recipient, and organizational policy. The use case—or an authorization component close to the use case—usually holds enough context to check this.

Still, there is no rule saying "every check must live inside one use case class." A system may use a **central PDP** or policy engine; the mandatory requirement is that **PEPs on execution paths cannot be bypassed** and decision inputs are trustworthy.

## 9. Domain Layer: Protecting Business Invariants

The **domain layer** owns rules that must hold **regardless of whether an operation arrives via HTTP, CLI, worker, or scheduler**.

For document sharing, examples include:

- Documents classified `RESTRICTED` cannot be shared via this feature.
- Documents that are `DELETED` or `ARCHIVED_LOCKED` cannot receive new grants.
- Grants may only be issued for actions in the supported action set.
- A grant cannot be created already expired before its start time.
- Cannot grant stronger permissions than allowed by document type or current state policy.

Pseudocode:

```ts
class DocumentSharing {
  static createGrant(input: {
    document: Document;
    recipient: User;
    permission: "document.read";
    expiresAt: Date | null;
    createdBy: string;
  }): ShareGrant {
    if (input.document.classification === "RESTRICTED") {
      throw new DomainRuleViolation("SHARING_FORBIDDEN");
    }
    if (input.document.status !== "ACTIVE") {
      throw new DomainRuleViolation("DOCUMENT_NOT_SHAREABLE");
    }
    if (input.expiresAt && input.expiresAt <= new Date()) {
      throw new DomainRuleViolation("EXPIRED_AT_CREATION");
    }
    return ShareGrant.create(input);
  }
}
```

In production code, inject a **controlled clock** for testing time and enforcing consistent timing policies rather than calling `new Date()` arbitrarily.

### Domain Invariants vs. Object-Level Authorization

Examples:

- "Does User A have permission to share D1?" is **authorization**, depending on principal and relationships.
- "RESTRICTED documents cannot be shared through this feature" is a **business invariant** applying to every actor in that use case.
- "A grant cannot exist if the document is deleted" may require both domain rules and storage constraints.

Sometimes the domain must understand concepts like *approver*, *creator*, or *business role*. That does not mean the domain should decode JWTs, read HTTP cookies, or call IAM. Instead, the domain receives verified business information through an explicit contract.

### Do Not Leave the Domain Helpless Against Direct Calls

If the repository exposes `insertShareGrant` to every module and multiple callers invoke it directly, a code path can skip `DocumentSharing.createGrant` and all invariants.

Measures may include:

- Exposing grant-creation operations only via protected module/application APIs.
- Restricting internal repository access at the package/module level.
- Using database constraints and scoped write privileges as an additional layer.
- Testing actual entry points, not only unit testing domain classes.
- Considering audit or policy enforcement at the storage point for high-risk actions.

**Code boundaries** and **runtime privilege boundaries** must align; a `private` method in TypeScript does not replace database permissions.

## 10. Persistence Layer: Protecting Data and Durable State

The repository is responsible for querying and writing data with proper structure, transactions, and storage constraints. It can support authorization by returning data only within a verified scope.

Common responsibilities:

1. **Query scoping:** filtering on `tenantId`, `documentId`, owner, and appropriate conditions.
2. **Transactions:** ensuring related mutations maintain appropriate consistency.
3. **Constraints:** unique constraints, foreign keys, check constraints, optimistic versioning.
4. **Database permissions:** dedicated roles, operations, and tables strictly sufficient for the task.
5. **Data-layer policies:** RLS/column protections where suitable, with full awareness of bypass paths.
6. **Never turn payload claims into truth:** resource metadata must come from an authoritative store.

Scoped query example:

```sql
SELECT id, tenant_id, classification, status, version
FROM documents
WHERE id = $1
  AND tenant_id = $2;
```

`$2` must come from a **verified tenant scope**, never directly from an untrusted header.

### RLS as Defense in Depth

A PostgreSQL policy can restrict rows by tenant:

```sql
ALTER TABLE documents ENABLE ROW LEVEL SECURITY;
ALTER TABLE documents FORCE ROW LEVEL SECURITY;

CREATE POLICY document_tenant_select ON documents
FOR SELECT
USING (
  tenant_id::text = current_setting('app.tenant_id', true)
);
```

**Do not copy verbatim without evaluation.** The example illustrates `SELECT` only. Real systems must define policies for `INSERT`, `UPDATE`, `DELETE`, `WITH CHECK`, and database role privileges; in particular, avoid superuser/`BYPASSRLS` for normal application paths.

If connection pools reuse connections, setting/resetting tenant context across transactions must be protected. If a compromised workload can set `app.tenant_id` to any tenant, RLS relying on a variable supplied by that workload **cannot mitigate all threats alone**.

### The Database Cannot Replace All Application Policy

The database may know a row belongs to Tenant A, yet not know **who User A is sharing D1 with, which approval ticket is valid, or whether data may be exported as CSV**. Avoid two extremes:

- "Application checked it, so DB restrictions are unnecessary."
- "We have RLS, so application business authorization is unnecessary."

Both layers block different classes of bypasses.

## 11. Infrastructure Layer: Controlling Connectivity and Technical Privileges

The infrastructure layer typically implements:

- Workload identity and IAM boundaries.
- TLS/mTLS transport channels where appropriate.
- API Gateways, ingress/egress controls, firewalls, and service discovery.
- Broker publish/consume permissions.
- Database credentials and secret rotation.
- Object storage bucket/prefix and access policies.
- Scheduling, deployment, queue retries, timeouts, and observability.
- Control plane and CI/CD permissions.

The key distinction:

**Infrastructure controls technical connectivity and execution capability.** It can block a user worker from accessing a privileged queue or prevent a service from connecting to an unnecessary DB.

**Application/domain controls business-action capability.** A service permitted to reach the payments API is still not automatically authorized to refund arbitrary transactions.

### Example Matrix

| Workload | Connections/permissions it should have | Should not have |
| --- | --- | --- |
| `documents-api` | Read document metadata, write grants in scoped DB, publish outbox | Read payment system private keys |
| `notification-worker` | Consume `DocumentShared`, fetch minimal email details | Create grants, delete documents, read full document contents |
| `download-api` | Check `document.read` and stream valid files | Issue non-expiring public URLs |
| `admin-deploy` | Deploy admin components per workflow | Unilaterally edit IAM across all tenants unless needed |
| `user-web` | Call documents API | Read database or secret store directly |

**Warning:** splitting layers into separate services while sharing an admin service account and allowing unrestricted cross-service calls undermines separation. **Real enforcement is required**, not merely separating directories or containers.

## 12. Common Cross-Layer Mistakes

### 12.1. Authorization Only in Controllers

```ts
// Architecturally flawed when application services are invoked elsewhere.
router.post("/documents/:id/shares", requireAdmin, async (req) => {
  return shareRepository.insert(req.body);
});
```

The controller checks a role but not permission on the specific document. A worker or CLI calling the repository directly bypasses even the role check. The right path routes every entry point through **protected use cases/policies**, while the data layer limits effective privileges.

### 12.2. Domain Handling HTTP/JWT

```ts
// Design smell: domain depends on framework/transport.
class Document {
  share(httpRequest) {
    const jwt = httpRequest.headers.authorization;
    // ...
  }
}
```

The domain becomes hard to test outside HTTP and prone to skipping worker handling. The domain should receive **business inputs**, with application/identity layers supplying trusted principals and policy decisions.

### 12.3. Repository Holding All Per-User Permission Logic

If a repository parses tokens, sends emails, and decides who may share, code becomes rigid and invariants become hard to prove. Repositories should manage **retrieval and storage constraints**; services/policies manage **business authorization**. Data-access guards are sometimes needed, but with explicit contracts rather than scattered, unreviewable authorization logic.

### 12.4. Skipping Domain Invariants Because "UI Blocked It"

A disabled button does not prevent APIs or jobs from mutating state. Critical invariants must be protected server-side and at write time according to consistency requirements.

### 12.5. Inconsistently Duplicating the Same Check

HTTP checks `role === 'admin'`, worker checks `scope.includes('write')`, GraphQL checks `ownerId === user.id`. Each path can grant different access. A **unified decision contract** and PEPs across entry points are needed, without stripping independent controls at data/infrastructure layers.

### 12.6. Over-Privileged Infrastructure Layer

A reporting job that only needs to read an aggregate view uses a DB superuser credential; an application bug can then dump every table. Clean logical layering does not substitute for runtime least privilege.

### 12.7. Turning Exceptions into Allows

If the policy engine times out, the service uses `catch { return true; }` to "avoid downtime." That is fail-open. Failure contracts must distinguish **unauthorized** from **unable to verify**, granting access in neither case.

## 13. "Non-Bypassability" with Multiple Entry Points

In real architectures, the same use case may be triggered via:

- HTTP REST/GraphQL.
- Command line or admin console.
- Event handlers and message queues.
- Scheduled jobs.
- Partner webhooks.
- Migrations/batches and recovery paths.

Thus **an entry point is not the sole place to put security logic**.

### Conceptual Target Diagram

```mermaid
flowchart TD
    REST[REST Controller] --> UC[Share Document Use Case]
    GQL[GraphQL Resolver] --> UC
    CLI[Protected Admin CLI] --> UC
    EVENT[Worker with dedicated identity] --> UC
    UC --> P[Policy + Domain]
    P --> TX[Transaction / Repository]
    TX --> DB[(Scoped data)]
    DIRECT[Unauthorized direct access] -. X .-> DB
```

Every worker does not strictly have to call the exact same method if its task differs. However, paths performing **the same sensitive action** must uphold the same invariants and permissions—whether via a shared use case or an equivalent PEP.

**Never assume an event from a queue was already validated by the API.** Workers must verify the producer/job record, principal/scope, expiration, and authorization rules at execution time per design. Broker ACLs are an added layer, not a replacement for resource authorization.

### Dedicated System Operations

A scheduler automatically revoking expired grants does not need to impersonate the user who created the grant. It can be a **system-owned use case** with explicit workload identity, data scope, and permissions. However, that job must not act as a "hidden API" allowing users to submit commands revoking arbitrary grants.

## 14. Layered Validation: Not Pointless Duplication

The word "validation" covers very different checks. Dividing responsibilities prevents gaps and redundancy.

| Location | Validation type | Example |
| --- | --- | --- |
| UI | UX assistance | Recipient email format |
| Edge | Protocol and resource limits | Method, body size, rate limit |
| API/controller | Parsing and schema | Valid `documentId`, `permission` in supported enum |
| Identity | Principal authenticity | Valid token, matching audience |
| Application policy | Action/resource authorization | Does actor have `document.share` on D1? |
| Domain | Business invariants | Do not share `RESTRICTED` documents |
| Repository/DB | Data integrity | Unique share, foreign keys, version, tenant filter |
| Integration | Partner contracts and connection permissions | Allowed destination, webhook signature, credential scope |

A well-formatted string **is not necessarily authorized for use**. A user authorized to share one document **is not necessarily permitted to share documents of a restricted classification**. A record passing domain invariants **is not necessarily authorized for writing by an arbitrary DB role**.

### Verify at Time of Use

Checking document state on read without guarding concurrent writes can create **TOCTOU (time-of-check to time-of-use)**. For critical mutations, use appropriate transactions/locking, versioning, or conditional updates. If side effects occur outside the DB, design idempotency/reconciliation rather than assuming SQL transactions cover emails or payments.

## 15. Designing Clear Contracts Between Layers

A good contract specifies **inputs, outputs, errors, trust sources, and side effects**.

Example:

```text
Use case:
  ShareDocument(actor: VerifiedPrincipal,
                documentId,
                recipientId,
                permission,
                expiresAt)
    -> ShareId | AccessDenied | DomainViolation | OperationalError

Preconditions:
  - actor is verified via a trusted entry point
  - document and recipient are fetched from authoritative sources
  - policy allows actor to perform document.share on document
  - document and scope allow creating grant

Postconditions on success:
  - a valid grant is persisted
  - related version/state remains consistent
  - audit and outbox records are committed per contract

Postconditions on denial:
  - no grant or unauthorized share notification is created

Failure policy:
  - no ALLOW => do not execute
  - policy or data-source timeout => safe operational error
```

**Contracts must specify where permissions are enforced**, not merely function signatures.

### Dependency Direction and Dependency Inversion

A source-code dependency diagram might look like:

```mermaid
flowchart LR
    CTRL[Controller / Adapter] --> UC[Application Use Case]
    UC --> DOM[Domain Model]
    UC --> IF[Repository / Policy Ports]
    ADAPTER[DB / IAM Adapters] --> IF
    ADAPTER --> DOM
```

Meaning: application/domain depend on **contracts/abstractions** rather than directly on HTTP frameworks or DB drivers. Infrastructure adapters implement the corresponding ports.

However, **dependency inversion is not itself a security boundary**. If an adapter can read any tenant and callers can fabricate `VerifiedPrincipal`, the design can still be bypassed. Protect principal creation, limit capabilities, enforce policies, and restrict runtime privileges.

## 16. Assigning Code Roles: Reuse Without Losing Control

A practical question: *Should security middleware/policies/validators live in a shared library or be duplicated per module?*

Practical guidance:

- Reuse **vetted pure logic**: token verification, error normalization, schema validation, shared policy evaluators, correlation ID generation.
- Place **business-context decisions** near the use case/resource: permissions on D1, document state, recipient, expiration.
- Keep a **PEP on every execution path** requiring protection—do not let callers skip checks because a shared PDP exists.
- Avoid a `SecurityUtils.isAdmin()` checking a global role everywhere like a master pass.
- Avoid "shared libraries" carrying multi-service credentials or multi-tenant session state.
- Account for policy versioning and compatibility tests when multiple services deploy independently.

Here is the balance:

**Economy of mechanism** encourages simple mechanisms with minimal duplicated logic.

**Least common mechanism** warns against sharing excessive **state, privileges, and privileged resources** among subjects that should not affect one another.

You can **share policy code** while issuing separate identities/DB roles/broker ACLs and protecting enforcement points.

## 17. Asynchronous Flows: Responsibility Boundaries Shift

When an API writes an outbox record and a worker sends an email, there are at least three responsibilities:

1. **Application emits an accurate event after an authorized action.**
2. **Worker authenticates the work origin, executes only the assigned task, and handles retries safely.**
3. **Integration sends data to the right recipient without leaking extra sensitive info.**

Anti-pattern example:

```ts
// Flawed: worker derives authority from payload flags.
async function onDocumentShared(event) {
  if (event.isTrusted === true) {
    const doc = await documents.findAnyTenant(event.documentId);
    await email.send(event.email, doc.fullContent);
  }
}
```

The worker trusts `isTrusted` and `email` without binding them to an authoritative data source; it also sends **the entire document content** when business needs may only require a notification email.

Better design:

- Events carry `shareId` or `jobId` and minimal metadata.
- The worker is authenticated by broker/workload identity and holds read permissions only for tables/fields needed for email.
- The worker verifies the grant or job is still valid per contract, deriving the real recipient from stored records.
- Email bodies omit sensitive content when recipients only need a link into the app to authenticate and check permissions themselves.
- Retries, deduplication, and auditing prevent unintended mis-sends/duplicates.
- Any download link sent must use an appropriate authorization/capability model and expiration, not reliance on an unguessable URL.

**Moving work to async does not transfer all security responsibility to the initial API.** Workers have their own trust boundaries and enforcement points.

## 18. Downloads and Object Storage: Data Layers Can Be Called Directly

If a controller protects `GET /documents/D1` yet objects in the bucket are public under `documents/D1.pdf`, attackers can fetch the file without touching the application.

This is an **application-layer bypass path**. Solutions depend on the model:

- Keep buckets private, accessible only to authorized workloads.
- Download API authenticates and checks object-level `document.read` before streaming.
- Or issue **signed URLs/capability tokens** with narrow scope, short expiration, and revocation/control mechanisms commensurate with sensitivity.
- Do not log sensitive tokens/links in broadly accessible places; watch out for referrers, history, and caches.
- Evaluate CDNs, thumbnails, previews, exports, and backups as distinct data paths.

A signed URL is a **bearer capability**: whoever holds it can use it within the issued scope and lifetime without necessarily re-checking authz on every fetch. This architectural trade-off must be documented explicitly; never implicitly assume "revoking a user role in the app immediately invalidates all old URLs."

## 19. Error Handling: Which Layer Decides Security Failures?

An error can cross multiple layers, but **technical failures must never turn into permissions**.

| Situation | Detecting layer | Primary responsibility | Safe behavior |
| --- | --- | --- | --- |
| Token wrong audience | Identity/gateway | Reject authentication | Do not mark request as authenticated |
| Lacks `document.share` permission | Application policy | Deny operation | Do not create grant/side effect |
| Document is `RESTRICTED` | Domain | Uphold invariant | Do not create grant regardless of role |
| Document version changed | Repository/domain | Detect conflict | Do not overwrite stale state |
| DB timeout | Persistence | Report technical error | Do not claim operation succeeded |
| Outbox publish failure | Integration | Retry committed state | Do not re-trigger wrong side effects |
| Policy engine unresponsive | Application/PEP | Handle indeterminate permission | Do not convert to `ALLOW` |
| Object storage URL wrong permission | Infrastructure/storage | Block access | Do not serve data via secondary path |

### Client Responses vs. Operational Logs

APIs may return `401`, `403`, `404`, `409`, or `5xx` depending on contract; do not expose stack traces, SQL, secrets, or confirm the existence of out-of-scope documents when policy forbids it.

Internally, logs need enough detail for investigation: `requestId`, actor/service identity, action, resource scope, policy version or decision code, outcome. **Never log credentials or unnecessary sensitive data.** Making an error "look like a 404" does not replace genuine authorization checks.

## 20. Per-Layer Testing and Cross-Layer Testing

A unit test suite for `SharingPolicy` may be completely right while the system still leaks data because a GraphQL resolver calls the repository directly. Both **isolated tests** and **end-to-end path tests** are needed.

### 20.1. Unit Tests by Responsibility

| Layer | Critical tests |
| --- | --- |
| UI | Permissions displayed accurately, unnecessary data not rendered |
| API | Input schema, error mapping, ignores self-declared permission attributes |
| Identity | Tokens with invalid signature/audience/expiry rejected |
| Application | Actor matching/mismatching tenant, action, object, grant, and state |
| Domain | `RESTRICTED`/`DELETED` documents cannot be shared |
| Repository | Tenant scope, versioning, constraints, and transactions |
| Worker | Forged messages, expired jobs, retries, and deduplication |
| Storage | Private files, download permissions, and capability TTL |
| Infrastructure | Broker ACLs, IAM/DB roles, network policies, and CI permissions |

### 20.2. Cross-Layer Test Matrix

| Scenario | Expected behavior |
| --- | --- |
| User A shares authorized D1 with B | Grant and audit written, valid notification sent |
| User A knows D2 ID in Tenant B | No grant created, no D2 data leaked |
| User A sends `isAdmin: true` | Server ignores it, grants no admin privilege |
| User has `document.read` but not `document.share` | Cannot create grant |
| Tenant A admin tries sharing Tenant B document | Denied unless explicitly delegated within scope |
| Document turns `RESTRICTED` between read and write | Grant not created against invariant |
| GraphQL resolver invokes use case on D2 | Denied under same policy as REST |
| Worker receives forged `DocumentShared` message | Sends no unauthorized data/links |
| User directly fetches object key without token/permission | Storage serves no data |
| Signed URL expired | Download access rejected per contract |
| Notification worker DB role tries inserting a grant | DB/IAM denies |
| Policy service timeout | No grant created, proper error recorded |
| Event delivered twice | Produces no unintended duplicate effects |
| Bug at application layer | DB/storage still limits impact via dedicated roles/policies |

### 20.3. Illustrative Gherkin Scenarios

```gherkin
Scenario: UI does not decide permissions
  Given user A lacks document.share permission on document D1
  When A directly calls POST /documents/D1/shares
  Then backend denies
  And no unauthorized grant or notification exists

Scenario: Domain upholds invariants from another entry point
  Given document D2 has classification RESTRICTED
  And an internal job attempts to create a share for D2
  When the grant creation use case is called from a worker
  Then domain rejects
  And database stores no new grant

Scenario: Valid API does not allow out-of-scope data downloads
  Given A has read permission on document D1 in tenant A
  And D3 belongs to tenant B
  When A requests GET /documents/D3/download
  Then no D3 content or download capability is issued

Scenario: Database role limits responsibility
  Given notification-worker only needs to send notifications
  When worker uses its credential to INSERT a share grant
  Then database rejects the operation

Scenario: Policy failure does not open access
  Given policy service returns no verifiable decision
  When A requests to share a document
  Then system creates no grant
  And logs an appropriate operational error
```

**Critical criterion:** for denied operations, verify **no side effects** occur in the DB, queue, email, storage, or external systems. Checking HTTP status alone is insufficient; sometimes an endpoint already created a job before returning `403`.

## 21. Security Architecture Review: Detecting Misaligned Responsibilities

During pre-deployment reviews, walk each access path with these questions:

1. **Entry point:** where does the request/message originate, and is the source verified?
2. **Actor:** which principal is truly authenticated, and who can construct `VerifiedPrincipal`?
3. **Action:** what is the exact business action, and is it improperly conflated with a broad `admin` privilege?
4. **Resource:** which object/tenant is affected, and is the metadata source trustworthy?
5. **Policy:** where is the PEP; if another entry point is added, will it still enforce permissions?
6. **Domain invariants:** which conditions must hold regardless of caller, and where are they protected?
7. **Persistence:** do queries and writes enforce scope/version/transactions, and are DB roles overly broad?
8. **Async:** do jobs/events preserve scope and re-verify at execution time?
9. **Storage:** is there any direct download path for final data bypassing the API?
10. **Failure:** on missing permission, policy failure, or infrastructure failure, can unauthorized side effects happen?
11. **Control plane:** who can alter policies, roles, routes, or source code of protective layers?
12. **Evidence:** which tests prove allowed and forbidden paths at each boundary?

Never accept "we have middleware" as conclusive proof. Specify **what the middleware checks, from which source, and which paths do not go through it**.

## 22. Sample ADR: Responsibility Boundaries for Document Sharing

```text
Decision: Protect Document Sharing with clearly scoped responsibility layers

Context:
  Multi-tenant SaaS with REST, GraphQL, and workers;
  documents have classification, owner, and ACLs;
  sharing triggers notifications and attachment storage.

Security invariants:
  - No actor may share a document outside their permissions.
  - RESTRICTED documents cannot be shared via this feature.
  - No grant is created before permissions and invariants pass.
  - No document download path exists without valid permission/capability.

Decision:
  - UI only assists UX; not a trust boundary.
  - Gateway verifies requests/tokens at a coarse level; does not replace object authz.
  - Application use case owns the PEP on document.share.
  - Domain protects state and classification.
  - Repository uses transactions, tenant scope, constraints.
  - Broker/worker have dedicated identities and verify jobs/events.
  - Private storage enforces authz or short-lived capability TTLs.
  - DB/IAM restrict privileges per workload.
  - Audit/outbox attach to transactions or explicit consistency contracts.

Alternatives:
  A. Put all logic inside controllers.
  B. Put all permissions inside a database stored procedure.
  C. Use use case + policy + domain + data/infrastructure defense.

Chosen:
  C, due to multiple entry points and the need to separate permission
  semantics, business invariants, storage constraints, and runtime.

Tradeoffs:
  Adds interfaces, policy contracts, and cross-layer tests;
  in return reduces bypasses and improves root-cause isolation.

Acceptance tests:
  Wrong tenant/action, RESTRICTED document, forged worker event,
  policy timeout, direct storage read, version conflict;
  valid flows continue working.
```

This is an illustrative ADR. For small systems, layers may share a process and codebase repository; for large systems, they may be deployed distributedly. **The criterion is effective, verifiable boundaries**, not service count.

## 23. When Should Layers Be Merged or Split?

Too many layers make systems hard to follow, increase latency, and multiply state paths. Too few layers mix authorization, business logic, and infrastructure, making verification difficult.

### Keep in the Same Process When

- Inter-module contracts are clear and independent runtime isolation is not needed.
- Workload privileges can be bounded appropriately.
- Data and consistency benefit from simple transactions.
- Splitting processes does not meaningfully reduce blast radius while adding distributed complexity.

### Consider Splitting Runtime/Identity When

- A module processes untrusted input or high-risk plugin code.
- A function accesses exceptionally sensitive data/secrets.
- User plane and admin plane have sharply different privilege levels or monitoring needs.
- Failure of one workload can severely impact other systems.
- Compliance, isolation, or independent operational needs demand stronger boundaries.

**Do not confuse splitting source code with splitting privileges.** Two separate services sharing a `db_admin` role and policy-editing rights still share a wide blast radius.

### Reference Trade-Offs

| Decision | Benefits | Risks/costs |
| --- | --- | --- |
| Shared policy library | Consistent logic, less duplication | Must manage versioning and policy semantics |
| Explicit use cases | Reusable protective point across entry points | Adds abstraction and testing |
| All logic in controllers | Fewer layers initially | Hard to reuse; worker/GraphQL easily bypass |
| Separate privileged worker | Narrows privileges across trust levels | Extra deployments and IAM/queues to maintain |
| Data-layer constraints & RLS | Limits impact of application bugs | More complex role/context/transaction setup |
| Separate DB/account by risk | Stronger data/secret isolation | Increases migration, backup, and ops overhead |

## 24. Anti-Patterns to Avoid

**"Layering means delegating security to the lowest layer."** Databases cannot understand all business approval rules; applications still need object-level authorization.

**"Gateway checks JWTs, so internal services trust all requests."** Authentication does not replace action/resource authorization; internal requests can be spoofed or originate from compromised workloads.

**"Domain does not need checks because the controller validated."** Business invariants must hold as use cases gain new callers, independent of UI or HTTP.

**"Multiple check layers are always redundant."** Object-level checks in the service and minimal DB permissions stop different classes of failures; that can be valid defense in depth.

**"Splitting source folders into modules automatically provides isolation."** If any module can call repository/write methods and share an admin credential, folder separation does not prevent bypasses.

**"Setting `isAdmin` on request context means domain can trust it."** If context comes from unverified headers/bodies, layering hides trusting untrusted data sources.

**"Inner layers must never call outer layers."** Dependency rules serve correctness and testability, not dogma; use clear abstractions to handle needs without eroding enforcement.

**"When policy service fails, allow so the system keeps running."** Privileged operations must fail securely while returning appropriate operational errors and supporting retries/monitoring.

**"Service-to-service mTLS solves all permissions."** mTLS authenticates peers, not authorize payments, object deletion, or role grants on arbitrary tenants.

**"Every layer's unit test passes, so end-to-end is secure."** Bypasses at cache, worker, object storage, or GraphQL can exist even when all unit tests are green.

## 25. Practical Scenarios

### Scenario A — Controller Checks Permissions, Worker Skips

The REST API checks `document.share` and enqueues a job. The worker receives `documentId` and `recipientId`, reads the DB with a broad role, and writes the share directly.

*Task:* pinpoint where the bypass occurs and propose contracts for use case/worker, job store, DB permissions, and execution-time policy.

*Hint:* a job having been created by the API does not prove current permission state; a message is not a credential.

### Scenario B — Domain Uses HTTP Request

An `Invoice` class accepts `req.headers` to decide if the caller is an admin.

*Task:* identify coupling issues and explain how to move principal/policy into the application while keeping domain invariants framework-free.

### Scenario C — RLS Enabled, Yet Tenant Leaks

An application uses RLS based on session variable `app.tenant_id`. The API reads the tenant from a client-sent header and sets it on the DB connection.

*Task:* identify the flawed trust source, the roles of identity/application/persistence, and how to test connection pooling or bypass privileges.

### Scenario D — Direct File Download URL

The API checks `document.read`, but the response contains a non-expiring public object URL.

*Task:* analyze where the data path leaves the application layer, options between private storage/streaming or scoped/TTL capability URLs, and residual risks.

### Scenario E — Policy in Three Places

Gateway checks `role=manager`, application checks `project.ownerId`, database uses only tenant scope. The export worker checks only `role=manager`.

*Task:* write a unified authorization contract and specify what each layer does; avoid missing checks in the worker or dropping data-layer defenses.

### Scenario F — Approval Workflow and Race Condition

The app verifies a transaction is in `DRAFT` state, then another request moves it to `FINALIZED`, yet the first transaction still writes data.

*Task:* distinguish authorization decisions, domain invariants, and persistence consistency. Propose versioning/conditional mutation.

### Scenario G — Admin Console as a Separate Layer

The team claims having a separate admin UI and service is enough, even though the user service has access to the admin DB and can create admin jobs.

*Task:* distinguish logical modules/layers from real trust boundaries; evaluate IAM, broker ACLs, DB roles, secrets, and control-plane privileges.

## 26. Pre-Deployment Layer Boundary Review Checklist

1. Is there a diagram of **entrypoint → identity → policy → domain → persistence → integration** for each sensitive action?
2. Does each layer have documented **primary responsibility, inputs, outputs, failures, and side effects**?
3. Are real trust boundaries marked separately from logical layers/modules?
4. Is the UI mistakenly treated as the final permission enforcement point?
5. What does the Gateway verify; are services confusing "valid token" with "permitted on object"?
6. Are principal/tenant/role derived from verified sources rather than untrusted bodies/headers?
7. Where is authorization for **actor + action + resource + context** enforced, and can it be bypassed?
8. Are critical domain invariants protected regardless of whether requests arrive via REST, GraphQL, workers, or CLI?
9. Does the repository let external callers directly write state violating the contract?
10. Do queries and mutations enforce tenant scope, constraints, and versioning/transactions where needed?
11. Are DB, IAM, and storage credentials scoped to each workload's task?
12. If RLS or data-layer policies exist, have roles, context handling, and pooling been tested?
13. Do queues/workers/webhooks verify source/job/authorization and prevent replays/duplicate side effects?
14. Do caches, file downloads, CDNs, exports, and object storage have any paths bypassing the API?
15. Do layers sharing a policy share the same semantics and version without hidden exceptions?
16. When policy fails, does the system **refuse to grant access** while reporting appropriate operational errors?
17. Do logs/audits provide sufficient trail without exposing tokens or sensitive data?
18. Do the control plane/CI/CD hold out-of-scope permissions to alter policies/identities or deployments?
19. Are there per-responsibility unit tests and **end-to-end bypass tests**?
20. Do denial tests verify **no unauthorized side effects** occur in DB, queue, and storage?
21. Is there an ADR explaining why layers were merged/split, risks reduced, and added costs?
22. Is an owner assigned to each layer/control to manage long-term changes?

## Takeaways

- **Layers** separate responsibilities, **modules** encapsulate capabilities, and **trust boundaries** mark where data/permissions must be verified by trust level; they are not synonymous.
- **Edge/identity** handle perimeter conditions and authentication, while **application policy** must verify permissions on the specific action and object.
- **Domain** holds business invariants, **persistence** preserves consistency and data rights, and **infrastructure** constrains workload identities, connections, secrets, and side effects.
- **REST, GraphQL, workers, schedulers, CLI, and storage** can all become entry points or bypass paths; invariants must be protected across every execution path.
- **Modularity and layering** deliver security value when they create clear, testable contracts paired with **least privilege, fail securely, defense in depth, and non-bypassability**.
- Effectiveness is not measured by folder or service count, but by whether compromising one component or adding a new path **can bypass mandatory controls**.

When reviewing an architectural decision, ask: **"If a worker or GraphQL resolver is added tomorrow without going through the current controller, which security invariants remain enforced, by which layer, and with what test evidence?"** A clear answer is the hallmark of well-designed responsibility boundaries.
