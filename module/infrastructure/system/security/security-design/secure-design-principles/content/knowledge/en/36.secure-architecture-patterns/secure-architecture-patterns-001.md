# Layered architecture: Designing secure layered architectures

## 1. From multi-layer diagrams to a truly secure system

An invoice management application is divided into a web UI, API, business logic, and database. The architect draws separate boxes and specifies that the UI must not connect directly to the database. However, the API has an endpoint that accepts an `invoice_id` parameter and returns the corresponding invoice without checking which organization owns that invoice. A user from tenant A changes `invoice_id` to read tenant B's data. The system "has multiple layers," yet still leaks data.

The issue here is not a lack of boxes in the diagram, but a lack of **security invariants and controls where data crosses trust boundaries**. Layered architecture provides organization and control points, but the number of layers alone does not automatically create security.

**Layered architecture** organizes a system into groups of responsibilities with clear interaction contracts and dependency rules. From a secure design perspective, layered architecture helps to:

- Narrow the access paths to data and privileged capabilities.
- Validate inputs at the boundary, enforce access control at the point of execution, and maintain business invariants.
- Separate components exposed to untrusted data from components that store data and execute privileges.
- Apply **least privilege**, **secure defaults**, **defense in depth**, and **fail-secure error handling**.
- Show where data, identities, and decisions transition between trust domains.
- Enable architectural review, independent testing, and controlled evolution of each layer.

This lesson belongs to the **Secure architecture patterns** chapter of the **Secure Design Principles** module. The focus is not merely on multi-tier coding conventions, but on how to use layered architecture to protect confidentiality, integrity, availability, and auditability.

### Learning outcomes

After this lesson, learners can:

1. Distinguish between logical layered architecture, multi-tier deployment, and defense in depth.
2. Define the security responsibilities of presentation, application, domain, persistence, and infrastructure.
3. Identify trust boundaries, bypass paths, and dependencies pointing in the wrong direction.
4. Design authentication, authorization, data processing, error handling, and audit flows across layers.
5. Evaluate trade-offs among layered models, modular monoliths, microservices, and performance.
6. Establish invariants, tests, and review criteria for a system handling sensitive data.

## 2. Concepts to distinguish

| Concept | Meaning | Common misconception |
| --- | --- | --- |
| **Logical layer** | Grouping code by responsibility and dependency interfaces | Does not automatically mean a separate network or independent process |
| **Physical tier** | Separate process, server, subnet, cluster, or deployed service | Having multiple tiers does not guarantee least privilege |
| **Defense in depth** | Multiple controls protecting assets that are relatively independent | Adding another proxy layer does not automatically add an effective barrier |
| **Trust boundary** | Where the trust level, principal, privilege, or data domain changes | Does not necessarily align with code folder boundaries or VPCs |
| **Port/adapter** | Logical contract and adapter to external services/infrastructure | An adapter does not automatically guarantee that external results are trustworthy |
| **Policy enforcement point** | Where access decisions are checked and enforced | Hiding a button in the UI is not an enforcement point |
| **Policy decision point** | Where policies are evaluated based on identity, action, resource, and context | Decisions are only valid within the verified scope |

**Layered** and **n-tier** are often used closely together but are not identical: a monolith application can have multiple logical layers in a single process; a distributed system with many services may have disorganized code without clear business boundaries.

Key takeaway: **security controls must be enforced at the appropriate boundaries, regardless of whether the layers reside in the same process or different processes**.

## 3. Typical layers and responsibilities

A reference model consists of five areas of responsibility; names and the number of layers may vary by product.

| Layer | Primary function | Typical security responsibilities |
| --- | --- | --- |
| **Presentation / ingress** | HTTP, UI, API gateway, BFF, request handling | TLS, size limits, format validation, CSRF/CORS where appropriate, no internal error leakage |
| **Application / use case** | Orchestrating a task and business transaction | Context verification, action/resource authorization, replay protection, idempotency, audit |
| **Domain / business rules** | Core rules and invariants | Rejecting invalid states, business-semantic permission checks, state transition conditions |
| **Persistence / data access** | Repositories, queries, transactions, storage mappings | Parameterized queries, tenant scoping, DB privilege restrictions, transactions, and query controls |
| **Infrastructure / adapters** | IdP, KMS, payment, queue, object storage, email | Provenance verification, connection security, secret handling, timeouts, retries, handling failing dependencies |

Some systems separate domain and application, while others combine them under a business layer. Cross-cutting components such as logging, metrics, audit, authentication, and secrets are not a reason to create a single "security layer" and drop protections in the remaining layers.

### Basic flow diagram

~~~mermaid
flowchart TD
    User["Browser / Mobile / Partner"] --> Ingress["Ingress: TLS, routing, request limits"]
    Ingress --> API["Presentation: controller / API adapter"]
    API --> App["Application: use case + authorization"]
    App --> Domain["Domain: business invariants"]
    App --> Ports["Ports: repository, identity, KMS, audit"]
    Ports --> DB["Database adapter + DB policy"]
    Ports --> External["External services"]
    DB --> Store[("Data store")]
    External --> Partner["IdP / KMS / Payment"]
~~~

The arrows represent conceptual processing paths, not a list of permitted calls in every architecture. **A controller must not receive direct access to all database tables simply because it runs in the same process as the repository**.

## 4. Dependency rules and protecting the business core

An architecture that is easy to control typically applies the idea: outer components depend on contracts in the core; the business core does not need to understand details of HTTP, ORM, frameworks, cloud providers, or secret managers.

Example:

~~~text
HTTP Controller  --->  CreateInvoiceUseCase  --->  Invoice domain
                              |
                              +---> InvoiceRepository interface
                              +---> Authorization interface
                              +---> AuditSink interface

PostgresInvoiceRepository ---> InvoiceRepository interface
PolicyServiceAdapter     ---> Authorization interface
AuditOutboxAdapter       ---> AuditSink interface
~~~

This is a model illustrating dependency inversion; not every application is required to use the exact same interface names or count.

**Security benefits:**

- Domain rules can be tested without needing to trust data from the web.
- Data adapters do not make ad-hoc authorization decisions per endpoint.
- Providers can be swapped while preserving contracts for authentication, integrity, and errors.
- Paths that mutate data are traced from clearly named use cases.
- When a layer changes, contract tests can detect bypassed controls.

**Warning:** do not design an overly generic interface such as `execute_any_sql(sql)` or `perform_any_action(role)` and let controllers call it arbitrarily. Improper abstraction can create broader privilege bypass paths than the original architecture.

## 5. Layer boundaries are not always trust boundaries

Distinguish two questions:

- **Code design boundary:** which layer is responsible for receiving requests, computing, and storing data?
- **Trust level boundary:** which component is operating with a different identity, privilege, key, or data protection level?

A user and a controller are separated by a significant boundary. A controller and an application service may run in the same process, yet data ingested from requests must still undergo verification. Placing the API and database in separate subnets adds a network boundary, but does not replace backend authorization.

~~~mermaid
flowchart LR
    subgraph U["Directly untrusted zone"]
      Browser["Browser / Third-party client"]
    end
    subgraph S["Application zone"]
      Edge["Ingress / BFF"]
      App["Use case + policy enforcement"]
      Domain["Domain invariants"]
    end
    subgraph D["Restricted data zone"]
      DB["DB / RLS / Storage"]
    end
    subgraph X["External domain"]
      IdP["IdP"]
      KMS["KMS"]
    end
    Browser -->|"TLS + untrusted request"| Edge
    Edge -->|"Authenticated context"| App
    App --> Domain
    App -->|"Scoped service identity"| DB
    App -->|"Verified protocol"| IdP
    App -->|"Authorized cryptographic operation"| KMS
~~~

### Questions that must be answered at each boundary

1. **Who is calling?** Where are the principal, tenant, audience, session, and service identity established?
2. **What is requested?** Action, resource, data classification, and business objective?
3. **Which sources are trusted?** Which information comes from the client, an internal database, or a verified provider?
4. **What permissions are granted?** Level, duration, and scope?
5. **What happens when evidence is missing?** Deny, pending, or an approved degraded mode?
6. **Who can verify it?** Audit, traces, and conditions to detect bypasses?

