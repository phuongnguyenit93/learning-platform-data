# Bringing Security into Architectural Decisions

## Learning Objectives

After this lesson, you will be able to:

1. Translate security requirements into verifiable architectural decisions, rather than only adding controls after implementation is complete.
2. Read system diagrams to identify assets that need protection, data flows, trust boundaries, and assumptions that could be exploited.
3. Apply **least privilege**, **secure by default**, **defense in depth**, **attack surface minimization**, and **fail securely** to concrete architectural choices.
4. Document the rationale for a choice, alternatives, residual risks, and evidence that must be verified before deployment.

## 1. Why Must Security Be Involved from Design Time?

**Security by design** is an approach to building systems in which security requirements directly shape the structure, data flows, permissions, and how components interact from the very beginning. Security becomes a property of the architecture, rather than depending solely on adding scanning tools or configurations at the end of a project.

Consider a **multi-tenant** sales system. In the initial design, the API accepts `tenantId` from the URL and queries the corresponding order:

```http
GET /api/tenants/tenant-b/orders/order-123
Authorization: Bearer <access-token-of-tenant-a>
```

If the system only checks whether the caller is logged in, a user from tenant A can request data belonging to tenant B. This is a **Broken Object Level Authorization** (IDOR) vulnerability, stemming from the architectural assumption: "the caller will only request their own tenant." A vulnerability scanner or an authentication layer placed at the API gateway cannot fix that assumption on its own.

A more secure design must answer from the start:

- From what trusted source is the tenant determined? How does the server verify which tenants the user is allowed to access?
- Which component decides permission to view each order, even when the call originates from the internal network?
- Do database queries, caches, events, and exported report files all enforce the same tenant boundary?
- When permission information cannot be retrieved, does the system deny access or still return data?
- Is there a way to verify these decisions before the system serves real data?

These questions govern choices about APIs, identity models, data design, service runtime infrastructure, and error handling. Fixing them after the entire application has been built is usually much harder than embedding the constraints into the architecture from the beginning.

### Three Layers to Distinguish

| Layer | Question | Example |
|---|---|---|
| **Security objective** | What needs to be protected? | Users of tenant A must not read orders of tenant B. |
| **Architectural decision** | With what structure and boundaries will the system protect it? | Identity authentication and resource-level authorization at the service; tenant isolation policies at the data layer. |
| **Mechanism and evidence** | How is the decision enforced and verified? | Authorization checks, RLS policies, cross-tenant access tests, access logs. |

A mechanism such as TLS, WAF, or source code scanning is useful, but it does not replace clear objectives and architectural decisions.

## 2. Start with Assets, Data Flows, and Trust Boundaries

Before choosing technologies, you need to map out **what needs to be protected** and **where data travels**. A minimal architectural inventory should list:

- **Assets:** customer data, orders, credentials, signing keys, audit logs, service availability.
- **Principals:** customers, support staff, background services, integration partners, administrators; each principal has different permissions and trust levels.
- **Entry points:** public APIs, webhooks, admin interfaces, queues, scheduled jobs, file upload endpoints.
- **Data flows:** who sends what data, over which protocol, to which component, and what guarantees the receiver relies on.
- **Trust boundaries:** places where data or requests move from a domain with one set of trust assumptions to another and must be re-verified.

Simple architecture example:

```mermaid
flowchart LR
    C["Browser / client app"] -->|"HTTPS"| G["API Gateway"]
    P["External partner"] -->|"HTTPS Webhook"| G
    subgraph APP["Application domain"]
        G --> A["Order API"]
        A --> DB[("Orders DB")]
        A --> Q[("Queue")]
        Q --> W["Worker"]
        W --> O[("Private file store")]
    end
    A -->|"Identity verification / public keys"| I["Identity Provider"]
```

The diagram above has several boundaries that raise questions:

1. **Internet → API Gateway:** data and tokens coming from outside must all be treated as untrusted input. Protocols, request sizes, rates, and entry points must be restricted.
2. **Gateway → Order API:** the fact that a request passed through the gateway does not prove by itself that it is allowed to operate on a *specific order*. The service still needs to bind identity, action, and resource.
3. **Order API → DB:** the database connection identity is a service identity; it is not synonymous with an end user's data access permissions. There must be a mechanism to bind tenant scope into queries or data policies.
4. **API → queue → Worker:** messages can be delayed, replayed, or contain fields controlled by the sender. The worker must verify the structure, authorization context, and validity of the task before causing side effects.
5. **Application → identity provider / file store:** these are resource zones with their own permissions, access paths, and failure modes; each component's permissions must be restricted.

**Trust boundaries do not necessarily align with subnets, containers, or VPCs.** Two services on the same internal network still have different permissions. A syntactically valid request is also not automatically valid in terms of identity or authorization.

### Turning Diagrams into Threat Questions

You do not need to wait for a full threat modeling session to review a design. For each flow crossing a boundary, ask:

| Question | Risk example | Architectural direction |
|---|---|---|
| Can the sender be spoofed? | A partner sends a forged webhook. | Verify signatures or an appropriate authentication mechanism at the receiving point. |
| Can data be read or modified in transit? | Token exposure on the network path. | Properly configured TLS; end-to-end identity verification when needed. |
| Can permission scope be exceeded? | Tenant A reads tenant B's resources. | Resource-level authorization and data scope isolation. |
| Can the request be replayed? | A payment webhook is processed twice. | Expiration/anti-replay checks and idempotent processing. |
| If a component is compromised, how far does the impact reach? | A worker accesses all production secrets. | Dedicated identity and permissions per workload; network and data isolation. |
| What if a dependency fails? | The authorization system does not respond. | Define a fail-secure mode and limit which operations are still permitted. |

The most important part is linking **assumption → how the assumption can fail → control decision → verification test**.

## 3. Translating Security Principles into Architectural Decisions

Good principles are only valuable when they change the design. For each principle below, pay attention to concrete decisions, trade-offs, and signs that application is insufficient.

### 3.1. Least Privilege

Every user and component should only have the permissions they need, within the scope and for the duration required.

**Decision:** Order API only has read/write permissions on tables needed for business logic; the report export worker only reads granted data and writes to a designated storage area. Application accounts do not use DB administrator roles; permissions to modify production configuration are separated from permissions to read logs.

**Trade-off:** more service identities and permission policies increase administrative overhead. In return, when a worker or access key is leaked, the blast radius is smaller.

**Signs of weak design:** all microservices share one DB account; all workloads share one cloud key with `*` permissions; an internal API accepts `role=admin` passed by the client.

### 3.2. Secure by Default / Deny by Default

When configuration, identity evidence, or valid permissions are absent, the system must be in an access-restricted state.

**Decision:** new endpoints require authentication and authorization by default; newly created file stores are private; network policies block undeclared connections by default; without a verified tenant, queries return no data or are denied.

**Trade-off:** developers must explicitly declare exceptions for health checks or public resources. This helps keep new openings under control.

**Signs of weak design:** writing APIs in a "leave everything open, then add a list of protected endpoints" style, or treating the absence of a permission rule as "unrestricted."

### 3.3. Defense in Depth

A single barrier can be misconfigured or bypassed. Independent control layers must limit the impact when that happens.

**Decision:** the gateway rate-limits and validates requests; Order API authorizes each operation; the DB enforces tenant isolation policies; sensitive data is appropriately encrypted; audit logs help detect anomalies. Layers should control different failure modes rather than merely duplicating the same assumption.

**Trade-off:** more layers increase complexity and operational cost. A source of truth for identity and policy must be defined so layers do not contradict one another.

**Signs of weak design:** believing that a WAF, VPN, or "running inside a VPC" is enough for a service to skip authorization checks.

### 3.4. Minimize Attack Surface

Every network port, API, privilege, input file type, or integration mechanism creates a point that can be abused.

