# Limiting Dependencies Between Modules

## Learning Objectives

After this lesson, you will be able to:

1. Explain why **modularity** and **layering** help reduce the attack surface, limit impact when a component fails, and clarify trust boundaries.
2. Distinguish between types of dependencies: **source/build-time**, **runtime**, **data**, **identity/authority**, **configuration**, and **third-party libraries**.
3. Design unidirectional dependency flow, **public contracts**, **ports/adapters**, and a **composition root** without allowing business modules to arbitrarily access internals of other modules.
4. Identify security bypass paths such as shared databases, shared credentials, direct repository calls, event payloads with excess data, circular dependencies, and over-privileged "shared utilities."
5. Enforce dependency rules in code reviews and CI; test both the **dependency graph** and **effective runtime permissions**.
6. Evaluate architectural choices, legacy module extraction plans, and document **ADRs** prior to deployment.

## 1. Scenario: One Small Import Breaks a Large Boundary

A multi-organization document management platform has three modules:

- **Documents:** owns documents, read/edit permissions, and sharing logic.
- **Notifications:** sends emails when a document is published.
- **Identity:** verifies identity and provides authenticated caller context.

Initially, Notifications received `DocumentPublished` events and only sent emails. An engineer wanted to include the recipient's name in the notification content. Rather than asking Documents to provide minimal data through its public interface, the engineer wrote:

```ts
// UNSAFE EXAMPLE: Notifications crosses Documents' boundary.
import { documentsDb } from "../documents/internal/database";
import { getAdminConnection } from "../platform/db-admin";

async function onDocumentPublished(documentId: string) {
  const row = await documentsDb.findById(documentId);
  // Fetches data directly without tenant, permission, or purpose checks.
  await emailSender.send(row.ownerEmail, row.content);
}
```

Just one new dependency altered the **security model**: Notifications now sees document contents, accesses internals, and can use an out-of-scope data connection. If Notifications suffers a code-execution vulnerability, it becomes a read path for every tenant's data.

**The issue is not merely "coupled" or hard-to-maintain code.** A misdirected import can grant extra capabilities, rendering the owning service's permissions unenforceable.

> **Principle:** Each module depends only on the **minimal contract** required for its task. The module owning data/policies must retain control over critical access paths; consuming modules must never circumvent that boundary.

## 2. Dependencies Are Not Just Import Statements

An architecture can look clean on a layer diagram while still sharing secrets, state, or privileges at runtime. Inventory these dependency forms:

| Dependency type | Manifestation | Security risk when too broad |
| --- | --- | --- |
| **Source/build-time** | `import`, package reference, shared library | Direct use of internal APIs, pulling sensitive code into other areas |
| **Runtime call** | HTTP/gRPC, queue, RPC, callback | Service calls a high-privilege endpoint or trusts unverified data |
| **Data dependency** | Shared DB, tables/schemas, caches, object stores | Out-of-scope data access and bypassing data owner |
| **Identity/authority** | Service account, IAM role, credentials, tokens | Module depends on shared privileges and can act on behalf of other modules |
| **Configuration/deployment** | Env vars, feature flags, secret mounts, CI templates | Changing one module's configuration weakens another's controls |
| **Infrastructure/control plane** | Cluster API, KMS, broker admin, runtime sockets | Workloads can modify their own boundaries or grant themselves extra rights |
| **Third-party/transitive** | SDKs, parsers, HTTP clients, ORMs, and their dependencies | Supply-chain surface; code runs with the consuming module's privileges |
| **Temporal/operational** | Service runs only when another service is available | Cascading outages, unsafe fallbacks when dependencies fail |

"Limiting dependencies between modules" does not only mean reducing edge count on the import graph. It means reducing **the capabilities and shared data** each edge introduces.

### 2.1. Direct and Transitive Dependencies

Module A may not import Module C directly, yet A → B → C still creates an **indirect dependency**. If B returns an object holding C's credentials, A can gain capabilities the initial architecture never intended.

Similarly, an application declares a single image-processing library, which pulls in dozens of sub-packages. A vulnerability in a deep dependency still executes in-process with the application's privileges. Dependency graphs must inspect both **direct** and **transitive** edges.

### 2.2. A Legitimate Dependency Does Not Mean Unlimited Trust

Does Documents need to call Identity for verification? That can be a legitimate dependency, provided:

- Identity returns only **verified assertions**, not every user profile.
- Documents still authorizes on the **specific document**, not just checking that the user logged in.
- If Identity fails, sensitive operations do not default to `ALLOW`.
- Identity's signing secrets are never passed into Documents merely to verify an auth result.

Even a purposeful dependency requires **data contracts, privilege scoping, and failure behavior**.

## 3. Security Goals of Modularity and Layering

A well-layered design contributes to:

1. **Attack surface reduction:** modules cannot see all APIs, secrets, and internal controls of other modules.
2. **Policy boundary preservation:** document access goes through Documents use cases rather than free-form DB queries.
3. **Blast radius reduction:** a bug in Notifications does not grant permission to edit IAM or read all documents.
4. **Auditability:** knowing which module owns authorization decisions and which executed them.
5. **Change safety:** swapping a storage adapter does not silently alter business policies for callers.
6. **Testability:** testing dependency direction, public contracts, and denied scenarios.
7. **Reduced unnecessary coupling:** a module can be built, changed, isolated, or recovered without dragging the whole platform along.

However, **modules within the same process still share memory and typically OS privileges**. An import boundary is valuable against design mistakes, yet it is not an absolute independent barrier against an attacker with arbitrary code execution in the process.

If the threat model requires defense against RCE, **data access policies, workload identities, DB permissions, network controls, and runtime isolation** enforced outside the compromised module are needed.

## 4. Dependency Direction and Layer Boundaries

A common layered structure:

| Layer | Responsibility | What to avoid |
| --- | --- | --- |
| **Presentation / transport** | HTTP/gRPC handlers, input validation, response mapping | Touching DB directly or skipping use cases "for performance" |
| **Application / use case** | Orchestrate actions, verify context, enforce business policies | Trusting client-declared `role`/`tenantId` |
| **Domain** | Business invariants, entities, value objects, core policies | Depending on HTTP frameworks, cloud SDKs, runtime secrets |
| **Ports / contracts** | Declare minimal needs of domain/use cases | Exposing DB/secret/system config objects in public APIs |
| **Infrastructure adapters** | Repositories, brokers, KMS, provider clients | Dropping permission checks or expanding scope |
| **Composition root** | Wire implementations to contracts at startup | Becoming a high-privilege service callable directly by clients |

A manageable dependency direction keeps the **business core independent of technical details**. Use cases define the interfaces they need; infrastructure adapters implement those interfaces. Runtime call direction may run opposite to compile-time/import direction.

```mermaid
flowchart LR
    CTRL["HTTP Controller<br/>no data policy"]
    APP["Documents Application<br/>use cases + AuthZ"]
    DOMAIN["Documents Domain<br/>business invariants"]
    PORT["Storage Port<br/>minimal contract"]
    ADAPTER["DB Adapter<br/>scoped queries"]
    DB[("Documents Database<br/>narrow DB role")]
    CTRL --> APP
    APP --> DOMAIN
    APP --> PORT
    ADAPTER -. "Implements port" .-> PORT
    ADAPTER --> DB
    APP -. "Calls through port" .-> ADAPTER
```

**Distinction:** the dashed line "Calls through port" illustrates **runtime flow**, not that Documents Application directly imports the DB adapter class. Wiring occurs in the **composition root**.

### 4.1. Unidirectional Dependency Flow

When the Domain module imports an infrastructure adapter, it becomes aware of DB configuration, authentication mechanics, frameworks, and SDKs. This couples business logic to volatile components and increases the chance of accidentally exposing infrastructure capabilities.

Dependency inversion lets core modules work against small interfaces, such as `AuthorizedDocumentStore`, while controlling which adapter is wired in live environments. **Dependency inversion does not automatically add authorization**; interface design must express proper boundaries and implementations must be tested.

### 4.2. Do Not Confuse Tier Count with Protection Layer Count

A request passing through controller, service, facade, and repository where every tier shares a DB admin credential and trusts the client's tenant ID creates only **multiple wrappers**, not protective layers.

Layering yields security benefits when **responsibilities are delineated**, policies are genuinely enforced, and bypass paths are blocked. Avoid adding meaningless tiers solely to multiply boxes on a diagram.

## 5. Modules Expose Contracts, Never Internals

Suppose Documents owns documents. Other components should see only **public interaction paths matching their needs**.

### 5.1. Illustrative Public Interface

```ts
// packages/documents/src/public.ts
// Contract for consumers outside the Documents module.
export type PublishedDocumentNotice = {
  eventId: string;
  documentId: string;
  tenantId: string;
  notificationJobId: string;
};

export interface DocumentNotificationPort {
  // Accepts only jobs issued and verified by a trusted source.
  getNotificationDetails(
    verifiedJobGrant: VerifiedNotificationGrant
  ): Promise<{
    recipientEmail: string;
    templateId: string;
    documentTitle: string;
  }>;
}
```

Here `VerifiedNotificationGrant` is a **contract concept**, not a guarantee merely because a type is named "Verified." At runtime, the token/grant must be verified against a trusted issuer and bound to audience, job, tenant, resource, scope, expiration, and revocation state.

Email details must still be protected per data policy. The notifications module does not necessarily need the source document, full body, or token-signing secrets.

### 5.2. Anti-Pattern: Opening Shortcuts to Internals

```ts
// DO NOT DO THIS: Notifications depends on internal implementations.
import { DocumentEntity } from "@platform/documents/internal/entity";
import { rawDocumentsRepository } from "@platform/documents/internal/db";
import { masterKey } from "@platform/shared/secrets";

async function notify(documentId: string) {
  const document = await rawDocumentsRepository.findById(documentId);
  return emailProvider.send(document.ownerEmail, document.content);
}
```

This shortcut is risky because:

- Consuming module couples to internal data structures and can grab sensitive fields.
- Tenant filters and sharing permissions in the Documents application layer are bypassed.
- Sensitive data/credentials can leak into Notifications logs, events, and errors.
- An internal schema change impacts multiple modules, complicating security reviews.
- If DB credentials are granted to Notifications, import limits cannot stop RCE from querying directly.

### 5.3. Alternative: Minimal Events and Public Use Cases

```mermaid
sequenceDiagram
    participant USER as User
    participant DOC as Documents Service
    participant DATA as Scoped Document Store
    participant BROKER as Event Broker
    participant NOTIFY as Notifications

    USER->>DOC: Publish(documentId)
    DOC->>DOC: Authenticate, check publish permission
    DOC->>DATA: Update within valid tenant and state
    DATA-->>DOC: Permitted result
    DOC->>BROKER: DocumentPublished (minimal event)
    BROKER-->>NOTIFY: Only ACL-authorized consumers
    NOTIFY->>DOC: Request details using identity + job grant
    DOC->>DOC: Verify grant, scope, and state
    DOC-->>NOTIFY: Minimal NotificationDetails DTO
    NOTIFY->>NOTIFY: Send email, audit without secrets
```

Even a minimal event containing `documentId` and `jobId` requires broker permissions and replay/retention protection. If a consumer can arbitrarily swap `documentId` and the API trusts it simply for sharing a network, the boundary is not enforced.

### 5.4. A Public Contract Is a Security Commitment

Each public API/DTO should answer:

1. Which consumers may call it, and what is the **identity proof**?
2. Which actions may be performed on which **resources**?
3. Which data fields are strictly needed, and which must never be returned?
4. Are there tenant, purpose, count, duration, and quota limits?
5. On error/missing permission, does it deny rather than returning raw data/fallback?
6. Is there a plan for versioning, deprecation, and compatibility testing?

A broad public method like `getAllDocuments()` is much harder to constrain under need-to-know than a task-specific use case like `getNotificationDetailsForApprovedJob()`.