The principle is **not to elevate trust merely because data has passed through a layer**. For example, a `tenant_id` field sent by a client remains untrusted input even after a controller converts it into a typed DTO.

## 6. Do not equate software layers with defense in depth

A request path may pass through an API gateway, controller, service, and repository, but if all of them share a single `isAuthenticated` check and allow everyone to read every invoice, the layers do not create meaningful additional security barriers.

**Defense in depth** is meaningful when each control mitigates a specific risk and does not fail from the same predictable single cause.

Example of protecting an invoice read operation:

| Control point | Risk addressed | Does not replace |
| --- | --- | --- |
| WAF / gateway | Abnormal traffic, size/rate limits | Business authorization |
| Authentication middleware | Missing identity, invalid or expired token | Permission on a specific invoice |
| Use case authorization | Is the actor allowed to view an invoice belonging to that tenant? | DB-level enforcement and accurate data |
| Domain checks | Is the invoice locked, deleted, or subject to special conditions? | Authentication |
| Repository scope | Query only reads within the permitted tenant and scope | Business policy checks |
| Database role/RLS | Limits impact when an application query is flawed | Determining the actor and correct policy |
| Audit/monitoring | Access tracing, abuse detection | Proactive denial mechanisms |

There is no need to duplicate the exact same check inside every function. Instead, allocate responsibilities clearly and enforce protection at **non-bypassable enforcement points** backed by a consistent policy source.

## 7. Presentation layer: treat requests as untrusted data

Presentation is responsible for translating from an external protocol into a valid business command. It needs to verify the **syntax and shape** of the request, but must not unilaterally assert that the actor has permissions on a resource.

### Appropriate controls at the boundary

- Verify TLS and protocol security configurations as required.
- Limit body size, headers, field counts, processing time, and request rate.
- Parse input against a schema with type, length, and format constraints.
- For browsers and cookies, apply CSRF protection where appropriate; CORS is a browser mechanism, **not authorization**.
- Normalize URLs/paths and prevent request smuggling or header confusion across proxy chains.
- Do not rely on `X-User` or `X-Tenant` headers from clients unless verified and set by a trusted component.
- Return errors that do not disclose stack traces, tokens, secrets, or another user's resource information.
- Distinguish format errors, unauthenticated requests, denied access, business conflicts, and unavailable dependencies.

A BFF (backend-for-frontend) can aggregate UI requests, but it is not an absolute shield: mobile apps, webhooks, or scripts can still call published endpoints directly. Use cases and data layers must enforce their own policies.

### Example DTO as a format boundary

~~~typescript
type InvoiceQuery = {
  invoiceId: string;
};

function parseInvoiceQuery(raw: unknown): InvoiceQuery {
  // Illustration: a real schema validator checks object shape,
  // length, and ID format, not just type casting.
  return validatedInvoiceQuery(raw);
}
~~~

**Input that is valid in format is not necessarily authorized.** `invoiceId` in the DTO could still point to another tenant's invoice.

## 8. Application layer: the use case is the action boundary

The application layer orchestrates a meaningful business operation, such as `ViewInvoice`, `ApproveRefund`, `GrantMemberAccess`, or `ExportCustomers`. Here it is necessary to bind:

1. The authenticated actor and session assurance level.
2. A specifically named action rather than an overly broad permission.
3. The resource loaded from a trusted source and the tenant determined by domain data.
4. Authorization policies applied at the right time and in the proper scope.
5. Transactions, idempotency, error states, and audit obligations.
6. Response handling that avoids leaking data before permission is granted.

A generically named method like `getAllRecords()` makes it hard for callers to understand the permission scope. Specific use cases like `listInvoicesForTenant(actor, tenant)` or `exportAuthorizedInvoices(request)` clarify intent and make testing easier.

### Do not place all policies solely in controllers

When policies reside only in controllers, a scheduled job, message consumer, or GraphQL resolver might call a repository without passing through the controls. Authorization should be a **mandatory contract of the use case or a managed policy enforcement point**, and every entry path (HTTP, queue, CLI, internal) must use the same contract.

However, do not check permissions twice under different contexts and treat the result as permanently guaranteed. In a long-running operation, changes to permissions, data state, or policy version can cause TOCTOU. Rules are needed for when to re-evaluate within a transaction or at commit time.

## 9. Domain layer: business invariants are also security invariants

The domain layer models **what is allowed to happen to an entity**, decoupled from HTTP or SQL. A system with perfect authentication can still be abused if the domain allows invalid state transitions.

Examples:

- Do not transition an order from `canceled` to `shipped` without valid business grounds.
- Do not refund more than the collected amount or refund the same transaction repeatedly.
- Do not reassign an invoice to another tenant via a simple field-edit operation.
- Do not transfer data ownership to a principal that does not satisfy policy.
- Do not issue documents already marked archival-only.

### Domain invariants must not rely on UI state

~~~typescript
type PaymentState = "pending" | "paid" | "failed" | "refunded";

class Invoice {
  constructor(
    public readonly id: string,
    public readonly tenantId: string,
    private state: PaymentState,
    private paidMinorUnits: bigint
  ) {}

  markPaid(verifiedSettlement: VerifiedSettlement): void {
    if (verifiedSettlement.tenantId !== this.tenantId) {
      throw new DomainInvariantError("settlement-tenant-mismatch");
    }
    if (verifiedSettlement.invoiceId !== this.id) {
      throw new DomainInvariantError("settlement-invoice-mismatch");
    }
    if (this.state !== "pending") {
      throw new DomainInvariantError("invalid-payment-transition");
    }
    if (!verifiedSettlement.isAuthoritative) {
      throw new DomainInvariantError("unverified-settlement");
    }
    this.paidMinorUnits = verifiedSettlement.amountMinorUnits;
    this.state = "paid";
  }
}
~~~

This is **pseudocode illustrating invariants**. The `VerifiedSettlement` type must only be constructed after verifying the authoritative source, signature/webhook, amount, currency, replay protection, and idempotency. If any caller can construct `VerifiedSettlement` arbitrarily, the type no longer forms a security boundary.

## 10. Persistence: defending where data is read and written

The repository and data access layer should not become an unrestricted SQL gateway. The goal is to model required queries and control risks at each layer:

- **Parameterization** prevents SQL injection; avoid concatenating SQL strings from input.
- Use DB roles with the minimal privilege set: only the required tables, views, or procedures.
- Enforce tenant constraints on every read/write path involving multi-tenant data.
- Use transactions, optimistic concurrency, or row locks when needed to preserve integrity.
- Apply FK, unique, and check constraints to prevent invalid states.
- Use RLS (where appropriate) as an additional defense layer; verify bypass paths.
- Restrict full-table queries, exports, SELECTs of sensitive data, and logging full rows.
- Protect backups, replicas, and restore paths, because data does not live only on the primary.

### Example tenant-scoped query

~~~sql
-- tenant_id must originate from a trusted authentication/authorization context,
-- never accepted directly from the client without verification.
SELECT id, tenant_id, status, amount_minor
FROM invoices
WHERE id = :invoice_id
  AND tenant_id = :authorized_tenant_id;
~~~

A query with a tenant predicate is very useful, but **does not prove on its own** that the actor is allowed to view the invoice. There may also be permissions by group, owner, document state, or data type. The application/domain layer must evaluate the specific action, while the data layer constrains the query scope.

### When to use RLS?

Row-Level Security (e.g., PostgreSQL) can help ensure an ordinary DB role cannot access out-of-scope rows. However:

- Certain privileged principals/owners/BYPASSRLS roles can bypass policies depending on configuration.
- Setting the tenant context through a connection pool must be controlled, reset, and not derived from arbitrary requests.
- Views, functions, transactions, migration runners, and backup tools have distinct permission paths.
- RLS does not replace all business conditions or protect data already exported to caches/warehouses.

Therefore, RLS is **an additional layer**, not a reason to remove authorization in use cases.

## 11. Infrastructure and adapters: external data must be verified

An adapter calls external payments, IdP, KMS, message bus, fraud-detection systems, or storage. It is responsible for **translating protocols into semantically trustworthy results**, not merely deserializing JSON.

### Adapter contract checklist