**Decision:** expose only the gateway publicly; route admin interfaces through a dedicated access channel; disable debug endpoints in production; workers do not accept inbound connections; allow only necessary egress destinations; restrict upload file types, sizes, and upload functionality.

**Trade-off:** certain operational conveniences become less convenient. Controlled and audited operational alternatives are needed.

**Signs of weak design:** exposing a database or admin console to the Internet just for "easy access when needed," and relying on a strong password.

### 3.5. Fail Securely

Connection failures, missing permission attributes, timeouts, or malformed data must never cause the system to inadvertently grant permissions or leak information.

**Decision:** reading sensitive data or modifying state only executes when the authorization check succeeds; if the authorization system does not respond, return an appropriate error and do not perform the operation. External error messages do not contain SQL, tokens, or infrastructure details.

**Trade-off:** denying access when permissions cannot be verified can reduce availability. You can design short-lived authorization decision caches with clear revocation policies, or allow certain public functions to operate in degraded mode; never automatically allow sensitive operations just to preserve success rates.

**Signs of weak design:** `catch (error) { return true; }` in an authorization check function, or a service falling back to an admin role when it fails to connect using a restricted role.

## 4. A Cross-Cutting Decision: Tenant Data Isolation

Consider the requirement: **"Users may only read, modify, and export data belonging to tenants for which they are authorized."** This is a critical constraint because the same system serves multiple customers.

### 4.1. Identifying the Source of Truth

Suppose users log in using OIDC. The service must validate the token according to relevant conditions such as signature, issuer (`iss`), audience (`aud`), expiration (`exp`), and applicable session policies. The list of tenants or roles must come from an authoritative source and be checked against current policy; never accept a self-declared `tenantId` from the user as proof of authorization.

For example, a client may send `/tenants/123/orders/456` to route the request, but the server still must check whether the principal has access to tenant `123` and resource `456`. Permissions must not be inferred simply because a URL or token is well-formed.

Decision flow at the service level:

```mermaid
flowchart TD
    R["Order read request"] --> T{"Valid identity and session?"}
    T -- "No" --> D["Deny"]
    T -- "Yes" --> S{"Allowed to access tenant?"}
    S -- "No / indeterminate" --> D
    S -- "Yes" --> O{"Allowed to read specific order?"}
    O -- "No / indeterminate" --> D
    O -- "Yes" --> Q["Query within tenant scope"]
    Q --> Z["Return permitted data"]
```

"Not found" and "not authorized" may be mapped to a uniform response such as `404` to avoid confirming the existence of a resource, depending on API policy. However, the system must still record the internal reason in access-controlled logs.

### 4.2. Comparing Architectural Options

| Option | Benefits | Risks and Costs | When to Consider |
|---|---|---|---|
| **A. Tenant filtering at the application layer** | Simple, minimal dependence on DB features. | Easy to miss the condition in a query, job, or export path. | Small systems; has a unified query layer and mandatory testing. |
| **B. Application filtering + DB policy (e.g., PostgreSQL RLS)** | Two more independent layers; limits impact if a query omits a filter. | Must manage tenant context per transaction and avoid accounts that can bypass RLS. | Multi-tenant apps sharing tables with significant risk levels. |
| **C. Separate DB per tenant** | Increases resource isolation and per-tenant administration. | Overhead for provisioning, migrations, backups, monitoring, and operational cost. | Strong isolation required or regulatory/separate operational constraints. |

There is no single right option for every system. Choose based on data classification, impact of cross-tenant access, scalability needs, and operational capability.

### 4.3. Illustrative Example: Application + Row-Level Security

With PostgreSQL, a complementary mechanism is **Row-Level Security (RLS)** policies based on a tenant context verified by the application:

```sql
-- Illustration: table holding multiple tenants
ALTER TABLE orders ENABLE ROW LEVEL SECURITY;
ALTER TABLE orders FORCE ROW LEVEL SECURITY;

CREATE POLICY tenant_orders ON orders
  USING (
    tenant_id = NULLIF(current_setting('app.tenant_id', true), '')::uuid
  )
  WITH CHECK (
    tenant_id = NULLIF(current_setting('app.tenant_id', true), '')::uuid
  );
```