## 6. Using Ports/Adapters Without Losing Privilege Boundaries

**Dependency inversion** lets modules depend on interfaces rather than DB/cloud details. Yet interface design must avoid accidentally giving callers more power than needed.

### 6.1. Overly Broad Interface

```ts
// Risky: other modules can submit arbitrary SQL.
export interface DatabasePort {
  query(sql: string, params: unknown[]): Promise<unknown[]>;
  executeAdminCommand(command: string): Promise<void>;
}
```

Even when injected via dependency injection, this contract grants **arbitrary query and administrative capability** to every consuming module.

### 6.2. Action-Scoped Interfaces

```ts
type VerifiedTenantScope = {
  tenantId: string;
  actorId: string;
};

export interface DocumentReadStore {
  findVisibleDocument(
    scope: VerifiedTenantScope,
    documentId: string
  ): Promise<DocumentView | null>;
}

export interface DocumentWriteStore {
  updateIfAllowed(
    scope: VerifiedTenantScope,
    documentId: string,
    expectedVersion: number,
    patch: ApprovedDocumentPatch
  ): Promise<"updated" | "not_found_or_forbidden" | "conflict">;
}
```

This example shows separating **reads**, **writes**, and scoped queries. Types like `VerifiedTenantScope` and `ApprovedDocumentPatch` must be constructed by trusted code and verified at runtime; they are **not security tokens** merely because of their names.

In a real system, whether a user can read a document may still depend on ACLs, sharing grants, state, and per-resource policy. The repository guarantees data boundaries; the application service makes business decisions and handles concurrency.

### 6.3. Composition Root Wires, Never Exposes to Clients

```ts
// apps/api/src/composition.ts -- structural example, not standalone runnable.
const store: DocumentReadStore = new PostgresScopedDocumentStore(
  databasePoolWithLimitedRole
);
const policy: DocumentPolicy = new DocumentPolicyImpl();
const documents = new DocumentApplicationService(store, policy);
const controller = new DocumentController(documents);

// Expose only controller to HTTP routing.
// Never expose databasePoolWithLimitedRole or raw repository to routes.
```

The **composition root** must import implementations to wire the system. Having dependencies permitted **only at assembly time** does not mean Domain or Notifications can freely import infrastructure.

Against a compromised process, DI interfaces do not stop arbitrary code from reaching other objects/credentials in the same process. Runtime DB, network, and secret restrictions remain necessary per the threat model.

## 7. Defining the Permitted Dependency Graph

Establish an explicit policy for **which module may know which module**. Example:

| Source module | Allowed to depend on | Forbidden direct dependencies |
| --- | --- | --- |
| `api-gateway` | Public application API, identity verifier contract | Private DB adapters, domain secrets |
| `documents-domain` | Approved pure value objects and contracts | HTTP, ORM, cloud SDKs, Notifications internals |
| `documents-application` | Documents domain, ports, public identity claims | Notifications DB, IAM admin client |
| `documents-infrastructure` | Documents ports, needed DB/queue adapters | UI code, admin-only APIs unless required |
| `notifications` | Notifications domain, Documents public contracts/events | Documents repositories/entities/secrets |
| `analytics` | Analytics contracts, approved events/datasets | Raw Documents DB by default |
| `composition-root` | Public contracts and adapters needed for wiring | Must not expose itself as an admin HTTP endpoint |
| `security-platform` | Controlled identity/crypto primitives and platform policy | Shared master secrets exported arbitrarily |

No single dependency direction fits every organization. What matters is that **every allowed edge is justified by purpose**, has an owner, and can be checked automatically.

### 7.1. Safer Dependency Graph

```mermaid
flowchart TD
    API["API Handlers"]
    DOC["Documents public application"]
    DD["Documents domain"]
    DP["Documents storage port"]
    DA["Documents DB adapter"]
    NOT["Notifications"]
    EVT["DocumentPublished contract"]
    BRO["Event adapter"]
    ID["Verified identity contract"]

    API --> DOC
    API --> ID
    DOC --> DD
    DOC --> DP
    DA -. "Implements" .-> DP
    DOC --> EVT
    BRO --> EVT
    NOT --> EVT
    NOT -. "Public API, narrow scope" .-> DOC
```

The graph does not display all runtime relationships. After designing the import graph, also map the **runtime call graph** covering network, principals, data ownership, IAM, and DB permissions to uncover paths the source graph omits.

### 7.2. Circular Dependencies Warrant Investigation

When `Documents → Notifications → Documents` occurs at the code level:

- Both modules know each other's internals and are hard to modify independently.
- Permissions and policies tend to scatter across hidden callbacks.
- Runtime call loops, repeated retries, and cascading failures easily emerge.
- It becomes unclear which module owns events, data, and permission decisions.

Resolution can involve extracting a **contract or domain event** into a small interface, or splitting use cases so one module emits events and another consumes them. Do not create a `shared` package dumping repositories, admin SDKs, and all entities just to break a graph cycle.

## 8. Import Rules and Package Boundaries in the Codebase

### 8.1. Separating Public API from Internal Implementation

Reference layout:

```text
packages/
  documents/
    src/
      public.ts
      domain/
      application/
      internal/
        postgres-repository.ts
        permissions.ts
  notifications/
    src/
      public.ts
      application/
      internal/
  contracts/
    src/
      document-published.ts
apps/
  api/
    src/
      composition.ts
      routes/
```

The `notifications` module should import from `@platform/documents/public` or approved contracts, never `../documents/src/internal/postgres-repository`.

### 8.2. Intentional Exports

```json
{
  "name": "@platform/documents",
  "private": true,
  "exports": {
    ".": "./dist/public.js",
    "./public": "./dist/public.js"
  },
  "types": "./dist/public.d.ts"
}
```

This is an example of **package exports for a built package**, which must be adapted to the compiler, module system, and tooling in use. It restricts subpaths importable by package name, yet **does not automatically block relative imports into source files** within the same repository.

Combine with:

- Static analysis/lint rules on module paths.
- Dependency graph checks or architecture tests in CI.
- Tool-appropriate build/package boundaries.
- Reviews of public export changes and infrastructure permissions.
- Runtime enforcement when compromised-process risks exceed what source-level rules can protect.

### 8.3. Dependency Graph Verification Example

This is **JavaScript pseudocode** for a CI step once a build tool provides normalized module-level edges. It does not depend on a specific linter.

```js
const allowed = new Map([
  ["api", new Set(["documents-public", "identity-public"])],
  ["documents-application", new Set(["documents-domain", "documents-port"])],
  ["documents-db-adapter", new Set(["documents-port", "db-driver"])],
  ["notifications", new Set(["document-event-contract", "email-port"])],
  ["composition", new Set([
    "documents-public", "documents-db-adapter",
    "notifications", "identity-public"
  ])]
]);

function validateEdges(edges) {
  const violations = [];
  for (const { from, to } of edges) {
    if (!allowed.get(from)?.has(to)) {
      violations.push(from + " -> " + to);
    }
  }
  if (violations.length > 0) {
    throw new Error("Forbidden module dependencies:\n" +
      violations.join("\n"));
  }
}

// Illustrative input; in CI, edges must come from an analyzer
// covering both imports and references per agreed repo model.
const edges = [
  { from: "api", to: "documents-public" },
  { from: "notifications", to: "document-event-contract" }
];
validateEdges(edges);
```

In actual deployment, define how tooling handles **re-exports, path aliases, dynamic imports, generated code, test-only dependencies, package-level edges, and monorepo workspace links**. A script scanning only static `import` statements can miss runtime paths or variants.

### 8.4. Do Not Add Unbounded Exceptions

A rule like `allow all internal imports for migration` gets code compiling while defeating layering. When an exception is genuinely needed:

1. Record the exact **dependency edge** temporarily permitted.
2. Who is the owner and who approved the risk?
3. Why can it not move to a public contract right away?
4. Does the exception have an expiration date and scope-guarding tests?
5. Is there a removal plan tied to measurable milestones?

Never let CI warnings turn into hundreds of permanently ignored violations.

## 9. Shared Libraries: Do Not Turn Common into a Shared Privilege Conduit

Creating a `shared` package is a common way to reduce code duplication. Yet shared packages easily become a dumping ground:

```text
shared/
  date-utils.ts
  string-utils.ts
  jwt-admin-signing-key.ts
  db-admin-client.ts
  all-tenants-repository.ts
  global-permissions.ts
```

When every module can import `shared/*`, security tools struggle to distinguish legitimate needs from high-privilege access.

### 9.1. Split by Nature and Privilege

- **Pure utilities:** date formatting, pure calculations, common input validation; minimal state and no credentials.
- **Public contracts:** minimal message schemas and interfaces, versioned and owned.
- **Security primitives:** wrappers around vetted algorithms/libraries; small API, never exposing master keys.
- **Privileged adapters:** DB admin, signing service, KMS operations, IAM mutation clients; restricted to authorized modules, never placed in common utils.
- **Composition/configuration:** assembly and environment resolution points; business modules must not import them to pull secrets.

If a module only needs to verify JWT signatures, it should depend on a **verifier contract and public keys per policy**, not import the token-issuing service holding the private key.

### 9.2. A "Security Module" Can Become a Centralized Compromise Point

A library standardizing auth, crypto, and auditing can be helpful. Yet if it contains a `runAsAdmin()` or `skipAuthorization()` helper or exports shared credentials, depending on it turns into a privilege escalation path.

Design APIs by **exposing minimal capabilities**, locking down dangerous configurations, using runtime-verified identities, and forbidding consumers from arbitrarily requesting high privileges.

## 10. Runtime Dependencies: Network and Service Identities Also Form a Graph

A codebase importing only proper contracts can still let one service call another's admin endpoint if the network is open and credentials are overly broad.

```mermaid
flowchart LR
    WEB["Web API<br/>authenticated principal"]
    DOC["Documents Service<br/>data owner"]
    NOT["Notifications<br/>notification scope"]
    KMS["Key Service<br/>per-workload policy"]
    DB[("Documents DB<br/>restricted role")]
    ADMIN["Admin Control Plane<br/>high privilege"]

    WEB -->|"document actions"| DOC
    DOC -->|"Scoped DB queries"| DB
    DOC -->|"Use key by purpose"| KMS
    DOC -->|"Minimal event"| NOT
    NOT -. "Not granted permission" .-> ADMIN
```

### 10.1. Every Runtime Edge Needs a Security Contract

| Attribute | Question |
| --- | --- |
| **Caller** | Which service actually calls, and where is workload identity verified? |
| **Destination** | Which endpoint/resource; are there unmapped admin paths? |
| **Authentication** | How are TLS/mTLS/tokens verified? |
| **Authorization** | Are action, audience, scope, tenant, resource, and state checked by the receiver? |
| **Data** | Which fields cross the wire; is there excess data/secrets? |
| **Failure mode** | If destination times out/is unavailable, does caller skip AuthZ or return raw data? |
| **Availability** | Can retries/circuit breakers exhaust resources or duplicate sensitive actions? |
| **Audit** | Can actor, executor, and outcome be attributed? |
| **Owner/version** | Who manages the contract, versioning, and permission changes? |

**Network segmentation** restricts connectivity, yet does not replace application authorization. An mTLS-authenticated endpoint can still return the wrong tenant if the backend trusts `tenantId` from the payload.

### 10.2. Do Not Let Services Modify Their Own Boundaries

Sometimes teams give an app permission to edit IAM/RBAC, broker ACLs, or NetworkPolicies so it can auto-"register dependencies" on startup. That lets RCE in the app turn a runtime dependency into arbitrary privilege expansion.

Operations altering security boundaries belong to a **privileged control plane/automation** with review and audit; application runtime holds only permission to use approved dependencies. This combines layering with separation of duties.

## 11. Data Ownership: The Most Dangerous Dependency May Be a Shared Table