| Attribute | Question |
| --- | --- |
| Identity | Is the peer verified via TLS/mTLS or an appropriate mechanism? |
| Provenance | Does the result come from the expected issuer/provider/account/region? |
| Integrity | Are signatures, schemas, and related data valid? |
| Scope | Did the provider return data for the right tenant/resource/action? |
| Freshness | Is the data/policy/token still valid? |
| Failure | How are timeouts, invalid responses, and denials distinguished? |
| Retry | Are there idempotency, backoff, limits, and reconciliation? |
| Audit | Is sufficient evidence logged without leaking secrets/PII? |

For example, a payment adapter must not return boolean `true` when the provider times out. It must distinguish **verified success**, **explicit denial**, and **unknown outcome**, so the domain does not transition payment state erroneously.

### Note on SSRF and egress

If an application accepts a URL from a client and delegates fetching it to an adapter, the trust boundary can be bypassed via **SSRF**: requests to metadata services, internal networks, or privileged endpoints. Proper destination allowlists, redirect and post-DNS-resolution IP checks, protocol restrictions, egress policies, and untrusted URL handling are required. Placing URL fetching "in the infrastructure layer" does not automatically make it safe.

## 12. Authentication: establishing identity before evaluating permissions

Authentication determines **who is calling**; authorization determines **what they may do**. The two steps are related but cannot be collapsed into "logged in means allowed to use the API."

Principles:

1. Edge and backend accept tokens/credentials appropriate for the expected channel and audience.
2. Tokens are verified for signature, issuer, audience, expiry, algorithm, and revocation status per policy.
3. Upstream identities are trusted only when the channel and upstream principal are verified.
4. Service-to-service communication uses distinct identities; do not use a single superuser credential for all services.
5. When transitioning from a user actor to a service identity, do not lose the actor context and delegated scope.
6. Privileged operations may require step-up authentication and session freshness.
7. Never log access tokens, refresh tokens, session cookies, or private keys.

### Identity propagation is a trust boundary

For example, a gateway attaches an `X-Authenticated-User` header when forwarding requests to a backend. The backend should only trust this header if:

- The gateway authenticated the request and secured the connection to the backend.
- External clients cannot inject a header of the same name to spoof identity.
- The header or assertion is bound to a trustworthy subject, expiration, tenant, and context.
- The backend is not exposed via another network path bypassing the gateway.

If these are not guaranteed, the backend must verify the token itself or use an internal signed assertion with appropriate checks.

## 13. Authorization: verifying where the action takes effect

Authorization should be expressed via four fundamental elements:

**Actor — Action — Resource — Context**

Example: "User U belonging to tenant T wants to read invoice I in its current state." The system needs to know whether invoice I belongs to tenant T, U's role in T, sharing rules, invoice status, and other conditions.

### Execution flow

~~~mermaid
sequenceDiagram
    actor User as User
    participant API as HTTP Controller
    participant Use as ViewInvoice Use Case
    participant Repo as Scoped Repository
    participant PDP as Policy Engine
    participant DB as Database
    User->>API: GET /invoices/{id}
    API->>API: Parse ID, verify credential
    API->>Use: ViewInvoice(actor, invoiceId)
    Use->>Repo: Load minimal metadata within actor/tenant scope
    Repo->>DB: Scoped query with DB permissions
    DB-->>Repo: Invoice metadata / not found
    Repo-->>Use: Resource context
    Use->>PDP: Actor, action, resource, tenant, context
    PDP-->>Use: Permit / Deny / Unavailable
    alt Permit and conditions still hold
        Use->>Repo: Load authorized data
        Repo-->>Use: Controlled data
        Use-->>API: Field-filtered DTO
        API-->>User: Authorized data
    else Deny or indeterminate
        Use-->>API: Deny or unavailable
        API-->>User: Safe error, no invoice leaked
    end
~~~

The diagram illustrates one design approach; in a real system, ensure initial metadata does not leak data and timing/response differences do not create sensitive oracles. For resources whose permissions can change mid-processing, mitigate TOCTOU via versioning, transactions, locks, approved policy snapshots, or re-checking before the final read/write according to risk level.

### Avoiding IDOR / BOLA

If an endpoint returns an invoice simply because the caller knows `invoiceId`, that is an **Insecure Direct Object Reference / Broken Object Level Authorization** vulnerability. Unpredictable IDs do not replace permission checks; switching from integers to UUIDs does not fix this flaw.

Do not only check permissions on GET endpoints: exports, downloads, previews, searches, background tasks, file attachments, and webhooks also require resource-level authorization.

## 14. Limiting returned data: DTO layer and minimization principle

Even when an actor is permitted to view an entity, they may not be permitted to view **every attribute** of it. An invoice might contain payment details, email addresses, physical addresses, tax IDs, and internal support metadata.

Avoid returning raw ORM entities directly as JSON. Use **response DTOs with a field allowlist** tailored to the use case.

~~~typescript
type PublicInvoiceView = {
  invoiceId: string;
  status: "issued" | "paid";
  totalMinorUnits: string;
  currencyCode: string;
};

function toPublicInvoiceView(record: AuthorizedInvoice): PublicInvoiceView {
  return {
    invoiceId: record.id,
    status: record.publicStatus,
    totalMinorUnits: record.totalMinorUnits.toString(),
    currencyCode: record.currencyCode
  };
}
~~~

The `AuthorizedInvoice` type in this example is only trustworthy if constructed by a use case that has verified permissions. TypeScript at runtime does not prevent a developer from casting types or building an invalid object. Do not rely on static types as the sole security barrier.

### Field classification and allowed usage

| Field | Potentially permitted scope | Responsible layer |
| --- | --- | --- |
| Invoice ID, public status | Users authorized to view the invoice | Use case + DTO |
| Total, currency | According to financial/tenant permissions | Domain + authorization |
| Address, email | Only when the task requires identifying data | Policy + field projection |
| Payment token / secrets | Never returned in normal responses | KMS/adapters + data protection |
| Internal audit | Only actors granted administrative permissions | Separate audit service |

Serialization, GraphQL resolvers, mapping libraries, or debugging tools can inadvertently expose new fields. Regression tests and log/trace checks are needed to verify that restricted DTO fields are not leaked elsewhere.

## 15. Data validation: multi-layer checks with clear responsibilities

Validation serves three distinct purposes:

| Purpose | Check point | Example |
| --- | --- | --- |
| Syntax / shape | Presentation | `invoiceId` matches format, body within size limit |
| Business semantics | Domain/application | Valid amount, allowed state transition |
| Data integrity | Persistence/database | Unique, FK, check constraints, transactions |

Avoid:

- Filtering HTML only on the frontend and assuming XSS is prevented. Output encoding must match the rendering context.
- Writing custom string escaping and assuming SQL injection is prevented. Use parameterized queries and proper DB APIs.
- Checking that an email belongs to a company domain and inferring it belongs to the same tenant.
- Checking that an amount is greater than 0 only in the UI while skipping domain validation.
- Reusing an overly generic validator across all contexts, inadvertently allowing sensitive fields.

**A value passing through multiple layers does not naturally become more trustworthy.** Document which checks have been performed and which properties still require verification at the point of use.

## 16. Least privilege by layer and operational identity

A major benefit of layering is restricting privileges to the exact places needed:

| Component | Necessary permissions | Typically unnecessary permissions |
| --- | --- | --- |
| Browser/mobile | Access features via user session | DB credentials, KMS keys, internal secrets |
| BFF/API edge | Authentication, routing, request throttling | Direct permission to modify all business tables |
| Application service | Execute use cases and access permitted ports | Permissions to create/drop entire DB schemas |
| Repository adapter | Query served tables/views | Superuser privileges, bypassing RLS |
| Background worker | Process specific events/tasks | Access to all tenants and all event types |
| Migration runner | Approved DDL within a limited window | Permanent production runtime secrets |
| Audit writer | Write events per contract | Unauthorized modification/deletion of historical audit logs |
| Incident operator | Time-bound, audited break-glass access | Permanent admin privileges across all systems |

Do not grant a controller a privileged connection string just because it needs to invoke one query through a repository. Separate service identities, restrict network/secret endpoints, and use time-bounded credentials where the platform supports them.

### Example: application DB accounts

- Separate request-serving accounts from migration-running accounts.
- Restrict table, schema, and procedure grants by function.
- If a background task requires broader read access, use a separate service identity and record audits.
- Evaluate access paths through backups, replication, and query consoles; those paths can also bypass controllers.
- Check for privilege escalation via `EXECUTE` function permissions, ownership, or role inheritance.