The application sets `app.tenant_id` only from an **authenticated and authorized** context, then runs queries within the same transaction:

```sql
BEGIN;
-- $1 is the tenant ID previously authorized by the server.
SELECT set_config('app.tenant_id', $1, true);
SELECT id, amount_cents FROM orders WHERE id = $2;
COMMIT;
```

This is an **illustrative pattern**, not a complete production configuration. Mandatory architectural conditions include:

- Use a restricted application DB role without `BYPASSRLS`; avoid using a superuser. Table owners and certain privileged roles may behave differently if not configured properly.
- `set_config(..., true)` sets the value for the transaction scope; manage the connection pool so tenant context is never accidentally reused across requests.
- If tenant context is missing, the policy must return no data; every access path such as APIs, workers, exports, jobs, and migrations must be reviewed separately.
- RLS protects row scope according to the declared policy; the application still needs **action and resource authorization**, e.g., who can edit vs. who can only view. RLS does not replace business logic checks.
- Test using the actual application account, especially multi-tenant read/write paths, join queries, background queries, and invalid tenant cases.

The key takeaway here is that the architectural decision creates **two enforcement points with distinct purposes**: the service owns business authorization, and the DB acts as an additional guardrail for data scope.

## 5. Recording Decisions with a Security Architecture Decision Record (ADR)

A security decision must be documented so implementers and reviewers know **why this choice exists**, rather than treating it as an obscure detail that can be simplified later.

Example of a short ADR:

> **ADR-SEC-007 — Tenant Isolation for Order Data**
>
> **Status:** Conditionally approved, review before release.
>
> **Context:** Multiple customers share the Order API and the `orders` table. Cross-tenant access could expose business data.
>
> **Security requirement:** Only principals authorized for the corresponding tenant and order may read/modify data; authorization verification failures must deny access.
>
> **Options considered:** A — application-layer filtering only; B — application-layer filtering combined with PostgreSQL RLS; C — separate DB per tenant.
>
> **Decision:** Choose B for the current system. The tenant source must be authenticated/authorized at the service. The DB account has no RLS bypass privileges. Workers and export tasks use an equivalent isolation mechanism.
>
> **Rationale and trade-offs:** B adds a layer preventing query bugs at lower implementation/operational cost than C. Must control transactions, connection pooling, and policy testing.
>
> **Residual risks:** Misassigning a tenant at the identity layer can still lead to wrong access; privileged DB operators require separate procedures; data placed in caches or export files may fall outside RLS.
>
> **Acceptance evidence:** API cross-tenant access tests denied; direct queries with the application role cannot read/write other tenants; worker/export/cache tests; role configuration verification and audit logs.
>
> **Owner / review trigger:** Order API owning team; review when adding data stores, new export jobs, changing DB platform, or changing tenant model.

An ADR is not a liability waiver. It links acceptance conditions, owners, and what remains to be verified.

### Quick Evaluation Matrix When Multiple Options Exist

You can rate each option across the criteria below using a qualitative judgment (`Good / Medium / Weak`) and record the reason. Do not mechanically sum scores and ignore severe risks.

| Criterion | Question to Answer |
|---|---|
| Risk reduction | Which attack paths does the option block? Are there bypass paths? |
| Blast radius | If a component is compromised, which data and operations can be affected? |
| Behavior on failure | When tokens, authorization systems, caches, or connections fail, what actions remain allowed? |
| Provability | What tests, configs, logs, or observability verify the constraint? |
| Operational complexity | Who provisions permissions, revokes access, rotates keys, upgrades, and handles incidents? |
| Performance and availability | How much latency, dependency points, and bottleneck risk does it add? |
| Evolvability | Is it easy to maintain the rules as APIs, tenants, workers, or integrations are added? |

