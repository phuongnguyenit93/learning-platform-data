# Defense Layers at Edge, Service, and Data

An invoice management application has three main technical parts: an HTTP ingress gateway facing the Internet, business processing services, and a database storing invoices. When an attacker sends a request to fetch another company's invoice, relying on a single defense layer puts all data at risk. The HTTP gateway may verify the token but not know the full invoice ownership rules; the service may check permissions, yet a new endpoint forgets to call the authorization function; the data query may be correct, yet the database connection account has read permissions across all tables.

**Defense in depth** is the practice of designing multiple protection mechanisms at different locations so that a single flaw rarely leads immediately to severe consequences. In a service-oriented architecture, three key locations are commonly referred to as **edge, service, and data**:

- **Edge:** the point that receives and routes traffic across the external boundary, such as a CDN, WAF, load balancer, API gateway, or reverse proxy.
- **Service:** the place that determines which business actions are allowed and enforces security invariants with specific identity, resource, and context.
- **Data:** the place where data is stored and retrieved, with permission limits, access policies, encryption, copy protection, and integrity rules.

In the *Secure Design Principles* module, this layering helps apply **least privilege, secure defaults, fail securely, and attack surface reduction**, while identifying trust boundaries and validating architectural decisions **before deployment**. The three layers are a mental model; they do not mean every organization must deploy exactly three physical products or systems.

## 1. Understanding the Goal: Different Layers Have Different Responsibilities

Simply installing more tools does not create defense in depth. If both the gateway and the service trust the same `X-User-Role` header sent by the client, both places can share **the same trust boundary flaw**. Two such checks do not create substantive independence.

A good design must answer three questions:

1. **Which layer holds primary responsibility** for a given security decision, such as checking permission to edit an invoice?
2. **Which layer limits the consequences** if the primary control fails, such as a service account being able to read only required tables?
3. **Are there paths that bypass the control layer**, such as internal APIs, queue-reading workers, admin scripts, direct DB connections, or URLs from object storage?

Defense in depth is effective when layers have **enforcement points matched to the information they hold**, are relatively independent where feasible, are tested separately, and jointly protect a critical invariant.

### Flow and Trust Boundary Diagram

```mermaid
flowchart LR
    C[Client / Internet] -->|Untrusted requests| E[Edge: TLS, gateway, quota, WAF]
    E -->|Protected forwarded identity| S[Service: authentication, authorization, business logic]
    S -->|Queries using scoped service identity| D[(Data: DB / object storage)]
    S --> O[Other service / queue]
    O -->|Path bypassing edge| D
    D --> B[Backup / replica]
```

The diagram exposes two easily overlooked points:

- Traffic passing through the gateway **does not automatically become trusted**. The service must have ways to verify identity and permissions appropriate for each operation.
- Workers, other services, backups, and replicas create **paths that do not necessarily pass through the edge**. Invariants at the service and data layers must remain in effect on those paths.

Actual trust boundaries depend on infrastructure. For instance, the edge might consist of a CDN and a gateway in different networks; data might include SQL, object storage, caches, and search engines. When drawing the architecture, use the system's **real components and data flows** rather than treating an "edge" box as an absolute trust layer.

## 2. Edge: Reducing the Likelihood of Dangerous Requests Reaching the System

The **edge** is well positioned to control traffic and defend against forms of abuse identifiable before business processing.

### Appropriate Controls at the Edge

| Control | Objective | Limitations to Recognize |
| --- | --- | --- |
| TLS and secure connection settings | Protect traffic in transit, limit eavesdropping or tampering | Does not decide which invoices a user is allowed to read |
| API gateway / reverse proxy | Routing, endpoint restrictions, standardizing common policies | Does not replace per-resource permission logic in the service |
| WAF and dangerous-pattern detection rules | Block certain anomalous requests and known exploit patterns | Can miss attacks or false-positive; does not fix underlying application bugs |
| Rate limiting / quota | Reduce brute force, scraping, and certain resource abuses | Must consider keying by IP, identity, tenant; does not guarantee against all DDoS |
| Size, method, and path limits | Reject oversized requests or unsupported routes | Service still must validate decoded data and business limits |
| Public port/destination control | Reduce attack surface from external networks | Does not control all internal paths or misconfigured direct connections |
| Token verification at the gateway (if chosen by architecture) | Filter out many unauthenticated requests early | Service still must guard against bypass paths and check business permissions |