**Least privilege is not just UI RBAC**; it must be reflected in IAM, service accounts, network policies, database grants, and deployment pipelines.

## 17. Secure defaults and error handling across layers

Operations can fail in many ways: invalid tokens, policy engine timeouts, database partitions, KMS decryption failures, duplicate queue deliveries, or payment providers returning unknown states.

Each layer should return a **semantically clear result**, without turning failures into false successes:

| Failure | Controlled response |
| --- | --- |
| Missing or malformed request | Reject at presentation; do not invoke domain |
| Identity cannot be verified | Do not allow invocation of protected use cases |
| Policy cannot reach a decision | Deny/unavailable for sensitive actions; never default to permit |
| Resource belongs to another tenant | Return no content; do not allow queries to cross tenants |
| Domain invariant not satisfied | Do not commit changes; return safe business error |
| Database timeout during write | Status unknown if commit outcome is uncertain; reconcile/idempotency |
| KMS unavailable | Halt features requiring decryption or use approved DR; do not expose keys |
| Email notification error | May queue for retry if the primary task does not depend on email |

### Do not catch all errors and return a permissive value

~~~typescript
// Anti-pattern: failing dependency is interpreted as permission granted.
async function unsafeCanExport(actorId: string): Promise<boolean> {
  try {
    return await policyProvider.canExport(actorId);
  } catch {
    return true;
  }
}

// Right approach: preserve distinction between DENY and UNAVAILABLE.
type ExportDecision =
  | { kind: "permit"; decisionId: string }
  | { kind: "deny"; reasonCode: string }
  | { kind: "unavailable"; reasonCode: string };

async function canExport(actor: Principal): Promise<ExportDecision> {
  try {
    return await verifiedPolicyDecisionForExport(actor);
  } catch {
    return { kind: "unavailable", reasonCode: "policy-not-available" };
  }
}
~~~

This code illustrates only **result semantics**; production handlers must distinguish input errors, denied errors, untrusted source errors, and transient errors, while fully validating resources and tenants. For asynchronous work, returning "request accepted" differs from "completed."

## 18. Separating cross-cutting concerns: logging, audit, telemetry

Observability must span from ingress to database to detect bypasses and support investigations, but **logging must not become a channel for copying sensitive data**.

### Distinguishing three signal types

- **Operational logs:** errors, latency, dependencies, retries, and resource states.
- **Audit events:** who did what on which resource, when, and the authorized outcome.
- **Security signals:** denied access attempts, anomalous behavior, token verification failures, or policy changes.

An appropriate audit event may include:

~~~json
{
  "event_type": "invoice.read",
  "actor_ref": "actor-83",
  "tenant_ref": "tenant-12",
  "resource_ref": "invoice-394",
  "authorization_result": "permit",
  "policy_version": 7,
  "request_id": "req-0c2d",
  "occurred_at": "2026-12-03T08:15:00Z"
}
~~~

This is an illustrative example. Identifiers can still link to individuals; access control, encryption, retention, and log minimization are required. Do not log invoice payloads, access tokens, passwords, private keys, or unnecessary PII merely for debugging.

### Do not treat non-durable enqueueing as successful auditing

If auditing is a mandatory obligation for a sensitive action, design a **transactional outbox, durable write, or equivalent mechanism** per contract. Do not grant permission and hope a fire-and-forget call succeeds. If required evidence cannot be recorded, the system must fail securely rather than falsely reporting unverified transaction success.

At the same time, when monitoring fails, never disable authorization to reduce latency. Observation and enforcement are distinct responsibilities.

## 19. Security middleware: where to place it so it cannot be bypassed

Middleware for token verification, rate limiting, correlation IDs, or schema validation is valuable, but its **exact protection scope** must be defined. Security middleware at an API gateway does not automatically cover paths such as:

- Message consumers receiving events directly from a broker.
- Scheduled jobs and migration scripts.
- Internal CLIs or endpoints opened for health checks and support.
- WebSockets, gRPC, and file transfer protocols not traversing the same gateway.
- Service-to-service calls initiated inside the network.
- Batch exports or object-store pre-signed URLs.

Therefore, separate into:

1. **Transport-level controls:** TLS, protocol verification, request limits, schema validation at each respective ingress.
2. **Use-case enforcement:** verifying permissions by actor/action/resource/context before business execution.
3. **Data-boundary controls:** database grants, tenant-scoped queries, RLS if appropriate, storage/object controls.
4. **Operational controls:** secret issuance, worker and migration privilege management, audit/monitoring.

### Entry-point coverage table

| Entry path | Identity context | Policy enforcement point | Mandatory testing |
| --- | --- | --- | --- |
| REST/GraphQL | User/session/service token | Use case resolver and data boundary | IDOR/BOLA, field access, authz denial |
| gRPC | mTLS + service principal or end-user delegation | RPC handler + use case | Service impersonation, tenant binding |
| Message consumer | Producer identity, event provenance, job scope | Handler/use case + replay control | Forged event, duplicate, out-of-order |
| Scheduled job | Workload identity and job policy | Job-specific service | Cross-tenant, overly broad scope |
| Admin CLI | JIT privileged identity and approval | Command handler, DB permissions | Unauthorized operation, audit |
| Public file URL | Conditional signed capability | Storage policy and validity window | Scope, expiry, revocation, object ID |

Architectural reviews should ask: **Is there any other path to the same action that does not pass through policy enforcement?** If so, the layer diagram is hiding a bypass path.

## 20. Designing an end-to-end multi-tenant invoice read flow

Consider a B2B application where user accounts belong to multiple tenants. A user opens an invoice URL using an ID sent by the browser. The invoice contains amounts and billing addresses, and only authorized members of the owning tenant may view it.

### Data and relationships

~~~text
Tenant T1  ----< Membership(actor A, role invoice_viewer)
     |
     +-----< Invoice I1 (tenant_id = T1)

Tenant T2  ----< Membership(actor B, role invoice_viewer)
     |
     +-----< Invoice I2 (tenant_id = T2)

Attack case:
Actor A sends GET /invoices/I2
Expected: unable to retrieve contents of I2
~~~

### Step-by-step control flow

1. **Presentation:** parse `invoiceId` and verify session identity. Never accept a self-declared `actorId`.
2. **Application:** load minimal metadata about the invoice and tenant from a trusted source; do not return data to the caller yet.
3. **Policy:** verify the actor holds an appropriate membership, has permission to view this invoice type, and the resource state permits it.
4. **Repository:** execute a query scoped to the appropriate tenant and required conditions.
5. **Domain:** verify document state/conditions specific to the invoice type.
6. **DTO:** return only permitted display fields; other sensitive fields are excluded from the response.
7. **Audit:** record the access with ID, actor, and decision without copying invoice contents.
8. **Error response:** when the actor lacks permission, do not leak amount, email, or specific invoice state.

Displaying a uniform message such as "Not found or access denied" can reduce resource enumeration in some applications. Selecting `403`/`404` and messages must be consistent with the threat model; changing status codes alone does not fix data leaks via timing, search, or logs.

### Defining the source of truth

- Actor identity from trusted authentication.
- Membership relationships and grants from an authoritative permission store.
- Tenant owning the invoice from an integrity-checked business table.
- Policy version from a verified policy system.
- Responses exclude private fields outside the permitted action.

Do not allow clients to send `tenant_id` and use it as the sole condition, because that is an **untrusted client claim**.

## 21. Illustrative code: security-scoped use case and repository

A simple TypeScript model helps clarify responsibilities:

~~~typescript
type Principal = {
  subjectId: string;
  authenticatedTenantIds: readonly string[];
  assuranceLevel: "standard" | "strong";
};

type InvoiceMetadata = {
  invoiceId: string;
  tenantId: string;
  status: "draft" | "issued" | "paid" | "canceled";
};

type InvoiceView = {
  invoiceId: string;
  status: "issued" | "paid";
  amountMinor: string;
  currency: string;
};

interface InvoiceReader {
  // Repository does not return raw entities to arbitrary callers.
  loadMetadataForAuthorization(id: string): Promise<InvoiceMetadata | null>;
  loadAuthorizedView(
    invoiceId: string,
    tenantId: string
  ): Promise<InvoiceView | null>;
}