Suppose Notifications imports only a public event contract, yet receives a shared database password with `SELECT` on all Documents tables. The source-code graph passes checks, yet data boundaries **are still broken** if Notifications is compromised.

### 11.1. Three Data Interaction Models

| Model | Benefits | Risks/trade-offs |
| --- | --- | --- |
| Module B queries Module A's tables directly | Fast, fewer runtime calls | Bypasses A's policy, couples to schema, hard to audit per action |
| Module B calls an API owned by A | A controls policy and DTOs | Adds latency, requires handling outages and protecting service-to-service calls |
| Module A emits classified events/datasets | B avoids querying A on every action | Event retention/replay, stale data, ACLs, and schema versioning |

The goal is not forcing every query over HTTP. Inside a **modular monolith**, data access can still be in-process method calls, provided access goes through proper use cases/ports paired with DB privilege limits where the threat model demands.

### 11.2. SQL Example: Scoping in the Repository

```sql
SELECT document_id, title, publication_status
FROM documents
WHERE tenant_id = :verified_tenant_id
  AND document_id = :requested_document_id
LIMIT 1;
```

`:verified_tenant_id` must come from verified context, never a client-declared query param. If Documents must check permissions per user/document, the tenant filter is **necessary but may be insufficient**. The service must verify ACLs and state appropriately.

### 11.3. Row-Level Security and Its Limits

In databases supporting RLS, policies reduce risk from queries missing tenant scope. Still, examine:

- Does the app's DB role have `BYPASSRLS` or table ownership bypassing policies unexpectedly?
- Is tenant context set from a trusted source within the right transaction, avoiding context leaks across connection pools?
- Could an RCE-compromised process set tenant context itself and run arbitrary SQL?
- Are there maintenance, export, backup, or analytics paths using privileged roles?

RLS strengthens defense yet **does not turn processes sharing one DB account into absolute isolated compartments**. Where stronger isolation is required, consider separate roles/schemas, separate data services, or appropriate data partitioning.

## 12. Overlooked Bypass Paths

| Bypass path | Uncontrolled dependency | Possible outcome |
| --- | --- | --- |
| **Search index** | Notifications/Analytics read index containing all documents | Leaks titles, snippets, or unauthorized metadata |
| **Shared cache** | Cache key lacks actor/tenant or skips permission check on hit | Returns another user/tenant's data |
| **Event broker** | New consumer subscribed to all topics | Receives unnecessary data or historical replays |
| **DLQ/observability** | Full payloads sent to shared debug store | Sensitive content appears outside owning module |
| **Object storage** | Worker holds credentials reading any bucket/path | Bypasses Documents API via direct storage links |
| **Batch export** | Background job uses global repository/query | Exports data outside requester's scope |
| **Signed URL** | Overly broad link or long TTL | Data stays downloadable even after user permissions change |
| **Admin/maintenance CLI** | Directly imports privileged adapters | Operators have unaudited bypass paths |
| **Feature flag** | Config temporarily skips AuthZ | A config change turns public API into full-access path |

Checking the import graph alone does not prove these paths are closed. Inspect **the entire data journey** from origin to storage, caches, logs, and consumers.

## 13. Third-Party Dependencies and Supply-Chain Boundaries

Limiting dependencies includes external libraries, SDKs, and build tools. A package running inside Document Service typically inherits **Document Service's process privileges**; the OS does not automatically sandbox a package merely because it is a "library."

### 13.1. Questions When Adding a Package

1. Is the new dependency genuinely needed, or does a standard primitive already suffice?
2. Are the package and transitive dependencies actively maintained with security updates?
3. Does it run code at **build/install time** or fetch dynamic code/resources at runtime?
4. Does it demand network, filesystem, credentials, or cloud rights beyond its task?
5. If compromised, which data and secrets inside the process could it access?
6. Can untrusted parsers/code be moved to a sandbox or narrow-privilege worker?
7. Are lockfiles, version pinning/update workflows, provenance/artifact checks, and vulnerability scanning in place?
8. When upgrading versions, do tests detect API, permission, and fail-open regressions?

Never conclude "a small package is safe" or "a popular project needs no review." **Fewer packages** can reduce surface area, yet security also depends on quality, maintenance, and the privileges granted to each package.

### 13.2. Separating Parsers from Credential-Holding Logic

A module accepting PDFs or images has a wide parser surface. Rather than running that library inside an API holding sessions, signing keys, and broad DB credentials, offload parsing to a worker/sandbox with narrow identity, data, quotas, and egress.

Note: a sandbox does not make a parser infallible; it aims to **limit blast radius** if the dependency is exploited. Do not mount the main API's credentials inside the sandbox and claim risk is isolated.

### 13.3. Dependencies in the Build Pipeline

Package managers, compiler plugins, CI actions, and build scripts are also dependencies capable of executing code in build environments. If a build job holds production deploy credentials or signing keys unnecessarily, a malicious package can steal them.

Separate builds, artifact signing, releases, and IAM; issue just-in-time/task-scoped credentials and restrict runner environments and dependency privileges. A development-only library can still be a supply-chain vector if builds execute its code.

## 14. Evolving Modules Without Breaking Contracts

Limiting dependencies requires a contract-evolution strategy. One module may have ten consumers depending on its public API; careless changes can invite policy bypasses for "quick compatibility."

### 14.1. Contract Versioning and Compatibility

| Change | Risk | Control |
| --- | --- | --- |
| Adding sensitive fields to entity | Consumers leak extra fields if spreading objects | DTO allowlists and schema reviews |
| Adding `admin` scope to token | Legacy consumers gain unintended broad rights | Specific audience/action/resource, compatibility tests |
| Renaming API or event | Consumers fail and fall back to DB path | Version contracts, migrate, and disable bypass paths |
| Changing `NOT_FOUND` error semantics | Consumers mishandle permission states | Contract tests, fail-secure rules |
| Adding retry/callback paths | Duplicate actions or runtime call loops | Idempotency, timeouts, retry budgets, and tracing |
| Transferring table ownership | Two modules write the same record | Ownership migration plan, DB permissions, consistency |
| Swapping auth/crypto library | Alters token verification or error handling | Regression/negative tests aligned with threat model |