For example, a gateway can reject an upload request exceeding a technical size limit before the service allocates resources to process it. Yet the service still needs to check how many files the user is allowed to create, allowed file types, and write permissions to the target directory.

### Rules for Headers, IP, and Identity

Clients can forge headers such as `X-Forwarded-For`, `X-User-ID`, or `X-Role`. If the service trusts these values directly, users can spoof origin or privileges.

Proper design must specify:

- **Which proxies are trusted?** The gateway must strip or overwrite sensitive headers coming from outside before generating internal metadata.
- **How is internal transport protected?** Peer authentication and restricted connections to services are required as needed; mTLS or appropriate request signing can be used.
- **What does the service verify?** If using JWTs, verify signature, issuer, audience, expiration, and relevant constraints. If using identity headers signed by the gateway or sent over a trusted channel, the service must confirm the sender and intended scope.
- **What happens if the gateway is bypassed?** Calling the service directly from the internal network must not automatically grant permissions.

Good design practice is to **avoid exposing service and database ports publicly** unless necessary. The edge manages incoming traffic, while network policies and service-to-service authentication restrict subsequent connections.

### Edge Lacks Context to Decide Every Permission

The gateway may know a request carries a valid token, yet typically does not own the data on "which tenant owns invoice 123" or "the maximum amount this person can approve." If authorization decisions depend on business state, they must be enforced in the service or a policy component called by the service with proper context.

**Principle:** the edge filters out invalid traffic early and protects shared resources; do not treat the edge as the sole enforcer of resource access permissions.

## 3. Service: Enforcing Business Security Invariants

At the **service** layer, the system usually has enough context to know **who is requesting, performing what action, on which resource, and in what situation**. Thus, the service is the focal point for object-level authorization and business rules.

### Security Responsibilities at the Service

1. **Authenticate trusted identity:** verify the principal or credentials from an authorized component; do not take roles, tenant, or user ID from unverified input.
2. **Authorize per operation and resource:** check `can(actor, action, resource)` for reads, writes, deletes, exports, and sensitive operations.
3. **Validate data at the boundary:** verify schema, types, value ranges, and cross-field relationships. Avoid relying solely on client-side or gateway validation.
4. **Enforce business state constraints:** an invoice cannot transition from `draft` to `paid` unless permission, state, and reconciliation conditions hold.
5. **Limit returned data:** select allowed fields; do not serialize raw objects containing secret fields or internal data.
6. **Protect outbound connections:** use controlled destinations, properly scoped secrets, timeouts, retries, and resource limits. Requests to other services must still be authenticated and authorized.
7. **Handle errors safely (fail securely):** when permissions or required information cannot be verified, do not assume "allow"; return an appropriate error without accidentally triggering side effects.
8. **Keep useful logs without leaking secrets:** record denials, permission changes, and anomalies with necessary request ID/actor/resource; do not log tokens or sensitive data indiscriminately.

### Example of Properly Scoped Authorization Logic

Suppose there is an API `GET /invoices/:id`. Checking a valid token at the gateway only proves the request has an acceptable identity; **it does not prove that identity may read the specific invoice**.

```ts
// Pseudocode: authentication, policy, and repository functions require real implementations.
async function getInvoice(req, res) {
  const actor = requireVerifiedPrincipal(req);

  const invoiceId = parseInvoiceId(req.params.id);
  if (!invoiceId) return res.sendStatus(400);

  // Tenant must be verified from the actor's membership permissions.
  const tenant = await tenantScope.resolveAuthorized(
    actor, req.query.tenantId
  );
  if (!tenant) return res.sendStatus(403);

  const invoice = await invoiceRepository.findByIdInTenant(
    invoiceId, tenant.id
  );
  if (!invoice) return res.sendStatus(404);

  const allowed = await authorization.can(actor, "read", invoice);
  if (allowed !== true) {
    return res.sendStatus(404); // Policy may choose not to leak existence.
  }

  return res.json(invoicePresenter.allowedFields(invoice, actor));
}
```

The critical design decision lies in the **invariant**: every invoice read path must check permissions on the right tenant and resource. Implementation must also consistently cover exports, batch jobs, GraphQL access, or event handlers. If one path skips the check, the vulnerability remains even if the API above is correct.