interface InvoicePolicy {
  evaluate(input: {
    actor: Principal;
    action: "invoice.read";
    resource: InvoiceMetadata;
  }): Promise<"permit" | "deny" | "unavailable">;
}

class ViewInvoiceUseCase {
  constructor(
    private readonly reader: InvoiceReader,
    private readonly policy: InvoicePolicy
  ) {}

  async execute(actor: Principal, invoiceId: string): Promise<InvoiceView> {
    const meta = await this.reader.loadMetadataForAuthorization(invoiceId);
    if (!meta) throw new SafeNotFoundError();

    // Defense in depth: actor must have verified membership.
    // This does not replace resource-level permission evaluation.
    if (!actor.authenticatedTenantIds.includes(meta.tenantId)) {
      throw new SafeNotFoundError();
    }

    const decision = await this.policy.evaluate({
      actor,
      action: "invoice.read",
      resource: meta
    });
    if (decision === "unavailable") throw new DependencyUnavailableError();
    if (decision !== "permit") throw new SafeNotFoundError();

    // Re-read within tenant scope; real implementations must handle TOCTOU.
    const result = await this.reader.loadAuthorizedView(
      meta.invoiceId,
      meta.tenantId
    );
    if (!result) throw new SafeNotFoundError();
    return result;
  }
}
~~~

### Important limitations of the pseudocode

This is **not production-ready code**. Authentication context, current membership, resource version, and policies must be verified. Specifically:

- Metadata loading must use scoped queries and must not leak information to unauthorized actors.
- Policy decisions must bind to actor/action/resource/tenant and critical attributes.
- If a resource can change tenants or permissions can change between the two reads, transactions/snapshots or version checks and re-verification before returning are required.
- An actor belonging to a valid tenant may not necessarily have permission to view every invoice in that tenant.
- Repository implementations must parameterize queries and never use dynamic SQL from clients.
- Export, download, or search paths require equivalent enforcement, not just GET invoice.

**Key lesson:** the `InvoiceReader` interface aids review and testing, but having two well-named methods does not replace runtime authorization.

## 22. Transactions, TOCTOU, and changing conditions across layers

**Time-of-check to time-of-use (TOCTOU)** occurs when a condition is checked at time T1 but no longer holds when executed at T2.

Example:

1. Use case verifies actor has permission to transfer funds at T1.
2. Administrator revokes permission or closes the account at T2.
3. Repository still writes the transaction at T3.

Not every permission must be re-evaluated at the exact same level; rules depend on the threat model and policy contract. For privileged or hard-to-reverse actions, bind decisions to conditions at **commit time** or explicitly define which permission snapshot is acceptable.

### Techniques

| Technique | Benefit | Limitation |
| --- | --- | --- |
| Transaction + row lock | Protects state within a single database | Cannot lock external services |
| Optimistic version check | Prevents overwriting changed state | Requires retry and conflict handling |
| Compare-and-swap | Transitions state strictly from expected version | Requires complete conditions in the update operation |
| Versioned policy snapshot | Reproduces permitted decisions | Unsuitable when immediate revocation is required |
| Outbox + idempotency | Links business commit with events | Downstream may still deliver duplicates |
| Saga / compensation | Coordinates multiple distributed transactions | Compensation cannot always reverse real-world effects |

### Illustrative conditional SQL update

~~~sql
-- PostgreSQL illustration. Tenant and permissions must be verified independently.
UPDATE invoices
SET status = 'paid',
    version = version + 1
WHERE id = :invoice_id
  AND tenant_id = :authorized_tenant_id
  AND status = 'issued'
  AND version = :expected_version
RETURNING id, version;
~~~

The application must verify that **the updated row count equals exactly one**; if zero, return conflict/deny according to context rather than silently reporting success. This statement does not independently verify that payment was confirmed by an authoritative party: domain/application layers must ensure that precondition before running it.

## 23. File upload and download: a common point where layering is breached

Upload flows typically involve a controller receiving multipart data, a service writing metadata, an adapter storing objects, and a worker scanning content. This is where multiple boundaries converge.

### Layered secure upload

1. **Ingress:** limit size, rate, content types, and authenticate the sender; prevent resource exhaustion.
2. **Application:** which resource is the actor allowed to upload to, and what are the tenant's storage/quota limits?
3. **Storage adapter:** use server-generated object names; do not trust client paths; store in a dedicated quarantine area.
4. **Scanner/processor:** validate file type by content and appropriate mechanisms, scan for malware, harden parsers/image libraries.
5. **Domain:** transition the file to an active usable state only when business and security conditions are met.
6. **Download:** evaluate permissions when issuing URLs or on every access depending on architecture; set appropriate TTL, scope, and content headers.
7. **Audit/lifecycle:** track owner, tenant, retention, deletion, and block access when files are revoked.

Never trust client-supplied file extensions or `Content-Type`. If pre-signed URLs are used, each is a **bearer capability** during its lifetime; URLs must be protected from logs, analytics, and unintended sharing. If immediate revocation is needed, short TTLs alone may be insufficient; a revocation mechanism or permission-checking proxy is required.

### Upload pipeline diagram

~~~mermaid
flowchart TD
    User["Upload request"] --> API["Authn + quota + policy"]
    API --> Store["Quarantine storage (private)"]
    Store --> Scan["Scanner / content validator"]
    Scan --> Gate{"Meets conditions?"}
    Gate -->|"Yes"| Publish["Publish metadata and availability"]
    Gate -->|"No"| Reject["Quarantine / reject / handle safely"]
    Publish --> Download["Download use case checks permissions"]
    Download --> Private["Private object store"]
~~~

Do not make files publicly downloadable while the scanner has not yet verified them. If the scanner fails, keep files quarantined per policy rather than auto-approving them.

## 24. Network segmentation is a protection layer, not a substitute for authorization

In multi-tier deployments, edge components can reside in a traffic-receiving zone, application services in an internal network, and databases in a restricted subnet. However, **network adjacency is not proof that an actor has permissions**.

Principles:

- Open only truly necessary network flows; restrict ingress/egress by service identity or platform policy.
- Do not allow the web tier to connect to the DB with superuser credentials when business flows do not require it.
- Authenticate service-to-service traffic over trusted channels and verify appropriate audience/identity.
- Restrict access to cloud metadata endpoints and administrative services from processes that accept untrusted URLs.
- Network policies must be tested on actual paths: ingress, mesh, sidecar, backup, admin, CI/CD.
- Internal TLS reduces eavesdropping risk, but does not determine which resources a caller may view.
- Never assume "inside the VPC" is equivalent to "authenticated and authorized."

### Example bypass path to identify

~~~text
Standard path:
Browser -> API Gateway -> Billing API -> Policy -> Scoped DB

Risky path:
Internal reporting job ---------------------> Privileged DB role
     (bypasses Billing API, no tenant checks)
~~~

If a reporting job needs broad read permissions for aggregation, it must be **a separate use case with its own policy, identity, and audit**, not a bypass justified by running inside the internal network.

## 25. Event-driven architecture still requires boundaries between layers

Layered architecture does not disappear when a system uses queues or event buses. Presentation can be a message consumer rather than HTTP; application still receives **a command or event with trusted context**, domain enforces invariants, and adapters commit transactions.

### Events are not inherently trustworthy because they reside in a broker

Verify:

- Is the producer authorized to emit that event type?
- Does the event carry valid tenant/resource identifiers?
- Are schema and version valid; do new fields alter old semantics?
- Could the event be replayed, duplicated, or arrive out of order?
- Is the consumer authorized to process all data in the payload?
- If the actor's permissions were revoked or data deleted, is the pending job still valid?
- Do event DLQs, traces, and logs contain excessive PII/secrets?

### Outbox pattern for post-transaction events

~~~mermaid
sequenceDiagram
    participant Client as Client
    participant API as Application use case
    participant DB as Database transaction
    participant Out as Outbox publisher
    participant Q as Queue
    participant Worker as Consumer
    Client->>API: Create invoice
    API->>API: Authn, authz, domain validation
    API->>DB: Atomic invoice insert + outbox event
    DB-->>API: Commit
    API-->>Client: Created + invoice ID
    Out->>DB: Read committed outbox
    Out->>Q: Publish event
    Q->>Worker: At-least-once delivery
    Worker->>Worker: Verify provenance, scope, idempotency
    Worker->>DB: Apply allowed effect transactionally