When retiring an old contract, inventory remaining callers, verify permissions, and block unauthorized legacy calls. **Do not keep weak endpoints alive indefinitely just to avoid updating one consumer.**

### 14.2. Consumer-Driven Contract Tests

A consumer can verify both the fields it needs and the fields it **must never receive**:

- Notifications receives `recipientEmail`, `templateId`, never `documentBody` or `accessToken`.
- Analytics receives only approved metrics, never full user profiles.
- Preview Worker fetches documents only under a valid job grant.
- Client SDKs are never exposed a `getAllTenants()` method.

Contract tests must also check **authorization**, not only schema matching. A valid-JSON response returning another tenant's data remains a critical security bug.

## 15. Dependency Availability: Do Not Break Permissions When a Module Fails

Splitting modules often introduces network calls, bringing more failure states. A major risk is designing fallbacks for availability that weaken permission boundaries.

| Dependency failure | Safe behavior that can be applied | Anti-pattern |
| --- | --- | --- |
| Identity verifier unavailable | Do not authenticate new requests using self-declared data | Temporarily accept any `X-User-Id` |
| Documents policy fails | Do not issue new read/export access without proof | Call unscoped repository directly |
| Public contract times out | Bounded retry or explicit error | Switch to DB admin credential |
| Broker unavailable | Write durable outbox/queue if design permits | Skip permission check and email raw entity directly |
| KMS refuses decryption | Do not return unverified data or plaintext fallback | Read unencrypted file from temp directory |
| Cache empty or stale | Recompute via permission-checked path | Serve global cache to every user |
| Data API missing data | Return appropriate error or state without widening scope | Query `SELECT *` "just to find it" |
| Deploy policy fails | Do not loosen IAM/NetworkPolicy outside standards | Open all egress and attach admin role |

**Fail securely** does not mean shutting down every service. Public features or ones independent of a failed policy can continue. However, alternate paths **must never hold broader permissions** than the standard path.

### 15.1. Retries Are Also a Dependency

Unbounded retries can trigger **cascading failures** when a downstream module slows down. For actions creating records, transferring funds, or sending notifications, retries can duplicate effects without idempotency.

Classify retryable errors and establish timeouts/budgets, correlation IDs, backoff, and idempotency keys per function. Never treat an AuthZ denial as a transient network error and retry with an admin credential.

## 16. Measuring Coupling and Compromise Scope

Do not evaluate architecture solely by "module count" or "folder depth." Suggested metrics:

| Metric | What to understand |
| --- | --- |
| Policy-violating import edges | Is any module using another module's internal implementation? |
| Consumer count of privileged adapters | Which places can operate on high-privilege DB/KMS/IAM? |
| Modules sharing credentials | Can one module be revoked independently or must the whole system rotate? |
| Public APIs returning raw entities | Is data scoped by use case? |
| Cross-module DB reads/writes | Does the owning module still fully control its data? |
| Runtime calls lacking workload identity | Are callers trusted merely for being on the internal network? |
| Unreviewed transitive dependencies | Is the supply-chain surface controlled? |
| Circular dependencies | Are ownership and policies fragmented? |
| Outage propagation | Can one module failure trigger retry storms or fail-open elsewhere? |
| Drift between intended and live graph | Have deployments, IAM, brokers, or service meshes changed unapproved? |

Evaluate metrics by risk. One new edge to a vetted cryptographic library behind a narrow API may be valid; a single edge to `AdminRepository` can be far riskier than ten pure-computation edges.

## 17. Architecture Testing and Runtime Security Testing

A strong test suite must prove **two independent things**:

1. The module graph complies with policy at build time.
2. Live identities, data, and connections disallow detours at runtime.

### 17.1. Testing Matrix

| Category | Scenario | Expected outcome |
| --- | --- | --- |
| **Import boundary** | Notifications imports Documents internal repository | Rejected by CI/lint/build policy |
| **Dependency direction** | Domain imports HTTP controller or ORM adapter | Architecture test fails |
| **Cyclic dependency** | Cycle Documents → Notifications → Documents added | Detected and reviewed/rejected per policy |
| **Public API** | Consumer calls Documents only via approved contract | Build/integration test passes |
| **Excessive fields** | `secret` field added to source entity | Notification DTO/event does not auto-leak new field |
| **Service AuthZ** | Tenant A user calls API for Tenant B document | Denied |
| **Direct DB bypass** | Notifications uses real identity to try reading Documents DB | DB/Data API denies |
| **Runtime network** | Notifications calls unnecessary admin/control plane | Network/endpoint denies |
| **Secret boundary** | Preview Worker tries reading signing key or provider admin key | IAM/KMS denies |
| **Event subscription** | Consumer lacking ACL subscribes to sensitive topic | Broker denies |
| **Cache/search** | User with different permissions accesses old results | Returns no out-of-scope data |
| **Outage** | Documents policy/API unavailable | Does not fall back to full-privilege repository |
| **Supply chain** | New library appears or alters install/build privileges | Detected by review/CI process |
| **Drift** | Manifest grants extra service account/volume/DB role | CI/admission or monitoring flags policy drift |
| **Positive path** | Valid document publish sends notification | Works without broad DB privileges |

### 17.2. Testing Modules via Deliberate "Control-Removal" Mutations

In an authorized test environment, perform **mutation testing**:

1. Temporarily remove the tenant filter in a repository adapter.
2. Confirm integration/security tests catch cross-tenant access.
3. Temporarily import an internal repository from Notifications.
4. Confirm architecture rules report a violation.
5. Add a sensitive field to `DocumentEntity`.
6. Confirm DTO tests block that field from crossing the public contract.

Never run penetration tests, delete data, or alter policies outside authorized scope. The goal is proving **invariants are actively tested**, not merely documented.

### 17.3. A Test Can Pass Falsely ("False Green")