Returning `404` instead of `403` for unauthorized resources is a policy choice to limit existence disclosure; it must be applied consistently. Permission checks must reflect the current state of the resource and business rules.

### Service-to-Service Communication Is Also a Trust Boundary

A process residing inside the internal network does not automatically hold permission to call every endpoint. A billing service may need to read order status but does not need to modify user admin roles. Dedicated service identities should be used with permissions restricted by API or resource.

With a service mesh or mTLS, the connecting component's identity can be verified, but **mTLS primarily proves peer identity and protects the channel**; the service still needs to check business permissions where required. Do not assume a network-valid caller is allowed to perform every action.

## 4. Data: Maintaining the Final Boundary When the Application Fails

The **data** layer includes databases, object storage, caches, search indexes, analytics stores, backups, and other data replicas. This is the location directly tied to confidentiality, integrity, and recoverability.

### Protection Mechanisms at Data

| Mechanism | Role | Notes |
| --- | --- | --- |
| Least-privilege DB/IAM permissions | Limit tables, operations, and buckets a service identity can access | Do not share one admin account across all services |
| Tenant constraints in queries | Prevent out-of-scope retrieval in normal processing paths | Tenant ID must be determined from trusted context |
| Row-Level Security (RLS), where appropriate | Add row filtering or checking policies directly in the DB | Depends on DB roles, policies, session/connection handling, and context passing |
| Parameterized queries | Prevent input data from becoming part of SQL syntax | Does not replace authorization or restrict dynamic column names |
| Schema / transaction constraints | Maintain relationships and integrity even when a service acts erroneously | Does not replace complex business conditions on its own |
| Encryption in transit and at rest | Reduce risk of data exposure on the wire, disk, or copies | Requires key management and access controls; does not protect against authorized queries |
| Data, key, and environment isolation | Limit blast radius if a component is compromised | Must check connection paths, copies, keys, and operational actions |
| Backup, recovery, and delete controls | Protect availability and recoverability | Backups must also have restricted permissions, encryption, and restore testing |
| Access and sensitive-change auditing | Support detection and investigation of anomalous behavior | Logs must not become an unprotected store of sensitive data |

**Do not use encryption at rest as an excuse to skip authorization.** When the application holds valid credentials to decrypt and read, an attacker exploiting overly broad privileges can still extract data in plaintext. You must protect **retrieval capability, encryption keys, copies, and data export paths**.

### Example: Tenant Policy in PostgreSQL

Suppose the `invoices` table has a `tenant_id` column and each request may only retrieve a single tenant verified by the service. Beyond `WHERE tenant_id = ...` in the repository, the system can consider RLS as a mitigation layer if a query forgets the tenant filter:

```sql
-- Illustrative example; must be tested against actual schema, roles, and migrations.
ALTER TABLE invoices ENABLE ROW LEVEL SECURITY;
ALTER TABLE invoices FORCE ROW LEVEL SECURITY;

CREATE POLICY invoices_tenant_select
ON invoices
FOR SELECT
USING (
  tenant_id::text = current_setting('app.tenant_id', true)
);
```

For the policy to take effect on this call path, the application must **verify the principal's tenant**, then set the trusted tenant context within the *same transaction* as the query, for example via `set_config('app.tenant_id', tenantId, true)` with a safely passed parameter. The `true` scope in `set_config` makes the setting transaction-local; this is useful with connection pools to avoid leaking context to other requests. When `app.tenant_id` is absent, comparison with `NULL` permits zero rows under the policy above.

Mandatory limitations to consider:

- The DB account used by the application must not have `BYPASSRLS` and should not be a superuser. RLS has exceptions for certain roles; you must understand how table owners and `FORCE ROW LEVEL SECURITY` affect policy enforcement.
- The policy above only specifies `SELECT`. `INSERT`, `UPDATE`, and `DELETE` paths need separate policies with appropriate `USING` and/or `WITH CHECK` clauses if permitted by business logic.
- Setting the tenant must not rely directly on unverified headers or query params; if the service is compromised and can arbitrarily set any tenant, a policy relying on service-supplied context can be bypassed.
- Migrations, background jobs, analytics connections, and admin accounts require separate permissions with controlled and tested access scopes.
- If changing DB/ORM or using a connection pool, verify transaction semantics, session context, and actual effects before relying on this mechanism.