~~~

This pattern reduces the risk of committing an invoice without publishing the event. However, events can still be delivered multiple times, so consumers still need idempotency, permission policies, and current-state checks.

### Do not turn domain events into an arbitrary execution API

An event like `AccountUpdated` should not grant recipients permission to execute arbitrary account mutations via a free-form `action` field. Version events, separate commands from event notifications, and restrict consumers to well-defined actions.

## 26. Caching and CQRS: data copies must maintain the same permission boundaries

Layered architectures often add caches, read models, or search indexes to optimize performance. Every copy opens another path to data and can retain stale state.

### Common risks

- Cache keys using only `invoiceId` without tenant or permission scope.
- An API returning cached JSON built before a PII field was restricted.
- A search index returning sensitive snippets before policy checks.
- A read model that has not yet applied recent revoke/delete events.
- A client caching personal data on a shared device longer than retention policy allows.
- A materialized view exposing columns that the application's DB role is not permitted to read from the source.

### Design rules

1. Every cache entry has a data classification, tenant scope, and permission semantics.
2. Key caches by resource **and necessary security context**; avoid cross-tenant caching.
3. Do not treat previously signed data as perpetual proof of valid permissions.
4. Define freshness, invalidation, revocation, and deletion rules per use case.
5. For sensitive data, check authorization on the read path or use bound capabilities valid under policy.
6. When valid proof is missing, return deny/unavailable instead of serving the last known version indefinitely.

**CQRS is not mandatory** for layered architectures. It fits when read and write paths have significantly different needs; in return, consistency and permissions on derived read models must be clearly defined.

## 27. Failing dependencies: preserving invariants across layers

A layer may depend on an IdP, policy engine, KMS, or database. Their failure must never become a reason to skip controls.

| Dependency | On failure | Behavior to consider |
| --- | --- | --- |
| IdP | Cannot issue new tokens or introspect | Bounded offline token checks if policy permits; do not skip authentication |
| Policy engine | Cannot evaluate permissions | Deny sensitive actions or use a verified policy replica |
| KMS | Cannot decrypt data | Approved DR path or disable feature; never export master keys |
| Primary DB | Cannot read/write | Read-only on sufficiently trusted replica when appropriate; never write fake success |
| Payment provider | Timeout after request | Pending/unknown, reconcile with idempotency |
| Notification | Cannot send email | Outbox/queue with retries if the primary business task is independent |
| Mandatory audit sink | Cannot write required evidence | Halt/adjust state per contract; never report false success |

### Why not collapse all exceptions into one type?

A `DENY` response from policy means the actor lacks permission. `UNAVAILABLE` means the system could not evaluate. `INVALID` means the result is untrustworthy. If a repository or adapter collapses all three into a boolean `false`/`true`, the application may make wrong decisions.

In larger applications, use typed results and clear domain error codes so **"no decision" can never be accidentally interpreted as "permitted."**

### Circuit breakers do not alter policy

When a circuit breaker opens, stop calling the failing dependency; however, the fallback must be designed beforehand. A circuit breaker on a policy service is not a feature flag to disable authorization. Retry thresholds, timeouts, and overload states must be observable and recoverable without leaking data.

## 28. Modular monolith, microservices, and layered deployment

Layered architecture applies to both monoliths and distributed systems:

| Structural style | Benefits | Risks or trade-offs |
| --- | --- | --- |
| **Layered monolith** | Simpler transactions, fewer network trust hops, synchronous deployment | Easy cross-module calls, overly broad shared DB credentials |
| **Modular monolith** | Clear module boundaries, testable dependency rules | Requires discipline not to access another module's repository |
| **Layered microservice** | Independent deployment, per-service identity/privileges | Adds network, retries, distributed consistency, IAM, and audit |
| **Ports-and-adapters / hexagonal** | Business core decoupled from infra, easier adapter testing/swapping | Poor abstractions can obscure security decisions |
| **Vertical slices** | Groups end-to-end use cases, clear ownership | Risk of duplicating permission logic without unified policy |

**No single option is automatically the safest.** A monolith with strict privilege management and clear module boundaries can be safer than a microservices network where every service can access every database. Conversely, service isolation can reduce blast radius when designed properly.

### Rules independent of deployment style

- Domain invariants must still be protected.
- Authentication and authorization must not depend on being in the same process.
- Data ownership and access scopes must be explicit.
- Protect both synchronous and asynchronous entry points.
- Secrets, keys, and DB roles must have minimal scope.
- Test contracts, trust boundaries, and recovery capabilities.

## 29. When is layered architecture suboptimal?

Traditional layering works well for many business applications, but it has pitfalls:

- **Pass-through layers:** too many tiers simply forwarding calls, adding complexity without adding policy.
- **Anemic domain:** all business logic pushed into controllers/services, leaving domain objects as mere data bags where invariants are hard to locate.
- **Shared database bypass:** multiple services/modules modifying the same tables, obscuring ownership and policy.
- **Distributed layers:** splitting too many services by presentation/business/data creates long call chains, network failures, and deployment friction.
- **Over-centralization:** a single synchronous policy service becomes a system-wide failure point without a safe fallback plan.
- **Tight coupling:** schema changes force edits across every tier and legacy client, creating pressure to skip checks.

### How to improve without breaking security goals

1. Split modules by **bounded context or use-case group** as business complexity grows.
2. Keep invariants close to the domain/data owner, not handled solely in controllers.
3. Use interfaces/ports that carry real meaning rather than adding abstractions just to inflate layer count.
4. Use contract tests and architecture tests to catch misdirected dependencies.
5. Ensure each tier has **clear ownership**, security criteria, and observable data paths.
6. Re-evaluate hop count, latency, data consistency, and secret-protection costs.

The best decision is not "more layers equals more security," but **meaningful boundaries and provable controls**.

## 30. Threat modeling with STRIDE along cross-layer data paths

STRIDE can serve as a checklist to examine threat categories at each boundary:

| Threat | Scenario in layered systems | Controls to examine |
| --- | --- | --- |
| **Spoofing** | Client spoofs actor via internal headers | Token verification, stripping forged headers, service authentication |
| **Tampering** | Modifying `tenantId`/`invoiceId`/request body or events | Validation, authorization, integrity checks, transactions |
| **Repudiation** | Privilege changes without trustworthy audit | Audit with subject/action/result, tamper resistance |
| **Information disclosure** | DTO exposing PII, cross-tenant queries, plaintext logs | Field projection, access scope, data classification |
| **Denial of service** | Oversized requests, SSRF, unbounded queries | Rate/size limits, timeouts, query budgets, bulkheads |
| **Elevation of privilege** | Worker using superuser, endpoint bypassing policy | Least privilege, enforcement at use case and data boundaries |

### Assessment process

1. Select a critical operation, such as exporting customer lists.
2. Trace the path from client through entry point, use case, domain, repository, storage, and dependencies.
3. Mark where actor, privilege, tenant, data classification, and trust source change.
4. Identify concrete threat scenarios that can produce specific impacts.
5. Assign **control**, **enforcement point**, **owner**, **test**, and **evidence** to each threat.
6. Probe bypass paths: workers, search, CDN, exports, direct DB, admin tools, and backups.
7. Evaluate impact when one layer/control fails; do the remaining layers truly limit damage?

A threat model diagram must show **data and decision flows**, not just list microservice names. Claiming "we have a WAF" does not address BOLA, IDOR, or cross-tenant queries at the data layer.

## 31. Architecture Decision Record (ADR) for cross-layer controls

Secure design often involves trade-offs: centralized vs. distributed authorization, whether to enable RLS, how long to cache policies, or monolith layering vs. service splitting. Important choices should have an ADR.

### Condensed ADR template

~~~text
ADR: SEC-LAYER-017 (illustrative)
Topic: Authorization for multi-tenant invoice read API

Context:
  - Browser sends invoice_id; multiple tenants share the same database.
  - Beyond HTTP, there are also an export worker and a search index.