A unit test for `DocumentPolicy.canRead()` properly returns `false`, yet Notifications never calls policy because it uses a direct SQL path. Add **end-to-end tests** using Notifications' real workload identity attempting to reach Documents' data API/DB; expect rejection at **the enforcement point**.

Import rules catch programming mistakes; runtime tests catch overly broad deployment permissions. Both types complement rather than replace each other.

## 18. Process for Reviewing a New Dependency

Before approving a pull request introducing an inter-module dependency, ask:

1. **Purpose:** what data/capability does the new use case need; does an existing public contract cover it?
2. **Ownership:** which module owns the related policy and assets?
3. **Direction:** does this edge originate from an appropriate layer or break Domain → Port direction?
4. **Data:** are raw entities, secrets, customer info, or unnecessary metadata passed?
5. **Privileges:** does it grant new IAM/DB roles, signing keys, secrets, or egress?
6. **Bypass paths:** can the consumer directly call another repository, object store, admin API, or broker?
7. **Failures:** if the target module fails, does the caller have an unsafe fallback?
8. **Evolution:** is the contract versioned with a consumer migration plan?
9. **Verification:** do architecture tests, contract tests, negative authorization tests, and runtime permission tests exist?
10. **Operations:** who can modify dependency rules, IAM, and admission controls; is there independent audit/approval?

### 18.1. Condensed Policy Template

```yaml
# Design example: NOT configuration for a specific tool.
dependencyPolicy:
  sourceModule: notifications
  allowedTarget: documents-public
  purpose: "Fetch notification content for verified jobs"
  forbiddenTargets:
    - documents-internal
    - documents-db-admin
    - identity-signing-keys
  runtime:
    identity: notifications-prod
    audience: documents-api
    actions:
      - notification-details:read
  data:
    allowedFields:
      - recipientEmail
      - templateId
      - documentTitle
  owner: documents-team
  reviewRequired: true
```

This example expresses **policy intent** and does not enforce anything by itself. Translate it into rules for dependency tools, IAM, API authorization, network policies, and tests; never mistake a YAML file for a protected system.

## 19. Migrating from a Cross-Coupled Modular Monolith

Legacy systems often accumulate cross-dependencies, shared DBs, and common utils. Avoid trying to remove every edge in a single sweeping change before understanding impacts.

### 19.1. Practical Phases

**Step 1 — Map current state.** Build the import graph, runtime call graph, data ownership map, secret consumers, and DB roles. Flag high-privilege paths, sensitive data, and unowned dependencies.

**Step 2 — Pick priority boundaries.** For example, Documents owns documents, Notifications knows only notifications; block new internal dependencies and stop granting full-privilege DB credentials to new consumers.

**Step 3 — Create small public contracts.** Design per-use-case APIs/events/ports with minimal data and explicit authorization policies. Write tests proving valid behavior and cross-tenant/out-of-scope rejection.

**Step 4 — Replace cross-access paths.** Migrate consumers one by one from raw repositories/direct imports to public use cases. For shared DBs, split roles or route data access through the policy-enforcing owner.

**Step 5 — Separate credentials and privileges.** Issue dedicated workload identities, narrow network, secrets, and DB grants, and verify no runtime path skips the new contract.

**Step 6 — Automate enforcement.** Enable architecture rules in CI and protect policies via deployment/admission controls; remaining exceptions carry owners, deadlines, and closure plans.

**Step 7 — Retire legacy paths.** Remove unnecessary public exports and legacy adapters; revoke old shared credentials at enforcement points after verifying all consumers migrated.

**Step 8 — Monitor drift.** Reconcile live production state, track dependency violations, and test after configuration changes.

### 19.2. Preventing "Security Regression" During Migration

During transition, both old and new APIs may need to coexist. Never leave the old API with unrestricted privileges out of fear of breaking clients. Set deadlines, log audits, restrict sources/permissions, and verify **zero remaining old consumers** before shutting down.

If a phase fails, rollbacks must preserve security invariants. Never open DB permissions or enable `skipAuthorization` merely for backward compatibility.

## 20. Practical Scenario: Adding Notifications for Confidential Documents

### 20.1. Current State

```text
MONOREPO
  modules/documents/
    application/document-service.ts
    internal/repository.ts
    internal/authorization.ts
  modules/notifications/
    notification-service.ts
  modules/identity/
    signing-key.ts
  shared/
    db-admin.ts
    utils.ts

Runtime:
  documents and notifications share DB_USER=app_shared.
  DB user has SELECT on all tenants and UPDATE on documents table.
  Notifications can call /admin/reindex API over internal network.
  Event DocumentPublished includes full DocumentEntity.

New requirement:
  When a document is published, email title and authorized link.

Proposed pull request:
  notifications imports documents/internal/repository
  notifications imports shared/db-admin
  notifications reads DocumentEntity then sends email
  If Documents API times out, fall back to direct SQL query
```

### 20.2. Tasks

1. Identify at least **six unnecessary dependencies or privileges**, classifying build-time, runtime, data, and authority.
2. Draw the target architecture with public Documents contract, Notifications, event broker, identity verifier, data boundaries, and audit.
3. Design a `NotificationDetails` DTO holding only necessary fields; explain why the entire `DocumentEntity` should not be sent.
4. Define module ownership, dependency direction, and at least three forbidden import edges.
5. Propose how to replace `app_shared` or compensating controls if DB roles cannot be split immediately.
6. Specify failure policy when Documents API errors so Notifications **cannot** read data via a high-privilege path.
7. Write at least **five negative tests** and two positive tests covering both CI and runtime.
8. Create a rollout plan revoking direct DB access, with boundary-preserving rollback and monitoring metrics.

### 20.3. Reference Guide

**Risks:** importing internal repository; shared DB admin client; event carrying raw entity; Notifications using all-tenant DB role; network permitting admin API calls; SQL fallback during outages; if the module holds access to Identity's signing key, that adds critical privilege risk.

**Design:** Documents owns document data and policy. It emits a minimal state event. Notifications authenticates with its own identity, receives a narrowly scoped job, and calls only Documents' public API to fetch recipient/title/link per policy. Data/API verifies tenant, resource, expiration, and job validity. Broker ACLs protect events; Notifications holds zero DB rights on Documents or admin endpoints.