RLS is a **supporting layer**. It does not replace role- and action-based authorization in the service; nor does it protect data copies exported to caches, reports, or object storage outside the DB.

## 5. How the Three Layers Coordinate on a Real Request

Consider the scenario: user A belonging to tenant A attempts to access an invoice of tenant B by changing `invoiceId` in the URL.

```mermaid
sequenceDiagram
    participant U as Client A
    participant E as Edge
    participant S as Invoice Service
    participant D as Database
    U->>E: GET /invoices/ID-B + token A
    E->>E: TLS, quota, format/token check per config
    E->>S: Forward request and identity over trusted channel
    S->>S: Verify actor, tenant, and invoice permissions
    S->>D: Query scoped to tenant A
    D->>D: DB permissions, parameterized query, data policy
    D-->>S: No rows for tenant B
    S-->>E: 404 or denial response per policy
    E-->>U: Does not return invoice B
```

**If the edge fails:** for example, a WAF rule fails to recognize an unusual request pattern, the service still must verify tenant context and permissions. Rate limiting failing does not mean every request gets to view data.

**If the service has a bug:** for example, a handler executes a query missing the tenant condition, DB permission limits or *properly configured* RLS can contain the impact. However, if the DB credential has privileges bypassing the policy, the data layer ceases to be an effective barrier.

**If data is misconfigured:** for example, a DB role can read too many rows, service-layer permission checks still block most normal access flows. Yet a service flaw or direct DB connection could expose data; data permissions must be fixed rather than assuming application checks are enough.

**If the same flawed assumption passes through all layers:** for example, edge, service, and RLS all trust the same client-sent `tenantId`, the entire structure can collapse. Defense in depth requires controlling **the source of the decision**, not merely repeating checks on a string value.

## 6. Building a Threat and Control Matrix

The following matrix helps teams determine where to block first, where to enforce policy, and where to limit damage:

| Threat or Flaw | Edge | Service | Data |
| --- | --- | --- | --- |
| Brute force and burst requests | Quota, rate limit, appropriate WAF/CDN | Contextual lockout, work limits, sensitive-operation protection | Connection/resource limits; overload protection and recovery |
| Forged, expired, or wrong-audience token | Verify per gateway design, drop invalid requests early | Verify identity source and token/claims where needed | Never grant DB privileges merely because a request has a token |
| Cross-tenant access | Restrict anomalous requests; usually lacks decision context | Authorize by actor, resource, and tenant | Scoped queries, least-privilege roles, RLS if appropriate |
| SQL injection | WAF detects certain known patterns | Input validation and parameterized query APIs | Least-privilege DB permissions, data isolation, and auditing |
| Abuse of admin endpoints | Expose endpoints/network only when needed | Verify roles and exact per-action permissions | Service accounts without excess admin privileges |
| Sensitive data exposure via response | Size limits, edge cache policies | Select allowed fields, hide secrets, verify permissions | Appropriate row/column permissions, protect source data and copies |
| Compromised service | Network policies and ingress restrictions | Dedicated service identity, restricted API call permissions | Function-scoped storage/DB credentials and permissions |
| Accidental deletion or destructive malware | Traffic limits, block certain anomalous operations | Delete permissions, approval workflows, scope confirmation | Immutable backups as needed, audit, restore testing |

An empty cell does not mean zero protection; it may indicate that layer is **unsuitable** for making a specific decision. For instance, the edge struggles to evaluate invoice approval rules based on monetary amount and approver role. Assigning responsibility to the right layer makes the system easier to understand and reduces configurations that "look secure" but are ineffective in practice.

## 7. Easily Forgotten Boundaries: Cache, Queue, Storage, and Background Tasks

In many modern systems, data does not travel solely along `client → gateway → API → database`.

### Cache and CDN

If an API returns private invoices while HTTP caching or a public CDN is misconfigured, content can be served back to unauthorized users even if the service checked permissions properly on the initial request. Cache policies must be defined by data sensitivity; for personal data, `Cache-Control: private` or `no-store` is typically needed depending on goals and safe caching feasibility. Ensure cache keys include required authorization context if controlled caching is allowed.

### Queues and Background Workers