Decision:
  - Use case must evaluate actor/action/resource/tenant.
  - Repository queries within tenant scope using a restricted DB role.
  - DTO returns only permitted fields; audit sensitive invoice reads.
  - Policy unavailable => do not serve sensitive data.

Rejected alternatives:
  - Only hiding buttons in the UI.
  - Only checking that the login token is valid.
  - Relying on hard-to-guess UUIDs to protect invoices.

Risks and mitigations:
  - TOCTOU: re-check or use versioning/transactions per operation.
  - Search/cache: check permissions before returning snippets/attachments.
  - DB owner bypass: separate application role, test RLS.

Evidence:
  - Cross-tenant security tests and contract tests.
  - Review of IAM, DB grants, audit, and failed-policy scenarios.

Owner / review trigger:
  - Billing + Security teams.
  - Revisit when adding new tenant models, APIs, or sensitive data.
~~~

An ADR does not replace tests. It helps reviewers see **the rationale, conditions, and residual risks**, especially as the system evolves and features are added by other teams.

## 32. Testing layered architectures: from unit tests to bypass resistance

A system with full CRUD test coverage can still suffer from BOLA. Tests must reflect **invariants and enforcement points**:

### Unit tests

- Domain rejects invalid state transitions even if bypassed by controllers.
- Application use case rejects when policy returns `DENY`/`UNAVAILABLE`.
- DTOs do not expose forbidden fields, even when new fields are added to ORM models.
- Adapters distinguish timeout errors from verified outcomes.
- Validators do not treat invalid strings as valid resources.

### Integration tests

- Repositories read only verified-tenant data.
- Transactions do not partially commit when domain validation fails.
- RLS/grants operate under the actual application DB role, not a test superuser.
- Invalid token issuer/audience/expiry are rejected; service identities cannot impersonate actors.
- Parameterized queries resist malicious input.
- Caches and search do not serve tenant A's private data to tenant B.

### End-to-end / security tests

- Actor A requests tenant B's invoice/attachment across all paths (GET, export, search, download).
- Client alters role/tenant headers or sends JWTs with invalid signatures.
- Policy engine times out and adapters return stale data.
- Message consumers receive duplicate, forged-source, or out-of-order events.
- Concurrent permission revocation while a transaction is in flight.
- Restoring snapshots and replaying events does not resurrect deleted data.
- Dangerous uploaded files are not published before scanner approval.
- Staff/support endpoints have no un-audited bypass paths.

### Behavioral test example (pseudocode)

~~~typescript
describe("ViewInvoiceUseCase authorization", () => {
  it("does not expose another tenant's invoice", async () => {
    const actor = testPrincipalForTenant("tenant-A");
    const useCase = useCaseWithInvoiceOwnedBy("tenant-B");

    await expect(
      useCase.execute(actor, "invoice-B")
    ).rejects.toThrow(SafeNotFoundError);

    expect(authorizedViewRepositorySpy).not.toHaveBeenCalled();
  });

  it("fails securely when policy is unavailable", async () => {
    const actor = testPrincipalForTenant("tenant-A");
    const useCase = useCaseWithUnavailablePolicy("tenant-A");

    await expect(
      useCase.execute(actor, "invoice-A")
    ).rejects.toThrow(DependencyUnavailableError);
  });
});
~~~

The test helper functions are pseudocode. Real tests must run with the permissions, middleware, DB roles, and routes of the actual deployment; unit tests with mocks do not prove direct DB access paths are blocked.

## 33. Static architecture checks and CI/CD gates

Layering rules can erode gradually through small changes: controllers importing ORM models, domain calling HTTP, repositories using admin privileges, workers writing directly to another module's tables.

**Architecture fitness functions** help detect drift, for example:

- Domain packages must not depend on HTTP/controller/ORM/vendor SDK packages.
- Presentation must not import database connections or migration credentials.
- Only adapters may import specific database drivers.
- No hard-coded secrets, private keys, or debug bypasses.
- Sensitive use cases must have policy checks verified via contract tests.
- New data export endpoints require a threat model and data classification.
- Production DB roles must lack DDL or unnecessary policy-bypass privileges.
- Schema and event changes have compatibility tests for co-existing versions.

### Reference pipeline

~~~mermaid
flowchart TD
    Commit["Commit + code review"] --> Arch["Architecture dependency rules"]
    Arch --> Unit["Unit + domain invariant tests"]
    Unit --> Contract["API/adapter contract tests"]
    Contract --> Security["Security integration tests"]
    Security --> IAM["IAM + DB grant / policy review"]
    IAM --> Deploy["Canary / staged rollout"]
    Deploy --> Monitor["Security canary + telemetry"]
    Monitor --> Decision{"Invariants and SLOs met?"}
    Decision -->|"Yes"| Promote["Promote rollout"]
    Decision -->|"No"| Stop["Stop / rollback per runbook"]
~~~

A pipeline is only effective when tests actually cover enforcement points and test data includes negative cases. Grepping source code for the string `"authorize"` does not prove permissions are enforced properly. Combine manual reviews, behavioral tests, and runtime evidence.

## 34. Anti-patterns and how to spot them in code review

| Anti-pattern | Consequence | Improvement |
| --- | --- | --- |
| Controller calls ORM directly using client ID | Bypasses use case, prone to BOLA | Route through use case with policy and scoped repository |
| Checking only `logged-in` status | Fails to check resource permissions | Enforce actor/action/resource/context at enforcement points |
| Single superuser DB account for all services | Compromising one process exposes all data | Function-scoped roles/grants and separate migration role |
| Trusting client-supplied user/tenant headers | Identity spoofing, cross-tenant leaks | Verify upstream and strip/block spoofed headers |
| Domain contains HTTP and cloud SDKs | Hard to test invariants, tech coupling | Ports-and-adapters, independent domain |
| Serializer returns full ORM entity | Leaks PII when fields are added | Allowlisted response DTOs and regression tests |
| Policy error -> returns `true` | Dependency outage causes privilege escalation | `DENY`/`UNAVAILABLE`, fail secure |
| Read replica/cache replaces current authority | Serves revoked data | Version/freshness/revocation checks |
| Message consumer trusts every event | Forged or replayed events cause side effects | Provenance, scope, idempotency |
| API returns 200 when transaction is unknown | False success, duplicates | State machine, idempotent reconciliation |
| Assuming one `SecurityUtils` class suffices | Bypass paths skip the utility | Policy enforcement per use case + data boundary |
| Duplicating scattered policy logic | Inconsistent rules, drift | Versioned policy contract with owner and cross-layer tests |
| Unencrypted internal connections as "trusted" | Eavesdropping or peer spoofing | Verified service identity, TLS/mTLS where appropriate |
| RLS configured but app uses `BYPASSRLS` role | Database defense inactive | Test with the actual application role |
| Treating WAF as a fix for IDOR | Leaks still occur via valid requests | Object-level authorization |
| Support backdoor reads all data unaudited | Insider risk and missing audit trail | Privileged workflow/JIT/approval/audit |
| Backup snapshots without restore policy | Deleted data resurfaces | Restore gating and reconciliation |
| Mechanically splitting services by physical tier | Extra hops, hard to trace and govern permissions | Consider bounded contexts and observability |

### Quick critical-review questions

Pick a sensitive resource and ask:

1. If the UI is bypassed, what still stops the actor?
2. If a repository is called from a worker, does the policy still apply?
3. If `invoiceId` is swapped for another tenant's ID, what happens?
4. If the policy engine returns an error, does any path still return data?
5. If a PII field is added to an entity, does it automatically appear in JSON?
6. If DB credentials leak, how much data can be accessed?
7. If caches/backups hold old data, do revocation or deletion workflows still hold?

If you cannot answer with **actual call paths, policies, and test evidence**, the design still has gaps.

## 35. Scenario A — E-commerce system with multiple entry points

**Context:** An order management API serves REST for customers, a worker processing payment events, a month-end reporting job, and a support tool. The REST controller checks permissions properly, but the export worker uses a DB account permitted to SELECT all orders.

**Risk:** tenant filtering exists only in HTTP; the worker or support tool can leak all orders. If a job accepts parameters from an untrusted event, it can even export another tenant's data.

**Design:**