**Test suite:** CI blocks internal imports; Tenant A cannot fetch Tenant B notification details; unauthorized consumers cannot subscribe to topic; Notifications cannot directly read DB; API error never triggers admin query; adding a sensitive field to event payload does not auto-expose it; valid notifications still send; expired job permissions are denied.

**Remaining limits:** if API and Notifications run in the same process with global DB rights, source boundaries cannot prevent RCE; evaluate runtime isolation and DB privileges matching the threat model.

## 21. Sample Architecture Decision Record (ADR)

```text
ADR-068: Limiting Dependencies Between Documents and Notifications

Context:
- Documents holds multi-tenant document data and access policies.
- Notifications needs only minimal data to send emails.
- Legacy code imports repositories and uses a shared DB role, creating bypass paths.

Decision:
- Documents is the data/policy owner for documents.
- Notifications depends only on approved public contracts and events.
- Notifications cannot import Documents internals/DB adapters.
- Domain does not depend on frameworks, ORMs, or cloud implementations.
- Data API verifies job, tenant, resource, action, and expiry at receiver.
- Modules receive only minimal DTOs/events per purpose.
- Separate workload identities and DB roles by function; reduce shared secrets.
- Enforce architecture rules in CI, negative tests, and runtime permission tests.
- Error paths never fall back to admin DB or skip AuthZ.

Alternatives considered:
- Keep direct repository access and rely solely on code review.
- Create a shared util holding all repositories to reduce import count.
- Create a narrowly scoped public Documents API or contract.

Rationale:
- A compromised consumer must not automatically hold permission to read all data.
- Use-case and ownership boundaries enable safe inspection, auditing, and change.

Trade-offs:
- Adds public contracts, policy tests, adapters, and runtime dependencies.
- Must handle retries, idempotency, and outages without opening new privileges.
- Migrating schemas and DB roles must proceed in phases.

Verification:
- Cross-internal imports rejected by CI.
- Notification payloads omit unnecessary content or secrets.
- Notifications identity cannot directly read Documents DB/admin API.
- Wrong tenant, wrong job, expired, or unauthorized requests rejected by Data API.
- Documents outage never becomes a global DB query.
- Valid publishing and notification delivery still succeed.

Residual risks:
- In-process RCE can bypass code boundaries if runtime privileges are broad.
- Shared infrastructure like IdP, DB, and CI still centralize risk;
  require least privilege, separation of duties, and monitoring.
```

## 22. Pre-Deployment Checklist

- [ ] Module owners for data, policies, contracts, and sensitive assets are identified.
- [ ] Both code dependency graph and runtime call graph exist with clear trust scopes.
- [ ] Import rules restrict internals and dependency direction rather than relying on convention alone.
- [ ] Domain/use cases depend on small contracts; frameworks/DBs/SDKs sit in appropriate adapters.
- [ ] Composition root only wires implementations and exposes no high-privilege path to clients.
- [ ] Modules expose only needed public APIs/DTOs/events without exporting raw entities or admin clients.
- [ ] Shared packages do not supply master secrets, IAM admin, or global repositories.
- [ ] Circular dependencies are eliminated or carry explicit justification and controls.
- [ ] Service-to-service calls verify caller, audience, scope, tenant, resource, and action.
- [ ] No consuming service needs unapproved direct access to an owning module's database.
- [ ] DB roles, NetworkPolicies, secrets, and workload identities are scoped per task.
- [ ] Events, search, caches, logs, object storage, and batch exports create no bypass paths.
- [ ] Third-party and transitive dependencies have selection, patching, pinning, and review processes.
- [ ] Build, release, and runtime avoid sharing unnecessary high-privilege credentials.
- [ ] When dependencies fail, there is no fallback to broad access or skipped AuthZ.
- [ ] Retries, timeouts, circuit breakers, and idempotency are designed for the new flow.
- [ ] Public contract changes include versioning/compatibility tests and legacy retirement plans.
- [ ] CI enforces architecture rules; exceptions carry owners, scope, and expiration.
- [ ] Negative tests across data boundaries, APIs, IAM, networks, and import graphs pass.
- [ ] Compromising one component was simulated to assess blast radius rather than just reading diagrams.
- [ ] Post-deploy checks watch for drift in DB/IAM permissions, runtime service identities, and live dependencies.
- [ ] Decisions, trade-offs, and residual limitations are recorded in an ADR.

## 23. Self-Assessment Questions

1. How does "limiting dependencies" differ from merely reducing the number of `import` statements?
2. Why is Notifications importing Documents' repository a security problem, not just a maintainability problem?
3. How should dependency direction be organized among domain, use cases, ports, and adapters?
4. Is the composition root allowed to import infrastructure adapters? Why?
5. Are TypeScript interfaces or DTOs sufficient to defend against in-process RCE?
6. Why does a public API named `getAll()` fail need-to-know more easily than per-use-case contracts?
7. With proper source-code boundaries but an all-powerful shared DB account, what remains dangerous?
8. How can an event broker become a bypass path even when public APIs check permissions well?
9. Why do circular dependencies and over-privileged shared utils create common compromise points?
10. When Documents API times out, why must Notifications never fall back to admin DB?
11. How can CI catch illegal imports while runtime privileges are still verified separately?
12. How can transitive libraries affect module security even when not directly imported?
13. How does a well-versioned contract reduce risks when migrating permissions and data?
14. If extracting Documents into a standalone service, what additional identity, network, data, and outage issues must be evaluated?

**Takeaway:** **Limiting dependencies between modules limits the paths through which a component can know, call, control, or access things outside its task.** Use layering and public contracts to define boundaries; ports/adapters to separate details from business logic; and ownership plus receiver-side checks to protect data. Simultaneously control shared credentials, DBs, brokers, caches, CI, and third-party dependencies at runtime. Only when both the source graph **and** effective permissions are verified does modularity help reduce attack surface and blast radius when a component fails.