For example: the option "services fully trust the `X-Tenant-Id` header" might seem faster, but it is weak on anti-spoofing and blast radius. This header can only be considered if the issuer and transport path are authenticated, the gateway strips client-supplied headers, and the service has an explicit trust policy. Even then, resource-level authorization must still be enforced.

## 6. Decisions on Failure, Availability, and Recovery

"Fail secure" must be specified **per operation type**, not as a slogan that "every error halts the entire system."

| Scenario | Behavior to Design | Rationale |
|---|---|---|
| Cannot verify token or determine permissions | Deny operations requiring permission; do not fall back to higher default privileges. | Do not turn missing information into granted permissions. |
| Authorization service times out | Do not read/write sensitive data without a valid decision. Consider short-lived permission caching if the revocation model allows. | Preserve authorization boundaries; controlled trade-off with availability. |
| DB error while creating an order | Transaction must roll back; return an error without internal details; retries must avoid creating duplicate orders. | Avoid half-completed state or leaking internal data. |
| Queue fails to receive a message | Clearly determine whether the transaction succeeded; use outbox/guaranteed delivery mechanisms if required by business logic. | Avoid reporting success when critical steps were lost. |
| Audit log system fails | Pre-define which operations must halt vs. buffer durably, based on audit requirements and risk level. | Avoid losing evidence for audit-mandatory actions; do not apply one policy to all logs. |
| API hits an unexpected exception | Return a generic error, track via correlation ID; keep stack traces and sensitive data in access-controlled observability systems. | Reduce information disclosure while still supporting investigation. |

Example of a deny-by-default authorization API:

```typescript
type Principal = {
  userId: string;
  allowedTenantIds: ReadonlySet<string>;
  permissions: ReadonlySet<string>;
};

function mayReadTenantOrders(
  principal: Principal | null,
  tenantId: string
): boolean {
  if (!principal || !tenantId) return false;

  return (
    principal.allowedTenantIds.has(tenantId) &&
    principal.permissions.has("orders:read")
  );
}
```

The key point is that `principal` must be constructed from a trusted authentication/authorization mechanism; client-supplied data must never be turned directly into `allowedTenantIds`. This function only checks permissions at the tenant scope and is **not sufficient** when orders have additional constraints by owner, status, or role. Queries and responses still need to enforce exact resource scope.

## 7. Integrating Security Design into the Development Lifecycle

### Before Finalizing Architecture

1. **Document objectives and assumptions:** what data is sensitive, who has permissions, what legal/operational boundaries apply, and what the impact is of disclosure or disruption.
2. **Draw data flows and trust boundaries:** include background jobs, admin paths, external integrations, caches, object storage, and export paths; not just the main API flow.
3. **Identify abuse scenarios:** identity spoofing, cross-tenant access, privilege escalation, event replay, secret leakage, resource exhaustion.
4. **Choose control enforcement points:** who authenticates, who authorizes, who encrypts, who rate-limits, who logs audit events; clearly assign responsibility across each boundary.
5. **Evaluate options and record an ADR:** state the chosen option, rejected options, trade-offs, residual risks, owner, and acceptance criteria.

### Before Deployment

Turn acceptance conditions into observable evidence:

| Requirement | How to Verify Design and Implementation |
|---|---|
| Prohibit cross-tenant access | Test using two different tenant identities; check APIs, jobs, caches, reports, and RLS. |
| Least-privilege services | Review service accounts, DB/cloud permissions, and attempt out-of-scope operations to confirm denial. |
| No unnecessary entry points exposed | Check routes, ingress/egress policies, admin/debug endpoints, and file store configurations. |
| Authorization failures are secure | Simulate invalid tokens, missing tenants, authorization system timeouts, and revoked permissions. |
| Data and keys are protected | Check transport paths, secret storage, secret read permissions, key rotation, and retention policies. |
| Incidents can be investigated | Verify audit events have sufficient context, do not log tokens/secrets, and have access and retention policies. |

These checks can include architecture reviews, automated tests, controlled failure testing, and live configuration inspection. A correct diagram on paper does not prove the system enforces it in practice.

### When Architecture Changes