Workers processing messages do not pass through the gateway, so they must independently verify the origin and authority to perform the operation. Do not trust `tenantId` or `isAdmin` taken directly from a queue payload without a trusted source and proper delegation rules. Worker database permissions should be scoped to the task; message reprocessing must also guard against unintended duplicate side effects.

### Object Storage and Temporary Download URLs

An API may check permissions properly before generating an object download URL, but if the bucket is public or the URL has an overly long lifetime, data can still leak after the user's permissions are revoked. You must determine token scope, expiration, bucket permissions, and revocation conditions. Bearer-style signed URLs must be protected from logs, referrers, or unintended sharing.

### Replicas, Backups, and Analytics Systems

An improperly protected data copy renders permissions on the source DB meaningless in practice. When designing data export flows, define access permissions at the destination store, retention period, encryption, owner, and deletion procedures. Keys, secrets, and accounts used for backup/restore are also significant attack surfaces.

## 8. Designing Failure Responses: Never Automatically Broaden Permissions

When a defense layer fails, it forces a critical decision: **continue processing to preserve availability, or deny to protect assets?** The answer varies by feature, but operations depending on permission verification must preserve the invariant: **if unable to verify, do not grant permission**.

| Failure Situation | Required Behavior Design | What to Avoid |
| --- | --- | --- |
| Gateway cannot read mandatory routing policy | Deny or return error per policy; alert operations | Passing all requests straight to unprotected services |
| Service cannot reach authorization component | Do not perform protected operation when permission cannot be verified | `catch { return true; }` |
| Missing tenant context in query | Deny / safely return empty; log error appropriately | Running queries without tenant restrictions |
| DB cannot be reached | Return error, limit retries, protect resources | Skipping permission check because "DB is slow" |
| Mandatory audit system fails to write | If audit is a precondition for the action, deny or use a designed durable mechanism | Performing sensitive actions without mandatory traceability |
| Network filter/WAF layer fails | Use policy-approved fallback and pre-assessed impact plan | Assuming all other layers can also be skipped |

For example, a public website might serve cached static pages to stay available when the backend fails, whereas an admin API modifying user roles must not auto-allow just to avoid `503` errors. **Fail securely** must be specified per operation and asset before operations begin, so incident responders do not have to guess.

## 9. Evaluating Architectural Decisions: Cost, Overlap, and Independence

Adding a measure always incurs costs in latency, operations, configuration, testing, or user experience. The goal is not to apply every possible control, but to choose layers that make **distinct contributions** and protect against the right critical risks.

### Example Comparing Two Designs

**Option A — Concentrating responsibility in the gateway:**

- Gateway authenticates the token and attaches `X-Tenant-ID` to the request.
- Service trusts all headers and queries the DB with a full-privilege account.
- No per-invoice permission checks or data-layer tenant limits.

This option has fewer processing steps in the service, but a single forged header or a service call path bypassing the gateway drastically increases cross-tenant access exposure.

**Option B — Separating responsibilities by layer:**

- Edge authenticates/rate-limits traffic, protects transport, and blocks unnecessary direct access.
- Service accepts identity only from a trusted mechanism, checks permissions per action/resource, and scopes queries.
- Data restricts service account privileges, enforces tenant policies where appropriate, and protects copies/backups.

Option B increases the number of controls and testing effort, but reduces reliance on a single decision point. Business logic checks must still be implemented correctly; the data layer helps mitigate consequences for certain implementation bugs.

### Questions When Writing an ADR (Architecture Decision Record)

1. **Assets and risks:** which data needs protection; which attack or failure scenarios matter?
2. **Trust boundaries:** where do data/identities cross edge, service, and data; are there paths bypassing each layer?
3. **Primary responsibility:** which layer owns the allow/deny decision; how do other layers limit consequences?
4. **Independence:** does the second defense layer rely on the same assumption, overly broad credential, or untrusted data source?
5. **Least privilege and defaults:** when newly created, failing, misconfigured, or deployed in another environment, how is state protected?
6. **Cost and impact:** how do latency, operational difficulty, observability, false positives, policy updates, and user experience change?
7. **Evidence:** what tests prove the primary layer works and other layers still contain risk when the primary layer has a bug?

These questions should be answered when designing a new feature, connecting a new service, or modifying DB permissions, rather than waiting until an audit uncovers a vulnerability.