1. Define distinct use cases: `ViewMyOrder`, `ExportTenantOrders`, `ViewForSupport`.
2. Each use case has its own actor and service identity, with distinct policy conditions.
3. Repositories build scoped queries; DB roles for workers/exports are restricted to actual needs.
4. Exports enforce volume limits, allowed fields, and auditing.
5. Support requires JIT access, justification, and audit evidence; never grant routine access to all data.
6. Test REST, jobs, workers, and support CLI against two tenants' data.

**Conclusion:** layering only works when every path to data obeys **the same security principles**, not necessarily the same implementation.

## 36. Scenario B — Service with data encryption and KMS

**Context:** A hypothetical healthcare application stores encrypted records; the API calls KMS to decrypt. The development team wants to store a fallback master key in application config to avoid downtime when KMS fails.

**Risk:** the application shifts from having permission to invoke controlled decryption operations to holding long-term key material itself. If the process or config is exposed, the blast radius widens significantly. This breaks the crypto layer's trust boundary.

**Design:**

- Domain knows only the data access contract and authorization conditions, never receiving master keys.
- Application verifies the actor has permission to view that data field.
- Crypto adapter calls KMS/HSM with the right identity, key ID, context, tenant, and audit.
- If KMS fails, use an approved DR path or return unavailable; never disable encryption.
- Evaluate whether caches/snapshots retain plaintext unintendedly.
- Test credential rotation, key disabling, recovery, and KMS loss using synthetic data.

**Conclusion:** layer separation is not just creating an encrypt/decrypt interface, but keeping secrets inside a provably protected domain.

## 37. Exercise: re-evaluating a multi-tenant SaaS architecture

### Problem statement

A SaaS application stores contracts with the following architecture:

~~~text
React UI
   |
API Gateway -> ContractController
                  |
             ContractService
                  |
            SharedRepository ---> Database
                  |
            SearchAdapter ---> Search index

ExportWorker ----------------> Database
SupportAdmin ----------------> Database
~~~

Current behaviors:

- UI hides the "Download contract" button when role is Viewer.
- `ContractController` only verifies that the access token is valid.
- `ContractService` calls repository by `contract_id` without passing actor or tenant.
- `SharedRepository` uses a credential with SELECT access to all contracts.
- Search index stores full contents and returns snippets by `contract_id`.
- `ExportWorker` consumes events containing `tenant_id` and exports data without authenticating event provenance.
- `SupportAdmin` reads all contracts without approval or audit.
- When the policy service times out, `ContractService` defaults to PERMIT to avoid disruption.

### Requirements

1. Redraw the trust boundaries and identify the three most critical bypass paths.
2. Propose responsibilities for presentation, application, domain, persistence, and adapter layers.
3. Identify at least eight controls to add, including enforcement points and test methods.
4. Propose an operating mechanism when the policy service fails without leaking contracts.
5. Describe a rollout plan that avoids breaking existing clients or inadvertently widening privileges.

### Suggested solution

**Threat model:** actor A can swap `contract_id` to read tenant B's contract; search can return unauthorized snippets; export worker can be tricked by events with forged `tenant_id`; support has excessive unaudited privileges; policy outage triggers bypass.

**Control placement:**

| Issue | Control | Enforcement point | Test |
| --- | --- | --- | --- |
| Hiding UI button is sole control | Resource-level authorization | Contract use case | Viewer calls API directly |
| Token-only validation | Check actor/action/contract/tenant | Application + PDP | Cross-tenant read |
| Service lacks actor context | Pass verified principal | Controller -> use case | Header/token spoofing |
| Repository reads everything | Scoped queries + DB grants/RLS | Repository + DB | Test with actual app DB role |
| Search index returns raw snippets | Authz before returning content | Search use case/adapter | Cross-tenant ID, revoked contract |
| Worker trusts tenant in event | Producer identity, scope, and policy | Message consumer/use case | Forged, replayed, duplicate events |
| Support has unlimited access | JIT, approval, audit, and field minimization | Support use case/IAM | Support privilege checks |
| Policy timeout -> permit | Fail secure / trusted policy replica | Application policy adapter | Timeout fault injection |
| Overly broad DB credential | Dedicated service accounts and minimal grants | IAM/DB | Compromised app account test |
| Sensitive fields auto-returned | Use-case DTO projection | Application/presentation | Regression test when adding PII field |

**Migration plan:** add policy enforcement into use cases, scope data queries by tenant, split DB roles, add context fields and tests; roll out gradually by environment/canary; before changing API contracts, inventory legacy clients and compatibility needs. Shadow evaluation can measure decision deltas, but **shadow ALLOW must never grant privileges beyond the active policy**.

**Completion criteria:** no out-of-scope contract export paths remain, forged or cross-tenant access tokens are rejected, policy outages return no sensitive data, workers and support are verified separately, and audits provide sufficient evidence.

### Follow-up question

The team decides to adopt microservices to "increase security." Does splitting `ContractService` and `SearchService` into two processes automatically fix snippet leaks? **No**. If `SearchService` still trusts `contract_id` without actor/tenant checks or uses an overly broad token, the vulnerability remains; it only moves to a different box in the deployment diagram.

## 38. Secure layered architecture review checklist

Use the following checklist before shipping a feature or reviewing an existing architecture:

- [ ] Business goals, assets, and data sensitivity levels are clearly defined.
- [ ] Diagrams show presentation, use case, domain, persistence, adapters, and all entry points.
- [ ] Logical layers, physical tiers, security controls, and trust boundaries are distinguished.
- [ ] Every boundary specifies principal, action, resource, tenant, provenance, and failure behavior.
- [ ] No endpoint, message consumer, CLI, export, or support tool bypasses authorization.
- [ ] Authentication verifies issuer/audience/expiry/signature and context per the chosen mechanism.
- [ ] Authorization checks actor/action/resource/context, not merely logged-in status.
- [ ] Client-supplied `tenant_id`, role, or `subject_id` is never trusted without verification.
- [ ] Domain invariants remain protected even when controllers or UI are bypassed.
- [ ] Repositories scope queries and use minimal DB grants; RLS is tested with actual roles if used.
- [ ] SQL injection, contextual XSS, SSRF, and parser abuse protections exist at appropriate boundaries.
- [ ] Response DTOs do not automatically leak fields when entities/models change.
- [ ] Caches, search, analytics, and object storage cannot become unauthorized data exfiltration paths.
- [ ] Adapters verify peer identity, integrity, freshness, schema, and scope of results.
- [ ] KMS/secret managers keep key material inside protected domains without exposing plaintext keys to apps.
- [ ] Timeouts, retries, circuit breakers, and fallbacks do not turn errors into access grants.
- [ ] Transactions, idempotency, and TOCTOU are evaluated according to business impact.
- [ ] Event consumers verify provenance, tenant, version, and handle duplicates/replays.
- [ ] File uploads are quarantined/scanned and downloads enforce permissions, scope, and expiration.
- [ ] Logging, tracing, and audit suffice for investigation without storing unnecessary tokens, secrets, or PII.
- [ ] Migrations, backups, DR, and support paths have separated privileges, approvals, and audits.
- [ ] Cross-tenant access, IDOR, field-level permissions, policy outages, and cache staleness are tested.
- [ ] Architecture tests enforce dependency direction and block bypass-prone imports.
- [ ] Stop conditions, security canaries, and rollback/roll-forward procedures are rehearsed.
- [ ] Added layers provide concrete security or maintainability value, not just complexity.

## 39. Conclusion

**Layered architecture** is a method for organizing responsibilities and controls in a system, yet it does not automatically guarantee security through layer count alone. Security value emerges when each layer has clear contracts, **trust boundaries** are explicitly identified, sensitive actions pass through non-bypassable policy enforcement points, and data stores, adapters, workers, caches, and operational tools all uphold the same invariants.

Good layered design implements **least privilege** in both code and infrastructure, **secure by default** when valid decisions are absent, **defense in depth** through targeted complementary controls, and **fail secure** when dependencies fail. More importantly, it can **prove through tests and audits** that users cannot escalate privileges through overlooked paths.

Evaluate an architecture diagram with three questions: **Who is allowed to do what to which resource? What prevents a caller from bypassing a layer? If a layer or dependency fails, which security invariants remain protected?** Answering with concrete enforcement points, test evidence, and runbooks is the hallmark of a secure layered architecture that can evolve and operate reliably over time.