Review related ADRs and boundaries whenever adding public endpoints, background services, third-party integrations, cloud permissions, data stores, export features, or a new tenant model. In particular, **data copies** in caches, search indexes, events, and export files can break initial security assumptions if they do not carry the corresponding access rules.

## 8. Common Design Mistakes

| Common Mindset | Real Issue | Better Decision |
|---|---|---|
| "We already have authentication, so the API is secure." | Logging in does not determine permissions for specific resources. | Design authorization by action and object. |
| "Internal services fully trust each other." | A compromised workload can move laterally. | Dedicated identity, connections, and permissions for each service. |
| "Encrypted data cannot be leaked." | An application with decryption permissions can still return data to the wrong person. | Combine encryption, authorization, and data minimization. |
| "Temporarily allow access when the authorization system is flaky." | A dependency outage turns into an authorization vulnerability. | Define fail-secure modes per operation type. |
| "Only controls on the main API are needed." | Workers, exports, batches, caches, and webhooks can create bypass paths. | Review all data flows and entry points. |
| "Adding more control layers is always better." | Overlapping, conflicting layers that are hard to operate can cause misconfiguration. | Each layer has a clear purpose, clear ownership, and clear verification tests. |

## 9. Scenario Exercise

**Scenario:** The development team adds an "Export all orders to CSV" feature. The user clicks a button in the UI, Order API pushes a message containing `tenantId`, `userId`, and `exportAll=true` into a queue. The worker uses a DB account with permission to read all tenants, generates a CSV file in object storage, and sends a public URL via email.

Identify at least four architectural decisions that must change before release. Compare with the following suggestions:

1. **Determine permissions at the request entry point:** the API must verify that the principal has permission to export data for that tenant and specific scope; do not trust `tenantId`/`exportAll` from the client as proof of authorization.
2. **Bind job authorization:** the message stores a job identifier and server-issued context from a trusted source, verified by the worker. If permissions can change while queued, define when to re-check before exporting.
3. **Restrict worker queries and privileges:** the worker uses a restricted account; data is queried within the verified tenant scope. Avoid a system-wide read account unless there is a justified need.
4. **Protect exported files:** keep object storage private, restrict to the tenant/recipient, use short access lifetimes, and enforce revocation/deletion policies; do not send permanent public URLs.
5. **Auditing and abuse prevention:** log who requested it, the scope, timestamp, and outcome; set limits on job count, size, and retention time; avoid logging sensitive data.
6. **Define failure behavior:** if permissions cannot be verified, do not export; a failed job must not return an old file or another tenant's file by mistake; retries must not create uncontrolled duplicate exports.

A useful test is to create an export job for tenant A and attempt to change `tenantId` to B at every possible interception point. The acceptance result must be that **no data from B appears** and every unauthorized access path is denied.

## 10. Checklist When Reviewing an Architectural Decision

Before approving a design, a reviewer can ask in turn:

- [ ] Are assets and security objectives stated specifically enough to be testable?
- [ ] Are all input sources, data flows, privileges, and trust boundaries represented?
- [ ] Where are access decisions made, and from which identity and policy sources?
- [ ] Are any permissions or connections broader than actual operational needs?
- [ ] Could missing configuration, missing permissions, or dependency failures lead to unintended access?
- [ ] Are there appropriate defense-in-depth layers for critical risks, with clear roles for each layer?
- [ ] Have unnecessary endpoints, admin flows, integrations, and data paths been restricted?
- [ ] Do workers, caches, queues, object storage, and background jobs maintain the same security boundaries?
- [ ] Are alternatives, trade-offs, residual risks, and owners documented in an ADR?
- [ ] Can concrete tests, configurations, or observability checks be pointed to for verifying each commitment?

**Takeaway:** Security by design turns security principles into explainable and verifiable decisions. A good architecture states clearly **who is allowed to do what to which resource, based on what evidence, across which boundary, and what happens when that control fails**. This is how systemic flaws are reduced before they become vulnerabilities in production.