## 10. Layer-by-Layer and Cross-Layer Fault Testing

Testing only the "valid request returning `200`" path does not prove defense in depth. You must also test scenarios where **a defense layer is intentionally disabled in a controlled manner** inside a safe test environment.

### Minimum Test Matrix for the Invoice API

| Test | Edge | Service | Data | Expected Outcome |
| --- | --- | --- | --- | --- |
| Request missing token | Drop early if gateway owns authentication | Disallow operation without identity | No broad-privilege queries executed | Does not return invoice |
| Valid token, other tenant's invoice | May enter processing pipeline | Deny resource permission | Query constrained by tenant | Does not return other tenant's invoice content |
| Forged `X-Tenant-ID` header | Strip/overwrite untrusted header | Ignore header or re-verify from identity | Do not use arbitrary context | Cannot cross tenant scope |
| Service query missing tenant condition in isolated test | Not directly involved | Test catches buggy path | RLS/role if designed can limit returned rows | Does not read other tenant's data within policy scope |
| Direct service call bypassing gateway | Network policy blocks if unneeded | Require peer auth and permissions | Restricted DB permissions | Do not treat internal caller as all-powerful |
| Authorization service timeout | Request reaches service | Deny permission-gated operation | No writes or over-privileged queries occur | Does not auto-allow |
| Expired download token/link | May block at edge if metadata exists | Check validity/scope as needed | Storage does not serve private resource publicly | Download denied |
| `SELECT`-only service account attempts delete | Not involved | Handler may have bug | DB denies `DELETE` | Cannot delete data |
| Cache/CDN misconfigured scope | Test cache policy | Do not generate improperly publicly cacheable content | Source remains protected | Private data is not served across users |

Depending on the system, a layer might not exist or might not support a listed control; replace it with the corresponding check. The matrix's goal is to prove **invariants from input to data storage**, not to force every measure into every cell.

### Controlled Fault Testing

In an isolated test environment, you can simulate:

- Disabling a WAF rule to verify the service still safely handles a defined dangerous request.
- Having a test handler omit the repository tenant filter; verify the data policy still restricts rows by tenant as designed.
- Sending requests originating from an internal worker without passing through the edge; verify identity and permissions at the service.
- Causing the policy component to timeout; verify no new state, records, or permissions are granted.
- Sending burst load within test scope to evaluate rate limits, work limits, and safe degradation behavior.

Do not intentionally turn off protection layers in production just to prove backup mechanisms. Tests that could affect real data or services must be scoped and scheduled per operational procedures.

## 11. Security Observability and Operational Ownership

Defense layers must emit sufficient signals to detect errors and investigate incidents without disclosing sensitive data.

- **Edge:** blocked request counts, shifts in `4xx`/`5xx` ratios, quota hits, abuse indicators, and gateway health.
- **Service:** policy-denied access events, sensitive actions, permission check outcomes, identity verification errors, request IDs, and latency.
- **Data:** permission-denied queries, policy errors, anomalous access, DB/IAM privilege changes, backup access, and restore verification outcomes.

You must standardize **event correlation** via a safe request ID or trace ID, linking a request at the edge to a permission decision in the service and a query error in data. Do not log access tokens, session secrets, passwords, or full invoice contents to "make debugging easier."

A multi-layered architecture also needs clear owners: the platform team owns the gateway and network policies; the product team owns business invariants; the data or platform team owns roles, policies, and backups. Shared coordination does not remove the requirement for cross-layer testing.

## 12. Common Misconceptions

**"We have a WAF so the API doesn't need input checks."** A WAF recognizes certain exploit patterns but does not fully understand application semantics and logic. Services need validation, parameterized queries, and proper permission controls.

**"Authenticated at the edge means the service can trust the request."** Identity authentication differs from resource-level authorization. Internal paths or forged headers can bypass this assumption.

**"The internal network is a trusted zone."** Other services, background jobs, and admin tools can be buggy or compromised. Designs must authenticate callers and grant only needed permissions.

**"Data is encrypted so it cannot be leaked."** A valid query with overly broad credentials still reads decrypted data. Encryption and authorization protect against different risks.

**"Three identical checks equal three independent layers."** If all three trust the same false claim or a shared credential, a single point of failure can break all of them. Distinguish trust sources and the risk types each layer addresses.

**"RLS is enough so we don't need authorization in the service."** RLS can restrict rows based on provided context, yet does not express all business permissions; bypass roles, admin roles, or passing wrong context can also neutralize the control.

**"Fail securely means shutting down all services on any error."** Systems must distinguish public functions, sensitive reads, and privilege-changing operations. For steps requiring permission verification, you cannot auto-grant on error; other functions can be designed for safe degradation.

## 13. Practice Through Architectural Decisions

### Scenario A — Gateway Already Checked the JWT

The `POST /invoices/:id/approve` API goes through a gateway that verifies the token. A developer proposes removing permission checks inside the service because "the gateway already authenticated."

*Guidance:* explain the difference between authentication and authorization. The gateway typically does not know specific invoice approval permissions, amount limits, or invoice state. The service must verify actor, action, and resource; the database uses restricted credentials.

### Scenario B — Query Missing Tenant

In a test, the invoice-reading API has a bug producing `SELECT * FROM invoices WHERE id = $1`. The DB uses a full-privilege role and has no tenant policy.

*Guidance:* the service must fix the query and add tenant permission tests. At the data level, consider a dedicated role, proper RLS with transaction context if appropriate, and ensure no bypass paths; test across multiple tenants and operational accounts.

### Scenario C — Internal Service Assumed Safe

A worker publishes an `export_all_invoices` event to a queue. The processing service reads the tenant ID from the message and exports all records without verifying origin, permissions, or scope.

*Guidance:* this is a non-edge path; identities and permissions are needed for producer/worker, message schema, tenant policies, and data permission limits. Export outputs must have corresponding storage and lifecycle protections.

### Scenario D — Authorization Correct but CDN Serves Cross-User Data

A private API checked permissions properly, yet the CDN caches responses with a cache key containing only the URL `/reports/summary`, omitting permission context.

*Guidance:* data crossed another trust boundary at the cache; select a cache policy suitable for private data and verify no user receives another user's data. Test the full path from edge to actual response.

### Scenario E — DB Connection Lost During Transaction Approval

To reduce operational errors, a developer adds a fallback skipping the permission check when the policy store does not respond.

*Guidance:* for sensitive actions, inability to verify permissions must lead to denial; handle `503`/retries reasonably, ensure no side effects occur, and design appropriate availability for the policy store.

## 14. Pre-Deployment Checklist

1. Have assets, principals, data flows, and **each trust boundary** across Internet, edge, service, data, and secondary paths been identified?
2. Does the edge control transport channels, public endpoints, resources, quotas, and trusted headers as needed?
3. Does the service check identity, action, resource, tenant, and business state at the right enforcement points?
4. Do service-to-service identities, workers, and operational tools have least privilege and independent verification?
5. Does the data layer restrict roles/IAM, queries, tenant scope, object storage permissions, backups, and copy access paths?
6. If the edge, policy service, or data layer fails, do functions requiring permission verification **deny safely**?
7. Can any direct connection **bypass** the gateway, middleware, policy, DB role, or cache policy?
8. Do layers avoid depending on the same untrusted data source or the same overly broad account?
9. Are there tests for invalid tokens, wrong tenants, differing permissions, dependency failures, caches, queues, and DB permission limits?
10. Are there sufficient logs, metrics, and owners to detect misconfigurations and recover safely without logging sensitive data?

## Remember

- **Edge** offloads and filters external traffic; **service** decides the validity of business actions; **data** restricts retrieval and protects content at the source and copies.
- **Defense in depth** means layers with complementary functions and reasonably independent controls; not the number of tools or repeated checks on the same header.
- Resource permissions must be checked where sufficient context exists; do not confuse **authentication** with **authorization**, or **encryption** with **read permission limits**.
- A bypassed or failing defense layer must never lead to unintended permission grants; apply **secure defaults, least privilege, and fail securely** across all three layers.
- Always account for **caches, queues, background jobs, object storage, backups, replicas, and admin paths**, because they can create pathways outside the standard HTTP model.

When reviewing a new API, ask: **"If a request slips past the edge, if a handler has an authorization bug, and if a service account is abused, what limits still keep data within its allowed scope?"** Answering with concrete design and test evidence is a vital step toward building real defense in depth.
